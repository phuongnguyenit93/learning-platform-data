# Kiểm thử giới hạn nền, tiết kiệm pin và thiết bị khóa

## 1. Khi người dùng khóa màn hình, công việc nào thực sự còn tiếp tục?

Một kỹ thuật viên dùng ứng dụng di động **Sổ tay hiện trường** để ghi chú khi mất mạng, chụp ảnh minh chứng và gửi báo cáo lên máy chủ. Khi nhấn **Đồng bộ**, người dùng có thể chuyển sang ứng dụng khác, khóa điện thoại hoặc đi vào vùng sóng yếu. Nếu lập trình viên chỉ chạy một coroutine gắn với màn hình, tác vụ có thể bị hủy khi màn biến mất. Nếu chuyển mọi công việc sang một vòng lặp nền chạy liên tục, thiết bị có thể hao pin, bị hệ điều hành giới hạn hoặc vi phạm kỳ vọng riêng tư. Còn một tác vụ đã được hệ thống chấp nhận lên lịch cũng **không có nghĩa nó sẽ thực thi ngay và hoàn thành đúng thời hạn**.

Bài học này thuộc chương **Tác vụ nền** trong module **MOBILE_APPLICATION_DEVELOPMENT** — học thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, hiểu vòng đời, quyền truy cập, lưu trữ ngoại tuyến và background work, đồng thời đánh giá khả năng đa nền tảng. Trọng tâm của bài là **kiểm thử điều kiện nền thật**, đặc biệt **Doze/App Standby/Battery Saver trên Android**, **BGTaskScheduler/Low Power Mode trên iOS**, và tác động của **thiết bị khóa, hạn chế mạng, quyền, bộ nhớ, pin và vòng đời tiến trình**. Không có ghi chú bổ sung hay bộ dữ kiện thực hành riêng được giao; các mã và số liệu dưới đây là ví dụ đào tạo.

### 1.1. Mục tiêu học tập

Kết thúc bài, người học cần:

1. Phân biệt **foreground, background, idle, suspended, process terminated, user force-stop/force-quit, device locked** — những trạng thái này **không đồng nghĩa**.
2. Chọn đúng cơ chế cho **UI-scoped task, deferrable persistent work, user-visible long-running work, media playback, location session, background transfer và server-driven wake-up**.
3. Hiểu Android **WorkManager**, JobScheduler, periodic/expedited work, constraints, retry, Doze, App Standby Buckets, Battery Saver, foreground-service restrictions và biến động theo OS/target SDK.
4. Hiểu iOS/iPadOS **BGAppRefreshTask**, **BGProcessingTask**, background URLSession, background modes, Low Power Mode, device lock/file protection, notification wake-up và vai trò của OS scheduling.
5. Thiết kế **đầu ra công việc bền vững**, idempotency, resume/recovery, đúng quyền tài khoản và không mất dữ liệu khi app bị dừng.
6. Thực hiện test thiết bị thực, giả lập trạng thái với công cụ phát triển phù hợp và **không nhầm test hook cưỡng bức chạy với hành vi scheduler thực tế**.
7. Lập ma trận theo trạng thái, kết nối, pin, permission, storage, lock, process và OS version, xác định **pass/fail dựa trên bất biến** thay vì mốc giờ thiếu cơ sở.
8. Ghi telemetry an toàn, quan sát độ trễ và lỗi mà không thu thập nội dung báo cáo hoặc thông tin nhạy cảm.

### 1.2. Ba tác vụ minh họa

| Tác vụ | Hành động người dùng | Yêu cầu thật | Điều không nên hứa |
|---|---|---|---|
| **SYNC-101** | “Đồng bộ báo cáo” khi có mạng. | Báo cáo đã lưu offline không mất, gửi lại an toàn khi điều kiện cho phép. | Luôn hoàn thành trong vòng 10 giây sau khi khóa máy. |
| **CLEAN-201** | Hệ thống dọn file tạm đã hết hạn. | Không lộ file tạm quá TTL trong UI, dọn vật lý khi OS cho chạy. | Cron chính xác từng phút trên mọi điện thoại. |
| **MEDIA-301** | Người dùng chủ động tải video để xem offline. | Có trạng thái tải bền vững, hỗ trợ resume/validate theo nền tảng. | Cứ khóa màn là chắc chắn tải xong ngay, bất kể Wi-Fi, pin và force-quit. |

Ví dụ sẽ có hai tài khoản thử **A** và **B**, một báo cáo `REPORT-101`, một outbox record `OP-101` và server thử có hỗ trợ idempotency. Các mã chỉ dùng trong tài liệu; không có dữ liệu người dùng thật.

## 2. “Nền” là một phổ trạng thái, không phải một cờ Boolean

### 2.1. Những chuyển trạng thái thường gặp

~~~mermaid
flowchart TD
    FG[App visible / foreground] --> BG[App không foreground]
    BG --> PAUSE[OS có thể giới hạn hoặc suspend]
    BG --> RUN[Background operation được phép chạy]
    RUN --> PAUSE
    PAUSE --> RESTART[OS có thể kích hoạt lại khi đủ điều kiện]
    BG --> KILL[Process bị OS kết thúc]
    PAUSE --> KILL
    FG --> USERSTOP[User chủ động force-stop / force-quit]
    BG --> USERSTOP
    LOCK[Khóa thiết bị] -. ảnh hưởng state, file và mạng .-> BG
    LOCK -. không đồng nghĩa .-> KILL
    RESTART --> RECOVER[Khôi phục từ persistent repository]
    KILL --> RECOVER
~~~

Sơ đồ là mô hình tư duy, **không phải máy trạng thái OS nguyên xi**. Ví dụ, thiết bị có thể khóa khi ứng dụng có audio background session hoặc đang thực hiện tác vụ được phép; khóa màn hình **không tự động làm process chết**. Tương tự, app ở background không có nghĩa mọi network request bị cấm ngay lập tức, nhưng OS có quyền trì hoãn, hạn chế hoặc kết thúc.

### 2.2. Bảng phân biệt

| Trạng thái | Android — quan sát | iOS/iPadOS — quan sát | Lỗi thiết kế dễ gặp |
|---|---|---|---|
| UI đang hoạt động | Activity/destination visible/resumed. | Scene `active`. | Gắn đồng bộ dữ liệu quan trọng chỉ vào UI lifecycle. |
| App rời foreground | Activity stopped; process có thể vẫn sống. | Scene `inactive`/`background`, app có thể được chạy ngắn hoặc suspended. | Hứa mọi coroutine/task còn chạy như khi foreground. |
| Thiết bị khóa | Keyguard/screen off, app có thể nền, storage có thể chịu Direct Boot constraints. | Screen lock; Data Protection có thể chặn đọc file/key. | Không thử khả năng đọc credentials/files khi locked. |
| Power saving | Battery Saver/Doze/App Standby ảnh hưởng job/network. | Low Power Mode/OS scheduling ảnh hưởng background activity. | Coi điều kiện đang sạc/Wi-Fi là chắc chạy ngay. |
| OS kill process | Process RAM mất; persisted WorkManager/job state có thể được khôi phục tùy cơ chế. | App có thể được relaunch cho một số event/task được hỗ trợ, không đảm bảo. | Dùng ViewModel/in-memory queue làm nguồn thật. |
| User force-stop/force-quit | Android force-stop có semantics đặc biệt, jobs/alarms thường không chạy như bình thường cho đến khi app được kích hoạt lại. | User swipe away app có thể ngăn auto-relaunch background theo điều kiện. | Test OS kill rồi kết luận force-stop cũng giống vậy. |

### 2.3. Lifecycle của UI khác lifecycle của công việc

Một `ViewModel`/`lifecycleScope` có thể hoạt động tốt cho việc **lấy metadata khi màn đang hiện**. Nhưng khi người dùng đã bấm **Gửi báo cáo**, sản phẩm có thể cần bảo đảm **ý định gửi được lưu bền** và được thử lại nếu UI biến mất. Khi đó một persistent outbox + scheduler có owner ở repository thích hợp hơn giữ một coroutine duy nhất trong destination.

Một **foreground service** không có nghĩa “luôn sống”; nó yêu cầu loại công việc đúng, giới hạn, quyền/notification phù hợp và vẫn có thể bị OS dừng. Một **background task** không bảo đảm “chạy ngay”; OS quyết định thời điểm trong nhiều trường hợp.

## 3. Chọn cơ chế bằng yêu cầu thực tế, không chọn theo tên API

| Yêu cầu | Android gợi ý | iOS/iPadOS gợi ý | Ràng buộc phải kiểm chứng |
|---|---|---|---|
| Fetch ngắn chỉ để cập nhật màn | Coroutine + lifecycle-aware scope. | Swift `Task` gắn view/coordinator, cancel khi không còn cần. | Không hứa tiếp tục khi user rời màn. |
| Sync bền, có thể trì hoãn | WorkManager + local outbox. | Repository/outbox + BGTaskScheduler theo điều kiện, chủ động sync khi foreground. | Không có deadline cứng được bảo đảm. |
| Đồng bộ định kỳ | Periodic WorkManager với interval/flex hợp lệ. | BGAppRefreshTask theo heuristic OS và request phù hợp. | Không phải cron/heartbeat chính xác. |
| Dọn DB/file tạm | WorkManager housekeeping. | BGProcessingTask/cơ hội app chạy và server retention. | TTL phải enforce ở query trước cleanup. |
| Tải file lớn user chủ động | Media3 download/WorkManager/long transfer tùy loại. | Background URLSession cho file transfer, AVAssetDownloadURLSession cho HLS. | Không đồng nghĩa chạy liên tục khi force-stop. |
| Nghe audio khi khóa máy | MediaSessionService/FGS media playback khi hợp lệ. | AVAudioSession playback + Background Modes và điều khiển phù hợp. | Không dùng scheduler định kỳ giả làm media session. |
| Theo dõi hành trình trong nền | Foreground service type location/quyền theo OS và use case. | Core Location + background modes/authorization đúng. | Chỉ khi user intent & quyền hợp lệ; privacy/pin. |
| Thực thi đúng một thời điểm tuyệt đối | Đánh giá AlarmManager/exact alarm policy nếu use case thực sự đủ điều kiện. | Local notification hoặc server-side scheduling tùy nhu cầu, không lấy BGTask làm exact alarm. | Không dùng periodic job thay một lời hẹn chính xác. |

**Quy tắc lựa chọn:** mô tả **kết quả cần bảo toàn** (ví dụ báo cáo chưa mất), **độ trễ chấp nhận** (vài phút/giờ thay vì đúng 09:00), **mức user-visible**, **loại phần cứng/quyền**, và **điều kiện nền tảng** trước khi quyết định SDK.

## 4. Bốn mục tiêu độc lập: độ bền, thời điểm, khả năng chạy và hiệu quả pin

### 4.1. “Bền vững” nghĩa là gì?

Với SYNC-101:

- **Dữ liệu bền**: báo cáo và ý định gửi nằm trong local repository/DB, không chỉ RAM.
- **Tiến trình bền**: operation có ID, state, retry metadata; scheduler có thể tạo phiên mới.
- **Kết quả bền**: backend xác nhận commit và client cập nhật trạng thái theo ACK.
- **Không trùng**: retry hoặc app restart không tạo hai báo cáo nếu backend hỗ trợ idempotency đúng.

Không có một lời gọi `enqueue` nào tự chứng minh cả bốn điều trên.

### 4.2. Deadline hard và deadline soft

| Loại | Ví dụ | Thiết kế đúng hơn |
|---|---|---|
| **Hard deadline** | Cảnh báo an toàn phải kích hoạt tại đúng thời điểm bất kể app ngủ. | Đánh giá hệ thống cảnh báo chuyên dụng/server/OS APIs có entitlement hoặc permission phù hợp; không hứa bằng deferrable background job. |
| **Soft deadline** | Khi có mạng/sạc, đồng bộ trong khoảng thời gian hợp lý. | Persistent outbox + background scheduler, retry và trạng thái người dùng thấy được. |
| **Event-driven** | User chủ động bấm gửi khi app foreground. | Bắt đầu ngay nếu có thể, bảo toàn operation để tiếp tục khi điều kiện thay đổi. |
| **Best effort** | Làm mới thumbnail hoặc gợi ý tin mới. | Background refresh nếu OS cho phép; không giữ thiết bị thức. |

### 4.3. Không chạy có thể là hành vi chính xác

Nếu người dùng chọn **chỉ đồng bộ qua Wi-Fi**, thiết bị đang dùng mạng đo cước thì một job ở trạng thái **waiting/constraints not met** có thể là **PASS**, không phải lỗi. Nếu data saver/battery policy trì hoãn tác vụ không khẩn cấp, kết quả đúng là **không phá quyền chọn của người dùng**.

### 4.4. Kinh tế năng lượng của batch

Thức CPU/radio chỉ để gửi từng bản ghi một có thể tốn pin hơn gộp hợp lý nhiều operation. Batch work, backoff, ưu tiên khi sạc/Wi-Fi nếu user đồng ý và giới hạn retry là công cụ tiết kiệm năng lượng. Nhưng không gộp mù quáng mọi báo cáo nếu dữ liệu có hạn thời gian/size hoặc user cần phản hồi trực tiếp.

## 5. Một hợp đồng trạng thái công việc có thể kiểm thử

### 5.1. State machine

~~~mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> WaitingForConstraints: Nền tảng chưa cho phép
    Pending --> Running: Được scheduler/foreground cho chạy
    WaitingForConstraints --> Running: Điều kiện đủ
    Running --> WaitingForRetry: Lỗi tạm thời
    WaitingForRetry --> Running: Retry theo policy
    Running --> AwaitingAck: Request đã gửi
    AwaitingAck --> Confirmed: Server ACK + local commit
    Running --> FailedPermanent: Không thể tiếp tục
    Pending --> Cancelled: User cancel hợp lệ
    Running --> CancelRequested: User cancel
    CancelRequested --> Cancelled: Cleanup/resolve
    Running --> Interrupted: Process/OS dừng
    Interrupted --> WaitingForConstraints: Khôi phục từ DB
~~~

Các state là **domain states**, không trùng hoàn toàn với `WorkInfo.State` hoặc `BGTask` callbacks. Cần map rõ scheduler state (enqueued/running/retry/finished) vào business state. Ví dụ WorkManager `SUCCEEDED` có thể chỉ nói Worker trả `Result.success()`, còn **server có thật sự commit** phải được chứng minh bằng ACK và repository transaction.

### 5.2. Record persisted mẫu

~~~text
BackgroundOperation:
  operationId: OP-101
  accountId: A
  entityId: REPORT-101
  kind: SYNC_REPORT
  payloadRef: private-db-key
  idempotencyKey: opaque-stable-id
  state: Pending
  attemptCount: 0
  createdAtUtc: 2026-12-01T08:00:00Z
  lastAttemptAtUtc: null
  nextEligibleAtUtc: null
  serverReceiptId: null
~~~

`payloadRef` trỏ tới bản nháp **đã persist**, không nhét nội dung báo cáo nhạy cảm/binary ảnh vào WorkManager `Data` hoặc BGTask identifier. Idempotency key cần ổn định **qua retry**, riêng theo operation; account/permission được kiểm tra lại khi worker chạy.

### 5.3. Bất biến quan trọng hơn lịch chạy

1. **Không mất:** việc người dùng tạo báo cáo có transaction local, kể cả app bị kill ngay sau khi bấm gửi.
2. **Không trùng:** cùng operation được server commit tối đa một lần theo idempotency contract, dù client gửi lại.
3. **Không gán nhầm:** operation của account A không chuyển sang B sau logout/login.
4. **Không tự lộ:** lỗi/network logs không chứa raw báo cáo, tọa độ, token hoặc access URL.
5. **Không giữ thiết bị thức vô hạn:** retry, wake locks, services có owner/timeout và dừng đúng policy.
6. **Không hứa deadline OS không bảo đảm:** trạng thái Waiting/Retrying được hiển thị minh bạch.

## 6. Thiết kế phép đo: enqueue, start, finish và ACK khác nhau

### 6.1. Các mốc thời gian

~~~text
t_user       : user nhấn Đồng bộ
t_persist    : local outbox transaction commit
t_enqueue    : scheduler chấp nhận request
t_start      : worker/task bắt đầu chạy
t_request    : network request gửi
t_ack        : backend xác nhận commit
t_done       : local DB cập nhật Confirmed
~~~

Đừng ghi “sync latency = t_start - t_user” rồi xem đó là thời gian đồng bộ hoàn tất. Ta có thể phân biệt:

