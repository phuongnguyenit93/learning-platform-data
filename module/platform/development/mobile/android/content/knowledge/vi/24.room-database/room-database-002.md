# Tạo DAO cho thao tác thêm, sửa, xóa và tìm ghi chú

**Chương:** Room  
**Học phần:** `ANDROID_APPLICATION_DEVELOPMENT` — phát triển ứng dụng Android bằng Kotlin và Jetpack Compose, quản lý trạng thái bằng ViewModel/luồng dữ liệu, lưu cục bộ với Room, đồng bộ khi offline bằng WorkManager và kiểm thử trên thiết bị.  
**Trọng tâm:** Từ `@Entity` đến `@Dao`: khai báo các thao tác **thêm – sửa – xóa – tìm kiếm ghi chú**, phân biệt các loại truy vấn, phản ứng với thay đổi dữ liệu bằng `Flow` và tránh những bẫy về khóa chính, xung đột, truy vấn tìm kiếm và xóa khi đồng bộ.

Một ứng dụng ghi chú đơn giản cần trả lời các câu hỏi rất cụ thể: “Tạo ghi chú mới ở đâu?”, “Sửa nội dung ghi chú nào?”, “Xóa hẳn hay chỉ ẩn khỏi danh sách?”, “Tìm ghi chú chứa từ khóa nào và cập nhật danh sách ngay khi có bản ghi mới?”. Trong SQLite thuần, bạn phải tự tạo câu lệnh, mở cursor và chuyển từng dòng thành đối tượng Kotlin. **Room** giúp mô tả những thao tác này bằng các phương thức **DAO (*Data Access Object*)**, cho trình xử lý annotation kiểm tra câu SQL và sinh code truy cập database.

Bài thực hành xây **một kho ghi chú cục bộ** chạy được trên Android. Phần mở rộng chỉ ra điểm cần đổi khi app yêu cầu đồng bộ nhiều thiết bị: xóa mềm (*soft delete*) và outbox sẽ cần thiết hơn xóa vật lý tức thì.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định vai trò của `@Entity`, `@PrimaryKey`, `@Database` và `@Dao` trong Room.
2. Viết `@Insert`, `@Update`, `@Delete` và `@Query` cho thêm, sửa, xóa, tìm ghi chú.
3. Hiểu tác dụng của `OnConflictStrategy.ABORT`, `REPLACE`, `IGNORE` và vì sao `@Upsert` không luôn phù hợp với ý định “chỉ cập nhật”.
4. Tạo truy vấn đọc theo ID, danh sách có sắp xếp, tìm theo từ khóa `LIKE` và phân trang.
5. Dùng `suspend` cho thao tác một lần và `Flow<List<NoteEntity>>` cho truy vấn quan sát liên tục.
6. Tránh ghi đè nội dung khi hai thao tác sửa dựa trên cùng một phiên bản thông qua `UPDATE ... WHERE revision = :expectedRevision`.
7. Phân biệt `@Delete` **xóa vật lý** và `@Query UPDATE ... deletedAt` **xóa mềm** cho bài toán offline-first.
8. Kết nối DAO → Repository → ViewModel → Compose theo một luồng dữ liệu rõ ràng.
9. Viết kiểm thử `androidTest` với Room in-memory database cho CRUD, tìm kiếm, xung đột và xóa.
10. Dự đoán lỗi khi thay đổi schema, khi truyền SQL không an toàn hoặc khi dữ liệu local phải đồng bộ với server.

**Yêu cầu trước khi bắt đầu:** Có dự án Android Studio Kotlin + Compose, biết coroutine `launch`/`suspend` và cách lấy dependency trong ViewModel. Không cần backend thật. Các tên ID, thời điểm và ghi chú trong bài là ví dụ được tự chọn để học các quy tắc DAO.

## 2. DAO nằm ở đâu trong kiến trúc ứng dụng?

`DAO` mô tả giao diện truy cập dữ liệu. DAO không nên chứa mã Compose, điều hướng hoặc logic quyết định nghiệp vụ người dùng.

```text
Người dùng nhấn "Thêm ghi chú"
         |
         v
Compose NotesScreen (event)
         |
         v
NotesViewModel  -- viewModelScope
         |
         v
NotesRepository -- kiểm tra input, cấp ID, chính sách ghi
         |
         v
NoteDao -- @Insert / @Update / @Delete / @Query
         |
         v
Room NotesDatabase
         |
         v
SQLite file trên thiết bị
         |
         +----> Flow danh sách đổi -> ViewModel -> Compose cập nhật
```

Ba lớp cốt lõi của Room:

| Khối | Vai trò | Trong ví dụ |
| --- | --- | --- |
| `@Entity` | Xác định bản ghi sẽ lưu thành một hàng và các cột trong bảng | `NoteEntity` |
| `@Dao` | Khai báo câu lệnh đọc/ghi lên bảng; Room sinh implementation | `NoteDao` |
| `@Database` | Kết nối entities và DAO, cung cấp database instance | `NotesDatabase` |

Room không tự gọi server. Khi ứng dụng cần đồng bộ, Repository kết hợp **DAO + API** và WorkManager thực hiện công việc bền vững; bài này tập trung vào DAO và điểm nối sang offline-first.

### 2.1. CRUD là gì?

| Chữ | Thao tác | Room thường dùng | Ví dụ |
| --- | --- | --- | --- |
| **C** — Create | Thêm hàng | `@Insert` | Tạo ghi chú “Ôn Kotlin” |
| **R** — Read | Đọc/tìm hàng | `@Query(SELECT ...)` | Xem tất cả, tìm theo ID, tìm theo chữ |
| **U** — Update | Sửa hàng | `@Update` hoặc `@Query(UPDATE ...)` | Đổi tiêu đề/nội dung |
| **D** — Delete | Xóa hàng | `@Delete` hoặc `@Query(DELETE ...)` | Xóa ghi chú |
| **Soft delete** | Đánh dấu không còn hiển thị | `@Query(UPDATE ... deletedAt ...)` | Giữ dấu xóa để đồng bộ |

**Điều cần phân biệt:** Gọi `@Delete` là xóa **hàng dữ liệu**; trong ứng dụng nhiều thiết bị, hành động “người dùng xóa ghi chú” có thể cần **cập nhật trạng thái và lưu operation đồng bộ**, chứ không chỉ gọi một annotation.

## 3. Chuẩn bị Room cho dự án Kotlin

### 3.1. Phiên bản và minSdk

Trong bài sử dụng **AndroidX Room 2.8.5**, bản ổn định phát hành ngày **09/09/2026**. Từ nhánh Room **2.8**, mức `minSdk` trên Android tăng từ **API 21 lên API 23**. Nếu dự án phải hỗ trợ API 21–22, cần xem xét một nhánh Room tương thích và đánh giá ràng buộc phiên bản thay vì sao chép cấu hình dưới đây.

Room 3 cũng có nhánh API riêng; **không** trộn annotation/runtime Room 2 (`androidx.room`) với Room 3 (`androidx.room3`) trong một ví dụ nếu chưa có kế hoạch migration. Bài dùng Room 2.8.5 để tập trung vào DAO quen thuộc.

### 3.2. Gradle dependencies

Ví dụ trong `app/build.gradle.kts`:

```kotlin
plugins {
    // Giữ các plugin Android/Kotlin/Compose dự án đã có.
    id("com.google.devtools.ksp")
}

android {
    defaultConfig {
        minSdk = 23
    }
}

dependencies {
    val roomVersion = "2.8.5"
    implementation("androidx.room:room-runtime:$roomVersion")
    ksp("androidx.room:room-compiler:$roomVersion")

    // Dùng trong các bài test database Android nếu cần.
    androidTestImplementation("androidx.room:room-testing:$roomVersion")
}
```

Đây là **phần bổ sung**, không phải toàn bộ Gradle file; plugin KSP cần được khai báo **phiên bản tương thích với Kotlin/AGP** ở root hoặc version catalog. Không khai báo `id("com.google.devtools.ksp")` thêm một lần nếu dự án đã dùng alias `libs.plugins.ksp`. Các dependency Compose/Lifecycle/Coroutines của app cần tiếp tục được giữ.

Trong Room hiện hành, hỗ trợ suspend DAO và Flow nằm trong Room runtime, không cần thêm `room-ktx` chỉ để có hai tính năng này. Nếu codebase cũ đã dùng `room-ktx`, hãy kiểm tra hướng dẫn release/migration tương ứng.

### 3.3. Cấu trúc file gợi ý

```text
com.example.learning.notes/
├── data/
│   ├── NoteEntity.kt
│   ├── NoteDao.kt
│   ├── NotesDatabase.kt
│   └── NotesRepository.kt
└── ui/
    ├── NotesViewModel.kt
    └── NotesScreen.kt
```

Các đoạn Kotlin trong bài minh họa package `com.example.learning.notes` thống nhất để dễ đọc; bạn có thể di chuyển vào `data`, `ui` rồi bổ sung import thích hợp. **Không** để cùng một class được định nghĩa hai lần nếu gộp các đoạn ví dụ.

## 4. Định nghĩa NoteEntity và khóa chính

Tạo file `NoteEntity.kt`:

```kotlin
package com.example.learning.notes

import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "notes",
    indices = [Index(value = ["updatedAtEpochMs"])]
)
data class NoteEntity(
    @PrimaryKey val id: String,
    val title: String,
    val body: String,
    val createdAtEpochMs: Long,
    val updatedAtEpochMs: Long,
    val revision: Long = 0L,
    val deletedAtEpochMs: Long? = null
)
```

Mỗi trường có ý nghĩa cụ thể:

| Trường | Kiểu | Ý nghĩa |
| --- | --- | --- |
| `id` | `String`, primary key | Định danh note, ví dụ UUID; không đổi khi sửa |
| `title` | `String` | Tiêu đề người dùng nhập |
| `body` | `String` | Nội dung note |
| `createdAtEpochMs` | `Long` | Mốc tạo tính bằng milliseconds kể từ Unix epoch |
| `updatedAtEpochMs` | `Long` | Mốc cập nhật gần nhất tại thiết bị trong bản demo |
| `revision` | `Long` | Số phiên bản nội bộ để phát hiện sửa dựa trên dữ liệu cũ |
| `deletedAtEpochMs` | `Long?` | `null`: đang hiển thị; khác null: đã xóa mềm |

**Khóa chính:** Với `@PrimaryKey val id: String`, hai ghi chú có cùng ID không thể tồn tại thành hai hàng. Ở ứng dụng đa thiết bị, ID ổn định là điều kiện quan trọng để gửi thay đổi qua API. Ví dụ repository sẽ sinh UUID khi thêm.

