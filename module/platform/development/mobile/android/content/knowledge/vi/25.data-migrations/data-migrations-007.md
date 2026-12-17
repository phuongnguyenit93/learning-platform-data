# Phát hiện migration thiếu thay vì xóa dữ liệu người dùng

## Mục tiêu học tập

Trong chương **Nâng cấp dữ liệu** của lộ trình phát triển Android bằng Kotlin và Jetpack Compose, bài này tập trung vào một nguyên tắc quan trọng của ứng dụng có dữ liệu ngoại tuyến: **nếu thiếu đường nâng cấp schema Room, phải phát hiện và xử lý lỗi an toàn, không tự động xóa database để ứng dụng khởi chạy cho được**.

Sau bài học, bạn có thể:

1. Phân biệt **phiên bản database**, **schema**, **migration**, **đường migration (migration path)** và **dữ liệu thật của người dùng**.
2. Giải thích vì sao `fallbackToDestructiveMigration()` có thể làm mất ghi chú, bản nháp chưa đồng bộ và dữ liệu nghiệp vụ.
3. Thiết kế các bước nâng cấp Room **v1 → v2 → v3**, kể cả khi người học cập nhật trực tiếp từ v1 lên v3 mà không từng cài v2.
4. Đăng ký `Migration` rõ ràng trên `Room.databaseBuilder(...)` và hiểu khi Room không tìm thấy đường nâng cấp.
5. Dùng `exportSchema = true`, lưu lịch sử schema JSON và `MigrationTestHelper` để phát hiện migration bị thiếu **trước khi phát hành**.
6. Kiểm tra cả **cấu trúc schema** lẫn **giá trị dữ liệu thực**, bao gồm ghi chú ngoại tuyến, trường mới có giá trị mặc định và trạng thái chờ đồng bộ.
7. Xử lý tình huống mở database thất bại một cách an toàn: không `clearAllTables()`, không `deleteDatabase()`, không xóa file Room trong nhánh `catch`.
8. Thiết kế danh sách phiên bản cần hỗ trợ, ca kiểm thử nâng cấp/downgrade, và quy trình phát hành Google Play có thể chẩn đoán lỗi.
9. Phân biệt migration thiếu với schema mismatch, file hỏng, sai khóa mã hóa hoặc vấn đề không gian lưu trữ.
10. Thực hành phân tích lỗi nâng cấp, viết migration và kiểm thử không làm mất dữ liệu.

**Tình huống xuyên suốt:** ứng dụng **Sổ tay học tập** có ghi chú do người học tạo bằng Kotlin/Jetpack Compose. Room là nguồn dữ liệu cục bộ; một số ghi chú chưa được gửi lên server vì mất mạng. WorkManager có thể đồng bộ chúng khi thiết bị kết nối trở lại. Người học nâng cấp ứng dụng qua Google Play, và mọi dữ liệu chưa đồng bộ **phải được bảo vệ**.

---

## 1. Vì sao “khởi động lại được” không phải là tiêu chí đủ?

Một ứng dụng thường trải qua nhiều lần phát hành:

- **Bản app A:** Room schema version **1** — lưu ID, tiêu đề và nội dung ghi chú.
- **Bản app B:** Room schema version **2** — thêm thời điểm chỉnh sửa.
- **Bản app C:** Room schema version **3** — thêm trạng thái đồng bộ.

Khi người dùng cập nhật app, **code mới có thể mong đợi schema mới**, nhưng file database trên thiết bị vẫn là schema cũ. Đó là lý do cần migration.

### 1.1. Cùng một app, nhiều trạng thái cài đặt trên thiết bị

| Người dùng | Đã cài những bản nào? | Schema trên thiết bị trước lần cập nhật | App đích |
|---|---|---:|---:|
| Người học A | v1 → v2 → v3 | 2 | 3 |
| Người học B | v1 → bỏ qua v2 → v3 | **1** | 3 |
| Người học C | Mới cài v3 | Chưa có database | 3 |
| Người học D | v2, lâu ngày không mở app → v3 | 2 | 3 |

Không thể chỉ kiểm tra “v2 → v3 chạy được” rồi kết luận mọi người dùng nâng cấp an toàn. Người học B cần đường **1 → 3**; Room có thể thực hiện đường ghép **1 → 2 → 3**, nếu cả hai `Migration` được cung cấp và hợp lệ.

### 1.2. Hậu quả của xóa database

Giả sử trước cập nhật, máy người học B có:

~~~text
Room / notes.db / schema v1

noteId = 42
title  = "Ôn Kotlin"
body   = "Bản nháp chỉ có trên điện thoại"

noteId = 43
title  = "Đọc về ViewModel"
body   = "Đã học, chưa kịp đồng bộ"
~~~

Nếu app dùng `fallbackToDestructiveMigration()` và thiếu đường `1 → 3`, Room có thể **xóa rồi tạo lại các bảng do Room quản lý** để phù hợp schema mới. Màn hình có thể mở thành công nhưng hai ghi chú biến mất. Khi dữ liệu chưa từng lên server, **không có nguồn nào để tải lại**.

**Định nghĩa tiêu chí thành công của bài:** một bản cập nhật chỉ được coi là an toàn khi database mở bằng đúng schema mới **và dữ liệu cần giữ vẫn còn**; không phải đơn giản là “không crash”.

---

## 2. Những khái niệm cốt lõi của Room migration

### 2.1. Database version khác app version

~~~kotlin
@Database(
    entities = [NoteEntity::class],
    version = 3,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
}
~~~

- `version = 3` là **phiên bản schema Room**, không phải `versionCode` của ứng dụng trên Google Play.
- Một bản app mới có thể giữ nguyên Room version nếu không đổi schema.
- Khi schema thay đổi cần migration, phải tăng version schema có chủ đích.
- Tăng version **không tự sinh đủ câu SQL để chuyển dữ liệu** nếu không dùng auto migration phù hợp.

### 2.2. Schema là gì?

**Schema** mô tả cấu trúc dữ liệu: bảng, cột, kiểu dữ liệu, nullability, khóa chính, chỉ mục, khóa ngoại, giá trị mặc định và nhiều yếu tố ràng buộc.

**Dữ liệu** là các hàng bản ghi thật, ví dụ nội dung ghi chú `42` và `43`.

Một migration cần biến đổi schema từ cũ sang mới, đồng thời bảo toàn dữ liệu theo yêu cầu nghiệp vụ.

### 2.3. Migration là gì?

Một `Migration(startVersion, endVersion)` mô tả cách chuyển cấu trúc dữ liệu giữa hai phiên bản Room. Với migration thủ công, ứng dụng cung cấp những thao tác SQL như `ALTER TABLE`, tạo bảng mới, copy dữ liệu, tạo index...

~~~mermaid
flowchart LR
    V1[(Room v1: notes id/title/body)] -->|MIGRATION_1_2| V2[(Room v2: thêm updatedAtMillis)]
    V2 -->|MIGRATION_2_3| V3[(Room v3: thêm syncState)]
    V1 -.->|đường ghép 1 → 2 → 3| V3
~~~

Room cần tìm được một **đường liên tục tới version đích**. Thiếu một cạnh có thể khiến một số máy nâng cấp thất bại, dù máy khác vẫn mở được.

### 2.4. Schema version không phải server revision

Trong ứng dụng ngoại tuyến còn có các version khác:

| Trường | Ví dụ | Mục đích |
|---|---|---|
| `@Database(version = 3)` | 3 | Phiên bản **cấu trúc Room** |
| `localRevision` | 17 | Số lần chỉnh sửa một ghi chú ở thiết bị |
| `serverEtag` / `serverRevision` | `"note-42-r8"` | Phát hiện cập nhật đồng thời trên server |
| App `versionCode` | 205 | Phiên bản gói ứng dụng |

Đừng lấy `localRevision = 17` hoặc server ETag để thay cho database schema version 3. Một database schema v3 có thể chứa hàng nghìn ghi chú, mỗi ghi chú có phiên bản đồng bộ riêng.

---

## 3. Nguyên tắc không dùng destructive fallback để che migration thiếu

### 3.1. Cấu hình nguy hiểm

~~~kotlin
val db = Room.databaseBuilder(
    context.applicationContext,
    NotesDatabase::class.java,
    "notes.db"
)
    .fallbackToDestructiveMigration() // NGUY HIỂM với ghi chú người dùng.
    .build()
~~~

Khi Room không tìm được đường migration từ version hiện có tới version code yêu cầu, lựa chọn này cho phép **tái tạo schema bằng cách loại bỏ dữ liệu cũ của các bảng liên quan** theo cơ chế của Room/phiên bản thư viện. Nó có thể làm app mở được nhưng đánh đổi bằng dữ liệu người học.

**Không bao giờ dùng với database chứa bản nháp chưa đồng bộ mà không có chiến lược bảo toàn đã được chứng minh.**

### 3.2. Cấu hình được khuyến nghị cho sổ tay

~~~kotlin
val db = Room.databaseBuilder(
    context.applicationContext,
    NotesDatabase::class.java,
    "notes.db"
)
    .addMigrations(
        MIGRATION_1_2,
        MIGRATION_2_3
    )
    .build()
~~~

