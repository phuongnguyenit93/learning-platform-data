# Điều khiển coroutine và Flow bằng scheduler trong kiểm thử

**Chương:** Chiến lược kiểm thử  
**Học phần:** `ANDROID_APPLICATION_DEVELOPMENT` — Xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose. Tổ chức màn hình với ViewModel và luồng dữ liệu, lưu trữ bằng Room, đồng bộ khi mất mạng và xử lý tác vụ nền với WorkManager. Kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play.  
**Trọng tâm:** Viết kiểm thử **có thể lặp lại**, điều khiển **thứ tự coroutine**, **thời gian ảo** và **giá trị Flow** qua `kotlinx-coroutines-test`, thay vì dùng `Thread.sleep` hoặc chờ thời gian thực.

> **Nguyên tắc then chốt:** `runTest`, `TestScope` và `TestCoroutineScheduler` giúp kiểm tra logic bất đồng bộ ở những thời điểm **do bài test quyết định**. `advanceTimeBy` chỉ điều khiển tác vụ trên cùng **test scheduler**; nó không tua nhanh `Thread.sleep`, HTTP thật, database thật hoặc `Dispatchers.IO/Default` chưa được thay thế. Muốn kiểm thử đáng tin cậy, hãy **inject dispatcher/scope**, giữ chung một scheduler và assert đúng trạng thái ở mỗi mốc thời gian.

Ví dụ xuyên suốt là ứng dụng **Sổ tay học Android**: người dùng sửa note `A/N01` trong Compose, ViewModel phát `StateFlow`, Repository ghi bản nháp vào Room sau khi ngừng gõ 500 ms (*debounce*), và WorkManager đồng bộ outbox khi có mạng. Bài dùng số liệu minh họa được nêu riêng cho từng ví dụ; không giả định đã có một dự án Android hay backend cụ thể. `SPECIAL_NOTE` trống nên không có yêu cầu bổ sung.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **đồng hồ thời gian ảo** trong test với thời gian thực của hệ điều hành.
2. Sử dụng `runTest` để gọi hàm `suspend` và để trình kiểm thử phát hiện child exceptions.
3. Mô tả `TestScope`, `TestDispatcher` và `TestCoroutineScheduler` cùng vai trò riêng của chúng.
4. So sánh `StandardTestDispatcher` (xếp hàng, không chạy coroutine mới ngay) và `UnconfinedTestDispatcher` (eager entry, nhưng **không** luôn chạy tới hoàn tất).
5. Dùng `runCurrent()`, `advanceTimeBy(...)` và `advanceUntilIdle()` đúng mục đích.
6. Giải thích quy tắc **tác vụ tại biên mốc thời gian** với `advanceTimeBy(1_000); runCurrent()`.
7. Tạo nhiều TestDispatcher dùng **cùng một scheduler** cho Main/IO/Default hoặc các dependency khác nhau.
8. Thay `Dispatchers.Main` trong JVM local unit test bằng `Dispatchers.setMain`/`resetMain` và một JUnit4 rule.
9. Viết test cho ViewModel sử dụng `viewModelScope` mà không phụ thuộc Android UI thread thật.
10. Kiểm thử Flow hữu hạn bằng `first`, `take`, `toList` và delay ảo.
11. Kiểm thử Flow không kết thúc bằng `backgroundScope`, collector chạy đủ sớm, rồi cleanup tự động.
12. Phân biệt `StateFlow.value` (giá trị hiện tại) với danh sách mọi emission mà collector quan sát được.
13. Hiểu **conflation** của `StateFlow` và **subscription/replay/buffer** của `SharedFlow`.
14. Dùng **Turbine** khi muốn đọc emissions theo thứ tự, biết timeout của Turbine sử dụng **wall-clock**.
15. Kiểm tra `debounce`, `combine`, `retryWhen`, `withTimeout` và xử lý cancellation tại các mốc cụ thể.
16. Tránh làm test treo với `collect` vô hạn/`stateIn(WhileSubscribed)`.
17. Hiểu phạm vi kiểm tra của JVM unit test so với Room instrumentation, WorkManager test APIs và Compose UI test clock.
18. Xây dựng test matrix cho lưu draft, đổi tài khoản, mất mạng, tải lại, hủy tác vụ và gửi outbox.
19. Nhận biết **test flakiness** do dispatcher thật, nhiều scheduler, `Thread.sleep`, timing thực và giả định sai về hot flow.
20. Viết báo cáo kiểm thử có bằng chứng, không coi ví dụ mã trong tài liệu là test đã chạy trong project.

**Điều kiện tiên quyết:** Kotlin coroutine `launch`/`async`/`delay`/`suspend`, `Flow`/`StateFlow`, JUnit4 và cấu trúc ViewModel/Repository. Không cần chạy một app Android đầy đủ để học scheduler qua JVM unit tests.

## 2. Vì sao kiểm thử coroutine thường bị flaky?

### 2.1. Tình huống có thể tạo kết quả khác nhau

Mã production:

```kotlin
fun saveDraft() {
    viewModelScope.launch {
        delay(500)
        repository.saveDraft()
    }
}
```

Một kiểm thử sai cách:

```kotlin
@Test
fun savesDraft() {
    viewModel.saveDraft()
    Thread.sleep(500)
    assertTrue(repository.wasSaved)
}
```

Vì sao không ổn:
- Coroutine có thể chưa được **dispatch** kịp thời trước lúc sleep.
- CI chậm khiến việc đọc/ghi kéo dài hơn 500 ms.
- `Thread.sleep` chặn thread, **không điều khiển scheduler**.
- Dispatcher có thể khác JVM test thread; test nhanh trên máy A nhưng fail trên máy B.
- Một `Job` cũ từ test trước có thể còn hoạt động nếu scope không được quản lý.
- Nếu ViewModel chưa có dispatcher Main thay thế, JVM test có thể ném `IllegalStateException`.

### 2.2. Định nghĩa kiểm thử xác định được

Một test tốt có:
1. **Input biết trước**: ví dụ draft của `A/N01` nhận các chuỗi lần lượt `"K"`, `"Ko"`, `"Kotlin"`.
2. **Bộ lập lịch do test sở hữu**: chỉ một `TestCoroutineScheduler`.
3. **Mốc kiểm tra rõ ràng**: trước 500 ms chưa lưu, tới đúng 500 ms mới lưu.
4. **State/bằng chứng quan sát được**: fake repository đếm thao tác ghi và ghi nội dung.
5. **Cleanup**: hủy collectors vô hạn, reset `Dispatchers.Main`.
6. **Không phụ thuộc vào chạy nhanh hay chậm** của host CI.

**Không phải mọi race được loại bỏ tự động.** Một scheduler một luồng giúp kiểm thử thứ tự event xác định, nhưng không mô phỏng đầy đủ tranh chấp đa luồng/hardware thật. Các race phụ thuộc mutex/atomic/SQLite/network vẫn cần test riêng.

### 2.3. Ba khái niệm dễ bị lẫn

| Khái niệm | Vai trò | Không làm được |
| --- | --- | --- |
| `TestScope` | Scope của test, có `testScheduler` và `backgroundScope` | Không thay OS lifecycle/Room API |
| `TestDispatcher` | Đưa continuation vào scheduler ảo | Không tự mô phỏng network hoặc threads thật |
| `TestCoroutineScheduler` | Thứ tự event, `currentTime`, tua giờ chạy tác vụ | Không điều khiển `Dispatchers.Default` thật/`Thread.sleep` |
| `runTest` | Chạy test body, quản lý children/exceptions, delay skipping | Không biến mọi external callback thành virtual |
| `StateFlow` | State holder luôn có `value` hiện tại | Không lưu mọi intermediate state cho slow collector |

## 3. Chuẩn bị thư viện và cấu trúc test

### 3.1. Gradle Kotlin DSL (ví dụ dependency)

Trong module Android, bổ sung hoặc kiểm tra cấu hình tương ứng:

```kotlin
dependencies {
    // Dùng phiên bản tương thích với kotlinx-coroutines-core của dự án.
    testImplementation("org.jetbrains.kotlinx:kotlinx-coroutines-test:<version>")
    testImplementation("junit:junit:4.13.2")

    // Khi dùng AndroidX ViewModel trong JVM tests:
    implementation("androidx.lifecycle:lifecycle-viewmodel-ktx:<version>")

    // Tùy chọn: thư viện kiểm thử emission Flow.
    testImplementation("app.cash.turbine:turbine:<version>")

    // Tùy dự án: test Room trên emulator/thiết bị.
    androidTestImplementation("androidx.test.ext:junit:<version>")
    androidTestImplementation("androidx.test:core:<version>")
}
```

`<version>` là **placeholder cần thay bằng version catalog thực tế**, không phải chuỗi đưa nguyên vào Gradle để build. Phiên bản `kotlinx-coroutines-test` cần tương thích `kotlinx-coroutines-core`; kiểm tra Kotlin/AGP/Compose BOM/AndroidX trước khi pin version. Với project dùng version catalog, ưu tiên aliases đã được khai báo.

**Không bắt buộc Turbine.** `runTest` và Flow operators trong standard coroutine library đủ để làm nhiều bài test; Turbine hữu ích nếu cần script emission/timeout rõ.

### 3.2. Vị trí các loại test

```text
app/
  src/
    main/java/com/example/notes/...
    test/java/com/example/notes/...
      SchedulerTimelineTest.kt
      DraftAutosaveTest.kt
      NotesViewModelTest.kt
      FlowContractTest.kt
    androidTest/java/com/example/notes/...
      RoomDraftIntegrationTest.kt
      NotesComposeUiTest.kt
      NotesWorkerIntegrationTest.kt
```

- `src/test` chạy JVM local, phù hợp fake repo, virtual delay và phần lớn ViewModel/Flow logic.
- `src/androidTest` chạy trên Android/emulator, phù hợp Room database thật, UI/lifecycle và WorkManager integration.
- `runTest` có thể có mặt cả hai loại nhưng **Android UI thread/Compose UI test synchronization** phải dùng đúng công cụ riêng.
- Không gắn toàn bộ kiểm thử ViewModel với emulator nếu chỉ cần scheduler và fake dependency; test JVM nhanh hơn, dễ tái hiện hơn.

### 3.3. API cũ và mới

Tránh tạo bài test mới theo các mẫu đã deprecated:
- `runBlockingTest` và `TestCoroutineDispatcher` (API cũ).
- `TestCoroutineScope` cũ khi có `TestScope` và `runTest`.
- `pauseDispatcher/resumeDispatcher` theo các tutorial cũ không còn phù hợp với model scheduler hiện tại.

Dùng `runTest`, `StandardTestDispatcher`, `UnconfinedTestDispatcher`, `TestCoroutineScheduler` như tài liệu Android/Kotlin hiện hành. Một số API test vẫn được đánh dấu `@ExperimentalCoroutinesApi` tùy bản thư viện; opt-in đúng phạm vi test khi compiler yêu cầu.

## 4. runTest và một test suspend đầu tiên

### 4.1. Test tối thiểu

```kotlin
package com.example.notes.testing

import kotlinx.coroutines.delay
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

private suspend fun loadNotebookTitle(): String {
    delay(1_000)
    return "Học Kotlin"
}

class FirstCoroutineTest {
    @Test
    fun titleCanLoadWithVirtualTime() = runTest {
        val title = loadNotebookTitle()
        assertEquals("Học Kotlin", title)
    }
}
```

Trong `runTest`, `delay(1_000)` của coroutine chạy trên test dispatcher được **tua nhanh**. Không cần `Thread.sleep(1_000)`. Bài test vẫn có thời gian thực nhỏ để khởi tạo môi trường và thực thi assertions, nhưng không phải đợi một giây.

### 4.2. runTest tạo những gì?

`runTest { ... }`:
- Cung cấp receiver `TestScope`, với `testScheduler` và `backgroundScope`.
- Mặc định sử dụng `StandardTestDispatcher` nếu chưa có dispatcher/scheduler khác được truyền hoặc kế thừa từ mock `Main`.
- Cho phép gọi suspend trực tiếp.
- Tua `delay` trên test dispatcher.
- Đợi child jobs có cấu trúc kết thúc; có timeout mặc định để tránh treo vô hạn.
- Báo uncaught exceptions của child coroutines trong test.
- Cho phép điều khiển thời gian bằng `runCurrent`, `advanceTimeBy` và `advanceUntilIdle`.

**Mặc định là StandardTestDispatcher**, vì vậy code `launch { ... }` trong test có thể chưa chạy ngay trước assertion. Điều này có chủ đích, giúp test điều khiển thứ tự.

### 4.3. Timeout thực và thời gian ảo khác nhau

`runTest` có **timeout wall-clock** mặc định (hiện tài liệu mô tả thường 60 giây, tùy phiên bản/cấu hình), để tránh test vô hạn treo CI. Điều này khác với `withTimeout(500)` chạy trên scheduler ảo:
- Một `delay(5_000)` ảo có thể được tua ngay.
- Một `Thread.sleep(5_000)` vẫn tốn 5 giây thật.
- Công việc chạy trên dispatcher thật có thể kéo dài và khiến test timeout dù `currentTime` vẫn 0.
- `withTimeout` phụ thuộc dispatcher/scheduler của coroutine; khi dùng TestDispatcher, timeout được schedule trên clock ảo.

Không tăng `runTest(timeout=...)` vô hạn để che lỗi hủy job/collector chưa được xử lý.

### 4.4. Khi nào không cần gọi `advanceUntilIdle`?

Nếu suspend function được gọi trực tiếp và tự kết thúc, `runTest` có thể tự điều khiển tiến trình khi suspend; ví dụ `loadNotebookTitle()` ở trên. Khi code dưới kiểm thử **khởi chạy child job rồi return ngay** (fire-and-forget), phải cho scheduler cơ hội chạy trước assertion, hoặc thiết kế API trả `Job`/`Deferred` để test có thể `join/await` rõ ràng.

## 5. TestCoroutineScheduler: trục thời gian ảo

### 5.1. Hình dung hàng đợi và các thời điểm

```text
Virtual time (ms)

0             200             500             1_000
|--------------|---------------|----------------|
A launch      B event          C event          D timer
(runCurrent)  (advanceTimeBy)  (advanceTimeBy)  (boundary!)
 
TestCoroutineScheduler:
- biết tác vụ được đăng ký ở thời điểm nào;
- sắp xếp continuation theo thứ tự;
- chỉ chạy khi dispatcher/test nhường quyền hoặc scheduler advance;
- currentTime đo thời gian ảo, không phải System.currentTimeMillis().
```

### 5.2. Test minh họa thứ tự

