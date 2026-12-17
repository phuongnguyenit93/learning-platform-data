# Dùng TestDriver kiểm soát điều kiện chạy và kiểm tra Worker khi phải thử lại

## Mục tiêu học tập

Đây là bài thuộc chương **Kiểm thử dữ liệu** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT** — phát triển ứng dụng Android bằng Kotlin và Jetpack Compose, tổ chức ViewModel/luồng dữ liệu, lưu ghi chú qua Room, đồng bộ offline-first và điều phối tác vụ nền bằng WorkManager. Chủ đề duy nhất của bài là **dùng `TestDriver` điều khiển điều kiện kích hoạt WorkManager và kiểm chứng Worker khi phải chạy lại**.

Ứng dụng ví dụ là **Sổ tay học tập**. Khi không có mạng, người dùng vẫn lưu ghi chú vào Room; một hàng đợi outbox giữ thay đổi chưa đồng bộ, và `WorkManager` cố gửi chúng tới backend khi mạng phù hợp. Trong test, nếu đợi Wi-Fi, đợi 15 phút hoặc để backoff thật trôi qua, các ca kiểm thử thường chậm và thiếu ổn định. `androidx.work.testing.TestDriver` giúp **giả lập điều kiện lịch đã đáp ứng** để kiểm thử logic mà không thực sự chờ.

Sau bài, bạn có thể:

1. Giải thích chính xác `TestDriver` làm gì và **không làm gì**: nó tác động bộ lập lịch thử nghiệm, **không bật Wi-Fi hay thay đổi thời gian thật**.
2. Phân biệt `WorkRequest`, `WorkInfo`, `ListenableWorker.Result` và `TestDriver`; chọn đúng nơi để assert.
3. Khởi tạo `WorkManagerTestInitHelper` trong instrumented test và lấy `TestDriver` theo `Context`.
4. Dùng `setAllConstraintsMet(id)` cho work có điều kiện mạng/pin/sạc, `setInitialDelayMet(id)` cho `OneTimeWorkRequest` và `setPeriodDelayMet(id)` cho `PeriodicWorkRequest`.
5. Hiểu cả **constraint** lẫn **initial delay** phải được đáp ứng nếu request khai cả hai; chỉ kích một điều kiện không có nghĩa Worker chạy.
6. Kiểm chứng `Result.success()`, `Result.retry()`, `Result.failure()` và trạng thái `ENQUEUED`, `SUCCEEDED`, `FAILED` phù hợp.
7. Đọc `runAttemptCount` để xác nhận số lần thử; hiểu lần đầu thường có `runAttemptCount=0` **trong Worker**, còn `WorkInfo.runAttemptCount` đã tăng sau khi Worker chạy.
8. Điều khiển retry trong test mà không phải chờ backoff thật; đồng thời biết giới hạn: **TestDriver không chứng minh chính xác lịch backoff trên thiết bị thật**.
9. Viết fake repository/gateway phân biệt lỗi tạm thời, lỗi vĩnh viễn và thành công; không dựa vào mạng thực để tạo test.
10. Dùng `WorkerFactory` chèn fake gateway, không giữ một singleton toàn cục rò rỉ giữa test cases.
11. Kiểm tra duplicate, idempotency và outbox Room; một retry không được làm server ghi nhận cùng một operation hai lần.
12. Phân biệt **integration test chạy qua WorkManager** với **unit test gọi Worker trực tiếp**.
13. Test với `CoroutineWorker`/`TestListenableWorkerBuilder` và `kotlinx.coroutines.test` ở lớp phù hợp, không trộn dispatcher khiến test treo.
14. Tránh lỗi WorkManager tự khởi tạo trước `WorkManagerTestInitHelper` trong test process.
15. Hoàn thành ma trận nghiệm thu và bài thực hành có tình huống, số lần thử và đáp án.

**Thông điệp chính:** cần kiểm thử **cả điều kiện cho phép chạy** và **hậu quả của từng lần chạy**. Một test chỉ gọi `doWork()` rồi thấy `Result.retry()` chưa chứng minh WorkManager đã đưa request về hàng đợi hoặc thực hiện lượt tiếp theo khi điều kiện được báo đáp ứng.

---

## 1. Vì sao cần TestDriver cho công việc đồng bộ offline-first?

### 1.1. Tình huống Sổ tay

~~~text
09:00 Người học lưu ghi chú "Ôn Kotlin".
      Room: note saved, outbox op-42=PENDING.
      Mạng đang tắt.

09:01 App enqueue unique OneTimeWorkRequest.
      Constraints: NetworkType.CONNECTED.
      Initial delay: 10 phút (giả định nghiệp vụ).

09:02 Test cần chứng minh:
      - Chưa đủ điều kiện -> Worker chưa được gọi.
      - Đủ điều kiện -> Worker bắt đầu.
      - API lỗi 503 -> Worker trả retry.
      - API hoạt động lại -> Worker chạy lại.
      - Backend nhận op-42 đúng một lần.

Không nên:
      - Chờ thật 10 phút.
      - Tắt/bật Wi-Fi của máy CI nhiều lần.
      - Sleep(30_000) để đo backoff.
~~~

Trong test tích hợp với WorkManager, ta tạo request thật về mặt API và **kích điều kiện ở test scheduler**; phần đẩy dữ liệu dùng fake có thể chủ động trả 503 hoặc thành công.

### 1.2. Ba lớp cần test riêng

| Lớp | Cần chứng minh | Công cụ |
|---|---|---|
| Quy tắc nghiệp vụ | API 503 là tạm thời, 401 cần đăng nhập; retry không xóa outbox | Unit test repository/gateway/use case |
| Worker trực tiếp | `doWork()` ánh xạ lỗi tới `Result.retry()/failure()` | `TestListenableWorkerBuilder` hoặc dựng Worker với test parameters/factory |
| WorkManager integration | Constraints, delay, enqueue, retry state, periodic, unique work | `WorkManagerTestInitHelper` + `TestDriver` + `WorkInfo` |

Thực hành bài này tập trung vào lớp **WorkManager integration**, nhưng phải có những fake đầu ra rõ ràng từ lớp nghiệp vụ để test ổn định.

### 1.3. Các đối tượng khác nhau

~~~mermaid
flowchart TD
    Ui[ViewModel / Repository yêu cầu đồng bộ] --> Enqueue[WorkManager.enqueue]
    Enqueue --> Req[WorkRequest ID + constraints/delay/backoff]
    Req --> Sched[TestScheduler]
    Driver[TestDriver] -->|giả lập đạt điều kiện| Sched
    Sched --> Worker[NoteSyncWorker]
    Worker --> Gateway[Fake gateway hoặc repository thật]
    Gateway --> Worker
    Worker --> Res[Result.success/retry/failure]
    Res --> Info[WorkInfo state + runAttemptCount]
    Info --> Assert[Test assertions]
~~~

- `WorkRequest` mô tả việc cần làm; `request.id` là UUID cho **work spec được enqueue**.
- `TestDriver` nhận **UUID** này; không nhận `uniqueWorkName`, class name hoặc ID của ghi chú.
- `Worker.doWork()` trả `Result` cho **lần chạy hiện tại**.
- `WorkInfo.state` mô tả vòng đời **request được quản lý**. Một request trả `Result.retry()` thường trở lại `ENQUEUED` để chờ được chạy tiếp.
- `runAttemptCount` bên trong Worker là chỉ số attempt **trước** lần chạy (0 ở lần đầu); thông tin sau lần chạy thường phản ánh tổng lượt đã bắt đầu.
- `Result.failure()` của one-time work tạo `FAILED`. Nó không phải “retry khi có mạng”.
- `PeriodicWorkRequest` sau một lần thành công vẫn quay lại `ENQUEUED` chờ kỳ tới, **không thành `SUCCEEDED` vĩnh viễn**.

### 1.4. Tính chất thực tế của WorkManager

WorkManager là bộ lập lịch background **có thể trì hoãn**, không phải alarm chắc chắn đúng phút. Khi ứng dụng chạy thật, `NetworkType.CONNECTED` kiểm tra điều kiện mạng của hệ thống, nhưng **không đảm bảo server trả 200**. Ngay cả khi thiết bị online, DNS/API/auth có thể lỗi. Vì thế test phải tách:

1. **TestDriver** báo cho scheduler “constraints đáp ứng”.
2. **FakeGateway** báo cho Worker “server trả TemporaryError/Uploaded”.

Nếu gateway phụ thuộc mạng thật, gọi `setAllConstraintsMet` **không sửa được lỗi server**.

---

## 2. Ba thao tác điều khiển của TestDriver

### 2.1. Danh sách API

~~~kotlin
import androidx.work.testing.TestDriver

// Driver do WorkManagerTestInitHelper cung cấp.
val driver: TestDriver = /* lấy từ test helper */

// Một WorkRequest phải được enqueue trước.
driver.setAllConstraintsMet(request.id)
driver.setInitialDelayMet(request.id)
driver.setPeriodDelayMet(periodicRequest.id)
~~~

| API | Áp dụng cho | Ý nghĩa |
|---|---|---|
| `setAllConstraintsMet(uuid)` | Request đã enqueue, có constraints | Giả lập **tất cả** constraints được đáp ứng |
| `setInitialDelayMet(uuid)` | `OneTimeWorkRequest` có initial delay | Giả lập initial delay đã đạt |
| `setPeriodDelayMet(uuid)` | `PeriodicWorkRequest` | Giả lập khoảng chu kỳ đã đạt |
| `stopRunningWorkWithReason(uuid, reason)` | Work đang chạy; API tùy version | Giả lập việc stop có reason; test cancellation riêng |

Ba API đầu là trọng tâm bài học. Tên hàm **không phải** `setNetworkConnected(true)` hay `advanceTimeBy(15.minutes)`. Chúng chỉ điều khiển **test WorkManager**.

### 2.2. Đừng gọi driver với ID chưa enqueue

~~~kotlin
val request = OneTimeWorkRequestBuilder<NoteSyncWorker>()
    .build()

// SAI: chưa enqueue request vào test WorkManager.
driver.setAllConstraintsMet(request.id)

// ĐÚNG:
workManager.enqueue(request).result.get()
driver.setAllConstraintsMet(request.id)
~~~

Nếu UUID chưa tồn tại trong test WorkManager, `TestDriver` có thể ném `IllegalArgumentException`. Điều này khác với lỗi `WorkInfo` của một request đã kết thúc.

### 2.3. Chỉ đủ một điều kiện thì chưa chắc Worker chạy

~~~text
Request: CONNECTED + initialDelay=10 phút

Enqueue -> ENQUEUED
Driver.setAllConstraintsMet(id)
  -> Constraint satisfied, nhưng initial delay chưa met.
  -> Worker chưa được gọi.

Driver.setInitialDelayMet(id)
  -> Initial delay satisfied.
  -> Có thể bắt đầu chạy trong test executor.

Đảo thứ tự:
  setInitialDelayMet rồi setAllConstraintsMet
  -> Cũng phải thỏa cả hai.
~~~

**Đừng đoán chỉ nhìn trạng thái `ENQUEUED`**: đó là trạng thái bình thường cả khi còn chờ constraint lẫn khi vừa retry. Có thể assert fake gateway call count = 0 để chứng minh chưa thực thi.

### 2.4. Periodic khác one-time

~~~kotlin
val periodic = PeriodicWorkRequestBuilder<
    PeriodicNoteSyncWorker
>(15, java.util.concurrent.TimeUnit.MINUTES)
    .build()

workManager.enqueue(periodic).result.get()

driver.setPeriodDelayMet(periodic.id)
~~~

Chu kỳ tối thiểu thông thường của periodic WorkManager là **15 phút** (theo tài liệu WorkManager), nhưng driver **không cần chờ thật**. Sau một lần chạy thành công, `WorkInfo.state` của periodic có thể là `ENQUEUED` để chờ kỳ sau. Đừng assert `SUCCEEDED` cho một `PeriodicWorkRequest` chỉ vì lần vừa rồi thành công.

### 2.5. API stop reason không phải thay thế test retry

`stopRunningWorkWithReason` giúp kiểm thử work bị hệ thống dừng với mã lý do phù hợp phiên bản API. Đây là kịch bản **stop/cancel**; nó khác Worker **tự trả `Result.retry()`** do API 503. Không dùng stopReason để mô phỏng server error, và không coi `runAttemptCount>0 + ENQUEUED` luôn có nghĩa stop: retry cũng dẫn tới tổ hợp này.

---

## 3. Các trạng thái cần phân biệt khi retry

### 3.1. State machine của one-time work

~~~mermaid
stateDiagram-v2
    [*] --> ENQUEUED: enqueue
    ENQUEUED --> RUNNING: Constraints/delay met
    RUNNING --> SUCCEEDED: Result.success()
    RUNNING --> FAILED: Result.failure()
    RUNNING --> ENQUEUED: Result.retry()
    ENQUEUED --> CANCELLED: cancel work
    RUNNING --> CANCELLED: cancel/stop theo lifecycle
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
~~~

Sơ đồ là hình dung nghiệp vụ, không phải cam kết rằng các thay đổi state sẽ luôn được observer nhìn thấy theo đúng mọi khung thời gian: có executor đồng bộ, `RUNNING` có thể rất ngắn. Nếu test cần quan sát `RUNNING`, phải dùng latch/controlled fake hoặc scheduler phù hợp.

### 3.2. Worker Result không đồng nghĩa WorkInfo State

