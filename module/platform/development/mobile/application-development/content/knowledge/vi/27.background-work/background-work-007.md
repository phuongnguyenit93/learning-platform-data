# Đặt ràng buộc mạng, pin và điều kiện sẵn sàng của công việc

## 1. Bài toán: việc đã được xếp hàng không có nghĩa đã sẵn sàng chạy

Ứng dụng di động thường phải gửi ảnh, đồng bộ bản nháp, tải dữ liệu bản đồ, xử lý media và cập nhật một số tài nguyên sau khi người dùng rời màn hình. **Xếp một công việc vào hàng đợi** chỉ là thông báo có nhu cầu thực hiện, không đảm bảo lúc đó đã có mạng phù hợp, pin đủ, dung lượng trống, tài khoản hợp lệ hoặc dữ liệu nguồn đã hoàn chỉnh.

Trong ví dụ giả định **Delivery**, nhân viên **A** thuộc tổ chức `org-1` chụp ảnh chứng từ cho đơn **73**. File ảnh **18 MiB** đã được stage vào vùng lưu trữ riêng và có bản ghi outbox `op-73`. A bấm “Lưu để gửi sau”. Ứng dụng muốn gửi ảnh khi có mạng, nhưng phải cân nhắc việc người dùng đang dùng dữ liệu di động có tính phí, điện thoại gần hết pin hoặc chưa có quyền phiên đăng nhập hợp lệ. Một nhánh khác cho nhân viên **B**, chỉ được phép xử lý đơn **91**, đăng nhập sau A trên cùng thiết bị.

Những câu hỏi cần trả lời:

- **Mạng:** có cần kết nối bất kỳ, mạng không tính phí theo OS, tránh roaming, hay chỉ cho phép khi user bấm “Gửi ngay”?
- **Pin:** bắt buộc cắm sạc, chỉ đợi `batteryNotLow`, hay task có thể chạy ngắn khi pin thấp vì quan trọng với người dùng?
- **Bộ nhớ:** còn đủ dung lượng để tạo file/giải nén/ghi cache không; constraint hệ thống có thay thế được kiểm tra quota thật không?
- **Đầu vào:** file đã stage xong, metadata/owner hợp lệ, operation ID duy nhất, permission còn hiệu lực, phiên A được xác thực và backend có cho cập nhật đơn 73 không?
- **Thời điểm:** OS thực thi job khi nào? Nếu một constraint thay đổi trong lúc upload, xử lý hủy và khôi phục ra sao?
- **Trạng thái giao diện:** “Đã lưu chờ gửi” khác “Đang gửi”, “Đã truyền xong byte” khác “Server đã xác nhận”.
- **Cross-platform:** Android có WorkManager/JobScheduler constraints; iOS dùng `BGTaskScheduler`, `URLSession` và network/power policy theo ngữ nghĩa khác nhau.

Bài **“Đặt ràng buộc mạng, pin và điều kiện sẵn sàng của công việc”**, thuộc chương **“Tác vụ nền”** và module **MOBILE_APPLICATION_DEVELOPMENT**, tập trung vào thiết kế tác vụ nền Android/iOS, SDK gốc, vòng đời, quyền, lưu trữ ngoại tuyến và chọn giải pháp đa nền tảng. Không biến bài thành hướng dẫn giữ tiến trình sống vô thời hạn; trọng tâm là **chỉ làm việc khi phù hợp và không mất dữ liệu khi điều kiện thay đổi**.

Các mã `A`, `B`, `op-73`, `BB-73`, đơn 73/91, dung lượng và thời gian trong bài là **fixture thực hành giả định**, không phải SLA hay tài khoản có thật.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **OS scheduling constraints**, **business readiness** và **server-side authorization**.
2. Ánh xạ yêu cầu mạng (connected/unmetered/not roaming), sạc, pin và dung lượng sang `Constraints` của Android WorkManager.
3. Hiểu `NetworkType.UNMETERED` **không đồng nghĩa “SSID Wi-Fi”** và `CONNECTED` không đảm bảo backend truy cập thành công.
4. Thiết kế worker có thể bị **stop khi constraints không còn đáp ứng**, có checkpoint, retry/backoff, không nhân bản operation.
5. Dùng `UniqueWork`, các điều kiện dữ liệu đầu vào, `NetworkRequest` và các API cần thiết theo phiên bản Android mà không lạm dụng foreground service.
6. Dùng iOS `BGProcessingTaskRequest.requiresNetworkConnectivity/requiresExternalPower`, background URLSession và các cờ mạng expensive/constrained.
7. Đọc các tín hiệu pin, Low Power Mode, network path mà không tự coi chúng là permission để chạy nền.
8. Kiểm thử bốn nhóm trạng thái: **Ready**, **WaitingForConstraints**, **WaitingForBusinessPrerequisites**, **Running/Paused/Confirmed**.
9. Xác định điều kiện nghiệp vụ A/B, file/DB/outbox, auth và server receipt độc lập với mạng/pin.
10. Tạo test matrix có tình huống đổi Wi-Fi → mobile, mất mạng khi đang chạy, pin yếu, reboot, logout, ACK mất và OS scheduling quota.

## 2. Ba lớp điều kiện: OS, ứng dụng và server

| Lớp | Ví dụ điều kiện | Ai đánh giá? | Sai lầm hay gặp |
| --- | --- | --- | --- |
| **OS/scheduler** | Có network, network unmetered, charging, battery-not-low, storage-not-low | WorkManager/JobScheduler hoặc BGTaskScheduler/URLSession theo platform | Có mạng thì coi server đã sẵn |
| **Application readiness** | File thật tồn tại, outbox đã commit, owner A, user policy chấp nhận metered, credential có thể lấy | Repository/domain trước và trong worker | Không có network thì xóa outbox hoặc upload file rỗng |
| **Server authorization** | Access token đúng principal, A có quyền đơn 73, idempotency key hợp lệ | Backend | Được OS schedule nghĩa server phải chấp nhận |

**Một work request có thể đủ network/charging mà vẫn chưa được phép gửi:** A đã logout, file `file-73` bị xóa, server trả 403, hoặc operation đã được confirm bởi một lần gửi trước. Ngược lại, file/credential hoàn toàn hợp lệ nhưng OS đang trì hoãn vì thiết bị không đạt constraint.

### 2.1. Đừng dùng constraint thay business precondition

~~~mermaid
flowchart TD
    A["Outbox op-73 đã lưu"] --> B{"Policy: loại transfer?"}
    B --> C["Android/iOS scheduler conditions"]
    C -->|Chưa đáp ứng| W["WaitingForConstraints"]
    C -->|OS dispatch| D["Re-read operation từ DB"]
    D --> E{"File, owner, auth, status hợp lệ?"}
    E -->|Không| R["WaitingForBusinessPrerequisites / NeedsAuth"]
    E -->|Có| F["Start/Resume transfer"]
    F --> G{"Network hoặc OS stop?"}
    G -->|Có| H["Checkpoint, pause, retry later"]
    G -->|Không| I["Wait backend response"]
    I --> J{"Receipt hợp lệ?"}
    J -->|Có| K["Confirmed + commit DB"]
    J -->|Chưa rõ| L["Reconcile same operationId"]
~~~

**Scheduler eligibility không bao hàm HTTP reachability**, và HTTP status 2xx không nên được giả định nếu không xác minh receipt schema/DB commit.

## 3. Workload nào cần mạng, sạc, pin và storage?

Trước khi đặt `Constraints`, lập bảng nhu cầu **từng loại công việc**:

| Tác vụ | Kết nối | Sạc | Pin không yếu | Storage không yếu | Độ khẩn |
| --- | --- | --- | --- | --- | --- |
| Ghi bản nháp 100 ms vào DB | Không | Không | Không | Kiểm tra I/O thật | Trực tiếp trong app |
| Sync đơn hàng metadata vài KiB | Connected | Thường không | Tùy policy | Thường không | Có thể chờ |
| Upload ảnh 18 MiB do user chọn gửi sau | Connected hoặc Unmetered tùy lựa chọn | Thường không bắt buộc | Có thể | Không cần nhiều storage mới nếu file đã stage | Deferrable |
| Tải bản đồ offline 350 MiB | Thường Unmetered | Có thể yêu cầu sạc | Có | Có | Deferrable |
| Giải nén bộ tile 350 MiB | Không nhất thiết | Có thể | Có | **Có, nhưng vẫn tự kiểm tra dung lượng cần** | Deferrable |
| Gửi báo cáo lỗi nhỏ do user bấm | Connected | Không | Không | File đã có | User-visible, có thể thử ngay |
| Tạo thumbnail ảnh chứng từ | Không cần mạng | Không | Tùy kích thước | Cần file output | Trong màn/nền tùy khối lượng |
| Quay camera đang foreground | Không cần mạng để chụp | Không | OS quản tài nguyên | Ghi file cần dung lượng | Không chuyển thành background job vô cớ |
| Đồng bộ âm thầm mỗi ngày | Connected | Tùy độ lớn | Có thể | Tùy | OS quyết định |
| Tải update media chỉ khi user bật “Chỉ qua Wi-Fi” | Không có bảo đảm chỉ dùng Wi-Fi từ UNMETERED | Tùy | Có | Có | Policy explicit phải được xét riêng |

**Constraint quá chặt dễ khiến công việc chờ vô hạn trên thiết bị ít khi sạc/Wi-Fi.** Constraint quá lỏng có thể tiêu hao pin và dữ liệu di động ngoài lựa chọn của người dùng. Thiết kế tốt là quyết định theo kích cỡ, quyền ưu tiên user, giá trị cập nhật, chính sách metered và fallback, thay vì đặt mọi job đều `UNMETERED + CHARGING`.

## 4. Các kiểu mạng: connected, metered, unmetered và roaming

Android WorkManager cung cấp `NetworkType` theo nhu cầu kết nối:

| `NetworkType` | Ngữ nghĩa gần đúng | Tình huống |
| --- | --- | --- |
| `NOT_REQUIRED` | Không đòi mạng | Resize ảnh, dọn dữ liệu cục bộ |
| `CONNECTED` | Có kết nối mạng được OS đánh giá phù hợp | Gửi vài KiB/HTTP sync |
| `UNMETERED` | Kết nối được OS xem **không bị tính dung lượng/chi phí** | Bulk download theo user preference |
| `NOT_ROAMING` | Tránh mạng đang roaming theo OS | User không muốn chi phí roaming |
| `METERED` | Yêu cầu mạng được OS coi là metered | Hiếm: tác vụ chỉ cần khi dùng dạng mạng cụ thể |
| `TEMPORARILY_UNMETERED` | Mạng thường bị tính phí nhưng hiện tạm được OS coi không bị tính dung lượng | Chỉ dùng khi feature thật cần semantics này và API hỗ trợ |

**Unmetered ≠ Wi-Fi chắc chắn.** Một điểm phát Wi-Fi từ điện thoại có thể được đánh dấu metered. Một loại cellular/network đặc thù có thể được OS coi unmetered hoặc temporarily unmetered. Nếu product policy ghi “Chỉ Wi-Fi”, cần thiết kế rõ **loại giao diện** vs **trạng thái metered** và giới hạn khả năng phân biệt/OS APIs; không âm thầm gọi `UNMETERED` rồi cam kết “không bao giờ dùng cellular”.

### 4.1. Connected không bảo đảm endpoint có thể truy cập

`CONNECTED` có thể đúng mà request tới server vẫn fail do DNS, captive portal, TLS handshake, proxy, VPN, firewall, backend 503 hoặc token expired. Tầng worker luôn phải thực hiện request thật và phân loại network/server errors.

~~~text
Internet/network available?   -> OS prerequisite, không chắc chắn.
Reachable https://api...?     -> Chỉ biết khi thực sự request.
HTTP 2xx?                     -> Chưa chắc business đã commit.
Receipt op-73/BB-73 hợp lệ?   -> Mới có dữ kiện server xác nhận.
DB lưu receipt thành công?    -> Mới render Confirmed bền vững.
~~~

### 4.2. Metered và roaming có thể thay đổi khi đang chạy

