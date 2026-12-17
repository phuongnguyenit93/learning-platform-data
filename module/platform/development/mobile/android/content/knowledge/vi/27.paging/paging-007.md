# Vô hiệu hóa bộ nhớ đệm danh sách khi chuyển tài khoản

> **Học phần:** Phân trang dữ liệu  
> **Bối cảnh:** `ANDROID_APPLICATION_DEVELOPMENT` — ứng dụng Android xây dựng bằng Kotlin và Jetpack Compose, sử dụng ViewModel/StateFlow để tổ chức màn hình, Room cho dữ liệu ghi chú cục bộ, WorkManager để đồng bộ khi mất mạng, và Paging 3 để tải danh sách dài. Bài học tập trung vào **đổi tài khoản/đăng xuất mà không hiển thị, tái sử dụng hoặc ghi nhầm trang dữ liệu của tài khoản trước**.

## 1. Bài toán: đổi tài khoản A sang B nhưng vẫn thấy ghi chú A

Một ứng dụng có hai tài khoản đăng nhập trên cùng điện thoại:

- Tài khoản **A** có 12.000 ghi chú; người dùng đang cuộn đến khoảng trang thứ 8.
- Người dùng mở menu tài khoản và chuyển sang **B**, tài khoản có 240 ghi chú.
- Mạng chậm: trang tiếp theo của A vẫn đang tải; cache Room của A còn trên đĩa; `PagingData` của A đã được `cachedIn(viewModelScope)`.
- Sau khi chuyển, màn hình thoáng hiện một ghi chú của A rồi mới hiển thị dữ liệu B.

Đây vừa là lỗi phân trang vừa có thể là **rủi ro lộ dữ liệu giữa tài khoản**, nhất là trên thiết bị dùng chung. Việc người dùng đã đăng xuất khỏi A phải là một **ranh giới hiển thị và quyền truy cập**, không chỉ là thao tác đổi một biến `userId` trong Retrofit.

Mục tiêu của bài:

1. Phân biệt cache trong `Pager/PagingData`, Room, `RemoteMediator`, HTTP và cache ảnh.
2. Gắn mỗi danh sách vào **account ID + thế hệ phiên đăng nhập (session generation)**.
3. Hủy stream/query của A khi chuyển sang B, không giữ ViewModel cũ làm nguồn trang của B.
4. Đảm bảo Compose **không hiển thị trang A** ngay sau khi ý định chuyển tài khoản bắt đầu.
5. Tách dữ liệu Room và remote keys theo tài khoản; dọn cache theo chính sách sản phẩm.
6. Chặn kết quả mạng A đến muộn ghi lại dữ liệu đã xóa hoặc làm bẩn dữ liệu B.
7. Kiểm thử account switching, logout, pagination, offline và process death.

**Thông điệp chính:** “Vô hiệu hóa danh sách” là một **quy trình nhiều tầng**. `PagingSource.invalidate()` không tự xóa dữ liệu nhạy cảm trên đĩa và `lazyPagingItems.refresh()` không phải thao tác đăng xuất.

## 2. Có những cache nào trong màn phân trang?

| Tầng | Ví dụ | Khi đổi tài khoản cần làm gì? |
|---|---|---|
| **PagingData trong RAM** | `Pager.flow.cachedIn(viewModelScope)` và các page đã load. | Dừng collection cũ, ngắt scope/owner hoặc tạo Pager theo session mới, không đưa trang A vào màn B. |
| **PagingSource hiện tại** | `dao.pagingSource(accountId)`. | Ngừng dùng source A; tạo source B; invalidation khi DB đổi không phải xóa dữ liệu. |
| **Room trên đĩa** | Bảng `notes` có các dòng của A/B. | Truy vấn phải lọc account; khi logout có thể xóa dữ liệu A theo chính sách bảo mật. |
| **RemoteMediator / remote keys** | Cursor trang tiếp theo cho feed A. | Gắn key theo account và filter; không dùng cursor A để tải B. |
| **HTTP cache** | Response GET đã cache bởi client. | Phân vùng theo danh tính/authorization hoặc tắt cache cho dữ liệu nhạy cảm; dọn khi cần. |
| **Cache ảnh/tệp đính kèm** | Thumbnail ghi chú A, URI local. | Dùng cache key có account và dọn/khóa truy cập khi logout nếu nội dung riêng tư. |
| **UI scroll/selection** | `LazyListState`, selected note ID. | Reset hoặc giữ theo account; không để vị trí/selection A áp lên B. |
| **WorkManager/outbox** | Công việc sync có input liên quan A. | Hủy/điều phối lại và kiểm tra session/quyền trước mọi ghi dữ liệu. |

Một số thành phần có chữ “cache” nhưng **khác vòng đời và trách nhiệm**. `cachedIn` không đồng nghĩa đã ghi vào Room. Room giữ dữ liệu sau process death; `cachedIn` chỉ giúp tái sử dụng dữ liệu Paging trong scope của coroutine.

### Chọn rõ chính sách dữ liệu đa tài khoản

Có hai chính sách sản phẩm thường gặp:

- **Giữ cache từng tài khoản:** vẫn lưu dòng A và B trong Room nhưng cách ly chặt bằng account ID; chỉ hiển thị A sau khi **xác thực lại A** và khôi phục phiên có quyền truy cập. Có ích khi thường xuyên chuyển tài khoản và cần offline.
- **Xóa cache khi logout:** xóa dòng, remote keys, thumbnail và dữ liệu riêng theo account A sau khi rời phiên, để hạn chế dữ liệu còn trên thiết bị.

Cả hai có thể hợp lệ tùy yêu cầu bảo mật và trải nghiệm. Nhưng **không bao giờ** hiển thị trang A trong phiên B. Bài sử dụng ví dụ có khả năng **xóa cache A khi logout**, đồng thời giải thích trường hợp chỉ đổi sang B mà chính sách cho phép giữ A trên đĩa.

## 3. Paging 3 đi qua những thành phần nào?

Luồng phổ biến cho danh sách ghi chú dài:

```mermaid
flowchart TD
    A["Compose LazyColumn"] --> B["LazyPagingItems"]
    B --> C["Flow<PagingData<NoteRow>>"]
    C --> D["Pager / cachedIn"]
    D --> E["Room PagingSource"]
    E --> F["Bảng notes (đã lọc accountId)"]
    D --> G["RemoteMediator"]
    G --> H["HTTPS API của phiên"]
    H --> G
    G --> I["Room transaction + remote keys"]
    I --> F
    J["Auth session / AccountScope"] --> D
    J --> E
    J --> G
```

Vai trò của các thành phần:

- `PagingSource<Key, Value>` cung cấp các trang dữ liệu từ một nguồn. Room có thể tự tạo implementation qua DAO.
- `Pager` điều phối `PagingSource` và (nếu có) `RemoteMediator` để phát các thế hệ `PagingData`.
- `PagingData` mô tả một thế hệ dữ liệu cho UI, không phải một danh sách `List` cố định.
- `cachedIn(viewModelScope)` chia sẻ/cache dữ liệu Paging trong scope ViewModel.
- `RemoteMediator` tải trang từ server và ghi xuống DB, để `PagingSource` của Room đọc rồi phát lên UI.
- `LazyPagingItems` kết nối Flow Paging với danh sách Compose và cung cấp `loadState`, `itemCount`, `refresh()`, `retry()`.

**Điểm dễ nhầm:** khi nguồn Room thay đổi, PagingSource có thể bị invalidate và Pager phát generation mới. Nhưng nếu DAO không lọc account ID, hoặc UI vẫn thu thập Flow cũ, việc invalidate **không tạo ra ranh giới bảo mật**.

## 4. Phân biệt refresh, retry, invalidate và loại bỏ cache

| Thao tác | Tác động thường thấy | Không bảo đảm |
|---|---|---|
| `lazyPagingItems.refresh()` | Yêu cầu tải lại một thế hệ Paging; có thể kích hoạt `RemoteMediator.REFRESH`. | Không đổi chủ sở hữu account; không xóa cache Room. |
| `lazyPagingItems.retry()` | Thử lại các load thất bại. | Không tạo phiên đăng nhập mới; không xóa mục đã tải. |
| `PagingSource.invalidate()` | Đánh dấu PagingSource hiện tại không còn hợp lệ để lấy dữ liệu mới. | Không xóa rows trong SQLite; không chấm dứt mọi Job cũ. |
| Tạo `Pager` mới theo account | Dùng query/remote mediator của account khác. | Không tự dọn tài liệu A trên đĩa. |
| Xóa Room bằng DAO | Loại cache cục bộ theo điều kiện. | Không tự hủy HTTP đang chạy; không tự xóa cache ảnh. |
| Kết thúc ViewModel/scope cũ | Dừng các coroutine thuộc scope, giải phóng cache RAM khi không còn giữ. | Không rollback giao dịch đã commit; không thu hồi token. |
| Logout theo session | Chuyển UI sang trạng thái trung tính, hủy quyền và dọn state. | Không an toàn nếu repository/DAO vẫn dùng chung dữ liệu thiếu account key. |

