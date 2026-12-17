# Kiểm tra thứ tự hoàn thành bằng dispatcher và thời gian giả

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao **thứ tự khởi chạy coroutine**, **thứ tự bắt đầu chạy** và **thứ tự hoàn thành** có thể khác nhau.
2. Dùng **`runTest`**, **`StandardTestDispatcher`** và **`TestCoroutineScheduler`** để chạy thử nghiệm có kiểm soát bằng thời gian ảo.
3. Phân biệt tác dụng của **`runCurrent()`**, **`advanceTimeBy()`** và **`advanceUntilIdle()`**, đặc biệt tại mốc thời gian đúng bằng hạn `delay`.
4. Kiểm tra có cơ sở các tình huống **`launch`**, **`async`/`await`**, hủy tác vụ, và biến đổi `Flow` có `debounce`.
5. Đưa dispatcher vào lớp Repository hoặc ViewModel để kiểm thử logic ứng dụng Android bằng **Kotlin, Jetpack Compose, Room** mà không chờ thời gian thực.
6. Nhận diện giới hạn của thời gian ảo: nó không tự thay thế mạng, SQLite, đồng hồ hệ thống hay bộ lập lịch **WorkManager**.

## 1. Bài toán: hai coroutine bắt đầu trước chưa chắc kết thúc trước

Trong ứng dụng sổ tay Android, một thao tác có thể cần tải danh sách ghi chú và một thao tác khác kiểm tra các thay đổi chờ đồng bộ. Cả hai được thực hiện bất đồng bộ. Nếu viết:

```kotlin
scope.launch {
    delay(300)
    println("A hoàn thành")
}

scope.launch {
    delay(100)
    println("B hoàn thành")
}
```

thì ta không nên kết luận rằng **A hoàn thành trước vì A được `launch` trước**. Khi các coroutine được chạy và các độ trễ bắt đầu được tính cùng một mốc, B sẽ hoàn thành sớm hơn A.

Cần tách ba ý:

| Khái niệm | Ý nghĩa | Điều có thể quan sát |
| --- | --- | --- |
| **Thứ tự tạo/khởi chạy** | Lệnh `launch` hoặc `async` được gọi theo thứ tự trong chương trình. | A được khai báo trước B. |
| **Thứ tự thực thi ban đầu** | Dispatcher quyết định khi nào các coroutine được thực sự chạy. | Với `StandardTestDispatcher`, hai coroutine thường được đưa vào hàng đợi đến khi scheduler chạy. |
| **Thứ tự hoàn thành** | Coroutine chạy xong sau các lần tạm dừng, tiếp tục, chờ I/O hoặc bị hủy. | B có thể hoàn thành trước A. |

Trên thiết bị thật, thứ tự còn chịu ảnh hưởng của dispatcher, tải CPU, hệ điều hành, mạng và hành vi của các hàm tạm dừng. **Không nên dùng `Thread.sleep()` để đoán hoặc ép một thứ tự trong unit test**: test sẽ chậm và dễ thất bại ngẫu nhiên.

Với logic thuần coroutine, ta dùng **`kotlinx-coroutines-test`** để kiểm soát hàng đợi thực thi và thời gian giả (*virtual time*), rồi kiểm tra danh sách sự kiện theo từng thời điểm.

## 2. Dispatcher, scheduler và thời gian ảo khác nhau thế nào?

**`CoroutineDispatcher`** quy định coroutine được điều phối để thực thi trong ngữ cảnh nào. Với ứng dụng Android:

- **`Dispatchers.Main`** phù hợp cho tương tác với trạng thái giao diện trên luồng chính.
- **`Dispatchers.IO`** thường dùng cho I/O chặn luồng, ví dụ thao tác tệp hoặc API đồng bộ.
- **`Dispatchers.Default`** thường dùng cho tính toán CPU.
- **`TestDispatcher`** được thiết kế cho unit test coroutine, cho phép scheduler thử nghiệm kiểm soát lịch chạy.

**`TestCoroutineScheduler`** giữ **đồng hồ ảo** và hàng đợi các tác vụ đã lên lịch. Khi coroutine dùng `delay(100)` trên test dispatcher chia sẻ scheduler đó, nó chờ đến mốc **100 mili giây ảo**. Không cần đợi 100 mili giây ngoài đời.

### Các thành phần quan trọng

