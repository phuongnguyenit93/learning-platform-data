# Xử lý Worker bị dừng khi điều kiện không còn phù hợp

Một ứng dụng sổ tay Android có thể ghi chú khi ngoại tuyến: người dùng sửa nội dung, **Room** lưu ngay trên thiết bị, còn **WorkManager** nhận nhiệm vụ đưa những thay đổi đang chờ lên máy chủ. Ứng dụng đặt điều kiện cho tác vụ đồng bộ là **có kết nối mạng** và **pin không quá thấp**. Worker bắt đầu gửi một ghi chú, nhưng giữa chừng điện thoại mất mạng hoặc chuyển sang trạng thái pin yếu.

Trong tình huống này, WorkManager có thể **dừng Worker đang chạy** vì các điều kiện đã khai báo không còn thỏa mãn. Một coroutine có thể bị hủy trong lúc đợi HTTP, nhưng không có gì bảo đảm máy chủ chưa nhận request; cũng không có gì bảo đảm một callback dọn dẹp sẽ hoàn thành nếu tiến trình bị hệ thống kết thúc. Nếu ứng dụng xóa lệnh đồng bộ quá sớm, ghi chú có thể không bao giờ lên máy chủ. Nếu retry bằng một ID mới, máy chủ có thể tạo thao tác trùng.

Bài học thuộc chương **WorkManager** của chương trình **ANDROID_APPLICATION_DEVELOPMENT**: phát triển Android bằng **Kotlin và Jetpack Compose**, dùng **ViewModel/StateFlow** cho màn hình, **Room** để lưu ghi chú và hàng đợi ngoại tuyến, **WorkManager** để chạy tác vụ nền, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play. Trọng tâm là **phản ứng đúng khi Worker bị dừng do constraints thay đổi**, giữ dữ liệu đủ bền để tiếp tục mà không mất hoặc gửi trùng thao tác.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích **constraints** trong WorkManager là điều kiện **để bắt đầu và tiếp tục** thực hiện công việc, không phải tín hiệu bảo đảm mạng/nguồn điện sẽ ổn định đến cuối.
2. Nhận biết các tình huống Worker đang chạy bị dừng do **mạng không còn phù hợp**, **không còn sạc**, **pin xuống thấp** hoặc **bộ nhớ lưu trữ không đủ**.
3. Phân biệt **Worker bị stop**, **coroutine bị cancel**, **`Result.retry()` do lỗi tạm thời** và **công việc bị người dùng hủy có chủ đích**.
4. Giữ `CancellationException` truyền ra thay vì nuốt nó hoặc trả `Result.success()` giả.
5. Hiểu giới hạn của `onStopped()`, `isStopped` và phần dọn dẹp trong `finally` khi tiến trình có thể bị hủy.
6. Lưu lệnh chưa hoàn tất trong **Room outbox**, dùng `claimToken` và `leaseUntil` để khôi phục lệnh bị gián đoạn.
7. Thiết kế request có **`commandId` ổn định** để retry an toàn khi không chắc máy chủ đã xử lý hay chưa.
8. Lên lịch công việc với `Constraints`, `ExistingWorkPolicy` và backoff phù hợp, không lẫn chúng với dữ liệu nghiệp vụ cần đồng bộ.
9. Dùng `ViewModel/StateFlow` để hiển thị các trạng thái **đã lưu cục bộ**, **chờ điều kiện**, **đang đồng bộ** và **đã được máy chủ xác nhận**.
10. Thiết kế các ca kiểm thử về mất mạng, rút sạc, hủy coroutine, HTTP timeout, process death, lease recovery và WorkManager restart.
11. Tránh những lỗi như **xóa outbox trước ACK**, retry 401/409 vô hạn hoặc để lệnh mắc kẹt ở `IN_FLIGHT`.
12. Phân biệt test WorkManager trong môi trường giả lập với kiểm thử **constraint mất hiệu lực giữa lúc tác vụ đang chạy** trên thiết bị thật.

## 2. Một tình huống cụ thể

Giả sử ứng dụng có ghi chú:

```text
noteId        = n-42
localRevision = 7
title         = "Kế hoạch cuối tuần"
syncStatus    = PENDING
```

Trong Room outbox có lệnh:

```text
commandId = cmd-7
noteId    = n-42
revision  = 7
status    = PENDING
```

WorkManager được cấu hình **`NetworkType.CONNECTED`** và **`requiresBatteryNotLow`**:

| Mốc | Điều kiện hệ thống | Worker / dữ liệu |
| --- | --- | --- |
| 09:00 | Có mạng, pin đủ | Worker được phép bắt đầu |
| 09:01 | Worker claim `cmd-7` | Row đổi sang `IN_FLIGHT`, có lease |
| 09:01:05 | HTTP PUT đang gửi | Máy chủ có thể đã nhận một phần hoặc toàn bộ request |
| 09:01:06 | Mất mạng / pin không còn đạt constraint | WorkManager có thể phát tín hiệu stop |
| 09:01:07 | Coroutine bị hủy trước khi ghi ACK | Outbox **không được xóa** |
| 09:10 | Điều kiện phù hợp trở lại | WorkManager có thể lên lịch chạy lại |
| 09:10+ | Worker claim/reconcile lệnh còn tồn | Retry **cùng commandId**, kiểm tra server ACK |

**Điều phải bảo đảm:** lệnh `cmd-7` vẫn có thể được phát hiện sau sự cố, dù Worker cũ không kịp chạy phần dọn dẹp.

### Phân biệt “đã gửi” với “đã xác nhận”

Một request HTTP có thể ở giữa ba trạng thái khó phân biệt từ phía client:

- **Chắc chắn chưa gửi:** chưa bắt đầu network I/O.
- **Không biết server đã xử lý chưa:** timeout, mất mạng hoặc coroutine bị hủy sau khi request bắt đầu.
- **Đã có phản hồi thành công hợp lệ:** client nhận được ACK từ server và đã xử lý kết quả.

Ngay cả khi đã **nhận được response 2xx**, ứng dụng vẫn cần ghi nhận ACK vào Room. Nếu tiến trình chết **sau response nhưng trước commit ACK**, lần sau vẫn phải reconcile/retry an toàn.

## 3. WorkManager constraints là gì?

`Constraints` quy định những điều kiện hệ thống cần đáp ứng trước khi WorkManager chạy một `WorkRequest`, và có thể ảnh hưởng đến Worker khi đang thực thi.

Các constraint thường gặp:

| Constraint | Ví dụ nghiệp vụ | Điều kiện có thể thay đổi ra sao |
| --- | --- | --- |
| `NetworkType.CONNECTED` | Đồng bộ ghi chú khi có kết nối | Bật chế độ máy bay, mất Wi-Fi và dữ liệu di động |
| `NetworkType.UNMETERED` | Tải tệp đính kèm lớn qua kết nối không đo lưu lượng | Wi-Fi mất, thiết bị chuyển sang mạng di động đo lưu lượng |
| `setRequiresCharging(true)` | Sao lưu dung lượng lớn lúc sạc | Người dùng rút sạc |
| `setRequiresBatteryNotLow(true)` | Hoãn đồng bộ không khẩn cấp khi pin thấp | Pin chuyển sang mức thấp theo hệ thống |
| `setRequiresStorageNotLow(true)` | Tránh ghi file lớn khi bộ nhớ ít | Dung lượng trống giảm dưới ngưỡng hệ thống |
| `setRequiresDeviceIdle(true)` | Công việc phù hợp trạng thái thiết bị rảnh, trên API được hỗ trợ | Thiết bị không còn ở trạng thái idle |

**Không phải cứ chuyển từ Wi-Fi sang dữ liệu di động là `CONNECTED` mất hiệu lực.** Nếu thiết bị vẫn có mạng phù hợp, constraint `CONNECTED` có thể tiếp tục thỏa mãn; ngược lại `UNMETERED` có thể không còn phù hợp.

### Constraint khác điều kiện nghiệp vụ

- Có Internet theo WorkManager **không có nghĩa** endpoint API chắc chắn truy cập được.
- Có pin đủ theo hệ thống **không có nghĩa** upload sẽ hoàn tất trước khi người dùng rút sạc.
- Có đủ bộ nhớ lưu trữ theo hệ thống **không có nghĩa** thao tác ghi Room không thể gặp lỗi I/O.

**Constraints là cơ chế điều phối**, không thay thế kiểm tra kết quả thực tế của HTTP, SQLite hoặc quyền tài khoản.

## 4. WorkManager có thể dừng Worker khi constraint thay đổi

Với một WorkRequest có constraints, nếu điều kiện bắt buộc **không còn đáp ứng** khi Worker đang chạy, WorkManager có thể yêu cầu Worker dừng. Công việc chưa hoàn tất được WorkManager quản lý để **chạy lại khi điều kiện phù hợp** theo chính sách và lịch của hệ thống.

```mermaid
flowchart TD
    A["WorkRequest đã enqueue"] --> B{"Constraints thỏa?"}
    B -- "Chưa" --> C["Chờ điều kiện và lịch hệ thống"]
    C --> B
    B -- "Có" --> D["Worker bắt đầu"]
    D --> E{"Điều kiện còn phù hợp?"}
    E -- "Có" --> F["Tiếp tục xử lý"]
    F --> E
    E -- "Không" --> G["WorkManager phát tín hiệu stop"]
    G --> H["Worker/coroutine bị hủy hoặc ngừng"]
    H --> I["WorkManager quản lý lượt chạy tiếp theo"]
    I --> B
    F --> J{"Nghiệp vụ hoàn thành?"}
    J -- "Có" --> K["Result.success"]
```

**Không hiểu sơ đồ thành cam kết Worker chạy lại ngay tức khắc.** WorkManager phụ thuộc bộ lập lịch Android, quota và những hạn chế nguồn lực khác. Khi constraints phù hợp trở lại, công việc **đủ điều kiện được lên lịch**, nhưng có thể vẫn phải chờ hệ thống.

### Stop không đồng nghĩa cancel vĩnh viễn

Dừng vì constraint tạm không phù hợp thường khác với thao tác ứng dụng chủ động gọi `cancelWorkById(...)` hoặc `cancelUniqueWork(...)`:

- **Stop do constraint:** WorkManager có thể lên lịch chạy lại khi đủ điều kiện; nghiệp vụ pending vẫn cần giữ.
- **Hủy WorkRequest có chủ đích:** WorkManager không tự khôi phục **chính work đã hủy** như thể chỉ vừa mất mạng. App phải có chính sách tạo công việc mới nếu người dùng muốn đồng bộ tiếp.
- **Process death:** không được kỳ vọng một callback Kotlin nào chắc chắn chạy trước khi hệ thống kết thúc tiến trình.

Dù công việc bị dừng vì lý do nào, **dữ liệu gốc trong Room không nên phụ thuộc vào sự sống còn của một instance Worker**.

## 5. Vòng đời Worker và tín hiệu dừng

