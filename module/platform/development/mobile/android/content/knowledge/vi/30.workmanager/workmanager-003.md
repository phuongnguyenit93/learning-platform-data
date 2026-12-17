# Chọn điều kiện mạng và pin theo mục tiêu đồng bộ

> **Học phần:** WorkManager  
> **Bối cảnh:** `ANDROID_APPLICATION_DEVELOPMENT` — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, tổ chức màn hình với ViewModel và luồng dữ liệu, lưu ghi chú bằng Room, đồng bộ khi mất mạng và xử lý tác vụ nền với WorkManager, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play. Bài tập trung vào **chọn ràng buộc mạng, pin và nguồn điện theo mục tiêu của từng loại công việc đồng bộ**, thay vì áp dụng một bộ điều kiện cho toàn ứng dụng.

## 1. Tình huống: cùng là “đồng bộ”, nhưng không nên dùng chung điều kiện

Ứng dụng ghi chú có ba hàng việc:

1. Người dùng vừa sửa tiêu đề và nội dung một ghi chú, tổng dữ liệu cần gửi khoảng **8 KB**.
2. Người dùng đính kèm một video **180 MB** và muốn tải lên để sao lưu.
3. Người dùng bật “Sao lưu toàn bộ tệp qua đêm”, không đòi hoàn tất ngay lúc bấm nút.

Nếu cả ba đều yêu cầu `NetworkType.UNMETERED` và `setRequiresCharging(true)`, một thay đổi văn bản rất nhỏ cũng phải đợi mạng không tính cước và nguồn sạc. Nếu cả ba chỉ yêu cầu `CONNECTED`, video 180 MB có thể dùng hết dung lượng di động và làm cạn pin trái mong đợi.

**Mục tiêu của bài:** biến “đồng bộ dữ liệu” thành **những mục tiêu có mức khẩn cấp, kích thước và chi phí khác nhau**, rồi chọn `Constraints` tương ứng.

> Mọi kích thước, chu kỳ và chính sách ví dụ là giả định của ứng dụng ghi chú minh họa, **không phải ngưỡng Android bắt buộc**. Người dùng/sản phẩm có thể có lựa chọn cho phép đồng bộ lớn bằng dữ liệu di động, chính sách roaming hoặc yêu cầu riêng về pin.

## 2. Sau bài này, bạn cần làm được gì?

- Giải thích `WorkManager` quyết định thời điểm thực thi dựa trên ràng buộc như thế nào.
- Phân biệt `CONNECTED`, `UNMETERED`, `NOT_ROAMING` và những lựa chọn `NetworkType` khác.
- Phân biệt `requiresBatteryNotLow`, `requiresCharging`, `requiresDeviceIdle` và `requiresStorageNotLow`.
- Chọn điều kiện cho ghi chú nhỏ, tải tệp lớn, sao lưu định kỳ và công việc chỉ có dữ liệu local.
- Xây `Constraints` từ **chính sách nghiệp vụ** thay vì hardcode một điều kiện cho mọi WorkRequest.
- Lưu pending operation trong Room trước khi enqueue; không đặt toàn bộ ghi chú/tệp vào `Data` của WorkManager.
- Xử lý thay đổi điều kiện trong lúc Worker chạy, retry, process death và mất phản hồi server.
- Hiển thị trạng thái “Đã lưu trên thiết bị / Chờ mạng phù hợp / Đang đồng bộ / Đã đồng bộ” chính xác.
- Kiểm thử chính sách constraints và các trường hợp chuyển mạng, pin yếu, cắm/rút sạc.
- Hiểu tại sao một công việc **được phép chạy** không đồng nghĩa sẽ **chạy ngay**.

## 3. WorkManager làm gì — và không làm gì?

`WorkManager` là thư viện Android Jetpack hỗ trợ lập lịch công việc **cần hoàn thành bền vững** dù UI không còn mở hoặc ứng dụng bị tạo lại. Nó phối hợp với các thành phần lập lịch của hệ điều hành và áp dụng điều kiện được cấu hình.

```mermaid
flowchart TD
    A["Compose: người dùng sửa ghi chú"] --> B["ViewModel"]
    B --> C["Repository + Room transaction"]
    C --> D["notes / pending_sync / outbox"]
    C --> E["Enqueue WorkRequest"]
    E --> F["WorkManager scheduler"]
    F --> G{"Constraints thỏa và hệ điều hành cho chạy?"}
    G -->|Chưa| H["Giữ công việc chờ"]
    H --> G
    G -->|Có| I["CoroutineWorker"]
    I --> J["Đọc pending từ Room"]
    J --> K["HTTPS API"]
    K --> L["ACK / retry / conflict"]
    L --> D
    D --> M["Flow → StateFlow → Compose"]
```

**WorkManager cung cấp:**

- `OneTimeWorkRequest` cho công việc một lần, ví dụ xử lý hàng đợi ghi chú sau khi người dùng bấm Lưu.
- `PeriodicWorkRequest` cho việc định kỳ dạng **best effort**, ví dụ kiểm tra thay đổi từ server khi có điều kiện.
- `Constraints` cho mạng, pin, sạc, dung lượng lưu trữ và một số điều kiện thiết bị.
- Cơ chế retry/backoff, trạng thái của work, unique work và khả năng tồn tại của yêu cầu lập lịch qua việc tiến trình bị kết thúc trong các điều kiện được hệ điều hành hỗ trợ.

**WorkManager không tự bảo đảm:**

- Công việc chạy ngay tại một thời điểm chính xác.
- Mạng `CONNECTED` luôn kết nối được tới máy chủ.
- Công việc không bao giờ bị dừng giữa chừng.
- Một HTTP request không bị thực hiện trùng sau timeout/retry.
- Các thay đổi chưa ghi vào Room được bảo toàn.
- Một nút “Đồng bộ ngay” nhất thiết hoàn tất tức thì khi pin/mạng không đáp ứng constraints.

Nếu thao tác chỉ cần xảy ra **khi màn hình đang mở và không cần tồn tại sau khi rời màn**, một coroutine thuộc ViewModel có thể hợp lý hơn. Khi thao tác phải tiếp tục/chạy lại sau process death, WorkManager kết hợp Room/outbox mới là lựa chọn tự nhiên.

## 4. Mạng “có kết nối” khác mạng “có thể dùng tiết kiệm”

Android có nhiều `NetworkType` cho WorkManager. Tên gọi thể hiện **điều kiện lập lịch**, không phải cam kết về tốc độ hay phí dữ liệu.

| `NetworkType` | Ý nghĩa ở mức chính sách | Tình huống phù hợp |
|---|---|---|
| `NOT_REQUIRED` | Không bắt buộc mạng. | Nén/dọn dữ liệu local; không phù hợp tác vụ bắt buộc HTTP. |
| `CONNECTED` | Cần mạng đang được coi là có kết nối. | Gửi thay đổi ghi chú nhỏ, lấy metadata, tác vụ cần hoàn tất sớm. |
| `UNMETERED` | Cần mạng được hệ thống xem là **không tính cước theo dung lượng**. | Tải lên tệp lớn, tải ảnh/video đồng bộ khối lượng lớn. |
| `NOT_ROAMING` | Cần mạng không ở trạng thái roaming theo cách hệ thống đánh giá. | Đồng bộ cần tránh roaming, nhưng có thể vẫn dùng mạng tính cước. |
| `METERED` | Chỉ phù hợp khi mạng được xem là metered. | Trường hợp đặc thù; thường **không** phải chính sách mặc định cho sync ghi chú. |
| `TEMPORARILY_UNMETERED` | Loại mạng có khả năng tạm thời không tính cước khi nền tảng hỗ trợ. | Trường hợp chuyên biệt, cần kiểm tra hỗ trợ/semantics theo phiên bản Android. |

### Hiểu đúng UNMETERED

`UNMETERED` **không đồng nghĩa “chỉ Wi-Fi”**:

- Một mạng Wi-Fi có thể được cấu hình là **metered**, ví dụ hotspot chia sẻ dữ liệu di động.
- Một số kết nối khác có thể được hệ thống phân loại là unmetered.
- Phân loại mạng có thể thay đổi theo chính sách thiết bị/nhà mạng/người dùng.

Vì thế, nếu mục tiêu là **tránh phát sinh chi phí truyền tệp lớn**, thường chọn `UNMETERED` hợp lý hơn việc tưởng tượng tồn tại một ràng buộc WorkManager chung tên “Wi-Fi only”. Nếu sản phẩm thực sự đòi một kiểu transport cụ thể, cần thiết kế cơ chế riêng và kiểm chứng tương thích nền tảng; không dùng `UNMETERED` như một khẳng định tuyệt đối về Wi-Fi.

### Hiểu đúng NOT_ROAMING

`NOT_ROAMING` **không đồng nghĩa `UNMETERED`**. Mạng di động trong nước có thể không roaming nhưng vẫn tính cước. Chọn nó khi mục tiêu là **tránh roaming**, không phải khi cần “miễn phí dữ liệu”.

### CONNECTED chưa chắc gọi API thành công

