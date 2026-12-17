# Chọn RemoteMediator khi danh sách cần nối dữ liệu mạng và cục bộ

Trong ứng dụng Android, một danh sách ghi chú có thể có hàng nghìn mục. Người dùng muốn mở danh sách ngay cả khi **không có mạng**, tiếp tục cuộn khi kết nối trở lại, thấy dữ liệu mới sau khi làm mới và không phải chờ toàn bộ dữ liệu từ máy chủ. Nếu dữ liệu chỉ nằm trong API, một `PagingSource` gọi mạng có thể phân trang hiệu quả nhưng không tự tạo **bản sao bền vững trong Room**. Nếu dữ liệu đã nằm hoàn toàn trong Room, một `PagingSource` từ DAO có thể đủ mà không cần bất kỳ `RemoteMediator` nào.

Bài **“Chọn RemoteMediator khi danh sách cần nối dữ liệu mạng và cục bộ”** thuộc chương **Phân trang dữ liệu** trong lộ trình **ANDROID_APPLICATION_DEVELOPMENT**. Chúng ta xây một màn danh sách ghi chú bằng **Kotlin, Jetpack Compose, ViewModel, Paging 3 và Room**. Máy chủ trả dữ liệu theo **cursor**, còn Room lưu các trang đã tải. `RemoteMediator` nối hai nguồn theo một quy tắc nhất quán: **mạng cấp dữ liệu cho cache; UI phân trang từ cache**.

Ta cũng phân tích **REFRESH / APPEND / PREPEND**, remote keys, cache còn hạn, đổi tài khoản, kiểm thử lỗi mạng, tương tác với **WorkManager** khi có bản nháp và đồng bộ nền, cùng các trường hợp **không nên dùng RemoteMediator**.

> **Nguyên tắc lựa chọn:** Dùng `RemoteMediator` khi **danh sách được phân trang trên mạng**, **cần lưu/đọc từ nguồn cục bộ như Room** và muốn Paging điều phối lúc cần nạp thêm dữ liệu. Nếu danh sách chỉ có nguồn Room, chỉ cần Room `PagingSource`; nếu chỉ có nguồn mạng và không cần cache bền vững, dùng network `PagingSource`. Không thêm mediator chỉ vì dự án đã cài Paging 3.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt trách nhiệm của `PagingSource`, `Pager`, `RemoteMediator`, `PagingData` và Room.
2. Đưa ra quyết định **có hoặc không dùng RemoteMediator** từ yêu cầu sản phẩm.
3. Vẽ đúng luồng **API → RemoteMediator → Room → PagingSource → ViewModel → Compose**.
4. Thiết kế khóa trang từ xa (**remote key**) cho API theo cursor, có phạm vi tài khoản/bộ lọc rõ.
5. Viết `RemoteMediator.load()` cho `REFRESH`, `APPEND` và `PREPEND` theo hợp đồng API.
6. Sử dụng `RoomDatabase.withTransaction` để thay dữ liệu cache và remote key nhất quán.
7. Hiểu `initialize()`, TTL cache và khác biệt giữa `LAUNCH_INITIAL_REFRESH` với `SKIP_INITIAL_REFRESH`.
8. Kết nối `Pager(..., remoteMediator, pagingSourceFactory)` với `ViewModel` và `cachedIn`.
9. Hiển thị danh sách bằng `LazyPagingItems` và xử lý riêng lỗi làm mới, lỗi tải thêm, dữ liệu cũ khi offline.
10. Tránh lỗi xóa bản nháp local, dùng sai key khi đổi account/filter hoặc lặp trang dữ liệu.
11. Kiểm thử mediator bằng fake API, Room in-memory, transaction và các tình huống kết nối bị ngắt.
12. Đặt giới hạn đúng giữa phân trang danh sách và **WorkManager/Room outbox** dành cho việc đồng bộ ghi chú.

## 2. Tình huống: danh sách ghi chú vừa cần online vừa cần offline

Ứng dụng **Notes Offline** có hai tài khoản, **A** và **B**. Trong bài thực hành chính, ta chỉ phân trang danh sách ghi chú của **A**; B được dùng để chứng minh rằng thao tác refresh không được xóa dữ liệu của tài khoản khác.

Máy chủ của A trả ghi chú theo thứ tự ổn định, mới trước cũ:

| Lần gọi | Cursor gửi đi | Danh sách trả về | `nextCursor` |
| --- | --- | --- | --- |
| Trang đầu | `null` | `N01` “Kotlin”, `N02` “Compose” | `c2` |
| Trang sau | `c2` | `N03` “Room” | `null` |

Giả sử Room trước khi đồng bộ còn một danh sách đã cache:

| accountId | noteId | title | Nguồn |
| --- | --- | --- | --- |
| `A` | `N99` | Bản cache cũ của A | Cache từ lần tải trước |
| `B` | `N01` | Ghi chú của B | Cache độc lập |

Yêu cầu:

- Khi mở màn hình và có cache, có thể hiển thị dữ liệu trong Room sớm.
- Khi dữ liệu hết hạn, `RemoteMediator` tải trang đầu và cập nhật cache của A.
- Khi cuộn gần cuối, tải thêm trang `c2` và đưa `N03` vào Room.
- Khi offline, dữ liệu đã cache vẫn có thể được hiển thị; UI báo lỗi tải mới một cách có nghĩa.
- Refresh A **không xóa B:N01**.
- Nếu người dùng chỉnh sửa ghi chú offline, bản nháp và outbox **không bị xóa** khi thay cache danh sách.

**Lưu ý kiến trúc:** Bảng cache trong ví dụ chỉ chứa **bản tóm tắt danh sách do server cung cấp**. Bản nháp đang sửa và mutation chờ đồng bộ phải được lưu ở những bảng/quy trình khác hoặc được merge bằng chính sách rõ ràng. Không sao chép câu `DELETE` trong bài để xóa bảng ghi chú nghiệp vụ đang có thay đổi chưa gửi.

## 3. Ba cách phân trang: không dùng mediator, dùng mediator, hoặc chỉ dữ liệu cục bộ

| Nguồn hiển thị | Giải pháp | Có `RemoteMediator`? | Ví dụ |
| --- | --- | --- | --- |
| Chỉ API, không cần cache Room | `Pager` + network `PagingSource` | **Không** | Danh sách tìm kiếm tạm thời. |
| Chỉ Room, dữ liệu đã được tải/sync bằng cơ chế khác | `Pager` + DAO `PagingSource` | **Không** | Danh sách ghi chú thuần offline. |
| API phân trang + Room là nguồn hiển thị cục bộ | `Pager` + Room `PagingSource` + `RemoteMediator` | **Có** | Feed ghi chú offline-first, tải thêm khi cuộn. |
| Dữ liệu ít và tải một lần là đủ | Repository `Flow<List<T>>` hoặc query thường | Thường **không** | Danh sách 5 tùy chọn cài đặt. |
| Dữ liệu mạng cập nhật theo subscription, không có yêu cầu trang theo cuộn | Sync service/WorkManager + Room | Không nhất thiết | Các trạng thái cần đồng bộ định kỳ. |

### 3.1. `PagingSource` trực tiếp từ mạng

Một `PagingSource` có thể nhận `LoadParams`, gọi `GET /notes?cursor=...` rồi trả `LoadResult.Page`. Cách này hợp lý khi:

- Màn hình chỉ cần dữ liệu mới từ server.
- Không cần cache bền vững trong Room.
- Chấp nhận việc quay lại màn hình hoặc offline không còn trang cũ từ cơ sở dữ liệu.

Nếu sản phẩm cần nội dung đã xem tồn tại sau khi process bị dừng, chỉ giữ `PagingData` bằng `cachedIn` **không thay thế lưu trữ bền vững**.

### 3.2. `PagingSource` trực tiếp từ Room

Một DAO:

```kotlin
@Query(
    "SELECT * FROM feed_notes " +
    "WHERE accountId = :accountId " +
    "ORDER BY serverPosition ASC, noteId ASC"
)
fun pagingSource(
    accountId: String
): PagingSource<Int, FeedNoteEntity>
```

Đủ khi Room **đã là nguồn dữ liệu hoàn chỉnh** hoặc một sync process riêng chịu trách nhiệm tải trước. Không cần mediator nếu mở màn hình không được điều khiển việc lấy các trang xa khi cuộn.

### 3.3. `RemoteMediator` gắn mạng với Room

Mô hình trong bài:

```mermaid
flowchart TD
    UI[Jetpack Compose: LazyColumn] --> VM[ViewModel: Flow PagingData]
    VM --> P[Pager]
    P --> PS[Room PagingSource]
    PS --> DB[(Room: feed_notes)]
    P --> RM[RemoteMediator]
    RM --> API[API phân trang theo cursor]
    API --> RM
    RM --> TX[Room transaction]
    TX --> DB
    TX --> RK[(Room: feed_remote_keys)]
    DB -->|Invalidate PagingSource| PS
    PS --> VM
```

**Điểm mấu chốt:** `RemoteMediator` **không** trả trực tiếp list mới cho Compose. Nó ghi kết quả API vào Room, và **Room PagingSource** sẽ phát dữ liệu đến UI theo cơ chế Paging.

## 4. Điều kiện để chọn RemoteMediator

Trước khi triển khai, trả lời các câu hỏi:

1. **Danh sách có thật sự lớn?** Có cần nạp theo trang để tiết kiệm bộ nhớ/băng thông?
2. **Có API hỗ trợ phân trang đúng nghĩa?** Cursor/page token/offset, điều kiện kết thúc, thứ tự ổn định.
3. **Có cần dùng dữ liệu đã tải khi offline hoặc sau process death?** Nếu có, Room cache là lợi thế.
4. **Room có thể là source of truth cho màn danh sách không?** Compose chỉ đọc Room, không ghép thủ công hai list.
5. **Đã có bộ đồng bộ riêng?** Nếu WorkManager luôn tải đủ mọi dữ liệu cần thiết vào Room, mediator có thể không cần.
6. **Có quy tắc hợp nhất dữ liệu local chưa đồng bộ?** Nếu refresh bằng cách xóa toàn bảng, có nguy cơ mất bản sửa.
7. **Một feed được xác định bởi những tham số nào?** Account, search query, filter, sort, locale, quyền truy cập.
8. **Server xử lý cursor và snapshot ra sao?** Nếu dữ liệu thay đổi giữa các trang, có thể trùng, thiếu hoặc sai thứ tự.

**Một quyết định thực tế:** Với danh sách ghi chú rất lớn, API trả cursor, Room dùng để xem offline và chỉ tải thêm khi người dùng cuộn, `RemoteMediator` là lựa chọn phù hợp. Với danh sách chỉ gồm 10 ghi chú lưu trong Room, nó là lớp phức tạp không cần thiết.

