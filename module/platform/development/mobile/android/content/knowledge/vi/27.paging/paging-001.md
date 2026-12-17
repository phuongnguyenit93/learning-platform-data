# Cấp PagingData từ truy vấn Room cho danh sách ghi chú

**Chương:** Phân trang dữ liệu  
**Học phần:** `ANDROID_APPLICATION_DEVELOPMENT` — phát triển Android bằng Kotlin và Jetpack Compose, tổ chức trạng thái màn hình bằng ViewModel/luồng dữ liệu, lưu trữ Room và đồng bộ ngoại tuyến khi cần với WorkManager.  
**Trọng tâm:** Biến một câu `@Query` của Room thành **`PagingSource<Int, NoteEntity>`**, sau đó dùng **`Pager` → `Flow<PagingData<...>>` → `cachedIn(viewModelScope)` → `collectAsLazyPagingItems()`** để hiển thị danh sách ghi chú dài trong Compose mà không tải mọi hàng vào bộ nhớ cùng lúc.

Khi ứng dụng chỉ có 10 ghi chú, `Flow<List<NoteEntity>>` rồi đưa vào `LazyColumn` thường đủ dùng. Nhưng với 50.000 ghi chú, một truy vấn trả **toàn bộ danh sách** vẫn phải đọc, ánh xạ và giữ hàng chục nghìn đối tượng trước khi UI có thể dùng chúng. `LazyColumn` chỉ **lười tạo thành phần giao diện**, chứ không tự biến câu SELECT tất cả hàng của Room thành truy vấn phân trang.

**Paging 3** cho phép app nạp dữ liệu theo nhu cầu cuộn, thể hiện trạng thái tải ban đầu/tải thêm, phản ứng khi database thay đổi và bảo tồn bộ trang đã được tải trong vòng đời ViewModel. Bài này tập trung vào **danh sách ghi chú đọc từ Room**. Phần nối API/offline-first sẽ được phân biệt rõ, vì Paging tự nó không thay thế đồng bộ dữ liệu.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Giải thích các vai trò của `PagingSource`, `Pager`, `PagingConfig`, `PagingData` và `LazyPagingItems`.
2. Phân biệt `Flow<List<NoteEntity>>` với `Flow<PagingData<NoteEntity>>`; biết khi nào phân trang là cần thiết.
3. Khai báo `@Dao fun notesPagingSource(...): PagingSource<Int, NoteEntity>` cho Room với `ORDER BY` ổn định.
4. Tạo `Pager(config, pagingSourceFactory)` ở tầng Repository và cung cấp `Flow<PagingData<...>>` cho ViewModel.
5. Dùng `cachedIn(viewModelScope)` đúng vị trí để một thế hệ `PagingData` có thể được thu thập lại khi UI recreate.
6. Hiển thị dữ liệu trong `LazyColumn` bằng `collectAsLazyPagingItems`, `itemCount`, khóa ổn định và `loadState`.
7. Phân biệt `refresh()` và `retry()`; xử lý `LoadState.Loading`, `Error`, `NotLoading` cho tải ban đầu và tải thêm.
8. Lọc theo `accountId`, tìm kiếm theo từ khóa và tạo Pager/generation mới khi điều kiện truy vấn đổi.
9. Hiểu vì sao Room tạo `PagingSource` mới sau khi bảng bị invalidated mà không cần tự viết hàm `load()`.
10. Thiết kế kiểm thử Room in-memory, `paging-testing.asSnapshot`, kiểm tra phân trang, tìm kiếm và xóa mềm.
11. Giải thích các giới hạn của Paging với đồng bộ offline-first: `RemoteMediator` hoặc WorkManager/repository vẫn cần theo yêu cầu.
12. Nhận ra các bẫy như không `ORDER BY`, tạo `Pager` trong mỗi recomposition, không khóa theo tài khoản, phân trang bằng `OFFSET` tự chế và hiển thị sai trạng thái rỗng/lỗi.

**Kiến thức đầu vào:** Kotlin `suspend`/`Flow`, Room `@Entity`/`@Dao`/`@Database`, ViewModel và Compose `LazyColumn`. Bài sử dụng **Paging 3 + Room 2.8.x** (namespace `androidx.room`), không dùng Paging 2 hay Room 3 (`androidx.room3`).

## 2. Vì sao danh sách ghi chú cần PagingData?

### 2.1. LazyColumn không thay thế truy vấn phân trang

Cách làm đơn giản:

```kotlin
@Query(
    "SELECT * FROM notes " +
    "WHERE deletedAtEpochMs IS NULL " +
    "ORDER BY updatedAtEpochMs DESC"
)
fun observeAllNotes(): Flow<List<NoteEntity>>
```

`LazyColumn { items(notes) { ... } }` chỉ tạo UI cho các item gần vùng nhìn thấy, nhưng **Room đã trả về toàn bộ `List<NoteEntity>`**. Điều đó có thể tốn:
- thời gian thực thi SELECT và đọc toàn bộ rows;
- CPU ánh xạ từng row sang Kotlin object;
- RAM để giữ danh sách;
- chi phí phát lại danh sách khi bảng bị invalidated;
- thời gian phản ứng khi bộ dữ liệu lớn và thao tác lọc thường xuyên.

Với Paging, DAO cung cấp **nguồn dữ liệu phân trang** thay vì danh sách hoàn chỉnh:

```kotlin
@Query(
    "SELECT * FROM notes " +
    "WHERE deletedAtEpochMs IS NULL " +
    "ORDER BY updatedAtEpochMs DESC, noteId ASC"
)
fun notesPagingSource(): PagingSource<Int, NoteEntity>
```

Room sinh logic đọc từng đoạn từ query; Paging quyết định thời điểm yêu cầu thêm. Lưu ý ví dụ rút gọn này chưa có `accountId`, còn giải pháp đầy đủ phía dưới sẽ lọc theo tài khoản.

### 2.2. Luồng dữ liệu chuẩn

```text
Room notes table (SQLite)
          |
          |  SELECT ... ORDER BY ...
          v
@Dao -> PagingSource<Int, NoteEntity>
          |
          |  PagingSource factory cung cấp instance mới khi cần
          v
Pager(PagingConfig(pageSize = 20))
          |
          |  cold Flow<PagingData<NoteEntity>>
          v
Repository
          |
          v
ViewModel  -- map entity -> UI item -- cachedIn(viewModelScope)
          |
          |  Flow<PagingData<NoteListItem>>
          v
Compose: collectAsLazyPagingItems()
          |
          v
LazyColumn: items(itemCount), itemKey(...), loadState
          |
          |  người dùng cuộn gần cuối phần đã nạp
          +-------> Paging yêu cầu tải thêm từ Room
```

**Câu mấu chốt:** `PagingData<T>` không đồng nghĩa `List<T>` và không phải một snapshot toàn bộ database. Nó là **một thế hệ dữ liệu phân trang** để presenter/UI có thể yêu cầu và hiển thị các trang khi cần.

### 2.3. Những lớp có trách nhiệm khác nhau

| Thành phần | Đầu vào | Đầu ra/trách nhiệm |
| --- | --- | --- |
| `@Query` Room | SQL, tham số như accountId | Xác định **tập dữ liệu và thứ tự** |
| `PagingSource<Key, Value>` | `LoadParams` do Paging cung cấp | Trang dữ liệu, vị trí/khóa, khả năng invalidation |
| `Pager` | `PagingConfig` + hàm tạo source | `Flow<PagingData<Value>>` |
| `PagingData` | Một thế hệ các trang | Bọc các trang/tác vụ phân trang cho presenter |
| `cachedIn` | `Flow<PagingData<T>>` + `CoroutineScope` | Chia sẻ và cache dữ liệu paging trong phạm vi scope |
| `LazyPagingItems` | Flow đang được Compose thu thập | `itemCount`, `loadState`, `retry()`, `refresh()`, truy cập item |
| `LazyColumn` | Index của các item đang cần hiển thị | Compose chỉ dựng UI quanh viewport |

Trong bài, **Room tự tạo PagingSource** từ `@Query`. Bạn **không** cần tự kế thừa `PagingSource` hay viết `load()` để phân trang bảng SQLite bình thường.

## 3. Thiết lập dependencies

### 3.1. Phiên bản minh họa

Tính đến **15/12/2026**, release notes chính thức công bố:
- **Paging 3.5.3** là bản ổn định (3.6.0-alpha01 còn là bản thử nghiệm).
- **Room 2.8.5** là bản ổn định cho API `androidx.room`.
- Room **2.8.x yêu cầu minSdk 23 trở lên**.

Bài dùng hai nhánh ổn định này và không trộn các import của `androidx.room3` (Room 3 có cơ chế DAO return-type converters/cấu hình khác). Nếu dự án hiện tại dùng Room 3, hãy làm theo tài liệu Room 3 thay vì sao chép các đoạn `room-paging` của Room 2.

### 3.2. app/build.gradle.kts

Trong module Android đã có plugin Kotlin/Compose, bổ sung:

```kotlin
plugins {
    // Plugin Android/Kotlin/Compose hiện có của dự án được giữ nguyên.
    id("com.google.devtools.ksp")
}

android {
    defaultConfig {
        minSdk = 23
    }
}

dependencies {
    val roomVersion = "2.8.5"
    val pagingVersion = "3.5.3"

    implementation("androidx.room:room-runtime:$roomVersion")
    implementation("androidx.room:room-paging:$roomVersion")
    ksp("androidx.room:room-compiler:$roomVersion")

    implementation("androidx.paging:paging-runtime:$pagingVersion")
    implementation("androidx.paging:paging-compose:$pagingVersion")

    // Để dùng collectAsStateWithLifecycle cho ô tìm kiếm.
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.11.1")

    // Chạy unit/instrumented tests phân trang.
    androidTestImplementation("androidx.room:room-testing:$roomVersion")
    androidTestImplementation("androidx.paging:paging-testing:$pagingVersion")
}
```

**Lưu ý Gradle:**
- Đây là **đoạn cấu hình ghép vào app có sẵn**, không phải cả project build. KSP cần phiên bản tương thích Kotlin/AGP trong root Gradle hoặc Version Catalog.
- Nếu app đã cấu hình `libs.plugins.ksp` hoặc Room theo alias, **không áp hai lần**.
- `paging-runtime` cung cấp `Pager`/`PagingData` và thành phần Paging 3 runtime; `paging-compose` cung cấp `collectAsLazyPagingItems` và helpers `itemKey`/`itemContentType`.
- Với **Room 2**, `room-paging` cung cấp nguồn paging native cho Room. Tài liệu Room 3 mới có cách bật converter riêng; không dùng `@DaoReturnTypeConverters` của Room 3 trong code mẫu này.
- ViewModel và Compose Material3 cũng cần các dependency AndroidX/Compose tương ứng của ứng dụng.
- Tương thích plugin/AGP/Kotlin và version catalog phải được kiểm tra với cấu hình project, không phải suy ra chỉ từ số phiên bản trên.

### 3.3. Gợi ý cấu trúc mã

```text
com.example.learning.notes/
├── NoteEntity.kt
├── NotesDao.kt
├── NotesDatabase.kt
├── NoteRepository.kt
├── NoteListItem.kt
├── NotesViewModel.kt
└── NotesPagingScreen.kt
```

Tên package trong ví dụ đều là `com.example.learning.notes`. Nếu bạn chia thành `data`/`ui` như project thực tế, cần điều chỉnh package và import nhưng không thay đổi luồng dữ liệu.

