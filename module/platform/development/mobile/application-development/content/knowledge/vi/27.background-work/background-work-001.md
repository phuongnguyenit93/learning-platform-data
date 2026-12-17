# Phân biệt trì hoãn công việc, thực thi liên tục và tiếp tục tác vụ khi rời ứng dụng

## 1. Một tác vụ nền không phải lúc nào cũng có cùng mục đích

Ứng dụng giả định **FieldNotes** cho kỹ thuật viên ghi biên bản hiện trường, lưu ảnh, sử dụng dữ liệu ngoại tuyến và đồng bộ với máy chủ khi có mạng. Trong cùng một ngày, có thể phát sinh ba tình huống:

1. Kỹ thuật viên lưu biên bản khi mất mạng. **Đồng bộ có thể đợi** đến khi kết nối phù hợp, và phải tiếp tục sau khi ứng dụng không còn mở.
2. Kỹ thuật viên bấm **Bắt đầu ghi hành trình** và cần biết ứng dụng vẫn đang theo dõi. **Công việc diễn ra trong một phiên có chủ đích**, có trạng thái, chỉ báo và nút Dừng; nếu cần chạy nền, phải đáp ứng chính sách của OS.
3. Kỹ thuật viên bấm **Xuất báo cáo**, quá trình đã bắt đầu nhưng người dùng chuyển sang ứng dụng khác. **Cần hoàn tất phần việc đang làm nếu được OS cho phép**, thay vì tự tạo một lịch chạy định kỳ hoặc hứa duy trì CPU vô hạn.

Ba việc này đều có thể được gọi chung là **background work**, nhưng chúng khác nhau về thời điểm bắt đầu, quyền tồn tại khi màn hình biến mất, mức cấp thiết, thời lượng, độ bền và cách người dùng giám sát. Chọn nhầm công cụ có thể tạo tác vụ không bao giờ chạy, thất thoát dữ liệu, tiêu pin, yêu cầu quyền thừa hoặc vi phạm quy định của Android/iOS.

Bài thuộc chương **Tác vụ nền** trong học phần **MOBILE_APPLICATION_DEVELOPMENT**, nhằm hỗ trợ thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, tổ chức vòng đời, quyền truy cập, lưu trữ ngoại tuyến và thực thi nền; đồng thời làm rõ đánh đổi nếu dùng framework đa nền tảng.

### Kết quả học tập

Sau bài học, người học có thể:

1. Giải thích sự khác nhau giữa **trì hoãn để hệ điều hành lên lịch**, **chạy liên tục trong một phiên** và **gia hạn/tiếp tục công việc đã bắt đầu khi rời ứng dụng**.
2. Đặt câu hỏi về **mức khẩn cấp, deadline, quyền can thiệp của người dùng, thời lượng, tài nguyên, quyền hệ thống, yêu cầu mạng và khả năng chạy lại**.
3. Chọn đúng họ API trên Android: **coroutines theo lifecycle, WorkManager/JobScheduler, foreground service, user-initiated data transfer** hoặc API chuyên biệt.
4. Chọn đúng họ API trên iOS: **Task theo vòng đời, BGTaskScheduler, beginBackgroundTask/endBackgroundTask, background URLSession và BGContinuedProcessingTask** trên hệ điều hành hỗ trợ.
5. Không nhầm **Background Processing** với **Continuous Processing**, và không coi một worker hoặc service là bảo đảm chạy vô hạn.
6. Thiết kế **outbox, idempotency key, retry/backoff, checkpoint, transaction, cancellation, process recovery và quyền riêng tư**.
7. Tạo test deterministic cho trì hoãn, mất mạng, kill process, callback tới muộn, duplicate delivery, retry và user cancel.

**Giả định tài liệu:** ví dụ dùng dữ liệu tổng hợp và thời gian giả định; không có bộ PRACTICE_CONTEXT riêng được giao cho bài này. Mã Kotlin/Swift là minh họa có điều kiện triển khai, không khẳng định đã biên dịch/chạy trên thiết bị. API và chính sách cần được đối chiếu với phiên bản OS/SDK lúc phát hành.

## 2. Định nghĩa ba mô hình trước khi chọn API

| Mô hình | Câu hỏi trọng tâm | Người khởi phát | Khi nào chạy? | Khi app biến mất? | Ví dụ |
|---|---|---|---|---|---|
| **Trì hoãn (deferrable)** | Công việc có thể đợi đến lúc có điều kiện? | App, hệ thống, user | Theo quyết định scheduler; không cam kết phút/giây chính xác | Scheduler có thể chạy lại khi điều kiện cho phép | Đẩy outbox biên bản khi có mạng. |
| **Thực thi liên tục (ongoing)** | Người dùng cần một phiên đang hoạt động, có trạng thái và nút dừng? | Thường do user | Bắt đầu gần thao tác chủ động, chạy khi còn phiên và quyền | Phải dùng loại execution được OS cho phép | Ghi hành trình, phát nhạc, liên kết thiết bị. |
| **Tiếp tục khi rời ứng dụng (continuation)** | Một việc vừa bắt đầu có cần thời gian kết thúc sau khi user chuyển app? | Thường do user | Bắt đầu ở foreground, có thể tiếp diễn trong background | Phụ thuộc API, loại công việc và giới hạn OS | Hoàn tất ghi file, export video, upload ảnh. |

**Từ ngữ không đồng nghĩa hoàn toàn với class API.** WorkManager là scheduler phù hợp công việc bền vững có thể hoãn, nhưng có hỗ trợ worker chạy lâu qua foreground service theo giới hạn; iOS có BGProcessingTask dành cho **công việc được lên lịch**, trong khi BGContinuedProcessingTask dành cho **công việc user đã khởi phát ở foreground**. Tên cùng chứa “processing” không làm chúng có cùng ngữ nghĩa.

### 2.1. “Bất đồng bộ” không đồng nghĩa “bền vững khi chạy nền”

Gọi **launch { upload() }** trong viewModelScope hoặc **Task { ... }** trong SwiftUI giúp không khóa UI, nhưng **không bảo đảm tiến trình còn tồn tại** khi màn bị hủy, app bị suspend hoặc process bị kill. Coroutine/Task cần chủ sở hữu; scheduler và hệ thống mới có hợp đồng phục hồi phù hợp cho durable work.

### 2.2. “Không còn thấy màn hình” khác “process đã bị kill”

Một Activity không còn hiển thị, một Scene iOS vào background, process bị tạm dừng, app bị người dùng force quit và thiết bị reboot là các tình trạng **khác nhau**. Một giải pháp có thể hoạt động khi người dùng bấm Home nhưng không được tự khôi phục sau force quit. Luôn xác định trạng thái nào phải được hỗ trợ thay vì tuyên bố chung “chạy dù ứng dụng đã tắt”.

### 2.3. Trì hoãn không phải đợi bằng sleep trong process

~~~text
// Sai khi cần tính bền vững:
delay(30 * 60 * 1000)
uploadPendingReports()
~~~

Đoạn giả mã chỉ hẹn thời gian trong **một coroutine của process hiện tại**. Nếu app bị hệ thống ngừng, timer đó không phải cam kết sẽ thức dậy sau 30 phút. Công việc cần được lưu trạng thái và **đăng ký với scheduler** được hỗ trợ, đồng thời cho phép chạy muộn.

## 3. Ba trục quyết định quan trọng hơn từ khóa “background”

### 3.1. Độ khẩn cấp

- **Có thể đợi:** đồng bộ nháp, cache tin tức, làm sạch dữ liệu cũ.
- **Cần sớm nhưng chấp nhận hệ thống trì hoãn:** thay đổi quan trọng, gửi trạng thái nhỏ sau hành động.
- **Cần ngay, user thấy tiến trình:** xuất video lớn, tải tệp người dùng chọn, ghi hành trình.
- **Bắt buộc deadline cứng từng giây:** scheduler nền thông thường **không thích hợp**; cần thiết kế lại yêu cầu, hợp đồng server hoặc cơ chế chuyên biệt đúng chính sách.

### 3.2. Độ bền

| Mức | Kỳ vọng | Lựa chọn thường hợp lý |
|---|---|---|
| **Ephemeral** | Hủy khi user rời màn được phép | Coroutine/Task theo lifecycle. |
| **Persisted intent** | Lưu yêu cầu để chạy lại khi có điều kiện | Outbox + WorkManager/BGTaskScheduler theo khả năng. |
| **User-visible ongoing** | Duy trì phiên còn ý nghĩa, user có thể dừng | Foreground service hoặc cơ chế OS phù hợp. |
| **Hệ thống quản lý transfer** | Network vẫn có thể tiến hành ngoài process app | iOS background URLSession; Android JobScheduler UIDT khi phù hợp. |
| **Short continuation** | Chỉ cần thêm ít thời gian để hoàn tất việc đang làm | UIKit background task hoặc cơ chế ngắn phù hợp, không thay scheduler. |

### 3.3. Ai có quyền dừng?

Một upload tự động có thể chờ/retry mà không cần màn hình. Một hành trình đang thu vị trí **phải có lệnh Dừng**, chỉ báo thích hợp và điều kiện permission. Một export dài khởi phát bởi user cần **progress/cancel** hoặc cách kiểm lại kết quả. Nếu app không biết khi nào được dừng, kiến trúc đang thiếu **business lifecycle**.

## 4. Cây quyết định theo mục tiêu

~~~mermaid
flowchart TD
    A["Một công việc cần thực hiện"] --> B{"User rời màn thì có thể hủy?"}
    B -- "Có" --> C["Async Task/coroutine gắn lifecycle"]
    B -- "Không" --> D{"Có thể hoãn, chạy lại được?"}
    D -- "Có" --> E["Persistent queue + OS scheduler"]
    D -- "Không" --> F{"Là chuyển tệp lớn do user khởi phát?"}
    F -- "Có" --> G["Android UIDT / iOS background URLSession"]
    F -- "Không" --> H{"User cần phiên chạy liên tục và thấy trạng thái?"}
    H -- "Có" --> I["FGS/API chuyên biệt/continuous processing theo OS"]
    H -- "Không" --> J{"Chỉ cần hoàn thành phần ngắn đã bắt đầu?"}
    J -- "Có" --> K["Graceful continuation có giới hạn"]
    J -- "Không" --> L["Xem lại deadline, chia nhỏ và lưu checkpoint"]
    E --> M["Idempotency, cancellation, retry, trạng thái bền vững"]
    G --> M
    I --> M
    K --> M
~~~

### 4.1. Ngay cả việc “không được hoãn” vẫn có thể bị OS ngắt

Foreground service, BGContinuedProcessingTask hay background URLSession đều chịu giới hạn, tình trạng pin/tài nguyên và policy hệ thống. **Không có cơ chế nào chứng minh CPU/app sẽ chạy 24/7 trong mọi trường hợp**. Lời hứa với user phải có cơ chế retry, kiểm trạng thái và báo cáo chưa hoàn tất.

### 4.2. Đừng nhầm lịch chạy với thời điểm hoàn thành

**earliestBeginDate** của iOS là thời điểm sớm nhất có thể xem xét chạy, không phải hẹn giờ chính xác. **initialDelay** của WorkManager là trì hoãn trước khi đủ điều kiện, không phải SLA “chạy đúng 09:05”. Khi deadline thật sự quan trọng, cần thiết kế hợp đồng khác và kiểm thông báo trạng thái ở cả server/client.

## 5. Bản đồ nghiệp vụ FieldNotes: một mục đích, một chiến lược

| Công việc | Mục tiêu | Chiến lược khởi đầu |
|---|---|---|
| Tự lưu draft vào Room/Core Data/SQLite khi user nhập | Bảo toàn bản nháp ngay, không đợi mạng | Ghi local theo transaction, gọi async foreground, không dùng background scheduler để trì hoãn việc lưu quan trọng. |
| Gửi các biên bản chưa sync khi có mạng | Eventual consistency; chấp nhận chạy muộn | **Android WorkManager**; **iOS BGTaskScheduler hoặc trigger khi foreground**, kèm local outbox. |
| Làm mới cache danh mục không khẩn | Tải khi tài nguyên phù hợp | Android constrained periodic/one-time work; iOS BGAppRefreshTask hoặc refresh khi user mở app. |
| Nén một ảnh nhỏ khi user chọn | Có thể kết thúc ngay lúc user còn dùng | Coroutine/Task async foreground, cancel/retry khi cần. |
| Hoàn tất ghi file sau khi user bấm Home | Cần ít thời gian đóng transaction/file | iOS beginBackgroundTask với expiration; Android persist/checkpoint hoặc cơ chế thích hợp. |
| Xuất bộ dữ liệu lớn do user bấm Xuất | Có progress và cancel, có thể kéo dài | Android cơ chế user-initiated/FGS hợp lệ; iOS 26+ BGContinuedProcessingTask nếu đủ điều kiện, hoặc export từng đoạn có checkpoint. |
| Tải tệp lên server dài, do user bấm | Transfer cần sống qua app suspension | iOS background URLSession; Android UIDT khi điều kiện phù hợp. |
| Ghi hành trình trong lúc người dùng chủ động bật | Phiên liên tục truy cập vị trí | Background location/foreground service và quyền đúng OS; không dùng periodic WorkManager để lấy fix mỗi 5 giây. |
| Chạy đồng bộ hàng giờ chính xác đúng phút | Yêu cầu thời gian cứng thường không tương thích scheduler | Điều chỉnh yêu cầu; tránh quảng cáo scheduler là đồng hồ chính xác. |

### 5.1. Giải bài toán bằng dữ liệu bền vững, không bằng “giữ app sống”

Khi user lưu biên bản, **ghi local trước**, đặt trạng thái **PENDING_SYNC**. Một scheduler đọc outbox, thử gửi và cập nhật **ACKED** khi server xác nhận. Nếu scheduler chưa chạy, biên bản vẫn tồn tại và user thấy nó đang chờ; đây thường là trải nghiệm đúng hơn việc tìm mọi cách giữ process luôn hoạt động.

### 5.2. Công việc có thể thuộc nhiều giai đoạn

Một export có thể gồm: chuẩn bị dữ liệu trong foreground, ghi checkpoint, tiếp tục xử lý theo cơ chế OS, rồi upload bằng transfer chuyên biệt và cập nhật server. **Không phải mọi giai đoạn đều cần cùng một API**. Phân chia pipeline theo phần việc thực sự có thể tạm dừng và mức quyền tối thiểu.

## 6. Mô hình công việc bền vững dùng chung Android/iOS

~~~text
JobIntent:
    jobID: stable UUID
    ownerProfileID
    operationType
    payloadRef: local database/file reference
    createdAt
    status: PENDING | RUNNING | RETRY_WAIT | COMPLETED |
            FAILED_PERMANENT | CANCELLED
    attempts
    nextEligibleAt?
    checkpoint?
    idempotencyKey
    lastErrorCode?
    policyVersion
~~~

**Không đưa ảnh/tệp lớn vào payload scheduler**. Android WorkManager Data dành cho tham số nhỏ; iOS BGTask request cũng không phải database chứa file. Worker nhận **jobID/fileRef**, mở dữ liệu từ local storage dưới quyền đúng user, xác thực nội dung và commit trạng thái.

### 6.1. Dòng trạng thái có thể quan sát

~~~mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Running: Scheduler admits work
    Running --> Completed: Local/server commit verified
    Running --> RetryWait: Transient failure
    RetryWait --> Running: Conditions satisfied
    Running --> FailedPermanent: Validation/auth irrecoverable
    Running --> Pending: OS interruption, recover/checkpoint
    Pending --> Cancelled: User/account policy
    RetryWait --> Cancelled: User/account policy
    Running --> Cancelled: Cooperative cancellation
    Completed --> [*]
    FailedPermanent --> [*]
    Cancelled --> [*]
~~~

### 6.2. “Đã xếp lịch” không bằng “đã hoàn tất”

Sau khi WorkManager enqueue hoặc BGTaskScheduler submit thành công, UI chỉ được nói **“Đã xếp lịch/đang chờ điều kiện”**. Phải có server ACK hoặc commit local để chuyển **COMPLETED**. Nếu upload đã gửi byte nhưng response mất, có thể phải retry; không đánh dấu thành công chỉ bằng việc bắt đầu HTTP request.

### 6.3. Một task có thể được chạy lại nhiều lần

OS có thể dừng và chạy lại công việc sau network loss, pin thấp, quota hay process death. Handler phải **idempotent** và **có checkpoint** nếu việc dài; nếu không, một sự kiện “Gửi biên bản” được thực hiện hai lần có thể tạo hai bản ghi server.

## 7. So sánh vòng đời: rời màn, rời ứng dụng và bị hủy process