| Thành phần | Vai trò trong test | Điều không nên hiểu nhầm |
| --- | --- | --- |
| `runTest { ... }` | Tạo `TestScope` và quản lý thực thi/test completion theo cơ chế kiểm thử. | Không tự biến mọi tác vụ ngoài coroutine test thành ảo. |
| `StandardTestDispatcher` | Đưa tác vụ vào hàng đợi của `TestCoroutineScheduler`; phù hợp điều khiển từng bước. | Gọi `launch` không có nghĩa coroutine đã chạy ngay. |
| `UnconfinedTestDispatcher` | Bắt đầu các coroutine mới một cách chủ động trong một số tình huống kiểm thử. | Không bảo đảm thứ tự tiếp tục sau mọi điểm tạm dừng; không mô phỏng đầy đủ scheduler sản xuất. |
| `TestCoroutineScheduler` | Lưu mốc thời gian ảo và lịch thực thi. | Không phải đồng hồ ngày giờ thực hay trình lập lịch CPU của Android. |
| `runCurrent()` | Chạy các tác vụ đang chờ tại **thời điểm ảo hiện tại**. | Không tự nhảy tới những delay trong tương lai. |
| `advanceTimeBy(n)` | Tiến đồng hồ ảo thêm `n` mili giây và xử lý các tác vụ nằm **trước mốc đích**. | Với API hiện đại, tác vụ **đúng tại mốc đích** cần `runCurrent()` để thực thi ngay. |
| `advanceUntilIdle()` | Tiến thời gian và chạy các tác vụ cho tới khi scheduler không còn việc chờ thuộc phạm vi xử lý. | Có thể chạy mãi nếu liên tục lên lịch công việc mới mà không có điểm kết thúc. |

Sơ đồ ý tưởng:

```mermaid
flowchart LR
    T["runTest / TestScope"] --> D["StandardTestDispatcher"]
    D --> S["TestCoroutineScheduler"]
    S --> Q["Hàng đợi tại t=0, t=100, t=300..."]
    A["runCurrent"] --> S
    B["advanceTimeBy"] --> S
    C["advanceUntilIdle"] --> S
```

Các dispatcher cần kiểm soát chung trong **một** test nên cùng sử dụng **một `TestCoroutineScheduler`**. Một dispatcher thật như `Dispatchers.IO` không chịu sự điều khiển của scheduler đó.

## 3. Chuẩn bị unit test coroutine trong module Android

Ví dụ dùng **JUnit 4** trong thư mục `app/src/test/java/...` hoặc `app/src/test/kotlin/...` của dự án Android.

Trong `app/build.gradle.kts`, bổ sung dependency test tương ứng với phiên bản Kotlin/coroutines của dự án. Ví dụ cú pháp:

```kotlin
dependencies {
    testImplementation("junit:junit:4.13.2")

    // 1.10.2 chỉ là phiên bản ví dụ.
    // Chọn phiên bản kotlinx-coroutines-test tương thích,
    // tốt nhất đồng bộ với kotlinx-coroutines-core trong dự án.
    testImplementation("org.jetbrains.kotlinx:kotlinx-coroutines-test:1.10.2")
}
```

Nếu dự án đang dùng **Gradle version catalog**, nên tham chiếu alias dependency đã khai báo thay vì tạo nguồn phiên bản thứ hai. Không nhất thiết thêm phụ thuộc test coroutine vào `implementation` của bản ứng dụng.

Ví dụ nhập những API cần dùng:

```kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.TestCoroutineScheduler
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test
```

Một số API thuộc `kotlinx.coroutines.test` được đánh dấu thử nghiệm trong các phiên bản thư viện; ví dụ dưới dùng `@OptIn(ExperimentalCoroutinesApi::class)`. Không dùng `runBlockingTest` hoặc `TestCoroutineDispatcher` trong bài: đây là API cũ và không nên làm nền tảng cho test mới.

## 4. Kiểm tra thứ tự hoàn thành từng mốc thời gian

Đây là ví dụ trung tâm của bài. Hai coroutine được tạo theo thứ tự **A rồi B**, cùng bắt đầu tại `t = 0` trên `StandardTestDispatcher`, nhưng có độ trễ khác nhau.

```kotlin
@OptIn(ExperimentalCoroutinesApi::class)
class CompletionOrderTest {

    @Test
    fun shorterDelayCompletesFirst() = runTest {
        val events = mutableListOf<String>()

        launch {
            events += "A:start"
            delay(300)
            events += "A:end"
        }

        launch {
            events += "B:start"
            delay(100)
            events += "B:end"
        }

        // StandardTestDispatcher đưa các launch vào hàng đợi.
        assertEquals(emptyList<String>(), events)
        assertEquals(0L, testScheduler.currentTime)

        // Chạy các công việc được lên lịch tại t=0.
        runCurrent()
        assertEquals(listOf("A:start", "B:start"), events)

        // Đưa đồng hồ tới t=100; tác vụ đúng t=100 còn chờ.
        advanceTimeBy(100)
        assertEquals(100L, testScheduler.currentTime)
        assertEquals(listOf("A:start", "B:start"), events)

        // Cho tác vụ tại t=100 chạy: B kết thúc.
        runCurrent()
        assertEquals(
            listOf("A:start", "B:start", "B:end"),
            events
        )

        // Đưa đồng hồ tới t=300; A chưa chạy phần tiếp tục.
        advanceTimeBy(200)
        assertEquals(300L, testScheduler.currentTime)
        assertEquals(
            listOf("A:start", "B:start", "B:end"),
            events
        )

        runCurrent()
        assertEquals(
            listOf("A:start", "B:start", "B:end", "A:end"),
            events
        )
    }
}
```

