# Kiểm thử migration trên schema và dữ liệu của bản cũ

Ứng dụng Android viết bằng **Kotlin và Jetpack Compose** thường không bắt đầu từ một cơ sở dữ liệu trống. Sau khi người dùng đã lưu hàng trăm ghi chú bằng **Room**, nhóm phát triển có thể đổi cấu trúc bảng, thêm cột, thay khóa chính hoặc thêm quan hệ ảnh đính kèm. Nếu bản nâng cấp chỉ chạy được trên máy cài mới mà làm mất ghi chú của người dùng cũ, tính năng mới dù đẹp vẫn thất bại. **Kiểm thử migration** phải xác nhận được cả hai việc: **schema đích đúng với phiên bản Room mới** và **những bản ghi thuộc phiên bản cũ được chuyển sang mà không mất hay gán sai ý nghĩa**.

Bài thuộc chương **Kiểm thử dữ liệu**, tập trung vào việc dựng database từ **schema và dữ liệu của phiên bản cũ**, chạy migration thật rồi kiểm tra kết quả. Ví dụ xuyên suốt là một sổ tay offline-first: bản v1 chỉ có `noteId` làm khóa ghi chú; bản v2 cần khóa ghép `(accountId,noteId)`, thêm cờ yêu thích và cập nhật khóa ngoại của ảnh đính kèm. Các đoạn mã dùng Room/Kotlin, kiểm thử instrumented trên thiết bị/emulator, và liên hệ với ViewModel/Compose/WorkManager khi người dùng nâng cấp ứng dụng đang có dữ liệu.

## 1. Mục tiêu và phạm vi kiểm thử

Sau bài học, bạn có thể:

1. Phân biệt **kiểm thử schema** với **kiểm thử bảo toàn dữ liệu và ngữ nghĩa** sau migration.
2. Giữ các file JSON schema **do Room xuất thật** theo từng version, thay vì tự viết một cơ sở dữ liệu giả chỉ giống phiên bản hiện tại.
3. Khởi tạo database phiên bản cũ bằng `MigrationTestHelper.createDatabase()`, chèn **fixture v1**, rồi gọi `runMigrationsAndValidate()` để kiểm tra Room schema phiên bản mới.
4. Viết migration thủ công an toàn khi thay khóa chính từ `noteId` sang `(accountId,noteId)` và cập nhật foreign key ghép của bảng ảnh.
5. Kiểm tra **số bản ghi, giá trị cũ, cột mặc định, khóa chính, index, foreign key, cascade và khả năng đọc qua DAO mới**.
6. Phân biệt việc chuyển dữ liệu sang một **namespace legacy** với hành động tự động gán dữ liệu cho một tài khoản chưa được xác minh.
7. Phát hiện các lỗi thường bị bỏ qua: `fallbackToDestructiveMigration()` xóa dữ liệu, bản ghi orphan, trùng khóa, null/default sai, sai thứ tự migration và callback/work nền chạy khi dữ liệu chưa sẵn sàng.
8. Thiết kế test cho **đường nâng cấp nhiều version**, database trống, Unicode, lỗi giữa transaction, account collision và những thay đổi đi kèm của Room.
9. Đưa migration test vào CI và mô tả **PASS/FAIL/INCONCLUSIVE** dựa trên bằng chứng dữ liệu trước/sau, không chỉ dựa vào việc app khởi động.

**Giả định của ví dụ:** bản v1 là ứng dụng sổ tay **chỉ có một chủ dữ liệu cục bộ**, chưa có hệ thống đăng nhập nhiều tài khoản. Bản v2 bổ sung đăng nhập, nhưng migration chạy khi có thể **chưa có phiên người dùng đã xác thực**. Do đó dữ liệu cũ được gắn vào namespace **`legacy-local`** để chờ một bước claim theo chính sách sau đăng nhập, **không tự biến thành dữ liệu của tài khoản đang hiển thị**. Nếu sản phẩm v1 vốn đã có nhiều chủ sở hữu nhưng không lưu owner, không thể suy ra owner an toàn chỉ từ `noteId`; cần kế hoạch phục hồi/xác minh riêng trước phát hành.

## 2. Hai loại hợp đồng phải đồng thời đúng

Kiểm thử chỉ dùng `SELECT COUNT(*)` sau nâng cấp có thể bỏ sót sai cột và sai quan hệ. Kiểm thử chỉ thấy schema đích được Room chấp nhận cũng có thể bỏ sót **bản ghi đã biến mất**.

| Lớp kiểm tra | Câu hỏi | Ví dụ sai mà lớp khác có thể không phát hiện |
| --- | --- | --- |
| **Schema v2** | Bảng/cột/type/nullability/PK/FK/index/default có đúng mô hình `@Entity` hiện tại không? | Thiếu index `(accountId,updatedAtMs,noteId)` dù các hàng vẫn tồn tại. |
| **Dữ liệu v1 → v2** | Từng ghi chú và ảnh cũ có giữ title, content, timestamp, liên kết và chủ sở hữu chờ claim không? | Migration tạo đúng schema v2 nhưng `DELETE` mất ghi chú chứa ký tự đặc biệt. |
| **Ngữ nghĩa** | Điều gì được phép thay đổi, điều gì tuyệt đối không? | Gán tất cả ghi chú v1 cho `acct-B` chỉ vì B đăng nhập sau upgrade. |
| **Tính nguyên tử** | Nếu migration lỗi giữa chừng, có để database chỉ chuyển được nửa cấu trúc không? | Đã drop bảng cũ nhưng bảng mới chưa tạo xong; người dùng mất dữ liệu. |
| **Tương thích runtime** | DAO/Repository/Flow của Room v2 có đọc được dữ liệu đã migrate không? | SQL trả hàng nhưng app query theo account mới nên không nhìn thấy dữ liệu chờ claim. |
| **Tích hợp** | ViewModel, WorkManager và UI khởi động ra sao khi database đang upgrade/chưa claim? | Worker chạy upload outbox trước khi user xác nhận owner, gửi nhầm tài khoản. |

### 2.1. Tiêu chí thành công viết trước code

Từ schema v1 và fixture bên dưới, migration v1 → v2 **chỉ được**:

- Tạo thêm cột `accountId = "legacy-local"` và `favorite = false` cho ghi chú cũ.
- Giữ **nguyên văn** `noteId`, `title`, `content`, `updatedAtMs`, kể cả Unicode, xuống dòng, dấu nháy và timestamp bằng 0.
- Giữ từng ảnh đính kèm cũ, không đổi `attachmentId`, `noteId`, `mimeType` hay `localPath`.
- Chuyển quan hệ ảnh thành foreign key ghép `(accountId,noteId)` và kiểm tra bằng `PRAGMA foreign_key_check`.
- Thêm index truy vấn đúng account/time và index cho foreign key ảnh.
- Không chạy migration destructively và không tự kết luận dữ liệu thuộc `acct-A` chỉ vì user đang đăng nhập A.

**Kỳ vọng số lượng của fixture:** v1 có **3 ghi chú**, **3 ảnh**, trong đó `note-01` có hai ảnh và `note-02` có một ảnh; `note-03` không có ảnh. Sau migration phải vẫn có **3 ghi chú/3 ảnh**, thêm default mới và liên kết không bị đổi. Mỗi ca lỗi/bài tập ở cuối là **độc lập**, không tự cộng bản ghi từ ca này sang ca khác.

### 2.2. Một sơ đồ bản cũ sang bản mới

```text
ROOM v1 (version=1)                  ROOM v2 (version=2)

notes                                notes
  noteId TEXT PK         ──┐           accountId TEXT ──┐ COMPOSITE PK
  title TEXT               │           noteId TEXT    ───┘
  content TEXT             ├──►        title TEXT
  updatedAtMs INTEGER      │           content TEXT
                            │           updatedAtMs INTEGER
attachments                │           favorite INTEGER NOT NULL DEFAULT 0
  attachmentId TEXT PK      │
  noteId TEXT ──FK──────────┘         attachments
  mimeType TEXT                         accountId TEXT ───┐ COMPOSITE PK
  localPath TEXT                        attachmentId TEXT ┘
                                        noteId TEXT
                                        mimeType TEXT
                                        localPath TEXT
                                        FK (accountId,noteId) → notes(...)

v1 không biết accountId → sử dụng legacy-local, CHƯA gán acct-A
```

## 3. Đóng băng schema v1 thật trước khi sửa entity

Một bài kiểm thử migration chỉ có giá trị nếu schema cũ đúng với **bản app đã từng phát hành**. Với Room, hãy bật `exportSchema=true` và lưu các file JSON schema được annotation processor/KSP tạo ra. Đừng tự dựng file JSON mô phỏng v1 từ ký ức sau khi đã sửa entity lên v2, vì rất dễ thiếu index, affinity, nullability hoặc foreign key lịch sử.

### 3.1. Schema v1 của ví dụ

Bản v1 có hai bảng, đều tạo bởi Room:

```sql
-- Cấu trúc minh họa từ Room v1, không phải lệnh để
-- chạy thay cho MigrationTestHelper.createDatabase().
CREATE TABLE IF NOT EXISTS notes (
    noteId TEXT NOT NULL PRIMARY KEY,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    updatedAtMs INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS attachments (
    attachmentId TEXT NOT NULL PRIMARY KEY,
    noteId TEXT NOT NULL,
    mimeType TEXT NOT NULL,
    localPath TEXT NOT NULL,
    FOREIGN KEY (noteId)
        REFERENCES notes(noteId)
        ON DELETE CASCADE
        ON UPDATE NO ACTION
);

CREATE INDEX index_attachments_noteId
    ON attachments(noteId);
```

**Quan trọng:** SQL trên chỉ giúp **đọc hợp đồng cũ**. Trong test thật, `createDatabase(TEST_DB,1)` đọc exported JSON schema v1 của Room và tạo database bằng bản schema đó; không tự gọi SQL `CREATE TABLE` trên một database rỗng rồi nhận là đã kiểm thử migration đúng phiên bản phát hành.

### 3.2. Dữ liệu cố định của bản cũ

| Bảng | ID | Nội dung liên quan | Giá trị cần giữ |
| --- | --- | --- | --- |
| `notes` | `note-01` | Title “Đi chợ”, content “Sữa và bánh mì” | `updatedAtMs=1700000000000` |
| `notes` | `note-02` | Title “Công việc”, content có dấu nháy và newline | `updatedAtMs=0` |
| `notes` | `note-03` | Title “Ảnh 📷”, content “Ghi chú không ảnh” | `updatedAtMs=1700000000123` |
| `attachments` | `att-01` | Ảnh của `note-01`, MIME `image/jpeg` | Path `images/a.jpg` |
| `attachments` | `att-02` | Ảnh thứ hai của `note-01`, `image/png` | Path `images/b.png` |
| `attachments` | `att-03` | Ảnh của `note-02`, `image/webp` | Path `images/c.webp` |

Những timestamp trên là dữ liệu minh họa có chủ ý, **không phải thời điểm hiện tại**. Các `localPath` là đường dẫn **tương đối trong app-private storage**, được lưu để kiểm tra mapping; bài này **không đọc ảnh thật** hoặc giả định file ngoài filesystem vẫn còn nếu người dùng đã tự xóa data.

### 3.3. Bất biến trước/sau được định lượng

| Kiểm tra | Trước migration (v1) | Sau migration (v2) |
| --- | --- | --- |
| Số ghi chú | 3 | 3 |
| Số ảnh | 3 | 3 |
| note-01.title | “Đi chợ” | “Đi chợ” |
| note-02.updatedAtMs | 0 | 0 |
| note-03.title | “Ảnh 📷” | “Ảnh 📷” |
| note-01 số ảnh | 2 | 2 |
| favorite mới | Không có | `false` / SQLite 0 cho cả 3 |
| accountId mới | Không có | `legacy-local` cho cả 6 row |
| Foreign key | `attachments.noteId → notes.noteId` | Ghép `(accountId,noteId)`, không có orphan |
| Schema version | 1 | 2 |

Chỉ cần một giá trị sai cũng phải đánh **FAIL**, dù Room báo migration thành công và số hàng vẫn bằng 3.

## 4. Thiết kế schema đích v2 bằng Room Entity

Bản v2 đặt khóa chính theo `accountId + noteId`, phục vụ sổ tay nhiều tài khoản và offline cache. Ảnh cũng có khóa ghép riêng `(accountId,attachmentId)` và foreign key ghép tới ghi chú, với `ON DELETE CASCADE` và `ON UPDATE CASCADE` để hỗ trợ một bước **claim namespace legacy** theo chính sách.

### 4.1. NoteEntity v2

```kotlin
// com.example.notes.data.NoteEntity.kt
package com.example.notes.data

import androidx.room.ColumnInfo
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"],
    indices = [
        Index(value = ["accountId", "updatedAtMs", "noteId"])
    ]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val content: String,
    val updatedAtMs: Long,
    @ColumnInfo(defaultValue = "0")
    val favorite: Boolean = false
)
```