| Biến cố | Coroutine/Swift Task UI | Durable scheduler | Phiên ongoing hoặc transfer |
|---|---|---|---|
| Rời màn nhưng app vẫn foreground | Có thể bị cancel bởi owner | Job không phụ thuộc màn | Tiếp tục nếu owner nghiệp vụ được thiết kế giữ phiên. |
| Bấm Home/app background | Không có đảm bảo tiếp tục | OS có thể chạy theo điều kiện | Chỉ tiếp tục nếu API/quyền cho phép. |
| Hệ điều hành suspend app iOS | Task thông thường không được giả định chạy tiếp | BGTaskScheduler có thể launch theo policy | Background URLSession có thể chuyển dữ liệu ở process hệ thống; UI task không. |
| Process bị hệ thống kill | In-memory state mất | Persistent request/cursor có thể phục hồi theo contract | Phải dựa vào service/system transfer/checkpoint; không luôn phục hồi mọi phiên. |
| User force quit trên iOS | Không tự chạy lại vô điều kiện | Background relaunch bị giới hạn | Background URLSession không tự relaunch/transfer như trường hợp system kill. |
| Thiết bị reboot | Mọi state RAM mất | Tùy scheduler, hệ thống và cấu hình persist | Cần recovery từ storage nếu được phép. |
| Mất permission/logout | Nên dừng và không xử lý dữ liệu trái quyền | Job cần revalidate owner/permission | Ongoing task phải tuân thủ stop/security. |

### 7.1. Một notification không chứng minh task sống

Notification cho biết hoạt động người dùng có thể quan sát; phải kiểm trạng thái job thực và cleanup khi kết thúc. Một spinner còn hiện sau khi app khởi động lại cũng không chứng minh worker đang chạy.

### 7.2. “Ở foreground” trên Android có nhiều nghĩa

**Activity hiển thị**, **foreground service** và **process importance** là các khái niệm khác nhau. Một foreground service có thể tiếp tục khi Activity ẩn nhưng bị hạn chế về loại, thông báo, thời lượng, quyền và thời điểm khởi chạy. Không dùng FGS làm đường vòng cho mọi background task.

## 8. Android: bản đồ các lựa chọn nền tảng

| Android API | Tính chất | Phù hợp | Không nên dùng để |
|---|---|---|---|
| **Coroutine gắn Activity/Fragment/ViewModel** | Bất đồng bộ theo lifecycle | Tính toán màn hình, tải nội dung chỉ cần khi còn UI | Đảm bảo upload tiếp tục sau process kill. |
| **WorkManager OneTimeWorkRequest** | Bền vững, có constraints, retry và backoff | Đồng bộ outbox, upload nhỏ không khẩn, cleanup | Hẹn đúng giây hoặc chạy vô hạn. |
| **WorkManager PeriodicWorkRequest** | Lặp không chính xác theo chu kỳ tối thiểu | Refresh định kỳ chấp nhận trễ | Polling 5 giây/lần. |
| **Expedited WorkManager** | Cố gắng được chạy sớm dưới quota | Việc ngắn, quan trọng, không cần user-visible session dài | Bỏ mọi giới hạn battery/job quota. |
| **JobScheduler** | Scheduler cấp OS, có các chế độ chuyên biệt | Khi cần job feature WorkManager chưa bọc | Thực thi trực tiếp mọi callback UI. |
| **User-initiated data transfer (UIDT)** | Transfer dài do user chủ động bắt đầu, cần notification | Tải/đẩy file có thể kéo dài và user theo dõi | Đồng bộ tự động không do user khởi phát. |
| **Foreground service (FGS)** | Phiên hoạt động có notification và service type | Audio, vị trí, thiết bị kết nối, công việc tức thời có use case đúng | Giữ app sống 24/7 vô điều kiện. |
| **API chuyên dụng** | OS tối ưu use case | DownloadManager, CompanionDeviceManager, Geofence, Media3 ... | Lạm dụng generic background service khi có giải pháp tốt hơn. |

### 8.1. WorkManager thường là điểm bắt đầu cho deferrable

WorkManager cung cấp lưu trữ WorkRequests, constraints, retries, unique work và quan sát WorkInfo. Thực tế chạy có thể được hệ điều hành quản lý bằng JobScheduler; **không đảm bảo thời gian hoàn tất cụ thể** và không thay quyền dùng tài nguyên nhạy cảm như location/camera. Các worker chạy lâu có thể phải dùng foreground service theo quy tắc và quota của OS.

### 8.2. Thực thi liên tục là một hợp đồng với người dùng

Nếu user bấm **Bắt đầu ghi âm**, app cần giữ session, hiển thị trạng thái/notification, xử lý mic permission, có nút Dừng và lưu dữ liệu an toàn. Đừng cấu hình PeriodicWorkRequest để cứ mỗi 15 phút mới tiếp tục một phiên đang cần thu âm; đó là hai loại tác vụ khác nhau.

## 9. Android WorkManager: một tác vụ có thể hoãn và chạy lại

Flow ví dụ: khi user lưu biên bản, tầng data ghi **outbox row** trước. Một OneTimeWorkRequest được enqueue cho jobID. Khi mạng phù hợp, worker đọc outbox, gửi dữ liệu với idempotency key và cập nhật trạng thái sau server ACK.

~~~mermaid
flowchart LR
    UI["User lưu biên bản"] --> DB[("Report + outbox: PENDING")]
    DB --> ENQ["Enqueue unique WorkRequest"]
    ENQ --> WM["WorkManager chờ constraints"]
    WM --> WORK["CoroutineWorker đọc jobID"]
    WORK --> SERVER["API upload idempotent"]
    SERVER --> ACK{"ACK xác thực?"}
    ACK -- "Có" --> COMMIT[("Mark ACKED")]
    ACK -- "Tạm lỗi" --> RETRY["Result.retry + backoff"]
    ACK -- "Lỗi vĩnh viễn" --> FAIL[("FAILED_PERMANENT")]
    RETRY --> WM
    COMMIT --> OBS["DB observer cập nhật UI"]
~~~

### 9.1. Worker không nhận snapshot dữ liệu lớn

~~~kotlin
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

fun scheduleReportSync(
    workManager: WorkManager,
    reportID: String
) {
    val constraints = Constraints.Builder()
        .setRequiredNetworkType(NetworkType.CONNECTED)
        .build()

    val work = OneTimeWorkRequestBuilder<ReportSyncWorker>()
        .setConstraints(constraints)
        .setInputData(workDataOf("report_id" to reportID))
        .setBackoffCriteria(
            androidx.work.BackoffPolicy.EXPONENTIAL,
            30L,
            TimeUnit.SECONDS
        )
        .addTag("report-sync")
        .build()

    workManager.enqueueUniqueWork(
        "report-sync-$reportID",
        ExistingWorkPolicy.KEEP,
        work
    )
}
~~~

**Ý nghĩa:** WorkManager được phép chạy khi OS thấy phù hợp và có mạng; KEEP tránh tạo đồng thời nhiều work chain cùng tên nếu work trước còn pending/running. Nếu work trước đã ở trạng thái kết thúc nhưng DB vẫn chưa ACKED, quy trình reconciliation/enqueue cần được định nghĩa; **KEEP không tự bảo đảm một outbox item cuối cùng sẽ đến server**.

### 9.2. Ngưỡng backoff không phải thời gian chạy thực tế

30 giây trong setBackoffCriteria là **cơ sở chính sách retry**, không cam kết job sẽ chạy lại chính xác ở giây thứ 30. OS có thể hoãn vì quota, Doze, constraints hoặc lịch vận hành. UI dùng **Đang chờ đồng bộ**, không hiển thị đồng hồ đếm ngược như cam kết.

### 9.3. Đừng dùng unique name chỉ có ngày cho mọi báo cáo

Nếu đặt tên work chỉ theo ngày và dùng KEEP cho từng biên bản, yêu cầu mới có thể bị giữ ngoài queue khi công việc đầu tiên đang chạy. Chọn **một worker quét toàn bộ outbox** hoặc **một unique key mỗi reportID**, với semantics phù hợp; không mặc định một cách tối ưu cho mọi workload.

## 10. Kotlin CoroutineWorker: phân biệt success, retry và failure

Tầng đồng bộ phải cung cấp một repository có API idempotent. Snippet dưới minh họa worker; app thực cần cấu hình dependency injection hoặc WorkerFactory để tạo đúng repository, không tự khởi tạo database/network client cho từng dòng trong UI.

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import java.io.IOException

sealed interface UploadOutcome {
    data object Acked : UploadOutcome
    data object RetryableFailure : UploadOutcome
    data object PermanentFailure : UploadOutcome
}

interface ReportSyncRepository {
    // Phải idempotent theo reportID và server idempotency key.
    suspend fun syncPendingReport(reportID: String): UploadOutcome
}

// WorkerFactory/DI sẽ thay việc tạo worker trực tiếp trong production.
class ReportSyncWorker(
    context: Context,
    params: WorkerParameters,
    private val repository: ReportSyncRepository
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val id = inputData.getString("report_id")
            ?: return Result.failure()

        return try {
            currentCoroutineContext().ensureActive()
            when (repository.syncPendingReport(id)) {
                UploadOutcome.Acked -> Result.success()
                UploadOutcome.RetryableFailure ->
                    if (runAttemptCount >= 5) {
                        Result.failure()
                    } else {
                        Result.retry()
                    }
                UploadOutcome.PermanentFailure -> Result.failure()
            }
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (_: IOException) {
            if (runAttemptCount >= 5) Result.failure()
            else Result.retry()
        }
    }
}
~~~

**Lưu ý khởi tạo:** constructor có repository là **một ví dụ dependency injection**, không phải constructor mặc định mà WorkManager có thể tự tạo khi chưa đăng ký custom WorkerFactory. Một bản chạy thật phải khai báo WorkerFactory/Hilt hỗ trợ injection hoặc chuyển repository vào lớp application được quản lý, rồi kiểm bằng WorkManager test. Không tắt quy tắc DI để copy snippet nguyên vẹn.

### 10.1. Không nuốt CancellationException

Khi WorkManager stop một CoroutineWorker hoặc người dùng cancel, **CancellationException phải được truyền tiếp** để coroutine giải phóng đúng. Một catch tổng quát bắt mọi Exception rồi trả Result.retry có thể bắt nhầm cancellation thành một lỗi mạng. Trong hàm sync, mỗi bước dài phải check cancellation và cleanup hợp lệ.

### 10.2. Thất bại vĩnh viễn không nên retry mãi

Lỗi input sai schema, biên bản bị xóa hoặc user mất quyền truy cập tài khoản không có lợi nếu gửi lại vô hạn. Repository phải phân loại **transient** (timeout/5xx/quota) với **permanent** (validation/permission/4xx không thể khắc phục), và ghi reason chi tiết đã giảm nhạy cảm cho UI. Với HTTP 429, tuân thủ chính sách backoff/Retry-After của server khi có contract phù hợp.

### 10.3. Đặt giới hạn retry ở cả IOException

Snippet áp cùng điều kiện **runAttemptCount >= 5** cho RetryableFailure và IOException, với mục đích minh họa retry budget hữu hạn. Đối với WorkManager, runAttemptCount là số lần worker đã được chạy lại trước attempt hiện tại, nên **ngưỡng này cho phép các attempt 0–5 trước khi trả failure**; không gọi đây là “đúng 5 tổng lần chạy”. Trong production cần ghi reason và chuyển sang FAILED_PERMANENT/NeedsUserAction có căn cứ khi hết budget, xét server Retry-After và quota OS; không đánh đồng việc hệ thống delay với số lần retry.

### 10.4. Result.success chỉ nói worker hoàn tất theo hợp đồng của mình

Chỉ trả Success khi repository đã **kiểm server ACK và commit local trạng thái đồng bộ**; đừng trả success chỉ vì HTTP request đã được gửi hoặc vì network API được gọi mà response chưa được xử lý. Nếu server đã nhận request nhưng client mất ACK, retry phải dùng **cùng idempotency key**.

## 11. Unique Work, ràng buộc và trạng thái quan sát

WorkManager có các nhóm API:

- **enqueueUniqueWork** cho work một lần, lựa chọn **KEEP/REPLACE/APPEND** theo yêu cầu nghiệp vụ.
- **enqueueUniquePeriodicWork** cho việc lặp, sử dụng **ExistingPeriodicWorkPolicy** phù hợp.
- **getWorkInfosForUniqueWorkLiveData/Flow** hoặc interface quan sát trong phiên bản thư viện cho UI thấy trạng thái WorkInfo.
- **cancelUniqueWork/cancelWorkById** cho yêu cầu hủy rõ.

### 11.1. Chọn ExistingWorkPolicy theo dữ liệu chứ không theo tiện ích

| Policy | Ý nghĩa khái quát | Rủi ro nếu dùng sai |
|---|---|---|
| **KEEP** | Giữ chuỗi việc chưa kết thúc | Work mới cho dữ liệu khác có thể không enqueue. |
| **REPLACE** | Hủy/thay work cũ bằng work mới | Có thể cắt ngang upload không hỗ trợ checkpoint. |
| **APPEND** | Gắn việc sau prerequisite hiện có | Chuỗi lỗi/cancel có thể làm việc sau không chạy. |
| **APPEND_OR_REPLACE** | Gắn khi phù hợp hoặc tạo chuỗi mới nếu nhánh trước kết thúc không thuận lợi | Cần hiểu dependency graph và quyết định dữ liệu nào vẫn pending. |

**Không áp một policy toàn ứng dụng.** Khi mỗi outbox report là một khóa duy nhất, KEEP cho cùng reportID có lý. Khi worker quét tất cả pending rows, một unique worker duy nhất có thể giảm việc enqueue ồ ạt, nhưng cần cơ chế quét lại nếu row mới xuất hiện trong lúc worker sắp kết thúc.

### 11.2. Constraints không phải trigger ngay khi có mạng

NetworkType.CONNECTED là điều kiện cho phép scheduler xét chạy; kết nối xuất hiện không đồng nghĩa job lập tức chạy hoặc API server đang sẵn. Trong worker vẫn phải xử lý DNS, TLS, timeout, server failure và user cancellation.

### 11.3. Quan sát WorkInfo không thay trạng thái nghiệp vụ

WorkInfo.SUCCEEDED là trạng thái lịch thực thi; **Report.status=ACKED** mới là trạng thái đồng bộ có ý nghĩa người dùng. Nếu một worker xử lý nhiều biên bản, work success không có nghĩa mọi report đã ACK nếu repository có partial success. UI đọc DB nghiệp vụ làm nguồn sự thật và dùng WorkInfo bổ sung tiến độ/scheduler diagnostics.

## 12. Android WorkManager Periodic: chu kỳ không phải cron chính xác

~~~kotlin
import androidx.work.Constraints
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import java.util.concurrent.TimeUnit

fun scheduleCatalogRefresh(workManager: WorkManager) {
    val constraints = Constraints.Builder()
        .setRequiredNetworkType(NetworkType.UNMETERED)
        .setRequiresCharging(true)
        .build()

    val request = PeriodicWorkRequestBuilder<CatalogRefreshWorker>(
        12, TimeUnit.HOURS
    )
        .setConstraints(constraints)
        .build()

    workManager.enqueueUniquePeriodicWork(
        "catalog-refresh",
        ExistingPeriodicWorkPolicy.KEEP,
        request
    )
}
~~~

**CatalogRefreshWorker** ở đây là worker khác do ứng dụng phải triển khai; snippet tập trung vào lịch/constraints. Android WorkManager có **chu kỳ lặp tối thiểu 15 phút** đối với PeriodicWorkRequest, nhưng **kể cả 15 phút cũng không cam kết chạy đúng mỗi 15 phút**: Doze, battery optimization, quota, connectivity, App Standby và điều kiện sạc có thể hoãn.

### 12.1. Có nên dùng 15 phút để theo dõi bước chân hoặc GPS?

Không dùng PeriodicWorkRequest để mô phỏng stream vị trí chính xác từng giây. Nếu cần nhận sự kiện cảm biến/định vị liên tục trong một phiên được phép, chọn API chuyên biệt và quyền phù hợp. Nếu chỉ cần đồng bộ cache ít khẩn, periodic là một phương án có thể xét.

### 12.2. Repeated work phải idempotent theo lần chạy

Worker định kỳ có thể chạy lại sau lỗi, hoặc nhiều lần qua nhiều ngày. Không được cộng vào tổng ngày mỗi lần refresh chỉ vì cùng snapshot dữ liệu được đọc lại. Bản ghi sync cần stable keys/version để hợp nhất theo nội dung.

## 13. Android Expedited Work: ưu tiên nhanh nhưng không phải miễn quota

Một OneTimeWorkRequest có thể dùng **setExpedited(OutOfQuotaPolicy.RUN_AS_NON_EXPEDITED_WORK_REQUEST)** khi việc cần được thực hiện sớm và đủ điều kiện. Khi hết expedited quota, ví dụ này cho phép chuyển thành work thông thường.

~~~kotlin
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.OutOfQuotaPolicy
import androidx.work.WorkManager

fun requestSoonSync(workManager: WorkManager) {
    val work = OneTimeWorkRequestBuilder<OutboxFlushWorker>()
        .setExpedited(
            OutOfQuotaPolicy.RUN_AS_NON_EXPEDITED_WORK_REQUEST
        )
        .build()
    workManager.enqueue(work)
}
~~~