Ví dụ user chuyển từ Wi-Fi tại kho sang dữ liệu di động giữa upload. Nếu job cần `UNMETERED`, WorkManager có thể **stop** khi constraint không còn đạt. Nếu upload tự chạy qua `URLSession` trên iOS, session/network cost policy có semantics và phản ứng khác. Vì thế worker và server API phải có **resumable upload, cancellation safety hoặc idempotency**, không chỉ kiểm tra mạng tại thời điểm start.

## 5. Pin: BatteryNotLow, Charging, DeviceIdle và Low Power Mode

| Điều kiện Android WorkManager | Ngữ nghĩa | Không nên suy ra |
| --- | --- | --- |
| `setRequiresBatteryNotLow(true)` | Chỉ chạy khi OS xem pin ở mức không thấp | “pin > 30%”, vì threshold do hệ thống quyết định |
| `setRequiresCharging(true)` | Chỉ chạy khi thiết bị đang sạc theo OS | Thiết bị luôn nóng/mát hoặc sạc đủ nhanh |
| `setRequiresDeviceIdle(true)` | Chỉ chạy khi thiết bị ở chế độ nhàn rỗi thích hợp, tùy API/scheduler | Mọi thiết bị đều idle mỗi đêm lúc 02:00 |
| Không đặt ràng buộc pin | Có thể dispatch khi pin thấp nếu các điều kiện khác đạt | OS không còn Battery Saver/Doze/quota |

**BatteryNotLow không phải điều kiện pin do app tự đặt bằng một % cố định.** Nếu nghiệp vụ cần ngưỡng `≥ 40%` thật sự, đó là **business policy riêng** đọc từ API pin có thể khả dụng tại lúc chạy; không biến nó thành `BatteryNotLow` và nghĩ threshold là 40%. Ngưỡng custom cần xử lý unknown/battery full/sạc và tránh polling/nhiều job chờ cạnh nhau.

### 5.1. Pin yếu, sạc và battery saver là ba tín hiệu

- Pin yếu là trạng thái mức dung lượng.
- Charging là trạng thái nguồn điện ngoài.
- Battery Saver/Low Power Mode là **chính sách tiết kiệm** có thể hạn chế một số tác vụ.
- Doze/App Standby/OS scheduling quota là **cơ chế điều phối khác**, không được bỏ qua chỉ vì app có kết nối và sạc.
- Nhiệt độ/thermal và dung lượng thật có thể làm tác vụ fail dù `BatteryNotLow` đạt.

### 5.2. Thiết kế có ưu tiên người dùng

Nếu user **vừa bấm tải một hóa đơn nhỏ** và chấp nhận cellular, thường không nên đòi sạc. Nếu app **tự tải 2 GiB bản đồ offline** trong nền, yêu cầu unmetered/charging/battery-not-low có thể hợp lý. Quy tắc cần do product/performance/privacy review quyết định, không chỉ sao chép code từ một bài tutorial.

## 6. Dung lượng: StorageNotLow không bảo đảm đủ chỗ cho file lớn

`setRequiresStorageNotLow(true)` cho scheduler biết OS không đang ở tình trạng bộ nhớ thấp. Nhưng nó **không xác minh** còn đủ 700 MiB để tải/giải nén bộ map 350 MiB, không cấp phép ghi vào thư mục và không bảo đảm file chưa bị xóa.

Ví dụ bài tập:

- Bộ tile nén: **350 MiB**.
- Giải nén chiếm: **600 MiB** (ước tính).
- Cần giữ cả bản tải và bản giải nén trong một giai đoạn: **950 MiB**, chưa kể overhead/journal/temp.
- Dung lượng khả dụng thực: **720 MiB**.

Dù WorkManager `StorageNotLow` có thể xem là đạt, nghiệp vụ này **chưa an toàn để bắt đầu** nếu cần 950 MiB. Phải kiểm tra file system quota/available bytes theo Android `StatFs` hoặc iOS resource capacity APIs phù hợp, trừ buffer an toàn và xử lý `ENOSPC`/disk-full ở mọi bước.

### 6.1. Tách byte budget và OS signal

~~~text
OS constraint:
  StorageNotLow -> eligible to dispatch?

Domain preflight:
  expectedTemporaryBytes + expectedFinalBytes
  + safetyMargin <= availableBytes?
  outputPath writable?
  file owned by account?
  existing partial file verified?
  cleanup/recovery plan?
~~~

**Không so sánh số byte “còn trống trên toàn ổ” một lần rồi bảo đảm I/O không fail**: nhiều app có thể ghi đồng thời, quotas/app container và hệ thống thay đổi. Ghi file theo quy trình staging → verify hash/size → atomic rename khi cùng filesystem nếu có thể → DB commit, dọn file mồ côi.

## 7. Android WorkManager: dựng constraints cho các lớp workload

WorkManager cho phép áp ràng buộc trước khi dispatch; ví dụ Kotlin cho bulk media prefetch muốn kết nối không metered, sạc và pin không yếu:

~~~kotlin
import androidx.work.Constraints
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.BackoffPolicy
import java.util.concurrent.TimeUnit

val bulkConstraints = Constraints.Builder()
    .setRequiredNetworkType(NetworkType.UNMETERED)
    .setRequiresCharging(true)
    .setRequiresBatteryNotLow(true)
    .setRequiresStorageNotLow(true)
    .build()

val prefetch = OneTimeWorkRequestBuilder<MapPrefetchWorker>()
    .setConstraints(bulkConstraints)
    .setBackoffCriteria(
        BackoffPolicy.EXPONENTIAL,
        30, TimeUnit.SECONDS
    )
    .addTag("map-prefetch")
    .build()
~~~

`MapPrefetchWorker` là worker app phải tự triển khai, không có sẵn trong AndroidX; sample **không** chứng minh thư viện, phiên bản dependency hoặc network server đã sẵn sàng. `BackoffPolicy.EXPONENTIAL` áp dụng khi WorkManager retry theo chính sách, **không biến network constraint thành một timer chính xác**.

### 7.1. Upload 18 MiB không nhất thiết cần sạc

~~~kotlin
val proofConstraints = Constraints.Builder()
    .setRequiredNetworkType(NetworkType.CONNECTED)
    .setRequiresBatteryNotLow(true)
    .build()

val proofWork = OneTimeWorkRequestBuilder<ProofUploadWorker>()
    .setConstraints(proofConstraints)
    .setInputData(
        androidx.work.workDataOf("operationId" to "op-73")
    )
    .build()
~~~

Đoạn này giả định **chính sách user cho phép metered network**; nếu A đã chọn “Chỉ gửi qua mạng không tính phí”, phải chuyển `NetworkType.UNMETERED` cho job tương ứng hoặc thiết kế thay đổi policy đúng lúc. `operationId` không phải access token và không được đặt full file bytes vào WorkManager input `Data`.

### 7.2. Một điều kiện khác tại thời điểm chạy có thể khác lúc enqueue

- T0 A lưu operation `op-73`, battery-not-low đang đạt, chưa có mạng.
- T1 WorkManager enqueue job và giữ **ENQUEUED**.
- T2 network xuất hiện; job **có thể** được scheduler chọn chạy, không cam kết tức thì.
- T3 user bật battery saver; OS có thể đổi quyết định/throttle, worker có thể bị stop.
- T4 network disconnect sau 10 MiB; worker bị stop hoặc request lỗi.
- T5 network quay lại; WorkManager lên lịch lần chạy tiếp theo, repository **phải đọc checkpoint**.
- T6 backend đã commit nhưng ACK mất; không dùng một UUID mới để tạo nghiệp vụ giao trùng.

**Ràng buộc được kiểm tra bởi OS/scheduler theo thời điểm**, không cấp quyền chạy vô hạn tới khi job kết thúc. <u>Không có bảo đảm thời điểm chính xác</u> cho callback WorkManager.

## 8. Các constraint AND nhau: càng nhiều điều kiện, càng lâu có thể phải chờ

Khi đặt:

~~~text
network = UNMETERED
requiresCharging = true
requiresBatteryNotLow = true
requiresStorageNotLow = true
~~~

nghĩa là cần **đồng thời đạt tất cả** tại thời điểm scheduler xét. Nếu thiết bị thỏa:

| Mạng không metered | Đang sạc | Pin không thấp | Storage không thấp | Có thể được coi eligible? |
| --- | --- | --- | --- | --- |
| Có | Có | Có | Có | **Có**, còn quota/policy khác |
| Có | Không | Có | Có | Không |
| Có | Có | Không | Có | Không |
| Không | Có | Có | Có | Không |
| Có | Có | Có | Không | Không |
| Không | Không | Không | Có | Không |

**Eligible chưa là Running**: OS còn quota, Doze, constraints nâng cao, retry delay, app standby, thiết bị tắt nguồn và lịch ưu tiên. Cũng không phải user ngồi chờ app “sửa” OS vì job chưa dispatch.

### 8.1. Vì sao cần UI trạng thái “Chờ điều kiện”?

Một màn progress nên hiển thị:
- “Đã lưu để đồng bộ”.
- “Chờ kết nối mạng phù hợp”.
- “Chờ sạc/đủ pin để tải bản đồ”.
- “Không đủ dung lượng để giải nén”.
- “Cần đăng nhập lại”.
- “Đang gửi / Đang xác nhận kết quả”.

Không nên ghi “Đang gửi” cho một `WorkInfo.State.ENQUEUED` chưa chạy, hoặc “Lỗi vĩnh viễn” khi đơn giản chưa cắm sạc. Vì WorkManager chỉ cung cấp **work state**, muốn hiện lý do cụ thể cần **domain/scheduler diagnostics**, tính đến privacy và không giả quyết định nội bộ của OS.

## 9. Kotlin: cấu hình unique work để tránh tạo nhiều bản upload

Một outbox operation không nên bị enqueued một lần khi user chụp, lần hai khi network quay lại, lần ba sau Activity recreation rồi phát ba upload song song.

~~~kotlin
import android.content.Context
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf

fun enqueueProofUpload(
    context: Context,
    operationId: String,
    onlyUnmetered: Boolean
) {
    val required = if (onlyUnmetered) {
        NetworkType.UNMETERED
    } else {
        NetworkType.CONNECTED
    }

    val request = OneTimeWorkRequestBuilder<ProofUploadWorker>()
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(required)
                .setRequiresBatteryNotLow(true)
                .build()
        )
        .setInputData(workDataOf("operationId" to operationId))
        .addTag("proof-transfer")
        .build()

    WorkManager.getInstance(context).enqueueUniqueWork(
        "proof-upload:$operationId",
        ExistingWorkPolicy.KEEP,
        request
    )
}
~~~

**Giới hạn:** `ExistingWorkPolicy.KEEP` giữ work hiện có nếu chưa hoàn tất và tránh xếp trùng một unique name; **không tạo idempotency ở server**. Khi user đổi tùy chọn `onlyUnmetered`, gọi lại `KEEP` có thể **giữ constraints cũ**. Cần quy trình rõ để cập nhật/rút/hẹn lại work chưa chạy (ví dụ update work nếu thư viện hỗ trợ, cancel/re-enqueue có guard, hoặc thay thế có kiểm soát), chứ không coi `KEEP` tự sửa policy. Nếu có nhiều accounts và cùng `operationId` do app tự cấp không đảm bảo global unique, unique name còn phải có owner namespace, và data mọi nơi phải được scope theo account.

### 9.1. Không lưu token trong WorkManager Data

- Worker lấy `operationId`, tra DB để xác định **ownerAccount=A**, tenant `org-1`, order 73, `fileId`.
- Token chỉ lấy từ credential provider của **A**, không từ singleton `currentAccount`.
- Khi B active hoặc A logout, worker chuyển `NeedsAuth` hoặc dừng theo policy; không upload bằng B.
- Input `Data` có giới hạn dung lượng; không nhét file ảnh 18 MiB, bitmap hoặc JSON chứa PII.
- Nếu file bị xóa, báo `NeedsFile` thay vì tạo payload zero-byte.

## 10. NetworkType và ConnectivityManager: biết network path không phải biết backend