Không thêm fallback destructive. Nếu thiếu migration, Room **thất bại khi mở/nâng cấp database** thay vì âm thầm tạo database mới. Đây là một **fail-closed** an toàn hơn đối với dữ liệu cục bộ.

**Cần phân biệt:** việc mở thất bại không có nghĩa toàn bộ ứng dụng UX đã tốt. Bản phát hành vẫn phải được sửa và có màn hình/trạng thái lỗi thích hợp. Nhưng nó **không tự xóa dữ liệu** như đường fallback destructive.

### 3.3. Những biến thể khác cũng cần kiểm tra

| API/cách làm | Rủi ro |
|---|---|
| `fallbackToDestructiveMigration()` | Cho phép bỏ dữ liệu khi thiếu đường migration |
| `fallbackToDestructiveMigrationOnDowngrade()` | Có thể xóa dữ liệu khi database hiện tại mới hơn code chạy |
| `fallbackToDestructiveMigrationFrom(...)` | Chỉ định một số version được phép destructive; vẫn mất dữ liệu trên các đường được chọn |
| `context.deleteDatabase("notes.db")` trong `catch` | Xóa toàn bộ database để app mở lại |
| `db.clearAllTables()` vì “schema sai” | Xóa dữ liệu ngay cả khi migration có thể sửa |
| Gỡ cài đặt / Xóa dữ liệu ứng dụng để “sửa lỗi” | Có thể xóa ghi chú offline không có backup |

Tên API và signature có thể thay đổi/deprecate giữa các phiên bản Room. **Nguyên tắc bất biến**: không cho phép cơ chế destructive được kích hoạt với dữ liệu quan trọng khi thiếu migration.

### 3.4. Khi nào destructive có thể chấp nhận?

Ví dụ database **cache thuần túy**, không chứa thông tin do người dùng tạo, mọi hàng có thể tải lại chắc chắn từ nguồn đáng tin và có tài liệu quyết định rõ. Ngay cả khi đó, cần tách cache khỏi database chứa bản nháp thật nếu có thể.

Bài này giả định database `notes.db` chứa dữ liệu do người học tạo và trạng thái offline; do đó **không dùng destructive fallback**. Không lấy lý do “chúng ta có server” để xóa: chưa chắc bản nháp trên máy đã đồng bộ lên server.

---

## 4. Mô hình schema mẫu qua ba phiên bản

Ta tạo ví dụ nhất quán về mặt nghiệp vụ:

### 4.1. Room schema v1

~~~sql
CREATE TABLE IF NOT EXISTS notes (
    noteId INTEGER NOT NULL PRIMARY KEY,
    title TEXT NOT NULL,
    body TEXT NOT NULL
);
~~~

V1 lưu thông tin cơ bản. Hai hàng test:

~~~sql
INSERT INTO notes (noteId, title, body)
VALUES (42, 'Ôn Kotlin', 'Bản nháp chưa đồng bộ');

INSERT INTO notes (noteId, title, body)
VALUES (43, 'Room', 'Kiến thức chỉ có trên thiết bị');
~~~

### 4.2. Room schema v2: thêm updatedAtMillis

Yêu cầu mới: lưu thời điểm sửa gần nhất để sắp xếp. Các note cũ **không có thời điểm đáng tin**, vì vậy khi nâng cấp, đặt `0` làm giá trị kỹ thuật “chưa biết thời điểm”.

~~~sql
ALTER TABLE notes
ADD COLUMN updatedAtMillis INTEGER NOT NULL DEFAULT 0;
~~~

**Không hiển thị `0` như ngày 01/01/1970.** Trong giao diện, `0` có thể được hiểu là “Không rõ lần sửa trước”; từ thời điểm app mới thực sự chỉnh sửa, code sẽ lưu timestamp phù hợp.

Vì sao cần `DEFAULT 0`? Các hàng cũ đã tồn tại; thêm cột `NOT NULL` mà không có giá trị mặc định có thể thất bại, vì SQLite không biết điền gì vào hàng cũ.

### 4.3. Room schema v3: thêm syncState

App v3 mới giới thiệu đồng bộ nền. Các ghi chú từ v1/v2 chưa có bằng chứng đã tồn tại trên server. **Không thể tự đánh dấu chúng là SYNCED** chỉ vì app vừa nâng cấp.

Ta chọn trạng thái:

- `LOCAL_ONLY`: có bản cục bộ, cần đi qua luồng tạo/đồng bộ phù hợp.
- `PENDING`: có thay đổi cục bộ đang chờ gửi.
- `SYNCED`: đã có xác nhận từ server theo hợp đồng.
- `CONFLICT`: server có thay đổi đồng thời, cần hòa giải.

Migration thêm cột:

~~~sql
ALTER TABLE notes
ADD COLUMN syncState TEXT NOT NULL DEFAULT 'LOCAL_ONLY';
~~~

**Tại sao chọn `LOCAL_ONLY`?** Đối với note cũ chưa từng đồng bộ, đó là tuyên bố an toàn: dữ liệu tồn tại trên thiết bị, **chưa được xác nhận ở server**. WorkManager sau đó có thể phát hiện và lên kế hoạch gửi qua luồng create/upsert có idempotency/version thích hợp.

### 4.4. Kết quả mong đợi sau v1 → v3

| noteId | title | body | updatedAtMillis | syncState |
|---:|---|---|---:|---|
| 42 | Ôn Kotlin | Bản nháp chưa đồng bộ | 0 | LOCAL_ONLY |
| 43 | Room | Kiến thức chỉ có trên thiết bị | 0 | LOCAL_ONLY |

Không được “nâng cấp thành công” với bảng `notes` trống. Không được gán `SYNCED` cho hai note khi chưa có xác nhận mạng.

---

## 5. Viết Room Entity/DAO và database đích

Các đoạn ví dụ về `Migration` và `MigrationTestHelper` trong bài được viết theo **API Room 2.6.x dùng `SupportSQLiteDatabase`** để thống nhất chữ ký code và test. Các bản Room mới hơn có API migration dựa trên `SQLiteConnection`; hãy sử dụng chữ ký và artifact tương ứng của **phiên bản Room thực trong dự án**, không trộn hai API trong cùng một implementation.

### 5.1. Entity Room v3

~~~kotlin
import androidx.room.ColumnInfo
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey
    val noteId: Long,

    val title: String,
    val body: String,

    @ColumnInfo(defaultValue = "0")
    val updatedAtMillis: Long = 0L,

    @ColumnInfo(defaultValue = "'LOCAL_ONLY'")
    val syncState: String = "LOCAL_ONLY"
)
~~~

**Lưu ý:** chuỗi `"'LOCAL_ONLY'"` có cặp dấu nháy đơn của **giá trị SQL mặc định**, đặt bên trong chuỗi Kotlin. Nếu migration SQL khai báo `DEFAULT 'LOCAL_ONLY'` mà entity lại khai báo một default khác, Room có thể báo schema validation mismatch.

Không thay `syncState` bằng một `Boolean isSynced` nếu ứng dụng cần phân biệt `LOCAL_ONLY`, `PENDING`, `SYNCED` và `CONFLICT`.

### 5.2. DAO

~~~kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {
    @Query("SELECT * FROM notes ORDER BY noteId DESC")
    fun observeNotes(): Flow<List<NoteEntity>>

    @Query(
        "SELECT * FROM notes WHERE noteId = :noteId LIMIT 1"
    )
    suspend fun findById(noteId: Long): NoteEntity?

    @Upsert
    suspend fun upsert(note: NoteEntity)
}
~~~

Room có thể phát `Flow` khi bảng thay đổi. Một migration đang diễn ra khi database mở **trước** khi query cũ chạy; DAO hiện tại mong đợi v3. Không “tự chuyển” dữ liệu bằng cách gọi DAO v3 trước rồi dùng kết quả để suy ra migration cần gì.

### 5.3. Database

~~~kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class],
    version = 3,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
}
~~~

Với một app có thêm bảng tiến độ học, outbox, khóa ngoại... thì metadata `entities` và các migration thực tế sẽ rộng hơn. Ví dụ chỉ có bảng `notes` để người học theo dõi logic an toàn dễ dàng.

---

## 6. Tạo migration thủ công rõ ràng

### 6.1. Migration 1 → 2

~~~kotlin
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

val MIGRATION_1_2 = object : Migration(1, 2) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL(
            """
            ALTER TABLE notes
            ADD COLUMN updatedAtMillis
                INTEGER NOT NULL DEFAULT 0
            """.trimIndent()
        )
    }
}
~~~

### 6.2. Migration 2 → 3

~~~kotlin
val MIGRATION_2_3 = object : Migration(2, 3) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL(
            """
            ALTER TABLE notes
            ADD COLUMN syncState
                TEXT NOT NULL DEFAULT 'LOCAL_ONLY'
            """.trimIndent()
        )
    }
}
~~~

**Đặc điểm:**

- Mỗi bước có điểm bắt đầu và kết thúc chính xác.
- Hai bước chỉ thêm cột, không `DROP TABLE notes`, không xóa hàng.
- `DEFAULT` quyết định giá trị của **các hàng cũ**.
- `syncState` không bị gán giả `SYNCED`.
- Khi nâng cấp, Room quản lý tiến trình migration/validation theo cơ chế của thư viện; không tự chạy `BEGIN TRANSACTION` lồng ghép một cách tùy tiện quanh mọi callback.

