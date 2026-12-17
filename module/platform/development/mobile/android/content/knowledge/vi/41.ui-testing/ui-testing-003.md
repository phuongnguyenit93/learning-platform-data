# Đồng bộ kiểm thử với công việc bất đồng bộ mà không chờ thời gian cố định

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **giao diện đã idle** với **công việc nghiệp vụ đã hoàn thành**, đặc biệt khi Jetpack Compose nhận state từ ViewModel, Room Flow, Retrofit hoặc WorkManager.
2. Giải thích vì sao `Thread.sleep(1000)` và `delay(1000)` trong test thường gây **flaky test**: máy nhanh thì đợi thừa, máy chậm thì đợi thiếu.
3. Dùng các khả năng đồng bộ của **Compose UI Test** như `waitForIdle()`, `onNodeWithTag(...).assertIsDisplayed()` và `waitUntil()` đúng phạm vi.
4. Chọn **điều kiện quan sát được** thay cho một khoảng chờ: trạng thái `Saving`, dòng Room đã tồn tại, một `StateFlow` có giá trị đích, hoặc `WorkInfo.State.SUCCEEDED`.
5. Viết fake Repository dùng `CompletableDeferred` để **chủ động mở cổng** một tác vụ bất đồng bộ và kiểm tra cả trạng thái trước lẫn sau khi hoàn thành.
6. Viết unit test ViewModel/điều phối coroutine bằng `runTest`, `StandardTestDispatcher`, `runCurrent()`, `advanceTimeBy()` mà không phụ thuộc đồng hồ thật.
7. Hiểu và đăng ký **IdlingResource** cho phần việc bên ngoài Compose khi phù hợp; đặt counter cân bằng bằng `try/finally` và tránh deadlock khi test tự giữ một tác vụ chưa giải phóng.
8. Dùng **MockWebServer** và latch/gate để mô phỏng HTTP chưa trả lời, lỗi, retry và hoàn tất có kiểm soát thay cho mạng production.
9. Dùng **WorkManager testing** và `TestDriver` để chủ động thỏa điều kiện chạy/tác vụ có độ trễ, không đợi hệ thống tự lên lịch theo thời gian thật.
10. Biết lúc nào cần điều khiển **Compose mainClock**, khi nào cần TestCoroutineScheduler, khi nào một trong hai **không** thể điều khiển socket/OS scheduler.
11. Tạo kiểm thử bền vững cho tính năng sổ tay offline-first: lưu vào Room, xuất trạng thái qua ViewModel/StateFlow và đồng bộ server qua WorkManager.
12. Kiểm chứng màn loading, kết quả thành công, lỗi, cancel, chuyển tài khoản A → B và request cũ hoàn tất muộn mà không làm rò rỉ dữ liệu.
13. Thiết kế timeout như **giới hạn an toàn** và xuất diagnostics hữu ích khi timeout, không dùng timeout như bằng chứng rằng một công việc đã kết thúc.
14. Chia rõ phần nào đã được chứng minh ở unit test, Compose instrumentation test và integration test, tránh tuyên bố đã kiểm toàn hệ thống chỉ từ một assertion UI.

## 1. Bối cảnh: nhấn Lưu khi có Room và WorkManager chạy ngầm

Ứng dụng trong dịch vụ **ANDROID_APPLICATION_DEVELOPMENT** sử dụng **Kotlin và Jetpack Compose** để hiển thị giao diện, ViewModel/StateFlow cho luồng dữ liệu, **Room** để lưu ngoại tuyến và **WorkManager** để đồng bộ khi mạng trở lại. Khi triển khai thực tế, dữ liệu còn liên quan đăng nhập, tài khoản và quyền truy cập; việc kiểm thử không được bỏ qua các yếu tố đó.

Giả sử tài khoản **A** đang mở bản nháp ghi chú **N01**:

| Thành phần | Giá trị minh họa |
| --- | --- |
| Tài khoản | `A` |
| Ghi chú | `N01` |
| Nội dung | “Kiểm tra lưu ngoại tuyến” |
| Trạng thái lúc đầu | `Editing` |
| Khi người dùng bấm Lưu | `SavingLocal` |
| Khi transaction Room commit | `SavedLocal` |
| Khi WorkManager gửi và nhận backend ACK | `Synced` |
| Khi backend chưa sẵn sàng | `PendingSync` hoặc trạng thái lỗi retry |
| Khi tài khoản A đăng xuất | Không còn hiển thị dữ liệu riêng tư của A trong phiên B |

Người dùng chạm nút **Lưu ghi chú**. Giao diện phải chuyển từ **Đang lưu…** sang **Đã lưu trên thiết bị** sau khi Room transaction thực sự hoàn tất. Khi WorkManager đồng bộ thành công, UI mới có thể hiển thị **Đã đồng bộ** nếu backend ACK đã được commit vào Room.

### Một bài test dễ bị sai

```kotlin
@Test
fun saveNote_isDisplayed() {
    composeRule.onNodeWithText("Lưu ghi chú").performClick()

    Thread.sleep(2_000) // SAI: chỉ đoán tác vụ đã xong.

    composeRule.onNodeWithText("Đã đồng bộ").assertIsDisplayed()
}
```

Test này không biết:

- Room commit có mất 10 ms hay 3 giây?
- Backend có đang offline không?
- WorkManager có chạy với constraints đúng chưa?
- Trạng thái “Đã đồng bộ” là ACK thật hay UI chỉ gán nhầm sau local save?
- Nếu test hoàn tất trong 200 ms, vì sao vẫn phải đợi đủ 2 giây?

**Mục tiêu:** test phải chờ **điều kiện nghiệp vụ cụ thể** hoặc chủ động hoàn tất dependency; không đoán thời lượng.

## 2. Một tác vụ “bất đồng bộ” có thể nằm ở nhiều tầng

| Tầng | Ví dụ | Đồng hồ/bộ đồng bộ phù hợp |
| --- | --- | --- |
| Compose composition/recomposition | `Text("Đang lưu…")` xuất hiện sau thay đổi state | Compose TestRule idle/semantics |
| Compose animation | Spinner, AnimatedVisibility, chuyển đổi UI | Compose `mainClock` |
| ViewModel coroutine | `viewModelScope.launch { ... }` | TestDispatcher/`runTest` ở unit test |
| `Flow.debounce()` | Gõ tìm kiếm rồi chờ 250 ms | TestCoroutineScheduler virtual time |
| Room DAO/Flow | Transaction commit rồi Flow emit | Room test + Flow condition/observable state |
| HTTP/Retrofit/OkHttp | API trả body sau thời điểm không biết trước | Fake gateway, MockWebServer gate |
| WorkManager | Chờ mạng/charging/initial delay | WorkManager testing + TestDriver |
| Hệ điều hành/thiết bị | Permission dialog, notification, OS scheduler | Instrumentation/test APIs và timeout thực |
| Backend nghiệp vụ | ACK lệnh sync N01 | Backend fixture/đối soát trạng thái đã verify |

### Không có một “idle” toàn cục cho mọi thứ

`composeRule.waitForIdle()` chủ yếu đồng bộ với Compose/recomposition/animation theo cơ chế Compose test, cùng những **IdlingResource đã đăng ký**. Nó không tự biết một Retrofit call đang đợi server ngoài, một Worker đang chờ constraint hay một callback tự tạo sẽ chạy sau đó.

Tương tự, `runTest` điều khiển các coroutine dùng **TestDispatcher/TestCoroutineScheduler phù hợp**; nó không tự tăng tốc network socket, SQLite commit thật hoặc OS scheduling.

**Chọn điểm đồng bộ dựa trên dependency đang được kiểm thử**, không dựa vào tên hàm test.

## 3. Cơ chế làm test không ổn định khi dùng thời gian cố định

```mermaid
sequenceDiagram
    participant T as Test
    participant UI as Compose
    participant VM as ViewModel
    participant DB as Room
    participant W as WorkManager

    T->>UI: performClick Lưu
    UI->>VM: save N01
    VM->>DB: transaction local
    T->>T: Thread.sleep(1000)
    Note over T: Test đếm thời gian thật
    DB-->>VM: Commit sau 1200ms trong CI
    VM-->>UI: SavedLocal
    T->>UI: assert Đã lưu
    Note over T,UI: Test có thể assert quá sớm
    VM->>W: enqueue sync
    W-->>UI: Synced ở một thời điểm độc lập
```

Một test sleep 1 giây có hai mặt xấu:

1. **False negative:** công việc đúng nhưng máy CI chậm, assertion chạy trước kết quả.
2. **Lãng phí:** mọi trường hợp thành công nhanh vẫn chờ đủ thời gian.

Tăng sleep từ 1 giây lên 5 giây chỉ đổi xác suất lỗi, không tạo tính xác định. Với hàng nghìn test, chi phí cộng dồn rất lớn.

### Anti-pattern khác

```kotlin
repeat(10) {
    Thread.sleep(100)
    if (isSaved) return
}
```

Đoạn này tuy có kiểm điều kiện nhưng vẫn tự polling bằng sleep thủ công, thiếu đồng bộ với Compose/coroutine scheduler và thiếu diagnostics nhất quán. Tốt hơn: dùng **framework wait với deadline**, hoặc test-controlled completion signal như `CompletableDeferred`.

## 4. “Chờ đúng” là chờ trạng thái nào?