## 4. Tạo Entity cho ghi chú

App có thể lưu nhiều tài khoản từng đăng nhập trên cùng thiết bị. Ví dụ dùng composite primary key để **cùng một noteId có thể thuộc hai tài khoản khác nhau**.

```kotlin
package com.example.learning.notes

import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"],
    indices = [
        Index(value = ["accountId", "updatedAtEpochMs"])
    ]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val updatedAtEpochMs: Long,
    val deletedAtEpochMs: Long? = null
)
```

**Ý nghĩa:**
- `accountId` là định danh tài khoản đang sở hữu note, không lấy tùy tiện từ UI hoặc một account khác.
- `noteId` là ID ổn định trong namespace của tài khoản.
- `updatedAtEpochMs` lưu thời gian theo milliseconds từ Unix epoch, phục vụ sắp xếp.
- `deletedAtEpochMs = null` nghĩa note còn hiển thị; khác null là **xóa mềm**.
- `Index(accountId, updatedAtEpochMs)` có thể giúp một số query theo account/sort, nhưng cần xem `EXPLAIN QUERY PLAN` với dữ liệu thực để đánh giá hiệu quả.

Dữ liệu minh họa:

| accountId | noteId | title | updatedAtEpochMs | deletedAtEpochMs |
| --- | --- | --- | ---: | --- |
| A | N01 | Kotlin cơ bản | 3000 | null |
| A | N02 | Jetpack Compose | 2000 | null |
| A | N03 | Room DAO | 1000 | null |
| B | N01 | Ghi chú riêng của B | 4000 | null |
| A | N04 | Bản nháp đã xóa | 500 | 600 |

Nếu đang hiển thị **tài khoản A**, câu query đúng trả N01, N02, N03; nó **không** trả B/N01 và cũng không trả A/N04 đã xóa mềm. Mốc 1000–4000 chỉ là số minh họa cho test sort, không phải thời gian lịch thực tế.

**Quan trọng:** Nếu app của bạn chỉ phục vụ một account và `noteId` unique toàn cục, có thể dùng một primary key `id` đơn giản. Việc dùng composite key ở đây nhằm làm rõ chính sách phân trang khi account chuyển đổi; không bắt mọi dự án tạo nhiều tài khoản.

## 5. DAO Room: trả về PagingSource<Int, NoteEntity>

Tạo `NotesDao.kt`:

```kotlin
package com.example.learning.notes

import androidx.paging.PagingSource
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query

@Dao
interface NotesDao {

    @Query(
        "SELECT * FROM notes " +
        "WHERE accountId = :accountId " +
        "AND deletedAtEpochMs IS NULL " +
        "ORDER BY updatedAtEpochMs DESC, noteId ASC"
    )
    fun notesPagingSource(
        accountId: String
    ): PagingSource<Int, NoteEntity>

    @Query(
        "SELECT * FROM notes " +
        "WHERE accountId = :accountId " +
        "AND deletedAtEpochMs IS NULL " +
        "AND (title LIKE :pattern ESCAPE '\\' " +
        "OR body LIKE :pattern ESCAPE '\\') " +
        "ORDER BY updatedAtEpochMs DESC, noteId ASC"
    )
    fun searchNotesPagingSource(
        accountId: String,
        pattern: String
    ): PagingSource<Int, NoteEntity>

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insertAll(notes: List<NoteEntity>)

    @Query(
        "UPDATE notes SET deletedAtEpochMs = :nowEpochMs " +
        "WHERE accountId = :accountId AND noteId = :noteId " +
        "AND deletedAtEpochMs IS NULL"
    )
    suspend fun softDelete(
        accountId: String,
        noteId: String,
        nowEpochMs: Long
    ): Int

    @Query(
        "SELECT COUNT(*) FROM notes " +
        "WHERE accountId = :accountId AND deletedAtEpochMs IS NULL"
    )
    suspend fun countVisible(accountId: String): Int
}
```

### 5.1. Vì sao return type là PagingSource, không phải List?

Khi return `PagingSource<Int, NoteEntity>`:
- Room **tạo implementation** biết đọc dữ liệu từng trang.
- `Pager` sẽ gọi source theo nhu cầu; bạn không phải viết `LIMIT/OFFSET` thủ công cho mỗi lần cuộn.
- Khi bảng nguồn của query bị invalidated, source cũ sẽ bị invalidated; Paging có thể tạo **generation mới** bằng factory.
- UI chỉ nhận dữ liệu khi Paging presenter yêu cầu, không tải toàn bộ bảng một lần.

**Method trả source không cần `suspend`**: nó tạo một đối tượng để Paging sử dụng. Các SQL load nội bộ được thực hiện sau đó theo cơ chế Paging/Room.

### 5.2. Tại sao ORDER BY phải ổn định?

```sql
ORDER BY updatedAtEpochMs DESC, noteId ASC
```

- `updatedAtEpochMs DESC` ưu tiên ghi chú mới cập nhật.
- `noteId ASC` là **tie-break** khi nhiều note có cùng millisecond.
- Vì query bị giới hạn một `accountId`, `noteId` là unique trong tập kết quả.

Nếu chỉ `ORDER BY updatedAtEpochMs DESC` và có ba ghi chú trùng timestamp, SQLite không bảo đảm thứ tự tương đối của chúng, dẫn đến item bị nhảy vị trí hoặc mất/hiện trùng khi query thay đổi giữa các trang. Thứ tự toàn phần là một yêu cầu quan trọng cho Paging nói chung.

Nếu query cho **nhiều tài khoản**, cả `accountId` lẫn `noteId` cần tham gia tie-break để thứ tự và khóa item là duy nhất.

### 5.3. Không tự thêm LIMIT và OFFSET vào @Query PagingSource

Đoạn sai:

```kotlin
@Query(
    "SELECT * FROM notes ORDER BY updatedAtEpochMs DESC " +
    "LIMIT :limit OFFSET :offset"
)
fun wrongPaging(
    limit: Int,
    offset: Int
): PagingSource<Int, NoteEntity>
```

Bạn đã cắt tập dữ liệu ở DAO **trước** khi Paging điều phối các trang; `Pager` chỉ nhìn thấy phần query đã giới hạn. Với Room-managed `PagingSource`, hãy mô tả **tập dữ liệu logic đầy đủ** và thứ tự trong `@Query`; Paging tự quản lý các vùng dữ liệu cần đọc.

`LIMIT/OFFSET` vẫn là SQL hợp lệ khi viết **manual paging** trả `List`, nhưng đó là một thiết kế khác; không kết hợp cả hai kiểu một cách thiếu kiểm soát.

### 5.4. Cách Room invalidation hoạt động

Ví dụ người dùng sửa tiêu đề N02 hoặc xóa mềm N01:
1. Repository gọi `UPDATE notes ...` qua Room.
2. InvalidationTracker phát hiện thay đổi liên quan đến bảng `notes`.
3. `PagingSource` Room cũ bị invalidated.
4. `Pager` tạo một `PagingSource` mới theo factory.
5. UI nhận một thế hệ `PagingData` mới và hiển thị theo thứ tự database hiện tại.

Bạn **không cần** tự gọi `pagingSource.invalidate()` để báo mỗi lần `@Insert` hoặc `@Query(UPDATE)` thành công qua Room trong cùng database. Với thao tác SQL **ngoài cơ chế Room** hoặc nhiều kết nối/tiến trình, có những lưu ý riêng về notification/invalidation và cấu hình `multiInstanceInvalidation`; không giả định nó xảy ra tự động trong mọi con đường ghi ngoài Room.

**Lưu ý:** Invalidation của một bảng có thể làm query chạy lại dù hàng vừa sửa không nằm trong tập kết quả, ví dụ xóa mềm note của B trong khi đang quan sát A; điều này có thể gây reload nhưng **không được phép làm lộ dữ liệu B** vì query vẫn lọc `accountId`.

## 6. NotesDatabase và scope của database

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
    abstract fun notesDao(): NotesDao
}
```

Khởi tạo một lần theo scope ứng dụng:

```kotlin
import android.content.Context
import androidx.room.Room

fun buildNotesDatabase(context: Context): NotesDatabase =
    Room.databaseBuilder(
        context.applicationContext,
        NotesDatabase::class.java,
        "learning-notes.db"
    ).build()
```

**Đây là schema v1 cho demo mới**. Nếu project của bạn đã có database `version=6` và dữ liệu ghi chú thực, **không** thay `@Database(version=6)` bằng 1 để chép ví dụ. Khi thêm cột/index, phải giữ database name, tăng version theo lịch sử và viết/test migration như phần Room migrations. Không sử dụng `fallbackToDestructiveMigration` để làm biến mất dữ liệu người dùng.

Không gọi `buildNotesDatabase` ở thân composable; một `RoomDatabase` nên được quản lý bởi application-level dependency container hoặc Hilt singleton. DAO/Repository đọc cùng database instance, tránh mở mới và giữ nhiều tài nguyên hơn cần thiết.

## 7. Repository: đổi PagingSource thành Flow<PagingData>

Tạo `NoteRepository.kt`:

```kotlin
package com.example.learning.notes

import androidx.paging.Pager
import androidx.paging.PagingConfig
import androidx.paging.PagingData
import kotlinx.coroutines.flow.Flow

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

class NoteRepository(
    private val dao: NotesDao,
    private val nowMillis: () -> Long = System::currentTimeMillis
) {
    fun pagedNotes(
        accountId: String,
        query: String
    ): Flow<PagingData<NoteEntity>> {
        require(accountId.isNotBlank()) {
            "Không được phân trang khi thiếu accountId"
        }

        val normalizedQuery = query.trim()
        val searchPattern =
            if (normalizedQuery.isEmpty()) null
            else makeContainsPattern(normalizedQuery)

        return Pager(
            config = PagingConfig(
                pageSize = 20,
                initialLoadSize = 40,
                prefetchDistance = 10,
                enablePlaceholders = false
            ),
            pagingSourceFactory = {
                if (searchPattern == null) {
                    dao.notesPagingSource(accountId)
                } else {
                    dao.searchNotesPagingSource(
                        accountId,
                        searchPattern
                    )
                }
            }
        ).flow
    }

    suspend fun deleteNote(
        accountId: String,
        noteId: String
    ): Boolean =
        dao.softDelete(
            accountId = accountId,
            noteId = noteId,
            nowEpochMs = nowMillis()
        ) == 1
}
```

### 7.1. Điểm quan trọng nhất: factory phải tạo source mới

```kotlin
pagingSourceFactory = {
    dao.notesPagingSource(accountId)
}
```

**Đúng:** Mỗi lần factory được gọi, Room có thể trả một `PagingSource` mới.

**Sai:**

```kotlin
val source = dao.notesPagingSource(accountId)

