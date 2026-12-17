# Chuyển khóa ghi chú đơn sang khóa theo tài khoản

Một ứng dụng ghi chú Android ban đầu chỉ cho phép một người dùng trên mỗi bản cài đặt. Bảng Room `notes` có một khóa chính duy nhất: `id`. Sau khi bổ sung đăng nhập và chuyển đổi tài khoản, yêu cầu thay đổi: hai tài khoản khác nhau có thể cùng có một ghi chú mang ID `n-100`, nhưng **không được đọc, sửa hoặc đồng bộ nhầm dữ liệu của nhau**.

Đây không chỉ là thao tác thêm một cột `accountId`. Nếu ứng dụng vẫn tìm ghi chú bằng `noteId` mà bỏ qua tài khoản, việc chuyển khóa chính có thể tạo **rò rỉ dữ liệu xuyên tài khoản**. Nếu quá trình nâng cấp tự gán mọi ghi chú cũ cho tài khoản đang đăng nhập mà chưa xác minh chủ sở hữu, dữ liệu có thể bị gán sai. Nếu outbox đồng bộ vẫn chỉ giữ ID ghi chú đơn, Worker có thể gửi bản ghi của tài khoản A với thông tin xác thực của tài khoản B.

Bài học thuộc chương **Nâng cấp dữ liệu** trong lộ trình **ANDROID_APPLICATION_DEVELOPMENT**, xây dựng ứng dụng Android bằng **Kotlin và Jetpack Compose**, điều phối UI bằng **ViewModel/Flow**, lưu bền vững với **Room**, hỗ trợ offline-first và đồng bộ qua **WorkManager**, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play. Trọng tâm là **di trú schema và dữ liệu từ khóa chính đơn sang khóa ghép theo tài khoản**, giữ đúng chủ sở hữu và không làm mất ghi chú hiện có.

## 1. Kết quả học tập

Hoàn thành bài, bạn có thể:

1. Mô tả khác biệt giữa khóa `noteId` toàn cục và khóa ghép `(accountId, noteId)`.
2. Giải thích tại sao `ALTER TABLE ADD COLUMN accountId` **chưa đủ** để thay khóa chính trong SQLite.
3. Thiết kế `@Entity(primaryKeys = ["accountId", "noteId"])` với các trường bắt buộc và index phục vụ truy vấn theo tài khoản.
4. Viết **manual Room Migration** tạo bảng mới, sao chép dữ liệu, thay bảng cũ và tạo index đúng schema.
5. Xử lý ghi chú cũ **chưa xác định chủ sở hữu** bằng một phạm vi cách ly; không đoán account ID theo phiên đăng nhập hiện tại.
6. Thực hiện bước **claim/import dữ liệu cũ** có kiểm tra quyền sở hữu và va chạm khóa.
7. Cập nhật mọi DAO/repository, navigation argument, Room Flow và logic WorkManager để truy cập theo tài khoản.
8. Hiểu cách di trú các bảng phụ có khóa ngoại, chẳng hạn outbox, attachment hoặc nhãn liên kết tới ghi chú.
9. Kiểm thử nâng cấp từ database cũ, bảo toàn dữ liệu, sự cô lập tài khoản, va chạm ID và rollback khi migration lỗi.
10. Nhận biết các vấn đề vận hành: exported schemas, backup/restore, nâng cấp nhiều phiên bản, logout/login và phát hành an toàn.

## 2. Bài toán cụ thể: từ một người dùng sang nhiều tài khoản

Giả sử phiên bản 1 của ứng dụng chỉ dùng bảng:

```text
notes (v1)
┌──────────┬────────────────────┬──────────────────┐
│ id (PK)  │ title              │ body             │
├──────────┼────────────────────┼──────────────────┤
│ n-100    │ Mua sữa            │ Hai hộp          │
│ n-101    │ Họp nhóm           │ 9 giờ sáng       │
└──────────┴────────────────────┴──────────────────┘
```

Ở phiên bản 2, ứng dụng có thể đăng nhập vào tài khoản `acct_A` hoặc `acct_B`. Mỗi tài khoản có không gian ghi chú riêng:

```text
notes (v2)
┌───────────┬──────────┬───────────────────┐
│ accountId │ noteId   │ title             │
├───────────┼──────────┼───────────────────┤
│ acct_A    │ n-100    │ Mua sữa           │
│ acct_A    │ n-101    │ Họp nhóm          │
│ acct_B    │ n-100    │ Kế hoạch cá nhân  │
└───────────┴──────────┴───────────────────┘

PRIMARY KEY (accountId, noteId)
```

Cả `acct_A` và `acct_B` đều có thể có `noteId = "n-100"`. Hai row khác nhau vì **tổ hợp** giá trị mới là duy nhất.

### Bất biến cần giữ

- Trong **một tài khoản**, mỗi `noteId` chỉ tương ứng một ghi chú.
- Hai tài khoản khác nhau có thể dùng cùng `noteId`.
- Mọi phép đọc/sửa/xóa phải có **account scope** phù hợp, không chỉ ID.
- Một lệnh đồng bộ phải biết mình thuộc tài khoản nào.
- Ghi chú trước nâng cấp chỉ được gán cho tài khoản khi có **căn cứ xác định chủ sở hữu**.
- Nếu di trú thất bại, ứng dụng không được âm thầm xóa ghi chú để khởi động cho “êm”.

**Cẩn trọng:** khóa chính là một ràng buộc dữ liệu cục bộ, không phải cơ chế xác thực. Server vẫn phải kiểm tra quyền sở hữu từ token/phiên xác thực. Không tin `accountId` gửi từ UI hoặc mạng như một chứng cứ người gọi có quyền đọc dữ liệu đó.

## 3. Vì sao không chỉ thêm cột accountId?

Một cách làm hấp tấp:

```sql
ALTER TABLE notes
ADD COLUMN accountId TEXT NOT NULL DEFAULT 'acct_A';
```

Nó thêm cột nhưng **không thay khóa chính cũ**. SQLite vẫn coi `id` là khóa duy nhất toàn bảng. Nếu tài khoản B tạo ghi chú `n-100`, câu lệnh insert vẫn bị xung đột với ghi chú `n-100` của A.

Ngoài ra, `DEFAULT 'acct_A'` có thể **gán toàn bộ dữ liệu lịch sử cho sai người**. Đây là lỗi riêng tư nghiêm trọng nếu phiên bản cũ từng dùng nhiều tài khoản hoặc người dùng hiện đăng nhập không chắc là chủ dữ liệu cũ.

### SQLite không cung cấp ALTER đơn giản để đổi primary key

Trong nhiều thay đổi schema, SQLite hỗ trợ thêm cột hoặc đổi tên bảng/cột. Nhưng chuyển từ:

```sql
PRIMARY KEY (id)
```

sang:

```sql
PRIMARY KEY (accountId, noteId)
```

thường phải **tạo bảng mới với khóa đúng, sao chép dữ liệu, thay bảng cũ và dựng lại các index/ràng buộc liên quan**.

### Mô hình an toàn

```mermaid
flowchart TD
    A["Database v1: notes(id PK)"] --> B["Room Migration 1 → 2"]
    B --> C["Tạo notes_new: PK(accountId, noteId)"]
    C --> D["Sao chép dữ liệu cũ vào scope tạm cách ly"]
    D --> E["Kiểm tra ràng buộc và thay bảng"]
    E --> F["Database v2: notes(accountId, noteId)"]
    F --> G{"Đã xác minh chủ sở hữu dữ liệu cũ?"}
    G -- "Chưa" --> H["Tiếp tục cách ly; không hiển thị cho tài khoản bất kỳ"]
    G -- "Có" --> I["Gán scope cũ trong transaction riêng"]
    I --> J["DAO/Worker thao tác theo accountId"]
```

Để minh họa, bài dùng một **scope tạm dành cho dữ liệu chưa gán chủ**. Trong sản phẩm thực tế, cách xác nhận chủ sở hữu phụ thuộc kiến trúc tài khoản trước khi nâng cấp.

## 4. Thiết kế khóa: accountId nào và noteId nào?

### Account ID phải ổn định

Ưu tiên một định danh tài khoản **ổn định do hệ thống xác thực cấp**, chẳng hạn internal user ID:

```text
acct_A
acct_B
```

Không nên dùng email làm khóa sở hữu lâu dài nếu email có thể đổi hoặc cần ẩn thông tin cá nhân. Không dùng tên hiển thị vì có thể trùng và được thay đổi.

Với app có nhiều môi trường (production/staging) hoặc nhiều tổ chức, định danh tài khoản trong database cần tránh nhập nhằng giữa các namespace nếu dữ liệu của chúng có thể cùng tồn tại. Có thể cần thêm `tenantId` hoặc một account key đã chứa namespace.

