# Kiểm thử mã bất đồng bộ với clock và scheduler có thể điều khiển

## 1. Vì sao test bất đồng bộ thường thất thường?

Một ứng dụng di động không chạy mọi việc ngay khi người dùng bấm nút. Tải đơn hàng, tìm kiếm có debounce, đọc bộ nhớ offline, đợi mạng, yêu cầu quyền, tải ảnh và đồng bộ nền đều có thể tiếp tục sau khi màn hình thay đổi. Khi viết test kiểu “bấm Gửi, đợi 2 giây, rồi kiểm tra”, kết quả phụ thuộc tốc độ CPU, độ trễ CI, scheduler của runtime, mạng và trạng thái thiết bị.

Hãy xét ứng dụng giao nhận **Delivery**: nhân viên mở đơn `73`, lưu biên bản `proof-73` khi offline rồi yêu cầu đồng bộ bằng operation ID `op-73`. Lần gửi đầu thất bại, lần thứ hai timeout, lần thứ ba được backend xác nhận bằng biên nhận `BB-73`. Người dùng có thể rời màn hình hoặc bị hệ điều hành kết thúc tiến trình. Test tốt phải chứng minh **khi nào lần thử tiếp theo được phép chạy, retry giữ cùng operation ID, dữ liệu vẫn lưu bền vững và UI không báo “Đã gửi” trước ACK**.

Trong chương **Đồng thời và bất đồng bộ** của module **MOBILE_APPLICATION_DEVELOPMENT**, bài **“Kiểm thử mã bất đồng bộ với clock và scheduler có thể điều khiển”** giải thích kỹ thuật cho Android/Kotlin Coroutines và iOS/Swift Concurrency, đồng thời liên hệ đến SDK gốc, vòng đời app, quyền, lưu trữ offline, công việc nền và lựa chọn giải pháp đa nền tảng. Dữ kiện giao hàng trong bài là **giả định học tập**, không phải số liệu production.

**Sau bài, người học có thể:**

- Phân biệt **wall clock, monotonic clock, virtual test clock và scheduler**; không đánh đồng thời gian với thứ tự thực thi.
- Tách dependency để dùng `runTest`, `TestCoroutineScheduler`, `StandardTestDispatcher`, clock/sleeper giả và repository giả.
- Kiểm thử timeout, delay, retry/backoff, debounce/throttle, cancellation, race condition và luồng kết quả.
- Kiểm soát tác vụ trong vòng đời ViewModel/Activity/SwiftUI View, không gửi trùng khi màn hình tạo lại.
- Kiểm thử WorkManager/BGTaskScheduler qua **test harness riêng**, không nhầm thời gian ảo của unit test với lịch OS thật.
- Thiết kế ma trận test có assertion về **state, event, thời điểm, số lần gọi, dữ liệu và lỗi** mà không dùng sleep tùy tiện.

## 2. Bốn khái niệm cần tách: đồng hồ, lịch chạy, dispatcher và nguồn kết quả

| Thành phần | Điều nó quyết định | Không tự làm được |
| --- | --- | --- |
| **Wall clock** | “Hiện là 14:30”, timestamp, ngày hết hạn ghi vào DB | Không đo được khoảng chờ ổn định nếu đồng hồ bị chỉnh |
| **Monotonic clock** | Khoảng thời gian đã trôi qua, deadline tương đối | Không tự cung cấp lịch UTC/giờ địa phương |
| **Virtual/test clock** | Thời gian giả mà test chủ động tăng | Không kiểm soát mọi nguồn thời gian ngoài test |
| **Task scheduler** | Coroutine/task nào sẵn sàng được thực thi, khi nào xử lý hàng đợi | Không tự khiến server thật trả lời |
| **Dispatcher/executor** | Công việc được chạy trên thread/context nào và được enqueue thế nào | Không phải repository và không quyết định dữ liệu |
| **Fake dependency** | Kết quả API/DB/permission do test cung cấp | Không mô phỏng đầy đủ network/OS thật |

**Một scheduler có thể điều khiển cho phép chạy có trật tự các task đang chờ, không phải “tăng tốc mọi phần mềm trong máy”.** Ví dụ, tăng thời gian ảo của kotlinx.coroutines.test không làm `System.currentTimeMillis()` nhảy theo, không làm HTTP server trả lời, không buộc WorkManager vượt qua quota của Android và không làm app tự sống qua process death.

### 2.1. Hai câu hỏi kiểm thử độc lập

- **Lúc nào?** Debounce chỉ phát query khi yên lặng đủ 300 ms; lần retry thứ hai có delay 1 s theo chính sách.
- **Thứ tự nào?** Hai request chạy chồng; kết quả request B tới trước A; chỉ B được cập nhật màn hình hiện hành.

Ngay cả khi không có timer, concurrency vẫn có lỗi thứ tự. Vì vậy cần **điều khiển cả thời gian lẫn điểm hoàn thành của dependency**.

## 3. Mẫu thời gian: wall, monotonic và virtual

Một lỗi quen thuộc là dùng `System.currentTimeMillis()` cho cả thời điểm hiển thị và đo timeout. Wall clock có thể thay đổi khi user chỉnh giờ, đồng bộ NTP hoặc đổi vùng giờ; nếu dùng để so khoảng chờ tương đối thì kết quả sai.

| Nhu cầu | Nguồn nên xem xét | Cách test |
| --- | --- | --- |
| Hiển thị ngày tạo biên bản | Wall clock theo múi giờ/locale | Inject Clock/fake instant |
| Chờ 500 ms trước khi tìm kiếm | Timer/dispatcher có thể kiểm soát | Virtual time, `advanceTimeBy` |
| Deadline cục bộ khi app còn chạy | Monotonic time source | Fake elapsed time/time source |
| Hết hạn phiên trên backend | Thời điểm UTC, chính sách server và sai lệch đồng hồ | Fake timestamp, test quanh ranh giới |
| Đồng bộ sau khi có mạng | Job constraints + scheduler OS | Fake scheduling port và device test |
| Lần retry sau khởi động lại | Thời điểm persist + WorkManager/OS policy | Fake wall clock cho tính lịch; tích hợp worker riêng |

### 3.1. Ví dụ: hai trục thời gian khác nhau

Giả sử ở t=0, nhân viên bắt đầu tìm đơn, nhập lại query ở t=200 ms và app đặt debounce 300 ms. Đáp án mong muốn:

| Virtual time | Sự kiện | Điều được phép xảy ra |
| ---: | --- | --- |
| 0 ms | Gõ “don” | Bắt đầu cửa sổ debounce |
| 200 ms | Gõ “don 73” | Hủy timer cũ, bắt đầu lại |
| 499 ms | Chưa đủ 300 ms kể từ lần cuối | Không gửi tìm kiếm |
| 500 ms | Đủ 300 ms kể từ t=200 | Gửi đúng query “don 73” |
| 800 ms | Server trả kết quả cũ cho query trước, nếu từng gửi | Không ghi đè màn hiện tại |

Test nên có thể **dừng ở t=499, assert chưa gửi, rồi chuyển đến t=500, assert đã gửi** mà không đợi 500 ms ngoài đời thật.

## 4. Thiết kế “đường nối kiểm thử” ngay từ kiến trúc

Nếu code gọi trực tiếp mọi thứ từ singleton toàn cục, rất khó test ổn định. Cần nhận dependency qua constructor hoặc interface:

~~~mermaid
flowchart TD
    UI["Android Compose / SwiftUI View"] --> VM["ViewModel / State owner"]
    VM --> USE["Use case: fetch / retry / debounce"]
    USE --> CLOCK["Clock hoặc Sleeper được inject"]
    USE --> SCHED["Dispatcher / Scheduler được inject"]
    USE --> REPO["Repository / API / DB được inject"]
    REPO --> OUT["Outbox + Background work port"]
    OUT --> OS["WorkManager / BGTaskScheduler thực"]
    TEST["Unit test"] --> FC["Fake clock / TestScheduler"]
    TEST --> FR["Fake repo / API"]
    FC --> USE
    FR --> USE
~~~

| Dependency | Production | Unit test |
| --- | --- | --- |
| Thời điểm hiện tại | System wall clock | Fixed/mutable clock |
| Đợi 300 ms | Coroutine `delay` / Swift `Clock.sleep` | Virtual scheduler/manual sleeper |
| Dispatcher | Main/IO do app lựa chọn | TestDispatcher **cùng TestCoroutineScheduler** |
| API | Retrofit/Ktor/URLSession | Fake có thể hoàn tất theo lệnh |
| Persistence | Room/SQLite, app-private files | In-memory/fake + integration DB test riêng |
| Random/jitter | Random source được chỉ định | Seeded random/fake trả chuỗi cố định |
| Background queue | WorkManager/BGTaskScheduler | Fake scheduler port + test harness của nền tảng |

**Không nhất thiết abstraction hóa tất cả thứ nhỏ nhất.** Bắt đầu từ những điểm gây nondeterminism: thời gian, task scheduling, API và kết quả có thể đến trễ. Không test implementation detail như “đã gọi `delay` chính xác hai lần” nếu yêu cầu sản phẩm thực chất là “chưa retry trước deadline” và “cuối cùng không submit trùng”.

## 5. Kotlin Coroutines Test: các công cụ cốt lõi

Thư viện `kotlinx-coroutines-test` cung cấp:

- `runTest { ... }`: tạo test scope và môi trường thời gian ảo cho các coroutine dùng test dispatcher tương thích, đồng thời hỗ trợ phát hiện lỗi từ coroutine con.
- `TestCoroutineScheduler`: bộ lập lịch thời gian ảo, giữ queue của các coroutine/task thử nghiệm.
- `StandardTestDispatcher`: enqueue work lên test scheduler; công việc **không tự chạy ngay** chỉ vì `launch`.
- `UnconfinedTestDispatcher`: có thể khởi đầu coroutine con một cách eagerly, nhưng không đảm bảo thứ tự scheduling giống production; dùng có chủ đích.
- `runCurrent()`: chạy tác vụ đã sẵn sàng ở **virtual time hiện tại**.
- `advanceTimeBy(duration)`: tăng virtual time theo một khoảng và chạy những công việc đến trước mốc mới.
- `advanceUntilIdle()`: tiếp tục chạy các việc được scheduler quản lý cho đến khi không còn tác vụ hợp lệ trong queue.
- `backgroundScope`: nơi chạy các collection/loop lâu dài không nên làm bài test chờ vĩnh viễn; scope này sẽ được hủy khi test hoàn tất.

Khi dùng `advanceTimeBy(100)`, các task đúng **thời điểm mốc mới** có thể chưa được chạy cho đến khi gọi thêm `runCurrent()`. Cần hiểu khác biệt này khi assert đúng ranh giới 99/100 ms.

### 5.1. Ví dụ test delay không chờ đồng hồ thật

~~~kotlin
import kotlinx.coroutines.async
import kotlinx.coroutines.delay
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class DelayExampleTest {
    @Test
    fun completesAfterVirtualSecond() = runTest {
        val job = async(StandardTestDispatcher(testScheduler)) {
            delay(1_000)
            "ready"
        }

        runCurrent()              // Coroutine bắt đầu, chờ delay.
        assertFalse(job.isCompleted)

        advanceTimeBy(999)
        runCurrent()
        assertFalse(job.isCompleted)

        advanceTimeBy(1)
        runCurrent()              // Chạy task ở đúng mốc 1.000 ms.
        assertTrue(job.isCompleted)
        assertTrue(job.await() == "ready")
    }
}
~~~

Đây là **virtual 1 giây**, không phải cần chạy test một giây thời gian thật. Test chỉ kiểm chứng hành vi của coroutine đặt trên **cùng `testScheduler`**. Nếu code production tự tạo `newSingleThreadContext`, `Executors.newFixedThreadPool`, gọi `Thread.sleep` hoặc timer của thư viện khác, tăng `testScheduler.currentTime` không tự điều khiển chúng.

## 6. Hai thao tác then chốt: runCurrent và advanceTimeBy

### 6.1. Vì sao runCurrent sau launch?

Với `StandardTestDispatcher`, `launch { ... }` được **xếp hàng**. Nếu test assert ngay trước khi cho scheduler chạy, chưa chắc coroutine đã khởi động. Dùng `runCurrent()` để làm rõ thứ tự; đây là điều kiện có chủ ý, không phải “lỗi scheduler”.

~~~kotlin
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest

@Test
fun queuedTaskStartsWhenSchedulerRuns() = runTest {
    var started = false

    launch {
        started = true
    }

    // Ở StandardTestDispatcher, job có thể đang chờ.
    assert(!started)

    runCurrent()
    assert(started)
}
~~~

Đoạn code dựa trên `runTest` với standard scheduling theo môi trường test. Nếu dùng dispatcher khác, điều kiện “chưa chạy trước runCurrent” có thể thay đổi; đừng biến test thành giả định áp dụng cho mọi dispatcher.

### 6.2. advanceUntilIdle có thể che bước trung gian

Giả sử use case thử upload lần một, đợi 1 giây, thử lần hai, đợi 2 giây, thử lần ba. Nếu gọi `advanceUntilIdle()` ngay, test có thể đi thẳng đến kết quả cuối mà **không kiểm tra rằng lần hai đã không diễn ra trước 1 giây**. Chia test thành các mốc:

1. `runCurrent()` → lần một.
2. `advanceTimeBy(999); runCurrent()` → vẫn một lần.
3. `advanceTimeBy(1); runCurrent()` → lần hai.
4. `advanceTimeBy(1999); runCurrent()` → vẫn hai lần.
5. `advanceTimeBy(1); runCurrent()` → lần ba.

**Kiểm tra cả điều không xảy ra** là một lợi thế quan trọng của clock có thể điều khiển.

### 6.3. Cẩn trọng tác vụ lặp vô hạn

Một `while(true) { delay(1000); refresh() }` được launch trong test scope có thể khiến `advanceUntilIdle()` tiếp tục không kết thúc. Đặt tác vụ quan sát dài hạn vào `backgroundScope` hoặc thiết kế điểm dừng/cancellation rõ. Các coroutine thất bại còn sống sau test phải được xử lý; đừng bỏ qua warning vì “chỉ unit test”.

## 7. Dispatcher injection và vấn đề Dispatchers.Main

Trên Android, `viewModelScope` thường hoạt động trên Main dispatcher. Trong local unit test không có Android Looper, nếu code phụ thuộc trực tiếp `Dispatchers.Main`, test có thể lỗi hoặc không điều khiển đúng task.

Có hai chiến lược bổ sung:

1. **Inject dispatcher/executor** vào use case/repository và tạo chúng từ môi trường test.
2. Với code thật sự dùng `Dispatchers.Main` (ví dụ ViewModel), trong JUnit test có thể dùng rule thay Main bằng `TestDispatcher` trong suốt test, sau đó **reset**. Tránh test này ảnh hưởng test khác.

Một rule JUnit4 tham khảo:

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
    private val dispatcher: TestDispatcher = StandardTestDispatcher()
) : TestWatcher() {
    override fun starting(description: Description) {
        Dispatchers.setMain(dispatcher)
    }

    override fun finished(description: Description) {
        Dispatchers.resetMain()
    }
}
~~~