**Không dùng expedited cho tất cả mọi việc**; quota, version behavior và background restrictions vẫn tồn tại. Nếu user nhấn tải tệp rất lớn và cần xem tiến độ dài, hãy đánh giá **User-Initiated Data Transfer** thay vì giả một worker expedited sẽ hoàn thành ngay. Mã mẫu chỉ minh họa API scheduling, không triển khai OutboxFlushWorker.

### 13.1. Khi không còn quota

Work có thể chạy như non-expedited với policy fallback vừa chọn; UI không thể ghi **Đang tải ngay** chỉ nhờ gọi enqueue. Với yêu cầu thật sự không được trì hoãn, cần đặt lại use case hoặc chọn cơ chế khác theo OS và chính sách.

### 13.2. Constraints và expedited cần được kiểm cùng nhau

Một việc gắn constraint Wi-Fi có thể chờ Wi-Fi dù được đánh dấu ưu tiên. Không có đặc quyền bỏ qua mạng, điều kiện user permission hoặc server connectivity.

## 14. Android: ongoing work với foreground service phải có lý do hợp lệ

Một **foreground service** thích hợp khi có tác vụ thực sự user-visible, cần tiếp tục một phiên ngay và không có API chuyên biệt tốt hơn. Android yêu cầu **notification**, **loại foreground service** tương ứng công việc và nhiều điều kiện về thời điểm start/quyền tùy phiên bản. Từ Android 12, **việc bắt đầu FGS khi app ở background bị hạn chế** trừ trường hợp ngoại lệ.

| Ví dụ nghiệp vụ | Loại/giải pháp cần đánh giá | Vì sao không dùng WorkManager periodic |
|---|---|---|
| Người dùng ghi hành trình liên tục | Location foreground service và quyền vị trí phù hợp | Periodic không phải stream location trực tiếp. |
| Ghi âm theo yêu cầu | Microphone service type và quyền phù hợp | Yêu cầu thu âm liên tục, không hẹn lúc OS rảnh. |
| Đang phát âm thanh | Media playback service/framework phù hợp | Cần phiên playback có user controls. |
| Kết nối BLE với cảm biến ngoại vi | ConnectedDevice/CompanionDeviceManager theo API | Phụ thuộc kết nối realtime, không phải đồng bộ một lần. |
| Xử lý file nhỏ, quan trọng, cần hoàn tất sớm | shortService nếu đáp ứng giới hạn thời gian và quy tắc | Không nhất thiết là job định kỳ. |
| Đồng bộ một outbox ngắn có thể chờ | WorkManager | Không nên lạm dụng FGS. |

### 14.1. Manifest FGS là cấu hình theo loại, không copy bừa

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission
        android:name="android.permission.FOREGROUND_SERVICE" />

    <!-- Tùy target/API khi thực sự dùng foreground service type location. -->
    <uses-permission
        android:name="android.permission.FOREGROUND_SERVICE_LOCATION" />
    <uses-permission
        android:name="android.permission.ACCESS_COARSE_LOCATION" />
    <uses-permission
        android:name="android.permission.ACCESS_FINE_LOCATION" />

    <application>
        <service
            android:name=".TrackingService"
            android:exported="false"
            android:foregroundServiceType="location" />
    </application>
</manifest>
~~~

**Ví dụ chỉ dành cho tác vụ location**; không thêm microphone/media/connectedDevice permissions nếu không dùng. Trên Android 14+ (và target SDK tương ứng), các loại FGS phải khai báo type và permission cấp tương ứng, kiểm runtime prerequisites trước start. Trong app thực cần notification channel, notification id, service implementation, user stop flow, kiểm background launch restrictions và review Play policy.

### 14.2. Gọi startForegroundService chưa có nghĩa service đã vào foreground

Sau khi start service hợp lệ, service phải gọi **startForeground** đúng thời hạn và cung cấp notification thích hợp; nếu không app có thể bị hệ thống xử lý lỗi. Lệnh bấm Dừng phải gọi **stopForeground/stopSelf**, giải phóng tài nguyên camera/mic/location và guard các callback đến muộn. Không chỉ ẩn notification rồi giữ service chạy.

### 14.3. Trạng thái user-facing

Notification nên thể hiện **tên tác vụ, tiến trình hoặc trạng thái cần biết, hành động Dừng/Hủy**, nhưng không lộ thông tin nhạy cảm không cần thiết (tọa độ chi tiết, nội dung ghi âm). Foreground service là đặc quyền tài nguyên có giám sát, không phải “daemon tự do”.

## 15. Android: thay đổi quan trọng ở Android 15–16 và bài toán job quota

**Android 15/API 35** áp các giới hạn thời lượng mới cho một số loại foreground service như **dataSync/mediaProcessing**, cùng hạn chế khởi chạy trong một số tình huống. **Android 16/API 36** áp job runtime quota cho một số job thực thi đồng thời với FGS; **long-running Worker dùng foreground service vẫn có thể bị ảnh hưởng job quota** vì WorkManager dùng JobScheduler bên dưới.

### 15.1. WorkManager setForeground không tạo quyền vô hạn

WorkManager có **setForeground** để triển khai long-running worker với notification, nhưng vẫn bị quy tắc FGS và JobScheduler. Nếu một việc kéo dài vượt thời lượng/limit, hệ thống có thể dừng; ứng dụng phải lưu checkpoint và retry/khôi phục phù hợp.

### 15.2. Khi tải file lớn do user khởi phát

Trên **Android 14/API 34 trở lên**, **JobScheduler user-initiated data transfer (UIDT)** được thiết kế cho transfer lớn do người dùng chủ động yêu cầu, có thông báo và khả năng chạy sớm theo điều kiện. Nó **không** thay scheduler cho auto sync; user initiation, điều kiện schedule và app permission phải đúng contract.

### 15.3. Đừng hứa mọi Android nhận cùng behavior

Khi thiết kế nhiều phiên bản, cần guard **API availability**, feature behavior và targetSDK. Nếu UIDT chưa hỗ trợ trên thiết bị, chọn fallback phù hợp với thời lượng/permission: WorkManager, FGS đúng use case hoặc giải pháp chia nhỏ, không gọi API mới không guard.

### 15.4. shortService không dành cho tác vụ dài

Android shortService chỉ dành cho công việc ngắn và chịu timeout nghiêm ngặt (thường cỡ **3 phút** theo tài liệu). Không dùng để transcode video nhiều giờ hoặc để tiếp tục đồng bộ vô hạn. Đánh dấu type không chứng minh tác vụ sẽ hoàn tất trước deadline.

## 16. iOS/iPadOS: các cơ chế nền có phạm vi khác nhau

| API/khả năng | Thời điểm khởi phát | Công việc phù hợp | Điều không bảo đảm |
|---|---|---|---|
| **Swift Task / async-await** | Khi app/màn đang hoạt động | Tính toán, tải dữ liệu phục vụ UI | Không tự sống qua suspend/termination. |
| **BGAppRefreshTask** | OS chọn thời điểm chạy | Refresh dữ liệu nhỏ, nhanh và có thể hoãn | Không hẹn chính xác từng phút. |
| **BGProcessingTask** | OS chọn lúc thích hợp, thường khi máy ít bận | Bảo trì, xử lý dữ liệu tương đối lâu, ML nhẹ theo điều kiện | Không chạy liên tục; có thể bị hết hạn/cắt. |
| **UIApplication.beginBackgroundTask** | Công việc đã bắt đầu, app chuẩn bị vào nền | Được thêm một khoảng thời gian ngắn hoàn thành lưu/cleanup | Không duy trì CPU tùy ý hoặc dùng thay scheduler. |
| **BGContinuedProcessingTask (iOS/iPadOS 26+)** | User khởi phát từ foreground | Xử lý dài với progress/cancel, có thể tiếp tục sau khi app vào background | Không thể tồn tại vô hạn, có thể queue/expire/cancel. |
| **URLSession background configuration** | Truyền tệp bằng HTTP(S) | Upload/download tệp hệ thống quản lý ngoài process | Không chuyển bất kỳ code CPU nào thành công việc bền vững. |
| **Background Modes chuyên biệt** | Theo chính sách tác vụ | Audio, location, Bluetooth, các sự kiện được OS cho phép | Không là quyền chung cho mọi tác vụ. |

**BGProcessingTask và BGContinuedProcessingTask không được đánh đồng.** Cái đầu thuộc **họ trì hoãn** và OS chọn thời điểm; cái sau thuộc **họ tiếp tục công việc user khởi phát từ foreground**, có Live Activity thể hiện tiến trình. Tại thời điểm viết (tháng 12/2026), API continued processing cần kiểm iOS/iPadOS 26+ và SDK tương ứng trước khi sử dụng.

### 16.1. App vào background thường bị suspend

iOS thường cho app một khoảng ngắn để xử lý chuyển trạng thái rồi suspend. Một Swift Task không tự giữ CPU tiếp tục chỉ vì không được cancel. Nếu thực sự cần tiếp diễn, chọn cơ chế đã được OS hỗ trợ, tôn trọng resource limits và đóng/cancel khi expiration.

### 16.2. “Đăng ký BGTask” chỉ là xin cơ hội chạy

BGTaskScheduler có thể từ chối submit vì cấu hình/điều kiện, có thể không launch ngay, hoặc task bị hết hạn. Một cửa sổ chạy **không** bằng cam kết sẽ thành công. Mọi đường phải xử lý failure, expiration và dữ liệu bền vững.

## 17. iOS BGTaskScheduler: cấu hình để hệ thống có thể gọi handler

Ứng dụng cần khai báo **BGTaskSchedulerPermittedIdentifiers** trong Info.plist, bật **Background Modes** tương ứng và đăng ký task identifier theo quy tắc khởi tạo app. Mẫu cấu hình cho một refresh:

~~~xml
<key>BGTaskSchedulerPermittedIdentifiers</key>
<array>
    <string>com.example.fieldnotes.catalog-refresh</string>
    <string>com.example.fieldnotes.maintenance</string>
</array>
~~~

**Các identifier chỉ là ví dụ**, trong production phải dùng bundle ID của ứng dụng và khớp tuyệt đối code/config. Đối với BGAppRefreshTask bật Background Modes **fetch**; đối với BGProcessingTask bật **processing**. BGTask launch handler nên đăng ký sớm khi khởi động và không phụ thuộc màn SwiftUI đã xuất hiện.

### 17.1. Submit request refresh

~~~swift
import BackgroundTasks
import Foundation

enum FieldNotesBackgroundIDs {
    static let refresh =
        "com.example.fieldnotes.catalog-refresh"
    static let maintenance =
        "com.example.fieldnotes.maintenance"
}

func scheduleCatalogRefresh() throws {
    let request = BGAppRefreshTaskRequest(
        identifier: FieldNotesBackgroundIDs.refresh
    )
    // Chỉ là thời điểm không chạy trước đó, KHÔNG phải giờ hẹn.
    request.earliestBeginDate = Date(
        timeIntervalSinceNow: 30 * 60
    )
    try BGTaskScheduler.shared.submit(request)
}
~~~

**Không chuyển earliestBeginDate thành UI hứa chạy đúng 30 phút**. Hệ điều hành có thể quyết định không chạy trong khoảng mong đợi, tùy usage/battery/background refresh và các giới hạn hệ thống. App nên refresh khi foreground như một đường bổ sung khi cần dữ liệu cập nhật.

### 17.2. Đăng ký và expiration handler

~~~swift
import BackgroundTasks
import Foundation

// Ví dụ operation đồng bộ; phần refresh thực cần repository riêng.
final class CatalogRefreshOperation: Operation, @unchecked Sendable {
    private(set) var succeeded = false

    override func main() {
        guard !isCancelled else { return }
        // Thay phần này bằng refresh idempotent của ứng dụng.
        // Cần kiểm cancellation khi xử lý nhiều trang/file.
        succeeded = true
    }
}

final class CatalogRefreshCoordinator {
    private let queue = OperationQueue()

    func registerAtLaunch() -> Bool {
        BGTaskScheduler.shared.register(
            forTaskWithIdentifier: FieldNotesBackgroundIDs.refresh,
            using: nil
        ) { [weak self] task in
            guard let task = task as? BGAppRefreshTask else {
                task.setTaskCompleted(success: false)
                return
            }
            guard let self else {
                task.setTaskCompleted(success: false)
                return
            }
            self.handle(task)
        }
    }

    private func handle(_ task: BGAppRefreshTask) {
        // Việc lặp lại được yêu cầu bằng một request mới.
        try? scheduleCatalogRefresh()

        let operation = CatalogRefreshOperation()
        task.expirationHandler = {
            operation.cancel()
        }
        operation.completionBlock = {
            task.setTaskCompleted(
                success: operation.succeeded && !operation.isCancelled
            )
        }
        queue.addOperation(operation)
    }
}
~~~

**Ranh giới của snippet:** CatalogRefreshOperation đặt succeeded=true là **stub minh họa đường callback**, **không phải mã tải dữ liệu thật**. Khi dùng thực, chỉ đặt succeeded sau khi repository refresh và commit thành công, và mọi đường cancel/expiration phải hoàn tất cleanup. Coordinator/queue phải sống đủ thời gian của handler; đoạn code đã báo setTaskCompleted(false) nếu weak self bị nil. Trong Swift 6 Strict Concurrency, cần đồng bộ trạng thái Operation và cập nhật actor/thread phù hợp. Cấu hình này phải được kiểm bằng XCTest/device, không copy nguyên làm tác vụ sản xuất.

### 17.3. Không được quên setTaskCompleted

Khi hệ thống giao BGTask, app phải gọi **setTaskCompleted(success:)** đúng một lần sau khi hoàn tất hoặc đã xử lý failure. Nếu không thông báo, OS không có kết quả đáng tin và có thể điều chỉnh cơ hội chạy sau này. Không gọi success=true khi mới tạo Task/Operation.

## 18. iOS BGAppRefreshTask và BGProcessingTask: khác quy mô, không khác quyền scheduler

**BGAppRefreshTask** dành cho refresh nội dung ngắn, chẳng hạn lấy thay đổi nhỏ khi hệ thống thấy cơ hội. **BGProcessingTask** dành cho công việc nặng hơn như bảo trì cơ sở dữ liệu, xử lý ảnh hoặc cập nhật tập dữ liệu lớn, có thể kéo dài hàng phút theo điều kiện. Cả hai là **công việc OS chọn lúc chạy**, không là API để bảo đảm hoàn tất thao tác foreground ngay khi user bấm nút.

~~~swift
import BackgroundTasks
import Foundation

func scheduleDeferredMaintenance() throws {
    let request = BGProcessingTaskRequest(
        identifier: FieldNotesBackgroundIDs.maintenance
    )
    request.requiresNetworkConnectivity = false
    request.requiresExternalPower = true
    request.earliestBeginDate = Date(
        timeIntervalSinceNow: 2 * 60 * 60
    )
    try BGTaskScheduler.shared.submit(request)
}
~~~

**Ý nghĩa:** yêu cầu maintenance có thể chạy khi thiết bị có nguồn ngoài và hệ thống thấy phù hợp, không chạy trước earliestBeginDate 2 giờ. Cần bật processing background mode và đăng ký launch handler riêng với BGProcessingTask, **expirationHandler**, xử lý cancel/checkpoint và **setTaskCompleted**. OS có thể trì hoãn hoặc cắt task; không dùng để hứa xuất biên bản xong ngay trong 2 giờ.

### 18.1. Điều kiện nguồn ngoài là quyết định UX

Nếu công việc phải hoàn tất trước khi user ra khỏi công trình, đặt **requiresExternalPower=true** có thể khiến nó không chạy suốt phiên làm việc. Chỉ dùng điều kiện này khi việc thực sự có thể đợi thiết bị cắm sạc.

### 18.2. BGTask không tự chạy định kỳ

Một launch handler được gọi **không có nghĩa** OS sẽ tự hẹn lần tiếp theo. Khi cần lặp, app phải **schedule request mới** theo contract, quản lý request trùng và chính sách dữ liệu. Không dùng nhiều request chỉ để đánh thức app liên tục trái mục đích tiết kiệm pin.

### 18.3. Bị hết hạn không phải “đã xong”

Khi expirationHandler được gọi, hủy công việc, lưu checkpoint hợp lệ nếu có, đóng resource và báo thất bại hoặc kết quả phù hợp. Không che lỗi bằng cách setTaskCompleted(success:true) để UI trông thành công.

## 19. iOS: beginBackgroundTask chỉ gia hạn ngắn việc đang làm

Đôi khi user bấm **Lưu** rồi ngay lập tức chuyển app, trong khi app đang hoàn tất **một thao tác ghi file ngắn và quan trọng**. UIKit cung cấp **beginBackgroundTask(withName:expirationHandler:)** để yêu cầu thêm một khoảng thời gian background execution. **Phải gọi endBackgroundTask** khi hoàn tất và xử lý expiration.

~~~swift
import UIKit

@MainActor
final class ShortSaveProtection {
    private var taskID: UIBackgroundTaskIdentifier = .invalid

