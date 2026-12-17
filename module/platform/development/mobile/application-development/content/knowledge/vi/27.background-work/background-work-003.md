# Lựa chọn WorkManager cho công việc trì hoãn phù hợp trên Android

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích thế nào là **deferrable persistent work**: tác vụ có thể chờ điều kiện thích hợp nhưng **cần được ghi nhận để tiếp tục sau khi Activity hoặc process không còn sống**, không đồng nghĩa được thực thi chính xác tại một thời điểm hay đúng một lần.
2. Phân biệt **WorkManager**, coroutine thuộc màn hình/ViewModel, foreground service, tác vụ đang tương tác trực tiếp, AlarmManager, các API hệ thống có lịch chạy riêng và cơ chế **iOS BGTaskScheduler/background URLSession**.
3. Chọn `OneTimeWorkRequest`, `PeriodicWorkRequest`, **unique work**, `Constraints`, `BackoffPolicy` và expedited work đúng trường hợp, hiểu hạn mức, thời gian tối thiểu và giới hạn của hệ điều hành.
4. Viết worker Kotlin dựa trên `CoroutineWorker` có **input nhỏ**, xử lý cancellation, kết quả `success/retry/failure`, phân loại lỗi mạng, lỗi nghiệp vụ, lỗi xác thực, cùng hướng triển khai dependency injection phù hợp.
5. Xây luồng **offline-first**: ghi dữ liệu và ý định gửi trong Room/SQLite trước, dùng WorkManager chỉ làm **bộ điều phối**, gửi operation có idempotency key ổn định, xử lý mất ACK, retry và upload theo tài khoản.
6. Giải thích sự khác biệt giữa **WorkManager constraints** và **điều kiện nghiệp vụ**; khi worker chạy phải đọc lại dữ liệu, session, quyền và policy hiện hành, không tin InputData đã chụp từ nhiều giờ trước.
7. Xử lý các trường hợp WorkManager bị trì hoãn, bị dừng, có nhiều lệnh enqueue, thay đổi mạng, thiết bị khởi động lại, người dùng logout, backend từ chối, tài nguyên cạn và file bị mất.
8. Thiết kế test cho pure sync use case, WorkManager integration, Room transaction, fake API, device/background lifecycle và quan sát/telemetry, đồng thời tránh dùng periodic worker như đồng hồ chính xác.

Trong module **MOBILE_APPLICATION_DEVELOPMENT**, ứng dụng cần được thiết kế, kiểm thử và phát hành trên Android/iOS, dùng SDK gốc, vòng đời ứng dụng, quyền, lưu trữ offline và tác vụ nền. Bài thuộc chương **Tác vụ nền** và giải quyết một câu hỏi cụ thể: **khi nào WorkManager là lựa chọn đúng cho công việc trên Android, khi nào nó không đáp ứng cam kết sản phẩm?**

**Nguyên tắc xuyên suốt:** *WorkManager giúp ứng dụng mô tả và lưu bền ý định thực hiện công việc có thể trì hoãn; WorkManager không phải bộ đếm thời gian chính xác, không bảo đảm chạy ngay, không tự cấp permission, không bảo đảm kết quả chỉ xảy ra một lần và không thay thế cơ sở dữ liệu nghiệp vụ.* Tính đúng đắn đến từ **work scheduling + trạng thái bền + idempotency + khả năng phục hồi**, không phải chỉ từ việc gọi `enqueue()`.

## 1. Tình huống xuyên suốt: biên nhận giao hàng khi điện thoại mất mạng

Giả sử ứng dụng giao nhận có ba loại công việc:

- **Gửi biên nhận đã lưu offline:** nhân viên bấm “Hoàn tất giao hàng”; app lưu biên nhận, ảnh, tọa độ *đã chụp tại thời điểm xác nhận* và một operation vào DB. Khi có mạng, app cần gửi chúng tới backend, kể cả sau khi người dùng rời màn hình.
- **Đếm ngược 30 giây để hiển thị mã OTP còn hạn:** UI thay đổi ngay khi đang hiển thị; không cần duy trì một worker để chạy từng giây.
- **Theo dõi GPS mỗi 5 giây trong một ca:** là tác vụ cảm biến có yêu cầu thực thi liên tục/foreground service và permission đặc thù; một WorkManager request thông thường không cam kết điều đó.

Ba công việc đều liên quan “thời gian”, nhưng chỉ **gửi biên nhận đã lưu và có thể chờ** là ví dụ điển hình cho WorkManager.

### 1.1. Dữ kiện học tập

Một biên nhận `RCPT-101` được lưu lúc **08:30**, mạng mất lúc **08:31**, điện thoại khóa từ **08:32** đến **09:05**; máy chủ có lúc trả HTTP 503 và có thể đã ghi nhận một request nhưng client mất phản hồi. Người dùng có thể mở app rồi đóng ngay hoặc logout giữa các lần retry.

Đây là **thời gian giả định để hiểu bài**, không phải bảo đảm WorkManager phải chạy đúng 09:05. Dù mạng trở lại lúc đó, Doze, App Standby, constraint checks, quota và tài nguyên hệ thống có thể khiến công việc được thực hiện muộn hơn.

### 1.2. Trạng thái đúng mà người dùng thấy

| Sự kiện | Hiển thị | Điều kiện thực |
| --- | --- | --- |
| User bấm hoàn tất khi offline, local transaction thành công. | **Đã lưu trên thiết bị.** | DB và tài nguyên đính kèm đã được lưu bền. |
| Work request được enqueue. | **Chờ đồng bộ.** | Scheduler có ý định chạy, **chưa có ACK backend**. |
| Worker đang gửi payload. | **Đang đồng bộ.** | Có attempt đang chạy; server có thể chưa nhận. |
| Network timeout, chưa biết server đã commit hay chưa. | **Đang chờ thử lại/đối soát.** | Giữ cùng operation ID, không nhân đôi biên nhận. |
| Backend ACK đúng operation. | **Đã đồng bộ.** | Client đã persist kết quả ACK. |
| Backend trả lỗi quyền/validation không thể tự retry. | **Cần xử lý.** | Không lặp vô hạn, không xóa bằng chứng cục bộ. |

**Một job của WorkManager có `State.SUCCEEDED` không tự chứng minh mọi biên nhận đã được server chấp nhận.** Điều đó chỉ có nghĩa `Worker` trả `Result.success()` theo code của app; DB nghiệp vụ phải phân biệt các operation đã ACK, đang pending và cần người dùng xử lý.

## 2. WorkManager giải quyết nhu cầu nào?

### 2.1. Deferrable

“Trì hoãn được” nghĩa là **không cần chạy ngay đúng giây người dùng bấm nút**. Ví dụ upload biên nhận có thể chờ Wi-Fi/mạng, sạc pin hoặc thời điểm OS cấp tài nguyên. Không nên dùng WorkManager làm bộ đồng hồ đếm ngược OTP hay xử lý một bước UI phải phản hồi ngay.

### 2.2. Persistent/reliable scheduling

WorkManager lưu lại **work specifications** để hệ thống có thể thực thi khi điều kiện cho phép và tiếp tục sau những thay đổi vòng đời thông thường, kể cả app process bị kết thúc. Nó dùng các scheduler phù hợp theo phiên bản Android, thường tích hợp JobScheduler trên OS hiện đại.

**“Reliable” là bền ở tầng lập lịch**, không hứa:

- Sẽ khởi chạy ngay trong 1 giây hoặc tại giờ chính xác.
- Tác vụ không bao giờ bị dừng giữa chừng.
- Mỗi đoạn code chỉ chạy đúng một lần.
- Tác vụ hoàn thành thành công dù mạng/API/tài khoản luôn lỗi.
- Mọi trường hợp force-stop/uninstall/device reboot đều giống nhau; WorkManager cần cơ hội OS cho phép để phục hồi.

Một tác vụ có thể được **chạy lại** sau lỗi/gián đoạn, vì vậy side effects phải có tính lặp an toàn. Nếu app bị gỡ, hệ thống không giữ cam kết tiếp tục upload dữ liệu của app đã bị xóa.

### 2.3. Constraints

WorkManager có thể gắn điều kiện như cần mạng, Wi-Fi/unmetered network, sạc, pin không yếu hoặc storage không yếu. Chúng là **điều kiện để scheduler cân nhắc chạy**, không thay:

- Quyền người dùng và authentication/authorization phía backend.
- Kiểm API endpoint còn tồn tại, payload hợp lệ, trạng thái ca/tài khoản.
- Quy tắc file đã được persist và file protection khi thiết bị khóa.
- Giới hạn bảo mật/sensor/camera/GPS trong background.

Đã thỏa `NetworkType.CONNECTED` **không có nghĩa có internet đến API thành công**: captive portal, DNS lỗi, chứng thư hết hạn hay server 503 vẫn có thể xảy ra.

### 2.4. Work là một hợp đồng thực thi có thể được dừng

Khi ràng buộc thay đổi, app bị hạn chế hoặc OS cần tài nguyên, một worker có thể bị dừng. Với `CoroutineWorker`, coroutine được quản trong lifecycle của work; phải hỗ trợ cancellation, lưu checkpoint đúng chỗ và **không giả định doWork sẽ chạy hết mới được process kill**.

## 3. Chọn WorkManager, coroutine, foreground service hay alarm?

| Tình huống | Lựa chọn ưu tiên đánh giá | Tại sao / điều cần tránh |
| --- | --- | --- |
| Cập nhật UI khi user đang xem màn hình | UI lifecycle + coroutine/ViewModel/Flow. | Không cần một job bền qua process death cho mỗi lần redraw. |
| Người dùng bấm lưu dữ liệu vào local DB | Một local transaction trong luồng tương tác phù hợp. | Không trì hoãn ghi bền quan trọng thành worker rồi báo đã lưu trước commit. |
| Upload dữ liệu đã lưu khi online sau này | **WorkManager one-time**, phối hợp outbox. | Có thể trì hoãn, cần tồn tại sau rời màn hình. |
| Đồng bộ dữ liệu tham chiếu “thỉnh thoảng khi thuận tiện” | WorkManager periodic hoặc one-time triggers. | Không hứa đúng chu kỳ/giây; phụ thuộc constraints/OS. |
| Tải file rất lớn mà người dùng yêu cầu và muốn theo dõi tiến trình | Đánh giá WorkManager long-running worker/foreground service và API truyền tải hệ thống phù hợp. | Thời gian dài + target SDK + FGS quotas/restrictions cần review; không mặc định mọi download thuộc work thường. |
| Vị trí/camera/microphone liên tục khi đang ở nền | API đặc thù sensor + quyền + foreground service/background policies phù hợp. | WorkManager **không mở rộng** while-in-use permissions. |
| Sự kiện phải thức dậy đúng giờ theo chính sách hệ thống | Xem **AlarmManager/exact alarm** và quyền/quy tắc OS nếu thật sự cần. | WorkManager initialDelay không phải exact alarm. |
| Push message từ server | FCM hoặc giao thức push được hệ thống hỗ trợ; có thể enqueue WorkManager cho follow-up phù hợp. | Không chạy worker mỗi giây để tự poll server. |
| Gửi request HTTP nhỏ khi app đang foreground, user chờ kết quả | Coroutine trong use case + repository và timeout. | Có thể vừa phản hồi UI vừa persist outbox nếu muốn bảo đảm tiếp tục. |
| Gửi một tệp đã lưu từ iOS khi app không tương tác | iOS background URLSession/BGTaskScheduler theo use case. | WorkManager **chỉ là giải pháp Android**, không có API iOS tương đương hoàn toàn. |

### 3.1. Cây quyết định

```mermaid
flowchart TD
    A["Có công việc cần thực hiện?"] --> B{"Phải phản hồi ngay trong tương tác UI?"}
    B -->|Có| C["UI/ViewModel coroutine và lưu state nếu cần"]
    B -->|Không| D{"Cần tồn tại khi Activity/process kết thúc?"}
    D -->|Không| E["Coroutine/lifecycle job phù hợp"]
    D -->|Có| F{"Có thể chờ OS chọn thời điểm?"}
    F -->|Có| G{"Có thể chạy ngắt quãng/retry idempotent?"}
    G -->|Có| W["WorkManager + durable state/outbox"]
    G -->|Không| SPEC["Xem lại API/domain contract hoặc specialized mechanism"]
    F -->|Không| H["Foreground service / alarm / system API đúng use case"]
```

Nếu công việc có thể được diễn đạt bằng “**làm lại khi có mạng, không cần ngay lập tức**”, WorkManager là lựa chọn đáng cân nhắc. Nếu yêu cầu là “**chắc chắn đúng 08:30:00**”, cần thay đổi thiết kế hoặc chọn cơ chế được OS cho phép theo chính sách, chứ không thể ép WorkManager làm bộ hẹn giờ chính xác.

### 3.2. WorkManager không thay vị trí của foreground service trong mọi trường hợp

Một worker có thể **chuyển sang foreground execution** khi thực hiện tác vụ dài, có notification/service type hợp lệ. Điều đó khác với việc dùng WorkManager làm lớp điều phối một việc có thể trì hoãn. Không phải vì “WorkManager hỗ trợ foreground” mà app được phép chạy GPS/âm thanh liên tục, bắt đầu FGS từ background trái điều kiện hoặc bỏ qua hạn ngạch Android hiện đại.

## 4. Khái niệm cốt lõi trong Android WorkManager

| Khái niệm | Vai trò | Ghi nhớ |
| --- | --- | --- |
| `WorkRequest` | Đặc tả một lần hoặc lặp. | Enqueue là ghi ý định, chưa phải hoàn thành. |
| `Worker` | Đơn vị chạy, đồng bộ hoặc bất đồng bộ theo loại. | `doWork()` có lifecycle được OS quản. |
| `CoroutineWorker` | Work với `suspend fun doWork()`. | Cancellation/retry phải xử lý; không giữ UI refs. |
| `OneTimeWorkRequest` | Công việc một lần theo scheduler, có thể retry. | Không có at-most-once side effect tự động. |
| `PeriodicWorkRequest` | Yêu cầu lặp định kỳ theo cơ hội OS. | Minimum interval và tính không chính xác. |
| `Constraints` | Mạng/sạc/pin/storage và những điều kiện hỗ trợ. | Không thay authentication hoặc data validation. |
| `ExistingWorkPolicy` | Chính sách khi enqueue unique one-time work đã tồn tại. | KEEP, REPLACE, APPEND/APPEND_OR_REPLACE có semantics khác. |
| `ExistingPeriodicWorkPolicy` | Quản unique periodic work. | Không đổi lịch một cách vô ý khi mỗi lần mở app. |
| `Data` | Bundle nhỏ cho worker input/output. | Không chứa ảnh, token hoặc record lớn; có giới hạn dung lượng. |
| `WorkInfo` | Trạng thái scheduler, attempts/progress/output. | Không phải nguồn sự thật giao dịch nghiệp vụ. |
| `BackoffPolicy` | Chính sách chờ trước retry. | Không phải HTTP Retry-After tuyệt đối. |
| `OutOfQuotaPolicy` | Hành vi khi expedited work hết quota. | Có thể hạ cấp thành non-expedited hoặc drop theo policy. |