### 4.1. RemoteMediator không tự giải quyết mọi vấn đề offline-first

Mediator không thay thế:

- Đăng nhập và authorization phía server.
- Đồng bộ hai chiều khi người dùng sửa ghi chú.
- Giải quyết conflict/phiên bản.
- Outbox với idempotency key.
- Mã hóa hoặc xóa cache khi đổi tài khoản.
- Cơ chế tìm kiếm nhiều điều kiện mà server không hỗ trợ.

Nó giải quyết một bài toán hẹp: **đưa các trang mạng vào nguồn dữ liệu cục bộ theo yêu cầu Paging**.

## 5. Chuẩn bị dependencies và quy ước API

Trong một dự án Android có Kotlin, Room, Compose và Paging 3, cần các phần tương ứng:

| Phụ thuộc | Mục đích |
| --- | --- |
| `androidx.paging:paging-runtime` | `Pager`, `RemoteMediator`, `PagingData`, load states. |
| `androidx.paging:paging-compose` | `collectAsLazyPagingItems`, hiển thị trong Compose. |
| `androidx.room:room-runtime` | Room database, DAO, Entity. |
| `androidx.room:room-paging` | Room `PagingSource` integration. |
| Room compiler qua KSP | Sinh code DAO/Room theo version. |
| `androidx.room:room-ktx` nếu bản Room yêu cầu | `withTransaction`, coroutine extensions theo version. |
| Retrofit + converter JSON phù hợp | Gọi API và giải mã DTO. |
| `lifecycle-viewmodel-ktx` | `viewModelScope`. |

Một ví dụ Gradle Kotlin DSL có version catalog:

```kotlin
dependencies {
    implementation(libs.androidx.paging.runtime)
    implementation(libs.androidx.paging.compose)

    implementation(libs.androidx.room.runtime)
    implementation(libs.androidx.room.paging)
    implementation(libs.androidx.room.ktx)
    ksp(libs.androidx.room.compiler)

    implementation(libs.retrofit)
    implementation(libs.retrofit.kotlinx.serialization.converter)
    implementation(libs.androidx.lifecycle.viewmodel.ktx)
}
```

Các alias `libs.*` là **ví dụ**, cần được định nghĩa trong version catalog của dự án và sử dụng bản Paging/Room/Retrofit/Kotlin tương thích. Một số version Room tổ chức API KTX khác nhau; không sao chép dependency trùng hoặc version xung đột.

Trong mã sau, ta dùng API `RemoteMediator` kiểu Paging 3; tùy phiên bản, annotation `@OptIn(ExperimentalPagingApi::class)` có thể được yêu cầu.

## 6. Hợp đồng API: cursor có nghĩa gì?

Giả sử server trả DTO:

```kotlin
import kotlinx.serialization.Serializable
import retrofit2.http.GET
import retrofit2.http.Path
import retrofit2.http.Query

@Serializable
data class NoteSummaryDto(
    val id: String,
    val title: String,
    val preview: String,
    val updatedAtMillis: Long
)

@Serializable
data class NotesPageDto(
    val items: List<NoteSummaryDto>,
    val nextCursor: String?
)

interface NotesApi {
    @GET("accounts/{accountId}/notes")
    suspend fun loadNotes(
        @Path("accountId") accountId: String,
        @Query("cursor") cursor: String?,
        @Query("limit") limit: Int
    ): NotesPageDto
}
```

Giả định backend định nghĩa:

- `cursor = null`: lấy trang đầu theo thứ tự mới trước cũ.
- `nextCursor != null`: còn trang tiếp theo; đưa cursor này vào lần gọi `APPEND`.
- `nextCursor = null`: hết dữ liệu cho chiều tải cũ hơn.
- Thứ tự có tiêu chí ổn định, ví dụ `updatedAtMillis DESC, id DESC`, hoặc cursor gắn với một snapshot server.
- Server kiểm tra **account authorization**. Client không thể đọc dữ liệu của account B chỉ bằng cách tự điền `accountId = B`.
- `limit` được backend giới hạn; cần xử lý khi server trả ít item hơn limit mà vẫn còn cursor.

**Quan trọng:** API cursor **không phải** chỉ số trang của Room. Nó là opaque token của server; không tự tách hoặc tăng chữ số trong cursor `c2`. Client chỉ lưu, gửi lại đúng giá trị và tuân hợp đồng kết thúc.

### 6.1. Tại sao chọn cursor thay vì offset?

Với feed đang liên tục thêm ghi chú mới, offset như `?offset=20` có thể bỏ sót hoặc lặp mục khi dữ liệu phía trước thay đổi. Cursor dựa trên khóa sắp xếp ổn định hoặc snapshot thường giảm rủi ro này, **nhưng không tự đảm bảo tuyệt đối** nếu server không thiết kế đúng ngữ nghĩa. Client vẫn cần khóa duy nhất, test thay đổi giữa trang và chiến lược refresh.

### 6.2. Với nhiều bộ lọc, một cursor chung là sai

Nếu server có hai danh sách:

```text
A / notes?status=ALL
A / notes?status=PINNED
```

thì cursor của `ALL` không được dùng để tiếp tục `PINNED`. Remote key phải scoped theo **feed identity** gồm account và những tham số ảnh hưởng đến tập kết quả/thứ tự. Để bài học tập trung, **mã triển khai chính chỉ có một feed “tất cả ghi chú” cho từng account**; phần 16 sẽ mở rộng cho nhiều bộ lọc.

## 7. Room: bảng cache danh sách và bảng remote keys

Vì ví dụ chỉ cần **bản tóm tắt feed phía server**, đặt riêng bảng `feed_notes`. Bản nháp chỉnh sửa và outbox không nằm trong bảng này.

### 7.1. Entity của từng item trong feed

```kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "feed_notes",
    primaryKeys = ["accountId", "noteId"],
    indices = [
        Index(value = ["accountId", "serverPosition"])
    ]
)
data class FeedNoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val preview: String,
    val updatedAtMillis: Long,
    val serverPosition: Int
)
```

Ý nghĩa:

- `accountId + noteId` tránh ghi chú `N01` của A ghi đè `N01` của B.
- `serverPosition` là vị trí trong **bản cache của feed**, theo thứ tự server trả về trong lần refresh đang sử dụng.
- Index `(accountId, serverPosition)` hỗ trợ truy vấn theo account và thứ tự.
- Đây là dữ liệu mirror, không phải nơi giữ bản sửa quan trọng chưa đồng bộ.

Trong hệ thống nhiều feed cho cùng một note, không dùng một `serverPosition` duy nhất ở bảng ghi chú chung: một ghi chú có thể có vị trí khác nhau trong feed `ALL` và `PINNED`. Khi đó nên có bảng membership/feed-position riêng.

### 7.2. Entity lưu trạng thái phân trang

```kotlin
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "feed_remote_keys")
data class FeedRemoteKeyEntity(
    @PrimaryKey val accountId: String,
    val nextCursor: String?,
    val nextPosition: Int,
    val lastRefreshMillis: Long,
    val reachedEnd: Boolean
)
```

| Field | Mục đích |
| --- | --- |
| `accountId` | Xác định feed account của bài này. |
| `nextCursor` | Token server cho `APPEND` kế tiếp. |
| `nextPosition` | Vị trí cục bộ sẽ gán cho item tiếp theo. |
| `lastRefreshMillis` | Thời điểm hoàn thành **REFRESH** gần nhất, dùng với TTL. |
| `reachedEnd` | Đã hết trang phía server theo cursor hiện tại. |

**Cần phân biệt:** Thời điểm `lastRefreshMillis` **không nên được cập nhật mỗi lần APPEND**, vì như vậy một người cuộn lâu có thể làm cache trông “mới” dù trang đầu đã cũ. `APPEND` có thể đổi cursor/position nhưng phải giữ timestamp của lần refresh gần nhất.

### 7.3. Cache rỗng vẫn cần remote key

Nếu server trả **không có ghi chú** với `nextCursor = null`, mediator vẫn nên ghi remote key, ví dụ:

```text
accountId = A
nextCursor = null
nextPosition = 0
reachedEnd = true
lastRefreshMillis = thời điểm refresh
```

Nếu chỉ nhìn `count(notes) == 0` rồi quyết định cache chưa từng tải, mỗi lần tạo Pager có thể tải lại trang đầu dù server vừa xác nhận feed thật sự rỗng. Remote key giúp phân biệt **chưa nạp** và **đã nạp nhưng rỗng**.

## 8. Room DAO: PagingSource phải lọc đúng account

### 8.1. DAO cho bảng feed

```kotlin
import androidx.paging.PagingSource
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert

@Dao
interface FeedNoteDao {

    @Query(
        "SELECT * FROM feed_notes " +
        "WHERE accountId = :accountId " +
        "ORDER BY serverPosition ASC, noteId ASC"
    )
    fun pagingSource(
        accountId: String
    ): PagingSource<Int, FeedNoteEntity>

    @Upsert
    suspend fun upsertAll(
        notes: List<FeedNoteEntity>
    )

    @Query(
        "DELETE FROM feed_notes " +
        "WHERE accountId = :accountId"
    )
    suspend fun clearAccount(
        accountId: String
    ): Int

    @Query(
        "SELECT COUNT(*) FROM feed_notes " +
        "WHERE accountId = :accountId"
    )
    suspend fun countByAccount(
        accountId: String
    ): Int
}
```

Không viết `SELECT * FROM feed_notes ORDER BY ...` nếu màn đang thuộc account A. Nếu DAO không giới hạn account, UI có thể trộn ghi chú của hai tài khoản khi người dùng đăng nhập luân phiên.

### 8.2. DAO cho remote key

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert

@Dao
interface FeedRemoteKeyDao {

    @Query(
        "SELECT * FROM feed_remote_keys " +
        "WHERE accountId = :accountId LIMIT 1"
    )
    suspend fun get(
        accountId: String
    ): FeedRemoteKeyEntity?

    @Upsert
    suspend fun upsert(
        key: FeedRemoteKeyEntity
    )

    @Query(
        "DELETE FROM feed_remote_keys " +
        "WHERE accountId = :accountId"
    )
    suspend fun clearAccount(
        accountId: String
    ): Int
}
```

Remote key được lưu cùng database để khi process bị dừng rồi mở lại, client vẫn biết cursor **của feed đã cache**. Không chỉ giữ cursor trong một biến `nextPage` của ViewModel.

### 8.3. Database

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        FeedNoteEntity::class,
        FeedRemoteKeyEntity::class
    ],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun feedNoteDao(): FeedNoteDao
    abstract fun remoteKeyDao(): FeedRemoteKeyDao
}
```