    func begin() {
        guard taskID == .invalid else { return }
        taskID = UIApplication.shared.beginBackgroundTask(
            withName: "Finish local report save"
        ) { [weak self] in
            Task { @MainActor [weak self] in
                self?.expire()
            }
        }
    }

    private func expire() {
        // Báo worker/coordinator dừng nhanh và lưu dữ liệu đang an toàn.
        end()
    }

    func end() {
        guard taskID != .invalid else { return }
        let oldID = taskID
        taskID = .invalid
        UIApplication.shared.endBackgroundTask(oldID)
    }
}
~~~

**Đây là wrapper vòng đời token**, không tự thực hiện việc lưu. Trong production, bắt đầu token **trước đoạn quan trọng**, hủy/rollback theo contract khi expire, và gọi **end() từ mọi đường success/failure/cancel**. Token có thể là .invalid nếu không được cấp thời gian; đoạn này không tạo quyền chạy lâu. Tài liệu Apple nhấn mạnh thời gian gia hạn ngắn và OS có thể suspend app sau đó.

### 19.1. Không nhầm với BGTaskScheduler

**beginBackgroundTask** dành cho **kéo dài việc đang chạy khi app chuyển nền**, không đăng ký công việc mới để OS tự khởi động sau nhiều giờ. **BGAppRefreshTask/BGProcessingTask** ngược lại là **yêu cầu scheduler khởi chạy** theo điều kiện, không dùng để bảo đảm save đang chờ được chạy ngay.

### 19.2. Dữ liệu quan trọng vẫn phải được commit sớm

Một nháp chỉ nằm trong RAM đến khi iOS cấp background time là thiết kế mong manh. Lưu dữ liệu cục bộ **trước khi phản hồi “Đã lưu”**, còn phần upload có thể defer; dùng beginBackgroundTask để hỗ trợ **đóng/hoàn tất một đoạn ngắn**, không thay transaction.

### 19.3. End đúng một lần

Gọi end nhiều lần với cùng token, quên end hoặc tạo task chồng lên nhau có thể gây lỗi/runtime issues. Một coordinator cần quản lý token và báo lifecycle rõ; test đường **success, failure, expiration và user cancel**.

## 20. iOS/iPadOS 26+: BGContinuedProcessingTask cho việc user đã khởi phát

Từ **iOS/iPadOS 26**, Apple cung cấp **BGContinuedProcessingTask** để xử lý việc dài do **người dùng chủ động bắt đầu khi app foreground** và có thể tiếp tục khi user đưa app vào background. Ví dụ: export video, tạo nhiều thumbnail, xử lý hình ảnh hoặc xuất bộ tài liệu có tiến độ rõ.

Điểm khác biệt quyết định:

- **Không phải tác vụ chạy định kỳ:** không có chuyện hệ thống tự khởi phát export bất kỳ khi nào thích.
- **Khởi đầu từ hành động người dùng**: bấm Xuất/Chuyển đổi và có use case cụ thể.
- **Có progress, title/subtitle và Live Activity** để người dùng theo dõi/hủy.
- **Có thể bị queue khi thiếu tài nguyên hoặc kết thúc sớm**; expiration phải được xử lý.
- **API availability chỉ từ iOS/iPadOS 26**; trên OS cũ phải có phương án khác và guard compile/runtime.

### 20.1. Submit một request có danh tính theo job

~~~swift
import BackgroundTasks
import Foundation

@available(iOS 26.0, *)
func submitUserExport(jobID: String) throws {
    let identifier = "com.example.fieldnotes.export." + jobID
    let request = BGContinuedProcessingTaskRequest(
        identifier: identifier,
        title: "Xuất báo cáo",
        subtitle: "Đang chuẩn bị xuất..."
    )
    // Nếu tài nguyên không cho phép bắt đầu ngay, có thể queue.
    request.strategy = .queue
    try BGTaskScheduler.shared.submit(request)
}
~~~

**Lưu ý:** ký hiệu là ví dụ cho một request; mỗi task cần identifier và registration/launch handler phù hợp với cấu hình ứng dụng và phiên bản SDK. Trên thiết bị iOS thấp hơn 26, **không gọi API này**. Hàm submit thành công chỉ xác nhận yêu cầu đã nộp, **không xác nhận job đã chạy hoặc export xong**.

### 20.2. Launch handler quản lý progress/expiration

~~~text
Register BGContinuedProcessingTask launch handler khi app khởi tạo.
Khi hệ thống giao task:
  - khôi phục jobID/payloadRef từ local repository;
  - thiết lập task.expirationHandler -> cancel/checkpoint;
  - cập nhật task.progress.totalUnitCount / completedUnitCount;
  - cập nhật title/subtitle có ý nghĩa;
  - xử lý worker interruption và user cancellation;
  - chỉ setTaskCompleted(success: true) sau khi file/DB commit.
Khi app/OS không đủ điều kiện:
  - báo lỗi hoặc queued state theo strategy;
  - không mất job intent đã lưu;
  - không giả một request là một promise chạy vô hạn.
~~~

Không dùng sleep loop để giả progress; progress phải theo **đơn vị công việc thực đã hoàn thành** (ví dụ số tệp xuất xong, bytes đã xử lý có thể xác minh). Một task thể hiện tiến độ không đổi lâu có thể bị OS ưu tiên kết thúc khi thiếu tài nguyên.

### 20.3. Dùng khi nào thay vì BGProcessingTask?

| Tình huống | Cơ chế |
|---|---|
| User bấm Xuất file lớn và muốn tiếp tục khi đổi app | **BGContinuedProcessingTask** nếu iOS/iPadOS 26+ và use case hợp lệ. |
| Tối nay hệ thống rảnh mới bảo trì DB | **BGProcessingTask**. |
| Mỗi khi OS thuận tiện, refresh dữ liệu nhỏ | **BGAppRefreshTask**. |
| Một file đang download khi app bị suspend | **Background URLSession**. |
| Chỉ còn vài ghi chép cần đóng trước suspend | **beginBackgroundTask** với thời gian ngắn. |

### 20.4. Force quit vẫn là ranh giới quan trọng

Apple nêu rằng các continuous background tasks bị hủy khi người dùng đóng app từ app switcher; không có quyền tiếp tục không giới hạn sau thao tác đó. Nếu dữ liệu xuất đã checkpoint, app có thể đưa lựa chọn **Tiếp tục** khi user mở lại, nhưng không tự nhận export đã thành công.

## 21. iOS: background URLSession cho chuyển tệp không phụ thuộc process UI

Nếu nhu cầu thực là **download/upload tệp HTTP(S)**, **URLSessionConfiguration.background(withIdentifier:)** cho phép hệ thống thực hiện transfer trong process riêng. Nó khác với một Swift Task tạo từ URLSession mặc định trong màn hình: background session có cơ chế re-associate sau khi app bị hệ thống terminate theo contract.

~~~swift
import Foundation

final class FileTransferCoordinator: NSObject,
    URLSessionDownloadDelegate, URLSessionTaskDelegate {

    private lazy var session: URLSession = {
        let config = URLSessionConfiguration.background(
            withIdentifier: "com.example.fieldnotes.background-transfer"
        )
        config.sessionSendsLaunchEvents = true
        config.isDiscretionary = true
        return URLSession(
            configuration: config,
            delegate: self,
            delegateQueue: nil
        )
    }()

    func beginDownload(from url: URL) {
        let task = session.downloadTask(with: url)
        task.resume()
        // Persist taskDescription / business jobID theo contract app.
    }

    func urlSession(
        _ session: URLSession,
        downloadTask: URLSessionDownloadTask,
        didFinishDownloadingTo location: URL
    ) {
        // Copy/move file từ URL tạm trước khi delegate return.
        // Validate file, lưu path bền vững và commit job state.
    }

    func urlSession(
        _ session: URLSession,
        task: URLSessionTask,
        didCompleteWithError error: Error?
    ) {
        // Ghi completed/failure theo business jobID; retry có policy.
    }
}
~~~

**Đây là cấu trúc delegate tối thiểu**, chưa chứa code lưu file, chứng thực server hay reconnect logic. Trong ứng dụng thật, khi iOS gọi **application(_:handleEventsForBackgroundURLSession:completionHandler:)**, app tạo lại session với **cùng identifier** và phối hợp callback **urlSessionDidFinishEvents(forBackgroundURLSession:)** để gọi completion handler đúng lúc. File download tạm chỉ có vòng đời phù hợp delegate; phải di chuyển tới nơi lưu bền trước khi callback kết thúc.

### 21.1. Transfer khác CPU-bound work

Background URLSession không biến một vòng lặp nén ảnh Swift thành tác vụ được OS cho chạy ngoài process. Nếu cần nén trước khi upload, nén ở một giai đoạn có cơ chế background hợp lệ hoặc làm trong foreground, lưu file trung gian, sau đó giao **upload file** cho background session.

### 21.2. Upload nền nên dùng file

Theo contract Apple, **background upload task phải dùng upload từ file** để có thể tiếp tục khi app process kết thúc; upload bằng Data hoặc stream thông thường không được hứa tiếp tục tương tự. Không giữ toàn bộ ảnh/video trong RAM để mong OS tự truyền sau khi app bị suspend.

### 21.3. User force quit khác system termination

Background URLSession có thể được iOS khôi phục khi **hệ thống** terminate app, nhưng **khi user force quit**, iOS không tự relaunch và có thể hủy background transfer. Test phân biệt hai tình huống; không viết quảng cáo “luôn tải xong sau khi đóng app”.

### 21.4. Không nên tạo một background session cho mỗi tệp

Apple khuyến nghị tái sử dụng một số ít session ổn định; nhiều session nhỏ có overhead và wake rate limit. Giữ **taskID → jobID** trong local DB, dùng cùng session identifier qua các lần khởi động và phục hồi các task đã chuyển giao.

## 22. iOS lifecycle: SwiftUI Scene và background task owner

Trong SwiftUI, **scenePhase** biểu diễn active/inactive/background, nhưng **onChange(scenePhase == .background)** không tạo thêm thời gian chạy hay bảo đảm được gọi khi process bị kill đột ngột. Dùng lifecycle signal để **checkpoint và điều phối** chứ không hẹn scheduler đúng giờ.

~~~swift
import SwiftUI

struct ReportEditorScreen: View {
    @Environment(\.scenePhase) private var scenePhase
    @State private var saveStatus = "Đã lưu nháp"

    var body: some View {
        Text(saveStatus)
            .onChange(of: scenePhase) { _, phase in
                if phase == .background {
                    // Chủ sở hữu riêng đã lưu nháp vào DB.
                    // Trigger một yêu cầu sync nếu business cần.
                    // Không thực hiện network call blocking trong body.
                }
            }
    }
}
~~~

**Ví dụ dùng chữ ký onChange của các SwiftUI SDK hỗ trợ dạng hai tham số**; với iOS deployment target thấp hơn, chọn overload tương thích. Không lưu toàn bộ draft chỉ bằng state variable của View rồi đợi callback scenePhase. Khi app vào nền, có thể chỉ còn một khoảng ngắn và OS có thể suspend trước khi upload hoàn tất.

### 22.1. Foreground vẫn nên là một đường refresh đáng tin

Vì BGTaskScheduler không hứa chạy tại giờ cố định, app nên kiểm local pending jobs **khi người dùng mở app**. Nếu có mạng và permission, trigger sync thích hợp; nếu không, hiển thị Pending. Việc refresh foreground không được tạo duplicate upload nếu background job cũng đang chạy; DB lock/lease/idempotency giải quyết concurrency.

### 22.2. Kết quả user-facing phải phản ánh store

Nếu user mở app sau vài giờ, nhìn thấy “Đã đồng bộ” chỉ khi local outbox **ACKED**. Nếu BGAppRefresh chưa được OS giao lượt chạy, UI hiển thị “Chưa đồng bộ” và đưa lựa chọn Sync now khi phù hợp; không suy luận trạng thái thành công từ thời điểm đã submit request.

## 23. So sánh Android/iOS theo ba nhóm, tránh ghép sai API

| Ý định | Android | iOS/iPadOS | Ghi chú |
|---|---|---|---|
| Công việc UI có thể hủy khi rời màn | viewModelScope/lifecycleScope | Swift Task/ObservableObject owner | Không bảo đảm sống qua process death. |
| Đồng bộ outbox không khẩn | WorkManager + DB outbox | BGAppRefreshTask/BGProcessingTask + DB outbox, refresh foreground | OS điều phối không chính xác thời điểm. |
| Bảo trì dữ liệu đợi nguồn/sạc | Constrained WorkManager | BGProcessingTask với requiresExternalPower | Không hẹn giờ chính xác. |
| User thấy phiên tracking đang diễn ra | FGS location/type đúng hoặc API chuyên biệt | Core Location background mode và quyền phù hợp | Permission riêng, chỉ báo/nút Stop, dữ liệu nhạy cảm. |
| Tiếp tục đoạn lưu cục bộ ngắn khi chuyển app | Lưu local/checkpoint ngay; tùy use case chọn đúng API | beginBackgroundTask/endBackgroundTask | Không biến thành daemon. |
| Chuyển file lớn do user bắt đầu | UIDT từ Android 14+ hoặc lựa chọn theo OS | Background URLSession transfer | File, job ID, progress và user cancellation. |
| Xử lý CPU dài đã bắt đầu ở foreground | FGS/service type/WorkManager long-running khi phù hợp | BGContinuedProcessingTask trên iOS/iPadOS 26+ | Có giới hạn, progress, cần OS availability guard. |
| Không hỗ trợ API mới | Adapter/feature fallback | Availability/legacy workflow | Không gọi symbol không tồn tại. |

### 23.1. Sự tương đương chỉ ở mục tiêu nghiệp vụ

**BGProcessingTask không phải WorkManager 1-1** về mọi trạng thái và trigger; **Android FGS không phải UIKit beginBackgroundTask**, và **BGContinuedProcessingTask không tương đương với một Swift Task sống mãi**. Một abstraction đa nền tảng tốt mô tả **deferrable/ongoing/continuation và business status**, còn adapter triển khai theo giới hạn từng OS.

### 23.2. Chọn API theo loại công việc chuyên biệt

Các API thuộc health, location, Bluetooth, media playback và push có ràng buộc nền riêng. WorkManager/BGTaskScheduler không tự cấp quyền đọc sensor, location hay BLE trong background. Nếu bài toán cần tài nguyên nhạy cảm, **đánh giá permission và entitlement trước**, rồi mới chọn execution strategy.

## 24. Outbox offline-first: lưu ý định trước khi lên lịch

Với FieldNotes, một biên bản cần được lưu bền vững trước khi hứa đã lưu, ngay cả khi thiết bị không có mạng. Phân biệt **local saved**, **scheduled**, **uploading**, **server acknowledged**:

~~~text
User taps Save
    |
    +-- transaction: insert/update Report + Outbox(PENDING)
    |       -> UI "Đã lưu trên thiết bị, chờ đồng bộ"
    |
    +-- schedule OS-appropriate work
            -> work may be deferred or fail to submit
            -> on app next launch, scan pending outbox
            -> worker obtains jobID, checks owner/permission
            -> send with stable idempotencyKey
            -> server confirms receipt
            -> local transaction set Outbox(ACKED)
            -> UI "Đã đồng bộ"
~~~

Nếu gọi scheduler thất bại ngay sau local commit, **không xóa báo cáo**. Để một row PENDING trong outbox và retry enqueue khi điều kiện/OS cho phép. Điều này tách **tính bền vững của dữ liệu** khỏi **thời điểm scheduler chạy**, rất quan trọng trên cả Android và iOS.

### 24.1. Schema SQLite tối thiểu

~~~sql
CREATE TABLE reports (
    profile_id TEXT NOT NULL,
    report_id TEXT NOT NULL,
    content_json TEXT NOT NULL,
    local_version INTEGER NOT NULL,
    PRIMARY KEY (profile_id, report_id)
);

CREATE TABLE sync_outbox (
    profile_id TEXT NOT NULL,
    job_id TEXT NOT NULL,
    report_id TEXT NOT NULL,
    report_version INTEGER NOT NULL,
    idempotency_key TEXT NOT NULL,
    state TEXT NOT NULL CHECK (
        state IN (
            'PENDING', 'RUNNING', 'RETRY_WAIT',
            'ACKED', 'FAILED_PERMANENT', 'CANCELLED'
        )
    ),
    attempt_count INTEGER NOT NULL DEFAULT 0,
    last_error_code TEXT,
    checkpoint TEXT,
    PRIMARY KEY (profile_id, job_id),
    UNIQUE (profile_id, idempotency_key)
);
~~~

**Giới hạn của schema:** chưa có foreign keys, timestamps, audit, leases, encryption và retention controls; các trường được rút gọn để thấy quan hệ. Không lưu token hoặc dữ liệu cá nhân nhạy cảm không cần thiết trong log/checkpoint. App có thể dùng Room, SQLite, Core Data/SwiftData hay database phù hợp, miễn giao dịch và khóa identity rõ.

