from typing import List

from sqlalchemy import select, func, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db_depends import get_async_db
from fastapi import APIRouter, Depends, HTTPException

from app.schemas import ReviewCreate, Review as ReviewSchema
from app.models import Review, User, Product
from app.auth import get_current_buyer, get_author_or_admin

router = APIRouter(prefix="/reviews", tags=["reviews"])

@router.get("/", response_model=List[ReviewSchema])
async def get_reviews(db_session: AsyncSession = Depends(get_async_db)):
    rez = await db_session.scalars(select(Review).where(Review.is_active == True))
    return rez.all()

@router.post('/', response_model=ReviewSchema)
async def create_review(review: ReviewCreate, current_user: User = Depends(get_current_buyer), db_session: AsyncSession = Depends(get_async_db)):
    rez_product = await db_session.scalars(select(Product).where(Product.id == review.product_id, Product.is_active == True))
    if rez_product.first() is None:
        raise HTTPException(status_code=404, detail="Product not found")

    rez_review = await db_session.scalars(select(Review).where(Review.user_id == current_user.id,
                                                               Review.product_id == review.product_id,
                                                               Review.is_active == True))
    if rez_review.first() is not None:
        raise HTTPException(status_code=409, detail="Review already exists")


    review = Review(**review.model_dump(), user_id=current_user.id)
    db_session.add(review)
    await db_session.commit()

    await update_avg_rating(review.product_id, db_session)


    await db_session.refresh(review)

    return review


@router.delete('/{review_id}')
async def review_del(review_id: int, current_user: User = Depends(get_author_or_admin), db_session: AsyncSession = Depends(get_async_db)):
    review = await db_session.scalars(select(Review).where(Review.id == review_id, Review.is_active == True))
    review = review.first()

    await db_session.execute(update(Review).where(Review.id == review_id).values(is_active=False))
    await db_session.commit()

    await update_avg_rating(review.product_id, db_session)

    return {"message": "Review deleted"}


async def update_avg_rating(product_id, db_session: AsyncSession):
    new_rating = await db_session.scalars(select(func.avg(Review.grade)).where(Review.product_id == product_id, Review.is_active == True))
    new_rating = new_rating.first() or 0.0

    await db_session.execute(update(Product).where(Product.id == product_id).values(rating=new_rating))
    await db_session.commit()