Một UX “Kéo để làm mới” chỉ cần `refresh()`. “Đổi tài khoản” phải thay đổi **danh tính của toàn pipeline** và hành vi hiển thị, không chỉ yêu cầu tải lại.

## 5. Định nghĩa AccountScope: account ID chưa đủ

Giả sử người dùng đăng nhập A, đăng xuất rồi đăng nhập lại chính A. Hai lần này có thể cần coi là **hai thế hệ phiên** riêng, dù account ID giống nhau.

```kotlin
data class AccountScope(
    val accountId: String,
    val sessionGeneration: Long
)

sealed interface SessionState {
    data object SignedOut : SessionState
    data object Switching : SessionState
    data class Active(
        val scope: AccountScope
    ) : SessionState
}
```

Ví dụ:

```text
Lúc 09:00: Active(accountId="A", generation=41)
Lúc 09:10: Switching
Lúc 09:11: Active(accountId="B", generation=42)
Lúc 10:00: SignedOut
Lúc 10:20: Active(accountId="A", generation=43)
```

`sessionGeneration` là mã **thế hệ quyền truy cập trong tiến trình hoặc nguồn phiên xác thực**, dùng phân biệt request/callback từ các lần login khác nhau. Nếu cần bảo đảm qua nhiều tiến trình hoặc nhiều instance, nguồn cấp generation phải nhất quán; không dùng một `Long` RAM độc lập của mỗi màn để tự nhận đã giải quyết mọi race.

**Quan trọng về security:** `accountId` chỉ là khóa phân vùng local. Server **phải xác thực quyền truy cập theo token/credential** trong request; không tin query/header `accountId` do client tự đặt để quyết định ai được đọc ghi chú.

## 6. Thứ tự chuyển tài khoản: che dữ liệu cũ trước khi làm I/O

Một quy trình được thiết kế có thể gồm:

1. Người dùng chọn B trong menu.
2. Session controller **ngay lập tức** đặt trạng thái `Switching`; UI hiển thị màn trung tính, không còn danh sách A.
3. Hủy luồng Paging và những request A đang chạy nếu có thể; dừng/thu hồi các owner thuộc màn A.
4. Thực hiện chuyển credential, phân vùng hoặc dọn Room/remote keys theo chính sách.
5. Tạo một `AccountScope("B", newGeneration)` sau khi phiên B đã được xác thực và nguồn dữ liệu đã sẵn sàng.
6. Tạo `Pager`/`RemoteMediator` mới được khóa theo scope B; bắt đầu thu thập ở màn B.
7. Nếu mạng lỗi, B có thể thấy cache **của B** khi được phép; tuyệt đối không quay lại cache A để lấp chỗ trống.

```mermaid
sequenceDiagram
    participant UI as Compose
    participant S as SessionController
    participant P as Paging / ViewModel
    participant DB as Room
    participant API as Server
    UI->>S: Chọn tài khoản B
    S-->>UI: Switching (ẩn nội dung A ngay)
    S->>P: Hủy / kết thúc scope của A
    S->>DB: Cập nhật ranh giới phiên / dọn theo policy
    S->>API: Xác thực / chọn phiên B
    API-->>S: Phiên B hợp lệ
    S-->>UI: Active(B, generation=42)
    UI->>P: Tạo Pager B
    P->>DB: PagingSource WHERE accountId=B
    P->>API: Load trang B bằng credential của B
    API-->>P: Response B
    P->>DB: Chỉ ghi nếu phiên B còn hiện hành
    DB-->>UI: Trang ghi chú của B
```

Không thể hứa hệ điều hành **không bao giờ** hiển thị một frame của A sau khi người dùng bắt đầu chuyển nếu sự kiện và render chưa được đồng bộ theo yêu cầu; nhưng nguyên tắc triển khai là **đưa trạng thái Switching vào nguồn UI trước các bước suspend** và chặn mọi đường vẽ dữ liệu cũ trong trạng thái này.

### Tránh luồng lỗi “đợi B tải xong mới ẩn A”

```kotlin
// Anti-pattern khái niệm:
// UI vẫn giữ danh sách của A trong lúc chờ response B.
val bNotes = repository.loadFirstPage("B")
session.value = SessionState.Active(AccountScope("B", 42L))
```

Nếu `loadFirstPage` mất 10 giây hoặc lỗi, dữ liệu A vẫn hiển thị trong suốt thời gian chuyển. Trong thiết kế có ranh giới riêng tư, UI phải nhận `Switching` ngay từ đầu và thể hiện trạng thái trung tính.

## 7. Schema Room: khóa chính phải bao gồm accountId

Dùng một database hỗ trợ nhiều account có thể hợp lý, nhưng **mọi entity, query và remote key** phải tách theo tài khoản.

```kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"],
    indices = [
        Index(value = ["accountId", "updatedAtMillis"])
    ]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val updatedAtMillis: Long,
    val pendingSync: Boolean
)
```

`noteId` có thể trùng giữa hai account nếu server chỉ cấp ID trong scope của tài khoản. Khóa ghép `(accountId, noteId)` ngăn **row của A ghi đè row của B**.

**Không đặt accountId chỉ trong ViewModel** rồi giữ bảng chung có khóa `noteId`. Truy vấn/dữ liệu cục bộ phải mang ranh giới tài khoản ngay tại nơi lưu.

### DAO chỉ trả row của account đang được yêu cầu

```kotlin
import androidx.paging.PagingSource
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert

@Dao
interface NotesDao {
    @Query(
        "SELECT * FROM notes WHERE accountId = :accountId " +
        "ORDER BY updatedAtMillis DESC, noteId DESC"
    )
    fun pagingSource(
        accountId: String
    ): PagingSource<Int, NoteEntity>

    @Upsert
    suspend fun upsertAll(notes: List<NoteEntity>)

    @Query("DELETE FROM notes WHERE accountId = :accountId")
    suspend fun deleteAccountNotes(accountId: String): Int
}
```

- Query có `WHERE accountId = :accountId` **ngay tại SQL**, không lấy tất cả rồi filter trong Compose.
- Sắp xếp có tie-breaker `noteId` để tránh thứ tự thiếu ổn định khi timestamp bằng nhau.
- `@Upsert` được dùng với đúng khóa ghép; mọi dòng trong một batch phải đã được gắn đúng `accountId`.
- Nếu có bản nháp, ảnh đính kèm, folder, bảng search FTS và bảng liên kết, chúng cũng phải theo cùng chính sách account.
- Với dữ liệu nhạy cảm, cân nhắc phân database/file theo account và chính sách mã hóa theo yêu cầu bảo mật; một DB chung có khóa ghép không thay thế quyền truy cập.

**Cảnh báo:** `@Upsert` toàn bộ entity có thể ghi đè một ghi chú local `pendingSync=true` bằng bản server cũ. Ngoài phân vùng account, repository còn phải áp dụng **version/merge hoặc conditional write** để bảo vệ bản sửa chưa đồng bộ.

## 8. Remote keys: không dùng cursor A cho B

Nếu `RemoteMediator` dùng cursor để tải trang tiếp theo, lưu key theo account và đặc điểm feed:

```kotlin
import androidx.room.Entity

@Entity(
    tableName = "note_remote_keys",
    primaryKeys = ["accountId", "feedKey"]
)
data class NoteRemoteKeyEntity(
    val accountId: String,
    val feedKey: String,       // Ví dụ "all|updated_desc"
    val nextCursor: String?
)
```

DAO:

```kotlin
@Dao
interface RemoteKeysDao {
    @Query(
        "SELECT * FROM note_remote_keys " +
        "WHERE accountId = :accountId AND feedKey = :feedKey"
    )
    suspend fun get(
        accountId: String,
        feedKey: String
    ): NoteRemoteKeyEntity?

    @Upsert
    suspend fun upsert(key: NoteRemoteKeyEntity)

    @Query(
        "DELETE FROM note_remote_keys WHERE accountId = :accountId"
    )
    suspend fun deleteForAccount(accountId: String): Int

    @Query(
        "DELETE FROM note_remote_keys " +
        "WHERE accountId = :accountId AND feedKey = :feedKey"
    )
    suspend fun deleteForFeed(
        accountId: String,
        feedKey: String
    ): Int
}
```

`feedKey` phải đổi khi các yếu tố ảnh hưởng kết quả thay đổi, ví dụ tìm kiếm, lọc archived, folder hoặc sort. Một cursor của `all|updated_desc` không phù hợp với danh sách `archived|updated_desc`, **ngay cả trong cùng account**.

Đừng dùng một biến toàn cục `nextCursor` cho mọi tài khoản. Nếu cursor bị nhầm:

- API B có thể từ chối cursor A.
- Hoặc API trả một trang sai vị trí/logic mà client không nhận biết.
- Trong thiết kế server yếu, cursor có thể chứa thông tin có ý nghĩa về tài khoản trước.

Cursor phải được coi là **opaque**, không tự chỉnh sửa hay ghép với tên tài khoản.

## 9. Tạo Pager mới được khóa theo AccountScope

Repository nên nhận account scope một cách tường minh, không đọc một biến `currentAccountId` có thể thay đổi giữa lần gọi.

```kotlin
import androidx.paging.Pager
import androidx.paging.PagingConfig

class NotesPagingRepository(
    private val db: AppDatabase,
    private val api: NotesApi
) {
    fun pagerFor(
        account: AccountScope
    ): Pager<Int, NoteEntity> = Pager(
        config = PagingConfig(
            pageSize = 30,
            prefetchDistance = 10,
            enablePlaceholders = false
        ),
        remoteMediator = AccountNotesRemoteMediator(
            account = account,
            api = api,
            db = db
        ),
        pagingSourceFactory = {
            db.notesDao().pagingSource(account.accountId)
        }
    )
}
```

Các interface/class `AppDatabase`, `NotesApi` và `AccountNotesRemoteMediator` được định nghĩa theo hệ thống dự án; ví dụ này minh họa **kết nối ranh giới account**. Không phải dự án nào cũng cần RemoteMediator; nếu dữ liệu đã ở Room và không cần tải server, có thể chỉ dùng `pagingSourceFactory`.

Quan trọng:

- `account` là **giá trị bất biến** dành cho một pipeline.
- DAO luôn dùng `account.accountId`, không tham khảo tài khoản đang hiển thị từ biến mutable toàn cục.
- Mediator nhận cùng account scope và phải kiểm tra token/session khi response về.
- Không dùng `Pager` của A cho B chỉ vì đã gọi `refresh()`.
- Nếu phiên A kết thúc, pipeline A cần được hủy/giải phóng theo lifecycle; không giữ collector ngoài phạm vi.

### Tại sao có sessionGeneration trong Pager dù SQL chỉ lọc accountId?

SQL account ID ngăn trộn row A và B. Nhưng **hai lần đăng nhập cùng A** có thể dùng credential, quyền truy cập và policy cache khác nhau. `sessionGeneration` giúp nhận ra response của phiên A cũ **không còn được phép ghi/hiển thị**, ngay cả khi ID tài khoản giống nhau.

## 10. cachedIn(viewModelScope): đúng chỗ, sai scope sẽ giữ trang cũ

`cachedIn` thường dùng:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import androidx.paging.PagingData
import androidx.paging.cachedIn
import kotlinx.coroutines.flow.Flow

class AccountNotesViewModel(
    private val account: AccountScope,
    private val repository: NotesPagingRepository
) : ViewModel() {
    val notes: Flow<PagingData<NoteEntity>> =
        repository.pagerFor(account)
            .flow
            .cachedIn(viewModelScope)
}
```

**Mẫu này an toàn về danh tính khi ViewModel thật sự được tạo mới cho từng AccountScope và bị clear khi scope đó kết thúc.** `cachedIn(viewModelScope)` cho phép nhiều collector/recomposition thuộc **một phiên** tái sử dụng các trang, chẳng hạn khi xoay màn hình.

Không dùng một `AccountNotesViewModel` Activity-scoped cho tất cả account rồi thay `accountId` trong field nhưng giữ nguyên `notes` đã được `cachedIn` từ A.

### Hai lỗi dễ mắc

**Lỗi 1 — Chỉ sửa token HTTP, giữ Pager cũ:**

```kotlin
// Sai về thiết kế:
// Pager ban đầu đã được tạo với account A.
val notes = repository.pagerFor(accountA)
    .flow
    .cachedIn(viewModelScope)

// Sau đó auth client chuyển token sang B,
// nhưng notes vẫn là luồng của A.
```

**Lỗi 2 — Tạo ViewModel bằng key mới nhưng không dọn owner cũ:**

Một `viewModel(key = "notes:B")` có thể tạo instance B, nhưng ViewModel A vẫn nằm trong **ViewModelStore** của cùng Activity cho đến khi owner thực sự được clear. `key(...)` của Compose chỉ thay **composition/remember state**, **không tự xóa các ViewModel trong Activity ViewModelStore**.

**Thiết kế khuyến nghị:** tạo owner/Navigation graph dành cho phiên đăng nhập; khi đổi account, loại entry/graph của phiên cũ khỏi back stack để ViewModel và `viewModelScope` liên quan được clear. Nếu cố ý dùng một owner dài hạn, cần quản lý rõ coroutine/job/cache theo mỗi account và cơ chế ngắt chủ động, không trông chờ Compose `key` làm dọn sạch mọi thứ.

## 11. Flow thay đổi theo session: dùng flatMapLatest và trạng thái trống

Nếu chọn giữ một ViewModel điều phối phiên, có thể dùng `flatMapLatest` để hủy collection cũ khi session đổi. Dưới đây là **mẫu stream không có `cachedIn`**, tập trung vào ranh giới thay đổi account.

```kotlin
import androidx.paging.PagingData
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf

@OptIn(ExperimentalCoroutinesApi::class)
fun pagingForCurrentSession(
    sessions: Flow<SessionState>,
    repository: NotesPagingRepository
): Flow<PagingData<NoteEntity>> =
    sessions.flatMapLatest { session ->
        when (session) {
            is SessionState.Active ->
                repository.pagerFor(session.scope).flow

            SessionState.Switching,
            SessionState.SignedOut ->
                flowOf(PagingData.empty())
        }
    }
```

Lợi ích: khi session chuyển từ A → Switching, `flatMapLatest` ngừng thu thập luồng A và phát dữ liệu trống. Khi B trở thành Active, một Pager mới được tạo cho B.

**Nhưng chỉ pipeline này chưa đủ cho ranh giới hiển thị.** Flow là bất đồng bộ: Compose có thể giữ thế hệ `PagingData` A đã nhận trước đó cho đến khi giá trị mới được thu thập. Phải có **UI gate theo session** để ẩn nội dung A ngay trong trạng thái Switching.

Nếu thêm `cachedIn` vào cuối một luồng toàn session, cần hiểu scope: `cachedIn(viewModelScope)` cache theo lifetime **ViewModel điều phối chung**, có thể dài hơn một phiên. Đối với dữ liệu cá nhân, đơn giản và dễ kiểm soát hơn là **cache trong ViewModel được scope theo phiên** hoặc quản lý lifecycle/cache riêng rất rõ ràng.

## 12. Compose: chặn hiển thị trong Switching/SignedOut

Ta tạo một lớp host dựa vào `SessionState`; **không dựng danh sách** khi chưa có phiên Active.

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.key

@Composable
fun AccountNotesHost(
    session: SessionState,
    renderAccountNotes: @Composable (AccountScope) -> Unit
) {
    when (session) {
        SessionState.Switching -> {
            NeutralScreen(message = "Đang chuyển tài khoản…")
        }
        SessionState.SignedOut -> {
            SignedOutScreen()
        }
        is SessionState.Active -> {
            key(
                session.scope.accountId,
                session.scope.sessionGeneration
            ) {
                renderAccountNotes(session.scope)
            }
        }
    }
}
```

`NeutralScreen` và `SignedOutScreen` là composable do ứng dụng triển khai. Code thể hiện **điểm chặn vẽ nội dung nhạy cảm**.

`renderAccountNotes(scope)` phải cung cấp **ViewModel/Pager gắn với đúng scope đó**, ví dụ qua Navigation graph dành riêng cho phiên. Không sử dụng lại cùng `AccountNotesViewModel` của A khi callback đã được gọi với B.

Khi đang Active:

```kotlin
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.paging.LoadState
import androidx.paging.compose.collectAsLazyPagingItems
import androidx.paging.compose.itemKey

@Composable
fun AccountNotesList(
    account: AccountScope,
    viewModel: AccountNotesViewModel
) {
    // Caller bảo đảm ViewModel được tạo cho đúng account.
    val notes = viewModel.notes.collectAsLazyPagingItems()

    LazyColumn {
        items(
            count = notes.itemCount,
            key = notes.itemKey { row ->
                row.accountId + ":" + row.noteId
            }
        ) { index ->
            val row = notes[index]
            if (row != null && row.accountId == account.accountId) {
                Text(row.title)
            }
        }
    }

    // Sản phẩm cần UI Loading/Error/Retry đầy đủ.
    if (notes.loadState.refresh is LoadState.Error) {
        Text("Chưa tải được danh sách.")
    }
}
```

Lệnh `items(count=...)` ở đây là hàm trong `LazyListScope`, không cần import overload `items` dành cho danh sách Kotlin. `collectAsLazyPagingItems` yêu cầu dependency `paging-compose` tương thích với Paging 3.