### Note ID ổn định trong phạm vi tài khoản

`noteId` có thể là UUID do client sinh hoặc ID server cấp. Khi hỗ trợ offline-first, dùng một định danh client ổn định thường giúp tạo ghi chú trước khi kết nối mạng.

Một điểm cần cân nhắc: nếu server cấp ID mới sau đồng bộ, không nên tùy tiện thay khóa chính đã được nhiều bảng phụ tham chiếu. Có thể giữ `noteId` local ổn định và thêm `serverNoteId` khi server xác nhận. Bài giữ `noteId` không đổi trong quá trình migration.

### Khóa ghép không phải chuỗi tự nối

**Không** lưu khóa chính bằng cách nối thẳng:

```kotlin
val key = accountId + ":" + noteId
```

nếu không có quy tắc escape/namespace chặt chẽ. Ví dụ `("a:b", "c")` và `("a", "b:c")` có thể tạo cùng chuỗi `"a:b:c"`.

Room/SQLite cho phép **khóa ghép thực**, nên dùng hai cột độc lập và `PRIMARY KEY (accountId, noteId)` để loại bỏ kiểu nhập nhằng này.

## 5. Khảo sát và cố định schema phiên bản 1

Trong ví dụ xuyên suốt, schema cũ được xác định **rõ ràng** như sau:

```sql
CREATE TABLE IF NOT EXISTS notes (
    id TEXT NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    updatedAtEpochMillis INTEGER NOT NULL,
    PRIMARY KEY(id)
);
```

Giả định:

- `id`, `title`, `body` không null.
- `updatedAtEpochMillis` là thời điểm dạng `INTEGER` (Kotlin `Long`).
- Trong v1 **chưa có accountId**, chưa có bảng phụ với foreign key trong ví dụ migration cốt lõi.
- Mỗi row v1 có `id` khác nhau nhờ primary key.

**Không được áp đoạn SQL của bài lên một database không có đúng schema này.** Nếu dự án thật dùng `note_id`, có cột `isPinned`, có `FOREIGN KEY` hoặc dùng ID tự tăng kiểu `INTEGER`, migration phải được viết dựa trên schema **đã phát hành** của dự án.

### Vì sao cần exported schema?

Room hỗ trợ xuất schema JSON cho từng version khi cấu hình `exportSchema = true`. Tệp schema đã phát hành giúp:

- Xác minh chính xác tên bảng/cột, loại SQLite, primary key và index của v1.
- Tạo database cũ trong migration tests.
- Phát hiện sự khác biệt giữa migration SQL và entity mới.
- Hỗ trợ nâng cấp nhiều bước, chẳng hạn 1 → 2 → 3.

Không nên tự suy schema v1 chỉ từ Kotlin entity hiện tại. Entity đã đổi không cho biết chắc người dùng đang giữ cấu trúc nào trên máy.

## 6. Khai báo Entity phiên bản 2 với khóa ghép

Entity mới:

```kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"],
    indices = [
        Index(value = ["accountId", "updatedAtEpochMillis"])
    ]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val updatedAtEpochMillis: Long
)
```

### Giải thích

- `primaryKeys = ["accountId", "noteId"]` thay cho `@PrimaryKey val id` của v1.
- `accountId` và `noteId` là **không nullable**; cột tham gia khóa chính phải có giá trị hợp lệ.
- `Index(accountId, updatedAtEpochMillis)` giúp các truy vấn lọc theo tài khoản và sắp xếp theo thời điểm sửa đổi.
- Khóa ghép tự tạo ràng buộc duy nhất trên cặp `(accountId, noteId)`; không tạo `UNIQUE(noteId)` riêng vì sẽ lại ngăn ID trùng giữa hai tài khoản.

### Không giữ primary key cũ cùng lúc

Đoạn sai ý đồ:

```kotlin
@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class BadNoteEntity(
    @PrimaryKey val noteId: String,
    val accountId: String
)
```

Không định nghĩa khóa chính ở cả cấp Entity và thuộc tính như thế. Với khóa ghép, khai báo ở `@Entity(primaryKeys = ...)` và bỏ annotation `@PrimaryKey` trên từng field.

### Có cần index riêng cho accountId?

Vì `accountId` đứng đầu khóa ghép, SQLite thường có thể sử dụng index của primary key cho truy vấn `WHERE accountId = ...`. Index bổ sung `(accountId, updatedAtEpochMillis)` nhằm phục vụ mẫu truy vấn sắp xếp thường dùng. Đừng thêm mọi index theo trực giác: index tăng chi phí ghi và dung lượng lưu trữ; xem `EXPLAIN QUERY PLAN` và các truy vấn thực tế khi tối ưu.

## 7. Bài toán dữ liệu cũ chưa biết chủ sở hữu

Giả sử phiên bản 1 chưa có tài khoản. Khi Room mở database v1 để nâng cấp, **chưa chắc bạn đã có một accountId được xác minh**:

- Người dùng có thể chưa đăng nhập.
- Token có thể hết hạn.
- Tài khoản vừa được đổi trên thiết bị.
- Ứng dụng có thể khởi chạy trong chế độ offline.
- Nếu bản cũ từng hỗ trợ nhiều phiên nhưng không ghi accountId cho row, không có đủ thông tin để tự suy ra chủ sở hữu từng ghi chú.

**Không dùng `currentSession.accountId` tại thời điểm mở DB để nhận vơ toàn bộ ghi chú cũ**, trừ khi thiết kế cũ bảo đảm chắc rằng tất cả thuộc đúng tài khoản đó và có cơ sở được kiểm chứng.

### Chiến lược bài học: scope cách ly

Khi migrate schema, ta dùng một marker **chỉ tồn tại nội bộ**, ví dụ:

```kotlin
const val LEGACY_UNASSIGNED = "__legacy_unassigned__"
```

Mỗi note v1 được copy sang `accountId = LEGACY_UNASSIGNED`. Marker này:

- **Không phải** một tài khoản thật.
- **Không được** hệ thống xác thực cấp cho người dùng.
- **Không được** dùng làm token hoặc server account ID.
- **Không được** cho DAO của phiên người dùng hiện tại truy vấn như một account hợp lệ.
- Chỉ biểu thị: “Row cũ vẫn còn, nhưng chưa chứng minh được chủ sở hữu”.

Sau khi ứng dụng có cơ chế xác định quyền sở hữu, các row có thể được **claim/import** trong một transaction riêng. Nếu không có căn cứ, chúng phải tiếp tục cách ly hoặc dùng quy trình hỗ trợ/nhập dữ liệu có kiểm soát.

### Khi nào có thể gán trực tiếp?

Nếu sản phẩm có metadata cũ đáng tin cậy liên kết **từng row** với người sở hữu và cơ chế migrate truy cập nó một cách an toàn, có thể ánh xạ chính xác trong migration. Nhưng một **tài khoản đang đăng nhập** không tự động là chủ mọi bản ghi lịch sử. Bài chọn staging marker để tránh suy đoán và làm rõ an toàn dữ liệu.

## 8. Viết manual Migration 1 → 2

Đây là ví dụ dùng API Room migration kiểu `SupportSQLiteDatabase`, phù hợp các dự án còn sử dụng đường Room/SQLite OpenHelper tương ứng. Nếu dự án dùng Room phiên bản mới cấu hình `SQLiteDriver`, hãy dùng API `Migration`/`SQLiteConnection` tương thích cấu hình đó; không trộn hai chữ ký `migrate`.

### Khai báo Migration

```kotlin
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

const val LEGACY_UNASSIGNED =
    "__legacy_unassigned__"

val MIGRATION_1_2 = object : Migration(1, 2) {
    override fun migrate(
        db: SupportSQLiteDatabase
    ) {
        // 1. Tạo bảng mới với composite primary key.
        db.execSQL(
            """
            CREATE TABLE IF NOT EXISTS notes_new (
                accountId TEXT NOT NULL,
                noteId TEXT NOT NULL,
                title TEXT NOT NULL,
                body TEXT NOT NULL,
                updatedAtEpochMillis INTEGER NOT NULL,
                PRIMARY KEY(accountId, noteId)
            )
            """.trimIndent()
        )

        // 2. Di chuyển row cũ vào phạm vi cách ly.
        //    Dùng bind argument, không nối SQL từ accountId.
        db.execSQL(
            """
            INSERT INTO notes_new (
                accountId,
                noteId,
                title,
                body,
                updatedAtEpochMillis
            )
            SELECT
                ?,
                id,
                title,
                body,
                updatedAtEpochMillis
            FROM notes
            """.trimIndent(),
            arrayOf(LEGACY_UNASSIGNED)
        )

        // 3. Thay thế bảng cũ.
        db.execSQL("DROP TABLE notes")
        db.execSQL(
            "ALTER TABLE notes_new RENAME TO notes"
        )

        // 4. Tạo index khớp với @Entity mới.
        db.execSQL(
            """
            CREATE INDEX IF NOT EXISTS
                index_notes_accountId_updatedAtEpochMillis
            ON notes (accountId, updatedAtEpochMillis)
            """.trimIndent()
        )
    }
}
```