Với N01, có ít nhất ba mốc tách biệt:

| Mốc | Bằng chứng | UI được phép nói |
| --- | --- | --- |
| Người dùng bấm Lưu | Click được ghi nhận | “Đang lưu…” |
| Room transaction commit | Repository return thành công; row và outbox có thật | “Đã lưu trên thiết bị” |
| Backend ACK đã xác minh và Room cập nhật | Repository/Room sync state `SYNCED` | “Đã đồng bộ” |

**Không được chờ “Đã đồng bộ” nếu test chỉ tạo một fake Repository lưu cục bộ.** Test có thể thất bại vô hạn vì chưa tạo đường đồng bộ, hoặc tệ hơn: UI tự báo sync khi chưa có ACK và test vô tình chấp nhận.

Trước khi viết một assertion, hãy trả lời:

- **Trigger** là thao tác nào?
- **Dependency** nào cần hoàn tất?
- **Observable outcome** nào chứng minh hoàn tất?
- **Ai điều khiển completion?** Test scheduler, fake gate, server hay Worker?
- Nếu không hoàn tất, **timeout** nào giúp test thoát mà không che lỗi?

## 5. Ba lựa chọn thay sleep, theo mục tiêu

| Muốn kiểm tra | Chọn trước tiên | Vì sao |
| --- | --- | --- |
| Compose đã xử lý action/recompose | `waitForIdle()` hoặc assertion semantics | Framework đồng bộ với Compose |
| Một node cuối cùng xuất hiện do async bên ngoài Compose | `waitUntil { condition }` có timeout | Chờ **điều kiện**, không đoán giây |
| ViewModel Flow/coroutine delay | `runTest` + `runCurrent()` / `advanceTimeBy()` | Điều khiển virtual scheduler |
| Test loading trước khi fake hoàn tất | `CompletableDeferred` chưa complete | Mốc nghiệp vụ do test kiểm soát |
| Trọn thao tác async phải xong trước Compose assertion | Compose `IdlingResource` đã đăng ký | Framework biết dependency còn bận |
| HTTP body chưa được trả | MockWebServer `Dispatcher` + latch | Chủ động chặn/giải phóng response |
| WorkManager chờ constraints/delay | `TestDriver` | Tác động scheduler của WorkManager test |
| Animation Compose tiến đến frame đích | `mainClock.advanceTimeBy()` | Điều khiển frame/animation clock |

**Không nên đồng thời bật mọi công cụ trong cùng một test.** Ví dụ một Compose IdlingResource giữ counter “busy” cho tới khi fake trả kết quả nhưng test cần gọi `performClick()` **rồi** mới release fake: action có thể chờ idle vô hạn trước khi dòng release được chạy. Chọn đúng mức đồng bộ theo mốc test.

## 6. Compose TestRule đã tự đồng bộ với gì?

Với Compose UI testing, `createComposeRule()` hoặc `createAndroidComposeRule<MainActivity>()` cung cấp các thao tác:

- `setContent { ... }` cho màn Compose cô lập.
- `onNodeWithTag(...).performClick()` tương tác với semantics.
- `assertIsDisplayed()`, `assertTextEquals()` và selectors.
- `waitForIdle()` chờ Compose trở về trạng thái idle theo framework.
- `runOnIdle { ... }` đọc state/giá trị sau khi Compose rảnh.
- `waitUntil(timeoutMillis) { ... }` chờ một predicate bằng timeout hữu hạn.
- `mainClock` để điều khiển frame clock phục vụ animation.

### Compose idle không có nghĩa backend ACK

Ví dụ `Text("Đang lưu…")` đã vẽ xong, Compose đang idle, nhưng `repository.save()` vẫn ở trong `withContext(Dispatchers.IO)`. Đây không phải bug: Compose không mặc nhiên theo dõi mọi công việc nền.

**Quy tắc:** khi assertion cần dữ liệu từ network/Room/Worker, phải quan sát **state sau tác vụ đó** hoặc đăng ký IdlingResource cho đường việc thích hợp, thay vì chỉ `waitForIdle()` và coi như nghiệp vụ đã xong.

## 7. Đặt test tag cho tín hiệu có ý nghĩa

UI test nên bám vào ngữ nghĩa thay vì dựa vào vị trí pixel hay một label dễ đổi theo ngôn ngữ.

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag

@Composable
fun NoteSaveScreen(
    state: SaveUiState,
    onSave: () -> Unit
) {
    Column {
        Button(
            modifier = Modifier.testTag("save-button"),
            onClick = onSave,
            enabled = state != SaveUiState.SavingLocal
        ) {
            Text("Lưu ghi chú")
        }

        val statusText = when (state) {
            SaveUiState.Editing ->
                "Sẵn sàng lưu"

            SaveUiState.SavingLocal ->
                "Đang lưu trên thiết bị…"

            SaveUiState.SavedLocal ->
                "Đã lưu trên thiết bị"

            SaveUiState.Error ->
                "Không thể lưu. Hãy thử lại."
        }

        Text(
            text = statusText,
            modifier = Modifier.testTag("save-status")
        )
    }
}
```

`SaveUiState` được khai báo ở mục 8. Mục tiêu đoạn UI này là tạo **điểm quan sát ổn định**; trong production, vẫn cần string resources và mô tả accessibility. Test tag không thay văn bản cho người dùng.

### Một cảnh báo khi dùng semantics

- `assertExists()` xác nhận có node phù hợp trong cây semantics, **không nhất thiết node đang hiển thị cho người dùng**.
- `assertIsDisplayed()` kiểm điều kiện hiển thị theo API Compose test.
- Một node có tag trên parent chứa nhiều Text children có thể bị merge semantics; khi tìm không thấy, kiểm `useUnmergedTree` và cấu trúc semantics, đừng tăng sleep.
- Với LazyColumn, item chưa vào vùng hiển thị có thể chưa được compose; cần cuộn/scroll trước khi assert thay vì chờ lâu.

## 8. Tách SaveUiState khỏi trạng thái đồng bộ server

Một state tối giản cho thao tác **lưu cục bộ**:

```kotlin
sealed interface SaveUiState {
    data object Editing : SaveUiState
    data object SavingLocal : SaveUiState
    data object SavedLocal : SaveUiState
    data object Error : SaveUiState
}
```

Không đặt `Synced` trong state local save này vì backend ACK thuộc luồng khác. Trong màn hình thực có thể dùng hai state song song:

```kotlin
enum class NoteSyncState {
    PENDING,
    RUNNING,
    SYNCED,
    CONFLICT,
    AUTH_REQUIRED
}

data class NoteEditorUiState(
    val save: SaveUiState,
    val sync: NoteSyncState,
    val noteId: String,
    val accountId: String
)
```

Một màn có thể hiển thị “Đã lưu trên thiết bị; chờ đồng bộ” khi `save=SavedLocal` và `sync=PENDING`. Test không được giả sử `save=SavedLocal` tương đương `sync=SYNCED`.

## 9. Repository trả về khi transaction thực sự hoàn thành

Một contract nhỏ:

```kotlin
interface NoteSaveRepository {
    /**
     * Chỉ trả về sau khi ghi note + outbox
     * trong Room transaction đã thành công.
     */
    suspend fun saveLocal(
        accountId: String,
        noteId: String
    )
}
```

Trong production, implementation có thể:

```kotlin
class RoomNoteSaveRepository(
    private val db: NotebookDatabase
) : NoteSaveRepository {
    override suspend fun saveLocal(
        accountId: String,
        noteId: String
    ) {
        db.withTransaction {
            db.noteDao().upsertDraft(accountId, noteId)
            db.outboxDao().insertSaveCommand(accountId, noteId)
        }
    }
}
```

**Mã trên là sơ đồ tích hợp**: `NotebookDatabase`, `upsertDraft()` và `insertSaveCommand()` cần được project định nghĩa. `withTransaction` là extension `androidx.room.withTransaction` của Room KTX theo phiên bản thích hợp. Đúng nguyên tắc: nếu DAO hoặc transaction lỗi thì suspend function phải báo thất bại; không trả thành công chỉ vì `launch()` đã được gọi.

### Bảo vệ account scope

`accountId` trong tham số là để mô tả transaction. Repository thực cần lấy account đã xác minh từ SessionRepository; không cho một UI đã đổi A sang B dùng response cũ để ghi N01 của A vào B.

## 10. Controller bất đồng bộ có thể kiểm thử trên JVM và Compose

Để ví dụ không phụ thuộc DI framework, dùng một coordinator nhận `CoroutineScope` từ caller. Ở ứng dụng thật, vai trò này thường nằm trong `ViewModel` với `viewModelScope`.

```kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

