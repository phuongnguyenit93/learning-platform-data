# Hiểu quyền quyết định lịch chạy của hệ điều hành

Khi người dùng rời ứng dụng, điện thoại không biến thành một máy chủ luôn chạy code theo lịch riêng của từng app. Android và iOS phải chia sẻ CPU, mạng, pin, bộ nhớ và trạng thái thiết bị giữa nhiều ứng dụng. Vì vậy, việc app **đăng ký một tác vụ**, đặt thời điểm sớm nhất và khai báo điều kiện mạng **khác hẳn** với việc hệ điều hành **thực sự cho chạy lúc đó**. Một bộ đồng bộ gửi “làm việc lúc 08:00” có thể chỉ được chạy sau khi có mạng, pin/thermal phù hợp hoặc người dùng mở app; thậm chí không có lần thực thi nào trong khoảng mong muốn.

Bài thuộc chương **Tác vụ nền** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến, công việc nền và quyết định giữa hướng native với đa nền tảng. Chủ đề trực tiếp là **quyền quyết định lịch chạy của hệ điều hành**, không phải cách ép ứng dụng hoạt động 24/7.

**Kết luận quan trọng ngay từ đầu:** WorkManager, JobScheduler, BGTaskScheduler và các API tương tự giúp app mô tả **công việc có thể trì hoãn**; chúng **không** cấp cho ứng dụng quyền tự quyết chạy đúng từng phút hoặc duy trì tiến trình bất tử. Một thiết kế đáng tin phải hoạt động đúng ngay cả khi OS chạy tác vụ muộn, ngắt giữa chừng, chạy lại hoặc chưa chạy.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **ý định nghiệp vụ**, **hàng đợi bền vững**, **yêu cầu lịch chạy** và **lần thực thi thực tế** do OS cấp.
2. Giải thích tại sao mạng, pin, Doze, App Standby, Low Power Mode, thermal, background restrictions, quota, force-stop/force-quit và quyền người dùng ảnh hưởng tới công việc nền.
3. Phân biệt **earliest/initial delay**, **periodic interval**, **backoff**, **deadline nghiệp vụ** và **SLA**; không suy “đã đăng ký” thành “sẽ chạy đúng giờ”.
4. Chọn công cụ Android phù hợp: WorkManager/JobScheduler cho deferred persistent work; foreground service cho tác vụ cần làm ngay và hiển thị đúng quy tắc; AlarmManager/exact alarm cho những trường hợp lịch chính xác thực sự hợp lệ.
5. Chọn công cụ iOS phù hợp: BGAppRefreshTask/BGProcessingTask cho cơ hội làm mới/xử lý nền; background URLSession cho transfer file đủ điều kiện; xử lý các background modes chuyên biệt đúng phạm vi.
6. Xây quy trình đồng bộ offline-first **local transaction + outbox + idempotent retry + backend receipt**, không mất dữ liệu vì tác vụ chưa được OS chạy.
7. Xử lý worker bị hủy/timeout, process death, chạy trùng, đổi tài khoản, backend commit nhưng ACK mất và quá hạn nghiệp vụ một cách trung thực.
8. Đặt test trên Android/iOS thiết bị thật, đo **eligibility delay, actual start, run duration, outcome** mà không khẳng định trước các thời điểm OS sẽ chọn.

## 2. Tình huống xuyên suốt: Nhật ký hiện trường đồng bộ khi rảnh tài nguyên

Ứng dụng **Nhật ký hiện trường** cho kỹ thuật viên tạo ghi chú và ảnh đính kèm khi mất mạng. Người dùng có thể nhập và bấm **Lưu trên thiết bị**; đồng bộ lên server là một tác vụ riêng. Nếu đóng app lúc 08:00 và điện thoại đang offline, app **vẫn phải giữ ghi chú**, không báo “Đã đồng bộ” chỉ vì đã xếp lịch worker.

### 2.1. Fixture độc lập dùng trong bài

Tình huống giả định để giảng giải, **không phải số liệu vận hành đo được**:

| Thuộc tính | Giá trị giả định | Ý nghĩa |
|---|---|---|
| Tài khoản | `accountScope = test-A` | Các operation và file gắn chủ sở hữu |
| Ghi chú | `noteId = CV-061` | Một bản nháp đã được lưu local |
| Thời điểm user lưu | `T0 = 08:00` giờ địa phương trong một ngày thử | Không phải lịch OS được cam kết |
| Outbox | 4 operation `OP-101..OP-104` | Mỗi operation có ID ổn định |
| Network lúc T0 | Không có mạng | Worker yêu cầu mạng có thể chưa đủ điều kiện |
| Tại T1 | Thiết bị có mạng trở lại lúc 08:20 | **Có mạng** chưa chắc OS chạy ngay |
| OS cấp lượt chạy minh họa | 08:27 | Giá trị giả định của một lần test, không phải quy luật |
| Server commit `OP-102` | Thành công nhưng response ACK bị mất | Client phải giữ `ACK_UNKNOWN` và reconcile |
| User mở app | 09:00 | Có thể khởi động đồng bộ có điều kiện khi app foreground |

**Các thời điểm chỉ nhằm minh họa**: ta không có cơ sở hứa WorkManager sẽ chạy sau 7 phút kể từ khi mạng trở lại hay iOS sẽ cấp lượt chạy trong 27 phút. Một máy khác có thể chạy sớm hơn, muộn hơn hoặc chưa chạy.

### 2.2. Dữ liệu app cần phân biệt

| Trạng thái | Ý nghĩa đúng | Không có nghĩa |
|---|---|---|
| `SAVED_LOCAL` | Nội dung đã được lưu bền vững trên thiết bị | Server đã nhận |
| `PENDING_SYNC` | Có ý định đồng bộ chờ xử lý | OS đã bắt đầu worker |
| `WORK_SCHEDULED` | Đã gửi request lịch thành công | Có bảo đảm bắt đầu lúc 08:00 |
| `WAITING_CONSTRAINTS` | Chưa đủ điều kiện chạy ở thời điểm đang xét | Operation bị lỗi dữ liệu |
| `RUNNING` | OS hiện cấp cơ hội cho worker chạy | Worker sẽ chắc chắn hoàn tất |
| `RETRYABLE_FAILURE` | Có lỗi tạm thời và dữ liệu cần giữ để retry | Retry sẽ diễn ra đúng N giây |
| `ACK_UNKNOWN` | Backend có thể đã commit nhưng client chưa xác minh receipt | Chắc chắn server chưa ghi |
| `SYNCED` | Đúng operation được backend ACK/reconcile theo hợp đồng | Mọi operation và media khác cũng đã đồng bộ |

### 2.3. Ba yêu cầu sản phẩm khác nhau

1. **Lưu văn bản hiện tại:** người dùng cần phản hồi ngay; thực hiện local database transaction trong app foreground, không đợi scheduler.
2. **Đẩy outbox khi có điều kiện:** có thể trì hoãn để tiết kiệm pin/dữ liệu, phải bền vững và chịu retry; WorkManager/BGTaskScheduler/transfer APIs có thể phù hợp.
3. **Thông báo một việc đến hạn đúng thời điểm:** đây là trải nghiệm nhắc người dùng, **không dùng periodic background worker để giả lập đồng hồ báo thức chính xác**. Hãy đánh giá notification/alarm APIs tương ứng và khả năng OS cho phép; dữ liệu due date vẫn tồn tại dù thông báo không xuất hiện.

Các mục tiêu khác nhau có API và mức bảo đảm khác nhau; dùng **một cơ chế chạy nền cho tất cả** dễ dẫn tới lời hứa sai hoặc tốn pin.

## 3. Ai thực sự quyết định một job được chạy?

App biết **mục đích công việc**; OS biết và kiểm soát **khi nào tài nguyên được cấp**, vì nó nhìn thấy mức tải toàn thiết bị và chính sách năng lượng. Trên iOS, cơ hội background refresh có thể dựa vào thói quen và mức độ sử dụng; trên Android, JobScheduler/WorkManager kết hợp điều kiện, quota, Doze/standby cùng chính sách phiên bản OS. Không nên xem đây là một cron daemon trên server.

### 3.1. Bốn bước không được đánh đồng

```mermaid
flowchart TD
    U["User lưu CV-061 lúc T0"] --> L["Local DB commit: note + outbox"]
    L --> S["App gửi yêu cầu lịch chạy cho OS"]
    S --> E{"Hệ điều hành xét eligibility"}
    E -->|"Chưa đủ mạng/pin/quota/chính sách"| W["Chờ / bị hoãn / chưa có lượt"]
    W --> E
    E -->|"Đủ điều kiện và OS cấp lượt"| R["Worker được thực thi"]
    R --> D{"Operation có được server xác nhận?"}
    D -->|"Đúng receipt/ACK"| A["DB cập nhật SYNCED"]
    D -->|"Mất mạng/timeout/ACK_UNKNOWN"| K["Giữ outbox, retry/reconcile sau"]
    R -->|"OS hủy giữa chừng"| K
    K --> S
```

Mũi tên `Chờ → xét eligibility` mang nghĩa mô hình hệ thống, **không có nghĩa** OS bắt buộc thức dậy liên tục để kiểm tra hoặc sẽ xét lại trong một thời hạn nhất định.

### 3.2. Những đầu vào scheduler có thể xem xét

| Yếu tố | Ví dụ | Điều app kiểm soát |
|---|---|---|
| Kết nối | Offline, metered/unmetered, roaming, captive portal | Khai báo network constraint phù hợp; app không ép OS có mạng |
| Pin/sạc | Low battery, Battery Saver, charging state | Đặt điều kiện charging khi phù hợp; không kiểm soát trạng thái pin |
| Thiết bị nhàn rỗi | Idle/Doze, screen state | Có thể chọn yêu cầu idle với API hỗ trợ, nhưng không buộc thiết bị idle |
| Thermal/CPU/memory | Máy nóng, CPU bận, thiếu RAM | Giới hạn workload và tài nguyên; OS vẫn có quyền ngắt |
| Quota/standby | App ít dùng, expedited quota, background budget | Giữ lịch hợp lý; không đảm bảo được vô hạn lượt |
| Người dùng | Tắt background refresh, power restrictions, force-stop | Tôn trọng lựa chọn; hiển thị trạng thái và đường thao tác |
| OS/phiên bản | Android API/target, iOS version, policy | Chọn API đúng và xử lý khác biệt |
| Ưu tiên/tính cấp bách | User-initiated immediate task so với prefetch | Thiết kế urgency/trải nghiệm hợp lệ, không tự gắn nhãn mọi việc là khẩn |

### 3.3. Một phép kiểm tra phản ví dụ

Ứng dụng nói “Đã lên lịch đồng bộ 08:00” nhưng lúc 08:00 điện thoại offline. Nếu hệ thống **tự giả định** job chắc chắn chạy, nó có thể xóa outbox hoặc hiện “Synchronized” trước ACK. Nếu app chỉ nói **“Đã lưu trên thiết bị · Sẽ đồng bộ khi có điều kiện”**, dữ liệu vẫn đúng ngay cả khi worker chưa từng được gọi.

**Chỉ scheduler có thể chọn lịch thực thi thực tế.** Điều app chủ động kiểm soát là dữ liệu có bền không, tính idempotent của việc thực hiện, phản hồi UI, retry policy và điều kiện để job có thể chạy an toàn.

## 4. Từ “thời điểm sớm nhất” đến “hạn chót nghiệp vụ”

### 4.1. Phân biệt các khái niệm thời gian

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| `createdAt` | Thời điểm app tạo operation | T0 08:00 |
| `earliestEligibleAt` | Không muốn job được chạy trước thời điểm nào | Sau 08:10 |
| `constraintsSatisfiedAt` | Điều kiện mạng/sạc bắt đầu đủ trong lần quan sát | Mạng trở lại 08:20 |
| `actualStartAt` | OS thật sự cho worker bắt đầu | 08:27 trong fixture |
| `actualFinishAt` | Lượt worker thật sự kết thúc | Cần đo, không giả định |
| `businessDueAt` | Việc nghiệp vụ cần hoàn thành trước thời điểm nào | Gửi báo cáo trước 09:00 |
| `backoffAttemptEarliest` | Thời điểm retry **có thể** được xét sớm nhất | Nominal theo policy, chưa phải start thực |
| `dataFreshness` | Dữ liệu hiện tại cũ bao lâu | 45 phút kể từ server ACK gần nhất |

**Một initial delay hay `earliestBeginDate` không tự tạo deadline**, và một due date của công việc không bắt OS phải đánh thức ứng dụng.

### 4.2. Độ trễ chờ được định nghĩa như thế nào?

Với giả định công việc cần mạng và được tạo lúc 08:00, mạng đến 08:20, actual start 08:27:

\[
L_{\mathrm{from\ creation}} = 27\ \mathrm{phút},
\quad
L_{\mathrm{from\ network}} = 7\ \mathrm{phút}.
\]

Đây là hai **metric khác nhau**. Nếu phân tích hiệu quả scheduling, thường cần biết cả:

- Chờ do **constraint chưa thoả**.
- Chờ sau khi **đã đủ constraint** nhưng OS chưa cấp lượt.
- Thời gian worker **thật sự chạy**, bao gồm xử lý, mạng và retry trong một attempt.

Không lấy “7 phút” làm bảo đảm WorkManager chạy trong 7 phút. Đó chỉ là kết quả của **một fixture giả định**. Với iOS, OS có thể không mở app để BGAppRefreshTask chạy ngay cả khi mạng đã có.

### 4.3. Các loại thời gian khác nhau phải dùng clock phù hợp

- **Wall clock/UTC:** phục vụ hạn chót nghiệp vụ, logs, server receipts, user-facing thời gian. Có thể bị thay đổi bởi NTP, người dùng chỉnh giờ, timezone/DST.
- **Monotonic elapsed time:** phục vụ đo thời lượng một lần chạy, timeout và benchmark scheduling trong **cùng lần khởi động thiết bị**. Không so hai monotonic timestamps giữa hai thiết bị hoặc qua reboot mà không có thiết kế đồng bộ riêng.
- **Server time:** có thể cần cho idempotency TTL, revision/ACK, nhưng có latency và sai lệch khi client offline.

Nếu một test ghi scheduler start lúc 08:27 trên clock đã bị user chỉnh từ 08:15 lên 08:25, hãy đánh dấu anomaly; không suy rằng OS đã trì hoãn 12 phút thật nếu chưa có nguồn thời gian đo ổn định.

### 4.4. Tại sao periodic schedule không phải cron?

Khi đăng ký “lặp khoảng 15 phút”, hệ thống thường xem đó là **cơ hội chạy trong những khoảng/điều kiện** và có thể batch/delay, chứ không phải chính xác 08:00, 08:15, 08:30. Nếu user mở app lúc 08:29, app không được suy server đã chạy refresh hai lần chỉ vì đã qua hai mốc lịch. **Tính freshness bằng receipt/timestamps thực tế**, không bằng số lần tick lịch trên giấy.

### 4.5. Nếu hạn chót thật sự quan trọng

Nếu cần gửi một yêu cầu trước 09:00 để đáp ứng cam kết hợp đồng:

1. **Tác vụ cần hoàn tất ngay khi người dùng đang thao tác** nên được xử lý khi app foreground, có progress/retry/status rõ.
2. Nếu có backend, cân nhắc chuyển phần cần chạy đúng giờ sang **server-side scheduling** có giám sát (với dữ liệu và authorization đã được upload).
3. Nếu người dùng chưa upload dữ liệu vì offline, server **không thể tự có dữ liệu đó**; app cần thể hiện “chưa gửi” và cho người dùng chủ động mở app/kết nối.
4. Nếu là lời nhắc người dùng, dùng notification/alarm theo OS APIs và permission thích hợp, không ngầm thay bằng periodic worker.
5. Khi yêu cầu **hard real-time** mà mobile OS không cung cấp guarantee, phải đổi sản phẩm/kiến trúc hoặc định nghĩa giới hạn rõ ràng, không xây SLA trên hi vọng scheduler luôn thức dậy.

