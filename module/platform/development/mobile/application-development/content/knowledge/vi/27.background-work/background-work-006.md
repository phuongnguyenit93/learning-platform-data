# Upload hoặc download nền với API hệ thống hỗ trợ

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

1. Phân biệt **lưu file cục bộ**, **xếp lịch**, **chuyển bytes**, **backend xử lý nghiệp vụ** và **xác nhận đã đồng bộ**.
2. Chọn API Android phù hợp giữa **WorkManager**, **JobScheduler user-initiated data transfer (UIDT)** trên Android 14+, foreground service và API tải xuống chuyên biệt.
3. Chọn **background URLSession** trên iOS cho upload/download file khi app suspend, hiểu delegate, identifier, app relaunch và temp file.
4. Tổ chức outbox/inbox, retry, backoff, idempotency, resume/chunk transfer, checksum và atomic install để phục hồi sau gián đoạn.
5. Quản lý điều kiện mạng, nguồn điện, process death, user cancellation, force quit, quyền truy cập file và credentials.
6. Viết skeleton Kotlin/Swift có ownership, cancellation, progress và checkpoint, biết giới hạn của code minh họa.
7. Ngăn trùng attachments, gửi nhầm dữ liệu giữa account/tenant và đánh dấu SYNCED trước server acknowledgement.
8. Lập ma trận test, fault injection, tài liệu kiểm thử thiết bị, bài tập và checklist phát hành.

**Phạm vi:** Chương **Tác vụ nền** trong mô-đun **MOBILE_APPLICATION_DEVELOPMENT**, bao gồm thiết kế, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc, vòng đời, quyền truy cập, lưu ngoại tuyến, tác vụ nền và lựa chọn đa nền tảng khi phù hợp. Không có SPECIAL_NOTE bổ sung.

**Ví dụ xuyên suốt — FieldReports:** Nhân viên An tạo báo cáo R-104 thuộc account A, tenant X; đính kèm ba ảnh 12 MP và video 180 MiB. An muốn tự động upload khi có mạng và chủ động tải một gói hướng dẫn offline 250 MiB. App có thể bị rời foreground, khóa máy, rớt Wi-Fi, hết hạn phiên, bị hệ thống kill hoặc user force quit. Bình đăng nhập sau An trên cùng máy. Các dung lượng và mã là ví dụ học tập, không phải giới hạn nền tảng.

**Nguyên tắc:** Scheduler nhận một yêu cầu **không** có nghĩa công việc đã được chạy. Progress 100% nghĩa bytes có thể đã đi qua transport, **không** có nghĩa backend đã chấp nhận nghiệp vụ hoặc tệp download đã được kiểm tra và cài vào local library.

## 1. Khi upload 100% nhưng server chưa xác nhận

An upload video 180 MiB. Progress đạt 100%; mạng ngắt trước khi app nhận response. Có ít nhất bốn khả năng:

- Server đã nhận đủ bytes và hoàn tất gắn attachment vào R-104.
- Server đã nhận file staging, trả HTTP 202 và còn quét/kiểm tra nội dung.
- Server từ chối account A sửa R-104 (403), dù transport truyền đủ bytes.
- Socket ngắt trước khi server hoàn tất lưu bytes; client chưa thấy outcome.

Nếu client lập tức xóa file nguồn và báo **Đã đồng bộ**, dữ liệu có thể mất. Nếu client retry với operation ID mới, backend có thể tạo hai attachments.

Với download cũng vậy: 250 MiB được tải không đảm bảo package hợp lệ, cùng version, checksum đúng, không phải trang HTML đăng nhập, hoặc đã atomically install vào private storage.

**Phân biệt rõ:** OS scheduled; transport completed; server business acknowledged; local durable commit.

## 2. Hai state machines độc lập

Upload:

~~~mermaid
stateDiagram-v2
    [*] --> STAGED_LOCAL
    STAGED_LOCAL --> PENDING: Outbox commit
    PENDING --> SCHEDULED: OS accepts request
    SCHEDULED --> TRANSFERRING: Worker/session begins
    TRANSFERRING --> SERVER_ACCEPTED: Canonical ACK
    TRANSFERRING --> REMOTE_UNKNOWN: Lost response
    REMOTE_UNKNOWN --> RECONCILING: Query/replay stable ID
    RECONCILING --> SERVER_ACCEPTED: Confirmed
    RECONCILING --> PENDING: Safe retry
    TRANSFERRING --> RETRYABLE: Temporary failure
    RETRYABLE --> PENDING: Backoff
    TRANSFERRING --> REJECTED: Permanent failure
    SERVER_ACCEPTED --> SYNCED: Local confirmation commit
~~~

Download:

~~~text
PENDING_DOWNLOAD
→ DOWNLOADING_PARTIAL
→ BYTES_RECEIVED
→ VERIFYING_DIGEST_VERSION
→ ATOMIC_INSTALL
→ OFFLINE_READY
~~~

Một ứng dụng cần **tách** hai state machines khỏi widget progress. Khi screen bị destroy, local durable operation vẫn tồn tại; khi operation hoàn tất, UI hiện tại sẽ query DB để hiển thị trạng thái.

## 3. Câu hỏi trước khi chọn cơ chế OS

- User trực tiếp bấm bắt đầu hay công việc auto-sync?
- Transfer có thể hoãn hay user cần tiến độ ngay?
- File lớn/tải lâu hay vài KB/giây?
- Chỉ HTTP(S) transfer hay còn việc render/transcode dùng CPU/GPU?
- Có thể giữ file local, operation ID và auth context qua process death?
- Có cần sử dụng downloaded file ngay lập tức?
- Endpoint có support Range, ETag, chunk offset, status query?
- Khi thiết bị offline, dữ liệu phải được giữ thế nào?
- User bấm hủy có nghĩa dừng mạng hay xóa hẳn file?
- OS version và target SDK nào được hỗ trợ?

### 3.1. Ma trận lựa chọn Android và iOS

| Tác vụ | Android | iOS |
| --- | --- | --- |
| Đồng bộ metadata nhỏ có thể hoãn | WorkManager | Foreground sync hoặc BGAppRefreshTask theo cơ hội |
| Auto-upload ảnh từ outbox | WorkManager + file streaming | Background URLSession từ file khi cần tiếp tục sau suspend |
| User bấm upload video lớn | UIDT trên API 34+ khi đúng điều kiện | Background URLSession file upload |
| User bấm download gói 250 MiB | UIDT trên API 34+ | Background URLSession download |
| Chuyển đổi định dạng media trước upload | Media processing/worker với quota phù hợp | AVFoundation/BackgroundTasks cho xử lý; URLSession cho transfer |
| Đồng bộ lặp theo điều kiện | WorkManager periodic/one-time | BGTaskScheduler, không có cron chính xác |
| Gửi tệp qua BLE/USB | API thiết bị/chế độ nền riêng | CoreBluetooth/ExternalAccessory, không phải HTTP upload |
| Deadline server trước 18:00 dù phone offline | Backend phải chịu trách nhiệm, UI báo chưa nhận | Backend phải chịu trách nhiệm, UI báo chưa nhận |

**Không có phép ghép API một-một giữa hai OS.** Android chạy worker trong giới hạn hệ thống; iOS background URLSession có daemon phụ trách HTTP(S) transfer khi app không chạy.

## 4. Cây quyết định

~~~mermaid
flowchart TD
    A["Cần chuyển dữ liệu nền"] --> K{"HTTP(S) file transfer?"}
    K -- "Không" --> D["Tách processing/device-specific work"]
    K -- "Có" --> O{"Android hay iOS?"}
    O -- "Android" --> U{"User khởi tạo transfer dài?"}
    U -- "Có, API 34+, eligible" --> UIDT["UIDT JobScheduler + notification"]
    U -- "Không, có thể hoãn" --> WM["WorkManager + constraints"]
    U -- "FGS thật sự cần thiết" --> FG["FGS đúng type, limits"]
    O -- "iOS" --> S{"File local bền vững?"}
    S -- "Chưa" --> COPY["Copy/validate vào private storage"]
    COPY --> URL["Background URLSession + delegate"]
    S -- "Có" --> URL
    UIDT --> REG["Durable transfer registry"]
    WM --> REG
    FG --> REG
    URL --> REG
    REG --> ACK["Backend idempotency/AuthZ/ACK"]
~~~

Việc kết hợp cơ chế là hợp lý: Worker có thể chuẩn bị file nén, rồi dùng transfer framework tương ứng. Nhưng không để hai worker cùng upload một operation do thiếu claim/lease trong DB.

## 5. WorkManager cho auto-sync có thể trì hoãn

WorkManager là lựa chọn Android phổ biến cho:

- Đồng bộ metadata hoặc attachments nhỏ thành batch;
- Công việc có network/charging/battery/storage constraints;
- Job cần tồn tại qua process death;
- Retry khi mạng lỗi;
- Tác vụ không yêu cầu bắt đầu chính xác lúc user chạm nút;
- Công việc định kỳ **xấp xỉ**, không deadline thời gian thực.

WorkManager hỗ trợ OneTimeWorkRequest, PeriodicWorkRequest, UniqueWork, WorkInfo và CoroutineWorker. Nó có thể stop Worker rồi retry, nên **Worker phải có thể chạy lại an toàn**. Không dùng coroutine sleep/poll vô hạn để chờ Internet; đặt network constraint.

### 5.1. Những giới hạn quan trọng

- Expedited work có quota, không biến WorkManager thành transfer daemon không giới hạn.
- Long-running Workers dùng foreground service nhưng vẫn có JobScheduler quotas, nhất là Android 16.
- Một Worker có thể kết thúc thành công một batch nhưng outbox còn item chờ; UI không được đánh dấu toàn bộ report SYNCED.
- UniqueWork chống enqueue trùng ở WorkManager chain, không chống foreground uploader/UIDT chạy cùng operation.
- Nếu WorkManager Data chứa raw media bytes/tokens, app vừa vượt giới hạn Data vừa tăng nguy cơ rò dữ liệu.

## 6. Android manifest, URI, network constraints

Khi chỉ dùng HTTP(S), app cần INTERNET; ACCESS_NETWORK_STATE hữu ích khi đọc network state. Không xin toàn quyền đọc ảnh chỉ vì upload một ảnh đã được chọn qua Android Photo Picker/SAF.

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission
        android:name="android.permission.INTERNET" />
    <uses-permission
        android:name="android.permission.ACCESS_NETWORK_STATE" />
    <application android:label="FieldReports">
        <!-- WorkManager/JobService/FGS components
             theo API thực sự được dùng -->
    </application>
</manifest>
~~~

Nếu source từ content URI, copy vào app-private storage khi URI còn quyền. Không đổi uri.path thành File(path) và giả định đó là đường dẫn thực. File local phải còn khi Worker/UIDT bắt đầu sau vài giờ.

NetworkType.CONNECTED không đảm bảo request HTTP tới server thành công (DNS, captive portal, auth, TLS, proxy, server downtime có thể lỗi). UNMETERED constraint là chính sách tiết kiệm dữ liệu, không mặc định Wi-Fi luôn không tính phí.

## 7. Kotlin: enqueue một unique sync batch

