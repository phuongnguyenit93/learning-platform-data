# Kiểm thử ViewModel theo chuỗi UI state có thể quan sát

Một màn ghi chú Android dùng **ViewModel** và **StateFlow** có thể đi qua các trạng thái: đang khởi tạo phiên, đang tải dữ liệu, hiển thị danh sách, đang làm mới, lỗi nhưng vẫn giữ nội dung cũ, hoặc yêu cầu đăng nhập lại. Nếu test chỉ đọc `viewModel.uiState.value` sau khi mọi coroutine đã chạy xong, nó có thể bỏ sót những lỗi mà người dùng nhìn thấy: spinner không bao giờ xuất hiện, lỗi làm mất bản nháp, dữ liệu tài khoản A chớp lên khi B vừa đăng nhập, hoặc kết quả của request cũ ghi đè lên state mới.

Bài **“Kiểm thử ViewModel theo chuỗi UI state có thể quan sát”**, thuộc chương **Chiến lược kiểm thử** của dịch vụ **ANDROID_APPLICATION_DEVELOPMENT**, hướng dẫn kiểm tra **dòng thời gian các giá trị phát ra** từ ViewModel. Ví dụ dùng **Kotlin Coroutines, `StateFlow`, `kotlinx-coroutines-test`, Turbine, Jetpack Compose, Room** và các tình huống offline/sync với **WorkManager**.

**Thông điệp quan trọng:** kiểm thử ViewModel không có nghĩa phải xác nhận mọi dòng gán biến nội bộ, cũng không phải ép `StateFlow` phát mọi giá trị trung gian. Hãy xác định **những chuyển trạng thái nào là hợp đồng quan sát được**, điều khiển thời điểm hoàn tất tác vụ bất đồng bộ, rồi xác nhận UI không hiển thị dữ liệu sai trong mọi nhánh quan trọng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **UI state lâu dài**, **UI event/side effect một lần** và **trạng thái nghiệp vụ trong Room**.
2. Viết hợp đồng trạng thái bằng sealed type/data class với bất biến (invariant) rõ ràng.
3. Chuyển yêu cầu sản phẩm thành **chuỗi state kỳ vọng**, không chỉ một kết quả cuối.
4. Hiểu `StateFlow` là hot, có initial value, replay một giá trị gần nhất và **conflate** các cập nhật nhanh.
5. Sử dụng `runTest`, `StandardTestDispatcher`, `runCurrent`, `advanceUntilIdle` và `advanceTimeBy` có chủ đích.
6. Tạo `MainDispatcherRule` để test code sử dụng `viewModelScope`/`Dispatchers.Main`.
7. Dùng Turbine `awaitItem()`, `expectNoEvents()`, `cancelAndIgnoreRemainingEvents()` đúng ngữ nghĩa.
8. Thiết kế fake repository **điều khiển được điểm treo/hoàn tất** của request.
9. Kiểm tra Loading → Ready, Loading → Error, Ready → Refreshing → Ready/Error theo observable contract.
10. Chứng minh request cũ bị hủy, kết quả tới muộn không mở ghi chú của tài khoản khác.
11. Kiểm tra filtering, empty state, login/logout, offline, permission/session và retry.
12. Phân biệt việc test `StateFlow`, `SharedFlow`, Room `Flow` và `WorkInfo`.
13. Hiểu `SharingStarted.WhileSubscribed`, lifecycle của collector và nguyên nhân test không nhận emission.
14. Kiểm tra Compose rendering bằng UI tests mà không lẫn vào test logic ViewModel.
15. Viết ma trận kiểm thử, bài thực hành và checklist chống flaky tests trước khi phát hành.

## 2. Tình huống xuyên suốt

Ứng dụng **StudyNotes** lưu ghi chú trong Room, đồng bộ với server khi có mạng. Người học có hai tài khoản **A** và **B**:

| Khóa | Nội dung ví dụ |
|---|---|
| `A/N42` | “Kotlin Flow” |
| `A/N43` | “Room DAO” |
| `B/N42` | “WorkManager” |

Người học mở màn danh sách ghi chú, bật bộ lọc, kéo để làm mới và có thể chuyển tài khoản. **Không được** dùng noteId N42 của A để hiển thị nội dung B/N42 khi hai ID trùng nhau. Khi offline, Room giữ nội dung đã commit và bản nháp chưa đồng bộ; lỗi network không được tự xóa dữ liệu cục bộ.

Ở giai đoạn đầu, ta dùng một repository giả định trả danh sách theo lời gọi `suspend` để minh họa các state transitions. Ở phần sau, bài mở rộng sang repository Room/Flow có subscription liên tục. Hai cấu trúc này **khác nhau về cách phát trạng thái**; không được lấy kết quả test của một hàm suspend rồi suy ra mọi emission của pipeline Flow thật.

### 2.1. Các kịch bản độc lập

- **K1 – tải thành công:** Checking → Loading(A) → Ready(A).
- **K2 – lỗi tải:** Checking → Loading(A) → LoadFailed(A).
- **K3 – refresh lỗi:** Ready(A, dữ liệu cũ) → Ready(A, refreshing=true) → Ready(A, refreshing=false, notice=“Không thể làm mới”).
- **K4 – chuyển account:** request A đang chờ; B đăng nhập; response A về muộn; màn chỉ được hiển thị B.
- **K5 – đăng xuất:** Ready(A) → SignedOut và không được render nội dung A trong graph bảo vệ.
- **K6 – Room offline:** đã có cache A/N42, mạng lỗi; nội dung A tiếp tục hiển thị nếu offline policy cho phép.

Các kịch bản là **fixture riêng**. Không kết hợp “B đăng nhập”, “A bị revoke”, “note xóa” và “offline” thành một kết quả giả định duy nhất trừ khi bài test mô tả cụ thể thứ tự sự kiện.

## 3. UI state là ảnh chụp màn hình logic, không phải nhật ký thao tác

Một giá trị `UiState` trả lời: **“Nếu UI được render ngay bây giờ, nó nên hiển thị gì?”**

Ví dụ:

~~~kotlin
sealed interface NotesUiState {
    data object Bootstrapping : NotesUiState
    data object SignedOut : NotesUiState

    data class Loading(
        val accountId: String
    ) : NotesUiState

    data class Ready(
        val accountId: String,
        val notes: List<NotePreview>,
        val refreshing: Boolean = false,
        val notice: String? = null
    ) : NotesUiState

    data class LoadFailed(
        val accountId: String,
        val message: String
    ) : NotesUiState
}

data class NotePreview(
    val noteId: String,
    val title: String
)
~~~

Một màn Ready có thể có `notes.isEmpty()` để hiển thị empty placeholder thay vì buộc tạo thêm một trạng thái Empty. Đây là **lựa chọn thiết kế**: nếu empty và content thực sự có hành vi loại trừ nhau, có thể dùng sealed subtype. Điều quan trọng là **các trường mô tả đủ nội dung cần render và bất biến dễ test**.

### 3.1. Các bất biến của màn

| Trạng thái | Bất biến |
|---|---|
| Bootstrapping | Chưa render nội dung ghi chú private của account cũ |
| SignedOut | Không render note của A/B |
| Loading(A) | Chưa render dữ liệu của B trong luồng load A |
| Ready(A) | Mọi note được lấy trong scope account A |
| Ready(A, refreshing=true) | Giữ nội dung A đang có, hiển thị tín hiệu refresh |
| Ready(A, notice≠null) | Lỗi refresh không xóa danh sách cũ |
| LoadFailed(A) | Có đường Retry; không bịa Ready từ dữ liệu không tồn tại |

### 3.2. Không phải mọi thứ đều là UI state

“Đi đến màn chi tiết N42”, “hiển thị snackbar một lần” và “mở system picker” là **hiệu ứng/sự kiện**. Có thể mô hình hóa chúng bằng trạng thái có ID và acknowledgment hoặc một event channel/SharedFlow có thiết kế lifecycle rõ. Đừng test một lần navigate bằng cách kỳ vọng `UiState.Ready` sẽ phát lại mỗi lần nhấn nút.

### 3.3. Room là nguồn sự thật dữ liệu, UI state là phép chiếu

Room giữ ghi chú đã commit và trạng thái sync; ViewModel biến dữ liệu đó thành màn hình. Test repository/DAO chứng minh Room query đúng, còn test ViewModel chứng minh **state transition và account guard**. Hai bài test bổ sung nhau, không thay thế nhau.

## 4. Từ yêu cầu sản phẩm tới chuỗi state kỳ vọng

Với yêu cầu “kéo để refresh nhưng không làm mất ghi chú đang xem”, test nên mô tả **giá trị quan sát được**:

~~~text
Given:
  Account A đang active.
  Màn có [N42, N43].

When:
  User kéo để làm mới.
Then (trong khi request còn chờ):
  Ready(A, [N42, N43], refreshing=true, notice=null)

When:
  Server trả thành công [N42, N43, N44].
Then:
  Ready(A, [N42, N43, N44], refreshing=false, notice=null)
~~~

Nhánh lỗi có hợp đồng khác:

~~~text
Given:
  Ready(A, [N42, N43]).
When:
  User refresh; backend timeout.
Then:
  Ready(A, [N42, N43], refreshing=false,
        notice="Không thể làm mới")
  Không quay về Loading toàn màn.
  Không xóa bản nháp Room.
~~~

### 4.1. Kiểm thử cả trạng thái trung gian

Nếu chỉ assert giá trị cuối `Ready(A, [N42, N43, N44])`, bạn không biết UI có từng xóa danh sách khi refresh hay không. Trong test, giữ request ở trạng thái suspended, assert Refreshing, **rồi mới cho fake trả kết quả**.

### 4.2. Đừng ép state không thuộc hợp đồng

Nếu Loading chỉ là giá trị nội bộ được ghi rồi bị Ready ghi đè ngay trong cùng một lượt scheduler, `StateFlow` có thể **không cho collector nhận riêng Loading**. Nếu sản phẩm bắt buộc có spinner tối thiểu/ít nhất một frame, thiết kế cần tạo thời gian/tình huống quan sát thực và kiểm thử ở tầng thích hợp. Ngược lại, không assert một emission trung gian mà UI không cần người dùng thấy.

### 4.3. Tách state tồn tại lâu và sự kiện thoáng qua

“Lỗi sync đang hiện dưới danh sách” có thể là `Ready.notice` cho đến khi được dismiss; “Hiển thị một toast đúng một lần” là event. Việc kiểm thử một object `Ready` là kiểm state; việc kiểm đếm toast là kiểm event. Mỗi loại có cơ chế subscription/dedupe khác.

## 5. StateFlow: hot, initial value, equality và conflation

`MutableStateFlow(initialValue)` luôn có `value` hiện tại. Collector mới nhận giá trị hiện tại, sau đó nhận các thay đổi được quan sát. `StateFlow` thực hiện conflation theo equality: gán giá trị bằng nhau không buộc emit, và một collector chậm có thể **bỏ qua nhiều giá trị trung gian để nhận giá trị mới nhất**.

Ví dụ:

~~~kotlin
val state = MutableStateFlow(0)
state.value = 1
state.value = 2
state.value = 3

