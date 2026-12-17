# Kiểm thử ViewModel, reducer hoặc đối tượng quản lý trạng thái

> **Chương:** Kiểm thử logic và dữ liệu  
> **Học phần:** Phát triển ứng dụng di động trên Android và iOS — thiết kế, kiểm thử và phát hành ứng dụng bằng SDK gốc; xử lý vòng đời, lưu trữ ngoại tuyến, mạng và tác vụ nền.  
> **Trọng tâm:** ViewModel, pure reducer và state holder; thiết kế trạng thái có thể kiểm chứng, kiểm thử bất đồng bộ, tương tác lifecycle, dữ liệu và phân tách tài khoản.  
> **Giới hạn:** Mọi mã và fixture là ví dụ học tập; **chưa được build/run trên thiết bị hoặc qua vòng QA học thuật**. Cần đối chiếu với phiên bản SDK/thư viện thực tế khi triển khai.

Ứng dụng **FieldNotes** liệt kê biên bản của kỹ thuật viên. Người dùng bấm **Tải lại** hai lần khi mạng chậm. Kết quả request thứ hai về trước, request thứ nhất về sau; nếu ViewModel dùng “response cuối cùng đến” thay vì **request còn hiệu lực**, giao diện sẽ quay lại dữ liệu cũ. Trường hợp nguy hiểm hơn: đang tải biên bản tài khoản A thì người dùng đăng xuất và đăng nhập B; callback A về muộn và bị hiển thị trong màn hình B. Khi Activity/Scene tái tạo, một snackbar lỗi có thể phát hai lần vì event được collect lại.

Các lỗi đó nằm tại **logic quản lý trạng thái**, và có thể được tìm bằng pure reducer tests, ViewModel tests với fake repository/fake clock, cùng integration tests cho database/network/lifecycle. Một ViewModel test thành công không có nghĩa API server đã kiểm tra ACL; một Compose/SwiftUI screenshot đúng không bảo đảm request cũ đã được bỏ an toàn.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **UI state**, **event/intent/action**, **transition**, **one-off UI effect** và **domain side effect**.
2. Tạo pure reducer với hợp đồng state/event/effect và kiểm thử input → expected output không cần chạy hệ điều hành.
3. Kiểm thử Android `ViewModel`, `StateFlow`, `SharedFlow`, `viewModelScope`, `SavedStateHandle` và Kotlin coroutines bằng `runTest` cùng test dispatcher.
4. Kiểm thử Swift `@MainActor` observable object/SwiftUI state holder bằng XCTest, controllable dependencies và deterministic async scheduling.
5. Chứng minh **loading, content, empty, error, retry, optimistic update, offline và conflict handling**.
6. Tái hiện **double tap, late response, cancellation, logout/account switch, lifecycle recreation** mà không dùng thời gian chờ đoán.
7. Chọn **fake, stub, mock, spy, fake clock** đúng loại; không để bài test chỉ lặp lại logic của fake.
8. Thử bất biến **immutability, event consumption, owner scope và không double side effect**.
9. Đặt ranh giới chứng cứ giữa unit logic, repository integration, UI lifecycle và backend authorization.
10. Xây bài thực hành FieldNotes, ma trận negative cases và checklist phát hành.

## 1. ViewModel, reducer và state holder chịu trách nhiệm gì?

### 1.1. Một màn hình có nhiều trạng thái hơn “đang tải”

~~~text
User taps Refresh
  -> UI emits RefreshRequested
  -> ViewModel / State Holder coordinates transition
  -> Reducer returns new state + command
  -> Repository loads rows
  -> Result event is dispatched
  -> Reducer commits current result or ignores stale result
  -> UI renders state
~~~

**ViewModel** thường là lớp có vòng đời phù hợp UI, gọi repository, giữ state và dispatch jobs. **Reducer** là hàm chuyển state xác định; **state holder** là tên rộng hơn cho đối tượng bao gồm cả hai nhiệm vụ. Chúng liên quan nhưng không phải từ đồng nghĩa.

### 1.2. Năm khái niệm cần phân biệt

| Thành phần | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| **State** | Snapshot được UI render và test so sánh. | Account A, rows, refreshing, lỗi, request generation. |
| **Event/Intent** | Người dùng làm gì hoặc dữ liệu gì vừa tới. | RefreshTapped, LoadSucceeded, AccountSwitched. |
| **Reducer/Transition** | `oldState + event → newState (+ effects)`. | Refresh tăng requestId, bật loading. |
| **Effect/Command** | Công việc phải chạy ngoài reducer. | FetchNotes, persist draft, navigate. |
| **Repository/Domain** | Truy cập dữ liệu, bản ghi, version, quyền nghiệp vụ. | Room/HTTP, backend ACL, outbox. |

**HTTP request không phải state; snackbar xuất hiện một lần không đơn thuần là cờ boolean**. State và one-off effect cần chính sách lifecycle/consumption khác nhau.

### 1.3. Hai cách mô hình hóa UI state

~~~kotlin
// Nhiều cờ độc lập có thể tạo tổ hợp bất hợp lệ:
var isLoading = false
var hasError = false
var isEmpty = false
var rows = emptyList<String>()
~~~

Nếu tất cả cờ bật cùng lúc, UI phải tự đoán. Có hai hướng:

- **Sealed UI state:** `Idle`, `Loading`, `Content(rows)`, `Empty`, `Failed(reason)`. Ngăn states loại trừ nhau.
- **Composite state với invariants:** `rows`, `isRefreshing`, `error`, `pendingEdit`. Hữu ích khi vẫn hiển thị rows cũ trong lúc refresh hoặc báo lỗi mà không xóa nội dung.

Không có một cấu trúc duy nhất cho mọi app. **Đặc tả UX quyết định state được phép tồn tại**, test bảo vệ đặc tả chứ không ép tất cả app dùng cùng enum.

### 1.4. Test gì và không chứng minh gì?

~~~text
Before: rows=[R-101], isRefreshing=false.
Event: RefreshTapped.
Expected:
  isRefreshing=true;
  previous rows still [R-101];
  one FetchNotes effect for current account/request.
~~~

Một test như vậy chứng minh reducer/VM xử lý input; **không** chứng minh backend trả report đúng, HTTP authorization đúng hay Compose render được trên thiết bị.

### 1.5. Kiến trúc tối giản

~~~mermaid
flowchart LR
    UI["Compose / SwiftUI"] -->|User Intents| VM["ViewModel / State Holder"]
    VM --> RED["Pure Reducer"]
    RED -->|Next State| VM
    RED -->|Commands| VM
    VM --> REP["Repository Interfaces"]
    REP --> LOCAL["Room / SwiftData / Files"]
    REP --> REMOTE["HTTP / Backend"]
    VM -->|Observable State| UI
    VM -->|UI Effects| UI
~~~

Sơ đồ mô tả **ranh giới kiểm thử**, không là lệnh tạo sáu lớp riêng cho mọi dự án.

### 1.6. Câu hỏi xác định lớp lỗi

1. Reducer sai dù input đúng? → reducer unit test.
2. UI action gây sai số lần gọi repository? → ViewModel interaction test.
3. Fake đúng nhưng SQL/network sai? → repository integration test.
4. State đúng nhưng button/list hiển thị sai? → Compose/XCUITest.
5. User B đọc report A do server trả sai? → backend object-level ACL contract test, không chỉ ViewModel.

## 2. Hợp đồng state, event và các bất biến

### 2.1. Viết invariants trước khi viết code

**I01 —** Rows đang render phải thuộc **tài khoản active**.  
**I02 —** Refresh không xóa rows hợp lệ nếu UX cho stale-while-refresh.  
**I03 —** Chỉ response khớp **request generation** hiện hành được commit.  
**I04 —** Error không phá dữ liệu bản nháp và không chứa thông tin nhạy cảm.  
**I05 —** Account switch reset protected UI state trước khi tiếp nhận dữ liệu mới.  
**I06 —** Duplicate events không gây side effect trùng ngoài business policy.  
**I07 —** Loading có đường thoát khi success/error/cancel/supersede.  
**I08 —** Empty khác offline/error: “không có bản ghi” khác “chưa thể kiểm tra”.  
**I09 —** Optimistic edit có rollback/merge đúng khi persistence thất bại.  
**I10 —** Snackbar/navigation effect không lặp do collector tái tạo.  
**I11 —** Saved state chỉ chứa dữ liệu nhỏ/không bí mật, có thể restore an toàn.  
**I12 —** Backend ACL/commit version không bị thay bằng client flag.

### 2.2. Ai sở hữu loại sự thật nào?

| Nơi | Thông tin phụ trách | Không được tự quyết |
| --- | --- | --- |
| UI state holder | Loading, form input, selection, pending request, error category. | Backend quyền truy cập và domain revision. |
| Repository | Local cache, load/save result, sync state, serialization. | UI snackbar/navigation consumption. |
| Database | Draft/outbox/rows đã persist đúng owner. | Quyền backend mới bị revoke khi offline nếu không có policy. |
| Backend | Authenticated resource, ACL, version, commit ACK. | UI focus và keyboard. |
| SavedStateHandle | ID/filter/form nhỏ để tái tạo UI. | Tokens, full sensitive object, massive list. |

### 2.3. Event nên mang identity của công việc

~~~text
UserIntent:
  RefreshTapped
  EditTitle(reportId, title)
  RetryTapped
  AccountSelected(accountId)

ResultEvent:
  LoadSucceeded(accountId, requestId, rows)
  LoadFailed(accountId, requestId, category)
  SaveSucceeded(accountId, operationId, serverVersion)
  SaveConflict(accountId, operationId, serverVersion)
~~~

Nếu `LoadSucceeded` chỉ chứa `rows`, reducer không đủ dữ liệu để biết kết quả đã stale hay thuộc account đã logout.

### 2.4. Command không đồng nghĩa kết quả

~~~text
RefreshTapped -> emit FetchNotes(A, requestId=7)
FetchNotes -> request in flight
Network -> LoadSucceeded(A,7,rows)
Reducer -> commit if account and request match
~~~

Tại pure reducer test, assert **effect được yêu cầu**. Tại ViewModel test, fake repository xác nhận effect **được thực thi**. Hai test chứng minh những điều khác nhau.

### 2.5. Pure reducer phải tất định

Không trực tiếp gọi HTTP/SQL, đọc system clock, sinh random UUID, mutate input collections, chạy coroutine, điều hướng hoặc log analytics trong reducer. Khi cần thời gian, locale, UUID, **đưa thành event/input được kiểm soát** hoặc tạo effect do interpreter xử lý.

### 2.6. Bảng transition của FieldNotes

| Old state | Event | New state | Effect |
| --- | --- | --- | --- |
| A, rows R-101, idle, request 4 | RefreshTapped | A, rows R-101, loading, request 5 | Fetch(A,5). |
| A, loading request 5 | LoadSucceeded(A,5,R-202) | A, rows R-202, idle | None. |
| A, loading request 5 | LoadFailed(A,5,Offline) | A, giữ rows cũ, idle + error | None. |
| A, loading request 5 | AccountSwitched(B) | B, rows rỗng, new generation | Fetch(B,next). |
| B, loading request 6 | LoadSucceeded(A,5,...) | B không đổi | None. |
| A, loaded request 7 | LoadSucceeded(A,6,...) | A không đổi | None. |

**Một reducer test đạt khi so sánh cả state và effect**, không chỉ thấy `isLoading=false`.

## 3. Kotlin: xây pure reducer cho danh sách có request generation

### 3.1. Model cho một ví dụ độc lập

Ta xây bản rút gọn của màn hình **Danh sách biên bản**. Có một account đang active; mỗi lần Refresh hoặc đổi account tăng `requestId`. Result event chỉ được áp dụng nếu **cả accountId và requestId khớp**.

~~~kotlin
data class NoteRow(
    val id: String,
    val title: String
)

data class NotesState(
    val accountId: String,
    val rows: List<NoteRow> = emptyList(),
    val isRefreshing: Boolean = false,
    val requestId: Long = 0,
    val error: String? = null
)

sealed interface NotesEvent {
    data object RefreshTapped : NotesEvent
    data class AccountSwitched(
        val newAccountId: String
    ) : NotesEvent
    data class LoadSucceeded(
        val accountId: String,
        val requestId: Long,
        val rows: List<NoteRow>
    ) : NotesEvent
    data class LoadFailed(
        val accountId: String,
        val requestId: Long,
        val safeError: String
    ) : NotesEvent
}

sealed interface NotesEffect {
    data class Fetch(
        val accountId: String,
        val requestId: Long
    ) : NotesEffect
}

data class NotesTransition(
    val state: NotesState,
    val effects: List<NotesEffect> = emptyList()
)
~~~

Trong model này, `safeError` là **error category / thông điệp đã được phân loại**, không phải exception message thô có URL/token/PII. `requestId` là generation trong state holder, **không phải domain version/authorization token**. Code đang làm giả một screen scope; production có thể còn tenant, filter, paging cursor, draft và multiple requests.

### 3.2. Reducer có thể kiểm thử hoàn toàn bằng Kotlin/JUnit

~~~kotlin
fun reduce(
    current: NotesState,
    event: NotesEvent
): NotesTransition {
    return when (event) {
        NotesEvent.RefreshTapped -> {
            val nextId = current.requestId + 1
            NotesTransition(
                state = current.copy(
                    isRefreshing = true,
                    requestId = nextId,
                    error = null
                ),
                effects = listOf(
                    NotesEffect.Fetch(current.accountId, nextId)
                )
            )
        }

        is NotesEvent.AccountSwitched -> {
            val nextId = current.requestId + 1
            NotesTransition(
                state = NotesState(
                    accountId = event.newAccountId,
                    requestId = nextId,
                    isRefreshing = true
                ),
                effects = listOf(
                    NotesEffect.Fetch(event.newAccountId, nextId)
                )
            )
        }

        is NotesEvent.LoadSucceeded -> {
            if (event.accountId != current.accountId ||
                event.requestId != current.requestId) {
                NotesTransition(current)
            } else {
                NotesTransition(
                    current.copy(
                        rows = event.rows.toList(),
                        isRefreshing = false,
                        error = null
                    )
                )
            }
        }

        is NotesEvent.LoadFailed -> {
            if (event.accountId != current.accountId ||
                event.requestId != current.requestId) {
                NotesTransition(current)
            } else {
                NotesTransition(
                    current.copy(
                        isRefreshing = false,
                        error = event.safeError
                    )
                )
            }
        }
    }
}
~~~

Điểm quan trọng: các `LoadSucceeded/LoadFailed` **stale được trả nguyên state**, không xóa rows, không kết thúc một refresh khác và không hiện error của account cũ. `AccountSwitched` **xóa rows ngay**, không chờ request B hoàn thành rồi mới bỏ rows A.

**Giới hạn thiết kế:** Nếu `requestId` có thể vượt `Long.MAX_VALUE`, code cần chính sách khác như opaque request ID; trong một ViewModel ngắn hạn đó thường không phải rủi ro chính nhưng test boundary có thể có trong hệ thống chạy lâu. `event.rows.toList()` tạo bản sao danh sách, song nếu phần tử chứa mutable fields thì vẫn có nguy cơ mutate ngoài; dùng immutable domain values.

### 3.3. Vì sao requestId tăng khi account switch?

~~~text
A / requestId 5 -> Fetch(A,5) pending.
User chooses B.
B / requestId 6 -> Fetch(B,6) pending.
Result(A,5) arrives -> rejected.
Result(B,6) arrives -> committed.
~~~

Nếu chỉ kiểm tra `requestId` mà **không kiểm tra account**, có thể có collision giữa hai ViewModels/cold restore. Nếu chỉ so account mà **không kiểm tra requestId**, refresh cũ của cùng A có thể ghi đè dữ liệu mới.

### 3.4. Stale response không phải lỗi mạng

Lỗi “kết quả cũ đến muộn” không nên được hiển thị như `LoadFailed` trước người dùng:

~~~text
User navigates from A -> B.
Old A HTTP 200 arrives.
Result is STALE, no UI error.
~~~

Trường hợp backend thật trả `403` khi B request không đủ quyền thì đó là **domain/access error** phải được phân loại. Không gộp “stale callback dropped” với “network failed” trong telemetry.

### 3.5. Không để effect chạy hai lần vì reducer được gọi lại

Reducer trả `Fetch` khi nhận `RefreshTapped`. Interpreter chỉ được thực thi **effects của transition đã commit**. Nếu code:

~~~text
reduce(old, event) -> Fetch(A,6) [preview]
reduce(old, event) -> Fetch(A,6) [commit]
interpreter executes both previews
~~~

thì request có thể bị nhân đôi. Test state store cần đảm bảo transition được áp **một lần cho một event dispatch** hoặc có command id/dedup policy phù hợp. **Pure reducer không tự gửi request**, nên có thể kiểm soát số lần interpreter gọi.

### 3.6. Một yêu cầu domain không nên có quyền dựa trên UI

Ở code thật:

~~~text
Fetch(accountId = "A") is a request hint
Repository:
  authenticated session actor must actually be A,
  server authorizes each record for actor A.
