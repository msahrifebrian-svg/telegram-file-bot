import os
import html
import tempfile

from dotenv import load_dotenv

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup
)

from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters
)

from drive import (
    get_drive_service,
    upload_file,
    list_files_by_categories,
    search_files_by_categories,
    rename_file,
    delete_file
)


# =========================================================
# KONFIGURASI
# =========================================================

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
DRIVE_FOLDER_ID = os.getenv("DRIVE_FOLDER_ID")


if not BOT_TOKEN:
    raise ValueError(
        "BOT_TOKEN belum diatur di file .env"
    )


if not DRIVE_FOLDER_ID:
    raise ValueError(
        "DRIVE_FOLDER_ID belum diatur di file .env"
    )


# =========================================================
# GOOGLE DRIVE
# =========================================================

drive_service = get_drive_service()


# =========================================================
# KATEGORI
# =========================================================

CATEGORIES = [
    "Foto",
    "Video",
    "Dokumen",
    "Audio",
    "Arsip",
    "Lainnya"
]


CATEGORY_ICONS = {
    "Foto": "📷",
    "Video": "🎥",
    "Dokumen": "📄",
    "Audio": "🎵",
    "Arsip": "📦",
    "Lainnya": "📁"
}


# =========================================================
# CACHE
# =========================================================

# Menyimpan daftar file sementara.
#
# Struktur:
#
# file_cache[chat_id] = [
#     file1,
#     file2,
#     file3
# ]
#
file_cache = {}


# Menyimpan aksi yang sedang menunggu input teks.
#
# Contoh:
#
# pending_actions[(chat_id, user_id)] = {
#     "action": "search"
# }
#
# atau:
#
# {
#     "action": "rename",
#     "file_id": "xxxxx"
# }
#
pending_actions = {}


# =========================================================
# UTILITAS
# =========================================================

def format_size(size):

    if not size:
        return "-"

    try:

        size = int(size)

        if size < 1024:
            return f"{size} B"

        if size < 1024 ** 2:
            return f"{size / 1024:.1f} KB"

        if size < 1024 ** 3:
            return f"{size / (1024 ** 2):.1f} MB"

        return f"{size / (1024 ** 3):.1f} GB"

    except Exception:

        return "-"


def get_file_category(
    file_name,
    mime_type=None
):

    extension = os.path.splitext(
        file_name
    )[1].lower()


    # FOTO

    photo_extensions = {
        ".jpg",
        ".jpeg",
        ".png",
        ".gif",
        ".webp",
        ".bmp",
        ".tif",
        ".tiff",
        ".heic"
    }

    if extension in photo_extensions:
        return "Foto"


    # VIDEO

    video_extensions = {
        ".mp4",
        ".mkv",
        ".avi",
        ".mov",
        ".wmv",
        ".flv",
        ".webm",
        ".m4v"
    }

    if extension in video_extensions:
        return "Video"


    # AUDIO

    audio_extensions = {
        ".mp3",
        ".wav",
        ".m4a",
        ".aac",
        ".ogg",
        ".flac",
        ".wma"
    }

    if extension in audio_extensions:
        return "Audio"


    # ARSIP

    archive_extensions = {
        ".zip",
        ".rar",
        ".7z",
        ".tar",
        ".gz",
        ".bz2",
        ".xz"
    }

    if extension in archive_extensions:
        return "Arsip"


    # DOKUMEN

    document_extensions = {
        ".pdf",
        ".doc",
        ".docx",
        ".xls",
        ".xlsx",
        ".xlsm",
        ".ppt",
        ".pptx",
        ".txt",
        ".csv",
        ".rtf",
        ".odt",
        ".ods",
        ".odp"
    }

    if extension in document_extensions:
        return "Dokumen"


    # MIME TYPE

    if mime_type:

        if mime_type.startswith("image/"):
            return "Foto"

        if mime_type.startswith("video/"):
            return "Video"

        if mime_type.startswith("audio/"):
            return "Audio"

        if mime_type == "application/pdf":
            return "Dokumen"


    return "Lainnya"


# =========================================================
# CEK ADMIN
# =========================================================