## 5. Chọn đúng cơ chế thực thi trên Android

| Nhu cầu | Công cụ phù hợp | Bản chất bảo đảm/hạn chế |
|---|---|---|
| Đồng bộ outbox cần bền vững, có thể trì hoãn | **WorkManager** (trên nền scheduler phù hợp) | Persistent, constraints/retry; OS quyết định start và có thể hoãn |
| Job có điều kiện trực tiếp trong Android framework | **JobScheduler** | OS cấp lượt theo constraints/quota, không phải cron |
| Tác vụ lặp có thể trễ | PeriodicWorkRequest | Có khoảng lặp tối thiểu theo WorkManager; không đúng từng phút |
| User bấm Upload và cần thấy tiến trình ngay | Foreground user-visible flow; cân nhắc long-running work/foreground service khi hợp lệ | Có notification/type/permission/background-start restrictions; không phải “được chạy vô hạn” |
| Báo thức/sự kiện cần thời điểm chính xác hợp pháp | AlarmManager + exact alarm API/permission/policy phù hợp | Hạn chế rất chặt, không thay thế queue upload dài |
| Gửi file cục bộ hoặc nhận dữ liệu mạng trực tiếp khi app mở | Coroutine/foreground use case | Không bền vững qua process death nếu không có local journal |
| UI đang hiển thị và cần cập nhật tức thời | ViewModel/coroutine lifecycle-aware | Phục vụ foreground UI, không phải durable background scheduling |

### 5.1. WorkManager thường là API cấp ứng dụng cho deferred work

WorkManager giúp app biểu diễn công việc bền vững qua những tình huống OS kill/process restart trong phạm vi OS cho phép; nó sử dụng scheduler bên dưới thích hợp với API level và điều kiện. Điểm chính:

- Tạo request với **constraint** như kết nối mạng hoặc charging khi cần.
- Chọn one-time hay periodic theo **nhu cầu nghiệp vụ**, không theo việc app muốn “thức dậy nhiều lần”.
- Có backoff retry nhưng **lần retry cũng do scheduler quyết định**.
- WorkManager quản lý trạng thái của **work request**, không tự đồng bộ trạng thái nghiệp vụ của từng outbox operation.
- Worker phải chịu được **được gọi lại** và **bị hủy**; không giữ tài liệu chưa ACK chỉ trong RAM.

**Nhận thức quan trọng:** WorkManager là **thành phần phối hợp thực thi**, còn **database/outbox** là nguồn sự thật về ý định nghiệp vụ chưa hoàn thành. Không coi WorkInfo.State.SUCCEEDED là bằng chứng server đã commit tất cả các operations trong ứng dụng nếu worker chỉ thử một phần hoặc backend ACK chưa về.

### 5.2. WorkManager không bảo đảm một lịch chạy đúng giờ

Những thứ app gửi vào scheduler:

```text
OneTimeWorkRequest:
  constraints = CONNECTED
  initialDelay = 10 minutes
  backoff = EXPONENTIAL, nominal initial 30 seconds
  unique name = "sync-outbox-account-A"
```

Những gì **không suy được**:

```text
App creates request at 08:00
  != worker must start at 08:10
  != network returning at 08:20 forces immediate start
  != backoff 30s guarantees second attempt 30s later
  != success means every server operation ACKed
```

Mỗi constraint thêm vào giảm phạm vi thời điểm đủ điều kiện. Đặt `requiresCharging=true` và `UNMETERED` cho báo cáo nhỏ cần gửi sớm có thể khiến job chờ nhiều giờ dù mạng di động dùng được; đặt constraint **theo nhu cầu thực**.

### 5.3. Doze, App Standby và Battery Saver

Trên những phiên bản Android có hỗ trợ:

- **Doze** có thể trì hoãn công việc nền, mạng và một số alarm khi thiết bị ở trạng thái idle.
- **App Standby Buckets** phân mức cơ hội chạy của ứng dụng theo mức độ sử dụng/chính sách, tác động tới quota.
- **Battery Saver**, OEM background restrictions và trạng thái thermal có thể giảm cơ hội thực thi.
- **Expedited work** dành cho việc đủ điều kiện cần ưu tiên, nhưng có **quota** và fallback/OS policy; không phải lối tắt cho tất cả đồng bộ.
- **User force-stop** là ranh giới đặc biệt: OS có thể ngăn app nhận lịch/khởi động lại cho tới tương tác phù hợp. Không hứa job sẽ tự chạy trong trạng thái này.

Ứng dụng không được cố “né” chính sách pin bằng vòng lặp wake lock, báo thức liên tục hoặc khởi chạy foreground service trái mục đích. Cách bền vững là **ít việc hơn, gộp việc, giữ dữ liệu cục bộ và xử lý theo cơ hội được cấp**.

## 6. Android: one-time work có điều kiện và tên duy nhất

### 6.1. Gửi yêu cầu lịch chạy theo trạng thái outbox

Ví dụ ứng dụng đã có một outbox bền vững và muốn **xin cơ hội đồng bộ khi có mạng**, không nhất thiết phải “sau đúng 10 phút”:

```kotlin
import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

fun requestOutboxSync(
    context: Context,
    opaqueAccountScope: String
) {
    val constraints = Constraints.Builder()
        .setRequiredNetworkType(NetworkType.CONNECTED)
        .build()

    val work = OneTimeWorkRequestBuilder<OutboxSyncWorker>()
        .setConstraints(constraints)
        .setInputData(
            workDataOf("accountScope" to opaqueAccountScope)
        )
        .setBackoffCriteria(
            BackoffPolicy.EXPONENTIAL,
            30L,
            TimeUnit.SECONDS
        )
        .addTag("outbox-sync")
        .build()

    WorkManager.getInstance(context).enqueueUniqueWork(
        "sync-outbox-$opaqueAccountScope",
        ExistingWorkPolicy.KEEP,
        work
    )
}
```

**Đọc đúng ý nghĩa:**

- `NetworkType.CONNECTED` là **điều kiện OS có kết nối**, không chứng minh API/backend đã sẵn sàng hoặc thiết bị qua được captive portal, DNS/TLS/auth.
- WorkRequest có thể được scheduler xếp hàng, **không có SLA về actual start**.
- `ExistingWorkPolicy.KEEP` tránh tạo nhiều work chain cùng tên khi một work chưa kết thúc. Nó **không tự chứng minh** mọi operation mới đã được worker hiện tại nhìn thấy: một operation có thể được ghi vào outbox đúng lúc worker sắp kết thúc. Cần re-enqueue/reconcile có kiểm soát sau local insert, khi app foreground và qua cơ chế định kỳ phù hợp nếu có.
- `opaqueAccountScope` không được là email/token/secret; WorkManager input và diagnostic data có thể được ghi bền vững trên thiết bị.
- Chính mã ví dụ này là **đăng ký**, không làm network call; không báo người dùng `SYNCED` từ kết quả `enqueueUniqueWork`.

### 6.2. Một CoroutineWorker chỉ lấy dữ liệu nghiệp vụ từ repository

Worker nhận **scope/operation IDs**, không nhận raw token hoặc toàn bộ bản nháp ở `inputData`. App có thể cung cấp dependency thông qua custom WorkerFactory/DI; đoạn minh họa dưới đây dùng interface do Application của dự án triển khai để làm rõ ranh giới (không phải framework tự động cung cấp).

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException

enum class DrainOutcome {
    ALL_KNOWN_OPERATIONS_ACKED,
    TEMPORARY_FAILURE,
    AUTH_REQUIRES_USER,
    PERMANENT_FAILURE_RECORDED
}

interface OutboxGateway {
    suspend fun drainWithStableOperationIds(
        accountScope: String
    ): DrainOutcome
}

interface OutboxDependencies {
    val outboxGateway: OutboxGateway
}

class OutboxSyncWorker(
    context: Context,
    params: WorkerParameters
) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        val owner = inputData.getString("accountScope")
            ?.takeIf { it.isNotBlank() }
            ?: return Result.failure()

        val dependencies =
            applicationContext as? OutboxDependencies
                ?: return Result.failure()

        return try {
            // Gateway phải xác nhận owner với session hiện hành,
            // không lấy token của account khác.
            when (dependencies.outboxGateway
                .drainWithStableOperationIds(owner)) {
                DrainOutcome.ALL_KNOWN_OPERATIONS_ACKED ->
                    Result.success()
                DrainOutcome.TEMPORARY_FAILURE ->
                    Result.retry()
                DrainOutcome.AUTH_REQUIRES_USER ->
                    // Đã persist BLOCKED_AUTH trong repository.
                    // Sau login/re-auth, UI sẽ schedule lại.
                    Result.success()
                DrainOutcome.PERMANENT_FAILURE_RECORDED ->
                    // Lỗi nghiệp vụ đã được lưu, không retry nóng.
                    Result.success()
            }
        } catch (cancelled: CancellationException) {
            throw cancelled
        }
    }
}
```

**Giới hạn cần nêu rõ:** `Result.success()` trong worker có nghĩa lượt công việc không cần retry tự động theo nhánh này, **không biến tất cả outbox operations thành SYNCED**. Với `AUTH_REQUIRES_USER`/`PERMANENT_FAILURE_RECORDED`, gateway phải lưu trạng thái lỗi chính xác trong database cho UI xử lý; nếu gateway chưa làm, ví dụ **không đủ** cho production. `ALL_KNOWN_OPERATIONS_ACKED` chỉ nói về tập đã biết lúc drain, không hứa không có operation mới sinh ra ngay sau đó.

Trong thực tế, gateway nên xử lý lỗi HTTP/network có phân loại, đóng transaction đúng, giới hạn số operations/thời lượng của một lượt chạy, dùng cancellation hợp tác và **không nuốt `CancellationException`**. Cách đưa dependency vào worker cần theo kiến trúc ứng dụng thật; đoạn mã không tự thiết lập Application class hoặc WorkerFactory.

### 6.3. WorkManager retry không bằng retry business

`Result.retry()` đề nghị WorkManager xét lại **work attempt** theo backoff. Nhưng một outbox có 4 operations, trong đó server đã ACK 2 và 1 bị thiếu receipt, không được upload lại toàn bộ bằng **operation ID mới** chỉ vì work được gọi lại.

Mô hình đúng:

1. Repo đọc các operation chưa ACK theo owner.
2. Với mỗi operation, giữ **ID và payload/version ổn định**.
3. Server nhận lệnh có idempotency key/operation ID.
4. Nếu server trả receipt hợp lệ, lưu ACK/commit status trong local DB.
5. Nếu timeout/ACK_UNKNOWN, giữ operation và reconcile qua contract.
6. Nếu Worker bị OS dừng ở giữa, lần sau đọc **state được persist**, không suy từ biến RAM `processedCount` của lần trước.

Đây là lý do **durability + idempotency** là yêu cầu riêng với API scheduling.

## 7. Android: periodic, expedited và foreground không giống nhau

### 7.1. PeriodicWorkRequest

Khi cần làm mới dữ liệu **định kỳ nhưng cho phép trễ**, WorkManager có `PeriodicWorkRequest`. Trong các phiên bản WorkManager phổ biến, **khoảng lặp tối thiểu 15 phút**, và flex có giới hạn riêng; các chi tiết API có thể thay đổi theo dependency và platform.

```kotlin
import android.content.Context
import androidx.work.Constraints
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import java.util.concurrent.TimeUnit

fun requestPeriodicOutboxReconciliation(
    context: Context
) {
    val request = PeriodicWorkRequestBuilder<
        OutboxReconciliationWorker
    >(30, TimeUnit.MINUTES)
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(NetworkType.CONNECTED)
                .build()
        )
        .build()

    WorkManager.getInstance(context).enqueueUniquePeriodicWork(
        "reconcile-outbox",
        ExistingPeriodicWorkPolicy.KEEP,
        request
    )
}
```

**`OutboxReconciliationWorker` là adapter được dự án phải tự triển khai**; ví dụ chỉ minh họa cách đăng ký. Khoảng 30 phút **không có nghĩa** job chạy đúng vào phút 00 và 30, hoặc có 48 lần thành công mỗi ngày. Khi thiết bị offline/standby/restricted, một chu kỳ có thể bị lùi, gộp hoặc không có cơ hội như dự tính. Nếu cần đo, ghi số actual starts và receipts.

### 7.2. Expedited work có quota

Android WorkManager có thể ưu tiên một số công việc đủ điều kiện bằng cơ chế expedited work:

```kotlin
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.OutOfQuotaPolicy

val request = OneTimeWorkRequestBuilder<OutboxSyncWorker>()
    .setExpedited(
        OutOfQuotaPolicy.RUN_AS_NON_EXPEDITED_WORK_REQUEST
    )
    .build()