**Ràng buộc quan trọng:** đoạn migration này giả định **chỉ có bảng notes v1 như mục 5 và không có foreign key khác trỏ tới notes**. Nếu có bảng con `attachments` hoặc `outbox_commands` đang tham chiếu khóa cũ, phải xây lại các quan hệ liên quan trước/đồng thời bằng kế hoạch riêng (mục 19); không sao chép đoạn `DROP TABLE notes` đơn giản rồi kỳ vọng foreign key vẫn đúng.

### Vì sao dùng bảng `notes_new`?

SQLite không cho thay trực tiếp khóa chính cũ bằng một lệnh `ALTER COLUMN PRIMARY KEY` phổ thông. Việc tạo bảng mới:

1. Cố định cấu trúc cột của v2.
2. Cố định khóa chính `(accountId, noteId)` ngay từ đầu.
3. Cho phép chuyển tên cột `id` thành `noteId` trong câu `INSERT ... SELECT`.
4. Buộc dữ liệu mới đi qua những ràng buộc SQLite của schema đích.
5. Giúp Room xác minh schema v2 sau khi migration hoàn tất.

### Vì sao copy trước khi drop?

Vì dữ liệu v1 nằm ở bảng `notes`. Nếu drop trước khi copy, dữ liệu có thể mất. Migration tạo bảng đích, copy dữ liệu, **rồi mới** thay bảng và tạo index.

### Có bị nhân đôi ID note cũ khi copy không?

Không. Ở v1, `id` là primary key nên mỗi note cũ có ID khác nhau. Khi tất cả tạm nằm trong cùng scope `LEGACY_UNASSIGNED`, cặp `(accountId, noteId)` vẫn duy nhất. Nếu dự án thật có dữ liệu bẩn hoặc không có ràng buộc v1 tương ứng, cần bước kiểm tra và chiến lược xử lý xung đột rõ ràng.

## 9. Tại sao Migration phải là một đơn vị nhất quán?

Room thực thi các bước schema migration trong khuôn khổ cơ chế mở/nâng cấp database và transaction tương ứng. Với ví dụ này, SQL thay bảng được thiết kế như **một migration không thể chia thành hai trạng thái phát hành hợp lệ**.

Nếu thao tác copy gặp lỗi:

- Không được đánh dấu database là đã nâng cấp thành công.
- Không được mở UI và giả định bảng v2 hợp lệ.
- Không được bật fallback destructive để “chữa” lỗi bằng cách xóa dữ liệu ghi chú.

Một migration sai schema có thể khiến Room báo lỗi kiểm tra cấu trúc khi mở database. Đây là **tín hiệu phải sửa migration**, không phải lý do xóa dữ liệu của người dùng.

### Không tự quản lý transaction lồng nhau một cách tùy tiện

Đừng tự gọi `BEGIN TRANSACTION` và `COMMIT` bằng `execSQL` bên trong `Migration.migrate` mà chưa kiểm tra hợp đồng Room và driver đang dùng. Room chịu trách nhiệm điều phối quá trình migrate. Tập trung viết các câu SQL thuần, để lỗi propagate lên cơ chế migration.

### Không nuốt exception trong migrate

```kotlin
override fun migrate(db: SupportSQLiteDatabase) {
    try {
        // SQL migration...
    } catch (error: Exception) {
        // SAI: log rồi bỏ qua và để Room thử mở schema hỏng.
    }
}
```

Để lỗi thoát ra ngoài cho Room dừng mở database. Khi nâng cấp production, một migration không hợp lệ cần được sửa và phát hành bản cập nhật phù hợp, không được giả vờ thành công.

## 10. Khai báo RoomDatabase phiên bản 2

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class],
    version = 2,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
}
```

Tạo database:

```kotlin
import androidx.room.Room

val database = Room.databaseBuilder(
    applicationContext,
    NotesDatabase::class.java,
    "notes.db"
)
    .addMigrations(MIGRATION_1_2)
    .build()
```

**Lưu ý:**

- `version = 2` phải khớp đích của migration.
- Tên file `"notes.db"` phải là tên database **người dùng thực sự đã dùng ở v1**; đổi tên file không phải migration và có thể khiến app nhìn như “mất ghi chú”.
- Cấp một instance Room database dùng chung theo phạm vi ứng dụng. Không khởi tạo DB mới mỗi lần composable được vẽ lại.
- Giữ schema export và kiểm thử những đường nâng cấp đã hỗ trợ.

### Không sử dụng destructive fallback để che lỗi

```kotlin
// Tránh áp dụng vô điều kiện cho dữ liệu ghi chú thật.
.fallbackToDestructiveMigration()
```

Tùy phiên bản Room, API fallback có các overload khác nhau; điểm cần nhớ là **destructive migration có thể xóa/recreate bảng và mất dữ liệu người dùng**. Với app ghi chú, không dùng nó như giải pháp thay thế cho `MIGRATION_1_2`.

## 11. Kiểm tra schema mới có khớp Entity không?

Room so sánh cấu trúc thực tế sau migration với schema entity mục tiêu. Cần khớp:

| Thành phần | Schema v2 mong đợi |
| --- | --- |
| Tên bảng | `notes` |
| Khóa chính | `accountId` thứ nhất, `noteId` thứ hai |
| `accountId` | `TEXT NOT NULL` |
| `noteId` | `TEXT NOT NULL` |
| `title`, `body` | `TEXT NOT NULL` |
| `updatedAtEpochMillis` | `INTEGER NOT NULL` |
| Index bổ sung | `index_notes_accountId_updatedAtEpochMillis` trên `accountId, updatedAtEpochMillis` |
| Dữ liệu cũ | Được copy vào `LEGACY_UNASSIGNED` với `noteId = id` cũ |

Với Room, **tên index, thứ tự cột, nullability và primary-key position** đều có thể quan trọng đối với kiểm tra schema. Không đoán rằng hai SQL trông gần giống nhau sẽ được Room coi là giống nhau.

### Tự kiểm tra SQLite bằng PRAGMA

Trong môi trường test:

```sql
PRAGMA table_info('notes');
PRAGMA index_list('notes');
PRAGMA index_info('index_notes_accountId_updatedAtEpochMillis');
```

`PRAGMA table_info` cho biết tên cột, kiểu dữ liệu, nullability và thứ tự trong primary key; `index_list/index_info` giúp kiểm tra các index. Các câu này là **lệnh chẩn đoán**, không phải nội dung cần đặt trong app production mỗi lần mở ghi chú.

## 12. Sau migrate, phải sửa DAO: mọi truy vấn có account scope

Một lỗi phổ biến là sửa Entity/migration nhưng giữ DAO cũ:

```kotlin
// SAI khi noteId chỉ duy nhất bên trong một tài khoản.
@Query("SELECT * FROM notes WHERE noteId = :noteId")
suspend fun findById(noteId: String): NoteEntity?
```

Nếu `acct_A` và `acct_B` cùng có `noteId="n-100"`, câu query chỉ theo `noteId` không nói row của ai. Tùy API, nó có thể trả kết quả không mong đợi hoặc che vấn đề bảo mật.

### DAO phiên bản 2

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {
    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
          AND noteId = :noteId
        LIMIT 1
        """
    )
    suspend fun find(
        accountId: String,
        noteId: String
    ): NoteEntity?

    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
        ORDER BY updatedAtEpochMillis DESC
        """
    )
    fun observeForAccount(
        accountId: String
    ): Flow<List<NoteEntity>>

    @Upsert
    suspend fun upsert(note: NoteEntity)

    @Query(
        """
        UPDATE notes
        SET title = :title,
            body = :body,
            updatedAtEpochMillis = :updatedAt
        WHERE accountId = :accountId
          AND noteId = :noteId
        """
    )
    suspend fun updateText(
        accountId: String,
        noteId: String,
        title: String,
        body: String,
        updatedAt: Long
    ): Int

    @Query(
        """
        DELETE FROM notes
        WHERE accountId = :accountId
          AND noteId = :noteId
        """
    )
    suspend fun delete(
        accountId: String,
        noteId: String
    ): Int
}
```