`@ColumnInfo(defaultValue="0")` mô tả **SQL DEFAULT** của cột mới; nó khác với `val favorite: Boolean = false` là **giá trị mặc định của constructor Kotlin**. Nếu Room mong schema có default 0, migration cũng phải tạo cột có `DEFAULT 0`, không chỉ set mọi row cũ về 0 rồi bỏ default khỏi DDL.

### 4.2. AttachmentEntity v2

```kotlin
// com.example.notes.data.AttachmentEntity.kt
package com.example.notes.data

import androidx.room.Entity
import androidx.room.ForeignKey
import androidx.room.Index

@Entity(
    tableName = "attachments",
    primaryKeys = ["accountId", "attachmentId"],
    foreignKeys = [
        ForeignKey(
            entity = NoteEntity::class,
            parentColumns = ["accountId", "noteId"],
            childColumns = ["accountId", "noteId"],
            onDelete = ForeignKey.CASCADE,
            onUpdate = ForeignKey.CASCADE
        )
    ],
    indices = [
        Index(value = ["accountId", "noteId"])
    ]
)
data class AttachmentEntity(
    val accountId: String,
    val attachmentId: String,
    val noteId: String,
    val mimeType: String,
    val localPath: String
)
```

**Lưu ý bảo mật:** khóa ghép ngăn một attachment tham chiếu **nhầm ghi chú tài khoản khác trong cơ sở dữ liệu**. Nó không thay thế authorization backend, không xác minh owner thực từ tên account và không biến `legacy-local` thành account đăng nhập hợp lệ.

### 4.3. DAO và database v2

```kotlin
// com.example.notes.data.NotesDao.kt
package com.example.notes.data

import androidx.room.Dao
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NotesDao {
    @Query("""
        SELECT * FROM notes
        WHERE accountId = :accountId
        ORDER BY updatedAtMs DESC, noteId ASC
    """)
    fun observeByAccount(accountId: String): Flow<List<NoteEntity>>

    @Query("""
        SELECT * FROM notes
        WHERE accountId = :accountId AND noteId = :noteId
        LIMIT 1
    """)
    suspend fun find(accountId: String, noteId: String): NoteEntity?

    @Query("""
        SELECT * FROM attachments
        WHERE accountId = :accountId AND noteId = :noteId
        ORDER BY attachmentId
    """)
    fun observeAttachments(
        accountId: String,
        noteId: String
    ): Flow<List<AttachmentEntity>>
}
```

```kotlin
// com.example.notes.data.NotesDatabase.kt
package com.example.notes.data

import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        NoteEntity::class,
        AttachmentEntity::class
    ],
    version = 2,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun notesDao(): NotesDao
}
```

**Các snippet là phần lõi để học:** app thật có thêm DAO cập nhật/outbox, dependency injection, `Room.databaseBuilder()` và migration registration. Test migration quan tâm chính xác việc **entity v2 và SQL migration tạo cùng một schema**; nếu bảng còn thiếu cột/index/foreign key, `runMigrationsAndValidate()` phải phát hiện thay vì sửa expected schema cho test dễ qua.

## 5. Viết Migration(1, 2) theo thứ tự không làm mất dữ liệu con

SQLite không hỗ trợ sửa trực tiếp mọi thành phần của bảng cũ bằng một lệnh `ALTER TABLE` đơn giản. Khi thay khóa chính và khóa ngoại, một cách rõ ràng là **tạo bảng mới → sao chép dữ liệu → xóa bảng cũ → đổi tên bảng mới → tạo lại index**. Bài dùng một **bảng staging cho attachments không có foreign key** để tránh phụ thuộc vào chi tiết sửa tên foreign key khi rename trên các phiên bản SQLite khác nhau.

### 5.1. Trình tự an toàn

```text
Room mở database v1 và bắt đầu transaction migration
    │
    ├── CREATE notes_new v2
    ├── INSERT ... SELECT từ notes v1, accountId='legacy-local'
    │
    ├── CREATE attachments_stage (không FK, chỉ staging)
    ├── INSERT ... SELECT từ attachments v1, thêm accountId
    │
    ├── DROP attachments v1 (bảng con trước)
    ├── DROP notes v1 (bảng cha sau)
    │
    ├── RENAME notes_new → notes
    ├── CREATE INDEX notes(accountId,updatedAtMs,noteId)
    │
    ├── CREATE attachments v2 với FK ghép trỏ notes mới
    ├── INSERT ... SELECT từ attachments_stage
    ├── DROP attachments_stage
    └── CREATE INDEX attachments(accountId,noteId)

Room xác minh schema/identity hash và commit transaction
    │
    ├── Thành công → v2 chứa đủ dữ liệu và quan hệ
    └── Exception → rollback transaction, KHÔNG fallback destructive
```

**Quy tắc cốt lõi:** **drop bảng con trước bảng cha cũ**. Khi `attachments` còn foreign key `ON DELETE CASCADE` tới `notes`, drop bảng cha v1 khi vẫn còn bảng con có thể kích hoạt hành vi FK làm mất dữ liệu hoặc khiến migration thất bại. Không thử `PRAGMA foreign_keys=OFF` ngay giữa transaction migration như cách chữa tạm: SQLite không thay đổi hiệu lực FK bằng PRAGMA này trong một transaction đang mở.

### 5.2. Code migration đầy đủ cho sơ đồ ví dụ

```kotlin
// com.example.notes.data.Migrations.kt
package com.example.notes.data

import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

val MIGRATION_1_2 = object : Migration(1, 2) {
    override fun migrate(db: SupportSQLiteDatabase) {
        // 1. Bảng notes v2, chưa thay thế notes v1.
        db.execSQL("""
            CREATE TABLE notes_new (
                accountId TEXT NOT NULL,
                noteId TEXT NOT NULL,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                updatedAtMs INTEGER NOT NULL,
                favorite INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY(accountId, noteId)
            )
        """.trimIndent())

        // 2. Copy giá trị v1 nguyên văn; owner chưa xác minh.
        db.execSQL("""
            INSERT INTO notes_new (
                accountId, noteId, title, content,
                updatedAtMs, favorite
            )
            SELECT
                'legacy-local', noteId, title, content,
                updatedAtMs, 0
            FROM notes
        """.trimIndent())

        // 3. Tạo staging ảnh không có FK trước khi drop bảng cũ.
        db.execSQL("""
            CREATE TABLE attachments_stage (
                accountId TEXT NOT NULL,
                attachmentId TEXT NOT NULL,
                noteId TEXT NOT NULL,
                mimeType TEXT NOT NULL,
                localPath TEXT NOT NULL,
                PRIMARY KEY(accountId, attachmentId)
            )
        """.trimIndent())

        // 4. Copy mọi ảnh, giữ nguyên noteId, ID và path.
        db.execSQL("""
            INSERT INTO attachments_stage (
                accountId, attachmentId, noteId,
                mimeType, localPath
            )
            SELECT
                'legacy-local', attachmentId, noteId,
                mimeType, localPath
            FROM attachments
        """.trimIndent())

        // 5. Drop con rồi cha, sau khi đã copy cả hai.
        db.execSQL("DROP TABLE attachments")
        db.execSQL("DROP TABLE notes")

        // 6. Đưa notes mới vào tên thật và tạo index v2.
        db.execSQL("ALTER TABLE notes_new RENAME TO notes")
        db.execSQL("""
            CREATE INDEX index_notes_accountId_updatedAtMs_noteId
            ON notes(accountId, updatedAtMs, noteId)
        """.trimIndent())

        // 7. Bảng ảnh v2 với foreign key đúng cặp tài khoản/note.
        db.execSQL("""
            CREATE TABLE attachments (
                accountId TEXT NOT NULL,
                attachmentId TEXT NOT NULL,
                noteId TEXT NOT NULL,
                mimeType TEXT NOT NULL,
                localPath TEXT NOT NULL,
                PRIMARY KEY(accountId, attachmentId),
                FOREIGN KEY(accountId, noteId)
                    REFERENCES notes(accountId, noteId)
                    ON UPDATE CASCADE
                    ON DELETE CASCADE
            )
        """.trimIndent())

        db.execSQL("""
            INSERT INTO attachments (
                accountId, attachmentId, noteId,
                mimeType, localPath
            )
            SELECT
                accountId, attachmentId, noteId,
                mimeType, localPath
            FROM attachments_stage
        """.trimIndent())

        db.execSQL("DROP TABLE attachments_stage")
        db.execSQL("""
            CREATE INDEX index_attachments_accountId_noteId
            ON attachments(accountId, noteId)
        """.trimIndent())
    }
}
```

**Giới hạn chủ đích:** SQL trên đúng với **schema v1 của ví dụ**; nếu bản đã phát hành có tên cột khác, index khác, trường nullable, trigger hoặc dữ liệu JSON khác, phải đối chiếu exported schema v1 thật rồi điều chỉnh. **Không** biến migration thành “nếu lỗi thì drop mọi bảng” để test đi qua.

### 5.3. Vì sao không ALTER TABLE chỉ để thêm accountId?

```sql
-- KHÔNG ĐỦ nếu cần đổi PK và FK như đề bài:
ALTER TABLE notes
ADD COLUMN accountId TEXT NOT NULL DEFAULT 'legacy-local';
```

Lệnh này có thể thêm cột, nhưng **không đổi khóa chính từ noteId sang cặp (accountId,noteId)**, không tạo khóa ngoại ghép cho attachments và không bảo đảm index mới. Các app dùng Room sẽ phát hiện sự khác biệt schema khi mở v2. Khi thay đổi ràng buộc cấu trúc, hãy chọn giải pháp rebuild có kiểm thử cả dữ liệu con.

### 5.4. Tính nguyên tử và các giả định

Migration do Room chạy như một phần của quá trình nâng cấp database có transaction tương ứng. Một exception trong `migrate()` hoặc validation phải khiến quá trình mở database **thất bại/rollback**, không cho UI im lặng dùng database nửa chừng. Không tự gọi `beginTransaction()/endTransaction()` tùy tiện bên trong migration nếu Room đã quản lý transaction.

Để tăng độ an toàn ở production:

- Có **đủ dung lượng trống** cho bảng cũ và staging trong quá trình copy; thiết bị gần đầy có thể ném lỗi.
- Không migrate khi logic khác đang truy cập database bằng cách bỏ qua Room/khóa đồng bộ của ứng dụng.
- Không đặt công việc mạng hoặc cập nhật server trong `migrate()`: migration phải **thuần local database**, có thể chạy lặp trong môi trường kiểm thử và không phụ thuộc token hay API ngoài.
- Không giữ ảnh bitmap trong RAM khi migration chỉ đổi metadata đường dẫn; kiểm thử dữ liệu file riêng nếu có đổi storage.
- Khi schema cũ có trigger/FTS/view khác ví dụ, phải tái tạo đúng và test sự hiện diện/hoạt động; bài này không giả vờ cover thành phần chưa có trong fixture.

## 6. AccountId mới và vấn đề ownership không thể đoán từ SQLite

Vì v1 chưa có tài khoản, migration sử dụng namespace `legacy-local` cho cả note và attachment. Đây là **cách giữ dữ liệu không mất**, không phải cách chứng minh tài khoản A là chủ dữ liệu.

### 6.1. Phân biệt hai bước rõ ràng

1. **Migration v1 → v2:** thực hiện khi Room mở database, hoàn toàn offline, không cần đăng nhập; giữ dữ liệu trong `legacy-local`.
2. **Claim dữ liệu sau xác thực:** user đăng nhập, ứng dụng kiểm tra đúng chính sách chủ sở hữu thiết bị/dữ liệu cũ, hỏi xác nhận nếu cần, sau đó trong **một transaction** chuyển namespace sang account hợp lệ.

Nếu app v1 là một **máy dùng chung cho nhiều người** mà chưa lưu phân biệt ownership, một câu hỏi UX hoặc đăng nhập đơn thuần có thể **chưa đủ** để xác minh chủ dữ liệu. Trong trường hợp đó **không tự claim**; cần phương án phục hồi có consent/authorization hoặc để dữ liệu legacy riêng tới khi xử lý.

### 6.2. ON UPDATE CASCADE cho FK ghép giúp đổi namespace

Sau khi đã xác minh `acct-A` được phép nhận dữ liệu legacy, một transaction có thể đổi accountId ghi chú:

```sql
-- Ví dụ minh họa, chỉ chạy sau khi xác minh ownership,
-- kiểm tra xung đột khóa và trong transaction có kiểm soát:
UPDATE notes
SET accountId = 'acct-A'
WHERE accountId = 'legacy-local';
```

Với FK `ON UPDATE CASCADE` trong v2, khi `notes.accountId` đổi, những hàng `attachments.accountId` tương ứng cũng được cập nhật. **Không** chạy câu SQL này tự động trong `migrate()` dựa vào một SharedPreferences `lastAccountId` hoặc tên người đang mở màn.

### 6.3. Phải xét collision trước khi claim