Android `ConnectivityManager` và `NetworkCapabilities` hỗ trợ quan sát mạng hiện tại (ví dụ NET_CAPABILITY_NOT_METERED, NOT_ROAMING, VALIDATED tùy khả dụng), nhưng **không phải thiết bị nào/tình huống nào cũng có cùng mapping**. WorkManager `NetworkType` là abstraction của scheduler; app muốn hiển thị policy cần tránh tự suy rằng `UNMETERED` = Wi-Fi SSID và `CONNECTED` = token/server khỏe.

### 10.1. Những khác biệt cần giải thích

| Tín hiệu | Khái niệm |
| --- | --- |
| Transport Wi-Fi | Thiết bị đang dùng một interface Wi-Fi; có thể là hotspot tính phí |
| Metered/unmetered | OS xem network có chi phí/hạn mức dữ liệu hay không |
| Roaming | Thiết bị kết nối một mạng di động ngoài vùng thường dùng theo OS |
| Validated Internet | OS đã đánh giá khả năng kết nối Internet theo phép thử của OS |
| Backend reachable | Phải thực sự thực hiện giao tiếp ứng dụng và nhận response |
| User permission/preferences | Người dùng có cho phép dùng cellular/roaming cho upload hay không |
| Server identity | TLS/auth/tenant/order phải được xác minh độc lập với mạng |

**Nếu user chọn “Không dùng dữ liệu di động”, chỉ dựa vào `UNMETERED` có thể không tái hiện chính xác ý định**, vì một mạng cellular có thể tạm unmetered. Product nên diễn đạt “Chỉ mạng không tính phí” khi đúng semantics, hoặc dùng giao diện cho phép/không cho phép cellular dựa trên API phù hợp và kiểm thử.

### 10.2. Không lặp polling “có mạng chưa?” mỗi giây

Tạo vòng `while (!connected) delay(1000)` trong Worker làm tốn CPU/pin, chạy lâu vô ích và không tận dụng scheduler. Hãy khai báo `CONNECTED`/`UNMETERED`, để OS dispatch; khi worker bắt đầu, kiểm tra business dependencies và request thật. Network callbacks chỉ hữu ích cho UI đang active hoặc các use case chuyên biệt, không thay WorkManager.

## 11. Khi đang chạy mà constraints mất: WorkManager có thể dừng worker

Một điểm quyết định: **WorkManager có thể stop running work nếu constraint trở nên không thỏa**. Ngoài việc app gọi Cancel, OS quota/time restrictions cũng có thể stop. Với `ListenableWorker`, WorkManager gọi `onStopped()`/đánh dấu stopped; với `CoroutineWorker`, coroutine có thể bị cancel. **Kết quả `Result` trả sau khi work đã bị stop có thể bị bỏ qua**.

### 11.1. Không cần tự nhận mọi stop là lỗi vĩnh viễn

~~~text
T0: upload 18 MiB, network unmetered
T1: server nhận chunk 1..8 (8 MiB)
T2: Wi-Fi mất, còn cellular metered
T3: WorkManager stop worker (UNMETERED no longer met)
T4: coroutine bị hủy / HTTP task đóng
T5: DB vẫn giữ op-73 + file + upload checkpoint
T6: user trở lại Wi-Fi
T7: OS có thể dispatch lại; worker re-read DB
T8: client hỏi server phần đã xác nhận và tiếp tục
T9: backend trả receipt BB-73 -> DB Confirmed
~~~

**Nếu backend không hỗ trợ resume chunk**, có thể phải gửi lại toàn bộ payload với **cùng idempotency operation** và cơ chế server dedup; không lấy `bytesSent` của TCP làm `bytesCommitted` của backend.

### 11.2. Cancellation là tín hiệu phải phản hồi kịp

- Không bắt `CancellationException` rồi trả `Result.success()`.
- Đóng streams/network calls khi worker bị stop.
- Không tạo luồng nền `GlobalScope.launch` thoát ra khỏi WorkManager; nó có thể tiếp tục sau khi job bị stop và vi phạm policy.
- Chỉ lưu checkpoint bền vững của những phần đã được xác nhận hợp lệ.
- Không xóa file staging khi task bị stop vì user chưa có server receipt.
- Nếu các điều kiện fail trong lúc transaction nghiệp vụ, cần xác định đoạn critical section nhỏ, checkpoint và recovery, không giả mọi cancellation đều được gọi đúng lúc.
- Khi app cold start, re-read outbox để phân biệt Running cũ/WaitAck/Confirmed.

## 12. Kotlin: CoroutineWorker kiểm tra readiness và xử lý cancellation

Ví dụ sau minh họa **separation of concerns**: scheduler kiểm tra network/battery; repository kiểm tra file, owner, auth, idempotency. `ProofRepo` và `UploadResult` là **interface giả định của app**, không phải SDK; code sẽ không chạy nếu chưa cài đặt chúng.

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import kotlinx.coroutines.CancellationException

interface ProofRepo {
    suspend fun readiness(operationId: String): Readiness
    suspend fun uploadAndVerify(operationId: String): UploadResult
}

sealed interface Readiness {
    data object Ready : Readiness
    data object AlreadyConfirmed : Readiness
    data object NeedsAuth : Readiness
    data object NeedsFile : Readiness
    data object NeedsUserAction : Readiness
}

sealed interface UploadResult {
    data class Confirmed(val receipt: String) : UploadResult
    data object Retryable : UploadResult
    data object Forbidden : UploadResult
    data object NeedsAuth : UploadResult
}

class ProofUploadWorker(
    context: Context,
    params: WorkerParameters,
    private val repo: ProofRepo
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val operationId = inputData.getString("operationId")
            ?: return Result.failure()

        when (repo.readiness(operationId)) {
            Readiness.AlreadyConfirmed ->
                return Result.success()
            Readiness.NeedsAuth, Readiness.NeedsFile,
            Readiness.NeedsUserAction ->
                return Result.failure()
            Readiness.Ready -> Unit
        }

        return try {
            setProgress(workDataOf("phase" to "uploading"))
            when (val outcome = repo.uploadAndVerify(operationId)) {
                is UploadResult.Confirmed -> {
                    // Repo phải commit receipt theo owner +
                    // operationId trước khi trả Confirmed.
                    Result.success()
                }
                UploadResult.Retryable -> Result.retry()
                UploadResult.Forbidden,
                UploadResult.NeedsAuth -> Result.failure()
            }
        } catch (cancelled: CancellationException) {
            // WorkManager stop: không nuốt cancellation.
            // DB/outbox checkpoint do repo sở hữu.
            throw cancelled
        } catch (error: Exception) {
            // Phân loại network/5xx/serialization trước
            // khi quyết định retry; demo gom về retry.
            Result.retry()
        }
    }
}
~~~

### 12.1. Đọc đúng phạm vi của ví dụ

- `CoroutineWorker` thường do WorkManager khởi tạo qua `WorkerFactory`; với constructor custom `repo` phải cấu hình DI/Hilt factory, **không** thể chỉ đưa class này vào default WorkerFactory và giả nó tự inject.
- `repo.readiness` phải xác minh account immutable, file tồn tại/size/hash, credential hiện hữu và không already Confirmed; **không** lặp request mạng vô tận để kiểm tra server “sẵn sàng”.
- `Result.failure()` chỉ kết thúc work request hiện tại; domain state có thể là `NeedsAuth`, `NeedsFile` hoặc `NeedsUserAction` và cần luồng phục hồi riêng. Không coi các trạng thái đó là “đã bỏ đơn hàng”.
- `Result.retry()` phải dành cho lỗi có thể phục hồi, với backoff hợp lý; không retry 403 khi token account không có quyền.
- `setProgress` lưu phase/progress của WorkManager, **không** thay receipt trong database.
- Nếu worker bị stop trong lúc HTTP request đã tới server, vẫn phải reconcile bằng `operationId`.

### 12.2. Đừng tuyên bố “không bao giờ dùng cellular”

`NetworkType.UNMETERED` là lựa chọn mạng theo metering do OS báo. Khi người dùng yêu cầu “chỉ Wi-Fi”, hãy xác minh semantics giao diện/OS và điều chỉnh policy. Nếu user chủ động đổi để gửi ngay qua cellular, cần tạo một **request/config mới hợp lệ**, không “mở khóa” bằng vòng busy wait.

## 13. Backoff và retry khác nhau với chờ constraints

| Trạng thái | Nguồn | Hành vi đúng |
| --- | --- | --- |
| `ENQUEUED`, constraints chưa đạt | OS scheduler | Chờ network/charging/battery/storage |
| `RUNNING` và network request timeout | Transfer layer | Retry có backoff/idempotency |
| `RUNNING`, HTTP 503 | Backend tạm lỗi | Retry sau `Retry-After` nếu API hỗ trợ và policy cho phép |
| `RUNNING`, HTTP 401 | Credential/token | `NeedsAuth`, reauth đúng owner |
| `RUNNING`, HTTP 403 | Authorization | `Forbidden`, không retry liên tục |
| `RUNNING`, HTTP 409 | Có thể duplicate/conflict | Reconcile theo server contract |
| `RUNNING`, file mất | Storage/business | `NeedsFile`, user chọn/chụp lại |
| `RUNNING`, user Cancel | Explicit action | `PausedByUser`/Cancelled theo policy |
| `RUNNING`, OS stop | Quota/constraint/timeout | Reconcile/checkpoint; chờ dispatch hợp lệ |
| Byte count đạt 100% | Transfer progress | `WaitingAck`, chưa Confirmed |
| Server trả receipt hợp lệ và DB commit | Backend+storage | `Confirmed` |

**Backoff không có nghĩa “retry chính xác sau 30 giây”**. OS có thể trì hoãn do constraints, quota, Doze, standby và scheduling. Khi có `Retry-After` từ server, app phải điều phối với policy/OS chứ không spin sleep một worker 30 phút.

### 13.1. Backoff và điều kiện mạng nên kết hợp thế nào?

- Mất mạng trước khi job chạy → constraints giúp **chờ dispatch**.
- Mạng mất giữa HTTP → cancellation/transport error và WorkManager có thể stop.
- Mạng có nhưng server lỗi → `Result.retry()` với backoff.
- Payload bị lỗi vĩnh viễn → `Result.failure()` và domain `NeedsFile`/`InvalidPayload`.
- User logout → không tự retry bằng token B.
- ACK mất → **trước khi gửi lại** hỏi backend hoặc gửi cùng idempotency key, không tạo duplicate operation.

## 14. One-time, periodic và unique work: thời gian không phải đồng hồ báo thức

WorkManager hỗ trợ `OneTimeWorkRequest` cho lần thực hiện cụ thể và `PeriodicWorkRequest` cho công việc định kỳ **best-effort**. Work constraints cũng áp dụng được cho periodic work, nhưng khi hết interval mà chưa thỏa network/charging, lần chạy có thể **bị trì hoãn hoặc bỏ qua**.

~~~kotlin
import androidx.work.Constraints
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import java.util.concurrent.TimeUnit

fun scheduleDailyLightSync(context: android.content.Context) {
    val request = PeriodicWorkRequestBuilder<DailySyncWorker>(
        24, TimeUnit.HOURS
    )
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(NetworkType.CONNECTED)
                .setRequiresBatteryNotLow(true)
                .build()
        )
        .build()

    WorkManager.getInstance(context).enqueueUniquePeriodicWork(
        "daily-light-sync",
        ExistingPeriodicWorkPolicy.KEEP,
        request
    )
}
~~~

`DailySyncWorker` do dự án triển khai; code chưa cung cấp DI, idempotency hoặc account scope. **24 giờ không phải “đúng 02:00 hàng ngày”.** Nếu báo cáo nghiệp vụ buộc giao đúng thời điểm, cần thiết kế backend/server scheduling hoặc API chính xác theo giới hạn OS; không giả WorkManager có độ chính xác đồng hồ.

### 14.1. Initial delay, interval và SLA

Một `setInitialDelay(30, TimeUnit.MINUTES)` thường là **thời gian tối thiểu trước khi đủ điều kiện** cho một lần chạy, không phải deadline. Periodic repeat/flex là khung scheduling, không đảm bảo đúng số lần nếu ràng buộc không đạt. Không dùng periodic để poll backend 5 giây/1 lần; push/events hoặc synchronization theo ngữ nghĩa phù hợp tốt hơn.