`version = 1` chỉ dành cho ví dụ tạo database mới. Với ứng dụng đã có dữ liệu, nâng schema bằng migration và test theo các version đã phát hành; **không** dùng destructive migration trên dữ liệu người dùng quan trọng để cho bài demo chạy nhanh.

## 9. RemoteMediator: ai làm gì trong một lần load?

`RemoteMediator` nhận `LoadType` từ Paging, gọi API đúng trang rồi cập nhật Room. Nó trả:

- `MediatorResult.Success(endOfPaginationReached = ...)` khi lượt tải đã được xử lý.
- `MediatorResult.Error(error)` khi không tải/ghi được, để Paging thể hiện load state và có cơ chế thử lại.

### 9.1. REFRESH

`LoadType.REFRESH` nghĩa bắt đầu/tải lại dữ liệu phía server theo quy tắc feed:

1. Gửi request trang đầu: `cursor = null`.
2. Chờ response thành công **trước khi xóa cache**.
3. Trong một transaction, xóa **cache mirror thuộc đúng account**, thay items trang đầu và remote key.
4. Trả end flag dựa trên `nextCursor == null`.

**Không xóa cache trước khi API trả thành công.** Nếu request refresh lỗi vì offline, danh sách đã cache nên vẫn còn.

### 9.2. APPEND

`LoadType.APPEND` là cần thêm những mục **sau** phần đã tải:

1. Lấy `nextCursor` của feed account từ remote key.
2. Nếu cursor đã null và feed đã kết thúc, trả `Success(true)`.
3. Gửi API với cursor đã lưu.
4. Upsert item mới và lưu cursor/position mới cùng transaction.
5. Trả end flag khi server cho `nextCursor == null`.

### 9.3. PREPEND

Trong hợp đồng ví dụ, trang đầu luôn là mục mới nhất và API **chỉ hỗ trợ tải cũ hơn**, nên `PREPEND` không có trang từ xa:

```kotlin
LoadType.PREPEND ->
    return MediatorResult.Success(
        endOfPaginationReached = true
    )
```

Điều này là một **quyết định theo API**, không phải công thức cho tất cả feed. Nếu ứng dụng chat hỗ trợ tải tin nhắn mới hơn về phía đầu, server có thể cần `previousCursor` và mediator phải xử lý PREPEND thật sự.

## 10. Mã triển khai RemoteMediator hoàn chỉnh theo cursor

Ví dụ sau giả định:

- Mỗi `NotesRemoteMediator` gắn **một accountId hợp lệ** và một feed `ALL`.
- Server trả thứ tự ổn định trong các trang của một lần làm mới.
- Có nhiều nhất một luồng điều phối append chủ động cho feed đó, tránh hai Pager khác nhau cùng ghi đè một remote key.
- `feed_notes` là **mirror cache**, không chứa bản nháp chưa đồng bộ.
- Clock có thể được thay bằng fake clock trong test.

```kotlin
import androidx.paging.ExperimentalPagingApi
import androidx.paging.LoadType
import androidx.paging.PagingState
import androidx.paging.RemoteMediator
import androidx.room.withTransaction
import java.io.IOException
import retrofit2.HttpException

private const val CACHE_TTL_MILLIS = 15 * 60 * 1_000L

@OptIn(ExperimentalPagingApi::class)
class NotesRemoteMediator(
    private val accountId: String,
    private val database: NotesDatabase,
    private val api: NotesApi,
    private val clockMillis: () -> Long =
        { System.currentTimeMillis() }
) : RemoteMediator<Int, FeedNoteEntity>() {

    init {
        require(accountId.isNotBlank())
    }

    override suspend fun initialize(): InitializeAction {
        val saved = database.remoteKeyDao().get(accountId)
            ?: return InitializeAction.LAUNCH_INITIAL_REFRESH

        val age = clockMillis() - saved.lastRefreshMillis

        return if (
            age < 0L ||
            age >= CACHE_TTL_MILLIS
        ) {
            InitializeAction.LAUNCH_INITIAL_REFRESH
        } else {
            InitializeAction.SKIP_INITIAL_REFRESH
        }
    }

    override suspend fun load(
        loadType: LoadType,
        state: PagingState<Int, FeedNoteEntity>
    ): MediatorResult {

        val cursor: String? = when (loadType) {
            LoadType.REFRESH -> null

            LoadType.PREPEND ->
                return MediatorResult.Success(
                    endOfPaginationReached = true
                )

            LoadType.APPEND -> {
                val saved =
                    database.remoteKeyDao().get(accountId)

                if (saved == null) {
                    // Không biết cursor vì trạng thái cache/key
                    // không nhất quán. Yêu cầu xử lý/refresh,
                    // không kết luận đã thật sự hết dữ liệu.
                    return MediatorResult.Error(
                        IllegalStateException(
                            "Thiếu remote key cho feed"
                        )
                    )
                }

                if (
                    saved.reachedEnd ||
                    saved.nextCursor == null
                ) {
                    return MediatorResult.Success(
                        endOfPaginationReached = true
                    )
                }

                saved.nextCursor
            }
        }

        return try {
            val desiredPageSize = when (loadType) {
                LoadType.REFRESH ->
                    state.config.initialLoadSize

                LoadType.APPEND ->
                    state.config.pageSize

                LoadType.PREPEND -> error(
                    "PREPEND đã được xử lý ở trên"
                )
            }

            // Backend ví dụ cho phép tối đa 50 item/call.
            val pageSize = desiredPageSize.coerceIn(1, 50)

            // API luôn được gọi trước transaction xóa cache.
            val response = api.loadNotes(
                accountId = accountId,
                cursor = cursor,
                limit = pageSize
            )

            // Bảo vệ vòng lặp cursor do API trả dữ liệu sai.
            if (
                response.nextCursor != null &&
                (
                    response.nextCursor.isBlank() ||
                    response.nextCursor == cursor
                )
            ) {
                return MediatorResult.Error(
                    IllegalStateException(
                        "Cursor không tiến được sang trang mới"
                    )
                )
            }

            val now = clockMillis()

            database.withTransaction {
                val previous =
                    database.remoteKeyDao().get(accountId)

                val startPosition =
                    if (loadType == LoadType.REFRESH) {
                        0
                    } else {
                        previous?.nextPosition
                            ?: error("Không có vị trí append")
                    }

                if (loadType == LoadType.REFRESH) {
                    database.feedNoteDao()
                        .clearAccount(accountId)

                    database.remoteKeyDao()
                        .clearAccount(accountId)
                }

                val rows = response.items.mapIndexed {
                        index, item ->
                    FeedNoteEntity(
                        accountId = accountId,
                        noteId = item.id,
                        title = item.title,
                        preview = item.preview,
                        updatedAtMillis =
                            item.updatedAtMillis,
                        serverPosition =
                            startPosition + index
                    )
                }

                database.feedNoteDao()
                    .upsertAll(rows)

                val isEnd = response.nextCursor == null

                database.remoteKeyDao().upsert(
                    FeedRemoteKeyEntity(
                        accountId = accountId,
                        nextCursor = response.nextCursor,
                        nextPosition =
                            startPosition + rows.size,
                        lastRefreshMillis =
                            if (loadType == LoadType.REFRESH) {
                                now
                            } else {
                                previous?.lastRefreshMillis
                                    ?: now
                            },
                        reachedEnd = isEnd
                    )
                )
            }

            MediatorResult.Success(
                endOfPaginationReached =
                    response.nextCursor == null
            )
        } catch (error: IOException) {
            MediatorResult.Error(error)
        } catch (error: HttpException) {
            MediatorResult.Error(error)
        }
    }
}
```

### 10.1. Tại sao có cả `initialize()` và `load()`?

`initialize()` quyết định **có nên tự chạy initial remote refresh khi Pager được tạo không**, dựa trên cache đã có và TTL. `load()` thực sự xử lý một lần nạp theo `LoadType`.

Không gọi `initialize()` như cơ chế duy nhất để “kiểm tra Internet”. Nó đọc **metadata cache** trong Room; kết nối mạng có thể vẫn lỗi khi `load()` bắt đầu.

### 10.2. Tại sao lấy `previous` trong transaction?

`nextPosition` và `lastRefreshMillis` phải được ghi nhất quán với batch item đang insert. Đọc key trong cùng transaction giúp bảo vệ trạng thái lưu trong database khỏi việc cập nhật một nửa.

**Giới hạn ví dụ:** Nếu nhiều `Pager` khác nhau cùng quản lý một feed trong hai scope và cùng gọi `APPEND`, request đã được gửi từ cùng cursor trước khi transaction bắt đầu. Sản phẩm cần tránh tạo nhiều mediator độc lập cho cùng feed hoặc thêm đồng bộ/kiểm soát phiên bản key phù hợp. Transaction **không** tự làm một request HTTP phát đi trước transaction trở thành tuần tự theo toàn hệ thống.

### 10.3. Vì sao không catch mọi Exception rồi retry?

Đoạn code chỉ chuyển `IOException` và `HttpException` thành `MediatorResult.Error`; lỗi invariant như cursor tiến không được đã được xử lý riêng. Lỗi lập trình/constraint ngoài dự kiến không nên bị biến âm thầm thành “mất mạng”. Không nuốt `CancellationException`: cancellation của coroutine phải đi theo cơ chế hủy của Paging.

Với ứng dụng thật, `401`/`403`/`409`/`429` cần được phân loại theo nghiệp vụ. `MediatorResult.Error(HttpException)` là điểm khởi đầu để UI/repository quyết định đăng nhập, giải quyết lỗi, hoặc lên lịch thử lại — không có nghĩa nên tự `retry()` vô hạn.

## 11. Từng bước dữ liệu chạy qua RemoteMediator

Với dữ kiện chương 2, giả sử metadata cache A đã cũ nên `initialize()` yêu cầu refresh.

### 11.1. Bước 1: REFRESH trả trang đầu

```text
Request:
GET /accounts/A/notes?limit=...     (cursor null)

Response:
items      = [N01 "Kotlin", N02 "Compose"]
nextCursor = "c2"
```

Trong một Room transaction:

1. Xóa `feed_notes` thuộc account A.
2. Xóa remote key của account A.
3. Upsert A:N01 với `serverPosition = 0`.
4. Upsert A:N02 với `serverPosition = 1`.
5. Ghi key A: `nextCursor = c2`, `nextPosition = 2`, `reachedEnd = false`.
6. Giữ nguyên B:N01.

**Sau REFRESH:**

| accountId | noteId | serverPosition |
| --- | --- | ---: |
| A | N01 | 0 |
| A | N02 | 1 |
| B | N01 | Vị trí riêng của feed B |

**A:N99** (cache cũ của A) không còn trong bảng **feed mirror** sau refresh thành công; nếu nó là một bản nháp local chưa đồng bộ thì **không được lưu trong bảng bị xóa** theo chính sách này.