Giả sử `acct-A` đã có một ghi chú cloud `note-01`, và legacy cũng có `note-01`. Nếu chạy `UPDATE` trực tiếp, cặp `(acct-A,note-01)` sẽ bị trùng PK. Đây là **xung đột nghiệp vụ** chứ không phải lý do được phép `INSERT OR REPLACE` làm mất bản cloud/local.

Các cách xử lý có thể được sản phẩm lựa chọn:

- Giữ legacy riêng rồi yêu cầu user xem/đặt lại ID cho bản nhập vào account.
- Tạo ID ghi chú mới có mapping minh bạch **cả attachments, outbox, deep links**; không chỉ sửa một bảng.
- Cho user so sánh/merge nếu nội dung thực sự tương ứng.
- Dừng claim khi không có cách giải quyết an toàn.

Khi test migration, **đừng** so sánh bằng `SELECT ... WHERE accountId='acct-A'` trước khi bước claim được thực hiện, rồi kết luận “migration làm mất dữ liệu”: dữ liệu đang có chủ đích ở `legacy-local` và phải được kiểm tra theo scope đó.

### 6.4. Chặn worker upload dữ liệu chưa có owner

Worker của WorkManager không nên quét tất cả `notes` rồi gửi với bearer token đang đăng nhập. Sau migration, dữ liệu `legacy-local` phải **không tự đi lên server dưới token B** khi một người khác đăng nhập.

```kotlin
// Pseudocode chính sách repository/sync sau migration.
// val currentSession = sessions.current()
// if (note.accountId == "legacy-local") {
//     return WaitingForOwnerClaim
// }
// if (note.accountId != currentSession?.accountId) {
//     return WaitingForCorrectAccount
// }
// uploadUsingAuthorizedSession(note)
```

**Điểm test:** migration thành công nhưng WorkManager tự upload legacy vào account hiện tại vẫn là một **lỗi nghiêm trọng**. Kiểm thử dữ liệu đúng phải phối hợp với test policy của repository, không chỉ Room schema.

## 7. Chuẩn bị exported schemas và MigrationTestHelper

Room có thư viện kiểm thử chuyên dụng **`androidx.room:room-testing`**. `MigrationTestHelper` tạo database theo **schema JSON của version cũ**, chạy các migration và so sánh schema cuối với schema đã xuất ra của version đích.

### 7.1. Phải lưu JSON của v1 trước khi sửa thành v2

Thứ tự làm dự án thật:

1. Checkout commit/tag của **app v1 đã phát hành**.
2. Xác minh `@Database(version=1, exportSchema=true)`.
3. Build/generate schema bằng Room KSP/KAPT phù hợp; giữ file **`1.json`** do Room xuất.
4. Commit schema đó vào version control **trước khi** chỉnh entity/version.
5. Chuyển sang code v2, đổi `version=2`, khai báo entity v2 và build sinh **`2.json`**.
6. Commit cả `1.json` và `2.json`; **không ghi đè `1.json` bằng schema được tự dựng từ v2**.
7. Viết `MIGRATION_1_2` và test gọi helper với database v1.

Ví dụ cấu trúc **tên file JSON**, không phải tài liệu khác worker cần mở:

```text
app/
├── schemas/
│   └── com.example.notes.data.NotesDatabase/
│       ├── 1.json     ← do Room v1 xuất khi build v1
│       └── 2.json     ← do Room v2 xuất khi build v2
└── src/
    ├── main/...
    └── androidTest/.../NotesMigrationTest.kt
```

Nếu không còn `1.json`, ưu tiên lấy từ git/tag/release đúng bản đã phát hành rồi generate lại bằng **source v1**. Không sửa JSON bằng tay để qua validation. Trong bài này hai JSON là **điều kiện chuẩn bị dự án**, chứ worker không tạo file ngoài hai đường dẫn đã giao.

### 7.2. Cấu hình build minh họa (Kotlin DSL + KSP)

```kotlin
// app/build.gradle.kts — trích đoạn, version là placeholder.
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("com.google.devtools.ksp")
}

android {
    // Các cấu hình khác như namespace, compileSdk, defaultConfig...
    sourceSets.getByName("androidTest").assets.srcDirs(
        "$projectDir/schemas"
    )
}

ksp {
    arg("room.schemaLocation", "$projectDir/schemas")
}

dependencies {
    implementation("androidx.room:room-runtime:<room-version>")
    implementation("androidx.room:room-ktx:<room-version>")
    ksp("androidx.room:room-compiler:<room-version>")
    androidTestImplementation("androidx.room:room-testing:<room-version>")
    androidTestImplementation("androidx.test:runner:<runner-version>")
    androidTestImplementation("androidx.test.ext:junit:<junit-version>")
    androidTestImplementation("androidx.test:core:<core-version>")
}
```

**Lưu ý kỹ thuật:** các placeholder `<...-version>` phải thay bằng version tương thích của dự án, code không build nguyên xi. Với Room mới, plugin `androidx.room` có cấu hình `schemaDirectory(...)` giúp quản lý schema theo build variant; nếu dự án dùng plugin đó, hãy theo tài liệu/version hiện hành để **không cấu hình hai đường schema cạnh tranh nhau**. Với KAPT thay KSP, cấu hình annotation processor argument sẽ khác. Đích cuối phải là:

- Room processor **xuất schemas** đúng nơi dự kiến.
- Test assets chứa toàn bộ schema lịch sử mà helper cần.
- JSON được **commit** và kiểm soát thay đổi qua code review.

### 7.3. Phân biệt database tên test với database production

```kotlin
private const val MIGRATION_DB = "test-migration-1-to-2.db"
```

Tên này là **database tạm của instrumented test**. Không cho test sử dụng trực tiếp database production của người dùng. Test có thể xóa file riêng của nó trước/sau mỗi case; tuyệt đối không gọi `context.deleteDatabase("notes-production.db")` để “làm sạch” một test.

### 7.4. API quan trọng của helper

| API | Chức năng | Điều không tự làm |
| --- | --- | --- |
| `createDatabase(name, 1)` | Tạo database có schema version 1 từ exported JSON. | Không tự sinh dữ liệu thật của người dùng; test phải chèn fixture. |
| `runMigrationsAndValidate(name, 2, true, MIGRATION_1_2)` | Chạy đường migration tới v2 và kiểm tra schema đích; `true` yêu cầu kiểm tra bảng bị bỏ ngoài dự kiến. | Không tự khẳng định mọi title/attachment cũ còn nguyên. |
| `SupportSQLiteDatabase.query(...)` | Đọc row thực sau migration và PRAGMA. | Không tự so với expected nếu test không viết assertion. |
| `Room.databaseBuilder(...).addMigrations(...)` | Mở database thật bằng Room v2 với migration đã đăng ký. | Không thay test migration từ schema cũ nếu bạn chỉ mở database trống. |

Khi viết test, dùng `androidTest` trên **emulator/thiết bị Android** vì SQLite framework/hành vi database là một phần cần kiểm tra. JVM unit test thuần Kotlin phù hợp cho logic chuẩn hóa dữ liệu nhưng không thay toàn bộ test SQLite/Room migration thực.

## 8. Kiểm thử migration v1 → v2 bằng fixture và assertion đầy đủ

### 8.1. Tạo database v1 và chèn đúng dữ liệu cũ

Một file instrumented test có thể định nghĩa các helper sau. Những `INSERT` sử dụng bind arguments để tránh lỗi do dấu nháy trong nội dung ghi chú.

```kotlin
// src/androidTest/.../NotesMigrationTest.kt
package com.example.notes.data

import android.content.Context
import androidx.room.testing.MigrationTestHelper
import androidx.sqlite.db.SupportSQLiteDatabase
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NotesMigrationTest {
    @get:Rule
    val helper = MigrationTestHelper(
        InstrumentationRegistry.getInstrumentation(),
        NotesDatabase::class.java
    )

    private val context =
        ApplicationProvider.getApplicationContext<Context>()

    private fun createAndSeedVersion1(name: String) {
        // Chỉ xóa database của test, không đụng dữ liệu production.
        context.deleteDatabase(name)
        val oldDb = helper.createDatabase(name, 1)
        try {
            oldDb.execSQL(
                "INSERT INTO notes " +
                    "(noteId,title,content,updatedAtMs) " +
                    "VALUES (?,?,?,?)",
                arrayOf(
                    "note-01", "Đi chợ", "Sữa và bánh mì",
                    1700000000000L
                )
            )
            oldDb.execSQL(
                "INSERT INTO notes " +
                    "(noteId,title,content,updatedAtMs) " +
                    "VALUES (?,?,?,?)",
                arrayOf(
                    "note-02", "Công việc",
                    "Đặt vé 'sớm'\nNhắc bạn", 0L
                )
            )
            oldDb.execSQL(
                "INSERT INTO notes " +
                    "(noteId,title,content,updatedAtMs) " +
                    "VALUES (?,?,?,?)",
                arrayOf(
                    "note-03", "Ảnh 📷",
                    "Ghi chú không ảnh", 1700000000123L
                )
            )
            oldDb.execSQL(
                "INSERT INTO attachments " +
                    "(attachmentId,noteId,mimeType,localPath) " +
                    "VALUES (?,?,?,?)",
                arrayOf(
                    "att-01", "note-01",
                    "image/jpeg", "images/a.jpg"
                )
            )
            oldDb.execSQL(
                "INSERT INTO attachments " +
                    "(attachmentId,noteId,mimeType,localPath) " +
                    "VALUES (?,?,?,?)",
                arrayOf(
                    "att-02", "note-01",
                    "image/png", "images/b.png"
                )
            )
            oldDb.execSQL(
                "INSERT INTO attachments " +
                    "(attachmentId,noteId,mimeType,localPath) " +
                    "VALUES (?,?,?,?)",
                arrayOf(
                    "att-03", "note-02",
                    "image/webp", "images/c.webp"
                )
            )
        } finally {
            oldDb.close()
        }
    }

    private fun singleLong(
        database: SupportSQLiteDatabase,
        sql: String
    ): Long = database.query(sql).use { cursor ->
        assertTrue(cursor.moveToFirst())
        cursor.getLong(0)
    }

    @Test
    fun migrationPreservesNotesAndAttachments() {
        val name = "migration-full-fixture.db"
        createAndSeedVersion1(name)

        val migrated = helper.runMigrationsAndValidate(
            name, 2, true, MIGRATION_1_2
        )
        try {
            assertEquals(2, migrated.version)
            assertEquals(
                3L, singleLong(migrated, "SELECT COUNT(*) FROM notes")
            )
            assertEquals(
                3L,
                singleLong(migrated, "SELECT COUNT(*) FROM attachments")
            )

            migrated.query("""
                SELECT accountId, noteId, title, content,
                       updatedAtMs, favorite
                FROM notes ORDER BY noteId
            """.trimIndent()).use { c ->
                assertTrue(c.moveToNext())
                assertEquals("legacy-local", c.getString(0))
                assertEquals("note-01", c.getString(1))
                assertEquals("Đi chợ", c.getString(2))
                assertEquals("Sữa và bánh mì", c.getString(3))
                assertEquals(1700000000000L, c.getLong(4))
                assertEquals(0, c.getInt(5))

                assertTrue(c.moveToNext())
                assertEquals("legacy-local", c.getString(0))
                assertEquals("note-02", c.getString(1))
                assertEquals("Công việc", c.getString(2))
                assertEquals("Đặt vé 'sớm'\nNhắc bạn", c.getString(3))
                assertEquals(0L, c.getLong(4))
                assertEquals(0, c.getInt(5))

                assertTrue(c.moveToNext())
                assertEquals("legacy-local", c.getString(0))
                assertEquals("note-03", c.getString(1))
                assertEquals("Ảnh 📷", c.getString(2))
                assertEquals("Ghi chú không ảnh", c.getString(3))
                assertEquals(1700000000123L, c.getLong(4))
                assertEquals(0, c.getInt(5))

                assertFalse(c.moveToNext()) // Không có row thứ tư.
            }

            migrated.query("""
                SELECT accountId, attachmentId, noteId,
                       mimeType, localPath
                FROM attachments ORDER BY attachmentId
            """.trimIndent()).use { c ->
                val expected = listOf(
                    listOf(
                        "legacy-local", "att-01", "note-01",
                        "image/jpeg", "images/a.jpg"
                    ),
                    listOf(
                        "legacy-local", "att-02", "note-01",
                        "image/png", "images/b.png"
                    ),
                    listOf(
                        "legacy-local", "att-03", "note-02",
                        "image/webp", "images/c.webp"
                    )
                )
                expected.forEach { row ->
                    assertTrue(c.moveToNext())
                    row.forEachIndexed { i, value ->
                        assertEquals(value, c.getString(i))
                    }
                }
                assertFalse(c.moveToNext())
            }

            // Kiểm tra quan hệ, không chỉ kiểm tra COUNT.
            assertEquals(
                2L,
                singleLong(migrated, """
                    SELECT COUNT(*) FROM attachments
                    WHERE accountId='legacy-local'
                      AND noteId='note-01'
                """.trimIndent())
            )
            assertEquals(
                0L,
                singleLong(migrated, """
                    SELECT COUNT(*) FROM attachments
                    WHERE accountId='legacy-local'
                      AND noteId='note-03'
                """.trimIndent())
            )
        } finally {
            migrated.close()
        }
    }
}
```