\[
\begin{aligned}
L_\text{queue}&=t_\text{start}-t_\text{enqueue},\\
L_\text{execution}&=t_\text{done}-t_\text{start},\\
L_\text{end-to-end}&=t_\text{done}-t_\text{user}.
\end{aligned}
\]

Nếu user không online hoặc constraints chưa đạt, `t_start`/`t_done` có thể **chưa tồn tại**; đừng ghi 0 ms. Cần mark `pending/censored` và theo dõi age, không dùng average loại bỏ các việc bị chờ lâu.

### 6.2. Wall-clock và monotonic time

Để đo **duration trong một lần chạy**, Android có `SystemClock.elapsedRealtime()` và iOS có monotonic clock APIs phù hợp; đừng dùng wall clock nếu người dùng có thể đổi giờ. Để liên kết các phiên **qua process restart/thiết bị**, cần UTC timestamps với metadata clock source/uncertainty và sự xác nhận từ server. Mốc do client gửi không thể mặc nhiên so sánh chính xác với server thời gian đến mili giây.

### 6.3. Báo cáo thử nên có gì?

| Trường | Ý nghĩa | Dữ liệu cần tránh |
|---|---|---|
| `testCaseId` | Mã ca và môi trường thử. | Không cần tên người dùng thật. |
| `osVersion / targetSdk / appVersion` | Giải thích chính sách theo bản. | Không cần device advertising identifier. |
| `powerState / networkType / lockState` | Điều kiện thực tế. | Không ghi địa chỉ Wi-Fi, GPS, SSID nếu không cần. |
| `operationId` | Opaque ID ổn định để đối chiếu. | Không dùng email/số điện thoại làm ID. |
| `enqueue/start/ack timestamps` | Đo queue/exec/e2e latency. | Không đưa payload báo cáo vào traces. |
| `schedulerStopReason / resultType` | Phân loại retry, quota, timeout, user stop. | Không log token hoặc request body. |

### 6.4. Định nghĩa PASS không dựa vào “đã chạy trong 1 phút”

Với một deferred sync job, PASS có thể là: **bản nháp còn nguyên**, một operation được lưu, scheduler tuân constraints, sau khi điều kiện thuận lợi và thiết bị được phép hoạt động thì worker thử lại, server idempotency và account integrity vẫn đúng. Một bài test đặt yêu cầu **“WorkManager/BGTask phải chạy đúng 30 giây sau khóa máy”** sẽ không phản ánh hợp đồng OS.

## 7. Android: WorkManager là scheduler bền, không phải bộ hẹn giờ chính xác

### 7.1. Khi nào dùng WorkManager?

`WorkManager` phù hợp với công việc **cần được thực thi đáng tin theo điều kiện** ngay cả khi màn hình không còn hoạt động, như đồng bộ một outbox bền, dọn tệp hoặc cập nhật metadata. Nó sử dụng scheduler nền tảng như JobScheduler tùy OS; công việc có thể bị trì hoãn bởi quota, Doze, App Standby, pin, mạng và các ràng buộc khác.

Phân biệt:

- `OneTimeWorkRequest`: một đơn vị công việc có thể enqueue, chờ constraints và retry.
- `PeriodicWorkRequest`: công việc lặp best-effort theo khoảng tối thiểu; **không phải cron chính xác**. Theo WorkManager phổ biến, khoảng lặp tối thiểu là **15 phút**, nhưng “15 phút” không bảo đảm sẽ chạy đúng mỗi 15 phút.
- `Expedited work`: ưu tiên khi user action/UX cần sớm và đủ quota; **không phải miễn mọi hạn chế hoặc cấp vô hạn quota**.
- `Long-running work`: cần cân nhắc API foreground info, foreground service type và các giới hạn Android hiện hành; **không tự mở foreground service cho một job không cần user thấy**.

### 7.2. Khai báo request có điều kiện

~~~kotlin
import android.content.Context
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf

fun enqueueReportSync(
    context: Context,
    operationId: String,
    wifiOnly: Boolean
) {
    val constraints = Constraints.Builder()
        .setRequiredNetworkType(
            if (wifiOnly) NetworkType.UNMETERED
            else NetworkType.CONNECTED
        )
        .build()

    val request = OneTimeWorkRequestBuilder<ReportSyncWorker>()
        .setConstraints(constraints)
        .setInputData(
            workDataOf("operationId" to operationId)
        )
        .build()

    WorkManager.getInstance(context).enqueueUniqueWork(
        "sync-" + operationId,
        ExistingWorkPolicy.KEEP,
        request
    )
}
~~~

`ReportSyncWorker` là lớp dự án tự triển khai. Ở đây `operationId` là khóa mờ trỏ tới một hàng DB đã commit, **không phải payload hoặc token**. `ExistingWorkPolicy.KEEP` ngăn enqueue một chain active trùng tên khi gọi lặp, nhưng **không tự bảo đảm server đúng một lần**; backend phải có idempotency. Tùy use case, dùng một unique work chung cho outbox drain có thể tốt hơn tạo một job cho mỗi hàng triệu operations.

### 7.3. Worker đọc lại state tại thời điểm chạy

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

class ReportSyncWorker(
    context: Context,
    params: WorkerParameters,
    private val repository: ReportOutboxRepository
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val id = inputData.getString("operationId")
            ?: return Result.failure()

        return when (repository.processOne(id)) {
            ProcessOutcome.Confirmed -> Result.success()
            ProcessOutcome.AlreadyConfirmed -> Result.success()
            ProcessOutcome.Retryable -> Result.retry()
            ProcessOutcome.BlockedByAccount -> Result.failure()
            ProcessOutcome.PermanentFailure -> Result.failure()
        }
    }
}
~~~

Đây là **sketch kiến trúc**, không biên dịch độc lập: `ReportOutboxRepository` và `ProcessOutcome` chưa định nghĩa, Worker có dependency injection nên phải cấu hình `WorkerFactory`/Hilt theo phiên bản dự án. Trong production, retry budget/backoff/idempotency và phân loại HTTP errors cần nằm trong repository/coordinator, không trả `Result.retry()` vô hạn khi token bị thu hồi hoặc server 403.

### 7.4. WorkManager state khác business state

| Scheduler state | Có thể suy ra | Không suy ra |
|---|---|---|
| `ENQUEUED` | Job đã được lưu/xếp lịch trong WorkManager. | Sẽ chạy trong N giây. |
| `RUNNING` | Worker đang thực thi trong một lần chạy. | API server đã nhận hoặc commit. |
| `SUCCEEDED` | Worker báo thành công theo code của bạn. | Report đã lên server nếu code không chờ/đối chiếu ACK. |
| `FAILED` | Worker báo lỗi terminal. | Local draft phải bị xóa. |
| `CANCELLED` | Work bị cancel theo scheduler. | Remote request đã được rollback. |
| `BLOCKED` | Work phụ thuộc chain chưa hoàn tất. | Thiết bị không có mạng. |

Một retry có thể đưa work trở lại `ENQUEUED` sau `Result.retry()`; quy tắc **backoff** và thời gian tiếp tục phụ thuộc policy và OS.

### 7.5. Test process recreation không được xóa DB bừa

Khi mô phỏng app process bị OS kill, kỳ vọng WorkManager có thể khôi phục các pending works theo API contract; **không** bảo đảm toàn bộ in-memory Kotlin objects/DI graph còn nguyên. Test nên xác nhận DB outbox/WorkInfo sau khi app mở lại hoặc scheduler có cơ hội chạy, không chỉ in ra “callback đã từng chạy” trước khi kill.

## 8. Android: Doze, App Standby Buckets và Battery Saver

### 8.1. Ba cơ chế khác nhau

| Cơ chế | Khi nào thường liên quan | Tác động cần kiểm tra |
|---|---|---|
| **Doze / device idle** | Thiết bị không tương tác, screen off và điều kiện idle theo OS. | Có thể trì hoãn network, jobs, alarms; có maintenance windows; đặc điểm thay đổi theo OS. |
| **App Standby Buckets** | OS xếp ứng dụng theo mức độ sử dụng/tần suất tương tác và chính sách. | Job/alarms/network quotas có thể bị hạn chế hơn ở bucket hiếm dùng. |
| **Battery Saver / power-saving modes** | User hoặc OS kích hoạt tiết kiệm pin. | Background network, jobs, vị trí, animation và hành vi khác có thể bị ảnh hưởng. |

**Device locked**, **Doze**, **Battery Saver** và **App Standby Restricted** không phải một trạng thái. Khóa máy chưa chắc ngay lập tức vào deep Doze; một ứng dụng hiếm dùng có thể bị hạn chế dù màn đang bật; Battery Saver có thể bật khi thiết bị không khóa.

### 8.2. App Standby bucket không chỉ là UI state

Android có các bucket như `ACTIVE`, `WORKING_SET`, `FREQUENT`, `RARE`, `RESTRICTED` tùy OS/version/policy. Chúng phản ánh mức sử dụng và có thể ảnh hưởng quotas. Không viết điều kiện kiểu `if bucket == RESTRICTED then impossibleForever`; OS có các ngoại lệ, thay đổi chính sách và user actions. Test cần ghi lại **bucket thực tế**, target SDK và loại công việc.

### 8.3. Maintenance windows

Khi vào deep idle, OS có thể gom hoạt động vào các khoảng bảo trì thay vì cho mọi job thức CPU/radio ngay. Điều này có nghĩa:

1. Một job deferred chưa chạy trong 2 phút sau khi screen off **không nhất thiết lỗi**.
2. Worker có thể bắt đầu nhưng bị stop/preempt khi constraints/power state đổi.
3. Khi user đánh thức/mở app, công việc có thể được tiếp tục; client phải có resume/idempotency.
4. Không dùng network polling mỗi vài giây để cố phá Doze.

### 8.4. Battery optimization exemptions không phải giải pháp mặc định

Một số app có thể được user/OS cho ngoại lệ tối ưu pin trong phạm vi điều kiện nhất định. **Không hướng dẫn mọi người vô hiệu hóa tối ưu pin hàng loạt** để chữa một kiến trúc nền không đúng. Nếu use case thật sự đủ điều kiện đề xuất ngoại lệ, phải rõ user benefit, tuân Android/Google Play policy và vẫn kiểm thử khi **không có ngoại lệ**.

### 8.5. Nhà sản xuất và phiên bản hệ điều hành

Android thiết bị khác nhau có thể thêm chính sách bảo vệ pin/throttle. Kiểm thử trên **ít nhất một thiết bị thực ở các mức Android hỗ trợ**, gồm dòng phổ biến của thị trường mục tiêu, không chỉ Pixel emulator. Ghi cả OS build và OEM settings; đừng khẳng định một lệnh ADB biến tất cả thiết bị thành cùng trạng thái pin thật.

## 9. Android: foreground services và giới hạn khởi chạy từ nền

### 9.1. Foreground service không phải cách hợp pháp để giữ app sống vô hạn

Foreground service (FGS) phục vụ các công việc **user-visible đang diễn ra** thuộc loại được hệ điều hành cho phép, ví dụ media playback, location tracking có ý định và quyền hợp lệ, một transfer dài hạn phù hợp. Android hiện đại hạn chế **khởi chạy FGS từ background**, yêu cầu khai báo service types/permissions theo target SDK và có loại công việc bị giới hạn thời gian/quota.

### 9.2. Kiểm tra trước khi thiết kế FGS

| Câu hỏi | Vì sao quan trọng |
|---|---|
| Công việc có cần user biết đang chạy không? | FGS không dành cho mọi cleanup job. |
| Có loại service type phù hợp không? | Manifest, runtime permissions và OS policy phụ thuộc loại. |
| App đang được phép **start** từ background không? | Android 12+ có nhiều hạn chế và exceptions, thay đổi theo release. |
| Có camera/mic/location while-in-use permissions không? | Có thể không được truy cập phần cứng khi nền dù trước đó đã grant. |
| Có time limits/timeout callback áp dụng cho type/target không? | Một số Android release áp giới hạn cho các FGS như dataSync/mediaProcessing. |
| Notification/UI có trung thực và tương tác được không? | Không tạo “thông báo giả” để lén giữ app chạy. |

**Không đưa ra bảng số giờ tuyệt đối cho mọi API/target SDK**: Android 15 trở lên có thay đổi thời gian FGS cho một số type và các phiên bản sau có thể điều chỉnh. Khi phát hành, kiểm tra tài liệu Android hiện hành và thử đúng **OS version + targetSdkVersion + FGS type**.

### 9.3. WorkManager long-running workers

Long-running worker có thể dùng `setForeground(...)`/`ForegroundInfo` theo phiên bản WorkManager để xử lý user-visible ongoing work; nó vẫn chịu FGS/background policy và đôi khi quota scheduler. **Một worker được đưa lên foreground không được coi là miễn mọi giới hạn**. Với download media dài, cân nhắc Media3 download service/platform transfer phù hợp thay vì tự tạo một FGS chung để loop.

### 9.4. Trường hợp thử bắt buộc

- Start FGS khi app foreground: phải có type/permission/notification hợp lệ.
- Thử khởi chạy từ background không có ngoại lệ: app phải **bắt lỗi hoặc chọn scheduler khác**, không crash.
- Thu hồi quyền while-in-use hoặc user kết thúc session: resource/FGS phải dừng.
- Android yêu cầu timeout và job chạm quota: cleanup, persist checkpoint, trạng thái retry/paused, không tự restart vô hạn.
- Thiết bị vào Battery Saver/Doze: tránh giữ wake lock hoặc vòng lặp “keep alive”.

## 10. Android: exact alarms, expedited work và push không phải giấy phép chạy tùy ý

### 10.1. Exact alarm khác periodic background sync

`AlarmManager` có các API exact/allow-while-idle theo phiên bản và quyền/điều kiện chặt chẽ. Chúng phù hợp cho **một số use case thực sự time-critical** (ví dụ báo thức theo quyền), không phải thay `WorkManager` cho việc đồng bộ/cleanup lặp. Exact alarms có thể bị throttled, không bảo đảm toàn bộ công việc network dài có thể thực thi ngay sau alarm.

`SCHEDULE_EXACT_ALARM`/`USE_EXACT_ALARM` có yêu cầu và hạn chế theo OS/Google Play policy; không xin chỉ để cập nhật nội dung 5 phút một lần.

### 10.2. Expedited WorkManager

`OneTimeWorkRequest.setExpedited(OutOfQuotaPolicy.RUN_AS_NON_EXPEDITED_WORK_REQUEST)` là một lựa chọn khi cần ưu tiên job mà quota cho phép; với fallback này, khi hết quota, job có thể chạy như ordinary work. Nếu policy khác, cần hiểu tác động tới user-visible state. Không dựa vào expedited để hứa deadline cứng.

### 10.3. Push notification có thể đánh thức, không phải đồng hồ chính xác

FCM high-priority messages được thiết kế cho một số nhu cầu cần user-visible processing nhanh, nhưng chịu OS/policy/quotas và có thể bị deprioritized nếu lạm dụng. Không gửi high-priority silent push mỗi vài phút để ép app sync; cần event-driven design, server state và fallback khi push trễ hoặc mất.

### 10.4. Không dùng wake lock vô hạn

Wake locks có thể giữ CPU thức khi dùng đúng trường hợp, nhưng nếu không release sẽ gây hao pin. WorkManager/OS scheduling thường phù hợp hơn cho deferred tasks. Nếu buộc phải tự quản lý wake lock trong use case được phép, phải có timeout, `try/finally` cleanup và phép đo pin; không dùng để vượt restriction hoặc ngụy tạo rằng thiết bị luôn foreground.

## 11. Android: các lệnh kiểm thử Doze và standby bằng ADB

Đây là **lệnh cho môi trường thử nghiệm có ADB**, không phải mã ứng dụng production. Chỉ chạy trên máy/emulator thử, không dùng trên điện thoại người dùng thật nếu không có quyền. Cú pháp/khả năng có thể thay đổi theo Android release; đọc help/output của thiết bị cụ thể.

### 11.1. Quan sát trước khi can thiệp

~~~sh
adb devices
adb shell dumpsys deviceidle
adb shell dumpsys battery
adb shell dumpsys jobscheduler
adb shell am get-standby-bucket com.example.notebook
~~~

`com.example.notebook` là **applicationId giả**. Không kết luận “Doze đang active” chỉ từ màn khóa; `dumpsys deviceidle` giúp quan sát state/whitelist. `dumpsys jobscheduler` có thể rất dài và output khác nhau theo OS, nên lọc theo package/Job ID khi phân tích, nhưng không lấy một dòng log làm bằng chứng duy nhất.