### Tại sao trả số hàng cập nhật?

`updateText` và `delete` trả `Int` là số row bị ảnh hưởng. Nếu người dùng thuộc account A mà cố sửa note chỉ có ở account B, câu `WHERE accountId = A AND noteId = ...` không khớp và thường trả 0. Repository có thể báo “Không tìm thấy ghi chú trong tài khoản hiện tại” thay vì âm thầm sửa row của B.

**Không dựa duy nhất vào việc UI giấu nút của tài khoản khác.** Tầng repository/DAO phải có account scope; server phải kiểm tra quyền độc lập.

## 13. Khóa ghép và `@Upsert`

`@Upsert` hoạt động trên identity của Entity, tức **cả cặp khóa**:

```kotlin
val a = NoteEntity(
    accountId = "acct_A",
    noteId = "n-100",
    title = "Mua sữa",
    body = "Hai hộp",
    updatedAtEpochMillis = 1000L
)

val b = NoteEntity(
    accountId = "acct_B",
    noteId = "n-100",
    title = "Lịch học",
    body = "Kotlin",
    updatedAtEpochMillis = 2000L
)

dao.upsert(a)
dao.upsert(b)
```

Hai đối tượng này là **hai row khác nhau**, vì `accountId` khác nhau. `@Upsert` không coi `noteId` riêng lẻ là khóa nữa.

### Cẩn trọng với `@Insert(onConflict = REPLACE)`

Nếu dùng SQLite `REPLACE`, xung đột trên **cặp khóa** có thể làm row cũ bị thay theo chính sách SQLite, kéo theo hậu quả với khóa ngoại/triggers tùy schema. Không xem REPLACE là bản cập nhật bình thường trong mọi trường hợp. Khi ứng dụng có nhiều bảng tham chiếu ghi chú, hãy chọn `@Upsert` hoặc SQL update rõ ràng theo nhu cầu, và kiểm thử ảnh hưởng đến bảng con.

### Không dùng `autoGenerate` cho composite PK

Room hỗ trợ những trường hợp khóa tự tăng nhất định khi có một `@PrimaryKey` kiểu số. Với mô hình khóa ghép `(accountId, noteId)`, hãy quản lý `noteId` rõ ràng (UUID, server ID hoặc chiến lược ID ổn định), không kỳ vọng tự thêm `autoGenerate = true` vào một cột của khóa ghép rồi có cùng hành vi như khóa đơn.

## 14. Repository lấy accountId từ đâu?

Không nên để composable gọi:

```kotlin
viewModel.save(
    accountId = "acct_B",
    noteId = "n-100",
    title = "..."
)
```

và coi chuỗi account do UI cung cấp là nguồn xác thực. Thành phần UI có thể dùng account ID để hiển thị, nhưng quyết định ghi vào vùng dữ liệu nào nên gắn với **phiên đăng nhập/nguồn danh tính đáng tin cậy do ứng dụng quản lý**.

### Hợp đồng repository minh họa

```kotlin
data class AccountSession(
    val accountId: String
)

interface SessionProvider {
    fun requireSession(): AccountSession
}

class NotesRepository(
    private val dao: NoteDao,
    private val sessionProvider: SessionProvider
) {
    suspend fun loadNote(noteId: String): NoteEntity? {
        val accountId =
            sessionProvider.requireSession().accountId

        check(accountId != LEGACY_UNASSIGNED)
        return dao.find(accountId, noteId)
    }

    suspend fun saveNote(
        noteId: String,
        title: String,
        body: String,
        updatedAt: Long
    ): Boolean {
        val accountId =
            sessionProvider.requireSession().accountId

        check(accountId != LEGACY_UNASSIGNED)
        return dao.updateText(
            accountId = accountId,
            noteId = noteId,
            title = title,
            body = body,
            updatedAt = updatedAt
        ) == 1
    }
}
```

Đoạn này giả định `SessionProvider` đồng bộ trả được một phiên hợp lệ. Trong app thật, phiên có thể lưu bằng DataStore hoặc được cấp bất đồng bộ; cách lấy session phải phù hợp lifecycle và tránh race khi đổi tài khoản.

### Race đổi tài khoản khi coroutine đang chạy

Kịch bản:

1. Người dùng ở tài khoản A và nhấn Lưu.
2. Coroutine bắt đầu xử lý.
3. Người dùng đăng xuất và đăng nhập B.
4. Một thao tác bất đồng bộ vẫn chạy.

Nếu code “lấy account hiện tại” **ở nhiều thời điểm khác nhau** trong cùng request, có thể đọc ghi ở account A nhưng tạo lệnh đồng bộ bằng account B. Cần:

- **Chụp account identity** khi bắt đầu một thao tác.
- Đảm bảo thao tác hợp lệ với phiên/ủy quyền còn hiệu lực theo chính sách.
- Dùng **một accountId nhất quán** xuyên DAO và outbox.
- Khi account thay đổi, hủy hoặc cách ly các luồng UI cũ theo thiết kế.
- Worker phải dùng credential/tài khoản đúng của command, không đơn thuần “token người đang đăng nhập”.

Account ID ở tầng local chỉ chống nhầm row; backend vẫn cần xác minh quyền với dữ liệu server.

## 15. UI Compose và StateFlow không được lóe dữ liệu tài khoản cũ

Khi chuyển tài khoản, ViewModel có thể đã giữ một `StateFlow` danh sách ghi chú từ A. Nếu màn hình B hiển thị giá trị replay cũ trong một khung hình, nội dung của A có thể **xuất hiện nhầm** dù DAO sau đó lọc đúng.

### Đổi luồng quan sát bằng `flatMapLatest`

```kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf

interface AccountStore {
    val currentAccountId: Flow<String?>
}

@OptIn(ExperimentalCoroutinesApi::class)
fun observeCurrentAccountNotes(
    store: AccountStore,
    dao: NoteDao
): Flow<List<NoteEntity>> =
    store.currentAccountId.flatMapLatest { id ->
        if (id == null) {
            flowOf(emptyList())
        } else {
            dao.observeForAccount(id)
        }
    }
```

`flatMapLatest` hủy việc thu thập luồng cũ khi account thay đổi. Nhưng **một Flow chỉ chứa List không có identity** vẫn có nguy cơ bị UI hiển thị giá trị cũ được cache/replay trong một khoảng chuyển tiếp.

### Đưa account identity vào UI state

```kotlin
sealed interface AccountNotesUiState {
    data object SignedOut : AccountNotesUiState

    data class Loading(
        val accountId: String
    ) : AccountNotesUiState

    data class Ready(
        val accountId: String,
        val notes: List<NoteEntity>
    ) : AccountNotesUiState
}
```

Với state này, UI có thể **so accountId hiện tại với accountId của snapshot** trước khi vẽ danh sách. Khi khác nhau, chỉ hiển thị loading/empty và không hiển thị ghi chú cũ.

Một cách phối hợp:

- `currentAccountId` là tín hiệu danh tính hiện hành.
- Luồng DAO phát `Ready(accountId, notes)`, và khi bắt đầu account mới có thể phát `Loading(accountId)`.
- Route/host **không render `Ready(A)` nếu session hiện tại đã là B**.
- Dọn các state cục bộ như “ghi chú đang chọn” nếu thuộc account khác.
- Nếu giữ nhiều ViewModel trong Navigation back stack, mỗi ViewModel phải được scope/validate theo phiên tương ứng.

Không chỉ đặt `notes = emptyList()` trong một callback logout rồi coi là đủ: khi dữ liệu cũ còn trong shared cache hoặc coroutine chưa hủy, nó có thể phát lại. Account identity nên đi theo kết quả để kiểm tra một cách xác định.

## 16. Navigation: noteId không đủ nếu đổi tài khoản

Trước khi nâng cấp, route có thể là:

```text
notes/n-100
```

Sau khi hỗ trợ nhiều tài khoản, một route chỉ có `noteId` **mơ hồ** nếu nhiều tài khoản cùng giữ ID đó.

Có hai cách hợp lý tùy kiến trúc:

1. **Đường dẫn theo account có kiểm soát**: truyền `accountId` và `noteId` vào Navigation arguments rồi **xác minh** account phù hợp phiên hiện tại trước khi truy cập.
2. **Route chỉ có noteId nhưng ràng buộc với account của NavGraph/Session**: người dùng chỉ thấy ghi chú của account hiện tại; khi đổi account phải xóa/thiết lập lại back stack hoặc scope route theo account.

### Một nguyên tắc an toàn

Đừng xem `accountId` trong deep link là quyền truy cập. URL hoặc navigation argument là **đầu vào không đáng tin**. Repository và server vẫn cần xác thực người dùng sở hữu dữ liệu.