**Quan trọng:** nếu trong test tạo thêm các `TestDispatcher` khác, truyền **cùng `testScheduler`** hoặc đảm bảo chúng chia sẻ scheduler theo cách thiết lập Main. Nhiều scheduler độc lập dẫn đến một phần task không chạy khi gọi `advanceUntilIdle()` trên scheduler khác.

Ví dụ tạo dispatcher khi đã ở `runTest`:

~~~kotlin
@Test
fun useSharedScheduler() = runTest {
    val ui = StandardTestDispatcher(testScheduler)
    val io = StandardTestDispatcher(testScheduler)

    // Inject ui/io vào những component cần chúng.
    // runCurrent/advanceUntilIdle kiểm soát cả hai.
}
~~~

Khi dùng `MainDispatcherRule`, chú ý **thứ tự tạo ViewModel**: nếu ViewModel tạo coroutine trong constructor trước khi Main được thay, test không còn kiểm soát việc khởi tạo. Quy tắc tương tự áp dụng cho dependency được tạo ở field initializer của class test.

## 8. StandardTestDispatcher và UnconfinedTestDispatcher không giống nhau

| Công cụ | Hành vi chính | Khi nên dùng | Rủi ro |
| --- | --- | --- | --- |
| `StandardTestDispatcher` | Queue coroutine, test chủ động cho chạy | Kiểm tra thứ tự, intermediate state, race | Quên `runCurrent()` khiến tưởng chưa có event |
| `UnconfinedTestDispatcher` | Eager entry cho một số coroutine | Một số collection StateFlow/SharedFlow cần bắt đầu ngay | Dễ làm test pass chỉ vì thứ tự khác thực tế |
| `TestCoroutineScheduler` | Một dòng thời gian ảo chia sẻ | Đồng bộ các TestDispatcher | Không điều khiển timer/thread ngoài scheduler |
| Production Main/IO | Do runtime/OS lên lịch | Integration/device test | Kết quả phụ thuộc thực thi thật |

**Không “sửa” một test bị race bằng cách đổi tất cả dispatcher sang Unconfined**. Nếu bug nằm ở thứ tự xử lý event, bạn cần test rõ lịch chạy có thể khác nhau, không chọn lịch chạy thuận tiện nhất rồi bỏ qua các interleaving khác.

Một bộ test tốt thường dùng `StandardTestDispatcher` làm mặc định để chủ động tiến trình, bổ sung trường hợp `UnconfinedTestDispatcher` khi có lý do cụ thể và không dựa vào thứ tự ngầm.

## 9. Ví dụ hoàn chỉnh: kiểm thử retry/backoff bằng thời gian ảo

### 9.1. Hợp đồng nghiệp vụ

Ứng dụng gửi `op-73` tối đa ba lần với backoff: sau thất bại thứ nhất chờ **1.000 ms**, sau thất bại thứ hai chờ **2.000 ms**. Server giả trả kết quả thành công ở lần ba. Operation ID **không đổi** qua retry.

~~~kotlin
import kotlinx.coroutines.delay

interface UploadClient {
    suspend fun upload(operationId: String): Boolean
}

class RetryUploader(private val api: UploadClient) {
    suspend fun send(operationId: String): Boolean {
        repeat(3) { attempt ->
            if (api.upload(operationId)) return true

            if (attempt < 2) {
                val delayMillis = 1_000L shl attempt
                delay(delayMillis)
            }
        }
        return false
    }
}
~~~

Ví dụ sử dụng `delay` của coroutine, do vậy khi coroutine chạy trên test dispatcher với `testScheduler`, các delay có thể được tua bằng virtual time. Đây là **chính sách retry minh họa**: production thường phân biệt lỗi có thể thử lại/không thể thử lại, giới hạn tổng thời gian, jitter, quota/constraints và server idempotency.

### 9.2. Test các mốc thời gian và operation ID

~~~kotlin
import kotlinx.coroutines.async
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class RetryUploaderTest {
    @Test
    fun retriesAtExpectedVirtualTimes() = runTest {
        val seenIds = mutableListOf<String>()

        val api = object : UploadClient {
            override suspend fun upload(
                operationId: String
            ): Boolean {
                seenIds += operationId
                return seenIds.size == 3
            }
        }

        val task = async(StandardTestDispatcher(testScheduler)) {
            RetryUploader(api).send("op-73")
        }

        runCurrent()
        assertEquals(1, seenIds.size)

        advanceTimeBy(999)
        runCurrent()
        assertEquals(1, seenIds.size)

        advanceTimeBy(1)
        runCurrent()
        assertEquals(2, seenIds.size)

        advanceTimeBy(1_999)
        runCurrent()
        assertEquals(2, seenIds.size)

        advanceTimeBy(1)
        runCurrent()
        assertEquals(3, seenIds.size)
        assertTrue(task.await())

        assertEquals(
            listOf("op-73", "op-73", "op-73"),
            seenIds
        )
    }
}
~~~

Test này xác minh **độ trễ và số lần gọi**. Một integration test riêng phải kiểm tra backend thật hỗ trợ idempotency: nếu máy chủ đã xử lý `op-73` nhưng response mất, gửi lại ID này **không tạo thêm một biên bản**. Fake trả thành công ở lần ba không tự chứng minh backend production hoạt động đúng.

### 9.3. Jitter và nguồn ngẫu nhiên

Nếu production dùng exponential backoff kèm jitter:

- Không gọi `Random.Default` ẩn trong hàm cần test mà không kiểm soát.
- Inject một `RandomSource` hoặc seed cố định phù hợp; test giới hạn min/max và số lần retry thay vì luôn đòi một duration ngẫu nhiên cụ thể.
- Không thay đổi operation ID khi đổi jitter; đó là hai trách nhiệm độc lập.
- Giới hạn số lần, thời gian tối đa, cờ permanent failure; tránh storm retry khi server từ chối không thể phục hồi.

## 10. Timeout: đừng lẫn timeout của coroutine với đồng hồ thật

`withTimeout` và `withTimeoutOrNull` trong Kotlin Coroutines dựa vào cơ chế delay/context của coroutine. Khi chạy trong `runTest` trên test scheduler, có thể thử timeout bằng thời gian ảo.

~~~kotlin
import kotlinx.coroutines.delay
import kotlinx.coroutines.withTimeoutOrNull
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertNull
import org.junit.Test

class TimeoutTest {
    @Test
    fun requestThatNeverFinishesTimesOut() = runTest {
        val result = withTimeoutOrNull(500) {
            delay(1_000)
            "late-result"
        }

        assertNull(result)
    }
}
~~~

Test hoàn tất nhanh vì virtual time chạy, nhưng chỉ kiểm chứng phần code **dùng coroutine delay cùng scheduler**. Nếu dependency dùng `Thread.sleep(1000)`, blocking socket hay callback từ thư viện bên ngoài, `withTimeout` không biến blocking I/O thành cancelable. Các thao tác cần timeout **ở transport/backend layer** và cleanup đúng, ngoài timeout ở coroutine.

### 10.1. Cancellation không phải thất bại network thông thường

Khi timeout hoặc user rời màn hình:

- `CancellationException` nên được truyền theo cơ chế structured concurrency; **đừng catch rồi nuốt** để vòng retry tiếp tục.
- Dừng local work không có nghĩa server chưa xử lý request. Với thao tác ghi phải đối chiếu operation ID sau timeout.
- Cleanup tài nguyên trong `finally` hoặc cơ chế callback cancellation; không dùng `onDestroy` làm nơi duy nhất đóng tài nguyên.
- Không để một transaction DB quan trọng bị coi “đã commit” khi mới bắt đầu coroutine.

Một đoạn code sai thường gặp:

~~~kotlin
// SAI: bắt mọi Throwable rồi retry, có thể nuốt cancellation.
try {
    api.upload("op-73")
} catch (error: Throwable) {
    retryForever()
}
~~~

Đúng hơn là phân loại lỗi có thể retry, lỗi vĩnh viễn và `CancellationException`; retry phải bị giới hạn và có chính sách.

## 11. Flow, debounce và collection có thể điều khiển

Debounce là tình huống rất phù hợp với test scheduler. Giả sử query A được nhập ở t=0, query B ở t=200 ms; `debounce(300)` chỉ nên phát B ở t=500 ms.

~~~kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

@OptIn(FlowPreview::class, ExperimentalCoroutinesApi::class)
class DebounceTest {
    @Test
    fun onlyLastQueryEmitsAfterQuietPeriod() = runTest {
        val queries = MutableSharedFlow<String>()
        val seen = mutableListOf<String>()

        backgroundScope.launch {
            queries.debounce(300).collect { seen += it }
        }
        runCurrent() // Collector đang lắng nghe trước khi emit.

        queries.emit("don")
        runCurrent()

        advanceTimeBy(200)
        runCurrent()
        queries.emit("don 73")
        runCurrent()

        advanceTimeBy(299)
        runCurrent()
        assertTrue(seen.isEmpty())

        advanceTimeBy(1)
        runCurrent()
        assertEquals(listOf("don 73"), seen)
    }
}
~~~

Tại sao dùng `backgroundScope`? Collector của hot flow thường **không tự kết thúc**, vì thế test scope thông thường có thể chờ mãi. Khi `runTest` kết thúc, background scope được hủy.

**Một bug test hay gặp:** phát `MutableSharedFlow` trước khi collector thực sự subscribe rồi tưởng debounce đã lọc dữ liệu; mặc định SharedFlow có thể không replay item trước subscription. Test cần cho collector bắt đầu có kiểm soát hoặc dùng giả định replay/buffer được khai báo rõ.

### 11.1. StateFlow và vấn đề conflation

`StateFlow` chỉ giữ **state mới nhất**, không bảo đảm observer nhìn thấy từng giá trị trung gian khi producer phát quá nhanh và collector không được scheduled. Nếu nghiệp vụ cần kiểm tra chuỗi event Loading → Pending → Confirmed từng bước, hãy chủ động `runCurrent()`/điều khiển producer và collector, hoặc test reducer/event stream ở tầng thấp. Không kết luận StateFlow sai chỉ vì test đòi mọi giá trị trung gian trong một đợt dispatch duy nhất.

### 11.2. Throttle, sample và paging

- **Debounce:** chờ yên lặng; có thể bỏ input cũ.
- **Throttle/sample:** giới hạn tần suất, có chính sách chọn giá trị đầu/cuối tùy operator.
- **Paging/list diff:** có thể phát kết quả nhiều đợt; cần kiểm tra dữ liệu cuối và loading/error trạng thái riêng.

Không dùng chung một test `sleep(500)` cho cả ba. Mỗi operator có **hợp đồng thời gian và hành vi mất/giữ event** khác nhau.

## 12. Kiểm soát thứ tự hoàn thành để bắt race

Virtual time giúp tua delay, nhưng một bug có thể do **request A trả sau request B** dù cả hai không có delay cố định. Fake API nên cho test quyết định **request nào trả trước**.

~~~kotlin
import kotlinx.coroutines.CompletableDeferred

class ControlledOrderApi {
    val order73 = CompletableDeferred<String>()
    val order91 = CompletableDeferred<String>()

    suspend fun load(id: Int): String = when (id) {
        73 -> order73.await()
        91 -> order91.await()
        else -> error("Unexpected test order")
    }
}
~~~

Quy trình test:

1. Gọi ViewModel mở đơn 73; API 73 chờ.
2. Gọi ViewModel mở đơn 91; API 91 chờ.
3. `complete` request 91 và cho scheduler chạy; assert UI đang là 91.
4. `complete` request 73 sau và chạy tiếp; assert UI **vẫn là 91**.
5. Bắt buộc ViewModel kiểm tra **active order ID/request ID** hoặc hủy collection đúng vòng đời.

~~~mermaid
sequenceDiagram
    participant UI
    participant VM as ViewModel
    participant A as API 73
    participant B as API 91
    UI->>VM: Open(73)
    VM->>A: load(73)
    UI->>VM: Open(91)
    VM->>B: load(91)
    B-->>VM: result 91
    VM-->>UI: render 91
    A-->>VM: result 73 (late)
    Note over VM: Ignore stale result
    VM-->>UI: still 91
~~~

**Không nên chỉ test đúng thứ tự mong muốn của production**. Cần chủ động thử nhiều interleaving, kể cả A thất bại sau khi B thành công, cancellation xảy ra đúng lúc callback được gọi và server ACK đến lúc người dùng đã logout.

## 13. Cancellation, structured concurrency và lifecycle

### 13.1. Android

- Coroutine phục vụ **UI đang hiển thị** nên gắn với scope/lifecycle phù hợp (ví dụ ViewModel hoặc lifecycle-aware collection); không dùng `GlobalScope` cho mọi request.
- `viewModelScope` bị hủy khi ViewModel bị clear. Điều này không thể thay cho một **outbox đã commit** cần tiếp tục gửi khi UI biến mất.
- Khi Compose recomposition hoặc `LaunchedEffect(key)` đổi key, tác vụ trong effect cũ có thể bị hủy. Không đặt upload quan trọng chỉ trong một effect của màn hình.
- `repeatOnLifecycle`/`collectAsStateWithLifecycle` giúp collection chỉ hoạt động theo trạng thái phù hợp, nhưng **không tự bảo đảm producer hoặc backend ngừng/chạy đúng**.

### 13.2. Test cancellation bằng job và điểm chờ

~~~kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertTrue
import org.junit.Test

class CancellationTest {
    @Test
    fun canceledTaskDoesNotContinueAfterDelay() = runTest {
        var wrote = false

        val job = launch {
            delay(10_000)
            wrote = true
        }

        runCurrent()
        job.cancel()
        runCurrent()

        assertTrue(job.isCancelled)
        assertTrue(!wrote)
    }
}
~~~

Test này kiểm chứng logic đơn giản **sau một suspension point**. Nó không chứng minh mọi callback non-cancellable hoặc server request đã bị hủy. Với I/O từ API callback, wrapper cần hỗ trợ `invokeOnCancellation`, xử lý callback đến muộn và tránh resume continuation hai lần.

### 13.3. Bọc callback API bên ngoài

Khi chuyển SDK callback thành coroutine, không chỉ viết `suspendCoroutine` rồi quên user rời màn hình. Mẫu thiết kế:

~~~kotlin
// Minh họa cấu trúc, không phải SDK cụ thể.
// suspendCancellableCoroutine { continuation ->
//     val handle = sdk.start { result ->
//         // Complete continuation an toàn đúng một lần
//         // (tryResume / completeResume khi phù hợp).
//     }
//     continuation.invokeOnCancellation { handle.cancel() }
// }
~~~

Test cần mô phỏng callback **trước hủy, sau hủy, hai callback liên tiếp** và callback lỗi. `isActive` kiểm tra rồi `resume` riêng rẽ chưa chắc đủ cho mọi race giữa hai thread; dùng primitive hoàn thành continuation một lần theo API phiên bản thư viện.

## 14. Swift Concurrency: Clock, Task.sleep và Test Doubles

Swift Concurrency cũng có `Task`, cancellation và `async/await`. Nếu logic gọi `Task.sleep` trực tiếp ở khắp nơi, test không dễ kiểm soát thời gian. Với phiên bản Swift/OS hỗ trợ, `Clock`, `ContinuousClock` và `SuspendingClock` có thể được dùng theo ngữ nghĩa thời gian. Vì `Clock` có associated types, production có thể nhận **clock generic** hoặc dùng một abstraction hẹp cho việc sleep.