~~~kotlin
import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

fun enqueueAutoUpload(
    context: Context,
    ownerAccountId: String,
    tenantId: String
) {
    val constraints = Constraints.Builder()
        .setRequiredNetworkType(NetworkType.CONNECTED)
        .build()

    val request = OneTimeWorkRequestBuilder<
        AttachmentOutboxWorker
    >()
        .setConstraints(constraints)
        .setBackoffCriteria(
            BackoffPolicy.EXPONENTIAL,
            30L,
            TimeUnit.SECONDS
        )
        .setInputData(
            workDataOf(
                "ownerAccountId" to ownerAccountId,
                "tenantId" to tenantId
            )
        )
        .build()

    WorkManager.getInstance(context).enqueueUniqueWork(
        "upload:$ownerAccountId:$tenantId",
        ExistingWorkPolicy.KEEP,
        request
    )
}
~~~

**Đây là code scheduling, chưa định nghĩa AttachmentOutboxWorker.** Mỗi queued work tham chiếu DB operation IDs, không đẩy file bytes/token vào WorkManager Data.

### 7.1. KEEP không đồng nghĩa sẽ luôn xử lý item mới

Khi Worker đang drain queue, một ảnh được thêm ngay sau query cuối. ExistingWorkPolicy.KEEP có thể bỏ qua enqueue request mới; nếu Worker kết thúc trước khi thấy ảnh đó, cần cơ chế re-enqueue khi còn pending hoặc tự drain lặp có giới hạn. Không cần tạo một WorkRequest cho mỗi ảnh, nhưng phải đảm bảo mọi pending item còn cơ hội được xử lý.

## 8. CoroutineWorker: xử lý batch và checkpoint

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import kotlinx.coroutines.CancellationException

class AttachmentOutboxWorker(
    context: Context,
    params: WorkerParameters,
    private val repository: OutboxRepository,
    private val uploader: FileUploader
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val accountId =
            inputData.getString("ownerAccountId")
                ?: return Result.failure()
        val tenantId =
            inputData.getString("tenantId")
                ?: return Result.failure()

        val batch = repository.claimBatch(
            accountId, tenantId,
            maxItems = 4,
            leaseOwner = id.toString()
        )

        try {
            for ((index, operation) in batch.withIndex()) {
                if (isStopped) return Result.retry()

                val outcome = uploader.uploadFile(
                    operation.fileRef,
                    operation.stableOperationId,
                    operation.ownerAccountId
                )
                repository.saveOutcome(
                    operation.id,
                    outcome
                )
                setProgress(
                    workDataOf(
                        "completed" to index + 1,
                        "total" to batch.size
                    )
                )
            }
            return Result.success()
        } catch (error: CancellationException) {
            throw error
        } catch (error: RetryableTransferException) {
            return Result.retry()
        } finally {
            repository.releaseLeasesOwnedBy(id.toString())
        }
    }
}
~~~

**Hạn chế rõ ràng:**

- Đây là skeleton minh họa; OutboxRepository, FileUploader, RetryableTransferException cần triển khai.
- Constructor có injected dependencies cần WorkerFactory/Hilt; WorkManager mặc định chỉ tạo Worker có Context và WorkerParameters.
- claimBatch phải atomic, có lease expiry để recover khi process bị kill trước finally.
- HTTP 403/413/422 không được retry như 408/429/5xx.
- Cancellation không chứng minh server chưa nhận file.
- Result.success chỉ báo batch scheduling hoàn tất, không chứng minh mọi item trong report đã server-confirmed.
- Retry giữ operation ID và file snapshot không đổi.
- Đồng bộ outbox foreground/UIDT phải dùng chung claim rules để chống upload song song.

## 9. Android 14+: user-initiated data transfer job

Android 14 (API 34) bổ sung **JobScheduler UIDT** cho truyền dữ liệu dài do **người dùng chủ động bắt đầu**, cần progress/notification và không muốn transfer bị gián đoạn tùy tiện.

Điều kiện:

- App đang visible hoặc thuộc ngoại lệ OS cho phép khi schedule;
- Job thực sự được user khởi tạo, không phải auto-sync qua đêm;
- Manifest có RUN_USER_INITIATED_JOBS và JobService với BIND_JOB_SERVICE;
- JobInfo.setUserInitiated(true), network constraints và payload estimate;
- JobService thực hiện việc async, dùng setNotification và jobFinished;
- User có thể dừng, OS vẫn có thể dừng vì health/network/thermal/low memory.

UIDT miễn một số ordinary job quotas nhưng không hứa chạy vô hạn hoặc không thể bị dừng.

### 9.1. Vì sao không đổi toàn bộ WorkManager thành UIDT?

WorkManager vẫn phù hợp nếu transfer ngắn, interruptible, có thể hoãn, không được user trực tiếp khởi tạo và không cần notification tiến độ liên tục. UIDT không phải cách lách nền tảng để âm thầm đồng bộ mỗi phút.

## 10. Kotlin: manifest và schedule UIDT trên API 34+

~~~xml
<uses-permission
    android:name="android.permission.RUN_USER_INITIATED_JOBS" />
<application>
    <service
        android:name=".transfer.UserTransferJobService"
        android:permission="android.permission.BIND_JOB_SERVICE"
        android:exported="false" />
</application>
~~~

~~~kotlin
import android.app.job.JobInfo
import android.app.job.JobScheduler
import android.content.ComponentName
import android.content.Context
import android.os.Build
import androidx.annotation.RequiresApi

@RequiresApi(Build.VERSION_CODES.UPSIDE_DOWN_CAKE)
fun scheduleUserDownload(
    context: Context,
    jobId: Int,
    estimateDownloadBytes: Long
): Boolean {
    val service = ComponentName(
        context,
        UserTransferJobService::class.java
    )
    val jobInfo = JobInfo.Builder(jobId, service)
        .setUserInitiated(true)
        .setRequiredNetworkType(
            JobInfo.NETWORK_TYPE_ANY
        )
        .setEstimatedNetworkBytes(
            estimateDownloadBytes,
            JobInfo.NETWORK_BYTES_UNKNOWN
        )
        .build()

    val scheduler =
        context.getSystemService(JobScheduler::class.java)
    return scheduler.schedule(jobInfo) ==
        JobScheduler.RESULT_SUCCESS
}
~~~

**Chỉ gọi khi điều kiện schedule UIDT được thỏa**, thường từ UI mà user vừa thao tác. jobId cần mapping durable tới operation; không suy từ filename hoặc tái sử dụng ID khi job cũ chưa kết thúc. Dùng API version check cho thiết bị dưới Android 14 và fallback WorkManager/foreground worker hợp lệ. Estimate bytes chỉ là ước tính, không phải số được server xác nhận.

### 10.1. JobService và notification

~~~kotlin
import android.app.job.JobParameters
import android.app.job.JobService

class UserTransferJobService : JobService() {
    override fun onStartJob(
        params: JobParameters
    ): Boolean {
        // Production: map jobId -> durable operation,
        // setNotification(params, id, notification,
        // policy), start async I/O, checkpoint và
        // gọi jobFinished(params, reschedule) khi xong.
        return true
    }

    override fun onStopJob(
        params: JobParameters
    ): Boolean {
        // Cancel worker + persist checkpoint
        // NẾU callback này được gọi.
        return true
    }
}
~~~

Mã chỉ minh họa hình dạng JobService, **không phải mã production**: nếu onStartJob trả true mà không thực sự launch work, setNotification và jobFinished thì job bị kẹt. Cần notification channel/progress, scope có cancellation, stop reasons và recovery.

**Quan trọng:** Người dùng nhấn Stop UIDT từ Task Manager có thể khiến process **bị kill ngay, onStopJob không chạy**. Vì vậy checkpoint phải được lưu trong quá trình transfer, không chỉ ở stop handler.

## 11. Android 15–16: giới hạn foreground service và job quota

Một foreground service (FGS) có thể giúp công việc quan trọng đang hoạt động với notification, nhưng **không** cho phép app chạy mãi:

- Cần service type, permission, notification và start eligibility đúng Android version/target SDK.
- Android 15 áp giới hạn thời gian cho một số loại service như dataSync/mediaProcessing trong trường hợp áp dụng.
- Android 16 có job runtime quota ngay cả với một số jobs bắt đầu từ foreground service, gồm WorkManager long-running workers.
- User có thể bấm Stop trong Task Manager; process có thể chết trước callback dọn dẹp.
- Các background start restrictions khiến app không được tự tạo foreground service lúc nào cũng được.

Khi người dùng chủ động bắt đầu transfer dài trên Android 14+, cân nhắc UIDT. Với auto-sync ngắn/interruptible, dùng WorkManager. Không dùng FGS giả để poll server mỗi 10 giây hoặc giữ máy không ngủ.

### 11.1. Notification không phải giấy phép chạy vô hạn

Notification giúp người dùng biết công việc đang chạy, có progress và cancel phù hợp. Việc hiển thị notification không vô hiệu hóa giới hạn hệ thống, nhiệt độ, pin, quota hoặc deadline.

## 12. Android DownloadManager: API hệ thống nhưng không dùng mù quáng

DownloadManager hỗ trợ một số tác vụ HTTP download và notification/status do hệ thống quản lý. Nó có thể phù hợp với tệp thông thường, nhưng FieldReports có gói offline riêng theo tenant nên cần cân nhắc:

- Tệp có thể truy cập qua token ngắn hạn hay signed URL?
- Destination có lộ file nhạy cảm ra shared Downloads không?
- App cần kiểm tra checksum, content signature, version, owner không?
- Có yêu cầu download resumable và encryption chuyên biệt không?
- Hệ thống/target có áp job quota hoặc network restrictions không?
- App có thể cài package offline atomically sau khi tải về không?

Không coi DownloadManager là cách bỏ qua mọi Android 16 job quota. Nếu cần account-scoped private file validation và state machine riêng, WorkManager hoặc UIDT với file streaming có thể phù hợp hơn.

## 13. Staging file trước khi enqueue công việc

**Upload:**

~~~text
Camera / Photo Picker / SAF
→ stream-copy vào app-private staging (bounded bytes)
→ validate format, size, EXIF, ownership
→ tạo immutable file snapshot + stable operation ID
→ local DB transaction: attachment + outbox
→ enqueue OS transfer job
→ giữ file đến khi cleanup an toàn
~~~

**Download:**

~~~text
Chọn gói offline và version
→ DB download operation (owner + expected digest)
→ OS transfer tới temporary/quarantine file
→ kiểm tra size, signature, checksum, ETag
→ atomic move vào private offline directory
→ DB transaction ghi package ready
→ UI hiển thị OFFLINE_READY
~~~

Không lưu raw video bytes trong WorkManager Data/UserDefaults. Content URI/PhotosPicker temporary URL có thể mất quyền; nhập vào private file trước khi thực hiện background upload lâu dài.

### 13.1. File rename và database commit không cùng một transaction

Nếu process chết sau khi move file thành final path nhưng trước khi DB insert, file mồ côi vẫn còn. Thiết kế staging journal, orphan cleanup và recovery scan dựa trên operation ID; không xóa file có active uploader hoặc pending report. Ghi checksum/version khi cần xác minh.