```

**Đây là ví dụ cấu hình, chưa có input owner/constraints.** Nếu hết expedited quota, policy cho phép chạy như non-expedited (có thể bị hoãn) thay vì coi đó là lỗi người dùng. Không gắn tất cả periodic refresh là expedited, không dùng để bypass restrictions; quota, notification/foreground requirements và behavior khác nhau theo API/target/WorkManager version.

### 7.3. Foreground service là hợp đồng user-visible, không phải mẹo cưỡng ép OS

Một tác vụ thực sự đang phục vụ người dùng và cần chạy ngay/hiển thị tiến trình (ví dụ họ bấm Upload một file lớn) có thể phù hợp với một cơ chế foreground hoặc user-initiated transfer được platform hỗ trợ. Nhưng:

- Android có **restrictions về khởi chạy foreground service từ background**, foreground-service types/permissions và yêu cầu notification theo OS/target.
- Một số loại công việc dài có cơ chế cụ thể (như user-initiated data transfer jobs trên Android version hỗ trợ); phải chọn theo mục đích thực.
- User vẫn có thể dừng/hủy, OS vẫn có quyền áp chính sách năng lượng/thermal/quyền, và một foreground service không bảo đảm mạng/backend luôn hoạt động.
- **Không tạo foreground service giả** để giữ một periodic sync không quan trọng chạy cả ngày.

Đối với app Nhật ký: nếu user vừa bấm **Gửi ngay** khi ở foreground, hiển thị progress và có thể dùng đường truyền phù hợp; nếu chỉ tự đẩy các bản nháp nhỏ khi idle, deferred work có nhiều lợi ích hơn. Hai đường cùng phải dùng **một nguồn sự thật outbox**.

### 7.4. AlarmManager và exact alarm không phải queue sync

Alarm APIs có thể phục vụ một số sự kiện cần đánh thức theo thời gian, nhưng **exact alarms** bị điều tiết bởi quyền/truy cập đặc biệt và chính sách nền tảng thay đổi theo OS/target. Chúng không cấp quyền vô hạn cho network/CPU hoặc tự làm request server hoàn tất. Tránh dùng exact alarm mỗi phút để bắt app “cron-like”.

| Nhu cầu | Tư duy phù hợp |
|---|---|
| Bật hiển thị nhắc một lịch hẹn | Đánh giá notification + alarm khả dụng, quyền và tolerance |
| Đồng bộ ghi chú khi có mạng | WorkManager + outbox/retry |
| Cập nhật widget ở mức tương đối | Scheduler/platform update semantics, cho phép stale state rõ |
| Xử lý file lớn sau user action | User-visible/transfer mechanism theo platform |
| Chạy server-side batch lúc 02:00 UTC | Backend scheduler, không phụ thuộc app đang ngủ |

Không thay `WorkManager` bằng exact alarm vì worker đôi khi chạy trễ; việc dùng công cụ không đúng mục đích có thể tạo vấn đề pin, khả năng duyệt store và tính đúng.

## 8. Android: Doze, constraints, quotas, force-stop và khởi động lại

### 8.1. Một bảng tình huống

| Tình trạng Android | Tác động có thể gặp | Thiết kế nên làm |
|---|---|---|
| Không có mạng | Network-constrained job chưa đủ điều kiện | Outbox vẫn bền, hiển thị pending |
| Network có nhưng captive portal | Scheduler có thể cho chạy, HTTP không thành công | Runtime validation, retry/backoff |
| Battery Saver bật | Deferred work có thể bị hoãn | Đừng xóa pending; cho foreground manual sync |
| Doze/idle | Maintenance windows và deferred work hạn chế | Không hứa từng phút; đo actual start |
| App Standby restricted | Ít cơ hội/quotas | Giảm frequency, có in-app freshness display |
| User tắt background activity/battery restrictions theo thiết bị | App có thể ít/không được chạy nền | Thông báo trung thực, foreground action khi user mở |
| Reboot | Runtime process mất | WorkManager/DB persistence và reconciliation, tùy OS/force-stop |
| OS kill process | Worker mất trong RAM | Persist progress, code chịu retry |
| User force-stop | OS có thể ngăn các launches/jobs tới lần tương tác tiếp theo | Không tuyên bố tự đồng bộ trong force-stop |
| App gỡ cài đặt/clear data | Local WorkManager DB/outbox có thể mất | Không hứa khôi phục nếu dữ liệu không còn |
| App nâng target SDK | Các policy background có thể đổi | Regression test theo build/OS |

### 8.2. Một lưu ý về notification

Một job đã được WorkManager thực hiện **không đồng nghĩa** OS cho phép hiển thị notification. Quyền notification, channel settings và chính sách khác tách biệt. Nếu user từ chối thông báo, nhật ký vẫn đồng bộ khi có cơ hội; UI khi app mở có thể đọc receipt mới nhất và hiển thị tiến độ.

### 8.3. Batching và pin

Lịch chạy deferred tạo cơ hội gom nhiều network operations vào ít lần đánh thức radio/CPU hơn. Tuy vậy, **không giữ một kết nối nền giả lập vĩnh viễn** để tránh scheduler; cần đánh giá dữ liệu phải fresh đến mức nào. Nếu request 1–2 KB được gửi mỗi 30 giây bất chấp mạng/pin, chi phí wake-ups có thể cao hơn gom theo event/đợt, nhưng con số năng lượng phải đo thực, không chỉ suy từ số request.

### 8.4. Thay đổi clock/timezone

Periodic scheduling và backoff được điều phối bởi OS, không nên tự tính các lần chạy bằng cách cộng `Date.now() + 15 minutes` rồi assume chắc chắn xảy ra. Nếu nghiệp vụ có dueAt cụ thể, giữ UTC và kiểm tra lại khi app/worker chạy, kể cả sau timezone change, reboot hoặc người dùng chỉnh giờ. Việc job chạy muộn không được âm thầm thay đổi ý nghĩa dueAt của một đơn hàng hay lịch công việc.

## 9. iOS: cơ chế nền vận hành theo cơ hội hệ thống

Trên iOS, app thường bị **suspend** một thời gian sau khi vào background; hệ điều hành không cho từng app giữ một thread riêng chạy mãi. Một số công việc có thể được thực hiện qua **BGTaskScheduler**, một số **chuyển file** có thể được URLSession background configuration tiếp tục quản lý, và các background modes như vị trí/âm thanh có điều kiện riêng. Mỗi cơ chế có contract, quota, quyền và phạm vi khác nhau.

### 9.1. Chọn cơ chế theo mục tiêu

| Nhu cầu | Lựa chọn iOS | Không được hứa |
|---|---|---|
| Làm mới một lượng nhỏ dữ liệu khi OS cho cơ hội | **BGAppRefreshTask** | Chạy đúng mỗi 15 hoặc 30 phút |
| Dọn/tái lập chỉ mục hoặc công việc trì hoãn tốn tài nguyên hơn | **BGProcessingTask** | OS nhất định chạy ngay đêm nay |
| Upload/download một file khi app không còn foreground | **URLSession background configuration** khi contract phù hợp | Delegate callback đúng giờ, vượt force-quit mọi trường hợp |
| User đang xem app và cần gửi ngay | Async task/UI progress foreground; bền vững với outbox nếu chưa ACK | UI task sẽ sống qua app termination |
| Push báo có dữ liệu mới | Notification/APNs, background update nếu đủ điều kiện và được OS cho | Silent push luôn đánh thức app ngay |
| Nhắc một công việc đến hạn | Local/user notification theo quyền và OS policy | BGAppRefreshTask chạy chính xác để bắn thông báo |
| Phát nhạc/định vị/chức năng có background mode chuyên biệt | Background mode tương ứng với mục đích thật, quyền và kiểm thử | Một “background mode chung” cấp quyền chạy bất kỳ code nào |

**Không đánh đồng BGProcessingTask với foreground service của Android.** BGTaskScheduler giao một cửa sổ cơ hội trong chế độ hệ thống kiểm soát; app phải kết thúc hoặc chấp nhận expiration. Những API xuất hiện mới theo phiên bản iOS cần kiểm tra SDK/deployment target trước khi sử dụng, không dùng kiến thức cũ về một API khác làm bảo đảm lịch chạy.

### 9.2. BGTaskScheduler là trình đăng ký yêu cầu, không là cron

Với BGAppRefreshTask:

1. App khai báo identifier và cấu hình background capability/Info.plist thích hợp.
2. Đăng ký handler theo lifecycle khởi động app.
3. Gửi `BGAppRefreshTaskRequest` với `earliestBeginDate` nếu có.
4. **Hệ điều hành quyết định** có/bao giờ cấp lượt xử lý, căn cứ điều kiện thiết bị/app.
5. Handler thực hiện **ít việc, có kiểm soát cancellation**, cập nhật local DB theo kết quả thật.
6. App gọi `setTaskCompleted(success:)` theo contract của BGTask và chuẩn bị đăng ký cơ hội tương lai.

**`earliestBeginDate` không có nghĩa “chắc chắn bắt đầu vào ngày này”.** Nó chỉ thể hiện sớm nhất app mong muốn job có thể được xem xét; OS có thể trì hoãn lâu hoặc không cấp lượt trong thời gian cần. Dùng BGTaskScheduler để thực hiện một tác vụ có **deadline cứng** vì vậy dễ vi phạm cam kết sản phẩm.

### 9.3. Swift: đăng ký và xin cơ hội app refresh

Đoạn minh họa dùng Swift cùng BackgroundTasks. Với app thật phải thêm identifier vào cấu hình `BGTaskSchedulerPermittedIdentifiers` và background capability phù hợp, đồng thời cấu hình dependency injection/Swift concurrency theo target SDK.

```swift
import Foundation
import BackgroundTasks

enum BackgroundIDs {
    static let refresh =
        "com.example.fieldnotes.refresh"
}

func registerBackgroundRefresh(
    handler: @escaping (BGAppRefreshTask) -> Void
) -> Bool {
    BGTaskScheduler.shared.register(
        forTaskWithIdentifier: BackgroundIDs.refresh,
        using: nil
    ) { task in
        guard let refresh = task as? BGAppRefreshTask else {
            task.setTaskCompleted(success: false)
            return
        }
        handler(refresh)
    }
}

func submitBackgroundRefreshOpportunity() {
    let request = BGAppRefreshTaskRequest(
        identifier: BackgroundIDs.refresh
    )
    request.earliestBeginDate =
        Date(timeIntervalSinceNow: 30 * 60)
    do {
        try BGTaskScheduler.shared.submit(request)
    } catch {
        // Log sanitized error code/type for diagnostics.
        // Do not mark outbox as failed or synced.
    }
}
```

**Giải thích:** `30 * 60` là **mốc sớm nhất đề xuất 30 phút sau lúc gửi**, không phải khoảng lặp chắc chắn. Code chưa có AppDelegate/Scene/launch integration, không kiểm tra request pending, không có handler thực và chưa chạy. Scheduler có thể từ chối `submit` khi cấu hình sai, identifier không được phép, số pending requests vượt quy tắc hoặc vì các tình huống khác; lỗi đăng ký không được làm mất outbox.

### 9.4. Handler phải hợp tác với expiration và completion

Ở mức thuật toán, xử lý một cơ hội BGAppRefreshTask:

```text
onBGRefreshTask(task):
  check valid current account scope
  schedule another future opportunity, if permitted/needed
  start bounded async operation over persistent outbox

  task.expirationHandler:
    cancel operation
    persist retryable/incomplete state if safely possible
    complete task once with success=false

  async operation:
    if actual backend receipts + DB commit succeed:
      complete task once with success=true
    else if temporary failure/unknown:
      keep pending, complete task once with success=false
    else if auth requires user:
      persist BLOCKED_AUTH and stop
      complete task once according to policy

  never wait for a user dialog in background
  never assume handler is guaranteed to run
```

**Chống double completion:** expiration và async completion có thể cạnh tranh. Một coordinator phải bảo đảm `setTaskCompleted(success:)` được gọi **đúng một lần** theo trạng thái đã xử lý; worker còn phải hủy network/file operations theo contract. App không thể buộc OS tiếp tục cấp CPU sau expiration.

### 9.5. BGProcessingTask: xử lý nặng hơn, vẫn bị OS điều phối

BGProcessingTask có thể phù hợp khi cần công việc được trì hoãn như tổng hợp dữ liệu, housekeeping hoặc upload cần thời gian hơn refresh rất ngắn — **nhưng không phải “chạy nền không giới hạn”**. Ví dụ cấu hình request:

```swift
import BackgroundTasks
import Foundation

func submitBackgroundProcessing() {
    let request = BGProcessingTaskRequest(
        identifier: "com.example.fieldnotes.process"
    )
    request.requiresNetworkConnectivity = true
    request.requiresExternalPower = false
    request.earliestBeginDate =
        Date(timeIntervalSinceNow: 60 * 60)

    do {
        try BGTaskScheduler.shared.submit(request)
    } catch {
        // Outbox remains persistent; retry registration later
        // according to application policy.
    }
}
```

App thật cần khai báo identifier `com.example.fieldnotes.process`, cấu hình background processing capability/mode phù hợp, đăng ký handler trước khi dùng và xử lý expiration. `requiresExternalPower=false` chỉ thể hiện request không buộc phải sạc; **không ép** OS chạy khi đang dùng pin. `requiresNetworkConnectivity=true` cũng không chứng minh backend sẵn sàng.

**Không đặt mọi việc thành BGProcessingTask** chỉ vì BGAppRefreshTask có cơ hội chạy ít. Loại job cần khớp chính sách, quyền, tài nguyên và UX của platform.

## 10. iOS: background URLSession là chuyển file, không phải quyền chạy code vô hạn

Đối với một ảnh/video lớn **đã lưu bền vững**, iOS có cơ chế URLSession background configuration để hệ thống điều phối transfer qua process riêng trong những điều kiện phù hợp. Khi ứng dụng bị suspend hoặc kết thúc do OS, transfer có thể tiếp tục ngoài tiến trình và app có thể được đánh thức để nhận sự kiện theo chính sách platform. Tuy nhiên, **không có lời hứa hoàn tất đúng hạn**, và các tình huống user force-quit, policy, auth, mạng, file source có thể ảnh hưởng.

### 10.1. Điều kiện của file upload

- File nguồn phải tồn tại ở **đường dẫn app quản lý bền vững** trong thời gian transfer cần đọc; đừng dùng file picker URL tạm mà chưa import.
- Với background session, dùng file-based upload task phù hợp; không giả định một `URLSession.shared.data(for:)` task sẽ được OS tiếp tục sau termination.
- App phải quản lý delegate/session identifier, completion callbacks và quá trình restore/reconnect đúng lifecycle.
- Backend upload vẫn cần **stable attachment/operation IDs**, authorization, checksum/receipt và reconciliation nếu ACK unknown.
- Session có thể dùng `isDiscretionary` để giao quyền điều phối nhiều hơn cho OS; điều này tăng khả năng bị delay theo mạng/pin/điều kiện. Không đặt `isDiscretionary=false` và tuyên bố transfer luôn chạy ngay.

### 10.2. Swift: ví dụ đăng ký file upload nền

```swift
import Foundation

final class BackgroundUploadCoordinator:
    NSObject, URLSessionTaskDelegate {

    private lazy var backgroundSession: URLSession = {
        let config = URLSessionConfiguration.background(
            withIdentifier:
                "com.example.fieldnotes.background-upload"
        )
        config.isDiscretionary = true
        config.sessionSendsLaunchEvents = true
        return URLSession(
            configuration: config,
            delegate: self,
            delegateQueue: nil
        )
    }()

    func enqueueFile(
        request: URLRequest,
        persistentFileURL: URL
    ) {
        precondition(persistentFileURL.isFileURL)
        let task = backgroundSession.uploadTask(
            with: request,
            fromFile: persistentFileURL
        )
        task.resume()
    }
}
```

**Ví dụ chưa hoàn chỉnh:** chưa có delegate xử lý HTTP status/receipt (thành công của URLSession task không đồng nghĩa backend đã commit), chưa lưu mapping taskIdentifier ↔ owner/attachment/op, chưa triển khai AppDelegate background URLSession events completion handler, cancellation, checksum, auth refresh, file lifetime hoặc upload chunk protocol. Trong một số tình huống OS sao chép/điều phối file theo cơ chế riêng; vẫn phải giữ **bản chính local đã được user hứa lưu** tới khi ACK/retention hợp lệ.

### 10.3. Các callback có thể đến sau khi người dùng đã đổi tài khoản

Một transfer của A có thể kết thúc khi B đã đăng nhập vào app. Callback cần tra mapping bền vững theo upload/session/account, không dùng “current user” một cách ngầm định. Nếu upload A có receipt, cập nhật bản ghi A trong partition được phép hoặc trì hoãn reconciliation tới khi A được xác thực phù hợp; không ghi `SYNCED` vào note B.

### 10.4. Background transfer không chữa được mọi trường hợp

URLSession background configuration không thể:

- Tạo mạng khi thiết bị offline.
- Bảo đảm backend nhận/commit request nếu server trả lỗi.
- Biến một file đã bị user xóa thành file còn sẵn.
- Hoàn thành mọi transfer trong giới hạn 5 hoặc 10 phút nếu OS không cho.
- Cấp quyền đọc file bên ngoài app sau khi picker grant hết hạn.
- Bảo đảm việc user force-quit/force-stop có hành vi giống OS suspend.
- Tự kiểm tra domain receipt nếu app chưa thực hiện/được OS đánh thức.

Vì vậy **file local + outbox + receipt** vẫn cần thiết dù có background URLSession. BGTaskScheduler có thể bổ sung cho việc đối soát/cleanup nhẹ, nhưng không nên giữ một app Task hoạt động cả ngày để “quan sát” URLSession.

## 11. iOS: background refresh và silent push chịu sự cho phép của hệ thống

### 11.1. Tại sao fetch callback không bảo đảm mỗi lần push?

Một silent/background push (nếu sản phẩm dùng và đủ APNs/background-mode/entitlement) có thể là tín hiệu có dữ liệu mới, **không phải lệnh chạy code đúng giờ**. OS có thể giới hạn, gộp hoặc bỏ cơ hội xử lý theo mức ưu tiên, tình trạng app, pin, mạng và hành vi người dùng. Nếu push không đến, app phải **tự reconcile khi mở foreground** và có cơ chế server version/cursor phù hợp.

### 11.2. Tác vụ điều phối theo thói quen sử dụng

iOS có thể quyết định cơ hội refresh dựa trên chính sách năng lượng và mẫu sử dụng; background refresh bị người dùng tắt hoặc Low Power Mode có thể khiến job ít/không được chạy. Vì vậy:

- Không hiển thị “Đồng bộ mỗi 15 phút” như lời cam kết chắc chắn.
- Dùng nhãn **“Tự đồng bộ khi hệ thống cho phép”** và hiển thị **lần xác nhận gần nhất**.
- Nếu dữ liệu có hạn cập nhật, chỉ rõ độ cũ; user có nút làm mới khi đang mở app.
- Không dùng polling nền để bù cho việc user tắt Background App Refresh.

### 11.3. Tác vụ phụ thuộc thời điểm user mở ứng dụng

Việc user quay lại foreground thường là cơ hội mạnh hơn để kiểm tra outbox, điều kiện mạng và đăng ký lại lịch phù hợp. Điều này **không được làm chậm mở màn hình vô hạn**: UI đọc local store trước, hiển thị dữ liệu hiện có, chạy sync foreground nếu có thể và cho user biết trạng thái.

### 11.4. Không dùng background audio/location chỉ để giữ tiến trình sống

Background modes như audio, location hoặc external accessory chỉ được bật khi sản phẩm **thật sự có chức năng** tương ứng và đáp ứng chính sách/permissions. Phát một file audio im lặng hoặc giả định luôn theo dõi vị trí để giữ app không bị suspend là hành vi sai mục đích và tăng rủi ro riêng tư/pin. Một nhật ký cần sync nhỏ không phải ứng dụng phát nhạc hay theo dõi vận chuyển.

## 12. Kiến trúc chung: dữ liệu bền vững là nguồn sự thật, scheduler chỉ phát lệnh

Điều kiện quan trọng nhất để **không cần ép OS chạy đúng giờ** là tách việc **ghi ý định** khỏi việc **thực thi ý định**.

```text
User Save (foreground)
  -> Local transaction:
       Note CV-061
       Outbox OP-101..104, stable IDs, owner test-A
  -> UI: "Đã lưu trên thiết bị · 4 thay đổi chờ gửi"
  -> Request OS scheduling (may be delayed)