| Worker trả gì | One-time `WorkInfo.state` sau lần đó | Có chạy tiếp tự động không? |
|---|---|---|
| `Result.success(outputData)` | `SUCCEEDED` | Không; terminal |
| `Result.failure(outputData)` | `FAILED` | Không; terminal |
| `Result.retry()` | `ENQUEUED` | Có thể, sau backoff và constraints |
| Coroutine bị cancel khi stop | Phụ thuộc stop/cancel/re-enqueue | Không suy chỉ từ exception |
| Worker chưa từng chạy | `ENQUEUED` | Chờ đủ điều kiện |

**Cảnh báo:** `WorkInfo.outputData` chỉ có ý nghĩa với trạng thái terminal success/failure; khi retry, bạn không thể assert một payload output success mới như đã có. Nếu cần theo dõi progress thì dùng progress API/repository riêng, nhưng progress cũng không được coi là server ACK.

### 3.3. Backoff và runAttemptCount

Ví dụ request dùng:

~~~kotlin
.setBackoffCriteria(
    BackoffPolicy.EXPONENTIAL,
    10,
    TimeUnit.SECONDS
)
~~~

`10 s` là backoff tối thiểu của WorkManager. Với linear hoặc exponential, mỗi lần retry sẽ lập lịch lại theo chính sách, giới hạn dưới/trên do thư viện áp. Nếu đặt exponential base 10 s, minh họa thường là `10 s → 20 s → 40 s` ở các lần retry tăng dần (trước khi cap). **Đây không phải cam kết Worker bắt đầu đúng các mốc**, vì constraint, quota và scheduler thiết bị cũng can thiệp.

`runAttemptCount` trong Worker thường:

~~~text
Lần chạy thứ nhất:  runAttemptCount = 0
Lần chạy thứ hai:   runAttemptCount = 1
Lần chạy thứ ba:    runAttemptCount = 2

Sau khi lần chạy thứ nhất trả retry:
  WorkInfo.state = ENQUEUED
  WorkInfo.runAttemptCount thường = 1

Sau lần chạy thứ hai trả retry:
  WorkInfo.state = ENQUEUED
  WorkInfo.runAttemptCount thường = 2
~~~

Với `PeriodicWorkRequest`, run attempt count **được reset giữa các kỳ thành công**, nên không dùng nó làm số lần đồng bộ trọn đời. Dùng fake gateway/Room history nếu cần tổng số occurrence.

### 3.4. Xem lịch đủ điều kiện, đừng suy điều kiện đã thực thi

Ở WorkManager 2.9+, `WorkInfo.nextScheduleTimeMillis` là thời điểm sớm nhất work *có thể* đủ điều kiện theo delay/period/backoff. Nó **không phải timestamp OS chắc chắn chạy** và có thể là `Long.MAX_VALUE` khi work chưa ở `ENQUEUED`. Nếu muốn test công thức backoff chính xác, tách **fake clock / RunnableScheduler** thích hợp, không đánh đồng `setAllConstraintsMet` với việc thời gian thực đã nhảy.

---

## 4. Chuẩn bị môi trường test WorkManager

### 4.1. Dependency và vị trí đặt test

Thêm các artifact WorkManager **cùng một version đã thống nhất trong dự án**. Nếu dùng Gradle Version Catalog, có thể khai alias:

~~~kotlin
// build.gradle.kts — ví dụ dự án đã cấu hình libs.*
dependencies {
    implementation(libs.androidx.work.runtime.ktx)

    // Unit tests thuần:
    testImplementation(libs.junit)
    testImplementation(libs.kotlinx.coroutines.test)

    // Integration tests chạy trên emulator/thiết bị:
    androidTestImplementation(libs.androidx.work.testing)
    androidTestImplementation(libs.androidx.test.runner)
    androidTestImplementation(libs.androidx.test.ext.junit)
    androidTestImplementation(libs.androidx.test.core)
}
~~~

Nếu không dùng Version Catalog, khai trực tiếp:

~~~kotlin
dependencies {
    val workVersion = project.findProperty("workVersion")
        ?.toString()
        ?: error("Set workVersion in Gradle properties")

    implementation("androidx.work:work-runtime-ktx:$workVersion")
    androidTestImplementation(
        "androidx.work:work-testing:$workVersion"
    )
}
~~~

Đoạn thứ hai là **gợi ý quản lý version**, không thể build nếu project chưa thiết lập property `workVersion`. Phải dùng bản WorkManager cùng version với runtime và phù hợp `minSdk`/`compileSdk` thực tế; không copy ví dụ dependency cũ trong bài blog rồi giả định khớp phiên bản hiện tại.

**Vị trí test:**

- `src/test`: JVM unit tests cho policy retry, fake gateway, repository/domain code. Có thể thêm Robolectric nếu cần Android framework.
- `src/androidTest`: instrumented WorkManager integration tests với `AndroidJUnit4`, `ApplicationProvider`, `WorkManagerTestInitHelper` và `TestDriver`.

### 4.2. Test phải nắm quyền khởi tạo WorkManager

WorkManager thường được tự khởi tạo bằng AndroidX Startup ở app startup. Trong test process, nếu production initializer đã chạy **trước** `WorkManagerTestInitHelper.initializeTestWorkManager(...)`, có thể gặp:

- `IllegalStateException` do double initialization.
- `getTestDriver(context) == null` vì app đang dùng WorkManager thật, không phải test scheduler.
- Job production chạy chen, khiến test không còn deterministic.
- Các request từ test khác còn tồn tại trong cơ sở dữ liệu WorkManager.

**Hướng giải quyết:** cấu hình custom Test Application/instrumentation runner hoặc manifest test riêng để test nắm quyền WorkManager init; dùng `WorkManagerTestInitHelper` **trước** khi chạy bất kỳ công việc nào. Nếu production app dùng Hilt `Configuration.Provider` hoặc manual initialization, test phải thay configuration/WorkerFactory tương ứng và không để hai đường init chạy đồng thời.

Ví dụ đoạn manifest để **tắt riêng initializer WorkManager** ở cấu hình test khi cần:

~~~xml
<!-- src/androidTest/AndroidManifest.xml — áp dụng khi
     merged manifest có AndroidX Startup provider -->
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:tools="http://schemas.android.com/tools">

    <application>
        <provider
            android:name="androidx.startup.InitializationProvider"
            android:authorities="${applicationId}.androidx-startup"
            tools:node="merge">

            <meta-data
                android:name="androidx.work.WorkManagerInitializer"
                tools:node="remove" />
        </provider>
    </application>
</manifest>
~~~

Đây là **cấu hình mẫu** cho trường hợp app có WorkManager initializer thuộc AndroidX Startup. Hãy kiểm tra **merged manifest của đúng test variant**; không xóa cả `InitializationProvider` nếu các thư viện khác còn cần nó. Trong một số setup, Application code tự gọi WorkManager trước khi test bắt đầu: phải dùng Test Application để tránh gọi init thực. Không chỉnh manifest production chỉ để test cho chạy.

### 4.3. Các Executor modes từ WorkManager 2.9+

`WorkManagerTestInitHelper.ExecutorsMode` cung cấp các chế độ:

| Mode | Đặc điểm | Khi nào nên dùng |
|---|---|---|
| `LEGACY_OVERRIDE_WITH_SYNCHRONOUS_EXECUTORS` | Giữ hành vi synchronous executor truyền thống của test helper | Ví dụ `Worker` đồng bộ đơn giản |
| `PRESERVE_EXECUTORS` | Giữ executor do `Configuration` cung cấp và main thread thật | CoroutineWorker/async hoặc integration tùy chỉnh |
| `USE_TIME_BASED_SCHEDULING` | Dùng Clock/RunnableScheduler thực/giả theo configuration, không dùng cờ delay của TestDriver | Test fake clock và thời gian/backoff nâng cao |

**Cảnh báo quan trọng:** ở `USE_TIME_BASED_SCHEDULING`, gọi `setInitialDelayMet` hoặc `setPeriodDelayMet` sẽ **ném exception** theo tài liệu. Khi bài học cần điều khiển delay qua `TestDriver`, dùng chế độ test phù hợp như legacy/preserve; không trộn hai chiến lược time scheduling.

### 4.4. SynchronousExecutor không làm mọi thứ trong ứng dụng trở nên đồng bộ

`SynchronousExecutor` chạy Runnable ngay trong test, nên hợp với `Worker` đồng bộ và fake gateway trong ví dụ. Nhưng:

- `CoroutineWorker` có dispatcher/coroutine riêng, `Dispatchers.Default`/`Dispatchers.IO` có thể vẫn bất đồng bộ.
- Retrofit, Room, Flow, callback API và scheduler riêng có thể chạy thread khác.
- `enqueue(...).result.get()` chỉ đợi thao tác enqueue hoàn thành; **không phải công cụ thần kỳ chờ mọi network callback**.
- Với WorkManager integration async, dùng `PRESERVE_EXECUTORS` và công cụ đợi trạng thái có timeout phù hợp; không nhồi tất cả vào một executor rồi gọi `runBlocking` trên chính thread Worker có thể cần.
- Đối với `CoroutineWorker` unit tests, `TestListenableWorkerBuilder` thường thích hợp hơn để kiểm chứng `doWork` mà không cần khởi tạo toàn bộ WorkManager.

---

## 5. Thiết kế Worker dễ kiểm thử

### 5.1. Định nghĩa kết quả gateway

Ứng dụng thật có Room outbox: mỗi thay đổi ghi chú mang `operationId` bất biến, backend xử lý idempotent. Trong integration test, tách gateway để điều khiển server response.

~~~kotlin
sealed interface SyncOutcome {
    data object Uploaded : SyncOutcome
    data object TemporaryServerError : SyncOutcome
    data object LoginRequired : SyncOutcome
    data object InvalidPayload : SyncOutcome
}

interface NoteSyncGateway {
    // Test dùng fake, production có thể gọi repository
    // và API client theo đúng account/session.
    fun pushPending(accountId: String): SyncOutcome
}
~~~

**Phân loại:**

- `Uploaded`: backend đã chấp nhận/deduplicate dữ liệu, Room outbox đánh dấu ACK trong transaction.
- `TemporaryServerError`: 503, network timeout, mất DNS, server tạm quá tải → có thể `Result.retry()`.
- `LoginRequired`: xác thực hết hạn/owner không hợp lệ → không retry vô hạn; cần luồng refresh/login.
- `InvalidPayload`: dữ liệu lỗi có xác nhận → không gửi lại cùng payload không đổi vô hạn; giữ diagnostic an toàn.
- Không dùng `Result.success()` chỉ vì gọi HTTP không ném exception nếu backend chưa xác nhận.
- Lỗi backend trả 409 do idempotency/revision có thể cần reconciliation riêng; không mặc định tất cả 4xx là “xóa outbox”.

### 5.2. Worker đồng bộ minh họa chính sách ba lần thử

~~~kotlin
import android.content.Context
import androidx.work.Worker
import androidx.work.WorkerParameters
import androidx.work.workDataOf

const val KEY_ACCOUNT_ID = "account_id"
const val KEY_SYNC_STATUS = "sync_status"

class NoteSyncWorker(
    context: Context,
    params: WorkerParameters,
    private val gateway: NoteSyncGateway
) : Worker(context, params) {

    override fun doWork(): Result {
        val accountId = inputData.getString(KEY_ACCOUNT_ID)
            ?: return Result.failure(
                workDataOf(KEY_SYNC_STATUS to "MISSING_ACCOUNT")
            )

        val outcome = try {
            gateway.pushPending(accountId)
        } catch (io: java.io.IOException) {
            SyncOutcome.TemporaryServerError
        }

        return when (outcome) {
            SyncOutcome.Uploaded -> Result.success(
                workDataOf(
                    KEY_SYNC_STATUS to "UPLOADED"
                )
            )

            SyncOutcome.TemporaryServerError -> {
                // Lần thứ 1: runAttemptCount=0
                // Lần thứ 2: runAttemptCount=1
                // Lần thứ 3: runAttemptCount=2
                if (runAttemptCount < 2) {
                    Result.retry()
                } else {
                    // Policy: ba lượt đã thử; work FAILED.
                    // Room outbox vẫn giữ pending/needs attention.
                    Result.failure(
                        workDataOf(
                            KEY_SYNC_STATUS to "RETRY_EXHAUSTED"
                        )
                    )
                }
            }

            SyncOutcome.LoginRequired -> Result.failure(
                workDataOf(
                    KEY_SYNC_STATUS to "LOGIN_REQUIRED"
                )
            )

            SyncOutcome.InvalidPayload -> Result.failure(
                workDataOf(
                    KEY_SYNC_STATUS to "INVALID_PAYLOAD"
                )
            )
        }
    }
}
~~~

**Giới hạn có chủ ý:** `NoteSyncWorker` kế thừa `Worker` đồng bộ để có test integration đơn giản với `SynchronousExecutor`. Trong ứng dụng Room/Retrofit production, tránh chặn thread quá lâu; triển khai `CoroutineWorker` và repository suspend sẽ hợp hơn. **Quy tắc Result và WorkInfo vẫn tương đương**, còn cách test coroutine cần thích ứng.

**Không được bỏ qua những điểm nghiệp vụ sau:**

