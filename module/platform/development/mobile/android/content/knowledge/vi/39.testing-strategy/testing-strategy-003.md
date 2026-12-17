# Tạo test double cho đồng hồ, mạng, phiên và nguồn dữ liệu

Một ứng dụng Android lưu ghi chú vào **Room**, xếp thay đổi chưa đồng bộ thành outbox và gửi chúng bằng **WorkManager** khi có mạng. Thử kiểm tra một yêu cầu: “Nếu mạng rớt sau khi gửi lệnh cập nhật, đồng hồ đã chuyển qua thời hạn thử lại và người dùng đổi tài khoản A → B, ứng dụng có bỏ mất thay đổi hoặc gửi bằng token sai không?”

Nếu test dùng trực tiếp `System.currentTimeMillis()`, mạng Wi‑Fi thật, phiên đăng nhập trên máy và database sản xuất, kết quả sẽ phụ thuộc thời điểm chạy CI, tốc độ Internet và dữ liệu còn lại từ test trước. Đó không phải là cách đáng tin để kiểm chứng quy tắc đồng bộ. Ta cần tạo **test double** cho bốn ranh giới dễ gây bất định:

1. **Đồng hồ:** quyết định thời điểm hiện tại, hết hạn phiên và “đã đến giờ retry” mà không chờ thời gian thực.
2. **Mạng:** điều khiển trạng thái kết nối, phản hồi HTTP, timeout, 429, 401 và các kết quả chưa rõ mà không gọi Internet.
3. **Phiên:** chủ động cấp, hết hạn, đăng xuất hoặc chuyển từ account A sang B; kiểm tra không dùng token sai tài khoản.
4. **Nguồn dữ liệu:** giả lập queue/state/Flow để chạy unit test nhanh, đồng thời biết lúc nào phải dùng **Room thật** để kiểm tra câu SQL và transaction.

Bài **“Tạo test double cho đồng hồ, mạng, phiên và nguồn dữ liệu”**, thuộc chương **Chiến lược kiểm thử** trong lộ trình **ANDROID_APPLICATION_DEVELOPMENT**, thiết kế các đường tiêm phụ thuộc (*dependency injection seams*) và xây một bộ kiểm thử có thể tái hiện. Kỹ thuật được áp dụng cho **Kotlin, Jetpack Compose, ViewModel, Room, offline-first sync, WorkManager** và phù hợp với giai đoạn kiểm thử trước khi phát hành qua Google Play.

> **Mục tiêu không phải làm mọi thành phần thành mock.** Ta thay những phụ thuộc vốn không ổn định/khó kiểm soát bằng fake có hành vi được định nghĩa rõ, giữ phần logic nghiệp vụ thật, kiểm tra kết quả dựa trên **trạng thái và bất biến**, và dùng test tích hợp để xác nhận fake không che giấu lỗi Room, Retrofit, scheduler hoặc Android lifecycle.

## 1. Kết quả học tập

Sau bài, bạn có thể:

1. Phân biệt **dummy, stub, fake, spy, mock** và chọn loại phù hợp theo mức độ cần kiểm soát.
2. Phân biệt **unit test**, **component test**, **integration test**, **instrumentation test** và UI test.
3. Thiết kế interface nhỏ ở các ranh giới thời gian, network connectivity, HTTP transport, account session và persistence.
4. Tiêm các dependency đó bằng constructor/Hilt thay vì gọi singleton toàn cục khó thay thế.
5. Tạo **`FakeClock`** điều khiển wall time với `advanceBy` và `setMillis`.
6. Phân biệt **wall clock giả** với **coroutine virtual scheduler** của `runTest`; biết lúc nào cần điều khiển cả hai.
7. Dùng `StandardTestDispatcher`, `runCurrent`, `advanceTimeBy`, `advanceUntilIdle` mà không chờ `Thread.sleep`.
8. Tạo **`FakeNetworkMonitor`** có thể phát online/offline bằng `StateFlow`.
9. Tạo **`ScriptedFakeTransport`** trả kết quả có chủ đích theo từng request và ghi lại cuộc gọi để assert.
10. Tạo **`FakeAccountSession`** có thể đăng nhập, đăng xuất, đổi account, tăng generation và mô phỏng token hết hạn.
11. Tạo nguồn dữ liệu fake có **scope theo account**, sequence per note, trạng thái pending/in-flight/ack và luồng Flow.
12. Biết vì sao fake list không thể thay test Room thật khi cần kiểm tra SQL/FK/transaction/migration.
13. Kiểm thử một lượt sync có đủ đồng hồ, mạng, phiên, nguồn dữ liệu và transport mà không Internet/Android emulator.
14. Chứng minh mutation không bị xóa nếu offline, thiếu quyền, chưa ACK hoặc kết quả server không rõ.
15. Chứng minh retry sau `notBeforeMillis` chỉ xảy ra khi hợp đồng idempotency cho phép.
16. Chứng minh sequence 3 của một note không vượt sequence 2 chưa ACK.
17. Chứng minh khi A → B, ứng dụng không lấy token B để gửi mutation A.
18. Phân biệt `CancellationException` với lỗi nghiệp vụ và giữ khả năng phục hồi sau Worker bị stop.
19. Kiểm thử ViewModel/StateFlow/Compose với dispatcher và repository fake hợp lệ.
20. Chọn khi nào cần **MockWebServer**, **Room in-memory**, **file-backed Room**, **WorkManager work-testing** hoặc test thiết bị thật.
21. Viết các ca độc lập với Given–When–Then, test data được tạo riêng và không lệ thuộc thứ tự test.
22. Đánh giá chất lượng test double: đúng invariant, không giả định sai, không sinh false positives.

## 2. Bối cảnh: Notes Offline và một tình huống có thể tái hiện

Ứng dụng Notes Offline cho user A và B tạo/sửa ghi chú trên một thiết bị Android. User nhấn Lưu: repository ghi note và mutation vào **cùng Room transaction**, rồi schedule WorkManager. Worker chỉ gửi những mutation chưa ACK khi mạng cho phép và credential của đúng account còn hiệu lực.

Ví dụ trạng thái:

| Account | Note | Mutation | Sequence | Trạng thái |
| --- | --- | --- | ---: | --- |
| A | N01 | `a-m-101 CREATE` | 1 | ACKed |
| A | N01 | `a-m-102 UPDATE` | 2 | PENDING |
| A | N01 | `a-m-103 DELETE` | 3 | PENDING |
| A | N02 | `a-m-104 UPDATE` | 1 | PENDING |
| B | N01 | `b-m-201 UPDATE` | 1 | PENDING |

Giả định:

- `(A,N01)` và `(B,N01)` là **hai note khác nhau**, dù `noteId` trùng.
- Một mutation có `mutationId` ổn định, payload snapshot ổn định và `sequence` không thay đổi qua retry.
- Server **có hợp đồng idempotency** theo `mutationId` cho các ca cho phép gửi lại.
- Không có mock backend thật trên Internet; mọi phản hồi trong unit test được lập trình bằng fake transport.
- Thời gian ví dụ dùng **milliseconds** trong test clock, tính từ mốc giả lập cụ thể; không phụ thuộc múi giờ máy CI.
- Mỗi ca trong bài tập cuối bài là **độc lập**, không cộng dồn trạng thái giữa các ca.

### 2.1. Các câu hỏi cần kiểm chứng

| Tình huống | Điều phải đúng |
| --- | --- |
| Mạng offline | Không gọi transport; outbox vẫn còn |
| Mạng online | Chỉ gửi mutation được phép, đúng account |
| Server ACK mutation seq2 | Mới được mở seq3 của N01 |
| Server 429 | Không retry trước mốc server cho phép |
| Timeout chưa rõ server đã commit | Không tự đánh dấu ACK hoặc replay thiếu hợp đồng |
| User logout A | Không lấy credential B để gửi lệnh A |
| User đổi A → B trong lúc request đang gửi | Response A chỉ được xử lý trong scope A |
| Worker bị stop | Không xóa mutation chưa ACK; có quy trình recovery |
| Room transaction lỗi | Không có “note đã sửa nhưng outbox không tồn tại” |
| UI/Compose còn collector cũ | Không hiển thị A dưới màn B |

## 3. Test double là gì và không phải là gì?

Test double là một đối tượng **thay thế dependency** tại ranh giới thử nghiệm, để class đang test thấy một hợp đồng tương đương nhưng dữ liệu/hành vi được kiểm soát.

| Loại | Đặc điểm | Ví dụ đúng |
| --- | --- | --- |
| Dummy | Chỉ lấp tham số bắt buộc, không được gọi | Một callback không được dùng ở test này |
| Stub | Trả dữ liệu cố định được lập trình trước | `session.current()` luôn trả account A |
| Fake | Có implementation hoạt động nhưng đơn giản, dành cho test | `InMemoryMutationStore` với queue theo account |
| Spy | Thu thập lời gọi/tham số và có thể chuyển tiếp | Ghi `transport.calls` để assert token/mutation |
| Mock | Xác minh kỳ vọng tương tác, thường qua framework | Kiểm tra scheduler enqueue đúng một lần |

Một fake có thể **kiêm spy** nếu nó vừa thực hiện hành vi đơn giản vừa lưu lịch sử lời gọi. Không cần thư viện mock để tạo fake; một class Kotlin nhỏ thường dễ đọc và kiểm soát hơn.

### 3.1. Chọn theo mục tiêu test

- **Kiểm tra chính sách retry:** FakeClock + ScriptedFakeTransport + FakeMutationStore; assert trạng thái và request.
- **Kiểm tra mapping JSON/HTTP headers:** MockWebServer hoặc HTTP test server cục bộ; fake transport thuần không đủ.
- **Kiểm tra Room SQL/transaction:** Room in-memory/file-backed, không chỉ FakeMutationStore.
- **Kiểm tra WorkManager constraints/retry:** WorkManager test driver, không chỉ gọi `SyncEngine` trực tiếp.
- **Kiểm tra Compose UI state:** fake repository/StateFlow và Compose UI test với Android test rule.
- **Kiểm tra behavior trên thiết bị/battery/Doze:** instrumentation/device test, không phải unit fake.

### 3.2. Đừng mock thứ bạn đang muốn kiểm tra

Nếu muốn chứng minh `WHERE accountId=:accountId` không xóa nhầm B, một `Mock<NoteDao>` trả “đã xóa một row” **không chứng minh** câu SQL đúng. Nếu muốn chứng minh Retrofit parse HTTP 429, fake transport trả `RateLimited` chỉ kiểm tra **engine xử lý kết quả**, không kiểm tra parsing header thật. Dùng lớp test phù hợp với boundary.

## 4. Chia ranh giới dependency nhỏ, đúng trách nhiệm

```mermaid
flowchart LR
    UI[Compose UI] --> VM[ViewModel]
    VM --> REPO[Notes Repository]
    REPO --> DB[(Room notes + outbox)]
    REPO --> SCHED[WorkManager Scheduler]
    SCHED --> WORKER[CoroutineWorker]
    WORKER --> ENG[SyncEngine]
    ENG --> CLOCK[TimeSource]
    ENG --> NET[NetworkMonitor]
    ENG --> SESSION[AccountSession]
    ENG --> STORE[MutationStore]
    ENG --> TRANSPORT[MutationTransport]
    STORE --> DB
    TRANSPORT --> SERVER[HTTPS Server]
```

Trong unit tests:

```text
TimeSource       -> FakeClock
NetworkMonitor   -> FakeNetworkMonitor
AccountSession   -> FakeAccountSession
MutationStore    -> InMemoryMutationStore
MutationTransport-> ScriptedFakeTransport

SyncEngine vẫn là LOGIC THẬT.
Không cần mở Internet, Room hay emulator.
```

Để test integration, thay một số fake bằng **real component**:

```text
TimeSource       -> FakeClock
NetworkMonitor   -> FakeNetworkMonitor
AccountSession   -> FakeAccountSession
MutationStore    -> Room-backed implementation
MutationTransport-> MockWebServer-backed HTTP client
Work scheduler   -> WorkManagerTestInitHelper / TestDriver
```

Mục tiêu là đổi dependency mà không đổi luồng nghiệp vụ hoặc sao chép thuật toán retry sang “phiên bản test”.

## 5. Một seam tốt có hợp đồng và không lộ Android framework

Thay vì để core gọi trực tiếp:

```kotlin
// Cách khó test:
if (ConnectivityManager...hasActiveNetwork()) {
    val account = GlobalSessionManager.currentAccount()
    val now = System.currentTimeMillis()
    val response = RetrofitSingleton.api.send(...)
    RoomDatabaseSingleton.get().outboxDao().delete(...)
}
```

Core nên nhận interface ở constructor:

```kotlin
interface TimeSource {
    fun nowMillis(): Long
}

interface NetworkMonitor {
    fun isConnected(): Boolean
}

data class ActiveSession(
    val accountId: String,
    val generation: Long,
    val accessToken: String,
    val expiresAtMillis: Long
)

interface AccountSession {
    suspend fun snapshot(): ActiveSession?
}

interface MutationTransport {
    suspend fun send(
        token: String,
        mutation: QueuedMutation
    ): TransportOutcome
}
```

Với source, sẽ khai báo `MutationStore` ở phần 13. Những interface này nhỏ và dễ fake. **Không đưa `Activity`, `Context`, `NavController` hoặc `LiveData` vào core** nếu nhu cầu nghiệp vụ không cần; Android adapter mới gọi framework.

### 5.1. Token trong ví dụ chỉ tồn tại ở data/security layer

`ActiveSession.accessToken` ở đây minh họa dependency cho test, **không được đưa vào Compose StateFlow, WorkManager InputData, logs hay analytics**. Production nên tách credential provider được bảo vệ và lấy token theo đúng account ở ranh giới API.

### 5.2. Test double phải tuân cùng kiểu hợp đồng

Fake của `MutationTransport.send(...)` không được tự trả ACK “mọi request đều thành công” khi test muốn kiểm tra timeout, 401 hoặc 429. Fake của `MutationStore` không được cho seq3 “nhảy qua” seq2 nếu production source có sequence invariant. Một fake không trung thực có thể khiến mọi test đều xanh nhưng ứng dụng vẫn sai.

## 6. Đồng hồ hệ thống: wall time, monotonic time và virtual time

Ba khái niệm thường bị nhầm:

| Loại thời gian | Dùng cho | Không dùng để |
| --- | --- | --- |
| **Wall clock** `System.currentTimeMillis()` | Thời điểm sự kiện, thời hạn token từ server, `Retry-After` HTTP date | Đo chính xác elapsed duration khi user chỉnh giờ |
| **Monotonic elapsed time** `SystemClock.elapsedRealtime()` | Đo thời lượng trong cùng boot, debounce/timeout cục bộ | Dùng làm epoch timestamp truyền server hoặc lưu dài qua reboot |
| **Coroutine virtual time** `TestCoroutineScheduler` | Điều khiển `delay`/coroutine scheduling trong `runTest` | Tự thay `System.currentTimeMillis()` hoặc giờ máy |

**Một `runTest { advanceTimeBy(5_000) }` không tự làm `System.currentTimeMillis()` tăng 5 giây.** Ngược lại, `FakeClock.advanceBy(5_000)` không tự làm một coroutine đang `delay(5_000)` tiếp tục. Hai trục phải được gắn đúng nơi.

### 6.1. Clock production

```kotlin
class SystemTimeSource : TimeSource {
    override fun nowMillis(): Long =
        System.currentTimeMillis()
}
```

Với timeout elapsed trong cùng process/boot, có thể thêm một interface `ElapsedTimeSource` được Android adapter triển khai bằng `SystemClock.elapsedRealtime()`. Không cố dùng một epoch clock duy nhất cho mọi chính sách thời gian.

## 7. FakeClock: test không chờ đồng hồ thật