```kotlin
package com.example.notes.testing

import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.advanceTimeBy
import org.junit.Assert.assertEquals
import org.junit.Test

class SchedulerTimelineTest {

    @Test
    fun jobsExecuteAtControlledVirtualTimes() = runTest {
        val events = mutableListOf<String>()

        launch {
            events += "A at 0"
            delay(200)
            events += "B at 200"
            delay(300)
            events += "C at 500"
        }

        // StandardTestDispatcher: launch mới được queue.
        assertEquals(emptyList<String>(), events)

        runCurrent()
        assertEquals(listOf("A at 0"), events)

        advanceTimeBy(200)
        // Biên 200 ms chưa được chạy trong advanceTimeBy.
        assertEquals(listOf("A at 0"), events)

        runCurrent()
        assertEquals(listOf("A at 0", "B at 200"), events)

        advanceTimeBy(300)
        runCurrent()
        assertEquals(
            listOf("A at 0", "B at 200", "C at 500"),
            events
        )

        assertEquals(500L, testScheduler.currentTime)
    }
}
```

**Vì sao `runCurrent()` sau `advanceTimeBy`?** Với coroutine test API hiện hành, `advanceTimeBy(d)` thực thi các tác vụ được xếp lịch **trước** mốc `currentTime + d`, nhưng tác vụ **đúng tại mốc cuối** chưa được chạy cho tới `runCurrent` hoặc một bước advance khác.

### 5.3. Ba thao tác scheduler quan trọng

| Lệnh | Nó làm gì? | Trường hợp nên dùng |
| --- | --- | --- |
| `runCurrent()` | Chạy mọi tác vụ đang chờ tại thời điểm ảo hiện tại | Cho collector/register/job bắt đầu, test trạng thái tại T0 |
| `advanceTimeBy(500)` | Dời clock ảo lên 500 ms và chạy tác vụ trước biên | Kiểm tra chưa kích hoạt debounce/timeout tại biên |
| `advanceUntilIdle()` | Chạy tất cả queued tasks tới khi scheduler không còn việc khả thi | Để hoàn tất các job **hữu hạn**, sau đó assert |
| `currentTime` / `testScheduler.currentTime` | Đọc clock ảo (ms) | Chứng minh thời gian mong đợi, không sleep thật |

Đừng dùng `advanceUntilIdle` ngay nếu bạn muốn assert trạng thái **trước** debounce 500 ms — lệnh đó sẽ chạy luôn tác vụ 500 ms, làm mất khả năng kiểm tra biên.

### 5.4. Scheduler không phải System clock

`System.currentTimeMillis()`, `Instant.now()`, thời gian SQLite timestamp tự lấy từ OS, HTTP timeouts của thư viện khác hoặc `Thread.sleep()` không mặc định được điều khiển bởi `TestCoroutineScheduler`.

Muốn test mã có timestamp/deadline tuyệt đối, inject `java.time.Clock` hoặc `TimeSource` phù hợp với `testScheduler`/fake clock. Không giả `advanceTimeBy(10_000)` sẽ khiến Android clock nhảy 10 giây trong mọi API.

### 5.5. Không xem một test scheduler là “đa luồng ảo”

TestDispatcher tiêu chuẩn thường thực thi tasks tuần tự trên một thread test. Nó rất tốt cho **deterministic interleaving**, nhưng không thể tự phát hiện mọi lỗi data race trong code chạy đa luồng thật. Với các tính chất nguyên tử của Room transactions, `Mutex` dùng bởi nhiều threads hoặc callback OS, bổ sung integration/concurrency tests ở môi trường đúng.

## 6. StandardTestDispatcher và UnconfinedTestDispatcher

### 6.1. So sánh hành vi

| Thuộc tính | StandardTestDispatcher | UnconfinedTestDispatcher |
| --- | --- | --- |
| Khi `launch` tạo child | Child được xếp vào scheduler, **chưa chạy ngay** | Coroutine **bắt đầu ngay tới điểm suspend đầu tiên** |
| Có cần `runCurrent` để child bắt đầu? | Thường có khi assertion ngay sau launch | Thường không cho đoạn trước suspend |
| Kiểm thử thứ tự/race | **Ưu tiên** | Có thể che bug do eager entry |
| Thu nhận nhanh `SharedFlow`/`StateFlow` | Cần chủ động start collector | Tiện khi collector phải subscribe trước event |
| Khi gặp `delay` | Chờ scheduler | Vẫn suspend và chờ scheduler |
| Điều khiển clock | Cùng TestCoroutineScheduler | Cùng TestCoroutineScheduler |
| Hành vi giống production dispatcher | Gần semantics dispatch queue hơn | Eager entry khác production |

### 6.2. Test StandardTestDispatcher

```kotlin
package com.example.notes.testing

import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class StandardDispatcherTest {

    @Test
    fun launchIsQueuedUntilSchedulerRuns() = runTest {
        val events = mutableListOf<String>()
        launch { events += "child" }

        assertEquals(emptyList<String>(), events)
        runCurrent()
        assertEquals(listOf("child"), events)
    }
}
```

### 6.3. Test UnconfinedTestDispatcher

```kotlin
package com.example.notes.testing

import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class UnconfinedDispatcherTest {

    @Test
    fun childEntersEagerlyButCanSuspend() =
        runTest(UnconfinedTestDispatcher()) {
            val events = mutableListOf<String>()

            launch {
                events += "started"
                delay(100)
                events += "resumed"
            }

            // Eager entry chạy tới delay, chưa chạy tới hết.
            assertEquals(listOf("started"), events)

            advanceTimeBy(100)
            assertEquals(listOf("started"), events)

            runCurrent()
            assertEquals(listOf("started", "resumed"), events)
        }
}
```

**Đừng viết “Unconfined chạy toàn bộ coroutine tức thì”.** Nó chỉ eager-entry tới lần suspension đầu. Dùng Standard để kiểm tra khi job được queue và khi cancelled; dùng Unconfined có chủ đích cho collector phải sẵn sàng ngay.

### 6.4. Vì sao test chỉ pass với Unconfined có thể đáng nghi?

Nếu production code:

```kotlin
fun onSaveClicked() {
    viewModelScope.launch {
        repository.save()
    }
}
```

Test dùng Unconfined rồi assert repository saved ngay sau click có thể pass vì eager-entry; trên Main dispatcher thật, công việc được queue và UI có thể rời màn trước khi job chạy. Cần tách rõ contract: “đã lên lịch lưu” hay “đã persist”? Dùng Standard + `runCurrent`/`advanceUntilIdle` để kiểm soát và phát hiện assumptions về ordering.

## 7. Một scheduler cho tất cả TestDispatchers

### 7.1. Vấn đề hai đồng hồ ảo

Sai:

```kotlin
@Test
fun wrongTwoClocks() = runTest {
    // Scheduler A thuộc runTest.
    val ioDispatcher = StandardTestDispatcher()
    // Trong một số context không có Main mock, constructor trên
    // tạo Scheduler B RIÊNG nếu không truyền testScheduler.
    // advanceUntilIdle() của A không chạy job thuộc B.
}
```

**Lưu ý:** Nếu `Dispatchers.Main` đã được mock bằng TestDispatcher, `StandardTestDispatcher()` có thể tự kế thừa scheduler từ Main; đừng coi ví dụ trên luôn tạo scheduler B trong mọi cấu hình. Quy tắc đáng tin nhất là **truyền scheduler rõ ràng**.

### 7.2. Dùng scheduler từ runTest

```kotlin
package com.example.notes.testing

import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class SharedSchedulerTest {
    @Test
    fun ioAndMainUseSameVirtualTime() = runTest {
        val io = StandardTestDispatcher(testScheduler, "IO")
        val computation = StandardTestDispatcher(
            testScheduler, "Computation"
        )
        val events = mutableListOf<String>()

        launch(io) {
            delay(300)
            events += "IO done"
        }
        launch(computation) {
            delay(100)
            events += "Computation done"
        }

        // Cho cả hai coroutine bắt đầu và schedule delay.
        runCurrent()

        advanceTimeBy(100)
        runCurrent()
        assertEquals(listOf("Computation done"), events)

        advanceTimeBy(200)
        runCurrent()
        assertEquals(
            listOf("Computation done", "IO done"), events
        )
        assertEquals(300L, testScheduler.currentTime)
    }
}
```

### 7.3. Vì sao phải chia sẻ scheduler?

- Cùng một **virtual clock**.
- Có thể kiểm tra thứ tự tác vụ chạy trên các test dispatchers.
- `advanceUntilIdle()` có thể chạy tất cả jobs được xếp vào scheduler đó.
- Giảm flakiness do job được tạo trong dependency mà test không nhìn thấy.
- Dễ mô phỏng ViewModel trên Main, Repository trên IO, một debounce timer khác và test scenario có ordering rõ.

### 7.4. Không tạo dispatcher như property trước Main rule rồi quên scheduler

Trong JUnit4, các properties của test class được khởi tạo **trước** khi rule gọi `starting()`. Nếu property tạo `StandardTestDispatcher()` độc lập trước khi `Dispatchers.setMain`, nó có thể giữ scheduler khác với runTest và Main. Mục 10 trình bày rule và cách dùng cùng scheduler an toàn.

## 8. Inject dispatcher để kiểm thử Repository

### 8.1. Anti-pattern: hardcode Dispatchers.IO

Nếu code cần delay, dùng `withContext(Dispatchers.IO)` thật trong JVM test sẽ làm phần delay chạy bằng wall-clock:

```kotlin
class HardCodedRepository {
    suspend fun load(): String =
        withContext(Dispatchers.IO) {
            delay(1_000) // runTest không tua nhanh delay này.
            "Note N01"
        }
}
```

Không phải `runTest` “bị hỏng”; vấn đề là `Dispatchers.IO` không dùng `TestCoroutineScheduler` của test. Giải pháp là **inject dispatcher** để thay được trong test.

### 8.2. Repository có thể test được

Tạo `TitleRepository.kt`:

```kotlin
package com.example.notes.data

import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext

interface TitleSource {
    suspend fun loadTitle(): String
}

class TitleRepository(
    private val ioDispatcher: CoroutineDispatcher =
        Dispatchers.IO
) : TitleSource {

    override suspend fun loadTitle(): String =
        withContext(ioDispatcher) {
            // Mô phỏng chi phí đọc một nguồn dữ liệu.
            delay(800)
            "Kotlin + Jetpack Compose"
        }
}
```

`delay(800)` ở đây **chỉ là dữ liệu mô phỏng** cho bài kiểm thử, không khuyến nghị cố tình thêm delay vào code tải dữ liệu thật. Trong production, Repository có thể đọc Room/HTTP; bộ kiểm thử cần dùng fake thích hợp để không chờ dịch vụ ngoài.

### 8.3. Test với StandardTestDispatcher dùng chung scheduler

```kotlin
package com.example.notes.data

import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.async
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class TitleRepositoryTest {

    @Test
    fun loadCompletesAfterEightHundredVirtualMs() = runTest {
        val io = StandardTestDispatcher(testScheduler)
        val repository = TitleRepository(io)

        val result = async { repository.loadTitle() }

        // Khởi động async/withContext, timer 800ms được xếp lịch.
        runCurrent()
        assertFalse(result.isCompleted)

        advanceTimeBy(799)
        runCurrent()
        assertFalse(result.isCompleted)

        advanceTimeBy(1)
        runCurrent()
        assertTrue(result.isCompleted)
        assertEquals(
            "Kotlin + Jetpack Compose",
            result.await()
        )
        assertEquals(800L, testScheduler.currentTime)
    }
}
```

**Ý nghĩa:** Test kiểm chứng rằng hàm được lên lịch và hoàn tất tại mốc 800 ms **ảo**. Không cần sleep gần 1 giây thật, không phụ thuộc tốc độ CI.

### 8.4. Inject CoroutineScope khi class tự launch nền

Một API như:

```kotlin
class RiskyRepository {
    private val scope = CoroutineScope(Dispatchers.IO)
    fun initialize() {
        scope.launch { /* ghi trạng thái rồi return ngay */ }
    }
}
```

khó test vì scope tự tạo, không rõ chủ sở hữu và có thể sống quá test. Thay bằng `CoroutineScope` được cung cấp từ Application/owner thích hợp, hoặc thiết kế hàm `suspend fun initialize()` để caller biết khi nào xong. Trong test, inject `TestScope`/`backgroundScope` với lifecycle rõ và scheduler chung.

**Không dùng `GlobalScope` để “tạo fake background task” trong test.** Nó thoát khỏi structured concurrency và dễ gây việc còn chạy sau khi JUnit method kết thúc.

### 8.5. Test suspend API hay fire-and-forget API?

| API | Khả năng quan sát | Test phù hợp |
| --- | --- | --- |
| `suspend fun save(): Result` | Caller đợi được completion | Gọi trực tiếp trong `runTest`, assert Result |
| `fun save(): Job` | Caller có `Job` | `job.join()` hoặc scheduler advance |
| `fun save()` nội bộ `scope.launch` | Caller chỉ biết đã enqueue | Inject scope, runCurrent/advance time, quan sát state/fake |
| `fun observe(): Flow<T>` | Emission cần collect | `first`/`take`/Turbine |
| `StateFlow<T>` | Current value sẵn | Assert `.value` sau scheduler tick |

Khi một hàm public chỉ **khởi chạy** công việc mà không cung cấp cơ chế theo dõi, nhiều test phải đoán thời điểm xong. Đây có thể là tín hiệu cần cải thiện **API contract**, không chỉ thay test framework.

## 9. runCurrent, advanceTimeBy và advanceUntilIdle ở biên thời gian

### 9.1. Một timeline có mốc chính xác

Giả định có bộ lưu bản nháp sau 500 ms:

```text
T0      Người dùng nhập "K"
T200    Nhập "Ko" -> cancel timer cũ
T400    Nhập "Kotlin" -> cancel timer cũ
T899    Chưa đủ 500ms kể từ T400
T900    Đã đủ 500ms -> bản nháp "Kotlin" được lưu
```

Nếu `debounce(500)` hoặc job `delay(500)` dùng scheduler ảo:
- T899: assert chưa save.
- `advanceTimeBy(1)` từ T899 đưa clock tới T900, nhưng callback **đúng ở biên** có thể vẫn đang chờ.
- Gọi `runCurrent()`: callback T900 được chạy; lúc đó mới assert save.

### 9.2. Vì sao advanceUntilIdle không phù hợp để test trước hạn?

Sai:

```kotlin
launch { delay(500); saved = true }
advanceUntilIdle()
assertFalse(saved) // SAI: scheduler đã tua qua 500ms.
```

Đúng:

```kotlin
launch { delay(500); saved = true }
runCurrent()
advanceTimeBy(499)
runCurrent()
assertFalse(saved)
advanceTimeBy(1)
runCurrent()
assertTrue(saved)
```

Đoạn snippet cần đặt trong `runTest` với biến `saved` đã khai báo và imports tương ứng. Mục 8 cung cấp ví dụ test đầy đủ.