- `runAttemptCount` là số lần thử đã bắt đầu **trước** lần hiện tại. Dùng `< 2` cho phép retry sau lượt 1 và 2; lượt 3 lỗi sẽ `FAILED`.
- `Result.failure()` terminal của request **không có nghĩa xóa Room outbox**. Có thể cần một lệnh khôi phục/manual retry có kiểm soát sau khi user/login/network hợp lệ.
- Worker không xóa ghi chú hay outbox chỉ vì chưa upload.
- `gateway.pushPending` nên được triển khai idempotent; nếu server đã commit nhưng HTTP response mất, retry không tạo bản ghi trùng.
- `IOException` là ví dụ transient; đừng bắt mọi `Throwable` (bao gồm `OutOfMemoryError`) rồi retry không giới hạn.
- Nếu có auth account scope, không dùng credential của account B để upload outbox A khi session chuyển; gateway phải có fencing.
- `workDataOf` chỉ chứa mã trạng thái ngắn, không chứa token, nội dung note hoặc purchase receipt.

### 5.3. Ví dụ WorkRequest có constraint, delay, backoff

~~~kotlin
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequest
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

fun noteSyncRequest(
    accountId: String,
    initialDelayMinutes: Long = 0
): OneTimeWorkRequest =
    OneTimeWorkRequestBuilder<NoteSyncWorker>()
        .setInputData(
            workDataOf(KEY_ACCOUNT_ID to accountId)
        )
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(
                    NetworkType.CONNECTED
                )
                .build()
        )
        .setInitialDelay(
            initialDelayMinutes,
            TimeUnit.MINUTES
        )
        .setBackoffCriteria(
            BackoffPolicy.EXPONENTIAL,
            10,
            TimeUnit.SECONDS
        )
        .addTag("note-sync")
        .build()
~~~

Trong app thực, scheduler có thể dùng:

~~~kotlin
import androidx.work.ExistingWorkPolicy
import androidx.work.WorkManager

fun enqueueAccountSync(
    workManager: WorkManager,
    accountId: String
) {
    workManager.enqueueUniqueWork(
        "notes-sync:$accountId",
        ExistingWorkPolicy.KEEP,
        noteSyncRequest(accountId)
    )
}
~~~

`KEEP` hợp với “đừng tạo thêm request nếu có request cùng unique name đang pending/running”. Nó **không** bảo đảm backend chỉ nhận một thao tác: một Worker có thể retry và một thay đổi khác có thể được enqueue sau đó. Idempotency phải nằm ở Room outbox/HTTP server. Trong test có thể assert chỉ một work active cho unique name, nhưng không nhầm với once-only upload.

### 5.4. Vì sao không nên dùng delay như retry thủ công?

Sai:

~~~kotlin
// SAI: retry bằng cách tạo request mới cho mọi lỗi.
if (http503) {
    enqueueAnotherOneTimeWorkRequest()
}
~~~

Đúng: Worker trả `Result.retry()` và khai `BackoffPolicy` trong WorkRequest. WorkManager quản lý lượt tiếp theo, kể cả app không còn mở. Nếu cần **new work** khi request đã terminal `FAILED` sau giới hạn nỗ lực, đó là một quyết định riêng có kiểm tra dữ liệu/owner và không lặp vô hạn.

---

## 6. Fake gateway có kịch bản kết quả cố định

### 6.1. Không phụ thuộc internet thật

~~~kotlin
import java.util.ArrayDeque

class ScriptedSyncGateway : NoteSyncGateway {
    private val results = ArrayDeque<SyncOutcome>()

    var calls: Int = 0
        private set

    val accountCalls = mutableListOf<String>()

    @Synchronized
    fun script(vararg outcomes: SyncOutcome) {
        results.clear()
        outcomes.forEach(results::addLast)
        calls = 0
        accountCalls.clear()
    }

    @Synchronized
    override fun pushPending(
        accountId: String
    ): SyncOutcome {
        check(results.isNotEmpty()) {
            "Unexpected Worker attempt: no scripted result"
        }

        calls++
        accountCalls += accountId
        return results.removeFirst()
    }
}
~~~

Test sẽ cấu hình `script(TemporaryServerError, Uploaded)` hoặc `script(TemporaryServerError, TemporaryServerError, TemporaryServerError)`. Nếu Worker chạy thừa, fake ném exception — đây là dấu hiệu test đã phát hiện lịch chạy ngoài mong đợi, không để fake tự trả success và che bug.

### 6.2. Kịch bản và kỳ vọng

| Fake script | Lượt 1 | Lượt 2 | Lượt 3 | WorkInfo cuối |
|---|---|---|---|---|
| `Uploaded` | success | Không | Không | `SUCCEEDED` |
| `TemporaryServerError, Uploaded` | retry | success | Không | `SUCCEEDED` |
| `TemporaryServerError×3` | retry | retry | failure | `FAILED` |
| `LoginRequired` | failure | Không | Không | `FAILED` |
| `InvalidPayload` | failure | Không | Không | `FAILED` |

Các kịch bản này là **quy tắc Worker**, không có nghĩa TestDriver tự biết lúc nào backend hồi phục. Fake quyết định response; test quyết định thời điểm bật điều kiện chạy.

### 6.3. Làm fake có thể ghi server side effect

Ở lớp test tiếp theo, có thể cho fake nhận `operationId=op-42` và lưu tập ID đã xử lý:

~~~kotlin
class IdempotentServerFake {
    private val received = mutableSetOf<String>()

    fun accept(operationId: String): Boolean {
        // true nếu đây là lần đầu thấy operationId.
        return received.add(operationId)
    }

    fun countDistinctOperations(): Int =
        received.size
}
~~~

Một request có thể được gửi lên server hai lần (ví dụ lần đầu server đã commit rồi app mất response). Server phải nhận ra cùng `operationId`, không tạo ghi chú trùng. **Đừng assert network call count luôn bằng 1**: mục tiêu đúng là **số hiệu ứng lưu trên server bằng 1**.

---

## 7. WorkerFactory chèn fake vào WorkManager test

### 7.1. Tại sao cần factory?

WorkManager mặc định chỉ có thể tạo Worker theo constructor tiêu chuẩn gồm `Context` và `WorkerParameters`. `NoteSyncWorker` của ví dụ có thêm `NoteSyncGateway` do dependency injection cung cấp. Nếu test không cài factory, scheduler có thể **không khởi tạo được Worker**, và request chuyển sang `FAILED` do cấu hình chứ không phải do backend 503.

~~~kotlin
import android.content.Context
import androidx.work.ListenableWorker
import androidx.work.WorkerFactory
import androidx.work.WorkerParameters

class NoteSyncWorkerFactory(
    private val gateway: NoteSyncGateway
) : WorkerFactory() {

    override fun createWorker(
        appContext: Context,
        workerClassName: String,
        workerParameters: WorkerParameters
    ): ListenableWorker? {
        return if (
            workerClassName == NoteSyncWorker::class.java.name
        ) {
            NoteSyncWorker(
                context = appContext,
                params = workerParameters,
                gateway = gateway
            )
        } else {
            // WorkManager có thể dùng default factory
            // cho Worker không thuộc quyền quản lý.
            null
        }
    }
}
~~~

**Quan trọng:** mỗi test nên có `ScriptedSyncGateway` riêng. Không dùng một `companion object lateinit var fakeGateway` chia sẻ mọi test, vì test có thể chạy song song hoặc còn Worker từ test trước.

### 7.2. Khởi tạo WorkManager test

Ví dụ test class dùng `AndroidJUnit4` trong `src/androidTest`:

~~~kotlin
import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.work.Configuration
import androidx.work.WorkManager
import androidx.work.testing.SynchronousExecutor
import androidx.work.testing.TestDriver
import androidx.work.testing.WorkManagerTestInitHelper
import org.junit.Before
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NoteSyncWorkManagerTest {

    private lateinit var context: Context
    private lateinit var gateway: ScriptedSyncGateway
    private lateinit var workManager: WorkManager
    private lateinit var driver: TestDriver

    @Before
    fun setUp() {
        context = ApplicationProvider.getApplicationContext()
        gateway = ScriptedSyncGateway()

        val configuration = Configuration.Builder()
            .setWorkerFactory(
                NoteSyncWorkerFactory(gateway)
            )
            .setExecutor(SynchronousExecutor())
            .setTaskExecutor(SynchronousExecutor())
            .build()

        WorkManagerTestInitHelper.initializeTestWorkManager(
            context,
            configuration
        )

        workManager = WorkManager.getInstance(context)
        driver = checkNotNull(
            WorkManagerTestInitHelper.getTestDriver(context)
        ) {
            "TestDriver unavailable: test WorkManager was not initialized"
        }
    }

    // Các test ở mục 8–11 được đặt bên trong
    // class này để dùng chung setup/factory.
}
~~~

**Lưu ý thực thi:**

- Đây là **khung test**: đưa các hàm `@Test` tiếp theo **vào bên trong lớp**. Các ví dụ tách thành từng khối mã để giải thích; khi ghép vào file Kotlin chỉ giữ một bộ import/class hợp lệ.
- Gọi `initializeTestWorkManager` trước `WorkManager.getInstance(context)` ở test. Không cho Application init WorkManager production trước.
- `SynchronousExecutor` làm kết quả dễ quan sát trong các ví dụ `Worker` đồng bộ. Khi dùng `CoroutineWorker`, chọn cấu hình executor/dispatcher phù hợp thay vì giữ giả định mọi lệnh đều sync.
- Mỗi test cần dữ liệu WorkManager/Room biệt lập. Nếu test runner tái sử dụng app process, cần reset các WorkSpecs/WorkManager DB sau khi tất cả executor đã idle, hoặc dùng cơ chế cô lập application/database; tránh test trước ảnh hưởng test sau.
- `WorkManagerTestInitHelper.closeWorkDatabase()` (trên version hỗ trợ) có thể đóng DB khi test teardown, **chỉ gọi khi mọi work/executor đã idle**; không gọi trong callback đang thao tác database hoặc khi các Worker vẫn chạy.
- Không dùng `Thread.sleep()` làm cơ chế chờ: test này chủ yếu dựa trên synchronous executor và WorkManager futures.

### 7.3. Một cách tách test theo trạng thái

~~~text
Test setup:
    new ScriptedSyncGateway()
    new NoteSyncWorkerFactory(gateway)
    initializeTestWorkManager(context, config)
    workManager = WorkManager.getInstance(context)
    driver = getTestDriver(context)

Test:
    gateway.script(...)
    request = noteSyncRequest(...)
    enqueue(request)
    assert before activation
    driver.<trigger>
    assert WorkInfo + gateway calls

Teardown:
    cancel/quiesce remaining test work
    isolate WorkManager DB and data for next test
~~~

Đừng gọi `getTestDriver()` phiên bản **không tham số** vốn đã deprecated; dùng overload nhận `Context`.

---

## 8. Test constraints: khi chưa đủ điều kiện, Worker chưa chạy

### 8.1. Ca chỉ cần network constraint

Giả định request có `NetworkType.CONNECTED` và không có initial delay. Với test scheduler, ta **chưa** báo network constraints đã đạt.

~~~kotlin
import androidx.work.WorkInfo
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Test

@Test
fun connectedConstraint_waitsUntilDriverUnblocks() {
    gateway.script(SyncOutcome.Uploaded)

    val request = noteSyncRequest(
        accountId = "A",
        initialDelayMinutes = 0
    )

    workManager.enqueue(request).result.get()

    // Chưa kích constraint trong test scheduler.
    assertEquals(0, gateway.calls)

    val before = workManager
        .getWorkInfoById(request.id).get()
    assertNotNull(before)
    assertEquals(WorkInfo.State.ENQUEUED, before.state)

    // KHÔNG bật Wi-Fi thật: chỉ báo điều kiện đã met.
    driver.setAllConstraintsMet(request.id)

    val after = checkNotNull(
        workManager.getWorkInfoById(request.id).get()
    )
    assertEquals(1, gateway.calls)
    assertEquals(listOf("A"), gateway.accountCalls)
    assertEquals(WorkInfo.State.SUCCEEDED, after.state)
    assertEquals(
        "UPLOADED",
        after.outputData.getString(KEY_SYNC_STATUS)
    )
}
~~~

**Điều test thực sự chứng minh:**

- `enqueue` không tự vượt network constraint.
- `driver.setAllConstraintsMet` khiến test scheduler coi các constraints đã được đáp ứng.
- Worker được tạo qua factory và gọi gateway cho **account A**.
- Khi gateway trả `Uploaded`, one-time work kết thúc `SUCCEEDED`.
- `outputData` của trạng thái thành công chứa mã `UPLOADED`.

**Điều test không chứng minh:**

- Wi-Fi thiết bị đã bật.
- Internet thật truy cập được.
- Backend production đã nhận dữ liệu.
- Network có lại đúng giây mà JobScheduler chạy trên thiết bị thật.
- WorkManager sẽ không bao giờ bị stop vì Doze hoặc OS quotas.

### 8.2. Đừng assert mỗi state sau khi enqueue mà bỏ kiểm tra số call

Nếu request ở `ENQUEUED`, có thể vì chờ network, delay, backoff, dependency, retry hoặc scheduler chưa dispatch. Việc fake gateway có `calls=0` sau enqueue giúp khẳng định **Worker chưa được chạy trong test đó**. Kết hợp WorkInfo để phân biệt **chưa chạy** với **đã chạy và trả retry**.

### 8.3. Nhiều constraints được bật cùng lúc

~~~kotlin
val constraints = Constraints.Builder()
    .setRequiredNetworkType(NetworkType.CONNECTED)
    .setRequiresCharging(true)
    .setRequiresBatteryNotLow(true)
    .build()
