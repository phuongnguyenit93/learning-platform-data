# Kiểm tra A và B cùng N01 khi đổi tài khoản giữa thao tác chờ

> **Học phần:** Kiểm thử dữ liệu  
> **Phạm vi:** `ANDROID_APPLICATION_DEVELOPMENT` — phát triển ứng dụng Android bằng Kotlin và Jetpack Compose; ViewModel và luồng dữ liệu một chiều, Room làm nguồn dữ liệu local, đồng bộ offline qua WorkManager, kiểm thử thiết bị/hiệu năng và phát hành qua Google Play.  
> **Trọng tâm duy nhất:** kiểm chứng rằng **hai tài khoản A và B đều có ghi chú mã N01** nhưng không bao giờ bị đọc, sửa, hiển thị hoặc đồng bộ nhầm khi người dùng **chuyển tài khoản giữa một thao tác bất đồng bộ đang chờ**.

## 1. Vì sao bài toán “cùng N01” phát hiện nhiều lỗi?

Ứng dụng ghi chú offline-first lưu dữ liệu trên thiết bị, đọc bằng Room, gọi API lấy cập nhật từ server và hiển thị qua ViewModel/Jetpack Compose. Người dùng có thể chuyển tài khoản trong lúc một truy vấn database, request HTTP, lưu ghi chú hoặc Worker chưa hoàn tất.

Tình huống có chủ đích:

- **A/N01:** nội dung “Kế hoạch của A”, do tài khoản A sở hữu.
- **B/N01:** nội dung “Báo cáo của B”, do tài khoản B sở hữu.
- Hai ghi chú có **cùng `noteId=N01`** vì note ID chỉ cần duy nhất **trong phạm vi tài khoản**.
- Người dùng đang ở A, app bắt đầu đọc/sync A/N01 nhưng phản hồi **đang bị giữ**.
- Người dùng chuyển sang B; thao tác của A mới hoàn tất.
- Nếu code chỉ lọc bằng `noteId`, dùng `currentAccountId` ở thời điểm callback hoặc để StateFlow cũ đẩy UI sau switch, dữ liệu A có thể **lộ trong màn B hoặc bị ghi đè vào B/N01**.

Một test “đăng nhập A xem đúng, đăng nhập B xem đúng” **chưa bắt được lỗi**. Phải kiểm **thứ tự cạnh tranh** giữa thao tác và chuyển tài khoản.

## 2. Mục tiêu học tập

Sau bài, bạn có thể:

1. Thiết kế dữ liệu fixture có A/N01 và B/N01 cố ý trùng ID nhưng khác owner, title và nội dung.
2. Xây dựng chuỗi sự kiện có kiểm soát khi **request A pending → switch B → A response đến muộn**.
3. Viết các invariant về UI, Room, outbox, credential và server để chặn đọc/ghi chéo tài khoản.
4. Phân biệt **accountId** và **sessionGeneration** để bao phủ vòng A→B→A.
5. Tách đúng giữa **hủy coroutine** và **kiểm quyền tại thời điểm commit/publish**.
6. Viết DAO dùng khóa ghép (`accountId`, `noteId`) và test Room thực.
7. Tạo fake repository/API giữ trả lời bằng `CompletableDeferred` hoặc kênh barrier.
8. Kiểm các hướng lỗi: đọc HTTP, save local, ACK sync, search/paging, cached state, deep link, process death.
9. Viết test ViewModel/StateFlow/Compose và server authorization với dữ liệu A/B.
10. Dùng test dispatcher/virtual time thay cho `Thread.sleep` để race có thể tái hiện trong CI.
11. Xác định outcome khác nhau cho việc A pending được giữ lại sau logout hay bị hủy theo chính sách sản phẩm.
12. Tổng hợp ma trận test, bằng chứng và tiêu chí PASS/FAIL trước khi phát hành.

## 3. Dữ liệu chuẩn dùng thống nhất toàn bài

| Trường | Tài khoản A | Tài khoản B |
|---|---|---|
| `accountId` | `A` | `B` |
| `noteId` | `N01` | `N01` |
| `title` ban đầu | `Kế hoạch của A` | `Báo cáo của B` |
| `body` ban đầu | `Hẹn họp thứ Hai` | `Tổng hợp tuần này` |
| `localRevision` ban đầu | `4` | `7` |
| `serverRevision` ban đầu | `SA4` | `SB7` |
| Phiên lúc bắt đầu | `Active(A, generation=41)` | Chưa active |
| Quyền owner | A được đọc/sửa A/N01 | B được đọc/sửa B/N01 |

Khi người dùng chuyển A→B, phiên hoạt động được chuyển thành **`Active(B, generation=42)`**. Khi đổi B→A lần nữa, phiên A mới là **`Active(A, generation=43)`**, không tái sử dụng generation 41.

**Không cộng dồn các ca độc lập.** Trong từng test, reset fixture về bảng trên, trừ khi test chỉ định dữ liệu khác. Những mã/timestamps bên dưới là **dữ liệu minh họa**; không phải token tài khoản thật.

## 4. Quy định hành vi nghiệp vụ trước khi test

Giả sử sản phẩm chốt chính sách:

- Chỉ **tài khoản active đã xác thực** được hiển thị ghi chú trên màn hình.
- Khi chuyển tài khoản, màn chuyển sang trạng thái **Switching/Locked** ngay, không hiện danh sách/title/body của phiên cũ trong bề mặt tài khoản mới.
- Dữ liệu A vẫn có thể **được giữ trong Room dưới owner A** để sử dụng offline khi A đăng nhập lại. Không tự xóa note chỉ vì switch.
- Một thao tác **save local của A đã commit** trước khi switch có thể tồn tại trong outbox A, nhưng không tự chuyển thành sửa đổi của B.
- Một thao tác đọc/refresh thuộc `A/gen41` đến muộn **không được publish vào UI B/gen42** hoặc UI A/gen43.
- Worker đồng bộ trong ví dụ dùng chính sách **chỉ thực thi cho tài khoản đang active**; khi A không active, lệnh A vẫn nằm trong outbox chờ A được cho phép. Sản phẩm khác có thể hỗ trợ background sync đa tài khoản, nhưng phải xác thực/token/owner đúng từng account và viết lại test phù hợp.
- Mọi lần đọc/sửa trên backend được kiểm quyền theo identity của token, **không** chỉ tin `accountId` từ client.

Nếu nhóm chọn chính sách khác (ví dụ logout xóa toàn bộ dữ liệu A khỏi máy), tiêu chí sẽ khác. **Phải ghi chính sách trước khi tuyên bố test PASS**, không đổi expected theo kết quả chạy.

## 5. Các invariant: điều luôn đúng bất chấp thứ tự sự kiện

| Mã | Bất biến cần bảo vệ | Quan sát ở đâu? |
|---|---|---|
| **INV-01** | UI Active(B,42) **không hiển thị** title/body A/N01. | Compose semantics/screenshot, ViewModel state. |
| **INV-02** | Query note trong B chỉ trả `(B,N01)`, không trả A/N01. | Room DAO, repository. |
| **INV-03** | Save/DELETE bắt đầu từ A không sửa `(B,N01)`. | Room transaction, outbox. |
| **INV-04** | Request A không sử dụng token B sau switch; request B không dùng token A. | Fake HTTP dispatcher, backend audit. |
| **INV-05** | ACK cho command của A chỉ cập nhật hàng outbox/note đúng owner và sequence. | Room DAO/transaction. |
| **INV-06** | `A/gen41` không được publish lên `A/gen43` khi A→B→A. | StateFlow/UI test. |
| **INV-07** | A/N01 và B/N01 cùng tồn tại mà không đè primary key của nhau. | Room schema/DAO test. |
| **INV-08** | Chỉ một command ID được server áp dụng một lần khi retry. | Backend contract/integration. |
| **INV-09** | Rời màn, recomposition hoặc process death không tạo extra save/HTTP request. | ViewModel/Worker/instrumentation. |
| **INV-10** | Khi phát hiện phiên không hợp lệ, hiển thị neutral và không rò giá trị cached. | Reducer/lifecycle instrumentation. |

Một test có thể thỏa INV-01 mà vẫn vi phạm INV-03 (UI đúng nhưng DB bị sửa nhầm). Vì vậy các invariant phải được kiểm ở **tầng dữ liệu và tầng trình bày**.

## 6. Sơ đồ đường đi của dữ liệu trong bài

```mermaid
flowchart LR
    U["Người dùng đổi A → B"] --> G["Session gate: Switching → Active B/gen42"]
    G --> VM["ViewModel: chỉ nhận state đúng scope"]
    VM --> UI["Compose: neutral / notes của B"]
    G --> R["Repository theo AccountScope"]
    R --> DB["Room với khóa (accountId,noteId)"]
    R --> HTTP["API request + auth owner"]
    DB --> OUT["Outbox command owner A/B"]
    OUT --> W["WorkManager scoped worker"]
    W --> HTTP
    HTTP --> ACK["Kiểm owner/sequence/generation"]
    ACK --> DB
```

Năm bề mặt phải phân biệt:

1. `SessionState`: account và thế hệ phiên nào được phép **hiển thị**.
2. `Room`: lưu rows A và B, có thể tồn tại đồng thời.
3. `Repository`: lấy đúng row theo scope, gọi API với credential đúng owner.
4. `WorkManager`: thực thi outbox theo policy auth/background đã duyệt.
5. `UI`: không tin callback của request cũ để tự bật lại màn hình A.

## 7. Chuỗi race bắt buộc: giữ request A, switch sang B, trả response A

```mermaid
sequenceDiagram
    participant T as Test controller
    participant VM as ViewModel
    participant S as Session gate
    participant API as Fake API
    participant DB as Room
    participant UI as Compose
    S->>VM: Active(A, gen41)
    VM->>API: GET A/N01; chụp scope A/41
    API->>T: Đã vào barrier (chưa trả)
    T->>S: Switching → Active(B, gen42)
    S-->>UI: Neutral → B/N01
    T->>API: Nhả response A/N01
    API-->>VM: "Kế hoạch của A"
    Note over VM: Kiểm scope/generation hiện hành
    VM--xUI: KHÔNG publish A/41
    VM-->>UI: Vẫn B/N01 "Báo cáo của B"
    Note over DB: B/N01 không bị ghi đè
```