### 4.1. Một work có nhiều trạng thái, một biên nhận có nhiều trạng thái

```mermaid
stateDiagram-v2
    [*] --> ENQUEUED
    ENQUEUED --> RUNNING: OS điều kiện cho phép
    RUNNING --> SUCCEEDED: Result.success
    RUNNING --> FAILED: Result.failure
    RUNNING --> ENQUEUED: Result.retry
    ENQUEUED --> CANCELLED: Cancel
    RUNNING --> CANCELLED: Cancel
```

Sơ đồ là mô hình giản lược của work lifecycle: `BLOCKED` có thể xuất hiện với dependent work và cơ chế stop/re-schedule còn phức tạp hơn. **Không đồng bộ trực tiếp `SUCCEEDED → mọi Operation ACKED`**; một Worker có thể kết thúc thành công sau khi đã phân loại một record bị backend từ chối và ghi `NEEDS_ACTION`.

### 4.2. Scheduler có thể chạy nhiều attempt

Ví dụ worker gửi `POST /receipts`:

1. HTTP request tới server.
2. Server commit biên nhận.
3. TCP connection đứt, client không nhận ACK.
4. Worker trả `Result.retry()`.
5. Sau delay, worker chạy lại và có thể gửi cùng nội dung.

Nếu backend không có **idempotency** hoặc client tạo payload/operation ID mới, một biên nhận có thể bị tạo hai lần. **WorkManager không thể biết server đã commit một side effect mà ACK bị mất.**

## 5. Kiến trúc WorkManager trong một ứng dụng offline-first

### 5.1. Không đưa sự thật nghiệp vụ vào InputData

Một `Data` cho Worker chỉ nên chứa **khóa tham chiếu nhỏ**, ví dụ một tenant/workspace ID được xử lý theo policy hoặc batch correlation ID. Không đưa:

- Bytes ảnh/tệp đính kèm.
- Danh sách 10.000 dòng JSON biên nhận.
- Access token, refresh token, API key hoặc dữ liệu bí mật.
- Một bản snapshot quyền người dùng rồi coi nó có giá trị mãi.

InputData của WorkManager có giới hạn kích thước (thực tế thường **10 KB** cho `Data` được serialize), không phải cơ sở dữ liệu. **Room/SQLite + file storage** phải sở hữu payload và trạng thái đồng bộ.

### 5.2. Sơ đồ lớp

```mermaid
flowchart TB
    UI["UI: Hoàn tất biên nhận"] --> USE["ConfirmReceiptUseCase"]
    USE --> DB["Room Transaction: Receipt + Outbox"]
    DB --> LOC["UI: Đã lưu cục bộ"]
    DB --> SCH["WorkManager enqueue WorkRequest"]
    SCH --> WK["ReceiptOutboxWorker"]
    WK --> REPO["ReceiptSyncUseCase"]
    REPO --> DB
    REPO --> AUTH["Current Session / Account Policy"]
    REPO --> FS["App-private Attachment Files"]
    REPO --> API["Backend idempotent upload"]
    API --> REPO
    REPO --> DB
```

Đường phụ thuộc có chủ ý: **Worker gọi use case**, không sở hữu mọi logic. Nếu worker bị kill, dữ liệu vẫn nằm trong DB/files; lần tiếp theo đọc lại outbox theo ID thay vì phụ thuộc một biến `MutableList` trong RAM.

### 5.3. Cơ chế khôi phục không chỉ dựa vào WorkRequest

Ứng dụng cần thêm **reconciliation** khi app launch/login/unlock hoặc các trigger phù hợp:

- Query các outbox operations còn pending/retry đến hạn.
- Bảo đảm đã có một cơ hội enqueue phù hợp với tenant đang active.
- Đối chiếu tài khoản/quyền khi worker thực sự chạy.
- Không bỏ record chỉ vì work ID cũ báo `SUCCEEDED`.

Vì có thể crash **sau DB commit nhưng trước `enqueue()`**, chỉ gọi WorkManager trong callback của nút “Lưu” chưa bảo đảm mọi record đã có lịch. DB là nguồn sự thật; reconciliation lấp cửa sổ đó.

## 6. OneTimeWorkRequest: công việc cần làm khi điều kiện cho phép

### 6.1. Khi nào dùng?

`OneTimeWorkRequest` phù hợp với:

- Upload một lô biên nhận đã nằm trong outbox.
- Gửi sự kiện audit được lưu bền sau khi mạng trở lại.
- Tạo thumbnail/biến thể tệp cục bộ **nếu** nguồn đã được stage bền và xử lý có thể retry.
- Đồng bộ delta theo sự kiện người dùng hoặc khi hệ thống gợi ý.
- Xóa các temporary files đã hết hạn khi thời gian không bắt buộc chính xác.

Nó không có nghĩa work code chắc chắn chạy **một lần duy nhất**. Một `OneTimeWorkRequest` có thể trải qua nhiều attempt vì `Result.retry()`, constraints hoặc OS dừng work. Cụm “one-time” phân biệt với yêu cầu **lặp định kỳ**, không bảo đảm **at-most-once side effects**.

### 6.2. Kotlin: enqueue upload có ràng buộc mạng

Ví dụ dùng một **tenant key đã xác minh** và không đưa payload/credential vào `Data`. Giả định lớp `ReceiptOutboxWorker` được định nghĩa ở mục 9.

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

fun enqueueReceiptUpload(
    context: Context,
    tenantKey: String
) {
    require(tenantKey.isNotBlank())

    val constraints = Constraints.Builder()
        .setRequiredNetworkType(NetworkType.CONNECTED)
        .build()

    val request = OneTimeWorkRequestBuilder<ReceiptOutboxWorker>()
        .setConstraints(constraints)
        .setInputData(workDataOf("tenant_key" to tenantKey))
        .setBackoffCriteria(
            BackoffPolicy.EXPONENTIAL,
            30,
            TimeUnit.SECONDS
        )
        .addTag("receipt-outbox")
        .build()

    WorkManager.getInstance(context).enqueueUniqueWork(
        "receipt-outbox:$tenantKey",
        ExistingWorkPolicy.APPEND_OR_REPLACE,
        request
    )
}
```

**Đọc đúng:**

1. `NetworkType.CONNECTED` là điều kiện kết nối mạng nói chung, **không xác nhận endpoint API hoạt động**; worker vẫn phải xử lý DNS/TLS/HTTP errors.
2. `APPEND_OR_REPLACE` ghép yêu cầu mới sau những leaf work thích hợp trong chuỗi unique work, thay vì hủy tức thì attempt đang chạy như `REPLACE`. Nó không bảo đảm worker được chạy ngay và có thể tạo **chuỗi dài** nếu enqueue liên tục.
3. `tenantKey` chỉ là **tham chiếu**, worker vẫn kiểm session/tenant hiện hành tại lúc chạy; không dùng chính string này thay authentication.
4. Tham số **30 giây** là backoff ban đầu theo policy, không phải bảo đảm request sẽ chạy đúng sau 30 giây. OS có thể hoãn thêm.
5. `enqueueUniqueWork` nên được gọi sau khi transaction đã ghi outbox, và có một reconciliation path để phục hồi nếu app crash giữa DB commit với enqueue.
6. Nếu chuỗi đã lỗi/hủy, policy `APPEND_OR_REPLACE` xử lý phụ thuộc theo semantics của WorkManager; vẫn phải **đọc DB pending records và xem WorkInfo** để bảo đảm cần enqueue bổ sung hay không.

### 6.3. Vì sao không đưa JSON biên nhận vào InputData?

Giả sử ảnh và metadata có tổng 4 MiB, nhưng `Data` của WorkManager có giới hạn nhỏ và chỉ hỗ trợ các kiểu dữ liệu được định nghĩa. Đưa 4 MiB JSON/base64 vào đó có thể thất bại; còn nếu chỉ chứa `receiptId` thì Worker có thể đọc **phiên bản payload đã được persist**.

Một input tốt:

```text
inputData:
  tenant_key = "warehouse-a"   // Chỉ tham chiếu, không phải credential.

Worker:
  query Room outbox for pending rows matching authenticated tenant
  read app-private attachments for each operation
  upload with stable idempotency key
  persist ACK/error per operation
```

Không dùng `tenant_key` chưa được kiểm để quyết định **đọc dữ liệu của một tài khoản khác**; repository phải ràng buộc current authenticated account, tenant permission, operation owner và server authorization.

### 6.4. Khi muốn xử lý một operation cụ thể

Có thể dùng `operationId` trong InputData nếu tác vụ chỉ gửi một tệp/biên nhận. Tuy nhiên outbox bulk dispatcher thường hiệu quả hơn khi có nhiều record pending. Sự lựa chọn là **đơn vị work có thể retry/observability**:

- **Một worker cho một operation:** dễ theo dõi nhưng có thể tạo rất nhiều jobs/constraints.
- **Một worker drain một batch:** giảm overhead, cần xử lý stop/checkpoint, rate limit, fair scheduling.
- **Một worker theo tenant:** tách account scope, nhưng phải xử lý nhiều tenant/pending triggers và worker chains.

Không có một lựa chọn đúng tuyệt đối; chọn theo khối lượng dữ liệu, chi phí API, bảo mật và khả năng tiếp tục khi OS giới hạn thời gian.

## 7. PeriodicWorkRequest: lịch nền xấp xỉ, không phải cron chính xác

### 7.1. Trường hợp phù hợp

`PeriodicWorkRequest` hữu ích cho tác vụ **kiểm tra/cập nhật lặp theo cơ hội**, ví dụ:

- Thử refresh danh mục sản phẩm đã cache khi có mạng.
- Kiểm cập nhật dữ liệu tham chiếu không cần ngay.
- Dọn cache hoặc thông tin stale theo policy, miễn là việc trì hoãn không làm sai nghiệp vụ.

Không phù hợp để:

- Lấy GPS mỗi 60 giây, quét BLE liên tục.
- Đảm bảo API được gọi đúng 08:00 hằng ngày.
- Tạo thông báo nhắc giờ phải hiện chính xác tới phút trong mọi trạng thái OS.
- Giả lập kết nối server realtime thay vì push/streaming.

### 7.2. Khoảng lặp tối thiểu và flex

WorkManager có giới hạn **minimum periodic repeat interval 15 phút** (đối với API/WorkManager thông thường) và **minimum flex interval 5 phút** cho các periodic requests có flex theo cấu hình được hỗ trợ. **Đây chỉ là giới hạn API, không phải cam kết cứ đúng 15 phút chạy một lần.** Hệ thống còn xét constraints, Doze, App Standby và quota.

Một lịch “6 giờ một lần, flex 1 giờ” nghĩa scheduler có **cửa sổ linh hoạt** gần cuối mỗi khoảng, không phải chạy lúc đúng 06:00/12:00/18:00; nếu điều kiện không phù hợp, execution có thể trễ.

### 7.3. Kotlin: unique periodic catalog refresh

```kotlin
import android.content.Context
import androidx.work.Constraints
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import java.util.concurrent.TimeUnit

fun ensureCatalogRefreshScheduled(context: Context) {
    val request = PeriodicWorkRequestBuilder<CatalogRefreshWorker>(
        6, TimeUnit.HOURS,
        1, TimeUnit.HOURS
    )
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(NetworkType.CONNECTED)
                .build()
        )
        .addTag("catalog-refresh")
        .build()

    WorkManager.getInstance(context).enqueueUniquePeriodicWork(
        "catalog-refresh",
        ExistingPeriodicWorkPolicy.KEEP,
        request
    )
}
```

`CatalogRefreshWorker` là một worker riêng theo use case; bài không định nghĩa chi tiết ở đây. Dùng `KEEP` để tránh tạo lại periodic work mỗi lần khởi động app. Khi **đổi chính sách lịch hoặc constraints** ở bản phát hành mới, phải có **migration/update strategy** theo phiên bản WorkManager và semantics của `ExistingPeriodicWorkPolicy.UPDATE` hoặc cách thay thế phù hợp; không giữ cấu hình cũ vô tình.

### 7.4. Periodic work và Result

Với periodic work, thành công thường kết thúc **một lần thực hiện**, chứ không có một `SUCCEEDED` terminal state cho toàn bộ periodic schedule như one-time work; WorkManager giữ lịch lặp tương lai. Retry/error có semantics khác với “chấm dứt toàn bộ subscription”. Worker phải ghi **kết quả nghiệp vụ** vào DB/cache/telemetry, không dùng một trạng thái WorkInfo duy nhất làm chứng cứ dữ liệu catalog luôn mới.

### 7.5. Khi có dữ liệu cần sync ngay thì sao?

Đừng chỉ chờ periodic work. Khi người dùng vừa lưu một biên nhận:

1. Ghi local outbox.
2. Enqueue **one-time** phù hợp với mạng/điều kiện.
3. Có thể dùng một lần reconcile định kỳ nhẹ làm **safety net** nếu sản phẩm cần, nhưng không phụ thuộc nó làm đường chính.

Periodic work là một công cụ **bù cơ hội**, không thay các trigger có chủ đích từ biến động dữ liệu.

## 8. Constraints, thời gian chờ và expedited work

### 8.1. Constraints thực thi không phải “bảo đảm thành công”

```kotlin
val constraints = Constraints.Builder()
    .setRequiredNetworkType(NetworkType.UNMETERED)
    .setRequiresCharging(true)
    .setRequiresBatteryNotLow(true)
    .setRequiresStorageNotLow(true)
    .build()