### 6.3. Đăng ký mọi cạnh cần thiết

~~~kotlin
import android.content.Context
import androidx.room.Room

fun createNotesDatabase(context: Context): NotesDatabase {
    return Room.databaseBuilder(
        context.applicationContext,
        NotesDatabase::class.java,
        "notes.db"
    )
        .addMigrations(
            MIGRATION_1_2,
            MIGRATION_2_3
        )
        .build()
}
~~~

Nếu file trên máy là v1 và code đích là v3, Room có thể tìm đường `1 → 2 → 3` nhờ hai migration. Không nhất thiết phải viết thêm một migration trực tiếp `MIGRATION_1_3` nếu đường ghép đã đầy đủ và đúng.

### 6.4. Các lựa chọn không tương đương

~~~kotlin
// Sai về mục tiêu bảo toàn dữ liệu:
// .addMigrations(MIGRATION_2_3)
// .fallbackToDestructiveMigration()
~~~

Nếu chỉ đăng ký `MIGRATION_2_3`, người dùng có database v1 **không có đường** để lên v3. Nếu đồng thời bật destructive fallback, bản nháp v1 của họ có thể bị xóa âm thầm.

Chỉ thử trên máy đã từng cài v2 là **test thiếu**.

### 6.5. API mới hơn: đừng trộn SupportSQLiteDatabase và SQLiteConnection

Trong các dòng Room mới, migration có thể có chữ ký `migrate(connection: SQLiteConnection)` thay vì `migrate(db: SupportSQLiteDatabase)`; lệnh SQL dùng API của SQLite connection tương ứng. Quy tắc **version 1→2, 2→3; DEFAULT; đăng ký đường; test dữ liệu; không destructive fallback** không thay đổi.

Khi nâng cấp dependency Room, hãy đọc hướng dẫn migration của **phiên bản đang dùng**, điều chỉnh cả implementation và `room-testing` cùng phiên bản. Không sao chép hai kiểu override vào cùng một `Migration`.

---

## 7. Phát hiện đường migration thiếu từ ma trận phiên bản

### 7.1. Hãy xem các version như một đồ thị

~~~mermaid
flowchart LR
    A[Schema 1] -->|MIGRATION_1_2| B[Schema 2]
    B -->|MIGRATION_2_3| C[Schema 3]
    D[Người dùng cài v1] --> A
    E[Người dùng cài v2] --> B
    F[Cài mới v3] --> C
~~~

Để lên schema v3, ứng dụng cần hỗ trợ:

| Schema cũ | Schema mới | Đường kỳ vọng | Có cần test? |
|---:|---:|---|---|
| 1 | 3 | `1 → 2 → 3` | **Có** |
| 2 | 3 | `2 → 3` | **Có** |
| 3 | 3 | Không migration | Có smoke test mở DB |
| Không tồn tại | 3 | Tạo mới từ entity v3 | Có test cài mới |

Nếu một bản alpha/public trước đây dùng version `0` hoặc một nhánh beta có cấu trúc khác, phải thống kê đúng **schema đã được phát hành tới thiết bị người dùng**, không tự suy từ số thứ tự git commit.

### 7.2. Kiểm tra đường đi trước khi release

Danh sách cần kiểm tra trong review:

~~~text
SUPPORTED_OLD_SCHEMAS = {1, 2}
CURRENT_SCHEMA = 3

1 -> 3 ? PASS: MIGRATION_1_2 + MIGRATION_2_3
2 -> 3 ? PASS: MIGRATION_2_3

MISSING 1 -> 3 ?
  -> Không phát hành đến người đang có schema 1.
  -> Không thêm fallback destructive.
  -> Viết migration và regression test.
~~~

Đây là bảng **mô tả công tác phát hành**, không phải yêu cầu ứng dụng tự đọc lịch sử toàn bộ bản phát hành trong production. Với dự án lớn, CI có thể kiểm tra ma trận theo các schema đã lưu trong repository.

### 7.3. Phân biệt “có Migration object” và “đường hợp lệ”

Một migration khai báo `Migration(1, 3)` nhưng SQL sai vẫn có thể khiến Room từ chối schema kết quả. Ngược lại, có đủ `MIGRATION_1_2` và `MIGRATION_2_3` nhưng quên đăng ký một object trên builder cũng tạo lỗi thiếu đường.

Cần kiểm tra **cả hai lớp**:

1. **Path existence:** từ mỗi version cũ được hỗ trợ phải tới được version mới.
2. **Schema + data correctness:** kết quả của từng path phải hợp lệ và bảo toàn dữ liệu.

---

## 8. Room phản ứng thế nào khi thiếu migration?

### 8.1. Kỳ vọng khi không cho phép destructive fallback

Khi code yêu cầu v3 và database đang v1, nhưng builder chỉ có `MIGRATION_2_3`, Room không tìm được đường `1 → 3`. Khi **database thật sự được mở**, Room có thể ném ngoại lệ dạng `IllegalStateException` mô tả migration cần thiết không được tìm thấy.

**Quan trọng:** `Room.databaseBuilder(...).build()` chủ yếu tạo đối tượng database; **không được coi riêng lệnh build thành một test đã mở DB và chạy migration**. Hãy thực hiện thao tác mở/query phù hợp hoặc dùng `MigrationTestHelper` để kích hoạt đường nâng cấp.

### 8.2. Không “chữa” bằng cách xóa file

~~~kotlin
// TUYỆT ĐỐI KHÔNG LÀM trong luồng app chứa ghi chú thật.
try {
    openNotesDatabase()
} catch (error: IllegalStateException) {
    context.deleteDatabase("notes.db")
    openNotesDatabaseAgain()
}
~~~

Đây là một kiểu **destructive fallback tự viết**. Thông báo “Ứng dụng cần nâng cấp dữ liệu” có thể biến mất, nhưng dữ liệu người học đã bị loại bỏ.

### 8.3. Mẫu xử lý an toàn ở cấp khởi động

~~~text
Ứng dụng bắt đầu
    ↓
Khởi tạo database provider
    ↓
Lần đầu mở DB / chạy truy vấn để kiểm tra mở thành công
    ├── Mở được
    │     └── Truy vấn Room, render màn hình bình thường
    │
    └── Không mở được
          ├── Ghi nhận loại lỗi + schema/app version phù hợp
          ├── Không gọi deleteDatabase/clearAllTables/fallback
          ├── Giữ nguyên file database trên thiết bị
          ├── Hiển thị màn hình lỗi có hướng khắc phục an toàn
          └── Phát hành bản vá migration / hỗ trợ phục hồi dữ liệu
~~~

Đây là **luồng khái niệm**. Không nên catch mọi ngoại lệ như một “missing migration” nếu chưa phân loại; file database hỏng, lỗi quyền hoặc hết bộ nhớ cần chẩn đoán khác.

### 8.4. Thông điệp cho người dùng

Thông điệp rõ ràng:

> **Chưa thể mở sổ tay sau khi cập nhật.** Ứng dụng chưa thực hiện xóa ghi chú. Vui lòng kiểm tra bản cập nhật mới hoặc liên hệ hỗ trợ. **Đừng xóa dữ liệu ứng dụng/gỡ cài đặt** nếu còn bản nháp chỉ có trên thiết bị.

Không hứa **“Dữ liệu chắc chắn không mất”** nếu chưa kiểm chứng tình trạng file. Có thể khẳng định chính sách của app là **không chủ động xóa** và cung cấp quy trình xử lý.

### 8.5. Phân loại lỗi trong telemetry

Nếu có quyền và chính sách riêng tư phù hợp, log:

- Version schema ứng dụng đang yêu cầu (ví dụ 3).
- Version database mà quá trình mở thông báo (ví dụ 1).
- Loại lỗi: `MISSING_MIGRATION_PATH`, `SCHEMA_VALIDATION_FAILURE`, `DATABASE_CORRUPTION` hoặc `UNKNOWN` theo bằng chứng.
- Version code ứng dụng, phiên bản Android/Room và đường nâng cấp cần kiểm tra.
- Không log nội dung ghi chú, token đồng bộ, email hoặc trường dữ liệu nhạy cảm.

**Không dùng câu “mất dữ liệu” để chỉ một ngoại lệ chưa thể mở DB**. Nếu file vẫn còn, một bản vá migration phù hợp có thể mở lại và giữ các hàng cũ.

---

## 9. Xuất và giữ lịch sử schema JSON

### 9.1. Vì sao export schema quan trọng?

Khi app đang ở Room v3, code entity hiện tại không đủ để tái dựng chính xác schema của các bản đã phát hành trước đó. `MigrationTestHelper` cần schema lịch sử để tạo database v1/v2 giống điều người dùng có thể đang giữ.

Bật:

~~~kotlin
@Database(
    entities = [NoteEntity::class],
    version = 3,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
}
~~~

Sau đó cấu hình nơi Room compiler xuất schema JSON và **commit các schema lịch sử** vào source control.

### 9.2. Ví dụ cấu hình KSP với Room 2.6.x

~~~kotlin
// build.gradle.kts của module Android.
// Plugin Android/Kotlin/KSP phải được khai báo sẵn với version tương thích.
ksp {
    arg(
        "room.schemaLocation",
        "$projectDir/schemas"
    )
}
~~~