**Các assertion là dữ liệu của hợp đồng**, không phải “đếm là đủ”: chúng kiểm tra từng ID, timestamp, Unicode, dấu nháy, MIME và localPath. Nếu một trường bị gán sai, test thất bại ngay cả khi schema hợp lệ. Dùng fixture **đủ khác biệt** giữa các hàng để tránh migration nối nhầm ảnh mà test vẫn tưởng đúng.

**Lưu ý về text escape:** trong Kotlin snippet, nội dung fixture note-02 viết bằng chuỗi có `\n` để biểu diễn xuống dòng thật khi chạy; test so sánh **cùng giá trị** sau migration. Nếu test dùng hai cách mã hóa khác nhau giữa insert và expected, đó là lỗi fixture, không phải lỗi migration.

### 8.2. Kiểm tra PRAGMA, index, default và bảng staging đã biến mất

`runMigrationsAndValidate()` so sánh metadata schema mà Room kỳ vọng; vẫn nên viết test riêng để người học hiểu **chính xác ràng buộc nào phải tồn tại**. Có thể thêm test sau vào **cùng class `NotesMigrationTest`** của mục 8.1, dùng `createAndSeedVersion1()` và `singleLong()` đã định nghĩa ở đó:

```kotlin
// Thêm dưới các method khác trong NotesMigrationTest.
@Test
fun migratedSchemaHasCorrectConstraints() {
    val name = "migration-constraints.db"
    createAndSeedVersion1(name)
    val db = helper.runMigrationsAndValidate(
        name, 2, true, MIGRATION_1_2
    )
    try {
        // Không còn bảng tạm sau khi migrate.
        assertEquals(0L, singleLong(db, """
            SELECT COUNT(*) FROM sqlite_master
            WHERE type='table'
              AND name IN ('notes_new', 'attachments_stage')
        """.trimIndent()))

        // Index mới phải có mặt.
        assertEquals(1L, singleLong(db, """
            SELECT COUNT(*) FROM sqlite_master
            WHERE type='index'
              AND name='index_notes_accountId_updatedAtMs_noteId'
        """.trimIndent()))
        assertEquals(1L, singleLong(db, """
            SELECT COUNT(*) FROM sqlite_master
            WHERE type='index'
              AND name='index_attachments_accountId_noteId'
        """.trimIndent()))

        // favorite: INTEGER NOT NULL DEFAULT 0.
        var favoriteFound = false
        db.query("PRAGMA table_info(notes)").use { c ->
            val nameCol = c.getColumnIndexOrThrow("name")
            val notNullCol = c.getColumnIndexOrThrow("notnull")
            val defaultCol = c.getColumnIndexOrThrow("dflt_value")
            while (c.moveToNext()) {
                if (c.getString(nameCol) == "favorite") {
                    favoriteFound = true
                    assertEquals(1, c.getInt(notNullCol))
                    assertEquals("0", c.getString(defaultCol))
                }
            }
        }
        assertTrue(favoriteFound)

        // Hai phần của composite PK có thứ tự 1 và 2.
        val pk = mutableMapOf<String, Int>()
        db.query("PRAGMA table_info(notes)").use { c ->
            val nameCol = c.getColumnIndexOrThrow("name")
            val pkCol = c.getColumnIndexOrThrow("pk")
            while (c.moveToNext()) {
                val position = c.getInt(pkCol)
                if (position > 0) pk[c.getString(nameCol)] = position
            }
        }
        assertEquals(1, pk["accountId"])
        assertEquals(2, pk["noteId"])

        // SQLite kiểm tra orphan FK bằng chính dữ liệu đã migrate.
        db.query("PRAGMA foreign_key_check").use { c ->
            assertFalse(c.moveToFirst())
        }

        // Xác minh FK trên bảng ảnh có đúng hành vi.
        var foreignKeyRows = 0
        db.query("PRAGMA foreign_key_list(attachments)").use { c ->
            val tableCol = c.getColumnIndexOrThrow("table")
            val updateCol = c.getColumnIndexOrThrow("on_update")
            val deleteCol = c.getColumnIndexOrThrow("on_delete")
            while (c.moveToNext()) {
                if (c.getString(tableCol) == "notes") {
                    foreignKeyRows += 1
                    assertEquals("CASCADE", c.getString(updateCol))
                    assertEquals("CASCADE", c.getString(deleteCol))
                }
            }
        }
        assertEquals(2, foreignKeyRows) // FK ghép có 2 cột.
    } finally {
        db.close()
    }
}
```

**Vì sao kiểm tra hai dòng FK?** `PRAGMA foreign_key_list` trả một dòng cho mỗi cột trong khóa ngoại ghép, cùng một ID ràng buộc với `seq=0/1`. Test trên kiểm tra cả hai cùng trỏ `notes` và có CASCADE; nếu cần chặt hơn hãy assert chính xác cặp `(from,to)` lần lượt `(accountId,accountId)` và `(noteId,noteId)`, thay vì chỉ đếm.

### 8.3. Kiểm tra dữ liệu mới có tuân ràng buộc composite key

Schema v2 đúng không chỉ vì các hàng cũ tồn tại. Sau nâng cấp, nó còn phải **cho phép hai tài khoản có cùng noteId**, **từ chối trùng trong cùng tài khoản** và **giới hạn cascade trong scope tương ứng**.

```kotlin
// Thêm method trong NotesMigrationTest.
@Test
fun compositeKeyAllowsSameNoteIdAcrossAccounts() {
    val name = "migration-composite-key.db"
    createAndSeedVersion1(name)
    val db = helper.runMigrationsAndValidate(
        name, 2, true, MIGRATION_1_2
    )
    try {
        // NoteId trùng nhưng accountId khác: hợp lệ ở v2.
        db.execSQL("""
            INSERT INTO notes(
                accountId, noteId, title, content, updatedAtMs
            )
            VALUES ('acct-B', 'note-01', 'B riêng', 'Mới', 5)
        """.trimIndent())

        // Mặc định SQL favorite phải thực sự có tác dụng.
        assertEquals(0L, singleLong(db, """
            SELECT favorite FROM notes
            WHERE accountId='acct-B' AND noteId='note-01'
        """.trimIndent()))

        assertEquals(2L, singleLong(db, """
            SELECT COUNT(*) FROM notes WHERE noteId='note-01'
        """.trimIndent()))

        // Trùng nguyên cặp accountId/noteId: SQLite phải từ chối.
        val duplicate = runCatching {
            db.execSQL("""
                INSERT INTO notes(
                    accountId, noteId, title, content, updatedAtMs
                )
                VALUES ('acct-B','note-01','Trùng','Không được',6)
            """.trimIndent())
        }
        assertTrue(duplicate.isFailure)

        // Khi bật thực thi FK, xóa parent legacy chỉ xóa ảnh legacy.
        db.execSQL("PRAGMA foreign_keys=ON")
        db.execSQL("""
            INSERT INTO attachments(
                accountId, attachmentId, noteId,
                mimeType, localPath
            )
            VALUES (
                'acct-B','att-01','note-01',
                'image/jpeg','images/b-owned.jpg'
            )
        """.trimIndent())
        db.execSQL("""
            DELETE FROM notes
            WHERE accountId='legacy-local' AND noteId='note-01'
        """.trimIndent())

        assertEquals(1L, singleLong(db, """
            SELECT COUNT(*) FROM attachments
            WHERE accountId='legacy-local'
        """.trimIndent())) // Chỉ att-03 của note-02.
        assertEquals(1L, singleLong(db, """
            SELECT COUNT(*) FROM attachments
            WHERE accountId='acct-B'
              AND attachmentId='att-01'
        """.trimIndent())) // B vẫn giữ ảnh riêng.
    } finally {
        db.close()
    }
}
```

**Lưu ý:** `PRAGMA foreign_keys=ON` được gọi **ngoài transaction** của test ở thời điểm sau migration để ràng buộc hành vi cascade; Room khi mở database thông thường có cơ chế bật foreign key theo configuration. Test không dùng việc Room schema validation PASS để suy SQLite sẽ tự xóa file ảnh trên filesystem: cascade ở đây chỉ tác động các **row**.

### 8.4. Kiểm tra ON UPDATE CASCADE cho bước claim đã được cho phép

Một case **độc lập** (database riêng) xác minh khi namespace legacy được đổi sang `acct-A` sau authorization, ảnh cũng đổi accountId:

```kotlin
// Bổ sung trong NotesMigrationTest; chỉ mô phỏng bước claim
// sau khi CHÍNH SÁCH đã xác minh người nhận dữ liệu.
@Test
fun authorizedLegacyClaimCascadesToAttachments() {
    val name = "migration-claim-cascade.db"
    createAndSeedVersion1(name)
    val db = helper.runMigrationsAndValidate(
        name, 2, true, MIGRATION_1_2
    )
    try {
        db.execSQL("PRAGMA foreign_keys=ON")
        db.execSQL("""
            UPDATE notes SET accountId='acct-A'
            WHERE accountId='legacy-local'
        """.trimIndent())

        assertEquals(3L, singleLong(db, """
            SELECT COUNT(*) FROM notes WHERE accountId='acct-A'
        """.trimIndent()))
        assertEquals(3L, singleLong(db, """
            SELECT COUNT(*) FROM attachments WHERE accountId='acct-A'
        """.trimIndent()))
        assertEquals(0L, singleLong(db, """
            SELECT COUNT(*) FROM attachments
            WHERE accountId='legacy-local'
        """.trimIndent()))
        db.query("PRAGMA foreign_key_check").use { c ->
            assertFalse(c.moveToFirst())
        }
    } finally {
        db.close()
    }
}
```

Test này **không chứng minh user A thực sự là chủ hợp pháp**; nó chỉ chứng minh cơ chế FK cascade hoạt động **khi application đã cho phép đổi namespace**. Quy tắc xác minh/consent và xử lý ID collision vẫn cần một unit/integration test riêng.

## 9. Kiểm tra database trống và khả năng mở bằng Room v2

Fixture có dữ liệu là quan trọng, nhưng migration cũng phải xử lý một người dùng **đã cài bản v1 nhưng chưa tạo ghi chú nào**. Test trống giúp phát hiện code dùng `SELECT ... LIMIT 1` rồi giả định luôn có row hoặc tạo account legacy sai khi không có dữ liệu.

### 9.1. Migration trên schema v1 trống

```kotlin
// Bổ sung trong NotesMigrationTest.
@Test
fun emptyVersion1DatabaseMigratesWithoutSyntheticRows() {
    val name = "migration-empty-v1.db"
    context.deleteDatabase(name)
    helper.createDatabase(name, 1).close()

    val db = helper.runMigrationsAndValidate(
        name, 2, true, MIGRATION_1_2
    )
    try {
        assertEquals(2, db.version)
        assertEquals(0L, singleLong(db, """
            SELECT COUNT(*) FROM notes
        """.trimIndent()))
        assertEquals(0L, singleLong(db, """
            SELECT COUNT(*) FROM attachments
        """.trimIndent()))
        db.query("PRAGMA foreign_key_check").use { c ->
            assertFalse(c.moveToFirst())
        }
    } finally {
        db.close()
    }
}
```

**PASS:** database trống được nâng cấp và giữ trống, nhưng có đầy đủ schema v2. **FAIL:** migration chèn một “ghi chú mặc định” không nằm trong yêu cầu hoặc không thể mở trên database chưa có rows.

### 9.2. Mở database đã migrate bằng Room thật

`MigrationTestHelper` xác minh schema qua helper, nhưng ứng dụng chạy thật sẽ sử dụng `Room.databaseBuilder()`, DAO và Flow. Một bài test mở lại bằng code Room v2 giúp bắt trường hợp **migration đã đăng ký sai trong databaseBuilder thật** hoặc DAO không đọc theo scope dự kiến.

```kotlin
// Một đoạn instrumented test bổ sung, dùng class
// NotesDatabase/NotesDao của mục 4.
import androidx.room.Room
import kotlinx.coroutines.runBlocking

@Test
fun upgradedDatabaseCanBeReadThroughVersion2Dao() = runBlocking {
    val name = "migration-room-runtime.db"
    createAndSeedVersion1(name)

    // Để Room tự thực hiện upgrade khi mở, không gọi
    // runMigrationsAndValidate trước trong case này.
    val appDb = Room.databaseBuilder(
        context, NotesDatabase::class.java, name
    )
        .addMigrations(MIGRATION_1_2)
        .build()

    try {
        val note = appDb.notesDao().find(
            "legacy-local", "note-01"
        )
        assertEquals("Đi chợ", note?.title)
        assertEquals("Sữa và bánh mì", note?.content)
        assertEquals(false, note?.favorite)
        assertEquals(null, appDb.notesDao().find(
            "acct-B", "note-01"
        ))
    } finally {
        appDb.close()
    }
}
```