```

Ví dụ trên chỉ phù hợp với một tác vụ **rất có thể chờ** và có chi phí lớn (ví dụ download model dữ liệu lớn theo user opt-in). Nếu dùng cho **gửi biên nhận quan trọng**, user có thể không bao giờ cắm sạc hoặc không có Wi-Fi unmetered; dữ liệu sẽ backlog lâu. Chọn constraints theo **SLA và khả năng chờ thực tế**, không thêm tất cả flags vì tưởng “an toàn hơn”.

### 8.2. Mạng có nhiều trạng thái

- `CONNECTED`: thiết bị đang có network connection được OS nhận biết; không chứng minh TLS/API reachable.
- `UNMETERED`: chỉ dùng khi sản phẩm có thể chờ một network không bị tính phí theo đánh giá của OS.
- Có thể cần cân nhắc roaming/metered theo mạng, OS, WorkManager version và lựa chọn người dùng.

Với upload biên nhận có ảnh lớn, UX có thể cho user chọn **“chỉ gửi qua Wi-Fi”**, lưu lựa chọn trong domain settings và chọn constraints phù hợp; nếu user đổi lựa chọn, cần enqueue/update work policy và kiểm lại trước upload.

### 8.3. Initial delay không phải deadline chính xác

```kotlin
val delayed = OneTimeWorkRequestBuilder<CleanupWorker>()
    .setInitialDelay(2, TimeUnit.HOURS)
    .build()
```

`setInitialDelay` đặt **thời điểm sớm nhất có thể đủ điều kiện** chứ không đặt giờ chạy chắc chắn. Nếu cần xử lý một thanh toán hết hạn theo **thời điểm server**, backend cần enforce expiry; client worker có thể giúp dọn cục bộ khi có cơ hội, không được đóng vai nguồn sự thật của deadline.

### 8.4. Expedited work có quota và policy

Khi có tác vụ ngắn, quan trọng và người dùng vừa yêu cầu, WorkManager hỗ trợ **expedited work** theo điều kiện nền tảng:

```kotlin
import androidx.work.OutOfQuotaPolicy

val request = OneTimeWorkRequestBuilder<ReceiptOutboxWorker>()
    .setInputData(workDataOf("tenant_key" to tenantKey))
    .setExpedited(
        OutOfQuotaPolicy.RUN_AS_NON_EXPEDITED_WORK_REQUEST
    )
    .build()
```

Đây là đoạn minh họa cách **đánh dấu ưu tiên**, không nói rằng mọi upload nên expedited. Expedited:

- Có thể phụ thuộc **quota** và điều kiện OS; không cam kết khởi chạy tức thì.
- `RUN_AS_NON_EXPEDITED_WORK_REQUEST` cho phép fallback sang work thường khi hết quota; chính sách `DROP_WORK_REQUEST` có ý nghĩa khác và có thể làm mất một cơ hội thực thi.
- Có những ràng buộc API/WorkManager cho kết hợp expedited với periodic/initial delay; không sao chép mọi flag scheduling vào expedited request rồi giả luôn hợp lệ.
- Trên các Android phiên bản thấp hơn, WorkManager có thể cần foreground execution để tương thích cơ chế expedited; nếu code worker yêu cầu `ForegroundInfo`, phải triển khai đúng theo WorkManager version và notification policies.
- Không dùng expedited để duy trì stream GPS/Bluetooth, chạy lặp nhiều lần hoặc vượt giới hạn background một cách cơ học.

### 8.5. Nên ưu tiên lúc nào?

| Nhu cầu | Quyết định |
| --- | --- |
| User vừa bấm “Gửi ngay” cho một biên nhận quan trọng; payload nhỏ, có thể hoàn tất nhanh. | Có thể **đánh giá expedited one-time**, đo quota/OS behavior; luôn có fallback. |
| Đồng bộ catalog không cần ngay. | Periodic/ordinary one-time; không expedited. |
| Upload hàng trăm ảnh nhiều giờ. | Không coi expedited là cách chạy vô hạn; đánh giá batch/foreground/system transfer APIs. |
| Nhắc đúng giờ uống thuốc theo quy tắc OS. | WorkManager không phải exact timer; đánh giá AlarmManager/notification strategies phù hợp. |

## 9. CoroutineWorker: code rõ kết quả và cancellation

### 9.1. Tách Worker khỏi business use case

Worker không nên tự chứa HTTP client, auth refresh, database mutation và file manipulation trong một hàm 300 dòng. Ví dụ định nghĩa interface để app inject qua `Application` hoặc `WorkerFactory/Hilt WorkerFactory`:

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException
import java.io.IOException

enum class FlushOutcome {
    DRAINED,
    TEMPORARY_FAILURE,
    BLOCKED_NEEDS_USER_ACTION
}

interface ReceiptSyncUseCase {
    suspend fun flushPending(tenantKey: String): FlushOutcome
}

interface ReceiptSyncProvider {
    val receiptSyncUseCase: ReceiptSyncUseCase
}

class ReceiptOutboxWorker(
    appContext: Context,
    workerParams: WorkerParameters
) : CoroutineWorker(appContext, workerParams) {

    override suspend fun doWork(): Result {
        val tenantKey =
            inputData.getString("tenant_key")
                ?.takeIf { it.isNotBlank() }
                ?: return Result.failure()

        val provider =
            applicationContext as? ReceiptSyncProvider
                ?: return Result.failure()

        return try {
            when (provider.receiptSyncUseCase.flushPending(tenantKey)) {
                FlushOutcome.DRAINED ->
                    Result.success()
                FlushOutcome.TEMPORARY_FAILURE ->
                    Result.retry()
                FlushOutcome.BLOCKED_NEEDS_USER_ACTION ->
                    Result.success()
            }
        } catch (cancel: CancellationException) {
            // Cancellation của WorkManager phải được tôn trọng.
            throw cancel
        } catch (network: IOException) {
            Result.retry()
        }
    }
}
```

**Quan trọng khi triển khai:**

1. Application thực tế phải triển khai `ReceiptSyncProvider` và cung cấp một `ReceiptSyncUseCase` có dependencies đúng scope. Nếu dùng Hilt/Dagger/Koin, cấu hình `WorkerFactory` và khởi tạo WorkManager theo hướng dẫn phiên bản thư viện; ví dụ trên chọn cách đơn giản để thấy ranh giới.
2. `flushPending` **phải kiểm** current account, tenant permission, file integrity, server auth và dữ liệu trong DB. Nó **không được** tự hiểu tenantKey trong InputData là quyền được truy cập.
3. `BLOCKED_NEEDS_USER_ACTION → Result.success()` chỉ hợp lý nếu use case **đã persist** outbox rows thành `NEEDS_ACTION` và dừng retry mù quáng. `SUCCEEDED` của worker không có nghĩa các rows đó được ACK.
4. `IOException` đại diện lỗi I/O tạm thời; production cần phân loại lỗi file vĩnh viễn/mạng/server, không retry vô hạn một `FileNotFoundException` khi file đã mất.
5. Không catch `Throwable`/`Exception` rồi luôn trả `Result.retry()`: lỗi lập trình/schema sai sẽ lặp vô tận và che tình trạng cần sửa.
6. Coroutine có thể bị cancel khi worker bị dừng. Các transaction nhỏ, atomic và checkpoint theo operation giúp phục hồi; tránh giữ lock DB qua lời gọi HTTP dài.

### 9.2. Vì sao không đọc UI context trong Worker?

`Worker` không gắn với Activity đang hiển thị và có thể chạy khi app không có màn hình nào. Không giữ `Activity`, `View`, Fragment, callback Compose hoặc `NavController` trong singleton worker. Thay vào đó:

- Truy cập `applicationContext` và app-scoped services.
- Trạng thái nghiệp vụ lấy từ repository/DB/credential store đúng scope.
- UI quan sát DB và `WorkInfo`, không được worker gọi phương thức đổi navigation trực tiếp.
- Khi cần user đăng nhập lại/xử lý xung đột, persist `NEEDS_ACTION` và hiển thị trên màn hình khi user trở lại.

### 9.3. Điều kiện dừng và số lần thực hiện

`runAttemptCount` có thể hỗ trợ telemetry/retry policy, nhưng không nên dùng nó là **số lần server đã tạo giao dịch**. Một attempt có thể gửi nhiều operations; một operation có thể được gửi từ nhiều attempts. Khi áp dụng retry ceiling:

- Phân biệt lỗi **temporary** và **permanent**.
- Có `nextRetryAt`/attempt state trong outbox theo từng operation, nếu cần chính sách chính xác hơn WorkManager backoff.
- Giữ lý do lỗi/correlation ID; không xóa phiếu chỉ vì đạt retry ceiling.
- Có thể chuyển một số record sang `NEEDS_ACTION` để nhân viên hoặc support can thiệp.

### 9.4. Khi worker bị cancel trong lúc request đang chạy

```text
Worker sends OP-101
  -> Server commits receipt
  -> Android cancels the coroutine (constraint changed)
  -> Client does not persist ACK

Later:
  -> New attempt reads OP-101 still PENDING
  -> Sends same operation ID and immutable payload
  -> Server replays receipt or responds with committed status
  -> Client records ACK
```

**Cancellation không thể rollback một HTTP side effect đã commit**. Giải pháp đúng là idempotency contract phía backend và local reconciliation, không là một `try/finally` cố hứa xóa giao dịch server.

## 10. Unique work, tên và chính sách chống trùng lịch

### 10.1. Vì sao work requests dễ bị lặp?

Khi user:

- Bấm nút “Gửi” nhiều lần.
- App `onResume` và repository cùng enqueue.
- Network callback/FCM event cùng báo có mạng.
- Process restart và reconciliation cùng chạy.

Nếu mỗi event enqueue một `OneTimeWorkRequest` độc lập, có thể có nhiều workers đụng cùng outbox, gây quá tải, tranh lease và tăng số lần gửi. **Unique work** giúp điều phối, nhưng **không thay DB locks/idempotency**.

### 10.2. Chính sách của one-time unique work

| Chính sách | Ý tưởng | Khi nào dùng / rủi ro |
| --- | --- | --- |
| `KEEP` | Nếu có chuỗi unique work chưa hoàn thành phù hợp, giữ work hiện có thay vì enqueue mới. | Phù hợp debounce; **có race**: record mới đến đúng lúc worker vừa drain xong có thể chưa được xử lý nếu enqueue bị KEEP bỏ qua. |
| `REPLACE` | Cancel work cũ theo semantics rồi thay bằng mới. | Hữu ích khi job cũ không còn giá trị; không thích hợp hủy một upload đã có side effect chỉ để “làm mới lịch”. |
| `APPEND` | Nối work mới sau leaf work hiện có. | Nếu prerequisites lỗi/cancel, dependency có thể bị ảnh hưởng; có thể thành chain dài. |
| `APPEND_OR_REPLACE` | Nối khi phù hợp, bỏ dependencies không thể tiếp tục theo policy. | Hữu ích cho các trigger nối tiếp; vẫn cần giới hạn chain/reconciliation. |

### 10.3. Cảnh báo race với KEEP

```mermaid
sequenceDiagram
    participant W as Worker
    participant DB as Outbox
    participant U as UI
    participant WM as WorkManager
    W->>DB: Query pending => empty
    U->>DB: Insert OP-NEW
    U->>WM: enqueueUnique KEEP
    Note over WM: Worker cũ chưa hoàn thành nên KEEP giữ cũ
    W->>WM: Result.success
    Note over DB: OP-NEW vẫn pending, chưa có lịch mới
```

**Giải pháp** không chỉ đổi một enum ngẫu nhiên: chọn policy phù hợp với mô hình drain, dùng trigger/reconciliation sau transaction và khi app active, có thể dùng chain append/hậu kiểm trạng thái; work scheduling không được xem là hệ thống queue duy nhất. **DB outbox là nguồn sự thật** và cần có đường khôi phục mọi pending records.

### 10.4. Tên unique work theo scope

Tên `"receipt-outbox"` dùng chung cho toàn ứng dụng có thể khiến worker một tenant cản worker tenant khác. Một app đa tài khoản có thể dùng:

```text
unique work key:
  "receipt-outbox:<opaqueTenantScopeID>"

tags:
  "receipt-outbox"
  "account-scoped-sync"

input:
  scope reference only, no raw token or PII
```

Không lưu username, số điện thoại, token hoặc địa chỉ vị trí trong `workName`/`tags` để tránh rò sang diagnostics/logs. Nếu không có phiên hợp lệ cho scope, worker **không tự mở dữ liệu tenant đó để gửi bằng account khác**.

### 10.5. Cancel unique work không xóa dữ liệu nghiệp vụ

```kotlin
import android.content.Context
import androidx.work.WorkManager

fun stopSchedulingForScope(
    context: Context,
    tenantKey: String
) {
    WorkManager.getInstance(context).cancelUniqueWork(
        "receipt-outbox:$tenantKey"
    )
}
```

Hàm này **yêu cầu hủy lịch/work**, không bảo đảm một HTTP request đã tới server được rollback hoặc outbox rows biến mất. Khi logout:

1. Hủy/suspend công việc liên quan theo policy.
2. Đánh dấu session generation/account scope trong repository.
3. Không xóa vội dữ liệu pending ngoài retention/domain rules.
4. Khi user login lại đúng account, reconcile/reschedule những operations được phép.

## 11. Room/SQLite outbox: giao dịch phải tồn tại trước khi lập lịch

### 11.1. Ghi một ý định nghiệp vụ bất biến

Tình huống user bấm **Hoàn tất giao hàng** gồm hai hành động:

1. Ghi `Receipt` vào local DB với nội dung đã xác nhận.
2. Ghi `OutboxOperation` có operation ID ổn định để gửi lên backend.

Hai record phải nằm trong **cùng một local database transaction**. Nếu chỉ ghi biên nhận trước rồi app crash khi chưa ghi outbox, dữ liệu còn trong DB nhưng không có ý định đồng bộ; nếu chỉ ghi outbox trước rồi chưa ghi biên nhận, worker có thể thấy operation không có payload.

### 11.2. Ví dụ Room entities theo nghiệp vụ

Các class dưới đây minh họa **schema đầu vào cho bài**; một hệ thống thật cần indices/foreign key, migration, encryption/backup policy và format phù hợp:

```kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "receipt",
    indices = [Index(value = ["tenantKey", "receiptId"], unique = true)]
)
data class ReceiptEntity(
    @PrimaryKey val receiptId: String,
    val tenantKey: String,
    val referenceCode: String,
    val capturedAtUtc: Long,
    val amountMinorUnits: Long,
    val localState: String
)

@Entity(
    tableName = "outbox_operation",
    indices = [
        Index(value = ["tenantKey", "state"]),
        Index(value = ["receiptId"])
    ]
)
data class OutboxEntity(
    @PrimaryKey val operationId: String,
    val receiptId: String,
    val tenantKey: String,
    val payloadRevision: Int,
    val state: String,
    val attemptCount: Int,
    val nextRetryAtUtc: Long?,
    val serverReceiptId: String?
)
```