class NoteSaveCoordinator(
    private val repository: NoteSaveRepository,
    private val scope: CoroutineScope,
    private val accountId: String,
    private val noteId: String
) {
    private val mutable =
        MutableStateFlow<SaveUiState>(SaveUiState.Editing)

    val state = mutable.asStateFlow()

    fun save(): Job = scope.launch {
        mutable.value = SaveUiState.SavingLocal

        try {
            repository.saveLocal(accountId, noteId)
            mutable.value = SaveUiState.SavedLocal
        } catch (cancel: CancellationException) {
            // Coroutine bị hủy không phải lỗi nghiệp vụ.
            throw cancel
        } catch (error: Exception) {
            mutable.value = SaveUiState.Error
        }
    }
}
```

### Giới hạn của ví dụ

- Nó không tự lấy lại account khi session đổi; một ViewModel production cần **session generation** và quyền note, hủy hoặc discard result cũ sau logout.
- Nó không được dùng để kết luận backend đã đồng bộ; `SavedLocal` chỉ khẳng định Repository local return thành công.
- Nó chưa chặn hai lần bấm Lưu rất nhanh ở tầng use case; UI disable button giúp nhưng logic nghiệp vụ vẫn nên có mutex/idempotency/transaction phù hợp.
- Nó cố ý nhận scope để unit test dùng `runTest` và Compose instrumentation test dùng scope Android main.

## 11. Fake Repository có cổng điều khiển hoàn tất

`CompletableDeferred` cho test tự tạo hai mốc: **đã bắt đầu lưu** và **được phép hoàn tất lưu**.

```kotlin
import kotlinx.coroutines.CompletableDeferred

class ControlledNoteSaveRepository : NoteSaveRepository {
    val started = CompletableDeferred<Unit>()
    private val permissionToFinish = CompletableDeferred<Unit>()

    var saveCalls: Int = 0
        private set

    override suspend fun saveLocal(
        accountId: String,
        noteId: String
    ) {
        saveCalls += 1
        started.complete(Unit)

        // Treo tại đây đến khi test mở cổng.
        permissionToFinish.await()
    }

    fun completeSaving() {
        permissionToFinish.complete(Unit)
    }

    fun failSaving(error: Throwable) {
        permissionToFinish.completeExceptionally(error)
    }
}
```

**Test không ngủ để đoán khi nào save xong**. Nó giữ tác vụ pending cho tới khi chủ động gọi `completeSaving()`, vì vậy có thể assert Loading/SavingLocal một cách ổn định.

### Một điểm để test chính xác

Fake này dùng một cổng, phù hợp **một lần save** trong từng test độc lập. Nếu muốn test hai tác vụ ghi đồng thời, hãy cấp một cặp Deferred cho **mỗi request ID**, tránh hoàn tất một Deferred rồi tái sử dụng như thể đó là lần save thứ hai.

`saveCalls` chỉ an toàn khi fake được truy cập trên cùng test scheduler/thread; khi dùng nhiều real threads cần dùng `AtomicInteger` hoặc khóa đồng bộ nếu muốn assert bộ đếm.

## 12. JVM unit test: đưa coroutine chạy đến đúng cổng

`runTest` tạo test scope và scheduler ảo. Có thể dùng `backgroundScope` để chạy coordinator mà không giữ lại một job sống mãi làm test treo.

```kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class NoteSaveCoordinatorTest {

    @Test
    fun savingFinishesOnlyAfterRepositoryCompletes() = runTest {
        val repository = ControlledNoteSaveRepository()
        val controller = NoteSaveCoordinator(
            repository = repository,
            scope = backgroundScope,
            accountId = "A",
            noteId = "N01"
        )

        controller.save()
        runCurrent() // Cho coroutine bắt đầu và dừng ở Deferred.

        assertEquals(
            SaveUiState.SavingLocal,
            controller.state.value
        )
        assertEquals(1, repository.saveCalls)

        repository.completeSaving()
        runCurrent() // Cho coroutine tiếp tục sau Deferred.

        assertEquals(
            SaveUiState.SavedLocal,
            controller.state.value
        )
    }

    @Test
    fun repositoryFailureProducesErrorState() = runTest {
        val repository = ControlledNoteSaveRepository()
        val controller = NoteSaveCoordinator(
            repository,
            backgroundScope,
            "A",
            "N01"
        )

        controller.save()
        runCurrent()
        repository.failSaving(
            IllegalStateException("fake storage failure")
        )
        runCurrent()

        assertEquals(
            SaveUiState.Error,
            controller.state.value
        )
    }
}
```

**Tác dụng:** hai assertion khác nhau có ý nghĩa nghiệp vụ: trước khi repository hoàn tất là `SavingLocal`, sau khi hoàn tất là `SavedLocal`. Không có `Thread.sleep()`, không có thời gian ngẫu nhiên.

### Cancellation là một trạng thái riêng

Nếu test hủy `Job` khi fake đang chờ, `await()` sẽ ném `CancellationException`. Coordinator phải ném lại, không chuyển thành Error hoặc SavedLocal. Nếu cần state `Canceled` trong UI, thiết kế hành động hủy riêng, không gộp mọi cancellation với lỗi lưu dữ liệu.


## 13. Compose instrumentation test: đợi node sau khi fake hoàn tất

Ở Android instrumentation test, ta có thể dựng **UI thật** nhưng thay Repository thật bằng `ControlledNoteSaveRepository`. Đây là cách kiểm đường từ click → coroutine → StateFlow → Compose.

```kotlin
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithTag
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import org.junit.After
import org.junit.Rule
import org.junit.Test

class NoteSaveComposeTest {

    @get:Rule
    val composeRule = createComposeRule()

    private val appScope = CoroutineScope(
        SupervisorJob() + Dispatchers.Main.immediate
    )

    @After
    fun cleanup() {
        appScope.cancel()
    }

    @Test
    fun showsLocalSavedOnlyAfterRepositoryCompletes() {
        val repository = ControlledNoteSaveRepository()
        val controller = NoteSaveCoordinator(
            repository,
            appScope,
            "A",
            "N01"
        )

        composeRule.setContent {
            val uiState by controller.state.collectAsState()
            NoteSaveScreen(
                state = uiState,
                onSave = { controller.save() }
            )
        }

        composeRule.onNodeWithTag("save-button")
            .performClick()

        // Quan sát điều kiện: coroutine đã vào Repository.
        composeRule.waitUntil(timeoutMillis = 5_000) {
            repository.started.isCompleted
        }

        // Fake chưa hoàn thành: UI vẫn đang SavingLocal.
        composeRule.onNodeWithText("Đang lưu trên thiết bị…")
            .assertIsDisplayed()

        repository.completeSaving()

        // Chờ UI hiển thị kết quả, KHÔNG sleep.
        composeRule.waitUntil(timeoutMillis = 5_000) {
            composeRule.onAllNodesWithText(
                "Đã lưu trên thiết bị"
            ).fetchSemanticsNodes().isNotEmpty()
        }

        composeRule.onNodeWithText("Đã lưu trên thiết bị")
            .assertIsDisplayed()
    }
}
```

**Đoạn code là instrumentation test**, thường đặt ở `src/androidTest`, vì cần Android Compose Test Rule. `CoroutineScope` mẫu được hủy ở `@After`; production nên dùng ViewModel thật và lifecycle.

### Những điều test đã chứng minh

1. Nút Lưu được nhấn qua Compose semantics.
2. Coroutine vào Repository (qua `started`).
3. Khi Repository bị chặn, UI hiển thị SavingLocal.
4. Khi test chủ động hoàn thành save, UI hiển thị SavedLocal.

**Nhưng nó chưa chứng minh Room transaction, network hay WorkManager thật chạy đúng.** Fake chỉ kiểm hành vi kết hợp UI với state. Cần test các tầng khác để chứng minh lưu dữ liệu bền.

### Vì sao không chỉ chờ waitForIdle rồi assert SavedLocal?

Khi fake đang chờ Deferred, Compose có thể đã idle ở trạng thái **SavingLocal**. `waitForIdle()` không phải lệnh “hoàn tất mọi Deferred trong mọi coroutine”.

## 14. Chọn waitUntil predicate có giới hạn và ý nghĩa

`ComposeTestRule.waitUntil(timeoutMillis) { predicate }` hữu ích khi kết quả đến từ tác vụ **Compose không tự quản lý**. Framework kiểm predicate tới khi đúng hoặc hết deadline.

Ví dụ chờ node có tag:

```kotlin
composeRule.waitUntil(timeoutMillis = 5_000) {
    composeRule.onAllNodesWithTag("save-status")
        .fetchSemanticsNodes().isNotEmpty()
}
```

**Đoạn này chỉ chờ tag tồn tại**, chưa đủ chứng minh đã lưu xong vì tag có từ trước. Tốt hơn kiểm state có ý nghĩa:

```kotlin
composeRule.waitUntil(timeoutMillis = 5_000) {
    controller.state.value == SaveUiState.SavedLocal
}
composeRule.onNodeWithText("Đã lưu trên thiết bị")
    .assertIsDisplayed()
```

### Chọn predicate bằng ưu tiên

- Khi test **UI behavior**, kiểm node/text semantics cuối cùng.
- Khi muốn xác minh **tác vụ** trước assertion UI, kiểm state Repository/ViewModel.
- Nếu cần backend ACK, kiểm trạng thái đã verify, không chỉ Text “Synced” gán tạm.
- Với màn tìm kiếm, kiểm **query/ID note/account**, không chỉ “có một item”.

### Timeout không phải sleep

`waitUntil(5_000)` có thể hoàn thành ngay khi điều kiện đúng. Con số 5.000 ms là **giới hạn tránh test treo**, không phải lệnh đợi cố định 5 giây.

Nếu timeout, kiểm: tác vụ có bắt đầu, fake đã release, dispatcher/scope đã chạy, permission/session đúng, state hiện hành và cây semantics. **Không tăng timeout vô hạn để che bug.**

## 15. Các convenience waits của Compose và vấn đề version

Một số phiên bản Compose UI Test cung cấp các hàm tiện ích như:

- `waitUntilAtLeastOneExists(matcher, timeoutMillis)`
- `waitUntilExactlyOneExists(matcher, timeoutMillis)`
- `waitUntilDoesNotExist(matcher, timeoutMillis)`
- `waitUntilNodeCount(matcher, count, timeoutMillis)`

Chúng dùng semantics matcher và thường cho thông báo lỗi hữu ích. Ví dụ khi project có API tương ứng:

```kotlin
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.waitUntilAtLeastOneExists

