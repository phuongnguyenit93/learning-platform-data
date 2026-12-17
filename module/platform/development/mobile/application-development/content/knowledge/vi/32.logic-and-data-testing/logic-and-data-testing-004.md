# Kiểm thử coroutine, Flow và cancellation trên Android

## Mục tiêu học tập

Trong học phần **MOBILE_APPLICATION_DEVELOPMENT** — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS có vòng đời, lưu trữ ngoại tuyến và tác vụ nền — bài này tập trung vào **kiểm thử logic bất đồng bộ trên Android bằng Kotlin coroutines**. Sau bài học, người đọc có thể:

- Phân biệt `suspend fun`, coroutine `launch`/`async`, `Flow` lạnh (cold), `StateFlow`/`SharedFlow` nóng (hot), các loại cancellation và trách nhiệm của scope.
- Thiết lập `kotlinx-coroutines-test` với `runTest`, `TestScope`, `TestCoroutineScheduler` và `TestDispatcher` để kiểm chứng hành vi **không phải chờ thật bằng Thread.sleep**.
- Dùng `runCurrent()`, `advanceTimeBy(...)`, `advanceUntilIdle()` đúng ý nghĩa, kể cả ranh giới thời gian ảo.
- Tạo `MainDispatcherRule`, inject `CoroutineDispatcher`/`CoroutineScope`, bảo đảm tất cả test dispatchers dùng **chung một scheduler**.
- Kiểm thử emissions/completion/error của cold Flow và các operator `debounce`, `combine`, `flatMapLatest`, `collectLatest`, `catch`.
- Hiểu `StateFlow` conflation, `stateIn(SharingStarted.WhileSubscribed)` và `SharedFlow` replay/buffer mà không giả định mọi state trung gian luôn được collector nhìn thấy.
- Chứng minh cancellation lan truyền theo structured concurrency, giải phóng tài nguyên bằng `finally`/`awaitClose`, không nuốt `CancellationException`, không ghi stale result vào UI.
- Xây fake repository, fake HTTP/callback source, kiểm thử ViewModel, logic cache/offline-first và những request đến sai thứ tự.
- Phân biệt **unit coroutine test**, Room/WorkManager integration test và Android instrumentation test theo phạm vi chứng cứ.
- Tạo bộ ca kiểm thử chủ động kích hoạt happy path, lỗi, cancellation, race condition, restart, cleanup và memory leak.

## 1. Tình huống xuyên suốt: màn tìm phiếu kiểm tra khi mạng chập chờn

Ứng dụng Android giả định **Field Inspection** dùng cho kỹ thuật viên xem phiếu kiểm tra thiết bị, ảnh hiện trường và dữ liệu lưu offline. Màn tìm kiếm nhận từ khóa; app đợi **300 ms** trước khi tìm để không gửi request sau mỗi ký tự. Khi người dùng đổi từ khóa, kết quả cũ không được phép ghi đè kết quả mới.

### 1.1. Dữ kiện minh họa

| Dữ kiện | Giá trị |
| --- | --- |
| Người dùng hiện tại | `U7` |
| Hai phiếu thử nghiệm | `INSP-204` và `INSP-310` |
| Từ khóa ban đầu | `pump` |
| Từ khóa tiếp theo | `pump seal` |
| Debounce | **300 ms** |
| Thời gian giả lập request A | **800 ms** |
| Thời gian giả lập request B | **100 ms** |
| Khi rời màn | Hủy công việc gắn với màn |
| Khi offline | Giữ cache đúng quyền theo chính sách, hiển thị trạng thái kết nối |

Đây là dữ kiện học tập **giả định**, không phải dữ liệu khách hàng hoặc bối cảnh thực hành do Prime cung cấp. Các bài tập ở cuối độc lập, không tự cộng dồn kết quả giữa các ca.

### 1.2. Vì sao test bất đồng bộ dễ flaky?

- `launch` mới được enqueue nhưng assertion chạy **trước khi coroutine bắt đầu**.
- `delay(300)` được chờ bằng đồng hồ thật nên kết quả phụ thuộc CPU/CI.
- Test tạo hai `TestDispatcher` dùng **hai TestCoroutineScheduler riêng**.
- Infinite Flow collector làm `runTest` không kết thúc.
- `StateFlow` gộp nhiều updates nhanh; test lại đòi quan sát mọi trạng thái trung gian.
- `catch (Exception)` vô tình chặn cancellation rồi hiển thị “Lỗi mạng”.
- Request A hoàn thành sau B và ghi đè danh sách mới.
- Một số APIs như Room/HTTP callback/WorkManager thực thi ngoài virtual scheduler.

**Test tốt kiểm chứng quan hệ nhân quả và bất biến của trạng thái**, không chỉ thêm một khoảng sleep đủ dài để test tình cờ PASS.

### 1.3. Điều cần chứng minh

~~~text
Search input: "pump"
  -> debounce 300 ms
  -> request A starts
Search input changes: "pump seal"
  -> previous query cancelled or result fenced off
  -> debounce 300 ms
  -> request B starts
Result B: INSP-310
Result A: cancelled or too late to affect current state
UI: only latest authorized result for U7
~~~

Hủy request A bằng `collectLatest`/`flatMapLatest` thường là lựa chọn phù hợp. Tuy nhiên, nếu thư viện I/O không dừng được tức thì, một **guard theo query/generation/account** vẫn có ích để chống stale response. Ta sẽ kiểm thử **cả tín hiệu cancellation lẫn kết quả hiển thị cuối**.

## 2. Mô hình tư duy trước khi viết test

### 2.1. Coroutine không đồng nghĩa thread

Coroutine là computation có thể tạm dừng; dispatcher quyết định cách thực thi. `suspend fun` không tự tạo thread mới. `withContext(Dispatchers.IO)` có thể chuyển execution context; `launch` tạo `Job` trả ngay, còn `async` tạo `Deferred` có thể nhận kết quả bằng `await()`.

### 2.2. Structured concurrency

~~~mermaid
flowchart TD
    TEST["runTest / TestScope"] --> P["Parent Job"]
    P --> A["Child A: fetch cache"]
    P --> B["Child B: fetch server"]
    B --> C["Child B.1: parse response"]
    P --> CANCEL["Parent cancelled"]
    CANCEL -. "cancellation" .-> A
    CANCEL -. "cancellation" .-> B
    B -. "cancellation" .-> C
~~~

Hủy parent yêu cầu hủy các child gắn với scope đó. Một `GlobalScope.launch` hoặc một `CoroutineScope(SupervisorJob())` không được quản lý có thể sống lâu hơn test/màn hình và tạo side effect muộn.

### 2.3. Chọn đối tượng và tín hiệu quan sát

| Đối tượng | Quan sát | Nguy cơ |
| --- | --- | --- |
| `suspend fun` | Return, error, cancellation, side effect | Blocking/delay thật |
| `launch` | `Job`, event log, state | Assertion quá sớm |
| `async` | `Deferred.await()` | Lỗi/child chưa được await |
| Cold `Flow` | Emissions/complete/error mỗi lần collect | Upstream chạy lại |
| `StateFlow` | `value` và latest state | Conflation |
| `SharedFlow` | Replay/buffer, active subscribers | Mất event khi không có subscriber |
| `stateIn/shareIn` | Subscription lifecycle | Scope hot không kết thúc |
| `callbackFlow` | register/unregister, events | Listener rò rỉ |
| `viewModelScope` | UI state, cancellation khi cleared | Thiếu `Dispatchers.Main` ở JVM |

### 2.4. Cancellation là hợp tác

Các suspension points như `delay`, `withContext` và `Channel.receive` thường phản ứng với cancellation. Loop CPU không suspend cần `ensureActive()`/`yield()`. Blocking/native I/O có thể không dừng ngay, nên một test chỉ gọi `Job.cancel()` chưa chứng minh callback/sockets đã được giải phóng.

### 2.5. Cancellation khác lỗi mạng

`CancellationException` thường có nghĩa caller/scope không còn muốn kết quả; nó không tự biến thành `UiState.Error("Lỗi mạng")`. `IOException` có thể là lỗi I/O; HTTP 401/403 là trường hợp quyền; lỗi validate dữ liệu là một nhóm khác. Test cần phân biệt chúng, đặc biệt khi request cũ bị hủy do người dùng nhập từ khóa mới.

## 3. Công cụ và phạm vi kiểm thử

### 3.1. Thư viện thường dùng

| Thư viện | Vai trò |
| --- | --- |
| JUnit 4/JUnit 5 | Runner, assertions |
| `kotlinx-coroutines-test` | Test dispatcher, `runTest` và virtual time |
| `kotlinx-coroutines-core` | Coroutines, Flow, cancellation |
| Turbine (`app.cash.turbine`, tùy chọn) | Test emissions/completion/error của Flow |
| Fakes, Mockito/MockK | Điều khiển repository/HTTP/DAO behavior |
| AndroidX/Room testing | Integration test với real database semantics |
| `androidx.work:work-testing` | Test WorkManager-specific behavior |

Không cố định phiên bản trong bài: chọn `kotlinx-coroutines-test` tương thích Kotlin/`kotlinx-coroutines-core` của dự án và kiểm API khi nâng version. Trong ví dụ:

~~~kotlin
dependencies {
    implementation(libs.kotlinx.coroutines.android)
    testImplementation(libs.kotlinx.coroutines.test)
    testImplementation(libs.junit)
    testImplementation(libs.turbine) // Nếu sử dụng Turbine.
}
~~~

Các alias `libs.*` chỉ là **version catalog minh họa**, không tự tồn tại trong dự án bất kỳ.

### 3.2. Ba mức chứng cứ

1. **Unit:** logic coroutine/Flow với fake dependencies và virtual scheduler.
2. **Integration:** Room DAO thật, fake HTTP server, ViewModel lifecycle hoặc WorkManager test harness.
3. **Device/system:** Android OS, background restrictions và permission/lifecycle trên emulator hoặc thiết bị thật.

`runTest` PASS **không chứng minh** WorkManager được OS lên lịch đúng trong background hoặc thư viện HTTP thật đã hủy socket tức thì.

## 4. Nền tảng runTest, TestScope và virtual time

### 4.1. runTest khác runBlocking

`runBlocking` chặn thread và chạy delay thật theo dispatcher thông thường. `runTest` tạo `TestScope` với virtual scheduler, tự bỏ qua các `delay` thuộc scheduler khi test cần chờ. Nó quản lý child jobs, báo những uncaught exceptions và kiểm các coroutine còn hoạt động khi kết thúc test. Không vì thế mà nó tự điều khiển được mọi dispatcher/SDK của Android.

~~~kotlin
import kotlinx.coroutines.delay
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class BasicCoroutineTest {
    @Test
    fun virtualDelayIsDeterministic() = runTest {
        val start = testScheduler.currentTime
        delay(1_000)
        assertEquals(1_000L, testScheduler.currentTime - start)
    }
}
~~~

Giá trị `currentTime` là **thời gian ảo tính theo milliseconds**, không phải UTC/system wall clock. Không dùng nó làm timestamp doanh nghiệp trong app.

### 4.2. StandardTestDispatcher là mặc định thông dụng

`runTest` dùng `StandardTestDispatcher` mặc định; coroutine được `launch` thường **xếp vào scheduler queue**, không chạy ngay trước dòng kế tiếp của test.

~~~kotlin
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@Test
fun childMustBeScheduled() = runTest {
    val history = mutableListOf<String>()

    launch {
        history += "child-started"
    }
    assertEquals(emptyList<String>(), history)

    runCurrent()
    assertEquals(listOf("child-started"), history)
}
~~~

Chính khả năng điều khiển thứ tự này giúp ta dựng race condition thay vì trông chờ CPU tự sắp xếp theo mong muốn.

### 4.3. runCurrent(): chỉ các công việc đã đến hạn

`runCurrent()` thực thi các coroutine tasks đã lên lịch tại **thời gian ảo hiện hành**, không tự đẩy đồng hồ tới tương lai.

~~~kotlin
@Test
fun runCurrentDoesNotSkipFutureDelay() = runTest {
    val events = mutableListOf<String>()
    launch {
        events += "start"
        delay(500)
        events += "after-delay"
    }

    runCurrent()
    assertEquals(listOf("start"), events)
    assertEquals(0L, testScheduler.currentTime)
}
~~~

Không kiểm `after-delay` ngay vì task đã được hẹn ở mốc 500 ms.

### 4.4. advanceTimeBy(): đưa đồng hồ đến gần điểm cần kiểm

~~~kotlin
import kotlinx.coroutines.test.advanceTimeBy

@Test
fun boundaryNeedsRunCurrent() = runTest {
    var fired = false
    launch {
        delay(300)
        fired = true
    }

    runCurrent()
    advanceTimeBy(299)
    assertEquals(false, fired)

    advanceTimeBy(1)
    // Task được hẹn đúng thời điểm 300 ms chưa nhất thiết chạy.
    runCurrent()
    assertEquals(true, fired)
}
~~~

Với API hiện hành, `advanceTimeBy(delta)` chạy những tasks đến **trước** thời điểm đích; các tasks **đúng tại thời điểm đích** cần `runCurrent()`. Đây là lỗi off-by-one thường gặp trong test `debounce(300)`/retry backoff.

### 4.5. advanceUntilIdle(): chạy tới khi hết việc được tính

~~~kotlin
import kotlinx.coroutines.test.advanceUntilIdle

@Test
fun advanceUntilIdleRunsScheduledChildren() = runTest {
    var completed = false
    launch {
        delay(800)
        completed = true
    }
    advanceUntilIdle()
    assertEquals(true, completed)
    assertEquals(800L, testScheduler.currentTime)
}
~~~

`advanceUntilIdle()` tiện cho bài không cần kiểm mốc trung gian. Nhưng nếu app có polling/retry vô tận trong foreground scope, dùng nó có thể không bao giờ đạt idle; test phải tạo fake hữu hạn, hủy job hoặc đưa background collection vào `backgroundScope`.

### 4.6. backgroundScope dành cho tác vụ tồn tại suốt test

~~~kotlin
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.launch

@Test
fun backgroundCollectorIsCancelledAtEnd() = runTest {
    var started = false
    backgroundScope.launch {
        started = true
        awaitCancellation()
    }

    runCurrent()
    assertEquals(true, started)
    // runTest tự cancel backgroundScope khi kết thúc.
}
~~~

Điểm quan trọng từ API: `advanceUntilIdle()` **không cố chạy vô hạn chỉ vì còn tasks ở backgroundScope**. Những tasks này vẫn được chạy bởi `runCurrent()`/`advanceTimeBy()` khi đến hạn và được tự hủy khi test kết thúc.

### 4.7. Đừng dùng thời gian ảo để kiểm đồng hồ thực

Một implementation dùng `System.currentTimeMillis()`, `Thread.sleep()` hoặc SDK callback ngoài test scheduler sẽ không thay đổi chỉ vì gọi `advanceTimeBy()`. Nếu business logic cần thời điểm thực (`Instant.now()`, expiry, deadline), inject `Clock`/time source riêng; nếu chỉ cần trì hoãn coroutine, test dispatcher đủ cho `delay`.

### 4.8. Timeout của runTest

`runTest` có timeout để phát hiện test treo; có thể cấu hình `timeout = 10.seconds` khi dùng Kotlin Duration API phù hợp. Đây là **hàng rào timeout cho test**, không đồng nghĩa `withTimeout(10.seconds)` trong production logic. Không vô hiệu hóa timeout để che infinite collector; hãy cấu trúc scope/cancel đúng.

## 5. StandardTestDispatcher và UnconfinedTestDispatcher

### 5.1. Hai cách khởi chạy

| Đặc điểm | `StandardTestDispatcher` | `UnconfinedTestDispatcher` |
| --- | --- | --- |
| Coroutine `launch` mới | Enqueue, thường chờ scheduler/yield | Bắt đầu eager trên call stack hiện tại tới suspension |
| Kiểm soát thứ tự | Rõ ràng, chặt | Tiện khi muốn collector đăng ký ngay |
| Test race/start timing | Phù hợp | Có thể che timing bug |
| Virtual time | Có | Có, với scheduler |
| Bảo đảm thứ tự khi resume | Theo scheduler | Không nên giả giống production |

`UnconfinedTestDispatcher` không đồng nghĩa production `Dispatchers.Main.immediate` trong mọi ngữ cảnh; dùng vì mục đích kiểm thử cụ thể, không chọn để “test luôn xanh”.

### 5.2. Ví dụ eager start

~~~kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.UnconfinedTestDispatcher

@OptIn(ExperimentalCoroutinesApi::class)
@Test
fun unconfinedStartsChildEagerly() = runTest {
    var started = false
    launch(UnconfinedTestDispatcher(testScheduler)) {
        started = true
        delay(100)
    }
    assertEquals(true, started)
    // Sau suspend, continuation vẫn phụ thuộc scheduler.
}
~~~

Khi test cần chắc một `SharedFlow` collector đã đăng ký **trước** khi emit, có thể dùng `backgroundScope.launch(UnconfinedTestDispatcher(testScheduler))`. Khi test nhằm chứng minh không mất event do đăng ký chậm, ngược lại nên cố tình dùng Standard dispatcher và kiểm hành vi ở cả hai thứ tự.

### 5.3. Mọi TestDispatcher cần chung scheduler

~~~kotlin
import kotlinx.coroutines.test.StandardTestDispatcher

@Test
fun multipleDispatchersShareVirtualClock() = runTest {
    val io = StandardTestDispatcher(testScheduler)
    val default = StandardTestDispatcher(testScheduler)
    val history = mutableListOf<String>()

    launch(io) { delay(400); history += "db" }
    launch(default) { delay(200); history += "api" }

    advanceUntilIdle()
    assertEquals(listOf("api", "db"), history)
}
~~~

