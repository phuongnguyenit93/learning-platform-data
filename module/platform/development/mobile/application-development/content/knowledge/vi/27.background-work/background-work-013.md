# So sánh WorkManager với BGTaskScheduler khi đồng bộ sổ tay đang bị hoãn vì điều kiện thiết bị

Một ứng dụng ghi chép trên điện thoại phải hoạt động được ngay cả khi người dùng đi vào vùng mất mạng, pin yếu, đang dùng dữ liệu di động hoặc khóa máy. Người dùng có thể tạo nhiều trang ghi chú, đính kèm ảnh và chỉnh sửa tiêu đề; các thay đổi phải **được lưu an toàn trên thiết bị trước**, rồi mới đồng bộ khi điều kiện cho phép. Đối với Android, **Jetpack WorkManager** là một lựa chọn nền tảng cho công việc trì hoãn, cần tồn tại qua lần khởi chạy ứng dụng. Với iOS, **BGTaskScheduler** cung cấp cơ hội thực thi nền do hệ điều hành điều phối, nhưng không có cơ chế và lời hứa thời gian tương đương 1:1 với WorkManager.

Ví dụ xuyên suốt là ứng dụng sổ tay ngoại tuyến giả định **FieldNotes**. Tài khoản thử `test-A` soạn ghi chú `NOTE-204` và đính kèm ảnh khi mất kết nối. Sổ tay được lưu local, giao diện hiện **“Đã lưu trên máy · Chờ đồng bộ”**, và mạng trở lại khi thiết bị đang pin yếu hoặc không sạc. Product không yêu cầu ảnh phải lên máy chủ đúng một phút cụ thể; ưu tiên **không mất dữ liệu, không gửi trùng và tiết kiệm năng lượng**. Tất cả mã, mốc thời gian và tên tài khoản ở đây chỉ là dữ liệu học tập tổng hợp, không phải dữ liệu thực của người dùng.

Bài thuộc chương **Tác vụ nền** của dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**, giới thiệu cách thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, quyền hệ thống, vòng đời, lưu trữ ngoại tuyến và tác vụ nền; đồng thời nêu ranh giới cần giữ nếu chia sẻ logic đa nền tảng.

> **Nguyên tắc trung tâm:** Scheduler chỉ quyết định **khi nào hệ điều hành có thể cho app làm việc**. **Outbox bền vững, idempotency và xác nhận từ server** mới quyết định dữ liệu có được đồng bộ đúng hay không. `ENQUEUED`/`SUBMITTED` không đồng nghĩa `SYNCED`.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **persist dữ liệu local**, **enqueue background work**, **worker được cấp thời gian**, **HTTP request đã gửi**, **server ACK** và **đồng bộ hoàn tất**.
2. Trình bày điểm giống/khác giữa **WorkManager** và **BGTaskScheduler** về điều kiện chạy, khởi chạy, huỷ tác vụ, retry, giới hạn thời gian, pin, mạng và quan sát trạng thái.
3. Mô hình hóa **outbox trạng thái và quyền sở hữu tài khoản**, chống mất/nhân đôi dữ liệu khi mạng hoặc quá trình ứng dụng bị gián đoạn.
4. Chọn **OneTimeWorkRequest/CoroutineWorker**, khai báo `Constraints`/`ExistingWorkPolicy` và hiểu vì sao `KEEP` chỉ loại trùng lịch chứ không loại trùng tác động backend.
5. Đăng ký `BGProcessingTask`/`BGAppRefreshTask`, khai báo `BGTaskSchedulerPermittedIdentifiers` và xử lý `expirationHandler`/`setTaskCompleted`.
6. Phân biệt `requiresNetworkConnectivity`/`requiresExternalPower` trên iOS với `NetworkType`/`BatteryNotLow`/`RequiresCharging`/`StorageNotLow` trên Android; tránh tự tạo một API abstraction hứa quá mức.
7. Xử lý trường hợp điều kiện mất giữa lúc đang đồng bộ, worker bị stop, app bị system kill, task hết hạn, mạng lỗi và token hết hạn.
8. Phân loại kết quả **retryable / permanent / auth-blocked / conflict / canceled**, áp dụng backoff và không chạy lặp vô hạn.
9. Cân nhắc **background URLSession** cho tệp đính kèm lớn trên iOS, thay vì ép `BGProcessingTask` chạy tải lên dài không giới hạn.
10. Viết unit tests với fake scheduler, network và clock; integration tests với công cụ WorkManager và Xcode; kiểm thật trên pin, mạng và OS khác nhau.
11. Tạo một ma trận quyết định, bảng trạng thái người dùng, báo cáo quality metrics và checklist release.
12. Giải thích vì sao đồng bộ ngoại tuyến phải **idempotent, account-scoped và có thể tiếp tục sau gián đoạn**, dù scheduler thuộc hệ điều hành nào.

## 2. Phân biệt “đang chờ” với “bị lỗi”

Một ghi chú có thể rơi vào các tình huống sau:

| Trạng thái | Ví dụ | Có nên báo lỗi cho người dùng? |
| --- | --- | --- |
| **Local saved, never scheduled** | Đã lưu DB, chưa yêu cầu scheduler | Hiện “Chờ đồng bộ”; scheduler sẽ được kích hoạt tại điểm phù hợp |
| **Scheduled, conditions unmet** | Android cần unmetered, chỉ có mạng di động | Không coi là lỗi HTTP |
| **Scheduled, OS has not launched** | iOS BGTask đang pending | Không hứa đồng hồ đếm ngược tới giờ chạy |
| **Running, interrupted** | Worker bị stop vì mất mạng; iOS task hết thời gian | Giữ outbox, đánh dấu cần thử lại |
| **Server rejected permanently** | HTTP 400 schema invalid | Cần xử lý dữ liệu, không retry vô hạn |
| **Authentication required** | Token hết hạn và không refresh được hợp lệ | Chờ đăng nhập/ủy quyền lại |
| **Conflict** | Server revision khác baseRevision | Cần merge hoặc giải quyết xung đột |
| **Uploaded, ACK lost** | Server đã ghi nhưng client timeout | Retry bằng operationId idempotent |
| **Synced** | Client lưu server ACK đúng operation/revision | Có thể hiển thị thời điểm đồng bộ |

**Không phải mọi lần trì hoãn là một thất bại.** Nếu chỉ Wi-Fi chưa sẵn và người dùng đã chọn “chỉ đồng bộ ảnh trên mạng không đo phí”, hệ thống **đang tuân chính sách**, không phải network API bị hỏng. Nhưng nếu một ghi chú quan trọng chờ nhiều ngày, UI phải cho thấy rõ tình trạng để người dùng có thể chủ động điều chỉnh cài đặt hoặc đồng bộ thủ công khi có điều kiện.

### 2.1. Quyết định điều kiện từ mục tiêu của dữ liệu

Hai payload không giống nhau:

- **Nội dung ghi chú văn bản 2 KB:** nên được xem là payload nhỏ, thường cho phép sync trên mạng thông thường khi user đồng ý, để giảm thời gian chờ.
- **Ảnh đính kèm 40 MB:** có thể đợi mạng không đo phí, đủ pin/đang sạc nếu user chọn chính sách tiết kiệm.
- **Thay đổi khẩn cấp cần xác nhận ngay:** ưu tiên xử lý khi app foreground, với UI có tiến độ; không đặt deadline cứng lên scheduler nền thông thường.
- **Sao lưu định kỳ không cấp bách:** trì hoãn theo điều kiện năng lượng là chấp nhận được.

Không gán một bộ `requiresCharging=true + unmetered` cho mọi loại dữ liệu nếu tác dụng phụ là một ghi chú văn bản 2 KB bị chờ ba ngày.

## 3. Bốn tầng trạng thái độc lập

~~~mermaid
flowchart TD
    EDIT["User chỉnh NOTE-204"] --> LOCAL["Local DB transaction: note + outbox"]
    LOCAL --> SCHEDULE["Scheduler request"]
    SCHEDULE --> WAIT["OS may defer: network, power, idle, quotas"]
    WAIT --> RUN["Worker/task execution opportunity"]
    RUN --> CLAIM["Claim account-scoped outbox batch"]
    CLAIM --> SEND["HTTPS + operationId + baseRevision"]
    SEND --> ANSWER{"Server response?"}
    ANSWER -->|"ACK"| COMMIT["Commit remote id/revision + outbox ACK"]
    ANSWER -->|"Transient"| RETRY["Keep pending + backoff / next opportunity"]
    ANSWER -->|"Conflict"| MERGE["Mark conflict, don't overwrite silently"]
    ANSWER -->|"Unauthorized"| AUTH["Block until authorized"]
    RETRY --> WAIT
    COMMIT --> UI["UI: Đã đồng bộ"]
    LOCAL --> UI2["UI: Đã lưu trên máy, chờ đồng bộ"]
~~~

1. **Local data durability:** dữ liệu đã ở Room/SQLite, Core Data/SwiftData hoặc một persistent store được chọn đúng; không chỉ `ViewModel`/`@State`/RAM.
2. **Scheduler durability:** WorkManager quản lý work requests đã enqueue; BGTaskScheduler nhận task requests được phép nhưng OS vẫn toàn quyền xét thời điểm chạy.
3. **Transport durability:** request mạng có thể bị ngắt giữa chừng, đặc biệt khi app bị dừng/hết thời gian; backend có thể đã xử lý mặc dù client không nhận ACK.
4. **Business durability:** một ghi chú chỉ được coi `SYNCED` sau khi client ghi nhận ACK đúng account, operationId và revision. Đây là trạng thái có ý nghĩa với người dùng.

**Scheduler state không được dùng làm source of truth cho outbox.** Đọc `WorkInfo.State.SUCCEEDED` hoặc `BGTask.setTaskCompleted(success: true)` chưa đủ để kết luận mọi ghi chú đã lên server: worker có thể thành công dù không có gì để đồng bộ, hoặc có nhiều outbox operations mới được tạo trong khi worker đang kết thúc.

## 4. Case study đầu vào: sổ tay FieldNotes bị hoãn

Một ca dùng xuyên suốt, **không phải PRACTICE_CONTEXT do Prime cung cấp**:

| Thuộc tính | Giá trị giả định |
| --- | --- |
| Ứng dụng | FieldNotes, iOS và Android native |
| Tài khoản | `test-A` |
| Ghi chú | `NOTE-204` |
| Nội dung | “Bản kiểm tra đường ống - bản nháp 3”, khoảng 2 KB |
| Đính kèm | `PHOTO-204`, ảnh 40 MB đã lưu app-private |
| Sửa local | `2026-11-10 08:00` (thời gian ví dụ) |
| Mạng lúc lưu | Offline |
| Pin lúc tạo bản nháp | 18%, chưa sạc |
| Điều kiện user chọn | Text: mọi mạng có kết nối; ảnh: mạng không đo phí, ưu tiên năng lượng |
| Server revision cũ | `rev-7` |
| Local edit revision | `local-8` trên `baseRevision=rev-7` |
| Outbox operations | `OP-TEXT-204` và `OP-PHOTO-204` |
| Mục đích | Sync khi có điều kiện, không deadline cứng |
| Dữ liệu nhạy cảm | Nội dung ghi chú, ảnh và tài khoản; không gửi chéo tenant |

### 4.1. Chuỗi sự kiện

~~~text
08:00  Tạo NOTE-204 và ảnh 40MB, thiết bị offline.
08:01  Local DB/ảnh bền vững; outbox PENDING; OS request submitted.
08:10  Bật dữ liệu di động, pin 15%, chưa sạc.
08:12  Text có thể dùng mạng; ảnh vẫn chờ unmetered theo policy.
09:00  Có Wi-Fi không đo phí nhưng pin còn thấp.
10:00  User cắm sạc; OS có thể cấp cơ hội chạy sau đó.
10:15  Upload ảnh bắt đầu; mạng rớt giữa upload.
10:30  Retry/tiếp tục theo protocol, không tạo ảnh kép.
11:00  Server ACK đúng operation; local ghi SYNCED.
~~~

**Các mốc trên chỉ là kịch bản kiểm thử và không phải lịch OS sẽ tuân thủ.** Đặc biệt, 10:00 cắm sạc không bảo đảm 10:01 iOS `BGProcessingTask` chạy; không bảo đảm Android Worker bắt đầu ngay khi battery/network constraints chuyển đúng. Người học phải thiết kế một hệ thống **tồn tại qua trì hoãn** thay vì dùng thời điểm giả định làm SLA.

### 4.2. Mục tiêu đúng của ca

- Không mất text/ảnh khi app bị kill hoặc mạng mất.
- Không upload ảnh trước khi chính sách user cho phép, trừ khi user đổi chính sách rõ ràng.
- Không yêu cầu ghi chú văn bản phải chờ sạc nếu sản phẩm không cần.
- Retry không tạo hai attachment hoặc hai revisions.
- Logout A/login B không dùng token B gửi `OP-PHOTO-204`.
- UI phân biệt `PENDING_POLICY`, `WAITING_OS`, `IN_FLIGHT`, `ACKED` và `BLOCKED_AUTH`.
- Không viết “đã đồng bộ” chỉ vì `enqueueUniqueWork` hay `BGTaskScheduler.submit` trả thành công.

## 5. Outbox là hợp đồng dữ liệu, scheduler chỉ là người đánh thức

~~~text
+-----------------+        +------------------------+
| Notebook Editor | -----> | Local DB transaction   |
| text / images   |        | Note + OutboxOperation |
+-----------------+        +-----------+------------+
                                       |
                  +--------------------+--------------------+
                  |                                         |
                  v                                         v
          Android Scheduler                        iOS Scheduler
          WorkManager                             BGTaskScheduler
                  |                                         |
                  +--------------------+--------------------+
                                       |
                                       v
                             SyncEngine (domain)
                                       |
                                Check account/lease
                                       |
                                Select bounded batch
                                       |
                                HTTPS / idempotency
                                       |
                              ACK, retry or conflict
~~~

Cả hai nền tảng dùng **cùng mô hình outbox**, nhưng lớp kết nối hệ điều hành không nên ép API khác nhau vào một giao diện giả “đều chạy đúng khi pin đủ”.

### 5.1. Schema outbox tối thiểu

~~~text
OutboxOperation {
    operationId: UUID  // stable across retries
    accountId: String
    notebookId: String
    noteId: String
    kind: UPSERT_NOTE | UPLOAD_ATTACHMENT | DELETE_NOTE
    payloadRef: durable local row/file, never volatile URI only
    baseRevision: String?
    sequenceWithinNote: Long
    priority: NORMAL | USER_INITIATED
    networkPolicy: ANY | UNMETERED_PREFERRED | UNMETERED_REQUIRED
    powerPolicy: NONE | CHARGING_REQUIRED
    status: PENDING | LEASED | ACKED | CONFLICT | BLOCKED_AUTH | FAILED_FINAL
    attempts: Int
    nextEligibleAt: Instant?
    leaseUntil: Instant?
    remoteRevision: String?
    lastErrorCategory: String?
}
~~~

**Đây là schema domain minh họa**, không phải WorkManager hay BGTaskScheduler API. `payloadRef` trỏ tới file/row bền vững; **không** đưa nội dung 40 MB vào WorkManager `Data` hoặc task identifier của Apple. Khi cần nhiều tài khoản/tenants, thực thi và token phải được phân vùng; remote revision là dữ liệu của server, không nên tự tạo từ local clock.

### 5.2. Khóa nghiệp vụ chống gửi trùng

Mọi request lên server mang `operationId` cố định; backend lưu kết quả idempotent (tùy design: unique constraint theo tenant/account/operation ID), trả cùng ACK/revision nếu client gửi lại. Có thể dùng `If-Match`/`baseRevision` để ngăn ghi đè mất thay đổi; một idempotency key không tự giải quyết mọi conflict.

### 5.3. Một lần đồng bộ là có giới hạn

Một lần `runOneBatch` nên:

1. Kiểm session/account và quyền truy cập data.
2. Đọc một batch đến giới hạn bytes/operations và quota thời gian.
3. Claim operations atomically với lease có hạn để tránh hai scheduler/foreground cùng gửi.
4. Với từng operation, gửi request có `operationId`/`baseRevision`.
5. Nếu ACK: commit trạng thái, remote revision, dọn lease.
6. Nếu mạng lỗi: release/expire lease, lưu retryAfter/backoff metadata.
7. Nếu auth: block, không retry mù dưới token tài khoản mới.
8. Nếu conflict: đánh `CONFLICT` và dừng chuỗi phụ thuộc của ghi chú đó.
9. Trả trạng thái **có pending còn lại hay không** cho người lập lịch.
10. Khi bị cancel/expiration: để unacked operations tiếp tục retry được, không nói đã hoàn tất.

