# Phân vùng repository, bộ nhớ đệm và dữ liệu theo tài khoản

> **Học phần:** Phiên và tài khoản  
> **Phạm vi:** `ANDROID_APPLICATION_DEVELOPMENT` — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, tổ chức màn hình bằng ViewModel và Flow/StateFlow, lưu ghi chú bằng Room, đồng bộ ngoại tuyến với WorkManager, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play. Bài tập trung vào **phân vùng tất cả nguồn dữ liệu theo tài khoản**, bao gồm repository, Room, cache trong RAM, Paging, HTTP, tệp đính kèm và công việc nền.

## 1. Tình huống: chuyển từ tài khoản A sang B nhưng vẫn thấy dữ liệu A

Một điện thoại dùng chung có hai tài khoản trong ứng dụng ghi chú:

- **A:** có ghi chú `noteId="42"` với tiêu đề “Kế hoạch của A”, đang có bản sửa offline chưa đồng bộ.
- **B:** cũng có ghi chú `noteId="42"` nhưng tiêu đề là “Công việc của B”.
- Khi xem A, app đã tải nhiều trang danh sách và giữ một số kết quả trong `StateFlow`, `PagingData`, Room và cache ảnh.
- Người dùng chuyển sang B; request mạng của A mất 8 giây mới trả về.
- Nếu repository đọc một biến `currentAccountId` toàn cục sau khi request hoàn tất, nó có thể **gắn response của A vào account B**. Nếu UI giữ `cachedIn` hoặc màn chi tiết cũ, nội dung A có thể vẫn hiển thị trong phiên B.

Đây không chỉ là lỗi hiển thị. **Phân vùng sai có thể làm lộ dữ liệu, ghi nhầm máy chủ, mất bản chỉnh sửa hoặc mở lại nội dung của người đã đăng xuất.**

### Mục tiêu sau bài

1. Định nghĩa ranh giới **tài khoản, phiên và thế hệ phiên**.
2. Thiết kế repository có **AccountScope bất biến**, không phụ thuộc một tài khoản mutable khi thực hiện I/O.
3. Phân vùng Room bằng khóa ghép, bộ lọc SQL, foreign key và remote keys.
4. Phân vùng cache RAM, Paging, HTTP, ảnh, file và DataStore theo **owner** thích hợp.
5. Tổ chức quy trình chuyển tài khoản để **ẩn dữ liệu cũ trước mọi bước suspend**.
6. Ngăn response cũ ghi Room sau logout/switch bằng **session gate trong transaction**.
7. Gắn outbox và WorkManager với chủ sở hữu; không gửi lệnh của A bằng token B.
8. Khôi phục sau process death mà không coi cache/route cũ là bằng chứng đã xác thực.
9. Kiểm thử A → B → A, trùng note ID, response đến muộn, xóa cache và sửa offline.
10. Biết phân biệt **giữ cache đa tài khoản để offline** với **xóa dữ liệu khi logout**.

## 2. Những ranh giới dễ bị trộn lẫn

| Khái niệm | Ví dụ | Điều cần biết |
|---|---|---|
| `accountId` | `"account-A"` | Định danh tài khoản do hệ thống tin cậy xác lập; phân vùng dữ liệu local. |
| `tenantId` | `"workspace-1"` | Trong ứng dụng đa tổ chức, một account có thể có nhiều tenant/workspace; cần thêm vào scope nếu ảnh hưởng quyền. |
| `sessionGeneration` | `41L` | Phân biệt lần đăng nhập A hiện tại với lần đăng nhập A trước đó; ngăn nhận response cũ. |
| `auth credential` | Token/session do auth cung cấp | Bằng chứng quyền truy cập dùng khi gọi server, có thời hạn và cơ chế refresh. |
| `localNoteId` | `"42"` | ID tài nguyên có thể trùng giữa hai account; **không** phải khóa duy nhất toàn hệ thống nếu contract không bảo đảm. |
| `requestId` | `"req-317"` | Nhận diện một request/attempt; không thay account owner. |
| `commandId` | UUID của sửa đổi offline | Nhận diện một lệnh logic, dùng để gửi lại idempotent; phải ràng buộc account. |
| `cacheKey` | Account + feed + filter + version | Nhận diện kết quả có thể tái sử dụng trong đúng phạm vi. |

**Không dùng mỗi `userName` hiển thị làm khóa phân vùng**: tên có thể đổi, trùng hoặc được format khác nhau. Dùng định danh ổn định do tầng xác thực thiết lập, và xác định thêm tenant/workspace nếu sản phẩm yêu cầu.

### Vì sao account ID chưa đủ?

Người dùng có thể đăng nhập A, đăng xuất, rồi đăng nhập lại A. Nếu response của **phiên A cũ** tới sau khi phiên A mới hoạt động, phép so sánh `response.accountId == currentAccountId` sẽ cho kết quả đúng dù quyền, token hoặc điều kiện thời điểm có thể đã đổi.

Vì thế cần ít nhất:

```kotlin
data class AccountScope(
    val accountId: String,
    val sessionGeneration: Long
)

sealed interface SessionState {
    data object Checking : SessionState
    data object Switching : SessionState
    data object SignedOut : SessionState
    data class Active(val scope: AccountScope) : SessionState
}
```

Nếu có tenant:

```kotlin
data class DataScope(
    val accountId: String,
    val tenantId: String,
    val sessionGeneration: Long
)
```

Trong toàn bài, ví dụ dùng một tenant trên mỗi account để tập trung vào phân vùng theo tài khoản; ứng dụng đa tenant phải đưa `tenantId` vào các khóa và điều kiện tương ứng.

## 3. Bản đồ dữ liệu: nơi nào phải có owner?

Một ứng dụng không thể bảo vệ dữ liệu chỉ bằng cách đổi token HTTP.

```mermaid
flowchart TD
    A["Auth / SessionController"] --> B["AccountScope bất biến"]
    B --> C["ViewModel và Repository theo scope"]
    C --> D["Room: notes / drafts / outbox / remote keys"]
    C --> E["Retrofit / OkHttp: request & response"]
    C --> F["PagingData / cache RAM"]
    C --> G["File / image thumbnail cache"]
    C --> H["DataStore settings theo owner"]
    D --> I["WorkManager: sync queue theo owner"]
    I --> E
    D --> J["Flow / StateFlow"]
    J --> K["Compose: UI gate"]
    A --> K
```

Bảng trách nhiệm:

| Nơi | Dữ liệu thường giữ | Điều kiện cách ly |
|---|---|---|
| **SessionController** | Ai đang đăng nhập và quyền đã xác minh. | Phát trạng thái Switching/SignedOut trước khi hiển thị nguồn mới. |
| **Repository** | Quy tắc đọc/ghi note, cache, request. | Được tạo với `AccountScope` cố định. |
| **Room** | Note, draft, outbox, remote key. | Khóa chính, query, update/delete và giao dịch đều có account. |
| **Paging/StateFlow** | Các trang/mô hình UI trong RAM. | Owner/scope theo session; không tái dùng dữ liệu A trong B. |
| **HTTP** | Token, request, cache response. | Credential đúng owner, response không được chuyển chủ. |
| **File/image cache** | Thumbnail, tệp tải về, bản xuất. | Đường dẫn/cache key gắn account, cleanup có chính sách. |
| **DataStore** | Theme, thông báo, preference từng tài khoản. | Phân biệt settings của thiết bị và settings của account. |
| **WorkManager** | Job đồng bộ còn tồn tại sau UI. | Input chỉ chứa owner ID an toàn; worker kiểm tra quyền trước send/ACK. |

Nguyên tắc: **mỗi dữ liệu có một chủ sở hữu rõ ràng và không tự đổi chủ chỉ vì biến currentAccount đã đổi.**

## 4. Ba lớp bảo vệ phải phối hợp

Không có một thao tác “clear cache” thần kỳ đảm bảo an toàn cho mọi tầng.

**Lớp 1 — UI gate:** khi switch, dựng trạng thái trung tính, không render dữ liệu A trong màn hình B.

**Lớp 2 — Data scope:** truy vấn, cache key, API request và outbox đều biết rõ owner, không lấy dữ liệu A làm mặc định khi B chưa tải xong.

**Lớp 3 — Transaction/session guard:** kết quả A đến muộn không được mutate DB sau khi phiên A không còn hiệu lực; thao tác ACK cũng phải kiểm tra quyền/phiên.

```text
Chọn B
  |
  +-- SessionState.Switching ------> UI ẩn A
  |
  +-- ngắt/cancel pipeline A ------> không collect A nữa
  |
  +-- đổi session gate trong Room -> response A không được ghi
  |
  +-- xác thực/khôi phục session B
  |
  +-- xây repository/Pager B ------> chỉ đọc accountId B
  |
  +-- SessionState.Active(B) ------> UI B
```

**Điểm yếu khi chỉ dùng một lớp:** UI có thể ẩn A nhưng repository vẫn ghi nhầm dữ liệu A vào B; Room có thể cách ly đúng nhưng Compose vẫn giữ một screenshot/list cũ; cancellation có thể xảy ra muộn nên callback cũ vẫn cần guard.

## 5. Thiết kế lifecycle của phiên đăng nhập