**Đây là snippet bổ sung cho `NotesMigrationTest`**, cần đặt các `import` ở đầu file Kotlin khi ghép thành file thật. `runBlocking` trong instrumented test dùng để gọi DAO suspend trên thread test; **không** gọi `runBlocking` từ UI/Compose main thread trong ứng dụng production. Để test Flow, dùng `first()` sau khi open database và xác minh các hàng được phát. Không cần tạo một `@Database(version=1)` mới trong mã production chỉ để giả lập bản cũ: dùng **JSON schema v1 lịch sử**.

### 9.3. Test không thể thay hành vi app sau migration

Khả năng query `legacy-local` bằng DAO là điều cần thiết; nhưng màn hình app v2 thường quan sát theo `acct-A`. Do đó khi mở lần đầu, UI có thể hiển thị **“Có dữ liệu cũ cần nhập vào tài khoản”** thay vì tự hiển thị những ghi chú đó dưới acct-A. Đây là chính sách chủ đích, không phải migration mất row.

Hãy tách assertion:

- DAO kiểm tra **dữ liệu thực trong namespace legacy**.
- Flow/Compose kiểm tra **màn hình tài khoản hiện hành**.
- Use case claim kiểm tra **đủ quyền để chuyển namespace**.
- Worker kiểm tra **không upload legacy trước claim**.

Nếu chỉ test UI thấy trống rồi gắn nhãn FAIL cho SQL migration mà chưa truy vấn legacy, bạn sẽ không biết lỗi nằm ở **migration** hay **chính sách hiển thị sau nâng cấp**.

## 10. Kiểm thử các đường nâng cấp nhiều phiên bản

Khi đã phát hành v1, v2, v3, v4, không chỉ người dùng v3 mới cài v4. Một người dùng lâu ngày không cập nhật có thể mở trực tiếp **database v1 bằng ứng dụng v4**. Room cần một **migration path** hợp lệ giữa source version và target version, và dữ liệu phải còn đúng sau toàn bộ chuỗi.

### 10.1. Ma trận nguồn → đích

Ví dụ về các version (v3/v4 là **giả định tương lai**, chưa phải file hay migration thực tế trong bài):

| Người dùng đang có | Bản app cài mới | Đường bắt buộc phải hỗ trợ | Kiểm tra |
| --- | --- | --- | --- |
| Không có database | v2 | Tạo schema v2 trực tiếp | Bảng/cột/index/FK đúng, không có dữ liệu giả. |
| v1 | v2 | `MIGRATION_1_2` | Full fixture v1 và schema v2. |
| v2 | v3 | `MIGRATION_2_3` | Dữ liệu v2 không mất, quy tắc mới đúng. |
| v1 | v3 | `MIGRATION_1_2 → MIGRATION_2_3` hoặc đường được chọn | Không bỏ bước bảo toàn owner/attachment. |
| v1 | v4 | Đường path mà app v4 thực sự đăng ký | Ghi chú v1 vẫn còn, metadata v4 đúng. |
| v3 | v4 | `MIGRATION_3_4` | Version gần nhất không regress. |

Không cần test **mọi tổ hợp toán học** nếu team có policy release hỗ trợ cụ thể, nhưng phải test **tất cả source version còn được người dùng sử dụng hợp lệ**, đặc biệt version cũ nhất trong phạm vi hỗ trợ và version ngay trước bản mới. Khi một version được chứng minh không còn có thể nâng cấp trực tiếp, hãy lưu bằng chứng release/telemetry phù hợp; không xóa test chỉ để CI nhanh hơn.

### 10.2. Room chọn migration path theo graph, không theo ý định của tài liệu

Nếu production khai báo:

```kotlin
// Ví dụ khi dự án SAU NÀY có phiên bản v3.
Room.databaseBuilder(
    context,
    NotesDatabaseV3::class.java,
    "notes.db"
).addMigrations(
    MIGRATION_1_2,
    MIGRATION_2_3
).build()
```

**Đây là pseudocode minh họa**, `NotesDatabaseV3` và `MIGRATION_2_3` chưa được định nghĩa trong bài; không copy vào dự án v2. Khi app có nhiều đường migration, Room có quy tắc chọn đường đi dựa trên migration graph. Vì vậy:

- Đường nào app đăng ký thì test **đúng đường đó**, không giả định runtime sẽ ưu tiên đường bạn muốn về mặt kinh doanh.
- Một direct migration 1→3 có thể làm logic khác chuỗi 1→2→3; cần test nếu cả hai tồn tại và có thể được chọn.
- Đừng cho test “đậu” bằng cách chạy một migration khác với cấu hình production đang sử dụng.
- Mỗi exported schema `1.json, 2.json, 3.json` phải khớp đúng binary đã phát hành tương ứng, không tạo lại từ entity v4.

### 10.3. AutoMigration không thay logic chuyển đổi ownership

`@AutoMigration(from=..., to=...)` có ích cho một số thay đổi có thể xác định từ schema, như thêm cột với default hợp lệ hay đổi tên được mô tả qua spec. Nhưng đổi khóa chính `noteId` sang `(accountId,noteId)` và tái tạo foreign key ghép **có yếu tố chuyển dữ liệu/ownership**, không thể giả định AutoMigration tự suy accountId của mọi người dùng.

Nếu trong một bản sau có auto migration:

1. Giữ exported schemas đầy đủ.
2. Test bằng `MigrationTestHelper` với đúng đường auto/manual được Room đăng ký.
3. Chèn dữ liệu cũ có biên (NULL/default/Unicode/rows liên kết).
4. Đối chiếu cả schema lẫn dữ liệu sau auto migration.
5. Đánh giá xem `AutoMigrationSpec` callback có thao tác nghiệp vụ cần rollback/retry hay không.

**Không** dùng tên “auto” để bỏ qua kiểm thử; chỉ cần một thay đổi default, uniqueness hoặc FK là dữ liệu cũ có thể bị từ chối hoặc gán sai.

### 10.4. Một khác biệt giữa fresh install và upgrade

Nếu người dùng **cài mới v2**, Room tạo schema v2 trực tiếp theo `@Entity`. Nếu người dùng **có v1 rồi nâng cấp**, Room chạy `MIGRATION_1_2`.

Test fresh install **không thể thay thế** upgrade test vì nó không bao giờ copy dữ liệu v1. Ngược lại, migration test chưa đủ để chứng minh app v2 tạo database mới đúng với default/DAO mới khi hoàn toàn chưa có file. CI cần **cả hai** luồng.

## 11. Test lỗi và rollback: đừng để mở database thất bại biến thành mất dữ liệu

Migration có thể lỗi vì schema v1 bị corrupt, SQLite không còn chỗ trống, giá trị cũ không hợp lệ hoặc code đã phát hành thiếu một migration path. Ứng dụng không nên âm thầm “chữa” bằng cách xóa database nếu đó là kho ghi chú offline của người dùng.

### 11.1. Thử cố ý ném lỗi giữa migration

**Ý tưởng test**, chạy trên một database v1 khác có dữ liệu đã commit:

```kotlin
// Test-only migration, KHÔNG đăng ký vào app production.
val failingMigration = object : Migration(1, 2) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL("""
            UPDATE notes SET title='GIÁ TRỊ TẠM'
            WHERE noteId='note-01'
        """.trimIndent())
        error("Simulated migration failure")
    }
}
```

Kỳ vọng:

- Việc mở/upgrade **ném exception**, không trả về một database v2 “hoàn tất”.
- Vì migration trong transaction của Room, các thay đổi tạm chưa commit phải **rollback**. Mở lại bằng code/schema v1 trong môi trường test có kiểm soát rồi xác minh title note-01 vẫn là **“Đi chợ”** và còn 3 notes/3 attachments.
- Nếu cơ sở dữ liệu bị hỏng theo một cách không rollback được, **không tự giả định** thao tác mở lại thành công; ghi nhận lỗi và có chính sách phục hồi/backup rõ ràng.

Đoạn trên chỉ là **fragment** để tạo lỗi. Test thực phải có fixture v1 từ schema thật, gọi migration bị lỗi, bắt exception, **mở readback trên database vẫn là v1** bằng helper/SQLite test phù hợp và đối chiếu toàn bộ nội dung. Không xem việc chỉ thấy exception là đủ PASS về bảo toàn dữ liệu.

### 11.2. Vì sao fallbackToDestructiveMigration nguy hiểm trong sổ tay offline?

```kotlin
// KHÔNG dùng để "sửa" lỗi migration cho dữ liệu ghi chú thật:
Room.databaseBuilder(
    context, NotesDatabase::class.java, "notes.db"
)
    .fallbackToDestructiveMigration()
    .build()
```

Nếu không tìm được đường migration và được phép fallback destructive, Room có thể **drop/recreate** bảng, làm mất dữ liệu chưa lên server. Trong một app offline-first, phần lớn giá trị người dùng nằm ở database local và outbox; đây là hậu quả nghiêm trọng.

**Chính sách bài học:** với dữ liệu ghi chú thật, đăng ký migration rõ ràng, test đầy đủ; khi mở thất bại, **báo lỗi và giữ data để hỗ trợ phục hồi** thay vì tự xóa. Nếu có bảng cache thuần túy có thể tái tạo từ server và cần destructive fallback riêng, phải chứng minh chúng không chứa dữ liệu nguồn duy nhất; không áp một cờ chung cho toàn database chỉ vì “dễ hơn”.

### 11.3. Dữ liệu cũ bị hỏng hoặc orphan

Một database v1 hợp lệ có FK `attachments.noteId → notes.noteId`. Tuy vậy dữ liệu trên thiết bị có thể bị hỏng do sự cố disk, logic cũ dùng raw SQL sai hoặc có bản đã tắt FK.

Các case nên test riêng:

| Trường hợp | Rủi ro | Quy tắc mong đợi |
| --- | --- | --- |
| Một attachment tham chiếu note không tồn tại | FK copy vào v2 lỗi hoặc dữ liệu orphan. | Không tự gắn sang note khác; fail/ghi nhận phục hồi. |
| noteId rỗng hoặc chứa Unicode bất thường | Code mapping/canonicalization có thể làm trùng/sai ID. | Giữ nguyên nếu contract cho phép, hoặc có quy tắc chuyển đổi được kiểm thử. |
| Hai attachmentId trùng (database v1 bị corrupt) | PK mới có thể từ chối insert. | Fail có kiểm soát; không `INSERT OR REPLACE` làm mất row tùy tiện. |
| Schema trên disk khác exported schema v1 | DB có thể từ một phiên bản build không được ghi nhận. | Chẩn đoán lịch sử release, không giả định migration SQL là chính xác. |
| Thiếu dung lượng khi tạo staging | Exception giữa chừng. | Transaction rollback; test giới hạn dung lượng môi trường nếu cần. |
| File ảnh đã bị xóa nhưng metadata còn | Schema hợp lệ, nhưng UI không tải thumbnail. | Tầng file consistency kiểm tra, placeholder/repair riêng; migration metadata không tự tái tạo bytes. |

Để tạo fixture corrupt, **không** vô hiệu FK trong một database thật của người dùng. Hãy tạo **database kiểm thử tách biệt** và cố ý chèn dữ liệu sai bằng SQL trên môi trường đã kiểm soát. Nếu test corruption không thể được thiết lập một cách chính xác, ghi **INCONCLUSIVE**; không sửa logic production để bỏ mọi validation chỉ nhằm làm test pass.

### 11.4. Kiểm thử schema rollback không phải downgrade app

**Rollback transaction** trong quá trình nâng cấp thất bại khác với hành động **người dùng cài lại APK version cũ lên database version mới**. Room không mặc định hỗ trợ downgrade bất kỳ schema mới nào về cũ. Nếu sản phẩm muốn hỗ trợ downgrade, cần migration/dữ liệu chính sách riêng và test của nó. Bài học này chỉ kiểm tra **nâng cấp v1 → v2** và rollback khi nâng cấp thất bại.

### 11.5. Đừng xem migrate() chạy hai lần là thước đo idempotency

Room ghi database version sau migration thành công; sau đó mở lại database v2 không nên chạy `MIGRATION_1_2` thêm lần nữa. Một test tự gọi `migrate()` hai lần trên cùng v2 và thấy `CREATE TABLE notes_new` thất bại **không có nghĩa** production sai.

Ngược lại, những **tác vụ hậu migration** như claim owner/outbox reconciliation có thể được gọi lặp khi app restart và **phải idempotent**. Phân biệt:

- **Schema migration:** chạy khi version chuyển từ 1 đến 2.
- **Hậu xử lý nghiệp vụ:** có thể chạy lại, cần nhận diện đã xử lý và trạng thái từng account.

## 12. Khi app thật khởi động: UI, WorkManager và tính nhất quán sau migration

Migration Room thường được kích hoạt khi database **được mở lần đầu** sau nâng cấp, không phải đơn giản vì app đặt `version=2` trong annotation. Nếu một Activity/Worker truy cập database trong khi đang migrate, Room sẽ quản lý quá trình mở và báo lỗi khi schema không hợp lệ. App phải có chính sách UX cho **đang kiểm tra dữ liệu**, **dữ liệu legacy cần claim** và **không thể mở dữ liệu**, thay vì crash lặp hoặc tự xóa.