```kotlin
class FakeClock(
    initialMillis: Long
) : TimeSource {
    private var current = initialMillis

    override fun nowMillis(): Long = current

    fun advanceBy(deltaMillis: Long) {
        require(deltaMillis >= 0L)
        require(current <= Long.MAX_VALUE - deltaMillis)
        current += deltaMillis
    }

    fun setMillis(value: Long) {
        current = value
    }
}
```

`advanceBy` chỉ tiến tới trước; `setMillis` cho phép mô phỏng clock jump khi user đổi giờ hoặc đồng bộ thời gian, nhưng cần dùng **có chủ đích** vì một chính sách dựa wall clock có thể đi lùi.

### 7.1. Một test không có sleep

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class FakeClockTest {
    @Test
    fun advancesDeterministically() {
        val clock = FakeClock(10_000L)

        assertEquals(10_000L, clock.nowMillis())

        clock.advanceBy(5_000L)
        assertEquals(15_000L, clock.nowMillis())
    }
}
```

**Không** viết `Thread.sleep(5_000)` để đợi retry, bởi CI có thể chậm, test có thể bị timeout và kết quả vẫn không bảo đảm chính sách đã tính đúng.

### 7.2. Test clock không thay service lifetime

Nếu logic cần phát **thời điểm đã đến hạn** dựa vào `Flow`, fake có thể cung cấp luồng tick có thể đẩy bằng tay hoặc inject scheduler/ticker. Đừng chỉ giả clock nhưng production vẫn dùng `delay(...)` không điều khiển được rồi cho rằng test đã deterministic.

## 8. `runTest` và virtual scheduler: điều khiển coroutine, không phải wall clock

Android hướng dẫn dùng **`kotlinx-coroutines-test`** với `runTest` và các `TestDispatcher` để kiểm soát công việc bất đồng bộ. `StandardTestDispatcher` trì hoãn coroutine được launch cho đến khi test cho scheduler chạy, giúp kiểm tra thứ tự/sự xen kẽ.

```kotlin
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class VirtualTimeTest {
    @Test
    fun runsDelayedWorkWithoutWaitingRealSeconds() =
        runTest {
            val events = mutableListOf<String>()

            launch {
                events += "started"
                delay(3_000L)
                events += "finished"
            }

            // Chạy coroutine mới lên lịch tại t=0.
            runCurrent()
            assertEquals(listOf("started"), events)

            // Tiến tới t=3000 nhưng việc tại mốc biên
            // có thể cần runCurrent() để được thực thi.
            advanceTimeBy(3_000L)
            runCurrent()

            assertEquals(
                listOf("started", "finished"),
                events
            )
        }
}
```

**Lưu ý:** Các `TestDispatcher` trong cùng test nên **chia sẻ cùng `TestCoroutineScheduler`**. Nếu production dùng `Dispatchers.IO` hardcoded, những coroutine đó không tự chịu virtual scheduler; cần tiêm dispatcher hoặc scope có owner/lifecycle đúng.

### 8.1. Phân biệt ba thao tác

- `runCurrent()`: chạy những coroutine đã sẵn sàng **ở virtual time hiện tại**.
- `advanceTimeBy(n)`: tiến virtual clock, thực hiện công việc đã đến hạn trong khoảng, kết hợp `runCurrent` để xử lý điểm biên.
- `advanceUntilIdle()`: chạy các nhiệm vụ được lập lịch tới khi không còn việc sẵn sàng, **có thể tiến qua những delay trong tương lai**; không dùng bừa nếu background job tạo một vòng lặp tick vô hạn.

### 8.2. Một ví dụ dễ sai

```kotlin
// KHÔNG đúng: giả định đã tiến coroutine wall clock.
// advanceTimeBy(60_000) không làm FakeClock tăng.
val clock = FakeClock(0)
```

Trong test retry có **cả `delay` và mốc epoch `notBeforeMillis`**, phải điều khiển hai nguồn hoặc dùng thiết kế có một scheduler/ticker hợp nhất do test kiểm soát.

## 9. Tiêm dispatcher để không chạy công việc ngoài test

```kotlin
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers

interface DispatcherProvider {
    val io: CoroutineDispatcher
    val default: CoroutineDispatcher
}

class RealDispatchers : DispatcherProvider {
    override val io: CoroutineDispatcher =
        Dispatchers.IO

    override val default: CoroutineDispatcher =
        Dispatchers.Default
}
```

Trong `runTest`, dùng test dispatcher **chung scheduler**:

```kotlin
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.TestCoroutineScheduler

class FakeDispatchers(
    scheduler: TestCoroutineScheduler
) : DispatcherProvider {
    override val io: CoroutineDispatcher =
        StandardTestDispatcher(scheduler)

    override val default: CoroutineDispatcher =
        StandardTestDispatcher(scheduler)
}
```

Sử dụng:

```kotlin
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.async
import kotlinx.coroutines.withContext
import org.junit.Assert.assertEquals
import org.junit.Test

class ExampleRepository(
    private val io: CoroutineDispatcher
) {
    suspend fun doSomething(): String =
        withContext(io) {
            "Đã xử lý"
        }
}

@Test
fun injectedDispatchersShareTestScheduler() = runTest {
    val dispatchers = FakeDispatchers(testScheduler)

    val repository = ExampleRepository(
        io = dispatchers.io
    )

    val task = async {
        repository.doSomething()
    }
    advanceUntilIdle()
    assertEquals("Đã xử lý", task.await())
}
```

**Đoạn này minh họa một repository đơn giản có thể tiêm dispatcher**. Trong dự án thật, thay `withContext(io) { "Đã xử lý" }` bằng tác vụ I/O có nghiệp vụ, không hardcode `Dispatchers.IO` trong lớp đang test. Đặt hàm `@Test` bên trong một JUnit test class và giữ `ExampleRepository` trong phạm vi fixture/example phù hợp.

### 9.1. Tránh `GlobalScope` và scope không có owner

```kotlin
// PHẢN VÍ DỤ:
GlobalScope.launch(Dispatchers.IO) {
    syncEverything()
}
```

Coroutine đó không nằm dưới `TestScope`, không được test scheduler điều khiển và có thể tiếp tục sau khi test kết thúc. Production nên dùng owner theo lifecycle (`viewModelScope`, WorkManager, application scope được quản lý), và test nên nhận `CoroutineScope` khi class thực sự sở hữu lifecycle công việc.

## 10. FakeNetworkMonitor: điều khiển connectivity

`NetworkMonitor` trong phần 5 chỉ cần một phép đọc để core quyết định có nên thử gọi transport. Với UI cần quan sát chuyển trạng thái, phiên bản fake có `StateFlow`:

```kotlin
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow

class FakeNetworkMonitor(
    initiallyConnected: Boolean
) : NetworkMonitor {
    private val mutableOnline =
        MutableStateFlow(initiallyConnected)

    val online: StateFlow<Boolean> = mutableOnline

    override fun isConnected(): Boolean =
        mutableOnline.value

    fun setConnected(value: Boolean) {
        mutableOnline.value = value
    }
}
```

**Cẩn trọng:** `isConnected()==true` chỉ nói fake báo network available; không chứng minh DNS, TLS, Internet, server endpoint hoặc authentication thành công. Vì vậy cần **hai seam khác nhau**:

1. **Connectivity:** có nên thử chạy job lúc này không?
2. **Transport:** khi đã thử, server/network thực sự trả gì?

Nếu chỉ fake `NetworkMonitor` rồi gọi Retrofit thật, test vẫn phụ thuộc mạng ngoài. Nếu chỉ fake Retrofit mà Worker vẫn đọc `ConnectivityManager` thật, test cũng dễ flaky.

### 10.1. Chuyển online/offline trong một test

```kotlin
@Test
fun fakeNetworkCanChangeWithoutAirplaneMode() {
    val network = FakeNetworkMonitor(false)

    assertEquals(false, network.isConnected())

    network.setConnected(true)

    assertEquals(true, network.isConnected())
}
```

Không cần bật/tắt Wi‑Fi của CI để kiểm tra nghiệp vụ. Một test integration riêng sẽ kiểm tra adapter thật đọc `ConnectivityManager`.

## 11. FakeAccountSession: đổi account và expiry có chủ đích

Tầng phiên chứa account owner, **generation** và credential. Generation được tăng khi user thay account hoặc tạo phiên mới để callback cũ không được gắn nhầm vào phiên hiện tại.

```kotlin
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

class FakeAccountSession(
    initial: ActiveSession? = null
) : AccountSession {
    private val mutex = Mutex()
    private var current: ActiveSession? = initial

    override suspend fun snapshot(): ActiveSession? =
        mutex.withLock { current }

    suspend fun switchTo(session: ActiveSession?) {
        mutex.withLock {
            current = session
        }
    }
}
```

Một helper tạo fixture:

```kotlin
fun sessionA(
    generation: Long = 1L,
    expiresAtMillis: Long = 100_000L
): ActiveSession = ActiveSession(
    accountId = "A",
    generation = generation,
    accessToken = "test-token-A",
    expiresAtMillis = expiresAtMillis
)

fun sessionB(
    generation: Long = 2L,
    expiresAtMillis: Long = 100_000L
): ActiveSession = ActiveSession(
    accountId = "B",
    generation = generation,
    accessToken = "test-token-B",
    expiresAtMillis = expiresAtMillis
)
```

**Chỉ dùng `test-token-A/B` trong test fixtures.** Đừng commit credential thật vào source control, không log token raw và không đưa token vào `WorkManager.InputData` hoặc Compose UI state.

### 11.1. Session change không tương đương xóa dữ liệu

Nếu user logout A, outbox A có thể **vẫn còn trong Room** theo logout policy. `FakeAccountSession.switchTo(null)` không tự xóa notes/mutations. Một test cần xác minh chính sách đó của repository, thay vì gộp thay session và xóa database trong fake.

### 11.2. Expiry cần clock fake

`expiresAtMillis` không tự làm session biến mất. `SyncEngine` cần so sánh `clock.nowMillis() >= expiresAtMillis` (có thể có refresh policy). Fake cho phép test đúng boundary: trước thời điểm, đúng thời điểm và sau thời điểm.

## 12. ScriptedFakeTransport: lập trình phản hồi cho từng request

Một transport fake có ích phải **không tự suy kết quả server**. Ta định nghĩa các outcome khác nhau:

```kotlin
sealed interface TransportOutcome {
    data class Ack(
        val mutationId: String
    ) : TransportOutcome

    data class Retryable(
        val notBeforeMillis: Long
    ) : TransportOutcome

    data object Uncertain : TransportOutcome
    data object NeedsAuthentication : TransportOutcome
    data object Conflict : TransportOutcome
}
```

**Ý nghĩa quan trọng:**

- `Ack`: server đã xác nhận đúng mutation ID, có căn cứ commit.
- `Retryable`: tầng transport đã xác định lặp lại cùng mutation an toàn theo server contract, và đưa mốc sớm nhất được thử.
- `Uncertain`: request có thể đã đến server, nhưng client không biết kết quả; không tự replay mutation như chưa gửi nếu thiếu idempotency/reconciliation.
- `NeedsAuthentication`: credential không còn hợp lệ; không lấy token account B để gửi lệnh A.
- `Conflict`: cần giải quyết xung đột hoặc điều kiện phiên bản, không retry vô hạn cùng payload.

### 12.1. Fake vừa trả kết quả vừa ghi log lời gọi

```kotlin
import java.util.ArrayDeque

data class TransportCall(
    val token: String,
    val accountId: String,
    val noteId: String,
    val mutationId: String,
    val sequence: Long
)

class ScriptedFakeTransport(
    outcomes: List<TransportOutcome>
) : MutationTransport {

    private val responses =
        ArrayDeque(outcomes)

    val calls = mutableListOf<TransportCall>()

    override suspend fun send(
        token: String,
        mutation: QueuedMutation
    ): TransportOutcome {
        calls += TransportCall(
            token = token,
            accountId = mutation.accountId,
            noteId = mutation.noteId,
            mutationId = mutation.mutationId,
            sequence = mutation.sequence
        )

        check(responses.isNotEmpty()) {
            "Test chưa lập trình outcome " +
                "cho request thứ " + calls.size
        }

        return responses.removeFirst()
    }
}
```

Trong test, `check(responses.isNotEmpty())` **cố ý fail** khi logic gọi network nhiều lần hơn dự kiến. Đừng cho fake mặc định trả ACK thành công: lỗi “gửi thêm một request ngoài ý muốn” sẽ bị che mất.

### 12.2. FakeTransport không chứng minh Retrofit đúng

Fake ở đây kiểm tra **lựa chọn xử lý outcome của SyncEngine**, không kiểm tra:

- Retrofit serialize JSON/HTTP method/headers.
- `Idempotency-Key` có được gửi không.
- Timeout exception nào được map thành `Uncertain`.
- `Retry-After` seconds/HTTP date có được parse đúng không.
- TLS, DNS, certificate và HTTP error body.

Những hợp đồng đó cần **MockWebServer**/HTTP integration test, còn tình huống toàn mạng thật cần chạy riêng có kiểm soát.

## 13. MutationStore: hợp đồng của nguồn dữ liệu offline

Để làm fake dữ liệu **không gian lận**, ta định nghĩa model bất biến và contract tối thiểu. Mỗi mutation có owner/account, note, sequence, payload snapshot, mốc retry và lease khi đang gửi.

```kotlin
enum class MutationState {
    PENDING,
    IN_FLIGHT,
    UNCERTAIN,
    NEEDS_AUTH,
    CONFLICT
}

data class QueuedMutation(
    val accountId: String,
    val noteId: String,
    val sequence: Long,
    val mutationId: String,
    val payloadJson: String,
    val state: MutationState =
        MutationState.PENDING,
    val notBeforeMillis: Long = 0L,
    val leaseId: String? = null
)

data class ClaimedMutation(
    val row: QueuedMutation,
    val leaseId: String
)

interface MutationStore {
    suspend fun enqueue(row: QueuedMutation)

    suspend fun claimNext(
        accountId: String,
        nowMillis: Long,
        leaseId: String
    ): ClaimedMutation?

    suspend fun markAck(
        claimed: ClaimedMutation,
        acknowledgedId: String
    ): Boolean

    suspend fun markRetry(
        claimed: ClaimedMutation,
        notBeforeMillis: Long
    ): Boolean

    suspend fun markUncertain(
        claimed: ClaimedMutation
    ): Boolean

    suspend fun markNeedsAuth(
        claimed: ClaimedMutation
    ): Boolean

    suspend fun markConflict(
        claimed: ClaimedMutation
    ): Boolean

    suspend fun snapshot(
        accountId: String
    ): List<QueuedMutation>
}
```

**Ranh giới code mẫu:** Bài tập trung vào test double của logic đồng bộ. Một `MutationStore` production còn cần chính sách recovery lease hết hạn, giới hạn attempts, xử lý outbox xóa/đổi account, SQL transaction và cancellation. Chúng không nên bị giả định tự nhiên “đã có” chỉ vì interface này tương đối ngắn.

### 13.1. Các invariant của nguồn dữ liệu

- Khóa logic `(accountId,noteId,sequence)` là duy nhất.
- `mutationId` là duy nhất và **ổn định qua retry**.
- Không gửi mutation có `state != PENDING`.
- Chỉ claim `sequence == lastAckedSequence + 1` trong cùng `(accountId,noteId)`.
- `notBeforeMillis` lớn hơn hiện tại thì chưa đến hạn.
- Một claim có `leaseId`; ACK/rollback chỉ hợp lệ với **đúng claim hiện tại**.
- Mutation của A và B không trộn; cùng noteId ở hai account được xem là độc lập.
- Khi không có ACK, **không xóa mutation**.
- Một snapshot cho test/UI không cho caller sửa ngược vào store bằng mutable reference.

Những invariant này quan trọng hơn việc fake có y hệt cấu trúc các bảng Room hay không.


## 14. InMemoryMutationStore: fake có hoạt động và invariant thật

Một fake kiểu `mutableListOf<QueuedMutation>()` đơn giản có thể đủ để kiểm tra “có hiển thị một note không”. Nhưng với offline queue, nó phải mô phỏng ít nhất **ownership, thứ tự sequence, lease và ACK** để không tạo kết quả giả.

### 14.1. Fake tự bảo vệ khỏi sửa đồng thời

```kotlin
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