composeRule.waitUntilAtLeastOneExists(
    hasTestTag("saved-local"),
    timeoutMillis = 5_000
)
```

UI cần gắn `saved-local` vào node **chỉ xuất hiện khi SavedLocal thật sự**. Nếu tag nằm trên container luôn tồn tại, test có thể pass sớm. Tên/chữ ký overload phụ thuộc thư viện Compose UI Test ở project; `waitUntil { ... }` là phương án linh hoạt.

## 16. IdlingResource: báo framework khi công việc chưa xong

Khi app biết rõ điểm bắt đầu/kết thúc của một tác vụ, có thể tạo `IdlingResource` để Compose TestRule theo dõi.

```kotlin
import androidx.compose.ui.test.IdlingResource
import java.util.concurrent.atomic.AtomicInteger

class SaveTaskIdlingResource : IdlingResource {
    private val pending = AtomicInteger(0)

    override val isIdleNow: Boolean
        get() = pending.get() == 0

    fun begin() {
        pending.incrementAndGet()
    }

    fun end() {
        val remaining = pending.decrementAndGet()
        check(remaining >= 0) {
            "Mất cân bằng begin/end idling counter"
        }
    }

    fun pendingCount(): Int = pending.get()
}
```

Bọc nghiệp vụ:

```kotlin
suspend fun <T> trackedSave(
    tracker: SaveTaskIdlingResource,
    block: suspend () -> T
): T {
    tracker.begin()
    return try {
        block()
    } finally {
        tracker.end()
    }
}
```

Đăng ký tài nguyên vào test:

```kotlin
val tracker = SaveTaskIdlingResource()
composeRule.registerIdlingResource(tracker)
try {
    // Gắn tracker cho Repository/UseCase đang được kiểm thử.
    // Kích hoạt một save tự hoàn tất, rồi assert UI sau idle.
} finally {
    composeRule.unregisterIdlingResource(tracker)
}
```

### Điều kiện để tin tài nguyên này

- `AtomicInteger` hỗ trợ nhiều tác vụ đồng thời.
- `try/finally` giảm counter cả khi lỗi/cancel.
- Counter phải tăng **trước khi framework có thể kết luận đã idle**, không tăng quá muộn trong callback không được theo dõi.
- Không đếm các luồng đồng bộ vô hạn hay Worker độc lập với màn hình test; chúng có thể khiến UI test không bao giờ idle.
- Sau khi idle, vẫn assert **SavedLocal**, **Error** hoặc **SYNCED sau ACK**; resource không chứng minh thành công.

## 17. Deadlock: idling resource và fake giữ cổng

Một lỗi khó phát hiện:

```text
Test:
  register SaveTaskIdlingResource
  click Lưu
    -> tracker.begin()
    -> Repository chờ CompletableDeferred chưa release
  performClick() có thể đợi hệ thống idle
  test định gọi repository.completeSaving() ở dòng tiếp theo

Kết quả: test không đi tới dòng release.
```

### Chọn cơ chế theo mốc muốn quan sát

| Cần kiểm | Giải pháp |
| --- | --- |
| Màn Loading **trước** khi request xong | Fake gate + waitUntil/state predicate, không đặt resource busy dài hạn cho bước này |
| UI sau một request tự hoàn tất | IdlingResource được đăng ký phù hợp |
| Test điều khiển manual release | Test chủ động mở gate theo tín hiệu; không block hành động đi tới gate |
| Network chậm không cần test loading | Cho fake/server hoàn tất có kiểm soát, chờ kết quả |
| Worker chạy định kỳ hoặc stream vô hạn | Không tính toàn bộ vòng đời nó vào IdlingResource |

**Không sửa deadlock bằng tăng timeout.** Timeout chỉ khiến test lỗi muộn hơn.

### Espresso và Compose có resource khác nhau

Test Android XML/View có `androidx.test.espresso.IdlingResource` hoặc `CountingIdlingResource` đăng ký qua `IdlingRegistry`. Compose có `androidx.compose.ui.test.IdlingResource` và `ComposeTestRule.registerIdlingResource()`. Với hybrid XML/Compose, cần chọn integration phù hợp để framework test **thực sự nhận resource**, không giả định hai interface thay nhau trực tiếp.

## 18. Diagnostics từ IdlingResource khi chờ quá hạn

Nếu phiên bản Compose UI Test dùng `IdlingResource.getDiagnosticMessageIfBusy()`, có thể báo **số tác vụ pending** thay vì một lỗi “not idle” mơ hồ:

```kotlin
override fun getDiagnosticMessageIfBusy(): String? =
    if (isIdleNow) {
        null
    } else {
        "Pending tracked save tasks: ${pendingCount()}"
    }
```

Bản production không nên đưa note body, token, URL có credentials hoặc email người dùng vào diagnostic; chỉ dùng số tác vụ, event code và ID thử nghiệm đã được khử nhận dạng.

- Increment và decrement theo cùng operation.
- Nếu retry nhiều lần, xác định resource theo dõi toàn hành động hay từng attempt.
- Không giữ counter busy vĩnh viễn nếu UI đã rời màn/coroutine bị hủy.
- Không đăng ký resource cho mọi network streaming request không bao giờ kết thúc.

## 19. runTest và thời gian ảo dành cho coroutine được điều khiển

Khi muốn kiểm `delay()`, `debounce()` hoặc timeout nội bộ của ViewModel, dùng `kotlinx-coroutines-test`:

```kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class VirtualClockTest {
    @Test
    fun delayDoesNotNeedRealWaiting() = runTest {
        val observed = mutableListOf<String>()

        backgroundScope.launch {
            delay(250)
            observed += "ready"
        }

        runCurrent() // coroutine bắt đầu ở virtual t=0.
        assertEquals(emptyList<String>(), observed)

        advanceTimeBy(249)
        runCurrent()
        assertEquals(emptyList<String>(), observed)

        advanceTimeBy(1)
        runCurrent()
        assertEquals(listOf("ready"), observed)
    }
}
```

Test không phải đợi 250 ms thật vì `advanceTimeBy()` tăng **thời gian ảo**.

### Rule thay Dispatchers.Main trong JVM test

Code có `viewModelScope` thường cần thay `Dispatchers.Main` bằng TestDispatcher:

```kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.TestDispatcher
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.setMain
import org.junit.rules.TestWatcher
import org.junit.runner.Description

@OptIn(ExperimentalCoroutinesApi::class)
class MainDispatcherRule(
    private val dispatcher: TestDispatcher =
        StandardTestDispatcher()
) : TestWatcher() {
    override fun starting(description: Description) {
        Dispatchers.setMain(dispatcher)
    }

    override fun finished(description: Description) {
        Dispatchers.resetMain()
    }
}
```

Đảm bảo các TestDispatchers trong cùng test dùng **cùng TestCoroutineScheduler**. `runTest` không tự điều khiển network socket/SQLite executor hoặc OS scheduler.


## 20. Compose mainClock: điều khiển animation, không điều khiển mạng

Compose UI Test có `mainClock` để điều khiển **frame** phục vụ composition và animation. Nó không phải cùng đồng hồ với `TestCoroutineScheduler` hay WorkManager.

Một composable minh họa:

```kotlin
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun AnimatedSavedIndicator(visible: Boolean) {
    AnimatedVisibility(visible = visible) {
        Text("Đã lưu")
    }
}
```

Test kiểm frame:

```kotlin
import androidx.compose.ui.test.assertExists
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import org.junit.Rule
import org.junit.Test

class AnimatedSavedIndicatorTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun indicatorAppearsWithControlledFrames() {
        rule.mainClock.autoAdvance = false

        rule.setContent {
            AnimatedSavedIndicator(visible = true)
        }

        rule.mainClock.advanceTimeBy(500)

        rule.onNodeWithText("Đã lưu").assertExists()
    }
}
```

Với dự án thật, lựa chọn khoảng animation/frame phải gắn với **duration/transition contract** của UI. 500 ms ở đây là **tiến thời gian ảo phục vụ animation**, không phải `Thread.sleep(500)`.

### Những điều mainClock không làm

- Không trả body HTTP từ MockWebServer đang giữ latch.
- Không commit một Room transaction chạy trên executor khác.
- Không khiến WorkManager tự thỏa `NetworkType.CONNECTED`.
- Không làm `CompletableDeferred` hoàn tất nếu không ai gọi `complete()`.

Nếu animation vô hạn như spinner đang chạy, đừng đợi mọi chuyển động ngừng vĩnh viễn. Test nên quan sát trạng thái/ngữ nghĩa **SavingLocal** rồi chủ động hoàn tất fake.

## 21. Room Flow: đợi transaction và emission, không đợi số giây

Với Repository dùng Room, có hai kiểm chứng riêng:

1. **DAO transaction commit:** note và outbox được ghi đúng trong database.
2. **UI render state:** ViewModel nhận Flow/repository result và Compose cập nhật semantics.

Nếu test chỉ muốn kiểm Room, hãy đọc lại row hoặc collect Flow tới khi có giá trị đích:

```kotlin
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.withTimeout

