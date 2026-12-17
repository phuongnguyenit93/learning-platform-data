# Cấu hình backoff mà không giả định tác vụ chạy đúng giờ

Người học bấm **Lưu ghi chú** trong một ứng dụng Android. Nội dung được ghi vào Room ngay, nhưng mạng đang chập chờn nên lần đồng bộ đầu lên máy chủ thất bại. Ứng dụng cần thử lại, nhưng không nên gửi request liên tục hoặc hứa với người dùng rằng “30 giây nữa sẽ đồng bộ xong”.

**Backoff** là chính sách tăng khoảng chờ giữa các lần thử lại sau lỗi. Với WorkManager, ứng dụng cấu hình `setBackoffCriteria()` trên `WorkRequest` và Worker trả `Result.retry()` nếu lỗi **có thể khắc phục khi thử lại**. Tuy nhiên, khoảng backoff không phải lịch hẹn chính xác. Android có thể trì hoãn công việc do constraints, Doze, chế độ tiết kiệm pin, hạn ngạch và các quyết định của bộ lập lịch hệ thống.

Bài này thuộc chương **WorkManager** trong lộ trình **phát triển ứng dụng Android bằng Kotlin và Jetpack Compose**. Ví dụ xuyên suốt là màn hình ghi chú lưu dữ liệu cục bộ bằng **Room**, hiển thị qua **ViewModel/StateFlow**, và đồng bộ qua **WorkManager** khi mạng cho phép. Chúng ta sẽ phân biệt delay tối thiểu với giờ chạy thật, chọn retry theo nguyên nhân lỗi, chống gửi lặp và kiểm thử lịch nền không chính xác.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt retry, backoff, initial delay, periodic work và thời gian chạy thực tế.
2. Cấu hình `BackoffPolicy.LINEAR` và `BackoffPolicy.EXPONENTIAL`.
3. Giải thích giá trị mặc định, giới hạn delay và `runAttemptCount` của WorkManager.
4. Hiểu vì sao `Result.retry()` **không** đồng nghĩa “Worker chạy lại đúng N giây sau”.
5. Kết hợp `Constraints` với backoff mà không coi mạng CONNECTED là API chắc chắn thành công.
6. Phân loại lỗi HTTP/network thành retryable, cần xác thực, conflict hoặc lỗi vĩnh viễn.
7. Tránh retry storm, vòng lặp delay thủ công và mất tín hiệu đánh thức WorkManager.
8. Dùng Room outbox bảo vệ ghi chú khi WorkRequest bị dừng hoặc quá trình bị hủy.
9. Gửi lại command với ID ổn định để bảo đảm idempotency và tránh ghi đè revision mới.
10. Thiết kế thông báo Compose trung thực với dữ liệu đã lưu cục bộ và chưa ACK từ server.
11. Kiểm thử constraint, retry, timeout sau commit, đổi tài khoản và process recreation.
12. Nhận biết trường hợp cần SLA chính xác, khi WorkManager không phải bộ hẹn giờ phù hợp.

## 2. Backoff giải quyết điều gì?

Trong thực tế, tác vụ nền có thể lỗi vì:

- Wi-Fi mất ngay lúc gửi request.
- Thiết bị đổi mạng di động, DNS không phân giải kịp.
- Server tạm thời trả 503 hoặc bị giới hạn 429.
- Request hoàn tất ở server nhưng response bị mất.
- Thiết bị chuyển sang trạng thái không còn đáp ứng một constraint.
- Công việc bị dừng vì quản lý tài nguyên của hệ điều hành.

Nếu ứng dụng retry trong một vòng lặp ngay lập tức, nó có thể làm tốn pin, dữ liệu di động và làm server quá tải. Nếu chỉ thử một lần rồi bỏ, ghi chú đã lưu offline có thể mãi mãi chưa được đồng bộ.

Backoff cho phép **giãn nhịp thử lại**, đặc biệt khi lỗi kéo dài. Nhưng backoff giải quyết **tần suất thử**, không bảo đảm server sẽ sẵn sàng, token sẽ hợp lệ hay Worker sẽ được thực thi tại một timestamp chính xác.

~~~mermaid
flowchart TD
    Start["WorkRequest được enqueue"] --> Check{"Đủ điều kiện chạy?"}
    Check -->|Chưa| Wait["Chờ thời gian và constraints"]
    Wait --> Check
    Check -->|Có, hệ thống cấp lịch| Run["Worker.doWork()"]
    Run --> Result{"Result"}
    Result -->|success| Success["SUCCEEDED"]
    Result -->|failure| Failure["FAILED"]
    Result -->|retry| Backoff["WorkManager tính backoff"]
    Backoff --> Wait
~~~

Mũi tên từ Wait về Check không nói việc kiểm tra diễn ra từng giây. Nó chỉ mô tả rằng WorkManager cần đợi hệ thống quyết định thời điểm có thể chạy lại.

### 2.1. Không nhầm WorkManager với một bộ đếm thời gian

WorkManager phù hợp cho **công việc cần được hoàn thành bền vững khi điều kiện cho phép**, như đồng bộ ghi chú, tải metadata, làm sạch dữ liệu hoặc gửi bản cập nhật cục bộ. Nó không phải một cơ chế đảm bảo thực thi chính xác vào 08:00:00 hay sau đúng 30 giây.

Khi yêu cầu nghiệp vụ cần một mốc thời gian chặt chẽ, phải xem xét lại kiến trúc, vòng đời và cơ chế lịch của Android. Không thể sửa tính không chính xác của WorkManager chỉ bằng cách giảm backoff xuống mức tối thiểu.

## 3. Ba kết quả của Worker

Một `CoroutineWorker` thường kết thúc lần chạy bằng:

| Kết quả | Ý nghĩa với OneTimeWorkRequest | Ví dụ |
|---|---|---|
| `Result.success()` | Lần work kết thúc thành công | Đồng bộ đã ACK hoặc không còn lệnh đủ điều kiện theo hợp đồng Worker |
| `Result.retry()` | Work được xếp lại để thử theo backoff | Timeout/IOException tạm thời |
| `Result.failure()` | Work kết thúc thất bại, không tự retry theo chính sách backoff | Input của WorkRequest không hợp lệ hoặc lỗi vĩnh viễn |

**Không đánh đồng WorkInfo SUCCEEDED với “mọi ghi chú đã đồng bộ”.** Một Worker có thể kết thúc Success vì tất cả lệnh còn lại ở trạng thái `WAITING_AUTH` hoặc `CONFLICT`; nếu đã ghi những trạng thái đó vào Room, kết thúc lần chạy Worker là hợp lệ, nhưng việc đồng bộ nghiệp vụ chưa hoàn thành.

### 3.1. Điều gì kích hoạt backoff?

WorkManager dùng backoff khi Worker **yêu cầu thử lại**, điển hình là trả `Result.retry()`. Nếu WorkRequest chưa từng chạy mà chỉ đang chờ constraints, đó là **chờ đủ điều kiện**, không phải retry do lỗi trước đó.

Một số gián đoạn do hệ thống có hành vi lên lịch lại riêng; không được mặc định chúng tương đương mọi chi tiết với Worker's `Result.retry()`.

### 3.2. Throw exception có đủ để retry không?

Không nên dựa vào việc ném một exception bất kỳ để WorkManager tự hiểu đó là lỗi mạng tạm. Hãy phân loại lỗi và **chủ động** trả retry khi phù hợp. Với coroutine, `CancellationException` phải được truyền tiếp để bảo toàn cơ chế hủy.

## 4. Cấu hình backoff trong Kotlin

Ví dụ một lần đồng bộ ghi chú:

~~~kotlin
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import java.util.concurrent.TimeUnit

val request =
    OneTimeWorkRequestBuilder<SyncNotesWorker>()
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(
                    NetworkType.CONNECTED
                )
                .build()
        )
        .setBackoffCriteria(
            BackoffPolicy.EXPONENTIAL,
            30L,
            TimeUnit.SECONDS
        )
        .build()
~~~

`SyncNotesWorker` là CoroutineWorker do ứng dụng xây dựng, không phải class tích hợp sẵn. Khi nó trả `Result.retry()`, WorkManager áp dụng chính sách backoff lũy thừa với delay ban đầu 30 giây.