Thiết bị có thể kết nối Wi-Fi nhưng phải đăng nhập captive portal, DNS lỗi, máy chủ đang bảo trì hoặc TLS thất bại. Vì vậy Worker vẫn phải phân loại lỗi HTTP/transport, giữ pending và retry an toàn. Không suy ra `CONNECTED ⇒ server reachable`.

## 5. Điều kiện pin: batteryNotLow, charging và deviceIdle không giống nhau

| Constraint | Ý nghĩa gần đúng | Dùng khi nào? | Lưu ý |
|---|---|---|---|
| `setRequiresBatteryNotLow(true)` | WorkManager chỉ lập lịch khi pin **không bị hệ thống xem là thấp**. | Sync có thể trì hoãn và nên tiết kiệm pin. | Không phải API “pin lớn hơn đúng 20%”; ngưỡng do hệ thống quản lý. |
| `setRequiresCharging(true)` | Thiết bị cần đang trong trạng thái sạc. | Sao lưu video/ảnh lớn qua đêm, công việc CPU/network tốn năng lượng. | Có thể đợi rất lâu nếu người dùng không cắm sạc. |
| `setRequiresDeviceIdle(true)` | Cần trạng thái idle theo nền tảng hỗ trợ. | Một số công việc bảo trì chấp nhận hoãn sâu. | Không tương đương “màn hình vừa tắt”; phụ thuộc hệ điều hành/API. |
| `setRequiresStorageNotLow(true)` | Bộ nhớ thiết bị không bị hệ thống coi là thấp. | Tải tệp lớn, tạo file tạm, xử lý đính kèm. | Không bảo đảm còn đủ dung lượng cho **toàn bộ** file 180 MB. |

`requiresCharging` **khác** `requiresBatteryNotLow`: một thiết bị đang cắm sạc nhưng pin đang rất thấp có thể đáp ứng tiêu chí sạc mà chưa đáp ứng tiêu chí “battery not low” tùy trạng thái hệ thống. Nếu đặt **cả hai**, WorkManager đợi cho đến khi **cả hai** đúng.

Đừng đặt `requiresDeviceIdle(true)` theo thói quen cho đồng bộ ghi chú đang chờ người dùng; thời điểm idle có thể rất muộn và không phù hợp nhu cầu phản hồi nhanh.

### Quy tắc chọn theo mục đích

- Công việc **nhỏ và có giá trị trải nghiệm cao**: đừng tự thêm ràng buộc sạc chỉ để “tối ưu pin”.
- Công việc **lớn, có thể hoãn**: cân nhắc `UNMETERED`, `batteryNotLow` và/hoặc `charging`.
- Công việc **không cần mạng**: chọn `NOT_REQUIRED` thay vì vô tình chờ có Internet.
- Công việc **cấp thiết do người dùng yêu cầu**: xem xét đường thực thi/UX riêng; không tự bẻ chính sách chi phí dữ liệu khi chưa có lựa chọn người dùng.

## 6. Các chính sách mẫu cho ứng dụng ghi chú

Trong ví dụ, người dùng có thể chọn “Chỉ tải tệp lớn bằng mạng không tính cước”. Ta tách các work để không làm đồng bộ ghi chú nhỏ bị chặn sau tệp lớn.

| Mục tiêu | Kích thước giả định | Mạng | Pin/nguồn | Lý do |
|---|---:|---|---|---|
| Gửi thay đổi title/body đang pending | 1–20 KB | `CONNECTED` | Không bắt buộc sạc hoặc batteryNotLow | Ưu tiên sớm; user đang cần dữ liệu nhất quán giữa thiết bị. |
| Kiểm tra thay đổi mới định kỳ | Vài KB–vài trăm KB | `CONNECTED` | Có thể `batteryNotLow` | Có thể hoãn khi pin thấp; không cần chạy đúng phút. |
| Tải tệp đính kèm 50–200 MB | Lớn | `UNMETERED` | `batteryNotLow`; có thể thêm `storageNotLow` | Hạn chế dữ liệu tính cước và ảnh hưởng pin. |
| Sao lưu toàn bộ media qua đêm | Hàng trăm MB–GB | `UNMETERED` | `charging`; cân nhắc `storageNotLow` | Tác vụ trì hoãn được, giá trị lớn nhưng tốn năng lượng. |
| Đồng bộ khi đang roaming bị cấm | Nhỏ/vừa | `NOT_ROAMING` | Tùy quy mô | Tránh roaming nhưng **không** bảo đảm mạng không tính cước. |
| Dọn cache Room local | Không HTTP | `NOT_REQUIRED` | `batteryNotLow` hoặc `charging` khi dọn lớn | Không cần chờ kết nối mạng. |

Đây là **các gợi ý khởi đầu**, không phải một ma trận tối ưu cho mọi ứng dụng. Người dùng cần được biết chính sách đặc biệt với dữ liệu di động, pin và sao lưu có thể trì hoãn.

### Tách công việc quan trọng khỏi công việc nặng

```mermaid
flowchart LR
    A["Room outbox ghi chú"] --> B["OneTime: CONNECTED"]
    B --> C["API PATCH/POST ghi chú"]
    D["Room media upload queue"] --> E["OneTime: UNMETERED + batteryNotLow"]
    E --> F["API upload tệp"]
    G["Sao lưu toàn phần"] --> H["Periodic/OneTime: UNMETERED + charging"]
    H --> I["Backup storage"]
```

Nếu dùng chung một Worker với constraints **chặt nhất**, thay đổi ghi chú 8 KB có thể bị trì hoãn chỉ vì sao lưu video 180 MB. Phân chia queue và WorkRequest theo **mục tiêu nghiệp vụ** giúp user kiểm soát chi phí mà không mất sự linh hoạt.

## 7. Xây chính sách trước, rồi mới tạo Constraints

Để test được, đừng phân tán logic `Constraints.Builder()` ở năm màn hình. Hãy viết một mô hình chính sách thuần Kotlin.

```kotlin
import androidx.work.NetworkType

enum class SyncGoal {
    NOTE_CHANGES,
    PERIODIC_PULL,
    LARGE_ATTACHMENTS,
    OVERNIGHT_BACKUP,
    LOCAL_MAINTENANCE
}

data class SyncRule(
    val networkType: NetworkType,
    val batteryNotLow: Boolean = false,
    val charging: Boolean = false,
    val storageNotLow: Boolean = false
)

fun ruleFor(goal: SyncGoal): SyncRule = when (goal) {
    SyncGoal.NOTE_CHANGES ->
        SyncRule(networkType = NetworkType.CONNECTED)

    SyncGoal.PERIODIC_PULL ->
        SyncRule(
            networkType = NetworkType.CONNECTED,
            batteryNotLow = true
        )

    SyncGoal.LARGE_ATTACHMENTS ->
        SyncRule(
            networkType = NetworkType.UNMETERED,
            batteryNotLow = true,
            storageNotLow = true
        )

    SyncGoal.OVERNIGHT_BACKUP ->
        SyncRule(
            networkType = NetworkType.UNMETERED,
            charging = true,
            storageNotLow = true
        )

    SyncGoal.LOCAL_MAINTENANCE ->
        SyncRule(
            networkType = NetworkType.NOT_REQUIRED,
            batteryNotLow = true
        )
}
```

**Lợi ích:** `ruleFor` là hàm gần như thuần, có thể unit test không cần khởi tạo WorkManager, mạng hay pin thật. Sau đó chuyển `SyncRule` thành `Constraints`.

```kotlin
import androidx.work.Constraints

fun SyncRule.toConstraints(): Constraints =
    Constraints.Builder()
        .setRequiredNetworkType(networkType)
        .setRequiresBatteryNotLow(batteryNotLow)
        .setRequiresCharging(charging)
        .setRequiresStorageNotLow(storageNotLow)
        .build()
```

Trong dự án, import `NetworkType`, `Constraints` và các model ở package phù hợp. API có thể khác biệt theo phiên bản WorkManager/Android; hãy kiểm thử runtime thực cho các trường hợp đặc biệt như idle hoặc mạng tạm unmetered.

## 8. Chính sách phụ thuộc tùy chọn người dùng

Một người dùng muốn cho phép tệp lớn được tải bằng dữ liệu di động vì đang cần gửi gấp. Ta không nên viết cứng `UNMETERED` rồi ẩn lý do “Không thể đồng bộ”.

Mô hình lựa chọn:

```kotlin
data class SyncPreferences(
    val largeUploadsUnmeteredOnly: Boolean = true,
    val largeUploadsRequireCharging: Boolean = false,
    val avoidRoamingForSmallChanges: Boolean = false
)

fun ruleFor(
    goal: SyncGoal,
    settings: SyncPreferences
): SyncRule = when (goal) {
    SyncGoal.NOTE_CHANGES -> SyncRule(
        networkType = if (settings.avoidRoamingForSmallChanges) {
            NetworkType.NOT_ROAMING
        } else {
            NetworkType.CONNECTED
        }
    )

    SyncGoal.LARGE_ATTACHMENTS -> SyncRule(
        networkType = if (settings.largeUploadsUnmeteredOnly) {
            NetworkType.UNMETERED
        } else {
            NetworkType.CONNECTED
        },
        batteryNotLow = true,
        charging = settings.largeUploadsRequireCharging,
        storageNotLow = true
    )

    SyncGoal.PERIODIC_PULL,
    SyncGoal.OVERNIGHT_BACKUP,
    SyncGoal.LOCAL_MAINTENANCE -> ruleFor(goal)
}
```

