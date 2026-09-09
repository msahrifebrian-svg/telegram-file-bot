import os
import json

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request

from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload


SCOPES = [
    "https://www.googleapis.com/auth/drive"
]


def get_drive_service():
    """
    Membuat koneksi Google Drive menggunakan OAuth 2.0 user account.

    Railway:
        GOOGLE_TOKEN = isi lengkap token.json

    Local:
        token.json berada di folder project.
    """

    creds = None

    # =========================================================
    # 1. Railway - ambil token dari Environment Variable
    # =========================================================

    token_json = os.getenv("GOOGLE_TOKEN")

    if token_json:

        try:
            token_info = json.loads(token_json)

            creds = Credentials.from_authorized_user_info(
                token_info,
                SCOPES
            )

        except json.JSONDecodeError as e:

            raise ValueError(
                "GOOGLE_TOKEN bukan JSON yang valid"
            ) from e

    # =========================================================
    # 2. Local - gunakan token.json
    # =========================================================

    elif os.path.exists("token.json"):

        creds = Credentials.from_authorized_user_file(
            "token.json",
            SCOPES
        )

    # =========================================================
    # 3. Tidak ditemukan token
    # =========================================================

    else:

        raise ValueError(
            "Token OAuth tidak ditemukan. "
            "Pastikan token.json tersedia atau "
            "GOOGLE_TOKEN sudah diatur di Railway Variables."
        )

    # =========================================================
    # 4. Refresh access token jika sudah expired
    # =========================================================

    if creds.expired and creds.refresh_token:

        creds.refresh(Request())

    # =========================================================
    # 5. Pastikan credential valid
    # =========================================================

    if not creds.valid:

        raise ValueError(
            "Google OAuth credential tidak valid. "
            "Silakan buat/login ulang OAuth token."
        )

    # =========================================================
    # 6. Buat Google Drive service
    # =========================================================

    service = build(
        "drive",
        "v3",
        credentials=creds
    )

    return service


def create_folder(service, folder_name):

    metadata = {
        "name": folder_name,
        "mimeType": "application/vnd.google-apps.folder"
    }

    folder = service.files().create(
        body=metadata,
        fields="id, name"
    ).execute()

    return folder


def find_folder(service, folder_name):

    query = (
        f"name = '{folder_name}' "
        "and mimeType = 'application/vnd.google-apps.folder' "
        "and trashed = false"
    )

    results = service.files().list(
        q=query,
        spaces="drive",
        fields="files(id, name)"
    ).execute()

    folders = results.get("files", [])

    if folders:
        return folders[0]

    return None


def get_or_create_folder(service, folder_name, parent_id):
    """
    Mencari folder di dalam parent_id.
    Jika belum ada, folder akan dibuat.
    """

    query = (
        f"name = '{folder_name}' "
        "and mimeType = 'application/vnd.google-apps.folder' "
        f"and '{parent_id}' in parents "
        "and trashed = false"
    )

    results = service.files().list(
        q=query,
        spaces="drive",
        fields="files(id, name)"
    ).execute()

    folders = results.get("files", [])

    if folders:
        return folders[0]

    metadata = {
        "name": folder_name,
        "mimeType": "application/vnd.google-apps.folder",
        "parents": [parent_id]
    }

    folder = service.files().create(
        body=metadata,
        fields="id, name"
    ).execute()

    return folder


def upload_file(service, file_path, file_name, folder_id):

    metadata = {
        "name": file_name,
        "parents": [folder_id]
    }

    media = MediaFileUpload(
        file_path,
        resumable=True
    )

    file = service.files().create(
        body=metadata,
        media_body=media,
        fields="id, name, size, mimeType, webViewLink"
    ).execute()

    return file


def list_files_by_categories(
    service,
    parent_folder_id,
    categories
):

    """
    Mengambil semua file dari folder kategori
    yang berada di dalam folder utama Telegram Bot.
    """

    all_files = []

    for category in categories:

        folder = get_or_create_folder(
            service,
            category,
            parent_folder_id
        )

        folder_id = folder["id"]

        query = (
            f"'{folder_id}' in parents "
            "and trashed = false"
        )

        results = service.files().list(
            q=query,
            pageSize=100,
            orderBy="createdTime desc",
            fields=(
                "files("
                "id,"
                "name,"
                "size,"
                "mimeType,"
                "webViewLink,"
                "createdTime"
                ")"
            )
        ).execute()

        files = results.get(
            "files",
            []
        )

        for file in files:

            file["category"] = category

            all_files.append(file)

    return all_files


def search_files_by_categories(
    service,
    parent_folder_id,
    categories,
    keyword
):

    """
    Mencari file berdasarkan nama
    di semua folder kategori.
    """

    keyword = keyword.replace(
        "'",
        "\\'"
    )

    all_files = []

    for category in categories:

        folder = get_or_create_folder(
            service,
            category,
            parent_folder_id
        )

        folder_id = folder["id"]

        query = (
            f"'{folder_id}' in parents "
            f"and name contains '{keyword}' "
            "and trashed = false"
        )

        results = service.files().list(
            q=query,
            pageSize=100,
            orderBy="name",
            fields=(
                "files("
                "id,"
                "name,"
                "size,"
                "mimeType,"
                "webViewLink,"
                "createdTime"
                ")"
            )
        ).execute()

        files = results.get(
            "files",
            []
        )

        for file in files:

            file["category"] = category

            all_files.append(file)

    return all_files


def rename_file(service, file_id, new_name):

    metadata = {
        "name": new_name
    }

    result = service.files().update(
        fileId=file_id,
        body=metadata,
        fields="id,name"
    ).execute()

    return result


def delete_file(service, file_id):

    service.files().delete(
        fileId=file_id
    ).execute()

    return True


if __name__ == "__main__":

    service = get_drive_service()

    # Folder utama
    main_folder = find_folder(
        service,
        "Telegram Bot"
    )

    if main_folder:

        print("Folder utama sudah ada.")

    else:

        main_folder = create_folder(
            service,
            "Telegram Bot"
        )

        print("Folder utama berhasil dibuat.")

    main_folder_id = main_folder["id"]

    print(
        "Folder utama ID:",
        main_folder_id
    )

    # Folder kategori
    categories = [
        "Foto",
        "Video",
        "Dokumen",
        "Audio",
        "Arsip",
        "Lainnya"
    ]

    print("\nMemeriksa folder kategori...")

    for category in categories:

        folder = get_or_create_folder(
            service,
            category,
            main_folder_id
        )

        print(
            f"  ✓ {category} "
            f"-> {folder['id']}"
        )

    print("\nSemua folder siap.")