### 4.1. Thay sang backoff tuyến tính

~~~kotlin
.setBackoffCriteria(
    BackoffPolicy.LINEAR,
    30L,
    TimeUnit.SECONDS
)
~~~

Khi số lần retry tăng, khoảng chờ tăng tuyến tính thay vì lũy thừa. Chính sách nào tốt hơn phụ thuộc tính chất dịch vụ, ảnh hưởng pin/mạng và yêu cầu UX.

### 4.2. Cấu hình tối thiểu hợp lệ

~~~kotlin
import androidx.work.WorkRequest

val request =
    OneTimeWorkRequestBuilder<SyncNotesWorker>()
        .setBackoffCriteria(
            BackoffPolicy.LINEAR,
            WorkRequest.MIN_BACKOFF_MILLIS,
            TimeUnit.MILLISECONDS
        )
        .build()
~~~

Theo Android Developers, giá trị tối thiểu của backoff là **10 giây**. WorkManager giới hạn giá trị cấu hình trong khoảng `MIN_BACKOFF_MILLIS` và `MAX_BACKOFF_MILLIS`.

Đừng viết một delay 1 giây rồi kỳ vọng WorkManager sẽ thử lại 60 lần/phút; đây không phải thư viện polling chính xác.

### 4.3. Nếu không gọi setBackoffCriteria?

Theo tài liệu WorkManager, giá trị mặc định là:

- Policy: `BackoffPolicy.EXPONENTIAL`.
- Delay ban đầu: **30 giây**.

Nên viết chính sách rõ ràng ở tác vụ cần review và kiểm thử, thay vì suy đoán mặc định “retry tức thì”.

## 5. LINEAR và EXPONENTIAL — so sánh

Giả sử cấu hình delay ban đầu **30 giây**. Trong một mô hình lý tưởng bỏ qua thời gian request và hệ điều hành:

| Retry sau lần thất bại | LINEAR: khoảng chờ | EXPONENTIAL: khoảng chờ |
|---:|---:|---:|
| 1 | 30 giây | 30 giây |
| 2 | 60 giây | 60 giây |
| 3 | 90 giây | 120 giây |
| 4 | 120 giây | 240 giây |
| 5 | 150 giây | 480 giây |

Các giá trị lớn đều chịu giới hạn backoff của WorkManager. Đây **không phải bảng mốc giờ chạy thực tế**.

### 5.1. Ví dụ các mốc lý tưởng

Giả sử Worker chạy lần đầu lúc **14:00:00**, gặp lỗi và trả retry gần như ngay lập tức:

| Mốc | LINEAR | EXPONENTIAL |
|---|---|---|
| Lần chạy đầu | 14:00:00 | 14:00:00 |
| Retry 1 có thể đủ điều kiện | 14:00:30 | 14:00:30 |
| Retry 2 có thể đủ điều kiện | 14:01:30 | 14:01:30 |
| Retry 3 có thể đủ điều kiện | 14:03:00 | 14:03:30 |

Ví dụ **cộng dồn khoảng chờ lý tưởng** nhằm giúp học cách phân biệt hai chính sách. Nếu Worker retry 1 thực sự chạy lúc 14:07 vì thiết bị ở Doze, lịch tiếp theo phải xét lần thực tế tương ứng, không tiếp tục coi 14:01:30 là mốc có thể cam kết.

### 5.2. Chọn tuyến tính khi nào?

Có thể dùng nếu lỗi dự kiến ngắn, cần giãn request đều đặn, và môi trường server tương đối ổn định. Tuy nhiên nếu server bị quá tải nhiều giờ, linear vẫn có thể tạo nhiều request; đừng chọn chỉ vì lần thử thứ ba đến sớm hơn.

### 5.3. Chọn lũy thừa khi nào?

Là lựa chọn thường dùng cho lỗi network/server tạm vì khoảng chờ tăng nhanh, giúp giảm request khi lỗi kéo dài. Nhưng UX phải cho phép người dùng tiếp tục đọc ghi chú từ Room mà không chờ mạng.

### 5.4. Không ghép một delay thủ công với backoff vô lý

Không nên:

~~~kotlin
override suspend fun doWork(): Result {
    delay(60_000L)
    return Result.retry()
}
~~~

Nếu mục tiêu duy nhất là chờ retry, cách này giữ Worker hoạt động không cần thiết rồi vẫn bị WorkManager áp thêm backoff. Đặt chính sách lên WorkRequest; nếu có giới hạn đặc thù của server, dùng một lịch đánh thức bền vững có thiết kế phù hợp.

## 6. Thời gian đủ điều kiện khác thời gian thực thi

Có ít nhất bốn mốc:

| Mốc | Diễn giải |
|---|---|
| `enqueuedAt` | Lúc WorkRequest được gửi vào WorkManager |
| `eligibleAt` | Lúc các điều kiện delay/backoff đã đủ trên lý thuyết |
| `startedAt` | Lúc Android thực sự cho Worker chạy |
| `completedAt` | Lúc Worker hoàn tất và kết quả được xử lý |

Backoff và constraints cùng ảnh hưởng **eligibleAt**, còn **startedAt** còn phụ thuộc lịch hệ thống, pin, Doze và tài nguyên. Không được viết điều kiện nghiệp vụ dựa trên giả định `startedAt == eligibleAt`.

### 6.1. Điều gì làm Worker chạy muộn?

- **Doze** khi thiết bị ít hoạt động.
- **App Standby** và chế độ tiết kiệm pin.
- JobScheduler và giới hạn chạy nền của hệ điều hành.
- Công việc khác đang cần tài nguyên.
- Network constraints chưa đáp ứng.
- Work chain còn chờ điều kiện phụ thuộc.
- Thiết bị bị quá tải hoặc phải khôi phục trạng thái công việc.

Một lần đủ 30 giây backoff không phải một quyền bắt hệ thống cấp CPU ngay lập tức.

### 6.2. Mất mạng lâu hơn khoảng backoff

~~~text
14:00 Worker gửi API và gặp lỗi.
14:00 Worker trả Result.retry().
14:00:30 Khoảng backoff giả định đã qua.
14:00:30 Thiết bị vẫn offline.
14:23 Internet khả dụng trở lại.
14:25 Hệ thống mới cấp lịch chạy.
~~~

Đây là **kịch bản giả định**; phút 14:25 không phải hạn mức hay lời hứa của Android. Với `NetworkType.CONNECTED`, WorkManager cần chờ điều kiện mạng; ngay khi điều kiện thỏa, hệ thống vẫn có thể trì hoãn.

### 6.3. Vì sao UI không nên đếm ngược 30 giây?

Nếu UI hiện “Còn 00:00 để đồng bộ” nhưng Android vẫn chờ pin/network, nó vừa sai kỳ vọng vừa gây nhầm là ứng dụng hỏng.

Ưu tiên các câu:

- “Đã lưu trên thiết bị. Sẽ thử đồng bộ khi điều kiện cho phép.”
- “Chưa thể kết nối máy chủ; ghi chú vẫn có trên thiết bị.”
- “Đang chờ đồng bộ.”
- “Có thay đổi cần xử lý trước khi tiếp tục.”

Nếu hiển thị thời gian dự kiến, hãy gắn nhãn **ước tính** và không hứa chắc một kết quả server ở mốc đó.

## 7. Phân biệt initial delay, backoff và chu kỳ

| Cơ chế | Vai trò | Bắt đầu tính ở đâu? |
|---|---|---|
| `setInitialDelay` | Trì hoãn lần chạy đầu | Khi work được lên lịch |
| `setBackoffCriteria` | Chờ sau khi Worker yêu cầu retry | Sau lần chạy cần retry |
| `PeriodicWorkRequest` | Lặp lại công việc trong những khoảng định kỳ không chính xác | Theo quy tắc periodic scheduling |

Ví dụ WorkRequest có cả initial delay và backoff:

~~~kotlin
val work =
    OneTimeWorkRequestBuilder<SyncNotesWorker>()
        .setInitialDelay(5L, TimeUnit.MINUTES)
        .setBackoffCriteria(
            BackoffPolicy.EXPONENTIAL,
            30L,
            TimeUnit.SECONDS
        )
        .build()
~~~