~~~

`setAllConstraintsMet(id)` đánh dấu **tất cả** constraints của work là met. Nó không cho phép bật từng constraint một rồi kiểm tra thứ tự ưu tiên. Nếu cần test riêng “có mạng nhưng chưa sạc”, đưa logic lựa chọn constraint vào lớp scheduler hoặc dùng test harness khả năng điều khiển từng nguồn; **TestDriver API này không có `setCharging(false)`**.

---

## 9. Test initial delay: không cần chờ mười phút

### 9.1. One-time request chỉ có delay

Để cô lập delay, tạo request **không có network constraint**:

~~~kotlin
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkInfo
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit
import org.junit.Assert.assertEquals
import org.junit.Test

@Test
fun initialDelay_isControlledWithoutSleeping() {
    gateway.script(SyncOutcome.Uploaded)

    val request =
        OneTimeWorkRequestBuilder<NoteSyncWorker>()
            .setInputData(
                workDataOf(KEY_ACCOUNT_ID to "A")
            )
            .setInitialDelay(10, TimeUnit.MINUTES)
            .build()

    workManager.enqueue(request).result.get()

    assertEquals(0, gateway.calls)
    assertEquals(
        WorkInfo.State.ENQUEUED,
        workManager.getWorkInfoById(
            request.id
        ).get()!!.state
    )

    // Giả lập delay hoàn tất, không ngủ 10 phút.
    driver.setInitialDelayMet(request.id)

    val info = checkNotNull(
        workManager.getWorkInfoById(request.id).get()
    )
    assertEquals(1, gateway.calls)
    assertEquals(WorkInfo.State.SUCCEEDED, info.state)
}
~~~

Nếu test này phải `Thread.sleep(600_000)`, bạn chưa dùng đúng `TestDriver`.

### 9.2. Request có cả network constraint lẫn delay

~~~kotlin
import androidx.work.WorkInfo
import org.junit.Assert.assertEquals
import org.junit.Test

@Test
fun combinedDelayAndConstraint_needBothConditions() {
    gateway.script(SyncOutcome.Uploaded)

    val request = noteSyncRequest(
        accountId = "A",
        initialDelayMinutes = 10
    )

    workManager.enqueue(request).result.get()
    assertEquals(0, gateway.calls)

    driver.setAllConstraintsMet(request.id)

    // Delay vẫn chưa được đánh dấu đáp ứng.
    assertEquals(0, gateway.calls)

    driver.setInitialDelayMet(request.id)

    assertEquals(1, gateway.calls)
    assertEquals(
        WorkInfo.State.SUCCEEDED,
        workManager.getWorkInfoById(
            request.id
        ).get()!!.state
    )
}
~~~

Có thể đảo thứ tự hai lần gọi `driver`. Trong cả hai trường hợp, mục tiêu test là **Worker chỉ được chạy khi tổng thể điều kiện được xem là đáp ứng**. Nếu app thật còn giới hạn khác (dependency, unique work, quota), các yếu tố đó phải được kiểm tra riêng.

### 9.3. Không dùng `setInitialDelayMet` để giả lập retry backoff như đồng hồ thật

`setInitialDelayMet` được mô tả cho **initial delay của OneTimeWorkRequest**. Đây không phải API phổ quát `advanceClockBy` cho mọi backoff. Trong WorkManager test scheduler, bạn có thể kích lượt retry qua điều kiện WorkSpec (xem mục 10), nhưng test đó chứng minh **retry transition** chứ không chứng minh **10 giây thực sự đã trôi qua**.

Nếu cần test công thức lịch, dùng `Clock`/`RunnableScheduler` được inject ở lớp scheduling và chiến lược time-based test phù hợp. Ở chế độ `USE_TIME_BASED_SCHEDULING`, hai phương thức driver set-delay không được dùng.

---

## 10. Test retry: lỗi tạm thời → ENQUEUED → thành công

### 10.1. Một lần retry rồi thành công

Fake trả `TemporaryServerError` ở lượt 1 và `Uploaded` ở lượt 2. Request có network constraint để test driver điều khiển việc chạy tiếp.

~~~kotlin
import androidx.work.WorkInfo
import org.junit.Assert.assertEquals
import org.junit.Test

@Test
fun temporaryError_retriesAndThenSucceeds() {
    gateway.script(
        SyncOutcome.TemporaryServerError,
        SyncOutcome.Uploaded
    )

    val request = noteSyncRequest("A")
    workManager.enqueue(request).result.get()

    assertEquals(0, gateway.calls)

    // Lượt thứ nhất.
    driver.setAllConstraintsMet(request.id)

    val afterFirst = checkNotNull(
        workManager.getWorkInfoById(request.id).get()
    )

    assertEquals(1, gateway.calls)
    assertEquals(
        WorkInfo.State.ENQUEUED,
        afterFirst.state
    )
    assertEquals(1, afterFirst.runAttemptCount)

    // Kích lại work đang ENQUEUED trong test scheduler
    // để kiểm chứng lượt thử lại, không chờ backoff thật.
    driver.setAllConstraintsMet(request.id)

    val afterSecond = checkNotNull(
        workManager.getWorkInfoById(request.id).get()
    )

    assertEquals(2, gateway.calls)
    assertEquals(listOf("A", "A"), gateway.accountCalls)
    assertEquals(
        WorkInfo.State.SUCCEEDED,
        afterSecond.state
    )
    assertEquals(
        "UPLOADED",
        afterSecond.outputData.getString(KEY_SYNC_STATUS)
    )
}
~~~

**Điểm trọng yếu:** `Result.retry()` không biến WorkInfo thành `FAILED`. Sau lượt đầu, nó quay về `ENQUEUED` với runAttemptCount phản ánh lượt đã thử. Trong test scheduler WorkManager, có thể dùng driver kích điều kiện thêm lần nữa để cho lượt retry chạy; không suy điều này có nghĩa thiết bị thực sẽ retry ngay khi có mạng.

### 10.2. Cẩn trọng về sự khác nhau giữa thư viện/mode

Tài liệu AndroidX test scheduler có ví dụ kích lại retry bằng `TestDriver.setAllConstraintsMet`, nhưng lịch thực thi và executor có thể khác khi:

- Phiên bản `work-testing`/`work-runtime` không đồng bộ.
- Dùng `USE_TIME_BASED_SCHEDULING`.
- Worker là `CoroutineWorker` bất đồng bộ với dispatcher riêng.
- Constraint đã được đánh dấu đáp ứng nhưng app cố dùng scheduler thật.
- Test WorkManager bị init hai lần hoặc dùng singleton cũ.

Vì vậy test phải **ghi rõ WorkManager mode** và **chờ completion bằng cơ chế phù hợp**, không chỉ ép `Thread.sleep(100)` rồi hy vọng.

### 10.3. Có retry nhưng chưa thành công thì không gọi đó là lỗi terminal

~~~text
Worker call #1:
  gateway -> TemporaryServerError
  doWork() -> Result.retry()
  WorkInfo.state -> ENQUEUED
  WorkInfo.runAttemptCount -> 1

Worker call #2:
  gateway -> Uploaded
  doWork() -> Result.success()
  WorkInfo.state -> SUCCEEDED
  WorkInfo.runAttemptCount -> 2
~~~

Nếu UI hiển thị trạng thái đồng bộ bằng Room/Flow, ở giữa hai lần nên là “Đang chờ đồng bộ lại”, không phải “Dữ liệu đã mất”. WorkInfo không nên là nguồn duy nhất để xác định **server đã ACK operation**; Room outbox mới giữ dữ liệu và trạng thái sync.

---

## 11. Test retry vượt giới hạn và lỗi không nên retry

### 11.1. Ba lần lỗi tạm thời → FAILED

Theo `NoteSyncWorker` đã định nghĩa, khi `runAttemptCount=2` mà gateway vẫn trả TemporaryServerError, Worker trả `Result.failure()` kèm mã `RETRY_EXHAUSTED`.

~~~kotlin
import androidx.work.WorkInfo
import org.junit.Assert.assertEquals
import org.junit.Test

@Test
fun threeTemporaryFailures_stopAfterThirdAttempt() {
    gateway.script(
        SyncOutcome.TemporaryServerError,
        SyncOutcome.TemporaryServerError,
        SyncOutcome.TemporaryServerError
    )

    val request = noteSyncRequest("A")
    workManager.enqueue(request).result.get()

    driver.setAllConstraintsMet(request.id)
    val first = checkNotNull(
        workManager.getWorkInfoById(request.id).get()
    )
    assertEquals(1, gateway.calls)
    assertEquals(WorkInfo.State.ENQUEUED, first.state)
    assertEquals(1, first.runAttemptCount)

    driver.setAllConstraintsMet(request.id)
    val second = checkNotNull(
        workManager.getWorkInfoById(request.id).get()
    )
    assertEquals(2, gateway.calls)
    assertEquals(WorkInfo.State.ENQUEUED, second.state)
    assertEquals(2, second.runAttemptCount)

    driver.setAllConstraintsMet(request.id)
    val third = checkNotNull(
        workManager.getWorkInfoById(request.id).get()
    )
    assertEquals(3, gateway.calls)
    assertEquals(WorkInfo.State.FAILED, third.state)
    assertEquals(
        "RETRY_EXHAUSTED",
        third.outputData.getString(KEY_SYNC_STATUS)
    )
}
~~~

**Thử giới hạn tối đa không đồng nghĩa từ bỏ dữ liệu:** đây là chính sách *cho request hiện tại* `FAILED` sau ba lần thử. Room outbox `op-42` vẫn cần ở `PENDING`/`NEEDS_ATTENTION` để lần sau kiểm tra hoặc người dùng chủ động retry; không được xóa ghi chú khỏi Room.

### 11.2. Lỗi vĩnh viễn phải đi đúng nhánh ngay

~~~kotlin
import androidx.work.WorkInfo
import org.junit.Assert.assertEquals
import org.junit.Test

@Test
fun loginRequired_failsWithoutRetryStorm() {
    gateway.script(SyncOutcome.LoginRequired)

    val request = noteSyncRequest("A")
    workManager.enqueue(request).result.get()
    driver.setAllConstraintsMet(request.id)

    val info = checkNotNull(
        workManager.getWorkInfoById(request.id).get()
    )

    assertEquals(1, gateway.calls)
    assertEquals(WorkInfo.State.FAILED, info.state)
    assertEquals(
        "LOGIN_REQUIRED",
        info.outputData.getString(KEY_SYNC_STATUS)
    )
}
~~~

Với HTTP 401, ứng dụng có thể làm token refresh hợp lệ trước khi kết luận `LoginRequired`; **đừng** gọi `Result.retry()` vô hạn cho một session không còn quyền. Cũng không upload dữ liệu thuộc A bằng credential B chỉ vì B đang đăng nhập.

### 11.3. Input thiếu account → FAILED mà không gọi gateway

~~~kotlin
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkInfo
import org.junit.Assert.assertEquals
import org.junit.Test

@Test
fun noAccountId_failsBeforeSyncGateway() {
    gateway.script()

    // Không có input account_id; cũng không khai
    // network constraint nên chạy ngay sau enqueue.
    val request =
        OneTimeWorkRequestBuilder<NoteSyncWorker>()
            .build()

    workManager.enqueue(request).result.get()

    val info = checkNotNull(
        workManager.getWorkInfoById(request.id).get()
    )
    assertEquals(0, gateway.calls)
    assertEquals(WorkInfo.State.FAILED, info.state)
    assertEquals(
        "MISSING_ACCOUNT",
        info.outputData.getString(KEY_SYNC_STATUS)
    )
}
~~~

Đây là guard đầu vào. `Result.failure()` không buộc WorkManager phải chạy lượt tiếp theo chỉ vì đã đủ network.

### 11.4. Lỗi trong Worker khác Worker trả `Result.failure()`

Nếu fake ném một exception không được catch (ví dụ `IllegalStateException("Unexpected Worker attempt")`), scheduler có thể ghi lỗi worker theo cơ chế của thư viện; test không nên xem đó là kịch bản HTTP 503 bình thường. **Script fake đủ số kết quả** và assert rõ số lần chạy. Production cũng không nên catch tất cả exception rồi chuyển thành retry: có thể che bug code không thể tự hồi phục.

### 11.5. Huỷ work khác với retry

`TestDriver` được mô tả là cần UUID của work **đang được enqueue**; gọi `setAllConstraintsMet` sau khi request đã `CANCELLED` có thể ném `IllegalArgumentException`, không phải một assertion hợp lệ. Vì vậy hãy **không gọi driver sau cancel**, chỉ assert `CANCELLED` và gateway chưa chạy:

~~~kotlin
import androidx.work.WorkInfo
import org.junit.Assert.assertEquals
import org.junit.Test

@Test
fun cancelledBeforeConstraintMet_neverCallsGateway() {
    gateway.script(SyncOutcome.Uploaded)
    val request = noteSyncRequest("A")

    workManager.enqueue(request).result.get()
    workManager.cancelWorkById(request.id).result.get()

    val info = checkNotNull(
        workManager.getWorkInfoById(request.id).get()
    )
    assertEquals(WorkInfo.State.CANCELLED, info.state)
    assertEquals(0, gateway.calls)
    // Không gọi driver với ID đã CANCELLED.
}
~~~