### Phân tích theo dòng thời gian

| Thao tác | Đồng hồ ảo | Danh sách sự kiện sau thao tác |
| --- | ---: | --- |
| Tạo `launch(A)` và `launch(B)` | 0 ms | `[]` |
| `runCurrent()` | 0 ms | `[A:start, B:start]` |
| `advanceTimeBy(100)` | 100 ms | `[A:start, B:start]` |
| `runCurrent()` | 100 ms | `[A:start, B:start, B:end]` |
| `advanceTimeBy(200)` | 300 ms | `[A:start, B:start, B:end]` |
| `runCurrent()` | 300 ms | `[A:start, B:start, B:end, A:end]` |

```text
Thời gian ảo (ms)
0                      100                          300
|-----------------------|----------------------------|
A: start --------------- delay(300) ---------------- end
B: start --------------- end
```

Dù A được viết trước B, **B hoàn thành trước A** vì cả hai bắt đầu tại cùng mốc và B chờ ít hơn. Không có `Thread.sleep` trong test này: mỗi lần tiến đồng hồ ảo hoàn tất theo điều khiển của test scheduler.

### Vì sao cần `runCurrent()` sau `advanceTimeBy()`?

Trong API test coroutine hiện đại, `advanceTimeBy(100)` tiến từ `t=0` đến `t=100` và chạy các công việc có lịch nằm **trước** mốc 100. Công việc được hẹn **chính xác tại t=100** chưa chạy cho tới khi gọi `runCurrent()` hoặc một thao tác tiến scheduler phù hợp khác.

Điều này dễ khiến test thất bại khi người viết mong đợi:

```kotlin
advanceTimeBy(100)
// Sai kỳ vọng nếu cho rằng continuation đúng t=100 đã chạy:
// assertEquals(..., events)
```

Hãy kiểm tra mốc thời gian và sự kiện theo cùng một quy tắc; đừng “sửa” test bằng cách `advanceTimeBy(101)` chỉ để vượt biên một mili giây nếu điều cần thử là **đúng t=100**.

## 5. `advanceUntilIdle()`: kiểm tra kết quả cuối cùng

Nếu bài kiểm tra chỉ cần **thứ tự hoàn thành cuối cùng** mà không cần kiểm tra từng mốc, dùng `advanceUntilIdle()`:

```kotlin
@OptIn(ExperimentalCoroutinesApi::class)
class FinalOrderTest {

    @Test
    fun finalOrderIsBThenA() = runTest {
        val finished = mutableListOf<String>()

        launch {
            delay(300)
            finished += "A"
        }
        launch {
            delay(100)
            finished += "B"
        }

        advanceUntilIdle()

        assertEquals(listOf("B", "A"), finished)
        assertEquals(300L, testScheduler.currentTime)
    }
}
```

`advanceUntilIdle()` chạy những công việc được lên lịch và tiến đồng hồ đến khi không còn việc cần xử lý. Trong ví dụ, thời gian ảo đi đến `300 ms`, nhưng test không cần chờ 300 ms thực tế.

**Khi chọn cách nào?**

- Dùng **`runCurrent()`** để quan sát trạng thái ở thời điểm hiện tại trước khi delay hoàn thành.
- Dùng **`advanceTimeBy()` kết hợp `runCurrent()`** để kiểm tra giới hạn thời gian như “chưa hoàn thành tại 99 ms, hoàn thành tại 100 ms”.
- Dùng **`advanceUntilIdle()`** khi quan tâm kết quả cuối cùng và biết các tác vụ có thể kết thúc.

**Cảnh báo:** nếu một coroutine liên tục `while (true) { delay(100) }` và được scheduler xem là công việc cần hoàn tất, `advanceUntilIdle()` có thể không đến trạng thái rỗng. Với công việc nền tồn tại trong suốt thời gian test, xem mục `backgroundScope` dưới đây.

## 6. `async`, `await` và thứ tự kết quả

`async` tạo một `Deferred<T>`. Gọi `await()` sẽ chờ kết quả hoặc nhận lỗi của tác vụ. **Thứ tự hoàn thành và thứ tự lấy kết quả là hai khái niệm khác nhau**.

```kotlin
@OptIn(ExperimentalCoroutinesApi::class)
class AsyncOrderTest {

    @Test
    fun completionOrderDiffersFromResultOrder() = runTest {
        val completionEvents = mutableListOf<String>()

        val slow = async {
            delay(300)
            completionEvents += "slow completed"
            "slow result"
        }

        val fast = async {
            delay(100)
            completionEvents += "fast completed"
            "fast result"
        }

        advanceUntilIdle()

        assertEquals(
            listOf("fast completed", "slow completed"),
            completionEvents
        )

        // awaitAll giữ thứ tự danh sách Deferred được truyền vào.
        val results = awaitAll(slow, fast)

        assertEquals(listOf("slow result", "fast result"), results)
    }
}
```