### 14.1. Abstraction hẹp, dễ inject

~~~swift
import Foundation

protocol DelayProvider: Sendable {
    func wait(for duration: Duration) async throws
}

struct SystemDelayProvider: DelayProvider {
    func wait(for duration: Duration) async throws {
        try await ContinuousClock().sleep(for: duration)
    }
}

struct RetryPolicy {
    let delayProvider: any DelayProvider

    func pauseBeforeSecondAttempt() async throws {
        try await delayProvider.wait(for: .seconds(1))
    }
}
~~~

Đoạn code minh họa API Swift Concurrency trên deployment target tương thích với `ContinuousClock`/`Duration`; dự án hỗ trợ iOS cũ cần kiểm tra availability và chiến lược thay thế. Giao thức hẹp giúp test quyết định **khi nào wait hoàn thành**, nhưng không tự đại diện mọi wall-clock timestamp.

### 14.2. ManualDelay cho bài test có điều khiển

Một fake có thể giữ các continuation rồi để test chủ động giải phóng. Ví dụ **rút gọn chỉ để minh họa cơ chế**, không phải scheduler production hoặc fake đầy đủ cho cancellation:

~~~swift
import Foundation

actor ManualDelay: DelayProvider {
    private var waiting: [CheckedContinuation<Void, Error>] = []
    private var waitObservers: [CheckedContinuation<Void, Never>] = []

    func wait(for duration: Duration) async throws {
        try await withCheckedThrowingContinuation { continuation in
            waiting.append(continuation)
            let observers = waitObservers
            waitObservers.removeAll()
            observers.forEach { $0.resume() }
        }
    }

    func awaitAtLeastOneWaiter() async {
        if !waiting.isEmpty { return }
        await withCheckedContinuation { continuation in
            waitObservers.append(continuation)
        }
    }

    func pendingCount() -> Int {
        waiting.count
    }

    func releaseAll() {
        let current = waiting
        waiting.removeAll()
        current.forEach { $0.resume(returning: ()) }
    }
}
~~~

Với fake này, **duration chưa được dùng để tính deadline**: nó chỉ tạo một **cổng điều khiển** giúp test hoàn thành các `wait` theo lệnh. Đây không phải full virtual scheduler. Test deadline 999/1000 ms phải dùng fake clock có queue và virtual time hoặc một thư viện test-clock phù hợp, không thể dùng `releaseAll` rồi tuyên bố đã kiểm tra thời lượng.

### 14.3. Cách test mà không race ở thời điểm đăng ký wait

~~~swift
import XCTest

final class RetryPolicyTests: XCTestCase {
    func testWaitIsControlledByFake() async throws {
        let delay = ManualDelay()
        let policy = RetryPolicy(delayProvider: delay)

        let task = Task {
            try await policy.pauseBeforeSecondAttempt()
            return true
        }

        await delay.awaitAtLeastOneWaiter()
        let pending = await delay.pendingCount()
        XCTAssertEqual(pending, 1)

        await delay.releaseAll()
        let completed = try await task.value
        XCTAssertTrue(completed)
    }
}
~~~

**Lưu ý quan trọng:** ví dụ trên kiểm soát **thời điểm tiếp tục** bằng một barrier thật, nhưng không thực hiện virtual countdown theo `duration`, cũng **chưa xử lý task cancellation**. Chỉ dùng trong test không hủy tác vụ và bảo đảm release như ví dụ. Để kiểm thử cancellation, phải mở rộng fake bằng cơ chế `withTaskCancellationHandler`/quản lý token, bảo đảm mỗi continuation được resume **đúng một lần**, kể cả khi hủy trước hoặc ngay lúc đăng ký. Nếu không, test hủy có thể treo; không coi fake rút gọn là bộ lập lịch dùng cho mọi tình huống.

### 14.4. Swift có TestClock mặc định không?

Đừng giả định một tên `TestClock` chung có sẵn trong mọi iOS SDK hoặc phiên bản Swift. Có thể:

- Dùng `Clock` generic và tự viết clock giả phù hợp với dự án.
- Dùng abstraction `DelayProvider`/`SchedulerPort` như trên với fake có tín hiệu điều khiển.
- Chọn thư viện kiểm thử clock bên thứ ba được bảo trì nếu cần, đánh giá version/license/dependency và không nhầm API thư viện với API Swift Standard Library.

**Cần kiểm tra toolchain, deployment target và conformance Sendable/actor isolation** khi dùng Swift mới. Một test chạy trên iOS simulator không chứng minh scheduler OS cho background work hoạt động đúng trên thiết bị thật.

## 15. Swift test cancellation và MainActor

### 15.1. Task cancellation là hợp tác

Khi gọi `task.cancel()`, Swift đánh dấu cancellation; không phải mọi hàm đang chạy tự dừng ngay. `Task.sleep` có thể ném `CancellationError`, nhưng callback API tự viết hoặc code CPU-bound phải có cách kiểm tra/hỗ trợ cancellation. Test cần chứng minh:

- Hủy khi đang sleep → không thực hiện bước ghi sau sleep.
- Hủy sau khi backend đã nhận request → không kết luận server đã hủy thao tác.
- Callback đến sau hủy → không cập nhật màn hình đã chuyển.
- Cleanup không resume continuation hai lần và không làm leak tài nguyên.

### 15.2. MainActor và state hiển thị

Một SwiftUI view model có thể được cô lập bằng `@MainActor`. Fake network/clock được inject nhưng **UI state vẫn cập nhật trên actor phù hợp**, không từ thread tùy ý.

~~~swift
import Foundation
import Combine

@MainActor
final class OrderScreenModel: ObservableObject {
    @Published private(set) var activeOrderId: Int?
    @Published private(set) var title = ""

    func openOrder(id: Int) {
        activeOrderId = id
        title = "Đang tải..."
    }

    func acceptResult(id: Int, title newTitle: String) {
        guard activeOrderId == id else { return }
        title = newTitle
    }
}
~~~

Test có thể gọi `await model.openOrder(id: 73)` theo isolation và cho kết quả `91` đến trước `73`; assert không bị stale response. Nếu một ID có thể có **nhiều lần tải** cùng màn hình, chỉ so ID vẫn chưa đủ: cần request generation/ID để bỏ response cũ của chính ID đó.

## 16. Swift: phân biệt ContinuousClock với wall clock và actor scheduling

- `ContinuousClock` thích hợp cho nhiều khoảng thời gian tương đối, không phải “UTC hiện tại”.
- Khi lưu timestamp nghiệp vụ, dùng `Date`/nguồn thời gian tường phù hợp và inject `TimeProvider` để thử thời điểm hết hạn, time zone/clock skew.
- Actor giúp bảo vệ state khỏi data race ở một số phạm vi; **không tự quyết định thứ tự message** khi nhiều Task chạy đồng thời.
- `Task.yield()` có thể nhường cơ hội scheduling, nhưng không phải một API để đảm bảo “task A chắc chắn đã hoàn tất”.
- `Task.sleep(for:)` dùng đồng hồ thật khi không inject clock; tránh trong unit test xác minh logic thời gian bằng delay thật.
- Khi cần chắc chắn fake API đã có waiter, dùng **expectation/barrier** do fake cung cấp; không sử dụng sleep ngẫu nhiên để đợi scheduling.

### 16.1. Hãy test ở những điểm chặn rõ

Ví dụ use case gửi request qua fake với hai cổng:

1. `await fake.waitForRequestCount(2)` để xác định cả A và B đã được gửi.
2. `await fake.complete(id: 91, result: success)`; assert màn 91.
3. `await fake.complete(id: 73, result: success)`; assert vẫn 91.

Cơ chế barrier khiến test không phụ thuộc việc actor/task nào được OS scheduling nhanh hơn. Tầng integration vẫn cần stress test nhiều lần trên thiết bị để bắt các interleaving mà fake không mô phỏng.

## 17. WorkManager: test scheduling riêng với coroutine unit test

Android WorkManager dùng database, executor, constraints và hệ thống job scheduler. `runTest` **không** thay thế bộ điều phối WorkManager. Tăng virtual clock 5 phút không buộc network trở nên available hoặc job của OS chạy trong tiến trình đã bị force-stop.

### 17.1. Tách hai trách nhiệm

| Phần | Test nhanh và deterministic | Test tích hợp |
| --- | --- | --- |
| Quyết định **có nên enqueue** | Fake `WorkEnqueuer` ghi request | Kiểm tra tên unique work/constraints |
| Nội dung worker `doWork` | Fake repository/API, controlled dispatcher | Worker test harness khi cần |
| Initial delay/constraints | Fake scheduling abstraction/`TestDriver` | WorkManager TestInitHelper/TestDriver |
| Android chạy lúc OS cho phép | Không thể chứng minh trong unit test | Instrumented/device với mạng, pin, nền |
| Force-stop/restart/process death | Không mô phỏng bởi virtual clock | End-to-end trên thiết bị/OS mục tiêu |

WorkManager cung cấp `androidx.work:work-testing` với `WorkManagerTestInitHelper` và `TestDriver`. Tùy phiên bản WorkManager, test có thể yêu cầu thủ công đánh dấu constraints/initial delay đã thỏa và quan sát state. Ví dụ quy trình:

~~~text
1. Khởi tạo WorkManager phiên bản test trong môi trường instrumented.
2. Inject WorkerFactory/fake repository/API cho job gửi outbox.
3. Enqueue unique work "outbox-sync" với network constraint.
4. Dùng TestDriver đánh dấu constraint/initial delay đã đạt
   theo đúng API của phiên bản WorkManager đang dùng.
5. Assert Worker xử lý item pending, giữ operationId và ghi ACK.
6. Enqueue lại với cùng unique name, kiểm tra policy và số request.
7. Dùng device test riêng để đánh giá OS/battery/network thực.
~~~

**Không nhầm `TestDriver` là trình giả lập toàn bộ JobScheduler/Doze/quota.** Nó kiểm soát điều kiện và việc chạy job trong môi trường test, không chứng minh thiết bị production sẽ chạy ngay khi người dùng rời màn hình.

### 17.2. Outbox worker có thể chạy lại

Giả sử worker đang đọc outbox khi app được mở lại:

- **Chống duplicate scheduling** ở WorkManager giúp giảm job trùng nhưng chưa đủ đảm bảo backend không xử lý trùng.
- Item `op-73` phải có trạng thái DB và idempotency key ổn định.
- Nếu server đã ACK nhưng client mất response, retry dùng lại `op-73`, server đối chiếu.
- Nếu item mới được thêm khi worker chuẩn bị kết thúc, repository/worker cần cơ chế drain và lên lịch thêm để không bỏ sót.
- Khi account đổi, worker không được vô ý dùng token account B để upload outbox account A.

Virtual time test logic retry **không thể thay thế** test database transaction hoặc tình huống process death giữa local commit và enqueue worker.

## 18. iOS background work: lịch OS không phải test clock của Swift

Trên iOS, `BGTaskScheduler` và background `URLSession` có hợp đồng riêng về thời điểm và điều kiện chạy. App có thể yêu cầu thực hiện công việc nhưng hệ điều hành có quyền trì hoãn, hủy hoặc từ chối theo chính sách, thời gian và khả năng thiết bị.

Một cấu trúc dễ test:

~~~text
SyncUseCase
 ├─ ClockPort           : giờ/deadline theo nghiệp vụ
 ├─ OutboxRepository    : pending/ACK/retry
 ├─ UploadClient        : network có idempotency
 └─ BackgroundPort      : request scheduling từ OS
        ├─ iOS adapter  : BGTaskScheduler / background URLSession
        └─ Fake port    : lưu yêu cầu; test chủ động trigger
~~~

Test **có thể kiểm soát**:

- Có yêu cầu schedule đúng loại công việc khi outbox còn pending.
- Worker handler dùng đúng account, request ID và giới hạn retry.
- Expiration/cancellation handler đánh dấu/cleanup đúng, không báo success giả.
- Server ACK được ghi trước khi UI chuyển Confirmed.
- Reopen app dựng lại state từ repository.

Test **không thể chứng minh chỉ bằng fake clock**: OS sẽ đánh thức app vào 02:00, background URLSession luôn upload được khi khóa máy, hoặc iOS sẽ cho chạy đúng sau 10 giây. Cần thử thiết bị thật và quy định rõ các giới hạn.

## 19. Những nguồn bất định không được virtual clock giải quyết

| Nguồn bất định | Vì sao time travel chưa đủ | Cách xử lý |
| --- | --- | --- |
| Thread pool thật | OS quyết định thứ tự thread | Fake executor/test dispatcher, test race riêng |
| Network thật | Latency, mất gói, DNS, TLS | Fake API/MockWebServer hoặc integration có kiểm soát |
| SQLite/Room transaction | Lock, I/O, disk full | DB integration test, fault injection |
| Permission dialog | OS/user điều khiển | Fake permission port + device UI test |
| Camera/BLE/location SDK | Callback/hardware riêng | SDK fake, test thiết bị |
| WorkManager/JobScheduler | Constraints, quota, battery | Work-testing/TestDriver + device |
| Swift actor scheduling | Task interleaving | Fake barriers/continuations |
| Wall clock/system timezone | Giờ có thể đổi | Inject wall time và test clock skew |
| Random jitter | Randomness | Seed/fake RandomSource |
| Process death | Mọi object RAM mất | Restart/device test và DB persistence |
| Server-side retry/idempotency | Backend không tuân test clock | Contract/integration test backend |

**Dấu hiệu test chưa deterministic:** test có `sleep` thật để chờ một event không biết khi nào đến, test thỉnh thoảng pass lại fail trên CI, test phụ thuộc thứ tự execution của thread pool hoặc chạy được chỉ trên máy lập trình viên.

## 20. Ma trận kiểm thử concurrency có điều khiển

Ma trận dựa trên ứng dụng Delivery giả định, dùng operation ID `op-73` và biên nhận `BB-73`. Mỗi case là **một tình huống độc lập** nếu không nói ngược lại.