**Bài học:** id chưa enqueue và id đã terminal không phải đối tượng hợp lệ để ép điều kiện. Nếu muốn kiểm tra cancellation **đang RUNNING**, phải dựng Worker có latch/cancellation signal và test stop/cancel thực sự, không chỉ cancel khi đang đợi constraint.

---

## 12. Test PeriodicWorkRequest và tại sao state không SUCCEEDED

### 12.1. Periodic Work giữ lịch cho kỳ tiếp theo

Một `PeriodicWorkRequest` thích hợp cho công việc có chu kỳ và **không yêu cầu đúng một thời điểm cố định**. Với Sổ tay, nó có thể được dùng để kiểm tra outbox định kỳ (nếu thực sự có yêu cầu sản phẩm); thay đổi ngay sau khi người dùng lưu note thường vẫn cần one-time unique work.

~~~kotlin
import androidx.work.PeriodicWorkRequestBuilder
import java.util.concurrent.TimeUnit

val periodic = PeriodicWorkRequestBuilder<NoteSyncWorker>(
    15,
    TimeUnit.MINUTES
)
    .setInputData(
        workDataOf(KEY_ACCOUNT_ID to "A")
    )
    .build()
~~~

### 12.2. Test kỳ thứ hai bằng TestDriver

~~~kotlin
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkInfo
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit
import org.junit.Assert.assertEquals
import org.junit.Test

@Test
fun periodicWork_reEnqueuesAfterEachSuccessfulRun() {
    gateway.script(
        SyncOutcome.Uploaded,
        SyncOutcome.Uploaded
    )

    val request =
        PeriodicWorkRequestBuilder<NoteSyncWorker>(
            15,
            TimeUnit.MINUTES
        )
            .setInputData(
                workDataOf(KEY_ACCOUNT_ID to "A")
            )
            .build()

    workManager.enqueue(request).result.get()

    // Trong synchronous test scheduler, periodic không có
    // initial delay có thể chạy kỳ đầu khi enqueue.
    assertEquals(1, gateway.calls)

    val first = checkNotNull(
        workManager.getWorkInfoById(request.id).get()
    )
    assertEquals(WorkInfo.State.ENQUEUED, first.state)

    // Giả lập một period tiếp theo đã đến.
    driver.setPeriodDelayMet(request.id)

    val second = checkNotNull(
        workManager.getWorkInfoById(request.id).get()
    )
    assertEquals(2, gateway.calls)
    assertEquals(WorkInfo.State.ENQUEUED, second.state)
}
~~~

**Phân biệt:**

- Không đợi 15 phút trong test.
- Không assert `SUCCEEDED` cho toàn bộ request.
- `runAttemptCount` có thể reset sau kỳ thành công; dùng `gateway.calls` để đếm tổng số kỳ trong test.
- Không dùng `setPeriodDelayMet` cho `OneTimeWorkRequest`.
- Lỗi tạm thời trong periodic work có thể retry **trong kỳ đó** theo backoff; một `Result.success()` hoàn tất kỳ và chờ kỳ sau, khác `Result.retry()`.

### 12.3. Periodic cũng có thể có constraints

Nếu periodic request đòi `NetworkType.CONNECTED`:

~~~text
Initial period eligible, network constraint chưa met:
  → Không chạy.

TestDriver.setAllConstraintsMet(id):
  → Kỳ hiện tại có thể chạy.

Sau kỳ success:
  → ENQUEUED chờ khoảng tiếp theo.

TestDriver.setPeriodDelayMet(id):
  → Giả lập tới kỳ sau.
  → Nếu constraints chưa phù hợp trong test scheduler,
     còn phải bảo đảm các điều kiện tương ứng.
~~~

Không nên viết test chỉ assert một lần `setPeriodDelayMet` là tất cả điều kiện đều được đáp ứng nếu request cũng có charging/network/battery constraints.

---

## 13. Unit test CoroutineWorker mà không khởi động WorkManager

### 13.1. Vì sao cần tách một lớp test khác?

Sổ tay production thường dùng `CoroutineWorker` vì Room/Retrofit/Flow sử dụng API suspend. Với `TestDriver` ta test lịch/constraint của WorkManager; còn các nhánh `doWork()` có thể test trực tiếp bằng `TestListenableWorkerBuilder`, nhất là khi cần kiểm tra coroutine cancellation hoặc dispatcher.

### 13.2. CoroutineWorker và một fake suspend gateway

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import java.io.IOException

interface SuspendNoteSyncGateway {
    suspend fun pushPending(
        accountId: String
    ): SyncOutcome
}

class CoroutineNoteSyncWorker(
    context: Context,
    params: WorkerParameters,
    private val gateway: SuspendNoteSyncGateway
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val accountId = inputData.getString(KEY_ACCOUNT_ID)
            ?: return Result.failure(
                workDataOf(
                    KEY_SYNC_STATUS to "MISSING_ACCOUNT"
                )
            )

        val outcome = try {
            gateway.pushPending(accountId)
        } catch (cancelled: kotlinx.coroutines.CancellationException) {
            throw cancelled
        } catch (io: IOException) {
            SyncOutcome.TemporaryServerError
        }

        return when (outcome) {
            SyncOutcome.Uploaded -> Result.success(
                workDataOf(KEY_SYNC_STATUS to "UPLOADED")
            )

            SyncOutcome.TemporaryServerError ->
                if (runAttemptCount < 2) {
                    Result.retry()
                } else {
                    Result.failure(
                        workDataOf(
                            KEY_SYNC_STATUS to "RETRY_EXHAUSTED"
                        )
                    )
                }

            SyncOutcome.LoginRequired -> Result.failure(
                workDataOf(KEY_SYNC_STATUS to "LOGIN_REQUIRED")
            )

            SyncOutcome.InvalidPayload -> Result.failure(
                workDataOf(KEY_SYNC_STATUS to "INVALID_PAYLOAD")
            )
        }
    }
}
~~~

**Chủ ý:** `CancellationException` được rethrow, không chuyển thành retry mù. WorkManager có thể stop coroutine vì constraint thay đổi/cancel; cần tôn trọng cancellation để không upload sau khi user logout hoặc request bị stop.

### 13.3. Factory cho CoroutineWorker

~~~kotlin
import android.content.Context
import androidx.work.ListenableWorker
import androidx.work.WorkerFactory
import androidx.work.WorkerParameters

class CoroutineSyncTestFactory(
    private val gateway: SuspendNoteSyncGateway
) : WorkerFactory() {
    override fun createWorker(
        appContext: Context,
        workerClassName: String,
        workerParameters: WorkerParameters
    ): ListenableWorker? =
        if (
            workerClassName ==
                CoroutineNoteSyncWorker::class.java.name
        ) {
            CoroutineNoteSyncWorker(
                appContext,
                workerParameters,
                gateway
            )
        } else null
}
~~~

### 13.4. TestListenableWorkerBuilder kiểm tra riêng nhánh retry

~~~kotlin
import androidx.test.core.app.ApplicationProvider
import androidx.work.ListenableWorker
import androidx.work.testing.TestListenableWorkerBuilder
import androidx.work.workDataOf
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@Test
fun coroutineWorker_503OnSecondAttempt_returnsRetry() =
    runTest {
        val context =
            ApplicationProvider.getApplicationContext<
                android.content.Context
            >()

        val fake = object : SuspendNoteSyncGateway {
            override suspend fun pushPending(
                accountId: String
            ): SyncOutcome {
                assertEquals("A", accountId)
                return SyncOutcome.TemporaryServerError
            }
        }

        val worker =
            TestListenableWorkerBuilder<
                CoroutineNoteSyncWorker
            >(context)
                .setWorkerFactory(
                    CoroutineSyncTestFactory(fake)
                )
                .setInputData(
                    workDataOf(KEY_ACCOUNT_ID to "A")
                )
                .setRunAttemptCount(1)
                .build()

        val result = worker.doWork()
        assertEquals(
            ListenableWorker.Result.retry(),
            result
        )
    }
~~~

**Test này không dùng `TestDriver`** và không cần enqueue WorkRequest; nó mô phỏng trực tiếp `runAttemptCount=1`. Nó chỉ chứng minh `CoroutineWorker.doWork()` trả retry đúng nhánh, **không** chứng minh scheduler đã re-enqueue hay delay đã đạt. Để kiểm tra tổng thể, vẫn cần các test WorkManager integration như mục 8–12.

### 13.5. Vì sao không lạm dụng SynchronousExecutor với CoroutineWorker?

- `CoroutineWorker` sử dụng coroutine dispatcher; có code chờ Flow, Retrofit hoặc background threading.
- `SynchronousExecutor` chỉ đổi cách chạy một số Runnable, không làm mọi suspend API chạy ngay.
- Khi test coroutine, dùng `kotlinx.coroutines.test` và inject `CoroutineDispatcher`/repository thích hợp; nếu có race, dùng `runCurrent()`/`advanceUntilIdle()` trong unit test quản lý dispatcher do bạn sở hữu.
- Với WorkManager integration chạy CoroutineWorker, dùng `WorkManagerTestInitHelper.ExecutorsMode.PRESERVE_EXECUTORS` khi cần giữ executor thật và **đợi WorkInfo bằng cơ chế bất đồng bộ có timeout**, không tự giả định `enqueue().result.get()` đã đợi `doWork()`.
- `USE_TIME_BASED_SCHEDULING` dành cho test clock/scheduler nâng cao, khác cách gọi `setInitialDelayMet` của bài này.

---

## 14. Test Room outbox và idempotency qua các lần retry

### 14.1. Đồng bộ thành công chỉ khi server ACK dữ liệu

`WorkInfo.State.SUCCEEDED` chứng minh Worker báo hoàn thành, nhưng **không đủ để chứng minh dữ liệu đã được lưu một lần trên backend**. Với Sổ tay offline-first, cần kiểm tra:

1. Ghi chú text vẫn ở Room khi offline.
2. Outbox operation `op-42` tồn tại trước khi Worker chạy.
3. Gateway trả 503/timeout → outbox vẫn còn.
4. Backend có thể đã commit trước khi response timeout; retry cùng `operationId` không tạo thêm note.
5. Khi backend ACK, Room transaction đánh dấu/dequeue operation.
6. WorkInfo `SUCCEEDED` **và** outbox đã ACK, backend chỉ có một side effect.
7. Nếu account đổi, Worker không lấy token B để gửi dữ liệu A.

### 14.2. Fake server có hiệu ứng một lần

~~~kotlin
class FakeIdempotentNoteServer {
    private val accepted = mutableSetOf<String>()

    @Synchronized
    fun accept(
        accountId: String,
        operationId: String
    ) {
        accepted.add("$accountId:$operationId")
    }

    @Synchronized
    fun distinctAcceptedCount(): Int = accepted.size
}
~~~

Production cần idempotency ở backend database/API dựa trên `operationId` (và owner/tenant scope), không phải `MutableSet` trong một process; fake trên chỉ để kiểm tra kỳ vọng.

### 14.3. Giả lập response bị mất sau khi server commit

~~~kotlin
class LostReplyGateway(
    private val server: FakeIdempotentNoteServer
) : NoteSyncGateway {
    var calls = 0
        private set

    var outboxPending = true
        private set

    override fun pushPending(
        accountId: String
    ): SyncOutcome {
        calls++
        server.accept(
            accountId = accountId,
            operationId = "op-42"
        )

        return if (calls == 1) {
            // Server ĐÃ nhận op-42, nhưng client không
            // thấy ACK do kết nối rớt sau commit.
            SyncOutcome.TemporaryServerError
        } else {
            outboxPending = false
            SyncOutcome.Uploaded
        }
    }
}
~~~

Lượt đầu có thể bị ứng dụng hiểu là lỗi tạm; ở lần sau, server **deduplicate**. Đây là ca phân biệt **số HTTP attempts** với **số thao tác nghiệp vụ trên backend**.

### 14.4. Test driver và fake server phối hợp

Test này dùng **WorkManagerTestInitHelper + NoteSyncWorkerFactory(LostReplyGateway)** giống mục 7, nhưng tạo một test instance riêng:

~~~kotlin
import androidx.test.core.app.ApplicationProvider
import androidx.work.Configuration
import androidx.work.WorkInfo
import androidx.work.WorkManager
import androidx.work.testing.SynchronousExecutor
import androidx.work.testing.WorkManagerTestInitHelper
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

@Test
fun lostServerReply_retryDoesNotDuplicateNote() {
    val server = FakeIdempotentNoteServer()
    val lossyGateway = LostReplyGateway(server)

    // Với test riêng, khởi tạo trước khi lấy instance.
    // Đặt test này trong một test fixture có WorkManager
    // chưa được init; không init chồng bên trong class
    // có @Before đã khởi tạo instance khác.
    val context =
        ApplicationProvider.getApplicationContext<
            android.content.Context
        >()

    val config = Configuration.Builder()
        .setWorkerFactory(
            NoteSyncWorkerFactory(lossyGateway)
        )
        .setExecutor(SynchronousExecutor())
        .setTaskExecutor(SynchronousExecutor())
        .build()

    WorkManagerTestInitHelper.initializeTestWorkManager(
        context,
        config
    )

    val wm = WorkManager.getInstance(context)
    val d = checkNotNull(
        WorkManagerTestInitHelper.getTestDriver(context)
    )

    val request = noteSyncRequest("A")
    wm.enqueue(request).result.get()

    d.setAllConstraintsMet(request.id)

    val first = checkNotNull(
        wm.getWorkInfoById(request.id).get()
    )

    assertEquals(1, lossyGateway.calls)
    assertTrue(lossyGateway.outboxPending)
    assertEquals(1, server.distinctAcceptedCount())
    assertEquals(WorkInfo.State.ENQUEUED, first.state)

    d.setAllConstraintsMet(request.id)

    val second = checkNotNull(
        wm.getWorkInfoById(request.id).get()
    )
    assertEquals(2, lossyGateway.calls)
    assertFalse(lossyGateway.outboxPending)
    assertEquals(1, server.distinctAcceptedCount())
    assertEquals(WorkInfo.State.SUCCEEDED, second.state)
}
~~~

