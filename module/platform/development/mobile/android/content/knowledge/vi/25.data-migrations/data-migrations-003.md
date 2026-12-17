# Thêm thuộc tính ghi chú mà vẫn giữ dữ liệu cũ

> **Chương:** Nâng cấp dữ liệu  
> **Module:** ANDROID_APPLICATION_DEVELOPMENT — phát triển ứng dụng Android với Kotlin và Jetpack Compose, dùng ViewModel và luồng dữ liệu, lưu trữ bằng Room, đồng bộ offline với WorkManager, kiểm thử trên thiết bị, đo hiệu năng và phát hành Google Play.

Ứng dụng ghi chú đã có người dùng thực tế. Ở phiên bản đầu, mỗi ghi chú chỉ có **ID, tiêu đề, nội dung và thời điểm sửa cuối**. Nhóm sản phẩm muốn thêm nút **Ghim** để ưu tiên các ghi chú quan trọng. Trên thiết bị mới, thay đổi có vẻ rất đơn giản: thêm `val isPinned: Boolean = false` vào `NoteEntity`. Nhưng thiết bị đã cài ứng dụng từ trước đang có một bảng SQLite **chưa có cột `isPinned`**. Nếu chỉ sửa Kotlin class mà không nâng schema và cung cấp đường migration, ứng dụng có thể không mở được database sau khi cập nhật.

Mục tiêu của bài này là **thêm thuộc tính ghi chú mà vẫn bảo toàn dữ liệu cũ**: người đã có ghi chú không phải nhập lại, không mất ID, không mất nội dung, không làm biến mất bản ghi chưa đồng bộ. Ta sẽ thực hiện một thay đổi cụ thể từ **Room database version 1 → version 2**: thêm cột `isPinned INTEGER NOT NULL DEFAULT 0`. Sau đó kiểm tra bằng dữ liệu của phiên bản cũ, cập nhật ViewModel/Jetpack Compose và xem xét ảnh hưởng khi Room đồng bộ qua WorkManager.

> **Phạm vi ví dụ:** Đây là một dự án ghi chú giả định dành cho học tập. Các số phiên bản `1` và `2` là **schema version của database**, không phải `versionCode` của APK hay số phiên bản Room. Mã migration chính được viết theo **AndroidX Room 2.7/2.8 với `SQLiteConnection`**; API của Room 2.x cũ hơn và Room 3.x có chữ ký khác, được tách riêng để tránh trộn các phiên bản trong cùng một đoạn code. Không sao chép các biến thể thay thế thành nhiều định nghĩa `MIGRATION_1_2` trong cùng project.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao nâng `@Database(version = ...)` và thêm thuộc tính trong entity **chưa đủ** để bảo vệ database đã tồn tại.
2. Xác định chính xác schema trước/sau khi thêm cột, và chọn `NOT NULL DEFAULT 0` cho ghi chú cũ.
3. Viết `Migration(1, 2)` với câu SQL `ALTER TABLE ... ADD COLUMN`, đăng ký vào `Room.databaseBuilder` và xác minh schema Room.
4. Phân biệt `val isPinned: Boolean = false` (mặc định **ở Kotlin**) với `@ColumnInfo(defaultValue = "0")` và `DEFAULT 0` (mặc định **ở SQLite**).
5. Phân biệt một database được **tạo mới ở version 2** với database **được nâng cấp từ version 1**.
6. Dùng `MigrationTestHelper` tạo database version 1, chèn bản ghi thật rồi kiểm tra cột mới lẫn **ID, tiêu đề, nội dung và thời gian cũ**.
7. Đánh giá khả năng dùng **AutoMigration** và nguy cơ mất dữ liệu của `fallbackToDestructiveMigration()`.
8. Nối thuộc tính mới qua DAO → repository → ViewModel → Jetpack Compose mà không đặt câu SQL trong composable.
9. Kiểm tra ảnh hưởng tới WorkManager, dữ liệu pending offline và hợp đồng đồng bộ server.

## 1. Một thay đổi giao diện thực chất là thay đổi dữ liệu

Giả sử người dùng đã có hai ghi chú trong ứng dụng cũ:

| `id` | `title` | `content` | `updatedAtMillis` |
| ---: | --- | --- | ---: |
| 7 | Kế hoạch Kotlin | Ôn coroutine và Flow | 1765500000000 |
| 12 | Kiểm thử Android | Test Room khi nâng cấp | 1765586400000 |

Đây là dữ liệu mẫu phục vụ kiểm thử, không phải dữ liệu thực của người dùng. Với `isPinned` chưa tồn tại ở version 1, **không có giá trị Boolean nào để đọc** từ bảng.

Yêu cầu nghiệp vụ ở version 2:

- **Mọi bản ghi cũ vẫn còn** với `id`, `title`, `content`, `updatedAtMillis` không bị thay đổi.
- Mọi bản ghi cũ có `isPinned = false`, tức SQLite lưu **`0`**.
- Người dùng tạo/sửa ghi chú mới có thể chọn `isPinned = true`, SQLite lưu **`1`**.
- Có thể lọc ghi chú đã ghim và chưa ghim bằng DAO/Flow.
- Khi mất mạng, các ghi chú cũ và trạng thái đang chờ đồng bộ **không bị xóa** chỉ vì app cập nhật.

### Minh họa tiến trình phiên bản

```mermaid
flowchart TD
    A["Ứng dụng cũ: Room schema v1"] --> B["SQLite notes: id, title, content, updatedAtMillis"]
    B --> C["Người dùng cập nhật ứng dụng"]
    C --> D["Room mở DB: v1 → v2"]
    D --> E["Migration: ADD COLUMN isPinned DEFAULT 0 NOT NULL"]
    E --> F["SQLite notes: dữ liệu cũ + cột mới"]
    F --> G["DAO / Repository Flow"]
    G --> H["ViewModel StateFlow"]
    H --> I["Compose: nút Ghim"]
```

**Tính tương thích dữ liệu không chỉ là app “không crash”.** Một migration có thể chạy xong nhưng làm mất ghi chú, đổi ID hoặc gán mọi ghi chú thành đã ghim. Do đó cần kiểm tra **schema và nội dung** bằng các assertion cụ thể.

## 2. Phân biệt version của database, entity và APK

Một ứng dụng Android có nhiều loại phiên bản:

| Khái niệm | Ví dụ | Dùng để làm gì? |
| --- | --- | --- |
| Room database version | `@Database(version = 1)` → `2` | Room quyết định khi nào phải chạy migration schema của SQLite. |
| Phiên bản ứng dụng | `versionCode`/`versionName` trong Gradle | Android/Google Play xác định phiên bản APK/AAB và đường nâng cấp ứng dụng. |
| Phiên bản thư viện Room | AndroidX Room 2.8.x, 3.x... | Quy định API lập trình, chữ ký migration, driver và công cụ hỗ trợ. |
| Phiên bản API đồng bộ | `/v1/notes`, revision ghi chú trên server | Quy định dữ liệu và cách client nói chuyện với backend, **không tự động trùng** version database. |

Khi `@Database(version = 2)` được mở trên thiết bị có database `user_version = 1`, Room tìm đường migration từ **1 → 2**. Nếu không có đường hợp lệ và không bật fallback, app sẽ thất bại khi mở database, thay vì tự đoán cách đổi cấu trúc.

Nếu thiết bị **chưa từng cài ứng dụng**, Room tạo thẳng schema version 2. Nó **không chạy migration 1 → 2** cho database chưa tồn tại. Vì vậy **hai đường đi cần được test**:

1. **Fresh install:** Room tạo bảng version 2 đúng từ entity mới.
2. **Upgrade:** Room chuyển bảng version 1 có dữ liệu thật sang version 2.

Một migration chạy tốt trên fresh install là kết luận sai: nó có thể chưa từng được thực thi.

## 3. Schema version 1: dữ liệu trước khi thêm isPinned

Đây là khai báo entity của **bản ứng dụng cũ**, chỉ dùng để giải thích schema ban đầu, **không giữ cùng tên class v1 và v2 trong source set production**.

```kotlin
// Bản schema V1 (để đối chiếu, không để cạnh Entity V2 trong app mới).
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey(autoGenerate = true)
    val id: Long = 0L,
    val title: String,
    val content: String,
    val updatedAtMillis: Long
)
```

Database cũ:

```kotlin
// Chỉ mô tả code phiên bản cũ.
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
}
```

Một schema SQL tương ứng về mặt ý nghĩa có các cột:

```sql
CREATE TABLE notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    updatedAtMillis INTEGER NOT NULL
);
```

Đây là câu SQL minh họa dễ đọc; **schema chính xác của Room** (kể cả tên bảng/cột, affinity, primary key, index, default, identity hash) phải dựa trên file schema JSON **được Room sinh từ project version 1**, không tự suy từ một câu SQL viết tay. Khi kiểm thử migration, `MigrationTestHelper` sử dụng schema version 1 đã export để tạo đúng database cũ.

Dữ liệu đang tồn tại ở version 1 có thể chứa hàng trăm bản ghi và ID khác nhau. Nếu ứng dụng offline-first, còn có thể có các bảng `pending_operations`, `sync_metadata` hoặc những thay đổi chưa đồng bộ. Thêm `isPinned` vào `notes` **không được tùy tiện xóa các bảng đó**.

### Nhận diện thay đổi schema

Version 1 không có cột `isPinned`. Version 2 muốn cột:

```sql
isPinned INTEGER NOT NULL DEFAULT 0
```

Ở SQLite, Boolean thường được biểu diễn bằng số nguyên: `0` tương ứng `false`, `1` tương ứng `true` theo mapping của Room. Ta chọn `NOT NULL` vì một ghi chú phải có trạng thái ghim rõ ràng, và `DEFAULT 0` vì mọi hàng cũ chưa từng có khái niệm “ghim”.

**Nếu không chọn default:** trên bảng đã có dữ liệu, `ALTER TABLE ... ADD COLUMN isPinned INTEGER NOT NULL` có thể thất bại do SQLite không có giá trị để điền cho các hàng hiện hữu. Default là quyết định nghiệp vụ: nếu sản phẩm muốn ghi chú cũ đều được ghim, phải chọn chính sách khác có lý do rõ ràng; không tự đặt `1` chỉ để SQL chạy.

## 4. Entity version 2: khai báo mặc định ở cả hai tầng

Trong bản ứng dụng **mới**, ta sửa `NoteEntity` thay cho class version 1:

```kotlin
// data/local/NoteEntity.kt — code production sau nâng cấp.
import androidx.room.ColumnInfo
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey(autoGenerate = true)
    val id: Long = 0L,
    val title: String,
    val content: String,
    val updatedAtMillis: Long,
    @ColumnInfo(defaultValue = "0")
    val isPinned: Boolean = false
)
```

Ý nghĩa của hai lần “mặc định”:

| Khai báo | Thời điểm áp dụng | Có đủ để chuyển dữ liệu v1 không? |
| --- | --- | --- |
| `val isPinned: Boolean = false` | Khi mã Kotlin tạo `NoteEntity(...)` nhưng bỏ đối số `isPinned`. | **Không**. SQLite cũ không tự có cột mới vì default Kotlin. |
| `@ColumnInfo(defaultValue = "0")` | Room nhận biết **default của cột trong schema** khi sinh và kiểm tra database. | **Không tự thay đổi** bảng đang lưu nếu không có đường migration. |
| `ALTER TABLE notes ADD COLUMN isPinned INTEGER NOT NULL DEFAULT 0` | Trong migration 1 → 2 trên database đã tồn tại. | **Có**: thêm cột và tạo giá trị mặc định cho các hàng cũ, nếu schema phù hợp. |

`@ColumnInfo(defaultValue = "0")` phải phản ánh câu SQL `DEFAULT 0` mà migration tạo. Nếu quên annotation trong entity nhưng migration đã tạo `DEFAULT 0`, Room có thể báo **schema mismatch**: schema runtime có default trong khi schema mà Room kỳ vọng không có. Ngược lại, nếu entity khai báo default 0 nhưng SQL chỉ thêm cột kiểu khác, kiểm tra schema cũng có thể không khớp.

**Kotlin default không phải SQL default** là kết luận cốt lõi của bài. Giống vậy, default ở tầng API server (nếu client bỏ `isPinned`) là quy tắc thứ ba, phải được đồng bộ bằng contract riêng.

### Quyết định kiểu dữ liệu và nullable

Tại sao không chọn `Boolean? = null`? Nếu giao diện chỉ có hai trạng thái **Đã ghim/Chưa ghim**, giá trị `null` không có ý nghĩa nghiệp vụ, sẽ khiến repository và Compose phải xử lý thêm một trạng thái không cần thiết. Chọn `Boolean` không nullable cùng default `false` đơn giản hơn.

Nếu một ứng dụng khác cần ba trạng thái **Có/Không/Chưa xác định**, nullable có thể hợp lệ. Khi đó migration và hợp đồng API phải mô tả rõ `NULL` nghĩa gì, không chỉ thay `Boolean?` để tránh viết default.

## 5. Migration thủ công từ version 1 sang version 2

Với thay đổi thêm một cột, có thể viết migration SQL rõ ràng để người học thấy chính xác điều xảy ra trong database.

### 5.1. Room 2.7/2.8 với SQLiteConnection (ví dụ chính)

Đoạn này sử dụng **AndroidX Room 2.x có hỗ trợ driver `SQLiteConnection`** và `androidx.sqlite.execSQL`. Nó phù hợp với builder được cấu hình `setDriver(...)` ở mục 6.

```kotlin
// data/local/NotesMigrations.kt
import androidx.room.migration.Migration
import androidx.sqlite.SQLiteConnection
import androidx.sqlite.execSQL

val MIGRATION_1_2 = object : Migration(1, 2) {
    override fun migrate(connection: SQLiteConnection) {
        connection.execSQL(
            "ALTER TABLE notes " +
                "ADD COLUMN isPinned INTEGER NOT NULL DEFAULT 0"
        )
    }
}
```

Trong API này, `Migration(1, 2)` nhận đường nâng version từ 1 lên 2. `ALTER TABLE` **giữ nguyên bảng và hàng đang có**, thêm cột mới cho mỗi hàng. Giá trị SQL `0` được dùng cho dữ liệu cũ; những hàng mới do DAO ghi sẽ lưu đúng giá trị Boolean tương ứng.

**Không được gọi DAO ở trong migration.** Generated DAO dành cho schema hiện hành và có thể phụ thuộc cột chưa tạo. Migration thao tác ở mức SQL/SQLite connection; Room chạy migration theo cơ chế transaction của chính nó, sau đó xác minh schema mở database.

Tài liệu Room hiện nay có nhiều nhánh API (Room 2.x và Room 3.x); kiểm tra **đúng thư viện/driver đã khai báo trong Gradle** trước khi chép ví dụ. Không dùng `suspend override` của Room 3.x vào class Room 2.x này.

### 5.2. Nếu dự án đang dùng Room 2.x kiểu SupportSQLiteDatabase

Trong một số project Android cũ hơn, builder không dùng `setDriver` mà dùng SQLite OpenHelper. Chữ ký legacy là:

```kotlin
// Phương án cho Room 2.x legacy, KHÔNG khai báo trùng với mục 5.1.
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

val MIGRATION_1_2 = object : Migration(1, 2) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL(
            "ALTER TABLE notes " +
                "ADD COLUMN isPinned INTEGER NOT NULL DEFAULT 0"
        )
    }
}
```

Chỉ chọn **một** implementation theo cấu hình Room/driver. Trên Room 2.x khi builder có `setDriver`, version `migrate(SQLiteConnection)` mới là callback được gọi; nếu chỉ override callback legacy trong lúc dùng driver mới, migration có thể không chạy như bạn dự kiến.

### 5.3. Room 3.x có API migration suspend khác

Với Room 3.x và SQLite async, migration có thể có dạng **suspend**:

```kotlin
// Phương án minh họa cho Room 3.x, không trộn import với Room 2.x.
import androidx.room3.migration.Migration
import androidx.sqlite.SQLiteConnection
import androidx.sqlite.async.executeSQL

val MIGRATION_1_2 = object : Migration(1, 2) {
    override suspend fun migrate(connection: SQLiteConnection) {
        connection.executeSQL(
            "ALTER TABLE notes " +
                "ADD COLUMN isPinned INTEGER NOT NULL DEFAULT 0"
        )
    }
}
```