Nếu tạo `StandardTestDispatcher()` trong một component **trước** khi có scheduler của `runTest` và không truyền chung scheduler, `advanceUntilIdle()` của test có thể không quản lý nó. Không tạo dispatchers mới ở từng tầng mà không có cách điều phối chung.

### 5.4. Tránh nhầm scheduler với thread pool

`TestCoroutineScheduler` cung cấp **thời gian ảo và thứ tự task** cho TestDispatchers, không biến một integration test dùng `Dispatchers.IO` thật thành test hoàn toàn single-thread. Với hoạt động đi qua JVM thread pool, `runTest` có thể phải đợi thời gian thật; cần inject dispatcher hoặc dùng đồng bộ khác phù hợp.

## 6. Thay Dispatchers.Main trong unit test Android

### 6.1. Vì sao JVM test không có Android Main Looper?

`viewModelScope` thường chạy trong context Main. Unit test chạy dưới JVM không có Android UI Looper mặc định; code gọi `Dispatchers.Main` có thể báo `Module with the Main dispatcher had failed to initialize`. **`kotlinx-coroutines-test` cung cấp `Dispatchers.setMain(...)` / `resetMain()` để thay dispatcher chỉ trong phạm vi test.**

### 6.2. MainDispatcherRule (JUnit 4)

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
    val testDispatcher: TestDispatcher = StandardTestDispatcher()
) : TestWatcher() {
    override fun starting(description: Description) {
        Dispatchers.setMain(testDispatcher)
    }

    override fun finished(description: Description) {
        Dispatchers.resetMain()
    }
}
~~~

Quy tắc này phù hợp khi dùng JUnit 4 `@Rule`. `Dispatchers.setMain` thay **global dispatcher trong process test**, vì vậy tránh cho các tests dùng rule đồng thời với Main khác chạy song song mà không cô lập.

### 6.3. Dùng Rule với ViewModel test

~~~kotlin
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.advanceUntilIdle
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class InspectionViewModelTest {
    @get:Rule val mainRule = MainDispatcherRule()

    @Test
    fun loadUpdatesUi() = runTest {
        // ViewModel và fake phải dùng dispatcher/scope của test.
        // Khởi tạo các TestDispatcher phụ sau khi Main được set.
        val repository = FakeInspectionRepository(listOf("INSP-204"))
        val vm = InspectionViewModel(repository)

        vm.load()
        advanceUntilIdle()
        assertEquals(
            listOf("INSP-204"),
            (vm.uiState.value as InspectionUiState.Success).ids
        )
    }
}
~~~

`FakeInspectionRepository`, `InspectionViewModel` và `InspectionUiState` là các thành phần mẫu được định nghĩa đầy đủ ở phần sau; ví dụ tại đây nhấn mạnh **setup Rule và thời điểm assert**, không phải file code độc lập có thể copy chưa sửa.

### 6.4. Scheduler được kế thừa từ Main TestDispatcher

Khi `Dispatchers.Main` được set thành `TestDispatcher` **trước khi `runTest` khởi tạo**, test scope sẽ có thể chia sẻ scheduler đó. Nếu tạo thêm `StandardTestDispatcher()` trong test sau khi set Main, API có cơ chế sử dụng Main test scheduler. Tuy nhiên để giảm nhầm lẫn, hãy truyền rõ `testScheduler` khi tạo dispatchers phụ.

### 6.5. Sai lầm tạo dispatcher trước Rule

~~~kotlin
class BadTest {
    // Có thể được khởi tạo trước khi @Rule.starting set Main.
    private val io = StandardTestDispatcher()
    @get:Rule val mainRule = MainDispatcherRule()
}
~~~

Kết quả là IO và Main có thể không cùng scheduler. Cách tránh: tạo `io = StandardTestDispatcher(testScheduler)` **bên trong `runTest`**, rồi inject vào subject.

### 6.6. Dọn Main ngay cả khi test thất bại

`TestWatcher.finished`/`@After` cần gọi `Dispatchers.resetMain()` để không làm ảnh hưởng unit tests tiếp theo. Không đặt `Dispatchers.setMain` trong production source; chỉ dùng từ test fixtures/rules.

### 6.7. Không hiểu Rule là test lifecycle thật

MainDispatcherRule tạo môi trường coroutine cho JVM test, nhưng **không mô phỏng Activity/Fragment RESUMED, STOPPED, process death hay Android lifecycleOwner**. Nếu muốn test `repeatOnLifecycle` thực, cần lifecycle test owner/AndroidX test/instrumentation theo mục tiêu.

## 7. Thiết kế production code dễ kiểm thử

### 7.1. Inject thay vì hardcode dispatcher

Một repository tối giản:

~~~kotlin
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.withContext

interface InspectionDataSource {
    suspend fun findIds(query: String): List<String>
}

class SearchInspectionUseCase(
    private val dataSource: InspectionDataSource,
    private val ioDispatcher: CoroutineDispatcher
) {
    suspend fun execute(query: String): List<String> =
        withContext(ioDispatcher) {
            val normalized = query.trim()
            if (normalized.isEmpty()) emptyList()
            else dataSource.findIds(normalized)
        }
}
~~~

Production cung cấp `Dispatchers.IO` qua DI hoặc composition root; unit test cung cấp `StandardTestDispatcher(testScheduler)`. Không có network hay database thật trong business unit test.

### 7.2. Fake điều khiển được kết quả

~~~kotlin
class FakeInspectionDataSource(
    private val data: Map<String, List<String>>
) : InspectionDataSource {
    val calls = mutableListOf<String>()

    override suspend fun findIds(query: String): List<String> {
        calls += query
        return data[query].orEmpty()
    }
}
~~~

Fake này đủ cho kiểm tra normalize/empty query, chưa mô phỏng latency. Khi test cancellation, xây thêm fake có `CompletableDeferred`/`delay` và log canceled requests thay vì gắn `Thread.sleep`.

### 7.3. Unit test đầy đủ cho use case

~~~kotlin
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@Test
fun queryIsTrimmedAndForwarded() = runTest {
    val fake = FakeInspectionDataSource(
        mapOf("pump" to listOf("INSP-204"))
    )
    val useCase = SearchInspectionUseCase(
        fake, StandardTestDispatcher(testScheduler)
    )

    val result = useCase.execute("  pump  ")

    assertEquals(listOf("INSP-204"), result)
    assertEquals(listOf("pump"), fake.calls)
}
~~~

`withContext` đưa body tới dispatcher test; `runTest` suspends và cho scheduler chạy coroutine khi cần. Không cần `advanceUntilIdle()` cho mọi `suspend` function nếu test đang `await` trực tiếp giá trị trả về.

### 7.4. Không inject dispatcher nhưng vẫn dùng delay trong fake?

Nếu production `withContext(Dispatchers.IO)` bị hardcode, các `delay` trong fake có thể chạy trên dispatcher thật; `advanceTimeBy` sẽ không skip được. Do đó khi test cần kiểm thời gian/cancellation, **inject dispatcher ở boundaries**.

### 7.5. Inject CoroutineScope cho công việc có owner rõ ràng

Một repository cần cache warming ngoài vòng đời của mỗi function có thể nhận `applicationScope: CoroutineScope`. Test có thể inject `backgroundScope` hoặc một child scope do test quản lý. Không tự tạo `GlobalScope` bên trong class khiến test không thể chờ/hủy.

### 7.6. Không nhầm scope tồn tại lâu với scope bất tử

Scope gắn application có thể sống qua màn hình nhưng vẫn cần lifecycle/process shutdown khi cần. Công việc phải **sống qua process death** không thể bảo đảm bằng một coroutine scope trong RAM: dùng **WorkManager/outbox/database persistence** theo yêu cầu, và kiểm thử theo tầng riêng.

### 7.7. Fake vừa đủ để bảo toàn contract

Một fake API trả kết quả ngay có thể làm test PASS dù production API luôn phát lỗi sau await. Với tình huống quan trọng, fake nên hỗ trợ:

- Start signal: xác nhận request đã bắt đầu.
- Controllable completion: quyết định khi nào trả response.
- Cancellation signal: ghi nhận request bị hủy.
- Error injection: ném IOException/permission/validation lỗi.
- Repeated or stale responses: mô phỏng thư viện không bảo đảm cancellation.

Không cố xây một fake giống mọi chi tiết OkHttp/Retrofit; kết hợp unit với HTTP integration test khi cần kiểm cancellation vật lý hoặc serialization.

## 8. Kiểm thử suspend function: giá trị, lỗi, delay và hủy

### 8.1. Kiểm giá trị trả về

~~~kotlin
import kotlinx.coroutines.delay
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

suspend fun calculateReportSize(items: Int): Int {
    delay(200)
    require(items >= 0)
    return items * 4
}

class ReportSizeTest {
    @Test
    fun returnsExpectedSize() = runTest {
        assertEquals(12, calculateReportSize(items = 3))
        assertEquals(200L, testScheduler.currentTime)
    }
}
~~~

Vì đang chờ trực tiếp hàm `suspend` và nó dùng `delay` trong test scheduler, test chạy nhanh và đồng hồ ảo tiến tới 200 ms.

### 8.2. Kiểm lỗi đầu vào

~~~kotlin
@Test
fun negativeItemsFail() = runTest {
    var failure: Throwable? = null
    try {
        calculateReportSize(items = -1)
    } catch (error: IllegalArgumentException) {
        failure = error
    }
    assertEquals(true, failure is IllegalArgumentException)
}
~~~

Đối với boundary/domain tests, có thể dùng `assertThrows`/`assertFailsWith` theo JUnit/Kotlin test API phù hợp. Đừng dùng `catch (Throwable)` chỉ để khiến test “không đỏ” rồi bỏ qua assert.

### 8.3. Kiểm hủy trước kết thúc

~~~kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent

@Test
fun delayIsCancelledBeforeSideEffect() = runTest {
    var stored = false
    val job = launch {
        delay(500)
        stored = true
    }

    runCurrent()      // Child bắt đầu, chờ 500 ms.
    advanceTimeBy(200)
    job.cancel()
    job.join()
    advanceUntilIdle()

    assertEquals(false, stored)
    assertEquals(true, job.isCancelled)
}
~~~

Hàm `join()` chờ job kết thúc sau yêu cầu cancel. Chỉ gọi `job.cancel()` rồi assert ngay có thể không chứng minh cleanup/finally hoàn tất.

### 8.4. Kiểm propagation của exception

~~~kotlin
import java.io.IOException
import kotlin.test.assertFailsWith

@Test
fun repositoryErrorIsAsserted() = runTest {
    val error = assertFailsWith<IOException> {
        throw IOException("network-unavailable")
    }
    assertEquals("network-unavailable", error.message)
}
~~~

Test có kỳ vọng rõ ràng: exception là dữ liệu cần assert, không bị nuốt. Khi dùng `async`, lỗi từ child có thể ảnh hưởng parent trước cả khi `Deferred.await()` được gọi nếu không có error boundary phù hợp. Với logic nghiệp vụ, ưu tiên test trực tiếp `suspend function` và exception policy thay vì tạo child lỗi không được xử lý rồi khiến suite vô tình fail.

### 8.5. Phân biệt lỗi nghiệp vụ và cancellation

~~~kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.withContext
import java.io.IOException

suspend fun loadWithStatus(
    source: InspectionDataSource,
    dispatcher: kotlinx.coroutines.CoroutineDispatcher
): Result<List<String>> =
    try {
        withContext(dispatcher) {
            Result.success(source.findIds("pump"))
        }
    } catch (cancel: CancellationException) {
        throw cancel
    } catch (io: IOException) {
        Result.failure(io)
    }
~~~

Đây là lựa chọn policy minh họa: `Result.failure(IOException)` cho lỗi I/O, còn cancellation **truyền lên parent**. Không catch mọi `Exception` rồi trả empty list, vì như vậy vừa che lỗi vừa phá cancellation semantics.

### 8.6. Test CancellationException không bị chuyển thành lỗi

~~~kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlin.test.assertFailsWith

@Test
fun cancellationIsNotWrappedAsFailure() = runTest {
    val source = object : InspectionDataSource {
        override suspend fun findIds(query: String): List<String> {
            throw CancellationException("obsolete query")
        }
    }
    assertFailsWith<CancellationException> {
        loadWithStatus(source, StandardTestDispatcher(testScheduler))
    }
}
~~~

Đối với `assertFailsWith`, cần dependency `kotlin-test` phù hợp. Hoặc dùng `try/catch` và assert rõ exception type. Một test chủ động hủy child nên theo dõi `Job`/event log hơn là chỉ kiểm message của cancellation (message có thể khác phiên bản).

### 8.7. Không coi Throwable catch là một assertion

~~~kotlin
// Không nên:
try {
    subject()
} catch (ignored: Throwable) {
    // Test sẽ PASS cả lỗi ngoài dự kiến.
}
~~~

Hãy assert loại lỗi, trạng thái còn sống của parent, số side effects và các tài nguyên được đóng.

## 9. Kiểm thử cold Flow: values, completion và error

### 9.1. Một Flow lạnh chạy lại mỗi lần collect

~~~kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow

class InspectionStream {
    var collectionCount = 0

    fun ids(): Flow<String> = flow {
        collectionCount += 1
        emit("INSP-204")
        delay(100)
        emit("INSP-310")
    }
}
~~~

Mỗi lần gọi terminal operator `toList` sẽ kích hoạt body `flow {}` lại từ đầu; vì vậy `collectionCount` tăng. Cần nhớ **Flow declaration** không đồng nghĩa job đang chạy.

### 9.2. Kiểm finite Flow với toList()

~~~kotlin
import kotlinx.coroutines.flow.toList

@Test
fun coldFlowEmitsTwiceForTwoCollectors() = runTest {
    val source = InspectionStream()

    assertEquals(
        listOf("INSP-204", "INSP-310"),
        source.ids().toList()
    )
    assertEquals(
        listOf("INSP-204", "INSP-310"),
        source.ids().toList()
    )
    assertEquals(2, source.collectionCount)
}
~~~

`toList()` chỉ phù hợp nếu Flow **hữu hạn**. Với `StateFlow`/`SharedFlow` không tự complete, `toList()` có thể treo test, cần `take(n)`, timeout, Turbine hoặc collector có owner/hủy.

### 9.3. Kiểm completion và error bằng Turbine

~~~kotlin
import app.cash.turbine.test
import kotlinx.coroutines.flow.flow
import java.io.IOException

@Test
fun flowReportsItemsThenCompletion() = runTest {
    flow {
        emit("INSP-204")
        emit("INSP-310")
    }.test {
        assertEquals("INSP-204", awaitItem())
        assertEquals("INSP-310", awaitItem())
        awaitComplete()
    }
}

@Test
fun flowErrorIsObservable() = runTest {
    flow<String> {
        emit("cached")
        throw IOException("server unavailable")
    }.test {
        assertEquals("cached", awaitItem())
        assertEquals(
            "server unavailable",
            awaitError().message
        )
    }
}
~~~

**Turbine là thư viện tùy chọn**, không thuộc `kotlinx-coroutines-test`. `awaitItem()`/`awaitComplete()`/`awaitError()` có timeout để tránh treo vô hạn khi chờ event; timeout của Turbine dựa **wall-clock** và khác virtual time test. Kiểm version compatible khi thêm dependency.

### 9.4. expectNoEvents() không thay đồng hồ

Với Flow có debounce, muốn chứng minh “chưa emit trước 300 ms”, hãy **advance virtual time** rồi dùng `expectNoEvents()`. Chỉ gọi `expectNoEvents()` ngay khi bắt đầu test không chứng minh đúng thời gian trôi qua.

### 9.5. Turbine tiêu thụ toàn bộ events

Trong block `flow.test { ... }`, Turbine kiểm events đã được consume. Nếu test chỉ muốn lấy hai item đầu của Flow vô tận, gọi `cancelAndIgnoreRemainingEvents()` (hoặc `cancel()` theo API) sau assertions. Đừng để tests fail vì “unconsumed events” rồi vô hiệu hóa kiểm tra một cách bừa bãi.

### 9.6. collect() ở test khác collect() trong production

Production có thể dùng `flow.collect { render(it) }` liên tục trong scope ViewModel/lifecycle. Unit test chỉ cần kiểm emissions rõ ràng và hủy collector sau assertions. Không khởi tạo một `launch { hotFlow.collect {} }` trong `runTest` foreground rồi chờ `advanceUntilIdle()` kết thúc.

## 10. StateFlow: latest state, conflation và stateIn

### 10.1. StateFlow là hot, luôn có một value

~~~kotlin
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow

class InspectionFilterStore {
    private val _query = MutableStateFlow("")
    val query: StateFlow<String> = _query

    fun updateQuery(value: String) {
        _query.value = value
    }
}
~~~

`StateFlow.value` trả về **giá trị mới nhất hiện tại**. Không cần collector đang chạy để đọc `value` của `MutableStateFlow`.

### 10.2. Test giá trị hiện hành

~~~kotlin
@Test
fun stateFlowExposesLatestValue() = runTest {
    val store = InspectionFilterStore()
    assertEquals("", store.query.value)

    store.updateQuery("pump")
    store.updateQuery("pump seal")

    assertEquals("pump seal", store.query.value)
}
~~~

Test này chứng minh state cuối, **không** chứng minh collector nhận đủ ba values `""`, `"pump"`, `"pump seal"`.

### 10.3. Conflation không phải lỗi mất dữ liệu

Một collector chạy chậm có thể bỏ qua state trung gian:

~~~text
Producer: query="" -> "p" -> "pu" -> "pump"
Collector: observes "" and "pump"
~~~

Đây là hành vi hợp lệ của `StateFlow` vì bản chất là **current state**. Nếu business cần từng event/command (ví dụ mỗi lần bấm “Gửi phiếu”), không dùng StateFlow rồi đòi mọi event đều xuất hiện; dùng Channel/SharedFlow có policy hoặc persisted queue phù hợp.