**Lưu ý:** phép kiểm tra `row.accountId == account.accountId` là **lớp phòng vệ bổ sung**, không thay thế SQL query, phân quyền server hay UI gate. Nếu vẫn dựng toàn bộ `LazyPagingItems` của A bên trong host B, người dùng có thể nhìn thấy số item, scroll state hoặc trạng thái tải sai dù mỗi row bị bỏ qua. Vì vậy phải tạo **đúng ViewModel/Pager** cho phiên hiện tại ngay từ đầu.

## 13. Reset scroll state, selection và remember khi đổi account

Giả sử danh sách A ở vị trí cuộn 300, B chỉ có 10 ghi chú. Nếu `LazyListState` được dùng chung cho cả hai, người dùng chuyển sang B và thấy màn trống ở vị trí cao vượt quá dữ liệu mới.

Các trạng thái cần đi theo **account key**:

- `LazyListState` / vị trí cuộn.
- Ghi chú đang chọn `selectedNoteId`.
- Bộ lọc, folder, query hoặc cursor.
- Những dialog/action đang mở, ví dụ “Xóa ghi chú A”.
- Các đề xuất/tìm kiếm gần đây nếu riêng tư theo tài khoản.

Một cách đặt UI local state theo scope:

```kotlin
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.key

@Composable
fun SessionNotesContent(
    account: AccountScope,
    render: @Composable (androidx.compose.foundation.lazy.LazyListState) -> Unit
) {
    key(account.accountId, account.sessionGeneration) {
        val listState = rememberLazyListState()
        render(listState)
    }
}
```

Với các trạng thái quan trọng, có thể lưu chúng **phân vùng theo account ID** trong DataStore/Room sau khi cân nhắc riêng tư, rồi khôi phục **chỉ sau khi xác thực account**. Đừng lưu `selectedNoteId` không kèm account và dùng nó trong màn B.

**Cẩn thận với `rememberSaveable`:** nếu trạng thái được khôi phục từ saved instance state mà không gắn session key, UI có thể lấy lại scroll/selection cũ. `key` giúp tạo cấu trúc composition mới, nhưng ở cấu hình navigation phức tạp còn phải điều chỉnh saved state owner và chính sách khôi phục để không trộn tài khoản.

## 14. RemoteMediator: request cũ trả muộn vẫn phải bị chặn

Giả sử khi ở A, `RemoteMediator` gửi GET trang 9 rồi người dùng chuyển B. Request A có thể:

1. Bị hủy thành công.
2. Đã đến server, server vẫn xử lý rồi client bỏ kết quả.
3. Hoàn tất ngay trước/sau khi chuyển phiên.
4. Bị adapter/SDK legacy giữ callback dù coroutine đã hủy.

**Không chỉ dựa vào cancellation.** Repository/Mediator cần biết request thuộc `AccountScope("A", 41)` và **không được ghi response đó sau khi phiên 41 không còn được cho phép**.

```mermaid
flowchart TD
    A["Response mạng cho A/gen41"] --> B["Chuẩn bị transaction Room"]
    B --> C{"DB session gate còn A/gen41?"}
    C -->|Có| D["Upsert vào phân vùng A theo version"]
    C -->|Không| E["Bỏ kết quả, không mutate DB"]
    D --> F["Room PagingSource A invalidate/refresh khi phù hợp"]
    E --> G["Không phát nội dung A trong UI B"]
```

Một **session gate** được kiểm tra cùng transaction ghi DB có thể tạo ranh giới nhất quán hơn việc đọc `sessionFlow.value` ngoài transaction rồi ghi sau đó.

### Lưu session gate vào Room

Ví dụ bảng một dòng mô tả phiên được quyền nhận kết quả mạng:

```kotlin
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "active_session_gate")
data class ActiveSessionGateEntity(
    @PrimaryKey val singletonId: Int = 0,
    val accountId: String?,
    val sessionGeneration: Long
)
```

DAO đọc/cập nhật gate:

```kotlin
@Dao
interface SessionGateDao {
    @Query(
        "SELECT COUNT(*) FROM active_session_gate " +
        "WHERE singletonId = 0 AND accountId = :accountId " +
        "AND sessionGeneration = :generation"
    )
    suspend fun isCurrent(
        accountId: String,
        generation: Long
    ): Int

    @Upsert
    suspend fun upsert(gate: ActiveSessionGateEntity)
}
```

Đây là **một thiết kế có chủ đích** khi cần dọn cache và chặn response qua nhiều coroutine. Gate phải được cập nhật đồng bộ với sự kiện đổi phiên và không được dùng như cơ chế xác thực server. Một hệ thống nhiều process hoặc một database cho nhiều profile cần xem xét thêm quyền sở hữu/scope riêng.

## 15. Transaction để đóng phiên cũ và xóa cache theo chính sách

Giả sử logout A có chính sách xóa cache của A. Cần cập nhật gate và xóa dữ liệu có liên quan trong **cùng transaction SQLite**.

```kotlin
import androidx.room.withTransaction

suspend fun closeAccountAndClearCache(
    database: AppDatabase,
    oldAccountId: String,
    nextGeneration: Long
) {
    database.withTransaction {
        // Không cho response của phiên cũ ghi thêm.
        database.sessionGateDao().upsert(
            ActiveSessionGateEntity(
                accountId = null,
                sessionGeneration = nextGeneration
            )
        )

        database.remoteKeysDao()
            .deleteForAccount(oldAccountId)

        database.notesDao()
            .deleteAccountNotes(oldAccountId)

        // Dọn thêm các bảng liên quan nếu chính sách yêu cầu:
        // draft/outbox/search membership/attachment metadata...
    }
}
```

Nếu một response A **ghi trước** transaction logout, thao tác logout sau sẽ xóa dữ liệu đó. Nếu transaction logout **ghi trước**, response A tới sau kiểm tra gate sai và phải bỏ qua. Đây là ưu điểm của việc so sánh session gate **ngay bên trong transaction ghi response**.

**Giới hạn quan trọng:**

- Mẫu trên chưa xóa ảnh/tệp cache ngoài Room; dọn chúng theo quy trình an toàn riêng và cân nhắc khả năng thất bại giữa các hệ thống.
- Không xóa dữ liệu offline **chưa đồng bộ** khi logout mà không có chính sách xử lý rõ ràng. Người dùng có thể mất ghi chú chưa gửi server. Cần hỏi/xác nhận/giữ trong kho riêng theo bảo mật sản phẩm trước khi dọn.
- Session gate ở Room không thay thế việc hủy HTTP, WorkManager, thu hồi token hay lọc UI.
- Không gọi network API trong `withTransaction`: tải response trước, rồi kiểm tra gate và ghi ngắn gọn.
- Đối với **đổi tài khoản nhưng giữ cache A**, có thể chỉ cập nhật gate/phiên và **không** gọi xóa A; dữ liệu A vẫn phải bị cách ly và không hiển thị trong phiên B.

## 16. Ví dụ RemoteMediator: chặn write khi phiên hết hạn

Một skeleton tập trung vào bước kiểm tra gate. Giả định server phân trang bằng cursor; `RemoteKeysDao` quản lý `nextCursor` cho account/feed.

```kotlin
import androidx.paging.ExperimentalPagingApi
import androidx.paging.LoadType
import androidx.paging.PagingState
import androidx.paging.RemoteMediator
import androidx.room.withTransaction
import kotlinx.coroutines.CancellationException
import java.io.IOException

@OptIn(ExperimentalPagingApi::class)
class AccountNotesRemoteMediator(
    private val account: AccountScope,
    private val api: NotesApi,
    private val db: AppDatabase
) : RemoteMediator<Int, NoteEntity>() {

    private val feedKey = "all|updated_desc"

    override suspend fun initialize(): InitializeAction =
        InitializeAction.LAUNCH_INITIAL_REFRESH

    override suspend fun load(
        loadType: LoadType,
        state: PagingState<Int, NoteEntity>
    ): MediatorResult {
        if (loadType == LoadType.PREPEND) {
            return MediatorResult.Success(
                endOfPaginationReached = true
            )
        }

        return try {
            val cursor = if (loadType == LoadType.REFRESH) {
                null
            } else {
                db.remoteKeysDao().get(
                    account.accountId, feedKey
                )?.nextCursor
            }

            if (loadType == LoadType.APPEND && cursor == null) {
                return MediatorResult.Success(
                    endOfPaginationReached = true
                )
            }

            // API phải dùng credential phù hợp với phiên này.
            val response = api.fetchNotesPage(
                account = account,
                cursor = cursor,
                limit = state.config.pageSize
            )

            val accepted = db.withTransaction {
                val isActive = db.sessionGateDao().isCurrent(
                    account.accountId,
                    account.sessionGeneration
                ) > 0

                if (!isActive) {
                    false
                } else {
                    if (loadType == LoadType.REFRESH) {
                        db.remoteKeysDao().deleteForFeed(
                            account.accountId, feedKey
                        )
                    }

                    // Map mọi row về đúng account.
                    // Hàm này phải bảo vệ local pending edits/version.
                    db.notesDao().upsertAll(
                        response.items.map { item ->
                            NoteEntity(
                                accountId = account.accountId,
                                noteId = item.id,
                                title = item.title,
                                updatedAtMillis = item.updatedAtMillis,
                                pendingSync = false
                            )
                        }
                    )

                    db.remoteKeysDao().upsert(
                        NoteRemoteKeyEntity(
                            accountId = account.accountId,
                            feedKey = feedKey,
                            nextCursor = response.nextCursor
                        )
                    )
                    true
                }
            }

            MediatorResult.Success(
                endOfPaginationReached =
                    !accepted || response.nextCursor == null
            )
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (failure: IOException) {
            MediatorResult.Error(failure)
        }
    }
}
```