### 9.3. Tính currentTime cho test có nhiều timer

`currentTime` của `TestScope` (hoặc `testScheduler.currentTime`) là số millisecond **ảo** đã di chuyển trong scheduler. Nếu hai jobs delay 100 và 300 từ T0:
- `runCurrent()` tại T0 khởi động chúng.
- `advanceTimeBy(100); runCurrent()`: job 100 chạy, currentTime=100.
- `advanceTimeBy(200); runCurrent()`: job 300 chạy, currentTime=300.
- `advanceUntilIdle()` sau đó không cần thiết nếu không còn việc.

**Không dùng `Thread.sleep` xen giữa những bước scheduler** vì sleep không tua virtual time và có thể tạo false confidence.

### 9.4. advanceUntilIdle và công việc dài vô hạn

`advanceUntilIdle()` phù hợp cho finite queues. Với một coroutine:

```kotlin
while (isActive) {
    delay(100)
    checkSomething()
}
```

mỗi lần timer hết lại xếp timer mới. Nếu đặt nó trong foreground test scope và gọi advanceUntilIdle, scheduler có thể chạy không kết thúc hoặc test timeout. Dùng `backgroundScope` cho listener dài hạn và assert **một số mốc hữu hạn**, rồi để runTest cancel background scope.

## 10. JUnit4 MainDispatcherRule: kiểm thử viewModelScope

### 10.1. Vì sao cần thay Main trong JVM test?

`viewModelScope` thường dùng `Dispatchers.Main.immediate`. Trong `src/test` trên JVM thuần, Android UI main looper không có sẵn; gọi ViewModel method có thể lỗi hoặc không được test scheduler kiểm soát. Trong **Android instrumentation test**, Main thật có sẵn; **không tự ý** thay Main toàn cục làm mất ý nghĩa của UI/lifecycle integration test.

### 10.2. Tạo MainDispatcherRule.kt

```kotlin
package com.example.notes.testing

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

**Lưu ý:**
- `setMain` thay **global dispatcher** cho JVM process test; phải `resetMain` để test khác không bị ảnh hưởng.
- Dùng JUnit4 `@get:Rule` để cleanup kể cả assertion fail (TestWatcher.finished).
- Mặc định dùng Standard để quan sát rõ scheduler; khi chủ đích muốn eager entry có thể truyền `UnconfinedTestDispatcher()`.
- Không đặt Rule vào singleton/global scope hoặc chạy song song các test cùng thay `Dispatchers.Main` nếu chưa có quy tắc cách ly.

### 10.3. ViewModel mẫu với StateFlow

```kotlin
package com.example.notes.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.notes.data.TitleSource
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch

sealed interface NotesUiState {
    data object Idle : NotesUiState
    data object Loading : NotesUiState
    data class Ready(val title: String) : NotesUiState
}

class NotesViewModel(
    private val titles: TitleSource
) : ViewModel() {

    private val mutableState =
        MutableStateFlow<NotesUiState>(NotesUiState.Idle)

    val state: StateFlow<NotesUiState> = mutableState

    fun loadTitle() {
        viewModelScope.launch {
            mutableState.value = NotesUiState.Loading
            mutableState.value =
                NotesUiState.Ready(titles.loadTitle())
        }
    }
}
```

ViewModel này không gọi Android Context trực tiếp; Repository inject được dispatcher nên có thể test cả Main và IO bằng **một clock ảo**.

### 10.4. Test ViewModel theo ba mốc

```kotlin
package com.example.notes.ui

import com.example.notes.data.TitleRepository
import com.example.notes.testing.MainDispatcherRule
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class NotesViewModelTest {

    @get:Rule
    val mainDispatcherRule = MainDispatcherRule()

    @Test
    fun emitsIdleLoadingThenReadyOnVirtualClock() = runTest {
        // Main đã được JUnit rule set trước khi runTest bắt đầu,
        // runTest và dispatcher dưới đây dùng cùng testScheduler.
        val io = StandardTestDispatcher(testScheduler)
        val repository = TitleRepository(io)
        val vm = NotesViewModel(repository)

        assertEquals(NotesUiState.Idle, vm.state.value)

        vm.loadTitle()
        // Standard Main: coroutine viewModelScope mới được queue.
        assertEquals(NotesUiState.Idle, vm.state.value)

        runCurrent()
        assertEquals(NotesUiState.Loading, vm.state.value)

        advanceTimeBy(799)
        runCurrent()
        assertEquals(NotesUiState.Loading, vm.state.value)

        advanceTimeBy(1)
        runCurrent()
        assertEquals(
            NotesUiState.Ready("Kotlin + Jetpack Compose"),
            vm.state.value
        )
    }
}
```

**Điểm đáng lưu ý:** Test trên assert **StateFlow.value** ở ba mốc, không cần khẳng định mọi collector sẽ nhận cả Idle và Loading. `StateFlow` có semantics conflation (mục 13).

### 10.5. Thứ tự khai báo rule và dependency trong test class

Sai có thể làm xuất hiện hai scheduler:

```kotlin
class WrongTest {
    private val io = StandardTestDispatcher() // Tạo TRƯỚC rule.
    @get:Rule val mainRule = MainDispatcherRule()
}
```

Nếu `io` đã tạo scheduler của nó trước lúc rule gọi setMain, còn `runTest` dùng scheduler Main khác, `advanceUntilIdle` không chạy IO của `io`. Cách an toàn:
- Khai báo rule trước các properties phụ thuộc dispatcher.
- Trong `runTest`, tạo `StandardTestDispatcher(testScheduler)`.
- Nếu tạo dispatcher class-level, dùng `mainRule.dispatcher.scheduler` rõ ràng; không dựa vào việc rule đã bắt đầu chạy trong property initializer.

### 10.6. Vì sao phải resetMain khi test hoàn tất?

`Dispatchers.setMain` tác động toàn cục. Nếu test A quên reset, test B có thể dùng scheduler đã bị hủy hoặc có clock cũ, gây flaky phụ thuộc thứ tự chạy JUnit. Rule có `finished()` bảo đảm trả lại Main thật. Không tạo nhiều rules cùng set/reset Main trong cùng test nếu không hiểu thứ tự áp dụng.

## 11. Kiểm thử Cold Flow hữu hạn

### 11.1. Cold Flow bắt đầu làm việc khi collect

`Flow` tạo bằng `flow { ... }` thường là **cold**: mỗi collector bắt đầu execution riêng. Không gọi `collect` thì body không tự chạy.

```kotlin
package com.example.notes.flow

import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow

fun noteSource(): Flow<String> = flow {
    emit("Local")
    delay(300)
    emit("Remote")
}
```

### 11.2. Test finite Flow bằng toList

```kotlin
package com.example.notes.flow

import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class ColdFlowTest {

    @Test
    fun finiteFlowEmitsLocalThenRemote() = runTest {
        val items = noteSource().toList()

        assertEquals(
            listOf("Local", "Remote"),
            items
        )
        assertEquals(300L, testScheduler.currentTime)
    }
}
```

`toList()` chỉ hoàn tất khi nguồn Flow **kết thúc**. Dùng nó trực tiếp với `StateFlow` hoặc `SharedFlow` không kết thúc sẽ làm test treo/timeout. Để lấy một số phần tử của Flow dài vô hạn, dùng `take(n).toList()` hoặc collector trong `backgroundScope`.

### 11.3. first, take và single

| Operator | Ý nghĩa kiểm thử | Rủi ro |
| --- | --- | --- |
| `first()` | Chờ và trả phần tử đầu tiên rồi cancel producer | Không chứng minh các phần tử tiếp theo |
| `take(3).toList()` | Thu ba phần tử rồi kết thúc collector | Có thể treo nếu stream không bao giờ phát đủ 3 |
| `single()` | Yêu cầu Flow có đúng một phần tử và kết thúc | Sai với hot/infinite Flow |
| `toList()` | Thu hết phần tử đến khi complete | Không dùng trực tiếp cho Flow vô hạn |
| `count()` | Đếm emissions của finite Flow | Cũng treo nếu nguồn không kết thúc |

### 11.4. Mỗi collector có thể khởi chạy lại upstream

```kotlin
@Test
fun coldFlowRunsAgainPerCollector() = runTest {
    var subscriptions = 0

    val source = flow {
        subscriptions++
        emit(subscriptions)
    }

    assertEquals(1, source.first())
    assertEquals(2, source.first())
    assertEquals(2, subscriptions)
}
```

Snippet trên nằm trong class test với imports `kotlinx.coroutines.flow.flow` và `first`. Đây là hành vi cold Flow, không phải do scheduler có lỗi hoặc “Room tự duplicate writes”. Nếu muốn share upstream, cần cơ chế `shareIn/stateIn` với lifetime và lifecycle rõ.

## 12. Thu thập Flow liên tục mà không treo test

### 12.1. Vấn đề với flow không kết thúc

`Room DAO.observeNotes(): Flow<List<Note>>`, `MutableStateFlow` và `MutableSharedFlow` thường không có sự kiện complete trong suốt lifetime UI. Viết:

```kotlin
@Test
fun hangs() = runTest {
    val state = MutableStateFlow(0)
    state.toList() // Không hoàn tất -> runTest timeout.
}
```

không phải cách kiểm thử đúng. Cần collector sống trong một scope được **hủy khi test kết thúc**.

### 12.2. backgroundScope + UnconfinedTestDispatcher

```kotlin
package com.example.notes.flow

import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class ContinuousFlowTest {

    @Test
    fun continuousCollectorReceivesUpdates() = runTest {
        val raw = MutableSharedFlow<Int>()
        val scores = raw.map { it * 10 }

        val items = mutableListOf<Int>()

        // Collector được start ngay, trước khi emit(1).
        backgroundScope.launch(
            UnconfinedTestDispatcher(testScheduler)
        ) {
            scores.toList(items)
        }

        raw.emit(1)
        raw.emit(2)
        raw.emit(3)

        assertEquals(listOf(10, 20, 30), items)
        // Collector được tự hủy khi runTest kết thúc.
    }
}
```

**Hai nguyên tắc:**
- `backgroundScope` được `runTest` cancel khi kết thúc; các coroutine **không kết thúc** không làm treo test.
- `UnconfinedTestDispatcher(testScheduler)` làm collector **đăng ký kịp thời**, tránh mất emission đầu của `SharedFlow(replay=0)`.

### 12.3. Có thể dùng StandardTestDispatcher không?

Có, nhưng cần chạy subscription trước khi gửi:

```kotlin
val items = mutableListOf<Int>()
backgroundScope.launch(StandardTestDispatcher(testScheduler)) {
    scores.toList(items)
}
runCurrent() // Đảm bảo subscribe xong ở T0.
raw.emit(1)
runCurrent() // Cho collector resume và xử lý.
assertEquals(listOf(10), items)
```

Đoạn snippet chạy bên trong `runTest` và cần imports phù hợp. Với `MutableSharedFlow` không buffer/replay, `emit` có thể suspend cho tới khi subscriber nhận nên `runCurrent` sau emit đôi khi không cần; thêm explicit scheduler tick để thể hiện contract, không phụ thuộc tình cờ eager execution.

### 12.4. Vì sao không dùng runTest's foreground scope cho collector vô hạn?

Nếu child `launch { state.collect() }` thuộc scope chính mà không được hủy, `runTest` sẽ đợi nó kết thúc và có thể timeout. `backgroundScope` là công cụ được thiết kế cho các consumer dài hạn, tự cancel khi kết thúc. Nếu muốn tự kiểm soát hơn, giữ `Job` và `cancelAndJoin` đúng lúc.

## 13. Kiểm thử StateFlow: trạng thái hiện tại và conflation

### 13.1. StateFlow không phải event log

`StateFlow` luôn có `value` hiện tại. Những lần cập nhật nhanh:

```kotlin
val state = MutableStateFlow(0)
state.value = 1
state.value = 2
state.value = 3
```

Một collector chậm **không được đảm bảo nhận 0,1,2,3**. Nó có thể chỉ thấy 0 và 3. Đó là **conflation**, không phải bug của `TestCoroutineScheduler`.

### 13.2. Test giá trị hiện tại (ưu tiên khi contract là UI state)

```kotlin
package com.example.notes.flow

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class StateFlowValueTest {

    @Test
    fun latestStateIsWhatUiShouldRender() = runTest {
        val state = MutableStateFlow("Empty")

        state.value = "Editing"
        state.value = "Saved"

        assertEquals("Saved", state.value)
    }
}
```

Với ViewModel, sau khi cho scheduler chạy một mốc, assert `viewModel.uiState.value` là cách test hợp lý nếu không cần quan sát tất cả bước trung gian.

### 13.3. Test conflation có kiểm soát

```kotlin
package com.example.notes.flow

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class StateFlowConflationTest {

    @Test
    fun slowCollectorCanSkipIntermediateValues() = runTest {
        val state = MutableStateFlow(0)
        val seen = mutableListOf<Int>()

        backgroundScope.launch(
            StandardTestDispatcher(testScheduler)
        ) {
            state.toList(seen)
        }

        runCurrent()
        assertEquals(listOf(0), seen)

        // Collector chưa được scheduler cho resume giữa hai cập nhật.
        state.value = 1
        state.value = 2
        runCurrent()

        assertEquals(2, state.value)
        assertEquals(listOf(0, 2), seen)
    }
}
```

Test trên kiểm chứng một **interleaving có chủ ý**: vì collector chưa resume sau value=1, nó quan sát giá trị cuối 2. Đừng bắt mọi ViewModel test phải assert emission trung gian của StateFlow khi UI chỉ cần render state mới nhất.

### 13.4. StateFlow lọc giá trị bằng equality

`MutableStateFlow` không emit lại nếu value mới `equals` với value cũ. Khi test immutable UI state:
- Dùng `data class` và cập nhật bằng `copy(...)` để đảm bảo state mới.
- Tránh mutate tại chỗ một mutable list rồi gán lại cùng instance; UI/Flow có thể không nhận sự khác biệt như mong đợi.
- Tách **one-off event** (navigation/snackbar) khỏi persistent UI state nếu cần quản lý delivery khác.

### 13.5. StateFlow.value không chứng minh repository đã persist

Ví dụ UI state `Saved` chỉ đáng tin nếu ViewModel đặt nó **sau khi** `repository.save(...)` thực sự thành công. Test fake repository phải quan sát lời gọi lưu và kết quả; đừng chỉ assert một Boolean UI bị set trước khi I/O hoàn tất.

## 14. SharedFlow: replay, subscriber và rủi ro mất event

### 14.1. SharedFlow không có sẵn giá trị hiện tại

`MutableSharedFlow<T>(replay = 0)` mặc định **không replay** sự kiện cho collector đến sau. Nếu:

```kotlin
val events = MutableSharedFlow<String>(replay = 0)
events.emit("Note saved")
// Collector tạo SAU emit có thể không nhận sự kiện trên.
```

thì sự kiện có thể đã bị bỏ vì lúc emit chưa có subscriber. Test phải xác định **mục đích nghiệp vụ**:
- Nếu muốn quan sát **trạng thái** “đã lưu hay chưa”, dùng `StateFlow` hoặc lưu bền vững trong Room.
- Nếu muốn one-off event như Snackbar “Đã sao chép”, dùng `SharedFlow`/`Channel` nhưng phải thiết kế replay/buffer/lifecycle phù hợp.
- Nếu muốn lưu command sync chưa xử lý, **không dùng SharedFlow làm nguồn sự thật**: Room outbox bền vững là bắt buộc.

### 14.2. Test có subscriber trước emission

```kotlin
package com.example.notes.flow