### 13.2. Payload phải ổn định cho cùng identity

Nếu user sửa video sau lần upload đầu, không retry cùng operation ID với bytes mới. Tạo revision và operation mới; old attempt vẫn phải reconcile với kết quả server nếu outcome unknown.

## 14. iOS: background URLSession khác BGTaskScheduler

Background URLSession là cơ chế hệ thống cho HTTP(S) upload/download file khi app suspend hoặc bị OS terminate. Hệ thống thực hiện transfer trong tiến trình riêng và giao delegate events khi thích hợp.

BGTaskScheduler là lịch giao **cửa sổ CPU** để app thực hiện công việc theo cơ hội, không tự truyền một video 180 MiB. Một BGProcessingTask có thể nén file trước, nhưng để upload dài thường nên dùng URLSession background transfer.

### 14.1. Khả năng và hạn chế

- Dùng một stable background session identifier, thường số sessions rất ít.
- URLSession phải có delegate cho event delivery.
- File-backed upload tasks có background continuation; Data/InputStream upload không có cùng bảo đảm khi app thoát.
- Hệ thống hỗ trợ HTTP/HTTPS, không tuỳ ý dùng custom network protocol.
- OS có thể trì hoãn theo network, năng lượng và rate limiter.
- Khi iOS tự terminate app, transfer có thể tiếp tục và OS relaunch để giao events.
- Khi user force quit, Apple nêu các transfers bị cancel, app không được tự relaunch như system termination.
- UploadTask hoàn tất không đồng nghĩa server business record đã finalize.

## 15. Swift: tạo một background URLSession ổn định

~~~swift
import Foundation

final class MediaTransferCoordinator:
    NSObject,
    URLSessionDelegate,
    URLSessionTaskDelegate,
    URLSessionDownloadDelegate {

    static let shared = MediaTransferCoordinator()
    static let sessionID =
        "com.example.fieldreports.files.v1"

    private lazy var session: URLSession = {
        let configuration =
            URLSessionConfiguration.background(
                withIdentifier: Self.sessionID
            )
        configuration.sessionSendsLaunchEvents = true
        configuration.isDiscretionary = false

        return URLSession(
            configuration: configuration,
            delegate: self,
            delegateQueue: nil
        )
    }()

    private override init() {
        super.init()
    }

    func reconnectAtLaunch() {
        _ = session
    }

    func prepareDownload(
        remoteURL: URL,
        operationID: String
    ) -> URLSessionDownloadTask {
        let task = session.downloadTask(with: remoteURL)
        // Production: persist task ID -> operation/account
        // + expected digest/version BEFORE resume.
        return task
    }

    func urlSession(
        _ session: URLSession,
        downloadTask: URLSessionDownloadTask,
        didFinishDownloadingTo location: URL
    ) {
        // Validate/move temporary file sang staging
        // trước khi callback kết thúc.
    }
}
~~~

**Đây là skeleton:** chưa persist mapping, chưa resume, chưa xử lý HTTP response, local file install hay callback re-association. Production phải thực hiện đầy đủ. Việc return task để caller persist mapping trước resume là chủ ý.

### 15.1. Vì sao không tạo session ngẫu nhiên mỗi lần bấm download?

iOS dùng session identifier để kết nối background events vào session khi app được relaunched. Nếu tạo mỗi lần một UUID và không lưu lại, app không biết dùng identifier nào để khôi phục, dẫn tới thất lạc callbacks. Dùng một hoặc một số ít identifiers cố định và mapping nhiều tasks trong DB.

## 16. Swift: upload bằng file URL, không Data

~~~swift
import Foundation

extension MediaTransferCoordinator {
    func prepareUpload(
        sourceFile: URL,
        endpoint: URL,
        stableOperationID: String
    ) -> URLSessionUploadTask {
        var request = URLRequest(url: endpoint)
        request.httpMethod = "PUT"
        request.setValue(
            "application/octet-stream",
            forHTTPHeaderField: "Content-Type"
        )
        request.setValue(
            stableOperationID,
            forHTTPHeaderField: "Idempotency-Key"
        )

        let task = session.uploadTask(
            with: request,
            fromFile: sourceFile
        )
        // Production: persist task.taskIdentifier,
        // source immutable file, owner and operation
        // before task.resume().
        return task
    }
}
~~~

**Mẫu giả định cùng file Swift với class trên để extension truy cập private session;** hoặc chuyển method vào class nếu khác file. Cần auth, retry, redirect policy, task mapping, background events và backend status query. Header Idempotency-Key chỉ có hiệu lực nếu server thực sự hỗ trợ contract.

### 16.1. Multipart body lớn cũng nên file-backed

Nếu endpoint bắt multipart/form-data, không dựng toàn body 180 MiB vào Data RAM chỉ để thêm boundary. Có thể tạo một file body bền vững chứa multipart envelope và media, sau đó uploadTask(fromFile:) theo hợp đồng server; dọn file khi không còn active tasks.

## 17. iOS: download file tạm phải được di chuyển ngay

Delegate downloadTask:didFinishDownloadingTo: nhận temporary location có thời hạn. Nếu muốn dùng lâu, copy/move sang private staging **trong callback**, không giữ URL rồi đợi SwiftUI view đọc vào ngày hôm sau.

~~~swift
import Foundation

func stageCompletedDownload(
    tempURL: URL,
    stagedURL: URL
) throws {
    let fm = FileManager.default
    try fm.createDirectory(
        at: stagedURL.deletingLastPathComponent(),
        withIntermediateDirectories: true
    )
    // stagedURL do app tự sinh, chưa tồn tại.
    try fm.moveItem(at: tempURL, to: stagedURL)
}
~~~

**Chưa đủ để đánh dấu OFFLINE_READY.** Cần HTTP status, expected length, checksum/signature, content type, owner/tenant, ETag/version và atomic install + local DB commit. Nếu download thực ra là HTML login page dù status 200, format validation phải chặn.

### 17.1. HTTP response success không đồng nghĩa domain success

URLSessionTaskDelegate.didCompleteWithError có thể nhận error nil kể cả khi server trả HTTP 403/404/429/500; vì vậy phải kiểm tra HTTPURLResponse.statusCode. Với upload trả HTTP 202, lưu REMOTE_PENDING và theo dõi server finalize, không đánh dấu SYNCED.

## 18. AppDelegate và background URLSession relaunch

Khi iOS được hệ thống yêu cầu xử lý background session events, application delegate có thể nhận:

~~~swift
import UIKit

extension FieldReportsAppDelegate {
    func application(
        _ application: UIApplication,
        handleEventsForBackgroundURLSession identifier:
            String,
        completionHandler: @escaping () -> Void
    ) {
        // App registry phải lưu completion handler,
        // recreate session với đúng identifier,
        // resolve persistent task mapping.
        BackgroundTransferRegistry.shared.attach(
            identifier: identifier,
            completion: completionHandler
        )
    }
}
~~~

FieldReportsAppDelegate và BackgroundTransferRegistry là các thành phần cần triển khai, không tồn tại trong SDK. Khi delegate nhận urlSessionDidFinishEvents(forBackgroundURLSession:), gọi completion handler của application delegate **đúng một lần** sau khi đã xử lý events, thường dispatch trên main queue.

**Không gọi completion ngay khi OS vừa wake**, cũng không giữ closure vô thời hạn. Một session delegate có thể được dùng để ghi progress và cập nhật persistent state mà không phải giữ SwiftUI View còn sống.

## 19. Progress, cancellation và resume trên iOS

Progress của transfer trên iOS có thể được truyền qua:

- URLSessionTaskDelegate.didSendBodyData: số bytes upload đã chuyển qua transport.
- URLSessionDownloadDelegate.didWriteData: số bytes download đã ghi.
- URLSessionTask.countOfBytesSent/countOfBytesReceived hoặc progress theo API phù hợp.
- Persistent transfer registry giữ state/progress coarse-grained để UI đọc sau relaunch.

~~~swift
import Foundation

extension MediaTransferCoordinator {
    func urlSession(
        _ session: URLSession,
        task: URLSessionTask,
        didSendBodyData bytesSent: Int64,
        totalBytesSent: Int64,
        totalBytesExpectedToSend: Int64
    ) {
        // task.taskIdentifier → operation/account từ DB.
        // Cập nhật progress có throttle, không log bytes/raw URL.
    }

    func urlSession(
        _ session: URLSession,
        downloadTask: URLSessionDownloadTask,
        didWriteData bytesWritten: Int64,
        totalBytesWritten: Int64,
        totalBytesExpectedToWrite: Int64
    ) {
        // Progress mạng, CHƯA phải OFFLINE_READY.
    }
}
~~~

Tổng bytes có thể không biết trước, thay đổi do redirect/compression hoặc không phản ánh bước server processing. Vì vậy progress UI có thể phải phân giai đoạn “Đang truyền” rồi “Đang xác minh”, không cố hiển thị 100% như đã hoàn tất nghiệp vụ.

### 19.1. Pause download và resume data

Một số URLSessionDownloadTask có thể được hủy bằng cancel(byProducingResumeData:) rồi resume qua downloadTask(withResumeData:) nếu server, URL và resume data còn phù hợp.

Không mặc định resume data luôn hợp lệ hoặc sống qua mọi OS/version change. Nếu resume không được, hãy bắt đầu download mới, dọn partial an toàn và cập nhật progress trung thực. **Upload không có cơ chế offset resume tự động giống download** chỉ nhờ dùng background URLSession.

### 19.2. Cancel request không chứng minh server chưa commit

User cancel upload sau 95% có thể đã có server-side effect. Đối với idempotent upload/finalize, khi reconnect vẫn cần hỏi operation status trước khi cho user “xóa vĩnh viễn” hoặc gửi lần mới.

## 20. HTTP Range, ETag và cách download tiếp đúng

Một server hỗ trợ byte ranges có thể trả:

~~~http
GET /packages/guide-v7.bin HTTP/1.1
Range: bytes=10485760-
If-Range: "guide-v7-strong-etag"
~~~

Phản hồi hợp lệ cho phần còn lại:

~~~http
HTTP/1.1 206 Partial Content
Content-Range: bytes 10485760-52428799/52428800
ETag: "guide-v7-strong-etag"
~~~

Client chỉ append nếu:

1. Response thực sự là 206.
2. Content-Range start đúng offset đang giữ.
3. Validator/ETag khớp phiên bản, hoặc cơ chế phiên bản khác bảo đảm không đổi.
4. Bytes được ghi đúng vị trí, file length và quota không vượt.
5. Cuối cùng tính checksum **toàn file** trước atomic install.

### 20.1. Nếu server trả 200 dù có Range

Có thể server bỏ qua Range hoặc tài nguyên đổi version. **Không append toàn bộ response 200 sau partial bytes.** Bỏ/truncate partial theo policy và bắt đầu ghi file đầy đủ từ offset 0, sau đó verify digest.

### 20.2. HTTP 416

416 Range Not Satisfiable có thể nghĩa offset không hợp lệ hoặc đã bằng kích thước hiện tại. Query metadata/version, kiểm tra file length/checksum; nếu không chắc chắn, restart theo contract. Không coi 416 là “tải thành công” theo mặc định.