Nghĩa là lần chạy đầu **ít nhất** chờ initial delay theo điều kiện scheduling; nếu lần chạy đó thất bại và trả retry, các lần tiếp theo áp backoff. Không nên cộng chúng thành một SLA chính xác.

### 7.1. Periodic work có khoảng tối thiểu 15 phút

Android Developers quy định chu kỳ tối thiểu **15 phút** cho `PeriodicWorkRequest`. Nó có thể bị trễ do Doze hoặc constraints. Dùng cho kiểm tra/đồng bộ định kỳ chấp nhận sự không chính xác, không dùng như bộ hẹn giờ 15 phút chính xác.

~~~kotlin
val periodic =
    PeriodicWorkRequestBuilder<RefreshMetadataWorker>(
        6L,
        TimeUnit.HOURS
    )
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(NetworkType.CONNECTED)
                .build()
        )
        .setBackoffCriteria(
            BackoffPolicy.EXPONENTIAL,
            1L,
            TimeUnit.MINUTES
        )
        .build()
~~~

Nếu PeriodicWorker trả retry, backoff có thể áp dụng. Nó không có nghĩa cứ đúng 00:00, 06:00, 12:00, 18:00 sẽ chạy.

### 7.2. Cần lịch đúng giờ thì sao?

Một nghiệp vụ bắt buộc thực hiện tại một giờ đồng hồ cụ thể cần đánh giá API lịch phù hợp, quyền hệ điều hành và chính sách tính năng (như AlarmManager/exact alarm trong những trường hợp được phép). Đồng bộ ghi chú offline thường không cần exact scheduling; WorkManager thích hợp hơn cho công việc có thể trì hoãn.

## 8. Constraints và mạng thực tế

Thường cấu hình:

~~~kotlin
val constraints = Constraints.Builder()
    .setRequiredNetworkType(NetworkType.CONNECTED)
    .build()
~~~

Nhưng CONNECTED **không bảo đảm** server trả HTTP 200. DNS, TLS, captive portal, token hết hạn và server 5xx vẫn có thể xảy ra.

Nếu cần tránh mạng tính phí cho tệp lớn, có thể cân nhắc `NetworkType.UNMETERED`, nhưng phải thông báo rằng đồng bộ có thể chờ đến khi có mạng đáp ứng điều kiện. Không dùng UNMETERED chỉ để “giúp retry đúng giờ”.

### 8.1. Constraints có thể mất giữa lúc chạy

Worker bắt đầu với mạng, sau đó mạng bị ngắt. WorkManager có thể dừng một Worker khi constraints không còn thỏa; CoroutineWorker cần phản ứng với cancellation.

Đừng khẳng định mọi system stop sẽ tính backoff y hệt `Result.retry()`. Các phiên bản WorkManager có tùy chọn riêng cho một số system interruptions; cần kiểm tra version nếu sử dụng.

### 8.2. Không dùng constraints để chữa lỗi phân quyền

Nếu server trả 403 do người dùng không có quyền trên account A, đổi network requirement không làm quyền hợp lệ. Lệnh phải được chuyển sang trạng thái cần xử lý theo chính sách, không retry mù.

## 9. Chọn retry theo nguyên nhân lỗi

| Lỗi | Tạm thời? | Hành động thường phù hợp |
|---|---|---|
| IOException, DNS, timeout | Có thể | Retry cùng request ID |
| HTTP 500/502/503 | Có thể | Retry có backoff |
| HTTP 429 | Có thể | Backoff, tôn trọng Retry-After nếu hợp đồng yêu cầu |
| HTTP 401 | Thiếu/xấu phiên | Thử refresh auth an toàn hoặc chờ đăng nhập |
| HTTP 403 | Thiếu quyền | Dừng, không gửi tiếp bằng token khác |
| HTTP 409/412 | Xung đột revision/If-Match | Chờ giải quyết conflict |
| HTTP 400/422 | Payload sai hợp đồng | Không retry mù |
| HTTP 404 | Tùy policy | Không tự coi là mạng tạm lỗi |
| Server ACK hợp lệ | Hoàn tất | Ghi ACK vào Room |
| Coroutine bị hủy | Không phải HTTP failure | Truyền CancellationException |

Một nguyên tắc: **chỉ retry không đổi ý định khi có khả năng điều kiện bên ngoài thay đổi và request đó vẫn hợp lệ**.

### 9.1. Không bắt mọi exception rồi trả retry

Sai:

~~~kotlin
override suspend fun doWork(): Result {
    return try {
        repository.syncEverything()
        Result.success()
    } catch (error: Throwable) {
        Result.retry()
    }
}
~~~

Cách này có thể nuốt CancellationException, retry dữ liệu không hợp lệ và che lỗi lập trình, tạo vòng công việc vô hạn.

Nên phân loại lỗi ở repository/processor, để Worker chuyển từng kết quả sang `Result` phù hợp.

## 10. CoroutineWorker và kết quả có kiểu rõ ràng

Model thử đồng bộ:

~~~kotlin
sealed interface SyncAttempt {
    object Completed : SyncAttempt
    object RetryableNetworkError : SyncAttempt
    object NeedsAuthentication : SyncAttempt
    object ConflictRecorded : SyncAttempt
    object PermanentProblemRecorded : SyncAttempt
}

interface SyncProcessor {
    suspend fun processAvailable(
        accountId: String
    ): SyncAttempt
}
~~~

Worker:

~~~kotlin
class SyncNotesWorker(
    appContext: Context,
    params: WorkerParameters,
    private val processor: SyncProcessor
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val accountId =
            inputData.getString("account_id")
                ?: return Result.failure()

        return try {
            when (processor.processAvailable(accountId)) {
                SyncAttempt.Completed ->
                    Result.success()

                SyncAttempt.RetryableNetworkError ->
                    Result.retry()

                SyncAttempt.NeedsAuthentication,
                SyncAttempt.ConflictRecorded,
                SyncAttempt.PermanentProblemRecorded ->
                    Result.success()
            }
        } catch (cancelled: CancellationException) {
            throw cancelled
        }
    }
}
~~~

**Lưu ý dùng mã:** `SyncProcessor` phải lưu các kết quả WAITING_AUTH/CONFLICT/FAILED_PERMANENT trong Room trước khi Worker trả Success. Cần import WorkManager, coroutine và kiểu Android tương ứng. Constructor có dependency `processor` cần WorkerFactory/DI phù hợp; WorkManager không tự tạo Worker ba tham số bằng default factory.

### 10.1. Vì sao trả Success khi còn conflict?

Nó kết thúc **lần xử lý tự động hiện tại** chứ không khẳng định dữ liệu đã đồng bộ. Một conflict cần người học/chính sách nghiệp vụ giải quyết, sau đó một lệnh mới có thể được enqueue.

Nếu app không có cơ chế kích hoạt lại sau khi account được xác thực, trả Success ở nhánh NeedsAuthentication có thể để lệnh nằm im mãi. Hãy gắn sự kiện đăng nhập lại với lịch WorkManager mới.

### 10.2. Batch nhiều command

Một Worker có thể ACK N42 rồi gặp timeout ở N43. Processor phải lưu ACK của N42 và giữ lệnh N43 trong Room; khi retry Worker, không tự tạo command mới cho N42.

Đừng biến mỗi WorkRequest thành nguồn sự thật “đã đồng bộ toàn account”, vì một work có thể chứa nhiều lệnh với trạng thái khác nhau.

## 11. runAttemptCount dùng thế nào?

Trong `CoroutineWorker`:

~~~kotlin
val attempts = runAttemptCount
~~~

Giá trị này mô tả những lần WorkManager chạy/thử của **WorkRequest**, với lần chạy đầu thường bắt đầu từ 0. Nó hữu ích để ghi metadata debug hoặc đưa ra chính sách ở phạm vi một work.

Nhưng không dùng runAttemptCount làm:

- `commandId` gửi lên server.
- Số lần gửi chính xác của từng note nếu một Worker xử lý nhiều note.
- Bằng chứng server đã nhận request.
- Thông tin tồn tại mãi khi WorkRequest mới được tạo.
- Nguồn sự thật của toàn bộ lịch sử outbox.

Nếu cần biết command C101 đã gửi bao nhiêu lần, nên lưu `attemptCount` và mốc lần thử vào **Room** theo command.

### 11.1. Retry budget không có nghĩa xóa dữ liệu