OS grants a run (optional, may be much later)
  -> Worker loads CURRENT outbox state
  -> Verify account owner + auth + dependencies + constraints
  -> Send one or bounded batch with SAME operation IDs
  -> Commit ACKs/unknown states to local DB
  -> Exit when budget/OS cancellation/conditions demand

When app foreground or OS grants another run
  -> Reconcile unknown receipts
  -> Resume from persisted pending operations
  -> UI reflects last server ACK; never assumes scheduled == synced
```

### 12.1. Những thứ cần lưu trong DB

Một operation có thể dùng schema sau:

```text
OutboxOperation {
  operationId: opaque UUID or stable generated ID
  accountScope: opaque account/tenant partition
  aggregateId: noteId or attachmentId
  mutationType: CREATE / UPDATE / DELETE / ATTACH
  payloadRef: local durable reference + content hash/version
  dependencyIds: optional ordered prerequisites
  state: PENDING / IN_FLIGHT / ACK_UNKNOWN / ACKED
       | BLOCKED_AUTH / BLOCKED_CONFLICT / FAILED_PERMANENT
  attemptCount: integer for diagnosis, not source of truth
  nextEligibleAt: optional business retry control
  lastErrorClass: optional sanitized error classification
  serverReceipt: optional operation ID/revision/version
  createdAt: wall clock with timezone/UTC semantics
}
```

Không nhất thiết triển khai đúng toàn bộ fields nếu API đơn giản hơn, nhưng **operation ID, owner, trạng thái và nguồn dữ liệu bền vững** là các phần cốt lõi để retry an toàn. `nextEligibleAt` chỉ là kiểm soát **không thử quá sớm theo chính sách của app**, không đảm bảo OS sẽ khởi động tại thời điểm đó.

### 12.2. Atomic write cho note và outbox

**Sai:**

```text
onSave():
    write Note to DB
    schedule worker
    later add outbox operation
```

Nếu app chết sau schedule nhưng trước khi ghi outbox, worker có thể chạy mà không biết có thay đổi cần gửi.

**Đúng về ý tưởng:**

```text
onSave():
    local DB transaction:
        upsert Note
        insert OutboxOperation(id=OP-101, owner=test-A, ...)
    after transaction commits:
        request scheduling (best effort)
    show "Saved locally"
```

Nếu scheduler submit thất bại, **operation vẫn trong DB** và có thể được đặt lịch lại khi foreground hoặc qua một reconciliation trigger khác. Nếu process chết giữa local commit và schedule, app phải có cơ chế quan sát outbox pending khi mở lại để đặt lịch lại.

### 12.3. Idempotency có hai tầng

**Tầng thiết bị:** tránh nhiều tác vụ chạy đồng thời trên cùng operation bằng transaction/lease/claim:

```text
tryClaim(opId, owner, leaseUntil):
    succeed only if operation remains eligible
    and no valid competing lease exists

on server ACK:
    transaction updates opId to ACKED, stores receipt
```

**Tầng backend:** hai request cùng operation ID/payload trong cùng security scope phải dẫn tới **một hiệu ứng nghiệp vụ** và trả lại receipt tương thích. Nếu client chết sau server commit nhưng trước DB ACK, lần retry có thể trùng network request, nên **lock local đơn lẻ không đủ**.

**Không gọi WorkManager “exactly once delivery”.** OS có thể hủy/rerun, app có thể tự enqueue nhiều lần; mục tiêu đúng là **idempotent effects** sau khi retry/reconcile.

### 12.4. Lưu tiến độ khi worker bị dừng

Một worker có thể xử lý nhiều operation; giả sử:

```text
T0 08:00:
  OP-101 PENDING
  OP-102 PENDING
  OP-103 PENDING
  OP-104 PENDING

T1 08:27 OS starts one attempt:
  OP-101 -> backend ACK -> local ACKED
  OP-102 -> backend COMMIT, response lost -> ACK_UNKNOWN
  OP-103 -> still PENDING (dependency/attempt budget)
  OP-104 -> still PENDING

OS stops process:
  DB preserves 1 ACKED + 1 ACK_UNKNOWN + 2 PENDING
  no operation is invented or discarded

T2 later opportunity / user opens app:
  reconcile OP-102 using same ID -> ACKED
  process OP-103 and OP-104 when eligible
  mark each ACKED only with actual server evidence
```

Đây là **một ví dụ kết quả**, không phải lịch OS buộc phải thực hiện. Server có thể chưa xử lý OP-102; khi đó tra cứu phải phân biệt “chưa có receipt” với “chắc chắn không commit”, theo hợp đồng idempotency/backoff.

### 12.5. Thứ tự và dependency

Không phải mọi operation đều có thể gửi độc lập. Nếu `OP-101` tạo ghi chú còn `OP-102` đính kèm media vào ghi chú đó, repo có thể cần xử lý theo dependency; một retry của OP-102 không được tự tạo một note mới chỉ để vượt lỗi. Nếu backend hỗ trợ client-generated note IDs và idempotent upsert, có thể đơn giản hóa dependency; nhưng đó là **hợp đồng riêng của backend**, không phải tính năng của scheduler.

### 12.6. Đừng dồn công việc vô hạn vào một lượt

Nếu có 10.000 operations pending, một lần BGAppRefreshTask hoặc WorkManager worker không nên kỳ vọng được chạy đủ lâu để upload tất cả:

- Giới hạn batch theo **số operation/bytes/thời gian** và điều kiện.
- Persist ACK sau các điểm an toàn, không chỉ cập nhật ở cuối batch.
- Nếu hết thời gian hoặc OS gọi cancellation, dừng tạo request mới và giữ pending.
- Re-register/schedule cơ hội tương lai theo platform khi còn việc.
- Tránh starvation: một media upload lớn không chặn mãi các operation metadata nhỏ nếu hợp đồng cho xử lý độc lập.
- Giới hạn tốc độ/retry theo server `Retry-After`, quota và trạng thái mạng để tiết kiệm pin.

## 13. Lifecycle và cancellation: bị dừng là đường bình thường

### 13.1. Worker có thể dừng ở bất kỳ ranh giới nào

Với `process death, expiration, quota exhaustion, foreground/back transition, memory pressure` hoặc người dùng hủy, app có thể không nhận một callback hoàn thành “đẹp”. Hãy đặt giả định mạnh:

> **Mọi đoạn không được commit bền vững có thể mất, mọi request mạng có thể đã tới server dù client không nhận được phản hồi, và lần thực thi kế tiếp có thể bắt đầu từ một tiến trình mới.**

Từ đó:

- Không dựa vào singleton/static field giữ operation index.
- Không giữ danh sách pending duy nhất trong ViewModel/Swift Task.
- Không xóa file local pending chỉ vì worker/coroutine bị dừng.
- Không tạo operation ID mới trên mỗi retry.
- Không đánh dấu complete trước khi có receipt xác nhận đúng.
- Xử lý duplicate callback/stop/expiration bằng state machine một chiều.

### 13.2. Cooperative cancellation

Android Kotlin coroutine cần truyền `CancellationException` ra ngoài, dừng network/DB loops đúng lúc và không tạo thêm request sau khi bị hủy. iOS Swift Task dùng `Task.isCancelled`/`Task.checkCancellation()` và các API hỗ trợ cancellation, đồng thời BGTask cần expiration handler.

Lưu ý **cancellation không chắc đã ngăn server commit**. Nếu request đã tới backend, dừng client không phải rollback. Kết quả đúng là `ACK_UNKNOWN`/reconciliation, không tự gắn `FAILED_NOT_SENT` trừ khi có bằng chứng request chưa đi.

### 13.3. Một job bị chạy lại không được thay đổi nghiệp vụ ngoài dự kiến

| Lần worker | Trạng thái backend trước | Hành vi đúng |
|---|---|---|
| Lần đầu, gửi OP-101 | Server chưa có | Commit một lần, trả receipt |
| Lần hai, retry OP-101 do mất ACK | Server đã commit | Trả receipt cũ/cùng hiệu ứng, không nhân đôi |
| Lần ba, app đã ACKED | Server đã commit | Không gửi lại theo outbox hoặc đối soát an toàn |
| Reconciliation sau logout | Owner không còn hợp lệ | Không dùng token khác, không gửi |
| Scheduler không chạy | Không có request mới | Local pending vẫn còn, UI trung thực |

Không thể chỉ tăng `attemptCount` rồi kết luận đã gửi dữ liệu — bộ đếm là dấu vết vận hành, không phải server receipt.

### 13.4. Session/owner fencing

Giả sử người dùng A logout lúc 08:25 rồi B login, nhưng scheduler vẫn gọi worker chứa scope A lúc 08:27:

1. Worker kiểm tra **account owner/session generation** trước khi đọc/đẩy outbox.
2. Không dùng “token hiện tại” của B cho operations thuộc A.
3. Nếu không còn authorization của A, đánh dấu/lưu `BLOCKED_AUTH` theo partition A, không xóa mù pending.
4. Không ghi dữ liệu/receipt của A vào bảng UI hiện tại của B.
5. Khi A đăng nhập lại, có thể reconcile các pending operation A theo chính sách.

Một scheduler request có thể sống lâu hơn màn hình hoặc session đăng nhập. **Quyền được OS cấp chạy code** không thay quyền **nghiệp vụ** gửi dữ liệu của một tài khoản.

## 14. Phân loại lỗi và chính sách retry

| Nhóm lỗi | Ví dụ | Cách xử lý |
|---|---|---|
| Không đủ constraint | Offline, charging required nhưng chưa sạc | Chờ điều kiện; không sửa outbox như lỗi dữ liệu |
| Tạm thời từ mạng | Timeout, DNS, 502/503 khi policy coi retryable | Giữ pending/ACK_UNKNOWN; retry có backoff |
| Rate limiting | HTTP 429 + `Retry-After` | Tôn trọng giới hạn server và scheduler; tránh retry nóng |
| Xác thực | HTTP 401/session hết hạn | Refresh token nếu policy cho phép; nếu cần user → BLOCKED_AUTH |
| Không có quyền | HTTP 403 | Không dùng token khác; báo quyền/owner |
| Xung đột version | HTTP 409 hoặc contract conflict | BLOCKED_CONFLICT, reconcile dữ liệu và user decision |
| Payload sai thật | 400/validation failure | FAILED_PERMANENT có nguyên nhân, không retry vô hạn |
| Server commit, ACK thất lạc | Request bị timeout sau gửi | ACK_UNKNOWN; query/retry same ID |
| Media file không còn | App-private file bị xóa trước upload | Lỗi attachment, giữ note text; không gửi file rỗng |
| OS expiration | BGTask expiration hoặc WorkManager stop | Cooperative cancel, giữ local operations |
| User force-stop/force-quit | Scheduler không được gọi | UI dùng trạng thái thực khi mở app, không nói worker failed |
| Thiếu dung lượng DB | Local persist lỗi | Báo lỗi local và không hứa durable save |

### 14.1. Backoff là chính sách tối thiểu thời gian chờ, không là lịch chắc chắn

Giả sử backoff exponential **nominal** bắt đầu 30 giây và nhân đôi:

| Lần retry sau một lỗi liên tiếp | Chờ nominal nếu không cap/jitter | Điều thực tế có thể xảy ra |
|---|---:|---|
| 1 | 30 giây | Scheduler có thể chạy muộn |
| 2 | 60 giây | OS có thể hoãn vì mạng/quota |
| 3 | 120 giây | Có thể chờ thêm do Battery Saver |
| 4 | 240 giây | App có thể bị force-stop hoặc OS giới hạn |

Đây là **bài tính mô hình**, không là khẳng định WorkManager luôn thực hiện đúng dãy thời gian trên mọi OS: version có minimum/max backoff, policy riêng và scheduling jitter. Để tránh nhiều clients cùng đổ về backend, sản phẩm có thể cần **jitter**/server hints; không cố gọi ngay khi server đang 429/503.

### 14.2. Retry nội bộ và OS retry không nên nhân nhau vô hạn

Nếu một worker gọi HTTP library retry 5 lần với delay và rồi trả `Result.retry()`, mỗi scheduled attempt có thể tạo nhiều network calls. Thêm hai tầng backoff thiếu kiểm soát có thể bùng requests và pin:

```text
1 WorkManager attempt
  -> SDK retry 5 requests
  -> Result.retry
  -> WorkManager schedules another attempt
  -> SDK retry 5 more requests ...
