# Chọn migration tự động hoặc thủ công theo thay đổi dữ liệu

Một ứng dụng Android lưu ghi chú bằng **Room** thường được nâng cấp qua nhiều phiên bản. Ban đầu mỗi ghi chú có `id`, `title`, `body` và thời gian cập nhật; phiên bản kế tiếp cần đổi tên `body` thành `content` và thêm cờ lưu trữ `isArchived`. Sau đó, sản phẩm yêu cầu **nội dung không được null** và phải có **chỉ mục** để truy vấn ghi chú mới nhất nhanh hơn.

Những thay đổi này trông đơn giản trên Kotlin `data class`, nhưng đối với thiết bị đã cài ứng dụng từ trước, **database chứa dữ liệu thật của người dùng**. Nếu ứng dụng chỉ tăng `@Database(version = ...)` mà không cung cấp đường chuyển đổi phù hợp, Room có thể từ chối mở cơ sở dữ liệu. Nếu dùng đường xóa/tạo lại để “chữa nhanh”, người dùng có thể mất toàn bộ ghi chú và hàng đợi đồng bộ đang chờ mạng.

Vậy khi nào nên dùng **Room auto migration**, khi nào phải viết **manual migration**, và chứng minh bằng cách nào rằng dữ liệu vẫn còn nguyên sau khi nâng cấp?

Bài thuộc chương **Nâng cấp dữ liệu** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**: xây ứng dụng Android bằng **Kotlin và Jetpack Compose**, quản lý trạng thái màn bằng **ViewModel/Flow**, lưu trữ cục bộ bằng **Room**, đồng bộ khi mất mạng và xử lý tác vụ nền bằng **WorkManager**, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua **Google Play**. Chủ đề xuyên suốt là **chọn phương án migration dựa trên sự thay đổi schema và ý nghĩa của dữ liệu, không dựa trên cảm giác “sửa ít hay nhiều dòng code”**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **schema version**, **schema migration**, **data transformation** và thao tác cập nhật entity Kotlin.
2. Xác định loại thay đổi Room có thể **tự tạo migration** và trường hợp cần `AutoMigrationSpec` để giải quyết đổi tên/xóa cột hoặc bảng.
3. Nhận ra khi nào **manual migration** là lựa chọn đúng: tái cấu trúc bảng, backfill, đổi ngữ nghĩa hoặc làm sạch dữ liệu cũ.
4. Tổ chức **lịch sử schema JSON được export** để Room đối chiếu phiên bản, không chỉ giữ entity hiện tại.
5. Viết đường đi **1 → 2 tự động**, **2 → 3 thủ công**, bảo toàn ID, ghi chú cũ và trạng thái đồng bộ.
6. Kiểm tra migration từ nhiều phiên bản bắt đầu bằng `MigrationTestHelper`, SQL assertion, dữ liệu biên và kiểm thử nâng cấp trên thiết bị.
7. Giải thích vì sao `fallbackToDestructiveMigration` có thể phá dữ liệu người dùng và khi nào một kho dữ liệu **có thể tạo lại** mới phù hợp để cân nhắc phương án đó.
8. Thiết kế việc nâng cấp Room khi ứng dụng có **ViewModel, Flow, Compose và WorkManager** mà không để UI hoặc Worker tự thực hiện SQL chuyển schema.

## 2. Migration là chuyển từ schema cũ sang schema mới

**Schema** là định nghĩa cấu trúc lưu trữ: bảng, cột, kiểu, khả năng null, khóa chính, chỉ mục, khóa ngoại, ràng buộc và giá trị mặc định. `@Database(version = N)` mô tả **phiên bản schema** mà ứng dụng hiện tại mong đợi.

Ví dụ một ứng dụng đang cài trên điện thoại sử dụng schema v1:

~~~sql
CREATE TABLE notes (
    id TEXT NOT NULL PRIMARY KEY,
    title TEXT NOT NULL,
    body TEXT,
    updatedAtMillis INTEGER NOT NULL
);
~~~

Khi bản phát hành mới đổi `body` thành `content`, database cũ trên thiết bị **không tự đổi chỉ vì Kotlin entity mới có thuộc tính `content`**. Phải có logic chuyển đổi dữ liệu đã lưu.

Một migration đúng cần đạt cả hai yêu cầu:

- **Khớp schema đích:** bảng, cột, kiểu, index, nullability, default value và các ràng buộc đúng như Room kỳ vọng ở version mới.
- **Giữ đúng ý nghĩa dữ liệu:** ID không bị đổi; nội dung ghi chú còn nguyên; các trường thêm mới có giá trị hợp lý; không mất outbox pending nếu đồng bộ ngoại tuyến.

Sơ đồ ví dụ:

~~~mermaid
flowchart LR
    A["Room schema v1: body nullable"] -->|"AutoMigration 1→2 + RenameColumn"| B["v2: content nullable + isArchived default 0"]
    B -->|"Manual Migration 2→3 + backfill"| C["v3: content NOT NULL + index updatedAtMillis"]
    C --> D["Room validate schema & mở DAO"]
    D --> E["Repository Flow → ViewModel → Compose"]
~~~

**Migration chạy trong quá trình mở database**, trước khi các DAO của phiên bản mới làm việc bình thường. Nó không phải một sự kiện do Composable phát trong `LaunchedEffect` và không phải một thao tác màn hình có thể bỏ qua khi người dùng nhấn Back.

### Bốn loại thay đổi cần tách biệt

| Loại | Ví dụ | Có phải migration schema? |
| --- | --- | --- |
| Đổi giao diện | Đổi màu nền, thêm Compose card | Không |
| Đổi cách hiển thị dữ liệu | ViewModel định dạng ngày theo locale | Không, nếu dữ liệu lưu không đổi |
| Đổi cấu trúc database | Thêm cột, đổi tên cột, thêm index | Có |
| Đổi ý nghĩa dữ liệu đã lưu | Đổi phút thành mili giây, chuẩn hóa null, tách JSON thành bảng | Thường phải có **data migration/backfill**; có thể đi kèm đổi schema |

**Lưu ý:** Một phiên bản ứng dụng (`versionCode`/`versionName`) không đồng nghĩa phiên bản Room. Có thể phát hành nhiều bản UI mà **Room schema version không đổi** nếu không thay cấu trúc dữ liệu.

## 3. Bảng quyết định: tự động hay thủ công?

Room có khả năng tạo **auto migration** từ lịch sử schema đối với các thay đổi nó hiểu và xác định được. Nhưng “Room có thể sinh SQL” không đồng nghĩa “Room hiểu quy tắc nghiệp vụ của dữ liệu cũ”.