**Điểm khác biệt quan trọng:** test phải biết chắc request A **đã bắt đầu và đang pending** trước khi chuyển sang B. Nếu switch quá sớm khiến request A chưa chạy, bài test có thể PASS dù code vẫn lỗi ở trường hợp phản hồi muộn.

Cần **barrier có thể điều khiển** để test chủ động sắp đặt thứ tự, không “chạy 100 lần xem có lỗi không”.

## 8. Khóa Room đúng: composite primary key

Một schema đơn giản:

```kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"],
    indices = [Index(value = ["accountId", "updatedAtMillis"])]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val localRevision: Long,
    val serverRevision: String?,
    val updatedAtMillis: Long
)
```

**Tại sao không dùng `@PrimaryKey val noteId`?** Vì A/N01 và B/N01 hợp lệ cùng lúc. Với primary key chỉ là `N01`, lần insert B có thể bị lỗi unique constraint, hoặc `REPLACE` làm mất bản A.

Có thể chọn một surrogate ID toàn cục, nhưng DAO vẫn **phải lọc owner**; surrogate không tự giải quyết authorization.

## 9. DAO: accountId là tham số bắt buộc cho mọi thao tác

```kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NotesDao {
    @Query(
        "SELECT * FROM notes " +
        "WHERE accountId=:accountId AND noteId=:noteId " +
        "LIMIT 1"
    )
    suspend fun find(
        accountId: String,
        noteId: String
    ): NoteEntity?

    @Query(
        "SELECT * FROM notes WHERE accountId=:accountId " +
        "ORDER BY updatedAtMillis DESC, noteId ASC"
    )
    fun observeAccountNotes(
        accountId: String
    ): Flow<List<NoteEntity>>

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(note: NoteEntity)

    @Query(
        "UPDATE notes SET title=:title, localRevision=:revision " +
        "WHERE accountId=:accountId AND noteId=:noteId"
    )
    suspend fun updateTitle(
        accountId: String,
        noteId: String,
        title: String,
        revision: Long
    ): Int

    @Query(
        "DELETE FROM notes " +
        "WHERE accountId=:accountId AND noteId=:noteId"
    )
    suspend fun deleteLocalRow(
        accountId: String,
        noteId: String
    ): Int
}
```

**AC:** Trong fixture A/N01 và B/N01, `find("A","N01")` và `find("B","N01")` khác nhau; `updateTitle("A","N01",...)` trả số hàng sửa là 1 và **không thay đổi** `B/N01`.

Với offline-first production, **xóa note nghiệp vụ** thường là tombstone + outbox DELETE, không nhất thiết gọi `deleteLocalRow` ngay. Ví dụ DAO `deleteLocalRow` chỉ minh họa phạm vi truy vấn; không dùng nó để phá cơ chế sync.

## 10. Room integration test phát hiện khóa ghép sai

Ví dụ sử dụng Room database test đã cấu hình trong instrumentation/Robolectric. Phần `db` là fixture có DAO thật:

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Test

class AccountIsolatedNotesDaoTest {
    private lateinit var db: NotebookDatabase

    @Test
    fun bothAccountsCanHaveN01WithoutCollision() = runTest {
        val dao = db.notesDao()
        dao.insert(
            NoteEntity(
                accountId = "A",
                noteId = "N01",
                title = "Kế hoạch của A",
                body = "Hẹn họp thứ Hai",
                localRevision = 4,
                serverRevision = "SA4",
                updatedAtMillis = 1000
            )
        )
        dao.insert(
            NoteEntity(
                accountId = "B",
                noteId = "N01",
                title = "Báo cáo của B",
                body = "Tổng hợp tuần này",
                localRevision = 7,
                serverRevision = "SB7",
                updatedAtMillis = 2000
            )
        )

        assertEquals(
            "Kế hoạch của A",
            dao.find("A", "N01")?.title
        )
        assertEquals(
            "Báo cáo của B",
            dao.find("B", "N01")?.title
        )

        val changed = dao.updateTitle(
            "A", "N01", "Kế hoạch A đã sửa", 5
        )
        assertEquals(1, changed)
        assertEquals(
            "Báo cáo của B",
            dao.find("B", "N01")?.title
        )
    }
}
```

**Lưu ý:** phải bổ sung `runTest` import, cách tạo/đóng `NotebookDatabase`, seed cleanup và test runner trong dự án; không dùng một fake `Map<String, NoteEntity>` để tuyên bố đã test SQL composite key. Một integration test có SQLite/Room thực mới kiểm được tính đúng của query.

## 11. SessionState phải mô tả cả khoảng chuyển tài khoản

```kotlin
data class AccountScope(
    val accountId: String,
    val generation: Long
)

sealed interface SessionState {
    data object SignedOut : SessionState
    data object Switching : SessionState
    data class Active(
        val scope: AccountScope
    ) : SessionState
}
```

Một session generation mới được cấp mỗi khi **quyền hiển thị phiên thay đổi**, kể cả A→B→A. **Không chỉ so sánh accountId** vì request A/gen41 có thể trở về lúc user đã đăng nhập lại A/gen43.

Ví dụ:

```text
T0: Active(AccountScope("A", 41))
T1: request A/N01 started; token A for generation 41
T2: Switching
T3: Active(AccountScope("B", 42))
T4: late response A/41 arrives -> DISCARD from active UI
T5: Switching
T6: Active(AccountScope("A", 43))
T7: another late A/41 arrives -> DISCARD, dù accountId vẫn là A
```

**Generation không phải bí mật xác thực**. Backend phải xác minh quyền bằng token/claim thực; generation chỉ là **cơ chế chống response cũ lẫn vào phiên mới** ở client và nơi ghi dữ liệu.

## 12. Reducer thuần Kotlin: không chấp nhận kết quả sai scope

Tách một hàm nhỏ trước khi viết test Android phức tạp:

```kotlin
data class NotePayload(
    val accountId: String,
    val noteId: String,
    val title: String
)

sealed interface NotesUi {
    data object Neutral : NotesUi
    data class NoteShown(
        val scope: AccountScope,
        val title: String
    ) : NotesUi
}

fun reduceNoteResponse(
    current: SessionState,
    requestScope: AccountScope,
    payload: NotePayload
): NotesUi {
    val active = current as? SessionState.Active
        ?: return NotesUi.Neutral

    if (active.scope != requestScope) return NotesUi.Neutral
    if (payload.accountId != active.scope.accountId) {
        return NotesUi.Neutral
    }
    if (payload.noteId != "N01") return NotesUi.Neutral

    return NotesUi.NoteShown(
        scope = active.scope,
        title = payload.title
    )
}
```

Với `requestScope=A/41`, `current=Active(B/42)`, kết quả **Neutral**. Với `current=Active(A/43)` cũng Neutral. Chỉ khi `requestScope` bằng scope hiện hành, owner khớp và noteId đúng thì cho hiển thị.

**Giới hạn quan trọng:** reducer trên giả định màn chi tiết đang xem `N01`. Trong ứng dụng thật, hãy truyền **requested noteId** của route và so sánh nó, không hardcode N01 vào mọi màn. Hơn nữa, reducer trả Neutral nếu có response cũ không có nghĩa nên **ghi Neutral lên UI B đang hiển thị**: response cũ phải bị **bỏ qua hoàn toàn** ở coordinator, không được dùng nó thay thế state hợp lệ của B.

## 13. Nên “discard” callback cũ, không phát Neutral làm mất B

Đây là phân biệt rất quan trọng:

```text
UI đang hiển thị B/N01 = "Báo cáo của B".
Request A/41 đến muộn.
  Lựa chọn sai:
    setUiState(Neutral)    // xóa mất UI B
  Lựa chọn đúng:
    ignore(A/41 response)  // giữ nguyên state B
```

`NotesUi.Neutral` có ích **khi session đang Switching/SignedOut**. Nó không nên trở thành update phát từ một response cũ sau khi B đã active.

Một policy riêng cho publish:

```kotlin
fun mayPublish(
    session: SessionState,
    captured: AccountScope
): Boolean {
    val active = session as? SessionState.Active
        ?: return false
    return active.scope == captured
}
```

Test cả việc **không thấy dữ liệu A** và việc **dữ liệu B không bị xóa bởi callback A**. Chỉ assert “UI không chứa chữ Kế hoạch” là chưa đủ nếu app đang bị trắng màn do callback không đúng.

## 14. Chụp immutable scope trước thao tác suspend

Anti-pattern:

```kotlin
suspend fun loadNoteWrong(): NotePayload {
    // Sai: scope có thể đổi trong khi request đang suspend.
    val response = api.getNote("N01")
    val currentOwner = session.currentAccountId

    return NotePayload(
        accountId = currentOwner,
        noteId = "N01",
        title = response.title
    )
}
```

Nếu response vốn từ A nhưng `currentOwner` lúc trả về là B, app đã **gắn nhãn A thành B**.

Hướng đúng:

```kotlin
suspend fun loadNoteScoped(
    scope: AccountScope,
    api: NotesApi
): NotePayload {
    val response = api.getNote(
        accountId = scope.accountId,
        noteId = "N01",
        auth = api.credentialsFor(scope)
    )

    // Owner có thể cần xác minh từ response/endpoint.
    require(response.ownerAccountId == scope.accountId)

    return NotePayload(
        accountId = scope.accountId,
        noteId = "N01",
        title = response.title
    )
}
```

`NotesApi`/`credentialsFor` là giao diện minh họa cần triển khai. **Không gửi `accountId` từ client như bằng chứng quyền**: API server phải xác thực token và tenant. Ví dụ nhấn mạnh cách **cố định scope qua suspension** và kiểm owner response.

## 15. ViewModel kết hợp Flow: flatMapLatest và gate hiển thị

Một pattern cho danh sách Room theo session:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn

class NotesViewModel(
    private val sessions: StateFlow<SessionState>,
    private val notesDao: NotesDao
) : ViewModel() {

    val notes: StateFlow<NotesScreenState> =
        sessions.flatMapLatest { state ->
            when (state) {
                SessionState.SignedOut,
                SessionState.Switching ->
                    flowOf(NotesScreenState.Locked)

                is SessionState.Active ->
                    notesDao.observeAccountNotes(
                        state.scope.accountId
                    ).map { rows ->
                        NotesScreenState.Ready(
                            scope = state.scope,
                            titles = rows.map { it.title }
                        )
                    }
            }
        }.stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = NotesScreenState.Locked
        )
}

sealed interface NotesScreenState {
    data object Locked : NotesScreenState
    data class Ready(
        val scope: AccountScope,
        val titles: List<String>
    ) : NotesScreenState
}
```