### 20.3. Compression và Range

Nếu server tự động nén HTTP response, offset có thể không còn tương ứng decoded file bytes. Hợp đồng Range nên nêu rõ representation, Content-Encoding và cách tính ETag/checksum. Không nối các segments của hai phiên bản gói offline khác nhau.

## 21. Upload chia chunk/resumable: hợp đồng của backend

Không có một header HTTP phổ thông có thể biến mọi POST upload thành resumable. Các chiến lược thường gặp:

- **Tus protocol** với upload resource và Upload-Offset theo hợp đồng.
- **Cloud multipart upload** của nhà cung cấp với upload session/part number/finalize.
- **Custom backend session**: tạo session, PUT/PATCH từng chunk với offset/hash, query progress, finalize.

Ví dụ hợp đồng giả định cho FieldReports:

~~~text
POST /upload-sessions
  → { sessionId, operationId, chunkSize, expiresAt }

GET /upload-sessions/{sessionId}
  → { committedOffset, expectedFingerprint }

PUT /upload-sessions/{sessionId}/chunks/{chunkIndex}
  → server ACK chunk hash/index

POST /upload-sessions/{sessionId}/finalize
  → { attachmentId, reportId, canonicalStatus }
~~~

**Đây là API giả định để giải thích; không phải chuẩn universal.** Với AWS S3 hoặc tus, dùng đúng giao thức của hệ thống đó. Không giả định ETag của một multipart part luôn là MD5 của file gốc.

### 21.1. Không đo progress theo bytes đã ghi vào socket

Nếu client đã gửi 100 MiB nhưng server mới ACK 80 MiB, offset resume an toàn dựa vào **server committedOffset**, không dựa vào bộ đếm bytesSent ở thiết bị.

### 21.2. Chunk size và disk quota

Chọn chunk size theo latency, overhead và băng thông. Chunk quá nhỏ làm nhiều round trips, chunk quá lớn khiến retry tốn bytes. Với iOS background URLSession nếu cần upload một chunk, **file-backed chunk upload** là một lựa chọn: tạo file chunk bền vững, enqueue uploadTask(fromFile:), và chỉ dọn chunk khi server ACK theo contract.

### 21.3. Finalize phải idempotent

Tải đủ chunks nhưng response finalize bị mất là một tình huống REMOTE_UNKNOWN. Query operation/session status và retry finalize cùng identity; không mở upload session mới rồi tạo duplicate attachment.

## 22. Integrity: bytes đúng, version đúng và file an toàn

Một download không nên OFFLINE_READY chỉ vì HTTP 2xx. Kiểm tra:

- HTTP status phù hợp 200/206 theo giao thức.
- Content length/committed bytes và quota.
- MIME/type và magic bytes, không chỉ phần mở rộng.
- SHA-256 hoặc digest do manifest đáng tin cung cấp.
- ETag/version tương ứng resource đã yêu cầu.
- Chữ ký số nếu gói offline có yêu cầu bảo vệ nguồn gốc.
- Giới hạn decompression khi giải ZIP hoặc ảnh.
- Chủ sở hữu account/tenant và backend authorization.

### 22.1. Kotlin: hash file theo stream, không readBytes

~~~kotlin
import java.io.File
import java.security.MessageDigest

fun sha256Hex(file: File): String {
    val digest = MessageDigest.getInstance("SHA-256")
    file.inputStream().use { input ->
        val buffer = ByteArray(64 * 1024)
        while (true) {
            val count = input.read(buffer)
            if (count < 0) break
            digest.update(buffer, 0, count)
        }
    }
    return digest.digest().joinToString("") {
        "%02x".format(it.toInt() and 255)
    }
}
~~~

Đây là hashing, không phải xác thực nguồn gốc tệp: digest mong đợi phải đến từ **nguồn đáng tin** (ví dụ manifest được ký/xác minh). Nếu attacker có thể thay file lẫn digest, SHA-256 tự nó không bảo đảm authenticity.

### 22.2. Streaming và nguyên tắc atomic install

Sau khi file tạm được validate, di chuyển vào private final path. Lưu DB record có content hash, version và trạng thái OFFLINE_READY. Filesystem rename và local DB commit có thể bị ngắt riêng, nên cần install journal/recovery để không có package “ready” nhưng file thiếu hoặc file đã có mà DB không nhận.

## 23. HTTP và lỗi ứng dụng: không dùng một nhánh retry cho mọi thứ

| Lỗi/kết quả | Cách xử lý |
| --- | --- |
| 200/201 + canonical attachment result | Verify và local commit SYNCED |
| 202 accepted/pending processing | Lưu REMOTE_PENDING; reconcile sau |
| 204 không có body | Chỉ success nếu contract đủ bằng chứng |
| 206 download partial | Kiểm tra Content-Range/start/ETag |
| 301/302/307/308 | Kiểm tra redirect policy, TLS, auth headers, host |
| 400 invalid payload | Không retry vô hạn |
| 401 auth expired | Refresh đúng account, hoặc chờ re-auth |
| 403 forbidden | Dừng upload; không đổi owner |
| 404 not found | Phân biệt resource missing và upload session expired |
| 409 conflict | Phân biệt in-progress, idempotency replay, version conflict |
| 412 ETag mismatch | Revalidate resource/version, không append bừa |
| 413 too large | User chọn file khác/nén có chính sách |
| 416 invalid range | Reconcile offset/size |
| 422 validation/fingerprint mismatch | Không replay payload khác cùng key |
| 429 rate limited | Tôn trọng Retry-After/backoff |
| 5xx | Transient có giới hạn; server outcome có thể unknown |
| Connection reset/timeout | Không suy server chưa commit |
| DNS/TLS/certificate error | Không tắt TLS validation để retry thành công |

**Cùng một lỗi transport có thể mang hai kết quả nghiệp vụ khác nhau.** Với upload response lost, REMOTE_UNKNOWN là trạng thái an toàn hơn kết luận FAILURE chắc chắn.

## 24. Authentication và authorization khi background transfer

Một transfer có thể được enqueue lúc user đã đăng nhập, nhưng đến khi hệ thống thực hiện thì:

- Access token đã hết hạn.
- Refresh token bị revoke.
- Account A đã logout và account B login.
- Quyền report R-104 đã đổi.
- Signed upload/download URL hết hạn.
- Thiết bị khóa nên Keychain entry/file không thể đọc theo Data Protection class.
- Remote download package đã đổi phiên bản.

**Không bao giờ dùng token account đang hiển thị để xử lý operation cũ.** Mỗi operation lưu ownerAccountId, tenantId, reportId, operationId và credential policy (không lưu token plaintext trong operation row).

### 24.1. Khi cần re-auth

1. Đọc owner của operation trong DB.
2. Kiểm tra session/credential tồn tại và còn hợp lệ đúng owner.
3. Nếu có thể refresh token an toàn, thực hiện qua credential store đúng account.
4. Nếu cần UI re-auth, chuyển WAITING_FOR_AUTH, giữ file và thông báo có thể tiếp tục khi user quay lại.
5. Không cho transfer A đi tiếp bằng token B.
6. Backend luôn xác thực principal và tài nguyên, độc lập với việc iOS/Android đã cho transfer chạy.

### 24.2. Redirect/signed URL và nguy cơ rò token

Không tự gửi Authorization header tới host redirect bất kỳ; dùng secure redirect policy và endpoint allowlist. Log HTTP URL có thể chứa signed query token — tránh ghi nguyên URL/signed URL vào analytics. Với upload có pre-signed URL, thời hạn sống phải đủ cho lịch hệ thống **hoặc** có cơ chế reissue URL khi transfer được giao trễ.

## 25. Account switching, logout và data protection

FieldReports có hai người dùng trên một thiết bị:

- **An (A/X)** upload file thuộc R-104.
- **Bình (B/Y)** đăng nhập khi transfer của An đang pending.

Cần giữ bất biến:

| Thành phần | Quy tắc |
| --- | --- |
| DB outbox | Operation owner A/X bất biến |
| Cache/thumbnail | Không hiện ảnh A trong giao diện B |
| Background worker | Chỉ claim công việc khi owner/credential policy hợp lệ |
| URLSession task | Persistent mapping task ID → A/X/operation |
| Server | Kiểm tra tenant/resource AuthZ |
| File staging | Private, có file protection và retention |
| Logout | Tiếp tục/cancel/pause theo privacy policy rõ |
| Response trễ | Không render/commit vào UI session B |

Đừng tự xóa file A chỉ vì network request bị hủy khi logout, trừ khi product đã định nghĩa user muốn xóa dữ liệu và remote effects được reconcile. Đừng tự tiếp tục upload A sau logout nếu business policy yêu cầu dừng và xóa credentials. **Không hạ cấp Data Protection để worker chạy bất chấp thiết bị khóa**; thay bằng trạng thái WAITING_FOR_UNLOCK hoặc WAITING_FOR_AUTH.

## 26. Retry/backoff có giới hạn

Nguyên tắc:

1. Dùng stable operation ID cho cùng logical upload/download.
2. Giữ immutable payload snapshot và expected digest.
3. Exponential backoff có jitter; tôn trọng Retry-After nếu hợp lệ.
4. Đặt max attempts/age và UX cho sự cố kéo dài.
5. 401 có thể xử lý refresh đúng account; 403 thường không retry mù.
6. 413, 422 hoặc checksum mismatch có thể là lỗi permanent.
7. Timeout/connection lost có thể là REMOTE_UNKNOWN.
8. Không tight-loop retry trong BGTask/Worker khi OS đã có network constraints.
9. Khi user bấm Pause/Cancel, không tự enqueue lại ngay.
10. Có foreground reconciliation khi app mở lại.

Một background retry thành công ở mức scheduler chưa bảo đảm server đã final. Chỉ chuyển SYNCED sau khi có canonical attachment ID/version/response theo contract và local commit.

## 27. Bảo vệ file và quản lý quota

- App-private file dưới tên nội bộ ngẫu nhiên, không lấy original filename làm path.
- Nêu rõ file tạm, file nguồn bền vững, file tải xuống đang verify và file final.
- Có giới hạn disk usage theo account/report và tổng thiết bị.
- Trước khi tải gói 250 MiB, kiểm tra khoảng trống thực tế cần cho temp + final + unzip nếu có.
- Không nhân đôi cả video trong RAM để tạo multipart JSON.
- Hash theo streaming, giữ chunks có giới hạn đồng thời.
- Chỉ dọn temp khi không còn OS transfer đang dùng và có recovery policy.
- Dữ liệu nhạy cảm cần encryption/backup/retention phù hợp; không mặc định lưu media vào thư viện chung.
- Không upload EXIF GPS nếu nghiệp vụ không cần hoặc chưa được công bố.
- Không log file contents, credentials, signed URLs hay ảnh khách hàng.

### 27.1. Kiểm tra archive bombs

Nếu download là ZIP/tar, dung lượng compressed 250 MiB có thể giải ra nhiều GB. Cần quota uncompressed total, per-file size, file count và path traversal guard, không tự giải nén mọi entry mà không xác thực đường dẫn.

## 28. Cân bằng data cost, pin, độ trễ và UX