## 15. Content URI, idle, storage và các điều kiện nâng cao

Một số workflow cần biết khi dữ liệu nguồn thay đổi; các API WorkManager có constraint **content URI trigger** trên các cấp Android hỗ trợ. Tuy nhiên:

- Trigger một URI **khác** chờ network/charging; chỉ là tín hiệu có thay đổi.
- Mỗi event không đảm bảo đúng một job; cần debounce/dedup và đọc trạng thái nội dung thực.
- Quan hệ permission của content URI có thể là tạm thời; khi worker chạy sau, URI access có thể đã hết. App cần copy/stage file theo grant hợp lệ hoặc giữ persistable grant chỉ khi API cho phép và thực sự cần.
- `setRequiresDeviceIdle` là điều kiện hỗ trợ tùy nền tảng/OS scheduler, không phải “không ai chạm màn trong 10 giây”.
- WorkManager/JobScheduler quota, standby buckets, Doze, battery saver và policies vẫn điều tiết thời gian thực thi.
- Nếu việc là upload dài do người dùng chủ động bắt đầu, từ Android 14 có thể cân nhắc **user-initiated data transfer jobs (UIDT)** thay vì cố dùng long-running WorkManager + FGS trong mọi tình huống.

### 15.1. Android 16: long-running Worker không miễn JobScheduler quota

WorkManager dựa vào `JobScheduler`. Từ Android 16, một số job bắt nguồn từ foreground service và long-running WorkManager workers vẫn có thể chịu job runtime quota. Vì vậy `setForeground()` **không thay** quota hay bảo đảm luôn hoàn tất. Điều kiện công việc “network và pin đạt” chưa đủ: **đủ quota/execution eligibility** cũng phải do OS quyết định. Với file transfer dài user-initiated, hãy đánh giá UIDT phù hợp OS/API; với background deferrable, giảm số job, gộp hợp lý và dùng retry đúng mức.

## 16. iOS BGTaskScheduler: điều kiện có mạng và nguồn điện ngoài

iOS không có Android `WorkManager.Constraints` với cùng tập enum. `BGTaskScheduler` cung cấp các request chuyên biệt, trong đó `BGProcessingTaskRequest` có hai option rõ:

- `requiresNetworkConnectivity`: công việc cần có network khi OS quyết định dispatch.
- `requiresExternalPower`: công việc yêu cầu thiết bị đang kết nối nguồn điện ngoài.

Đây là **yêu cầu để hệ thống cân nhắc chạy** task, **không phải lịch hẹn chính xác**, không đảm bảo mạng không tính phí, backend truy cập được, pin vượt một phần trăm nhất định hoặc dung lượng lưu trữ đủ. `BGAppRefreshTaskRequest` hướng tới làm mới dữ liệu ngắn theo thời điểm OS quyết định, không là thay thế tương đương mọi constraint của BGProcessing.

### 16.1. Swift: đề nghị xử lý khi có mạng và thiết bị sạc

~~~swift
import BackgroundTasks
import Foundation

func scheduleBulkRefresh() throws {
    let request = BGProcessingTaskRequest(
        identifier: "com.example.delivery.bulk-refresh"
    )
    request.requiresNetworkConnectivity = true
    request.requiresExternalPower = true
    request.earliestBeginDate =
        Date(timeIntervalSinceNow: 60 * 60)

    try BGTaskScheduler.shared.submit(request)
}
~~~

**Những phần production còn thiếu:**

1. Đăng ký handler cho identifier ở thời điểm app launch được SDK yêu cầu; khai báo `BGTaskSchedulerPermittedIdentifiers`/capabilities và deployment target phù hợp.
2. `earliestBeginDate` là **thời điểm sớm nhất được xét**, không phải “sẽ chạy sau đúng 60 phút”.
3. `submit` thành công nghĩa hệ thống **nhận yêu cầu**, không nghĩa task đã chạy hoặc hoàn tất.
4. `requiresExternalPower=true` có thể trì hoãn lâu nếu user hiếm khi sạc; không dùng cho thao tác quan trọng cần phản hồi tức thì.
5. Không biến yêu cầu “có Wi-Fi” thành `requiresNetworkConnectivity=true` rồi cam kết “không dùng 4G”.
6. Khi handler chạy, đọc lại **DB/outbox/credential**, kiểm tra business readiness, xử lý expiration, gọi `setTaskCompleted(success:)` đúng outcome và có kế hoạch reschedule.
7. BackgroundTasks có hạn chế theo OS, thiết lập Background App Refresh, tình trạng pin và thiết bị; không lấy một lần dispatch trên simulator làm thời gian sản xuất.

### 16.2. Handler/expiration dạng khung

~~~swift
import BackgroundTasks
import Foundation

func registerProcessingHandler() {
    BGTaskScheduler.shared.register(
        forTaskWithIdentifier:
            "com.example.delivery.bulk-refresh",
        using: nil
    ) { task in
        guard let processing = task as? BGProcessingTask
        else {
            task.setTaskCompleted(success: false)
            return
        }

        // Production phải sở hữu cancellable work
        // và repository/outbox để ghi checkpoint.
        processing.expirationHandler = {
            // Cancel task, release resources, persist progress
            // theo policy. Không để callback chạy vô hạn.
        }

        // SKELETON: dispatch async work thực trên queue/Task;
        // gọi processing.setTaskCompleted(success:)
        // đúng một lần sau khi work kết thúc.
    }
}
~~~

**Mã cố ý chưa hoàn chỉnh**: nếu copy nguyên đoạn, case success không gọi `setTaskCompleted` và OS sẽ không coi đó là implementation đúng. Phải thêm asynchronous work, cancellation/expiration, state commit, completion **đúng một lần** và đăng ký trong lifecycle hợp lệ. Nó không phải lịch báo thức và không cấp quyền dùng network vô hạn.

## 17. iOS URLSession: chính sách mạng thuộc transfer

Đối với upload/download file HTTP(S), `URLSessionConfiguration.background(withIdentifier:)` cho OS quản lý truyền file theo quy tắc nền. Không nên giữ `BGProcessingTask` chạy liên tục chỉ để đợi socket kết nối.

| Chính sách `URLSessionConfiguration` | Ý nghĩa |
| --- | --- |
| `allowsCellularAccess` | Cho phép/không cho phép dùng cellular cho session |
| `allowsExpensiveNetworkAccess` | Cho phép mạng được OS xem “expensive”, thường có cellular/hotspot |
| `allowsConstrainedNetworkAccess` | Cho phép network ở chế độ hạn chế dữ liệu như Low Data Mode |
| `isDiscretionary` | Cho OS thêm quyền sắp lịch transfer tùy điều kiện/tài nguyên |
| `waitsForConnectivity` | Cho foreground/default session đợi mạng khi bắt đầu kết nối; **bị bỏ qua trong background session vì background session vốn đợi kết nối** |
| `timeoutIntervalForRequest/Resource` | Chính sách timeout/network resource, không tạo SLA dispatch |
| `sessionSendsLaunchEvents` | Hỗ trợ OS relaunch callback cho background session theo điều kiện |
| `sharedContainerIdentifier` | Chỉ dùng khi thực sự có app extension/container sharing |

### 17.1. Swift: background session ưu tiên không dùng mạng tính phí

~~~swift
import Foundation

func makeDeferredProofTransferConfiguration()
    -> URLSessionConfiguration {

    let config = URLSessionConfiguration.background(
        withIdentifier: "com.example.delivery.proof-upload"
    )

    // Chính sách cho transfer tự động/để sau:
    config.allowsCellularAccess = false
    config.allowsExpensiveNetworkAccess = false
    config.allowsConstrainedNetworkAccess = false
    config.isDiscretionary = true
    config.sessionSendsLaunchEvents = true

    // Background sessions vốn đợi connectivity theo OS;
    // không coi waitsForConnectivity là một điều kiện mới.
    return config
}
~~~

**Giới hạn:** tái tạo session với cùng identifier để nhận callback, nhưng không tạo nhiều instance cùng identifier và owner mơ hồ. Mapping `taskIdentifier ↔ operationId ↔ accountKey ↔ fileId` phải bền vững trong DB; URLSession không tự bảo vệ tài khoản A/B. `isDiscretionary=true` cho phép trì hoãn, không phù hợp nếu đã hứa user “Gửi ngay lập tức”. Khi user đổi data cost policy, cần policy cập nhật và handling các transfer đang chạy, không sửa một biến trong RAM rồi coi URLSession task đã đổi điều kiện.

### 17.2. Upload file dùng fromFile, không dùng Data trong RAM

~~~swift
import Foundation

func createBackgroundUpload(
    session: URLSession,
    destination: URL,
    stagedFile: URL,
    operationId: String
) -> URLSessionUploadTask {
    var request = URLRequest(url: destination)
    request.httpMethod = "PUT"
    request.setValue(
        operationId,
        forHTTPHeaderField: "Idempotency-Key"
    )

    let task = session.uploadTask(
        with: request,
        fromFile: stagedFile
    )
    task.taskDescription = operationId
    // Coordinator phải lưu DB mapping task/account/owner
    // trước khi task.resume().
    return task
}
~~~

**Staged file phải tồn tại và có file protection/accessibility phù hợp** khi OS thực thi transfer. Khi background upload quản lý file, không coi việc thay đổi/xóa file nguồn ngay sau enqueue là an toàn nếu chưa hiểu lifecycle. `task.resume()` không phải server commit: cần HTTP status, authentication, receipt và DB transaction trước khi Confirmed. Trường hợp user force-quit khác OS terminate, test riêng.

### 17.3. Vì sao không chỉ dùng Network Monitor?

`NWPathMonitor` cung cấp tín hiệu đường mạng **trong process**; app dùng khi UI active để hiện “Đang dùng mạng di động” hoặc chọn UX. Nhưng khi app bị suspended/terminated, **NWPathMonitor không phải scheduler** chạy code tùy ý. Với transfer nền, chọn **URLSession background** và cost policy; với background processing, chọn `BGTaskScheduler`. Đừng tự tạo vòng polling trong app đang ngủ.

## 18. Swift NWPathMonitor và Low Power Mode: tín hiệu tư vấn, không là chứng nhận server

~~~swift
import Network
import Foundation

final class ConnectionPolicyMonitor {
    private let monitor = NWPathMonitor()
    private let queue = DispatchQueue(
        label: "delivery.path.monitor"
    )

    var onChanged: ((
        _ isSatisfied: Bool,
        _ isExpensive: Bool,
        _ isConstrained: Bool
    ) -> Void)?

    func start() {
        monitor.pathUpdateHandler = { [weak self] path in
            self?.onChanged?(
                path.status == .satisfied,
                path.isExpensive,
                path.isConstrained
            )
        }
        monitor.start(queue: queue)
    }

    func stop() {
        monitor.cancel()
    }
}
~~~

**Trong SwiftUI:** callback trên queue riêng, cần chuyển cập nhật View state về MainActor/main thread. Một monitor đã cancel không được coi restartable vô hạn bằng `start()`; quản lý instance/lifecycle. Với Swift 6 strict concurrency, kiểm tra Sendable và actor isolation theo project/SDK; snippet nhằm minh họa tín hiệu chứ không cam kết dùng nguyên xi trong mọi cấu hình.

`path.status == .satisfied` nói có network path thỏa điều kiện, **không chứng minh backend khỏe, TLS hợp lệ hay server chấp nhận token**. `path.isExpensive`/`isConstrained` do OS đánh giá, không phải báo cáo số tiền user bị tính.

### 18.1. Low Power Mode trên iOS

~~~swift
import Foundation

let lowPowerModeActive =
    ProcessInfo.processInfo.isLowPowerModeEnabled
~~~

Low Power Mode khiến OS có thể giảm hiệu suất và trì hoãn discretionary/background activities. App có thể quan sát notification thay đổi trạng thái nguồn của `ProcessInfo` để điều chỉnh UX, nhưng **không** dùng Boolean này như `BatteryNotLow` với threshold cố định hay tự đảm bảo BGProcessingTask được dispatch khi Low Power Mode tắt. iOS không cung cấp một API chung “ràng buộc pin ≥ 40%” cho `BGProcessingTaskRequest`.