`completionEvents` ghi thời điểm từng coroutine hoàn thành. Còn `awaitAll(slow, fast)` trả danh sách kết quả theo **thứ tự đối số**, chứ không tự sắp xếp theo thời điểm tác vụ hoàn thành.

Trong sổ tay, giả sử hai request độc lập trả kết quả tại những thời điểm khác nhau. UI nên được cập nhật theo **quy tắc dữ liệu của ứng dụng**, không phụ thuộc ngẫu nhiên vào request nào về trước. Nếu dữ liệu phải theo đúng thứ tự đã yêu cầu, hãy gắn ID hoặc thứ tự rõ ràng vào kết quả.

## 7. StandardTestDispatcher và UnconfinedTestDispatcher

Hai dispatcher kiểm thử đều có thể dùng **cùng một TestCoroutineScheduler**, nhưng khác cách bắt đầu thực thi.

### 7.1. StandardTestDispatcher: điều khiển rõ từng bước

```kotlin
@Test
fun standardDispatcherQueuesLaunch() = runTest {
    val events = mutableListOf<String>()
    val dispatcher = StandardTestDispatcher(testScheduler)

    launch(dispatcher) { events += "started" }

    assertEquals(emptyList<String>(), events)
    runCurrent()
    assertEquals(listOf("started"), events)
}
```

Ở đây `launch` đưa coroutine vào hàng đợi. Điều này rất hữu ích khi muốn xác nhận **chưa có gì chạy trước khi test ra lệnh**.

### 7.2. UnconfinedTestDispatcher: bắt đầu chủ động, nhưng đừng đoán thứ tự sau suspend

```kotlin
import kotlinx.coroutines.test.UnconfinedTestDispatcher

@OptIn(ExperimentalCoroutinesApi::class)
@Test
fun unconfinedTestDispatcherStartsEagerly() = runTest {
    val events = mutableListOf<String>()
    val dispatcher = UnconfinedTestDispatcher(testScheduler)

    launch(dispatcher) {
        events += "started"
        delay(100)
        events += "finished"
    }

    // Phần trước điểm tạm dừng có thể chạy ngay tại launch.
    assertEquals(listOf("started"), events)

    advanceTimeBy(100)
    runCurrent()
    assertEquals(listOf("started", "finished"), events)
}
```

`UnconfinedTestDispatcher` hữu ích với một số test cần collector hoặc coroutine mới bắt đầu ngay, nhưng **không đưa ra bảo đảm tổng quát về thứ tự tiếp tục chạy sau các lần suspend**. Khi bài toán trọng tâm là thứ tự xử lý, ưu tiên `StandardTestDispatcher` và điều khiển scheduler tường minh.

Không trộn hai dispatcher tùy tiện chỉ để làm test “xanh”; hãy lựa chọn theo tính chất cần kiểm chứng.

## 8. Nhiều dispatcher phải chia sẻ cùng TestCoroutineScheduler

Khi lớp cần kiểm thử tự tạo coroutine trên dispatcher riêng, bạn phải bảo đảm dispatcher đó dùng **cùng đồng hồ ảo** của test:

```kotlin
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.withContext

class NotesGateway(
    private val ioDispatcher: CoroutineDispatcher
) {
    suspend fun loadTitles(): List<String> = withContext(ioDispatcher) {
        delay(200) // Giả lập thời gian phục vụ cho unit test.
        listOf("Room", "Compose")
    }
}
```

Trong test:

```kotlin
import org.junit.Assert.assertNull

@OptIn(ExperimentalCoroutinesApi::class)
@Test
fun gatewayCompletesAtVirtual200ms() = runTest {
    val fakeIoDispatcher = StandardTestDispatcher(testScheduler)
    val gateway = NotesGateway(fakeIoDispatcher)

    var titles: List<String>? = null

    val job = launch {
        titles = gateway.loadTitles()
    }

    runCurrent()             // Bắt đầu coroutine và lên lịch delay(200).
    assertNull(titles)

    advanceTimeBy(199)
    assertNull(titles)

    advanceTimeBy(1)
    runCurrent()

    assertEquals(listOf("Room", "Compose"), titles)
    job.join()
}
```

Ở đây coroutine của test và `NotesGateway` dùng dispatcher có cùng `testScheduler`. Vì vậy `advanceTimeBy()` kiểm soát cả `delay(200)` ở tầng gateway.

Nếu `NotesGateway` hardcode `Dispatchers.IO`, `runTest` **không thể tự điều khiển thời gian và lịch thực thi trên IO dispatcher thật**. Việc tiêm `CoroutineDispatcher` hoặc một `CoroutineContext` phù hợp giúp test nhanh và dễ tái hiện hơn.

### Lỗi: tạo nhiều scheduler độc lập

```kotlin
// Dễ sai khi nằm trong runTest và không có quy ước chia sẻ:
val separateDispatcher = StandardTestDispatcher()

// Nên dùng scheduler của TestScope hiện tại:
val sharedDispatcher = StandardTestDispatcher(testScheduler)
```