| Tình huống | Hành vi nên có |
| --- | --- |
| User tải gói offline để dùng ngay | Ưu tiên cơ chế user-initiated và progress, thông báo rõ nếu chờ |
| Upload tự động hàng đêm | Cho phép trì hoãn theo network/battery policy |
| Cellular metered, user chọn Wi-Fi-only | Chờ UNMETERED/relevant OS policy |
| Low Power Mode, máy nóng | Chấp nhận delay/stop, giữ checkpoint |
| App đang foreground | Có thể cho user thao tác “Thử đồng bộ ngay”, nhưng vẫn idempotent |
| File cực lớn, không đủ disk | Dừng trước khi tạo partial không thể hoàn tất |
| Signed URL sẽ hết hạn | Reissue trước khi tiếp tục nếu server cho phép |
| Background execution bị OS hạn chế | UI báo chờ, không tuyên bố deadline chắc chắn |

**Không dùng audio playback giả, wake lock dài bất hợp lý hoặc location permission để giữ app chạy.** Những cách này vừa sai sản phẩm vừa tăng rủi ro review quyền riêng tư.

## 29. Kiến trúc chung: domain outbox tách khỏi API nền tảng

Một ứng dụng hỗ trợ cả Android và iOS có thể chia sẻ domain model, policy và API contract; phần native chỉ là transport adapter.

~~~mermaid
flowchart TD
    UI["Report UI / User action"] --> REPO["TransferRepository"]
    REPO --> DB["Local attachment/download tables"]
    REPO --> FILE["App-private staged files"]
    DB --> CLAIM["Lease/operation identity"]
    CLAIM --> PLATFORM{"Platform adapter"}
    PLATFORM -- "Android auto-sync" --> WM["WorkManager"]
    PLATFORM -- "Android user-initiated" --> UIDT["JobScheduler UIDT"]
    PLATFORM -- "iOS" --> URL["Background URLSession"]
    WM --> HTTP["HTTP(S) protocol"]
    UIDT --> HTTP
    URL --> HTTP
    HTTP --> API["Backend transfer + AuthZ + finalization"]
    API --> RECON["Canonical status reconciliation"]
    RECON --> DB
    DB --> OBS["Observable state to UI"]
~~~

### 29.1. Phân chia trách nhiệm

| Thành phần | Trách nhiệm |
| --- | --- |
| UI | Intent chọn tải/gửi, progress, cancel, thông báo trạng thái |
| TransferRepository | Enqueue, claim, state transitions, owner scope, checkpoint |
| FileStore | Staging, checksums, encryption, disk quota, orphan recovery |
| AndroidAdapter | WorkManager/UIDT/FGS khi phù hợp |
| IOSAdapter | Background URLSession và delegate re-association |
| HttpProtocol | Chunk/range, auth, retry, status/finalize contract |
| Backend | AuthN/AuthZ, MIME/digest validation, idempotency/unique effects |
| Reconciler | So sánh client pending và canonical server state |
| Telemetry | Mã trạng thái, bytes, thời gian, lỗi tổng hợp không chứa secrets |

### 29.2. Không để UI là owner duy nhất của transfer

Nếu upload được chạy trong SwiftUI View.task hoặc Android Activity lifecycleScope, khi màn hình bị đóng tác vụ có thể bị cancel. Điều đó có thể phù hợp cho request tương tác nhỏ, nhưng không phải thiết kế cho file 180 MiB cần tiếp tục khi app rời foreground. Dùng repository/coordinator cấp ứng dụng và OS transfer framework theo mục đích.

### 29.3. Gắn owner ngay từ đầu, không tại callback

Khi An khởi tạo upload, capture account A/tenant X/report R-104 vào durable operation. Nếu URLSession delegate hoặc Worker chạy sau khi Bình login, không đọc currentAccount để gán đích.

## 30. Persistent schema cho upload/download

Một schema khái niệm:

~~~text
TransferOperation:
    operationId: opaque stable ID
    kind: UPLOAD | DOWNLOAD
    ownerAccountId / tenantId
    reportId? / packageId?
    sourceFileRef? / targetStagingRef?
    expectedBytes?
    contentSha256?
    remoteResourceVersion? / eTag?
    uploadSessionId? / committedOffset?
    platformKind: WORKMANAGER | UIDT | IOS_BG_URLSESSION
    platformTaskIdentifier?
    state: PENDING | SCHEDULED | TRANSFERRING |
           REMOTE_UNKNOWN | VERIFYING | READY |
           RETRYABLE | REJECTED | PAUSED_BY_USER
    retryCount / nextEligibleAt
    leaseOwner / leaseExpiresAt
    lastProgressBytes
    serverCanonicalId?
    createdAt / updatedAt
~~~

**Nguyên tắc:**

- operationId không đổi qua các attempts của cùng logical operation.
- ownerAccountId/tenantId bất biến.
- platformTaskIdentifier có thể đổi khi job/URLSession task được tạo lại; mapping phải persist.
- lastProgressBytes là thông tin UX, không phải nguồn canonical offset.
- File source của upload không đổi cho cùng operation hoặc được fingerprint/version.
- Khi local DB state là READY, file phải tồn tại, digest/version đúng.
- Nếu server trả asynchronous 202, REMOTE_UNKNOWN/REMOTE_PENDING không nên bị coi như thất bại vĩnh viễn.

### 30.1. Lease/single-flight

Worker foreground, WorkManager, UIDT và URLSession event callbacks có thể cùng muốn xử lý một operation. Một atomic claim ghi leaseOwner và leaseExpiresAt với compare-and-swap/version check ngăn hai drivers tạo concurrent uploads.

Nếu process chết không release lease, deadline hết hạn cho phép reconciliation trước khi claim lại. Không dùng một Boolean isUploading trong singleton RAM làm cơ chế lock duy nhất.

### 30.2. Atomic file installation và DB commit

Giả sử download hoàn tất, checksum đúng, rename file vào thư mục OfflinePackages rồi OS kill trước DB commit. Khi startup, reconciler thấy file/version nhưng không có READY row; nó có thể kiểm tra digest và hoàn tất transaction hoặc dọn orphan theo policy.

Chiều ngược lại nguy hiểm: DB đã nói READY nhưng file thiếu do move thất bại. Hãy sắp thứ tự staged/rename/DB updates để có recovery invariant, không nói filesystem và DB là một transaction toàn vẹn.

## 31. Cancel, pause và delete là ba intent khác nhau

| User intent | Điều cần làm | Giữ dữ liệu nào? |
| --- | --- | --- |
| Tạm dừng tải | Cancel/suspend theo API/protocol, ghi PAUSED_BY_USER | Partial file/operation nếu an toàn |
| Tiếp tục tải | Validate ETag/offset và resume | Source fingerprint/version |
| Hủy yêu cầu truyền | Dừng network scheduling, có thể không hủy side effects server | Durable outcome cần reconcile |
| Xóa bản nháp | Kiểm tra quyền, active transfer, retention và remote side effect | Chỉ dọn file khi không còn dependency |
| Logout | Khóa/hoãn/hủy theo security policy | Không tự gán operation sang account khác |
| Force quit app | Không có callback dọn dẹp đáng tin cậy | Durable state phải đủ để recover khi user mở lại |

**Một request cancel ở client có thể đến sau khi server đã commit.** Nếu backend hỗ trợ operation cancel, phải định nghĩa semantics cho các trạng thái PENDING, IN_PROGRESS, COMPLETED và CANCEL_ALREADY_TOO_LATE.

### 31.1. Download pause không phải lúc nào cũng resume được

Nếu response không hỗ trợ byte range hoặc phiên bản file đổi, app phải tải lại từ đầu. Trình bày thông báo “Tải lại do nguồn đã thay đổi” thay vì âm thầm cộng offset cũ vào dữ liệu mới.

### 31.2. Upload pause không nên nhân đôi transaction

Khi pause upload, giữ stable uploadSessionId và committedOffset từ server. Khi resume, hỏi server offset trước, không suy từ local bytesSent. Nếu session expired, tạo session mới nhưng vẫn giữ logical attachment operation và reconciliation rule để không tạo attachment trùng.

## 32. Quan trắc production: đo độ tin cậy thay vì số callback

| Metric | Ý nghĩa |
| --- | --- |
| scheduledTransfers | Số transfer operations được xếp lịch |
| osJobsAccepted | Số lần OS nhận request |
| osJobsActuallyStarted | Số lần OS thực sự chạy |
| transferBytesSent/Received | Throughput quan sát |
| backgroundPauseDuration | Mức chậm do OS/network |
| lastNetworkProgressAt | Phát hiện transfer đình trệ |
| retryAttemptCount | Chi phí retry |
| remoteUnknownCount | Outcome chưa thể xác định |
| serverConfirmedCount | Business success thật |
| downloadReadyCount | Package đã verify và atomic install |
| oldestPendingAge | Operation chờ lâu nhất |
| diskStagingBytes | Quota local tạm |
| checksumMismatchCount | Integrity errors |
| authWaitingCount | Transfer chờ đúng user re-auth |
| crossAccountGuardRejections | Callback/operation sai owner bị ngăn |
| pauseOrCancelByUser | User intent |
| osForceStopOrTerminationInferred | Phân loại theo tín hiệu có thể quan sát |

Không ghi access tokens, signed URLs, nội dung báo cáo, ảnh, EXIF GPS hoặc raw HTTP body. Có thể ghi mã operation opaque đã được pseudonymize theo chính sách, bytes, duration và error code.

### 32.1. SLO nên đặt

**Không nên:** “OS luôn upload xong video sau đúng 10 phút khi app đóng”. Lịch chạy chịu hệ điều hành, mạng và user action.

**Nên:** 0 false SYNCED; 0 cross-tenant leaks; mọi local-saved item tồn tại sau process restart; mọi REMOTE_UNKNOWN có path reconcile; không có operation kẹt RUNNING vô hạn; tốc độ/throughput được đo trên dải thiết bị và điều kiện mạng được xác định.

## 33. Tình huống FieldReports: upload video và tải hướng dẫn offline

### 33.1. Dữ kiện

- An đăng nhập account A, tenant X; báo cáo R-104 gồm ba ảnh và video 180 MiB.
- An bấm “Gửi video” và “Tải hướng dẫn offline” 250 MiB.
- Trên Android 14+ user muốn transfer tiến độ ngay; trên iOS app dùng background URLSession.
- Một ảnh còn trong content URI tạm; phải copy trước khi enqueue.
- Ứng dụng bị suspend hoặc OS kill, Wi-Fi đổi cellular, server có thể trả 202 hoặc mất response sau commit.
- Bình đăng nhập B/Y sau khi An logout.
- Backend có upload operation/session/status API và offline package manifest với expected SHA-256/strong ETag.

### 33.2. Quy trình đề xuất

