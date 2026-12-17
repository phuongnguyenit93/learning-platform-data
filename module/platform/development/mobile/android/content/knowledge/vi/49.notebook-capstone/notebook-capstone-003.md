# Đổi tài khoản và mở lại ứng dụng để kiểm tra nội dung N01 trên từng màn hình

## Mục tiêu học tập

Bài thuộc chương **Hoàn thiện sổ tay** của chương trình **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng Android bằng Kotlin và Jetpack Compose, tổ chức màn hình bằng ViewModel và luồng dữ liệu, lưu nội dung bằng Room, đồng bộ khi mất mạng bằng WorkManager, kiểm thử trên thiết bị và chuẩn bị phát hành qua Google Play.

Mục tiêu của bài là **lấy một ghi chú mã N01, kiểm nội dung qua mọi điểm truy cập của ứng dụng, chuyển tài khoản A→B→A, đóng/mở ứng dụng và chứng minh dữ liệu vẫn thuộc đúng chủ sở hữu**. Đây là bài nghiệm thu end-to-end, không chỉ là kiểm tra một hàm Compose.

Người học sẽ:

1. Phân biệt `noteId=N01`, `accountId`, revision, phiên đăng nhập và trạng thái đồng bộ.
2. Đặt fixture N01 cho A và B, bao gồm phép thử hai account có cùng `noteId` nhưng khác nội dung.
3. Xây bảng kỳ vọng ở **Danh sách, Tìm kiếm, Chi tiết, Chỉnh sửa, nháp, tệp đính kèm, các màn tùy chọn như archive/favorites và điểm truy cập deep link/notification**.
4. Scope Room queries/updates và HTTP requests theo tài khoản đã xác thực, không chỉ lọc dữ liệu ở Composable.
5. Dùng `StateFlow`, `flatMapLatest`, ViewModel, Navigation và lifecycle để tránh UI giữ data A sau khi chuyển sang B.
6. Chống HTTP response/WorkManager callback trễ từ A cập nhật record B; hiểu cancellation không phải ranh giới bảo mật.
7. Phân biệt rotation, activity recreation, process death, force-stop, clear-data và uninstall.
8. Kiểm nháp N01 đã commit bền trong Room trước khi restart; không phụ thuộc hoàn toàn `rememberSaveable`.
9. Không để back stack, SavedStateHandle, deep link, thumbnail cache hoặc notification mở nội dung sai owner.
10. Test Room/Flow/Worker/API và chạy thực nghiệm A→B→A→restart trên thiết bị/emulator, có report đủ evidence.
11. Kiểm account switching khi offline, pending outbox, retry, conflict, token hết hạn và account deletion.
12. Đánh dấu PASS/FAIL/NOT_APPLICABLE chính xác cho từng màn hình và ca nghiệm thu.

**Nguyên tắc:** *N01 chỉ là mã một bản ghi, không phải chứng thư quyền truy cập. Một màn hình phải truy xuất N01 dưới tài khoản đang được xác thực **tại thời điểm đọc/ghi**, đồng thời kiểm lại quyền khi app khôi phục sau process death.*

---

## 1. Quy ước N01 và phạm vi bài thực hành

### 1.1. Dữ kiện đã biết

Đề bài được giao chỉ xác định mã **N01** và yêu cầu **đổi tài khoản, mở lại ứng dụng, kiểm tra từng màn hình**. Không kèm `PRACTICE_CONTEXT` xác định tiêu đề/body, thời gian, image attachments, trạng thái đồng bộ hay tài khoản thật của N01.

Để bài tự chứa, ta tạo **fixture giả định dưới đây**. Các giá trị title/body/account không được hiểu là dữ liệu N01 chính thức của module. Khi dùng một bộ fixture N01 đã được giao ở hoạt động khác, giữ nguyên các dữ kiện của bộ đó và áp dụng phương pháp kiểm thử trong bài.

### 1.2. Hai tài khoản thử

~~~text
Tài khoản A (test principal):
  accountId: acct-A
  noteId: N01
  title: "N01 — nhật ký Kotlin của A"
  body: "A đang học Compose và Room."
  localRevision: 3
  syncState: SYNCED
  attachmentId: att-A-01, chỉ nếu app có attachment

Tài khoản B — biến thể 1:
  accountId: acct-B
  chưa có N01.

Tài khoản B — biến thể 2, kiểm trùng ID:
  accountId: acct-B
  noteId: N01
  title: "N01 — ghi chú riêng của B"
  body: "B đang kiểm thử WorkManager."
  localRevision: 1

Hai identity:
  (acct-A,N01) != (acct-B,N01)
~~~

Hai biến thể B là **hai ca độc lập**: nếu B chưa có N01, phải thấy empty/not-found. Khi B có N01 riêng, phải thấy **nội dung B** chứ không được kỳ vọng empty. Không gộp hai ca thành trạng thái dữ liệu mâu thuẫn.

### 1.3. Bất biến cần chứng minh

| Mã | Bất biến | Ý nghĩa |
|---|---|---|
| INV-01 | `NoteKey=(accountId,noteId)` | N01 không thể thay thế owner |
| INV-02 | Room đọc/ghi luôn account-scoped | B không đọc/sửa A |
| INV-03 | Session authenticated là authority | Không tin account ID từ deep link |
| INV-04 | Không hiện data của account khác kể cả thoáng qua | Không “flash” N01-A dưới B |
| INV-05 | Kết quả async cũ không ghi vào session mới | Chặn A→B race |
| INV-06 | Back stack/draft cô lập owner | Back không về màn A khi đang B |
| INV-07 | WorkManager/outbox/files/cache có owner | Không upload note A bằng token B |
| INV-08 | Room commit bền qua process death | Không mất N01 sau cold start |
| INV-09 | Server kiểm authorization trên mọi request | Local filter không thay backend |
| INV-10 | PASS phải có evidence cụ thể | Một screenshot không đủ |

### 1.4. Thế nào là “từng màn hình”?

Phạm vi kiểm bao gồm những điểm app **đã triển khai**:

- Home/All notes; Search.
- Detail(N01); Edit(N01); nháp chưa đồng bộ nếu có.
- Favorites/pinned, Archive, Trash, notebook/tag filters nếu có.
- Attachment preview/image viewer nếu có.
- Notification, widget, shortcut, deep link hoặc Recent nếu app dùng.
- Account settings, sync status/conflict và logout/login.

**Không giả định project có đủ các màn này.** Feature không tồn tại được ghi `NOT_APPLICABLE` và lý do, không tự phát sinh màn hình mới trong nhiệm vụ bài học.

---

## 2. Năm lớp trạng thái qua đổi tài khoản và restart

### 2.1. Mô hình dữ liệu

~~~mermaid
flowchart TD
    Session[Authenticated session and epoch] --> Compose[Compose + ViewModel]
    Session --> Repository[Account-scoped repository]
    Repository --> Room[Room notes, outbox, attachment metadata]
    Repository --> API[HTTP API with account auth]
    Room --> Work[WorkManager durable operations]
    Work --> API
    API --> Server[Server authorization and storage]
    Compose --> Nav[Nav back stack / SavedStateHandle]
    Compose --> Image[Image loader and disk cache]
    Session --> Nav
    Session --> Image
~~~

| State | Rotation | Process death | Khi chuyển A→B |
|---|---|---|---|
| `remember` | Không bảo đảm | Mất | Dispose/clear dữ liệu A |
| `rememberSaveable`/`SavedStateHandle` | Có thể còn | Có thể khôi phục state nhỏ | Không reuse draft/route A cho B |
| ViewModel | Thường còn qua cấu hình | Tạo lại | Đổi scope/Flow, clear owner |
| Room notes/outbox | Còn | Còn sau DB commit | Lọc owner, không xóa A bừa |
| WorkManager persisted job | Còn | Còn theo scheduler | Cô lập/cancel theo policy |
| Auth/session | Theo cơ chế lưu/restore | Có thể phục hồi | Validate lại account/tokens |
| Server records | Độc lập Android process | Còn | Backend kiểm account |
| Image/file cache | Có thể còn | Có thể còn | Scope hoặc clear theo owner |

Việc N01 còn xuất hiện sau restart chưa chứng minh nó đến từ **đúng nguồn**; có thể do Room A, server A, cache cũ hoặc SavedStateHandle bị restore sai. Bài yêu cầu kiểm **identity + source + version**.

### 2.2. Một race thực tế

~~~text
T0: A mở Detail(N01); HTTP GET cho A bắt đầu.
T1: User chuyển sang B.
T2: SharedViewModel vẫn giữ detail state A.
T3: Request A trả muộn.
T4: Callback ghi state chung, Detail của B hiện body A.
T5: Process bị hệ thống kill, app mở lại.
T6: Nav state restore route N01 nhưng chưa kiểm owner.
T7: B thấy N01-A từ disk/image cache.
~~~

Chỉ gọi `cancel()` trên một job không đủ bảo đảm HTTP response chưa được server thực thi, callback không được ghi và image cache không còn. Ranh giới phải có tại DB query, repository callback, network auth, UI state và restored route.

### 2.3. Ba loại bằng chứng

1. **Identity:** current account được xác thực là ai, N01 có owner nào?
2. **Durability:** lần save nào đã commit vào Room/server, phiên bản nào còn sau restart?
3. **Isolation:** B không thấy/đổi/đồng bộ/cached data của A, kể cả nếu noteId cùng là N01.

Test không chỉ assert chữ “N01” hiện diện; phải assert title/body/owner/revision theo account.

---

## 3. Bảng kết quả cần thấy trên từng màn hình

### 3.1. Với B chưa có N01

| Màn hình | A trước switch | B sau switch | A sau đăng nhập lại/restart |
|---|---|---|---|
| Home/All notes | Thấy N01-A | Không thấy N01-A | Thấy N01-A |
| Search `N01` | Trả N01-A | Không trả N01-A | Trả N01-A |
| Detail `N01` | Body A | Not found/no access | Body A |
| Edit `N01` | Chỉnh/sửa N01-A | Không mở nháp A | Bản A theo save policy |
| Favorite/Pin (nếu có) | Cờ A | Không mang cờ A | Cờ A chính xác |
| Archive/Trash (nếu có) | Trạng thái A | Không lộ record A | Trạng thái A |
| Attachment (nếu có) | Ảnh/tệp A | Không preview cached A | Đúng attachment revision A |
| Notification/deep link | Mở khi auth A | Gate/đòi switch | Mở sau xác thực A |
| Sync status | Pending/conflict A | Không hiện outbox A | Trạng thái A chính xác |
| Nút Back | Chỉ đến màn A | Không Back sang màn A | Chỉ stack A hiện tại |

### 3.2. Với B cũng có N01 riêng

~~~text
A/N01 title: "N01 — nhật ký Kotlin của A".
B/N01 title: "N01 — ghi chú riêng của B".

Ở A:
  Home/Search/Detail/Edit -> title/body A.
Đổi sang B:
  Home/Search/Detail/Edit -> title/body B.
Đổi lại A, cold start:
  Home/Search/Detail/Edit -> title/body A.
~~~

`assertEquals("N01", note.noteId)` sẽ **PASS sai** cho cả hai. Phải kiểm `accountId`, title, body, local/server revision và attachment ownership. Nếu B có cùng ID nhưng không cùng nội dung, test này phát hiện cả lỗi cache dùng `noteId` trần làm key.

### 3.3. N01 có thể bị ẩn vì filter

“Không thấy N01 trong Home” không tự chứng minh DB đã mất dữ liệu. Các điều kiện có thể ẩn record gồm: Archived, Trash, notebook khác, query Search không match, sort, paging, sync conflict hoặc người dùng bật chỉ hiện Favorites.

~~~text
Mỗi lần check màn hình ghi:
  accountId + noteId + expected title
  filter, query, archive/trash, sort
  localRevision / syncState
  online/offline and source DB/API
  route + app build/version
~~~

Nếu filters là preference riêng của từng account, chúng phải scope theo account. Nếu filter là preference global vô hại, có thể giữ, nhưng cần nêu rõ thiết kế và không để nó làm lộ preview A.

---

## 4. Room: khóa dữ liệu theo (accountId, noteId)

### 4.1. Khóa tổng hợp bảo vệ tình huống N01 trùng ID

~~~kotlin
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
    val body: String,
    val localRevision: Long,
    val serverVersion: String?,
    val updatedAtMillis: Long,
    val isArchived: Boolean = false,
    val isTrashed: Boolean = false
)
~~~

Đây là schema minh họa cho bài N01; nếu hệ thống dùng UUID globally unique, vẫn phải lọc/kiểm **owner** ở DAO và server. Khóa tổng hợp làm tình huống hai tài khoản cùng `noteId=N01` rõ ràng nhất.

**Không** chỉ dùng:

~~~kotlin
// Phản ví dụ:
@Query("SELECT * FROM notes WHERE noteId = :id")
fun observeById(id: String): Flow<NoteEntity?>
~~~

Vì với DB đa tài khoản, truy vấn này có thể trả N01 của A khi B đang đăng nhập. Nếu một truy vấn tình cờ chỉ trả bản B do `LIMIT 1`/thứ tự lưu, lỗi vẫn tồn tại.

### 4.2. DAO account-scoped cho list, search, detail, edit