// Một collector bắt đầu sau các lệnh trên:
state.collect { value ->
    println(value) // Bắt đầu từ 3, không phải lịch sử 0,1,2,3.
}
~~~

Đối với ViewModel, test muốn xác minh Loading → Ready cần tạo **điểm treo/cơ chế đồng bộ** phù hợp giữa hai giá trị, không chỉ gán nhanh cả hai rồi mới bắt đầu collect.

### 5.1. Điều gì có thể xảy ra nếu Loading và Ready liền nhau?

~~~kotlin
_uiState.value = NotesUiState.Loading("A")
_uiState.value = NotesUiState.Ready("A", notes)
~~~

Nếu cả hai gán diễn ra trước khi collector được scheduler chạy, collector **có thể chỉ nhìn thấy Ready**. Đó là hành vi hợp lệ của StateFlow. Test đòi `awaitItem(Loading)` ngay trong mọi lịch có thể flaky hoặc sai hợp đồng.

### 5.2. StateFlow không là event queue

Không dùng `StateFlow` để đảm bảo mọi toast, mọi analytics event hoặc mọi tap được phát không mất. Nó phù hợp biểu diễn **snapshot mới nhất**. Khi cần hàng đợi từng lệnh, dùng mô hình event/command có consumption rõ.

### 5.3. Data class equality ảnh hưởng emission

~~~kotlin
val old = NotesUiState.Ready(
    "A", listOf(NotePreview("N42", "Flow"))
)
val same = old.copy()

assertEquals(old, same)
~~~

Gán `same` lên StateFlow đang là `old` không bắt buộc emit mới. Đừng viết test “click Refresh phải emit lại Ready y hệt” nếu không có thay đổi state. Nếu UX cần trigger reload, hành vi được chứng minh qua repository call và state có ý nghĩa `refreshing`, không qua emission bằng nhau.

### 5.4. Mutable collection phá bất biến dễ test

Không truyền `MutableList` rồi sửa tại chỗ trong một `Ready` đang phát. Một object bị thay đổi sau emission có thể làm equality/snapshot không ổn định. Tạo list mới và data class immutable theo quy ước:

~~~kotlin
_uiState.value = current.copy(
    notes = current.notes + newNote
)
~~~

## 6. Bộ thư viện và phạm vi kiểm thử

Các thành phần thường dùng:

| Thành phần | Vai trò |
|---|---|
| `kotlinx-coroutines-test` | `runTest`, TestDispatcher, TestCoroutineScheduler, virtual time |
| `app.cash.turbine:turbine` | Collect Flow, assert thứ tự emission và không còn events |
| `androidx.lifecycle:lifecycle-viewmodel-ktx` | ViewModel/viewModelScope |
| JUnit 4 hoặc framework test tương thích | Test runner/rules |
| AndroidX Test / Robolectric khi cần | Kiểm logic có Android framework |
| `androidx.compose.ui:ui-test-junit4` | Test hiển thị Compose riêng |
| Room testing, WorkManager testing | Kiểm integration với database/scheduler |

Các phiên bản thư viện cần **được đồng bộ với Kotlin/Android Gradle Plugin/Compose BOM của dự án thực tế**; không sao chép một số phiên bản tùy ý từ bài học rồi coi là tương thích. Trong Gradle, ví dụ ký hiệu dependency:

~~~kotlin
dependencies {
    testImplementation(libs.kotlinx.coroutines.test)
    testImplementation(libs.turbine)
    testImplementation(libs.junit4)
}
~~~

`libs.*` ở đây là **bí danh version catalog minh họa**, cần được khai báo trong dự án; ví dụ này không phải tệp Gradle hoàn chỉnh. Nếu dùng JUnit 5, rule và setup cần thay tương ứng.

### 6.1. Tại sao không dùng delay thật trong unit test?

~~~kotlin
Thread.sleep(2_000) // Không nên dùng để chờ ViewModel load.
~~~

Test bị chậm, không đáng tin trên CI và vẫn có thể race. Dùng scheduler/virtual time hoặc fake repository với `CompletableDeferred` để quyết định chính xác lúc nào request hoàn tất.

### 6.2. Không trộn nhiều scheduler vô tình

Nếu một coroutine dùng `StandardTestDispatcher` với scheduler A còn `runTest` dùng scheduler B, các lệnh `runCurrent()`/`advanceUntilIdle()` của test có thể không điều khiển coroutine ở scheduler còn lại. Chia sẻ cùng `TestCoroutineScheduler` hoặc bảo đảm các TestDispatchers sử dụng scheduler chung từ `Dispatchers.Main` đã được set trong rule.

## 7. MainDispatcherRule và StandardTestDispatcher

ViewModel thường dùng `viewModelScope`, có dispatcher dựa trên Main. Local JVM unit test không có Android Main Looper thật; thiết lập Main TestDispatcher:

~~~kotlin
@OptIn(ExperimentalCoroutinesApi::class)
class MainDispatcherRule(
    val testDispatcher: TestDispatcher =
        StandardTestDispatcher()
) : TestWatcher() {

    override fun starting(description: Description) {
        Dispatchers.setMain(testDispatcher)
    }

    override fun finished(description: Description) {
        Dispatchers.resetMain()
    }
}
~~~

Cần imports:

~~~kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.TestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.setMain
import org.junit.rules.TestWatcher
import org.junit.runner.Description
~~~

Dùng trong test JUnit4:

~~~kotlin
@get:Rule
val mainDispatcherRule = MainDispatcherRule()

@Test
fun example() = runTest {
    // runTest có thể dùng scheduler từ Main TestDispatcher.
}
~~~

### 7.1. StandardTestDispatcher không tự chạy mọi tác vụ ngay

Một coroutine được launch thường được **enqueue**; hãy gọi `runCurrent()` để thực thi các tác vụ đã sẵn sàng ở virtual time hiện tại, hoặc `advanceUntilIdle()` khi muốn chạy tới lúc không còn task sẵn theo scheduler.

### 7.2. UnconfinedTestDispatcher có nghĩa khác

`UnconfinedTestDispatcher` thường bắt đầu các coroutine được launch một cách eager; nó có thể làm test StateFlow dễ quan sát hơn trong một số tình huống, nhưng không nên dùng để **che race**, và không bảo đảm thứ tự scheduling y hệt production. Nếu dùng nó, giải thích rõ vì sao — ví dụ đảm bảo Turbine collector đăng ký sớm — và vẫn phải test logic dưới dispatcher có scheduling kiểm soát.

### 7.3. Không sửa Dispatchers.Main giữa lúc một test còn chạy

Rule phải reset ở teardown. Các tests chạy song song có cùng global Main dispatcher có thể tương tác ngoài dự kiến; thiết kế test runner/parallelism cho phù hợp.

### 7.4. Khi ViewModel inject dispatcher

Nếu repository dùng `withContext(Dispatchers.IO)` hardcoded, `runTest` không điều khiển được I/O thật theo virtual time. Nên inject `CoroutineDispatcher` ở boundary repository để dùng TestDispatcher trong unit test và IO ở production. Nhưng không cần biến mọi dòng code thành dispatcher injection; chọn tại nơi thực sự có concurrency.

## 8. Fake repository có thể giữ request ở trạng thái chờ

Một fake trả kết quả ngay làm test khó kiểm Loading/Refreshing. Dùng `CompletableDeferred` để tạo **rào chắn**:

~~~kotlin
interface NotesRepository {
    suspend fun loadNotes(
        accountId: String
    ): List<NotePreview>
}

class ScriptedNotesRepository : NotesRepository {
    data class Request(
        val accountId: String,
        val response: CompletableDeferred<List<NotePreview>>
    )

    private val requests =
        Channel<Request>(Channel.UNLIMITED)

    override suspend fun loadNotes(
        accountId: String
    ): List<NotePreview> {
        val request = Request(
            accountId = accountId,
            response = CompletableDeferred()
        )
        requests.send(request)
        return request.response.await()
    }

    suspend fun nextRequest(): Request =
        requests.receive()
}
~~~

`nextRequest()` chỉ trả khi ViewModel thực sự gọi repository. Test có thể kiểm accountId trước, giữ `response` ở trạng thái pending, assert UI Loading/Refreshing, rồi hoàn tất bằng `complete(data)` hoặc `completeExceptionally(IOException(...))`.

### 8.1. Vì sao Channel ở fake không phải event UI?

`Channel` ở đây chỉ là **bộ điều phối test harness**, giúp test biết khi nào repository được gọi. Nó không phải lời khuyên dùng Channel làm UiState trong app production.

### 8.2. Fake không tự chứng minh Room/Retrofit đúng

Unit test với fake chứng minh ViewModel xử lý kết quả **nếu repository có hợp đồng ấy**. Cần integration test riêng cho Room DAO/Flow, HTTP error mapping, account isolation và WorkManager.

### 8.3. Fake phải hỗ trợ nhánh lỗi và hủy

~~~kotlin
val request = fake.nextRequest()

// Thành công:
request.response.complete(
    listOf(NotePreview("N42", "Flow"))
)

// Lỗi:
request.response.completeExceptionally(
    IOException("Mạng tạm thời không sẵn")
)
~~~

Đây là hai **kịch bản test riêng**; không gọi cả hai trên cùng một CompletableDeferred vì nó chỉ hoàn tất một lần.

### 8.4. Kiểm tra coroutine đã bị hủy

Khi `collectLatest` hủy lần load A, `response.await()` của A sẽ bị hủy theo coroutine đợi. Trong test có thể hoàn tất response A muộn và xác nhận UI không nhận Ready(A). Với một repository không tuân theo cancellation hoặc có side effects ngoài scope, còn cần guard account/session epoch tại nơi commit.

## 9. ViewModel mẫu có hành vi quan sát được

Ví dụ sau tập trung vào **một màn list notes**. Session có thể Checking/SignedOut/Active(accountId). ViewModel load lại khi account thay đổi, giữ nội dung khi refresh thất bại và không cho response cũ cập nhật tài khoản mới.

~~~kotlin
sealed interface SessionState {
    data object Checking : SessionState
    data object SignedOut : SessionState

    data class Active(
        val accountId: String,
        val epoch: Long
    ) : SessionState
}