**Index:** `Index(value = ["updatedAtEpochMs"])` giúp một số truy vấn theo thời gian sử dụng index, nhưng không bảo đảm mọi `ORDER BY` sẽ được tối ưu hoàn toàn. Với tập dữ liệu lớn, hãy xem query plan thật trong SQLite trước khi thêm nhiều index làm chậm ghi.

**Thời gian:** Trường `EpochMs` có tên rõ đơn vị. Nếu sau này hiển thị “14:30 ngày 15/12”, tầng UI mới chuyển sang timezone/locale người dùng. Không lưu chuỗi ngày đã định dạng theo locale vào cột này.

### 4.1. Vì sao dùng `revision`?

Nếu hai màn hình cùng đọc một ghi chú ở `revision=3`, một màn hình đã sửa lên revision 4 thì màn hình kia không nên ghi đè phiên bản 4 mà **không hay biết**. Dùng điều kiện `WHERE revision = :expectedRevision` trong DAO sẽ phát hiện tình huống cập nhật cũ.

Trong bản demo, `revision` là số tăng **trong một database trên một thiết bị**. Nếu đồng bộ server, cần chính sách rõ về **server revision/ETag**; không tự so sánh revision local độc lập của hai máy như một số phiên bản toàn cầu.

### 4.2. Dữ liệu minh họa

```text
id             title             body                revision   deletedAt
"n-kotlin"     "Kotlin"          "Ôn data class"      0          null
"n-compose"    "Compose"         "Học recomposition"  0          null
"n-room"       "Room"            "Thử @Dao"          2          null
"n-old"        "Ghi chú cũ"      "Đã lưu"            5          1730000000000
```

Khi thực hành trên Room, thứ tự hiển thị phải dùng `ORDER BY`; SQL **không cam kết thứ tự các hàng nếu không sắp xếp tường minh**.

## 5. Khai báo NoteDao: đầy đủ Create, Read, Update, Delete

Tạo file `NoteDao.kt`:

```kotlin
package com.example.learning.notes

import androidx.room.Dao
import androidx.room.Delete
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Update
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {

    // CREATE: tạo note, lỗi nếu trùng primary key.
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(note: NoteEntity)

    // UPDATE theo primary key, cập nhật toàn bộ cột của entity.
    @Update
    suspend fun update(note: NoteEntity): Int

    // DELETE vật lý dựa trên primary key của entity.
    @Delete
    suspend fun delete(note: NoteEntity): Int

    // DELETE vật lý theo ID, không cần tải toàn bộ entity.
    @Query("DELETE FROM notes WHERE id = :id")
    suspend fun hardDeleteById(id: String): Int

    // READ: snapshot của một note, hoặc null nếu không tồn tại.
    @Query("SELECT * FROM notes WHERE id = :id LIMIT 1")
    suspend fun findById(id: String): NoteEntity?

    // READ: quan sát note theo ID; phát lại khi bảng thay đổi.
    @Query("SELECT * FROM notes WHERE id = :id LIMIT 1")
    fun observeById(id: String): Flow<NoteEntity?>

    // READ: danh sách note đang hiện, sắp xếp ổn định.
    @Query(
        "SELECT * FROM notes WHERE deletedAtEpochMs IS NULL " +
        "ORDER BY updatedAtEpochMs DESC, id ASC"
    )
    fun observeVisibleNotes(): Flow<List<NoteEntity>>

    // READ: tìm từ khóa literal trong title hoặc body.
    @Query(
        "SELECT * FROM notes WHERE deletedAtEpochMs IS NULL " +
        "AND (title LIKE :pattern ESCAPE '\\' " +
        "OR body LIKE :pattern ESCAPE '\\') " +
        "ORDER BY updatedAtEpochMs DESC, id ASC"
    )
    fun searchVisibleNotes(pattern: String): Flow<List<NoteEntity>>

    // Đếm số note chưa bị xóa mềm.
    @Query("SELECT COUNT(*) FROM notes WHERE deletedAtEpochMs IS NULL")
    suspend fun countVisible(): Int

    // UPDATE có optimistic concurrency.
    @Query(
        "UPDATE notes SET " +
        "title = :title, body = :body, " +
        "updatedAtEpochMs = :nowEpochMs, revision = revision + 1 " +
        "WHERE id = :id AND revision = :expectedRevision " +
        "AND deletedAtEpochMs IS NULL"
    )
    suspend fun updateTextIfRevisionMatches(
        id: String,
        expectedRevision: Long,
        title: String,
        body: String,
        nowEpochMs: Long
    ): Int

    // DELETE mềm: vẫn còn hàng nhưng biến khỏi query visible.
    @Query(
        "UPDATE notes SET " +
        "deletedAtEpochMs = :nowEpochMs, " +
        "updatedAtEpochMs = :nowEpochMs, revision = revision + 1 " +
        "WHERE id = :id AND deletedAtEpochMs IS NULL"
    )
    suspend fun softDeleteById(
        id: String,
        nowEpochMs: Long
    ): Int
}
```

**Đây là DAO chính dùng trong các mục tiếp theo.** Nó chứa cả `@Delete`/`hardDeleteById` (xóa vật lý để học CRUD) và `softDeleteById` (xóa mềm để có thể mở rộng đồng bộ). Repository demo dùng **xóa mềm** cho thao tác từ UI; đừng tự gọi cả hai cho một lần nhấn nút.

### 5.1. Bảng phân loại method trong DAO

| Method | Ký hiệu | Trả về | Dùng khi |
| --- | --- | --- | --- |
| `insert` | `@Insert` | `Unit` | Tạo note mới với ID đã biết |
| `update` | `@Update` | `Int` số hàng | Cập nhật toàn bộ entity hiện có |
| `delete` | `@Delete` | `Int` số hàng | Xóa vật lý theo primary key |
| `hardDeleteById` | `@Query(DELETE)` | `Int` số hàng | Xóa vật lý bằng ID |
| `findById` | `@Query(SELECT)` | `NoteEntity?` | Đọc một snapshot tại thời điểm gọi |
| `observeById` | `@Query(SELECT)` | `Flow<NoteEntity?>` | Quan sát thay đổi một note |
| `observeVisibleNotes` | `@Query(SELECT)` | `Flow<List<NoteEntity>>` | Danh sách để UI render |
| `searchVisibleNotes` | `@Query(SELECT ... LIKE)` | `Flow<List<NoteEntity>>` | Tìm kiếm theo pattern đã escape |
| `updateTextIfRevisionMatches` | `@Query(UPDATE)` | `Int` số hàng | Sửa có kiểm tra revision |
| `softDeleteById` | `@Query(UPDATE)` | `Int` số hàng | Ẩn note, giữ dấu xóa |
| `countVisible` | `@Query(SELECT COUNT)` | `Int` | Hiển thị thống kê, test kết quả |

### 5.2. Room tự sinh implementation

Bạn **không** cần viết `class NoteDaoImpl` hay tự gọi `SQLiteDatabase.rawQuery()`. Room xử lý annotations, kiểm tra SQL hợp lệ, ánh xạ cột ↔ property của `NoteEntity` và sinh phần triển khai lúc build.

Room có thể báo lỗi ngay ở compile time khi:
- tên bảng hoặc cột trong `@Query` không tồn tại;
- kiểu return không tương thích với columns trả về;
- kiểu entity không được khai báo đúng;
- KSP/compiler processor chưa được cấu hình;
- câu SQL có cú pháp không hợp lệ.

**Giới hạn:** Room kiểm tra cú pháp/kiểu dữ liệu, nhưng không tự biết nghiệp vụ “không được ghi đè một bản sửa mới” hoặc “xóa phải đồng bộ sang thiết bị khác”. Những điều đó vẫn thuộc contract và repository.

## 6. Thêm ghi chú: @Insert và chiến lược khi trùng khóa

Đoạn DAO:

```kotlin
@Insert(onConflict = OnConflictStrategy.ABORT)
suspend fun insert(note: NoteEntity)
```

Khi gọi, Room thực thi một thao tác INSERT. Với `@PrimaryKey`, ID mới phải không trùng một hàng đã lưu.

Ví dụ tạo note:

```kotlin
val now = System.currentTimeMillis()

val note = NoteEntity(
    id = java.util.UUID.randomUUID().toString(),
    title = "Ôn Kotlin",
    body = "Phân biệt val và var",
    createdAtEpochMs = now,
    updatedAtEpochMs = now
)

noteDao.insert(note)
```

Đây là mã **trong một hàm suspend hoặc coroutine** có `noteDao` sẵn có. Không gọi DAO từ thân composable theo mỗi lần render.

### 6.1. Những chiến lược cần phân biệt

| Chiến lược | Khi trùng primary key/unique constraint | Cân nhắc |
| --- | --- | --- |
| `ABORT` | Hủy statement và ném lỗi constraint | Mặc định thận trọng cho thao tác “tạo mới” |
| `IGNORE` | Bỏ qua hàng trùng; hàng cũ vẫn giữ | Phù hợp khi bạn thật sự muốn “nếu chưa có thì thêm” |
| `REPLACE` | SQLite dùng semantics **thay thế hàng**, có thể xóa hàng cũ rồi insert hàng mới | Nguy hiểm nếu cần giữ cột cũ, quan hệ FK, trigger hoặc revision |
| `@Upsert` | Insert nếu chưa có khóa tương ứng, update nếu đã có | Hợp lý cho một số trường hợp sync/cache **được phép** cập nhật hoặc tạo |

**Cảnh báo với `REPLACE`:** Đây không phải “update đúng những trường vừa gửi”. Theo semantics SQLite `INSERT OR REPLACE`, xung đột unique có thể khiến hàng cũ bị xóa rồi thêm hàng mới; foreign keys/triggers và các cột không truyền đủ có thể chịu tác động. Không dùng nó để “đỡ phải xử lý lỗi” khi hai màn hình cùng tạo note.

### 6.2. @Upsert không đồng nghĩa update

```kotlin
import androidx.room.Upsert

@Dao
interface NoteImportDao {
    @Upsert
    suspend fun upsert(note: NoteEntity)
}
```

Nếu import ghi chú từ một snapshot đáng tin và chính sách cho phép tạo mới **hoặc** cập nhật, `@Upsert` có thể hữu ích. Nhưng nếu người dùng đang **chỉnh sửa ghi chú đã mở**, bản ghi bị xóa ở nơi khác không nên được tạo lại im lặng; dùng `UPDATE ... WHERE id AND revision` với số hàng cập nhật sẽ an toàn hơn.