### 11.2. Bước 2: APPEND theo cursor c2

```text
Request:
GET /accounts/A/notes?cursor=c2

Response:
items      = [N03 "Room"]
nextCursor = null
```

Trong transaction:

- Không xóa A:N01, A:N02.
- Upsert A:N03 với `serverPosition = 2`.
- Ghi key A: `nextCursor = null`, `nextPosition = 3`, `reachedEnd = true`.
- Giữ `lastRefreshMillis` của lần REFRESH, không coi APPEND là refresh mới.

`APPEND` trả `Success(endOfPaginationReached = true)` vì phía server đã hết trang.

### 11.3. Bước 3: APPEND sau khi đã hết

Một lần `APPEND` kế tiếp thấy key A `reachedEnd = true` hoặc `nextCursor = null` nên trả `Success(true)` **mà không gửi thêm HTTP request**.

### 11.4. Bước 4: PREPEND

Với feed chỉ hỗ trợ nạp cũ hơn ở cuối, `PREPEND` luôn trả `Success(true)`. Nếu muốn có ghi chú mới hơn, người dùng kích hoạt `REFRESH`; dữ liệu mới sẽ được nạp ở đầu qua snapshot mới.

## 12. Transaction là ranh giới đúng của cache và remote key

Một phản ví dụ:

```kotlin
// SAI: có thể xóa cache rồi mới phát hiện
// API không trả response vì offline.
database.feedNoteDao().clearAccount(accountId)
val page = api.loadNotes(accountId, null, 20)
database.feedNoteDao().upsertAll(...)
```

Khi API lỗi, cache đã bị xóa. Hoặc app bị dừng sau insert nhưng trước khi lưu cursor, Paging có thể tải lại sai trang.

**Quy trình đúng:**

```mermaid
flowchart LR
    A[RemoteMediator REFRESH] --> B[HTTP request]
    B --> C{Thành công?}
    C -- Không --> D[Giữ nguyên cache và key; báo Error]
    C -- Có --> E[Room withTransaction]
    E --> F[Xóa mirror của đúng account]
    F --> G[Upsert items + remote key]
    G --> H[Commit]
    H --> I[Room invalidates PagingSource]
    I --> J[Compose nhận PagingData mới]
```

### 12.1. Transaction Room không bao trùm network

`withTransaction` chỉ bảo đảm **các thao tác trên cùng database Room** theo ranh giới transaction. Nó không thể rollback một request HTTP đã chạy trên server.

Tránh gọi API **bên trong** transaction; việc chờ network giữ lock lâu, làm chậm truy vấn/ghi khác. Thứ tự trong bài: **API trước, transaction ngắn sau**.

### 12.2. REFRESH không được xóa outbox

Nếu người dùng sửa ghi chú N01 offline và mutation đang chờ gửi:

```text
user_notes:
(A, N01, nội dung chỉnh sửa mới, dirty=true)

note_outbox:
(A, mut-7, N01, pending)

feed_notes:
(A, N01, tiêu đề/preview từ server)
```

Một refresh chỉ có quyền thay **feed_notes** và **feed_remote_keys** của A. Nó không được `DELETE FROM user_notes` hoặc `DELETE FROM note_outbox`. Nếu UI cần kết hợp nội dung local dirty với feed remote, Repository phải có quy tắc overlay/merge rõ ràng, không nhầm `serverPosition` với nội dung bản nháp đang được chỉnh.

**Quy tắc vận hành:** Thao tác “refresh danh sách” không phải “xóa mọi dữ liệu cục bộ rồi tải lại từ mạng”.

## 13. initialize(): khi nào dùng cache, khi nào tải lại?

`RemoteMediator.initialize()` được gọi khi khởi tạo mediator trong vòng đời của Pager, cho phép chọn:

- `LAUNCH_INITIAL_REFRESH`: yêu cầu refresh từ xa khi khởi tạo.
- `SKIP_INITIAL_REFRESH`: dùng cache hiện có, không buộc tải từ xa ngay.

Mã ví dụ dùng **TTL 15 phút**, một tham số để học, **không phải tiêu chuẩn bắt buộc**:

```kotlin
val saved = database.remoteKeyDao().get(accountId)
    ?: return InitializeAction.LAUNCH_INITIAL_REFRESH

val age = clockMillis() - saved.lastRefreshMillis

return if (age < 0 || age >= 15 * 60 * 1_000) {
    InitializeAction.LAUNCH_INITIAL_REFRESH
} else {
    InitializeAction.SKIP_INITIAL_REFRESH
}
```

### 13.1. Quyết định TTL có nghĩa gì?

| Trạng thái | Quyết định khuyến nghị trong ví dụ |
| --- | --- |
| Chưa có key vì chưa từng refresh | `LAUNCH_INITIAL_REFRESH`. |
| Key được refresh 2 phút trước, TTL 15 phút | `SKIP_INITIAL_REFRESH`. |
| Key được refresh 20 phút trước | `LAUNCH_INITIAL_REFRESH`. |
| Key mới, danh sách trống vì server xác nhận không có ghi chú | `SKIP_INITIAL_REFRESH`, không tải lại chỉ vì count=0. |
| Clock thiết bị nhảy lùi khiến tuổi cache âm | Làm mới để tránh coi metadata lạ là luôn mới. |
| Người dùng kéo để làm mới | Kích hoạt refresh rõ ràng, không chỉ dựa vào TTL khởi tạo. |

### 13.2. SKIP_INITIAL_REFRESH không có nghĩa “không bao giờ gọi mạng”

Khi người dùng cuộn đến cuối các trang **đã có trong Room**, Paging có thể yêu cầu `APPEND` nếu remote key còn cursor và trạng thái load cho phép. Người dùng cũng có thể chủ động `refresh()`.

Không dùng TTL như một cam kết dữ liệu tuyệt đối mới nhất. Một số loại feed (tin nhắn, giao dịch) cần chính sách khác về độ mới và thông báo cập nhật.

### 13.3. Lỗi refresh không nên làm biến mất dữ liệu cache

Trong ví dụ, HTTP request được thực hiện **trước** Room transaction. Nếu nó ném `IOException`:

- `RemoteMediator` trả `Error`.
- Bảng cache cũ còn nguyên.
- Source Paging vẫn có thể hiển thị item đã lưu.
- UI nên có biểu ngữ “Đang hiển thị dữ liệu đã lưu; chưa tải được bản mới” thay vì xóa cả danh sách.

Đó là khác biệt quan trọng giữa **cache-first UI** và màn hình network-only.

## 14. Nối DAO + RemoteMediator thành Pager

Một repository tạo `Pager`:

```kotlin
import androidx.paging.ExperimentalPagingApi
import androidx.paging.Pager
import androidx.paging.PagingConfig
import androidx.paging.PagingData
import kotlinx.coroutines.flow.Flow

class NotesFeedRepository(
    private val database: NotesDatabase,
    private val api: NotesApi
) {
    @OptIn(ExperimentalPagingApi::class)
    fun streamFeed(
        accountId: String
    ): Flow<PagingData<FeedNoteEntity>> {
        require(accountId.isNotBlank())

        return Pager(
            config = PagingConfig(
                pageSize = 20,
                initialLoadSize = 40,
                prefetchDistance = 5,
                enablePlaceholders = false
            ),
            remoteMediator = NotesRemoteMediator(
                accountId = accountId,
                database = database,
                api = api
            ),
            pagingSourceFactory = {
                database.feedNoteDao()
                    .pagingSource(accountId)
            }
        ).flow
    }
}
```

### 14.1. Ý nghĩa tham số cấu hình

| Tham số | Giá trị ví dụ | Ý nghĩa |
| --- | ---: | --- |
| `pageSize` | 20 | Số phần tử mục tiêu một lần tải trang thông thường. |
| `initialLoadSize` | 40 | Kích thước mục tiêu cho tải ban đầu; API có thể giới hạn tối đa. |
| `prefetchDistance` | 5 | Khi scroll tới gần cuối/đầu các item đã tải, Paging có thể nạp tiếp. |
| `enablePlaceholders` | false | Không hiển thị placeholder cho item chưa tải khi không có tổng count đáng tin. |

**Không giả định** `pageSize = 20` nghĩa client chỉ tải đúng 20 item trong mọi request. `initialLoadSize` có thể lớn hơn và server có thể trả số mục không bằng limit. Trong `RemoteMediator` trên, ta gửi `initialLoadSize` cho `REFRESH` và `pageSize` cho `APPEND`, kẹp bởi giới hạn API 50.

### 14.2. Vì sao pagingSourceFactory phải tạo source mới?

Room `PagingSource` có thể bị **invalidate** khi dữ liệu thay đổi. `Pager` cần tạo một source mới để phản ánh snapshot mới; không lưu một `PagingSource` instance vĩnh viễn rồi trả lại trong mọi lần gọi factory.

**Mẫu đúng:**

```kotlin
pagingSourceFactory = {
    database.feedNoteDao().pagingSource(accountId)
}
```

**Mẫu sai:**

```kotlin
val oneSource = database.feedNoteDao()
    .pagingSource(accountId)

// Không tái sử dụng instance source đã invalidated.
pagingSourceFactory = { oneSource }
```

### 14.3. Vì sao cache ở ViewModel bằng cachedIn?

`Pager.flow` phát `PagingData` theo các thế hệ. Dùng `cachedIn(viewModelScope)` để các collector/UI recreation trong cùng ViewModel scope không phải khởi tạo lại toàn bộ đường phân trang không cần thiết.

Nhưng `cachedIn` **không làm dữ liệu nằm trên đĩa**. Chính **Room** mới là cache bền vững sau process death.

## 15. ViewModel và chuyển tài khoản

Tạo `PagingData` từ feed của account đang đăng nhập:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import androidx.paging.PagingData
import androidx.paging.cachedIn
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf

interface AccountSessionSource {
    val activeAccountId: StateFlow<String?>
}