Room 3.x sử dụng artifact và package riêng (`androidx.room3`), đồng thời cách tạo database/testing cũng có khác biệt. Ví dụ chính trong bài **chọn Room 2.7/2.8**, nên đừng copy đoạn Room 3.x vào dự án Room 2.x rồi sửa qua sửa lại cho hết lỗi import. Tham khảo hướng dẫn **Migrate from Room 2.x to Room 3.0** của Android Developers nếu nhóm đang nâng cấp cả thư viện.

### 5.4. Migration không phải phép “xóa rồi tạo lại”

Không làm:

```sql
-- SAI với yêu cầu giữ dữ liệu:
DROP TABLE notes;
CREATE TABLE notes (... isPinned ...);
```

Cách này khiến các hàng cũ biến mất nếu không có quy trình di chuyển dữ liệu an toàn. Với trường hợp thay đổi phức tạp (đổi khóa chính, chia bảng, thay kiểu không được SQLite hỗ trợ trực tiếp), có thể dùng **tạo bảng mới → copy có chuyển đổi dữ liệu → xác minh → đổi tên/khôi phục index/foreign key** trong migration có transaction, nhưng phải thiết kế và test riêng; không dùng `DROP TABLE` tùy tiện khi dữ liệu người dùng cần bảo vệ.

## 6. Đăng ký migration khi xây dựng Room database

Cập nhật database version từ 1 lên 2:

```kotlin
// data/local/NotesDatabase.kt — code production v2.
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

Tại composition root (Application/container/DI module), tạo database **một lần**:

```kotlin
// data/local/NotesDatabaseFactory.kt — ví dụ Room 2.x driver API.
import android.content.Context
import androidx.room.Room
import androidx.sqlite.driver.AndroidSQLiteDriver

fun buildNotesDatabase(context: Context): NotesDatabase =
    Room.databaseBuilder<NotesDatabase>(
        context.applicationContext,
        "notes.db"
    )
        .setDriver(AndroidSQLiteDriver())
        .addMigrations(MIGRATION_1_2)
        .build()
```

`setDriver(AndroidSQLiteDriver())` thống nhất với chữ ký `migrate(connection: SQLiteConnection)` ở mục 5.1. Nếu đang dùng Room 2.x legacy với builder dùng `SupportSQLiteOpenHelper`, chọn **một factory tương ứng** với migration legacy ở mục 5.2; không trộn hai cấu hình.

**Chú ý:** `.build()` không có nghĩa migration đã chắc chắn chạy. Room thường mở và xác minh database khi có thao tác đầu tiên cần kết nối; lỗi có thể xuất hiện lúc DAO bắt đầu truy vấn. Trước phát hành, phải chạy kiểm thử migration và mở database theo luồng dùng thật.

### Ba điều bắt buộc khi phát hành v2

1. **Version mới:** `@Database(version = 2)`.
2. **Schema mới:** entity có `@ColumnInfo(defaultValue = "0") val isPinned: Boolean = false`.
3. **Đường migration:** builder có `.addMigrations(MIGRATION_1_2)` (hoặc AutoMigration tương đương), không phải `fallbackToDestructiveMigration()` thay thế.

Nếu chỉ làm một hoặc hai trong ba, có thể dẫn tới lỗi mở database, schema mismatch hoặc dữ liệu không được nâng cấp.

### Vì sao không mở Room database ở composable?

Compose có thể recomposition nhiều lần; tạo database mới trong mỗi lần vẽ là sai trách nhiệm và tốn tài nguyên. Tạo database/repository qua DI container có vòng đời phù hợp, ViewModel chỉ nhận repository, UI thu thập `StateFlow`. Khi schema thay đổi, UI không nên trực tiếp biết `ALTER TABLE` hay số version của SQLite.

## 7. Dùng AutoMigration được không?

Room hỗ trợ **automatic migration** cho nhiều thay đổi schema đơn giản. Với cột mới có default phù hợp, có thể xem xét dùng `@AutoMigration(from = 1, to = 2)` thay cho câu SQL viết tay.

Ví dụ **phương án thay thế** cho `@Database` của mục 6:

```kotlin
// Chỉ áp dụng khi lịch sử schema v1 đã được export đúng.
import androidx.room.AutoMigration
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class],
    version = 2,
    exportSchema = true,
    autoMigrations = [
        AutoMigration(from = 1, to = 2)
    ]
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
}
```

Trong trường hợp này, Room sinh migration dựa trên **hai file schema v1/v2**; bạn không tự viết `MIGRATION_1_2` cùng đường đi như ở mục 5. Nếu project đã đăng ký manual migration với cùng cặp version, Room ưu tiên đường **manual** trong trường hợp chúng trùng nhau.

| Tiêu chí | Manual migration | AutoMigration |
| --- | --- | --- |
| Ai quyết định câu SQL? | Bạn viết tường minh. | Room sinh từ khác biệt schema. |
| Phù hợp | Cần backfill, copy/chuyển kiểu, điều kiện nghiệp vụ, custom SQL. | Các thay đổi schema đơn giản Room xác định được. |
| Yêu cầu lịch sử schema | Rất nên export để validate/test. | **Bắt buộc** có schema lịch sử để Room so sánh và tạo migration. |
| Khi đổi tên/xóa bảng/cột | Cần viết cách chuyển rõ ràng. | Có thể cần `AutoMigrationSpec` với annotation `@RenameColumn`/`@DeleteColumn` v.v. |
| Kiểm thử dữ liệu | **Bắt buộc nên làm.** | **Vẫn bắt buộc nên làm.** |

Nếu bản version 1 chưa từng xuất file schema JSON mà chỉ còn một bản ghi chép SQL gần giống, **đừng tự dựng file schema JSON “giống giống” rồi coi là nguồn chính thức**. Cần khôi phục lịch sử schema bằng bản mã/source đúng version cũ, build với cấu hình export phù hợp và xác minh kết quả trước khi bật auto migration.

Một thay đổi có thể tự sinh migration nhưng vẫn **không đáp ứng nghiệp vụ**: Room không tự biết rằng bản ghi cũ phải được ghim theo loại dữ liệu, hoặc một trường mặc định phải được suy từ metadata cũ. Khi có quy tắc backfill phức tạp, viết manual migration và test từng nhánh.

### Nếu migration đã chạy, app còn phải bảo đảm điều gì?

Auto hay manual đều phải giữ đúng:

- Bảng `notes` còn đủ hàng, ID và nội dung.
- Schema v2 có cột `isPinned` với affinity/NULL/default đúng.
- Các bảng khác, chỉ mục, khóa ngoại và dữ liệu pending liên quan **không bị mất**.
- Cài mới và nâng cấp đều hoạt động; DAO/Room Flow đọc được cột mới.
- Hợp đồng đồng bộ server được cập nhật tương thích hoặc có chiến lược chuyển tiếp.

## 8. Xuất schema JSON và lưu lịch sử bằng version control

Room có thể xuất schema thành JSON theo mỗi database version khi bật `exportSchema = true`. File schema JSON là **tài liệu cấu trúc database ở thời điểm build** và được `MigrationTestHelper` sử dụng để tạo đúng database cũ phục vụ test.

Ví dụ cây file kỳ vọng trong dự án (tên thư mục theo cấu hình):

```text
app/
├── schemas/
│   └── <package>.NotesDatabase/
│       ├── 1.json   ← schema v1 từ bản code v1 thật
│       └── 2.json   ← schema v2 sau khi thêm isPinned
└── src/
    ├── main/
    │   └── java/.../NotesDatabase.kt
    └── androidTest/
        └── java/.../NotesMigrationTest.kt
```

Đây là sơ đồ ví dụ, không phải yêu cầu tạo thêm file ở bài học này. Mã package/thư mục thực tế phụ thuộc namespace/Room configuration.

### Ví dụ Gradle Kotlin DSL với Room 2.x plugin

Trong module đang dùng plugin tương thích:

```kotlin
// build.gradle.kts — đoạn cấu hình, không phải file hoàn chỉnh.
plugins {
    id("androidx.room")
}