**Giới hạn:** dùng `String` cho `state` giúp ví dụ ngắn, nhưng production nên có enum/adapter validation, schema migration, DB constraints và không cho phát sinh trạng thái lạ. `capturedAtUtc` tính bằng epoch milliseconds giả định, không phải server audit timestamp có thể tin tuyệt đối; giữ ý nghĩa và đơn vị rõ trong cả client/backend.

**Không đồng nhất** `receiptId` (định danh biên nhận) với `operationId` (định danh thao tác gửi). Một biên nhận có thể có phiên bản sửa hoặc ảnh bổ sung cần các operations khác. Idempotency key phải ràng buộc payload/version và tenant theo hợp đồng backend.

### 11.3. Kotlin: local transaction lưu receipt và outbox

```kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Database
import androidx.room.RoomDatabase
import androidx.room.withTransaction
import java.util.UUID

@Dao
interface ReceiptDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insertReceipt(record: ReceiptEntity)

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insertOperation(operation: OutboxEntity)
}

@Database(
    entities = [ReceiptEntity::class, OutboxEntity::class],
    version = 1,
    exportSchema = true
)
abstract class ReceiptDb : RoomDatabase() {
    abstract fun receiptDao(): ReceiptDao
}

suspend fun persistConfirmedReceipt(
    db: ReceiptDb,
    receipt: ReceiptEntity
): String {
    val operationId = UUID.randomUUID().toString()
    db.withTransaction {
        db.receiptDao().insertReceipt(receipt)
        db.receiptDao().insertOperation(
            OutboxEntity(
                operationId = operationId,
                receiptId = receipt.receiptId,
                tenantKey = receipt.tenantKey,
                payloadRevision = 1,
                state = "PENDING",
                attemptCount = 0,
                nextRetryAtUtc = null,
                serverReceiptId = null
            )
        )
    }
    return operationId
}
```

**Quan trọng về unique constraints:** `receiptId` ở ví dụ là khóa chính toàn DB, còn unique index (`tenantKey,receiptId`) chỉ là minh họa phạm vi; nếu thực tế receipt IDs **chỉ duy nhất trong một tenant**, phải đổi schema để có composite key/ID global phù hợp. Không tin rằng index redundant giải quyết multi-tenancy. Đặt invariant trong DB và test migration.

Sau khi `persistConfirmedReceipt` trả về:

- App có thể báo **“Đã lưu trên thiết bị”**.
- Gọi `enqueueReceiptUpload(context, tenantKey)`.
- Nếu enqueue thất bại hoặc app crash ngay sau DB commit, lần launch/login/reconcile **phải phát hiện outbox PENDING** và enqueue lại.

**Không đặt lời gọi HTTP dài vào `withTransaction`**. Transaction chỉ bảo vệ những thay đổi local, không thể rollback server khi request đã commit.

### 11.4. Worker nên claim records theo lô

Để nhiều workers không cùng xử lý một record:

```text
Outbox row states:
  PENDING
  IN_FLIGHT (lease owner, lease expires at)
  RETRY_WAIT (nextRetryAt)
  ACKED
  NEEDS_ACTION

In one short DB transaction:
  select eligible rows for current authorized tenant
  mark them IN_FLIGHT with attempt/lease token

Outside transaction:
  upload immutable payload using stable operationId

In another short transaction:
  verify lease/attempt token
  persist ACK / retry / needs-action
```

Một **lease** cần có hạn hết hiệu lực vì worker có thể bị kill mà không kịp release. Sau lease timeout, công việc mới được phép reclaim, nhưng có thể server đã commit; idempotency giải quyết tình huống **trùng side effect**. Dùng transaction/compare-and-set để hai workers không cùng claim một hàng khi có nhiều trigger.

### 11.5. File attachments có tính bền riêng

Room transaction **không** bảo đảm một file ảnh được ghi atomically cùng database. Quy trình:

1. Import/stage ảnh ở app-private durable storage.
2. Validate bytes/hash và **promote** file.
3. Trong một transaction ghi receipt + attachment references + outbox.
4. Nếu DB commit thất bại, file có thể trở thành orphan; cần cleanup có reference/age/lease policy.
5. Nếu DB có reference nhưng file mất, chuyển `NEEDS_ACTION`, không trả `Result.retry()` vô hạn như một lỗi mạng.

Không lưu một URI chọn ảnh có quyền truy cập tạm trong InputData rồi đợi công việc chạy sau nhiều ngày.

## 12. Retry, backoff và HTTP status: không phải lỗi nào cũng giống nhau

### 12.1. Phân loại thất bại theo tính có thể khôi phục

| Tín hiệu | Ý nghĩa có thể | Hành động đề xuất |
| --- | --- | --- |
| Thiết bị offline, DNS/TLS/network timeout thoáng qua. | Tạm thời hoặc chưa xác định server commit. | Giữ operation/payload, retry với idempotency key; không tạo record mới. |
| HTTP 408 hoặc 5xx. | Có thể retry tùy contract; **5xx sau commit có thể xảy ra**. | Backoff, lưu nguyên operation ID, quan sát retry budget. |
| HTTP 429 (rate limit). | Server giới hạn số requests. | Tôn trọng Retry-After/rate policy theo thiết kế; tránh spam, batch. |
| HTTP 401. | Token hết hạn/không hợp lệ. | Thử refresh session **có giới hạn/đúng account**, nếu cần user login thì NEEDS_ACTION. |
| HTTP 403. | Server từ chối quyền, tenant mismatch hoặc policy. | Không retry mù; dừng với NEEDS_ACTION, kiểm security. |
| HTTP 400/422 (invalid payload). | Schema/validation sai. | Persist field/form errors, cần sửa dữ liệu hoặc ứng dụng. |
| HTTP 409/412 (xung đột phiên bản). | Conflict hoặc precondition failed. | Phân loại/sync reconcile theo domain contract, không blind overwrite. |
| File attachment không còn. | Dữ liệu nguồn bị mất/hỏng. | NEEDS_ACTION/quy trình khôi phục, không chờ mạng. |
| Worker bị OS stop/cancel. | Execution chưa hoàn tất. | Dừng an toàn, giữ DB state để retry/reclaim. |

HTTP status là **gợi ý phân loại**, không đủ một mình để suy nghiệp vụ: API có thể dùng 409 cho idempotency replay, 422 cho validation hoặc 403 vì quyền ca đã đổi. Cần **contract server cụ thể** và mã lỗi có cấu trúc.

### 12.2. Không retry lại ngay mỗi giây

`BackoffPolicy.EXPONENTIAL` giúp giảm áp lực mạng khi lỗi tạm thời. Tuy nhiên:

- WorkManager có giới hạn backoff và OS có thể hoãn thêm.
- Nếu API trả `Retry-After`, thời gian đó **không tự động** được WorkManager đảm bảo chỉ vì bạn return `Result.retry()`.
- Có thể lưu `nextRetryAt` trong DB và đặt delay/scheduling phù hợp, nhưng **không coi delay là đồng hồ chính xác**.
- Thêm jitter nếu nhiều thiết bị cùng retry; không tự retry 10.000 phiếu đồng loạt sau outage.

### 12.3. Ví dụ quyết định lỗi thuần

```kotlin
enum class SyncErrorKind {
    NETWORK,
    RATE_LIMITED,
    SERVER_TEMPORARY,
    AUTH_REQUIRED,
    FORBIDDEN,
    INVALID_PAYLOAD,
    CONFLICT,
    MISSING_LOCAL_FILE
}

enum class ItemDisposition {
    RETRY_LATER,
    REAUTHENTICATE,
    NEEDS_USER_ACTION
}

fun decideDisposition(error: SyncErrorKind): ItemDisposition =
    when (error) {
        SyncErrorKind.NETWORK,
        SyncErrorKind.RATE_LIMITED,
        SyncErrorKind.SERVER_TEMPORARY ->
            ItemDisposition.RETRY_LATER

        SyncErrorKind.AUTH_REQUIRED ->
            ItemDisposition.REAUTHENTICATE

        SyncErrorKind.FORBIDDEN,
        SyncErrorKind.INVALID_PAYLOAD,
        SyncErrorKind.CONFLICT,
        SyncErrorKind.MISSING_LOCAL_FILE ->
            ItemDisposition.NEEDS_USER_ACTION
    }
```

Đây là **policy dạy học bảo thủ**: trong sản phẩm thật, lỗi `CONFLICT` có thể tự reconcile theo phiên bản và domain rules; `AUTH_REQUIRED` có thể được giải quyết bằng token refresh an toàn. Không “xử lý” 403 bằng cách tự đổi tài khoản/token hoặc bỏ permission check.

### 12.4. Tách backoff WorkManager và retryAt từng operation

Một worker xử lý 20 operations:

- 14 operation upload thành công → ghi `ACKED`.
- 3 operation bị validation → `NEEDS_ACTION`.
- 3 operation HTTP 503 → `RETRY_WAIT` với schedule/attempt riêng.

Nếu worker chỉ return `Result.retry()` mà không persist trạng thái từng item, attempt sau có thể **gửi lại cả 14 ACKED records**. Đúng hơn: mỗi operation có trạng thái bền, worker chỉ đọc **eligible pending/retry rows**, và worker-level retry phản ánh **còn công việc tạm thời cần chạy lại**.

### 12.5. Không dùng retry vô hạn thay monitoring

Nếu một client build sai schema khiến 422 liên tục, việc trả `Result.retry()` mãi có thể gây hao pin/băng thông và che lỗi. Thiết kế:

- Giới hạn nỗ lực theo **loại lỗi**, không chỉ tổng số attempts.
- Có tiêu chí dừng/prompt người dùng và mã lỗi support.
- Thu telemetry redacted: loại lỗi, số lô pending, tuổi lô lâu nhất.
- Đưa lỗi hệ thống đủ nghiêm trọng vào bug tracking/release QA.

## 13. Idempotency: “chạy lại an toàn” thay cho “chỉ chạy một lần”

### 13.1. Vì sao exactly-once không đến từ mobile scheduler?

Giả sử:

```mermaid
sequenceDiagram
    participant W as WorkManager Worker
    participant DB as Local Outbox
    participant S as Backend
    W->>DB: Claim OP-101
    W->>S: POST receipt, Idempotency-Key OP-101
    S->>S: Commit receipt and idempotency record
    S--xW: ACK mất do mạng
    W->>DB: Giữ retry/unknown
    Note over W,DB: Android dừng work hoặc retry sau backoff
    W->>DB: Read OP-101 cùng payload hash
    W->>S: POST lại cùng key/payload
    S-->>W: Cùng server receipt ID đã commit
    W->>DB: Mark OP-101 ACKED
```

Chúng ta không chứng minh **worker chạy đúng một lần**, mà thiết kế **hiệu ứng nghiệp vụ không bị nhân đôi** dù request được gửi nhiều lần. Đây là điểm cốt lõi của hệ thống offline-first.

### 13.2. Contract backend tối thiểu

Một idempotent endpoint cần thỏa thuận rõ:

- Khóa idempotency có scope **tenant/account/endpoint/operation type** phù hợp.
- Server lưu lại operation ID/payload fingerprint và kết quả commit trong một ranh giới giao dịch.
- Retry **cùng key + cùng payload** nhận lại cùng kết quả hoặc response trạng thái phù hợp.
- **Cùng key + payload khác** bị từ chối hoặc xử lý rõ, không âm thầm sửa giao dịch cũ.
- Key có retention/window hợp lý theo hợp đồng. Client không được giả server giữ key vô hạn.
- Khi client đổi phiên/thiết bị, server vẫn kiểm auth/authorization, không dùng idempotency key như một secret hay bằng chứng quyền.

`WorkRequest.id` không nhất thiết nên trở thành idempotency key, bởi **nhiều work requests có thể xử lý cùng một operation**, và một work request có thể xử lý nhiều operations. Tốt hơn dùng `OutboxOperation.operationId` có tuổi đời độc lập với scheduler.

### 13.3. Bản upload file phải bất biến trong cùng operation

Nếu ảnh được mã hóa JPEG lần đầu với quality 80, rồi lúc retry user đổi quality xuống 60 nhưng client vẫn gửi cùng operation ID, hash/payload thay đổi. Server không thể xác định đây là retry hay một ý định chỉnh sửa. Vì thế:

1. Persist **derived file** khi user xác nhận.
2. Tính hash trên bytes cuối.
3. Gắn operation ID với file/hash/metadata revision đã chốt.
4. Khi retry, gửi lại đúng bytes hoặc dùng explicit update/new operation.

**Worker không tự lấy GPS mới, chụp ảnh mới, đổi quality hoặc tăng thời gian biên nhận tại mỗi attempt.** Nếu server cần thời điểm sự kiện, dùng `capturedAt` bền đã ghi lúc người dùng xác nhận.

### 13.4. Database atomicity không thay network atomicity

Một local transaction có thể bảo đảm:

```text
Receipt + OutboxOperation inserted together.
```

Nhưng không thể bảo đảm:

```text
Local receipt transaction + remote HTTP commit
is one cross-device atomic transaction.
```

Vì vậy cần **outbox + retry + idempotency + reconciliation**, không dùng một hàm `withTransaction { api.post(...); dao.update(...) }` rồi coi rollback SQLite sẽ rollback request server.

## 14. Quan sát tiến trình: WorkInfo khác trạng thái nghiệp vụ

### 14.1. WorkInfo hữu ích cho scheduler

WorkManager có thể cho quan sát `WorkInfo` theo ID/tag/unique name qua APIs hỗ trợ (Flow/LiveData tùy version). Các thông tin:

- `ENQUEUED/RUNNING/BLOCKED/SUCCEEDED/FAILED/CANCELLED`.
- `runAttemptCount`.
- `progress` do worker đặt qua `setProgress`.
- Output Data của worker.

Ví dụ trong repository/UI model có thể combine:

```text
WorkInfo:
  RUNNING, runAttemptCount=2

Outbox:
  14 ACKED, 3 RETRY_WAIT, 3 NEEDS_ACTION

UI:
  "Đã đồng bộ 14 mục; 3 đang chờ thử lại; 3 cần xử lý"
```

**Đừng hiển thị “Đã đồng bộ 20 mục” chỉ vì WorkInfo.State.SUCCEEDED.** Worker có thể thành công về trách nhiệm **phân loại** trong khi còn mục cần người dùng sửa.