### 11.2. Giả lập idle và khôi phục

~~~sh
# Trên thiết bị thử; trước tiên chuyển về trạng thái test phù hợp.
adb shell dumpsys deviceidle force-idle
adb shell dumpsys deviceidle

# Sau khi hoàn tất ca thử, trả mô phỏng về trạng thái thường.
adb shell dumpsys deviceidle unforce
adb shell dumpsys deviceidle
~~~

Một số version/device hỗ trợ thêm `dumpsys deviceidle step` hoặc `adb shell cmd deviceidle ...`; kiểm tra help của thiết bị trước khi sử dụng. **Force-idle chỉ mô phỏng một trạng thái cho phép kiểm tra**, không thay đo **thời gian thực để thiết bị tự vào Doze** hoặc mô hình maintenance windows trên pin thật.

### 11.3. Gán bucket thử nghiệm

~~~sh
# Gán một standby bucket để quan sát scheduler behavior.
adb shell am set-standby-bucket com.example.notebook rare
adb shell am get-standby-bucket com.example.notebook

# Trả lại trạng thái phù hợp sau test, không để môi trường bị nhiễu.
adb shell am set-standby-bucket com.example.notebook active
~~~

Buckets và command availability phụ thuộc OS. Tác động thực của một bucket còn phụ thuộc user interaction, exemptions, device state và quotas. Không kết luận rằng job **luôn** bị chặn chỉ vì test trên một máy một lần.

### 11.4. Giả lập Battery Saver

~~~sh
# Một số Android builds hỗ trợ cấu hình power-saving state qua lệnh này.
adb shell settings put global low_power 1
adb shell dumpsys power

# Cleanup:
adb shell settings put global low_power 0
~~~

`settings put global low_power` không được phép hoặc không có tác dụng giống nhau trên mọi phiên bản/OEM; ở một số máy cần dùng **Settings UI** để bật Battery Saver và xác minh trạng thái bằng nguồn quan sát phù hợp. Đừng coi exit code 0 là bằng chứng Battery Saver đã thực sự active; **đọc trạng thái trả về** và ghi phương thức mô phỏng.

### 11.5. Kiểm thử network constraints

~~~sh
# Emulator/thiết bị thử với quyền ADB phù hợp:
adb shell svc wifi disable
adb shell svc data disable

# Sau test khôi phục kết nối phù hợp:
adb shell svc wifi enable
adb shell svc data enable
~~~

Lệnh tắt data/Wi-Fi có thể bị hạn chế bởi OS/eSIM/dual-SIM; cần xác minh network type thực sự là disconnected/metered/unmetered theo `ConnectivityManager`, không chỉ nhìn icon. Không thay đổi trạng thái mạng của thiết bị đang phục vụ tác vụ quan trọng. Một test `UNMETERED` cần kiểm tra đúng transport/metering, **không coi mọi Wi-Fi là unmetered** trong tất cả cấu hình.

### 11.6. Giả lập force-stop và kết thúc process

~~~sh
# Hai thao tác khác nhau, thực hiện trong hai ca riêng.
adb shell am force-stop com.example.notebook

# Nếu cần test system-level process kill, sử dụng công cụ
# debugger/ADB phù hợp để kill process mà KHÔNG force-stop package.
# Không gộp kết quả với ca force-stop.
~~~

`force-stop` đặt package vào trạng thái stopped đặc biệt và ảnh hưởng jobs/alarms/broadcasts; **không phải mô phỏng chuẩn cho một OS-initiated low-memory kill**. Thử cả hai bằng ca riêng. Sau force-stop, cần có user launch hoặc hành động được phép để khôi phục, không chấm FAIL vì WorkManager không tự thức dậy ngay trong stopped state.

### 11.7. Lệnh cưỡng bức chạy job có giới hạn giá trị

`adb shell cmd jobscheduler run ...` có thể hỗ trợ debug một JobScheduler job cụ thể khi xác định đúng package/jobId và flags theo version; với WorkManager, IDs có thể do framework quản lý. **Cưỡng bức chạy thành công chỉ chứng minh đường thực thi Worker/DI/logic**, không chứng minh scheduler sẽ tự chọn cùng thời điểm dưới Doze/standby quota. Test tự nhiên vẫn phải đo riêng.

## 12. Android: thiết bị khóa, Direct Boot và khóa lưu trữ

### 12.1. “Locked” có hai ngữ cảnh khác nhau

1. **Screen locked sau khi user đã mở khóa ít nhất một lần từ lúc boot:** app có thể đang background, storage theo quyền/khóa OS tùy cấu hình, Doze/battery rules có thể tác động.
2. **Thiết bị vừa khởi động nhưng người dùng chưa mở khóa lần đầu (Before First Unlock / Direct Boot):** **credential-encrypted storage có thể chưa sẵn sàng**. Một số thành phần Direct-Boot-aware và device-protected storage có thể hoạt động trong phạm vi cho phép, nhưng không thể mặc định truy cập Room DB/bí mật trong credential-protected storage.

Vì vậy, test “khóa máy trong 5 phút” **không thay** test “reboot, chưa unlock lần đầu”.

### 12.2. Kiểm tra UserManager cho use case Direct Boot

~~~kotlin
import android.content.Context
import android.os.UserManager

fun isCredentialStorageAvailable(context: Context): Boolean {
    val users = context.getSystemService(UserManager::class.java)
    return users?.isUserUnlocked == true
}
~~~

Mẫu chỉ minh họa điều kiện `UserManager.isUserUnlocked` trên API hỗ trợ. Trước khi đọc database/KeyStore hoặc xử lý một job cần credentials, xác định storage/keys đang available; nếu chưa, **defer** và lưu trạng thái hợp lệ thay vì crash hoặc chuyển raw báo cáo sang device-protected storage không có review.

### 12.3. Device Protected Storage không phải nơi để nhét mọi dữ liệu

`createDeviceProtectedStorageContext()` cho phép truy cập storage khả dụng trước unlock trong một số trường hợp, nhưng có mô hình bảo vệ khác. Không chuyển ảnh, token, location history hay dữ liệu tài khoản nhạy cảm sang đó chỉ để background worker chạy sớm hơn. Với SYNC-101, thường có thể **đợi unlock** rồi gửi, vì dữ liệu vẫn bền trong credential-protected storage.

### 12.4. Test matrix tối thiểu

| Ca | Thiết bị | Kỳ vọng |
|---|---|---|
| Screen off nhưng đã unlock sau boot | Lock sau khi job enqueue. | Thực thi tùy OS constraints; không làm mất outbox. |
| Reboot, chưa First Unlock | Credential storage chưa sẵn sàng. | Không cố đọc DB/keys; app không leak/crash; retry sau unlock theo policy. |
| Unlock sau reboot | Storage available. | Recover pending operation, kiểm tra owner/auth rồi resume. |
| Đổi biometrics/passcode hoặc KeyStore key invalidated | Keys không giải mã được theo policy. | Hiển thị trạng thái phục hồi, không xóa nhầm dữ liệu chưa sync hoặc log plaintext. |

## 13. Android: test harness, diagnostics và StopReason

### 13.1. Unit test Worker không thay OS test

WorkManager có testing helpers như `work-testing`, `TestWorkerBuilder`/`TestListenableWorkerBuilder` hoặc test driver theo phiên bản, cho phép chạy worker với fake dependencies và kích constraints. Các test này phù hợp chứng minh **logic**:

- DB operation ở `Pending` → API ACK → `Confirmed`.
- Timeout → `Retry` nhưng vẫn giữ draft.
- HTTP 401/403 terminal policy → không retry vô hạn.
- Duplicate Worker starts → cùng idempotency key và không tạo hai báo cáo.
- User cancel/đổi account giữa request → late callback không commit vào account mới.

Nhưng chạy được trong fake scheduler **không chứng minh** Android cho work chạy trong Doze thực hay Battery Saver.

### 13.2. Ghi StopReason / WorkInfo đúng version

WorkManager có các API quan sát `WorkInfo` và trong các phiên bản hiện đại có khả năng báo **stop reasons** của công việc, tùy API version. JobScheduler cũng có stop reasons trên các release hỗ trợ. Cần **đối chiếu version** và mapping SDK cụ thể; không tự tạo một enum “TIMEOUT” trong dashboard rồi khẳng định hệ điều hành đã xác nhận nguyên nhân nếu không có dữ liệu.

### 13.3. Quan sát qua WorkManager

~~~kotlin
import androidx.lifecycle.LifecycleOwner
import androidx.work.WorkInfo
import androidx.work.WorkManager
import java.util.UUID

fun observeSyncWork(
    owner: LifecycleOwner,
    manager: WorkManager,
    workId: UUID,
    onState: (WorkInfo.State) -> Unit
) {
    manager.getWorkInfoByIdLiveData(workId)
        .observe(owner) { info ->
            if (info != null) onState(info.state)
        }
}
~~~

Đây là UI observation sketch: `owner` là lifecycle của màn quan sát, **không phải** owner của job. Khi màn dừng, observer có thể biến mất, nhưng job vẫn có thể tiếp tục. Production nên kết hợp **repository operation state** để hiển thị kết quả đã server-confirmed; `WorkInfo` chỉ là scheduler state.

### 13.4. Tránh instrumentation tự làm thay đổi hành vi pin

Chạy ứng dụng dưới debugger, giữ ADB connected, kết nối sạc USB, màn hình sáng hoặc mở liên tục app Inspector có thể khiến thiết bị **không vào idle như người dùng thực**. Nên:

1. Có một lượt test điều khiển bằng ADB/debugger để tái hiện state.
2. Có một lượt **không tether USB/không giữ màn sáng** nếu cần đo natural idle.
3. Thu event logs tối thiểu vào local file/remote telemetry theo policy, đọc sau khi mở khóa.
4. Ghi điều kiện thiết bị có sạc, có thermal throttling, Battery Saver và network thật.

Không đánh giá battery life từ emulator; đó là môi trường test logic tốt nhưng không mô phỏng pin/vô tuyến chính xác.

### 13.5. Không hack hệ thống để buộc job

Không root hoặc sửa thông số scheduler của thiết bị người dùng để “đáp ứng” yêu cầu chạy nền. Nếu sản phẩm có deadline thực sự quan trọng, chọn platform API/mô hình server khác, điều chỉnh UX hoặc giải thích giới hạn OS.

## 14. iOS: background execution là quyền theo loại công việc và OS scheduling

### 14.1. iOS có các con đường khác nhau

| Công cụ/chế độ | Dùng cho | Không bảo đảm |
|---|---|---|
| `BGAppRefreshTask` | Làm mới nội dung nhỏ, cập nhật trạng thái best effort. | Chạy đúng một giờ hoặc mỗi 15 phút. |
| `BGProcessingTask` | Công việc nền có thể trì hoãn, ví dụ xử lý/housekeeping khi OS cho phép. | Được chạy bất kể pin/network/storage. |
| Background `URLSession` | Download/upload file transfer được hệ thống quản lý. | Transfer hoàn thành đúng giờ hoặc được relaunch sau mọi force-quit. |
| Background audio | Nghe audio user chủ động bật, theo Background Modes/AVAudioSession. | Một task tùy ý có thể piggyback trên audio mode. |
| Location background capabilities | Định vị khi sản phẩm thật sự cần và OS cho phép. | Không bị hạn chế pin/privacy hoặc chạy vô thời hạn. |
| Background notifications/silent push | Có thể giúp cập nhật nội dung khi hệ thống giao cơ hội. | Đánh thức app chắc chắn cho mọi push. |
| `beginBackgroundTask(expirationHandler:)` | Yêu cầu thêm thời gian giới hạn để hoàn thành việc đang diễn ra khi app rời foreground. | Nền vô hạn hoặc một scheduler định kỳ. |

iOS có thể **suspend process** khi app không ở foreground. Khi bị suspended, code bình thường không chạy liên tục; OS có thể đánh thức cho một số event/task được cấp. Đừng đặt một `Timer` trong SwiftUI View và hứa nó chạy từng phút lúc khóa máy.

### 14.2. Hệ điều hành học hành vi sử dụng

Việc OS cấp background refresh/processing time có thể phụ thuộc mức sử dụng, pin, mạng, điều kiện thiết bị, thói quen, khả năng làm mới ứng dụng và resource budget. Một app ít được mở có thể ít được chạy nền hơn. Chạy trên simulator dưới Xcode là **test khả năng xử lý**, không thay dữ liệu thống kê scheduler tự nhiên trên iPhone thật.

### 14.3. Background App Refresh không đồng nghĩa mọi task đều bật/tắt như nhau

User có thể tắt Background App Refresh, bật Low Power Mode hoặc một số hạn chế hệ thống. Khả năng chạy của `BGAppRefreshTask` bị ảnh hưởng; các background modes/URLSession behavior khác có **semantics riêng**, không gộp tất cả thành “background không chạy”. Test phải ghi chính xác setting, task type và OS behavior.

## 15. iOS: BGTaskScheduler với expiration handler và state bền

### 15.1. Cấu hình và scheduling

Với các API BGTaskScheduler thông dụng, ứng dụng cần:

- Đăng ký task identifier đúng thời điểm trong app lifecycle, trước khi scheduler cần xử lý request.
- Khai báo identifiers/background modes/Info.plist phù hợp với loại task và deployment target.
- Gửi `BGAppRefreshTaskRequest` hoặc `BGProcessingTaskRequest`.
- Gắn launch handler, expiration handler, call `setTaskCompleted(success:)` đúng lúc.
- Persist outbox/checkpoint trước enqueue, và xử lý idempotency.

### 15.2. Mẫu scheduling Swift

~~~swift
import BackgroundTasks
import Foundation

enum BackgroundIds {
    static let sync = "org.example.notebook.refresh-sync"
}

func requestSyncRefresh() throws {
    let request = BGAppRefreshTaskRequest(
        identifier: BackgroundIds.sync
    )

    // earliestBeginDate là thời điểm sớm nhất được xem xét,
    // không phải deadline hay thời điểm OS bảo đảm sẽ chạy.
    request.earliestBeginDate = Date().addingTimeInterval(15 * 60)

    try BGTaskScheduler.shared.submit(request)
}
~~~

Ví dụ **không đăng ký launch handler, chưa khai báo BGTaskSchedulerPermittedIdentifiers hoặc capabilities** và không xử lý lỗi submit; **chưa chạy độc lập**. `15 * 60` chỉ là minh họa **earliest begin sau 15 phút**, không hứa BGTaskScheduler hoạt động theo nhịp 15 phút hoặc có interval tối thiểu giống WorkManager.

### 15.3. Handler với cancellation/expiration

~~~swift
import BackgroundTasks
import Foundation

@MainActor
final class SyncTaskCoordinator {
    private var currentTask: Task<Void, Never>?

    func handle(_ task: BGAppRefreshTask) {
        task.expirationHandler = { [weak self] in
            Task { @MainActor in
                self?.currentTask?.cancel()
            }
        }

        currentTask = Task {
            let success = await drainOutboxWithinBudget()
            task.setTaskCompleted(success: success)
            currentTask = nil
        }
    }

    private func drainOutboxWithinBudget() async -> Bool {
        // Placeholder: kiểm tra persisted operation IDs,
        // auth/account, network, checkpoint và cancellation.
        // Không giữ toàn bộ media/báo cáo trong RAM.
        return true
    }
}
~~~

Đây là **skeleton học thuật, không phải production implementation**. `drainOutboxWithinBudget()` trả `true` giả định, không có network/database; **không được copy nguyên kết quả success vào app thật**. Code chưa xử lý race giữa expiration và completion, registration, task rescheduling, actor hopping/locking, job checkpoint và điều kiện OS. Trong production cần:

1. Chỉ báo task completed **một lần** sau khi đã đóng các hoạt động thuộc task đúng semantics.
2. Dùng expiration handler để **cancel và persist checkpoint**, không chờ vô hạn.
3. Không bắt đầu request mới nếu đã hết budget/owner invalid.
4. Cân nhắc schedule next refresh theo nhu cầu, nhưng không tạo vòng lặp submit không giới hạn.
5. Nếu user logout, operation cũ không được tự gắn vào tài khoản mới.
6. Không bao giờ trả `true` chỉ vì code không throw nếu server chưa ACK mà domain claim là đã sync.

### 15.4. BGProcessingTask cần conditions phù hợp