Một controller phát phiên xác thực:

```kotlin
interface SessionController {
    val state: StateFlow<SessionState>

    suspend fun selectAccount(accountId: String)

    suspend fun signOut()
}
```

Một quy trình switch được thiết kế (pseudocode):

```text
selectAccount(B):
    đưa UI sang Switching ngay, không đợi HTTP/Room
    chặn action ghi/sync mới từ ViewModel A
    cancel các job account-scoped A nếu có thể
    DB transaction:
        tăng sessionGeneration bền vững
        đổi active gate thành null
        xóa/cache A nếu logout policy yêu cầu
    xác thực credential B (hoặc xác minh offline session B)
    DB transaction:
        set active gate = (B, generation mới)
    tạo graph/repository của B
    phát Active(B, generation)
    nếu thất bại:
        vẫn ở trạng thái trung tính / SignedOut / lựa chọn retry
```

Không nhất thiết phải xóa A trên đĩa khi người dùng chỉ chọn B. Nhưng trong mọi trường hợp **UI phải ngừng hiển thị A** ngay sau khi intent chuyển account được tiếp nhận, trước các bước suspend mất thời gian.

### Một điểm tinh tế: UI và DB không cùng một transaction

Trạng thái UI nằm trong RAM/Compose, còn gate nằm trong SQLite. Không thể tạo một transaction nguyên tử trực tiếp trên cả UI và DB. Thiết kế theo thứ tự:

1. **UI Switching trước**: chặn hiển thị ngay.
2. **DB gate vô hiệu hóa A**: chặn ghi phản hồi cũ.
3. **Chỉ sau đó** cho phép pipeline B chạy và công bố `Active(B)`.

Nếu bước đổi gate thất bại, **không phát Active(B)** và không quay lại hiện A một cách tự động nếu quyền đã hết; giải quyết lỗi theo chính sách auth.

## 6. Tạo repository theo AccountScope bất biến

Anti-pattern:

```kotlin
class WrongNotesRepository(
    private val sessions: SessionController,
    private val dao: NotesDao,
    private val api: NotesApi
) {
    suspend fun refresh() {
        val response = api.listNotes() // Request thuộc A.
        val accountId = (
            sessions.state.value as SessionState.Active
        ).scope.accountId // Sau await, có thể đã là B!

        dao.upsertAll(response.map { it.asEntity(accountId) })
    }
}
```

Lỗi: hàm dùng **tài khoản mutable hiện tại sau khi mạng trả về** để định danh response. Nếu A gửi trước, B được chọn giữa chừng, dữ liệu A bị gắn nhãn B.

Cách đúng về mặt thiết kế:

```kotlin
class ScopedNotesRepository(
    private val scope: AccountScope,
    private val dao: NotesDao,
    private val api: ScopedNotesApi,
    private val db: AppDatabase
) {
    fun observeNotes(): Flow<List<NoteEntity>> =
        dao.observeNotes(scope.accountId)

    suspend fun refreshNotes(): Boolean {
        // API client phải gửi bằng credential của đúng owner.
        val response = api.listNotesFor(scope)

        return db.withTransaction {
            val stillActive =
                db.sessionGateDao().isActive(
                    scope.accountId,
                    scope.sessionGeneration
                ) > 0

            if (!stillActive) {
                false
            } else {
                dao.upsertRemoteSafely(
                    accountId = scope.accountId,
                    remoteNotes = response.items
                )
                true
            }
        }
    }
}
```

`ScopedNotesApi` và `upsertRemoteSafely` biểu thị **hợp đồng tầng network/merge**, không phải API AndroidX có sẵn. `AppDatabase` và `SessionGateDao` được định nghĩa trong các mục sau. `db.withTransaction` là API Room; import `androidx.room.withTransaction` và `kotlinx.coroutines.flow.Flow` tương ứng.

**Bốn điều kiện bắt buộc:** repo nhận `scope` bất biến; API được gọi đúng credential; response không đổi owner; transaction xác minh scope vẫn hoạt động trước khi ghi.

### RepositoryFactory thay vì singleton “đổi chủ”

```kotlin
class NotesRepositoryFactory(
    private val dao: NotesDao,
    private val api: ScopedNotesApi,
    private val database: AppDatabase
) {
    fun forScope(scope: AccountScope): ScopedNotesRepository =
        ScopedNotesRepository(
            scope = scope,
            dao = dao,
            api = api,
            db = database
        )
}
```

Factory/DI có thể là singleton, nhưng **repository instance mang dữ liệu account** nên được tạo theo scope hoặc được quản lý với cache key chính xác và lifecycle giới hạn. Nếu cache instance trong map, khóa phải chứa `AccountScope` hoặc cơ chế version, và khi kết thúc phiên phải **evict/dispose** instance cũ.

## 7. Scope của ViewModel, coroutine và các collector

Một `AccountNotesViewModel` nên được gắn với navigation entry/session phù hợp:

```kotlin
class AccountNotesViewModel(
    private val scope: AccountScope,
    private val repository: ScopedNotesRepository
) : ViewModel() {
    val notes: StateFlow<List<NoteEntity>> =
        repository.observeNotes().stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = emptyList()
        )
}
```

Ví dụ này giả định imports ViewModel, `viewModelScope` và Flow state APIs đã có. ViewModel giữ một `scope` cố định, không tự thay `scope.accountId` sau khi đã tạo `StateFlow`.

Khi chuyển A → B:

- Hủy/clear các ViewModel được sở hữu bởi graph/entry của A.
- Dừng các collector A; không để A còn phát side effect hoặc sự kiện điều hướng lên UI của B.
- Tạo ViewModel/Repository B từ `AccountScope(B, generationB)`.
- Khởi tạo loading/empty state của B theo policy, không lấy `notes.value` cũ của A.

**Lưu ý với Compose:** `key(accountId)` thay cây composition/remember state, **không tự động clear Activity-scoped ViewModel trong ViewModelStore**. Đối với dữ liệu nhạy cảm, dùng navigation graph/owner có vòng đời theo phiên hoặc cơ chế dọn state/job rõ ràng. Không coi `cachedIn(viewModelScope)` là cache an toàn xuyên mọi tài khoản nếu ViewModel sống lâu hơn session.

## 8. Room schema: khóa chính và index chứa accountId

Đối với DB chung của nhiều tài khoản, khóa ghép là lớp phòng vệ thiết yếu.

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
    val body: String,
    val updatedAtMillis: Long,
    val localRevision: Long,
    val remoteVersion: String?,
    val pendingSync: Boolean
)
```

Với `noteId="42"` ở hai account:

```text
(accountId="A", noteId="42", title="Kế hoạch của A")
(accountId="B", noteId="42", title="Công việc của B")
```

Hai row này là **hai tài nguyên độc lập**. Nếu chỉ dùng `@PrimaryKey noteId`, một lần upsert B/42 có thể ghi đè A/42 hoặc ngược lại.

### DAO phải có accountId trong mọi đường truy cập

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface NotesDao {
    @Query(
        "SELECT * FROM notes " +
        "WHERE accountId = :accountId " +
        "ORDER BY updatedAtMillis DESC, noteId DESC"
    )
    fun observeNotes(accountId: String): Flow<List<NoteEntity>>

    @Query(
        "SELECT * FROM notes " +
        "WHERE accountId = :accountId AND noteId = :noteId " +
        "LIMIT 1"
    )
    suspend fun getNote(
        accountId: String,
        noteId: String
    ): NoteEntity?

    @Query(
        "UPDATE notes SET title = :title, body = :body, " +
        "localRevision = localRevision + 1, pendingSync = 1 " +
        "WHERE accountId = :accountId AND noteId = :noteId"
    )
    suspend fun editLocal(
        accountId: String,
        noteId: String,
        title: String,
        body: String
    ): Int

    @Upsert
    suspend fun upsertAll(notes: List<NoteEntity>)

    @Query("DELETE FROM notes WHERE accountId = :accountId")
    suspend fun deleteForAccount(accountId: String): Int
}
```

`editLocal` trả số dòng bị ảnh hưởng: nếu `0`, có thể note không tồn tại trong account được phép; **không** fallback bằng truy vấn `WHERE noteId = :noteId` không có account.

Trong ứng dụng thật, sửa note và tạo outbox command nên nằm trong cùng transaction; ví dụ DAO trên chỉ minh họa điều kiện account ở SQL.

## 9. Foreign key và bảng phụ phải cùng phạm vi account

Không chỉ bảng `notes`; các bảng khác cũng cần owner:

- `note_drafts`: bản nháp.
- `sync_outbox`: lệnh sửa/xóa chưa được server ACK.
- `note_remote_keys`: cursor phân trang.
- `note_tags`, `folders`, `attachments`: quan hệ/tham chiếu.
- `search_results` hoặc FTS: chỉ mục và membership tìm kiếm.
- `upload_sessions`: trạng thái tải tệp từng phần.
- `deleted_notes`/tombstone: thao tác xóa chưa đồng bộ.

Ví dụ draft có foreign key ghép:

```kotlin
import androidx.room.Entity
import androidx.room.ForeignKey
import androidx.room.Index

@Entity(
    tableName = "note_drafts",
    primaryKeys = ["accountId", "noteId"],
    foreignKeys = [
        ForeignKey(
            entity = NoteEntity::class,
            parentColumns = ["accountId", "noteId"],
            childColumns = ["accountId", "noteId"],
            onDelete = ForeignKey.CASCADE
        )
    ],
    indices = [
        Index(value = ["accountId", "noteId"])
    ]
)
data class NoteDraftEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val draftRevision: Long
)
```

**Ngoại lệ cần thiết:** draft của ghi chú **mới chưa có `NoteEntity`** sẽ không thể dùng foreign key bắt buộc như trên. Với tính năng tạo ghi chú offline, có thể tạo note shell/tombstone trước, hoặc thiết kế draft độc lập có `accountId` và một phương án ràng buộc khác. Không copy nguyên schema này nếu sản phẩm cho phép draft tồn tại trước note.

### Vì sao index cũng cần accountId?

Query `WHERE accountId = ? ORDER BY ...` thường hiệu quả hơn khi index bắt đầu bằng `accountId`. Nhưng index là vấn đề hiệu năng, **không thay thế predicate WHERE**. Một query quên WHERE vẫn có thể trả dữ liệu nhiều account dù index đã đúng.

## 10. Không ghi dữ liệu từ server bằng Upsert mù

Một `@Upsert` có thể đúng về account nhưng vẫn **làm mất sửa đổi local chưa sync**.

Ví dụ A đã sửa body P2 và `pendingSync=true`. Server trả một snapshot cũ P1:

```kotlin
// Anti-pattern, dù entity.accountId vẫn là "A".
dao.upsertAll(
    remoteItems.map { dto ->
        NoteEntity(
            accountId = "A",
            noteId = dto.id,
            title = dto.title,
            body = dto.body,
            updatedAtMillis = dto.updatedAtMillis,
            localRevision = 0,
            remoteVersion = dto.version,
            pendingSync = false
        )
    }
)
```

Cần thêm quy tắc merge/version:

1. Chỉ ghi vào **đúng account** được xác thực.
2. Nếu có bản local pending, **không ghi đè** body/title bằng response remote cũ.
3. Dùng ETag/server version để phát hiện xung đột.
4. Nếu server đã ACK một command, chỉ cập nhật metadata xác nhận tương ứng; không hạ `localRevision`.
5. Ghi đồng bộ Room/outbox và các thay đổi metadata trong transaction hợp lệ.

Vì vậy API `upsertRemoteSafely` ở mục 6 phải thực hiện chính sách merge thật, không đơn giản gọi `@Upsert` trên tất cả cột.

## 11. Session gate bền vững trong Room

Cancellation giúp giảm công việc cũ, nhưng **không bảo đảm response A không tới muộn**. Để bảo vệ thao tác ghi DB, có thể lưu “phiên được phép nhận kết quả” trong cùng database.

```kotlin
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "active_session_gate")
data class ActiveSessionGateEntity(
    @PrimaryKey val singletonId: Int = 0,
    val activeAccountId: String?,
    val generation: Long
)
```

DAO:

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert

@Dao
interface SessionGateDao {
    @Query(
        "SELECT * FROM active_session_gate " +
        "WHERE singletonId = 0 LIMIT 1"
    )
    suspend fun readGate(): ActiveSessionGateEntity?

    @Query(
        "SELECT COUNT(*) FROM active_session_gate " +
        "WHERE singletonId = 0 " +
        "AND activeAccountId = :accountId " +
        "AND generation = :generation"
    )
    suspend fun isActive(
        accountId: String,
        generation: Long
    ): Int

    @Upsert
    suspend fun writeGate(value: ActiveSessionGateEntity)
}
```

`generation` được tăng theo **quy tắc bền vững trong database** khi phiên bị đóng/đổi. Không cấp lại generation 1 sau process death rồi vô tình coi một work cũ là phiên mới. Nếu sản phẩm có nhiều process/DB, nơi cấp generation phải thống nhất.

**Session gate không phải authentication.** Server vẫn phải xác thực token và quyền đọc/ghi tài nguyên. Gate chỉ là cơ chế **chấp nhận hay từ chối mutation local** theo phiên.

## 12. Cập nhật gate và dọn Room trong một transaction

Khi logout A và chính sách yêu cầu xóa dữ liệu A khỏi DB:

```kotlin
import androidx.room.withTransaction

suspend fun closeSessionAndClearAccount(
    db: AppDatabase,
    accountToClear: String
): Long = db.withTransaction {
    val old = db.sessionGateDao().readGate()
    val nextGeneration = (old?.generation ?: 0L) + 1L

    db.sessionGateDao().writeGate(
        ActiveSessionGateEntity(
            activeAccountId = null,
            generation = nextGeneration
        )
    )

    db.remoteKeysDao().deleteForAccount(accountToClear)
    db.draftsDao().deleteForAccount(accountToClear)
    db.outboxDao().deleteForAccount(accountToClear)
    db.notesDao().deleteForAccount(accountToClear)

    nextGeneration
}
```

Đây là **mẫu minh họa transaction**, giả định `AppDatabase` đã khai báo các DAO. Các phép xóa thuộc **chính sách logout có xác nhận**, không phải hành động mặc định nên thực hiện ngay khi tài khoản A còn các note offline chưa đồng bộ.

Tính đúng của transaction:

- Response A ghi **trước** transaction logout: dữ liệu A sẽ bị dọn theo chính sách.
- Transaction logout ghi **trước** response A: response A phải thấy gate không còn khớp và bỏ qua.
- Không bao giờ xóa **mọi** account bằng một lệnh `DELETE FROM notes` không có điều kiện.
- File ảnh và cache HTTP ở ngoài SQLite **không nằm trong transaction Room**; cần quy trình cleanup riêng.
- Nếu logout có khả năng thất bại giữa các hệ thống, UI vẫn phải chặn dữ liệu ngay, và cleanup còn thiếu phải được đối soát lại.

### Xung đột giữa logout và outbox chưa gửi

Nếu `sync_outbox` của A có ba lệnh offline chưa ACK, xóa ngay có thể gây mất dữ liệu vĩnh viễn. Có thể yêu cầu đồng bộ trước logout, cho người dùng xuất bản sao hoặc đồng ý bỏ sửa đổi, hoặc giữ outbox trong vùng lưu trữ được bảo vệ chờ A đăng nhập lại.

**Đừng cam kết “các thay đổi sẽ được gửi tiếp” sau khi đã xóa outbox duy nhất.**

## 13. Chặn response cũ bằng kiểm tra ngay trong transaction ghi

Giả sử request A/gen41 bắt đầu trước khi chọn B/gen42:

```kotlin
suspend fun applyResponseIfCurrent(
    db: AppDatabase,
    scope: AccountScope,
    notes: List<NoteEntity>
): Boolean = db.withTransaction {
    val accepted = db.sessionGateDao().isActive(
        scope.accountId,
        scope.sessionGeneration
    ) > 0

    if (!accepted) {
        false
    } else {
        require(notes.all { it.accountId == scope.accountId })
        db.notesDao().upsertAll(notes)
        true
    }
}
```

`notes` ở đây giả định đã được **merge an toàn theo version** trước khi ghi. Trong code production, hãy kết hợp chính sách merge/version **bên trong cùng transaction** nếu writer đồng thời có thể thay đổi pending local; nếu merge ngoài transaction, kết quả có thể dựa trên state đã cũ.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant S as SessionController
    participant DB as Room
    participant API as Server
    U->>S: Đổi A -> B
    S->>S: Switching, ẩn UI A
    S->>DB: Transaction gate=null / generation=42
    Note over DB: Từ đây không nhận response A/gen41
    S->>API: Xác thực B
    API-->>S: Phiên B hợp lệ
    S->>DB: Transaction gate=B/gen43
    S->>S: Active(B,43)
    API-->>DB: Response A/gen41 trả muộn
    DB->>DB: Gate không khớp: BỎ
    Note over S,DB: Không gắn response A cho tài khoản B
```

**Tại sao phải kiểm tra bên trong transaction?** Nếu kiểm tra `sessionFlow.value == A` rồi mới `await db.upsert()`, B có thể được chọn giữa hai bước. Gate trong cùng transaction với mutation loại bỏ khoảng TOCTOU ở tầng DB nếu tất cả writer và transition tuân thủ cùng gate.

## 14. Không dùng một HTTP client mutable thiếu ràng buộc owner

Một lỗi tinh vi:

```kotlin
// Request bắt đầu ở A, nhưng interceptor lấy token "hiện tại"
// đúng lúc request thực sự được gửi qua mạng.
class RiskyTokenProvider(
    var currentToken: String?
)
```

Đổi sang B trong lúc request A đang được xây/gửi có thể dẫn đến request của A đi kèm credential B, hoặc HTTP response của A được xử lý trong repository B.

Thiết kế tốt hơn:

- Request thuộc **AccountScope bất biến** và credential được cấp cho **đúng account** trong request đó.
- Nếu token hết hạn, chỉ refresh token của **cùng account**, không đọc “token của tài khoản đang mở” rồi tự gắn vào retry A.
- Khi logout, thu hồi/loại bỏ credential theo chính sách và ngừng các request không còn quyền.
- Server xác thực owner từ credential; không tin tham số `accountId` do client gửi để trả dữ liệu của một người khác.
- Sau response, repository phải đối chiếu scope/generation trước khi ghi Room hoặc công bố dữ liệu.
- Không log `Authorization`, token, cookie hoặc body ghi chú trong bản phát hành.