### 24.2. Local transaction và server ACK là hai phạm vi khác nhau

Một transaction SQLite **không thể bao trùm** network request đến server. Nếu server ghi thành công nhưng app bị kill trước khi lưu ACK local, retry sẽ chạy lại. Cần **server idempotency key**, hoặc một API operation có trạng thái truy vấn được, để cùng một ý định không tạo hai biên bản.

### 24.3. Ghi dữ liệu bản nháp khi sửa liên tục

Nếu user sửa Report R1 sau khi đã xếp lịch sync phiên bản 1, worker phải quyết định upload **snapshot v1** hay **latest version v2**. Thiết kế nên dùng **report_version/idempotency key theo version** hoặc khóa hàng rõ, không lấy một snapshot v1 gửi như dữ liệu mới nhất mà UI đang hiển thị v2.

## 25. Idempotency: at-least-once execution không được biến thành duplicate

Giả sử FieldNotes gửi Report R-7 với **idempotency key K7-v1**:

~~~text
09:00 Local DB: Report R-7 v1 + Outbox K7-v1 PENDING
09:01 Worker gửi request K7-v1
09:02 Server lưu Report R-7 và trả ACK
09:02 Process bị kill trước khi app commit ACK
09:10 OS chạy lại Worker, gửi lại K7-v1
09:10 Server trả kết quả cũ của K7-v1, không tạo R-7 bản thứ hai
09:10 Local DB commit ACKED
~~~

**Đây là timeline giả định cho test**, không phải SLA nền tảng. Nếu server không hỗ trợ dedupe hoặc request ID ổn định, client không thể tự hứa “exactly once” chỉ bằng cách WorkManager chạy một lần.

### 25.1. Cùng một khóa và payload phải nhất quán

Nếu K7-v1 lần đầu mang nội dung v1 nhưng retry lần sau mang v2, server có thể từ chối vì **khác payload trên cùng idempotency key**. Chọn đúng quy tắc: **immutable payload theo key**, hoặc versioned operation và key mới cho v2. Không tái sử dụng key cho hành động khác.

### 25.2. Retry-safe side effects

Đối với email, thanh toán, phát hành thông báo hoặc tạo đơn hàng, duplicate side effect nguy hiểm hơn việc tạo hai tệp. Nếu có thể, server nên thực hiện **dedupe atomically** cùng thao tác nghiệp vụ. Client có thể dùng outbox/inbox nhưng không thay điều kiện nhất quán phía server.

### 25.3. Tên WorkManager unique không phải server idempotency key

UniqueWork tránh một số work chain trùng trên một thiết bị, nhưng không ngăn một thiết bị khác hoặc cùng một Worker chạy lại sau process death. **JobID/idempotencyKey phải được server hiểu** nếu yêu cầu đúng một hiệu ứng có ý nghĩa.

## 26. Cancellation, expiration và checkpoint

Trên Android/iOS, OS có thể dừng execution hợp pháp. Thiết kế đúng cần trả lời:

1. **Dừng an toàn ở đâu?** Giữa hai file, giữa hai trang import, sau khi flush một database transaction.
2. **Giữ lại gì?** Stable jobID, file path, byte range hoặc index xử lý đã commit thật, server upload session.
3. **Không được ghi gì sau stop?** Bản ghi của profile đã logout, progress 100% không có ACK, dữ liệu sau khi permission bị rút.
4. **Khi resume làm gì?** Kiểm trạng thái authoritative, lấy checkpoint và tiếp tục hoặc bắt đầu lại theo contract idempotent.
5. **Nếu user chủ động Cancel khác OS expiry?** User Cancel thường cần trạng thái CANCELLED và stop intent rõ; OS expiry là interrupted/retryable nếu policy cho phép.

### 26.1. Checkpoint chỉ phản ánh phần việc đã commit

Nếu đã xử lý 80/100 ảnh trong RAM nhưng mới lưu 70 file, checkpoint bền vững phải dựa trên **70 file đã commit**, không phải progress UI 80%. Nếu OS kill giữa ghi file, lưu bằng temporary path rồi atomic rename/commit khi hoàn tất và bảo đảm crash recovery.

### 26.2. Cancellation là cooperative

Coroutine cancellation, Swift Task.cancel, Operation.cancel và BGTask expiration handler đều cần code thực sự kiểm hủy. Một phép nén blocking dài có thể không phản hồi ngay; chia nhỏ hoặc dùng API có cancellation callback hợp lệ. Nếu không thể dừng ngay, phải bảo vệ việc commit và giải phóng tài nguyên khi có cơ hội.

### 26.3. Cần giới hạn reschedule

Một task liên tục bị cancel vì thiếu permission không nên được enqueue lại mỗi 2 giây. Phân loại reason: **network transient** có thể backoff; **permission revoked** chờ hành động user; **invalid payload** dừng vĩnh viễn; **resource quota** chờ điều kiện OS.

## 27. Xử lý mất mạng, quota và retry budget

| Lỗi | Tính chất | Chính sách gợi ý |
|---|---|---|
| Không có internet | Tạm thời | Giữ outbox PENDING và constraint network, retry khi điều kiện phù hợp. |
| DNS/TLS/network timeout | Có thể tạm thời; TLS certificate lỗi có thể vĩnh viễn | Phân loại đúng và backoff, không bỏ qua xác minh TLS. |
| HTTP 429 | Quota | Tuân Retry-After hoặc server policy nếu hợp lệ, không hammer API. |
| HTTP 500/503 | Tạm thời | Exponential backoff + jitter có giới hạn. |
| HTTP 400 invalid schema | Thường vĩnh viễn cho payload đó | FAILED_PERMANENT/NeedsUserAction, không retry vô hạn. |
| HTTP 401/403 | Liên quan authorization | Refresh credential nếu policy cho phép, nếu không chờ login/permission. |
| OS task expired | Hết thời gian/resources | Checkpoint, báo interrupted và lên lịch lại có điều kiện. |
| Người dùng cancel | Ý định dừng | Không tự enqueue lại cùng job nếu chưa có action mới. |
| App force quit | Giới hạn platform | Không tự hứa OS relaunch; chờ app mở và reconcile. |

### 27.1. Exponential backoff là lịch tối thiểu gợi ý

Ví dụ **độc lập**: base delay 30 giây, multiplier 2, cap 8 phút; thời gian chờ tính theo chính sách nghiệp vụ:

~~~text
attempt 1 -> tối thiểu 30 s
attempt 2 -> tối thiểu 60 s
attempt 3 -> tối thiểu 120 s
attempt 4 -> tối thiểu 240 s
attempt 5 -> tối thiểu 480 s
attempt 6 -> vẫn tối đa 480 s theo cap
~~~

Đây là **kết quả công thức giả định** để kiểm unit test, **không phải thời gian WorkManager/BGTaskScheduler chắc chắn chạy lại**. OS còn điều phối theo quota/Doze/nguồn/sạc; jitter giúp tránh hàng nghìn client retry cùng lúc. Sau N lần có thể chuyển NeedsUserAction tùy domain và SLA.

### 27.2. Retry-After và server throttling

Nếu server trả thời điểm retry được xác thực, adapter cần lưu **nextEligibleAt**, không spam yêu cầu. WorkManager delay/constraints chỉ là một phần; dùng application-level guard trước khi gửi nếu đã xác định yêu cầu không được thực hiện trước deadline.

## 28. Background work không phải timer, cron hay job real-time

Các sai lệch thường gặp:

- **WorkManager initialDelay(5 phút)** → thời điểm sớm nhất có thể xét, không phải báo thức chính xác phút thứ năm.
- **PeriodicWorkRequest 15 phút** → khoảng lặp tối thiểu và không chính xác, không phải polling mỗi 15 phút đúng giây.
- **iOS BGAppRefresh earliestBeginDate 30 phút** → chỉ định mốc tối thiểu có thể xét, không hứa launch khi đủ 30 phút.
- **iOS BGProcessingTask requiresExternalPower** → có thể chờ sạc rất lâu; không phù hợp việc cần hoàn tất ngay.
- **Android FGS/BGContinuedProcessingTask** → có thể bị giới hạn, force quit hoặc OS resource pressure.

### 28.1. Khi nghiệp vụ muốn chính xác theo giờ

Nếu backend cần xuất báo cáo vào 17:00 chính xác, **server-side scheduler** có thể phù hợp hơn việc mỗi thiết bị cố thức dậy đúng giờ. Mobile app nhận kết quả khi foreground/push theo policy và lưu intent offline nếu chưa kết nối. Nếu nhiệm vụ thực sự phải khởi phát trên thiết bị, cần đánh giá cơ chế alarm chuyên biệt, quyền/giới hạn nền và trade-off pin; không ép BGTaskScheduler hay WorkManager thành cron.

### 28.2. Một tác vụ “cần đúng giờ” có thể cần đổi yêu cầu

Phân biệt **giờ xuất nội dung trên server**, **giờ người dùng nhận thông báo**, **giờ thiết bị bắt đầu xử lý** và **giờ dữ liệu được đồng bộ**. Cùng một từ deadline có thể che bốn điều kiện khác nhau; đừng thiết kế API nền trước khi làm rõ.

## 29. Quan sát tiến độ: trạng thái có ý nghĩa hơn spinner

Một tiến trình có thể gồm:

~~~text
LocalSaved(reportID, version)
SyncScheduled(jobID, constraints)
WaitingForNetwork(jobID)
Running(jobID, processedCount, totalCount)
RetryWaiting(jobID, nextEligibleAt, reason)
CancelledByUser(jobID)
Interrupted(jobID, checkpoint)
FailedPermanent(jobID, actionableReason)
ServerAcknowledged(reportID, remoteVersion)
~~~

**Không dùng một Boolean isUploading** cho tất cả. WorkManager ENQUEUED/BLOCKED/RUNNING và BGTask đã submit/running đều là trạng thái scheduler; business outcome khác. Khi hiện notification/Live Activity, tiến độ phải lấy từ **mẫu đã xử lý thật**, không tăng 1% mỗi giây để user yên tâm.

### 29.1. Progress vẫn phải giảm nhạy cảm

“Đang đồng bộ 3/5 biên bản” thường phù hợp hơn việc đặt địa chỉ công trình, tọa độ và nội dung người dùng trong notification màn hình khóa. Với dữ liệu sức khỏe/định vị, thiết kế disclosure và consent theo policy của platform.

### 29.2. Mất mạng không có nghĩa xóa nút hủy

Nếu job chờ mạng, user có thể hủy ý định gửi hoặc sửa report. Nhưng huỷ một work request **không tự rollback** một request server đã hoàn thành. Nếu user muốn rút bản ghi đã gửi, phải có API nghiệp vụ riêng, không chỉ cancel WorkManager.

## 30. Chọn chiến lược bằng hàm thuần, không cần khởi động OS

Một mô-đun nhỏ giúp ngăn code màn hình tự chọn API theo sở thích của lập trình viên. Ý định nghiệp vụ phải đi trước platform adapter.

~~~kotlin
enum class WorkIntent {
    SCREEN_PREVIEW,
    SYNC_PENDING_REPORTS,
    TRACK_ACTIVE_ROUTE,
    FINISH_LOCAL_SAVE,
    USER_REQUESTED_LARGE_TRANSFER,
    USER_REQUESTED_LONG_EXPORT
}

enum class ExecutionClass {
    UI_SCOPED,
    DEFERRABLE,
    ONGOING_SESSION,
    SHORT_CONTINUATION,
    USER_INITIATED_TRANSFER,
    USER_INITIATED_CONTINUATION
}

fun classifyWork(intent: WorkIntent): ExecutionClass =
    when (intent) {
        WorkIntent.SCREEN_PREVIEW ->
            ExecutionClass.UI_SCOPED
        WorkIntent.SYNC_PENDING_REPORTS ->
            ExecutionClass.DEFERRABLE
        WorkIntent.TRACK_ACTIVE_ROUTE ->
            ExecutionClass.ONGOING_SESSION
        WorkIntent.FINISH_LOCAL_SAVE ->
            ExecutionClass.SHORT_CONTINUATION
        WorkIntent.USER_REQUESTED_LARGE_TRANSFER ->
            ExecutionClass.USER_INITIATED_TRANSFER
        WorkIntent.USER_REQUESTED_LONG_EXPORT ->
            ExecutionClass.USER_INITIATED_CONTINUATION
    }
~~~

### 30.1. ExecutionClass không phải tên class SDK

**USER_INITIATED_CONTINUATION** có thể chọn **BGContinuedProcessingTask trên iOS 26+** khi hợp lệ, nhưng trên iOS cũ hoặc Android cần adapter khác. Không gọi API không có trên deployment target; tách **WorkIntent**, **ExecutionClass** và **PlatformCapability** để nhận diện fallback sớm.

### 30.2. Giải pháp nhiều giai đoạn không bị ép vào một nhãn

User bấm **Xuất và gửi**: giai đoạn nén có thể là USER_INITIATED_CONTINUATION; chuyển file lên server có thể là USER_INITIATED_TRANSFER; cập nhật cache danh sách sau ACK có thể là DEFERRABLE. Tầng orchestration giữ job ID chung và checkpoint theo từng stage.

## 31. Kotlin/JUnit: test phân loại và xử lý message lặp

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class WorkChoiceTest {
    @Test
    fun syncIsDeferrable() {
        assertEquals(
            ExecutionClass.DEFERRABLE,
            classifyWork(WorkIntent.SYNC_PENDING_REPORTS)
        )
    }

    @Test
    fun userRouteIsOngoing() {
        assertEquals(
            ExecutionClass.ONGOING_SESSION,
            classifyWork(WorkIntent.TRACK_ACTIVE_ROUTE)
        )
    }

    @Test
    fun shortSaveIsNotAnInfiniteService() {
        assertEquals(
            ExecutionClass.SHORT_CONTINUATION,
            classifyWork(WorkIntent.FINISH_LOCAL_SAVE)
        )
    }

    @Test
    fun largeTransferAndCpuExportDiffer() {
        assertEquals(
            ExecutionClass.USER_INITIATED_TRANSFER,
            classifyWork(WorkIntent.USER_REQUESTED_LARGE_TRANSFER)
        )
        assertEquals(
            ExecutionClass.USER_INITIATED_CONTINUATION,
            classifyWork(WorkIntent.USER_REQUESTED_LONG_EXPORT)
        )
    }
}

class FakeIdempotentServer {
    private val committedKeys = mutableSetOf<String>()
    var callCount: Int = 0
        private set

    val distinctCommitCount: Int
        get() = committedKeys.size

    fun upload(key: String): Boolean {
        callCount += 1
        committedKeys += key
        return true
    }
}

class IdempotentUploadTest {
    @Test
    fun ackLostThenRetriedDoesNotCreateDuplicate() {
        val server = FakeIdempotentServer()

        assertTrue(server.upload("K7-v1"))
        // Mô phỏng process chết trước khi app ghi ACK local.
        assertTrue(server.upload("K7-v1"))

        assertEquals(2, server.callCount)
        assertEquals(1, server.distinctCommitCount)
    }

    @Test
    fun newVersionNeedsDifferentIdempotencyKey() {
        val server = FakeIdempotentServer()
        server.upload("K7-v1")
        server.upload("K7-v2")
        assertEquals(2, server.distinctCommitCount)
        assertFalse("K7-v1" == "K7-v2")
    }
}
~~~

**Fake server chỉ kiểm một nguyên tắc**, không thực hiện atomic SQL phía server. Production cần API/backend bảo đảm cùng idempotency key trả kết quả tương ứng mà không lặp side effect, và xử lý trường hợp cùng key nhưng payload khác. Test này không thay kiểm integration với backend thật.

### 31.1. Test negative control

Nếu sửa logic thành **server.commit() mỗi lần upload bất kể key**, test distinctCommitCount=1 phải trượt. Nếu đổi SYNC_PENDING_REPORTS thành ONGOING_SESSION, test syncIsDeferrable phải trượt. Assertions cần bắt đúng lớp lỗi, không chỉ kiểm code chạy xong.

### 31.2. Không dùng sleep để test scheduler

Test **initialDelay, retry, background expiration** bằng fake clock/fake scheduler có phương thức điều khiển giờ. Không đợi 30 phút ngoài đời rồi cho rằng test ổn định; đó là integration timing test phụ thuộc OS.

## 32. Swift/XCTest: test lựa chọn không phụ thuộc BGTaskScheduler

~~~swift
import Foundation

enum MobileWorkIntent {
    case screenPreview
    case syncOutbox
    case trackRoute
    case finishShortSave
    case transferLargeFile
    case exportLongDocument
}

enum MobileWorkClass: Equatable {
    case uiScoped
    case deferrable
    case ongoing
    case shortContinuation
    case userInitiatedTransfer
    case userInitiatedContinuation
}

func chooseWorkClass(_ intent: MobileWorkIntent) -> MobileWorkClass {
    switch intent {
    case .screenPreview: return .uiScoped
    case .syncOutbox: return .deferrable
    case .trackRoute: return .ongoing
    case .finishShortSave: return .shortContinuation
    case .transferLargeFile: return .userInitiatedTransfer
    case .exportLongDocument: return .userInitiatedContinuation
    }
}
~~~