class NotesFeedViewModel(
    repository: NotesFeedRepository,
    session: AccountSessionSource
) : ViewModel() {

    @OptIn(ExperimentalCoroutinesApi::class)
    val notes: Flow<PagingData<FeedNoteEntity>> =
        session.activeAccountId
            .flatMapLatest { accountId ->
                if (accountId == null) {
                    flowOf(PagingData.empty())
                } else {
                    repository.streamFeed(accountId)
                }
            }
            .cachedIn(viewModelScope)
}
```

Ở đây:

- `flatMapLatest` chuyển từ Pager của A sang Pager của B khi session đổi, ngừng collect đường cũ.
- `PagingData.empty()` là dữ liệu trống cho trạng thái đã đăng xuất.
- `cachedIn` hỗ trợ tái sử dụng PagingData trong phạm vi ViewModel.
- Repository vẫn phải ràng buộc accountId với **session được xác thực**, không lấy tùy ý từ tham số URL.

### 15.1. Một bảo vệ UI cần thiết khi đổi session

Khi tài khoản đổi rất nhanh, một collector/UI state cũ có thể còn snapshot A trong lúc B đang đăng nhập. Với dữ liệu nhạy cảm, chỉ render item nếu chúng thuộc **accountId đang được phép hiển thị**, và hiển thị trạng thái chuyển tài khoản cho tới khi PagingData tương ứng sẵn sàng. Có thể gắn `accountId` vào UI state của màn và tái tạo composition list theo account.

Không dựa duy nhất vào tên hiển thị “Đang dùng tài khoản B” phía trên để kết luận mọi item dưới danh sách đã là của B. Kiểm tra bằng ID account thật và test trường hợp A và B cùng có `N01`.

### 15.2. Không tạo nhiều Pager độc lập cho cùng feed

Nếu mỗi Composable item hoặc mỗi lần recomposition đều tạo một `Pager`/`NotesRemoteMediator` mới cùng trỏ đến account A, có thể phát ra nhiều request `APPEND` trùng cursor. Tạo Pager trong Repository theo scope rõ, sử dụng `cachedIn` và tránh nhiều chủ sở hữu ghi cùng remote key khi không cần.

## 16. Tìm kiếm, bộ lọc và nhiều feed

Mã phần 7–15 cố ý giả định **mỗi account có một feed duy nhất: tất cả ghi chú mới trước cũ**. Khi thêm search hoặc filter, thiết kế phải đổi.

Ví dụ:

```text
account=A; filter=ALL;    sort=UPDATED_DESC
account=A; filter=PINNED; sort=UPDATED_DESC
account=A; query=room;    sort=RELEVANCE
```

Mỗi feed trên có thể có cursor, kết quả và thứ tự **khác nhau**.

### 16.1. Feed identity nên gồm gì?

Một khóa logic có thể là:

```kotlin
data class FeedIdentity(
    val accountId: String,
    val filter: String,
    val sort: String,
    val normalizedQuery: String
)
```

Nên chuẩn hóa các thành phần theo hợp đồng: search text trimming/case folding nếu sản phẩm quy định, version API, quyền truy cập, locale nếu ảnh hưởng kết quả. Không dùng một `"global_next_cursor"` chung cho mọi truy vấn.

### 16.2. Vì sao một bảng FeedNoteEntity có thể chưa đủ?

Một ghi chú N01 vừa thuộc feed ALL vừa thuộc PINNED, nhưng **vị trí** trong hai feed có thể khác. Nếu `serverPosition` nằm trực tiếp trên một hàng note, refresh PINNED có thể phá vị trí ALL.

Một thiết kế mở rộng:

```text
notes:
  (accountId, noteId) -> nội dung/tóm tắt

feed_membership:
  (feedKey, noteId) -> serverPosition

feed_remote_keys:
  feedKey -> nextCursor, lastRefreshMillis, reachedEnd
```

Với thiết kế này, DAO PagingSource dùng JOIN từ membership đến note, lọc `feedKey`. REFRESH của một feed chỉ xóa **membership và key của feed đó**, không xóa nội dung note đang được dùng ở feed khác hoặc dữ liệu local dirty.

**Đừng đem nguyên câu `clearAccount()` của mẫu một-feed sang nhiều-feed** mà không đổi mô hình. Đây là thay đổi schema và quy tắc transaction thật sự.

## 17. Jetpack Compose: LazyPagingItems và LoadState

Trong màn Compose:

```kotlin
import androidx.compose.runtime.Composable
import androidx.paging.compose.collectAsLazyPagingItems

@Composable
fun NotesFeedRoute(
    viewModel: NotesFeedViewModel,
    onOpenNote: (String) -> Unit
) {
    val notes = viewModel.notes.collectAsLazyPagingItems()

    NotesFeedContent(
        notes = notes,
        onOpenNote = onOpenNote
    )
}
```

Lưu ý `onOpenNote` chỉ chuyển ID được chọn lên tầng điều hướng; khi có nhiều account, route hoặc repository cần gắn account từ session đáng tin trước khi đọc note.

### 17.1. Hiển thị danh sách theo itemCount

```kotlin
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ListItem
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.paging.LoadState
import androidx.paging.compose.LazyPagingItems
import androidx.paging.compose.itemKey

@Composable
fun NotesFeedContent(
    notes: LazyPagingItems<FeedNoteEntity>,
    onOpenNote: (String) -> Unit
) {
    val combinedRefresh = notes.loadState.refresh
    val combinedAppend = notes.loadState.append
    val remoteRefresh = notes.loadState.mediator?.refresh

    Column(modifier = Modifier.fillMaxSize()) {
        if (
            remoteRefresh is LoadState.Error &&
            notes.itemCount > 0
        ) {
            Text(
                "Chưa tải được bản mới. " +
                    "Đang hiển thị dữ liệu đã lưu."
            )
            Button(onClick = { notes.retry() }) {
                Text("Thử tải lại")
            }
        }

        when {
            notes.itemCount == 0 &&
                combinedRefresh is LoadState.Loading -> {
                CircularProgressIndicator()
            }

            notes.itemCount == 0 &&
                combinedRefresh is LoadState.Error -> {
                Text("Không tải được danh sách ghi chú")
                Button(onClick = { notes.retry() }) {
                    Text("Thử lại")
                }
            }

            notes.itemCount == 0 -> {
                Text("Chưa có ghi chú")
            }

            else -> {
                LazyColumn(
                    modifier = Modifier.weight(1f)
                ) {
                    items(
                        count = notes.itemCount,
                        key = notes.itemKey { note ->
                            note.accountId + ":" + note.noteId
                        }
                    ) { index ->
                        val note = notes[index]

                        if (note != null) {
                            ListItem(
                                headlineContent = {
                                    Text(note.title)
                                },
                                supportingContent = {
                                    Text(note.preview)
                                },
                                modifier = Modifier.clickable {
                                    onOpenNote(note.noteId)
                                }
                            )
                        } else {
                            Text("Đang nạp mục...")
                        }
                    }
                }
            }
        }

        when (combinedAppend) {
            is LoadState.Loading ->
                CircularProgressIndicator()

            is LoadState.Error -> {
                Text("Không tải được trang tiếp theo")
                Button(onClick = { notes.retry() }) {
                    Text("Thử tải thêm")
                }
            }

            is LoadState.NotLoading -> Unit
        }
    }
}
```

**Đây là ví dụ UI nhỏ tập trung vào load state**. Ứng dụng production cần bố cục responsive, semantics/TalkBack, thanh làm mới, empty state có ý nghĩa, test key, layout item, trạng thái authentication và hiển thị lỗi không làm biến mất danh sách đã cache. Với `LazyColumn`, cần import đúng hàm `items(count = ...)` của Compose foundation; không nhầm với overload nhận danh sách.

### 17.2. Refresh, retry và append không giống nhau

| Tác vụ | API/UI | Ý nghĩa |
| --- | --- | --- |
| Người dùng kéo/làm mới chủ động | `notes.refresh()` | Kích hoạt thế hệ dữ liệu mới/refresh theo Paging. |
| Một lượt tải thất bại và muốn thử lại | `notes.retry()` | Thử lại những load bị lỗi đang được Paging quản lý. |
| Cuộn gần cuối feed | Paging tự yêu cầu `APPEND` | Mediator dùng cursor đã lưu để tải thêm. |

`notes.retry()` không phải lời hứa rằng lỗi `401` hay `403` sẽ được chữa. Cần xử lý auth trước khi cho người dùng gửi lại request bị từ chối.

### 17.3. Source và mediator load states khác nhau

`notes.loadState` cung cấp các trạng thái liên quan:

- `loadState.source`: tình trạng tải từ **PagingSource Room**.
- `loadState.mediator`: tình trạng **RemoteMediator**, có thể null nếu không dùng mediator.
- `loadState.refresh` / `append`: trạng thái tổng hợp theo cơ chế Paging.

Khi Room có dữ liệu nhưng mạng refresh thất bại, **source vẫn có thể cung cấp item** trong khi `mediator.refresh` là `Error`. Do đó **không nên tự động che cả danh sách** mỗi lần network báo lỗi.

### 17.4. Stable key và placeholder

Key Compose dùng `accountId + ":" + noteId` để hai tài khoản trùng N01 không bị coi là cùng item. Nếu feed membership chứa một item nhiều lần do thiết kế list đa dạng, key cần phản ánh **định danh duy nhất của mục trong danh sách**.

Trong ví dụ `enablePlaceholders=false`, việc truy cập `notes[index]` thông thường trả item cho những vị trí đã tải. Tuy vậy API vẫn cho phép giá trị null theo cấu hình/loading; UI phải có placeholder hoặc phương án hiển thị khi null, không ép `!!`.

## 18. Lỗi mạng, HTTP và trạng thái offline

### 18.1. Trường hợp Refresh lỗi

Khi `REFRESH` gọi HTTP mà xảy ra `IOException`:

1. Không bước vào transaction thay cache.
2. `MediatorResult.Error` được gửi đến Paging.
3. Cache Room cũ giữ nguyên.
4. UI vẫn có thể đọc item từ source và hiển thị lỗi remote.
5. Người dùng có thể retry theo chính sách, hoặc app đợi mạng trở lại.

**Không xóa cache trong `catch`** hoặc tự `PagingData.empty()` vì mạng lỗi. Việc giữ bản cache cũ chính là giá trị của mô hình offline-first.

### 18.2. Trường hợp Append lỗi

Khi trang đầu đã có N01/N02 và `APPEND(c2)` lỗi:

- N01 và N02 **vẫn hiển thị**.
- `loadState.append` hoặc `loadState.mediator?.append` báo lỗi.
- UI đặt nút “Thử tải thêm” ở cuối.
- Remote key vẫn là `c2`; khi retry thành công, trang N03 được thêm vào đúng vị trí.

### 18.3. Phân biệt các loại lỗi

| Lỗi | Hành vi hợp lý |
| --- | --- |
| Offline/mất kết nối | Giữ cache; cho retry có giới hạn hoặc khi online. |
| `401` | Xử lý đăng nhập/refresh token hợp lệ; không retry vòng vô hạn. |
| `403` | Từ chối quyền, không hiển thị dữ liệu tài khoản không được phép. |
| `404` | Xem hợp đồng endpoint, không mặc định là “feed rỗng”. |
| `409`/`412` | Với thao tác ghi, giải quyết xung đột; không liên quan trực tiếp append đọc. |
| `429` | Tôn trọng `Retry-After`; không spam `retry()`. |
| `500`/`502`/`503`/`504` | Có thể retry khi đọc, có backoff và ngân sách. |
| Payload/cursor sai | Báo lỗi hợp đồng/server; không tiếp tục một vòng cursor vô hạn. |

**Lưu ý bảo mật:** Nếu người dùng đăng xuất hoặc bị thu hồi quyền, “giữ cache cũ” không có nghĩa luôn được phép **hiển thị** dữ liệu của tài khoản đó. Repository và UI phải tuân chính sách phân quyền, xóa hoặc khóa cache theo phiên.

### 18.4. Dữ liệu rỗng không đồng nghĩa mạng lỗi

Khi server trả một feed rỗng hợp lệ và `nextCursor = null`, mediator commit key cuối trang; UI hiển thị “Chưa có ghi chú”. Khi server không trả response vì offline, UI hiển thị dữ liệu cũ nếu có hoặc thông báo kết nối. Hai kết quả không nên được gom thành cùng một empty state.

## 19. Chỉnh sửa ghi chú và WorkManager: tránh mất dữ liệu local

Service Android của bài còn có chức năng sửa ghi chú, đồng bộ offline và xử lý nền. Đó là đường nghiệp vụ **khác** với việc phân trang feed chỉ đọc.

### 19.1. Tách mirror feed và local draft/outbox

```text
feed_notes:
  Dữ liệu tóm tắt từ server để phân trang.