async def is_admin(update):

    if not update.effective_chat:
        return False

    if not update.effective_user:
        return False


    # Private chat dianggap sebagai admin
    # untuk keperluan pengujian.

    if update.effective_chat.type == "private":
        return True


    try:

        member = await update.effective_chat.get_member(
            update.effective_user.id
        )

        return member.status in [
            "administrator",
            "creator"
        ]

    except Exception as e:

        print(
            "ADMIN CHECK ERROR:",
            repr(e)
        )

        return False


# =========================================================
# MENU UTAMA
# =========================================================

async def show_main_menu(
    update,
    edit=False
):

    admin = await is_admin(
        update
    )

    keyboard = [
        [
            InlineKeyboardButton(
                "📁 Daftar File",
                callback_data="menu:list"
            ),
            InlineKeyboardButton(
                "🔎 Cari File",
                callback_data="menu:search"
            )
        ],
        [
            InlineKeyboardButton(
                "📤 Upload File",
                callback_data="menu:upload"
            ),
            InlineKeyboardButton(
                "📖 Bantuan",
                callback_data="menu:help"
            )
        ]
    ]


    if admin:

        keyboard.append(
            [
                InlineKeyboardButton(
                    "⚙️ Menu Admin",
                    callback_data="menu:admin"
                )
            ]
        )


    reply_markup = InlineKeyboardMarkup(
        keyboard
    )


    text = (
        "🤖 <b>TELEGRAM DRIVE BOT</b>\n\n"
        "Selamat datang!\n\n"
        "📁 Sistem penyimpanan file "
        "Google Drive\n\n"
        "Silakan pilih menu:"
    )


    if edit:

        await update.callback_query.edit_message_text(
            text,
            parse_mode="HTML",
            reply_markup=reply_markup
        )

    else:

        await update.message.reply_text(
            text,
            parse_mode="HTML",
            reply_markup=reply_markup
        )


# =========================================================
# /START
# =========================================================

async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    await show_main_menu(
        update
    )


# =========================================================
# /HELP
# =========================================================

async def help_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    text = (
        "📖 <b>BANTUAN</b>\n\n"

        "📤 <b>Upload</b>\n"
        "Kirim file langsung ke grup.\n"
        "Bot akan menentukan kategori "
        "secara otomatis.\n\n"

        "📁 <b>Kategori</b>\n"
        "📷 Foto\n"
        "🎥 Video\n"
        "📄 Dokumen\n"
        "🎵 Audio\n"
        "📦 Arsip\n"
        "📁 Lainnya\n\n"

        "🔎 <b>Pencarian</b>\n"
        "Gunakan menu Cari File.\n\n"

        "✏️ <b>Rename</b>\n"
        "Hanya administrator.\n\n"

        "🗑️ <b>Delete</b>\n"
        "Hanya administrator."
    )


    keyboard = [
        [
            InlineKeyboardButton(
                "◀️ Kembali",
                callback_data="menu:main"
            )
        ]
    ]


    await update.message.reply_text(
        text,
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(
            keyboard
        )
    )


# =========================================================
# MENU KATEGORI
# =========================================================

async def show_categories(
    query
):

    keyboard = [
        [
            InlineKeyboardButton(
                "📷 Foto",
                callback_data="category:Foto"
            ),
            InlineKeyboardButton(
                "🎥 Video",
                callback_data="category:Video"
            )
        ],
        [
            InlineKeyboardButton(
                "📄 Dokumen",
                callback_data="category:Dokumen"
            ),
            InlineKeyboardButton(
                "🎵 Audio",
                callback_data="category:Audio"
            )
        ],
        [
            InlineKeyboardButton(
                "📦 Arsip",
                callback_data="category:Arsip"
            ),
            InlineKeyboardButton(
                "📁 Lainnya",
                callback_data="category:Lainnya"
            )
        ],
        [
            InlineKeyboardButton(
                "📋 Semua File",
                callback_data="category:ALL"
            )
        ],
        [
            InlineKeyboardButton(
                "◀️ Kembali",
                callback_data="menu:main"
            )
        ]
    ]


    await query.edit_message_text(
        "📁 <b>KATEGORI FILE</b>\n\n"
        "Pilih kategori:",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(
            keyboard
        )
    )


# =========================================================
# TAMPILKAN FILE
# =========================================================