~~~

Nếu app nhận accountId="A" nhưng credential hiện tại của B, **backend không được lấy accountId trong query làm quyền**. ViewModel guard giúp ngăn render sai; nó **không thay backend ACL**.

## 4. Kotlin/JUnit: kiểm thử reducer theo bảng trạng thái

### 4.1. Test yêu cầu effect và giữ rows cũ

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class NotesReducerTest {
    private val aRow = NoteRow("R-101", "Kiểm tra trạm A")

    @Test
    fun refreshKeepsRowsAndEmitsFetch() {
        val original = NotesState(
            accountId = "A",
            rows = listOf(aRow),
            requestId = 4
        )
        val next = reduce(original, NotesEvent.RefreshTapped)
        assertTrue(next.state.isRefreshing)
        assertEquals(listOf(aRow), next.state.rows)
        assertEquals(5L, next.state.requestId)
        assertNull(next.state.error)
        assertEquals(
            listOf(NotesEffect.Fetch("A", 5L)),
            next.effects
        )
        assertFalse(original.isRefreshing)
        assertEquals(4L, original.requestId)
    }
}
~~~

Không chỉ assert `loading=true`: test so **effect identity, rows giữ nguyên và input không bị mutate**.

### 4.2. Test success hiện hành, empty và failure

~~~kotlin
@Test
fun currentSuccessCommitsRowsAndStopsRefreshing() {
    val before = NotesState(
        accountId = "A",
        isRefreshing = true,
        requestId = 8,
        error = "OldError"
    )
    val result = reduce(
        before,
        NotesEvent.LoadSucceeded(
            accountId = "A",
            requestId = 8,
            rows = listOf(NoteRow("R-101", "Báo cáo"))
        )
    )
    assertEquals(1, result.state.rows.size)
    assertFalse(result.state.isRefreshing)
    assertNull(result.state.error)
    assertTrue(result.effects.isEmpty())
}

@Test
fun emptySuccessIsNotNetworkError() {
    val before = NotesState(
        accountId = "A",
        rows = listOf(NoteRow("R-101", "Cũ")),
        isRefreshing = true,
        requestId = 8
    )
    val result = reduce(
        before, NotesEvent.LoadSucceeded("A", 8, emptyList())
    )
    assertTrue(result.state.rows.isEmpty())
    assertNull(result.state.error)
    assertFalse(result.state.isRefreshing)
}

@Test
fun refreshFailurePreservesExistingRows() {
    val oldRows = listOf(NoteRow("R-101", "Nháp cũ"))
    val before = NotesState(
        accountId = "A",
        rows = oldRows,
        isRefreshing = true,
        requestId = 8
    )
    val result = reduce(
        before, NotesEvent.LoadFailed("A", 8, "OFFLINE")
    )
    assertEquals(oldRows, result.state.rows)
    assertEquals("OFFLINE", result.state.error)
    assertFalse(result.state.isRefreshing)
}
~~~

Những hàm `@Test` là **các method đặt trong lớp test** (ví dụ `NotesReducerTest`), không phải top-level Kotlin standalone. Lựa chọn UX “giữ rows cũ khi refresh thất bại” là policy của fixture; với dữ liệu cực kỳ nhạy cảm/đổi account, policy phải khác.

### 4.3. Test response cũ không được ghi đè

~~~kotlin
@Test
fun oldRequestResultCannotOverwriteNewerRows() {
    val current = NotesState(
        accountId = "A",
        rows = listOf(NoteRow("R-202", "Mới nhất")),
        isRefreshing = true,
        requestId = 12
    )
    val stale = NotesEvent.LoadSucceeded(
        "A", 11, listOf(NoteRow("R-101", "Cũ"))
    )
    val next = reduce(current, stale)
    assertEquals(current, next.state)
    assertTrue(next.effects.isEmpty())
}
~~~

Test này bắt lỗi **late response** deterministic, không cần thực sự mở mạng rồi cố tạo độ trễ. Integration test cần kiểm chứng ViewModel chuyển request ID đúng khi dùng repository thật.

### 4.4. Test account switch chặn lộ dữ liệu A

~~~kotlin
@Test
fun switchingAccountClearsOldRowsBeforeBLoads() {
    val current = NotesState(
        accountId = "A",
        rows = listOf(NoteRow("R-101", "Riêng tư của A")),
        isRefreshing = true,
        requestId = 5
    )
    val switched = reduce(
        current,
        NotesEvent.AccountSwitched("B")
    )
    assertEquals("B", switched.state.accountId)
    assertTrue(switched.state.rows.isEmpty())
    assertTrue(switched.state.isRefreshing)
    assertEquals(6L, switched.state.requestId)
    assertEquals(
        listOf(NotesEffect.Fetch("B", 6L)),
        switched.effects
    )

    val lateA = reduce(
        switched.state,
        NotesEvent.LoadSucceeded(
            "A", 5, listOf(NoteRow("R-101", "Không được lộ"))
        )
    )
    assertEquals(switched.state, lateA.state)
}
~~~

Điều này chứng minh **state holder không render hàng A dưới B trong transition giả**. Nó chưa chứng minh disk cache, push notification, ảnh preview hay backend đã tách dữ liệu theo account.

### 4.5. Test state ban đầu và retry

Test đầu tiên cần assert `NotesState("A")` có empty rows, `isRefreshing=false`, requestId 0 và error null. Khi Retry chính là RefreshTapped, kỳ vọng lỗi cũ được clear, loading bật, requestId tăng và rows có thể giữ theo UX. Nếu user đã logout, **Retry không được gọi repository A**; account guard cần test riêng.

### 4.6. Test thuộc tính chuyển trạng thái

Ngoài input ví dụ, có thể viết property-based tests:

- Với mọi `LoadSucceeded(account != current.accountId)`, state không đổi.
- Với mọi `LoadFailed(requestId != current.requestId)`, state không đổi.
- `RefreshTapped` không thay `accountId` hoặc rows.
- `AccountSwitched(B)` luôn loại bỏ rows A.
- Một `LoadSucceeded` hiện hành luôn kết thúc refresh.

Framework property-based có thể là Kotest property tests, jqwik ở Kotlin/JVM tùy dependency. **Không cần thêm framework chỉ để thử năm fixture cố định** nếu dự án nhỏ; thêm khi state space lớn.

### 4.7. Nên chú ý điều gì khi assert data class?

Kotlin `data class` so sánh bằng `equals` theo fields. Nếu fields chứa mutable `MutableList`, một test `assertEquals` vẫn có thể không bắt được reference shared bị mutate sau đó. Production nên dùng immutable models, clone tại trust boundary và có test “original input không đổi sau transition”.

### 4.8. Kết luận của các bài unit trên

Nếu JUnit tests PASS, chỉ kết luận:

~~~text
Given synthetic state/event,
reducer produces expected state/effects and ignores stale events.
~~~

**Không** kết luận Room, Retrofit/OkHttp, Compose lifecycle hoặc server account isolation đã PASS.

## 5. Android ViewModel và StateFlow: nối reducer với repository

### 5.1. ViewModel không nên chứa lại mọi điều kiện của reducer

Thiết kế:

~~~text
UI -> viewModel.dispatch(NotesEvent)
ViewModel -> reducer(currentState, event)
ViewModel -> commit new StateFlow value
ViewModel -> interpret list of effects
Repository -> async results
ViewModel -> dispatch result event into same reducer
~~~

Đường vào duy nhất giúp tránh bug “UI click xử lý khác network callback xử lý”; trong code thực cần bảo đảm serialized state updates hoặc atomic transitions.

### 5.2. Repository interface

~~~kotlin
interface NotesRepository {
    suspend fun fetch(accountId: String): List<NoteRow>
}
~~~

**Quan trọng:** `accountId` ở đây là ngữ cảnh request/test, **không** là quyền truy cập backend. Repository production phải lấy credential hợp lệ cho actor hiện tại và backend phải xác minh actor/resource ACL. Repository có thể triển khai Room-first, API-first hoặc hybrid, nhưng ViewModel test chỉ cần interface.

### 5.3. Kotlin ViewModel: state và công việc bất đồng bộ

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import java.io.IOException

class NotesViewModel(
    private val repository: NotesRepository,
    initialAccountId: String
) : ViewModel() {
    private val stateMutex = Mutex()
    private val _state = MutableStateFlow(
        NotesState(accountId = initialAccountId)
    )
    val state: StateFlow<NotesState> = _state.asStateFlow()

    fun dispatch(event: NotesEvent) {
        viewModelScope.launch {
            val effects = stateMutex.withLock {
                val transition = reduce(_state.value, event)
                _state.value = transition.state
                transition.effects
            }
            effects.forEach { effect ->
                when (effect) {
                    is NotesEffect.Fetch -> startFetch(effect)
                }
            }
        }
    }

    private fun startFetch(effect: NotesEffect.Fetch) {
        viewModelScope.launch {
            try {
                val rows = repository.fetch(effect.accountId)
                dispatch(
                    NotesEvent.LoadSucceeded(
                        effect.accountId, effect.requestId, rows
                    )
                )
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: IOException) {
                dispatch(
                    NotesEvent.LoadFailed(
                        effect.accountId,
                        effect.requestId,
                        "NETWORK_UNAVAILABLE"
                    )
                )
            } catch (error: Exception) {
                dispatch(
                    NotesEvent.LoadFailed(
                        effect.accountId,
                        effect.requestId,
                        "UNKNOWN_ERROR"
                    )
                )
            }
        }
    }
}
~~~

**Ví dụ này cố tình ngắn:** Không dùng `Dispatchers.IO` trực tiếp vì repository nên đảm trách context I/O; `Mutex` serialize các state transitions nhưng **không** serialize network calls. Kết quả có thể về sai thứ tự; reducer xử lý bằng requestId/owner. Với production, nên quản lý job cancellation/circuit-breaker/backoff khi refresh liên tục, và chuyển lỗi domain cụ thể (401,403,409,offline) thành typed categories thay vì catch-all.

### 5.4. Lưu ý kỹ thuật về cancellation

Trong Kotlin coroutines, **`CancellationException` là tín hiệu hủy**, không phải network error cần UI retry. Catch tổng quát rồi tạo `LoadFailed` khi `viewModelScope` bị hủy có thể gây effect mới sau màn hình bị xóa. Mẫu trên **ném lại cancellation**, tách nó khỏi `IOException`. Nếu muốn giữ pending state khi màn hình còn nhưng user cancel một request, phải tạo **CancelRequested** event có semantics rõ.

### 5.5. StateFlow là snapshot mới nhất, không phải lịch sử mọi state

`MutableStateFlow` là **hot conflated state holder**:

- Subscriber mới nhận snapshot hiện tại.
- Cập nhật nhanh có thể bị collector chậm **bỏ qua các trạng thái trung gian**.
- Một state `data class` bằng `equals` với current value có thể không phát emission mới.
- Không dùng số emission của StateFlow để đếm số domain commands.
- Nếu cần history/side-effect log, dùng repository ledger hoặc separate events.

Test state cuối bằng `state.value` phù hợp nhiều ca; nếu muốn assert **sequence UI-visible** phải chủ động giữ collector có scheduler phù hợp, không mong mọi intermediate emission sẽ được giữ.

### 5.6. Compose chỉ hiển thị trạng thái, không tự tạo request

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NotesScreen(vm: NotesViewModel) {
    val uiState = vm.state.collectAsStateWithLifecycle().value
    // Render rows/loading/error based on uiState.
    // A user-initiated Refresh button calls:
    // vm.dispatch(NotesEvent.RefreshTapped)
}
~~~

Code là **fragment minh họa**, không phải composable có UI hoàn chỉnh. `collectAsStateWithLifecycle` có lifecycle-aware collection; dependency lifecycle-runtime-compose/version phải được cấu hình. **Không tự gọi refresh trong composable body mỗi recomposition**, nếu không có thể tạo vòng fetch vô tận.

### 5.7. Hãy kiểm tra account owner cả trước và sau load

Khi UI account active đổi A → B:

1. Session manager quyết định actor hiện tại.
2. UI/owner gửi `AccountSwitched(B)` hoặc tạo ViewModel mới scoped account.
3. Reducer clear rows A ngay.
4. Repository load B với credential/tenant scope đúng.
5. Kết quả A cũ về → reducer loại bỏ.
6. Cache/staging/DB phải được phân vùng theo account bởi repository layer.

**Chỉ có bước 5 không đủ bảo vệ dữ liệu:** một `Room` table query thiếu owner filter vẫn có thể trả rows A cho request B; phải có integration/API tests.

### 5.8. Không tạo ViewModel trong mọi recomposition

Nếu Composable trực tiếp gọi constructor `NotesViewModel(repo,...)` trong UI body, mỗi lần recomposition có thể tạo instance mới và mất state/job. Trong app thật, dùng ViewModel owner/DI phù hợp (AndroidX `viewModel()`, navigation-scoped ViewModel, Hilt, v.v.). Test lifecycle cần kiểm chứng **owner scope đúng**; unit test chỉ khởi tạo object không chứng minh saved state owner đúng.

### 5.9. Kiểm thử “không có effect trùng”

Nếu user tap Refresh **một lần**, đảm bảo repository được gọi **một lần theo contract**. Nếu user tap hai lần, yêu cầu sản phẩm là gì?

- Cho hai request: request generation bảo vệ last-intent-wins.
- Debounce/coalesce taps: test chỉ có một fetch trong window.
- Cancel previous and restart: test cancellation và current generation.

**Không giả tất cả ứng dụng đều phải cấm double tap.** Chọn một policy, viết test đúng policy và không double domain writes.

### 5.10. Điều ViewModel này chưa xử lý

Ví dụ không quản lý process death, saved pending jobs, paging, network timeout, offline outbox, navigation, authentication expiry, retries hoặc compose renderer. Những phần này sẽ có test riêng; **không coi một skeleton VM là production architecture hoàn chỉnh**.

## 6. Kotlin coroutines testing: runTest, scheduler và main dispatcher

### 6.1. Vì sao ordinary JUnit test dễ sai?

Đoạn:

~~~kotlin
val vm = NotesViewModel(fake, "A")
vm.dispatch(NotesEvent.RefreshTapped)
assertEquals(true, vm.state.value.isRefreshing)
~~~

có thể chạy assertion **trước** khi coroutine trong `viewModelScope.launch` được scheduler thực thi, hoặc fail vì `Dispatchers.Main` chưa được cài cho JVM unit test. Để test async đúng, cần `kotlinx-coroutines-test` và test dispatcher.

### 6.2. Rule cho Dispatchers.Main trong unit test

~~~kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.TestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.setMain
import org.junit.rules.TestWatcher
import org.junit.runner.Description

@OptIn(ExperimentalCoroutinesApi::class)
class MainDispatcherRule(
    val dispatcher: TestDispatcher = StandardTestDispatcher()
) : TestWatcher() {
    override fun starting(description: Description) {
        Dispatchers.setMain(dispatcher)
    }

    override fun finished(description: Description) {
        Dispatchers.resetMain()
    }
}
~~~

Đặt `@get:Rule val mainDispatcherRule = MainDispatcherRule()` trong JUnit4 test class. Quy tắc này áp dụng cho **local JVM tests sử dụng `viewModelScope` và `Dispatchers.Main`**; với Android instrumentation có Main Looper thực và cơ chế điều phối khác. **`Dispatchers.setMain` chỉ có trong test library**, không dùng production.

### 6.3. `runTest` và `runCurrent`

~~~kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Rule
import org.junit.Test
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue

@OptIn(ExperimentalCoroutinesApi::class)
class NotesViewModelTest {
    @get:Rule val mainDispatcherRule = MainDispatcherRule()

    @Test
    fun refreshStartsLoadingWithoutWaitingForNetwork() = runTest {
        val repo = ControlledNotesRepository()
        val vm = NotesViewModel(repo, "A")
        vm.dispatch(NotesEvent.RefreshTapped)
        runCurrent()
        assertTrue(vm.state.value.isRefreshing)
        assertEquals(1, repo.requests.size)
        assertEquals("A", repo.requests.single().accountId)
        repo.requests.single().complete(emptyList())
        runCurrent()
        assertEquals(false, vm.state.value.isRefreshing)
    }
}
~~~

`ControlledNotesRepository` được khai báo ở mục 7. Test này không đợi network thật. Với `StandardTestDispatcher`, `runCurrent()` cho các tasks đã được schedule tại virtual time hiện tại có cơ hội chạy. `advanceUntilIdle()` chỉ phù hợp khi mọi coroutine cần thiết sẽ hoàn tất hoặc có fake gate được release; **đừng dùng advance vô hạn để chờ job không bao giờ kết thúc**.

### 6.4. StandardTestDispatcher và UnconfinedTestDispatcher

| Dispatcher | Hành vi đáng lưu ý | Dùng khi |
| --- | --- | --- |
| `StandardTestDispatcher` | Tasks được enqueue; test điều khiển bằng scheduler. | Muốn chứng minh loading trước response, ordering và race. |
| `UnconfinedTestDispatcher` | Coroutine có thể bắt đầu ngay tại một số điểm, ít phải advance. | Test đơn giản khi không cần kiểm tra scheduling chính xác. |
| Real `Dispatchers.IO/Main` | Dùng scheduler thực/Android Looper. | Integration/instrumentation tests, không thuần deterministic. |