## 6. Outbox state machine và bất biến

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Local edit committed
    PENDING --> LEASED: Worker claims one batch
    LEASED --> ACKED: Server ACK persisted
    LEASED --> PENDING: Transient failure / lease expired
    LEASED --> BLOCKED_AUTH: Auth cannot be refreshed
    LEASED --> CONFLICT: Version mismatch
    LEASED --> FAILED_FINAL: Permanent invalid payload
    BLOCKED_AUTH --> PENDING: Correct account signs in
    CONFLICT --> PENDING: Merge/new operation approved
    PENDING --> CANCELED: User/app authorized delete policy
    ACKED --> [*]
    FAILED_FINAL --> [*]
    CANCELED --> [*]
~~~

| Bất biến | Vì sao cần |
| --- | --- |
| Note local và outbox op được commit cùng transaction khi khả dụng | Crash giữa hai bước không mất ý định sync |
| Operation ID **không đổi khi retry** | Server có thể nhận diện request trùng |
| Không hai active workers cùng claim một operation | Không race hoặc double send |
| Lease có expiry | App kill không kẹt `LEASED` vô hạn |
| Chỉ server ACK đúng op mới được set `ACKED` | Không báo thành công trước |
| File attachment không bị xóa khi chưa được ACK/retained | Retry không mất payload |
| Thứ tự phụ thuộc được giữ (upload note trước attachment khi cần) | Không gửi attachment tới note remote chưa tồn tại |
| Auth token không tồn tại trong scheduling metadata | Bảo mật và refresh token theo thời điểm |
| Account A và B có outbox/locks/token scope tách biệt | Không cross-account data |
| Không xoá outbox chỉ vì scheduler báo “cancelled” | Cancel execution khác cancel business intent |
| User explicit delete/forget có policy riêng | Không tự hồi sinh thao tác đã xóa sau login |

**At-least-once execution** là giả định an toàn hơn “exactly once delivery” khi kết hợp OS scheduling + HTTP. Ta tạo **hiệu quả idempotent ở backend** bằng operation ID/transaction, chứ không dựa vào scheduler chạy chính xác một lần.

## 7. Bảng so sánh WorkManager và BGTaskScheduler

| Khía cạnh | Android WorkManager | iOS BGTaskScheduler |
| --- | --- | --- |
| Mục tiêu | Persistent, deferrable work với ràng buộc; tương thích nhiều Android versions | Cho app cơ hội refresh/processing khi OS thấy phù hợp |
| Đơn vị công việc | `WorkRequest` + `Worker/CoroutineWorker` | `BGTaskRequest` + handler `BGTask` |
| Persist yêu cầu | WorkManager DB/scheduler quản lý work qua app restart/reboot theo giới hạn OS | OS lưu pending task requests hợp lệ; app vẫn phải tự giữ outbox |
| Điều kiện mạng | `NetworkType.CONNECTED/UNMETERED/...` | `BGProcessingTaskRequest.requiresNetworkConnectivity` (Boolean) |
| Điều kiện sạc | `setRequiresCharging(true)` | `BGProcessingTaskRequest.requiresExternalPower` |
| Pin thấp | `setRequiresBatteryNotLow(true)` | Không có cờ 1:1 trên `BGProcessingTaskRequest` |
| Bộ nhớ gần đầy | `setRequiresStorageNotLow(true)` | Không có cờ 1:1 trên `BGProcessingTaskRequest` |
| Idle | `setRequiresDeviceIdle(true)` khi phù hợp | OS tự xét cơ hội processing, không có cờ “idle equivalent” do app điều khiển |
| Work trùng | `enqueueUniqueWork` + `ExistingWorkPolicy` | Identifier đăng ký cố định; app quản lý submit/pending và coalescing |
| Retry | `Result.retry()` + backoff policy | App tự giữ pending/retry metadata và submit cơ hội sau |
| Deadline | Không phải thời điểm chạy chính xác | `earliestBeginDate` là mốc **sớm nhất**, không phải deadline |
| App code stop | Constraints lost, cancel, OS deadline; `isStopped`/coroutine cancel | `expirationHandler`/task interrupted, cooperative cancellation |
| Thông báo hoàn thành | `Result.success/retry/failure` + `WorkInfo` | `setTaskCompleted(success:)` |
| Lập lịch định kỳ | `PeriodicWorkRequest`, có minimum interval và constraints | Submit lại theo cơ hội do OS, không có định kỳ đúng mỗi X phút |
| Dung lượng lớn | Có long-running worker/foreground handling với giới hạn hệ thống | Xem background `URLSession` cho transfer file; BGProcessing cho orchestration |
| Sau force-quit | Android có quy tắc force-stop/power management, không hứa work chạy bình thường ngay | User force-quit iOS ngăn auto relaunch trong nhiều trường hợp |
| Tính chất thời điểm | Best-effort, Doze/quotas/constraints ảnh hưởng | Best-effort, usage/battery/idle/quota/OS discretion ảnh hưởng |
| Nguồn sự thật business | **Local outbox + server ACK** | **Local outbox + server ACK** |

**Không dịch `NetworkType.UNMETERED` thành “Wi-Fi” một cách tuyệt đối.** Đây là thuộc tính phân loại network bởi OS, không phải kiểm tra SSID. Trên iOS, `requiresNetworkConnectivity=true` chỉ yêu cầu có network, **không** có nghĩa network không đo phí hoặc không ở Low Data Mode; chính sách tiết kiệm dữ liệu phải được kiểm ở network/transfer layer.

### 7.1. Những điểm giống nhau thực sự

- Cả hai tồn tại để app có thể làm **việc trì hoãn ngoài màn hình foreground** trong giới hạn chính sách OS.
- Cả hai có thể **không chạy ngay**, và có thể **bị dừng giữa chừng**.
- Cả hai không thay thế Room/Core Data, không bảo đảm server ACK.
- Cả hai cần worker có thể **cancel an toàn, chạy lại an toàn, ghi dữ liệu tối thiểu và không rò tài khoản**.

### 7.2. Những điểm không tương đương

- WorkManager có **nhiều loại constraints được khai báo và tự theo dõi**. BGTaskScheduler xử lý **cơ hội background** theo OS với ít options rõ ràng hơn.
- `BGProcessingTaskRequest` có `requiresNetworkConnectivity` và `requiresExternalPower`; `BGAppRefreshTaskRequest` **không có** hai cờ đó giống nhau.
- Android unique work không phải cùng semantics với **BGTaskScheduler task identifier**: một cái xác định hàng đợi work có conflict policy, một cái xác định handler/task type và request submitted theo API.
- WorkManager `Result.retry` không có phương thức tương đương là “BGProcessingTaskResult.retry”: iOS cần lưu trạng thái, submit lại và chờ OS cho cơ hội sau.

## 8. Chọn chiến lược theo loại đồng bộ

| Loại việc | Android | iOS | Kết luận thiết kế |
| --- | --- | --- | --- |
| Text note nhỏ, user đang mở app | Sync foreground + enqueue fallback WorkManager nếu bị gián đoạn | Sync foreground + durable outbox, schedule BG refresh/processing phù hợp | Ưu tiên phản hồi người dùng, không chờ background wake |
| Text note nhỏ, app đã background | One-time WorkManager có `CONNECTED` | BGAppRefresh nếu đủ ngắn và hợp lý, hoặc BGProcessing theo workload | Không đặt lịch chính xác |
| Đính kèm ảnh lớn, không cấp bách | WorkManager với `UNMETERED`/`CHARGING` khi user policy yêu cầu | BGProcessing có network/power flags, **hoặc** background URLSession cho truyền tệp | Tách khâu chuẩn bị và vận chuyển |
| Chỉ xử lý local (nén ảnh/cleanup) | WorkManager với storage/charging/battery constraints | BGProcessing với external power nếu thích hợp | Không yêu cầu network vô cớ |
| Tác vụ phải chạy đúng giờ | Không dùng WorkManager để bảo đảm deadline chính xác | Không dùng BGTaskScheduler để bảo đảm deadline chính xác | Chuyển yêu cầu sản phẩm thành cơ chế có policy phù hợp |
| Cập nhật nhỏ theo cơ hội | One-time/periodic WorkManager tùy use case | BGAppRefresh | Best-effort, không đòi chu kỳ cố định |
| Transfer cần sống qua suspend | WorkManager kết hợp phù hợp với network/upload API | Background URLSession file upload/download | Scheduler và transfer subsystem là các lớp riêng |
| User bấm “Đồng bộ ngay” | Foreground sync, WorkManager fallback | Foreground async sync, BG fallback | UX cần progress/timeout/cancel riêng |
| User logout hoặc revoke access | Stop relevant work/lock outbox; không xóa dữ liệu sai policy | Cancel/avoid submit, giữ/clear theo account policy | Backend token không được cross-account |

## 9. WorkManager: điều kiện Android cho text và ảnh

`WorkManager` có `Constraints` cho network, pin không thấp, sạc, device idle và dung lượng không thấp. Khi gắn nhiều ràng buộc vào cùng `WorkRequest`, **tất cả phải được thỏa**. Nguồn: [Android — Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work).

### 9.1. Kotlin: tách hai requests theo đặc tính payload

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

const val ACCOUNT_KEY = "account_id"

fun scheduleNotebookSync(
    context: Context,
    accountId: String
) {
    val workManager = WorkManager.getInstance(context)

    val textConstraints = Constraints.Builder()
        .setRequiredNetworkType(NetworkType.CONNECTED)
        .build()

    val photoConstraints = Constraints.Builder()
        .setRequiredNetworkType(NetworkType.UNMETERED)
        .setRequiresCharging(true)
        .setRequiresStorageNotLow(true)
        .build()

    val textWork =
        OneTimeWorkRequestBuilder<TextSyncWorker>()
            .setInputData(
                workDataOf(ACCOUNT_KEY to accountId)
            )
            .setConstraints(textConstraints)
            .setBackoffCriteria(
                BackoffPolicy.EXPONENTIAL,
                30,
                TimeUnit.SECONDS
            )
            .addTag("sync_text")
            .build()

    val photoWork =
        OneTimeWorkRequestBuilder<PhotoSyncWorker>()
            .setInputData(
                workDataOf(ACCOUNT_KEY to accountId)
            )
            .setConstraints(photoConstraints)
            .setBackoffCriteria(
                BackoffPolicy.EXPONENTIAL,
                30,
                TimeUnit.SECONDS
            )
            .addTag("sync_photo")
            .build()

    workManager.enqueueUniqueWork(
        "notebook_text_" + accountId,
        ExistingWorkPolicy.KEEP,
        textWork
    )
    workManager.enqueueUniqueWork(
        "notebook_photo_" + accountId,
        ExistingWorkPolicy.KEEP,
        photoWork
    )
}
~~~

`TextSyncWorker` và `PhotoSyncWorker` là classes **do dự án cài đặt**, không có sẵn trong WorkManager. `accountId` trong unique work names là ví dụ định danh scope; production nên dùng **opaque tenant/account identifier** không chứa PII/token, và không log raw names. WorkManager `Data` chỉ chứa scope/ID, **không chứa file ảnh 40 MB hoặc access token**.

### 9.2. UNMETERED không phải luôn đồng nghĩa Wi-Fi

`NetworkType.UNMETERED` có nghĩa network được OS coi là **không tính phí theo mức dùng**; Wi-Fi có thể được đánh dấu metered, và các kết nối khác có thể được coi unmetered. `NetworkType.CONNECTED` không đảm bảo DNS/TLS/API server đang truy cập thành công. Kiểm network ở tầng HTTP, retry theo lỗi thật. UX “chỉ Wi-Fi” nên được diễn đạt chính xác với chính sách OS hoặc phải có layer kiểm bổ sung.

### 9.3. Tránh constraint quá khắt khe

- `setRequiresBatteryNotLow(true)` theo trạng thái “battery not low” của hệ thống, **không phải ngưỡng phần trăm cố định**.
- `setRequiresCharging(true)` đợi sạc.
- `setRequiresStorageNotLow(true)` tránh chạy khi storage bị hệ thống đánh dấu thấp, nhưng không thay bước kiểm đủ bytes cho file.
- `setRequiresDeviceIdle(true)` đòi device idle, có thể trì hoãn nhiều giờ.
- **Text 2 KB** thường chỉ cần connectivity; **ảnh 40 MB** có thể đợi unmetered/sạc nếu user đã chọn chính sách này.

Không áp `requiresCharging` lên mọi ghi chú rồi gọi mọi trì hoãn là lỗi backend. Nếu user bấm “Đồng bộ ngay qua dữ liệu di động”, cần cho user biết phí/energy và **chủ động cho phép** policy phù hợp, không âm thầm bỏ tùy chọn tiết kiệm.

## 10. Unique Work và lỗ hổng enqueue với KEEP

`enqueueUniqueWork(name, ExistingWorkPolicy.KEEP, request)` giúp tránh tạo hàng trăm requests cùng tên khi người dùng đang gõ. Nhưng `KEEP` chỉ giữ work hiện có, **không cam kết nó sẽ nhìn thấy mọi outbox operation mới**:

~~~text
t0: Outbox PENDING chứa OP-1.
t1: Worker bắt đầu, snapshot batch [OP-1].
t2: User sửa tiếp, OP-2 được commit.
t3: App enqueueUniqueWork KEEP; worker còn RUNNING.
t4: KEEP bỏ request mới.
t5: Worker chốt OP-1, Result.success().
t6: OP-2 còn PENDING nếu không có re-trigger.
~~~

Để tránh:

1. Worker có **bounded drain loop** kiểm lại outbox sau mỗi batch khi còn budget.
2. Coordinator khi worker chuyển terminal state có thể **re-enqueue** nếu outbox còn eligible records.
3. Mỗi event local edit, app foreground, network/account state change đều có **reconciliation** để outbox pending không bị “kẹt”.
4. Dùng quan sát WorkInfo với repository state thay vì tin chỉ có một lần enqueue.
5. Không tạo vòng enqueue liên tục nếu policy user/charging/network chưa thỏa; chỉ re-trigger theo điều kiện/cadence hợp lý.

### 10.1. So sánh ExistingWorkPolicy

| Policy | Hành vi | Cảnh báo |
| --- | --- | --- |
| `KEEP` | Giữ chuỗi work active cũ | Có thể bỏ request mới khi worker đang chạy |
| `REPLACE` | Cancel chuỗi cũ, enqueue mới | Khi user gõ liên tục sẽ stop upload đang xử lý |
| `APPEND` | Tạo work phụ thuộc work trước | Failed/cancelled prerequisites có thể làm work mới không chạy |
| `APPEND_OR_REPLACE` | Cho phép chuỗi mới không phụ thuộc chain đã failed/cancelled | Không giải quyết outbox conflicts/idempotency |
| Unique periodic | Quản lý công việc lặp theo chu kỳ | Không thay one-time sync do local edit |

Đừng xem unique work là exactly-once execution. Worker có thể chạy lại sau process kill/constraint loss. **Outbox operationId** và server idempotency mới tránh dữ liệu bị tạo trùng.

## 11. Android: CoroutineWorker và engine đồng bộ độc lập UI

Một `CoroutineWorker` nên ngắn gọn, chỉ nhận scope/ID rồi gọi `SyncEngine` có cancellation, idempotency và lease. Worker không biết cách merge ghi chú ngoài contract của engine.

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException

sealed interface BatchOutcome {
    data object Drained : BatchOutcome
    data object MoreEligible : BatchOutcome
    data object TransientFailure : BatchOutcome
    data object AuthBlocked : BatchOutcome
    data object ConflictRecorded : BatchOutcome
}

interface NotebookSyncEngine {
    suspend fun drainBoundedBatch(
        accountId: String,
        kind: String
    ): BatchOutcome
}

class TextSyncWorker(
    context: Context,
    params: WorkerParameters,
    private val engine: NotebookSyncEngine
) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        val accountId = inputData.getString(
            ACCOUNT_KEY
        ) ?: return Result.failure()

        return try {
            when (engine.drainBoundedBatch(accountId, "TEXT")) {
                BatchOutcome.Drained -> Result.success()
                BatchOutcome.MoreEligible ->
                    Result.success() // coordinator re-enqueues
                BatchOutcome.TransientFailure -> Result.retry()
                BatchOutcome.AuthBlocked -> Result.success()
                BatchOutcome.ConflictRecorded -> Result.success()
            }
        } catch (cancel: CancellationException) {
            throw cancel // cooperative cancellation
        }
    }
}
~~~