async def show_files(
    query,
    files,
    title
):

    if not files:

        keyboard = [
            [
                InlineKeyboardButton(
                    "◀️ Kembali",
                    callback_data="menu:categories"
                )
            ]
        ]

        await query.edit_message_text(
            f"{title}\n\n"
            "📭 Tidak ada file.",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(
                keyboard
            )
        )

        return


    chat_id = query.message.chat_id

    file_cache[chat_id] = files


    text = (
        f"<b>{title}</b>\n\n"
    )


    keyboard = []


    for index, file in enumerate(
        files,
        start=1
    ):

        name = html.escape(
            file.get(
                "name",
                "Tanpa nama"
            )
        )

        category = file.get(
            "category",
            "Lainnya"
        )

        icon = CATEGORY_ICONS.get(
            category,
            "📁"
        )

        size = format_size(
            file.get("size")
        )


        text += (
            f"<b>{index}.</b> "
            f"{icon} {name}\n"
            f"   📦 {size}\n\n"
        )


        # Tombol file

        keyboard.append(
            [
                InlineKeyboardButton(
                    f"{index}. {file.get('name', 'File')[:30]}",
                    callback_data=f"file:{index - 1}"
                )
            ]
        )


        # Batasi agar pesan tidak terlalu panjang

        if index >= 30:
            break


    keyboard.append(
        [
            InlineKeyboardButton(
                "◀️ Kembali",
                callback_data="menu:categories"
            ),
            InlineKeyboardButton(
                "🏠 Menu",
                callback_data="menu:main"
            )
        ]
    )


    await query.edit_message_text(
        text,
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(
            keyboard
        )
    )


# =========================================================
# DETAIL FILE
# =========================================================

async def show_file_detail(
    query,
    file
):

    name = html.escape(
        file.get(
            "name",
            "Tanpa nama"
        )
    )

    category = file.get(
        "category",
        "Lainnya"
    )

    icon = CATEGORY_ICONS.get(
        category,
        "📁"
    )

    size = format_size(
        file.get("size")
    )

    text = (
        f"{icon} <b>DETAIL FILE</b>\n\n"
        f"📄 Nama: <code>{name}</code>\n"
        f"📁 Folder: <b>{html.escape(category)}</b>\n"
        f"📦 Ukuran: <b>{size}</b>"
    )


    keyboard = []


    # Link Google Drive

    link = file.get(
        "webViewLink"
    )

    if link:

        keyboard.append(
            [
                InlineKeyboardButton(
                    "🔗 Buka Google Drive",
                    url=link
                )
            ]
        )


    # Cek admin

    admin = False

    try:

        member = await query.message.chat.get_member(
            query.from_user.id
        )

        admin = member.status in [
            "administrator",
            "creator"
        ]

    except Exception:
        pass


    if admin:

        keyboard.append(
            [
                InlineKeyboardButton(
                    "✏️ Rename",
                    callback_data=f"rename:{file['id']}"
                ),
                InlineKeyboardButton(
                    "🗑️ Hapus",
                    callback_data=f"delete:{file['id']}"
                )
            ]
        )


    keyboard.append(
        [
            InlineKeyboardButton(
                "◀️ Kembali",
                callback_data="menu:categories"
            )
        ]
    )


    await query.edit_message_text(
        text,
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(
            keyboard
        )
    )


# =========================================================
# MENU ADMIN
# =========================================================

async def show_admin_menu(
    query
):

    # Pastikan benar-benar admin

    try:

        member = await query.message.chat.get_member(
            query.from_user.id
        )

        if member.status not in [
            "administrator",
            "creator"
        ]:

            await query.answer(
                "⛔ Hanya administrator.",
                show_alert=True
            )

            return

    except Exception:

        await query.answer(
            "⛔ Tidak dapat memeriksa admin.",
            show_alert=True
        )

        return


    keyboard = [
        [
            InlineKeyboardButton(
                "✏️ Rename File",
                callback_data="admin:rename"
            )
        ],
        [
            InlineKeyboardButton(
                "🗑️ Hapus File",
                callback_data="admin:delete"
            )
        ],
        [
            InlineKeyboardButton(
                "📊 Statistik",
                callback_data="admin:stats"
            )
        ],
        [
            InlineKeyboardButton(
                "◀️ Kembali",
                callback_data="menu:main"
            )
        ]
    ]


    await query.edit_message_text(
        "⚙️ <b>MENU ADMIN</b>\n\n"
        "Pilih operasi:",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(
            keyboard
        )
    )