user_notes:
  Nội dung ghi chú người dùng đang làm việc,
  revision, cờ dirty và dữ liệu offline.

note_outbox:
  MutationID, accountId, noteId, payload,
  trạng thái gửi và idempotency key.
```

Một thao tác lưu ghi chú cục bộ nên ghi `user_notes` và `note_outbox` trong **Room transaction**. WorkManager thực hiện gửi mutation khi có điều kiện, giữ ID/key ổn định để chống tạo ghi chú trùng.

### 19.2. RemoteMediator không thay WorkManager

| Nhu cầu | Thành phần phù hợp |
| --- | --- |
| Cuộn cuối trang và lấy thêm item từ server | `RemoteMediator`. |
| Hiển thị ghi chú đã cache | Room `PagingSource`. |
| Lưu bản nháp khi offline | Repository + Room transaction. |
| Gửi mutation bền vững khi app thoát | WorkManager + outbox. |
| Retry khi server quá tải | Retry policy theo loại lỗi và tính an toàn. |
| Hiển thị trạng thái đồng bộ | Room `Flow` → ViewModel → Compose. |

**Đừng enqueue WorkManager khi mỗi item của `LazyColumn` được compose.** Recomposition không phải một sự kiện đồng bộ nghiệp vụ.

### 19.3. Khi server trả nội dung cũ hơn bản local

Nếu một ghi chú đã được sửa offline thành “Bản B”, nhưng remote feed refresh trả preview của “Bản A”, không được ghi đè bản local chưa ACK:

- Giữ mirror feed ở bảng riêng.
- Nếu cần preview kết hợp, Repository áp quy tắc ưu tiên local dirty theo note key và revision.
- Sau ACK server của mutation tương ứng, cập nhật trạng thái/preview đúng version.
- Nếu có conflict, hiển thị trạng thái giải quyết, không âm thầm mất bản sửa.

Điểm này là lý do `clearAccount()` trong mediator **chỉ xóa bảng feed mirror** của ví dụ.

## 20. Những lỗi thiết kế RemoteMediator dễ gặp

### 20.1. Dùng key của item cuối thay cho cursor server

Một số API dùng page number hoặc ID cuối, nên có ví dụ `state.lastItemOrNull()`. Nhưng với API cursor từ response, **khóa chuẩn là `nextCursor` do server trả**, không tự suy từ `noteId` cuối cùng. Nếu cursor mã hóa snapshot hoặc thứ tự, suy key từ ID có thể trả sai trang.

### 20.2. Chỉ lưu cursor trong RAM

Nếu app bị kill giữa các trang, biến `nextCursor` của ViewModel biến mất. Khi reopen, Paging có thể append lại trang đầu hoặc không biết đã hết trang. Dùng **remote key trong Room** để lưu trạng thái có thể khôi phục.

### 20.3. Xóa cache rồi mới gọi mạng

Làm màn hình trống khi offline. Phải **lấy response thành công trước**, rồi mới thực hiện transaction thay mirror.

### 20.4. Không đưa remote key vào cùng transaction

Item đã được insert nhưng cursor chưa update có thể gây phát lại trang sau sai hoặc bỏ qua trang chưa lưu. Cập nhật items và key trong cùng `RoomDatabase.withTransaction`.

### 20.5. Dùng key chung cho mọi account/filter

`account A` và `account B` đều có thể có `N01`, nhưng cursor không được trộn. Với nhiều bộ lọc, dùng feedKey chứa toàn bộ tham số ảnh hưởng danh sách.

### 20.6. Tin `endOfPaginationReached` giống “không còn dữ liệu Room”

`endOfPaginationReached = true` là tín hiệu **hết trang theo phía đang tải**, không có nghĩa database trống. Sau `APPEND` cuối cùng, danh sách vẫn có N01, N02, N03.

### 20.7. Tạo PagingSource một lần và tái sử dụng

PagingSource bị invalidated cần được tạo lại; `pagingSourceFactory` phải trả source mới.

### 20.8. Lấy dữ liệu API trực tiếp cho UI rồi cũng upsert Room

Điều này tạo **hai nguồn sự thật**: API list và Room list có thể khác thứ tự, trùng ID hoặc thay đổi ở thời điểm khác. Với kiến trúc RemoteMediator, UI đọc từ Room.

## 21. Kiểm thử: không chỉ xem danh sách có cuộn được

Một test đúng cho mediator phải chứng minh **trạng thái cache, cursor, account isolation và lỗi mạng**.

### 21.1. Ma trận kiểm thử

| Mã | Đầu vào / thao tác | Kỳ vọng |
| --- | --- | --- |
| M01 | Chưa có remote key A | `initialize() = LAUNCH_INITIAL_REFRESH`. |
| M02 | Key A còn hạn 2 phút với TTL 15 phút | `SKIP_INITIAL_REFRESH`. |
| M03 | Key A hết hạn 20 phút | `LAUNCH_INITIAL_REFRESH`. |
| R01 | REFRESH A nhận N01/N02, next c2 | Thay cache A, key c2, còn trang. |
| R02 | B:N01 đã cache trước REFRESH A | B:N01 không bị xóa. |
| R03 | REFRESH A trả feed rỗng hợp lệ | Cache A rỗng, remote key A vẫn có `reachedEnd=true`. |
| R04 | REFRESH A gặp IOException | Cache và remote key cũ giữ nguyên. |
| A01 | APPEND với cursor c2 nhận N03, next null | Thêm N03, key terminal, trả `Success(true)`. |
| A02 | APPEND sau terminal | Không gửi HTTP request mới. |
| A03 | APPEND gặp IOException | Không mất N01/N02; key vẫn là c2. |
| A04 | Server trả lại cùng cursor | Không chạy vòng vô hạn. |
| P01 | PREPEND với feed chỉ nạp cũ hơn | `Success(true)`, không gọi API. |
| C01 | Process death rồi tạo Pager mới | Cursor/TTL đọc được từ Room. |
| C02 | A và B cùng có N01 | Không ghi đè nhau theo khóa ghép. |
| F01 | Đổi ALL → PINNED | Không dùng lại cursor của feed cũ. |
| UI01 | Remote refresh lỗi khi cache có item | Hiện item cũ và banner lỗi. |
| UI02 | Append lỗi | Giữ item cũ, có nút thử tải thêm. |
| W01 | Có bản nháp chưa sync | Refresh mirror không xóa draft/outbox. |
| S01 | Logout/đổi account | Không hiển thị cache của account cũ trái quyền. |

### 21.2. Tại sao cần test với Room thật?

Một fake DAO dùng `MutableList` có thể mô phỏng insert nhưng không chắc tái hiện:

- Ràng buộc khóa ghép;
- SQL `WHERE accountId = ...`;
- Thứ tự `ORDER BY`;
- Transaction rollback;
- Invalidation của `PagingSource` khi Room đổi dữ liệu.

Khi kiểm tra correctness của `RemoteMediator + Room`, nên dùng **Room in-memory database** trong instrumentation test, kết hợp fake API có response được kiểm soát.

## 22. Test RemoteMediator với fake API và Room in-memory

### 22.1. Fake API hai trang

```kotlin
class FakeNotesApi : NotesApi {
    val cursors = mutableListOf<String?>()

    override suspend fun loadNotes(
        accountId: String,
        cursor: String?,
        limit: Int
    ): NotesPageDto {
        require(accountId == "A")
        cursors += cursor

        return when (cursor) {
            null -> NotesPageDto(
                items = listOf(
                    NoteSummaryDto(
                        "N01", "Kotlin", "A N01", 300L
                    ),
                    NoteSummaryDto(
                        "N02", "Compose", "A N02", 200L
                    )
                ),
                nextCursor = "c2"
            )

            "c2" -> NotesPageDto(
                items = listOf(
                    NoteSummaryDto(
                        "N03", "Room", "A N03", 100L
                    )
                ),
                nextCursor = null
            )

            else -> error("Cursor không mong đợi")
        }
    }
}
```

Fake ghi lại các cursor đã được gọi để test **không gửi thêm request sau khi hết trang**. Lỗi mạng được kiểm thử bằng một fake khác ném `IOException` trước khi trả response.

### 22.2. Tạo PagingState trong test

```kotlin
import androidx.paging.PagingConfig
import androidx.paging.PagingState

private fun pagingState():
    PagingState<Int, FeedNoteEntity> =
    PagingState(
        pages = emptyList(),
        anchorPosition = null,
        config = PagingConfig(
            pageSize = 2,
            initialLoadSize = 2
        ),
        leadingPlaceholderCount = 0
    )
```

State này có `pages = emptyList()` vì mediator ví dụ không cần `lastItemOrNull`. Với một API dùng khóa dựa trên item cuối hoặc chiều PREPEND thật, test phải cung cấp `PagingState` phù hợp, không dùng state rỗng để che lỗi logic.

### 22.3. Bộ khung instrumentation test

```kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.paging.ExperimentalPagingApi
import androidx.paging.LoadType
import androidx.paging.RemoteMediator
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@OptIn(ExperimentalPagingApi::class)
@RunWith(AndroidJUnit4::class)
class NotesRemoteMediatorTest {

    private lateinit var database: NotesDatabase
    private lateinit var fakeApi: FakeNotesApi
    private lateinit var mediator: NotesRemoteMediator

    @Before
    fun setUp() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()