Nếu WorkRequest đã chạy nhiều lần mà lỗi vẫn tạm thời, có thể giảm nhịp tự thử hoặc yêu cầu người dùng kiểm tra, nhưng không xóa bản nháp cục bộ chỉ vì đạt một ngưỡng attempt. Bản nháp là dữ liệu người học, không phải cache có thể bỏ tùy tiện.

### 11.2. Không dùng runAttemptCount để tính một timestamp chắc chắn

WorkManager có thể bị hoãn do Doze, constraints hoặc bị hệ thống dừng. Từ runAttemptCount và công thức exponential backoff chỉ có thể suy khoảng delay theo chính sách, không xác định giờ bắt đầu request thực tế.

## 12. Retry-After và giới hạn của setBackoffCriteria

Server có thể trả HTTP 429 hoặc 503 kèm `Retry-After` — một thời điểm hoặc khoảng chờ mà client cần tôn trọng.

WorkManager `setBackoffCriteria()` là chính sách **chung** của WorkRequest, không tự động chuyển từng giá trị Retry-After từ response thành giờ chạy chính xác.

Một chiến lược an toàn:

1. Parse Retry-After theo hợp đồng HTTP.
2. Lưu `notBefore` của command vào Room.
3. Processor **không gửi** trước notBefore.
4. Scheduler phải tạo một cơ hội đánh thức **không sớm hơn mốc đó**, có reconciliation.
5. Hệ điều hành có thể chạy **muộn hơn**, điều này phải được chấp nhận.

Nếu WorkManager có backoff 30 giây nhưng server yêu cầu 10 phút, retry sau 30 giây có thể vi phạm policy server. Ngược lại, đặt notBefore 10 phút cũng **không** bảo đảm công việc chắc chắn chạy sau đúng 10 phút.

### 12.1. Đừng ngủ 10 phút trong Worker

Một đoạn `delay(600_000L)` để chờ Retry-After có thể làm Worker giữ tài nguyên và bị giới hạn thời gian. Hãy lưu deadline và điều phối một WorkRequest thích hợp; không giữ CoroutineWorker hoạt động chỉ như bộ đếm giờ.

### 12.2. Tránh lịch chờ không có ai đánh thức

Nếu processor nhìn thấy notBefore còn 10 phút, trả Success và không lên lịch gì khác, lệnh sẽ nằm im nếu không có sự kiện mới. Đây là lỗi **lost wakeup**. Cần thiết kế cơ chế scheduler hoặc kiểm tra định kỳ phù hợp để bảo đảm command được xét lại.

## 13. Unique work và tên theo tài khoản

Có thể dùng unique work để giảm số job trùng:

~~~kotlin
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf

fun requestNotesSync(
    manager: WorkManager,
    accountId: String
) {
    val request =
        OneTimeWorkRequestBuilder<SyncNotesWorker>()
            .setConstraints(
                Constraints.Builder()
                    .setRequiredNetworkType(
                        NetworkType.CONNECTED
                    )
                    .build()
            )
            .setBackoffCriteria(
                BackoffPolicy.EXPONENTIAL,
                30L,
                TimeUnit.SECONDS
            )
            .setInputData(
                workDataOf("account_id" to accountId)
            )
            .build()

    manager.enqueueUniqueWork(
        "sync-notes:" + accountId,
        ExistingWorkPolicy.KEEP,
        request
    )
}
~~~

`KEEP` giúp tránh tạo nhiều WorkRequests cùng tên khi người dùng lưu liên tục. Nhưng unique WorkRequest không đồng nghĩa duy nhất command và không bảo đảm mỗi command chỉ đến server một lần.

### 13.1. REPLACE có thể hủy Worker đang chạy

Dùng `ExistingWorkPolicy.REPLACE` mỗi lần bấm lưu có thể hủy work cũ trong lúc API đang xử lý. Nếu server đã nhận request nhưng client chưa ACK, một request khác có thể tiếp tục. Chỉ dùng policy thay thế khi đã hiểu ảnh hưởng đến outbox và idempotency.

### 13.2. KEEP có thể mất tín hiệu đánh thức

~~~text
Worker đang chạy và vừa kiểm tra queue rỗng.
UI commit command C102 vào Room.
UI gọi enqueueUniqueWork với KEEP.
WorkManager thấy work cũ còn chạy nên bỏ qua request mới.
Work cũ trả Success.
C102 vẫn nằm trong Room nhưng không có work mới.
~~~

Đây là race **lost wakeup**. Phải có reconciliation: khi app khởi động, khi đăng nhập lại, khi dữ liệu cần gửi thay đổi hoặc theo một tác vụ kiểm tra phù hợp, tìm lệnh còn nợ và lên lịch mới.

Chỉ thay KEEP bằng APPEND hoặc REPLACE cũng không tự giải quyết mọi cạnh tranh; mỗi policy có semantics riêng và có thể tạo chuỗi công việc quá dài nếu thao tác thường xuyên.

## 14. Room outbox là nguồn sự thật nghiệp vụ

Một outbox bền vững tách khỏi WorkManager:

~~~kotlin
@Entity(
    tableName = "sync_commands",
    indices = [
        Index(
            value = ["accountId", "commandId"],
            unique = true
        )
    ]
)
data class SyncCommandEntity(
    @PrimaryKey(autoGenerate = true)
    val queueId: Long = 0L,
    val accountId: String,
    val commandId: String,
    val noteId: String,
    val baseRevision: Long?,
    val localRevision: Long,
    val payloadJson: String,
    val state: String,
    val attemptCount: Int = 0,
    val lastErrorCode: String? = null
)
~~~

Trong đó `commandId` dùng để server nhận diện một ý định trên các lần retry, còn `queueId` chỉ là thứ tự cục bộ của SQLite. Không dùng `runAttemptCount` hoặc queueId làm khóa idempotency của server.

Một lần lưu ghi chú phải ghi **NoteEntity và SyncCommandEntity trong cùng transaction Room**. Nếu transaction rollback, không được báo đã lưu; nếu transaction commit nhưng ứng dụng chết trước khi enqueue WorkManager, reconciliation vẫn tìm thấy command.

### 14.1. Vì sao không đặt toàn bộ payload vào WorkManager Data?

WorkManager Data có giới hạn kích thước và chỉ phù hợp dữ liệu đầu vào nhỏ. Nội dung ghi chú, tệp đính kèm và access token cần được quản lý ở các tầng lưu trữ/phân quyền tương ứng, không truyền thành payload lớn trong Data.

Worker đọc command từ Room **tại lúc chạy**, xác minh phiên và gửi payload immutable của command. Điều này quan trọng khi work bị trì hoãn vài giờ: màn hình đã đóng nhưng command vẫn còn trên đĩa.

### 14.2. Đừng giữ token trong hàng đợi

Khi người dùng đổi tài khoản trong lúc backoff, token được lưu từ lúc enqueue có thể đã hết hạn hoặc thuộc phiên không còn được phép. Worker cần lấy credential hợp lệ của đúng account tại thời điểm gửi.

### 14.3. State của work khác state của command

WorkRequest có thể SUCCEEDED trong khi outbox còn CONFLICT, WAITING_AUTH hoặc WAITING_BASE. Ngược lại một WorkRequest có thể bị hủy sau khi một số command đã ACK, nên không được rollback trạng thái server đã xác nhận chỉ vì work không kết thúc thành công.

## 15. Backoff không thay thế idempotency

**Backoff** trả lời: *Khi nào nên thử lại để không gây tải quá mức?*

**Idempotency** trả lời: *Nếu cùng một command đến server hai lần, làm sao tránh tạo hai hiệu ứng?*

Ví dụ:

~~~text
1. Client tạo command C101 cho note A/N42, baseRevision=7.
2. Worker gửi C101; server commit thành revision 8.
3. ACK bị mất trên đường về điện thoại.
4. Worker nhận timeout, trả Result.retry().
5. WorkManager chờ theo backoff.
6. Worker gửi lại C101 với cùng payload và base.
7. Server trả kết quả idempotent, không commit lần hai.
~~~

Không sinh mã C102 chỉ để thử lại ý định C101. Server nên có **idempotency ledger** lưu khóa `(accountId,commandId)`, fingerprint request và kết quả commit. Khi commandId cũ được gửi lại với fingerprint giống, trả kết quả đã xử lý; nếu payload khác, từ chối theo hợp đồng.