| Thay đổi | Hướng ưu tiên ban đầu | Điều phải xác minh |
| --- | --- | --- |
| Thêm bảng đơn giản | **Auto** nếu Room sinh được | Schema JSON có lịch sử; tên và constraints đúng |
| Thêm cột nullable | **Auto** nếu Room sinh được | Dữ liệu cũ nhận null có hợp lệ không? |
| Thêm cột NOT NULL có `@ColumnInfo(defaultValue = ...)` tương thích | **Auto** có thể phù hợp | Default SQL có ý nghĩa cho bản ghi cũ? |
| Đổi tên cột `body` → `content` mà giữ ý nghĩa | **Auto + `@RenameColumn` / `AutoMigrationSpec`** | Không bị hiểu nhầm là xóa cột cũ + thêm cột khác |
| Đổi tên bảng | **Auto + `@RenameTable`** nếu được hỗ trợ | Giữ khóa/index và các truy vấn tham chiếu |
| Xóa cột hoặc bảng | Có thể dùng **Auto + `@DeleteColumn`/`@DeleteTable`** | **Rà soát mất dữ liệu** trước khi chấp nhận |
| Thêm/chỉnh index thông thường | **Auto nếu Room sinh được**, nếu không manual | Index mới có đúng tên/unique và hiệu năng không? |
| Đổi cột nullable thành NOT NULL khi dữ liệu cũ chứa null | **Manual** | Phải chọn giá trị backfill theo nghiệp vụ |
| Tách một cột JSON/CSV ra nhiều bảng | **Manual** | Parse, backfill, mapping, khóa ngoại, dữ liệu sai định dạng |
| Gộp hai cột thành một | **Manual** | Quy tắc hợp nhất; xử lý null/trùng dữ liệu |
| Đổi đơn vị, làm sạch hoặc mã hóa lại dữ liệu | **Manual**, đôi khi có bước nền hậu migration | Có mất độ chính xác, hiệu năng hay yêu cầu khóa không? |
| Chia bảng, đổi khóa chính, tạo quan hệ mới | **Thường manual** | Bảo toàn ID, khóa ngoại, xử lý dữ liệu mồ côi |
| Thay nhiều cột và muốn Room tự đoán tên cũ | **Không nên trông chờ đoán** | Cung cấp spec hoặc manual rõ ràng |

Đây là **quy tắc lựa chọn**, không phải một cam kết rằng mọi thay đổi trong cột “Auto” đều sinh được ở mọi phiên bản Room. Trình biên dịch Room, schema export và các ràng buộc cụ thể của dự án mới quyết định AutoMigration khả thi. Khi Room báo không thể suy luận hoặc còn trường hợp mơ hồ, cần **spec hoặc manual migration**.

### Quy trình chọn nhanh

~~~mermaid
flowchart TD
    A["Có thay đổi schema Room?"] -->|Không| B["Không tăng Room version vô cớ"]
    A -->|Có| C{"Có lịch sử schema JSON hợp lệ?"}
    C -->|Không| D["Khôi phục schema đã phát hành / chuẩn bị đường manual có kiểm chứng"]
    C -->|Có| E{"Chỉ đổi cấu trúc Room suy luận được?"}
    E -->|Có| F{"Có đổi tên hoặc xóa mơ hồ?"}
    F -->|Có| G["Thêm AutoMigrationSpec, đánh giá mất dữ liệu"]
    F -->|Không| H["Thử AutoMigration"]
    E -->|Không| I["Viết Migration thủ công + backfill"]
    G --> J["Migration tests và kiểm tra dữ liệu"]
    H --> J
    I --> J
    D --> J
    J --> K["Chạy thử nâng cấp từ nhiều phiên bản đã phát hành"]
~~~

Không có lối tắt “sinh được code thì chắc chắn an toàn”. **Cấu trúc đúng, dữ liệu đúng và test nâng cấp đúng** là ba điều kiện riêng.

## 4. Chuẩn bị lịch sử schema để dùng AutoMigration

Room cần biết schema **trước** và **sau** thay đổi để sinh phép chuyển đổi. Vì vậy nên bật `exportSchema = true` và lưu các bản schema JSON vào version control từ những phiên bản được phát hành.

Mẫu cấu hình khái niệm với Room + KSP:

~~~kotlin
// app/build.gradle.kts — phiên bản thư viện là placeholder.
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("com.google.devtools.ksp")
}

android {
    // Các cấu hình Android và Compose của dự án...
}

dependencies {
    implementation("androidx.room:room-runtime:<version>")
    implementation("androidx.room:room-ktx:<version>")
    ksp("androidx.room:room-compiler:<version>")

    androidTestImplementation("androidx.room:room-testing:<version>")
}

// Cách truyền đường dẫn schema qua KSP cho bộ cấu hình tương thích:
ksp {
    arg("room.schemaLocation", file("schemas").path)
}
~~~

Các chuỗi `<version>` trong bài là ký hiệu, **không copy nguyên vào build thật**. Tùy phiên bản Room/Gradle, có thể dùng **Room Gradle Plugin** với `room { schemaDirectory(...) }` thay cho truyền đường dẫn thủ công; một số bộ cấu hình yêu cầu schema directory được khai báo và sao chép cho test assets. Chọn **một cơ chế theo phiên bản dự án** và xác minh compile/test thực tế.

Database class phải khai báo xuất schema:

~~~kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class],
    version = 2,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun notesDao(): NotesDao
}
~~~

Sau khi build đúng, dự án nên có lịch sử schema version, ví dụ:

~~~text
schemas/
└── <fully.qualified.NotesDatabase>/
    ├── 1.json
    ├── 2.json
    └── 3.json   (khi chuẩn bị schema v3)
~~~

Đường dẫn chính xác phụ thuộc package/Gradle source sets và cấu hình export của dự án. **Không tự tạo file `1.json` bằng cách sao chép `2.json` rồi sửa số version**: Room cần snapshot thực của phiên bản cũ để suy luận. Nếu v1 đã phát hành mà chưa export, hãy khôi phục code/schema v1 đã phát hành và tạo snapshot đúng bằng công cụ tương ứng; xác minh với database v1 thật trước khi chọn đường nâng cấp.

### Vì sao cần commit các file schema?

- Giúp generator so sánh **schema đã phát hành** và schema mới.
- Giúp người kiểm thử tạo database version cũ đúng cấu trúc bằng `MigrationTestHelper`.
- Cho phép review migration giống như review thay đổi API.
- Giúp CI phát hiện ai đó sửa entity mà quên version/migration.

**Không chỉ dựa vào file Entity hiện tại** để suy luận database đã nằm trên thiết bị người dùng có hình dạng thế nào. Họ có thể đang nâng từ v1, v2 hoặc một phiên bản lâu chưa mở ứng dụng.

## 5. Ca v1 → v2: đổi tên và thêm cột có giá trị mặc định

Giả sử v1 có hai ghi chú:

| id | title | body | updatedAtMillis |
| --- | --- | --- | ---: |
| `note-17` | Kotlin căn bản | `"Học StateFlow"` | 1000 |
| `note-18` | Room cục bộ | `NULL` | 2000 |

Yêu cầu v2:

1. Đổi `body` thành `content` **nhưng giữ nguyên giá trị** (kể cả null).
2. Thêm `isArchived` kiểu Boolean, mặc định **false** cho những bản ghi đã tồn tại.
3. Giữ `id`, `title` và `updatedAtMillis`.
4. Không thay đổi ý nghĩa của ghi chú; không cần đọc nội dung cũ để tính dữ liệu mới.

Entity mục tiêu của **schema v2**:

~~~kotlin
import androidx.room.ColumnInfo
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val id: String,
    val title: String,
    val content: String?,
    val updatedAtMillis: Long,
    @ColumnInfo(defaultValue = "0")
    val isArchived: Boolean = false
)
~~~

`@ColumnInfo(defaultValue = "0")` mô tả **SQL default** cho cột Boolean (lưu dưới dạng INTEGER 0/1). Nó không chỉ là tham số mặc định của constructor Kotlin: **`val isArchived = false` không tự tạo SQL DEFAULT**. Khi thêm cột NOT NULL trong SQLite và còn dữ liệu v1, cần có default có thể áp dụng cho các hàng cũ.

### AutoMigrationSpec chỉ rõ đó là đổi tên

Room không thể tự biết `body` “được đổi tên” hay “bị xóa và thay bằng một cột mới”. Ta chỉ rõ:

~~~kotlin
import androidx.room.AutoMigration
import androidx.room.DeleteColumn
import androidx.room.RenameColumn
import androidx.room.migration.AutoMigrationSpec

@RenameColumn(
    tableName = "notes",
    fromColumnName = "body",
    toColumnName = "content"
)
class RenameBodyToContentSpec : AutoMigrationSpec