Cách tham khảo để test nhìn thấy assets schema:

~~~kotlin
android {
    sourceSets {
        getByName("androidTest").assets.srcDir(
            "$projectDir/schemas"
        )
    }
}
~~~

Dependency thường gồm `room-runtime`, `room-compiler` (qua KSP), `room-ktx` nếu dùng API tương ứng và `room-testing` cho instrumentation tests. Các version phải cùng bộ tương thích với dự án.

**Lựa chọn khác:** Room Gradle plugin hỗ trợ cấu hình `schemaDirectory(...)` ở các phiên bản phù hợp. Không cần dùng đồng thời cả cơ chế compiler args cũ và plugin theo cách tạo ra hai thư mục schema khác nhau. Dự án nên chuẩn hóa một cách cấu hình và kiểm tra file JSON thật được tạo.

### 9.3. Tại sao phải giữ schema v1 và v2?

~~~text
schemas/
  com.example.notebook.data.NotesDatabase/
    1.json
    2.json
    3.json
~~~

Đây là **ví dụ đường dẫn** theo tên đầy đủ của database class; package thực tế có thể khác. Mỗi file lịch sử phản ánh schema của bản phát hành tương ứng.

Đừng lấy `3.json`, đổi tên thành `1.json` để “làm test xanh”. Hành vi đó khiến test tạo một database v3 giả đội mác v1, không còn phát hiện lỗi nâng cấp thật.

### 9.4. Schema history là tài sản phục hồi dữ liệu

Một migration v1→v3 không thể viết chính xác nếu không biết v1 có khóa ngoại, index, default hoặc tên cột gì. Bảo tồn schema JSON giúp:

- Tạo fixture nâng cấp giống bản thật.
- Phát hiện Room validation mismatch.
- Kiểm tra direct-jump từ các bản rất cũ.
- Giải thích vì sao một lần đổi tên bảng/cột cần migration phức tạp.
- Phân tích lỗi sau khi bản mới được phát hành.

Không xóa lịch sử schema chỉ để giảm số file trong repository nếu các version đó vẫn có người dùng.

---

## 10. Kiểm thử migration bằng MigrationTestHelper

### 10.1. Mục tiêu kiểm thử

Một test v1→v3 tốt phải xác nhận:

1. Có thể dựng database **v1** từ schema lịch sử.
2. Chèn dữ liệu **trước nâng cấp**.
3. Chạy đúng đường `MIGRATION_1_2 + MIGRATION_2_3`.
4. Room xác minh schema **v3** hợp lệ.
5. Sau nâng cấp, ghi chú cũ **vẫn còn** với title/body đúng.
6. Cột mới nhận default đúng: `updatedAtMillis=0` và `syncState='LOCAL_ONLY'`.
7. Không có lệnh destructive nào đã âm thầm xóa dữ liệu.

### 10.2. Thiết lập test (API Room 2.6.x)

~~~kotlin
import androidx.room.testing.MigrationTestHelper
import androidx.sqlite.db.framework.FrameworkSQLiteOpenHelperFactory
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Rule

private const val TEST_DB_NAME = "notes-migration-test"

class NotesMigrationTest {

    @get:Rule
    val helper = MigrationTestHelper(
        InstrumentationRegistry.getInstrumentation(),
        NotesDatabase::class.java.canonicalName,
        FrameworkSQLiteOpenHelperFactory()
    )

    // Các phương thức @Test đặt tại đây.
}
~~~

Đây là dạng constructor thuộc API `MigrationTestHelper` cho Room dựa trên `SupportSQLiteDatabase`. Khi chuyển lên Room/SQLite driver mới, dùng constructor và migration API được tài liệu của đúng version hỗ trợ, không trộn `SupportSQLiteDatabase` với `SQLiteConnection`.

### 10.3. Test nâng cấp trực tiếp v1 → v3

Thêm phương thức vào lớp `NotesMigrationTest`:

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

@Test
fun migrate1To3_keepsBothNotesAndAddsDefaults() {
    helper.createDatabase(TEST_DB_NAME, 1).apply {
        execSQL(
            """
            INSERT INTO notes (noteId, title, body)
            VALUES (42, 'Ôn Kotlin', 'Bản nháp chưa đồng bộ')
            """.trimIndent()
        )
        execSQL(
            """
            INSERT INTO notes (noteId, title, body)
            VALUES (43, 'Room', 'Kiến thức chỉ có trên thiết bị')
            """.trimIndent()
        )
        close()
    }

    val migrated = helper.runMigrationsAndValidate(
        TEST_DB_NAME,
        3,
        true, // validate dropped tables
        MIGRATION_1_2,
        MIGRATION_2_3
    )

    migrated.query(
        """
        SELECT noteId, title, body, updatedAtMillis, syncState
        FROM notes ORDER BY noteId ASC
        """.trimIndent()
    ).use { cursor ->
        assertEquals(2, cursor.count)

        assertTrue(cursor.moveToFirst())
        assertEquals(42L, cursor.getLong(0))
        assertEquals("Ôn Kotlin", cursor.getString(1))
        assertEquals(
            "Bản nháp chưa đồng bộ",
            cursor.getString(2)
        )
        assertEquals(0L, cursor.getLong(3))
        assertEquals("LOCAL_ONLY", cursor.getString(4))

        assertTrue(cursor.moveToNext())
        assertEquals(43L, cursor.getLong(0))
        assertEquals("Room", cursor.getString(1))
        assertEquals(
            "Kiến thức chỉ có trên thiết bị",
            cursor.getString(2)
        )
        assertEquals(0L, cursor.getLong(3))
        assertEquals("LOCAL_ONLY", cursor.getString(4))
    }

    migrated.close()
}
~~~

**Test quan trọng ở đâu?**

- `runMigrationsAndValidate(...)` kiểm tra schema kết quả có khớp schema Room đã export.
- Các `assertEquals` kiểm tra **dữ liệu của người học**. Chỉ schema validation thôi không đủ để phát hiện một migration đã copy sai body hoặc lọc mất hàng.
- `true` ở tham số thứ ba yêu cầu kiểm tra dropped tables theo API helper cụ thể.
- Tên bảng/cột và SQL khớp với schema lịch sử của ví dụ.

### 10.4. Test v2 → v3 cũng cần riêng

~~~kotlin
@Test
fun migrate2To3_preservesExistingUpdatedAt() {
    helper.createDatabase(TEST_DB_NAME, 2).apply {
        execSQL(
            """
            INSERT INTO notes
                (noteId, title, body, updatedAtMillis)
            VALUES
                (44, 'WorkManager', 'Học tác vụ nền', 123456789)
            """.trimIndent()
        )
        close()
    }

    val migrated = helper.runMigrationsAndValidate(
        TEST_DB_NAME,
        3,
        true,
        MIGRATION_2_3
    )

    migrated.query(
        """
        SELECT title, body, updatedAtMillis, syncState
        FROM notes WHERE noteId = 44
        """.trimIndent()
    ).use { cursor ->
        assertTrue(cursor.moveToFirst())
        assertEquals("WorkManager", cursor.getString(0))
        assertEquals("Học tác vụ nền", cursor.getString(1))
        assertEquals(123456789L, cursor.getLong(2))
        assertEquals("LOCAL_ONLY", cursor.getString(3))
    }

    migrated.close()
}
~~~

V1→v3 và v2→v3 phải là **hai ca độc lập**, mỗi ca dựng database riêng; trong bộ test thật dùng tên DB test riêng/cleanup theo helper, tránh kết quả một ca bị ảnh hưởng bởi ca trước.

### 10.5. Kết quả “pass” cần được hiểu đúng

`MigrationTestHelper` kiểm tra cấu trúc schema và data sample **đã đưa vào test**. Nó không tự biết:

- Mọi ghi chú trong thực tế đều có dữ liệu hợp lệ.
- Trạng thái WorkManager đang chờ có liên hệ với ghi chú cũ.
- Server đã nhận dữ liệu ngoại tuyến.
- Migration có bảo toàn các giá trị Unicode lớn, chuỗi rỗng, timestamp, null hợp lệ hoặc khóa ngoại phức tạp mà test chưa bao phủ.

Vì vậy phải bổ sung **test giá trị biên** và **kịch bản tích hợp**.

---

## 11. Bắt lỗi migration thiếu trong test, không “sửa” bằng fallback

### 11.1. Test âm tính: thiếu một cạnh phải bị phát hiện

Với fixture DB v1, nếu chỉ cung cấp `MIGRATION_2_3` mà đích là v3, kỳ vọng hành vi: **không có đường 1→3**, nên việc nâng cấp phải thất bại.

Đoạn kiểm chứng ý tưởng (loại ngoại lệ cụ thể có thể thay đổi theo version Room/testing):

~~~kotlin
import org.junit.Assert.fail

@Test
fun missingMigrationPath_mustFailInsteadOfDeleting() {
    helper.createDatabase(TEST_DB_NAME, 1).apply {
        execSQL(
            """
            INSERT INTO notes (noteId, title, body)
            VALUES (42, 'Dữ liệu quan trọng', 'Không được xóa')
            """.trimIndent()
        )
        close()
    }

    var failedAsExpected = false
    try {
        helper.runMigrationsAndValidate(
            TEST_DB_NAME,
            3,
            true,
            MIGRATION_2_3 // Cố ý thiếu MIGRATION_1_2
        ).close()
    } catch (error: IllegalStateException) {
        failedAsExpected = true
    }

    if (!failedAsExpected) {
        fail("Missing migration path must be detected")
    }
}
~~~