### 10.4. Equals-based suppression

~~~kotlin
data class SearchState(val query: String, val loading: Boolean)

@Test
fun equalValueDoesNotRepresentNewEvent() = runTest {
    val state = MutableStateFlow(SearchState("", false))
    val first = state.value
    state.value = SearchState("", false)
    assertEquals(first, state.value)
}
~~~

`MutableStateFlow` dùng equality để conflation; cùng giá trị theo `equals` không tạo một event mới mang ý nghĩa “user nhấn lại”. Với state chứa collection mutable bị thay đổi in-place, equality và UI observable có thể sai; ưu tiên **immutable state snapshots**.

### 10.5. Kiểm collector với UnconfinedTestDispatcher

~~~kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.UnconfinedTestDispatcher

@OptIn(ExperimentalCoroutinesApi::class)
@Test
fun eagerlyRegisteredCollectorSeesStateUpdates() = runTest {
    val source = MutableStateFlow(0)
    val values = mutableListOf<Int>()

    backgroundScope.launch(UnconfinedTestDispatcher(testScheduler)) {
        source.collect { values += it }
    }
    source.value = 1
    source.value = 2

    assertEquals(listOf(0, 1, 2), values)
}
~~~

`UnconfinedTestDispatcher` giúp collector bắt đầu ngay và thường resume eagerly qua các cập nhật không suspend; **không khẳng định mọi production collector sẽ nhìn thấy từng state trung gian**. Khi logic chỉ cần latest value, assert `.value` thường bền vững hơn.

### 10.6. stateIn làm Flow lạnh thành StateFlow nóng

~~~kotlin
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn

class InspectionCounter(
    upstream: Flow<Int>,
    scope: CoroutineScope
) {
    val count: StateFlow<Int> = upstream.stateIn(
        scope = scope,
        started = SharingStarted.WhileSubscribed(
            stopTimeoutMillis = 5_000
        ),
        initialValue = 0
    )
}
~~~

`SharingStarted.WhileSubscribed(5_000)` giữ upstream trong 5 giây **sau khi subscriber cuối rời**; đó là 5.000 ms virtual nếu scope chạy trên TestDispatcher. Nó không giữ count liên tục active nếu **chưa có subscriber**.

### 10.7. Test stateIn cần kích hoạt subscription

~~~kotlin
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.test.UnconfinedTestDispatcher

@OptIn(ExperimentalCoroutinesApi::class)
@Test
fun stateInWhileSubscribedNeedsCollector() = runTest {
    val upstream = MutableSharedFlow<Int>()
    val model = InspectionCounter(upstream, backgroundScope)

    assertEquals(0, model.count.value)

    backgroundScope.launch(UnconfinedTestDispatcher(testScheduler)) {
        model.count.collect { /* giữ subscription hoạt động */ }
    }
    runCurrent()
    upstream.emit(7)
    runCurrent()

    assertEquals(7, model.count.value)
}
~~~

Điều cốt lõi: `count.value` luôn đọc được giá trị hiện hành, **nhưng chỉ đọc value không nhất thiết khiến `SharingStarted.WhileSubscribed` bắt đầu thu upstream**. Cần một subscriber sống đủ lâu.

### 10.8. Subscription timeout 5.000 ms

Để kiểm stop timeout:

1. Ghi counter khi cold upstream bắt đầu/kết thúc trong `finally`.
2. Đăng ký collector và chạy scheduler.
3. Hủy collector bằng `cancelAndJoin()`.
4. `advanceTimeBy(4_999)`, `runCurrent()`: chưa stop.
5. `advanceTimeBy(1)`, `runCurrent()`: stop event đến hạn.

Nếu tiếp tục subscriber mới trước timeout, hành vi restart/stop phụ thuộc policy. Viết assertion theo implementation thực thay vì “nghe nói WhileSubscribed đợi 5 giây”.

### 10.9. stateIn(scope) khác collectIn backgroundScope

`stateIn` tạo sharing job trong scope truyền vào, còn một collector của StateFlow là job thứ hai. Nếu cả hai đều là never-ending foreground jobs của `runTest`, test có thể không kết thúc. `backgroundScope` là cách tốt cho hot sharing/collection sống suốt test và được tự hủy sau assertions.

### 10.10. Dữ liệu bị hủy không phải stale UI state

Trong UI ViewModel, việc `stateIn` còn giữ last value sau collector rời là hành vi cache/state. Nhưng request bị hủy mà **đến sau** và ghi đè query hiện tại là bug khác; cần test cancellation và freshness tại repository/UseCase.

## 11. SharedFlow: replay, buffer và thời điểm subscriber bắt đầu

### 11.1. SharedFlow khác StateFlow

`MutableSharedFlow` có cấu hình `replay`, `extraBufferCapacity` và `onBufferOverflow`. Không có một `value` duy nhất như `StateFlow` và không bắt buộc có giá trị khởi tạo.

### 11.2. Không có subscriber và replay=0

~~~kotlin
import kotlinx.coroutines.flow.MutableSharedFlow

@OptIn(ExperimentalCoroutinesApi::class)
@Test
fun sharedFlowWithoutReplayDoesNotKeepOldEvent() = runTest {
    val events = MutableSharedFlow<String>(replay = 0)
    events.emit("navigation-to-INSP-204")

    val received = mutableListOf<String>()
    backgroundScope.launch(UnconfinedTestDispatcher(testScheduler)) {
        events.collect { received += it }
    }
    runCurrent()

    assertEquals(emptyList<String>(), received)
}
~~~

Emit không có subscriber ở `replay=0` được **drop theo semantics**; `emit` hoàn thành không chứng minh có người nhận.

### 11.3. Replay=1 cho subscriber đến muộn

~~~kotlin
@OptIn(ExperimentalCoroutinesApi::class)
@Test
fun newSubscriberGetsReplayCache() = runTest {
    val events = MutableSharedFlow<String>(replay = 1)
    events.emit("INSP-204")
    events.emit("INSP-310")

    val received = mutableListOf<String>()
    backgroundScope.launch(UnconfinedTestDispatcher(testScheduler)) {
        events.collect { received += it }
    }

    assertEquals(listOf("INSP-310"), received)
}
~~~

`replay=1` chỉ giữ **giá trị gần nhất**, không phải lịch sử đầy đủ. Với navigation, replay=1 có thể khiến **navigation cũ được phát lại sau rotate hoặc re-subscribe**; cần contract consume/idempotency riêng thay vì bật replay vô điều kiện.

### 11.4. Đăng ký subscriber trước khi emit

~~~kotlin
@OptIn(ExperimentalCoroutinesApi::class)
@Test
fun activeSubscriberReceivesEmission() = runTest {
    val events = MutableSharedFlow<String>()
    val observed = mutableListOf<String>()
    backgroundScope.launch(UnconfinedTestDispatcher(testScheduler)) {
        events.collect { observed += it }
    }

    events.emit("offline-warning")
    assertEquals(listOf("offline-warning"), observed)
}
~~~

Một test khác cố ý `launch(StandardTestDispatcher(testScheduler))` nhưng **chưa `runCurrent()` trước khi emit** sẽ mô phỏng subscriber đăng ký muộn. Bất biến phải do business yêu cầu: navigation event cần xử lý chứ không đơn thuần assert `emit` thành công.

### 11.5. tryEmit có thể khác emit

Với `MutableSharedFlow(replay=0, extraBufferCapacity=0)` và subscriber đang chờ, `tryEmit` có thể **trả false** vì không có khả năng buffer, trong khi `emit` là suspend API có thể chờ consumer. Không coi `tryEmit=true` là “mỗi subscriber đã thấy event”, và cũng không tự dùng `emit` trên Main trong một callback đồng bộ nếu có nguy cơ chờ vô hạn.

### 11.6. SharedFlow dùng cho events không bền vững

Toast/snackbar one-shot có thể dùng SharedFlow/Channel theo contract rõ. Nhưng **lệnh đồng bộ dữ liệu, xóa phiếu, cập nhật server** phải lưu bền vững/outbox khi cần sống qua process death; một MutableSharedFlow in-memory không phải durable queue.

### 11.7. SharedFlow có thể suspend producer

Một collector bị chặn, buffer nhỏ và `BufferOverflow.SUSPEND` có thể khiến `emit` suspend. Test nên kiểm cancellation của producer đang chờ, consumer nhận event, buffer policy và không làm UI block không giới hạn. **Virtual time không tự làm một SharedFlow không có consumer tiến lên**; cần cung cấp consumer hoặc chủ động cancel.

### 11.8. Không dùng replay cache làm lịch sử audit

`replayCache` là bộ nhớ hạn chế và có thể mất khi process death; không dùng để lưu “phiếu nào đã gửi lên server” hoặc làm bằng chứng đã xử lý một lệnh không idempotent.

## 12. Debounce với thời gian ảo: kiểm đúng ranh giới 300 ms

### 12.1. Pure Flow operator

~~~kotlin
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map

@OptIn(FlowPreview::class)
fun normalizeSearchQueries(input: Flow<String>): Flow<String> =
    input
        .map { it.trim() }
        .debounce(300)
        .distinctUntilChanged()
~~~

`debounce(300)` chỉ emit giá trị nếu **không bị thay thế bởi giá trị mới trong 300 ms**; cùng chuỗi được lặp sau đó có thể bị `distinctUntilChanged()` lọc.

### 12.2. Test trước và đúng mốc

~~~kotlin
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent

@OptIn(FlowPreview::class, ExperimentalCoroutinesApi::class)
@Test
fun searchDebounceWaitsExactly300VirtualMs() = runTest {
    val inputs = MutableSharedFlow<String>()
    val emitted = mutableListOf<String>()
    backgroundScope.launch(UnconfinedTestDispatcher(testScheduler)) {
        normalizeSearchQueries(inputs).collect { emitted += it }
    }

    inputs.emit(" pump ")
    runCurrent()           // Operator nhận input.
    advanceTimeBy(299)
    runCurrent()
    assertEquals(emptyList<String>(), emitted)

    advanceTimeBy(1)
    runCurrent()           // Task đúng mốc đích được chạy.
    assertEquals(listOf("pump"), emitted)
}
~~~

Mẫu này kết hợp **subscriber đã hoạt động** và virtual scheduler chung; không cần `Thread.sleep(301)`. Nếu thay `runCurrent()` ở mốc đích bằng assert ngay, test có thể sai do semantics exclusive của `advanceTimeBy`.

### 12.3. Hai input quá gần nhau

~~~kotlin
@OptIn(FlowPreview::class, ExperimentalCoroutinesApi::class)
@Test
fun earlierQueryIsDebouncedAway() = runTest {
    val inputs = MutableSharedFlow<String>()
    val emitted = mutableListOf<String>()
    backgroundScope.launch(UnconfinedTestDispatcher(testScheduler)) {
        normalizeSearchQueries(inputs).collect { emitted += it }
    }

    inputs.emit("pump")       // t = 0
    runCurrent()
    advanceTimeBy(200)
    inputs.emit("pump seal")  // t = 200
    runCurrent()

    advanceTimeBy(299)       // t = 499
    runCurrent()
    assertEquals(emptyList<String>(), emitted)

    advanceTimeBy(1)         // t = 500
    runCurrent()
    assertEquals(listOf("pump seal"), emitted)
}
~~~

Việc nhập `pump seal` trong vòng 300 ms khiến `pump` **không bao giờ phát ra**. Đây khác với trường hợp `pump` đã được debounce và request bắt đầu, sau đó user mới nhập query thứ hai; lúc đó cần cancellation logic ở tầng request.

### 12.4. Dùng Turbine cho khoảng trống

~~~kotlin
@OptIn(FlowPreview::class)
@Test
fun turbineChecksDebounceWindow() = runTest {
    val input = MutableSharedFlow<String>()
    normalizeSearchQueries(input).test {
        input.emit("pump")
        advanceTimeBy(299)
        runCurrent()
        expectNoEvents()
        advanceTimeBy(1)
        runCurrent()
        assertEquals("pump", awaitItem())
        cancelAndIgnoreRemainingEvents()
    }
}
~~~

Turbine đang active subscriber bên trong `test {}`; `awaitItem()` kiểm event, còn virtual clock do `runTest` điều khiển. Không dùng Turbine timeout mặc định để đo 300 ms virtual; hai đồng hồ là hai khái niệm.

### 12.5. Sai lầm kỳ vọng delay chung cho toàn pipeline

`debounce` chỉ trì hoãn upstream query; sau khi emit, `flatMapLatest`/network mới chạy. Nếu logic mạng còn `delay(800)`, tổng thời điểm hoàn tất của request A là **300 + 800 = 1.100 ms virtual** trong một ca không có yêu cầu khác. Test cần đặt clock theo từng stage, không nhầm response latency với debounce.

## 13. collectLatest, mapLatest và flatMapLatest: hủy kết quả cũ

### 13.1. Vì sao operator latest quan trọng?

Người dùng nhập `pump`, request A chậm. Sau đó họ nhập `pump seal`, request B nhanh. Nếu hai request chạy độc lập và cùng ghi UI, A có thể kết thúc sau B rồi **ghi đè kết quả của B**.

~~~mermaid
sequenceDiagram
    participant U as User
    participant F as Search Flow
    participant A as Request A
    participant B as Request B
    participant UI as UI
    U->>F: pump
    F->>A: search(pump)
    U->>F: pump seal
    F-->>A: cancel previous collection
    F->>B: search(pump seal)
    B-->>UI: INSP-310
    Note over A,UI: A must not overwrite newer UI state
~~~

### 13.2. collect và collectLatest khác nhau

`collect { slowRender(item) }` xử lý tuần tự từng item trong collector; `collectLatest { ... }` hủy block xử lý item trước khi có item mới. `flatMapLatest { query -> flow { emit(api.search(query)) } }` hủy collection upstream cũ khi query mới phát ra.

### 13.3. Test collectLatest hủy block cũ

~~~kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.test.runTest

@OptIn(ExperimentalCoroutinesApi::class)
@Test
fun collectLatestDropsSlowEarlierWork() = runTest {
    val finished = mutableListOf<Int>()
    val source = flow {
        emit(1)
        delay(100)
        emit(2)
    }

    source.collectLatest { value ->
        delay(200)
        finished += value
    }

    assertEquals(listOf(2), finished)
}
~~~

Timeline: item 1 bắt đầu, 100 ms sau có item 2, block của item 1 đang delay nên bị cancel; item 2 hoàn thành sau thêm 200 ms. Điều phải assert là **item 1 không tạo side effect sau cancellation**.

### 13.4. Tránh blocking I/O không hỗ trợ cancellation

~~~kotlin
// Sai trong một code path đòi cancel nhanh:
withContext(ioDispatcher) {
    Thread.sleep(2_000) // Không cooperative.
    overwriteUiWithOldResult()
}
~~~

`flatMapLatest` hủy coroutine nhưng không thể ép một blocking operation tùy ý dừng; thường library I/O hỗ trợ cancellation qua suspend adapter, nhưng phải xác minh behavior thực bằng integration test. Ngoài ra, chỉ cập nhật UI nếu **generation/query hiện hành vẫn phù hợp**.

### 13.5. Test với fake có độ trễ khác nhau

~~~kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flow

@OptIn(ExperimentalCoroutinesApi::class)
fun searchLatest(
    queries: Flow<String>
): Flow<List<String>> = queries.flatMapLatest { query ->
    flow {
        if (query == "pump") {
            delay(800)
            emit(listOf("INSP-204"))
        } else {
            delay(100)
            emit(listOf("INSP-310"))
        }
    }
}

@OptIn(ExperimentalCoroutinesApi::class)
@Test
fun latestSearchCannotBeOverwritten() = runTest {
    val queries = MutableSharedFlow<String>()
    val results = mutableListOf<List<String>>()
    backgroundScope.launch(UnconfinedTestDispatcher(testScheduler)) {
        searchLatest(queries).collect { results += it }
    }

    queries.emit("pump")     // A starts at t=0.
    runCurrent()
    advanceTimeBy(200)
    queries.emit("pump seal") // Cancels A; B starts at t=200.
    runCurrent()
    advanceTimeBy(100)
    runCurrent()
    assertEquals(listOf(listOf("INSP-310")), results)

    advanceTimeBy(1_000)
    runCurrent()
    assertEquals(listOf(listOf("INSP-310")), results)
}
~~~

Mẫu này tách **switch latest logic** khỏi `debounce` để kiểm dễ hiểu; sau đó mới ghép cả hai operator trong integration test. Test cần assert sau khi A đáng lẽ đã hoàn thành để chứng minh không có stale emission.

### 13.6. flatMapLatest không thay mọi quy tắc freshness

Nếu API call tạo side effect server (POST lưu phiếu) đã được gửi đi, việc hủy client **không rollback commit backend**. Không dùng `flatMapLatest` cho các write operations mà người dùng cần bảo đảm lưu; thiết kế outbox/idempotency/version conflict riêng. Với GET tìm kiếm, latest behavior là hợp lý.

### 13.7. combine và distinctUntilChanged

`combine(queryFlow, filterFlow)` có thể emit nhiều snapshot khi một trong hai đổi, khác `zip` ghép từng cặp theo thứ tự. Test nên assert **cặp query + filter nhất quán** trước khi gọi API, dùng `distinctUntilChanged()` để tránh lặp request không cần thiết; không assert một số emissions cố định khi upstream có conflation khác nhau.

## 14. Kiểm thử cancellation và structured concurrency

### 14.1. Hủy parent phải lan tới child

~~~kotlin
import kotlinx.coroutines.Job
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

@Test
fun cancellingParentCancelsChild() = runTest {
    var childCancelled = false
    val parent = launch {
        launch {
            try {
                delay(10_000)
            } finally {
                childCancelled = true
            }
        }
    }

    runCurrent()
    parent.cancelAndJoin()
    assertEquals(true, childCancelled)
}
~~~