# =========================================================
# STATISTIK
# =========================================================

async def show_statistics(
    query
):

    try:

        files = list_files_by_categories(
            drive_service,
            DRIVE_FOLDER_ID,
            CATEGORIES
        )


        counts = {
            category: 0
            for category in CATEGORIES
        }


        total_size = 0


        for file in files:

            category = file.get(
                "category",
                "Lainnya"
            )

            if category in counts:

                counts[category] += 1


            try:

                total_size += int(
                    file.get(
                        "size",
                        0
                    )
                )

            except Exception:
                pass


        text = (
            "📊 <b>STATISTIK FILE</b>\n\n"
            f"📷 Foto: {counts['Foto']}\n"
            f"🎥 Video: {counts['Video']}\n"
            f"📄 Dokumen: {counts['Dokumen']}\n"
            f"🎵 Audio: {counts['Audio']}\n"
            f"📦 Arsip: {counts['Arsip']}\n"
            f"📁 Lainnya: {counts['Lainnya']}\n\n"
            f"📁 <b>Total: {len(files)} file</b>\n"
            f"💾 <b>Total ukuran: "
            f"{format_size(total_size)}</b>"
        )


        keyboard = [
            [
                InlineKeyboardButton(
                    "◀️ Kembali",
                    callback_data="menu:admin"
                )
            ]
        ]


        await query.edit_message_text(
            text,
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(
                keyboard
            )
        )

    except Exception as e:

        print(
            "STATISTICS ERROR:",
            repr(e)
        )

        await query.answer(
            "Gagal mengambil statistik.",
            show_alert=True
        )


# =========================================================
# CALLBACK QUERY
# =========================================================