### 15.1. At-least-once delivery và exactly-once effect

Trong mạng không đáng tin, client có thể gửi **cùng một yêu cầu nhiều lần** vì không biết server đã nhận chưa. Đây là tình huống delivery kiểu at-least-once. Để một nghiệp vụ chỉ được áp dụng một lần, backend cần deduplication/transaction phù hợp.

WorkManager unique work, retry count hay backoff delay **không tự bảo đảm exactly-once effect**. Chúng chỉ giúp quản lý thực thi phía thiết bị.

### 15.2. Ledger phải được giữ đủ lâu

Nếu client có thể offline nhiều ngày mà server xóa ledger sau một giờ, retry muộn có thể bị coi là lệnh mới. Thời hạn giữ idempotency record phải tương thích với vòng đời command và hợp đồng xử lý offline; có thể cần endpoint tra kết quả command.

### 15.3. Tại sao accountId vẫn quan trọng?

A/C101 và B/C101 không nhất thiết là cùng một lệnh nếu backend định nghĩa idempotency theo account. Nhưng mã account trong URL không phải bằng chứng quyền truy cập. Backend phải xác thực token và kiểm tra quyền trên account, note và command.

## 16. Backoff không giải quyết conflict phiên bản

Giả sử người học sửa note A/N42 dựa trên server revision 7, nhưng thiết bị khác đã lưu revision 8.

~~~http
PUT /v1/accounts/A/notes/N42 HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: C101
Content-Type: application/json

{
  "title": "Coroutine và Flow",
  "baseRevision": 7
}
~~~

Nếu server đã ở revision 8, nó phải từ chối tiền điều kiện thay vì âm thầm ghi đè. Với hợp đồng optimistic concurrency, có thể trả `409 Conflict`; nếu sử dụng HTTP `If-Match` thì `412 Precondition Failed` là phản hồi thường phù hợp khi điều kiện không thỏa.

### 16.1. Ví dụ If-Match

~~~http
PUT /v1/accounts/A/notes/N42 HTTP/1.1
If-Match: "etag-from-server"
Idempotency-Key: C101
Authorization: Bearer <access-token>
Content-Type: application/json

{"title":"Coroutine và Flow"}
~~~

ETag là token do server cấp, có thể opaque. Không tự ghép một revision số thành ETag nếu API chưa quy định.

### 16.2. Vì sao không retry conflict?

Nếu C101 có base 7 còn server ở 8, đợi 30 giây, 60 giây hay 5 phút không làm base 7 đúng trở lại. Worker nên ghi command `CONFLICT` trong Room và dừng auto retry của lệnh đó.

Khi người học hoặc quy tắc merge an toàn giải quyết, tạo **command mới** với ID và base phù hợp. Không sửa payload/base của C101 rồi retry dưới cùng commandId.

### 16.3. Lỗi HTTP 503 khác conflict

HTTP 503 có thể là lỗi tạm, nên backoff có thể giúp server phục hồi. HTTP 409/412 báo phải xử lý **ý nghĩa dữ liệu**, không phải chỉ đợi thêm. Phân loại lỗi trong repository/processor thay vì trả `Result.retry()` cho mọi status khác 2xx.

## 17. ACK cũ không được xác nhận bản sửa mới

Khi Worker gửi C101, người học vẫn có thể tiếp tục sửa note ngay trong Room:

~~~text
T0: A/N42 localRevision=12, pendingSync=true.
T1: C101 chụp snapshot của localRevision=12, đang gửi.
T2: Người học sửa thêm -> localRevision=13, pendingSync=true.
T3: Server ACK C101, trả serverRevision=8.
~~~

Một câu SQL sai:

~~~sql
UPDATE notes
SET pendingSync = 0
WHERE accountId = 'A' AND noteId = 'N42';
~~~

Nó đánh dấu localRevision 13 đã đồng bộ dù server chỉ ACK revision 12.

Đúng hơn, transaction xử lý ACK cần:

1. Kiểm tra accountId, noteId và commandId của ACK.
2. Đánh dấu **C101** là ACKED.
3. Cập nhật remoteRevision theo kết quả server.
4. Chỉ xóa pending nếu snapshot local hiện tại đã được ACK và không còn lệnh chưa giải quyết liên quan.
5. Nếu localRevision đã lớn hơn command.localRevision, vẫn giữ pending và xử lý lệnh sau.
6. Không ghi đè title/content localRevision 13 bằng payload cũ trong response của C101.

### 17.1. Backoff có thể kéo dài cửa sổ cạnh tranh

Nếu Worker chờ vài giờ vì hệ thống hoặc mạng, người học có thể sửa note nhiều lần. Vì vậy không lấy snapshot lúc Worker bắt đầu để kết luận trạng thái pending ở lúc ACK; đọc/kiểm tra Room **trong transaction tại thời điểm ACK**.

### 17.2. WorkRequest không phải bản ghi lệnh

Một Worker có thể xử lý nhiều command. Đừng dùng WorkInfo SUCCEEDED như điều kiện xóa pending của mọi note; hãy dùng ACK theo từng command và local revision.

## 18. Worker có thể bị stop khi chưa ACK

Một outbox worker thường:

~~~text
Room transaction:
  Chọn command PENDING và claim thành IN_FLIGHT.
Commit.

Ngoài transaction:
  Gửi API.

Room transaction:
  Ghi ACK, RETRY hoặc CONFLICT.
Commit.
~~~

Nếu Android dừng Worker giữa hai transaction, command có thể kẹt `IN_FLIGHT`. Hệ thống cần **lease/recovery** để một Worker mới reclaim khi thích hợp rồi retry **cùng commandId**.

### 18.1. Lease không chứng minh server chưa commit

Khi lease hết hạn, request cũ vẫn có thể đang xử lý trên server. Worker mới gửi lại cùng command có thể khiến hai request đồng thời đến server. Cần idempotency server; có thể dùng claim token/lease generation để chặn worker cũ ghi state sai sau khi worker mới đã reclaim.

### 18.2. CancellationException cần được truyền tiếp

~~~kotlin
override suspend fun doWork(): Result {
    return try {
        when (processor.processBatch()) {
            ProcessBatchResult.COMPLETE ->
                Result.success()

            ProcessBatchResult.RETRYABLE ->
                Result.retry()
        }
    } catch (cancelled: CancellationException) {
        throw cancelled
    }
}
~~~

Đây là snippet rút gọn; `ProcessBatchResult` cần được định nghĩa trong ứng dụng. Đừng nuốt CancellationException thành lỗi mạng.

### 18.3. Sau khi WorkManager đã stop, Result có thể bị bỏ qua

Tài liệu WorkManager giải thích kết quả trả về sau khi Worker đã bị stop có thể không được chấp nhận. Đừng xây tính đúng đắn dựa trên giả định “Worker đã kịp trả retry nên chắc chắn backoff sẽ chạy đúng cách”.

Sự thật nghiệp vụ nằm ở Room; khi chạy lại, Worker phải khôi phục trạng thái chưa ACK. Các bản WorkManager mới còn có API experimental liên quan backoff cho một số system interruptions, nhưng chỉ sử dụng khi version và semantics được xác nhận.

## 19. Đổi tài khoản trong khi đang chờ retry

Ví dụ giả định:

~~~text
14:00 A tạo C101 cho note A/N42.
14:01 Worker lỗi mạng, WorkManager xếp retry.
14:05 A đăng xuất; người học đăng nhập B.
14:10 Work của A được hệ thống cho chạy lại.
~~~

**14:10 là mốc minh họa, không phải lời hứa của WorkManager.** Trong lần chạy mới, Worker phải:

- Đọc accountId của command từ Room.
- Kiểm tra credential/quyền phù hợp với account A.
- Không lấy token B từ biến global chỉ vì B đang hoạt động trong UI.
- Nếu A không còn quyền, ghi `WAITING_AUTH` hoặc áp dụng chính sách lưu/xóa có kiểm soát.
- Không hiển thị note của A trong Compose của B.
- Để backend kiểm tra quyền trên tài nguyên.

### 19.1. Không lưu token trong WorkManager Data