class NotesViewModel(
    private val sessionState: StateFlow<SessionState>,
    private val notesRepository: NotesRepository
) : ViewModel() {

    private val _uiState =
        MutableStateFlow<NotesUiState>(
            NotesUiState.Bootstrapping
        )

    val uiState: StateFlow<NotesUiState> =
        _uiState.asStateFlow()

    private var refreshJob: Job? = null

    init {
        viewModelScope.launch {
            sessionState.collectLatest { session ->
                refreshJob?.cancel()
                refreshJob = null

                when (session) {
                    SessionState.Checking -> {
                        _uiState.value = NotesUiState.Bootstrapping
                    }
                    SessionState.SignedOut -> {
                        _uiState.value = NotesUiState.SignedOut
                    }
                    is SessionState.Active -> {
                        _uiState.value =
                            NotesUiState.Loading(session.accountId)

                        try {
                            val notes = notesRepository.loadNotes(
                                session.accountId
                            )
                            currentCoroutineContext().ensureActive()
                            if (sessionState.value == session) {
                                _uiState.value = NotesUiState.Ready(
                                    accountId = session.accountId,
                                    notes = notes
                                )
                            }
                        } catch (cancelled: CancellationException) {
                            throw cancelled
                        } catch (_: IOException) {
                            if (sessionState.value == session) {
                                _uiState.value =
                                    NotesUiState.LoadFailed(
                                        accountId = session.accountId,
                                        message = "Không tải được ghi chú"
                                    )
                            }
                        }
                    }
                }
            }
        }
    }

    fun refresh() {
        val current =
            _uiState.value as? NotesUiState.Ready
                ?: return

        val session =
            sessionState.value as? SessionState.Active
                ?: return

        if (session.accountId != current.accountId) return

        refreshJob?.cancel()
        refreshJob = viewModelScope.launch {
            _uiState.value = current.copy(
                refreshing = true,
                notice = null
            )

            try {
                val updated = notesRepository.loadNotes(
                    current.accountId
                )
                currentCoroutineContext().ensureActive()

                if (sessionState.value == session) {
                    _uiState.value = NotesUiState.Ready(
                        accountId = current.accountId,
                        notes = updated,
                        refreshing = false
                    )
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (_: IOException) {
                if (sessionState.value == session) {
                    val observed =
                        _uiState.value as? NotesUiState.Ready
                    if (observed?.accountId == current.accountId) {
                        _uiState.value = observed.copy(
                            refreshing = false,
                            notice = "Không thể làm mới"
                        )
                    }
                }
            }
        }
    }
}
~~~

Đây là một mẫu **giảng dạy cho test theo chuỗi**, không phải ViewModel production bao quát mọi lỗi. Trong ứng dụng thật, nên dùng Room `Flow` làm dữ liệu cục bộ và repository hợp nhất offline/network; phần sau sẽ mở rộng. Ví dụ chỉ catch `IOException` để minh họa lỗi I/O; các lỗi quyền (401/403), domain failures và parser errors phải được phân loại riêng ở tầng repository.

### 9.1. Tại sao `collectLatest` quan trọng?

Khi session chuyển A → B, `collectLatest` hủy công việc đang chạy cho A để bắt đầu xử lý B. `ensureActive()` sau load cùng so sánh `sessionState.value == session` giúp không commit một kết quả hoàn tất trong phiên đã thay đổi. `epoch` ngăn trường hợp A → B → A bị xem là “phiên A trước đó” chỉ vì accountId trùng.

### 9.2. Khi refresh đang chạy rồi logout

Ở đầu mỗi emission session mới, `refreshJob?.cancel()` hủy refresh. Nhánh refresh cũng kiểm session snapshot cả account và epoch trước khi ghi kết quả; không để Ready(A) xuất hiện sau SignedOut hoặc Ready(B).

### 9.3. Hạn chế cố ý của ví dụ

Nếu refresh được bấm hai lần rất nhanh, lệnh `refresh()` thứ hai có thể đọc một state `Ready(refreshing=true)` và mở thêm request; ví dụ hủy request trước rồi bắt đầu mới. Production cần chính sách **ignore while refreshing**, **cancel-and-restart** hoặc **queue** rõ ràng, và test đúng policy đã chọn. Nếu repository không hỗ trợ cancellation, cần thêm đồng bộ/operation ID ở boundary.

### 9.4. Nếu session đổi sang SignedOut trước khi ViewModel collector chạy

`sessionState.value` có thể đã đổi ngay trong khi `uiState.value` vẫn là Ready(A) cho tới lượt scheduler tiếp theo. Trong thực tế, root protected UI nên **gating bằng session** và không render Ready của account đã logout. ViewModel test xác minh trạng thái cuối sau xử lý; Compose/integration test xác minh không có nháy dữ liệu riêng tư trong khoảng chuyển giao.

## 10. Test đầu tiên: Bootstrapping → Loading(A) → Ready(A)

Với `MainDispatcherRule` và `ScriptedNotesRepository` ở trên:

~~~kotlin
@OptIn(ExperimentalCoroutinesApi::class)
class NotesViewModelTest {
    @get:Rule
    val mainRule = MainDispatcherRule()

    @Test
    fun loadingThenReadyForAccountA() = runTest {
        val session = MutableStateFlow<SessionState>(
            SessionState.Checking
        )
        val fake = ScriptedNotesRepository()
        val viewModel = NotesViewModel(session, fake)
        val notes = listOf(
            NotePreview("N42", "Kotlin Flow")
        )

        viewModel.uiState.test {
            assertEquals(
                NotesUiState.Bootstrapping,
                awaitItem()
            )

            session.value = SessionState.Active(
                accountId = "A",
                epoch = 1L
            )
            runCurrent()

            assertEquals(
                NotesUiState.Loading("A"),
                awaitItem()
            )

            val request = fake.nextRequest()
            assertEquals("A", request.accountId)

            // Request còn pending: Ready chưa được phép xuất hiện.
            expectNoEvents()

            request.response.complete(notes)
            runCurrent()

            assertEquals(
                NotesUiState.Ready("A", notes),
                awaitItem()
            )
            expectNoEvents()
            cancelAndIgnoreRemainingEvents()
        }
    }
}
~~~

`uiState.test { ... }` là extension từ **Turbine**; cần import `app.cash.turbine.test`, `kotlinx.coroutines.test.runTest`/`runCurrent` và JUnit assertions. `expectNoEvents()` kiểm **không có event đang chờ tại thời điểm gọi**, không phải chứng minh không bao giờ có event trong tương lai. Fake giữ request suspended để Loading thực sự quan sát được.

### 10.1. Kiểm tra đăng ký collector trước khi tác động

Turbine `test { ... }` khởi tạo collector; sau đó mới thay session. Nếu cập nhật session và chạy toàn bộ scheduler **trước khi bắt đầu thu thập**, bạn có thể chỉ nhận `Ready` cuối vì StateFlow replay snapshot mới nhất.

### 10.2. Test gì hơn giá trị cuối?

Test này xác minh: ban đầu không hiển thị note private, hiển thị Loading(A) khi dữ liệu chưa có, request repository đúng account A, không tự tạo Ready khi request pending và cuối cùng Ready(A) chứa đúng N42.

### 10.3. Vì sao không assert Loading hai lần?

`Bootstrapping` và `Loading(A)` khác nhau. Nhưng nếu initial state cũng là `Loading(A)` rồi code gán cùng Loading(A) lần nữa, `StateFlow` sẽ không cần emit lại. Test nên tập trung các giá trị **khác nhau có ý nghĩa render**.

## 11. Test lỗi đầu tiên: Loading(A) → LoadFailed(A)

Lỗi network lúc chưa có cache là tình huống khác refresh lỗi khi đã có dữ liệu.

~~~kotlin
@Test
fun firstLoadFailureProducesRecoverableError() = runTest {
    val session = MutableStateFlow<SessionState>(
        SessionState.Checking
    )
    val fake = ScriptedNotesRepository()
    val viewModel = NotesViewModel(session, fake)

    viewModel.uiState.test {
        assertEquals(
            NotesUiState.Bootstrapping,
            awaitItem()
        )

        session.value = SessionState.Active("A", 1L)
        runCurrent()
        assertEquals(
            NotesUiState.Loading("A"),
            awaitItem()
        )

        val request = fake.nextRequest()
        request.response.completeExceptionally(
            IOException("HTTP timeout")
        )
        runCurrent()

        assertEquals(
            NotesUiState.LoadFailed(
                "A",
                "Không tải được ghi chú"
            ),
            awaitItem()
        )
        cancelAndIgnoreRemainingEvents()
    }
}
~~~

### 11.1. Không so sánh raw exception message như UI contract

Network stack có thể thay đổi `IOException.message` theo thiết bị. Nếu ViewModel map lỗi thành mã domain ổn định/chuỗi UX, test mã đó hoặc resource-key, không bắt buộc UI lộ nguyên văn `HTTP timeout`.

### 11.2. Cần test đường Retry rõ ràng

ViewModel mẫu đang dùng chưa cài `retryInitialLoad()`; **đừng viết test gọi một hàm chưa tồn tại**. Trong bài thực hành, người học sẽ thêm action Retry và một state transition mới: `LoadFailed(A) → Loading(A) → Ready(A)`. Có thể tái khởi động một lệnh tải độc lập của session hoặc dùng request ID; phải bảo đảm không tự logout/đổi account.

## 12. Test refresh: giữ danh sách cũ khi đang tải và khi lỗi

Trong tình huống Ready(A), repository được gọi lại khi user kéo refresh. Test cần giữ response ở trạng thái pending:

~~~kotlin
@Test
fun refreshFailureKeepsExistingNotes() = runTest {
    val session = MutableStateFlow<SessionState>(
        SessionState.Checking
    )
    val fake = ScriptedNotesRepository()
    val viewModel = NotesViewModel(session, fake)
    val initial = listOf(
        NotePreview("N42", "Kotlin Flow"),
        NotePreview("N43", "Room DAO")
    )

    viewModel.uiState.test {
        assertEquals(
            NotesUiState.Bootstrapping, awaitItem()
        )

        session.value = SessionState.Active("A", 1L)
        runCurrent()
        assertEquals(NotesUiState.Loading("A"), awaitItem())

        val first = fake.nextRequest()
        first.response.complete(initial)
        runCurrent()
        assertEquals(
            NotesUiState.Ready("A", initial),
            awaitItem()
        )

        viewModel.refresh()
        runCurrent()

        assertEquals(
            NotesUiState.Ready(
                accountId = "A",
                notes = initial,
                refreshing = true,
                notice = null
            ),
            awaitItem()
        )

        val refresh = fake.nextRequest()
        assertEquals("A", refresh.accountId)
        expectNoEvents()

        refresh.response.completeExceptionally(
            IOException("Offline")
        )
        runCurrent()

        assertEquals(
            NotesUiState.Ready(
                accountId = "A",
                notes = initial,
                refreshing = false,
                notice = "Không thể làm mới"
            ),
            awaitItem()
        )
        cancelAndIgnoreRemainingEvents()
    }
}
~~~

### 12.1. Đây là lỗi cần test bằng chuỗi, không chỉ final value

Nếu kiểm final state thôi, một implementation có thể đã đưa `Loading(A)` lên toàn màn, xóa notes trong lúc refresh, rồi khôi phục notes sau lỗi. Test xác minh **ngay trong khoảng fake chưa trả kết quả**, UI vẫn có danh sách A.

### 12.2. Unit test không chứng minh transaction của Room

Fake chỉ đảm bảo ViewModel không bỏ list cũ. Để chứng minh note chưa sync vẫn tồn tại sau app restart, cần test Room/repository hoặc integration test; ViewModel không nên tự xóa DB vì refresh bị lỗi.

### 12.3. Khi refresh thành công

Thay `completeExceptionally` bằng `complete(updated)` và assert `Ready(A, updated, refreshing=false, notice=null)`. Đây là **fixture riêng** với nhánh lỗi; không gọi cả hai phương thức complete trên cùng response.

## 13. Chuyển tài khoản: kết quả A không được xuất hiện trong phiên B

Một bài test quan trọng là request A vẫn chưa hoàn tất thì người học chuyển sang B. Response của A đến muộn không được tạo `Ready(A)` trên màn B hoặc dùng ID note N42 của A thay cho B/N42.

~~~kotlin
@Test
fun staleAccountAResponseCannotOverwriteB() = runTest {
    val session = MutableStateFlow<SessionState>(
        SessionState.Checking
    )
    val fake = ScriptedNotesRepository()
    val viewModel = NotesViewModel(session, fake)

    viewModel.uiState.test {
        assertEquals(
            NotesUiState.Bootstrapping, awaitItem()
        )

        session.value = SessionState.Active("A", 10L)
        runCurrent()
        assertEquals(
            NotesUiState.Loading("A"), awaitItem()
        )
        val requestA = fake.nextRequest()

        // A chưa trả về; tài khoản B được kích hoạt.
        session.value = SessionState.Active("B", 11L)
        runCurrent()
        assertEquals(
            NotesUiState.Loading("B"), awaitItem()
        )
        val requestB = fake.nextRequest()

        requestA.response.complete(
            listOf(NotePreview("N42", "Kotlin Flow"))
        )
        runCurrent()
        expectNoEvents()

        val notesB = listOf(
            NotePreview("N42", "WorkManager")
        )
        requestB.response.complete(notesB)
        runCurrent()
        assertEquals(
            NotesUiState.Ready("B", notesB),
            awaitItem()
        )
        cancelAndIgnoreRemainingEvents()
    }
}
~~~

Fake `CompletableDeferred.await()` của request A tuân theo coroutine cancellation; `collectLatest` hủy việc tải A khi session B được xử lý. Với một SDK callback không tuân theo cancellation, adapter/repository phải có generation/session-epoch guard ở boundary, và cần integration test riêng để mô phỏng callback cũ.

### 13.1. Kiểm tra nội dung khác nhau dù noteId giống

`A/N42="Kotlin Flow"` và `B/N42="WorkManager"` có cùng ID nhưng khác tài nguyên. Chỉ assert “có N42” sẽ bỏ lọt lỗi rò dữ liệu. Hãy assert cả accountId lẫn title, và test DAO có `WHERE accountId=:accountId`.

### 13.2. Session epoch chống trường hợp A → B → A

Hai phiên A cách nhau bởi logout/đăng nhập lại không giống nhau. `SessionState.Active("A",10)` và `Active("A",12)` phải là hai phiên khác; kết quả của epoch 10 không được coi là hợp lệ ở epoch 12 chỉ vì accountId đều là A.

### 13.3. Không test bảo mật backend chỉ bằng ViewModel fake

Test này chứng minh ViewModel không phát state sai trong fixture. Repository/HTTP tests còn phải đảm bảo token B không được dùng để fetch A/N42 và backend kiểm quyền độc lập.

## 14. Logout: state phải bỏ nội dung private

Một hợp đồng logout có thể là:

~~~text
Given: Ready(A, [N42, N43]).
When: Session chuyển SignedOut.
Then: UiState chuyển SignedOut.
      Request/refresh của A bị hủy.
      Màn B hoặc màn đăng nhập không được render dữ liệu A.
~~~

Test ở tầng ViewModel:

~~~kotlin
@Test
fun logoutClearsProtectedReadyState() = runTest {
    val session = MutableStateFlow<SessionState>(
        SessionState.Checking
    )
    val fake = ScriptedNotesRepository()
    val viewModel = NotesViewModel(session, fake)

    viewModel.uiState.test {
        assertEquals(
            NotesUiState.Bootstrapping, awaitItem()
        )

        session.value = SessionState.Active("A", 1L)
        runCurrent()
        assertEquals(
            NotesUiState.Loading("A"), awaitItem()
        )

        fake.nextRequest().response.complete(
            listOf(NotePreview("N42", "Kotlin Flow"))
        )
        runCurrent()
        assertTrue(awaitItem() is NotesUiState.Ready)

        session.value = SessionState.SignedOut
        runCurrent()
        assertEquals(
            NotesUiState.SignedOut, awaitItem()
        )
        assertEquals(
            NotesUiState.SignedOut,
            viewModel.uiState.value
        )
        cancelAndIgnoreRemainingEvents()
    }
}
~~~

**Giới hạn test:** Ngay khi `session.value` đổi sang SignedOut, collector của ViewModel có thể chưa chạy cho tới lúc scheduler được cấp lượt. UI bảo vệ dữ liệu cần **đối chiếu session tại root graph**; test Compose/integration phải chứng minh không có frame private A được render sau logout. ViewModel unit test không thay thế việc kiểm navigation back stack.

### 14.1. Logout không nhất thiết đồng nghĩa xóa Room

Tùy offline/privacy policy, cache A có thể được mã hóa/giữ tới khi user đăng nhập lại hoặc được xóa. Nhưng B không được xem A. Đừng viết test bắt buộc `DELETE FROM notes` chỉ vì UiState là SignedOut, trừ khi chính sách sản phẩm yêu cầu.

## 15. Cancellation là hợp đồng, không chỉ một thuộc tính Job

Khi session đổi hoặc user bắt đầu refresh mới, công việc cũ phải ngừng ảnh hưởng tới màn. Kiểm chứng bằng **kết quả quan sát**: không có `Ready(A)` và không có `LoadFailed(A)` sau khi B active.

### 15.1. Không nuốt CancellationException

~~~kotlin
// SAI nếu catch này bắt cả CancellationException:
try {
    val notes = repository.loadNotes(accountId)
    _uiState.value = NotesUiState.Ready(accountId, notes)
} catch (error: Exception) {
    _uiState.value = NotesUiState.LoadFailed(
        accountId, "Không tải được ghi chú"
    )
}
~~~

`CancellationException` là subtype của `Exception`. Một coroutine bị hủy có thể bị diễn giải nhầm thành lỗi tải. Mẫu đúng là **rethrow cancellation** rồi mới xử lý lỗi nghiệp vụ:

~~~kotlin
catch (cancelled: CancellationException) {
    throw cancelled
} catch (io: IOException) {
    // Map lỗi I/O thật; kiểm session/owner trước khi emit.
}
~~~

Phần catch trên là **trích đoạn minh họa**, không phải file Kotlin độc lập. Với `Flow.catch`, cần hiểu operator không dùng để nuốt cancellation của downstream; nếu tự try/catch trong map/callback vẫn phải tuân theo cancellation.

### 15.2. Test cancellation không dùng Thread.sleep

Một fake gọi `Thread.sleep(5000)` chặn thread và không tuân virtual time. Dùng `CompletableDeferred.await()` hoặc `delay` trên TestDispatcher. Khi A bị hủy, việc hoàn tất deferred A muộn không được thay đổi UI B.

### 15.3. Callback API không hủy được

Nếu nguồn dữ liệu là SDK callback hoặc mạng cũ, token hủy có thể chỉ ngừng quan sát chứ không ngừng công việc thật. Adapter phải kiểm `requestId/epoch` trước commit, và nên unregister callback khi có thể. Dùng test giả lập callback muộn để chứng minh guard, không chỉ test fake suspend có cancellation tự động.

### 15.4. Hủy UI không xóa bản nháp Room

Một request UI bị hủy không có nghĩa xóa note đang pending sync. WorkManager/outbox và Room có vòng đời khác, cần policy rõ để không làm mất dữ liệu người học.

## 16. Conflation: không test StateFlow như hàng đợi sự kiện

`StateFlow` là **snapshot mới nhất**, không là nhật ký mọi `value=...` đã từng được gán.

~~~kotlin
@Test
fun lateCollectorSeesLatestState() = runTest {
    val state = MutableStateFlow(0)
    state.value = 1
    state.value = 2
    state.value = 3

    state.test {
        assertEquals(3, awaitItem())
        cancelAndIgnoreRemainingEvents()
    }
}
~~~

Nếu collector bắt đầu sau ba gán, nó sẽ thấy **3**, không phải chuỗi 0,1,2,3. Ngay cả collector đã tồn tại cũng có thể bỏ qua một số trung gian nếu các cập nhật dồn lại và scheduling không cho nó chạy kịp.

### 16.1. State quan trọng cần tồn tại đủ lâu để quan sát

Fake ở mục 8 giữ request ở trạng thái pending. Nhờ đó, `Loading(A)` có khoảng thời gian tồn tại có kiểm soát trước khi test cho trả Ready. Không thêm `delay(500)` vào production chỉ để cho test thấy spinner.

### 16.2. Chọn hình thức assert theo hợp đồng

| Mục tiêu | Cách kiểm |
|---|---|
| Snapshot cuối đúng | Kiểm `uiState.value` sau scheduler sync |
| Loading/Refreshing hiện trong lúc chờ | Giữ fake pending, Turbine `awaitItem` |
| Không có state sai sau account switch | Turbine active, assert owner/epoch và `expectNoEvents` |
| Mọi tap/notification event được xử lý | Kiểm event queue/ack riêng, không dùng StateFlow làm log |
| Không render private note sai | Compose/integration test cùng session/graph |

### 16.3. Data class bằng nhau không buộc emit

~~~kotlin
val old = NotesUiState.Ready(
    "A", listOf(NotePreview("N42", "Flow"))
)
val same = old.copy()
assertEquals(old, same)
~~~

Gán `same` khi StateFlow đang có `old` không tạo sự kiện mới bắt buộc. Test không nên kỳ vọng một giá trị Ready y hệt được phát chỉ vì user bấm nút; nếu có refresh, hãy test trạng thái refreshing hoặc repository call thực.

## 17. Virtual time: chọn công cụ theo mục đích

`runTest` cung cấp thời gian ảo cho các coroutine dùng TestDispatcher chung.

| Lệnh | Ý nghĩa | Dễ dùng sai khi |
|---|---|---|
| `runCurrent()` | Chạy công việc đã sẵn ở thời điểm ảo hiện tại | Quên nó không chạy timer tương lai |
| `advanceTimeBy(ms)` | Di chuyển đồng hồ ảo | Quên `runCurrent` ở ranh giới |
| `advanceUntilIdle()` | Chạy tới khi không còn tác vụ đã lên lịch có thể chạy | Polling/timeout/retry kéo quá xa |
| `backgroundScope` | Giữ collector dài hạn, tự hủy khi test kết thúc | Dùng nó để che những job vô hạn lỗi |
| `testScheduler.currentTime` | Thời gian ảo | Coi là wall-clock thực của điện thoại |

### 17.1. Test debounce 300ms cho ô tìm kiếm

~~~kotlin
@OptIn(FlowPreview::class)
@Test
fun searchOnlyUsesLastQueryAfterDebounce() = runTest {
    val query = MutableStateFlow("")
    val debounced = query.debounce(300L)

    debounced.test {
        query.value = "r"
        runCurrent()
        advanceTimeBy(100L)

        query.value = "ro"
        runCurrent()
        advanceTimeBy(100L)

        query.value = "room"
        runCurrent()
        advanceTimeBy(299L)
        runCurrent()
        expectNoEvents()

        advanceTimeBy(1L)
        runCurrent()
        assertEquals("room", awaitItem())
        cancelAndIgnoreRemainingEvents()
    }
}
~~~

Trong test, `debounce` nhận các giá trị trên cùng scheduler; nó chỉ phát “room” sau 300ms không có thay đổi mới. Với các versions của coroutines, operator `debounce` có thể cần `FlowPreview` opt-in. Không dùng `Thread.sleep(300)` để thay `advanceTimeBy`.

### 17.2. Không advanceUntilIdle với luồng tự tạo timer vô hạn

Một ViewModel có vòng `while (isActive) { delay(1000); ... }` có thể làm `advanceUntilIdle()` tiến rất xa/không kết thúc. Dùng `runCurrent()` khi cần chụp state tại một mốc; hủy collector hoặc quản lý bằng `backgroundScope`.

### 17.3. Không trộn Dispatchers.IO thật vào virtual-time assertions

Nếu repository dùng `withContext(Dispatchers.IO)` hardcoded, TestCoroutineScheduler không kiểm soát thread I/O đó. Inject TestDispatcher tại boundary hoặc fake repository ở unit test; kiểm I/O thật ở integration test riêng.

## 18. stateIn + SharingStarted.WhileSubscribed: có subscriber mới chạy

Một ViewModel production có thể đọc Room Flow theo session:

~~~kotlin
@OptIn(ExperimentalCoroutinesApi::class)
class ObservingNotesViewModel(
    sessionRepository: SessionRepository,
    notesDao: NotesDao
) : ViewModel() {

    val uiState: StateFlow<NotesUiState> =
        sessionRepository.session
            .flatMapLatest { session ->
                when (session) {
                    SessionState.Checking ->
                        flowOf(NotesUiState.Bootstrapping)
                    SessionState.SignedOut ->
                        flowOf(NotesUiState.SignedOut)
                    is SessionState.Active ->
                        notesDao.observeByAccount(
                            session.accountId
                        )
                        .map<List<NoteEntity>, NotesUiState> { rows ->
                            NotesUiState.Ready(
                                accountId = session.accountId,
                                notes = rows.map { row ->
                                    NotePreview(row.noteId, row.title)
                                }
                            )
                        }
                        .onStart {
                            emit(NotesUiState.Loading(
                                session.accountId
                            ))
                        }
                        .catch { error ->
                            if (error is CancellationException) {
                                throw error
                            }
                            emit(NotesUiState.LoadFailed(
                                session.accountId,
                                "Không thể đọc dữ liệu"
                            ))
                        }
                }
            }
            .stateIn(
                viewModelScope,
                SharingStarted.WhileSubscribed(5_000L),
                NotesUiState.Bootstrapping
            )
}
~~~

`SessionRepository`, `NotesDao`, `NoteEntity` là các interface/entity cần định nghĩa trong app. Chúng không phải một phần của Kotlin standard library. Với Room làm nguồn sự thật, ViewModel quan sát DAO Flow, không nhất thiết load lại cả danh sách qua network sau mỗi thao tác.

### 18.1. Tại sao test đọc value mãi ở Bootstrapping?

`WhileSubscribed` không khởi upstream cho đến khi **có ít nhất một subscriber**. Một test chỉ tạo ViewModel rồi đọc `uiState.value` có thể mãi thấy initial state. Đó có thể là thiết kế đúng, không phải lỗi.

### 18.2. Tạo subscriber trong test

~~~kotlin
@Test
fun whileSubscribedNeedsCollection() = runTest {
    val viewModel = makeObservingViewModelWithFakes()

    backgroundScope.launch(
        UnconfinedTestDispatcher(testScheduler)
    ) {
        viewModel.uiState.collect()
    }

    runCurrent()
    // Tiếp tục đẩy data qua fake DAO/session rồi assert state.
}
~~~

`makeObservingViewModelWithFakes()` là test fixture do bạn viết. Turbine `uiState.test { ... }` cũng tạo collector. `backgroundScope` tự hủy khi test xong, tránh một collector vô hạn giữ test đang chờ.

### 18.3. Stop timeout cũng phải được test theo hợp đồng

`WhileSubscribed(5_000L)` có thể giữ upstream hoạt động trong 5 giây sau collector cuối rời đi. Nếu test mong DAO subscription dừng **ngay lập tức**, sẽ sai cấu hình. Dùng TestScheduler để kiểm `4_999ms` và vượt `5_000ms` khi cleanup quan trọng.

### 18.4. StateIn vẫn conflate

Room có thể phát list sau nhiều database transactions liên tiếp; `stateIn` giữ snapshot mới nhất. Khi muốn khẳng định từng mutation được Room xử lý, cần integration test DAO có synchronization tương ứng, không bắt mọi intermediate list ở StateFlow trên một collector chậm.

## 19. Filter, empty state và dữ liệu local

Một bộ lọc thuần dễ test:

~~~kotlin
data class NotesFilter(
    val query: String = ""
)

fun applyFilter(
    notes: List<NotePreview>,
    filter: NotesFilter
): List<NotePreview> {
    val q = filter.query.trim()
    return notes.filter { note ->
        q.isBlank() ||
            note.title.contains(q, ignoreCase = true)
    }
}
~~~

Dữ liệu fixture:

~~~text
A/N42: "Kotlin Flow"
A/N43: "Room DAO"

Query ""      -> [N42, N43]
Query "room"  -> [N43]
Query "swift" -> [] (thành công, không có kết quả)
~~~

### 19.1. Empty không đồng nghĩa Error

`Ready(A, emptyList())` là một phép lọc/tải hợp lệ. `LoadFailed(A)` chỉ dùng khi thực sự không thể tải theo hợp đồng. Compose có thể hiển thị “Chưa có ghi chú phù hợp”, không tự biến một empty list thành network failure.

### 19.2. Bộ lọc không được xóa dữ liệu Room

Test `applyFilter()` chứng minh list hiển thị, không thay database. Nếu filter được đẩy vào Room query, cần kiểm truy vấn theo account và order ổn định. Đừng tạo test mà filter “swift” khiến DAO delete tất cả notes.

### 19.3. Flow combine và StateFlow

Khi UI combine `notesDao.observeByAccount(A)`, `queryState` và `syncStatus`, test cần đảm bảo state được render từ **cùng account** và kết quả phù hợp mỗi input. Có thể test reducer/filter thuần trước, sau đó kiểm pipeline combine bằng fake Flows và TestScheduler.

## 20. UI state khác one-shot effect

Một state trả lời **màn hiện cần vẽ gì**; một effect là **hành động cần thực hiện một lần**.

~~~kotlin
data class EditorUiState(
    val text: String,
    val saving: Boolean,
    val error: String?
)

sealed interface EditorEffect {
    data class NavigateToNote(
        val noteId: String
    ) : EditorEffect

    data object DismissKeyboard : EditorEffect
}
~~~

### 20.1. Test saving như state

~~~text
EditorUiState(saving=false)
  -> saving=true khi user nhấn lưu
  -> saving=false, error=null sau khi Room commit
~~~

Nếu save thất bại, cần `saving=false,error=...` và giữ text. Test bằng fake suspend save giữ pending, sau đó complete.

### 20.2. Test navigation bằng event mechanism riêng

`MutableSharedFlow(replay=0)` không replay event cho collector đến muộn. Nếu app cần đảm bảo điều hướng sau cold start/notification, nên giữ pending target và acknowledgment. Test effect với collector riêng; đừng yêu cầu StateFlow phát Ready lần thứ hai để trigger navigation.

### 20.3. Đừng trộn effect vào state chỉ để qua test

Có thể mô hình hóa pending effect trong state nếu đó là chủ ý với ID/consume. Nhưng phải tránh mỗi recomposition lặp điều hướng. Hợp đồng chính là **chỉ thực hiện một lần cho mỗi user intent**, không phụ thuộc cách implementation cụ thể.

## 21. Room integration: DAO Flow và owner isolation

Một DAO phù hợp ứng dụng nhiều tài khoản:

~~~kotlin
@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val pendingSync: Boolean
)

@Dao
interface NotesDao {
    @Query(
        "SELECT * FROM notes " +
        "WHERE accountId = :accountId ORDER BY noteId"
    )
    fun observeByAccount(
        accountId: String
    ): Flow<List<NoteEntity>>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsert(note: NoteEntity)
}
~~~

Với Room in-memory test, có thể insert A/N42 và B/N42 có nội dung khác, collect `observeByAccount("A")` rồi assert B không bao giờ xuất hiện. Update `pendingSync` của A/N42, xem Flow phát snapshot mới. Đó là **integration test database query**, không phải test ViewModel fake.

### 21.1. Fake Room có thể che lỗi SQL

Nếu fake DAO trả list đã lọc theo account nhưng SQL thật thiếu `WHERE accountId`, test ViewModel vẫn pass. Cần test SQL/Room thực bằng in-memory database trong Android instrumentation hoặc Robolectric theo cấu hình dự án.

### 21.2. In-memory database không chứng minh dữ liệu còn sau restart

Để kiểm offline persistence qua process death, cần database file trong một test integration được kiểm soát và quy trình cleanup; `Room.inMemoryDatabaseBuilder` không lưu dữ liệu qua restart.

### 21.3. Room/Flow và StateFlow có conflation khác nhau

Room có thể phát nhiều snapshots sau transactions; ViewModel `stateIn` tiếp tục conflate. Nếu mục tiêu test từng commit, đồng bộ theo từng bước với collector; nếu mục tiêu state cuối, assert snapshot cuối và query invariants. Không trông chờ mọi frame UI tương ứng mọi transaction.

## 22. WorkManager: WorkInfo chưa phải trạng thái đồng bộ nghiệp vụ

Ứng dụng offline-first có thể có outbox:

~~~kotlin
enum class CommandStatus {
    QUEUED,
    SENDING,
    ACKNOWLEDGED,
    WAITING_AUTH,
    CONFLICT
}

data class SyncSummary(
    val queued: Int,
    val conflicts: Int,
    val waitingAuth: Int
)
~~~

Một Worker có thể trả `Result.success()` sau một vòng xử lý, trong khi còn command đang `WAITING_AUTH` hoặc `CONFLICT`. Vì vậy `WorkInfo.State.SUCCEEDED` **không đồng nghĩa tất cả ghi chú đã được ACK bởi server**.

### 22.1. Test ViewModel combine đúng nguồn

~~~text
Given:
  Room outbox A: QUEUED=2, WAITING_AUTH=1.
  WorkInfo state=SUCCEEDED của một work.
When:
  ViewModel tạo SyncUiState.
Then:
  Không hiển thị "Đã đồng bộ tất cả".
  Hiển thị trạng thái còn command chờ/xác thực.
~~~

### 22.2. ACK cũ không xóa local revision mới

~~~text
T0 Room A/N42 localRevision=5, pendingSync=true.
T1 Worker gửi command revision 5.
T2 User sửa tiếp localRevision=6.
T3 Server ACK revision 5.
Expected:
  Revision 6 vẫn pendingSync.
  UI không báo toàn note đã đồng bộ.
~~~

Đây là **integration test outbox/repository**, trong khi ViewModel test chỉ assert trạng thái hiển thị từ các snapshot đúng.

### 22.3. WorkManager Testing là tầng riêng

WorkManager có constraints/retry/OS scheduler và không cam kết giờ chạy chính xác. Trong ViewModel unit test hãy fake `SyncSummary`/`WorkInfo`; dùng AndroidX WorkManager Testing riêng cho Worker, không `Thread.sleep` chờ job được Android chạy.

## 23. Compose rendering test: state Ready(refreshing=true) được hiển thị thế nào?

Unit test UiState không đảm bảo Compose thật giữ nội dung khi đang làm mới. Tách Composable chỉ nhận state/callback để test trực tiếp:

~~~kotlin
@Composable
fun NotesScreen(
    state: NotesUiState,
    onRefresh: () -> Unit
) {
    when (state) {
        NotesUiState.Bootstrapping ->
            CircularProgressIndicator(
                modifier = Modifier.testTag("bootstrap")
            )
        NotesUiState.SignedOut ->
            Text("Vui lòng đăng nhập")
        is NotesUiState.Loading ->
            CircularProgressIndicator(
                modifier = Modifier.testTag("loading")
            )
        is NotesUiState.LoadFailed ->
            Text(state.message)
        is NotesUiState.Ready -> Column {
            if (state.refreshing) {
                LinearProgressIndicator(
                    modifier = Modifier.testTag("refreshing")
                )
            }
            state.notes.forEach { note ->
                Text(note.title)
            }
            state.notice?.let { Text(it) }
            Button(onClick = onRefresh) {
                Text("Làm mới")
            }
        }
    }
}
~~~

Với Compose UI test:

~~~kotlin
@get:Rule
val composeRule = createComposeRule()

@Test
fun refreshingKeepsOldContentVisible() {
    composeRule.setContent {
        NotesScreen(
            state = NotesUiState.Ready(
                accountId = "A",
                notes = listOf(
                    NotePreview("N42", "Kotlin Flow")
                ),
                refreshing = true
            ),
            onRefresh = {}
        )
    }

    composeRule.onNodeWithText("Kotlin Flow")
        .assertIsDisplayed()
    composeRule.onNodeWithTag("refreshing")
        .assertExists()
}
~~~

Cần imports Compose/Material3/testing. Rendering test dùng state giả, không cần khởi Retrofit/Room. Nó kiểm định biểu diễn UI; integration test có thể dùng fake ViewModel/repository và click thật trên Compose để xác minh wiring.

### 23.1. collectAsStateWithLifecycle có thể làm giảm số state được render

Khi lifecycle không STARTED, Compose có thể không collect; khi quay lại, nó nhận snapshot gần nhất. Một state transient phát trong nền có thể **không xuất hiện thành frame**. Test ViewModel và UI lifecycle ở các tầng riêng thay vì xem Flow emission là frame render chắc chắn.

### 23.2. Không render private state trước khi session hợp lệ

Với logout/account switch, test protected root graph phải kiểm không có nội dung A sau khi B active, kể cả trong khoảng rất ngắn trước recomposition. ViewModel unit test cuối trạng thái B không chứng minh toàn bộ trải nghiệm không flash dữ liệu A.

## 24. Các lỗi làm test không đáng tin

| Anti-pattern | Vì sao nguy hiểm | Cách sửa |
|---|---|---|
| Chỉ assert `uiState.value` cuối | Bỏ sót Loading/refreshing/flash private | Fake pending + Turbine theo hợp đồng |
| Assert mọi giá trị đã gán vào StateFlow | Conflation có thể bỏ intermediate | Kiểm snapshots hoặc tạo điểm treo |
| `Thread.sleep()` | Chậm/flaky, không virtual time | TestScheduler/Deferred |
| Quên `Dispatchers.setMain` | ViewModel Main không chạy ở JVM | MainDispatcherRule |
| Dùng hai TestSchedulers ngẫu nhiên | `runCurrent` không chạy coroutine khác | Dùng scheduler chung |
| `advanceUntilIdle()` khi có polling vô hạn | Test không kết thúc hoặc vượt nhiều deadline | Chạy từng mốc và cancel |
| stateIn WhileSubscribed không collector | Upstream chưa chạy | Turbine/backgroundScope |
| Fake trả ngay trước collector | Chỉ thấy Ready | Collect trước, giữ deferred |
| Nuốt CancellationException | Tạo LoadFailed sau logout | Rethrow + guard account |
| Dùng A/B cùng title | Không thấy rò account | Fixture dữ liệu khác |
| Fake DAO thay SQL thật hoàn toàn | Bỏ qua lỗi WHERE/transaction | Room integration test |
| Coi WorkInfo Success là ACK | Sync badge sai | Outbox state từ Room |
| Dùng SharedFlow state như queue | Event có thể mất | Effect/ack có hợp đồng |
| Collector vô hạn giữ test scope | Test timeout | Turbine cleanup/backgroundScope |
| Dùng runBlocking thay runTest | Không có virtual time phù hợp | `runTest` |
| Không test logout khi refresh pending | Request cũ có thể ghi vào phiên mới | Session/epoch fixture |

**Rút kinh nghiệm:** test tốt phải nói rõ **vì sao một state bắt buộc được quan sát** và **điều kiện nào làm nó ổn định đủ lâu để test nhận được**. “Tôi đã gán `Loading` trong code” chưa đủ làm bằng chứng một collector/Compose UI thực sự nhìn thấy nó.

## 25. Bổ sung test cho Retry, refresh thành công và thứ tự sự kiện

Bài test chỉ tải lần đầu và refresh thất bại chưa đủ. Một bộ test thực tế cần kiểm cả hành động **thử lại**, **hủy**, **thành công**, **đăng xuất** và trạng thái **không có ghi chú**.

### 25.1. Retry cần một action có hợp đồng rõ

ViewModel mẫu ở mục 9 chỉ có `refresh()` khi đang `Ready`. Để cho người học thử lại sau `LoadFailed(A)`, cần **triển khai thêm** phương thức như `retryInitialLoad()`. Có thể thiết kế một request nonce/trigger được `flatMapLatest` quan sát, hoặc khởi tạo một job mới có guard owner/epoch.

Hợp đồng test:

~~~text
Given:
  Session Active(A, epoch=5).
  UiState LoadFailed(A,"Không tải được ghi chú").
When:
  Người học bấm Thử lại.
Then:
  Loading(A).
  Repository được gọi lại với A, không phải B.
When:
  Repository trả [N42].
Then:
  Ready(A,[N42]).
~~~

Test phải giữ lần gọi retry đang chờ để assert Loading. Đừng tự “test Retry” bằng việc hủy và tạo ViewModel mới; người học không được yêu cầu khởi động lại ứng dụng mới thử lại được.

### 25.2. Refresh thành công giữ state trong lúc chờ

~~~text
Given:
  Ready(A,[N42]).
When:
  User refresh.
Then:
  Ready(A,[N42],refreshing=true,notice=null).
When:
  Fake trả [N42,N43].
Then:
  Ready(A,[N42,N43],refreshing=false,notice=null).
~~~

Bản ghi N42 vẫn hiện trong lúc request pending; `N43` xuất hiện sau response. Khi test chạy trên StateFlow, **không gán hai giá trị liền nhau trước khi collector được scheduler cấp lượt**, nếu bạn muốn assert refreshing.

### 25.3. Empty state là thành công với list trống

~~~text
Given:
  Account A có quyền và repository trả [].
Expected:
  Ready(A,notes=[]) hoặc UiState.Empty(A) theo model.
  Không phải LoadFailed(A).
  Compose hiển thị “Chưa có ghi chú”.
~~~

Với Room local-first, một list trống có thể do người học chưa tạo note, do filter không khớp, hoặc do account chưa sync. Nếu UX cần phân biệt các trường hợp, thêm thông tin có chủ đích vào UiState; không tự biến “empty” thành “đã đồng bộ hết” khi chưa có ACK.

### 25.4. Refresh hai lần liên tiếp

Cần định nghĩa policy của sản phẩm: `ignore while refreshing`, `cancel-and-restart` hoặc `queue`. Với ViewModel minh họa ở mục 9, `refreshJob?.cancel()` hướng tới **cancel-and-restart**; test có thể giữ request #1 pending, gọi refresh #2, cho #1 trả về muộn, rồi xác minh chỉ #2 cập nhật state.

Tuy nhiên, một implementation không cẩn thận có thể chụp state `Ready(refreshing=true)` rồi tái sử dụng lỗi banner/notes cũ hoặc xử lý phản hồi sai thứ tự. Production nên có operation generation/ID và guard tại lúc commit state. Test phải dựa trên policy đã chọn, không mặc định mọi ứng dụng nên hủy request cũ.

### 25.5. Lỗi không nên nuốt dữ liệu ban đầu

Khi Ready(A) đã có notes từ Room, network refresh lỗi không được biến thành một màn LoadFailed trống toàn bộ. Ngược lại, lần đầu không có cache và load lỗi có thể hiển thị LoadFailed. Đây là **hai hợp đồng khác nhau** cần fixture riêng.

### 25.6. Thay đổi bộ lọc khi refresh đang chạy

Ví dụ user tìm “room”, refresh bắt đầu, rồi query đổi sang “flow”. Repository có thể trả dữ liệu không liên quan tới filter cũ; UI phải apply filter hiện hành lên snapshot hợp lệ hoặc hủy request cũ theo policy. Dùng fake query Flow và repository deferred để test kết quả refresh không ghi đè filter người học vừa nhập.

## 26. Kiểm thử bất biến bằng transition table

Ngoài các test tên cụ thể, có thể viết một bảng bất biến liên trạng thái để hỗ trợ code review:

| Trước | Sự kiện | Sau hợp lệ | Sau không hợp lệ |
|---|---|---|---|
| Bootstrapping | Session A được xác minh | Loading(A) | Ready(B) |
| Bootstrapping | Không có phiên | SignedOut | Render cache A |
| Loading(A) | Load thành công A | Ready(A) | Ready(B) |
| Loading(A) | IOException | LoadFailed(A) | SignedOut không có lý do |
| Loading(A) | Session B active | Loading(B) | Ready(A) do response muộn |
| Ready(A) | Refresh | Ready(A,refreshing=true) | Xóa notes và Loading toàn màn nếu UX cấm |
| Ready(A,refreshing=true) | Success A | Ready(A,newNotes,false) | Giữ spinner mãi |
| Ready(A,refreshing=true) | IOException | Ready(A,oldNotes,false,notice) | Xóa notes cũ |
| Ready(A) | Logout | SignedOut | Ready(A) trong màn B |
| LoadFailed(A) | Retry | Loading(A) | Tự chuyển sang B |
| Ready(A) | Filter rỗng kết quả | Ready(A,[]) | LoadFailed(A) |
| Ready(A) | Room note A thay đổi | Ready(A,newRows) | Notes của B |
| Ready(A) | User chuyển B | Loading(B) hoặc gate B | Note A được hiển thị trong B |
| Ready(A) | WorkInfo Success nhưng outbox còn WAITING_AUTH | Đồng bộ chưa hoàn tất | “Đã đồng bộ tất cả” |
| SignedOut | Response A tới muộn | SignedOut | Ready(A) |

### 26.1. State machine test không chỉ “mỗi state được ghé qua”

State coverage cho biết các subtype được kiểm, còn **transition coverage** mới phát hiện lỗi ở các cạnh quan trọng. Ví dụ test Loading và SignedOut riêng chưa chứng minh **Loading(A) → SignedOut khi response A đang chờ** đúng.

### 26.2. Chọn điểm chuyển nhạy cảm để ưu tiên

Nếu hạn chế thời gian, ưu tiên:

1. Từ account A sang B và logout (an toàn dữ liệu).
2. Refresh error giữ dữ liệu offline (không mất nội dung).
3. Cancellation/retry và kết quả tới muộn (race).
4. StateFlow conflation/collector timing (tính đúng của test).
5. Empty/loading/notice và accessibility (UX).

### 26.3. Model bất biến đủ mạnh để test

Một `Ready(accountId,notes)` không tự chứng minh từng note thuộc accountId nếu `NotePreview` chỉ có noteId/title. Trong production, repository đảm bảo owner scope và integration test DAO xác nhận điều đó. Nếu security invariant rất quan trọng, có thể thêm `ownerId` vào domain model ở tầng dữ liệu và kiểm trong mapping, nhưng đừng đưa dữ liệu dư lên UI chỉ để test dễ hơn.

### 26.4. Test dựa trên kết quả quan sát, không cấu trúc private

Một test tốt không cần biết ViewModel dùng `Mutex`, `Channel`, `flatMapLatest` hay job riêng. Nó kiểm state/tác dụng sau các sự kiện người dùng với fake theo contract. Nhờ vậy, việc refactor implementation ít làm hỏng test không cần thiết.

## 27. Ma trận kiểm thử toàn diện cho ViewModel

Các ca trong bảng là **những fixture hoặc chuyển trạng thái có kiểm soát**; cần reset fake session, repository và TestScheduler khi chạy độc lập.

| Ca | Điều kiện / thao tác | Kỳ vọng quan sát |
|---|---|---|
| 1 | ViewModel mới, session Checking | Bootstrapping |
| 2 | Session SignedOut | SignedOut |
| 3 | Session Active(A), fake chưa trả | Loading(A) |
| 4 | Load A trả N42 | Ready(A,N42) |
| 5 | Load A trả [] | Ready(A,[]) |
| 6 | Load A ném IOException | LoadFailed(A) |
| 7 | Retry từ LoadFailed(A) | Loading(A) rồi Ready(A) |
| 8 | Refresh Ready(A) chưa trả | Ready(A, old notes, refreshing=true) |
| 9 | Refresh A thành công | Ready(A, new notes, false) |
| 10 | Refresh A lỗi | Ready(A, old notes, false, notice) |
| 11 | Refresh gọi hai lần | Theo policy ignore/cancel/restart |
| 12 | Refresh lỗi lặp lại | Không mất note Room |
| 13 | Session A → B trước response A | Không Ready(A) |
| 14 | B có N42 giống A | Hiển thị title B, không A |
| 15 | A → B → A, epoch khác | Kết quả A cũ không commit |
| 16 | Logout khi Loading(A) | SignedOut; response A muộn không làm sống lại |
| 17 | Logout khi Ready(A) | SignedOut; không render protected A |
| 18 | Logout khi refresh A pending | Hủy refresh/không emit Ready A |
| 19 | Backend 401 phiên A | Theo policy reauth, không tự trộn B |
| 20 | Backend 403 chỉ note N42 | Error theo quyền note, không logout cả A vô cớ |
| 21 | Lỗi network offline | Không tự coi token revoked |
| 22 | Room có cache, sync lỗi | Vẫn hiển thị cache khi offline policy cho phép |
| 23 | Room trống, offline | Empty/OfflineUnavailable theo contract, không bịa remote data |
| 24 | Query đổi “room” | Chỉ note khớp |
| 25 | Query không khớp | Empty hợp lệ, không LoadFailed |
| 26 | Debounce query 300ms | Chỉ xử lý query cuối khi ổn định |
| 27 | Filter đổi khi refresh pending | Kết quả cuối dùng filter hiện hành |
| 28 | Room emit note A cập nhật | Ready(A) phản ánh snapshot |
| 29 | Room emit note B khi A active | Không lộ note B |
| 30 | Room query thiếu account filter trong bản lỗi | Integration test phải phát hiện |
| 31 | DAO Flow phát nhanh 3 snapshots | Không assert sai lịch sử conflated |
| 32 | StateFlow gán cùng value | Không mong emission mới bắt buộc |
| 33 | Turbine collector đăng ký sau update | Thấy snapshot mới nhất |
| 34 | Subscriber dừng với WhileSubscribed | Upstream dừng theo timeout policy |
| 35 | Không có subscriber | Upstream có thể chưa chạy |
| 36 | BackgroundScope collector | runTest kết thúc không treo |
| 37 | CancellationException | Không biến thành LoadFailed |
| 38 | Fake response đến sau cancel | Không ghi đè state mới |
| 39 | Dispatchers.Main test chưa set | Test harness phải cấu hình đúng |
| 40 | Có nhiều TestSchedulers | Không kiểm thời gian sai scheduler |
| 41 | Virtual time < debounce | Chưa có kết quả debounced |
| 42 | Virtual time đúng deadline | Emission đúng sau scheduler chạy |
| 43 | Event điều hướng một lần | Không dùng StateFlow như event queue |
| 44 | Snackbar khi lifecycle không STARTED | Có policy không mất/không lặp |
| 45 | Compose Ready(refreshing=true) | Giữ notes + indicator |
| 46 | Compose SignedOut | Không hiển thị note A |
| 47 | Compose Ready empty | Hiện empty placeholder |
| 48 | WorkInfo Success, outbox WAITING_AUTH | Không báo sync hoàn tất |
| 49 | ACK revision 5, local revision 6 | Revision 6 vẫn pending |
| 50 | Worker A chạy khi B active | Không cộng sync badge A vào B |
| 51 | Process death khi note đã Room commit | Đọc lại dữ liệu theo phiên hợp lệ |
| 52 | Activity recreation | Không launch lại effect không có chủ đích |
| 53 | ViewModel bị clear khi test kết thúc | Không còn coroutine/collector rò |
| 54 | Exception từ parser khác IOException | Có domain error mapping rõ |
| 55 | Network timeout và cache stale | Hiển thị tình trạng stale trung thực |
| 56 | Test chạy nhiều lần trên CI | Không phụ thuộc Thread.sleep/random timing |

### 27.1. Phân tầng trách nhiệm test

Một số ca là unit test ViewModel, một số là Room integration, WorkManager test hoặc Compose UI test. **Không buộc tất cả vào một JUnit class**. Bảng thể hiện phạm vi bảo đảm của chiến lược kiểm thử, không có nghĩa mọi ca phải dùng Turbine.

### 27.2. Một fixture phải nêu rõ dữ liệu và thời điểm

“Given offline” chưa đủ: có cache hay không, account nào, phiên có được dùng offline hay không, request đang pending ở đâu? Nêu chính xác dữ liệu đầu vào và mốc hoàn tất Deferred. Tránh kiểm thử phụ thuộc may rủi hệ điều hành.

### 27.3. Không yêu cầu test chứng minh điều ngoài contract

Nếu UX không cam kết spinner hiện ít nhất một frame, không bắt test mọi Loading emission của StateFlow khi load hoàn tất tức thì. Nhưng khi fake request **đang treo**, phải quan sát được trạng thái đúng nếu giao diện được thiết kế để cho biết đang tải.

## 28. Bài thực hành: viết test từ một chuỗi state cụ thể

**Bối cảnh giả định:** ứng dụng Android `StudyNotes` dùng Kotlin/Jetpack Compose, ViewModel, Room và WorkManager. Màn danh sách lấy dữ liệu theo account. Bạn được giao viết unit tests bằng `runTest`, Turbine và fake repository, sau đó thiết kế integration tests.

### Dữ liệu đầu vào

| Khóa | Giá trị |
|---|---|
| Tài khoản A | `A/N42="Kotlin Flow"`, `A/N43="Room DAO"` |
| Tài khoản B | `B/N42="WorkManager"` |
| Session ban đầu | Checking |
| Session A lần đầu | `Active("A",epoch=10)` |
| Session B | `Active("B",epoch=11)` |
| Session A lần hai | `Active("A",epoch=12)` |
| UI state ban đầu | Bootstrapping |
| Error message khi load đầu | “Không tải được ghi chú” |
| Error notice khi refresh | “Không thể làm mới” |
| Query debounce giả định | 300ms |
| Offline policy | Cache Room theo đúng account có thể hiển thị khi được phép |
| WorkManager | Đồng bộ outbox khi đủ điều kiện, không là nguồn xác nhận ACK |

**Lưu ý:** Các chuỗi dưới đây là **ca độc lập**, reset ViewModel, FakeRepository và session trước mỗi ca. Không đồng nhất trạng thái server revoked với một timeout offline.

### Ca A — Thành công lần đầu

~~~text
Given:
  Session Checking.
  Fake load A chưa trả dữ liệu.

When:
  Collector bắt đầu, rồi session chuyển Active(A,10).

Then:
  Bootstrapping → Loading(A).

When:
  Fake trả [N42,Kotlin Flow; N43,Room DAO].

Then:
  Ready(A,[N42,N43],refreshing=false).
~~~

### Ca B — Refresh thất bại

~~~text
Given:
  Ready(A,[N42,N43]).
When:
  User refresh, fake giữ request pending.
Then:
  Ready(A,[N42,N43],refreshing=true,notice=null).

When:
  Fake ném IOException.
Then:
  Ready(A,[N42,N43],refreshing=false,
        notice="Không thể làm mới").
~~~

### Ca C — Chuyển tài khoản khi response cũ chưa tới

~~~text
Given:
  Loading(A,epoch=10), request A pending.
When:
  Session đổi Active(B,epoch=11).
Then:
  Loading(B), không hiển thị A.

When:
  Response A về muộn với N42="Kotlin Flow".
Then:
  Không Ready(A).

When:
  Response B trả N42="WorkManager".
Then:
  Ready(B,[N42="WorkManager"]).
~~~

### Ca D — Logout khi đang refresh

~~~text
Given:
  Ready(A,[N42]), một refresh đang chờ.
When:
  Session chuyển SignedOut.
Then:
  SignedOut.

When:
  Refresh A hoàn tất muộn.
Then:
  Vẫn SignedOut, không Ready(A).
~~~

### Ca E — Offline và sync

~~~text
Given:
  Room vẫn có A/N42 localRevision=6.
  Worker đã gửi revision=5 trước đó.
  Mạng mất, không có ACK mới.
When:
  UI đọc Room và Summary của outbox.
Then:
  Giữ note A/N42 có bản nháp mới.
  Không báo “Đã đồng bộ hết”.
  Không coi timeout là account revoked.
~~~

### Phần A — Tạo test harness

1. Viết `MainDispatcherRule` với `StandardTestDispatcher`.
2. Viết `ScriptedNotesRepository` với `CompletableDeferred`.
3. Tạo `MutableStateFlow<SessionState>` cho fake session.
4. Dùng `runTest`, `runCurrent` và Turbine `test`.
5. Ghi rõ lúc bắt đầu collector và lúc fake hoàn tất.
6. Đảm bảo collector được hủy sau test.

### Phần B — Viết state sequence assertions

1. Ca A: assert Bootstrapping, Loading(A), Ready(A) đúng thứ tự.
2. Ca B: assert Ready(A,refreshing=true) **trong lúc request pending**, sau đó notice lỗi.
3. Ca C: response A muộn không tạo Ready(A), data của B phân biệt bằng title.
4. Ca D: SignedOut không bị response refresh A ghi đè.
5. Thêm test empty response `[]` không thành LoadFailed.
6. Thêm test retry từ LoadFailed(A) tới Ready(A) sau khi bổ sung `retryInitialLoad`.

### Phần C — Kiểm tra timing và loại dữ liệu

1. Chứng minh collector vào sau các gán `StateFlow.value=1,2,3` chỉ nhận latest 3.
2. Test debounce 300ms bằng virtual time, không Thread.sleep.
3. Giải thích vì sao `WhileSubscribed` cần subscriber active.
4. Phân biệt một navigation event và UiState Ready.
5. Giải thích vì sao một emission có thể không tương đương một frame Compose.

### Phần D — Bổ sung integration tests

1. Room in-memory: chỉ lấy rows account A, không trả B/N42.
2. WorkManager fake/integration: WorkInfo Success nhưng outbox còn WAITING_AUTH.
3. Compose rendering: Ready(A,refreshing=true) vẫn hiển thị “Kotlin Flow” và indicator.
4. Test logout/chuyển account không để protected graph B hiển thị nội dung A.
5. Test bản nháp localRevision=6 không bị ACK revision=5 xóa trạng thái pending.
6. Test dữ liệu Room đã commit còn sau process restart bằng database file nếu cần.

### Hướng tự đối chiếu

| Ca | Chuỗi/kết quả mong đợi |
|---|---|
| A | Bootstrapping → Loading(A) → Ready(A,[N42,N43]) |
| B | Ready(A,old) → Ready(A,old,refreshing=true) → Ready(A,old,refreshing=false,notice) |
| C | Loading(A) → Loading(B) → Ready(B); **không** Ready(A) muộn |
| D | Ready(A) → Refreshing(A) → SignedOut; response A không thay state |
| E | Giữ cache A và pending revision 6; báo sync chưa hoàn tất |

**Tiêu chí đạt:** test xác minh các state quan trọng bằng **điểm treo có kiểm soát**; không dựa vào độ nhanh của CI, không yêu cầu mọi intermediate StateFlow emission, không mở sai account, không xóa bản nháp offline và không đồng nhất WorkInfo với ACK nghiệp vụ.

## 29. Cách tổ chức test suite để bảo trì lâu dài

Một chiến lược kiểm thử cân bằng:

| Lớp test | Phần chịu trách nhiệm | Chi phí tương đối | Nội dung ưu tiên |
|---|---|---|---|
| **Pure unit** | Reducer/mapper/filter | Thấp | Invariants, empty/error, mapping |
| **ViewModel unit** | StateFlow + fake repository/session | Thấp-trung bình | Transitions, cancellation, refresh, account switch |
| **Repository/Room integration** | DAO, SQL, transaction, caching | Trung bình | Account isolation, persistence, emissions |
| **Worker integration** | Outbox, retry, WorkInfo | Trung bình | ACK, idempotency, constraints |
| **Compose UI** | Rendering/semantics | Trung bình-cao | Indicator, note rows, error, accessibility |
| **End-to-end device** | App + network + lifecycle | Cao | Process death, permission, navigation, offline |

### 29.1. Đặt tên test theo hành vi

Ưu tiên `refreshFailureKeepsExistingNotes` hơn `testRefresh2`. Tên test nên mô tả nguyên nhân và kết quả, để CI failure giúp tìm lỗi nhanh mà không cần đọc toàn bộ fixture.

### 29.2. Cố định dữ liệu kiểm thử nhưng không tự che race

Dùng fake ID, title và session epoch cố định. Điều khiển scheduler/deferred thay vì tạo random sleeps. Nếu race thực xảy ra dưới nhiều thứ tự, viết nhiều test có **thứ tự được thay đổi có chủ đích**, không thêm một vòng lặp stress ngẫu nhiên rồi khó tái hiện.

### 29.3. Test không được chia sẻ mutable fake giữa các case

Mỗi test nên tạo fake repository/session/dispatcher/Room riêng hoặc reset hoàn toàn. Nếu fake channels giữ request từ test trước, `nextRequest()` có thể nhận nhầm request và gây flaky. Không dùng singleton state không được dọn.

### 29.4. Đo độ tin cậy của test suite

Theo dõi flaky rate, thời gian chạy, tỷ lệ failures do timeout/thiết bị và lỗi thật được phát hiện. Một test thường xuyên fail vì timing không xác định cần được **sửa synchronization**, không chỉ tăng thời gian chờ vô hạn.

### 29.5. Test để bảo vệ refactor

Khi thay ViewModel viết tay bằng `combine`/`flatMapLatest`/`stateIn`, các test hợp đồng Ready/Refreshing/SignedOut phải tiếp tục có ý nghĩa. Có thể cập nhật harness khi architecture đổi, nhưng đừng ép implementation mới phát những intermediate emissions vốn không được UX cam kết.

## 30. Checklist trước khi chấp nhận bài test

- [ ] UiState mô tả đủ màn hình và có bất biến rõ.
- [ ] Đã tách state lâu dài khỏi one-shot effect.
- [ ] Test fixture có accountId, noteId, dữ liệu phân biệt.
- [ ] Test có input, action, expected state **và điểm thời gian** rõ ràng.
- [ ] ViewModel tạo dưới MainDispatcherRule/TestDispatcher phù hợp.
- [ ] `runTest` sử dụng scheduler nhất quán với coroutine ViewModel.
- [ ] Không dùng Thread.sleep để chờ các state transitions.
- [ ] Fake repository cho phép giữ, complete, fail và cancel request.
- [ ] Collector bắt đầu trước những state transitions muốn quan sát.
- [ ] Assert Loading/Refreshing khi request thật sự đang pending.
- [ ] Không coi StateFlow là queue và không đòi mọi value trung gian.
- [ ] `expectNoEvents` dùng đúng nghĩa “không có event hiện đang chờ”.
- [ ] Turbine collector được consume/cancel ở cuối test.
- [ ] Có test success, error, retry, empty và refresh.
- [ ] Có test không làm mất dữ liệu cũ khi refresh lỗi.
- [ ] Có test session A→B và response A muộn.
- [ ] Có test A→B→A bằng session epoch mới.
- [ ] Có test logout khi load/refresh đang chờ.
- [ ] CancellationException không bị chuyển nhầm thành lỗi UI.
- [ ] Có chiến lược cho hai refresh gọi liên tiếp.
- [ ] Với `WhileSubscribed` có subscriber hoạt động trong test.
- [ ] Debounce/retry được kiểm bằng virtual time và deadline.
- [ ] Unit test không tự thay thế Room SQL/integration test.
- [ ] WorkInfo Success không tự coi là dữ liệu đã ACK.
- [ ] Có Compose rendering test cho Loading/Ready/Refreshing/error.
- [ ] Protected graph không render data account cũ sau logout.
- [ ] Dữ liệu test/in-memory DB được dọn, không nhiễm sang case khác.
- [ ] Test suite chạy lặp trên CI ổn định, không phụ thuộc timing ngẫu nhiên.
- [ ] Bài test không phụ thuộc private implementation không cần thiết.
- [ ] Kết quả PASS/FAIL gắn với hợp đồng người dùng nhìn thấy.

## 31. Tài liệu tham khảo

- [Android Developers — Test Kotlin coroutines](https://developer.android.com/kotlin/coroutines/test): `runTest`, TestDispatcher, TestCoroutineScheduler và virtual time.
- [Kotlinx.coroutines — Testing](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/): tài liệu API kiểm thử coroutine.
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): hot Flow, `stateIn`, `SharingStarted` và cập nhật state.
- [Kotlinx.coroutines — StateFlow](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/-state-flow/): equality, conflation và initial value.
- [Kotlinx.coroutines — SharedFlow](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/-shared-flow/): semantics hot events và replay.
- [Kotlinx.coroutines — TestCoroutineScheduler](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/kotlinx.coroutines.test/-test-coroutine-scheduler/): cách virtual time điều khiển công việc.
- [Cash App — Turbine](https://github.com/cashapp/turbine): `Flow.test`, `awaitItem`, `expectNoEvents` và cleanup.
- [Android Developers — UI State production](https://developer.android.com/topic/architecture/ui-layer/state-production): xây dựng và quản lý UiState.
- [Android Developers — UI State holders and ViewModel](https://developer.android.com/topic/architecture/ui-layer/stateholders): ViewModel, state holder và lifecycle.
- [Android Developers — Collect flows in lifecycle-aware manner](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow#stateflow): `collectAsStateWithLifecycle` / lifecycle-aware collection.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): DAO Flow và dữ liệu local.
- [Android Developers — Room testing](https://developer.android.com/training/data-storage/room/testing-db): kiểm database/queries trong test.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): Room, source of truth, sync.
- [Android Developers — WorkManager testing](https://developer.android.com/develop/background-work/background-tasks/testing/persistent-testing): kiểm công việc nền.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): constraints/retries và WorkInfo.
- [Android Developers — Test your Compose layout](https://developer.android.com/develop/ui/compose/testing): Composable state rendering.
- [Android Developers — Android testing fundamentals](https://developer.android.com/training/testing/fundamentals): phân tầng test và công cụ Android.
- [Android Developers — Test app architecture components](https://developer.android.com/topic/architecture/testing): repository/UI-layer testing và architecture.
- [Android Developers — Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states): ViewModel, SavedStateHandle và khôi phục.
- [Android Developers — Navigation with Compose](https://developer.android.com/develop/ui/compose/navigation): protected graph/back stack khi chuyển account.

**Ghi nhớ:** kiểm thử ViewModel theo **chuỗi UI state có thể quan sát** nghĩa là kiểm một hợp đồng theo thời gian: người học nhìn thấy gì khi request đang chờ, khi thành công, khi lỗi, khi refresh, khi đăng xuất và khi dữ liệu cũ đến muộn. Dùng `StateFlow` cho snapshot mới nhất, không coi nó là nhật ký mọi emission; dùng `runTest`, TestScheduler, Turbine và fake repository có điểm treo để quan sát những trạng thái quan trọng một cách ổn định. Khi ứng dụng dùng Room/WorkManager và nhiều tài khoản, hãy bổ sung integration tests cho owner, persistence và ACK nghiệp vụ. Một test chỉ so sánh `uiState.value` ở cuối chưa chứng minh UI luôn đúng trong toàn bộ hành trình người học trải nghiệm.