## 19. So sánh Android/iOS: cùng mục tiêu, khác hợp đồng

| Nhu cầu | Android | iOS | Domain cần chuẩn hóa |
| --- | --- | --- | --- |
| Chỉ chạy khi có network | WorkManager `NetworkType.CONNECTED` | `requiresNetworkConnectivity` hoặc background URLSession | Network retry và policy không hứa đúng giờ |
| Tránh mạng tính phí | `UNMETERED` | `allowsExpensiveNetworkAccess=false` và `allowsConstrainedNetworkAccess=false` nếu phù hợp | `userDataCostPolicy`, không mặc định Wi-Fi |
| Chỉ chạy khi sạc | `setRequiresCharging(true)` | `requiresExternalPower=true` với BGProcessing | `externalPowerPreferred/Required` |
| Pin đủ theo OS | `setRequiresBatteryNotLow(true)` | OS scheduling/Low Power Mode; không đối xứng 1:1 | `powerPolicy` có fallback native |
| Bộ nhớ không thấp | `setRequiresStorageNotLow(true)` | Preflight storage + OS discretion | `minimumFreeBytes` trước ghi |
| Idle | `setRequiresDeviceIdle(true)` tùy khả năng | OS tự điều phối BG tasks | Không hứa 02:00 |
| Delay/retry | WorkManager initial delay/backoff | BGTask earliestBeginDate/URLSession policy | `nextEligibleAt` không phải SLA |
| Mạng mất khi đang chạy | WorkManager có thể stop + coroutine cancel | URLSession chờ/thất bại/OS quản theo cấu hình | Checkpoint, retry cùng operation |
| Account A logout | Worker đọc DB + credential của A | Session task ↔ DB owner + auth | `NeedsAuth`, không dùng token B |
| User vừa bấm gửi file lớn | Android 14+ UIDT hoặc đường hợp lệ khác | Background URLSession/continued processing khi cần CPU | Phân biệt với sync âm thầm |

**Không viết shared code “charging && wifi nên chắc chắn chạy ngay”** rồi bắt hai native scheduler đồng bộ từng mili-giây. Chia sẻ **policy nghiệp vụ**, test vectors và trạng thái; native adapters kiểm tra availability, permission, data cost và OS constraints.

## 20. Business readiness: file, auth và server không thể đưa hết vào Constraints

Một hàng outbox không được xử lý chỉ vì OS cấp network:

~~~text
op-73:
  ownerAccount = A
  tenant = org-1
  order = 73
  fileId = proof-73
  operationId = op-73
  state = Ready
  payloadVersion = 1
  serverReceipt = null
~~~

Tại mỗi lần worker bắt đầu, phải xác minh:

1. Operation có thật, `state` đúng, chưa Confirmed và chưa bị user Cancel.
2. Owner là A, tenant `org-1`, order 73, credential có thể dùng **đúng scope A**.
3. File staged có thật, thuộc namespace A, hash/size/format đúng contract.
4. User data policy của operation cho phép mạng hiện tại (lưu bền vững), không tự đổi do B active.
5. App có storage quota/permission cần thiết nếu upload tạo file tạm.
6. Backend authorization được xác minh tại request; 401/403 xử lý khác network 503.
7. `operationId` và payload revision ổn định cho retry/reconcile.
8. Nếu server đã có receipt `BB-73`, không upload mới để tạo bản giao trùng.
9. Khi mất mạng/constraint, không xóa file/trạng thái đã commit.
10. Callback cũ không cập nhật UI B.

### 20.1. User data cost policy khác permission

- A chọn **“Gửi chứng từ này bằng mọi mạng”**: `op-73` có thể dùng metered.
- A chọn **“Chờ mạng không tính phí”**: `op-73` dùng unmetered constraint và iOS background cost policy tương ứng.
- B đổi preference của mình **không sửa** policy operation A.
- Nếu A đổi lựa chọn, cần revision và reschedule/update task có kiểm soát, không để hai upload cạnh tranh.
- Nếu việc thực sự khẩn, UX có thể cho A **đồng ý override metered**, nhưng không âm thầm nâng điều kiện sau lưng user.

### 20.2. Đừng dùng “preflight có mạng” làm certificate

Nếu preflight thấy `connected=true` rồi start HTTP 2 giây sau, network có thể đã mất. Cần kiểm tra kết quả request thực và xử lý failure ở transfer layer. Tương tự, auth đang có ở preflight có thể hết hạn giữa upload; refresh/reauth theo đúng owner/account. Đây là **time-of-check/time-of-use** race bình thường của ứng dụng di động.

## 21. Tách readiness state, scheduling state và transfer state

~~~mermaid
stateDiagram-v2
    [*] --> LocallyStaged
    LocallyStaged --> WaitingForPrerequisites: NeedsAuth/File/Policy
    LocallyStaged --> EligibleToEnqueue: Business Ready
    WaitingForPrerequisites --> EligibleToEnqueue: User fixes prerequisite
    EligibleToEnqueue --> WaitingForConstraints: Work enqueued
    WaitingForConstraints --> Running: OS dispatch
    Running --> WaitingForConstraints: Network/Power changed
    Running --> WaitingAck: Bytes uploaded
    Running --> RetryEligible: Network/server transient
    Running --> NeedsAuth: 401 / owner invalid
    Running --> PausedByUser: Explicit cancel
    WaitingAck --> Confirmed: Receipt stored in DB
    WaitingAck --> RetryEligible: ACK lost / unknown
    RetryEligible --> WaitingForConstraints: Backoff + reenqueue
    NeedsAuth --> EligibleToEnqueue: Owner reauthorized
    PausedByUser --> EligibleToEnqueue: Explicit resume
    Confirmed --> [*]: Retention policy
~~~

**Đây là trạng thái domain, không phải enum WorkInfo mặc định.** `WorkInfo.State.ENQUEUED` có thể là chờ delay, constraints, quota, backoff hoặc scheduler; để nói chính xác lý do trong UI, cần telemetry/repository và ngôn ngữ thận trọng.

### 21.1. Vì sao không ghi “Đang gửi” khi work ENQUEUED?

Vì OS có thể chưa mở mạng, không có sạc hoặc đang tiết kiệm pin. Tốt hơn hiển thị:
- “Đã lưu để gửi sau.”
- “Sẽ đồng bộ khi mạng phù hợp.”
- “Đang chờ cắm sạc để tải tài nguyên lớn.”
- “Không đủ dung lượng để giải nén.”
- “Cần đăng nhập lại.”
- “Đang truyền 42%.”
- “Đang xác nhận với máy chủ.”
- “Đã đồng bộ (biên nhận BB-73).”

**Nếu app không biết chính xác vì sao JobScheduler hoãn**, không giả một nguyên nhân duy nhất như “Do pin yếu”; chỉ nói “Đang chờ điều kiện thiết bị/hệ thống” trừ khi có bằng chứng.

## 22. Offline-first: outbox phải tồn tại trước scheduling

~~~mermaid
sequenceDiagram
    participant A as User A
    participant Repo as Local Repository
    participant OS as OS Scheduler
    participant Net as Backend
    participant UI as Delivery UI

    A->>Repo: Lưu proof 18 MiB cho đơn 73
    Repo->>Repo: Stage file + hash + owner
    Repo->>Repo: DB transaction op-73 Ready
    Repo-->>UI: Đã lưu trên thiết bị
    Repo->>OS: Enqueue work theo data/power policy
    Note over OS: Có thể chưa được dispatch
    OS-->>Repo: Worker runs when eligible
    Repo->>Repo: Recheck file, owner, auth
    Repo->>Net: Upload / same operationId
    Net-->>Repo: Receipt BB-73
    Repo->>Repo: Commit Confirmed receipt
    Repo-->>UI: Đã gửi
~~~

**Không schedule trước khi file/DB commit** rồi hy vọng worker chờ file sẵn sàng. OS có thể dispatch rất nhanh, thấy file 0 B và gửi sai payload. Nếu enqueue lỗi, DB Ready còn đó để app quét lên lịch lại khi thích hợp.

### 22.1. Bất biến phục hồi

- Không có operationId nào được enqueue mà không có row DB tương ứng, trừ khi có cleanup rõ.
- File/DB có thể mất đồng bộ do crash: reconciliation file mồ côi/NeedsFile.
- Operation có **immutable account/tenant/payload revision**.
- Worker đọc DB khi dispatch, không dựa vào ViewModel đang sống.
- Network fail/constraint stop không xóa staged file.
- Receipt trùng `op-73` được xử lý idempotent; ACK mất không tạo xác nhận trùng.
- A logout trước dispatch thì `NeedsAuth`, không lấy token B.
- User “Xóa chứng từ” khác “Tạm dừng gửi” và retention/remote revoke riêng.

## 23. Quan sát trạng thái thật: metrics và UI trung thực

| Metric | Ý nghĩa | Vì sao cần |
| --- | --- | --- |
| Enqueue age | DB Ready → lên lịch | Phát hiện app quên enqueue |
| Dispatch latency | Enqueue → OS start | Quan sát delay/backoff/quota |
| Constraint snapshot | Mạng metered, charging, battery/storage khi API có | Debug trường hợp chờ |
| Runtime stop reason | Constraint/cancel/timeout/quota nếu OS cho biết | Phân biệt user và OS stop |
| Retry count | Số lần request thật | Phát hiện retry bão |
| Bytes sent vs bytes acknowledged | Client progress vs server commit | Ngăn Confirmed giả |
| File existence/hash/size | Integrity staging | Phát hiện thiếu file |
| HTTP error class | 401/403/5xx/DNS/TLS/timeout | Chọn NeedsAuth/Forbidden/Retry |
| Receipt reconciliation | ACK lost/idempotency | Ngăn duplicate |
| Active duplicate count | Nhiều worker chung operation | Mục tiêu 0 |
| Battery/network data delta | Đo device thực | Tối ưu energy/data cost |
| User override/cancel | Thay data policy | Tôn trọng lựa chọn |

**Không log** raw file chứng từ, địa chỉ, token, account secret, network SSID, GPS hoặc full URL có query token. Khi cần debug chỉ dùng opaque operation ID và telemetry tổng hợp theo retention policy.

### 23.1. Performance cần baseline có điều kiện tương đương

Đo upload 18 MiB hoặc tải map 350 MiB trên Wi-Fi và cellular sẽ có kết quả rất khác. Ghi device/OS/network type/Low Power Mode, battery và quotas theo API. **Không tuyên bố “BatteryNotLow tiết kiệm 40% pin”** chỉ vì worker không chạy khi pin thấp; đó là hành vi trì hoãn, còn năng lượng tổng phải đo qua toàn bộ quy trình.
## 24. Kotlin: policy thuần với fake environment để test

Tách **business/UI readiness** khỏi cách OS lên lịch. Một snapshot giả cho phép unit test lựa chọn công việc mà không cần chờ Wi-Fi, sạc hoặc GPS trên thiết bị thật.

~~~kotlin
enum class PolicyResult {
    READY_TO_SCHEDULE,
    WAIT_FOR_NETWORK,
    WAIT_FOR_CHARGING,
    WAIT_FOR_BATTERY,
    WAIT_FOR_STORAGE,
    NEEDS_AUTH,
    NEEDS_FILE,
    ALREADY_CONFIRMED
}

data class JobPolicy(
    val requiresNetwork: Boolean,
    val onlyUnmetered: Boolean,
    val requiresCharging: Boolean,
    val requiresBatteryNotLow: Boolean,
    val requiresStorageNotLow: Boolean
)

data class DeviceSnapshot(
    val connected: Boolean,
    val unmetered: Boolean,
    val charging: Boolean,
    val batteryNotLow: Boolean,
    val storageNotLow: Boolean
)

data class BusinessSnapshot(
    val hasFile: Boolean,
    val ownerAuthenticated: Boolean,
    val confirmed: Boolean
)