`SyncPreferences` có thể được lưu bằng DataStore vì đây là **thiết lập nhỏ**, còn bản thân ghi chú và các job pending nên nằm trong Room.

**Một điểm cần nói rõ:** nếu user đổi “Chỉ tải trên unmetered” thành “Cho phép dữ liệu di động”, **WorkRequest đã enqueue không tự động thay constraints theo dữ liệu DataStore mới**. Repository cần quyết định cập nhật/đặt lịch lại work an toàn theo policy của ứng dụng, trong khi payload pending vẫn ở Room.

## 9. One-time work: gửi thay đổi ghi chú nhỏ

Khi người dùng nhấn Lưu, việc **đầu tiên** là commit note và pending command vào Room. Sau đó enqueue work để đẩy thay đổi khi có kết nối.

```mermaid
sequenceDiagram
    participant UI as Compose
    participant VM as ViewModel
    participant DB as Room
    participant WM as WorkManager
    participant API as Server
    UI->>VM: Lưu ghi chú 8 KB
    VM->>DB: Transaction note + outbox command
    DB-->>VM: Lưu local thành công
    VM->>WM: OneTimeWorkRequest(CONNECTED)
    WM-->>WM: Chờ hệ thống/lịch/constraints
    WM->>DB: Đọc đúng pending command
    WM->>API: POST/PATCH với key ổn định
    API-->>WM: ACK
    WM->>DB: Transaction đánh dấu đã xác nhận
    DB-->>UI: Flow cập nhật đã đồng bộ
```

Ví dụ lập lịch:

```kotlin
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

fun enqueueSmallNoteSync(
    workManager: WorkManager,
    accountId: String
) {
    val constraints = SyncRule(
        networkType = NetworkType.CONNECTED
    ).toConstraints()

    val work = OneTimeWorkRequestBuilder<NotesSyncWorker>()
        .setConstraints(constraints)
        .setInputData(
            workDataOf("ownerAccountId" to accountId)
        )
        .setBackoffCriteria(
            BackoffPolicy.EXPONENTIAL,
            30L,
            TimeUnit.SECONDS
        )
        .addTag("note_sync")
        .build()

    workManager.enqueueUniqueWork(
        "note_sync_" + accountId,
        ExistingWorkPolicy.KEEP,
        work
    )
}
```

**Điểm phải hiểu:**

- `ownerAccountId` là thông tin định tuyến, **không phải token**; với hệ thống riêng tư, cân nhắc mã định danh đã ẩn hóa trong tên/tag work.
- `NotesSyncWorker` sẽ **đọc outbox Room** tại thời điểm chạy. Đừng nhét body toàn ghi chú hoặc token vào `WorkRequest.Data`.
- `KEEP` tránh thêm work trùng khi một unique work còn pending/running theo semantics của WorkManager, nhưng **không bảo đảm không bỏ sót wakeup** khi có edit mới ngay lúc work cũ kết thúc. Cần reconciliation.
- Constraints được kiểm tra khi hệ thống chọn chạy. `CONNECTED` không đồng nghĩa chạy ngay sau một giây.
- Khi work bị hủy/stop sau khi request đã tới server, repository phải retry/đối soát idempotent, không mặc định server rollback.

## 10. One-time work: tải tệp đính kèm lớn

Tệp 180 MB nên đi qua queue khác. Chính sách mặc định ví dụ: chỉ chạy khi mạng **unmetered**, pin không thấp và bộ nhớ thiết bị không thấp.

```kotlin
import androidx.work.BackoffPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

fun enqueueAttachmentSync(
    workManager: WorkManager,
    accountId: String
) {
    val rule = ruleFor(SyncGoal.LARGE_ATTACHMENTS)

    val work =
        OneTimeWorkRequestBuilder<AttachmentUploadWorker>()
            .setConstraints(rule.toConstraints())
            .setInputData(
                workDataOf("ownerAccountId" to accountId)
            )
            .setBackoffCriteria(
                BackoffPolicy.EXPONENTIAL,
                45L,
                TimeUnit.SECONDS
            )
            .addTag("attachment_upload")
            .build()

    workManager.enqueueUniqueWork(
        "attachment_upload_" + accountId,
        ExistingWorkPolicy.KEEP,
        work
    )
}
```

**Chú ý:** `setRequiresStorageNotLow(true)` là một tín hiệu hệ thống, không phải kiểm tra đủ byte để tạo file tạm. Worker phải kiểm tra dung lượng/stream khi thực hiện, xử lý `IOException`, file đã bị xóa hoặc URI mất quyền.

Nếu tệp có thể vượt giới hạn thời lượng chạy tác vụ nền thông thường, cần giải pháp tải lên có thể tiếp tục (resumable upload/chunking), cơ chế thực thi dài hạn phù hợp chính sách Android, và trải nghiệm hiển thị tiến độ. **Chỉ thêm WorkManager và UNMETERED không tự bảo đảm hoàn tất upload 1 GB trong một lần chạy.**

### Vì sao không đặt requiresCharging cho mọi tệp lớn?

Sạc giúp tiết kiệm pin nhưng có thể khiến upload đợi rất lâu. Chính sách ví dụ chọn `batteryNotLow=true` cho tệp lớn, chỉ thêm `charging` khi người dùng bật cấu hình tương ứng hoặc với sao lưu nặng qua đêm. Đây là đánh đổi sản phẩm, không có một đáp án duy nhất cho mọi người dùng.

## 11. Sao lưu qua đêm: khi nào nên yêu cầu sạc?

Giả sử người dùng bật “Tải bản sao đầy đủ khi đang sạc và có mạng không tính cước”. Chọn:

```kotlin
val backupConstraints = Constraints.Builder()
    .setRequiredNetworkType(NetworkType.UNMETERED)
    .setRequiresCharging(true)
    .setRequiresStorageNotLow(true)
    .build()
```

Chính sách này **phù hợp** với một tác vụ chấp nhận chờ đợi. Tuy nhiên, “qua đêm” trong ngôn ngữ UX **không phải cam kết sẽ chạy đúng 02:00**. Có thể không có sạc, mạng unmetered, đủ dung lượng hoặc slot lập lịch phù hợp; hệ điều hành còn có thể hoãn chạy.

Nếu sản phẩm có cam kết sao lưu vào một giờ chính xác, không nên hứa nó chỉ bằng `PeriodicWorkRequest` + `Constraints`. Phải thay ngôn ngữ UX thành **“Tự động sao lưu khi thiết bị đáp ứng điều kiện”**, hoặc thiết kế yêu cầu thời gian bằng một cơ chế khác phù hợp chính sách hệ điều hành và nhu cầu thực.

## 12. PeriodicWorkRequest: kiểm tra server định kỳ, không phải đồng bộ tức thì

Ví dụ muốn kiểm tra thay đổi ghi chú từ server **mỗi khoảng 6 giờ** khi có mạng và pin không thấp.

```kotlin
import androidx.work.BackoffPolicy
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import java.util.concurrent.TimeUnit

fun schedulePeriodicPull(
    workManager: WorkManager,
    accountId: String
) {
    val work =
        PeriodicWorkRequestBuilder<PeriodicNotesPullWorker>(
            6L, TimeUnit.HOURS
        )
            .setConstraints(
                ruleFor(SyncGoal.PERIODIC_PULL).toConstraints()
            )
            .setBackoffCriteria(
                BackoffPolicy.EXPONENTIAL,
                30L, TimeUnit.SECONDS
            )
            .build()

    workManager.enqueueUniquePeriodicWork(
        "periodic_notes_pull_" + accountId,
        ExistingPeriodicWorkPolicy.KEEP,
        work
    )
}
```

### Ba giới hạn quan trọng của periodic work

1. Khoảng lặp của WorkManager có mức tối thiểu **15 phút** theo thiết kế của PeriodicWorkRequest. Không thể dùng periodic work làm đồng hồ chạy mỗi vài giây.
2. WorkManager **không bảo đảm chạy đúng mỗi 6 giờ**. Doze, tối ưu pin, giới hạn hệ điều hành và constraints có thể làm trễ hoặc bỏ qua cơ hội chạy.
3. `PeriodicWorkRequest` phù hợp kiểm tra định kỳ **có thể hoãn**. Sau khi người dùng vừa lưu một ghi chú cần đẩy đi, nên có **one-time work** riêng thay vì chỉ đợi chu kỳ tiếp theo.

Nếu đang dùng bản WorkManager có các chính sách cập nhật unique periodic work, xem xét cách thay đổi constraints khi preference của người dùng đổi; `KEEP` sẽ giữ yêu cầu periodic đã tồn tại thay vì tự áp chính sách mới.