~~~swift
import XCTest

final class MobileWorkClassTests: XCTestCase {
    func testSyncMayWait() {
        XCTAssertEqual(
            chooseWorkClass(.syncOutbox), .deferrable
        )
    }

    func testTrackingIsAnOngoingSession() {
        XCTAssertEqual(
            chooseWorkClass(.trackRoute), .ongoing
        )
    }

    func testFinishSaveNeedsShortContinuation() {
        XCTAssertEqual(
            chooseWorkClass(.finishShortSave), .shortContinuation
        )
    }

    func testTransferAndExportAreDifferent() {
        XCTAssertEqual(
            chooseWorkClass(.transferLargeFile),
            .userInitiatedTransfer
        )
        XCTAssertEqual(
            chooseWorkClass(.exportLongDocument),
            .userInitiatedContinuation
        )
    }
}
~~~

### 32.1. Tầng platform vẫn cần test riêng

Các XCTest thuần trên không chứng minh **Info.plist identifier đúng**, **BGTaskScheduler submit thành công**, **URLSession background delegate được gọi khi OS relaunch**, hay **iOS 26 API thật sẵn có**. Viết test adapter với injected scheduler/operation và device tests; bộ pure domain chỉ giúp đồng nhất ý định Android/iOS.

### 32.2. Không tạo một Bool canRunInBackground dùng cho mọi thứ

Một app có thể có quyền location background nhưng không có entitlement GPU; có thể có BGProcessing capability nhưng người dùng force quit; có thể hỗ trợ background transfer nhưng không được upload data từ stream sau process exit. **PlatformCapability** phải giàu ngữ nghĩa theo API/permission, không lấy một flag làm chứng chỉ chạy nền phổ quát.

## 33. Fake lifecycle: OS dừng task đúng giữa side effect

Một fake scheduler nên cho phép kiểm soát sự kiện mà không cần real clock:

~~~text
FakeScheduler:
  queue(jobID, conditions)
  markConditionsSatisfied(jobID)
  grantExecution(jobID)
  expire(jobID)
  stop(jobID, reason)
  relaunch(jobID)

FakeRepository:
  persistIntent(jobID, key)
  simulateServerAck(jobID)
  crashBeforeLocalAck(jobID)
  restoreFromDisk()
  recordCheckpoint(jobID)

Sequence A:
  save R-7 v1, enqueue K7-v1
  network unavailable => job remains Pending
  network available => grantExecution
  server commit K7-v1 => process killed before local ACK
  relaunch => worker retries K7-v1
  assert one server effect, one local ACKED row

Sequence B:
  user starts ongoing T-1
  user stops T-1 => OS API stop invoked
  fake emits callback T-1 after stop
  assert no new T-1 data and no T-2 contamination

Sequence C:
  iOS BG task begins, 7 of 10 files committed
  OS invokes expiration => cancel/checkpoint
  relaunch => resume at committed checkpoint
  assert no duplicate/corrupt output files
~~~

### 33.1. Cần kiểm đường negative và race

- Submit request **thất bại** nhưng local outbox phải còn.
- Server ACK **đến muộn sau user cancel**; quyết định business cancel/undo không được tự diễn giải là chưa gửi.
- User A logout, user B login, callback A đến muộn; B không nhận data A.
- Hai worker cạnh tranh cùng job; DB/lease/idempotency không cho side effect nhân đôi.
- Background task expiration được gọi trước/sau callback thành công; chỉ có **một kết quả cuối và cleanup một lần**.

### 33.2. Test khởi tạo/scheduling không dùng thiết bị thật để kiểm logic cơ bản

Android dùng WorkManager testing library với TestDriver/TestListenableWorkerBuilder theo phiên bản và giả điều kiện; iOS inject wrapper cho BGTaskScheduler/URLSession, fake task expiration handler. Device tests dành cho **scheduler thực sự được OS giao lượt chạy**, quota và notification, không thay pure unit test.

## 34. Bảo vệ account, quyền nhạy cảm và lưu trữ

Một background job có thể chạy sau khi user **logout, đổi tài khoản, rút quyền, xóa biên bản hoặc đổi mục đích chia sẻ**. Vì thế mọi lần chạy phải xác minh **ownerProfileID + jobID + operationType + permission snapshot hiện hành** trước khi đọc dữ liệu và trước khi commit.

| Rủi ro | Cơ chế giảm thiểu |
|---|---|
| Callback job A đến khi B đã login | Giữ originProfile và generation trong job; guard khi write DB. |
| User xóa report trong lúc upload pending | Chuyển job CANCELLED/tombstone, worker kiểm trước gửi. |
| Quyền camera/location/health bị thu hồi | Dừng truy cập nhạy cảm, không dùng scheduler để lách. |
| Notification chứa nội dung nhạy cảm | Dùng status giảm chi tiết, không log địa chỉ/ảnh/token. |
| Outbox còn raw image sau logout | Retention/encryption/cleanup policy rõ, không trộn profile. |
| App reinstall hoặc restore backup | Reconcile job IDs, auth, payload và server ACK; không tưởng cache cũ là quyền mới. |
| Token hết hạn giữa job | Auth refresh đúng policy hoặc NeedsLogin; không retry 401 vô hạn. |

### 34.1. Dừng background work không phải xóa dữ liệu người dùng

Khi user nhấn Cancel Sync, có thể **giữ báo cáo local** nếu sản phẩm cho phép; chỉ dừng ý định upload. Khi user yêu cầu **xóa dữ liệu hoàn toàn**, ngoài cancel scheduler còn cần xóa/thu hồi theo retention và server policy. Hai hành động không đồng nghĩa.

### 34.2. Không tự cấp quyền nền bằng một plugin

Framework đa nền tảng/SDK bên thứ ba không thể bỏ giới hạn Android background service hoặc iOS Background Modes. Plugin chỉ bọc API OS; kiểm cả privacy manifest, entitlement, Android targetSDK và semantics của retry/cancellation.

## 35. Ma trận 56 trường hợp kiểm thử tác vụ nền

Các trường hợp sau dùng **job và thời gian giả định**, độc lập trừ khi một case mô tả chuỗi sự kiện nối tiếp bên trong. Khi thực hiện integration/device tests, ghi OS version, targetSDK, background mode, permission, nguồn điều kiện và sự kiện user thật.

| Mã | Điều kiện | Kết quả cần đạt |
|---|---|---|
| **B01 — Work intent** | Preview UI có thể hủy khi rời màn | Dùng async theo lifecycle, không enqueue work durable vô ích. |
| **B02 — Deferred sync** | Lưu report khi offline | Local saved + outbox PENDING, WorkManager/BG scheduler có thể đợi. |
| **B03 — Ongoing session** | User bật ghi hành trình | Phiên có start/stop, permission và chỉ báo; không dùng periodic fake stream. |
| **B04 — Short save continuation** | Đang flush file khi user bấm Home | Gia hạn ngắn có cleanup/checkpoint, không yêu cầu chạy vô hạn. |
| **B05 — User large transfer** | User bấm tải tệp lớn | Xem UIDT/URLSession background; có progress/cancel. |
| **B06 — User long CPU export** | User bấm export nhiều trang | Chia stage/checkpoint; iOS 26+ xét BGContinuedProcessingTask. |
| **B07 — Scheduler submitted** | enqueue/submit trả thành công | UI chỉ báo đã xếp lịch, không báo ACKED. |
| **B08 — No network** | Local report saved, mất mạng | Data không mất, job chờ/retry. |
| **B09 — Network returns** | Constraints đủ sau một lúc | Cho OS chạy khi phù hợp, không cam kết đúng giây. |
| **B10 — Charging required** | Chưa cắm sạc | Constrained job có thể đợi, không giả chạy ngay. |
| **B11 — Battery saver/Doze** | Android tối ưu năng lượng | Worker bị hoãn có thể chấp nhận, UI trung thực. |
| **B12 — Periodic interval** | Yêu cầu lặp mỗi 5 giây | Không dùng WorkManager periodic để đáp ứng thời gian đó. |
| **B13 — WorkManager periodic 15m** | Set lịch đúng min interval | Chấp nhận OS chạy không chính xác; không coi là timer. |
| **B14 — Expedited quota** | Android hết quota expedited | Fallback non-expedited theo policy, không khẳng định chạy ngay. |
| **B15 — Duplicate enqueue** | Hai lần lưu cùng reportID | Unique work/outbox keys giảm duplicate work, server idempotency vẫn cần. |
| **B16 — Worker DI** | WorkManager tạo ReportSyncWorker | WorkerFactory/Hilt tạo được repository; không crash constructor. |
| **B17 — Retry network error** | IOException transient | Giới hạn attempt/backoff, không mất pending row. |
| **B18 — Permanent failure** | Report sai schema | FAILED_PERMANENT/NeedsUserAction; không retry mãi. |
| **B19 — Cancellation exception** | Android stop CoroutineWorker | Cancellation được truyền, không nuốt thành Result.retry. |
| **B20 — Server ACK lost** | Server nhận K7-v1, process kill trước local ACK | Retry cùng key; server chỉ có 1 effect. |
| **B21 — New payload same key** | Retry K7-v1 nhưng thay payload | Server/repository phát hiện conflict hoặc dùng versioned key mới. |
| **B22 — Outbox after enqueue fail** | WorkManager enqueue lỗi | Report và PENDING row vẫn còn, có đường reschedule. |
| **B23 — WorkInfo vs business** | WorkInfo SUCCEEDED nhưng một report chưa ACK | UI không đánh dấu report đó đã đồng bộ. |
| **B24 — New report during flush** | Quét outbox gần xong, có row mới | Reenqueue/recheck để row mới không bị bỏ quên. |
| **B25 — Stale WorkRequest** | Job đã bị cancel khi user xóa report | Worker revalidate và không upload data bị xóa. |
| **B26 — Foreground service start** | Android user bật phiên từ foreground | Kiểm type, permission, notification, launch restrictions. |
| **B27 — FGS stop** | User nhấn Dừng | stopSelf/cleanup và guard callback muộn. |
| **B28 — FGS no notification** | Service start nhưng không vào foreground hợp lệ | Không coi là phiên nền đúng OS; xử lý failure. |
| **B29 — Android 15 type limits** | dataSync/mediaProcessing chạy dài | Tôn trọng giới hạn thời lượng, checkpoint và stop. |
| **B30 — Android 16 job quota** | Long-running Worker bị quota | Không suy setForeground là quota-free; chọn giải pháp khác nếu hợp lệ. |
| **B31 — Android UIDT feature** | OS API 34+, user bấm download | Chọn UIDT khi đủ điều kiện; notification/progress đúng. |
| **B32 — UIDT not supported** | Android cũ hơn hỗ trợ | Availability guard, fallback rõ ràng. |
| **B33 — BGTask registration** | iOS permitted identifier sai | Submit/launch không đạt; test Info.plist/capability. |
| **B34 — BGAppRefresh earliest** | Request earliestBeginDate sau 30 phút | Không hứa được chạy đúng 30 phút. |
| **B35 — BGProcessing on charger** | requiresExternalPower=true, máy chưa sạc | Cho phép trì hoãn, không báo task đã chạy. |
| **B36 — BGTask expiration** | OS gọi expirationHandler | Cancel/checkpoint, setTaskCompleted đúng, không giả success. |
| **B37 — BGTask completion** | Handler commit thành công | setTaskCompleted(success:true) đúng một lần. |
| **B38 — iOS short continuation** | beginBackgroundTask được cấp token | endBackgroundTask khi xong hoặc expire, không giữ token mãi. |
| **B39 — beginBackgroundTask invalid** | OS không cấp thời gian thêm | App không hứa thao tác vẫn chạy; dữ liệu chính đã persist. |
| **B40 — iOS 26 availability** | Máy iOS 25 chạy cùng sản phẩm | Không gọi BGContinuedProcessingTask API; fallback. |
| **B41 — iOS 26 user-started** | User bấm Export khi app foreground | Request có progress và cancel, không tự mở theo cron. |
| **B42 — Continued task queued** | OS thiếu tài nguyên | Có trạng thái queued/fail theo strategy, không báo export xong. |
| **B43 — Continued task expired** | OS/user cancel Live Activity | Dừng/checkpoint và báo không hoàn tất. |
| **B44 — Background transfer** | iOS background URLSession download | Có delegate, session ID ổn định, file được lưu bền khi hoàn tất. |
| **B45 — Background upload from Data** | User muốn upload lớn qua Data task | Không hứa cùng behavior như upload from file. |
| **B46 — URLSession system kill** | OS terminate app khi transfer | Recreate session đúng ID, delegate/handler xử lý theo contract. |
| **B47 — URLSession force quit** | User vuốt tắt app | Không hứa tự relaunch/tiếp tục như system termination. |
| **B48 — iOS app refresh disabled** | User/OS hạn chế background refresh | UI fallback refresh foreground, không giả auto sync xong. |
| **B49 — Process death** | Job dừng giữa checkpoint | Restore từ local state và không duplicate effect. |
| **B50 — Account switch** | User A logout, B login, callback A đến muộn | Không ghi dữ liệu A vào B. |
| **B51 — User cancel** | User hủy job chờ mạng | Không tự enqueue lại; bản nháp local xử lý theo policy. |
| **B52 — File partial write** | OS kill khi mới ghi tệp tạm | Tệp chưa hoàn thành không gắn nhãn xuất thành công. |
| **B53 — Retry budget** | HTTP 503 nhiều lần | Backoff có cap/jitter, không spam; chuyển trạng thái khi hết budget. |
| **B54 — Private logs** | Job chứa ảnh/vị trí/health data | Không dump payload nhạy cảm vào analytics/notification. |
| **B55 — Cross-platform contract** | Cùng intent sync/route/export | Android/iOS dùng cơ chế khác nhưng state business nhất quán. |
| **B56 — Accessibility/progress** | Screen reader theo dõi job | Nghe rõ Waiting/Running/Cancelled/Completed và nút hủy. |

### 35.1. Nhóm test bắt buộc cho đúng chủ đề

Ưu tiên **B01–B10, B14–B22, B26–B31, B33–B47, B49–B51, B55–B56**. Lựa chọn này bao phủ ba mô hình chính và ranh giới thực thi/cancellation, nhưng không thay device testing theo OS version/notification/entitlement thực.

### 35.2. Cần assert cả điều không được phép xảy ra

- Sau khi lưu local, **không mất draft** chỉ vì job chưa được chạy.
- Sau khi user Cancel, **không tự upload lại** cùng intention mà không có user action/policy mới.
- Sau khi server ACK rồi app crash, **không tạo bản server thứ hai**.
- Sau khi process A dừng và B login, **không commit data A** vào B.
- Sau khi BGTask hết hạn, **không báo Completed**.
- Sau khi đặt periodic, **không khẳng định** runtime bắt buộc thực hiện đúng phút.

### 35.3. Test matrix theo môi trường

| Lớp | Công cụ gợi ý | Phạm vi |
|---|---|---|
| **Pure unit** | JUnit/XCTest, fake clock | Classify deferrable/ongoing/continuation, backoff, idempotency. |
| **Repository integration** | Room/SQLite in-memory + fake API | DB transaction, outbox, stable keys, crash recovery. |
| **Android scheduler test** | WorkManager testing artifacts | Enqueue unique, constraints, retry/cancel và WorkInfo. |
| **iOS scheduler adapter** | Mock scheduler/Operation/expiration handler | Submit failure, completion once, retry from DB. |
| **Android device** | Nhiều OS API/targetSDK, Doze/battery saver | FGS restrictions, UIDT, quota, notification và process death. |
| **iOS physical device** | Deployment targets, Background Modes, URLSession | BG task actual launch/expiration, system kill vs force quit. |
| **Security/privacy QA** | Log review, device backup, audit | Sensitive payload, user retention và profile isolation. |

**Đừng dùng simulator/emulator để tuyên bố mọi background scheduling của thiết bị thật đã được xác minh.** Một số trạng thái nền và quota chỉ quan sát đủ trên máy vật lý với battery/resource settings thực. Đồng thời không lặp lịch OS trong unit test; dùng fake time để kiểm logic.

## 36. Kịch bản Gherkin nghiệm thu