fun evaluateJobReadiness(
    policy: JobPolicy,
    device: DeviceSnapshot,
    business: BusinessSnapshot
): PolicyResult {
    if (business.confirmed) {
        return PolicyResult.ALREADY_CONFIRMED
    }
    if (!business.hasFile) {
        return PolicyResult.NEEDS_FILE
    }
    if (!business.ownerAuthenticated) {
        return PolicyResult.NEEDS_AUTH
    }

    if (policy.requiresNetwork && !device.connected) {
        return PolicyResult.WAIT_FOR_NETWORK
    }
    if (policy.onlyUnmetered && !device.unmetered) {
        return PolicyResult.WAIT_FOR_NETWORK
    }
    if (policy.requiresCharging && !device.charging) {
        return PolicyResult.WAIT_FOR_CHARGING
    }
    if (policy.requiresBatteryNotLow &&
        !device.batteryNotLow
    ) {
        return PolicyResult.WAIT_FOR_BATTERY
    }
    if (policy.requiresStorageNotLow &&
        !device.storageNotLow
    ) {
        return PolicyResult.WAIT_FOR_STORAGE
    }
    return PolicyResult.READY_TO_SCHEDULE
}
~~~

**Phạm vi:** hàm chỉ mô phỏng điều kiện và tạo lý do UI, **không thay** WorkManager `Constraints` hoặc scheduling OS. Production cần mô hình `Unknown/Unavailable` cho các snapshot không xác định, tránh coi “chưa có dữ liệu” thành true. Thứ tự trả về chỉ ưu tiên **một lý do**; khi thiếu cả mạng và sạc, app có thể muốn hiển thị nhiều lý do. `READY_TO_SCHEDULE` tuyệt đối **không đồng nghĩa đã chạy**.

### 24.1. JUnit: test các nhánh và thứ tự

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class JobReadinessPolicyTest {
    private val policy = JobPolicy(
        requiresNetwork = true,
        onlyUnmetered = true,
        requiresCharging = true,
        requiresBatteryNotLow = true,
        requiresStorageNotLow = true
    )

    private val readyDevice = DeviceSnapshot(
        connected = true,
        unmetered = true,
        charging = true,
        batteryNotLow = true,
        storageNotLow = true
    )

    private val readyBusiness = BusinessSnapshot(
        hasFile = true,
        ownerAuthenticated = true,
        confirmed = false
    )

    @Test fun allRequirementsMetIsEligibleNotExecuted() {
        assertEquals(
            PolicyResult.READY_TO_SCHEDULE,
            evaluateJobReadiness(
                policy, readyDevice, readyBusiness
            )
        )
    }

    @Test fun meteredNetworkBlocksUnmeteredJob() {
        assertEquals(
            PolicyResult.WAIT_FOR_NETWORK,
            evaluateJobReadiness(
                policy,
                readyDevice.copy(unmetered = false),
                readyBusiness
            )
        )
    }

    @Test fun missingChargingBlocksBulkJob() {
        assertEquals(
            PolicyResult.WAIT_FOR_CHARGING,
            evaluateJobReadiness(
                policy,
                readyDevice.copy(charging = false),
                readyBusiness
            )
        )
    }

    @Test fun lowBatteryBlocksWhenPolicyNeedsIt() {
        assertEquals(
            PolicyResult.WAIT_FOR_BATTERY,
            evaluateJobReadiness(
                policy,
                readyDevice.copy(batteryNotLow = false),
                readyBusiness
            )
        )
    }

    @Test fun lowStorageBlocksPrefetch() {
        assertEquals(
            PolicyResult.WAIT_FOR_STORAGE,
            evaluateJobReadiness(
                policy,
                readyDevice.copy(storageNotLow = false),
                readyBusiness
            )
        )
    }

    @Test fun missingFileIsNotNetworkFailure() {
        assertEquals(
            PolicyResult.NEEDS_FILE,
            evaluateJobReadiness(
                policy,
                readyDevice.copy(connected = false),
                readyBusiness.copy(hasFile = false)
            )
        )
    }

    @Test fun loggedOutOwnerMustNotBorrowOtherToken() {
        assertEquals(
            PolicyResult.NEEDS_AUTH,
            evaluateJobReadiness(
                policy,
                readyDevice,
                readyBusiness.copy(ownerAuthenticated = false)
            )
        )
    }

    @Test fun confirmedMustNotUploadAgain() {
        assertEquals(
            PolicyResult.ALREADY_CONFIRMED,
            evaluateJobReadiness(
                policy,
                readyDevice,
                readyBusiness.copy(confirmed = true)
            )
        )
    }
}
~~~

### 24.2. Vì sao test này chưa đủ để phát hành?

- `READY_TO_SCHEDULE` không bảo đảm OS dispatch do Doze/quota/standby.
- Snapshot `connected` không chứng minh server truy cập được.
- `unmetered` không chứng minh interface chắc chắn là Wi-Fi.
- Trạng thái pin/sạc/network thay đổi giữa preflight và HTTP.
- File fake có tồn tại không chứng minh checksum, storage permission hay encoding hợp lệ.
- Auth fake không phát hiện token hết hạn hoặc server 403.
- Worker bị stop vì constraint cần instrumentation/device test.

## 25. Swift: XCTest cho policy BGProcessing và file sẵn sàng

Trên iOS, domain có thể chia sẻ nghĩa policy, nhưng **không giả có API `BatteryNotLow` giống Android**. Với background processing, snapshot thuần dùng để quyết định một job cần mạng/nguồn ngoài, còn `BGTaskScheduler` quyết định khi nào dispatch.

~~~swift
import Foundation

struct ProcessingNeed {
    let requiresNetwork: Bool
    let requiresExternalPower: Bool
    let needsStagedFile: Bool
}

struct ProcessingSnapshot {
    let networkAvailable: Bool
    let charging: Bool
    let stagedFilePresent: Bool
    let ownerAuthenticated: Bool
    let alreadyConfirmed: Bool
}

enum ProcessingReadiness: Equatable {
    case eligibleToRequest
    case waitingForNetwork
    case waitingForPower
    case needsFile
    case needsAuth
    case alreadyConfirmed
}

func evaluateProcessing(
    need: ProcessingNeed,
    snapshot: ProcessingSnapshot
) -> ProcessingReadiness {
    if snapshot.alreadyConfirmed { return .alreadyConfirmed }
    if need.needsStagedFile && !snapshot.stagedFilePresent {
        return .needsFile
    }
    if !snapshot.ownerAuthenticated { return .needsAuth }
    if need.requiresNetwork && !snapshot.networkAvailable {
        return .waitingForNetwork
    }
    if need.requiresExternalPower && !snapshot.charging {
        return .waitingForPower
    }
    return .eligibleToRequest
}
~~~

~~~swift
import XCTest

final class ProcessingReadinessTests: XCTestCase {
    private let need = ProcessingNeed(
        requiresNetwork: true,
        requiresExternalPower: true,
        needsStagedFile: true
    )

    private let ready = ProcessingSnapshot(
        networkAvailable: true,
        charging: true,
        stagedFilePresent: true,
        ownerAuthenticated: true,
        alreadyConfirmed: false
    )

    func testReadyDoesNotMeanRunning() {
        XCTAssertEqual(
            evaluateProcessing(need: need, snapshot: ready),
            .eligibleToRequest
        )
    }

    func testNoNetworkWaits() {
        XCTAssertEqual(
            evaluateProcessing(
                need: need,
                snapshot: ProcessingSnapshot(
                    networkAvailable: false,
                    charging: true,
                    stagedFilePresent: true,
                    ownerAuthenticated: true,
                    alreadyConfirmed: false
                )
            ),
            .waitingForNetwork
        )
    }

    func testNoPowerWaits() {
        XCTAssertEqual(
            evaluateProcessing(
                need: need,
                snapshot: ProcessingSnapshot(
                    networkAvailable: true,
                    charging: false,
                    stagedFilePresent: true,
                    ownerAuthenticated: true,
                    alreadyConfirmed: false
                )
            ),
            .waitingForPower
        )
    }

    func testMissingFileNeedsUserAction() {
        XCTAssertEqual(
            evaluateProcessing(
                need: need,
                snapshot: ProcessingSnapshot(
                    networkAvailable: true,
                    charging: true,
                    stagedFilePresent: false,
                    ownerAuthenticated: true,
                    alreadyConfirmed: false
                )
            ),
            .needsFile
        )
    }

    func testLoggedOutOwnerIsNotReady() {
        XCTAssertEqual(
            evaluateProcessing(
                need: need,
                snapshot: ProcessingSnapshot(
                    networkAvailable: true,
                    charging: true,
                    stagedFilePresent: true,
                    ownerAuthenticated: false,
                    alreadyConfirmed: false
                )
            ),
            .needsAuth
        )
    }
}
~~~

**Đây là XCTest cho domain decision**, không test BGTaskScheduler/URLSession thật. `eligibleToRequest` nghĩa policy của app cho phép gửi yêu cầu, OS có thể không dispatch; backend vẫn có thể trả 401/403/503. Khi iOS bị user force-quit, background URLSession chịu hạn chế riêng; không hứa tự khởi động lại như khi OS terminate.

## 26. Test scheduling trên thiết bị: mô phỏng ràng buộc thay đổi

### 26.1. Android

1. Enqueue job khi offline, ghi `WorkInfo.State.ENQUEUED`, bật mạng rồi xem lúc nào OS dispatch; **không assert thời gian chính xác**.
2. Test `UNMETERED` trên Wi-Fi thường, hotspot metered, cellular và tình huống roaming; ghi metering OS báo.
3. Enqueue `CHARGING` khi rút sạc, rồi cắm sạc; đo dispatch latency chứ không coi user cắm sạc là job đã chạy.
4. Bật Battery Saver/pin thấp khi có thể kiểm thử an toàn; xác minh `BatteryNotLow` không phải threshold tùy ý.
5. Đặt storage low, kiểm tra `ENOSPC`, file missing, app quota và cleanup.
6. Đang upload thì đổi Wi-Fi → metered; worker bị stop hoặc transfer error; outbox/file vẫn nguyên vẹn.
7. Đang gửi gần xong thì kill process/reboot; kiểm tra reconcile, không mất `op-73`.
8. Dùng `WorkManager TestDriver`/test APIs theo thư viện để mô phỏng constraint/initial delay; production scheduler có thể khác.
9. Trên Android 16, test job quota với long-running Worker thay vì nghĩ foreground worker miễn quota.
10. Khi user chủ động chuyển file rất dài, test UIDT/notification/eligibility trên Android 14+ nếu kiến trúc chọn UIDT.

### 26.2. iOS

1. `BGProcessingTaskRequest.requiresNetworkConnectivity=true`: thử offline/online, OS không có nghĩa vụ dispatch ngay.
2. `requiresExternalPower=true`: rút/cắm sạc, không suy task luôn chạy trong một phút.
3. So sánh foreground/default `URLSession.waitsForConnectivity` với background session: **background vốn đợi connectivity**, flag bị ignore.
4. Bật/tắt Cellular Data, Low Data Mode, Personal Hotspot và Wi-Fi; kiểm tra các `allows*` flags.
5. Bật Low Power Mode: quan sát trì hoãn discretionary job; không coi đây là permission hay hard deadline.
6. Background URLSession từ file đã stage: OS terminate process rồi relaunch nhận callbacks đúng identifier.
7. User force-quit khác OS terminate: thử riêng, không hứa auto resume/relaunch.
8. BGTask expiration handler hủy/checkpoint và gọi completion; không để task chạy vô hạn.
9. Network mất giữa transfer: retry/receipt reconciliation, không Confirmed từ byte count.
10. Simulator chỉ dùng cho một phần logic/cấu hình; device thật cần để kết luận về energy/network/OS policy.

### 26.3. Đừng kiểm thử bằng sleep cứng

Một test `sleep(30s)` rồi assert RUNNING rất dễ flaky. Dùng fake scheduler/clock ở unit và kiểm tra **bất biến trạng thái** ở integration/device test: “không cố chạy khi constraint không đạt”, “khi được OS dispatch, worker recheck readiness”, “stop không làm mất file/opId”. Nếu OS chưa dispatch trong test window, ghi **INCONCLUSIVE/BLOCKED** có bằng chứng, không gán PASS giả.

## 27. Quyền riêng tư, hiệu năng và data cost