**Không thể copy nguyên class này vào app chưa cấu hình DI:** vì `CoroutineWorker` mặc định dùng constructor `(Context, WorkerParameters)`, thêm `NotebookSyncEngine` cần **custom WorkerFactory** hoặc Hilt/WorkManager integration. `PhotoSyncWorker` tương tự nhưng xử lý `kind="PHOTO"` và payload file. Các lỗi IOException/HTTP cần được phân loại trong engine, không để một lỗi 401 chạy lại như transient timeout.

### 11.1. Trạng thái domain và trạng thái scheduler không trùng nhau

Ví dụ `BatchOutcome.AuthBlocked` khiến Worker trả `Result.success()` **về mặt kết thúc scheduling attempt**, nhưng outbox row vẫn là `BLOCKED_AUTH` và UI hiển thị “Cần đăng nhập lại”. `ConflictRecorded` tương tự: phải giải quyết baseRevision/merge, không retry tự động cùng payload.

`BatchOutcome.MoreEligible` minh họa một batch có giới hạn: chọn `Result.success()` chỉ khi **coordinator đã được thiết kế re-enqueue**. Một lựa chọn khác là worker tiếp tục xử lý nhiều batches trong giới hạn thời gian. Không mượn `Result.retry()` cho mọi trường hợp còn pending vì retry có exponential backoff và mang nghĩa lỗi.

### 11.2. Không lấy “current user” tại lúc chạy để đổi chủ sở hữu

Tài khoản `test-A` có thể logout và `test-B` login lúc work bắt đầu. Worker phải đọc accountId đã được chốt/row owner và **kiểm quyền truy cập hiện tại cho chính account đó**. Nếu A không còn session hợp lệ, đánh `BLOCKED_AUTH`, không dùng B token để gửi NOTE-204.

## 12. Android: điều kiện mất khi Worker đang chạy

WorkManager có thể **stop một worker** khi request bị cancel, constraint mất, hoặc OS áp execution limit. Tài liệu Android nêu rõ `Result` trả về **sau khi Worker đã nhận stop** có thể bị WorkManager bỏ qua vì work đã được xem là stopped. Nguồn: [Managing Work — Stop a running worker](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work).

~~~text
08:10  CONNECTED đạt: Worker nhận OP-TEXT-204.
08:11  HTTP request bắt đầu.
08:12  Mạng rớt, WorkManager stop worker.
08:12  Server có thể đã commit nhưng ACK mất.
08:30  Mạng trở lại; worker được chạy lại khi OS cho phép.
08:30  Client gửi lại cùng OP-TEXT-204 operationId.
08:31  Server trả ACK cũ thay vì tạo ghi chú thứ hai.
08:31  Local DB đánh ACKED.
~~~

### 12.1. Cooperative stop trong engine

- Cho coroutine cancellation truyền qua, **không nuốt `CancellationException`**.
- Không giữ transaction DB mở qua network call dài.
- Đóng file/stream/DB cursor khi dừng.
- Ghi ACK sau response hợp lệ; chưa có ACK vẫn giữ operation pending.
- Dùng `leaseUntil` để công việc bị process kill không kẹt trạng thái `LEASED` mãi.
- Nếu đã gửi một phần ảnh, giữ `uploadId`/part IDs bền vững để resume hoặc kiểm với server.
- Không tạo coroutine “fire and forget” sống ngoài worker scope.

### 12.2. Worker stopped không phải user xóa ý định đồng bộ

Nếu user chỉ đổi network hoặc OS stop, **outbox vẫn còn**. Hủy WorkRequest chỉ hủy cơ hội thực thi; muốn xóa business intent phải có hành động riêng được phân quyền. Nếu user đăng xuất và chọn xóa dữ liệu local của A, đó là **deletion policy** khác với scheduler cancellation.

## 13. Android: phân loại lỗi và retry có ngân sách

`Result.retry()` với `BackoffPolicy.LINEAR/EXPONENTIAL` khiến WorkManager thử lại theo lịch tối ưu của OS. Nó **không cam kết retry đúng 30 giây sau**; còn Doze, quota, constraints, job scheduling và trạng thái app. Tài liệu WorkManager có giới hạn backoff tối thiểu và mặc định, cần đọc theo phiên bản thư viện.

| Lỗi | Trạng thái domain phù hợp | Lịch chạy |
| --- | --- | --- |
| Timeout, DNS tạm, mất Wi-Fi | `PENDING` + `RETRYABLE` | Backoff có jitter khi phù hợp |
| HTTP 500/503 | `PENDING`, service unavailable | Retry có giới hạn, tránh đồng loạt |
| HTTP 429 | `PENDING`, rate limited | Tôn trọng `Retry-After`/policy server |
| HTTP 401 | `BLOCKED_AUTH` nếu không refresh token A được | Chờ A đăng nhập, không retry mù |
| HTTP 403 | `FAILED_FINAL` hoặc `BLOCKED_PERMISSION` | Dừng/điều tra quyền |
| HTTP 409/412 | `CONFLICT` và server revision | Merge/UX, không overwrite |
| HTTP 400/422 | `FAILED_FINAL` vì payload invalid | Không loop retry cùng payload |
| File ảnh đã mất | `NEEDS_REPAIR` | Không gửi fake/empty file |
| TLS/cert không hợp lệ | `SECURITY_FAILURE` | Không disable TLS để “chạy được” |
| OS stop/cancel | Không có ACK; lease expire | Retry khi OS/owner cho phép |
| No pending operations | `DRAINED` | Worker success, không network |

### 13.1. RetryAfter không đồng nghĩa setInitialDelay chính xác

Nếu server trả `Retry-After`, lưu thời điểm sớm nhất eligible trong outbox và lập lịch phù hợp. `setInitialDelay` chỉ là **độ trễ tối thiểu**; OS có thể bắt đầu muộn hơn. Không tự dùng `Thread.sleep/retry loop` trong worker để giữ CPU cả tiếng. Với cùng API, retry không nên làm mất operationId hay tăng business revision giả.

### 13.2. Tránh thundering herd

Nếu 1.000 máy cùng online sau sự cố, retry đúng cùng mốc có thể làm server quá tải. Phối hợp `Retry-After`, jitter và retry budget, giới hạn concurrency/batch size; không tạo hàng nghìn WorkRequests chỉ vì nhiều note đã sửa.

### 13.3. Thứ tự ảnh và text

Nếu server cần NOTE-204 remote tồn tại trước khi nhận PHOTO-204, outbox phải mô hình hóa dependency:

~~~text
OP-TEXT-204 (UPSERT_NOTE, base rev-7)
       |
       | server ACK -> remote noteId/rev
       v
OP-PHOTO-204 (UPLOAD_ATTACHMENT to remote noteId)
       |
       | final ACK
       v
NOTE-204 fully synced
~~~

WorkManager **work chaining** có thể sắp thứ tự scheduler tasks, nhưng **không thay dependency state trong repository**: nếu app bị kill, user chỉnh thêm nội dung hoặc server conflict, outbox phải quyết định operation nào có thể gửi. Có thể chạy hai workers riêng nhưng photo worker cần kiểm note remote ID trước upload.

## 14. Periodic work, expedited work và giới hạn thời gian

`PeriodicWorkRequest` có **repeat interval tối thiểu 15 phút** theo WorkManager; Doze và điều kiện pin/mạng có thể làm chạy muộn hoặc bỏ một cơ hội. Dù set 15 phút, không được hứa “cứ đúng 15 phút ghi chú sẽ đồng bộ”. Với outbox được tạo khi user bấm Lưu, **one-time unique work** thường phù hợp hơn định kỳ polling mọi 15 phút.

| Loại | Khi dùng | Không dùng để |
| --- | --- | --- |
| One-time Worker | Sync khi có pending notes/attachments | Đảm bảo tới server đúng thời điểm cố định |
| Periodic Worker | Đối soát, maintenance ít cấp bách | Thay event-driven outbox cho mỗi edit |
| Expedited Worker | Công việc ngắn, quan trọng và user-visible khi phù hợp, chịu quota | Ép upload 40 MB chạy bất chấp battery/network policy |
| Long-running Worker | Công việc dài có cơ chế foreground khi phù hợp và tuân giới hạn OS | Đảm bảo không bao giờ bị hệ thống stop |
| Foreground sync | User nhấn “Đồng bộ ngay” khi app đang mở | Trông vào BGTaskScheduler/WorkManager cho tiến độ tức thời |

### 14.1. Đừng biến việc trì hoãn thành “dịch vụ chạy ngầm” vô hạn

WorkManager có thể hỗ trợ long-running worker với foreground notification, nhưng Android hiện đại có quota/FGS restrictions và background execution policies. Một note text 2 KB không cần foreground service; một ảnh 40 MB có thể dùng upload chia phần/resume hoặc phù hợp API chuyển tải khác thay vì giữ sensor/CPU thức cả buổi. App cần rõ lý do user-visible và xử lý stop/cancellation dù là long-running.

### 14.2. Chính sách user khác lựa chọn của OS

Nếu user chọn “đợi mạng không đo phí”, hệ điều hành có thể vẫn trì hoãn dù network đã unmetered vì Doze/quotas. Nếu user chọn “đồng bộ qua mọi mạng”, OS cũng có thể trì hoãn background work; UX không được hứa deadline từ cài đặt của user.

## 15. Android: trạng thái WorkInfo, log và giao diện

WorkManager có `WorkInfo.State.ENQUEUED/RUNNING/BLOCKED/SUCCEEDED/FAILED/CANCELLED` và API quan sát theo work ID/name. Đó là trạng thái **cơ chế chạy**. Outbox có `PENDING/LEASED/ACKED/BLOCKED_AUTH/CONFLICT` là trạng thái **dữ liệu**.

~~~text
WorkInfo.ENQUEUED, outbox OP-1 PENDING:
    "Đã lưu trên máy, chờ điều kiện đồng bộ"

WorkInfo.RUNNING, outbox OP-1 LEASED:
    "Đang đồng bộ" (progress có ý nghĩa)

WorkInfo.SUCCEEDED, outbox OP-1 ACKED,
OP-2 PHOTO-204 still PENDING:
    "Văn bản đã đồng bộ · Ảnh còn chờ"

WorkInfo.SUCCEEDED, outbox OP-1 BLOCKED_AUTH:
    "Cần đăng nhập lại" (không phải "Đã đồng bộ")

WorkInfo.CANCELLED, outbox still PENDING:
    "Chưa đồng bộ" (trừ khi user xóa nghiệp vụ)
~~~

### 15.1. Các metric cần ghi

- `workId`/opaque unique name (không PII), enqueueAt, actualStartAt/EndAt, attempt count, stop reason.
- Work constraints tại thời điểm enqueue và input policy version.
- Pending operation count/bytes, oldest pending age, time-to-first-attempt, time-to-ACK.
- HTTP response category/bytes/retries và `operationId` đã hash/scope phù hợp.
- Những lần cancel do constraint loss hoặc app policy.
- Việc đọc local DB/upload có thể fail vì disk/keychain chưa sẵn.
- Không log note text, ảnh, access token, account email, signed URLs hoặc các trường có thể lộ dữ liệu riêng tư.

### 15.2. UI có thể giải thích lý do chờ nhưng không “bịa” OS status

App có thể biết user policy (chỉ unmetered/charging), network type hiện tại và WorkInfo đang ENQUEUED. Nhưng **không phải lúc nào cũng biết chính xác OS hoãn vì quota/Doze/lý do nội bộ**. Vì vậy copy nên nói “Đang chờ điều kiện phù hợp” thay vì khẳng định “OS sẽ chạy trong 2 phút”.

## 16. Android: Doze, reboot, force-stop và truy cập dữ liệu sau unlock

- WorkManager lưu scheduling metadata và có cơ chế phục hồi qua **app process death/reboot** theo giới hạn API, nhưng không bảo đảm work chạy ngay.
- Doze, App Standby Buckets, battery saver và quota theo target/OS/vendor có thể trì hoãn thực thi.
- Nếu user **force-stop** app, hệ thống hạn chế các công việc nền; WorkManager có thể reconcile khi app chạy lại, không được hứa background job vẫn chạy đúng lịch sau force-stop.
- Trước khi user mở khóa máy sau reboot, **credential-encrypted storage** có thể chưa truy cập được; worker không được coi token/DB luôn sẵn trong mọi giai đoạn boot.
- Không yêu cầu người dùng tắt mọi tối ưu pin hoặc xin exemption không phù hợp chỉ để background sync nhanh hơn.
- `INTERNET`/TLS/network policy và quyền của backend vẫn cần thiết dù WorkManager là API nội bộ app.
- Nếu OS kill quá trình, outbox operation đã commit và lease expiry cho phép phục hồi; Worker RAM không phải nơi giữ duy nhất state.

**Tổng kết Android:** WorkManager làm tốt phần quản lý công việc bền vững, điều kiện và retry scheduling. **Nó không thay server ACK, local transaction, account scope, retry classification và cơ chế khôi phục sau gián đoạn.**

## 17. iOS: chọn BGAppRefreshTask hay BGProcessingTask

Apple `BackgroundTasks` có nhiều loại công việc, không phải tất cả cùng mục đích:

| Loại iOS | Dùng cho | Không nên hứa |
| --- | --- | --- |
| `BGAppRefreshTask` | Refresh/sync nhỏ, ngắn, opportunistic | Không phải upload ảnh lớn kéo dài |
| `BGProcessingTask` | Xử lý/sync nặng hơn khi OS cấp thời gian | Không chạy ngay lúc cắm sạc hoặc có Wi-Fi |
| Background `URLSession` | Upload/download file dưới sự điều phối của hệ thống | Không tự resolve conflict hay bảo đảm sau user force-quit |
| Foreground async sync | Người dùng bấm “Đồng bộ ngay” | Không được phép sống vô hạn sau app kill |
| `BGContinuedProcessingTask` trên OS hỗ trợ | Một số công việc bắt đầu ở foreground, tiếp tục khi app vào background | Không thay thế các yêu cầu trì hoãn thông thường |