## 13. Khi nào không nên dùng periodic work?

Những trường hợp dưới đây **không phù hợp** để chỉ dựa vào một tác vụ định kỳ:

- Người dùng nhấn “Gửi ghi chú ngay” và mong trạng thái đồng bộ được cập nhật sớm.
- Có thao tác sửa/xóa đang chờ trong outbox; nếu không enqueue theo sự kiện, phải đợi một chu kỳ.
- Cần phản hồi khi người dùng đang xem màn hình, như tìm kiếm trực tiếp sau từng ký tự.
- Một công việc có deadline nghiêm ngặt từng giây.
- Cần đồng bộ chỉ một lần khi có mạng trở lại; one-time work với network constraint thường trực tiếp hơn.

**Quy tắc:** `PeriodicWorkRequest` cho **nhu cầu lặp lại có thể trì hoãn**; `OneTimeWorkRequest` cho **một việc đã phát sinh và cần hoàn thành**. Có thể dùng cả hai trong cùng một ứng dụng mà không xem chúng là bản sao của nhau.

## 14. Worker đọc queue Room, không dựa vào WorkRequest.Data để giữ payload

Một Worker đúng vai trò lấy danh sách pending từ repository, gửi một số lệnh trong giới hạn, rồi trả kết quả.

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

sealed interface SyncOutcome {
    data object Drained : SyncOutcome
    data object RetryableFailure : SyncOutcome
    data object NeedsUserAction : SyncOutcome
}

interface NotesSyncRepository {
    suspend fun syncPendingForAccount(
        accountId: String,
        limit: Int
    ): SyncOutcome
}

class NotesSyncWorker(
    context: Context,
    parameters: WorkerParameters,
    private val repository: NotesSyncRepository
) : CoroutineWorker(context, parameters) {

    override suspend fun doWork(): Result {
        val accountId = inputData.getString("ownerAccountId")
            ?: return Result.failure()

        return when (
            repository.syncPendingForAccount(
                accountId = accountId,
                limit = 50
            )
        ) {
            SyncOutcome.Drained -> Result.success()
            SyncOutcome.RetryableFailure -> Result.retry()
            SyncOutcome.NeedsUserAction -> Result.success()
        }
    }
}
```

**Lưu ý triển khai:** Constructor của Worker trên nhận ba tham số vì repository được inject. WorkManager mặc định **không tự khởi tạo** dạng này nếu chưa cấu hình `WorkerFactory`/DI (ví dụ Hilt hỗ trợ WorkManager). Đây là **skeleton thể hiện trách nhiệm**. Nếu sử dụng constructor hai tham số, repository cần được lấy từ dependency graph ứng dụng theo cách an toàn, không hardcode một instance giả.

`NeedsUserAction -> Result.success()` chỉ là **dừng retry tự động của job**, không có nghĩa lệnh trong Room đã ACK. Repository phải giữ trạng thái `BLOCKED` và UI cho người dùng giải quyết. Sau khi giải quyết, lập lịch mới theo policy.

### Vì sao không trả success chỉ vì API request được gửi?

Một lần `PATCH` có thể đã đến server, nhưng response bị mất. Chỉ xóa pending khi có xác nhận theo hợp đồng idempotency/ETag/command status. `Result.success()` biểu thị việc thực thi Worker theo logic của nó; **không tự đồng nghĩa mọi note trong hệ thống đã đồng bộ**.

## 15. Constraints có thể đổi ngay trong lúc Worker đang chạy

Tình huống:

1. Tệp 180 MB được tải lên khi mạng unmetered và pin đủ.
2. Người dùng tắt Wi-Fi, chuyển sang kết nối di động tính cước.
3. `UNMETERED` không còn được đáp ứng.
4. WorkManager có thể **dừng** Worker đang chạy theo chính sách constraints/hệ điều hành.
5. Nếu Worker đã tải lên một phần, cần lưu checkpoint/offset để tiếp tục, không khởi động lại vô hạn từ byte 0.

```mermaid
sequenceDiagram
    participant OS as Android / WorkManager
    participant W as Attachment Worker
    participant DB as Room upload queue
    participant API as Upload server
    OS->>W: UNMETERED + batteryNotLow: bắt đầu
    W->>DB: Đọc upload session/offset
    W->>API: Upload chunk 1
    API-->>W: ACK chunk 1
    W->>DB: Lưu offset đã xác nhận
    Note over OS,W: Mạng chuyển sang metered
    OS--xW: Dừng/cancel vì constraint không còn đáp ứng
    Note over DB,API: Offset đã commit được giữ
    Note over OS,W: Unmetered xuất hiện lại
    OS->>W: Có thể chạy tiếp
    W->>DB: Đọc offset/etag phiên hiện hành
    W->>API: Upload chunk tiếp theo
```

**Cancellation là bình thường trong công việc nền.** `CoroutineWorker` dùng coroutine nên phải:

- Gọi những API suspend có hỗ trợ hủy khi có thể.
- Không nuốt `CancellationException` rồi đánh dấu lệnh thành “đã xong”.
- Giữ tiến trình xử lý idempotent vì request có thể đã được server nhận.
- Không làm cleanup xóa outbox/chunk chưa ACK trong `finally` chỉ vì Worker dừng.

### Nếu pin xuống thấp giữa chừng?

Một Worker yêu cầu `batteryNotLow` có thể bị dừng khi điều kiện không còn đáp ứng. Một Worker **không** đặt constraint ấy không tự được WorkManager dừng chỉ vì pin thấp theo đúng constraint đó, nhưng Android vẫn có những cơ chế quản lý tài nguyên/tiến trình khác. **Không có cấu hình nào bảo đảm công việc không bị dừng.**

## 16. Kết nối mạng không phải hợp đồng về tốc độ hoặc thành công

`CONNECTED` là một điều kiện scheduler. Trong Worker cần kiểm tra lỗi truyền thực tế:

| Tình huống | Mạng theo WorkManager | API thật | Xử lý |
|---|---|---|---|
| Wi-Fi connected nhưng captive portal | Có thể thỏa `CONNECTED`. | HTTPS thất bại. | Giữ queue, retry/backoff phù hợp. |
| Máy chủ trả `503` | Constraint có thể thỏa. | Server tạm không sẵn sàng. | Retry có hạn, xét `Retry-After`. |
| Token hết hạn | Có mạng. | `401`. | Refresh auth đúng account, không retry vô hạn cùng token. |
| Quota API bị giới hạn | Có mạng. | `429`. | Tôn trọng giới hạn/timing server. |
| Từ unmetered sang metered | Không còn thỏa work UNMETERED. | Worker có thể bị stop. | Giữ trạng thái upload, tiếp tục sau. |
| VPN/tường lửa | Có thể báo mạng. | Domain đích không tới được. | Phân loại transport, không gọi đây là “không có note”. |

Không dùng vòng `while (!connected) delay(1000)` bên trong Worker để đợi mạng vô hạn. Nếu cần mạng, **khai báo constraint** và để WorkManager/hệ điều hành lập lịch; Worker nên làm việc trong thời gian hữu hạn, lưu trạng thái và trả kết quả thích hợp.

## 17. Nếu ràng buộc quá chặt, công việc có thể “kẹt” rất lâu

Xét:

```kotlin
Constraints.Builder()
    .setRequiredNetworkType(NetworkType.UNMETERED)
    .setRequiresCharging(true)
    .setRequiresBatteryNotLow(true)
    .setRequiresStorageNotLow(true)
    .build()
```

Tất cả điều kiện phải đáp ứng. Nếu người dùng dùng mạng di động liên tục và hiếm khi cắm sạc, lệnh có thể ở trạng thái chờ lâu.

### Thứ tự ưu tiên thiết kế

1. **Đúng dữ liệu:** ghi pending local bền vững, không mất do chờ constraints.
2. **Đúng chi phí:** tệp lớn không tự dùng mạng tính cước trái lựa chọn.
3. **Đúng pin:** tác vụ nặng có thể đợi nguồn điện/không thấp.
4. **Đúng kỳ vọng:** UI hiển thị rõ vì sao đang chờ, có hướng thay đổi policy nếu sản phẩm cho phép.
5. **Có đường tiến triển:** người dùng có thể cắm sạc, chuyển mạng hoặc chọn thủ công một chính sách cho phép gửi sớm.

Đừng sửa bằng cách **xóa constraint âm thầm** sau một giờ nếu người dùng đã chọn “Chỉ mạng không tính cước”. Đó là vi phạm kỳ vọng chi phí dữ liệu.

## 18. Retry và backoff: kiểm soát tác vụ tạm lỗi

`Result.retry()` yêu cầu WorkManager thử lại công việc sau một khoảng backoff, nhưng **thời gian thực tế còn phụ thuộc** constraints và scheduler.

Ví dụ:

```kotlin
val work = OneTimeWorkRequestBuilder<NotesSyncWorker>()
    .setConstraints(
        ruleFor(SyncGoal.NOTE_CHANGES).toConstraints()
    )
    .setBackoffCriteria(
        BackoffPolicy.EXPONENTIAL,
        30L,
        TimeUnit.SECONDS
    )
    .build()