`BGProcessingTaskRequest` có thuộc tính như `requiresNetworkConnectivity` và `requiresExternalPower` theo API phù hợp. Chỉ yêu cầu sạc nếu nghiệp vụ cho phép chờ; yêu cầu mạng cho một job chỉ dọn DB local có thể khiến OS trì hoãn vô ích.

~~~swift
import BackgroundTasks

func requestDeferredCleanup() throws {
    let request = BGProcessingTaskRequest(
        identifier: "org.example.notebook.cleanup"
    )
    request.requiresNetworkConnectivity = false
    request.requiresExternalPower = false
    try BGTaskScheduler.shared.submit(request)
}
~~~

Đây cũng là sketch chỉ scheduling, cần identifier/capability/handler/expiration management và kiểm tra quota/availability. **Không** có nghĩa cleanup chắc chắn chạy khi thiết bị khóa hoặc cứ 15 phút. Nếu file hết TTL, **UI/query phải chặn truy cập ngay**, cleanup vật lý có thể bị hoãn.

### 15.5. Không coi task identifier là khóa tài khoản

`BGTaskScheduler` identifier thường biểu diễn **loại task** và khai báo trong app, không nên tạo một identifier cho mỗi user/report một cách tùy tiện. Khi task được gọi, đọc **persistent repository operations** cho account/session còn hợp lệ; không dùng biến `currentAccount` từ SwiftUI View trước khi process bị kill.

## 16. iOS: background URLSession và sự khác biệt với BGTaskScheduler

### 16.1. Một file transfer dài cần transfer engine phù hợp

Khi user muốn tải một video hoặc upload một file đã được chuẩn bị, background `URLSessionConfiguration.background(withIdentifier:)` là cơ chế OS-managed cho một số loại transfers. `BGTaskScheduler` tốt cho việc **chọn lúc có cơ hội xử lý công việc**, không mặc định là lựa chọn tốt nhất để tự giữ một HTTP stream dài trong RAM.

### 16.2. Khung background session

~~~swift
import Foundation

final class BackgroundTransferOwner: NSObject,
    URLSessionDownloadDelegate {

    private lazy var session: URLSession = {
        let config = URLSessionConfiguration.background(
            withIdentifier: "org.example.notebook.transfers"
        )
        return URLSession(
            configuration: config,
            delegate: self,
            delegateQueue: nil
        )
    }()

    func enqueueDownload(from remote: URL) -> Int {
        let task = session.downloadTask(with: remote)
        task.resume()
        return task.taskIdentifier
    }

    func urlSession(
        _ session: URLSession,
        downloadTask: URLSessionDownloadTask,
        didFinishDownloadingTo location: URL
    ) {
        // Bắt buộc: map taskIdentifier về persisted operation.
        // Move/copy temporary file vào app-private storage ngay.
        // Verify size/hash/owner trước khi báo Completed.
    }

    func urlSession(
        _ session: URLSession,
        task: URLSessionTask,
        didCompleteWithError error: Error?
    ) {
        // Reconcile trạng thái thành công/lỗi.
    }
}
~~~

Mẫu chưa xử lý persisted task mapping, auth refresh, response status, AppDelegate `handleEventsForBackgroundURLSession`, `urlSessionDidFinishEvents` hay file protection. **Background download temporary file chỉ có vòng đời hữu hạn**; move/copy trong delegate callback kịp thời. Một `taskIdentifier` **không phải ID bền toàn hệ thống**, cần record mapping/validation để tránh nhầm session sau relaunch.

### 16.3. Tải lên không giống download đơn giản

Background upload trên iOS có giới hạn về loại task và nguồn payload; các API background upload thường cần **file-based upload** với file đã được app chuẩn bị, không bảo đảm upload từ một in-memory `Data`/stream tùy ý tiếp tục khi app bị suspend. Chọn đúng `uploadTask(with:fromFile:)`/contract theo version và không xóa file payload trước khi transfer hoàn tất và server ACK.

### 16.4. Không hứa sau user force-quit

OS-initiated termination và user swipe-away/force-quit là hai trường hợp khác. Background URLSession có thể tiếp tục một số transfers và relaunch app để giao events khi điều kiện OS cho phép; **không bảo đảm** cùng hành vi khi user cố ý force-quit. Khi mở lại app, enumerate tasks, đối chiếu repository/server và đưa trạng thái thật, không tự tạo bản upload mới mà không có idempotency.

### 16.5. Khi có mạng nhưng key/file bị khóa

Thiết bị khóa có thể hạn chế đọc file protected hoặc credentials, ngay cả khi background transfer được phép dùng network. Vì vậy phải test **network available + device locked + file protection/keychain accessibility** như một tổ hợp độc lập. Nếu không mở được payload, defer/chọn policy phù hợp; không hạ file protection vô lý chỉ để chuyển trạng thái sang Completed.

## 17. iOS: Low Power Mode và thiết bị khóa

### 17.1. Theo dõi trạng thái năng lượng

`ProcessInfo.processInfo.isLowPowerModeEnabled` cung cấp trạng thái Low Power Mode trên các hệ điều hành hỗ trợ. App có thể nghe `ProcessInfo.powerStateDidChangeNotification` để phản ứng trong lúc process đang chạy.

~~~swift
import Foundation

func shouldPreferDeferredRefresh() -> Bool {
    return ProcessInfo.processInfo.isLowPowerModeEnabled
}
~~~

Không biến giá trị này thành quy tắc “Low Power Mode = không bao giờ được sync”; OS scheduling và loại transfer vẫn có semantics riêng. Nó có thể dùng để **giảm prefetch, hạ hoạt động không khẩn cấp** hoặc giải thích vì sao app chủ động chọn deferral. Nếu không chạy do OS suspend, app không có cơ hội liên tục kiểm tra notification.

### 17.2. Data Protection

iOS có các **file protection classes**, ví dụ file chỉ truy cập được khi unlocked, hoặc có quy tắc khác sau First Unlock tùy threat model. Keychain items có accessibility classes riêng. Cần:

- Xác định session cần đọc key/file khi **thiết bị đang khóa hay không**.
- Không đặt credentials quan trọng vào `UserDefaults` để tránh vấn đề key availability.
- Chọn protection class dựa trên privacy/security review và background use case, không chọn mức yếu nhất chỉ vì test thất bại.
- Khi bị từ chối truy cập file/key trong lock state, **không xóa bản nháp hoặc báo server ACK**; chuyển `WaitingForUnlock`/retry theo business state.

### 17.3. First Unlock sau reboot

Tương tự Direct Boot bên Android về mặt thiết kế test, sau reboot nhưng trước first unlock, key/file availability khác với một lần khóa màn bình thường. Không giả định cùng một test “screen locked” đại diện cả hai. iOS có Data Protection/Keychain accessibility classes cụ thể, cần kiểm tra trên thiết bị thật theo cấu hình app.

### 17.4. Low Power Mode không thay Background App Refresh setting

Một lượt test cần ghi **Low Power Mode ON/OFF**, Background App Refresh setting, network, power cable/charging, lock state và foreground/background. Một app background refresh không chạy trong Low Power Mode có thể là hành vi OS phù hợp, nhưng cần phân loại đúng chứ không gọi crash hay lỗi API.

### 17.5. Không cố chạy tác vụ khi user đã hủy

Nếu user hủy đồng bộ hoặc đăng xuất khi đang khóa máy, background callback tới muộn phải kiểm tra persisted owner/cancellation state. Không sử dụng quyền background chỉ vì token cũ còn sống; privacy và correctness không phụ thuộc vào app visible.

## 18. iOS: kiểm thử BGTask trong Xcode không phải chứng minh lịch chạy thật

### 18.1. Có hai nhóm thử

**Nhóm kiểm tra handler**: dùng Xcode debugger/simulation hooks được hỗ trợ để yêu cầu BGTask launch handler, trigger expiration và quan sát DB/cleanup. Trong các phiên bản Xcode, có những lệnh debugger/private simulation selectors cho mục đích phát triển, nhưng **cú pháp và availability thay đổi**, không nên đưa chúng vào app production hoặc xem như public scheduling API.

**Nhóm tự nhiên**: triển khai trên thiết bị thật, enqueue task, dùng app bình thường, khóa màn, rút sạc/đổi mạng, bật Low Power Mode và thu event summaries khi app được OS thực sự cho chạy. Đo nhiều lần, nhiều ngày và nhiều kiểu người dùng/OS nếu sản phẩm có yêu cầu về latency.

### 18.2. Vì sao một lần không chạy chưa nói lên lỗi?

BGTaskScheduler có thể quyết định **không cấp chạy trong cửa sổ ngắn** vì budget, app usage, battery, task loại/điều kiện và settings. Điều này không phải sự cố lập trình nếu request được chấp nhận và dữ liệu bền vẫn an toàn. **Điểm FAIL** có thể là:

- Không register identifier/handler hoặc submit sai cấu hình.
- Bản nháp biến mất vì chỉ giữ trong RAM.
- Job trả Completed khi server chưa ACK.
- Expiration handler không cancel/checkpoint nên corrupt state.
- App crash khi file/key unavailable lúc khóa.
- User force-quit rồi app vẫn báo “đã gửi” dựa trên last enqueued.

### 18.3. Những sự kiện cần log (không chứa data người dùng)

~~~text
test=IOS-BG-01 event=submit_accepted kind=app_refresh
test=IOS-BG-01 event=handler_started
test=IOS-BG-01 event=budget_expired
test=IOS-BG-01 event=checkpoint_persisted
test=IOS-BG-01 event=task_completed result=incomplete_retry_later
~~~

Các dòng **giả định**; muốn xác nhận scheduler tự chạy thì phải chứng minh không có debug hook cưỡng bức trong lượt đó. Kết quả tự nhiên cần lưu phương pháp thử và thời gian quan sát, tránh tạo kết luận chắc chắn về mọi máy từ một lượt.

## 19. Thiết kế Sync Outbox để tồn tại qua bất kỳ kết quả scheduler nào

### 19.1. Không để request đang bay là bản sao duy nhất

Người dùng bấm **Gửi REPORT-101**. Trước khi thực hiện HTTP request, app phải có:

1. Bản nháp đã lưu trong database/private files.
2. Một operation `OP-101` có `accountId=A`, report ID, revision, stable idempotency key và trạng thái Pending.
3. Transaction bảo đảm draft và outbox record đồng thuận.
4. Scheduler được yêu cầu chạy khi thích hợp.

Nếu app chết giữa bước 3 và 4, app có thể **reconcile pending outbox** vào lần khởi động hoặc background opportunity khác. Không đánh dấu báo cáo **Uploaded** chỉ vì `enqueue` không throw.

### 19.2. Sơ đồ giao nhận bền

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant UI as UI
    participant DB as Local DB / Outbox
    participant S as WorkManager / BGTask
    participant API as Backend
    U->>UI: Nhấn Đồng bộ REPORT-101
    UI->>DB: Transaction draft revision + OP-101
    DB-->>UI: LocalSaved
    UI->>S: Enqueue/submit best-effort
    Note over S: OS có thể trì hoãn
    S->>DB: Đọc OP-101, owner và revision
    S->>API: POST idempotencyKey OP-101
    API->>API: Verify auth, commit idempotently
    API-->>S: Receipt/ACK
    S->>DB: Transaction Confirmed + receipt
    DB-->>UI: Synced
~~~

Đây là logic hợp đồng, **không** có đảm bảo network call được gửi ngay khi OS cho worker chạy. Nếu server commit nhưng ACK bị mất, retry với **cùng idempotency key** cho phép backend trả trạng thái đã commit thay vì tạo báo cáo khác. Idempotency phải có retention/server scope đủ cho retry window, không chỉ thực hiện check trong RAM của một replica.

### 19.3. Exactly-once và at-least-once

Hệ thống mobile/network không thể dựa vào “gửi một lần” khi có timeout: response mất có thể khiến client không biết server đã commit hay chưa. Thực tế, thiết kế thường là **at-least-once delivery attempts + idempotent server effect** theo operation ID. Không hứa transport exactly once chỉ vì Worker chỉ enqueue một lần.

### 19.4. Account switch là một bài kiểm thử bắt buộc

~~~text
t0: A tạo OP-101, local saved.
t1: Worker đang gửi báo cáo cho A.
t2: A logout, B login.
t3: Network callback của OP-101 trở về.

Đúng:
  operation vẫn có immutable owner A
  không dùng token/namespace B để hoàn tất operation A
  không ghi receipt của A vào thư viện B
  áp policy logout: pause/cancel/quarantine/encrypted retention
~~~

Nếu business cho giữ local data account A khi logout, phải ngăn B xem hoặc upload bằng token B. Nếu business xóa dữ liệu account A khi logout, phải xét những bản nháp chưa sync; **không xóa âm thầm bản duy nhất người dùng tạo** khi UX/policy chưa cho phép.

### 19.5. Tránh trùng việc chạy đồng thời

WorkManager unique work và iOS BGTask scheduling hạn chế trùng **ở scheduler layer**, nhưng app foreground và background worker có thể cùng drain outbox. Repository cần **per-operation claim/lease** hoặc database transaction/optimistic concurrency để hai runners không gửi không kiểm soát. Sau crash, lease có timeout/reconciliation. Backend vẫn cần idempotency.

## 20. Stop, timeout, cancellation và resume không phải rollback

### 20.1. Một job có thể dừng ở bất kỳ thời điểm nào

~~~text
Pending → Running
   ├─ before request
   ├─ after sending request, before server commit
   ├─ after server commit, before receiving ACK
   ├─ after ACK, before local DB update
   └─ during cleanup / before WorkManager success
~~~

Ứng dụng cần đúng ở **từng ranh giới**, không chỉ success path. Ví dụ server commit đã xảy ra nhưng app bị kill trước ACK; khi chạy lại phải query/POST cùng idempotency key. Nếu đã có ACK nhưng local commit thất bại do disk full, không xóa operation và báo success mà quên đồng bộ state.

### 20.2. Cancellation là tín hiệu, không phải bảo đảm native API dừng tức thì

`Job.cancel()`, `Task.cancel()`, `BGTask` expiration handler, `URLSessionTask.cancel()` hay WorkManager cancellation có thể đến khi network response đã trên đường trở về. Dùng **generation/operation owner validation** trước khi ghi kết quả và cleanup IO handles. Không tự cho rằng cancel phía client đã rollback một POST phía server.

### 20.3. Error taxonomy mẫu

| Lỗi/điều kiện | Phân loại | Hành vi an toàn |
|---|---|---|
| Mất mạng/timeout/5xx nhất thời | Retryable. | Persist checkpoint, exponential backoff + jitter. |
| Metered khi user chọn Wi-Fi only | Waiting for constraint. | Không spam network và không báo FailedPermanent. |
| Battery Saver/Doze trì hoãn | Deferred by policy/OS. | Giữ Pending, không cố thức vô hạn. |
| HTTP 401/expired session | Auth/session required. | Recheck account, refresh theo policy hoặc yêu cầu login. |
| HTTP 403/business authorization | Terminal hoặc requires resolution. | Không tự retry mãi/token của user khác. |
| Payload/file không mở được khi locked | WaitingForUnlock/credential available. | Không báo sync success; không hạ protection vô lý. |
| Disk full khi ghi checkpoint | Local storage failure. | Bảo toàn file chính và error state, không mất draft. |
| HTTP 429 | Rate limited. | Tôn trọng `Retry-After`/budget. |
| User cancel | Cancel requested. | Invalidating owner, dừng theo API, không tự retry. |
| Backend commit nhưng mất ACK | Unknown remote state. | Retry/query bằng stable idempotency key. |
| Quota FGS/expedited exhausted | Scheduled or deferred. | Fallback được phép, không infinite foreground loop. |

### 20.4. Exponential backoff có budget

Một policy minh họa:

\[
\text{delay}(n)=\min(30\text{ phút},\, 2^{n-1}\times30\text{ giây})+\text{jitter}.
\]

Với `n=1,2,3,4`, phần **trước jitter** lần lượt là **30, 60, 120, 240 giây**. Đây là ví dụ logic; **WorkManager/JobScheduler/BGTaskScheduler có quy tắc scheduling và minimum backoff riêng**, nên đừng coi đây là thời gian thực tế OS chắc chắn giao worker. Jitter không được có dấu âm làm delay không hợp lệ, và retry không được vượt giới hạn/dừng do user.

### 20.5. Batch và checkpoint

Khi một phiên background chỉ được thời gian hạn chế, coordinator có thể gửi **tối đa K operations** rồi checkpoint thay vì cố drain toàn bộ outbox:

~~~text
fetch up to K pending operations eligible by policy
for op in batch:
  check cancellation / owner / time budget
  send with stable idempotency key
  persist server receipt on ACK
  if time nearly exhausted:
    stop new requests
    persist checkpoint
    reschedule appropriately
~~~

K chỉ là giới hạn do app chọn theo payload/time budget; không đưa số K cố định cho mọi thiết bị. Nếu file/binary lớn, dùng transfer API phù hợp hơn tự upload mảng ảnh trong một BGAppRefreshTask có cửa sổ ngắn.

## 21. Khóa thiết bị, credentials và quyền truy cập mạng

### 21.1. Có mạng chưa có nghĩa đọc được payload

Một background worker có thể được scheduler kích khi thiết bị khóa. Nhưng:

- Key trong Android Keystore/iOS Keychain có thể yêu cầu authentication/unlock tùy cấu hình.
- File được bảo vệ bằng credential-encrypted storage hoặc iOS Data Protection class có thể chưa đọc được.
- User đã logout hoặc token đã expired, không nên tự dùng token của account khác.
- Server có thể yêu cầu MFA/interactive consent mà task nền không thể tự hoàn tất.

Vì vậy `networkConnected == true` không đủ để bắt đầu gửi dữ liệu riêng tư. Có thể cần `WaitingForUnlock` hoặc `WaitingForLogin`, và chỉ mở request khi đủ **owner + authorization + file/key availability**.

### 21.2. Tránh để payload bí mật vào scheduler metadata

`WorkManager Data`, `BGTaskRequest identifier`, notification text hoặc log system diagnostics không nên chứa raw JSON báo cáo, hình ảnh, GPS, access tokens hoặc signed URLs. Lưu chúng trong **app-protected private repository** theo policy, truyền opaque operation ID. Khi cần hiển thị notification download, tránh đưa tiêu đề/thumbnail nhạy cảm lên lock screen.

### 21.3. Reboot khác app restart

Sau reboot:

- Process và in-memory tasks mất.
- WorkManager/OS-backed schedulers có thể lên lịch/khôi phục những persistent requests phù hợp khi user/app đạt điều kiện, nhưng không bảo đảm cùng timing.
- iOS BGTask may or may not be scheduled tùy OS, không coi một identifier là guaranteed work queue.
- Local DB/files còn theo storage/backup policy, nhưng key availability và Direct Boot/First Unlock cần được kiểm tra.
- Server có thể đã commit trước reboot; cần reconcile theo idempotency.

### 21.4. Đừng buộc người dùng bật máy chỉ để dọn cache

CLEAN-201 chỉ dọn file tạm: nếu OS đang tiết kiệm pin hoặc thiết bị khóa, **hoãn physical cleanup** có thể hợp lý. Nhưng nếu file hết hạn chứa dữ liệu nhạy cảm, **logical access/filter** phải chặn từ trước; dữ liệu không được hiện trong UI/API. Với yêu cầu erasure có deadline pháp lý, cần retention/backup/backend strategy riêng, không phụ thuộc duy nhất thiết bị mở lại.

## 22. Permission, notification và restrictions trong bài kiểm thử

### 22.1. Android notification permission

Trên Android 13+ có runtime notification permission `POST_NOTIFICATIONS` với quy tắc/ngoại lệ theo loại notification/FGS. **Không suy rằng bị từ chối notification luôn ngăn mọi foreground service chạy hoặc luôn cho phép hiển thị thông báo**; behavior tùy OS/type. Nếu user không thấy notification, UX cần kênh xem trạng thái trong app và đúng chính sách platform.

### 22.2. While-in-use permission và phần cứng

Quyền `CAMERA`, `RECORD_AUDIO`, location “while in use” có thể không khả dụng trong một số bối cảnh background FGS startup theo Android version/target. Kiểm thử:

- User bật ghi âm/định vị trong foreground, rồi khóa máy với **một session thực sự được hỗ trợ**.
- User chưa bật, job nền tự thử mở camera/mic → phải từ chối/có fallback; không tự yêu cầu permission vô hình.
- Permission bị thu hồi giữa session → cleanup, error visible khi app mở lại.
- Logout/kết thúc use case → dừng phần cứng ngay theo policy, không dùng WorkManager để “tiếp tục capture”.

### 22.3. iOS background modes và privacy prompts

App phải có Info.plist usage descriptions và background capabilities đúng feature. Không bật audio/location modes chỉ để có thêm background time cho SYNC-101 không liên quan. Permission prompts có thể đưa scene về inactive; khi callback trở lại, kiểm tra **user intent/owner còn hợp lệ** thay vì bắt đầu hành động đã bị hủy.

### 22.4. Không đánh đổi privacy để đạt benchmark

Để có tỷ lệ background completion cao hơn, không nên:

- Xin Always location chỉ để gửi báo cáo.
- Bật microphone/audio session “im lặng” để app chạy nền.
- Gửi high-priority push liên tục nhằm thức app.
- Yêu cầu user tắt tối ưu pin không liên quan use case.
- Đưa token và báo cáo vào storage dễ đọc hơn chỉ để đọc được khi locked.

Một ứng dụng tuân đúng policy và **chấp nhận chậm hơn** thường đúng hơn ứng dụng vượt giới hạn bằng thủ thuật hao pin/riêng tư.

## 23. Môi trường thử nghiệm và tính tái lập

### 23.1. Một bản ghi môi trường chuẩn

~~~text
TestEnvironment:
  platform: android | ios
  osVersion: exact
  deviceModel: exact test device
  appVersion: build number
  targetSdkOrDeploymentTarget: exact
  workMechanism: WorkManager | BGTask | backgroundURLSession
  batteryPercent: observed
  charging: true | false
  lowPowerOrBatterySaver: on | off
  androidDozeState: observed or not_applicable
  androidStandbyBucket: observed or not_applicable
  screen: on | off
  lock: unlocked | locked_after_first_unlock | before_first_unlock
  network: offline | metered | unmetered | constrained
  debugMode: forced_execution | natural_scheduler
  account: test A | test B
~~~

Không dùng “mạng yếu” như một nhãn tùy ý; nếu cần so sánh, đo RTT/throughput/loss trong môi trường test, hoặc dùng network conditioner với cấu hình cố định. Ghi rõ đang dùng thiết bị thật hay simulator/emulator, và các thay đổi được restore sau test.

### 23.2. Thiết lập server fixture

Một server thử đủ tốt nên có các hành vi có điều khiển:

- Return `200` + receipt cho operation mới.
- Khi nhận cùng idempotency key lần hai, trả cùng receipt, không tạo bản báo cáo thứ hai.
- Commit rồi **cố ý mất response/đóng kết nối** để mô phỏng lost ACK.
- Return `401/403/429/503` theo mã ca.
- Có delay network, timeout, retry-after và reject stale account/token.
- Lưu **số lần request, số commit, idempotency key và thời gian** dưới mã giả; không cần raw payload trong logs.

Nếu server fixture không idempotent, test mobile có thể kiểm tra retry policy nhưng **không chứng minh** exactly-once business effect.

### 23.3. Tạo jobs nhỏ để test logic trước

Đừng bắt đầu bằng video 2 GiB hoặc 10.000 ảnh thật. Dùng payload nhỏ, opaque IDs và hash/checksum xác định. Khi logic pass, làm các ca tải lớn, disk pressure và thermal trên thiết bị thật. Tránh lấy dữ liệu khách hàng/nhân viên thật để benchmark.

### 23.4. Xây kịch bản với bước clean-up

Mỗi ca cần ghi:

1. **Precondition:** pin, network, lock, tài khoản, queue state và app build.
2. **Trigger:** user action, ADB/Xcode test hook hoặc OS natural wait.
3. **Observation:** persisted state, scheduler events, network ACK, recovery after unlock.
4. **Expected invariants:** đúng owner, không mất/không trùng, constraints honored, không background resource trái phép.
5. **Reset:** tắt giả lập force-idle/Battery Saver, khôi phục mạng, xóa test reports hợp lệ, không để trạng thái test ảnh hưởng ca sau.

Không cộng dồn kết quả các ca độc lập hoặc dùng cùng operation ID qua nhiều test nếu server receipt cũ còn tồn tại và làm sai kết luận.

## 24. Kiểm thử ứng dụng có một hay nhiều cửa sổ

### 24.1. Android multiwindow và lifecycle

Một Activity có thể visible nhưng không foreground-focus như trước ở các chế độ nhiều cửa sổ/OS. Nếu SYNC-101 là persistent operation, nó không nên bị hủy chỉ vì user mở một màn khác, nhưng UI observers có thể stop/restart. Nếu một feature dùng vị trí/camera/mic, owner phải theo **session/permissions** và không mở lại resource chỉ vì Activity vẫn STARTED.

### 24.2. iPadOS multi-scene

Nhiều windows/scenes có thể cùng tồn tại. BGTaskScheduler request identifiers và background URLSession quản lý ở app/service scope; không để mỗi scene tạo cùng một operation mới cho cùng report. Database unique operation ID và coordinator/actor hoặc transaction là hàng rào chống double enqueue. Khi một scene biến mất, đừng xóa một transfer user đã chủ động yêu cầu từ scene khác.

### 24.3. Test double tap và duplicate app event

~~~text
Scene A và Scene B cùng bấm Sync REPORT-101 revision 5.
  → local operation ID / revision/idempotency policy rõ
  → không có hai commits cùng revision trên server
  → cả hai UI chỉ quan sát một canonical result
~~~

Nếu sản phẩm cho phép gửi **hai revisions khác nhau**, idempotency key phải phân biệt revisions và thứ tự/cạnh tranh phải được quy định. “Không trùng” không có nghĩa ngăn mọi operation mới của user.

### 24.4. Chuyển account trong multiwindow

Nếu account change là trạng thái toàn app, tất cả scenes phải nhận invalidation. Callback của scene A/account cũ không được ghi vào repository của scene B/account mới, kể cả worker đã được OS cho chạy. Tách immutable operation owner khỏi UI state.

## 25. Ma trận kiểm thử: 44 ca từ logic đến thiết bị thật

Các ca bên dưới là **kế hoạch và expected behavior**, chưa phải báo cáo chạy thực tế. Một số ca có thể cần giả lập bằng test fixture, ADB/Xcode, hoặc quyền kiểm soát device test. **Không chấm PASS chỉ bằng thời gian chạy** nếu OS không cam kết SLA tương ứng.

### 25.1. Android — WorkManager, Doze, standby và Battery Saver

| Mã | Điều kiện kiểm thử | Kỳ vọng có thể xác minh |
|---|---|---|
| **T01** | User bấm Sync khi app foreground và Wi-Fi unmetered. | Outbox commit trước enqueue; worker có thể chạy, chỉ `Confirmed` sau server ACK. |
| **T02** | Enqueue WorkManager `UNMETERED`, thiết bị chỉ có metered network. | Job chờ, **không vi phạm lựa chọn Wi-Fi only**; draft không mất. |
| **T03** | T02 chuyển sang mạng unmetered. | Scheduler có thể cho chạy, không double enqueue; không yêu cầu chạy ngay đúng giây. |
| **T04** | Device vào Doze theo ADB `force-idle`. | Deferred work có thể bị hoãn; outbox và checkpoint vẫn nguyên. |
| **T05** | Device tự vào idle sau screen off, không gắn debugger. | Ghi thời gian start tự nhiên; không lấy forced execution làm timing thật. |
| **T06** | App bị đặt standby bucket `rare`. | Quan sát quota/delay, không spam alarms/job; operation vẫn recoverable. |
| **T07** | Standby bucket restricted theo OS/policy. | App không loop circumvent restrictions; trạng thái Waiting và retry phù hợp. |
| **T08** | Battery Saver bật trong khi cleanup job chưa chạy. | Dọn có thể bị dời; dữ liệu hết TTL không còn visible nếu query đã lọc. |
| **T09** | Periodic work interval 15 phút theo cấu hình hợp lệ. | Không yêu cầu start chính xác mỗi 15 phút; không tạo bản duplicate mỗi tick. |
| **T10** | Expedited quota không đủ, dùng fallback `RUN_AS_NON_EXPEDITED_WORK_REQUEST`. | Job chuyển deferrable theo policy, không tuyên bố đã thất bại hoàn toàn. |
| **T11** | Worker chạy, user swipe app khỏi recent tasks. | Ghi OS/OEM behavior; outbox không mất, không suy là force-stop. |
| **T12** | Android `am force-stop` package. | Không đòi auto resume khi package stopped; sau user launch app reconcile. |
| **T13** | OS kill process (không force-stop) khi job pending/running. | Persisted operations còn; khôi phục/giữ idempotency khi có cơ hội. |
| **T14** | Worker bị cancel giữa network request. | Không xóa draft; server commit được reconcile bằng idempotency. |
| **T15** | FGS được thử start từ background không có exception trên OS hạn chế. | Không crash; phân loại start-not-allowed và chọn workflow hợp lệ. |
| **T16** | FGS chạm quota/timeout áp dụng theo OS/type. | Persist checkpoint và cleanup, không tự mở vòng lặp foreground vô hạn. |
| **T17** | Người dùng rút sạc khi worker yêu cầu charging. | Constraint được tôn trọng; xử lý stop/retry không corrupt file. |
| **T18** | Reboot rồi chưa First Unlock; worker cần DB credential-encrypted. | Defer/không đọc dữ liệu không sẵn sàng; sau unlock có đường resume. |
| **T19** | Quyền notification bị từ chối trên Android hỗ trợ. | UX/status và behavior hợp lệ theo OS; không lấy thiếu notification làm lỗi server. |
| **T20** | Device hết dung lượng khi worker ghi checkpoint. | Local failure được báo đúng, không mất nguyên draft và không báo Synced giả. |

### 25.2. iOS/iPadOS — BGTask, Low Power Mode và khóa máy

| Mã | Điều kiện | Kết quả |
|---|---|---|
| **T21** | App submit `BGAppRefreshTaskRequest` có identifier cấu hình đúng. | Submit/handler configuration hợp lệ; không coi submit là task đã chạy. |
| **T22** | Chạy handler bằng Xcode simulation hook. | Logic drain/checkpoint được test; **không** ghi là natural scheduling latency. |
| **T23** | Để BGTaskScheduler tự chọn với app background, thiết bị thật. | Ghi có/không chạy trong cửa sổ quan sát; dữ liệu an toàn bất kể lịch. |
| **T24** | Low Power Mode ON, Background App Refresh setting phù hợp. | Có thể defer refresh; UX không hứa completion ngay. |
| **T25** | Background App Refresh bị user tắt. | App vẫn lưu intent, foreground fallback; không loop fake wakeups. |
| **T26** | `BGProcessingTask` yêu cầu network nhưng device offline. | Không vi phạm constraints, local state chưa bị xóa nhầm. |
| **T27** | Handler nhận expiration trước khi xong HTTP. | Cancel/checkpoint, `setTaskCompleted` đúng một lần theo contract, không báo ACK giả. |
| **T28** | App bị OS-initiated terminated khi background URLSession transfer. | Khi được phép, recreate cùng identifier/handler, reconcile tệp/task; không hứa auto relaunch tuyệt đối. |
| **T29** | User force-quits app. | Không hứa background relaunch; khi user mở lại đọc repository và server receipt. |
| **T30** | URLSession download hoàn tất nhưng temp file chưa move. | Integration test phát hiện; implementation phải move/copy kịp thời vào private staging. |
| **T31** | Device locked, Data Protection class không cho đọc file payload. | WaitingForUnlock hoặc xử lý phù hợp; không leak token/payload. |
| **T32** | Reboot chưa First Unlock, keychain accessibility không sẵn. | Không crash/đổi sang storage yếu; resume sau điều kiện phù hợp. |
| **T33** | `scenePhase .background` khi user đang ở màn nhưng task đã persisted. | Player/UI-scoped work dừng đúng; outbox vẫn sống. |
| **T34** | iPad hai scenes cùng trigger sync một report revision. | Không có hai business commits; cùng canonical operation/receipt. |
| **T35** | BGTaskScheduler không chạy trong khoảng ngắn theo OS. | State Pending hợp lệ, không đo “job failed” chỉ vì quá 1 phút. |

### 25.3. Nền tảng chung — network, auth, dữ liệu, privacy