### 6.3. Insert trả về ID hay rowId?

Với `@Insert`, Room cho phép trả `Long` là **SQLite rowid** của hàng được chèn (khi phù hợp), ví dụ:

```kotlin
@Insert
suspend fun insertWithRowId(note: NoteEntity): Long
```

**Đừng nhầm `rowid` với `id: String` của note.** Khi ứng dụng tự sinh UUID làm primary key, repository thường trả lại **UUID vừa sinh**, không lấy `Long rowid` rồi coi đó là note ID có thể sync. Nếu entity dùng `@PrimaryKey(autoGenerate = true) val id: Long`, mô hình ID lại khác và cần xem xét đồng bộ đa thiết bị.

## 7. Sửa ghi chú: @Update hay UPDATE có điều kiện?

### 7.1. @Update sửa theo primary key

```kotlin
@Update
suspend fun update(note: NoteEntity): Int
```

Room tìm hàng theo primary key của entity và cập nhật. `Int` trả số hàng thực sự được xử lý; **0** thường nghĩa là không có hàng phù hợp.

```kotlin
val old = noteDao.findById("n-kotlin") ?: return
val changed = old.copy(
    title = "Kotlin nâng cao",
    body = "Ôn coroutine và Flow",
    updatedAtEpochMs = System.currentTimeMillis()
)

val affected = noteDao.update(changed)
```

Đây là ví dụ ngắn cho `@Update`. Nó **không an toàn trước sửa đồng thời**: giữa `findById` và `update`, một màn hình khác có thể thay đổi hàng; bản `changed` cũ sẽ ghi đè. Hơn nữa, copy toàn bộ entity có `deletedAtEpochMs = null` có thể **làm sống lại** ghi chú đã bị xóa mềm nếu không có điều kiện.

### 7.2. UPDATE có revision để phát hiện xung đột

DAO chính dùng:

```kotlin
@Query(
    "UPDATE notes SET " +
    "title = :title, body = :body, " +
    "updatedAtEpochMs = :nowEpochMs, revision = revision + 1 " +
    "WHERE id = :id AND revision = :expectedRevision " +
    "AND deletedAtEpochMs IS NULL"
)
suspend fun updateTextIfRevisionMatches(
    id: String,
    expectedRevision: Long,
    title: String,
    body: String,
    nowEpochMs: Long
): Int
```

Kịch bản:

```text
Màn hình A tải note n-007: revision = 3
Màn hình B cũng tải note n-007: revision = 3

A sửa, gọi UPDATE WHERE revision=3
  -> affected=1
  -> database revision = 4

B gửi bản sửa cũ, vẫn WHERE revision=3
  -> affected=0
  -> không ghi đè A
  -> UI B cần tải state mới và xử lý conflict
```

Nếu `affected == 0`, có thể note không tồn tại, đã bị xóa mềm hoặc revision đã thay đổi. Đừng kết luận duy nhất là “có người sửa”: muốn phân biệt, đọc lại `findById` và xét trạng thái.

### 7.3. Không lấy giờ thiết bị thay revision

Hai write có thể có cùng millisecond, và đồng hồ máy có thể sai hoặc bị chỉnh. Vì thế `updatedAtEpochMs` phù hợp để sắp xếp/hiển thị gần đúng trong demo; `revision` là dữ kiện ổn định để kiểm tra phiên bản **trong local database**.

Với đồng bộ server, nên có `serverEtag` hoặc revision server rõ ràng; local revision không phải một đồng hồ toàn cầu.

## 8. Xóa ghi chú: @Delete, DELETE theo ID và xóa mềm

### 8.1. @Delete: xóa vật lý theo Entity

```kotlin
@Delete
suspend fun delete(note: NoteEntity): Int
```

Room dùng primary key của `note` để xóa. Khi không có hàng tương ứng, kết quả thường là `0`. Nếu bạn đã có entity trong màn hình, phương thức này tiện lợi; **không** cần truyền đầy đủ mọi cột để xác định ID vì primary key là điều kiện đối chiếu.

### 8.2. DELETE theo ID

```kotlin
@Query("DELETE FROM notes WHERE id = :id")
suspend fun hardDeleteById(id: String): Int
```

Khi chỉ có ID và muốn xóa **vật lý** khỏi database, một câu `@Query(DELETE ...)` rõ ràng. Hai cách cùng có thể xóa hàng; không cần gọi cả hai.

**Khi nào nên xóa vật lý?** Ví dụ dữ liệu chỉ cục bộ, item tạm thời không cần khôi phục, hoặc sau khi quy trình xóa đã hoàn tất theo chính sách retention. Khi cần Undo/đồng bộ offline, xóa ngay hàng có thể làm mất metadata quan trọng.

### 8.3. Xóa mềm: ẩn khỏi UI nhưng giữ dấu

```kotlin
@Query(
    "UPDATE notes SET " +
    "deletedAtEpochMs = :nowEpochMs, " +
    "updatedAtEpochMs = :nowEpochMs, revision = revision + 1 " +
    "WHERE id = :id AND deletedAtEpochMs IS NULL"
)
suspend fun softDeleteById(
    id: String,
    nowEpochMs: Long
): Int
```

Sau lần xóa mềm thành công:
- hàng vẫn tồn tại trong bảng `notes`;
- `deletedAtEpochMs` không còn null;
- `observeVisibleNotes` và `searchVisibleNotes` không trả nó;
- `revision` tăng một lần;
- gọi lại soft delete với ID đó trả `0`, không tăng revision tiếp.

**Xóa mềm không tự đồng bộ.** Nếu app có nhiều thiết bị, repository còn phải ghi một **outbox operation trong cùng transaction** với thay đổi `deletedAtEpochMs`. WorkManager gửi operation lên API, server công bố tombstone/change event để thiết bị khác cũng xóa. Đừng hiểu cột nullable này là toàn bộ giải pháp đồng bộ.

### 8.4. Hard delete và soft delete khác gì?

| Điều kiện | Hard delete | Soft delete |
| --- | --- | --- |
| Hàng còn trong Room | Không | Có |
| Cần lọc khi SELECT | Không | Có, `deletedAtEpochMs IS NULL` |
| Có thể phục hồi cục bộ chỉ từ metadata còn giữ | Không | Có thể, nếu policy cho phép và dữ liệu còn |
| Có sẵn dấu để gửi lệnh xóa sau offline | Thường không | Có thể, **nhưng phải có outbox/transaction** |
| Có thể bị stale update làm “sống lại” | Có thể với `@Upsert` | Có thể với `@Update` ghi full entity không có điều kiện |
| Lưu trữ dài hạn | Giải phóng hàng | Cần retention/purge sau khi đồng bộ |

## 9. Tìm ghi chú: SELECT, WHERE, LIKE và sắp xếp

DAO thường cần ít nhất ba loại truy vấn:

1. **Theo ID** để màn hình chi tiết mở đúng note.
2. **Danh sách** để Compose hiển thị toàn bộ note hợp lệ.
3. **Theo từ khóa** để lọc tiêu đề/nội dung.

### 9.1. Tìm một ghi chú theo ID

```kotlin
@Query("SELECT * FROM notes WHERE id = :id LIMIT 1")
suspend fun findById(id: String): NoteEntity?
```

`:id` là tham số Room bind vào SQL, **không** phải nối chuỗi SQL bằng tay. `LIMIT 1` nhắc rằng bạn chỉ cần một hàng; khi `id` là primary key, truy vấn vốn đã tối đa một kết quả.

Nếu không có note, phương thức trả `null`. Không ép nullable thành non-null bằng `!!` trong ViewModel mà không có chính sách xử lý “ghi chú không tồn tại”.

### 9.2. Quan sát danh sách bằng Flow

```kotlin
@Query(
    "SELECT * FROM notes WHERE deletedAtEpochMs IS NULL " +
    "ORDER BY updatedAtEpochMs DESC, id ASC"
)
fun observeVisibleNotes(): Flow<List<NoteEntity>>
```

- Khi collector subscribe, Room chạy SELECT và phát danh sách hiện tại.
- Khi bảng `notes` bị invalidated do thay đổi, Room có thể chạy lại query và phát danh sách mới.
- `ORDER BY updatedAtEpochMs DESC`: note sửa gần đây lên đầu.
- `id ASC`: tie-break để sắp xếp **ổn định** khi hai hàng có cùng thời gian.
- `deletedAtEpochMs IS NULL`: không hiển thị note đã xóa mềm.

Room observable queries theo dõi **table invalidation**, vì vậy một thay đổi ở hàng không nằm trong kết quả **cũng có thể** khiến truy vấn chạy lại. Dùng `distinctUntilChanged()` sau ánh xạ nếu muốn giảm render không cần thiết; nó không thay thế query/index tối ưu.

### 9.3. Tìm theo từ khóa literal

Nhiều ví dụ viết:

```kotlin
@Query("SELECT * FROM notes WHERE title LIKE '%' || :query || '%'")
fun naiveSearch(query: String): Flow<List<NoteEntity>>
```

Cách này **an toàn hơn nối SQL thủ công về mặt SQL injection** vì Room bind `:query`, nhưng có một khác biệt nghiệp vụ: trong `LIKE`, ký tự `%` và `_` **là wildcard**. Người dùng gõ tìm `"100%"` mà không escape có thể nhận cả những note không chứa dấu phần trăm theo nghĩa đen.