Một `CoroutineWorker` cung cấp `suspend fun doWork(): Result`. WorkManager điều phối việc bắt đầu/dừng, còn code xử lý trong coroutine cần hợp tác với cơ chế hủy của Kotlin.

### Tín hiệu thường gặp

| Tín hiệu | Ý nghĩa thực tế |
| --- | --- |
| `doWork()` bắt đầu | Một **lượt thực thi** đang được WorkManager chạy |
| Coroutine `Job` bị cancel | Những điểm suspend và lời gọi kiểm tra cancellation có thể ném `CancellationException` |
| `onStopped()` được gọi | Worker nhận tín hiệu stop trong một số đường thực thi; nên coi đây là thông báo, không phải nơi làm network cleanup dài |
| `isStopped` thành true | Instance Worker đã được yêu cầu dừng; không tiếp tục chủ động xử lý nghiệp vụ nặng |
| `Result.retry()` | Worker **tự đề nghị** thử lại, thường do lỗi tạm thời khi nó vẫn đang thực thi |
| `Result.success()` | Logic Worker kết thúc lượt hiện tại thành công |
| `Result.failure()` | Worker tuyên bố thất bại theo chính sách của nó; không phải lựa chọn mặc định cho mất mạng |

### Một nguyên tắc không thể bỏ qua

Khi Worker đã được WorkManager đánh dấu dừng, kết quả trả muộn từ `doWork()` **không nên được dựa vào** để thay đổi quyết định của WorkManager. Đặc biệt, không viết code kiểu “bắt mọi lỗi, trả success” rồi coi đó là bảo đảm công việc đã hoàn tất.

**Dữ liệu Room** và ACK của máy chủ mới quyết định một lệnh nghiệp vụ đã xong hay chưa.

## 6. Phân biệt bốn nguyên nhân gián đoạn

Hãy tách trường hợp để chọn hành vi đúng:

| Nguyên nhân | Ví dụ | Phản ứng thường đúng |
| --- | --- | --- |
| **Constraint bị mất** | Wi-Fi mất khi yêu cầu `UNMETERED`; rút sạc khi yêu cầu `CHARGING` | Worker dừng, giữ lệnh; WorkManager lên lịch theo điều kiện trở lại |
| **Lỗi mạng dù constraint còn thỏa** | DNS, HTTP 503, socket timeout khi vẫn có kết nối | Phân loại lỗi; `Result.retry()` với backoff nếu retryable |
| **Lỗi cần hành động người dùng** | HTTP 401 sau khi refresh thất bại, 409 conflict, payload invalid | Lưu `NEEDS_AUTH`/`NEEDS_USER_DECISION`; **không** retry mù |
| **Ứng dụng chủ động cancel work** | Người dùng tắt tính năng sync nền | Tuân theo chính sách hủy; giữ note/outbox hoặc xóa chỉ khi người dùng yêu cầu đúng nghiệp vụ |

Đặc biệt, **`CancellationException` không phải `IOException`**. Nó biểu thị coroutine bị hủy; không đổi nó thành “mất mạng nên hãy retry” mà bỏ qua quyết định stop của WorkManager.

## 7. Cấu hình WorkRequest có constraints phù hợp

Ví dụ đồng bộ ghi chú thông thường có thể chạy khi **có kết nối** và **pin không quá thấp**:

```kotlin
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import java.util.concurrent.TimeUnit

class OutboxSyncScheduler(
    private val workManager: WorkManager
) {
    fun requestSync() {
        val constraints = Constraints.Builder()
            .setRequiredNetworkType(
                NetworkType.CONNECTED
            )
            .setRequiresBatteryNotLow(true)
            .build()

        val request =
            OneTimeWorkRequestBuilder<OutboxSyncWorker>()
                .setConstraints(constraints)
                .setBackoffCriteria(
                    BackoffPolicy.EXPONENTIAL,
                    30L,
                    TimeUnit.SECONDS
                )
                .build()

        workManager.enqueueUniqueWork(
            "notes-outbox-sync",
            ExistingWorkPolicy.KEEP,
            request
        )
    }
}
```

`OutboxSyncWorker` là class do ứng dụng định nghĩa ở phần sau. Những dependency/WorkerFactory cần được cấu hình để tạo Worker trong dự án thật.

### Vì sao dùng `CONNECTED` thay vì `UNMETERED`?

Nếu nội dung ghi chú là text nhỏ và người dùng cần đồng bộ tương đối sớm, kết nối có đo lưu lượng có thể chấp nhận được. Với ảnh/video lớn, sản phẩm có thể yêu cầu `UNMETERED` hoặc có lựa chọn của người dùng. **Không lựa chọn constraint chỉ vì đó là cấu hình “an toàn nhất”**: constraint quá chặt có thể khiến hàng đợi không chạy trong thời gian dài.

### `setBackoffCriteria` dùng khi nào?

Backoff áp dụng cho công việc được Worker yêu cầu retry theo hợp đồng WorkManager. **Không có nghĩa** khi người dùng rút sạc thì công việc sẽ “chạy lại đúng sau 30 giây”. Constraint và bộ lập lịch hệ thống tiếp tục quyết định khi nào công việc đủ điều kiện.

### Unique work có tác dụng gì?

`ExistingWorkPolicy.KEEP` tránh tạo nhiều chuỗi công việc cùng tên trong lúc work hiện hữu vẫn thuộc trạng thái được giữ. Nhưng **không biến hàng đợi nghiệp vụ thành một WorkRequest** và có race khi công việc hiện hành sắp kết thúc; cần cơ chế quét/đánh thức outbox riêng (mục 23).

## 8. Các trường hợp stop thực tế

### Mất kết nối khi đang upload

WorkRequest yêu cầu `NetworkType.CONNECTED`. Worker gửi request lên server; mạng trở nên không phù hợp. WorkManager có thể phát tín hiệu stop; lời gọi Retrofit suspending thường bị cancellation theo coroutine. **Không xóa command chỉ vì request đã bắt đầu**.

### Rút sạc khi work yêu cầu charging

Khi công việc chỉ được phép chạy lúc sạc:

```kotlin
val constraints = Constraints.Builder()
    .setRequiresCharging(true)
    .build()
```

Nếu người dùng rút sạc khi Worker đang chạy, điều kiện có thể không còn phù hợp và Worker bị dừng. Không giả định vì “đã chạy được 90%” mà WorkManager sẽ bắt buộc cho chạy đến 100%.

### Mất kết nối unmetered

```kotlin
Constraints.Builder()
    .setRequiredNetworkType(NetworkType.UNMETERED)
    .build()
```

Khi Wi-Fi phù hợp mất và thiết bị còn dữ liệu di động metered, work có thể không tiếp tục. Đây là hành vi mong muốn nếu sản phẩm thật sự muốn tránh dữ liệu di động.

### Pin hoặc dung lượng thấp

Các constraint `requiresBatteryNotLow` và `requiresStorageNotLow` phản ánh trạng thái do Android xác định, không phải giá trị phần trăm pin hoặc số MB có thể tự suy ra chắc chắn trong mọi thiết bị. Không viết test dựa vào một ngưỡng phần trăm cố định không được nền tảng cam kết.

## 9. Điều gì xảy ra với HTTP request khi Worker bị dừng?

```mermaid
sequenceDiagram
    participant WM as WorkManager
    participant W as CoroutineWorker
    participant API as Máy chủ
    participant DB as Room Outbox
    WM->>W: Bắt đầu (constraints thỏa)
    W->>DB: Claim cmd-7, IN_FLIGHT + lease
    W->>API: PUT Idempotency-Key cmd-7
    Note over WM,W: Mạng không còn phù hợp
    WM->>W: Stop / cancel coroutine
    API-->>API: Có thể đã commit request
    Note over W: Không chắc nhận được response
    Note over DB: Lệnh chưa ACK vẫn còn
    WM->>W: Lượt thực thi mới khi đủ điều kiện
    W->>DB: Claim lại sau release/lease expiry
    W->>API: Retry/reconcile cmd-7
    API-->>W: Kết quả ổn định theo idempotency
    W->>DB: ACK nếu đúng claim + revision
```

### Ba điểm không chắc chắn

1. Gói tin đã tới server trước khi client bị hủy hay chưa?
2. Server đã commit thay đổi trước khi kết nối đóng hay chưa?
3. ACK đã về client và kịp commit Room hay chưa?

Nếu không có bằng chứng server xác nhận và ACK đã được Room ghi nhận, **giữ command để kiểm tra lại**. Một request timeout hoặc bị hủy không chứng minh server chưa nhận.

### Exactly-once không tự có

WorkManager + Room + một request HTTP không tạo giao dịch phân tán. Có thể đạt **hiệu ứng lặp an toàn** bằng ID nghiệp vụ ổn định, idempotency server, conditional updates và đối soát; không tuyên bố mạng chỉ gửi đúng một lần.

## 10. Cách xử lý cancellation đúng trong `CoroutineWorker`

Một Worker cần tôn trọng cơ chế hủy:

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException

class ExampleWorker(
    appContext: Context,
    params: WorkerParameters,
    private val processor: OutboxProcessor
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        return try {
            when (processor.syncOne()) {
                SyncStep.Applied,
                SyncStep.WaitingForLease,
                SyncStep.RetryTransient -> Result.retry()

                SyncStep.QueueEmpty,
                SyncStep.NeedsUserAction -> Result.success()
            }
        } catch (cancel: CancellationException) {
            // Stop/cancel: không đổi thành success hoặc retry.
            throw cancel
        } catch (error: java.io.IOException) {
            // Lỗi network thật trong khi coroutine còn hoạt động.
            Result.retry()
        }
    }
}
```

`OutboxProcessor` và `SyncStep` là các kiểu do ứng dụng định nghĩa ở mục 21. Đây là ví dụ **một bước xử lý** để minh họa cancellation: `Applied` trả retry nhằm có lượt tiếp tục xử lý lệnh khác, không tuyên bố toàn bộ queue đã đồng bộ. Worker có constructor với dependency thêm, do đó cần **WorkerFactory/Hilt Worker integration** để WorkManager tạo được nó. Worker xử lý một batch có giới hạn ở mục 22 phù hợp hơn cho triển khai thực tế.

### Vì sao phải rethrow?

`CancellationException` có ý nghĩa điều khiển coroutine. Nếu catch rồi trả `Result.success()`, code có thể ghi nhận một lượt đồng bộ **thành công giả** dù HTTP chưa có ACK.

Nếu catch `Exception` cho telemetry, luôn kiểm tra `CancellationException` trước hoặc rethrow ngay.

```kotlin
try {
    processor.syncOne()
} catch (cancel: CancellationException) {
    throw cancel
} catch (error: Exception) {
    // Phân loại lỗi theo domain.
}
```

Không viết:

```kotlin
// SAI: nuốt cancellation và mọi lỗi nghiệp vụ.
try {
    processor.syncOne()
} catch (error: Exception) {
    return Result.success()
}
```

## 11. Kiểm tra cancellation giữa các bước xử lý

Code `suspend` thường phát hiện cancellation ở các điểm suspend, nhưng nếu xử lý CPU nhiều hoặc vòng lặp liên tục không có suspend, Worker có thể tiếp tục chạy một lúc sau khi đã bị yêu cầu dừng.

Ví dụ:

```kotlin
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive

suspend fun processManyCommands(
    commands: List<OutboxCommandEntity>,
    handle: suspend (OutboxCommandEntity) -> Unit
) {
    for (command in commands) {
        currentCoroutineContext().ensureActive()
        handle(command)
    }
}
```

`ensureActive()` ném `CancellationException` nếu coroutine không còn active. Kết hợp kiểm tra trong vòng lặp với các API suspend hợp tác cancellation.

### Kiểm tra sau HTTP, trước ACK

Giả sử server trả thành công nhưng coroutine đã bị hủy đồng thời. Nếu code vẫn cố ghi ACK trong một transaction dài, bạn có thể có trạng thái khó phân tích. Một cách hợp lý:

1. Gọi network suspend.
2. Kiểm tra coroutine còn hoạt động.
3. Nếu nhận ACK hợp lệ và chưa bị hủy, commit ACK vào Room transaction ngắn.
4. Nếu bị hủy trước ACK, **để outbox còn đó**; lần sau reconcile/retry với cùng command ID.

Điều này có thể tạo lại request, nên **idempotency** vẫn bắt buộc.

### Có nên kiểm tra `isStopped`?

`isStopped` có thể hỗ trợ nhận biết Worker đã được yêu cầu dừng, nhất là ở code không suspend. Nhưng không thay thế việc tôn trọng cancellation hoặc kiểm tra dữ liệu Room. Nếu `isStopped` là true, không tiếp tục khởi động công việc mới.

Không dùng một vòng lặp bận chờ `while (!isStopped)`. Đó không phải cách WorkManager điều phối điều kiện, và có thể tốn CPU/pin.

## 12. Giới hạn của `onStopped()`

Worker có thể được thông báo dừng bằng `onStopped()`. Tuy nhiên, không nên xem đây là “cơ hội chắc chắn để lưu mọi thứ”:

- Callback này không phải một suspend function để thực hiện network I/O dài.
- Code có thể bị dừng bất kỳ thời điểm nào do tiến trình bị kết thúc.
- Không có bảo đảm một cleanup phức tạp sẽ hoàn thành trước khi process chết.
- Khi Worker đã stop, WorkManager có thể bỏ qua kết quả tính xong muộn của lượt cũ.

### Anti-pattern

```kotlin
override fun onStopped() {
    super.onStopped()

    // KHÔNG nên: chặn callback rồi chờ HTTP / Room vô hạn.
    Thread.sleep(10_000)
    sendPendingCommandAgain()
}
```

`sendPendingCommandAgain()` chỉ là tên thao tác minh họa, không phải API WorkManager. Bắt đầu request mới ngay trong stop callback đi ngược mục đích dừng và gây nguy cơ duplicate.

### Điều nên dùng callback cho

Có thể ghi telemetry **không nhạy cảm, cực ngắn** hoặc cập nhật thông tin trong bộ nhớ nếu phù hợp. **Đừng đặt việc bảo toàn lệnh chỉ vào onStopped**. Lệnh phải được lưu sẵn từ trước trong Room outbox.

## 13. `finally` và `NonCancellable` không thay thế recovery

Một số code muốn trả row `IN_FLIGHT` về `PENDING` khi coroutine bị hủy:

```kotlin
try {
    sendCommand()
} finally {
    releaseClaim()
}
```

Nếu `releaseClaim()` là hàm suspend, trong coroutine đã bị hủy, thao tác đó có thể ném cancellation ngay tại điểm suspend.

Có thể thực hiện **cleanup best-effort có giới hạn**:

```kotlin
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeout

suspend fun tryReleaseAfterCancellation(
    repository: OutboxRepository,
    commandId: String,
    claimToken: String
) {
    withContext(NonCancellable) {
        // Bounded cleanup là cơ chế tối ưu, không phải bảo đảm.
        runCatching {
            withTimeout(1_000L) {
                repository.releaseIfOwned(
                    commandId,
                    claimToken
                )
            }
        }
    }
}
```

### Hai giới hạn rất quan trọng

1. Nếu tiến trình bị kill, **không có lời hứa khối `finally` hoặc `NonCancellable` sẽ chạy xong**.
2. Không giữ khối `NonCancellable` lâu hoặc làm network retry trong đó; nó chống lại yêu cầu dừng của hệ thống.

Vì vậy, hãy dùng cleanup nhanh **như một tối ưu để giảm thời gian chờ**, còn thiết kế **lease expiry + quét lại hàng đợi** là cơ chế sống còn.

**Lưu ý:** đoạn `tryReleaseAfterCancellation` cần import đầy đủ và dùng đúng repository đã khai báo trong bài; với production, cần kiểm soát lỗi logging theo policy và không nuốt các lỗi không mong muốn ngoài phạm vi cleanup.

## 14. Tại sao cần Room outbox thay cho biến RAM?

Một thiết kế sai:

```kotlin
var pendingCommand: NoteUpload? = null

suspend fun doUpload() {
    val command = pendingCommand ?: return
    api.send(command)
    pendingCommand = null
}
```

Nếu Worker bị stop/process chết, `pendingCommand` trong RAM mất. WorkManager không biết lệnh nghiệp vụ nào từng có nội dung gì. Lần chạy lại có thể không còn đủ thông tin để đồng bộ.

### Outbox đúng vai trò

```mermaid
flowchart TD
    A["Người dùng nhấn Lưu ghi chú"] --> B["Room transaction"]
    B --> C["Upsert NoteEntity local"]
    B --> D["Insert OutboxCommandEntity"]
    C --> E["Commit cùng nhau"]
    D --> E
    E --> F["Đề nghị WorkManager chạy"]
    F --> G["Claim command, gửi API"]
    G --> H{"Server ACK?"}
    H -- "Có" --> I["Room transaction: ACK/dọn command"]
    H -- "Chưa chắc hoặc stop" --> J["Giữ command + lease"]
    J --> K["Lần chạy sau: claim/reconcile"]
```

**Một WorkRequest là lịch chạy; OutboxCommand là ý định nghiệp vụ bền vững.** Không coi WorkManager input `Data` hay biến ViewModel là kho chính của những ghi chú chưa sync.

## 15. Model dữ liệu minh họa cho outbox có lease

### Ghi chú cục bộ

```kotlin
import androidx.room.Entity

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val localRevision: Long,
    val syncStatus: String
)
```

### Lệnh đồng bộ

```kotlin
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "outbox_commands",
    indices = [
        Index(value = ["status", "createdAtEpochMillis"]),
        Index(value = ["accountId", "noteId", "localRevision"])
    ]
)
data class OutboxCommandEntity(
    @PrimaryKey val commandId: String,
    val accountId: String,
    val noteId: String,
    val localRevision: Long,
    val titleSnapshot: String,
    val bodySnapshot: String,
    val status: String,
    val claimToken: String?,
    val leaseUntilEpochMillis: Long,
    val attemptCount: Int,
    val createdAtEpochMillis: Long
)
```

| Trường | Mục đích |
| --- | --- |
| `commandId` | ID ổn định của **lệnh logic**, dùng lại khi retry |
| `accountId` | Không gửi dữ liệu của tài khoản A bằng quyền tài khoản B |
| `noteId`, `localRevision` | Xác định bản ghi và phiên bản local cần đồng bộ |
| `titleSnapshot`, `bodySnapshot` | Payload đúng của command đã commit |
| `status` | `PENDING`, `IN_FLIGHT`, `NEEDS_AUTH`, `BLOCKED`... |
| `claimToken` | Định danh của **một lần nhận xử lý** để chặn worker cũ ghi sai |
| `leaseUntilEpochMillis` | Hạn claim; qua hạn có thể cho xử lý lại |
| `attemptCount` | Phục vụ đo/tracing và chính sách retry |
| `createdAtEpochMillis` | Theo dõi và sắp xếp; không thay thế revision |

### Vì sao lease là bắt buộc trong mẫu này?

Nếu Worker vừa đổi command từ `PENDING` sang `IN_FLIGHT` rồi bị kill trước khi release, row không được ở `IN_FLIGHT` **mãi mãi**. Một Worker khác phải nhận lại sau khi lease hết hạn theo chính sách recovery.

**Lease không ngăn request HTTP trùng**: Worker A có thể vẫn đang gửi khi lease hết hạn và Worker B nhận lại. Do đó phải kết hợp **idempotency phía server**.

### Độ tin cậy của đồng hồ

Một lease đo theo epoch milliseconds dễ lưu trong DB nhưng có thể bị ảnh hưởng khi đồng hồ thiết bị thay đổi. Production cần chính sách xử lý clock jump, reboot và timeout phù hợp; không dùng một deadline epoch vô hạn làm lý do giữ command mắc kẹt vĩnh viễn.

## 16. DAO để nhận lại lệnh khi Worker dừng

### Truy vấn command đủ điều kiện

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Insert
import androidx.room.OnConflictStrategy

@Dao
interface OutboxDao {

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(command: OutboxCommandEntity)

    @Query(
        """
        SELECT * FROM outbox_commands
        WHERE status = 'PENDING'
           OR (
                status = 'IN_FLIGHT'
                AND leaseUntilEpochMillis <= :now
           )
        ORDER BY createdAtEpochMillis, commandId
        LIMIT 1
        """
    )
    suspend fun findClaimable(
        now: Long
    ): OutboxCommandEntity?

    @Query(
        """
        UPDATE outbox_commands
        SET status = 'IN_FLIGHT',
            claimToken = :token,
            leaseUntilEpochMillis = :leaseUntil,
            attemptCount = attemptCount + 1
        WHERE commandId = :commandId
          AND (
               status = 'PENDING'
               OR (
                    status = 'IN_FLIGHT'
                    AND leaseUntilEpochMillis <= :now
               )
          )
        """
    )
    suspend fun claimIfEligible(
        commandId: String,
        token: String,
        now: Long,
        leaseUntil: Long
    ): Int

    @Query(
        """
        UPDATE outbox_commands
        SET status = 'PENDING',
            claimToken = NULL,
            leaseUntilEpochMillis = 0
        WHERE commandId = :commandId
          AND status = 'IN_FLIGHT'
          AND claimToken = :token
        """
    )
    suspend fun releaseIfOwned(
        commandId: String,
        token: String
    ): Int

    @Query(
        """
        DELETE FROM outbox_commands
        WHERE commandId = :commandId
          AND status = 'IN_FLIGHT'
          AND claimToken = :token
        """
    )
    suspend fun deleteIfOwned(
        commandId: String,
        token: String
    ): Int

    @Query(
        "SELECT COUNT(*) FROM outbox_commands " +
        "WHERE status = 'PENDING'"
    )
    suspend fun countPending(): Int

    @Query(
        """
        SELECT MIN(leaseUntilEpochMillis)
        FROM outbox_commands
        WHERE status = 'IN_FLIGHT'
        """
    )
    suspend fun earliestLeaseExpiry(): Long?
}
```