        database = Room.inMemoryDatabaseBuilder(
            context,
            NotesDatabase::class.java
        ).build()

        fakeApi = FakeNotesApi()

        mediator = NotesRemoteMediator(
            accountId = "A",
            database = database,
            api = fakeApi,
            clockMillis = { 1_000_000L }
        )
    }

    @After
    fun tearDown() {
        database.close()
    }

    @Test
    fun refreshThenAppendKeepsCursorAndItems() =
        runTest {
            val refreshed = mediator.load(
                LoadType.REFRESH,
                pagingState()
            )

            assertFalse(
                (refreshed as
                    RemoteMediator.MediatorResult.Success)
                    .endOfPaginationReached
            )

            var key = database.remoteKeyDao().get("A")
            assertEquals("c2", key?.nextCursor)
            assertEquals(2, key?.nextPosition)
            assertEquals(
                2,
                database.feedNoteDao()
                    .countByAccount("A")
            )

            val appended = mediator.load(
                LoadType.APPEND,
                pagingState()
            )

            assertTrue(
                (appended as
                    RemoteMediator.MediatorResult.Success)
                    .endOfPaginationReached
            )

            key = database.remoteKeyDao().get("A")
            assertNotNull(key)
            assertEquals(null, key?.nextCursor)
            assertEquals(3, key?.nextPosition)
            assertTrue(key?.reachedEnd == true)

            assertEquals(
                3,
                database.feedNoteDao()
                    .countByAccount("A")
            )

            assertEquals(
                listOf(null, "c2"),
                fakeApi.cursors
            )
        }
}
```

**Lưu ý:** Với generic signature, import chính xác `RemoteMediator` theo Paging version; cấu trúc cast trên dùng `RemoteMediator.MediatorResult.Success` tương ứng với class API đang sử dụng. Test code cần được đặt trong module instrumentation có Room/Paging/test dependencies phù hợp.

### 22.4. Test refresh A không xóa B

Thêm trong class test:

```kotlin
@Test
fun refreshingADoesNotDeleteCachedB() = runTest {
    database.feedNoteDao().upsertAll(
        listOf(
            FeedNoteEntity(
                accountId = "A",
                noteId = "N99",
                title = "Cache A cũ",
                preview = "Old A",
                updatedAtMillis = 50L,
                serverPosition = 0
            ),
            FeedNoteEntity(
                accountId = "B",
                noteId = "N01",
                title = "B độc lập",
                preview = "Private B",
                updatedAtMillis = 70L,
                serverPosition = 0
            )
        )
    )

    mediator.load(
        LoadType.REFRESH,
        pagingState()
    )

    assertEquals(
        2,
        database.feedNoteDao().countByAccount("A")
    )
    assertEquals(
        1,
        database.feedNoteDao().countByAccount("B")
    )
}
```

Test này xác nhận **số hàng B còn nguyên**, nhưng khi cần bảo vệ dữ liệu riêng tư, nên kiểm tra thêm title/preview của B và không chỉ count. Đồng thời cần xác nhận A:N99 không còn sau refresh server thành công.

### 22.5. Test lỗi mạng không xóa cache

Ví dụ fake lỗi:

```kotlin
class OfflineNotesApi : NotesApi {
    override suspend fun loadNotes(
        accountId: String,
        cursor: String?,
        limit: Int
    ): NotesPageDto {
        throw java.io.IOException("No connection")
    }
}
```

Test:

```kotlin
@Test
fun failedRefreshPreservesCachedRows() = runTest {
    database.feedNoteDao().upsertAll(
        listOf(
            FeedNoteEntity(
                "A", "N99", "Bản offline",
                "Nội dung cũ", 50L, 0
            )
        )
    )

    val offlineMediator = NotesRemoteMediator(
        accountId = "A",
        database = database,
        api = OfflineNotesApi(),
        clockMillis = { 1_000_000L }
    )

    val result = offlineMediator.load(
        LoadType.REFRESH,
        pagingState()
    )

    assertTrue(
        result is RemoteMediator.MediatorResult.Error
    )
    assertEquals(
        1,
        database.feedNoteDao().countByAccount("A")
    )
}
```

Đoạn này kiểm tra ranh giới chính: **request lỗi trước khi transaction** nên cache cũ không bị xóa. Muốn kiểm tra đủ remote key, hãy tạo key A trước rồi assert cursor/timestamp không đổi sau lỗi.

### 22.6. Test initialize và empty feed

Một bộ test bổ sung nên dùng fake clock để kiểm tra:

- Chưa có remote key → `LAUNCH_INITIAL_REFRESH`.
- Refresh gần đây trong 15 phút → `SKIP_INITIAL_REFRESH`.
- Refresh quá 15 phút → `LAUNCH_INITIAL_REFRESH`.
- Server trả danh sách rỗng hợp lệ → key A vẫn tồn tại với `nextCursor=null` và `lastRefreshMillis` được ghi.
- Sau refresh rỗng vừa hoàn tất, tạo mediator mới → `SKIP_INITIAL_REFRESH`, tránh request vô ích do `count=0`.

Đây là những test **không thể thay** bằng test UI chỉ nhìn thấy dòng “Chưa có ghi chú”.

## 23. Kiểm thử Room PagingSource và hiển thị thứ tự

Đối với danh sách đã được ghi vào Room, cần kiểm tra thứ tự đúng `serverPosition ASC`. Có thể thêm DAO query dùng cho test:

```kotlin
@Query(
    "SELECT * FROM feed_notes " +
    "WHERE accountId = :accountId " +
    "ORDER BY serverPosition ASC, noteId ASC"
)
suspend fun snapshot(
    accountId: String
): List<FeedNoteEntity>
```

Hàm này là **bổ sung vào `FeedNoteDao`** để test/kiểm tra snapshot, không thay thế `pagingSource` đang dùng cho UI.

Trong test:

```kotlin
val ordered = database.feedNoteDao().snapshot("A")

assertEquals(
    listOf("N01", "N02", "N03"),
    ordered.map { it.noteId }
)

assertTrue(
    ordered.all { it.accountId == "A" }
)
```

**Phân biệt:** test snapshot SQL chứng minh dữ liệu Room được sắp đúng, còn test PagingSource/Pager và Compose chứng minh các trang được phát đến UI theo lifecycle/loading. Không dùng mỗi ảnh chụp màn hình cuối cùng để suy rằng remote key và tải thêm đều đúng.

### 23.1. Kiểm thử end-of-pagination

Sau khi `APPEND(c2)` trả terminal:

- Key có `reachedEnd = true`.
- `nextCursor = null`.
- Nếu gọi `APPEND` lần nữa, fake API không nhận thêm cursor.
- Các item N01, N02, N03 vẫn còn.
- UI không hiển thị spinner “Đang tải thêm” vĩnh viễn.

### 23.2. Kiểm thử lỗi page trên UI

Khi `APPEND` lỗi sau trang đầu:

- UI vẫn hiển thị N01, N02.
- Có thông báo cuối danh sách và nút thử lại.
- Nhấn retry sau khi mạng hồi phục thì APPEND dùng **c2**, không refresh một trang khác do key bị mất.
- Không xuất hiện N01/N02 lặp lại thành hai hàng do key/paging source sai.

## 24. Hiệu năng và quan sát trong sản phẩm thật

### 24.1. Những điểm ảnh hưởng hiệu năng

- **Index Room:** SQL `WHERE accountId = ... ORDER BY serverPosition` nên có index phù hợp.
- **Page size:** quá nhỏ có nhiều request; quá lớn làm tăng thời gian phản hồi và bộ nhớ.
- **Prefetch distance:** lớn tăng khả năng cuộn mượt nhưng tải thêm dữ liệu người dùng có thể không xem.
- **Preview size:** đừng đưa ảnh base64 hoặc toàn bộ body dài vào mỗi item feed.
- **Diffing/stable keys:** key ổn định giúp Compose tái sử dụng item đúng.
- **Transaction:** giữ transaction ngắn; không gọi HTTP hoặc parse nặng bên trong.
- **Cache retention:** số trang cache tăng mãi có thể tốn dung lượng; có chính sách xóa dữ liệu cũ an toàn theo feed/account.
- **Remote key:** lưu đúng phạm vi, không sinh nhiều cursor mâu thuẫn cho cùng một feed.

### 24.2. Không giữ tất cả PagingData ở RAM

`cachedIn(viewModelScope)` giúp chia sẻ cache paging trong **scope**; không thay Room bằng một `MutableStateFlow<List<Note>>` giữ hàng chục nghìn item. Nếu áp dụng `map` trên `PagingData`, hãy giữ identity và tránh copy dữ liệu khổng lồ theo mỗi emission.

### 24.3. Số liệu cần theo dõi

Có thể theo dõi:

| Chỉ số | Mục đích |
| --- | --- |
| Thời gian đến item đầu tiên trong UI | Đánh giá khả năng dùng cache. |
| Thời gian HTTP REFRESH/APPEND | Phát hiện server chậm và trang quá lớn. |
| Tỉ lệ HTTP lỗi theo status | Phân biệt offline, auth, rate limit và server lỗi. |
| Số lần APPEND trên một phiên cuộn | Phát hiện prefetch/page size chưa hợp lý. |
| Lượt cursor lặp hoặc key thiếu | Phát hiện contract/server/schema sai. |
| Số item trong Room theo account/feed | Quản lý retention và storage. |
| Trường hợp refresh xóa nhầm cache/draft | Bảo vệ dữ liệu người dùng. |
| Jank của LazyColumn | Đo độ mượt trên thiết bị thật. |

Không log đầy đủ body ghi chú, token xác thực hoặc cursor chứa thông tin nhạy cảm vào telemetry. Đặt giới hạn và ẩn thông tin nhận dạng theo chính sách sản phẩm.

## 25. Bài thực hành: quyết định dùng RemoteMediator và xử lý hai trang

### 25.1. Dữ kiện

Ứng dụng **Notes Offline** sử dụng:

```text
Room feed_notes:
(A, N99, "Cache A cũ", serverPosition=0)
(B, N01, "Ghi chú B", serverPosition=0)

Remote key A:
nextCursor="old-cursor"
nextPosition=1
lastRefreshMillis=700_000
reachedEnd=false

Clock hiện tại: 1_000_000 ms
TTL: 15 phút = 900_000 ms

API A:
cursor=null:
    items=[N01 "Kotlin", N02 "Compose"]
    nextCursor="c2"

cursor="c2":
    items=[N03 "Room"]
    nextCursor=null