```

Nếu mạng mất giữa request, `NotesSyncWorker` trả `Result.retry()` khi repository đánh giá lỗi có thể thử lại an toàn; nếu server trả validation `422`, không retry y nguyên vô hạn.

### Ma trận lỗi để chọn kết quả Worker

| Lỗi | WorkManager result gợi ý | Trạng thái trong Room |
|---|---|---|
| Mất mạng, timeout, `503` tạm thời | `Result.retry()` khi an toàn. | Command vẫn pending, giữ payload/ID. |
| `429` | Retry theo chính sách và `Retry-After`; có thể cần lập lịch đặc thù. | Pending, lưu thời điểm retry nếu cần. |
| `401` | Refresh token theo contract; nếu không được thì tạm dừng. | Giữ pending, thông báo auth. |
| `403` | Không retry mù. | Blocked hoặc chờ quyền mới. |
| `409` fingerprint mismatch | Không retry payload khác với cùng key. | Blocked, cần giải quyết logic. |
| `412` phiên bản đã đổi | Không tự nâng If-Match và retry cùng command. | Conflict, giữ sửa local. |
| `422` dữ liệu sai | Không retry y nguyên. | Blocked, user sửa dữ liệu. |
| Cancellation do stop/constraint | Để hủy lan truyền. | Pending vẫn còn; không ACK giả. |

`Result.failure()` có thể phù hợp khi WorkRequest không hợp lệ và không thể xử lý, nhưng **không tự xóa hàng đợi nghiệp vụ** nếu user chưa giải quyết. Một lỗi auth của account A không được sửa bằng cách dùng token account B cho cùng command.

### Retry-After không đồng nghĩa backoff của WorkManager

`Retry-After` có thể là số giây hoặc HTTP-date. Nếu cần tuân thủ một thời điểm retry cụ thể, thiết kế repository lưu `nextRetryAt` và lập lịch tương ứng; **không giả định** `Result.retry()` sẽ tự đọc header này. Giữ retry budget và tránh vòng lặp không giới hạn.

## 19. Không dùng WorkManager để thay thế idempotency của server

Thay đổi ghi chú nhỏ có thể gặp tình huống:

1. Room lưu command R1, payload P1, `commandId=C1`.
2. Worker gửi R1, server commit.
3. Kết nối đứt trước khi response đến Android.
4. WorkManager retry Worker.
5. Repository gửi lại **C1 + P1 + cùng điều kiện ghi** để server nhận diện duplicate.

Nếu mỗi lần retry tạo command ID mới, server có thể áp dụng lệnh trùng. Nếu Worker lấy body mới nhất từ ghi chú rồi gửi với C1, cùng key có payload khác, server có thể trả `409`.

**Độc lập với constraints:** dù work yêu cầu `CONNECTED`, `UNMETERED` hay `charging`, giao thức write vẫn phải an toàn khi retry. Chính sách mạng quyết định *khi được thử*, không giải quyết *một write đã tới server hay chưa*.

Đối với tệp lớn, máy chủ có thể cần **upload session ID, chunk checksum, offset được xác nhận** và cơ chế tiếp tục; đây là idempotency ở tầng upload, không phải chỉ là lặp một HTTP POST upload cả file 180 MB.

## 20. WorkManager + Room: ghi trước, lập lịch sau, có cơ chế đối soát

Luồng lưu thay đổi:

```text
[Transaction Room]
  UPDATE notes SET body = P2, localRevision = localRevision + 1
  INSERT sync_outbox(commandId = new UUID, payload = frozen P2)
[Commit]
  ↓
enqueue WorkManager với CONNECTED
  ↓
Worker đọc outbox và gửi
  ↓
ACK từ server hợp lệ
  ↓
[Transaction Room]
  cập nhật ACK metadata
  xóa/đánh dấu command đã xác nhận
```

### Khoảng trống giữa commit và enqueue

Hai hệ thống Room và WorkManager **không có chung transaction nguyên tử**. Nếu tiến trình chết sau commit Room nhưng trước enqueue, pending vẫn còn nhưng không có WorkRequest vừa tạo. Cần:

- Truy vấn các command pending khi app khởi động/khôi phục session.
- Enqueue lại theo chính sách thích hợp.
- Khi worker sắp kết thúc, có cơ chế kiểm tra lại hàng đợi hoặc một chiến lược handoff để không bỏ sót edit mới.
- Có thể thêm periodic reconciliation ít thường xuyên như lớp dự phòng, nhưng đừng dùng periodic work làm đường duy nhất gửi edit khẩn.

### Khoảng đua với ExistingWorkPolicy.KEEP

`KEEP` có thể bỏ qua yêu cầu mới nếu unique work cũ vẫn tồn tại/running, **ngay lúc** worker cũ đọc thấy queue rỗng rồi chuẩn bị kết thúc. Edit mới đã ghi vào Room nhưng không có worker khác thức dậy.

Giải pháp cần được kiểm thử: worker drain tới giới hạn hợp lý, recheck queue, reconciliation theo sự kiện; hoặc thiết kế chuỗi WorkRequest/handoff khác với quy tắc rõ. Không tuyên bố `enqueueUniqueWork(KEEP)` tự tạo **exactly once wakeup**.

## 21. Đổi lựa chọn mạng sau khi đã enqueue

Tình huống: user đang chờ upload video qua `UNMETERED` rồi chọn **“Tải bằng dữ liệu di động ngay”**.

Cần quyết định:

1. Thay đổi `SyncPreferences` trong DataStore.
2. Chọn policy `CONNECTED` cho **công việc upload tương ứng**.
3. Cập nhật/lập lịch lại WorkRequest theo API và phiên bản WorkManager dùng trong project.
4. Đảm bảo một Worker cũ có thể đang chạy/dừng; upload session và offset trong Room không bị reset.
5. Giữ payload/chunk ID và owner account nguyên vẹn; không gửi lặp một upload không idempotent bằng cách tạo job mới.

```mermaid
flowchart LR
    A["User: Cho phép dữ liệu di động"] --> B["DataStore: SyncPreferences"]
    B --> C["Repository chọn SyncRule mới"]
    C --> D["Cập nhật/lập lịch work có kiểm soát"]
    D --> E["WorkManager: CONNECTED"]
    E --> F["Worker đọc upload session/offset từ Room"]
    F --> G["API tiếp tục upload"]