Ví dụ một interface ép caller cung cấp scope:

```kotlin
interface ScopedNotesApi {
    suspend fun listNotesFor(
        scope: AccountScope
    ): RemoteNotesPage
}

data class RemoteNotesPage(
    val items: List<RemoteNoteDto>
)

data class RemoteNoteDto(
    val id: String,
    val title: String,
    val body: String,
    val updatedAtMillis: Long,
    val version: String
)
```

Interface này **không tự bảo đảm an toàn**: implementation phải lấy credential đúng owner và server vẫn phải kiểm tra quyền. Đây là cách diễn đạt contract rõ ràng ở tầng code, không phải một API Retrofit có sẵn.

## 15. Phân vùng cache RAM và memoization

Cache RAM thường trông vô hại vì dữ liệu sẽ mất sau khi ứng dụng chết:

```kotlin
// Sai: noteId không duy nhất xuyên account.
private val noteCache = mutableMapOf<String, NoteEntity>()

fun cachedNote(noteId: String): NoteEntity? = noteCache[noteId]
```

Account A và B đều có note ID 42; B có thể nhận entity A từ map.

Dùng khóa owner:

```kotlin
data class NoteCacheKey(
    val accountId: String,
    val noteId: String,
    val sessionGeneration: Long
)

class SessionNoteCache {
    private val items = mutableMapOf<NoteCacheKey, NoteEntity>()

    fun get(key: NoteCacheKey): NoteEntity? = items[key]

    fun put(key: NoteCacheKey, value: NoteEntity) {
        require(value.accountId == key.accountId)
        items[key] = value
    }

    fun clearForAccount(accountId: String) {
        items.keys.removeAll { it.accountId == accountId }
    }
}
```

Ví dụ đơn giản giả định cache được truy cập tuần tự/được bảo vệ ở một dispatcher. Nếu có nhiều thread, dùng cơ chế đồng bộ phù hợp thay vì tùy ý sửa `mutableMapOf`.

### Account ID hay sessionGeneration trong cache key?

- Cache **chỉ chứa dữ liệu được phép tái sử dụng xuyên phiên A**: có thể phân vùng theo `accountId` và kiểm tra quyền trước khi dùng.
- Cache **phụ thuộc quyền/credential/phiên hiện hành**: nên khóa theo cả `sessionGeneration`.
- Khi logout hoặc quyền thay đổi, phải **evict/invalidate** cache không còn được phép truy cập.

Tránh cache singleton có một field `lastLoadedNotes` không mang owner; đây là nguồn lỗi phổ biến khi chuyển tài khoản.

## 16. Paging 3: cachedIn chỉ an toàn trong scope thích hợp

Ứng dụng có danh sách ghi chú dài:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import androidx.paging.Pager
import androidx.paging.PagingConfig
import androidx.paging.PagingData
import androidx.paging.cachedIn
import kotlinx.coroutines.flow.Flow

class ScopedNotesPagingViewModel(
    accountScope: AccountScope,
    repository: ScopedPagingRepository
) : ViewModel() {
    val notes: Flow<PagingData<NoteEntity>> =
        repository.pagerFor(accountScope)
            .flow
            .cachedIn(viewModelScope)
}
```

`ScopedPagingRepository.pagerFor` là interface do ứng dụng thiết kế: nó phải tạo DAO PagingSource với `WHERE accountId = :id` và RemoteMediator có đúng owner.

`cachedIn(viewModelScope)` hữu ích khi cùng một màn/phiên có nhiều collector hoặc xoay màn hình. Nhưng nếu ViewModel được scope theo Activity và sống qua nhiều lần đổi account, cache A **có thể còn tồn tại** dù token đã đổi.

Hai phương án:

1. **ViewModel theo phiên:** tạo owner/nav graph riêng cho `AccountScope`, clear owner khi kết thúc phiên.
2. **ViewModel điều phối:** dùng `flatMapLatest` theo `SessionState/FeedKey` để chuyển Pager, kết hợp **UI gate** ngay khi Switching và quản lý cache cũ rõ ràng.

`lazyPagingItems.refresh()` và `PagingSource.invalidate()` **không xóa Room hoặc đổi owner**. Không thay thế quy trình switch bằng một lệnh refresh.

## 17. Remote keys, query và filter cũng cần owner

Các truy vấn này là những feed khác nhau:

- Ghi chú của A, sắp xếp mới nhất.
- Ghi chú của B, sắp xếp mới nhất.
- Ghi chú của B, chỉ archived.
- Ghi chú của B, tìm “Kotlin”.

Nếu dùng một biến `nextCursor` global, có thể gửi cursor của A vào request B.

```kotlin
import androidx.room.Entity

@Entity(
    tableName = "note_remote_keys",
    primaryKeys = ["accountId", "feedKey"]
)
data class RemoteKeyEntity(
    val accountId: String,
    val feedKey: String,
    val nextCursor: String?
)

data class FeedKey(
    val scope: AccountScope,
    val folderId: String?,
    val archived: Boolean?,
    val query: String,
    val sort: String
)
```

Phải thống nhất cách tạo `feedKey`, tránh ghép chuỗi mơ hồ có thể va chạm. `feedKey` là danh tính logic của tập dữ liệu; khi filter/sort/query đổi, remote keys và Paging generation tương ứng cũng đổi.

Cursor được coi là **opaque**; không tự biến đổi cursor của A thành B. Khi logout, chính sách có thể xóa remote keys của A, trong khi khóa của B vẫn giữ nguyên.

## 18. Tìm kiếm và response đến muộn: chỉ check accountId là chưa đủ

Người dùng có thể thực hiện:

```text
09:00  account A/gen41 tìm "room"    -> request R1
09:01  đổi sang account B/gen42       -> request A chưa về
09:02  đăng nhập lại account A/gen43 -> tìm "room" lần mới R2
09:03  response R1 của A/gen41 đến muộn
```

Chỉ so query text hoặc account ID sẽ nhận nhầm R1 là kết quả hiện hành.

Cần kiểm tra **ít nhất**:

```kotlin
data class SearchIdentity(
    val accountScope: AccountScope,
    val feedKey: String,
    val queryGeneration: Long
)

fun shouldAcceptSearch(
    resultIdentity: SearchIdentity,
    activeIdentity: SearchIdentity
): Boolean = resultIdentity == activeIdentity
```

Những gì cần làm:

- Input/query mới hủy yêu cầu cũ bằng `collectLatest`/`flatMapLatest` khi thích hợp.
- Gắn response với account/session/query generation.
- Kiểm tra identity ở **ranh giới nhận kết quả**, không chỉ khi request bắt đầu.
- Nếu kết quả được ghi vào cache membership của Room, transaction còn phải kiểm tra owner và phiên.
- Chuyển account làm mất hiệu lực selection, query riêng và dữ liệu tạm tùy chính sách; không gán “room” của A vào lịch sử tìm kiếm B.

**Cancellation giúp tiết kiệm tài nguyên, identity guard quyết định có chấp nhận kết quả hay không.**

## 19. DataStore: settings toàn thiết bị hay settings từng tài khoản?

Không phải mọi preference đều là dữ liệu cá nhân:

| Thiết lập | Chủ sở hữu hợp lý | Ví dụ chính sách |
|---|---|---|
| Chọn ngôn ngữ UI của thiết bị | Thiết bị/app | Có thể dùng chung khi chuyển account. |
| Chế độ theme toàn app | Thiết bị hoặc account, **phải quyết định rõ** | Tránh theme A bất ngờ áp lên B nếu thiết kế per-account. |
| Bộ lọc ghi chú đang xem | Tài khoản/feed | Khôi phục riêng theo account. |
| Lịch sử query nhạy cảm | Tài khoản | Không hiển thị của A khi B hoạt động. |
| Cho phép tải media bằng dữ liệu di động | Thiết bị hoặc account tùy UX | Worker đọc chính sách thuộc đúng owner. |
| Access token/refresh token | Phiên/xác thực | Không xem plain Preferences DataStore là kho bí mật được mã hóa. |

Có hai cách tổ chức phổ biến:

1. **Một Preferences DataStore dùng chung**, key được namespace rõ theo account, ví dụ `"account/<opaque-id>/theme"`, và repository bắt buộc owner trong mọi thao tác.
2. **DataStore file riêng theo account**, quản lý lifecycle singleton **trên mỗi file** và chính sách xóa khi logout.

Với cách 1, ví dụ minh họa:

```kotlin
import androidx.datastore.preferences.core.stringPreferencesKey

fun accountThemeKey(stableStorageId: String) =
    stringPreferencesKey(
        "account/" + stableStorageId + "/theme"
    )