Khi account đổi, nếu back stack đang chứa chi tiết ghi chú A, người dùng nhấn Back từ B không được lộ lại màn hình A. Thiết kế graph theo account hoặc chủ động loại bỏ những destination không còn hợp lệ.

## 17. Kiểm tra dữ liệu v1 sau khi migration

Sau khi `MIGRATION_1_2` chạy, hai row cũ:

```text
(id=n-100, title="Mua sữa")
(id=n-101, title="Họp nhóm")
```

trở thành:

```text
(accountId=__legacy_unassigned__, noteId=n-100, title="Mua sữa")
(accountId=__legacy_unassigned__, noteId=n-101, title="Họp nhóm")
```

Khi `acct_A` vừa đăng nhập:

- `dao.observeForAccount("acct_A")` **không** tự thấy hai row legacy.
- Giao diện tài khoản A không được tự “mượn” chúng.
- App có thể hiển thị quy trình import/khôi phục **riêng** nếu có căn cứ xác minh chủ sở hữu.
- Nếu không có căn cứ, row vẫn được giữ an toàn trong phạm vi cách ly.

Điều này có thể khiến danh sách ghi chú của A tạm trống **dù dữ liệu v1 còn nguyên**, nhưng đó là lựa chọn bảo vệ quyền sở hữu thay vì gán tùy tiện. UX nên giải thích bằng một thông báo phù hợp nếu sản phẩm cung cấp quá trình nhận dữ liệu.

## 18. Claim/import ghi chú cũ sau khi đã xác minh quyền sở hữu

Giả sử ứng dụng đã xác định một cách đáng tin rằng dữ liệu legacy thuộc tài khoản `acct_A`. Khi ấy có thể chuyển scope:

```sql
UPDATE notes
SET accountId = 'acct_A'
WHERE accountId = '__legacy_unassigned__';
```

**Không thực thi bản cập nhật trên chỉ vì người dùng vừa đăng nhập!** Đoạn SQL chỉ minh họa hành động sau khi đã có chứng cứ quyền sở hữu. Đồng thời cần kiểm tra **va chạm khóa** nếu `acct_A` đã có note ID giống row cũ.

### DAO phụ trách claim

```kotlin
import androidx.room.Dao
import androidx.room.Query

@Dao
interface LegacyClaimDao {

    @Query(
        """
        SELECT COUNT(*) FROM notes AS legacy
        INNER JOIN notes AS owned
          ON owned.accountId = :targetAccountId
         AND owned.noteId = legacy.noteId
        WHERE legacy.accountId = :legacyScope
        """
    )
    suspend fun countConflicts(
        legacyScope: String,
        targetAccountId: String
    ): Int

    @Query(
        """
        UPDATE notes
        SET accountId = :targetAccountId
        WHERE accountId = :legacyScope
        """
    )
    suspend fun claimAll(
        legacyScope: String,
        targetAccountId: String
    ): Int

    @Query(
        "SELECT COUNT(*) FROM notes WHERE accountId = :legacyScope"
    )
    suspend fun countLegacy(legacyScope: String): Int
}
```

Trong `NotesDatabase`, thêm:

```kotlin
abstract fun legacyClaimDao(): LegacyClaimDao
```

### Gói việc kiểm tra và chuyển scope trong transaction

```kotlin
import androidx.room.withTransaction

sealed interface ClaimResult {
    data class Claimed(val count: Int) : ClaimResult
    data object Conflict : ClaimResult
}

suspend fun claimVerifiedLegacyNotes(
    db: NotesDatabase,
    verifiedAccountId: String,
    ownershipVerified: Boolean
): ClaimResult {
    require(ownershipVerified) {
        "Chưa xác minh chủ sở hữu ghi chú cũ"
    }
    require(verifiedAccountId.isNotBlank())
    require(verifiedAccountId != LEGACY_UNASSIGNED)

    return db.withTransaction {
        val dao = db.legacyClaimDao()

        val conflicts = dao.countConflicts(
            legacyScope = LEGACY_UNASSIGNED,
            targetAccountId = verifiedAccountId
        )

        if (conflicts > 0) {
            return@withTransaction ClaimResult.Conflict
        }

        val moved = dao.claimAll(
            legacyScope = LEGACY_UNASSIGNED,
            targetAccountId = verifiedAccountId
        )

        ClaimResult.Claimed(moved)
    }
}
```

**Cảnh báo thiết kế:** `ownershipVerified: Boolean` trong ví dụ chỉ là cổng giả lập để nêu điều kiện tiên quyết; **không phải cơ chế bảo mật đáng tin cậy**. Code production phải chỉ cho phép gọi quy trình claim từ một use case đã kiểm chứng nguồn dữ liệu và quyền sở hữu theo chính sách sản phẩm, không để UI/deep link tự đặt `true`.

### Tại sao kiểm tra collision cùng transaction?

Nếu một ghi chú legacy có `noteId="n-100"` và account A đã có row `n-100`, đổi scope sẽ tạo trùng primary key `(acct_A,n-100)`. Transaction giúp kiểm tra và cập nhật nhất quán trên database cục bộ; nếu có xung đột, ví dụ trả `Conflict` và **không chuyển một phần row**.

Nếu muốn hỗ trợ import dù collision, cần quy tắc:

- Sinh noteId mới cho bản legacy bị trùng.
- Cập nhật **tất cả bảng liên quan** (outbox, attachment, labels, link...) trong cùng transaction.
- Giữ mapping oldId → newId để phục vụ đồng bộ/reconcile.
- Không dùng `INSERT OR REPLACE` để “giải quyết” bằng cách ghi đè nội dung tài khoản đích.

Bài chọn **dừng import khi collision** để bảo vệ dữ liệu. Các chính sách merge phức tạp cần thiết kế riêng.

## 19. Bảng phụ và foreign key cũng phải chuyển theo account

Trong ứng dụng thật, ngoài `notes` thường có:

- `attachments`: file đính kèm thuộc ghi chú.
- `note_tags`: nhãn gắn với ghi chú.
- `outbox_commands`: lệnh chờ đồng bộ từ trạng thái ngoại tuyến.
- `note_revisions`: lịch sử phiên bản.
- `reminders`: nhắc việc liên quan ghi chú.

Nếu những bảng này vẫn tham chiếu `noteId` đơn mà bỏ qua `accountId`, bạn vẫn có thể liên kết nhầm dữ liệu A/B sau khi v2 cho phép ID trùng.

### Foreign key composite

Một ví dụ thiết kế bảng attachment sau nâng cấp:

```kotlin
import androidx.room.Entity
import androidx.room.ForeignKey
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "attachments",
    foreignKeys = [
        ForeignKey(
            entity = NoteEntity::class,
            parentColumns = ["accountId", "noteId"],
            childColumns = ["accountId", "noteId"],
            onDelete = ForeignKey.NO_ACTION
        )
    ],
    indices = [
        Index(value = ["accountId", "noteId"])
    ]
)
data class AttachmentEntity(
    @PrimaryKey val attachmentId: String,
    val accountId: String,
    val noteId: String,
    val uri: String
)
```

Một row attachment chỉ có thể tham chiếu tới đúng note với **cả account ID và note ID**. Index `(accountId,noteId)` trên bảng con hỗ trợ các truy vấn/kiểm tra liên quan đến foreign key.

### Vì sao không luôn đặt CASCADE?

Với ứng dụng offline-first, xóa một note có thể cần **tombstone và DELETE command** để server biết việc xóa. Nếu đặt `onDelete = CASCADE` và hard-delete note ngay, bạn có thể mất luôn attachment/outbox cần xử lý. Chọn `NO_ACTION`/`RESTRICT`/`CASCADE` theo nghiệp vụ xóa và đồng bộ, không sao chép mặc định từ một ví dụ khác.

### Di trú bảng phụ trong thực tế

Nếu v1 có foreign key trỏ `notes(id)`:

1. Kiểm kê **tất cả bảng con** và trigger/index liên quan.
2. Xác định cách mỗi row con biết hoặc được gán account scope phù hợp.
3. Thiết kế bảng con mới có `accountId` và reference đầy đủ `(accountId,noteId)`.
4. Lập kế hoạch sao chép **cha và con** đồng bộ trong migration, không làm mất mapping.
5. Kiểm tra foreign-key constraints và số row trước/sau.
6. Test từ schema v1 thật với `PRAGMA foreign_key_check` và những dữ liệu biên.
7. Không đơn giản chạy `DROP TABLE notes` nếu SQLite đang giữ các foreign key/triggers có thể làm mất dữ liệu hoặc khiến migration thất bại.