**Ghi chú khi lắp vào project:** đây là test **độc lập trong một fixture riêng** với WorkManager chưa init; nếu bạn ghép nó vào class `NoteSyncWorkManagerTest` ở mục 7 thì phải sửa để sử dụng chung setup, **không gọi initializeTestWorkManager hai lần trong một test**. Mục tiêu là minh họa cụ thể idempotency; dự án thật nên trích `initialize(gateway)` thành helper dùng trước mỗi test để tránh lặp code.

### 14.5. Khi thay fake bằng Room thật

Trong instrumented test có Room in-memory database (được tạo riêng cho test), hãy:

~~~text
Given:
  note-17 và outbox op-42 của A tồn tại.
  server fake chưa nhận op-42.

When:
  WorkManager enqueue Sync(A).
  TestDriver cho constraint met.
  Gateway lần 1 mất response sau commit.

Then:
  Outbox op-42 vẫn PENDING.
  Server fake đã nhận 1 operation.

When:
  TestDriver cho retry run.
  Gateway lần 2 trả ACK op-42.

Then:
  Outbox op-42 chuyển ACKED hoặc bị xóa theo policy.
  Note text vẫn ở Room.
  Server fake có 1 operation, không 2.
  WorkInfo SUCCEEDED.
~~~

**Quan trọng:** Room thật và mock backend có transaction/lifecycle riêng. WorkManager test DB không phải chính database ứng dụng; hai nơi lưu dữ liệu phải được cách ly có chủ đích. Một test fake Gateway đơn giản chưa chứng minh Room transaction, nên cần ít nhất một integration test DAO/outbox độc lập.

---

## 15. Kiểm tra WorkInfo mà không lẫn thuật ngữ

### 15.1. Những thuộc tính hữu ích

~~~kotlin
val info = checkNotNull(
    workManager.getWorkInfoById(request.id).get()
)

val state = info.state
val attemptsStarted = info.runAttemptCount
val tags = info.tags
val output = info.outputData
~~~

| Thuộc tính | Nên dùng để | Không dùng để |
|---|---|---|
| `state` | Assert `ENQUEUED/SUCCEEDED/FAILED/CANCELLED` | Chứng minh server đã ACK khi Worker code không đảm bảo |
| `runAttemptCount` | Assert số attempt đã bắt đầu | Đếm toàn bộ các chu kỳ periodic thành công từ trước |
| `tags` | Xác minh định danh/debug theo work | Authorize tài khoản |
| `outputData` | Đọc kết quả terminal success/failure | Giữ raw secret hoặc dữ liệu lớn |
| `nextScheduleTimeMillis` | Xem mốc sớm nhất đủ điều kiện theo scheduling/backoff | Assert OS bắt đầu chính xác ở timestamp |
| `stopReason` | Chẩn đoán công việc bị stop trên API/version phù hợp | Phân biệt retry bằng mỗi runAttemptCount |

### 15.2. “Đợi WorkManager xong” phải có điều kiện dừng

Trong test đồng bộ `Worker`, future `enqueue().result.get()` kết hợp TestDriver thường đủ để quan sát state cuối từng trigger. Với `CoroutineWorker` hoặc tác vụ bất đồng bộ, cần đợi kết quả theo Flow/future với **timeout** và môi trường dispatcher kiểm soát; đừng:

~~~kotlin
// SAI: không chứng minh điều kiện scheduler đã đạt.
Thread.sleep(2_000)
assertEquals(
    WorkInfo.State.SUCCEEDED,
    workManager.getWorkInfoById(request.id).get()!!.state
)
~~~

Với Worker bị retry, **không đợi `isFinished`** ngay sau lượt đầu: state `ENQUEUED` là đúng và chưa terminal. Một helper đợi tới terminal có thể treo/timeout khi bạn chưa kích lần thử tiếp theo.

### 15.3. Không đợi một request bị backoff tự nhiên trong test driver

Mục tiêu TestDriver là điều khiển transition. Trong test này:

~~~text
After first retry:
   assert state ENQUEUED and attempts == 1.
Then:
   driver.setAllConstraintsMet(id) again.
After success:
   assert state SUCCEEDED and attempts == 2.
~~~

Đừng chờ 10 giây rồi mới gọi lại driver: test sẽ chậm và không tăng độ tin cậy của logic chuyển trạng thái. Nếu muốn **đo lộ trình backoff**, xây test scheduler dùng fake clock/`USE_TIME_BASED_SCHEDULING` theo thư viện đang dùng và kiểm tra `nextScheduleTimeMillis`, không gom hai loại kiểm thử thành một.

### 15.4. Khi work có dependency/chain

Nếu dùng `workManager.beginWith(upload).then(cleanup).enqueue()`:

- Worker sau có thể ở `BLOCKED` trong lúc prerequisite chưa `SUCCEEDED`.
- `setAllConstraintsMet(cleanup.id)` không làm prerequisite thành công thay nó.
- `Result.failure` ở prerequisite ảnh hưởng dependent work theo WorkManager semantics.
- Có thể đặt driver trên work trước, assert transition, rồi kiểm tra work sau.
- Không dùng Worker subclass name để tìm ID; giữ `request.id` do builder tạo hoặc truy vấn unique work/tag đúng scope.

---

## 16. Test khi account đổi, mạng mất giữa chừng và cancellation

### 16.1. Constraint met không có nghĩa mạng sẽ giữ ổn định

~~~text
T0 WorkRequest cần network CONNECTED.
T1 Driver cho all constraints met.
T2 Worker bắt đầu.
T3 Trong production, mạng rớt khi HTTP đang gửi.
T4 Gateway trả IOException/timeout.
T5 Worker trả Result.retry().
T6 WorkManager chờ điều kiện + backoff rồi thử lại.
~~~

Test driver chỉ giúp điều khiển T1/T6 ở **test scheduler**; muốn kiểm tra T3→T4, dùng FakeGateway/MockWebServer fault injection. Test cần assert outbox vẫn pending và không phát sinh operation trùng.

### 16.2. Logout A/login B khi Worker A đang chạy

Nguy cơ:

~~~text
Request Sync(A) được enqueue.
Worker chuẩn bị gửi outbox A.
Session logout A/login B.
Worker lấy "current token" của B.
Server nhận note A dưới account B.
~~~

Để ngăn:

1. WorkRequest chứa opaque `accountId=A` (không chứa token/PII).
2. Worker kiểm tra session/account epoch phù hợp trước thao tác; không dùng `currentAccount` một cách mù.
3. Gateway/backend enforce authenticated owner; B không được tải dữ liệu A.
4. Khi logout, cancel/reconcile work theo policy account A; dữ liệu outbox A vẫn còn trong Room đúng scope.
5. Test fake Gateway ghi `accountCalls`, assert mọi attempt của work A đều cho account A, không tự chuyển sang B.
6. Nếu Worker bị stop/cancel trong lúc HTTP request, không giả định backend chưa commit; retry/restore phải idempotent.

**Không dùng cancel như một thao tác rollback server**. Canceled WorkRequest có thể đã gửi bytes và backend đã commit trước khi nhận cancellation.

### 16.3. Một test cần latch nếu muốn dừng Worker đang RUNNING

Với Worker đồng bộ rất nhanh (fake trả ngay), test hiếm khi quan sát được `RUNNING`. Nếu yêu cầu thử `stopRunningWorkWithReason` hoặc cancel khi in-flight:

- Dùng fake gateway có `CountDownLatch` hoặc suspend `CompletableDeferred`.
- Chạy WorkManager với executor **không bị đồng bộ hóa vào test thread** để tránh deadlock.
- Khi gateway báo “đã bắt đầu”, gọi stop/cancel một cách có kiểm soát.
- Nhả latch/cancel request; assert Worker tôn trọng stop và outbox không mất.
- Không kỳ vọng mọi version/nền tảng đều có cùng stop reason; kiểm tra API hỗ trợ.
- Phải đảm bảo test cleanup nhả latch kể cả assertion thất bại.

Đây là **test cancellation**, khác với test `Result.retry()` sau một lỗi API.

### 16.4. Không dùng runtime permission làm điều kiện cho sync dữ liệu

WorkManager sync ghi chú Room có thể cần Internet, auth và chính sách pin, **không liên quan `POST_NOTIFICATIONS`, camera, GPS** nếu chỉ gửi text data. Khi notification permission bị từ chối, Worker vẫn có thể chạy theo constraint mạng. TestDriver không xin runtime permission, và Worker không được hiển thị permission dialog từ nền.

### 16.5. Khi user xóa note trong lúc Worker đang retry

~~~text
T0 outbox op-42 UPSERT note-17.
T1 Worker lần 1 gửi, timeout.
T2 User xóa note-17, Room sinh op-43 DELETE.
T3 Worker lần 2 chạy lại.
~~~

Không “làm sống lại” một note đã bị xóa chỉ vì Worker retry payload cũ; repository cần revision/order và idempotency, backend xử lý op-42/op-43 đúng thứ tự hoặc có conflict resolution. TestDriver chỉ điều khiển **khi nào Worker chạy lại**; test gateway/Room phải kiểm tra tính đúng đắn của các thao tác nghiệp vụ.

---

## 17. Những giới hạn của TestDriver và cách chọn test khác

| Cần chứng minh | TestDriver có đủ không? | Test bổ sung |
|---|---|---|
| Constraint đã được giả lập đáp ứng | **Có** | `setAllConstraintsMet` |
| Initial delay được giả lập kết thúc | **Có** | `setInitialDelayMet` |
| Period interval được giả lập kết thúc | **Có** | `setPeriodDelayMet` |
| Worker trả retry rồi ENQUEUED | **Có, ở test WorkManager** | WorkInfo assertion |
| Retry sau khi fake API hồi phục | **Có, phối hợp fake** | Scripted gateway |
| Backoff thực sự chính xác 10 s | **Không** | Fake Clock/RunnableScheduler hoặc device test |
| Wi-Fi thực tế chuyển trạng thái | **Không** | Emulator/device networking test |
| HTTP mất response sau backend commit | **Không đơn độc** | MockWebServer/backend fault injection |
| Room outbox giữ dữ liệu sau process death | **Không đơn độc** | Room durable/restart test |
| Server nhận đúng một operation | **Không đơn độc** | Backend unique ledger/integration |
| WorkManager được OS khởi động sau reboot | **Không** | Device/system integration test |
| Notification permission hoặc camera APIs | **Không** | Test riêng của feature đó |
| Worker bị stop khi constraint rớt giữa lúc chạy | Chỉ một phần, tùy API/mode | Latch + cancellation/device test |
| Multi-account authorization | **Không đơn độc** | Fake auth và backend account tests |
| Scheduler exact time 20:00 | **Không** | API phù hợp; WorkManager không bảo đảm exact |

### 17.1. Test deterministic không được giả là test production

Một ca `TestDriver.setAllConstraintsMet` thành công cho biết logic scheduler **trong test configuration** đã kích Worker. Nó không cam kết app sẽ luôn hoạt động như thế trên mọi thiết bị có Doze, data saver, OEM restrictions, network metering hoặc quota. Mục tiêu là **kiểm chứng chính xác logic ứng dụng và state machine**, sau đó dùng một số device tests đại diện để phát hiện vấn đề tích hợp hệ thống.

### 17.2. Cập nhật API WorkManager cần chú ý

WorkManager có thêm các thuộc tính `WorkInfo` và mode test qua các bản AndroidX. Khi sao chép ví dụ:

- So sánh version `work-testing` và `work-runtime-ktx`.
- Xem API docs theo artifact đã dùng cho `WorkManagerTestInitHelper.ExecutorsMode`, `TestDriver`, `TestListenableWorkerBuilder`.
- Một số ví dụ cũ dùng `getTestDriver()` không có `Context`; đây là overload đã deprecated.
- Không nhầm `SynchronousExecutor` của `work-testing` với executor thường khác trong app.
- Không trộn `USE_TIME_BASED_SCHEDULING` với `setInitialDelayMet`/`setPeriodDelayMet`.
- Không giả sử `PeriodicWorkRequest` sẽ kết thúc SUCCEEDED.
- Không assert một timestamp absolute từ scheduler như thời điểm chạy OS thật.

---

## 18. Ma trận nghiệm thu TestDriver và retry

Ma trận giả định `WorkManagerTestInitHelper` đã khởi tạo test scheduler, fake gateway được cấu hình trước khi enqueue. Tách điều kiện scheduler, kết quả Worker và nghiệp vụ Room/backend.