```

Nếu phải hủy work đang chờ rồi enqueue work mới, hãy coi cancellation của WorkManager là **điều khiển scheduler** chứ không phải rollback HTTP. Hệ thống cần có cơ chế tránh hai uploader đồng thời (lease/unique work/server upload session).

**Không thay đổi constraint bằng cách sửa một object `Constraints` đã được enqueue trong RAM**: việc cấu hình mới phải đi qua API WorkManager hỗ trợ quản lý yêu cầu đã lưu.

## 22. Tách WorkRequest theo ưu tiên để tránh ưu tiên bị đảo

Giả sử người dùng đang tải video 180 MB, và trong lúc đó vừa sửa một ghi chú quan trọng 8 KB. Nếu cả hai bị gộp trong một chain tuần tự buộc upload lớn chạy trước, ghi chú nhỏ có thể chờ hàng giờ.

Một thiết kế tách:

| Queue | Loại việc | Chính sách | Ưu tiên UX |
|---|---|---|---|
| `note_sync` | POST/PATCH/DELETE ghi chú, outbox nhỏ. | `CONNECTED`. | Cao trong phạm vi đồng bộ bền vững. |
| `attachment_upload` | Upload ảnh/video, nhiều chunk. | `UNMETERED`, batteryNotLow. | Có thể chờ. |
| `backup_full` | Sao lưu toàn phần. | `UNMETERED`, charging. | Thấp và trì hoãn được. |
| `periodic_pull` | Kiểm tra dữ liệu mới. | `CONNECTED`, batteryNotLow. | Trung bình, best effort. |

“Ưu tiên UX” **không phải** cờ priority tuyệt đối mà WorkManager sẽ chạy theo đúng thứ tự. Đó là cách **thiết kế hàng đợi và constraints riêng**, để công việc nặng không là điều kiện tiên quyết bắt buộc cho công việc nhỏ.

Nếu có phụ thuộc dữ liệu thực sự (ví dụ chỉ upload attachment khi note cha đã được tạo trên server), cần biểu diễn dependency rõ và vẫn bảo vệ idempotency. Không cố đồng bộ song song một attachment còn chưa có server ID của note cha.

## 23. Chế độ tiết kiệm pin, Doze và kỳ vọng thời gian

Android có nhiều cơ chế quản lý tài nguyên như Doze, App Standby và các giới hạn nền khác. Vì vậy:

- Không hứa **“cứ có Wi-Fi là upload chạy trong 5 giây”**.
- Không hứa `PeriodicWorkRequest` chạy **chính xác** mỗi 6 giờ.
- Không hứa `requiresCharging` nghĩa là worker chỉ dùng điện từ sạc và **không** tiêu thụ pin.
- Không dùng `setRequiresDeviceIdle(true)` như một nút “ưu tiên pin” cho mọi đồng bộ; nó có thể làm việc trì hoãn rất lâu.
- Khi cần đảm bảo user biết công việc đang diễn ra lâu, thiết kế UI/notification phù hợp và cân nhắc cơ chế xử lý dài hạn theo hướng dẫn Android.

**Cần đo trên thiết bị thật** với trạng thái màn hình tắt, pin thấp, chế độ tiết kiệm pin, roaming và các loại kết nối khác nhau. Emulator/test driver hữu ích cho logic, nhưng không thay thế đầy đủ hành vi scheduler và OEM ngoài thực tế.

## 24. Tác vụ dài, foreground và expedited work: dùng đúng kỳ vọng

`WorkManager` hỗ trợ các lựa chọn bổ sung tùy phiên bản thư viện/hệ điều hành:

- **Long-running Worker / foreground execution:** phù hợp khi công việc cần chạy đủ lâu và hiển thị tiến độ phù hợp; có các yêu cầu về notification, foreground service và chính sách Android.
- **Expedited work:** dành cho công việc ngắn, quan trọng với người dùng, được hệ điều hành cấp quota và có chính sách fallback. Không bảo đảm mọi work đều expedited hoặc hoàn tất tức thì.
- **Ordinary WorkRequest:** phù hợp phần lớn đồng bộ bền vững với ràng buộc mạng/pin.

Các cơ chế này **không thay thế** quyết định `CONNECTED` hay `UNMETERED`, và không làm một upload không idempotent trở nên an toàn. Nếu tác vụ upload rất lớn cần chạy xuyên thời gian dài, phải xem xét giới hạn platform hiện hành và thiết kế resume/chunking, foreground execution hoặc giải pháp upload được platform hỗ trợ.

**Bài này chọn ordinary WorkRequest** để tập trung vào điều kiện mạng/pin. Đừng đặt `expedited` chỉ để “vượt” chính sách người dùng chọn mạng không tính cước.

## 25. Đăng xuất, đổi tài khoản và dữ liệu WorkManager còn chờ

Giả sử account A có công việc sao lưu chưa chạy vì `UNMETERED + charging`. Người dùng chuyển sang B.

Nếu worker của A chạy sau đó nhưng lấy token B và gửi dữ liệu A lên server B, đó là lỗi nghiêm trọng.

Cần:

- Gắn WorkRequest với **owner account ID** đủ để tìm queue tương ứng.
- Worker xác thực lại session/credential trước khi gửi và trước khi ghi ACK.
- Không lưu Bearer token trong `inputData` hoặc tên/tag WorkRequest.
- Khi logout, theo policy có thể hủy unique work/tags của A, hoặc giữ pending ở nơi an toàn cho lúc A đăng nhập lại.
- Xem xét dữ liệu còn chưa đồng bộ trước khi xóa local queue, tránh mất ghi chú một cách âm thầm.
- Ngay cả khi đã hủy work của A, **request đang bay có thể đã đến server**; idempotency và session guard vẫn cần.

### Ràng buộc mạng và account là hai loại điều kiện khác nhau

`Constraints` biết về mạng/sạc/pin, **không tự biết** tài khoản A còn được phép truy cập dữ liệu hay không. Kiểm tra identity là trách nhiệm của auth/repository, không thể chỉ dùng `NetworkType.CONNECTED`.

## 26. StateFlow/UI: hiển thị trạng thái chờ theo mục tiêu

Người dùng nên thấy rõ vì sao nội dung chưa sync, nhưng không tự nhận biết chính xác mọi điều kiện của scheduler nếu ứng dụng chưa đo được chúng.

Gợi ý mô hình:

```kotlin
sealed interface SyncUiStatus {
    data object Synced : SyncUiStatus

    data class Pending(
        val count: Int,
        val policyDescription: String
    ) : SyncUiStatus

    data class Running(
        val pendingCount: Int
    ) : SyncUiStatus

    data class Blocked(
        val reason: String
    ) : SyncUiStatus

    data class Error(
        val message: String
    ) : SyncUiStatus
}
```

Ví dụ thông điệp:

| Trạng thái thực tế | UI trung thực |
|---|---|
| Note đã ghi Room, HTTP chưa ACK | “Đã lưu trên thiết bị · Chờ đồng bộ”. |
| Attachment theo `UNMETERED` và chưa có môi trường phù hợp | “Tệp lớn sẽ tải khi có mạng không tính cước”. |
| Sao lưu yêu cầu sạc | “Sao lưu khi thiết bị đang sạc và mạng phù hợp”. |
| Worker đang tải một chunk | “Đang tải lên 35%” nếu server/upload session có tiến độ đáng tin. |
| Server trả 412 conflict | “Cần xử lý xung đột. Nội dung trên thiết bị vẫn được giữ”. |
| Token hết hạn | “Cần đăng nhập lại để đồng bộ”. |
| Outbox rỗng và mọi command đã ACK | “Đã đồng bộ”. |

**Không hiển thị “Đang chờ Wi-Fi”** nếu ứng dụng chỉ cấu hình `UNMETERED` mà không thực sự đòi Wi-Fi. Dùng cụm “mạng không tính cước” hoặc ngôn ngữ tương đương theo cách giải thích của sản phẩm.

### WorkInfo là trạng thái scheduler, không phải chân lý nghiệp vụ

`WorkInfo.State.SUCCEEDED` nghĩa là Worker trả success; nó **không tự chứng minh** mọi command trong Room đã được server ACK. Ngược lại, work `ENQUEUED` không có nghĩa dữ liệu chưa được lưu local. UI có thể kết hợp:

- Trạng thái hàng đợi/ACK lấy từ **Room Flow**.
- `WorkInfo` để biết job đang chạy/chờ/thất bại ở tầng scheduler.
- Auth/permission/conflict để biết có chặn nghiệp vụ không.

Compose nhận dữ liệu từ ViewModel/StateFlow; không tự gọi `WorkManager.get...` trong body composable mỗi recomposition.

## 27. Thiết kế test: tách kiểm thử chính sách và kiểm thử scheduler

Có hai câu hỏi độc lập:

1. **Hàm chọn policy có đúng không?** Ví dụ tệp lớn phải yêu cầu UNMETERED và batteryNotLow.
2. **WorkManager chạy/hoãn đúng theo constraints không?** Điều này cần test infrastructure và kiểm tra trên thiết bị.

Test loại 1 nhanh, thuần Kotlin, ổn định. Test loại 2 cần `work-testing`, fake Worker/repository và điều khiển điều kiện chạy; không phụ thuộc mạng di động thật cho mọi test CI.

### Unit test hàm chọn chính sách

```kotlin
import androidx.work.NetworkType
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class SyncRuleTest {

    @Test
    fun smallNoteChangesNeedConnectedOnly() {
        val rule = ruleFor(SyncGoal.NOTE_CHANGES)

        assertEquals(NetworkType.CONNECTED, rule.networkType)
        assertFalse(rule.charging)
        assertFalse(rule.batteryNotLow)
    }

    @Test
    fun largeAttachmentPrefersUnmeteredAndHealthyBattery() {
        val rule = ruleFor(SyncGoal.LARGE_ATTACHMENTS)

        assertEquals(NetworkType.UNMETERED, rule.networkType)
        assertTrue(rule.batteryNotLow)
        assertTrue(rule.storageNotLow)
    }

    @Test
    fun backupCanWaitForCharging() {
        val rule = ruleFor(SyncGoal.OVERNIGHT_BACKUP)

        assertEquals(NetworkType.UNMETERED, rule.networkType)
        assertTrue(rule.charging)
    }

    @Test
    fun allowMobileDataDoesNotChangeNotePolicy() {
        val custom = SyncPreferences(
            largeUploadsUnmeteredOnly = false
        )

        val upload = ruleFor(SyncGoal.LARGE_ATTACHMENTS, custom)
        val note = ruleFor(SyncGoal.NOTE_CHANGES, custom)

        assertEquals(NetworkType.CONNECTED, upload.networkType)
        assertEquals(NetworkType.CONNECTED, note.networkType)
        assertTrue(upload.batteryNotLow)
    }
}
```

Đây là test **quyết định policy**, không chứng minh Wi-Fi/cắm sạc trên emulator được platform phân loại đúng.

## 28. Kiểm thử Worker/constraints bằng công cụ thử WorkManager

Trong môi trường Android test, thư viện `androidx.work:work-testing` cung cấp những công cụ như `WorkManagerTestInitHelper` và `TestDriver`, cho phép điều khiển điều kiện lập lịch.

Quy trình khái niệm:

1. Khởi tạo một `WorkManager` **test** với cấu hình được quản lý cho testcase.
2. Seed Room với một lệnh pending, dùng fake repository/API để không gửi mạng thật.
3. Enqueue một `OneTimeWorkRequest` có `UNMETERED` và `batteryNotLow`.
4. Trước khi mô phỏng constraints thỏa, khẳng định Worker chưa ACK lệnh.
5. Dùng test driver đánh dấu điều kiện thỏa, điều khiển executor/scheduler phù hợp.
6. Đợi test work chạy và kiểm tra queue/ACK/status.
7. Reset tài nguyên của testcase trước test khác.

Minh họa ý tưởng API:

```kotlin
// Fragment kiểm thử; cần khởi tạo WorkManagerTestInitHelper,
// test Configuration và WorkManager trước khi dùng.
val driver = WorkManagerTestInitHelper.getTestDriver(context)
    ?: error("TestDriver chưa được thiết lập")