@Database(
    entities = [NoteEntity::class],
    version = 2,
    autoMigrations = [
        AutoMigration(
            from = 1,
            to = 2,
            spec = RenameBodyToContentSpec::class
        )
    ],
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun notesDao(): NotesDao
}
~~~

Import `DeleteColumn` được nêu để minh họa họ annotation có liên quan nhưng **không dùng trong spec này**; có thể bỏ import đó khi đưa vào mã dự án.

**Kết quả mong đợi sau migration:**

| id | title | content | isArchived | updatedAtMillis |
| --- | --- | --- | ---: | ---: |
| `note-17` | Kotlin căn bản | `"Học StateFlow"` | 0 (false) | 1000 |
| `note-18` | Room cục bộ | `NULL` | 0 (false) | 2000 |

Như vậy **hai ghi chú vẫn còn**, nội dung cũ được giữ dưới tên cột mới. Không cần parse hoặc tái mã hóa JSON, nên AutoMigration với spec là lựa chọn hợp lý. Khi compile, Room cần có `1.json` và schema v2; nếu generator báo mơ hồ, đọc lỗi và điều chỉnh spec hoặc chuyển sang manual chứ không bỏ qua.

### Phân biệt đổi tên với xóa dữ liệu

`@DeleteColumn` hoặc `@DeleteTable` có thể được khai báo trong `AutoMigrationSpec` khi quyết định xóa là có chủ đích. Nhưng việc Room có thể sinh SQL xóa **không có nghĩa dữ liệu nên bị mất**. Nếu cột đang chứa nội dung cũ cần giữ lại, cần một bước sao chép/chuyển đổi trước, hoặc thiết kế migration thủ công.

## 6. Ca v2 → v3: thay đổi dữ liệu cần backfill thủ công

Sau khi nâng v2, sản phẩm yêu cầu:

- Mọi ghi chú phải có `content` **NOT NULL**; những hàng cũ có `content = NULL` cần chuyển thành chuỗi rỗng `""`.
- Giữ nguyên ID, tiêu đề, cờ lưu trữ và thời gian cập nhật.
- Bổ sung chỉ mục cho `updatedAtMillis` để hỗ trợ truy vấn danh sách theo thời gian.

Đây **không chỉ** là thao tác đổi thuộc tính `String?` thành `String` trong entity. Cần xác định **nghĩa của dữ liệu cũ**: việc dùng chuỗi rỗng thay cho null có được sản phẩm chấp nhận không? Ở ví dụ, nhóm đã chọn **`NULL → ""`** để giữ nội dung hiển thị tương đương “không có văn bản”.

Mô hình dữ liệu dự kiến của schema v3:

~~~kotlin
import androidx.room.ColumnInfo
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "notes",
    indices = [Index(value = ["updatedAtMillis"])]
)
data class NoteEntity(
    @PrimaryKey val id: String,
    val title: String,
    val content: String,  // Từ v3 không còn nullable.
    val updatedAtMillis: Long,
    @ColumnInfo(defaultValue = "0")
    val isArchived: Boolean = false
)
~~~

Nếu chỉ yêu cầu thêm index, có thể thử AutoMigration và kiểm tra generator. Nhưng khi **đổi nullability và cần quy tắc chuyển NULL cũ**, **manual migration** cho phép viết tường minh phép backfill và kiểm tra bằng test.

### Vì sao thường phải tạo lại bảng?

SQLite có những giới hạn đối với `ALTER TABLE`, đặc biệt khi cần thay đổi ràng buộc cột trên dữ liệu đã tồn tại. Một cách phổ biến là:

1. Tạo bảng mới đúng schema v3.
2. Sao chép các hàng từ v2 bằng `INSERT ... SELECT`, có quy tắc `COALESCE(content, '')`.
3. Xóa bảng cũ.
4. Đổi tên bảng mới thành tên cũ.
5. Tạo lại các index/constraint/triggers liên quan.
6. Để Room kiểm tra schema đích và test kiểm tra dữ liệu.

Toàn bộ quá trình **phải có tính nguyên tử**: nếu bước sao chép thất bại, không được để database ở trạng thái nửa v2, nửa v3. Room thường thực thi migration khi mở database dưới cơ chế transaction của nó; **không tự mở một transaction lồng nhau không cần thiết bên trong callback**.

## 7. Viết manual Migration 2 → 3 bằng SQL

Ví dụ sau sử dụng **kiểu callback `SupportSQLiteDatabase` trong các phiên bản Room Android truyền thống (ví dụ Room 2.6.x)**. Tùy bản Room đang dùng, API migration mới có thể dùng **`SQLiteConnection`** thay thế. Hãy chọn **đúng một dạng callback theo phiên bản dependency của dự án**; logic SQL và điều kiện bảo toàn dữ liệu vẫn giống nhau.

~~~kotlin
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

val MIGRATION_2_3 = object : Migration(2, 3) {
    override fun migrate(db: SupportSQLiteDatabase) {
        // Tên bảng tạm là cố định và không trùng bảng nghiệp vụ.
        db.execSQL(
            """
            CREATE TABLE IF NOT EXISTS notes_new (
                id TEXT NOT NULL,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                updatedAtMillis INTEGER NOT NULL,
                isArchived INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY(id)
            )
            """.trimIndent()
        )

        // Giữ mọi hàng, chuyển NULL content thành chuỗi rỗng.
        db.execSQL(
            """
            INSERT INTO notes_new (
                id, title, content, updatedAtMillis, isArchived
            )
            SELECT
                id, title, COALESCE(content, ''),
                updatedAtMillis, isArchived
            FROM notes
            """.trimIndent()
        )

        db.execSQL("DROP TABLE notes")
        db.execSQL("ALTER TABLE notes_new RENAME TO notes")

        db.execSQL(
            """
            CREATE INDEX IF NOT EXISTS
                index_notes_updatedAtMillis
            ON notes (updatedAtMillis)
            """.trimIndent()
        )
    }
}
~~~

Đây là mã ví dụ **độc lập về logic**; nếu dự án dùng nhánh Room mới chỉ chấp nhận `migrate(connection: SQLiteConnection)`, chuyển các lệnh `db.execSQL(...)` sang connection API tương ứng và import thích hợp. Không pha hai chữ ký callback vào một class. Vì Room APIs thay đổi theo phiên bản, hãy đối chiếu reference/compiler của đúng Room version trước khi tích hợp và chạy migration tests.

**Kiểm tra an toàn trước khi dùng `DROP TABLE`:**

- `notes_new` phải có **đủ dữ liệu** trước khi xóa bảng cũ.
- Cột `content` phải được backfill theo quy tắc đã chốt; `COALESCE` không tự giải quyết những lỗi dữ liệu khác.
- Khi bảng cũ có khóa ngoại, trigger, unique index, FTS, bảng phụ hoặc outbox tham chiếu `notes`, cần lập kế hoạch tương thích và tạo lại đúng các ràng buộc. Đoạn code trên giả định **bảng `notes` đơn giản như v2** và **không có khóa ngoại/trigger phụ**.
- Không sử dụng `INSERT OR REPLACE` để âm thầm ghi đè khi có trùng khóa; lỗi uniqueness cần được điều tra thay vì làm mất một hàng.
- Đừng xóa dữ liệu lỗi để cho migration “chạy hết”; cần xử lý dữ liệu sai theo chính sách rõ ràng hoặc dừng an toàn.

Sau migration, **`note-17`** giữ nội dung `"Học StateFlow"`; **`note-18`** có `content = ""`. Các trường còn lại không thay đổi. Nếu sau này business yêu cầu phân biệt “chưa có nội dung” với “nội dung rỗng đã xác nhận”, quy tắc `NULL → ""` có thể không phù hợp; khi đó hãy thiết kế trạng thái dữ liệu có ý nghĩa hơn.