~~~mermaid
sequenceDiagram
    actor U as An
    participant UI as FieldReports
    participant DB as Private files + transfer DB
    participant OS as WorkManager / UIDT / URLSession
    participant API as Backend
    U->>UI: Chọn upload video R-104
    UI->>DB: Copy/validate file, operation A/X
    DB-->>UI: LOCAL_SAVED
    UI->>OS: Schedule file-backed transfer
    OS->>API: HTTP(S) upload bytes
    Note over OS,API: App có thể suspend/OS-kill
    API-->>OS: 202 / canonical ACK / timeout
    OS->>DB: Record outcome and task mapping
    DB->>API: Reconcile unknown operation
    API-->>DB: Canonical attachment status
    DB-->>UI: SYNCED nếu backend confirmed
    U->>UI: Download offline package
    UI->>DB: Create download operation + expected digest
    UI->>OS: Enqueue download
    OS->>DB: Temporary bytes / resume
    DB->>DB: Verify digest/version, atomic install
    DB-->>UI: OFFLINE_READY
~~~

### 33.3. Những điểm lỗi cần nhìn rõ

| Tình huống | Hành vi đúng |
| --- | --- |
| Camera file vẫn ở picker URI tạm | Import vào private staged file trước |
| WorkManager/UIDT schedule thành công | State SCHEDULED, chưa SYNCED |
| iOS URLSession upload 100% | Đợi server canonical result |
| Backend 202 | REMOTE_PENDING, query status |
| Mất response sau commit | REMOTE_UNKNOWN, retry/query cùng identity |
| User A logout trước response | Không render/sync bằng credential B |
| iOS bị system terminate | Recreate session, persistent task mapping |
| iOS bị user force quit | Không hứa transfer tiếp tục; recover sau user relaunch |
| Android UIDT bị user stop | Không đợi onStopJob mới checkpoint |
| Download 206 có offset đúng | Append theo content-range/version |
| Download 200 dù đã yêu cầu range | Restart file thay vì append sai |
| Tệp hoàn tất bytes nhưng SHA-256 sai | Không OFFLINE_READY |
| Device storage đầy | Fail/quarantine partial, giữ intent |
| Server 403 | Dừng transfer, thông báo quyền |
| Wi-Fi sang cellular, Wi-Fi-only | Pause/defer theo user policy |

### 33.4. Tiêu chí nghiệm thu

1. Tất cả nguồn upload thuộc app-private durable staging.
2. Operation và account scope không đổi qua retry/relaunch.
3. Cơ chế OS được chọn theo user intent/OS support.
4. Notification/progress không hứa deadline không có cơ sở.
5. Bytes received ≠ business confirmed.
6. Download được verify, atomic installed và DB committed.
7. Resume chỉ khi ETag/offset/version hợp lệ.
8. Server có AuthN/AuthZ/idempotency.
9. Logout A/login B không rò dữ liệu.
10. Retry có backoff, không tight loop và không tạo duplicates.
11. Có khôi phục sau process death, force quit và network change.
12. User có thể hiểu trạng thái pending/paused/unknown.

## 34. Kiểm thử thực tế: tránh phụ thuộc vào simulator đơn lẻ

**Android:** Dùng JobScheduler debugging/testing theo tài liệu chính thức, WorkManager test utilities và thiết bị thật nhiều API level. Thử network constraints, Android 14 UIDT scheduling eligibility, Task Manager Stop, Android 15 dataSync limits và Android 16 job quota theo cấu hình app.

**iOS:** Dùng thiết bị thật để kiểm tra background URLSession khi app suspend và **system** termination, relaunch delegates, download file temp URL. Tách test user force quit với OS kill. Kiểm tra background session identifier, sessionSendsLaunchEvents, device locked, network transitions và URLSession delegate finishing events.

**Server:** Fault injection tại các ranh giới:

1. Đã nhận request nhưng chưa ghi file.
2. Đã ghi chunk nhưng ACK mất.
3. Đã lưu full file nhưng finalize chưa xong.
4. Đã finalize, HTTP response mất.
5. API trả 202, 403, 409, 412, 413, 416, 422, 429 và 5xx.
6. Resource ETag đổi giữa hai lần request Range.
7. Signed URL expires giữa transfer.
8. Hai workers gửi cùng stable operation ID.
9. File checksum sai một byte.
10. User bị thu hồi quyền tenant giữa lúc upload.

### 34.1. Phép thử quan trọng nhất: OS không chạy job

Giả lập nhiều giờ app không được nhận background execution. Khi user mở lại, app phải:

- Đọc đúng pending operations.
- Nhận diện jobs đã thuộc một URLSession/UIDT task hay chưa.
- Reconcile các remote-unknown outcomes.
- Resume nếu policy/credentials cho phép.
- Giữ nguyên draft/file chưa được ACK.
- Không tạo duplicate attachment hoặc báo trạng thái giả.

## 35. Ma trận 64 ca kiểm thử upload/download nền

Bảng sau kiểm tra **tính đúng đắn nghiệp vụ và khả năng khôi phục**, không chỉ việc Android/iOS có gọi callback. Mỗi ca cần ghi setup, action, expected state, observed state và verdict.

| Mã | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| **XFER01** | Android WorkManager nhận queue khi offline | Pending file/DB giữ nguyên, không busy loop |
| **XFER02** | WorkManager NetworkType.CONNECTED nhưng DNS fail | Retry có backoff, không SYNCED |
| **XFER03** | WorkManager unique KEEP, job cũ đang chạy | Không enqueue vô hạn, item mới không bị bỏ quên |
| **XFER04** | Foreground uploader và Worker cùng đọc một operation | Chỉ một DB claim/lease hợp lệ |
| **XFER05** | Worker bị stop giữa stream upload | File và operation còn, unknown được reconcile |
| **XFER06** | Worker process kill trước finally | Lease hết hạn, không mắc kẹt RUNNING |
| **XFER07** | CoroutineWorker nhận CancellationException | Không nuốt cancellation hoặc xóa draft |
| **XFER08** | WorkManager progress 100%, server 202 | Không báo SYNCED |
| **XFER09** | Android WorkManager chạy định kỳ trễ | UX không hứa đúng giờ |
| **XFER10** | Android chạy long-running Worker API 36, hết quota | Có backoff/fallback hợp lệ, không mất dữ liệu |
| **XFER11** | Android 15 FGS dataSync đến giới hạn | Stop/cleanup đúng type/time policy |
| **XFER12** | Android FGS start khi app không eligible | Không crash, chọn đường phù hợp |
| **XFER13** | Android UIDT API 34, user bấm download | Job được schedule khi visible với notification |
| **XFER14** | UIDT được schedule từ background không eligible | RESULT_FAILURE, không mất download intent |
| **XFER15** | UIDT thiếu RUN_USER_INITIATED_JOBS | Cấu hình bị test phát hiện |
| **XFER16** | UIDT JobService thiếu BIND_JOB_SERVICE | Không cho phát hành |
| **XFER17** | UIDT onStartJob block main thread | Không ANR, async thực sự |
| **XFER18** | UIDT không setNotification/jobFinished | Test phát hiện job lifecycle sai |
| **XFER19** | User nhấn Stop UIDT ở Task Manager | Có recovery dù onStopJob không gọi |
| **XFER20** | Android 13 mở cùng màn hình download | WorkManager/FGS fallback, không gọi UIDT API 34 |
| **XFER21** | Android DownloadManager vào shared storage sai | Privacy test fail, dùng private policy |
| **XFER22** | Photo Picker chỉ cấp content URI ngắn hạn | Copy vào private file khi còn quyền |
| **XFER23** | Android app resume khi URI gốc hết quyền | Uploader dùng staged file bền vững |
| **XFER24** | Android user chọn Wi-Fi-only trên cellular | Chờ network policy đúng |
| **XFER25** | iOS background URLSession identifier thay sau relaunch | Test fail, yêu cầu stable ID |
| **XFER26** | iOS background session thiếu delegate | Release config fail |
| **XFER27** | iOS upload từ Data thay vì file, app exits | Không hứa background continuation |
| **XFER28** | iOS fromFile upload với private file | File nguồn tồn tại đến khi an toàn cleanup |
| **XFER29** | iOS được system terminate giữa download | Recreate session và xử lý events theo contract |
| **XFER30** | iOS user force quit giữa download | Không hứa auto relaunch/tiếp tục |
| **XFER31** | iOS sessionSendsLaunchEvents false | Test chính sách event delivery |
| **XFER32** | iOS receive handleEventsForBackgroundURLSession | Re-associate session và mapping |
| **XFER33** | iOS callback didFinishEvents | Completion handler đúng một lần |
| **XFER34** | iOS download temp URL không move trong callback | Test fail, không giữ stale URL |
| **XFER35** | iOS download file HTTP 200 là HTML login | Type/signature validation fail |
| **XFER36** | iOS didCompleteWithError nil, HTTP 403 | Không báo transport/business success |
| **XFER37** | iOS URLSession progress đủ bytes, server 202 | REMOTE_PENDING |
| **XFER38** | iOS resume data unavailable/corrupt | Restart an toàn, không append sai |
| **XFER39** | iOS background URLSession tạo 100 sessions | Test kiến trúc chặn session proliferation |
| **XFER40** | iOS thiết bị khóa, key inaccessible | WAITING_FOR_UNLOCK, không hạ protection |
| **XFER41** | iOS signed URL hết hạn trước OS transfer | Reissue đúng owner hoặc WAITING_FOR_AUTH |
| **XFER42** | iOS Low Data Mode/OS discretionary delay | Pending lâu vẫn giữ state bền vững |
| **XFER43** | GET Range bytes từ offset 10 MiB, server 206 | Append đúng Content-Range + validator |
| **XFER44** | Range request nhưng server trả 200 | Truncate/restart, không nối trùng bytes |
| **XFER45** | Range trả Content-Range start lệch offset | Reject segment, reconcile |
| **XFER46** | If-Range ETag đổi | Không ghép hai phiên bản file |
| **XFER47** | Server trả HTTP 416 | Query size/version, không coi là ready |
| **XFER48** | Server gửi Content-Encoding khác representation | Kiểm tra offset/digest contract |
| **XFER49** | Upload chunk client đã gửi 30 MiB nhưng server ACK 20 MiB | Resume theo server committed offset |
| **XFER50** | Upload multipart session expired | Tạo session theo contract, giữ logical identity |
| **XFER51** | Upload finalize thành công, response mất | Query/replay same operation, không duplicate |
| **XFER52** | Hai attempts cùng Idempotency-Key nhưng payload khác | Server fingerprint reject, client không overwrite |
| **XFER53** | HTTP 429 với Retry-After | Có backoff/jitter, không retry tight loop |
| **XFER54** | HTTP 413 file quá lớn | Không retry vô hạn cùng payload |
| **XFER55** | HTTP 401, access token account A hết hạn | Refresh/re-auth A, không dùng token B |
| **XFER56** | HTTP 403 do mất quyền report | Dừng, không SYNCED, giữ policy bản nháp |
| **XFER57** | User A logout/B login giữa transfer | Không lộ thumbnail/notification nhạy cảm A |
| **XFER58** | Background callback A đến khi B đang mở app | Không gán server ID/data của A vào report B |
| **XFER59** | Tải đủ 250 MiB nhưng SHA-256 sai | Không OFFLINE_READY; quarantine/delete partial |
| **XFER60** | ZIP có đường dẫn ../ hoặc decompression bomb | Bị chặn trước extraction vào app data |
| **XFER61** | Disk full giữa download/atomic install | Không có READY row trỏ file thiếu |
| **XFER62** | Kill process sau file rename trước DB commit | Recovery scan xử lý orphan đúng |
| **XFER63** | Download đã verify nhưng user cancel UI | Dùng intent chính xác, không tự hủy dữ liệu hợp lệ |
| **XFER64** | BG callback/Worker không chạy vài giờ | Foreground reconciliation khi app mở lại |