**Không thay Standard → Unconfined chỉ để chữa test đỏ** nếu lỗi thực là thiếu `runCurrent` hoặc code có race. `runTest` không tự biến một repository có real HTTP/real clock thành fake.

### 6.5. Test dispatchers cần chia sẻ scheduler phù hợp

Khi `Dispatchers.Main` đã được thay bằng `TestDispatcher` trước khi `runTest` bắt đầu, các test dispatchers được tạo đúng cách có thể chia sẻ `TestCoroutineScheduler`. Nếu constructor của repository lại tự tạo dispatcher dùng scheduler khác, `runCurrent()` của test **không điều khiển được** jobs đó.

Để tránh:

- Tránh hardcode `Dispatchers.IO` trong lớp unit đang muốn kiểm soát scheduler, hoặc inject dispatcher.
- Repository fake dùng `suspend` + `CompletableDeferred` thay vì tạo thread riêng.
- Đảm bảo MainDispatcherRule áp dụng **trước** khi ViewModel được tạo.
- Nếu code dùng `delay`, inject test dispatcher/clock và `advanceTimeBy` có chủ đích.

### 6.6. Một test async cần assert trước và sau

~~~text
Given idle, rows=[R-101].
When RefreshTapped (network request is held):
  state.isRefreshing=true, previous rows preserved.
When fake repository completes:
  state.isRefreshing=false, rows updated.
~~~

Nếu chỉ assert state cuối, code sai có thể xóa rows trong lúc loading rồi khôi phục, gây **UI flicker hoặc lộ màn hình trống** mà test không nhận ra.

### 6.7. Cảnh báo `advanceUntilIdle`

Một `StateFlow.collect` liên tục hoặc job retry vô hạn có thể khiến scheduler không “idle” theo cách test mong đợi. Khi test một Flow long-lived:

1. Launch collector trong **backgroundScope** của `runTest`.
2. Dùng `runCurrent` để capture các event cụ thể.
3. Stop/cancel collector trong teardown hoặc để backgroundScope tự hủy.
4. Không kỳ vọng producer vô hạn hoàn tất.

`advanceUntilIdle` có thể skip nhiều virtual delays hoặc làm test vô hạn nếu retry loop không có giới hạn; test phải có termination policy.

### 6.8. Timeouts là một điều kiện riêng

Một repository có timeout cần test **deadline và retry count** bằng fake clock/test scheduler. Không khẳng định coroutine cancellation luôn hủy network socket hoặc server operation đã bắt đầu. Với HTTP commit, backend idempotency/operation ID cần test ngoài ViewModel.

### 6.9. Lỗi coroutine được phát hiện bằng test runner

Uncaught exceptions trong `viewModelScope.launch` có thể khiến test fail hoặc bị ghi lại khác nhau tùy scheduler. Đừng “nuốt” mọi exception trong test để làm xanh. Phân loại `CancellationException` riêng, assert error state cho lỗi expected và để lỗi lập trình chưa dự kiến phát hiện được.

### 6.10. Không chứng minh OS process death bằng JVM test

ViewModel test trên local JVM chứng minh logic object sống trong process test. Nó **không** chứng minh Android process death, Activity restoration, SavedStateHandle automatic persistence hoặc multi-window/Navigation ownership hoạt động đúng trên thiết bị. Cần test instrumented/UI/OS riêng.

## 7. Fake repository với cổng chờ: kiểm thử race và response sai thứ tự

### 7.1. Fake có thể giữ từng request riêng

~~~kotlin
import kotlinx.coroutines.CompletableDeferred

class ControlledNotesRepository : NotesRepository {
    data class Request(
        val accountId: String,
        val result: CompletableDeferred<List<NoteRow>> =
            CompletableDeferred()
    ) {
        fun complete(rows: List<NoteRow>) {
            result.complete(rows)
        }

        fun fail(error: Throwable) {
            result.completeExceptionally(error)
        }
    }

    val requests = mutableListOf<Request>()

    override suspend fun fetch(accountId: String): List<NoteRow> {
        val request = Request(accountId)
        requests += request
        return request.result.await()
    }
}
~~~

**Giới hạn:** `requests` là MutableList dùng trong test một scheduler; production repository cần thread safety/structured concurrency. `CompletableDeferred` cho phép test tự chọn request nào hoàn tất trước, không dựa vào độ trễ mạng hoặc `sleep`.

### 7.2. Test latest refresh wins

~~~kotlin
@Test
fun slowerOldRefreshCannotReplaceNewerResult() = runTest {
    val repo = ControlledNotesRepository()
    val vm = NotesViewModel(repo, "A")

    vm.dispatch(NotesEvent.RefreshTapped)
    runCurrent()
    assertEquals(1, repo.requests.size)

    vm.dispatch(NotesEvent.RefreshTapped)
    runCurrent()
    assertEquals(2, repo.requests.size)

    repo.requests[1].complete(
        listOf(NoteRow("R-202", "Mới nhất"))
    )
    runCurrent()
    assertEquals("R-202", vm.state.value.rows.single().id)

    repo.requests[0].complete(
        listOf(NoteRow("R-101", "Kết quả cũ"))
    )
    runCurrent()
    assertEquals("R-202", vm.state.value.rows.single().id)
}
~~~

Đây là một method trong lớp JUnit4 có MainDispatcherRule và `@OptIn(ExperimentalCoroutinesApi::class)` như mục 6. Nó kiểm tra **hai request được phát và request mới thắng**, dựa policy cho phép double refresh. Nếu product chọn debounce/cancel previous, expected số fetch phải điều chỉnh.

### 7.3. Test user A logout, B login trước khi A trả kết quả

~~~kotlin
@Test
fun accountSwitchRejectsLateResultFromA() = runTest {
    val repo = ControlledNotesRepository()
    val vm = NotesViewModel(repo, "A")

    vm.dispatch(NotesEvent.RefreshTapped)
    runCurrent()
    assertEquals("A", repo.requests[0].accountId)

    vm.dispatch(NotesEvent.AccountSwitched("B"))
    runCurrent()
    assertEquals("B", vm.state.value.accountId)
    assertTrue(vm.state.value.rows.isEmpty())
    assertEquals("B", repo.requests[1].accountId)

    repo.requests[0].complete(
        listOf(NoteRow("R-101", "Nhạy cảm A"))
    )
    runCurrent()
    assertEquals("B", vm.state.value.accountId)
    assertTrue(vm.state.value.rows.isEmpty())

    repo.requests[1].complete(
        listOf(NoteRow("R-202", "Của B"))
    )
    runCurrent()
    assertEquals("R-202", vm.state.value.rows.single().id)
}
~~~

Vì producer A và B độc lập, test xác định **không có một thời điểm commit data A dưới B** trong state của VM. UI cache/database thực và backend token binding cần integration tests riêng.

### 7.4. Test failure đúng request không xóa dữ liệu

~~~kotlin
@Test
fun repositoryIOExceptionBecomesSafeError() = runTest {
    val repo = ControlledNotesRepository()
    val vm = NotesViewModel(repo, "A")
    vm.dispatch(NotesEvent.RefreshTapped)
    runCurrent()

    repo.requests.single().fail(
        java.io.IOException("private URL/token must not be shown")
    )
    runCurrent()

    assertEquals(
        "NETWORK_UNAVAILABLE",
        vm.state.value.error
    )
    assertFalse(vm.state.value.isRefreshing)
    assertFalse(
        vm.state.value.error.orEmpty().contains("token")
    )
}
~~~

Ở đây test kiểm tra **error classification**, không khẳng định mạng thật đã lỗi. Khi URL/token xuất hiện trong exception của thư viện, UI/analytics không được expose nguyên văn; error category an toàn giúp tránh vô tình tiết lộ.

### 7.5. Test callback đến sau khi user chuyển sang route khác

Ngay cả cùng account A, người dùng có thể mở R-101 rồi R-202. Nếu callback R-101 về sau, handler không được tự chọn R-101. Đặt `routeGeneration`/request identity riêng với `accountId`. **`accountId` không đủ** để bảo vệ last-intent-wins trong cùng account.

### 7.6. Cancellation và kết quả đã được commit từ xa

Nếu người dùng nhấn Hủy:

~~~text
Local:
  cancel outstanding coroutine if possible;
  dispatch CancelRequested;
  discard obsolete response by generation.

Remote:
  HTTP POST may already have committed;
  cancellation does NOT undo server write.
~~~

Với read-only fetch, có thể hủy request cho tiết kiệm pin. Với mutation, cần **operation ID, server idempotency, receipt/reconciliation**; không dùng boolean `job.isCancelled` để kết luận “không có side effect”.

### 7.7. Không nên tự tạo race bằng Thread.sleep

Anti-pattern:

~~~kotlin
Thread.sleep(1000)
assertEquals("R-202", vm.state.value.rows.first().id)
~~~

Một CPU nhanh/chậm hoặc CI tải nặng có thể đổi thứ tự. Fake deferred gates giúp kiểm soát **T1 start, T2 second start, T3 second finish, T4 first finish**. Test luôn phát hiện cùng điều kiện, không chỉ may mắn có latency.

### 7.8. Fake quá thông minh cũng nguy hiểm

Nếu fake repository tự bỏ response cũ vì “biết account đã đổi”, ViewModel bị lỗi vẫn có thể xanh. Fake trong mục 7 **cố tình trả response A dù A đã logout** để chứng minh VM **tự bảo vệ**. Fake nên trung thực với contract I/O, không giúp lớp đang được test vượt qua lỗi.

### 7.9. Những ca cần viết dù không có mạng

- Empty list khác `IOException`.
- Response sai account.
- Response sai requestId.
- Duplicate success cùng request.
- Error về sau success mới.
- Account switch hai lần A → B → A (dùng generation, không chỉ account).
- User cancel trước khi response.
- Collector/unsubscribe khi ViewModel cleared.
- Retry after error không “đóng băng” loading.
- Loading không bị callback cũ kết thúc khi request mới còn chạy.

### 7.10. Bẫy A → B → A

~~~text
Initial A/request 1 -> old HTTP request pending.
Switch B/request 2.
Switch A/request 3.
Old A/request 1 returns.
~~~

Nếu chỉ so account, old A có thể được nhận vì account hiện tại lại là A. **Request generation hoặc session generation không được reset sai** khi switch về A trong cùng lifecycle. Nếu tạo ViewModel mới sau account switch, phải bảo vệ cache/repository bằng owner scope/identity mới.

## 8. StateFlow, SharedFlow, Channel và one-off UI effects

### 8.1. State có thể replay; event không nên bị replay vô ý

`StateFlow` phù hợp với:

~~~text
rows = [...]
isRefreshing = false
errorBanner = "OFFLINE"
selectedFilter = "Open"
~~~

Khi Activity/Composable thu thập lại, việc render snapshot hiện tại thường hợp lý. Nhưng một `showSnackbar=true` hoặc `navigateToLogin=true` không phải state bền theo cùng semantics: collector mới có thể **hiển thị hai lần**.

### 8.2. Phân loại state bền và effect một lần

| Thông tin | Nên mô hình hóa | Vì sao |
| --- | --- | --- |
| Danh sách notes | State | UI có thể render lại. |
| Form draft | State/persisted draft | Cần restore sau tái tạo. |
| Loading | State | Thể hiện tiến trình operation. |
| Error banner cố định | State nếu UX muốn tồn tại đến khi dismiss. | Có thể replay hợp lệ. |
| Snackbar “Đã lưu” | One-off effect hoặc acknowledged message. | Không nên tự hiện mỗi lần re-collect. |
| Navigation tới detail | Intent/effect có owner và consumption policy. | Không nhân navigation stack khi rotate. |
| Upload/cấp quyền domain | Repository command/ledger. | Không đặt trong UI-only effects. |

### 8.3. Ví dụ Channel cho UI effects

~~~kotlin
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.receiveAsFlow

sealed interface NotesUiEffect {
    data class ToastMessage(
        val messageKey: String
    ) : NotesUiEffect
    data class OpenDetail(
        val noteId: String
    ) : NotesUiEffect
}

class EffectMailbox {
    private val channel = Channel<NotesUiEffect>(
        capacity = Channel.BUFFERED
    )
    val effects = channel.receiveAsFlow()

    suspend fun send(effect: NotesUiEffect) {
        channel.send(effect)
    }
}
~~~

Đây là **mẫu transport một collector tiêu thụ** chứ không đảm bảo *exactly once on screen*: nếu Activity đã receive event nhưng bị destroy trước khi navigate, effect có thể **mất**. Nếu nhiều collectors cạnh tranh, Channel chia events cho người nhận chứ không broadcast tất cả. Cần **owner/lifecycle + delivery semantics rõ**.

### 8.4. SharedFlow cũng không tự giải quyết replay

`MutableSharedFlow(replay = 0)` có thể không giao effect cho collector chưa active; `replay = 1` có thể giao lại effect khi rotate. Không có config universal “đúng một lần và không bao giờ mất”. Nếu một command quan trọng như **gửi báo cáo**, lưu **durable outbox operation**; nếu chỉ là snackbar, có thể chấp nhận drop khi UI không foreground.

### 8.5. One-off effect cần test trên lifecycle boundary

~~~text
T0: Save succeeds; VM emits "Đã lưu" effect E-17.
T1: UI receives E-17 and shows snackbar.
T2: Activity recreated; new collector subscribes.
Expected: E-17 not displayed twice by accidental replay.
~~~

Nếu màn hình chưa active ở T1, policy có thể chọn **drop**, **queue until foreground**, hoặc **persist message with acknowledgment**. Test chính xác theo chính sách. Không đưa quyết định này vào một `StateFlow<Boolean>` không có event ID.

### 8.6. StateFlow conflation và test emission count

`StateFlow` tập trung vào **current state**; một collector chậm có thể bỏ một số intermediate values. Vì thế:

~~~text
isLoading false -> true -> false (very quickly)
slow collector may only observe false
~~~

Trong unit test transition, assert trực tiếp reducer output sau mỗi event. Trong VM test, giữ fake repository pending để loading tồn tại trong một scheduling turn. Không viết “phải có đúng 3 StateFlow emissions” nếu contract chỉ là **state cuối đúng**.

### 8.7. Công cụ thu thập Flow trong test

- `StateFlow.value` cho snapshot sau khi test scheduler đã chạy.
- `backgroundScope.launch { flow.collect(...) }` cho emissions qua thời gian có controlled scheduling.
- Thư viện **Turbine** (`app.cash.turbine`) có thể dùng `test { awaitItem() }` và assertions cho streams; cần chọn dependency/version phù hợp.
- Dùng `runCurrent`, `advanceTimeBy` hoặc `advanceUntilIdle` có mục đích; không chặn indefinitely khi hot flow không bao giờ hoàn tất.

Turbine/Flow tests **không thay Compose instrumentation**; nó xác nhận emission contract, không xác nhận user có nhìn thấy snackbar trong Activity.

### 8.8. CollectAsStateWithLifecycle và owner scope

Compose `collectAsStateWithLifecycle` giảm việc collect khi lifecycle không active, nhưng:

- Không tự ngăn duplicate effects nếu code tự phát event khi `onResume`.
- Không restore domain cache khi process death.
- Không ngăn user B render account A nếu VM state chưa clear.
- Không làm server-side authorization.

Tạo UI/lifecycle integration test cho **rotate, navigate back, return foreground, multi-window** khi sản phẩm hỗ trợ.

### 8.9. Navigation không nên phụ thuộc vào một event stream không owner

Nếu ViewModel phát `OpenDetail(R-101)` khi scene A active nhưng scene B thu stream toàn cục, route có thể mở ở sai cửa sổ. Nên scope effects theo navigation host/account/scene, đồng thời assert **không có route trùng khi collector reload**.

### 8.10. Khi nào nên dùng event làm state?

Nếu điều hướng là **trạng thái nghiệp vụ có thể restore**, ví dụ flow onboarding có `step=2`, hãy lưu bước hiện tại trong state và để UI render route theo policy. Nếu là **một sự kiện Snackbar “Đã tải”**, không persist nó vô hạn. **Không ép mọi thứ thành Channel**, cũng không ép mọi thứ thành StateFlow.

## 9. Trạng thái lỗi, retry, empty và chính sách hủy

### 9.1. Empty khác Error

~~~text
GET /reports -> HTTP 200, []        => EMPTY
GET /reports -> offline / timeout   => ERROR_RETRYABLE
GET /reports -> 401                 => AUTH_REQUIRED
GET /reports -> 403                 => ACCESS_DENIED
POST /reports -> 409                => CONFLICT
GET /reports -> malformed response  => DATA_ERROR
~~~

Nếu UI hiển thị “Bạn chưa có biên bản nào” khi request thất bại vì mất mạng, user có thể tưởng dữ liệu bị xóa. Test reducer/domain mapping cần **phân biệt kết quả hợp lệ rỗng với không thể xác minh dữ liệu**.