**Ý nghĩa:** test này kiểm tra việc thiếu migration **được phát hiện**, không được trả một database v3 rỗng để test xanh. Với phiên bản thư viện cụ thể, có thể cần thay loại exception assert bằng loại thật sự được API ném; không catch tất cả rồi tự coi là PASS nếu nguyên nhân lỗi không đúng.

### 11.2. Bước mạnh hơn: chứng minh dữ liệu vẫn tồn tại sau lỗi

Một test bổ sung nên:

1. Tạo v1 và chèn note `42`.
2. Cố mở bằng builder thiếu `MIGRATION_1_2`, xác nhận lỗi **đúng nguyên nhân missing path**.
3. **Không xóa database**.
4. Đóng instance thất bại, mở lại cùng file bằng builder đầy đủ `1→2→3`.
5. Query `noteId=42`, assert body **“Không được xóa”** vẫn còn.

Bước này gần với hành vi phục hồi khi bạn phát hành một **bản vá app** có migration bị quên ở bản trước. Không thực hiện test phá file bằng cách thật sự thêm destructive fallback rồi mới mong dữ liệu vẫn giữ.

### 11.3. Đừng dựa vào exception message tuyệt đối

Room có thể thay đổi câu chữ thông báo giữa version. Test tích hợp nên xác định phạm vi lỗi và loại ngoại lệ phù hợp, tránh assert nguyên văn tiếng Anh dài (dễ thay đổi). Log đủ thông tin để kỹ sư tra cứu, nhưng không biến lỗi runtime thành lý do xóa DB.

### 11.4. Chỉ kiểm thử App mở mới là chưa đủ

Một bản cài mới v3 sẽ tạo ngay schema v3 mà **không đi qua migration**. Vì thế tất cả smoke tests chạy trên emulator vừa `Clear storage` có thể PASS, trong khi người có database v1 khi cập nhật app lại lỗi.

Phải dùng test tạo database cũ có dữ liệu, rồi nâng cấp. Khi chạy manual QA, nâng cấp **trên một app giữ nguyên data** thay vì uninstall/reinstall.

---

## 12. Khi dùng AutoMigration vẫn phải kiểm tra đường và dữ liệu

Room có thể tạo **auto migration** cho một số thay đổi schema khi compiler có đủ schema trước/sau và thay đổi được diễn giải an toàn.

Ví dụ cùng ý tưởng `v2 → v3`, nếu thư viện và schema history hỗ trợ tự suy ra phép thêm cột có default phù hợp, có thể khai báo:

~~~kotlin
// Phương án ALTERNATIVE cho v2 -> v3;
// không đăng ký cùng lúc một manual edge trùng.
@Database(
    entities = [NoteEntity::class],
    version = 3,
    exportSchema = true,
    autoMigrations = [
        AutoMigration(from = 2, to = 3)
    ]
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
}
~~~

Cần import `androidx.room.AutoMigration`. Đây là **phương án thay thế có điều kiện**, không phải yêu cầu thêm vào cùng lớp `NotesDatabase` đã đăng ký manual `MIGRATION_2_3` ở phần 6.

### 12.1. Auto migration không phải phép màu

- Compiler cần schema history đúng và đường đổi cấu trúc có thể giải thích.
- Khi đổi tên/xóa cột/bảng mơ hồ, cần `AutoMigrationSpec` và annotation xác định thay đổi hoặc viết manual migration.
- Auto migration có thể cho schema khớp nhưng **không tự kiểm chứng quy tắc nghiệp vụ** như “ghi chú cũ phải LOCAL_ONLY, không SYNCED” nếu mapping nghiệp vụ khác.
- Vẫn cần test từ mọi version cũ được hỗ trợ và test dữ liệu thực.
- Nếu code v3 dùng một auto migration `2→3` mà không có `1→2`, người dùng v1 vẫn có thể thiếu đường.

### 12.2. Khi nào nên ưu tiên manual migration?

- Thay đổi tên cột hoặc tách/gộp bảng có dữ liệu.
- Chuyển kiểu dữ liệu với phép map đặc thù.
- Chuẩn hóa giá trị cũ; cần xử lý record không hợp lệ.
- Bổ sung bảng outbox để phục vụ đồng bộ offline-first.
- Đổi primary key/foreign key/index hoặc cần thiết kế transaction phức tạp.
- Có yêu cầu backup, audit, conflict resolution hoặc không mất dữ liệu.

Không dùng thủ thuật `DROP TABLE; CREATE TABLE` chỉ để compiler hết báo lỗi nếu data cũ có giá trị.

---

## 13. Migration phức tạp: tạo bảng mới và copy dữ liệu an toàn

Ở schema lớn hơn, `ALTER TABLE ADD COLUMN` không đủ. Ví dụ muốn đổi cấu trúc bảng, thường phải:

1. Tạo bảng mới `notes_new` với schema đích.
2. Copy từng hàng từ `notes` sang `notes_new`, chọn cột và default rõ ràng.
3. Xác minh số bản ghi và giá trị khi khả thi.
4. Chỉ sau khi dữ liệu đã được copy hợp lệ mới loại bảng cũ.
5. Rename bảng mới, tạo lại index/foreign key/triggers tương ứng.
6. Để Room xác minh schema kết quả, test dữ liệu có giá trị biên.

~~~mermaid
flowchart TD
    Old[notes v2 có dữ liệu] --> New[CREATE notes_new]
    New --> Copy[INSERT SELECT + chuyển đổi hợp đồng]
    Copy --> Verify[Kiểm tra đếm hàng, khóa, dữ liệu]
    Verify -->|Hợp lệ| Swap[DROP bảng cũ; RENAME bảng mới]
    Verify -->|Không hợp lệ| Stop[Migration lỗi / rollback; không xuất DB trống]
    Swap --> RoomCheck[Room schema validation]
    RoomCheck -->|Đạt| Done[Mở database v3]
    RoomCheck -->|Không đạt| Stop
~~~

Đây là **sơ đồ khái niệm**, không phải SQL được phép thực hiện ngoài transaction độc lập. Trong implementation thật phải xác định khóa ngoại, thứ tự tạo index, constraint, cách giữ dữ liệu và rollback theo schema mục tiêu.

### 13.1. Đừng chỉ kiểm tra số hàng

Hai bảng đều có 100 note **không chứng minh** body/tiêu đề đúng. Một câu `INSERT SELECT` đảo nhầm cột có thể giữ count=100 nhưng ghi title vào body. Vì vậy assert ít nhất:

- ID/primary key.
- Title/body nội dung Unicode.
- Timestamp thật của hàng v2.
- Giá trị sync state hợp lý.
- Số note và quan hệ khóa ngoại.
- Những record có text dài, dấu tiếng Việt, emoji, trường nullable hợp lệ.

### 13.2. Nếu muốn xóa một cột thật sự?

Phải xem đó là **thay đổi sản phẩm có yêu cầu xóa dữ liệu**, không thể lấy cớ “migration thiếu”. Những trường không còn dùng có thể bị loại bỏ theo kế hoạch riêng, có test xác minh những dữ liệu cần giữ đã được chuyển chỗ an toàn.

---

## 14. Phát hiện schema mismatch khác với thiếu migration

Có những lỗi mở database không xuất phát từ đường migration thiếu.

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| “A migration from 1 to 3 was required but not found” (minh họa) | Thiếu cạnh migration/path | Đăng ký đủ đường và test |
| “Migration didn't properly handle …” (minh họa) | Migration chạy nhưng schema đích sai | So sánh schema JSON, SQL/default/index |
| Schema đổi nhưng không tăng version | Room identity hash mismatch | Tăng schema version và viết migration đúng |
| `SQLiteDatabaseCorruptException`/lỗi I/O | File bị hỏng hoặc storage gặp sự cố | Điều tra, bảo toàn file, chính sách phục hồi |
| Lỗi khóa mã hóa ở DB encrypted | Key/credential không đúng | Xử lý key rotation/backup, không “xóa cho mở được” |
| Database version mới hơn app hiện tại | Downgrade thiếu đường | Chính sách downgrade/rollback rõ |
| Đĩa hết chỗ trong lúc migration | Thiếu dung lượng hoặc transaction không hoàn tất | Giữ DB, yêu cầu giải phóng dung lượng/thử lại an toàn |
| Migration test thiếu `1.json` | Lịch sử schema chưa export/được commit | Phục hồi schema lịch sử đúng, không giả tạo schema |

**Không gộp tất cả thành nhánh `catch (Exception) { deleteDatabase() }`**. Chẩn đoán đúng quyết định cách phục hồi.

### 14.1. Một lỗi thường gặp: thiếu SQL DEFAULT trong entity

Nếu migration thêm:

~~~sql
ALTER TABLE notes
ADD COLUMN syncState TEXT NOT NULL DEFAULT 'LOCAL_ONLY';
~~~

nhưng entity v3 khai báo cột với default khác hoặc không phù hợp:

~~~kotlin
// Dễ dẫn tới schema mismatch khi metadata/default không thống nhất.
val syncState: String = "LOCAL_ONLY"
~~~

`Kotlin default argument` chỉ dùng khi tạo object Kotlin, **không có nghĩa nó tự khai báo SQL DEFAULT tương ứng**. Muốn Room schema có SQL default nhất quán, dùng:

~~~kotlin
@ColumnInfo(defaultValue = "'LOCAL_ONLY'")
val syncState: String = "LOCAL_ONLY"
~~~

Khi thay đổi schema có tồn tại từ các version cũ, kiểm tra schema JSON cả bản cũ và mới thay vì chỉ dựa trên default của Kotlin.

### 14.2. Nhận diện lỗi không cần đọc thêm file ngoài quyền sở hữu

Trong bài thực hành này, mọi thông tin v1/v2/v3 được trình bày trực tiếp. Ở dự án thật, người phụ trách migration sẽ đối chiếu **schema JSON thuộc dự án** và database fixtures được phép truy cập. Một bản phát hành an toàn cần có cơ chế lưu trữ lịch sử schema theo quy trình dự án, không đoán cấu trúc v1 bằng entity hiện tại.

---

## 15. Bảo toàn dữ liệu ngoại tuyến và WorkManager

Migration Room xảy ra trong quá trình mở dữ liệu local, còn WorkManager có thể đồng bộ ghi chú khi có mạng. Hai trách nhiệm độc lập nhưng liên quan chặt:

~~~mermaid
flowchart LR
    Upgrade[App nâng cấp, Room v1 -> v3] --> Notes[(Room notes, giữ nguyên hàng)]
    Notes -->|syncState LOCAL_ONLY| Repo[Repository]
    Repo --> Schedule[WorkManager lên lịch khi phù hợp]
    Schedule --> Worker[Worker gửi từng note]
    Worker --> Api[Server API]
    Api -->|ACK đúng note/version| Repo
    Repo --> Notes
~~~

### 15.1. Migration không được tuyên bố “đã đồng bộ”

Đối với note v1/v2, server chưa chắc có bản tương ứng. Vì vậy `syncState = LOCAL_ONLY` là quyết định bảo thủ. Đừng viết migration:

~~~sql
-- SAI khi không có bằng chứng server đã xác nhận:
ALTER TABLE notes
ADD COLUMN syncState TEXT NOT NULL DEFAULT 'SYNCED';
~~~

Việc đó có thể khiến Worker **bỏ qua mọi ghi chú cũ** và người học tưởng dữ liệu an toàn ở đám mây.

### 15.2. Không enqueue WorkManager trong từng dòng migration

Migration chủ yếu chuyển cấu trúc/lưu trữ dữ liệu. Không nên gọi HTTP hoặc enqueue hàng trăm WorkRequests trực tiếp trong callback `Migration.migrate(...)`:

- Nâng cấp schema cần **kết thúc hoặc rollback nhất quán**.
- Callback migration có thể đang nằm trong transaction và bị ảnh hưởng bởi thời gian thực thi.
- Không nên phụ thuộc mạng để mở database ngoại tuyến.
- WorkManager chỉ nên chạy sau khi database sẵn sàng và repository có thể đọc hàng cũ bằng schema mới.

Sau khi database được mở và ứng dụng thiết lập các worker phù hợp, có thể quét `LOCAL_ONLY`/`PENDING` và xếp lịch đồng bộ **có kiểm soát**.

### 15.3. Nếu Worker đang chờ từ phiên bản cũ?

Thay schema có thể làm code Worker mới khác code Worker cũ. Khi cập nhật ứng dụng:

- Kiểm tra tính tương thích của các input data trong work đã được xếp lịch.
- Worker phải đọc dữ liệu bằng schema đã migration xong.
- Không mặc định hủy toàn bộ work rồi xóa mọi hàng pending.
- Nếu tên Worker class bị đổi, cần chính sách migration/cancel/reschedule công việc thật sự, không phụ thuộc vào đổi tên database.
- Tránh tạo nhiều work trùng; thiết kế unique work/outbox và idempotency.

Thực tế, muốn phục hồi an toàn cần test cả **database upgrade** và **tác vụ pending**. Room migration test riêng không mô phỏng hết trạng thái WorkManager.

### 15.4. Dữ liệu người dùng không phải cache

Trong app Sổ tay:

| Loại dữ liệu | Có thể xóa để tái tạo? |
|---|---|
| Ghi chú chưa gửi server | **Không** |
| Bản nháp editor đã commit Room | **Không** |
| Trạng thái pending/conflict | **Không được tự xóa** |
| Progress/lesson completion chỉ có local | **Không** |
| Gợi ý bài học cache có thể tải lại | Có thể, nếu được thiết kế rõ và tách ranh giới |
| Ảnh thumbnail cache được tái tạo | Có thể, theo chính sách cache |

Đừng bật destructive fallback cho **một database trộn cả notes thật và cache** chỉ vì cache có thể tái tải. Nếu cần, tách dữ liệu cache sang storage khác với retention riêng.

---

## 16. Downgrade và rollback: vấn đề dễ bị bỏ quên

### 16.1. Upgrade không đồng nghĩa downgrade

Đã có đường `1 → 2 → 3` không có nghĩa Room tự có đường `3 → 2`. Một tình huống:

1. Người dùng cài app thử nghiệm yêu cầu Room v3.
2. Họ chuyển về bản app cũ chỉ biết v2.
3. Database trên thiết bị vẫn v3.
4. Code v2 không biết đọc/biến đổi v3 đúng cách.

Khi không có đường downgrade, mở database có thể lỗi. Đừng dùng `fallbackToDestructiveMigrationOnDowngrade()` với ghi chú thật chỉ để app cũ chạy lại.

### 16.2. Chính sách an toàn hơn

- Khi rollback app, cố gắng **giữ code đọc được schema v3** nếu sản phẩm cho phép, hoặc thiết kế migration downgrade thật sự có thể bảo toàn dữ liệu.
- Nếu v3 có cột mới chứa thông tin không thể biểu diễn ở v2, downgrade **có thể không khả thi mà không mất dữ liệu**. Khi đó chặn dùng bản app cũ và hướng dẫn cập nhật app tương thích tốt hơn là xóa database.
- Khi phát hành beta trên cùng package/signature với production, kiểm tra rủi ro schema beta mới hơn production.
- Test restore backup có schema khác version app đang chạy.

### 16.3. Schema version và phát hành theo nhánh

Hai nhánh phát triển không nên cùng phát hành `version = 3` với hai schema khác nhau. Room version chỉ là số; nếu cùng version nhưng cấu trúc khác, app không có đường nâng cấp rõ. Cần một quy trình quản trị version, schema export và review trước khi merge/release.

---

## 17. Chiến lược phát hành có thể phát hiện lỗi trước người dùng

### 17.1. Ma trận CI gợi ý

| Mã | Test | Input | Kết quả phải đạt |
|---|---|---|---|
| MIG-01 | Cài mới v3 | Không có database | Tạo được notes v3 |
| MIG-02 | Nâng cấp v1 → v3 | DB v1 có ID 42, 43 | Hai hàng còn, default đúng |
| MIG-03 | Nâng cấp v2 → v3 | DB v2 có updatedAtMillis khác 0 | Giữ timestamp, thêm syncState |
| MIG-04 | Chỉ đăng ký 2→3 nhưng mở DB v1 | DB v1 | **Phải phát hiện missing path** |
| MIG-05 | Code entity sai SQL default | DB v2 → v3 | Schema validation **fail**, không coi pass |
| MIG-06 | Title/body Unicode và emoji | DB v1 → v3 | Giá trị không đổi |
| MIG-07 | Ghi chú rỗng hợp lệ/chuỗi rất dài | DB v1 → v3 | Không mất hoặc cắt dữ liệu |
| MIG-08 | Nhiều note có ID lớn | DB v1 → v3 | ID/khóa chính không đổi |
| MIG-09 | Note offline-only | DB v1 → v3 | Trở thành `LOCAL_ONLY`, không `SYNCED` giả |
| MIG-10 | App có queued WorkManager | DB cũ + work pending | Work mới còn đọc và gửi được dữ liệu |
| MIG-11 | Rollback về code không tương thích | DB v3 → app v2 | Không destructive; chính sách UX rõ |
| MIG-12 | Thiếu dung lượng khi nâng cấp | DB cũ | Không xóa dữ liệu để chạy lại |
| MIG-13 | Migration bị lỗi giữa chừng | DB cũ | Transaction/rollback theo Room; kiểm tra data |
| MIG-14 | Mở v3 hai lần | DB đã migration | Không chạy lại migration/copy hàng lần nữa |
| MIG-15 | Đổi package/đường database | DB người dùng thật | Không vô tình tạo file trống ở đường mới và bỏ quên file cũ |
| MIG-16 | Không có network | DB v1 → v3 | Migration vẫn chạy offline |
| MIG-17 | Có schema JSON v1/v2/v3 | CI repository | Test helper dựng được đúng DB lịch sử |
| MIG-18 | Lint/code review builder | Source config | Không có destructive fallback trên notes.db |