```

Đặt một **retry budget thống nhất**: cho phép một hoặc một ít retries rất ngắn khi foreground/packet loss thật sự nhỏ; với work nền thường prefer kết thúc attempt và nhờ scheduler cấp lại cơ hội phù hợp, kết hợp server idempotency. Không hardcode con số universal cho mọi loại API.

### 14.3. Hard failure khác việc chưa được cấp lượt chạy

Nếu user nhìn màn hình và thấy “Chưa được gửi”, nguyên nhân có thể là:

- **Chưa có lần OS start** từ khi lưu.
- Đã start nhưng network constraint bị thay đổi.
- Đã gửi và backend trả lỗi.
- Đã gửi thành công nhưng ACK mất.
- Auth cần user đăng nhập.

UI có thể gom thành “Chưa đồng bộ” nhưng khi debug/test cần phân loại. Đừng gán nhãn `FAILED` cho pending vì scheduler chưa có cơ hội chạy; điều đó làm metric lỗi giả và có thể khiến người dùng bấm lại nhiều lần tạo bản ghi trùng.

## 15. UX và độ tin cậy khi không thể hứa lịch chạy

### 15.1. Copywriting trung thực

| Tình trạng | Thông điệp nên dùng | Tránh |
|---|---|---|
| Local commit thành công | “Đã lưu trên thiết bị” | “Đã gửi lên máy chủ” |
| Có outbox pending | “Chờ đồng bộ khi có mạng và hệ thống cho phép” | “Đồng bộ chắc chắn trong 15 phút” |
| Không có mạng | “Đang offline · 4 thay đổi chưa gửi” | “Máy chủ bị lỗi” |
| BGTask chưa có lượt chạy | “Chưa có lần đồng bộ nền mới” | “Ứng dụng bị lỗi đồng bộ” |
| 2/4 operations ACKED | “Đã gửi 2/4 thay đổi” khi số liệu chính xác | “Mọi dữ liệu đã đồng bộ” |
| ACK_UNKNOWN | “Đang xác minh kết quả gửi” | “Gửi thất bại — tạo bản mới” |
| Auth hết hạn | “Cần đăng nhập để tiếp tục gửi” | “Thử lại liên tục trong nền” |
| Server ACK tất cả thay đổi | “Đã đồng bộ lúc …” với timestamp thật | “Đã đồng bộ” từ WorkInfo success |

### 15.2. Người dùng có thể chủ động làm gì?

- Xem **trạng thái local, số pending, lần ACK gần nhất**, không chỉ spinner.
- Khi có mạng và app đang foreground, bấm **“Đồng bộ ngay”** để app thực hiện một attempt có tiến độ.
- Sửa xung đột, đăng nhập lại hoặc giải quyết file attachment thiếu.
- Không phải tự vào Settings tắt tối ưu pin chỉ để app thực hiện một việc trì hoãn nhỏ.
- Có thể tiếp tục nhập/lưu offline dù scheduler không chạy.
- Không bị chặn Save vì notifications permission bị denied.

Nếu công việc thật sự cấp bách, sản phẩm cần nói rõ **điều kiện cần làm trong app foreground** hoặc cung cấp server-side alternative; không làm người dùng tin job nền chắc chắn sẽ xử lý đúng hạn.

### 15.3. Accessibility

Trạng thái đồng bộ cần có label/readable text, không chỉ vòng quay màu xanh:

- TalkBack/VoiceOver đọc được “Đã lưu trên thiết bị, 3 thay đổi đang chờ”.
- Bấm nút Refresh bằng bàn phím/switch access khi có.
- Kết quả mới không lấy focus bất ngờ từ trường văn bản đang nhập.
- Dynamic Type/phông lớn không che thông điệp trạng thái.
- Lỗi cần xác thực/ xung đột có hành động điều hướng rõ.
- Không nháy snackbar mỗi khi scheduler chạy một attempt; UI có thể hiển thị tiến độ gộp theo thao tác.

### 15.4. Trạng thái nên dựa trên database, không từ lifecycle callback của UI

Nếu một WorkManager worker cập nhật note khi Activity đang bị destroy/recreate, UI mới có thể đọc DB và hiển thị trạng thái đúng. Với SwiftUI, việc BGTask chạy khi view không tồn tại không nên buộc view phải có observer singleton sống mãi. Repository + observable state/database notifications là cách tách nhiệm vụ khỏi UI, nhưng mọi callback phải kiểm tra owner/session.

## 16. Quan sát và đo quyền quyết định lịch chạy bằng số liệu thật

### 16.1. Scheduler request không có metric duration của một lần chạy

Một báo cáo nền cần ghi ít nhất:

```text
workRequestId / schedulerKind / appVersion / deviceOS
requestedAtWallTime
earliestEligibleAt (if set)
requiredConstraints: network, charging, etc.
constraintsObservedAt (when app can observe, may be incomplete)
actualWorkerStartAt (only if a run happened)
actualWorkerStopAt / durationMonotonic
attemptNumber and OS/worker stop reason when exposed
outboxBefore and outboxAfter
serverReceiptsMatched / ackUnknown
nextRetryEligibleAt (policy, not actual scheduling promise)
accountScope: opaque and sanitized
result: completed / retry requested / stopped / no observed run
```

Lưu riêng **thời điểm ghi operation** và **thời điểm tạo WorkRequest**, vì đôi khi app commit local xong nhưng chưa enqueue vì bị kill. Nếu file đã có trong outbox mà không có request record, đó là **khoảng trống phải được reconciliation**, không phải lỗi server.

### 16.2. Độ trễ nào cần dùng trong product KPI?

| Metric | Định nghĩa | Vì sao có ích |
|---|---|---|
| Scheduling submission latency | EnqueueResult/submit time trừ local commit time | Tìm lỗi app chậm gửi yêu cầu |
| Eligibility wait | Thời gian do constraint chưa thỏa, nếu quan sát được | Tách offline khỏi OS delay |
| OS scheduling delay | ActualStart trừ earliest eligible được quan sát đáng tin | Đánh giá mức trì hoãn **không phải bảo đảm** |
| Attempt runtime | Monotonic stop – start | Tìm task quá nặng/bị expiration |
| Time to first ACK | Receipt time – local commit | KPI người dùng quan tâm hơn “worker có chạy” |
| Outbox age p50/p95 | Tuổi operation chưa ACK | Tìm backlog/starvation |
| Fraction unconfirmed | Số PENDING/ACK_UNKNOWN chia tổng theo cách định nghĩa | Nêu phần dữ liệu vẫn có rủi ro chưa lên server |
| Battery/network budget | Bytes, wakeups, CPU, năng lượng theo công cụ | Cân bằng frequency và tài nguyên |

**Cẩn thận với dữ liệu thiếu:** nếu BGTask không chạy, `actualWorkerStartAt` phải là **null/not observed**, không điền bằng `earliestBeginDate`. Nếu không quan sát được khi nào network constraint trở thành true vì app bị suspend, không tính một OS delay chính xác từ một timestamp được đoán.

### 16.3. Bảng thời gian có kết quả giả định cho CV-061

| Sự kiện | Giờ giả định | Dữ liệu có thể khẳng định |
|---|---|---|
| Local note/outbox transaction commit | 08:00 | 4 operations pending, local saved |
| App gửi WorkManager request | 08:00:02 | Scheduler request submitted, chưa có server ACK |
| Thiết bị có mạng trở lại | 08:20 | Điều kiện kết nối có thể đủ, backend vẫn có thể lỗi |
| OS cấp lượt worker | 08:27 | Actual start; chênh lệch 27 phút so local commit |
| OP-101 server ACK | 08:27:xx | OP-101 có receipt đúng owner/ID |
| OP-102 server commit, ACK mất | 08:28:xx | OP-102 phải được ghi ACK_UNKNOWN nếu runtime không xác minh được |
| OS dừng work attempt | Sau đó, không ấn định | OP-103/104 vẫn PENDING |
| User mở app | 09:00 | UI đọc DB, có thể trigger foreground reconciliation |

Không cần ép mọi sự kiện có timestamp chính xác đến giây nếu không có quan sát; các giá trị `xx` thể hiện **chưa có số liệu giả được ấn định**. Có thể viết báo cáo:

```text
At 09:00:
  local note CV-061 exists
  total operations: 4
  ACKED: 1
  ACK_UNKNOWN: 1
  PENDING: 2
  server state for OP-102: requires reconciliation
  UI: "Đã lưu trên thiết bị · 3 thay đổi chưa xác nhận"
```

**3 chưa xác nhận = 1 ACK_UNKNOWN + 2 PENDING**. Không nói “3 chắc chắn chưa gửi”; OP-102 có thể đã commit. Sau khi OP-102 được xác minh, ACKED=2 và còn 2 PENDING; sau khi OP-103/104 được server ACK, ACKED=4 và số chưa xác nhận về 0.

### 16.4. Android: nguồn quan sát

Trong môi trường thử:

- **WorkManager WorkInfo/WorkManager Inspector**: trạng thái request, số attempt và các dữ liệu WorkManager cung cấp; **không suy backend ACK từ WorkInfo**.
- **Android Studio Profiler/Perfetto**: CPU scheduling, network, wakelocks và khoảng thực thi trên thiết bị có khả năng trace; kết quả phụ thuộc version/tool.
- **Android JobScheduler diagnostics** khi thiết bị/quyền cho phép: jobs pending, constraints và những lý do diagnostic có thể xem; không coi output là hợp đồng OS sẽ chạy.
- **ADB batterystats/Doze/App Standby test tools**: hỗ trợ tái hiện constraint/power state trên **test device** được phép; không tự áp đặt thay đổi đó lên thiết bị người dùng.
- **Log của ứng dụng đã giảm nhạy cảm**: request ID, wall time, actual worker start, attempts, server receipt class, outbox count; không log token/payload/note text.

Lệnh read-only tham khảo để người học biết dạng công cụ, **chưa chạy trong bài**:

```bash
adb shell dumpsys jobscheduler
adb shell dumpsys deviceidle
adb shell dumpsys batterystats
```

Một số lệnh/field có thể không được truy cập đầy đủ trên retail OS; **không diễn giải output “jobscheduler không thấy tên WorkManager” là công việc chưa được xếp hàng** nếu đang dùng scheduler fallback hoặc tool không hiển thị đúng. Không dùng lệnh thay đổi Doze/quota trên máy cá nhân nếu chưa có permission và quy trình khôi phục test.

### 16.5. iOS: nguồn quan sát

- **Xcode debugging/Console/OSLog signposts**: trong thời gian OS cấp BGTask, ghi event begin/expiration/completion với ID test đã giảm nhạy cảm.
- **Instruments**: CPU/network/energy-related traces theo tool/version; có thể là chỉ số tương đối, không phải mA tuyệt đối.
- **BackgroundTasks debug/test facilities** (nếu SDK hỗ trợ): kích hoạt handler trong môi trường development để thử logic expiration/failure; **không chứng minh lịch iOS production**.
- **URLSession background delegate logs**: task ID, response/error, progress và background events; vẫn phải đối soát server receipt trong app database.
- **Device settings**: Background App Refresh, Low Power Mode, network conditions và force-quit state ghi theo thiết bị thật.

Simulator có thể giúp kiểm thử đường state và handler, **không thay** thời gian cơ hội BGTask, power/quota và networking trên iPhone thật. Không dùng một lượt mô phỏng handler rồi kết luận iOS sẽ đánh thức app mỗi 30 phút.

### 16.6. Không đo lường bằng cách tự tạo tác vụ không cần thiết

Một framework telemetry riêng gửi HTTP mỗi phút để đo “worker đã chạy chưa” có thể tự làm hao pin và thay đổi behavior cần đo. Nên ghi event **local bounded logging**, truyền số liệu đã giảm nhạy cảm khi app được cấp cơ hội network, và đặt retention. Không giữ mọi operation/timestamp chi tiết mãi chỉ phục vụ dashboard.

## 17. Chi phí pin và nguyên tắc gom việc

Một trong những lý do OS quyết định lịch chạy là tránh nhiều app đánh thức CPU/radio liên tục. App cũng được lợi nếu:

- Gom operations nhỏ thành batch khi backend contract cho phép.
- Đặt constraints phù hợp thay vì retry network liên tục lúc offline.
- Dừng khi server 429/503 và nhường cơ hội theo backoff.
- Tránh schedule hàng trăm one-time jobs cho hàng trăm item có thể xử lý qua một outbox drain.
- Dùng ưu tiên user-visible cho việc user cần theo dõi ngay, deferred scheduling cho việc có thể đợi.
- Giữ payload nhỏ, tránh upload lại video đã ACK.
- Không chạy polling nền chỉ vì muốn “cập nhật thanh trạng thái”.

### 17.1. Bài tính số lần đánh thức (chỉ minh họa)

Giả sử một app nghĩ cần kiểm tra server **mỗi 15 phút** cả ngày:

\[
24\times 60 / 15 = \boxed{96\ \text{lần kiểm tra/ngày (trên giấy)}}.
\]

Nếu gom thành **8 cửa sổ hợp lệ/ngày**, số lần *dự kiến có thể yêu cầu kiểm tra* ít hơn về mặt lịch (96 so với 8, tỷ lệ 12:1). **Đây không phải phép đo năng lượng hay đảm bảo có đúng 8 lần chạy**. OS có thể gộp/dời hoặc không cấp lượt, còn việc gộp quá ít có thể làm freshness không đáp ứng sản phẩm.

### 17.2. Bài toán kinh doanh là freshness, không phải tick count

Nếu người dùng chỉ cần ghi chú được đồng bộ trong vài giờ khi có kết nối và app thường được mở trong ca làm, chờ OS batching có thể hợp lý. Nếu người dùng cần xác nhận **trước khi rời hiện trường**, app cần hành động gửi foreground rõ ràng và chờ server receipt; không hứa periodic job sẽ chạy kịp lúc. Lịch chạy càng cố chính xác càng cần chứng minh mục đích, quyền API và ngân sách pin.

### 17.3. Không đưa dữ liệu nhạy cảm vào job metadata

WorkManager `inputData`, task identifiers, OS diagnostic logs và BGTaskScheduler identifiers có thể tồn tại trên thiết bị hoặc trong báo cáo debug. Không nhét access token, ảnh, lời nhắn riêng tư hoặc email thật vào scheduler payload. Dùng opaque IDs tham chiếu đến **repository đã được bảo vệ**, kiểm tra authorization khi worker thực sự chạy.

## 18. Đặc tả policy có thể unit test trước khi OS thực thi

Vì scheduling thực phụ thuộc OS, code nghiệp vụ nên có một lớp **quyết định thuần**:

```text
Input:
  outbox count/age
  account session state
  network preference
  user foreground action?
  estimated bytes and battery cost
  business deadline and actual server receipt freshness

Output:
  NoWork
  DeferredWithNetworkConstraint
  DeferredRequiresCharging
  UserVisibleImmediateAttempt
  NeedsUserAuthentication
  ConflictResolution
```

Đầu ra là **ý định của app**; chỉ sau đó adapter Android/iOS mới gửi request theo API và hạn chế tương ứng. Điều này giúp giữ cùng policy ở mức sản phẩm giữa hai nền tảng mà không tưởng lầm OS implementations giống nhau.

### 18.1. Kotlin: policy thuần cho một số trường hợp

```kotlin
data class SyncIntentContext(
    val pendingOperations: Int,
    val authenticated: Boolean,
    val userTappedSyncNow: Boolean,
    val estimatedPendingBytes: Long
)

enum class SchedulingIntent {
    NONE,
    NEED_LOGIN,
    FOREGROUND_SYNC_ATTEMPT,
    DEFERRED_NETWORK,
    DEFERRED_NETWORK_AND_CHARGING
}

fun chooseSchedulingIntent(
    input: SyncIntentContext
): SchedulingIntent {
    require(input.pendingOperations >= 0)
    require(input.estimatedPendingBytes >= 0)

    if (input.pendingOperations == 0) return SchedulingIntent.NONE
    if (!input.authenticated) return SchedulingIntent.NEED_LOGIN
    if (input.userTappedSyncNow) {
        return SchedulingIntent.FOREGROUND_SYNC_ATTEMPT
    }
    return if (input.estimatedPendingBytes > 100L * 1024 * 1024) {
        // Giả định chính sách sản phẩm: file batch >100 MiB
        // có thể đợi sạc; không phải giới hạn OS.
        SchedulingIntent.DEFERRED_NETWORK_AND_CHARGING
    } else {
        SchedulingIntent.DEFERRED_NETWORK
    }
}
```

**Con số 100 MiB chỉ là policy giả của bài**, không phải ranh giới do Android đặt. Một media file 101 MiB có thể cần gửi ngay vì người dùng yêu cầu; nhánh `userTappedSyncNow` được xét trước để thể hiện điều đó, nhưng thực hiện vẫn phải chịu network/OS/permission và feedback cho người dùng.

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class SchedulingIntentPolicyTest {
    @Test
    fun emptyOutboxDoesNotSchedule() {
        assertEquals(
            SchedulingIntent.NONE,
            chooseSchedulingIntent(
                SyncIntentContext(0, true, false, 0L)
            )
        )
    }

    @Test
    fun foregroundIntentIsNotSilentlyDelayed() {
        assertEquals(
            SchedulingIntent.FOREGROUND_SYNC_ATTEMPT,
            chooseSchedulingIntent(
                SyncIntentContext(4, true, true, 500L)
            )
        )
    }

    @Test
    fun missingAuthRequiresUser() {
        assertEquals(
            SchedulingIntent.NEED_LOGIN,
            chooseSchedulingIntent(
                SyncIntentContext(4, false, false, 500L)
            )
        )
    }

    @Test
    fun smallOutboxUsesDeferredNetwork() {
        assertEquals(
            SchedulingIntent.DEFERRED_NETWORK,
            chooseSchedulingIntent(
                SyncIntentContext(4, true, false, 500L)
            )
        )
    }
}
```