| Mã | Điều kiện | Kết quả |
|---|---|---|
| **T36** | Server commit thành công rồi cố ý cắt ACK. | Client thử lại với cùng idempotency key; server chỉ có một commit. |
| **T37** | Server trả 429 + `Retry-After`. | Retry có giới hạn, không spam server; outbox nguyên. |
| **T38** | Server trả 401 vì token expired khi worker bắt đầu muộn. | Auth refresh đúng account hoặc WaitingForLogin, không tự mượn token người khác. |
| **T39** | Server trả 403 do mất quyền báo cáo. | Terminal/requires resolution; không retry vĩnh viễn. |
| **T40** | Account A logout, B login trong lúc callback A về. | Không gán report/receipt A vào B hoặc gửi token B cho operation A. |
| **T41** | User nhấn Cancel giữa HTTP request. | Operation invalidated, không tự retry; reconcile nếu server đã commit. |
| **T42** | App network logs/crash report bật trong thử nghiệm. | Không ghi raw report/audio/location/token, chỉ mã loại sự kiện. |
| **T43** | Two workers cùng claim `OP-101`. | DB claim/lease và server idempotency ngăn duplicate effect. |
| **T44** | Reinstall/restore từ backup cũ có pending outbox. | Ownership/auth/version/retention được revalidate; không tự upload dữ liệu hết quyền. |

### 25.4. Ưu tiên triển khai test theo tầng

| Tầng | Mục tiêu | Giới hạn |
|---|---|---|
| **Unit with fake clock/scheduler** | Idempotency state, retry classifier, owner guard, cancellation. | Không chứng minh OS quota/Doze/Low Power. |
| **DB/server integration** | Transaction, lost ACK, dedupe, account isolation, restore. | Không đo pin thực tế hoặc lock/Data Protection. |
| **Android instrumented + ADB** | Doze/standby/FS restrictions, WorkInfo/constraints, reboot. | Forced-state không đại diện natural scheduling. |
| **iOS device + Xcode** | BGTask handler/expiration, URLSession delegate, file protection. | Simulated launch không đại diện OS tự giao thời gian. |
| **Natural-device battery test** | Real-world scheduling latency, energy, network behavior. | Cần nhiều runs/devices; một lần không nói lên toàn bộ. |

### 25.5. Một ca nên có hai loại kết quả

**Functional correctness:** invariant PASS/FAIL, ví dụ server commit exactly one report, local draft tồn tại, đúng account. **Scheduling observation:** thực thi sau bao lâu, bị trì hoãn vì sao, có đủ dữ liệu kết luận không. Không quy đổi “chưa được OS gọi trong 30 phút” thành “functional FAIL” khi hợp đồng đã định nghĩa deferred work best-effort.

## 26. Bài thực hành: theo dõi SYNC-101 khi khóa thiết bị

### 26.1. Dữ kiện và giả định cố định

Ứng dụng thử **Sổ tay hiện trường** có tài khoản `A` và `B`. Tài khoản `A` tạo báo cáo `REPORT-101` và outbox operation `OP-101` với stable idempotency key `IDEMP-101`. Tệp nội dung được lưu **trong app-private repository**, còn WorkManager/BGTask nhận **operation ID**, không chứa payload. Backend test hỗ trợ kiểm tra authorization/idempotency, mô phỏng mất ACK và trả receipt `R-101`.

**Hai thiết bị thử độc lập:** Android D-AND và iPhone D-IOS. Không xem chúng là hai bên của cùng một upload trừ khi ca nói rõ; mỗi ca **reset server fixture và operation state**. Có hai cột kết quả tương ứng WorkManager và BGTaskScheduler/background URLSession.

| Tác vụ | Loại | Định nghĩa success |
|---|---|---|
| **SYNC-101** | Sync metadata và báo cáo đã persist, deferrable. | Backend commit đúng một lần và local state `Confirmed` sau ACK. |
| **CLEAN-201** | Dọn tệp tạm hết TTL, best-effort. | Không hiện dữ liệu hết TTL trong UI; physical cleanup khi scheduler cho cơ hội. |
| **MEDIA-301** | User yêu cầu tải video offline lớn, network transfer. | File/package đầy đủ, kiểm tra integrity, user/account hợp lệ; không chỉ enqueued. |

Các số dưới đây là **giả định bài tập**, không phải SLA của hệ điều hành:

- Android SYNC-101 dùng WorkManager `NetworkType.UNMETERED` khi user chọn Wi-Fi only.
- iOS SYNC-101 dùng local outbox và `BGAppRefreshTask` best-effort; nếu báo cáo có file lớn, dùng background URLSession riêng thay vì nhồi upload vào BGAppRefreshTask.
- Không có yêu cầu **hard deadline**; UI được phép nói “Đang chờ Wi-Fi/hệ thống”.
- Mốc thời gian của ca tính duration là **UTC**, nhưng có thể đánh giá theo clock giả điều khiển trong test.
- Server sử dụng idempotency key theo operation; cùng key/owner/revision trả cùng business receipt.

### 26.2. Các ca cần giải

| Ca | Tình huống | Điều cần xác minh |
|---|---|---|
| **C1 — Mạng đo cước** | Android queued `UNMETERED`, thiết bị chỉ có mobile metered. | Có nên chạy không? State đúng là gì? |
| **C2 — Mở lại Wi-Fi** | Sau C1 độc lập đã có Pending từ đầu, Wi-Fi unmetered trở lại. | Job có bắt buộc chạy ngay giây đầu không? |
| **C3 — Doze** | Android khóa màn rồi vào device idle; chưa thấy work chạy sau vài phút. | Có đủ kết luận BUG không? Đo gì thêm? |
| **C4 — Android force-stop** | User/ADB force-stop package sau khi local draft commit. | Kỳ vọng background job và recovery ra sao? |
| **C5 — Trước First Unlock** | Android reboot chưa unlock, DB thuộc credential-protected storage. | Worker có được đọc và upload payload không? |
| **C6 — Low Power Mode** | iPhone bật Low Power Mode, BGAppRefreshTask không chạy trong 20 phút. | PASS/FAIL và UI sao cho trung thực? |
| **C7 — BGTask expired** | iOS handler đang xử lý, OS gọi expiration. | Cần cancel/checkpoint/completion thế nào? |
| **C8 — iOS file locked** | Background URLSession/worker cần file được bảo vệ nhưng iPhone khóa. | Có được báo failed vĩnh viễn hoặc hạ file protection ngay không? |
| **C9 — Lost ACK** | Backend commit `OP-101`, nhưng client không nhận `R-101`. | Retry có tạo duplicate không? |
| **C10 — Account change** | A logout, B login trước callback SYNC-101. | Operation owner/receipt được xử lý ra sao? |
| **C11 — Cleanup delayed** | CLEAN-201 file hết TTL nhưng task vật lý chưa chạy. | API/UI có được trả file cũ không? |
| **C12 — Media large** | MEDIA-301 là tệp 300 MiB, user khóa máy khi chưa tải xong. | Nên chọn cơ chế nào trên Android/iOS? Có hứa hoàn tất ngay không? |
| **C13 — Deadline calculation** | Enqueue 08:00, worker bắt đầu 08:12, ACK 08:15, local Confirmed 08:15:10. | Tính queue wait, execution và end-to-end. |
| **C14 — Retry calculation** | Backoff base 30s, nhân 2, cap 30 phút, xét 4 attempts, bỏ jitter. | Bốn delay tính trước jitter là bao nhiêu? |
| **C15 — Hai scenes/jobs** | iPad hai scenes cùng nhấn sync REPORT-101 revision 5. | Cách tránh hai business commits? |
| **C16 — User force-quit iOS** | User cố ý swipe-away app, không có background relaunch trong ca thử. | Có được đánh dấu FailedPermanent hoặc Synced giả không? |

### 26.3. Yêu cầu nộp

1. Vẽ hai đường **UI → DB outbox → scheduler → backend ACK → repository Confirmed** cho Android/iOS.
2. Cho mỗi C1–C16, điền **state đúng**, **bất biến cần giữ**, **observable evidence** và **điều không được hứa**.
3. Giải thích khác biệt Android `force-stop` với OS kill, iOS `force-quit` với OS-initiated termination.
4. Cho C13, tính rõ đơn vị giây/phút và không đánh đồng `t_ack` với `t_done`.
5. Cho C14, tính backoff **trước jitter**, ghi rõ kết quả không phải deadline scheduler.
6. Lập **ma trận test ít nhất 8 ca** có WorkManager, BGTask, low power, lock, offline, account change và lost ACK.
7. Đề xuất telemetry chỉ chứa mã ca, loại sự kiện và timing — không ghi payload, file, token, vị trí.
8. Viết hai đoạn UX microcopy: **đang chờ điều kiện để đồng bộ** và **đã lưu trên thiết bị nhưng chưa được máy chủ xác nhận**.

### 26.4. Sản phẩm đầu ra

Bài làm gồm decision table, timeline C13, retry table C14, state machine, test matrix và mô tả dữ liệu kiểm chứng. Không cần chứng minh scheduler thực sự chạy qua tất cả ca nếu không có thiết bị thật; phân biệt **dự kiến** và **đã đo**. Các tình huống độc lập, **không được cộng dồn** requests, timelines hoặc backend receipts của các ca khác nhau.

## 27. Đáp án và hướng đối chiếu bài thực hành

### 27.1. Decision table C1–C16

| Ca | State/hành vi đúng | Bằng chứng và giới hạn |
|---|---|---|
| **C1** | `WaitingForConstraints` khi metered và user chọn `UNMETERED`. | WorkInfo + network actual type, DB draft còn; không gửi trái user choice. |
| **C2** | Khi Wi-Fi unmetered, job **eligible**, OS sẽ xét chạy. | Ghi `t_start` khi có, không áp deadline “trong giây đầu”. |
| **C3** | Không kết luận lỗi chỉ vì vài phút chưa chạy dưới Doze. | Quan sát `dumpsys deviceidle`, scheduler, battery, later retry và dữ liệu bền. |
| **C4** | Android force-stop là trạng thái package đặc biệt, không kỳ vọng job tự thức. | Sau user launch, khôi phục từ outbox; không làm mất REPORT-101. |
| **C5** | Tránh đọc credential-encrypted DB/keys trước First Unlock. | `UserManager.isUserUnlocked`/device test; defer và resume khi phù hợp. |
| **C6** | Không kết luận BUG khi BGAppRefreshTask chưa chạy trong 20 phút với Low Power Mode. | Pending được lưu, UX trung thực; đo OS behavior tự nhiên. |
| **C7** | Expiration → stop nhận work mới, cancel cooperative jobs, persist checkpoint, complete BGTask đúng semantics. | Không có double completion hoặc false server ACK. |
| **C8** | Payload/key unavailable lúc locked → `WaitingForUnlock`/deferred. | Không hạ protection tùy tiện; retry theo chính sách, file không bị xóa nhầm. |
| **C9** | Dùng cùng `IDEMP-101`/owner/revision để retry. | Backend chỉ một commit, trả `R-101` khi truy vấn/retry; client cập nhật Confirmed. |
| **C10** | Operation immutable owner A; không dùng token B hoặc ghi receipt vào catalog B. | Account/session generation + DB owner check ở trước commit. |
| **C11** | UI/API không trả dữ liệu hết TTL ngay, cleanup có thể chạy sau. | Query gate `expiresAt > now` và eventual purge metrics. |
| **C12** | Android dùng managed Media3/WorkManager/platform transfer tùy media; iOS background URLSession hoặc AVAssetDownloadURLSession nếu HLS. | Không hứa completion ngay; checksum/asset rights và state mới là tiêu chí. |
| **C13** | `L_queue = 12 phút`; `L_execution = 3 phút 10 giây`; `L_end-to-end = 15 phút 10 giây`. | `t_ack` là 08:15, còn `t_done` là 08:15:10; không gộp hai mốc. |
| **C14** | Delay trước jitter là **30s, 60s, 120s, 240s**. | Đó là policy giả lập, OS có thể delay thêm. |
| **C15** | Dùng stable operation/revision + DB claim/idempotency server, scenes quan sát canonical result. | Không có hai business commits, double-tap không làm duplicate revision. |
| **C16** | Không suy force-quit = server đã commit hay local failure terminal. | Giữ Pending/UnknownRemoteStatus và reconcile khi user mở lại. |

### 27.2. C13 — bảng timeline và tính duration

| Sự kiện | UTC | Khoảng so với mốc trước |
|---|---|---|
| `t_enqueue` | 08:00:00 | — |
| `t_start` | 08:12:00 | **12 phút** đợi scheduler |
| `t_ack` | 08:15:00 | **3 phút** thực hiện tới ACK |
| `t_done` | 08:15:10 | **10 giây** local transaction sau ACK |

\[
L_\text{queue}=12\times60=\boxed{720\text{ giây}},
\]
\[
L_\text{execution}=3\times60+10=\boxed{190\text{ giây}},
\]
\[
L_\text{end-to-end}=15\times60+10=\boxed{910\text{ giây}}.
\]

Trong bảng trên giả định `t_user = t_enqueue = 08:00:00` và việc persist đã hoàn tất trước enqueue. Nếu thực tế `t_user` và `t_enqueue` khác nhau, end-to-end phải tính từ `t_user` thật; bài không có dữ kiện trễ enqueue bổ sung nên không tự bịa.

### 27.3. C14 — backoff trước jitter

Theo công thức `delay(n) = min(1800, 30 × 2^(n-1))` giây trước jitter:

| Attempt `n` | Delay cơ sở (giây) | Đơn vị dễ đọc |
|---|---:|---|
| 1 | **30** | 30 giây |
| 2 | **60** | 1 phút |
| 3 | **120** | 2 phút |
| 4 | **240** | 4 phút |

**Không cộng các delay trên vào một deadline bảo đảm**: OS có thể trì hoãn việc giao CPU/network lâu hơn, kết nối có thể vẫn không đạt, user có thể hủy. Nếu cần tính tổng phần backoff của bốn lần trong một bài toán khác và cả bốn đều xảy ra, \(30+60+120+240=450\) giây; nhưng ở đây mỗi ca/attempt có trạng thái riêng và không được suy tổng này là thời gian hoàn tất chắc chắn.

### 27.4. Hai sơ đồ ownership

~~~mermaid
flowchart TD
    AU[Android UI] --> ADB[Room / Private outbox OP-101]
    ADB --> WM[WorkManager constraints + retry]
    WM --> API[Backend idempotency + ACK]
    API --> ADB
    ADB --> AUI[UI quan sát confirmed/pending]
    IU[iOS UI] --> IDB[SwiftData / SQLite outbox OP-101]
    IDB --> BG[BGTaskScheduler hoặc background URLSession]
    BG --> API
    API --> IDB
    IDB --> IUI[SwiftUI quan sát persisted result]
~~~

Android/iOS có cách thực thi khác nhau nhưng **đường sự thật cùng một nguyên tắc**: persisted operation + server ACK + repository commit. Không có nền tảng nào cho phép bỏ owner, version, idempotency hoặc quyền truy cập chỉ vì app đã nhận một callback.

### 27.5. Ví dụ telemetry an toàn

~~~text
case_code,platform,event,result,elapsed_ms
C1,android,constraints,waiting_unmetered,0
C3,android,device_idle,job_deferred,unknown
C7,ios,task_expiration,checkpoint_saved,125
C9,android,request_retry,same_receipt,980
C10,ios,account_switch,stale_operation_blocked,22
~~~

Đây là **dòng giả lập để học cú pháp**, không phải kết quả thiết bị thật. Với C3, `elapsed_ms=unknown` thể hiện chưa có mốc completion; **không biến thành 0**. Không ghi raw report text, audio, GPS, account credentials, token hoặc signed URLs.

### 27.6. Microcopy gợi ý

> **Đang chờ điều kiện để đồng bộ:** Báo cáo đã được lưu an toàn trên thiết bị này. Ứng dụng sẽ thử đồng bộ khi có kết nối và khi hệ thống cho phép. Bạn có thể mở lại màn hình này để kiểm tra trạng thái.

> **Chưa được máy chủ xác nhận:** Chúng tôi đã giữ bản nháp trên thiết bị, nhưng chưa nhận được xác nhận từ máy chủ. Chúng tôi sẽ kiểm tra lại trạng thái trước khi gửi tiếp để tránh tạo bản ghi trùng.

Đây là **mẫu UX chỉ phù hợp khi app thật có persistent local save và cơ chế retry/reconcile**. Nếu app không lưu được offline, không được nói đã lưu an toàn. Không hứa “tự động gửi ngay khi thiết bị được mở khóa” khi OS có thể vẫn trì hoãn.

### 27.7. Điểm đánh giá đề xuất

| Tiêu chí | Trọng số minh họa |
|---|---:|
| Phân biệt OS states và scheduler guarantees | 25% |
| Persistent outbox + ACK/idempotency/account integrity | 25% |
| Android/iOS background-specific behaviors | 20% |
| Thiết kế test có môi trường và evidence | 15% |
| UX, privacy, retries/power efficiency | 15% |