Các ca như thiếu dung lượng hoặc corruption cần môi trường/fixture an toàn; không cố tạo hỏng database thật trên thiết bị người dùng.

### 17.2. Bảo đảm test dùng dữ liệu thật sự cũ

Đừng chỉ dùng các `NoteEntity` v3 để điền vào database v1. Các cột của v3 **chưa tồn tại** ở v1. Test cần chèn dữ liệu qua SQL đúng schema v1, hoặc dùng một bản app cũ/fixture được sinh từ schema lịch sử.

### 17.3. Staged rollout không thay migration test

Phát hành từng phần trên Google Play có thể giảm phạm vi ảnh hưởng của lỗi nhưng không tự ngăn mất dữ liệu. Nếu đã bật destructive fallback, một tỷ lệ nhỏ người dùng vẫn có thể bị xóa ghi chú trước khi nhóm phát triển nhận phản hồi.

Do đó:

1. Kiểm thử toàn bộ đường upgrade.
2. Giữ bản backup/fixture được phép và dữ liệu test đại diện.
3. Dùng staged rollout như lớp giám sát **sau** test.
4. Theo dõi lỗi migration theo version và database schema nguồn.
5. Nếu phát hiện lỗi, **dừng rollout**, phát hành migration sửa đúng; không hướng dẫn Clear storage.
6. Phân biệt crash khi mở dữ liệu với mất dữ liệu thật; ưu tiên bảo toàn file gốc.

### 17.4. Sau khi phát hành lỗi thiếu migration

Giả sử v3 đã phát hành và một nhóm máy v1 không mở được vì thiếu `MIGRATION_1_2`, nhưng **không** có destructive fallback.

Hành động:

- Giữ dữ liệu trên máy, không bắt người học gỡ app.
- Tạo bản vá có đủ migration path `1→2→3`, tăng app version code theo quy trình phát hành.
- Kiểm thử lại với bản data v1 và v2.
- Phát hành bản sửa và hướng dẫn người học **cập nhật ứng dụng**.
- Nếu cần chẩn đoán, yêu cầu consent và bảo vệ dữ liệu nhạy cảm; không tự upload database riêng tư.
- Không tự ý “khởi tạo lại database sạch” trên lần mở tiếp theo.

Vì file cũ chưa bị xóa, **khả năng phục hồi** thường tốt hơn nhiều so với tình huống destructive fallback đã chạy.

---

## 18. Phân biệt lỗi xảy ra lúc mở database và lỗi khi truy vấn

### 18.1. Khi nào Room chạy migration?

Migration thường được thực hiện khi ứng dụng **mở database** ở version mới, không nhất thiết ngay khi tạo object `RoomDatabase` bằng builder. Màn hình có thể gọi DAO ở lần truy vấn đầu tiên và nhận lỗi mở DB tại đó.

Vì vậy:

- Không coi `databaseBuilder().build()` trả object là bằng chứng migration đã pass.
- Không chỉ test khởi tạo DI container mà bỏ qua truy vấn mở database.
- Không để Compose hiển thị “Danh sách rỗng” khi thực tế repository không mở được DB.
- Phân biệt `Loading`, `Ready(empty)` và `Error(DatabaseUnavailable)`.

### 18.2. UI state cho database chưa mở được

~~~kotlin
sealed interface NotebookUiState {
    data object Loading : NotebookUiState
    data class Ready(
        val notes: List<NoteEntity>
    ) : NotebookUiState

    data class DatabaseUnavailable(
        val reason: String
    ) : NotebookUiState
}
~~~

Trong sản phẩm thực, `reason` không nên là exception thô; có thể dùng enum/mã lỗi an toàn và mapping `stringResource` ở UI.

~~~kotlin
@Composable
fun NotebookDatabaseUnavailable(
    onCheckForUpdate: () -> Unit
) {
    Column {
        Text("Chưa thể mở sổ tay sau khi cập nhật.")
        Text(
            "Ứng dụng chưa chủ động xóa ghi chú. " +
                "Vui lòng cập nhật ứng dụng hoặc liên hệ hỗ trợ."
        )
        Text(
            "Nếu còn ghi chú chưa đồng bộ, " +
                "đừng xóa dữ liệu ứng dụng."
        )
        Button(onClick = onCheckForUpdate) {
            Text("Kiểm tra bản cập nhật")
        }
    }
}
~~~

Ví dụ cần import Compose `Column`, `Text`, `Button`; nút `onCheckForUpdate` là callback do host triển khai. Không tự mở Play Store bằng URL hardcode nếu app có quy định phân phối nội bộ khác.

### 18.3. Không bắt lỗi quá rộng để tiếp tục bằng data rỗng

~~~kotlin
// Không nên: che trạng thái database bị lỗi và làm người dùng nghĩ mất ghi chú.
val notes = try {
    dao.observeNotes()
} catch (error: Exception) {
    flowOf(emptyList())
}
~~~

`observeNotes()` có thể chỉ tạo Flow, còn lỗi query xảy ra **khi collect**; đoạn `try/catch` trên không bảo đảm bắt đúng nơi. Với Flow, dùng `catch` ở repository/ViewModel có xét cancellation, chuyển thành trạng thái lỗi tường minh. Không biến lỗi database thành `Ready(emptyList())`.

---

## 19. Các câu hỏi thiết kế khó hơn

### 19.1. Có nên tự backup database trước migration?

Đối với dữ liệu quan trọng, có thể thiết kế cơ chế backup/phục hồi, nhưng phải xét:

- File Room có thể dùng WAL và các file liên quan; sao chép file `.db` tùy tiện khi transaction đang chạy có thể tạo backup không nhất quán.
- Dữ liệu có thể chứa nội dung riêng tư; backup cần mã hóa/quyền truy cập/retention rõ.
- Migration phải diễn ra trong môi trường có đủ dung lượng.
- Backup không thay việc viết migration đúng và test.
- Không lưu backup ở vị trí công khai hoặc gửi tự động khi không có quyền.

Đừng đưa “copy file notes.db trước khi mở” thành lời giải mặc định nếu chưa có cơ chế snapshot/backup hợp lệ và kiểm thử phục hồi.

### 19.2. Nếu người dùng chưa có note nào thì sao?

Một database v1 rỗng vẫn cần migration để schema đúng. Có thể không có hàng dữ liệu để mất, nhưng **một builder dùng chung với người dùng khác có dữ liệu** không được bật destructive fallback chỉ vì fixture test của bạn trống.

### 19.3. Nếu Room tự tạo DB mới khi đổi tên file?

Nếu bản cũ dùng `"notebook.db"` nhưng bản mới vô tình dùng `"notes.db"`, Room có thể tạo một file mới **không thông qua migration từ file cũ**. UI sẽ thấy không có note, dù file cũ vẫn còn trên disk. Đây là lỗi **thay đường file**, không phải missing path; cần kiểm tra tên DB không đổi hoặc có kế hoạch di chuyển dữ liệu rõ.

### 19.4. Khi chia module hoặc đổi package database class?

Đổi package/class có thể thay đường schema JSON và code generated; **không tự có nghĩa** database file trên máy đổi nếu tên file giữ nguyên. Tuy nhiên, test helper cần được cấu hình với đúng class/schema lịch sử, và DI phải trỏ đúng database.

### 19.5. Khi thêm column NOT NULL và DEFAULT sai?

Nếu `updatedAtMillis` được gán giá trị “thời gian nâng cấp” cho mọi note cũ, người dùng có thể hiểu nhầm rằng mọi note vừa được chỉnh sửa. Giá trị `0` biểu thị **không biết** có thể an toàn hơn; giá trị default phải phản ánh **nghĩa nghiệp vụ**, không chỉ giúp SQL chạy được.

### 19.6. Khi migration mất nhiều thời gian?

Với database lớn, cần tránh làm toàn bộ UI “đóng băng”; Room truy vấn trên luồng phù hợp, startup UX có loading/messaging. Nếu chuyển hàng nghìn/hàng triệu bản ghi, thiết kế SQL có transaction và chỉ mục tối ưu, kiểm thử thời gian, bộ nhớ và dung lượng tạm. **Không** giải quyết chuyện migration chậm bằng xóa dữ liệu.

---

## 20. Bài thực hành: phát hiện migration bị quên

### 20.1. Dữ kiện đề bài

Ứng dụng v1 có bảng:

~~~sql
CREATE TABLE notes (
    noteId INTEGER NOT NULL PRIMARY KEY,
    title TEXT NOT NULL,
    body TEXT NOT NULL
);
~~~

Hai ghi chú trên thiết bị:

| noteId | title | body |
|---:|---|---|
| 42 | Ôn Room | Bản nháp chưa đồng bộ |
| 43 | Kotlin Flow | Chỉ có trên máy này |

Bản v2 thêm:

~~~sql
ALTER TABLE notes
ADD COLUMN updatedAtMillis INTEGER NOT NULL DEFAULT 0;
~~~

Bản v3 thêm:

~~~sql
ALTER TABLE notes
ADD COLUMN syncState TEXT NOT NULL DEFAULT 'LOCAL_ONLY';
~~~

**Lỗi của nhóm phát triển:** builder của v3 đang viết:

~~~kotlin
Room.databaseBuilder(
    context,
    NotesDatabase::class.java,
    "notes.db"
)
    .addMigrations(MIGRATION_2_3)
    .fallbackToDestructiveMigration()
    .build()