import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class SharedFlowTest {

    @Test
    fun subscriberObservesOneOffEvent() = runTest {
        val events = MutableSharedFlow<String>(replay = 0)
        val received = mutableListOf<String>()

        backgroundScope.launch(
            UnconfinedTestDispatcher(testScheduler)
        ) {
            events.toList(received)
        }

        events.emit("SAVED")
        assertEquals(listOf("SAVED"), received)
    }
}
```

### 14.3. Test event bị bỏ khi chưa có subscriber

```kotlin
@Test
fun replayZeroDoesNotReplayOldEvent() = runTest {
    val events = MutableSharedFlow<String>(replay = 0)

    // Chưa có collector. Emit không được lưu lại.
    events.emit("OLD")

    val seen = mutableListOf<String>()
    backgroundScope.launch(
        UnconfinedTestDispatcher(testScheduler)
    ) {
        events.toList(seen)
    }

    assertEquals(emptyList<String>(), seen)

    events.emit("NEW")
    assertEquals(listOf("NEW"), seen)
}
```

Đoạn snippet nằm trong test class có `@OptIn(ExperimentalCoroutinesApi::class)` và imports ở mục 14.2. Với sự kiện cần bền vững, cách sửa không phải chỉ tăng `replay` vô hạn: phải quản lý **consumption/acknowledgement** ở tầng phù hợp.

### 14.4. subscriptionCount giúp test subscriber đã sẵn sàng

`MutableSharedFlow.subscriptionCount` cung cấp `StateFlow<Int>` về số active subscribers. Khi dùng Standard dispatcher, có thể:

```kotlin
backgroundScope.launch(
    StandardTestDispatcher(testScheduler)
) {
    events.collect { /* ... */ }
}
runCurrent()
assertEquals(1, events.subscriptionCount.value)
```

Khi collector bị cancel và scheduler chạy việc cleanup, subscriptionCount giảm. Đây là tín hiệu hữu ích để test **lúc nào một hot Flow có người nhận**, không phải bằng chứng sự kiện đã được xử lý thành công bởi Repository.

### 14.5. Buffer và replay có trade-off

| Cấu hình | Hành vi ý nghĩa | Cảnh báo |
| --- | --- | --- |
| `replay=0`, không buffer | Subscriber đến sau không nhận event cũ | Có thể mất UI event khi screen chưa collect |
| `replay=1` | Subscriber mới nhận giá trị cuối | Có thể xử lý lại navigation/snackbar khi recreate |
| `extraBufferCapacity>0` | Có chỗ đệm cho subscriber chậm | Không thay durable queue; khi không có subscriber, extra buffer không tạo replay |
| `onBufferOverflow` | Quyết định drop/suspend khi buffer đầy | Có thể bỏ event nếu policy không phù hợp |

Đối với operation R1 cần sync chắc chắn, dùng Room outbox và WorkManager; `SharedFlow` chỉ là **tín hiệu đánh thức UI** hoặc event transient theo policy.

## 15. stateIn, SharingStarted.WhileSubscribed và subscriber lifecycle

### 15.1. stateIn biến cold Flow thành hot StateFlow

Một ViewModel thường có:

```kotlin
val uiState = repository.observeNotes()
    .map { notes -> NotesUiState.Ready(notes) }
    .stateIn(
        scope = viewModelScope,
        started = SharingStarted.WhileSubscribed(5_000),
        initialValue = NotesUiState.Loading
    )
```

Đây là **snippet kiến trúc**; `observeNotes`, `NotesUiState` và imports thuộc ứng dụng thật. Điểm kiểm thử chính:
- `stateIn` bắt đầu ở `initialValue`.
- `SharingStarted.WhileSubscribed(stopTimeoutMillis)` chỉ chạy upstream theo subscriber và có thể chờ trước khi stop.
- Khi không có subscriber, upstream có thể **chưa chạy**.
- Chỉ assert `uiState.value` sau `advanceUntilIdle` mà không có collector có thể thấy mãi `Loading`.
- `stateIn` sinh shared long-running job; dùng `backgroundScope` hoặc lifecycle owner được cleanup đúng.

### 15.2. Test stop timeout ở mốc 500 ms ảo

```kotlin
package com.example.notes.flow

import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class StateInLifecycleTest {

    @Test
    fun upstreamStopsAfterLastSubscriberAndTimeout() = runTest {
        var activeSources = 0

        val source = flow {
            activeSources++
            try {
                emit("From source")
                awaitCancellation() // Simulate an infinite upstream.
            } finally {
                activeSources--
            }
        }

        val shared = source.stateIn(
            scope = backgroundScope,
            started = SharingStarted.WhileSubscribed(
                stopTimeoutMillis = 500
            ),
            initialValue = "Not loaded"
        )

        assertEquals("Not loaded", shared.value)
        assertEquals(0, activeSources)

        val collector = backgroundScope.launch(
            UnconfinedTestDispatcher(testScheduler)
        ) {
            shared.collect { /* Keep subscription active. */ }
        }

        runCurrent()
        assertEquals("From source", shared.value)
        assertEquals(1, activeSources)

        // User leaves screen; subscription disappears.
        collector.cancel()
        runCurrent()

        advanceTimeBy(499)
        runCurrent()
        assertEquals(1, activeSources)

        advanceTimeBy(1)
        runCurrent()
        assertEquals(0, activeSources)
    }
}
```

**Giải thích:** `stopTimeoutMillis=500` là giá trị minh họa để test trong vài bước virtual. Với sample ViewModel thực tế dùng 5.000 ms, thay mốc tương ứng. Không dùng `advanceUntilIdle()` trước khi assert thời điểm 499 ms; lệnh đó có thể tua tới 500 ms và mất mục tiêu kiểm chứng.

### 15.3. Collector mới sau timeout

`WhileSubscribed` có thể restart upstream khi có subscriber mới. Nếu Repository cung cấp cold Flow có side effects, subscription mới có thể chạy truy vấn/HTTP thêm lần nữa. Đặt state ở Room (nguồn sự thật) và kiểm soát backend fetch thay vì coi `stateIn` bảo đảm “chỉ chạy upstream một lần cho mọi phiên UI”.

### 15.4. Khi nào test chỉ cần StateFlow.value?

Nếu mục tiêu là “UI cuối cùng hiển thị ba note”, assert `uiState.value` sau khi subscription đã hoạt động và scheduler chạy đủ. Chỉ test **toàn bộ emissions theo thứ tự** khi đó là contract cần thiết; `StateFlow` conflated nên không nên kiểm tra mọi transient state trừ khi bạn chủ động điều khiển scheduler để có các lần collect riêng.

## 16. Kiểm thử debounce: chỉ lưu sau khi ngừng gõ

### 16.1. Bài toán autosave

Người dùng đang sửa note `A/N01` và nhập:

| Virtual time | Giá trị editor | Thời gian kể từ lần sửa gần nhất | Có persist chưa? |
| ---: | --- | ---: | --- |
| 0 ms | `K` | 0 | Chưa |
| 200 ms | `Ko` | 0 | Chưa |
| 400 ms | `Kotlin` | 0 | Chưa |
| 899 ms | `Kotlin` | 499 ms | Chưa |
| 900 ms | `Kotlin` | 500 ms | **Có, đúng một lần** |

Đây là **dữ kiện độc lập của ví dụ**, không phải một ca đã chạy trên emulator. Mốc thời gian mô tả chính sách `debounce(500)`. Người học cần phân biệt input events được xử lý trên scheduler với thời điểm Room có thể commit trong app thật.

### 16.2. Flow debounce cơ bản

```kotlin
package com.example.notes.flow

import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.debounce

@OptIn(FlowPreview::class)
fun debouncedDrafts(
    editorChanges: Flow<String>
): Flow<String> = editorChanges.debounce(500)
```

Nếu source gửi "K", "Ko", "Kotlin" cách nhau 200 ms, `debounce(500)` sẽ chỉ emit "Kotlin" sau khoảng 500 ms **không có giá trị mới**. Một cold Flow **kết thúc sớm** có thể phát phần tử cuối ngay khi complete, nên test stream finite và hot flow không kết thúc có semantics cần phân biệt.

### 16.3. Test debounce với SharedFlow vô hạn

```kotlin
package com.example.notes.flow

import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class, FlowPreview::class)
class DraftDebounceTest {

    @Test
    fun savesOnlyLastValueAtT900() = runTest {
        val changes = MutableSharedFlow<String>()
        val saved = mutableListOf<String>()

        // Eager collector để nhận event từ T0.
        backgroundScope.launch(
            UnconfinedTestDispatcher(testScheduler)
        ) {
            changes.debounce(500).collect { saved += it }
        }

        changes.emit("K")     // T0
        runCurrent()

        advanceTimeBy(200)
        runCurrent()
        changes.emit("Ko")    // T200
        runCurrent()

        advanceTimeBy(200)
        runCurrent()
        changes.emit("Kotlin") // T400
        runCurrent()

        advanceTimeBy(499)     // T899
        runCurrent()
        assertEquals(emptyList<String>(), saved)

        advanceTimeBy(1)       // T900
        runCurrent()
        assertEquals(listOf("Kotlin"), saved)

        assertEquals(900L, testScheduler.currentTime)
    }
}
```

**Giải thích:** `MutableSharedFlow` không kết thúc, tránh semantics “emit giá trị cuối khi upstream complete”. Collector được `backgroundScope` quản lý để test tự cancel. Sau mỗi emission có `runCurrent` giúp test cho coroutine chuyển tiếp `debounce` kịp đăng ký timer. Lưu ý `debounce` là operator có thể dùng channel/coroutine nội bộ; khi kiểm thử cần giữ mọi coroutine bên trong trên scheduler chung như code trên.

### 16.4. Phân biệt debounce với throttle và delay cố định

- **Debounce(500):** Chỉ phát sau khi input yên 500 ms; giá trị trước bị thay.
- **Throttle:** Chọn tối đa một giá trị trong cửa sổ thời gian theo chính sách; không giống debounce.
- **Delay(500) cho từng event:** Mỗi event có timer riêng, có thể gây ba lần save.
- **Conflate:** Bỏ trung gian khi collector chậm, không có nghĩa “đợi user ngừng gõ 500 ms”.

Test không nên chỉ assert “cuối cùng saved=Kotlin” sau `advanceUntilIdle`; như vậy có thể bỏ qua lỗi **save quá sớm** hoặc **save nhiều lần**. Cần assert số lần ghi và nội dung ở **T899/T900**.

### 16.5. Autosave thực tế cần chính sách khi đóng editor

Nếu người dùng đóng màn hình trước T900:
- Hệ thống có thể cancel collector/Job theo lifecycle.
- Nếu văn bản cần không bị mất, cần quyết định **flush ngay khi rời** hoặc lưu bản nháp vào Room trong một cơ chế bền hơn.
- Debounce **không tự bảo đảm** lưu được dữ liệu khi process bị kill.
- Đừng coi `delay` scheduler ảo là thay thế cho kiểm thử Room transaction.
- Trong app nhiều tài khoản, state draft phải gắn `accountId/noteId`; callback cũ không lưu A/N01 vào B/N01 sau khi đổi account.

## 17. Test combine, mapLatest, retryWhen và timeout

### 17.1. combine hai nguồn StateFlow

Giả sử màn ghi chú hiển thị nội dung hiện có và trạng thái mạng:

```kotlin
package com.example.notes.flow

import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine

data class SyncBanner(
    val title: String,
    val online: Boolean
)

fun syncBanner(
    noteTitle: StateFlow<String>,
    networkOnline: StateFlow<Boolean>
): Flow<SyncBanner> = combine(
    noteTitle,
    networkOnline
) { title, online ->
    SyncBanner(title = title, online = online)
}
```

Test:

```kotlin
package com.example.notes.flow

import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class CombineFlowTest {

    @Test
    fun bannerReflectsNewestTitleAndConnectivity() = runTest {
        val title = MutableStateFlow("Kotlin")
        val online = MutableStateFlow(false)

        val seen = mutableListOf<SyncBanner>()

        backgroundScope.launch(
            UnconfinedTestDispatcher(testScheduler)
        ) {
            syncBanner(title, online).toList(seen)
        }

        assertEquals(
            SyncBanner("Kotlin", false),
            seen.last()
        )

        online.value = true
        assertEquals(
            SyncBanner("Kotlin", true),
            seen.last()
        )

        title.value = "Compose"
        assertEquals(
            SyncBanner("Compose", true),
            seen.last()
        )
    }
}
```

**Điều cần chú ý:** `combine` có thể **conflate các trạng thái trung gian** nếu nhiều source đổi trước lúc collector được chạy. Test trên cố tình cho collector chạy eager và assert sau từng thay đổi; trong một test UI bình thường có thể chỉ cần assert giá trị cuối.

### 17.2. mapLatest và hủy công việc cũ

Một chức năng gợi ý tiêu đề khi user gõ có thể dùng:

```kotlin
fun suggestions(query: Flow<String>): Flow<String> =
    query.mapLatest { text ->
        delay(300)
        "Gợi ý cho: " + text
    }
```

**Snippet cần imports** `kotlinx.coroutines.flow.mapLatest`, `kotlinx.coroutines.delay` và Flow. `mapLatest` (FlowPreview/ExperimentalCoroutinesApi tùy phiên bản) **hủy transformation trước** khi có query mới. Test đúng phải phát "K", rồi "Ko" trước mốc 300, rồi "Kotlin", sau đó chứng minh chỉ có gợi ý cuối được emit. Kết quả cũ có thể đã tới backend trong network thật; cancellation ở client không tự rollback server.

### 17.3. retryWhen với thời gian ảo

```kotlin
package com.example.notes.flow

import java.io.IOException
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.retryWhen

class RetryableNoteSource {
    var attempts = 0
        private set