### 9.2. Phân loại lỗi theo trách nhiệm

| Failure | UI state | Effect/khôi phục |
| --- | --- | --- |
| Network offline/timeout | Giữ rows/draft, warning retryable. | Retry khi user yêu cầu hoặc policy có giới hạn. |
| HTTP 401 | Không show protected cache khi session invalid. | Auth flow; pending route TTL nếu phù hợp. |
| HTTP 403/masked 404 | `ACCESS_DENIED`, không lộ title/owner. | Không retry như 5xx; backend policy quyết định. |
| HTTP 409 | `CONFLICT`, giữ edit intent. | Fetch server version, merge/choose resolution. |
| Parse/validation error | `DATA_ERROR`, không render payload sai. | Log category, không log data nhạy cảm. |
| Canceled request | `CANCELLED` hoặc superseded. | Không show lỗi nếu user chủ động đổi màn hình. |
| Stale response | State không đổi. | Không snackbar lỗi/navigate. |
| Storage full | Giữ draft khi có thể, báo không thể lưu. | Không gắn nhãn `SAVED` khi chưa commit disk. |

Không ghi raw exception message chứa URL/PII vào `uiState.error` hoặc analytics. Dùng typed categories rồi ánh xạ thành thông điệp an toàn.

### 9.3. Retry là intent, không tự chứng minh thành công

~~~text
Before: rows=[R-101], error=OFFLINE, refreshing=false.
User taps Retry.
Transition:
  error=null, refreshing=true;
  requestId=old+1, rows remain if policy allows;
  Fetch(currentAccount, requestId) effect.
~~~

Test user bấm Retry hai lần liên tiếp. Nếu policy debounce, chỉ một request; nếu new request, **generation bảo vệ latest**. Không clear error rồi coi “đã phục hồi” trước khi repository trả success.

### 9.4. Retry/backoff dùng fake clock

~~~text
Attempt 1 -> timeout
wait policy delay D1
Attempt 2 -> 503
wait policy delay D2
Attempt 3 -> success
~~~

Test **số lần gọi, delay policy, cancellation khi logout, max attempts** bằng scheduler. Không dùng retry vô hạn gây hao pin, tạo request khi app background và làm test không bao giờ idle.

### 9.5. Retry không dùng token/account cũ

~~~text
T0 user-A starts Refresh, requestId 11.
T1 network fails, retry scheduled.
T2 user-A logs out, user-B logs in.
T3 scheduled retry wakes.
Expected:
  no GET under A job continues into B UI;
  retry canceled or owner-scoped;
  current B operation independent.
~~~

Đừng chỉ kiểm tra account ở lúc schedule rồi bỏ qua lúc job chạy; account có thể đổi trong delay. Với durable worker, lưu owner/correlation và recheck session generation.

### 9.6. Test optimistic title edit

Khi user sửa “Kiểm tra trạm” thành “Kiểm tra trạm số 1”:

1. UI hiển thị title optimistic đúng.
2. Repository nhận **một command** với reportId, baseVersion và operationId.
3. Server ACK/version đúng → `SAVED`.
4. Offline → `PENDING_SYNC`, không giả server đã nhận.
5. Conflict 409 → `CONFLICT`, giữ bản nháp và server version.
6. Server 403 → không silent overwrite/approve.
7. B active trước ACK A → không render title A sang B.

**Optimistic UI là hiển thị trước, không phải cấp quyền**. Backend vẫn phải authorize write và kiểm tra version.

### 9.7. Fetch và mutation không cùng retry policy

Fetch có thể retry an toàn hơn nếu API phù hợp; mutation POST có thể **đã commit** dù client mất phản hồi. Retry mutation cần **idempotency key hoặc conditional version** để tránh tạo hai báo cáo. ViewModel test assert không gửi command mới chỉ vì user quay lại foreground khi ledger đang pending.

### 9.8. Chính sách stale data

~~~text
State after timeout:
  isRefreshing=false
  rows=lastKnownRows (if allowed)
  error=NETWORK_UNAVAILABLE
  retryActionEnabled=true
~~~

Nếu app cần strict freshness hoặc xử lý dữ liệu cực kỳ nhạy cảm, có thể **ẩn stale rows**. Đó là product/security policy riêng, phải viết invariant/test tương ứng.

### 9.9. Form validation

Test blank/whitespace-only, emoji/Unicode combining characters, giới hạn ký tự **và byte**, validation không xóa draft, double submit, server validation. Client regex không thay server authorization và sanitization.

### 9.10. Test giúp định vị đúng lớp

ViewModel map IOException thành NETWORK_UNAVAILABLE nhưng HTTP client không xử lý 403 → sửa repository error mapping. Repository trả ACCESS_DENIED nhưng UI vẫn show rows A → sửa state holder guard. **Fake không được làm mất lỗi của lớp đang cần kiểm thử**.

## 10. Offline-first, nháp và outbox: state nào phải tồn tại bền?

### 10.1. Ephemeral và durable không giống nhau

~~~text
Ephemeral UI:
  isRefreshing, transient error, selectedTab,
  snackbar/navigation presentation intent.

Durable domain:
  draft content, owner/tenant, local revision, outbox operation,
  server version, sync receipt, attachment staging.
~~~

Không lưu draft chỉ trong `MutableStateFlow` rồi mong còn sau process death; cũng không lưu mỗi snackbar như domain transaction. State holder **phản ánh** durable records từ repository, không tự là database.

### 10.2. Offline edit có nhiều trạng thái

~~~text
EDITING
  -> LOCAL_SAVE_PENDING
  -> LOCAL_SAVED | LOCAL_FAILED
  -> OUTBOX_PENDING
  -> UPLOADING
  -> SERVER_ACKED | CONFLICT | ACCESS_DENIED | RETRYABLE
~~~

`LOCAL_SAVED` chỉ chứng minh nháp đã lưu trên máy, **không bằng** `SERVER_ACKED`. UI nên nói “Đã lưu trên thiết bị, chờ đồng bộ” khi thực tế như vậy.

### 10.3. Test local commit rồi tái tạo

~~~text
Before: user-A draft D-17, localRevision=4.
Action: edit title, Room commits localRevision=5.
Expected:
  UI shows LOCAL_SAVED / PENDING_SYNC.
  After Activity recreation, revision 5 is restored.
  Outbox has exactly OP-17, owner user-A.
~~~

Reducer test chứng minh nhãn state theo event, **Room integration test** mới chứng minh transaction thật, persistence/migration và query owner scope.

### 10.4. Server ACK mất không tạo bản ghi đôi

~~~text
T0 outbox OP-17 sent.
T1 server commits report revision 6.
T2 network drops response, app sees timeout.
T3 background retry sends OP-17 again.
Expected:
  backend returns committed revision 6 idempotently;
  no second report/attachment;
  state eventually SERVER_ACKED.
~~~

Không sinh operationId mới mỗi retry. Nếu API chưa có idempotency, phải thiết kế conditional request/reconciliation riêng và test double-effect risk.

### 10.5. Optimistic rollback không chỉ trả giá trị cũ

~~~text
E1: title A -> B, operation 1 pending.
E2: title B -> C, operation 2 pending.
Server reports conflict for operation 1.
~~~

Rollback ngay về A sẽ làm mất edit C. Cần **operation generation/version và merge policy**. Test failure của op1 không được ghi đè edit mới của op2.

### 10.6. Owner scope của cache và outbox

- Mỗi row/draft/outbox phải có account/tenant scope theo schema.
- Query user-B không trả data user-A.
- Logout/switch account ẩn UI A trước khi load B.
- Outbox A không được upload bằng session B.
- Offline read policy cần encryption, scope, expiry và revocation tradeoff.
- Tokens không được nằm trong SavedState/NavigationArgs.

**Fake repository không chứng minh Room `WHERE ownerId = ...` đúng**; cần integration tests với A và B cùng có rows, cùng tên report nhưng khác owner.

### 10.7. Background job không là navigation event

Android WorkManager hoặc iOS background URLSession/BGTask có thể hoàn thành khi app không foreground. Job cập nhật **repository durable state**, UI quan sát khi active; không tự navigate hoặc show snackbar mỗi lần retry.

### 10.8. Revocation khi offline

Khi chưa có mạng, app có thể không biết quyền server vừa bị thu hồi. Test chính sách xem cache cũ, server authorize lại khi reconnect, 403 xử lý pending edit, và không coi local commit là server sync. **Cache có data không đồng nghĩa quyền hiện tại còn hiệu lực**.

### 10.9. Lỗi storage cần integration test

Test storage full, transaction rollback, corrupted record, migration, process death sau file write trước DB receipt, orphan outbox, reinstall so với recreation, data protection khi device locked. Fake `save()=true` không chứng minh durability.

### 10.10. Giữ state holder mỏng

ViewModel giữ current draft ID, editing interaction/sync status, repository giữ durable transaction/ledger. Không tạo hai nguồn sự thật về pending uploads. Khi repository phát bản ghi mới, ViewModel hợp nhất với edit chưa commit theo version/policy.

## 11. Android SavedStateHandle, vòng đời và process recreation

### 11.1. Configuration change khác process death

| Trường hợp | Android ViewModel | Dữ liệu cần chú ý |
| --- | --- | --- |
| Composable recomposition | Instance không tự tạo lại nếu owner đúng. | StateFlow và effects consumption. |
| Activity rotate/configuration change | ViewModel thường được giữ bởi owner. | Không nhân request/effect, UI re-collect snapshot. |
| Nav destination bị pop/cleared | Scoped ViewModel có thể bị clear. | `viewModelScope` cancellation, pending jobs. |
| OS-managed process death | ViewModel và in-memory state mất. | SavedStateHandle, Room/durable state, revalidation. |
| User force-stop/clear app data | Khác OS-managed kill. | Trigger delivery và local data khác nhau. |

**`ActivityScenario.recreate()` không phải process death test**. Rotation chỉ chứng minh UI recreation theo cơ chế đó.

### 11.2. SavedStateHandle lưu state nhỏ

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import kotlinx.coroutines.flow.StateFlow

class NotesFilterHolder(
    private val saved: SavedStateHandle
) {
    val filter: StateFlow<String> =
        saved.getStateFlow("filter", "ALL")

    fun selectFilter(value: String) {
        require(value in setOf("ALL", "OPEN", "DONE"))
        saved["filter"] = value
    }
}
~~~

Đây là state holder nhỏ minh họa filter có thể restore khi `SavedStateHandle` thực sự được framework tạo và lưu. Không đặt full list, file bytes, token hoặc large Parcelable vào handle.

### 11.3. Unit test SavedStateHandle

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import org.junit.Assert.assertEquals
import org.junit.Test

class NotesFilterHolderTest {
    @Test
    fun initialFilterAndSelectionAreObservable() {
        val handle = SavedStateHandle(
            mapOf("filter" to "OPEN")
        )
        val holder = NotesFilterHolder(handle)
        assertEquals("OPEN", holder.filter.value)

        holder.selectFilter("DONE")
        assertEquals("DONE", holder.filter.value)
        assertEquals("DONE", handle.get<String>("filter"))
    }
}
~~~

Unit test này kiểm tra **đọc/ghi handle trong bộ nhớ**, chưa chứng minh Android OS serialize, giới hạn Bundle size, navigation owner hay restore sau process death. Cần integration/instrumentation tests.

### 11.4. Filter và request identity

Nếu filter thay đổi `ALL → OPEN` khi request ALL còn chờ, request identity cần bao gồm **query key** hoặc tăng generation:

~~~text
QueryKey = (accountId, filter, sort, searchText)
RequestIdentity = (queryKey, requestGeneration)
~~~

Test response filter cũ không ghi đè danh sách filter mới. Với nhiều query song song, có thể dùng cache per query key thay vì một global generation, tùy UX.

### 11.5. onResume không tự gây fetch loop

Anti-pattern:

~~~text
Activity.onResume:
  vm.dispatch(RefreshTapped)
~~~

Đi qua notification shade/permission dialog có thể resume nhiều lần. Thiết kế staleness/refresh policy và test: cold start cần fetch nếu data thiếu; resume nhanh khi còn fresh không nhân request; resume sau TTL refresh bounded; đổi account bắt buộc clear và revalidate. **Một app có thể cố ý refresh mọi resume**, nhưng cần cancellation/debounce và test theo policy đó.

### 11.6. `viewModelScope` khi ViewModel bị clear

Test:

- Không còn UI effects gửi vào navigation host đã destroy.
- Pending read result không cập nhật ViewModel không còn owner.
- Durable outbox save không bị mất khi UI owner clear.
- Subscriber/callback được unregister hoặc scope cancel.
- Memory leak không sinh do giữ Activity/Context/NavController sai lifetime.

ViewModel-scoped coroutines **không thích hợp để bảo đảm công việc phải tiếp tục qua OS process death**; dùng durable repository/WorkManager hoặc platform background APIs theo use case.

### 11.7. Thiết kế test lifecycle Android

~~~text
1. Open NotesScreen account A.
2. Trigger refresh, hold controlled repository response.
3. Recreate Activity (configuration change).
4. Assert ViewModel owner/collectors do not duplicate work.
5. Release response; assert one authorized state and navigation.
6. Separately test process death + durable storage restore.
~~~

Ghi Android API level, cách tái tạo, ActivityScenario state, process-kill method, restored saved state. Không ghi “process death PASS” nếu chỉ rotate/recreate.

### 11.8. Navigation arguments chỉ mang định danh

Nếu route nhận reportId qua Nav arguments/deep link, ViewModel fetch/authorize theo current account. Không đưa full Report/credentials vào SavedStateHandle. Test invalid ID, unauthorized ID, deleted report, restored route sau logout và backend 403.

### 11.9. Memory leak và scope

ViewModel giữ Activity/NavController hoặc UI callback lâu hơn lifecycle có thể leak. Unit tests khó chứng minh leak; dùng device/instrumentation, heap analysis/LeakCanary khi phù hợp. Inject repository/application-scoped services, không giữ view reference trực tiếp trong long-lived state holder.

### 11.10. Giới hạn của chứng cứ

`NotesFilterHolderTest` PASS nghĩa là holder đọc/ghi handle đúng theo fixture. Nó không chứng minh framework đã serialize state hay background work chạy được sau app bị kill. Đó là **bài test khác, trên tầng khác**.

## 12. iOS/SwiftUI: ViewModel, ObservableObject và pure reducer

### 12.1. SwiftUI có thể dùng nhiều cơ chế observation

iOS có các cách quản lý state khác nhau:

- **`ObservableObject` + `@Published`** với Combine, thường dùng `@StateObject` khi view sở hữu lifetime và `@ObservedObject` khi được inject.
- **`@Observable`** từ Observation framework (cần deployment target/toolchain phù hợp), quản lý observable state theo cách mới.
- **Pure value state + reducer** trong state holder, dễ kiểm thử mà không phụ thuộc SwiftUI runtime.

Không ép API của `@Observable` lên code iOS cũ nếu deployment target không hỗ trợ. **Nguyên tắc kiểm thử giống nhau**: dependency injection, actor isolation, observable state, async results và owner scope.

### 12.2. Swift value models

~~~swift
import Foundation

struct NoteItem: Equatable, Sendable {
    let id: String
    let title: String
}

struct NotesViewState: Equatable, Sendable {
    let accountId: String
    var rows: [NoteItem] = []
    var isRefreshing = false
    var requestID = 0
    var error: String? = nil
}

enum NotesAction: Sendable {
    case refreshTapped
    case accountSwitched(String)
    case loaded(
        accountId: String,
        requestID: Int,
        rows: [NoteItem]
    )
    case failed(
        accountId: String,
        requestID: Int,
        category: String
    )
}

enum NotesCommand: Equatable, Sendable {
    case fetch(accountId: String, requestID: Int)
}

struct NotesStep: Sendable {
    let state: NotesViewState
    let commands: [NotesCommand]
}
~~~

Các value types sử dụng **immutable note items** và state copy, phù hợp pure reducer. `requestID` là int tăng theo mỗi refresh/account switch; production có thể dùng opaque generation/UUID nếu cần lifetime lâu hoặc nhiều contexts.

### 12.3. Swift reducer tất định

~~~swift
func reduceNotes(
    state: NotesViewState,
    action: NotesAction
) -> NotesStep {
    var next = state

    switch action {
    case .refreshTapped:
        next.requestID += 1
        next.isRefreshing = true
        next.error = nil
        return NotesStep(
            state: next,
            commands: [
                .fetch(
                    accountId: state.accountId,
                    requestID: next.requestID
                )
            ]
        )

    case .accountSwitched(let newAccount):
        next = NotesViewState(
            accountId: newAccount,
            rows: [],
            isRefreshing: true,
            requestID: state.requestID + 1,
            error: nil
        )
        return NotesStep(
            state: next,
            commands: [
                .fetch(
                    accountId: newAccount,
                    requestID: next.requestID
                )
            ]
        )

    case .loaded(let accountId, let requestID, let rows):
        guard accountId == state.accountId,
              requestID == state.requestID else {
            return NotesStep(state: state, commands: [])
        }
        next.rows = rows
        next.isRefreshing = false
        next.error = nil
        return NotesStep(state: next, commands: [])

    case .failed(let accountId, let requestID, let category):
        guard accountId == state.accountId,
              requestID == state.requestID else {
            return NotesStep(state: state, commands: [])
        }
        next.isRefreshing = false
        next.error = category
        return NotesStep(state: next, commands: [])
    }
}
~~~