room {
    schemaDirectory("$projectDir/schemas")
}
```

Plugin/processor Room, Kotlin, AGP, KSP/KAPT và phiên bản đang cài phải tương thích. `room.schemaDirectory` thay đổi tùy thế hệ Room; với dự án sử dụng cấu hình KSP option thủ công, cũng cần khai báo nơi xuất schema làm input/output phù hợp cho Gradle. Với Room 3.x, tên plugin/extension và cách testing có thể khác (`androidx.room3`). Không lấy đoạn Gradle 2.x bên trên rồi kết luận mọi project 3.x đều phải cấu hình y hệt.

**Trước khi thay đổi entity** trong quy trình phát triển thật:

1. Kiểm tra schema JSON của version 1 đã được export từ một build hợp lệ và lưu trong version control.
2. Thay entity/database sang version 2, thêm migration hoặc AutoMigration phù hợp.
3. Build bằng cấu hình đúng để sinh version 2 schema.
4. So sánh khác biệt: kỳ vọng chỉ thêm cột `isPinned` vào bảng `notes`, không mất các cột hay index khác.
5. Giữ cả `1.json` và `2.json` trong repo. **Đừng thay `1.json` bằng schema version 2** hoặc xóa lịch sử để làm test “xanh”.

Đối với database thật, các thông tin như index, foreign keys, default, primary key và view cũng là một phần schema. Kiểm tra `isPinned` bằng cách nhìn một dòng SQL riêng là cần nhưng chưa đủ; schema validation của Room còn kiểm tra các chi tiết cấu trúc khác.

## 9. Test migration bằng dữ liệu thật của phiên bản 1

Một test migration đúng phải **tạo DB ở schema v1 trước**, chèn dữ liệu theo v1, đóng kết nối, chạy đường 1→2, rồi **kiểm tra giá trị từng bản ghi** sau nâng cấp.

Không dùng `Room.inMemoryDatabaseBuilder` tạo thẳng schema v2 rồi đọc bằng DAO v2 để suy ra migration thành công; test đó chưa hề có một database v1.

### 9.1. Test bằng MigrationTestHelper của Room 2.8

Đoạn sau minh họa **instrumentation test** của AndroidX Room 2.x hiện đại với SQLite driver. Nó sử dụng cùng `MIGRATION_1_2` ở mục 5.1 và `NotesDatabase` v2 ở mục 6. Dự án cần `androidx.room:room-testing`, JUnit4, AndroidX Test runner, SQLite driver, schema export có **1.json** và **2.json** được đưa vào assets của test theo cấu hình Room plugin hoặc Gradle.

```kotlin
// androidTest/.../NotesMigrationTest.kt
import androidx.room.testing.MigrationTestHelper
import androidx.sqlite.driver.AndroidSQLiteDriver
import androidx.sqlite.execSQL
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
    private val instrumentation =
        InstrumentationRegistry.getInstrumentation()

    @get:Rule
    val helper = MigrationTestHelper(
        instrumentation = instrumentation,
        file = instrumentation.targetContext
            .getDatabasePath("notes-migration-test.db"),
        driver = AndroidSQLiteDriver(),
        databaseClass = NotesDatabase::class
    )

    @Test
    fun migrate1To2_preservesOldNotesAndDefaultsToFalse() {
        // Tạo DB THỰC SỰ từ schema được export ở version 1.
        val oldDb = helper.createDatabase(1)

        oldDb.execSQL(
            "INSERT INTO notes " +
                "(id, title, content, updatedAtMillis) " +
                "VALUES (7, 'Ke hoach Kotlin', " +
                "'Coroutines va Flow', 1765500000000)"
        )
        oldDb.execSQL(
            "INSERT INTO notes " +
                "(id, title, content, updatedAtMillis) " +
                "VALUES (12, 'Kiem thu Android', " +
                "'Test Room migration', 1765586400000)"
        )
        oldDb.close()

        // Room chạy migration, đồng thời kiểm tra schema v2.
        val newDb = helper.runMigrationsAndValidate(
            version = 2,
            migrations = listOf(MIGRATION_1_2)
        )

        newDb.prepare(
            "SELECT id, title, content, updatedAtMillis, isPinned " +
                "FROM notes ORDER BY id"
        ).use { statement ->
            assertTrue(statement.step())
            assertEquals(7L, statement.getLong(0))
            assertEquals("Ke hoach Kotlin", statement.getText(1))
            assertEquals("Coroutines va Flow", statement.getText(2))
            assertEquals(1765500000000L, statement.getLong(3))
            assertEquals(0L, statement.getLong(4))

            assertTrue(statement.step())
            assertEquals(12L, statement.getLong(0))
            assertEquals("Kiem thu Android", statement.getText(1))
            assertEquals("Test Room migration", statement.getText(2))
            assertEquals(1765586400000L, statement.getLong(3))
            assertEquals(0L, statement.getLong(4))

            assertFalse(statement.step())
        }
        newDb.close()
    }
}
```

**Giải thích phép chứng minh:**

- Hai `INSERT` chỉ nhắc tới **bốn cột v1**, không tự thêm `isPinned` trong test trước khi migration. Đây mới đúng điều kiện máy cũ.
- `helper.createDatabase(1)` phải đọc được schema v1 đã export; nếu không có schema JSON cũ, test setup phải thất bại hoặc không thể chứng minh đường đi thật.
- `runMigrationsAndValidate(version=2, ...)` chạy migration và **kiểm tra schema version 2 có hợp với Room entity**. Nó không tự so sánh từng giá trị ứng dụng, nên test phải làm các assertion trên `id`, `title`, `content`, `updatedAtMillis`, `isPinned`.
- `statement.step()` trả một hàng kết quả nếu còn dữ liệu; lần thứ ba `false` cho thấy chỉ có hai hàng trong bài test. Test không chỉ kiểm tra “cột tồn tại”.
- Test này không dùng DAO v2 để tạo dữ liệu v1: dùng DAO mới trên schema cũ có thể giả định rằng `isPinned` đã có và tạo một tình huống sai với người dùng thật.

**Quan trọng về phiên bản:** Các constructor/method của `MigrationTestHelper` phụ thuộc thế hệ Room và có hai họ API: kiểu `SQLiteConnection`/`createDatabase(version)` của Room 2.7+ khi dùng driver, và kiểu `SupportSQLiteDatabase`/`createDatabase(name, version)` cho cấu hình legacy. Code test này đi cùng **Room 2.x driver API của mục 5.1**; nếu project sử dụng Room 3.x, hãy dùng API `androidx.room3.testing` tương ứng và chọn chữ ký migration suspend.

### 9.2. Vì sao dùng hai ghi chú khác nhau?

Một hàng chỉ chứng minh “một hàng được giữ”. Hai hàng với **ID không liên tiếp** giúp phát hiện những lỗi như:

- Di chuyển dữ liệu nhưng **tạo lại ID từ 1**, làm hỏng liên kết tham chiếu.
- Copy hàng đầu nhưng bỏ qua hàng cuối trong quá trình xử lý.
- Gán default khác nhau cho các hàng.
- Vô tình thay `updatedAtMillis` bằng thời điểm cập nhật app.

Với migration chỉ thêm cột, mọi giá trị cũ phải **không đổi**. Người học nên thử thêm hàng có `content = ""`, tiêu đề chứa tiếng Việt có dấu, ghi chú chưa sync và ID lớn để kiểm tra độ bao phủ.

### 9.3. Test thêm ghi chú mới và cập nhật isPinned

Ngoài test dữ liệu cũ, cần xác nhận code mới có thể **ghi đúng thuộc tính**:

```kotlin
// Phần thân test DAO/Repository trong một DB version 2 test.
val newId = dao.insert(
    NoteEntity(
        title = "Ghi chú mới",
        content = "Được ghim",
        updatedAtMillis = 1765672800000L,
        isPinned = true
    )
)
val inserted = dao.findById(newId)
assertEquals(true, inserted?.isPinned)
```

Đây là đoạn minh họa **trong một test có DAO thực**, cần định nghĩa `insert`/`findById` như ở mục 10 và mở database v2 trước. Nó không phải file test độc lập. Khi cần test đầy đủ, thêm các trường hợp cập nhật từ `false → true → false` và lọc các ghi chú được ghim.

### 9.4. Test “không có dữ liệu cũ” và “mở lại lần hai”

Một DB version 1 có **bảng rỗng** cũng phải nâng thành công; không mặc định migration chỉ chạy được khi có ít nhất một ghi chú. Sau khi migration hoàn tất, đóng database rồi mở lại ở version 2 để chắc chắn app không cố chạy lại `ALTER TABLE` lần nữa.

Test các trường hợp:

| Ca | Bước | Kỳ vọng |
| --- | --- | --- |
| Có dữ liệu cũ | V1 có hai bản ghi → chạy 1→2. | Hai bản ghi giữ nguyên; `isPinned=0`. |
| Bảng trống | V1 không có note → chạy 1→2. | Nâng version thành công; bảng có cột mới. |
| Cài mới | V2 tạo trực tiếp từ Room entity mới. | Không cần migration; schema có cột/default đúng. |
| Mở lại | V1→V2 thành công rồi mở V2 lần hai. | Không chạy lại migration 1→2; dữ liệu nguyên vẹn. |
| Ghi chú mới | Chèn `isPinned=true` bằng DAO. | Đọc lại `true`; Room lưu SQLite `1`. |
| Thay ghim | Đổi `true/false` qua DAO trong V2. | Flow phát thay đổi, filter phản ánh dữ liệu mới. |
| Mất bản ghi | Migration thực hiện `DROP/DELETE` không đúng. | Test **thất bại** do số hàng/nội dung sai. |
| Khác biệt schema | Entity thiếu `@ColumnInfo(defaultValue="0")`. | Room schema validation có thể fail. |

Trong một dự án có nhiều phiên bản (1, 2, 3, 4...), nên có thêm test **tất cả đường nâng từ phiên bản đang được người dùng sử dụng đến phiên bản mới nhất**; không chỉ test một cặp cuối cùng.

## 10. DAO, repository, ViewModel và Compose sau khi thêm isPinned

Migration bảo toàn dữ liệu trên đĩa; lớp trình bày phải **biết cách hiển thị và sửa thuộc tính mới** mà không tự thao tác SQL.

### 10.1. DAO: quan sát và cập nhật cột mới

```kotlin
// data/local/NoteDao.kt
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {
    @Query(
        "SELECT * FROM notes " +
            "ORDER BY isPinned DESC, updatedAtMillis DESC, id DESC"
    )
    fun observeAll(): Flow<List<NoteEntity>>

    @Query("SELECT * FROM notes WHERE id = :noteId LIMIT 1")
    suspend fun findById(noteId: Long): NoteEntity?

    @Insert
    suspend fun insert(note: NoteEntity): Long

    @Query("UPDATE notes SET isPinned = :isPinned WHERE id = :noteId")
    suspend fun setPinned(noteId: Long, isPinned: Boolean): Int

    @Query(
        "SELECT * FROM notes WHERE isPinned = 1 " +
            "ORDER BY updatedAtMillis DESC, id DESC"
    )
    fun observePinned(): Flow<List<NoteEntity>>
}
```

`setPinned` trả về số dòng bị ảnh hưởng; repository có thể chuyển thành `Boolean` để báo có tìm thấy ID hay không. Với ứng dụng đồng bộ, việc đổi `isPinned` cũng cần **đánh dấu bản ghi dirty hoặc ghi một outbox operation** cùng một transaction. Câu `UPDATE notes SET isPinned = ...` ở trên chỉ mô tả thay đổi local, **chưa đủ** để bảo đảm sync trong sản phẩm offline-first.

### 10.2. Model ổn định và repository

Không buộc Compose biết `@Entity` hay cấu trúc cột trong database:

```kotlin
// model/Note.kt
data class Note(
    val id: Long,
    val title: String,
    val content: String,
    val updatedAtMillis: Long,
    val isPinned: Boolean
)