Với tìm kiếm **chuỗi literal**, DAO chính sử dụng `ESCAPE '\\'` trong Kotlin string, tạo dấu `\` làm escape char ở SQLite:

```kotlin
@Query(
    "SELECT * FROM notes WHERE deletedAtEpochMs IS NULL " +
    "AND (title LIKE :pattern ESCAPE '\\' " +
    "OR body LIKE :pattern ESCAPE '\\') " +
    "ORDER BY updatedAtEpochMs DESC, id ASC"
)
fun searchVisibleNotes(pattern: String): Flow<List<NoteEntity>>
```

Repository phải biến text người dùng thành **pattern đã escape**, rồi mới đưa vào `:pattern`.

### 9.4. Escape %, _ và dấu backslash

```kotlin
fun makeContainsPattern(query: String): String = buildString {
    append('%')
    for (char in query.trim()) {
        if (char == '%' || char == '_' || char == '\\') {
            append('\\')
        }
        append(char)
    }
    append('%')
}
```

Ví dụ kết quả (**dấu `\` là ký tự thực trong pattern**, không phải biểu diễn JSON):
 
| Người dùng gõ | Pattern trước khi bind | Ý nghĩa |
| --- | --- | --- |
| `Room` | `%Room%` | Có chuỗi “Room” |
| `100%` | `%100\%%` | Có chuỗi literal “100%” |
| `task_1` | `%task\_1%` | Có chuỗi literal “task_1” |
| `C:\notes` | `%C:\\notes%` | Có chuỗi literal “C:\notes” |

**Ranh giới quan trọng:** `LIKE` thường không tìm tiếng Việt theo dạng bỏ dấu đầy đủ và case folding Unicode tùy ý. SQLite mặc định có quy tắc so sánh chữ hoa/thường hạn chế (chủ yếu ASCII), không tương đương công cụ tìm kiếm đa ngôn ngữ. Với tìm kiếm tiếng Việt không dấu, từ gốc/tách từ hoặc kho ghi chú lớn, xem `FTS` hoặc search index/normalization được thiết kế riêng.

### 9.5. Không tự nối SQL từ input người dùng

**Sai:**

```kotlin
// Không tạo RawQuery trực tiếp từ chuỗi input:
val sql = "SELECT * FROM notes WHERE title LIKE '%" + userText + "%'"
```

Đây vừa khiến câu SQL bị lỗi với dấu quote, vừa tạo nguy cơ injection nếu mang sang `rawQuery`. Đúng: viết `@Query` tĩnh, truyền `:pattern` bằng binding của Room.

**Phân biệt:** escape `%`/`_` để giải quyết wildcard semantics; parameter binding giải quyết giá trị đi vào SQL an toàn. Cần **cả hai** khi yêu cầu tìm chuỗi literal.

### 9.6. Tìm kiếm rỗng

Với `makeContainsPattern("")`, kết quả là `"%%"`; nó thường khớp mọi chuỗi không null. Trong repository, nên rõ ràng hơn:
- query trắng/rỗng → `observeVisibleNotes()`;
- query có chữ → `searchVisibleNotes(makeContainsPattern(query))`.

Điều này giúp semantics UI dễ giải thích và có đường truy vấn danh sách thường khi không tìm.

## 10. Khởi tạo NotesDatabase

Tạo `NotesDatabase.kt`:

```kotlin
package com.example.learning.notes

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

Trong một Application/repository setup, tạo database:

```kotlin
import android.content.Context
import androidx.room.Room

fun buildNotesDatabase(context: Context): NotesDatabase =
    Room.databaseBuilder(
        context.applicationContext,
        NotesDatabase::class.java,
        "notes.db"
    ).build()
```

**Đừng tạo database mới ở mỗi Composable hoặc mỗi ViewModel.** Với app một tiến trình, thường dùng **một instance** được cung cấp bởi dependency injection (Hilt `@Singleton`) hoặc một application-level container, sau đó inject `noteDao()` vào Repository.

### 10.1. Vì sao không cho phép main thread queries?

Room không khuyến nghị truy cập DB đồng bộ trên main thread; thao tác chặn có thể giật giao diện hoặc ANR. Với Kotlin:
- đọc/ghi một lần dùng `suspend`;
- quan sát danh sách dùng `Flow`;
- ViewModel gọi repository từ `viewModelScope`;
- Room xử lý query async theo cơ chế của mình.

**Không thêm `allowMainThreadQueries()` vào database production** để “sửa” lỗi. Nó che sai thiết kế luồng và có thể làm UI treo.

### 10.2. Schema version và migrations

`version = 1` mô tả schema ban đầu. Khi bạn thêm cột, đổi ràng buộc hay chỉnh bảng, cần tăng version và tạo migration/AutoMigration phù hợp. **Không** dùng `fallbackToDestructiveMigration()` bừa bãi cho ứng dụng ghi chú thật: nó có thể xóa dữ liệu người dùng nếu đường migration thiếu.

`exportSchema = true` hỗ trợ lưu schema để kiểm thử migration và kiểm soát thay đổi qua phiên bản. Để thực tế export, khai báo đường ra schema bằng Room Gradle Plugin hoặc KSP option theo tài liệu phiên bản dự án.

## 11. Repository: đóng gói quy tắc CRUD, không làm UI gọi DAO trực tiếp

DAO xử lý SQL; Repository xử lý **ý định nghiệp vụ** như “tiêu đề không được để trống”, “cấp ID mới”, “sửa dựa trên revision đã nhìn thấy” và “xóa mềm”.

Tạo `NotesRepository.kt`. Các mapper và helper dùng cùng file/package; `makeContainsPattern` được định nghĩa một lần ở mục 9.4:

```kotlin
package com.example.learning.notes

import java.util.UUID
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map

data class Note(
    val id: String,
    val title: String,
    val body: String,
    val revision: Long,
    val updatedAtEpochMs: Long
)

private fun NoteEntity.toNote() = Note(
    id = id,
    title = title,
    body = body,
    revision = revision,
    updatedAtEpochMs = updatedAtEpochMs
)

sealed interface EditNoteResult {
    data object Saved : EditNoteResult
    data object MissingOrStale : EditNoteResult
}

class NotesRepository(
    private val dao: NoteDao,
    private val nowMillis: () -> Long = System::currentTimeMillis,
    private val newId: () -> String = { UUID.randomUUID().toString() }
) {
    fun observeNotes(): Flow<List<Note>> =
        dao.observeVisibleNotes()
            .map { rows -> rows.map { it.toNote() } }
            .distinctUntilChanged()

    fun searchNotes(query: String): Flow<List<Note>> {
        val normalized = query.trim()
        val rows = if (normalized.isBlank()) {
            dao.observeVisibleNotes()
        } else {
            dao.searchVisibleNotes(makeContainsPattern(normalized))
        }
        return rows
            .map { list -> list.map { it.toNote() } }
            .distinctUntilChanged()
    }

    suspend fun createNote(title: String, body: String): String {
        val cleanTitle = title.trim()
        require(cleanTitle.isNotEmpty()) {
            "Tiêu đề ghi chú không được để trống"
        }
        val now = nowMillis()
        val id = newId()

        dao.insert(
            NoteEntity(
                id = id,
                title = cleanTitle,
                body = body,
                createdAtEpochMs = now,
                updatedAtEpochMs = now
            )
        )
        return id
    }

    suspend fun updateNote(
        id: String,
        expectedRevision: Long,
        title: String,
        body: String
    ): EditNoteResult {
        val cleanTitle = title.trim()
        require(cleanTitle.isNotEmpty()) {
            "Tiêu đề ghi chú không được để trống"
        }

        val affected = dao.updateTextIfRevisionMatches(
            id = id,
            expectedRevision = expectedRevision,
            title = cleanTitle,
            body = body,
            nowEpochMs = nowMillis()
        )

        return if (affected == 1) {
            EditNoteResult.Saved
        } else {
            EditNoteResult.MissingOrStale
        }
    }

    suspend fun deleteNote(id: String): Boolean =
        dao.softDeleteById(id, nowMillis()) == 1

    suspend fun loadNote(id: String): Note? =
        dao.findById(id)
            ?.takeIf { it.deletedAtEpochMs == null }
            ?.toNote()
}
```

**Đọc kỹ điểm thiết kế:**
- Repository chọn **xóa mềm** để về sau có thể thêm outbox.
- `updateNote` dùng `expectedRevision` lấy từ bản người dùng đã mở, không tự tải revision mới ngay trước UPDATE; nếu tự lấy revision mới thì mục tiêu phát hiện stale edit bị vô hiệu.
- `nowMillis` và `newId` được inject dưới dạng lambda có mặc định, giúp test sinh dữ liệu xác định. Với Hilt thực tế, thay chúng bằng interface `Clock/IdGenerator` được bind rõ; không ngầm kỳ vọng Hilt tự inject một function type tùy ý.
- `distinctUntilChanged()` tránh phát trùng danh sách theo `equals` sau map.
- `loadNote` không trả note đã xóa mềm, dù `findById` ở DAO vẫn đọc được hàng đó.

**Giới hạn:** Đây là repository **local-first đơn thiết bị**, chưa ghi đồng bộ server. Ở sản phẩm offline-first thật, cần mở rộng xóa thành **transaction cập nhật note + outbox operation** và làm tương tự với yêu cầu tạo/sửa offline.

### 11.1. Kết quả update phải được xử lý

Nếu Repository trả `MissingOrStale`, ViewModel/UI cần:
1. Cho biết ghi chú đã thay đổi hoặc không còn tồn tại.
2. Giữ bản nháp người dùng đang sửa, tránh mất nội dung.
3. Cho phép tải bản mới và so sánh hoặc tạo một ghi chú sao chép mới theo lựa chọn người dùng.
4. Không ghi đè dữ liệu vừa sửa ở nơi khác bằng `@Upsert` một cách tự động.

**Không dùng** `affected = 0` như một dấu hiệu “lưu thành công nhưng không có gì thay đổi”, vì với câu `UPDATE ... WHERE revision` của bài nó có thể là conflict thực sự.

### 11.2. Tách Entity khỏi UI model có bắt buộc không?

Không phải app nào cũng cần lớp `Note` riêng. Nhưng ở dự án có backend/Room và UI, mapper giúp:
- không lộ `deletedAtEpochMs`, persistence annotations hoặc cột sync lên UI;
- thay đổi schema mà ít tác động tới Compose;
- kiểm soát field nhạy cảm, validation và domain semantics.

Đây là lựa chọn kiến trúc hợp lý, không phải yêu cầu compile của Room.

## 12. ViewModel và Compose: từ event đến DAO

### 12.1. ViewModel làm cầu nối giữa UI và Repository

Tạo `NotesViewModel.kt`. Ví dụ nhận Repository qua constructor; ứng dụng có thể cấp qua Hilt hoặc ViewModel factory do dự án quản lý.