`flatMapLatest` hủy subscription Room Flow cũ khi session đổi; nhưng **không tự chứng minh toàn bộ pipeline an toàn**:

- HTTP callback có thể đến từ code không chịu hủy.
- Một transaction đã commit trước khi cancel không rollback vì UI đổi.
- `stateIn` có thể giữ giá trị `Ready(A)` **trong chốc lát** ở lần session mới phát; UI phải có **session gate độc lập** trước khi render.
- Caches/paging/workers khác vẫn có thể phát state A nếu không scoped.
- Nếu `ViewModel` do Activity sở hữu, dùng Compose `key(...)` trên một subtree **không tự hủy** Activity-scoped ViewModel.

**Mấu chốt:** `flatMapLatest` hỗ trợ ngắt dòng dữ liệu cũ; kiểm owner/generation ở biên ghi/publish vẫn là bắt buộc.

## 16. Compose chặn render A trong khoảng Switching và B active

Render gate nên kiểm **hai nguồn**: session hiện hành và scope gắn với danh sách đã tính.

```kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NotesRoute(
    sessionFlow: StateFlow<SessionState>,
    viewModel: NotesViewModel
) {
    val session by sessionFlow.collectAsStateWithLifecycle()
    val notes by viewModel.notes.collectAsStateWithLifecycle()

    val active = session as? SessionState.Active

    when {
        active == null -> Text("Đang chuyển tài khoản hoặc đã đăng xuất")

        notes is NotesScreenState.Ready &&
            (notes as NotesScreenState.Ready).scope == active.scope -> {
            val ready = notes as NotesScreenState.Ready
            Text(ready.titles.joinToString(separator = " · "))
        }

        else -> Text("Đang tải dữ liệu của tài khoản hiện tại")
    }
}
```

Đoạn demo chỉ hiển thị Text; dự án thực sẽ dùng LazyColumn/empty/error/loading UI. Điều quan trọng là **không chỉ** kiểm `notes is Ready` rồi render, vì `stateIn` có thể đang giữ `Ready(A/41)` khi session đã B/42.

Một test UI phải quan sát **mọi frame/state phát ra** sau switch, không chỉ screenshot cuối. Một thời điểm hiển thị title A trong màn B cũng là rò dữ liệu theo hợp đồng bài.

## 17. Chuyển tài khoản cần một “gate” bền vững nếu có Worker/background

Nếu session chỉ tồn tại trong Activity ViewModel, Worker khi process mới được tạo có thể không biết trạng thái A/B. Một biểu diễn state bền vững có thể được lưu trong Room/DataStore theo kiến trúc:

```text
session_gate:
  activeAccountId
  generation
  authState = SIGNED_OUT | SWITCHING | ACTIVE
  updatedAt

Nghiệp vụ switch:
  1. Commit gate = SWITCHING và tăng generation
  2. UI chỉ render trạng thái neutral
  3. Vô hiệu hóa/cancel request cũ khi có thể
  4. Khởi tạo credentials/session mới
  5. Commit gate = ACTIVE(B,42) sau xác thực
  6. Tạo repository/observer mới scoped B
```

Lưu ý bảo mật: **không lưu access/refresh token thô vào Room không bảo vệ**. Session gate và credential store là hai đối tượng khác nhau; quyền thật vẫn do backend xác minh.

Trong production, thứ tự cấp generation, tắt UI cũ và dọn saved state cần được điều phối để không có một frame nhạy cảm lọt ra. Đây là một **invariant cần test**, không phải bảo đảm tự có khi ghi một row gate.

## 18. Save A/N01 đang chờ: quyết định tại ranh giới transaction

Tình huống thứ hai:

```text
T0: A/gen41 mở editor A/N01, nhấn "Lưu Kế hoạch A2"
T1: Save coroutine chờ đọc bản ghi
T2: User chuyển sang B/gen42
T3: Save coroutine được nhả
T4: Hệ thống cần quyết định có cho commit không
```

Chính sách bài chọn: nếu save **chưa commit trước khi gate đổi**, từ chối thao tác phiên cũ và yêu cầu người dùng xem lại khi đăng nhập A; không tự áp thay đổi vào B. Nếu save đã commit **trước T2**, note A/outbox A được giữ bền vững, không liên quan B.

Một repository fragment:

```kotlin
suspend fun saveTitleIfSessionValid(
    db: NotebookDatabase,
    requested: AccountScope,
    noteId: String,
    newTitle: String
): Boolean = db.withTransaction {
    val gate = db.sessionGateDao().activeScope()
    if (gate != requested) return@withTransaction false

    val row = db.notesDao().find(
        requested.accountId, noteId
    ) ?: return@withTransaction false

    val updated = db.notesDao().updateTitle(
        accountId = requested.accountId,
        noteId = noteId,
        title = newTitle,
        revision = row.localRevision + 1
    )

    if (updated != 1) return@withTransaction false

    db.outboxDao().insert(
        buildFrozenUpdate(
            scope = requested,
            noteId = noteId,
            title = newTitle,
            localRevision = row.localRevision + 1
        )
    )
    true
}
```

`NotebookDatabase`, `sessionGateDao`, `outboxDao` và `buildFrozenUpdate` là contract của ứng dụng. **Điều kiện quan trọng:** gate và update/outbox phải cùng transaction Room. Nếu gate được sửa ở **DataStore riêng**, transaction Room không khóa đồng thời được hai nguồn; cần coordinator/protocol tương thích thay vì giả định atomicity xuyên storage.

## 19. Thao tác đã commit trước switch khác thao tác đang pending

Phân biệt rõ:

| Thứ tự | Kết quả đúng theo chính sách bài |
|---|---|
| Commit local A/N01 xong → A→B | A/N01 cập nhật; outbox A giữ command; B/N01 không đổi. |
| A→B commit gate trước → save A/N01 mới kiểm gate | Save cũ bị từ chối; A/N01 và B/N01 không đổi. |
| Save A đang trong Room transaction → switch yêu cầu gate | Một trong hai transaction thắng theo thứ tự DB, không có nửa note/nửa outbox. |
| Save A lỗi giữa update và outbox insert | Cả hai rollback, không mất trạng thái nhất quán. |
| A→B→A, save từ A/gen41 tới khi A/gen43 | Không được commit chỉ vì accountId trùng; generation khác. |
| Save B/N01 trong lúc B active | Chỉ row B được sửa, outbox command có owner B. |

**Không dùng `CancellationException` như transaction authorization.** Coroutine có thể bị hủy muộn sau khi database đã commit; test phải dựa vào **gate, owner và bản ghi thực**, không dựa vào việc callback có bị cancel hay không.

## 20. Outbox phải chứa owner và payload bất biến

Một command đúng cho lần sửa A:

```kotlin
data class SyncCommand(
    val commandId: String,
    val accountId: String,
    val noteId: String,
    val localSequence: Long,
    val baseServerRevision: String?,
    val frozenTitle: String,
    val sessionGenerationAtCreation: Long,
    val status: String
)
```

Ví dụ:

```text
commandId=R1
owner=A
noteId=N01
localSequence=1
baseServerRevision=SA4
frozenTitle="Kế hoạch A2"
sessionGenerationAtCreation=41
status=PENDING
```

Khi user chuyển B:

- Không thay `R1.accountId` thành B.
- Không thay `R1.frozenTitle` bằng title B/N01.
- Nếu theo chính sách active-only, R1 có thể tiếp tục PENDING trong Room A.
- Khi A đăng nhập lại gen43, Worker mới có thể **kiểm lại quyền A và tiếp tục R1** với credential A hợp lệ theo policy; không bắt buộc loại bỏ command chỉ vì nó được tạo ở gen41.
- Response từ một **attempt** A/gen41 cũ không được ghi ACK sai hoặc làm sai UI A/gen43; cần kiểm owner, attempt identity, sequence và kết quả authoritative.

**Phân biệt:** `sessionGenerationAtCreation` để audit/chặn callback cũ, không phải expiry vĩnh viễn của một outbox command hợp lệ. Dữ liệu bền vững có thể cần được phục hồi dưới phiên mới cùng owner.

## 21. ACK đến muộn: đừng sửa nhầm B/N01

Một Worker đã gửi `R1(owner=A,note=N01)`. Trong lúc chờ server:

```text
T0: Work A/gen41 gửi R1, frozenTitle="Kế hoạch A2"
T1: User switch B/gen42
T2: Server trả ACK {account=A, commandId=R1, seq=1, rev=SA5}
T3: App nhận response ACK, phải xử lý theo chính sách
```

Nếu sản phẩm chỉ cho Worker tác động khi owner active, hãy **giữ command pending/retryable** hoặc đánh dấu một **ACK có bằng chứng bền vững dành riêng cho A** sau khi kiểm chuẩn; tuyệt đối không apply response vào B/N01. Một hệ thống đa account sync có thể cập nhật metadata A khi B active, **nhưng vẫn phải update đúng `accountId=A`** và không phát private A UI vào B.

DAO ghi ACK nên có predicate chính xác:

```kotlin
@Query(
    "UPDATE sync_outbox SET status='ACKED', " +
    "serverRevision=:serverRev " +
    "WHERE accountId=:accountId " +
    "AND commandId=:commandId " +
    "AND localSequence=:sequence " +
    "AND status IN ('PENDING','RETRYABLE','IN_FLIGHT')"
)
suspend fun acknowledgeCommand(
    accountId: String,
    commandId: String,
    sequence: Long,
    serverRev: String
): Int
```

**Nếu backend không trả server owner:** worker phải có request context bất biến, xác minh authenticated account/command ID và áp điều kiện đủ mạnh. Nếu response chứa owner, vẫn không được tin client-provided owner mà thiếu authorization server.