### Cách đọc skeleton

- `account` bất biến; response được gắn rõ AccountScope nguồn.
- `PREPEND` kết thúc vì API ví dụ chỉ tải theo thứ tự mới → cũ.
- `APPEND` dùng cursor theo account + feed. Cursor null nghĩa hết trang **trong quy ước của ví dụ**.
- `LAUNCH_INITIAL_REFRESH` yêu cầu refresh khi mediator khởi tạo; không tự bảo đảm dữ liệu cache cũ ẩn ngay — UI gate vẫn cần.
- Network chạy **ngoài transaction**, sau đó gate được kiểm tra **bên trong transaction** trước mọi ghi.
- Nếu gate không khớp, bỏ response; nó không được ghi lại A sau logout/switch.
- `CancellationException` phải được ném lại; không biến việc hủy bình thường thành lỗi tải.

### Những phần bắt buộc bổ sung trong ứng dụng thực

Đây là **mã minh họa ranh giới phiên**, không phải giải pháp RemoteMediator production trọn vẹn:

1. Skeleton dùng gate do `SessionGateDao` đọc **bên trong transaction**. Trong implementation thật, có thể bổ sung bộ điều phối phiên riêng để hủy request cũ trước khi gửi, nhưng không được thay kiểm tra gate bên trong transaction bằng một lần kiểm tra RAM trước HTTP.
2. `NotesApi.fetchNotesPage` và `AppDatabase` cần triển khai thực, bao gồm xác thực, quyền server, lớp trả response và DAO.
3. `@Upsert` đơn giản có thể ghi đè nội dung local `pendingSync`. Hãy dùng merge/version policy để giữ bản sửa chưa đồng bộ.
4. Khi REFRESH, chỉ reset cursor chưa đủ để xóa những row không còn trên server. Cần reconciliation/feed membership/tombstone hoặc chính sách snapshot để tránh hiển thị ghi chú đã bị xóa.
5. Phân trang khi dữ liệu thay đổi cần quy tắc cursor ổn định và xử lý mất trang/trùng ID.
6. `RemoteMediator` có thể được gọi lại nhiều lần; không lưu state của account A trong singleton mediator dùng cho B.
7. Với nhiều feed/filter khác nhau, cần remote key và membership theo `accountId + feedKey`, không dùng cursor chung.

## 17. Tại sao guard ở ViewModel chưa đủ?

Ví dụ một response mạng A hoàn tất muộn. ViewModel B đã kiểm tra `if (result.accountId == currentAccountId)` và bỏ qua UI update. Tuy nhiên repository lại đã thực hiện:

```kotlin
// Sai: ghi cache chung trước khi UI kiểm tra session.
db.notesDao().upsertAll(response.items)
```

Nếu entity thiếu `accountId`, hoặc code gắn account bằng `currentAccountId` sau khi chuyển sang B, có thể có hai lỗi:

- Dữ liệu A được **gắn nhầm tài khoản B**, làm lộ ghi chú A trong Room query của B.
- Dữ liệu A lại xuất hiện trong cache sau khi quy trình logout A đã xóa xong.

Quy tắc phòng vệ theo tầng:

1. Request đóng băng **account scope** lúc được tạo.
2. Server xác thực request theo token/credential tương ứng.
3. Repository không “đổi chủ” response dựa vào `currentAccount` mutable sau HTTP.
4. Trước khi ghi, kiểm tra session generation/authorization phù hợp.
5. Ghi cùng transaction với session gate khi cần chống race logout.
6. Room entity/remote keys luôn có account ID, UI chỉ nhận pipeline của phiên mới.

**Không dùng một token toàn cục thay đổi được** mà mặc nhiên tin rằng mọi request đang bay sẽ được gửi bằng credential của đúng phiên. HTTP interceptor và auth provider cần có chính sách rõ ràng cho các request sinh trước/sau thời điểm switch.

## 18. Tìm kiếm, filter và danh sách con cũng phải đổi cache key

Ngay trong tài khoản B, những danh sách sau có thể khác nhau:

- Tất cả ghi chú.
- Ghi chú đã lưu trữ.
- Ghi chú trong folder `work`.
- Ghi chú trùng từ khóa `Kotlin`.
- Danh sách sắp xếp theo `updatedAt` hoặc `title`.

Một khóa danh sách đầy đủ:

```kotlin
data class NotesFeedKey(
    val account: AccountScope,
    val folderId: String?,
    val archived: Boolean?,
    val query: String,
    val sort: String
)
```

Tạo Pager dựa trên một `NotesFeedKey` bất biến; đổi bất cứ trường nào phải dẫn đến **source/generation tương ứng**. Có thể dùng `flatMapLatest` trên Flow key để ngừng collection cũ, kèm gate UI/selection.

**Đừng** dùng một cache membership cho “danh sách hiện hành” rồi tùy ý thay query mà vẫn giữ các row đã lấy từ filter trước. Với RemoteMediator có cursor, cần phân vùng remote keys và membership theo feed; một bảng entity canonical có thể dùng chung nhưng lựa chọn row thành viên của feed là trạng thái riêng.

Thứ tự xử lý khi vừa đổi account vừa đổi filter:

1. Khóa toàn session với `AccountScope`.
2. Cấp `feedGeneration` hoặc khóa filter mới trong session.
3. Ngắt Pager/collector cũ và reset UI list/scroll theo key.
4. Chỉ chấp nhận page có **cả account và feed** khớp.
5. Không append trang 3 của feed A vào trang 1 của feed B.

## 19. Offline-first: giữ cache B được phép xem, không dùng A làm fallback

Nếu người dùng chuyển sang B khi **không có mạng**, có các tình huống:

| Trạng thái | Cách xử lý an toàn |
|---|---|
| B đã có phiên được xác thực hợp lệ và có cache B được phép dùng offline. | Hiển thị dữ liệu **B** từ Room, đánh dấu chưa cập nhật server. |
| B chưa từng đăng nhập/không có cách xác thực offline. | Không hiển thị dữ liệu của tài khoản khác; yêu cầu đăng nhập/kết nối phù hợp. |
| B có cache nhưng phiên/quyền đã bị thu hồi theo policy. | Chặn truy cập nếu policy yêu cầu xác thực lại, dù DB còn row B. |
| A có nhiều ghi chú local pendingSync. | Không xóa ngay không thông báo; cần chính sách chuyển tài khoản khi còn dữ liệu chưa đồng bộ. |
| Mạng trở lại khi B đang hoạt động. | Worker/Mediator của B đồng bộ B; kết quả A cũ không được ghi vào phiên B. |

Room là **nguồn sự thật cho UI offline-first**, nhưng chỉ trong phạm vi **dữ liệu được phép truy cập**. Không dùng `if (roomB.isEmpty()) show(roomA)` để che màn trống — đó là lỗi quyền riêng tư.

### Với ghi chú pendingSync của A

Logout có thể đòi hỏi xóa mọi dữ liệu nhạy cảm ngay, nhưng A còn bản sửa offline chưa gửi lên server. Phải quyết định ở tầng sản phẩm:

- Chặn logout tạm thời và giải thích còn thay đổi chưa đồng bộ.
- Cho logout nhưng lưu pending trong kho tách biệt được bảo vệ để đồng bộ khi A đăng nhập lại.
- Cho người dùng xuất bản sao hoặc chấp nhận bỏ thay đổi với cảnh báo rõ.

Không thể vừa xóa mọi dữ liệu A ngay vừa hứa vẫn tự đồng bộ những sửa đổi A chưa gửi nếu không có nơi lưu bền vững khác.

## 20. WorkManager: nhiệm vụ sync không được đổi chủ theo currentAccount

WorkManager xử lý việc bền vững như đẩy bản ghi `pendingSync` lên server. Khi account switch:

- WorkRequest của A có thể đã được enqueue và sẽ chạy lại sau khi app khởi động.
- Worker không nên đọc **current account B** rồi lấy pending rows của A và gửi bằng token B.
- WorkRequest phải có **account identity/generation hoặc một nhiệm vụ có owner rõ**, đồng thời xác thực quyền trước khi thực hiện.
- Có thể hủy các work riêng của A bằng unique work name/tag, **nhưng cancel không thu hồi HTTP đã hoàn tất và không thay thế database gate**.
- Sau logout, cần policy rõ: hủy hẳn, giữ chờ login lại, hay giải quyết trước logout.

Ví dụ đặt tên work theo tài khoản (chỉ mang khóa không bí mật vào tag/work name):

```kotlin
fun syncWorkName(accountId: String): String =
    "sync_notes_" + accountId

// Lúc enqueue: dùng WorkManager.enqueueUniqueWork(...)
// với ExistingWorkPolicy phù hợp; không enqueue mỗi lần
// Compose recompose hoặc mỗi khi phân trang một item.
```

Ví dụ không đưa raw access token vào `Data` của WorkRequest. Worker nên lấy credential bằng cơ chế an toàn khi chạy; nếu tài khoản đã đăng xuất thì **không dùng credential mới của B** cho request A.

**Không nhầm Paging với sync:** `RemoteMediator` tải danh sách xuống Room khi phân trang; WorkManager gửi thay đổi ngoại tuyến bền vững. Hai đường có thể cập nhật cùng bảng, nên cần version/transaction và phân vùng account ở cả hai.

## 21. Logout và xóa dữ liệu: đâu là hành động bảo mật?

Chuyển tài khoản **có thể không** đồng nghĩa xóa mọi file của A. Nhưng logout theo chính sách riêng tư có thể yêu cầu:

- Thu hồi/loại bỏ credential A khỏi thiết bị.
- Chuyển UI về trạng thái SignedOut hoặc Switching để ẩn nội dung ngay.
- Hủy coroutine, Paging collection và các work không còn quyền.
- Xóa note/draft/outbox/remote keys của A trong Room hoặc khóa truy cập bằng cơ chế phân vùng.
- Dọn cache ảnh/tệp local nhạy cảm được gắn với A, tránh chỉ xóa database nhưng để thumbnail lại.
- Xóa/chặn selection, history và dữ liệu nhạy cảm trong trạng thái saved UI.
- Bảo đảm màn chi tiết mở từ **deep link/notification** luôn kiểm tra quyền lại trước khi đọc DB.
- Kiểm tra thông báo/widget/app shortcut không hiển thị nội dung A sau logout nếu sản phẩm coi chúng nhạy cảm.

**Không lưu nội dung riêng tư dưới một cache key không có account**. Nếu dùng image loader, cache key nên phân biệt owner và tài nguyên/version; việc giữ bytes trên đĩa sau logout phải tuân thủ chính sách dữ liệu.

### Dọn bộ nhớ không phải thu hồi quyền

`cachedIn`/Pager có thể giữ trang trong RAM đến khi scope kết thúc, nhưng quyền truy cập thực tế phải được chặn ở UI/repository/credential. Không dựa vào “hy vọng GC thu hồi object A” để bảo vệ dữ liệu trong phiên B.

## 22. Process death và khôi phục phiên: không khôi phục trang của account sai

Sau process death:

1. Những instance ViewModel/PagingData trong RAM cũ biến mất.
2. Android có thể khôi phục Activity/back stack/saved state ở mức cho phép.
3. Room có thể còn các rows account A và B.
4. Auth/session manager phải xác định **account nào hiện được phép truy cập**.
5. Chỉ sau khi xác nhận session hiện hành, tạo Pager theo `AccountScope` tương ứng.
6. Restore scroll/selection cần kiểm tra owner key, tránh dùng trạng thái của A trong UI B.
7. Nếu không có session, hiển thị SignedOut, **không hiển thị cache gần nhất** chỉ vì Room đã lưu dữ liệu.

`SavedStateHandle` có thể giữ account ID hoặc route nhỏ, nhưng **không nên coi saved accountId là bằng chứng đã xác thực**. Một deep link `notes/note_42` cũng phải được ràng buộc với user/session hiện hành và kiểm tra quyền.

**Đừng dùng `Room database còn dữ liệu` làm điều kiện hiển thị** nếu auth chưa sẵn sàng. Khi khởi động, nên có trạng thái `RestoringSession/CheckingAccess` hoặc dùng `Switching` trung tính cho đến khi identity được quyết định.

## 23. Kiểm thử DAO: B không thấy note A

Một test Room in-memory có thể xác minh SQL partition mà không cần network. Ví dụ giả định test đã tạo database và lấy `dao`:

```kotlin
import androidx.paging.PagingSource
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

@Test
fun accountBSourceNeverReturnsAccountANotes() = runTest {
    dao.upsertAll(
        listOf(
            NoteEntity("A", "1", "Ghi chú A", 100L, false),
            NoteEntity("B", "1", "Ghi chú B", 200L, false),
            NoteEntity("A", "2", "A khác", 300L, false)
        )
    )

    val source = dao.pagingSource("B")
    val page = source.load(
        PagingSource.LoadParams.Refresh(
            key = null,
            loadSize = 30,
            placeholdersEnabled = false
        )
    )
    val data = (
        page as PagingSource.LoadResult.Page<Int, NoteEntity>
    ).data

    assertEquals(1, data.size)
    assertEquals("B", data.single().accountId)
    assertEquals("Ghi chú B", data.single().title)
}
```

Cần imports JUnit, `kotlinx.coroutines.test.runTest` và cấu hình Room in-memory/Android test tương ứng. Đây là **fragment test**, không phải class độc lập hoàn chỉnh. Ý quan trọng là test phải dùng **Room query thật**, không chỉ filter một `List` giả.

### Test migration từ bảng chưa phân vùng

Khi ứng dụng trước đây chỉ hỗ trợ một account, bảng `notes` có thể chưa có `accountId`. Nâng cấp schema cần chiến lược data migration riêng:

- Xác định account cũ đã sở hữu dữ liệu từ metadata đáng tin.
- Nếu không thể biết chắc owner của mỗi row, **không gán tùy tiện tất cả cho account hiện đăng nhập**.
- Với dữ liệu chưa đồng bộ, cần bảo toàn/đối soát trước khi xóa hoặc đổi khóa.
- Kiểm thử nâng cấp database thực bằng migration test riêng, không dùng `fallbackToDestructiveMigration` để “sửa” vấn đề mà không xem xét mất dữ liệu.

Đổi schema/khóa chính Room là bài toán **Room migration**, độc lập với việc `PagingData.refresh()`.

## 24. Test đổi tài khoản với response đến muộn

Mục tiêu test: request của A trả về **sau** khi B đã active, nhưng không làm xuất hiện nội dung A và không tái tạo cache A sau quy trình logout.

```mermaid
sequenceDiagram
    participant Test as Test runner
    participant S as Session
    participant API as Fake API
    participant DB as In-memory Room
    participant UI as Compose
    Test->>S: Active(A, 41)
    Test->>API: Gửi request trang A (giữ response)
    Test->>S: Switching
    S-->>UI: UI trung tính, không hiển thị A
    Test->>DB: Transaction gate=null, xóa A
    Test->>S: Active(B, 42)
    Test->>API: Gửi request trang B
    API-->>DB: Response B -> gate B/42 -> ghi B
    API-->>DB: Response A trả muộn -> gate khác -> BỎ
    DB-->>UI: Chỉ danh sách B
```

### Gợi ý fake network có điều khiển

```kotlin
import kotlinx.coroutines.CompletableDeferred

class ControlledNotesApi {
    private val responses =
        mutableMapOf<String, CompletableDeferred<NetworkPage>>()

    fun hold(accountId: String) {
        responses[accountId] = CompletableDeferred()
    }

    suspend fun fetch(accountId: String): NetworkPage =
        responses.getValue(accountId).await()

    fun complete(accountId: String, page: NetworkPage) {
        responses.getValue(accountId).complete(page)
    }
}
```

`NetworkPage` là dữ liệu minh họa, gồm `items` và `nextCursor`; cấu trúc fake trong một test thực tế cần phù hợp đúng interface `NotesApi`. Fake dùng `await()` là cancellable, nên để test **late callback không hợp tác** cần một cách kiểm soát riêng hoặc gọi trực tiếp phần transaction guard với scope A cũ sau khi chuyển phiên, thay vì chỉ kiểm tra coroutine đã bị cancel.

### Assertions nên có

1. Khi bắt đầu Switching, **không còn row A nào hiển thị**.
2. Trang B được render đúng, chỉ có `accountId == "B"`.
3. Late response A không tạo lại rows A sau khi cache A bị xóa.
4. B không có row mang nội dung/ID từ A.
5. Remote keys B không chứa cursor A.
6. `PagingSource` A bị thay/collector cũ dừng; source B được tạo.
7. Scroll/selection của A không xuất hiện ở B.
8. Cùng account A nhưng generation 43 không được nhận response generation 41.
9. Các bản local pendingSync được xử lý theo chính sách logout, không mất âm thầm.