Các phần trăm là **rubric đào tạo**, không phải thang điểm được quy định bởi Android/Apple. Một kết quả test forced-run PASS **không thể thay** natural scheduling measurements khi yêu cầu đánh giá pin/lịch chạy thật.

## 28. Ba anti-pattern gây hao pin và sai kết quả

### 28.1. Polling network theo timer từng vài giây

~~~text
Sai:
  while(true) {
    GET /syncStatus
    delay(5_000)
  }

Đúng hướng:
  persist operation
  network/OS callback + suitable scheduler
  bounded retry/backoff
  update UI when foreground hoặc được phép
~~~

Một vòng lặp 5 giây không đảm bảo hoạt động dưới Doze/iOS suspension, đồng thời tốn radio/CPU nếu có. Dùng **event-driven + batching/backoff** và hiển thị trạng thái chưa sync khi không thể chạy.

### 28.2. Xóa báo cáo khi scheduler trả Failed

WorkManager `FAILED` hoặc iOS BGTask expiration có thể chỉ chứng minh **lần thử không hoàn tất**, không chứng minh local payload vô dụng. **Không xóa bản nháp/ảnh/âm thanh người dùng tạo** theo một lỗi retryable hoặc quota; giữ record và cho user giải quyết.

### 28.3. Dùng một FGS/audio/location session giả để giữ app sống

Bật microphone, audio playback im lặng, Always location hoặc FGS không có user-visible purpose chỉ nhằm vượt background restrictions là sai về kỹ thuật/pin/riêng tư và có thể vi phạm store policies. Cần đổi architecture hoặc điều chỉnh UX thay vì “giữ app thức bằng mọi giá”.

## 29. Các sai lầm phổ biến khi kiểm thử nền

| Sai lầm | Hậu quả | Hướng sửa |
|---|---|---|
| Xem `enqueue` như đã hoàn thành đồng bộ. | UI nói Synced dù server chưa nhận. | Persisted outbox + server ACK. |
| WorkManager `SUCCEEDED` được map thẳng thành server committed. | False success nếu Worker chưa đối chiếu receipt. | Business state riêng, verify ACK. |
| Đặt dữ liệu báo cáo trong `WorkManager Data`. | Lộ payload, vượt giới hạn metadata. | Opaque operation ID trỏ private DB. |
| Mọi việc đều dùng `PeriodicWorkRequest`. | Đòi timing chính xác, chạy vô ích. | Event-driven one-time work/constraints. |
| Cấu hình periodic 15 phút rồi yêu cầu chạy đúng phút 00, 15, 30, 45. | Lỗi chấm test theo hợp đồng không tồn tại. | Treat periodic as best-effort; soft deadline. |
| Dùng expedited work cho tất cả jobs. | Hết quota, không có ưu tiên thực sự. | Ưu tiên user-visible thực, fallback. |
| Dùng FGS chỉ để giữ process. | Hạn chế OS/FGS type/notification/privacy. | Chọn đúng task mechanism. |
| Khởi chạy FGS từ background mà không xét OS/target. | Start-not-allowed/security failure. | Test đúng restrictions và exceptions. |
| Giả định camera/mic while-in-use granted = nền được dùng. | Privacy/permission lỗi, crash. | Check foreground/session/FGS type. |
| Giả định Doze bắt đầu ngay khi khóa màn. | Kết luận test sai. | Quan sát actual deviceidle state. |
| Dùng force-idle test rồi báo timing “tự nhiên”. | Không thể suy scheduler behavior. | Tách forced vs natural runs. |
| Thử lúc cắm USB/debugger làm máy luôn thức. | Pin/idle numbers lệch. | Test natural untethered khi cần. |
| Đặt standby bucket rare và cho rằng mọi OEM giống nhau. | Quotas/behavior khác release. | Ghi OS/OEM/actual bucket. |
| `settings put global low_power 1` exit 0 được coi là Saver ON. | Ca không thực sự kích điều kiện. | Xác minh state bằng UI/dumpsys. |
| Kết thúc Activity coi như force-stop package. | Hiểu nhầm lifecycle. | Test Back, background, OS kill, force-stop riêng. |
| Android force-stop rồi chờ job chạy tự động để PASS. | Trái stopped-package semantics. | Reopen app/reconcile, không hứa auto start. |
| Đặt credentials trong device-protected storage chỉ để chạy trước unlock. | Tăng nguy cơ lộ data. | Defer tới unlock, chọn protection đúng. |
| Worker không kiểm tra `isUserUnlocked`/key availability. | Crash hoặc mất dữ liệu khi reboot lock. | Đánh giá storage access và retry. |
| Retry 401/403 vô hạn. | Tốn pin/network, khóa tài khoản. | Phân loại auth/business errors. |
| Retry network 5 giây không jitter/budget. | Thundering herd/hao pin. | Exponential backoff + jitter, server Retry-After. |
| Cancel coroutine được coi server rollback. | Duplicate/reconciliation bug. | Idempotency + conditional state. |
| Server commit rồi ACK mất => gửi operation với key mới. | Hai báo cáo trùng. | Giữ stable idempotency key. |
| Bắt đầu upload trên account B cho operation A. | Rò dữ liệu và unauthorized write. | Immutable owner/token check. |
| Dùng current ViewModel state làm pending queue. | Process death làm mất yêu cầu. | Persistent repository. |
| SwiftUI `onDisappear` xóa tất cả transfers. | Hủy download user đã chọn. | Playback UI owner khác transfer owner. |
| iOS BGTask earliestBeginDate được xem là deadline. | UX hứa sai. | Scheduler discretionary; quan sát thực. |
| iOS BGTask handler không xử lý expiration. | App bị kết thúc giữa write, state corrupt. | Cancel/checkpoint và complete theo contract. |
| `setTaskCompleted(success:true)` ngay khi handler bắt đầu. | False success. | Sau actual task outcome/persist. |
| iOS BGTask simulation hook được coi như OS scheduling test. | Không chứng minh thực tế pin/latency. | Natural device runs riêng. |
| BGAppRefreshTask dùng làm HTTP upload video hàng GB. | Budget không phù hợp, dừng giữa chừng. | Background URLSession/file transfer. |
| iOS background transfer giữ temp URL sau delegate. | File tạm mất, không commit asset. | Move/copy ngay, verify. |
| User force-quits app nhưng app nói “server đã nhận”. | Không có ACK. | Reconcile khi reopen, trạng thái Pending/Unknown. |
| Device locked coi như mọi file/key luôn đọc được. | Data Protection/Keychain access fail. | First Unlock/protection test riêng. |
| Low Power Mode được coi như mọi background work đều bị cấm. | Sai phân loại theo task type. | Phân biệt refresh/transfer/audio/location. |
| Test thiếu scenario “server committed, ACK lost”. | Không phát hiện duplicate writes. | Server fixture có dedupe/receipt. |
| Test chỉ quan sát UI spinner. | Không biết scheduler/backend state. | DB + WorkInfo/BGTask + server receipt + logs an toàn. |
| Log request body, token, GPS để debug. | Privacy leak trong telemetry. | Event/category/timing only. |
| Dùng dữ liệu thật để test low-battery/background. | Rủi ro riêng tư, tác vụ thật bị ảnh hưởng. | Test accounts/payload giả và môi trường riêng. |
| Không restore Wi-Fi/Battery Saver/standby sau ADB test. | Ca sau bị nhiễu. | Cleanup và revalidate initial state. |
| Dùng một kết quả device/emulator để tuyên bố toàn bộ Android/iOS. | Overgeneralization. | Nhiều version/OEM/thiết bị thật + confidence. |

## 30. Checklist cho code review và phát hành

### 30.1. Xác định yêu cầu và cơ chế

- [ ] Mỗi task có **mục đích** (sync/cleanup/download/media/location) và **kết quả bền vững** cần bảo toàn.
- [ ] Có phân biệt **hard deadline / soft deadline / event-driven / best-effort**.
- [ ] Chọn scheduler/transfer/media-specific API đúng nhiệm vụ, không dùng FGS hoặc audio trick để giữ app sống.
- [ ] Không hứa periodic BGTask/WorkManager chạy chính xác mỗi N phút.
- [ ] User choice như Wi-Fi only, charging only, cancel được tôn trọng.
- [ ] Tài nguyên camera/mic/location không bị tự bật khi user không có intent/permission phù hợp.
- [ ] Có lựa chọn UX khi tác vụ chậm, đợi unlock, đợi login hoặc bị OS trì hoãn.

### 30.2. Local state và server

- [ ] Payload/draft được persist trước enqueue, không chỉ RAM.
- [ ] Scheduler input dùng operation ID mờ, không chứa token/nội dung nhạy cảm.
- [ ] Operation lưu owner/account, revision, createdAt, lastAttempt và stable idempotency key.
- [ ] Work retry đọc lại nguồn sự thật trong repository; không dùng current UI account ngầm.
- [ ] Server có dedupe/idempotency contract cho operation có thể retry.
- [ ] Server ACK/receipt được đối chiếu trước khi local state thành Confirmed.
- [ ] Có giải pháp khi server commit rồi mất ACK.
- [ ] DB transaction/claim ngăn hai workers/scenes xử lý đồng thời không kiểm soát.
- [ ] Logout/account switch invalidates operations đúng scope, không commit sang account mới.
- [ ] Process death/reboot/restore có reconciliation chứ không dựa vào in-memory objects.
- [ ] Không xóa local-only bản nháp do lỗi retryable/OS deferred.

### 30.3. Android WorkManager

- [ ] Dùng `OneTimeWorkRequest`/`PeriodicWorkRequest` và constraints đúng use case.
- [ ] Hiểu periodic work tối thiểu và không được coi interval là deadline.
- [ ] `ExistingWorkPolicy`/unique work có policy rõ, không enqueue trùng do rotation/double-tap.
- [ ] Worker phân loại retry/terminal errors, không lặp vô hạn.
- [ ] Expedited policy có fallback đúng quota.
- [ ] WorkInfo/UI domain status mapping không nhầm `SUCCEEDED` với server committed.
- [ ] Long-running/foreground worker có notification/FGS type, OS/target rules đúng.
- [ ] Test Doze, App Standby, Battery Saver và actual network constraints.
- [ ] Test Android 12+ FGS restrictions và while-in-use permissions khi liên quan.
- [ ] Test OS-initiated kill và **force-stop** như hai trường hợp khác nhau.
- [ ] Test screen lock after first unlock và reboot before first unlock.
- [ ] Không bắt app dùng device-protected storage cho dữ liệu nhạy cảm không cần thiết.
- [ ] ADB debug commands được cleanup, không dùng kết quả forced job làm natural benchmark.

### 30.4. iOS/iPadOS

- [ ] BGTask identifiers được register/khai báo đúng App lifecycle và Info.plist.
- [ ] `earliestBeginDate` là earliest consideration time, không phải execution deadline.
- [ ] BGAppRefreshTask/BGProcessingTask loại phù hợp, `requiresNetworkConnectivity`/`requiresExternalPower` không thừa.
- [ ] Handler có cancellation/expiration, checkpoint và task completion chính xác.
- [ ] Simulator/Xcode task launch test tách khỏi natural device runs.
- [ ] Low Power Mode và Background App Refresh setting được ghi/test riêng.
- [ ] Background URLSession dùng stable identifier, persisted task mapping và delegate handlers đúng.
- [ ] Upload/download file-based payload phù hợp API, temp downloads được move đúng thời điểm.
- [ ] Không hứa relaunch after force-quit; khi reopen reconcile repository/backend.
- [ ] File Protection/Keychain accessibility khi locked/First Unlock được kiểm tra.
- [ ] Audio/location Background Modes chỉ dùng cho đúng user-intended feature.
- [ ] iPad multi-scene không tạo duplicate operation hoặc đổi owner sai.

### 30.5. Năng lượng, mạng và bảo mật

- [ ] Retry exponential backoff + jitter/budget, tôn trọng `Retry-After`.
- [ ] Không polling vài giây hoặc giữ wake lock vô hạn để vượt OS restrictions.
- [ ] Có batching/priority, giảm prefetch khi Low Power Mode/Battery Saver nếu hợp lý.
- [ ] Large media transfers dùng engine phù hợp thay vì nhồi vào short refresh task.
- [ ] Thiết bị khóa không làm lộ file/key/payload qua log/notification.
- [ ] Network URL/token/auth được bảo vệ và không forward sang host không tin cậy.
- [ ] Storage-pressure errors không xóa draft hoặc báo Completed giả.
- [ ] Telemetry chỉ gồm event/result/timing/case ID tối thiểu với retention policy.
- [ ] Android/iOS background usage và permission/capabilities tuân chính sách app store hiện hành.

### 30.6. Test evidence

- [ ] Mỗi ca có thiết bị, OS/build, app target/deployment version, pin, sạc, mạng, lock state và app state.
- [ ] Có mode tag `forced_execution` hoặc `natural_scheduler`.
- [ ] Không kết luận idle thực chỉ từ screen off, không kết luận Saver ON chỉ từ command exit 0.
- [ ] Xác nhận outbox bytes, scheduler attempt, server commit và local receipt độc lập.
- [ ] Có test lost ACK, duplicate start, account switch và user cancellation.
- [ ] Test Direct Boot/First Unlock hoặc iOS file protection khi sản phẩm cần lock-screen background.
- [ ] Test process kill, user force-stop/force-quit, app reopen và backup restore.
- [ ] Có test dữ liệu hết TTL bị chặn ngay dù cleanup trì hoãn.
- [ ] Dùng fixture giả, không ghi raw báo cáo/ảnh/GPS của người thật trong logs.
- [ ] Sau test, trạng thái mạng/pin/standby được reset để không nhiễu ca sau.

## 31. Câu hỏi tự kiểm tra và đáp án gợi ý

### 31.1. Câu hỏi

**Câu 1.** Tại sao app ở background không đồng nghĩa process đã bị kill?

**Câu 2.** Màn hình bị khóa có đủ để kết luận Android đã vào Doze hoặc iOS đã suspend không?

**Câu 3.** Phân biệt Android OS-initiated process kill và user `force-stop`.

**Câu 4.** Phân biệt iOS user force-quit và OS-initiated termination khi nói tới background relaunch.

**Câu 5.** `enqueue` WorkManager thành công có chứng minh server đã nhận báo cáo không?

**Câu 6.** WorkManager `SUCCEEDED` có đồng nghĩa business operation `Confirmed` không?

**Câu 7.** Tại sao dữ liệu quan trọng phải persist trước khi scheduler được gọi?

**Câu 8.** `OneTimeWorkRequest` và `PeriodicWorkRequest` khác gì? Periodic 15 phút có bảo đảm chạy đúng mỗi 15 phút không?

**Câu 9.** Khi user chọn Wi-Fi only mà máy đang dùng mobile metered, job chờ có phải FAIL không?

**Câu 10.** Doze, App Standby Buckets và Battery Saver khác nhau thế nào?

**Câu 11.** `Expedited work` có vượt mọi Android quotas không?

**Câu 12.** Vì sao FGS không phải giải pháp cho mọi background sync?

**Câu 13.** Android while-in-use location/camera/mic permission có bảo đảm resource được dùng khi app khởi FGS từ background không?

**Câu 14.** Khi Android dùng `am force-stop`, vì sao không chấm FAIL nếu work không tự chạy ngay?

**Câu 15.** Test `dumpsys deviceidle force-idle` chứng minh điều gì và không chứng minh điều gì?

**Câu 16.** Khóa màn sau khi từng unlock khác gì reboot chưa First Unlock với Android storage?

**Câu 17.** `BGAppRefreshTaskRequest.earliestBeginDate` có ý nghĩa gì?

**Câu 18.** `BGAppRefreshTask` và `BGProcessingTask` khác background URLSession ra sao?

**Câu 19.** iOS Low Power Mode có đồng nghĩa mọi background transfer/audio/location đều bất khả thi không?

**Câu 20.** BGTask expiration handler cần làm gì?

**Câu 21.** Một BGTask được chạy qua debugger simulation hook có chứng minh OS thường tự chạy lúc đó không?

**Câu 22.** Vì sao một background URLSession download temporary file phải được move/copy kịp thời?

**Câu 23.** Tại sao upload một file lớn trên iOS nên cân nhắc file-based background URLSession thay vì BGAppRefreshTask đọc toàn bộ `Data`?