Các unit tests này **chưa chạy trong tài liệu** và **không chứng minh WorkManager thực thi hay thời điểm OS chọn**. Chúng chỉ xác nhận thuật toán chọn intent từ các tham số giả. Với app thật cần validate account owner, attachment constraints, data saver/metered policy và server-side requirements ngoài hàm mẫu.

### 18.2. Swift: cùng quyết định nghiệp vụ, adapter khác

```swift
import Foundation

struct SyncIntentInput {
    let pendingOperations: Int
    let authenticated: Bool
    let userTappedSyncNow: Bool
    let estimatedPendingBytes: Int64
}

enum SchedulingIntent: Equatable {
    case none
    case needsLogin
    case foregroundAttempt
    case deferredNetwork
    case deferredNetworkAndPower
}

func chooseSchedulingIntent(
    _ value: SyncIntentInput
) -> SchedulingIntent {
    guard value.pendingOperations > 0 else { return .none }
    guard value.authenticated else { return .needsLogin }
    if value.userTappedSyncNow { return .foregroundAttempt }
    if value.estimatedPendingBytes > 100 * 1024 * 1024 {
        return .deferredNetworkAndPower
    }
    return .deferredNetwork
}
```

```swift
import XCTest

final class SchedulingIntentTests: XCTestCase {
    func testOfflineOutboxStillNeedsProcessing() {
        let result = chooseSchedulingIntent(
            SyncIntentInput(
                pendingOperations: 4,
                authenticated: true,
                userTappedSyncNow: false,
                estimatedPendingBytes: 1_024
            )
        )
        XCTAssertEqual(result, .deferredNetwork)
    }

    func testManualSyncNeedsForegroundAttempt() {
        let result = chooseSchedulingIntent(
            SyncIntentInput(
                pendingOperations: 4,
                authenticated: true,
                userTappedSyncNow: true,
                estimatedPendingBytes: 1_024
            )
        )
        XCTAssertEqual(result, .foregroundAttempt)
    }
}
```

**Giới hạn của mẫu Swift:** input invalid/negative cần được validate ở boundary trước khi gọi hoặc đổi thành throwing API. Việc trả `deferredNetworkAndPower` không có nghĩa iOS lập tức có BGProcessingTask; adapter phải kiểm tra capability, scheduling permission/config và có fallback giữ outbox. Phép so Kotlin/Swift chỉ nhằm giữ **policy về giá trị sản phẩm**, không ép scheduler hai OS hành xử giống nhau.

### 18.3. Test OS-independent cho trạng thái SYNCED

```kotlin
data class OutboxCounts(
    val total: Int,
    val acked: Int,
    val ackUnknown: Int,
    val pending: Int
)

fun allKnownOperationsConfirmed(counts: OutboxCounts): Boolean {
    require(counts.total >= 0)
    require(counts.acked >= 0)
    require(counts.ackUnknown >= 0)
    require(counts.pending >= 0)
    return counts.acked == counts.total &&
        counts.ackUnknown == 0 &&
        counts.pending == 0
}
```

Hàm này chỉ minh họa một snapshot **không có trạng thái BLOCKED**; trong production cần tính đủ mọi trạng thái chưa ACK và transactionally consistent snapshot. Nếu counts tổng=4, acked=1, ackUnknown=1, pending=2 thì trả false; sau khi cả bốn operation ACKED thì true. **WorkInfo.SUCCEEDED/BGTask success không được tham gia phép quyết định này**.

## 19. Chiến lược kiểm thử scheduler khi không kiểm soát được OS

### 19.1. Unit test không thể ép OS tạo lịch sản xuất

Một lỗi tư duy thường gặp: kiểm thử WorkManager với fake scheduler hoặc gọi BGTask handler bằng công cụ debug, sau đó kết luận “OS sẽ chạy cứ 30 phút”. Thực tế:

- **Unit test** xác minh business policy, outbox, idempotency, retry, cancellation.
- **Integration test** có thể dùng WorkManager test framework, fake Constraints/Clock/Networking và mock backend để tái hiện nhiều state path nhanh, ổn định.
- **Device OS test** quan sát eligibility/actual start/expiration qua Android/iOS versions thật và power/network settings.
- **Longitudinal/field diagnostics** có thể cho biết độ trễ trong sử dụng thực theo privacy/consent, nhưng không tạo guarantee cho mỗi người dùng.

Test unit “worker được gọi khi đủ constraint” không thể chứng minh **hệ điều hành bắt buộc gọi worker khi đủ constraint**. Tương tự, test fake BGTask expiration không thể xác minh iOS sẽ cấp lượt run.

### 19.2. Định nghĩa expected của test nền

**Sai:** “App lưu lúc 08:00; worker phải chạy 08:15 dù thiết bị offline, Battery Saver và user force-stop.”

**Đúng hơn:**

1. Outbox được commit đúng khi app Save.
2. Khi OS không cấp lượt, dữ liệu không mất hoặc bị đánh dấu SYNCED giả.
3. Nếu OS cấp lượt, worker tuân theo owner, dependencies và retry policy.
4. Nếu OS ngắt, operation chưa ACK vẫn nằm trong store.
5. Nếu user mở app, foreground path có thể reconcile và hiển thị đúng trạng thái.
6. Nếu server commit nhưng ACK mất, retry cùng ID không tạo hiệu ứng trùng.
7. Kết quả test ghi **actual run** nếu có, nhưng không đánh dấu FAIL chỉ vì một lượt OS bị hoãn khi product contract cho phép trì hoãn.

**Ngoại lệ:** nếu sản phẩm có SLA thực, test cần xác minh SLA và phân tích vì sao kiến trúc không thể đáp ứng trên mobile OS; không đổi expected để che lỗi mà phải thiết kế lại.

### 19.3. Test Android

Nhóm thử:

- **Unit/WorkManager testing API:** giả constraints và worker results ở môi trường test; xác minh `Result.retry`/unique work/periodic policy.
- **Instrumentation:** ghi outbox, kill app process/rotate/background, đổi network và kiểm tra local durability.
- **Thiết bị thật:** Doze/App Standby/Battery Saver/OEM background policies, quota, expedited fallback và user force-stop theo OS có hỗ trợ.
- **Server test hook:** drop ACK sau backend commit, throttle 429 và trả receipt cũ khi retry cùng operation ID.

Khi dùng các công cụ chế độ Doze/standby trên Android test device, phải ghi hành động setup/reset, không thay setting trên thiết bị người khác hay đưa máy vào trạng thái làm mất dữ liệu. **WorkManager Inspector không tự thay thế backend receipt logs.**

### 19.4. Test iOS

Nhóm thử:

- **Unit fake BGTask host:** tự gọi handler, mô phỏng expiration/cancellation và assert `setTaskCompleted` được điều phối đúng một lần.
- **Background URLSession integration:** thử upload từ file app-private thật, app vào nền/OS terminate theo test protocol, kiểm tra delegate restoration và server ACK.
- **iPhone thật:** Background App Refresh on/off, Low Power Mode, mạng mất/có lại, app vừa dùng/vắng mặt lâu, iOS version mục tiêu.
- **Force-quit semantics:** ghi riêng thao tác user kill app với OS suspend/termination; không kỳ vọng silent push/BGTask hoạt động giống nhau.
- **Foreground reconciliation:** khi user mở lại, app đọc pending DB và không lấy “không có BGTask callback” làm lý do xóa dữ liệu.

Khi BGTaskScheduler không cung cấp một thời điểm chạy sản xuất có thể lặp chính xác, test thiết kế theo **invariants và phân phối độ trễ được quan sát**, không theo một timestamp hardcoded.

### 19.5. Cần test cả trường hợp không chạy

Trường hợp **OS chưa gọi worker trong suốt khoảng test** vẫn cung cấp bằng chứng quan trọng: dữ liệu outbox còn, UI trung thực, user có thể làm mới foreground, app không dùng một vòng polling giả để “né OS”. Test không chạy nên khác:

- **No run observed**: xác nhận đúng trong nhật ký test.
- **BLOCKED**: test không thể quan sát vì thiếu thiết bị/công cụ/điều kiện.
- **FAIL**: invariant bị vi phạm, ví dụ dữ liệu mất, sai owner, báo SYNCED giả.

Đừng ghi "OS scheduler bug" chỉ vì chưa chạy ở thời điểm mong muốn, khi không có SLA từ OS.

## 20. Ma trận kiểm thử quyền quyết định lịch chạy của hệ điều hành

**Danh sách dưới đây chưa được thực thi.** Các mã `BGW-01..BGW-72` nhằm giúp thiết kế phòng thí nghiệm và sản phẩm. Dùng `PASS` nếu có actual/evidence, `FAIL` khi expected sai, `BLOCKED` nếu không có điều kiện tái hiện, `N/A` nếu API thực sự không áp dụng và ghi rõ nguyên nhân. Khi OS chưa cấp cơ hội, phải phân biệt test quan sát delay với test cần thực hiện callback.

### 20.1. Tư duy lịch chạy và tình huống không có cơ hội

| Mã | Tiền điều kiện/thao tác | Kết quả cần xác minh | Lớp |
|---|---|---|---|
| **BGW-01** | User lưu CV-061 khi offline | Local note và 4 operations trong outbox được commit, UI báo local saved | DB/UX |
| **BGW-02** | App submit request lịch thành công | Không tự đánh dấu operations là SYNCED | Unit/UI |
| **BGW-03** | Scheduler chưa gọi worker 30 phút | Outbox không mất, không có “server ACK” giả | Reliability |
| **BGW-04** | Mạng chuyển từ OFF sang ON | App/scheduler vẫn chịu OS điều phối, không hứa start ngay | OS behavior |
| **BGW-05** | Request có initial delay/earliestBeginDate | UI không hứa chạy chính xác ở mốc sớm nhất | Semantics |
| **BGW-06** | Work có network constraint và mạng không có | Không cố chạy HTTP vô hạn; pending giữ nguyên | Constraint |
| **BGW-07** | Network CONNECTED nhưng backend unreachable | Runtime phân loại transient, retry theo policy | HTTP |
| **BGW-08** | Có business deadline 09:00 nhưng app offline | App cảnh báo chưa gửi; không giả scheduler đáp ứng SLA | Product |
| **BGW-09** | Server-side scheduled task có dữ liệu đã upload | Không đòi điện thoại còn thức cho phần xử lý ở backend | Architecture |
| **BGW-10** | So 08:00 save, 08:20 network, 08:27 start (fixture) | Tính đúng 27 phút từ save, 7 phút từ network | Metrics |
| **BGW-11** | Không quan sát được thời điểm network đủ điều kiện | Không tự điền metric OS delay như số đo thật | Evidence |
| **BGW-12** | User chỉnh giờ/timezone giữa test | DueAt/monotonic runtime xử lý đúng ý nghĩa | Clock |

### 20.2. Android WorkManager, JobScheduler và power policy

| Mã | Tiền điều kiện/thao tác | Kết quả cần xác minh | Lớp |
|---|---|---|---|
| **BGW-13** | OneTimeWorkRequest NETWORK CONNECTED | Đăng ký được, không giả actual start trước khi scheduler gọi | Android |
| **BGW-14** | Enqueue unique work nhiều lần khi pending | Không tạo hàng loạt worker cạnh tranh cùng operation | Android unique |
| **BGW-15** | Operation mới được thêm khi worker sắp finish | Có foreground/reconcile/enqueue path để không bỏ sót | Race |
| **BGW-16** | CoroutineWorker trả `Result.retry()` sau transient | Outbox chưa ACK còn, backoff là eligibility chứ không SLA | Android retry |
| **BGW-17** | Worker bị cancel giữa upload | Cancellation không bị swallow; pending/ACK_UNKNOWN còn | Coroutine |
| **BGW-18** | Worker `Result.success()` nhưng còn BLOCKED_AUTH trong DB | UI không hiển thị toàn bộ dữ liệu đã SYNCED | Domain |
| **BGW-19** | PeriodicWorkRequest interval 30 phút | Không đòi start đúng từng phút 00/30 | Android periodic |
| **BGW-20** | Periodic work có requiresCharging và máy không sạc | Không giả network readiness là đủ điều kiện | Android constraints |
| **BGW-21** | Android Doze/idle trên test device | Có thể bị hoãn; local data và retry policy còn đúng | Android device |
| **BGW-22** | Android App Standby restricted | Tần suất có thể giảm, không xóa pending vì ít lượt chạy | Android device |
| **BGW-23** | Battery Saver bật/tắt | Không chạy polling trái policy, UI freshness đúng | Android battery |
| **BGW-24** | Expedited quota hết | Fallback non-expedited/handling theo OutOfQuotaPolicy | Android expedited |
| **BGW-25** | User force-stop ứng dụng | Không hứa worker vẫn tự chạy ngay trong force-stop | Android force-stop |
| **BGW-26** | OS kill process rồi app được mở lại | Work/outbox reconciliation và owner state đúng | Android recovery |
| **BGW-27** | Device reboot sau local commit | DB tồn tại; work reschedule/reconcile theo hỗ trợ OS | Android reboot |
| **BGW-28** | FGS attempt từ background trái restriction | Handle fail/deny, không giả được quyền chạy bất tận | Android FGS |

### 20.3. iOS BGTaskScheduler, URLSession và người dùng

| Mã | Tiền điều kiện/thao tác | Kết quả cần xác minh | Lớp |
|---|---|---|---|
| **BGW-29** | BGAppRefresh identifier đăng ký đúng cấu hình | Handler được setup, submit errors không làm mất outbox | iOS setup |
| **BGW-30** | `earliestBeginDate` +30 phút | Không hiển thị lời hứa run tại +30 phút | iOS semantics |
| **BGW-31** | BGTaskScheduler submit thất bại | Log sanitized, vẫn còn outbox, foreground fallback | iOS errors |
| **BGW-32** | iOS chưa cấp BGAppRefreshTask trong ngày test | Outbox/freshness đúng, không tự báo system bug | iOS OS decision |
| **BGW-33** | BGAppRefreshTask được gọi | Chỉ xử lý bounded batch, không chờ vô hạn | iOS handler |
| **BGW-34** | BGTask expiration trong lúc HTTP pending | Cancel hợp tác, trạng thái local bền, không double completion | iOS expiration |
| **BGW-35** | Async completion và expiration tới gần đồng thời | `setTaskCompleted` đúng một lần theo coordinator | iOS race |
| **BGW-36** | BGProcessingTask yêu cầu network | Không coi mạng kết nối là lời hứa backend reachable | iOS processing |
| **BGW-37** | BGProcessingTask có requiresExternalPower=true | Khi không sạc, không giả OS phải cấp lượt | iOS power |
| **BGW-38** | Background App Refresh bị tắt | App không hứa periodic refresh vẫn diễn ra | iPhone settings |
| **BGW-39** | Low Power Mode hoạt động | UI/pending đúng; quan sát OS decision không suy SLA | iPhone power |
| **BGW-40** | User force-quit app | Không hứa BGTask/silent push sẽ khởi động lại như OS kill | iOS force-quit |
| **BGW-41** | URLSession background upload file bền vững | File owner/path hợp lệ, completion được map theo stable ID | iOS transfer |
| **BGW-42** | URLSession upload từ transient picker URL hết quyền | Không mark SYNCED; import/copy hoặc báo lỗi an toàn | iOS file access |
| **BGW-43** | Remote server ACK mất sau background upload | Client giữ ACK_UNKNOWN, reconcile same operation ID | iOS networking |
| **BGW-44** | Background URLSession completion đến sau account switch | Không ghi receipt A sang B hoặc dùng token B | iOS security |