**Không chấp nhận test chỉ kiểm tra accountId trên một item render cuối**; cần kiểm tra UI ngay ở **khoảng Switching** và trạng thái DB sau late response.

## 25. Test PagingData/LazyPagingItems và load states

Trong test Paging 3, có thể dùng `paging-testing` để biến Flow PagingData thành snapshot cho assertion, hoặc dùng `PagingSource.load` trên DAO thật.

Ví dụ ý tưởng với `asSnapshot()` (khi dự án có dependency `androidx.paging:paging-testing` và phiên bản hỗ trợ):

```kotlin
import androidx.paging.testing.asSnapshot

@Test
fun pagerForBContainsOnlyB() = runTest {
    dao.upsertAll(
        listOf(
            NoteEntity("A", "42", "A only", 5L, false),
            NoteEntity("B", "42", "B only", 6L, false)
        )
    )

    // Trong test offline, có thể dùng Pager không có mediator
    // để kiểm tra riêng PagingSource của Room.
    val snapshot = Pager(
        config = PagingConfig(pageSize = 20),
        pagingSourceFactory = { dao.pagingSource("B") }
    ).flow.asSnapshot()

    assertEquals(1, snapshot.size)
    assertEquals("B", snapshot.single().accountId)
}
```

Đoạn code giả định có imports `Pager/PagingConfig`, JUnit, runTest và DB in-memory đã khởi tạo. Không chạy `RemoteMediator` thật khi mục tiêu chỉ là kiểm tra SQL account isolation.

### UI test Compose nên quan sát những trạng thái gì?

| Thao tác | Kết quả cần xác nhận |
|---|---|
| Đang cuộn A → chạm chuyển B | UI vào màn trung tính trước khi B sẵn sàng; không tiếp tục hiện A. |
| B có cache hợp lệ | Chỉ render nội dung B từ Room, có nhãn offline/stale nếu cần. |
| B tải trang đầu lỗi | `loadState.refresh` cho biết Error; không fallback sang A. |
| B tải trang 2 lỗi | Giữ các item B đã có, có Retry cho lỗi append. |
| B tải xong nhiều page | Không trộn remote keys/rows của A. |
| Logout rồi Back | Không quay lại màn chi tiết A còn quyền đọc. |
| Mở notification A sau logout | Yêu cầu đăng nhập/xác thực, không đọc nội dung A. |
| B cũng có note ID “42” | Hiển thị note của B, không nhầm note A. |
| Nhấn Refresh ở B | Chỉ refresh Pager B, không kích hoạt lại A. |
| Process death trong lúc switch | Khôi phục session hợp lệ trước khi mở danh sách. |

Có thể kiểm tra bằng Compose UI test, Room in-memory + fake API và integration test với server mock. Những bài kiểm thử cần kết hợp: chỉ một fake repository không chứng minh SQL đã được filter; chỉ SQL test không chứng minh Compose đã che nội dung lúc chuyển account.

## 26. Xử lý LoadState theo đúng tài khoản

`LazyPagingItems.loadState` cung cấp các trạng thái `refresh`, `append`, `prepend`. Khi account switch, UX phải phân biệt:

- **Switching:** chưa được hiển thị bất kỳ trang A nào, bất kể load state cũ là gì.
- **Active B + Loading refresh:** có thể hiện progress của B hoặc dữ liệu cache B hợp lệ, theo chính sách.
- **Active B + Error refresh:** hiện lỗi của B; không gọi lại Pager A làm fallback.
- **Active B + Error append:** giữ các trang B đã tải, cho người dùng thử lại trang lỗi.
- **SignedOut:** yêu cầu đăng nhập; không hiện `LazyColumn` nhạy cảm.

Một mẫu trạng thái:

```kotlin
sealed interface AccountListScreenState {
    data object NoSession : AccountListScreenState
    data object Switching : AccountListScreenState
    data class Ready(
        val scope: AccountScope
    ) : AccountListScreenState
}
```

Nếu UI dùng `LoadState.Error` của lần A để hiện lỗi trong B, đó cũng là **stale state** dù không lộ row. Hãy đảm bảo owner và thế hệ collection thay đổi cùng session; không chỉ ẩn label mà vẫn cho Retry của A chạy.

## 27. Hiệu năng và chiến lược bộ nhớ sau chuyển tài khoản

Mục tiêu không phải “xóa mọi cache mọi lúc”. Cần cân bằng:

- **Giữ cache khi cuộn trong cùng một session:** `cachedIn` giúp tránh fetch lặp khi xoay màn hình hoặc collector thay đổi.
- **Giải phóng cache khi session kết thúc:** kết thúc owner/ViewModel scope đúng lúc; không giữ Flow/PagingData A trong singleton không kiểm soát.
- **Giữ Room per account nếu có quyền offline:** giảm tải lại, nhưng cần phân vùng và kiểm soát đăng nhập.
- **Xóa cache khi logout theo policy:** ưu tiên riêng tư hơn tốc độ, nhưng cần xử lý offline pending và tài liệu liên quan.
- **Remote keys nhỏ nhưng nhạy cảm về ngữ nghĩa:** không tái sử dụng cursor sai owner/feed.
- **Không tạo Pager mỗi recomposition:** repository tạo Pager theo immutable AccountScope/FeedKey trong ViewModel hoặc pipeline Flow được điều phối, không trong thân composable.

Các số đo nên thu thập:

| Tín hiệu | Câu hỏi cần trả lời |
|---|---|
| Số request sau khi switching | Còn request A nào chạy không? Nếu có, response có bị chặn ghi không? |
| Memory retained của ViewModel/PagingData A | Scope cũ đã clear/không còn collector không? |
| Số row Room theo account | Có row từ A tái xuất hiện sau policy xóa không? |
| Remote key theo account+feed | Có cursor bị lẫn không? |
| Thời gian từ tap Switch đến UI trung tính | Có khoảng rò nội dung A đáng chú ý không? |
| Tỷ lệ cache hit đúng account | Giữ offline B có cải thiện UX mà không trộn dữ liệu không? |
| Lỗi đồng bộ khi logout | Pending edit có bị mất hoặc gửi nhầm credential không? |

Không log title/body của ghi chú, token, remote key chứa thông tin nhạy cảm hoặc ảnh riêng tư trong sản phẩm phát hành. Dùng ID đã ẩn hóa, generation và error code phù hợp cho phân tích.

## 28. Lỗi thiết kế thường gặp

| Dấu hiệu | Nguyên nhân | Hướng sửa |
|---|---|---|
| B vẫn thấy ghi chú A trong một frame | Chỉ đổi account sau network call, không có Switching gate. | Ẩn UI A ngay khi switch bắt đầu, chỉ dựng pipeline B sau auth. |
| Sau refresh vẫn thấy A | `refresh()` trên Pager/Room query của A. | Tạo Pager mới theo B, source lọc account. |
| User A và B cùng có note ID 42 bị trộn | Room dùng khóa chính chỉ là noteId. | Composite PK `(accountId,noteId)`. |
| Trang 2 của B bắt đầu ở vị trí A | Remote key dùng chung. | Lưu cursor theo account+feed. |
| Logout xóa A rồi A lại xuất hiện | Response request A cũ ghi sau cleanup. | Gate session trong transaction ghi DB; hủy old call. |
| Một lần đăng nhập lại A bị result A cũ ghi | Chỉ so accountId, không xét generation. | Bảo vệ theo `(accountId, sessionGeneration)`. |
| LazyList của B cuộn xuống vị trí của A | Scroll state/rememberSaveable dùng chung. | Key state theo session/feed. |
| New key Compose vẫn giữ cache A trong RAM | ViewModelStoreOwner Activity chưa clear. | Scope ViewModel theo entry/graph phiên, clear owner cũ. |
| B offline hiện dữ liệu A thay vì lỗi | Fallback dùng cache gần nhất không xét owner. | Chỉ sử dụng dữ liệu account B đã được phép. |
| Pending ghi chú A mất khi logout | Xóa Room không có policy dữ liệu chưa sync. | Giải quyết/chấp thuận rõ trước cleanup. |
| WorkManager A chạy bằng token B | Worker đọc token “hiện tại” mà không kiểm tra owner. | Work gắn account; auth/gate trước ghi. |
| Search query A xuất hiện ở B | Feed/query cache key không chứa account. | Key đầy đủ account + filter + sort. |
| Logout rồi Back xem được detail A | Navigation back stack cũ/saved state chưa dọn, repository thiếu auth. | Pop graph phiên, kiểm tra owner/quyền ở repository. |
| Ảnh A còn hiện trong B | Image cache key dùng chung ID/path. | Account-scoped keys, cleanup ảnh khi policy yêu cầu. |
| Khởi động lại app hiện cache cũ trước auth | Dựng Pager dựa vào dòng Room có sẵn. | Khôi phục/xác minh session trước khi dựng danh sách. |
| Refresh server xóa local note đang pending | Upsert remote không xét revision/pending. | Merge/version và outbox policy trong transaction. |