### 35.1. Nhóm ca theo tầng

- **Unit:** state reducers, operation identity, HTTP status mapping, content range parsing, retry policy, quota và lease expiry.
- **Integration:** WorkManager/UIDT scheduling adapters, iOS background delegate re-association, file staging, local DB/outbox và server stub.
- **Thiết bị thật:** Android API 33/34/35/36, iPhone/iPad hỗ trợ, network transitions, lock screen, process death, force quit, foreground/background.
- **Fault injection:** response lost after commit, HTTP 202/403/416/429, checksum mismatch, content version update, disk full, temp URL expiry, resume data invalid.
- **Privacy:** account switch, signed URL logging, token scope, EXIF, quarantine files và private package cleanup.
- **Accessibility:** progress status được TalkBack/VoiceOver đọc, có nút tạm dừng/hủy phù hợp, không liên tục công bố mỗi 1% tiến độ.

### 35.2. Quy tắc đánh giá test

**PASS** khi state, bytes, owner và backend canonical result khớp kỳ vọng, kể cả OS không chạy job đúng thời điểm. **FAIL** khi có false SYNCED, duplicate attachment, rò account, file bị mất sau local-saved hoặc download báo READY nhưng checksum chưa xác minh.

## 36. Bài tập thực hành

### 36.1. Đề bài

Bạn được giao xây tính năng **Transfer Center** cho FieldReports Android/iOS. Hệ thống có ba ảnh, video 180 MiB trong báo cáo R-104 của An (A/X), và một gói hướng dẫn offline 250 MiB. Ứng dụng cần tiếp tục truyền khi có điều kiện phù hợp, cho user xem tiến độ, không cần giữ màn hình mở. Backend có operation status API, hỗ trợ idempotency và gói offline có SHA-256 cùng strong ETag.

Thiết kế hiện tại có lỗi:

~~~text
onSave:
    report.attachments = selectedPickerUris
    ui.show("Đã đồng bộ")

onBackground:
    while(true) {
        uploadAllInMemory()
        sleep(30 seconds)
    }

onUpload:
    bytes = readEntireVideo()
    body = base64(bytes)
    POST /attachments with random new UUID
    if progress == 100: deleteLocalFile()

onDownload:
    appendEveryResponseToPartialFile()
    if bytesReceived >= expectedSize:
        markPackageReady()

onLogout:
    currentToken = nextUserToken
    keepPendingTransfersUnderGlobalQueue()
~~~

### 36.2. Nhiệm vụ

1. Chỉ ra ít nhất **18 lỗi**: permissions, URI, RAM, nền tảng, network, idempotency, HTTP, download integrity, account và cancellation.
2. Tạo bảng chọn **WorkManager, UIDT, FGS** trên Android; background URLSession trên iOS.
3. Giải thích vì sao Android API 34+ UIDT không dành cho auto-sync âm thầm.
4. Viết Kotlin WorkManager enqueue unique work và outbox Worker có claim/lease.
5. Thiết kế fallback Android 13, bảo vệ targetSdk và Android 15/16 quota restrictions.
6. Viết manifest UIDT và JobInfo.setUserInitiated(true), đặt network constraints, notification policy.
7. Thiết kế cách UserTransferJobService phục hồi khi user nhấn Stop và onStopJob không được gọi.
8. Viết Swift background URLSession với stable identifier, fromFile upload và download delegate.
9. Giải thích file URL từ didFinishDownloadingTo phải được move trong callback.
10. Thiết kế AppDelegate handleEventsForBackgroundURLSession và didFinishEvents.
11. Nêu khác biệt iOS system termination/user force quit.
12. Vẽ hai state machines cho upload và download.
13. Viết bảng xử lý HTTP 200/201/202/206/401/403/409/412/413/416/422/429/5xx.
14. Thiết kế protocol resume GET Range/If-Range/ETag, xử lý server trả 200 hoặc 416.
15. Thiết kế upload session gồm chunk, committed offset, finalize và status query.
16. Tính cách verify checksum của gói offline mà không tải hết 250 MiB vào RAM.
17. Thiết kế quota/staging/install journal cho crash giữa rename và DB commit.
18. Đảm bảo An A/X logout/Bình B/Y login không gửi/tải file sai owner.
19. Thiết kế UI progress, pause/cancel, chờ Wi-Fi và REMOTE_UNKNOWN.
20. Chọn ít nhất 25 ca từ XFER01–XFER64, có test user force quit, Android UIDT stop, server response lost, ETag mismatch và checksum corruption.
21. Đặt release gates có thể đo: không false SYNCED, không trùng effect, không rò dữ liệu và recover được local-saved media.

### 36.3. Mẫu báo cáo nộp

~~~text
A. Mechanism decision matrix
   OS, user intent, transfer duration, API,
   targetSdk/availability, constraints, fallback

B. Durable model
   ownerAccountId, tenantId, operationId,
   stagedFileRef, expectedDigest, eTag,
   platform taskId, retry, lease, business state

C. Interaction diagram
   user → repository → OS scheduler/transfer
   → backend → status query → local confirmation

D. Test matrix
   XFERxx, device/OS, setup, action,
   expected state, observed state, verdict

E. Release decision
   authorization, idempotency, integrity,
   process recovery, progress UX, data cost
~~~

### 36.4. Gợi ý tự đối chiếu

<details>
<summary>Chỉ xem sau khi đã tự làm</summary>

**Android:** Auto-sync hoãn được → WorkManager. User chủ động bắt đầu transfer lớn, muốn tiến độ → UIDT trên Android 14+ nếu đủ điều kiện. Foreground service chỉ khi có use case và quyền phù hợp, không vượt quota vô hạn. Android 13 cần fallback.

**iOS:** File-backed upload/download → background URLSession, stable identifier, delegate, task mapping. System termination khác user force quit. Download temporary location phải move trước callback kết thúc.

**Protocol:** Offset dùng server acknowledgement, không dùng bytesSent cục bộ. Range 206 mới được append khi Content-Range và ETag khớp; 200 có thể phải restart. Upload finalize/mất response cần stable operation status/replay.

**Integrity:** Không OFFLINE_READY trước khi checksum/format/version đúng và atomic install + DB commit. Không SYNCED trước canonical backend acknowledgement.

**Bảo mật:** Operation A/X không tự đổi owner khi B/Y login; backend AuthZ và token scope phải đúng, không log raw file/signed URL.

</details>

## 37. Những phản ví dụ thường bị bỏ sót

### 37.1. “Đã enqueue WorkManager nên có thể xóa ảnh”

Sai vì scheduler chưa chứng minh transfer chạy, chưa nói server đã nhận file. File staging phải được giữ theo operation lifecycle, retention và cleanup conditions.

### 37.2. “URLSession delegate không có Error nên HTTP đã thành công”

Sai vì HTTP 403/500 vẫn có thể có network transfer hoàn tất mà không có transport error. Cần kiểm tra HTTPURLResponse, body/server status.

### 37.3. “Upload từ Swift Data sẽ tiếp tục khi app bị kill”

Sai đối với background session file-continuation contract. Apple yêu cầu file-backed upload cho continuation khi app exits; cần chuẩn bị file source.

### 37.4. “User force quit giống OS kill để tiết kiệm RAM”

Sai trên iOS. User force quit có chính sách hủy transfer/relaunch khác system termination; app phải recover khi người dùng chủ động mở lại.

### 37.5. “Đổi sang UIDT là mọi job được miễn quota”

Sai. UIDT có eligibility, notification và vẫn bị dừng vì thermal, memory, network, user stop. Nó không thay WorkManager cho auto-sync.

### 37.6. “Đã gửi 20 MiB thì server chắc chắn nhận 20 MiB”

Sai. Network bytesSent khác server committed offset. Query server protocol trước khi resume.

### 37.7. “Client checksum match nên gói chắc chắn an toàn”

Chỉ match với **expected digest đáng tin**. Nếu cả file và digest cùng do bên không tin cậy cung cấp, chưa chứng minh nguồn gốc. Khi cần xác thực publisher, dùng chữ ký số/manifest ký.

### 37.8. “Đánh dấu gói offline ready ngay khi nhận 250 MiB”

Sai nếu ZIP hỏng, ETag đổi, digest mismatch hoặc atomic install/DB commit chưa hoàn tất.

### 37.9. “Có retry nên duplicate effects không phải vấn đề”

Sai nếu server không có idempotency/unique constraints. Retry không giải quyết vấn đề consistency tự nó.

### 37.10. “Sau logout có thể dùng token người dùng hiện hành”

Sai vì outbox operation có owner bất biến và server kiểm tra tenant/report resource.

## 38. Checklist triển khai và phát hành

### 38.1. Lựa chọn API và quyền

- [ ] Mỗi workflow có user intent: auto-sync hay user-initiated transfer.
- [ ] Không dùng Timer/Coroutine/Swift Task vô hạn như background execution mechanism.
- [ ] Android auto-sync hoãn được dùng WorkManager hoặc API phù hợp.
- [ ] Android UIDT chỉ dùng cho user-initiated data transfer đúng điều kiện API 34+.
- [ ] Có fallback đúng Android version thấp hơn API 34.
- [ ] UIDT manifest khai báo đúng RUN_USER_INITIATED_JOBS và BIND_JOB_SERVICE.
- [ ] UIDT schedule khi app đủ điều kiện visible/OS exception.
- [ ] UIDT có notification tiến độ, stop handling và jobFinished đúng.
- [ ] Không tin onStopJob luôn được gọi khi user nhấn Stop.
- [ ] WorkManager có constraints, retry/backoff và unique work hợp lý.
- [ ] Foreground workers/FGS đáp ứng service types, notification, permission và limits.
- [ ] Có kiểm thử Android 15 time limits và Android 16 WorkManager/JobScheduler quotas.
- [ ] Không lạm dụng FGS để lách OS hoặc polling tùy tiện.
- [ ] Không tự động chọn DownloadManager khi file nhạy cảm cần account-scoped storage.
- [ ] iOS file HTTP(S) transfer dài dùng background URLSession khi phù hợp.
- [ ] iOS background session có stable identifier và delegate.
- [ ] iOS không dùng Data/InputStream upload với kỳ vọng continuation sau app exit.
- [ ] iOS chỉ có một hoặc một số ít background sessions hợp lý.
- [ ] iOS re-associate session đúng khi OS relaunch.
- [ ] iOS force quit được phân biệt với OS termination.
- [ ] Không dùng BGAppRefreshTask để cố stream video dài thay URLSession.

### 38.2. File staging và bền vững