### 14.2. Progress là tín hiệu tiện ích, không là durable receipt

```kotlin
import androidx.work.workDataOf

// Trong CoroutineWorker doWork() khi đang xử lý batch:
setProgress(
    workDataOf(
        "processed_items" to processedCount,
        "total_items" to totalAtStart
    )
)
```

Tính năng progress có giới hạn kích thước Data và semantics theo vòng đời work; nó có thể reset giữa attempts và không đảm bảo tồn tại như một **bản ghi giao dịch** sau khi work hoàn tất. Đếm số biên nhận ACKED trong DB mới là nguồn sự thật cho UI và audit.

### 14.3. Truy vấn bằng Flow / Lifecycle

Giả mã:

```text
UI starts observing repository:
  receiptsFlow(tenant)           -> source of business truth
  workStatusFlow(uniqueWorkName) -> scheduler diagnostic

Combine into immutable UiState:
  pendingCount, ackedCount, needsActionCount
  schedulerRunning, lastAttemptAt, nextRetryHint

UI navigates away:
  collect stops with lifecycle
  repository/outbox remain durable
```

Không truyền `Activity` vào Worker để update một `TextView` trực tiếp. UI có thể biến mất/recreate; các observer phải theo lifecycle và không giữ memory leak.

### 14.4. Telemetry nên giúp điều hành chứ không làm lộ dữ liệu

Nên đo:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Số operation PENDING/RETRY_WAIT/NEEDS_ACTION theo version app. | Sức khỏe outbox. |
| Tuổi operation chưa ACK lâu nhất, median/P95 theo nhóm. | Mức trì hoãn thực tế. |
| Attempt count, network/server error categories. | Hành vi retry và outage. |
| Thời gian từ local commit đến ACK. | SLA trải nghiệm, không đồng nhất với WorkManager start latency. |
| Tỉ lệ duplicate operations được server replay idempotently. | Tính đúng contract retry. |
| Worker stop/cancel/constraint change vs actual sync outcome. | Ảnh hưởng background OS. |
| Khối lượng bytes, pin/network usage nếu đo được. | Tối ưu constraints/batching. |

Không log nguyên ảnh, token, tọa độ nhạy cảm, số điện thoại/địa chỉ hay raw payload để “debug” WorkManager. Work tags/unique names và analytics cần dùng **opaque identifiers** theo chính sách riêng tư.

## 15. Công việc dài, foreground execution và giới hạn hệ điều hành

### 15.1. WorkManager không phải giấy phép chạy vô hạn

Một `Worker` thông thường chịu giới hạn thời gian thực thi và quyền phân bổ tài nguyên của OS. Trên Android, WorkManager có các cơ chế để xử lý **long-running workers** bằng cách đưa work lên foreground với một notification khi thực sự phù hợp. Nhưng điều đó:

- **Không làm mất** quy tắc foreground service types/permissions/notification.
- Không tự cho phép khởi động GPS/camera/microphone chỉ với permission while-in-use khi app đã background.
- Không hứa tiến trình không bị kết thúc hoặc không bị ảnh hưởng bởi job quotas.
- Có thể chịu các ràng buộc mới theo target SDK/Android phiên bản hiện đại; trên Android 16, **job quota** cần được đánh giá đặc biệt với các long-running workers dựa trên JobScheduler.

Một file upload mất vài phút và một phiên Bluetooth phải chạy cả ca là **hai loại công việc khác nhau**. Chỉ dùng long-running worker khi semantics job/batching/dữ liệu phù hợp WorkManager.

### 15.2. Khi nào cần foreground notification?

Nếu người dùng đã chủ động bắt đầu một upload dài mà có thể nhìn thấy/kiểm soát, app cần xem:

1. Tác vụ có đúng điều kiện dùng foreground execution trên target OS?
2. Notification channel/content, khả năng hủy và privacy.
3. Foreground service type tương ứng (**dataSync** khi phù hợp, không phải `location` chỉ vì payload từng chứa tọa độ).
4. Các type-specific permissions và manifest merge của WorkManager foreground service theo hướng dẫn thư viện.
5. Các giới hạn FGS start, quotas, time limits và policy cửa hàng ứng dụng.

**Không tự copy một `setForeground(ForegroundInfo(...))` snippet cũ** mà bỏ qua manifest/service type trên Android 14+; cấu hình đúng phụ thuộc WorkManager version, `targetSdkVersion` và API level. Một worker chạy foreground vì upload vẫn **không cần ACCESS_BACKGROUND_LOCATION** khi nó chỉ gửi dữ liệu GPS đã lưu từ trước.

### 15.3. Công việc hệ thống chuyên biệt có thể hợp hơn

Đối với những luồng tải xuống/tải lên do người dùng bắt đầu có thời gian dài, Android có những **API chuyển dữ liệu và jobs có chế độ do người dùng khởi tạo** tùy OS/version. Cần so sánh:

- WorkManager + chunked upload.
- Các foreground/background transfer APIs có hỗ trợ trong Android hiện hành.
- User-initiated data transfer job hoặc API do nền tảng thiết kế cho transfer lâu, nếu điều kiện sản phẩm phù hợp.

Không mặc định “WorkManager là chuẩn cho mọi tác vụ dài”. WorkManager thường tốt cho **deferrable persistent tasks**, còn một số công việc **không trì hoãn, lâu và user-visible** có cơ chế hệ thống khác được hỗ trợ tốt hơn.

### 15.4. Vì sao chia batch giảm rủi ro

Nếu phải upload 1.000 biên nhận, đừng giữ một worker xử lý hàng giờ trong một transaction. Có thể:

- Claim một batch nhỏ, ví dụ **20 operations** theo policy hệ thống (con số này là ví dụ, không là mặc định WorkManager).
- Upload idempotently, persist ACK của từng item.
- Check cancellation giữa items.
- Khi hết execution window, các rows chưa ACK vẫn trong outbox để worker sau tiếp tục.
- Sắp xếp theo độ ưu tiên/tuổi, không để một operation lỗi vĩnh viễn chặn mọi operation khác.

Batching giúp giảm peak RAM, hạn chế thời gian giữ resources và cải thiện công bằng giữa nhiều loại công việc. Tùy backend, có thể dùng batch API để giảm request count, nhưng phải định nghĩa **partial success** và idempotency per item.

### 15.5. Điều không được hứa với người dùng

Không nên ghi trên UI:

> “Ứng dụng đã đóng, chắc chắn đồng bộ thành công trong 30 giây.”

Nên ghi:

> “Biên nhận đã lưu trên thiết bị. Ứng dụng sẽ thử đồng bộ khi kết nối và điều kiện hệ thống cho phép. Bạn có thể mở lại màn hình để xem trạng thái hoặc gửi lại khi cần.”

Đây không phải giảm kỳ vọng vô cớ, mà là **mô tả chính xác hợp đồng của hệ điều hành**. Nếu sản phẩm cần bảo đảm tuyệt đối một deadline, cần cơ chế **server-side processing, ack/push, phiên foreground có xác nhận** hoặc thay đổi yêu cầu.

## 16. Lifecycle, permission, reboot và bảo mật khi worker chạy muộn

### 16.1. Lúc enqueue và lúc chạy có thể khác nhau hàng giờ

Nhân viên A đang đăng nhập và lưu ảnh lúc 08:30. Đến 10:00, worker mới được chạy, khi đó:

- User có thể **đã logout**, chuyển sang tài khoản B hoặc chuyển kho.
- Backend có thể **thu hồi quyền** A.
- File ảnh có thể đã bị người dùng xóa hoặc bị OS dọn cache nếu lưu sai chỗ.
- Network đã đổi từ Wi-Fi sang roaming; người dùng đã đổi lựa chọn sync.
- Session token cũ có thể hết hạn; refresh credentials có thể cần xác thực lại.
- OS có thể đã thay đổi permission/location/media access.

Vì vậy một WorkRequest được tạo khi tất cả điều kiện hợp lệ **không là snapshot authorization vĩnh viễn**. Ngay trong `doWork()`, use case phải kiểm **account, file availability, policy, server authorization** trước khi phát side effect.

### 16.2. WorkManager không tự cấp quyền dữ liệu

Nếu worker chỉ **upload bản ghi GPS đã được thu hợp lệ** ở foreground, không cần bật vị trí nền chỉ vì worker chạy khi màn hình đóng. Nếu worker định **lấy vị trí GPS mới**, quét BLE hoặc chụp camera trong background:

- Cần permission/capability phù hợp **tại thời điểm truy cập**.
- Cần execution mode mà OS cho phép cho loại dữ liệu đó.
- Cần business consent/active shift và ràng buộc tài khoản.
- WorkManager `Constraints` không làm các điều kiện đó biến mất.

Tương tự, `NetworkType.CONNECTED` không mở quyền đọc file picker đã hết hạn. **Đừng dùng worker làm đường vòng để tránh camera/location/Bluetooth permission rules.**

### 16.3. Logout và đổi tenant

Một quy trình an toàn:

```mermaid
flowchart TD
    A["Worker được đánh thức theo tenant A"] --> B{"Current session cho A còn hợp lệ?"}
    B -->|Không| C["Không upload; persist NEEDS_ACTION/hold"]
    B -->|Có| D{"Outbox row/file thực sự thuộc A?"}
    D -->|Không| STOP["Từ chối: scope mismatch"]
    D -->|Có| E["Fetch current credential for A"]
    E --> F{"Server authorizes operation A?"}
    F -->|Không| G["BLOCKED/NEEDS_ACTION; không tự đổi token"]
    F -->|Có| H["Upload stable ID/payload, persist ACK"]
```

Khi người dùng logout, `cancelUniqueWork` giúp hạn chế tiếp tục attempt, nhưng **không đủ** nếu request mạng đã gửi trước đó. Server vẫn phải kiểm quyền, operation ID phải ràng buộc tenant và client không được reuse token của B cho payload A.

Một số ứng dụng cho phép quản nhiều tenant trong cùng account hoặc session nền có scope riêng. Khi đó policy có thể cho xử lý tenant A **dù UI đang hiển thị B**, nhưng phải có **ủy quyền rõ và credentials/scope tách biệt**; không dựa vào biến global `currentTenantKey` không đủ ngữ nghĩa.

### 16.4. Reboot, force-stop và restrictions

WorkManager được thiết kế để có khả năng **tồn tại qua các gián đoạn vòng đời thông thường** và khôi phục lịch theo cơ chế OS, nhưng kết quả còn tùy điều kiện thực tế:

- **Process death:** persisted WorkSpec còn; OS có thể chạy lại theo lịch/constraints.
- **Device reboot:** scheduler/WorkManager cần làm việc với cơ chế khôi phục phù hợp; không biến reboot thành bảo đảm “chạy ngay khi bật máy”.
- **User force-stop:** Android hạn chế app tự chạy; cơ chế phát hiện/khôi phục có thể cần đến cơ hội app được phép khởi động lại. Không cam kết app bị người dùng force-stop vẫn tự chạy đều trong nền.
- **Uninstall/app data cleared:** dữ liệu/lịch thuộc ứng dụng có thể bị xóa. WorkManager không phải backup ngoài thiết bị.
- **Battery/Doze/App Standby:** job có thể bị hoãn hoặc bị giới hạn dù có mạng.
- **OS update/target SDK change:** behavior quota/foreground-service permission có thể khác.

Nếu dữ liệu giao nhận cần bảo đảm ngoài thời điểm app có cơ hội chạy, cân nhắc **server-originated workflow**, gửi ngay khi app đang hoạt động, thông báo trạng thái pending hoặc chính sách nghiệp vụ cho phép đồng bộ muộn.

### 16.5. Race giữa cancellation và callback kết quả

```text
T1: Worker starts uploading operation OP-A.
T2: User logs out of A, cancelUniqueWork requested.
T3: HTTP request already reached the backend.
T4: Backend commits OP-A.
T5: Local callback attempts to save ACK under current B.
```

Thiết kế đúng:

- ACK được lưu **theo `operationId + tenantId`**, không theo mutable current-account global.
- Repository dùng transaction/compare-and-set vào row đúng scope.
- Nếu logout đã thay đổi session policy, callback cũ không được điều hướng UI hoặc gửi dữ liệu khác của A bằng B.
- Backend idempotency bảo vệ commit lặp; local reconciler giải quyết unknown outcome khi A đăng nhập lại hợp lệ.

### 16.6. Direct Boot, file protection và storage

Trong một số trạng thái sau reboot nhưng trước user unlock, **credential-encrypted storage** trên Android có thể chưa khả dụng theo cách app cần. WorkManager không tự làm mọi file/credential đọc được ở trạng thái Direct Boot. Nếu sản phẩm thật sự cần chạy trước unlock, phải đánh giá **Direct Boot aware components, device-protected storage, dữ liệu được phép lưu tại đó và security review**; tuyệt đối không đưa token/ảnh nhạy cảm sang vùng ít bảo vệ chỉ để worker chạy sớm.

Trong đa số ứng dụng giao nhận, **chờ user unlock/session hợp lệ rồi sync** là lựa chọn đáng cân nhắc hơn việc làm phức tạp bảo mật storage.

## 17. So sánh Android WorkManager với tác vụ nền trên iOS

### 17.1. Không copy API 1:1

Ứng dụng cần phát hành trên Android/iOS không nên định nghĩa một wrapper kiểu:

```text
scheduleBackgroundTask(every = 30.seconds, guaranteed = true)
```

rồi kỳ vọng cả hai hệ điều hành đáp ứng giống nhau. WorkManager thuộc Android Jetpack; iOS có những cơ chế khác như **BGTaskScheduler**, **background URLSession**, **Core Location background modes** hoặc API chuyên biệt theo tác vụ.

| Mục đích | Android | iOS | Quy tắc chung |
| --- | --- | --- | --- |
| Upload file đã lưu, có thể hoãn | WorkManager, file + outbox. | Background URLSession hoặc BGTaskScheduler phù hợp, file + outbox. | File bền, idempotency, session scope, không hứa đúng giây. |
| Refresh catalog định kỳ xấp xỉ | PeriodicWorkRequest. | BGAppRefreshTask hoặc cơ chế phù hợp theo OS. | Thời điểm OS quyết định, không là cron chính xác. |
| Xử lý nền lâu theo yêu cầu user | Đánh giá foreground service/WorkManager long-running/system transfer APIs. | Đánh giá transfer/background processing task được OS hỗ trợ. | Quota/lifecycle/permissions, không tự tạo vòng lặp vô hạn. |
| Camera/location/BLE khi app background | Specialized SDK/FGS/permissions khi hợp lệ. | Background modes và API chuyên biệt. | Data permission khác execution capability. |
| Đồng bộ offline khi user mở app trở lại | Repository + coroutine/WorkManager trigger. | Repository + Task/URLSession/BGTask trigger. | DB/outbox là nguồn sự thật. |