suspend fun awaitSavedNote(
    dao: NoteDao,
    accountId: String,
    noteId: String
): NoteEntity =
    withTimeout(5_000) {
        dao.observe(accountId, noteId)
            .first { note ->
                note != null &&
                    note.saveState == "SAVED_LOCAL"
            }!!
    }
```

`NoteDao` / `NoteEntity` là các type thuộc dự án cần được định nghĩa; đoạn này là **mẫu test contract** chứ không tự tạo schema Room. `first { predicate }` đợi **emission thỏa điều kiện**, không phải Flow phải hoàn tất hẳn.

### Flow Room có thể sống suốt màn hình

Một `Flow<NoteEntity>` quan sát bằng `collectAsStateWithLifecycle()` có thể không bao giờ complete — điều đó là bình thường. **Đừng định nghĩa idle là “tất cả Flow collectors phải kết thúc”.**

### Tách local save và server ACK

- `saveState=SAVED_LOCAL`: chứng minh lưu Room xong.
- `syncState=SYNCED`: chỉ đúng sau ACK backend hợp lệ đã commit.
- `WorkInfo.State.SUCCEEDED`: chỉ nói Worker báo hoàn tất theo contract của chính Worker, **không luôn đồng nghĩa backend ACK**.

Mỗi test cần chờ đúng bằng chứng cho câu hỏi đang đặt ra.

## 22. MockWebServer: chủ động giữ HTTP response rồi giải phóng

Tầng network integration test có thể dùng `MockWebServer` để giả lập backend chậm **không dùng sleep**. Ví dụ dưới đây dùng API **MockWebServer 4.x** (`okhttp3.mockwebserver`); nhánh 5.x có package/API khác và phải đổi imports tương ứng.

```kotlin
import okhttp3.mockwebserver.Dispatcher
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.RecordedRequest
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

class HeldSaveResponseDispatcher : Dispatcher() {
    val requestArrived = CountDownLatch(1)
    val releaseResponse = CountDownLatch(1)

    override fun dispatch(
        request: RecordedRequest
    ): MockResponse {
        if (
            request.method != "POST" ||
            request.requestUrl?.encodedPath != "/v1/notes/N01"
        ) {
            return MockResponse().setResponseCode(404)
        }

        requestArrived.countDown()

        val released = releaseResponse.await(
            10,
            TimeUnit.SECONDS
        )

        return if (released) {
            MockResponse()
                .setResponseCode(200)
                .setHeader("Content-Type", "application/json")
                .setBody("""{"revision":2,"status":"ACK"}""")
        } else {
            MockResponse()
                .setResponseCode(504)
                .setBody("""{"error":"fixture timeout"}""")
        }
    }
}
```

### Kịch bản test

1. Start server giả, trỏ Retrofit/OkHttp vào `server.url("/")`.
2. Kích hoạt thao tác sync hoặc API save cần kiểm, dùng scope phù hợp (không block Android main).
3. Đợi `requestArrived.await(5, SECONDS)` trên **test thread**, chứng minh server đã nhận request.
4. Khi response bị giữ, assertion UI phải cho thấy `PendingSync` hoặc `Syncing`, **chưa Synced**.
5. Gọi `releaseResponse.countDown()`.
6. Đợi trạng thái backend ACK **thực sự được commit vào Room/Repository**, rồi kiểm UI Synced.
7. Trong `finally`, luôn release latch và `server.shutdown()` để tránh giữ thread.

**CountDownLatch.await() là cơ chế chờ theo tín hiệu**, nhưng nó block thread gọi; chỉ dùng trên server worker/test thread phù hợp, không chạy trên Android UI thread.

### Tránh deadlock khi phối hợp với IdlingResource

Nếu network call được tính busy trong IdlingResource và `performClick()` đợi idle, test không thể chạy tới dòng `releaseResponse.countDown()` ở bên dưới. Khi cần kiểm loading trong lúc giữ HTTP, dùng **gating signal + UI predicate**, không đăng ký một resource làm chặn chính đường đi tới release.

## 23. WorkManager TestDriver: thỏa constraints và initial delay có chủ đích

WorkManager có scheduler riêng: network constraints, initial delay, retry/backoff, trạng thái `ENQUEUED/RUNNING/SUCCEEDED/FAILED`. **Không đợi 10 phút thật** để kiểm một Worker có initial delay.

Thư viện `androidx.work:work-testing` hỗ trợ:

- `WorkManagerTestInitHelper.initializeTestWorkManager(context, config)`
- `WorkManagerTestInitHelper.getTestDriver(context)`
- `TestDriver.setAllConstraintsMet(workRequest.id)`
- `TestDriver.setInitialDelayMet(workRequest.id)`
- `TestDriver.setPeriodDelayMet(workRequest.id)` với periodic work phù hợp.

Ví dụ thiết lập test scheduler:

```kotlin
import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.work.Configuration
import androidx.work.Constraints
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.testing.WorkManagerTestInitHelper
import org.junit.Test
import java.util.concurrent.TimeUnit

class SyncSchedulingTest {
    @Test
    fun startSyncWithoutWaitingTenMinutes() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()

        // Test runner phải tránh WorkManager production
        // được tự khởi tạo trước helper.
        WorkManagerTestInitHelper.initializeTestWorkManager(
            context,
            Configuration.Builder().build()
        )

        val work = OneTimeWorkRequestBuilder<SyncNoteWorker>()
            .setConstraints(
                Constraints.Builder()
                    .setRequiredNetworkType(
                        NetworkType.CONNECTED
                    )
                    .build()
            )
            .setInitialDelay(10, TimeUnit.MINUTES)
            .build()

        val manager = WorkManager.getInstance(context)
        manager.enqueue(work).result.get(
            5, TimeUnit.SECONDS
        )

        val driver = requireNotNull(
            WorkManagerTestInitHelper.getTestDriver(context)
        )
        driver.setAllConstraintsMet(work.id)
        driver.setInitialDelayMet(work.id)

        // Tiếp theo chờ WorkInfo/Repository state
        // bằng điều kiện, không Thread.sleep(600_000).
        // SyncNoteWorker cần được inject fake backend.
    }
}
```

**Giới hạn ví dụ:** `SyncNoteWorker` và dependency injection của dự án chưa được khai báo ở đây. Đoạn chỉ minh họa TestDriver, **không phải một test end-to-end đầy đủ**. Cần cấu hình WorkerFactory/test dependency và assertion WorkInfo hoặc state DB.

### Chờ WorkInfo theo trạng thái

Với WorkManager có API `getWorkInfoByIdFlow()`:

```kotlin
import androidx.work.WorkInfo
import androidx.work.WorkManager
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.withTimeout
import java.util.UUID

suspend fun awaitSucceeded(
    manager: WorkManager,
    workId: UUID
): WorkInfo =
    withTimeout(10_000) {
        manager.getWorkInfoByIdFlow(workId)
            .first { info ->
                info?.state == WorkInfo.State.SUCCEEDED
            }!!
    }
```

Với Worker có thể FAILED/CANCELLED, test bền hơn nên chấm dứt sớm khi vào state terminal không mong muốn, rồi báo lý do. **Thời hạn 10.000 ms ở đây chỉ giới hạn thời gian thật**, không phải giả lập 10 giây.

### WorkInfo SUCCEEDED chưa chắc đã Synced

Một Worker có thể trả `Result.success()` vì đã park command chờ đăng nhập, hoặc không còn việc xử lý. Với N01, chỉ assert `Synced` khi **backend ACK đã commit vào Room**; WorkInfo chủ yếu xác minh cơ chế scheduler/test driver.

## 24. Ba đồng hồ và một OS scheduler là các lớp khác nhau

| Nguồn điều khiển | Công cụ | Không điều khiển trực tiếp |
| --- | --- | --- |
| Compose frame clock | `composeRule.mainClock.advanceTimeBy()` | Retrofit, WorkManager, Room I/O |
| Kotlin coroutine virtual time | `TestCoroutineScheduler.advanceTimeBy()`, `runCurrent()` | Socket/OS threads không dùng TestDispatcher |
| WorkManager test scheduler | `TestDriver` đánh dấu constraints/delay | Compose animations, HTTP server latency |
| Đồng hồ thật/OS | Timeout hữu hạn, tín hiệu latch, instrumentation | Không nên dùng sleep để đoán nghiệp vụ |

Khi thiết kế một test, **mỗi dependency phải có điểm điều khiển rõ**. Không thể thay tất cả bằng một `advanceUntilIdle()`:

- Unit test ViewModel + fake → TestCoroutineScheduler.
- Compose UI test + fake → semantics + condition.
- WorkManager scheduler test → TestDriver.
- Retrofit integration test → MockWebServer + gate.
- End-to-end test phối hợp các tầng → có thể cần nhiều công cụ, cleanup rõ và assertions theo mốc.

## 25. Khi nào thật sự cần waitForIdle?

Không phải sau **mỗi** dòng test.

- Compose TestRule thường tự đồng bộ với Compose trước các thao tác semantics.
- Nếu state đã cập nhật ngay qua Compose, `assertIsDisplayed()` sau click thường không cần explicit `waitForIdle()`.
- Nếu dữ liệu đến từ external async, `waitForIdle()` **không đủ**; thêm wait theo predicate hoặc IdlingResource.
- Nếu cần kiểm một biến sau khi Compose idle, `runOnIdle { ... }` có thể phù hợp.
- Nếu cần kiểm frame animation, dùng mainClock.
- Nếu app có infinite spinner, đừng chờ “mọi animation kết thúc” mới assert text state.

Sai:

```kotlin
while (!isSaved) {
    composeRule.runOnIdle {
        // kiểm thử rồi lặp không giới hạn
    }
}
```

Vòng lặp này có thể spin, dùng CPU hoặc treo. Thay bằng `waitUntil(timeoutMillis) { condition }`, một Deferred/Flow có tín hiệu hoặc cấu hình IdlingResource đúng.


## 26. Test đường lỗi không cần chờ đến khi timeout thật

Một trạng thái `Error` cũng là kết quả bất đồng bộ phải được đưa về bằng **tín hiệu có kiểm soát**. Fake Repository ở mục 11 có `failSaving()`; ta có thể chủ động cho coroutine đang chờ thất bại và assert Compose.

```kotlin
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import org.junit.After
import org.junit.Rule
import org.junit.Test
import java.io.IOException