// data/RoomNotesRepository.kt — ví dụ dữ liệu local.
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

interface NotesRepository {
    fun observeNotes(): Flow<List<Note>>
    suspend fun setPinned(noteId: Long, pinned: Boolean): Boolean
}

class RoomNotesRepository(
    private val noteDao: NoteDao
) : NotesRepository {

    override fun observeNotes(): Flow<List<Note>> =
        noteDao.observeAll().map { rows ->
            rows.map { entity ->
                Note(
                    id = entity.id,
                    title = entity.title,
                    content = entity.content,
                    updatedAtMillis = entity.updatedAtMillis,
                    isPinned = entity.isPinned
                )
            }
        }

    override suspend fun setPinned(
        noteId: Long,
        pinned: Boolean
    ): Boolean = noteDao.setPinned(noteId, pinned) > 0
}
```

Đây là **repository local tối giản** cho mục tiêu học migration. Khi app có server và offline-first, nên dùng một repository implementation khác hoặc mở rộng nó để cập nhật trạng thái pending đồng bộ **atomically** với dữ liệu ghi chú.

### 10.3. ViewModel và StateFlow cho màn hình

```kotlin
// ui/NotesViewModel.kt
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

class NotesViewModel(
    private val repository: NotesRepository
) : ViewModel() {

    val notes: StateFlow<List<Note>> =
        repository.observeNotes().stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = emptyList()
        )

    fun onPinnedChanged(noteId: Long, pinned: Boolean) {
        viewModelScope.launch {
            repository.setPinned(noteId, pinned)
        }
    }
}
```

ViewModel **không thực thi migration**; migration phải được đăng ký khi dựng Room và được chạy khi mở DB. Trong bản production cần xử lý lỗi database, loading/empty/error khác nhau, tránh double-click/optimistic sync sai trạng thái và xử lý cancellation đúng. Mẫu ngắn để thấy **Room Flow tự phát dữ liệu mới sau UPDATE**.

### 10.4. Jetpack Compose hiển thị cờ ghim

```kotlin
// ui/NotesScreen.kt
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Checkbox
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NotesScreen(
    notes: List<Note>,
    onPinnedChanged: (Long, Boolean) -> Unit
) {
    LazyColumn {
        items(notes, key = { note -> note.id }) { note ->
            Row(modifier = Modifier.fillMaxWidth()) {
                Text(
                    text = note.title,
                    modifier = Modifier.weight(1f).padding(8.dp)
                )
                Checkbox(
                    checked = note.isPinned,
                    onCheckedChange = { checked ->
                        onPinnedChanged(note.id, checked)
                    }
                )
            }
        }
    }
}
```

Route thực tế thu thập `viewModel.notes` bằng `collectAsStateWithLifecycle()` rồi đưa danh sách/callback xuống `NotesScreen`. **Đừng tạo state riêng trong mỗi Checkbox mà quên đồng bộ từ Room**; khi người dùng ghim, repository cập nhật DB, DAO Flow phát danh sách mới, ViewModel cung cấp cho Compose.

Để hỗ trợ khả năng tiếp cận, Checkbox cần nhãn rõ “Ghim ghi chú [tiêu đề]”; có thể dùng semantics/content description hoặc một `Row` clickable với vai trò thích hợp. Trong app thật, nhãn và thông điệp lỗi dùng string resources, cần kiểm tra TalkBack và cỡ chữ lớn.

### 10.5. Không nhầm initial emptyList với database trống

`stateIn(initialValue = emptyList())` có thể phát danh sách rỗng **trước khi Room trả dữ liệu**. Nếu UI cần phân biệt “đang tải” và “không có ghi chú”, hãy mô hình hóa `NotesUiState.Loading/Content/Empty/Error` rõ ràng. Nếu migration thất bại và truy vấn không thực thi được, **không được bắt mọi exception rồi trả list rỗng**, vì như vậy người dùng sẽ tưởng ghi chú đã mất trong khi thực tế DB chưa mở được.

## 11. Offline-first: thêm isPinned có ảnh hưởng tới đồng bộ không?

Ứng dụng trong module sử dụng **Room làm nguồn dữ liệu khi offline** và **WorkManager** để đồng bộ với server khi có mạng. Khi thêm `isPinned`, việc bảo vệ dữ liệu không dừng ở schema v1→v2. Bạn còn phải quyết định thuộc tính mới được ghi/đọc thế nào giữa các thiết bị và server.

### 11.1. Tách local ID, server ID và revision

Ví dụ data layer có thể lưu thêm metadata (đã tồn tại từ trước trong một ứng dụng có sync), hoặc ở các bảng riêng:

```text
notes:
  id              ← ID local của Room
  serverId        ← ID do backend cấp, nullable nếu chưa sync
  title
  content
  updatedAtMillis
  isPinned        ← cột mới ở schema v2
  syncStatus      ← trạng thái gửi, nếu ứng dụng có

pending_note_ops:
  operationId
  localNoteId
  type
  payload/revision