Khi không có scheduler được cung cấp, `StandardTestDispatcher()` có thể tạo scheduler riêng (trừ khi môi trường đang dùng một scheduler chung được đăng ký qua Main test dispatcher). Nếu test tiến một scheduler nhưng coroutine lại nằm trên scheduler khác, bạn sẽ thấy tác vụ không hoàn tất ở mốc dự kiến.

**Quy tắc thực hành:** với một test có nhiều dispatcher, xác định scheduler gốc và truyền nó cho tất cả test dispatcher liên quan.

## 9. Kiểm thử coroutine của ViewModel dùng Dispatchers.Main

Trong ứng dụng Android, `viewModelScope` sử dụng Main dispatcher. **Local JVM unit test** thường không có Android main Looper thực, nên phải thay `Dispatchers.Main` bằng test dispatcher trong phạm vi test.

Ví dụ `MainDispatcherRule` theo JUnit 4:

```kotlin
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
```

Sử dụng:

```kotlin
import org.junit.Rule

@OptIn(ExperimentalCoroutinesApi::class)
class NotesViewModelTest {

    @get:Rule
    val mainDispatcherRule = MainDispatcherRule()

    @Test
    fun screenStateUsesTestMainDispatcher() = runTest {
        // Tạo ViewModel sau khi rule đã thay Dispatchers.Main.
        // Truyền fake repository và các dispatcher test cần thiết.
        // runCurrent(), advanceTimeBy(), advanceUntilIdle()
        // sẽ điều khiển những coroutine dùng chung scheduler.
    }
}
```

Khi `Dispatchers.Main` đã được thay bằng `TestDispatcher`, các test dispatcher được tạo đúng cách có thể kế thừa scheduler đó; `runTest` cũng có thể sử dụng chung scheduler. Dù vậy, truyền rõ `testScheduler` vào dispatcher phụ trong từng test vẫn giúp đọc và kiểm tra dễ hơn.

**Giới hạn:** `MainDispatcherRule` ở đây chỉ là ví dụ cấu hình dispatcher. Nó không tự thay thế Repository, mạng, Room hay làm cho mọi thao tác trên ViewModel hoàn toàn điều khiển bằng thời gian ảo. Phải cô lập dependency và xác định nơi nào đang thực sự sử dụng dispatcher test.

### Những chi tiết dễ gây test không ổn định

- Tạo ViewModel **trước** khi thay `Dispatchers.Main` có thể khiến nó đã giữ môi trường dispatcher không phù hợp.
- Quên `Dispatchers.resetMain()` có thể làm test khác bị ảnh hưởng.
- Tạo nhiều `TestCoroutineScheduler` có thể khiến `runCurrent()` chỉ kích hoạt một phần tác vụ.
- Gọi `Thread.sleep()` làm chậm test và không điều khiển task đã được lên lịch theo thời gian ảo.

## 10. Kiểm tra debounce trên Flow bằng thời gian giả

Ứng dụng ghi chú có thể chỉ tìm kiếm khi người dùng tạm dừng nhập, chẳng hạn **300 ms** sau ký tự cuối. Coroutine test có thể kiểm tra đúng hành vi đó mà không phải đợi bằng đồng hồ thật.

```kotlin
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.drop

@OptIn(ExperimentalCoroutinesApi::class, FlowPreview::class)
@Test
fun searchDebounceEmitsOnlyLatestQuery() = runTest {
    val query = MutableStateFlow("")
    val received = mutableListOf<String>()

    // Bộ thu được hủy tự động khi runTest kết thúc.
    backgroundScope.launch {
        query.drop(1)
            .debounce(300)
            .collect { received += it }
    }

    runCurrent()                  // Bắt đầu collector tại t=0.

    query.value = "R"
    runCurrent()                  // Lên lịch phát "R" ở t=300.

    advanceTimeBy(100)
    query.value = "Room"
    runCurrent()                  // Thay "R"; phát "Room" ở t=400.

    advanceTimeBy(299)           // t=399.
    assertEquals(emptyList<String>(), received)

    advanceTimeBy(1)             // t=400, continuation ở biên còn chờ.
    runCurrent()

    assertEquals(listOf("Room"), received)
}
```

Dòng thời gian:

```text
t = 0 ms   nhập "R"
t = 100    nhập "Room" → thời gian debounce được tính lại
t = 300    không phát "R" (đã có giá trị mới)
t = 399    chưa phát "Room"
t = 400    phát "Room"
```

Ví dụ sử dụng `MutableStateFlow`, `drop(1)` để bỏ giá trị khởi tạo và `debounce(300)` để chỉ giữ lần nhập gần nhất khi chưa đủ thời gian tạm dừng.

### Vì sao dùng backgroundScope?

Một Flow như `StateFlow` có thể phát dữ liệu **vô hạn** và collector `collect` có thể không tự kết thúc. Nếu đặt collector trong `launch` con bình thường của `runTest` rồi để nó chạy mãi, test có thể chờ coroutine con hoàn tất.