```

`stableStorageId` phải là định danh đã chuẩn hóa/không chứa dữ liệu cá nhân nhạy cảm theo policy, và mapping giữa account thật với storage ID phải có quyền truy cập rõ ràng. Không lấy tên hiển thị user làm key; cần test việc xóa preference riêng account và tránh va chạm key.

**Giới hạn:** một DataStore chung chứa key của nhiều account vẫn là **một file vật lý**; xóa một account cần xóa chính xác tập khóa đó. Nếu yêu cầu phân vùng vật lý mạnh, cân nhắc file/database riêng hoặc lưu trữ được bảo vệ theo chính sách bảo mật.

## 20. Tệp và cache ảnh: phân vùng đường dẫn ngay từ đầu

Dữ liệu account có thể tồn tại ngoài Room:

- Ảnh thumbnail, tệp audio, PDF hoặc nội dung note được export.
- File tạm upload/download và session metadata.
- Cache của thư viện load ảnh.
- File đã lưu qua Storage Access Framework.
- Thumbnail hiển thị trong notification/widget.

Đường dẫn sai:

```text
cache/notes/42/thumbnail.jpg
files/attachments/42/original.pdf
```

Nếu A và B đều có note ID 42, thư viện có thể tái dùng ảnh của A trong màn B.

Một thiết kế có scope:

```text
cache/accounts/<storage-account-key>/notes/42/thumbnail.jpg
files/accounts/<storage-account-key>/attachments/42/original.pdf
```

`<storage-account-key>` phải là chuỗi an toàn cho tên file, được tạo từ định danh đáng tin theo quy tắc không va chạm. **Không dùng raw accountId hoặc noteId chưa validate để ghép path** vì rủi ro ký tự đường dẫn/`..`. Có thể dùng mã định danh opaque/UUID do ứng dụng cấp rồi lưu mapping có kiểm soát.

### Quy tắc đặt tên file/cache key

```kotlin
data class FileCacheKey(
    val accountStorageId: String,
    val noteStorageId: String,
    val assetId: String,
    val version: String
)
```

- Account quyết định chủ sở hữu.
- Note/asset xác định tài nguyên.
- Version ngăn ảnh cũ thay ảnh mới sau edit.
- Nếu loader bên thứ ba dùng cache key tùy chỉnh, thêm owner ở **key mà thư viện thực sự dùng**, không chỉ ở text mô tả.
- Khi logout policy yêu cầu xóa, xóa cả metadata Room lẫn file/cache tương ứng; dọn ngoài Room phải có cơ chế đối soát nếu crash.

### Storage Access Framework không tự cách ly theo account

Một URI `content://...` có thể được lưu như preference, nhưng quyền truy cập qua SAF là cơ chế của Android, không tự đồng nghĩa URI chỉ thuộc account A. Ứng dụng phải gắn metadata owner, quản lý persistable URI permission đúng contract, xử lý thu hồi và không tự chia sẻ URI đã chọn của A với B.

## 21. HTTP cache: không giả định Authorization tự làm cache an toàn

OkHttp và các HTTP cache thường xác định key theo URI và semantics header cache. Không nên mặc định “response có Bearer token nên cache sẽ tự tách A và B” nếu chưa kiểm tra contract và thực thi.

Các phương án cần cân nhắc:

- Với dữ liệu ghi chú nhạy cảm: server có thể trả `Cache-Control: no-store` để tránh lưu ở HTTP cache không phù hợp.
- Với response được phép cache: áp dụng chính sách `private`, `Vary` và khóa định danh hợp lệ theo chuẩn; kiểm tra hành vi thật của client/proxy và chính sách auth.
- Không dùng một cache URL chung cho dữ liệu A/B nếu việc cache/đọc không phân vùng owner.
- Khi logout, kiểm soát cách xóa cache có nội dung nhạy cảm. Không xóa toàn bộ HTTP cache cho mọi tài khoản một cách tùy tiện nếu sản phẩm cần giữ B; hãy chọn cơ chế thiết kế từ đầu.
- Không để cache auth token hoặc lỗi `401` bị tái dùng sai phiên sau switch.

Ví dụ endpoint:

```http
GET /v1/notes/42 HTTP/1.1
Authorization: Bearer <token-account-A>
Accept: application/json
```

Server cần xác thực quyền và trả nội dung account A **chỉ** khi token thực sự có quyền. Client vẫn phải gắn response với scope A trước khi ghi Room. **Header `Authorization` không thay thế ranh giới dữ liệu trong database.**

## 22. WorkManager và outbox: lệnh nào thuộc account nào?

Một outbox tồn tại qua process death cần owner bền vững:

```kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "sync_outbox",
    primaryKeys = ["accountId", "commandId"],
    indices = [
        Index(value = ["accountId", "noteId", "sequence"], unique = true)
    ]
)
data class SyncCommandEntity(
    val accountId: String,
    val commandId: String,
    val noteId: String,
    val sequence: Long,
    val payloadJson: String,
    val state: String
)
```

`payloadJson` là snapshot bất biến của một lệnh logic. Khi retry, cùng `commandId` phải tiếp tục dùng cùng payload/điều kiện request đã đóng băng; không lấy body mới nhất của `notes` dưới tài khoản B để “thử gửi lại R1 của A”.

DAO đọc theo owner:

```kotlin
@Dao
interface OutboxDao {
    @Query(
        "SELECT * FROM sync_outbox " +
        "WHERE accountId = :accountId " +
        "ORDER BY noteId, sequence LIMIT :limit"
    )
    suspend fun pendingForAccount(
        accountId: String,
        limit: Int
    ): List<SyncCommandEntity>

    @Query(
        "DELETE FROM sync_outbox WHERE accountId = :accountId"
    )
    suspend fun deleteForAccount(accountId: String): Int
}
```

Nếu ứng dụng cho phép Worker xử lý nhiều tài khoản **kể cả khi account không active**, phải thiết kế một chính sách auth/ownership riêng và không dùng gate “chỉ một active account” làm điều kiện cho tất cả sync. Trong bài này, **chỉ đồng bộ account active được phép**, giúp ranh giới dễ xác minh.

## 23. Worker phải xác thực chủ sở hữu trước gửi và ACK

`WorkManager` chỉ biết WorkRequest, constraints và thời gian. Nó **không tự biết** account A đã logout hay tài khoản B có quyền gửi lệnh A.

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

interface AccountSyncRepository {
    suspend fun drainFor(
        scope: AccountScope
    ): SyncResult
}

sealed interface SyncResult {
    data object Done : SyncResult
    data object Retry : SyncResult
    data object Blocked : SyncResult
}