    fun load(): Flow<String> = flow {
        attempts++
        if (attempts < 3) {
            throw IOException("Simulated offline")
        }
        emit("ACK")
    }.retryWhen { error, attempt ->
        if (error is IOException && attempt < 2) {
            delay(100)
            true
        } else {
            false
        }
    }
}
```

Test:

```kotlin
package com.example.notes.flow

import kotlinx.coroutines.flow.single
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class RetryFlowTest {
    @Test
    fun retriesTwiceBeforeSuccess() = runTest {
        val source = RetryableNoteSource()

        assertEquals("ACK", source.load().single())
        assertEquals(3, source.attempts)
        assertEquals(200L, testScheduler.currentTime)
    }
}
```

**Phạm vi:** Đoạn này test **Flow retry logic** với lỗi `IOException` và backoff cố định. Retry HTTP trong ứng dụng thật còn cần response code policy, exponential backoff, idempotency và retry durability do WorkManager; test scheduler không làm cho server đã commit request trở nên “chưa commit”.

### 17.4. withTimeout trong test

```kotlin
package com.example.notes.testing

import kotlinx.coroutines.TimeoutCancellationException
import kotlinx.coroutines.delay
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.withTimeout
import org.junit.Assert.assertTrue
import org.junit.Test

class TimeoutTest {
    @Test
    fun operationTimesOutAt200VirtualMs() = runTest {
        var gotTimeout = false

        try {
            withTimeout(200) {
                delay(201)
            }
        } catch (_: TimeoutCancellationException) {
            gotTimeout = true
        }

        assertTrue(gotTimeout)
        assertTrue(testScheduler.currentTime >= 200L)
    }
}
```

Nếu timeout chạy trên dispatcher thật, test có thể đợi wall-clock; nếu thiết kế cần test thời gian chính xác, inject dispatcher/clock trước.

### 17.5. retryWhen không retry CancellationException như network error

Không nên catch mọi `Throwable` rồi retry vô hạn, bởi cancellation do người dùng rời screen hoặc account logout là **ý định dừng công việc**. Trong code production, lọc loại lỗi có thể thử lại; ném lại `CancellationException` khi catch tổng quát và giữ Room outbox theo policy nếu tác vụ chưa ACK.

## 18. Turbine: một DSL hữu ích để test emissions

### 18.1. Khi nào nên dùng Turbine?

Thư viện `app.cash.turbine` bổ sung:
- `flow.test { awaitItem(); awaitComplete() }`;
- `awaitError()`;
- `testIn(backgroundScope)` cho nhiều stream;
- `expectNoEvents()`/`cancelAndIgnoreRemainingEvents()` theo phiên bản;
- phát hiện **unconsumed events** nếu kết thúc test mà chưa đọc/cancel đúng.

Không bắt buộc Turbine cho test giá trị `StateFlow.value`. Dùng khi contract cần kiểm tra emission order, completion hoặc error của Flow.

### 18.2. Test cold Flow có delay bằng Turbine

```kotlin
package com.example.notes.flow

import app.cash.turbine.test
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class TurbineFlowTest {

    @Test
    fun finiteFlowEmitsAtT0AndT100() = runTest {
        val scheduler = testScheduler

        flow {
            emit("Local")
            delay(100)
            emit("Remote")
        }.test {
            assertEquals("Local", awaitItem())

            scheduler.advanceTimeBy(100)
            scheduler.runCurrent()

            assertEquals("Remote", awaitItem())
            awaitComplete()
        }
    }
}
```

**Điểm hay bị bỏ qua:** Turbine có **wall-clock timeout** riêng để tránh chờ event mãi, khác thời gian ảo `TestCoroutineScheduler`. `awaitItem` không tự làm scheduler của coroutine đang chờ tùy ý tăng lên mốc xa khi producer không được chạy; hãy điều khiển clock rõ khi test timing.

### 18.3. testIn khi cùng lúc theo dõi nhiều flows

```kotlin
package com.example.notes.flow

import app.cash.turbine.testIn
import app.cash.turbine.turbineScope
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class TurbineMultipleFlowTest {
    @Test
    fun twoStreamsCanBeAssertedTogether() = runTest {
        turbineScope {
            val titles = flowOf("N01").testIn(backgroundScope)
            val statuses = flowOf("PENDING").testIn(backgroundScope)

            assertEquals("N01", titles.awaitItem())
            titles.awaitComplete()

            assertEquals("PENDING", statuses.awaitItem())
            statuses.awaitComplete()
        }
    }
}
```

Với `testIn`, cần:
- `awaitComplete/awaitError` khi nguồn hữu hạn; hoặc
- `cancel/cancelAndIgnoreRemainingEvents` khi nguồn vô hạn; hoặc
- `backgroundScope` để coroutine collector không giữ test sống vô hạn.

Nếu test kết thúc mà event chưa đọc, Turbine có thể fail bằng unconsumed events. Đây là tín hiệu hữu ích, không phải thứ cần tắt để test xanh.

### 18.4. Không dùng Turbine thay việc mô hình hóa chính xác

Turbine giúp quan sát Flow, nhưng:
- Không biết HTTP đã ACK R1.
- Không biết Room transaction đã commit nếu bạn chỉ mock Flow phát `Saved`.
- Không thay permission/device lifecycle.
- Không tua thời gian của coroutine chạy trên `Dispatchers.IO` thật.
- Không chứng minh UI Compose đã render đúng nhãn.

Khi có một test flaky, trước tiên kiểm tra **collector đã subscribe chưa, scheduler chung chưa, deadline ảo đã chạy chưa**, chứ không đổi bừa Turbine timeout từ 3 giây lên 30 giây.

## 19. Cancellation, Job và backgroundScope

### 19.1. Unit test hủy child Job

```kotlin
package com.example.notes.testing

import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class CancellationTest {

    @Test
    fun cancelledJobRunsFinallyWhenSchedulerCanRun() = runTest {
        var released = 0

        val job = backgroundScope.launch {
            try {
                awaitCancellation()
            } finally {
                released++
            }
        }

        runCurrent()   // Cho coroutine thực sự bắt đầu.
        job.cancel()
        runCurrent()   // Cho cancellation/finally chạy.

        assertTrue(job.isCancelled)
        assertEquals(1, released)
    }
}
```

**Giới hạn:** Test này cho thấy `finally` chạy khi coroutine được cancel **bình thường trong test process**. Nó **không** chứng minh `finally`/`Service.onDestroy` chạy nếu Android kill toàn bộ process. Những dữ liệu quan trọng cần Room/transaction bền vững từ trước.

### 19.2. backgroundScope và child test scope khác nhau

| Scope | runTest chờ hoàn tất? | Hành vi khi test kết thúc |
| --- | --- | --- |
| Test body và child `launch` thông thường | Có, theo structured concurrency | Phải hoàn tất/hủy; exception được report |
| `backgroundScope.launch` | Không cần tự kết thúc | Được cancel khi runTest kết thúc |
| `GlobalScope.launch` | Không thuộc quản lý runTest | Có thể leak giữa các tests; tránh |
| `viewModelScope` | Ngoài runTest scope nhưng dùng Main TestDispatcher | Phải quản lý lifecycle/cancel khi phù hợp |
| Worker/scheduler của Android thật | Ngoài scheduler ảo nếu chưa inject | Dùng WorkManager/Android integration tests riêng |

### 19.3. Hủy parent không có nghĩa network rollback

Nếu fake repository báo “đã gửi HTTP” lúc T100, sau đó test hủy Job ở T150:
- Child có thể bị cancel và không cập nhật UI.
- Nhưng backend **có thể** đã nhận request.
- Kiểm thử offline sync phải giữ operation ID ổn định và ACK policy.
- Đừng assert “server chưa nhận” chỉ vì `job.isCancelled`.

### 19.4. Test exception từ child, không nuốt để cho qua

`runTest` ghi nhận uncaught exceptions của child. Nếu callback ngoại vi làm ném `IllegalStateException`:
- Test có thể fail ở cuối `runTest` ngay cả khi assertion giữa test đã chạy.
- Đây là lợi ích so với job nằm ngoài scope test và lỗi bị log âm thầm.
- Nếu lỗi được kỳ vọng, xử lý bằng test assertion/catch cụ thể hoặc dùng `Deferred.await` đúng contract.
- Không gọi `runCatching { ... }` trên mọi job rồi nuốt `CancellationException`.

## 20. Room Flow: kiểm thử logic fake và database thật tách biệt

### 20.1. Đầu tiên test ViewModel với fake Room output

Trong unit test, một fake repository có thể phát `MutableStateFlow<List<Note>>`:
- ViewModel nhận thay đổi và tạo UI state;
- Có thể điều khiển mọi event bằng `TestCoroutineScheduler`;
- Không cần thiết bị Android;
- Không chứng minh Room SQL/invalidation transaction hoạt động.

Phần logic này nên chạy trong `src/test`, dùng Fake source và MainDispatcherRule.

### 20.2. Với Room thật, scheduler ảo không điều khiển SQLite

Room sử dụng database I/O và dispatchers/executors riêng theo configuration. `advanceUntilIdle` của test **không tự chạy mọi transaction/observer nội bộ** nếu chúng không nằm trên cùng TestScheduler. Vì vậy một test kiểu:

```kotlin
dao.insert(note) // suspend DAO
advanceUntilIdle()
assertEquals(..., latestFakeValue)
```

không đúng nếu bạn đang giả mọi Room invalidation được điều khiển bởi scheduler ảo. Test Room bằng **instrumentation**, database in-memory và operations suspend/Flow thực sự, dùng `first` hoặc điều kiện await phù hợp.

### 20.3. Room entity, DAO, database dùng trong bài

```kotlin
package com.example.notes.storage

import androidx.room.Dao
import androidx.room.Database
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.RoomDatabase
import kotlinx.coroutines.flow.Flow

@Entity(primaryKeys = ["accountId", "noteId"])
data class NoteRow(
    val accountId: String,
    val noteId: String,
    val title: String
)

@Dao
interface NoteRowDao {
    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsert(row: NoteRow)

    @Query(
        "SELECT * FROM NoteRow WHERE accountId = :accountId " +
            "ORDER BY noteId ASC"
    )
    fun observeByAccount(accountId: String): Flow<List<NoteRow>>
}

@Database(
    entities = [NoteRow::class],
    version = 1,
    exportSchema = false
)
abstract class NoteTestDatabase : RoomDatabase() {
    abstract fun notes(): NoteRowDao
}
```

Đây là **database học tập riêng**. Nếu ứng dụng thật đã có Room schema/version/migration, không thay version của database sản phẩm bằng 1; dùng database thật hoặc cấu hình test riêng và MigrationTestHelper khi kiểm tra nâng version.

### 20.4. Instrumentation test xác nhận account isolation

```kotlin
package com.example.notes.storage

import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class RoomFlowIntegrationTest {

    @Test
    fun accountAIsNotMixedWithAccountB() = runTest {
        val context =
            ApplicationProvider.getApplicationContext<Context>()

        val db = Room.inMemoryDatabaseBuilder(
            context, NoteTestDatabase::class.java
        ).build()

        try {
            val dao = db.notes()

            dao.upsert(
                NoteRow("A", "N01", "Kotlin của A")
            )
            dao.upsert(
                NoteRow("B", "N01", "Room của B")
            )

            val notesA = dao.observeByAccount("A").first()
            val notesB = dao.observeByAccount("B").first()

            assertEquals(
                listOf("Kotlin của A"),
                notesA.map { it.title }
            )
            assertEquals(
                listOf("Room của B"),
                notesB.map { it.title }
            )
        } finally {
            db.close()
        }
    }
}
```

**Điều test kiểm chứng:** SQL query Room được execute thực với dữ liệu A/B và Flow trả các bản ghi theo owner. Nó **không** xác nhận backend auth, không mô phỏng process death và không thay test UI Compose. `runTest` ở đây là coroutine test harness để gọi suspend DAO; Room I/O vẫn có thể sử dụng thread/executor thật.

### 20.5. Room observe liên tục và invalidation

Khi cần xác minh **Flow emits sau insert/update**:
- Start collector trước thao tác; dùng Turbine hoặc `backgroundScope`.
- Dùng suspend DAO API để chờ insert/update hoàn tất.
- Không giả tất cả Room emissions đều xảy ra ngay tại một `runCurrent`.
- Có thể đợi event bằng `awaitItem` với timeout phù hợp và xác minh dữ liệu.
- Đóng Room database ở `finally` của integration test, không đóng singleton ứng dụng thật từ một ViewModel.

## 21. WorkManager: test scheduling và scheduler coroutine là hai cơ chế

### 21.1. Phân biệt TestCoroutineScheduler với WorkManager TestDriver

| Công cụ | Điều nó điều khiển | Không điều khiển |
| --- | --- | --- |
| `TestCoroutineScheduler` | Coroutine tasks/delay trên TestDispatcher | JobScheduler, OS network, real worker runtime |
| `WorkManagerTestInitHelper` | Test WorkManager configuration | Time ảo của coroutine tùy ý nếu không inject |
| `TestDriver` | Đánh dấu constraints/delay/period met trong WorkManager tests theo contract | Backend ACK, SQLite transaction chính xác |
| Fake Worker/Repository | HTTP/outbox result định trước | Scheduling OS thật |
| Android integration test | Worker wiring/DI, DB và lifecycle thật | Không thay test JVM logic time ảo |

**Không** khẳng định `advanceTimeBy(10_000)` của kotlinx-coroutines-test sẽ tự làm WorkManager chạy một task có initial delay 10 giây. WorkManager test APIs có driver/scheduler cơ chế riêng. Nếu Worker gọi vào Repository có delay nội bộ, inject dispatcher để kiểm logic riêng.

### 21.2. Test planning cho offline outbox

Giả định `R1` thuộc A/N01:
1. Room commit note và operation `R1=PENDING`.
2. Worker được enqueue với `NetworkType.CONNECTED`.
3. TestDriver mô phỏng network constraint được thỏa.
4. Fake HTTP trả `503` → Worker quyết định `Result.retry()` theo policy; R1 vẫn pending.
5. Driver cho phép vòng chạy tiếp theo theo test API.
6. Fake HTTP trả ACK của **cùng R1** → Room transaction mark `ACKED`.
7. Assert không gửi bằng token account B sau logout/switch.

Phân biệt **worker scheduled** với **server đã xử lý thành công**. Virtual time hữu ích cho pure retry logic, còn WorkManager/Room/HTTP fake cần integration harness riêng.

### 21.3. WorkManager integration snippet (không phải toàn bộ test)

```kotlin
// Chạy trong Android instrumentation test với dependency
// androidx.work:work-testing và WorkManager được test-init.
val context =
    ApplicationProvider.getApplicationContext<Context>()

WorkManagerTestInitHelper.initializeTestWorkManager(
    context,
    Configuration.Builder().build()
)

val workManager = WorkManager.getInstance(context)
val testDriver = WorkManagerTestInitHelper.getTestDriver(context)