### 12.1. Trạng thái khởi động có thể quan sát

```text
Ứng dụng v2 khởi động
         │
         ▼
Mở Room trên dispatcher phù hợp
         │
         ├── Migration lỗi
         │      → ERROR (dữ liệu vẫn được giữ để hỗ trợ phục hồi)
         │      → KHÔNG fallback destructive
         │
         └── Migration thành công
                  │
                  ▼
        Đếm ghi chú legacy-local
                  │
                  ├── >0 → NEEDS_OWNER_CLAIM
                  │         user xác thực và xác nhận nhập
                  │
                  └── =0 → READY
                            load notes theo active account
                            và schedule sync có điều kiện
```

**Quan trọng:** `NEEDS_OWNER_CLAIM` là **trạng thái nghiệp vụ sau migration**, không phải lỗi Room. Với dữ liệu legacy chưa có owner, có thể cho user đọc trong chế độ phục hồi local có kiểm soát mà **không gửi lên backend**, tùy chính sách bảo mật. Không tự dùng session hiện tại để gắn owner chỉ vì người dùng bấm mở app.

### 12.2. Ví dụ kiểm tra mở database trên IO

```kotlin
// com.example.notes.startup.DatabaseStartupViewModel.kt
package com.example.notes.startup

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.notes.data.NotesDatabase
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

sealed interface DataStartupState {
    data object Checking : DataStartupState
    data object Ready : DataStartupState
    data class NeedsOwnerClaim(val noteCount: Long) : DataStartupState
    data object FailedToOpen : DataStartupState
}

class DatabaseStartupViewModel(
    private val database: NotesDatabase
) : ViewModel() {
    private val mutable =
        MutableStateFlow<DataStartupState>(DataStartupState.Checking)
    val state: StateFlow<DataStartupState> = mutable.asStateFlow()

    fun inspectAfterUpgrade() {
        viewModelScope.launch {
            mutable.value = DataStartupState.Checking
            try {
                val legacyCount = withContext(Dispatchers.IO) {
                    // Mở database kích hoạt migration nếu đang ở v1.
                    database.openHelper.readableDatabase
                        .query("""
                            SELECT COUNT(*) FROM notes
                            WHERE accountId='legacy-local'
                        """.trimIndent())
                        .use { cursor ->
                            check(cursor.moveToFirst())
                            cursor.getLong(0)
                        }
                }
                mutable.value = if (legacyCount > 0L) {
                    DataStartupState.NeedsOwnerClaim(legacyCount)
                } else {
                    DataStartupState.Ready
                }
            } catch (error: Exception) {
                // Error logging bên kỹ thuật được ẩn dữ liệu nhạy cảm.
                // KHÔNG tự drop database trên đường bắt lỗi.
                mutable.value = DataStartupState.FailedToOpen
            }
        }
    }
}
```

Trong Compose, màn khởi động thu thập StateFlow bằng `collectAsStateWithLifecycle()`; hiện progress khi `Checking`, nút hướng dẫn khi `NeedsOwnerClaim`, và màn thông báo hỗ trợ khôi phục khi `FailedToOpen`. **Không** hiển thị danh sách ghi chú của account mới trong khi đang xác định dữ liệu legacy có được claim hay không.

Đây chỉ là mẫu hiển thị trạng thái: app production nên có repository/startup coordinator với coroutine một lần, quy tắc tránh gọi `inspectAfterUpgrade()` nhiều lần từ recomposition, thông điệp lỗi/backup và logging không lộ content. Nếu migration lỗi, policy phục hồi cần tính tới cả bản sao lưu và tình trạng storage của thiết bị.

### 12.3. WorkManager sau migration phải có điều kiện chạy

Một Worker có thể được khởi chạy khi app được phép chạy nền, rồi nó là **thành phần đầu tiên mở Room v2**. Vì vậy:

1. Worker phải dùng **cùng cấu hình Room migrations** như UI.
2. Nếu open/migration lỗi, worker không được gọi `fallbackToDestructiveMigration()` chỉ để “retry”.
3. Worker không tự upload `legacy-local` vào account vừa đăng nhập.
4. Khi data đã claim và session hợp lệ, repository mới chọn outbox operation để đồng bộ.
5. Retry Worker idempotent, tránh nhân đôi ghi chú trên backend khi process chết sau HTTP commit trước ACK.
6. Nếu migration đổi schema outbox, phải đưa **outbox lịch sử** vào fixture/test tương ứng; ví dụ hiện tại chỉ có `notes/attachments` nên không được tự khẳng định đã bảo toàn một bảng outbox chưa mô tả.

**Đừng chạy network trong `Migration.migrate()`**. Nếu cần server biết dữ liệu đã được chuyển đổi hoặc cần merge, tạo một **outbox operation sau khi migration local và owner claim hợp lệ**; WorkManager xử lý riêng khi được phép.

### 12.4. Migration không tự bảo đảm file ảnh còn đọc được

Schema v1 lưu `localPath` tương đối như `images/a.jpg`. Migration v2 giữ nguyên chuỗi đó, nhưng không kiểm tra file thật tồn tại trên filesystem. Nếu app v2 đồng thời đổi vị trí hoặc định dạng ảnh, cần một kế hoạch **migration file** riêng có staging/rollback/cleanup; SQLite transaction **không nguyên tử với filesystem**.

Trước khi tuyên bố tính năng attachments đã an toàn:

- Test metadata `attachmentId/noteId/mimeType/localPath` đúng sau migration.
- Với test tích hợp có file giả trong app-private storage, xác minh tệp vẫn mở được theo path mapping mới.
- Nếu file vắng mặt, UI cần placeholder/hướng sửa, không crash do `FileNotFoundException`.
- Không tự xóa row/ghi chú nguồn chỉ vì ảnh không mở được trong lần test đầu tiên.
- Không dùng dữ liệu ảnh nhạy cảm thật trong fixture/CI.

### 12.5. Khi nào mới hiển thị “nâng cấp thành công”?

Không dựa vào dòng log “Migration complete” nếu chưa đối chiếu dữ liệu. Một thông điệp có ý nghĩa:

- **Database upgraded:** Room đã mở v2 và schema được xác nhận.
- **Legacy data present:** 3 ghi chú/3 ảnh còn trong `legacy-local` theo fixture.
- **Owner claim pending:** chưa có quyền tự chuyển dữ liệu.
- **Owner claim complete:** sau xác minh và transaction đổi namespace thành công.
- **Sync pending:** các thay đổi local chưa có ACK server; không gọi là “đã đồng bộ”.

Trong ứng dụng người dùng thật, thường không cần hiển thị chi tiết version bảng; nhưng UI nên **không nói sai về dữ liệu đã chuyển/tài khoản đã nhận** khi quy trình chưa hoàn tất.

## 13. Chiến lược chạy thử trên thiết bị và trong CI

Instrumented migration test là lớp bắt buộc cho SQLite/Room, nhưng thiết bị dùng app thật có thể gặp trạng thái process death, storage gần đầy, WAL hoặc upgrade trực tiếp từ bản đã phát hành. Một bộ test tốt kết hợp **test tự động nhanh** và **end-to-end nâng cấp trên bản build thật**.

### 13.1. Tập test tối thiểu nên có trong CI

| ID | Loại test | Thiết lập | Kỳ vọng |
| --- | --- | --- | --- |
| M01 | Room schema | v1 JSON + 3 notes/3 attachments | `runMigrationsAndValidate()` PASS với schema v2. |
| M02 | Data preservation | Fixture có Unicode/dấu nháy/timestamp 0 | Giữ nguyên từng trường và row count. |
| M03 | Default | Favorite mới `DEFAULT 0` | Row cũ và row mới không cung cấp favorite đều là false. |
| M04 | PK | Cặp accountId/noteId | Trùng noteId khác account được; trùng cùng cặp bị từ chối. |
| M05 | Foreign key | 3 ảnh cũ + `PRAGMA foreign_key_check` | Không orphan, link đúng 2-1-0. |
| M06 | Cascade delete | Xóa note legacy | Chỉ ảnh thuộc note đó bị xóa, không ảnh account khác. |
| M07 | Cascade update | Claim sang account A sau khi đủ quyền | Account của notes và attachments đổi đồng bộ. |
| M08 | Index | Index tên/cột ghép | Room validation và PRAGMA/index check PASS. |
| M09 | Empty database | v1 không row | V2 vẫn trống và schema đúng. |
| M10 | Room runtime | `databaseBuilder().addMigrations()` trên file v1 | DAO v2 mở được, query đúng namespace. |
| M11 | Missing migration | Không đăng ký đường v1→v2 trong test riêng | Mở thất bại rõ, không xóa dữ liệu. |
| M12 | Mid-migration failure | Ném exception sau UPDATE thử | Rollback, v1 chưa bị ghi thay đổi. |
| M13 | Legacy account | User B login trong khi notes đang `legacy-local` | Không tự gán B, không tự upload. |
| M14 | Claim collision | A đã có noteId trùng legacy | Transaction fail/đòi xử lý, không REPLACE làm mất data. |
| M15 | Oldest supported version | Nâng từ version cũ nhất còn được hỗ trợ | Đúng graph và dữ liệu. |
| M16 | Large fixture | Hàng chục nghìn note/attachment test | Migration trong ngưỡng hiệu năng/không OOM. |
| M17 | Filesystem integration | Tệp ảnh giả + metadata cũ | Path vẫn đọc được hoặc có cơ chế sửa được kiểm thử. |
| M18 | UI + WorkManager | Mở app sau migration có legacy data | Hiển thị needs-claim, không sync sai account. |
| M19 | Process death khi chưa claim | App đóng rồi mở lại | Legacy row còn và bước claim không tự hoàn thành. |
| M20 | Corrupt fixture | Attachment orphan hoặc schema lệch có chủ đích | Fail/repair có kiểm soát, không đánh PASS giả. |

**Không phải tất cả case trên chạy trong một test method.** Mỗi case dùng database name riêng hoặc setup/reset rõ để dữ liệu của case M06 (đã xóa note) không làm M02 sai số lượng. Một suite với fixture chung nhưng test tự ý mutate qua nhiều case sẽ khó tái lập.

### 13.2. Lệnh chạy test minh họa

```bash
# Trong thư mục dự án Android trên môi trường phát triển thật.
# Đã cấu hình emulator/thiết bị, Android test runner và dependencies.
./gradlew :app:connectedDebugAndroidTest
```

Lệnh này là **ví dụ để học**, không được thực thi trong lượt viết bài STEP 4. Với CI, có thể chạy Gradle Managed Devices hoặc emulator jobs theo cấu hình dự án; cần xác nhận máy/SDK, bộ nhớ và Android version khi test SQLite framework.

### 13.3. Test upgrade bằng hai bản app thật, không clear data

Một kiểm thử end-to-end mô phỏng người dùng nâng cấp:

1. Cài bản APK/AAB v1 từ build/release test đáng tin, cùng application ID và signing phù hợp.
2. Tạo ba ghi chú và ba ảnh theo fixture, thêm dữ liệu có dấu nháy/Unicode rồi **xác nhận đã lưu bền**.
3. Ghi checksum/ID hoặc xuất bảng fixture test vào một báo cáo **không chứa dữ liệu nhạy cảm**.
4. **Không** dùng Clear storage/uninstall nếu mục tiêu là upgrade giữ data. Cập nhật cài đặt sang bản v2 một cách hợp lệ.
5. Mở app v2; quan sát migration hoàn tất, màn dữ liệu legacy/claim theo policy.
6. Kiểm tra note count, attachment count, title, content, timestamp, default, FK, index và path.
7. Đóng/mở lại process; không có migration lặp, dữ liệu vẫn ở v2.
8. Thử đăng nhập B trước, xác minh dữ liệu A/legacy **không tự chuyển cho B**.
9. Sau khi claim cho A với điều kiện đã xác minh, kiểm tra tất cả 3 note/3 attachment có accountId A và không orphan.
10. Nếu WorkManager có nhiệm vụ đồng bộ, kiểm tra backend chỉ nhận thao tác được phép của đúng account.

**Điểm dễ nhầm:** một lệnh cài đặt lại bằng cách uninstall trước khi cài v2 có thể xóa app-private database, làm bạn đang kiểm thử **fresh install** chứ không phải upgrade. Nếu dùng ADB install upgrade phải dùng cách giữ dữ liệu hợp lệ và kiểm tra signed package, không “xóa sạch dữ liệu để test dễ chạy”.

### 13.4. Performance và disk-space test

Một migration có thể đúng về dữ liệu nhưng mất thời gian quá lâu trên thiết bị cấu hình thấp:

- Tạo fixture kích thước lớn trong **database v1 thật** (ví dụ 20.000 notes + 40.000 attachments là quy mô test minh họa, không phải giới hạn Android).
- Đo thời gian mở Room lần đầu sau nâng cấp, dung lượng DB/WAL, CPU và memory, theo thiết bị/API level.
- Test khi ổ đĩa còn ít dung lượng, vì rebuild bảng dùng không gian staging và journal/WAL.
- Không copy ảnh nhiều MB vào RAM chỉ để chuyển metadata; migration thuộc tầng SQLite, không nên thực hiện I/O mạng hoặc UI blocking.
- Chọn ngưỡng pass về thời gian dựa trên mục tiêu sản phẩm/thiết bị, không tự kết luận “dưới 1 giây ở mọi máy” nếu chưa đo.

Nếu migration thực sự lớn, thiết kế UX có trạng thái nâng cấp dữ liệu và kế hoạch giảm thời gian lock/database; không hy sinh tính nguyên tử và chính xác vì chỉ muốn giao diện hiện sớm hơn.

### 13.5. Tiêu chí PASS, FAIL, INCONCLUSIVE

**PASS:** test tạo DB theo exported v1 schema, dùng dữ liệu fixture, chạy migration đúng đường và validation v2, giữ nguyên mọi giá trị/quan hệ, các ràng buộc mới hoạt động, và app v2 mở dữ liệu thành công theo policy namespace.

**FAIL:** test làm mất row, đổi title/path, sai default/index/FK, âm thầm drop database, tự claim người dùng khác hoặc Worker gửi legacy cho account chưa xác thực. Một test chỉ thấy UI mở được nhưng SQL có orphan **không đạt**.

**INCONCLUSIVE:** thiếu v1 exported schema thật; không tạo được điều kiện source version/fixture; chưa chứng minh database upgrade giữ data (ví dụ đã uninstall); hoặc chỉ test fresh install v2 rồi tuyên bố migration v1→v2 thành công.

## 14. Những lỗi thường gặp trong kiểm thử migration Room

| Sai lầm | Vì sao nguy hiểm | Cách khắc phục |
| --- | --- | --- |
| Chỉ test cài mới với schema v2. | Không có bất cứ dữ liệu/schema v1 nào được chuyển. | Dùng `MigrationTestHelper.createDatabase(name,1)` và fixture cũ thật. |
| Tự viết JSON schema v1 từ entity v2. | Có thể sai default/index/FK lịch sử nhưng test vẫn qua. | Sinh/commit `1.json` từ bản code v1 đã phát hành. |
| Đổi `@Database.version=2` nhưng quên đăng ký migration. | Room không tìm thấy đường nâng cấp hợp lệ. | `.addMigrations(MIGRATION_1_2)` trong cấu hình database được dùng thật. |
| Dùng `fallbackToDestructiveMigration()` để “qua lỗi”. | Xóa ghi chú/outbox chưa đồng bộ. | Fail an toàn, giữ dữ liệu, viết migration rõ ràng. |
| Chỉ assert `runMigrationsAndValidate()` không ném lỗi. | Schema có thể đúng nhưng mọi row bị drop/recreate. | So sánh từng row, count, nội dung và quan hệ. |
| Chỉ assert `COUNT(*)` không đổi. | Nội dung title/noteId có thể bị hoán đổi, ảnh gắn sai note. | Fixture khác biệt và kiểm tra từng giá trị, JOIN theo account+note. |
| Fixture chỉ chứa ASCII và timestamp hiện hành. | Không bắt lỗi Unicode, newline, dấu nháy, timestamp 0. | Dùng fixture có giá trị biên và văn bản đa ngôn ngữ. |
| Test dữ liệu cũ chỉ bằng Room in-memory v2. | Không chứng minh disk schema đã migrate. | Tạo database **on-disk** bằng exported v1 schema, open v2. |
| Tạo bảng v1 thủ công từ trí nhớ. | Không kiểm tra đúng ràng buộc/sửa đổi của release v1. | Dùng helper sinh theo JSON schema lịch sử. |
| Dùng `ALTER TABLE ADD COLUMN` khi phải đổi PK. | PK `noteId` cũ còn nguyên, không hỗ trợ nhiều account trùng noteId. | Rebuild bảng và test composite PK. |
| Quên tạo lại index sau rebuild. | Query chậm, schema mismatch. | Tái tạo đúng index v2, test `PRAGMA index_list/index_info`. |
| Quên `DEFAULT 0` của cột mới. | Room schema/giá trị insert sau upgrade không đúng. | DDL khớp `@ColumnInfo(defaultValue="0")`, test pragma + insert. |
| Copy child sau khi đã drop parent FK đang có CASCADE. | Có thể xóa child trước khi kịp copy hoặc làm migration thất bại. | Stage child trước và drop bảng con cũ trước bảng cha cũ. |
| Bật/tắt `PRAGMA foreign_keys` giữa transaction để né lỗi. | Không có hiệu quả kỳ vọng trong transaction; che dữ liệu orphan. | Rebuild theo thứ tự an toàn và kiểm tra FK cuối. |
| Chỉ kiểm tra `PRAGMA foreign_key_check` trên DB không có ảnh. | Không chứng minh link ảnh được bảo toàn. | Fixture có nhiều ảnh cho một note, note không ảnh và JOIN kiểm tra. |
| Coi `ON DELETE CASCADE` đồng nghĩa file ảnh bị xóa. | Room xóa row, file vật lý có thể orphan. | Test file consistency/cleanup riêng. |
| Chuyển `legacy-local` sang last logged-in account trong migration. | Có thể rò dữ liệu cho người khác. | Giữ namespace, claim có xác minh/consent sau migration. |
| Cho rằng `accountId` mới tự chứng minh quyền sở hữu. | ID chỉ là nhãn trên database, không phải authorization. | Backend/session policy và test account binding. |
| Dùng `INSERT OR REPLACE` xử lý collision trong dữ liệu người dùng. | Có thể xóa/ghi đè note cũ một cách im lặng. | Fail transaction, yêu cầu merge/remap được xác minh. |
| Không test FOREIGN KEY trên cặp `(accountId,noteId)`. | Attachment có thể gắn vào noteId của account khác. | Test composite FK và attempt cross-account insert. |
| Chỉ thử một đường nâng cấp gần nhất v2→v3. | Người dùng v1 nâng trực tiếp tới v3 vẫn có thể lỗi. | Test oldest-supported → latest theo migration graph. |
| Test trực tiếp `migrate()` hai lần rồi kết luận không idempotent. | Room chỉ gọi khi version cần nâng cấp; đo sai lifecycle. | Test mở lại v2 không chạy migration; hậu xử lý mới cần idempotency. |
| Một test xóa row rồi test kế tiếp dùng lại DB đó. | Assertion phụ thuộc thứ tự chạy suite. | Dùng database test riêng hoặc reset fixture từng case. |
| Lỗi migration thì xóa database rồi cài mới để test tiếp. | Che mất lỗi không phục hồi được dữ liệu thật. | Giữ snapshot test hỏng, ghi failure và kiểm tra rollback. |
| Đặt network call trong `Migration.migrate()`. | Mở DB có thể kẹt vì mất mạng/phiên hết hạn. | Migration local; outbox và WorkManager sau owner claim. |
| Cho Worker chạy trước khi dữ liệu legacy có owner. | Có thể upload bằng token tài khoản khác. | Gating theo account/claim + test tích hợp. |
| Báo PASS vì app khởi động không crash. | Ghi chú có thể đã biến mất hoặc hiển thị sai tài khoản. | Assert Room rows, schema constraints, UI và policy. |
| Chỉ test trên một emulator API level mới nhất. | Hành vi SQLite/thiết bị cấu hình thấp có thể khác. | Chạy ma trận API/thiết bị đại diện và test dung lượng. |
| Test upgrade bằng uninstall/reinstall. | App-private database bị xóa, chỉ còn fresh install. | Nâng cấp **giữ dữ liệu và application ID/signing đúng**. |
| Không commit schema JSON theo version control. | CI không còn biết contract của bản cũ. | Review schema diff và lưu lịch sử JSON trong repository. |

### 14.1. Cách xác định một failure thuộc lớp nào

Khi test thất bại, phân loại theo nơi phá vỡ hợp đồng:

```text
createDatabase(version=1) lỗi
  → Thiếu/sai exported 1.json hoặc cấu hình test assets.

runMigrationsAndValidate lỗi
  → Thiếu đường migration, SQL/constraint lỗi, schema mismatch.

Validation PASS nhưng row assertion lỗi
  → Mất/sửa sai dữ liệu, JOIN sai, mapping chưa đúng.

Data/constraints PASS nhưng DAO đọc sai
  → Query/Room runtime mapping hoặc registration/config khác.

DAO legacy PASS nhưng UI acct-A không thấy note
  → Có thể đúng vì chưa claim; kiểm tra policy account trước.

UI tốt nhưng backend nhận ghi chú acct-B ngoài ý định
  → Lỗi session/outbox/authorization, không thể coi là PASS.
```

Không nên “sửa” lỗi test bằng cách bỏ assertion quan trọng. Hãy giữ snapshot schema v1, expected fixture, SQL migration và source ID để phân biệt **đề sai**, **fixture sai**, **migration sai** hay **policy UI khác dự kiến**.

### 14.2. Khi nào một migration cần thiết kế lại?

Nếu sau khi viết test xuất hiện nhiều trường hợp không có mapping an toàn, hãy cân nhắc thay đổi chiến lược thay vì chèn hàng loạt `try/catch` bỏ dữ liệu:

- Không xác định được owner của ghi chú cũ.
- Không bảo đảm hợp lệ của file ảnh từ bản cũ, trong khi schema mới yêu cầu metadata không thể suy ra.
- Database quá lớn khiến rebuild cần dung lượng mà thiết bị phổ biến không có.
- Schema cũ có trigger/view/FTS hoặc bảng phụ chưa được thống kê.
- Có nhiều client/bản build khác nhau sử dụng cùng database không đồng bộ schema.

Các phương án có thể là staged migration nhiều version, giữ legacy table tạm có hợp đồng rõ, migration dữ liệu theo từng lô **sau khi** có đủ metadata và idempotent checkpoint, hoặc hướng dẫn khôi phục có xác nhận. **Không** làm công việc bất đồng bộ trong `Migration.migrate()` nếu nó buộc phải hoàn tất trước khi Room xác minh schema.

## 15. Bài thực hành: nâng cấp sổ tay v1 mà không làm mất dữ liệu cũ

**Đề bài.** Bạn duy trì ứng dụng Android Kotlin/Compose với Room. Người dùng đã cài bản v1. Bản v2 bổ sung nhiều tài khoản, cờ `favorite` và khóa ngoại ghép cho ảnh. Người học cần xây test migration **từ schema v1 đã export**, có fixture rõ ràng, rồi đánh giá cả schema v2 lẫn giá trị cũ.

### 15.1. Dữ kiện dùng chung của các ca

**Schema v1 (version=1):**

```sql
notes(
    noteId TEXT NOT NULL PRIMARY KEY,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    updatedAtMs INTEGER NOT NULL
)

attachments(
    attachmentId TEXT NOT NULL PRIMARY KEY,
    noteId TEXT NOT NULL,
    mimeType TEXT NOT NULL,
    localPath TEXT NOT NULL,
    FOREIGN KEY(noteId) REFERENCES notes(noteId)
        ON DELETE CASCADE
)
```

**Schema v2 (version=2):**

```sql
notes(
    accountId TEXT NOT NULL,
    noteId TEXT NOT NULL,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    updatedAtMs INTEGER NOT NULL,
    favorite INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY(accountId,noteId)
)

attachments(
    accountId TEXT NOT NULL,
    attachmentId TEXT NOT NULL,
    noteId TEXT NOT NULL,
    mimeType TEXT NOT NULL,
    localPath TEXT NOT NULL,
    PRIMARY KEY(accountId,attachmentId),
    FOREIGN KEY(accountId,noteId)
        REFERENCES notes(accountId,noteId)
        ON UPDATE CASCADE
        ON DELETE CASCADE
)
```

**Fixture v1 chuẩn (reset trước mỗi ca):**

| Bảng | ID | Giá trị |
| --- | --- | --- |
| notes | `note-01` | title “Đi chợ”, content “Sữa và bánh mì”, updatedAtMs 1700000000000 |
| notes | `note-02` | title “Công việc”, content gồm dấu nháy và newline, updatedAtMs 0 |
| notes | `note-03` | title “Ảnh 📷”, content “Ghi chú không ảnh”, updatedAtMs 1700000000123 |
| attachments | `att-01` | note-01, image/jpeg, images/a.jpg |
| attachments | `att-02` | note-01, image/png, images/b.png |
| attachments | `att-03` | note-02, image/webp, images/c.webp |

Quy tắc migration: mọi row cũ nhận `accountId="legacy-local"`, mọi note nhận `favorite=0`, các giá trị còn lại giữ nguyên. **Chưa** gắn dữ liệu với `acct-A` hay `acct-B` nếu chưa có xác minh owner sau nâng cấp.

**Các ca A–G độc lập.** Bắt đầu mỗi ca bằng đúng schema v1 và fixture của ca, trừ khi ca đó ghi “database trống” hoặc thêm điều kiện dữ liệu riêng. **Không cộng dồn** kết quả xóa/cập nhật của ca trước vào ca sau.