Hàm này **không dùng `Date()`, UserDefaults, URLSession hoặc SwiftUI**, nên có thể XCTest thuần. Như Kotlin, response sai account/requestID được bỏ nguyên state, AccountSwitched xóa rows cũ trước khi Fetch B trả về.

### 12.4. SwiftUI reducer không cần biết View

`reduceNotes` không import SwiftUI, không gọi `NavigationPath.append` hoặc `Task`. Đây là **điểm tách logic** để chạy tests nhanh. ViewModel/state holder là nơi nhận action, áp reducer và execute `NotesCommand`.

### 12.5. Swift actor isolation

Khi ViewModel công bố state cho SwiftUI, thông thường nên đặt lớp ở **`@MainActor`** để bảo vệ UI-facing mutations. Repository/network có thể sử dụng async/actor phù hợp, không làm blocking I/O trên MainActor:

~~~text
MainActor view model:
  receives event, computes new state
  starts asynchronous repository request
  awaits I/O without blocking main thread
  resumes on MainActor to inspect generation and commit
~~~

**`@MainActor` không tự ngăn response sai thứ tự**; nó chỉ serialize actor-isolated mutations. Vẫn cần account/request identity guards.

### 12.6. SwiftUI view ownership

Ví dụ khi owner tạo ViewModel:

~~~swift
import SwiftUI

struct NotesScene: View {
    @StateObject private var store: NotesStore

    init(repository: any NotesLoading, accountId: String) {
        _store = StateObject(
            wrappedValue: NotesStore(
                accountId: accountId,
                repository: repository
            )
        )
    }

    var body: some View {
        VStack {
            Text(store.state.accountId)
            Button("Tải lại") {
                store.send(.refreshTapped)
            }
        }
    }
}
~~~

`NotesStore` và `NotesLoading` được trình bày ở mục 13. Đoạn SwiftUI minh họa lifetime với `@StateObject` và action; **chưa build/test**, và initializer actor isolation cần được tổ chức phù hợp SwiftUI/Swift concurrency version. Nếu accountId thay đổi mà view identity vẫn không đổi, `@StateObject` **không tự tái khởi tạo**; phải dispatch AccountSwitched hoặc key view identity theo account đúng policy.

### 12.7. Vì sao không new ObservableObject mỗi `body`?

Nếu tạo `NotesStore(...)` trực tiếp mỗi lần SwiftUI `body` render, store/Task có thể bị nhân, state mất, callbacks cũ vẫn chạy. Test view lifecycle nên xác minh **một owner đúng cho một scene/account session**, tương tự ViewModelStoreOwner của Android.

### 12.8. Multi-scene không chia NavigationPath tùy tiện

iPad có hai SwiftUI scenes. Một singleton `NotesStore` có thể vô tình phát navigation effect sang scene sai. Tách **domain data shared** (repository) khỏi **ephemeral navigation/selection per scene**. Test S1/S2 khi một scene nhận deep link, đổi account, hoặc suspend/resume mà không phá draft của scene kia.

### 12.9. Swift value semantics cũng cần test

Swift `struct` thường value-semantic, nhưng nếu chứa reference objects/mutable shared storage thì **copy state không bảo đảm deep isolation**. Test nguyên state cũ không đổi sau reducer, và test late asynchronous callbacks không mutate records thuộc owner khác.

### 12.10. Phân biệt test code với app code

Mọi snippet Swift ở mục 12 minh họa cơ chế **StoreKit-free, SDK UI state**; không phải một project build hoàn chỉnh. Khi triển khai thật, phải đối chiếu `@MainActor`, Swift concurrency strict checking, SwiftUI `@StateObject` initializer và iOS deployment target.

## 13. Swift XCTest: kiểm thử reducer và observable state holder

### 13.1. Reducer tests không cần simulator

~~~swift
import XCTest

final class NotesReducerTests: XCTestCase {
    func testRefreshKeepsRowsAndEmitsFetch() {
        let old = NotesViewState(
            accountId: "A",
            rows: [NoteItem(id: "R-101", title: "Cũ")],
            isRefreshing: false,
            requestID: 4,
            error: nil
        )
        let step = reduceNotes(
            state: old,
            action: .refreshTapped
        )
        XCTAssertEqual(step.state.accountId, "A")
        XCTAssertEqual(step.state.rows, old.rows)
        XCTAssertTrue(step.state.isRefreshing)
        XCTAssertEqual(step.state.requestID, 5)
        XCTAssertEqual(
            step.commands,
            [.fetch(accountId: "A", requestID: 5)]
        )
        XCTAssertFalse(old.isRefreshing)
    }

    func testLateAResultIgnoredAfterSwitchToB() {
        let old = NotesViewState(
            accountId: "A",
            rows: [NoteItem(id: "R-101", title: "Của A")],
            isRefreshing: true,
            requestID: 5
        )
        let switched = reduceNotes(
            state: old,
            action: .accountSwitched("B")
        )
        XCTAssertEqual(switched.state.accountId, "B")
        XCTAssertTrue(switched.state.rows.isEmpty)
        XCTAssertEqual(switched.state.requestID, 6)

        let late = reduceNotes(
            state: switched.state,
            action: .loaded(
                accountId: "A",
                requestID: 5,
                rows: [NoteItem(id: "R-101", title: "Không lộ")]
            )
        )
        XCTAssertEqual(late.state, switched.state)
        XCTAssertTrue(late.commands.isEmpty)
    }
}
~~~

Những tests này không khởi tạo SwiftUI/URLSession, nên có thể chạy nhanh dưới XCTest target phù hợp. Nhưng đây là **mẫu chưa chạy**; không ghi PASS trước khi có test run thật.

### 13.2. Repository protocol hỗ trợ actor-safe async

~~~swift
import Foundation

protocol NotesLoading: Sendable {
    func load(accountId: String) async throws -> [NoteItem]
}

struct EmptyNotesLoader: NotesLoading {
    func load(accountId: String) async throws -> [NoteItem] {
        []
    }
}
~~~

`Sendable` cho biết dependency phù hợp khi truyền qua concurrency boundaries theo Swift compiler/checking. Một repository thật dùng URLSession/SwiftData/actor cần tự bảo đảm actor isolation; **không gắn `@unchecked Sendable` tùy tiện để tắt cảnh báo**.

### 13.3. Swift state holder giữ mutations trên MainActor

~~~swift
import Combine
import Foundation

@MainActor
final class NotesStore: ObservableObject {
    @Published private(set) var state: NotesViewState
    private let repository: any NotesLoading

    init(
        accountId: String,
        repository: any NotesLoading
    ) {
        self.state = NotesViewState(accountId: accountId)
        self.repository = repository
    }

    func send(_ action: NotesAction) {
        let step = reduceNotes(state: state, action: action)
        state = step.state
        for command in step.commands {
            switch command {
            case .fetch(let owner, let requestID):
                Task { [weak self] in
                    guard let self else { return }
                    do {
                        let rows = try await repository.load(
                            accountId: owner
                        )
                        self.send(
                            .loaded(
                                accountId: owner,
                                requestID: requestID,
                                rows: rows
                            )
                        )
                    } catch is CancellationError {
                        return
                    } catch {
                        self.send(
                            .failed(
                                accountId: owner,
                                requestID: requestID,
                                category: "LOAD_FAILED"
                            )
                        )
                    }
                }
            }
        }
    }
}
~~~

Code minh họa cả đường state và command interpreter, nhưng **chưa có explicit task cancellation, error taxonomy, session credential binding, resource lifetime**. Một Task có thể giữ `self` trong khi đang await; để hỗ trợ view disposal/cancel cần lưu và quản lý task handles hoặc dùng owner-scoped cancellation. Với nhiều simultaneous requests, reducer vẫn bảo vệ bằng requestID/owner.

### 13.4. Vì sao `@MainActor` chưa đủ chống race?

~~~text
MainActor receives Refresh A/request 7.
Async Task awaits URLSession fetch.
MainActor receives Refresh A/request 8.
Async Task 8 finishes first; commits rows latest.
Async Task 7 finishes later.
~~~

MainActor serialize state updates nhưng **không bảo đảm completion order**. `reduceNotes` phải reject `loaded(A,7,...)` khi state current requestID=8.

### 13.5. Controllable Swift fake actor

~~~swift
import Foundation

actor GateNotesLoader: NotesLoading {
    private var pending:
        [String: CheckedContinuation<[NoteItem], Error>] = [:]

    private var waiters:
        [String: [CheckedContinuation<Void, Never>]] = [:]

    func load(accountId: String) async throws -> [NoteItem] {
        try await withCheckedThrowingContinuation { continuation in
            pending[accountId] = continuation
            let listeners = waiters.removeValue(
                forKey: accountId
            ) ?? []
            listeners.forEach { $0.resume() }
        }
    }

    func awaitRequest(accountId: String) async {
        if pending[accountId] != nil { return }
        await withCheckedContinuation { continuation in
            waiters[accountId, default: []].append(continuation)
        }
    }

    func complete(
        accountId: String,
        rows: [NoteItem]
    ) {
        pending.removeValue(
            forKey: accountId
        )?.resume(returning: rows)
    }
}
~~~

**Đây là fake tối giản cho một request pending mỗi account**, không đúng nếu có hai requests cùng A (sẽ overwrite continuation). Để test refresh race cùng account, **key gates theo request identity** và assert mỗi continuation được resume đúng một lần; cần có cleanup/cancel cho pending continuations khi kết thúc test. Test A→B có một request mỗi owner thì fake đủ mô tả.

### 13.6. XCTest async với fake gate: kịch bản

~~~text
Given NotesStore(account A), GateNotesLoader.
send refreshTapped.
await fake.awaitRequest(A).
assert store.state.isRefreshing == true.
send accountSwitched(B).
await fake.awaitRequest(B).
assert store.state.accountId == B, rows empty.
fake.complete(A,[R-101]).
await published-state acknowledgement that A completion was processed.
assert B rows still empty.
fake.complete(B,[R-202]).
await observation of store.state containing R-202.
assert B rows only.
~~~

Để biến pseudocode thành XCTest có assertion cuối deterministically, dùng **`XCTestExpectation`/await `fulfillment(of:timeout:)`** gắn vào `$state` publisher hoặc test actor callback; **không chỉ `await Task.yield()` một lần** rồi hy vọng task đã thực thi. Nếu Swift 6 strict concurrency cảnh báo khi `XCTestCase` và `@MainActor` tương tác, đặt isolation ở test method/helper phù hợp SDK; không tắt warning bằng `@unchecked Sendable` thiếu căn cứ.

### 13.7. Test một MainActor state sequence

Quan sát được:

~~~text
state0 = A, idle.
state1 = A, refreshing=true (after send).
state2 = B, rows=[], refreshing=true (after switch).
state3 = B, rows=[] (after stale A callback).
state4 = B, rows=[R-202], refreshing=false.
~~~

Trong `@Published`, subscriber có thể nhận update gần nhau; test pure reducer cho từng transition, còn observable test chỉ assert **những state lộ ra có thể gây rủi ro** (ví dụ không có A rows sau B switch). Không viết expectation quá yếu chỉ chờ state4 rồi bỏ qua state3 leak.

### 13.8. Tại sao không dùng `sleep(1)`?

Swift `Task.sleep` trong test có thể làm test flaky trên CI và không cho kiểm soát thứ tự. Dùng actor continuation/expectation để release có chủ đích và quan sát behavior; nếu code có retry timer, inject **Clock** hoặc scheduling abstraction phù hợp Swift version.

### 13.9. Lỗi async khi UI owner biến mất

Nếu `NotesStore` bị giải phóng trong lúc repository còn chạy, task phải tránh gửi navigation/notifications tới scene cũ; đồng thời durable save cần một owner khác chịu trách nhiệm nếu phải tiếp tục qua app suspend. Test **scene dismissed, task canceled, callback delivered later**. SwiftUI view disposal và reference lifetime không được suy từ pure reducer tests.

### 13.10. Phạm vi kết luận XCTest

Pure reducer XCTest PASS → Swift transition đúng với fixtures. State holder XCTest PASS → async owner state/observable sequencing đúng với fake. **Chỉ real URLSession/database/scene tests** mới chứng minh tích hợp iOS khi background, nhiều scenes, protected data hoặc network bị ngắt.

## 14. iOS lifecycle, navigation và concurrency edge cases

### 14.1. `@MainActor` là an toàn về luồng, không là quyền nghiệp vụ

MainActor ngăn nhiều data races ở state UI; nó **không** xác minh actor/tenant/backend permissions. Một `state.accountId="A"` từ URL không có giá trị làm credential. Khi user B được active, repository phải sử dụng đúng authenticated session và backend phải authorize resource.

### 14.2. SwiftUI scene phase và refresh policy

`scenePhase` có thể thay đổi active/inactive/background, nhưng nếu mỗi lần active đều `Task { reload() }` không có policy, app dễ tạo request trùng:

~~~text
App active -> refresh A/request 5.
System permission sheet -> inactive.
Return active -> refresh A/request 6.
Old A/5 returns later -> must be ignored.
~~~

Có thể chọn **refresh when stale**, **refresh on every active with cancellation**, hoặc **explicit user refresh**. Test đúng policy thay vì giả “mọi resume là bug”.

### 14.3. Task cancellation và resource owner

Một Swift `Task` được tạo trong `View.task` có cancellation semantics theo view lifecycle, trong khi Task tạo/giữ bởi model có ownership khác. Test phải xác định:

- Ai tạo Task?
- Ai hủy khi view/scene mất?
- Nếu canceled, loading về state nào?
- Nếu request HTTP đã commit, ai nhận receipt?
- Khi app reopened, domain jobs được reconcile ra sao?

**Cancellation không phải rollback của backend mutation**.

### 14.4. SwiftUI view identity và state recreation

`@StateObject` giữ instance qua view updates theo identity, không luôn tự đổi khi input accountId trong init đổi. Nếu A→B mà view identity giữ nguyên, test cần assert `AccountSwitched(B)` được gửi hoặc owner được tái tạo có chủ ý; không để state A hiển thị dưới B.

### 14.5. Nhiều windows/scenes

~~~text
Scene S1: editing report R-101 (A).
Scene S2: viewing list of A.
User opens an external route in S2.
Expected:
  S1 draft preserved;
  S2 navigation changes as intended;
  shared repository owner A remains coherent;
  no global snackbar/navigation forced into S1.
~~~

Đối với multi-scene, tách **global domain cache** khỏi **per-scene ephemeral selection/navigation**. Nếu account thay đổi toàn app, policy phải xử lý cả hai scenes và không làm lộ rows cũ.

### 14.6. Restoration không là giữ nguyên memory

iOS có scene/session restoration mechanisms, app lifecycle và process termination khác Android. Không hứa ViewModel/ObservableObject sống sau process death; chỉ **persisted storage và scene restoration metadata** còn theo OS/product policy. Test relaunch đúng OS path và re-fetch/authorize resource.

### 14.7. Store-and-forward background work

Background URLSession/BGTask có thể cập nhật repository/outbox sau khi app bị suspend. Một callback đó không nên tự thay NavigationPath, mà update durable state. Khi scene active, state holder quan sát repository và hiển thị sync status thích hợp.

### 14.8. Strict concurrency và `Sendable`

Swift 6 strict concurrency giúp phát hiện mutable state băng qua actor isolation. Không sửa warning bằng cách tắt toàn bộ checking; thiết kế immutable value snapshots, actors cho shared mutable caches, `@MainActor` cho UI publishing, và `Sendable` đúng. Unit tests cũng nên bật compiler settings tương tự app production nếu có thể.

### 14.9. Fake actors không nên giấu lỗi race

Nếu fake load luôn trả synchronously trước AccountSwitched, không kiểm tra được delayed callback. Dùng gated actor, release A sau B, và quan sát states; kết quả không phụ thuộc timing ngẫu nhiên.

### 14.10. Tiêu chí iOS integration PASS

Chỉ kết luận đầy đủ khi có **XCTest reducer, async state holder tests, SwiftUI/XCUITest lifecycle/render, URLSession/storage integration và backend A/B authorization** trong phạm vi sản phẩm. Một `@MainActor` annotation không là bằng chứng tất cả các tầng đó đã đúng.

## 15. Flutter, React Native và Kotlin Multiplatform: cùng nguyên tắc, khác runtime

### 15.1. Vì sao phải đối chiếu đa nền tảng?

Khi chọn Flutter, React Native hoặc Kotlin Multiplatform (KMP), bài toán state không biến mất: vẫn có events, async I/O, stale response, user ownership, lifecycle và durable data. Công cụ assertion/scheduler khác nhau, nhưng **invariants và test fixture có thể dùng chung**.