**`backgroundScope`** dành cho các công việc nền được tạo trong test mà không cần hoàn tất; các công việc này được hủy khi test kết thúc. Tác vụ nền vẫn dùng scheduler của test, nên có thể điều khiển bằng `runCurrent()` và `advanceTimeBy()`.

## 11. Kiểm tra việc hủy tác vụ cũ

Trong màn hình tìm kiếm, khi người dùng nhập từ khóa mới, kết quả từ truy vấn cũ có thể không còn phù hợp. Ngoài việc dùng `collectLatest` hoặc các toán tử Flow thích hợp, ta cần hiểu rằng **cancellation** có thể thay đổi thứ tự sự kiện.

Ví dụ coroutine tìm kiếm cũ bị hủy trước khi hoàn thành:

```kotlin
@OptIn(ExperimentalCoroutinesApi::class)
@Test
fun cancelledSearchDoesNotPublishOldResult() = runTest {
    val events = mutableListOf<String>()

    val oldRequest = launch {
        try {
            delay(500)
            events += "old result"
        } finally {
            events += "old request cleaned up"
        }
    }

    runCurrent()            // oldRequest bắt đầu và tạm dừng ở delay.
    advanceTimeBy(100)

    oldRequest.cancel()
    runCurrent()            // Xử lý việc hủy và finally.

    advanceUntilIdle()
    assertEquals(listOf("old request cleaned up"), events)
}
```

`delay` là điểm tạm dừng có hỗ trợ cancellation, vì vậy tác vụ bị hủy khi đang chờ sẽ không tiếp tục ghi `"old result"`. Khối `finally` vẫn được thực thi để dọn dẹp.

**Không đánh đồng “hủy job” với “đã hoàn tác mọi tác dụng phụ”.** Nếu request mạng hoặc ghi database đã được thực hiện, cancellation không tự đảo ngược những thay đổi đã xảy ra. Cần thiết kế idempotency, xử lý lỗi và thứ tự cập nhật dữ liệu theo yêu cầu nghiệp vụ.

## 12. Ứng dụng vào Room, đồng bộ offline và WorkManager

Một ứng dụng Android thực tế có thể chia trách nhiệm:

```mermaid
flowchart LR
    UI["Compose: danh sách và ô tìm kiếm"] --> VM["ViewModel"]
    VM --> FLOW["Flow, debounce, biến đổi UI state"]
    FLOW --> REP["Repository"]
    REP --> ROOM["Room: ghi chú offline"]
    REP --> API["API đồng bộ"]
    WM["WorkManager: yêu cầu công việc nền"] --> REP
    T["Coroutine unit tests<br/>TestDispatcher + virtual time"] -.-> FLOW
    T -.-> REP
    WTEST["WorkManager testing tools"] -.-> WM
```

### Nên kiểm thử gì bằng thời gian ảo?

| Tình huống | Có thể dùng `runTest` và scheduler? | Lưu ý |
| --- | --- | --- |
| Hai coroutine gọi `delay` rồi hoàn thành theo độ trễ khác nhau | **Có** | Tất cả dùng test dispatcher chung. |
| Tìm kiếm có `debounce` và hủy tìm kiếm cũ | **Có** | Dùng virtual time và collector theo test scope. |
| Repository xử lý timeout/retry bằng coroutine `delay` | **Có**, nếu dependency được cô lập | Inject dispatcher và fake API; phân biệt thời gian logic với mạng thật. |
| ViewModel cập nhật `StateFlow` sau yêu cầu suspend | **Có**, nếu Main được thay và các dispatcher liên quan được kiểm soát | Có thể dùng `MainDispatcherRule`. |
| Truy vấn Room chạy trên SQLite thật | **Không hoàn toàn** | Test dispatcher không biến truy vấn thật thành thao tác ảo; dùng Room in-memory hoặc test tích hợp phù hợp. |
| HTTP thật qua Retrofit/OkHttp | **Không hoàn toàn** | Thời gian mạng và thread của client cần fake client, mock server hoặc test tích hợp riêng. |
| WorkManager trì hoãn công việc đến khi có mạng | **Không chỉ bằng `runTest`** | Dùng công cụ kiểm thử WorkManager và điều khiển constraint/work execution phù hợp. |
| Đo ứng dụng chạy trong 100 ms thực tế | **Không** | Virtual time không phản ánh độ trễ thật trên thiết bị. |

### Ví dụ về ranh giới của đồng bộ

Trong thiết kế sổ tay ngoại tuyến, khi người dùng sửa ghi chú, Repository ghi thay đổi vào Room với cờ `pendingSync`, còn WorkManager ghi nhận yêu cầu thử đồng bộ khi có mạng. Có thể kiểm thử **logic retry của một hàm suspend** bằng virtual time nếu hàm đó nhận fake API và dùng test dispatcher.