return Pager(
    config = PagingConfig(pageSize = 20),
    pagingSourceFactory = { source }
).flow
```

Một `PagingSource` là đối tượng dùng cho một **generation**. Sau khi invalidated, Pager cần source mới; **không** trả lại cùng instance cũ từ factory. Với query mới (ví dụ chuyển từ `"Room"` sang `"Kotlin"`), Repository cũng phải tạo Pager mới hoặc dùng cơ chế API mới tương đương để chuyển nguồn dữ liệu hợp lệ.

### 7.2. Thông số PagingConfig

| Tham số | Ví dụ | Tác dụng |
| --- | ---: | --- |
| `pageSize` | 20 | Số item gợi ý cho mỗi lần Paging load; thực tế source có thể trả lượng khác |
| `initialLoadSize` | 40 | Mục tiêu load ban đầu, thường lớn hơn một trang để lấp viewport |
| `prefetchDistance` | 10 | Khi cuộn đến gần rìa dữ liệu đã tải, Paging có thể nạp thêm |
| `enablePlaceholders` | `false` | Không cố hiển thị placeholder theo tổng số rows chưa tải |
| `maxSize` | Mặc định | Giới hạn số item giữ trong Paging cache nếu được cấu hình, có điều kiện tối thiểu |

Đừng hiểu `pageSize=20` là “Room bảo đảm mỗi SELECT luôn trả chính xác 20 hàng”. Paging có `initialLoadSize`, prefetch, refresh và cơ chế tải xung quanh vị trí cuộn; việc nạp phụ thuộc nguồn và trạng thái.

**Chọn `enablePlaceholders=false`** để ví dụ UI ngắn: `itemCount` phản ánh số vị trí item hiện đang được Paging trình bày, không nhất thiết là tổng số ghi chú trong Room. Nếu cần tổng số bản ghi thật, dùng một query `COUNT(*)` riêng hoặc hiển thị placeholder theo chính sách được kiểm thử.

### 7.3. Tại sao Repository chưa gọi cachedIn?

`cachedIn` cần một `CoroutineScope` có vòng đời phù hợp. Với app theo ViewModel, scope chuẩn là **`viewModelScope`**, không phải database singleton hay một scope toàn tiến trình vô hạn. Repository nên trả flow “nguyên liệu”; ViewModel là nơi quyết định cache theo phiên màn hình và vòng đời.

Nếu bạn có nhiều màn hình dùng cùng Pager/scope, hãy thiết kế sở hữu rõ để không có cache tồn tại dài hơn account đã đăng xuất. **Không** tự đưa `GlobalScope` vào `cachedIn`.

## 8. ViewModel: map UI item, đổi tìm kiếm, cachedIn

### 8.1. UI model riêng

Tạo `NoteListItem.kt`:

```kotlin
package com.example.learning.notes

data class NoteListItem(
    val accountId: String,
    val noteId: String,
    val title: String,
    val snippet: String,
    val updatedAtEpochMs: Long
)

fun NoteEntity.toListItem(): NoteListItem =
    NoteListItem(
        accountId = accountId,
        noteId = noteId,
        title = title,
        snippet = body.take(120),
        updatedAtEpochMs = updatedAtEpochMs
    )
```

DAO làm việc với entity chứa chi tiết persistence (như `deletedAtEpochMs`). UI model chỉ giữ thông tin cần render. Đây là lựa chọn kiến trúc, không phải bắt buộc của Paging.

### 8.2. NotesViewModel.kt

```kotlin
package com.example.learning.notes

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import androidx.paging.PagingData
import androidx.paging.cachedIn
import androidx.paging.map
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.launch

@OptIn(FlowPreview::class, ExperimentalCoroutinesApi::class)
class NotesViewModel(
    private val accountId: String,
    private val repository: NoteRepository
) : ViewModel() {

    private val _searchText = MutableStateFlow("")
    val searchText: StateFlow<String> = _searchText.asStateFlow()

    private val _message = MutableStateFlow<String?>(null)
    val message: StateFlow<String?> = _message.asStateFlow()

    val pagingData: Flow<PagingData<NoteListItem>> =
        searchText
            .debounce(250L)
            .map { it.trim() }
            .distinctUntilChanged()
            .flatMapLatest { query ->
                // Tạo Pager mới khi query thực sự đổi.
                repository.pagedNotes(accountId, query)
            }
            .map { page ->
                // Transform trước khi cache để khỏi map lại khi UI collect.
                page.map { entity -> entity.toListItem() }
            }
            .cachedIn(viewModelScope)

    fun onSearchChanged(query: String) {
        _searchText.value = query
    }

    fun onDeleteClicked(noteId: String) {
        viewModelScope.launch {
            val success = repository.deleteNote(accountId, noteId)
            _message.value = if (success) {
                "Đã ẩn ghi chú trên thiết bị"
            } else {
                "Ghi chú đã bị xóa hoặc không còn tồn tại"
            }
        }
    }
}
```

**Luồng tìm kiếm:**
1. TextField cập nhật `searchText`.
2. `debounce(250L)` giảm số lần tạo truy vấn khi nhập nhanh.
3. `trim()` và `distinctUntilChanged` loại một số truy vấn tương đương.
4. `flatMapLatest` hủy thu thập Flow Pager cũ khi query đổi và chuyển sang nguồn query mới.
5. `PagingData.map` đổi Entity sang UI model theo từng item được tải, **không** buộc đọc toàn bộ bảng.
6. `cachedIn(viewModelScope)` chia sẻ/cache thế hệ PagingData trong vòng đời ViewModel.

**Đặt `cachedIn` cuối chuỗi transform** nếu muốn kết quả map được cache, theo hướng dẫn Paging. Đừng đặt nó ở tầng Compose sau một chuỗi tạo Flow mới trong mỗi recomposition.

### 8.3. cachedIn không phải lưu dữ liệu bền vững

`cachedIn(viewModelScope)`:
- giúp tránh tải/transform lại không cần thiết khi màn hình UI bị recreate nhưng ViewModel còn sống;
- hỗ trợ nhiều collector phù hợp và replay những dữ liệu PagingData đã được tải trong scope;
- **không** lưu dữ liệu sang Room — Room đã là nguồn lưu bền vững;
- **không** sống qua process death nếu ViewModel của tiến trình cũ bị hủy;
- **không** bảo đảm một `PagingSource` tồn tại mãi; Room invalidation vẫn tạo generation mới.

`cachedIn` không phải `stateIn` cho một `List` và không biến `PagingData` thành danh sách snapshot hoàn chỉnh. Đừng giữ riêng một MutableStateFlow<List<NoteEntity>> lớn chỉ để “cache” tất cả item nếu đang dùng Paging.

### 8.4. Lưu ý account switch

ViewModel ví dụ nhận `accountId` ở constructor và giả định nó thuộc **một phiên account**. Khi người dùng logout A rồi login B, phải:
- đóng/clear owner của ViewModel cũ hoặc thay ViewModel theo account/nav graph có vòng đời tách biệt;
- tạo flow/Pager mới với `accountId="B"`;
- xóa những UI state thuộc A không còn hợp lệ để tránh hiện chớp dữ liệu;
- bảo đảm tất cả DAO luôn lọc theo accountId;
- không dùng cache Paging của A làm dữ liệu UI của B chỉ vì cùng noteId.

Nếu app xử lý chuyển tài khoản trực tiếp trong một ViewModel, dùng accountId làm **một phần của khóa query** và `flatMapLatest` qua cặp `(accountId, searchText)`; đảm bảo permission/auth tại repository/backend. Không dùng chỉ `noteId` làm khóa toàn app khi nó chỉ unique trong một account.

## 9. Jetpack Compose: nhận PagingData và trình bày trong LazyColumn

### 9.1. collectAsLazyPagingItems()

Màn hình Compose không gọi `Pager.flow.collect` thủ công. Với Paging Compose, dùng:

```kotlin
val notes = viewModel.pagingData.collectAsLazyPagingItems()
```

Kết quả `notes` là `LazyPagingItems<NoteListItem>`, hỗ trợ:
- `notes.itemCount`: số vị trí item hiện có trong presenter;
- `notes[index]`: lấy item tại index và phát tín hiệu Paging cần tải khi cuộn tới vùng đó;
- `notes.loadState`: trạng thái refresh, append, prepend;
- `notes.retry()`: thử lại các load bị lỗi;
- `notes.refresh()`: yêu cầu làm mới thế hệ PagingData đang hiển thị;
- `notes.itemKey { ... }` và `itemContentType { ... }`: giúp LazyColumn quản lý identity và reuse.

`notes.itemCount` **không phải số lượng toàn bộ ghi chú trong database** khi `enablePlaceholders = false`. Để hiện tổng số note (ví dụ “Có 12.431 ghi chú”), dùng một truy vấn COUNT riêng, không lấy itemCount làm total.

### 9.2. Mẫu màn hình có trạng thái tải/không có dữ liệu/lỗi

Tạo `NotesPagingScreen.kt`:

```kotlin
package com.example.learning.notes

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.paging.LoadState
import androidx.paging.compose.collectAsLazyPagingItems
import androidx.paging.compose.itemContentType
import androidx.paging.compose.itemKey