Token có thể hết hạn hoặc bị thu hồi trong lúc chờ. WorkManager Data chỉ nên mang khóa nhỏ và không lưu access token hay nội dung ghi chú riêng tư trong tags hoặc tên work.

### 19.2. Khi quyền bị thu hồi, backoff không giúp

HTTP 403 không biến thành thành công sau vài giờ nếu principal vẫn không được phép. Giữ command và thông báo cần xử lý theo policy; không retry với token tài khoản khác.

## 20. WorkInfo để giám sát, không làm ETA

WorkManager cung cấp `WorkInfo` với các trạng thái:

| State | Ý nghĩa |
|---|---|
| `ENQUEUED` | Đang chờ đến lượt và đủ điều kiện |
| `RUNNING` | Worker đang chạy |
| `SUCCEEDED` | One-time work hoàn tất |
| `FAILED` | One-time work thất bại kết thúc |
| `CANCELLED` | Work bị hủy |
| `BLOCKED` | Đang chờ prerequisite trong chuỗi work |

Có thể quan sát unique work qua API Flow ở phiên bản hỗ trợ:

~~~kotlin
val infos: Flow<List<WorkInfo>> =
    workManager.getWorkInfosForUniqueWorkFlow(
        "sync-notes:" + accountId
    )
~~~

API quan sát có thể khác theo version WorkManager; hãy dùng method phù hợp dependency trong dự án. Không đưa WorkManager instance vào UiState; ViewModel có thể kết hợp metadata phục vụ hiển thị.

### 20.1. ENQUEUED không phải RUNNING

Một WorkRequest vừa trả retry thường quay lại trạng thái chờ, không có nghĩa HTTP request đang chạy. Nếu UI chỉ thấy ENQUEUED rồi hiển thị “Đang tải lên...”, nó có thể sai suốt thời gian thiết bị offline.

### 20.2. SUCCEEDED không nhất thiết “tất cả đã đồng bộ”

Một Worker có thể kết thúc Success khi không còn command **có thể thực hiện ngay**, dù Room có lệnh CONFLICT hoặc WAITING_AUTH. Để báo “Đã đồng bộ”, hãy kiểm tra trạng thái outbox và ACK thực tế.

### 20.3. Next schedule time chỉ là dự kiến

Một số API có thể cung cấp metadata lịch chạy tiếp theo. Kể cả có thể đọc được, thông tin đó vẫn là lịch dự kiến, phụ thuộc constraints và hệ điều hành; không biến nó thành đồng hồ hứa chắc giờ hoàn tất.

## 21. Compose hiển thị trạng thái có căn cứ

Trạng thái trình bày có thể lấy từ Room Flow:

~~~kotlin
data class SyncSummaryUiState(
    val pendingCount: Int = 0,
    val inFlightCount: Int = 0,
    val conflictCount: Int = 0,
    val waitingAuthCount: Int = 0
)

interface SyncQueueRepository {
    fun observeSummary(
        accountId: String
    ): Flow<SyncSummaryUiState>
}
~~~

ViewModel chuyển Flow sang StateFlow; Compose thu thập theo lifecycle:

~~~kotlin
@Composable
fun SyncStatusRoute(
    viewModel: SyncStatusViewModel
) {
    val state by viewModel.summary
        .collectAsStateWithLifecycle()

    SyncStatusPanel(state)
}
~~~

Ví dụ Composable trình bày:

~~~kotlin
@Composable
fun SyncStatusPanel(
    state: SyncSummaryUiState
) {
    val message = when {
        state.conflictCount > 0 ->
            "Có thay đổi cần xử lý xung đột"

        state.waitingAuthCount > 0 ->
            "Đăng nhập lại để đồng bộ"

        state.inFlightCount > 0 ->
            "Đang đồng bộ"

        state.pendingCount > 0 ->
            "Đã lưu trên thiết bị, chờ đồng bộ"

        else ->
            "Không có thay đổi đang chờ"
    }

    Text(message)
}
~~~

`SyncStatusViewModel` cần được định nghĩa và cung cấp đúng lifecycle/DI. Chuyển chuỗi sang string resources trong ứng dụng thật và dùng plural resources nếu hiện số lượng.

### 21.1. Không khóa màn hình chỉ vì lỗi mạng

Người học vẫn có thể đọc hoặc tiếp tục sửa note đã lưu trong Room. WorkManager retry ở nền; UI chỉ thể hiện trạng thái đồng bộ, không xóa nội dung cục bộ để hiện full-screen spinner.

### 21.2. Thông điệp đúng khác ETA

Đúng: “Đã lưu trên thiết bị. Sẽ thử lại khi điều kiện cho phép.”

Không đúng: “Sẽ đồng bộ xong đúng sau 30 giây.”

## 22. Không dùng backoff làm bảo đảm deadline

Giả sử một bài tập phải nộp lên máy chủ trước **17:00**. Một WorkRequest với backoff 30 giây không thể bảo đảm hoàn tất đúng hạn:

- Điện thoại có thể offline đến sau 17:00.
- Hệ thống có thể trì hoãn work do pin/Doze.
- Server có thể trả lỗi hoặc từ chối request.
- Token có thể hết hạn.
- Work có thể bị dừng trước khi ACK.

Nếu cần kết quả có giá trị pháp lý hoặc chấm điểm theo hạn, backend phải định nghĩa **khi nào được coi là nộp thành công**. Có thể cần một luồng foreground trực tiếp khi người dùng chủ động nộp, cùng xác nhận từ server.

### 22.1. Các timestamp có thể đo

~~~text
command.createdAt
work.enqueuedAt
attempt.startedAt
attempt.finishedAt
command.ackedAt
~~~

Chúng giúp phân biệt độ trễ lập lịch với độ trễ mạng và server. Không lấy tổng các khoảng backoff lý tưởng làm thời điểm ACK chắc chắn.

### 22.2. Nếu sản phẩm cho phép ghi nhận lúc thao tác offline

Đó phải là một quy tắc server rõ ràng về tin cậy timestamp của client, chống gian lận và đồng hồ sai. WorkManager không tự xác nhận một lệnh được gửi đúng hạn chỉ vì nó được enqueue trước hạn.

## 23. Debug WorkManager và quan sát thời gian thật

Một chính sách backoff tốt nên được kiểm tra **trên thiết bị Android**, không chỉ trong unit test có fake clock.

Quy trình QA mẫu:

1. Cài ứng dụng với Room có ghi chú chưa đồng bộ.
2. Dùng fake API hoặc môi trường kiểm thử có thể trả timeout/503 có kiểm soát.
3. Enqueue WorkRequest với CONNECTED và backoff 30 giây.
4. Cho lần gửi đầu gặp lỗi mạng, khiến Worker trả retry.
5. Quan sát WorkInfo, số lần thử và trạng thái command trong Room.
6. Đưa ứng dụng về nền, thử đổi Wi-Fi/mạng di động.
7. Thử trạng thái pin thấp hoặc Doze bằng công cụ kiểm thử phù hợp.
8. Xác minh work không tạo request storm, kể cả khi lịch thực thi lệch.
9. Cho server phục hồi; xác nhận command được ACK đúng ID và revision.
10. Đảm bảo UI không hứa một timestamp chắc chắn.

### 23.1. Android Studio và công cụ theo dõi background work

Android Studio có các công cụ xem công việc nền tùy version IDE, WorkManager và khả năng thiết bị. Khi ghi telemetry, nên sử dụng WorkRequest ID, trạng thái, loại lỗi đã redacted, thời lượng và attempt count phù hợp.

Không log access token, tiêu đề hoặc nội dung ghi chú riêng tư chỉ để theo dõi backoff.

### 23.2. Emulator không đại diện cho mọi thiết bị

Các nhà sản xuất và bản Android có chính sách quản lý pin khác nhau. Một Worker thường chạy gần 30 giây sau retry trên emulator không có nghĩa Android bảo đảm điều đó trên mọi máy. Hãy tập trung vào **dữ liệu không mất**, **retry không quá dày** và **cuối cùng có thể tiếp tục khi điều kiện hợp lệ**, thay vì mốc giây tuyệt đối.

## 24. Kiểm thử với WorkManager Testing

Thư viện `androidx.work:work-testing` cung cấp công cụ tạo môi trường WorkManager cho test, trong đó có `WorkManagerTestInitHelper` và `TestDriver`.