```kotlin
package com.example.learning.notes

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

class NotesViewModel(
    private val repository: NotesRepository
) : ViewModel() {

    private val _searchText = MutableStateFlow("")
    val searchText: StateFlow<String> = _searchText.asStateFlow()

    private val _errorMessage = MutableStateFlow<String?>(null)
    val errorMessage = _errorMessage.asStateFlow()

    @OptIn(ExperimentalCoroutinesApi::class)
    val notes: StateFlow<List<Note>> = searchText
        .flatMapLatest { query ->
            repository.searchNotes(query)
        }
        .stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = emptyList()
        )

    fun onSearchTextChanged(value: String) {
        _searchText.value = value
    }

    fun createNote(title: String, body: String) {
        viewModelScope.launch {
            try {
                repository.createNote(title, body)
                _errorMessage.value = null
            } catch (error: IllegalArgumentException) {
                _errorMessage.value =
                    error.message ?: "Dữ liệu ghi chú không hợp lệ"
            } catch (error: android.database.SQLException) {
                _errorMessage.value = "Không thể thêm ghi chú"
            }
        }
    }

    fun deleteNote(id: String) {
        viewModelScope.launch {
            try {
                val deleted = repository.deleteNote(id)
                if (!deleted) {
                    _errorMessage.value =
                        "Ghi chú đã được xóa hoặc không còn tồn tại"
                } else {
                    _errorMessage.value = null
                }
            } catch (error: android.database.SQLException) {
                _errorMessage.value = "Không thể xóa ghi chú"
            }
        }
    }

    fun updateNote(
        id: String,
        expectedRevision: Long,
        title: String,
        body: String
    ) {
        viewModelScope.launch {
            try {
                when (
                    repository.updateNote(
                        id, expectedRevision, title, body
                    )
                ) {
                    EditNoteResult.Saved -> {
                        _errorMessage.value = null
                    }
                    EditNoteResult.MissingOrStale -> {
                        _errorMessage.value =
                            "Ghi chú đã thay đổi hoặc không còn tồn tại"
                    }
                }
            } catch (error: IllegalArgumentException) {
                _errorMessage.value =
                    error.message ?: "Tiêu đề không hợp lệ"
            } catch (error: android.database.SQLException) {
                _errorMessage.value = "Không thể lưu thay đổi"
            }
        }
    }
}
```

**Hai vòng đời khác nhau:**
- `viewModelScope` hủy coroutine khi ViewModel bị clear.
- `Room Flow` phát dữ liệu khi bảng được invalidated; ViewModel chuyển luồng dữ liệu thành `StateFlow` quan sát được.
- `SharingStarted.WhileSubscribed(5_000)` giữ upstream trong khoảng ngắn sau khi không còn UI subscriber, tránh phải chạy query nền không cần thiết quá lâu.
- **Không** lấy `NotesRepository` bằng cách tạo lại database trong hàm `createNote`; dependency nên được cung cấp từ container cấp Application.

**Giới hạn của khung:** Code bắt một số lỗi validation/database phổ biến để minh họa. Ứng dụng thật nên có kiểu `Result`/`UiState` rõ ràng cho thành công, loading và xung đột, kiểm tra cancellation, xử lý lỗi I/O/đầy bộ nhớ, và chỉ đưa thông báo phù hợp lên UI. Không dùng `catch (Exception)` rồi âm thầm nuốt `CancellationException`.

### 12.2. Tìm kiếm theo luồng thay vì gọi query lúc render

`searchText` là `MutableStateFlow`. `flatMapLatest` chuyển sang Room Flow mới mỗi khi người dùng đổi query; collector cũ được hủy khi query mới đến.

```text
Người dùng gõ "Ro"
  -> searchText = "Ro"
  -> repository.searchNotes("Ro")
  -> DAO searchVisibleNotes("%Ro%")

Người dùng gõ thêm "om"
  -> searchText = "Room"
  -> chuyển sang query "%Room%"
  -> collector query cũ bị hủy
  -> danh sách mới phát tới StateFlow
  -> Compose vẽ lại
```

Dù Room hỗ trợ thao tác async, nhiều truy vấn khi người dùng gõ nhanh vẫn tạo tải không cần thiết. Đối với tập dữ liệu lớn, có thể dùng `debounce` trước `flatMapLatest` (ví dụ 200–300 ms, tùy UX) và `distinctUntilChanged` cho query. Không coi giá trị debounce cụ thể là quy tắc bắt buộc.

### 12.3. Composable dùng state từ ViewModel

Ví dụ `NotesScreen.kt`:

```kotlin
package com.example.learning.notes

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NotesScreen(
    viewModel: NotesViewModel,
    modifier: Modifier = Modifier
) {
    val notes by viewModel.notes.collectAsStateWithLifecycle()
    val searchText by viewModel.searchText.collectAsStateWithLifecycle()
    val error by viewModel.errorMessage.collectAsStateWithLifecycle()

    var draftTitle by rememberSaveable { mutableStateOf("") }
    var draftBody by rememberSaveable { mutableStateOf("") }

    Column(
        modifier = modifier
            .fillMaxSize()
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        OutlinedTextField(
            value = searchText,
            onValueChange = viewModel::onSearchTextChanged,
            label = { Text("Tìm ghi chú") },
            modifier = Modifier.fillMaxWidth()
        )

        OutlinedTextField(
            value = draftTitle,
            onValueChange = { draftTitle = it },
            label = { Text("Tiêu đề ghi chú mới") },
            modifier = Modifier.fillMaxWidth()
        )

        OutlinedTextField(
            value = draftBody,
            onValueChange = { draftBody = it },
            label = { Text("Nội dung") },
            modifier = Modifier.fillMaxWidth()
        )

        Button(
            onClick = {
                viewModel.createNote(draftTitle, draftBody)
            },
            enabled = draftTitle.isNotBlank()
        ) {
            Text("Thêm ghi chú")
        }

        error?.let { Text(it) }

        LazyColumn(
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            items(items = notes, key = { it.id }) { note ->
                Column(modifier = Modifier.fillMaxWidth()) {
                    Text(note.title)
                    Text(note.body, maxLines = 2)
                    Button(onClick = { viewModel.deleteNote(note.id) }) {
                        Text("Xóa")
                    }
                }
            }
        }
    }
}
```

Đây là màn hình tối giản cho **thêm – tìm – xóa mềm**. Khi Room phát danh sách mới, Compose recompose tự động, **không** có câu lệnh SELECT trực tiếp trong thân composable. Danh sách dùng `key = note.id` để Compose xác định từng item ổn định.

**Hạn chế có chủ đích:** Ví dụ không tự xóa hai ô nháp sau khi thêm thành công, bởi `createNote()` trong ViewModel hiện không trả trạng thái xác nhận. Ứng dụng thật nên đưa kết quả tạo vào UI state/event hoặc yêu cầu ViewModel quản lý form state, rồi chỉ xóa form **sau khi xác nhận lưu thành công**. Không xóa text ngay khi nhấn nút nếu có thể xảy ra lỗi database.

### 12.4. Màn hình sửa: phải giữ revision mà người dùng đã thấy

Một màn hình edit có thể nhận đối tượng Note và callback lưu:

```kotlin
@Composable
fun NoteEditForm(
    note: Note,
    onSave: (
        id: String,
        expectedRevision: Long,
        title: String,
        body: String
    ) -> Unit
) {
    var title by rememberSaveable(note.id) {
        mutableStateOf(note.title)
    }
    var body by rememberSaveable(note.id) {
        mutableStateOf(note.body)
    }

    // Revision lúc phiên sửa bắt đầu, không tự nâng theo Flow từ DB.
    val expectedRevision = rememberSaveable(note.id) {
        note.revision
    }

    Column {
        OutlinedTextField(
            value = title,
            onValueChange = { title = it },
            label = { Text("Tiêu đề") }
        )
        OutlinedTextField(
            value = body,
            onValueChange = { body = it },
            label = { Text("Nội dung") }
        )
        Button(
            onClick = {
                onSave(note.id, expectedRevision, title, body)
            },
            enabled = title.isNotBlank()
        ) {
            Text("Lưu thay đổi")
        }
    }
}
```

Mẫu này **giữ revision ban đầu của phiên sửa** để một thay đổi đồng thời không được âm thầm chấp nhận. Sau khi nhận `EditNoteResult.Saved`, UI nên **đóng phiên edit hoặc khởi tạo phiên mới** với revision mới; nếu cứ dùng revision cũ cho lần lưu thứ hai, lần đó sẽ bị coi là stale. Nếu người dùng có một bản nháp dài và dữ liệu nguồn được cập nhật từ nơi khác, UI cần chính sách so sánh/merge, không tự thay toàn bộ text họ đang gõ.

### 12.5. Kết nối ViewModel với ứng dụng

Mẫu này không khởi tạo ViewModel trực tiếp trong composable. Với ứng dụng dùng Hilt, cấu hình module cung cấp `NotesDatabase` singleton, `NoteDao`, `NotesRepository` rồi inject ViewModel bằng `@HiltViewModel` và `hiltViewModel()`. Không thêm cả một cấu hình Hilt mới vào code đang có nếu dự án đã quản lý dependency.

Với dự án chưa dùng Hilt, viết `ViewModelProvider.Factory` nhận repository được tạo **một lần** từ application-level container. Không gọi:

```kotlin
@Composable
fun BadNotesScreen(context: android.content.Context) {
    // SAI: DB và Repository không nên được tạo mỗi lần recompose.
    val database = buildNotesDatabase(context)
    val repository = NotesRepository(database.noteDao())
}
```

Đoạn sai chỉ minh họa anti-pattern, không dùng trong app. `RoomDatabase` nên được giữ theo application scope và đóng đúng khi cần (không phải sau mỗi màn hình).

## 13. Truy vấn nâng cao: phân trang, FTS và chọn đúng index

### 13.1. LIMIT/OFFSET để hiểu phân trang

Khi danh sách dài, không nên tải mọi note chỉ để hiển thị 20 hàng đầu. Một truy vấn phân trang đơn giản:

```kotlin
@Query(
    "SELECT * FROM notes WHERE deletedAtEpochMs IS NULL " +
    "ORDER BY updatedAtEpochMs DESC, id ASC " +
    "LIMIT :limit OFFSET :offset"
)
suspend fun loadVisiblePage(
    limit: Int,
    offset: Int
): List<NoteEntity>
```

Đây là method **bổ sung tùy chọn** trong `NoteDao` ở mục 5, không cần để chạy ví dụ cơ bản.

Cần validation:
- `limit` nên được giới hạn hợp lý (ví dụ 20–100 trong sản phẩm này);
- `offset` không được âm;
- `ORDER BY` có tie-break ổn định;
- khi người dùng thêm/sửa/xóa trong lúc lật trang, OFFSET có thể khiến item bị lặp hoặc bị bỏ sót. Với data thay đổi thường xuyên, cân nhắc **Paging 3** hoặc keyset pagination.

### 13.2. FTS cho tìm kiếm văn bản lớn

Khi có hàng chục nghìn ghi chú, `LIKE "%term%"` có thể quét nhiều hàng và không dùng b-tree index đơn giản cho prefix wildcard. Room hỗ trợ tích hợp **SQLite Full-Text Search (FTS)** để lập chỉ mục nội dung, nhưng:
- FTS có cú pháp `MATCH` riêng và cách token hóa khác `LIKE`;
- tiếng Việt, dấu, tách từ và case folding cần kiểm tra tokenizer/normalization phù hợp;
- cập nhật bảng FTS, liên kết với bảng entity thường và migration phải được thiết kế;
- không chuyển thẳng input chưa kiểm soát thành biểu thức MATCH phức tạp mà không xét syntax/query parser.