## 22. Không biến ACK R1 thành “N01 đã sync” khi R2 còn pending

Một tình huống ngay trong tài khoản A:

```text
R1: A/N01 = "Kế hoạch A2"; sequence=1; PENDING
R2: A/N01 = "Kế hoạch A3"; sequence=2; PENDING

Server ACK R1.
R2 vẫn chưa được gửi.
```

**Đúng:** cập nhật R1→ACKED; giữ R2→PENDING, UI A vẫn báo “Có thay đổi chưa đồng bộ”. Nếu đang ở B, UI B chỉ đếm pending của B, không lấy số command A làm badge B.

**Sai:** dùng `UPDATE notes SET synced=true WHERE noteId='N01'`, vừa làm sai A (vì R2 pending) vừa có thể đánh dấu B/N01 synced do thiếu owner.

Một kiểm thử dữ liệu mạnh cần assert ba giá trị: **ACK row R1**, **pending R2** và **B/N01 không thay đổi**.

## 23. Fake API có “barrier” để tạo race chính xác

Một fake API giúp bài test chủ động dừng ở hai điểm:

1. **Started barrier:** chắc chắn request A/N01 đã bắt đầu và đang chờ.
2. **Release barrier:** chỉ khi test ra lệnh, response A mới được trả.

Ví dụ dùng `CompletableDeferred`:

```kotlin
import kotlinx.coroutines.CompletableDeferred

data class RemoteNote(
    val ownerAccountId: String,
    val noteId: String,
    val title: String
)

class ControlledNotesApi {
    val requestStarted = CompletableDeferred<AccountScope>()
    val releaseResponse = CompletableDeferred<Unit>()

    suspend fun fetch(
        requestScope: AccountScope,
        noteId: String
    ): RemoteNote {
        requestStarted.complete(requestScope)
        releaseResponse.await()

        return RemoteNote(
            ownerAccountId = requestScope.accountId,
            noteId = noteId,
            title = "Kế hoạch của A"
        )
    }
}
```

Cách dùng:

```kotlin
// Pseudocode ở trong runTest/TestScope có test dispatcher.
val requestJob = backgroundScope.launch {
    repository.loadRemote(
        AccountScope("A", 41),
        "N01",
        api
    )
}

// Đợi tín hiệu đã vào request trước khi switch:
assertEquals(
    AccountScope("A", 41),
    api.requestStarted.await()
)

sessionController.switchTo(
    AccountScope("B", 42)
)

api.releaseResponse.complete(Unit)
runCurrent()
// Assert: màn B không chứa nội dung A, DB B/N01 không đổi.
```

`repository`, `sessionController` và `backgroundScope` là fixture cần triển khai trong test thật. Các điểm chờ được xác lập bởi **sự kiện có cấu trúc**, không phải `delay(100)` tùy tiện.

**Cảnh báo:** nếu job A đã bị hủy bởi `flatMapLatest`, `releaseResponse.await()` có thể không trả một callback nào nữa. Đây là một case **kiểm cancellation**, chưa chứng minh khả năng chịu đựng callback đến muộn từ SDK/callback bên ngoài không hủy được. Cần thêm test coordinator tiếp nhận **result A/41 giả lập đến sau switch**.

## 24. Test điều phối callback cũ không phụ thuộc cancellation

Tách biên nhận kết quả vào hàm có thể gọi trực tiếp:

```kotlin
data class ScopedResult(
    val requestScope: AccountScope,
    val note: RemoteNote
)

class SafeNoteResultCoordinator(
    private val sessions: () -> SessionState,
    private val onAccepted: (ScopedResult) -> Unit
) {
    fun onResult(result: ScopedResult): Boolean {
        val active = sessions() as? SessionState.Active
            ?: return false

        if (active.scope != result.requestScope) {
            return false
        }

        if (result.note.ownerAccountId !=
            active.scope.accountId
        ) {
            return false
        }

        if (result.note.noteId != "N01") {
            return false
        }

        onAccepted(result)
        return true
    }
}
```

Một test hoàn toàn thuần Kotlin:

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class LateResponseCoordinatorTest {
    @Test
    fun lateAResponseNeverReplacesB() {
        var session: SessionState = SessionState.Active(
            AccountScope("A", 41)
        )
        val accepted = mutableListOf<ScopedResult>()

        val coordinator = SafeNoteResultCoordinator(
            sessions = { session },
            onAccepted = { accepted += it }
        )

        val a = ScopedResult(
            requestScope = AccountScope("A", 41),
            note = RemoteNote(
                "A", "N01", "Kế hoạch của A"
            )
        )

        session = SessionState.Switching
        session = SessionState.Active(
            AccountScope("B", 42)
        )

        assertFalse(coordinator.onResult(a))
        assertTrue(accepted.isEmpty())

        val b = ScopedResult(
            requestScope = AccountScope("B", 42),
            note = RemoteNote(
                "B", "N01", "Báo cáo của B"
            )
        )
        assertTrue(coordinator.onResult(b))
        assertEquals(listOf(b), accepted)
    }

    @Test
    fun oldAResponseIsRejectedEvenWhenAIsActiveAgain() {
        var session: SessionState = SessionState.Active(
            AccountScope("A", 43)
        )
        var acceptedCount = 0

        val coordinator = SafeNoteResultCoordinator(
            sessions = { session },
            onAccepted = { acceptedCount++ }
        )

        val fromOldA = ScopedResult(
            AccountScope("A", 41),
            RemoteNote("A", "N01", "Kế hoạch của A")
        )

        assertFalse(coordinator.onResult(fromOldA))
        assertEquals(0, acceptedCount)
    }
}
```

**Giới hạn:** đọc session rồi gọi `onAccepted` là hai bước. Nếu session có thể đổi **giữa check và publish**, coordinator production phải có **serialization/shared dispatcher/mutex hoặc kiểm gate ở điểm commit/publish**. Với data cực kỳ nhạy cảm, không thể chỉ dựa vào một check sớm rồi thực hiện công việc kéo dài trước khi phát UI.

## 25. Thiết kế test coroutine mà không chờ theo thời gian thật

Sử dụng `kotlinx.coroutines.test` và chính các lớp `ControlledNotesApi`, `SafeNoteResultCoordinator` đã định nghĩa ở mục 23–24. Test dưới đây **thực sự khởi chạy request A**, đợi started barrier, rồi chỉ nhả response sau khi chuyển B:

```kotlin
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

@Test
fun delayedAResponseIsIgnoredWhileBResultIsPreserved() = runTest {
    val a41 = AccountScope("A", 41)
    val b42 = AccountScope("B", 42)
    var session: SessionState =
        SessionState.Active(AccountScope("A", 41))

    val api = ControlledNotesApi()
    val accepted = mutableListOf<ScopedResult>()
    val coordinator = SafeNoteResultCoordinator(
        sessions = { session },
        onAccepted = { accepted += it }
    )

    val delayedA = backgroundScope.launch {
        val response = api.fetch(a41, "N01")
        coordinator.onResult(ScopedResult(a41, response))
    }

    // Đảm bảo A đang chờ trước khi thay session.
    assertEquals(a41, api.requestStarted.await())
    session = SessionState.Switching
    session = SessionState.Active(b42)

    val resultB = ScopedResult(
        b42,
        RemoteNote("B", "N01", "Báo cáo của B")
    )
    assertTrue(coordinator.onResult(resultB))

    // Phản hồi A đến sau B.
    api.releaseResponse.complete(Unit)
    delayedA.join()

    // Chỉ kết quả B được chấp nhận, không mất B vì callback A.
    assertEquals(listOf(resultB), accepted)
}
```

Test trên xác minh **coordinator không chấp nhận callback A đến muộn**, không phụ thuộc mạng thật và không cần giả định `flatMapLatest` đã hủy job. Tuy nhiên nó vẫn là **unit test ở biên coordinator**, chưa chứng minh Compose render hoặc Room thực an toàn. Cần thêm test khi session thay đổi **giữa check và publish** bằng coordinator/transaction guard production.

Trong test UI/StateFlow, ghi một cặp **(session snapshot, trạng thái thực sự được render)** mỗi lần giao diện phát trạng thái, thay vì chỉ đọc session ở thời điểm assertion cuối:

```kotlin
sealed interface RenderedUi {
    data object Neutral : RenderedUi
    data object Loading : RenderedUi
    data class Note(
        val scope: AccountScope,
        val title: String
    ) : RenderedUi
}

data class ObservedUi(
    val session: SessionState,
    val rendered: RenderedUi
)

fun violatesActiveOwner(observed: ObservedUi): Boolean {
    val note = observed.rendered as? RenderedUi.Note
        ?: return false
    val active = observed.session as? SessionState.Active
        ?: return true
    return note.scope != active.scope
}
```

Với `ObservedUi`, assertion quan trọng là `observed.none(::violatesActiveOwner)` **trên state thật được giao cho composable**, không phải các nguồn StateFlow độc lập trước gate. Khi render gate đang “Loading B” trong lúc notes Flow còn A, điều đó **không phải rò**; test phải quan sát **rendered state**, không kết luận sai từ state nội bộ. Nếu app cần bảo đảm không xuất hiện một frame title A sau switch, kiểm thêm semantics/UI instrumentation trên thiết bị.

## 26. Dùng Turbine để xác nhận chuỗi emissions

Nếu project có `app.cash.turbine` và coroutines test, có thể kiểm Flow theo thứ tự:

```kotlin
import app.cash.turbine.test
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals

@Test
fun sessionSwitchEmitsNeutralBeforeB() = runTest {
    val sessions = MutableStateFlow<SessionState>(
        SessionState.Active(AccountScope("A", 41))
    )

    val rendered = makeRenderedNotesFlow(
        sessions = sessions,
        repository = fakeRepository
    )

    rendered.test {
        // Kết quả đầu tùy contract của fake: A hoặc Loading.
        val initial = awaitItem()
        verifyExpectedInitialState(initial)

        sessions.value = SessionState.Switching
        assertEquals(RenderedNotes.Locked, awaitItem())

        sessions.value = SessionState.Active(
            AccountScope("B", 42)
        )
        // Đợi B/Loading theo contract (đừng assume mọi app đều
        // phát chính xác cùng số intermediate emissions).
        assertOnlyBOrNeutralUntilReady(this)

        cancelAndIgnoreRemainingEvents()
    }
}
```

`makeRenderedNotesFlow`, `RenderedNotes` và các assertion helper là **hợp đồng test cần triển khai**; đoạn trên là blueprint, không phải ví dụ chạy ngay mà không viết helper.

Lý do không hardcode “đúng 3 emissions”: `StateFlow` có tính conflation, các update liên tiếp có thể được gộp; điều cần test là **invariant trên mọi state được render**, không phải số event nội bộ chính xác nếu framework không cam kết số ấy.

## 27. Bảo vệ tại biên ghi database, không chỉ ở ViewModel

Một lỗi tinh vi: code đã chặn publish A lên UI B, nhưng sau HTTP A response lại viết vào Room với key chỉ `N01`.

```kotlin
// Sai:
@Query("UPDATE notes SET title=:title WHERE noteId=:noteId")
suspend fun updateRemoteWrong(
    noteId: String,
    title: String
): Int
```

Có thể sửa **cả A/N01 và B/N01**, hoặc cập nhật sai row tùy schema. UI không lộ ngay nhưng mở B lần sau thấy title A.

API đúng phải mang owner:

```kotlin
@Query(
    "UPDATE notes SET title=:title, " +
    "serverRevision=:serverRevision " +
    "WHERE accountId=:accountId AND noteId=:noteId"
)
suspend fun updateRemoteScoped(
    accountId: String,
    noteId: String,
    title: String,
    serverRevision: String
): Int
```

**Nhưng còn một quyết định nữa:** response A/gen41 có được phép cập nhật **Room A** khi B active không? Chính sách active-only của bài quy định **không áp response phiên cũ**, trừ khi dữ liệu đã được backend xác minh và cơ chế sync đa account có hợp đồng riêng. Nếu áp, phải kiểm gate/generation **trong cùng transaction** với update.

Một test cần:

```text
Given Room có A/N01="Kế hoạch của A"
And B/N01="Báo cáo của B"
When A response về sau gate B/42
Then Room B/N01 vẫn giữ "Báo cáo của B"
And UI B vẫn giữ "Báo cáo của B"
And nếu policy cấm stale writes thì Room A/N01 vẫn đúng trạng thái trước phản hồi
```

## 28. Khóa generation cho các response khác nhau

Không chỉ GET note có thể đến muộn:

| Thao tác pending của A | Sau khi B active, kết quả đúng |
|---|---|
| GET A/N01 | Không publish A lên B; không gắn response vào B row. |
| Search A query “Kế hoạch” | Không thay danh sách kết quả tìm kiếm B. |
| Paging A load page 2 | Không nối A rows vào PagingData B. |
| POST update A/N01 | Không ghi ACK từ A vào outbox B; không mở UI B bằng title A. |
| DELETE A/N01 | Không xóa B/N01 chỉ vì cùng noteId. |
| UPLOAD attachment của A/N01 | Không gắn file A vào B/N01. |
| WorkManager A sync | Không gửi R1 bằng token B và không apply vào B. |
| Room migration/reconciliation | Không đổi owner của A/N01 thành B. |
| Deep link trỏ A/N01 | B phải xác minh quyền, không mở B/N01 “thay thế”. |
| CachedIn/Paging A state | Không render A khi account B đã active. |

Một bài test chỉ giữ chậm HTTP GET là khởi đầu tốt, nhưng không đủ phủ mọi **biên ghi và biên hiển thị**.

## 29. PagingData và cache: nguy cơ khi cùng noteId

Khi dùng Paging 3:

- `Pager` hoặc `PagingSource` nên được tạo theo **account scope cố định** và filter/sort.
- DAO PagingSource phải có `WHERE accountId=:accountId`.
- `cachedIn(viewModelScope)` cache trong scope của ViewModel; cache không tự hiểu account đã đổi.
- `flatMapLatest` tạo nguồn PagingData mới khi session đổi, nhưng UI phải gate theo owner trong khoảng chuyển.
- `LazyPagingItems` và scroll/saved state có thể còn state list cũ trong một frame.
- Compose `key(accountId, generation)` có thể giúp reset subtree UI nhưng **không tự dọn Activity-scoped ViewModel hoặc Room disk cache**.
- Nếu dùng RemoteMediator, remote keys cũng cần khóa theo account và feed identity; HTTP response chậm không được insert A rows sang bảng của B.

Pseudocode:

```kotlin
val paging: Flow<PagingData<NoteEntity>> =
    sessionFlow.flatMapLatest { session ->
        when (session) {
            is SessionState.Active ->
                Pager(
                    PagingConfig(pageSize = 20)
                ) {
                    db.notesDao().pagingSource(
                        session.scope.accountId
                    )
                }.flow

            else -> flowOf(PagingData.empty())
        }
    }.cachedIn(viewModelScope)
```

Với UI, bind cả snapshot scope đến `LazyPagingItems`; **không chỉ kiểm row.noteId == "N01"** vì cả A và B đều hợp lệ có ID ấy. Test chặn release stale, refresh key, invalidation và cache reuse khi A→B→A.

## 30. Search và lọc khi A request đã chạy

Fixture:

```text
A/N01 title="Kế hoạch của A"
B/N01 title="Báo cáo của B"

Query A: "Kế hoạch" đang chờ server.
User switch B.
Query B: "Báo cáo" trả ngay.
Query A đến trễ.
```

**PASS**:

- Text field ở màn B chỉ thể hiện query B theo policy UI.
- Kết quả hiển thị B/N01, không tự chèn A/N01.
- Không hiện “0 kết quả” do A response đè lên danh sách B.
- Remote search cache được key bởi `accountId + query + filter + sort + session scope` tùy thời hạn cache.
- Nếu tìm kiếm local Room, DAO vẫn lọc owner ngay cả khi hai note có cùng ID.

**FAIL** nếu chỉ test “A search pass, B search pass” mà không đảo thứ tự trả kết quả. Cần giữ A request chậm và release sau B result để phát hiện stale overwrite.

## 31. UI state khi switching phải được đóng trước khi fetch B

Một luồng an toàn:

```text
Active(A,41), UI hiển thị A/N01.
User yêu cầu switch.
  ↓
SessionState.Switching (UI neutral ngay)
  ↓
Invalidate scoped collector A, hủy request có thể hủy
  ↓
Rebind credential + repository B
  ↓
Active(B,42), UI Loading B
  ↓
Room B/N01 → UI "Báo cáo của B"
  ↓
Mọi A/41 callback đến muộn → ignored
```

Phải đặc biệt kiểm test ở thời điểm **T giữa Switching và Active B**. Nếu ứng dụng chỉ clear UI sau khi xác thực B xong, “Kế hoạch của A” vẫn có thể nằm trên màn khi user đã nhấn chuyển tài khoản.

Một sản phẩm có thể giữ giao diện A **cho tới khi xác nhận thao tác switch**, nhưng phải thống nhất lúc **bắt đầu ranh giới bảo vệ**. Trong bài, ranh giới là ngay khi trạng thái `Switching` được công bố.

## 32. WorkManager: worker nên nhận owner bất biến, không lấy currentAccount khi chạy

Một Worker được enqueue khi A active nhưng được chạy khi B active sẽ dễ sai nếu:

```kotlin
// Sai: account đang hoạt động lúc Worker chạy có thể là B.
val accountId = sessionRepository.currentAccountId()
val command = outboxDao.getNextPending(noteId = "N01")
api.send(command, credentialStore.currentToken())
```

Thiết kế an toàn hơn:

```kotlin
data class SyncScope(
    val accountId: String,
    val expectedSessionGeneration: Long
)

suspend fun syncOneSafely(
    scope: SyncScope,
    store: SyncStore,
    transport: SyncTransport
): SyncOutcome {
    // Nếu bài áp chính sách chỉ sync account active:
    if (!store.sessionAllows(scope)) {
        return SyncOutcome.Deferred
    }

    val command = store.nextPendingFor(
        accountId = scope.accountId
    ) ?: return SyncOutcome.NothingToDo

    val credential = store.credentialFor(
        scope.accountId
    ) ?: return SyncOutcome.Deferred

    // Không gọi network trong Room transaction.
    val ack = transport.send(
        command = command,
        credential = credential
    )

    // Recheck owner/gate/sequence trong transaction khi ACK.
    return store.acknowledgeIfValid(
        scope = scope,
        command = command,
        ack = ack
    )
}
```

`SyncStore`, `SyncTransport` và `SyncOutcome` là abstraction cần triển khai. `sessionAllows`, `credentialFor` và `acknowledgeIfValid` phải có implementation/ràng buộc transaction đúng, không tự tin cậy data từ `WorkManager.Data`.

Một command của A đã ghi vào outbox nên mang **owner A bền vững**. Nếu A logout, worker dừng/defer; khi A/gen43 đăng nhập lại, hệ thống **re-enqueue** từ outbox A với phiên được cho phép, không gửi bằng token B.

## 33. Race WorkManager: ACK của A về sau B login

Kịch bản:

```mermaid
sequenceDiagram
    participant T as Test
    participant W as Worker A/gen41
    participant API as Fake Server
    participant S as Session
    participant DB as Room
    W->>API: POST R1 owner A; chờ
    API->>T: RequestReceived
    T->>S: Switch A/41 → B/42
    T->>API: Release ACK R1 of A
    API-->>W: ACK A/R1
    W->>DB: Kiểm owner/attempt/session policy
    Note over DB: B/N01 + outbox B không đổi
    W-->>T: Deferred/Done for A policy