class InMemoryMutationStore : MutationStore {

    private val mutex = Mutex()
    private val rows =
        linkedMapOf<String, QueuedMutation>()

    private val ackedThrough =
        mutableMapOf<Pair<String, String>, Long>()

    private val mutableRows =
        MutableStateFlow<List<QueuedMutation>>(
            emptyList()
        )

    val rowsFlow: StateFlow<List<QueuedMutation>> =
        mutableRows

    // Chỉ cho fixture seed trạng thái "đã ACK".
    suspend fun seedAckedThrough(
        accountId: String,
        noteId: String,
        sequence: Long
    ) = mutex.withLock {
        require(sequence >= 0L)
        ackedThrough[
            accountId to noteId
        ] = sequence
    }

    override suspend fun enqueue(
        row: QueuedMutation
    ) {
        require(row.sequence > 0L)
        require(row.mutationId.isNotBlank())
        require(row.state == MutationState.PENDING)
        require(row.leaseId == null)

        mutex.withLock {
            check(!rows.containsKey(row.mutationId)) {
                "Trùng mutationId"
            }
            check(rows.values.none {
                it.accountId == row.accountId &&
                    it.noteId == row.noteId &&
                    it.sequence == row.sequence
            }) {
                "Trùng (accountId, noteId, sequence)"
            }

            rows[row.mutationId] = row
            publish()
        }
    }

    override suspend fun claimNext(
        accountId: String,
        nowMillis: Long,
        leaseId: String
    ): ClaimedMutation? {
        require(leaseId.isNotBlank())

        return mutex.withLock {
            val next = rows.values
                .asSequence()
                .filter {
                    it.accountId == accountId &&
                        it.state == MutationState.PENDING &&
                        it.notBeforeMillis <= nowMillis &&
                        it.sequence ==
                            (ackedThrough[
                                it.accountId to it.noteId
                            ] ?: 0L) + 1L
                }
                .sortedWith(
                    compareBy<QueuedMutation>(
                        { it.noteId },
                        { it.sequence },
                        { it.mutationId }
                    )
                )
                .firstOrNull()
                ?: return@withLock null

            val claimed = next.copy(
                state = MutationState.IN_FLIGHT,
                leaseId = leaseId
            )
            rows[next.mutationId] = claimed
            publish()
            ClaimedMutation(
                row = claimed,
                leaseId = leaseId
            )
        }
    }

    private fun validCurrent(
        claimed: ClaimedMutation
    ): QueuedMutation? {
        val original = claimed.row
        val current = rows[original.mutationId]
            ?: return null

        return current.takeIf {
            it.accountId == original.accountId &&
                it.noteId == original.noteId &&
                it.sequence == original.sequence &&
                it.state == MutationState.IN_FLIGHT &&
                it.leaseId == claimed.leaseId
        }
    }

    override suspend fun markAck(
        claimed: ClaimedMutation,
        acknowledgedId: String
    ): Boolean = mutex.withLock {
        val row = validCurrent(claimed)
            ?: return@withLock false

        if (acknowledgedId != row.mutationId) {
            return@withLock false
        }

        val key = row.accountId to row.noteId
        val previous = ackedThrough[key] ?: 0L

        if (row.sequence != previous + 1L) {
            return@withLock false
        }

        ackedThrough[key] = row.sequence
        rows.remove(row.mutationId)
        publish()
        true
    }

    override suspend fun markRetry(
        claimed: ClaimedMutation,
        notBeforeMillis: Long
    ): Boolean = mutex.withLock {
        val row = validCurrent(claimed)
            ?: return@withLock false

        rows[row.mutationId] = row.copy(
            state = MutationState.PENDING,
            leaseId = null,
            notBeforeMillis = notBeforeMillis
        )
        publish()
        true
    }

    override suspend fun markUncertain(
        claimed: ClaimedMutation
    ): Boolean =
        changeClaimState(
            claimed,
            MutationState.UNCERTAIN
        )

    override suspend fun markNeedsAuth(
        claimed: ClaimedMutation
    ): Boolean =
        changeClaimState(
            claimed,
            MutationState.NEEDS_AUTH
        )

    override suspend fun markConflict(
        claimed: ClaimedMutation
    ): Boolean =
        changeClaimState(
            claimed,
            MutationState.CONFLICT
        )

    private suspend fun changeClaimState(
        claimed: ClaimedMutation,
        next: MutationState
    ): Boolean = mutex.withLock {
        val row = validCurrent(claimed)
            ?: return@withLock false

        rows[row.mutationId] = row.copy(
            state = next,
            leaseId = null
        )
        publish()
        true
    }

    override suspend fun snapshot(
        accountId: String
    ): List<QueuedMutation> =
        mutex.withLock {
            rows.values
                .filter { it.accountId == accountId }
                .map { it.copy() }
        }

    private fun publish() {
        mutableRows.value = rows.values
            .map { it.copy() }
    }
}
```

### 14.2. Tại sao fake này có Mutex?

Khi hai Worker cùng cố claim `(A,N01,seq2)`, fake phải mô phỏng tính chất **atomic conditional claim** thay vì để cả hai nhận cùng row. `Mutex` giúp các thao tác đọc–sửa–ghi trong fake trở thành một critical section. Nhưng **Mutex trong memory không thể chứng minh transaction của Room/SQLite** hoặc điều phối đa process. Vì thế cần test Room thật ở phần 29–30.

### 14.3. Fake chủ động không auto-ACK

`enqueue` chỉ thêm một row. `claimNext` chỉ đổi `PENDING → IN_FLIGHT`. **Chỉ `markAck` với đúng mutationId, leaseId và sequence mới xóa row và mở sequence kế tiếp**. Một fake “insert rồi tự remove ngay khi `send()` được gọi” sẽ che lỗi sau khi request gửi nhưng ACK bị mất.

### 14.4. Điểm cần bổ sung ở production

Fake trên cố ý tối giản và **không đầy đủ cho toàn bộ sản phẩm**:

- Không có lease expiry recovery thực tế; một row `IN_FLIGHT` có thể tồn tại mãi nếu Worker chết. Sản phẩm cần lưu `leaseUntil`/reconcile và không replay thiếu bằng chứng.
- Không mô phỏng trigger/FK/FTS index hoặc Room migration.
- Không tự quản lý thời gian retry theo process reboot/clock jump.
- Không phát triển thành một database thứ hai trong test suite với thuật toán khác production.
- Không hỗ trợ nhiều transaction nghiệp vụ atomic giữa note và outbox; integration test phải dùng Room thật cho điều đó.

Khi thêm một invariant mới vào production, **phải cập nhật hoặc làm test contract tương ứng cho fake**, tránh hai nguồn dữ liệu có hành vi khác nhau.

## 15. Tạo mutation fixture dễ đọc

Thay vì chép mười hai tham số `QueuedMutation(...)` ở từng test:

```kotlin
fun mutation(
    accountId: String = "A",
    noteId: String = "N01",
    sequence: Long = 1L,
    mutationId: String =
        accountId + "-" + noteId + "-" + sequence,
    notBeforeMillis: Long = 0L
): QueuedMutation = QueuedMutation(
    accountId = accountId,
    noteId = noteId,
    sequence = sequence,
    mutationId = mutationId,
    payloadJson = """{"kind":"UPDATE"}""",
    state = MutationState.PENDING,
    notBeforeMillis = notBeforeMillis
)
```

Dùng tên tham số để ca test tự giải thích:

```kotlin
val m2 = mutation(
    accountId = "A",
    noteId = "N01",
    sequence = 2L
)

val b1 = mutation(
    accountId = "B",
    noteId = "N01",
    sequence = 1L
)
```

**Không** dùng cùng `mutationId` cho hai account/note khác nhau trong một fixture. Với test retry, ngược lại, phải giữ **cùng ID và payload** giữa các lần gọi transport.

## 16. SyncEngine dùng test doubles qua constructor

Class thật đang được kiểm tra là **`SyncEngine`**. Nó không import Android `Context`, không tạo Retrofit instance và không gọi clock singleton.

### 16.1. Kết quả của một lượt chạy

```kotlin
enum class SyncPassResult {
    OFFLINE,
    SIGNED_OUT,
    SESSION_EXPIRED,
    IDLE,
    ACKED,
    RETRY_DEFERRED,
    UNCERTAIN,
    NEEDS_AUTH,
    CONFLICT,
    STALE_SESSION,
    STALE_CLAIM
}
```

`IDLE` có nghĩa **không có mutation đủ điều kiện ngay lúc đó**, không chắc outbox hoàn toàn trống. `ACKED` mô tả **một mutation đã có ACK hợp lệ**, không nghĩa toàn bộ queue đã sync.

### 16.2. Implementation một lượt

```kotlin
class SyncEngine(
    private val clock: TimeSource,
    private val network: NetworkMonitor,
    private val session: AccountSession,
    private val store: MutationStore,
    private val transport: MutationTransport,
    private val newLeaseId: () -> String
) {
    suspend fun runOne(): SyncPassResult {
        val owner = session.snapshot()
            ?: return SyncPassResult.SIGNED_OUT

        if (clock.nowMillis() >=
            owner.expiresAtMillis
        ) {
            return SyncPassResult.SESSION_EXPIRED
        }

        if (!network.isConnected()) {
            return SyncPassResult.OFFLINE
        }

        val claimed = store.claimNext(
            accountId = owner.accountId,
            nowMillis = clock.nowMillis(),
            leaseId = newLeaseId()
        ) ?: return SyncPassResult.IDLE

        // Tránh gửi nếu session đổi ngay sau claim.
        val latest = session.snapshot()
        if (
            latest == null ||
            latest.accountId != owner.accountId ||
            latest.generation != owner.generation ||
            clock.nowMillis() >= latest.expiresAtMillis
        ) {
            store.markNeedsAuth(claimed)
            return SyncPassResult.STALE_SESSION
        }

        // Dùng credential của owner vừa được kiểm chứng,
        // KHÔNG đọc lại một "current token" khác của B.
        val outcome = transport.send(
            token = owner.accessToken,
            mutation = claimed.row
        )

        return when (outcome) {
            is TransportOutcome.Ack -> {
                val ok = store.markAck(
                    claimed,
                    outcome.mutationId
                )
                if (ok) {
                    SyncPassResult.ACKED
                } else {
                    // Không tự sửa state khi claim đã cũ
                    // hoặc ACK sai ID. Phần recovery sẽ
                    // đối soát row còn tồn tại.
                    SyncPassResult.STALE_CLAIM
                }
            }

            is TransportOutcome.Retryable -> {
                val ok = store.markRetry(
                    claimed,
                    outcome.notBeforeMillis
                )
                if (ok) {
                    SyncPassResult.RETRY_DEFERRED
                } else {
                    SyncPassResult.STALE_CLAIM
                }
            }

            TransportOutcome.Uncertain -> {
                val ok = store.markUncertain(claimed)
                if (ok) {
                    SyncPassResult.UNCERTAIN
                } else {
                    SyncPassResult.STALE_CLAIM
                }
            }

            TransportOutcome.NeedsAuthentication -> {
                val ok = store.markNeedsAuth(claimed)
                if (ok) {
                    SyncPassResult.NEEDS_AUTH
                } else {
                    SyncPassResult.STALE_CLAIM
                }
            }

            TransportOutcome.Conflict -> {
                val ok = store.markConflict(claimed)
                if (ok) {
                    SyncPassResult.CONFLICT
                } else {
                    SyncPassResult.STALE_CLAIM
                }
            }
        }
    }
}
```

**Các ranh giới quan trọng của skeleton:**

1. `runOne` chỉ xử lý **một mutation**. Một Worker thực tế có thể gọi nhiều lượt với ngân sách về thời gian/lệnh và stop policy.
2. Không catch `CancellationException`: nếu Worker bị cancel khi `send` đang suspend, exception lan ra và row vẫn có thể `IN_FLIGHT`. **Đường recovery lease/uncertain phải được bổ sung ở production**, không tự coi remote side effect bị hủy.
3. `Retryable` chỉ được trả khi transport/server contract đảm bảo retry cùng mutation là an toàn; timeout POST không idempotent không được map bừa thành Retryable.
4. `markAck(...)=false` không có nghĩa server thất bại, mà có thể là stale lease/claim; cần đối soát tình trạng local.
5. Kiểm tra session trước send giảm nguy cơ sai owner, nhưng **không có transaction nguyên tử bao trùm session switch và HTTP send**. Nếu session đổi *trong lúc request* đã gửi, response vẫn được commit **về owner A** chứ không gán B. Chính sách cancel/stop work theo logout phải được thiết kế riêng.
6. Trong sản phẩm thật, `MutationTransport` phải kiểm tra response thuộc đúng account/note/mutation và quyền xác thực, không chỉ tin chuỗi mutationId trong response không đáng tin.
7. Nếu server hỗ trợ token refresh, cần có coordinator đúng account/generation, không tự dùng token mới của một account khác.
8. `newLeaseId` phải tạo ID đủ duy nhất cho mỗi claim; trong test có thể dùng chuỗi dự đoán, production dùng nguồn ID đáng tin.

### 16.3. Một test chỉ có một “điểm điều khiển”

```kotlin
val clock = FakeClock(10_000L)
val network = FakeNetworkMonitor(true)
val session = FakeAccountSession(sessionA())
val store = InMemoryMutationStore()

val transport = ScriptedFakeTransport(
    listOf(TransportOutcome.Ack("A-N01-1"))
)