### 20.4. Outbox, idempotency, lỗi mạng và khôi phục

| Mã | Tiền điều kiện/thao tác | Kết quả cần xác minh | Lớp |
|---|---|---|---|
| **BGW-45** | App crash sau local transaction, trước enqueue | Khi app chạy lại, pending được phát hiện/schedule | Crash window |
| **BGW-46** | App crash giữa network và local ACK | Retry/reconcile không tạo operation ID mới | Crash window |
| **BGW-47** | Server đã ACK OP-101 | DB ghi ACKED và receipt đúng account/operation | Persistence |
| **BGW-48** | Server commit OP-102, response bị drop | DB ghi ACK_UNKNOWN, không đánh FAILED_NOT_SENT | Network fault |
| **BGW-49** | Retry OP-102 cùng ID sau ACK loss | Backend một hiệu ứng, trả prior receipt hợp lệ | Idempotency |
| **BGW-50** | OP-103 phụ thuộc note chưa tạo ở server | Worker chờ dependency, không gửi operation sai thứ tự | Dependencies |
| **BGW-51** | User offline, tạo thêm note khi worker bị hủy | Note/outbox mới vẫn nằm trong DB, không mất | Offline |
| **BGW-52** | Chuyển account A → B khi A còn pending | Worker không dùng token B xử lý operations A | Owner fencing |
| **BGW-53** | Hết auth giữa worker | Persist BLOCKED_AUTH, không retry mãi với token sai | Auth |
| **BGW-54** | Server trả 409 conflict | BLOCKED_CONFLICT, không giả request được ACK | Business |
| **BGW-55** | Server trả 429 + Retry-After | Backoff/tôn trọng quota, không tạo retry storm | Rate limit |
| **BGW-56** | Một attempt xử lý được 1/4 operations rồi OS kill | Persist ACK từng operation, còn lại có state đúng | Partial progress |
| **BGW-57** | Long media upload còn pending nhưng cleanup cache chạy | Không xóa bản file bền duy nhất trước ACK/policy | File retention |
| **BGW-58** | Một server receipt có account/op ID khác | Reject receipt, không mark operation của A SYNCED | Security |
| **BGW-59** | Cùng operation bị hai workers claim gần đồng thời | Lease/local serialization + backend idempotency chống duplicate effect | Concurrency |
| **BGW-60** | Sau reconciliation đủ OP-101..104 ACKED | Chỉ lúc này mới đánh toàn bộ snapshot SYNCED | E2E |

### 20.5. UX, đo đạc và phát hành

| Mã | Tiền điều kiện/thao tác | Kết quả cần xác minh | Lớp |
|---|---|---|---|
| **BGW-61** | User chỉ lưu local khi notifications denied | Lưu/sync vẫn có thể hoạt động, không phụ thuộc push permission | Permissions |
| **BGW-62** | OS không chạy scheduler, user mở app | Local data hiển thị ngay; có foreground reconciliation | UX |
| **BGW-63** | User bấm “Đồng bộ ngay” | Foreground progress/retry, kết quả theo server receipt | User action |
| **BGW-64** | UI hiển thị last sync và pending | Timestamp dựa ACK, không dựa enqueue/work success | UI truth |
| **BGW-65** | TalkBack/VoiceOver/font lớn | Có text/status/action rõ, không spinner-only | Accessibility |
| **BGW-66** | Test chạy chỉ trên simulator/emulator | Không tuyên bố đo được Doze/iOS production scheduling | Evidence |
| **BGW-67** | Ghi nhận một job chạy muộn | Log actual start và eligibility có thể biết, không tự suy SLA | Telemetry |
| **BGW-68** | Không quan sát được actual start | Metric null/not observed, không điền earliestBeginDate | Data integrity |
| **BGW-69** | A/B thử batching network | Đo network/CPU/energy trên thiết bị thật, không suy mAh từ số request | Performance |
| **BGW-70** | App nâng target SDK/iOS version | Regression scheduling restrictions/entitlements/permissions | Release |
| **BGW-71** | Log work metadata chứa token/note text | Phát hiện và loại dữ liệu nhạy cảm khỏi diagnostics | Privacy |
| **BGW-72** | Thời gian kinh doanh bắt buộc nhưng OS không bảo đảm | Đưa ra giới hạn/foreground/server architecture, không hứa hard SLA | Architecture review |

### 20.6. Nhóm ưu tiên khi chưa đủ phòng thí nghiệm

Để chứng minh chủ đề **OS có quyền quyết định lịch chạy**, nên chạy trước `BGW-01..12`, `BGW-13/14/16/19/21/25`, `BGW-29..35`, `BGW-38..41`, `BGW-45..49`, `BGW-52/56/60` và `BGW-62..68`. Đây là những ca bắt lỗi **suy luận sai rằng scheduler submit = actual run = backend ACK**.

Những ca như force-quit iOS, standby restrictions theo OEM, background URLSession restoration và energy cần máy thật/cấu hình cụ thể. Khi không có điều kiện, **BLOCKED/N/A phải có lý do**. Nếu một test đang cố quan sát actual start nhưng chưa có lượt OS chạy trong thời gian dự kiến, ghi lại số quan sát được và hạn chế; không sửa thời gian trong log cho giống expected.

### 20.7. Biên bản mẫu cho Android deferred sync

```text
Case: BGW-21
Run ID: bg-lab-A-01
App/version/target SDK: [actual]
Device Android/OEM/API level: [actual]
Account scope: test-A
Outbox before: OP-101..104 PENDING
Network: [OFF / ON / captive portal]
Power: [battery saver, Doze/standby state as observed]
Request submitted at: [UTC + local offset]
Earliest eligible at: [if known, else UNKNOWN]
Actual start at: [value or NOT_OBSERVED]
Actual finish at: [value or NOT_OBSERVED]
Attempt/stop signal: [actual API information]
Backend receipts: [sanitized operation IDs]
Outbox after: [ACKED / ACK_UNKNOWN / PENDING counts]

Expected:
  Outbox durable; no false SYNCED; owner checked;
  schedule delay may vary; retry/reconcile on next chance.
Actual: [...]
Result: PASS / FAIL / BLOCKED / N/A
Evidence: [sanitized WorkInfo, DB snapshot, server receipt]
```

### 20.8. Biên bản mẫu cho iOS BGTask expiration

```text
Case: BGW-34
Device/iOS/build: [actual]
BGTask identifier: com.example.fieldnotes.refresh
Task type: BGAppRefreshTask
Submission time / earliestBeginDate: [values]
Handler actually invoked?: YES / NO
Expiration observed?: YES / NO
Injected mock expiration?: YES / NO (must state test layer)
Cancellation propagated?: YES / NO
setTaskCompleted called once?: YES / NO
Pending operations before/after: [counts]
Account scope: opaque
Server receipt state: [ACKED / ACK_UNKNOWN]
Result: PASS / FAIL / BLOCKED / N/A
Evidence: [sanitized debug logs and DB snapshots]
```

Nếu chỉ mô phỏng expiration qua fake handler, **đánh dấu kết quả unit/integration**; không trình bày như một lần iOS production đã thật sự cấp và thu hồi BGTask.

## 21. Bài thực hành: đồng bộ được dù OS chạy muộn hoặc chưa chạy

### 21.1. Đề bài

Nhóm xây ứng dụng **Nhật ký hiện trường** trên Android và iOS. User A có một ghi chú `CV-061` đã lưu cục bộ, với **4 operations** đang chờ server xác nhận. User rời app lúc **08:00**, điện thoại offline tới **08:20**, sau đó OS **có thể** cấp một lượt background work. Một test fixture minh họa có actual start **08:27**; các máy khác không bị ràng buộc thời điểm này.

Thông tin dùng trong bài:

- `accountScope=test-A`.
- `noteId=CV-061`.
- Outbox: `OP-101, OP-102, OP-103, OP-104`, mỗi ID ổn định.
- App chưa có mạng tại T0=08:00, nhưng local DB có đủ nội dung và pending operations.
- OS grant run lúc **08:27** là **giả định dùng tính toán**, không phải kết quả đo hoặc yêu cầu scheduler.
- Trong lần thử, server ACK OP-101; server đã commit OP-102 nhưng response bị mất; OP-103/104 chưa gửi vì budget/dependency.
- User mở app lúc 09:00 và có thể chọn **Đồng bộ ngay** nếu account/network hợp lệ.
- Một lượt độc lập sẽ test **worker bị OS hủy** giữa network request.
- Một lượt độc lập khác sẽ test **A logout/B login** trong khi worker A đã được scheduler xếp lịch.

**Không cộng các lượt độc lập thành một đường thực thi duy nhất.** Đặc biệt, lỗi mạng sau server commit khác với network-off ngay trước khi gửi.

### 21.2. Bài toán 1 — phân loại khả năng đảm bảo

Điền vào bảng:

| Sự kiện | App tự quyết? | OS/backend quyết định? |
|---|---|---|
| Commit note/outbox local khi user Save | App và local storage nếu có tài nguyên/permission | OS có thể gây I/O failure, nhưng app chủ động gọi |
| Submit WorkManager/BGTask request | App xin | OS có thể chấp nhận/từ chối, không hứa giờ chạy |
| Kết nối mạng trở lại | Không ép được | Thiết bị/network/user/carrier |
| Actual worker start | Không ép được đối với deferred work | OS scheduling policy |
| Gửi một operation khi worker đã được chạy | App chọn logic và gọi API | Network/backend vẫn có quyền lỗi/đợi |
| Backend commit | Không tự xác nhận | Server API/transaction/authorization |
| UI hiển thị SYNCED | App hiển thị **sau receipt hợp lệ** | Cần evidence từ backend |

**Tự đối chiếu:** app quyết định **ý định, dữ liệu bền vững, phương án retry và UI**, nhưng không quyết định chính xác khi nào điện thoại được đánh thức hoặc server chắc chắn trả ACK trong một thời gian định trước.

### 21.3. Bài toán 2 — tính độ trễ theo hai điểm gốc

Với thời gian giả định:

\[
t_{\mathrm{save}} = 08{:}00,\qquad
t_{\mathrm{network}} = 08{:}20,\qquad
t_{\mathrm{OS\ start}} = 08{:}27.
\]

Kết quả:

\[
\Delta t_{\mathrm{save\rightarrow start}}
= \boxed{27\ \text{phút}},
\]
\[
\Delta t_{\mathrm{network\rightarrow start}}
= \boxed{7\ \text{phút}}.
\]

**Diễn giải:** 27 phút là độ trễ từ khi lưu tới lần worker bắt đầu; 7 phút là khoảng giữa thời điểm mạng được quan sát trở lại và lần bắt đầu **trong fixture**. Cả hai **không phải SLA của WorkManager hoặc BGTaskScheduler**. Nếu không đo được thời điểm network thực sự phù hợp cho server, con số 7 phút chỉ mang tính minh họa.

### 21.4. Bài toán 3 — state outbox sau lượt thứ nhất

Trong lần chạy minh họa:

| Operation | Server đã commit? | Client nhận receipt? | Trạng thái local đúng |
|---|---|---|---|
| OP-101 | Có | Có, receipt hợp lệ | `ACKED` |
| OP-102 | Có theo fault injection | Không | `ACK_UNKNOWN` |
| OP-103 | Chưa gửi | Không | `PENDING` |
| OP-104 | Chưa gửi | Không | `PENDING` |

Suy ra:

\[
\text{ACKED} = 1,\quad
\text{ACK\_UNKNOWN} = 1,\quad
\text{PENDING} = 2.
\]

Tổng **4**, trong đó **3 chưa được client xác nhận**. UI đúng có thể nói “3 thay đổi đang chờ xác nhận”, **không** nói “3 thay đổi chắc chắn chưa gửi”.

Khi OP-102 được reconcile qua cùng operation ID:

\[
\text{ACKED}=2,\quad
\text{PENDING}=2.
\]

Sau khi OP-103 và OP-104 được server ACK hợp lệ:

\[
\text{ACKED}=4,\quad
\text{ACK\_UNKNOWN}=\text{PENDING}=0.
\]

Chỉ khi đó có thể nói **cả bốn operations của snapshot bài tập đã đồng bộ**. Những dữ liệu mới tạo sau snapshot phải được tính trong snapshot mới.

### 21.5. Bài toán 4 — API nào cho tình huống nào?

| Tình huống | Android | iOS | Lý do |
|---|---|---|---|
| Đẩy 4 note operations nhỏ khi có mạng | One-time WorkManager + outbox | BGTaskScheduler cơ hội xử lý + foreground reconciliation | Deferred, OS có quyền trì hoãn |
| User bấm “Gửi ngay” khi màn hình đang mở | Foreground coroutine/user-visible work + outbox | Foreground Task/URLSession appropriate + outbox | Người dùng đang theo dõi tiến trình |
| Upload video lớn đã finalized | WorkManager/transfer/foreground mechanism đúng OS | Background URLSession file upload khi phù hợp | File transfer có contract riêng |
| Nhắc user lịch việc 09:00 | Notification/alarm platform API khi hợp lệ | User notification | Đây không phải sync job định kỳ |
| Tổng hợp báo cáo server lúc 02:00 UTC | Backend scheduler | Backend scheduler | Không phụ thuộc điện thoại |
| App ít được dùng/force-stop | Không hứa background wake-up | Không hứa background wake-up | UI/reconciliation khi user quay lại |

**Không đưa `BGAppRefreshTask` vào cột “đảm bảo chạy đúng 09:00”**. Nếu kịch bản đặt deadline cứng, cần đổi kiến trúc hoặc có thao tác foreground xác nhận.

### 21.6. Nhiệm vụ lập trình

1. Viết transaction ghi note + outbox operation IDs atomically; không lưu chỉ trong RAM.
2. Xây adapter Android enqueue one-time WorkManager với network constraint và tên unique; tránh enqueuing vô hạn khi user bấm Save liên tục.
3. Xây `CoroutineWorker` đọc pending operations theo owner, xử lý batch giới hạn, phân loại transient/auth/conflict/ACK_UNKNOWN; truyền cancellation.
4. Xây adapter iOS đăng ký BGAppRefreshTask/BGProcessingTask phù hợp và submit request; handle expiration và call completion đúng một lần.
5. Nếu có media lớn, thiết kế URLSession background transfer **dựa trên file bền vững**; mapping transfer/task ID với attachment ID, owner và operation ID.
6. Tạo fake scheduler có thể thực thi ngay, chạy trễ giả 20 phút hoặc không chạy; chứng minh **core outbox không thay đổi sai** giữa các trường hợp.
7. Fake network fault **sau server commit trước ACK**, retry cùng operation ID, xác minh backend chỉ có một hiệu ứng.
8. Fake OS cancellation sau ACK OP-101 và trước khi OP-102 có receipt, kiểm tra trạng thái không mất.
9. Logout A/login B trước lúc handler được gọi, xác minh B không dùng token cho A và không nhận dữ liệu A.
10. Test UI ở offline, pending, partial ACK, ACK_UNKNOWN, BLOCKED_AUTH, all ACKED.
11. Chạy một vòng trên **thiết bị Android và iPhone thật** trong điều kiện được phép; ghi actual start, constraints, server receipts, không ép expected actual start đúng 08:27.
12. Kết thúc bằng bản báo cáo nêu rõ điều đã test thực, điều mới unit/simulator và những ca BLOCKED.