async def callback_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    query = update.callback_query

    await query.answer()

    data = query.data


    # =====================================================
    # MENU UTAMA
    # =====================================================

    if data == "menu:main":

        await show_main_menu(
            update,
            edit=True
        )

        return


    # =====================================================
    # DAFTAR FILE
    # =====================================================

    if data == "menu:list":

        await show_categories(
            query
        )

        return


    # =====================================================
    # KATEGORI
    # =====================================================

    if data.startswith(
        "category:"
    ):

        category = data.split(
            ":",
            1
        )[1]


        try:

            files = list_files_by_categories(
                drive_service,
                DRIVE_FOLDER_ID,
                CATEGORIES
            )


            if category != "ALL":

                files = [
                    file
                    for file in files
                    if file.get(
                        "category"
                    ) == category
                ]


            if category == "ALL":

                title = "📋 SEMUA FILE"

            else:

                icon = CATEGORY_ICONS.get(
                    category,
                    "📁"
                )

                title = (
                    f"{icon} "
                    f"{category.upper()}"
                )


            await show_files(
                query,
                files,
                title
            )

        except Exception as e:

            print(
                "CATEGORY ERROR:",
                repr(e)
            )

            await query.edit_message_text(
                "❌ Gagal mengambil file."
            )

        return


    # =====================================================
    # PILIH FILE
    # =====================================================

    if data.startswith(
        "file:"
    ):

        try:

            index = int(
                data.split(
                    ":",
                    1
                )[1]
            )

            chat_id = query.message.chat_id

            files = file_cache.get(
                chat_id,
                []
            )


            if index < 0 or index >= len(files):

                await query.answer(
                    "File tidak ditemukan.",
                    show_alert=True
                )

                return


            file = files[index]


            await show_file_detail(
                query,
                file
            )

        except Exception as e:

            print(
                "FILE DETAIL ERROR:",
                repr(e)
            )

            await query.answer(
                "Gagal membuka file.",
                show_alert=True
            )

        return


    # =====================================================
    # MENU SEARCH
    # =====================================================

    if data == "menu:search":

        key = (
            query.message.chat_id,
            query.from_user.id
        )

        pending_actions[key] = {
            "action": "search"
        }


        keyboard = [
            [
                InlineKeyboardButton(
                    "❌ Batal",
                    callback_data="action:cancel"
                )
            ]
        ]


        await query.edit_message_text(
            "🔎 <b>CARI FILE</b>\n\n"
            "Silakan kirim nama atau kata "
            "yang ingin dicari.\n\n"
            "Contoh:\n"
            "<code>laporan</code>",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(
                keyboard
            )
        )

        return


    # =====================================================
    # MENU UPLOAD
    # =====================================================

    if data == "menu:upload":

        keyboard = [
            [
                InlineKeyboardButton(
                    "◀️ Kembali",
                    callback_data="menu:main"
                )
            ]
        ]


        await query.edit_message_text(
            "📤 <b>UPLOAD FILE</b>\n\n"
            "Kirim file langsung ke chat ini.\n\n"
            "Bot akan otomatis menentukan "
            "folder berdasarkan jenis file:\n\n"
            "📷 Foto\n"
            "🎥 Video\n"
            "📄 Dokumen\n"
            "🎵 Audio\n"
            "📦 Arsip\n"
            "📁 Lainnya",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(
                keyboard
            )
        )

        return


    # =====================================================
    # MENU HELP
    # =====================================================

    if data == "menu:help":

        keyboard = [
            [
                InlineKeyboardButton(
                    "◀️ Kembali",
                    callback_data="menu:main"
                )
            ]
        ]


        await query.edit_message_text(
            "📖 <b>BANTUAN</b>\n\n"
            "📤 Kirim file untuk upload.\n\n"
            "📁 Daftar File untuk melihat "
            "file berdasarkan kategori.\n\n"
            "🔎 Cari File untuk mencari "
            "berdasarkan nama.\n\n"
            "⚙️ Menu Admin hanya tersedia "
            "untuk administrator grup.",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(
                keyboard
            )
        )

        return


    # =====================================================
    # MENU ADMIN
    # =====================================================

    if data == "menu:admin":

        await show_admin_menu(
            query
        )

        return


    # =====================================================
    # STATISTIK
    # =====================================================

    if data == "admin:stats":

        await show_statistics(
            query
        )

        return


    # =====================================================
    # ADMIN RENAME
    # =====================================================

    if data == "admin:rename":

        keyboard = [
            [
                InlineKeyboardButton(
                    "📁 Pilih File",
                    callback_data="menu:list"
                )
            ],
            [
                InlineKeyboardButton(
                    "◀️ Kembali",
                    callback_data="menu:admin"
                )
            ]
        ]


        await query.edit_message_text(
            "✏️ <b>RENAME FILE</b>\n\n"
            "Pilih file terlebih dahulu "
            "dari daftar file.",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(
                keyboard
            )
        )

        return


    # =====================================================
    # ADMIN DELETE
    # =====================================================

    if data == "admin:delete":

        keyboard = [
            [
                InlineKeyboardButton(
                    "📁 Pilih File",
                    callback_data="menu:list"
                )
            ],
            [
                InlineKeyboardButton(
                    "◀️ Kembali",
                    callback_data="menu:admin"
                )
            ]
        ]


        await query.edit_message_text(
            "🗑️ <b>HAPUS FILE</b>\n\n"
            "Pilih file dari daftar.",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(
                keyboard
            )
        )

        return


    # =====================================================
    # RENAME FILE
    # =====================================================

    if data.startswith(
        "rename:"
    ):

        file_id = data.split(
            ":",
            1
        )[1]


        # Pastikan admin

        try:

            member = await query.message.chat.get_member(
                query.from_user.id
            )

            if member.status not in [
                "administrator",
                "creator"
            ]:

                await query.answer(
                    "⛔ Hanya administrator.",
                    show_alert=True
                )

                return

        except Exception:

            await query.answer(
                "Gagal memeriksa admin.",
                show_alert=True
            )

            return


        key = (
            query.message.chat_id,
            query.from_user.id
        )


        pending_actions[key] = {
            "action": "rename",
            "file_id": file_id
        }


        keyboard = [
            [
                InlineKeyboardButton(
                    "❌ Batal",
                    callback_data="action:cancel"
                )
            ]
        ]


        await query.edit_message_text(
            "✏️ <b>RENAME FILE</b>\n\n"
            "Silakan kirim nama file baru.\n\n"
            "Contoh:\n"
            "<code>laporan_final.pdf</code>",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(
                keyboard
            )
        )

        return


    # =====================================================
    # DELETE FILE
    # =====================================================

    if data.startswith(
        "delete:"
    ):

        file_id = data.split(
            ":",
            1
        )[1]


        # Pastikan admin

        try:

            member = await query.message.chat.get_member(
                query.from_user.id
            )

            if member.status not in [
                "administrator",
                "creator"
            ]:

                await query.answer(
                    "⛔ Hanya administrator.",
                    show_alert=True
                )

                return

        except Exception:

            await query.answer(
                "Gagal memeriksa admin.",
                show_alert=True
            )

            return


        # Cari nama file

        chat_id = query.message.chat_id

        files = file_cache.get(
            chat_id,
            []
        )


        file_name = "File"


        for file in files:

            if file.get("id") == file_id:

                file_name = file.get(
                    "name",
                    "File"
                )

                break


        safe_name = html.escape(
            file_name
        )


        keyboard = [
            [
                InlineKeyboardButton(
                    "🗑️ YA, HAPUS",
                    callback_data=f"confirm_delete:{file_id}"
                )
            ],
            [
                InlineKeyboardButton(
                    "❌ BATAL",
                    callback_data="action:cancel"
                )
            ]
        ]


        await query.edit_message_text(
            "⚠️ <b>KONFIRMASI PENGHAPUSAN</b>\n\n"
            f"📄 File:\n"
            f"<code>{safe_name}</code>\n\n"
            "File akan dihapus dari Google Drive.\n"
            "Apakah Anda yakin?",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(
                keyboard
            )
        )

        return


    # =====================================================
    # CONFIRM DELETE
    # =====================================================

    if data.startswith(
        "confirm_delete:"
    ):

        file_id = data.split(
            ":",
            1
        )[1]


        try:

            member = await query.message.chat.get_member(
                query.from_user.id
            )

            if member.status not in [
                "administrator",
                "creator"
            ]:

                await query.answer(
                    "⛔ Hanya administrator.",
                    show_alert=True
                )

                return


            delete_file(
                drive_service,
                file_id
            )


            # Hapus dari cache

            chat_id = query.message.chat_id

            if chat_id in file_cache:

                file_cache[chat_id] = [
                    file
                    for file in file_cache[chat_id]
                    if file.get("id") != file_id
                ]


            await query.edit_message_text(
                "✅ <b>File berhasil dihapus.</b>\n\n"
                "File sudah dihapus dari Google Drive.",
                parse_mode="HTML"
            )


        except Exception as e:

            print(
                "DELETE ERROR:",
                repr(e)
            )

            await query.edit_message_text(
                "❌ Gagal menghapus file.\n\n"
                f"<code>{html.escape(str(e))}</code>",
                parse_mode="HTML"
            )

        return


    # =====================================================
    # CANCEL
    # =====================================================

    if data == "action:cancel":

        key = (
            query.message.chat_id,
            query.from_user.id
        )

        pending_actions.pop(
            key,
            None
        )


        await show_main_menu(
            update,
            edit=True
        )

        return


    # =====================================================
    # CATEGORIES BACK
    # =====================================================

    if data == "menu:categories":

        await show_categories(
            query
        )

        return