val engine = SyncEngine(
    clock = clock,
    network = network,
    session = session,
    store = store,
    transport = transport,
    newLeaseId = { "lease-test-1" }
)
```

Trong unit test, ta có thể điều khiển **tất cả sự kiện bên ngoài** bằng vài câu lệnh ngắn. Không phải đợi Wi‑Fi thật về, chỉnh giờ hệ thống hoặc đăng nhập qua UI.

## 17. Test 1: offline không chạm transport, không làm mất mutation

```kotlin
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class SyncEngineUnitTest {

    @Test
    fun offlineLeavesMutationPending() = runTest {
        val clock = FakeClock(10_000L)
        val network = FakeNetworkMonitor(false)
        val sessions = FakeAccountSession(sessionA())
        val store = InMemoryMutationStore()

        store.enqueue(
            mutation(
                accountId = "A",
                noteId = "N01",
                sequence = 1L
            )
        )

        val transport = ScriptedFakeTransport(
            outcomes = emptyList()
        )
        val engine = SyncEngine(
            clock, network, sessions, store,
            transport, newLeaseId = { "lease-1" }
        )

        val result = engine.runOne()

        assertEquals(SyncPassResult.OFFLINE, result)
        assertTrue(transport.calls.isEmpty())

        val rows = store.snapshot("A")
        assertEquals(1, rows.size)
        assertEquals(
            MutationState.PENDING,
            rows.single().state
        )
    }
}
```

**Vì sao test này mạnh hơn “network.isConnected() == false”?** Nó kiểm tra **hệ quả nghiệp vụ**: không có HTTP call và dữ liệu pending còn nguyên. Một method network monitor trả false vẫn có thể bị code khác bỏ qua; test phải bảo vệ bất biến.

## 18. Test 2: ACK đúng ID mới loại mutation

### 18.1. Chạy một mutation thành công

```kotlin
@Test
fun ackRemovesOnlyMatchingMutation() = runTest {
    val store = InMemoryMutationStore()
    store.enqueue(mutation("A", "N01", 1L))
    store.enqueue(mutation("B", "N01", 1L))

    val transport = ScriptedFakeTransport(
        listOf(
            TransportOutcome.Ack("A-N01-1")
        )
    )

    val engine = SyncEngine(
        clock = FakeClock(1_000L),
        network = FakeNetworkMonitor(true),
        session = FakeAccountSession(sessionA()),
        store = store,
        transport = transport,
        newLeaseId = { "l-a" }
    )

    assertEquals(
        SyncPassResult.ACKED,
        engine.runOne()
    )
    assertTrue(store.snapshot("A").isEmpty())
    assertEquals(1, store.snapshot("B").size)

    val call = transport.calls.single()
    assertEquals("A", call.accountId)
    assertEquals("test-token-A", call.token)
}
```

### 18.2. ACK sai mutationId không được xóa

```kotlin
@Test
fun wrongAckCannotDeletePendingWork() = runTest {
    val store = InMemoryMutationStore()
    store.enqueue(mutation("A", "N01", 1L))

    val transport = ScriptedFakeTransport(
        listOf(TransportOutcome.Ack("wrong-id"))
    )

    val engine = SyncEngine(
        FakeClock(1_000L),
        FakeNetworkMonitor(true),
        FakeAccountSession(sessionA()),
        store,
        transport
    ) { "lease" }

    assertEquals(
        SyncPassResult.STALE_CLAIM,
        engine.runOne()
    )
    val row = store.snapshot("A").single()
    assertEquals("A-N01-1", row.mutationId)
    assertEquals(
        MutationState.IN_FLIGHT,
        row.state
    )
}
```

Một ACK mismatch có thể là response sai/đáng nghi, không được tự “sửa” bằng cách xóa row. Production nên gắn `UNKNOWN/PROTOCOL_ERROR` hoặc đối soát theo policy để tránh `IN_FLIGHT` bị kẹt; skeleton ở đây giữ row để không mất dữ liệu.

## 19. Test 3: sequence của một note không được vượt ACK

Trước test, seed head `lastAckedSequence=1` rồi thêm seq2 và seq3. Test này **không cần** chạy toàn bộ Worker; bản fake store phải cư xử như transactional claim của Room.

```kotlin
@Test
fun cannotSendThirdBeforeSecondAck() = runTest {
    val store = InMemoryMutationStore()
    store.seedAckedThrough("A", "N01", 1L)

    store.enqueue(mutation("A", "N01", 2L))
    store.enqueue(mutation("A", "N01", 3L))

    val first = store.claimNext(
        accountId = "A",
        nowMillis = 1_000L,
        leaseId = "lease-2"
    )

    assertEquals(2L, first?.row?.sequence)

    val beforeAck = store.claimNext(
        accountId = "A",
        nowMillis = 1_000L,
        leaseId = "lease-3"
    )

    assertEquals(null, beforeAck)

    val confirmed = store.markAck(
        first!!,
        acknowledgedId = "A-N01-2"
    )
    assertTrue(confirmed)

    val third = store.claimNext(
        accountId = "A",
        nowMillis = 1_000L,
        leaseId = "lease-3"
    )
    assertEquals(3L, third?.row?.sequence)
}
```

**Hai loại “được phép song song” khác nhau:** Seq3 cùng N01 không được vượt seq2, nhưng N02 là note khác có thể tiến khi N01 bị defer, nếu không có global ordering requirement. Fake nên phản ánh đúng thứ tự mà sản phẩm đã chọn, không tự áp một hàng đợi FIFO cho mọi note trong mọi account.

## 20. Test 4: retry theo fake wall clock, không sleep

Giả định server trả `429 Retry-After=3 giây` và HTTP adapter đã xác minh replay cùng ID là an toàn. Test bắt đầu lúc `10_000 ms`, nên `notBeforeMillis=13_000 ms`.

```kotlin
@Test
fun retryWaitsForFakeClockDeadline() = runTest {
    val clock = FakeClock(10_000L)
    val store = InMemoryMutationStore()
    store.enqueue(mutation("A", "N01", 1L))

    val transport = ScriptedFakeTransport(
        listOf(
            TransportOutcome.Retryable(
                notBeforeMillis = 13_000L
            ),
            TransportOutcome.Ack("A-N01-1")
        )
    )

    var leaseNo = 0
    val engine = SyncEngine(
        clock,
        FakeNetworkMonitor(true),
        FakeAccountSession(sessionA()),
        store,
        transport
    ) {
        leaseNo++
        "lease-" + leaseNo
    }

    assertEquals(
        SyncPassResult.RETRY_DEFERRED,
        engine.runOne()
    )
    assertEquals(1, transport.calls.size)

    clock.advanceBy(2_999L)
    assertEquals(
        SyncPassResult.IDLE,
        engine.runOne()
    )
    assertEquals(1, transport.calls.size)

    clock.advanceBy(1L)
    assertEquals(
        SyncPassResult.ACKED,
        engine.runOne()
    )
    assertEquals(2, transport.calls.size)
    assertTrue(store.snapshot("A").isEmpty())

    assertEquals(
        transport.calls[0].mutationId,
        transport.calls[1].mutationId
    )
}
```

**Bất biến:** trước mốc retry không có request thứ hai; tại mốc, đúng mutationId được gửi lại, không tạo ID mới. Đây là test deterministic, không cần ba giây thời gian thực.

### 20.1. Vì sao `Result.retry()` của WorkManager không đủ?

`Result.retry()` lên lịch một **WorkRequest** theo backoff/quota của WorkManager, nhưng mỗi mutation còn có `notBeforeMillis` riêng. Nếu fake store chỉ nhìn `runAttemptCount` và bỏ qua deadline mutation, Worker có thể gửi trước `Retry-After` server cho phép. Cần phân biệt **work-level scheduling** và **mutation-level retry policy**.

## 21. Test 5: timeout chưa rõ không được tự replay

```kotlin
@Test
fun uncertainOutcomeStaysForReconciliation() =
    runTest {
        val store = InMemoryMutationStore()
        store.enqueue(mutation("A", "N01", 1L))
        store.enqueue(mutation("A", "N01", 2L))

        val transport = ScriptedFakeTransport(
            listOf(TransportOutcome.Uncertain)
        )

        val engine = SyncEngine(
            FakeClock(1_000L),
            FakeNetworkMonitor(true),
            FakeAccountSession(sessionA()),
            store,
            transport
        ) { "lease-unknown" }

        assertEquals(
            SyncPassResult.UNCERTAIN,
            engine.runOne()
        )

        assertEquals(
            SyncPassResult.IDLE,
            engine.runOne()
        )
        assertEquals(1, transport.calls.size)

        val rows = store.snapshot("A")
        assertEquals(2, rows.size)
        assertEquals(
            MutationState.UNCERTAIN,
            rows.first { it.sequence == 1L }.state
        )
        assertEquals(
            MutationState.PENDING,
            rows.first { it.sequence == 2L }.state
        )
    }
```

`Uncertain` **không** có nghĩa server chắc chắn chưa commit. Lượt tiếp theo không tự claim seq1 lần nữa vì state không còn PENDING; cũng không claim seq2 vì seq1 chưa ACK. Khi server hỗ trợ truy vấn trạng thái theo mutationId hoặc idempotency, một **reconciliation component riêng** có thể cập nhật trạng thái có căn cứ. Test engine này không tự chế logic đó.

## 22. Test 6: token hết hạn và account switch

### 22.1. Expiry đúng boundary

```kotlin
@Test
fun expiredSessionNeverSendsNetworkCall() = runTest {
    val store = InMemoryMutationStore()
    store.enqueue(mutation("A", "N01", 1L))

    val transport = ScriptedFakeTransport(
        emptyList()
    )

    val engine = SyncEngine(
        clock = FakeClock(100_000L),
        network = FakeNetworkMonitor(true),
        session = FakeAccountSession(
            sessionA(expiresAtMillis = 100_000L)
        ),
        store = store,
        transport = transport,
        newLeaseId = { "lease-expired" }
    )

    assertEquals(
        SyncPassResult.SESSION_EXPIRED,
        engine.runOne()
    )
    assertTrue(transport.calls.isEmpty())
    assertEquals(
        MutationState.PENDING,
        store.snapshot("A").single().state
    )
}
```

Đúng mốc `expiresAtMillis` thì không được tiếp tục dùng token theo chính sách ví dụ. Thực tế có thể có clock skew/refresh buffer và token rotation; test cần phản ánh server contract, không coi mọi JWT như chỉ một dạng timestamp duy nhất.

### 22.2. Khi session đang là B, không gửi A bằng token B

```kotlin
@Test
fun sessionBOnlyDrainsQueueB() = runTest {
    val store = InMemoryMutationStore()
    store.enqueue(mutation("A", "N01", 1L))
    store.enqueue(mutation("B", "N01", 1L))

    val transport = ScriptedFakeTransport(
        listOf(TransportOutcome.Ack("B-N01-1"))
    )

    val engine = SyncEngine(
        FakeClock(1_000L),
        FakeNetworkMonitor(true),
        FakeAccountSession(sessionB()),
        store,
        transport
    ) { "lease-B" }

    assertEquals(
        SyncPassResult.ACKED,
        engine.runOne()
    )
    assertEquals("B", transport.calls.single().accountId)
    assertEquals(
        "test-token-B",
        transport.calls.single().token
    )
    assertEquals(1, store.snapshot("A").size)
    assertTrue(store.snapshot("B").isEmpty())
}
```

Nếu sản phẩm cho phép sync A khi B đang foreground, cần credential store **đúng accountId A** và policy xử lý nhiều account rõ ràng; không tái sử dụng activeSession B. Bài này dùng mô hình **mỗi lượt xử lý active account** để test dễ quan sát.

### 22.3. Test chuyển account trước khi gửi

Có thể tạo một test double session đổi generation **giữa claim và send**. Nếu `SyncEngine` phát hiện `latest.accountId/generation` khác snapshot ban đầu, nó trả `STALE_SESSION` và không gọi transport. Tình huống chuyển account **sau khi đã gửi** khác: request có thể đã được server xử lý, nên không được suy cancel sẽ rollback. Khi nhận ACK hợp lệ, chỉ cập nhật row đúng owner của request.

## 23. Test 7: hủy coroutine không được nuốt `CancellationException`

Một Worker có thể bị hệ thống stop giữa request, nhưng server có thể đã nhận nó. Test double transport có thể **treo có chủ đích** bằng `CompletableDeferred` để mô phỏng request đang chờ.

### 23.1. Transport treo cho đến khi test quyết định

```kotlin
import kotlinx.coroutines.CompletableDeferred

class SuspendingFakeTransport : MutationTransport {
    val callStarted =
        CompletableDeferred<Unit>()

    val gate =
        CompletableDeferred<TransportOutcome>()

    override suspend fun send(
        token: String,
        mutation: QueuedMutation
    ): TransportOutcome {
        callStarted.complete(Unit)
        return gate.await()
    }
}
```

### 23.2. Test cancellation ở đúng điểm xen kẽ

```kotlin
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@Test
fun cancellationKeepsInFlightForRecovery() =
    runTest {
        val store = InMemoryMutationStore()
        store.enqueue(mutation("A", "N01", 1L))

        val transport = SuspendingFakeTransport()
        val engine = SyncEngine(
            FakeClock(1_000L),
            FakeNetworkMonitor(true),
            FakeAccountSession(sessionA()),
            store,
            transport
        ) { "lease-cancel" }

        val job = launch {
            engine.runOne()
        }

        transport.callStarted.await()
        job.cancelAndJoin()

        assertEquals(
            MutationState.IN_FLIGHT,
            store.snapshot("A").single().state
        )
    }
```

**Ý nghĩa:** `CancellationException` lan từ `gate.await()` ra coroutine được hủy; row **không tự bị xóa**. Production phải có **lease expiry + xác minh trạng thái từ server** trước khi retry hoặc xóa row. Đừng biến việc giữ `IN_FLIGHT` sau cancel thành một lời hứa “không bao giờ bị kẹt”; test recovery riêng phải phát hiện và xử lý.

### 23.3. Không bắt exception rồi trả `ACKED` giả

```kotlin
// PHẢN VÍ DỤ:
try {
    transport.send(token, mutation)
} catch (e: Exception) {
    // Sai: nuốt CancellationException,
    // rồi coi request đã thành công.
    return SyncPassResult.ACKED
}
```

Nếu cần bắt một tập lỗi network cụ thể, tránh nuốt `CancellationException`; khi dùng broad catch phù hợp, **rethrow cancellation**.

## 24. Test 8: nguồn dữ liệu fake có đúng thứ tự và khác account

### 24.1. Hai claim không được lấy cùng row

```kotlin
@Test
fun secondClaimCannotTakeInFlightRow() = runTest {
    val store = InMemoryMutationStore()
    store.enqueue(mutation("A", "N01", 1L))

    val first = store.claimNext(
        "A", 1_000L, "lease-1"
    )
    val second = store.claimNext(
        "A", 1_000L, "lease-2"
    )

    assertEquals(1L, first?.row?.sequence)
    assertEquals(null, second)
}
```

### 24.2. Note khác có thể tiến khi N01 bị defer

```kotlin
@Test
fun deferredNoteDoesNotBlockAnotherNote() =
    runTest {
        val store = InMemoryMutationStore()

        store.enqueue(
            mutation(
                accountId = "A",
                noteId = "N01",
                sequence = 1L,
                notBeforeMillis = 10_000L
            )
        )
        store.enqueue(
            mutation(
                accountId = "A",
                noteId = "N02",
                sequence = 1L,
                notBeforeMillis = 0L
            )
        )

        val claimed = store.claimNext(
            "A", nowMillis = 1_000L,
            leaseId = "lease-n02"
        )
        assertEquals("N02", claimed?.row?.noteId)
    }
```

Lưu ý `claimNext` sort deterministic theo noteId ở fake. Trong production, nếu business yêu cầu fairness theo `createdAtMillis` hoặc priority, cần thêm field và sửa fake/Room cùng lúc, không để fake luôn ưu tiên “N01” chỉ vì tên ngắn.

### 24.3. Stale lease không được ghi ACK

```kotlin
@Test
fun staleLeaseCannotAcknowledgeNewClaim() = runTest {
    val store = InMemoryMutationStore()
    store.enqueue(mutation("A", "N01", 1L))

    val first = store.claimNext(
        "A", 1_000L, "old-lease"
    )!!

    assertEquals(
        true,
        store.markRetry(
            first, notBeforeMillis = 2_000L
        )
    )

    val second = store.claimNext(
        "A", 2_000L, "new-lease"
    )!!

    assertEquals(
        false,
        store.markAck(
            first, "A-N01-1"
        )
    )

    assertEquals(
        true,
        store.markAck(
            second, "A-N01-1"
        )
    )

    assertTrue(store.snapshot("A").isEmpty())
}
```

Fake kiểm tra `leaseId` tại thời điểm cập nhật. Đây là điều kiện cần để callback cũ không xóa row mới, nhưng **không tự ngăn** server nhận request trùng: replay safety còn dựa server idempotency contract.


## 25. Giữ test độc lập, không có trạng thái chia sẻ

Trong JUnit 4, các ví dụ `@Test` từ phần **18–24** được viết ngắn để dễ đọc: **đặt các method đó bên trong `class SyncEngineUnitTest`** ở phần 17 hoặc các JUnit test classes tương ứng; không để top-level `@Test` ngoài class. Mỗi method phải tự tạo `FakeClock`, `FakeNetworkMonitor`, `FakeAccountSession`, `InMemoryMutationStore` và `ScriptedFakeTransport`.

### 25.1. Phản ví dụ shared fixture

```kotlin
// PHẢN VÍ DỤ: singleton sống qua nhiều tests.
// object SharedFixture {
//     val store = InMemoryMutationStore()
//     val fakeTransport = ScriptedFakeTransport(...)
// }
```

Nếu Test A đã ACK N01 rồi Test B dùng lại store, Test B có thể pass/fail theo thứ tự test. Đừng gọi `@FixMethodOrder` để che một thiết kế test phụ thuộc thứ tự.

### 25.2. Fixture factory, nhưng mỗi lần trả một hệ riêng

```kotlin
data class SyncFixture(
    val clock: FakeClock,
    val network: FakeNetworkMonitor,
    val sessions: FakeAccountSession,
    val store: InMemoryMutationStore,
    val transport: ScriptedFakeTransport,
    val engine: SyncEngine
)