| ID | Điều kiện và hành động | Assert quan trọng |
| --- | --- | --- |
| AS-01 | Delay 1.000 ms, thời gian ảo mới 999 ms | Task chưa hoàn tất |
| AS-02 | Tăng đến đúng 1.000 ms rồi `runCurrent` | Task hoàn tất, không cần sleep thật |
| AS-03 | Retry lần 1 lỗi, backoff 1 s | Không gọi lần 2 trước deadline |
| AS-04 | Lần 2 lỗi, backoff 2 s | Không gọi lần 3 sớm |
| AS-05 | Lần 3 ACK `BB-73` | Một domain operation, cùng `op-73` cả 3 lần |
| AS-06 | Timeout sau 500 ms ảo | Timeout state/cancellation đúng |
| AS-07 | Nhiệm vụ đã bị hủy khi đang delay | Không thực hiện bước sau delay |
| AS-08 | Callback đến sau cancel | Không cập nhật màn hình/không resume hai lần |
| AS-09 | Callback SDK bị gọi hai lần | Chỉ một lần hoàn thành continuation |
| AS-10 | Query A ở 0 ms, B ở 200 ms | Chỉ B phát khi tới 500 ms |
| AS-11 | Hot Flow chưa có collector | Test không giả định có replay |
| AS-12 | StateFlow phát Loading/Content rất nhanh | Assert state đích; nếu cần intermediate phải schedule rõ |
| AS-13 | Request đơn 73 trả sau đơn 91 | Màn 91 không bị dữ liệu 73 ghi đè |
| AS-14 | Request cùng đơn nhưng generation khác | Chỉ kết quả mới nhất được áp dụng |
| AS-15 | Chọn UnconfinedTestDispatcher | Test không dựa vào thứ tự eager như production |
| AS-16 | Tạo hai TestDispatcher cùng scheduler | `advanceUntilIdle` điều khiển được cả hai |
| AS-17 | Infinite collector trong backgroundScope | Test kết thúc/hủy đúng, không leak |
| AS-18 | Coroutine catch Throwable vô điều kiện | Test phát hiện cancellation bị nuốt |
| AS-19 | WorkManager cần network constraint | Chưa chạy trước khi test driver cho phép |
| AS-20 | Enqueue unique work hai lần | Policy đúng; backend vẫn idempotent |
| AS-21 | Process death sau DB commit | Outbox còn, không tạo `op-74` vì UI dựng lại |
| AS-22 | Worker timeout sau server đã nhận | Retry `op-73`, một biên nhận |
| AS-23 | Login B khi outbox A pending | Không dùng token B gửi dữ liệu A |
| AS-24 | iOS fake delay chưa có waiter | Test chờ barrier, không dùng sleep tùy ý |
| AS-25 | Swift Task.cancel() khi đang chờ | Fake xử lý cancellation, không treo continuation |
| AS-26 | Swift callback order 91 trước 73 | Chỉ update active Order 91 trên MainActor |
| AS-27 | System wall clock nhảy +1 giờ | Relative timeout không bị dịch sai |
| AS-28 | Mất mạng rồi mạng trở lại | Scheduler/worker theo chính sách, UI chờ ACK |
| AS-29 | Permission/camera callback đến muộn | Không điền dữ liệu vào màn đã đóng/đổi account |
| AS-30 | Thử device Doze/force-stop | Báo giới hạn OS riêng, không suy từ virtual time |

**Ghi thông tin test:** ngôn ngữ/toolchain (Kotlin/Swift), phiên bản coroutines/test/WorkManager, Android API hoặc iOS deployment target, dispatcher/clock, fake fixtures, OS/thiết bị, mạng, account và source of truth. Nếu test giả **chỉ** kiểm soát thời gian ảo, không được đánh dấu PASS cho job scheduling thật.

## 21. Bài thực hành: test retry, debounce và khôi phục outbox Delivery

### 21.1. Dữ kiện giả định

Ứng dụng **Delivery** dùng Android Kotlin/Jetpack Compose, iOS SwiftUI và API backend chung. Nhân viên A mở đơn **73**, nhập ghi chú và lưu biên bản `proof-73` vào DB/file riêng. Outbox chứa operation ID **`op-73`**; máy chủ hỗ trợ idempotency, trả biên nhận **`BB-73`**. Chưa có ACK thì UI chỉ được báo “Đã lưu, chờ đồng bộ”.

Nhóm đưa ra chính sách retry minh họa:

- Tối đa **3 lần upload** cho một operation.
- Sau thất bại lần 1 chờ **1.000 ms**; sau thất bại lần 2 chờ **2.000 ms**.
- Lần thứ ba thành công và trả ACK `BB-73`.
- Với tìm kiếm đơn, debounce là **300 ms**; user gõ A ở t=0 và B ở t=200 ms.
- Một test khác mở đơn **73**, sau đó mở **91**; kết quả 91 đến trước 73.
- Các nhánh test trên là **độc lập**, không giả định việc tìm kiếm xảy ra trong lúc upload hoặc user đổi account trừ khi test nêu cụ thể.
- Nếu thiết bị bị OS kết thúc process, outbox phải được dựng lại từ DB, không phụ thuộc coroutine còn sống.

### 21.2. Yêu cầu người học

1. Vẽ data-flow giữa UI → ViewModel → RetryUseCase → UploadClient → Repository/outbox và nơi inject clock/dispatcher.
2. Cài `RetryUploader` nhận fake `UploadClient`; test lần 1 ở t=0, lần 2 ở 1.000 ms, lần 3 ở 3.000 ms và giữ `op-73`.
3. Chứng minh **không có request sớm** ở 999 và 2.999 ms; sử dụng `runCurrent` đúng khi chạm ranh giới.
4. Viết test `Flow.debounce(300)`: chỉ B phát ở t=500; tránh emit trước subscriber.
5. Viết test request 73/91 dùng `CompletableDeferred` để ép response cũ đến muộn; ViewModel vẫn hiển thị đơn 91.
6. Test cancel giữa delay và callback SDK sau cancel; không để cancellation bị nuốt.
7. Viết `MainDispatcherRule` hoặc cơ chế injection thích hợp; chứng minh TestDispatchers cùng scheduler.
8. Trên Swift, tách `DelayProvider`/Clock khỏi use case; đưa ra **manual scheduler có deadline và cơ chế hủy an toàn**, không chỉ fake releaseAll đơn giản.
9. Test WorkManager bằng work-testing/TestDriver và fake worker/repo; nêu giới hạn so với JobScheduler/Doze thật.
10. Thiết kế iOS `BackgroundPort` fake và tình huống expiration/cancel; không tuyên bố OS luôn chạy theo virtual clock.
11. Kiểm tra process death, account A/B và server ACK; không tự tạo operation ID mới khi app dựng lại.
12. Chọn ít nhất **15 case** AS-01…AS-30, phân nhóm unit, integration, device và lập bảng kết quả/bằng chứng.

### 21.3. Hướng tự đối chiếu

| Câu hỏi | Một hướng giải đạt |
| --- | --- |
| Virtual time vs wall clock | Virtual chỉ điều khiển scheduler của test; wall time inject riêng |
| Retry mốc 1/2 | 1.000 và 3.000 ms, không chạy trước deadline |
| Operation ID | Mọi lần retry là `op-73`, ACK là `BB-73` |
| Debounce | A bị bỏ; B phát ở t=500 sau yên lặng 300 ms |
| Race | Kết quả 73 đến muộn bị bỏ; active screen vẫn là 91 |
| Dispatcher | Không tạo test scheduler rời rạc không kiểm soát |
| Cancellation | Đúng scope, không nuốt CancellationException; fake continuation hoàn thành/hủy một lần |
| Outbox | Commit bền vững trước UI Pending; worker đọc lại DB |
| WorkManager | TestDriver kiểm soát constraints trong test, không kiểm soát OS thật |
| iOS | Clock/sleeper giả + barrier; actor/MainActor đúng isolation |
| Device | Xác nhận process death/force-stop, không suy ra từ advanceTimeBy |
| QA | Assert time + call count + state + ID + không có duplicate |

**Đáp án tự kiểm tra quan trọng:** nếu gọi `advanceUntilIdle` ở đầu và chỉ assert “sau cùng có ACK”, bài làm **chưa chứng minh** không retry quá sớm. Nếu chỉ dùng `Thread.sleep` hoặc `Task.sleep` thật, bài làm **không chứng minh tính kiểm soát thời gian**.

## 22. Lỗi thường gặp khi viết test bất đồng bộ