```

Đây là **minh họa dữ liệu mở rộng**, **không phải cấu trúc của entity ví dụ chính** (entity chính chỉ có 5 cột). Nếu app thật đã có những bảng/cột bổ sung, migration của nó phải phản ánh **schema version 1 thực tế**, không áp SQL bài học một cách mù quáng. `MigrationTestHelper` cần schema export thật của tất cả bảng đang dùng.

Không được xóa những ghi chú chưa có `serverId`: đó có thể chính là dữ liệu offline người dùng vừa tạo và chưa được server nhận. Một bản nâng cấp an toàn giữ nguyên cả note lẫn outbox/pending state.

### 11.2. Lưu trạng thái ghim và outbox trong một transaction

Khi người dùng thay đổi trạng thái ghim, một chiến lược offline-first thường là:

1. Trong **cùng một Room transaction**, cập nhật `notes.isPinned` và tạo/thay đổi pending operation liên quan.
2. DAO Flow phát thay đổi cho ViewModel; Compose thấy Checkbox đã đổi.
3. Repository/WorkManager xếp lịch sync bền vững khi điều kiện mạng phù hợp.
4. Worker đọc pending operation, gửi trạng thái ghim cùng `serverId`/revision theo contract backend.
5. Khi server xác nhận, repository cập nhật revision/sync status và xóa pending đúng thao tác trong một transaction.
6. Nếu server từ chối do `409 Conflict`/lỗi xác thực hoặc mất mạng, **giữ đủ thông tin local** để retry hoặc giải quyết sau.

Ví dụ **sơ đồ thứ tự**, không phải mã hoàn chỉnh:

```mermaid
sequenceDiagram
    participant UI as Compose
    participant VM as ViewModel
    participant R as Repository
    participant DB as Room + Outbox
    participant W as WorkManager
    participant API as Server API
    UI->>VM: Ghim note 7
    VM->>R: setPinned(7, true)
    R->>DB: transaction: isPinned=1 + pending operation
    DB-->>VM: Flow phát dữ liệu
    VM-->>UI: Đã ghim (đang chờ sync)
    W->>R: syncPendingChanges()
    R->>API: PATCH + revision/idempotency theo contract
    API-->>R: Success / Conflict / Retry
    R->>DB: cập nhật trạng thái đồng bộ phù hợp
    DB-->>VM: Flow phát state mới
```

### 11.3. API cũ và ứng dụng cũ vẫn có thể tồn tại

Thêm cột Room không tự thêm field JSON vào API. Trước khi rollout cần kiểm tra:

- Server hiện có field `isPinned` chưa? Nếu không, backend có cần version mới hay default?
- Ứng dụng cũ **không biết field mới**; nếu client cũ cập nhật một ghi chú, server có giữ nguyên `isPinned` hay vô tình gán lại `false`?
- Khi nhận response cũ không có `isPinned`, client mới sử dụng fallback thế nào? Không được ghi đè một thay đổi local `true` chưa sync bằng default `false` chỉ vì response thiếu field.
- Giao diện có cần thông báo `“Đã lưu trên thiết bị”` khác `“Đã đồng bộ”` không?
- WorkManager đang giữ request theo schema cũ có thể chạy sau khi app được nâng version mới; có chính sách kiểm tra phiên bản payload, migration outbox hoặc chuyển đổi request không?

**Không chuyển mặc định field bị thiếu trong response thành “server đã xác nhận false”** nếu contract nói trường thiếu nghĩa là không biết/không cập nhật. Đây là một khác biệt giữa **default cho dữ liệu SQLite v1** và **semantics của một PATCH/response từ server**.

### 11.4. WorkManager không thay cho migration

WorkManager có thể yêu cầu kết nối Room để xử lý pending operation. Nếu Room schema đổi mà migration chưa được đăng ký, Worker cũng có thể không mở được database. WorkManager **không tự nâng schema**; mọi DAO trong UI và Worker phải dùng database được cấu hình với cùng đường migration hợp lệ.

Không nên đặt câu `ALTER TABLE` trong `CoroutineWorker.doWork()` rồi hy vọng chạy đúng thời điểm. Schema migration thuộc quá trình mở database/Room; Worker chịu trách nhiệm đồng bộ nghiệp vụ.

## 12. Sai lầm dễ gây mất ghi chú khi nâng cấp

### 12.1. fallbackToDestructiveMigration là “chạy được” nhưng không giữ dữ liệu

Một cấu hình cần cảnh giác:

```kotlin
// KHÔNG dùng cho app có ghi chú thật nếu yêu cầu bảo toàn dữ liệu.
Room.databaseBuilder<NotesDatabase>(
    context.applicationContext,
    "notes.db"
)
    .fallbackToDestructiveMigration()
    .build()