fun makeSyncFixture(
    outcomes: List<TransportOutcome>,
    initiallyOnline: Boolean = true,
    initialSession: ActiveSession? = sessionA(),
    nowMillis: Long = 1_000L
): SyncFixture {
    val clock = FakeClock(nowMillis)
    val network =
        FakeNetworkMonitor(initiallyOnline)
    val sessions =
        FakeAccountSession(initialSession)
    val store = InMemoryMutationStore()
    val transport =
        ScriptedFakeTransport(outcomes)

    var nextLease = 0L
    val engine = SyncEngine(
        clock = clock,
        network = network,
        session = sessions,
        store = store,
        transport = transport,
        newLeaseId = {
            nextLease += 1L
            "lease-" + nextLease
        }
    )

    return SyncFixture(
        clock, network, sessions,
        store, transport, engine
    )
}
```

Mỗi lần `makeSyncFixture` được gọi tạo các object và queue mới; **không** dùng biến mutable ở companion object làm chung giữa các test. Tránh abstract test base quá phức tạp khiến người đọc phải lần theo năm lớp để biết một case đang giả lập trạng thái gì.

## 26. Fake cho random/jitter và ID: ranh giới thường bị bỏ quên

Chỉ fake thời gian nhưng retry sử dụng `Random.nextLong(...)` toàn cục sẽ vẫn có sự bất định. Tương tự, `UUID.randomUUID()` trong test khiến kỳ vọng log/request khó đoán.

### 26.1. Random source rõ

```kotlin
interface JitterSource {
    fun betweenInclusive(
        minMillis: Long,
        maxMillis: Long
    ): Long
}