Ràng buộc không trực tiếp là runtime permission, nhưng ảnh hưởng chi phí người dùng và dữ liệu:

| Rủi ro | Biện pháp |
| --- | --- |
| Gửi file lớn qua metered khi user chọn unmetered | Gắn policy vào operation và constraints native |
| Retry tạo nhiều bản upload | Stable operationId + backend idempotency |
| WorkInfo input/progress chứa tên/file/token | Chỉ opaque ID và phase không nhạy |
| Account A/B trộn worker | Account scope + credential owner |
| Poll network mỗi giây trong nền | Declarative scheduling |
| Low battery nhưng decode lớn | BatteryNotLow/charging theo use case; cancellation/checkpoint |
| Disk low nhưng job tải 350 MiB | Kiểm tra available bytes và xử lý ENOSPC |
| Timer cứng để đợi mạng | WorkManager/BGTask/background URLSession |
| Network reachable nhưng auth/TLS lỗi | HTTP/TLS/server authorization riêng |
| UI buộc user bật cellular | Fallback/override theo lựa chọn rõ |
| Logs chứa ảnh hoặc PII | Redact/no raw bytes/location, retention giới hạn |

### 27.1. Backpressure và batch sizing

Nếu có **200 ảnh × 18 MiB**, tổng dung lượng khoảng **3.600 MiB ≈ 3,52 GiB**. Không enqueue 200 foreground services hoặc 200 workers để chạy song song “vì có Wi-Fi”. Có thể:

- Group theo tenant/account nhưng giữ **operationId riêng** và authorization.
- Giới hạn parallel transfers theo coordinator/server policy.
- Throttle progress và lưu checkpoint có xác nhận.
- Ưu tiên ảnh user vừa bấm gửi, không đưa mọi job vào expedited work.
- Tôn trọng user data cost policy, không tải vô hạn chỉ vì unmetered.
- Khi một operation lỗi vĩnh viễn, không chặn toàn bộ queue của account khác.

## 28. Ma trận 40 ca kiểm thử ràng buộc và readiness

Mỗi ca **độc lập** trừ khi ghi rõ chuỗi bước; không cộng dồn dữ kiện từ ca khác. Fixture Delivery: A/`org-1` được phép đơn **73**, file **18 MiB**, `op-73`, receipt `BB-73`; B chỉ được đơn **91**. Workflow tải map giả định file nén **350 MiB**, giải nén **600 MiB**, bộ nhớ trống **720 MiB**. Các trạng thái WAIT chỉ là lý do chưa đủ điều kiện, không bảo đảm job chạy đúng giờ.

| ID | Điều kiện / hành động | Kỳ vọng |
| --- | --- | --- |
| RC-01 | Ghi draft Room 100 ms | Không mở FGS/WorkManager chỉ vì có công việc |
| RC-02 | Upload metadata vài KiB, mạng bất kỳ | `CONNECTED` có thể đủ cho scheduler, HTTP vẫn kiểm tra |
| RC-03 | Bulk map download, user chọn mạng không tính phí | `UNMETERED`, không nói Wi-Fi luôn |
| RC-04 | Hotspot Wi-Fi bị OS đánh dấu metered | `UNMETERED` chưa đạt, job chờ |
| RC-05 | Cellular được OS đánh dấu temporarily unmetered | Không kết luận interface chắc chắn Wi-Fi |
| RC-06 | Mạng CONNECTED nhưng captive portal | HTTP không đến backend, xử lý retry phù hợp |
| RC-07 | Job yêu cầu NOT_ROAMING, thiết bị roaming | Chờ mạng không roaming |
| RC-08 | Thumbnail không cần mạng, đang offline | `NOT_REQUIRED`, OS có thể dispatch |
| RC-09 | Job cần sạc, user rút sạc | Chờ charging |
| RC-10 | Job cần `BatteryNotLow`, OS báo pin thấp | Chờ, không gán threshold 30% |
| RC-11 | Pin đầy nhưng Battery Saver bật | OS vẫn có thể giới hạn/throttle |
| RC-12 | Job cần StorageNotLow, OS báo low | Chờ ràng buộc |
| RC-13 | StorageNotLow đạt nhưng free=720 MiB, cần 950 MiB | Domain preflight từ chối; thiếu 230 MiB chưa kể margin |
| RC-14 | Network + charging + battery + storage đều đạt | Eligible, chưa chắc OS dispatch ngay |
| RC-15 | Một constraint mất khi work đang chạy | WorkManager có thể stop, giữ checkpoint |
| RC-16 | Worker trả Result sau khi đã bị stopped | WorkManager có thể bỏ qua result |
| RC-17 | Network mất sau 10/18 MiB | Cancel/cooperative stop, giữ file |
| RC-18 | Network quay lại nhưng server đã nhận chunk | Resume/reconcile đúng server contract |
| RC-19 | HTTP 503 khi network CONNECTED | Retry với backoff, không đổi sang NeedsAuth |
| RC-20 | HTTP 403 cho B cố gửi đơn 73 | Forbidden; không xin quyền network/pin để sửa |
| RC-21 | HTTP 401 cho owner A | NeedsAuth, không dùng token B |
| RC-22 | 100% bytesWritten nhưng chưa receipt | WaitingAck, không Confirmed |
| RC-23 | Server commit BB-73 nhưng ACK mất | Reconcile cùng op-73 |
| RC-24 | File staging op-73 mất trước dispatch | NeedsFile, không upload 0 B |
| RC-25 | WorkManager KEEP còn job, user đổi data policy | Constraints cũ có thể còn; cần update có guard |
| RC-26 | Multiple enqueue cùng unique work | Một active theo policy, backend vẫn idempotent |
| RC-27 | App reboot/process death, DB Ready còn | Reconcile và schedule hợp lệ, không mất outbox |
| RC-28 | Periodic job 24h, network unavailable | Có thể delay/skip, không assert đúng 02:00 |
| RC-29 | Android 16 long-running Worker dùng FGS | Job quota vẫn có thể áp dụng |
| RC-30 | Android 14+ user-started long transfer | Cân nhắc UIDT với eligibility/notification |
| RC-31 | iOS BGProcessing requiresNetworkConnectivity=true | OS không có SLA chính xác, network là điều kiện |
| RC-32 | iOS BGProcessing requiresExternalPower=true, rút sạc | Chờ nguồn ngoài, không tạo deadline |
| RC-33 | iOS earliestBeginDate=+1h | Không hứa bắt đầu đúng 1 giờ |
| RC-34 | iOS URLSession background offline | OS đợi kết nối; `waitsForConnectivity` bị ignore |
| RC-35 | iOS allowsExpensive=false, cellular/hotspot expensive | Không ép transfer qua mạng tính phí trái policy |
| RC-36 | iOS Low Data Mode, allowsConstrained=false | Không thực hiện qua constrained path đó |
| RC-37 | iOS Low Power Mode bật | Không coi BGTask phải chạy ngay |
| RC-38 | A logout/B login khi op-73 chưa dispatch | Worker không gửi op-73 bằng token B |
| RC-39 | A chủ động cho metered để gửi ngay | Policy update rõ ràng, không âm thầm override |
| RC-40 | VoiceOver/TalkBack và work ENQUEUED | UI nói “Chờ điều kiện”, không “Đang gửi” |

### 28.1. Bằng chứng cần ghi

- Android API/targetSdk/WorkManager version hoặc iOS/iPadOS/SDK/device.
- Work request ID, unique work name, constraints, periodic/one-shot/UIDT.
- Network transport vs metered/roaming/constrained, charging, batteryNotLow/Low Power Mode.
- OS dispatch/stop timestamps, không nhầm enqueue time với start time.
- Domain readiness file/hash/owner/credential; không lưu PII/raw token.
- HTTP status, retry/backoff, bytes sent và receipt commit.
- Outbox state trước/sau, server operationId, account A/B isolation.
- Accessibility labels và user choice khi thay data policy.
- PASS/FAIL/BLOCKED/NOT_APPLICABLE có bằng chứng, nhất là nếu OS không dispatch trong test window.

## 29. Bài thực hành: chọn ràng buộc cho Delivery và bản đồ offline

### 29.1. Dữ liệu chung giả định

Ứng dụng **Delivery** có hai workflow **độc lập**.

**Workflow U — ảnh chứng từ**
- Nhân viên **A** thuộc `org-1`, có quyền đơn **73**.
- Ảnh đã stage **18 MiB = 18.874.368 byte**.
- Outbox `operationId=op-73`, fileId `proof-73`, state Ready; backend nếu commit trả receipt `BB-73`.
- User được chọn “Gửi qua mọi mạng” hoặc “Đợi mạng không tính phí”.
- A có thể logout và **B** (chỉ quyền đơn **91**) active trước khi worker được dispatch.
- Upload deferrable qua WorkManager; khi user-started long transfer Android 14+ cân nhắc UIDT; iOS dùng background URLSession từ file.
- Bắt buộc xử lý Cancel/retry/reconciliation; server auth không phụ thuộc loại mạng.

**Workflow M — bộ bản đồ offline**
- File tải nén **350 MiB**.
- File sau giải nén **600 MiB**.
- Trong một giai đoạn phải giữ cả hai: **950 MiB**, chưa tính margin/journal.
- Dung lượng còn trống là **720 MiB**.
- Product policy: chỉ cập nhật khi mạng **unmetered**, có sạc, batteryNotLow và storageNotLow theo OS.
- Vẫn phải kiểm tra dung lượng thật trước khi tải/giải nén.

**Lưu ý:** các số liệu là fixture cho test, **không là cam kết OS**. Workflow U/M không dùng chung file/quota/timeline.

### 29.2. Nhánh độc lập

| Nhánh | Dữ kiện | Câu hỏi |
| --- | --- | --- |
| **P1 — U mọi mạng** | A chọn gửi mọi mạng, hiện cellular metered | Constraint nào phù hợp? |
| **P2 — U unmetered** | A chọn đợi mạng không tính phí, hiện cellular metered | Dispatch ngay không? |
| **P3 — U/Wi-Fi loss** | Đã gửi 10/18 MiB thì mất Wi-Fi | Worker/file/outbox thế nào? |
| **P4 — U/ACK lost** | Server commit `BB-73`, response mất | Retry operation ID nào? |
| **P5 — U/auth** | A logout, B login trước dispatch | Token nào được dùng? |
| **P6 — U/policy change** | A đổi chờ unmetered sang mọi mạng khi KEEP đã enqueued | Constraints có đổi tự động? |
| **P7 — M/storage** | Cần 950 MiB, còn 720 MiB | Thiếu bao nhiêu trước margin? |
| **P8 — M/charging** | Network unmetered, user rút sạc | Điều kiện AND thỏa không? |
| **P9 — M/battery** | Đang sạc nhưng OS báo battery low | Có chạy ngay không? |
| **P10 — M/network** | Wi-Fi hotspot được OS báo metered | Có coi là UNMETERED? |
| **P11 — iOS BGProcessing** | Tải map khi sạc và có mạng | Cấu hình hai option nào? |
| **P12 — iOS background URLSession** | Upload 18 MiB, chỉ non-expensive/non-constrained network | Cấu hình và mapping DB thế nào? |
| **P13 — UIDT** | User bắt đầu long transfer Android 14/16 | Vì sao cân nhắc UIDT? |
| **P14 — UI** | WorkInfo ENQUEUED 10 phút | Nói “Đang gửi 10 phút” có đúng? |
| **P15 — Periodic** | Refresh 24h nhưng không có mạng | Có bảo đảm chạy không? |

### 29.3. Nhiệm vụ người học