**Giới hạn được nói rõ:** query trên là mẫu dễ theo dõi **cho một luồng lệnh đơn giản**. Khi cùng note có nhiều revision pending, production cần thêm ràng buộc **thứ tự theo (accountId,noteId,localRevision)**, tránh claim revision mới trước revision cũ hoặc cần một quy tắc gộp lệnh đã được kiểm thử.

### Không dùng `REPLACE` khi insert command mới

Nếu `commandId` trùng, `ABORT` giúp phát hiện lỗi logic thay vì âm thầm thay payload hoặc claim metadata của lệnh đã có. Đổi payload dưới cùng command ID có thể phá tính idempotent.

## 17. Nhận claim bằng transaction Room

Đọc một row rồi mới update ngoài transaction có thể khiến hai Worker cùng nhìn thấy row `PENDING`.

### Model claim

```kotlin
data class ClaimedCommand(
    val command: OutboxCommandEntity,
    val token: String
)
```

### Repository

```kotlin
import androidx.room.withTransaction
import java.util.UUID

class OutboxRepository(
    private val db: NotesDatabase,
    private val newToken: () -> String = {
        UUID.randomUUID().toString()
    }
) {
    private val dao = db.outboxDao()

    suspend fun claimNext(now: Long): ClaimedCommand? =
        db.withTransaction {
            val candidate =
                dao.findClaimable(now)
                    ?: return@withTransaction null

            val token = newToken()
            val rows = dao.claimIfEligible(
                commandId = candidate.commandId,
                token = token,
                now = now,
                leaseUntil = now + 120_000L
            )

            if (rows == 1) {
                ClaimedCommand(candidate, token)
            } else {
                null
            }
        }

    suspend fun releaseIfOwned(
        commandId: String,
        token: String
    ): Int =
        dao.releaseIfOwned(commandId, token)
}
```

`NotesDatabase` cần chứa `NoteEntity`, `OutboxCommandEntity` và các DAO tương ứng. Ví dụ dùng một database:

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        NoteEntity::class,
        OutboxCommandEntity::class
    ],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
    abstract fun outboxDao(): OutboxDao
}
```

### Điều quan trọng hơn thời hạn 120 giây

`120_000L` chỉ là **giá trị minh họa**, không phải cấu hình khuyến nghị cứng. Chọn lease cần xét:

- HTTP call timeout thực tế.
- Khả năng request vẫn xử lý trên server sau khi client stop.
- Thời gian Worker bị trì hoãn do điều kiện.
- Giới hạn thời gian chạy WorkManager.
- Cơ chế gia hạn lease nếu thao tác hợp lệ dài hơn.
- Khả năng đồng hồ thiết bị thay đổi.

**Không giữ khóa Room trong suốt HTTP request**. Claim rồi commit Room, sau đó mới gọi mạng.

## 18. Một Worker mới chạy khi lease cũ chưa hết thì sao?

Kịch bản:

```text
09:00:00 Worker A claim cmd-7, lease đến 09:02:00.
09:00:30 Mạng mất, A bị dừng.
09:00:40 Mạng trở lại, Worker B bắt đầu.
09:00:40 Row vẫn IN_FLIGHT; chưa hết lease.
```

`findClaimable(now)` trả `null`, dù outbox **còn công việc chưa xong**. Nếu Worker B coi `null` là “hàng đợi đã trống” rồi trả `Result.success()`, command có thể bị mắc kẹt khi không có trigger khác.

### Phân biệt “rỗng” với “đang đợi lease”

Hàm nghiệp vụ nên trả một trong các kết quả:

```kotlin
sealed interface ClaimOutcome {
    data class Claimed(
        val value: ClaimedCommand
    ) : ClaimOutcome

    data object NoCommands : ClaimOutcome

    data class WaitingForLease(
        val earliestExpiryEpochMillis: Long
    ) : ClaimOutcome
}
```

Tầng repository:

1. Thử claim row đủ điều kiện.
2. Nếu không có, kiểm tra vẫn còn row `IN_FLIGHT` chưa hết lease hoặc command đang chờ do thời điểm retry.
3. Chỉ trả `NoCommands` khi hàng đợi có thể xử lý thực sự không còn command liên quan.
4. Nếu `WaitingForLease`, lên lịch một lượt retry/reconciliation phù hợp, **không kết luận đã đồng bộ**.

### Đoạn logic khái niệm

```kotlin
suspend fun findNextOutcome(
    now: Long
): ClaimOutcome {
    val claimed = repository.claimNext(now)
    if (claimed != null) {
        return ClaimOutcome.Claimed(claimed)
    }

    val earliestLease =
        db.outboxDao().earliestLeaseExpiry()

    if (earliestLease != null) {
        return ClaimOutcome.WaitingForLease(
            earliestLease
        )
    }

    return ClaimOutcome.NoCommands
}
```

Đây là **pseudocode định hướng trong service**; `repository` và `db` là dependency của service. Khi triển khai thật, snapshot claim và kiểm tra pending/lease cần có chiến lược transaction nhất quán và phân biệt các row `BLOCKED/NEEDS_AUTH` không được retry tự động.

**Bài học chính:** điều kiện WorkManager có thể trở lại rất nhanh, còn lease tồn tại lâu hơn. Phải có đường **tái đánh thức sau lease**, chứ không chỉ gọi enqueue một lần.

## 19. ACK command phải là một transaction riêng

Khi server **xác nhận** một command, cần:

1. Xóa hoặc đánh dấu command đã hoàn thành **chỉ nếu token claim còn hợp lệ**.
2. Đánh dấu ghi chú SYNCED **chỉ nếu revision local hiện tại vẫn là revision được ACK**.

### NoteDao

```kotlin
import androidx.room.Dao
import androidx.room.Query

@Dao
interface NoteDao {

    @Query(
        """
        UPDATE notes
        SET syncStatus = 'SYNCED'
        WHERE accountId = :accountId
          AND noteId = :noteId
          AND localRevision = :ackRevision
        """
    )
    suspend fun markSyncedIfCurrent(
        accountId: String,
        noteId: String,
        ackRevision: Long
    ): Int
}
```

### Repository ACK

```kotlin
suspend fun acknowledge(
    db: NotesDatabase,
    claim: ClaimedCommand
): Boolean = db.withTransaction {
    val deleted = db.outboxDao().deleteIfOwned(
        commandId = claim.command.commandId,
        token = claim.token
    )

    if (deleted != 1) {
        return@withTransaction false
    }

    db.noteDao().markSyncedIfCurrent(
        accountId = claim.command.accountId,
        noteId = claim.command.noteId,
        ackRevision = claim.command.localRevision
    )

    true
}
```

### Vì sao có điều kiện revision?

```text
t0: Worker A gửi lệnh note revision 7.
t1: Người dùng sửa tiếp → Room note revision 8, PENDING.
t2: Server ACK revision 7.
t3: markSyncedIfCurrent(..., ackRevision=7) → 0 row.
t4: Note revision 8 vẫn PENDING.
```

Nếu bỏ điều kiện revision, UI có thể báo SYNCED cho revision 8 chưa gửi.

### Token claim để làm gì?

Worker A có thể bị dừng, lease hết hạn, Worker B claim với token mới. Nếu A bằng cách nào đó còn chạy và nhận response muộn, nó **không được tự dọn row đã thuộc quyền B**. Câu `DELETE ... WHERE claimToken=:token` bảo vệ quyết định ACK ở tầng local. Còn server vẫn cần idempotency vì cả A và B có thể gửi cùng một request.

## 20. Retry dùng cùng `commandId`

Một API giả định hỗ trợ lặp request an toàn:

```kotlin
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.Header
import retrofit2.http.PUT
import retrofit2.http.Path

data class UpsertNoteRequest(
    val localRevision: Long,
    val title: String,
    val body: String
)

interface NotesApi {
    @PUT("notes/{noteId}")
    suspend fun upsertNote(
        @Path("noteId") noteId: String,
        @Header("Idempotency-Key")
        commandId: String,
        @Body body: UpsertNoteRequest
    ): Response<Unit>
}
```

Gửi command đã claim:

```kotlin
suspend fun sendClaimed(
    api: NotesApi,
    claim: ClaimedCommand
): Response<Unit> {
    val command = claim.command

    return api.upsertNote(
        noteId = command.noteId,
        commandId = command.commandId,
        body = UpsertNoteRequest(
            localRevision = command.localRevision,
            title = command.titleSnapshot,
            body = command.bodySnapshot
        )
    )
}
```

`UpsertNoteRequest` ở đây là model ví dụ; khi có version server, cần thêm precondition/ETag theo hợp đồng API. Đường dẫn/tài khoản phải được xác thực đúng: không dùng token của account B để gửi command của A.

### Server cần hỗ trợ điều gì?

Chỉ thêm header `Idempotency-Key` ở client **không tự bảo đảm** bất kỳ hiệu ứng nào. Server phải thực thi hợp đồng:

- Nhận diện cùng command ID **trong đúng account/namespace**.
- Với request lặp **cùng payload/ý định**, không áp dụng thao tác lần nữa theo cách gây hại.
- Với cùng ID nhưng payload khác, từ chối hoặc xử lý theo chính sách rõ.
- Duy trì thông tin idempotency đủ lâu so với cửa sổ retry/recovery.
- Trả kết quả giúp client xác nhận/reconcile.

Một endpoint `PUT` có semantics idempotent về tài nguyên không tự giải quyết hết conflict giữa các phiên bản; cân nhắc ETag/If-Match nếu hai thiết bị sửa cùng note.

## 21. Một lượt đồng bộ không được nuốt cancellation

Dùng các kiểu domain thay vì trả boolean mơ hồ:

```kotlin
sealed interface SyncStep {
    data object Applied : SyncStep
    data object QueueEmpty : SyncStep
    data object WaitingForLease : SyncStep
    data object RetryTransient : SyncStep
    data object NeedsUserAction : SyncStep
}
```

Một service `OutboxProcessor` có thể cung cấp:

```kotlin
interface OutboxProcessor {
    suspend fun syncOne(): SyncStep
}
```

### Hợp đồng của `syncOne()`

1. Claim một lệnh hợp lệ trong Room.
2. Đọc credential **đúng account của command**.
3. Gửi HTTP **ngoài** transaction Room.
4. Nếu server ACK: commit xử lý ACK trong Room.
5. Nếu timeout/transport: giữ command hoặc release có điều kiện; trả `RetryTransient` khi coroutine còn active.
6. Nếu HTTP 401/409/422 cần con người: lưu `NEEDS_AUTH`, `NEEDS_USER_DECISION` hoặc `BLOCKED`, không retry mù.
7. Nếu coroutine bị hủy: **throw `CancellationException`**, để lease/recovery xử lý.
8. Nếu không có command `PENDING` nhưng có lease chưa hết: trả `WaitingForLease`, không trả QueueEmpty.
9. Nếu còn command ở note khác và một note bị BLOCKED, tiếp tục các note độc lập theo chính sách.

### Không bắt mọi exception trong processor

Nếu processor có:

```kotlin
catch (error: Exception) {
    return SyncStep.RetryTransient
}
```

nó có nguy cơ biến `CancellationException` thành retry, chuyển lỗi schema/bug thành retry vô hạn và gây đổ pin. Cần tách cancellation, transport, HTTP, lỗi domain và lỗi lập trình.

## 22. Worker điều phối một số bước giới hạn

Một Worker mẫu dùng processor:

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive

class OutboxSyncWorker(
    appContext: Context,
    params: WorkerParameters,
    private val processor: OutboxProcessor
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        return try {
            repeat(20) {
                currentCoroutineContext().ensureActive()

                when (processor.syncOne()) {
                    SyncStep.Applied ->
                        Unit

                    SyncStep.QueueEmpty ->
                        return Result.success()

                    SyncStep.WaitingForLease,
                    SyncStep.RetryTransient ->
                        return Result.retry()

                    SyncStep.NeedsUserAction ->
                        return Result.success()
                }
            }

            // Giới hạn một lượt, không spin vô hạn.
            // Cơ chế điều phối phải tiếp tục khi còn lệnh.
            Result.retry()
        } catch (cancel: CancellationException) {
            throw cancel
        }
    }
}
```