Ví dụ giả lập constraint mạng đã thỏa trong test:

~~~kotlin
val workManager = WorkManager.getInstance(context)

val driver = requireNotNull(
    WorkManagerTestInitHelper.getTestDriver(context)
)

val request =
    OneTimeWorkRequestBuilder<SyncNotesWorker>()
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(
                    NetworkType.CONNECTED
                )
                .build()
        )
        .build()

workManager.enqueue(request).result.get()
driver.setAllConstraintsMet(request.id)
~~~

Đoạn code này là **khung minh họa**, cần cấu hình WorkManager test instance, WorkerFactory, dependency injection và import thích hợp; không sử dụng nguyên setup production một cách tùy ý trong unit test.

### 24.1. Fake constraints không mô phỏng toàn bộ JobScheduler

`TestDriver.setAllConstraintsMet` cho phép kiểm thử logic WorkManager khi giả định constraints thỏa. Nó không mô phỏng mọi hành vi Doze, hạn ngạch, pin và bộ lập lịch của hệ điều hành trên các thiết bị thực.

Vì vậy nên tách ba tầng:

| Tầng | Mục tiêu | Không nên khẳng định |
|---|---|---|
| Unit test | Phân loại lỗi, quyết định retry, tính trạng thái outbox | Android sẽ chạy đúng giờ |
| Integration test | Worker, WorkManager test scheduler, Room và fake server | Mọi thiết bị có cùng lịch |
| Device test | Hành vi khi app nền, mất mạng, Doze, pin | Mốc thời gian giống mọi nhà sản xuất |

### 24.2. Tránh Thread.sleep(30000) trong unit test

Một unit test chờ đúng 30 giây vừa chậm vừa dễ flaky. Hãy kiểm tra chính sách, kết quả Retry và trạng thái command bằng công cụ test phù hợp. Nếu cần đo thời gian thật ở device test, dùng tolerance và phân tích thống kê, không coi vài giây sai khác là lỗi WorkManager.

### 24.3. Test retry không được mất dữ liệu

Khi fake server ném IOException:

- Command vẫn nằm trong Room với commandId cũ.
- UI vẫn xem được ghi chú cục bộ.
- WorkManager có thể retry.
- Khi server thành công, chỉ command được ACK mới thay trạng thái.
- Những bản sửa local revision mới hơn không bị báo nhầm đã đồng bộ.

## 25. Unit test classifier lỗi

Một hàm thuần làm rõ quyết định trước khi mapping sang WorkManager Result:

~~~kotlin
enum class SyncFailureKind {
    NETWORK,
    TEMPORARY_SERVER,
    UNAUTHENTICATED,
    FORBIDDEN,
    REVISION_CONFLICT,
    INVALID_PAYLOAD
}

enum class SyncDecision {
    RETRY_WITH_BACKOFF,
    WAIT_FOR_AUTH,
    RESOLVE_CONFLICT,
    STOP_AUTOMATIC_RETRY
}

fun decideSync(
    failure: SyncFailureKind
): SyncDecision = when (failure) {
    SyncFailureKind.NETWORK,
    SyncFailureKind.TEMPORARY_SERVER ->
        SyncDecision.RETRY_WITH_BACKOFF

    SyncFailureKind.UNAUTHENTICATED ->
        SyncDecision.WAIT_FOR_AUTH

    SyncFailureKind.REVISION_CONFLICT ->
        SyncDecision.RESOLVE_CONFLICT

    SyncFailureKind.FORBIDDEN,
    SyncFailureKind.INVALID_PAYLOAD ->
        SyncDecision.STOP_AUTOMATIC_RETRY
}
~~~

Ví dụ JUnit:

~~~kotlin
@Test
fun timeoutAllowsBackoffRetry() {
    assertEquals(
        SyncDecision.RETRY_WITH_BACKOFF,
        decideSync(SyncFailureKind.NETWORK)
    )
}

@Test
fun revisionConflictRequiresResolution() {
    assertEquals(
        SyncDecision.RESOLVE_CONFLICT,
        decideSync(SyncFailureKind.REVISION_CONFLICT)
    )
}

@Test
fun forbiddenIsNotAConnectivityProblem() {
    assertEquals(
        SyncDecision.STOP_AUTOMATIC_RETRY,
        decideSync(SyncFailureKind.FORBIDDEN)
    )
}
~~~

Đây là test logic ứng dụng, không yêu cầu start Worker. Khi triển khai thực tế, cần mở rộng cho 429, Retry-After, refresh token, lỗi payload có thể sửa và các trạng thái nghiệp vụ riêng.

## 26. Ma trận kiểm thử backoff và đồng bộ an toàn

| Kịch bản | Dữ liệu hoặc thao tác | Kỳ vọng |
|---|---|---|
| Retry lần đầu | Worker trả retry | Chuyển về chờ, không gọi API trong vòng lặp vô hạn |
| LINEAR | Delay ban đầu 30 giây | Khoảng chờ theo chính sách tăng tuyến tính |
| EXPONENTIAL | Delay ban đầu 30 giây | Khoảng chờ tăng lũy thừa, có giới hạn |
| Delay thấp hơn MIN | Cấu hình quá nhỏ | Thư viện giới hạn delay hợp lệ |
| Thiết bị offline | Constraint CONNECTED chưa thỏa | Chưa gửi, note vẫn có trong Room |
| Mạng quay lại | Constraints đủ | Có thể chạy khi hệ thống cấp lịch; không đòi đúng giây |
| Doze/tiết kiệm pin | App nền | Không có SLA chính xác |
| HTTP 503 | Server tạm lỗi | Retry/backoff theo policy |
| HTTP 429 | Server yêu cầu chờ | Không gửi trái Retry-After |
| HTTP 401 | Token hết hạn | Chờ hoặc refresh auth hợp lệ, không lấy token account khác |
| HTTP 403 | Thiếu quyền | Không retry vô hạn |
| HTTP 409/412 | Base revision không khớp | CONFLICT, giữ nội dung local |
| Timeout sau commit | Server đã áp dụng C101 | Retry C101; chỉ một hiệu ứng ở server |
| Trùng ID khác payload | Client gửi cùng C101 nhưng payload đổi | Server từ chối vi phạm idempotency |
| ACK cũ | Người dùng đã sửa localRevision mới | Pending của bản mới vẫn true |
| Worker stop | IN_FLIGHT chưa ACK | Lease/recovery xử lý được |
| App crash sau commit | Chưa enqueue work | Reconciliation tìm lại command |
| Unique KEEP race | Lệnh mới đến khi Worker sắp kết thúc | Không bị mất tín hiệu vĩnh viễn |
| WorkRequest mới | Command C101 vẫn tồn tại | Retry count ở Room không bị mất |
| Đổi tài khoản | A đang chờ, B đăng nhập | Không dùng token B gửi A |
| Periodic work | Chu kỳ 15 phút hoặc dài hơn | Không giả định chạy đúng đồng hồ |
| Process recreation | Activity và VM được tạo lại | StateFlow vẫn đọc trạng thái Room |

### 26.1. Kiểm thử kết quả, không chỉ lịch

Những điều quan trọng là:

- Có hoặc không gửi lại đúng lý do.
- Giữ commandId qua retry.
- Không tạo hiệu ứng server lặp.
- Giữ bản nháp cục bộ.
- Tự tiếp tục sau crash/stop theo chính sách.
- Không dùng credential sai account.
- Không hứa thời điểm hệ thống không bảo đảm.

### 26.2. Tách các ca độc lập

“Server đã commit nhưng ACK bị mất”, “server trả conflict” và “token bị thu hồi” là những **kịch bản độc lập**. Không cần cộng dồn như thể xảy ra tuần tự trong mọi lần chạy Worker.

## 27. Bài thực hành: WorkManager với exponential backoff

**Bối cảnh giả định:** ứng dụng học tập Android xây bằng Kotlin và Jetpack Compose. Người học lưu ghi chú ở Room, ViewModel/StateFlow hiển thị trạng thái và WorkManager gửi outbox lên backend. Server hỗ trợ idempotency theo `(accountId,commandId)` và optimistic concurrency bằng `baseRevision`.

### Dữ liệu bài tập