Child được `launch` bên trong parent scope, nên hủy parent sẽ yêu cầu child kết thúc. Test không tạo một `CoroutineScope()` ngoài parent làm orphan.

### 14.2. Dùng cancelAndJoin để chờ finally

`cancel()` gửi tín hiệu cancellation; `join()`/`cancelAndJoin()` chờ completion. Nếu test cần assert callback unregister/lock release, hãy **đợi job hoàn tất**, không chỉ assert `isCancelled` ngay sau gọi cancel.

### 14.3. Không nuốt CancellationException

Sai:

~~~kotlin
suspend fun fetchBad(source: InspectionDataSource): List<String> =
    try {
        source.findIds("pump")
    } catch (e: Exception) {
        emptyList() // Có thể bắt CancellationException.
    }
~~~

Đúng hơn:

~~~kotlin
suspend fun fetchSafe(source: InspectionDataSource): List<String> =
    try {
        source.findIds("pump")
    } catch (cancel: CancellationException) {
        throw cancel
    } catch (io: java.io.IOException) {
        emptyList() // Theo policy nếu fallback offline là empty.
    }
~~~

Với UI thông thường, nên phân biệt empty result hợp lệ và failure, chẳng hạn `Result`/sealed state, thay vì luôn trả empty list khi IOException.

### 14.4. Test cancellation không bị nuốt

~~~kotlin
import kotlin.test.assertFailsWith

@Test
fun cancelIsRethrown() = runTest {
    val source = object : InspectionDataSource {
        override suspend fun findIds(query: String): List<String> {
            throw CancellationException("old request")
        }
    }
    assertFailsWith<CancellationException> {
        fetchSafe(source)
    }
}
~~~

Test này assert loại lỗi, không phụ thuộc message cụ thể. Nếu muốn test user input mới làm cancel một coroutine thật, dùng `Job.cancelAndJoin()` và state/signal thay vì chỉ ném fake exception.

### 14.5. CPU loop cần ensureActive

~~~kotlin
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive

suspend fun processInspections(ids: List<String>): Int {
    var processed = 0
    for (id in ids) {
        currentCoroutineContext().ensureActive()
        // Tính toán đồng bộ ngắn, có thể tách CPU dispatcher nếu nặng.
        processed += id.length
    }
    return processed
}
~~~

Nếu computation không suspend và rất ngắn, cancellation có thể xảy ra trước/sau loop; test lớn cần tiêm seam/`yield` để tạo điểm hủy kiểm soát, không dùng `Thread.sleep` để cố “bắt đúng khoảnh khắc”.

### 14.6. Cleanup trong finally

~~~kotlin
@Test
fun finallyRunsWhenCoroutineCancelled() = runTest {
    val actions = mutableListOf<String>()
    val job = launch {
        try {
            actions += "opened"
            delay(5_000)
        } finally {
            actions += "closed"
        }
    }
    runCurrent()
    job.cancelAndJoin()
    assertEquals(listOf("opened", "closed"), actions)
}
~~~

Khi cleanup cần gọi hàm **suspend**, block `finally` của coroutine đã cancel không thể thực hiện tùy ý suspension. Nếu thực sự cần, dùng `withContext(NonCancellable)` rất hẹp, có timeout và thiết kế không giữ resources vô hạn; không bọc toàn bộ business operation trong `NonCancellable`.

### 14.7. SupervisorJob khác Job

Trong `coroutineScope` thông thường, một child fail với exception có thể cancel parent và siblings. `supervisorScope`/`SupervisorJob` cô lập failure của child theo cấu trúc của nó; riêng child `async` vẫn cần xử lý exception qua await/handler. Test nên kiểm parent/sibling states phù hợp thiết kế, **không dùng SupervisorJob chỉ để các exceptions không làm đỏ suite**.

## 15. callbackFlow và awaitClose: chứng minh listener đã được gỡ

### 15.1. Khi nào dùng callbackFlow?

Android SDKs thường cung cấp callback API: sensor listener, location updates, Bluetooth scan, connectivity observation, push/event stream. `callbackFlow` giúp chuyển callback sang Flow, nhưng **bắt buộc phải gỡ listener khi collector dừng** để không rò tài nguyên hoặc còn nhận dữ liệu sau khi màn đã đóng.

### 15.2. Fake nguồn callback

~~~kotlin
class FakeInspectionEventSource {
    private val callbacks = mutableSetOf<(String) -> Unit>()

    val listenerCount: Int
        get() = callbacks.size

    fun register(callback: (String) -> Unit) {
        callbacks += callback
    }

    fun unregister(callback: (String) -> Unit) {
        callbacks -= callback
    }

    fun notifyChanged(id: String) {
        callbacks.toList().forEach { it(id) }
    }
}
~~~

`callbacks.toList()` tạo snapshot để callback register/unregister trong lúc dispatch không sửa collection đang iterate. Fake đủ cho unit test, chưa chứng minh Android SDK thật có thread-safety/permission như thế.

### 15.3. Chuyển callback thành Flow

~~~kotlin
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.callbackFlow

fun inspectionEvents(source: FakeInspectionEventSource): Flow<String> =
    callbackFlow {
        val listener: (String) -> Unit = { id ->
            trySend(id)
            Unit
        }
        source.register(listener)
        awaitClose {
            source.unregister(listener)
        }
    }
~~~

`trySend` không block callback thread; phải chọn buffer/drop/retry policy nếu event có giá trị nghiệp vụ quan trọng. Với event chỉ báo “dữ liệu đã đổi”, có thể refresh lại repository; với command không được mất, cần persistent queue.

### 15.4. Unit test đăng ký, nhận và dọn listener

~~~kotlin
@OptIn(ExperimentalCoroutinesApi::class)
@Test
fun callbackFlowUnregistersOnCancel() = runTest {
    val source = FakeInspectionEventSource()
    val received = mutableListOf<String>()
    val job = backgroundScope.launch(
        UnconfinedTestDispatcher(testScheduler)
    ) {
        inspectionEvents(source).collect { received += it }
    }

    assertEquals(1, source.listenerCount)
    source.notifyChanged("INSP-204")
    assertEquals(listOf("INSP-204"), received)

    job.cancelAndJoin()
    assertEquals(0, source.listenerCount)
    source.notifyChanged("INSP-310")
    assertEquals(listOf("INSP-204"), received)
}
~~~

Đây là một **assertion resource lifecycle**, không chỉ kiểm output. Khi app chuyển background hoặc người dùng rời màn, listener phải được gỡ theo scope/lifecycle phù hợp.

### 15.5. Một callback cũ vẫn có thể chạy trên thread khác

Giữa `unregister` và callback đã được hàng đợi thread khác ghi nhận, có thể xảy ra race. Production adapter cần kiểm thread-safety và có thể dùng closing flag/generation; integration test với API thật để biết chính xác hợp đồng hủy. `awaitClose` bảo đảm chạy cleanup khi channel bị đóng/cancel, không bảo đảm hệ điều hành hủy mọi event đã được enqueue ở nơi khác.

### 15.6. Không dùng callbackFlow cho dữ liệu đã có suspend API

Nếu SDK hỗ trợ `suspend fun` an toàn, không cần wrap callback lại chỉ để khó test hơn. Chỉ dùng callbackFlow khi thực sự tích hợp callback-based stream và cần cleanup của subscription.

## 16. Lỗi trong Flow, retry và timeout kiểm bằng thời gian ảo

### 16.1. catch áp dụng cho upstream của nó

~~~kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.toList
import java.io.IOException

fun cachedThenRemote(): Flow<String> = flow {
    emit("cached")
    throw IOException("server-down")
}.catch { error ->
    if (error is IOException) emit("offline-cached")
    else throw error
}

@Test
fun upstreamIoErrorUsesOfflineFallback() = runTest {
    assertEquals(
        listOf("cached", "offline-cached"),
        cachedThenRemote().toList()
    )
}
~~~

`Flow.catch` bắt exceptions từ **upstream** của operator này, không phải những exceptions ném trong code của downstream `collect { ... }` sau nó. Cancellation không nên được map thành fallback như IOException.

### 16.2. Retry có giới hạn

~~~kotlin
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.retryWhen

@Test
fun retryWhenUsesVirtualBackoff() = runTest {
    var attempts = 0
    val result = flow {
        attempts++
        if (attempts < 3) throw IOException("temporary")
        emit("INSP-204")
    }.retryWhen { cause, attempt ->
        if (cause is IOException && attempt < 2) {
            delay((attempt + 1) * 100L)
            true
        } else {
            false
        }
    }.first()

    assertEquals("INSP-204", result)
    assertEquals(3, attempts)
    assertEquals(300L, testScheduler.currentTime)
}
~~~

Hai lần delay: **100 + 200 = 300 ms ảo**. Không dùng sleep thật, không retry vô hạn, không retry `CancellationException`. Với sản phẩm thật, thêm jitter/Retry-After/deadline theo mạng và backend policy, đồng thời tránh nhân retry ở nhiều tầng.

### 16.3. Retry sau cancellation không được tiếp tục

~~~kotlin
@Test
fun cancelledRetryDoesNotTryAgain() = runTest {
    var attempts = 0
    val job = launch {
        flow<Int> {
            attempts++
            throw IOException("unavailable")
        }.retryWhen { _, _ ->
            delay(1_000)
            true
        }.collect()
    }

    runCurrent()
    assertEquals(1, attempts)
    job.cancelAndJoin()
    advanceTimeBy(10_000)
    runCurrent()
    assertEquals(1, attempts)
}
~~~

Trong test này, `retryWhen` đang suspend tại `delay(1_000)`, nên cancellation kết thúc retry. Nếu production dùng `catch(Throwable)` rồi launch retry trong GlobalScope, test cần phát hiện phần công việc đã thoát khỏi lifecycle.

### 16.4. withTimeout và timeoutOrNull

~~~kotlin
import kotlinx.coroutines.withTimeoutOrNull

@Test
fun timeoutUsesTestDispatcherClock() = runTest {
    val result = withTimeoutOrNull(500) {
        delay(800)
        "late"
    }
    assertEquals(null, result)
    assertEquals(500L, testScheduler.currentTime)
}
~~~

Timeout được schedule bằng coroutine time source phù hợp; test dùng TestDispatcher nên không cần chờ 500 ms thật. Nhưng một HTTP library chạy trên real thread pool hoặc dùng timeout socket riêng **không tự theo virtual time**. Test HTTP transport khác với test logic `withTimeout`.

### 16.5. Không che timeout bằng catch (Exception)

`withTimeout` ném `TimeoutCancellationException` (một subtype của cancellation). Nếu API muốn chuyển timeout thành domain error, xử lý **tại boundary có contract rõ ràng**, ví dụ `withTimeoutOrNull` cho một cuộc gọi và map thành `Result.Timeout`. Không bắt mọi CancellationException ở một ViewModel rồi hiển thị lỗi, vì user rời màn cũng phát cancellation.

### 16.6. Retry không được lặp thao tác không idempotent

Một `Flow` retry wrapper quanh POST “lưu phiếu” có thể gửi lại sau khi server đã commit nhưng response mất. Unit coroutine test cần có fake **UnknownOutcome** hoặc version/idempotency key, không chỉ assert số attempts. Cancellation test là một phần, nhưng bảo đảm **không ghi trùng** phải là domain/backend test riêng.

## 17. ViewModel: kiểm thử UI state và viewModelScope

### 17.1. Tạo ViewModel có trạng thái rõ ràng

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import java.io.IOException

sealed interface InspectionUiState {
    object Idle : InspectionUiState
    object Loading : InspectionUiState
    data class Success(val ids: List<String>) : InspectionUiState
    data class Failure(val reason: String) : InspectionUiState
}

interface InspectionRepository {
    suspend fun loadIds(): List<String>
}

class FakeInspectionRepository(
    private val ids: List<String>
) : InspectionRepository {
    override suspend fun loadIds(): List<String> = ids
}