~~~gherkin
Feature: Chọn đúng cơ chế xử lý nền và bảo vệ dữ liệu FieldNotes

  Scenario: Một màn preview chỉ cần task theo lifecycle
    Given dữ liệu preview không còn cần khi người dùng rời màn
    When người dùng đóng màn preview
    Then task phục vụ màn có thể bị hủy
    And ứng dụng không phải tạo foreground service chỉ để giữ preview

  Scenario: Lưu nháp trước khi chờ mạng
    Given thiết bị đang offline
    When kỹ thuật viên bấm Lưu biên bản
    Then biên bản và outbox PENDING được ghi bền vững
    And UI không nói biên bản đã đồng bộ lên máy chủ

  Scenario: Đồng bộ khi hệ điều hành cho phép
    Given outbox có một biên bản PENDING
    And WorkManager hoặc BGTaskScheduler đã nhận yêu cầu
    When hệ điều hành chưa cấp lượt thực thi
    Then trạng thái là Waiting hoặc Scheduled
    And không có cam kết chạy vào đúng phút đã chọn

  Scenario: Mạng trở lại và server ACK
    Given report đang PENDING vì offline
    When scheduler chạy worker lúc điều kiện phù hợp
    And server trả ACK hợp lệ
    Then local outbox chuyển ACKED
    And UI mới hiển thị Đã đồng bộ

  Scenario: Server đã xử lý nhưng client mất ACK
    Given server đã commit idempotency key K7-v1
    And app bị kill trước khi lưu ACK local
    When worker được chạy lại với cùng K7-v1
    Then server không tạo hiệu ứng nghiệp vụ trùng
    And local outbox có thể chuyển ACKED sau khi xác minh

  Scenario: Một request bị enqueue hai lần
    Given report R-7 đã có unique work đang chờ
    When app yêu cầu lên lịch lại cùng reportID
    Then không có hai luồng xử lý gây duplicate side effect
    And vẫn có cơ chế xử lý pending row nếu work cũ đã kết thúc

  Scenario: Lỗi dữ liệu vĩnh viễn không retry mãi
    Given report có payload sai schema
    When worker nhận lỗi xác thực hợp lệ từ server
    Then job chuyển FAILED_PERMANENT hoặc NeedsUserAction
    And không tạo retry vô hạn

  Scenario: Android periodic không phải đồng hồ chính xác
    Given app tạo PeriodicWorkRequest với chu kỳ 15 phút
    When thiết bị đang Doze hoặc thiếu ràng buộc
    Then app cho phép scheduler trì hoãn việc chạy
    And UI không khẳng định luôn đồng bộ chính xác mỗi 15 phút

  Scenario: Android đang ghi hành trình người dùng chủ động bật
    Given người dùng đã cấp quyền nền theo use case cần thiết
    When họ bấm Bắt đầu ghi hành trình
    Then app chọn foreground service hoặc API chuyên biệt hợp lệ
    And có trạng thái user-visible và nút Dừng

  Scenario: Người dùng dừng phiên đang chạy
    Given phiên tracking T1 đang active
    When người dùng chọn Dừng
    Then native operation giải phóng resource
    And callback đến muộn của T1 không ghi thêm dữ liệu

  Scenario: Android UIDT chỉ dành cho transfer do user bắt đầu
    Given người dùng bấm Tải tệp lớn trên Android hỗ trợ UIDT
    When app chọn cơ chế chuyển tệp
    Then có thể chọn UIDT nếu đáp ứng điều kiện OS
    And không dùng UIDT cho đồng bộ tự động không do user khởi phát

  Scenario: iOS app refresh không được hẹn đúng thời gian
    Given BGAppRefreshTaskRequest có earliestBeginDate sau 30 phút
    When OS chưa giao lượt chạy ở mốc 30 phút
    Then app không báo task thất bại chỉ vì chưa khởi chạy
    And pending business data vẫn được giữ

  Scenario: iOS task hết hạn giữa chừng
    Given BGProcessingTask đang xử lý 10 phần việc
    And 7 phần đã được commit
    When hệ điều hành gọi expirationHandler
    Then worker nhận hủy và giữ checkpoint 7 phần đã commit
    And không gắn trạng thái Completed cho cả 10 phần

  Scenario: iOS gia hạn ngắn để lưu biên bản
    Given app đang hoàn tất một local file save
    When người dùng rời ứng dụng
    Then beginBackgroundTask chỉ xin thêm thời gian giới hạn
    And endBackgroundTask được gọi sau thành công hoặc expiration

  Scenario: iOS 26 user tiếp tục export khi app vào nền
    Given người dùng bấm Xuất trên thiết bị iOS 26 phù hợp
    When app gửi BGContinuedProcessingTaskRequest
    Then task có progress và đường hủy qua system UI
    And app xử lý queued, expiration hoặc success theo thực tế

  Scenario: iOS cũ hơn không được gọi API continued mới
    Given ứng dụng chạy trên iOS không có BGContinuedProcessingTask
    When người dùng bấm Xuất
    Then app dùng phương án tương thích đã thiết kế
    And không crash vì gọi API mới không khả dụng

  Scenario: Background URLSession phục hồi sau system termination
    Given iOS đã nhận một background download có session identifier ổn định
    When hệ thống terminate rồi relaunch app theo contract
    Then app tạo lại background URLSession cùng identifier
    And delegate xử lý file, trạng thái và completion handler

  Scenario: User force quit không được coi là system termination
    Given người dùng đóng app từ app switcher
    When ứng dụng chưa nhận transfer completion
    Then không khẳng định iOS đã tự hoàn tất và relaunch
    And app đối soát lại trạng thái khi được mở lại

  Scenario: Callback của tài khoản A không chảy vào B
    Given user A bắt đầu background sync rồi logout
    And user B login
    When callback từ request A tới muộn
    Then repository không ghi raw data A vào profile B
    And B không thấy thành công giả của A

  Scenario: User cancel khác OS interruption
    Given user chủ động hủy upload đang chờ
    When hệ thống cho scheduler cơ hội chạy lại
    Then job hủy không bị tự kích hoạt trái lựa chọn
    And dữ liệu local vẫn được xử lý theo retention policy
~~~

### 36.1. Kiểm độ phủ theo ba mô hình

Gherkin ở trên bao phủ **deferrable** (outbox/retry/scheduler), **ongoing** (route có start/stop), và **continuation** (short save, iOS 26 export, background transfer). Không chỉ test happy path: cần cả **quota, expiration, force quit, duplicate delivery, permission và cross-account**.

### 36.2. Các thao tác giả lập phải có chứng cứ thực thi

Trong unit test, step “OS cấp lượt chạy” chỉ cần fake scheduler phát event; nhưng trong device test phải xác minh hệ điều hành thực sự gọi handler/worker và notification/Background Modes phù hợp. **Không trộn kết quả của fake với kết luận về scheduler thực**.

## 37. Bài thực hành: chọn cơ chế cho FieldNotes

### 37.1. Điều kiện dùng chung và tính độc lập

FieldNotes có dữ liệu giả định:

- **Biên bản R-7 phiên bản v1** vừa được lưu local lúc **09:00**, idempotency key **K7-v1**.
- Ảnh đính kèm giả định có **150 MB** và người dùng chủ động bấm **Tải lên**.
- Một công việc export khác gồm **10 file** cần tạo, có checkpoint theo số file đã commit.
- Một phiên theo dõi hành trình **T-1** chỉ tồn tại khi người dùng chủ động bật và còn được phép sử dụng.
- Các lần thử về thời gian, số file, số byte và OS là **giả định phục vụ học tập**, không phải đo pin, SLA mạng hoặc thiết bị thật.

**Quy tắc bài:** **P1–P9 là các ca độc lập**, trừ khi ca đó nêu rõ từng sự kiện diễn ra nối tiếp trong phạm vi của nó. Không cộng trạng thái hoặc dữ liệu server giữa các ca. Android/iOS không được giả đã cấp quyền background trừ khi ca nói rõ.

### 37.2. P1 — Phân loại sáu công việc

Hãy chọn **UI-scoped, deferrable, ongoing session, short continuation, user-initiated transfer hoặc user-initiated continuation** cho:

| Công việc | Lựa chọn người học |
|---|---|
| Mở preview ảnh chỉ khi màn còn hiển thị | ? |
| Đồng bộ R-7 khi có mạng, không cần user nhìn tiến trình | ? |
| Ghi hành trình T-1 đến lúc bấm Dừng | ? |
| Flush tệp nháp ngắn khi user vừa bấm Home | ? |
| Upload 150 MB do user chọn và muốn xem tiến độ | ? |
| Xuất 10 file ảnh có xử lý CPU và progress khi rời app | ? |

Giải thích vì sao **một coroutine có delay** không thay được việc lên lịch bền vững, và vì sao periodic không phù hợp hành trình liên tục.

### 37.3. P2 — Chọn API trên Android và iOS

Dùng những công việc của P1, thiết kế hai adapter:

1. **Android:** chỉ rõ khi nào dùng WorkManager OneTime/Periodic, FGS, UIDT hoặc UI coroutine.
2. **iOS:** chọn BGAppRefresh/BGProcessing, background URLSession, beginBackgroundTask, BGContinuedProcessingTask hoặc UI Task theo mục đích.
3. Với export 10 file trên iOS **25** và **26**, nêu phương án khác nhau và cách guard.
4. Nêu việc nào cần background permission/capability riêng và user-visible progress.
5. Với mỗi lựa chọn, mô tả **when started, when stopped, retry/expiration và fallback**.

### 37.4. P3 — Mất mạng và job bị trì hoãn

**Ca độc lập:** R-7 được lưu local lúc 09:00, thiết bị offline đến 11:00. WorkManager đã enqueue Sync R-7 khi chưa có mạng. UI mở lại lúc 10:00 và 11:01. Hỏi:

1. Lúc 10:00 app được phép hiển thị “Đã đồng bộ” không?
2. Mạng trở lại lúc 11:00 có bảo đảm worker chạy đúng 11:00 không?
3. Nếu job vẫn chưa được OS giao lượt lúc 11:01, UI phải dùng trạng thái nào?
4. Nếu enqueue WorkManager thất bại nhưng local save đã commit, dữ liệu có mất không?
5. App nên làm gì khi user mở lại và có một outbox PENDING?

### 37.5. P4 — ACK mất rồi retry

**Ca độc lập có trình tự:**

~~~text
09:00 R-7 v1/K7-v1 PENDING
09:02 Worker gửi K7-v1
09:03 Server commit và trả ACK
09:03 Process crash trước local ACK commit
09:10 Worker được chạy lại, gửi K7-v1
09:11 Local store nhận ACK, chuyển trạng thái
~~~

Yêu cầu:

1. Client gửi request mấy lần?
2. Nếu server implement idempotency key đúng, có mấy **hiệu ứng tạo report**?
3. Trạng thái local nào được phép hiển thị trước/sau 09:11?
4. Vì sao không được chỉ dựa vào WorkManager unique name?
5. Nếu người dùng sửa R-7 thành v2, cần quản lý version/idempotency key thế nào?

### 37.6. P5 — Backoff có giới hạn

**Ca tính toán độc lập:** một retry policy giả định có base **30 giây**, mỗi lần nhân đôi, cap **480 giây**, không tính jitter và chưa cộng phần OS scheduling. Hãy:

1. Tính thời gian tối thiểu theo **attempt 1–6**.
2. Giải thích vì sao các con số không phải thời điểm retry thực của WorkManager.
3. Chỉ ra HTTP **429, 503, 400** nên được phân loại thế nào.
4. Thiết kế trạng thái khi đã vượt retry budget mà không gửi được.

### 37.7. P6 — Ba phiên dừng khác nhau

**Ba ca độc lập**:

- **A:** user dừng ghi hành trình T-1; callback vị trí đến muộn.
- **B:** iOS BGProcessingTask đang xử lý 10 file, đã commit 7 thì nhận expiration.
- **C:** user hủy upload tệp lớn nhưng server có thể đã ACK trước khi app nhận cancel.

Nhiệm vụ:

1. A phải dừng native resource và dùng session guard thế nào?
2. B có được báo Completed(10/10) không; checkpoint bằng bao nhiêu?
3. C có được coi job chưa từng được gửi không?
4. Phân biệt **user cancellation** với **OS interruption**.

### 37.8. P7 — iOS 25 và iOS 26

**Hai thiết bị giả định** có cùng ứng dụng, một chạy iOS **25**, một chạy iOS **26**. User chủ động bấm Export bộ file nhiều phút, muốn tiếp tục khi app vào nền:

1. Cơ chế nào iOS 26 cung cấp cho **user-initiated continuous processing**?
2. iOS 25 có thể gọi API iOS 26 mới không?
3. Nếu task trên iOS 26 được queue hoặc expire, UI phải nói gì?
4. Nếu đây chỉ là **upload file đã được xuất sẵn**, API nào có thể phù hợp hơn việc để CPU chạy?
5. Vì sao beginBackgroundTask không phải lời giải mặc định cho export nhiều phút?

### 37.9. P8 — Quyền và cross-account

**Ca độc lập:** user A mở app, đang upload report có đính kèm ảnh hiện trường. A logout, B login trước khi callback server của A tới. Một job khác yêu cầu location background nhưng user chưa cấp quyền nền.

1. Phải lưu **ownerProfileID, jobID, sessionGeneration** ở đâu?
2. Khi callback A tới, có được ghi trạng thái thành công vào B không?
3. Có được khởi động location FGS hoặc BG task để vượt quyền user chưa cấp không?
4. Nếu user A đã yêu cầu xóa dữ liệu, xử lý pending job/cache thế nào theo policy?
5. Trình bày một fake test tạo thứ tự login/logout/callback mà không dùng sleep.

### 37.10. P9 — Kế hoạch nghiệm thu sản phẩm

Chọn tối thiểu **12 ca** từ B01–B56, bắt buộc có **B02, B03, B07, B17, B20, B26, B30, B36, B38, B41, B47 và B50**. Với mỗi ca, ghi **unit/integration/device**, dự kiến OS version, expected state, permission/notification, side effect và cleanup. Đưa ra ba chỉ số monitoring không nhạy cảm để đánh giá **tỷ lệ job hoàn tất, độ trễ từ pending tới ACK và tỷ lệ cancel/expire**.

### 37.11. Đáp án tự đối chiếu P1–P9

| Ca | Kết quả cốt lõi |
|---|---|
| **P1** | Preview → UI-scoped; sync R-7 → deferrable; T-1 → ongoing session; flush save → short continuation; upload 150 MB → user-initiated transfer; export 10 file CPU dài → user-initiated continuation. |
| **P2** | Android sync → WorkManager, route → FGS/API chuyên biệt, user transfer → UIDT nếu OS/điều kiện phù hợp. iOS refresh → BGTaskScheduler, save ngắn → beginBackgroundTask, transfer → background URLSession, export user-started → BGContinuedProcessingTask iOS 26+ hoặc checkpoint/fallback phiên bản cũ. |
| **P3** | 10:00 chưa ACK → Pending; mạng 11:00 **không bảo đảm** worker chạy ngay; 11:01 vẫn có thể Scheduled/Waiting. Enqueue fail không làm mất dữ liệu local; app mở lại kiểm outbox và thử enqueue/refresh đúng policy. |
| **P4** | **2 request client** cùng K7-v1, **1 hiệu ứng server** nếu idempotency đúng; local ACKED chỉ sau 09:11 khi commit. v2 phải có version/payload/key nhất quán, không gán payload v2 cho key v1. |
| **P5** | Attempt 1–6: **30, 60, 120, 240, 480, 480 giây** theo công thức; scheduler còn có thể hoãn. 429 quota/backoff, 503 transient, 400 thường permanent cho payload sai; vượt budget → NeedsUserAction/Failure theo contract. |
| **P6** | A stop + guard callback T-1; B checkpoint **7/10** không Completed; C cần đối chiếu trạng thái server, cancel không tự undo ACK. User cancel không đồng nghĩa OS expiry. |
| **P7** | iOS 26+ xét **BGContinuedProcessingTask** cho export user-started; iOS 25 không gọi API mới. Queued/Expired là trạng thái riêng. File transfer dùng background URLSession; beginBackgroundTask chỉ gia hạn ngắn. |
| **P8** | Origin owner/session gắn với request/payload và guard tại commit; callback A không viết vào B. Không bỏ permission OS bằng scheduler; hủy/xóa/cache theo chính sách riêng tư và server state. |
| **P9** | Ít nhất 12 case có expected side effect và môi trường đúng; monitoring dùng **reason code, queue latency/ACK latency, completion/cancel rates** đã giảm nhạy cảm, không log ảnh/địa điểm người dùng. |

### 37.12. Bàn giao bài thực hành

Một bài hoàn chỉnh nên gồm:

1. Bảng phân loại sáu công việc và lý do **có thể hoãn, cần chạy ngay hay chỉ cần hoàn tất phần ngắn**.
2. Bản đồ API Android/iOS kèm điều kiện version, Background Modes và user initiation.
3. Sơ đồ trạng thái job và local outbox (PENDING/RUNNING/ACKED/RETRY/FAILED/CANCELLED).
4. Một OneTimeWorkRequest hoặc BGTask request với constraints/scheduling đúng; không hứa timestamp chính xác.
5. Test idempotency K7-v1, 2 lần gửi nhưng 1 server effect.
6. Test expire/cancel/checkpoint 7/10 và user route stop.
7. Test cross-account callback không ghi nhầm user B.
8. Checklist permission, notification, privacy, battery/OS quota và process recovery.
9. Kế hoạch 12+ cases có tiêu chí unit/integration/device.

### 37.13. Rubric đánh giá