```

Assertions:

- Không xuất hiện request `Authorization: Bearer token-B` với body `R1.owner=A`.
- Không có `UPDATE sync_outbox WHERE noteId='N01'` thiếu account.
- Không có backend mutation dưới B/N01.
- Nếu A work bị cancel, R1 không bị mất; vẫn pending/retryable hoặc ACK A theo chính sách đã định.
- UI B không hiển thị status “A vừa đồng bộ xong”.
- Khi A/gen43 đăng nhập lại, R1 được đối soát an toàn, không double apply phía server.

**Không lấy `WorkInfo.SUCCEEDED` làm bằng chứng outbox A/B đã đúng**. Test phải nhìn trạng thái Room và backend.

## 34. Giả lập network timeout sau server commit

Với command `R1`:

```text
T0: Work A gửi R1 với commandId=R1, owner=A, title="Kế hoạch A2".
T1: Server ghi nhận R1 thành công.
T2: Response bị mất → client timeout, R1 còn PENDING.
T3: User switch B/gen42.
T4: A/gen43 login lại; scheduler retry cùng commandId R1.
T5: Server nhận lại R1 và trả kết quả cũ, không tạo side effect thứ hai.
T6: App ACK R1 thuộc A, không động đến B/N01.
```

**Điều kiện đạt:** backend có đúng một hiệu lực R1, Room A outbox ACK đúng sequence, Room B/N01 giữ nguyên. Thao tác gửi lại phải dùng **frozen payload** của R1, không tạo ID mới và không đọc title hiện tại B/N01.

Dùng **MockWebServer** hoặc fake backend có state/idempotency để điều khiển response. Test chỉ dùng fake “HTTP 200” không thể chứng minh server thật xử lý đúng một lần; cần contract/integration test backend nếu yêu cầu exactly-once effect.

## 35. Thao tác DELETE đang chờ không được xóa B/N01

Một ví dụ lỗi:

```kotlin
// Sai: delete theo noteId toàn cục.
@Query("DELETE FROM notes WHERE noteId = :id")
suspend fun deleteByIdOnly(id: String): Int
```

Khi A xóa N01 offline và người dùng chuyển B, một cleanup job đến muộn có thể xóa cả A/N01 và B/N01.

**AC:** DELETE A/N01:

- Chỉ tạo tombstone/outbox cho `(A,N01)`.
- Nếu người dùng switch trước khi local transaction commit theo chính sách bài, phải từ chối thao tác cũ.
- Nếu đã commit, chỉ A/N01 bị đánh dấu deleted.
- B/N01 vẫn xem, tìm và sửa bình thường.
- Response/ACK server của DELETE A không xóa B/N01 khỏi Room hoặc cache.
- Undo/delete retry phải dùng owner + ID + sequence, không chỉ ID.

Test A/N01 và B/N01 luôn seed cùng ID để lỗi lọc owner dễ bị lộ.

## 36. Deep link hoặc saved state từ A khi B đang đăng nhập

Giả sử người dùng từng mở `notes://note/N01` khi A active, sau đó đổi sang B. Một deep link **chỉ chứa `N01`** là mơ hồ: B cũng có N01.

Không nên điều hướng bằng cách “mở note N01 ở tài khoản active bất kể nguồn link”. Với link chỉ gắn A, cần biểu diễn owner hoặc opaque reference được backend xác thực; với link chung, app phải hỏi user/resolve theo authorization contract.

Test:

1. A mở N01, save navigation state.
2. Chuyển B/gen42.
3. Process chết, Activity khôi phục saved state/`SavedStateHandle`.
4. App không tự khôi phục route hiển thị title A trong phiên B.
5. Nếu link/pending Intent yêu cầu A/N01, UI hiển thị chọn tài khoản/xác thực A, không mở B/N01.
6. Dù route chứa `accountId=A`, backend/Room vẫn kiểm auth — URL/Intent không là quyền.

**Không gắn token vào deep link** chỉ để tránh trường hợp mất owner.

## 37. Process death: DB bền vững nhưng callback không bền

Hai nhánh riêng:

| Điểm process chết | Kỳ vọng |
|---|---|
| Sau commit A/N01 + R1, trước enqueue Worker | Dữ liệu A/R1 tồn tại; reconciliation khi app chạy hợp lệ sẽ tìm R1. |
| Trước commit Room | Transaction rollback; không ghi nửa note/nửa outbox. |
| Sau switch B commit, trước UI render B | Khởi động lại từ session gate B/42; không dùng ViewModel/Flow A cũ. |
| Sau server commit R1 nhưng trước ACK local | Retry idempotent; không update nhầm B/N01. |
| Khi User force-stop | Không kỳ vọng background worker/broadcast tự chạy đến khi app được khởi chạy theo điều kiện OS. |
| Trong A→B→A | Generation bền vững không được lùi về 41 khi process mở lại. |

**Lỗi giả định:** sau process death “request cũ chắc chắn không thể ảnh hưởng tới hệ thống”. HTTP đã rời máy có thể vẫn được server xử lý; cần owner/idempotency/ACK/reconcile. Callback trong RAM có thể mất, nhưng **tác dụng backend của request trước đó không được tự động rollback**.

## 38. Test khôi phục từ Room thay vì chỉ nhớ StateFlow

Thiết kế một integration test đóng/mở DB:

```text
GIVEN fixture A/N01 và B/N01
AND session gate Active(B,42)
AND A outbox R1 PENDING

WHEN đóng Room database instance
AND tạo lại AppDatabase từ cùng file test
AND tạo repository/ViewModel mới

THEN active session/generation được khôi phục theo policy
AND Room tìm B/N01 trả "Báo cáo của B"
AND A/N01 vẫn thuộc A
AND R1.owner=A vẫn pending, không tự biến thành B
AND không có private A UI trước khi xác thực lại khi bắt buộc
```

**Lưu ý:** nếu product không lưu authenticated session qua restart, expected sẽ là `SignedOut` và UI neutral. Không được viết test “B vẫn active” trái với security policy. Điều bền vững cần kiểm vẫn là **account ownership và outbox**; quyền phiên phải được phục hồi/xác thực hợp lệ.

## 39. Backend authorization: client gửi accountId không đủ

Một client lỗi hoặc độc hại có thể cố gửi:

```http
GET /accounts/A/notes/N01 HTTP/1.1
Authorization: Bearer <token-of-B>
```

Backend **phải từ chối**, dù path có A và noteId N01 hợp lệ. Tương tự, `POST /accounts/B/notes/N01` với token A không được sửa B.

Dùng contract test:

| Token thực | Path/body owner | Kỳ vọng |
|---|---|---|
| token-A | A/N01 | Cho phép nếu còn quyền; trả dữ liệu A. |
| token-B | B/N01 | Cho phép nếu còn quyền; trả dữ liệu B. |
| token-B | A/N01 | Từ chối theo authorization policy. |
| token-A | B/N01 | Từ chối. |
| token hết hạn | A/N01 | Từ chối, không trả private note. |
| token-A | Request khai owner=A nhưng body chứa owner=B | Từ chối hoặc sanitize theo contract, không ghi B. |

Không bao giờ log token thật vào tài liệu/test result. Trong test, dùng opaque fake token và kiểm hiệu lực auth.

## 40. Test ma trận thứ tự thao tác (interleaving)

Các thứ tự sự kiện đều hợp lệ và đáng test:

| ID | Thứ tự chủ động sắp đặt | Điều kiện PASS |
|---|---|---|
| R01 | GET A bắt đầu → switch B → GET A trả | Không publish A vào UI B. |
| R02 | GET A bắt đầu → GET A trả → switch B | B không giữ A sau Switching. |
| R03 | GET A bắt đầu → switch B → GET B trả → GET A trả | UI vẫn B, không trắng do A callback. |
| R04 | GET A bắt đầu → A→B→A → GET A cũ trả | Gen41 bị từ chối khi Active(A,43). |
| R05 | Save A chờ → switch B commit → save A tiếp tục | Save A cũ bị từ chối theo policy; B không đổi. |
| R06 | Save A commit → switch B | A outbox bền; B không đổi. |
| R07 | Save A transaction đồng thời switch gate | Thứ tự serializable, không nửa trạng thái. |
| R08 | ACK A chờ → switch B → ACK A trả | Chỉ outbox A (hoặc deferred), không B. |
| R09 | R1 ACK → R2 pending → switch B | Không báo đồng bộ hết cho A/B sai. |
| R10 | Search A chờ → switch B → Search B → Search A | Chỉ hiện kết quả B đúng query. |
| R11 | Paging A load 2 chờ → switch B | Không nối A rows vào list B. |
| R12 | DELETE A chờ → switch B | B/N01 tồn tại. |
| R13 | Device offline → commit A/R1 → switch B | A pending được giữ riêng. |
| R14 | A/R1 server commit rồi timeout → switch B → A/login retry | Một hiệu lực server, ACK đúng A. |
| R15 | Process chết sau Room commit trước enqueue | Reconcile R1, không mất. |
| R16 | Force-stop khi B active | Không đòi worker chạy ở trạng thái stopped. |
| R17 | Deep link A/N01 tới khi B active | Không mở nhầm B/N01, yêu cầu auth đúng. |
| R18 | SavedStateHandle A route → switch B/recreate | Không tái hiển thị private A UI. |
| R19 | B/N01 sửa → response A cũ về | Row B giữ title mới của B. |
| R20 | A logout, token bị thu hồi → Worker A bắt đầu | Không gửi bằng token B; xử lý auth failure. |
| R21 | A→B→A với cache/disk snapshot A/41 | Không dùng snapshot cũ như phiên A/43. |
| R22 | Cùng commandId gửi hai lần song song | Backend áp dụng một lần; outbox owner/sequence đúng. |
| R23 | Room query A được hủy giữa chừng | Không ghi B hoặc phát callback A vào UI B. |
| R24 | B chưa có N01 (dữ liệu fixture biến thể) | Không fallback hiển thị A/N01. |
| R25 | Dữ liệu B/N01 có cùng title với A/N01 (biến thể) | Vẫn assert owner/ID, không chỉ nhìn title. |
| R26 | User spam switch A↔B nhanh | UI neutral/đúng owner ở mọi render; không memory leak. |
| R27 | Work A còn pending nhưng app restart B active | Không auto-bind command A vào B. |
| R28 | Server trả response có owner khác request | Từ chối, không ghi DB hoặc UI. |
| R29 | Query notes theo owner B nhưng cached search A tồn tại | Không hiển thị A search cache. |
| R30 | Thao tác A bị từ chối do stale gen | User thấy lỗi/màn phù hợp; không báo “Đã lưu” giả. |