// Sau khi đã enqueue work và chuẩn bị fake repository:
driver.setAllConstraintsMet(workRequest.id)

// Tiếp tục điều khiển test scheduler/đợi completion,
// rồi assert trạng thái Room và số HTTP attempts của fake.
```

**Điểm phân biệt:** `setAllConstraintsMet` là thao tác của **test harness**, không phải cách ứng dụng production ép Android bỏ qua constraints. Nó cũng không chứng minh mọi tình huống Doze, tiết kiệm pin và lựa chọn OEM.

Nếu kiểm thử periodic work, cần công cụ điều khiển chu kỳ và môi trường riêng; đừng đợi 6 giờ thật trong unit test.

### Kiểm thử integration cần thêm

- Room thật (in-memory cho transaction) và fake API để xác minh pending không mất khi Worker bị dừng.
- Một test với DB **file-backed** để xác nhận lệnh tồn tại khi tạo lại process/work owner.
- Test phân vùng account và token hết hạn.
- Test chuyển mạng unmetered → metered trong lúc upload, kiểm tra offset vẫn còn.
- Test battery low/charging trên thiết bị hoặc emulator có khả năng giả lập phù hợp.
- Test khi có nhiều lần enqueue cùng unique work, đặc biệt “KEEP race”.

## 29. Ma trận test thủ công theo mạng và pin

| Ca | Trạng thái thiết bị | Work | Kỳ vọng chính |
|---|---|---|---|
| 1 | Mạng di động metered, không sạc | Note nhỏ `CONNECTED` | Đủ điều kiện mạng; vẫn phải chờ scheduler và server OK. |
| 2 | Không mạng, pin đủ | Note nhỏ `CONNECTED` | Không gửi HTTP; Room pending còn. |
| 3 | Wi-Fi được hệ thống đánh dấu metered | Attachment `UNMETERED` | Không đủ điều kiện unmetered dù tên mạng là Wi-Fi. |
| 4 | Mạng unmetered, pin thấp | Attachment + batteryNotLow | Chờ đến khi hệ thống không coi pin là thấp. |
| 5 | Mạng unmetered, đang sạc | Overnight backup | Có thể chạy khi scheduler cho phép. |
| 6 | Mạng unmetered, không sạc | Overnight backup | Chờ sạc. |
| 7 | Roaming | Work `NOT_ROAMING` | Không đáp ứng điều kiện non-roaming. |
| 8 | Có mạng nhưng server 503 | Note nhỏ `CONNECTED` | Giữ pending, retry/backoff; không báo Synced. |
| 9 | Ngắt mạng giữa PATCH | Note nhỏ | Không ACK nếu không có xác nhận; retry cùng idempotency key. |
| 10 | Mất unmetered giữa upload chunk | Media upload | Worker có thể bị stop; offset/ACK chunk còn. |
| 11 | App bị kill sau Room commit trước enqueue | Note nhỏ | Reconciliation lên lịch lại. |
| 12 | User chuyển account A → B | Work A đang chờ | Không gửi dữ liệu A bằng token B; xử lý queue theo policy. |
| 13 | User cho phép dữ liệu di động | Upload cũ chờ UNMETERED | Policy mới có đường cập nhật work; không nhân đôi upload. |
| 14 | Thiết bị tắt màn hình/Doze | Periodic pull | Không kỳ vọng đúng giờ, vẫn bảo toàn dữ liệu. |

**Đừng đánh giá chỉ bằng trạng thái work:** kiểm tra **nội dung Room/outbox và kết quả server giả lập** để biết ứng dụng có giữ đúng lệnh khi bị trì hoãn hoặc hủy không.

## 30. Những lỗi phổ biến

| Lỗi quan sát được | Nguyên nhân | Cách sửa |
|---|---|---|
| Một ghi chú 8 KB đợi đến lúc cắm sạc | Gộp mọi sync vào work `requiresCharging`. | Tách note sync `CONNECTED` khỏi backup nặng. |
| Video 180 MB dùng hết gói di động | Dùng `CONNECTED` cho mọi upload mặc định. | Theo lựa chọn người dùng, dùng `UNMETERED` cho tải lớn. |
| Có Wi-Fi nhưng UNMETERED vẫn chưa chạy | Wi-Fi có thể metered hoặc scheduler chưa cấp slot. | Kiểm tra trạng thái mạng/hệ điều hành, đừng đồng nhất Wi-Fi với unmetered. |
| NOT_ROAMING vẫn tốn dữ liệu | Không roaming không có nghĩa unmetered. | Chọn theo mục tiêu chi phí thực. |
| Pin vừa yếu thì upload đang chạy bị dừng | Constraint `batteryNotLow` thay đổi. | Upload theo chunk/offset, giữ trạng thái idempotent. |
| App có mạng nhưng server không nhận | Captive portal, DNS, token, server down. | Phân loại network/HTTP error, retry hợp lý. |
| Work báo SUCCEEDED nhưng còn lệnh pending | Dựa vào job state để báo đã sync. | Dựa vào Room ACK/outbox mới báo Synced. |
| Worker bị stop rồi mất command | Payload chỉ lưu trong Worker input/RAM. | Ghi durable outbox Room trước enqueue. |
| Retry tạo thao tác trùng | Không có idempotency key hoặc tạo key mới mỗi attempt. | Snapshot/key bất biến, server dedup. |
| Chờ pin đủ mãi không chạy việc khẩn | Constraint quá chặt. | Phân loại mục tiêu và UX rõ; không thêm batteryNotLow cho mọi việc. |
| Periodic yêu cầu mỗi 5 phút | Hiểu sai min interval/semantics periodic. | Thiết kế theo chu kỳ >= 15 phút, không hứa đúng giờ. |
| Bật “dữ liệu di động” nhưng work vẫn chờ unmetered | Work cũ giữ constraints cũ. | Cập nhật/lập lịch lại WorkRequest an toàn. |
| Worker A chạy bằng token B | Không phân vùng queue theo account. | Account-scoped work/auth và kiểm tra trước gửi/ACK. |
| Một note mới bị bỏ quên dù enqueue KEEP | Worker cũ đang thoát và request mới bị bỏ qua. | Handoff/reconciliation, test cạnh tranh. |
| APP foreground bị giật khi đồng bộ | Chạy I/O blocking trên main hoặc trong Composable. | Repository + CoroutineWorker/suspend/Room, UI chỉ đọc Flow. |
| UI hiện “Chờ Wi-Fi” sai sự thật | App đặt UNMETERED nhưng suy ra transport Wi-Fi. | Dùng ngôn ngữ “mạng không tính cước”. |

## 31. Bài tập thực hành

### Bài 1 — Chọn chính sách theo mục tiêu

Một ứng dụng có: (A) POST ghi chú 6 KB, (B) upload video 250 MB, (C) tổng hợp index local 20 phút và (D) backup toàn bộ 1 GB khi cắm sạc. Chọn `NetworkType` và điều kiện pin/nguồn phù hợp cho từng loại, giải thích đánh đổi.

### Bài 2 — CONNECTED và UNMETERED

Máy đang kết nối Wi-Fi chia sẻ từ hotspot điện thoại và hệ thống đánh dấu mạng này metered. Work với `CONNECTED` có thể đủ điều kiện không? Work `UNMETERED` thì sao? Vì sao “Wi-Fi only” không hoàn toàn đồng nghĩa UNMETERED?

### Bài 3 — NOT_ROAMING

Người dùng chọn “Không gửi khi roaming” nhưng cho phép dữ liệu di động trong nước. Bạn chọn `NOT_ROAMING` hay `UNMETERED`? Nếu thêm yêu cầu “chỉ mạng không tính cước”, logic chính sách cần thay đổi như thế nào?

### Bài 4 — BatteryNotLow và Charging

Một worker upload chỉ chạy khi `batteryNotLow=true`; một worker backup chỉ chạy khi `charging=true`. Thiết bị đang cắm sạc nhưng pin bị hệ thống đánh giá thấp. Hai yêu cầu có cùng kết quả đủ điều kiện không? Nếu kết hợp cả hai điều kiện thì sao?

### Bài 5 — Periodic và OneTime

Ứng dụng muốn tự kiểm tra server mỗi 8 giờ và cũng muốn gửi note mới ngay sau khi người dùng bấm Lưu. Bạn nên lập lịch những WorkRequest nào? Vì sao không chỉ dùng periodic 8 giờ?

### Bài 6 — Thay đổi preferences

Upload 180 MB đang chờ `UNMETERED`. User chuyển sang “Cho phép dữ liệu di động”. Nếu chỉ sửa DataStore preference mà không thay WorkRequest, chuyện gì xảy ra? Đề xuất quy trình cập nhật mà không tạo upload trùng.

### Bài 7 — Thay đổi constraints giữa chừng

Worker đã tải 40 MB trong tổng 180 MB trên unmetered, sau đó mạng thành metered. Hãy nêu vai trò của WorkManager, của Room upload session, của server chunk ACK và những điều không nên thực hiện trong `finally`.

### Bài 8 — Không có mạng trong lúc POST

R1 PATCH note thành công ở server nhưng Android timeout. WorkManager retry khi `CONNECTED` trở lại. Payload/command ID/If-Match nào phải được gửi lại? Tại sao WorkManager một mình không bảo đảm chống thao tác trùng?

### Bài 9 — Test chính sách

Viết bốn test cho `ruleFor`: note nhỏ, media lớn, backup qua đêm và tùy chọn cho phép dữ liệu di động. Các assertion nên kiểm tra thuộc tính nào?

### Bài 10 — Trạng thái UI

Người dùng lưu note offline, đồng thời có video đang chờ unmetered. Hãy viết hai thông điệp UI tách biệt cho note và video. Khi Worker video `SUCCEEDED` nhưng note vẫn pending, app có được báo “Tất cả đã đồng bộ” không?

### Bài 11 — Đăng xuất

Account A có WorkRequest chưa chạy vì chờ charging. Người dùng chuyển sang account B. Worker cần kiểm tra điều gì trước khi gửi và ghi ACK? Vì sao `Constraints` không giải quyết được chuyện này?

### Bài 12 — Không bỏ sót outbox

Lệnh R2 được commit vào Room ngay khi unique work cũ đọc xong queue và chuẩn bị kết thúc. `enqueueUniqueWork(... KEEP ...)` có thể bị bỏ qua. Hãy nêu hai cách bảo đảm R2 còn đường được xử lý mà không tự xóa R2.

## 32. Tự đối chiếu và lời giải gợi ý

**Bài 1.** A: `CONNECTED`, không buộc sạc; B: `UNMETERED` + `batteryNotLow`, có thể `storageNotLow`; C: `NOT_REQUIRED` + batteryNotLow/charging tùy mức tốn CPU; D: `UNMETERED` + `charging` và kiểm tra dung lượng. Đây là policy khởi đầu, không phải ngưỡng bắt buộc.

**Bài 2.** `CONNECTED` có thể đủ điều kiện nếu hệ thống thấy kết nối; `UNMETERED` không đủ khi network được phân loại metered. Wi-Fi là kiểu transport, còn metered/unmetered là phân loại chi phí.

**Bài 3.** Dùng `NOT_ROAMING` nếu mục tiêu chỉ tránh roaming. Nếu phải tránh mạng tính cước, chọn `UNMETERED` và xác định thêm chính sách roaming khi sản phẩm yêu cầu, không coi hai loại là đồng nghĩa.

**Bài 4.** Không đồng nhất: charging có thể đúng trong lúc batteryNotLow chưa đúng. Nếu đặt cả hai, scheduler chờ **cả hai** thỏa.

**Bài 5.** Periodic 8 giờ để kiểm tra server định kỳ; one-time `CONNECTED` sau local Room commit để gửi note đang pending. Periodic không có SLA chính xác và không nên là đường duy nhất cho thay đổi cần gửi sớm.

**Bài 6.** Work cũ giữ constraints đã enqueue. Cần đưa preference mới vào chính sách, cập nhật/thay request theo WorkManager API phù hợp, kiểm tra worker/lease/upload session cũ, tiếp tục cùng upload ID/offset tránh nhân đôi.

**Bài 7.** WorkManager có thể dừng worker khi UNMETERED mất; Room giữ upload session/offset đã ACK; server cung cấp chunk/status. Không xóa pending/đánh dấu hoàn tất hoặc reset offset theo giả định trong finally khi coroutine bị cancel.

**Bài 8.** Retry với **cùng R1**, command ID, payload, điều kiện ghi đã đóng băng. WorkManager chỉ lập lịch thử lại; server cần idempotency/dedup hoặc giao thức truy vấn trạng thái lệnh.

**Bài 9.** Note = CONNECTED/chưa buộc sạc; media = UNMETERED + batteryNotLow; backup = charging + UNMETERED; khi chọn mobile data, media chuyển CONNECTED nhưng không tự bỏ các điều kiện khác nếu chính sách giữ chúng.

**Bài 10.** Note: “Đã lưu trên thiết bị · Chờ đồng bộ khi có mạng”; video: “Chờ mạng không tính cước để tải tệp”. Nếu còn note pending, không thể báo “Tất cả đã đồng bộ” chỉ vì worker video trả success.

**Bài 11.** Worker kiểm tra account owner, session generation/credential và quyền với server trước gửi cũng như trước Room ACK. Constraints chỉ quan tâm điều kiện thiết bị, không biết auth/owner.

**Bài 12.** Outbox Room vẫn lưu R2. Có thể dùng reconciliation lúc app/session khởi động hoặc theo sự kiện, worker drain và kiểm tra lại queue khi sắp kết thúc; hoặc handoff/chuỗi work với policy được kiểm thử. `KEEP` không thay được thiết kế tiến triển.

## 33. Checklist triển khai

- [ ] Phân loại mục tiêu đồng bộ: ghi chú nhỏ, media lớn, backup, pull định kỳ, local maintenance.
- [ ] Chọn `CONNECTED` khi cần network và độ trễ quan trọng hơn phí truyền lượng dữ liệu nhỏ.
- [ ] Chọn `UNMETERED` khi mục tiêu là tránh mạng tính cước, không giả định đó là Wi-Fi.
- [ ] Dùng `NOT_ROAMING` chỉ khi chính sách thực sự nói về roaming.
- [ ] Không dùng `METERED`/`TEMPORARILY_UNMETERED` chỉ vì nghe tên gần giống Wi-Fi.
- [ ] `batteryNotLow` và `charging` được chọn theo tiêu thụ năng lượng và kỳ vọng người dùng.
- [ ] Chỉ chọn `requiresDeviceIdle` khi chấp nhận trì hoãn sâu và hỗ trợ phù hợp.
- [ ] Media lớn cân nhắc `storageNotLow` và vẫn kiểm tra dung lượng/URI thực tế.
- [ ] Phân tách WorkRequest cho note nhỏ và media/backup lớn nếu constraints khác nhau.
- [ ] Có một hàm policy/test độc lập cho `SyncRule → Constraints`.
- [ ] Room commit note/outbox trước enqueue, giữ ID/payload bất biến khi retry.
- [ ] WorkManager input chỉ lưu thông tin định tuyến nhỏ, không lưu body/token bí mật.
- [ ] Worker hợp tác với cancellation và không xóa pending khi bị stop.
- [ ] Có retry/backoff theo loại lỗi, không retry 409/412/422 mù.
- [ ] Có đường reconciliation/handoff để tránh bỏ sót edit trong KEEP race.
- [ ] Periodic work chỉ dùng cho việc lặp có thể hoãn, không hứa đúng giờ.
- [ ] Thay đổi preference mạng/sạc có đường cập nhật WorkRequest đã enqueue.
- [ ] Công việc dài có cơ chế chunk/resume và thời lượng/foreground phù hợp nền tảng.
- [ ] Work của mỗi account được gắn owner; không gửi A bằng token B.
- [ ] UI phân biệt saved local, waiting for policy, running, conflict và synced.
- [ ] Kiểm thử policy bằng unit test, scheduler bằng work-testing, hành vi thật trên thiết bị.
- [ ] Đo tỷ lệ công việc chờ lâu, độ trễ ACK, bytes trên mạng metered, tác động pin và số retry.
- [ ] Không log token, nội dung ghi chú, hoặc URI/tệp cá nhân trong bản phát hành.

## 34. Tổng kết

**Chọn điều kiện mạng và pin theo mục tiêu đồng bộ** nghĩa là cân bằng ba yếu tố: **độ khẩn cấp**, **chi phí truyền dữ liệu** và **năng lượng thiết bị**. Thay đổi ghi chú 8 KB thường dùng `CONNECTED`; tệp 180 MB có thể yêu cầu `UNMETERED + batteryNotLow`; sao lưu toàn phần qua đêm có thể đợi `UNMETERED + charging`. `NOT_ROAMING`, `NOT_REQUIRED` và các điều kiện lưu trữ/idle được dùng khi mục tiêu thật sự cần chúng, không vì thói quen.

Với Android Kotlin/Jetpack Compose, hãy lưu dữ liệu và lệnh đồng bộ bền vững trong **Room**, dùng **WorkManager** để thử thực hiện khi điều kiện phù hợp, để **Repository** xử lý idempotency/ACK và để **ViewModel/StateFlow** trình bày trạng thái trung thực. Constraints chỉ nói **khi nào có thể chạy**; chính hàng đợi, giao thức server và khả năng khôi phục mới quyết định **đồng bộ có mất dữ liệu hay không**.