```

Để tập trung vào nguyên tắc, `pageSize=2` và `initialLoadSize=2` trong bài tập. API giả định thứ tự ổn định. Hai bản ghi từ API chỉ là **mirror feed**, không có draft/outbox trong bảng này. Tài khoản B có dữ liệu riêng; mọi lệnh refresh/append đang xử lý **account A**.

Các bước A1–A4 chạy **tuần tự trên cùng Room database**:

1. Khởi tạo mediator A, gọi `initialize()`.
2. Gọi `load(REFRESH)` và commit kết quả trang đầu.
3. Gọi `load(APPEND)` và commit trang c2.
4. Gọi `load(APPEND)` lần nữa khi đã terminal.

**Tình huống B độc lập**: bắt đầu lại từ cache ban đầu A:N99, B:N01 cùng remote key A ban đầu; HTTP `REFRESH` ném `IOException` trước khi có response.

**Tình huống C độc lập**: một feed A hoàn toàn chưa có notes nhưng đã được refresh thành công ngay bây giờ với `items=[]` và `nextCursor=null`; key có `lastRefreshMillis=1_000_000`.

### 25.2. Nhiệm vụ

1. Vì sao yêu cầu danh sách có cache bền vững và API cursor khiến `RemoteMediator` phù hợp hơn network-only `PagingSource`?
2. Với clock/TTL đã cho, `initialize()` ở A1 trả gì? Tính tuổi cache bằng milliseconds và minutes.
3. Ở A2, `REFRESH` gửi cursor nào? A:N99 còn không, B:N01 có bị xóa không?
4. Sau A2, liệt kê tất cả item của A theo thứ tự và remote key A.
5. Ở A3, gửi cursor nào? Sau A3, key A có `nextPosition` và `reachedEnd` thế nào?
6. `APPEND` ở A4 có gửi thêm HTTP request không? Tại sao?
7. Tại sao không lưu cursor `c2` chỉ trong ViewModel?
8. Nếu gọi API trước transaction hay sau khi xóa cache thì an toàn hơn? Giải thích.
9. Với tình huống B, cache A:N99 và B:N01 còn không sau lỗi? Key cũ có bị thay không?
10. Với tình huống C, lần tạo mediator kế tiếp có nên ép refresh chỉ vì số item trong Room bằng 0 không?
11. Nếu thêm hai bộ lọc `ALL` và `PINNED`, remote key cần lưu thêm gì? Vì sao không thể giữ một `serverPosition` chung?
12. Nếu user có bản nháp N01 đang dirty trong `user_notes` và một mutation pending ở outbox, REFRESH feed có được xóa hai bảng đó không?
13. Nêu khác biệt giữa lỗi `loadState.source.refresh` và `loadState.mediator?.refresh` khi Room đã có dữ liệu cũ.
14. Thiết kế ít nhất sáu ca test tự động cho mediator, DAO và UI.

### 25.3. Đáp án tự đối chiếu

<details>
<summary>Lời giải và bảng kết quả từng bước</summary>

**1.** RemoteMediator kết nối API phân trang với Room cache để UI phân trang **từ Room** và dùng dữ liệu đã lưu khi offline. Network-only PagingSource không tự lưu cache bền vững.

**2.** Tuổi cache = `1_000_000 - 700_000 = 300_000 ms`, tức **5 phút**. TTL 15 phút nên `initialize() = SKIP_INITIAL_REFRESH`. Bài tập **chủ động gọi** `load(REFRESH)` ở A2 để mô phỏng thao tác làm mới thủ công; đó không phải lượt refresh tự động do initialize yêu cầu.

**3.** `REFRESH` gửi `cursor = null`. Khi API thành công, transaction xóa mirror feed của A rồi thêm N01/N02. A:N99 không còn trong **feed_notes**; B:N01 vẫn còn nguyên. Không được xóa draft/outbox nếu chúng tồn tại.

**4.** Sau A2:

| accountId | noteId | serverPosition | nextCursor (key A) |
| --- | --- | ---: | --- |
| A | N01 | 0 | c2 |
| A | N02 | 1 | c2 |

Key A có `nextPosition = 2`, `reachedEnd = false`, `lastRefreshMillis = 1_000_000`.

**5.** A3 gửi `cursor = c2`. Server trả N03, key A sau append: `nextCursor = null`, `nextPosition = 3`, `reachedEnd = true`. `lastRefreshMillis` **vẫn là 1_000_000** từ lần REFRESH; không bị thay vì APPEND.

**6.** Không. Vì `reachedEnd = true` và `nextCursor = null`, mediator trả `Success(true)` ngay, không gọi HTTP.

**7.** ViewModel có thể bị hủy khi người dùng rời màn hoặc process death. Remote key trong Room giúp khôi phục cursor cùng cache.

**8.** Gọi API **trước**, sau khi có response thành công mới bắt đầu `withTransaction`. Nếu xóa cache trước khi gọi mạng, lỗi offline có thể làm mất danh sách cũ.

**9.** Với B, request lỗi nên không có transaction thay cache; A:N99, B:N01 và key cũ vẫn tồn tại. Mediator trả `Error`.

**10.** Không. Empty feed đã được xác nhận, key mới và `reachedEnd = true`. `initialize() = SKIP_INITIAL_REFRESH` khi còn hạn, dù `count == 0`.

**11.** Remote key cần thêm feed identity (account, filter, sort, query và các tham số ảnh hưởng kết quả). Vị trí trong ALL và PINNED khác nhau nên dùng membership/feed-position riêng; không ghi đè một `serverPosition` toàn cục.

**12.** Không. Refresh chỉ thay cache/membership và remote key thuộc feed; draft và outbox phải có transaction, quy tắc đồng bộ riêng.

**13.** `source.refresh` phản ánh việc Paging đọc Room, còn `mediator.refresh` phản ánh việc lấy thêm từ server. Network lỗi không có nghĩa source không còn item; UI có thể hiển thị cache và banner lỗi.

**14.** Ví dụ test: cache TTL mới/cũ; refresh hai item và cursor; refresh A không xóa B; append đúng c2 và terminal; append sau terminal không gọi API; lỗi refresh giữ cache; empty feed vẫn có remote key; cursor không tiến tạo lỗi; Compose hiển thị cache khi mediator lỗi; offline pending draft không bị xóa.

</details>

## 26. Checklist trước khi hoàn thành tính năng

- [ ] Đã xác nhận cần **network paging + Room cache** trước khi thêm `RemoteMediator`.
- [ ] Nếu chỉ dùng Room hoặc chỉ API, đã cân nhắc `PagingSource` trực tiếp.
- [ ] API có cursor/page contract, thứ tự ổn định và quy tắc kết thúc rõ ràng.
- [ ] Room là nguồn hiển thị của danh sách; UI không nhận song song list API khác.
- [ ] Item có primary key ổn định và account scope phù hợp.
- [ ] Remote key được lưu bền vững theo account/feed identity.
- [ ] TTL dựa trên lần **REFRESH**, không được reset mỗi APPEND.
- [ ] Feed rỗng hợp lệ vẫn lưu remote key.
- [ ] `REFRESH` gọi mạng trước khi xóa cache, sau đó dùng `RoomDatabase.withTransaction`.
- [ ] Item cache và remote key được commit cùng transaction.
- [ ] REFRESH của A không xóa cache của B hoặc feed khác.
- [ ] Local draft/outbox không bị xóa bởi refresh mirror.
- [ ] `APPEND` sử dụng đúng cursor API trả, không tự suy từ index/ID.
- [ ] `APPEND` terminal không tiếp tục gọi server.
- [ ] `PREPEND` chỉ trả true vì API/UX thật sự không có trang phía trước.
- [ ] Cursor trùng lặp/không tiến được được nhận diện, không tải vô hạn.
- [ ] `pagingSourceFactory` tạo Room PagingSource mới khi cần.
- [ ] `Pager` được quản lý ở repository, `cachedIn(viewModelScope)` được dùng phù hợp.
- [ ] Khi đổi account, chỉ render dữ liệu có quyền của account hiện tại.
- [ ] Khi có filter/search/sort, key và membership tách riêng theo feed.
- [ ] Có xử lý load states cho refresh, append, source và mediator.
- [ ] UI có thể hiển thị cache cũ kèm banner khi mạng lỗi.
- [ ] `retry()` không chạy vòng vô hạn khi auth/rate limit chưa giải quyết.
- [ ] WorkManager/outbox đồng bộ ghi chú riêng, không enqueue theo recomposition.
- [ ] Test Room in-memory và fake API cho refresh, append, error, empty feed, TTL và account isolation.
- [ ] Test thiết bị với offline/online, process death, logout, Back/Up và font lớn.
- [ ] Đã đo scroll jank, HTTP load time, số lượt append và dung lượng cache.
- [ ] Không log token, nội dung ghi chú hoặc dữ liệu nhạy cảm trong telemetry.
- [ ] Có chiến lược migration/retention khi phát hành qua Google Play.

## 27. Tài liệu tham khảo chính thức

- [Android Developers — Paging 3 overview](https://developer.android.com/topic/libraries/architecture/paging/v3-overview): `PagingSource`, `Pager`, `PagingData`.
- [Android Developers — Load and display paged data](https://developer.android.com/topic/libraries/architecture/paging/v3-paged-data): cấu hình Pager và thu thập dữ liệu.
- [Android Developers — Page from network and database](https://developer.android.com/topic/libraries/architecture/paging/v3-network-db): vai trò của `RemoteMediator` và Room.
- [Android Developers — Paging load states](https://developer.android.com/topic/libraries/architecture/paging/load-state): phân biệt lỗi/đang tải, retry/refresh.
- [Android Developers — RemoteMediator API](https://developer.android.com/reference/kotlin/androidx/paging/RemoteMediator): `initialize`, `load` và `MediatorResult`.
- [Android Developers — Paging with Compose](https://developer.android.com/develop/ui/compose/quick-guides/content/lazily-load-list): danh sách phân trang trong Compose.
- [Android Developers — Room DAO](https://developer.android.com/training/data-storage/room/accessing-data): `PagingSource` và query.
- [Android Developers — Room transactions](https://developer.android.com/training/data-storage/room/transactions): ghi cache và remote key nhất quán.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): source of truth cục bộ.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): đồng bộ nền có thể tiếp tục.
- [Android Developers — Test Room database](https://developer.android.com/training/data-storage/room/testing-db): instrumentation/in-memory Room tests.

**Ghi nhớ:** `RemoteMediator` đáng dùng khi danh sách thực sự cần **phân trang từ API** trong khi **Room là nguồn dữ liệu mà UI đọc**. Hãy giữ cursor trong remote key theo đúng feed, gọi mạng trước transaction, chỉ làm mới mirror cache không chứa bản nháp, phân biệt `REFRESH`/`APPEND`/`PREPEND` và hiển thị cache cũ khi offline. Khi nhu cầu chỉ là Room hoặc chỉ API, dùng `PagingSource` trực tiếp để tránh độ phức tạp không cần thiết.