class AccountSyncWorker(
    appContext: Context,
    params: WorkerParameters,
    private val sessions: SessionController,
    private val sync: AccountSyncRepository
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val accountId = inputData.getString("ownerAccountId")
            ?: return Result.failure()

        val current = sessions.state.value
        val active = current as? SessionState.Active
            ?: return Result.success() // Chờ một lần enqueue hợp lệ khác.

        if (active.scope.accountId != accountId) {
            return Result.success()
        }

        return when (sync.drainFor(active.scope)) {
            SyncResult.Done -> Result.success()
            SyncResult.Retry -> Result.retry()
            SyncResult.Blocked -> Result.success()
        }
    }
}
```

**Chú ý giới hạn của skeleton:**

- Constructor có dependency injection: cần `WorkerFactory`/Hilt tương ứng, không tự chạy với constructor mặc định của WorkManager.
- Trạng thái `sessions.state.value` chỉ là **precheck**; repository phải kiểm tra **generation/credential bên trong quá trình gửi và trước transaction ACK**, vì người dùng có thể logout khi `drainFor` đang suspend.
- `Result.success()` trong nhánh không còn session nghĩa là **không tự retry WorkRequest này**; outbox có thể vẫn pending và cần reconciliation khi account hợp lệ được mở lại.
- `ownerAccountId` là thông tin định tuyến, không phải credential; không đưa token vào WorkRequest `Data`, tag hoặc log.
- Nếu cần nhận diện chính xác attempt của phiên cũ sau process death, lưu owner/generation hoặc cơ chế xác nhận phiên phù hợp trong dữ liệu bền vững.

**Nguyên tắc:** WorkRequest là scheduler, còn **Room outbox và auth policy** là nguồn quyết định lệnh nào còn chờ/được phép gửi.

## 24. ACK muộn là một rủi ro ghi đè khác

Có hai race độc lập:

1. **Response danh sách** của A trả sau switch, ghi nhầm cache B.
2. **ACK của lệnh R1** thuộc A trả sau logout, cập nhật `lastAckedSequence`/`serverVersion` hoặc xóa một command trùng ID ở B.

Dù đã chặn race (1), vẫn cần chặn race (2).

Ví dụ điều kiện transaction:

```kotlin
suspend fun acknowledgeIfCurrent(
    db: AppDatabase,
    scope: AccountScope,
    commandId: String,
    serverVersion: String
): Boolean = db.withTransaction {
    val allowed = db.sessionGateDao().isActive(
        scope.accountId,
        scope.sessionGeneration
    ) > 0

    if (!allowed) return@withTransaction false

    val command = db.outboxDao().findById(
        scope.accountId, commandId
    ) ?: return@withTransaction false

    db.notesDao().updateAckMetadata(
        accountId = scope.accountId,
        noteId = command.noteId,
        sequence = command.sequence,
        serverVersion = serverVersion
    )
    db.outboxDao().deleteById(
        accountId = scope.accountId,
        commandId = commandId
    )
    true
}
```

Các phương thức `findById`, `updateAckMetadata`, `deleteById` là **DAO contract cần triển khai**. `updateAckMetadata` còn phải kiểm tra sequence/version, tránh ACK sai thứ tự và **không** ghi đè title/body local mới hơn.

Không dùng `DELETE WHERE commandId = :id` nếu command IDs chỉ unique trong phạm vi account. Cũng không dùng ACK của A để update note có cùng `noteId` trong B.

## 25. Giữ hay xóa cache khi logout: chọn một policy có thể giải thích

Có hai mô hình hợp lệ tùy sản phẩm:

| Chính sách | Lợi ích | Rủi ro/cần kiểm soát |
|---|---|---|
| **Giữ dữ liệu per account trên thiết bị** | Chuyển lại A nhanh; đọc offline khi hợp lệ. | Phải bảo vệ quyền local, owner mọi cache, retention và khôi phục session. |
| **Xóa dữ liệu A khi logout** | Giảm dữ liệu nhạy cảm còn trên thiết bị. | Xử lý bản nháp/outbox chưa sync; dọn nhiều tầng, không thể chỉ xóa một table. |

Quy trình logout mẫu:

1. Đưa UI sang Switching/SignedOut trước I/O kéo dài.
2. Ngắt màn hình, collector, network requests và công việc của A khi có thể.
3. Vô hiệu hóa session/gate A bền vững.
4. Kiểm tra pending edits/attachments chưa sync; áp dụng chính sách đã giải thích cho user.
5. Dọn Room, DataStore per-account, file/cache ảnh/HTTP theo quy định, có đối soát sau crash.
6. Loại credential/permission theo hợp đồng auth.
7. Dọn back stack, selected note, thông báo/widget/deep link có nội dung nhạy cảm nếu cần.
8. Không mở B cho đến khi auth và ranh giới dữ liệu B hợp lệ.

**Không coi garbage collection là một thao tác bảo mật.** Xóa một biến repository trong RAM không xóa cache ảnh trên đĩa hoặc bản outbox Room.

## 26. Process death: dữ liệu còn trên đĩa không phải bằng chứng quyền truy cập

Khi Android kết thúc tiến trình:

- ViewModel, `cachedIn` và cache RAM thường biến mất.
- Room, DataStore và file cache có thể vẫn tồn tại.
- WorkManager giữ metadata yêu cầu lập lịch và có thể chạy lại khi đủ điều kiện.
- Back stack/saved UI state có thể được hệ thống khôi phục theo tình huống.
- Session/token có thể hết hạn hoặc bị server thu hồi trong khoảng thời gian app không hoạt động.

Khởi động lại **không được** làm:

```kotlin
// Sai: thấy note gần nhất của A trong Room là quyết định hiện A.
val lastNote = dao.readMostRecentNote()
showEditor(lastNote)
```

Thay vào đó:

```text
App startup:
  State = Checking
  kiểm tra credential/session theo auth policy
  nếu không có quyền: SignedOut, không đọc/hiện private UI
  nếu xác thực A hợp lệ:
      cấp/khôi phục AccountScope đúng generation
      tạo repository/pager A
      mới chuyển Active(A)
  khôi phục saved route/scroll nếu owner cũng khớp A
```

`SavedStateHandle` có thể giữ một `noteId` hoặc `accountId` để khôi phục navigation, nhưng **không phải bằng chứng quyền**. Đặc biệt với deep link/notification đến `/notes/42`, repository phải đối chiếu owner và auth trước khi phát nội dung.

## 27. Back stack, deep link và màn hình nền

Ngay cả khi danh sách B đúng, người dùng có thể nhấn Back và trở lại **màn chi tiết A** còn nằm trong navigation back stack.

Cần xử lý:

- Pop/clear graph của tài khoản cũ khi kết thúc phiên.
- Không để ViewModel màn A có owner Activity sống lại sau account switch.
- Đóng dialog “Xóa ghi chú A” hoặc “Chia sẻ tệp A” khi chuyển phiên; không cho action cũ được xác nhận trong B.
- Deep link phải chỉ rõ account/tenant nếu cần nhưng vẫn **kiểm tra quyền**, không tin ID trong URL.
- Notification/widget/shortcut có dữ liệu riêng tư phải được làm mới hoặc ẩn sau logout.
- Task/app switcher preview có thể chứa nội dung nhạy cảm; đánh giá yêu cầu hiển thị gần đây và các biện pháp chống lộ ảnh màn hình phù hợp chính sách sản phẩm.

Một composable gate:

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.key

@Composable
fun PrivateArea(
    session: SessionState,
    accountContent: @Composable (AccountScope) -> Unit
) {
    when (session) {
        SessionState.Checking,
        SessionState.Switching -> NeutralLoadingScreen()

        SessionState.SignedOut -> SignInScreen()

        is SessionState.Active -> {
            key(
                session.scope.accountId,
                session.scope.sessionGeneration
            ) {
                accountContent(session.scope)
            }
        }
    }
}
```

`NeutralLoadingScreen` và `SignInScreen` là composable của ứng dụng, không phải API Jetpack có sẵn. Việc dùng `key` **không tự clear ViewModelStore**; caller/navigation còn phải scope ViewModel theo session/entry.

## 28. Đổi account offline: không dùng dữ liệu A làm fallback cho B

Nếu A đã mở app và còn dữ liệu Room, user chọn B khi offline:

| Trạng thái B | Hành vi |
|---|---|
| B đã có phiên offline hợp lệ theo policy và cache B được phép dùng | Có thể hiển thị **cache B**, có nhãn chưa cập nhật server. |
| B chưa bao giờ xác thực trên thiết bị | Không mở dữ liệu private B theo suy đoán; yêu cầu auth phù hợp. |
| Session B hết quyền và policy đòi xác thực lại | Ẩn cache B dù hàng Room còn. |
| B không có cache local, A có 10.000 note | Hiển thị empty/offline/error của **B**; tuyệt đối không fallback sang A. |
| A còn bản sửa pendingSync | Không tự xóa và hứa sync nếu policy không đảm bảo. |

**Offline-first không có nghĩa “bất kỳ dữ liệu nào nằm trong Room đều được phép xem”.** Quyền đọc local là một quyết định sản phẩm/auth phải được xác định rõ, nhất là trên thiết bị nhiều người dùng.

## 29. Trường hợp có tenant/workspace bên trong một account

Một account có thể có quyền vào hai workspace `team-X` và `team-Y`, mỗi workspace đều có note ID 42.

`accountId` **chưa đủ** nếu phân vùng nghiệp vụ theo tenant:

```kotlin
data class WorkspaceScope(
    val accountId: String,
    val workspaceId: String,
    val sessionGeneration: Long
)

data class WorkspaceNoteKey(
    val accountId: String,
    val workspaceId: String,
    val noteId: String
)
```

Room primary key, DAO, cache RAM, Paging remote keys, outbox và upload session phải tính đến `workspaceId` nếu cùng account có các bộ tài nguyên độc lập. Server vẫn xác thực quyền với workspace từ credential/ACL.

Nếu một account bị thu hồi quyền vào workspace X nhưng vẫn có quyền Y, cần invalidation/cleanup **theo workspace**, không mặc định logout toàn account. Đây là mở rộng tự nhiên của nguyên tắc owner scope.

## 30. Nâng cấp Room schema cũ chỉ có một tài khoản

Một ứng dụng phiên bản đầu chỉ có bảng:

```sql
CREATE TABLE notes (
    noteId TEXT PRIMARY KEY NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL
);
```

Khi hỗ trợ nhiều account, không thể chỉ thêm một biến `currentAccountId` trong ViewModel mà coi đã phân vùng dữ liệu. Cần **Room schema migration**:

1. Xác định owner của dữ liệu cũ bằng nguồn đáng tin cậy đã lưu ở phiên bản cũ.
2. Nếu có thể biết chắc chủ sở hữu, chuyển row sang bảng mới có `accountId`/khóa ghép trong transaction migration.
3. Nếu owner không thể xác định, **không gán mọi note cho tài khoản đang đăng nhập**. Tạo quy trình nhập/xác nhận/khôi phục phù hợp.
4. Cập nhật các bảng phụ, index, foreign key, outbox và remote keys.
5. Kiểm thử nâng cấp từ dữ liệu thật của schema cũ trong môi trường thử nghiệm.
6. Không dùng `fallbackToDestructiveMigration` như cách “giải quyết” bằng cách âm thầm xóa sửa đổi offline.

Phân vùng là thay đổi **mô hình dữ liệu**; không phải chỉ là việc đổi một query SQL hoặc gọi `PagingSource.invalidate()`.

## 31. Unit test: cache key phải phân biệt A/B và các phiên A

Một test thuần Kotlin kiểm tra danh tính cache:

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Test

class SessionCacheTest {
    @Test
    fun differentAccountsNeverShareNoteCacheEntry() {
        val cache = SessionNoteCache()
        val aKey = NoteCacheKey("A", "42", 41L)
        val bKey = NoteCacheKey("B", "42", 42L)

        cache.put(
            aKey,
            NoteEntity(
                accountId = "A",
                noteId = "42",
                title = "Của A",
                body = "A",
                updatedAtMillis = 100L,
                localRevision = 0L,
                remoteVersion = null,
                pendingSync = false
            )
        )

        assertNull(cache.get(bKey))
        assertEquals("Của A", cache.get(aKey)?.title)
    }