### Cách đăng ký đường migration

Khi xây database bằng Room, đăng ký manual migration và để generated auto migration xử lý đoạn v1 → v2:

~~~kotlin
import android.content.Context
import androidx.room.Room

fun createNotesDatabase(context: Context): NotesDatabase =
    Room.databaseBuilder(
        context.applicationContext,
        NotesDatabase::class.java,
        "notes.db"
    )
        .addMigrations(MIGRATION_2_3)
        .build()
~~~

Ở **schema v3**, class `NotesDatabase` cần khai báo `version = 3` và vẫn giữ `autoMigrations = [AutoMigration(from = 1, to = 2, spec = ...)]` nếu muốn nâng trực tiếp từ v1:

~~~kotlin
@Database(
    entities = [NoteEntity::class],
    version = 3,
    autoMigrations = [
        AutoMigration(
            from = 1,
            to = 2,
            spec = RenameBodyToContentSpec::class
        )
    ],
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun notesDao(): NotesDao
}
~~~

Hai định nghĩa `NotesDatabase` trong mục 5 và 7 thể hiện **hai giai đoạn source code khác nhau**, không đặt cả hai class trùng tên trong cùng một lần build. Ở bản phát hành v3, chỉ giữ **entity v3, database v3, spec v1→v2 và MIGRATION_2_3**.

Nếu không có một đường đi hợp lệ từ version đã cài đến version hiện tại, việc người dùng nâng trực tiếp từ v1 lên v3 có thể thất bại. **Đừng chỉ test 2→3** vì một số người học đã cài v1 từ lâu và bỏ qua bản v2.

## 8. So sánh AutoMigration và ManualMigration theo tiêu chí kỹ thuật

| Tiêu chí | AutoMigration | Manual Migration |
| --- | --- | --- |
| Nguồn tạo SQL | Room compiler dựa trên schema snapshots | Lập trình viên viết SQL và quy tắc biến đổi |
| Cần lịch sử schema JSON | **Có**, đặc biệt để suy luận schema cũ | Rất nên có để test/đối chiếu; SQL thủ công không thay thế việc biết schema cũ |
| Thay đổi dễ biểu đạt | Thêm bảng/cột, một số index, rename/delete có spec | Bất kỳ chuyển đổi hợp lệ nào bạn thiết kế và kiểm thử |
| Backfill theo business rule | Giới hạn; không nên kỳ vọng tự suy luận | **Chủ động** dùng SQL hoặc bước chuyển đổi rõ ràng |
| Độ tường minh khi review | Đọc entity/spec và generated behavior | Đọc trực tiếp từng câu SQL |
| Nguy cơ mất dữ liệu | Vẫn có nếu spec xác nhận xóa, default sai | Vẫn có nếu SQL drop/copy thiếu hàng hoặc mất FK |
| Test migration | **Bắt buộc về thực tế phát hành** | **Bắt buộc về thực tế phát hành** |
| Khi schema phức tạp | Room có thể từ chối sinh | Dùng manual và test đầy đủ |
| Thích hợp nhất | Cấu trúc thay đổi có thể xác định, dữ liệu cũ không cần diễn giải phức tạp | Dữ liệu cũ cần chuyển nghĩa, tái cấu trúc/validation |

Điểm cốt lõi không phải “Auto chắc chắn an toàn, Manual chắc chắn nguy hiểm”. **Cả hai đều phải có test nâng cấp từ dữ liệu đã tồn tại**. Hãy chọn Auto để giảm SQL không cần thiết khi quy tắc rõ; chọn Manual khi cần nói chính xác **mỗi bản ghi cũ phải biến thành gì**.

## 9. Không dùng destructive fallback để chữa thiếu migration

Room có các API `fallbackToDestructiveMigration...` cho trường hợp không tìm được đường migration. Tùy phiên bản Room, chữ ký API có thể khác; điều đáng nhớ là **destructive fallback có thể xóa và tạo lại bảng, làm mất dữ liệu địa phương**.

~~~kotlin
// PHẢN VÍ DỤ — không áp dụng cho database chứa ghi chú người dùng.
Room.databaseBuilder(
    context,
    NotesDatabase::class.java,
    "notes.db"
)
    .fallbackToDestructiveMigration()
    .build()
~~~

Với ứng dụng ghi chú offline-first, local database có thể chứa:

- ghi chú người dùng **chưa gửi lên server**;
- bản nháp không thể tải lại từ backend;
- hàng đợi `outbox` của WorkManager;
- thay đổi conflict chưa được giải quyết;
- dữ liệu người dùng tạo khi thiết bị ngoại tuyến nhiều ngày.

Nếu schema bị xóa/tạo lại, không thể hứa **“đăng nhập lại sẽ khôi phục đủ”**. Ngay cả khi server đang có một bản dữ liệu, những bản pending local chưa upload có thể biến mất vĩnh viễn.

**Khi nào destructive fallback có thể cân nhắc?** Chỉ với một kho lưu **có thể tạo lại toàn bộ và không chứa trạng thái cục bộ quan trọng** (ví dụ cache đơn thuần), đã có chính sách rõ ràng và kiểm thử. Đó là một quyết định dữ liệu/UX có chủ ý, không phải cách che lỗi migration trong sản phẩm.

### Downgrade không phải migration nâng cấp

Người dùng có thể cài một build test có schema v3 rồi quay về build dùng schema v2. Đây là **downgrade**; một đường `Migration(2,3)` không chạy ngược. Nếu sản phẩm có nhu cầu downgrade, phải có chiến lược cụ thể, hiểu rằng không phải mọi thay đổi v3 có thể đảo mà không mất dữ liệu.

Không bật destructive downgrade fallback chỉ để giúp nhóm QA dùng nhiều APK trên cùng thiết bị. Test downgrade nên dùng hồ sơ và dữ liệu test riêng, không gây rủi ro cho dữ liệu thật.

## 10. Migration và UI: dữ liệu đã lưu mới là nguồn sự thật

Một màn Compose hiển thị danh sách ghi chú từ Room theo luồng:

~~~mermaid
sequenceDiagram
    participant A as Ứng dụng khởi động
    participant DB as Room / Migration
    participant R as NotesRepository
    participant V as NotesViewModel
    participant U as Compose UI
    A->>DB: Mở database version 3
    DB->>DB: 1→2 auto, 2→3 manual nếu cần
    DB->>DB: Validate schema + commit
    DB-->>R: DAO có thể truy vấn
    R-->>V: Flow ghi chú
    V-->>U: StateFlow<NotesUiState>
    U-->>A: Danh sách và trạng thái
~~~

ViewModel và Composable không phải nơi gọi `ALTER TABLE`. Chúng chỉ quan sát Repository; khi database mới đã mở thành công, Room Flow tiếp tục cung cấp dữ liệu theo schema mới. Nếu mở database thất bại vì migration không hợp lệ, ứng dụng cần xử lý lỗi khởi tạo có kiểm soát; không chuyển sang xóa database một cách tự động trong UI.

Ví dụ ViewModel không phụ thuộc schema SQL:

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn

data class NoteItemUi(
    val id: String,
    val title: String,
    val preview: String
)

interface NotesRepository {
    fun observeNotes(): kotlinx.coroutines.flow.Flow<List<NoteRecord>>
}

data class NoteRecord(
    val id: String,
    val title: String,
    val content: String
)