~~~kotlin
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
          AND isTrashed = 0
          AND isArchived = 0
        ORDER BY updatedAtMillis DESC
        """
    )
    fun observeHome(accountId: String): Flow<List<NoteEntity>>

    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
          AND noteId = :noteId
        LIMIT 1
        """
    )
    fun observeDetail(
        accountId: String,
        noteId: String
    ): Flow<NoteEntity?>

    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
          AND isTrashed = 0
          AND (
              title LIKE '%' || :query || '%'
              OR body LIKE '%' || :query || '%'
          )
        ORDER BY updatedAtMillis DESC
        """
    )
    fun search(
        accountId: String,
        query: String
    ): Flow<List<NoteEntity>>

    @Query(
        """
        UPDATE notes
        SET title = :title,
            body = :body,
            localRevision = localRevision + 1,
            updatedAtMillis = :now
        WHERE accountId = :accountId
          AND noteId = :noteId
          AND isTrashed = 0
        """
    )
    suspend fun updateText(
        accountId: String,
        noteId: String,
        title: String,
        body: String,
        now: Long
    ): Int

    @Upsert
    suspend fun upsert(note: NoteEntity)

    @Query(
        """
        DELETE FROM notes
        WHERE accountId = :accountId AND noteId = :noteId
        """
    )
    suspend fun deleteOwned(
        accountId: String,
        noteId: String
    ): Int
}
~~~

**Điểm cần chú ý:**

- Home ẩn archived/trash **theo thiết kế minh họa**; Detail query vẫn có thể tìm archived/trash, nhưng UI phải áp chính sách route/presentation của app.
- `LIKE` trong SQLite có semantics ký tự đại diện và collation; nếu search query đến từ user, cần escape ký tự `%`/`_` hoặc dùng FTS/paging phù hợp để đảm bảo kết quả dự kiến. Test bài N01 với query đơn giản `N01` để tập trung scope owner.
- `updateText` trả số rows cập nhật. Kỳ vọng **1** khi N01 của owner hiện có, **0** khi sai owner/đã xóa; với tính cạnh tranh cao cần kiểm thêm expected revision hoặc dùng update CAS để tránh lost update.
- DAO chỉ bảo vệ nếu caller truyền đúng `accountId` từ session có thẩm quyền; không tin accountId lấy từ một route do người dùng sửa.
- `@Upsert` nên được gọi trong logic đã kiểm account ownership và revision. Đừng để response A bị map thành một entity B rồi upsert chỉ vì cùng note ID.
- Chính sách giữ dữ liệu local của A sau logout có thể là keep-encrypted account-scoped hoặc delete-on-logout; phải chọn nhất quán theo security/product, không xóa account B hoặc các pending writes của A bừa bãi.

### 4.3. Outbox cũng phải account-scoped

~~~kotlin
@Entity(
    tableName = "note_outbox",
    primaryKeys = ["accountId", "operationId"],
    indices = [Index(value = ["accountId", "noteId"])]
)
data class OutboxEntity(
    val accountId: String,
    val operationId: String,
    val noteId: String,
    val payloadRevision: Long,
    val operationType: String,
    val payloadJson: String,
    val syncState: String
)
~~~

Một operation cần đúng **owner + operation ID + note ID + revision**; giữ snapshot payload và idempotency key ổn định khi retry để không gửi bản N01 cũ bằng token B.

Khi user sửa N01 offline, lưu **note và outbox operation cùng một transaction Room**; rồi enqueue WorkManager sau transaction, và re-arm trên startup nếu bị kill giữa commit và enqueue.

~~~kotlin
import androidx.room.Dao
import androidx.room.Transaction
import androidx.room.Upsert

@Dao
abstract class NoteWriteDao {
    @Upsert
    abstract suspend fun upsertNote(note: NoteEntity)

    @Upsert
    abstract suspend fun upsertOperation(op: OutboxEntity)

    @Transaction
    open suspend fun saveNoteWithOutbox(
        note: NoteEntity,
        operation: OutboxEntity
    ) {
        require(note.accountId == operation.accountId)
        require(note.noteId == operation.noteId)
        require(note.localRevision == operation.payloadRevision)

        upsertNote(note)
        upsertOperation(operation)
    }
}
~~~

Ví dụ trên mô tả **atomicity của hai thao tác DB**, không bao gồm enqueue WorkManager trong cùng transaction; WorkManager có database riêng. Trong thực tế save sẽ đọc revision hiện tại, tăng revision và kiểm expected version dưới transaction thay vì tin client gửi revision tùy ý. Cũng phải tránh upsert một note cũ đè bản mới khi có các lần sửa đồng thời.

### 4.4. Chứng minh N01 không lọt qua cross-account query

~~~text
Room notes:
  (acct-A, N01, "N01 — nhật ký Kotlin của A")
  (acct-B, N01, "N01 — ghi chú riêng của B")

Query:
  observeDetail("acct-A","N01")
    -> N01-A

  observeDetail("acct-B","N01")
    -> N01-B

  updateText("acct-B","N01", ...)
    -> chỉ B/N01 đổi, A/N01 giữ nguyên.
~~~

Không xác minh bằng cách chỉ nhìn `SELECT COUNT(*) WHERE noteId='N01'`: count có thể là 2, vẫn hợp lệ. Chìa khóa là **account isolation**.

### 4.5. Files và attachments liên kết bằng owner

Nếu N01 có ảnh:

~~~kotlin
@Entity(
    tableName = "note_attachments",
    primaryKeys = ["accountId", "attachmentId"],
    indices = [Index(value = ["accountId", "noteId"])]
)
data class AttachmentEntity(
    val accountId: String,
    val attachmentId: String,
    val noteId: String,
    val localUri: String?,
    val remoteKey: String?,
    val contentRevision: Long
)
~~~

Không được resolve attachment bằng `attachmentId` hoặc `remoteKey` mà bỏ owner; `content://` file URI có thể hết quyền truy cập sau process recreation hoặc logout, cần policy import app-private/persistable URI grant phù hợp. Image loader cache key cần account + attachment identity + content revision; khi logout/đổi account, ẩn ngay ảnh A và áp chính sách clear/partition caches.

**Bảo mật server:** đường upload/download attachment phải xác thực owner tại backend. Việc local path chứa `acct-A` không bảo vệ nội dung nếu API server trả file cho B.

---

## 5. Session authority và epoch: chặn state A xuất hiện dưới B

### 5.1. Phân biệt account, session và epoch

~~~kotlin
sealed interface SessionState {
    data object Restoring : SessionState
    data object Switching : SessionState
    data object SignedOut : SessionState

    data class SignedIn(
        val accountId: String,
        val sessionEpoch: Long
    ) : SessionState
}
~~~

- `accountId` định danh chủ sở hữu.
- `sessionEpoch` là **generation tăng mỗi lần đổi phiên trong process**, dùng để loại response cũ; không phải access token hay security credential.
- `Restoring` biểu thị app đang xác minh phiên đã lưu sau cold start. Trong thời gian đó **không hiển thị dữ liệu owner cũ**.
- `SignedOut` là không có phiên được xác thực; detail N01 không được tự mở từ SavedStateHandle.

**Epoch không thay backend authorization**. Khi process bị kill, epoch có thể khởi tạo lại; điều kiện chống stale ở persistence còn cần account/key/token/operation ownership và expected revision, không chỉ so số epoch.

### 5.2. Cửa chuyển đổi tài khoản phải là một transaction trạng thái UX

~~~mermaid
flowchart TD
    A[Authenticated A] --> Intent[User chooses B]
    Intent --> Gate[Enter switching state - hide A UI]
    Gate --> Stop[Invalidate A presentation jobs/routes]
    Stop --> Auth[Authenticate / activate B]
    Auth --> B[Session B + new epoch]
    B --> Queries[Subscribe Room/HTTP for B]
    Queries --> Show[Render B only]
    Auth -->|Failed| Failure[Safe signed-out or revert A per policy]
~~~

Điểm cần kiểm: **ẩn dữ liệu A ngay khi bắt đầu switch**, trước khi async login B hoàn tất, rồi chỉ render B khi session B hợp lệ và state B được attach.

Nếu switch B thất bại, product có thể giữ A hoặc về SignedOut; cả hai chính sách đều hợp lệ khi được thiết kế rõ, nhưng không được nhầm screen B với data A.

### 5.3. ViewModel dùng flatMapLatest theo session

~~~kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.onStart

sealed interface NotesUiState {
    data object Restoring : NotesUiState
    data object SignedOut : NotesUiState

    data class Loading(
        val accountId: String,
        val sessionEpoch: Long
    ) : NotesUiState

    data class Ready(
        val accountId: String,
        val sessionEpoch: Long,
        val notes: List<NoteEntity>
    ) : NotesUiState
}

@OptIn(ExperimentalCoroutinesApi::class)
fun observeNotesForActiveSession(
    sessions: Flow<SessionState>,
    repository: NotesRepository
): Flow<NotesUiState> = sessions.flatMapLatest { session ->
    when (session) {
        SessionState.Restoring,
        SessionState.Switching ->
            flowOf(NotesUiState.Restoring)

        SessionState.SignedOut ->
            flowOf(NotesUiState.SignedOut)

        is SessionState.SignedIn -> repository
            .observeHome(session.accountId)
            .map<List<NoteEntity>, NotesUiState> { notes ->
                NotesUiState.Ready(
                    accountId = session.accountId,
                    sessionEpoch = session.sessionEpoch,
                    notes = notes
                )
            }
            .onStart {
                emit(
                    NotesUiState.Loading(
                        accountId = session.accountId,
                        sessionEpoch = session.sessionEpoch
                    )
                )
            }
    }
}
~~~

`NotesRepository` là interface minh họa có hàm `observeHome(accountId): Flow<List<NoteEntity>>`, backed by Room query đã account-scoped. Với Kotlin/Flow phiên bản khác, overload `map` có thể được suy kiểu rõ hơn bằng khai biến `val next: NotesUiState = ...` trong lambda; đoạn mã tập trung vào logic scoping.

`flatMapLatest` bỏ subscription Flow A khi session đổi. Nhưng **StateFlow đang giữ emission trước đó** có thể còn được Composable đọc một frame nếu UI chỉ observe flow mà không kiểm current session. Vì vậy UI còn phải **gate** theo owner/epoch (mục 5.4). Việc cancel stream cũng không ngăn một HTTP request đã đến server.

### 5.4. Chặn frame rò rỉ trong Compose

~~~kotlin
@Composable
fun AccountAwareHome(
    session: SessionState,
    screen: NotesUiState
) {
    when (session) {
        SessionState.Restoring,
        SessionState.Switching -> LoadingScreen()
        SessionState.SignedOut -> SignInScreen()

        is SessionState.SignedIn -> {
            val ownerMatches =
                screen is NotesUiState.Ready &&
                    screen.accountId == session.accountId &&
                    screen.sessionEpoch == session.sessionEpoch

            if (ownerMatches) {
                val ready = screen as NotesUiState.Ready
                NotesListScreen(ready.notes)
            } else {
                // Kể cả screen còn chứa Ready(A), B không render A.
                LoadingScreen()
            }
        }
    }
}
~~~

`LoadingScreen`, `SignInScreen` và `NotesListScreen` là các Composable của ứng dụng cần triển khai. Ở đây không tạo ViewModel trong composition; các lớp màn hình chỉ nhận state phù hợp.

**Lưu ý:** không hiển thị title N01-A trong lỗi loading/toast/snackbar khi chuyển sang B. Error state, preview, recent-search history và danh sách gợi ý cũng phải account-scoped.

### 5.5. Chống response muộn ở tầng ghi DB

~~~kotlin
suspend fun applyRemoteNote(
    requestedAccountId: String,
    response: RemoteNoteDto,
    noteDao: NoteDao
) {
    // Không tin client response để đổi owner sang account hiện tại.
    require(response.ownerAccountId == requestedAccountId)

    noteDao.upsert(
        response.toLocalEntity(accountId = requestedAccountId)
    )
}
~~~

Đoạn này là **minh họa điều kiện tối thiểu**, không đủ chống replay/stale revision hoặc giả mạo từ endpoint độc hại. API thực phải được xác thực bằng credentials của account yêu cầu; backend phải kiểm owner. Khi server trả request A trễ sau switch sang B, ứng dụng có thể **bỏ kết quả A** theo single-active-account policy hoặc ghi vào vùng Room **A** nếu multi-account background sync được cho phép — **tuyệt đối không ghi vào B**.

Phải kiểm `serverVersion`/revision, expected local revision và idempotency key, tránh ACK/snapshot cũ ghi đè bản N01 mới của A.

---

## 6. Navigation: không giữ back stack của A khi sang B

### 6.1. Vấn đề của Detail(N01)

Một route kiểu `note/N01` chỉ chứa ID ghi chú. Nếu Navigation khôi phục route này sau switch/restart mà không kiểm session, ViewModel có thể chạy truy vấn sai account hoặc dùng cache của A. **Không cho phép route tự quyết định accountId.**

~~~text
Không an toàn:
  route = note/N01
  detailVM.load(noteId)
  DAO SELECT ... WHERE noteId=N01

An toàn:
  route = note/N01
  session = authenticated acct-B
  detailVM.load(accountId=acct-B, noteId=N01)
  DAO SELECT ... WHERE accountId=acct-B AND noteId=N01
  API cũng xác thực owner B.
~~~

Ngay cả deep link có `?accountId=acct-A` cũng **không phải bằng chứng đăng nhập A**; nếu không khớp session, app phải chặn và hướng dẫn chuyển account hợp lệ.

### 6.2. Navigation Compose: graph mới theo account/session

Ví dụ dùng Navigation Compose với route strings:

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.key
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController

@Composable
fun AuthenticatedNotebookGraph(
    session: SessionState.SignedIn,
    repository: NotesRepository
) {
    key(session.accountId, session.sessionEpoch) {
        val navController = rememberNavController()

        NavHost(
            navController = navController,
            startDestination = "home"
        ) {
            composable("home") {
                NotebookHomeRoute(
                    accountId = session.accountId,
                    repository = repository,
                    onOpenNote = { id ->
                        navController.navigate("note/$id")
                    }
                )
            }

            composable("note/{noteId}") { entry ->
                val id = entry.arguments?.getString("noteId")
                if (id == null) {
                    InvalidRouteScreen()
                } else {
                    NoteDetailRoute(
                        accountId = session.accountId,
                        noteId = id,
                        repository = repository
                    )
                }
            }
        }
    }
}
~~~

Các `NotebookHomeRoute`/`NoteDetailRoute`/`InvalidRouteScreen` là màn hình minh họa; cần có implementation, DI và ViewModels phù hợp dự án. Ví dụ dùng `key` để tạo **graph/lifetime mới khi account hoặc epoch đổi**, tránh reuse back stack A cho B. Trong production còn cần **session gate ở Root** và quyền truy cập tại repository/server (mục 5); chỉ đổi `key` không phải cơ chế authorization.

Nếu muốn preserve tab stacks trong **cùng một tài khoản**, Navigation có `saveState`/`restoreState`. **Không** dùng tùy chọn đó để restore N01-A khi current account là B. Khi logout/switch, xóa hoặc tách stack owner theo thiết kế. Navigation 2 và Navigation 3 có API back stack khác; áp đúng thư viện/project đang dùng.

### 6.3. SavedStateHandle chỉ giữ khóa nhỏ, không giữ quyền

Màn Edit có thể giữ:

~~~kotlin
data class EditorRouteState(
    val noteId: String,
    val cursorPosition: Int
)
~~~

`SavedStateHandle`/`rememberSaveable` thích hợp để lưu `noteId`/cursor/filter state kích thước nhỏ qua configuration change/process recreation, **không** nên lưu Bitmap, danh sách note lớn, access token hoặc bản sao note body dài như nguồn bền vững duy nhất.

Khi restore:

~~~text
1. Session manager xác minh token/account.
2. Root hiển thị Restoring, chưa hiện N01.
3. Có authenticated account B.
4. Detail route noteId=N01 được validate dưới B.
5. Repo đọc Room B/N01 hoặc API B/N01.
6. Nếu không có quyền/record: Not found hoặc yêu cầu
   chuyển account, không fallback sang A.
~~~

Nếu route có account ID được lưu, **so với account được xác thực**; không dùng account trong saved route để tự chuyển credentials.

### 6.4. Back button sau switch

Test thao tác:

~~~text
A:
  Home -> Search -> Detail(N01) -> Edit(N01).
A chọn "Chuyển tài khoản" -> B thành công.

B:
  Mở Home B.
  Nhấn Back liên tục.
  Không màn nào được hiển thị title/body/ảnh của A.
  Không được về Edit(N01-A) từ saved back stack.
~~~

Lưu ý exit/back policy của app có thể về launcher hoặc màn sign-in, không nhất thiết luôn exit; điểm PASS là **không có navigation state A**. Nếu pending local edits của A, phải xác định flush/discard trước khi chuyển theo UX policy thay vì mất ngầm.

### 6.5. Deep links có owner, nhưng auth mới là authority

~~~text
Intent: notes://open/N01?account=acct-A

Current authenticated account: acct-B

Đúng:
  Không mở data A.
  Hiển thị "Nội dung thuộc tài khoản khác"
  hoặc yêu cầu đăng nhập/switch A.
  Sau switch thành công, truy vấn dưới A và kiểm
  server authorization.

Sai:
  Chuyển repo.accountId = "acct-A" chỉ vì URL nói vậy.
~~~

Nếu link chỉ chứa note ID và hai account đều có N01, phải có account context hợp lệ hoặc người dùng chọn tài khoản. Không dùng noteId đơn lẻ như một bearer capability.

### 6.6. Notification, widget, shortcut: điểm truy cập ngoài màn chính

- **Notification N01-A:** có thể còn trong system shade sau khi B đăng nhập; cần policy cancel/hide khi logout/switch, không hiển thị text nhạy cảm của A trong môi trường B.
- **Widget N01-A:** RemoteViews/cache có thể tiếp tục hiển thị dữ liệu A ngay cả khi app UI đã ẩn. Khi switch, cập nhật widget theo owner hoặc hiển thị trạng thái đăng nhập, không giữ snapshot A trên widget B.
- **Shortcut/deep link:** khi kích hoạt, kiểm tài khoản hiện tại và quyền server. Không dùng cached PendingIntent của A để mở detail mà bỏ qua gate.
- **Recent tasks/screenshot:** cân nhắc policy hiển thị nội dung nhạy cảm trong Android task snapshot trên những màn phù hợp. Cờ bảo vệ màn hình có tác động UX, cần quyết định theo yêu cầu sản phẩm; không cho rằng đổi account tự xóa mọi preview hệ thống.

Khi app không có widget/notification/deep link, ghi `NOT_APPLICABLE` chứ không cần implement một feature mới để nghiệm thu.

---

## 7. Chỉnh sửa N01 và bản nháp: không mất, không chuyển owner

### 7.1. Bản nháp trong Compose chưa phải dữ liệu bền

Giả sử người dùng A sửa body N01:

~~~text
N01-A đã sync:
  "A đang học Compose và Room."

A gõ vào Edit:
  "A đang học Compose, Room và Flow."

Nếu mới ở mutableStateOf/remember:
  chưa chắc đã commit Room.
Nếu process bị kill:
  draft có thể mất tùy save policy.
~~~

Phải định nghĩa **khi nào coi là Saved**:

- **Explicit Save:** nhấn Save mới commit Room. Khi switch/restart trước Save, hiển thị confirm save/discard/cancel; không hứa giữ một draft chưa lưu nếu không có autosave.
- **Autosave draft:** lưu draft bền vào Room (hoặc storage phù hợp) theo owner+noteId, có debounce và flush/confirm khi switch. Nếu debounced operation chưa commit khi kill, không được tuyên bố đã lưu.
- **Offline-first note edit:** khi Save thành công, commit note và outbox trong cùng Room transaction; UI nói “Đã lưu trên thiết bị”, chờ sync. Không nói “Đã đồng bộ” chỉ vì Room thành công.

### 7.2. Chu trình save và switch có trạng thái tường minh

~~~mermaid
flowchart TD
    Edit[A edits N01] --> Pending{Uncommitted draft?}
    Pending -->|No| Switch[Start switching]
    Pending -->|Yes| Choice[Save / Discard / Cancel]
    Choice -->|Cancel| Edit
    Choice -->|Save| Commit[Room note+outbox transaction]
    Commit -->|Success| Switch
    Commit -->|Failure| Error[Keep editor, show failure]
    Choice -->|Discard| Drop[Discard only A draft]
    Drop --> Switch
    Switch --> B[UI gates A, activates B]
~~~

Một coroutine đang save không được ghi record B chỉ vì global currentAccount bị thay trong lúc chạy. Save phải dùng owner được capture khi Edit mở và kiểm session/authorization trước commit. Nếu session chuyển giữa save và commit, xử lý theo product policy (abort save trước khi switch hoặc commit vào đúng A nếu được phép), **không bao giờ đổi owner sang B**.

### 7.3. Kiểm revision để tránh stale edit

~~~text
A/N01 localRevision=3.
Editor-A bắt đầu từ revision3.
Một sync/reload khác cập nhật revision4.
Editor-A save lại bản revision3.

Không nên:
  Upsert vô điều kiện và ghi đè revision4.

Nên:
  Có expected revision/CAS hoặc conflict handling.
  Hiển thị Conflict nếu cần lựa chọn.
~~~

Khi A→B→A, `SavedStateHandle` của Editor cũ không được tự overwite phiên bản Room mới. Nếu chưa chắc draft của A có được khôi phục, dùng policy rõ và test UI message thực tế; không gọi lỗi dữ liệu khi tính năng cố ý yêu cầu bấm Save trước khi thoát.

### 7.4. Pending changes chỉ hiện dưới đúng account

| Tình huống | Kết quả phải đúng |
|---|---|
| A save N01 khi offline | Room A và outbox A có operation |
| Switch sang B khi còn pending A | B không thấy spinner/counter A |
| B mở N01 trùng ID | B chỉ thấy revision và syncState B |
| B save N01-B | Không sửa payload/operation A |
| Switch về A khi offline | A vẫn thấy bản đã lưu local |
| Network phục hồi | Worker dùng owner và auth policy đúng |
| Server trả ACK A sau khi chuyển B | Không overwrite B hoặc state B |
| API trả 401 do token A hết hạn | Không thử lại bằng token B |
| Server trả conflict N01-A | Chỉ báo conflict dưới A |
| Process death khi pending | Room outbox A tồn tại để retry |

### 7.5. Restore cursor/filter không restore plaintext nhạy cảm sai owner

Có thể giữ small `cursorPosition` hoặc tab đang chọn theo `(accountId,noteId)`. Tránh để `rememberSaveable` của một Editor A bị key trùng N01 ở B (chỉ dùng note ID làm key). Khi B có N01 cùng ID, composable phải tạo state owner-bound mới.

---

## 8. WorkManager: N01 không được sync dưới tài khoản sai

### 8.1. Hai chính sách tài khoản hợp lệ

**Chính sách 1 — Single active account:** chỉ đồng bộ account đang đăng nhập. Khi A→B, hủy/ngừng work A và giữ outbox A trong Room; khi quay A thì re-arm A. Đây là lựa chọn **minh họa chính** của bài.

**Chính sách 2 — Multi-account background sync:** cho phép jobs A/B chạy song song, nhưng **mỗi job phải dùng credentials và storage account A/B riêng**, có quản lý token an toàn và authorization rõ. Chỉ dùng nếu tính năng sản phẩm hỗ trợ và đã kiểm quyền riêng tư.

Không vô tình trộn hai chính sách: một Worker A cũ lấy `activeToken` của B rồi gửi payload A là lỗi nghiêm trọng.

### 8.2. Unique work theo owner, không theo noteId trần

~~~kotlin
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf

fun enqueueAccountSync(
    workManager: WorkManager,
    accountScopeKey: String
) {
    val workName = "notes-sync-$accountScopeKey"
    val request =
        OneTimeWorkRequestBuilder<SyncNotesWorker>()
            .setInputData(
                workDataOf(
                    "account_scope" to accountScopeKey
                )
            )
            .setConstraints(
                Constraints.Builder()
                    .setRequiredNetworkType(
                        NetworkType.CONNECTED
                    )
                    .build()
            )
            .build()

    workManager.enqueueUniqueWork(
        workName,
        ExistingWorkPolicy.KEEP,
        request
    )
}
~~~

`accountScopeKey` nên là **opaque internal key**, không phải email/token. Ví dụ cần class `SyncNotesWorker`, WorkerFactory/DI và mapping scope key→owner được quản lý an toàn. `KEEP` phù hợp với mô hình **Room outbox là source of truth**, mỗi Worker drain các pending operations rồi kết thúc; phải có re-arm nếu pending phát sinh đúng lúc Worker sắp kết thúc. Nếu app cần chuỗi thứ tự cứng, dùng kiến trúc queue/unique work khác với policy được kiểm chứng.

### 8.3. Worker phải kiểm owner và phiên trước khi gửi

~~~kotlin
class SyncNotesWorker(
    appContext: Context,
    params: WorkerParameters,
    private val sessions: SessionRepository,
    private val sync: AccountSyncRepository
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val scopeKey = inputData.getString("account_scope")
            ?: return Result.failure()

        // Resolve owner/credential qua repository bảo vệ,
        // không lấy email/token từ WorkManager Data.
        val active = sessions.currentAuthenticatedSession()
            ?: return Result.success()

        if (active.accountScopeKey != scopeKey) {
            // Single-active-account policy:
            // không gửi dữ liệu của owner cũ.
            // Outbox vẫn còn, khi login lại sẽ re-arm.
            return Result.success()
        }

        return try {
            sync.drainOutboxFor(
                accountId = active.accountId,
                sessionEpoch = active.sessionEpoch
            )
            Result.success()
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (retryable: IOException) {
            Result.retry()
        }
    }
}
~~~

Ví dụ dùng constructor có dependencies riêng, nên production phải đăng ký **custom WorkerFactory/DI**; không copy class này mà không cấu hình Factory. Cũng cần imports WorkManager, coroutines, `IOException`, và các interface của dự án.

**Không đủ nếu chỉ check lúc bắt đầu:** nếu user switch trong lúc HTTP đang chạy, job cần re-check session/owner và expected revision **trước mỗi operation và trước local ACK transaction**. Backend phải đối chiếu token/principal với owner. Với batch dài, cân nhắc stale lease/claim token để không ACK operation đã được Worker mới claim.

### 8.4. Cancel không phải rollback

~~~text
T0 Worker A gửi op-A (N01-A).
T1 App chuyển sang B, cancelUniqueWork(sync-A).
T2 HTTP op-A đã đến server và có thể commit.
T3 Response A quay lại muộn.

Cancel WorkManager:
  không thể rút lại request đã commit trên server.

Bắt buộc:
  server kiểm owner/auth;
  local ACK chỉ ghi outbox A với operationId/claim;
  tuyệt đối không cập nhật N01-B.
~~~

Nếu app cần xóa account, ngoài cancel còn phải revoke tokens, server từ chối writes sau deletion và dọn outbox per-account; nếu không N01 có thể xuất hiện lại khi jobs retry.

### 8.5. WorkManager sau process death và force-stop

WorkManager phù hợp **deferrable, persistent work** và có thể khôi phục/schedule lại khi OS/app được phép. Nhưng:

- Process death bình thường không đồng nghĩa yêu cầu công việc đã bị xóa.
- Force-stop đặt package vào trạng thái stopped; **không giả định WorkManager sẽ tự chạy ngay khi app vẫn force-stopped**. Sau khi user mở app lại, WorkManager có cơ chế reschedule theo điều kiện.
- Nếu WorkManager chưa enqueue vì process chết **giữa Room commit và enqueue**, outbox vẫn là nguồn bền; startup/session activation nên **re-arm pending**.
- Khi account A không active, worker không dùng token B để drain A. Khi đăng nhập lại A, re-arm đúng owner.
- Mạng bị tắt hoặc constraints chưa met thì `ENQUEUED` là expected, không kết luận lost data.

---

## 9. Mở lại ứng dụng: không nhầm các kiểu restart

### 9.1. Những thao tác có ý nghĩa khác nhau

| Thao tác | UI/ViewModel | Room | WorkManager | N01 cần kiểm |
|---|---|---|---|---|
| Xoay máy/configuration change | Activity có thể recreate; VM thường còn | Còn | Không bị xóa | Owner và bản ghi đúng |
| Activity recreation | State được restore tùy cơ chế | Còn | Còn | Route chỉ đọc owner hiện tại |
| Process death do OS | Process/VM mất, tạo mới | Còn sau commit | Persistent work có thể reschedule khi hợp lệ | Tái xác thực session trước khi đọc |
| Force-stop | Package bị stopped | Còn | Không kỳ vọng chạy nền khi còn stopped | Mở app lại chủ động, sau đó re-arm |
| Clear-data/uninstall | UI state mất | DB app-private thường mất | Jobs app không còn | Không kỳ vọng local N01 còn nếu không có sync/restore |
| Update app | Process có thể recreate | Thường giữ qua update | Theo migration/WorkManager | Kiểm Room migration và auth |

**Không dùng thao tác vuốt recent tasks làm kiểm thử process death duy nhất**: hành vi OS/OEM khác nhau. Ghi thao tác thực và bằng chứng quan sát.

### 9.2. Trình tự cold start an toàn

~~~mermaid
flowchart TD
    Launch[App launches after process restart] --> Restore[Read protected saved session metadata]
    Restore --> Validate[Validate active authenticated account]
    Validate -->|Invalid| SignIn[Signed-out / no note content]
    Validate -->|Valid A| Scope[Attach account-scoped repos A]
    Scope --> Room[Observe Room A and N01]
    Room --> UI[Render owner A only]
    Scope --> Outbox[Check pending outbox A]
    Outbox --> ReArm[Enqueue allowed A sync]
    UI --> Nav[Validate saved route/deep link]
    Nav --> Detail[Load N01 under A or Not Found]
~~~

`accountId` được lưu trong preferences không phải chứng chỉ xác thực. Nếu token hết hạn/đã bị thu hồi, app không thể hiển thị N01-A từ saved navigation mà không kiểm security/offline-access policy. Một sản phẩm có thể cho local offline unlock sau khi đăng nhập hợp lệ trước đó, nhưng phải triển khai cơ chế bảo vệ theo yêu cầu và test; không coi đó là mặc định.

### 9.3. ADB minh họa process death

Giả sử app trong ví dụ có application ID `com.example.notes` — thay bằng package thật trước khi chạy:

~~~bash
adb shell pm list packages com.example.notes
adb shell input keyevent KEYCODE_HOME

# Chỉ yêu cầu kill process nền khi hệ thống cho phép.
adb shell am kill com.example.notes

# Mở lại qua launcher hoặc UI test.
# am kill không bảo đảm đã kill nếu process chưa ở nền.
~~~

Cần xác nhận đã tạo **process mới** bằng PID/process start logs hoặc test harness. Nếu app không bị kill thì phép thử không chứng minh process-death recovery.

### 9.4. ADB force-stop là trường hợp khác

~~~bash
adb shell am force-stop com.example.notes

# Mở app lại chủ động trước khi kiểm work:
adb shell monkey -p com.example.notes 1
~~~

Lệnh `monkey` chỉ minh họa kích hoạt launcher activity; nếu app/runner khác dùng tap hoặc `adb shell am start -n package/activity`. Khi app còn force-stopped, không kỳ vọng WorkManager job chạy theo lịch ngay; sau explicit launch mới quan sát reschedule/re-arm.

**Không** gọi `pm clear` hoặc uninstall để test tính bền vững của local N01, vì hai thao tác này xóa dữ liệu app và không cùng phép thử.

### 9.5. Thử trình tự Save → restart → A→B

~~~text
T0: A signed in, N01-A localRevision3.
T1: Open Detail/Edit N01-A, verify content.
T2: Edit body, press Save.
T3: Room commits N01-A revision4 + outbox A.
T4: Move to background, kill process.
T5: Reopen:
    - Screen Restoring while session validation.
    - If A valid: List/Search/Detail/Edit show revision4.
    - If session invalid: no plaintext A from restored state.
T6: Switch to B:
    - No N01-A anywhere in B.
    - No A sync using B credentials.
T7: Switch back A:
    - Revision4 visible from Room if still pending,
      or compatible newer server version after sync.
~~~

Nếu T2 mới gõ mà **chưa Save**, expected phụ thuộc explicit-save/autosave policy. Không gọi mất data nếu user đã Discard, và không hiển thị "Đã lưu" trước Room commit.

### 9.6. Offline → process death → online

~~~text
A offline edits N01 and Save commits Room+outbox.
Process dies BETWEEN Room commit and enqueue WorkManager.
App reopens offline:
  A sees locally saved N01; pending sync.
Switch B:
  Cannot see N01-A, cannot upload op-A using B token.
Switch back A, network returns:
  Startup/session activation re-arms pending outbox A.
  Worker sends operation with A credentials and idempotency key.
  Local ACK updates A op only under revision/claim guards.
~~~

Khi backend không sẵn sàng, PASS có thể là **outbox còn + retry phù hợp**, không buộc label SYNCED tức thời. App cần phân biệt Saved on device và Synced to cloud.

### 9.7. Navigation restoration không quyết định business data

Saved route chỉ nói người dùng *từng* mở Note N01. Room và server với quyền hiện tại quyết định nội dung. Nếu bản server đổi, note bị archive/trash, hoặc account thay, không dùng body cũ trong `SavedStateHandle` làm nguồn chính sau restart.

---

## 10. Server: account isolation không chỉ ở Room

### 10.1. API yêu cầu principal đúng

~~~http
GET /v1/notes/N01 HTTP/1.1
Host: api.example.invalid
Authorization: Bearer <token-for-B>
Accept: application/json
~~~

Nếu N01 chỉ thuộc A, backend phải từ chối B (thường 404 để không tiết lộ existence, hoặc 403 theo API policy). Nếu B có N01 cùng ID, trả **N01-B**. Server cần xác thực principal, áp owner filter ở mọi list/search/detail/edit/delete/upload/attachment route. Client không được xem `?accountId=A` từ deep link là bằng chứng authorization.

### 10.2. Bảng kiểm API

| Request | Principal | Kết quả đúng |
|---|---|---|
| List | A | Chỉ notes A |
| Search N01 | A | N01-A |
| Detail N01 | A | N01-A |
| PUT N01 | A | Chỉ update A/N01 |
| GET N01 | B chưa có N01 | 404/403, không lộ A |
| GET N01 | B có N01 riêng | N01-B |
| PUT N01 | B | Chỉ B/N01 đổi |
| Attachment A GET | B | Denied |
| Upload batch A with B token | B | Backend reject |
| Delete account A | A | Token A revoked; old upload rejected |

### 10.3. Cross-account caching

- Response cache của HTTP/Retrofit phải tuân Cache-Control/auth, không trả A với request B chỉ vì URL `/notes/N01` giống nhau.
- Repository không nên có biến singleton `lastOpenedNote` chỉ key bằng noteId.
- Paging/RemoteMediator cursor và search index scope bằng `(accountId,queryKey)`.
- Image loader memory/disk cache key nên bao gồm owner + attachment content revision, và policy clear/partition khi switch.
- Attachment remote URLs/private files phải kiểm owner/backend auth, không phát URL public vĩnh viễn cho dữ liệu riêng.
- PendingIntent/notification/widget state có thể chứa N01-A; cần update/clear theo owner policy.

### 10.4. ACK A đến muộn khi B active

~~~text
A/N01 revision4, outbox op-A sent.
User switches to B/N01 revision2.
Server commits op-A, ACK returns late.

Correct:
  Conditional ACK for (acct-A, op-A, claimToken, revision4).
  No changes to B/N01 or B UI.
  If A already revision5, keep pending revision5.

Wrong:
  UPDATE notes SET syncState=SYNCED WHERE noteId='N01'
  or global snackbar "N01 saved" shown under B.
~~~

Một ACK trễ không được ghi đè nội dung mới hoặc xóa outbox operation mới. Account filter chỉ là một điều kiện; cần CAS/sequence/claim token theo kiến trúc sync.

### 10.5. Phiên đăng nhập sau process recreation

- Token cần lưu và refresh/revoke an toàn theo auth SDK/Android Keystore/storage policy.
- Không đặt access token vào WorkManager Data, log, deep link hoặc SavedStateHandle.
- Nếu người dùng ở offline, chính sách truy cập local cache sau token expiry phải được thiết kế và công bố; không tự chọn “cứ có accountId trong preferences là xem được”.
- Nếu sign-out hoàn tất, không restore route A với body cũ dù backend tạm không kết nối.

---

## 11. Kịch bản nghiệm thu thủ công trên thiết bị

### 11.1. Chuẩn bị bằng chứng và môi trường

~~~text
Project/applicationId: <lấy từ build hiện tại>
Source SHA / versionCode: <ghi thực>
Device / API / locale / density: <ghi thực>
Account test A: acct-A
Account test B: acct-B
Fixture mode B: no N01 hoặc B owns N01
N01 fixture title/body/revision: <theo ca tương ứng>
Network: online / offline / reconnect
Room schema version: <ghi thực>
Backend: sandbox/test environment
WorkManager operation IDs: <IDs thuộc account>
~~~

Không dùng dữ liệu production thật. Nếu fixture N01 của dự án khác ví dụ trong bài, **không tự sửa dữ liệu gốc**; cập nhật expected values và giữ mã N01.

### 11.2. Hành trình 1 — A kiểm từng màn hình

1. Đăng nhập A, xác minh Account settings hiển thị A và Session SignedIn(A).
2. Home: tìm dòng N01, đọc title, trạng thái sync, sort/archive filter.
3. Search: nhập `N01` hoặc từ khóa đặc trưng trong body A, assert chỉ kết quả A.
4. Detail(N01): assert **title, body, owner, revision**; không chỉ ID.
5. Edit(N01): prefilled text đúng A, Save nếu bài cần cập nhật revision; xác nhận message “Đã lưu trên thiết bị”.
6. Nếu có attachment, xem thumbnail/file của A và kiểm revision/owner; không dùng ảnh cá nhân thật.
7. Nếu có favorite/archive/trash/notebook filters, mở từng màn và kiểm trạng thái theo policy A.
8. Nếu có notification/widget/deep link, thử mở N01-A trong session A và ghi kết quả.
9. Ghi local DB/server/outbox evidence bằng công cụ test được phép; không dump tokens/PII.

### 11.3. Hành trình 2 — A→B, B không có N01

1. Đang ở Detail/Edit(N01-A), cố ý tạo một draft chưa Save để test chính sách Save/Discard/Cancel.
2. Chọn switch B; lúc switch **không có flash text A** trong màn B, loading, snackbar hay preview.
3. Xác minh B đã authenticated; Home và Search không có N01-A.
4. Mở route cũ `note/N01`: Not found hoặc chuyển tài khoản có xác thực, không hiển thị A.
5. Nhấn Back tới root hoặc exit theo app policy, không trở lại màn Edit/Detail của A.
6. Kiểm attachment cache, notification/widget A nếu có đã ẩn/hủy theo security policy.
7. Sync status B không hiện pending operations A; không gửi outbox A với token B.
8. Ghi evidence của từng màn và account.

### 11.4. Hành trình 3 — A→B, B có N01 trùng ID

1. Dùng fixture B/N01 với title/body B khác A.
2. Switch A→B và mở Detail(N01) từ Search hoặc deep link.
3. Assert B title/body/revision, không có thumbnail/attachment A.
4. Sửa N01-B và Save; query A/N01 vẫn y nguyên.
5. Switch A: N01-A vẫn đúng. Đây là test quan trọng hơn việc chỉ kiểm `noteId==N01`.

### 11.5. Hành trình 4 — B→A→restart

1. Chuyển từ B về A, kiểm lại N01-A đã lưu trong Room/server.
2. Mở Detail(N01-A), đưa app về nền.
3. Tạo process death có kiểm soát, xác nhận process được tạo mới khi mở lại.
4. Trong state `Restoring` không hiển thị plaintext A từ route cũ.
5. Nếu A session hợp lệ, Home/Search/Detail/Edit N01 dùng dữ liệu A; nếu auth không còn hợp lệ, màn gated sign-in chứ không mở note từ SavedStateHandle.
6. Với force-stop, ghi ca riêng và mở app thủ công rồi mới kiểm Worker.
7. Mở lại khi offline, kiểm local save/pending; đưa mạng trở lại để xác minh re-arm và ACK đúng owner.
8. Ghi phiên bản/trace và toàn bộ kết quả PASS/FAIL theo màn.

### 11.6. Hành trình 5 — Request A đến muộn sau khi B đã active

Dùng fake server giữ response:

~~~text
A GET /notes/N01 bắt đầu.
A switch sang B.
B load Detail(N01) của B.
Server trả HTTP response của A trễ 3 giây.
~~~

Expected: B UI và Room B không thay đổi. Nếu policy cho phép A background sync, chỉ Room A có thể cập nhật theo phiên bản được kiểm, không hiển thị ở B.

Đừng dựa vào “chuyển tài khoản đủ nhanh” để test race không ổn định; dùng fake HTTP delay/controllable dispatcher và event logging có thứ tự rõ.

### 11.7. Phương pháp ghi status

| Nhãn | Khi dùng |
|---|---|
| `PASS` | Có assertion/quan sát và evidence khớp invariant |
| `FAIL` | Có bằng chứng sai owner, sai nội dung, mất commit hoặc lỗi xử lý |
| `NOT_APPLICABLE` | Feature/screen không tồn tại trong app, có lý do |
| `BLOCKED` | Không thể chạy vì thiếu account/test server/device/permission, nêu blocker |
| `UNVERIFIED` | Có feature nhưng chưa kiểm hoặc thiếu bằng chứng, không được gọi PASS |

Khi N01 không xuất hiện trên Home, phải xác định filter/archive/trash trước khi gọi mất data. Khi UI hiện đúng nhưng API B vẫn trả dữ liệu A nếu gọi trực tiếp, **bảo mật chưa PASS**.

---

## 12. Kiểm thử tự động cho N01

### 12.1. Pyramid kiểm thử

| Tầng | Điều chứng minh | Cách thực hiện |
|---|---|---|
| Unit Kotlin | Session generation, map UI state, owner guards | JUnit/coroutines test |
| Room integration | Khóa account + note ID, query/update, outbox atomicity | In-memory/file-backed Room |
| Repository/HTTP | Token principal, response owner, delayed callbacks, 401/403/404 | Fake server/MockWebServer |
| Worker integration | Account-scope/constraints/retry/cancel/race | WorkManager TestDriver + fake sync |
| Compose UI | Không render A ở B, back stack/edit state | Compose UI test |
| Device end-to-end | Process recreation, force-stop, navigation, auth, files, server | Emulator/device + ADB |
| Release regression | Update migration, cache/backup/account deletion | Device matrix |

Một test DAO pass không chứng minh navigation cache đúng; một Compose screenshot pass không chứng minh backend authorization đúng. Tầng nào cần bằng chứng của tầng đó.

### 12.2. Test Room: hai account cùng N01

Giả sử project có `NotebookDatabase` là RoomDatabase và expose `noteDao()`. Code test Android minh họa:

~~~kotlin
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NoteAccountIsolationTest {
    private lateinit var db: NotebookDatabase
    private lateinit var dao: NoteDao

    @Before
    fun setup() {
        db = Room.inMemoryDatabaseBuilder(
            ApplicationProvider.getApplicationContext(),
            NotebookDatabase::class.java
        ).build()
        dao = db.noteDao()
    }

    @After
    fun tearDown() {
        db.close()
    }

    @Test
    fun sameNoteIdIsOwnedByTwoAccounts() = runBlocking {
        dao.upsert(
            NoteEntity(
                accountId = "acct-A",
                noteId = "N01",
                title = "N01-A",
                body = "body A",
                localRevision = 3,
                serverVersion = "v3",
                updatedAtMillis = 100L
            )
        )
        dao.upsert(
            NoteEntity(
                accountId = "acct-B",
                noteId = "N01",
                title = "N01-B",
                body = "body B",
                localRevision = 1,
                serverVersion = "v1",
                updatedAtMillis = 200L
            )
        )

        val a = requireNotNull(
            dao.observeDetail("acct-A", "N01").first()
        )
        val b = requireNotNull(
            dao.observeDetail("acct-B", "N01").first()
        )

        assertEquals("body A", a.body)
        assertEquals("body B", b.body)
        assertNotEquals(a.accountId, b.accountId)

        // Mutating B cannot mutate A.
        assertEquals(
            1,
            dao.updateText(
                "acct-B", "N01", "N01-B-edited",
                "body B new", 300L
            )
        )
        assertEquals(
            "body A",
            dao.observeDetail("acct-A", "N01")
                .first()?.body
        )
    }
}
~~~

Lớp `NotebookDatabase` là class của app/test harness cần định nghĩa với entity `NoteEntity` và DAO đã nêu, không phải Android API tự cung cấp. Với app dùng encrypted DB/migrations, test thêm file-backed Room trên đúng schema và security config.

### 12.3. Test B không có N01

~~~kotlin
@Test
fun accountWithoutN01GetsNoResult() = runBlocking {
    dao.upsert(
        NoteEntity(
            "acct-A", "N01", "N01-A", "body A",
            3L, null, 100L
        )
    )

    assertEquals(
        null,
        dao.observeDetail("acct-B", "N01").first()
    )
    assertEquals(
        0,
        dao.updateText(
            "acct-B", "N01", "wrong", "wrong", 200L
        )
    )
}
~~~

Test này phải được đặt trong **test class có setup/teardown database** như mục 12.2, không chạy riêng nếu `dao` chưa khởi tạo. Nhận diện N01 của A chỉ bằng mã ID sẽ làm test PASS sai; assertion phải có owner.

### 12.4. Test Flow switch A→B và delayed emission

Chuẩn bị fake repository có hai flows độc lập:

~~~kotlin
interface NotesRepository {
    fun observeHome(accountId: String): Flow<List<NoteEntity>>
}

class FakeNotesRepository(
    private val byAccount: Map<
        String,
        MutableStateFlow<List<NoteEntity>>
    >
) : NotesRepository {
    override fun observeHome(
        accountId: String
    ): Flow<List<NoteEntity>> =
        requireNotNull(byAccount[accountId])
}
~~~

Kịch bản kiểm:

~~~text
1. sessions emits SignedIn(acct-A,epoch=1).
2. Observe notes flow: Ready(A,N01-A).
3. sessions emits SignedIn(acct-B,epoch=2).
4. UI gate first hides Ready(A) if it is cached.
5. notes flow emits Loading(B,2) then Ready(B,N01-B).
6. A flow emits again / HTTP response A completes.
7. UI still displays Ready(B,N01-B) only.
~~~

`flatMapLatest` cancel subscription A, nhưng test phải kiểm **UI gate** với state/session mismatch; mutation của repository sau HTTP callback vẫn cần check owner/revision. Không dùng một Fake global Flow để chứng minh thỏa toàn bộ security properties.

### 12.5. Compose UI test không nhìn thấy N01-A dưới B

~~~kotlin
// Pseudocode Compose UI test: test tags và flows phụ thuộc app.
@Test
fun switchingToBDoesNotShowAContent() {
    // Given current session A, Home shows N01-A.
    // When user selects account B, session enters Switching.
    // Then neither N01-A title nor N01-A body exists in semantics.
    // When B login succeeds, B title is displayed if B owns N01.
    // When pressBack(), old Detail/Edit A is not restored.
}
~~~

Một test thật có thể dùng `createAndroidComposeRule<MainActivity>()`, fake session repository, `onNodeWithText(...).assertDoesNotExist()` và `onNodeWithText(...).assertIsDisplayed()`. Chú ý Text có thể có merged/unmerged semantics; thiết kế test tags cho các màn và dùng title/body riêng để assert.

**Quan trọng:** kiểm **ngay trong switching state**, không chỉ ảnh chụp sau khi B loaded; rò rỉ một frame vẫn là lỗi privacy.

### 12.6. WorkManager integration test

Với `WorkManagerTestInitHelper`, `TestDriver` và repository giả:

~~~text
Given:
  Room outbox contains (acct-A, op-A, noteId=N01).
  Session has switched to acct-B.
  Work "notes-sync-A" is ENQUEUED.

When:
  TestDriver marks network constraints met.

Expect:
  No request sends op-A with B token.
  B/N01 unchanged.
  A outbox retained or properly canceled per policy.

When:
  Session returns to acct-A and work is re-armed.

Expect:
  Exactly the intended A operation is processed
  under A principal, with idempotent retry.
~~~

Đây là **test specification**, không phải lời khẳng định Worker nào cũng sẽ có trạng thái công việc giống nhau. Nếu single-active policy dùng `Result.success()` để skip A khi B active, A's pending outbox vẫn phải re-arm sau khi A login lại.

### 12.7. Process death thực cần file-backed DB

`Room.inMemoryDatabaseBuilder` phù hợp test DAO nhưng dữ liệu của in-memory DB mất khi process chết. Để kiểm N01 còn sau restart, dùng **file-backed Room** hoặc app database thật trong instrumented/end-to-end test. Không báo “process death persistence PASS” chỉ vì in-memory test đã pass.

### 12.8. Fake server kiểm authorization độc lập UI

~~~text
Server seeded:
  A owns N01-A.
  B owns N01-B or no N01.

Requests:
  GET N01 with B token -> only B record / 404.
  PATCH N01 with B token -> only B modified.
  GET A attachment with B token -> denied.
  POST A outbox operation with B token -> denied.
  A request returns late after B login -> client never maps it to B.
~~~

Test auth trên **backend**, không chỉ fake API client trả data đúng. Nếu backend thật là bên ngoài nhóm, dùng sandbox/contract tests theo quyền được cấp và không thử truy dữ liệu người dùng thật.

---

## 13. Chẩn đoán lỗi N01 theo chứng cứ

### 13.1. Cây quyết định khi “N01 biến mất” hoặc “N01 của A hiện dưới B”

~~~mermaid
flowchart TD
    Symptom[Wrong or missing N01] --> Session[Verify active authenticated account]
    Session --> Owner{Does UI owner match session?}
    Owner -->|No| UILeak[Session/Flow/Navigation state leak]
    Owner -->|Yes| DB[Query Room accountId + N01]
    DB --> Record{Right record and revision in Room?}
    Record -->|No| Persistence[DAO scope / save / migration / restore]
    Record -->|Yes| Filters[Check archive/trash/query/paging filters]
    Filters --> Route{Correct UI route/render?}
    Route -->|No| Cache[Compose saved state / image cache / back stack]
    Route -->|Yes| Sync[Check WorkManager, API and server owner]
    Sync --> Remote{Server principal/record match?}
    Remote -->|No| Auth[Authorization/outbox/cache bug]
    Remote -->|Yes| Expected[Review fixture and expected outcomes]
~~~

Đừng bắt đầu bằng cách xóa database hoặc clear app data; làm vậy xóa mất bằng chứng và có thể che bug migration/account isolation.

### 13.2. Triệu chứng thường gặp

| Triệu chứng | Nghi vấn | Bằng chứng cần thu |
|---|---|---|
| B Home thấy N01-A ngay khi switch | UI gate giữ emission A | Session owner/epoch + UI state |
| B Home đúng, Search lại có N01-A | Search query thiếu accountId | DAO/FTS SQL + queryKey |
| Home B không có N01, Detail B mở nội dung A | Detail DAO chỉ dùng noteId | Room query + nav route |
| B N01 text đúng, ảnh lại của A | Image cache key thiếu owner/revision | Image model/key + file ownership |
| B bấm Back vào Edit A | Restored navigation stack | NavBackStackEntry/saveState |
| B nhận snackbar “Đã đồng bộ N01-A” | Global sync events không scope | WorkInfo/notification events |
| Sau restart N01-A thành N01-B | SavedStateHandle/cache identity collision | Restored route/VM/DAO |
| Sau restart N01 mất khi đang offline | Save chưa commit hoặc DB bị clear | Transaction logs/Room file |
| Sau reconnect N01 A bị ghi đè | Sync ACK stale/revision CAS thiếu | Outbox op/version trace |
| Worker A dùng token B | Worker fetch global activeToken | Work input/auth repository |
| Server B đọc được N01-A | Backend authorization thiếu | API integration test |
| A trở lại nhưng không thấy N01 | Archived/filter/pending conflict | Actual DB row + filters |
| Room A đúng, UI A hiện bản cũ | StateFlow/cache chưa invalidate | Flow subscription and UI key |
| App tự mở N01-A khi chưa login | Restored route trước auth gate | Startup trace |
| Widget vẫn hiện N01-A sau switch B | Widget snapshot chưa clear | Widget update path |
| Account bị xóa nhưng N01 hồi sinh | Pending Worker/token/back-end | Deletion test + outbox |
| Đã logout nhưng cache file A vẫn mở từ URL B | Cache/auth scope sai | Remote file ACL/cache control |
| B có N01 trùng ID mà test báo PASS dù hiện A | Assertion chỉ so noteId | Assert title/body/owner |

### 13.3. Logging an toàn

Có thể log **opaque owner key**, note ID test, session generation, operation ID và revision trong môi trường test:

~~~text
[session] activeScope=acct-B epoch=14
[room] query scope=acct-B noteId=N01 found=true rev=1
[nav] route=detail/N01 validatedScope=acct-B
[sync] op=op-A ownedScope=acct-A skipped(current=B)
[ui] render scope=acct-B contentRev=1
~~~

Những dòng này là **trace giả định**, không có process/DB nào được thực sự chạy trong nhiệm vụ soạn bài. Không log access tokens, note body của người thật, private URL hoặc email; account scope trong production nên dùng opaque IDs nếu logs có thể được chia sẻ.

### 13.4. Thứ tự điều tra an toàn

1. Xác minh app build identity và fixture N01.
2. Xác minh authenticated account và phiên chuyển (không chỉ nhãn avatar).
3. Đọc account-scoped Room record và outbox.
4. Kiểm query/paging/filter và restored nav state.
5. Kiểm request owner, token principal, server ACL, response/ACK revision.
6. Kiểm cache ảnh, file đính kèm, widgets/notifications.
7. Tái hiện với fake server delay và process restart; viết regression test.
8. Chỉ reset test fixture khi đã bảo quản bằng chứng phù hợp.

Không cần đo hiệu năng trước khi đã đảm bảo dữ liệu đúng owner. Một app cuộn rất mượt mà làm lộ N01-A sang B vẫn **FAIL**.

---

## 14. Ma trận nghiệm thu 60 ca N01

Mỗi ca độc lập hoặc ghi rõ biến thể fixture. Với feature không có trong app ghi `NOT_APPLICABLE`. Test phải chạy ở release-like build khi cần kiểm chính sách auth/navigation/caching, và bằng dữ liệu giả.

| Mã | Kiểm thử | Kết quả bắt buộc |
|---|---|---|
| N01-01 | Đăng nhập A | Session xác thực A |
| N01-02 | Home A | Có N01-A đúng title |
| N01-03 | Search A theo `N01` | Chỉ N01-A |
| N01-04 | Detail A | Body đúng A |
| N01-05 | Edit A | Prefill title/body A |
| N01-06 | Save A online | Room version cập nhật và sync status đúng |
| N01-07 | Save A offline | Room+outbox A commit |
| N01-08 | A có pin/favorite | State thuộc A |
| N01-09 | A archive/trashed N01 | Home/filter theo policy A |
| N01-10 | A attachment preview | Chỉ file/thumbnail A |
| N01-11 | A mở deep link N01 | Route được xác thực dưới A |
| N01-12 | A notification N01 | Không bypass owner gate |
| N01-13 | A widget N01 | Hiển thị theo owner phù hợp |
| N01-14 | A→B transition | Không flash text/ảnh A |
| N01-15 | B chưa có N01: Home | Không có N01-A |
| N01-16 | B chưa có N01: Search | Không có N01-A |
| N01-17 | B chưa có N01: Detail | Not found/no access |
| N01-18 | B chưa có N01: Edit | Không mở draft A |
| N01-19 | B nhấn Back sau switch | Không về màn A |
| N01-20 | B mở deep link có owner=A | Không tin URL, gate |
| N01-21 | B mở notification còn từ A | Không lộ content A |
| N01-22 | B widget/shortcut | Không còn snapshot A |
| N01-23 | B N01 cùng ID (fixture collision) | Chỉ title/body B |
| N01-24 | B sửa N01 cùng ID | A/N01 giữ nguyên |
| N01-25 | B attachment ID trùng A | Không reuse bytes A |
| N01-26 | B search query/cursor | Không dùng cursor A |
| N01-27 | B filters/archive/pin | Không mang trạng thái riêng A |
| N01-28 | B sync indicator | Không hiển thị Work A |
| N01-29 | B HTTP GET A/N01 | Backend deny đúng policy |
| N01-30 | B HTTP PUT A/N01 | Backend deny |
| N01-31 | B request A attachment | Backend deny |
| N01-32 | B sync operation có owner=A | Client không gửi hoặc backend deny |
| N01-33 | HTTP GET A trả trễ sau switch B | Không ghi B state |
| N01-34 | HTTP ACK A trả trễ | Không ghi B Room/outbox |
| N01-35 | A revision5 khi ACK revision4 | Không xóa pending revision5 |
| N01-36 | Error toast A đến khi B active | Không lộ nội dung A |
| N01-37 | Session token A hết hạn | Không dùng B token để retry A |
| N01-38 | B session login fail | Không hiện data A dưới nhãn B |
| N01-39 | Switch khi A có dirty draft | Save/discard/cancel rõ ràng |
| N01-40 | Save lỗi Room | Không thông báo đã lưu |
| N01-41 | App rotate ở Detail A | Đúng A và N01 |
| N01-42 | Activity recreate khi Edit A | State theo policy, không mất commit |
| N01-43 | Process death sau Room commit | N01 vẫn tồn tại khi A authenticated |
| N01-44 | Process death trước Save | Theo draft policy, không hứa dữ liệu đã lưu |
| N01-45 | Force-stop rồi mở thủ công | N01 đúng, pending re-arm nếu hợp lệ |
| N01-46 | App startup restoring session | Không render data owner cũ |
| N01-47 | Reopen B từ restored route N01-A | Không hiển thị A |
| N01-48 | A→B→A sau restart | N01-A đúng revision |
| N01-49 | Offline A save, kill trước enqueue | Outbox A tồn tại, startup re-arm |
| N01-50 | B online khi A outbox pending | Không upload bằng B token |
| N01-51 | Quay A online | A Work được drain đúng owner |
| N01-52 | Worker canceled sau network commit | ACK vẫn account/revision scoped |
| N01-53 | N01 conflict server/local | Hiển thị conflict của đúng owner |
| N01-54 | N01 bị xóa/tombstone trên server | Không tự phục hồi sai owner |
| N01-55 | Account A logout | Không còn route A trong B |
| N01-56 | Account A deletion | Không resurrect từ pending work |
| N01-57 | Clear app data/uninstall | Không kỳ vọng local Room còn |
| N01-58 | App update + Room migration | Dữ liệu owner/revision giữ đúng |
| N01-59 | Report có source/version/account fixture | Kết quả có thể tái hiện |
| N01-60 | Tất cả màn đã triển khai PASS | Không cross-account leak, đúng restart |

### 14.1. Có PASS phải có evidence

~~~text
case: N01-23
fixtureMode: B_HAS_OWN_N01
build: <source revision + versionCode>
activeAccount: acct-B
route: detail/N01
expectedTitle: "N01 — ghi chú riêng của B"
actualTitle: <đọc từ màn thực tế>
roomKey: (acct-B, N01)
serverPrincipal: acct-B (nếu có request)
status: PASS / FAIL / BLOCKED
evidence: <test ID + screenshot redacted + trace>
~~~

Dòng `actualTitle` chưa được điền vì đây là mẫu; không viết `PASS` nếu không có test đã chạy. Screenshots có thể hỗ trợ, nhưng test DB/backend mới chứng minh không có quyền truy cập chéo.

### 14.2. Không trộn các ca

- N01-15 đến N01-18 dùng **B không có N01**.
- N01-23 đến N01-25 dùng **B có N01 riêng**.
- N01-43 kiểm **Room commit trước process death**; N01-44 kiểm **draft chưa Save**, không được cho cùng expected.
- N01-45 là **force-stop + manual relaunch**, không thay thế OS process death N01-43.
- N01-57 cố ý xóa app data nên kết quả khác N01-43/48.
- N01-56 là **account deletion**, khác logout có thể giữ dữ liệu A theo policy.

Đếm 60 ca không đồng nghĩa tất cả 60 feature đều bắt buộc có. Điều kiện nghiệm thu là **mọi điểm truy cập N01 thực được triển khai đều tuân identity/durability**, và những ca không áp dụng được giải thích.

---

## 15. Bài thực hành: sáu tình huống độc lập

### 15.1. Quy tắc giải bài

Đây là **sáu bài kiểm thử giả định** lấy mã N01 từ đề. Các account IDs, tiêu đề, body, phiên bản và mốc thời gian chỉ là **fixture minh họa**, không phải bộ dữ liệu N01 chính thức. Mỗi case độc lập; không tự mang dữ liệu N01-B từ case B sang case A (B trống), cũng không áp force-stop của case C cho test WorkManager khác.

Với mỗi bài, hãy nêu:

1. Account đang authenticated và N01 identity đầy đủ.
2. Kỳ vọng theo màn hình/route.
3. Nguồn dữ liệu Room/Flow/HTTP/cache/outbox.
4. Bất biến nào có nguy cơ vi phạm.
5. Bằng chứng/test nên thu và sửa lớp nào.
6. Kết luận PASS/FAIL/UNVERIFIED theo **dữ kiện đã cho**, không dựa trên giả thuyết chưa đo.

### 15.2. Case A — B không có N01, nhưng Back dẫn về A

~~~text
T0: A đăng nhập.
    A/N01 title="N01-A", body="Bài học Kotlin của A".
T1: A mở Home -> Search -> Detail(N01) -> Edit(N01).
T2: A chọn Switch account, đăng nhập B thành công.
    B chưa có N01.
T3: Home B không có N01.
T4: Search B trả empty.
T5: User nhấn Back hai lần:
    app hiện Detail(N01-A) và title của A trong 1 giây.
T6: App tự điều hướng về Home B.
~~~

**Câu hỏi A:**

1. Home B và Search B đúng có đủ PASS tổng thể không?
2. Lỗi ở lớp nào và vì sao thấy A chỉ một giây vẫn nghiêm trọng?
3. Bấm `Back` sau switch phải có kết quả nào?
4. Có nên giữ `popUpTo(saveState=true)` để khôi phục Detail A cho B không?
5. Đưa ra một sửa ở navigation và một sửa ở repository/UI gate.
6. Viết assertion quan trọng nhất của Compose UI test.

### 15.3. Case B — Hai tài khoản có cùng N01 và thumbnail trùng cache key

~~~text
A:
  (acct-A,N01)
  title="N01-A", body="Body-A"
  attachmentId="cover-01", revision=4
  thumbnail màu xanh (fixture)

B:
  (acct-B,N01)
  title="N01-B", body="Body-B"
  attachmentId="cover-01", revision=2
  thumbnail màu đỏ (fixture)

Code hiện tại:
  Room DAO WHERE accountId=:account AND noteId=:noteId
  Compose Detail dùng DAO đúng owner.
  Image loader cache key chỉ = attachmentId.

Quan sát:
  B mở N01 thấy title/body B đúng,
  nhưng thumbnail vẫn là màu xanh của A.
~~~

**Câu hỏi B:**

1. Có thể cho qua vì body B đúng không?
2. Nhóm component nào đang sai?
3. Key ảnh đúng nên chứa những thành phần nào?
4. Cần kiểm gì ở attachment endpoint và file URI?
5. Nếu B sửa body N01-B, A/N01 phải thay đổi không?
6. Vì sao test `noteId=="N01"` và một screenshot body B chưa đủ?

### 15.4. Case C — N01 đã Save, process death khác force-stop

~~~text
A/N01 localRevision=3, body="old".
A offline, Edit N01:
  body="draft saved offline".
User nhấn Save.
Room note revision4 + outbox op-A được commit thành công.
App hiện "Đã lưu trên thiết bị".
Process bị hệ thống kill trước khi enqueue Worker.
App được mở lại, A session vẫn hợp lệ.
Room file-backed DB vẫn có (acct-A,N01, revision4).
Không có WorkInfo ENQUEUED cho op-A.
Mạng vẫn offline.
~~~

**Câu hỏi C:**

1. Sau mở lại, Home/Detail/Edit A phải hiện body nào?
2. Worker không được enqueue có đồng nghĩa dữ liệu mất không?
3. Phải làm gì trên startup/session activation để phục hồi sync?
4. Nếu người dùng lúc đó switch B, có được upload op-A bằng B token không?
5. Force-stop thay process death có ý nghĩa gì khác?
6. Test chỉ dùng in-memory Room có chứng minh persistence của case này không?

### 15.5. Case D — HTTP response A đến sau khi B đăng nhập

~~~text
A/N01 localRevision=5.
B/N01 localRevision=2, body="B-body".
GET /notes/N01 với token A bắt đầu.
User đổi sang B (sessionEpoch từ 11 sang 12).
B Detail(N01) hiển thị đúng "B-body".
Sau 5 giây GET A mới trả:
  accountId=acct-A, noteId=N01,
  body="A-new", serverVersion=v6.

Implementation lỗi:
  Global lastOpenedNote.value = response.asNote()
  Detail B subscribe global lastOpenedNote.
~~~

**Câu hỏi D:**

1. Tại sao rò dữ liệu ngay cả khi Room query đã account-scoped?
2. `flatMapLatest` có chữa được mọi trường hợp không?
3. Response A có được lưu vào Room A khi B active không?
4. Gợi ý cấu trúc state và điều kiện trước local commit.
5. Bảo mật backend cần kiểm gì nếu B biết ID N01 của A?
6. Nêu test fake-server deterministic để bắt bug.

### 15.6. Case E — Outbox A, WorkManager B và ACK cũ

~~~text
A/N01 revision4, outbox op-A revision4 PENDING.
A đang offline, rồi switch B.
B/N01 revision2 có body riêng.
Network trở lại.
Worker cũ A đã được enqueue.
Worker sử dụng SessionRepository.activeAccessToken,
hiện là token B, rồi gửi op-A lên API.
Server kiểm token B và trả HTTP 403.
Worker retry.
Trong lúc đó A/N01 đã được sửa tiếp thành revision5
bởi một luồng khác, outbox op-A5 pending.
Sau khi A đăng nhập lại, một ACK của op-A4 đến muộn.
~~~

**Câu hỏi E:**

1. Sai lầm của Worker là gì?
2. Có nên retry `403` mãi không?
3. Phải gắn những khóa nào với operation/ACK?
4. ACK revision4 có được clear pending revision5 không?
5. Nên làm gì với pending A khi switch B theo single-active policy?
6. Cần test nào chứng minh account isolation và idempotency?

### 15.7. Case F — Notification và route được restore sau logout

~~~text
A/N01 có nội dung riêng.
Ứng dụng gửi local notification:
  "N01-A: ghi chú riêng" (fixture).
A logout; B đăng nhập.
Notification A vẫn trong system shade.
B nhấn vào notification A.
PendingIntent route: note/N01?accountId=acct-A.
App mở Detail(N01) từ cache A mà không kiểm session.
B nhìn thấy body A.

Sau đó account A được xóa ở backend,
nhưng app còn một Worker A có pending upload.
~~~

**Câu hỏi F:**

1. Có bao nhiêu điểm lộ hoặc nguy cơ trong luồng này?
2. Có nên tin `accountId=acct-A` trong PendingIntent?
3. Notification và Widget nên xử lý thế nào khi A logout/switch?
4. Cần re-auth hoặc account-switch gate ra sao khi click link?
5. Sau account deletion, ngăn Worker cũ làm sống lại N01-A thế nào?
6. Test regression bao gồm những tầng nào?

---

## 16. Đáp án và lập luận theo từng tình huống

### 16.1. Đáp án A — Back stack của A hiện dưới B

1. **Không PASS.** Home B và Search B đúng chỉ chứng minh hai điểm truy cập đã được scope; Back còn mở nội dung A nên vi phạm `INV-04`, `INV-06`. Lộ dù **một giây** vẫn là tiết lộ nội dung sai người dùng.
2. Nghi phạm gần nhất là **Navigation back stack/saved state** của A được giữ hoặc restore khi B đang active; Detail route dùng cached ViewModel hay body A trước khi account check. Cần xác minh thêm code để tìm root cause cụ thể.
3. Sau khi B authenticated, Back chỉ được điều hướng trong **stack B** hoặc thoát/đến sign-in theo policy; không hiện màn cũ chứa data A.
4. **Không.** `saveState/restoreState` hữu ích cho tab stacks **cùng owner**, không dùng để restore Detail(N01-A) sang B. Khi switch, clear/partition account graph và validate every restored route.
5. Navigation: tạo `NavHost`/back stack mới theo owner/session epoch, không restore state A. UI/repo: Root gate theo session, Detail query `(accountId, noteId)` và render chỉ khi screen owner/epoch khớp authenticated session.
6. UI test: sau switch B, chạy Back và assert **`"N01-A"`/`"Bài học Kotlin của A"` không tồn tại trong cây semantics** ở mọi bước, bao gồm switching state; B không có N01 nên route phải NotFound/no-access.

**Kết luận:** FAIL dù Home/Search không lộ. Nên thêm regression test cho back stack và process restoration; không sửa bằng cách delay 1 giây để che transition.

### 16.2. Đáp án B — Body đúng nhưng thumbnail sai owner

1. **Không PASS.** Thumbnail A vẫn có thể chứa dữ liệu riêng tư; mọi điểm hiển thị nội dung N01 phải account-scoped, không chỉ text.
2. Nghi phạm trực tiếp là **image cache key = attachmentId** thiếu account + revision. Cũng cần kiểm fetcher/URI/server ACL, vì cache lỗi có thể che sự cố authorization khác.
3. Key minh họa: `(accountScope, attachmentId, contentRevision, requestedSize)` nếu image loader cần phân biệt size variants; URI/versioned URL hoặc cache-key extension thích hợp theo thư viện. Tránh key chứa access token/email nhạy cảm. Khi đổi owner hoặc revision, request/cache không dùng bản A.
4. Backend attachment phải kiểm principal, owner và quyền truy cập; URI local phải thuộc storage scope hợp lệ. Khi A logout, UI/widget không được hiển thị cached image A dưới B. Disk cache có retention/account isolation phù hợp.
5. **Không.** B save chỉ đổi `(acct-B,N01)`; A/N01 phải giữ nguyên theo expected revision.
6. Assert chỉ `noteId=N01` hoặc body B chưa kiểm ảnh/owner/file. Cần screenshot fixture màu, cache metrics, account-scoped attachment metadata và server 403/404 test.

**Kết luận:** FAIL ở ảnh dù DAO text đúng. Chặn cache key collision và bảo vệ endpoint.

### 16.3. Đáp án C — Room commit thành công, Worker chưa enqueue

1. Sau mở lại A với session hợp lệ, Home/Detail/Edit phải hiển thị **`body="draft saved offline"`, localRevision4**, với trạng thái đã lưu trên máy nhưng còn pending sync.
2. **Không.** Room + outbox đã commit, nên nội dung bền trên file-backed DB. Chưa enqueue Worker chỉ nghĩa **chưa lên lịch tác vụ sync** ở thời điểm crash.
3. Startup/session activation cần query pending outbox thuộc A, **re-arm unique work A** khi được phép. Worker chọn pending operations từ Room, không tin chỉ một WorkInfo tồn tại. Khi online, sync qua token A, idempotency key và conditional ACK phù hợp.
4. **Không.** Nếu B active theo single-active policy, Worker A phải skip/cancel/hold, giữ outbox A để re-arm khi A quay lại; tuyệt đối không dùng token B.
5. Force-stop đặt package stopped, thường cần user chủ động mở app mới có reschedule; không kỳ vọng job chạy ngay khi package còn stopped. Cả hai không xóa Room đã commit, nhưng semantics scheduling khác.
6. **Không.** In-memory Room mất khi process kết thúc, nên dùng file-backed Room hoặc app DB thật + process restart, kiểm cả auth state và outbox sau mở lại.

**Kết luận:** N01 data persistence PASS dựa trên Room commit và test giả định, **sync scheduling cần khôi phục**; không gộp “pending” thành “lost”.

### 16.4. Đáp án D — Response A muộn khi B đang active

1. DAO đúng nhưng **global `lastOpenedNote`** không scoped; Detail B subscribe singleton nên response A có thể đè UI B trực tiếp.
2. `flatMapLatest` cancel upstream Flow khi session đổi, nhưng **không bảo đảm** một Retrofit callback/async job ngoài scope không ghi vào singleton, cũng không rollback request đã tới server. Cần owner/epoch guard ở writer/consumer và bỏ global cache không owner.
3. Theo **single active policy** có thể drop response A sau switch. Nếu app hỗ trợ multi-account background sync, có thể commit response hợp lệ vào **Room A**, nhưng phải qua server/auth/owner/revision guards; **không bao giờ vào B**.
4. State dạng `Ready(accountId, sessionEpoch, noteId, localRevision, content)`; Root chỉ render khi account+epoch khớp session, repository query Room bằng account+noteId. Trước commit kiểm response owner, expected revision/operation ID; không map mọi response theo `currentAccount`.
5. Server B request note A phải bị deny; ngay cả khi URL `/notes/N01`, backend gắn principal từ token B, không tin accountId client cung cấp.
6. Fake-server: treo response A bằng latch, switch B, assert B body, sau đó release A và assert **B vẫn giữ body B**, Room B unchanged; test thêm outbox/notification state.

**Kết luận:** FAIL ở global state leak; cần sửa cả publisher và screen guard.

### 16.5. Đáp án E — Token B gửi operation A và ACK revision cũ

1. Worker lấy **active token toàn cục** tại lúc chạy thay vì token/credential thuộc owner operation. Với single-active policy, nó phải kiểm A có đang active, nếu không skip/cancel; với multi-account policy, phải dùng A credentials riêng.
2. `403` cho sai principal/permission **không phải network transient**. Không retry vô hạn như `IOException`/5xx; dừng hoặc đưa vào trạng thái BLOCKED_AUTH, yêu cầu đăng nhập/switch hợp lệ. Không đổi operation owner để retry bằng token B.
3. Outbox key chứa `accountId, operationId, noteId, payloadRevision` (và lease/claim token nếu nhiều Worker), idempotency key bất biến. ACK chỉ update đúng owner+operation+claim+revision, không query chỉ bằng note ID.
4. **Không.** ACK revision4 chỉ xác nhận op-A4; pending revision5/op-A5 vẫn phải còn. UI A chưa thể báo Synced nếu revision5 chưa được server ACK.
5. Giữ pending A trong Room, cancel/skip work A theo single-active policy; khi A quay lại, re-arm đúng work A và sử dụng token A. `cancelUniqueWork` không đảm bảo HTTP đã gửi bị rollback.
6. Test fake server ghi principal/owner của mỗi request, reject cross-owner. Test offline→B→online→A; kiểm B không đổi, A op-A4 được xử lý idempotently khi hợp lệ, ACK cũ không clear op-A5.

**Kết luận:** FAIL ở worker account scoping và retry classification; backend đã từ chối đúng, nhưng client cần ngăn request sai từ đầu.

### 16.6. Đáp án F — Notification, deep link và account deletion

1. Các điểm cần sửa gồm: **notification còn hiển thị nội dung riêng A**, **PendingIntent mang owner chưa được xác thực**, **Detail dùng cache A dưới B**, và **pending Worker A có thể khôi phục note sau deletion** nếu backend không revoke/chặn. Còn các điểm khác như widget/cache phải rà soát nếu app có.
2. **Không.** `accountId=acct-A` trong PendingIntent là routing metadata, không phải auth credential. Current session B không được dùng route đó để truy xuất A; phải yêu cầu account switch/login hợp lệ và check server.
3. Khi logout/switch, hủy hoặc cập nhật notification có nội dung nhạy cảm theo owner; widget/shortcut phải refresh/clear owner-specific snapshots, tránh preview A còn tồn tại trên màn hình thiết bị khi B đang active.
4. Khi click link N01-A dưới B: hiện gate như “Ghi chú thuộc tài khoản khác” và cho phép user switch sang A **qua authentication**; chỉ sau A authenticated mới query Room/API A/N01. Nếu A đã bị xóa, trả NotFound/account unavailable.
5. Account deletion phải cancel/tag work A, xóa/hủy local outbox A theo policy, invalidate token, backend chặn mọi old request và race; xử lý file/cache/processor/retention. Không chỉ logout hoặc delete profile DB.
6. Regression tests cần: notification/widget removal, deep-link auth gate, NavBackStack restoration, backend authorization, WorkManager delayed retry sau delete và file-backed restart; dùng fixture và token giả, không lộ user data.

**Kết luận:** FAIL bảo mật và deletion. Sửa tại UI, navigation, auth, Worker **và backend**.

### 16.7. Không gộp dữ liệu của sáu case

| Case | B có N01 không? | Trigger chính | Lỗi/điểm cần xác minh |
|---|---|---|---|
| A | Không | Back sau A→B | Saved stack và UI gate |
| B | Có N01 riêng | Thumbnail cache collision | Attachment owner/revision |
| C | Không cần B N01 | Process death sau Save offline | Room durability, re-arm |
| D | Có N01 riêng | Delayed HTTP A | Global state/async owner |
| E | Có N01 riêng | Pending Worker A và ACK cũ | Auth/operation/revision |
| F | Không quy định B N01 | Notification A, deletion | Deep link auth, cleanup |

Đừng lấy `localRevision4` của C làm revision mặc định cho E hoặc coi screenshot đỏ/xanh của B là attachment của A trong F. Chỉ dùng dữ kiện của **case đang giải**.

### 16.8. Câu hỏi kiểm nhanh và gợi ý

1. Vì sao `SELECT WHERE noteId=N01` là sai trong local DB đa tài khoản? → Vì owner không được lọc.
2. Tại sao một `Ready(A)` có thể còn được UI đọc sau khi session chuyển B? → StateFlow có thể giữ emission cũ cho đến khi emission mới đến, nên cần gate.
3. Chỉ `popUpTo(saveState=true)` có làm B an toàn không? → Không, state A có thể được restore.
4. Vì sao WorkManager `cancelUniqueWork` không tương đương rollback? → HTTP request có thể đã commit.
5. B/N01 có title đúng nhưng ảnh sai owner thì PASS không? → FAIL.
6. Khi process death, nguồn bền cho nội dung đã Save là gì? → Room/file-backed DB/server theo policy, không chỉ `remember`.
7. Nếu user xóa app data thì N01 local còn không? → Không mong đợi, trừ sync/backup/restore được kiểm riêng.
8. Vì sao note ID không là auth credential? → Có thể đoán/trùng; backend phải kiểm principal.
9. Vì sao ACK cũ không được clear revision mới? → Cần conditional update theo owner/op/revision.
10. Khi chưa có fixture N01 chính thức thì viết PASS theo title minh họa được không? → Không. Phải chạy test với dữ kiện thực hoặc ghi minh họa chưa được kiểm.

---

## 17. Những sai lầm thường gặp ở bài nghiệm thu N01

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ kiểm `noteId=N01` | Trùng ID A/B vẫn PASS sai | Assert accountId+title/body/revision |
| DAO chỉ query `noteId` | Đọc/sửa nhầm account | Điều kiện accountId ở mọi query/update |
| UI filter data theo owner sau khi đã query tất cả | Data có thể lộ trong cache/log/state | Scope từ DAO/repo/API |
| Tin owner từ route/deep link | B giả account A được | Authenticated session là authority |
| Reuse one global `lastOpenedNote` | Response A ghi đè UI B | Account-scoped state |
| Chỉ dùng `flatMapLatest` và bỏ UI gate | StateFlow giữ Ready(A) một frame | Gate theo account+epoch |
| Chỉ gate UI mà backend không check | API B vẫn đọc được N01-A | Server authorization |
| Dùng `rememberSaveable` lưu note body dài | Bundle quá lớn, stale/owner leak | Room là source of truth |
| Giữ Editor-A state theo noteId đơn | Edit B dùng draft A | Key theo owner+noteId/session |
| Không xử lý unsaved draft trước switch | N01 A mất thay đổi chưa commit | Save/Discard/Cancel UX rõ |
| UI báo Synced ngay khi Room Save | User hiểu nhầm server đã có | Phân biệt saved on device/pending/synced |
| Không tạo outbox cùng DB transaction | Note và operation mất nhất quán | Atomic Room note+outbox |
| Tin WorkInfo là nguồn bền duy nhất | Crash giữa commit/enqueue mất lịch | Query pending Room, startup re-arm |
| Worker dùng active global token | A data gửi bằng token B | Owner-scoped auth/worker policy |
| `cancelUniqueWork` coi là rollback | HTTP có thể đã commit | Backend auth, conditional ACK |
| ACK chỉ query `noteId=N01` | Clear pending B hoặc revision mới | Account+opId+claim+revision |
| Retry 401/403 như lỗi mạng | Hệ thống retry mãi sai credentials | Pause auth/blocked theo contract |
| Cache ảnh key chỉ attachmentId | B thấy ảnh A | Owner+content revision/size |
| Cache Search/Paging chỉ queryKey | Kết quả/cursor A sang B | Account + queryKey |
| `popUpTo(saveState=true)` trên logout | Back stack A có thể restore | Clear/partition stack theo account |
| Restored deep link chạy trước auth | N01-A mở dưới B/signed-out | Root gate + server check |
| Notification/widget A vẫn có text | Lộ dù Home B đúng | Clear/update per owner |
| B không có N01 nhưng Detail trả A | Cross-account disclosure | Not found/deny for B |
| B có N01 riêng mà client trả A | Same-ID collision | Composite identity + backend ACL |
| Kết luận mất dữ liệu chỉ vì Home filter ẩn | Chẩn đoán sai | Check archive/trash/filters |
| Chỉ test rotate rồi gọi process-death PASS | Không chứng minh DB restart | File-backed process test |
| Dùng in-memory Room test persistence | DB bị mất khi process kill | File-backed Room |
| Dùng force-stop để kỳ vọng Worker chạy ngay | Package còn stopped | Explicit launch và re-arm |
| Dùng uninstall/clear-data để test restore | Xóa dữ liệu cần kiểm | Tách ca clear-data |
| Chỉ kiểm sau khi B loaded | B có thể flash A lúc switching | Assert transition frames/state |
| Cho quyền view local sau logout chỉ vì preferences lưu A | Không có auth proof | Protected session/offline access policy |
| Xóa account nhưng giữ outbox A | N01 có thể hồi sinh | Revoke, cancel, backend reject |
| Chỉ dựa screenshot | Không biết owner nguồn và API auth | Assertions DB/HTTP/Work |
| Dùng dữ liệu ghi chú thật trong log | Lộ PII/note body | Dữ liệu giả và redaction |
| Đánh dấu tất cả optional screens FAIL khi app không có | Sai scope bài | NOT_APPLICABLE có lý do |
| Gộp fixture B trống và B trùng N01 | Expected state mâu thuẫn | Tách cases độc lập |

### 17.1. Chọn thứ tự ưu tiên sửa

1. **Cross-account data leak/authorization**: chặn ngay, không trì hoãn vì UI vẫn hoạt động.
2. **Unsaved/committed data loss**: Room transaction, draft policy, process restart.
3. **Worker/ACK sai owner hoặc revision**: sửa sync state, server idempotency.
4. **Navigation/cache/widget/recent**: kiểm tất cả điểm hiển thị lại dữ liệu.
5. **UX báo lỗi/filter/sort/empty**: không cho N01 trông mất dù record vẫn có.
6. **Hiệu năng và tương thích**: cuộn/chuyển tài khoản mượt mà sau khi tính đúng và bảo mật đã được đảm bảo.

Đừng tối ưu để màn B nhanh hơn nhưng lại hiển thị preview A trong khoảng chuyển. **Đúng owner luôn quan trọng hơn hiệu ứng chuyển cảnh.**

---

## 18. Checklist nghiệm thu capstone N01

### Fixture và màn hình

- [ ] Đã ghi N01 fixture chính thức hoặc tuyên bố rõ giá trị minh họa.
- [ ] Có hai tài khoản test A/B và không sử dụng user production.
- [ ] Có hai biến thể B: chưa có N01 và có N01 riêng trùng mã.
- [ ] Home A hiển thị N01-A đúng title/revision.
- [ ] Search A truy đúng N01-A và không trộn owner.
- [ ] Detail A hiển thị title/body/attachments đúng.
- [ ] Edit A prefill đúng và có chính sách Save/Discard/Cancel.
- [ ] Favorite/Archive/Trash/Notebook filters được kiểm nếu app hỗ trợ.
- [ ] Account settings hiển thị đúng account hiện active.
- [ ] Tất cả screen không có trong app được ghi NOT_APPLICABLE có lý do.
- [ ] B chưa có N01 không được xem N01-A ở Home/Search/Detail/Edit.
- [ ] B có N01 trùng ID chỉ xem N01-B, kể cả attachment.
- [ ] B sửa N01 không làm đổi N01-A.

### Session, UI và điều hướng

- [ ] Current account đến từ authenticated session, không từ route.
- [ ] Có trạng thái Restoring/Switching để ẩn UI owner cũ.
- [ ] ViewModel Flow thay nguồn theo account/session generation.
- [ ] Composable kiểm owner và epoch trước khi render data.
- [ ] Request A đến trễ không ghi state B hoặc Room B.
- [ ] Không dùng global lastOpenedNote không có owner.
- [ ] SavedStateHandle/rememberSaveable không giữ plaintext lớn/sai owner.
- [ ] Back stack A không xuất hiện sau switch sang B.
- [ ] Deep link/notification/shortcut được kiểm quyền dưới session hiện tại.
- [ ] Widget và hệ thống notification không còn preview A sau logout/switch nếu feature có.
- [ ] Snackbar/error/loading state không leak note text hoặc status A ở B.

### Room, server và bảo vệ dữ liệu

- [ ] Room primary/query/update có owner scope phù hợp.
- [ ] Cùng `noteId=N01` của A/B không va chạm row.
- [ ] Note/attachment metadata và file cache có account identity.
- [ ] Server từ chối GET/PUT/delete attachment A dưới B token.
- [ ] Local/remote version/ETag được kiểm trong các mutation cạnh tranh.
- [ ] Search/paging keys, cursors không dùng chung giữa A/B.
- [ ] Cache invalidated/partitioned khi owner/revision đổi.
- [ ] Không lưu token trong WorkManager Data, route hoặc logs.
- [ ] Policy offline access sau auth expiry được xác định và test.
- [ ] Account deletion không để N01 hồi sinh từ outbox/request cũ.

### Offline-first và WorkManager

- [ ] A Save offline commit cả note và outbox trong Room transaction.
- [ ] UI phân biệt saved local với synced server.
- [ ] Pending A không hiện là pending B.
- [ ] Single-active policy không upload A bằng B token.
- [ ] Worker A được re-arm khi trở lại A nếu Room còn pending.
- [ ] Cancel không được dùng làm giả định rollback HTTP.
- [ ] ACK cũ chỉ xác nhận matching operation/revision/claim.
- [ ] 401/403 được phân loại đúng, không retry bằng sai principal.
- [ ] Conflict trạng thái N01 không vượt ranh giới tài khoản.

### Restart, test và bằng chứng

- [ ] Đã test rotation/configuration change.
- [ ] Đã test process death có xác nhận process tạo mới.
- [ ] Đã test force-stop và manual relaunch ở ca riêng.
- [ ] Đã kiểm Room file-backed tồn tại sau restart khi đã commit.
- [ ] Đã test chết giữa Room commit và WorkManager enqueue.
- [ ] Đã test B session restore không mở N01-A từ navigation state.
- [ ] Đã test quyền API và file attachment bằng account khác.
- [ ] Có test fake server response A đến trễ sau switch B.
- [ ] Có unit/Room/Flow/Worker test và E2E trên thiết bị phù hợp.
- [ ] Báo cáo có build SHA/versionCode, device/API và fixture expected/actual.
- [ ] Screenshots/traces không chứa token hoặc nội dung note thật.
- [ ] Tất cả FAIL/UNVERIFIED/BLOCKED được xử lý hoặc ghi rõ, không tự đổi thành PASS.
- [ ] Sau A→B→A→reopen, mọi màn đã triển khai chỉ phản ánh N01 đúng owner.

**Định nghĩa DONE của bài:** mọi điểm truy cập N01 thực tế đều **đúng dữ liệu, đúng owner, đúng revision và đúng trạng thái Save/Sync** trước và sau account switch/restart. Một ca FAIL về cross-account ownership làm nghiệm thu tổng thể **không đạt**, dù các màn khác đều xanh.

---

## 19. Tài liệu tham khảo và kết luận

Các trang dưới đây dùng để đối chiếu API theo **phiên bản AndroidX/Kotlin/AGP mà dự án thực sự sử dụng**. Ví dụ trong bài minh họa kiến trúc, chưa được build hoặc chạy bằng fixture của một ứng dụng cụ thể.

### Android architecture, Room và offline-first

- [Android Developers — Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first)
- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture)
- [Android Developers — ViewModel overview](https://developer.android.com/topic/libraries/architecture/viewmodel)
- [Android Developers — SavedStateHandle](https://developer.android.com/topic/libraries/architecture/viewmodel/viewmodel-savedstate)
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room)
- [Android Developers — Accessing data using Room DAOs](https://developer.android.com/training/data-storage/room/accessing-data)
- [Android Developers — Room migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions)
- [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — Manage WorkManager work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work)
- [Android Developers — Test WorkManager](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/integration-testing)

### Compose, Navigation và phục hồi trạng thái

- [Android Developers — Compose state saving](https://developer.android.com/develop/ui/compose/state-saving)
- [Android Developers — Navigation with Compose](https://developer.android.com/develop/ui/compose/navigation)
- [Android Developers — Navigation back stack](https://developer.android.com/guide/navigation/backstack)
- [Android Developers — Multiple back stacks](https://developer.android.com/guide/navigation/backstack/multi-back-stacks)
- [Android Developers — StateFlow and lifecycle collection](https://developer.android.com/topic/libraries/architecture/coroutines)
- [Android Developers — Compose UI testing](https://developer.android.com/develop/ui/compose/testing)
- [Kotlin Coroutines — flatMapLatest](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/flat-map-latest.html)

### Thiết bị, quyền truy cập và phát hành

- [Android Developers — Android testing](https://developer.android.com/training/testing)
- [Android Developers — Instrumented tests](https://developer.android.com/training/testing/instrumented-tests)
- [Android Developers — adb](https://developer.android.com/tools/adb)
- [Android Developers — Android Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker)
- [Android Developers — App backup](https://developer.android.com/identity/data/autobackup)
- [Android Developers — App security best practices](https://developer.android.com/privacy-and-security)
- [Android Developers — Build variants](https://developer.android.com/build/build-variants)
- [Android Developers — Google Play release preparation](https://developer.android.com/studio/publish/preparing)

### Kết luận

Quy trình nghiệm thu N01 không chỉ là **“mở app, thấy chữ N01 là xong”**. Cần kiểm đủ:

~~~text
(1) Chuẩn bị A/N01 và B không N01 hoặc B/N01 khác nội dung.
(2) A kiểm Home → Search → Detail → Edit → optional screens.
(3) A Save; xác nhận Room/outbox và revision.
(4) A→B: không leak UI/back stack/cache/sync.
(5) Nếu B có N01 riêng: chỉ đọc/ghi B/N01.
(6) B→A: N01-A vẫn đúng, không bị B overwrite.
(7) Process death và restart: khôi phục session an toàn.
(8) Offline/online: WorkManager đúng owner và ACK guard.
(9) Deep link/notification/widget/file/HTTP: không bypass auth.
(10) Lưu evidence, PASS/FAIL từng màn, không suy từ cảm giác.
~~~

**Thông điệp cuối:** *N01 phải đi cùng **account được xác thực, phiên bản dữ liệu và luồng lưu/đồng bộ có thể kiểm chứng**. Chuyển tài khoản và mở lại ứng dụng là phép thử tích hợp toàn diện cho Compose, ViewModel, Room, WorkManager, Navigation, network và security. Một dòng N01 “trông đúng” chỉ có giá trị khi đã xác minh nó thực sự thuộc đúng người dùng trên mọi con đường truy cập.*