### 17.2. Thiết kế use case chung, adapter theo nền tảng

Có thể chia tầng domain:

```text
Shared business contract:
  persist receipt + attachment + immutable sync operation
  upload with idempotency key
  classify retryable vs needs-action vs ACK
  expose counts and per-item business status

Android scheduling adapter:
  WorkManager one-time/unique/constraints

iOS scheduling adapter:
  BGTaskScheduler / background URLSession as supported

Neither adapter:
  owns the only copy of pending data
  guarantees exact timing
  bypasses user permission or auth
```

Sự khác biệt scheduling nên được che sau **giao diện năng lực** (ví dụ `requestSyncOpportunity()`), không che giấu **độ bất định** bằng cách hứa một SLA 30 giây trên cả hai hệ điều hành.

### 17.3. Dùng Flutter/React Native có thay điều kiện nền tảng?

Plugin WorkManager/background tasks của framework đa nền tảng có thể giúp tái sử dụng code, nhưng:

- Bản Android vẫn chịu Doze, JobScheduler quotas, foreground-service rules và WorkManager version.
- Bản iOS vẫn chịu BGTaskScheduler/background URLSession, không chạy Dart/JS liên tục nếu OS suspend.
- Các callback cần khởi tạo engine, dependencies, storage và auth đúng process lifecycle.
- Plugin compatibility phải được test theo **OS target, app lifecycle, background behavior và native integration**, không tin một flag `background=true` thay cho tài liệu nền tảng.

**Chọn đa nền tảng sau khi kiểm rõ khả năng thực tế**, đặc biệt nếu sản phẩm cần file upload, encrypted storage hoặc sensor background.

### 17.4. Bảo đảm nghiệp vụ không được đặt hết lên client scheduler

Những yêu cầu như “đơn hết hạn đúng giờ” hay “server không tính tiền hai lần” phải được **backend** enforce. Mobile worker hỗ trợ gửi ý định/đối soát khi có cơ hội nhưng không thể là nguồn sự thật duy nhất cho ràng buộc thời điểm hoặc tính duy nhất toàn hệ thống.

## 18. Kiểm thử WorkManager: thuần domain, scheduler và thiết bị thật

### 18.1. Ba tầng cần có

| Tầng | Kiểm nội dung nào? | Phương pháp |
| --- | --- | --- |
| **Unit/domain** | Phân loại lỗi, idempotency key, pending/ACK, tenant scope, batch selection. | Fake DB/API/clock/session, không cần WorkManager thật. |
| **WorkManager integration** | Enqueue unique, constraints, worker result, dependency injection, WorkInfo, test driver. | `work-testing`/WorkManagerTestInitHelper và môi trường Android test. |
| **Device/end-to-end** | Doze/background/force-stop, reboot, battery, network switches, OS/target policy. | Thiết bị thật và backend test/fault injection. |

**Không đủ** khi một unit test gọi `doWork()` và nhận `Result.success()`. Nó không chứng minh WorkManager được cấu hình/khởi tạo đúng, constraints có hoạt động, WorkSpec persist, foreground notification hợp lệ hoặc server đã ghi đúng operation.

### 18.2. Unit test Kotlin cho retry classification

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class SyncDispositionTests {
    @Test
    fun networkErrorMustRetryLater() {
        assertEquals(
            ItemDisposition.RETRY_LATER,
            decideDisposition(SyncErrorKind.NETWORK)
        )
    }

    @Test
    fun authorizationDeniedNeedsAction() {
        assertEquals(
            ItemDisposition.NEEDS_USER_ACTION,
            decideDisposition(SyncErrorKind.FORBIDDEN)
        )
    }

    @Test
    fun aMissingFileIsNotSolvedByWaitingForNetwork() {
        assertEquals(
            ItemDisposition.NEEDS_USER_ACTION,
            decideDisposition(SyncErrorKind.MISSING_LOCAL_FILE)
        )
    }

    @Test
    fun expiredSessionCanRequireReauthentication() {
        assertEquals(
            ItemDisposition.REAUTHENTICATE,
            decideDisposition(SyncErrorKind.AUTH_REQUIRED)
        )
    }
}
```

Những test này xác minh **pure mapping**, không đảm bảo repository đã persist lỗi hoặc server trả đúng mã. Test nghiệp vụ tiếp theo phải dùng fake API trả `commit-then-drop-ACK`, kiểm DB/lease/retry vẫn giữ một operation và không gửi bằng token sai tenant.

### 18.3. WorkManager test tools

WorkManager cung cấp test support, thường qua artifact `androidx.work:work-testing`, những công cụ như `WorkManagerTestInitHelper` và `TestDriver` để kiểm điều kiện thay vì chờ device thật:

```text
Test environment:
  initialize WorkManager with test configuration
  enqueue a OneTimeWorkRequest with network constraint
  assert WorkInfo is not treated as business ACK
  simulate constraints met using TestDriver
  inspect resulting WorkInfo and fake repository side effects

Additional cases:
  same unique name enqueued twice
  worker Result.retry and attempt status
  cancellation during network request
  missing injected dependency / worker factory initialization
```

API cụ thể của test helpers và scheduler test mode phụ thuộc phiên bản **androidx.work**. Không tự viết một vòng `Thread.sleep(15 minutes)` để test periodic work; dùng test driver/clock/fake dispatcher khi có thể, và giữ device tests riêng để đo **hành vi OS thật**.

### 18.4. Fault injection cho idempotency

Tình huống test backend:

```text
Local Outbox:
  operationId = OP-101
  payloadHash = H-101
  state = PENDING

Fake API:
  first call: commit OP-101 and DROP HTTP response
  second call: accept same OP-101 + H-101
               return stored receiptId = SRV-501

Assertions:
  server has exactly ONE receipt for OP-101
  client sends same payload/operationId on retry
  local row transitions PENDING/UNKNOWN -> ACKED once
  user sees saved local vs server synced distinctly
```

**Đừng test only “API responded 200”**; mục tiêu là kiểm **trường hợp server đã commit nhưng client không biết**. Đây chính là lý do WorkManager cần phối hợp outbox/idempotency.

### 18.5. Test stop/restart không được kết luận sai

Trong device tests, tách:

- App chuyển background bằng Home button.
- OS chấm dứt process do memory pressure/test controls.
- User force-stop app trong Settings.
- Reboot thiết bị.
- Hạn chế background/battery (Doze/App Standby).
- Offline rồi online ở thời điểm hệ thống tùy chọn.

Những hành vi này **không tương đương**. Nếu một test force-stop không nhận work callback cho đến khi mở app, không có nghĩa dữ liệu pending nên bị xóa. UI/reconciler phải phục hồi khi có cơ hội hợp lệ.

### 18.6. Testing security và privacy

- Worker không log token hoặc raw biên nhận địa chỉ/tọa độ.
- Tenant A operation không bị flush dưới token B.
- Backend thu hồi quyền có kết quả `NEEDS_ACTION`, không retry mãi.
- Logout/cancel không báo server side effect đã rollback.
- File đã được stage đúng quyền, không phụ thuộc tạm vào Photo Picker URI.
- Không tự lấy GPS mới từ Worker chỉ vì payload đã từng có tọa độ.
- Test data nên là synthetic IDs/ảnh, không dùng vị trí người giao hàng thật trong log/hệ thống test.

## 19. Ma trận 48 ca kiểm thử WorkManager và offline sync

Các ca được phân loại theo quyết định **có nên dùng WorkManager không**, tính đúng đắn của lịch, dữ liệu bền, retries và quyền truy cập. Không đánh đồng những ca domain unit test với bằng chứng **OS sẽ chạy đúng lúc**.

| ID | Tình huống | Kết quả cần đạt | Tầng |
| --- | --- | --- | --- |
| WM-01 | User bấm lưu biên nhận, local DB commit thành công. | UI báo **đã lưu trên thiết bị**; outbox có operation bền. | Domain/Room. |
| WM-02 | App crash sau DB commit nhưng trước enqueue. | Reconciliation tìm PENDING và lập lịch lại; không mất operation. | Crash/integration. |
| WM-03 | App enqueue thành công nhưng chưa online. | Work đang chờ, UI không báo server ACK. | WorkManager/UI. |
| WM-04 | Constraint CONNECTED chưa thỏa. | Không cần retry HTTP mù; chờ OS cấp điều kiện. | Scheduler. |
| WM-05 | CONNECTED nhưng API DNS/captive portal lỗi. | Worker phân loại I/O/retry, không đánh dấu ACK. | Integration/network. |
| WM-06 | Server HTTP 503. | Retry có backoff và cùng operation ID. | API/fault injection. |
| WM-07 | Server commit rồi TCP response mất. | Retry cùng payload/key, server chỉ có một biên nhận. | Idempotency E2E. |
| WM-08 | HTTP 429 có Retry-After. | Backoff/rate policy được tôn trọng, không spam API. | API/integration. |
| WM-09 | HTTP 401, refresh credential hợp lệ. | Chỉ refresh đúng account, retry có giới hạn. | Auth. |
| WM-10 | HTTP 401 không thể refresh. | NEEDS_ACTION, giữ pending data, không loop vô hạn. | Auth/UI. |
| WM-11 | HTTP 403 do backend revoke quyền. | Worker không tự đổi token để upload; domain blocked. | Security/backend. |
| WM-12 | HTTP 422 invalid payload. | Lưu lỗi validation, không retry chỉ vì có mạng. | Domain/API. |
| WM-13 | HTTP 409/412 conflict. | Không blind overwrite; theo conflict contract. | Domain/API. |
| WM-14 | File đính kèm không còn tồn tại. | NEEDS_ACTION, không coi là mạng tạm thời. | Storage. |
| WM-15 | File đã persist nhưng source Photo Picker URI hết quyền. | Upload dùng app-private file, không cần picker URI. | Storage/permissions. |
| WM-16 | Result.retry() được gọi một lần. | Work có thể được chạy lại sau backoff, không side effect trùng. | WorkManager/backend. |
| WM-17 | Worker bị cancel giữa HTTP request. | Local outcome unknown an toàn, retry idempotently. | Cancellation/API. |
| WM-18 | Constraints không còn thỏa khi worker đang chạy. | Worker chịu stop/cancel; checkpoint/lease có thể recover. | Device/lifecycle. |
| WM-19 | Một worker có 20 rows, 14 ACK, 3 validation, 3 temporary fail. | DB lưu trạng thái **từng row**, không upload lại 14 ACK. | Batch/domain. |
| WM-20 | Two workers cùng claim một outbox row. | DB claim/lease CAS ngăn xử lý song song không kiểm soát. | Concurrency/DB. |
| WM-21 | Lease của worker bị kill đã hết hạn. | Row có thể reclaim, retry vẫn có idempotency key cũ. | Recovery/DB. |
| WM-22 | Enqueue 10 lần cùng unique name. | Policy được kiểm, không tạo 10 upload đồng thời vô cớ. | Unique work. |
| WM-23 | KEEP race: row mới đến ngay sau query empty. | Reconciliation/chain bảo đảm row mới còn cơ hội chạy. | Scheduling/race. |
| WM-24 | APPEND_OR_REPLACE có chain dài. | Không để work graph tăng mãi; đo/giới hạn enqueues. | WorkManager/performance. |
| WM-25 | REPLACE được dùng khi worker đã gửi request. | Cancellation không được hiểu là server rollback. | Scheduling/backend. |
| WM-26 | PeriodicWorkRequest muốn chu kỳ 1 phút. | Thiết kế bị từ chối, không dùng periodic dưới minimum API. | Architecture. |
| WM-27 | Periodic refresh 6 giờ có flex. | Không assert callback đúng giây; kiểm khi OS cấp cơ hội. | Periodic/device. |
| WM-28 | App mở 5 lần liên tiếp với unique periodic KEEP. | Không tạo 5 lịch lặp giống nhau. | Scheduler. |
| WM-29 | Chính sách periodic được đổi ở version mới. | Migration/update không vô tình giữ config cũ. | Release/integration. |
| WM-30 | Work có initialDelay 2 giờ. | Không gọi là exact alarm/deadline; hệ thống có thể trì hoãn. | Timing. |
| WM-31 | Expedited request còn quota. | Có thể ưu tiên theo OS, không hứa chạy ngay. | Expedited/device. |
| WM-32 | Expedited đã hết quota. | Đúng OutOfQuotaPolicy fallback/drop đã chọn. | Expedited/device. |
| WM-33 | Long-running worker foreground thiếu service type/permission. | Phát hiện lỗi config/OS target; không crash âm thầm. | Android FGS/release. |
| WM-34 | Android hiện đại hạn chế JobScheduler/FGS quota. | Work có đường chờ/chia batch, không báo SLA sai. | Android device. |
| WM-35 | WorkManager được dùng để lấy GPS từng 5 giây. | Architecture review chỉ rõ không phù hợp. | Design review. |
| WM-36 | WorkManager được dùng làm OTP countdown. | Chuyển về UI timer và server expiry, không worker. | Design review. |
| WM-37 | Đồng bộ từ WorkManager khi Activity bị destroy. | Worker không giữ Activity; outbox vẫn hoạt động theo OS. | Lifecycle/device. |
| WM-38 | Android process chết do memory pressure. | Persisted state phục hồi khi OS/app có cơ hội. | Lifecycle/device. |
| WM-39 | User force-stop trong Settings. | Không hứa background tự chạy; pending rows vẫn bền khi mở lại. | Lifecycle/device. |
| WM-40 | Device reboot và chưa unlock. | Không dùng credential-protected bytes/token khi chưa có quyền. | Device/security. |
| WM-41 | User logout A giữa upload và login B. | Không upload A bằng token B, ACK callback đúng scope. | Security/account. |
| WM-42 | Admin thu hồi quyền A khi thiết bị offline. | Server từ chối khi sync, client giữ NEEDS_ACTION. | Backend/security. |
| WM-43 | WorkInfo SUCCEEDED nhưng 3 rows NEEDS_ACTION. | UI hiển thị còn 3 mục cần xử lý, không đánh dấu tất cả ACK. | UI/domain. |
| WM-44 | Worker setProgress nhưng bị retry/restart. | UI coi progress là diagnostic, không là durable ACK. | UI/integration. |
| WM-45 | Ảnh upload đã mã hóa lại khi retry với cùng key. | Hash/payload conflict được phát hiện; không mutate committed operation. | Data integrity. |
| WM-46 | User bật “chỉ qua Wi-Fi” rồi đổi preference. | Work constraints/update/reconciliation phản ánh policy. | UX/scheduling. |
| WM-47 | Worker chạy khi quota/storage thấp hoặc file bị OS xóa. | Batching, recovery, không lock/đọc lỗi vô hạn. | Performance/storage. |
| WM-48 | Release trên Android API/target được hỗ trợ. | WorkManager/foreground policies và telemetry đạt kỳ vọng trên thiết bị thật. | Release E2E. |

### 19.1. Ma trận nền tảng không phải benchmark một máy

Với các ca WM-18, WM-31–34, WM-38–40 và WM-48, nên thử thiết bị Android ở các dải API có thật trong sản phẩm, ví dụ:

- Android 10/11: behavior của scheduler, storage và battery constraints ở phiên bản cũ hơn.
- Android 12/13: background/FGS restrictions, expedited quota/notification policy theo API target.
- Android 14+: foreground service types và permission khi ứng dụng target phiên bản tương ứng.
- Android 15/16 trở lên nếu nằm trong thị trường dự án: các thay đổi quota, background starts và chính sách transfer cần đối chiếu tài liệu **phiên bản thực tế**.

Không tuyên bố mọi version Android có cùng cách start foreground service hoặc cùng hạn mức. Một worker chạy tốt trên emulator API 30 chưa chứng minh đã hoạt động với target SDK mới ở bản Release.

### 19.2. Số liệu cần thu khi test

```text
OS/device model, app build & targetSdk, WorkManager version
WorkRequest type, constraints and unique-work policy
WorkInfo state and runAttemptCount over time
Local commit at, first scheduled at, first run at, server ACK at
Network condition/Doze/charging/storage state
Rows PENDING/RETRY_WAIT/NEEDS_ACTION/ACKED before and after
Backend idempotency replay count and duplicate records count
Worker cancellation, lease expiration and DB reconciliation result
Median/P95 sync delay across representative cases
```

**Không lưu location raw hoặc nhận dạng nhân viên** trong telemetry chỉ để kiểm latency. Tách mã correlation ID phục vụ debug khỏi dữ liệu cá nhân; thực hiện retention theo chính sách.

### 19.3. Acceptance tests có thể chạy offline hoàn toàn ở tầng domain

Một fake server có thể mô phỏng:

```text
Scenario A:
  operation=OP-101, response=503, then 200
  expect: one accepted server receipt, two attempts, local ACK.