| Tiêu chí | Dấu hiệu đạt |
|---|---|
| **Phân loại chính xác** | Không dùng periodic/async UI cho công việc thực thi liên tục không phù hợp. |
| **Chọn nền tảng** | Phân biệt Android WorkManager/FGS/UIDT và iOS BGTask/continuation/URLSession. |
| **Độ bền** | Local outbox, submit thất bại không làm mất dữ liệu. |
| **Retry/idempotency** | Không tạo duplicate khi process chết trước local ACK. |
| **Hủy/expiration** | Checkpoint đúng, stop resources, UI không báo Completed giả. |
| **Quyền riêng tư** | Có owner/session/permission guard, không lộ payload nhạy cảm. |
| **Scheduling** | Không cam kết chạy đúng phút; biết quota/background limits. |
| **Kiểm thử** | Fake deterministic + integration/device, có test negative cases. |

## 38. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Gọi coroutine bất đồng bộ là durable background work | Process chết làm mất tác vụ | WorkManager/BGTask hoặc lưu intent và khôi phục. |
| Dùng delay dài để thay scheduler | App suspend/kill, timer mất | Đăng ký với OS scheduler và giữ dữ liệu bền. |
| Coi enqueue thành upload đã hoàn tất | UI báo thành công sai | Chờ ACK authoritative và local commit. |
| Chỉ lưu job trong RAM | Mất ý định sau crash/reboot | Outbox SQLite/Room/Core Data bền vững. |
| Đưa toàn bộ ảnh vào WorkManager Data | Payload lớn, lỗi limit/cost | Truyền jobID/fileRef nhỏ; đọc từ storage. |
| Dùng một unique work name cho mọi report khác nhau | KEEP có thể bỏ yêu cầu mới | Chọn per-report key hoặc worker quét outbox. |
| Nghĩ unique work bảo đảm exactly-once server | Retry vẫn có thể gửi lại | Idempotency key server-side và transaction. |
| Trả Result.success ngay sau khi HTTP request được gửi | Server chưa ACK mà app báo đã sync | Xác nhận ACK và cập nhật repository trước success. |
| Nuốt CancellationException | Work bị stop vẫn làm side effects | Rethrow/hủy cooperative. |
| Retry vô hạn 400/401 không thể sửa | Hao pin/mạng, spam API | Phân loại permanent/needs-login và giới hạn budget. |
| Chỉ retry network IOException mà không backoff | Flood server | Backoff, cap, Retry-After khi có. |
| Quên trường hợp server ACK nhưng client chưa commit | Tạo duplicate report khi retry | Stable key + server dedupe. |
| Cho phép cùng key gắn payload v1/v2 | Conflicting replay | Versioned idempotency key. |
| Ghi checkpoint theo progress UI chưa commit | Resume bỏ sót dữ liệu hoặc file hỏng | Checkpoint từ phần việc đã commit bền vững. |
| Vừa submit BGTask vừa hiện Completed | Task có thể chưa chạy | State Scheduled/Pending riêng. |
| WorkManager initialDelay là thời gian chạy chắc chắn | Hẹn giờ sai | Giải thích mốc đủ điều kiện, OS điều phối. |
| Periodic 15 phút nghĩa chạy đúng mỗi 15 phút | Không đáp ứng SLA | Dùng cho eventual work, không cron. |
| Expedited là quyền bỏ quota | Bị downgrade hoặc trì hoãn | Chọn out-of-quota policy và UI phù hợp. |
| Dùng WorkManager periodic cho audio/GPS liên tục | Stream bị gián đoạn và quá thưa | FGS/API chuyên biệt theo user session. |
| FGS được start khi app đã ở background bất kỳ | Lỗi khởi chạy trên Android mới | Kiểm restrictions/exemptions, khởi phát đúng ngữ cảnh. |
| FGS không có notification/type | Runtime/policy failure | Khai báo và start foreground đúng hạn, đúng loại. |
| Đặt FGS type dataSync cho export nhiều giờ bất kể API | Android mới hạn chế duration | Chia nhỏ, UIDT/mediaProcessing/FGS đúng loại. |
| WorkManager long-running setForeground là vô hạn | Android 16 quota vẫn ảnh hưởng | Check quota, alternative APIs và checkpoint. |
| Dùng UIDT cho auto sync | Không đúng user-initiated semantics | WorkManager/JobScheduler deferred. |
| Dùng shortService cho tác vụ hơn ba phút | Vi phạm timeout | Chọn API theo workload thực. |
| Nghĩ BGProcessingTask chạy liên tục khi user bấm Xuất | OS chọn thời điểm, không bắt đầu ngay | BGContinuedProcessingTask iOS 26+ hoặc workflow tương thích. |
| Nghĩ BGAppRefreshTask luôn chạy mỗi 30 phút | iOS có thể hoãn hoặc không chạy | Foreground refresh + eventual cache. |
| Không khai báo BGTaskScheduler identifier/background mode | Submit/launch lỗi | Info.plist, capabilities, đăng ký launch handler đúng. |
| Quên BGTask expirationHandler | OS hủy, mất checkpoint | Cancel/cleanup nhanh và set completion hợp lệ. |
| Quên gọi setTaskCompleted | OS không nhận kết quả thực | Báo một lần sau success/failure. |
| Gọi setTaskCompleted(true) trước DB commit | UI/OS tưởng thành công | Commit/verify trước khi kết thúc. |
| beginBackgroundTask không end | OS issue/resource cost | end exactly once trên mọi đường. |
| beginBackgroundTask dùng để chạy CPU hàng giờ | Không được OS bảo đảm | BGContinuedProcessingTask/processing được phép hoặc checkpoint. |
| Gọi BGContinuedProcessingTask trên iOS cũ | API unavailable/crash | Availability guard, fallback. |
| BGContinuedProcessingTask được auto-start theo lịch | Sai ngữ nghĩa user action | Chỉ dùng cho explicit foreground user task. |
| Progress được tăng ngẫu nhiên theo thời gian | Mất tin cậy, task có thể bị coi stuck | Báo progress theo công việc đã xử lý. |
| Background URLSession áp cho nén ảnh CPU | Code CPU vẫn bị suspend | Tách processing và network transfer. |
| Background URLSession upload từ Data và mong sống qua process exit | Không đạt contract file-based transfer | Upload from file phù hợp. |
| Thay session identifier mỗi lần launch | Không re-associate được transfer | Dùng một ID bền ổn định, recreate delegate. |
| Coi user force quit giống system kill | Hứa app tự chạy lại sai | Phân biệt hai trạng thái, recover khi user mở lại. |
| Khi đổi tài khoản không guard callback cũ | Data A rơi vào B | originProfileID/generation guard tại DB commit. |
| Dùng scheduler để xin quyền location/health thay user | Truy cập trái permission | Permission/entitlement đúng use case, không lách. |
| Hủy scheduler là undo server operation | Server đã xử lý vẫn tồn tại | Cơ chế nghiệp vụ thu hồi/xóa riêng. |
| Log raw ảnh, tọa độ, health data | Rủi ro riêng tư và tuân thủ | Lưu reason code giảm nhạy cảm. |
| Emulator chạy được thì coi quota/background đúng mọi máy | Behavior khác thiết bị thật | OS/device tests trong môi trường hợp lệ. |
| Không theo dõi lần sync cuối cùng | User không phân biệt cache cũ với mới | lastSuccessfulAt + outbox status + UI. |

## 39. Checklist trước khi phát hành

### 39.1. Phân loại yêu cầu

- [ ] Mỗi job có **owner, business intent, độ khẩn cấp, thời lượng, độ bền, điều kiện dừng**.
- [ ] Tách rõ **UI async**, **deferrable**, **ongoing session**, **short continuation** và **user-initiated transfer/processing**.
- [ ] Không dùng periodic scheduler cho một stream liên tục cần từng giây.
- [ ] Không hứa chạy đúng phút với WorkManager/BGTaskScheduler.
- [ ] Xác định chế độ fallback nếu API mới không có ở deployment target.

### 39.2. Android

- [ ] Worker chỉ nhận ID/metadata nhỏ, đọc payload từ local database/file.
- [ ] Có **OneTimeWorkRequest** phù hợp với constraints và WorkManager unique work policy.
- [ ] Result.success chỉ khi server ACK và local state được commit.
- [ ] Phân loại Result.retry/failure; rethrow CancellationException.
- [ ] Retry budget/backoff/quota và WorkInfo được xử lý minh bạch.
- [ ] PeriodicWorkRequest có chu kỳ hợp lệ và chấp nhận bị hoãn.
- [ ] Expedited work có out-of-quota behavior; không gọi mọi job là urgent.
- [ ] Foreground service đúng type/permission/notification/start restrictions.
- [ ] Với Android 14+, đánh giá UIDT cho transfer do user khởi phát.
- [ ] Với Android 15–16, kiểm timeout/type limits và job quota.
- [ ] WorkerFactory/Hilt/DI thực sự tạo được Worker có repository.
- [ ] Đã test Stop, process death, mạng tắt/bật và server ACK lost.

### 39.3. iOS

- [ ] BGTaskScheduler identifiers trùng code và Info.plist; mode fetch/processing đúng.
- [ ] BGTask registration diễn ra tại app startup, không phụ thuộc một màn UI.
- [ ] Task có expirationHandler và setTaskCompleted sau commit.
- [ ] earliestBeginDate không được quảng cáo là thời điểm chạy chắc chắn.
- [ ] Có refresh/reconcile khi app trở lại foreground nếu scheduler chưa chạy.
- [ ] beginBackgroundTask/endBackgroundTask quản lý token đúng, gia hạn ngắn có giới hạn.
- [ ] iOS/iPadOS 26+ BGContinuedProcessingTask chỉ dùng cho công việc foreground user initiated, có progress/cancel/expiration.
- [ ] Hệ điều hành cũ hơn có phương án thay thế, không gọi API mới không guard.
- [ ] Background URLSession dùng stable session identifier, delegate và file-based upload/download đúng contract.
- [ ] System termination và user force quit được test/phân biệt.
- [ ] Background Modes/entitlement/permission chỉ khai báo khi thực cần.

### 39.4. Dữ liệu và vận hành

- [ ] Biên bản được commit local trước khi UI báo **Đã lưu trên thiết bị**.
- [ ] Outbox có stable jobID/idempotencyKey và trạng thái riêng.
- [ ] Server dedupe/ACK protocol ngăn tác dụng phụ lặp lại.
- [ ] Worker có checkpoint, transaction và crash recovery.
- [ ] Retry có giới hạn, phân biệt lỗi vĩnh viễn, OS interruption và user cancel.
- [ ] Không trộn dữ liệu account A/B khi callback trả muộn.
- [ ] User có quyền dừng/giám sát ongoing task và transfer dài.
- [ ] Notification/Live Activity không lộ payload nhạy cảm không cần thiết.
- [ ] Telemetry lưu reason/time aggregate hợp privacy, không log raw content.
- [ ] Test fake time/OS conditions, test integration DB/network và test device OS behavior.
- [ ] Monitoring có **queue delay, first-run delay, completion latency, retry rate, cancellation/expiration rate và data consistency**.

## 40. Nguồn tài liệu chính thức và lưu ý phiên bản

### 40.1. Android

- [Android Developers — Background tasks overview](https://developer.android.com/develop/background-work/background-tasks): khung chọn asynchronous work, task scheduling, foreground service và alternative APIs.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): cơ chế công việc bền vững và phiên bản thư viện.
- [Android Developers — Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work): OneTime/Periodic/constraints/initialDelay và retry.
- [Android Developers — Persistent work](https://developer.android.com/develop/background-work/background-tasks/persistent): các hướng dẫn scheduler.
- [Android Developers — Support for long-running workers](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/long-running): setForeground, notification và giới hạn JobScheduler.
- [Android Developers — Expedited work](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work#expedited): ưu tiên và quota.
- [Android Developers — Data transfer background task options](https://developer.android.com/develop/background-work/background-tasks/data-transfer-options): phân loại WorkManager, UIDT, FGS và API chuyên dụng.
- [Android Developers — User-initiated data transfers](https://developer.android.com/develop/background-work/background-tasks/uidt): transfer dài, user initiation, notification và API availability.
- [Android Developers — Foreground services](https://developer.android.com/develop/background-work/services/fgs): notification, service types và life cycle.
- [Android Developers — Foreground service changes](https://developer.android.com/develop/background-work/services/fgs/changes): Android 15–16 type/time/quota changes.
- [Android Developers — WorkManager testing](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing): TestDriver và kiểm việc được schedule.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): local source of truth, outbox và retry.

### 40.2. Apple

- [Apple — Background Tasks framework](https://developer.apple.com/documentation/backgroundtasks): BGTaskScheduler và các loại BGTask.
- [Apple — Choosing Background Strategies](https://developer.apple.com/documentation/backgroundtasks/choosing-background-strategies-for-your-app): chọn theo workload/mục đích.
- [Apple — Using background tasks to update your app](https://developer.apple.com/documentation/uikit/using-background-tasks-to-update-your-app): BGAppRefresh/BGProcessing, registration, expiration.
- [Apple — BGAppRefreshTask](https://developer.apple.com/documentation/backgroundtasks/bgapprefreshtask): refresh ngắn.
- [Apple — BGProcessingTask](https://developer.apple.com/documentation/backgroundtasks/bgprocessingtask): maintenance và processing có thể ngắt.
- [Apple — Extending your app background execution time](https://developer.apple.com/documentation/uikit/extending-your-app-s-background-execution-time): beginBackgroundTask/endBackgroundTask.
- [Apple — Performing long-running tasks on iOS and iPadOS](https://developer.apple.com/documentation/backgroundtasks/performing-long-running-tasks-on-ios-and-ipados): BGContinuedProcessingTask (iOS/iPadOS 26+), progress/cancellation.
- [Apple — BGContinuedProcessingTask](https://developer.apple.com/documentation/backgroundtasks/bgcontinuedprocessingtask): đặc tính task chạy tiếp do user khởi phát.
- [Apple — Downloading files in the background](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background): URLSession background configuration, relaunch và upload from file.
- [Apple — URLSessionConfiguration background](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/background%28withidentifier:%29): stable identifier và transfer trong process hệ thống.
- [Apple — WWDC25 Finish tasks in the background](https://developer.apple.com/videos/play/wwdc2025/227/): ví dụ về task tiếp tục xử lý và khuyến nghị thiết kế.

### 40.3. Bảo mật và kiểm thử

- [OWASP Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/): dữ liệu nhạy cảm, background execution và lưu trữ.
- [OWASP Mobile Application Security Testing Guide](https://mas.owasp.org/MASTG/): thực hành kiểm thử mobile.

**Lưu ý 2026:** Android thay đổi nhiều giới hạn theo **OS version lẫn targetSDK**, đặc biệt với foreground service và job quota; iOS/iPadOS 26 bổ sung BGContinuedProcessingTask, không có nghĩa máy đang chạy OS cũ có class đó. Thông số timing và quota còn phụ thuộc điều kiện thiết bị. **Đối chiếu SDK/doc chính thức cho bản build và test vật lý trước khi hứa một SLA chạy nền.** Ví dụ ở bài phục vụ học thuật STEP 4, chưa chạy Gradle/Xcode hoặc vòng Content QA chuyên môn.

## 41. Kết luận

**Trì hoãn, thực thi liên tục và tiếp tục tác vụ sau khi rời ứng dụng là ba loại cam kết khác nhau.** Công việc như đồng bộ bản nháp **có thể đợi**, nên được lưu trong outbox rồi giao cho WorkManager hoặc BGTaskScheduler với constraints, retry/backoff và idempotency. Một hành trình hoặc phiên ghi âm **cần chạy liên tục khi người dùng chủ động bật**, nên dùng foreground service hay API chuyên dụng đúng quyền, có tiến trình, chỉ báo và lệnh Dừng. Một export/tải file **đã bắt đầu nhưng người dùng rời app** cần chọn đúng cơ chế continuation: UIKit gia hạn ngắn cho phần save nhỏ; iOS/iPadOS 26+ BGContinuedProcessingTask cho CPU task user initiated; background URLSession cho HTTP(S) transfer; Android UIDT/FGS hoặc lựa chọn theo OS cho công việc user initiated.

Không API nào biến mobile OS thành server chạy 24/7 theo ý ứng dụng. WorkManager/BGTaskScheduler **không bảo đảm chạy đúng phút**, ongoing task **không vượt quyền/giới hạn nền**, continuation **có thể bị expire, cancel hoặc force quit**, và server ACK **có thể đến trước khi app kịp ghi local**. Thiết kế vững chắc là thiết kế **lưu ý định trước, đặt giới hạn rõ, hỗ trợ chạy lại an toàn, kiểm chứng kết quả nghiệp vụ và cho người dùng kiểm soát tác vụ**. Khi giữ được những ranh giới này, ứng dụng Android và iOS có thể hoạt động offline-first, tiết kiệm pin, bảo vệ quyền riêng tư và truyền đạt trạng thái đáng tin ngay cả khi hệ điều hành quyết định trì hoãn hoặc ngắt công việc.