**Không áp dụng một script migration tổng quát cho mọi quan hệ khóa ngoại.** Trình tự rebuild bảng, xử lý foreign-key enforcement và schema verification phụ thuộc schema v1 thực, driver và hành vi migration Room. Bài minh họa cốt lõi **một bảng notes không có bảng con**, còn các dự án có schema liên kết phải có migration và test riêng được thiết kế theo quan hệ thật.

## 20. Outbox và WorkManager phải có account scope

Với offline-first, một lệnh chờ thường cần các thông tin:

```kotlin
data class PendingCommand(
    val commandId: String,
    val accountId: String,
    val noteId: String,
    val operation: String,
    val payload: String
)
```

Đây là model minh họa. Bảng Room thực tế còn cần trạng thái `PENDING/IN_FLIGHT/ACKED`, claim token, retry/backoff, revision và những metadata khác theo nghiệp vụ.

### Vì sao thêm accountId vào command?

Nếu chỉ có:

```text
commandId = cmd-7
noteId = n-100
```

thì Worker không thể dựa vào `noteId` đơn để biết phải dùng tài khoản A hay B. Tình huống nguy hiểm:

1. Tài khoản A lưu ghi chú ngoại tuyến, tạo command A.
2. Người dùng logout A, login B.
3. Worker chạy với token/session hiện tại của B.
4. Worker gửi payload của A lên endpoint trong phiên B.

Đây là lỗi **sai ngữ cảnh xác thực**, không chỉ sai khóa Room.

### Luồng đúng

```mermaid
flowchart TD
    A["Người dùng tài khoản A lưu ghi chú"] --> B["Transaction Room: Note(A,id) + Outbox(A,id)"]
    B --> C["WorkManager được đánh thức"]
    C --> D["Đọc command PENDING kèm accountId=A"]
    D --> E{"Có credential hợp lệ cho A?"}
    E -- "Không" --> F["Giữ outbox; chờ A đăng nhập / auth hợp lệ"]
    E -- "Có" --> G["Gửi request theo account A"]
    G --> H{"Server xác nhận A có quyền?"}
    H -- "Có" --> I["ACK command + cập nhật Note(A,id) trong Room"]
    H -- "Không" --> J["Giữ/báo lỗi quyền; không gửi bằng B"]
```

**Không dùng token B cho command A.** Nếu app chỉ hỗ trợ một phiên đăng nhập tại thời điểm hiện tại, việc đồng bộ command của tài khoản đã logout có thể phải **tạm dừng** cho đến khi phiên hợp lệ trở lại, hoặc áp dụng chính sách xóa dữ liệu được người dùng đồng ý. Server bắt buộc kiểm tra ủy quyền độc lập.

### ACK phải kiểm tra accountId và revision

Khi server ACK command:

```sql
UPDATE notes
SET syncStatus = 'SYNCED'
WHERE accountId = :accountId
  AND noteId = :noteId
  AND localRevision = :ackRevision;
```

Đoạn này giả định schema mở rộng có `syncStatus` và `localRevision`. Nó minh họa nguyên tắc: **ACK không được đánh dấu nhầm row của account khác hoặc revision mới chưa sync**.

**Lưu ý:** schema v2 tối giản ở mục 6 **chưa chứa** hai cột `syncStatus`/`localRevision`; cần thiết kế chúng như các cột thật và cung cấp migration tương ứng trước khi chạy đoạn SQL này trong sản phẩm. Không coi snippet mở rộng là đã có trong Entity v2.

### Outbox cũng cần migrate

Nếu v1 đã có outbox lưu `noteId` đơn, phải quyết định đúng account scope cho từng command và giữ quan hệ với note cũ trong **cùng quá trình nâng cấp nhất quán**. Đặt marker cách ly cho note nhưng để outbox gắn tài khoản hiện tại là không hợp lệ.

Một cách kiểm soát: cả note và command legacy cùng ở scope cách ly; khi claim được quyền sở hữu, chuyển cả hai trong một transaction, giữ `commandId` ổn định để retry không nhân đôi thao tác. Nếu command đã gửi dở hoặc server đã ACK một phần, cần reconcile theo hợp đồng idempotency của API.

## 21. Bất biến xuyên tài khoản cần kiểm thử

### Ngăn rò rỉ bằng accountId ở mọi phép truy cập

| Tầng | Bất biến cần giữ |
| --- | --- |
| Room primary key | Cặp `accountId,noteId` duy nhất |
| DAO query | Có `WHERE accountId = :accountId` |
| Repository | Account lấy từ phiên/use case đáng tin, không nhận bừa |
| ViewModel | Không trộn state A vào màn hình B |
| Compose Navigation | Không giữ destination A sau khi đổi sang B |
| Outbox | Mỗi command gắn account ID và note ID |
| WorkManager | Không dùng credential của B gửi lệnh của A |
| API server | Xác thực quyền trên tài nguyên, không tin client ID |
| Migration | Không auto claim legacy cho tài khoản chưa xác minh |
| Backup/restore | Không làm mất scope và không vô tình import sang account khác |

**Khóa ghép là lớp phòng thủ về tính toàn vẹn.** Cô lập thật sự cần được duy trì trên toàn bộ đường đi từ UI đến server.

## 22. Kiểm thử migration bằng MigrationTestHelper

Kiểm thử phải xuất phát từ **database phiên bản 1**, không tạo thẳng một database v2 rỗng rồi insert dữ liệu. Nếu chỉ test v2, bạn chưa chứng minh được dữ liệu cũ được chuyển đúng.

### Chuẩn bị

- Bật `exportSchema = true`.
- Lưu schema JSON của **v1 đã phát hành** trong thư mục kiểm thử theo cấu hình Room/Gradle.
- Cấp thư viện `androidx.room:room-testing` cho `androidTest`.
- Sử dụng `MigrationTestHelper` phù hợp version Room và loại SQLite driver của dự án.
- Test trên thiết bị/emulator với AndroidJUnit4.
- Tạo dữ liệu v1 có đủ trường, có dấu tiếng Việt, tiêu đề dài, nội dung rỗng nếu hợp đồng cho phép và timestamp khác nhau.

### Ví dụ test theo API Room dùng SupportSQLiteDatabase

```kotlin
import androidx.room.testing.MigrationTestHelper
import androidx.sqlite.db.framework.FrameworkSQLiteOpenHelperFactory
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NotesMigrationTest {

    private val testDb = "notes-migration-test"

    @get:Rule
    val helper = MigrationTestHelper(
        InstrumentationRegistry.getInstrumentation(),
        NotesDatabase::class.java,
        listOf(),
        FrameworkSQLiteOpenHelperFactory()
    )

    @Test
    fun migrate1To2PreservesNotesWithoutClaimingAccount() {
        helper.createDatabase(testDb, 1).apply {
            execSQL(
                """
                INSERT INTO notes (
                    id, title, body, updatedAtEpochMillis
                ) VALUES (?, ?, ?, ?)
                """.trimIndent(),
                arrayOf(
                    "n-100",
                    "Mua sữa",
                    "Hai hộp",
                    1000L
                )
            )
            close()
        }

        helper.runMigrationsAndValidate(
            testDb,
            2,
            true,
            MIGRATION_1_2
        ).use { db ->
            db.query(
                """
                SELECT accountId, noteId, title, body
                FROM notes
                WHERE noteId = 'n-100'
                """.trimIndent()
            ).use { cursor ->
                assertEquals(true, cursor.moveToFirst())
                assertEquals(
                    LEGACY_UNASSIGNED,
                    cursor.getString(0)
                )
                assertEquals("n-100", cursor.getString(1))
                assertEquals("Mua sữa", cursor.getString(2))
                assertEquals("Hai hộp", cursor.getString(3))
            }
        }
    }
}
```

Ví dụ sử dụng constructor `MigrationTestHelper` dành cho **đường SupportSQLiteOpenHelper**; API kiểm thử có thể thay đổi khi dự án dùng `SQLiteDriver`. Điều quan trọng là tạo database ở **version 1 dựa trên exported schema thật**, rồi chạy `MIGRATION_1_2` và yêu cầu helper **validate schema v2**.

Trong test không có bước claim, nên `accountId` phải là `LEGACY_UNASSIGNED` chứ không phải tên của một tài khoản đang đăng nhập.

### Test không chỉ cần đọc một dòng

Một test vững nên xác minh thêm:

- Số lượng row trước/sau giống nhau.
- Nội dung `title` và `body` không đổi byte/ngữ nghĩa theo hợp đồng.
- `updatedAtEpochMillis` được giữ nguyên.
- `noteId` mới khớp `id` cũ.
- Khóa chính mới có đúng thứ tự `accountId, noteId`.
- Index đúng tên/cột, schema được Room validate.
- Dữ liệu cũ không tự xuất hiện dưới một account chưa claim.