class SaveFailureComposeTest {
    @get:Rule
    val rule = createComposeRule()

    private val scope = CoroutineScope(
        SupervisorJob() + Dispatchers.Main.immediate
    )

    @After
    fun tearDown() {
        scope.cancel()
    }

    @Test
    fun showsErrorAfterControlledFailure() {
        val repository = ControlledNoteSaveRepository()
        val controller =
            NoteSaveCoordinator(repository, scope, "A", "N01")

        rule.setContent {
            val state by controller.state.collectAsState()
            NoteSaveScreen(
                state = state,
                onSave = { controller.save() }
            )
        }

        rule.onNodeWithTag("save-button").performClick()

        rule.waitUntil(timeoutMillis = 5_000) {
            repository.started.isCompleted
        }

        rule.onNodeWithText("Đang lưu trên thiết bị…")
            .assertIsDisplayed()

        repository.failSaving(IOException("fake storage error"))

        rule.waitUntil(timeoutMillis = 5_000) {
            controller.state.value == SaveUiState.Error
        }

        rule.onNodeWithText("Không thể lưu. Hãy thử lại.")
            .assertIsDisplayed()
    }
}
```

### Lỗi cục bộ và lỗi server khác nhau

`IOException` ở đây là **lỗi giả lập Repository local save** để kiểm UI Error. Một lỗi HTTP 503 khi đồng bộ **sau khi đã lưu thành công vào Room** không nên làm UI báo “Lưu trên thiết bị thất bại”. Khi đó trạng thái hợp lý là `SavedLocal + PendingSync` hoặc `RetryingSync`.

Vì vậy trong test thật phải phân biệt nguồn lỗi trước khi chọn assertion.

## 27. Kiểm thử cancellation và trạng thái khi rời màn

Nếu người dùng rời màn khi N01 đang lưu, behavior phụ thuộc product contract:

- Một coroutine lưu **chưa commit** có thể bị hủy nếu được scope theo màn.
- Một transaction quan trọng đã bắt đầu có thể cần hoàn tất ở Repository/app scope đúng thiết kế.
- Hủy coroutine **không đảm bảo rollback một request đã được gửi tới server** hoặc một worker đã enqueue.
- Nếu state cập nhật sau khi user đổi account, cần chặn response thuộc phiên cũ ở điểm commit.

Test cancellation của `NoteSaveCoordinator`:

```kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class CancelSaveTest {
    @Test
    fun cancelDoesNotClaimSavedLocal() = runTest {
        val repository = ControlledNoteSaveRepository()
        val controller = NoteSaveCoordinator(
            repository, backgroundScope, "A", "N01"
        )

        val job = controller.save()
        runCurrent()
        assertEquals(
            SaveUiState.SavingLocal,
            controller.state.value
        )

        job.cancel()
        runCurrent()

        assertTrue(job.isCancelled)
        // Ví dụ hiện tại không có Canceled state; hợp đồng test
        // chỉ yêu cầu KHÔNG báo SavedLocal sai.
        assertTrue(
            controller.state.value != SaveUiState.SavedLocal
        )
    }
}
```

**Không coi đây là test UX cancellation hoàn chỉnh:** coordinator minh họa giữ state SavingLocal nếu job bị hủy. Production cần quyết định chuyển về Editing/Canceled, hủy nút loading và bảo toàn dữ liệu cục bộ; thêm test theo contract đó.

### Cancellation không thay IdlingResource finally

Nếu code dùng tracker, lệnh `end()` vẫn phải chạy trong `finally` khi coroutine bị hủy. Nếu không, mọi test sau đều thấy “busy” vĩnh viễn và timeout ở điểm không liên quan.

## 28. Session A → B: phản hồi đến muộn không được lộ ghi chú

Giả sử A bấm Lưu N01, sau đó logout. B đăng nhập trên cùng thiết bị; network hoặc Room callback của A có thể hoàn tất sau khi B đã vào màn mới.

Một lớp UI chỉ chờ `isIdleNow` không giải quyết được **stale ownership**. Cần guard theo session generation và owner:

```kotlin
data class SessionSnapshot(
    val accountId: String,
    val generation: Long
)

data class SaveRequestContext(
    val session: SessionSnapshot,
    val noteId: String
)

fun canCommitToCurrentUi(
    request: SaveRequestContext,
    activeSession: SessionSnapshot?,
    activeNoteId: String?
): Boolean =
    activeSession == request.session &&
        activeNoteId == request.noteId
```

### Test logic thuần

```kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class SessionGuardTest {
    @Test
    fun resultOfAIsDiscardedAfterBLogin() {
        val a = SessionSnapshot("A", generation = 10)
        val b = SessionSnapshot("B", generation = 11)
        val request = SaveRequestContext(a, "N01")

        assertTrue(canCommitToCurrentUi(request, a, "N01"))
        assertFalse(canCommitToCurrentUi(request, b, "N01"))
        assertFalse(canCommitToCurrentUi(request, null, null))
    }

    @Test
    fun sameAccountNewGenerationStillInvalidatesOldResult() {
        val aOld = SessionSnapshot("A", 10)
        val aNew = SessionSnapshot("A", 12)
        val request = SaveRequestContext(aOld, "N01")

        assertFalse(
            canCommitToCurrentUi(request, aNew, "N01")
        )
    }
}
```

**Ý nghĩa:** nếu request đã hoàn tất trong phiên A cũ, một lần B login hoặc A login lại ở generation mới không làm response đó thành hợp lệ.

### Với Room và WorkManager

- Room query phải có **account scope**, không dùng `noteId` riêng làm khóa nếu có thể trùng giữa các account.
- Backend kiểm quyền ghi N01, không tin `accountId` do client tự khai.
- WorkManager không dùng token B gửi outbox của A.
- UI mới không hiển thị title/body hoặc thông báo lưu thành công của A.
- Trong test có gate, cho kết quả của A đến **sau** khi B đã đăng nhập, rồi assert UI B không thay đổi.
- Nếu background sync của A vẫn được phép chạy theo policy, kết quả cập nhật **store của A** chứ không chèn vào StateFlow/cached result đang phục vụ B.

**UI idling đúng không chứng minh account isolation đúng.** Cả hai bất biến cần được test riêng.

## 29. Tự định nghĩa kết quả cuối rõ ràng để tránh false positive

Một test có thể pass sai vì predicate quá yếu:

```kotlin
// SAI: spinner có thể biến mất do Error, SignedOut hoặc
// màn hình bị điều hướng đi, không nhất thiết save thành công.
rule.waitUntil(5_000) {
    rule.onAllNodesWithTag("loading-spinner")
        .fetchSemanticsNodes().isEmpty()
}
```

Tốt hơn:

```kotlin
rule.waitUntil(timeoutMillis = 5_000) {
    controller.state.value == SaveUiState.SavedLocal
}

rule.onNodeWithText("Đã lưu trên thiết bị")
    .assertIsDisplayed()
```

Đối với sync:

```text
WorkInfo SUCCEEDED
  AND backend ACK for command C01 was verified
  AND Room note N01 account A has syncState=SYNCED
  AND Compose renders Synced for A/N01