    @Test
    fun sameAccountDifferentGenerationHasDifferentKey() {
        val first = NoteCacheKey("A", "42", 41L)
        val later = NoteCacheKey("A", "42", 43L)
        assertNotEquals(first, later)
    }
}
```

Test này chứng minh **khóa cache RAM không trùng**, chưa chứng minh SQL/HTTP đúng. Tách test theo tầng để tìm đúng chỗ lỗi, không dùng một test giả bao phủ mọi cơ chế.

## 32. Room test: hai account cùng noteId vẫn độc lập

Một test Room in-memory giả định `notesDao` đã được tạo bằng Room database test:

```kotlin
@Test
fun accountBQueryDoesNotReturnANoteWithSameId() = runTest {
    notesDao.upsertAll(
        listOf(
            NoteEntity(
                accountId = "A",
                noteId = "42",
                title = "Kế hoạch của A",
                body = "AAA",
                updatedAtMillis = 100L,
                localRevision = 0L,
                remoteVersion = null,
                pendingSync = false
            ),
            NoteEntity(
                accountId = "B",
                noteId = "42",
                title = "Công việc của B",
                body = "BBB",
                updatedAtMillis = 200L,
                localRevision = 0L,
                remoteVersion = null,
                pendingSync = false
            )
        )
    )

    val a = notesDao.getNote("A", "42")
    val b = notesDao.getNote("B", "42")

    assertEquals("Kế hoạch của A", a?.title)
    assertEquals("Công việc của B", b?.title)

    notesDao.deleteForAccount("A")

    assertNull(notesDao.getNote("A", "42"))
    assertEquals(
        "Công việc của B",
        notesDao.getNote("B", "42")?.title
    )
}
```

Đây là **fragment test** để ghép với test class có JUnit, `runTest` và Room in-memory setup. Quan trọng: test dùng **DAO/SQLite thật**, không chỉ một `List.filter` fake.

Mở rộng test:

- `editLocal(accountId="A", noteId="42")` không làm body B thay đổi.
- `getNote("B","missing")` trả null, không tìm qua account khác.
- Dọn cache A không xóa remote keys/attachments của B.
- Foreign key theo account không cho draft A tham chiếu nhầm note B.

## 33. Test race: response A đến muộn sau khi chuyển B

Dùng fake API có thể điều khiển thứ tự response:

```mermaid
sequenceDiagram
    participant T as Test
    participant S as Session
    participant API as Fake API
    participant DB as In-memory Room
    participant UI as Compose
    T->>S: Active(A,41)
    T->>API: A GET (giữ response)
    T->>S: Switching
    S-->>UI: Không render note A
    S->>DB: Gate null / generation 42
    T->>S: Active(B,43)
    T->>API: B GET
    API-->>DB: Response B -> gate B/43 -> ghi B
    API-->>DB: Response A -> gate không khớp -> bỏ
    DB-->>UI: Chỉ note B