Ví dụ ưu tiên **chính sách dừng** và **liveness**, chưa trình bày toàn bộ service/WorkerFactory trong một file:

- Constructor ba tham số cần **WorkerFactory hoặc Hilt Worker integration**.
- `NeedsUserAction` kết thúc lượt này nhưng outbox có thể còn note khác; production nên điều phối bỏ qua lệnh bị chặn rồi tiếp tục, thay vì dừng cả queue.
- `repeat(20)` là giới hạn minh họa; dùng `Result.retry()` khi còn công việc có thể trì hoãn theo backoff, không nhất thiết tối ưu. Có thể dùng một công việc mới được lên lịch sau commit/drain theo chính sách.
- Để đúng vòng đời WorkManager, kết quả nghiệp vụ của một lệnh phải được ghi vào Room trước khi trả trạng thái `Applied`.
- Nếu stop xảy ra trong `processor.syncOne()`, cancellation phải truyền ra và không phát tiếp request mới.

### Không nên trả success cho “đang chờ lease”

`WaitingForLease` cho biết vẫn còn command chưa ACK, khác với `QueueEmpty`. Trả success rồi không có trigger nào khác có thể để command mắc kẹt sau khi lease hết hạn.

## 23. Recovery: khoảng hở giữa Room commit và enqueue

Lưu ghi chú và outbox cùng một transaction Room:

```kotlin
db.withTransaction {
    noteDao.upsert(note)
    outboxDao.insert(command)
}
scheduler.requestSync()
```

Nếu app bị kill **sau commit nhưng trước `requestSync()`**, command đã bền vững nhưng có thể **chưa có WorkRequest nào được tạo**.

### Các trigger khôi phục

- Sau mỗi lần local save commit, đề nghị scheduler chạy.
- Khi app khởi động/foreground, kiểm tra outbox pending và lease hết hạn.
- Đăng ký một cơ chế **reconciliation định kỳ** phù hợp chính sách WorkManager/Android.
- Khi người dùng đăng nhập lại, đánh thức các lệnh `NEEDS_AUTH` được phép.
- Sau xử lý conflict, tạo command mới và enqueue.
- Sau khi Worker xử lý một batch, kiểm tra work còn thực sự cần chạy và xử lý race với command vừa commit.

### Race với `KEEP`

```text
A: Worker đang chạy, kiểm tra outbox đã rỗng.
B: Người dùng commit command mới.
B: enqueueUniqueWork(... KEEP ...) thấy work A còn hoạt động
   → có thể không tạo work mới.
A: Worker kết thúc ngay sau đó.
```

Nếu không có một trigger khác, command B có thể không được đánh thức kịp. **`KEEP` là chính sách lập lịch, không phải transaction giữa Room và WorkManager**. Thiết kế reconciliation độc lập hoặc cơ chế chuyển giao lượt chạy rõ ràng.

### Một giới hạn trung thực

Nếu app bị kill trước enqueue, không có periodic work/recovery nào tồn tại sẵn và người dùng không mở app nữa, Android **không tự suy ra** từ một row trong Room rằng app muốn chạy Worker. Vì thế không nên hứa “mọi outbox tự được đẩy ngay khi mạng trở lại” nếu thiết kế chưa có đường đánh thức đủ mạnh.

## 24. Khi stop do constraint, có cần tự `Result.retry()`?

**Không nhất thiết**. Khi WorkManager quyết định dừng vì constraints, đó là **quyết định của WorkManager**, không phải trường hợp Worker tự phát hiện một HTTP error và yêu cầu retry.

Những nguyên tắc:

1. Nếu coroutine bị cancel, **rethrow cancellation**; đừng ép thành `Result.retry()`.
2. WorkManager quản lý trạng thái và việc lên lịch lại tùy nguyên nhân stop.
3. Nếu Worker đang còn chạy và gặp `IOException` thực, có thể `Result.retry()`.
4. Nếu API trả 409/401 không thể tự phục hồi, lưu trạng thái domain rồi dừng retry lệnh đó.
5. Dù WorkManager có lên lịch lại hay không, Room outbox phải giữ được command và có reconciliation.

### Ví dụ sai

```kotlin
catch (error: CancellationException) {
    return Result.retry() // SAI: nuốt tín hiệu stop.
}
```

Tại thời điểm WorkManager đã coi Worker là stopped, việc trả kết quả muộn cũng không phải bảo đảm WorkManager tiếp tục theo ý app.

### Ví dụ đúng

```kotlin
catch (cancel: CancellationException) {
    throw cancel
}
```

## 25. Phân loại HTTP sau khi constraint còn thỏa

Mạng có thể đang kết nối nhưng server vẫn lỗi. Phân loại:

| Kết quả | Có nên retry? | Ghi chú |
| --- | --- | --- |
| Mất kết nối/DNS/`IOException` | Thường có thể | Giữ cùng command ID, backoff |
| HTTP 408, 429, 502, 503, 504 | Thường có thể tùy API | Tôn trọng `Retry-After` và giới hạn |
| HTTP 401 | Có thể refresh token theo chính sách | Nếu không thể thì chờ đăng nhập |
| HTTP 403 | Thường cần xử lý quyền | Không retry mù |
| HTTP 409/412 | Cần đọc trạng thái server, merge/conflict | Không gửi lại payload stale vô hạn |
| HTTP 422 | Dữ liệu bị từ chối theo validation | Cần chỉnh nội dung/hợp đồng |
| 2xx hợp lệ | ACK trong Room | Chỉ sau khi xác minh response |
| Coroutine cancellation | **Không phân loại là HTTP retry** | Truyền cancellation ra ngoài |

### Giữ đúng ý nghĩa của 408 và timeout

**HTTP 408** là một **response status** do máy chủ/proxy trả; **socket timeout** là ngoại lệ client khi không có response phù hợp. Cả hai có thể dẫn đến retry, nhưng không phải cùng một tín hiệu.

### Không dựa vào chuỗi lỗi đã dịch

Đừng kiểm tra `error.message.contains("No internet")` để quyết định retry. Dùng loại exception, mã HTTP, hợp đồng API và trạng thái nghiệp vụ.

## 26. Quyền tài khoản vẫn phải được kiểm tra khi Worker chạy lại

WorkManager có thể chạy command nhiều giờ sau khi người dùng tạo nó. Trong khoảng thời gian đó:

- Người dùng đã logout account A.
- Người dùng đang login account B.
- Token của A hết hạn.
- Quyền sửa ghi chú trên server đã thay đổi.
- Tài khoản bị khóa hoặc bản ghi bị xóa.

### Bất biến

Một command có `accountId=A` **không được** gửi bằng token của B.

```kotlin
interface AccountCredentialProvider {
    suspend fun tokenForAccount(
        accountId: String
    ): String?
}
```

Nếu không có credential hợp lệ:

- Giữ command ở Room.
- Đánh dấu `NEEDS_AUTH` hoặc trạng thái tương đương.
- Không retry mạng vô hạn để tìm token.
- Khi người dùng xác thực lại **đúng account**, cho phép chuyển trạng thái và đánh thức WorkManager.

**Không ghi token vào `WorkRequest.inputData` hoặc outbox payload**. Lưu token theo chính sách credential storage của app, không qua Data của WorkManager và không log.

### Khi account đổi lúc request đang chạy

Một Worker có thể đã chụp credential A trước khi người dùng logout. Ứng dụng cần chính sách xử lý phiên bị thu hồi và dữ liệu A đã lưu trong Room, nhưng **không được tự thay token đang dùng bằng token B** ở giữa request.

## 27. UI: phân biệt chờ điều kiện và đã đồng bộ

Một ứng dụng Compose nên đọc trạng thái nghiệp vụ từ Room/Repository, không suy luận hoàn toàn từ một trạng thái WorkInfo.

### Các trạng thái có ích

```kotlin
sealed interface NoteSyncUiState {
    data object Synced : NoteSyncUiState
    data object Pending : NoteSyncUiState
    data object WaitingForConditions : NoteSyncUiState
    data object Syncing : NoteSyncUiState
    data object NeedsAuthentication : NoteSyncUiState
    data object NeedsUserDecision : NoteSyncUiState
    data class RetryableError(
        val reasonCode: String
    ) : NoteSyncUiState
}
```

`WaitingForConditions` có thể được suy từ thông tin WorkManager/Connectivity và trạng thái outbox theo một tầng điều phối phù hợp. **Không dùng trạng thái UI này làm chứng cứ WorkManager đã xác nhận một nguyên nhân stop cụ thể** nếu không có tín hiệu tương ứng.

### Compose hiển thị

```kotlin
@Composable
fun NoteSyncStatus(
    state: NoteSyncUiState
) {
    val label = when (state) {
        NoteSyncUiState.Synced ->
            "Đã đồng bộ"

        NoteSyncUiState.Pending ->
            "Đã lưu trên thiết bị. Chờ đồng bộ."

        NoteSyncUiState.WaitingForConditions ->
            "Đang chờ điều kiện để đồng bộ."

        NoteSyncUiState.Syncing ->
            "Đang đồng bộ..."

        NoteSyncUiState.NeedsAuthentication ->
            "Cần đăng nhập lại để đồng bộ."

        NoteSyncUiState.NeedsUserDecision ->
            "Có thay đổi cần bạn lựa chọn."

        is NoteSyncUiState.RetryableError ->
            "Đồng bộ tạm gián đoạn. Sẽ thử lại."
    }

    Text(label)
}
```