| Mã | Điều kiện/diễn biến | Kết quả bắt buộc |
|---|---|---|
| DT-01 | WorkManager chưa test-init | Không lấy nhầm production instance |
| DT-02 | Init WorkManager hai lần | Phát hiện/sửa configuration test |
| DT-03 | `getTestDriver(context)` sau test-init | Nhận driver không null |
| DT-04 | Driver nhận UUID chưa enqueue | Phát hiện sai trình tự; enqueue trước |
| DT-05 | Network constraint chưa met | Gateway calls 0; ENQUEUED |
| DT-06 | Bật network constraint giả lập | Gateway được gọi |
| DT-07 | Initial delay chưa met | Worker chưa chạy |
| DT-08 | Gọi `setInitialDelayMet` | Giả lập delay đã đạt |
| DT-09 | Delay met nhưng network chưa | Chưa chạy |
| DT-10 | Network met nhưng delay chưa | Chưa chạy |
| DT-11 | Delay và network đều met | Worker có thể chạy |
| DT-12 | `setAllConstraintsMet` cho charging+network | Giả lập **tất cả** constraints |
| DT-13 | Giả định TestDriver bật Wi-Fi thật | Sai phạm vi API |
| DT-14 | Worker trả `Result.success()` | One-time SUCCEEDED |
| DT-15 | Worker trả `Result.failure()` | One-time FAILED |
| DT-16 | Worker trả `Result.retry()` | ENQUEUED chờ lượt sau |
| DT-17 | Script TempError→Uploaded | 2 lần chạy, SUCCEEDED |
| DT-18 | Script TempError×3 với max 3 | 3 lần, terminal FAILED |
| DT-19 | LoginRequired | FAILED không retry vô hạn |
| DT-20 | InvalidPayload | FAILED, giữ lỗi chính xác |
| DT-21 | Account ID thiếu trong input | FAILED trước gateway |
| DT-22 | Lượt đầu trong Worker | runAttemptCount = 0 |
| DT-23 | Lượt thứ hai trong Worker | runAttemptCount = 1 |
| DT-24 | WorkInfo sau retry thứ nhất | ENQUEUED, attempts thường = 1 |
| DT-25 | WorkInfo sau retry thứ hai | ENQUEUED, attempts thường = 2 |
| DT-26 | OutputData lúc ENQUEUED | Không coi là output terminal |
| DT-27 | OutputData khi FAILED | Có thể chứa mã lỗi an toàn |
| DT-28 | Backoff exponential base 10 s | Chính sách delay, không exact OS time |
| DT-29 | Dùng driver để đo sleep thật 10 s | Không hợp lệ |
| DT-30 | `USE_TIME_BASED_SCHEDULING` | Không gọi hai hàm driver set-delay |
| DT-31 | Periodic success một kỳ | ENQUEUED cho kỳ sau |
| DT-32 | `setPeriodDelayMet` periodic ID | Có thể chạy kỳ tiếp |
| DT-33 | `setPeriodDelayMet` one-time ID | Không đúng API |
| DT-34 | Periodic runAttemptCount | Reset giữa các kỳ success |
| DT-35 | Periodic có network constraint | Phải đáp ứng constraint phù hợp |
| DT-36 | Retry đang ENQUEUED | Không chờ isFinished ở giữa |
| DT-37 | Async enqueue future hoàn tất | Không mặc định doWork đã xong |
| DT-38 | Custom Worker thiếu WorkerFactory | Phát hiện lỗi tạo Worker |
| DT-39 | Fake script hết mà Worker chạy nữa | Test phát hiện unexpected attempt |
| DT-40 | API timeout sau server commit | Retry không tạo note trùng |
| DT-41 | Hai call cùng op-42 | Server distinct operations = 1 |
| DT-42 | Server ACK lần sau | Outbox ACKED và Worker success |
| DT-43 | `ExistingWorkPolicy.KEEP` | Tránh active unique work trùng |
| DT-44 | Logout A, B login khi Sync(A) pending | Không gửi outbox A bằng token B |
| DT-45 | Cancel work trước constraint | CANCELLED, gateway calls 0 |
| DT-46 | Driver gọi sau CANCELLED | Tránh; UUID không còn enqueued hợp lệ |
| DT-47 | Stop work đang RUNNING | Dùng latch/cancellation test riêng |
| DT-48 | Process chết sau Room commit trước enqueue | Startup recovery re-arm outbox |
| DT-49 | 401 cần login | Không retry vô hạn; không trộn account |
| DT-50 | UI Flow hiển thị sync | Không báo đã sync chỉ vì network met |
| DT-51 | Suspend CoroutineWorker | Test trực tiếp TestListenableWorkerBuilder |
| DT-52 | Async dispatcher trong test | Không tin mọi thứ đều synchronous |
| DT-53 | Fake clock/backoff chuyên sâu | Tách TestDriver set-delay |
| DT-54 | Query `nextScheduleTimeMillis` | Eligible time, không phải actual runtime |
| DT-55 | Emulator đổi mạng thật | Integration khác, không thay unit suite |
| DT-56 | WorkManager DB test rò giữa cases | Cleanup/isolation trước test kế |
| DT-57 | Teardown Worker còn chạy | Không đóng DB trước khi idle |
| DT-58 | work-testing version lệch runtime | Kiểm tra dependency và mode |
| DT-59 | Dữ liệu A còn trong Room khi retry | Không xóa nháp/outbox |
| DT-60 | Worker terminal FAILED sau giới hạn | Dữ liệu vẫn bền, có chính sách xử lý lại |

**Tiêu chí PASS:** test chứng minh **chưa đủ điều kiện thì không gọi gateway**, **đủ điều kiện thì chạy**, **lỗi retry quay về hàng đợi**, **hậu quả sync đúng account và không trùng operation**. Không tuyên bố kiểm thử đã chứng minh kết nối thiết bị, Doze hay backend thật hoạt động chỉ vì các cờ TestDriver đã được kích.

---

## 19. Bài thực hành: đẩy một ghi chú qua ba lượt thử

### 19.1. Dữ kiện kịch bản chính

Đây là **bài tập giả lập**, không cần Wi-Fi hoặc backend thật. Tất cả trạng thái đều do `WorkManagerTestInitHelper`/`TestDriver` và fake gateway điều khiển; **các biến thể độc lập phía sau không được cộng vào kết quả của bài chính**.

~~~text
Ứng dụng: Sổ tay học tập
Account: A
Ghi chú trong Room: note-17
Outbox operationId: op-42
Outbox ban đầu: PENDING
Backend fake ban đầu: không có op-42

OneTimeWorkRequest: NoteSyncWorker
  UUID: request.id (kiểu UUID thật của WorkRequest)
  account_id = A
  Constraint = NetworkType.CONNECTED
  InitialDelay = 10 phút
  BackoffPolicy = EXPONENTIAL
  Backoff base = 10 giây
  Chính sách Worker: tối đa 3 attempts

Fake gateway kết quả đúng thứ tự:
  Attempt #1: TemporaryServerError (HTTP 503)
  Attempt #2: TemporaryServerError (timeout)
  Attempt #3: Uploaded (server ACK op-42)

Giả định hai lần đầu backend CHƯA commit op-42.
Lần ba backend commit đúng một operation, Room ACK op-42.
~~~

**Tình huống được định nghĩa rõ để tính toán:** trong Worker, `runAttemptCount` lần lượt là `0, 1, 2`. Driver có thể kích lại work đang `ENQUEUED` mà không đợi backoff thật; không dùng sleep. Trạng thái trong bảng bên dưới là **sau mỗi bước đã hoàn tất** của synchronous test scheduler.

### 19.2. Timeline điều khiển

| Mốc | Thao tác test | Điều kiện |
|---|---|---|
| T0 | `enqueue(request)` | Network chưa met, delay chưa met |
| T1 | `driver.setAllConstraintsMet(request.id)` | Constraint met, delay chưa met |
| T2 | `driver.setInitialDelayMet(request.id)` | Cả hai met; attempt #1 chạy |
| T3 | `driver.setAllConstraintsMet(request.id)` lần tiếp | Kích retry attempt #2 |
| T4 | `driver.setAllConstraintsMet(request.id)` lần tiếp | Kích retry attempt #3 |
| T5 | Đọc WorkInfo + Room outbox + server fake | Kiểm tra cuối |

### 19.3. Câu hỏi tự giải

1. T0 ngay sau enqueue: WorkInfo.state là gì? Gateway calls bao nhiêu?
2. T1 chỉ kích network; Worker có chạy chưa?
3. T2 fake trả 503; Worker phải trả `Result` gì?
4. Sau T2, WorkInfo `FAILED` hay `ENQUEUED`? `runAttemptCount` bao nhiêu?
5. T3 fake timeout; WorkInfo tiếp tục trạng thái nào?
6. T4 fake trả Uploaded; WorkInfo terminal là gì?
7. Tổng số **lượt gọi Worker** và **retry transitions**?
8. Giá trị `runAttemptCount` **bên trong Worker** trong ba lượt?
9. Sau T5, op-42 `PENDING` hay `ACKED`?
10. Backend có bao nhiêu **distinct operations**?
11. Với exponential base 10 s, delay minh họa trước hai retry là bao nhiêu; TestDriver có phải đợi thật?
12. Vì sao `setAllConstraintsMet` không thể khiến fake API 503 thành 200?
13. Gọi TestDriver trước khi enqueue có vấn đề gì?
14. Nếu attempt #3 cũng lỗi tạm, WorkInfo trạng thái cuối nào? Có xóa outbox không?
15. Nếu user A logout và B login giữa T2/T3, test cần kiểm tra gì?
16. Nếu đổi request thành periodic, sau một kỳ success có assert `SUCCEEDED` được không?
17. Vì sao `USE_TIME_BASED_SCHEDULING` không dùng chung `setInitialDelayMet`?
18. Nêu ít nhất năm assertions quan trọng để review test.

### 19.4. Đáp án từng mốc

| Mốc | Gateway calls | WorkInfo.state | WorkInfo.runAttemptCount sau mốc | Outbox |
|---|---:|---|---:|---|
| T0 | 0 | `ENQUEUED` | 0 | `PENDING` |
| T1 | 0 | `ENQUEUED` | 0 | `PENDING` |
| T2 | 1 | `ENQUEUED` sau retry | 1 | `PENDING` |
| T3 | 2 | `ENQUEUED` sau retry | 2 | `PENDING` |
| T4 | 3 | `SUCCEEDED` | 3 | `ACKED` |
| T5 | 3 | `SUCCEEDED` | 3 | `ACKED` |

**Lời giải:**

1. T0: `ENQUEUED` và calls `0` vì chưa có điều kiện.
2. T1: calls vẫn `0`; initial delay còn chờ.
3. T2: Worker trả `Result.retry()` (lượt đầu có `runAttemptCount=0<2`).
4. Sau T2 là `ENQUEUED`, attempts `1`, không phải `FAILED`.
5. T3: Worker trả retry lần hai, WorkInfo `ENQUEUED`, attempts `2`.
6. T4: Worker trả success, WorkInfo `SUCCEEDED`.
7. **3 attempts**, **2 lần Result.retry()**, **1 lần Result.success()**.
8. Bên trong `doWork()` là **0, 1, 2**; WorkInfo sau lần chạy là **1, 2, 3**.
9. Outbox chuyển `ACKED` vì server xác nhận ở lượt thứ ba.
10. **1 distinct operation: op-42**.
11. Minh họa 10 s trước retry đầu và 20 s trước retry tiếp; TestDriver **không đợi thật** 30 giây.
12. Driver tác động test scheduler, fake gateway vẫn trả kết quả đã script.
13. Request ID chưa enqueue; driver có thể ném `IllegalArgumentException`.
14. Lượt ba `runAttemptCount=2` nên trả `Result.failure(RETRY_EXHAUSTED)`, state `FAILED`; **không xóa note/outbox**.
15. Fake gateway và repository phải dùng account A của work, không credential B; backend verify owner và UI không lộ dữ liệu A.
16. Không, periodic sau success quay về `ENQUEUED` cho kỳ sau.
17. Chế độ này dùng Clock/RunnableScheduler, không dùng hai cờ giả lập delay của TestDriver.
18. Assertions tối thiểu: calls=0 trước đủ điều kiện; state ENQUEUED sau retry; runAttemptCount tăng; success sau lượt 3; outbox ACKED và backend distinct count=1. Nên thêm assert tất cả gateway calls thuộc account A.

### 19.5. Tính backoff minh họa

~~~text
Base delay = 10 giây.
Exponential multiplier = 2.

Delay trước Worker attempt #2:
  10 × 2^(1-1) = 10 giây.

Delay trước Worker attempt #3:
  10 × 2^(2-1) = 20 giây.

Tổng backoff lý thuyết = 30 giây.

TestDriver:
  Không đợi 10+20 giây thật.
  Kích test scheduler và assert kết quả trạng thái.
~~~

**Chú ý:** backoff còn chịu giới hạn thư viện và scheduler/constraints; phép tính chỉ minh họa chính sách, không khẳng định trên thiết bị thật lần 2 chạy chính xác lúc +10 giây hoặc lần 3 chính xác +20 giây.

### 19.6. Biến thể độc lập A — Server commit nhưng response mất

~~~text
Attempt #1:
  Server thực sự commit op-42.
  Client không nhận ACK (timeout).
  Worker trả retry; Room outbox vẫn PENDING.

Attempt #2:
  Client gửi lại op-42.
  Server dedupe, không tạo thêm note.
  Client nhận ACK.
  Worker trả success; Room outbox ACKED.
~~~

**Đáp án:** Có **2 HTTP attempts**, **2 Worker attempts**, **1 distinct operation** trên server, outbox `ACKED`. Đây là lý do phải dùng operation ID/idempotency; không thể ngăn tuyệt đối việc gửi lại bytes sau mất response.