```

Tùy test level, không nhất thiết assert cả bốn trong một test. Nhưng **tên test phải khớp với bằng chứng**. Nếu chỉ test UI bằng fake, tên như `showsSyncedWhenVerifiedStateArrives` chính xác hơn `syncsBackendEndToEnd`.

### Diagnostic trong thông báo thất bại

Khi timeout, ghi:

- `accountId` dạng nhãn giả của fixture (không email thật).
- `noteId` giả N01.
- State cuối `SavingLocal/PendingSync/Error`.
- Số job đang pending trong tracker.
- Số request HTTP server giả đã nhận.
- WorkInfo state và retry count nếu test Worker.
- Semantics tree/ảnh test ở môi trường dữ liệu giả nếu cần.

Không dump token, nội dung nhạy cảm, raw HTTP Authorization header hoặc file riêng tư vào CI logs.

## 30. Ma trận kiểm thử từng tầng và những tình huống race

| ID | Tầng chính | Kích hoạt | Điều kiện assert |
| --- | --- | --- | --- |
| T01 | JVM coroutine | Fake chưa được release | `SavingLocal`, chưa `SavedLocal` |
| T02 | JVM coroutine | Complete fake save | `SavedLocal` |
| T03 | Compose UI | Nhấn nút Lưu | Node trạng thái đang lưu xuất hiện |
| T04 | Compose UI | Fake complete | Node “Đã lưu trên thiết bị” hiển thị |
| T05 | Compose UI | Fake ném lỗi | Node Error xuất hiện, không báo SavedLocal |
| T06 | Coroutine | Hủy Job trước khi fake complete | Không báo SavedLocal sai |
| T07 | Compose animation | Chuyển trạng thái có AnimatedVisibility | Bơm frame bằng `mainClock` |
| T08 | Flow/Room | Ghi transaction thành công | DAO trả row đúng account và outbox |
| T09 | MockWebServer | Giữ HTTP response bằng latch | Chưa báo Synced |
| T10 | MockWebServer | Giải phóng response ACK | Repository/Room chuyển `SYNCED` |
| T11 | WorkManager | Work có network constraint | TestDriver chủ động thỏa constraint |
| T12 | WorkManager | Work có initial delay | TestDriver bỏ delay cho fixture |
| T13 | WorkManager | Worker trả success nhưng park command | Không tự báo server ACK |
| T14 | Session | A logout khi save đang chờ | Response A không đổi UI B |
| T15 | Flow/debounce | User nhập nhanh | Virtual time kiểm emission đúng |
| T16 | IdlingResource | Save tự hoàn thành | Counter về 0 và UI state đúng |
| T17 | IdlingResource | Save ném lỗi/cancel | `finally` giảm counter |
| T18 | Compose | User xóa field/chuyển màn | Không hiển thị trạng thái stale |
| T19 | HTTP | Retry sau timeout | Không commit sai, kết quả đúng ở mốc có ACK |
| T20 | CI | Chạy nhiều lần/máy chậm | Không phụ thuộc sleep hoặc network production |

### Chọn test case ít nhất nhưng có sức phát hiện lỗi

Một bộ test nhỏ mà tốt nên có **T01, T02, T04, T05, T10, T11, T14 và T17**. Các ca khác mở rộng khi tính năng có animation, retry, debounce hoặc nhiều nguồn dữ liệu.

Mỗi ca chỉ nên có **một điểm bất định được kiểm soát**; càng phụ thuộc nhiều hệ thống thật trong một test, càng khó xác định lỗi thuộc Compose, Room, WorkManager hay backend.

## 31. Bài thực hành: Lưu N01 không chờ thời gian cố định

### Dữ kiện chung

Ứng dụng sổ tay Android giả định:

| Thành phần | Giá trị |
| --- | --- |
| Người dùng | **A**, đã đăng nhập |
| Note | **N01** |
| Nội dung giả | “Kiểm tra lưu ngoại tuyến” |
| Nút | **Lưu ghi chú** |
| UI state khi bắt đầu | `Editing` |
| UI state ngay sau click | `SavingLocal` |
| Khi Repository local commit | `SavedLocal` |
| Outbox command | `C01` ở trạng thái `PENDING` sau local save |
| Server ACK | Chỉ có nếu HTTP response đã verify và được commit vào Room |
| WorkManager | Đồng bộ C01 khi có điều kiện thích hợp |
| Fake Repository | Có `started` và `permissionToFinish` bằng CompletableDeferred |
| Compose test | Có `save-button` và `save-status` tags |
| Tài khoản B | Một account khác trên cùng máy, không được xem N01 của A |

**Các tình huống A–L độc lập.** Mỗi câu quay về dữ kiện chung trừ khi nêu thay đổi riêng; không cộng dồn logout, lỗi, release gate hoặc ACK giữa các câu. Tất cả dữ liệu đều là minh họa, không dùng ghi chú/tài khoản thật.

### Câu A — sleep một giây

Test bấm Lưu, `Thread.sleep(1000)` rồi assert SavedLocal. Vì sao cách này có thể fail trên CI dù app đúng và có thể làm suite chậm?

### Câu B — waitForIdle

Test bấm Lưu, fake Repository vẫn chờ Deferred. `composeRule.waitForIdle()` trả về. Có được kết luận local save đã commit không?

### Câu C — trạng thái loading

Muốn chứng minh màn `SavingLocal` đã xuất hiện **trước khi lưu xong**, test nên kiểm và điều khiển những tín hiệu nào?

### Câu D — hoàn tất fake

Test đã thấy Loading. Cần thao tác gì để chuyển sang SavedLocal và chờ assertion mà không sleep?

### Câu E — lỗi lưu

Fake ném `IOException` sau khi test mở gate. Test cần assert state/UI nào? Có nên nhầm với HTTP sync 503 sau khi Room đã commit không?

### Câu F — idling deadlock

Một IdlingResource vẫn busy cho tới khi fake được release, nhưng `performClick()` có thể chờ idle trước khi return. Lệnh release đặt sau `performClick()` có chạy được không? Sửa thiết kế thế nào?

### Câu G — mainClock

Muốn test `AnimatedVisibility` chuyển trạng thái trong 300ms, nên dùng `mainClock.advanceTimeBy()` hay `Thread.sleep()`? Việc đó có tự giúp Retrofit trả HTTP response không?

### Câu H — WorkManager delay

SyncNoteWorker có `setInitialDelay(10, MINUTES)` và đòi network. Muốn test scheduler nhanh, có cần đợi 10 phút thật không? Dùng API nào?

### Câu I — server ACK bị giữ

MockWebServer đã nhận POST của C01 nhưng `releaseResponse` chưa mở. Room có C01=PENDING. UI được phép hiển thị “Đã đồng bộ” chưa? Sau khi mở latch cần chờ điều kiện gì?

### Câu J — chỉ đợi Flow complete

Room DAO trả `Flow<NoteEntity>` được collect suốt màn. Test muốn “đợi Flow complete” mới assert ghi chú. Có đúng không? Nên chờ gì?

### Câu K — đổi tài khoản

A bấm Lưu N01, rồi logout/B login trước khi fake trả. Result của A về muộn. Test cần chứng minh gì, ngoài việc tất cả idling counters đã về 0?

### Câu L — callback chậm từ HTTP

Một integration test sử dụng `runTest.advanceTimeBy(10_000)` để ép MockWebServer trả body đang bị giữ bằng latch. Cách này đúng không? Nếu không, phải dùng tín hiệu nào?

## 32. Đáp án tự đối chiếu

| Câu | Đáp án |
| --- | --- |
| **A** | `sleep` chỉ chờ thời gian thật; máy chậm có thể chưa commit, máy nhanh vẫn chờ thừa. Dùng fake gate/condition wait. |
| **B** | **Không.** Compose idle chỉ nói UI đã rảnh theo những nguồn được theo dõi; Deferred của Repository có thể còn chờ. |
| **C** | Cho click chạy, đợi `repository.started.isCompleted`, giữ `permissionToFinish` chưa complete và assert `SavingLocal` semantics. |
| **D** | Gọi `repository.completeSaving()`, rồi `waitUntil` state/semantics SavedLocal với timeout hữu hạn. |
| **E** | Assert Error và thông điệp thử lại; HTTP 503 **sau khi local save thành công** thuộc PendingSync/RetryingSync, không phải lỗi Room save. |
| **F** | Có thể **deadlock** vì test thread không tới dòng release. Test loading bằng gate + điều kiện, hoặc dùng IdlingResource chỉ khi tác vụ tự kết thúc/được release từ tác nhân độc lập. |
| **G** | Dùng `mainClock.advanceTimeBy()` để tiến frame ảo; **không** điều khiển Retrofit/socket hoặc WorkManager. |
| **H** | Không. `WorkManagerTestInitHelper` + `TestDriver.setAllConstraintsMet()` / `setInitialDelayMet()`; chờ WorkInfo/DB state theo điều kiện. |
| **I** | **Chưa.** C01 còn PENDING. Sau mở latch phải xác minh ACK và commit Room `SYNCED` rồi mới assert UI Synced. |
| **J** | **Sai.** Room Flow có thể không bao giờ complete. Dùng `first { trạng thái đích }` hoặc waitUntil trên state UI. |
| **K** | Result A **không** được render hoặc ghi sang scope B; cần session/account/generation guard, không chỉ idle counter. |
| **L** | **Sai.** TestCoroutineScheduler không điều khiển socket hoặc CountDownLatch. Dùng `releaseResponse.countDown()` và condition wait/HTTP await với timeout. |

### Bài tập lập trình mở rộng

1. Viết `ControlledNoteSaveRepository` có hai tín hiệu started/complete.
2. Test `NoteSaveCoordinator` bằng `runTest` và `runCurrent()`.
3. Viết Compose UI test assert Loading trước release và SavedLocal sau release.
4. Test Error, cancellation và retry từ một fake riêng.
5. Thêm `SaveTaskIdlingResource` vào một luồng async tự hoàn tất, kiểm counter cân bằng.
6. Viết một test cố ý gây deadlock idling + gate để nhận diện nguyên nhân, rồi **sửa** bằng thay chiến lược đồng bộ (không giữ test treo).
7. Dùng MockWebServer giữ response sync C01, assert Pending rồi mới ACK.
8. Test WorkManager TestDriver thỏa constraint/delay và assert WorkInfo.
9. Viết Room integration test đợi row/outbox bằng Flow predicate.
10. Test account A → B khi callback A về muộn.
11. Kiểm animation bằng mainClock; đo không có sleep thật.
12. Chạy bộ test lặp nhiều lần với dữ liệu giả và tài nguyên cleanup đúng.

**Tiêu chí đạt:** kết quả test dựa trên sự kiện/điều kiện được chứng minh, không dựa trên một số mili giây đoán trước; khi dependency chưa hoàn tất UI không được báo thành công, khi hoàn tất đúng mốc UI chuyển trạng thái hợp lệ.

## 33. Lỗi phổ biến và cách sửa

| Sai lầm | Hậu quả | Khắc phục |
| --- | --- | --- |
| Dùng `Thread.sleep(2000)` sau mọi click | Flaky, chậm | WaitUntil/IdlingResource/fake gate |
| Tăng sleep sau khi CI fail | Che race, suite chậm hơn | Xác định tín hiệu hoàn tất đúng |
| `waitForIdle()` = mọi HTTP/Room đã xong | Assert quá sớm | Theo dõi external async riêng |
| Chỉ assert spinner biến mất | Có thể Error/logout/cancel | Assert state đích cùng account/note |
| `assertExists()` thay vì hiển thị | Node có nhưng chưa nhìn thấy | Dùng `assertIsDisplayed()` phù hợp |
| Dùng raw text dễ đổi làm mọi selector | Test khó bảo trì/localization | TestTag + semantics có ý nghĩa |
| Gắn tag SavedLocal cho parent luôn tồn tại | Test pass giả | Tag chỉ xuất hiện khi state đúng |
| Gắn IdlingResource cho stream vô hạn | Test không idle | Theo dõi đúng tác vụ hữu hạn |
| Idling counter không giảm khi lỗi | Các test sau treo | `try/finally` |
| Fake chờ gate + IdlingResource chặn click | Deadlock | Tách test Loading và test hoàn tất |
| Dùng `advanceTimeBy()` cho socket | Không có tác dụng | MockWebServer/latch |
| Dùng Compose mainClock cho WorkManager | Không có tác dụng | TestDriver |
| Dùng WorkManager SUCCEEDED = backend ACK | Có thể báo Synced sai | Xác minh state nghiệp vụ trong Room |
| Chờ Flow Room complete | Flow có thể sống mãi | `first { predicate }` |
| Room DAO chạy chưa commit mà UI báo Saved | Test/UX sai | Repository suspend đến commit |
| Bỏ qua `CancellationException` | Hủy bị hiển thị thành Error | Ném lại cancellation |
| Assert ngay sau `complete()` trong unit test | Coroutine chưa resume | `runCurrent()` |
| Assert ngay sau mở HTTP latch | Response chưa được client xử lý | Chờ HTTP/Repository state |
| Không dùng timeout | Test có thể treo mãi | Timeout hữu hạn + diagnostics |
| Timeout quá ngắn trên mọi thiết bị | Lỗi CI môi trường | Đặt deadline hợp lý, không sleep |
| Không cleanup MockWebServer | Treo thread/port | Release latch + shutdown finally |
| Không hủy scope test | Rò coroutine, ảnh hưởng test sau | Dispose/cancel trong teardown |
| Dùng account A result dưới B | Lộ nội dung riêng tư | Session generation + owner guard |
| Gọi production backend trong UI test | Không tái lập | Fake/MockWebServer local |
| Ghi token/note thật trong test logs | Rủi ro riêng tư | Fixture giả + redacted diagnostics |

## 34. Checklist nghiệm thu kỹ thuật

- [ ] Có mô tả rõ thao tác bất đồng bộ và kết quả nghiệp vụ mong đợi.
- [ ] Tách trạng thái SavedLocal khỏi server SYNCED.
- [ ] Không dùng `Thread.sleep()` để đoán save/network đã xong.
- [ ] Compose tests dùng semantics hợp lý và test tags có ý nghĩa.
- [ ] Đã phân biệt `assertExists()` với `assertIsDisplayed()`.
- [ ] Có test Loading **trước khi** dependency hoàn thành.
- [ ] Fake có tín hiệu started và release có kiểm soát.
- [ ] Test unit coroutine dùng TestScheduler và `runCurrent()`.
- [ ] Test delay/debounce dùng virtual time, không chờ thật.
- [ ] Test ViewModel có dispatcher injection hoặc MainDispatcherRule khi cần.
- [ ] Tất cả TestDispatchers trong một unit test dùng scheduler nhất quán.
- [ ] `waitUntil()` có điều kiện đủ mạnh và timeout hữu hạn.
- [ ] Nếu dùng IdlingResource, counter begin/end cân bằng và được unregister.
- [ ] Không đặt IdlingResource làm deadlock với fake/server gate.
- [ ] Test xử lý Error/Cancel không làm giả SavedLocal.
- [ ] MockWebServer có gate riêng, timeout và cleanup trong finally.
- [ ] HTTP response được mở theo tín hiệu, không dựa delay ngẫu nhiên.
- [ ] Backend ACK được kiểm rồi commit Room trước UI Synced.
- [ ] Room Flow được chờ tới giá trị đích, không đợi complete vô hạn.
- [ ] WorkManager tests dùng TestDriver khi cần constraints/delay.
- [ ] WorkInfo test phân biệt kết quả scheduler và kết quả nghiệp vụ.
- [ ] Compose mainClock chỉ dùng cho frame/animation.
- [ ] Test không nhầm Compose clock với coroutine/WorkManager/HTTP.
- [ ] UI state có account/note/session generation phù hợp.
- [ ] Result thuộc A không hiện trong phiên B khi đến muộn.
- [ ] Khi user rời màn, coroutine/callback không cập nhật UI stale.
- [ ] Không có note body/token thực trong fixtures hoặc CI logs.
- [ ] Assertion rõ ràng theo state, không chỉ “spinner biến mất”.
- [ ] Test cleanup server, resources, scopes và DB test riêng từng case.
- [ ] Có diagnostics giúp biết pending tasks/state khi deadline hết.
- [ ] Test có mức JVM, Compose instrumentation và data integration hợp lý.
- [ ] Không tuyên bố production/QA hoàn tất chỉ vì Markdown đã được ghi.

## 35. Ghi nhớ

- **Không đợi thời gian cố định để đoán trạng thái bất đồng bộ**: đợi sự kiện hoặc điều kiện nghiệp vụ quan sát được.
- **Compose idle không bảo đảm Room/Retrofit/WorkManager đã hoàn tất**; chọn cơ chế đồng bộ đúng tầng.
- **CompletableDeferred là cổng test chủ động** để kiểm cả Loading và completion một cách xác định.
- **runTest/TestCoroutineScheduler** điều khiển coroutine dùng dispatcher test; **Compose mainClock** điều khiển frame/animation.
- **IdlingResource** thông báo task đang bận, cần tăng/giảm cân bằng và tránh chặn chính lệnh release của test.
- **MockWebServer + latch** cho phép giữ/giải phóng response HTTP, không dựa `sleep`.
- **WorkManager TestDriver** giúp thỏa constraints/initial delay mà không đợi scheduler thật.
- **Flow Room có thể không bao giờ complete**; đợi emission có giá trị đích.
- **SavedLocal khác SYNCED**: chỉ có ACK backend phù hợp mới chứng minh đồng bộ đã xong.
- **Dữ liệu trả muộn cần đúng account/session generation**, không tự chèn ghi chú của A vào B.
- **Timeout là hàng rào an toàn**, không phải tín hiệu “việc chắc đã hoàn tất”.
- **Test đáng tin có trigger, dependency, condition, cleanup và assertion rõ ràng**, không chỉ là một khoảng chờ dài.

### Tài liệu tham khảo

- [Android Developers — Testing Jetpack Compose](https://developer.android.com/develop/ui/compose/testing): Compose UI tests, semantics, rule và đồng bộ.
- [Android Developers — Synchronization in Compose tests](https://developer.android.com/develop/ui/compose/testing/synchronization): `waitForIdle`, `waitUntil`, IdlingResource và test clock.
- [Android Developers — Compose testing APIs](https://developer.android.com/reference/kotlin/androidx/compose/ui/test/junit4/ComposeTestRule): ComposeTestRule và thao tác trên semantics.
- [Android Developers — Testing Kotlin coroutines](https://developer.android.com/kotlin/coroutines/test): `runTest`, TestDispatcher, TestCoroutineScheduler và virtual time.
- [Kotlin Coroutines — CompletableDeferred](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines/-completable-deferred/): tín hiệu hoàn tất được kiểm soát.
- [Android Developers — WorkManager testing](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing): `WorkManagerTestInitHelper`, TestDriver, WorkerFactory.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): trạng thái tác vụ và constraints.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): transaction, DAO và Flow.
- [Android Developers — UI layer architecture](https://developer.android.com/topic/architecture/ui-layer): ViewModel và UI state.
- [Android Developers — StateFlow/SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): quan sát bất đồng bộ theo lifecycle.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/mockwebserver/): HTTP fixture, Dispatcher và RecordedRequest.
- [Android Developers — Espresso Idling Resources](https://developer.android.com/training/testing/espresso/idling-resource): đồng bộ tác vụ ngoài View framework.
- [Android Developers — Test your app](https://developer.android.com/training/testing): phân tầng unit/instrumentation/integration tests.