Cần import Compose `@Composable`/`Text` tương ứng. Khi phát hành, chuyển chuỗi sang `strings.xml` để hỗ trợ ngôn ngữ và kiểm thử accessibility/font scale.

### Mốc nào thực sự là SYNCED?

Chỉ khi máy chủ đã ACK command **và** Room đã cập nhật trạng thái cho **đúng revision hiện tại**. Không hiển thị SYNCED chỉ vì:

- `WorkManager.enqueueUniqueWork(...)` chạy xong.
- WorkInfo ở trạng thái `ENQUEUED`.
- Worker vừa bắt đầu.
- Có Internet.
- `doWork()` trả success nhưng business command vẫn BLOCKED.
- Một command revision cũ đã ACK.

## 28. Theo dõi WorkInfo: hữu ích nhưng không phải nguồn sự thật

WorkManager cung cấp API quan sát trạng thái work (theo ID, tag, unique work tùy API/version). Bạn có thể dùng để hiển thị **công việc đang chờ, đang chạy hoặc đã kết thúc**.

Tuy nhiên:

- Một WorkRequest có thể xử lý **nhiều command**.
- Một WorkRequest thành công không có nghĩa **mọi note đã SYNCED**.
- Worker có thể kết thúc vì đã lưu `NEEDS_AUTH` hoặc `NEEDS_USER_DECISION`.
- Một job có thể bị dừng và được lên lịch lại trong khi outbox vẫn giữ dữ liệu.
- WorkInfo/progress không thay thế trạng thái Row trong Room.

### `setProgress` dùng để làm gì?

Có thể cập nhật tiến độ giao diện, ví dụ số lệnh đã quét. Nhưng:

- Đây không phải nhật ký giao dịch nghiệp vụ.
- Không để tiến độ là bằng chứng duy nhất rằng server đã ACK.
- Không đưa toàn bộ nội dung ghi chú, token hoặc file lớn vào progress `Data`.
- Khi Worker bị dừng, tiến độ chưa chắc phản ánh trạng thái cuối của nghiệp vụ.

## 29. Tài nguyên và thời gian chạy Worker

WorkManager thiết kế cho các công việc nền có thể trì hoãn. Một Worker bị dừng không chỉ bởi constraint mà còn có thể do **giới hạn thực thi, quota, hệ thống ưu tiên công việc khác hoặc yêu cầu hủy**.

### Thiết kế tác vụ chia nhỏ

Đừng để một Worker:

1. Upload hàng nghìn attachment liên tục.
2. Giữ một transaction Room mở suốt quá trình.
3. Chờ API nhiều giờ.
4. Phải hoàn tất toàn bộ mới được lưu tiến độ nghiệp vụ.

Thay vào đó:

- **Một command** hoặc một batch nhỏ có giới hạn thời gian.
- ACK từng command trong Room transaction ngắn.
- Khi còn lệnh, tiếp tục theo lịch WorkManager và chính sách điều phối.
- Nếu cần upload lớn, dùng cơ chế upload có thể tiếp tục/chia phần và recovery được server hỗ trợ.
- Giới hạn concurrency để không khiến mất mạng một lần tạo hàng trăm request trùng.

**Đừng biến foreground service thành giải pháp mặc định để né constraint**. Nếu công việc cần giao diện foreground/long-running phù hợp, hãy đánh giá chính sách hệ điều hành và quyền, nhưng vẫn phải xử lý stop, cancellation và dữ liệu nghiệp vụ bền vững.

## 30. Kiểm thử phần nào bằng unit test?

Có thể unit test:

1. `CancellationException` được truyền ra chứ không thành `Result.success()`.
2. Lỗi `IOException` khi coroutine còn active dẫn đến kết quả retry domain.
3. HTTP 401/409/422 không tự retry vô hạn.
4. Lỗi mạng **không xóa outbox**.
5. Command ID vẫn giữ nguyên sau stop/retry.
6. Nếu ackRevision cũ hơn revision hiện tại, note vẫn PENDING.
7. Không gửi command account A bằng credential của B.
8. Không coi hàng đợi `IN_FLIGHT` đang đợi lease là trống.
9. Khi command BLOCKED, note độc lập khác vẫn được xử lý theo policy.
10. Worker không khởi đầu một lượt xử lý mới khi coroutine đã canceled.

### Fake processor có thể chủ động bị hủy

```kotlin
import kotlinx.coroutines.awaitCancellation

class WaitingProcessor : OutboxProcessor {
    override suspend fun syncOne(): SyncStep {
        awaitCancellation()
    }
}
```

Khi test coroutine gọi `syncOne()` rồi hủy `Job`, chờ coroutine hoàn tất và xác nhận cancellation được truyền ra. Đây là test **hành vi hợp tác hủy**, không phải mô phỏng chính xác WorkManager framework đang chuyển trạng thái constraints.

### Đừng viết test chậm bằng `Thread.sleep`

Dùng `kotlinx-coroutines-test` và fake clock/controlled suspend points để quyết định thời điểm hủy. Không dựa vào thời gian thật 120 giây để chờ lease hết hạn trong unit test; inject clock và đổi `now` trong test.

## 31. Test Room claim/lease và ACK

Room in-memory hoặc file-backed test giúp chứng minh transaction và SQL condition thực sự hoạt động, điều mà mock DAO không chứng minh được.

### Tình huống A — claim rồi bị gián đoạn

1. Insert command `PENDING`.
2. `claimNext(now=1_000)` trả token A; row thành `IN_FLIGHT`.
3. Không gọi ACK hoặc release (giả lập process bị kill).
4. `claimNext(now=2_000)` chưa thể claim vì lease chưa hết.
5. `claimNext(now=121_000)` có thể claim lại bằng token B.
6. Token B khác token A; command ID **không đổi**.

### Tình huống B — Worker cũ cố ACK

1. A đã claim, lease hết hạn.
2. B claim lại cùng command bằng token B.
3. A gọi `deleteIfOwned(commandId, tokenA)` → **0 row**.
4. B gọi `deleteIfOwned(commandId, tokenB)` → **1 row** khi hợp lệ.

Trong test production nên xác nhận cả transaction ACK và trạng thái NoteEntity không bị đánh dấu SYNCED sai.

### Tình huống C — rollback

1. Trong transaction lưu note + outbox, cố tình insert command trùng primary key với `ABORT`.
2. SQL insert ném exception.
3. Transaction rollback; note không được commit một nửa.
4. Outbox cũ vẫn nguyên.

### Tình huống D — stop sau HTTP, trước ACK

1. Fake server ghi nhận command `cmd-7`.
2. Client nhận stop trước khi gọi `acknowledge`.
3. Room vẫn chứa `cmd-7`.
4. Sau lease expiry, worker gửi/reconcile cùng ID.
5. Server trả kết quả idempotent, Room ACK đúng revision.

## 32. Kiểm thử WorkManager với môi trường kiểm thử

WorkManager có **work-testing** và các tiện ích như `TestDriver` để kiểm soát nhiều điều kiện chạy trong test. Chúng hữu ích cho kiểm tra:

- Work không chạy khi constraint **chưa được cho là đáp ứng**.
- Work có thể được chạy khi test đánh dấu điều kiện được đáp ứng.
- Enqueue unique work và WorkerFactory hoạt động đúng.
- Logic Worker trả success/retry theo domain.
- Backoff/lịch chạy được test trong phạm vi công cụ hỗ trợ.

### Một giới hạn cần ghi rõ

Các tiện ích kiểm thử WorkManager có thể cho phép **đánh dấu constraints đã thỏa** để kích hoạt công việc, nhưng **không tự thay thế kiểm thử đầy đủ việc constraint bị mất ngay khi Worker đang gửi HTTP** trên Android thực.

Ví dụ, chỉ gọi `testDriver.setAllConstraintsMet(workRequest.id)` và thấy worker hoàn tất **không chứng minh** coroutine đã được hủy đúng lúc Wi-Fi ngắt giữa request.

### Chiến lược kết hợp

| Lớp | Mục tiêu |
| --- | --- |
| Unit test processor | Cancellation, phân loại lỗi, idempotency |
| Room instrumentation | Claim/lease/ACK/rollback thực |
| WorkManager testing | Enqueue, constraints đầu vào, WorkerFactory |
| Mock HTTP server | Timeout, disconnect, ACK muộn, trùng command |
| Thiết bị/emulator | Thay đổi network/charging khi Worker đang chạy |
| End-to-end cold start | Khôi phục outbox sau process death/reboot |

## 33. Mock HTTP server: server đã nhận nhưng client bị dừng

Một test quan trọng phải mô phỏng trạng thái không chắc chắn:

```text
Client:
  PUT /notes/n-42
  Idempotency-Key: cmd-7

Server:
  Ghi nhận cmd-7 và cập nhật note.
  Cố ý chưa trả response / ngắt đường truyền.

Client:
  Coroutine bị hủy (giả lập mất constraint).
  Không ACK Room.

Client lần sau:
  PUT/reconcile cmd-7 với cùng payload và key.

Server:
  Nhận ra cmd-7 đã xử lý.
  Trả lại kết quả phù hợp, không áp dụng lần hai.
```

### Kỳ vọng

- Không có hai bản note hoặc hai side effect không mong muốn.
- Room không xóa command trước khi có kết quả hợp lệ.
- Command ID giữ nguyên qua retry.
- Khi server trả ACK và Room commit, UI mới hiện SYNCED.
- Nếu có revision local mới hơn, chỉ ACK command cũ, không đánh dấu revision mới SYNCED.

Test này kiểm tra đúng **điểm khó nhất của việc stop**: không chắc server đã apply request hay chưa.

## 34. Kiểm thử mất network/charging trên thiết bị

Một quy trình thực hành có kiểm soát:

1. Cài bản debug có telemetry không chứa nội dung ghi chú.
2. Tạo một command `PENDING` trong Room.
3. Cấu hình Worker với constraint `CONNECTED` hoặc `requiresCharging`.
4. Dùng fake server trì hoãn response để Worker còn đang chạy.
5. Đợi Worker thật sự bắt đầu và nhận claim (quan sát log/status hợp lệ).
6. **Mất điều kiện**: bật chế độ máy bay/ngắt mọi kết nối phù hợp, hoặc rút sạc.
7. Quan sát Worker bị yêu cầu dừng và coroutine có thể bị cancellation.
8. Kiểm tra Room: command chưa ACK không bị mất; có `IN_FLIGHT`/lease hoặc `PENDING`.
9. Phục hồi điều kiện; quan sát lượt chạy sau theo lịch hệ thống.
10. Kiểm tra claim/reconcile rồi ACK đúng một command logic.
11. Lặp lại bằng cách hủy process trước cleanup để xác minh recovery không phụ thuộc `finally`.
12. Lặp lại với server đã xử lý nhưng client chưa nhận ACK.

### Kỳ vọng khi làm test thiết bị