Scenario B:
  operation=OP-102, commit but response dropped, retry 200 replay
  expect: one server receipt, same idempotency key and payload.

Scenario C:
  operation=OP-103, response=422 with field errors
  expect: local NEEDS_ACTION, no retry storm.

Scenario D:
  operation belongs to A, current session=B
  expect: no HTTP request for A under B's credentials.
```

Sau khi pure domain tests qua, WorkManager integration tests kiểm **enqueue/constraints/stopping**, rồi device E2E kiểm giới hạn OS thật. Việc đạt Scenario B trong fake API là bằng chứng **idempotency logic**, không tự chứng minh worker luôn được chạy khi app bị force-stop.

## 20. Tình huống tích hợp: mạng trở lại, server commit, user đổi tài khoản

### 20.1. Dữ kiện giả định

Một ứng dụng giao hàng chạy trên Android 12–16 có tính năng lưu biên nhận `RCPT-101` và một ảnh `IMG-101`. Backend hỗ trợ endpoint nhận biên nhận với **idempotency key theo operation**, có thể trả kết quả đã commit khi client retry cùng key và payload.

- Tenant/account ban đầu: `WAREHOUSE-A`.
- Biên nhận: `RCPT-101`; Operation: `OP-101`; Attachment: `IMG-101`.
- File ảnh đã được lưu tại app-private durable path, hash `H-101` minh họa.
- Worker upload được enqueue bằng `OneTimeWorkRequest` có constraint `CONNECTED`, backoff và unique work theo tenant.
- UI cho thấy `SAVED_LOCALLY/PENDING/ACKED/NEEDS_ACTION` dựa trên DB.
- OS có thể trì hoãn theo pin/quota; **các giờ chạy trong bảng chỉ là diễn biến giả định của một lần thử**, không phải SLA.

### 20.2. Dòng thời gian cụ thể

| Thời điểm | Sự kiện | Hành vi đúng |
| --- | --- | --- |
| **08:30** | User A hoàn tất RCPT-101 khi có thể chưa online. | Room transaction ghi receipt+OP-101; file IMG-101 đã stage; UI “Đã lưu trên thiết bị”. |
| **08:31** | Network mất. | WorkManager chờ constraint; outbox giữ OP-101. |
| **08:32** | User khóa máy. | Không bắt buộc Activity sống; không cam kết worker chạy lúc nào. |
| **09:05** | Mạng hoạt động lại. | CONNECTED có thể thỏa; OS **chưa chắc** chạy ngay. |
| **09:12** | OS cho worker chạy, server trả 503. | Giữ OP-101, retry/backoff với payload/hash cũ. |
| **09:25** | Server nhận OP-101, commit receipt, nhưng client mất ACK. | Local trạng thái unknown/retry; không tạo OP mới. |
| **09:26** | User A logout, user B login. | Không dùng credential B để gửi OP-101; attempt A được giữ/blocked đúng policy. |
| **10:10** | User đăng nhập lại A. | Reconcile pending/unknown OP-101, kiểm auth và quyền A; enqueue lại khi được phép. |
| **10:20** | OS cho retry, client gửi OP-101 với hash H-101. | Backend trả lại kết quả đã commit, không tạo biên nhận mới. |
| **10:21** | Local DB lưu ACK đúng OP-101. | UI chuyển “Đã đồng bộ”; cleanup ảnh theo retention policy, không xóa tùy tiện. |

**Không có bước nào cần truy cập GPS mới trong worker.** Nếu receipt đã lưu vị trí lúc người dùng xác nhận, upload payload đó chỉ cần quyền đọc dữ liệu đã lưu, mạng và session hợp lệ. Nếu permission GPS bị thu hồi vào 09:25, **không cần xin ACCESS_BACKGROUND_LOCATION** để gửi một tọa độ lịch sử đã thu hợp lệ theo chính sách.

### 20.3. Sequence diagram end-to-end

```mermaid
sequenceDiagram
    participant U as Nhân viên
    participant A as Android UI
    participant DB as Room + Private Files
    participant WM as WorkManager
    participant API as Backend
    U->>A: Hoàn tất RCPT-101
    A->>DB: Transaction receipt + OP-101, IMG-101 staged
    DB-->>A: Local commit OK
    A-->>U: Đã lưu trên thiết bị
    A->>WM: enqueue unique CONNECTED work
    Note over WM,API: Offline / OS scheduling delay
    WM->>DB: Claim OP-101
    WM->>API: POST OP-101, payload H-101
    API-->>WM: HTTP 503
    WM->>DB: Retry state
    Note over WM,API: Một attempt sau theo OS/backoff
    WM->>API: POST OP-101, payload H-101
    API->>API: Commit receipt + idempotency ledger
    API--xWM: Mất ACK sau commit
    Note over U,WM: A logout, B login: không gửi A bằng B
    U->>A: Đăng nhập lại A
    A->>WM: Reconcile/reschedule OP-101
    WM->>API: Retry OP-101, same payload
    API-->>WM: Replayed committed result
    WM->>DB: ACK OP-101
    DB-->>A: Flow cập nhật trạng thái
    A-->>U: Đã đồng bộ