class NotesViewModel(
    repository: NotesRepository
) : ViewModel() {
    val items: StateFlow<List<NoteItemUi>> =
        repository.observeNotes()
            .map { notes ->
                notes.map { note ->
                    NoteItemUi(
                        id = note.id,
                        title = note.title,
                        preview = note.content.take(80)
                    )
                }
            }
            .stateIn(
                viewModelScope,
                SharingStarted.WhileSubscribed(5_000),
                emptyList()
            )
}
~~~

Màn Compose có thể collect `items` bằng `collectAsStateWithLifecycle()` và vẽ bằng `LazyColumn`; không phải biết người dùng bắt đầu từ schema v1 hay v2.

**Thận trọng với hiệu năng lúc khởi động:** migration sao chép hàng chục nghìn bản ghi có thể tiêu tốn thời gian và I/O trước khi UI nhận dữ liệu. Không cố gọi migration blocking trên main thread, không làm xử lý dữ liệu mạng trong callback migration. Dùng test với lượng dữ liệu thực tế, profiling và thiết kế thông báo chờ/lỗi theo yêu cầu app.

## 11. MigrationTestHelper: test schema lẫn dữ liệu sau nâng cấp

**Một migration compile thành công chưa đủ để phát hành.** Mục tiêu test là tạo một database với **schema thật của phiên bản cũ**, đưa dữ liệu biên vào, chạy đường nâng cấp và xác minh:

1. Room mở được schema mới, không báo lỗi expected/found schema.
2. Số bản ghi và các ID quan trọng không thay đổi ngoài điều được thiết kế.
3. `content` của ghi chú không-null vẫn giữ nguyên byte/chuỗi; `NULL` chuyển đúng thành `""`.
4. `isArchived` giữ đúng cho cả true và false.
5. Index và các ràng buộc cơ sở dữ liệu của schema v3 tồn tại.
6. Người dùng nâng **trực tiếp từ v1 đến v3** cũng thành công qua chuỗi auto + manual.

Room cung cấp `MigrationTestHelper` trong artifact `room-testing` để tạo database phiên bản cũ dựa trên lịch sử schema export và kiểm tra migration. Phải đưa các bản schema JSON vào test assets hoặc cấu hình plugin/schema directory phù hợp để instrumentation test đọc được chúng.

### Ví dụ test v2 → v3

Ví dụ dưới đây tiếp tục dùng API Android-only `SupportSQLiteDatabase`/`MigrationTestHelper` của một bộ Room tương thích kiểu Room 2.6.x. Đối với các phiên bản mới dùng `SQLiteConnection` hoặc constructor helper khác, điều chỉnh **đồng bộ** test và migration code, không sửa một nửa.

~~~kotlin
import androidx.room.testing.MigrationTestHelper
import androidx.sqlite.db.framework.FrameworkSQLiteOpenHelperFactory
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NotesMigrationTest {

    private val dbName = "notes_migration_test"

    @get:Rule
    val helper = MigrationTestHelper(
        InstrumentationRegistry.getInstrumentation(),
        NotesDatabase::class.java.canonicalName!!,
        FrameworkSQLiteOpenHelperFactory()
    )

    @Test
    fun migrate2To3PreservesRowsAndBackfillsNull() {
        val oldDb = helper.createDatabase(dbName, 2)

        oldDb.execSQL(
            """
            INSERT INTO notes (
                id, title, content, updatedAtMillis, isArchived
            ) VALUES (
                'note-17', 'Kotlin', 'Học Flow', 1000, 1
            )
            """.trimIndent()
        )
        oldDb.execSQL(
            """
            INSERT INTO notes (
                id, title, content, updatedAtMillis, isArchived
            ) VALUES (
                'note-18', 'Room', NULL, 2000, 0
            )
            """.trimIndent()
        )
        oldDb.close()

        // Helper áp dụng 2→3 và kiểm tra schema v3.
        val migrated = helper.runMigrationsAndValidate(
            dbName,
            3,
            true, // validateDroppedTables
            MIGRATION_2_3
        )

        migrated.query(
            """
            SELECT id, content, isArchived
            FROM notes
            ORDER BY id
            """.trimIndent()
        ).use { cursor ->
            assertTrue(cursor.moveToFirst())
            assertEquals("note-17", cursor.getString(0))
            assertEquals("Học Flow", cursor.getString(1))
            assertEquals(1, cursor.getInt(2))

            assertTrue(cursor.moveToNext())
            assertEquals("note-18", cursor.getString(0))
            assertEquals("", cursor.getString(1))
            assertEquals(0, cursor.getInt(2))

            assertTrue(!cursor.moveToNext())
        }

        migrated.close()
    }
}
~~~

**Mục đích từng bước:**

- `helper.createDatabase(dbName, 2)` tạo schema v2 từ file schema đã export, không lấy entity v3 để dựng giả v2.
- Test đưa vào một hàng có nội dung và một hàng có `NULL` — **trường hợp buộc phải backfill**.
- `runMigrationsAndValidate` chạy manual migration và kiểm tra schema đích v3.
- Assert kiểm **giá trị**, không chỉ việc “mở database không crash”.
- `validateDroppedTables = true` giúp phát hiện một số bảng dư sau khi migrate, ví dụ quên dọn `notes_new`.

**Đây chưa phải test đầy đủ cho chuỗi v1 → v3.** Helper trong ví dụ chỉ được đưa `MIGRATION_2_3`, nên không thể coi nó đã xác minh auto migration 1→2. Cần bổ sung một test nâng trực tiếp bằng database production hoặc cấu hình helper có hỗ trợ generated auto migrations tương ứng.

### Test nâng trực tiếp v1 → v3

Ý tưởng test ở cùng môi trường instrumentation:

~~~text
1. helper.createDatabase("from_v1", 1)
2. INSERT hàng vào bảng v1, cột body có giá trị hoặc NULL
3. Đóng database v1
4. Mở Room.databaseBuilder(..., NotesDatabase::class.java, "from_v1")
     .addMigrations(MIGRATION_2_3)
     .build()
5. Kích hoạt truy cập DAO hoặc writableDatabase để migration chạy
6. Kiểm tra entity v3 từ DAO, giá trị đã backfill và chỉ mục
7. Đóng database, kiểm tra không có bảng tạm hay dữ liệu mồ côi
~~~

Nếu muốn code riêng, có thể dùng `helper.createDatabase` cho v1 và **Room.databaseBuilder thật của bản v3** để khởi động đúng auto migration v1→2 do compiler tạo, sau đó manual v2→3 đã đăng ký. Đừng test mỗi đoạn riêng rồi mặc định Room luôn tìm được **đường đi tổng hợp** phù hợp.

### Thêm một test cài mới v3

Một người **cài ứng dụng mới** không chạy migration v1→2 hay v2→3, mà Room tạo schema v3 từ đầu. Kiểm tra:

- Bảng `notes` có `content TEXT NOT NULL`.
- `isArchived` có SQL default mong muốn.
- Index `index_notes_updatedAtMillis` tồn tại.
- DAO đọc/ghi hoạt động với bản ghi mới.

Đây là đường đi khác với việc nâng từ dữ liệu cũ; cả hai phải dùng **cùng schema đích**.

## 12. Những bất biến dữ liệu cần kiểm chứng sau migration

Để xác minh toàn vẹn, cần định nghĩa **invariants** trước khi viết SQL. Với ví dụ ghi chú:

| Bất biến | Cách kiểm |
| --- | --- |
| Không mất ghi chú | Đếm số hàng trước/sau; so tập `id` |
| Không đổi ID | So khóa chính của mọi bản ghi |
| Giữ tiêu đề và thời gian cập nhật | So `title`, `updatedAtMillis` |
| Giữ nội dung đã có | So `body_v1` với `content_v2`/`content_v3` cho hàng không-null |
| Xử lý null có kiểm soát | Với content v2 null, content v3 đúng bằng chuỗi rỗng |
| Giữ cờ lưu trữ | So `isArchived`; v1 không có cờ thì v2 mặc định false |
| Không có content null ở v3 | `SELECT COUNT(*) FROM notes WHERE content IS NULL` trả 0 |
| Index đúng schema | `PRAGMA index_list('notes')` và Room schema validation |
| FK còn hợp lệ nếu có bảng quan hệ | `PRAGMA foreign_key_check` và test nghiệp vụ |
| Không có bảng tạm ngoài ý muốn | `sqlite_master`/`validateDroppedTables` |
| Lỗi giữa chừng không phá database | Test đường fail/transaction rollback ở môi trường kiểm thử |
| Đồng bộ offline không mất pending | So outbox chưa xử lý và trạng thái pending qua nâng cấp |

Một số SQL kiểm tra nhanh trong **môi trường test**:

~~~sql
SELECT COUNT(*) FROM notes;
SELECT COUNT(*) FROM notes WHERE content IS NULL;
PRAGMA table_info('notes');
PRAGMA index_list('notes');
PRAGMA foreign_key_check;
PRAGMA integrity_check;
~~~

`PRAGMA integrity_check` kiểm tra một số tính nhất quán của SQLite **nhưng không xác minh ý nghĩa dữ liệu nghiệp vụ**. Database có thể hoàn toàn hợp lệ về SQLite mà vẫn bị mất tiêu đề hoặc gán nhầm owner cho ghi chú. Bởi vậy cần cả SQL/DAO assertions và test các giá trị thật của fixture.

### Trường hợp dữ liệu xấu

Dữ liệu được lưu trên thiết bị lâu ngày có thể khác tập mẫu: chuỗi rỗng, whitespace, emoji, Unicode, nội dung dài, timestamp bằng 0, ID hợp lệ nhưng không còn có quyền truy cập, dữ liệu từng được tạo bởi một phiên bản cũ có bug.

Đừng chỉ thử hai ghi chú ngắn. Với việc thay kiểu hoặc chuẩn hóa nội dung:

- Đặt rõ **mô hình đích**: dùng null, chuỗi rỗng hay trạng thái `Unknown`?
- Tạo fixture chứa dữ liệu đặc biệt có thể gặp.
- Tránh cắt chuỗi, thay encoding hoặc làm tròn số nếu chưa được chấp nhận.
- Không tự xóa hàng bị lỗi để phép migrate hoàn tất.
- Nếu không thể chuyển an toàn, cần chiến lược lỗi/khôi phục được nhóm dữ liệu phê duyệt, thay vì destructive fallback.

## 13. Migration phải xét cả outbox và đồng bộ WorkManager

Ứng dụng trong mô-đun có yêu cầu **đồng bộ khi mất mạng**. Một bảng `notes` trong ví dụ rất đơn giản, nhưng sản phẩm thực có thể còn:

~~~sql
CREATE TABLE pending_sync (
    operationId TEXT NOT NULL PRIMARY KEY,
    noteId TEXT NOT NULL,
    payload TEXT NOT NULL,
    queuedAtMillis INTEGER NOT NULL
);
~~~

Ở đây `payload` chứa một snapshot thay đổi cần gửi, **không phải dữ liệu có thể tạo lại từ server**. Nếu ứng dụng cũ đang ở chế độ ngoại tuyến, nó có thể có 5 thao tác chưa gửi trong `pending_sync`. Migration của bảng `notes` không được tự xóa bảng `pending_sync` hoặc làm mất liên kết đến ghi chú.

~~~mermaid
flowchart TD
    A["Ứng dụng mới mở DB"] --> B["Room chạy migration"]
    B --> C{"Schema hợp lệ + dữ liệu đủ?"}
    C -->|Có| D["DAO/Repository hoạt động"]
    C -->|Không| E["Không xóa dữ liệu tự động; báo lỗi có kiểm soát"]
    D --> F["WorkManager truy vấn outbox"]
    F --> G["Thử đồng bộ khi đủ điều kiện"]
    G --> H["Server xác nhận"]
    H --> I["Cập nhật Room + phát Flow"]
    I --> J["ViewModel/Compose hiện trạng thái mới"]
~~~

**Ba giới hạn nghiệp vụ quan trọng:**

1. **Đừng gọi API mạng trong callback Migration.** Migration chạy khi Room mở database, cần hoàn tất theo logic cục bộ; phụ thuộc vào mạng sẽ làm khởi động không dự đoán được và phá trải nghiệm offline.
2. **Đừng enqueue WorkManager ngay trong Migration để “chắc chắn sync”.** Migration có trách nhiệm đưa schema/data về trạng thái nhất quán. Việc lên lịch nền là trách nhiệm của tầng ứng dụng/Repository/coordinator, dựa trên outbox đã commit.
3. **Nếu bảng `pending_sync` có foreign key tham chiếu `notes`, thao tác `DROP TABLE notes` trong ví dụ manual có thể gây lỗi hoặc làm mất dữ liệu phụ tùy ràng buộc và FK behavior.** Phải thiết kế chuyển đổi bảng liên quan đúng thứ tự, giữ ID, constraints và kiểm thử cụ thể. **Không lấy SQL ở mục 7 làm nguyên mẫu copy nguyên cho database có quan hệ phức tạp.**

Sau khi nâng cấp thành công, Worker mới phải đọc **schema mới** qua Repository/DAO thay vì cố dùng một object/entity cũ đã bị thay đổi. Nếu trạng thái outbox cũng đổi định dạng, cần **migrate cả outbox và payload**, hoặc cung cấp bước chuyển đổi nghiệp vụ bảo toàn thông tin.

### Có nên xử lý việc đồng bộ chưa hoàn tất trước khi nâng schema?

Không thể giả định người dùng sẽ có mạng đúng lúc cập nhật ứng dụng. Nếu migration chỉ hoạt động khi outbox trống thì nhiều thiết bị offline sẽ **không nâng được**. Thiết kế tốt hơn là có đường local migration cho cả pending records, sau đó tiếp tục sync bằng code mới theo chính sách rõ ràng. Với thay đổi giao thức lớn, có thể cần hỗ trợ phiên bản payload cũ hoặc chuyển payload cũ sang định dạng mới có kiểm soát.

## 14. Chuyển đổi dữ liệu lớn: quyết định khi nào backfill ngay, khi nào tách giai đoạn

Một SQLite database trên thiết bị thật có thể chứa hàng trăm nghìn ghi chú/đính kèm. Manual migration sao chép toàn bảng có thể mất đáng kể thời gian và tài nguyên. Trong một số thay đổi, đội ngũ có thể chia quá trình thành các giai đoạn **mở rộng → backfill → thu hẹp**, nhưng không được bỏ lại schema không tương thích với code mới.

### Chiến lược một lần

Phù hợp khi dữ liệu vừa phải và phép biến đổi ngắn:

~~~text
App phiên bản mới
  → mở Room
  → Migration trong transaction
  → cập nhật schema + dữ liệu
  → validate
  → DAO hoạt động
~~~

Ưu điểm: đơn giản, một lần chuyển đổi nguyên tử. Nhược điểm: có thể làm quá trình mở DB kéo dài khi phải parse/migrate nhiều dữ liệu.

### Chiến lược nhiều lần phát hành

Có thể dùng khi cần thay đổi lớn và kiểm soát backward compatibility:

~~~text
Bản A: thêm cột/đường lưu mới, vẫn đọc được dữ liệu cũ
    ↓
Bản B: backfill từng đợt có checkpoint và kiểm tra dữ liệu
    ↓
Bản C: sau khi bảo đảm mọi dữ liệu đã chuyển,
       mới đặt ràng buộc/loại bỏ đường đọc cũ