class InspectionViewModel(
    private val repository: InspectionRepository
) : ViewModel() {
    private val _uiState =
        MutableStateFlow<InspectionUiState>(InspectionUiState.Idle)
    val uiState: StateFlow<InspectionUiState> = _uiState.asStateFlow()

    fun load() {
        viewModelScope.launch {
            _uiState.value = InspectionUiState.Loading
            try {
                val ids = repository.loadIds()
                _uiState.value = InspectionUiState.Success(ids)
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (io: IOException) {
                _uiState.value =
                    InspectionUiState.Failure("offline")
            }
        }
    }
}
~~~

Ví dụ này nối với `MainDispatcherRule` ở mục 6. State types tách Idle/Loading/Success/Failure; cancellation không bị biểu diễn thành Failure. Vì Fake trả ngay, state Loading có thể không được một collector chậm quan sát, nhưng `Success` phải đúng.

### 17.2. Test giá trị cuối

~~~kotlin
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class InspectionViewModelLogicTest {
    @get:Rule val mainRule = MainDispatcherRule()

    @Test
    fun loadedIdsBecomeSuccess() = runTest {
        val viewModel = InspectionViewModel(
            FakeInspectionRepository(listOf("INSP-204"))
        )

        viewModel.load()
        advanceUntilIdle()

        assertEquals(
            InspectionUiState.Success(listOf("INSP-204")),
            viewModel.uiState.value
        )
    }
}
~~~

Đây là JVM test cho **UI state logic**, không kiểm Compose/RecyclerView thật. Nếu ViewModel tạo network operation trên hardcoded `Dispatchers.IO`, test cần inject dispatcher/repository seam để tránh real-time execution.

### 17.3. Test trạng thái Loading có thể quan sát

~~~kotlin
import kotlinx.coroutines.CompletableDeferred

@Test
fun loadingPersistsUntilRepositoryReturns() = runTest {
    val response = CompletableDeferred<List<String>>()
    val repository = object : InspectionRepository {
        override suspend fun loadIds() = response.await()
    }
    val viewModel = InspectionViewModel(repository)

    viewModel.load()
    runCurrent()
    assertEquals(
        InspectionUiState.Loading,
        viewModel.uiState.value
    )

    response.complete(listOf("INSP-310"))
    advanceUntilIdle()
    assertEquals(
        InspectionUiState.Success(listOf("INSP-310")),
        viewModel.uiState.value
    )
}
~~~

`CompletableDeferred` cho phép test quyết định **khi nào** API trả. Không cần sleep và không cần fake deadline may rủi; test assert state trước/sau response rõ ràng.

### 17.4. Test ViewModelStore.clear() hủy công việc

~~~kotlin
import androidx.lifecycle.ViewModelStore
import kotlinx.coroutines.awaitCancellation

@Test
fun clearingViewModelCancelsRepositoryWork() = runTest {
    var cancelled = false
    val repository = object : InspectionRepository {
        override suspend fun loadIds(): List<String> {
            try {
                awaitCancellation()
            } finally {
                cancelled = true
            }
        }
    }
    val vm = InspectionViewModel(repository)
    val owner = ViewModelStore()
    owner.put("inspection", vm)

    vm.load()
    runCurrent()
    assertEquals(InspectionUiState.Loading, vm.uiState.value)

    owner.clear()
    runCurrent()
    assertEquals(true, cancelled)
}
~~~

`ViewModelStore.clear()` thuộc lifecycle/ViewModel infrastructure, có thể kiểm trên JVM với AndroidX lifecycle dependencies đúng. Nếu test phụ thuộc Main/Looper thực ở một cấu hình cụ thể, chuyển sang phù hợp Robolectric/instrumentation. Không gọi `onCleared()` protected trực tiếp từ test.

### 17.5. Cần phân biệt ViewModel scope và screen lifecycle

`viewModelScope` thường sống qua configuration change khi cùng ViewModel được giữ lại. Chỉ UI collector từ `repeatOnLifecycle` thường dừng khi STOPPED. Vì vậy “Activity tạm background” **không tự có nghĩa ViewModel request bị cancel**. Test cần xác định kỳ vọng đúng:

- Rời màn và ViewModel thực sự bị clear → hủy việc trong `viewModelScope`.
- Activity STOPPED nhưng ViewModel còn sống → một số việc vẫn đang chạy theo thiết kế.
- UI collection theo lifecycle có thể dừng rồi đăng ký lại.
- Công việc cần sống qua process death → phải dùng persistence/WorkManager.

### 17.6. Không cố ép mọi intermediate StateFlow emission

`Loading` rồi `Success` xảy ra trong cùng scheduler turn có thể bị conflated; nếu business yêu cầu loading spinner luôn hiển thị ít nhất 200 ms, đó là **UX timing policy riêng** và cần injection time source/logic test, không thể chỉ giả rằng StateFlow sẽ phát mọi state cho mọi collector.

## 18. Offline-first repository: kiểm thử cache, mạng và dữ liệu cũ

### 18.1. Repository trả Flow từ local source

Một pattern Android phổ biến:

~~~text
Room/Local Database -> Flow<List<Inspection>>
API refresh          -> writes transaction to local DB
UI collects          -> updated local Flow
~~~

Cache là nguồn render ổn định, network refresh là công việc thay đổi local DB. Với fixture U7, repository không được phát phiếu U8 sau logout/switch, ngay cả khi callback network đến muộn.

### 18.2. Fake data source kiểu reactive

~~~kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow

class FakeInspectionDao {
    private val state = MutableStateFlow<List<String>>(emptyList())

    fun observeIds(): Flow<List<String>> = state

    suspend fun replaceAll(ids: List<String>) {
        state.value = ids
    }
}
~~~

Fake này phù hợp với logic “upstream state thay đổi → downstream nhận”, nhưng **không chứng minh SQL transaction, Room invalidation hoặc migration**. Những behavior đó cần Room integration test riêng.

### 18.3. Test cache trước rồi network

~~~kotlin
@OptIn(ExperimentalCoroutinesApi::class)
@Test
fun observesCacheThenRefreshResult() = runTest {
    val dao = FakeInspectionDao()
    dao.replaceAll(listOf("INSP-204"))
    val observations = mutableListOf<List<String>>()

    backgroundScope.launch(UnconfinedTestDispatcher(testScheduler)) {
        dao.observeIds().collect { observations += it }
    }
    dao.replaceAll(listOf("INSP-204", "INSP-310"))

    assertEquals(
        listOf(
            listOf("INSP-204"),
            listOf("INSP-204", "INSP-310")
        ),
        observations
    )
}
~~~

`UnconfinedTestDispatcher` giúp test quan sát từng update có thứ tự khi fake cập nhật tuần tự. Với production Room, không giả emissions trùng hệt dưới mọi scheduler; chủ yếu cần test **state cuối, dữ liệu đúng account, transaction/refresh semantics**.

### 18.4. Network lỗi nhưng cache vẫn có

Đặc tả:

~~~text
Given:
  U7 cache contains INSP-204.
  Fake API throws IOException.
When:
  repository refresh is triggered.
Expect:
  cached inspection is not deleted.
  refresh status becomes Offline/RetryableFailure.
  user sees data age or stale status.
  cancellation is not translated into Offline.
~~~

Test riêng domain policy “giữ cache” thay vì dùng `Flow.catch { emit(emptyList()) }` khiến dữ liệu hợp lệ biến mất sau một lỗi mạng.

### 18.5. Dữ liệu cũ đến sau bản mới

Fake có request A đang fetch revision 7, request B đã trả revision 8. Repository phải kiểm **version/revision** và không overwrite revision 8 bằng 7; cancellation một job không thay bảo đảm nhất quán dữ liệu DB. Unit test nên assert current revision và số lần write; integration test dùng Room transaction/version condition thật.

### 18.6. Room DAO cần integration test

Một DAO có `@Query fun observe(): Flow<List<Entity>>` không giống FakeStateFlow hoàn toàn:

- Cần database mở/in-memory setup cho Android Room.
- Cần transaction và invalidation tracking đúng cách.
- Query/SQL constraints, thread pool và lifecycle DB là trách nhiệm Room.
- Virtual scheduler của `runTest` không tự làm Room background executor chạy đồng thời theo một thread.
- Test teardown phải đóng database, cancel collectors và chờ cleanup.

JUnit instrumented test hoặc JVM với Robolectric/setup phù hợp sẽ hữu ích; không viết assertion “`advanceUntilIdle()` chắc chắn chạy tất cả Room tasks thật” nếu chưa chủ động kiểm executors.

### 18.7. Kiểm nguyên tử với phiên bản

Ví dụ policy: server trả bản INSP-204 có `serverRevision=8`; local đang có revision 7 và draft chưa sync. Repository phải phân biệt **server snapshot** và **local draft**, không gọi `dao.replaceAll(server)` một cách mù quáng, làm mất chỉnh sửa đang chờ. Test tình huống này kiểm domain merge/conflict, còn cancellation chỉ bảo đảm coroutine hủy đúng.

### 18.8. Đổi account trong lúc đang tải

~~~text
t0: U7 requests inspections.
t1: user logs out, U8 logs in.
t2: U7 response arrives.
~~~

Test expected: U7 response bị drop hoặc chỉ lưu trong partition U7 được bảo vệ; **UI U8 không thấy phiếu U7**. Một `Job.cancel()` từ client là lớp bảo vệ nhưng không thay account scoping/cache authorization.

## 19. Lifecycle, repeatOnLifecycle và WorkManager có scope kiểm thử khác nhau

### 19.1. Activity/Fragment collection nên theo lifecycle

Một Activity/Fragment thường dùng `repeatOnLifecycle(Lifecycle.State.STARTED)` để collect UI Flow khi visible và hủy collector khi STOPPED. Với Jetpack Compose, `collectAsStateWithLifecycle` là lựa chọn liên quan để quan sát StateFlow theo lifecycle.

~~~kotlin
lifecycleScope.launch {
    repeatOnLifecycle(Lifecycle.State.STARTED) {
        viewModel.uiState.collect { state ->
            render(state)
        }
    }
}
~~~

Đây là **đoạn mã đặt trong Activity/Fragment**, cần AndroidX Lifecycle imports. Chỉ unit test `StateFlow.value` không chứng minh `repeatOnLifecycle` thực hủy collector khi STOPPED; dùng LifecycleRegistry/TestLifecycleOwner hoặc instrumented test phù hợp.

### 19.2. Lifecycle STOPPED khác viewModelScope cancelled

Nếu màn hình STOPPED, block `repeatOnLifecycle` có thể bị hủy; nhưng ViewModel có thể còn sống và đang sync cache. Khi STARTED trở lại, collector mới sẽ đọc state hiện hành; với StateFlow có thể không thấy những states trung gian lúc STOPPED. Test nên phản ánh business policy **theo vòng đời thực**.

### 19.3. Không giả process death chỉ bằng cancel Job

Hủy coroutine khi user rời màn khác với Android OS kill process:

- Cancel Job có thể chạy `finally` khi được dispatch.
- Process bị kill **không bảo đảm cleanup code chạy**.
- Dữ liệu cần sống qua process death phải được commit trong local DB/outbox/WorkManager.
- Test process death cần instrumentation/system controls, không thể chỉ dùng `TestScope.cancel()`.

### 19.4. WorkManager dùng scheduling semantics riêng

WorkManager có constraints, retry/backoff, unique work, process recreation và worker lifecycle; `kotlinx-coroutines-test.advanceTimeBy` **không thay** hệ thống lên lịch hoặc constraints của WorkManager.

Nếu cần test Worker:

- Tách business sync logic thành một `suspend use case` dễ unit test.
- Test `CoroutineWorker.doWork()` behavior và error mapping với worker test APIs.
- Dùng `WorkManagerTestInitHelper`/`TestDriver` theo AndroidX WorkManager testing setup để điều khiển constraints/delays khi được hỗ trợ.
- Integration/device test để xác minh background restrictions và app startup.

### 19.5. Cancellation của CoroutineWorker

Khi WorkManager stop worker, coroutine có thể bị cancel. Worker không được catch `CancellationException` rồi trả `Result.success()` như thể server đã nhận bản ghi. Nếu commit đang dở, outbox/retry phải biết trạng thái an toàn; test assert no false success và idempotent retry.

### 19.6. Background tasks nên có bộ ca kiểm riêng

| Mục tiêu | Tier tối thiểu |
| --- | --- |
| Retry exponential backoff formula | Unit `runTest` với injected clock/dispatcher |
| Work request constraints | WorkManager test harness |
| Worker stop/cancel mapping | Worker integration |
| Process death và work persistence | Instrumented/system test |
| Exactly-once server write | Backend/outbox/version integration |

Một coroutine test PASS về delay/cancellation không tự chứng minh upload sẽ tiếp tục sau khi người dùng swipe ứng dụng khỏi Recents.

## 20. Điều khiển race condition không cần Thread.sleep

### 20.1. CompletableDeferred tạo hai response độc lập

`CompletableDeferred` là một cổng điều khiển kết quả: test giữ request tại điểm suspend rồi tự quyết định request nào hoàn thành trước. Đây là công cụ tốt để mô phỏng “request A chậm hơn B” mà không phụ thuộc số milliseconds thật.

### 20.2. Guard theo generation cho API không hủy được hoàn toàn

~~~kotlin
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.launch

class LatestResultCoordinator(
    private val scope: CoroutineScope,
    private val load: suspend (String) -> List<String>
) {
    private var generation: Long = 0
    var visibleIds: List<String> = emptyList()
        private set

    fun search(query: String) {
        val ticket = ++generation
        scope.launch {
            val result = load(query)
            if (ticket == generation) {
                visibleIds = result
            }
        }
    }

    fun invalidate() {
        ++generation
    }
}
~~~

Đây là **mẫu bảo vệ kết quả hiển thị**, không thay cancellation. Production nên hủy request cũ bằng structured concurrency **và** cân nhắc ticket/account guard khi SDK callback không hợp tác. Với nhiều threads, guard cần state synchronization/Main confinement; ví dụ test chạy trên một scheduler.

### 20.3. Test B về trước, A về sau

~~~kotlin
import kotlinx.coroutines.CompletableDeferred

@Test
fun lateAResponseCannotOverwriteB() = runTest {
    val responseA = CompletableDeferred<List<String>>()
    val responseB = CompletableDeferred<List<String>>()
    val coordinator = LatestResultCoordinator(this) { query ->
        when (query) {
            "pump" -> responseA.await()
            "pump seal" -> responseB.await()
            else -> emptyList()
        }
    }

    coordinator.search("pump")
    runCurrent()
    coordinator.search("pump seal")
    runCurrent()

    responseB.complete(listOf("INSP-310"))
    runCurrent()
    assertEquals(listOf("INSP-310"), coordinator.visibleIds)

    responseA.complete(listOf("INSP-204"))
    runCurrent()
    assertEquals(listOf("INSP-310"), coordinator.visibleIds)
}
~~~

Không phải đợi 800 ms thật: test trực tiếp sắp xếp thứ tự hoàn thành B rồi A. Nếu xóa `ticket == generation` trong code, test sẽ phát hiện stale overwrite.

### 20.4. Account switch và generation

~~~kotlin
@Test
fun invalidateDropsResponseAfterLogout() = runTest {
    val delayed = CompletableDeferred<List<String>>()
    val coordinator = LatestResultCoordinator(this) {
        delayed.await()
    }

    coordinator.search("U7-inspections")
    runCurrent()
    coordinator.invalidate() // Logout / account changed.

    delayed.complete(listOf("INSP-204"))
    runCurrent()
    assertEquals(emptyList<String>(), coordinator.visibleIds)
}
~~~

UI bảo vệ không thay **cache partitioning**: backend/local DB cũng phải kiểm tenant/account để không ghi dữ liệu U7 vào partition U8.

### 20.5. Tại sao không chỉ verify số API calls?

Test assert `api.calls == 2` không chứng minh UI đúng: hai calls có thể đều hợp lệ nhưng A trả sau B và render sai. Cần ít nhất:

- Sự kiện hai request thực sự đã bắt đầu.
- Thứ tự điều khiển completion.
- B là kết quả cuối.
- A không làm stale UI update.
- Request cũ được cancel nếu contract yêu cầu.

### 20.6. Cancellation với CompletableDeferred

Nếu coroutine đã `await()` trên `CompletableDeferred`, hủy coroutine làm `await` ném CancellationException; **điều đó không đồng nghĩa Deferred được cancel** nếu Deferred không phải child của coroutine (ví dụ do fake tạo ngoài). Test nên kiểm `Job.isCancelled` hoặc log finally của request, không giả `responseA.isCancelled` là bắt buộc.

### 20.7. Test thứ tự subscribe rồi emit

Sắp xếp một test:

~~~text
t0 = create MutableSharedFlow(replay=0)
t1 = emit event without collector
t2 = launch collector
t3 = assert old event not delivered
t4 = emit new event
t5 = assert new event delivered
~~~

Điều này cho thấy một `SharedFlow` không phải persistent event queue và lỗi “mất notification” có thể do **subscription timing**, không phải Android framework ngẫu nhiên.

## 21. Flow operators khác: combine, buffer, conflate và flowOn

### 21.1. combine dùng latest values

~~~kotlin
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.combine

@OptIn(ExperimentalCoroutinesApi::class)
@Test
fun combineEmitsLatestPair() = runTest {
    val query = MutableStateFlow("pump")
    val activeOnly = MutableStateFlow(false)
    val snapshots = mutableListOf<Pair<String, Boolean>>()

    backgroundScope.launch(UnconfinedTestDispatcher(testScheduler)) {
        query.combine(activeOnly) { q, filter -> q to filter }
            .collect { snapshots += it }
    }

    activeOnly.value = true
    query.value = "pump seal"

    assertEquals(
        listOf(
            "pump" to false,
            "pump" to true,
            "pump seal" to true
        ),
        snapshots
    )
}
~~~

Test dùng collector eager để quan sát từng mutation; trong production StateFlow conflation có thể bỏ qua cặp trung gian, nhưng **cặp cuối luôn phải nhất quán theo upstream latest values**.

### 21.2. zip không giống combine

`zip` ghép emission thứ 1 của A với emission thứ 1 của B, rồi thứ 2 với thứ 2; nếu một Flow finite kết thúc sớm, kết quả có thể dừng. `combine` emit khi đã có giá trị từ cả hai, rồi cập nhật theo upstream mới. Khi test form/search filters, chọn operator theo business semantics và viết fixture khác tần suất emissions.

### 21.3. conflate/buffer không bảo toàn từng item trong mọi trường hợp

`conflate()` cho phép consumer nhận giá trị mới nhất trong khi bỏ qua một số giá trị trung gian nếu không theo kịp. `buffer(capacity)` cho producer và consumer chạy tách biệt hơn; buffer đầy với overflow strategy khác nhau có thể block/drop. Test cần chọn rõ:

- **Current state**: latest phù hợp, trung gian có thể mất.
- **Audit/command stream**: không được mất items, dùng channel/persistent outbox/transaction.
- **UI animation events**: có thể drop frames, nhưng không drop kết quả cuối.

### 21.4. flowOn thay context upstream

~~~kotlin
import kotlinx.coroutines.flow.flowOn
import kotlinx.coroutines.test.StandardTestDispatcher

@Test
fun flowOnUsesInjectedTestDispatcher() = runTest {
    val io = StandardTestDispatcher(testScheduler)
    val events = mutableListOf<String>()
    val source = flow {
        delay(400)
        emit("INSP-204")
    }.flowOn(io)

    val job = launch {
        source.collect { events += it }
    }
    advanceUntilIdle()
    job.join()

    assertEquals(listOf("INSP-204"), events)
    assertEquals(400L, testScheduler.currentTime)
}
~~~

`flowOn` chuyển execution context **upstream của nó**. Khi Flow production hardcode `flowOn(Dispatchers.IO)`, test virtual scheduler có thể không điều khiển delay ở upstream; inject context/dispatcher.

### 21.5. Không kiểm số emissions quá chặt nếu contract chỉ cần state

Ví dụ một UI search có thể emit Loading hai lần hoặc một lần tùy buffer/conflation, nhưng contract chỉ yêu cầu **kết quả cuối và không có dữ liệu cũ**. Test nên assert những chuyển trạng thái có ý nghĩa nghiệp vụ; tránh snapshot asserts vào thứ tự scheduler không được API hứa.

### 21.6. take(n) là cách đóng collector finite

`hotFlow.take(2).toList()` có thể là cách test một phần event sequence, nhưng nếu không có đủ hai emissions, test sẽ chờ mãi; dùng fake phát đủ, timeout và kiểm kết thúc. Với StateFlow, item đầu là **current value**; đừng quên tính nó khi chọn n.

## 22. Ma trận 80 ca kiểm thử coroutine, Flow và cancellation

Ma trận này là **test specification**, không phải kết quả đã thực thi. Fixture là dữ liệu tổng hợp; mỗi case độc lập trừ khi cùng một hàng mô tả nhiều bước. Khi chạy thật, ghi **tier (unit/integration/instrumented), build/version, dispatcher/scheduler, Given–When–Expect, actual evidence và PASS/FAIL/NOT_RUN/BLOCKED**.

### 22.1. Test dispatcher và virtual time

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| COR-01 | `runTest` gọi suspend `delay(1_000)` | Giá trị đúng, virtual clock tăng 1.000 ms mà không phải sleep thật |
| COR-02 | `StandardTestDispatcher` launch child, assert trước `runCurrent` | Child chưa chạy, test không nhầm thứ tự |
| COR-03 | Gọi `runCurrent` tại t=0 | Những tasks đến hạn chạy, future delay chưa chạy |
| COR-04 | `advanceTimeBy(299)` sau debounce 300 | Chưa có kết quả query |
| COR-05 | `advanceTimeBy(1)` rồi `runCurrent` tới mốc 300 | Query được emit đúng ranh giới |
| COR-06 | `advanceUntilIdle` với hai tasks delay 200 và 400 | Cả hai kết thúc theo thứ tự phù hợp, virtual time tới 400 |
| COR-07 | IO/Default TestDispatchers dùng chung scheduler | Một scheduler điều khiển toàn bộ tasks |
| COR-08 | Dispatcher ngoài subject tự tạo scheduler riêng | Test phát hiện thiếu injection hoặc scheduler mismatch |
| COR-09 | `UnconfinedTestDispatcher` launch child | Child bắt đầu eagerly tới suspension |
| COR-10 | Infinite collector chạy trong `backgroundScope` | Test kết thúc, collector tự được cancel |
| COR-11 | Infinite collector foreground không được hủy | Test cảnh báo/hết timeout thay vì giả PASS |
| COR-12 | Production dùng `Dispatchers.IO` thật | Đánh dấu virtual time không bao phủ IO; sửa injection/test tier |

### 22.2. Suspend function, exception và cancellation

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| COR-13 | `suspend` trả 3 * 4 sau delay | Kết quả 12, virtual time đúng |
| COR-14 | Input âm tới calculator | Ném đúng IllegalArgumentException |
| COR-15 | Child đang delay 500, cancel tại t=200 | Không chạy side effect sau delay |
| COR-16 | Cancel child rồi `cancelAndJoin` | Cleanup hoàn tất trước assertion |
| COR-17 | Fake API ném IOException | Domain fallback/error đúng, không báo Success |
| COR-18 | Fake API ném CancellationException | Không wrap thành Failure/IOException |
| COR-19 | Một child `async` fail | Test quan sát exception và parent policy đúng |
| COR-20 | `CoroutineScope` parent bị cancel | Child gắn cấu trúc bị cancel |
| COR-21 | CPU loop dài có `ensureActive` | Có thể dừng khi cancellation được đưa vào |
| COR-22 | `finally` giải phóng handle | Cleanup đúng một lần khi cancel |
| COR-23 | Suspending cleanup cần `NonCancellable` hẹp | Cleanup bounded; business work không thoát cancellation |
| COR-24 | Supervisor child fail | Siblings/parent theo supervisor policy, không che error |

### 22.3. Cold Flow, completion, error và StateFlow

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| COR-25 | Collect cold Flow hai lần | Upstream chạy hai lần, values đúng |
| COR-26 | Finite Flow emits 2 items | `toList()` trả đúng 2 items và complete |
| COR-27 | Flow emits 1 item rồi throws | Turbine `awaitItem` và `awaitError` đúng |
| COR-28 | Flow emits 2 items rồi completes | Turbine `awaitComplete` thành công |
| COR-29 | Flow vô hạn dùng `toList()` | Test được sửa sang take/cancel; không treo mãi |
| COR-30 | `MutableStateFlow` cập nhật 1 → 2 → 3 | `value=3`; không ép mọi collector thấy 1,2 |
| COR-31 | Set lại data class state bằng giá trị equals | Không coi đây là event mới |
| COR-32 | Mutable collection sửa in-place trong StateFlow | Test phát hiện state immutability/equality bug |
| COR-33 | StateFlow collector active eager | Giá trị hiện tại và update theo scheduler được quan sát |
| COR-34 | `stateIn(WhileSubscribed)` không có subscriber | Upstream chưa hoạt động theo sharing policy |
| COR-35 | `stateIn` có subscriber active | Upstream emit được đưa vào `value` |
| COR-36 | WhileSubscribed stop timeout=5.000 | Subscriber rời, upstream dừng theo virtual time |

### 22.4. SharedFlow, debounce và các operators

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| COR-37 | `SharedFlow(replay=0)` emit khi không subscriber | Old event không xuất hiện ở subscriber đến sau |
| COR-38 | `SharedFlow(replay=1)` emit A rồi B trước subscribe | Subscriber mới nhận replay B |
| COR-39 | SharedFlow subscriber đăng ký trước emit | Event được nhận đúng |
| COR-40 | SharedFlow buffer đầy và `tryEmit` | Test phản ánh buffer/overflow semantics, không giả luôn true |
| COR-41 | SharedFlow subscriber chậm | Producer suspend/drop theo strategy định nghĩa |
| COR-42 | Query đổi lúc t=200 trong debounce 300 | Query trước bị bỏ, query sau emit t=500 |
| COR-43 | Query giữ nguyên vượt 300 ms | Emit đúng 1 normalized query |
| COR-44 | Hai raw queries khác nhau nhưng trim thành cùng value | `distinctUntilChanged` tránh request trùng |
| COR-45 | `combine` query và activeOnly | Cặp latest values nhất quán |
| COR-46 | `zip` hai nguồn khác số items | Ghép theo cặp, không nhầm với combine |
| COR-47 | `conflate` với consumer chậm | Có thể bỏ item trung gian, latest state đúng |
| COR-48 | `flowOn(io)` với test dispatcher | Upstream delay theo scheduler chung |

### 22.5. Cancellation giữa requests, callbackFlow, retry

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| COR-49 | `collectLatest` item 1 chậm, item 2 đến | Item 1 bị cancel, chỉ item 2 tạo side effect |
| COR-50 | `flatMapLatest` request A delay 800, B delay 100 | Sau B, A không emit stale result |
| COR-51 | API blocking không tôn trọng cancel | Unit + integration phát hiện, freshness guard bảo vệ UI |
| COR-52 | `CompletableDeferred` B hoàn tất trước A | Latest result luôn B |
| COR-53 | Account switch U7 → U8 khi U7 request pending | U7 result không xuất hiện trong UI U8 |
| COR-54 | `callbackFlow` collector bắt đầu | Callback source có 1 listener |
| COR-55 | Callback emit một sự kiện | Subscriber nhận đúng ID |
| COR-56 | Cancel callbackFlow collector | `awaitClose` unregister, listener count=0 |
| COR-57 | Callback chạy sau unregister do race | Không ghi stale UI, API-specific behavior test riêng |
| COR-58 | `Flow.catch` gặp IOException từ upstream | Emit fallback theo policy |
| COR-59 | `Flow.catch` gặp cancellation | Không biến cancel thành thành công giả |
| COR-60 | `retryWhen` fail 2 lần, thành công lần 3 | 3 attempts, virtual backoff 100+200 ms |

### 22.6. Timeout, ViewModel và lifecycle

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| COR-61 | Cancel job đang chờ retry delay | Không phát request tiếp sau cancellation |
| COR-62 | `withTimeoutOrNull(500)` bao delay 800 | Trả null ở t=500 ảo |
| COR-63 | Timeout cancellation bị `catch(Exception)` nuốt | Test phát hiện sai policy và sửa xử lý |
| COR-64 | ViewModel `load()` trả list INSP-204 | State cuối Success đúng, Rule setMain/resetMain |
| COR-65 | Fake repository suspend tại Deferred | Loading tồn tại tới khi fake hoàn thành |
| COR-66 | `ViewModelStore.clear()` khi load pending | Job bị hủy và cleanup được quan sát |
| COR-67 | Activity STOPPED rồi STARTED | UI collector dừng/đăng ký lại theo lifecycle, không đồng nghĩa VM bị clear |
| COR-68 | Hot Flow collector lâu dài trong `backgroundScope` | Test kết thúc và dọn collector, không leak |

### 22.7. Offline, Room, WorkManager, security và test evidence

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| COR-69 | Fake cache có INSP-204, network trả INSP-310 | State/Flow thể hiện dữ liệu được cập nhật đúng |
| COR-70 | Cache U7 hợp lệ, API ném IOException | Không xóa cache, báo offline riêng |
| COR-71 | Response revision 7 đến sau revision 8 | DB/repository không ghi đè revision mới |
| COR-72 | Logout/tenant switch trong lúc fetch | Không rò dữ liệu account cũ |
| COR-73 | Room observe + transaction write | Integration test kiểm SQL/invalidation thật, không dựa chỉ fake |
| COR-74 | Room test dùng external executor | Đồng bộ đúng với executor/test tier; không giả runTest quản lý mọi thread |
| COR-75 | WorkManager constraints chưa đáp ứng | Worker không được giả đã sync thành công |
| COR-76 | CoroutineWorker bị stop/cancel | Không nuốt cancellation hoặc trả false Success |
| COR-77 | App process kill thật | Dữ liệu cần sống lâu còn trong DB/WorkManager; instrumentation riêng |
| COR-78 | Retry POST sau timeout mơ hồ | Idempotency/version check ngăn lưu phiếu trùng |
| COR-79 | CI test suite chạy lặp lại nhiều lần | Không phụ thuộc `Thread.sleep`/timing may rủi; kết quả ổn định |
| COR-80 | Chưa chạy instrumented/real WorkManager tests | Ghi NOT_RUN/BLOCKED, không suy PASS từ `runTest` |

### 22.8. Ví dụ record Given–When–Expect

~~~text
Case ID: COR-52
Tier: JVM coroutine unit
Given:
  User U7.
  Query A="pump" has CompletableDeferred<List<String>> A.
  Query B="pump seal" has CompletableDeferred<List<String>> B.
  Coordinator policy: last explicit query wins.
When:
  Start A, then B.
  Complete B with [INSP-310].
  Complete A later with [INSP-204].
Expect:
  visibleIds == [INSP-310] after B.
  visibleIds stays [INSP-310] after A.
  No leaked U7 data if account changes.
Evidence:
  Unit test assertions and fake completion order.
Result:
  PASS/FAIL/NOT_RUN, filled only when executed.
~~~

### 22.9. Chứng cứ không được đánh tráo giữa các tầng

Một test `runTest { advanceUntilIdle() }` pass chứng minh behavior của **Kotlin logic khi các dependencies do test điều khiển**. Nó chưa chứng minh:

- Room transaction thực hoạt động đồng bộ trên device.
- HTTP transport đã cancel socket request.
- Activity `repeatOnLifecycle` được OS gọi ở đúng lúc.
- WorkManager đã phục hồi sau process death.
- Android SDK callback không phát event muộn sau unregister.

Nếu cần quyết định release liên quan các hành vi trên, bổ sung integration/instrumented tests và ghi rõ thiết bị/OS/build/harness được kiểm.

## 23. Tình huống tích hợp: Search Flow với debounce và latest-result

### 23.1. Hợp đồng của pipeline

Ứng dụng nhận input từ màn tìm kiếm. Trong mỗi query:

1. Chuẩn hóa chuỗi.
2. Đợi 300 ms; bỏ input bị thay thế quá nhanh.
3. Chỉ xử lý query khác lần trước.
4. Phát Loading cho query được nhận.
5. Chạy search trên dispatcher được inject.
6. Chuyển tới Ready/Error gắn với query, không dùng dữ liệu từ query đã bị hủy.

### 23.2. Model trạng thái có query identity

~~~kotlin
sealed interface SearchScreenState {
    object Idle : SearchScreenState
    data class Loading(val query: String) : SearchScreenState
    data class Ready(
        val query: String,
        val ids: List<String>
    ) : SearchScreenState
    data class Offline(val query: String) : SearchScreenState
}
~~~

Gắn `query` vào state giúp test biết một Ready thuộc tìm kiếm nào, không chỉ so số lượng IDs. Trong app nhiều accounts nên thêm account/tenant scope theo chính sách.

### 23.3. Pipeline dùng Flow

~~~kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.withContext
import java.io.IOException

class SearchFlowUseCase(
    private val queries: Flow<String>,
    private val ioDispatcher: CoroutineDispatcher,
    private val search: suspend (String) -> List<String>
) {
    @OptIn(FlowPreview::class, ExperimentalCoroutinesApi::class)
    fun states(): Flow<SearchScreenState> =
        queries
            .map { it.trim() }
            .debounce(300)
            .distinctUntilChanged()
            .flatMapLatest { query ->
                flow<SearchScreenState> {
                    if (query.isBlank()) {
                        emit(SearchScreenState.Idle)
                    } else {
                        emit(SearchScreenState.Loading(query))
                        val ids = withContext(ioDispatcher) {
                            search(query)
                        }
                        emit(SearchScreenState.Ready(query, ids))
                    }
                }.catch { error ->
                    when (error) {
                        is CancellationException -> throw error
                        is IOException ->
                            emit(SearchScreenState.Offline(query))
                        else -> throw error
                    }
                }
            }
}
~~~

Lỗi mạng cho query đang chạy phát Offline gắn đúng query; cancellation khi query mới tới **không bị chuyển thành Offline**. Trong sản phẩm thật, nên kết hợp cache flow để vẫn hiển thị bản đã lưu theo account/tenant và kiểm revision.

### 23.4. Test tích hợp pipeline, không sleep

~~~kotlin
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.test.StandardTestDispatcher

@OptIn(ExperimentalCoroutinesApi::class)
@Test
fun searchPipelineIgnoresObsoleteRequest() = runTest {
    val input = MutableSharedFlow<String>()
    val seen = mutableListOf<SearchScreenState>()
    val pipeline = SearchFlowUseCase(
        queries = input,
        ioDispatcher = StandardTestDispatcher(testScheduler),
        search = { query ->
            if (query == "pump") {
                delay(800)
                listOf("INSP-204")
            } else {
                delay(100)
                listOf("INSP-310")
            }
        }
    )
    backgroundScope.launch(UnconfinedTestDispatcher(testScheduler)) {
        pipeline.states().collect { seen += it }
    }

    input.emit("pump")          // t=0
    runCurrent()
    advanceTimeBy(300)          // t=300, A starts
    runCurrent()
    advanceTimeBy(200)          // t=500
    input.emit("pump seal")     // A cancelled when B is accepted
    runCurrent()
    advanceTimeBy(300)          // t=800, B starts
    runCurrent()
    advanceTimeBy(100)          // t=900, B completes
    runCurrent()

    val latest = SearchScreenState.Ready(
        "pump seal", listOf("INSP-310")
    )
    assertEquals(latest, seen.last())

    advanceTimeBy(1_000)        // t=1900, A was due at t=1100
    runCurrent()
    assertEquals(latest, seen.last())
    assertEquals(
        false,
        seen.contains(
            SearchScreenState.Ready("pump", listOf("INSP-204"))
        )
    )
}
~~~

**Điểm cần giải thích:** query `pump seal` được nhập lúc t=500 nhưng chỉ được debounce tại t=800; khi phát query mới, `flatMapLatest` hủy flow/request A. Dữ liệu A nếu không bị hủy sẽ đến t=1.100, nhưng test vẫn advance qua mốc này và xác nhận không có Ready("pump").

### 23.5. Test cancellation trực tiếp cho request cũ

Ngoài assert UI, bổ sung log trong fake:

~~~kotlin
val cancelledQueries = mutableListOf<String>()
val search: suspend (String) -> List<String> = { query ->
    try {
        delay(if (query == "pump") 800 else 100)
        listOf(query)
    } finally {
        if (!kotlin.coroutines.coroutineContext.isActive) {
            cancelledQueries += query
        }
    }
}
~~~

Ví dụ cần import `kotlinx.coroutines.isActive` và `kotlin.coroutines.coroutineContext` trong file test. Khi fake bắt đầu request A trước khi B đến, sau query mới test kỳ vọng `cancelledQueries` chứa "pump". **Không kiểm cancellation chỉ từ việc kết quả A không xuất hiện**; một guard theo generation cũng có thể khiến A không hiển thị dù I/O chưa dừng.

### 23.6. Nếu cần bảo đảm kết quả theo account

Gắn query với `sessionGeneration` và account ID khi nhận. Khi user U7 logout, clear/invalidate scope hoặc generation; response A của U7 không được ghi vào `StateFlow` của U8. Đây là assertion bảo mật dữ liệu, không chỉ chuyện thứ tự UI.

### 23.7. Tách unit và integration hợp lý

Unit test pipeline trên kiểm **debounce, latest, error mapping**. Integration test Room/cache kiểm **lưu dữ liệu đúng transaction/tenant**; HTTP integration test kiểm client cancel request; UI/lifecycle test kiểm collector STARTED/STOPPED. Không cố nhồi mọi thứ vào một `runTest` có hàng chục mocks không thể chẩn đoán.

## 24. Sai lầm thường gặp và cách đọc một test thất bại

**“`runTest` là cách viết khác của `runBlocking`.”** Không. `runTest` có `TestScope`, virtual scheduler, delay skipping và kiểm uncompleted/uncaught coroutine work; `runBlocking` thông thường không tự điều khiển thời gian ảo.

**“Viết `delay(500)` trong test là vẫn tốn 500 ms thật.”** Không nếu delay đó chạy trên dispatcher dùng `TestCoroutineScheduler`; có thể tốn thời gian thật khi code nhảy sang dispatcher/SDK bên ngoài scheduler.

**“`advanceUntilIdle()` sẽ tự xử lý mọi thứ trong Android app.”** Không. Nó chỉ kiểm các công việc trong phạm vi scheduler; không làm Room executors, WorkManager/OS hay socket timeout hoạt động theo đồng hồ ảo.

**“`StandardTestDispatcher` chạy `launch` ngay tức thì.”** Không mặc định; task thường được enqueue và cần `runCurrent`, suspend/yield hoặc advance scheduler.

**“`UnconfinedTestDispatcher` là lựa chọn luôn đúng vì ít phải gọi runCurrent.”** Sai. Eager execution có thể che scheduling bugs; dùng có chủ đích cho collector subscription.

**“Hai TestDispatchers mới tạo đều tự chia sẻ scheduler.”** Không luôn. Phải bảo đảm chung scheduler, đặc biệt nếu khởi tạo một cái trước `Dispatchers.setMain`.

**“Thay Main dispatcher trong JVM test là thừa.”** Không khi `viewModelScope` hoặc code cần Main; thiếu nó thường gây lỗi initialization trên JVM.

**“`Dispatchers.setMain` không cần reset.”** Sai. Đây là global override, phải dọn sau test để không ảnh hưởng suite khác.

**“Tạo `MainDispatcherRule` là đã test Android Activity lifecycle.”** Không. Rule chỉ thay dispatcher, không giả trạng thái STARTED/STOPPED hoặc configuration changes.

**“`advanceTimeBy(300)` bảo đảm chạy cả task hẹn đúng t=300.”** Không nên giả thế với API hiện hành; gọi `runCurrent()` để thực thi tasks ở điểm đích.

**“`currentTime` trong TestScheduler là thời gian UTC.”** Sai. Nó là milliseconds virtual scheduler, không phải clock hệ điều hành.

**“Muốn test debounce cứ `Thread.sleep(301)`.”** Không nên. Điều này làm CI chậm, flaky và không chứng minh chính xác boundary.

**“`Flow` tạo ra là đã chạy upstream.”** Cold Flow chưa chạy trước khi có collector/terminal operator.

**“`toList()` an toàn cho mọi Flow.”** Không. StateFlow/SharedFlow nóng thường không complete; cần `take`, Turbine, cancel hoặc backgroundScope.

**“Turbine là một phần của kotlinx-coroutines-test.”** Không. Đây là thư viện độc lập, có timeout riêng dựa wall-clock.

**“Chỉ gọi `expectNoEvents()` là đã chứng minh chưa emit trong 300 ms.”** Không. Phải advance virtual time đúng 299 ms trước assert.

**“StateFlow là event queue, phải nhận từng update.”** Sai. StateFlow là latest state có conflation.

**“Gán cùng một value vào MutableStateFlow là phát lại event.”** Không; equality-based suppression có thể làm không emit.

**“Sửa mutable list in-place rồi giữ nguyên StateFlow object là observable.”** Không bảo đảm, dễ tạo state bất nhất; dùng immutable snapshots.

**“Chỉ đọc `stateIn.value` là tự khởi động `SharingStarted.WhileSubscribed`.”** Không. Sharing có thể cần subscriber hoạt động.

**“`replay=0` trong SharedFlow vẫn giữ event nếu chưa có subscriber.”** Sai. Các events có thể bị bỏ theo semantics.

**“`replay=1` là một persistent navigation queue.”** Không. Event cũ có thể bị phát lại và mất khi process chết.

**“`tryEmit` trả true là tất cả subscribers đã nhận.”** Sai. Kết quả có liên quan buffer/overflow, không chứng minh xử lý business event.

**“`collectLatest` hủy được mọi blocking I/O ngay lập tức.”** Sai. Cancellation là cooperative; test I/O integration và freshness guard khi cần.

**“`flatMapLatest` hủy một HTTP POST nghĩa là server rollback.”** Sai. Lệnh đã commit cần idempotency, version và xử lý unknown outcome.

**“Nếu UI đúng kết quả cuối thì chắc request cũ được cancel.”** Không. Guard có thể bỏ kết quả dù request còn chạy; test cả cancellation signal/cleanup.

**“`CancellationException` nên chuyển thành lỗi offline.”** Sai. Đây thường là tín hiệu scope ngừng quan tâm; rethrow hoặc xử lý đúng boundary.

**“`Flow.catch` bắt cả exception của downstream collector.”** Không; nó chỉ bắt upstream exceptions theo vị trí operator.

**“`catch (Exception)` và trả emptyList luôn an toàn.”** Không. Nó che lỗi, phân biệt empty data với offline sai và có thể nuốt cancellation.

**“`Job.cancel()` đồng nghĩa cleanup đã hoàn tất.”** Chưa. Chờ `join()`/`cancelAndJoin()` nếu cần assert `finally`.

**“`finally` có thể suspend tùy ý dù Job đã cancelled.”** Không. Chỉ dùng `NonCancellable` hẹp cho cleanup suspend thực sự cần.

**“`NonCancellable` bọc cả business request giúp test dễ hơn.”** Nguy hiểm; làm mất cấu trúc hủy và sinh side effect cũ.

**“`SupervisorJob` biến mọi exception thành không quan trọng.”** Không. Nó thay propagation policy, lỗi vẫn cần quan sát và xử lý.

**“`callbackFlow` tự gỡ listener, không cần `awaitClose`.”** Sai. Cần cleanup đúng đăng ký, test listenerCount=0 sau cancel.

**“`trySend` luôn giao mọi event cho collector.”** Không. Có thể fail/drop theo channel capacity/closing/buffer semantics.

**“`retryWhen` chỉ cần retry tới khi thành công.”** Không. Phải giới hạn attempts/backoff, xử lý cancellation và idempotency/deadline.

**“`withTimeout` và runTest timeout là cùng một policy.”** Không. Một cái là timeout code đang kiểm, một cái là giới hạn test run.

**“`ViewModelStore.clear()` chỉ đổi một flag.”** ViewModel infrastructure có thể cancel `viewModelScope`; test phải assert job/cleanup, không chỉ state.

**“Activity STOPPED chắc chắn hủy viewModelScope.”** Không. Nó thường hủy lifecycle-based UI collector, không nhất thiết clear ViewModel.

**“WorkManager sống qua process death vì nó dùng coroutine.”** Không. Persistence/scheduling của WorkManager là cơ chế riêng của AndroidX/OS.

**“Fake MutableStateFlow chứng minh Room transaction đúng.”** Không. Room SQL/invalidation cần integration test.

**“Ngăn stale UI result là đủ để bảo vệ account data.”** Không. Cache partition, backend authorization và revision policy vẫn quan trọng.

**“Hai requests cùng về không lỗi vì cùng một test thread.”** Thứ tự bất đồng bộ vẫn có thể tạo race; dùng Deferred điều khiển order.

**“Một test chạy PASS một lần chứng minh không flaky.”** Không. Chạy lặp trong CI, loại real sleeps, tránh phụ thuộc thứ tự tests/global dispatcher state.

**“Mock `runTest` pass là đã kiểm Google/Firebase/Room/OS API thật.”** Không. Ghi rõ tier, test environment và giới hạn của fake.

### 24.1. Cách chẩn đoán test treo

Khi test `runTest` treo/hết timeout:

1. Có collector hot Flow chưa cancel ngoài `backgroundScope`?
2. Có `launch` trong component nhưng không dùng test scheduler?
3. Có `Thread.sleep`/blocking I/O hoặc `Dispatchers.IO` hardcoded?
4. Có `emit` SharedFlow đang chờ subscriber chậm/buffer?
5. Có `CompletableDeferred.await()` mà test chưa complete?
6. Có `retryWhen` không có giới hạn?
7. Có `NonCancellable` cleanup chờ vô hạn?

Không kéo timeout lên vô hạn để bỏ qua vấn đề; hãy xác định nguồn waiting và làm rõ owner của job.

### 24.2. Cách chẩn đoán test flaky

Nếu test chỉ fail trên CI, điều tra:

- Real-time sleeps, wall-clock, timezone.
- Schedulers không chia sẻ hoặc leaked Main override từ test trước.
- Tests chạy song song cùng sử dụng global Main.
- Event order không được API cam kết nhưng assertion lại quá chặt.
- Fake đã dùng shared mutable state không được reset.
- Room/HTTP callback sử dụng executors thực.
- Coroutine bị launch ngoài test scope và báo exception sau khi test xong.

Mục tiêu không phải chỉ tăng wait time, mà **làm timing explicit và bảo đảm cleanup cho từng test**.

## 25. Checklist thiết kế và phát hành bộ kiểm thử

### 25.1. Quy trình 18 bước

1. **Xác định contract** của suspend function/Flow: values, error, cancellation, completion và lifecycle.
2. **Phân loại state với event:** current state dùng StateFlow; one-shot event có owner/replay rõ; durable commands dùng persistence.
3. **Inject dispatcher/scope/clock** ở boundaries cần điều khiển.
4. **Viết fake repository** có khả năng đợi, ném lỗi và ghi call/cancel history.
5. **Khởi tạo `runTest`**, dùng cùng `testScheduler` cho mọi TestDispatchers.
6. **Set/reset Main** bằng JUnit Rule nếu test ViewModel hoặc code gọi Main.
7. **Test giá trị/happy path** của suspend function trước.
8. **Test `StandardTestDispatcher` ordering** bằng `runCurrent` và assert trước/sau start.
9. **Test virtual-time boundaries** 299/300, 499/500 và thời điểm response đến muộn.
10. **Test cold Flow** bằng finite collectors hoặc Turbine có completion/error.
11. **Test StateFlow** theo latest state và xác định subscription requirement của `stateIn`.
12. **Test SharedFlow** theo replay/buffer, nhất là không có subscriber.
13. **Test cancellation** parent-child, `CancellationException` propagation và cleanup.
14. **Test race và stale response** với `CompletableDeferred`, không dùng sleep may rủi.
15. **Test ViewModel/lifecycle** theo loại owner và các trạng thái STOPPED/cleared.
16. **Test Room/WorkManager riêng** bằng integration/instrumentation khi cần.
17. **Chạy bộ tests lặp lại trong CI** với fake reset và không dùng global leaked state.
18. **Ghi evidence đúng tier** và không tuyên bố đã test background/system từ một unit pass.

### 25.2. Checklist test scheduler

- [ ] `runTest` được dùng cho suspend/coroutine tests thích hợp.
- [ ] Tất cả `TestDispatcher` phụ chia sẻ `testScheduler`.
- [ ] Nếu dùng `MainDispatcherRule`, setMain trước tạo ViewModel và resetMain sau test.
- [ ] Không tạo `StandardTestDispatcher()` sớm không kiểm soát scheduler.
- [ ] Không dùng `Thread.sleep` để đợi coroutine tests.
- [ ] `runCurrent` kiểm tasks hiện tại, `advanceTimeBy` kiểm thời gian và ranh giới.
- [ ] `advanceUntilIdle` chỉ dùng khi có số lượng tasks hữu hạn.
- [ ] Background infinite jobs ở `backgroundScope` hoặc được cancel/join rõ.
- [ ] Wall-clock/business deadline dùng fake clock riêng.
- [ ] Test có timeout bounded để phát hiện deadlock, không kéo vô hạn.

### 25.3. Checklist Flow và state

- [ ] Cold Flow completion/error được assert, không chỉ các items.
- [ ] Hot Flow không dùng `toList()` vô hạn.
- [ ] StateFlow test latest `value`, chấp nhận conflation đúng contract.
- [ ] `StateFlow` initial value được đưa vào expected results khi cần.
- [ ] `stateIn(WhileSubscribed)` có subscriber trong test.
- [ ] Stop timeout/restart sharing được test nếu ảnh hưởng business.
- [ ] SharedFlow replay=0/replay=1/buffer có ca subscribe trước/sau emit.
- [ ] `tryEmit` return value không bị đồng nhất với successful delivery.
- [ ] `debounce` kiểm ranh giới và distinct behavior.
- [ ] `flatMapLatest`/`collectLatest` kiểm stale result và cancellation.
- [ ] `callbackFlow` dùng `awaitClose` và assert listener cleanup.
- [ ] Flow error mapping không nuốt `CancellationException`.

### 25.4. Checklist ViewModel và offline-first

- [ ] `viewModelScope` được kiểm với Main test dispatcher.
- [ ] `Loading/Success/Failure` có các tests độc lập.
- [ ] Test cancellation khi ViewModel cleared; không giả STOPPED là cleared.
- [ ] Fake API có latency, error và controllable completion.
- [ ] Callback/repository response sau logout không làm rò account data.
- [ ] Local draft hoặc revision mới không bị response cũ overwrite.
- [ ] Room SQL/invalidation/transaction test ở integration tier.
- [ ] WorkManager constraints/retry/process death test ở tier phù hợp.
- [ ] UI lifecycle collector có test STARTED/STOPPED nếu ảnh hưởng chức năng.

### 25.5. Checklist reliability, privacy và QA

- [ ] Test lỗi race A/B không chỉ assert số API calls.
- [ ] Test phân biệt lỗi network với user cancellation.
- [ ] Không retry destructive API call khi thiếu idempotency/version.
- [ ] Fake và fixture không chứa dữ liệu người dùng thật.
- [ ] Test logs không tiết lộ auth token/địa chỉ/ảnh nhạy cảm.
- [ ] Shared mutable globals, Rule và background jobs được dọn sau test.
- [ ] Có test cho cancel trước start, giữa delay, sau response, khi cleanup.
- [ ] Evidence ghi đúng code revision, coroutine/AndroidX versions và test tier.
- [ ] NOT_RUN/BLOCKED không bị biến thành PASS khi chưa chạy instrumented test.

### 25.6. Tiêu chí nghiệm thu tối thiểu

~~~text
Deterministic:
  No arbitrary real sleeps or scheduler mismatch.

Observable:
  Values, errors, cancellation, cleanup and state are asserted.

Lifecycle-aware:
  Jobs and Flow collectors have explicit owners.

Data-correct:
  No stale result, cross-account leak or accidental draft overwrite.

Resource-safe:
  Callbacks/collectors are cancelled or unregistered.

Platform-aware:
  Room, WorkManager and UI lifecycle have separate integration evidence.
~~~

**Một bộ test đáng tin không phải bộ test luôn xanh:** nó phải đỏ đúng lúc code phá cancellation, cho kết quả cũ ghi đè, rò callback, hoặc sửa dữ liệu không được phép.

## 26. Bài tập thực hành

**Quy ước:** Mỗi bài là tình huống độc lập. Thời gian `t` tính bằng **milliseconds ảo** từ 0, trừ khi đề ghi khác. Không dùng dữ liệu bài trước cho bài sau. Nếu đề chưa nói về Room/OS, chỉ kết luận trong phạm vi coroutine unit test.

### Bài tập 1 — Coroutine mới đã chạy chưa?

~~~kotlin
runTest {
    val events = mutableListOf<String>()
    launch { events += "A" }
    val before = events.toList()
    runCurrent()
    val after = events.toList()
}
~~~

Giả sử `StandardTestDispatcher` mặc định. `before` và `after` lần lượt chứa gì? Nếu bỏ `runCurrent()`, tại sao assertion ngay sau `launch` có thể fail?

### Bài tập 2 — Ranh giới delay

~~~kotlin
runTest {
    var done = false
    launch { delay(500); done = true }
    runCurrent()
    advanceTimeBy(499)
    // Assert A
    advanceTimeBy(1)
    // Assert B
    runCurrent()
    // Assert C
}
~~~

Nêu kỳ vọng `done` tại A, B, C và giải thích ranh giới inclusive/exclusive của virtual scheduler. Cần lời giải không dựa `Thread.sleep`.

### Bài tập 3 — Hai TestDispatchers khác scheduler

~~~kotlin
val ioDispatcher = StandardTestDispatcher() // Created before runTest.
runTest {
    launch(ioDispatcher) { delay(300); done = true }
    advanceUntilIdle()
}
~~~

Vì sao có thể không chạy đúng như kỳ vọng? Sửa bằng cách truyền scheduler và nêu trường hợp cần set/reset Main.

### Bài tập 4 — Cold Flow collect hai lần

~~~kotlin
var count = 0
val ids = flow {
    count++
    emit("INSP-204")
    emit("INSP-310")
}
~~~

Hai lần `ids.toList()` trả gì, biến `count` sau đó bằng bao nhiêu? Nếu đổi thành StateFlow có cùng dữ liệu latest, cách hiểu có gì khác?

### Bài tập 5 — StateFlow có phải queue không?

~~~kotlin
val state = MutableStateFlow(0)
state.value = 1
state.value = 2
state.value = 3
~~~

Khi một StandardTestDispatcher collector đến sau mới bắt đầu, giá trị nào chắc chắn đọc được từ `state.value`? Có được assert mọi collector nhìn thấy 1,2,3 không? Khi nào event queue bền vững cần cơ chế khác?

### Bài tập 6 — stateIn WhileSubscribed

Cho `stateIn(scope, SharingStarted.WhileSubscribed(5_000), 0)` từ một cold upstream. Test chỉ đọc `state.value` và thấy 0, sau đó update fake upstream nhưng vẫn thấy 0. Hãy giải thích nguyên nhân khả dĩ và cách mở một subscriber đúng lúc bằng `backgroundScope`. Khi subscriber rời, phải test mốc 4.999/5.000 như thế nào?

### Bài tập 7 — SharedFlow không có subscriber

~~~kotlin
val messages = MutableSharedFlow<String>(replay = 0)
messages.emit("go-INSP-204")
// Subscriber chỉ bắt đầu sau dòng này.
~~~

Subscriber mới có nhận old event không? Nếu đổi replay=1 thì sao? Tại sao replay=1 có thể tạo navigation lặp sau rotate?

### Bài tập 8 — Debounce 300 ms

Input được gửi:

~~~text
t=0:   "pump"
t=200: "pump seal"
t=499: no more input
t=500: no more input
~~~

Cho pipeline `trim -> debounce(300) -> distinctUntilChanged()`. Giá trị nào được emit, tại thời điểm nào? `advanceTimeBy(1)` từ t=499 có cần `runCurrent()` trước assert không?

### Bài tập 9 — collectLatest

Flow emit item 1 lúc t=0 và item 2 lúc t=100. `collectLatest` thực hiện `delay(200)` trước khi ghi item vào `finished`. Sau khi Flow hoàn thành và collection xử lý xong, `finished` gồm những items nào? Mốc ghi kết quả gần đúng là bao nhiêu?

### Bài tập 10 — retryWhen backoff

Một Flow fail IOException ở hai lần đầu, thành công ở lần thứ ba. `retryWhen` dùng delay `(attempt + 1) * 100L` với attempt 0,1. Các lần gọi xảy ra ở thời điểm nào; virtual clock khi thành công bằng bao nhiêu? Nếu user cancel khi đang delay lần đầu, có nên thử lần thứ hai?

### Bài tập 11 — Cancellation và finally

Một coroutine ghi sự kiện `"opened"`, gọi `delay(5_000)` trong `try`, rồi ghi `"closed"` ở `finally`. Test gọi `runCurrent()`, sau đó `cancelAndJoin()` tại t=0. Hỏi events cuối, có `"after-delay"` không, và vì sao `cancelAndJoin` tốt hơn chỉ `cancel` khi assert resource cleanup?

### Bài tập 12 — callbackFlow leak

Source giả có `listenerCount` ban đầu bằng 0. `callbackFlow` đăng ký một listener khi collector bắt đầu, phát event INSP-204, sau đó collector bị hủy. Cần các assertions nào để chứng minh không leak? Nếu callback INSP-310 đến sau unregister, dữ liệu nào được phép hiển thị?

### Bài tập 13 — Hai request trả sai thứ tự

~~~text
Request A for pump starts at t=0, expected result [INSP-204].
Request B for pump seal starts at t=200, result [INSP-310].
B completes before A.
Policy: latest explicit user query wins.
~~~

Hãy thiết kế test bằng `CompletableDeferred` cho từng request, assert state sau B rồi sau A. Tại sao chỉ kiểm API call count bằng 2 là chưa đủ?

### Bài tập 14 — Logout trong lúc tải

U7 đang tải danh sách có INSP-204. Trước khi API trả, user logout và U8 login. Response của U7 đến muộn. Test cần chứng minh ít nhất những bất biến gì về UI, local cache partition, generation và permission? Hủy request có đủ để bảo vệ dữ liệu không?

### Bài tập 15 — Fake StateFlow và Room thực

Một fake DAO dùng `MutableStateFlow<List<Inspection>>` đã PASS test “ghi phiếu xong Flow phát list mới”. Có thể kết luận Room transaction rollback, invalidation, unique index và migration hoạt động chính xác không? Cần tầng kiểm thử, setup và assertions nào bổ sung?

### Bài tập 16 — WorkManager và thời gian ảo

Một `CoroutineWorker` cần mạng, có retry/backoff và phải tiếp tục sau process death. Developer viết:

~~~kotlin
runTest {
    advanceTimeBy(60_000)
    assertEquals(true, workerFinished)
}
~~~

Test này chứng minh được điều gì nếu business logic được inject scheduler? Điều gì nó **không chứng minh** về WorkManager/Android OS? Cần dụng cụ test nào?

### Bài tập 17 — withTimeoutOrNull

Trong `runTest`:

~~~kotlin
val result = withTimeoutOrNull(500) {
    delay(800)
    "OK"
}
~~~

Giả sử bắt đầu tại virtual t=0, `result` là gì và `currentTime` bằng bao nhiêu? Tại sao không áp điều này để suy kết quả timeout socket OkHttp chạy trên real dispatcher?

### Bài tập 18 — Revision 8 và revision 7

Cache INSP-204 có revision 7; response B mới ghi revision 8 thành công. Response A cũ chứa revision 7 đến sau. Nêu phép kiểm transaction/revision trước khi update DB và cách test để không mất bản mới. Nếu local draft chưa đồng bộ có revision riêng, cần thêm policy gì?

### Bài tập 19 — Kết hợp debounce và latest

~~~text
Debounce 300 ms.
t=0:   input pump.
t=300: A starts (network delay 800 ms).
t=500: input pump seal.
t=800: B starts (network delay 100 ms).
t=900: B completes with INSP-310.
t=1100: A would complete with INSP-204.
~~~

Viết kỳ vọng loading/ready states và cách chứng minh A không overwrite B. Cần test cả hủy A hay chỉ state cuối? Nếu A là HTTP POST lưu phiếu thay vì GET tìm kiếm, có thể dùng `flatMapLatest` để giả rollback không?

### Bài tập 20 — Kế hoạch hồi quy

Lập ít nhất **12 ca Given–When–Expect** bao phủ:

- `runTest`/scheduler/virtual-time boundary.
- Standard vs Unconfined test dispatchers.
- MainDispatcherRule/ViewModel.
- Cold Flow, StateFlow conflation và stateIn WhileSubscribed.
- SharedFlow subscribe/replay/buffer.
- Debounce/collectLatest/flatMapLatest/combine.
- CancellationException, parent-child cancellation và finally.
- callbackFlow awaitClose.
- Retry/timeout và cancellation giữa backoff.
- Hai request A/B completion sai thứ tự và account switch.
- Room fake so với integration.
- Lifecycle STOPPED/STARTED, WorkManager/process death và test tier.

Với mỗi test ghi **fixture, dispatcher/scheduler, virtual timestamp, observable result, cleanup, tier và PASS/FAIL/NOT_RUN**. Không ghi “đã kiểm trên Android thật” khi chỉ chạy JVM unit test.

## 27. Gợi ý đáp án và tiêu chí tự đối chiếu

<details>
<summary>Mở gợi ý đáp án cho 20 bài tập</summary>

**Bài 1 — Child chưa chạy.** Trước `runCurrent()`, `before=[]` vì `launch` trên StandardTestDispatcher thường được xếp hàng. Sau `runCurrent()`, `after=["A"]`. Nếu assert list ngay sau `launch` mà không điều khiển scheduler/yield/join, test có thể sai do child chưa được thực thi, không phải do logic add event.

**Bài 2 — Boundary.** Tại Assert A (t=499) `done=false`. Sau `advanceTimeBy(1)` vừa tới t=500, trước `runCurrent`, `done=false` theo semantics hiện hành của scheduler về task đúng mốc đích. Tại Assert C sau `runCurrent`, `done=true`. Không thêm real sleep; mốc kiểm được quyết định bằng scheduler.

**Bài 3 — Scheduler mismatch.** `ioDispatcher` được khởi tạo ngoài `runTest` có thể mang scheduler khác, nên `advanceUntilIdle()` của test không quản lý job của nó. Sửa:

~~~kotlin
runTest {
    val ioDispatcher = StandardTestDispatcher(testScheduler)
    launch(ioDispatcher) {
        delay(300)
        done = true
    }
    advanceUntilIdle()
    assertEquals(true, done)
}
~~~

Nếu subject dùng `Dispatchers.Main` (ví dụ ViewModel), setMain bằng `MainDispatcherRule` trước khởi tạo subject, resetMain sau test. Không tạo dispatcher field ở thời điểm trước Rule khi không biết scheduler.

**Bài 4 — Cold Flow.** Mỗi lần `ids.toList()` trả `["INSP-204","INSP-310"]` và toàn bộ body chạy lại; `count=2`. Với StateFlow, có **một state hiện hành**, không phải body cold source được execute theo từng collect và không lưu đủ lịch sử phiếu theo cách emits của Flow lạnh.

**Bài 5 — StateFlow.** `state.value == 3`, collector đến muộn nhận latest state **3** làm trạng thái ban đầu. Không thể assert mọi collector thấy 1,2,3 vì conflation và timing. Nếu phải lưu mọi command/event (ví dụ xuất ảnh tính phí), dùng Channel/SharedFlow với delivery contract hoặc **persistent outbox** nếu không được mất qua process death.

**Bài 6 — stateIn.** `SharingStarted.WhileSubscribed` có thể **chưa collect upstream** nếu không có subscriber; chỉ đọc `value` không đủ. Dùng `backgroundScope.launch(UnconfinedTestDispatcher(testScheduler)) { model.count.collect {} }`, rồi emit/advance scheduler. Hủy subscriber, assert upstream còn chạy ở t=4.999 và `finally`/stop event xảy ra sau `advanceTimeBy(1); runCurrent()` ở t=5.000 nếu không có subscriber mới.

**Bài 7 — SharedFlow.** `replay=0` và emit trước subscriber: subscriber mới **không nhận old event**. `replay=1` cho subscriber mới nhận event gần nhất. Nếu event đó là lệnh navigate, screen re-subscribe sau rotate có thể mở lại một màn đã mở, nên cần state/navigation consumption semantics phù hợp.

**Bài 8 — Debounce.** Input `pump` lúc t=0 bị thay thế lúc t=200 trước mốc 300, vì thế không emit `pump`. Giá trị `pump seal` được emit **t=500** nếu không có input mới. Sau `advanceTimeBy(1)` đưa clock t=499→500, gọi `runCurrent()` trước assert để task tới đúng boundary được thực thi.

**Bài 9 — collectLatest.** Block item 1 cần 200 ms nhưng đã bị item 2 tới lúc t=100 hủy. Block item 2 hoàn thành **t=300** (100+200), nên `finished=[2]`. Nếu collector code không cooperative, kết quả có thể khác và đó là lỗi/case cần kiểm riêng.

**Bài 10 — Retry.** Attempts lần 1 bắt đầu t=0, lần 2 tại t=100, lần 3 tại t=300; tổng delay = 100+200 = **300 ms virtual**. Khi user cancel trong delay đầu, `CancellationException` phải ngăn lần thứ hai; không cố retry cho đến khi code được phép tiếp tục sau cancellation.

**Bài 11 — Cleanup.** Log cuối phải là `["opened", "closed"]`. Side effect `"after-delay"` không được chạy khi coroutine hủy trước 5.000 ms. `cancelAndJoin()` chờ child hoàn tất cleanup, nên assertion listener/handle closed không bị chạy sớm khi job vẫn đang dọn.

**Bài 12 — callbackFlow.** Assert `listenerCount` lần lượt **0 → 1 → 0** khi chưa collect, khi collect active và sau `cancelAndJoin`. Assert INSP-204 được nhận đúng một lần, sau hủy không nhận INSP-310. Với SDK có callback đang queue, kiểm thêm race policy/guard và integration behavior; `awaitClose` cleanup listener không bảo đảm xóa mọi event đã nằm trong thread queue khác.

**Bài 13 — Response race.** Tạo `CompletableDeferred<List<String>>` A/B, start hai `search`, `runCurrent()` để chúng tới `await`, complete B trước, assert `visibleIds=["INSP-310"]`; complete A sau, assert visible vẫn là B. `calls==2` không đủ vì UI có thể bị A ghi đè; cần generation/cancellation proof.

**Bài 14 — Account switch.** Test phải kiểm latest account/session generation, drop U7 response sau switch, UI U8 không hiển thị INSP-204, cache U7 nằm đúng partition/được xóa theo policy, backend authZ không bị bypass. Hủy coroutine là **best effort** nhưng không thay version check/cache scoping.

**Bài 15 — Fake vs Room.** Fake StateFlow chỉ chứng minh reactive logic của fake. Room SQL constraints, transaction rollback, invalidation và migration cần **Room integration tests** trên in-memory database với Android instrumentation/Robolectric setup phù hợp; assert DB rows, constraints, duplicate IDs, rollback sau throw, Flow emissions và đóng DB/collectors ở teardown.

**Bài 16 — WorkManager.** Nếu worker business logic đã inject dispatcher, `runTest.advanceTimeBy(60_000)` có thể kiểm retry/delay **bên trong logic**. Nó không mô phỏng OS constraints, WorkManager unique work, scheduling, persistence qua process death hoặc background restrictions. Dùng `work-testing`, `WorkManagerTestInitHelper/TestDriver` khi phù hợp, rồi instrumented/system tests cho process death.

**Bài 17 — Timeout.** `withTimeoutOrNull(500)` trả **null**, virtual `currentTime=500` khi block bắt đầu tại t=0. Không suy từ đó rằng socket timeout thực của OkHttp/retrofit đã trôi qua 500 ms ảo: transport có thể dùng thread pool/system clock riêng và cần integration test.

**Bài 18 — Revision.** Khi server response đến có revision 7 nhỏ hơn current revision 8, DB update nên có điều kiện `incomingRevision > storedRevision` hoặc compare-and-swap/transaction theo domain; không ghi đè 8 bằng 7. Nếu local draft chưa sync tồn tại, phải giữ revision local/outbox và đưa merge/conflict decision phù hợp, không chỉ so số revision từ hai nguồn không tương đương.

**Bài 19 — Pipeline.** Mốc Loading A ở t=300, Loading B ở t=800; Ready("pump seal",[INSP-310]) ở t=900. Ready("pump",[INSP-204]) **không xuất hiện** khi A đáng ra về t=1.100. Assert state cuối **sau khi advance qua t=1.100**, assert cancellation signal/finally của A nếu contract đòi giải phóng request. Nếu A là **HTTP POST lưu phiếu**, hủy client không có nghĩa backend rollback; dùng idempotency key/ETag/version/outbox.

**Bài 20 — Kế hoạch.** Bộ test tối thiểu phải có scheduler/clock boundaries, JUnit Main Rule, cold-flow completion/error, StateFlow conflation, SharedFlow replay/no subscribers, debounce/flatMapLatest, parent-child/finally/callbackFlow cancel, retry/timeout, stale account data, Room transaction, WorkManager integration và lifecycle test. Mỗi case ghi tier, build/OS nếu có, Given–When–Expect, fake/scheduler, actual result và PASS/FAIL/NOT_RUN. **Không lấy test JVM làm chứng cứ OS đã chạy WorkManager sau khi process bị kill**.

</details>

## 28. Tài liệu chính thức và quy tắc kiểm lại API

Các API Kotlin coroutines, AndroidX Lifecycle và thư viện test có thể thay đổi theo Kotlin/Gradle/AndroidX versions. Mã ở đây là **ví dụ đào tạo**; khi đưa vào dự án thật, bổ sung imports, package, class JUnit và dependencies phù hợp, build/test theo cấu hình repo. Nhiều đoạn `@Test` riêng lẻ trong bài là **method snippet** để đặt bên trong một JUnit test class, không phải file Kotlin với top-level JUnit4 test methods đã được cấu hình hoàn chỉnh.

### 28.1. Android Developers

1. **Testing Kotlin coroutines on Android:** https://developer.android.com/kotlin/coroutines/test
2. **Testing Kotlin flows on Android:** https://developer.android.com/kotlin/flow/test
3. **Coroutines best practices (Android):** https://developer.android.com/kotlin/coroutines/coroutines-best-practices
4. **Kotlin Flow on Android:** https://developer.android.com/kotlin/flow
5. **Android lifecycle-aware Flow collection:** https://developer.android.com/topic/libraries/architecture/coroutines
6. **Test WorkManager:** https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing
7. **Test Room databases and DAOs:** https://developer.android.com/training/data-storage/room/testing-db

Những tài liệu này đặc biệt hữu ích để phân biệt unit logic test, Android lifecycle integration và WorkManager/Room testing semantics. Các API WorkManager/Lifecycle cụ thể phụ thuộc AndroidX version đang sử dụng.

### 28.2. Kotlin và kotlinx.coroutines

1. **kotlinx-coroutines-test overview:** https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/
2. **runTest API:** https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/kotlinx.coroutines.test/run-test.html
3. **TestScope API:** https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/kotlinx.coroutines.test/-test-scope/
4. **TestScope.backgroundScope:** https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/kotlinx.coroutines.test/-test-scope/background-scope.html
5. **Coroutine cancellation and timeouts:** https://kotlinlang.org/docs/cancellation-and-timeouts.html
6. **Coroutine exception handling:** https://kotlinlang.org/docs/exception-handling.html
7. **Kotlin Flow reference:** https://kotlinlang.org/docs/flow.html
8. **StateFlow/SharedFlow guide:** https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/-state-flow/

Điểm cần đối chiếu trực tiếp ở API docs: `advanceTimeBy` với task đúng mốc đích, `runTest` timeout, `backgroundScope` cancellation và scope/scheduler sharing. Không sao chép ví dụ API đã deprecated khi dự án dùng phiên bản mới.

### 28.3. Turbine

1. **Cash App Turbine README:** https://github.com/cashapp/turbine/blob/trunk/README.md
2. **Turbine API reference:** https://cashapp.github.io/turbine/docs/1.x/-turbine/

Turbine `test`/`testIn` giúp kiểm item/completion/error của Flow và có timeout riêng. Khi dùng `testIn` cho Flow nhiều nguồn, `turbineScope` và `backgroundScope` hữu ích; cần cancel/consume terminal event phù hợp. Không nhầm **Turbine wall-clock timeout** với virtual time scheduler của `runTest`.

### 28.4. Hạng mục cần kiểm khi nâng phiên bản

| Thành phần | Điều cần xác minh |
| --- | --- |
| Kotlin compiler | Coroutines APIs và test helpers tương thích |
| `kotlinx-coroutines-test` | `runTest` timeout, experimental annotations, TestScheduler behavior |
| AndroidX Lifecycle | `viewModelScope`, `repeatOnLifecycle`, Compose lifecycle collection |
| Room | Query Flow invalidation, transaction/executor semantics |
| WorkManager | TestDriver, constraints, CoroutineWorker cancellation/retries |
| Turbine | `test`, `testIn`, timeout và cleanup API |
| JVM test runner | JUnit4 Rule hay JUnit5 Extension, parallel test isolation |
| Network stack | Retrofit/OkHttp cancellation behavior theo adapter/version |
| App architecture | Account/tenant scoping, offline conflict policy, process death persistence |

### 28.5. Câu hỏi review dành cho senior Android developer

1. Test nào đang dùng `Thread.sleep` chỉ để chờ một coroutine?
2. Các `TestDispatcher` được tạo trước hay sau Main Rule? Chúng có cùng scheduler không?
3. Có collector nào sống vô hạn trong `runTest` foreground không?
4. Test `StateFlow` có assert những intermediate values không được bảo đảm không?
5. Có `stateIn(WhileSubscribed)` nào không được subscriber kích hoạt trong unit test không?
6. Có API nào catch `CancellationException` rồi trả empty/success không?
7. Callback listener có được unregister khi cancel collector không?
8. Nếu user đổi query khi API cũ đang chạy, kết quả cũ có thể cập nhật UI không?
9. Khi logout, response cũ có thể ghi cache hoặc UI của account mới không?
10. Những kết luận nào cần Room/WorkManager/emulator evidence thay vì chỉ `runTest`?

## Tổng kết

**Kiểm thử coroutine, Flow và cancellation trên Android là kiểm thử về thời gian, quyền sở hữu công việc và quan hệ nhân quả của dữ liệu.** `runTest` cùng `TestCoroutineScheduler` giúp chủ động điều khiển `delay` và lịch chạy mà không cần sleep thật. `StandardTestDispatcher` phù hợp kiểm timing/race; `UnconfinedTestDispatcher` có ích khi muốn một collector đăng ký ngay. `runCurrent`, `advanceTimeBy` và `advanceUntilIdle` giải quyết các trường hợp khác nhau; các dispatchers trong một test phải chia sẻ scheduler và `Dispatchers.Main` cần được thay/reset đúng lúc với ViewModel JVM tests.

**Flow không chỉ là một danh sách emissions.** Cold Flow có thể chạy lại mỗi lần collect; `StateFlow` đại diện latest state và conflation; `SharedFlow` có semantics replay/buffer/subscription timing; `stateIn(WhileSubscribed)` cần collector để upstream hoạt động. Test `debounce(300)` ở cả 299 và 300 ms, `flatMapLatest/collectLatest` với kết quả đến muộn, và `callbackFlow.awaitClose` với kiểm chứng listener thực sự được gỡ.

**Cancellation phải được truyền đúng và quan sát được.** `CancellationException` không nên bị chuyển thành lỗi mạng hoặc success, `cancelAndJoin` giúp kiểm cleanup, và `CompletableDeferred` cho phép dựng race A/B một cách quyết định. Đối với cache, account switch, local draft và server writes, cần bổ sung revision/authorization/idempotency: cancellation trên client **không rollback một thao tác backend đã commit**.

Cuối cùng, **một unit test coroutine PASS không thay Room, WorkManager hoặc Android lifecycle integration tests**. Bộ kiểm thử đáng tin chứng minh đúng behavior ở đúng tier: kết quả mới không bị request cũ ghi đè, user không thấy dữ liệu tài khoản khác, những coroutine không còn owner được hủy, và những công việc cần sống qua process death có cơ chế persistence riêng.