```

Các assertions:

1. Khi `Switching`, UI không còn hiển thị title “Kế hoạch của A”.
2. `Active(B,43)` chỉ hiển thị row B/42; không có A/42.
3. Response A/gen41 tới muộn không được ghi mới/khôi phục A sau cleanup.
4. Remote keys và query cache B không nhận cursor A.
5. Callback/ACK của A không thay note hoặc outbox B.
6. Khi đăng nhập lại A/gen44, response A/gen41 vẫn không được nhận.
7. Back stack không mở lại màn chi tiết A trong B.
8. Pending edits A được giữ/xử lý/xóa đúng chính sách đã quy định.

**Không chỉ kiểm tra UI ở cuối test.** Race có thể làm dữ liệu A hiện một frame trong lúc Switching rồi biến mất trước assertion cuối. Cần assert cả **trạng thái chuyển tiếp** và DB sau response muộn.

### Test gate đúng tại transaction

Một test riêng gọi `applyResponseIfCurrent(db, A41, ...)` **sau** khi gate chuyển sang B43 và assert `false`; kiểm tra Room không có row do A41 tạo. Nếu muốn chứng minh race với hai transaction cạnh tranh, dùng coroutine test và điều phối thời điểm để xác nhận hai thứ tự commit đều an toàn.

## 34. Test WorkManager và offline outbox qua đổi account

Một test tích hợp nên chuẩn bị:

- Room có R1 của A và R2 của B với `commandId` riêng.
- WorkRequest A đang chờ mạng; sau đó user chuyển B.
- Fake auth chỉ cấp credential B ở phiên mới.
- Fake API ghi lại owner của mỗi request.

Kỳ vọng:

| Sự kiện | Điều cần xác nhận |
|---|---|
| Worker A thức dậy khi B Active | Không gửi payload A bằng credential B. |
| A còn R1 offline khi logout | R1 được giữ/xóa theo policy, không tự ACK. |
| B sync R2 thành công | Chỉ cập nhật metadata và outbox của B. |
| Server ACK A trả muộn | Transaction ACK từ chối nếu scope A cũ không còn hợp lệ. |
| Reopen A khi được phép | Có quy trình xác thực/khôi phục outbox A đúng chủ sở hữu. |
| Process death khi đang Switching | App khôi phục auth trước khi mở dữ liệu riêng tư. |

`work-testing` có thể giúp điều khiển WorkRequest trong test; nhưng phải dùng Room thật/fake API để kiểm tra **lệnh nghiệp vụ** chứ không chỉ assert `WorkInfo.State.SUCCEEDED`.

## 35. Những lỗi thường gặp

| Dấu hiệu | Nguyên nhân | Cách sửa |
|---|---|---|
| B thấy note A có ID 42 | Khóa Room/cache chỉ dùng noteId. | Composite PK và cache key có account. |
| Response A được ghi vào B | Repo đọc currentAccount sau suspend. | Đóng băng AccountScope trước HTTP, guard DB transaction. |
| Đã đổi token nhưng list vẫn là A | Paging/ViewModel/cachedIn còn owner A. | Tạo Pager/VM theo session, UI gate Switching. |
| A đã logout nhưng ảnh vẫn hiện | Cache file/thumbnail không có owner hoặc chưa cleanup. | Account-scoped path/key và dọn theo policy. |
| B nhận kết quả search A | Cache key chỉ có query string. | Account + generation + query/filter key. |
| DB có foreign key nhưng vẫn trộn dữ liệu | Foreign key chỉ tham chiếu noteId, không có account. | Composite foreign key theo owner. |
| B sửa note làm thay đổi A | UPDATE không có `WHERE accountId`. | Mọi read/update/delete đều filter account. |
| Worker A gửi bằng token B | Worker lấy credential của currentAccount mutable. | Bind owner, auth/gate trước send và ACK. |
| ACK A xóa command B | DELETE outbox chỉ theo commandId/ID trùng. | Composite owner + commandId, sequence guard. |
| Cache Room A hiện khi startup trước auth | App dùng “DB còn rows” làm tín hiệu đã login. | Checking → xác thực → Active. |
| Back mở lại màn A sau switch | Nav graph/owner cũ chưa bị pop. | Clear stack/VM scope, guard deep links. |
| Offline B thấy A làm fallback | Lấy “cache gần nhất” không theo owner. | Chỉ dùng cache B đã được phép. |
| Logout xóa outbox A chưa sync | Không có policy pending edit. | Giữ/đợi sync/xác nhận bỏ, không xóa âm thầm. |
| Cache file theo raw accountId gây path lỗi | Ghép chuỗi path chưa validate. | Opaque safe storage ID, path constraints. |
| Có AccountId trong index nhưng SQL trả cả A/B | Query thiếu WHERE, tưởng index là security. | Predicate tại SQL và test. |
| Mất local edit khi remote response cập nhật | `@Upsert` toàn entity không xét pending version. | Merge/version theo transaction. |
| Cùng A đăng nhập lại nhận response A cũ | Chỉ so account ID, không xét generation. | AccountScope gồm generation; gate/version đổi. |
| Dùng plain DataStore để lưu secret | Lẫn settings nhỏ với credential nhạy cảm. | Dùng giải pháp bảo vệ credential phù hợp. |

## 36. Bài tập thực hành

### Bài 1 — Xác định owner của từng lớp

Một ứng dụng có Room notes, Room outbox, DataStore theme, cache ảnh, HTTP cache, Paging `cachedIn` và WorkManager. Hãy chỉ ra owner tối thiểu cần có ở mỗi lớp và hành động khi A → B.

### Bài 2 — Trùng note ID

A và B đều có `noteId="42"`. Viết khóa chính Room, câu SELECT và một cache key RAM để bảo đảm B không đọc note A.

### Bài 3 — Tìm bug sau suspend

```kotlin
val remote = api.listFor(accountA)
val owner = sessionController.currentAccountId
dao.upsertAll(remote.map { it.asEntity(owner) })
```

Nếu `currentAccountId` đã chuyển sang B trong lúc await, điều gì xảy ra? Hãy đề xuất sửa bằng AccountScope và transaction guard.

### Bài 4 — A → B → A

A/gen10 đang tải danh sách, chuyển sang B/gen11, rồi đăng nhập A/gen12. Response A/gen10 mới tới. Có chấp nhận vì cùng account A không? Vì sao?

### Bài 5 — Logout còn pendingSync

A có hai ghi chú đã sửa offline. Sản phẩm yêu cầu xóa dữ liệu A khi logout. Nêu hai chính sách UI hợp lý để tránh hứa sai rằng hai lệnh đã được gửi.

### Bài 6 — WorkManager owner

Worker nhận `ownerAccountId="A"`, nhưng phiên active hiện tại là B. Có được dùng token B gửi outbox A không? Cần xử lý gì với command A và WorkRequest?

### Bài 7 — File cache

Hai account có note 42 và ảnh thumbnail cùng tên. Hãy thiết kế key/path không va chạm, nói rõ vì sao không được ghép raw accountId làm đường dẫn mà không validate.

### Bài 8 — DataStore

Theme được thiết kế theo account nhưng app chỉ lưu một key `theme_mode` toàn cục. Khi A chọn dark rồi chuyển B chọn light, chuyện gì có thể xảy ra? Đề xuất file riêng hoặc namespace key và cleanup.

### Bài 9 — Room migration

Ứng dụng một account có bảng `notes(noteId PRIMARY KEY)`. Phiên bản mới hỗ trợ nhiều account nhưng không thể xác định chắc ai sở hữu các note cũ. Có được gán tất cả dữ liệu cũ cho tài khoản vừa đăng nhập không?

### Bài 10 — Test response A đến muộn

Hãy thiết kế test fake API + Room trong đó A/gen1 gửi GET, chuyển B/gen2, B được commit, A mới trả. Nêu tối thiểu sáu assertion cho UI, Room, remote keys và auth.

### Bài 11 — Deep link sau logout

Android khôi phục route `/notes/42` sau process death; Room vẫn có row của A nhưng session đã SignedOut. UI cần làm gì trước khi hiển thị nội dung? Tại sao `SavedStateHandle.accountId="A"` không đủ?

### Bài 12 — Account và workspace

Cùng account A có workspace X và Y; cả hai có note ID 42. Những bảng/key nào cần thêm workspaceId? Trường hợp nào chỉ accountId sẽ gây lỗi?

## 37. Lời giải gợi ý và tự đối chiếu

**Bài 1.** Room/entity/DAO/outbox gắn account; DataStore theme theo account nếu sản phẩm chọn per-account; ảnh/HTTP cache phân vùng owner hoặc no-store; Paging cachedIn scope session; WorkManager job/credential đúng owner. Khi switch, ẩn UI A, ngắt pipeline và gate, tạo B, dọn cache A theo policy.

**Bài 2.** Room primary key `(accountId,noteId)`; `SELECT ... WHERE accountId=:accountId AND noteId=:noteId`; RAM key `(accountId,noteId,sessionGeneration)` khi cache theo phiên.

**Bài 3.** Response A bị gắn nhãn B. Chụp `scopeA` bất biến trước HTTP, gửi credential của A, khi nhận result kiểm tra `scopeA` với gate hiện hành **bên trong transaction** rồi mới ghi account A nếu được phép; không đọc `currentAccountId` để đặt owner cho response.

**Bài 4.** Không. Gen10 và gen12 là hai phiên khác; response gen10 có thể dùng quyền đã bị thu hồi hoặc dữ liệu lỗi thời. Chỉ chấp nhận nếu account và generation/query identity còn hiện hành.

**Bài 5.** Có thể yêu cầu đồng bộ/giải quyết trước logout; hoặc cho người dùng xác nhận bỏ thay đổi hay xuất bản sao. Nếu sản phẩm hỗ trợ giữ outbox offline đã bảo vệ để đăng nhập lại, phải nói rõ giới hạn và bảo mật.

**Bài 6.** Không gửi A bằng token B. Worker dừng/tạm chặn theo chính sách, outbox A còn pending; khi A đăng nhập hợp lệ thì reconciliation/enqueue mới. Nếu logout policy xóa, phải xử lý mất dữ liệu có chủ đích.

**Bài 7.** Path dưới accountStorageId opaque đã validate và note/asset ID an toàn, có version; raw input có thể chứa ký tự slash hoặc `..`, gây đọc/ghi ra ngoài vùng dự kiến hoặc va chạm.

**Bài 8.** Một key toàn cục khiến preference A và B ghi đè nhau. Dùng namespace theo storage-account-ID trong DataStore chung hoặc file riêng với singleton mỗi file; khi logout cleanup theo policy, không dùng plain DataStore để lưu credential.

**Bài 9.** Không. Cần nguồn mapping owner đáng tin, hoặc cơ chế phân loại/nhập/xác nhận dữ liệu cũ; nếu không xác định được owner thì cách gán tùy tiện có thể làm lộ note của người khác.

**Bài 10.** Assert UI Switching không hiện A, UI Active B chỉ hiện B, B/42 giữ đúng title, response A sau switch không ghi Room, remote key B không chứa cursor A, auth không dùng token B cho request A, back stack A bị dọn và A/gen cũ không được chấp nhận.

**Bài 11.** Hiển thị SignedOut/Checking và yêu cầu auth phù hợp; chỉ khi xác thực account có quyền mới đọc note theo accountId. SavedStateHandle là state điều hướng, không phải bằng chứng quyền.

**Bài 12.** Khóa notes, drafts, outbox, remote keys, attachments, cache RAM/file/search và DAO phải có workspace khi dữ liệu phân vùng theo workspace. Nếu chỉ accountId+noteId, note X/42 có thể đè hoặc xuất hiện như Y/42.

## 38. Checklist triển khai

- [ ] Có một `SessionState` rõ Checking/Switching/SignedOut/Active.
- [ ] Mọi phiên Active có `AccountScope` bất biến; phân biệt thế hệ login A trước/sau logout.
- [ ] UI chuyển sang trạng thái trung tính **trước** HTTP/DB await khi switch.
- [ ] ViewModel và repository của A không tái sử dụng cho B thiếu key/scope.
- [ ] Không dùng Compose `key` để giả định Activity-scoped ViewModel đã bị clear.
- [ ] Room entity dùng khóa ghép theo account; query đọc/ghi/xóa có predicate account.
- [ ] Draft/outbox/foreign keys/remote keys/FTS/attachments đều có owner.
- [ ] Merge remote không ghi đè bản local pendingSync.
- [ ] Kết quả request đến muộn bị kiểm tra gate trong transaction trước khi ghi Room.
- [ ] ACK/outbox và update version có account + sequence guard.
- [ ] Cache RAM/Paging/query/filter key chứa owner và được evict đúng vòng đời.
- [ ] HTTP/auth không chuyển credential giữa account; server kiểm tra quyền thật.
- [ ] File/image cache key và đường dẫn có account ID an toàn, không ghép raw path.
- [ ] DataStore phân biệt settings device-wide với settings per-account.
- [ ] WorkManager job có owner; worker xác thực session trước gửi **và** trước ACK.
- [ ] Logout có chính sách cụ thể cho sửa đổi chưa đồng bộ và dữ liệu nhạy cảm trên đĩa.
- [ ] Dọn tệp/HTTP cache ở ngoài transaction Room có cơ chế recovery sau crash.
- [ ] Back stack/deep link/notification/widget không làm hiện nội dung A sau logout.
- [ ] Offline B chỉ đọc cache B được quyền truy cập, không fallback A.
- [ ] Khi process death, xác minh auth trước khi khôi phục UI riêng tư.
- [ ] Nếu hỗ trợ tenant, mở rộng scope/khóa sang workspaceId theo quyền thực tế.
- [ ] Room migration từ schema một account không tự gán owner khi dữ liệu mơ hồ.
- [ ] Test A/B cùng noteId, response A đến muộn, A→B→A, ACK, WorkManager, offline, logout.
- [ ] Test cả **giai đoạn Switching**, không chỉ screenshot UI cuối.
- [ ] Không log token, body ghi chú, URI nhạy cảm hoặc tên người dùng dưới dạng plain text.

## 39. Tổng kết

**Phân vùng repository, bộ nhớ đệm và dữ liệu theo tài khoản** là một yêu cầu xuyên suốt kiến trúc Android, không phải chỉ một điều kiện `WHERE accountId` hay nút “clear cache”. Một thiết kế tốt gắn **AccountScope bất biến** với repository và mọi request; dùng **Room khóa ghép cùng transaction guard**, cache RAM/Paging/HTTP/file có owner, WorkManager/outbox nhận biết tài khoản và UI có trạng thái Switching để không hiển thị dữ liệu phiên cũ.

Trong ứng dụng Kotlin và Jetpack Compose, **ViewModel/StateFlow** thể hiện phiên hiện hành, **Room** giữ dữ liệu ghi chú offline và phân vùng SQL, **WorkManager** đồng bộ đúng owner khi có quyền, còn server kiểm soát xác thực và phân quyền cuối cùng. Kiểm thử trùng note ID, A → B → A, phản hồi tới muộn, process death và logout khi còn pending edits là cách chứng minh rằng dữ liệu A **không thể vô tình trở thành dữ liệu của B**.