```

Cấu hình destructive fallback cho phép Room xóa/tạo lại các bảng cần thiết khi **không tìm thấy migration path** hợp lệ. Nó có thể khiến app mở được database version 2, nhưng dữ liệu ghi chú của người dùng **bị xóa vĩnh viễn khỏi những bảng được tái tạo**. Nếu đang offline, người dùng còn mất những thay đổi chưa sync lên server.

**Một kết quả chạy app không crash không chứng minh migration giữ dữ liệu.** Nếu sau update app chỉ hiển thị danh sách trống, phải kiểm tra database cũ và log lỗi schema, không vội kết luận người dùng chưa từng có ghi chú.

Ngoài `fallbackToDestructiveMigration()` còn có những biến thể giới hạn theo version hoặc downgrade, nhưng chúng vẫn **không phải giải pháp bảo toàn dữ liệu** khi xảy ra fallback. Chỉ dùng destructive migration khi có chủ đích rõ, dữ liệu có thể tái tạo và đã được chấp nhận về mặt sản phẩm; không bật như một cách né test.

### 12.2. Ghi thiếu DEFAULT với NOT NULL

```sql
-- Có thể thất bại khi notes đã có hàng:
ALTER TABLE notes
ADD COLUMN isPinned INTEGER NOT NULL;
```

Cột mới `NOT NULL` không có default cho các hàng cũ đã tồn tại. Với yêu cầu bài này, thêm `DEFAULT 0` ngay tại migration và phản ánh nó trong entity:

```sql
ALTER TABLE notes
ADD COLUMN isPinned INTEGER NOT NULL DEFAULT 0;
```

### 12.3. Kotlin default không khớp SQLite default

```kotlin
// Chưa đủ cho migration và schema validation:
val isPinned: Boolean = false
```

Mặc định này chỉ áp dụng khi khởi tạo đối tượng Kotlin. Phải thiết lập `@ColumnInfo(defaultValue = "0")` cho schema Room, và `DEFAULT 0` trong SQL migration **nếu chọn manual migration**.

Không sửa schema bằng cách đổi `@ColumnInfo(defaultValue = "1")` để “khớp màu nút trên UI”: nó khiến mọi ghi chú cũ bị ghim, trái yêu cầu v1→v2 của bài.

### 12.4. Dùng query nhầm tên cột

```kotlin
@Query("SELECT * FROM notes WHERE pinned = 1")
// Sai vì entity/migration trong ví dụ đặt tên isPinned.
fun observePinned(): Flow<List<NoteEntity>>
```

Lúc định nghĩa query, phải khớp tên cột thực `isPinned`. Nếu muốn tên SQLite là `pinned` khác với property Kotlin `isPinned`, cần khai báo `@ColumnInfo(name = "pinned", defaultValue = "0")` và viết migration/query theo tên **SQL**. Không trộn các biến thể.

### 12.5. Test bản nâng cấp bằng cách xóa data trong emulator

Gỡ ứng dụng rồi cài lại version 2 thường xóa database ứng dụng, nên Room tạo schema v2 từ đầu. Quy trình đó **không thử migration**. Để thử nâng cấp thực tế:

1. Cài phiên bản ứng dụng cũ vào cùng package/app identity.
2. Tạo một vài ghi chú và xác nhận chúng còn.
3. Nâng ứng dụng lên build mới mà **không gỡ app/không Clear Storage**.
4. Mở ứng dụng, để Room thực hiện migration.
5. Xác minh dữ liệu cũ và trường mới ở cả UI và DB.

Đừng dùng một bản cài **khác applicationId** và tưởng nó nâng database cũ; các ứng dụng có package khác thường dùng vùng dữ liệu riêng.

### Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân có thể | Cách giải quyết |
| --- | --- | --- |
| Room báo migration path 1→2 thiếu | Quên đăng ký `MIGRATION_1_2` hoặc AutoMigration. | Đăng ký đường hợp lệ cho version và builder. |
| Room báo schema validation mismatch | Default/NULL/affinity/index/tên cột khác schema entity. | Đối chiếu schema JSON v1/v2 và SQL migration. |
| Android app chạy được nhưng ghi chú cũ biến mất | Bật destructive fallback hoặc đã xóa dữ liệu khi cài thử. | Bỏ fallback không phù hợp, test nâng cấp từ DB thật và khôi phục backup nếu có. |
| `SQLITE_ERROR: duplicate column name isPinned` | Migration được gọi sai/SQL thêm cột đã tồn tại trong schema đích không khớp. | Kiểm tra `user_version` và đường nâng, không chạy SQL ngoài Room tùy tiện. |
| Ghi chú cũ tất cả bị ghim | Dùng `DEFAULT 1` hoặc backfill sai. | Thống nhất nghiệp vụ v1→v2: `DEFAULT 0`. |
| Ghi chú cũ có id mới | Sao chép sang bảng khác nhưng để autoGenerate lại ID. | Giữ nguyên cột primary key khi copy/backfill; test foreign-key references. |
| Room DAO đọc được nhưng UI không đổi khi ghim | UI giữ state riêng không nghe Flow, hoặc DAO không update. | Repository phát Room Flow, ViewModel StateFlow, Compose thu thập theo vòng đời. |
| WorkManager không đồng bộ cờ ghim | Outbox/payload/server DTO không có field mới. | Cập nhật hợp đồng đồng bộ và lưu pending trong transaction. |
| Offline note biến mất sau nâng cấp | SQL xóa toàn bộ bảng/cache hoặc destructive fallback. | Bảo toàn note/outbox, test trường hợp chưa có server ID. |
| Lỗi chỉ xảy ra trên bản update, bản cài mới chạy tốt | Chưa kiểm thử migration của DB đã tồn tại. | Test `MigrationTestHelper` với schema version 1 và kiểm thử upgrade in-place. |
| Một số thiết bị đang ở v1 vẫn crash khi release v3 | Thiếu đường migration 1→3 (trực tiếp hoặc qua 2). | Đảm bảo chuỗi migration đầy đủ và test từ mọi version còn được hỗ trợ. |
| Rollback APK về bản cũ không mở được DB | App cũ không hiểu schema version cao hơn. | Lập kế hoạch downgrade/rollback trước release, tránh dựa vào downgrade destructive. |

## 13. Quy trình phát hành an toàn qua Google Play

Thay đổi Room schema có thể ảnh hưởng tới hàng nghìn thiết bị có dữ liệu không đồng nhất. Trước khi gửi bản build mới, nên có một quy trình rõ ràng:

### Chuẩn bị

1. **Chốt yêu cầu:** ghi chú v1 có `isPinned=false`; các trường cũ không đổi.
2. **Lấy schema history:** xác nhận `1.json` được sinh bởi bản app v1 thực sự, lưu trong version control.
3. **Chọn một API Room:** Room 2.x driver (ví dụ chính), Room 2.x legacy, hoặc Room 3.x; không trộn migration callback/Gradle testing package.
4. **Viết entity/migration:** `@ColumnInfo(defaultValue="0")`, `@Database(version=2)`, `MIGRATION_1_2` hoặc AutoMigration.
5. **Đăng ký ở mọi đường tạo DB:** Application/DI container, các test/harness, Worker factory nếu Worker sử dụng Room, để không có instance mở database theo cấu hình khác.

### Xác minh kỹ thuật

6. **Kiểm thử migration:** V1 có dữ liệu → V2, khẳng định số hàng, ID và toàn bộ trường cũ.
7. **Kiểm thử fresh install:** V2 tạo mới thành công, ghi/đọc `isPinned`.
8. **Kiểm thử Room DAO/Flow:** đổi `isPinned` phát đúng danh sách; kiểm tra nullability/default/sắp xếp.
9. **Kiểm thử offline-first:** có ghi chú và outbox pending từ V1; sau V2 dữ liệu vẫn còn và đồng bộ đúng.
10. **Kiểm thử cài nâng trực tiếp:** trên emulator hoặc thiết bị có bản v1 và ghi chú thật của test, cài bản v2 mà không xóa data; chạy cùng package/signature phù hợp.

### Phát hành và theo dõi

11. Phát hành có kiểm soát (ví dụ staged rollout nếu phù hợp), theo dõi crash/`IllegalStateException`/schema mismatch và phản hồi “mất ghi chú” mà **không log nội dung cá nhân**.
12. Chuẩn bị kế hoạch xử lý nếu phát hiện vấn đề sau release: ngừng rollout, phát hành bản sửa với đường migration đúng hoặc hướng khôi phục dữ liệu từ bản sao lưu có căn cứ. **Không mặc định rằng downgrade APK sẽ phục hồi database về v1.**
13. Giữ các migrations cũ khi nâng từ v2→v3, vì không phải mọi thiết bị đều cập nhật lần lượt từng phiên bản ứng dụng. Nếu người dùng đang từ v1 cài trực tiếp v3, Room phải có đường **1→2→3** hoặc một đường tương đương được đăng ký đầy đủ.

### Sao lưu và khôi phục

Backup hữu ích khi có lỗi, nhưng **không thay thế migration**:

- Không thể giả định mọi thiết bị đều có bản sao lưu hay được phép khôi phục dữ liệu.
- Cơ chế Auto Backup, đồng bộ cloud và tài khoản người dùng có thể khác nhau theo sản phẩm/chính sách Android.
- Nếu có dữ liệu nhạy cảm, kế hoạch sao lưu phải xét mã hóa, quyền truy cập và thời gian lưu.
- Một bản sao lưu chứa **schema version 1** được khôi phục vào app version 2 vẫn cần migration 1→2 đúng.
- Sau khi app đã ghi vào schema mới, việc cài lại app cũ không tự “đảo migration”; downgrade là một bài toán riêng có rủi ro mất dữ liệu.

## 14. Bài thực hành: thêm cột isPinned nhưng không xóa ghi chú cũ

**Bối cảnh:** Ứng dụng ghi chú Android sử dụng Room, Kotlin/Jetpack Compose và WorkManager đồng bộ offline. Bản `v1` đã được cài trên thiết bị và có bảng `notes(id, title, content, updatedAtMillis)` với primary key `id: Long`. Bản `v2` muốn thêm checkbox “Ghim”. Hai bản ghi v1 dùng cho bài tập:

| id | title | content | updatedAtMillis |
| ---: | --- | --- | ---: |
| 7 | Kế hoạch Kotlin | Ôn coroutine và Flow | 1765500000000 |
| 12 | Kiểm thử Android | Test Room khi nâng cấp | 1765586400000 |

Các tình huống phụ sau đây được xem **độc lập**, không cộng dồn kết quả nếu đề không yêu cầu rõ. Khi nâng cấp thành công, tất cả ghi chú cũ phải có `isPinned=false`; đây là **quy tắc bắt buộc của ca học tập**.

### Đề bài

1. Viết khai báo `NoteEntity` v2, cho biết cần những annotation/default nào để Room hiểu cột mới, và giải thích vì sao chỉ thêm `val isPinned: Boolean = false` chưa đủ.
2. Viết đúng **một** câu SQL `ALTER TABLE` để thêm `isPinned` không nullable, mặc định 0 và không xóa bảng cũ.
3. Viết migration Room `1→2` theo **một API** đã chọn (Room 2.x driver hoặc legacy). Nêu chỗ phải thêm đường migration vào builder và thay đổi ở `@Database`.
4. Nếu chỉ viết `ALTER TABLE notes ADD COLUMN isPinned INTEGER NOT NULL`, điều gì có thể xảy ra với hai hàng đang tồn tại? Vì sao?
5. Sau khi nâng cấp, điền vào bảng dữ liệu v2 các cột `id/title/content/updatedAtMillis/isPinned` cho hai hàng. **Không thay đổi giá trị cũ**.
6. Viết test `MigrationTestHelper` tạo DB v1, chèn hai hàng, chạy lên v2 và assert ít nhất số hàng, ID, tiêu đề, nội dung, timestamp và `isPinned`.
7. Giải thích tại sao test tạo database v2 trực tiếp rồi insert note mới **không chứng minh** migration v1→v2 chạy đúng.
8. Nếu muốn Room sinh migration tự động, cần những điều kiện gì? Có thể thay manual bằng `@AutoMigration(from=1,to=2)` mà không giữ schema history không?
9. Một đồng nghiệp bật `fallbackToDestructiveMigration()` để “không còn crash”. Điều gì nguy hiểm trên thiết bị đang offline với ghi chú chưa sync?
10. Viết DAO method cập nhật cờ ghim và phương thức repository tương ứng; ViewModel/Compose nên quan sát thay đổi bằng cách nào?
11. WorkManager sẽ gửi thay đổi ghim thế nào khi mất mạng? Vì sao cần cập nhật cả hợp đồng API và trạng thái pending/outbox?
12. Nếu người dùng chưa cập nhật từ v1 mà cài thẳng bản app dùng Room v3 (schema 3), những migration path nào phải được đăng ký?
13. Liệt kê ít nhất **tám kiểm tra** trước khi phát hành, bao gồm kiểm thử dữ liệu cũ, fresh install, update in-place, Room Flow, offline pending và khả năng rollback.

### Tự đối chiếu

**1. Entity v2:**

```kotlin
@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey(autoGenerate = true) val id: Long = 0L,
    val title: String,
    val content: String,
    val updatedAtMillis: Long,
    @ColumnInfo(defaultValue = "0")
    val isPinned: Boolean = false
)
```

`val isPinned = false` là default khi tạo object Kotlin; `@ColumnInfo(defaultValue="0")` mô tả SQL schema của Room. Cả hai **không tự nâng database v1** nếu thiếu đường migration.

**2–3. SQL và đăng ký migration** (biến thể Room 2.x dùng `SQLiteConnection`):

```kotlin
val MIGRATION_1_2 = object : Migration(1, 2) {
    override fun migrate(connection: SQLiteConnection) {
        connection.execSQL(
            "ALTER TABLE notes " +
                "ADD COLUMN isPinned INTEGER NOT NULL DEFAULT 0"
        )
    }
}