Nhưng **thời điểm WorkManager thực sự chạy một Worker trên Android** do bộ lập lịch hệ thống, constraint và trạng thái thiết bị quyết định; `TestCoroutineScheduler` không tự thay các yếu tố này. Muốn kiểm thử orchestration của WorkManager, dùng thư viện `androidx.work:work-testing` và các tiện ích phù hợp. Với hiệu năng ứng dụng và phát hành Google Play, cần thêm kiểm thử trên thiết bị thực hoặc emulator có cấu hình phù hợp; thời gian ảo chỉ phục vụ kiểm chứng logic.

## 13. Những lỗi kiểm thử thứ tự thường gặp

| Triệu chứng | Nguyên nhân dễ gặp | Hướng xử lý |
| --- | --- | --- |
| Gọi `launch` nhưng `events` vẫn rỗng | `StandardTestDispatcher` chưa chạy hàng đợi | Dùng `runCurrent()` hoặc scheduler tương ứng. |
| `advanceTimeBy(100)` chưa thấy sự kiện hẹn đúng 100 ms | Hành vi ranh giới của API test | Gọi `runCurrent()` tại mốc mới. |
| `advanceUntilIdle()` không kết thúc | Coroutine liên tục lên lịch tác vụ mới | Dùng `backgroundScope`, hủy job hoặc giới hạn số lần phát. |
| `withContext(Dispatchers.IO)` làm test chờ không đoán được | Dispatcher thật nằm ngoài scheduler test | Inject `CoroutineDispatcher` dùng chung `testScheduler`. |
| Test ViewModel lỗi vì không có Main dispatcher | JVM test thiếu môi trường Main Android | Dùng rule `Dispatchers.setMain`/`resetMain`. |
| Hai test dispatcher chạy không đồng bộ | Mỗi dispatcher dùng scheduler riêng | Tạo dispatcher phụ bằng `StandardTestDispatcher(testScheduler)`. |
| Test thành công ngẫu nhiên khi `Thread.sleep()` đủ lâu | Dựa vào thời gian thực và tải máy | Dùng scheduler ảo hoặc chờ coroutine bằng API kiểm soát được. |
| Tin `awaitAll` trả theo thứ tự hoàn thành | `awaitAll` giữ thứ tự đối số | Ghi nhật ký hoàn thành riêng nếu đó là điều cần xác minh. |
| Test chỉ kiểm tra danh sách cuối cùng nhưng vẫn lỗi ở t=100 | Kiểm tra nhầm biên thời gian hoặc trạng thái trung gian | Tách test kiểm tra mốc với test kiểm tra kết quả cuối. |
| `System.currentTimeMillis()` không đổi khi `advanceTimeBy()` | Thời gian hệ thống và thời gian coroutine test độc lập | Inject clock hoặc dùng `testScheduler.currentTime` cho mốc tương đối của test. |

### Thời gian ảo khác đồng hồ hệ thống

`testScheduler.currentTime` bắt đầu từ một mốc ảo (thường `0L`) và tăng khi scheduler được điều khiển. Nó **không phải Unix timestamp** và không phải `System.currentTimeMillis()` hay `Instant.now()`.

Nếu logic ứng dụng phải kiểm tra ngày hết hạn, hạn lưu trữ hoặc thời gian thực giữa các phiên, cần inject **Clock** riêng rồi kiểm thử Clock giả một cách độc lập. Việc gọi `advanceTimeBy` không tự thay đổi thời gian do `java.time.Clock.systemUTC()` trả về.

## 14. Bài thực hành: dự đoán và kiểm tra thứ tự hoàn thành

Dùng `runTest` và `StandardTestDispatcher` mặc định, **không sử dụng `Thread.sleep()`**.

### Đề bài A — xếp thứ tự theo độ trễ

Cho đoạn mã sau:

```kotlin
val events = mutableListOf<String>()

launch {
    events += "save:start"
    delay(200)
    events += "save:end"
}

launch {
    events += "refresh:start"
    delay(50)
    events += "refresh:end"
}

launch {
    events += "sync:start"
    delay(100)
    events += "sync:end"
}
```

Hãy trả lời:

1. Sau khi khai báo ba `launch` nhưng **chưa gọi `runCurrent()`**, `events` chứa gì?
2. Sau `runCurrent()` tại t=0, thứ tự các sự kiện là gì?
3. Sau `advanceTimeBy(50)` **nhưng chưa `runCurrent()`**, đã có `refresh:end` chưa?
4. Sau `runCurrent()` ở t=50, sau đó tiến đến t=100 và t=200, thứ tự kết thúc là gì?

### Đề bài B — dữ liệu trả theo thứ tự nào?

Hai `async` được khai báo:

```kotlin
val first = async { delay(500); "first" }
val second = async { delay(100); "second" }

// Sau khi chạy scheduler đến hết:
val results = awaitAll(first, second)
```

`second` hoàn thành trước `first`, nhưng biến `results` có thứ tự thế nào? Vì sao?

### Đề bài C — kiểm thử thời gian của bộ lọc