Một test được đánh PASS khi **assertion ở lớp thích hợp** chứng minh invariant. Không chỉ đánh PASS vì ảnh cuối trông giống expected.

## 41. Test data factory để tránh lẫn fixture

Một factory thuần Kotlin:

```kotlin
object AbFixture {
    val a41 = AccountScope("A", 41)
    val b42 = AccountScope("B", 42)
    val a43 = AccountScope("A", 43)

    fun aN01() = NoteEntity(
        accountId = "A",
        noteId = "N01",
        title = "Kế hoạch của A",
        body = "Hẹn họp thứ Hai",
        localRevision = 4,
        serverRevision = "SA4",
        updatedAtMillis = 1000
    )

    fun bN01() = NoteEntity(
        accountId = "B",
        noteId = "N01",
        title = "Báo cáo của B",
        body = "Tổng hợp tuần này",
        localRevision = 7,
        serverRevision = "SB7",
        updatedAtMillis = 2000
    )
}
```

Mỗi test cần seed **cả hai row**, trừ các biến thể ghi rõ. Tạo DB mới hoặc transaction cleanup theo test; không để R1 từ test trước làm sai test sau.

**Cẩn thận:** nếu fixture có title A/B khác nhau, test screenshot có thể phát hiện dễ; nhưng vẫn phải assert `accountId` vì trong dữ liệu thật hai người có thể đặt **cùng tên ghi chú**.

## 42. Thu bằng chứng đúng cách

Một record kết quả có thể là:

```text
CASE: R03 / AC-ACCOUNT-RACE-01
BUILD: <commit-sha> + <artifact-hash>
SEED:
  A/N01 title="Kế hoạch của A"
  B/N01 title="Báo cáo của B"
TIMELINE:
  1. request(A/41,N01) started barrier reached
  2. session switched to Active(B/42)
  3. B/N01 rendered
  4. response A/41 released
ASSERT:
  UI every rendered state after B active belongs to B/42 or neutral
  Room B/N01 unchanged
  Network owner/credential matched
RESULT: PASS/FAIL/BLOCKED
EVIDENCE:
  unit/integration test ID
  room assertion log (redacted)
  fake HTTP trace (no tokens)
  device model/API if instrumentation
```

**Không ghi token thật, title riêng tư thực, screenshot tài khoản cá nhân**. Dùng data giả như trên và trace ID không chứa secret.

Từ kết quả R03, reviewer phải tái lập được thứ tự bằng barrier. Một log “GET done sau 300 ms” mà không có bằng chứng **request đã pending khi switch** là chưa đủ.

## 43. Các anti-pattern khiến test PASS giả

| Anti-pattern | Vì sao nguy hiểm | Sửa bằng |
|---|---|---|
| `Thread.sleep(100)` để “giữ request” | CI có thể nhanh/chậm khác, test không tái hiện thứ tự. | Deferred/barrier + test scheduler. |
| Chỉ assert screenshot cuối | Một frame A có thể đã lọt ra hoặc B từng bị trắng. | Ghi chuỗi rendered states, UI gate. |
| Mock DAO bằng list filter nhưng không test SQLite | Query SQL thiếu account vẫn lọt. | Room integration test thật. |
| Không seed B/N01 | Không có đích để phát hiện overwrite. | Cả A/B cùng noteId. |
| Chỉ test A→B, bỏ A→B→A | So accountId mà không so generation vẫn PASS. | Gen41→42→43. |
| Hủy request là đủ | Callback không hủy được, transaction có thể commit. | Recheck owner/gate ở DB/publish. |
| Ghi Room đúng nhưng render cache sai | Private data vẫn rò UI. | UI gate + host test. |
| Render đúng nhưng Room write thiếu owner | B bị hỏng ngầm. | DB assertions sau callback. |
| Dùng token hiện tại trong Worker | R1 A có thể bị gửi bằng credential B. | Immutable owner + token đúng account. |
| Dùng `WHERE noteId='N01'` | Trúng cả A/B. | Composite keys và DAO scoped. |
| Đếm tất cả outbox làm badge B | Lộ số command A và sai UX. | Count theo account. |
| `WorkInfo.SUCCEEDED` = Synced | Server ACK có thể chưa có. | Assert ACK row/sequence/backend. |
| HTTP timeout = server chưa commit | Retry có thể tạo duplicate. | Idempotency command ID. |
| Cancel trong `onStop` là authorization | Work/service bên ngoài UI vẫn tồn tại. | Auth boundary/transaction guard. |
| Test cache chỉ dựa vào title | Hai owner có thể có title giống nhau. | Assert accountId/generation. |
| Dùng credential dummy nhưng không test backend | Server có thể tin accountId từ client. | Contract test A/B token. |

## 44. Khi nào test cần thiết bị thật?

Các phần có thể tự động hóa nhanh:

- Reducer `mayPublish`, account/session generation.
- DAO Room composite key và transaction.
- Coroutine fake barrier/virtual time.
- Worker fake transport, state ACK/retry.
- API authorization contract với staging.
- PagingSource isolation.

Nhưng vẫn cần instrumentation/device cho:

- Compose navigation và saved state qua Activity recreation.
- Đổi tài khoản khi keyboard đang mở và save đang chờ.
- Xem liệu từng frame nhạy cảm được render trên UI thực.
- Process death, force-stop, system scheduling và WorkManager reschedule.
- Deep links, notifications/widgets nếu có trong phạm vi sản phẩm.
- Kiểm app trên nhiều phiên bản Android/thiết bị.

**Không dùng test Compose tree pass làm bằng chứng Room/server đúng**, và không dùng Room test pass làm bằng chứng Compose không nhấp nháy title A trong màn B.

## 45. Tiêu chí nghiệm thu cho bài học

Một nhóm có thể chốt release gate theo mẫu:

1. **AC-RACE-01:** R01–R04 PASS, không hiển thị dữ liệu A trên phiên B hoặc A thế hệ mới.
2. **AC-RACE-02:** R05–R07 PASS, update local A/B atomic, không có cross-owner write.
3. **AC-RACE-03:** R08–R09 PASS, ACK/outbox scoped và không đánh dấu synced giả.
4. **AC-RACE-04:** R10–R12 PASS, search/Paging/delete không trộn account.
5. **AC-RACE-05:** R13–R16 PASS, offline outbox và process death an toàn.
6. **AC-RACE-06:** R17–R18 PASS, deep link/saved state không bypass auth.
7. **AC-RACE-07:** R19–R22 PASS, worker credential đúng và server idempotent.
8. **AC-RACE-08:** R23–R30 PASS hoặc N/A có lý do được duyệt; test biến thể và spam switches.
9. **AC-SEC-09:** Backend từ chối token A truy cập B/N01 và token B truy cập A/N01.
10. **AC-EVIDENCE-10:** Kết quả có fixture, timeline barrier, build/test tool và assertion từ tầng thích hợp.

**Nếu có bất kỳ rò dữ liệu cross-account hay ghi sai owner, đánh FAIL/P0 và chặn phát hành thử.** Không waiving lỗi quyền riêng tư chỉ vì tình huống hiếm hoặc xảy ra trên mạng chậm.

## 46. Bài tập thực hành

### Bài 1 — Vì sao N01 trùng là chủ đích?

Giải thích tại sao cần hai ghi chú A/N01 và B/N01 cùng tồn tại trong Room. Nếu dùng `PRIMARY KEY(noteId)` thì lỗi gì có thể xảy ra?

### Bài 2 — Response A đến sau B

Request A/41 đang chờ, user chuyển B/42, B/N01 hiển thị đúng, rồi response A trả. Nêu ít nhất bốn invariant cần assert và thời điểm đặt barrier.

### Bài 3 — A→B→A

Response A/gen41 đến khi user đang Active(A,gen43). Có thể dùng nó để render chỉ vì owner vẫn A không? Viết predicate để chặn.

### Bài 4 — Cancellation

Một coroutine fetch A bị cancel khi B active. Liệu cancel có chứng minh không có mutation DB hoặc hiệu lực backend của A? Giải thích.

### Bài 5 — Room DAO

Viết SQL select và update title đúng cho A/N01. Tại sao phải assert B/N01 giữ nguyên sau update?

### Bài 6 — Save chờ transaction

A nhấn Lưu nhưng save đang chờ. Gate chuyển sang B/42 trước khi transaction save kiểm session. Kết quả đúng theo chính sách bài là gì?

### Bài 7 — Save đã commit

A local save commit cả note và outbox trước khi switch. Sau khi chuyển B, có nên xóa outbox A không? Khi nào A có thể tiếp tục sync?

### Bài 8 — ACK R1/R2

R1 của A được ACK, R2 của A còn PENDING, user đang B. Những trạng thái nào phải khác nhau giữa DB A và màn B?

### Bài 9 — Search chậm

Query “Kế hoạch” A đến muộn sau query “Báo cáo” B. Kết quả UI đúng là gì? Cache cần key theo yếu tố nào?

### Bài 10 — Paging cache

Pager A được `cachedIn(viewModelScope)`, B có note N01. Tại sao chỉ dùng Compose `key("B")` chưa đủ?

### Bài 11 — WorkManager

Work A/R1 chạy lúc B active và chỉ có token B. Worker phải làm gì? Nếu A đăng nhập lại gen43, có thể tiếp tục command R1 cũ thế nào?

### Bài 12 — Timeout server

Server đã apply R1 rồi client timeout. Khi A đăng nhập lại, client retry. Làm sao không double apply và không ghi ACK nhầm B?

### Bài 13 — Process death

App bị kill sau khi note A và R1 commit Room nhưng trước enqueue WorkManager. Những dữ liệu nào phải còn, và làm sao reconciliation tìm lại R1?

### Bài 14 — Deep link mơ hồ

Một deep link chỉ mang `noteId=N01` khi B active nhưng trước đó thuộc A. Cần những guard nào để không mở nhầm ghi chú?

### Bài 15 — Kiểm thử deterministic

Vì sao `delay(200)` hoặc `Thread.sleep(200)` không đủ tạo race ổn định? Mô tả started/release barrier.

### Bài 16 — Evidence và security