// Sau khi enqueue WorkRequest có ID:
checkNotNull(testDriver).setAllConstraintsMet(workRequest.id)
```

**Đây chỉ là snippet test setup:** Cần imports `androidx.work.Configuration`, `WorkManager`, `androidx.work.testing.WorkManagerTestInitHelper` và `ApplicationProvider`; `workRequest` phải được tạo/enqueue trước, đồng thời cấu hình WorkerFactory/DI, Executor và isolation phù hợp. Không tự copy vào project rồi tuyên bố test chạy được: WorkManager test API và phiên bản có contract riêng. Nếu WorkManager đang được Hilt/AndroidX Startup khởi tạo ở app test, phải cấu hình khởi tạo test đúng để không tạo hai instances.

### 21.4. Vì sao dùng fake API thay mạng thật?

Mạng thật gây flakiness do DNS, rate limits, auth expires và backend deploy; trong logic retry, test nên có fake responses `503→ACK` xác định được. Một integration suite riêng có thể chạy với server staging/test container, nhưng không thay thế unit test scheduler và không nên chứa user token/note data thật trong logs/CI.

## 22. Compose UI test clock khác coroutine test clock

### 22.1. Không nhầm hai đồng hồ

Compose UI tests có **test clock** để điều khiển frame, recomposition và animation khi chạy `ComposeTestRule`, ví dụ `mainClock.advanceTimeBy(...)`. `TestCoroutineScheduler` của `kotlinx-coroutines-test` điều khiển coroutines trên TestDispatcher.

Hai đồng hồ **không tự động là một**:
- Tua Compose clock không bảo đảm `delay` trong Repository trên TestDispatcher đã chạy.
- Tua `TestCoroutineScheduler` không bảo đảm Compose đã render/recompose xong và node semantics tree cập nhật.
- Với UI test, dùng `composeTestRule.waitForIdle()` và Compose test synchronization đúng API.
- Với ViewModel/Repository pure unit test, dùng `runTest` và testScheduler.
- Khi kết hợp, cần thiết kế test hook/DI rõ và đồng bộ đúng cả hai, không gọi `Thread.sleep` bừa.

### 22.2. Ví dụ Compose UI clock cho animation (minh họa)

```kotlin
// Trong Android Compose UI test đã có @get:Rule createComposeRule():
composeTestRule.mainClock.autoAdvance = false

// Trigger user event hoặc animation, rồi điều khiển frame clock.
composeTestRule.mainClock.advanceTimeBy(100)

// Để Compose xử lý các công việc UI được hỗ trợ.
composeTestRule.waitForIdle()
```

**Giới hạn:** Snippet không khai Composable/animation nên chưa phải một test UI hoàn chỉnh. Chỉ dùng để minh họa **Compose test clock**; không giả rằng nó thay thế test `debounce(500)` của ViewModel chạy trên `TestCoroutineScheduler`.

### 22.3. Compose + ViewModel + Flow

Một kiến trúc thông dụng:

```text
Room Flow -> Repository -> ViewModel StateFlow
                               |
                               v
                     collectAsStateWithLifecycle()
                               |
                               v
                         Compose semantics
```

Tách test theo khả năng quan sát:
- JVM unit test: Repository/Flow transform/StateFlow.value.
- Compose UI test: Render đúng label/text, onClick, loading/error/fallback.
- Android integration test: Room invalidation, lifecycle start/stop và WorkManager.
- End-to-end: Mạng/thiết bị thực, do suite có kiểm soát, thường ít hơn.

### 22.4. Những lỗi thường gặp khi test UI với Flow

- Collector chưa start vì Lifecycle đang STOPPED; cập nhật Flow nhưng UI không hiển thị cho tới STARTED.
- `SharingStarted.WhileSubscribed` chưa có subscriber nên upstream không chạy.
- Fake Flow emit trước khi UI bắt đầu collect và không có replay.
- Test gọi `advanceUntilIdle` trên scheduler A nhưng ViewModel chạy Main scheduler B.
- Test chờ Compose UI idle nhưng Repository đang chạy `Dispatchers.IO` thật và chưa trả.
- Animation/test clock dừng trong khi assertion chờ frame.

**Không chữa bằng Thread.sleep lâu hơn**; điều chỉnh lifecycle state, test scopes, dispatchers và test harness để có tín hiệu completion rõ.

## 23. Ví dụ tích hợp: AutoSaveCoordinator + FakeDraftStore

### 23.1. Bài toán cần kiểm chứng

Một màn hình note có thể nhận sự kiện user edit nhanh. Yêu cầu:
- Nếu user liên tiếp gõ, chỉ lưu **một lần** sau 500 ms không có thay đổi.
- Mỗi bản nháp phải có `accountId` và `noteId`, không chỉ text.
- Test không dùng Room/HTTP thật; fake lưu danh sách lời gọi để assert.
- Khi owner/coroutine bị cancel trước deadline, collector dừng và test phải nhận ra điều đó.
- Trong production, nếu cần bảo vệ draft trước process death, debounce phải đi cùng **thiết kế persistence khi rời editor**; coroutine trong RAM không thay durable autosave.

### 23.2. Tầng data và coordinator

Tạo `AutoSaveCoordinator.kt`:

```kotlin
package com.example.notes.autosave

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.launch

data class DraftWrite(
    val accountId: String,
    val noteId: String,
    val body: String
)

interface DraftStore {
    suspend fun persist(write: DraftWrite)
}

@OptIn(FlowPreview::class)
class AutoSaveCoordinator(
    ownerScope: CoroutineScope,
    private val store: DraftStore
) {
    // Demo: có buffer hữu hạn để tránh block callback UI.
    // Production phải định nghĩa policy khi buffer đầy.
    private val changes = MutableSharedFlow<DraftWrite>(
        extraBufferCapacity = 16
    )

    private val collectingJob: Job = ownerScope.launch {
        changes.debounce(500).collect { change ->
            store.persist(change)
        }
    }

    fun onTextChanged(
        accountId: String,
        noteId: String,
        body: String
    ) {
        // Demo không cho phép drop âm thầm khi buffer đã đầy.
        check(
            changes.tryEmit(
                DraftWrite(accountId, noteId, body)
            )
        ) {
            "Draft edit buffer is full"
        }
    }

    fun stopObserving() {
        collectingJob.cancel()
    }
}
```

**Một giới hạn quan trọng của demo:** `MutableSharedFlow(replay=0)` sẽ **không giữ edits khi chưa có subscriber**; `tryEmit` có thể trả true mà event đã bị bỏ nếu chưa có collector. Trong các test bên dưới, gọi `runCurrent()` **trước khi phát edit đầu tiên** để collector đăng ký. Với sản phẩm thật, dùng editor state/`StateFlow` hoặc một hàng đợi/suspend contract có bảo đảm cụ thể và persist draft theo lifecycle để không mất dữ liệu khi init/lifecycle chuyển đổi. `check(...)` làm lỗi khi buffer đầy dễ thấy trong bài, nhưng production phải chọn backpressure phù hợp, không crash UI vì user gõ nhanh.

### 23.3. Fake store với record calls

```kotlin
package com.example.notes.autosave

class RecordingDraftStore : DraftStore {
    val writes = mutableListOf<DraftWrite>()

    override suspend fun persist(write: DraftWrite) {
        writes += write
    }
}
```

Fake chỉ ghi in-memory, không thực thi Room transaction. Đây là chủ đích để test **đúng logic debounce** mà không phụ thuộc Android database executors.

### 23.4. Test đầy đủ ở 0/200/400/899/900 ms

```kotlin
package com.example.notes.autosave