// Trong builder:
Room.databaseBuilder<NotesDatabase>(context, "notes.db")
    .setDriver(AndroidSQLiteDriver())
    .addMigrations(MIGRATION_1_2)
    .build()

// @Database: version = 2, exportSchema = true
```

Các import và cách tạo singleton DB theo mục 5–6; đây là **mẫu đối chiếu**, không tạo thêm một migration trùng tên trong cùng project.

**4. Thiếu default:** SQLite không có giá trị `isPinned` cho các hàng v1 trong khi cột không cho null; quá trình thêm cột có thể thất bại trên bảng đang có dữ liệu. `DEFAULT 0` xử lý chính sách này một cách tường minh.

**5. Dữ liệu v2 mong đợi:**

| id | title | content | updatedAtMillis | isPinned |
| ---: | --- | --- | ---: | --- |
| 7 | Kế hoạch Kotlin | Ôn coroutine và Flow | 1765500000000 | `false` (SQLite `0`) |
| 12 | Kiểm thử Android | Test Room khi nâng cấp | 1765586400000 | `false` (SQLite `0`) |

**6. Test:** `helper.createDatabase(1)`, `INSERT` cả hai hàng **không có cột isPinned**, đóng DB, `runMigrationsAndValidate(2, listOf(MIGRATION_1_2))`, query `SELECT id,title,content,updatedAtMillis,isPinned`, so sánh nguyên giá trị và đếm đúng hai hàng. Không chỉ assert cột mới tồn tại.

**7. Fresh install:** một DB mới sinh thẳng schema 2 nên không cần SQL 1→2; test đó chỉ xác minh tạo mới và DAO v2. Cần test đường nâng từ DB v1 thật.

**8. AutoMigration:** bật `exportSchema`, giữ schema lịch sử v1/v2 chính xác, khai báo `@AutoMigration(from=1,to=2)`, build/test và xử lý các thay đổi mơ hồ bằng spec phù hợp. **Không** dùng auto migration mà không có lịch sử schema cần thiết.

**9. Destructive fallback:** có thể xóa bảng có ghi chú cũ và pending offline khi thiếu đường migration; app chạy được nhưng dữ liệu người dùng mất. Không đáp ứng yêu cầu bảo toàn dữ liệu.

**10. DAO/repository/UI:**

```kotlin
@Query("UPDATE notes SET isPinned = :pinned WHERE id = :id")
suspend fun setPinned(id: Long, pinned: Boolean): Int
```

Repository gọi DAO và trả kết quả nghiệp vụ; ViewModel gọi repository trong `viewModelScope`, thu thập `Flow` vào `StateFlow`, Compose dùng `collectAsStateWithLifecycle()` và Checkbox nhận state từ database.

**11. Offline sync:** lưu `isPinned` vào Room cùng pending operation trong một transaction; Worker đợi mạng và gửi payload/revision/idempotency theo contract, chỉ đánh dấu đồng bộ khi server xác nhận. Client cũ/server cũ không biết field phải có chiến lược tương thích; không gán `false` cho dữ liệu mới chỉ vì một response bỏ field.

**12. Từ v1 thẳng schema v3:** cần có đường 1→3 trực tiếp hoặc **đủ 1→2 và 2→3**, được đăng ký vào builder. Chỉ có `MIGRATION_2_3` không phục vụ thiết bị còn ở v1.

**13. Kiểm tra trước release:** schema 1.json/2.json đúng; entity+SQL default khớp; test v1 có hàng; test v1 trống; test fresh install; test cài update in-place không clear data; test DAO insert/ghim/lọc/Flow; test Room/migration có nhiều data/ID/UTF-8; test Worker/outbox pending; test server compatibility/conflict; theo dõi crash schema mismatch; có kế hoạch ngừng rollout/backup/rollback rõ.

## Ghi nhớ

Để **thêm thuộc tính ghi chú mà vẫn giữ dữ liệu cũ**, không chỉ thêm property vào `@Entity`. Cần nâng `@Database(version)`, đồng bộ **Kotlin default**, **Room schema default** và **SQL migration**, đăng ký đúng đường migration, rồi **test từ schema cũ có dữ liệu thực sự**. Với ví dụ thêm `isPinned`, câu `ALTER TABLE notes ADD COLUMN isPinned INTEGER NOT NULL DEFAULT 0` bảo đảm bản ghi v1 còn nguyên và mặc định chưa ghim; `@ColumnInfo(defaultValue="0")` giữ schema Room nhất quán.

Không dùng `fallbackToDestructiveMigration()` để làm biến mất lỗi migration khi ứng dụng có dữ liệu cần giữ. Với offline-first, kiểm thử cả ghi chú/pending sync và các thay đổi hợp đồng server; WorkManager đồng bộ nghiệp vụ **không thay nhiệm vụ migration của Room**.

### Tài liệu tham khảo chính thức

- [Android Developers — Migrate your Room database](https://developer.android.com/training/data-storage/room/migrating-db-versions): manual/auto migrations, schema export, testing, fallback và bảo toàn dữ liệu.
- [Android Developers — Migration API của Room 2.x](https://developer.android.com/reference/kotlin/androidx/room/migration/Migration): khác biệt giữa `SQLiteConnection` và `SupportSQLiteDatabase`, transaction và chữ ký callback.
- [Android Developers — MigrationTestHelper của Room 2.x](https://developer.android.com/reference/kotlin/androidx/room/testing/MigrationTestHelper): tạo database cũ và chạy `runMigrationsAndValidate`.
- [Android Developers — Migrate from Room 2.x to Room 3.0](https://developer.android.com/training/data-storage/room/migration-2-to-3): đổi package, driver và migration sang API suspend của Room 3.x.
- [Android Developers — @ColumnInfo](https://developer.android.com/reference/androidx/room/ColumnInfo): thuộc tính cột, defaultValue và mapping schema.
- [Android Developers — Save data in a local database using Room](https://developer.android.com/training/data-storage/room): Entity, DAO, database và cập nhật dữ liệu qua Flow.
- [Android Developers — Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first): Room source of truth, WorkManager và phối hợp dữ liệu local/remote.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): tác vụ nền bền vững và retry có điều kiện.
- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture): phân tách repository, ViewModel, UI, xử lý lỗi và thử nghiệm.
- [SQLite — ALTER TABLE](https://www.sqlite.org/lang_altertable.html): quy tắc `ADD COLUMN`, `NOT NULL` và default.