Unit reducer PASS và screenshot cuối hiển thị B/N01, nhưng SQL update thiếu account. Có thể đánh PASS? Cần bổ sung bằng chứng gì?

### Bài 17 — Quan sát neutral UI

Response A cũ bị bỏ đúng, nhưng coordinator gọi `setUiState(Neutral)` khiến B/N01 biến mất. Đây có phải kết quả đúng không? Cần kiểm điều gì?

### Bài 18 — Chặn phát hành

Một test R04 fail: sau A→B→A, response A/gen41 đổi nội dung của A/gen43. Nhóm lập luận “không rò sang tài khoản khác”. Có nên chặn beta? Vì sao?

## 47. Lời giải gợi ý và tự đối chiếu

**Bài 1.** Một note ID có thể chỉ duy nhất trong tenant. Khóa đúng là `(accountId,noteId)`; nếu khóa chỉ noteId, insert B bị lỗi hoặc replace A, tạo hỏng dữ liệu. Test phải seed cả hai.

**Bài 2.** Request A phải vào started barrier trước switch. Sau B active, assert UI không thấy A, B vẫn hiển thị, Room B không đổi, request/ACK không dùng token B cho A và outbox scoped. Sau đó mới release response A.

**Bài 3.** Không. `accountId=A` không đủ, `generation 41 ≠ 43`. Predicate `current is Active && current.scope == capturedScope`; nếu không khớp bỏ callback cũ.

**Bài 4.** Không. Request đã gửi có thể đã commit server; Room transaction có thể đã hoàn tất trước cancel, callback từ SDK khác không hủy được. Cần owner/gate checks và idempotency.

**Bài 5.** `SELECT ... WHERE accountId='A' AND noteId='N01'`; `UPDATE ... WHERE accountId='A' AND noteId='N01'`. Assert B không đổi vì UI hiển thị đúng không chứng minh DB không bị cross-write.

**Bài 6.** Save A/gen41 bị từ chối nếu gate đã B/gen42; không commit note/outbox mới cho A và tuyệt đối không ghi B. UI phải giải thích save không thành công, không báo đã lưu.

**Bài 7.** Không xóa command A đã commit chỉ vì switch; giữ outbox A theo chính sách bảo vệ dữ liệu. Khi A/gen43 được xác thực, enqueue lại Worker đúng owner và token A, reconcile R1 idempotently.

**Bài 8.** DB A: R1 ACKED, R2 PENDING; UI A vẫn báo pending nếu active. UI B chỉ hiển thị note/outbox B, không mượn ACK hoặc count của A.

**Bài 9.** UI vẫn hiển thị kết quả B/N01 “Báo cáo của B”, không chèn A/không trắng màn. Cache phải phân theo account, query/filter/sort và phiên/phạm vi hợp lệ.

**Bài 10.** `cachedIn` có thể giữ PagingData A trong ViewModel owner, Compose key chỉ reset subtree nhất định; cần Pager/DAO scoped, flow switching, session gate khi render và remote keys per account.

**Bài 11.** Worker A dừng/defer theo active-only policy khi không có credential A, không gửi R1 bằng token B. Khi A/gen43 trở lại, đọc R1 frozen payload từ Room A, xác thực A, sync/ACK đúng owner; generation cũ không khiến command bền vững bị mất.

**Bài 12.** Server dùng commandId R1 làm idempotency key cho hiệu lực một lần; client retry R1 cùng frozen payload, ACK bằng accountId=A, commandId=R1, sequence, không update theo noteId đơn lẻ.

**Bài 13.** A/N01 và R1 còn trong Room vì đã commit. App startup/work reconciliation duyệt pending A khi session/policy cho phép, enqueue sync; không đặt toàn bộ dữ liệu R1 trong memory/WorkManager Data.

**Bài 14.** Deep link phải được resolve owner theo contract, kiểm authenticated account và note authorization; nếu mơ hồ thì yêu cầu chọn tài khoản/xác thực, không tự lấy B/N01 vì cùng ID.

**Bài 15.** Scheduler, emulator và CI có độ trễ khác nhau; sleep không chứng minh request đã started. Barrier thứ nhất xác nhận request đang chờ, test switch/verify B, barrier thứ hai release A, sau đó assert.

**Bài 16.** Không. Room có thể đã bị ghi sai dù UI đúng. Cần DAO integration test có A/B cùng N01, query sau update và backend scoped auth checks.

**Bài 17.** Không: stale callback không được xóa B state hợp lệ. Phải **ignore** result A, không publish Neutral từ nó; chỉ session Switching/SignedOut mới phát Neutral theo policy. Test cả UI B còn đúng.

**Bài 18.** Có. Đây là **stale session write** (ABA) vi phạm generation, có thể mất chỉnh sửa của phiên mới; theo acceptance bài là lỗi P0/P1 tùy tác động dữ liệu, mặc định chặn cho đến khi khắc phục và test lại.

## 48. Checklist kiểm thử trước khi đánh PASS

- [ ] Fixture có **A/N01 và B/N01** khác owner/title/body nhưng cùng noteId.
- [ ] Mỗi test reset DB/session/API fake và ghi rõ generation 41→42→43.
- [ ] Có started barrier bảo đảm request A thực sự pending trước switch.
- [ ] Có release barrier cho response đến muộn, không phụ thuộc `Thread.sleep`.
- [ ] Có test callback không thể cancel/được inject trực tiếp sau switch để kiểm gate.
- [ ] Room primary key và toàn bộ DAO read/update/delete filter `accountId`.
- [ ] Không có local hoặc remote response gắn nhãn owner bằng `currentAccountId` sau suspend.
- [ ] Caches/search/Paging/RemoteMediator remote keys có owner scope đúng.
- [ ] ViewModel/Compose render gate dùng **session hiện hành và scope của state**.
- [ ] Trạng thái Switching/SignedOut ẩn private UI ngay theo policy.
- [ ] Late response A không publish A và cũng không xóa B state đang hợp lệ.
- [ ] Có test A→B→A và generation cũ bị từ chối.
- [ ] Save transaction kiểm owner/generation cùng note/outbox update.
- [ ] Save đã commit trước switch không bị xóa dữ liệu A hoặc đổi owner thành B.
- [ ] Save chưa commit khi gate đã đổi bị từ chối đúng UX, không báo đã lưu giả.
- [ ] Outbox chứa commandId, accountId, noteId, sequence, frozen payload.
- [ ] Worker luôn dùng credential đúng owner, không lấy current token B cho command A.
- [ ] ACK scoped theo account/commandId/sequence, không chỉ noteId.
- [ ] Server idempotent khi retry sau timeout; không tạo hai hiệu lực R1.
- [ ] UI pending chỉ hết khi các command liên quan được ACK phù hợp.
- [ ] Backend từ chối token B truy cập A/N01 và token A truy cập B/N01.
- [ ] Deep link/saved state sau switch không mở note bằng ID mơ hồ.
- [ ] Process death/force-stop được test riêng; Room durable và reconciliation hoạt động.
- [ ] Test ghi nhận **mọi rendered state** sau switch, không chỉ screenshot cuối.
- [ ] Unit reducer, Room integration, Worker+fake API và device test đều có vị trí rõ.
- [ ] Không log token, private body hoặc dùng account production trong fixture.
- [ ] R01–R30 có PASS/FAIL/BLOCKED/N/A với lý do, build, môi trường, bằng chứng.
- [ ] Mọi lỗi cross-account read/write hoặc stale ABA overwrite được ưu tiên sửa trước phát hành thử.

## 49. Tài liệu Android chính thức để mở rộng

Các API và chính sách thay đổi theo phiên bản thư viện/Android, nên kiểm lại trước khi dùng trong dự án production:

1. [Guide to app architecture](https://developer.android.com/topic/architecture) — repository, ViewModel, nguồn sự thật và state.
2. [Room](https://developer.android.com/training/data-storage/room) — entities, composite primary key, DAO, transactions.
3. [Testing Room and migrations](https://developer.android.com/training/data-storage/room/testing-db) — kiểm DAO bằng database thực.
4. [Kotlin Flow in Android](https://developer.android.com/kotlin/flow) — Flow, cancellation và lifecycle.
5. [Lifecycle-aware state collection](https://developer.android.com/topic/libraries/architecture/coroutines) — `repeatOnLifecycle`.
6. [Paging 3](https://developer.android.com/topic/libraries/architecture/paging/v3-overview) — Pager, PagingSource, RemoteMediator/cache.
7. [WorkManager testing](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing) — driver, constraint và lifecycle.
8. [Testing Compose](https://developer.android.com/develop/ui/compose/testing) — semantics/UI test và vòng đời.
9. [Android app testing](https://developer.android.com/studio/test) — unit, instrumentation, device matrix.

Ví dụ trong bài nêu rõ các lớp project cần tự xây (DI, server APIs, Room database, fake barrier). Một đoạn snippet riêng lẻ **không phải hệ thống hoàn chỉnh đã compile**, và kiểm thử thực cần dùng SDK/dependency phiên bản tương thích.

## 50. Tổng kết

**Kiểm tra A và B cùng N01 khi đổi tài khoản giữa thao tác chờ** là bài toán về **ranh giới dữ liệu, phiên và tính thứ tự của các thao tác bất đồng bộ**. Cùng một `noteId=N01` là hợp lệ khi owner khác nhau, nên mọi read/write/ACK phải mang owner; `accountId` không đủ để chặn phản hồi phiên A cũ sau A→B→A, vì cần thêm **sessionGeneration**.

Một kiểm thử đủ mạnh phải tạo được **request A đang thực sự pending**, chuyển B, chủ động nhả response A, rồi kiểm **cả UI lẫn Room, outbox và backend**. `flatMapLatest` và coroutine cancellation hữu ích nhưng không thay thế **kiểm quyền ngay trước commit/publish**, không khiến side effect HTTP tự rollback và không làm outbox đã commit biến mất. Kết hợp **DAO composite key**, reducer scope, transaction Room, WorkManager credential/ACK scoped, server idempotency và **barrier-based deterministic tests** là cách bảo đảm rằng **không một thao tác chậm của A có thể làm lộ hoặc sửa nhầm N01 của B — kể cả khi người dùng đổi tài khoản nhiều lần và tiến trình bị hủy**.