import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class AutoSaveCoordinatorTest {

    @Test
    fun onlyLatestDraftIsPersistedAt900ms() = runTest {
        val fakeStore = RecordingDraftStore()
        val autoSave = AutoSaveCoordinator(
            ownerScope = backgroundScope,
            store = fakeStore
        )

        // Khởi động collector; nếu bỏ bước này SharedFlow
        // replay=0 có thể drop lần emit đầu.
        runCurrent()

        autoSave.onTextChanged("A", "N01", "K")       // T0
        runCurrent()

        advanceTimeBy(200)
        runCurrent()
        autoSave.onTextChanged("A", "N01", "Ko")      // T200
        runCurrent()

        advanceTimeBy(200)
        runCurrent()
        autoSave.onTextChanged("A", "N01", "Kotlin")  // T400
        runCurrent()

        advanceTimeBy(499)                            // T899
        runCurrent()
        assertEquals(0, fakeStore.writes.size)

        advanceTimeBy(1)                              // T900
        runCurrent()
        assertEquals(
            listOf(
                DraftWrite(
                    accountId = "A",
                    noteId = "N01",
                    body = "Kotlin"
                )
            ),
            fakeStore.writes
        )

        assertEquals(900L, testScheduler.currentTime)
    }
}
```

**Test chứng minh:** Với ba edits đã được fake Flow nhận đúng T0/T200/T400, chỉ có một `persist` ở T900 với account A/N01 và text cuối. Không chứng minh Room đã commit thật, và cũng không chứng minh draft an toàn nếu app bị OS kill trước T900.

### 23.5. Test hủy khi người dùng đóng editor

```kotlin
package com.example.notes.autosave

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertTrue
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class AutoSaveCancellationTest {

    @Test
    fun editorStopCancelsPendingDebounceJob() = runTest {
        val owner = CoroutineScope(
            SupervisorJob() +
                StandardTestDispatcher(testScheduler)
        )
        val store = RecordingDraftStore()
        val saver = AutoSaveCoordinator(owner, store)

        runCurrent() // Collector bắt đầu.
        saver.onTextChanged("A", "N01", "Unfinished")
        runCurrent()

        // Người dùng đóng editor trước khi đủ 500ms.
        owner.cancel()
        advanceTimeBy(500)
        runCurrent()

        assertTrue(store.writes.isEmpty())
    }
}
```

**Diễn giải:** Khi ViewModel/lifecycle owner bị hủy ở T0, collector không tiếp tục đến T500. Điều này có thể là **chính sách đúng** nếu lưu bản nháp cuối ở `onStop`/Repo trước khi rời; nhưng có thể là **bug mất draft** nếu chỉ trông chờ debounce. Một test chức năng cao hơn phải kiểm tra policy flush/persist riêng, không lấy việc cancel thành công làm bằng chứng không mất dữ liệu.

### 23.6. Bảo vệ owner khi account đổi

Nếu `AutoSaveCoordinator` được dùng chung cho nhiều accounts/note, một chuỗi cập nhật `DraftWrite(A,N01)` rồi `DraftWrite(B,N01)` trong cùng debounce operator có thể khiến thay đổi A bị thay bởi B. Trong ứng dụng thật:
- Không dùng một global debounce pipeline **không phân vùng** cho mọi note/accounts.
- Có một owner scope riêng cho mỗi editor hoặc `groupBy/account-scoped queue` có contract rõ.
- Đảm bảo khi chuyển A→B, draft A được flush/cancel theo policy trước khi mở B.
- Repository kiểm tra owner/revision khi persist, không chỉ tin callback cũ.
- Không gửi operation A bằng token B khi WorkManager chạy.

**Khác biệt quan trọng:** Test `onlyLatestDraftIsPersistedAt900ms` kiểm chứng **một editor A/N01**, không chứng minh pipeline an toàn với **nhiều editor cùng lúc**. Đây là yêu cầu test mở rộng riêng.

## 24. Lỗi thường gặp khi test scheduler và cách sửa

| Triệu chứng | Nguyên nhân khả dĩ | Cách sửa |
| --- | --- | --- |
| Assert chạy trước khi `launch` thay đổi state | `StandardTestDispatcher` queue job | Gọi `runCurrent` hoặc `join/await` |
| Test chỉ pass khi thêm sleep | Dựa vào timing thực | Inject dispatcher, dùng virtual clock và observable completion |
| `advanceTimeBy(500)` mà job ở đúng T500 chưa chạy | Biên cuối bị loại trừ | Gọi `runCurrent()` |
| `advanceUntilIdle` bỏ qua assertion trước timeout | Đã tua qua mọi deadline | Dùng `advanceTimeBy` từng mốc và assert |
| Test treo với `state.toList()` | StateFlow không complete | `backgroundScope` hoặc `take(n)`/Turbine |
| Infinite poll làm advanceUntilIdle không xong | Timer liên tục tự schedule | `backgroundScope`, advance từng mốc, cancel |
| Test gọi advanceUntilIdle nhưng background collector không chạy như mong đợi | `TestScope.advanceUntilIdle` không nhất thiết tiến thời gian chỉ vì còn **backgroundScope-only** tasks | Dùng `runCurrent`/`advanceTimeBy` rõ hoặc producer finite |
| Tua clock A không chạy IO task | Có hai TestCoroutineSchedulers | Truyền `testScheduler` vào mọi TestDispatcher |
| JVM ViewModel ném `Main dispatcher missing` | Chưa `setMain` | `MainDispatcherRule` trong local unit test |
| Test thứ hai fail theo thứ tự | Không `resetMain` | JUnit rule/try-finally |
| ViewModel load dùng IO thật chậm 800ms | Hardcoded `Dispatchers.IO` | Inject `CoroutineDispatcher` test |
| Fake SharedFlow emit nhưng không có event | `replay=0`, chưa subscribe | Start collector trước, `UnconfinedTestDispatcher`/runCurrent |
| SharedFlow vừa emit xong nhưng callback chưa chạy | Standard collector chưa được dispatch | `runCurrent` sau trigger |
| StateFlow test thiếu các giá trị trung gian | StateFlow conflation | Assert `.value` nếu contract là latest state |
| StateFlow set cùng giá trị không emit | Equality-based conflation | Dùng immutable state/đổi field thực |
| `stateIn(WhileSubscribed)` vẫn Loading | Không có subscriber hoặc scope chưa chạy | Start collector đúng scope, runCurrent |
| `stateIn` không stop đúng T500 | Biên scheduler chưa chạy | `advanceTimeBy(500);runCurrent` |
| Turbine awaitItem timeout | Producer không phát hoặc collector chưa start/clock chưa advance | Kiểm tra subscription và scheduler; đừng chỉ tăng wall timeout |
| Turbine báo unconsumed events | Không đọc/cancel đủ emission | `awaitItem`, `awaitComplete` hoặc `cancelAndIgnoreRemainingEvents` |
| `Thread.sleep` không được tua | Tác vụ không dùng test dispatcher | Thay sleep bằng `delay` hoặc fake clock |
| `Instant.now` vẫn lấy thời gian thật | Không inject clock | Inject `Clock` hoặc TimeSource phù hợp |
| `withTimeout` không kết thúc ảo | Chạy trên dispatcher thật | Inject TestDispatcher vào tác vụ |
| CancellationException bị biến thành retry | Catch Throwable/Exception quá rộng | Re-throw cancellation, retry lỗi cho phép |
| Test cancel job nhưng server vẫn nhận request | Client cancellation không rollback remote | Backend idempotency và outbox |
| Room test không phát update sau `runCurrent` | Room dùng executors không cùng test scheduler | Instrumentation, await Flow emission/transaction thật |
| WorkManager không chạy sau `advanceTimeBy` | TestCoroutineScheduler khác WorkManager TestDriver | Dùng `work-testing`/`TestDriver` |
| Compose không render sau runCurrent | Compose clock/UI thread khác TestScheduler | `ComposeTestRule.waitForIdle` và mainClock phù hợp |
| CI không tái hiện race dù test xanh | Một thread ảo không mô phỏng mọi concurrency/hardware | Bổ sung stress/integration/device tests |
| Test bị crash vì buffer fake đầy | `MutableSharedFlow.tryEmit` trả false | Thiết kế backpressure/replay/buffer đúng, không drop secret edits |
| Bản nháp mất khi rời screen trước debounce | Scope bị cancel mà không flush | Xây policy persist khi rời, test riêng |
| Event “save complete” mất khi rotate | SharedFlow replay=0 và subscriber mới | Dùng StateFlow/Room cho trạng thái bền, UI event theo policy |

### 24.1. Debug theo thứ tự ngắn

1. **Tác vụ chạy ở dispatcher nào?** `Main`/`IO`/`Default` thật hay TestDispatcher?
2. **Tất cả dispatcher cùng một scheduler chưa?** In `testScheduler`/inject rõ.
3. **Job đã bắt đầu chưa?** Với Standard, chạy `runCurrent`.
4. **Collector hot Flow subscribe trước event chưa?** `subscriptionCount` hoặc eager collector.
5. **Đang assert state hay event history?** StateFlow conflated.
6. **Đang ở đúng mốc ảo chưa?** Biên 500 ms cần runCurrent.
7. **Có flow vô hạn không?** backgroundScope/cancel.
8. **Có side effect thật không?** Room I/O, network, clock hệ thống và WorkManager không tự ảo hóa.
9. **Dispatcher.Main đã reset chưa?** JUnit Rule.
10. **Cancellation/error có bị nuốt không?** Child errors runTest có thể báo cuối test.
11. **Test có phụ thuộc subscription/lifecycle?** stateIn WhileSubscribed có thể chưa start.
12. **Đã thử lại trên local/CI/device mà không sleep chưa?** Ghi môi trường/kết quả.

### 24.2. Cách viết assertion bền vững

Tốt:
- `assertEquals(expected, vm.state.value)` sau khi scheduler advance tới deadline.
- `assertEquals(1, fakeStore.writes.size)` để xác nhận số lần lưu.
- `assertEquals(900L, testScheduler.currentTime)` trong timeline giả định.
- `assertTrue(job.isCancelled)` cùng test có `runCurrent` và cleanup.
- `awaitComplete` với finite Flow; cancel collector với infinite Flow.

Không tốt:
- `Thread.sleep(800)` rồi assert tùy máy.
- `assertEquals(listOf(Loading,Ready), allEmissions)` trên StateFlow khi collector chậm mà không điều khiển interleaving.
- `advanceUntilIdle` rồi assert “chưa đủ 500 ms”.
- Dùng fake SharedFlow emit trước khi subscribe mà kỳ vọng replay dù `replay=0`.
- Khẳng định Room đã commit/server đã ACK chỉ vì UI state nhận `Ready`.

## 25. Ma trận kiểm thử coroutine và Flow cho Android

| ID | Đầu vào/tình huống | Điều khiển scheduler | Kết quả cần thấy |
| --- | --- | --- | --- |
| TS01 | `launch` trên Standard | Assert trước/sau `runCurrent` | Chỉ chạy sau yield/tick |
| TS02 | `launch` trên Unconfined | Assert trước delay | Eager entry, chưa complete sau suspend |
| TS03 | Hai dispatchers cùng scheduler | T100, T300 | Đúng thứ tự IO/computation |
| TS04 | Hai scheduler khác nhau | Advance scheduler A | Job của B không được giả đã chạy |
| TS05 | Delay 800ms | T799/T800 | Chưa/đã hoàn tất với runCurrent tại biên |
| TS06 | Debounce 500ms | T0,200,400,899,900 | Chỉ save Kotlin tại 900 |
| TS07 | User đóng editor trước 500ms | Cancel owner | Chưa persist nếu không có flush policy |
| TS08 | Flow finite hai emissions | `toList` | Local, Remote rồi complete |
| TS09 | StateFlow update nhanh | Standard collector + runCurrent | Conflation 0→2 |
| TS10 | SharedFlow replay=0, emit trước subscriber | Start collector sau | OLD không replay |
| TS11 | SharedFlow emit sau subscriber | Unconfined collector | NEW được nhận |
| TS12 | StateIn no subscriber | Không collect | Initial state còn |
| TS13 | StateIn WhileSubscribed | Cancel collector, T499/T500 | Upstream stop sau timeout |
| TS14 | Combine title/network | Collector eager, đổi từng input | Banner khớp latest values |
| TS15 | RetryWhen lỗi giả hai lần | `runTest` virtual delay | 3 attempts, T200 ACK |
| TS16 | withTimeout 200ms | T200 | TimeoutCancellationException |
| TS17 | MainDispatcherRule | ViewModel.load | Không cần Android Main thật |
| TS18 | Test error từ child | `runTest` exit | Uncaught exception được report |
| TS19 | backgroundScope infinite collect | runTest kết thúc | Collector auto-cancel, không treo |
| TS20 | Turbine finite Flow | awaitItem/awaitComplete | Đúng thứ tự và kết thúc |
| TS21 | Turbine còn unconsumed events | Bỏ phần tử cuối | Test fail theo contract |
| TS22 | FakeRepository trả A/N01 | StateFlow.value | Đúng owner, không chạm Room |
| TS23 | Room in-memory A/B cùng N01 | Suspend DAO/Flow.first | Không trộn tài khoản |
| TS24 | Worker R1 offline/online | TestDriver/WorkManager | Retry/ACK đúng queue |
| TS25 | Compose state render | ComposeTestRule clock | Semantics tree đúng |
| TS26 | App restart lúc pending debounce | Instrumentation/process scenario | Recovery theo policy, không hứa virtual clock |
| TS27 | User logout A trước callback | Cancel/generation | Không cập nhật UI B bằng A |
| TS28 | Backend trả 503 rồi ACK | Fake API + WorkManager | R1 giữ pending rồi ACK đúng ID |
| TS29 | Unhandled exception trong ViewModel child | runTest + Main Rule | Test thấy failure |
| TS30 | CI chạy lại 50 lần | Cùng seed/virtual time | Kết quả nhất quán, không sleep |

**Đây là ma trận đề xuất**, không phải kết quả các test đã thực thi. Khi chạy trong một dự án thật, thêm `PASS/FAIL/NOT_RUN`, tên thiết bị/emulator hoặc JVM, phiên bản Kotlin/coroutines/AGP, stacktrace đã được lọc secret và link issue. Không dùng môi trường test thật để suy từ một case sang tất cả API levels.

## 26. Bài thực hành: điều khiển autosave và Flow theo thời gian ảo

### 26.1. Đề bài và dữ kiện

Bạn đang viết kiểm thử cho **Sổ tay học Android**. Màn hình soạn ghi chú `A/N01` được viết bằng Compose, ViewModel dùng `StateFlow` để hiển thị nội dung, Repository quản lý draft với Room, WorkManager gửi operation outbox khi mạng khả dụng. Người dùng nhập nhanh và hệ thống có chính sách **debounce 500 ms**.

**Dữ kiện riêng của bài thực hành:**

| Ký hiệu | Giá trị giả định |
| --- | --- |
| Account | `A` |
| Note | `N01` |
| Draft ban đầu | `""` (chuỗi rỗng) |
| Input T0 | `"K"` |
| Input T200 | `"Ko"` |
| Input T400 | `"Kotlin"` |
| Debounce | `500 ms` tính từ **lần chỉnh sửa mới nhất** |
| T899 | 499 ms sau input cuối |
| T900 | Đủ 500 ms sau input cuối |
| Store trong unit test | `RecordingDraftStore`, ghi lại mọi `persist` |
| Virtual clock | Bắt đầu tại `currentTime=0 ms` |
| Network | Không cần thiết để lưu local draft |
| Outbox test riêng | `R1` thuộc `A/N01`, `PENDING` |
| Số lần persist kỳ vọng | `1` tại T900, nội dung `"Kotlin"` |
| Thuộc tính cần kiểm chứng | Không lưu quá sớm, không lưu ba lần, giữ đúng account |

Đây là một bài tự chứa; **không** lấy thêm quyền, dữ kiện hay file khác từ module. Người học dùng phiên bản `kotlinx-coroutines-test` hỗ trợ `runTest` và `TestCoroutineScheduler`, Kotlin/JUnit4 và fake dependencies.

### 26.2. Phần A — soạn sơ đồ scheduler

1. Vẽ hàng đợi sự kiện T0/T200/T400/T899/T900.
2. Nêu chính xác khi nào bộ debounce cũ bị hủy, bộ debounce mới được đăng ký.
3. Giải thích vì sao `advanceTimeBy(1)` tại T899 cần `runCurrent` để thực thi tác vụ ở T900.
4. Phân biệt virtual time với thời gian máy tính chạy test.
5. Cho biết vì sao `Thread.sleep(500)` không thể thay thế ba bước scheduler trong ca này.
6. Cho biết rủi ro khi gọi `advanceUntilIdle` trước khi kiểm tra T899.

### 26.3. Phần B — tạo dispatcher đúng cách

7. Dùng `runTest` để tạo một `TestScope`.
8. Tạo `StandardTestDispatcher(testScheduler)` để inject vào Repository.
9. Tạo dispatcher thứ hai cho CPU work nhưng **dùng cùng scheduler**.
10. Dùng `runCurrent` để cho các `launch` ở T0 bắt đầu.
11. So sánh với `UnconfinedTestDispatcher(testScheduler)` về eager entry và khả năng chờ `delay`.
12. Viết test fail khi dùng nhầm dispatcher mới có scheduler riêng, sau đó sửa bằng cách truyền `testScheduler`.
13. Nếu ViewModel dùng `viewModelScope`, thêm `MainDispatcherRule`; nhớ `resetMain`.

### 26.4. Phần C — kiểm thử debounce của một editor

14. Khởi tạo `AutoSaveCoordinator(backgroundScope, RecordingDraftStore)`.
15. Gọi `runCurrent` để collector register **trước** input đầu.
16. Emit "K" ở T0.
17. Advance tới T200, emit "Ko".
18. Advance tới T400, emit "Kotlin".
19. Advance tới T899, assert **0 persist**.
20. Advance tới T900 và `runCurrent`, assert **1 persist**.
21. Assert `accountId="A"`, `noteId="N01"`, `body="Kotlin"`.
22. Assert `testScheduler.currentTime==900L`.
23. Ghi PASS/FAIL theo thực tế của test runner; không gọi đó là Room integration test.

### 26.5. Phần D — Flow semantics

24. Tạo finite Flow phát "Local" rồi "Remote" sau 300 ms; kiểm tra bằng `toList` và clock ảo.
25. Tạo `MutableStateFlow(0)`, cập nhật 1 rồi 2 trước khi Standard collector resume; giải thích tại sao có thể chỉ quan sát 0/2.
26. Tạo `MutableSharedFlow(replay=0)`, emit "OLD" trước subscriber; chứng minh collector mới không nhận "OLD".
27. Start subscriber trước khi emit "NEW"; xác nhận nhận "NEW".
28. Dùng `backgroundScope` cho những Flow không bao giờ complete.
29. Dùng Turbine `awaitItem`/`awaitComplete` với finite Flow; so sánh Turbine wall-clock timeout với virtual time.

### 26.6. Phần E — stateIn và cancellation

30. Tạo một upstream Flow phát "From source" rồi `awaitCancellation`.
31. Bọc bằng `stateIn(backgroundScope, SharingStarted.WhileSubscribed(500), "Not loaded")`.
32. Chưa có subscriber: assert initial state.
33. Bắt đầu collector: assert upstream active và giá trị "From source".
34. Cancel collector: tại T499 assert source còn active theo stop timeout.
35. T500 + `runCurrent`: assert source ngừng.
36. Tạo editor scope mới rồi cancel trước debounce deadline: assert không có persist từ pipeline đã hủy.
37. Trình bày cách thực hiện **persist/flush khi rời editor** nếu sản phẩm yêu cầu không mất draft do lifecycle hủy.

### 26.7. Phần F — kiểm thử dựa trên môi trường khác nhau

**Ca F1 — chỉ JVM test:** Test ViewModel/Flow fake không cần Android device. Bằng chứng: timeline và FakeStore writes.

**Ca F2 — Room instrumentation:** Tạo Room database in-memory; insert A/N01 và B/N01; query `Flow.first` theo account. Bằng chứng: bản ghi không bị trộn. Không khẳng định `advanceTimeBy` điều khiển SQLite.

**Ca F3 — WorkManager integration:** Có R1=PENDING ở Room. TestDriver mô phỏng constraints và fake API trả 503 rồi ACK; giữ operation ID ổn định. Không giả coroutine scheduler ảo là WorkManager scheduler.

**Ca F4 — Compose UI:** Test màn hình render trạng thái "Đang lưu" và "Đã lưu" theo fake ViewModel; dùng ComposeTestRule để chờ UI idle. Không suy `ComposeTestRule.mainClock` tự tua mọi `delay` của Repository.

**Ca F5 — Account switch:** Người dùng đổi từ A sang B khi bản nháp A đang chờ T900. Thiết kế cô lập editor pipeline theo account, flush/cancel đúng policy, không ghi A vào B. Đây là **ca độc lập mở rộng**, không thêm một event B vào timeline T0–T900 của Phần C mà không xác định lại yêu cầu.

### 26.8. Mẫu bảng bằng chứng

| Test | Expected | Actual |
| --- | --- | --- |
| `runCurrent` cho child bắt đầu | Bắt đầu ở T0 | PASS/FAIL/NOT_RUN |
| Virtual clock trước T900 | Không persist | PASS/FAIL/NOT_RUN |
| T900 + runCurrent | Persist đúng một lần | PASS/FAIL/NOT_RUN |
| Nội dung saved | A/N01 "Kotlin" | PASS/FAIL/NOT_RUN |
| Two test dispatchers | Cùng TestCoroutineScheduler | PASS/FAIL/NOT_RUN |
| StateFlow conflation | Collector có thể thấy 0/2 | PASS/FAIL/NOT_RUN |
| SharedFlow old event | Không replay nếu replay=0 | PASS/FAIL/NOT_RUN |
| stateIn stopTimeout | T499 active, T500 stop | PASS/FAIL/NOT_RUN |
| Cancel before deadline | Job dừng theo owner | PASS/FAIL/NOT_RUN |
| Room account isolation | A/B không trộn | PASS/FAIL/NOT_RUN |
| WorkManager retry | R1 pending rồi ACK | PASS/FAIL/NOT_RUN |
| Compose render | UI đúng semantics | PASS/FAIL/NOT_RUN |

**Không tự ghi PASS nếu chỉ mới đọc ví dụ.** Nếu project không có emulator hoặc công cụ WorkManager test, ghi `NOT_RUN` và lý do; vẫn có thể hoàn thành phần scheduler JVM trước.

### 26.9. Rubric chấm bài

| Tiêu chí | Tỷ trọng | Dấu hiệu đạt |
| --- | ---: | --- |
| Hiểu TestScheduler/time boundary | 20% | Clock ảo, advance/runCurrent đúng |
| Test dispatchers và một scheduler | 15% | Không tạo nhiều clock, inject đúng |
| Flow/StateFlow/SharedFlow semantics | 15% | Hot/cold, conflation, replay, subscription |
| Autosave test chính xác | 20% | 0 save T899, 1 save T900, A/N01 Kotlin |
| Cancellation/lifecycle | 10% | backgroundScope, stop timeout, cleanup |
| Room/WorkManager/Compose boundaries | 10% | Chọn đúng test harness |
| Bằng chứng/diagnostics | 5% | PASS/FAIL/NOT_RUN, không sleep |
| Privacy/account isolation | 5% | Không log note/token; owner check |
| **Tổng** | **100%** | Test deterministic và được giải thích đúng |

### 26.10. Tự đối chiếu timeline

Cùng một clock ảo:

```text
T0:   input K
      -> timer save K được đăng ký cho T500