~~~

**Cảnh báo:** Nếu dùng job nền để backfill, code app phải được viết để **chấp nhận dữ liệu đang ở hai trạng thái trong thời gian chuyển tiếp**. Đây là một thiết kế ứng dụng phức tạp có versioning và điều kiện hoàn tất rõ ràng, không phải “bỏ dở migration rồi chạy Worker sau”. Một ràng buộc `NOT NULL` không được áp dụng trước khi toàn bộ dữ liệu cần thiết đã được chuyển.

Với dự án nhỏ, không cần lựa chọn nhiều giai đoạn chỉ vì nó “nghe chuyên nghiệp”. Hãy đo thời gian migrate trên dataset thực tế, thiết bị yếu và nhiều phiên bản schema cũ trước khi quyết định.

### Không biến migration thành tải dữ liệu từ server

Migration phải tự xử lý dữ liệu đã có cục bộ để app offline vẫn mở được. Sau khi schema sẵn sàng, Repository/WorkManager mới có thể đồng bộ với server theo luồng nghiệp vụ. Nếu server chứa dữ liệu bổ sung cần thiết cho cột mới, hãy cân nhắc một cột nullable hoặc trạng thái “cần bổ sung” trước; đừng đặt default giả để tuyên bố dữ liệu thật đã biết.

## 15. Chiến lược nâng từ nhiều phiên bản đã phát hành

Giả sử nhóm đã phát hành schema **v1, v2** và sắp phát hành **v3**. Người dùng có thể đi thẳng từ v1 sang v3 vì không bắt buộc cài mọi APK trung gian. Phải đảm bảo đồ thị đường đi:

~~~text
Schema v1 ── Auto(1→2) ──> Schema v2
                                  │
                            Manual(2→3)
                                  │
                                  ▼
                              Schema v3
~~~

Nếu dự án đã có các migration khác, cập nhật **bản đồ phiên bản được hỗ trợ**. Có thể có một migration trực tiếp `Migration(1, 3)` nếu đã thiết kế và test rõ, nhưng không nên tạo hai đường đi có semantics khác nhau mà không kiểm tra Room chọn đường nào.

**Ma trận phiên bản gợi ý:**

| Cài đặt ban đầu | Bản ứng dụng mới | Kỳ vọng |
| --- | --- | --- |
| Database chưa có | v3 | Room tạo schema v3 trực tiếp, không chạy v1/v2 |
| Schema v1 | v3 | Auto 1→2 + Manual 2→3, giữ note ID và dữ liệu |
| Schema v2 | v3 | Manual 2→3, giữ ghi chú và isArchived |
| Schema v3 | v3 | Không chạy migration; DAO mở bình thường |
| Schema v3 | app cũ schema v2 | Downgrade theo chính sách riêng, không dùng migration 2→3 ngược |
| Schema lỗi hoặc thiếu migration | v3 | Báo lỗi có kiểm soát; không tự xóa dữ liệu thật |

Khi bỏ hỗ trợ một phiên bản quá cũ, phải ra quyết định dựa trên **chính sách sản phẩm và khả năng mất dữ liệu**. Không âm thầm bật destructive fallback cho “mấy bản cũ” nếu chúng từng chứa dữ liệu cục bộ chưa đồng bộ.

## 16. Checklist trước khi phát hành

| Hạng mục | Câu hỏi kiểm tra | Dấu hiệu đạt |
| --- | --- | --- |
| Version | `@Database(version)` đã tăng đúng khi schema đổi? | Có, khớp schema đích |
| Schema history | Các `N.json` đã export và đưa vào version control? | Có, không tạo giả bằng tay |
| AutoMigrationSpec | Rename/delete có được mô tả tường minh? | Có, không nhầm rename thành drop/add |
| Data semantics | Default/backfill có được product chấp thuận? | Có, nêu rõ từng loại dữ liệu cũ |
| Manual SQL | Lệnh copy có giữ ID, FK, index, trigger cần thiết? | Có, test chứng minh |
| Atomicity | Nếu lỗi giữa chừng database có được rollback? | Đã xác minh |
| Room validation | Schema sau migration khớp entity v3? | Test helper PASS |
| Data preservation | Count, ID, content, timestamps, archived đúng? | Assertion PASS |
| Upgrade paths | v1→v3, v2→v3 và cài mới v3 đều được thử? | PASS |
| Outbox | Pending sync / draft vẫn còn qua nâng cấp? | PASS |
| Offline | Không cần mạng để hoàn tất local migration? | PASS |
| Performance | Thời gian mở DB trên thiết bị phổ thông/DB lớn hợp lý? | Có số đo |
| Error UX | Không tự xóa database khi migrate thất bại? | Có hướng xử lý an toàn |
| Release | Thử với build/cấu hình gần release và bản backup test? | Có |
| Monitoring | Không log token/nội dung ghi chú khi migration lỗi? | Có chính sách log an toàn |

**Vấn đề đo hiệu năng:** Database nhiều dữ liệu, index lớn hoặc phép `INSERT ... SELECT` nặng có thể làm khởi động chậm. Nên thử cả emulator và thiết bị thật, quan sát thời gian migration/khởi động, số lượng bản ghi và storage dư trống. Đừng gọi dữ liệu người dùng thực ra Logcat để debug migration.

## 17. Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Hướng sửa |
| --- | --- | --- |
| Chỉ tăng `version = 3` | Không có đường migration, Room không mở được | Khai báo auto/manual và test |
| Xóa file schema JSON cũ | Room không đủ lịch sử để sinh AutoMigration | Giữ schema đã export trong version control |
| Tự viết `1.json` theo v3 | Sai schema gốc, migration test không phản ánh thực tế | Khôi phục snapshot v1 thật |
| Đổi `body` → `content` nhưng không có spec | Room có thể nhầm xóa và thêm cột | Dùng `@RenameColumn` hoặc manual |
| Thêm non-null column mà không có SQL default hợp lệ | Dữ liệu cũ không đi qua migration | Dùng `@ColumnInfo(defaultValue = ...)` hoặc manual |
| Gán default sai ý nghĩa | Schema đúng nhưng người dùng mất thông tin | Thẩm định nghiệp vụ, backfill có test |
| Thay `String?` → `String` không xử lý null | Không khớp schema/data cũ | Manual `COALESCE` hoặc quy tắc riêng |
| Copy bảng mà quên chỉ mục/trigger | Truy vấn chậm, ràng buộc thiếu | Kiểm tra schema đầy đủ sau copy |
| Drop bảng có FK tham chiếu | Lỗi FK hoặc mất dữ liệu quan hệ | Lập kế hoạch FK/table rebuild và test |
| Dùng `INSERT OR REPLACE` để giấu trùng khóa | Có thể ghi đè dữ liệu hợp lệ | Tìm và xử lý nguyên nhân, không che lỗi |
| Test chỉ dữ liệu không-null | Không phát hiện lỗi backfill | Fixture có null, chuỗi rỗng, Unicode |
| Chỉ test 2→3 | Người cài v1 không nâng thẳng được | Test toàn bộ upgrade paths |
| `fallbackToDestructiveMigration` trong DB chứa user notes | Có thể xóa ghi chú/outbox | Cung cấp đường chuyển đổi đúng |
| Chạy network trong callback Migration | Lỗi khi offline, mở DB không dự đoán được | Migration local; đồng bộ sau bởi Worker |
| Tự enqueue Worker trong migration | Hỗn loạn lifecycle/transaction | Scheduling dựa trên outbox sau khi DB sẵn sàng |
| Quên kiểm thử cài mới | Schema v3 tạo mới có thể sai index/default | Test fresh install |
| Xem migration là mã UI | Compose/Fragment phụ thuộc SQL và vòng đời | Để Room/Repository quản lý DB |