Đừng viết bài kiểm thử cứng rằng “Worker chắc chắn được start lại trong vòng 2 giây”. Android có thể hoãn thực thi theo lịch và giới hạn hệ thống. Tập trung vào **bất biến dữ liệu**, việc công việc có thể khởi động lại khi điều kiện/lịch cho phép và tính đúng của command.

### Phân biệt tái tạo Activity với process death

`ActivityScenario.recreate()` thử việc tạo lại Activity, **không chứng minh Worker/Room chịu được tiến trình bị kill**. Muốn kiểm tra recovery thực, dùng file-backed Room DB và kịch bản process restart/stop được kiểm soát.

## 35. Thay đổi constraint giữa chừng có phải “thất bại” của nghiệp vụ?

Không nhất thiết. Ví dụ app đặt “chỉ đồng bộ khi có Wi-Fi không metered” và người dùng rời khỏi vùng phủ Wi-Fi.

- WorkManager dừng công việc là **đúng chính sách tài nguyên**.
- Note vẫn đã được lưu cục bộ.
- Outbox tiếp tục pending.
- UI hiển thị “Đang chờ kết nối phù hợp”.
- Không báo “Lưu ghi chú thất bại” nếu Room đã commit.
- Không thông báo “Đã đồng bộ” khi server chưa ACK.

Chỉ khi ứng dụng cần một chế độ sync khẩn cấp, UX mới nên cho người dùng **chọn thay đổi điều kiện** theo chính sách sản phẩm (ví dụ cho phép dùng dữ liệu di động) và lập lịch công việc mới phù hợp. Không âm thầm bỏ constraint đã công bố để “hoàn tất nhanh”.

## 36. Tối ưu liveness: đừng để lệnh nằm chờ mãi

Một thiết kế an toàn không chỉ bảo toàn command mà còn cần **cơ hội thử lại**.

### Ba khoảng hở quan trọng

1. **Sau Room commit, trước enqueue:** work có thể chưa được tạo.
2. **Sau stop, trước lease expiry:** Worker mới có thể chưa claim được.
3. **Khi Worker gần kết thúc và command mới được commit:** unique `KEEP` có thể không tạo lượt mới.

### Cơ chế giảm rủi ro

- Startup/foreground reconciliation quét Room outbox.
- Một lịch kiểm tra định kỳ đã được đăng ký theo khả năng WorkManager, lưu ý periodic work có giới hạn và không bảo đảm đúng phút.
- Khi thấy `WaitingForLease`, lên lịch retry hoặc kiểm tra tại thời điểm phù hợp, không trả QueueEmpty giả.
- Khi command mới được commit, đánh thức work sau commit.
- Khi worker xử lý hết một batch, xem lại outbox và đối chiếu các command pending mới.
- Khi user re-auth/conflict resolved, đánh thức đúng command.
- Ghi metric về `pendingAge` để phát hiện lệnh mắc kẹt.

**Không tạo vòng chạy liên tục khi constraint chưa phù hợp.** Mọi retry phải tôn trọng điều kiện WorkManager và backoff, tránh drain pin.

## 37. Không nhầm retryCount WorkManager với attemptCount nghiệp vụ

WorkManager có thông tin như **run attempt count** của một WorkRequest. Nhưng một WorkRequest có thể xử lý nhiều command trong Room, và một command có thể tồn tại qua nhiều work request/phiên ứng dụng.

| Bộ đếm | Phạm vi | Dùng để làm gì |
| --- | --- | --- |
| WorkManager run attempt | Một WorkRequest | Điều phối retry của lịch chạy |
| `OutboxCommandEntity.attemptCount` | Một command nghiệp vụ | Theo dõi số lần claim/thử xử lý |
| Số request server nhận với `commandId` | Phía server | Phân tích idempotency/reconcile |

Không dùng `runAttemptCount` để suy số lần note `n-42` đã lên server; batch nhiều lệnh và stop có thể làm con số khác nhau.

### Khi retry quá nhiều lần

Một command có thể cần được chuyển sang trạng thái cần người dùng xử lý nếu liên tục gặp lỗi domain không tự phục hồi. Nhưng đừng xóa command chỉ vì vượt một ngưỡng retry để “làm hàng đợi sạch”. Cần bảo toàn thay đổi chưa gửi, thông báo rõ và có đường tiếp tục.

## 38. Ảnh đính kèm lớn: không upload lại mù

Với tệp lớn, stop khi mất mạng có thể xảy ra sau khi đã gửi một phần file.

### Một số hướng thiết kế

- Upload theo **chunk** với session ID ổn định nếu server hỗ trợ.
- Lưu upload session/offset đã được server xác nhận trong Room hoặc kho bền vững liên quan.
- Khi resume, hỏi server **offset đã nhận**, không chỉ lấy số byte client từng viết vào socket.
- Kiểm tra checksum/integrity trước khi đánh dấu hoàn tất.
- Không xóa file đính kèm gốc trước khi có xác nhận đủ dữ liệu.
- Không dựa vào callback `onStopped` để “lưu offset” cuối cùng nếu chưa được server xác nhận.

### Vì sao offset client đã gửi chưa đủ?

Socket có thể chấp nhận bytes vào buffer nhưng server chưa ghi chúng vào storage. Nếu app tin offset client mà bỏ qua đoạn server chưa có, attachment bị thiếu. **Checkpoint phải dựa vào ACK server hoặc giao thức resumable được thiết kế rõ**.

Bài tập này mở rộng nguyên tắc outbox/claim/ack của ghi chú text sang dữ liệu tệp.

## 39. Quan sát và chẩn đoán stop mà không lộ dữ liệu

Telemetry hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| `worker_started_count` | Số lượt Worker bắt đầu |
| `worker_stopped_count` | Số tín hiệu stop quan sát được |
| `outbox_pending_count` | Số lệnh đang chờ |
| `outbox_inflight_count` | Số lệnh có claim |
| `lease_expired_reclaim_count` | Số lệnh nhận lại sau khi lease hết |
| `retryable_network_error_count` | Lỗi mạng cần retry |
| `command_ack_latency_ms` | Thời gian từ local commit đến ACK |
| `oldest_pending_age_ms` | Độ tuổi command pending lâu nhất |
| `duplicate_idempotency_seen_count` | Số request lặp được server phát hiện |
| `needs_auth_count` | Lệnh chờ xác thực |
| `needs_conflict_resolution_count` | Lệnh bị chặn bởi xung đột |

### Stop reason trong API phiên bản mới

Một số phiên bản WorkManager có API cung cấp **thông tin nguyên nhân stop** để chẩn đoán. Tên hằng số và cách lấy phụ thuộc version AndroidX mà dự án thực sự dùng; hãy kiểm tra API của version đã khóa trước khi dùng một constant cụ thể.

Không viết logic sống còn kiểu “chỉ khi reason bằng NETWORK_LOST mới giữ command”. **Mọi đường gián đoạn chưa ACK đều phải bảo toàn outbox**, còn stop reason chỉ giúp quan sát và tối ưu.

### Không log nội dung ghi chú

Không log `titleSnapshot`, `bodySnapshot`, access token, refresh token hoặc full request payload. Chỉ log metadata tối thiểu phù hợp chính sách bảo mật. Một command ID cũng có thể liên kết dữ liệu người dùng, nên cân nhắc hashing/redaction khi gửi telemetry từ thiết bị.

## 40. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Coi constraint chỉ được kiểm tra trước lúc bắt đầu | Worker bất ngờ bị stop giữa HTTP | Thiết kế cancellation/recovery |
| Gọi `Result.success()` khi bắt `CancellationException` | Có thể ghi nhận thành công giả | Rethrow cancellation |
| Gọi `Result.retry()` trong mọi stop | Không tôn trọng stop lifecycle | Để WorkManager xử lý stop; chỉ retry lỗi tạm khi còn chạy |
| Lưu command trong RAM | Process death làm mất ý định gửi | Room outbox |
| Xóa outbox khi bắt đầu HTTP | Mất command nếu gửi thất bại/stop | Chỉ ACK sau response hợp lệ |
| Xóa command trong `onStopped()` | Không biết server đã nhận hay chưa | Giữ command; retry/reconcile |
| Coi `finally` chắc chắn chạy | Process bị kill trước cleanup | Lease expiry + recovery |
| `IN_FLIGHT` không có lease | Command bị kẹt vô hạn | Lease/claim token |
| Worker mới thấy không claimable thì success | Quên command còn đợi lease | Phân biệt WaitingForLease |
| Hai Worker cùng lấy một row PENDING | Gửi trùng | Claim transaction + token; server idempotency |
| Đổi `commandId` mỗi lần retry | Tạo side effect lặp | Giữ ID cho cùng lệnh logic |
| Retry cùng ID với payload đã đổi | Phá hợp đồng idempotency | Tạo command mới khi ý định mới |
| Worker A ACK row do B đang claim | Xóa sai dữ liệu | Token guard trong SQL |
| ACK rev 7 làm note rev 8 thành SYNCED | UI báo sai | Revision guard |
| Dùng `UNMETERED` cho mọi sync nhỏ | Lệnh chờ rất lâu không cần thiết | Constraint theo nhu cầu sản phẩm |
| Dùng `CONNECTED` làm bằng chứng server reachable | HTTP vẫn timeout/503 | Phân loại và retry lỗi mạng |
| Retry 401/409 vô hạn | Tốn pin, không giải quyết nghiệp vụ | NEEDS_AUTH/NEEDS_USER_DECISION |
| Coi `KEEP` luôn đánh thức mọi command mới | Race gần cuối Worker | Startup/reconciliation/drain check |
| Tự chạy network trong `onStopped()` | Phá yêu cầu dừng, trùng request | Callback ngắn, không I/O dài |
| Giữ transaction Room khi gọi API | Khóa DB lâu, nguy cơ deadlock/lag | HTTP ngoài transaction |
| Chỉ test WorkManager khi conditions met | Bỏ sót stop giữa chừng | Unit cancellation + device tests |
| Dùng `Thread.sleep` kiểm tra stop | Test flaky, lãng phí | Controlled coroutine/test server |
| Đăng nhập B rồi gửi command A | Rò dữ liệu xuyên tài khoản | Account-scoped outbox/credential |
| Đăng ký quá nhiều WorkRequest cho từng ký tự | Quota, pin và scheduler quá tải | Persist Room + batch outbox |
| Nói “Đã đồng bộ” khi Worker chưa ACK | Mất niềm tin, hiểu sai | Dựa vào Room ACK đúng revision |

## 41. Bài thực hành

### Bài 1 — Mạng mất giữa PUT

Một Worker đang gửi `cmd-7` (note revision 7), sau đó `CONNECTED` mất hiệu lực. Client không nhận response, nhưng server có thể đã commit.

Hãy mô tả phải giữ row gì trong Room, Worker cần làm gì với `CancellationException`, và vì sao lần sau không được tạo command ID mới.

### Bài 2 — Rút sạc

WorkRequest có `setRequiresCharging(true)`. Người dùng rút sạc khi upload được khoảng 80%.