### 15.2. Ca A — Migration bình thường với đủ 3 ghi chú/3 ảnh

Chạy `MIGRATION_1_2` từ schema v1 thật tới v2.

**Câu hỏi:**

1. Vì sao cần giữ file `1.json` do Room v1 xuất trước khi viết test?
2. Dùng hai API nào của `MigrationTestHelper` để tạo database cũ và chạy validation v2?
3. Sau migration, `SELECT COUNT(*) FROM notes` và `attachments` phải trả bao nhiêu?
4. `favorite` và `accountId` của mọi ghi chú cũ phải có giá trị gì?
5. `note-01` phải có bao nhiêu ảnh, `note-03` bao nhiêu ảnh?
6. Nêu ba assertion ngoài COUNT giúp phát hiện đổi dữ liệu nhầm.
7. Vì sao cần kiểm tra `PRAGMA foreign_key_check` và `PRAGMA table_info(notes)` ngay cả khi Room đã trả database?

### 15.3. Ca B — Một migration tạo đúng row nhưng quên index

Độc lập với A: một lập trình viên copy đủ 3 notes và 3 attachments, tạo composite PK, FK đúng, nhưng **quên** index `index_notes_accountId_updatedAtMs_noteId` được định nghĩa trong `NoteEntity`.

**Câu hỏi:**

1. Assertion dữ liệu `COUNT(*)=3` có phát hiện lỗi thiếu index không?
2. `runMigrationsAndValidate(name,2,true,MIGRATION_1_2)` được kỳ vọng phản ứng thế nào?
3. Có nên sửa entity v2 bỏ index chỉ để test pass không?
4. Một truy vấn nào giúp tự kiểm tra index hiện có bằng SQLite?
5. Vì sao thiếu index có thể là lỗi cả về **schema contract lẫn hiệu năng**, dù dữ liệu vẫn đúng?

### 15.4. Ca C — Drop parent quá sớm

Độc lập với A/B: migration lỗi có thứ tự:

```sql
-- Sai thứ tự với v1 còn bảng con có FK CASCADE:
DROP TABLE notes;
-- Mới bắt đầu copy attachments sau khi bảng cha đã bị drop.
```

**Câu hỏi:**

1. Bảng `attachments` v1 có thể bị ảnh hưởng như thế nào?
2. Vì sao không nên dùng `PRAGMA foreign_keys=OFF` bên trong transaction như cách “chữa tạm”?
3. Hãy sắp xếp lại các bước dùng `notes_new` và `attachments_stage`.
4. Sau khi tạo bảng v2 cuối, dùng PRAGMA và JOIN nào để kiểm tra attachment không orphan và vẫn trỏ đúng note?
5. Nếu transaction bị lỗi, app nên làm gì với database và dữ liệu người dùng?

### 15.5. Ca D — Database v1 hoàn toàn trống

Độc lập với A–C: người dùng đã cài v1 nhưng chưa lưu ghi chú hoặc ảnh nào.

**Câu hỏi:**

1. Sau migration v2, số row notes/attachments phải bằng bao nhiêu?
2. Có nên tự tạo note mới cho `legacy-local` chỉ để biết migration đã chạy không?
3. `PRAGMA table_info(notes)` vẫn phải cho thấy những cột/PK/default nào?
4. Vì sao test database trống **không thể thay** test có 3 notes/3 attachments?

### 15.6. Ca E — Claim namespace gặp trùng khóa

Độc lập với A–D: migration v1→v2 thành công. Bước nghiệp vụ **sau khi xác minh account A** muốn chuyển 3 notes legacy sang `acct-A`, nhưng trong v2 đã có sẵn một note của `acct-A` với `noteId="note-01"`.

**Câu hỏi:**

1. Nếu chạy `UPDATE notes SET accountId='acct-A' WHERE accountId='legacy-local'`, ràng buộc nào có thể báo lỗi?
2. `INSERT OR REPLACE` có phải cách an toàn để bỏ qua trùng ID không?
3. Những bảng/định danh nào cần được giữ đồng bộ nếu quyết định remap noteId?
4. Bước claim có thuộc `Migration(1,2)` không, khi bản v2 chưa chắc có session người dùng?
5. Khi không có cách xác minh owner hoặc merge an toàn, trạng thái đúng của dữ liệu cũ là gì?

### 15.7. Ca F — App đóng ngay sau migration, chưa được phép sync

Độc lập với A–E: v2 migration và schema validation thành công. Room chứa 3 notes/3 attachments ở `legacy-local`. Trước khi người dùng claim, app bị Android kill; sau đó người dùng `acct-B` mở lại app và WorkManager có một công việc đồng bộ chờ chạy.

**Câu hỏi:**

1. Các row đã migrate có còn trên disk sau process death không?
2. WorkManager có được upload ba ghi chú legacy bằng token B không?
3. UI có thể hiển thị trạng thái nào để người dùng hiểu dữ liệu cũ đang chờ xử lý?
4. Có được đánh dấu “đã đồng bộ” chỉ vì Room mở và Worker enqueue thành công không?
5. Nêu các bài test tách biệt để kiểm chứng schema, policy owner và sync.

### 15.8. Ca G — Lỗi ở giữa migration và bài toán rollback

Độc lập với A–F: `Migration(1,2)` đã cập nhật title của `note-01` thành “GIÁ TRỊ TẠM” rồi ném exception **trước khi kết thúc migration**.

**Câu hỏi:**

1. Nếu Room quản lý transaction upgrade đúng, database có được phép giữ title tạm mà đánh dấu version 2 không?
2. Bài test cần kiểm tra điều gì **sau khi bắt exception**, thay vì chỉ `assertThrows` rồi dừng?
3. Có nên bật `fallbackToDestructiveMigration()` để “lần sau app mở được” không?
4. Phân biệt rollback của một transaction migration với việc hạ version ứng dụng từ v2 về v1.
5. Nếu corruption quá nặng để mở lại database, kết luận PASS hay cần báo trạng thái nào?

### 15.9. Gợi ý tự đối chiếu

| Ca | Kết quả đúng |
| --- | --- |
| A — Schema source | `1.json` do Room v1 export, không tự dựng từ entity v2. |
| A — API | `createDatabase(name,1)` tạo DB v1; `runMigrationsAndValidate(name,2,true,MIGRATION_1_2)` validate v2. |
| A — Counts | **3 notes, 3 attachments**, không mất và không thêm row ngoài ý định. |
| A — Default/owner | Toàn bộ notes favorite=0, toàn bộ notes/attachments accountId=legacy-local. |
| A — Relation | note-01 có **2** ảnh, note-02 có **1**, note-03 **0**. |
| A — Giá trị | Giữ title Unicode, dấu nháy/newline, timestamp 0 và localPath/MIME đúng từng ảnh. |
| A — PRAGMA | `foreign_key_check` không trả lỗi; `table_info` cho thấy PK/default/NOT NULL đúng. |
| B — Thiếu index | COUNT không phát hiện; schema validation/index kiểm tra phải báo sai. |
| B — Cách sửa | Tạo đúng index theo schema contract; không xóa yêu cầu khỏi entity chỉ để test qua. |
| C — Drop parent | Có nguy cơ cascade làm mất child/FK fail; stage cả notes và attachments trước khi drop old. |
| C — Quan hệ | Tạo FK ghép tới notes v2, `foreign_key_check` sạch và JOIN scope account/note đúng. |
| C — Exception | Rollback; giữ database/dữ liệu để xử lý, không tự xóa bằng destructive fallback. |
| D — Trống | **0 notes, 0 attachments**, vẫn có schema v2 đầy đủ, không tạo note giả. |
| D — Phạm vi | Test trống chỉ bắt lỗi giả định row luôn có; không thay fixture có dữ liệu và FK. |
| E — Trùng khóa | PK `(acct-A,note-01)` collision, transaction claim cần fail hoặc merge/remap có kiểm soát. |
| E — REPLACE | Không an toàn vì có thể làm mất dữ liệu cũ và kéo theo cascade. |
| E — Remap | Cần mapping note/attachments/outbox/deep links, không chỉ sửa noteId một bảng. |
| E — Owner | Claim là bước nghiệp vụ sau xác thực, không tự làm trong SQL migration khi chưa có owner. |
| F — Process death | Dữ liệu đã commit còn trên disk; app mới đọc Room v2 và hiện NeedsOwnerClaim. |
| F — WorkManager | Không upload legacy bằng token B, chờ owner claim/session đúng. |
| F — Đồng bộ | Room open và enqueue không phải server ACK. |
| G — Rollback | Transaction lỗi phải không đánh dấu v2 hoàn tất; cần mở lại/check data v1 còn title gốc. |
| G — Destructive fallback | Không sử dụng với ghi chú/offline outbox có dữ liệu duy nhất. |
| G — Corruption | Nếu chưa chứng minh rollback/data integrity thì **FAIL hoặc INCONCLUSIVE theo bằng chứng**, không được đánh PASS. |

### 15.10. Checklist thực hành trước khi nâng version Room của sản phẩm

1. **Lưu schema lịch sử:** commit JSON của mọi Room version còn được hỗ trợ từ source đã phát hành.
2. **Đọc diff schema:** liệt kê cột, nullability, SQL default, PK, FK, index, trigger/view liên quan.
3. **Ghi bất biến dữ liệu:** row count, key, giá trị, liên kết, owner và trường mới.
4. **Viết migration local:** không network, không tự suy accountId, không drop nhầm parent/child.
5. **Dựng fixture v1:** dùng `MigrationTestHelper.createDatabase()` từ schema đã export, không khởi tạo v2 trống.
6. **Đo cả schema lẫn data:** `runMigrationsAndValidate()` cộng assertion từng field/row/FK/index.
7. **Kiểm tra composite PK/FK:** trùng noteId khác account được, trùng cặp không được, cascade scoped đúng.
8. **Kiểm tra default SQL:** `@ColumnInfo(defaultValue="0")` và DDL `DEFAULT 0` khớp nhau.
9. **Không mất dữ liệu:** fixture cũ, database trống, corruption và exception giữa migration đều có test.
10. **Test Room runtime:** app v2 thực sự đăng ký migration, DAO query đọc được dữ liệu đã chuyển.
11. **Test đường nhiều version:** oldest supported version và những path app phát hành có thể chọn.
12. **Giữ dữ liệu legacy riêng:** claim account sau xác minh, xử lý collision an toàn.
13. **WorkManager có policy:** không upload dữ liệu legacy qua token account khác, không tự coi enqueue là ACK.
14. **Test file riêng:** nếu metadata ảnh có path, kiểm tra file còn đọc được; FK cascade không xóa bytes.
15. **Test upgrade thực:** cài v1 → tạo dữ liệu → cài v2 giữ data → so sánh; không uninstall trước.
16. **Kiểm tra hiệu năng:** fixture lớn, thiết bị cấu hình thấp, dung lượng trống và thời gian migrate.
17. **Fail an toàn:** không dùng destructive fallback cho dữ liệu người dùng, giữ bản có lỗi để hỗ trợ khôi phục.
18. **Phân loại kết quả:** PASS khi có bằng chứng schema+data+policy, FAIL khi bất biến bị phá, INCONCLUSIVE khi thiếu source schema/test setup.

### 15.11. Tài liệu kỹ thuật để đối chiếu trong dự án thật

Các API quan trọng cần tra cứu theo **phiên bản Room dự án đã khóa**:

- **Android Developers — Room migrations:** `https://developer.android.com/training/data-storage/room/migrating-db-versions`, phân biệt auto/manual migrations và đăng ký migration.
- **Android Developers — Room migration test:** `https://developer.android.com/training/data-storage/room/migrating-db-versions#test`, `MigrationTestHelper`, `createDatabase()` và `runMigrationsAndValidate()`.
- **Android Developers — Room schemas:** hướng dẫn export schema và quản lý file JSON theo Gradle plugin/KSP/KAPT.
- **SQLite — ALTER TABLE / foreign key:** quy tắc rebuild bảng và ràng buộc foreign keys theo phiên bản SQLite thực tế trên thiết bị.

**Kết luận:** kiểm thử Room migration không kết thúc ở việc ứng dụng v2 mở database thành công. Phải bắt đầu bằng **schema v1 được Room export thật**, chèn fixture đại diện cho dữ liệu đã tồn tại, chạy migration v1→v2, xác minh **schema mới, toàn bộ giá trị cũ, khóa ghép, default, index và foreign key**. Khi migration đổi ý nghĩa dữ liệu, như thêm `accountId`, phải giữ dữ liệu ở namespace an toàn rồi mới claim theo authorization; không để Compose hoặc WorkManager tự đoán chủ sở hữu. Một bản nâng cấp đáng tin cậy giữ được ghi chú offline và ảnh liên kết **cả khi test thất bại, process bị gián đoạn hoặc người dùng nhiều tháng sau mới mở ứng dụng**, thay vì hy sinh dữ liệu để đổi lấy một màn hình khởi động không lỗi.