### 21.7. Một mẫu output đúng khi OS chưa chạy

```json
{
  "noteId": "CV-061",
  "accountScope": "test-A",
  "localSave": "COMMITTED",
  "scheduledRequestSubmitted": true,
  "observedWorkerStart": null,
  "outbox": {
    "total": 4,
    "acked": 0,
    "ackUnknown": 0,
    "pending": 4
  },
  "lastServerAckAt": null,
  "userMessage": "Đã lưu trên thiết bị; đang chờ đồng bộ"
}
```

**Đây là output JSON minh họa, không phải schema bắt buộc.** `observedWorkerStart=null` là trạng thái hợp lệ khi OS chưa cấp lượt; không được gán bằng `request.earliestBeginDate`. Nếu app chưa thật sự submit request do crash hoặc OS reject, `scheduledRequestSubmitted` phải false/unknown theo bằng chứng.

### 21.8. Quy tắc nghiệm thu bài thực hành

| Tiêu chí | PASS khi |
|---|---|
| Core save | 4 outbox operations + note được commit, không có server ACK giả |
| Scheduler semantics | UI nói “đang chờ”, không hứa chạy đúng phút |
| Network constraint | Offline không làm xóa operation |
| Backoff/expiration | Worker dừng mà dữ liệu còn bền |
| Idempotency | OP-102 backend chỉ có một hiệu ứng sau retry |
| Session isolation | Không gửi operations A bằng token B |
| Platform | Android/iOS dùng đúng cơ chế và xử lý cấu hình/khả năng thực |
| Timestamp | Request, actual start và ACK tách biệt |
| UX | User vẫn xem/sửa local note khi scheduler chưa chạy |
| Evidence | Có DB snapshot/server receipts và ghi rõ test layer |

## 22. Những hiểu lầm thường gặp và cách sửa

| Nhận định/triệu chứng | Vì sao sai hoặc thiếu | Cách sửa |
|---|---|---|
| “Đã đặt earliestBeginDate 08:30 nên iOS sẽ chạy 08:30” | Đó là mốc không chạy trước, không phải lịch cứng | Ghi actual start, dùng server/foreground cho deadline |
| “WorkManager chạy mỗi 15 phút là cron” | OS có thể hoãn/gộp theo quota/constraints | Thiết kế dữ liệu chấp nhận stale và dùng ACK |
| “Device có Wi-Fi nên JobScheduler phải chạy ngay” | Mạng chỉ là một constraint và chưa chắc backend reachable | Kiểm runtime, điều kiện khác và scheduler discretion |
| “Worker Result.success() chứng tỏ tất cả note đã sync” | Work result là kết quả attempt, domain có thể còn pending | Dựa trên receipts/outbox snapshot |
| “iOS BGProcessingTask chắc chạy khi sạc” | Sạc có thể là điều kiện nhưng không ép OS cấp lượt | Bounded work, UI trung thực |
| “Expedited work có thể chạy vô hạn” | Quota và OS restrictions vẫn tồn tại | Chỉ dùng đúng mục đích, fallback policy |
| “Foreground service làm app bất tử” | Có restrictions, user controls, thermal và OS | Chọn user-visible task hợp lệ, persist state |
| “Đặt exact alarm để upload mỗi phút” | Không đúng mục đích, policy/permission hạn chế | WorkManager/outbox hoặc user-visible transfer |
| “Worker không start lúc mong muốn là server bị lỗi” | Chưa có network request nào tới backend | Phân biệt scheduler vs HTTP failures |
| “Timeout tức server chưa ghi” | Response có thể mất sau commit | ACK_UNKNOWN và idempotent reconciliation |
| “Retry thì tạo ID mới để tránh cache” | Có thể tạo dữ liệu trùng | Giữ stable ID và payload |
| “BGTask expiration thì cứ chạy tiếp chờ API” | OS có thể dừng CPU/process | Cancel cooperatively, persist partial |
| “URLSession background upload tự ACK domain” | Transfer completion có thể chưa có receipt hoặc HTTP failure | Validate response/backend commit state |
| “Process death giống user force-stop” | OS policies và restart semantics khác | Test riêng, không hứa continuation |
| “Worker A có thể dùng current token B” | Vi phạm owner/account boundary | Account fencing và backend authorization |
| “Không có BGTask chạy thì không cần hiển thị pending” | UI phải phản ánh dữ liệu bền thật | DB-backed sync status |
| “Bật Background App Refresh là luôn được chạy” | Đây chỉ là một điều kiện, không phải guarantee | Quan sát actual opportunities |
| “Mức 15 phút là SLA chung cho Android/iOS” | Các OS có scheduler khác, không bảo đảm tương ứng | Đặc tả theo nhu cầu/freshness, không theo API tick |
| “Giảm số lần request từ 96 xuống 8 tức pin giảm 12 lần” | Radio/CPU/payload/OS batching không tuyến tính đơn giản | Đo thiết bị thật, không suy mAh từ tick count |
| “Không có lần job start trong simulator là lỗi app” | Simulator/test mode không đại diện scheduler sản xuất | Fake logic và device OS evidence riêng |

## 23. Quy trình triển khai và review trước phát hành

**Bước 1 — Định nghĩa chất lượng dữ liệu cần có.** Note phải lưu offline hay cần server ACK ngay? Nêu rõ kết quả user-visible và deadline nghiệp vụ.

**Bước 2 — Phân loại urgency.** Immediate foreground action, deferred sync, periodic freshness, long file transfer và exact-time reminder là **những loại khác nhau**.

**Bước 3 — Chọn scheduler theo OS.** Android WorkManager/JobScheduler/foreground/exact alarm đúng mục đích; iOS BGTaskScheduler/background URLSession/notifications phù hợp.

**Bước 4 — Thiết kế local-first.** DB transaction note + outbox, stable IDs, owner, dependency, upload state, receipts và crash recovery.

**Bước 5 — Chọn constraint vừa đủ.** Không chờ charging/Wi-Fi vô lý nếu app chỉ gửi một note nhỏ. Không bắt network liên tục khi offline.

**Bước 6 — Xử lý cancellation và eligibility.** Lượt nền có thể dừng sớm; code phải tự giới hạn, persist phần đã xác nhận và không retry nóng.

**Bước 7 — Idempotent backend contract.** Backend trả receipt theo ID, reconciliation endpoint/contract khi ACK unknown, bảo đảm quyền account/tenant.

**Bước 8 — Đảm bảo foreground path.** Khi user mở app, hiển thị local ngay và có khả năng reconcile, không đợi OS nền để app trở nên hữu ích.

**Bước 9 — Thiết kế UX trung thực.** “Đã lưu local”, “Chờ sync”, “Cần đăng nhập”, “Đang xác minh”, “Đã ACK” có ý nghĩa rõ ràng.

**Bước 10 — Kiểm thử OS thật.** Rời app/offline/Doze/standby/Low Power Mode/force-stop/force-quit/expiration/reboot, trên OS/SDK thực sự hỗ trợ.

**Bước 11 — Đo lường và bảo vệ riêng tư.** Metrics actual start, ACK latency, pending count, network/battery theo tools; log không chứa token/payload.

**Bước 12 — Đánh giá trước release.** Không công bố SLA không được OS cấp; có runbook lỗi, trạng thái BLOCKED và owner của từng nhánh.

### 23.1. Checklist đối với Android

- [ ] Một công việc WorkManager có tên/tag rõ và không tạo work chain vô hạn.
- [ ] Chọn one-time/periodic theo use case, không coi periodic là cron.
- [ ] Constraints phù hợp, không yêu cầu charging/unmetered khi không cần.
- [ ] Retry/backoff không làm bùng request hoặc phát sinh operation ID mới.
- [ ] CoroutineWorker truyền cancellation, giới hạn số item/thời gian.
- [ ] Expedited quota/OutOfQuotaPolicy được xử lý khi thực sự dùng.
- [ ] Foreground service hoặc user-initiated transfer chỉ dùng khi hợp lệ, đúng loại và notification/policy.
- [ ] Không giả định exact alarms là cách giữ app chạy.
- [ ] Kiểm thử Doze/App Standby/Battery Saver/OEM/background restrictions theo thiết bị.
- [ ] Phân biệt reboot/process death với user force-stop.

### 23.2. Checklist đối với iOS

- [ ] BGTask identifiers và background modes/Info.plist được khai báo theo SDK.
- [ ] Đã register handler đúng lifecycle; submit errors không xóa outbox.
- [ ] `earliestBeginDate` được hiểu là sớm nhất, không phải giờ chắc chắn.
- [ ] Handler làm bounded work, xử lý expiration/cancellation và completion đúng một lần.
- [ ] BGAppRefreshTask và BGProcessingTask được dùng đúng mục đích.
- [ ] Background URLSession dùng durable file và có delegate/session restoration khi cần.
- [ ] Background URLSession task result khác backend receipt.
- [ ] Kiểm thử Background App Refresh off, Low Power Mode và iPhone thật.
- [ ] Không dựa vào silent push như trigger luôn đến đúng giờ.
- [ ] Phân biệt OS termination và user force-quit.

### 23.3. Checklist chung

- [ ] Save note và outbox được commit atomically trong local DB.
- [ ] Scheduler request không được dùng làm cờ SYNCED.
- [ ] Mọi operations có stable IDs/owner/dependencies theo contract.
- [ ] ACK_UNKNOWN sau timeout và có đường reconciliation/idempotency.
- [ ] Worker bị OS dừng không làm mất phần chưa ACK.
- [ ] Không tự dùng token account B để gửi A; callbacks được fencing.
- [ ] Local attachment file bền vững cho tới khi ACK/policy cleanup hợp lệ.
- [ ] UI hiển thị pending count và last server ACK, không hứa chạy đúng phút.
- [ ] App foreground có khả năng chủ động retry theo user intent.
- [ ] Backend/server-side scheduling được cân nhắc nếu có hạn chót cứng.
- [ ] Test unit/integration/device khác nhau, không dùng debug handler thay OS production evidence.
- [ ] Metrics có đơn vị, actual/unknown rõ, không tự điền timestamp giả.
- [ ] Background processing không log secrets, notes hoặc media nhạy cảm.
- [ ] 72 ca `BGW-01..BGW-72` có trạng thái và lý do BLOCKED/N/A phù hợp phạm vi.
- [ ] Chưa chạy content QA chuyên môn hoặc performance/device tests thì phải ghi rõ, không đánh dấu PASS tùy tiện.

## 24. Câu hỏi tự kiểm tra

1. Vì sao Android/iOS có quyền quyết định thời gian thực thi một background job thay vì app tự chạy cron?
2. Khác nhau giữa `local commit`, `WorkRequest enqueue`, `actual worker start` và `backend ACK`?
3. `earliestBeginDate` trên iOS có nghĩa gì và không có nghĩa gì?
4. PeriodicWorkRequest 15/30 phút có cam kết một worker chạy chính xác mỗi 15/30 phút không?
5. Một network constraint thoả có đủ để khẳng định HTTP request sẽ thành công không?
6. Doze, App Standby và Battery Saver có thể ảnh hưởng deferred work thế nào?
7. Quota của expedited work khiến `RUN_AS_NON_EXPEDITED_WORK_REQUEST` có ý nghĩa gì?
8. Khi nào một foreground service là phù hợp, và vì sao nó không phải lối tắt cho sync chạy liên tục?
9. Vì sao exact alarm không phải công cụ phù hợp để retry hàng trăm outbox operations?
10. BGAppRefreshTask khác BGProcessingTask và background URLSession ở nhiệm vụ nào?
11. Background URLSession có tự cung cấp receipt nghiệp vụ và xác nhận SYNCED không?
12. Khi iOS user force-quit, có nên hứa background refresh hoặc silent push sẽ luôn đánh thức app không?
13. Khi app Save lúc 08:00, mạng về 08:20, OS start giả định 08:27, độ trễ từ Save và từ Network là bao nhiêu?
14. Tại sao độ trễ 7 phút trong fixture không thể được trình bày thành SLA?
15. Vì sao phải lưu note và outbox trong cùng local transaction trước khi schedule?
16. Nếu process chết sau DB commit nhưng trước enqueue, app phục hồi bằng cách nào?
17. Vì sao `Result.success()` của một worker không đủ để nói tất cả operations đã SYNCED?
18. Nếu worker chạy hai lần với cùng OP-101, backend cần bảo đảm gì?
19. Khi backend commit OP-102 nhưng ACK bị mất, local state nào trung thực nhất?
20. Trong fixture có 1 ACKED, 1 ACK_UNKNOWN và 2 PENDING, có bao nhiêu thay đổi **chưa được client xác nhận**?
21. Khi A logout và B login trong lúc job A pending, cần kiểm tra owner/session gì trước khi network call?
22. Khi server trả 429, vì sao retry ngay lập tức nhiều lần có thể gây hại?
23. Backoff 30/60/120/240 giây có nghĩa worker chắc chắn được OS chạy đúng thời điểm đó không?
24. Vì sao phải phân biệt “OS chưa chạy job” với “worker chạy nhưng HTTP 503”?
25. Nếu user chỉ cần xem last sync, nên dựa vào thời điểm enqueue hay thời điểm server receipt?
26. Tại sao không nên lưu access token hoặc nội dung ghi chú trong WorkManager `inputData`?
27. Khi app chạy BGTask được 10 giây rồi expiration, cần xử lý phần đã ACK và phần pending thế nào?
28. Vì sao unit fake BGTask không thể chứng minh iOS production sẽ cấp lượt đúng 30 phút?
29. Nếu sản phẩm yêu cầu báo cáo chắc chắn gửi trước 09:00, có thể chỉ dựa trên deferred scheduler không? Nêu thiết kế thay thế.
30. Khi giảm số lần kiểm tra network từ 96 xuống 8 lượt theo lịch, có thể kết luận năng lượng giảm chính xác 12 lần không?
31. Có thể gọi `WorkManager State.SUCCEEDED` và `outbox all ACKED` là hai cách diễn đạt cùng một trạng thái không?
32. Tại sao một BGTask/WorkManager job cần giới hạn batch và xử lý cancellation hợp tác?
33. Nếu user từ chối notifications, liệu một outbox sync cần mất khả năng hoạt động không?
34. Khi test iOS Background App Refresh bị tắt và OS không chạy, bạn ghi PASS, FAIL hay BLOCKED cho invariant “local data không mất”?
35. Vì sao không nên đổ lỗi server khi chưa có bất kỳ network request nào đi từ worker?

**Kết luận:** ứng dụng Android/iOS **đề nghị** một công việc nền, còn **hệ điều hành quyết định** khi nào nó đủ điều kiện, được cấp tài nguyên, bị hoãn hay bị ngắt. WorkManager/JobScheduler và BGTaskScheduler không biến điện thoại thành cron server; background URLSession cũng không bảo đảm backend ACK đúng hạn. Tính đúng nằm ở **local transaction, outbox bền vững, idempotency, account fencing, cancellation, đo actual execution và UX trung thực**. Nếu người dùng lưu CV-061 khi offline, app phải giữ được dữ liệu cho dù không có lần nền nào chạy; khi có cơ hội, retry và đối soát receipt mà không nhân đôi hiệu ứng. **Đừng hứa lịch chạy mà OS không cam kết; hãy thiết kế để người dùng vẫn hoàn thành công việc và biết chính xác dữ liệu đã được xác nhận đến đâu.**