# =========================================================
# TEXT INPUT
# =========================================================

async def text_input(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    if not update.message:
        return


    if not update.message.text:
        return


    key = (
        update.effective_chat.id,
        update.effective_user.id
    )


    action_data = pending_actions.get(
        key
    )


    if not action_data:
        return


    action = action_data.get(
        "action"
    )


    text = update.message.text.strip()


    # =====================================================
    # SEARCH
    # =====================================================

    if action == "search":

        pending_actions.pop(
            key,
            None
        )


        if not text:

            await update.message.reply_text(
                "❌ Kata pencarian tidak boleh kosong."
            )

            return


        try:

            files = search_files_by_categories(
                drive_service,
                DRIVE_FOLDER_ID,
                CATEGORIES,
                text
            )


            if not files:

                keyboard = [
                    [
                        InlineKeyboardButton(
                            "◀️ Menu",
                            callback_data="menu:main"
                        )
                    ]
                ]


                await update.message.reply_text(
                    "🔎 Tidak ditemukan file dengan "
                    f"kata <b>{html.escape(text)}</b>.",
                    parse_mode="HTML",
                    reply_markup=InlineKeyboardMarkup(
                        keyboard
                    )
                )

                return


            chat_id = update.effective_chat.id

            file_cache[chat_id] = files


            keyboard = []


            response = (
                "🔎 <b>HASIL PENCARIAN</b>\n\n"
                f"Kata: <code>{html.escape(text)}</code>\n\n"
            )


            for index, file in enumerate(
                files,
                start=1
            ):

                name = html.escape(
                    file.get(
                        "name",
                        "File"
                    )
                )

                category = file.get(
                    "category",
                    "Lainnya"
                )

                icon = CATEGORY_ICONS.get(
                    category,
                    "📁"
                )

                size = format_size(
                    file.get("size")
                )


                response += (
                    f"<b>{index}.</b> "
                    f"{icon} {name}\n"
                    f"   📦 {size}\n\n"
                )


                keyboard.append(
                    [
                        InlineKeyboardButton(
                            f"{index}. {file.get('name', 'File')[:30]}",
                            callback_data=f"file:{index - 1}"
                        )
                    ]
                )


                if index >= 30:
                    break


            keyboard.append(
                [
                    InlineKeyboardButton(
                        "🏠 Menu",
                        callback_data="menu:main"
                    )
                ]
            )


            await update.message.reply_text(
                response,
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(
                    keyboard
                )
            )


        except Exception as e:

            print(
                "SEARCH TEXT ERROR:",
                repr(e)
            )

            await update.message.reply_text(
                "❌ Gagal melakukan pencarian.\n\n"
                f"<code>{html.escape(str(e))}</code>",
                parse_mode="HTML"
            )


        return


    # =====================================================
    # RENAME
    # =====================================================

    if action == "rename":

        file_id = action_data.get(
            "file_id"
        )


        # Pastikan admin

        if not await is_admin(update):

            pending_actions.pop(
                key,
                None
            )

            await update.message.reply_text(
                "⛔ Hanya administrator yang "
                "dapat melakukan rename."
            )

            return


        if not text:

            await update.message.reply_text(
                "❌ Nama file tidak boleh kosong."
            )

            return


        try:

            result = rename_file(
                drive_service,
                file_id,
                text
            )


            pending_actions.pop(
                key,
                None
            )


            # Update cache

            chat_id = update.effective_chat.id

            files = file_cache.get(
                chat_id,
                []
            )


            for file in files:

                if file.get("id") == file_id:

                    file["name"] = result["name"]

                    break


            keyboard = [
                [
                    InlineKeyboardButton(
                        "📁 Daftar File",
                        callback_data="menu:list"
                    )
                ],
                [
                    InlineKeyboardButton(
                        "🏠 Menu Utama",
                        callback_data="menu:main"
                    )
                ]
            ]


            await update.message.reply_text(
                "✅ <b>File berhasil diubah.</b>\n\n"
                f"📄 Nama baru:\n"
                f"<code>{html.escape(result['name'])}</code>",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(
                    keyboard
                )
            )


        except Exception as e:

            print(
                "RENAME ERROR:",
                repr(e)
            )

            await update.message.reply_text(
                "❌ Gagal mengubah nama file.\n\n"
                f"<code>{html.escape(str(e))}</code>",
                parse_mode="HTML"
            )


        return


# =========================================================
# UPLOAD FILE
# =========================================================

async def handle_file(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    if not update.message:
        return


    file_name = None
    telegram_file = None
    mime_type = None


    # =====================================================
    # DOCUMENT
    # =====================================================

    if update.message.document:

        document = update.message.document

        file_name = document.file_name

        mime_type = document.mime_type

        telegram_file = await document.get_file()


    # =====================================================
    # PHOTO
    # =====================================================

    elif update.message.photo:

        photo = update.message.photo[-1]

        file_name = (
            f"photo_{photo.file_unique_id}.jpg"
        )

        mime_type = "image/jpeg"

        telegram_file = await photo.get_file()


    # =====================================================
    # VIDEO
    # =====================================================

    elif update.message.video:

        video = update.message.video

        file_name = (
            f"video_{video.file_unique_id}.mp4"
        )

        mime_type = video.mime_type

        telegram_file = await video.get_file()


    # =====================================================
    # AUDIO
    # =====================================================

    elif update.message.audio:

        audio = update.message.audio

        file_name = audio.file_name

        if not file_name:

            file_name = (
                f"audio_{audio.file_unique_id}.mp3"
            )

        mime_type = audio.mime_type

        telegram_file = await audio.get_file()


    else:

        return


    # =====================================================
    # KATEGORI
    # =====================================================

    category = get_file_category(
        file_name,
        mime_type
    )


    # =====================================================
    # AMBIL FOLDER KATEGORI
    # =====================================================

    from drive import get_or_create_folder

    category_folder = get_or_create_folder(
        drive_service,
        category,
        DRIVE_FOLDER_ID
    )


    category_folder_id = (
        category_folder["id"]
    )


    safe_name = html.escape(
        file_name
    )

    safe_category = html.escape(
        category
    )


    # =====================================================
    # STATUS
    # =====================================================

    status_message = await update.message.reply_text(
        f"⏳ Menyimpan "
        f"<b>{safe_name}</b>\n"
        f"📁 Folder: <b>{safe_category}</b>",
        parse_mode="HTML"
    )


    temp_path = None


    try:

        # =================================================
        # TEMPORARY FILE
        # =================================================

        temp_dir = tempfile.gettempdir()

        temp_path = os.path.join(
            temp_dir,
            file_name
        )


        # =================================================
        # DOWNLOAD TELEGRAM
        # =================================================

        await telegram_file.download_to_drive(
            temp_path
        )


        # =================================================
        # UPLOAD GOOGLE DRIVE
        # =================================================

        result = upload_file(
            drive_service,
            temp_path,
            file_name,
            category_folder_id
        )


        # =================================================
        # RESPONSE
        # =================================================

        await status_message.edit_text(
            "✅ <b>File berhasil disimpan!</b>\n\n"
            f"📄 Nama: <code>{safe_name}</code>\n"
            f"📁 Folder: <b>{safe_category}</b>\n"
            f"📦 Ukuran: "
            f"{format_size(result.get('size'))}",
            parse_mode="HTML"
        )


        print(
            f"UPLOAD BERHASIL: "
            f"{file_name} "
            f"→ {category}"
        )


    except Exception as e:

        print(
            "UPLOAD ERROR:",
            repr(e)
        )


        await status_message.edit_text(
            "❌ <b>Gagal menyimpan file.</b>\n\n"
            f"<code>{html.escape(str(e))}</code>",
            parse_mode="HTML"
        )


    finally:

        # =================================================
        # HAPUS TEMPORARY
        # =================================================

        if temp_path and os.path.exists(
            temp_path
        ):

            try:

                os.remove(
                    temp_path
                )

            except Exception as e:

                print(
                    "TEMP DELETE ERROR:",
                    repr(e)
                )


# =========================================================
# ERROR HANDLER
# =========================================================

async def error_handler(
    update: object,
    context: ContextTypes.DEFAULT_TYPE
):

    print(
        "BOT ERROR:",
        repr(context.error)
    )


# =========================================================
# MAIN
# =========================================================

def main():

    print(
        "==================================="
    )

    print(
        "Telegram Drive Bot"
    )

    print(
        "==================================="
    )

    print(
        "Bot sedang dijalankan..."
    )


    application = (
        Application.builder()
        .token(BOT_TOKEN)
        .build()
    )


    # =====================================================
    # COMMAND
    # =====================================================

    application.add_handler(
        CommandHandler(
            "start",
            start
        )
    )


    application.add_handler(
        CommandHandler(
            "help",
            help_command
        )
    )


    # =====================================================
    # CALLBACK BUTTON
    # =====================================================

    application.add_handler(
        CallbackQueryHandler(
            callback_handler
        )
    )


    # =====================================================
    # FILE
    # =====================================================

    application.add_handler(
        MessageHandler(
            filters.Document.ALL,
            handle_file
        )
    )


    application.add_handler(
        MessageHandler(
            filters.PHOTO,
            handle_file
        )
    )


    application.add_handler(
        MessageHandler(
            filters.VIDEO,
            handle_file
        )
    )


    application.add_handler(
        MessageHandler(
            filters.AUDIO,
            handle_file
        )
    )


    # =====================================================
    # TEXT INPUT
    # =====================================================

    application.add_handler(
        MessageHandler(
            filters.TEXT
            & ~filters.COMMAND,
            text_input
        )
    )


    # =====================================================
    # ERROR
    # =====================================================

    application.add_error_handler(
        error_handler
    )


    # =====================================================
    # START BOT
    # =====================================================

    application.run_polling()


# =========================================================
# PROGRAM START
# =========================================================

if __name__ == "__main__":

    main()