| Trường | Giá trị |
|---|---|
| Account | A |
| Note ID | N42 |
| Command ID | C101 |
| Base revision | 7 |
| Tiêu đề muốn lưu | Coroutine và Flow |
| Backoff policy | EXPONENTIAL |
| Initial backoff delay | 30 giây |
| Network constraint | CONNECTED |

Ba ca **độc lập**:

**Ca A — lỗi mạng tạm thời:** Worker gặp IOException ba lần liên tiếp, sau đó server trả ACK hợp lệ.

**Ca B — mất ACK:** server đã commit C101 thành revision 8 nhưng response bị mất.

**Ca C — conflict:** server đã trở thành revision 8 do thiết bị khác cập nhật *trước khi* nhận C101 base 7.

### Phần A — WorkRequest và Worker

1. Tạo OneTimeWorkRequestBuilder với CONNECTED và EXPONENTIAL/30 giây.
2. Viết CoroutineWorker phân biệt lỗi mạng tạm, thiếu xác thực, conflict và ACK.
3. Giải thích vì sao không catch mọi Throwable rồi trả retry.
4. WorkManager có bảo đảm bắt đầu lại sau đúng 30 giây không? Vì sao?
5. Phân biệt runAttemptCount với command attemptCount được lưu trong Room.

### Phần B — Tính toán backoff

1. Tính ba khoảng chờ lý tưởng sau các lần trả retry.
2. Nếu thiết bị offline thêm 40 phút, giải thích vì sao thời điểm thực thi có thể chậm hơn bảng tính.
3. Nếu server yêu cầu Retry-After 10 phút, bạn bổ sung policy nào?
4. Đề xuất thông điệp UI trong khi đang chờ retry mà không tạo kỳ vọng sai.
5. Nếu Android dừng Worker vì mất constraints, phải bảo vệ trạng thái nào?

### Phần C — Đồng bộ an toàn

1. Ghi NoteEntity và SyncCommandEntity trong một transaction.
2. Khi ACK bị mất sau commit, dùng commandId nào để retry?
3. Nếu server từ chối baseRevision 7 với revision hiện tại 8, nên làm gì?
4. ACK của localRevision cũ có được xóa pending của bản local mới không?
5. Cần cơ chế nào để khôi phục outbox khi app chết trước khi schedule work?
6. Khi A đăng xuất và B đăng nhập, Worker cũ của A phải xử lý token thế nào?

### Phần D — Kiểm thử

1. Unit test IOException → RETRY_WITH_BACKOFF.
2. Unit test revision conflict → RESOLVE_CONFLICT.
3. Integration test Room giữ command khi WorkManager retry.
4. Test server dedupe sau mất ACK.
5. Test CONNECTED chưa thỏa không làm mất ghi chú local.
6. Test worker stop/reclaim command.
7. Test token account B không được dùng cho command A.
8. Test UI không hiển thị một timestamp hoàn tất chắc chắn.

### Gợi ý tự đối chiếu

~~~kotlin
val work =
    OneTimeWorkRequestBuilder<SyncNotesWorker>()
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(
                    NetworkType.CONNECTED
                )
                .build()
        )
        .setBackoffCriteria(
            BackoffPolicy.EXPONENTIAL,
            30L,
            TimeUnit.SECONDS
        )
        .build()
~~~

Khoảng chờ **lý tưởng**:

~~~text
Retry 1: 30 giây
Retry 2: 60 giây
Retry 3: 120 giây

Không phải timestamp thực thi được bảo đảm.
~~~

Tự đối chiếu ba ca:

| Ca | Hành vi đúng |
|---|---|
| A | Giữ C101, retry theo backoff và chỉ ACK khi server xác nhận |
| B | Retry cùng C101; server trả kết quả idempotent, không commit lần hai |
| C | Lưu CONFLICT, không retry mù cùng base 7, giải quyết trước khi tạo lệnh mới |

**Tiêu chí đánh giá:** bài làm phải cho thấy hiểu cả **lịch retry không chính xác** lẫn **tính đúng đắn dữ liệu khi gửi lặp**, không chỉ chạy được setBackoffCriteria.

## 28. Checklist triển khai

- [ ] Có cấu hình LINEAR hoặc EXPONENTIAL phù hợp.
- [ ] Biết mặc định EXPONENTIAL/30 giây, giới hạn MIN/MAX.
- [ ] Không coi backoff delay là thời điểm WorkManager chắc chắn chạy.
- [ ] Không coi Result.retry là đảm bảo server sẽ ACK.
- [ ] Retry chỉ cho các lỗi có khả năng tự khắc phục.
- [ ] Không nuốt CancellationException.
- [ ] Không giữ CoroutineWorker bằng delay dài để thay đồng hồ hẹn giờ.
- [ ] Phân biệt initial delay, backoff và periodic interval.
- [ ] Hiểu PeriodicWorkRequest không chạy đúng chu kỳ phút cố định.
- [ ] Có constraints mạng nhưng không coi CONNECTED là server sẵn sàng.
- [ ] Tôn trọng Retry-After nếu hợp đồng backend yêu cầu.
- [ ] Có idempotency cho command sau timeout/mất ACK.
- [ ] Có revision hoặc ETag để phát hiện xung đột.
- [ ] Không retry mù 401/403, 409/412 hoặc payload không hợp lệ.
- [ ] Room lưu note và outbox command bền vững.
- [ ] WorkManager chỉ giữ khóa nhỏ, không giữ payload nhạy cảm.
- [ ] Có reconciliation khi app chết giữa commit và enqueue.
- [ ] Có xử lý lost wakeup khi dùng unique work KEEP.
- [ ] Có recovery cho command IN_FLIGHT khi Worker bị stop.
- [ ] ACK không xóa pending của localRevision mới hơn.
- [ ] Command A không dùng token B sau đổi tài khoản.
- [ ] UI đọc trạng thái nghiệp vụ từ Room, không dựa hoàn toàn vào WorkInfo.
- [ ] UI nói “Đã lưu trên thiết bị, chờ đồng bộ” thay vì hứa giờ hoàn tất.
- [ ] Unit/integration/device tests bao phủ lỗi mạng, Doze, constraints và retry.
- [ ] Telemetry không làm lộ nội dung ghi chú hoặc access token.

## 29. Tài liệu tham khảo

- [Android Developers — Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work): cấu hình retry/backoff, initial delay và constraints.
- [Android Developers — WorkRequest.Builder](https://developer.android.com/reference/androidx/work/WorkRequest.Builder): setBackoffCriteria và clamp MIN/MAX.
- [Android Developers — WorkRequest](https://developer.android.com/reference/androidx/work/WorkRequest): hằng số delay mặc định, tối thiểu và tối đa.
- [Android Developers — BackoffPolicy](https://developer.android.com/reference/androidx/work/BackoffPolicy): LINEAR và EXPONENTIAL.
- [Android Developers — PeriodicWorkRequest](https://developer.android.com/reference/androidx/work/PeriodicWorkRequest): chu kỳ tối thiểu và thời gian chạy không chính xác.
- [Android Developers — Manage work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work): WorkInfo, cancellation và worker stop.
- [Android Developers — WorkManager integration testing](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/integration-testing): TestDriver và WorkManagerTestInitHelper.
- [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền bền vững.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): nguồn sự thật cục bộ và đồng bộ.
- [Android Developers — Room transactions](https://developer.android.com/training/data-storage/room/transactions): lưu ghi chú và command nguyên tử.
- [HTTP Semantics — RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html): Retry-After, HTTP status codes và If-Match.
- [Kotlin — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html): hủy coroutine đúng cách.

**Ghi nhớ:** WorkManager backoff giúp **giãn nhịp thử lại**, không bảo đảm Worker được thực thi tại một thời điểm chính xác. Chọn LINEAR hoặc EXPONENTIAL phù hợp, trả `Result.retry()` cho lỗi tạm thời và tôn trọng constraints, Doze cũng như giới hạn hệ thống. Giữ ghi chú và outbox trong **Room**, sử dụng commandId ổn định, revision và ACK server để bảo vệ tính đúng đắn dữ liệu. Compose nên nói **“Đã lưu trên thiết bị; sẽ tự thử lại khi điều kiện cho phép”**, không hứa “30 giây nữa chắc chắn đồng bộ xong”.