| Lỗi | Hệ quả | Giải pháp |
| --- | --- | --- |
| `Thread.sleep(1000)` để chờ coroutine | Test chậm/flaky | TestCoroutineScheduler/clock fake |
| Dùng wall clock cho timeout tương đối | Sai khi giờ hệ thống đổi | Monotonic clock/virtual deadline |
| Có nhiều TestCoroutineScheduler độc lập | Chỉ tua một phần công việc | Dùng cùng scheduler |
| Không `runCurrent` sau launch Standard | Assert trước khi coroutine thực thi | Cho scheduler chạy rõ ràng |
| Gọi `advanceUntilIdle` rồi chỉ assert cuối | Bỏ sót retry sớm | Test từng ranh giới thời gian |
| Dùng Unconfined để “chữa” race | Thứ tự khác production | Kiểm soát interleaving bằng fake |
| Collector hot flow không bao giờ kết thúc | `runTest` bị treo | `backgroundScope`/cancel rõ |
| Emit trước SharedFlow subscriber | Mất event vì không có replay | Đảm bảo subscribe hoặc khai báo replay |
| Catch `Throwable` rồi retry | Nuốt cancellation | Phân loại lỗi, rethrow cancellation |
| Gọi API thật trong unit test virtual time | Virtual clock không điều khiển I/O | Fake dependency |
| Test server ACK bằng fake rồi tuyên bố idempotency thật | Hợp đồng backend chưa được kiểm chứng | Contract/integration test |
| Mọi callback đến một lần trong giả lập | Bỏ sót double callback/race | Test late/duplicate callback |
| Cho worker giữ ViewModel/Activity | Leak, mất job sau process death | Repository/outbox bền vững |
| Nghĩ WorkManager chạy theo `advanceTimeBy` | Nhầm OS scheduling | Work-testing/TestDriver và device |
| Dùng Swift `Task.yield` như barrier chắc chắn | Test tùy timing | Fake waiter/expectation có điều khiển |
| Fake `CheckedContinuation` không xử lý cancel | Test treo/leak continuation | Resume đúng một lần, cancellation-aware fake |
| Mỗi retry sinh operation ID mới | Server xử lý trùng | Idempotency key ổn định |
| Retry bằng token account hiện tại cho mọi item | Rò dữ liệu giữa tài khoản | Bind outbox với account và authorization |

## 23. Checklist nghiệm thu và câu hỏi tự kiểm tra

### Checklist kỹ thuật

- [ ] Logic phụ thuộc thời gian có nguồn clock/sleeper/dispatcher inject được.
- [ ] Phân biệt wall time, monotonic duration, scheduler virtual time và OS background scheduling.
- [ ] Kotlin test dùng `runTest`/`TestCoroutineScheduler`, các TestDispatcher liên quan chia sẻ scheduler.
- [ ] Test kiểm tra mốc ngay trước/sau deadline bằng `advanceTimeBy` và `runCurrent`.
- [ ] Có test timeout, retry, jitter/giới hạn, debounce, hot flow và cancellation.
- [ ] Không dùng sleep thật để đợi dữ liệu fake hoặc task đã được scheduled.
- [ ] Fake API có thể điều khiển thứ tự hoàn thành, kết quả đến muộn và callback trùng.
- [ ] ViewModel/lifecycle không gây side effect ghi dữ liệu mỗi lần render/onCreate.
- [ ] `backgroundScope`/scope cancellation được quản lý; test không leak coroutine.
- [ ] Swift Clock/DelayProvider fake có deadline, cơ chế báo waiter và cancellation khi cần.
- [ ] MainActor/actor isolation trong Swift được thử với kết quả async thay đổi thứ tự.
- [ ] WorkManager TestDriver chỉ dùng để kiểm tra worker/constraints trong test, không suy thành lịch OS.
- [ ] iOS background scheduling qua adapter/fake và device test với giới hạn hệ điều hành rõ.
- [ ] DB/file/outbox/operation ID sống qua process death; retry không tạo giao dịch mới.
- [ ] Không báo Confirmed trước ACK server; timeout có thể là trạng thái chưa biết.
- [ ] Account A/B, permission, offline và kết quả callback muộn có test riêng.
- [ ] Có unit, integration, OS/device test và bằng chứng về timing/state/event count.
- [ ] Test nhanh, chạy lặp ổn định trên CI và không giả định CPU/OS nhanh cố định.

### Câu hỏi tự kiểm tra

1. Vì sao `System.currentTimeMillis()` không là nguồn đáng tin để đo timeout tương đối?
2. `runTest` có làm `Thread.sleep` hoặc HTTP call thật chạy theo virtual time không?
3. Sau `advanceTimeBy(1000)`, vì sao vẫn thường cần `runCurrent()`?
4. Vì sao `advanceUntilIdle()` có thể khiến một test retry sai vẫn pass?
5. `StandardTestDispatcher` khác `UnconfinedTestDispatcher` ở điểm quan trọng nào?
6. Vì sao hot Flow collection nên dùng `backgroundScope` hoặc có hủy rõ?
7. Vì sao response của đơn 73 đến sau khi user mở 91 phải bị bỏ?
8. Swift `ManualDelay.releaseAll()` có chứng minh đúng deadline 1.000 ms và cancellation không?
9. `WorkManagerTestInitHelper`/`TestDriver` có giả lập toàn bộ Doze và quota Android không?
10. Nếu server đã nhận `op-73` nhưng client timeout, vì sao retry cùng ID?
11. Vì sao fake scheduler cho BGTaskScheduler không chứng minh iOS sẽ đánh thức app đúng giờ?
12. Test sau process death có thể dựa vào ViewModel trước đó để assert outbox không?

**Đáp án định hướng:** (1) wall clock có thể nhảy; (2) không, chỉ phần dùng test scheduler tương thích; (3) task ở đúng ranh giới có thể đang queued; (4) vì bỏ qua mốc trung gian; (5) queue có thể điều khiển so với eager execution ở một số trường hợp; (6) hot collection có thể không kết thúc; (7) stale response sai màn; (8) không, cần fake deadline/cancellation-aware; (9) không; (10) idempotency chống xử lý trùng; (11) OS quyết định lịch; (12) không, cần DB/file/outbox bền vững.

### Tài liệu tham khảo kỹ thuật

- Kotlin — [kotlinx.coroutines.test](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/): `runTest`, `TestCoroutineScheduler`, `StandardTestDispatcher`, `advanceTimeBy` và `runCurrent`.
- Android — [Test your WorkManager workers](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing): `work-testing`, test initialization và `TestDriver` theo phiên bản thư viện.
- Android — [Coroutines best practices](https://developer.android.com/kotlin/coroutines/coroutines-best-practices): dispatcher injection, lifecycle và công việc có cấu trúc.
- Apple — [Clock protocol](https://developer.apple.com/documentation/swift/clock), [ContinuousClock](https://developer.apple.com/documentation/swift/continuousclock) và [Task cancellation](https://developer.apple.com/documentation/swift/task): semantics thời gian và hủy công việc trong Swift Concurrency.
- Apple — [BGTaskScheduler](https://developer.apple.com/documentation/backgroundtasks/bgtaskscheduler): lịch nền do OS quản lý và những giới hạn cần test riêng.

**Kết luận:** kiểm thử mã bất đồng bộ bằng **clock và scheduler có thể điều khiển** là cách chuyển những điều kiện “đợi một lúc xem có xảy ra không” thành các hợp đồng chính xác: **trước deadline chưa chạy, tới deadline mới chạy, kết quả cũ không ghi đè kết quả mới, cancellation không làm tác vụ rò rỉ và retry không tạo giao dịch trùng**. Tuy nhiên, virtual time chỉ kiểm soát một phần của hệ thống. Sự tin cậy của ứng dụng Android/iOS còn cần test lưu trữ offline, authorization, background scheduling và behavior OS thật ở những ranh giới mà test scheduler không thể thay thế.