**Câu 24.** Thiết bị khóa, có mạng nhưng file được bảo vệ không đọc được. Worker nên xử lý ra sao?

**Câu 25.** Khi server đã commit nhưng client mất ACK, có nên tạo idempotency key mới cho retry không?

**Câu 26.** Hai scenes hoặc workers cùng xử lý OP-101, cách nào chống duplicate business effect?

**Câu 27.** Account A logout, B login, callback của A về muộn. Có thể dùng current account B để ghi receipt không?

**Câu 28.** Cho `t_enqueue=08:00`, `t_start=08:12`, `t_done=08:15:10`. Queue wait và execution duration là bao nhiêu?

**Câu 29.** Backoff cơ sở 30 giây, nhân đôi mỗi lượt, cap 30 phút. Bốn lượt đầu trước jitter là bao nhiêu?

**Câu 30.** Nêu bốn trường log/metric để kiểm thử nền mà không làm lộ nội dung báo cáo.

### 31.2. Đáp án gợi ý

1. App rời foreground nhưng process có thể còn RAM/chạy một số code hoặc bị suspend/được OS cho task hợp lệ; không đồng nhất lifecycle UI và process.
2. Không. Android screen off chưa chắc deep Doze; iOS lock không tự nói tất cả tasks bị suspend. Phải quan sát trạng thái thực và loại công việc.
3. OS kill không phải stopped-package state; user force-stop đặc biệt ảnh hưởng jobs/alarms/broadcasts cho tới khi app được phép kích hoạt lại.
4. iOS có thể relaunch cho một số event sau OS-initiated termination; không hứa hành vi đó sau user force-quit.
5. Không. `enqueue` là scheduler state, server ACK mới là kết quả business.
6. Không mặc định. Worker trả success theo code; repository phải xác minh receipt/commit.
7. Vì process/OS có thể dừng trước/during enqueue; outbox persisted là nguồn khôi phục không mất user data.
8. One-time là một attempt chain, periodic lặp best-effort với interval/flex; **15 phút không là deadline**.
9. Không nếu policy yêu cầu unmetered. Waiting là behavior đúng, cần UX phản ánh.
10. Doze là device idle power state; Standby Buckets là phân nhóm app usage/quotas; Battery Saver là power-saving policy người dùng/OS, tác động có thể giao nhau.
11. Không. Expedited chịu quota và fallback policy, không phải bypass mọi restrictions.
12. FGS chỉ cho user-visible jobs hợp lệ, có types/permissions/notifications, start restrictions và limits; sync thường phù hợp deferred scheduler.
13. Không. While-in-use restrictions và background FGS rules còn phụ thuộc Android/target/context.
14. `force-stop` ngăn nhiều đường tự chạy; test đúng là khôi phục sau user launch và outbox không mất.
15. Chứng minh app xử lý một trạng thái idle bị cưỡng bức; không chứng minh timing/maintenance windows của OS natural idle.
16. Credential-encrypted storage có thể chưa khả dụng trước First Unlock; after-unlock lock state khác, cần test keys/storage separately.
17. Là thời điểm sớm nhất OS có thể **xem xét** chạy, không phải mốc bắt buộc.
18. BGAppRefresh/Processing là thời gian task do OS cấp để xử lý; background URLSession dành cho file transfer do OS-managed networking, không nên nhồi file lớn vào short refresh.
19. Không. Các loại task/background modes có điều kiện khác nhau; Low Power Mode ảnh hưởng scheduling/activity, không phải một Boolean “tất cả tắt”.
20. Cancel work hợp tác, persist checkpoint, tránh bắt đầu việc mới và hoàn tất task theo API đúng một lần sau cleanup.
21. Không. Debug simulation test handler logic, natural scheduler test riêng trên device.
22. Temporary URL có vòng đời ngắn thuộc URLSession; không move kịp thời thì asset có thể bị xóa, không còn file để verify.
23. Vì `Data` lớn tốn RAM và BGAppRefreshTask có limited budget; background file-based transfer phù hợp hơn theo OS contract.
24. `WaitingForUnlock`/defer, giữ payload bền, không bỏ bảo vệ key/file chỉ để background sync trôi qua.
25. Không. Retry cùng key/owner/revision để server trả same receipt và ngăn duplicate.
26. Local DB claim/lease hoặc single canonical operation, cùng idempotency key và server dedupe.
27. Không. Operation immutable owner A, token/receipt không được chuyển sang B; áp logout policy.
28. Queue wait **12 phút** (720 giây); execution **3 phút 10 giây** (190 giây).
29. **30s, 60s, 120s, 240s** trước jitter, không là deadline OS.
30. Ví dụ `testCaseId, platformOsVersion, networkPowerLockState, eventType/resultType, elapsedMs, opaque operationId`. Không cần raw payload, token, URL hay account ID thực.

## 32. Tổng hợp lựa chọn cơ chế và chiến lược kiểm thử

### 32.1. Decision flow

~~~mermaid
flowchart TD
    START[Công việc cần làm] --> USER{Phải diễn ra ngay theo thao tác hiện tại?}
    USER -->|Có, ngắn và gắn màn| UI[UI-scoped async; cancel theo owner]
    USER -->|Có, kéo dài/user-visible| SPECIAL{Có API chuyên biệt?}
    SPECIAL -->|Media / file transfer| TRANSFER[Media session / DownloadService / background URLSession]
    SPECIAL -->|Location và sensor| OSRULE[Permission + background mode/FGS type + user intent]
    SPECIAL -->|Không| USERWORK[Foreground/long-running mechanism hợp lệ, có giới hạn]
    USER -->|Không, trì hoãn được| PERSIST[Persist outbox và state trước]
    PERSIST --> PLATFORM{Nền tảng?}
    PLATFORM -->|Android| WORK[WorkManager constraints, retry, standby behavior]
    PLATFORM -->|iOS| BG[BGTaskScheduler / app foreground reconciliation]
    WORK --> CHECK[Kiểm tra OS limits, lock, network, power]
    BG --> CHECK
    TRANSFER --> CHECK
    USERWORK --> CHECK
    OSRULE --> CHECK
    UI --> CHECK
    CHECK --> VALIDATE[Idempotency, owner, ACK, cleanup]
    VALIDATE --> TEST[Unit + forced-state + natural-device tests]
~~~

Sơ đồ không nói “mọi tác vụ user-visible đều phải có foreground service”; phải chọn cơ chế theo use case và điều kiện nền tảng. Quan trọng nhất là **không dùng short periodic refresh để giả lập streaming/video playback hoặc thu GPS liên tục**.

### 32.2. Bảng đánh đổi chính

| Ưu tiên sản phẩm | Cách kiến trúc cần ưu tiên | Điều kiện không thể bỏ qua |
|---|---|---|
| Không mất báo cáo offline | Durable local DB + outbox + server idempotency. | Disk full, process death, account switch, lost ACK. |
| Dùng ít pin | Deferred jobs với constraints/batching/backoff. | Không polling vô hạn, Battery Saver/Low Power Mode test. |
| Chạy càng sớm càng tốt khi user vừa yêu cầu | Start foreground nếu có thể, expedited/transfer APIs khi đủ điều kiện. | Quota, app state, user-visible UX; không hứa cứng. |
| Tải file lớn khi app rời màn | Media/download/background transfer pipeline. | Resume/asset integrity, credential access, OS restrictions. |
| Phát audio khi khóa màn | Media session/background audio được cấp đúng mục đích. | Audio focus, interruptions, privacy, lock controls. |
| Dọn file hết hạn | Query chặn expired ngay + deferred physical cleanup. | Không phụ thuộc job chạy đúng giây. |
| Hoạt động khi reboot chưa unlock | Chỉ use case thật sự có Direct Boot/appropriate data protection path. | Không chuyển secrets sang storage yếu để đạt deadline. |

### 32.3. Ba điều cần báo cho người dùng cuối

1. **Đã lưu trên thiết bị:** bản nháp có thể sử dụng offline ngay cả khi job nền bị trì hoãn.
2. **Chờ đồng bộ / đang thử lại:** chưa có server ACK, có thể do mạng, pin, lịch OS, xác thực hoặc file availability.
3. **Đã đồng bộ:** backend đã xác nhận và local repository đã ghi receipt, không chỉ vì worker/task chạy xong.

Khi UI phân biệt ba trạng thái này, ứng dụng có thể **trung thực** về giới hạn background của Android/iOS mà vẫn bảo đảm công việc của người dùng.

## 33. Tài liệu tham khảo, phạm vi API và kết luận

### 33.1. Android — WorkManager, Doze, App Standby, foreground services

- [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager) — persistent background work, scheduling và constraints.
- [Android Developers — WorkManager: Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work) — one-time, periodic, network requirements và backoff.
- [Android Developers — WorkManager: Manage work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work) — query/cancel/observe work.
- [Android Developers — Testing WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing) — test drivers và worker tests.
- [Android Developers — Optimize for Doze and App Standby](https://developer.android.com/training/monitoring-device-state/doze-standby) — device idle, maintenance, standby buckets và thử nghiệm.
- [Android Developers — Background work restrictions](https://developer.android.com/develop/background-work/background-tasks/background-optimizations) — power/battery/task constraints.
- [Android Developers — Foreground services overview](https://developer.android.com/develop/background-work/services/fgs) — service types, user-visible tasks và API.
- [Android Developers — Restrictions on starting foreground services from background](https://developer.android.com/develop/background-work/services/fgs/restrictions-bg-start) — hạn chế Android hiện đại, ngoại lệ có điều kiện.
- [Android Developers — Foreground service timeouts](https://developer.android.com/develop/background-work/services/fgs/timeout) — time-limit behavior theo service type/release.
- [Android Developers — Schedule alarms](https://developer.android.com/develop/background-work/services/alarms/schedule) — `AlarmManager` và exact alarm restrictions.
- [Android Developers — Support Direct Boot](https://developer.android.com/privacy-and-security/direct-boot) — device-protected vs credential-protected storage.
- [Android Developers — Battery optimization](https://developer.android.com/develop/background-work/background-tasks/background-optimizations) — chính sách pin và giới hạn power.
- [Android Developers — Background location](https://developer.android.com/develop/sensors-and-location/location/background) — vị trí nền, permission và user-facing intent.

### 33.2. Apple — BGTaskScheduler, background transfers và năng lượng

- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks) — task framework và capabilities.
- [Apple Developer — BGTaskScheduler](https://developer.apple.com/documentation/backgroundtasks/bgtaskscheduler) — registration, scheduling và app lifecycle.
- [Apple Developer — BGAppRefreshTaskRequest](https://developer.apple.com/documentation/backgroundtasks/bgapprefreshtaskrequest) — refresh requests và `earliestBeginDate`.
- [Apple Developer — BGProcessingTaskRequest](https://developer.apple.com/documentation/backgroundtasks/bgprocessingtaskrequest) — processing tasks, external power/network conditions.
- [Apple Developer — Background execution](https://developer.apple.com/documentation/backgroundtasks/choosing-background-strategies-for-your-app) — chọn cơ chế theo nhu cầu và resource.
- [Apple Developer — URLSession](https://developer.apple.com/documentation/foundation/urlsession) — background configuration, network tasks và delegates.
- [Apple Developer — Downloading files in the background](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background) — background download/reattachment/temporary file.
- [Apple Developer — URLSessionDownloadDelegate](https://developer.apple.com/documentation/foundation/urlsessiondownloaddelegate) — xử lý downloaded file và callbacks.
- [Apple Developer — ProcessInfo.isLowPowerModeEnabled](https://developer.apple.com/documentation/foundation/processinfo/islowpowermodeenabled) — trạng thái Low Power Mode.
- [Apple Developer — Managing your app's life cycle](https://developer.apple.com/documentation/uikit/managing-your-app-s-life-cycle) — scene/app/process state.
- [Apple Developer — Protecting data using on-disk encryption](https://developer.apple.com/documentation/security/protecting_data_using_on-disk_encryption) — file protection và Data Protection.
- [Apple Developer — Keychain Services](https://developer.apple.com/documentation/security/keychain-services) — key/token accessibility.
- [Apple Developer — AVAudioSession](https://developer.apple.com/documentation/avfaudio/avaudiosession) — background audio session và interruptions theo use case.

### 33.3. Store policy, quyền truy cập và kiểm thử

- [Google Play — User Data policy](https://support.google.com/googleplay/android-developer/answer/10144311) — privacy, data access và disclosure.
- [Google Play — Background location policy](https://support.google.com/googleplay/android-developer/answer/9799150) — giới hạn xin quyền location nền.
- [Apple — App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/) — giới hạn background capabilities và transparency.
- [Android Developers — Test Doze and App Standby](https://developer.android.com/training/monitoring-device-state/doze-standby#testing_doze_and_app_standby) — cách giả lập/kiểm tra power state.
- [OWASP MASVS](https://mas.owasp.org/MASVS/) — bảo vệ storage/network/secrets trong app di động.

### 33.4. Phạm vi của mã và các giả định

- **Các code blocks chỉ minh họa**, không phải project hoàn chỉnh. Cần dependencies/Gradle/SPM, imports, WorkManager WorkerFactory/DI, BGTask registration/Info.plist, Swift concurrency/actor correctness, Android Manifest/service types, thông báo, DB transactions, auth refresh và handling lỗi đầy đủ mới sử dụng production.
- Các API và ràng buộc thay đổi theo **Android OS, targetSdkVersion, WorkManager release, iOS deployment target, Xcode version, background modes và chính sách store**. Trước release phải kiểm tra tài liệu SDK hiện hành, đặc biệt foreground-service quotas/timeouts, expedited work và iOS scheduling.
- `SYNC-101`, `CLEAN-201`, `MEDIA-301`, `REPORT-101`, `OP-101`, `IDEMP-101`, `R-101`, hai tài khoản A/B, các mốc 08:00/08:12/08:15, giả định 15 phút và backoff base 30 giây đều là **dữ kiện đào tạo**, không phải benchmark hay SLA mặc định.
- Lệnh ADB chỉ dùng cho **thiết bị thử** có quyền; kết quả phụ thuộc OS/build. Giả lập Doze, standby, network, Battery Saver là công cụ debug, **không chứng minh toàn bộ hành vi tự nhiên**. Cần giữ kết quả actual-device/natural runs riêng.
- Bài không hướng dẫn vượt quyền location/camera/microphone hoặc đánh lừa OS để chạy nền. Chỉ yêu cầu tiếp tục công việc thật sự phù hợp UX, quyền riêng tư và chính sách OS.
- Đây là **STEP 4 — soạn bài kiến thức**; chưa chạy Content QA STEP 6, chưa biên dịch Kotlin/Swift hay đo battery/scheduler trên thiết bị thực.

### 33.5. Sáu điều phải thuộc

1. **Persist trước schedule:** dữ liệu người dùng và operation state phải sống qua process death.
2. **Scheduler ≠ deadline:** WorkManager/BGTask/Doze/Low Power/lock có thể khiến job chờ; chờ không tự là lỗi.
3. **Owner + idempotency:** mọi retry/callback cần đúng account, revision và key; lost ACK không được tạo server duplicate.
4. **Power policy tôn trọng:** không polling nhanh, giữ wake lock/FGS vô hạn hay dùng permission nền không cần thiết.
5. **Lock và First Unlock khác nhau:** cần xét keys/files/Direct Boot/Data Protection, không chỉ trạng thái mạng.
6. **Test hai tầng:** kiểm tra logic bằng fake/forced event và đo scheduler tự nhiên trên thiết bị thật, ghi đầy đủ môi trường.

**Kết luận:** kiểm thử tác vụ nền không phải cố chứng minh ứng dụng luôn chạy khi khóa màn. Trên Android, **WorkManager, Doze, App Standby Buckets, Battery Saver, foreground-service restrictions và Direct Boot** cùng quyết định khi nào công việc có thể thực thi; trên iOS, **BGTaskScheduler, background URLSession, Low Power Mode, file protection và OS suspension** tạo ra những điều kiện riêng. Một ứng dụng di động đáng tin cần **lưu dữ liệu và ý định công việc trước**, lên lịch theo điều kiện phù hợp, retry có giới hạn, xác nhận kết quả bằng **server ACK**, khôi phục sau gián đoạn và không lẫn quyền tài khoản. Khi test tách **correctness** khỏi **scheduling latency**, phân biệt force-stop với OS kill, simulated với natural state, cùng đo trên thiết bị thật mà không làm rò dữ liệu, nhóm phát triển sẽ bảo đảm tiến độ công việc trong giới hạn hệ điều hành mà vẫn giữ pin và quyền riêng tư của người dùng.