Có được khẳng định Worker sẽ chạy nốt 20% không? App nên xử lý file upload session/offset ra sao?

### Bài 3 — Cleanup trong `finally`

Một developer viết:

```kotlin
try {
    uploadAll()
} finally {
    saveProgressToRoom()
}
```

Nếu coroutine đã bị cancel, hàm suspend `saveProgressToRoom()` có thể gặp gì? Nếu bọc `NonCancellable` thì còn rủi ro nào? Thiết kế bền vững hơn là gì?

### Bài 4 — Lease chưa hết khi mạng trở lại

Worker A claim `cmd-10` lúc 10:00, lease 2 phút. Mạng mất lúc 10:00:30, trở lại lúc 10:00:40. Worker B bắt đầu và `findClaimable()` trả null vì row `IN_FLIGHT` chưa hết lease.

Vì sao B không được coi hàng đợi đã trống? Cần trả trạng thái domain nào và cần trigger nào để xử lý lại sau 10:02?

### Bài 5 — Claim token

A claim command với token `A1`. A bị stop, lease hết hạn, B claim với token `B2`.

A cố thực hiện `deleteIfOwned(commandId, "A1")`. Câu SQL nên trả bao nhiêu row? B được phép làm gì sau ACK?

### Bài 6 — HTTP 503 khi constraint vẫn thỏa

`NetworkType.CONNECTED` còn phù hợp, nhưng server trả HTTP 503 với `Retry-After`.

Đây có phải Worker đã bị stop do constraint không? Hãy phân loại kết quả, chính sách retry và dữ liệu cần giữ trong Room.

### Bài 7 — HTTP 401 sau khi tài khoản đổi

Outbox có command account A. WorkManager được đánh thức khi người dùng đang đăng nhập account B; A không còn credential hợp lệ.

Worker có được dùng token B không? Nên đưa command vào trạng thái nào và khi nào đánh thức lại?

### Bài 8 — Room revision guard

Worker gửi command revision 7. Người dùng tiếp tục lưu note revision 8 khi Worker đang chờ ACK.

Hãy viết điều kiện SQL cập nhật `SYNCED` đúng và giải thích vì sao không được đổi revision 8 thành SYNCED.

### Bài 9 — Enqueue KEEP race

Worker A vừa kiểm tra outbox rỗng; cùng lúc một thao tác local save commit command B. `enqueueUniqueWork(... KEEP ...)` không tạo lượt mới vì A vẫn đang tồn tại, nhưng sau đó A kết thúc.

Đề xuất ít nhất hai trigger/reconciliation giúp command B có cơ hội được gửi.

### Bài 10 — Test cancellation

Dùng fake processor có `awaitCancellation()`. Viết ý tưởng test hủy `Job` và chứng minh coroutine không trả kết quả “success” giả, đồng thời dữ liệu command trong fake/Room vẫn còn pending.

### Bài 11 — Tránh retry vô ích

Hãy phân loại các trường hợp:

1. `SocketTimeoutException`.
2. HTTP 503.
3. HTTP 401 sau refresh token thất bại.
4. HTTP 409 do hai thiết bị sửa cùng field.
5. Coroutine bị WorkManager stop.
6. HTTP 422 do body không hợp lệ.

Với mỗi trường hợp, nêu có retry tự động hay không, dữ liệu outbox giữ thế nào và UI hiển thị gì.

### Bài 12 — Kiểm thử end-to-end

Thiết kế ma trận ít nhất tám test, bắt buộc có:

- Worker không bắt đầu khi chưa có mạng.
- Worker đang chạy bị mất constraint mạng.
- Rút sạc khi requiresCharging.
- Worker chết trước cleanup.
- Lease hết hạn và được claim lại.
- Server ACK nhưng client chưa commit ACK.
- Worker cũ ACK sai claim token.
- WorkManager chạy lại trong lúc lease chưa hết.
- Đổi account.
- ACK revision cũ sau khi note đã có revision mới.

Với mỗi test, nêu **trạng thái Room trước/sau**, điều kiện WorkManager, số lần gọi server có thể xảy ra và thông báo đúng trên UI.

### Bài 13 — Cải thiện khả năng quan sát

Team báo “WorkManager lúc chạy lúc không”. Hãy đề xuất metric để phân biệt work **chờ constraints**, work **đã nhận stop**, command **mắc lease**, server **HTTP lỗi** và command **đã ACK**. Những dữ liệu gì không được ghi vào log?

### Bài 14 — Chọn constraint cho sản phẩm

Ứng dụng hỗ trợ đồng bộ ghi chú text nhỏ và upload video đính kèm 200 MB. Bạn sẽ dùng cùng một WorkRequest/constraint cho cả hai không? Hãy đề xuất cách phân chia và đánh đổi tốc độ đồng bộ, dữ liệu di động, pin và khả năng resume.

### Tự đối chiếu

**Bài 1:** Giữ command `cmd-7` trong Room chưa ACK, dù trạng thái có thể là IN_FLIGHT chờ lease; rethrow `CancellationException`, retry/reconcile cùng command ID vì server có thể đã apply.

**Bài 2:** Không có bảo đảm được chạy nốt. Nếu upload lớn, dùng session/chunk và checkpoint do server xác nhận; khi Worker mới chạy, kiểm tra trạng thái server rồi tiếp tục thay vì tin “đã viết 80% vào socket”.

**Bài 3:** Suspend cleanup trong coroutine bị cancel có thể bị cancel ngay; `NonCancellable` chỉ là best-effort và không chống process kill. Lưu progress/checkpoint trước đó vào Room/server, claim lease và recovery.

**Bài 4:** Hàng đợi không rỗng vì `cmd-10` chưa ACK; trả `WaitingForLease` hoặc trạng thái tương đương. Có WorkManager retry/reconciliation sau lease, không success giả rồi quên command.

**Bài 5:** Token A1 không khớp sau B claim nên xóa 0 row. B dùng B2 có thể ACK trong transaction, cập nhật note theo revision nếu server đã xác nhận.

**Bài 6:** 503 là HTTP response, không phải stop do constraint. Giữ command; retry với backoff và `Retry-After` theo hợp đồng; không xóa lệnh.

**Bài 7:** Không dùng token B. Giữ command của A ở `NEEDS_AUTH`/BLOCKED, yêu cầu auth lại đúng account; chỉ khi có credential hợp lệ mới trigger lại.

**Bài 8:** `UPDATE notes SET syncStatus='SYNCED' WHERE accountId=:accountId AND noteId=:noteId AND localRevision=:ackRevision`. Với rev 8 hiện hành và ackRevision 7, 0 row; note rev 8 vẫn pending.

**Bài 9:** Startup/foreground reconciliation; periodic recovery đã đăng ký; sau Worker drain kiểm tra lại outbox và lên lịch theo chính sách. `KEEP` không phải transaction với Room.

**Bài 10:** Fake `awaitCancellation()` bị hủy qua `Job.cancel()`; assert cancellation đã truyền ra, không coi work thành công. Outbox command vẫn chưa ACK; test framework cancellation khác test device constraint loss.

**Bài 11:** Timeout/503 thường retry có kiểm soát; 401 không thể refresh cần auth; 409 cần merge/chọn; cancellation phải propagate; 422 cần sửa dữ liệu, không retry mù. Mọi command chưa ACK phải giữ theo trạng thái domain.

**Bài 12:** Kết hợp Room instrumentation, mock server, test driver và kiểm thử thiết bị. Quan trọng nhất là không mất command, token/revision guards đúng và kết quả server lặp an toàn. Không yêu cầu WorkManager restart tức thì.

**Bài 13:** Theo dõi run started/stopped, pending/inflight, age, lease expired, HTTP status, retries, ACK latency và account auth blocked theo mức được phép. Không log note text, token, payload nhạy cảm.

**Bài 14:** Có thể đồng bộ text nhỏ với `CONNECTED`; video lớn với `UNMETERED`/`CHARGING` theo lựa chọn sản phẩm. Tách queue/Worker policy khi cần, upload chunk/resumable và thông báo rõ độ trễ.

## 42. Checklist trước khi phát hành

| Mục | Cần xác minh |
| --- | --- |
| Constraints | Phù hợp loại dữ liệu, không chặn sync vô lý |
| Stop handling | `CancellationException` được rethrow |
| `onStopped` | Không chứa logic I/O cần bảo đảm hoàn tất |
| Room outbox | Note + command lưu nguyên tử |
| Claim | Có transaction và token |
| Lease | Có expiry/recovery khi Worker chết |
| Duplicate requests | Server hỗ trợ idempotency/reconcile |
| ACK | Transaction và localRevision guard |
| Scheduler | Có đường phục hồi sau commit-before-enqueue |
| Unique `KEEP` | Có xử lý race cuối lượt |
| Account | Không dùng credential B cho command A |
| HTTP failures | 401/409/422 không retry mù |
| WorkerFactory | Tạo được Worker có dependency |
| Test framework | Phân biệt constraint initial vs loss mid-run |
| Device tests | Mất mạng/rút sạc giữa HTTP, process kill |
| UI | Phân biệt local saved, waiting, synced |
| Telemetry | Không log ghi chú/token |
| Migration | Không mất dữ liệu outbox khi nâng cấp |
| Google Play | Đánh giá chính sách tác vụ nền/foreground phù hợp sản phẩm |

## 43. Ghi nhớ

**Constraints của WorkManager không phải một lời hứa rằng điều kiện sẽ ổn định đến cuối tác vụ.** Nếu WorkRequest yêu cầu mạng, nguồn sạc, pin hoặc dung lượng phù hợp, WorkManager có thể **dừng Worker đang chạy** khi điều kiện thay đổi và điều phối lượt sau khi điều kiện đáp ứng trở lại. Với `CoroutineWorker`, hãy **tôn trọng cancellation, rethrow `CancellationException` và không biến stop thành thành công giả**; `onStopped()` và `finally` chỉ hỗ trợ dọn dẹp best-effort, không chống được việc process bị kill.

Để không mất ghi chú ngoại tuyến, hãy **ghi note và outbox cùng một transaction Room**, claim command bằng token và lease, giữ `commandId` ổn định qua retry, và chỉ ACK khi server xác nhận với điều kiện revision phù hợp. Khi Worker mới chạy quá sớm mà lease chưa hết, phải nhận ra **WaitingForLease**, không coi hàng đợi đã trống. WorkManager chỉ đánh thức xử lý; **Room outbox là nguồn sự thật về lệnh chưa đồng bộ**.

Trong ứng dụng **Kotlin + Jetpack Compose + ViewModel/StateFlow + Room + WorkManager**, UI phải nói chính xác **đã lưu trên thiết bị**, **đang chờ điều kiện** hay **đã đồng bộ**. Kiểm thử cả loss-of-constraints giữa HTTP, cancellation, process death, idempotency, lease recovery và account isolation; không dựa vào một test Worker chạy thành công lúc mạng tốt rồi kết luận hệ thống sẽ an toàn khi bị dừng.