### 15.2. Bảng đối chiếu

| Khái niệm | Android | iOS | Flutter | React Native | KMP |
| --- | --- | --- | --- | --- | --- |
| State holder | ViewModel/StateFlow | ObservableObject/@Observable | ChangeNotifier/Riverpod/Bloc | useReducer/Redux/Zustand | Shared store/reducer |
| Pure reducer | Kotlin | Swift | Dart | JS/TS | Kotlin common code |
| Async tests | runTest/TestDispatcher | XCTest/actor fake | flutter_test/fake async | Jest timers/Promise gate | Coroutines + platform tests |
| UI lifecycle | Compose/Activity | SwiftUI/Scene | Widget/provider lifecycle | Component/effect lifecycle | Android/iOS riêng |
| Durable data | Room/WorkManager | SwiftData/BGTask | Plugin/native storage | Native modules | Platform adapters |

**Không có framework nào tự bảo đảm tránh race/account leakage** chỉ vì cách đặt tên state store.

### 15.3. Flutter ChangeNotifier

~~~dart
class NotesModel extends ChangeNotifier {
  List<String> rows = [];
  bool isRefreshing = false;

  void setRows(List<String> nextRows) {
    rows = List.unmodifiable(nextRows);
    isRefreshing = false;
    notifyListeners();
  }
}
~~~

Đây là skeleton, còn thiếu owner/request generation. Nếu `setRows` nhận response cũ nó vẫn ghi sai; test bằng fake repository, widget pumping và assert **latest request wins, account-scoped data, no duplicate effect**. Không suy widget test là Android/iOS process death test.

### 15.4. Bloc/Riverpod

Khi dùng Bloc/Cubit hoặc Riverpod:

- Provider/Bloc scope phải gắn đúng route/account.
- Refresh policy có debounce/cancel/last-intent-wins rõ.
- State immutable/equality đúng với nested collections.
- Fake repository trả lỗi/success sai thứ tự.
- Dispose/hot-reload/rebuild không tạo duplicate jobs.
- One-off navigation/snackbar không phát lặp sau widget recreation.

### 15.5. React Native useReducer

~~~tsx
type State = { owner: string; loading: boolean; rows: string[] };
type Event =
  | { type: "refresh" }
  | { type: "owner"; nextOwner: string };

function reducer(state: State, event: Event): State {
  switch (event.type) {
    case "refresh":
      return { ...state, loading: true };
    case "owner":
      return { owner: event.nextOwner, loading: false, rows: [] };
  }
}
~~~

Chưa đủ để load dữ liệu/tránh stale response; cần request generation/effect interpreter và tests late Promise completions. React `useEffect` cleanup/abort khi dependencies đổi rất quan trọng; một số development modes re-run effects, không dùng dev call count thay business idempotency.

### 15.6. KMP shared reducer và platform tests

~~~text
commonTest:
  transitions, account/request generation, fake clock,
  owner invariants and error policy.

Android-specific:
  ViewModelScope, Room, Compose lifecycle, WorkManager.

iOS-specific:
  MainActor, SwiftUI scenes, Keychain/SwiftData,
  background callbacks and navigation.
~~~

**Shared Kotlin tests PASS không chứng minh Swift UI bridge hoặc Android/iOS lifecycle**, cần nền tảng test riêng.

### 15.7. Dùng cùng fixture nhưng báo kết luận riêng

| Fixture | Android | iOS | Đa nền tảng |
| --- | --- | --- | --- |
| Refresh A/request5 | Reducer + runTest | Reducer + XCTest | Shared reducer/widget test |
| A→B, callback A muộn | ViewModel StateFlow | MainActor state store | Bloc/provider/hook tests |
| Offline/503 | Fake repo + Room | Fake URLSession/storage | Native bridge integration |
| Navigation replay | Channel/Compose | SwiftUI NavigationStack/scene | Router lifecycle |
| Process death | Android OS testing | iOS relaunch/scene restore | Test từng platform |

### 15.8. Điều nên dùng chung

Chia sẻ **invariants, event contracts, case IDs, error taxonomy và expected domain output**. Không ép Android SavedStateHandle và iOS scene restoration có y hệt API/timing, hoặc dùng Flutter/RN generic test để khẳng định OS permissions hoạt động.

### 15.9. Khi nào reducer thuần đáng giá?

Với offline, optimistic edits, retry, account switch và async results, reducer giúp test nhanh. Một form nhỏ chỉ có vài state có thể không cần cả Redux/Bloc framework. **Mục tiêu là logic rõ và testable**, không tối đa layers.

### 15.10. Tên pattern không thay trách nhiệm

`ViewModel`, `Store`, `Cubit`, `Controller` hay `StateHolder` chỉ là tên. Cần trả lời **input nào, state sau ra sao, effect nào, owner nào, response cũ bị bỏ chưa, data đã persist chưa, backend có authorize không**.

## 16. Kiểm thử nâng cao: model-based, property-based và mutation testing

### 16.1. Transition table là đặc tả thực thi

Một reducer với 10 event và 6 nhóm trạng thái có nhiều tổ hợp. Parameterized tests cho:

~~~text
Given A/request5/loading:
  LoadSucceeded(A,5) -> commit.
  LoadSucceeded(A,4) -> ignore.
  LoadSucceeded(B,5) -> ignore.
  LoadFailed(A,5) -> error.
  AccountSwitched(B) -> clear + fetch B.
~~~

Đừng chỉ test happy path. **B active mà rows thuộc A** phải được ngăn bằng model/guards và tests.

### 16.2. Model-based testing

Tạo model tham chiếu thuần:

~~~text
State = (owner, generation, rows, refreshing, error)
Commands = Refresh | SwitchAccount | ReleaseResponse
Invariant = no A rows when owner B
~~~

Sinh chuỗi có seed cố định:

~~~text
Refresh A
Refresh A
Switch B
Release old A
Switch A
Release newer A
~~~

So sánh ViewModel với reference model. Nếu test fail, lưu **seed và chuỗi tối thiểu** để tái hiện; không dùng randomness không seed rồi không tìm được CI failure.

### 16.3. Property-based invariants

- Với mọi response `requestId != current`, state không đổi.
- Với mọi response `accountId != current`, state không đổi.
- Refresh không tự thay owner/rows.
- AccountSwitch xóa rows A trước Fetch B hoàn tất.
- Error của request cũ không kết thúc loading của request mới.
- Duplicate domain ACK không nhân side effect khi operation ID trùng.

Property tests không thay examples: một counterexample cần được thu nhỏ thành ca con người đọc được.

### 16.4. Mutation testing

Nếu người viết bỏ điều kiện owner hoặc thay so sánh requestID equality thành so sánh luôn đúng, tests phải đỏ. Mutation testing có thể đổi toán tử/bỏ branch để đánh giá assertions. Nếu không có test fail, thường thiếu **negative cases**. Không dùng mutation score một mình làm định nghĩa chất lượng.

### 16.5. Metamorphic tests

~~~text
Given B/request6 current:
Applying stale A/request5 result BEFORE B success
OR AFTER B success
must not change B's eventual authorized rows.
~~~

Nghĩa là **chèn một stale event** không thay output hiện hành. Kiểm tra resilient ordering mà không cần biết nội dung exact rows.

### 16.6. Test số effect khác số emission

Reducer có thể ra state đúng nhưng effect chạy hai lần. Cần assert:

- Refresh tạo số Fetch theo policy.
- Duplicate LoadSucceeded không tạo Fetch mới.
- LoadFailed không retry vô hạn mặc định.
- AccountSwitch không tự upload outbox account cũ.
- Save ACK không nhân snackbar/domain commit.
- Mọi effect chạy đúng owner/request identity.

**Số lần effect khác StateFlow emission count**; SharedFlow/Channel có delivery semantics khác.

### 16.7. Coverage không phải correctness

100% line coverage vẫn có thể thiếu **A→B→A late response**, **rollback op1 sau edit op2** và **mất ACK rồi retry**. Ưu tiên transition/branch coverage và assertions trên output/side effects; không test private fields thuần implementation nếu không thuộc contract.

### 16.8. Differential testing Android và iOS

Với cùng state/event fixture, Kotlin và Swift pure reducers nên cho **contract tương đương** (owner, rows, loading, generation, effects), trừ khi UX chính thức khác. Có thể dùng JSON fixture chung trong dự án riêng, nhưng bài hiện tại **không tạo file bổ sung**. Lớp lifecycle/render vẫn test riêng.

### 16.9. Synthetic log và thời gian

Khi debug, chỉ ghi eventType, source, owner scope đã giảm định danh, requestId, resultCategory và duration bucket; không ghi full note, token hoặc file URI. Inject clock cho domain; production áp policies clock skew/expiry phù hợp.

### 16.10. Mỗi bug trở thành một regression test

1. Tạo fixture **tái hiện tối thiểu**.
2. Nêu expected state/effect/error.
3. Có unit/VM test bắt lỗi.
4. Thêm integration/UI test nếu lỗi nằm ở boundary.
5. Lưu evidence không chứa dữ liệu cá nhân.
6. Ghi runbook phân biệt stale event, owner leak, storage failure hay backend denial.

Không tăng framework test chỉ để làm dashboard đẹp khi assertions nghiệp vụ còn thiếu.

## 17. Ma trận 64 ca kiểm thử M01–M64 cho ViewModel và reducer

**Đây là test plan, không phải báo cáo đã chạy.** Mỗi ca cần ghi framework/tool version, state trước, event/async completion, expected state/effects, actual state/effects và bằng chứng. Các ca có **before-state độc lập**, không cộng dồn results từ test trước trừ khi chủ động mô tả sequence.

### 17.1. M01–M08: state khởi tạo và Refresh

| ID | Setup / Event | Expected |
| --- | --- | --- |
| **M01** | Tạo state account A mặc định, chưa request. | Rows rỗng, loading false, requestId 0, error null; không effect. |
| **M02** | A có R-101, RefreshTapped. | Giữ rows, loading true, requestId tăng 1, Fetch(A,newId). |
| **M03** | RefreshTapped sau error cũ. | Clear error, giữ rows nếu policy, effect Fetch đúng owner. |
| **M04** | LoadSucceeded(A,currentId,[R-202]). | Commit rows, loading false, error null, không Fetch mới. |
| **M05** | LoadSucceeded(A,currentId,[]). | EMPTY thành công, không coi network failure. |
| **M06** | Duplicate `RefreshTapped` trong một UI gesture. | Số Fetch theo debounce/coalesce policy; không mutation trùng. |
| **M07** | `RefreshTapped` tạo transition nhưng interpreter chưa chạy. | Pure reducer không thực hiện HTTP/DB side effect. |
| **M08** | Gọi reducer hai lần cùng state/event. | State/effects bằng nhau; input state không bị mutate. |

### 17.2. M09–M16: error, retry và validation

| ID | Setup / Event | Expected |
| --- | --- | --- |
| **M09** | LoadFailed(A,currentId,OFFLINE) khi có R-101. | Giữ rows hợp lệ, loading false, error category. |
| **M10** | Repository trả IOException chứa secret trong message. | UI chỉ thấy NETWORK_UNAVAILABLE, không leak raw exception. |
| **M11** | Backend HTTP 401 từ repository. | AUTH_REQUIRED, không render protected cache nếu policy yêu cầu. |
| **M12** | Backend HTTP 403/masked 404. | ACCESS_DENIED, không retry như 5xx/tiết lộ owner. |
| **M13** | HTTP 409 khi optimistic edit. | CONFLICT, giữ draft/baseVersion, không “Saved”. |
| **M14** | User Retry sau offline. | New requestId/effect, loading true, không claim success sớm. |
| **M15** | Retry backoff tối đa N lần bằng test clock. | Đúng delays/count, không loop vô hạn. |
| **M16** | Blank/oversized/Unicode title input. | Validation như schema; không mất draft hoặc bypass server policy. |

### 17.3. M17–M24: race và event ordering

| ID | Setup / Event | Expected |
| --- | --- | --- |
| **M17** | Refresh request 5, sau đó request 6, result 6 về trước. | Rows của 6 được commit, 5 về sau bị bỏ. |
| **M18** | Error request 5 về sau success request 6. | Không ghi error cũ, rows 6 giữ nguyên. |
| **M19** | Success request 5 đến khi request 6 còn loading. | Không kết thúc loading 6. |
| **M20** | Account A → B → A, old A request về sau. | Bảo vệ bằng generation, không chỉ so accountId. |
| **M21** | User mở R-101 rồi R-202; R-101 callback muộn. | Không chuyển focus/route về R-101. |
| **M22** | User cancel fetch trước callback. | Không navigate/error vì stale completion, cancellation policy đúng. |
| **M23** | ViewModel được clear khi fetch còn pending. | Job/effect bị cancel theo scope, không cập nhật old host. |
| **M24** | Hai callbacks trùng cùng requestId. | State không có mutation/side effect trùng theo policy. |

### 17.4. M25–M32: account, tenant và authorization boundary

| ID | Setup / Event | Expected |
| --- | --- | --- |
| **M25** | Account A có rows R-101, user chọn B. | Rows A bị xóa ngay; Fetch(B,newId). |
| **M26** | Sau switch B, LoadSucceeded(A,oldId,...). | Không render A dưới B. |
| **M27** | Sau switch B, LoadFailed(A,oldId,Error). | Không hiện error A dưới B. |
| **M28** | Request B trả rows B hợp lệ. | B render R-202, A rows vắng. |
| **M29** | Pending retry A thức dậy sau B login. | Không chạy bằng credential B/không cập nhật UI B. |
| **M30** | Repository DB query account B với local rows A+B. | Chỉ rows owner B được trả (integration, không chỉ fake). |
| **M31** | Backend authenticated B GET R-101 của A. | 403/masked 404; VM không dùng client owner hint làm ACL. |
| **M32** | Session generation thay đổi khi reply A in-flight. | Old A result không cache/render dưới session B. |

### 17.5. M33–M40: optimistic edits, offline và outbox

| ID | Setup / Event | Expected |
| --- | --- | --- |
| **M33** | Title optimistic edit chưa có server ACK. | UI PENDING_SYNC, không báo SERVER_ACKED. |
| **M34** | Local Room commit draft revision 5. | Sau recreation đọc lại revision 5; không chỉ fake save. |
| **M35** | Storage full khi local save. | LOCAL_FAILED, giữ draft user, không “Đã lưu”. |
| **M36** | Server ACK op1 đến muộn sau user edit op2. | Không rollback/overwrite title mới op2. |
| **M37** | Server 409 conflict với baseVersion cũ. | Giữ local edit + server version, yêu cầu resolve. |
| **M38** | Server commit OP-17 nhưng client mất ACK. | Retry cùng OP-17, một business effect. |
| **M39** | Account A outbox pending, B login. | Không upload A bằng token B; DB jobs owner-scoped. |
| **M40** | App offline khi quyền server bị revoke. | Offline policy rõ; reconnect server check, không fake ACK. |

### 17.6. M41–M48: Flow effects và Android lifecycle

| ID | Setup / Event | Expected |
| --- | --- | --- |
| **M41** | StateFlow subscriber mới sau list load. | Nhận current state, không tự reload do subscribe. |
| **M42** | Loading true→false trong một scheduler turn. | Tests không mặc định nhận đủ mọi intermediate emission. |
| **M43** | Snackbar E-17 đã hiển thị, Activity recreate. | Không show E-17 lần hai nếu đã consumed. |
| **M44** | UI collector chưa active khi effect tới. | Drop/queue/ack theo policy đã định, không giả exactly-once. |
| **M45** | Notification/navigation effect từ scene/host khác. | Không điều hướng sai owner hoặc tạo duplicate destination. |
| **M46** | `SavedStateHandle` filter OPEN → DONE trong unit. | Holder getStateFlow/set đúng; không tuyên bố process death PASS. |
| **M47** | Android ActivityScenario.recreate. | Owner/collectors không nhân request; báo đúng recreation test. |
| **M48** | OS process death với durable draft. | Restore đúng draft/filter, reauthorize route; device test riêng. |

### 17.7. M49–M56: Swift, actor isolation và multi-scene

| ID | Setup / Event | Expected |
| --- | --- | --- |
| **M49** | Swift pure reducer Refresh A/request4. | State loading/request5, Fetch(A,5). |
| **M50** | Swift AccountSwitched(B) khi rows A. | Rows xóa trước Fetch B. |
| **M51** | Swift reducer nhận `loaded(A,oldId)` dưới B. | No-op, không effect. |
| **M52** | MainActor `NotesStore` nhận async results đảo thứ tự. | Generation guard giữ current result. |
| **M53** | Swift Task bị cancel khi view/owner biến mất. | Không phát effect vào scene cũ, background job policy rõ. |
| **M54** | iPad scenes S1/S2, chỉ S2 nhận route. | S1 draft/navigation được giữ; không global effect leak. |
| **M55** | SwiftUI `@StateObject` giữ identity khi account đổi. | Có AccountSwitched/re-key policy, không giữ rows A dưới B. |
| **M56** | Xcode strict concurrency/Sendable kiểm tra test fixtures. | Shared mutable state được cô lập, không bỏ qua warnings tùy tiện. |