~~~

Một người dùng đã nâng từ v2 lên v3 và không gặp vấn đề. Người dùng khác **chưa từng cài v2**, đang có database v1 chứa hai ghi chú.

### 20.2. Yêu cầu

1. Người dùng có schema v1 cần đường migration nào để tới v3?
2. Vì sao bài test chỉ nâng từ v2→v3 không phát hiện lỗi của người dùng v1?
3. Nếu code còn `fallbackToDestructiveMigration()`, nguy cơ với ID 42 và 43 là gì?
4. Hãy viết builder an toàn và hai migration cần đăng ký.
5. Sau nâng cấp, ghi bảng dữ liệu expected của ID 42 và 43: cả hai cột mới có giá trị nào?
6. Nếu WorkManager phải gửi ghi chú cũ lên server, `syncState` có nên mặc định `SYNCED` không? Vì sao?
7. Hãy liệt kê tối thiểu **bốn test** cần thêm trước khi phát hành.
8. Nếu app đã phát hành và nhóm người dùng v1 không mở được database nhưng không có destructive fallback, nên khắc phục thế nào?
9. Khi một phiên bản cũ được cài lại trên database v3, đó là upgrade hay downgrade? Có nên dùng destructive fallback?
10. Vì sao `@ColumnInfo(defaultValue = "0")` và SQL `DEFAULT 0` cần nhất quán?

### 20.3. Đáp án và tự đối chiếu

| Câu | Đáp án |
|---|---|
| 1 | `1 → 2 → 3`; có thể dùng hai migration `MIGRATION_1_2` và `MIGRATION_2_3`. |
| 2 | Máy v2 chỉ cần cạnh 2→3 nên vẫn PASS, che việc thiếu cạnh 1→2. |
| 3 | Có thể khiến Room tái tạo schema và **xóa dữ liệu hai note chưa đồng bộ**. |
| 4 | Đăng ký đủ hai migration trên `addMigrations(...)`, **bỏ fallback destructive**. |
| 5 | ID/title/body giữ nguyên; `updatedAtMillis=0`, `syncState='LOCAL_ONLY'` cho cả hai. |
| 6 | **Không**. Không có xác nhận server; `LOCAL_ONLY` bảo thủ và phù hợp hơn. |
| 7 | Test v1→v3 giữ data; v2→v3 giữ timestamp; schema validation; test missing path bị phát hiện; Unicode; sync pending; cài mới v3. |
| 8 | Giữ nguyên file DB, phát hành bản vá có migration đầy đủ; không hướng dẫn Clear storage/gỡ cài đặt. |
| 9 | **Downgrade**; không dùng destructive fallback với dữ liệu quan trọng, cần chính sách bản cũ/đường downgrade phù hợp. |
| 10 | Vì Kotlin default và SQL schema là hai thứ khác nhau; Room cần xác minh schema đích phù hợp dữ liệu và metadata. |

### 20.4. Builder đáp án

~~~kotlin
val notesDb = Room.databaseBuilder(
    context.applicationContext,
    NotesDatabase::class.java,
    "notes.db"
)
    .addMigrations(
        MIGRATION_1_2,
        MIGRATION_2_3
    )
    .build()
~~~

### 20.5. Bảng expected sau nâng cấp

| noteId | title | body | updatedAtMillis | syncState |
|---:|---|---|---:|---|
| 42 | Ôn Room | Bản nháp chưa đồng bộ | 0 | LOCAL_ONLY |
| 43 | Kotlin Flow | Chỉ có trên máy này | 0 | LOCAL_ONLY |

Hai note **không bị xóa**. Một ứng dụng cho màn hình List thấy danh sách rỗng sau khi v1→v3 sẽ không đạt yêu cầu, ngay cả khi schema validation không ném lỗi.

### 20.6. Bài tập mở rộng: thiếu v2 schema history

Nhóm phát triển còn lưu `1.json` và `3.json` nhưng đã xóa `2.json` khỏi repository. Khi test v2→v3, `MigrationTestHelper` không dựng được schema v2 theo lịch sử.

**Yêu cầu:** có nên đổi tên `3.json` thành `2.json` để test chạy không?

**Đáp án:** **không**. Cần phục hồi `2.json` đúng schema đã phát hành, từ source control/artifact version cũ hoặc quy trình tái dựng có kiểm chứng. Đổi tên `3.json` sẽ che lỗi migration và làm test không đại diện cho người dùng đang giữ DB v2.

### 20.7. Bài tập nâng cao: trạng thái pending

Giả sử từ v2 app đã có một bảng `pending_note_changes` lưu các thao tác chờ gửi, còn v3 chuyển trạng thái vào `notes.syncState`.

- Chỉ thêm cột mặc định `LOCAL_ONLY` có đủ không?
- Có thể `DROP TABLE pending_note_changes` ngay sau khi tạo cột không?

**Đáp án:** chưa đủ. Cần **di chuyển ý nghĩa các thao tác pending** sang cấu trúc mới, giữ thứ tự/revision/idempotency cần thiết trong transaction và kiểm thử từng mutation chưa gửi. Nếu xóa bảng pending trước khi hoàn tất chuyển đổi, có thể mất các thay đổi mới nhất dù bảng `notes` vẫn còn. Một migration an toàn phải xét **dữ liệu nghiệp vụ liên quan**, không chỉ hàng chính.

---

## 21. Checklist nghiệm thu

- [ ] Không dùng destructive fallback cho Room database có dữ liệu người dùng/offline.
- [ ] Không xóa database hoặc bảng ghi chú trong nhánh `catch` chỉ để khởi động lại app.
- [ ] Đã liệt kê các schema version thực sự từng phát hành và còn cần hỗ trợ.
- [ ] Mọi version cũ hỗ trợ đều có đường lên current schema.
- [ ] Không chỉ test lần nâng cấp liền kề; có test **nhảy phiên bản**.
- [ ] Entity, SQL migration và schema JSON thống nhất về cột/kiểu/default/index.
- [ ] `exportSchema = true` và đường xuất schema được cấu hình đúng.
- [ ] Lịch sử `1.json`, `2.json`, `3.json` được giữ, không giả tạo bằng cách đổi tên schema mới.
- [ ] `MigrationTestHelper` dựng DB cũ và chèn dữ liệu **trước** khi nâng cấp.
- [ ] Test vừa chạy schema validation, vừa assert note ID/title/body không mất.
- [ ] Cột mới có giá trị mặc định đúng ý nghĩa nghiệp vụ.
- [ ] Ghi chú cũ chưa xác nhận server không bị đánh dấu `SYNCED`.
- [ ] Room được mở/query thật trong test; không chỉ kiểm tra `build()` trả object.
- [ ] Có test fail khi một cạnh migration bị cố ý bỏ.
- [ ] Có test schema mismatch, dữ liệu Unicode và bản ghi lớn/phức tạp.
- [ ] App có trạng thái lỗi “không thể mở DB” riêng, không giả làm danh sách rỗng.
- [ ] Ghi log lỗi theo version/schema không kèm nội dung ghi chú hay token.
- [ ] WorkManager còn tìm được dữ liệu pending sau nâng cấp; không chạy network bên trong migration.
- [ ] Có chính sách downgrade/rollback, không bật destructive fallback khi trở về app cũ.
- [ ] Đã cân nhắc database file name, schema class/package, auto migration và nguồn dữ liệu backup.
- [ ] Quy trình CI/staged rollout kiểm tra upgrade từ bản cũ, không chỉ cài mới.
- [ ] Nếu lỗi migration lọt production, ưu tiên giữ file và phát hành bản vá thay vì khuyên Clear storage.

**Kết luận:** migration an toàn không chỉ là thêm một câu `ALTER TABLE`. Với ứng dụng Android dùng Room và làm việc ngoại tuyến, cần bảo đảm **đủ đường nâng cấp**, **schema đích được xác minh**, **dữ liệu thật được giữ**, và **trạng thái đồng bộ vẫn đúng**. Khi đường migration thiếu, **phát hiện sớm và thất bại có kiểm soát** giúp còn cơ hội phục hồi; destructive fallback có thể làm ứng dụng trông như đã chạy được nhưng xóa mất dữ liệu không thể tạo lại của người học.

---

## Tài liệu tham khảo chính thức

- [Android Developers — Migrate Room databases](https://developer.android.com/training/data-storage/room/migrating-db-versions)
- [Android Developers — Test Room migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions#test)
- [Android Developers — RoomDatabase.Builder](https://developer.android.com/reference/androidx/room/RoomDatabase.Builder)
- [Android Developers — Migration API](https://developer.android.com/reference/androidx/room/migration/Migration)
- [Android Developers — MigrationTestHelper API](https://developer.android.com/reference/androidx/room/testing/MigrationTestHelper)
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room)
- [Android Developers — Room release notes](https://developer.android.com/jetpack/androidx/releases/room)
- [Android Developers — Room and SQLite on Kotlin Multiplatform](https://developer.android.com/kotlin/multiplatform/room)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first)
- [Android Developers — Data layer architecture](https://developer.android.com/topic/architecture/data-layer)
- [Android Developers — Test your Android app](https://developer.android.com/training/testing)
