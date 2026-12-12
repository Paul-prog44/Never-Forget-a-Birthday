from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from fastapi.responses import FileResponse
from app.db.session import get_db
from app.schemas.friend import FriendCreate, FriendResponse
from sqlalchemy.orm import Session
from app.services.friend_service import FriendService
from app.models.user import User
from app.api.deps import get_current_user
from pathlib import Path
from uuid import uuid4

router = APIRouter()

UPLOAD_DIR = Path("app/uploads/friends")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_EXTENSIONS = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 Mo



@router.get("/{friend_id}", response_model=FriendResponse, status_code=status.HTTP_200_OK)
def get_friend(friend_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    friend = FriendService.get_by_id(db=db, id=friend_id, user_id=current_user.id)
    if not friend:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ami introuvable"
        )
    return friend

@router.post("/", response_model=FriendResponse, status_code=status.HTTP_201_CREATED)
def create_friend(friend_in: FriendCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
        existing_friend = FriendService.get_by_email(db, email=friend_in.email, user_id=current_user.id)
        if existing_friend:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Vous avez déjà un ami avec cette adresse email parmis vos contacts."
                )

        new_friend= FriendService.create(db=db, friend_in=friend_in, user_id = current_user.id)

        return new_friend

@router.post("/{friend_id}/photo", response_model=FriendResponse, status_code=status.HTTP_200_OK)
def upload_friend_photo(friend_id: int, file: UploadFile = File(...), db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    
    friend = FriendService.get_by_id(db=db, id=friend_id, user_id=current_user.id)
    if not friend:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ami introuvable",
        )

    ext = ALLOWED_EXTENSIONS.get((file.content_type or "").lower())
    if not ext:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Format d'image non supporté (JPEG, PNG ou WebP uniquement).",
        )

    content = file.file.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Le fichier envoyé est vide.",
        )
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="L'image dépasse la taille maximale autorisée (5 Mo).",
        )

    old_path = getattr(friend, "photo_path", None)
    if old_path:
        old_file = Path(old_path)
        if old_file.exists():
            old_file.unlink(missing_ok=True)

    filename = f"user_{current_user.id}_friend_{friend_id}_{uuid4().hex}{ext}"
    destination = UPLOAD_DIR / filename
    destination.write_bytes(content)

    # À adapter au nom de méthode / colonne de ton modèle & FriendService
    updated_friend = FriendService.update_photo(
        db=db,
        friend=friend,
        photo_path=str(destination),
    )
    return updated_friend

@router.delete("/{friend_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_friend(friend_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):

        success = FriendService.delete(db = db, friend_id= friend_id, user_id=current_user.id)

        if not success: 
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, 
                    detail="Ami introuvable"
                )

        return None

@router.get("/", status_code=status.HTTP_200_OK)
def get_friends(db:Session = Depends(get_db), current_user: User = Depends(get_current_user)):
        friends = FriendService.get_all(db, current_user.id)
        for friend in friends:
                print(friend.id, friend.firstname, friend.lastname, friend.email)
        return friends

@router.patch("/{friend_id}", status_code=status.HTTP_200_OK)
def patch_friend(friend_data: FriendCreate,
                 friend_id: int, 
                 db:Session = Depends(get_db), 
                 current_user: User = Depends(get_current_user)
                 ):
        updated_friend = FriendService.patch(db=db, friend_id=friend_id, user_id=current_user.id,friend_data = friend_data)


        if not updated_friend: 
                        raise HTTPException(
                            status_code=status.HTTP_404_NOT_FOUND, 
                            detail="Ami introuvable"
                        )                 

        return updated_friend

@router.get("/{friend_id}/photo", status_code=status.HTTP_200_OK)
def get_friend_photo(
    friend_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    friend = FriendService.get_by_id(db=db, id=friend_id, user_id=current_user.id)
    photo_path = friend.photo_path if friend else None
    if not photo_path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Photo introuvable",
        )

    photo_file = Path(photo_path)
    if not photo_file.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Fichier photo introuvable sur le serveur",
        )

    return FileResponse(path=photo_file)