### 17.8. M57–M64: integration, bảo mật và release

| ID | Setup / Event | Expected |
| --- | --- | --- |
| **M57** | Repository fake success nhưng Room query thiếu owner filter. | Room integration bắt lỗi cross-account, không giả unit PASS là đủ. |
| **M58** | API 401/403/409/500 từ staging backend. | Error taxonomy giữ semantics, không che 403 thành empty. |
| **M59** | Retrofit/URLSession parse response sai schema. | DATA_ERROR, không render partial unauthorized content. |
| **M60** | Data protection/locked device khi job đọc file. | Theo OS policy, safe retry/error, không mất outbox. |
| **M61** | Crash/analytics log chứa bearer token/full note. | Privacy review FAIL cho tới khi redacted. |
| **M62** | Compose/SwiftUI font scaling + loading/error/empty. | UI không cắt text, focus/semantics và action được đảm bảo. |
| **M63** | Unit reducer PASS, device/backend chưa chạy. | Report ghi UNIT PASS; DEVICE/BACKEND NOT RUN. |
| **M64** | Review phát hành A/B/offline/race/restore cases. | Chỉ thông báo PASS cho tầng có Actual/evidence; blockers rõ. |

### 17.9. Mẫu test evidence M26

~~~text
Case: M26 — late response of A after B switch
Layer: reducer unit + VM fake integration
Before:
  account A, requestId 5, R-101 visible.
Action:
  AccountSwitched(B) -> requestId 6, rows cleared.
  Old LoadSucceeded(A,5,[R-101]) arrives.
Expected:
  account B, rows empty until B result;
  no A data/render in B;
  no snackbar/error from A;
  B fetch remains active.
Actual: ...
Evidence: state snapshots, fake request trace (redacted)
Result: PASS / FAIL / NOT RUN
Unverified: Room query and backend ACL unless separately tested.
~~~

Điểm then chốt: **M26 chứng minh một phần account isolation**, không thay M30–M32 về local DB, authenticated backend API và session generation thật.

### 17.10. Mẫu test report tổng hợp

~~~text
Lesson: Kiểm thử ViewModel, reducer hoặc đối tượng quản lý trạng thái
Build / commit / test target:
Platform / OS / SDK versions:
Test case ID:
Test layer: PURE | VM | REPOSITORY | UI | DEVICE | BACKEND
Initial state and owner:
Event / async schedule:
Expected state:
Expected effects and repository calls:
Actual state and effects:
Evidence:
PASS / FAIL / NOT RUN:
Limitations and remaining risk:
~~~

Không điền `Actual` bằng cách sao chép `Expected`. Nếu chưa chạy tool/test, ghi **NOT RUN**. Không lưu raw credentials/full protected report trong evidence.

## 18. Bài thực hành FieldNotes: một state holder, nhiều kịch bản kiểm chứng

### 18.1. Bối cảnh và dữ liệu giả

Giả sử FieldNotes là app Android/iOS cho kỹ thuật viên tạo biên bản và làm việc khi offline. Giao diện **Notes List** có Refresh, chọn account, chọn filter, mở report và lưu nháp. Sản phẩm dùng backend xác thực actor, nhưng trong bài unit ViewModel sẽ dùng fake repository.

| Dữ kiện | Giá trị | Giải thích |
| --- | --- | --- |
| Account A | `user-A`, workspace `W-1` | Được xem R-101, R-102. |
| Account B | `user-B`, workspace `W-2` | Được xem R-202; không được xem R-101. |
| R-101 | Owner A, title “Kiểm tra trạm bơm”, serverVersion 3. | Mẫu đang có ở A. |
| R-102 | Owner A, title “Kiểm tra nguồn”, serverVersion 5. | Mẫu server trả khi refresh A. |
| R-202 | Owner B, title “Bảo trì kho”, serverVersion 4. | Mẫu chỉ thuộc B. |
| Initial state A | `rows=[R-101]`, `requestId=4`, `isRefreshing=false`, `error=null`. | Fixture cho reducer tests A-series. |
| Draft D-17 | Owner A, localRevision 4, serverVersion 3. | Dùng cho offline save/outbox. |
| Outbox operation | `OP-17`, owner A. | Identity bền khi retry. |
| UI effect | `E-17`: snackbar “Đã lưu”. | One-off effect có consumption policy. |
| Backend fake | Có thể trả success, OFFLINE, 403, 409, timeout. | Không tự chứng minh server thật. |
| Clock | Fake UTC clock injected khi cần. | Không dùng sleep. |

**Tất cả mã/records và quyền đều là fixture**, không phải dữ liệu cá nhân hoặc trạng thái backend thật. Các ca kế tiếp **độc lập** trừ khi có timeline được ghi rõ. Không lấy account B đã login trong một ca rồi dùng làm before-state mặc định của ca khác.

### 18.2. Phần A — Định nghĩa UI state và invariants

Yêu cầu:

1. Định nghĩa typed `NotesState` gồm owner, rows, refreshing, requestId, error.
2. Định nghĩa events `RefreshTapped`, `LoadSucceeded`, `LoadFailed`, `AccountSwitched`.
3. Định nghĩa effect `Fetch(accountId,requestId)`.
4. Viết reducer **pure**, không gọi repository.
5. Liệt kê tối thiểu tám bất biến, trong đó **must ignore late A response after switching to B** và **must not overwrite recent refresh**.

**Đầu ra A:** schema state/event/effect, reducer và bảng transition ít nhất sáu dòng, không có hidden `System.currentTimeMillis` hoặc URLSession/Retrofit call trong reducer.

### 18.3. Phần B — Refresh và kết quả hiện hành

~~~text
Baseline B (independent):
  A, rows=[R-101], requestId=4, refreshing=false.

T0: RefreshTapped.
T1: Fetch(A,5) emitted, repository still pending.
T2: LoadSucceeded(A,5,[R-101,R-102]).
~~~

Hãy viết hai assertions ở T1 và T2. Ở T1 cần kiểm `requestId=5`, loading true, rows cũ vẫn R-101 và chỉ một effect. Ở T2 kiểm loading false, rows đúng thứ tự R-101/R-102, error null. **Không coi test reducer là network integration PASS**.

### 18.4. Phần C — Hai refresh đến sai thứ tự

~~~text
Baseline C (independent):
  A, rows=[R-101], requestId=4, idle.

T0: RefreshTapped -> requestId=5, Fetch(A,5).
T1: RefreshTapped -> requestId=6, Fetch(A,6).
T2: LoadSucceeded(A,6,[R-102]) arrives first.
T3: LoadSucceeded(A,5,[R-101]) arrives afterward.
~~~

**Câu hỏi:** cuối T3 rows là gì? Có thể phát error `STALE_RESULT` ra UI không? Tại sao fake dùng `CompletableDeferred` tốt hơn sleep?

**Đầu ra C:** Kotlin JUnit/VM test có controlled release order, result state/effects tại T2 và T3. Nhớ chính sách fixture **cho phép hai Fetch**, khác product chọn debounce.

### 18.5. Phần D — Đổi account và callback cũ

~~~text
Baseline D (independent):
  A, rows=[R-101], requestId=4, idle.

T0: AccountSwitched("B") -> requestId=5.
T1: Old result LoadSucceeded(A,4,[R-101]) arrives.
T2: New result LoadSucceeded(B,5,[R-202]) arrives.
~~~

Viết asserts ngay T0/T1/T2. **R-101 không được hiển thị dưới B dù chỉ một frame**. Sau đó thêm biến thể **A→B→A**: nếu old A requestId=4 trả về khi current A requestId=6, vẫn phải bị bỏ. Không chỉ so account string.

**Đầu ra D:** 2 unit tests, 1 ViewModel fake integration test, và mô tả ranh giới Room/backend ACL chưa kiểm.

### 18.6. Phần E — Lỗi offline không xóa rows

~~~text
Baseline E (independent):
  A, rows=[R-101], requestId=7, refreshing=true.

Event: LoadFailed(A,7,"OFFLINE").
Expected:
  rows preserved,
  refreshing=false,
  error category OFFLINE.
~~~

Sau đó user chạm Retry → `requestId=8`, loading true, error clear, effect Fetch(A,8). Thêm error response requestId 7 về trễ khi 8 còn loading: **không được tắt loading 8 hoặc thay error**.

**Đầu ra E:** test offline/empty/retry/stale error; không lộ exception message chứa token/URL.

### 18.7. Phần F — Optimistic title edit và conflict

~~~text
Baseline F (independent):
  R-101 title = "Kiểm tra trạm bơm", serverVersion=3.

T0: user changes title to "Kiểm tra trạm bơm 1", OP-A pending.
T1: user changes title again to "Kiểm tra trạm bơm 2", OP-B pending.
T2: server responds 409 CONFLICT for OP-A.
T3: server later accepts or rejects OP-B per contract.
~~~

**Expected tại T2:** không rollback UI về title gốc làm mất edit OP-B; giữ pending draft và đưa conflict vào workflow theo baseVersion. Nếu server thật **không cho OP-B thành công vì version cũ**, phải xử lý 409 và merge, không bịa server ACK.

**Đầu ra F:** model có operationId/baseVersion, test late failure of op1, và kế hoạch backend 409/version contract test.

### 18.8. Phần G — Offline draft và outbox

~~~text
Baseline G (independent):
  D-17 owner A, localRevision=4, serverVersion=3.

Action: save offline -> Room commits revision 5.
Outbox: OP-17 owner A pending.
Server later commits OP-17 but HTTP ACK is lost.
Retry sends same OP-17.
~~~

**Expected:** local UI `PENDING_SYNC` khi chưa nhận ACK; after durable receipt `SERVER_ACKED`. Server side effect **một lần** nếu API hỗ trợ idempotency. Khi B login giữa chừng, outbox A **không được gửi bằng B credential**.

**Đầu ra G:** Room integration plan, repository fake event test, backend idempotency contract và đối chiếu evidence từng tầng.

### 18.9. Phần H — One-off effect E-17 và lifecycle

~~~text
Baseline H (independent):
  account A, SaveSucceeded OP-17.
  ViewModel emits UI effect E-17 = "Đã lưu".
  UI receives and displays E-17.
  Activity recreated / SwiftUI scene re-collects.
~~~

**Expected:** E-17 không hiển thị hai lần do accidental replay nếu đã consumed. Nếu app kill khi effect chưa delivered, product policy phải quyết định **drop, queue or acknowledged-delivery**, không hứa exactly-once bừa bãi.

**Đầu ra H:** test effect emission/consumption và lifecycle test plan Android/iOS.

### 18.10. Phần I — Kotlin coroutines / Swift concurrency

**Android:**

1. Dùng `runTest`, `MainDispatcherRule`, `ControlledNotesRepository`.
2. Test pre-response loading và post-response state.
3. Test A→B callback race và A→B→A.
4. Không dùng `Thread.sleep`.

**iOS:**

1. Dùng Swift pure reducer + XCTest.
2. Dùng `NotesStore` @MainActor và fake actor gate.
3. Assert old A callback không commit dưới B.
4. Dùng XCTest expectation/state observation cho async completion, không dựa một `Task.yield()` đơn.

**Đầu ra I:** đối chiếu cùng fixture/kết quả domain trên hai hệ, khác nhau ở tools/lifecycle.

### 18.11. Phần J — Test không đủ bằng chứng

Giả sử đã chạy tất cả reducer tests nhưng chưa chạy Room/URLSession/Compose/XCUITest/backend:

~~~text
PURE_REDUCER       PASS
ANDROID_VM_FAKE    PASS / NOT RUN
IOS_VM_FAKE        PASS / NOT RUN
ROOM_INTEGRATION   NOT RUN
IOS_DATA_LAYER     NOT RUN
ANDROID_UI        NOT RUN
IOS_UI             NOT RUN
BACKEND_ACL        NOT RUN
OS_PROCESS_DEATH   NOT RUN
~~~

**Câu hỏi:** có được ghi “đã kiểm thử offline và account isolation toàn hệ thống” không? Không; phải ghi đúng lớp đã có Actual/evidence. Nộp ít nhất **12 ca** có test ID, expected, actual nếu đã chạy, và remaining risk.

### 18.12. Worksheet người học

~~~text
FieldNotes test fixture (independent scenarios)

B. Refresh A/request 5:
   state while waiting = ...
   state after success [R-101,R-102] = ...
C. Two refreshes 5 then 6:
   state after result 6 = ...
   state after stale result 5 = ...
D. Switch A -> B:
   state immediately = ...
   after old A result = ...
   after B result = ...
   variant A -> B -> A with old A id = ...
E. Offline failure request7 then Retry:
   state after error = ...
   state after retry = ...
F. OP-A conflict while OP-B pending:
   should title rollback to original? ...
G. OP-17 server ACK lost:
   retry identity = ...
   local/remote statuses = ...
H. UI effect E-17 after recreation:
   delivery rule = ...
I. Kotlin/Swift tooling choices = ...
J. Which layers have NOT RUN evidence? ...
~~~

### 18.13. Đáp án tự đối chiếu — chỉ cho fixtures giả

- **B:** T1 A/request5/loading/rows R-101/Fetch(A,5); T2 A/request5/idle/rows R-101,R-102/error null.
- **C:** T2 rows [R-102], refreshing false, request6; T3 old result request5 **bị bỏ**, rows vẫn [R-102], không phát UI error.
- **D:** T0 B/request5/loading/rows rỗng; T1 ignored old A; T2 B/rows R-202/idle. A→B→A thì old A/request4 bị loại vì generation khác current A/request6.
- **E:** Failure current 7 giữ rows, loading false, error OFFLINE; Retry tạo request8, loading true, clear error, Fetch(A,8); old error7 không kết thúc job8.
- **F:** Không rollback OP-B; giữ edit mới và phân loại CONFLICT đến khi có server version/merge resolution.
- **G:** Retry **OP-17**, không sinh ID khác; UI local `PENDING_SYNC` cho tới verified ACK, backend idempotency bảo đảm effect một lần nếu contract tồn tại.
- **H:** E-17 đã consumed không tự xuất hiện lại khi re-collect; khi chưa delivered cần chính sách drop/queue/ack cụ thể.
- **I:** Same owner/request invariants; Android `runTest`/dispatcher, iOS XCTest/MainActor/actor gate; platform tests riêng.
- **J:** Không suy Room/OS/backend PASS từ pure reducer; các tầng chưa chạy ghi **NOT RUN**.

**Đáp án chỉ chứng minh thiết kế có expected outcome**, không phải kết quả đã thực chạy. Muốn đánh PASS, phải điền Actual từ test runner, backend staging hoặc thiết bị thật theo đúng tầng.

## 19. Checklist nghiệm thu, anti-pattern và runbook lỗi trạng thái

### 19.1. Đặc tả state/event/effects

- [ ] UI state là typed immutable snapshot hoặc value model có invariants rõ.
- [ ] Đã phân biệt empty, loading, content, refreshing-error, auth-required, access-denied và conflict.
- [ ] Reducer pure, không gọi HTTP/Room/clock/UUID ngẫu nhiên và không mutate input.
- [ ] Event result async có owner, request/operation identity và version nếu cần.
- [ ] Transition có expected **state lẫn effects**.
- [ ] AccountSwitch clear protected rows trước request account mới.
- [ ] Refresh lỗi giữ rows/draft hợp lệ theo UX policy, không nhầm empty.
- [ ] Retry policy/timeout/maximum attempts được định nghĩa, không loop vô hạn.
- [ ] Pending write không tự gắn nhãn SERVER_ACKED trước receipt.
- [ ] Time boundaries được định nghĩa [start,end) hoặc convention rõ khi xử lý expiry.

### 19.2. Kotlin ViewModel/StateFlow/coroutines

- [ ] ViewModel owner/scope đúng navigation destination/account.
- [ ] `StateFlow` phát snapshot mới và state transitions có thread safety.
- [ ] Không fetch từ Composable body mỗi recomposition.
- [ ] `collectAsStateWithLifecycle` hoặc lifecycle-aware collection áp dụng phù hợp.
- [ ] `viewModelScope` không giữ Activity/Context/NavController cũ.
- [ ] `CancellationException` không bị biến thành network failure.
- [ ] Test `Dispatchers.Main` dùng MainDispatcherRule/test dispatcher đúng JVM source set.
- [ ] Tests `runTest` không dùng `Thread.sleep` cho race.
- [ ] Fake Deferred repository cho phép release responses sai thứ tự.
- [ ] Test requestId **và** accountId (bao gồm A→B→A).
- [ ] `advanceUntilIdle` không được dùng vô hạn với hot collector/retry loop.
- [ ] `StateFlow` conflation được hiểu đúng; không đếm emissions làm số lần domain effect.
- [ ] `SharedFlow`/Channel UI effects có delivery/drop/replay policy và owner scope rõ.
- [ ] SavedStateHandle chỉ lưu state nhỏ, không có secrets/full object.
- [ ] UI lifecycle test và process death test được báo đúng là hai cơ chế khác.