### 19.7. Biến thể độc lập B — 401 ngay lượt đầu

Fake trả `LoginRequired` ở attempt #1.

**Đáp án:** Worker trả `Result.failure(LOGIN_REQUIRED)`; WorkInfo `FAILED` và gateway calls `1`, không chạy thêm hai retry. Outbox còn được lưu theo A và chờ người dùng xử lý auth theo chính sách.

### 19.8. Biến thể độc lập C — Periodic hai kỳ

Một periodic request `15 phút` không có constraint, fake trả Uploaded hai lần.

**Đáp án:** Test scheduler có thể chạy kỳ đầu khi enqueue. Gọi `driver.setPeriodDelayMet(id)` để kích kỳ hai. Gateway calls tổng `2`, WorkInfo `ENQUEUED` chờ kỳ sau, không `SUCCEEDED` vĩnh viễn. Run attempt count được reset giữa các kỳ thành công.

### 19.9. Biến thể độc lập D — Muốn chỉ kích một trong hai constraints

Request cần `CONNECTED` và `requiresCharging(true)`. Test muốn đánh dấu **có mạng nhưng chưa cắm sạc**.

**Đáp án:** `setAllConstraintsMet(id)` giả lập **tất cả** constraints met nên **không phù hợp** để kiểm tra từng constraint riêng. Dùng test unit cho logic chọn constraints, test harness chuyên biệt hoặc emulator/device integration cho các tổ hợp; không tự bịa ra `driver.setNetworkOnlyMet(id)`.

### 19.10. Biến thể độc lập E — Lỗi tạm cả ba lượt

~~~text
Attempt #1: TemporaryServerError
Attempt #2: TemporaryServerError
Attempt #3: TemporaryServerError
~~~

**Đáp án:** hai lần retry, lần ba `Result.failure(RETRY_EXHAUSTED)`, WorkInfo `FAILED`, gateway calls `3`. Outbox vẫn có dữ liệu để xử lý/re-enqueue theo policy về sau.

### 19.11. Biến thể độc lập F — Cancel trước khi đủ constraint

Một request đang `ENQUEUED`, user cancel trước `setAllConstraintsMet`.

**Đáp án:** WorkInfo `CANCELLED`, gateway calls `0`. Không gọi driver với UUID terminal để ép thử; test stop khi đang RUNNING phải dùng latch/cancellation test khác.

---

## 20. Các sai lầm thường gặp

| Sai lầm | Tác hại | Cách sửa |
|---|---|---|
| Gọi `doWork()` rồi coi như đã test scheduler | Không kiểm constraints/delay/retry state | Thêm WorkManager integration + TestDriver |
| Đợi Wi-Fi thật cho mọi test | CI flaky, chậm | TestDriver + fake gateway |
| `Thread.sleep(10 phút)` cho initial delay | Rất chậm, không tin cậy | `setInitialDelayMet` |
| Tưởng `setAllConstraintsMet` bật mạng thật | Không mô phỏng backend | Dùng fake/MockWebServer riêng |
| Có delay và constraint nhưng chỉ kích một cái | Worker chưa chạy | Kích đủ cả hai |
| Gọi driver trước `enqueue` | WorkSpec ID không tồn tại | Enqueue trước, đợi operation |
| Dùng ID note làm WorkRequest UUID | Sai loại định danh | Truyền `request.id` |
| Đọc `getTestDriver()` deprecated overload | API cũ, dễ lỗi setup | `getTestDriver(context)` |
| App WorkManager init trước test helper | Double init/no TestDriver | Cô lập Test Application/initializer |
| Không khai `WorkerFactory` | Worker DI không tạo được | Inject fake gateway vào factory |
| Dùng singleton fake giữa mọi test | Cross-test leak | Fake riêng mỗi test và DB isolation |
| Chạy CoroutineWorker với giả định mọi thứ synchronous | Race/deadlock | TestListenableWorkerBuilder/test dispatcher |
| `Result.retry()` nhưng assert `FAILED` | Sai WorkInfo semantics | Assert `ENQUEUED` |
| Chờ terminal ngay sau retry | Test treo | Assert intermediate state, rồi kích lần sau |
| Có retry mà không kiểm `runAttemptCount` | Không biết số lượt chạy | Assert attempt count và gateway calls |
| Test max attempts bằng sleep theo backoff | Chậm và không chuẩn | Kích retry test scheduler |
| Tưởng TestDriver đo đúng exponential delay | Kết luận sai về thời gian | Fake Clock/time-based scheduling riêng |
| Dùng `USE_TIME_BASED_SCHEDULING` cùng set-delay | API ném exception | Chọn một chiến lược thời gian |
| Periodic success assert SUCCEEDED | Sai semantics periodic | Assert ENQUEUED cho kỳ kế |
| Count periodic bằng runAttemptCount | Counter reset sau kỳ success | Đếm fake calls/occurrence riêng |
| Gọi driver sau CANCELLED | ID không enqueued phù hợp | Chỉ assert CANCELLED và calls=0 |
| Fake trả Uploaded mặc định khi hết script | Che Worker chạy thừa | Fake ném lỗi khi unplanned call |
| Bắt mọi Exception rồi retry vô hạn | Che bug/auth failure | Phân loại transient/permanent |
| Trả `Result.failure()` rồi xóa outbox | Mất dữ liệu local | Giữ Room, có manual recovery |
| Worker retry bằng cách tạo WorkRequest mới liên tục | Trùng work và server effects | `Result.retry` + backoff |
| Test chỉ assert số HTTP calls = 1 | Sai khi lost response | Assert distinct server operations = 1 |
| Không có operationId idempotent | Duplicate khi retry | Ledger/unique operation ID backend |
| WorkInfo SUCCEEDED nhưng Room vẫn pending | UI báo sync thành công sai | Kiểm cả Room ACK |
| Dùng credential B sync outbox A | Rò dữ liệu tài khoản | Account scope + backend auth |
| WorkManager Data chứa body/token | Rò dữ liệu nhạy cảm | Chỉ opaque IDs, storage bảo vệ |
| Worker tự xin notification/camera/location | Không liên quan sync text | Tách quyền/tính năng |
| Một test cố gọi worker sản xuất thật qua mạng | Tốn tiền/flaky | Fake repository/HTTP |
| Test Room in-memory rồi tuyên bố process death bền | Không kiểm durable storage | Test restart/DB persisted riêng |
| Đóng WorkManager DB khi Worker còn chạy | Race/deadlock | Chờ idle rồi cleanup |
| Copy Gradle snippet không khớp version | Test APIs khác runtime | Pin cùng work version |
| Không test code sau `Result.retry` khi mạng phục hồi | Chưa chứng minh recovery | Fake error→success, trigger lần sau |

---

## 21. Checklist hoàn thành bài

### Hiểu đúng scheduler và công cụ

- [ ] Biết `TestDriver` thuộc `androidx.work:work-testing`, không phải network simulator.
- [ ] Dùng đúng `WorkManagerTestInitHelper` trước khi truy cập WorkManager test.
- [ ] Không để production initializer và test helper cùng init work scheduler.
- [ ] Lấy driver qua `getTestDriver(context)` và kiểm tra không null.
- [ ] Enqueue request trước khi gọi driver với `request.id`.
- [ ] Nắm `WorkRequest` là cấu hình, `WorkInfo` là trạng thái, `Result` là kết quả một lần Worker.
- [ ] Biết `setAllConstraintsMet` giả lập tất cả constraints.
- [ ] Biết `setInitialDelayMet` dùng cho initial delay của one-time.
- [ ] Biết `setPeriodDelayMet` dùng cho khoảng kỳ periodic.
- [ ] Biết `USE_TIME_BASED_SCHEDULING` không dùng cặp API set-delay của driver.

### Kịch bản one-time và retry

- [ ] Test chưa có constraint → gateway calls=0 và ENQUEUED.
- [ ] Test initial delay chưa đáp ứng → chưa chạy.
- [ ] Test đồng thời delay+constraint → chỉ chạy khi đủ hai.
- [ ] Test `Result.success` → one-time SUCCEEDED.
- [ ] Test `Result.retry` → WorkInfo ENQUEUED, runAttemptCount tăng.
- [ ] Test TempError→Uploaded: hai calls, một success.
- [ ] Test TempError×3: ba calls, terminal FAILED theo worker policy.
- [ ] Test LoginRequired/InvalidPayload: không retry storm.
- [ ] Test input account thiếu → FAILED trước gateway.
- [ ] Không dùng sleep/backoff thời gian thật để kiểm retry scheduler.
- [ ] Nếu cần đo lịch backoff, có fake clock/time-based scheduler riêng.
- [ ] WorkInfo.outputData được dùng đúng trạng thái terminal.

### Periodic, account và dữ liệu

- [ ] Periodic work sau success vẫn ENQUEUED cho kỳ sau.
- [ ] Không dùng runAttemptCount làm tổng số kỳ periodic thành công.
- [ ] Test `ExistingWorkPolicy.KEEP` không tạo request active trùng.
- [ ] Test cancel trước constraint → CANCELLED, gateway calls=0.
- [ ] Không gọi driver với UUID đã terminal chỉ để “chứng minh không chạy”.
- [ ] Worker account A không upload outbox A dưới session B.
- [ ] Lỗi 503/timeout không xóa Room note/outbox.
- [ ] Backend có operationId idempotent cho retry.
- [ ] HTTP timeout sau server commit → hai calls nhưng một backend effect.
- [ ] Chỉ mark outbox ACK sau server ACK hợp lệ; không dựa vào network-met.
- [ ] Terminal FAILED không tự xóa dữ liệu.
- [ ] Có kế hoạch re-arm outbox sau process death/enqueue error.

### Test setup, ổn định và an toàn

- [ ] Fake gateway riêng từng test, script đầy đủ, phát hiện unexpected calls.
- [ ] `WorkerFactory` chèn đúng gateway và trả null cho Worker không quản lý.
- [ ] Không trộn test-init WorkManager hai lần trong cùng fixture.
- [ ] Đóng test WorkManager DB/chạy cleanup khi đã idle.
- [ ] Với CoroutineWorker, test `doWork` qua `TestListenableWorkerBuilder` khi phù hợp.
- [ ] Phân biệt unit test gateway, Worker direct test và WorkManager integration test.
- [ ] Có CI/emulator test riêng cho process death, network change thật, Room persistence.
- [ ] Không lưu access token, nội dung ghi chú hoặc bí mật vào WorkManager Data/log.
- [ ] Không hứa WorkManager chạy đúng phút/giây chỉ vì TestDriver pass.
- [ ] Tài liệu test ghi rõ WorkManager version, executor mode, test runner và môi trường.

**Kết luận:** `TestDriver` giúp kiểm tra WorkManager theo một **trình tự có thể kiểm soát**: enqueue → giả lập constraint/delay met → Worker chạy → trả success/retry/failure → WorkInfo đổi state → tiếp tục khi retry. Với Sổ tay offline-first, điều cần chứng minh không chỉ là “Worker chạy lại” mà còn là **Room không mất ghi chú, outbox giữ trạng thái chính xác, backend không nhận dữ liệu trùng, account A/B không bị lẫn**. Dùng fake gateway và WorkManager test scheduler cho logic ổn định, kết hợp device/backend tests để xác minh các rủi ro mà TestDriver không mô phỏng.

---

## Tài liệu tham khảo chính thức

- [Android Developers — Integration testing with WorkManager](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/integration-testing)
- [Android Developers — Testing Worker implementation](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/worker-impl)
- [Android Developers — TestDriver reference](https://developer.android.com/reference/androidx/work/testing/TestDriver)
- [Android Developers — WorkManagerTestInitHelper](https://developer.android.com/reference/androidx/work/testing/WorkManagerTestInitHelper)
- [Android Developers — WorkManagerTestInitHelper.ExecutorsMode](https://developer.android.com/reference/androidx/work/testing/WorkManagerTestInitHelper.ExecutorsMode)
- [Android Developers — androidx.work.testing package](https://developer.android.com/reference/androidx/work/testing/package-summary)
- [Android Developers — TestListenableWorkerBuilder](https://developer.android.com/reference/androidx/work/testing/TestListenableWorkerBuilder)
- [Android Developers — TestWorkerBuilder](https://developer.android.com/reference/androidx/work/testing/TestWorkerBuilder)
- [Android Developers — WorkInfo reference](https://developer.android.com/reference/androidx/work/WorkInfo)
- [Android Developers — WorkRequest reference](https://developer.android.com/reference/androidx/work/WorkRequest)
- [Android Developers — ListenableWorker reference](https://developer.android.com/reference/androidx/work/ListenableWorker)
- [Android Developers — CoroutineWorker reference](https://developer.android.com/reference/androidx/work/CoroutineWorker)
- [Android Developers — Define work requests, retry and backoff](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work)
- [Android Developers — Manage work, unique work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work)
- [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — WorkManager release notes](https://developer.android.com/jetpack/androidx/releases/work)
- [Android Developers — Offline-first apps](https://developer.android.com/topic/architecture/data-layer/offline-first)
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room)
- [Android Developers — Test Room and database code](https://developer.android.com/training/data-storage/room/testing-db)
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel)
- [Android Developers — Test Compose](https://developer.android.com/develop/ui/compose/testing)
- [Kotlin Coroutines — Testing coroutines](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/)
- [Kotlin — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html)