`BGProcessingTask` có thể chạy trong khoảng thời gian dài hơn `BGAppRefreshTask`, nhưng **OS vẫn được quyền dừng**. Apple mô tả processing tasks hoạt động khi điều kiện hệ thống phù hợp và có thể bị ngắt khi người dùng bắt đầu dùng thiết bị. Nguồn: [BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks), [BGProcessingTask](https://developer.apple.com/documentation/backgroundtasks/bgprocessingtask).

### 17.1. Background Modes cho từng loại

- `BGAppRefreshTask` cần capability **Background fetch** (`UIBackgroundModes: fetch`) khi dùng theo guidance tương ứng.
- `BGProcessingTask` cần **Background processing** (`UIBackgroundModes: processing`).
- `BGTaskSchedulerPermittedIdentifiers` liệt kê tất cả task IDs được đăng ký.
- App phải đăng ký launch handlers theo đúng IDs khi khởi chạy, **không đăng ký trong mỗi SwiftUI body/render**.
- Các background modes **không** giống runtime permission dialog và không làm app được chạy nền vô hạn.

### 17.2. Chọn cho FieldNotes

- NOTE-204 text 2KB: sync foreground nếu app đang mở; background refresh/processing nếu có cơ hội và hợp use case.
- PHOTO-204 40MB: background URLSession file upload khi thích hợp, BGProcessing cho chuẩn bị/điều phối batch và các tác vụ local.
- Không ép BGAppRefresh thực hiện nén ảnh/video hoặc network upload không giới hạn.
- Không chạy một BG task riêng cho **mỗi** operationId; nhóm việc theo loại/ưu tiên và lưu operations trong outbox.

## 18. iOS: Info.plist và launch handler được đăng ký sớm

Ví dụ bundle identifier giả định `com.example.fieldnotes`, task type cố định `com.example.fieldnotes.sync-processing`:

~~~xml
<!-- Configure Background Modes in Xcode for target -->
<key>BGTaskSchedulerPermittedIdentifiers</key>
<array>
    <string>com.example.fieldnotes.sync-processing</string>
</array>

<key>UIBackgroundModes</key>
<array>
    <string>processing</string>
</array>
~~~

Nếu app dùng BGAppRefresh thêm một identifier riêng và Background fetch capability; ví dụ trên **chỉ** cho phép một `BGProcessingTask`.

### 18.1. Swift: đăng ký handler một lần ở application launch

~~~swift
import BackgroundTasks
import Foundation

enum NotebookBGIdentifiers {
    static let processing =
        "com.example.fieldnotes.sync-processing"
}

final class NotebookBackgroundRegistration {
    let handler: NotebookProcessingHandler

    init(handler: NotebookProcessingHandler) {
        self.handler = handler
    }

    func registerAtLaunch() -> Bool {
        let processingHandler = handler
        return BGTaskScheduler.shared.register(
            forTaskWithIdentifier:
                NotebookBGIdentifiers.processing,
            using: nil
        ) { [processingHandler] rawTask in
            guard let task = rawTask as? BGProcessingTask
            else {
                rawTask.setTaskCompleted(success: false)
                return
            }
            processingHandler.handle(task)
        }
    }
}
~~~

`NotebookProcessingHandler` là class do dự án cài đặt tại mục 20. Gọi đăng ký **trước khi hoàn tất `applicationDidFinishLaunching`** theo app lifecycle; không gọi mỗi khi SwiftUI scene active. Apple ghi rõ đăng ký task ID trùng lần thứ hai có thể khiến app bị kill, và `register` trả `false` nếu ID không nằm trong `BGTaskSchedulerPermittedIdentifiers`. Nguồn: [BGTaskScheduler.register](https://developer.apple.com/documentation/backgroundtasks/bgtaskscheduler/register%28fortaskwithidentifier%3Ausing%3Alaunchhandler%3A%29).

**Không** tạo một ID `sync-note-204`, `sync-note-205` cho từng ghi chú: danh sách permitted identifiers là cấu hình application/task type, còn per-note work nằm trong persistent outbox.

### 18.2. Lúc task được launch không phải lúc user bấm Lưu

User sửa note lúc 08:00; iOS có thể không launch task trong nhiều giờ vì battery/usage/idle. Một launch handler **phải đọc outbox mới nhất** chứ không xử lý snapshot ghi chú được capture trong closure từ 08:00. BG task callback có thể chạy khi process được OS mở lại và UI không có mặt.

## 19. iOS: submit BGProcessingTaskRequest đúng nghĩa “đề xuất cơ hội”

~~~swift
import BackgroundTasks
import Foundation

func scheduleNotebookProcessing() throws {
    let request = BGProcessingTaskRequest(
        identifier: NotebookBGIdentifiers.processing
    )
    request.requiresNetworkConnectivity = true

    // Only when data/user policy needs charging:
    request.requiresExternalPower = false

    // Earliest time, not an execution deadline.
    request.earliestBeginDate =
        Date(timeIntervalSinceNow: 15 * 60)

    try BGTaskScheduler.shared.submit(request)
}
~~~

**Chú ý ba điều:**

1. `requiresNetworkConnectivity=true` yêu cầu kết nối mạng, **không** đồng nghĩa Wi-Fi/unmetered hay server reachable.
2. `requiresExternalPower=false` nghĩa là không có yêu cầu cắm sạc do app đặt; **không bảo đảm iOS chạy task khi pin thấp**. `true` giúp defer cho thiết bị có nguồn điện ngoài.
3. `earliestBeginDate` là mốc *không chạy sớm hơn*, **không phải giờ hệ thống cam kết chạy**. Apple công bố rõ: không bảo đảm launch tại date đó. Xem [earliestBeginDate](https://developer.apple.com/documentation/backgroundtasks/bgtaskrequest/earliestbegindate).

`submit` có thể ném lỗi `notPermitted` nếu thiếu Background Mode/identifier, `tooManyPendingTaskRequests` hoặc `unavailable`. Giữ outbox, log lý do không nhạy cảm và thử schedule lại tại một event phù hợp. Không gọi `submit` cho từng ký tự gõ hay spam để “đánh thức” OS. Nguồn: [BGProcessingTaskRequest](https://developer.apple.com/documentation/backgroundtasks/bgprocessingtaskrequest), [BGTaskScheduler.Error](https://developer.apple.com/documentation/backgroundtasks/bgtaskscheduler/error).

### 19.1. Chiến lược nếu text và ảnh cần chính sách khác nhau

Một request `requiresExternalPower=true` cho toàn bộ sổ tay có thể làm **text 2KB** cũng phải chờ sạc dù text chỉ cần network. Có các lựa chọn:

- Hai task **types/identifiers** được đăng ký riêng cho text ngắn và ảnh lớn, nếu thực sự có workload khác nhau.
- Một processing task chỉ yêu cầu network; engine tự lọc eligible operations theo **user power policy** và để ảnh chờ. Đây là **app-side policy**, không tương đương constraint OS.
- Text sync foreground/refresh; ảnh chuyển bằng background URLSession, có policy network phù hợp.

Không cố khai báo `requiresBatteryNotLow` hoặc `requiresStorageNotLow` trên `BGProcessingTaskRequest`: API không có hai properties tương đương WorkManager. Kiểm pin/storage và lựa chọn hoãn ở app nếu nghiệp vụ cần, trong khi OS vẫn có quyền hoãn riêng.

## 20. iOS: expiration handler và hoàn tất đúng một lần

`BGTask` cung cấp một khoảng xử lý giới hạn và có thể hết hạn. `expirationHandler` phải được thiết lập sớm để dừng I/O/DB an toàn. `setTaskCompleted(success:)` được gọi **đúng một lần** sau khi đã ghi kết quả một batch hoặc khi xử lý bị hủy.

Ví dụ dùng callback interface để minh họa, engine phải có synchronization/cancellation và không đè phiên mới:

~~~swift
import BackgroundTasks
import Foundation

// Project-specific interface; not an Apple API.
protocol NotebookBackgroundEngine: AnyObject {
    func drainBoundedBatch(
        completion: @escaping (Bool) -> Void
    )
    func cancelCurrentBatch()
}

final class CompleteBGTaskOnce {
    private let lock = NSLock()
    private var done = false
    private let task: BGTask

    init(task: BGTask) {
        self.task = task
    }

    func finish(success: Bool) {
        lock.lock()
        if done {
            lock.unlock()
            return
        }
        done = true
        lock.unlock()
        task.setTaskCompleted(success: success)
    }
}

final class NotebookProcessingHandler {
    private let engine: NotebookBackgroundEngine

    init(engine: NotebookBackgroundEngine) {
        self.engine = engine
    }

    func handle(_ task: BGProcessingTask) {
        let once = CompleteBGTaskOnce(task: task)

        task.expirationHandler = { [engine] in
            engine.cancelCurrentBatch()
            once.finish(success: false)
        }

        engine.drainBoundedBatch { success in
            // Success for this finite execution only.
            // Outbox may still have pending operations.
            once.finish(success: success)
        }
    }
}
~~~

**Ranh giới của sườn:** `NotebookBackgroundEngine` phải thật sự thread-safe, serial/actor-isolated và hỗ trợ **runId/cancellation token riêng** cho từng lần chạy, để expiration của task cũ không cancel nhầm batch mới. Swift 6 strict concurrency có thể đòi actor/Sendable adapters tương ứng; ví dụ `NSLock` chỉ bảo vệ **setTaskCompleted một lần**, không bảo vệ toàn bộ repository. Không chạy CPU/HTTP trên main thread và không giữ Core Data transaction mở xuyên network.

### 20.1. Completed task không có nghĩa toàn sổ tay synced

Nếu engine đã ACK text nhưng ảnh đang chờ unmetered/charging, task có thể hoàn tất thành công về **lần xử lý đã được cấp thời gian**. UI vẫn phải hiện text `ACKED`, photo `PENDING`. Nếu task hết hạn khi upload dở, giữ operationId/lease, không xóa local file.

### 20.2. Đừng cố gia hạn task vô hạn

Khi OS gọi expiration, hủy công việc có kiểm soát và kết thúc task. Không gọi `beginBackgroundTask` lặp vô hạn hoặc chạy vòng Timer để “hack” thời gian. Chia batch/chunk và dựa vào persistent outbox/next opportunity.

## 21. BGAppRefreshTaskRequest cho những cập nhật ngắn

Một refresh task có thể được submit như sau, **sau khi đã đăng ký identifier và handler `BGAppRefreshTask` riêng**:

~~~swift
import BackgroundTasks

let request = BGAppRefreshTaskRequest(
    identifier: "com.example.fieldnotes.refresh"
)
request.earliestBeginDate =
    Date(timeIntervalSinceNow: 60 * 60)

do {
    try BGTaskScheduler.shared.submit(request)
} catch {
    // Keep local outbox and record scheduling failure.
}
~~~

Phải enable `Background fetch` và khai báo `com.example.fieldnotes.refresh` trong `BGTaskSchedulerPermittedIdentifiers`. Handler cũng phải gắn `expirationHandler`/`setTaskCompleted`; không lấy handler `BGProcessingTask` rồi ép cast `BGAppRefreshTask`.

### 21.1. Khi nào không nên dùng refresh?

- Ảnh 40MB cần network upload dài; một refresh window ngắn có thể không đủ.
- Một lần đồng bộ đang có hàng nghìn ghi chú cần resolve conflict.
- User cần phản hồi ngay sau khi bấm Save/Sync: dùng foreground async network với fallback durable outbox.
- Tác vụ chỉ được phép khi có nguồn điện ngoài: `BGAppRefreshTaskRequest` không có `requiresExternalPower` tương tự processing request.

### 21.2. Task refresh chỉ là một cơ hội được cấp

`setTaskCompleted(success: true)` cho biết việc xử lý trong window ngắn đã hoàn thành. Nó không bảo đảm app được chạy lại vào một thời gian cố định và không chứng minh ảnh/text còn pending đã lên server. Nếu outbox còn công việc, lên lịch cơ hội tiếp theo theo policy và không enqueue vô hạn.

## 22. Background URLSession: truyền file lớn không đồng nhất BGTaskScheduler

`URLSessionConfiguration.background(withIdentifier:)` cho phép **HTTP/HTTPS transfers** do hệ thống quản lý ở process khác; upload từ **file** có thể tiếp tục trong nhiều trường hợp app bị suspend/OS terminate. Apple lưu ý: để upload tồn tại khi app thoát, phải dùng **file-based upload**, không chỉ data hoặc stream trong RAM. Nguồn: [Apple — Downloading files in the background](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background).

### 22.1. Swift: chuẩn bị background transfer

~~~swift
import Foundation

final class AttachmentTransferOwner: NSObject,
    URLSessionTaskDelegate {

    private lazy var session: URLSession = {
        let config = URLSessionConfiguration.background(
            withIdentifier:
                "com.example.fieldnotes.attachment-upload"
        )

        // System can delay transfers for better conditions.
        config.isDiscretionary = true
        config.sessionSendsLaunchEvents = true

        return URLSession(
            configuration: config,
            delegate: self,
            delegateQueue: nil
        )
    }()

    func enqueueUpload(
        request: URLRequest,
        durableFile: URL
    ) {
        // Request carries stable operationId.
        // File remains durable until terminal result.
        let upload = session.uploadTask(
            with: request,
            fromFile: durableFile
        )
        upload.resume()
    }

    // Implement URLSession completion, HTTP status/ACK,
    // background event handoff and task-ID mapping.
}
~~~

Đây là **sườn cấu hình**, chưa có delegate xử lý ACK và mapping task→operation. Để chạy production:

1. File phải nằm ở **đường dẫn bền vững**; không dùng `tmp`/`cacheDir` làm bản duy nhất.
2. Ghi `operationId` cố định, durable file path và URLSession task identifier/description mapping để **reconcile sau process restart**.
3. Parse HTTP response/status/body; transfer task “hoàn thành” vẫn có thể là HTTP 409/401/500.
4. Dùng cùng background session identifier khi app được hệ thống relaunch; gắn delegate trước khi nhận events.
5. Xử lý `application(_:handleEventsForBackgroundURLSession:completionHandler:)`/`urlSessionDidFinishEvents(forBackgroundURLSession:)` theo ứng dụng UIKit/SwiftUI adapter.
6. Giữ file/credential có thể truy cập theo Data Protection policy mà không làm giảm bảo mật.
7. Nếu user force-quit, Apple nói hệ thống có thể hủy background transfers và không auto relaunch cho tới khi app được user mở lại; **không hứa ảnh chắc chắn upload khi user đã đóng cưỡng bức**.
8. Với ảnh lớn, kiểm `isDiscretionary`, `allowsCellularAccess`, `allowsExpensiveNetworkAccess`, `allowsConstrainedNetworkAccess` theo user network policy/OS availability.
9. Chỉ set outbox `ACKED` khi server xác nhận operation, không vì `upload.resume()` hoặc file bytes đã được đọc hết.

### 22.2. BGProcessingTask và URLSession kết hợp thế nào?

~~~text
BGProcessingTask:
    inspect eligible outbox operations
    prepare/compress a bounded batch of files
    initiate background URLSession transfers
    persist mapping and stop when time expires

Background URLSession subsystem:
    move HTTP file bytes under system control
    deliver completion events when permitted

App repository:
    on delegate completion, parse server ACK
    persist per-operation status and remote revision
    schedule next eligible batch
~~~

Một `BGProcessingTask` **không cần giữ chạy** tới khi upload ảnh 40MB xong nếu background URLSession đã nhận trách nhiệm truyền file. Ngược lại, URLSession background **không tự giải quyết** conflict/merge/revision và thứ tự note-before-attachment; các logic đó vẫn ở repository/sync engine.

### 22.3. isDiscretionary không giống “Wi-Fi only”

`isDiscretionary=true` cho phép iOS đợi điều kiện thuận lợi cho transfer, không phải một điều kiện `WiFiOnly` bảo đảm; sử dụng các network access policies phù hợp với các loại mạng đắt/constrained và mục tiêu của người dùng. Nếu user muốn đồng bộ ảnh chỉ khi mạng không tính phí, app phải có **policy kiểm và UX minh bạch**, không tuyên bố `requiresNetworkConnectivity=true` đã đáp ứng.

## 23. iOS: pin, Low Data Mode, storage và protected data

`BGProcessingTaskRequest` chỉ có hai flags rõ về network/power, không cung cấp công khai đầy đủ constraints như Android. Ngoài các flags này, iOS tự đánh giá cơ hội chạy theo battery, idle, thói quen sử dụng, quotas và điều kiện hệ thống.

| Điều kiện | Trên iOS | Cách xử lý |
| --- | --- | --- |
| Không có Internet | `requiresNetworkConnectivity` có thể trì hoãn processing task | Chờ, giữ outbox |
| Chưa sạc | `requiresExternalPower` khi user/payload yêu cầu | Không ép task chạy khi chưa đạt |
| Pin thấp | Không có `requiresBatteryNotLow` 1:1 | App-side policy và OS discretion |
| Bộ nhớ gần đầy | Không có `StorageNotLow` 1:1 | Kiểm dung lượng trước tạo file/processing, fail-safe |
| Mạng đo phí | Có network nhưng không hợp photo policy | Check URLSession/network settings |
| Low Data Mode | Có network nhưng restricted/low-data preference | Respect network policy, defer nếu cần |
| Device idle | BGProcessing chạy theo cơ hội hệ thống | Không ép iOS coi thiết bị idle |
| Lock screen | File/Keychain có thể được bảo vệ | Chọn mức Data Protection phù hợp |
| Force quit | Có thể ngăn tự khởi động/truyền tệp nền | Retry khi user mở app |
| Auth hết hạn | Network available nhưng token A không hợp lệ | BLOCKED_AUTH, không dùng B token |
| Anh 40MB ở temp | OS có thể dọn trước upload | Copy vào app-private durable storage |

### 23.1. Không hạ bảo mật để “cho chạy khi khóa máy”

iOS File Protection/Keychain accessibility có thể khiến một số dữ liệu chưa đọc được khi device locked/after reboot until first unlock. Phải thiết kế trạng thái `WAITING_FOR_UNLOCK` hoặc hoãn công việc, chọn `NSFileProtection`/Keychain class theo **threat model và nhu cầu product**, không tự chuyển mọi file và token thành unrestricted để background worker đọc được.

### 23.2. CPU/thermal thay đổi thời điểm xử lý

Một `BGProcessingTask` có thể bị ngắt khi thiết bị không còn idle, OS bị resource pressure hoặc app bị stop. Không mở transaction Core Data/SwiftData suốt một HTTP request; chốt metadata từng operation và giữ khóa/lease có hạn để có thể tiếp tục lần sau.

## 24. iOS: lập lịch lại mà không spam requests

Một task request thành công nghĩa là **OS đã chấp nhận yêu cầu**, không có nghĩa nó đã chạy. Đồng bộ cần coordinator theo data state:

~~~text
Local note edit committed:
    check outbox pending eligible operations
    if no suitable request already pending:
        submit BG task request
    on submission error:
        record non-sensitive issue; outbox remains

BG task launch:
    set expiration handler immediately
    read account-scoped outbox
    process a bounded batch
    commit each server ACK
    set task completed once
    if operations remain, plan next opportunity

App foreground or URLSession event:
    recover expired leases and orphan uploads
    inspect scheduler/pending-task state
    reconcile and submit only when useful
~~~

Có thể dùng `BGTaskScheduler.shared.getPendingTaskRequests` để kiểm requests đang đợi và `cancel(taskRequestWithIdentifier:)` khi policy thực sự thay đổi. Nhưng việc cancel task request **không xóa note/outbox**. Nếu chỉ quan tâm một loại task, không gọi submit mỗi lần foreground mà không xét pending request; OS có giới hạn `tooManyPendingTaskRequests`.

### 24.1. BG task false không tương đương WorkManager Result.retry()

Khi `setTaskCompleted(success: false)` được gọi, iOS nhận biết lần chạy không thành công, nhưng **không tự biến nó thành một quy tắc backoff/mã business giống `Result.retry()`**. App giữ retryAt trong outbox, submit cơ hội mới khi thích hợp; OS vẫn toàn quyền quyết định có launch hay không.

### 24.2. Nếu app có nhiều accounts trên cùng thiết bị

Task identifier vẫn là `com.example.fieldnotes.sync-processing`; trong handler, engine chỉ tìm eligible operations của accounts đang được user/credential policy cho phép. **Không tự xóa account A khi B login** nếu policy local retention cho phép giữ, nhưng tuyệt đối không gửi data A dưới B token. Pending A có thể được đồng bộ sau khi A xác thực lại.

## 25. Quy tắc điều kiện: phần nào đặt ở OS, phần nào ở domain?

Một bảng ánh xạ “BatteryNotLow → requiresExternalPower” là **sai**, vì hai điều kiện không cùng ý nghĩa. Thiết kế một **EligibilityPolicy** độc lập, rồi map phần OS hỗ trợ, giữ phần còn lại ở domain:

| Điều kiện của NOTE-204 | WorkManager OS constraint | BGTaskScheduler OS option | Domain/network layer |
| --- | --- | --- | --- |
| Phải có kết nối | `NetworkType.CONNECTED` | `requiresNetworkConnectivity=true` cho Processing | HTTP thực vẫn có thể timeout |
| Ảnh chỉ khi mạng không đo phí | `NetworkType.UNMETERED` | Không có option trực tiếp tương đương | URLSession network policy/expensive network và user preference |
| Ảnh chỉ khi đang sạc | `RequiresCharging` | `requiresExternalPower=true` | Review user override |
| Pin phải không thấp | `BatteryNotLow` | Không có flag 1:1 | App-side battery/energy policy, OS cũng tự xét |
| Dung lượng ổn | `StorageNotLow` | Không có flag 1:1 | Kiểm bytes/file/DB WAL |
| Chỉ chạy khi device idle | `RequiresDeviceIdle` (khi phù hợp) | Processing theo thời điểm OS xét, không có cùng flag | Không buộc idle thông qua một boolean portable |
| User còn được phép sync | Không phải constraint hệ thống | Không phải task scheduling option | Account/tenant auth tại thời điểm gửi |
| Note trước ảnh | Work chain có thể giúp điều phối | Không có chain tương đương trong BGTaskScheduler | Outbox dependencies là nguồn sự thật |
| Retry sau HTTP 429 | Backoff `Result.retry` cơ bản | Không có retry method đồng dạng | `Retry-After`, nextEligibleAt, bounded retries |
| Data Protection đã mở | Không hoàn toàn tương đương | iOS Keychain/File Protection | Tránh đọc token/file khi không thể |
| Chỉ upload nếu user chưa hủy | Scheduler cancel có thể hỗ trợ | Cancel request có thể hỗ trợ | Domain cancellation state + server policy |

### 25.1. Eligibility không phải WorkManager WorkInfo

Một operation có thể **eligible theo business rules** nhưng scheduler chưa chạy vì Doze/iOS discretion. Ngược lại, BGProcessing có thể được launch khi trong outbox chỉ còn ảnh không phù hợp chính sách (battery/expensive network). Khi đó engine **không làm việc không được phép**, kết thúc window nhẹ nhàng và lên lịch lại khi phù hợp. Không mở rộng network access chỉ vì “OS đã cho chạy”.

### 25.2. Kết hợp AND phải được mô tả rõ

Nếu `PHOTO-204` yêu cầu **UNMETERED và CHARGING**, chỉ đạt một điều kiện chưa đủ:

~~~text
Network metered   + not charging => WAIT
Network unmetered + not charging => WAIT
Network metered   + charging     => WAIT
Network unmetered + charging     => ELIGIBLE

ELIGIBLE != OS has launched a task.
OS task launched != server has acknowledged.
~~~

Trên iOS nếu không thể khai báo `UNMETERED` như WorkManager, domain/network policy vẫn phải **chặn phần photo** cho tới khi user policy được đáp ứng; không nói hệ thống đảm bảo quy tắc đó tuyệt đối chỉ bằng `requiresNetworkConnectivity`.

### 25.3. Kỳ vọng sản phẩm phải là mục tiêu, không phải lời hứa OS

Product có thể đặt mục tiêu “80% ghi chú text được sync trong X giờ sau khi kết nối” để đo bằng field telemetry, nhưng không biến nó thành hard deadline do WorkManager/BGTaskScheduler đảm bảo. Với nghiệp vụ bắt buộc server nhận ngay, cần UX yêu cầu người dùng ở lại màn hình foreground đến khi có ACK hoặc xác nhận rằng thao tác vẫn pending.

## 26. EligibilityPolicy thuần cho unit tests và ứng dụng đa nền tảng

Có thể chia sẻ **quy tắc nghiệp vụ thuần** giữa Android/iOS (hoặc Kotlin Multiplatform/shared test contract) nhưng không cố trừu tượng scheduler vào một API có lịch thực thi bảo đảm.

~~~text
EligibilityInput {
    operationKind: TEXT | PHOTO
    userNetworkPolicy: ANY | UNMETERED_REQUIRED
    userPowerPolicy: NONE | CHARGING_REQUIRED
    observedNetwork: OFFLINE | METERED | UNMETERED | UNKNOWN
    observedCharging: true | false | unknown
    hasAccountAuthorization: true | false
    payloadDurable: true | false
    baseNoteAckedIfAttachment: true | false
}

EligibilityResult {
    ELIGIBLE
    WAITING_NETWORK
    WAITING_CHARGING
    BLOCKED_AUTH
    MISSING_FILE
    WAITING_DEPENDENCY
    WAITING_UNKNOWN_CONDITION
}
~~~

### 26.1. Kotlin function thuần: một rule engine tối thiểu

~~~kotlin
enum class NetworkClass {
    OFFLINE, METERED, UNMETERED, UNKNOWN
}

enum class EligibleDecision {
    ELIGIBLE,
    WAITING_NETWORK,
    WAITING_CHARGING,
    WAITING_DEPENDENCY,
    BLOCKED_AUTH,
    MISSING_FILE
}

data class EligibilityInput(
    val network: NetworkClass,
    val needsUnmetered: Boolean,
    val needsCharging: Boolean,
    val isCharging: Boolean?,
    val authValidForAccount: Boolean,
    val payloadExists: Boolean,
    val dependencyAcked: Boolean
)

fun decideEligibility(
    input: EligibilityInput
): EligibleDecision = when {
    !input.authValidForAccount ->
        EligibleDecision.BLOCKED_AUTH

    !input.payloadExists ->
        EligibleDecision.MISSING_FILE

    !input.dependencyAcked ->
        EligibleDecision.WAITING_DEPENDENCY

    input.network == NetworkClass.OFFLINE ||
    input.network == NetworkClass.UNKNOWN ->
        EligibleDecision.WAITING_NETWORK

    input.needsUnmetered &&
    input.network != NetworkClass.UNMETERED ->
        EligibleDecision.WAITING_NETWORK

    input.needsCharging && input.isCharging != true ->
        EligibleDecision.WAITING_CHARGING

    else -> EligibleDecision.ELIGIBLE
}
~~~

**Giới hạn:** hàm chỉ minh họa logic dựa trên một snapshot của network/charging mà app quan sát được; snapshot có thể lỗi thời vài mili giây sau đó. Nó **không thay** WorkManager constraints, iOS scheduler hoặc HTTP network policy. `dependencyAcked` cho text luôn là `true`; cho attachment phải phản ánh remote note tồn tại. Nếu user policy cần low-battery check riêng, thêm input đó và phân loại unknown theo hướng **không thực hiện việc nặng**.

### 26.2. Test một operation ảnh

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class EligibilityPolicyTest {
    private val waitingPhoto = EligibilityInput(
        network = NetworkClass.UNMETERED,
        needsUnmetered = true,
        needsCharging = true,
        isCharging = false,
        authValidForAccount = true,
        payloadExists = true,
        dependencyAcked = true
    )

    @Test
    fun photoWaitsUntilCharging() {
        assertEquals(
            EligibleDecision.WAITING_CHARGING,
            decideEligibility(waitingPhoto)
        )
    }

    @Test
    fun photoCanProceedAfterCharging() {
        assertEquals(
            EligibleDecision.ELIGIBLE,
            decideEligibility(
                waitingPhoto.copy(isCharging = true)
            )
        )
    }

    @Test
    fun noAccountAuthorizationAlwaysBlocks() {
        assertEquals(
            EligibleDecision.BLOCKED_AUTH,
            decideEligibility(
                waitingPhoto.copy(
                    isCharging = true,
                    authValidForAccount = false
                )
            )
        )
    }
}
~~~

Chỉ unit test policy **không chứng minh OS có thể launch work** và không đo network thực. Tầng integration/field cần test riêng.

## 27. Idempotency: một operation có thể được gửi nhiều lần

Một tình huống phân tán không thể tránh:

~~~mermaid
sequenceDiagram
    participant App as Client Outbox
    participant Net as Network
    participant API as Notebook Server
    App->>Net: PUT note with operationId OP-TEXT-204
    Net->>API: Request delivered
    API->>API: Store update rev-8 + idempotency record
    API--xNet: ACK lost / timeout
    Net--xApp: No response
    Note over App: Keep PENDING; lease will expire
    App->>API: Retry same OP-TEXT-204
    API-->>App: Return recorded ACK rev-8
    App->>App: Commit ACKED once
~~~

### 27.1. Server contract tối thiểu

~~~http
PUT /api/notebooks/NOTE-204
Authorization: Bearer <account-A-token>
Idempotency-Key: OP-TEXT-204
If-Match: rev-7
Content-Type: application/json

{"title":"Bản kiểm tra đường ống",
 "body":"..."}
~~~

Đoạn HTTP ở trên là **request minh họa**, không phải endpoint thật. Backend cần:

- Bắt buộc xác thực và authorize đúng account/tenant/note.
- Uniqueness của `operationId` theo scope đã định, lưu kết quả stable cho duplicate requests.
- Check revision/optimistic concurrency trước khi chấp nhận một **operation mới**.
- Trả cùng ACK/revision cho retry cùng operationId đã commit, không apply sửa lần thứ hai.
- Nếu một operationId cũ được gửi với payload khác, reject theo protocol đã định; không coi là retry hợp lệ.
- Xử lý delete/attachment multi-step uploads theo idempotent server state machines tương ứng.

### 27.2. Retry và edit mới là hai operations khác nhau

Nếu người dùng sửa NOTE-204 lần thứ hai sau khi OP-TEXT-204 đã được tạo:

- Lần sửa mới tạo `OP-TEXT-205` với sequence mới, không sửa payload của `OP-TEXT-204` dưới cùng idempotency key.
- Có thể **coalesce local changes** trước khi gửi nếu chưa request nào lên server, nhưng phải cập nhật operation model/sequence atomically và bảo vệ against in-flight send.
- Khi OP-TEXT-204 đã in-flight, không thay nội dung request để retry thành công lại có payload khác.
- Bảo đảm attachment tham chiếu đúng remote note revision/ID theo contract.

### 27.3. Server ACK mất không nên hiện “Lỗi vĩnh viễn”

Nếu client timeout nhưng server đã ghi, trạng thái đúng là **chưa xác minh ACK**, có thể retry/query operation status; không đưa ra một “lưu thất bại” khẳng định dữ liệu chắc chắn chưa tồn tại. UX có thể hiển thị “Chưa xác nhận đồng bộ; sẽ thử lại” và giữ bản local.

## 28. Bounded batches, leases và khôi phục khi process death

Một outbox operation đang `LEASED` không được kẹt mãi sau khi app bị kill. Thiết kế lease:

~~~text
claim operation where status=PENDING and nextEligibleAt <= now
  OR status=LEASED and leaseUntil < now

in single database transaction:
    status=LEASED
    leaseOwner=opaque run ID
    leaseUntil=now + leaseDuration
    attempts=attempts+1

outside transaction:
    send HTTP with stable operationId

on ACK in another transaction:
    if still same operation/lease semantics:
        status=ACKED, remoteRevision=serverRevision

on transient failure:
    status=PENDING, nextEligibleAt=backoff

on process death:
    stale lease is recovered by a later run
~~~

### 28.1. Vì sao không giữ transaction trong network call?

Một request HTTP có thể kéo dài hoặc bị stop bất cứ lúc nào; nếu mở DB transaction/lock trong toàn bộ thời gian đó, nhiều note edits/UI reads bị chặn, WAL có thể lớn và deadlock/backpressure tăng. Claim nhanh, gửi ngoài transaction, rồi commit từng ACK. Xử lý race khi lease hết hạn và một worker khác claim lại bằng **lease owner token + conditional update**. Dù hai uploads trùng xảy ra trong một race, backend idempotency vẫn phải bảo vệ.

### 28.2. Một batch có giới hạn về công việc

Ví dụ **giới hạn thử nghiệm**:

| Giới hạn | Text | Photo |
| --- | --- | --- |
| Số operations mỗi đợt | 20 | 1–2 |
| Bytes mỗi đợt | 256 KB | ≤50 MB |
| Thời gian app code tự dùng | Có budget ngắn | Cấp work/transfer phù hợp |
| Mạng | CONNECTED | UNMETERED theo policy |
| Sạc | Không bắt buộc | Theo user preference |
| HTTP timeout | Có, không vô hạn | Theo upload/chunk protocol |
| Concurrent requests | Có giới hạn | Thường nhỏ để tránh memory/thermal |

Đây chỉ là giá trị minh họa, **không phải giới hạn do Android/iOS bảo đảm**. Trên iOS, `BGTask` có thể bị expiration trước khi xử lý xong; trên Android, worker có thể bị stop khi constraints mất. Bounded batch làm cả hai có thể tiếp tục được.

### 28.3. Đừng coi work chain là transaction note+photo

WorkManager chain hay nhiều iOS task requests có thể sắp thứ tự các lần thực thi, nhưng không đảm bảo “toàn bộ text+photo được commit nguyên tử” trên server. Nếu server hỗ trợ transaction/manifest protocol, dùng protocol đó; nếu không, UI có trạng thái đồng bộ từng phần và cơ chế retry. **Một note có thể synced text nhưng pending photo**, và người dùng phải nhìn thấy đúng.

## 29. UI/UX: diễn đạt đúng vì sao sổ tay chưa đồng bộ

Một lời hứa sai có thể gây mất niềm tin hơn một lần đồng bộ chậm. Trạng thái UI nên đọc từ **outbox/notes repository**, không lấy trực tiếp từ scheduler.

| Outbox / thiết bị | Thông điệp đề xuất | Nút/hành động phù hợp |
| --- | --- | --- |
| Save transaction thành công, không mạng | “Đã lưu trên máy · Chờ mạng” | Xem/edit offline |
| Text ACKED, ảnh chưa eligible | “Văn bản đã đồng bộ · Ảnh chờ điều kiện” | Xem chính sách ảnh |
| Ảnh đợi unmetered | “Ảnh sẽ tải lên khi có mạng không tính phí” | Cho user đổi lựa chọn |
| Ảnh đợi sạc | “Ảnh sẽ tải lên khi thiết bị được sạc” | Đồng bộ ngay nếu chính sách cho phép |
| BG task submitted, OS chưa launch | “Chờ đồng bộ tự động” | Không hiện đồng hồ đếm ngược giả |
| HTTP đang chạy | “Đang đồng bộ 1/3 mục” | Progress từ bytes/ops thực |
| HTTP timeout, ACK chưa biết | “Chưa xác nhận được đồng bộ · Sẽ thử lại” | Xem trạng thái |
| Conflict rev-7 vs rev-9 | “Có phiên bản khác trên máy chủ” | So sánh/merge |
| Token A hết hạn | “Cần đăng nhập lại tài khoản A” | Đăng nhập đúng tài khoản |
| Server ACK tất cả operations | “Đã đồng bộ” | Thời gian ACK cuối |
| File 40MB mất khỏi local staging | “Không tìm thấy ảnh để tiếp tục tải” | Chọn ảnh lại/khôi phục theo policy |
| User tắt đồng bộ | “Đã lưu trên máy · Đồng bộ đang tạm dừng” | Bật lại rõ ràng |

### 29.1. Tách ba tiến độ

- **Đã lưu trên máy**: transaction local+file durable hoàn tất.
- **Đang xử lý**: scheduler đã cấp thời gian và engine đang làm batch/network; UI chỉ hiển thị progress nếu có bằng chứng thực.
- **Đã đồng bộ**: server ACK đúng operation(s) đã được lưu local.

Một ghi chú có thể chứa 3 operations với chỉ 2 ACKed; hiển thị “2/3 mục đã đồng bộ” hữu ích hơn một spinner quay vô hạn. Nếu ảnh được tải theo chunks, progress network bytes có thể đạt 100% trước **server finalize ACK**, nên chưa chuyển thành `SYNCED`.

### 29.2. Nút đồng bộ thủ công

Nút “Đồng bộ ngay” ở foreground có thể khởi chạy engine với chính sách user cho phép, có progress, timeout và cancel. Nhưng:

- Không bỏ qua người dùng đã chọn “chỉ mạng không đo phí” nếu chưa hỏi.
- Không truy cập ảnh/file thuộc account khác dù token B đang hiện hành.
- Nếu app vào background, duy trì outbox và chuyển cho scheduler/transfer subsystem phù hợp, không tự hứa upload vẫn chạy.
- Không hứa nút nhấn khiến iOS `BGTaskScheduler` launch ngay: **đây là foreground operation** hoặc request cơ hội nền.

## 30. Chiến lược kiểm thử: pure engine, OS scheduler và thiết bị thật

Đừng viết một test UI “mất mạng 10 giây rồi mong BGTask chạy”: nó có thể không tái lập và có thể mất nhiều giờ để OS cấp cơ hội. Chia ba tầng:

| Tầng | Input/điều kiện | Test khẳng định |
| --- | --- | --- |
| **T1 — Unit/deterministic** | Fake clock, fake network, DB/in-memory outbox, fake scheduler | Eligibility, retry, idempotency, conflicts, pending aging, account isolation |
| **T2 — Integration/SDK** | WorkManager test APIs, iOS BGTaskScheduler registration, background URLSession delegates, local DB thực | WorkRequest constraints, callback lifecycle, persistence/restart |
| **T3 — Physical device/OS** | Mạng thật on/off, metered/unmetered, pin/sạc, Low Power/Doze, app lock/reboot | Hành vi hoãn, actual launch latency, battery, duration, partial failures |

Không một tầng nào thay được hai tầng còn lại.

### 30.1. Fake scheduler dùng cho unit tests

Một interface logic chung:

~~~text
BackgroundSchedulerPort {
    requestSync(accountScope, workloadClass)
    cancelSync(accountScope, workloadClass)
    pendingRequests() -> test-facing summary
}

Fake:
    requests[] records scheduling intentions
    simulateLaunch() calls SyncEngine
    simulateExpiration() cancels current run
    advanceFakeClock(duration) changes retry eligibility
    simulateConstraintChange() updates test environment
~~~

Unit test cần assert **enqueue một cách hợp lý**, không assert Android/Apple sẽ chạy tại `08:15`. Simulate launch với dữ liệu outbox, kiểm ACK/retry/leases; khi fake clock tiến 1 giờ, kiểm `nextEligibleAt`. Test expire trước/giữa/sau server ACK.

### 30.2. Cấu hình test giống chính sách thực

Trong field test, nếu user policy yêu cầu ảnh chỉ khi sạc, test phải dùng **không sạc → sạc**, không sửa `requiresExternalPower=false` chỉ để test “đi qua nhanh”. Những test ép OS launch bằng debugger chỉ kiểm handler/lifecycle, không chứng minh scheduler có thể tự launch trong điều kiện đã giả định.

## 31. Android tests với WorkManager test APIs

`androidx.work:work-testing` cung cấp `WorkManagerTestInitHelper` và `TestDriver` để mô phỏng initial delay/constraints/periodic scheduling, không cần đợi mạng hay sạc thật. Nguồn: [Android — Integration tests with WorkManager](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/integration-testing).

### 31.1. Kotlin test minh họa việc đánh dấu constraints đã thỏa

~~~kotlin
import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.work.Configuration
import androidx.work.Constraints
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.Worker
import androidx.work.WorkerParameters
import androidx.work.WorkManager
import androidx.work.testing.WorkManagerTestInitHelper
import kotlinx.coroutines.flow.filterNotNull
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith

class ProbeSuccessWorker(
    context: Context,
    params: WorkerParameters
) : Worker(context, params) {
    override fun doWork(): Result = Result.success()
}

@RunWith(AndroidJUnit4::class)
class WorkConstraintsTest {
    @Test
    fun constrainedRequestRunsWhenTestDriverAllows() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()

        // Must initialize test manager before accessing
        // production WorkManager in this process.
        val config = Configuration.Builder().build()
        WorkManagerTestInitHelper.initializeTestWorkManager(
            context, config
        )

        val work = OneTimeWorkRequestBuilder<
            ProbeSuccessWorker
        >()
            .setConstraints(
                Constraints.Builder()
                    .setRequiredNetworkType(
                        NetworkType.UNMETERED
                    )
                    .setRequiresCharging(true)
                    .build()
            )
            .build()

        val manager = WorkManager.getInstance(context)
        manager.enqueue(work).result.get()

        val driver = checkNotNull(
            WorkManagerTestInitHelper.getTestDriver(context)
        )
        driver.setAllConstraintsMet(work.id)

        val state = runBlocking {
            withTimeout(10_000L) {
                manager.getWorkInfoByIdFlow(work.id)
                    .filterNotNull()
                    .first { it.state.isFinished }
                    .state
            }
        }
        assertEquals(
            androidx.work.WorkInfo.State.SUCCEEDED,
            state
        )
    }
}
~~~

`ProbeSuccessWorker` là worker chỉ dành cho **test project**, được định nghĩa ngay trong ví dụ. Dự án vẫn cần dependency `androidx.work:work-testing`, runtime KTX, coroutines, AndroidX Test và cấu hình runner/initializer thích hợp. `WorkManagerTestInitHelper` chỉ dùng ở môi trường test, không thay WorkManager initializer trong bản Release. Test đợi terminal `WorkInfo` bằng Flow có timeout để tránh assert quá sớm sau `setAllConstraintsMet`; nó không mô phỏng Doze/thermal/pin thật.

### 31.2. Test failure không nên phụ thuộc Internet thật

Engine fake network nên mô phỏng:

1. Server trả 200 + ACK lần đầu.
2. Server commit, **ACK bị drop**, client timeout; retry cùng operationId trả ACK cũ.
3. HTTP 401 sau logout A; A operation không gửi dưới B token.
4. HTTP 409 baseRevision khác; UI conflict.
5. HTTP 429 + Retry-After; nextEligibleAt được lưu.
6. File ảnh không tồn tại, không bao giờ gọi API với 0-byte placeholder.
7. Work stop sau khi claim và trước HTTP: lease expire và được claim lại.
8. Work stop sau server commit nhưng trước local ACK: idempotent retry.
9. New op xuất hiện khi worker với KEEP đang RUNNING: coordinator không bỏ sót.
10. Ảnh chờ sạc/unmetered còn text vẫn eligible.

### 31.3. Đo Doze/force-stop trên Android thật

Tầng WorkManager test giúp kiểm integration theo synthetic constraints nhưng không thay test Doze, power-save, quota, app standby, reboot, restricted background data và vendor-specific battery behavior. Nếu dùng ADB để mô phỏng Doze/standby, phải theo hướng dẫn OS/devices, chỉ trên test devices, **không coi một lệnh ép state là phép đo battery ngoài đời**. Phải reset state sau test.

## 32. iOS testing: giả lập handler, expiration và background URLSession

### 32.1. Test chính sách iOS bằng hàm thuần

Không nên cố tạo trực tiếp `BGProcessingTask` thật trong XCTest unit test. Tách quyết định “đặt request gì” thành function thuần:

~~~swift
import Foundation

enum SyncWorkload: Equatable {
    case smallText
    case largeAttachment
}

enum SchedulingChoice: Equatable {
    case refresh
    case processing(requiresPower: Bool)
    case backgroundFileTransfer
}

func selectStrategy(
    workload: SyncWorkload,
    canUseBackgroundFileUpload: Bool,
    userRequiresPowerForPhoto: Bool
) -> SchedulingChoice {
    switch workload {
    case .smallText:
        return .refresh

    case .largeAttachment:
        if canUseBackgroundFileUpload {
            return .backgroundFileTransfer
        }
        return .processing(
            requiresPower: userRequiresPowerForPhoto
        )
    }
}
~~~

~~~swift
import XCTest

final class BackgroundStrategyTests: XCTestCase {
    func testTextDoesNotRequirePower() {
        XCTAssertEqual(
            selectStrategy(
                workload: .smallText,
                canUseBackgroundFileUpload: true,
                userRequiresPowerForPhoto: true
            ),
            .refresh
        )
    }

    func testPhotoUsesFileTransferIfSupported() {
        XCTAssertEqual(
            selectStrategy(
                workload: .largeAttachment,
                canUseBackgroundFileUpload: true,
                userRequiresPowerForPhoto: true
            ),
            .backgroundFileTransfer
        )
    }

    func testPhotoFallbackCanRequirePower() {
        XCTAssertEqual(
            selectStrategy(
                workload: .largeAttachment,
                canUseBackgroundFileUpload: false,
                userRequiresPowerForPhoto: true
            ),
            .processing(requiresPower: true)
        )
    }
}
~~~

Đây là **test lựa chọn chiến lược**, không chứng minh iOS đã schedule hay file transfer đã hoạt động. Kiểm trên app thật: Info.plist identifiers, modes, register at launch, submit errors, expiration, background session events và app/data protection.

### 32.2. Test BGTaskScheduler trên thiết bị development

Apple có hướng dẫn debugger phát launch/expiration của task khi phát triển. Đây là **private debug entry points dùng chỉ trong development**, không được ship trong app; Apple cảnh báo reference tới private APIs trong App Store build có thể bị từ chối. Nguồn: [Starting and Terminating Tasks During Development](https://developer.apple.com/documentation/backgroundtasks/starting-and-terminating-tasks-during-development).

Một test plan nên:

- Trên thiết bị development đủ OS support, đăng ký và submit đúng identifier.
- Dùng quy trình Xcode debugger được Apple mô tả để mô phỏng task launch, xác nhận handler đọc outbox.
- Mô phỏng expiration giữa upload và trước ACK, xác nhận cancellation/lease recovery.
- Test `setTaskCompleted` chỉ đúng một lần dù callback network/expiration cạnh tranh.
- Reopen app, so sánh outbox state với server ACK.
- **Test thực** để đo iOS tự launch khi có network/sạc; debug-simulated launch **không chứng minh** OS tự launch đúng thời điểm.

### 32.3. Test background URLSession

- Upload từ **durable file**; không từ `Data` nếu muốn tồn tại khi app exit.
- Suspend app; kiểm transfer progress/completion được hệ thống xử lý trong điều kiện hỗ trợ.
- OS terminate app (khác user force-quit); recreate URLSession cùng identifier, nhận events đúng.
- User force-quit: xác nhận app không hứa auto relaunch và pending operation có recovery.
- Dữ liệu mạng lớn/expensive/Low Data Mode: xác nhận policy.
- Token hết hạn khi upload trì hoãn: không dùng token tài khoản khác.
- Server commit rồi ACK drop: idempotent recovery.

## 33. Ma trận test điều kiện thiết bị Android/iOS

| ID | Kịch bản | Android | iOS | Acceptance |
| --- | --- | --- | --- | --- |
| TC01 | Lưu note offline | Room/outbox commit | Core Data/SwiftData/outbox | Local data bền vững |
| TC02 | Không có mạng | CONNECTED constraint unmet | BG Processing requires network | Không gửi HTTP, no data loss |
| TC03 | Chỉ có metered network | Photo UNMETERED chưa đạt | Network policy app-side / URLSession | Ảnh không vi phạm user preference |
| TC04 | Network unmetered, chưa sạc | RequiresCharging chặn photo | RequiresExternalPower hoặc eligibility | Text không bị chờ vô cớ |
| TC05 | Sạc nhưng chưa có mạng | Network constraint unmet | requiresNetworkConnectivity | Không đánh SYNCED |
| TC06 | Pin thấp | BatteryNotLow nếu đặt | OS discretion + app policy | Không làm việc nặng trái policy |
| TC07 | Storage không đủ | StorageNotLow + file check | File check, Data Protection | Không mất ảnh duy nhất |
| TC08 | Constraints mất giữa HTTP | Worker stopped/cancel | Task expiration/network failure | Retry operationId cũ |
| TC09 | OS không launch ngay | Doze/job scheduling | BGTaskScheduler discretionary | UI “đang chờ”, không deadline giả |
| TC10 | Server ACK mất | Retry/backoff | Retry next opportunity | Idempotent server, one note |
| TC11 | HTTP 401 | AuthBlocked | AuthBlocked | Không loop under wrong token |
| TC12 | HTTP 409 | Conflict | Conflict | Không overwrite |
| TC13 | User B login khi A pending | Work scope A | BG outbox scope A | Zero cross-account uploads |
| TC14 | File payload bị dọn | Invalid staging detection | Durable file/reconciliation | Báo repair, không gửi 0 byte |
| TC15 | App process death | WorkManager durable work + outbox | BG task + outbox/URLSession | Recovery, không double-send |
| TC16 | Reboot + locked | Device credential data gating | Keychain/File Protection | Không đọc trái permission |
| TC17 | User force-quit | OS/vendor behaviors | Background relaunch hạn chế | Retry khi app mở lại |
| TC18 | 100 edits liên tiếp | Unique Work KEEP + reconciliation | Coalescing requests | Không 100 requests, không mất OP mới |
| TC19 | BG task expiration | Worker stop/cancel equivalent case | expirationHandler | One terminal completion, lease recovery |
| TC20 | HTTP 429 | Backoff/Retry-After | Persist retryAt/resubmit | Không spam server |
| TC21 | Network trở lại khi màn hình tắt | OS discretion | OS discretion | Không khẳng định chạy ngay |
| TC22 | User “Sync now” foreground | Manual+fallback | Foreground+fallback | UX đúng policy |
| TC23 | Background large photo transfer | WorkManager/transport policy | Background URLSession | Correct ACK and file lifetime |
| TC24 | Work finished with photo still pending | WorkInfo success != synced | setTaskCompleted != synced | UI partial status |
| TC25 | Retry same op 5 lần | WorkManager can retry | BG/URLSession can retry | Server writes exactly one logical operation |
| TC26 | Operation dependencies | Text before attachment | Same outbox rule | Không orphan remote attachment |
| TC27 | Cancel/delete locally | Cancel work != delete | Cancel BG request != delete | Correct business cancellation |
| TC28 | Network class changes rapidly | Constraints stop/start | eligibility/network config changes | No duplicate/infinite loop |
| TC29 | Scheduler submission invalid | Worker factory/config error | notPermitted/invalid ID | Durable outbox unaffected |
| TC30 | Quota/Low Power mode | OS scheduling delayed | BG opportunities reduced | Pending not misreported as failure |

**TC06/09/16/17/21/30 cần test trên thiết bị thật** để kiểm chính sách nền tảng và điều kiện pin, không chỉ fake scheduler. Không kỳ vọng một iOS Simulator cho kết luận về mức độ hệ thống thật đánh thức BGProcessingTask khi người dùng khóa iPhone.

## 34. Case Study: NOTE-204 trì hoãn vì mạng, sạc và OS scheduling

### 34.1. Các dữ kiện đã chốt

~~~text
Account test-A, notebook FieldNotes
Note NOTE-204, text body ~2KB
Photo PHOTO-204, durable attachment 40MB
Local edit 08:00 while offline; battery 18%, unplugged
Text policy: connected network allowed
Photo policy: unmetered + charging required
Remote prior revision: rev-7
Local change: baseRevision rev-7, local-8
OP-TEXT-204 and OP-PHOTO-204 in durable outbox
No hard deadline, no background location/sensor access
No network/account details in WorkRequest/BGTask ID
~~~

### 34.2. Android: diễn giải đúng từng mốc

| Thời điểm giả định | Mạng/pin | WorkManager | State đúng |
| --- | --- | --- | --- |
| 08:00 | Offline, 18%, không sạc | Cả hai work requests enqueued | `TEXT PENDING, PHOTO PENDING` |
| 08:10 | Mobile connected, pin 15% | Text CONNECTED eligible; photo UNMETERED+CHARGING chưa đạt | Text **có thể** chạy, ảnh chờ |
| 09:00 | Wi-Fi unmetered, pin 15%, chưa sạc | Photo còn requiresCharging unmet | Ảnh chờ |
| 10:00 | Unmetered + charging | Photo constraints met | OS **có thể** cấp worker; chưa chắc ngay |
| 10:15 | HTTP photo upload, mạng rớt | Worker stop/retry nếu constraint mất | Pending, giữ operation ID |
| 10:30 | Network restored | WorkManager retry theo OS | Không tạo remote ảnh mới |
| 11:00 | ACK được ghi local | `ACKED` | Sổ tay synced nếu cả text và ảnh đã ACK |

Tại 08:10 nếu có network nhưng battery cực thấp, OS vẫn có thể trì hoãn worker text vì chính sách pin/Doze dù request không đặt `BatteryNotLow`. **Eligible không đồng nghĩa running**.

### 34.3. iOS: khác biệt quan trọng trong cùng kịch bản

- Nếu **một** `BGProcessingTaskRequest` đặt `requiresExternalPower=true`, cả text có thể chờ sạc. Đây là **vấn đề thiết kế scheduling**, không phải lỗi iOS.
- Nếu text có foreground sync/BGAppRefresh/processing không yêu cầu nguồn điện, nó có thể được sync trước **khi OS cấp cơ hội phù hợp**, nhưng không hứa 08:10.
- Ảnh cần unmetered + charging: `requiresExternalPower=true` biểu diễn phần sạc; `requiresNetworkConnectivity=true` **chưa biểu diễn unmetered**. Kiểm thêm network policies/eligibility và transport.
- Với tệp 40MB, background URLSession file upload có thể phù hợp, nhưng transfer discretionary/OS decisions không đảm bảo 10:15 upload đã bắt đầu.
- Khi iOS BG task hết hạn hoặc user force-quit, không xoá NOTE-204 local; giữ outbox pending, reconcile lúc app được cấp cơ hội hoặc người dùng mở lại.
- `setTaskCompleted(success:true)` cho batch text không làm photo `ACKED`. Client chỉ hiển thị full synced khi cả hai remote ACK đúng account.

### 34.4. ACK lost: kiểm exactly-once effect

Ở 10:15 server nhận OP-PHOTO-204 và ghi thành công nhưng client không nhận response. Đến 10:30 retry cùng operation ID. Server có thể trả lại ACK trước; **remote attachment chỉ tồn tại một lần về logic**, local ghi ACKED một lần. Nếu backend không có idempotency, WorkManager/BGTaskScheduler **không thể tự ngăn tạo hai attachments**.

### 34.5. Logout ngay khi ảnh đang chờ

Nếu A logout, B login 10:00, photo worker/URLSession task A vẫn pending. Hệ thống phải:

- Không sử dụng token B cho upload A.
- Không cho UI B đọc preview/contents ảnh A.
- Thực hiện account-scoped cancel/block/recovery tùy policy.
- Khi A đăng nhập lại, xác minh permission mới và tiếp tục cùng operation ID.
- Nếu người dùng yêu cầu xóa data A, thực hiện deletion/retention riêng, không tự mượn WorkManager `cancelAllWork` rồi coi mọi file đã bị xóa.

### 34.6. Acceptance criteria của ca

| ID | Điều kiện |
| --- | --- |
| AC-01 | Offline save commit note + outbox bền vững |
| AC-02 | Text không bắt buộc chờ unmetered/sạc nếu policy không yêu cầu |
| AC-03 | Photo tuân user preference unmetered và charging |
| AC-04 | Scheduler submitted/enqueued không được hiển thị SYNCED |
| AC-05 | OS launch muộn không làm mất hoặc thay đổi dữ liệu đã lưu |
| AC-06 | OS stop/expiration cho phép tiếp tục an toàn |
| AC-07 | Server ACK lost tạo tối đa một logical remote operation |
| AC-08 | HTTP 401/409 có trạng thái riêng, không retry mù |
| AC-09 | File 40MB không bị mất vì cache hoặc process death |
| AC-10 | User B không upload/đọc note/ảnh A |
| AC-11 | Background URLSession chỉ đánh ACK sau server xác nhận |
| AC-12 | UI thể hiện partial sync, oldest pending age và hành động phù hợp |
| AC-13 | Test OS scheduling thực không dùng deadline cứng |
| AC-14 | WorkManager và BGTaskScheduler có chiến lược riêng, cùng outbox domain |
| AC-15 | App có recovery khi người dùng mở lại sau force-quit/locked |

## 35. Anti-patterns và biện pháp sửa

| Anti-pattern | Hậu quả | Biện pháp |
| --- | --- | --- |
| Chỉ lưu ghi chú trong RAM, chờ worker ghi xuống DB | Process kill làm mất note | Commit local note/outbox trước enqueue |
| `enqueueWork` xong hiện “Đã đồng bộ” | Người dùng tin sai về server state | Chỉ hiển thị SYNCED sau ACK |
| Để note text chờ Wi-Fi và sạc như ảnh 40MB | Trì hoãn vô ích | Tách text/attachment policies |
| Cho ảnh upload qua mạng di động dù user chọn unmetered | Vi phạm chính sách/chi phí | OS + domain/network policy |
| Coi `NetworkType.UNMETERED` chắc chắn là Wi-Fi | Sai phân loại network | Dựa vào OS metering + UX rõ |
| Coi BGTask `requiresNetworkConnectivity` là Wi-Fi only | Dùng mạng đắt không mong muốn | Kiểm transport policy |
| Coi `requiresExternalPower=false` = sẽ chạy ngay khi pin thấp | Không đúng OS discretion | UX pending, field QA |
| Android đặt `BatteryNotLow` là kiểm pin >20% cố định | Sai trạng thái | Theo OS flag, không suy số cụ thể |
| Coi BGProcessing có `BatteryNotLow` giống WorkManager | API không có | App-side policy, scheduling adapter riêng |
| Chỉ dùng một `isSynced` boolean cho cả note+photo | Che partial sync | Per-operation ACKs + aggregate |
| Đặt 1 WorkRequest cho mỗi phím gõ | Scheduler spam | Debounce edit, coalesce and unique work |
| `KEEP` nhưng worker snapshot batch chỉ một lần | OP mới bị bỏ sót | Re-check outbox/re-enqueue |
| `REPLACE` mỗi edit trong lúc đang upload | Cancel/restart liên tục | Stable work, sensible coalescing |
| Dùng `Result.retry` cho mọi 401/409 | Retry vô hạn, lỗi nghiệp vụ không được xử lý | BLOCKED_AUTH/CONFLICT states |
| Nuốt `CancellationException` rồi return success | Work bị stop nhưng engine tiếp tục chạy | Cooperative cancellation |
| Worker giữ DB transaction khi gọi HTTP | Lock, contention, process death | Short claims/ACK transactions |
| Lease không có expiry | Mắc kẹt `LEASED` sau app kill | Lease expiry/reconciliation |
| Đổi operationId mỗi lần retry | Backend tạo bản ghi trùng | Stable idempotency keys |
| Cùng operationId nhưng payload bị sửa ở retry | Vi phạm idempotency contract | Immutable request payload per operation |
| Backend không kiểm account/tenant | Có thể leak/cross-write | Server authorization |
| Worker query token `currentUser` thay token của owner | Upload A dưới B | Account-scoped auth |
| HTTP timeout = request chắc chắn chưa tới server | Retry có thể gây double write | Idempotent server/lookup |
| File ảnh chỉ ở cache/tmp nhưng upload bị hoãn ngày | OS có thể xóa file | Durable storage |
| Đưa 40MB ảnh vào WorkManager `Data` | Giới hạn Data/kích thước, memory | Pass ID and file reference |
| Đặt một BGTask ID cho mỗi note | Plist invalid, too many requests | Fixed handler IDs + outbox |
| Đăng ký BGTask trong SwiftUI `body` | Duplicate registration/kill app | Register once at launch |
| Quên BGTask permitted identifiers/processing mode | Scheduler notPermitted | Xcode capabilities + plist QA |
| Coi `earliestBeginDate` là giờ chạy bắt buộc | SLA giả | Chỉ “không trước thời điểm này” |
| Không `expirationHandler`/`setTaskCompleted` | OS kill, leak/callback race | Cancellation + once completion |
| BG task hoàn thành nghĩa ảnh đã ACK | Partial sync bị che | Repository status |
| Upload tệp qua background URLSession bằng `Data` rồi mong sống qua exit | Transfer không đủ contract | Upload from durable file |
| BG URLSession delegate không map task→operation | Không biết ACK cho ảnh nào | Persistent task/operation mapping |
| Gọi submit liên tục khi iOS task không chạy | TooManyPending/chiếm resources | Coalesce/reconcile |
| Sử dụng Background Modes để né OS battery policy | Không phù hợp, review risk | Minimal declared modes |
| Tắt TLS certificate verification để hết lỗi sync | Rủi ro bảo mật nghiêm trọng | Fail-safe, sửa trust config |
| Đọc token/file protected khi device chưa unlock | Lỗi/nhầm thất bại vĩnh viễn | WAITING_FOR_UNLOCK |
| Chỉ test WorkManager unit, không thử Doze/reboot | False confidence | Physical-device field QA |
| Dùng iOS debugger force launch để hứa OS tự chạy đúng giờ | Không tương đương lịch thực | Field observations |
| Ghi toàn bộ note text/token vào diagnostics | Lộ thông tin cá nhân | Redacted/aggregate logs |
| Gộp mọi HTTP 4xx thành transient | Không thể hồi phục | Error classification |
| User delete note nhưng retry resurrect remote note | Data retention violation | Tombstone/cancellation protocol |
| Outbox mãi pending không có UX | Người dùng không biết dữ liệu chưa lên server | Visible oldest pending and manual action |

## 36. Bài tập thực hành

### Bài A — Chọn scheduler theo payload

Sổ tay có text 2KB và ảnh 40MB, user chỉ cho phép ảnh qua mạng unmetered khi sạc. Thiết kế hai WorkRequests trên Android và một hoặc nhiều phương án iOS. Chỉ ra **ít nhất hai** điều kiện không thể map 1:1.

### Bài B — Kết quả của enqueue

`enqueueUniqueWork` trả thành công; `BGTaskScheduler.submit` không throw. App có được hiện “Đã đồng bộ” ngay không? Cần bằng chứng nào trước khi đổi UI?

### Bài C — Trì hoãn lúc pin yếu

Lúc 08:00 offline/pin 18%; 08:10 có mạng mobile/pin 15%; 09:00 Wi-Fi unmetered nhưng chưa sạc; 10:00 cắm sạc. Ở mỗi mốc, text/ảnh nào **eligible theo product policy**, và có mốc nào OS bảo đảm launch không?

### Bài D — Network connected nhưng HTTP lỗi

Android `NetworkType.CONNECTED` đã đạt. Request HTTPS lại timeout khi DNS bị lỗi. Đó là vi phạm scheduler hay lỗi transport? Worker nên trả `Result.retry` trong điều kiện nào?

### Bài E — Worker stop giữa HTTP

Server đã commit `OP-TEXT-204` nhưng mạng rớt trước ACK, WorkManager stop worker. Trình bày protocol retry để server không tạo ghi chú thứ hai.

### Bài F — KEEP race

Worker đang chạy batch OP-1, app tạo OP-2, `enqueueUniqueWork(KEEP)` không tạo request mới. Sau khi worker `Result.success`, OP-2 vẫn PENDING. Nêu hai cách không mất OP-2.

### Bài G — REPLACE không phải phương án duy nhất

Người dùng chỉnh 20 lần/10 giây. `ExistingWorkPolicy.REPLACE` được gọi mọi lần và mỗi lần cancel upload đang chạy. Đề xuất cách coalescing và giải thích ranh giới với idempotent backend.

### Bài H — Result.success khi auth blocked

Text worker kết thúc `Result.success` nhưng NOTE-204 có `BLOCKED_AUTH`. Có phải bug không? UI cần hiển thị gì và khi nào schedule lại?

### Bài I — Conflict và base revision

Local NOTE-204 dựa trên rev-7, server đã có rev-9. Một `PUT` trả 412. Worker nên retry y nguyên mỗi 30 giây hay chuyển state? Cần những dữ liệu nào để merge?

### Bài J — Periodic và deadline

Product muốn cứ đúng 5 phút đồng bộ tất cả ghi chú kể cả khi màn hình khóa. WorkManager `PeriodicWorkRequest` có đủ không? BGTaskScheduler `earliestBeginDate` có đáp ứng không? Đề xuất sửa yêu cầu sản phẩm.

### Bài K — BGProcessingTaskRequest conditions

Thiết lập một BGProcessingTask đòi network và external power, `earliestBeginDate=10:00`. Điều gì có thể xảy ra nếu máy bắt đầu sạc lúc 10:05? Có phải iOS sẽ gọi handler đúng 10:05?

### Bài L — iOS identifiers và registration

Developer tạo `BGProcessingTaskRequest(identifier:"com.example.fieldnotes.note-204")` nhưng Info.plist chỉ liệt kê `com.example.fieldnotes.sync-processing`. Lỗi nào có thể xảy ra? Vì sao không nên tạo task ID per note?

### Bài M — Expiration race

BGProcessingTask handler nhận network completion và expiration cùng lúc, cả hai cùng gọi `setTaskCompleted`. Sửa bằng mô hình gì? Nếu job đã gửi request nhưng chưa nhận ACK, outbox nên ở trạng thái nào?

### Bài N — BGAppRefresh vs file upload

BGAppRefreshTask được dùng để upload ảnh 40MB và app bị suspend trước khi xong. Nên cân nhắc API chuyển tải nào? Những việc business vẫn cần repository xử lý?

### Bài O — File Protection

iOS vừa reboot/chưa mở khóa, BG task được gọi, token/file có Data Protection không truy cập được. Có nên giảm mức bảo vệ mọi keychain item để đồng bộ được không? Trạng thái đúng là gì?

### Bài P — Token sai tài khoản

A có `OP-PHOTO-204` pending, A logout, B login và có mạng unmetered. Một worker query `currentToken=B` rồi upload file A. Nêu các lớp cần chặn để không leak A sang B.

### Bài Q — Phân loại HTTP

Với các response: timeout, 429 Retry-After, 401, 403, 409, 500, 422; phân loại thành retryable, auth, conflict, permanent và đề xuất UX.

### Bài R — WorkManagerTestInitHelper

Tại sao `TestDriver.setAllConstraintsMet` chỉ chứng minh test wiring mà không chứng minh máy thật có Wi-Fi khi sạc đúng lúc, hoặc worker không bị Doze?

### Bài S — iOS debugger simulation

Apple cho debug launch/expire BG task trên thiết bị development. Test đó chứng minh điều gì và **không chứng minh** điều gì? Có được ship private debug entry points trong bản App Store không?

### Bài T — Server ACK lost

OP-PHOTO-204 đã được server finalize nhưng ACK mất, client retries. Làm sao bảo đảm logical attachment chỉ có một và không sửa payload của cùng operationId?

### Bài U — Partial sync

Text ACKED nhưng ảnh PENDING do chỉ có 4G. UI nên hiện gì? Nếu BG task text `setTaskCompleted(success:true)`, có được đánh “Notebook synced” không?

### Bài V — Điều kiện chưa sẵn nhưng người dùng bấm Sync now

User đang ở 4G, muốn gửi ảnh ngay dù preference hiện tại là unmetered-only. Nêu UX thích hợp, và vì sao không nên lén bỏ constraint user đã chọn.

### Bài W — App kill và lease

Worker claim 10 operations vào `LEASED` rồi process bị kill. 2 giờ sau app mở lại. Thiết kế lease expiry/recovery để không kẹt operations, đồng thời tránh hai worker gửi cùng operation lúc recovery.

### Bài X — Dữ liệu nhạy cảm và observability

Một dashboard logs ghi full note body, URL signed upload ảnh, email tài khoản và token. Đề xuất danh sách metric thay thế để QA biết “đang chờ vì điều kiện nào” mà không lộ PII.

### Bài Y — Thiết kế kiểm thử E2E

Chọn 12 ca test Android/iOS bao trùm mất mạng, 4G unmetered policy, sạc, pin yếu, expiry, process death, force-quit, auth, conflicts, ACK loss, file missing, account switch và partial sync. Phân bổ T1/T2/T3.

## 37. Gợi ý tự đối chiếu bài tập

<details>
<summary>Mở đáp án và tiêu chí chấm</summary>

- **A:** Android text `CONNECTED`; photo `UNMETERED + requiresCharging` (có thể thêm storage not low); iOS text foreground/BG refresh, photo BGProcessing với network/external power hoặc background URLSession theo policy. `BatteryNotLow`, `StorageNotLow` và UNMETERED **không có flags 1:1** trong BGProcessingTaskRequest.
- **B:** Không. Enqueue/submit chỉ nói OS nhận công việc. Cần local outbox đã commit **server ACK đúng operationId/revision** rồi mới SYNCED.
- **C:** 08:00 không operation nào network-eligible; 08:10 text eligible theo user policy, ảnh chưa; 09:00 text eligible, ảnh chưa sạc; 10:00 cả hai eligible nếu unmetered+sạc, **OS vẫn không cam kết launch ngay**.
- **D:** Lỗi transport/server availability, không nhất thiết lỗi WorkManager. Retry/backoff khi lỗi transient; giữ operationId, không coi CONNECTED đồng nghĩa API server reachable.
- **E:** Gửi lại cùng `OP-TEXT-204` và payload immutable, server idempotency table trả ACK/rev cũ; client commit once, không tạo note thứ hai.
- **F:** Bounded drain loop kiểm outbox lần nữa, hoặc terminal observer/reconciliation enqueue lại sau khi work kết thúc; đừng tin KEEP tự thấy OP-2.
- **G:** Debounce save/scheduling, stable unique worker, quét outbox và enqueue khi cần; operationId server đảm bảo không nhân đôi khi worker thực thi lại.
- **H:** WorkManager `success` của lần chạy không có nghĩa business synced. UI “Cần đăng nhập lại tài khoản A”, giữ BLOCKED_AUTH và schedule khi A có auth hợp lệ.
- **I:** Ghi CONFLICT, cần base/local/server revisions, user changes và merge policy; không retry cùng If-Match rev-7 vô hạn.
- **J:** Periodic WorkManager tối thiểu 15 phút và inexact; BG earliestBeginDate không hứa thời gian. Điều chỉnh yêu cầu thành best-effort, foreground sync cho thao tác cần xác nhận ngay.
- **K:** iOS có thể chờ sau 10:05 tới lúc OS cho phép; không bảo đảm đúng 10:05, điều kiện nguồn điện chỉ là một yếu tố.
- **L:** `notPermitted`/registration failure do ID không nằm trong permitted list. Task ID là category/handler cố định, per-note operations nằm ở outbox.
- **M:** Completion gate đảm bảo `setTaskCompleted` đúng một lần; engine cancellation theo task run ID; op chưa ACK vẫn pending/lease recoverable.
- **N:** Background `URLSession` upload-from-file, với persistent mapping; app vẫn phải xác minh HTTP ACK, idempotency, account, conflict và retention.
- **O:** Không hạ bảo mật mù. `WAITING_FOR_UNLOCK`/postpone, chọn File Protection/Keychain accessibility theo threat model.
- **P:** DB account scope, immutable op owner, token lookup theo A, worker generation guards, server tenant authorization; B không được tiếp cận/tải A.
- **Q:** Timeout/500 transient; 429 retry theo Retry-After; 401 BLOCKED_AUTH khi refresh fail; 403 permanent/permission; 409 conflict; 422 invalid payload permanent. UX riêng.
- **R:** TestDriver mô phỏng constraints trong môi trường kiểm thử, không tái tạo Doze/quotas/thermal/real network; cần field test thực.
- **S:** Debug simulation chứng minh handler và expiration code path, không chứng minh OS tự launch đúng lịch; private debug functions không được tham chiếu trong App Store build.
- **T:** Stable operationId/immutable payload, server unique idempotency scope, recorded ACK/revision, retry/query result; remote chỉ một logical attachment.
- **U:** Hiện “Text đã đồng bộ, ảnh đang chờ mạng phù hợp”. BG processing completion không thay per-operation ACK.
- **V:** Hỏi user có muốn cho phép upload ảnh qua dữ liệu di động **lần này**/đổi policy không, ước lượng dung lượng/chi phí; không tự bỏ rule.
- **W:** LeaseUntil có hạn, reclaim atomically với lease owner/generation, conditional ACK update, idempotency server nếu có cạnh tranh.
- **X:** Ghi opaque operation ID, work/task ID, timestamps, pending age/bytes, constraints snapshots, HTTP status class, retries, stop category, ACK latency; bỏ note body/token/signed URLs/email.
- **Y:** T1 cho idempotency/auth/conflict/leases/eligibility; T2 cho WorkManagerTestInitHelper/BGTask registration/URLSession callbacks; T3 cho pin/Doze/Low Power/force quit/network device conditions.

</details>

### 37.1. Cách tự đánh giá

Mỗi câu nên trả lời được ba câu hỏi:

1. **Đã lưu được những gì, ở đâu?** Nếu không có server ACK, dữ liệu vẫn phải còn bền vững local.
2. **Hệ thống có được phép chạy và đang có cơ hội chạy không?** Đây là kết hợp policy app + OS scheduler, không phải một status duy nhất.
3. **Nếu chạy lại thì có gửi trùng hoặc sang sai tài khoản không?** OperationId, lease, revision và server authorization phải bảo vệ.

Nếu lời giải chỉ viết “enqueue worker/submit BG task rồi done”, lời giải **chưa đáp ứng** yêu cầu đồng bộ sổ tay offline-first.

## 38. Checklist trước khi phát hành

**Data durability và quyền sở hữu**

- [ ] Local note/attachment được commit trước khi schedule.
- [ ] Outbox operations có stable `operationId` và account/tenant scope.
- [ ] Payload file nằm app-private durable storage, không chỉ cache/tmp.
- [ ] File và DB không chung transaction nên có reconciliation sau crash.
- [ ] Có leaseUntil/owner token và retry khi process death.
- [ ] Chỉ server ACK/revision đúng op mới set `ACKED`.
- [ ] Đã kiểm server idempotency và duplicate request payload mismatch.
- [ ] Có dependency note-before-attachment và conflict resolver.
- [ ] User delete/cancel không làm một retry cũ resurrect dữ liệu.
- [ ] Auth token không nằm trong WorkRequest input/BG task ID/diagnostics.
- [ ] Account A không gửi dữ liệu bằng token B.
- [ ] File protection/encryption/retention/export/delete được duyệt.

**Android WorkManager**

- [ ] Chỉ dùng work cho nhu cầu có thể hoãn và tồn tại qua app close.
- [ ] Text/ảnh có constraints khác nhau theo kích thước và user preference.
- [ ] `CONNECTED` không bị coi là API reachable.
- [ ] `UNMETERED` không bị coi tuyệt đối là Wi-Fi.
- [ ] `BatteryNotLow`/`RequiresCharging`/`StorageNotLow` có mục đích.
- [ ] Không lạm dụng `DeviceIdle` cho công việc cần feedback nhanh.
- [ ] Unique work policy đã được lựa chọn có xét race `KEEP`.
- [ ] Có reconciliation khi worker xong nhưng outbox mới vẫn pending.
- [ ] `CoroutineWorker` hỗ trợ cancellation và `Result.retry()` đúng loại lỗi.
- [ ] `WorkerFactory`/Hilt integration đúng với constructor injection.
- [ ] WorkRequest `Data` chỉ chứa ID/metadata nhỏ, không chứa note text/ảnh/token.
- [ ] Không dùng periodic 15 phút cho yêu cầu đồng bộ đúng giờ.
- [ ] WorkInfo chỉ dùng để quan sát scheduler, không làm business ACK.
- [ ] Android Doze/standby/force-stop/reboot/locked-state được kiểm trên thiết bị.
- [ ] Không yêu cầu tắt tối ưu pin/FGS không cần thiết.
- [ ] Không giữ foreground service vô hạn cho upload không cấp bách.

**iOS BGTaskScheduler**

- [ ] Xcode Background Modes đúng `fetch`/`processing` theo task type.
- [ ] `BGTaskSchedulerPermittedIdentifiers` chứa từng ID đăng ký.
- [ ] Handlers được register đúng một lần sớm ở app launch.
- [ ] `BGProcessingTaskRequest` dùng network/external-power flags đúng mục đích.
- [ ] Không có mapping sai `BatteryNotLow/StorageNotLow/UNMETERED` sang iOS flags.
- [ ] `earliestBeginDate` được hiểu là minimum start date, không deadline.
- [ ] `submit` errors được log/phân loại, không xóa outbox.
- [ ] `getPendingTaskRequests`/coalescing và pending limits được cân nhắc.
- [ ] `expirationHandler` được cài sớm và cancel đúng task run.
- [ ] `setTaskCompleted` đúng một lần kể cả expiration race.
- [ ] BGAppRefresh chỉ xử lý việc ngắn; không upload ảnh lớn như tác vụ vô hạn.
- [ ] Không ship Apple private debug APIs dùng để simulate task launch.
- [ ] Force-quit, Low Power Mode, Background App Refresh policy được kiểm trên máy thật.
- [ ] Keychain/File Protection không bị hạ mức chỉ để background sync dễ chạy.

**Background URLSession cho tệp lớn**

- [ ] Dùng `URLSessionConfiguration.background` khi workload cần.
- [ ] Upload từ durable file nếu muốn tiếp tục khi app không chạy.
- [ ] Background session identifier ổn định qua process relaunch.
- [ ] Có delegate và app background events completion handling.
- [ ] Có mapping `URLSessionTask` ↔ `operationId` persisted.
- [ ] `isDiscretionary`/expensive/constrained/cellular policies rõ.
- [ ] HTTP status/body được xác minh, không coi transport completion là ACK.
- [ ] User force-quit/locked/credential expiry có recovery strategy.
- [ ] Không xóa file khi upload chưa được server ACK.

**Kiểm thử, quan sát và vận hành**

- [ ] T1 fake clock/network/scheduler kiểm eligibility/leases/idempotency.
- [ ] T2 WorkManager test APIs và iOS registration/expiration callbacks được test.
- [ ] T3 kiểm trên thiết bị thật với no network, metered/unmetered, pin/sạc.
- [ ] Có ca OS stop giữa HTTP và ACK, server commit nhưng ACK lost.
- [ ] Có ca 401, 403, 409, 422, 429 và 5xx với outcome riêng.
- [ ] Có ca work enqueue trong lúc worker KEEP đang chạy.
- [ ] Có ca background URLSession app suspended/system terminated/user force quit.
- [ ] Có ca A logout/B login, account-specific pending outbox không leak.
- [ ] Có metric pending age, attempts, time-to-ACK, bytes/retries và stop reason.
- [ ] Có cảnh báo pending bất thường lâu nhưng không hứa thời điểm OS chạy.
- [ ] Có UX “Đã lưu trên máy/Chờ điều kiện/Đang đồng bộ/Cần đăng nhập/Đã đồng bộ”.
- [ ] Đã kiểm bảo vệ dữ liệu trong logs, uploads, crash analytics và backup.
- [ ] Tài liệu phát hành và nội dung user-facing mô tả chính xác việc nền không bảo đảm tức thời.

## 39. Tổng kết

- **Đồng bộ bị hoãn là trạng thái bình thường** nếu app offline hoặc thiết bị không đáp ứng điều kiện đã chọn. Đừng đánh lỗi chỉ vì request chưa được OS chạy.
- **WorkManager** trên Android hỗ trợ network/charging/battery/storage/idle constraints, unique work, retry/backoff và work tồn tại qua lifecycle trong giới hạn OS.
- **BGTaskScheduler** trên iOS cấp cơ hội chạy theo discretion, với `BGProcessingTaskRequest` có network/external power flags nhưng không có toàn bộ constraints tương đương WorkManager.
- **`earliestBeginDate` không phải deadline**. Ngay cả cắm sạc và có mạng, iOS vẫn có thể trì hoãn `BGProcessingTask`; Android cũng chịu Doze/quotas.
- **`BGAppRefreshTask` phù hợp việc ngắn**, `BGProcessingTask` cho công việc xử lý lớn hơn, còn **background URLSession** là lựa chọn quan trọng cho truyền file lớn có thể bị app suspend.
- **Scheduler không phải nơi lưu business truth.** Outbox bền vững, operationId, account scope, lease, baseRevision và server ACK là ranh giới quyết định.
- **Work có thể bị stop/expire bất cứ lúc nào**. Mỗi batch cần bounded, cancel hợp tác và có thể tiếp tục.
- **Retry không được nhân đôi dữ liệu.** Server idempotency và per-operation ACK xử lý trường hợp server đã commit nhưng client mất response.
- **Auth và conflict phải được phân loại**, không retry tất cả lỗi như mất mạng.
- **Text nhỏ và ảnh lớn nên có scheduling/transport policy khác nhau** để tránh text chờ sạc hay ảnh tự tải qua mạng đắt.
- **UI không được gọi “đã đồng bộ” khi mới enqueue/submit**; một note có thể synced text nhưng pending attachment.
- **Test thuần kiểm logic; test SDK kiểm integration; test máy thật kiểm OS scheduling, năng lượng và network**. Không dùng debug force-launch để hứa lịch chạy thật.

Với NOTE-204, phương án đáng tin không phải chọn “scheduler nào chạy nhanh hơn” mà là **thiết kế sổ tay luôn lưu được local, tôn trọng điều kiện thiết bị, đồng bộ lại được sau gián đoạn và không bao giờ gửi sai tài khoản hay thông báo thành công trước ACK**.

## Tài liệu tham khảo chính thức

- Android Developers — [Task scheduling with WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent).
- Android Developers — [Define work requests and constraints](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work).
- Android Developers — [Managing Work and unique work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work).
- Android Developers — [Observe intermediate worker progress](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/observe).
- Android Developers — [Integration tests with WorkManager](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/integration-testing).
- Android Developers — [WorkManager constraints API](https://developer.android.com/reference/androidx/work/Constraints).
- Android Developers — [WorkManager Constraints.Builder API](https://developer.android.com/reference/androidx/work/Constraints.Builder).
- Android Developers — [CoroutineWorker API](https://developer.android.com/reference/androidx/work/CoroutineWorker).
- Android Developers — [PeriodicWorkRequest](https://developer.android.com/reference/androidx/work/PeriodicWorkRequest).
- Android Developers — [ExistingWorkPolicy](https://developer.android.com/reference/androidx/work/ExistingWorkPolicy).
- Android Developers — [WorkInfo](https://developer.android.com/reference/androidx/work/WorkInfo).
- Android Developers — [Background work overview](https://developer.android.com/develop/background-work/background-tasks).
- Android Developers — [Offline-first app architecture](https://developer.android.com/topic/architecture/data-layer/offline-first).
- Android Developers — [Doze and App Standby optimizations](https://developer.android.com/training/monitoring-device-state/doze-standby).
- Android Developers — [Long-running workers](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/long-running).
- Apple Developer — [Background Tasks overview](https://developer.apple.com/documentation/backgroundtasks).
- Apple Developer — [Using background tasks to update your app](https://developer.apple.com/documentation/uikit/using-background-tasks-to-update-your-app).
- Apple Developer — [BGTaskScheduler](https://developer.apple.com/documentation/backgroundtasks/bgtaskscheduler).
- Apple Developer — [BGTaskScheduler register](https://developer.apple.com/documentation/backgroundtasks/bgtaskscheduler/register%28fortaskwithidentifier%3Ausing%3Alaunchhandler%3A%29).
- Apple Developer — [BGProcessingTask](https://developer.apple.com/documentation/backgroundtasks/bgprocessingtask).
- Apple Developer — [BGProcessingTaskRequest](https://developer.apple.com/documentation/backgroundtasks/bgprocessingtaskrequest).
- Apple Developer — [BGAppRefreshTask](https://developer.apple.com/documentation/backgroundtasks/bgapprefreshtask).
- Apple Developer — [BGAppRefreshTaskRequest](https://developer.apple.com/documentation/backgroundtasks/bgapprefreshtaskrequest).
- Apple Developer — [BGTaskRequest.earliestBeginDate](https://developer.apple.com/documentation/backgroundtasks/bgtaskrequest/earliestbegindate).
- Apple Developer — [BGTaskSchedulerPermittedIdentifiers](https://developer.apple.com/documentation/bundleresources/information-property-list/bgtaskschedulerpermittedidentifiers).
- Apple Developer — [UIBackgroundModes](https://developer.apple.com/documentation/bundleresources/information-property-list/uibackgroundmodes).
- Apple Developer — [Starting and terminating tasks during development](https://developer.apple.com/documentation/backgroundtasks/starting-and-terminating-tasks-during-development).
- Apple Developer — [Downloading files in the background](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background).
- Apple Developer — [URLSessionConfiguration.background](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/background%28withidentifier%3A%29).
- Apple Developer — [URLSessionConfiguration](https://developer.apple.com/documentation/foundation/urlsessionconfiguration).
- Apple Developer — [BackgroundTasks: performing long-running tasks](https://developer.apple.com/documentation/backgroundtasks/performing-long-running-tasks-on-ios-and-ipados).
- Apple Developer — [File protection](https://developer.apple.com/documentation/foundation/fileprotectiontype).
- Apple Developer — [Keychain Services](https://developer.apple.com/documentation/security/keychain_services).
- Apple Developer — [App privacy details](https://developer.apple.com/app-store/app-privacy-details/).
- OWASP — [Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/).