```

### 20.4. Vì sao các thiết kế khác sai?

| Phản mẫu | Điều xảy ra trong tình huống | Sửa như thế nào |
| --- | --- | --- |
| Gửi trực tiếp qua ViewModel, không lưu DB. | App bị kill hoặc người dùng rời màn hình, payload chưa gửi có thể mất. | Persist receipt/outbox trước, WorkManager upload sau. |
| Đưa toàn bộ ảnh 4 MB vào InputData. | Vượt kích thước Data, không có source bền. | File app-private, Data chỉ chứa key. |
| Mỗi retry tạo UUID mới. | Server có thể tạo nhiều biên nhận. | OP-101 ổn định và server idempotency. |
| Dùng WorkRequest.id làm receipt ID duy nhất. | Work mới không liên kết được operation cũ. | Operation ID độc lập scheduler. |
| Khi CONNECTED lập tức báo “Đã đồng bộ”. | Server còn lỗi 503/ACK mất. | Chỉ ACK trong DB sau response/đối soát. |
| Sau logout A lấy token B để gửi A. | Rò dữ liệu và vi phạm tenant access. | Scope check, blocked pending, resume khi A được phép. |
| WorkInfo SUCCEEDED = tất cả rows ACKED. | Một số lỗi có thể đã được phân loại NEEDS_ACTION. | DB state per operation. |
| Periodic work đúng 15 phút sẽ giải quyết mọi pending. | Có thể trễ, không đáp ứng user “gửi sau khi lưu”. | One-time event trigger + reconciliation, periodic chỉ safety net. |
| Worker tự đọc GPS mới khi retry. | Vị trí upload không còn là vị trí giao hàng. | Lưu capturedAt/accuracy/location lúc xác nhận. |
| Giữ 1000 operations trong một transaction HTTP. | Transaction DB kéo dài, dễ lock/crash. | Batch claim, network ngoài transaction, commit per item. |

### 20.5. Ma trận nghiệm thu của tình huống

| ID | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| ACC-01 | Local commit lúc 08:30 khi offline. | Có receipt và OP-101 bền, UI saved locally. |
| ACC-02 | Mạng mất 08:31 và màn hình khóa 08:32. | Không mất file/outbox, không hứa thời gian chạy. |
| ACC-03 | Network trở lại 09:05 nhưng worker chưa khởi chạy. | UI vẫn pending đúng. |
| ACC-04 | HTTP 503 lúc 09:12. | Retry/backoff cùng operation ID; không ACK giả. |
| ACC-05 | Backend commit lúc 09:25 nhưng ACK mất. | Local giữ unknown/retry, server chỉ có một bản ghi. |
| ACC-06 | A logout, B login lúc 09:26. | Không có request A dùng token B hoặc dữ liệu A hiện ở B. |
| ACC-07 | A login lại 10:10. | Reconciliation tìm pending OP-101 và kiểm quyền. |
| ACC-08 | Retry 10:20. | Same OP-101/payload H-101, backend replay receipt. |
| ACC-09 | ACK local 10:21. | Chỉ record đúng scope chuyển ACKED. |
| ACC-10 | WorkManager bị OS cancel giữa network. | Batch lease/DB và idempotency phục hồi an toàn. |
| ACC-11 | GPS permission bị thu hồi trước upload. | Upload dữ liệu cũ hợp lệ không đòi GPS nền. |
| ACC-12 | Mở UI/thoát app/reboot trong các bước khác nhau. | Pending state bền, không báo hoàn thành trước ACK. |

**Tiêu chí quan trọng nhất:** hệ thống đạt yêu cầu **không phải vì worker chạy lúc đúng một giờ nhất định**, mà vì **dữ liệu không mất, không rò tài khoản, không tạo giao dịch trùng và UI báo đúng trạng thái** khi OS cuối cùng cho thực thi.

## 21. Bài tập thực hành: chọn WorkManager và xây outbox có thể phục hồi

### 21.1. Đề bài độc lập

Thiết kế nền tảng **“Phiếu kiểm kê ngoại tuyến”** trên Android API 26+, target SDK theo dự án đang phát hành. Ứng dụng có các chức năng:

- Nhân viên chụp ảnh và xác nhận một phiếu trong lúc offline.
- App lưu phiếu và file ảnh trong app-private storage; backend có API nhận phiếu idempotent.
- Upload chỉ thực hiện khi có mạng. User muốn thấy **đã lưu** khác **đã đồng bộ**.
- Một số ảnh có dung lượng đến **4 MiB**; WorkManager input phải chỉ mang reference, không mang bytes ảnh.
- Có tác vụ **refresh danh mục vật tư** mà dữ liệu có thể cũ vài giờ, không đòi SLA theo phút.
- Có một màn hình **đếm ngược OTP 45 giây**.
- Có tùy chọn user **“chỉ upload ảnh khi Wi-Fi không bị tính phí”**.
- Server có thể trả 503, 429, 422 và có thể commit rồi mất response.
- User có thể logout A/login B khi A còn phiếu pending.
- Công việc upload có thể được OS dừng khi pin yếu hoặc reboot.

Đây là **bộ dữ kiện riêng cho bài tập**, không cộng dồn với RCPT-101 ở mục 20. Mọi số phút/giây trong đề là yêu cầu UI/domain giả định, không tự đặt thành cam kết scheduler Android.

### 21.2. Nhiệm vụ thiết kế

1. Lập bảng cho **OTP countdown, lưu phiếu local, upload ảnh, refresh danh mục**: việc nào dùng WorkManager, coroutine/UI, periodic work hoặc không cần tác vụ nền.
2. Viết một `OneTimeWorkRequest` để upload với `NetworkType.CONNECTED`; khi user bật “chỉ Wi-Fi”, chỉ rõ cách chuyển sang `NetworkType.UNMETERED` hoặc chính sách phù hợp.
3. Giải thích tại sao **không đưa 4 MiB ảnh vào WorkManager Data**.
4. Thiết kế Room entities `Receipt/Attachment/OutboxOperation` với tenant scope, operation ID, payload hash và states.
5. Tạo transaction lưu receipt+outbox; xử lý crash giữa transaction và enqueue.
6. So sánh `KEEP`, `REPLACE` và `APPEND_OR_REPLACE` cho upload per-tenant; chỉ ra **race giữa query empty và enqueue KEEP**.
7. Thiết kế `CoroutineWorker` chỉ gọi `ReceiptSyncUseCase`, trả success/retry/failure có điều kiện và tôn trọng cancellation.
8. Định nghĩa **server idempotency contract** khi lần gửi đầu commit thành công nhưng client timeout.
9. Lập bảng mapping HTTP 503, 429, 422, 401 và 403 sang retry/re-auth/needs-action với lý do.
10. Mô tả cách claim **10 operations mỗi batch**, giữ lease token, xử lý cancellation và partial success.
11. Thiết kế unique periodic refresh **6 giờ, flex 1 giờ**; chứng minh điều đó **không** có nghĩa callback chạy đúng mỗi 6 giờ.
12. Phân tích expedited work cho thao tác “Gửi ngay” của user; nếu quota hết thì fallback theo chính sách nào?
13. Khi user A logout/B login, diễn giải cách worker kiểm tenant/auth và xử lý callback cũ.
14. Liệt kê ít nhất **18 test cases**, bắt buộc có: server commit/drop response, WorkManager constraint false, process death, periodic delay, expedited out-of-quota, 422 validation, missing file và tenant isolation.
15. Thiết kế hai bảng UI: **trạng thái business** từ DB và **scheduler diagnostics** từ WorkInfo; xác định nguồn sự thật của nhãn “Đã đồng bộ”.
16. Viết một **ADR (Architecture Decision Record)** chọn WorkManager hay cơ chế khác cho từng loại công việc, nêu giả định, kết quả kỳ vọng, rủi ro và điều kiện phải xem xét lại khi nâng target SDK.

### 21.3. Dữ kiện fake API để giải thử

Tại một thời điểm, outbox của tenant A có bốn operations **độc lập**:

| Operation | Loại | API response của lần thử | Kết quả backend giả định |
| --- | --- | --- | --- |
| OP-A1 | Phiếu + ảnh nhỏ. | HTTP 200. | Server đã ACK biên nhận. |
| OP-A2 | Phiếu khác. | HTTP 503. | Không có xác nhận commit. |
| OP-A3 | Phiếu thiếu trường bắt buộc. | HTTP 422 với field errors. | Server từ chối hợp lệ. |
| OP-A4 | Phiếu khác. | HTTP response bị mất sau khi server commit. | Server đã lưu với idempotency key OP-A4. |

Hỏi: trạng thái local **sau lần thử đầu** của từng operation là gì? Nếu WorkManager bị dừng và chạy lại, những operation nào cần gửi/đối soát? Có được tạo một operation ID mới cho OP-A4 hay không?

### 21.4. Gợi ý tự đối chiếu

**Chọn scheduling:**

- OTP 45 giây: timer/UI state + thời điểm hết hạn do server xác thực; **không dùng WorkManager** để tick từng giây.
- Lưu phiếu: local DB transaction ngay khi user xác nhận; **không chờ WorkManager để báo đã lưu cục bộ**.
- Upload outbox: `OneTimeWorkRequest` có network constraint phù hợp + reconciliation.
- Refresh catalog: `PeriodicWorkRequest` hoặc các one-time triggers, theo semantics không chính xác về thời gian.

**Fake API sau lần thử đầu:**

| Operation | State local hợp lý | Lý do |
| --- | --- | --- |
| OP-A1 | `ACKED`. | Đã có HTTP success/correlation và ghi ACK vào DB. |
| OP-A2 | `RETRY_WAIT`. | Lỗi tạm thời, dùng lại payload/idempotency key. |
| OP-A3 | `NEEDS_ACTION`. | 422 không được sửa bằng retry vô hạn. |
| OP-A4 | `UNKNOWN/RETRY_WAIT`. | Server có thể đã commit; phải retry/lookup cùng key và cùng bytes. |

Khi worker chạy lại, **không gửi lại OP-A1 như một operation mới**; OP-A2 và OP-A4 có thể được retry/đối soát theo điều kiện; OP-A3 chờ sửa dữ liệu và tạo **ý định sửa** có operation/version mới theo hợp đồng. OP-A4 **không đổi operationId** vì đó là chìa khóa để server replay cùng kết quả đã commit.

**Bảo mật và phục hồi:**

- Bất cứ WorkRequest nào của A đều cần kiểm current authorized scope; nếu user B đang active và không có ủy quyền riêng cho A, **không gửi A bằng token B**.
- Một local commit có thể thành công nhưng enqueue chưa kịp xảy ra; reconciliation phải tìm lại pending records.
- Một WorkManager state `SUCCEEDED` không tự làm OP-A3 thành `ACKED`.
- Expedited work khi hết quota phải có **OutOfQuotaPolicy có chủ đích**; không hứa tức thời hoặc dùng để lách giới hạn background.
- Long-running upload chỉ được đưa foreground khi có lý do/cấu hình/policy/notification và target SDK phù hợp.

### 21.5. Câu hỏi tự kiểm tra

1. `OneTimeWorkRequest` có bảo đảm `doWork()` chỉ chạy đúng một lần không? Vì sao?
2. `NetworkType.CONNECTED` có bảo đảm gửi thành công tới backend không?
3. Vì sao `WorkInfo.State.SUCCEEDED` không tự chứng minh mọi phiếu đã ACK?
4. Khi app crash sau Room transaction nhưng trước `enqueueUniqueWork`, dùng cơ chế nào phát hiện dữ liệu còn pending?
5. Khi nào `ExistingWorkPolicy.KEEP` có thể bỏ qua một tín hiệu work mới?
6. Vì sao retry phải dùng **operation ID**, không phải WorkRequest UUID, làm idempotency key?
7. WorkManager có thể chạy đúng chu kỳ 15 phút không? Có cơ sở nào để hứa callback đúng 09:00:00?
8. Nếu user vừa bấm “Gửi ngay” nhưng expedited quota hết, ứng dụng phải xử lý thế nào?
9. Tại sao không dùng WorkManager để stream vị trí GPS hoặc đọc microphone liên tục?
10. Nếu HTTP request đã commit rồi worker bị cancel, có thể rollback side effect server bằng cancellation không?
11. Vì sao không để worker đọc ảnh qua một URI từ picker có quyền tạm rồi upload vài ngày sau?
12. Khi A logout và B login, những ràng buộc nào cần kiểm để không rò phiếu A sang B?

## 22. Checklist triển khai và tài liệu tham khảo

### 22.1. Checklist lựa chọn công việc

- [ ] Có yêu cầu **durable + deferrable** thật sự; không dùng WorkManager cho mọi coroutine.
- [ ] Không dùng WorkManager làm đồng hồ chính xác, OTP countdown hoặc bảo đảm wakeup theo giây.
- [ ] Không giả WorkManager được quyền chạy GPS/camera/microphone liên tục chỉ vì được enqueue.
- [ ] Đã phân biệt WorkManager với foreground service, alarm, push và chuyên biệt API Android.
- [ ] Nếu công việc là upload/download lâu, đã đánh giá system transfer APIs và long-running/FGS constraints hiện hành.
- [ ] Có SLA thực tế: data persisted, sync eventually when allowed, không tự hứa “đúng sau 30 giây”.

### 22.2. Checklist WorkRequest và scheduler

- [ ] Chọn `OneTimeWorkRequest` cho trigger upload một lần có retry; `PeriodicWorkRequest` cho công việc lặp có thể trì hoãn.
- [ ] Không thiết lập periodic interval thấp hơn minimum WorkManager; flex có ngữ nghĩa và được test.
- [ ] `Constraints` phù hợp user preference/chi phí/pin; không thêm charging/unmetered vô cớ khiến job kẹt.
- [ ] Không coi `CONNECTED` là endpoint API đã reachable.
- [ ] Có backoff chính xác theo loại lỗi và rate policy; không retry storm.
- [ ] Có unique work name/tags **theo scope** và policy KEEP/REPLACE/APPEND được lựa chọn có lý do.
- [ ] Đã test KEEP race/worker completion và cơ chế reconciliation.
- [ ] Không để unique work chain tăng vô hạn khi enqueue liên tục.
- [ ] Expedited chỉ dùng khi phù hợp; có fallback khi hết quota và kiểm restrictions theo target.
- [ ] Không dùng initialDelay làm exact deadline; mọi deadline nghiệp vụ được kiểm ở owner thích hợp.
- [ ] `Data` chỉ chứa khóa tham chiếu nhỏ, không chứa ảnh, JSON lớn, token hoặc dữ liệu cá nhân.
- [ ] Có migration/update strategy khi thay chính sách periodic/constraints ở bản app mới.

### 22.3. Checklist Worker implementation

- [ ] `CoroutineWorker.doWork()` gọi use case/repository theo app-scoped dependencies hợp lệ.
- [ ] Có `Application`/`WorkerFactory` hoặc DI phù hợp, test worker factory thật.
- [ ] Không giữ Activity/ViewModel/Compose state trong worker.
- [ ] Có cancellation/stop handling và không nuốt `CancellationException`.
- [ ] Không catch mọi lỗi rồi `Result.retry()` vô điều kiện.
- [ ] `Result.success/retry/failure` tương ứng outcome của job, nhưng trạng thái nghiệp vụ lưu riêng per record.
- [ ] File/source/payload được đọc lại từ durable storage; worker không giả URI picker tạm luôn còn hiệu lực.
- [ ] Có batch/lease/checkpoint, không giữ Room transaction qua network request dài.
- [ ] Không cần target worker chạy liên tục hàng giờ nếu có thể chia nhỏ có checkpoint.
- [ ] Đã kiểm manifest/service type/notification/quota nếu đưa long-running work lên foreground.
- [ ] Không lưu full payload trong WorkInfo.progress/output Data.

### 22.4. Checklist outbox, idempotency và backend

- [ ] Receipt + OutboxOperation cùng local transaction, có stable operationId.
- [ ] Nếu có attachment, file đã stage/promote bền trước DB commit; có orphan/missing-file recovery.
- [ ] App có reconciliation sau crash giữa local commit và enqueue.
- [ ] Outbox states phân biệt PENDING, IN_FLIGHT, RETRY_WAIT, ACKED, NEEDS_ACTION.
- [ ] Claim operations có transaction/lease token/expiry; nhiều workers không tranh cùng row thiếu kiểm soát.
- [ ] Retry chỉ gửi eligible rows, không gửi lại ACKED như operations mới.
- [ ] Server có idempotency key/payload fingerprint/tenant scope và xử lý commit-then-lost-ACK.
- [ ] Không mutate bytes/hash/receipt event timestamp của một operation đã gửi khi retry.
- [ ] Backend kiểm authentication/authorization/validation khi nhận mỗi operation.
- [ ] 401/403/409/412/422/429/5xx được phân loại theo contract, không retry chung một kiểu.
- [ ] Có recovery cho timeout outcome unknown, quota, battery, storage và file corruption.
- [ ] Có số lần retry/cách dừng/user action khi lỗi không tự sửa được.
- [ ] Logout/đổi account không làm worker gửi dữ liệu A bằng B hoặc lưu ACK nhầm scope.

### 22.5. Checklist UX, bảo mật và giám sát

- [ ] UI phân biệt **đã lưu cục bộ**, **đang chờ đồng bộ**, **đang gửi**, **đã ACK**, **cần xử lý**.
- [ ] WorkInfo được dùng để chẩn đoán/hiển thị scheduler, không thay nguồn sự thật biên nhận.
- [ ] Progress có semantics rõ khi retry/restart; không coi processedCount là số ACK bền.
- [ ] Có màn hình retry/chi tiết lỗi phù hợp khi 422, 403 hoặc file hỏng.
- [ ] Không yêu cầu thêm location/Photo Library permission chỉ để upload dữ liệu đã được lưu hợp lệ.
- [ ] Không log token, địa chỉ, tọa độ, raw attachment hoặc tenant PII trong work names/tags.
- [ ] Có telemetry pending age, retries, ACK latency, unique work queues và duplicate server replay.
- [ ] Có policy retention/cleanup file và operations, không xóa pending ngoài quy định.
- [ ] Notification foreground, nếu có, hiển thị có ý nghĩa và không tiết lộ thông tin nhạy cảm.
- [ ] Có hướng dẫn khi OS trì hoãn và người dùng muốn chủ động mở app để gửi lại.

### 22.6. Checklist kiểm thử/phát hành

- [ ] Unit tests cho retry disposition, account scope, idempotency payload và outbox state transitions.
- [ ] Room tests cho transaction, lease reclaim, partial success, unique IDs và migration.
- [ ] WorkManager integration tests cho constraints, unique policy, cancellation, worker factory và expedited fallback.
- [ ] Device tests cho Doze/App Standby, background, OS process death, force-stop, reboot và network changes.
- [ ] Có fake backend **commit rồi drop ACK**; server chỉ có một receipt khi retry cùng operation.
- [ ] Có test logout A/login B lúc worker đang chạy và khi response tới muộn.
- [ ] Có test file missing/quota, backend 401/403/422/429/503 và retry ceiling.
- [ ] Android target SDK, WorkManager version, manifest FGS type, notification policy và quota được kiểm đúng bản Release.
- [ ] Không hứa periodic/expedited chạy chính xác trên thiết bị mà OS không cam kết.
- [ ] Có matrix thiết bị và đo P50/P95 từ local commit đến server ACK theo điều kiện mạng/OS đại diện.

### 22.7. Tài liệu chính thức để đối chiếu theo phiên bản SDK

Quy tắc WorkManager, quota, foreground services và target SDK tiếp tục thay đổi. Trước khi phát hành, đối chiếu tài liệu đúng **phiên bản Android, target SDK và WorkManager library** của dự án:

- [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — Getting started with WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started)
- [Android Developers — Work requests and constraints](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work)
- [Android Developers — Scheduling unique work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work)
- [Android Developers — WorkManager long-running workers](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/long-running)
- [Android Developers — WorkManager testing](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing)
- [Android Developers — Background work overview](https://developer.android.com/develop/background-work/background-tasks)
- [Android Developers — Foreground service types](https://developer.android.com/develop/background-work/services/fgs/service-types)
- [Android Developers — JobScheduler](https://developer.android.com/reference/android/app/job/JobScheduler)
- [Android Developers — AlarmManager](https://developer.android.com/reference/android/app/AlarmManager)
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks)
- [Apple Developer — URLSession](https://developer.apple.com/documentation/foundation/urlsession)

**Ghi nhớ:** WorkManager là lựa chọn tốt cho **công việc Android cần ghi nhớ và có thể chờ**, như đồng bộ biên nhận/ảnh đã lưu hoặc refresh dữ liệu khi điều kiện phù hợp. Không dùng nó thay UI timer, exact alarm, GPS stream hay foreground service có ràng buộc riêng. **Một WorkRequest đã enqueue không phải server ACK; một Worker có thể chạy nhiều attempt; một lần retry có thể lặp side effect nếu không có idempotency.** Thiết kế bền phải có **Room/SQLite outbox, file bền, stable operation ID, auth/tenant checks tại lúc chạy, cancellation-safe batching, server idempotency và UI bám trạng thái nghiệp vụ**. Khi OS trì hoãn work, hệ thống vẫn phải **không mất dữ liệu, không gửi trùng và không báo đồng bộ thành công trước khi có ACK**.