**Đối với vài trăm ghi chú**, `LIKE` có thể đủ nếu benchmark chấp nhận được. Chọn FTS từ yêu cầu tìm kiếm và số lượng dữ liệu thực tế, không chỉ vì tên công nghệ nghe mạnh hơn.

### 13.3. Index và sort

`Index(updatedAtEpochMs)` có thể giúp một phần truy vấn theo cột thời gian, nhưng câu query vừa lọc `deletedAtEpochMs` vừa sắp xếp hai cột có thể cần index tổng hợp để tối ưu trên dữ liệu lớn. Bạn có thể dùng SQLite `EXPLAIN QUERY PLAN` trên bản database thử nghiệm để xem index nào được sử dụng.

Không thêm index tùy tiện: mỗi lần INSERT/UPDATE/DELETE cần cập nhật index liên quan, làm tăng chi phí ghi và kích thước file.

### 13.4. Truy vấn một lần và quan sát khác nhau thế nào?

```kotlin
// Một snapshot:
val snapshot = noteDao.findById("n-room")

// Một luồng thay đổi:
val flow: Flow<NoteEntity?> = noteDao.observeById("n-room")
```

`findById` là hàm `suspend` một lần, thích hợp khi cần kiểm tra trước thao tác. `observeById` có thể được collect suốt vòng đời ViewModel/UI để cập nhật nội dung khi Room thay đổi. Khi note bị xóa vật lý, Flow có thể phát null; khi xóa mềm, `observeById` vẫn phát entity với `deletedAtEpochMs != null` vì truy vấn **không lọc** cột này. Nếu trang chi tiết chỉ muốn note đang tồn tại, cần query `WHERE deletedAtEpochMs IS NULL` hoặc lọc theo domain policy ở repository.

## 14. Transaction: khi một thao tác nghiệp vụ cần nhiều câu SQL

Một `@Insert` hay một câu `@Query(UPDATE)` đơn lẻ đã là một operation SQL; nhưng nghiệp vụ có thể cần **nhiều thao tác phải thành công cùng nhau**. Ví dụ tạo ghi chú rồi ghi activity log, hoặc xóa mềm rồi ghi outbox cho đồng bộ.

### 14.1. Trường hợp tạo ghi chú và nhật ký

Giả sử khi người dùng tạo note, backend/analytics của sản phẩm muốn ghi một bảng `note_events` trong Room. Nếu:
1. insert note thành công;
2. app crash trước insert event;

thì hai bảng có thể lệch. Dùng transaction ở tầng repository hoặc DAO nếu cả hai query thuộc cùng database.

### 14.2. Xóa mềm và ghi outbox trong cùng transaction

Ở ứng dụng có nhiều thiết bị, chỉ `softDeleteById` là chưa đủ. Khi offline, bạn cần ghi operation `DELETE(noteId, operationId, expectedRevision)` để WorkManager gửi sau này.

Ví dụ kiến trúc với `RoomDatabase.withTransaction`:

```kotlin
import androidx.room.withTransaction

suspend fun requestDeleteForSync(
    database: NotesDatabase,
    noteDao: NoteDao,
    outboxDao: DeleteOutboxDao,
    noteId: String,
    nowEpochMs: Long,
    operationId: String
): Boolean = database.withTransaction {
    val note = noteDao.findById(noteId) ?: return@withTransaction false
    if (note.deletedAtEpochMs != null) {
        return@withTransaction false
    }

    val affected = noteDao.softDeleteById(noteId, nowEpochMs)
    if (affected != 1) {
        return@withTransaction false
    }

    outboxDao.insert(
        DeleteOutboxOperation(
            operationId = operationId,
            noteId = noteId,
            expectedRevision = note.revision
        )
    )
    true
}
```

`DeleteOutboxDao` và `DeleteOutboxOperation` là **các kiểu minh họa của phần mở rộng đồng bộ**, không có trong database đơn thiết bị được định nghĩa ở mục 10. Khi thực hiện bài mở rộng, bạn phải khai báo entity, DAO và thêm entity vào `@Database` cùng migrations phù hợp. Đoạn này cho thấy **ranh giới transaction**; không chép nguyên vào project demo mà chưa bổ sung các kiểu đó.

**Vì sao cần transaction?** Nếu ghi xóa mềm thành công nhưng insert outbox thất bại, transaction rollback cả hai; UI không tuyên bố đã xóa local khi hệ thống không có đường gửi ý định lên server.

Đừng giữ transaction mở trong lúc gọi HTTP API. Transaction nên chỉ bao trùm các thay đổi Room cục bộ; mạng có độ trễ và thất bại độc lập, được điều phối bởi worker/repository.

### 14.3. @Transaction ở DAO

Trong một `abstract class @Dao`, bạn cũng có thể đặt hàm `@Transaction open suspend fun ...` để gọi nhiều phương thức DAO con. Khi logic liên quan nhiều DAO trong cùng database, `database.withTransaction { ... }` ở repository thường dễ biểu diễn hơn.

Khi nào cần `@Transaction` cho **SELECT**? Ví dụ trả một object có `@Relation` qua nhiều query, nên bảo đảm các query liên quan nhìn thấy dữ liệu nhất quán. Một `SELECT` đơn lẻ không cần tự bọc transaction chỉ vì nó dùng Room.

## 15. Kiểm thử DAO bằng Room in-memory database

Đừng chỉ kiểm tra giao diện có thêm/xóa được note. Một DAO đúng còn phải:
- trả `0` khi update/delete không có hàng;
- không ghi đè bản sửa stale;
- xử lý query trống và ký tự đặc biệt của `LIKE`;
- không hiển thị ghi chú đã xóa mềm;
- giữ dữ liệu khi query Flow được thu thập lại;
- không làm hỏng hàng tồn tại khi insert ID trùng.

**Kiểm thử cơ sở dữ liệu trên emulator/thiết bị** được Android Developers khuyến nghị, vì bạn đang kiểm tra SQLite thực và code do Room sinh.

### 15.1. Thiết lập in-memory test

Dùng `src/androidTest/java/com/example/learning/notes/NoteDaoTest.kt`, cùng package với entity/DAO. Cần các dependency:
- `androidx.room:room-testing`;
- `androidx.test:core` / `androidx.test.ext:junit`;
- JUnit 4, test runner AndroidX;
- `kotlinx-coroutines-test` nếu dùng `runTest`.

```kotlin
package com.example.learning.notes

import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NoteDaoTest {
    private lateinit var database: NotesDatabase
    private lateinit var dao: NoteDao

    @Before
    fun setup() {
        val context = ApplicationProvider.getApplicationContext<Context>()
        database = Room.inMemoryDatabaseBuilder(
            context,
            NotesDatabase::class.java
        ).build()
        dao = database.noteDao()
    }

    @After
    fun cleanup() {
        database.close()
    }

    private fun note(
        id: String,
        title: String = "Kotlin",
        body: String = "Ôn tập",
        updatedAt: Long = 1_000L
    ): NoteEntity = NoteEntity(
        id = id,
        title = title,
        body = body,
        createdAtEpochMs = 1_000L,
        updatedAtEpochMs = updatedAt
    )

    @Test
    fun insertAndReadById() = runTest {
        dao.insert(note("n-1", title = "Room DAO"))
        val saved = dao.findById("n-1")

        assertNotNull(saved)
        assertEquals("Room DAO", saved?.title)
        assertEquals(1, dao.countVisible())
    }

    @Test
    fun missingIdReturnsNullAndZeroAffectedRows() = runTest {
        assertNull(dao.findById("missing"))
        assertEquals(0, dao.hardDeleteById("missing"))
        assertEquals(
            0,
            dao.updateTextIfRevisionMatches(
                "missing", 0L, "A", "B", 2_000L
            )
        )
    }

    @Test
    fun updateRequiresExpectedRevision() = runTest {
        dao.insert(note("n-1"))

        val first = dao.updateTextIfRevisionMatches(
            id = "n-1",
            expectedRevision = 0L,
            title = "Kotlin nâng cao",
            body = "Flow",
            nowEpochMs = 2_000L
        )
        val stale = dao.updateTextIfRevisionMatches(
            id = "n-1",
            expectedRevision = 0L,
            title = "Ghi đè sai",
            body = "Không nên lưu",
            nowEpochMs = 3_000L
        )

        assertEquals(1, first)
        assertEquals(0, stale)
        assertEquals("Kotlin nâng cao", dao.findById("n-1")?.title)
        assertEquals(1L, dao.findById("n-1")?.revision)
    }

    @Test
    fun softDeleteHidesNoteWithoutRemovingRow() = runTest {
        dao.insert(note("n-1"))

        assertEquals(1, dao.softDeleteById("n-1", 4_000L))
        assertEquals(0, dao.softDeleteById("n-1", 5_000L))
        assertTrue(dao.observeVisibleNotes().first().isEmpty())

        val deleted = dao.findById("n-1")
        assertNotNull(deleted)
        assertEquals(4_000L, deleted?.deletedAtEpochMs)
        assertEquals(1L, deleted?.revision)
    }

    @Test
    fun hardDeleteRemovesRowCompletely() = runTest {
        val item = note("n-1")
        dao.insert(item)

        assertEquals(1, dao.delete(item))
        assertNull(dao.findById("n-1"))
        assertEquals(0, dao.hardDeleteById("n-1"))
    }

    @Test
    fun searchTreatsPercentAndUnderscoreAsLiteral() = runTest {
        dao.insert(note("n-a", "Tiến độ 100%", "Kotlin"))
        dao.insert(note("n-b", "task_1", "Compose"))
        dao.insert(note("n-c", "taskA1", "Room"))

        val percentMatches = dao
            .searchVisibleNotes(makeContainsPattern("100%"))
            .first()
        val underscoreMatches = dao
            .searchVisibleNotes(makeContainsPattern("task_1"))
            .first()

        assertEquals(listOf("n-a"), percentMatches.map { it.id })
        assertEquals(listOf("n-b"), underscoreMatches.map { it.id })
    }

    @Test
    fun visibleListUsesDescendingTimeOrderWithIdTieBreak() = runTest {
        dao.insert(note("n-b", "B", updatedAt = 2_000L))
        dao.insert(note("n-a", "A", updatedAt = 2_000L))
        dao.insert(note("n-old", "C", updatedAt = 1_000L))

        val ids = dao.observeVisibleNotes()
            .first()
            .map { it.id }

        assertEquals(listOf("n-a", "n-b", "n-old"), ids)
    }
}
```