class ConstantJitter(
    private val chosenMillis: Long
) : JitterSource {
    override fun betweenInclusive(
        minMillis: Long,
        maxMillis: Long
    ): Long {
        require(minMillis <= chosenMillis)
        require(chosenMillis <= maxMillis)
        return chosenMillis
    }
}
```

Cho thuật toán retry, kiểm tra cả trường hợp jitter=0, jitter=max, overflow và budget tối đa. Production dùng nguồn random phù hợp, fake dùng `ConstantJitter` hoặc seeded source. **Không** dùng random giả từ một singleton giữa các test nếu không reset seed.

### 26.2. Ví dụ tính backoff an toàn

```kotlin
fun cappedExponentialDelay(
    attempt: Int,
    baseMillis: Long = 1_000L,
    capMillis: Long = 60_000L
): Long {
    require(attempt >= 1)
    require(baseMillis > 0)
    require(capMillis >= baseMillis)

    var delay = baseMillis
    repeat((attempt - 1).coerceAtMost(62)) {
        delay = if (delay >= capMillis / 2L) {
            capMillis
        } else {
            (delay * 2L).coerceAtMost(capMillis)
        }
    }
    return delay
}
```

`attempt=1` trả base; attempt tăng thì nhân đôi tới cap. Phần jitter có thể lấy từ `JitterSource` trong khoảng `0..delay`, và chính sách retry-after từ server cần **không retry sớm hơn** mốc bắt buộc. Đừng dùng `delay(2.0.pow(attempt)...` không chặn overflow trong code nền.

### 26.3. Test boundary

```kotlin
@Test
fun exponentialBackoffStopsAtCap() {
    assertEquals(
        1_000L, cappedExponentialDelay(1)
    )
    assertEquals(
        2_000L, cappedExponentialDelay(2)
    )
    assertEquals(
        4_000L, cappedExponentialDelay(3)
    )
    assertEquals(
        60_000L, cappedExponentialDelay(40)
    )
}
```

Hàm backoff là **thuật toán** của ứng dụng. WorkManager cũng có backoff riêng cho WorkRequest; không cộng chồng nhiều tầng retry một cách vô thức.

## 27. Fake Flow cho ViewModel và Jetpack Compose

Nhiều bài test chỉ giả network response rồi bỏ qua vấn đề UI vẫn giữ dữ liệu A sau khi chuyển sang B. ViewModel không nên trực tiếp đọc `FakeClock` hoặc `MutationStore` nếu nó chỉ cần **trạng thái hiển thị** đã được repository tổng hợp.

### 27.1. Contract cho UI

```kotlin
import kotlinx.coroutines.flow.Flow

data class NoteSyncSummary(
    val accountId: String,
    val pendingCount: Int,
    val uncertainCount: Int,
    val needsAuthCount: Int
)

interface SyncSummarySource {
    fun observeSummary(
        accountId: String
    ): Flow<NoteSyncSummary>
}
```

**Fake** có khả năng phát dữ liệu theo từng account:

```kotlin
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.map

class FakeSyncSummarySource : SyncSummarySource {
    private val mutableAll =
        MutableStateFlow<Map<String, NoteSyncSummary>>(
            emptyMap()
        )

    fun emit(
        summary: NoteSyncSummary
    ) {
        mutableAll.value =
            mutableAll.value +
                (summary.accountId to summary)
    }

    override fun observeSummary(
        accountId: String
    ): Flow<NoteSyncSummary> =
        mutableAll.map { all ->
            all[accountId] ?: NoteSyncSummary(
                accountId,
                pendingCount = 0,
                uncertainCount = 0,
                needsAuthCount = 0
            )
        }
}
```

**Cẩn trọng:** Trạng thái mặc định count=0 trong fake demo **không** được ViewModel giải thích là “đã sync” trước lần load nguồn thật. Trong sản phẩm, dùng `Loading/Unknown` ban đầu rồi mới hiển thị count=0 khi Room đã query thành công.

### 27.2. ViewModel với Loading ban đầu

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn

sealed interface SyncUiState {
    data object Loading : SyncUiState

    data class Ready(
        val accountId: String,
        val pendingCount: Int,
        val hasUncertain: Boolean,
        val needsAuthentication: Boolean
    ) : SyncUiState
}

class SyncStatusViewModel(
    private val accountId: String,
    source: SyncSummarySource
) : ViewModel() {

    val state: StateFlow<SyncUiState> =
        source.observeSummary(accountId)
            .map<NoteSyncSummary, SyncUiState> {
                summary ->
                SyncUiState.Ready(
                    accountId = summary.accountId,
                    pendingCount = summary.pendingCount,
                    hasUncertain =
                        summary.uncertainCount > 0,
                    needsAuthentication =
                        summary.needsAuthCount > 0
                )
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(
                    stopTimeoutMillis = 5_000L
                ),
                initialValue = SyncUiState.Loading
            )
}
```

Trong Compose, UI nên dùng `collectAsStateWithLifecycle` trên `state` và hiển thị Loading khi dữ liệu chưa được xác nhận. Không dựa vào `WorkInfo.SUCCEEDED` để báo “đã đồng bộ hết” khi Room còn UNCERTAIN.

### 27.3. Test StateFlow với Main dispatcher giả

Trên local JVM, `viewModelScope` cần `Dispatchers.Main`; inject test Main dispatcher bằng JUnit rule, hoặc dùng cấu trúc coroutine scope được tiêm. Trong ví dụ này test **sở hữu Main dispatcher** và reset sau test:

```kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.TestDispatcher
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.setMain
import kotlinx.coroutines.test.resetMain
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

Test một account:

```kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class SyncStatusViewModelTest {

    @get:Rule
    val mainDispatcherRule = MainDispatcherRule()

    @Test
    fun accountAObservesOnlyItsOwnSummary() = runTest {
        val fake = FakeSyncSummarySource()
        val vm = SyncStatusViewModel(
            accountId = "A",
            source = fake
        )

        // WhileSubscribed chỉ collect upstream khi
        // có subscriber, không đủ để chỉ đọc value.
        backgroundScope.launch(
            UnconfinedTestDispatcher(testScheduler)
        ) {
            vm.state.collect { }
        }

        fake.emit(
            NoteSyncSummary(
                accountId = "A",
                pendingCount = 2,
                uncertainCount = 1,
                needsAuthCount = 0
            )
        )
        fake.emit(
            NoteSyncSummary(
                accountId = "B",
                pendingCount = 100,
                uncertainCount = 0,
                needsAuthCount = 0
            )
        )

        advanceUntilIdle()
        assertEquals(
            SyncUiState.Ready(
                accountId = "A",
                pendingCount = 2,
                hasUncertain = true,
                needsAuthentication = false
            ),
            vm.state.value
        )
    }
}
```

**Quan trọng:** `MainDispatcherRule` trong test thật nên có scheduler tương thích với `runTest`. Khi `Dispatchers.Main` đã được đặt bằng một `TestDispatcher`, `runTest` và các TestDispatcher tạo sau thường chia sẻ scheduler Main theo hướng dẫn, nhưng nếu bạn truyền một scheduler khác thủ công, test có thể không điều khiển được mọi coroutine. Nên dùng rule/harness thống nhất với phiên bản `kotlinx-coroutines-test` của dự án.

### 27.4. Không test UI bằng cách giả “luôn Ready”

Một fake `observeSummary` luôn trả count=0 có thể khiến UI test không phát hiện Loading bị vẽ sai, tình trạng conflict bị ẩn hoặc account B bị render dữ liệu A. Nên có **kịch bản phát state**: Loading → Pending(2) → Uncertain(1) → Acked/Ready(0), và test cả việc session/route đổi account.

## 28. Compose UI test: kiểm tra kết quả người dùng thấy

Khi đã có ViewModel test, thêm một test giao diện **ở đúng tầng** để xác nhận UI không nói sai trạng thái. Một Composable demo:

```kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun SyncStatusContent(state: SyncUiState) {
    when (state) {
        SyncUiState.Loading ->
            Text("Đang đọc trạng thái đồng bộ")

        is SyncUiState.Ready -> {
            val message = when {
                state.needsAuthentication ->
                    "Cần đăng nhập để đồng bộ"

                state.hasUncertain ->
                    "Đang kiểm tra kết quả trên máy chủ"

                state.pendingCount > 0 ->
                    "Có " + state.pendingCount +
                        " thay đổi chưa đồng bộ"

                else ->
                    "Đã đồng bộ"
            }
            Text(message)
        }
    }
}
```

Một UI test không cần mở Room/Internet:

```kotlin
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import org.junit.Rule
import org.junit.Test

class SyncStatusComposeTest {

    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun uncertainDoesNotSayFullySynced() {
        composeRule.setContent {
            SyncStatusContent(
                SyncUiState.Ready(
                    accountId = "A",
                    pendingCount = 0,
                    hasUncertain = true,
                    needsAuthentication = false
                )
            )
        }

        composeRule
            .onNodeWithText(
                "Đang kiểm tra kết quả trên máy chủ"
            )
            .assertIsDisplayed()
    }
}
```

**Giới hạn:** Test này bảo vệ text/state mapping, không chứng minh ViewModel subscriptions hoặc persistence. Muốn test navigation/flow đầy đủ, dùng `createAndroidComposeRule` và fake source được inject vào Activity test, rồi kiểm tra khi state thay đổi. Không cố mock Compose runtime.

## 29. Khi nào dùng Room in-memory thay vì fake data source?

`InMemoryMutationStore` giúp chạy rất nhanh các test của `SyncEngine`. Nhưng nó là **một implementation khác** Room; mọi lỗi SQL, transaction, index, foreign key, migration và Flow invalidation của Room đều có thể bị bỏ sót.

### 29.1. Những câu hỏi bắt buộc có Room thật

- `WHERE accountId=:accountId` có ở mọi câu update/delete/claim không?
- `(accountId,noteId,sequence)` có unique constraint đúng không?
- Hai Worker cùng claim một row có thể race không?
- `note update + outbox enqueue` có commit/rollback atomically không?
- Nếu database bị kill/reopen, `PENDING/IN_FLIGHT/UNCERTAIN` còn không?
- `Flow<List<NoteEntity>>` có phản ứng đúng khi Room invalidates table không?
- Migration v1→v2 có giữ mutationId, accountId, lastAckedSequence không?
- Foreign key hoặc trigger có vô tình xóa mutation chưa ACK không?

**Không** dùng mock DAO để trả “xóa một row” rồi kết luận câu SQL/transaction đã được kiểm thử.

### 29.2. Test Room trên Android instrumented test

Một khung kiểm thử Room in-memory (điều chỉnh entity/DAO theo schema **thật** của dự án):

```kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class OutboxRoomIntegrationTest {
    private lateinit var db: NotesDatabase

    @Before
    fun open() {
        val context =
            ApplicationProvider
                .getApplicationContext<Context>()

        db = Room.inMemoryDatabaseBuilder(
            context,
            NotesDatabase::class.java
        ).build()
    }

    @After
    fun close() {
        db.close()
    }

    @Test
    fun accountAClaimDoesNotTouchB() = runTest {
        // 1. Seed A:N01 seq1, B:N01 seq1
        // 2. Gọi DAO claim cho A
        // 3. Assert A row IN_FLIGHT
        // 4. Assert B row vẫn PENDING
        // 5. Assert unique keys/transaction thực
        //
        // Bổ sung entity/method từ schema thực,
        // không dùng FakeMutationStore để qua test.
    }
}
```

Đoạn này là **khung integration test**, không phải test đầy đủ có thể chạy ngay: `NotesDatabase` và các DAO/query do codebase thật định nghĩa. Không bịa SQL khác schema chỉ để làm test “pass”. Android Developers khuyên test database trên thiết bị và có thể dùng Room in-memory; với Room multiplatform/SQLite driver mới có các lựa chọn phù hợp khác tùy version.

### 29.3. Concurrency: test fake và Room theo cùng contract

Một cách tốt là viết **contract tests** dùng một `MutationStoreFactory` và chạy cùng assertions cho:

1. `InMemoryMutationStore`.
2. `RoomMutationStore` (instrumentation, tạo database mới mỗi test).

Nhờ vậy, khi fake cho phép seq3 vượt seq2 nhưng Room không cho, hoặc ngược lại, test có tín hiệu về **contract drift**. Chú ý những đặc tính production như transactions/cancellation cần những test riêng ngoài contract cơ bản.

## 30. File-backed Room để kiểm tra process recreation và migration

Room in-memory biến mất sau khi đóng DB, nên **không thể** chứng minh lưu outbox qua process death. Muốn kiểm chứng persistence:

1. Tạo tên database test ngẫu nhiên, tách biệt dữ liệu người dùng.
2. Mở Room với file-backed database.
3. Seed A:N01 và pending mutation m-102; commit.
4. Đóng database instance.
5. Mở Room instance khác vào **cùng file**.
6. Assert mutationId/payload/state/sequence/account vẫn nguyên.
7. Tiếp tục retry/reconciliation, bảo vệ N01 của B.
8. Dọn database test file/sidecars từ fixture, **không** xóa database production.

### 30.1. “Đóng rồi mở lại” vẫn chưa bằng process death thực

Một file-backed reopen test phát hiện lỗi persistence/disk schema, nhưng chưa mô phỏng tất cả trường hợp OS kill giữa HTTP callback và Room commit. Để test mạnh hơn, dùng instrumentation harness có thể stop/restart process hoặc kiểm thử WorkManager rescheduling trên thiết bị. Không claim toàn bộ crash-safety chỉ vì in-memory test xanh.

### 30.2. Không dùng destructive migration cho outbox

`fallbackToDestructiveMigration()` có thể xóa dữ liệu chưa sync khi nâng schema. Với outbox chứa thay đổi offline quan trọng, cần migration tests riêng, dùng `MigrationTestHelper` phù hợp và fixtures từ schema cũ. “Test double của data source đúng” không thay thế kiểm thử migration.

## 31. MockWebServer: test HTTP contract mà không ra Internet

`ScriptedFakeTransport` kiểm tra engine nhận `Ack`/`Retryable`/`Uncertain`. Nhưng có một lớp lỗi khác:

- Header `Idempotency-Key` bị quên;
- Request body bị sửa khi retry;
- Token account A bị gắn vào request B;
- 429 parse `Retry-After` sai đơn vị (giây vs milliseconds);
- Timeout socket được map sai thành “server chắc chưa nhận”;
- 401/409 bị map thành transient 5xx;
- JSON error body không tương thích.

**MockWebServer** là HTTP server test chạy cục bộ mà OkHttp client có thể gọi để kiểm tra request/response thực. Nó không phải public Internet và có thể lập trình response, lỗi kết nối hay tốc độ theo test.

### 31.1. Ví dụ với biến thể API `MockWebServer` phổ biến

```kotlin
// Ví dụ API MockWebServer bản dùng MockResponse.
// Khi dự án dùng OkHttp MockWebServer 5, kiểm tra
// package/API tương ứng vì một số constructor đổi.
val server = MockWebServer()
server.start()

try {
    server.enqueue(
        MockResponse()
            .setResponseCode(429)
            .addHeader("Retry-After", "3")
    )

    val baseUrl = server.url("/")

    // Dựng Retrofit/OkHttp client thật với baseUrl
    // là server.url("/"), không gọi production URL.
    // val api = buildApi(baseUrl)

    // Gửi request cần test, lấy recordedRequest:
    // val request = server.takeRequest()
    // assertEquals("/mutations", request.path)
    // assertEquals("...", request.getHeader("Idempotency-Key"))
} finally {
    server.shutdown()
}
```

**Đoạn trên là ví dụ HTTP fixture**, không phải một integration test hoàn chỉnh vì `buildApi` là adapter riêng dự án chưa được định nghĩa. Khi viết test thật, kiểm tra **body/headers/sequence/auth** và parsing kết quả của transport adapter. Với HTTPS/TLS cần cấu hình test certificate/MockWebServer phù hợp; đừng bỏ qua bảo mật certificate trong production chỉ để test dễ chạy.

### 31.2. Thông báo 429 có mốc tuyệt đối

Ví dụ server trả `Retry-After: 3`:

- Header tính theo **seconds**, không phải milliseconds.
- HTTP adapter chuyển thành `notBeforeMillis=clock.nowMillis()+3_000` (có xử lý overflow/clock).
- Unit test `SyncEngine` kiểm tra không gọi lại trước `notBeforeMillis`.
- Nếu server trả HTTP date, parse theo chuẩn và xử lý clock skew.
- Không giả định 429 tự nói request đã commit hoặc chưa; retry phải an toàn theo hợp đồng request/idempotency.

### 31.3. Kiểm tra hai tầng riêng

```text
HTTP adapter test:
  HTTP 429 Retry-After=3
    -> TransportOutcome.Retryable(
         notBeforeMillis = now + 3000
       )
  HTTP timeout uncertain
    -> TransportOutcome.Uncertain

SyncEngine unit test:
  Retryable(13000)
    -> fake source không cho gửi trước 13000
  Uncertain
    -> giữ row, không phát lại mù
```

Đây là **phân tách test** giúp thấy lỗi nằm ở parse HTTP hay ở retry policy, thay vì một bài test end-to-end dài và khó chẩn đoán.

## 32. WorkManager: test engine riêng, scheduling riêng

Không cần khởi tạo WorkManager thật trong **mọi** unit test của `SyncEngine`. Engine được kiểm tra như một component thuần Kotlin. Một lớp test khác phải kiểm tra:

- `Constraints(NetworkType.CONNECTED)` được áp đúng;
- `enqueueUniqueWork` có tên/`ExistingWorkPolicy` đúng scope;
- WorkManager có thể chạy Worker qua WorkerFactory/Hilt;
- WorkRequest retry/backoff tương thích mutation-level deadline;
- Worker bị stop/cancel không đánh dấu mutation ACK;
- Hết work nhưng vẫn còn `PENDING` chưa đến hạn thì **có đường tái schedule**;
- Android app background/Doze/quota có thể trì hoãn job.

### 32.1. WorkManager test driver

AndroidX cung cấp `androidx.work:work-testing`, `WorkManagerTestInitHelper` và `TestDriver` để chủ động đánh dấu constraints/initial delay trong integration tests. Thay vì bật/tắt Wi‑Fi thật trong CI, test có thể cho một WorkRequest có network constraint **được coi là thỏa** bằng TestDriver theo phiên bản thư viện.

```kotlin
// Khung ý tưởng của instrumentation test:
// 1. WorkManagerTestInitHelper.initializeTestWorkManager(
//        context, testConfiguration
//    )
// 2. Enqueue OneTimeWorkRequest<NotesSyncWorker>
// 3. val driver = WorkManagerTestInitHelper.getTestDriver(context)
// 4. driver?.setAllConstraintsMet(workRequest.id)
// 5. Query WorkInfo/result và Room outbox
//
// Cần cấu hình WorkerFactory để tạo NotesSyncWorker
// có dependency SyncEngine. WorkManager mặc định
// không tự inject constructor ba tham số.
```

**Không** coi `WorkInfo.State.SUCCEEDED` là mọi note đã ACK. Worker có thể kết thúc một pass trong khi outbox vẫn có row `PENDING` ở tương lai, `UNCERTAIN` cần đối soát hoặc `NEEDS_AUTH` cần user.

### 32.2. Test Worker không phải test hệ thống Android scheduling

WorkManager test driver chứng minh **hành vi khi constraints được thiết lập bởi harness**, không chứng minh OEM Doze, Android 16 runtime quotas, user force-stop hoặc process restart thực tế. Những phần đó cần test thiết bị/instrumentation với điều kiện kiểm soát, không fake là đã bảo đảm WorkManager sẽ chạy ngay.

### 32.3. WorkerFactory/Hilt là chỗ thay dependency

Một Worker thật có thể dùng `HiltWorker`/`AssistedInject` hoặc một `WorkerFactory` tùy app. Trong test, xây `SyncEngine` từ FakeClock, fake monitor, fake session, fake store, scripted transport và cho factory tạo Worker với engine đó. Không dùng `ServiceLocator.getInstance()` toàn cục không reset được giữa tests.


## 33. Tạo fake “giữa request” để tái hiện race A → B

Một trong những tình huống khó tái hiện nhất trên máy thật là user đổi account **đúng khi request đã gửi nhưng server chưa trả ACK**. Fake transport có thể chủ động chuyển phiên **bên trong lần `send`**.

### 33.1. Transport có hook để thay đổi trạng thái giữa hai bước

```kotlin
class HookedFakeTransport(
    private val beforeReply:
        suspend (token: String, QueuedMutation) -> Unit,
    private val reply: TransportOutcome
) : MutationTransport {

    val calls = mutableListOf<TransportCall>()

    override suspend fun send(
        token: String,
        mutation: QueuedMutation
    ): TransportOutcome {
        calls += TransportCall(
            token = token,
            accountId = mutation.accountId,
            noteId = mutation.noteId,
            mutationId = mutation.mutationId,
            sequence = mutation.sequence
        )
        beforeReply(token, mutation)
        return reply
    }
}
```

### 33.2. Test callback A vẫn được commit về account A

```kotlin
@Test
fun lateAckForAIsNotWrittenUnderB() = runTest {
    val store = InMemoryMutationStore()
    store.enqueue(mutation("A", "N01", 1L))
    store.enqueue(mutation("B", "N01", 1L))

    val sessions =
        FakeAccountSession(sessionA(generation = 7L))

    val transport = HookedFakeTransport(
        beforeReply = { token, row ->
            assertEquals("test-token-A", token)
            assertEquals("A", row.accountId)

            // User đổi sang B sau khi request A
            // đã bắt đầu gửi, trước khi ACK về.
            sessions.switchTo(
                sessionB(generation = 8L)
            )
        },
        reply = TransportOutcome.Ack("A-N01-1")
    )

    val engine = SyncEngine(
        clock = FakeClock(1_000L),
        network = FakeNetworkMonitor(true),
        session = sessions,
        store = store,
        transport = transport,
        newLeaseId = { "lease-A" }
    )

    assertEquals(
        SyncPassResult.ACKED,
        engine.runOne()
    )
    assertEquals(1, transport.calls.size)
    assertEquals("A", transport.calls[0].accountId)
    assertTrue(store.snapshot("A").isEmpty())
    assertEquals(1, store.snapshot("B").size)
}
```

**Giới hạn quan trọng:** Test này kiểm tra một **chính sách cho phép ghi ACK A sau switch** bởi request A đã có bằng chứng server commit. Sản phẩm khác có thể chọn dừng/đối soát các request cũ khi logout; không được coi kết quả A biến mất khỏi outbox là đúng nếu token đã bị revoke hoặc server reply không xác thực. **Không** cho callback A chạm record B.

### 33.3. Nếu switch xảy ra trước send

Cần test riêng bằng một fake session có hook ngay ở lần `snapshot()` thứ hai, để `SyncEngine` nhận generation mới và trả `STALE_SESSION` trước `transport.send`. Không thay đổi production code chỉ để cài `delay(100)` cho race; dùng seam/hook/barrier rõ và kết quả có thể lặp lại.

## 34. Contract tests: fake và real source phải tuân cùng bất biến

Một fake tốt có thể trả kết quả nhanh, nhưng vẫn là **một implementation khác**. Sau khi viết `InMemoryMutationStore`, phải hỏi: Room production có thực hiện cùng quy tắc không?

### 34.1. Bảng contract dùng chung

| Bất biến | Fake test | Room integration test |
| --- | --- | --- |
| Mutation ID duy nhất | `enqueue` từ chối trùng | Unique index/DAO insert từ chối trùng |
| Khóa owner/note/sequence duy nhất | Check trong fake | Composite PK/unique constraint |
| A và B cùng noteId độc lập | Fake snapshot theo account | SQL `WHERE accountId` |
| Chỉ claim PENDING đến hạn | `claimNext` lọc state/time | DAO query + conditional update |
| Claim không trùng | Mutex + lease | SQLite atomic update/transaction |
| ACK sai ID không xóa row | `markAck=false` | DAO rowsChanged/transaction rollback |
| Seq3 không vượt seq2 | `ackedThrough` | Queue head/ACK transaction |
| Offline không gửi | Fake monitor false | Worker/adapter constraints test |
| Flow cập nhật khi row đổi | Fake StateFlow emit | Room invalidation/Flow test |
| Process death giữ queue | Không thể khẳng định từ fake | File-backed DB/restart test |

Không chạy tất cả những assertions bằng **hai bộ logic sao chép** mà không liên hệ; nên đặt cùng bộ test contract cho interface khi có thể, rồi bổ sung các test **khác biệt đặc trưng của Room**.

### 34.2. Ví dụ lỗi fake cho qua nhưng Room sai

Giả sử fake `claimNext(A)` lọc `accountId=A`, trong khi Room DAO bị viết:

```sql
-- PHẢN VÍ DỤ thiếu account scope:
SELECT * FROM note_outbox
WHERE state='PENDING'
ORDER BY sequence
LIMIT 1;
```

Mọi unit test với fake vẫn xanh; chỉ test Room query thật mới phát hiện Worker A có thể lấy mutation B. Vì vậy **unit fake tests + DB contract tests** là hai lớp bổ trợ, không thay thế nhau.

## 35. Mức độ chính xác của fake: đơn giản nhưng không nói dối

### 35.1. Khi fake quá đơn giản

```kotlin
// PHẢN VÍ DỤ:
class FakeRepo : NotesRepository {
    override suspend fun saveNote(...) = Unit
    override fun observeNotes() = flowOf(emptyList())
}
```

Nếu test ViewModel mong list mới sau `saveNote`, fake này không mô phỏng hợp đồng `save → observe`. Bạn có thể vô tình “sửa” ViewModel để hiển thị list giả ngay trong UI thay vì dựa source of truth.

### 35.2. Khi fake quá phức tạp

Một fake data source dài hơn implementation Room, tự tạo SQL interpreter, scheduler, cache, retries và auth policy riêng là dấu hiệu **đang copy logic production**. Hai phiên bản có thể sai giống nhau và cùng pass test. Fake tốt:

- Chỉ mô phỏng **hợp đồng quan sát được** của dependency cần thiết.
- Cho test **đặt state ban đầu và chủ động gây lỗi**.
- Không có mạng/thời gian thực/thiết bị thật.
- Có failure khi test chưa lập trình kết quả.
- Độc lập giữa các test, có fixture riêng.
- Có invariant tối thiểu để không che lỗi nghiệp vụ.
- Được xác nhận bằng integration/contract tests của adapter thật.

### 35.3. Mỗi fake có phạm vi tin cậy rõ

| Double | Có thể chứng minh | Không thể chứng minh |
| --- | --- | --- |
| FakeClock | So sánh deadline/expiry/retry | OS clock, clock skew thật, reboot |
| TestCoroutineScheduler | Thứ tự coroutine và `delay` ảo | I/O thật, OS JobScheduler quotas |
| FakeNetworkMonitor | Logic khi online/offline flag đổi | DNS/TLS/server reachable |
| ScriptedFakeTransport | Engine map outcome và request count | HTTP headers/JSON parsing |
| FakeAccountSession | Auth gating, owner/generation | Keystore, OAuth refresh thực |
| InMemoryMutationStore | Invariant queue trong model fake | Room SQL/FK/transaction/migration |
| FakeSyncSummarySource | ViewModel map StateFlow đúng | Room Flow invalidation |
| MockWebServer | HTTP wire format/protocol adapter | Internet/offline/Doze OEM |
| Room in-memory | SQL/Room mapping/transaction trên Android | File durability qua process death |
| File-backed Room | Persistence/migration/reopen | Mọi crash race/đa process |
| WorkManagerTestDriver | Worker khi giả lập constraints/initial delay | System scheduling quota thực |

## 36. Chiến lược tổ chức mã test và dependency injection

Một cách bố trí khái niệm, **không phải thư mục thật đã kiểm tra của repository**:

```text
app/
  src/main/java/.../
    data/RoomMutationStore.kt
    network/RetrofitMutationTransport.kt
    session/SecureAccountSession.kt
    sync/SyncEngine.kt
    sync/TimeSource.kt
    sync/MutationStore.kt
    ui/SyncStatusViewModel.kt

  src/test/java/.../
    doubles/FakeClock.kt
    doubles/FakeNetworkMonitor.kt
    doubles/FakeAccountSession.kt
    doubles/InMemoryMutationStore.kt
    doubles/ScriptedFakeTransport.kt
    sync/SyncEngineUnitTest.kt
    ui/SyncStatusViewModelTest.kt

  src/androidTest/java/.../
    data/OutboxRoomIntegrationTest.kt
    ui/SyncStatusComposeTest.kt
    work/SyncWorkIntegrationTest.kt
```

### 36.1. Không ship test doubles vào bản phát hành

Những fake ở `src/test` không được đóng gói vào APK release. Nếu cả JVM tests và instrumentation tests cần dùng chung một fake, có thể tạo test fixture/source-set phù hợp với Gradle project; không buộc fake vào `src/main` chỉ để chia sẻ code. Một vài interface/contract tests có thể ở module test hỗ trợ, nhưng production không phụ thuộc vào test library.

### 36.2. Hilt replacement

Nếu app dùng Hilt:

- Production module cấp `SystemTimeSource`, `ConnectivityManager` adapter, `SecureAccountSession`, `RoomMutationStore` và `RetrofitMutationTransport`.
- Test module dùng `@TestInstallIn` hoặc `@UninstallModules`/`@BindValue` theo phạm vi và phiên bản Hilt tương ứng.
- Worker cần factory có thể tạo instance với fake engine.
- Tránh bind fake session singleton dùng chung toàn suite.
- UI instrumentation tests vẫn có thể inject fake repository mà không đòi server thật.

Không sao chép một singleton `GlobalFakeClock` rồi chỉnh `nowMillis` trong nhiều test song song — sẽ tạo race giữa tests.

## 37. Kiểm tra và xử lý lỗi của chính test double

Test double có thể **sai** giống production code. Những dấu hiệu cần kiểm tra:

1. **Dữ liệu rò giữa test:** một case nhận mutation còn từ case khác.
2. **Không có phản hồi nhưng giả ACK:** fake làm bài test pass dù production sẽ fail.
3. **Luôn có network:** test “offline” không thực sự ngăn transport.
4. **Không phản ánh session expiry:** fake token luôn valid bất kể `clock`.
5. **Không giữ account:** fake chỉ lưu `noteId`, khiến A/B trộn.
6. **Gửi sequence sai:** fake claim seq3 dù seq2 chưa ACK.
7. **Không hỗ trợ cancellation:** fake gọi `Thread.sleep`, test runner không hủy được.
8. **`StateFlow` luôn trả count0:** UI “Đã sync” trước khi đọc Room xong.
9. **Dùng thời gian thực dù tên là FakeClock:** gọi `System.currentTimeMillis()` ở một branch bị sót.
10. **Tự xử lý HTTP trong fake source:** fake lấn trách nhiệm, khó xác định lỗi.
11. **Spy ghi token raw vào output test/log CI:** nguy cơ lộ credential mẫu/thật.
12. **Expected result phụ thuộc thứ tự coroutine không kiểm soát:** flaky.
13. **Mock quá chặt chi tiết implementation:** refactor vô hại làm test fail mặc dù nghiệp vụ không đổi.
14. **Test không có negative cases:** fake không bao giờ gây 401/429/conflict/timeout.
15. **Không có contract tests:** Room/Retrofit thật dần khác fake.

### 37.1. Kiểm thử âm (*negative test*) của fake transport

`ScriptedFakeTransport(emptyList())` có chủ đích fail nếu `send` bị gọi. Dùng nó trong test “offline”, “session expired” và “no ready mutation” để phát hiện mọi request **không được phép**. Một fake trả `Ack` mặc định sẽ không phát hiện những bug đó.

### 37.2. Kiểm thử hành vi thay vì call count ở mọi nơi

Không cần verify `clock.nowMillis()` được gọi chính xác ba lần khi kỳ vọng nghiệp vụ chỉ là “không gửi trước deadline”. Test quá phụ thuộc số lần gọi nội bộ dễ vỡ khi refactor. **Call count có giá trị** nếu chính nó là invariant: không có request khi offline, chỉ một request trước retry deadline, không gửi B token cho A.

## 38. Ma trận nghiệm thu theo loại double và ca thực tế

| Mã | Boundary/fixture | Hành động | Assert chính |
| --- | --- | --- | --- |
| TD01 | FakeClock t=10000 | Advance 5000 | t=15000, không sleep |
| TD02 | FakeClock | Clock lùi 1000 | Policy biết xử lý jump/backwards |
| TD03 | FakeClock | Attempt retry t=12999/13000 | Chỉ gọi transport tại t≥13000 |
| TD04 | TestCoroutineScheduler | `delay(3000)` | runCurrent + advanceTimeBy đúng |
| TD05 | TestDispatcher | Hai coroutine cùng scheduler | Không thread/time flakiness |
| TD06 | FakeNetwork offline | `runOne` | Không transport, pending còn |
| TD07 | FakeNetwork online | `runOne` có item | Gửi đúng một lệnh |
| TD08 | Online nhưng transport timeout | `Uncertain` | Không tự ACK/replay |
| TD09 | Transport 429 | Retryable notBefore | Deadline chính xác |
| TD10 | Transport trả ACK sai ID | `markAck` từ chối | Không xóa mutation |
| TD11 | Transport 401 | NeedsAuthentication | Không retry vô hạn/token khác |
| TD12 | Transport 409 | Conflict | Giữ row để giải quyết |
| TD13 | FakeSession signed out | `runOne` | Không gửi, queue còn |
| TD14 | FakeSession expiry t=100000 | `runOne` | SESSION_EXPIRED |
| TD15 | FakeSession A→B trước claim | B active | Không gửi A bằng token B |
| TD16 | FakeSession A→B trong send | ACK A về muộn | Chỉ commit scope A |
| TD17 | FakeStore A/B cùng N01 | Claim A | Row B giữ nguyên |
| TD18 | FakeStore seq2 trước seq3 | Claim | Không claim seq3 trước ACK2 |
| TD19 | FakeStore N01 defer, N02 ready | Claim | N02 vẫn tiến |
| TD20 | FakeStore claim hai lần | Claim #2 | Không lấy row IN_FLIGHT |
| TD21 | FakeStore old lease | ACK old lease | Không xóa claim mới |
| TD22 | Coroutine cancel trong transport | Job cancel | IN_FLIGHT còn để recovery |
| TD23 | Fake Flow | Emit Pending→Uncertain | ViewModel hiển thị đúng |
| TD24 | Fake Flow A/B | Emit B sau A | Màn A không show B |
| TD25 | ViewModel WhileSubscribed | Không subscriber | Có Loading/subscribe đúng |
| TD26 | Compose UI | Uncertain=1 | Không hiện “Đã đồng bộ” |
| TD27 | Real Room in-memory | Note update + outbox fail | Room transaction rollback |
| TD28 | Real Room | SQL account scope | Không xóa/claim B |
| TD29 | Real Room | Concurrent claim | Chỉ một claim hợp lệ |
| TD30 | File-backed Room | Close/reopen | Mutation còn |
| TD31 | Room migration | v1→v2 | Pending/ids/revisions còn |
| TD32 | MockWebServer | HTTP 429 header | Parse seconds đúng |
| TD33 | MockWebServer | HTTP timeout ambiguous | Map Uncertain khi cần |
| TD34 | MockWebServer | Retry same mutation | Header/body/id không đổi |
| TD35 | WorkManager test driver | Network constraint | Worker chạy khi constraint met |
| TD36 | WorkManager | WorkRequest success nhưng outbox deferred | UI không báo synced sai |
| TD37 | System test | Process death khi send | Recovery/idempotency đúng |
| TD38 | System test | Doze/App Standby | WorkManager defer, không mất queue |
| TD39 | UI/Android | Font lớn/TalkBack | Sync state dễ hiểu |
| TD40 | CI | Test lặp ngẫu nhiên thứ tự | Không phụ thuộc shared fake |

**PASS** không phải chỉ “hàm test chạy”. Một bộ test đáng tin phải có **cả positive và negative cases**, dữ liệu account độc lập, clock được kiểm soát, nguồn dữ liệu không bị mất khi chưa ACK và phân biệt được lỗi adapter với lỗi business policy.

## 39. Bài thực hành: xây bộ fake và quyết định kết quả

### 39.1. Dữ kiện nền chung

Ứng dụng Notes Offline có hai account:

| Account | Note | Mutation | Seq | State ban đầu |
| --- | --- | --- | ---: | --- |
| A | N01 | `a-m-101 CREATE` | 1 | ACKed |
| A | N01 | `a-m-102 UPDATE` | 2 | PENDING |
| A | N01 | `a-m-103 DELETE` | 3 | PENDING |
| A | N02 | `a-m-104 UPDATE` | 1 | PENDING |
| B | N01 | `b-m-201 UPDATE` | 1 | PENDING |

Các giả định:

- `FakeClock.nowMillis() = 10_000`.
- `sessionA(generation=7, expiresAtMillis=100_000)` đang active ở các ca mặc định.
- Fake network lúc bắt đầu **online** trừ khi ca ghi khác.
- Fake source đã seed `lastAcked(A,N01)=1`, `lastAcked(A,N02)=0`, `lastAcked(B,N01)=0`.
- Mỗi mutationId/payload snapshot không đổi qua retry; server có idempotency contract cho các lệnh mà bài nói rõ **được phép retry**.
- `SyncEngine.runOne` chỉ xử lý **một mutation mỗi lần**; fake store chọn deterministic theo noteId, sau đó sequence.
- Mỗi ca **A–I độc lập**, bắt đầu từ dữ kiện gốc, không cộng dồn ACK, thay đổi clock, network hay session giữa các ca.
- Các thời điểm **đơn vị milliseconds**; các giá trị 10_000, 13_000, 100_000 là thời điểm trong **fake epoch** của bài, không phải thời gian wall clock thật.
- Với những ca có request đã gửi nhưng chưa biết ACK, cần phân biệt **local trạng thái** và **server side effect**.
- Bảng thực hành dùng các `mutationId` như `a-m-102`, `a-m-104`; khi dựng fixture bằng hàm `mutation()` ở phần 15, phải **truyền `mutationId` tường minh** thay vì dùng mặc định `A-N01-2`, để ACK trong `ScriptedFakeTransport` khớp đúng row.

### 39.2. Ca A — offline rồi online

```text
Clock=10000
FakeNetworkMonitor=false
Account=A generation7
Store A:N01 seq2, seq3 và A:N02 seq1 PENDING
Transport responses:
  [ACK("a-m-102")] chỉ để dành nếu có request.
Action:
  runOne() khi offline.
  network.setConnected(true).
  runOne() lần nữa.
```

**Hỏi:**

1. Lần chạy offline trả kết quả nào và có gọi transport không?
2. Khi online, fake store chọn mutation nào và tại sao?
3. Nếu ACK đúng mutation, seq3 của N01 có thể claim tiếp ở lượt sau không?
4. Nếu case không có network thật, đã chứng minh Wi‑Fi adapter hoạt động trên điện thoại chưa?

### 39.3. Ca B — 429 và retry deadline

```text
Clock=10000
Network=online
Account=A
Transport responses theo đúng thứ tự các lượt runOne:
  call1: A:N01 seq2 -> Retryable(notBeforeMillis=13000)
  call2: A:N02 seq1 -> ACK("a-m-104")
  call3: A:N01 seq2 -> ACK("a-m-102")
Steps:
  runOne() tại t=10000
  set/advance clock tới t=12999
  runOne()
  advance tới t=13000
  runOne()
```

**Hỏi:**

5. Có bao nhiêu request tới transport trước t=13000?
6. Lần t=12999, `runOne` có thể chọn A:N02 nếu đang ready không? Điều này có làm sai yêu cầu “chưa retry N01” không?
7. Sau t=13000, lệnh retry phải dùng những identifier/payload nào?
8. Nếu app dùng thêm WorkManager `Result.retry()`, vì sao vẫn cần tôn trọng `notBeforeMillis`?

### 39.4. Ca C — timeout chưa rõ

```text
Clock=10000
Network=online
Account=A
Transport call cho N01 seq2:
  request có thể đã đến server
  client không nhận ACK
  outcome=Uncertain
Transport call tiếp theo cho N02 seq1:
  outcome=ACK("a-m-104")
Action:
  runOne(), rồi runOne() lần nữa.
```

**Hỏi:**

9. Có được tự xóa a-m-102 khỏi Room không?
10. Lượt thứ hai có được gửi a-m-103 seq3 của N01 không?
11. Nếu N02 seq1 ready, lượt sau có thể xử lý N02 không?
12. Cần thêm hợp đồng/cơ chế gì để tiếp tục N01 an toàn?

### 39.5. Ca D — session hết hạn đúng ranh giới

```text
Clock=100000
Account=A expiresAtMillis=100000
Network=online
Store còn pending
Transport=ScriptedFakeTransport(emptyList())
Action: runOne()
```

**Hỏi:**

13. Kết quả `runOne` là gì?
14. Có được gọi transport với token A đã hết hạn không?
15. Có nên lấy token B đang active ở UI khác rồi gửi mutation A không?

### 39.6. Ca E — A → B giữa lúc request đang gửi

```text
Clock=10000
Session đầu: A/generation7/token-A
Transport cho A:N01 seq2:
  onSend: chuyển foreground Session sang
          B/generation8/token-B
  return: ACK("a-m-102") cho request A
Fake store còn B:N01 seq1 PENDING
Action: runOne()
```

**Hỏi:**

16. Request A phải mang token nào?
17. ACK có chứng cứ đúng A sẽ cập nhật row của account nào?
18. Có được xóa B:N01 vì cùng noteId=N01 không?
19. Nếu user logout A trước khi request bắt đầu, cần guard gì?

### 39.7. Ca F — Worker bị cancel trong `send`

```text
Clock=10000
Account=A
Fake transport treo tại CompletableDeferred.await().
Worker/test coroutine bị cancel.
Server có thể đã nhận bytes, chưa có ACK.
```

**Hỏi:**

20. `CancellationException` có được nuốt rồi trả SUCCESS không?
21. Local mutation a-m-102 phải được giữ ở trạng thái nào ngay sau cancel trong skeleton?
22. Lần sau muốn gửi lại cần thêm gì để tránh side effect lặp?

### 39.8. Ca G — fake store xanh nhưng Room SQL sai

```text
InMemoryMutationStore claim đúng A:N01.
Production Room DAO có bug:
SELECT * FROM note_outbox WHERE state='PENDING'
LIMIT 1;
Không có WHERE accountId.
Hai account A và B cùng noteId=N01.
```

**Hỏi:**

23. Tại sao unit test với fake vẫn xanh?
24. Test nào mới chứng minh implementation SQL đúng owner?
25. Nếu muốn chắc hơn về process death, cần test thêm loại database nào?

### 39.9. Ca H — ViewModel StateFlow và loading

```text
ViewModel màn A:
  initial=Loading
FakeSyncSummarySource phát:
  A pendingCount=2, uncertainCount=1
  B pendingCount=100, uncertainCount=0
ViewModel dùng stateIn(WhileSubscribed(5000)).
Test chỉ đọc vm.state.value, không tạo collector.
```

**Hỏi:**

26. Vì sao test có thể vẫn nhận Loading dù fake đã emit?
27. Cần làm gì để upstream được collect trong test?
28. UI A nên hiển thị trạng thái gì, có được báo “Đã đồng bộ” không?

### 39.10. Ca I — HTTP 429 được fake nhưng parser thật sai

```text
HTTP server trả:
  Status: 429
  Retry-After: 3
App adapter sai:
  notBeforeMillis = nowMillis + 3
Unit SyncEngine test:
  nhận Retryable(13000) và PASS.
```

**Hỏi:**

29. Vì sao unit test SyncEngine vẫn pass?
30. Loại test double/integration nào nên dùng để phát hiện bug đơn vị giây/millisecond?
31. Khi test adapter thành công, vì sao vẫn cần unit test SyncEngine?
32. Liệt kê tối thiểu tám tình huống nên có trong ma trận CI của ứng dụng.

## 40. Đáp án và tự đối chiếu

<details>
<summary>Xem lời giải chi tiết cho chín tình huống độc lập</summary>

**1.** `OFFLINE`; không gọi transport, mọi mutation pending còn nguyên.

**2.** Sau online, fake store ưu tiên A:N01 seq2 theo sort noteId và sequence, với `lastAcked(A,N01)=1`. N01 seq3 chưa eligible; N02 seq1 cũng ready nhưng đứng sau theo sort đã định.

**3.** Có. Sau ACK đúng `a-m-102`, head N01 tiến đến seq2; lượt tiếp theo có thể claim seq3 nếu không bị điều kiện khác chặn.

**4.** Chưa. Fake monitor chỉ kiểm tra core khi báo online/offline. Adapter `ConnectivityManager`, constraints và hành vi OS cần integration/device tests riêng.

**5.** Chỉ **một request cho N01 seq2** trước t=13000. Theo dữ kiện đã lập trình, `runOne` ở t=12999 xử lý A:N02 seq1, nên tổng số request của **toàn account** trước t=13000 là **hai**. Phải phân biệt số request theo mutationId với số request của cả account.

**6.** Có. A:N01 seq2 bị defer nhưng A:N02 seq1 độc lập vẫn ready, nên theo quy tắc queue, `runOne` có thể gửi N02. Điều này không vi phạm “không retry N01 trước deadline”.

**7.** Gửi lại **cùng `mutationId=a-m-102`, sequence=2, account A, note N01 và payload snapshot**. LeaseId local có thể mới nhưng identity nghiệp vụ của mutation không đổi. Server phải có hợp đồng replay/idempotency.

**8.** WorkManager backoff là scheduling của WorkRequest, còn `notBeforeMillis` là deadline của mutation. Worker được đánh thức sớm vẫn không được claim mutation trước `Retry-After`.

**9.** Không. Timeout không chứng minh server chưa hoặc đã commit; giữ a-m-102 ở trạng thái `UNCERTAIN`/reconciliation, không tự xóa.

**10.** Không. Seq3 cùng N01 phụ thuộc ACK seq2. Không gửi DELETE N01 khi UPDATE seq2 chưa được xác nhận.

**11.** Có thể. N02 seq1 là note độc lập, vẫn có thể claim nếu nguồn dữ liệu/ACL/network cho phép.

**12.** Cần idempotency key server chấp nhận replay cùng payload hoặc API tra kết quả mutation/revision để đối soát. Không suy từ HTTP timeout rằng request chắc chắn chưa tới.

**13.** `SESSION_EXPIRED` theo policy `clock.nowMillis() >= expiresAtMillis`.

**14.** Không. Transport fake emptyList có thể fail nếu bị gọi; test phải assert không có call và mutation còn pending.

**15.** Không. Token phải scoped A, không lấy foreground token B cho outbox A. Nếu không còn token A, chờ reauthentication hoặc chính sách multi-account hợp lệ.

**16.** Token **A** đã lấy khi request A bắt đầu, không lấy token B sau switch.

**17.** Chỉ account **A**: ACK xác thực cho `a-m-102` được ghi tới row A theo đúng mutation ID/lease. Một chính sách logout có thể chọn đối soát thay vì tự commit, nhưng tuyệt đối không ghi dưới B.

**18.** Không. `(A,N01)` và `(B,N01)` là các khóa khác nhau; B pending row vẫn còn.

**19.** Guard accountId+generation trước send, policy cancel/gate khi logout; nếu session thay sau check, request đã gửi có thể không rollback. Cần xác minh ACK và không gán sai owner.

**20.** Không. `CancellationException` phải propagate đúng coroutine lifecycle; không giả ACK hoặc `Result.success()` khi chưa có bằng chứng server.

**21.** Trong skeleton, row ở `IN_FLIGHT` với lease còn, vì cancellation ngắt `send`. Đây là trạng thái **chưa giải quyết**; không được báo “đã sync”.

**22.** Lease timeout/recovery và idempotency/reconciliation server. Không tự retry với mutation ID mới hoặc xóa row khi chưa biết server đã xử lý chưa.

**23.** Vì `InMemoryMutationStore` là code Kotlin khác với Room SQL; nó đã lọc account đúng nhưng không thực thi query production bị thiếu `WHERE`.

**24.** Room integration test với hai account trùng noteId, dùng DAO/query **thật**, assert chỉ A được claim và B không đổi. Có thể thêm test concurrent claim và transaction.

**25.** File-backed Room reopen, migration tests và process recreation/device tests để kiểm tra persistence ngoài memory.

**26.** `stateIn(WhileSubscribed)` chỉ collect upstream khi có subscriber; nếu test không có collector, `state.value` có thể vẫn là initial `Loading`.

**27.** Dùng `backgroundScope.launch(UnconfinedTestDispatcher(testScheduler)) { vm.state.collect() }` hoặc collector được quản lý đúng và điều khiển test scheduler qua `runCurrent/advanceUntilIdle`.

**28.** Hiển thị pending/uncertain đúng account A; không báo “Đã đồng bộ” khi `uncertainCount=1` dù account B có bao nhiêu pending.

**29.** Vì fake truyền thẳng `Retryable(13000)` vào engine, bỏ qua HTTP parser thật. Nó chỉ kiểm tra logic deadline, không phát hiện adapter tính `now+3` thay vì `now+3000`.

**30.** Dùng **MockWebServer** với response 429 `Retry-After: 3` và HTTP client thật để assert mapped deadline, đồng thời kiểm tra request ID/headers/body.

**31.** HTTP adapter có thể parse đúng nhưng engine vẫn có thể **retry trước deadline**, dùng ID mới hoặc xóa mutation khi timeout. Unit test engine bảo vệ các quy tắc này độc lập.

**32.** Ví dụ: offline no call, online ACK, wrong ACK, 429 deadline, uncertain timeout, 401 auth, 409 conflict, session expiry, account switch, stale lease, concurrent claim, cancellation, Room A/B SQL, Room reopen, MockWebServer header, WorkManager constraints, ViewModel WhileSubscribed, Compose UI uncertain.

</details>


## 41. Checklist triển khai test doubles cho Notes Offline

### 41.1. Thiết kế và tiêm dependency

- [ ] Đã xác định class/unit đang test và ranh giới dependency thực sự cần thay.
- [ ] Clock, network, session, transport, mutation store có interface nhỏ và contract rõ.
- [ ] Production logic nằm trong class thật, không bị sao chép sang fake.
- [ ] Test doubles chỉ dùng trong source set kiểm thử, không ship cùng app release.
- [ ] Constructor/Hilt injection cho phép thay dependencies mà không dùng singleton không reset được.
- [ ] Fake không dùng dữ liệu thật của user, token thật hoặc account identifier nhạy cảm.
- [ ] Fake có hành vi khi chưa lập trình response: fail rõ ràng, không auto-ACK.
- [ ] Mỗi test tạo fixture riêng, không phụ thuộc thứ tự chạy tests.

### 41.2. Đồng hồ, coroutine và retry

- [ ] `TimeSource` không lẫn với `TestCoroutineScheduler`.
- [ ] Không dùng `Thread.sleep` để đợi fake retry deadline.
- [ ] Nếu có `delay`, test dùng `runTest`/`TestDispatcher` cùng scheduler.
- [ ] Test kiểm tra timestamp trong milliseconds, không nhầm với HTTP seconds.
- [ ] Test đúng ranh giới `notBeforeMillis - 1` và `notBeforeMillis`.
- [ ] Có test wall clock jump/overflow khi nghiệp vụ dùng epoch time.
- [ ] Jitter/random/UUID đã được điều khiển khi cần deterministic.
- [ ] Retry không chạy sớm hơn `Retry-After`.
- [ ] Không stack WorkManager backoff và per-mutation retry một cách vô ý.
- [ ] Không giữ coroutine trong `GlobalScope` hoặc scope không có owner.

### 41.3. Mạng và transport

- [ ] `FakeNetworkMonitor` điều khiển online/offline, không bật Wi‑Fi thật trong unit tests.
- [ ] `ScriptedFakeTransport` có ACK/429/401/409/uncertain, không chỉ success.
- [ ] Transport calls được assert khi số lượng/owner/ID là invariant.
- [ ] Không coi network connected là API server reachable.
- [ ] Không coi timeout POST là chắc chắn server chưa xử lý.
- [ ] Có hợp đồng idempotency/reconciliation cho mutation replay.
- [ ] ACK sai mutationId không làm mất row.
- [ ] HTTP adapter được test riêng bằng MockWebServer với headers/body/parser thật.
- [ ] Test TLS/network thật nếu có, được chạy ở suite phù hợp, không làm flaky JVM tests.

### 41.4. Phiên và tài khoản

- [ ] `FakeAccountSession` có trạng thái signed-out, A, B và generation.
- [ ] Token hết hạn được xác định bằng fake clock ở boundary.
- [ ] Mutation A không dùng token B sau account switch.
- [ ] ACK A về muộn không cập nhật row B.
- [ ] Logout không tự xóa outbox chưa ACK nếu policy không yêu cầu.
- [ ] Fake không lưu token trong Compose state, InputData, logs/telemetry.
- [ ] Có test đổi account trước send và trong send.
- [ ] Production session/credential provider được test tích hợp riêng khi cần.

### 41.5. Nguồn dữ liệu và persistence

- [ ] `InMemoryMutationStore` có owner, sequence, mutationId và lease.
- [ ] Claim được bảo vệ khỏi duplicate/concurrency bằng critical section.
- [ ] Seq3 không vượt seq2 chưa ACK trong cùng note.
- [ ] N02 độc lập có thể tiến nếu N01 bị hoãn, khi business cho phép.
- [ ] Chỉ ACK đúng ID + lease mới xóa mutation.
- [ ] UNCERTAIN/NEEDS_AUTH/CONFLICT không tự mất.
- [ ] Có cơ chế recovery thực tế cho lease hết hạn, không giả đã có chỉ nhờ fake.
- [ ] Real Room SQL/DAO được kiểm tra bằng database in-memory.
- [ ] Real Room transaction note+outbox được kiểm tra rollback/commit.
- [ ] Room multi-account WHERE/FK/unique constraints được kiểm tra.
- [ ] File-backed Room và migration tests giữ outbox qua reopen/upgrade.
- [ ] Không dùng destructive migration cho dữ liệu offline quan trọng.

### 41.6. ViewModel, WorkManager và UI

- [ ] ViewModel StateFlow ban đầu là Loading/Unknown hợp lý.
- [ ] Với `WhileSubscribed`, test có subscriber khi assert upstream flow.
- [ ] `Dispatchers.Main` được thay đúng cách trong local JVM tests.
- [ ] Compose UI không báo “Đã đồng bộ” khi còn UNCERTAIN.
- [ ] WorkManager integration test có WorkerFactory/DI cấu hình đúng.
- [ ] WorkInfo SUCCEEDED không được dùng thay ACK của server.
- [ ] Có đường wake-up cho mutation hoãn sau khi một WorkRequest đã kết thúc.
- [ ] Cancellation giữa network call không nuốt `CancellationException`.
- [ ] Có test stop/process death/Doze/quota ở suite thiết bị phù hợp.
- [ ] UI test có font lớn, TalkBack, tài khoản A/B và trạng thái offline.

## 42. Bộ ba nguyên tắc đánh giá một test đáng tin

### 42.1. Có khả năng tái hiện

Một test phải cho biết:

- **Given:** clock, network, session, source rows, reply script.
- **When:** một action cụ thể, không có sleep mơ hồ.
- **Then:** trạng thái outbox/ACK, transport calls, token/account scope.

Nếu chỉ chạy lại đúng một lần trên máy tác giả mới pass, đó chưa phải deterministic unit test.

### 42.2. Có thể thất bại đúng chỗ

Một test nên fail khi production thay đổi sai invariant:

- Bỏ `WHERE accountId` → Room integration test fail.
- Retry trước deadline → FakeClock test fail.
- Dùng token B cho A → FakeSession/transport-call test fail.
- Xóa mutation khi timeout uncertain → FakeStore test fail.
- ViewModel báo synced khi còn uncertain → StateFlow/Compose test fail.
- Parse `Retry-After: 3` thành 3 ms → MockWebServer adapter test fail.

Nếu một bug có thật nằm trong code đang test nhưng mọi test vẫn pass vì fake tự trả thành công, phải cải thiện **contract hoặc assertion** chứ không tăng số lượng mocks vô nghĩa.

### 42.3. Đủ gần thực tế ở đúng tầng

Fake test nhanh giúp kiểm tra **chính sách nghiệp vụ**. Nhưng:

- HTTP wire format phải kiểm tra ở HTTP boundary.
- Room SQL phải kiểm tra bằng Room thật.
- WorkManager constraints/WorkerFactory phải kiểm tra qua work-testing.
- Process death/Doze/OS quota cần test hệ thống phù hợp.
- UI Compose phải kiểm tra state và semantics mà user nhìn thấy.

Không có một loại test đơn lẻ chứng minh toàn bộ hệ thống. **Chiến lược kiểm thử** là chọn đủ lớp để mỗi lớp kiểm chứng điều mà nó thực sự có quyền kết luận.

## 43. Tài liệu tham khảo chính thức và hướng dẫn tiếp tục

- [Android Developers — Use test doubles in Android](https://developer.android.com/training/testing/fundamentals/test-doubles): fake, stub, mock và cách thay dependency.
- [Android Developers — Testing strategies](https://developer.android.com/training/testing/fundamentals/strategies): chọn lớp test và mức độ tin cậy.
- [Android Developers — Recommendations for Android architecture](https://developer.android.com/topic/architecture/recommendations): unit tests cho data layer/ViewModel, ưu tiên fakes và integration/UI/performance tests.
- [Android Developers — Data layer](https://developer.android.com/topic/architecture/data-layer): fake external sources, MockWebServer và Room.
- [Android Developers — Testing Kotlin coroutines](https://developer.android.com/kotlin/coroutines/test): `runTest`, `TestDispatcher`, virtual time, Main dispatcher.
- [Android Developers — Testing Kotlin flows](https://developer.android.com/kotlin/flow/test): `StateFlow`, `WhileSubscribed`, collector và conflation.
- [Kotlin Coroutines — Test APIs](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/): các API thử nghiệm và scheduler.
- [Android Developers — Test and debug Room database](https://developer.android.com/training/data-storage/room/testing-db): Room in-memory, instrumentation, migration tests.
- [Android Developers — Room transactions](https://developer.android.com/training/data-storage/room/transactions): transaction boundary và consistency.
- [Android Developers — Testing database migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions): giữ dữ liệu khi nâng schema.
- [Android Developers — WorkManager testing](https://developer.android.com/develop/background-work/background-tasks/testing/persistent): test Worker/work scheduling.
- [AndroidX — work-testing package reference](https://developer.android.com/reference/androidx/work/testing/package-summary): `WorkManagerTestInitHelper`, `TestDriver` và các builder.
- [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager): persistent work, constraints, retry.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): nguồn dữ liệu local, queue và sync.
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel): UI state và lifecycle.
- [Android Developers — Test your Compose layout](https://developer.android.com/develop/ui/compose/testing): Compose test APIs và semantics.
- [Android Developers — Hilt testing](https://developer.android.com/training/dependency-injection/hilt-testing): thay module/dependency trong instrumented tests.
- [Square — MockWebServer](https://square.github.io/okhttp/): công cụ HTTP test thuộc OkHttp, kiểm tra API theo phiên bản dùng trong dự án.
- [Kotlin — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html): cancellation, cooperative suspending và exception handling.

**Ghi nhớ:** Muốn kiểm thử đồng bộ offline một cách tin cậy, hãy **giả thời gian, trạng thái mạng, phiên đăng nhập và nguồn dữ liệu** ở những ranh giới rõ ràng, nhưng giữ **logic xử lý thật** trong `SyncEngine`. `FakeClock` kiểm tra deadline mà không sleep; `TestCoroutineScheduler` điều khiển coroutine delay; `FakeNetworkMonitor` không gọi mạng thật; `ScriptedFakeTransport` kiểm tra phản hồi cụ thể; `FakeAccountSession` kiểm tra account/expiry/generation; `InMemoryMutationStore` bảo vệ sequence, lease và ACK. Sau đó dùng **Room thật, MockWebServer, WorkManager work-testing và thiết bị** để xác minh những hợp đồng fake không thể chứng minh. Một test xanh chỉ có giá trị khi nó có khả năng **thất bại trước đúng bug cần ngăn**.