@Composable
fun NotesPagingScreen(
    viewModel: NotesViewModel,
    modifier: Modifier = Modifier
) {
    val pagingItems = viewModel.pagingData.collectAsLazyPagingItems()
    val search by viewModel.searchText.collectAsStateWithLifecycle()
    val message by viewModel.message.collectAsStateWithLifecycle()

    Column(
        modifier = modifier
            .fillMaxSize()
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        OutlinedTextField(
            value = search,
            onValueChange = viewModel::onSearchChanged,
            label = { Text("Tìm ghi chú") },
            modifier = Modifier.fillMaxWidth(),
            singleLine = true
        )

        Row(
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                text = "Ghi chú đã lưu",
                style = MaterialTheme.typography.titleMedium,
                modifier = Modifier.weight(1f)
            )
            TextButton(onClick = { pagingItems.refresh() }) {
                Text("Làm mới")
            }
        }

        message?.let { Text(it) }

        // Nếu còn item cũ nhưng refresh gặp lỗi, vẫn thông báo nhẹ.
        if (pagingItems.itemCount > 0 &&
            pagingItems.loadState.refresh is LoadState.Error
        ) {
            Text(
                "Không thể làm mới dữ liệu. Kiểm tra và thử lại."
            )
            TextButton(onClick = { pagingItems.retry() }) {
                Text("Thử lại làm mới")
            }
        }

        Box(modifier = Modifier.weight(1f)) {
            LazyColumn(
                modifier = Modifier.fillMaxSize(),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                items(
                    count = pagingItems.itemCount,
                    key = pagingItems.itemKey { it.noteId },
                    contentType = pagingItems.itemContentType {
                        "note-row"
                    }
                ) { index ->
                    val note = pagingItems[index]

                    if (note == null) {
                        // Dự phòng nếu bật placeholders sau này.
                        Text("Đang tải ghi chú...")
                    } else {
                        NoteListRow(
                            note = note,
                            onDelete = {
                                viewModel.onDeleteClicked(note.noteId)
                            }
                        )
                    }
                }

                when (pagingItems.loadState.append) {
                    is LoadState.Loading -> {
                        item(key = "footer-loading") {
                            Text("Đang tải thêm ghi chú...")
                        }
                    }
                    is LoadState.Error -> {
                        item(key = "footer-error") {
                            Column {
                                Text("Không tải được trang tiếp theo.")
                                Button(
                                    onClick = {
                                        pagingItems.retry()
                                    }
                                ) {
                                    Text("Thử lại")
                                }
                            }
                        }
                    }
                    is LoadState.NotLoading -> Unit
                }
            }

            when (pagingItems.loadState.refresh) {
                is LoadState.Loading -> {
                    if (pagingItems.itemCount == 0) {
                        CircularProgressIndicator(
                            modifier = Modifier.align(Alignment.Center)
                        )
                    }
                }
                is LoadState.Error -> {
                    if (pagingItems.itemCount == 0) {
                        Column(
                            modifier = Modifier.align(Alignment.Center),
                            horizontalAlignment = Alignment.CenterHorizontally
                        ) {
                            Text("Không thể tải danh sách ghi chú.")
                            Button(
                                onClick = { pagingItems.retry() }
                            ) {
                                Text("Thử lại")
                            }
                        }
                    }
                }
                is LoadState.NotLoading -> {
                    if (pagingItems.itemCount == 0) {
                        Text(
                            "Chưa có ghi chú phù hợp.",
                            modifier = Modifier.align(Alignment.Center)
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun NoteListRow(
    note: NoteListItem,
    onDelete: () -> Unit
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        Column(modifier = Modifier.weight(1f)) {
            Text(
                text = note.title,
                style = MaterialTheme.typography.titleMedium
            )
            Text(
                text = note.snippet,
                style = MaterialTheme.typography.bodyMedium
            )
        }
        TextButton(onClick = onDelete) {
            Text("Xóa")
        }
    }
}
```

**Cách đọc mẫu:**

1. `NotesPagingScreen` chỉ nhận ViewModel đã được cấp bởi Activity, navigation graph hoặc DI; nó không tạo database và repository trong composable.
2. `collectAsLazyPagingItems` gắn luồng PagingData với composition.
3. `LazyColumn.items(count=...)` đọc từng vị trí và kích hoạt tải thêm theo cách Paging quản lý.
4. `pagingItems.itemKey { it.noteId }` dùng khóa ổn định trong **phạm vi một account** của ViewModel. Nếu danh sách chứa nhiều account, phải tạo khóa kết hợp accountId/noteId không đụng nhau.
5. Khi bấm “Xóa”, callback gửi event đến ViewModel. Repository cập nhật Room, từ đó PagingSource được invalidated và dữ liệu mới xuất hiện.
6. `loadState.refresh` điều khiển overlay tải đầu tiên và lỗi refresh; `loadState.append` điều khiển footer tải thêm.
7. Khi đã tải xong và không còn item, UI hiển thị empty state. Không hiển thị empty state chỉ vì `itemCount=0` trong lúc refresh vẫn Loading/Error.

**Giới hạn có chủ đích:** Mẫu không có nút “Thêm” và form sửa, vì chủ đề của bài là **cấp PagingData cho danh sách**. Các màn hình khác vẫn có thể dùng DAO/Repository để thêm/sửa; Room sẽ invalidated nguồn phân trang khi có thay đổi.

### 9.3. Tham số key cần có tính ổn định và duy nhất

Paging không bảo đảm index là identity của note. Ví dụ:
- Ban đầu `[N03, N02, N01]`.
- Người dùng thêm N04 mới nhất vào đầu.
- Danh sách chuyển thành `[N04, N03, N02, N01]`.

Nếu dùng index làm key, các composable row có state có thể bị “gán” nhầm item sau khi thứ tự dịch. Dùng `noteId` (unique trong account) hoặc khóa tổ hợp khi cần.

`itemKey { it.noteId }` tự xử lý placeholder theo helper. Nếu tự cung cấp `key = { index -> pagingItems[index]?.noteId }`, bạn có thể gặp null/duplicate keys trước khi page nạp. Hãy ưu tiên helper của Paging Compose thay vì tự chế khóa từ index.

### 9.4. itemContentType khi nào hữu ích?

`itemContentType { "note-row" }` trả một loại content cho những note row có cấu trúc giống nhau. Compose có thể tận dụng content type để tái sử dụng composition phù hợp trong danh sách. Nếu danh sách trộn note, header, quảng bá hoặc placeholder có layout khác, nên trả content type khác tương ứng.

Trong mẫu này, footer tải thêm/lỗi được khai báo bằng `item(...)` riêng. `itemContentType` cho những note row không tự quyết định content type của footer.

## 10. Hiểu loadState.refresh, append, prepend

Paging 3 chia tải dữ liệu thành ba hướng:

| Load type | Khi nào | UI cần thể hiện |
| --- | --- | --- |
| `REFRESH` | Lần tải đầu, refresh mới hoặc thế hệ mới | Spinner/lỗi toàn màn hình nếu chưa có dữ liệu; cập nhật khi còn dữ liệu cũ |
| `APPEND` | Cuộn gần cuối các item đã nạp | Footer “Đang tải thêm”, lỗi trang tiếp theo + retry |
| `PREPEND` | Tải dữ liệu phía trước vùng hiện tại, khi nguồn và cách dùng cho phép | Header tải thêm/lỗi ở đầu nếu có nhu cầu |

Mỗi loại có các trạng thái:

- `LoadState.Loading`: đang có load.
- `LoadState.NotLoading`: không tải/lỗi; có thể kèm `endOfPaginationReached`.
- `LoadState.Error`: một load thất bại và giữ lỗi tương ứng.

### 10.1. Phân biệt refresh lỗi với append lỗi

Ví dụ người dùng đã thấy 40 note, rồi cuộn để load thêm 20:
- 40 note đã hiển thị có thể **vẫn còn**.
- `loadState.append` trở thành `Error`.
- UI nên cho retry trang tiếp theo mà **không xóa 40 note đã hiện**.

Ngược lại, app mới mở chưa có item:
- `loadState.refresh = Loading` → spinner.
- Nếu truy vấn lỗi → `Error` và có nút retry.
- Nếu tải thành công nhưng truy vấn không có note → `NotLoading` với `itemCount=0` và empty state.

Đừng dùng một Boolean `isLoading` duy nhất để bao trùm mọi trường hợp, vì người dùng sẽ không biết “đang tải lần đầu” và “đang tải trang tiếp” khác nhau.

### 10.2. retry() khác refresh()

| Phương thức | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `pagingItems.retry()` | Thử lại các load đã lỗi của generation hiện tại | Mất mạng khi append, lỗi truy vấn nhất thời |
| `pagingItems.refresh()` | Yêu cầu thế hệ PagingData mới, làm mới nguồn | Người dùng kéo để làm mới hoặc nhấn nút Làm mới |
| Room invalidation | Ghi Room làm source cũ invalidated, Pager tạo generation mới | Thêm/sửa/xóa mềm note |
| Đổi query | Repository/flatMapLatest tạo Pager mới | Từ khóa đổi từ “Room” sang “Compose” |

**Trong ví dụ chỉ đọc Room**, bấm `refresh()` **không tự gọi API mạng**, vì Pager không có `RemoteMediator`. Nó làm mới nguồn local/đọc lại SQLite. Để “Làm mới từ server”, bạn cần trigger riêng của Repository/SyncCoordinator hoặc dùng `RemoteMediator` phù hợp.

Không gọi `pagingItems.refresh()` trong thân composable:
 
```kotlin
// SAI: composable có thể recompose nhiều lần.
@Composable
fun BadScreen(items: androidx.paging.compose.LazyPagingItems<NoteListItem>) {
    items.refresh()
}
```

Đoạn này chỉ minh họa anti-pattern. Refresh nên đến từ **event người dùng** hoặc một **lifecycle effect với điều kiện kích hoạt rõ ràng**; không phát lại mỗi lần UI vẽ.

### 10.3. LoadState khi có RemoteMediator

Trong Pager chỉ đọc Room, `loadState.source` mô tả load từ database và không có mediator. Nếu sau này dùng `RemoteMediator`:
- `loadState.source.refresh` biểu thị trạng thái nguồn Room;
- `loadState.mediator?.refresh` biểu thị trạng thái phần network/cache mediator;
- các thuộc tính tiện ích `loadState.refresh`/`append` là trạng thái tổng hợp theo quy tắc của Paging, có thể ưu tiên mediator.

Do đó, đừng xem spinner mạng và trạng thái danh sách đã trình bày là **cùng một tín hiệu** trong tất cả kiến trúc. Tài liệu Paging khuyến nghị đọc đúng `source` hoặc `mediator` khi UX cần phân biệt “đã lấy cache xong” và “đang đồng bộ mạng”.

## 11. Thêm, sửa, xóa trong Room: Paging có tự cập nhật không?

### 11.1. Ví dụ xóa mềm từ màn hình

Người dùng đang xem A/N01. Callback:
 
```kotlin
viewModel.onDeleteClicked("N01")
```

ViewModel gọi `repository.deleteNote("A", "N01")`, DAO thực thi:

```sql
UPDATE notes
SET deletedAtEpochMs = 9000
WHERE accountId = 'A'
  AND noteId = 'N01'
  AND deletedAtEpochMs IS NULL;
```

Thời điểm `9000` ở đây là dữ kiện ví dụ; mã thật lấy `nowMillis()` theo chính sách ứng dụng.

Vì query `notesPagingSource("A")` có `WHERE deletedAtEpochMs IS NULL`, A/N01 không còn nằm trong kết quả sau database update. Room invalidated PagingSource; Pager tải lại dữ liệu và Compose cập nhật danh sách. **Không cần** tự sửa một `mutableStateListOf` trong UI rồi đồng thời yêu cầu Room làm nguồn sự thật — sẽ có hai state dễ lệch.

### 11.2. Thêm note mới ở đầu danh sách

Giả sử note N03 có `updatedAtEpochMs=1000`, N02=2000, N01=3000. Khi insert N04 với mốc 4000:

```text
Trước: [N01 (3000), N02 (2000), N03 (1000)]
Sau:  [N04 (4000), N01 (3000), N02 (2000), N03 (1000)]
```

Các index thay đổi nhưng key `noteId` giữ identity đúng. Trong app, scroll position sau invalidation được Paging/Compose khôi phục theo khả năng của presenter và source; **không hứa mọi thay đổi vẫn giữ chính xác cùng pixel** nếu tập dữ liệu và thứ tự đã thay đổi nhiều.

Nếu yêu cầu “giữ vị trí đọc khi note mới xuất hiện”, cần thiết kế thêm chính sách scroll anchor, khóa item và kiểm thử thực tế; không chỉ đặt `ORDER BY` rồi cho rằng UX luôn ổn.

### 11.3. Ghi liên tục làm invalidation nhiều lần

Một bảng ghi chú có thể được đồng bộ bằng nhiều INSERT/UPDATE. Nếu thực hiện từng hàng trong những transaction độc lập, Room có thể phát nhiều invalidations và yêu cầu load lại. Khi nhận **một lô dữ liệu hợp lệ** từ sync, dùng DAO insertAll hoặc `database.withTransaction { ... }` để áp dụng nhất quán và giảm trạng thái nửa vời.

**Không giữ Room transaction mở qua HTTP**. Lấy dữ liệu mạng trước, sau đó áp dụng thay đổi vào Room trong transaction; hệ thống Paging sẽ phản ứng với state đã commit.

### 11.4. Invalidation không có nghĩa mọi row được tải lại ngay

Sau khi Room invalidate, Paging có thể phát một generation mới và load vùng cần thiết cho UI. Điều này khác việc ngay lập tức tạo `List` chứa toàn bộ database mới. Vì vậy bài toán “có 50.000 note” vẫn hưởng lợi từ phân trang khi bảng thay đổi.

Tùy số thay đổi và hành vi source, một số trang có thể được tải lại; benchmark cho dữ liệu thật vẫn cần thiết.

## 12. Tìm kiếm và bộ lọc: mỗi truy vấn là một generation khác

### 12.1. Truy vấn tìm kiếm tại DAO

DAO đã có:

```kotlin
@Query(
    "SELECT * FROM notes " +
    "WHERE accountId = :accountId " +
    "AND deletedAtEpochMs IS NULL " +
    "AND (title LIKE :pattern ESCAPE '\\' " +
    "OR body LIKE :pattern ESCAPE '\\') " +
    "ORDER BY updatedAtEpochMs DESC, noteId ASC"
)
fun searchNotesPagingSource(
    accountId: String,
    pattern: String
): PagingSource<Int, NoteEntity>
```

**Truy vấn là một bộ dữ liệu khác** khi pattern đổi; nếu giữ source/Pager cũ và chỉ “lọc UI trong viewport” thì người dùng sẽ không thấy các note phù hợp nhưng chưa được tải.

Sai:
 
```kotlin
// SAI nếu tính năng yêu cầu tìm toàn bộ ghi chú:
val onlyLoaded = pagingItems.itemSnapshotList.items
    .filter { it.title.contains("Room") }
```

`itemSnapshotList.items` chỉ chứa các item **đã nạp**; nó không đại diện tất cả hàng trong Room. Lọc nó làm mất kết quả ở trang chưa tải. Với tìm kiếm toàn database, đưa `WHERE` vào DAO và cấp source/Pager cho query mới.

### 12.2. Escape wildcard cho LIKE

`makeContainsPattern` trong Repository:
- thêm `%` đầu/cuối để tìm substring;
- escape `%` để người dùng gõ `100%` sẽ tìm dấu phần trăm literal;
- escape `_` vì SQLite hiểu nó là wildcard một ký tự;
- escape `\` làm ký tự escape nhất quán.

| Người dùng nhập | Pattern được bind | Kết quả mong muốn |
| --- | --- | --- |
| `Room` | `%Room%` | Ghi chú có chữ Room |
| `100%` | `%100\%%` | Ghi chú chứa đúng “100%” |
| `task_1` | `%task\_1%` | Ghi chú chứa “task_1”, không phải taskA1 |
| `C:\notes` | `%C:\\notes%` | Ghi chú chứa dấu backslash |

Room parameter binding bảo vệ giá trị đầu vào khỏi bị ghép thành cú pháp SQL tùy tiện; escaping ký tự LIKE giúp **semantics tìm literal** đúng hơn. Đây là **hai vấn đề khác nhau**.

SQLite `LIKE` mặc định không giải quyết đầy đủ tìm kiếm tiếng Việt **không dấu**, stemming hoặc case folding toàn bộ Unicode. Với kho lớn/tìm kiếm nâng cao, cân nhắc index FTS và tokenizer/normalization phù hợp, không chỉ thêm `LIKE` rồi xem đó là search engine đa ngôn ngữ.

### 12.3. SearchText không phải dữ liệu của PagingSource

`searchText` là **state của ViewModel/UI**, không phải một biến mutable bên trong source. Khi query thay đổi, `flatMapLatest`:
 
```text
"" (mọi note của A)  ── Pager #1 ── PagingSource #1
                 |
Người dùng gõ "Ro"
                 |
                 └─────────── Pager #2 ── searchPagingSource("%Ro%")
                              |
Người dùng gõ "Room"
                              |
                              └──── Pager #3 ── searchPagingSource("%Room%")
```

Sau khi chuyển query, collector của generation cũ không còn là nguồn hiện tại. `debounce` và `distinctUntilChanged` giảm số lần thay đổi nguồn do thao tác gõ, nhưng không bảo đảm một query không bao giờ bị thực hiện lại; Room invalidation hoặc refresh vẫn có thể load thêm.

### 12.4. Có nên reset vị trí cuộn khi tìm kiếm?

Đối với UI tìm kiếm, người dùng thường mong xem **kết quả đầu tiên** của query mới thay vì giữ index 300 của danh sách cũ.

Có thể lưu `LazyListState`:

```kotlin
val listState = rememberLazyListState()

LaunchedEffect(search) {
    listState.scrollToItem(0)
}

LazyColumn(state = listState) {
    // items(...) lấy từ Paging như mục 9
}
```

Đây là **đoạn minh họa thêm vào NotesPagingScreen**, không phải tệp Kotlin độc lập; cần import `androidx.compose.foundation.lazy.rememberLazyListState` và `androidx.compose.runtime.LaunchedEffect`. Khi `search` đổi từng phím, effect có thể chạy nhiều lần; có thể chọn reset theo query đã debounce ở ViewModel thay vì text thô nếu UX yêu cầu ít giật.

Khi đổi **accountId**, nên reset màn hình và scroll state cùng lúc với việc tạo paging stream đúng account; không giữ vị trí và item cache của A trên giao diện B.

## 13. Giới hạn offline-first: Paging từ Room chưa tự đồng bộ

### 13.1. Local-only vẫn dùng được khi mất mạng

Ví dụ hiện tại không có HTTP request nào trong `NotesDao` hoặc `Pager`:

```text
Compose
   |
   v
Flow<PagingData<NoteListItem>>
   |
   v
Room PagingSource
   |
   v
SQLite file trên thiết bị
```

**Ưu điểm:** Sau khi dữ liệu đã được lưu trong Room, app có thể cuộn danh sách ngay cả khi mất mạng, trong giới hạn dữ liệu local và điều kiện database vẫn đọc được.

**Giới hạn:** Không có dữ liệu mới từ máy khác nếu app chưa có cơ chế đồng bộ. `PagingData` chỉ phản ánh **nội dung trong Room**.

### 13.2. Hai kiến trúc đồng bộ phổ biến

| Kiến trúc | Luồng dữ liệu | Khi thích hợp |
| --- | --- | --- |
| Room + SyncCoordinator/WorkManager riêng | Worker kéo thay đổi API vào Room; Room PagingSource invalidated và UI cập nhật | Đồng bộ offline theo lịch, delta/cursor, mutation outbox, cần bền vững ngoài UI |
| Room + `RemoteMediator` | Paging yêu cầu thêm dữ liệu; mediator gọi API, cập nhật Room; source Room đọc dữ liệu vừa cache | Danh sách server phân trang cần tải theo nhu cầu cuộn, remote keys/snapshot cần quản lý |

Không phải mọi ứng dụng phải dùng **cả** WorkManager và RemoteMediator. WorkManager phù hợp cho công việc cần bền vững và retry khi UI không còn. RemoteMediator phù hợp để nối **pagination từ API** với cache Room. Trong app phức tạp, có thể kết hợp, nhưng phải tránh hai bộ điều phối độc lập cùng xóa/ghi cache mà không có transaction và chính sách nhất quán.

### 13.3. RemoteMediator không thay Room là nguồn sự thật

Một Pager có RemoteMediator có cấu trúc:

```kotlin
// Pseudocode minh họa kiến trúc; cần tạo NoteRemoteMediator thực tế.
@OptIn(androidx.paging.ExperimentalPagingApi::class)
fun pagedNotesWithNetwork(
    accountId: String,
    database: NotesDatabase,
    mediator: androidx.paging.RemoteMediator<Int, NoteEntity>
): Flow<PagingData<NoteEntity>> =
    Pager(
        config = PagingConfig(pageSize = 20),
        remoteMediator = mediator,
        pagingSourceFactory = {
            database.notesDao().notesPagingSource(accountId)
        }
    ).flow
```

**Đây chưa phải implementation RemoteMediator**. Một mediator thật cần:
- `load(loadType, state)` xử lý REFRESH/APPEND/PREPEND;
- remote key/cursor để biết trang API cần lấy, độc lập account/query;
- `database.withTransaction` ghi dữ liệu và remote keys đồng thời;
- chính sách refresh, dedup, lỗi mạng và xác thực;
- tránh xóa dữ liệu local đang có pending writes khi nhận snapshot mới;
- không coi hết trang local là hết trang server.

Room vẫn cấp `PagingSource`; mediator chỉ **bổ sung dữ liệu vào Room** khi cần. Nếu ứng dụng ghi chú đồng bộ theo delta/cursor chứ không API-paginate danh sách, worker đồng bộ có thể là thiết kế trực tiếp hơn.

### 13.4. Xóa mềm và outbox liên quan Paging thế nào?

Giả sử người dùng offline xóa N02:
 
```text
ViewModel: onDeleteClicked("N02")
        |
        v
Room transaction:
  notes.deletedAtEpochMs = ...
  outbox insert DELETE(account=A, noteId=N02, operationId=R2)
        |
        +----> Room source invalidated -> N02 biến mất khỏi LazyColumn
        |
        v
WorkManager khi có mạng -> DELETE HTTP
        |
        v
Server xác nhận, phát tombstone đến thiết bị khác
```

**Paging chỉ đọc danh sách local đã lọc xóa mềm.** Nó **không ghi outbox** và **không gửi DELETE đến server**. Repository phải bảo toàn cả trạng thái hiển thị và thao tác đồng bộ; backend phải công bố sự kiện xóa cho các thiết bị còn lại.

Trong code demo `NoteRepository.deleteNote` chỉ đánh dấu soft delete để cho thấy invalidation. **Chưa có outbox/API**. Đừng dùng nguyên method đó để tuyên bố “đã xóa trên mọi thiết bị”.

### 13.5. Không để Paging làm lộ dữ liệu khi đổi tài khoản

Tầng Room:
 
```sql
SELECT *
FROM notes
WHERE accountId = :accountId
  AND deletedAtEpochMs IS NULL
ORDER BY updatedAtEpochMs DESC, noteId ASC;
```

Tầng Repository phải xác nhận accountId từ phiên người dùng đã xác thực, chứ không chỉ tin tham số từ một ô text. Tầng ViewModel giữ paging stream theo owner/session. Tầng server (nếu có RemoteMediator) kiểm tra quyền trên mọi API request.

Nếu cả A và B có noteId `N01`, query thiếu accountId **có thể trả note của sai tài khoản**. Phân trang không sửa được sai lầm phân quyền — nó chỉ đọc **một phần của tập dữ liệu đã chọn**.

## 14. Kiểm thử DAO Room + PagingData

Bài này cần hai nhóm kiểm thử khác nhau:

- **Kiểm thử Room query:** account isolation, soft delete, tìm kiếm literal và thứ tự sắp xếp.
- **Kiểm thử Paging pipeline:** `Pager` có tải theo index, `Flow<PagingData>` có những item mong đợi, UI không cần tự load toàn bộ dữ liệu.

Với Room thật, nên chạy test trên emulator/thiết bị ở `src/androidTest`. `Room.inMemoryDatabaseBuilder` tạo SQLite database thử nghiệm không ghi thành file dài hạn; nó kiểm tra SQL được Room sinh và sự tương thích với `PagingSource`.

### 14.1. Paging-testing.asSnapshot

Paging cung cấp artifact `androidx.paging:paging-testing`. Extension `asSnapshot()` của `Flow<PagingData<T>>` cho phép mô phỏng người dùng cuộn đến index rồi trả về `List<T>` gồm những item đã nạp trong snapshot.

```kotlin
val snapshot = pagerFlow.asSnapshot {
    scrollTo(index = 35)
}
```

Đây là cách test luồng phân trang mà không cần mở `LazyColumn` thật. Nó **không** phải câu lệnh “đọc mọi item” trong UI production; `asSnapshot` được thiết kế dành cho test.

### 14.2. Ví dụ instrumented test

Đặt file `NotePagingTest.kt` trong `src/androidTest/java/com/example/learning/notes`. Các entity/DAO/database dùng chính mẫu của các mục 4–6.

```kotlin
package com.example.learning.notes

import android.content.Context
import androidx.paging.Pager
import androidx.paging.PagingConfig
import androidx.paging.PagingData
import androidx.paging.testing.asSnapshot
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NotePagingTest {
    private lateinit var database: NotesDatabase
    private lateinit var dao: NotesDao

    @Before
    fun setup() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()
        database = Room.inMemoryDatabaseBuilder(
            context,
            NotesDatabase::class.java
        ).build()
        dao = database.notesDao()
    }

    @After
    fun cleanup() {
        database.close()
    }

    private fun note(
        account: String,
        id: String,
        title: String,
        body: String = "",
        updatedAt: Long = 1L,
        deletedAt: Long? = null
    ) = NoteEntity(
        accountId = account,
        noteId = id,
        title = title,
        body = body,
        updatedAtEpochMs = updatedAt,
        deletedAtEpochMs = deletedAt
    )

    private fun paged(
        account: String,
        query: String = ""
    ): Flow<PagingData<NoteEntity>> =
        Pager(
            config = PagingConfig(
                pageSize = 10,
                initialLoadSize = 10,
                prefetchDistance = 2,
                enablePlaceholders = false
            ),
            pagingSourceFactory = {
                if (query.isBlank()) {
                    dao.notesPagingSource(account)
                } else {
                    dao.searchNotesPagingSource(
                        account,
                        makeContainsPattern(query)
                    )
                }
            }
        ).flow

    @Test
    fun pagingReadsSeveralPagesInStableOrder() = runTest {
        val notesA = (1..75).map { n ->
            note(
                account = "A",
                id = "N" + n.toString().padStart(3, '0'),
                title = "Ghi chú " + n,
                updatedAt = n.toLong()
            )
        }
        dao.insertAll(notesA)

        // Cùng noteId N010 nhưng thuộc account B: không lọt vào A.
        dao.insertAll(
            listOf(
                note(
                    account = "B",
                    id = "N010",
                    title = "Riêng B",
                    updatedAt = 1000L
                ),
                note(
                    account = "A",
                    id = "DELETED",
                    title = "Đã xóa",
                    updatedAt = 2000L,
                    deletedAt = 3000L
                )
            )
        )

        val snapshot = paged("A").asSnapshot {
            // Nạp vượt quá 1 trang.
            scrollTo(index = 35)
        }

        assertTrue(snapshot.size >= 36)
        assertEquals("N075", snapshot[0].noteId)
        assertEquals("N040", snapshot[35].noteId)
        assertTrue(snapshot.all { it.accountId == "A" })
        assertFalse(snapshot.any { it.noteId == "DELETED" })
    }

    @Test
    fun searchEscapesPercentAndUnderscore() = runTest {
        dao.insertAll(
            listOf(
                note("A", "PERCENT", "Đã đạt 100%"),
                note("A", "PERCENT_FALSE", "Đã đạt 1000"),
                note("A", "UNDERSCORE", "task_1"),
                note("A", "UNDERSCORE_FALSE", "taskA1")
            )
        )

        val percent = paged("A", "100%").asSnapshot()
        val underscore = paged("A", "task_1").asSnapshot()

        assertEquals(
            listOf("PERCENT"),
            percent.map { it.noteId }
        )
        assertEquals(
            listOf("UNDERSCORE"),
            underscore.map { it.noteId }
        )
    }

    @Test
    fun softDeleteRemovesNoteFromNewPagingSnapshot() = runTest {
        dao.insertAll(
            listOf(
                note("A", "N01", "Kotlin", updatedAt = 30L),
                note("A", "N02", "Compose", updatedAt = 20L),
                note("B", "N01", "Ghi chú riêng B", updatedAt = 40L)
            )
        )

        val before = paged("A").asSnapshot()
        assertEquals(
            listOf("N01", "N02"),
            before.map { it.noteId }
        )

        assertEquals(
            1,
            dao.softDelete("A", "N01", nowEpochMs = 100L)
        )

        // Một Pager mới đọc đúng trạng thái Room đã commit.
        val after = paged("A").asSnapshot()
        assertEquals(
            listOf("N02"),
            after.map { it.noteId }
        )

        // Xóa A/N01 không làm mất B/N01.
        assertEquals(
            listOf("N01"),
            paged("B").asSnapshot().map { it.noteId }
        )
    }

    @Test
    fun emptyAccountReturnsEmptySnapshot() = runTest {
        dao.insertAll(
            listOf(note("A", "N01", "Room", updatedAt = 1L))
        )
        assertTrue(paged("B").asSnapshot().isEmpty())
    }
}
```

**Phân tích test:**
- `pagingReadsSeveralPagesInStableOrder` tạo 75 note thuộc A, cuộn đến item thứ 36; xác nhận item tương ứng theo thứ tự giảm dần. Note của B và note đã xóa mềm không xuất hiện.
- `searchEscapesPercentAndUnderscore` xác minh `100%` và `task_1` là **chuỗi literal**, không wildcard.
- `softDeleteRemovesNoteFromNewPagingSnapshot` đọc snapshot mới sau khi Room được UPDATE; B/N01 vẫn còn dù A/N01 bị ẩn.
- `emptyAccountReturnsEmptySnapshot` xác minh tài khoản không có dữ liệu không thể nhìn thấy note của A.

**Giới hạn rõ ràng:** Test `softDeleteRemovesNoteFromNewPagingSnapshot` tạo **Pager mới sau UPDATE**, vì vậy nó xác minh dữ liệu sau commit và query/filter đúng. Để chứng minh **cùng một UI/Pager đang hoạt động** tự nhận generation mới khi Room invalidated, cần thêm test kiểm tra Flow emissions/generation và Compose integration trong một phiên collector liên tục, hoặc test UI có thao tác xóa và chờ item biến mất.

### 14.3. Tránh các test phụ thuộc sleep

Không dùng:

```kotlin
Thread.sleep(1000)
assertEquals(...)
```

Đây là cách dễ gây test lúc pass lúc fail khi thiết bị chậm. Với coroutine/Paging, `runTest`, `asSnapshot` và những cơ chế chờ điều kiện/idle của Compose test giúp test dựa trên trạng thái thật thay vì mốc thời gian phỏng đoán.

Khi dùng Room in-memory:
- đóng database trong `@After`;
- mỗi test tạo dữ liệu riêng để không bị rò state giữa ca;
- không bật `allowMainThreadQueries()` chỉ để “làm test chạy” nếu không thật sự cần;
- xác nhận query với SQLite thật, không chỉ mock DAO trả danh sách tĩnh.

### 14.4. Test ViewModel mapping và cachedIn

Trong unit test tầng ViewModel, có thể tạo fake Repository trả một nguồn `Flow<PagingData<NoteEntity>>` từ `asPagingSourceFactory` hoặc `PagingData.from`, rồi dùng `asSnapshot` kiểm tra UI model sau map.

Nên xác minh:
1. `searchText="Room"` khiến Repository nhận query Room, không chỉ lọc các rows đã tải;
2. note ID giữ nguyên sau map;
3. một collector mới trên ViewModel còn sống có thể nhận dữ liệu PagingData đã cache;
4. thay query không còn trả trang cũ;
5. ViewModel bị clear thì cache cũ không còn là nguồn để dùng cho account khác.

Đối với kiểm thử thời gian debounce, cấu hình test dispatcher/virtual time phù hợp thay vì đợi thời gian thật. Trong bài này chưa cung cấp test factory/DI hoàn chỉnh, vì nó phụ thuộc vào kiến trúc dự án.

### 14.5. Compose UI test

Kiểm thử `NotesPagingScreen` qua một ViewModel fake hoặc injected Repository thử nghiệm:
- Màn hình có note nhưng đang append → chỉ footer thể hiện “Đang tải thêm”.
- Mất khả năng tải trang mới → footer hiển thị retry, không biến mất các note đã có.
- Empty state chỉ xuất hiện sau refresh thành công mà không có kết quả.
- Tìm kiếm Room, nhập `100%` hoặc đổi account → danh sách đúng và không rò dữ liệu.
- Bấm Xóa trên một row → action được phát **một lần**, Room update và row biến mất sau khi Paging invalidated.
- Recreate Activity → cache của ViewModel (nếu owner được giữ) có thể tái sử dụng, không tạo lại database.

Với lỗi thực như database bị khóa hoặc schema hỏng, không cần đưa raw stack trace vào UI cho người dùng; test nên xác nhận hiển thị thông điệp hợp lý và nút retry.

## 15. Hiệu năng, tài nguyên và thiết kế index

### 15.1. Paging giải quyết vấn đề gì, không giải quyết gì?

| Vấn đề | Paging giúp | Còn phải làm |
| --- | --- | --- |
| Không muốn tải 50.000 entity ngay lúc mở | Có: load theo vùng | Chọn pageSize, đo RAM/CPU |
| Room trả danh sách lớn mỗi lần bảng đổi | Giảm lượng dữ liệu nạp cho viewport | Tối ưu SQL/invalidation nếu bảng thay đổi rất thường |
| Compose chỉ dựng UI viewport | Kết hợp tốt với LazyColumn | Khóa ổn định, nội dung row nhẹ |
| Query `LIKE "%term%"` quét bảng lớn | **Không tự sửa SQL scan** | FTS, index/search policy, profiling |
| App có nhiều tài khoản | **Không tự kiểm soát phân quyền** | Mọi query theo accountId và auth scope |
| Server có hàng triệu note | **Không tự gọi network** | RemoteMediator hoặc sync coordinator |
| Bản sửa ngoại tuyến chưa gửi | **Không tự tạo outbox** | Room transaction + WorkManager/API |
| Database migration | **Không tự bảo toàn schema** | Room migrations và test |
| Bộ trang “lấy một lần dùng mãi” | Không: source có thể bị invalidated | cachedIn đúng scope, test refresh behavior |

### 15.2. Index theo WHERE và ORDER BY

DAO của bài dùng:

```sql
SELECT *
FROM notes
WHERE accountId = :accountId
  AND deletedAtEpochMs IS NULL
ORDER BY updatedAtEpochMs DESC, noteId ASC;
```

Với dữ liệu lớn, có thể cân nhắc index tổng hợp chứa:
- `accountId`: lọc account;
- `deletedAtEpochMs`: điều kiện xóa mềm;
- `updatedAtEpochMs` và `noteId`: hỗ trợ sort ổn định.

Tuy nhiên, thứ tự cột và thứ tự ASC/DESC trong index phụ thuộc query cụ thể, phân bố dữ liệu và planner. Không nên thêm “một index cho mọi cột” chỉ vì nó có vẻ đầy đủ. Dùng `EXPLAIN QUERY PLAN` và profile trên bộ dữ liệu tương tự sản phẩm thật; nhiều index làm INSERT/UPDATE chậm và chiếm thêm storage.

### 15.3. Tránh công việc nặng trong mỗi item

`PagingData.map { entity -> ... }` và `NoteListRow` nên thực hiện công việc nhẹ:
- không decode bitmap lớn từ BLOB bên trong row;
- không gọi network trong composable;
- không parse JSON đồ sộ mỗi lần recompose;
- không mở Room database mỗi lần item hiện;
- không tự đếm toàn bảng từ từng row.

Hình ảnh nên dùng image loader phù hợp Compose và cache. Thống kê tổng số note cần được tính riêng theo yêu cầu, không ép mỗi item tham gia query count.

### 15.4. pageSize không phải số item “chính xác mỗi giây”

Bắt đầu với `pageSize=20`, `initialLoadSize=40` và `prefetchDistance=10` rồi đo:
- latency mở màn hình;
- số truy vấn SQLite;
- CPU trên thiết bị yếu;
- RAM;
- số lần load thêm khi cuộn;
- tỉ lệ jank;
- phản ứng khi import 1000 note;
- thời gian search khi nhập nhanh.

Nếu note row có ảnh lớn hay nội dung dài, có thể cần pageSize nhỏ hơn. Nếu danh sách chỉ có text ngắn và database nhanh, pageSize lớn hơn có thể hợp lý. Không có một giá trị duy nhất đúng cho mọi app.

### 15.5. maxSize và rớt trang

`PagingConfig.maxSize` giới hạn kích thước dữ liệu được giữ khi dùng Paging, nhưng Paging có quy tắc giữ các trang gần viewport và ngưỡng tối thiểu; không hiểu nó như “cắt chính xác còn N item ngay lập tức”.

Khi các trang cũ bị rớt khỏi bộ nhớ, cuộn trở lại có thể kích hoạt load lại. Điều này là một phần trade-off giữa RAM và chi phí query, không phải bug trong RecyclerView/Compose.

### 15.6. Placeholder và tổng số hàng

Nếu bật `enablePlaceholders=true`:
- presenter có thể có những vị trí placeholder đại diện cho item chưa nạp;
- `pagingItems[index]` có thể là `null`;
- `itemKey` của Paging Compose có cách xử lý placeholder;
- Room/query source phải hỗ trợ số lượng item và các load keys tương ứng.

Với `enablePlaceholders=false` như demo, UI không cố thể hiện mọi vị trí chưa tải. Vì vậy bạn **không thể dùng `itemCount` để hiển thị tổng note toàn database**. Nếu màn hình cần “1–20 trong số 8.276”, thêm truy vấn count hoặc một nguồn metadata có độ nhất quán được định nghĩa.

## 16. Lỗi thường gặp và cách chẩn đoán

| Dấu hiệu | Nguyên nhân có thể | Cách sửa |
| --- | --- | --- |
| `Cannot find implementation for NotesDatabase` | KSP/Room compiler chưa cấu hình hoặc version không tương thích | Kiểm tra plugin và `room-compiler` |
| Không resolve `PagingSource` từ Room DAO | Thiếu `room-paging` (Room 2), thiếu `paging-runtime` hoặc trộn Room 3 | Thêm đúng artifact và namespace tương ứng |
| Không resolve `collectAsLazyPagingItems` | Thiếu `paging-compose` hoặc import sai | Thêm dependency và `androidx.paging.compose.collectAsLazyPagingItems` |
| UI tải cả 50.000 note trước khi hiển thị | DAO trả `Flow<List>` thay `PagingSource` | Dùng `PagingSource<Int, NoteEntity>` với Pager |
| Cuộn không load thêm | UI chỉ hiển thị `itemSnapshotList.items` hoặc đang dùng list tĩnh | Dùng `LazyPagingItems[index]` trong `items(itemCount)` |
| Dữ liệu bị lặp/nhảy sau insert | Query không có thứ tự toàn phần | `ORDER BY updatedAtEpochMs DESC, noteId ASC` |
| Sau UPDATE/Xóa vẫn thấy note cũ | Truy vấn nguồn sai database, quên lọc soft delete, hoặc viết SQL ngoài cơ chế invalidation | Kiểm tra Room transaction/source/invalidation và query |
| Paging không tạo generation mới | Factory luôn trả cùng PagingSource cũ | Gọi DAO trong `pagingSourceFactory` mỗi lần |
| Xoay màn hình lại tải mọi thứ | Chưa dùng `cachedIn(viewModelScope)` hoặc ViewModel không còn owner đúng | Cache cuối chuỗi và scope theo màn hình/account |
| Nhập ký tự search nhưng chỉ tìm trong 20 note đầu | Lọc `itemSnapshotList.items` thay vì toàn Room | Đưa `WHERE` vào `@Query` và tạo Pager theo query mới |
| Search `100%` match bừa | Không escape wildcard LIKE | `makeContainsPattern` và `ESCAPE` |
| Bấm refresh nhưng note trên server không cập nhật | Pager chỉ có Room, không có network sync | Gọi sync riêng hoặc dùng RemoteMediator đúng bài toán |
| Bấm retry không có tác dụng | Không có failed load, hoặc lỗi là bug schema không thể khôi phục bằng retry | Chỉ retry lỗi có thể hồi phục, sửa lỗi gốc |
| Empty state xuất hiện trong lúc đang tải | Chỉ dựa vào `itemCount == 0` | Kết hợp `loadState.refresh` |
| Footer spinner che toàn màn hình | Dùng chung `LoadState.Loading` cho refresh và append | Tách hai trạng thái |
| Khi đang xem B lại thấy note của A | DAO thiếu `accountId`, ViewModel cache theo sai session | Account-scoped query, clear owner/cache khi logout |
| Scroll làm UI giật | Row quá nặng, query thiếu index, page config không hợp lý | Đo jank/SQLite plan, tối ưu row, prefetch |
| Test paging xanh nhưng UI vẫn lỗi sau xóa | Test chỉ đọc snapshot mới, không kiểm tra Room invalidation liên tục | Thêm integration/Compose test với collector đang hoạt động |
| `@Upsert` từ sync làm note đã xóa xuất hiện trở lại | Tầng sync ghi bản cũ không xét version/tombstone | Thiết kế conflict/tombstone, không đổ lỗi cho Paging |
| Room migration làm mất toàn bộ note | Destructive fallback hoặc thiếu migration path | Test schema migration, giữ database name, không xóa dữ liệu production |

**Quy trình chẩn đoán hữu ích:**
1. Xem SQL Room có trả đúng tập và thứ tự không.
2. Xem `PagingSource` có được tạo **mới** trong factory không.
3. Xem `Pager` trả đúng `Flow<PagingData>` và ViewModel có `cachedIn` không.
4. Xem Compose dùng `collectAsLazyPagingItems` và `items(itemCount)` không.
5. Kiểm tra `loadState.refresh/append` để biết không thấy dữ liệu do đang tải, đang lỗi hay thực sự rỗng.
6. Nếu offline, kiểm tra Room có dữ liệu chưa; đừng mong Paging tự lấy server.
7. Khi đổi tài khoản, kiểm tra query và ViewModel scope để bảo đảm ranh giới dữ liệu.

## 17. Bài tập thực hành: danh sách ghi chú dài từ Room

### 17.1. Bối cảnh và dữ kiện

Ứng dụng học Android có một danh sách ghi chú theo từng tài khoản. Màn hình cần tải các ghi chú đang còn, sắp xếp theo cập nhật mới nhất, hỗ trợ tìm kiếm theo title/body và xóa mềm. Người dùng có thể cuộn sâu, chuyển qua màn hình khác rồi quay lại.

Để thực hành, dùng dữ liệu tự tạo như sau:

| Nhóm | Dữ liệu | Quy tắc |
| --- | --- | --- |
| Tài khoản A | **75 note** `N001` đến `N075` | `updatedAtEpochMs = 1..75` tương ứng ID số thứ tự |
| Tài khoản B | **1 note** `N010` | ID trùng A/N010 nhưng là ghi chú riêng của B |
| Note đã xóa mềm của A | `DELETED` | `deletedAtEpochMs=3000`, không thuộc danh sách visible |
| Search đặc biệt A | `PERCENT` title “Tiến độ 100%”; `UNDERSCORE` title “task_1” | Phải tìm literal `%` và `_` |
| Đồng bộ | Chưa có API trong bài chính | Chỉ phân trang local |
| Page config | `pageSize=10`, `initialLoadSize=10`, `prefetchDistance=2` | Dùng trong test |
| Tài khoản đang hiển thị | `A` | Tất cả truy vấn phải lọc accountId=A |

Các mốc `1..75` và `3000` trong ví dụ là **milliseconds giả lập cho test sort**; không đại diện thời gian lịch. Khi nạp dữ kiện search đặc biệt, hãy chọn mốc thời gian/ID phù hợp để không làm thay đổi các assertion về vị trí trong test nhóm 75 note; **đây là ca test độc lập**, không cộng dồn vào bài test sắp xếp nếu không chỉnh expected output.

### 17.2. Phần A — kiến trúc Room/Paging

1. Tạo `NoteEntity` có composite key `(accountId,noteId)`, `updatedAtEpochMs`, `deletedAtEpochMs`.
2. Tạo `NotesDao.notesPagingSource(accountId)` với `SELECT ... WHERE accountId ... AND deletedAtEpochMs IS NULL ORDER BY updatedAtEpochMs DESC, noteId ASC`.
3. Tạo `searchNotesPagingSource(accountId, pattern)` tìm trong title hoặc body; escape `%`, `_` và `\`.
4. Tạo `@Database` chứa NoteEntity/NotesDao; cấu hình Room 2.x, KSP và `room-paging`.
5. Tạo Repository dùng `Pager(PagingConfig(...))` và `pagingSourceFactory` trả **source mới**.
6. Dùng `Flow<PagingData<...>>`, không dùng `Flow<List<...>>` làm đầu ra của màn hình phân trang.

### 17.3. Phần B — ViewModel và Compose

7. ViewModel nhận `accountId="A"` từ phiên đăng nhập đã được xác thực, không từ text nhập tùy ý.
8. Tạo `searchText: StateFlow<String>` và `flatMapLatest` để query mới tạo Pager/generation mới.
9. Dùng `PagingData.map` chuyển entity sang NoteListItem; đặt `cachedIn(viewModelScope)` sau transform.
10. Trong Compose, dùng `collectAsLazyPagingItems`, `LazyColumn.items(count=...)` và `itemKey { it.noteId }`.
11. Hiển thị spinner khi refresh Loading và danh sách chưa có item.
12. Khi append Loading, hiển thị footer, **không che toàn bộ danh sách**.
13. Khi append Error, hiển thị retry chỉ ở cuối list; khi refresh Error và chưa có item, hiển thị retry ở giữa màn hình.
14. Khi refresh thành công và không có item, hiện “Chưa có ghi chú phù hợp”.
15. Bấm Xóa N010 trong tài khoản A, Room đánh dấu xóa mềm, UI cập nhật; B/N010 không bị đụng tới.

### 17.4. Phần C — kiểm thử

16. Seed 75 note A; `asSnapshot { scrollTo(index=35) }` phải có `N075` ở vị trí đầu và `N040` ở index 35 khi sắp xếp đúng.
17. Test query của A không trả note thuộc B.
18. Test tìm `100%` chỉ trả PERCENT, tìm `task_1` chỉ trả UNDERSCORE.
19. Test xóa mềm A/N010 rồi tải snapshot mới: A/N010 không còn, nhưng B/N010 vẫn tồn tại.
20. Test truy vấn với account không có dữ liệu trả empty, UI không hiển thị nhầm lỗi loading thành empty state.
21. Viết một integration/Compose UI test đang mở danh sách, thêm/xóa note qua Room và chờ UI cập nhật từ thế hệ Paging mới.
22. Xoay thiết bị hoặc tái tạo Activity, xác nhận ViewModel còn sống theo owner phù hợp và Paging không phải tải toàn bộ dataset như List ban đầu.
23. Giải thích `refresh()` của nguồn Room khác với “đồng bộ từ server” thế nào.

### 17.5. Tiêu chí tự đánh giá

| Tiêu chí | Bằng chứng đạt |
| --- | --- |
| DAO | Trả `PagingSource<Int, NoteEntity>`, query có accountId và ORDER BY |
| Pager | Có `PagingConfig` và factory tạo nguồn mới |
| ViewModel | `Flow<PagingData<NoteListItem>>` + `cachedIn(viewModelScope)` |
| Compose | `collectAsLazyPagingItems`, `items(itemCount)`, key ổn định |
| Load states | Phân biệt refresh/append loading/error/empty |
| Search | Query trên toàn Room, không chỉ snapshot loaded |
| Soft delete | Room invalidation đưa note khỏi danh sách visible |
| Account isolation | A không đọc/sửa/xóa bản B chỉ vì cùng noteId |
| Kiểm thử | asSnapshot cuộn nhiều trang, search wildcard, xóa mềm |
| Offline-first | Không nhầm Paging với API sync |
| Hiệu năng | Không tạo `List` chứa 75/50.000 item chỉ để UI hiện 10 row |
| Data safety | Không dùng destructive migration cho note người dùng |

### 17.6. Gợi ý tự đối chiếu

Truy vấn cốt lõi cần có:

```kotlin
@Query(
    "SELECT * FROM notes " +
    "WHERE accountId = :accountId " +
    "AND deletedAtEpochMs IS NULL " +
    "ORDER BY updatedAtEpochMs DESC, noteId ASC"
)
fun notesPagingSource(
    accountId: String
): PagingSource<Int, NoteEntity>
```

ViewModel:
 
```kotlin
val pagingData = repository.pagedNotes(accountId, query)
    .cachedIn(viewModelScope)
```

Đoạn ViewModel rút gọn này giả định `query` là giá trị **cố định**. Nếu query từ TextField liên tục đổi, dùng `flatMapLatest` như mục 8 để tạo Pager mới theo query thay vì giữ một flow cố định.

Compose:
 
```kotlin
val rows = viewModel.pagingData.collectAsLazyPagingItems()
LazyColumn {
    items(
        count = rows.itemCount,
        key = rows.itemKey { it.noteId }
    ) { index ->
        val note = rows[index]
        if (note != null) Text(note.title)
    }
}
```

Khi kiểm tra, đừng so sánh `rows.itemCount` với `75` ở lúc vừa mở UI: với placeholders tắt, Paging chưa nhất thiết tải toàn bộ 75 note.

### 17.7. Mở rộng sau bài

- Thêm tính năng chọn “Sắp xếp theo tên” hoặc “Chỉ xem ghi chú ghim”, mỗi lựa chọn tạo query/source với `ORDER BY` ổn định.
- Dùng `RemoteMediator` cho một REST API có cursor/page key, quản lý remote keys theo account/query.
- Kết nối WorkManager lấy delta và áp dụng tombstone từ server vào Room; xác nhận Paging tự invalidated.
- Dùng FTS cho tìm kiếm tiếng Việt không dấu trên bộ note lớn, benchmark với `LIKE`.
- Đo jank danh sách khi 10.000–50.000 note và thử thay `pageSize`/`prefetchDistance`.
- Viết migration thêm index/soft delete, test từ bản database đã phát hành trước đó.
- Thiết kế test bảo mật chuyển account từ A sang B khi cả hai có noteId N010.

## 18. Câu hỏi tự kiểm tra

**1. Vì sao `LazyColumn` không đủ thay thế Paging 3?**  
Vì LazyColumn lười dựng UI item nhưng không làm câu SELECT của Room tự phân trang. Nếu DAO trả List tất cả 50.000 note, app vẫn đã đọc/giữ toàn bộ entity.

**2. DAO Room cần return type gì để Paging 3 dùng trực tiếp?**  
`PagingSource<Int, NoteEntity>` trong ví dụ Room 2.x; `Int` là kiểu key do Room PagingSource quản lý, `NoteEntity` là kiểu dữ liệu.

**3. Vì sao method `notesPagingSource` không cần `suspend`?**  
Nó tạo PagingSource; việc tải dữ liệu được thực hiện sau bởi Pager/Room khi có LoadParams.

**4. `Pager` dùng tham số bắt buộc nào trong ví dụ?**  
`PagingConfig` và `pagingSourceFactory` có khả năng tạo PagingSource mới.

**5. `Flow<PagingData<NoteEntity>>` có phải `Flow<List<NoteEntity>>` không?**  
Không. PagingData biểu diễn một thế hệ dữ liệu phân trang, chỉ tải phần cần thiết.

**6. `cachedIn(viewModelScope)` giúp gì?**  
Cache/chia sẻ dữ liệu Paging trong lifetime ViewModel, hỗ trợ UI recollect và giảm tải lại không cần thiết; không thay lưu trữ Room hoặc backend.

**7. Dùng `items(index)` trực tiếp làm key có ổn không?**  
Không nếu thứ tự item có thể đổi. Dùng ID ổn định `noteId` trong một account, hoặc khóa phối hợp account/note khi danh sách nhiều account.

**8. `PagingConfig.pageSize=20` có nghĩa mọi SQL query trả đúng 20 hàng?**  
Không. Đây là kích thước gợi ý; initial load, prefetch và refresh có thể yêu cầu số item khác.

**9. `enablePlaceholders=false` thì `itemCount` có phải tổng note trên Room không?**  
Không. Nó phản ánh số vị trí item hiện tại của presenter; cần COUNT query riêng nếu muốn tổng thật.

**10. Vì sao phải có `ORDER BY updatedAtEpochMs DESC, noteId ASC`?**  
Để xác định thứ tự toàn phần, kể cả các note trùng thời gian, tránh thứ tự không ổn định khi tải trang.

**11. Khi Room xóa mềm một note, có phải gọi `pagingItems.refresh()` thủ công không?**  
Thường không nếu thay đổi đi qua Room và source được invalidated; Pager sẽ tạo generation mới. Refresh là action riêng khi UX cần.

**12. Khi nào dùng `pagingItems.retry()`?**  
Khi load hiện tại gặp lỗi; nó thử lại những load đã lỗi, không phải đồng nghĩa “tải lại từ server” hoặc “làm mới toàn bộ”.

**13. Vì sao cần phân biệt `loadState.refresh` và `loadState.append`?**  
Vì lỗi/tải ban đầu thường cần overlay hoặc empty/error state, còn lỗi/tải thêm nên nằm ở footer và giữ item đã có.

**14. Nếu search chỉ filter `itemSnapshotList.items`, có sai không?**  
Sai nếu cần tìm toàn bộ Room: snapshot chỉ gồm những item đã được tải, có thể bỏ sót các note chưa cuộn tới.

**15. Vì sao query của app nhiều tài khoản phải có `accountId`?**  
Vì hai account có thể cùng noteId, và không có filter có thể khiến UI hiện dữ liệu của người khác.

**16. `RemoteMediator` có trực tiếp trả note cho LazyColumn không?**  
Trong kiến trúc Room + RemoteMediator, mediator tải dữ liệu server **vào Room**, còn PagingSource từ Room vẫn cấp các item cho UI.

**17. `WorkManager` có vai trò gì nếu danh sách đã dùng Paging?**  
Quản lý tác vụ bền vững như upload outbox hoặc kéo delta offline. Paging không tự đồng bộ các thao tác của người dùng lên backend.

**18. Test `asSnapshot` có phải thay toàn bộ UI/integration tests không?**  
Không. Nó kiểm tra nội dung PagingData khi mô phỏng cuộn; vẫn cần test DB invalidation liên tục, UX loading/error và account switch.

**19. Vì sao không tự tái sử dụng một PagingSource cũ trong factory?**  
Vì một source có vòng đời generation và có thể bị invalidated; factory phải có khả năng tạo source mới.

**20. Nếu Room query dùng `LIKE` cho từ khóa “100%”, phải chú ý gì?**  
Escape `%`, `_`, `\` và dùng bind parameter; nếu không, wildcard có thể cho kết quả không đúng ý.

## 19. Tài liệu tham khảo chính thức

- [Android Developers — Paging overview](https://developer.android.com/topic/libraries/architecture/paging/v3-overview): thành phần Paging 3, Pager và kiến trúc.
- [Android Developers — Load and display paged data](https://developer.android.com/topic/libraries/architecture/paging/v3-paged-data): `Pager`, `PagingConfig`, `cachedIn`, `collectAsLazyPagingItems` và LazyColumn.
- [Android Developers — Define a data source](https://developer.android.com/topic/libraries/architecture/paging/v3-paging-source): vai trò `PagingSource`, generation và invalidation.
- [Android Developers — Manage and present loading states](https://developer.android.com/topic/libraries/architecture/paging/load-state): refresh, append, error, retry và trạng thái UI.
- [Android Developers — Paging from network and database](https://developer.android.com/topic/libraries/architecture/paging/v3-network-db): Room là nguồn sự thật và vai trò `RemoteMediator`.
- [Android Developers — Test Paging implementation](https://developer.android.com/topic/libraries/architecture/paging/test): `paging-testing.asSnapshot`, asPagingSourceFactory và kiểm thử tầng data/UI.
- [Android Developers — Room DAO special return types](https://developer.android.com/training/data-storage/room/accessing-data): DAO có thể trả PagingSource; lưu ý tài liệu bản mới có ví dụ cho Room 3 với converter riêng.
- [AndroidX Paging releases](https://developer.android.com/jetpack/androidx/releases/paging): phiên bản Paging 3.5.3 và ghi chú phát hành.
- [AndroidX Room releases](https://developer.android.com/jetpack/androidx/releases/room): phiên bản Room 2.8.5, `room-paging` và mức minSdk.
- [Android Developers — Room database setup](https://developer.android.com/training/data-storage/room): Entity, DAO, Database và schema.
- [Android Developers — Write asynchronous DAO queries](https://developer.android.com/training/data-storage/room/async-queries): `Flow` và các truy vấn bất đồng bộ Room.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): nguồn dữ liệu local, delta sync, queued writes, WorkManager.
- [Android Developers — Room migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions): thay đổi schema an toàn khi cập nhật app.
- [SQLite — Query planner](https://www.sqlite.org/queryplanner.html): index, thứ tự và tối ưu hóa query.
- [SQLite — LIKE operator](https://www.sqlite.org/lang_expr.html#the_like_glob_regexp_match_and_extract_operators): wildcard và ESCAPE trong tìm kiếm literal.

**Điều cần ghi nhớ:** **DAO Room trả `PagingSource<Int, NoteEntity>`; Repository dùng `Pager` để tạo `Flow<PagingData>`; ViewModel chuyển đổi dữ liệu và `cachedIn(viewModelScope)`; Compose dùng `collectAsLazyPagingItems` trong `LazyColumn`.** Để danh sách chính xác, query phải có `WHERE` theo tài khoản, lọc xóa mềm và `ORDER BY` ổn định; UI phải xử lý riêng refresh/append/error/empty. Khi Room thay đổi, Paging tạo generation mới, nhưng **đồng bộ API, WorkManager/outbox và bảo vệ dữ liệu nhiều tài khoản vẫn là trách nhiệm của các tầng khác**, không phải của PagingData.