**Cách đọc test:**
- `insertAndReadById`: có thể thêm và tìm đúng hàng.
- `missingIdReturnsNullAndZeroAffectedRows`: không crash với ID không tồn tại; cập nhật/xóa báo `0`.
- `updateRequiresExpectedRevision`: một bản sửa cũ không ghi đè bản mới.
- `softDeleteHidesNoteWithoutRemovingRow`: xóa mềm lọc khỏi UI nhưng giữ dấu trong DB.
- `hardDeleteRemovesRowCompletely`: `@Delete` xóa vật lý thật.
- `searchTreatsPercentAndUnderscoreAsLiteral`: test trúng lỗi wildcard khi người dùng gõ ký tự đặc biệt.
- `visibleListUsesDescendingTimeOrderWithIdTieBreak`: thứ tự có định nghĩa rõ.

**Lưu ý chạy test:** Các test dùng Room in-memory và `runTest` không yêu cầu Activity. Tùy phiên bản thư viện kiểm thử, import hoặc cách xây database có thể thay đổi; xem hướng dẫn chính thức cho phiên bản dự án. Đoạn `assertFalse` được import để minh họa kiểm tra phổ biến nhưng không dùng ở test này; IDE có thể tự xóa import thừa.

### 15.2. Kiểm thử Flow phát giá trị mới

Các test ở mục 15.1 dùng `first()` sau mỗi thao tác, xác nhận **kết quả query hiện tại**; chúng chưa chứng minh một collector **đang chạy** nhận đủ thay đổi.

Một test observable cần:
1. Bắt đầu collect `observeVisibleNotes()` trong coroutine có lifecycle test;
2. Ghi note mới;
3. Chờ emission tương ứng bằng cơ chế test Flow thích hợp (ví dụ Turbine hoặc channel kết hợp timeout);
4. Sửa và xóa mềm;
5. Xác nhận các danh sách nhận được theo nội dung — không dựa vào số emissions chính xác nếu Room có thể invalidated nhiều lần.

Không dùng `Thread.sleep(1000)` để “chờ cho Room kịp phát” trong unit/instrumented tests; test cần đồng bộ hóa dựa trên tín hiệu/điều kiện hoặc helper của thư viện.

### 15.3. Kiểm thử conflict và transaction

Ngoài các test sẵn có, nên thêm:
- insert hai hàng cùng ID với `ABORT` và xác nhận lần thứ hai không phá dữ liệu lần đầu;
- khi update một entity đã xóa mềm, `updateTextIfRevisionMatches` phải trả `0`;
- giả lập thất bại khi ghi outbox và xác nhận transaction rollback cả cờ deleted;
- một repository test với `nowMillis = { 2_000L }`, `newId = { "fixed-id" }` để thời điểm/ID không phụ thuộc môi trường;
- nhiều phiên edit đồng thời cùng revision, chỉ một cập nhật thắng.

### 15.4. Debug bằng Database Inspector

Android Studio **App Inspection → Database Inspector** cho phép xem bảng `notes` trên emulator/thiết bị phù hợp và chạy SELECT thử nghiệm, ví dụ:

```sql
SELECT id, title, revision, deletedAtEpochMs
FROM notes
ORDER BY updatedAtEpochMs DESC, id ASC;
```

Sau khi bấm “Xóa” trong app, hàng vẫn tồn tại với `deletedAtEpochMs` khác null. Nếu bạn chỉ nhìn `observeVisibleNotes`, nó biến mất do điều kiện `WHERE`; đây là hành vi **được thiết kế**, không phải lỗi DELETE.

Đừng chỉnh trực tiếp database production bằng công cụ debug. Khi test xong, xóa dữ liệu thử nghiệm trong môi trường phát triển theo quy trình của nhóm.

## 16. Các lỗi Room DAO thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `Cannot find implementation for NotesDatabase` | Room compiler/KSP chưa hoạt động, module Gradle chưa cấu hình đúng | Kiểm tra KSP plugin, `room-compiler` và version Kotlin/AGP |
| `no such table: notes` | Tên bảng trong SQL sai, schema/migration thiếu | Kiểm tra `@Entity(tableName="notes")` và `@Database(entities=...)` |
| `no such column` | SQL dùng tên property không tồn tại trong SQLite schema | Xác nhận tên cột và `@ColumnInfo(name=...)` nếu có |
| Insert cùng ID ném constraint exception | `@PrimaryKey` trùng và `ABORT` | Cấp ID mới hoặc thiết kế upsert đúng nghiệp vụ |
| `@Update` trả 0 | Không có hàng cùng primary key | Kiểm tra ID và chính sách báo lỗi |
| `@Update` làm mất bản sửa mới | Ghi toàn entity từ snapshot cũ | UPDATE có `WHERE revision=:expectedRevision` |
| Note xóa mềm vẫn hiện | Query thiếu `deletedAtEpochMs IS NULL` | Thêm điều kiện vào mọi danh sách visible |
| Note xóa rồi “sống lại” | `@Upsert` hoặc `@Update` ghi snapshot cũ có deletedAt null | Kiểm soát version và chính sách restore |
| Tìm `100%` lại match quá nhiều | Không escape `%` wildcard | Tạo pattern literal và `ESCAPE` |
| Tìm tiếng Việt không dấu không ra | `LIKE`/collation không hỗ trợ normalization mong muốn | Thiết kế FTS/search index riêng và kiểm thử locale |
| Tìm kiếm bị chậm khi dữ liệu lớn | `LIKE "%...%"` phải quét nhiều hàng | Cân nhắc FTS, giới hạn kết quả, debounce, profiling |
| Danh sách đổi thứ tự ngẫu nhiên | Query không có `ORDER BY` hoặc thiếu tie-break | Sắp xếp theo thời gian và ID ổn định |
| DAO bị gọi trực tiếp trên main thread kiểu blocking | Query thường không dùng async | Dùng `suspend`/`Flow`; không bật `allowMainThreadQueries` |
| Room Flow query chạy lại nhiều lần | Table invalidation, nhiều subscriber | `distinctUntilChanged`, chia sẻ Flow qua ViewModel |
| Xóa local nhưng thiết bị khác không biết | `@Delete` xóa mất hàng, không có operation/tombstone | Soft delete + outbox transaction + API sync |
| Test schema version mới làm mất note | Dùng destructive migration khi thiếu migration | Viết/test migration và giữ schema export |
| Crash khi gọi DB sau khi đóng | Database singleton bị `close()` trong lúc còn DAO/Flow | Quản lý vòng đời DB ở cấp Application, chỉ đóng trong test phù hợp |
| UI tự lưu/lặp thao tác khi recompose | Lệnh DAO đặt trong thân composable | Gọi Repository từ callback event/ViewModel |
| Tìm theo input không an toàn | Nối input thành SQL động | Dùng `@Query` với bind parameter, xử lý LIKE riêng |

**Mẹo chẩn đoán:** Mỗi lỗi nên phân thành **schema/compile**, **SQL/DAO semantics**, **lifecycle/async**, **repository business rule** hoặc **sync contract**. Không sửa SQL ngẫu nhiên nếu vấn đề thật là ViewModel gọi hai lần do sự kiện UI.

## 17. Bài thực hành: ứng dụng ghi chú Kotlin/Compose

### 17.1. Tình huống

Bạn xây dựng ứng dụng ghi chú để ôn tập Android. Ứng dụng có màn hình danh sách, form thêm, form sửa, nút xóa và ô tìm kiếm. Dữ liệu phải lưu trên thiết bị, không biến mất khi chỉ đóng rồi mở lại Activity.

**Dữ kiện bài tập** (các ca độc lập, không cộng dồn nếu không có yêu cầu):

| ID | Tiêu đề | Nội dung | Revision ban đầu |
| --- | --- | --- | --- |
| `n-kotlin` | `Kotlin thực hành` | `Ôn data class và sealed interface` | 0 |
| `n-compose` | `Jetpack Compose` | `State và recomposition` | 0 |
| `n-room` | `Room DAO` | `Thử @Insert và @Query` | 0 |
| `n-percent` | `Tiến độ 100%` | `Đã hoàn thành chương DAO` | 0 |
| `n-underscore` | `task_1` | `Ghi nhớ ký tự gạch dưới` | 0 |

Giả định `updatedAtEpochMs` của năm bản ghi theo thứ tự là `1000, 2000, 3000, 4000, 5000`. Những số này là **mốc giả lập tính bằng milliseconds** để test sort; không phải giờ lịch thực tế. `deletedAtEpochMs = null` ở thời điểm bắt đầu.

### 17.2. Yêu cầu triển khai

1. Tạo `NoteEntity` với ID chuỗi, title, body, hai mốc thời gian, revision và deletedAt nullable.
2. Tạo `NoteDao` gồm `insert`, `findById`, `observeVisibleNotes`, `searchVisibleNotes`, `updateTextIfRevisionMatches`, `softDeleteById` và **ít nhất một** cách xóa vật lý (`@Delete` hoặc `DELETE WHERE id`).
3. Khai báo `NotesDatabase` version 1 có DAO; tạo database một lần ở cấp Application/Hilt.
4. Thêm năm dữ kiện mẫu bằng coroutine (trong test hoặc quy trình seed **chỉ chạy một lần**) — không tạo lại mỗi lần Compose recompose.
5. Tìm theo `Room`, xác nhận có đúng note `n-room` với dữ kiện ban đầu.
6. Tìm theo `100%`, xác nhận chỉ trả `n-percent`, không biến `%` thành wildcard.
7. Tìm theo `task_1`, xác nhận chỉ trả `n-underscore`, không dùng `_` làm wildcard một ký tự.
8. Sửa `n-compose` bằng revision 0, đổi body thành “StateFlow và recomposition”; xác nhận affected=1, revision tăng thành 1.
9. Cố sửa `n-compose` lần nữa bằng revision 0; xác nhận affected=0 và nội dung đã cập nhật không bị ghi đè.
10. Xóa mềm `n-kotlin`, xác nhận nó không còn trong `observeVisibleNotes()` nhưng `findById` vẫn trả entity có `deletedAtEpochMs` khác null.
11. Xóa vật lý một note khác được lựa chọn để thấy sự khác nhau giữa hard delete và soft delete. Không thực hiện trên dữ liệu cần đồng bộ thật.
12. Tạo ViewModel với một `StateFlow` danh sách, ô tìm kiếm và các callback `onCreate/onUpdate/onDelete`, Compose đọc qua `collectAsStateWithLifecycle()`.
13. Viết ít nhất bốn test DAO trên emulator: thêm/tìm, sửa có revision, xóa mềm, tìm ký tự đặc biệt.
14. Mở Database Inspector, chụp bảng chứng minh note xóa mềm vẫn tồn tại trong database.
15. Giải thích nếu cần đồng bộ với thiết bị thứ hai, tại sao phải thêm outbox và WorkManager vào quy trình xóa.