## 18. Bài thực hành: chọn Auto hay Manual cho từng đợt nâng cấp

**Tình huống:** một ứng dụng ghi chú dùng Room đã phát hành **schema v1** với hai hàng:

| id | title | body | updatedAtMillis |
| --- | --- | --- | ---: |
| `note-17` | Kotlin căn bản | `"Học StateFlow"` | 1000 |
| `note-18` | Room cục bộ | `NULL` | 2000 |

Sau đó, product đề xuất các yêu cầu **độc lập theo từng đợt**:

**Đợt A — v1 → v2:**

- Đổi tên `body` thành `content`, giữ nguyên giá trị.
- Thêm cờ `isArchived` Boolean, mặc định false cho bản ghi cũ.
- Không xóa ghi chú, không chuyển đổi nội dung.

**Đợt B — v2 → v3:**

- Không cho phép `content` null nữa; giá trị null cũ được thống nhất thành `""`.
- Thêm index cho `updatedAtMillis`.
- Giữ nguyên ID, title, archived flag và timestamps.

**Đợt C — đề xuất v3 → v4 (không yêu cầu viết mã đầy đủ):**

- Tách danh sách nhãn dạng CSV (nếu có) thành bảng `note_tags(noteId, tagName)`.
- Bỏ nhãn rỗng theo quy tắc đã thống nhất, xử lý trùng nhãn.
- Giữ mọi ghi chú, quan hệ và các thay đổi đang chờ đồng bộ offline.

*Lưu ý:* Đợt C là **một tình huống thiết kế tiếp theo**, không giả định schema v1/v2 vốn đã có cột CSV. Nếu muốn áp dụng thật, phải nói rõ cột/nguồn nhãn sẽ được thêm ở phiên bản nào. Không cộng dồn dữ liệu thử nghiệm của các đợt như những bản ghi độc lập mới.

### Nhiệm vụ của người học

1. Với A, B, C hãy chọn **AutoMigration, Auto + Spec hay Manual**, giải thích dựa trên quy tắc dữ liệu.
2. Viết entity v2 với `content: String?`, `isArchived: Boolean` và SQL default 0.
3. Viết `@RenameColumn` để giữ giá trị `body` khi đổi sang `content`.
4. Viết kế hoạch SQL cho đợt B, gồm bảng tạm, `COALESCE`, tạo index, kiểm tra số hàng.
5. Tính trạng thái **`content` và `isArchived`** của hai ghi chú sau A và sau B.
6. Giải thích vì sao không dùng `fallbackToDestructiveMigration` nếu `note-18` chưa đồng bộ.
7. Thiết kế ba test: A từ v1→v2; B từ v2→v3; nâng trực tiếp v1→v3.
8. Bổ sung hai test: cài mới v3 và bảo toàn bảng outbox khi thiết bị offline.
9. Với C, xác định thêm những thông tin nghiệp vụ cần có trước khi viết migration (định dạng CSV, escaping, thứ tự, uniqueness, quyền).
10. Phân biệt một số đo **thời gian migration** với việc log toàn bộ nội dung ghi chú để debug.

### Tự đối chiếu có lời giải

| Đợt | Phương án phù hợp | Lý do |
| --- | --- | --- |
| A | **AutoMigration + @RenameColumn spec** | Rename không đổi ý nghĩa; cột archived có default SQL cho dữ liệu cũ |
| B | **Manual Migration** | Có thay đổi nullability và **quy tắc backfill NULL → chuỗi rỗng** |
| C | **Manual/data migration có thiết kế rõ** | Cần parse nhãn, xử lý trùng, tạo quan hệ và giữ FK; không thể để Room đoán nghĩa CSV |

**Sau A:**

| id | content | isArchived |
| --- | --- | --- |
| `note-17` | `"Học StateFlow"` | false |
| `note-18` | `NULL` | false |

**Sau B:**

| id | content | isArchived |
| --- | --- | --- |
| `note-17` | `"Học StateFlow"` | false |
| `note-18` | `""` | false |

Kiểm thử cần so **cả số hàng lẫn giá trị từng hàng**. `note-18` là test chính cho backfill; `note-17` chứng minh nội dung đã có không bị thay đổi. Index mới phải được xác minh trong schema v3.

**Với C:** cần biết CSV được lưu ở cột nào, delimiter/escaping ra sao, có hỗ trợ dấu phẩy trong nhãn không, nhãn có phân biệt hoa/thường không, cách xử lý Unicode, thứ tự nhãn có quan trọng không và mỗi nhãn có unique theo `noteId` hay không. Trước khi có quy tắc, không nên viết `split(",")` rồi cho đó là migration hoàn chỉnh.

### Tự mở rộng: phiên bản v5 đổi đơn vị timestamp

Giả sử v5 muốn đổi từ `updatedAtMinutes` thành `updatedAtMillis`. Một bản ghi có giá trị phút là **3** phải được chuyển thành **180.000 mili giây**, không chỉ đổi tên cột. Đây là ví dụ điển hình của **manual data transformation**. Hãy xét thêm khả năng tràn số nguyên, giá trị null và trường hợp đơn vị ban đầu không nhất quán. Nếu lịch sử schema đã có `updatedAtMillis` từ v1 trong ví dụ chính, đây là **một giả định độc lập** cho bài tập mở rộng, không tự thay đổi dữ kiện của v1→v3.

## 19. Tài liệu chính thức

- [Android Developers — Migrate your Room database](https://developer.android.com/training/data-storage/room/migrating-db-versions): manual migration, auto migration, schema export, destructive fallback.
- [Android Developers — Test and debug your Room database](https://developer.android.com/training/data-storage/room/testing-db): DAO/migration tests và `MigrationTestHelper`.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): entity, DAO, database và cơ chế truy cập.
- [Android Developers — AutoMigration](https://developer.android.com/reference/androidx/room/AutoMigration): khai báo cặp version và spec.
- [Android Developers — AutoMigrationSpec](https://developer.android.com/reference/androidx/room/migration/AutoMigrationSpec): cấu hình xử lý thay đổi mơ hồ.
- [Android Developers — RenameColumn](https://developer.android.com/reference/androidx/room/RenameColumn): chỉ ra cột đổi tên.
- [Android Developers — Migration](https://developer.android.com/reference/androidx/room/migration/Migration): triển khai migration thủ công.
- [Android Developers — Schema migration testing](https://developer.android.com/reference/androidx/room/testing/MigrationTestHelper): công cụ test migration theo schema version.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): Room làm nguồn sự thật và quản lý pending work.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): đồng bộ nền khi đủ điều kiện.
- [Android Developers — App performance](https://developer.android.com/topic/performance): đo thời gian và tài nguyên trước khi phát hành.

**Tổng kết:** Chọn migration dựa trên **ý nghĩa thay đổi dữ liệu**. Dùng **AutoMigration** khi Room xác định được phép chuyển và các bản ghi cũ không cần diễn giải phức tạp; thêm **`AutoMigrationSpec`** cho rename/delete mơ hồ. Dùng **Manual Migration** khi phải backfill, đổi nullability, chuyển đơn vị, tái cấu trúc quan hệ hoặc thực hiện quy tắc nghiệp vụ trên từng hàng. Giữ schema JSON đã phát hành, kiểm thử **v1→v2, v2→v3, v1→v3 và cài mới**, tuyệt đối không dùng destructive fallback như cách che một đường nâng cấp bị thiếu đối với dữ liệu ghi chú người dùng. Với Room, trạng thái đã lưu và outbox của WorkManager phải sống qua nâng cấp; **ViewModel/Compose** chỉ hiển thị dữ liệu đã chuyển đổi đúng.