## 23. Test hai tài khoản có cùng noteId

Sau migration, phải chứng minh khóa ghép thực sự cho phép:

```text
acct_A / n-100
acct_B / n-100
```

Một kịch bản test:

1. Tạo database schema v2 bằng Room.
2. Insert `NoteEntity(accountId="acct_A", noteId="n-100", title="Của A", ...)`.
3. Insert `NoteEntity(accountId="acct_B", noteId="n-100", title="Của B", ...)`.
4. Truy vấn `find("acct_A","n-100")` trả “Của A”.
5. Truy vấn `find("acct_B","n-100")` trả “Của B”.
6. Xóa `("acct_A","n-100")`, kiểm tra row B vẫn còn.
7. Insert lại chính cặp `("acct_B","n-100")` theo conflict strategy và kiểm tra hành vi như thiết kế.

Test này phân biệt **khóa đúng** với cách làm chỉ thêm accountId nhưng primary key vẫn là noteId toàn bảng.

### Bài test nhỏ về tính cô lập

```kotlin
@Test
fun sameNoteIdCanExistInDifferentAccounts() = runTest {
    val dao = db.noteDao()

    dao.upsert(
        NoteEntity(
            accountId = "acct_A",
            noteId = "n-100",
            title = "Ghi chú A",
            body = "Nội dung A",
            updatedAtEpochMillis = 1L
        )
    )

    dao.upsert(
        NoteEntity(
            accountId = "acct_B",
            noteId = "n-100",
            title = "Ghi chú B",
            body = "Nội dung B",
            updatedAtEpochMillis = 2L
        )
    )

    assertEquals(
        "Ghi chú A",
        dao.find("acct_A", "n-100")?.title
    )
    assertEquals(
        "Ghi chú B",
        dao.find("acct_B", "n-100")?.title
    )

    assertEquals(1, dao.delete("acct_A", "n-100"))
    assertEquals(
        "Ghi chú B",
        dao.find("acct_B", "n-100")?.title
    )
}
```

Đoạn này đặt trong một **test class** có `db` là Room database test, `@Test`, `runTest` và `assertEquals` được import. Không chạy độc lập khi chưa tạo fixture. Kiểm thử Room thật hoặc in-memory tốt hơn chỉ mock DAO nếu mục tiêu là chứng minh ràng buộc khóa ghép của SQLite.

## 24. Test claim legacy khi có và không có collision

### Ca không có collision

Dữ liệu trước claim:

```text
(__legacy_unassigned__, n-100) = Mua sữa
(acct_A, n-200)               = Lịch học
```

Sau khi đã xác minh đúng chủ sở hữu và claim sang A:

```text
(acct_A, n-100) = Mua sữa
(acct_A, n-200) = Lịch học
```

Kỳ vọng:

- `ClaimResult.Claimed(1)`.
- Không còn row legacy `n-100`.
- Row `acct_A/n-200` không bị thay.
- Không có row nào lộ sang B.

### Ca có collision

Trước claim:

```text
(__legacy_unassigned__, n-100) = Bản cũ
(acct_A, n-100)               = Bản đã có của A
```

Sau `claimVerifiedLegacyNotes(...)`:

- Trả `ClaimResult.Conflict`.
- Cả hai row vẫn giữ nguyên.
- Không ghi đè “Bản đã có của A”.
- Không có một phần bản ghi legacy bị chuyển nếu còn nhiều row.

Nếu sản phẩm yêu cầu nhập cả hai, cần một quy trình **remap ID** và cập nhật bảng con trong transaction, không dùng `REPLACE`.

## 25. Test đường nâng cấp nhiều phiên bản

Một ứng dụng phát hành có thể đi qua nhiều bản:

```text
v1: notes(id PK)
v2: notes(accountId, noteId PK)
v3: notes + serverRevision + outbox
v4: notes + attachments composite FK
```

Người dùng có thể bỏ qua nhiều bản cập nhật và cài trực tiếp ứng dụng v4 trên thiết bị còn database v1.

Khi đó:

- Room cần **migration path hợp lệ** từ 1 đến 4.
- Có thể dùng chuỗi `1→2, 2→3, 3→4` hoặc một migration phù hợp khác được xác minh.
- Test cả `1→4`, `2→4`, `3→4` theo phiên bản từng phát hành.
- Bảo đảm mỗi bước vẫn giữ đúng account scope, khóa ngoại và dữ liệu outbox.
- Không mặc định chỉ test “v3→v4” là đủ cho người dùng cập nhật muộn.

Ví dụ đăng ký chuỗi:

```kotlin
Room.databaseBuilder(
    context,
    NotesDatabase::class.java,
    "notes.db"
)
    .addMigrations(
        MIGRATION_1_2,
        MIGRATION_2_3,
        MIGRATION_3_4
    )
    .build()
```

`MIGRATION_2_3` và `MIGRATION_3_4` ở đây là các migration **minh họa** phải được định nghĩa theo schema thật; không phải biến do AndroidX cung cấp.

## 26. Nâng cấp lỗi: bảo toàn dữ liệu quan trọng hơn mở app bằng mọi giá

Một migration có thể lỗi do:

- Tên cột thực tế v1 khác giả định.
- Một số bản build cũ tạo schema khác dù version giống nhau.
- Thay khóa chính nhưng quên bảng con/foreign key.
- Không tạo index đúng như Room Entity v2.
- Sao chép dữ liệu mà vi phạm `NOT NULL` hoặc `UNIQUE`.
- Dữ liệu bị hỏng hoặc lưu trữ thiết bị có sự cố.
- Chạy một migration không tương thích với SQLite driver cấu hình mới.
- Dự án xuất thiếu schema cũ khiến test không tái hiện đúng.

### Nguyên tắc xử lý

1. **Không** bật destructive migration để lặng lẽ xóa ghi chú.
2. Ghi telemetry an toàn: version cũ/mới, loại lỗi, số row kỳ vọng nếu lấy được an toàn.
3. Không log title/body cá nhân của người dùng.
4. Khi migration không thể hoàn tất, tránh cho UI ghi dữ liệu vào schema bất định.
5. Sửa code/schema migration, thêm test cho đúng ca lỗi.
6. Khi cần công cụ phục hồi, thiết kế quy trình dữ liệu và quyền truy cập minh bạch, không tự ý gán ghi chú cho tài khoản khác.
7. Thử staged rollout theo khả năng phát hành của nhóm để phát hiện sai khác schema hiếm gặp.

**Quan trọng:** các bản backup/restore trên thiết bị cũng có thể tái đưa database cũ vào app mới. Cần kiểm thử dữ liệu được khôi phục với thông tin account/session phù hợp.

## 27. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân khả dĩ | Hướng sửa |
| --- | --- | --- |
| Tài khoản B không tạo được note có ID như A | Khóa chính vẫn là noteId đơn | Đổi sang `PRIMARY KEY(accountId,noteId)` |
| Sau cập nhật, app “mất” ghi chú | Đổi tên DB hoặc migration không copy row | Giữ file DB, test dữ liệu v1→v2 |
| Ghi chú của A xuất hiện khi đăng nhập B | DAO query theo noteId đơn / UI giữ state A | Lọc theo account ở DAO và guard account trong UI |
| Tất cả note cũ bị gán cho account đang login | Lấy current session làm chủ sở hữu vô điều kiện | Cách ly và xác minh trước khi claim |
| Room báo schema validation lỗi | Thiếu index, sai nullability hoặc PK order | Đối chiếu Entity và SQL, dùng MigrationTestHelper |
| Bảng attachments bị orphan | Chỉ migrate notes, không sửa composite FK | Di trú quan hệ cha-con và kiểm tra FK |
| Outbox gửi ghi chú A bằng token B | Command không có accountId hoặc Worker dùng session hiện tại | Gắn account với command, validate credential |
| Server ACK A làm note B được SYNCED | Update chỉ lọc noteId | Thêm accountId và revision vào điều kiện |
| Dữ liệu legacy bị ghi đè khi import | Collision không được kiểm tra, dùng REPLACE | Dừng import hoặc remap ID có transaction |
| Lưu đang chạy khi account đổi gây sai scope | AccountId được lấy nhiều lần giữa request | Chụp và kiểm tra identity nhất quán |
| Quay lại bằng Back hiển thị note của account trước | Back stack không được reset/scope | Tái cấu trúc graph theo account |
| App nâng cấp từ v1 lên v4 bị lỗi | Thiếu migration path hoặc test trực tiếp | Đăng ký và test đường 1→4 |
| Lỗi migration bị che bằng fallback destructive | Database bị tạo lại và mất dữ liệu | Migration thủ công an toàn và QA |
| Cột email được dùng làm khóa account | Email đổi hoặc chứa PII | ID tài khoản ổn định theo hệ thống xác thực |
| Một lệnh outbox mất chủ sau claim | Chuyển scope notes mà không chuyển outbox | Claim các bảng liên quan trong một transaction |
| SQL injection do nối account ID vào câu SQL | Ghép string không dùng bind args | Tham số `:accountId` / bind arguments |