Người dùng nhập `"R"` ở t=0 và `"Room"` ở t=200; luồng có `debounce(300)`. Hãy xác định mốc phát `"Room"` sớm nhất nếu không có ký tự mới, và nên gọi cặp API nào để kiểm tra “chưa phát tại t=499, đã phát tại t=500”.

### Đề bài D — lỗi chia sẻ scheduler

Một lớp Repository tự sử dụng `Dispatchers.IO`, nhưng test dùng `runTest` rồi gọi `advanceUntilIdle()`. Vì sao scheduler của test không nhất thiết điều khiển được thao tác Repository? Hãy đề xuất cách chỉnh thiết kế để kiểm tra được.

### Đáp án tự đối chiếu

**A.** Trước `runCurrent()`, `events = []`. Sau `runCurrent()` ở t=0, thứ tự khởi đầu là `save:start`, `refresh:start`, `sync:start`. Ở t=50 sau `advanceTimeBy(50)` chưa có `refresh:end`; gọi `runCurrent()` mới thêm sự kiện đó. Sau đó lần lượt `sync:end` tại t=100 và `save:end` tại t=200. Thứ tự hoàn thành là **refresh → sync → save**.

Có thể tự kiểm chứng với:

```kotlin
runCurrent()
assertEquals(
    listOf("save:start", "refresh:start", "sync:start"),
    events
)

advanceTimeBy(50)
runCurrent()      // refresh:end
advanceTimeBy(50)
runCurrent()      // sync:end
advanceTimeBy(100)
runCurrent()      // save:end

assertEquals(
    listOf(
        "save:start", "refresh:start", "sync:start",
        "refresh:end", "sync:end", "save:end"
    ),
    events
)
```

**B.** `results = listOf("first", "second")`. `awaitAll(first, second)` trả kết quả theo **thứ tự Deferred truyền vào**, dù `second` đã hoàn thành trước.

**C.** `"Room"` được phát khi không có cập nhật mới trong 300 ms tính từ t=200, tức **t=500 ms**. Sau khi đã đưa scheduler tới t=200 và xử lý sự kiện nhập, gọi `advanceTimeBy(299)` để xác nhận chưa phát ở t=499; sau đó `advanceTimeBy(1)` và `runCurrent()` để xác nhận đã phát tại t=500.

**D.** `Dispatchers.IO` dùng scheduler và thread thật, nên `TestCoroutineScheduler` của `runTest` không kiểm soát được toàn bộ tác vụ ở đó. Hãy đưa dispatcher qua constructor hoặc tham số phụ thuộc; trong test truyền `StandardTestDispatcher(testScheduler)`. Nếu logic còn dùng mạng/Room thật, dùng fake hoặc kiểm thử tích hợp thích hợp cho phần đó.

## 15. Ghi nhớ

- **Tạo coroutine trước không có nghĩa hoàn thành trước.** Thời gian `delay`, điểm tạm dừng, dispatcher và cancellation quyết định lịch thực thi.
- **`runTest` + `StandardTestDispatcher` + `TestCoroutineScheduler`** cho phép unit test coroutine theo một đồng hồ giả có thể điều khiển.
- **`runCurrent()`** xử lý việc đã đến hạn tại thời điểm hiện tại; **`advanceTimeBy()`** tiến đồng hồ; **`advanceUntilIdle()`** chạy đến khi không còn việc chờ cần xử lý.
- Tại **biên chính xác** của `advanceTimeBy`, gọi **`runCurrent()`** khi cần xác nhận continuation đến hạn đã chạy.
- **`awaitAll`** trả kết quả theo thứ tự `Deferred` được truyền vào; muốn kiểm tra thứ tự hoàn thành thì ghi sự kiện riêng.
- Dùng **một scheduler chung** cho mọi test dispatcher trong cùng bài test; inject dispatcher vào lớp có I/O hoặc công việc nền để tránh phụ thuộc thread thật.
- **`backgroundScope`** hữu ích với collector/loop có vòng đời kéo dài hơn test; **`MainDispatcherRule`** giúp test ViewModel ở JVM.
- **Thời gian ảo kiểm tra logic**, không thay thế kiểm thử mạng, Room thật, WorkManager hay đo độ trễ ứng dụng trên thiết bị.

### Tài liệu đọc thêm

- [Kotlinx Coroutines — Test API](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/): `runTest`, test dispatchers, scheduler và điều khiển thời gian ảo.
- [Android Developers — Test Kotlin coroutines on Android](https://developer.android.com/kotlin/coroutines/test): nguyên tắc tạo test dispatcher và chia sẻ scheduler.
- [Android Developers — Test Kotlin flows](https://developer.android.com/kotlin/flow/test): kiểm thử luồng, collector và `backgroundScope`.
- [Kotlin — Coroutine context and dispatchers](https://kotlinlang.org/docs/coroutine-context-and-dispatchers.html): dispatcher, context và structured concurrency.
- [Android Developers — Test WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing): phạm vi và công cụ kiểm thử công việc nền.