- [ ] Picker/media source URI được import khi còn grant phù hợp.
- [ ] Upload nguồn là immutable app-private file có quota, không chỉ Bitmap/UIImage RAM.
- [ ] Download luôn ghi vào temp/quarantine file trước validation.
- [ ] Local metadata + outbox có operation ID ổn định trước enqueue transfer.
- [ ] DB claim/lease chống hai workers gửi trùng cùng operation.
- [ ] Leases có expiry/recovery nếu process chết.
- [ ] File rename và DB transaction có recovery journal/orphan cleanup.
- [ ] Download package không READY nếu file chưa verify/atomic install.
- [ ] Không xóa file đang được URLSession/Worker/UIDT sử dụng.
- [ ] Có disk quota cho tệp gốc, partial, chunk và unpacked content.
- [ ] Có chống archive path traversal/decompression bomb.
- [ ] Backup, retention, file encryption và protected data policy được xác định.
- [ ] Ảnh/video gốc không đi vào thư viện chung trừ khi user yêu cầu.

### 38.3. HTTP, resume và tính đúng đắn

- [ ] Server có contract upload idempotency/finalization/status.
- [ ] Stable logical operation ID dùng lại giữa attempts.
- [ ] Payload fingerprint không đổi cho cùng operation ID.
- [ ] Timeout sau upload có REMOTE_UNKNOWN và reconciliation path.
- [ ] HTTP 202 được phân biệt với canonical ACK.
- [ ] HTTP 403/413/422 không retry mãi như transient network.
- [ ] HTTP 429/503 và Retry-After được xử lý có giới hạn.
- [ ] HTTP redirect không làm lộ authorization hoặc signed URLs.
- [ ] Download resume chỉ append khi 206 Content-Range/start/validator hợp lệ.
- [ ] 200 khi đang yêu cầu Range được xử lý restart/replace đúng.
- [ ] 416 được reconcile bằng size/ETag, không coi là success.
- [ ] Chunk upload resume theo server committed offset, không theo bytesSent.
- [ ] Multipart/chunk/session semantics được áp đúng backend provider.
- [ ] Checksum/size/file type và version được verify sau download.
- [ ] Chữ ký số được xác minh khi provenance/integrity policy yêu cầu.
- [ ] Local SYNCED chỉ sau backend canonical ACK + DB commit.
- [ ] OFFLINE_READY chỉ sau checksum + install + local commit.

### 38.4. Tài khoản, vòng đời và UX

- [ ] Operation account/tenant/report owner được capture tại khởi tạo.
- [ ] Outbox A không dùng token account B sau logout/login.
- [ ] iOS URLSession taskIdentifier → owner mapping persist trước resume.
- [ ] Android UIDT job ID → operation mapping persist trước schedule.
- [ ] Refresh/re-auth đúng owner, có trạng thái WAITING_FOR_AUTH.
- [ ] Khóa máy và Keychain/file protection unavailable được hoãn an toàn.
- [ ] Không hạ cấp TLS/file protection để tăng tốc sync.
- [ ] User cancel/pause/delete là các intent được phân biệt.
- [ ] Task callbacks đến sau UI closure/account switch không render sai owner.
- [ ] OS tắt app giữa chừng không làm mất local-saved draft.
- [ ] Progress dựa trên bytes được truyền, có giai đoạn đang xác minh/finalize.
- [ ] Không công bố 100% như SYNCED khi server chưa ACK.
- [ ] Có màn hình/nhãn trạng thái chờ Wi-Fi, chờ login, lỗi checksum, đang retry.
- [ ] TalkBack/VoiceOver mô tả tiến độ/cancel và trạng thái rõ, không spam mỗi phần trăm.
- [ ] User hiểu rằng OS có thể trì hoãn hoặc tạm dừng background transfer.

### 38.5. Test, monitoring và release gates

- [ ] Có unit tests cho state reducer, lease, retry, Range parser và auth scope.
- [ ] Có integration tests với local file/DB/HTTP stub.
- [ ] Có kiểm thử Android API 33/34/35/36 và UIDT eligibility.
- [ ] Có kiểm thử iOS system-terminated khác force quit.
- [ ] Có test iOS delegate re-association và temporary download URL.
- [ ] Có test network switch, TLS error, signed URL expiry và Low Data Mode.
- [ ] Có test server commit rồi mất response, HTTP 202/403/416/429.
- [ ] Có test ETag mismatch, digest corruption và file type spoofing.
- [ ] Có test disk full, crash giữa rename/DB transaction, cleanup orphan.
- [ ] Có test user A logout/B login giữa upload/download.
- [ ] Có test việc OS không cho job chạy nhiều giờ và foreground reconciliation.
- [ ] Có metrics pending age, retry count, remote unknown, canonical confirmed.
- [ ] Log không chứa raw files, EXIF GPS, tokens hoặc signed URLs.
- [ ] Release gate chặn duplicate attachments, false SYNCED và cross-tenant leak.

## 39. Tài liệu tham khảo

Những liên kết sau giúp đối chiếu code ví dụ với phiên bản Android/iOS SDK thực tế. Với các quy tắc mới, kiểm tra ngày cập nhật tài liệu Google/Apple, targetSdk và deployment target trước khi triển khai. Bài này không thay thế tài liệu API hiện hành.

### 39.1. Android / Kotlin

1. [Android Developers — Data transfer background task options](https://developer.android.com/develop/background-work/background-tasks/data-transfer-options).
2. [Android Developers — User-initiated data transfer jobs](https://developer.android.com/develop/background-work/background-tasks/uidt).
3. [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager).
4. [Android Developers — Support for long-running workers](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/long-running).
5. [Android Developers — Changes to foreground services](https://developer.android.com/develop/background-work/services/fgs/changes).
6. [Android Developers — Foreground service types](https://developer.android.com/develop/background-work/services/fgs/service-types).
7. [Android Developers — WorkManager constraints](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work).
8. [Android Developers — WorkManager testing](https://developer.android.com/develop/background-work/background-tasks/testing/persistent).
9. [Android Developers — CoroutineWorker reference](https://developer.android.com/reference/androidx/work/CoroutineWorker).
10. [Android Developers — JobScheduler](https://developer.android.com/reference/android/app/job/JobScheduler).
11. [Android Developers — JobInfo.Builder](https://developer.android.com/reference/android/app/job/JobInfo.Builder).
12. [Android Developers — JobService](https://developer.android.com/reference/android/app/job/JobService).
13. [Android Developers — DownloadManager](https://developer.android.com/reference/android/app/DownloadManager).
14. [Android Developers — NetworkRequest](https://developer.android.com/reference/android/net/NetworkRequest).
15. [Android Developers — ConnectivityManager](https://developer.android.com/reference/android/net/ConnectivityManager).
16. [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker).
17. [Android Developers — Storage Access Framework](https://developer.android.com/guide/topics/providers/document-provider).
18. [Android Developers — App-specific storage](https://developer.android.com/training/data-storage/app-specific).
19. [Android Developers — Security best practices](https://developer.android.com/privacy-and-security).
20. [Android Developers — Testing app behavior under Doze and App Standby](https://developer.android.com/training/monitoring-device-state/doze-standby).

### 39.2. iOS / Swift

21. [Apple Developer — Downloading files in the background](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background).
22. [Apple Developer — URLSession](https://developer.apple.com/documentation/foundation/urlsession).
23. [Apple Developer — URLSessionConfiguration.background(withIdentifier:)](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/background(withidentifier:)).
24. [Apple Developer — sessionSendsLaunchEvents](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/sessionsendslaunchevents).
25. [Apple Developer — isDiscretionary](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/isdiscretionary).
26. [Apple Developer — URLSessionUploadTask](https://developer.apple.com/documentation/foundation/urlsessionuploadtask).
27. [Apple Developer — URLSessionDownloadTask](https://developer.apple.com/documentation/foundation/urlsessiondownloadtask).
28. [Apple Developer — URLSessionTaskDelegate](https://developer.apple.com/documentation/foundation/urlsessiontaskdelegate).
29. [Apple Developer — URLSessionDownloadDelegate](https://developer.apple.com/documentation/foundation/urlsessiondownloaddelegate).
30. [Apple Developer — URLSessionDelegate](https://developer.apple.com/documentation/foundation/urlsessiondelegate).
31. [Apple Developer — urlSessionDidFinishEvents](https://developer.apple.com/documentation/foundation/urlsessiondelegate/urlsessiondidfinishevents(forbackgroundurlsession:)).
32. [Apple Developer — UIApplicationDelegate background URLSession events](https://developer.apple.com/documentation/uikit/uiapplicationdelegate/application(_:handleeventsforbackgroundurlsession:completionhandler:)).
33. [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks).
34. [Apple Developer — Choosing background strategies](https://developer.apple.com/documentation/backgroundtasks/choosing-background-strategies-for-your-app).
35. [Apple Developer — Data Protection](https://developer.apple.com/documentation/security/protecting-files-using-data-protection).
36. [Apple Developer — Keychain Services](https://developer.apple.com/documentation/security/keychain-services).
37. [Apple Developer — URLSessionTaskMetrics](https://developer.apple.com/documentation/foundation/urlsessiontaskmetrics).

### 39.3. HTTP protocol và bảo mật

38. [IETF — HTTP Semantics, RFC 9110](https://www.rfc-editor.org/rfc/rfc9110).
39. [IETF — HTTP Caching, RFC 9111](https://www.rfc-editor.org/rfc/rfc9111).
40. [IETF — HTTP Conditional Requests trong RFC 9110](https://www.rfc-editor.org/rfc/rfc9110#section-13).
41. [IETF — Range Requests trong RFC 9110](https://www.rfc-editor.org/rfc/rfc9110#section-14).
42. [IETF — Additional HTTP Status Codes, RFC 6585](https://www.rfc-editor.org/rfc/rfc6585).
43. [tus — Resumable Upload Protocol](https://tus.io/protocols/resumable-upload).
44. [OWASP MASVS — Storage](https://mas.owasp.org/MASVS/02-MASVS-STORAGE/).
45. [OWASP MASVS — Network Communication](https://mas.owasp.org/MASVS/05-MASVS-NETWORK/).
46. [OWASP MASTG — Mobile application testing](https://mas.owasp.org/MASTG/).

## 40. Ghi nhớ: cơ chế nền chỉ là phương tiện, dữ liệu bền vững mới tạo độ tin cậy

**Android:** WorkManager cho công việc có thể hoãn và retry; UIDT trên Android 14+ dành cho upload/download dài do user chủ động bắt đầu với progress/notification; foreground service và DownloadManager phải được cân nhắc đúng use case, quotas, permissions và giới hạn OS.

**iOS:** Background URLSession là đường chính cho HTTP(S) file transfers có thể tiếp tục ngoài vòng đời UI. Dùng stable session identifier, file-backed upload, delegate callbacks, di chuyển download temporary file đúng lúc và re-associate khi OS relaunch. User force quit không có cùng bảo đảm với system termination.

**Chung:** File source phải bền vững, operation identity ổn định, progress không thay server ACK, download cần integrity và atomic install. Retry phải an toàn khi outcome unknown; backend phải kiểm tra AuthN/AuthZ, hỗ trợ idempotency và status reconciliation. Chỉ vì OS đồng ý xếp lịch không được phép hiển thị “Đã đồng bộ”, và không bao giờ để account B nhận/gửi dữ liệu của account A.