## 28. Bài thực hành

### Bài 1 — Nhìn khóa chính, xác định lỗi

Bảng v1:

```sql
CREATE TABLE notes (
    id TEXT NOT NULL PRIMARY KEY,
    title TEXT NOT NULL
);
```

Một người học chỉ thêm cột `accountId TEXT NOT NULL DEFAULT 'acct_A'` rồi nghĩ rằng A và B có thể cùng note ID.

Giải thích vì sao kết luận sai. Viết cấu trúc khóa chính mới cần có.

### Bài 2 — Viết migration với phạm vi cách ly

Từ schema v1 của mục 5, viết các bước SQL để chuyển sang v2:

1. Tạo `notes_new`.
2. Copy các row cũ vào `LEGACY_UNASSIGNED`.
3. Đổi `id` thành `noteId` khi copy.
4. Thay bảng cũ.
5. Tạo index đúng entity.

Nêu vì sao không nên gán `accountId` bằng tài khoản đang đăng nhập khi chưa có thông tin chủ sở hữu.

### Bài 3 — Phát hiện truy vấn không an toàn

```kotlin
@Query("DELETE FROM notes WHERE noteId = :id")
suspend fun deleteNote(id: String): Int
```

Hãy sửa truy vấn để chỉ xóa một ghi chú trong **đúng account**. Đưa ra test hai tài khoản có cùng noteId để chứng minh sửa đúng.

### Bài 4 — Hai account, cùng một note ID

Room v2 có:

```text
(acct_A, n-100, "Ghi chú A")
(acct_B, n-100, "Ghi chú B")
```

Người dùng ở account A sửa `n-100`. Trình bày đường đi `ViewModel → Repository → DAO`, nơi account ID được lấy và điều kiện nào ngăn chỉnh sửa nhầm row của B.

### Bài 5 — Claim legacy có collision

Row cũ:

```text
(__legacy_unassigned__, n-100, "Bản cũ")
```

Tài khoản A đã có:

```text
(acct_A, n-100, "Bản của A")
```

Sau khi xác minh chủ sở hữu dữ liệu cũ thực sự là A, vì sao không được `UPDATE accountId='acct_A'` một cách mù quáng? Đề xuất hai chính sách hợp lệ: dừng import hoặc remap ID.

### Bài 6 — Foreign key composite

Bảng `attachments` v1 có `noteId` tham chiếu `notes(id)`. Sau khi nâng cấp khóa notes thành `(accountId,noteId)`, foreign key cần những cột nào? Vì sao phải cân nhắc tombstone và thao tác xóa ghi chú offline trong chính sách attachment?

### Bài 7 — WorkManager sau logout/login

Tài khoản A có lệnh UPSERT ghi chú đang PENDING. Người dùng logout A và login B; Worker được đánh thức.

Worker có được dùng token B gửi lệnh của A không? Các trường nào cần nằm trong outbox, và khi không có credential A thì Worker nên làm gì?

### Bài 8 — Kiểm thử nâng cấp dữ liệu

Thiết kế một test dùng `MigrationTestHelper`:

- Tạo DB v1.
- Insert hai note, một note có tiếng Việt có dấu.
- Chạy `MIGRATION_1_2`.
- Kiểm tra số row, nội dung, timestamp và scope cách ly.
- Chứng minh schema có khóa ghép.
- Thử insert hai account khác nhau với cùng note ID.

Vì sao test tạo thẳng DB v2 rỗng **không thay thế được** test migration?

### Bài 9 — Chuyển account khi UI đang hiển thị

Một `StateFlow` cache danh sách A. Người dùng chuyển sang B và màn hình B xuất hiện, nhưng frame đầu tiên vẫn render danh sách A từ replay cũ.

Đề xuất mô hình UI state có `accountId` và quy tắc render, đồng thời giải thích vai trò của `flatMapLatest`.

### Bài 10 — Kiểm thử đường nâng cấp 1→4

Giả sử đã phát hành bốn version schema, trong đó v2 thêm khóa ghép, v3 thêm outbox, v4 thêm attachments. Người dùng cài app v4 nhưng giữ database v1.

Những migration phải đăng ký? Những kiểm thử nào chứng minh note/outbox/attachment cùng giữ account scope và không mất dữ liệu?

### Tự đối chiếu

**Bài 1:** Thêm cột không đổi `PRIMARY KEY(id)`, vì vậy ID vẫn phải duy nhất toàn bảng. Cần `PRIMARY KEY(accountId,noteId)`; với Room dùng `@Entity(primaryKeys = ["accountId","noteId"])`.

**Bài 2:** `CREATE TABLE notes_new` với cột accountId, noteId và composite PK; `INSERT ... SELECT LEGACY_UNASSIGNED, id, ... FROM notes`; `DROP TABLE notes`; `ALTER TABLE notes_new RENAME TO notes`; tạo index. Dùng marker cách ly khi chưa có bằng chứng chủ sở hữu.

**Bài 3:** `DELETE FROM notes WHERE accountId=:accountId AND noteId=:noteId`. Test A/B cùng noteId; xóa A không được xóa B. Tầng repository phải lấy account hợp lệ thay vì tin giá trị tự do từ UI.

**Bài 4:** ViewModel gửi intent sửa; repository dùng account ID nhất quán từ phiên xác thực; DAO update với cả accountId và noteId. Server vẫn phải kiểm tra quyền khi đồng bộ.

**Bài 5:** Khi claim, hai row sẽ trùng `(acct_A,n-100)`. Dừng import và báo collision, hoặc sinh noteId mới cho bản cũ và sửa toàn bộ references trong transaction. Không REPLACE để ghi đè bản của A.

**Bài 6:** Cần `accountId` và `noteId` trên attachment, composite foreign key tới note. Nếu xóa offline, phải giữ tombstone/outbox theo nghiệp vụ; không cascade xóa dữ liệu cần sync nếu chưa thiết kế đầy đủ.

**Bài 7:** Không được dùng token B cho command A. Outbox phải giữ accountId, noteId, commandId/revision và trạng thái cần gửi; nếu không còn credential A, giữ lệnh chờ và yêu cầu xác thực lại hoặc xử lý theo chính sách dữ liệu người dùng.

**Bài 8:** MigrationTestHelper khởi tạo DB từ schema v1 đã xuất, rồi chạy migration và validate schema v2. Kiểm tra row, nội dung, PK/index và scope. Test v2 từ đầu không chứng minh dữ liệu cũ được copy.

**Bài 9:** Dùng state `Ready(accountId,notes)` và chỉ render khi ID khớp session hiện hành; khi không khớp, render loading/empty. `flatMapLatest` hủy collector cũ nhưng dữ liệu replay/state cũ vẫn cần guard danh tính.

**Bài 10:** Đăng ký các migration `1→2, 2→3, 3→4` hoặc một đường hợp lệ khác. Test nâng cấp từ từng version đã phát hành lên v4 và xác minh quan hệ composite key, outbox/account scope, foreign key và toàn vẹn dữ liệu.

## 29. Ghi nhớ

**Chuyển khóa ghi chú đơn sang khóa theo tài khoản là một thay đổi vừa về schema, vừa về quyền sở hữu dữ liệu.** Trong Room, chuyển `notes(id PK)` thành `notes(accountId,noteId PK)` thường cần **tạo bảng mới, copy dữ liệu, thay bảng và khôi phục index/ràng buộc**, chứ không chỉ `ALTER TABLE ADD COLUMN`. Ghi chú cũ không rõ chủ sở hữu cần được **cách ly hoặc ánh xạ bằng bằng chứng**, không tự gán cho tài khoản đang đăng nhập.

Sau migration, mọi **DAO, Repository, ViewModel/StateFlow, Compose Navigation, bảng phụ và WorkManager** phải mang đúng account scope. Server vẫn phải kiểm tra quyền; khóa ghép không thay thế xác thực. Dùng **exported schema, MigrationTestHelper, test hai account cùng noteId, test collision và test đường nâng cấp nhiều version** để chứng minh thay đổi không làm mất dữ liệu hoặc lộ ghi chú giữa các tài khoản.