### 19.3. Swift/SwiftUI/XCTest

- [ ] Swift state và reducer có value semantics/Equatable hoặc contract quan sát rõ.
- [ ] ObservableObject/@Observable được chọn theo deployment target.
- [ ] UI state mutations được cô lập bằng `@MainActor` khi phù hợp.
- [ ] Repository async dependencies phù hợp Sendable/actor safety.
- [ ] Một owner tạo một state holder cho đúng view/scene lifetime.
- [ ] `@StateObject` không giữ data account A khi user B được active do input thay đổi.
- [ ] Swift Tasks có policy cancellation và error mapping.
- [ ] Test actor gate/continuation/expectation, không dựa một `Task.yield` để đoán completion.
- [ ] Late callbacks của account/route cũ không commit vào state mới.
- [ ] Multi-scene/per-window navigation effects được scope đúng.
- [ ] Swift concurrency warnings không bị tắt bằng unchecked annotations tùy tiện.
- [ ] XCUITest/scene/relaunch được chạy riêng khi cần xác minh OS behavior.

### 19.4. Repository, offline, quyền và bảo mật

- [ ] Database queries có account/tenant filtering thật, không chỉ fake.
- [ ] Backend authenticated API test A allowed/B denied.
- [ ] Local draft/outbox thuộc owner đúng, có durable operation IDs.
- [ ] Retry remote mutation dùng idempotency/version/receipt, không tạo dữ liệu trùng.
- [ ] Lỗi HTTP 401/403/409/5xx được map thành đúng domain state.
- [ ] Khi offline/revoke, không giả cache là quyền mới nhất.
- [ ] Optimistic conflict cũ không rollback edit mới.
- [ ] Storage transaction/rollback/process restart được test.
- [ ] Không log raw token, report content, sensitive URI và PII.
- [ ] Background job có owner scope, checkpoint và không tự gửi navigation effect.
- [ ] Data retention, access revoked và logout có UI/cache cleanup policy.

### 19.5. Bộ kiểm thử và evidence

- [ ] Reducer input/state/effect tests có cả positive và negative.
- [ ] VM tests kiểm soát async scheduling/fake gates.
- [ ] Test bao phủ `M01–M64` theo phạm vi feature; ca chưa áp dụng được ghi rõ.
- [ ] Test error/timeout/late response không phụ thuộc network delay ngẫu nhiên.
- [ ] Có test trước và sau callback, không chỉ state cuối.
- [ ] Có test A→B, A→B→A và owner cache isolation.
- [ ] Có test snackbar/navigation effect replay sau recreation.
- [ ] Có tests optimistic edit/409, lost ACK, retry idempotency.
- [ ] Có tests Room/URLSession SwiftData/real repository khi feature dùng.
- [ ] Có tests UI accessibility/rotation/iOS scene/multi-window khi hỗ trợ.
- [ ] Có backend ACL contract tests độc lập với fake success.
- [ ] Mỗi test có version, fixture, expected, actual, evidence, PASS/FAIL/NOT RUN.
- [ ] Báo cáo không nói “process death PASS” khi chỉ `recreate()`.
- [ ] Security/privacy review có log redaction và sensitive screenshot policy.

### 19.6. Anti-pattern phổ biến

~~~text
ANTI-PATTERN 1:
  collect StateFlow in Composable, then always call refresh()
  -> recomposition/lifecycle can trigger duplicate work.

ANTI-PATTERN 2:
  LoadSucceeded(rows) without owner and request identity
  -> late result can overwrite current account or latest query.

ANTI-PATTERN 3:
  try { fetch() } catch (Exception) { error="Network" }
  -> cancellation and 403 may be mishandled.

ANTI-PATTERN 4:
  SharedFlow(replay=1) for "Navigate once"
  -> navigation may replay after re-collection.

ANTI-PATTERN 5:
  Save button -> "Đã đồng bộ" before server ACK
  -> offline/503/conflict can result in false success.

ANTI-PATTERN 6:
  cancel old request and trust there can be no late callback
  -> result may already be delivered; generation guard still needed.

ANTI-PATTERN 7:
  On switch B, keep A rows until Fetch B completes
  -> temporary protected data exposure under wrong account.

ANTI-PATTERN 8:
  Thread.sleep(500) to test a race
  -> nondeterministic CI failures / false confidence.

ANTI-PATTERN 9:
  Test SavedStateHandle(mapOf(...)) then claim OS process death PASS
  -> only in-memory holder behavior was verified.

ANTI-PATTERN 10:
  Mock every dependency, assert only "method was called"
  -> state/effects/business invariants may be untested.
~~~

### 19.7. Runbook: data cũ ghi đè data mới

~~~text
1. Capture event sequence with redacted owner/request identity.
2. Compare query key, request generation, current account/route.
3. Verify reducer rejects stale LoadSucceeded AND LoadFailed.
4. Check repository fake does not suppress stale callbacks.
5. Write deterministic gated test: newer response first.
6. Re-check UI/repository cache scopes, not just ViewModel state.
7. Add regression scenario A->B->A.
~~~

Không chữa bằng cách chỉ thêm `delay(200)` hoặc bắt request trả về nhanh hơn; thứ tự completion vẫn có thể đổi trên production network.

### 19.8. Runbook: snackbar/navigation xuất hiện hai lần

~~~text
1. Identify source event and UI effect ID/owner.
2. Check whether effect is stored in StateFlow and replayed.
3. Inspect Channel/SharedFlow replay/buffer/collector policies.
4. Check collector lifecycle and host-scoped subscriptions.
5. Check VM dispatch called again from onResume/onAppear.
6. Add recreation + re-subscription test.
7. If effect must be durable, design explicit acknowledgment.
~~~

Không gọi `SharedFlow(replay=0)` là giải pháp exactly-once cho mọi event; nó có thể **mất** effect khi collector chưa active.

### 19.9. Runbook: offline draft mất hoặc upload trùng

~~~text
1. Determine state: UI only, local saved, outbox pending, server ACK.
2. Verify local DB transaction/owner and persisted revision.
3. Examine operation ID across retries and process recreation.
4. Check API idempotency/conditional server version.
5. Test commit-before-HTTP-ACK window.
6. Check background worker credentials and account switch.
7. Reconcile server receipt, avoid creating new operation ID.
~~~

Nếu server đã commit, **client timeout không phải bằng chứng chưa lưu**.

### 19.10. Mười câu hỏi chặn phát hành

1. Một response A về muộn có thể được render dưới B không?
2. Response request cũ có thể ghi đè rows mới cùng account không?
3. Lỗi refresh có làm mất draft/rows hợp lệ trái UX policy không?
4. Retry sau logout có chạy bằng credential của account khác không?
5. Snackbar hoặc navigation có tự lặp khi rotate/scene re-collect không?
6. ViewModel/Swift state holder có bị tạo lại không chủ đích khi UI rebuild không?
7. Optimistic edit có rollback sai khi user sửa liên tiếp không?
8. Local save có bị nói nhầm là remote ACK không?
9. Unit SavedStateHandle test có bị báo sai thành OS process death test không?
10. Backend owner ACL/Room query có được kiểm bằng tích hợp thật ngoài fake không?

Nếu chưa kiểm chứng các trường hợp rủi ro cao, nêu **known limitations** và phạm vi test còn thiếu, không tuyên bố state management production-ready từ một demo Refresh.

## 20. Tài liệu tham khảo, câu hỏi củng cố và kết luận

### 20.1. Android: ViewModel, Compose, Flow và lifecycle

- [Android Developers — ViewModel overview](https://developer.android.com/topic/libraries/architecture/viewmodel): lifecycle owner và bảo quản UI state.
- [Android Developers — Saved State module for ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel-savedstate): `SavedStateHandle`, khôi phục trạng thái nhỏ.
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): semantics của hot state/event streams, conflation/replay.
- [Android Developers — Kotlin coroutines on Android](https://developer.android.com/kotlin/coroutines): structured concurrency, scopes, cancellation.
- [Android Developers — Test Kotlin coroutines](https://developer.android.com/kotlin/coroutines/test): `runTest`, `StandardTestDispatcher`, TestCoroutineScheduler, Main dispatcher rule.
- [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state): state hoisting, observable state, recomposition.
- [Android Developers — Lifecycle-aware state collection](https://developer.android.com/reference/kotlin/androidx/lifecycle/compose/package-summary): `collectAsStateWithLifecycle` API/requirements.
- [Android Developers — Test apps on Android](https://developer.android.com/training/testing): local unit, instrumentation/UI, real-device tests.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): database, DAO/transactions và tích hợp offline.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): durable/scheduled background jobs.
- [Android Developers — Navigation for Compose](https://developer.android.com/develop/ui/compose/navigation): navigation state, ViewModel owner và routes.
- [Kotlinx Coroutines Test API](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/): thông tin `runTest`, test dispatchers và virtual time.

### 20.2. Apple: SwiftUI observation, concurrency và XCTest

- [Apple Developer — ObservableObject](https://developer.apple.com/documentation/combine/observableobject): mô hình `ObservableObject` và publisher.
- [Apple Developer — Published](https://developer.apple.com/documentation/combine/published): `@Published` observable changes.
- [Apple Developer — Observation](https://developer.apple.com/documentation/observation): Observation framework và macro `@Observable` theo OS/toolchain.
- [Apple Developer — StateObject](https://developer.apple.com/documentation/swiftui/stateobject): ownership và lifecycle của observable object.
- [Apple Developer — ObservedObject](https://developer.apple.com/documentation/swiftui/observedobject): observe object do nơi khác sở hữu.
- [Apple Developer — Scene](https://developer.apple.com/documentation/swiftui/scene): SwiftUI scene lifecycle và multiple windows.
- [Apple Developer — ScenePhase](https://developer.apple.com/documentation/swiftui/scenephase): active/inactive/background handling.
- [Apple Developer — NavigationStack](https://developer.apple.com/documentation/swiftui/navigationstack): navigation state/route behavior.
- [Apple Developer — XCTest](https://developer.apple.com/documentation/xctest): assertions, async expectations, UI test framework.
- [Apple Developer — URLSession](https://developer.apple.com/documentation/foundation/urlsession): networking, async APIs và error handling.
- [Apple Developer — URLProtocol](https://developer.apple.com/documentation/foundation/urlprotocol): mô phỏng/intercept URL loading trong repository integration tests khi phù hợp.
- [Apple Developer — SwiftData](https://developer.apple.com/documentation/swiftdata): model persistence và data-layer testing.
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks): nền tảng background jobs và expiration.

### 20.3. Framework đa nền tảng và testing guidance

- [Flutter documentation — State management](https://docs.flutter.dev/data-and-backend/state-mgmt/intro): mô hình state và thay đổi UI.
- [Flutter documentation — Testing overview](https://docs.flutter.dev/testing/overview): unit/widget/integration tests.
- [React — useReducer](https://react.dev/reference/react/useReducer): pure reducer/state updates.
- [React — useEffect](https://react.dev/reference/react/useEffect): effects cleanup và dependencies.
- [Kotlin Multiplatform documentation](https://kotlinlang.org/docs/multiplatform.html): shared Kotlin logic và platform integration.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): các yêu cầu an toàn cho ứng dụng di động.
- [OWASP API Security Top 10](https://owasp.org/API-Security/): backend authorization và data exposure.

**Các đường dẫn trên dùng để người học đối chiếu tài liệu chính thức**; bài này không kiểm tra trực tiếp API version/runtime tại thời điểm xuất bản. Khi triển khai dự án thực, cần đối chiếu **AndroidX lifecycle/Compose/coroutines-test**, Kotlin/JUnit toolchain, Swift/SwiftUI/Xcode deployment targets và platform permissions hiện hành. Không khẳng định ví dụ Kotlin/Swift đã compile hoặc test PASS khi chưa chạy test.

### 20.4. Mười câu hỏi củng cố

1. **Pure reducer khác ViewModel ở điểm nào?**  
   Reducer chuyển state/event thành state/effect tất định và không I/O; ViewModel quản lý lifecycle, dispatch effects/repository và publish UI state.

2. **Tại sao LoadSucceeded cần cả accountId và requestId?**  
   Để chặn callback sai owner và response request cũ ghi đè current state; A→B→A chứng minh account string một mình không đủ.

3. **Một `StateFlow` có giữ mọi intermediate emission cho collector chậm không?**  
   Không; nó là current-state conflated stream. Không dùng emission count để suy số domain commands.

4. **Vì sao không dùng Snackbar Boolean trong StateFlow cho hành động chỉ một lần?**  
   Collector mới có thể replay state rồi hiện Snackbar lần nữa; cần effect delivery/consumption policy rõ.

5. **`runTest` và `StandardTestDispatcher` giải quyết vấn đề nào?**  
   Cho điều khiển coroutine scheduling/virtual time và assert trước/sau callback deterministically.

6. **`CancellationException` có phải IOException thông thường không?**  
   Không; nó là tín hiệu cancellation cần xử lý riêng, không biến thành UI retry/error không cần thiết.

7. **`@MainActor` có tự ngăn old response overwrite không?**  
   Không; MainActor serialize UI mutation nhưng async tasks vẫn có thể hoàn thành sai thứ tự; cần generation/owner guards.

8. **Unit test SavedStateHandle PASS có nghĩa process death restore PASS không?**  
   Không; unit test chỉ kiểm tra holder với handle trong memory, OS restoration cần integration/device tests.

9. **Local Saved khác Server ACK thế nào?**  
   Local saved là transaction ghi được trên máy, server ACK chứng minh remote commit theo API; mất response có thể cần idempotent reconcile.

10. **Reducer test có chứng minh account B không đọc report A ở backend không?**  
    Không. Reducer bảo vệ UI state, còn server cần authenticated object-level authorization và API contract test.

### 20.5. Decision tree chọn test phù hợp

~~~text
Bug in screen behavior?
  |
  +-- Same inputs always produce wrong state?
  |      -> pure reducer unit test.
  |
  +-- Wrong sequence of async actions/callbacks?
  |      -> ViewModel/state holder with gated fake,
  |         fake clock, scheduler, owner/request ID.
  |
  +-- Repository/DB/API maps data incorrectly?
  |      -> Room/URLSession/HTTP integration test.
  |
  +-- State correct but UI shows wrong thing/replays effect?
  |      -> Compose/SwiftUI UI and lifecycle test.
  |
  +-- App killed/recreated and state disappears?
  |      -> SavedState/durable storage/process death test.
  |
  +-- Wrong account can access protected resource?
  |      -> backend authenticated ACL contract test,
  |         plus UI/cache owner-scope test.
  |
  +-- Remote mutation happened twice after retry?
         -> server operation ID/idempotency/receipt test,
            not just UI button disable.
~~~

### 20.6. Quy tắc viết một assertion có giá trị

Một assertion tốt trả lời **một invariant** và chỉ ra error nếu vi phạm. Ví dụ:

~~~text
Weak:
  assert(viewModel != null)

Better:
  Given account B active after switching from A,
  when old LoadSucceeded(A,5,[R-101]) arrives,
  then state remains B with no A rows,
  no navigation effect, and B request remains active.
~~~

Test cần **negative case**, không chỉ đường success; nếu test không phân biệt code đúng và code thiếu guard, test đó chưa bảo vệ invariant.

### 20.7. Kết luận

**Kiểm thử ViewModel, reducer hoặc đối tượng quản lý trạng thái** là kiểm chứng cách một ứng dụng biến sự kiện người dùng, dữ liệu và kết quả bất đồng bộ thành trạng thái hiển thị **đúng, có thể lặp lại và an toàn với vòng đời**. Pure reducer giúp định nghĩa transition tường minh và unit test nhanh; ViewModel/state holder thêm trách nhiệm scheduler, repository calls, effects và owner scope. Với Android, dùng **Kotlin `runTest`, test dispatcher, `StateFlow`, fake repository và SavedStateHandle tests**; với iOS, dùng **Swift value reducers, XCTest, `@MainActor`, actors và quan sát SwiftUI state**.

Những tình huống dễ lỗi nhất không nằm ở happy path mà ở **callback sai thứ tự, A→B→A, retry sau logout, snackbar replay, optimistic conflict, offline draft, server ACK bị mất và process death**. Một hệ thống đạt yêu cầu không render dữ liệu account A dưới B, không để response cũ lật ngược state mới, không gán local save thành remote success và không nhân domain side effects khi callback/retry xảy ra.

Cuối cùng, **đúng tầng kiểm thử là một phần của tính đúng đắn**: reducer test không thay Room/URLSession integration, UI test không thay backend ACL, và recreate Activity không thay OS process death. Bằng cách dùng **state/effect contract, fake-controlled scheduling, ma trận M01–M64 và bằng chứng PASS/FAIL/NOT RUN**, nhóm phát triển có thể đánh giá và cải thiện logic trạng thái di động một cách **có căn cứ, dễ bảo trì và khó bị race condition hoặc dữ liệu lỗi thời đánh lừa**.