### 17.3. Đầu ra mong muốn

Người học nên nộp:
- file entity, DAO, RoomDatabase, repository và ViewModel;
- giao diện Compose cho tạo/xem/tìm/xóa;
- test DAO và bằng chứng chạy test;
- một bảng ghi kết quả từng thao tác, số hàng affected, revision trước/sau và trạng thái visible;
- ảnh hoặc log từ Database Inspector;
- mô tả giới hạn hiện tại của phiên bản chỉ lưu trên một thiết bị.

### 17.4. Bảng tự đối chiếu

| Kiểm tra | Kết quả hợp lệ |
| --- | --- |
| Thêm note ID chưa tồn tại | INSERT thành công, `findById` đọc đúng |
| Thêm note trùng ID với ABORT | Báo lỗi constraint, dữ liệu cũ không bị thay |
| Search `Room` | Chỉ ra note liên quan theo dữ kiện |
| Search `100%` | Không match bừa do wildcard `%` |
| Search `task_1` | Không match bừa do wildcard `_` |
| Sửa với revision 0 lần đầu | `affected=1`, revision thành 1 |
| Sửa lại với revision 0 | `affected=0`, nội dung mới không bị ghi đè |
| Soft delete `n-kotlin` | Không ở danh sách visible, còn entity trong DB |
| Hard delete một hàng | `findById` trả null cho hàng đó |
| Thêm/sửa/xóa | Room Flow cập nhật màn hình theo state |
| App recreate Activity | Data trong file Room vẫn còn; ViewModel/Flow tạo lại hợp lệ |
| Bài toán nhiều thiết bị | Nhận diện cần outbox + API/tombstone, không xem xóa mềm tự đồng bộ |

### 17.5. Gợi ý tự kiểm tra nhanh

Để xem kết quả xóa mềm:

```sql
SELECT id, title, revision, deletedAtEpochMs
FROM notes
WHERE id = 'n-kotlin';
```

Nếu `deletedAtEpochMs` khác null, note đã bị đánh dấu xóa. Nhưng query hiển thị:

```sql
SELECT id, title
FROM notes
WHERE deletedAtEpochMs IS NULL
ORDER BY updatedAtEpochMs DESC, id ASC;
```

sẽ **không** còn hàng `n-kotlin`. Cả hai kết quả là đúng đồng thời.

### 17.6. Mở rộng tự chọn

- Thêm Undo trong vài giây **trước khi xóa được đồng bộ**; xác định cách phục hồi an toàn bằng revision.
- Thiết kế outbox entity cho `CREATE/UPDATE/DELETE` và một transaction bao trùm note + operation.
- Dùng Paging 3 cho danh sách lớn thay `Flow<List<...>>`.
- Chuyển tìm kiếm sang FTS với test dấu tiếng Việt và ký tự đặc biệt.
- Thêm một thuộc tính `pinned`, migration từ version 1 lên version 2, kiểm thử dữ liệu vẫn còn.
- Thêm chính sách xóa hẳn theo retention sau khi server đã xác nhận.

## 18. Câu hỏi tự kiểm tra

**1. Vì sao phải khai báo `@Dao` thay vì tự viết class gọi SQLite?**  
Room sinh implementation cho những method được annotate, kiểm tra nhiều lỗi SQL/kiểu dữ liệu lúc compile và tích hợp coroutine/Flow.

**2. `@Insert(onConflict = ABORT)` làm gì nếu ID đã tồn tại?**  
Nó hủy statement có vi phạm constraint và báo lỗi, không tự thay thế hàng cũ.

**3. `@Update(entity)` nhận diện hàng nào cần sửa bằng gì?**  
Dựa trên primary key của entity. Nó không tự kiểm tra business revision trừ khi bạn viết điều kiện cập nhật thích hợp.

**4. Khi nào `@Upsert` thích hợp hơn `@Update`?**  
Khi nghiệp vụ cho phép **tạo nếu chưa tồn tại hoặc cập nhật nếu tồn tại**; không phù hợp nếu bản ghi thiếu phải được coi là conflict.

**5. `suspend fun findById` khác `fun observeById(): Flow` ở đâu?**  
Một cái đọc snapshot một lần; cái còn lại cho phép UI quan sát các lần thay đổi bảng.

**6. Tại sao `ORDER BY updatedAtEpochMs DESC, id ASC` dùng hai cột?**  
Thời gian quyết định thứ tự chính, ID làm tie-break ổn định nếu nhiều note có cùng millisecond.

**7. Tham số `:pattern` trong `@Query` có bảo vệ được SQL injection không?**  
Có, Room dùng bind parameter cho giá trị. Nhưng nếu dùng `LIKE`, vẫn cần escape `%` và `_` để bảo đảm tìm chuỗi literal đúng ý.

**8. Nếu tìm kiếm “100%” lại ra quá nhiều kết quả, lỗi ở đâu?**  
Dấu `%` đang được hiểu là wildcard SQL LIKE. Tạo escaped pattern và dùng clause `ESCAPE`.

**9. Vì sao `LIKE` không mặc nhiên hỗ trợ tìm tiếng Việt không dấu?**  
Vì quy tắc matching/collation/tokenization SQLite không phải phép chuẩn hóa tiếng Việt toàn diện. Cần search index/FTS hoặc normalization được thiết kế.

**10. `@Delete` với `softDeleteById` có phải giống nhau không?**  
Không. `@Delete` xóa hàng; `softDeleteById` UPDATE cột thời điểm xóa để giữ dấu nhưng lọc khỏi danh sách.

**11. Tại sao Room Flow có thể chạy lại khi bạn sửa một hàng không nằm trong kết quả tìm kiếm?**  
Room theo dõi invalidation của bảng, không chỉ những hàng hiện đang nằm trong kết quả query.

**12. `affected=0` từ UPDATE có revision nghĩa là gì?**  
Không có hàng thỏa các điều kiện WHERE: có thể missing, deleted hoặc stale revision. Repository/UI cần phân biệt bằng cách đọc lại.

**13. Có thể dùng `updatedAtEpochMs` để xác định chắc hai thay đổi nào mới hơn trên hai thiết bị khác nhau không?**  
Không. Đồng hồ thiết bị khác nhau; nên dùng server version/ETag/sequence và chính sách conflict.

**14. Có nên tạo `Room.databaseBuilder` trong thân composable không?**  
Không. DB nên thuộc dependency container cấp Application và được inject vào Repository/ViewModel; không tạo mỗi recomposition.

**15. Một `@Delete` local có tự làm ghi chú biến mất trên thiết bị khác không?**  
Không. Cần hợp đồng API xóa, outbox bền vững và cách truyền tombstone/change event đến những thiết bị khác.

**16. Vì sao phải lưu outbox và cờ soft delete trong cùng transaction?**  
Để không thể có trạng thái note bị ẩn mà operation xóa chưa được lưu do crash, hoặc ngược lại.

**17. Room DB version 1 đổi schema thì cần làm gì?**  
Tăng version và chuẩn bị migration phù hợp; kiểm thử nâng cấp để giữ ghi chú của người dùng.

**18. Kiểm thử DAO nên chạy ở đâu?**  
Với code Room Android, Android instrumented test trên emulator/thiết bị dùng database in-memory được khuyến nghị để kiểm tra SQLite và implementation do Room sinh.

## 19. Tài liệu tham khảo chính thức

- [Android Developers — Access data using Room DAOs](https://developer.android.com/training/data-storage/room/accessing-data): các annotation `@Dao`, `@Insert`, `@Update`, `@Delete`, `@Upsert`, `@Query` và kiểu kết quả.
- [Android Developers — Define data using Room entities](https://developer.android.com/training/data-storage/room/defining-data): `@Entity`, primary key, `@Index` và cách tạo bảng.
- [Android Developers — Write asynchronous DAO queries](https://developer.android.com/training/data-storage/room/async-queries): `suspend`, `Flow`, invalidation và query một lần/quan sát.
- [Android Developers — Room database setup](https://developer.android.com/training/data-storage/room): thiết lập Room, database, entity, DAO và kiến trúc.
- [Android Developers — Test and debug your database](https://developer.android.com/training/data-storage/room/testing-db): Room in-memory testing và Database Inspector.
- [Android Developers — Define relationships between objects](https://developer.android.com/training/data-storage/room/relationships): transaction với những object có quan hệ.
- [Android Developers — Room @Transaction API](https://developer.android.com/reference/kotlin/androidx/room/Transaction): phương thức DAO trong transaction.
- [Android Developers — RoomDatabase.withTransaction API](https://developer.android.com/reference/kotlin/androidx/room/RoomDatabase): transaction coroutine cấp database.
- [AndroidX Room release notes](https://developer.android.com/jetpack/androidx/releases/room): version 2.8.5, mức minSdk mới và các thay đổi compiler.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): nguồn dữ liệu local, lazy writes, queue/outbox và đồng bộ qua WorkManager.
- [Android Developers — UI layer architecture](https://developer.android.com/topic/architecture/ui-layer): ViewModel, UI state và unidirectional data flow.
- [SQLite — LIKE operator](https://www.sqlite.org/lang_expr.html#the_like_glob_regexp_match_and_extract_operators): wildcard `%`/`_` và ESCAPE.
- [SQLite — Query planner](https://www.sqlite.org/queryplanner.html): index, sort và lựa chọn query plan.

**Điều cần ghi nhớ:** **DAO là hợp đồng đọc/ghi SQLite của tầng dữ liệu, không phải nơi quyết định toàn bộ nghiệp vụ UI.** Dùng `@Insert` để thêm, `@Update` hoặc `UPDATE ... WHERE revision` để sửa có kiểm soát, `@Delete`/`DELETE` cho xóa vật lý và `UPDATE deletedAt` cho xóa mềm, `@Query` với bind parameters để tìm, `Flow` để UI tự cập nhật. Khi chuyển từ kho ghi chú cục bộ sang offline-first nhiều thiết bị, cần thêm **transaction + outbox + API sync**, không coi `@Delete` là lệnh xóa trên toàn bộ thiết bị.