T200: input Ko
      -> cancel timer save K
      -> timer save Ko được đăng ký cho T700

T400: input Kotlin
      -> cancel timer save Ko
      -> timer save Kotlin được đăng ký cho T900

T899: elapsed=499 kể từ Kotlin
      -> không persist, số lần ghi = 0

T900: elapsed=500 kể từ Kotlin
      -> runCurrent() cho callback T900 chạy
      -> persist(A,N01,"Kotlin"), số lần ghi = 1
```

Nếu test gọi `advanceUntilIdle` ở T400, scheduler có thể chạy luôn timer T900; khi đó test **chưa chứng minh** “không lưu trước hạn”. Cần chia mốc và assert.

### 26.11. Đáp án tự đối chiếu về giới hạn

- `runTest` **không** tự biến `Dispatchers.IO` thật thành test dispatcher. Cần DI.
- `StandardTestDispatcher` queue child `launch` cho tới tick/yield; `UnconfinedTestDispatcher` eager-entry trước suspension.
- `StateFlow` có conflation; nếu mục tiêu là current UI state, assert `value`.
- `MutableSharedFlow(replay=0)` có thể drop event khi chưa có subscriber.
- `backgroundScope` bảo đảm collector vô hạn được cancel khi test kết thúc; `advanceUntilIdle` không nhất thiết chạy các background-only timer đến vô hạn.
- Turbine timeout chủ yếu theo **wall clock**, không thay việc advance scheduler.
- Room, WorkManager và Compose UI có scheduling/test-clock riêng.
- Một test autosave fake pass **không chứng minh** Room transaction/backup/process death đã an toàn.
- Khi user switch account, mọi commit phải có owner check; không đưa dữ liệu A vào B vì callback đến muộn.

## 27. Câu hỏi tự kiểm tra

**1. Vì sao kiểm thử coroutine không nên dùng Thread.sleep?**  
Nó chờ thời gian thật và không bảo đảm coroutine đã được dispatch, khiến test chậm/flaky.

**2. runTest giải quyết vấn đề gì?**  
Cung cấp TestScope, delay ảo, quản lý child coroutines/exceptions và điều khiển scheduler.

**3. TestCoroutineScheduler là gì?**  
Bộ lập lịch dùng thời gian ảo để sắp xếp và chạy continuations trên các TestDispatchers chung.

**4. StandardTestDispatcher bắt đầu launch ngay không?**  
Thông thường không. Job được queue tới khi scheduler chạy/yield.

**5. UnconfinedTestDispatcher có chạy job tới hết ngay không?**  
Không. Nó eager-enter tới suspension đầu tiên; sau đó vẫn chờ scheduler.

**6. Khi nào dùng Standard thay Unconfined?**  
Khi cần kiểm soát ordering, interleaving, cancellation và race assumptions.

**7. runCurrent làm gì?**  
Chạy tác vụ được lên lịch ở thời điểm ảo hiện tại.

**8. advanceTimeBy(500) có chạy việc đúng tại T500 không?**  
Theo API hiện hành, các việc tại biên cuối chưa chạy; gọi thêm runCurrent.

**9. advanceUntilIdle có phù hợp để assert T499 chưa save không?**  
Không. Nó có thể tua luôn tới hạn T500.

**10. Vì sao phải dùng một scheduler cho Main và IO test?**  
Để các lệnh advance điều khiển cả hai, tránh jobs chạy trên clock khác.

**11. Nếu repository hardcode Dispatchers.IO, runTest có bỏ qua delay ở đó không?**  
Không. Delay trên dispatcher thật không được điều khiển bởi TestCoroutineScheduler của test.

**12. Cách sửa dependency hardcode IO?**  
Inject CoroutineDispatcher/CoroutineContext/scope để thay bằng StandardTestDispatcher(testScheduler).

**13. viewModelScope trên JVM test cần gì?**  
Thường cần thay Dispatchers.Main bằng TestDispatcher, ví dụ MainDispatcherRule.

**14. Sau test phải làm gì với Dispatchers.Main?**  
resetMain để các test khác không dùng global test dispatcher cũ.

**15. Có nên setMain trong mọi instrumentation UI test không?**  
Không mặc định. Instrumentation có main thread thật; dùng UI test rule/lifecycle phù hợp.

**16. Vì sao test class property tạo TestDispatcher trước MainRule nguy hiểm?**  
Property có thể sở hữu scheduler khác với runTest dùng sau setMain.

**17. Với suspend function trả kết quả, cần luôn advanceUntilIdle không?**  
Không. Có thể gọi trực tiếp trong runTest và await suspend completion.

**18. first khác toList thế nào?**  
first lấy phần tử đầu rồi cancel; toList đợi toàn bộ Flow complete.

**19. Vì sao StateFlow.toList() trực tiếp có thể treo?**  
StateFlow là hot stream thường không complete.

**20. backgroundScope dùng cho trường hợp nào?**  
Collector/job dài hạn cần tự cancel khi runTest kết thúc.

**21. advanceUntilIdle có luôn drain backgroundScope-only tasks không?**  
Không. TestScope.advanceUntilIdle dừng khi chỉ còn background tasks; dùng runCurrent/advanceTimeBy có mục tiêu.

**22. StateFlow có bảo đảm mọi value update tới collector không?**  
Không. Nó conflated, collector chậm có thể bỏ trung gian.

**23. Khi test ViewModel UI state, nên assert gì?**  
Thường assert StateFlow.value tại các mốc mà state là contract.

**24. SharedFlow(replay=0) có nhớ event trước khi subscribe không?**  
Không.

**25. Vì sao collector cần start trước khi fake emit?**  
Để tránh drop event ở replay=0 và để test đọc đúng emissions.

**26. subscriptionCount có hữu ích gì?**  
Cho biết số subscriber active, giúp kiểm khi nào collector đã đăng ký.

**27. Turbine làm gì?**  
Hỗ trợ awaitItem/awaitComplete/awaitError và kiểm tra unconsumed events của Flow.

**28. Turbine timeout có dùng virtual time hoàn toàn không?**  
Không; timeout chờ event của Turbine dùng wall-clock theo contract.

**29. stateIn(WhileSubscribed) có chạy upstream khi không có subscriber không?**  
Không nhất thiết; phụ thuộc SharingStarted policy.

**30. Stop timeout của WhileSubscribed có thể test bằng gì?**  
Virtual clock, cancel subscriber, advanceTimeBy tới biên và runCurrent.

**31. Debounce khác delay đơn thuần thế nào?**  
Debounce hủy/thay timer cũ khi có input mới; delay độc lập có thể emit/lưu nhiều lần.

**32. Với input T0 K, T200 Ko, T400 Kotlin và debounce 500, thời điểm save?**  
T900, sau khi đủ 500 ms kể từ T400.

**33. Ở T899 có bao nhiêu lần persist kỳ vọng?**  
0.

**34. Ở T900 có bao nhiêu lần persist kỳ vọng?**  
1, với body “Kotlin” và đúng owner A/N01.

**35. Nếu editor scope bị cancel ở T200, có chắc draft không mất không?**  
Không. Cần chính sách flush hoặc lưu bền trước process death.

**36. mapLatest có nghĩa gì khi input mới tới?**  
Transformation trước bị cancel, không có nghĩa remote side effect đã rollback.

**37. retryWhen nên retry CancellationException vô hạn không?**  
Không. Cancellation là yêu cầu dừng; chỉ retry các lỗi nghiệp vụ cho phép.

**38. withTimeout chạy theo clock nào trong test?**  
Clock của dispatcher đang chạy coroutine; TestDispatcher thì dùng scheduler ảo.

**39. runTest fail vì child uncaught exception là điều tốt hay xấu?**  
Là tín hiệu phát hiện lỗi thật; không nên nuốt bừa chỉ để test xanh.

**40. Room Flow cần TestCoroutineScheduler để chạy mọi SQL transaction không?**  
Không. Room có executors/I/O thật; integration test phải dùng DAO và await các kết quả thích hợp.

**41. TestCoroutineScheduler có thay WorkManager TestDriver không?**  
Không. WorkManager scheduling/constraints có test APIs riêng.

**42. ComposeTestRule.mainClock có phải TestCoroutineScheduler không?**  
Không mặc định; Compose frame/recomposition và coroutine virtual time là hai cơ chế.

**43. Vì sao một fake repository pass không chứng minh HTTP exactly once?**  
Không có backend idempotency, network failure/ACK hay process death trong test đó.

**44. Khi user logout A rồi login B, scheduler test cần xác minh gì?**  
Callback cũ không ghi vào UI/Room B, operation A không dùng token B.

**45. Dấu hiệu một coroutine test thực sự deterministic là gì?**  
Input, scheduler và mốc assertion được kiểm soát, không cần sleep, kết quả lặp lại trên local/CI.

## 28. Tài liệu tham khảo chính thức

### Kotlin và Android Developers

- [Testing Kotlin coroutines on Android](https://developer.android.com/kotlin/coroutines/test) — `runTest`, Standard/UnconfinedTestDispatcher, dependency injection, MainDispatcherRule, scheduler chung và thời gian ảo.
- [Testing Kotlin flows on Android](https://developer.android.com/kotlin/flow/test) — fake producers, `first`/`toList`, continuous collection, `backgroundScope`, Turbine, StateFlow và stateIn.
- [kotlinx-coroutines-test API](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/) — TestScope, TestDispatcher, TestCoroutineScheduler, delay skipping và virtual time.
- [TestCoroutineScheduler API](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/kotlinx.coroutines.test/-test-coroutine-scheduler/) — currentTime, runCurrent, advanceTimeBy, advanceUntilIdle.
- [TestScope backgroundScope API](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/kotlinx.coroutines.test/-test-scope/background-scope.html) — tự cancel, cách xử lý backgroundScope tasks.
- [StandardTestDispatcher API](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/kotlinx.coroutines.test/-standard-test-dispatcher.html) — queueing semantics.
- [UnconfinedTestDispatcher API](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/kotlinx.coroutines.test/-unconfined-test-dispatcher.html) — eager entry và các giới hạn.
- [advanceTimeBy API](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/kotlinx.coroutines.test/advance-time-by.html) — quy tắc loại trừ biên cuối.
- [Flow API](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/) — cold/hot, combine, mapLatest, debounce, retryWhen.
- [StateFlow/SharedFlow](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/-state-flow/) — state conflation và cách dùng state holder.
- [StateIn operator](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/state-in.html) — chuyển Flow thành hot StateFlow và SharingStarted.
- [Kotlin coroutine cancellation](https://kotlinlang.org/docs/cancellation-and-timeouts.html) — structured concurrency, cancellation và finally.

### Android framework, Room, WorkManager và Compose

- [AndroidX ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel) — viewModelScope và UI state lifecycle.
- [UI layer architecture](https://developer.android.com/topic/architecture/ui-layer) — StateFlow, UI state holder và unidirectional data flow.
- [Testing Room and database migrations](https://developer.android.com/training/data-storage/room/testing-db) — in-memory DB/instrumentation.
- [Room observable queries](https://developer.android.com/training/data-storage/room/async-queries) — Flow từ DAO và invalidation.
- [WorkManager testing](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/integration-testing) — WorkManagerTestInitHelper/TestDriver và constraints.
- [Compose testing](https://developer.android.com/develop/ui/compose/testing) — ComposeTestRule, semantics và UI synchronization.
- [Compose test synchronization](https://developer.android.com/develop/ui/compose/testing/synchronization) — idle và clock behavior.
- [Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first) — Room source of truth/outbox và sync when online.

### Thư viện Turbine

- [Cash App Turbine — README](https://github.com/cashapp/turbine) — `test`, `testIn`, `awaitItem`, `awaitComplete`, unconsumed events, timeout wall-clock và phụ thuộc test dispatcher.

**Điều cần ghi nhớ:** **Kiểm thử coroutine/Flow đáng tin cậy bắt đầu bằng một TestCoroutineScheduler chung và các mốc thời gian ảo có chủ đích.** Dùng `runTest`, inject `TestDispatcher`, thay `Dispatchers.Main` khi test ViewModel trên JVM và nhớ `resetMain`. Với `StandardTestDispatcher`, chạy `runCurrent` để coroutine mới/collector bắt đầu; với `advanceTimeBy`, nhớ **chạy thêm `runCurrent` tại biên**. Dùng `backgroundScope` cho Flow vô hạn; xem `StateFlow` như một **state holder conflated**, và quản lý `SharedFlow` theo replay/subscription. Đối với autosave, kiểm chứng **chưa save ở 899 ms, chỉ một lần save lúc 900 ms** thay vì ngủ 500 ms rồi hy vọng. Cuối cùng, đừng gộp scheduler coroutine với Room executor, WorkManager TestDriver hoặc Compose UI clock: mỗi tầng cần một kiểu kiểm chứng phù hợp, trong khi dữ liệu ghi chú và outbox vẫn phải bền vững, đúng tài khoản và không bị đánh đồng “test xanh” với “server đã ACK”.