## 29. Bài tập thực hành

### Bài 1 — Phân loại cache

Cho một màn danh sách có `cachedIn(viewModelScope)`, Room `notes`, `remote_keys` và thumbnail cache. Hãy nêu **đối với từng tầng** hành động cần thiết khi logout A theo chính sách xóa local.

### Bài 2 — Vì sao refresh chưa đủ?

Người dùng đang xem A, code đổi token sang B rồi gọi `lazyPagingItems.refresh()`. Vì sao có thể vẫn thấy A? Đề xuất thay đổi trong ViewModel, Pager, DAO và UI.

### Bài 3 — Thiết kế khóa Room

Hai account đều có note `id = "42"`. Viết `@Entity` và `@Query` để B không đọc được A. Nêu ít nhất một test với Room in-memory xác minh điều này.

### Bài 4 — Remote key theo feed

Tài khoản B có feed “all|updated_desc” và “archived|updated_desc”. Khi tải trang 3 của feed all, người dùng đổi sang archived. Có nên dùng cursor trang 3 từ all cho archived không? Hãy viết khóa `accountId + feedKey` và quy tắc bắt đầu lại.

### Bài 5 — Response A đến muộn

A/gen41 gửi GET, người dùng logout xóa A rồi đăng nhập B/gen42. Response A trả muộn. Hãy nêu thứ tự transaction và điều kiện bảo đảm không tái xuất hiện dữ liệu A.

### Bài 6 — Cùng account, hai phiên

A/gen41 đăng xuất. Sau đó A/gen43 đăng nhập lại và có một Pager mới. Vì sao check `response.accountId == current.accountId` chưa đủ để quyết định chấp nhận response gen41?

### Bài 7 — Offline pendingSync

Tài khoản A có 3 ghi chú vừa sửa offline. Người dùng muốn logout ngay với chính sách xóa cache. Hãy đưa ra hai lựa chọn UX hợp lệ và giải thích rủi ro nếu xóa ngay cả outbox mà không cảnh báo.

### Bài 8 — ViewModel scope

Một Activity giữ `AccountNotesViewModel` trong ViewModelStore; Compose dùng `key(accountId)` để thay màn. Khi chuyển A → B, ViewModel A có chắc đã bị clear không? Cần thay đổi gì ở owner/nav graph để bảo đảm giải phóng?

### Bài 9 — Test UI và fake API

Thiết kế test khi request A bị giữ lại, chuyển sang B, response B đến trước rồi response A đến sau. Liệt kê ít nhất 6 assertion bao gồm **UI Switching**, Room, remote keys và scroll state.

### Bài 10 — Process death và deep link

App còn Room rows của A nhưng đã logout. Android restore màn chi tiết từ deep link `/notes/42` sau process death. UI nên làm gì trước khi đọc nội dung? Vì sao `SavedStateHandle` có accountId không đủ để cho phép truy cập?

### Gợi ý tự đối chiếu

**Bài 1.** Ngắt/clear Paging session A; xóa hoặc khóa Room theo policy; remote keys A bị dọn; thumbnail/cache tệp A bị dọn theo chính sách; kiểm tra in-flight request và work cũ không ghi lại.

**Bài 2.** Refresh chỉ tải lại Pager hiện tại, vốn có thể đã khởi tạo bằng source A. Phải đổi `SessionState` sang Switching để ẩn UI, tạo ViewModel/Pager mới B, DAO lọc B, bảo vệ RemoteMediator và dọn state A.

**Bài 3.** Composite primary key `accountId,noteId`; DAO `WHERE accountId = :accountId`. Seed A/42 và B/42, gọi PagingSource("B") và assert chỉ title B xuất hiện.

**Bài 4.** Không dùng cursor all cho archived. `NoteRemoteKeyEntity(accountId="B", feedKey="archived|updated_desc", nextCursor=...)` là record riêng; đổi feed reset generation/cursor theo policy.

**Bài 5.** Trước hết UI vào Switching; transaction đóng gate A và xóa dữ liệu A. Response A chỉ được ghi trong transaction nếu account/gen còn đúng, nên sau logout bị bỏ; response B được xử lý riêng.

**Bài 6.** Account ID trùng nhưng credential/quyền của gen41 đã hết. Chỉ chấp nhận khi cả accountId **và sessionGeneration** khớp, cộng với authorization server hợp lệ.

**Bài 7.** Có thể yêu cầu sync hoàn tất trước logout, hoặc hỏi chấp nhận giữ pending trong kho riêng/huỷ bản sửa rõ ràng. Xóa pending ngay không cảnh báo có thể mất vĩnh viễn nội dung chưa lên server.

**Bài 8.** `key` thay composition, không tự clear Activity-scoped ViewModel. Tạo ViewModelStoreOwner theo account session/nav entry và loại owner cũ khi kết thúc, hoặc quản lý cache/jobs thủ công có lifecycle rõ.

**Bài 9.** UI không hiển thị A trong Switching, B chỉ có row B, A không xuất hiện lại trong Room sau cleanup, remote key B không dùng cursor A, old Pager/VM không còn được collect, scroll/selection B không lấy giá trị A, và case A login lại gen khác không nhận late result cũ.

**Bài 10.** Xác nhận phiên và quyền trước khi mở note; nếu SignedOut thì đưa người dùng đến đăng nhập, không hiển thị row từ Room A. SavedStateHandle chỉ lưu state UI, không phải bằng chứng auth.

## 30. Checklist trước khi phát hành

- [ ] Có chính sách rõ **chuyển account** khác **logout** và việc giữ/xóa cache riêng.
- [ ] `SessionState` có trạng thái Switching/SignedOut/Active để chặn vẽ dữ liệu cũ.
- [ ] Mỗi nguồn Paging gắn AccountScope bất biến, gồm account ID và session generation.
- [ ] ViewModel/Pager/`cachedIn` không sống ngoài session mà không có cơ chế giải phóng.
- [ ] PagingSource Room lọc `accountId` tại SQL, không chỉ ở Compose.
- [ ] Khóa entity/DAO/foreign keys có phân vùng theo account.
- [ ] Remote keys phân vùng theo account+feed/filter/sort.
- [ ] In-flight response/WorkManager đều kiểm tra account+generation và quyền trước ghi.
- [ ] Với policy cleanup, session gate và xóa Room được phối hợp trong transaction.
- [ ] Không ghi đè pending local note bằng response remote cũ.
- [ ] Không dùng `refresh`/`retry`/`invalidate` như thay thế cho xóa cache/đổi phiên.
- [ ] Scroll state, selected note, query và saved UI state không bị tái dùng qua account.
- [ ] Logout dọn navigation graph/entry màn riêng tư; deep link kiểm tra auth lại.
- [ ] Cache ảnh/tệp/HTTP có chính sách account-scoped và cleanup nếu cần.
- [ ] Offline B chỉ hiển thị cache B được phép; không fallback dữ liệu A.
- [ ] Pending outbox khi logout được xử lý có chủ đích, không xóa mất dữ liệu âm thầm.
- [ ] Test switch A → B trong lúc request A đang tải, late callbacks và A → B → A.
- [ ] Test process death, app background, notification, nhiều feed và refresh/append error.
- [ ] Giảm log PII và quan sát thời điểm UI trung tính cùng những response bị discard.

## 31. Tổng kết

**Vô hiệu hóa bộ nhớ đệm danh sách khi chuyển tài khoản** không phải chỉ gọi `PagingSource.invalidate()` hay `lazyPagingItems.refresh()`. Một ứng dụng Paging 3 đúng phải thay đổi **danh tính của toàn bộ pipeline**: session → ViewModel/Pager → Room PagingSource → RemoteMediator/remote keys → Compose. `cachedIn` hữu ích trong **một session**, nhưng cần owner/scope phù hợp để cache của session A không trở thành dữ liệu của B.

Khi người dùng chuyển tài khoản, hãy **ẩn dữ liệu cũ ngay**, tạo một nguồn phân trang cho account mới, phân vùng Room theo account, kiểm tra session generation trước khi nhận response cũ, và quyết định rõ việc giữ hay xóa cache trên đĩa. WorkManager và dữ liệu offline vẫn phải có chủ sở hữu. Những kiểm thử đảo thứ tự response, logout trong lúc tải trang, process death và A → B → A là bằng chứng quan trọng rằng dữ liệu ghi chú không bị trộn hoặc lộ qua ranh giới tài khoản.