1. Lập bảng OS constraints, business readiness và server permission cho U và M.
2. Chọn `CONNECTED` hay `UNMETERED` cho U theo user preference; giải thích Wi-Fi không luôn unmetered.
3. Viết `Constraints.Builder` cho M đủ network, charging, batteryNotLow và storageNotLow.
4. Tính byte ảnh U, dung lượng M và phần thiếu của M nếu chỉ còn 720 MiB.
5. Tạo `OneTimeWorkRequest` từ `operationId`, enqueue unique theo account; giải thích `KEEP` không tự đổi constraints.
6. Vẽ flow `Ready → WaitingForConstraints → Running → WaitingAck → Confirmed` cùng NeedsAuth/NeedsFile/RetryEligible.
7. Với P3, trình bày cách worker stop và giữ staging/checkpoint; bytesSent khác bytesAck.
8. Với P4, giải thích backend idempotency/ACK lost.
9. Với P5, lập test owner guard để A không upload bằng token B.
10. Với P8/P9, giải thích điều kiện AND và eligible không có nghĩa Running ngay.
11. Viết Swift `BGProcessingTaskRequest` có requiresNetworkConnectivity/externalPower cho M, phân biệt earliestBeginDate.
12. Đặt `URLSessionConfiguration.background` cost policy cho U khi A chọn unmetered, giải thích `waitsForConnectivity`.
13. Dùng fake snapshots, JUnit và XCTest cho network unavailable, low power, missing file, logout, already confirmed.
14. Viết Android device test Wi-Fi → metered khi worker đang chạy; iOS OS termination khác user force-quit.
15. Chọn **ít nhất 20 ca RC-01…RC-40** làm test plan có setup/OS/SDK, expected, evidence và outcome.
16. Đề xuất UX accessible cho trạng thái chờ điều kiện và override gửi ngay có user consent.

### 29.4. Hướng tự đối chiếu

| Nhánh | Đáp án theo policy giả định |
| --- | --- |
| P1 | `CONNECTED` nếu policy cho mọi mạng; request/server vẫn có thể fail |
| P2 | `UNMETERED`, job chờ mạng OS xem không metered |
| P3 | WorkManager có thể stop, giữ file/op-73/checkpoint; không mất proof |
| P4 | Cùng `op-73`, reconcile `BB-73`; không tạo duplicate |
| P5 | `NeedsAuth`/pause A, không dùng token B |
| P6 | `KEEP` có thể giữ constraints cũ, phải update/re-enqueue có guard |
| P7 | **950 − 720 = 230 MiB thiếu** trước margin |
| P8 | Charging=false nên AND chưa đạt |
| P9 | BatteryNotLow=false, chờ dù thiết bị đang sạc |
| P10 | Hotspot metered không đáp ứng UNMETERED |
| P11 | `requiresNetworkConnectivity=true` + `requiresExternalPower=true`, OS chọn thời điểm |
| P12 | File-based background URLSession, expensive/constrained false theo policy, DB owner/op/task mapping |
| P13 | UIDT cho user-started long transfer có điều kiện trên Android 14+, không mặc định mọi upload |
| P14 | ENQUEUED là chờ dispatch/constraints, chưa Running |
| P15 | Periodic job có thể delay/skip nếu constraints chưa đạt |

**Tiêu chí đạt:** chọn constraint đúng loại việc, phân biệt metered/Wi-Fi, không nhầm batteryNotLow với phần trăm pin, tính storage bytes thực, không hứa OS đúng lịch, giữ outbox/idempotency qua thay đổi mạng/pin/account/process.

## 30. Sai lầm, checklist phát hành và tài liệu chính thức

### 30.1. Sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Có mạng là mọi job sẵn sàng | File/auth/server chưa hợp lệ | Ba lớp readiness riêng |
| `CONNECTED` nghĩa backend khỏe | DNS/TLS/HTTP vẫn fail | Request thật và phân loại response |
| `UNMETERED` nghĩa Wi-Fi chắc chắn | Hotspot/cellular khác nhau | Network cost semantics đúng |
| `NOT_ROAMING` nghĩa không dùng cellular | Non-roaming cellular vẫn có thể dùng | Tách network type/roaming |
| BatteryNotLow = pin trên 30% | Threshold OS không cố định | Custom policy riêng nếu cần |
| Charging nghĩa job chạy ngay | Doze/quota/network vẫn áp dụng | Eligible khác Running |
| StorageNotLow bảo đảm đủ 950 MiB | Có thể disk full | Available bytes/margin/ENOSPC |
| Mọi job UNMETERED + Charging | Tác vụ nhỏ chờ vô hạn | Constraint theo workload |
| Worker stopped thì xóa outbox | Mất payload chưa ACK | Persist checkpoint, retry |
| `Result.success()` sau bytesWritten | Chưa có server receipt | WaitingAck và verify |
| Catch CancellationException rồi success | Sai nghĩa cancellation | Propagate cancellation |
| `KEEP` tự đổi work constraints | Work cũ vẫn chờ | Update/re-enqueue có guard |
| Periodic chạy đúng 02:00 | OS có thể delay/skip | Không hứa SLA giờ |
| FGS vượt low battery/quotas | Sai OS policy | Scheduler chuyên biệt |
| Android 16 foreground Worker miễn quota | Vẫn bị giới hạn | UIDT/policy phù hợp |
| iOS có BatteryNotLow API như Android | Không tương đương | BGProcessing power/OS policy |
| iOS requiresNetworkConnectivity nghĩa Wi-Fi | Cellular vẫn có thể đủ | URLSession cost policy |
| earliestBeginDate là deadline | Task không chắc chạy | Chỉ mốc sớm nhất |
| Background URLSession cần waitsForConnectivity=true | Flag bị ignore với background | Dựa semantics background |
| NWPathMonitor giữ app chạy nền | Monitor không là scheduler | BGTaskScheduler/URLSession |
| Low Power Mode tắt nghĩa job chạy ngay | OS điều phối độc lập | Không cam kết |
| A logout worker dùng token B | Rò dữ liệu/sai auth | Owner-scoped credential |
| Gửi file trong Worker Data | Vượt giới hạn, không bền | File staging + opaque ID |
| ACK mất tạo operation ID mới | Duplicate nghiệp vụ | Same idempotency key |
| Enqueue trước file+DB commit | Worker thấy file 0 B | Persist trước schedule |
| Log file path/PII | Lộ chứng từ, token | Redacted diagnostics |
| “Đang gửi” khi ENQUEUED | UX sai | “Chờ điều kiện” |
| Test sleep 30s assert Running | Flaky vì OS | Fake clock và device tests |
| Không thử Wi-Fi → metered lúc job chạy | Bỏ sót cancellation | Network transition tests |
| Chỉ test một OS version | Không thấy quota/availability | Android/iOS support matrix |

### 30.2. Checklist trước release

- [ ] Mỗi workload có mức khẩn, network cost, energy/storage policy và fallback.
- [ ] Business readiness file/auth/owner/state kiểm tra **sau khi OS dispatch**, không chỉ lúc enqueue.
- [ ] Android `NetworkType` đúng ngữ nghĩa, không coi `UNMETERED` là “chỉ Wi-Fi”.
- [ ] Sạc/pin/storage constraints có lý do đúng nhu cầu, không đặt cứng cho mọi job.
- [ ] Nếu cần số byte trống cụ thể, đã dùng filesystem quota/preflight và xử lý ENOSPC.
- [ ] Có cooperative cancel/stopped handling khi constraints mất giữa chừng.
- [ ] Retry/backoff chỉ cho lỗi transient; 401/403/missing file không spin retry.
- [ ] Unique work và update policy khi user đổi lựa chọn đã được test.
- [ ] WorkInfo ENQUEUED/RUNNING và domain WaitingAck/Confirmed hiển thị khác nhau.
- [ ] Outbox đã commit trước khi enqueue; worker dùng immutable owner/file/opId, không currentAccount singleton.
- [ ] Confirmed chỉ sau khi receipt hợp lệ được commit vào DB.
- [ ] Không coi FGS/expedited/UIDT là lối né constraints hoặc JobScheduler quotas.
- [ ] iOS BGProcessingTaskRequest có requiresNetworkConnectivity/externalPower đúng, không hứa chạy đúng giờ.
- [ ] iOS background URLSession dùng file-based upload, cost policy, session identifier/task mapping bền vững.
- [ ] Không dùng waitsForConnectivity trong background session làm bảo đảm riêng.
- [ ] iOS NWPathMonitor/Low Power Mode chỉ là signals, không thay OS scheduler.
- [ ] Đã thử Android Wi-Fi/cellular/hotspot, metered/roaming, sạc/pin/storage/quota.
- [ ] Đã thử iOS Low Data Mode, expensive network, Low Power Mode và background relaunch.
- [ ] Đã thử process death, Cancel, ACK lost, A/B account switch và backend auth.
- [ ] Không log ảnh chứng từ, file bytes, location, network SSID, token.
- [ ] TalkBack/VoiceOver, “Chờ điều kiện”, Retry và explicit user override đều được kiểm tra.
- [ ] Có unit test policy, integration DB/server và device test OS actual scheduling.
- [ ] QA report nêu giới hạn đo thời điểm dispatch, không gán PASS giả khi OS chưa chạy.

### 30.3. Tài liệu nền tảng chính thức

- Android — [Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work): `Constraints`, network/charging/battery/storage, periodic và backoff.
- Android — [Constraints.Builder](https://developer.android.com/reference/androidx/work/Constraints.Builder): API thiết lập điều kiện và giới hạn phiên bản.
- Android — [NetworkType](https://developer.android.com/reference/androidx/work/NetworkType): `CONNECTED`, `UNMETERED`, `NOT_ROAMING`, `METERED`, `TEMPORARILY_UNMETERED`.
- Android — [Manage work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work): stop/cancel khi constraints thay đổi và `onStopped`.
- Android — [WorkManager overview](https://developer.android.com/develop/background-work/background-tasks/persistent): persistent work/unique/constraints/scheduling.
- Android — [ConnectivityManager.NetworkCallback](https://developer.android.com/reference/android/net/ConnectivityManager.NetworkCallback): quan sát mạng nhưng không thay scheduler.
- Android — [NetworkCapabilities](https://developer.android.com/reference/android/net/NetworkCapabilities): transport, metered, roaming và validated Internet.
- Android — [StatFs](https://developer.android.com/reference/android/os/StatFs): filesystem dung lượng khả dụng.
- Android — [Testing Worker implementations](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing-worker-impl): WorkManager test APIs theo dependency.
- Android — [Android 16 behavior changes](https://developer.android.com/about/versions/16/changes): background job quotas.
- Android — [User-initiated data transfer](https://developer.android.com/develop/background-work/background-tasks/uidt): user-started large transfers.
- Apple — [BGProcessingTaskRequest](https://developer.apple.com/documentation/backgroundtasks/bgprocessingtaskrequest): `requiresNetworkConnectivity` và `requiresExternalPower`.
- Apple — [BGTaskScheduler](https://developer.apple.com/documentation/backgroundtasks/bgtaskscheduler): đăng ký/submit và scheduling OS.
- Apple — [Background Tasks](https://developer.apple.com/documentation/backgroundtasks): refresh/processing và execution limits.
- Apple — [URLSessionConfiguration](https://developer.apple.com/documentation/foundation/urlsessionconfiguration): background session, expensive/constrained/cellular policies.
- Apple — [allowsExpensiveNetworkAccess](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/allowsexpensivenetworkaccess): expensive interface và user data cost.
- Apple — [waitsForConnectivity](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/waitsforconnectivity): **bị ignore trong background sessions** vốn luôn chờ connectivity.
- Apple — [NWPath](https://developer.apple.com/documentation/network/nwpath): `isExpensive`/`isConstrained`.
- Apple — [ProcessInfo.isLowPowerModeEnabled](https://developer.apple.com/documentation/foundation/processinfo/islowpowermodeenabled): Low Power Mode.
- Apple — [Background URLSession](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/background%28withidentifier%3A%29): file transfers do OS quản lý.

**Kết luận:** ràng buộc mạng, pin, sạc và dung lượng chỉ là **điều kiện để hệ điều hành cân nhắc chạy công việc**, không phải bảo đảm thực thi đúng lúc hoặc dữ liệu nghiệp vụ đã sẵn sàng. Một ứng dụng Android/iOS đáng tin kết hợp **constraints native đúng nghĩa, kiểm tra file/auth/account trong repository, retry/backoff có kiểm soát, staging/outbox bền vững và receipt server**. Khi mạng hoặc nguồn điện thay đổi giữa chừng, đó là tình huống bình thường cần được thiết kế và kiểm thử, không phải lý do chạy vòng lặp giữ app sống hoặc làm mất chứng từ.

