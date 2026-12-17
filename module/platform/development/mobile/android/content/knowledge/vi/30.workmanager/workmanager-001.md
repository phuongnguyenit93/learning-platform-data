# Chọn WorkManager cho công việc cần được lập lịch bền vững

> **Chương:** WorkManager  
> **Module:** ANDROID_APPLICATION_DEVELOPMENT — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose; quản lý màn hình bằng ViewModel và luồng dữ liệu, lưu trữ qua Room, đồng bộ dữ liệu khi mất mạng, xử lý nền với WorkManager, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play.

Ứng dụng sổ tay cho phép người dùng viết ghi chú khi không có Internet. Mỗi lần nhấn **Lưu**, nội dung được ghi vào Room ngay, còn việc gửi lên server có thể phải đợi đến lúc thiết bị kết nối mạng. Người dùng có thể rời màn hình, đóng ứng dụng hoặc hệ thống có thể kết thúc tiến trình để tiết kiệm tài nguyên. Trong những trường hợp đó, một coroutine chỉ sống trong `viewModelScope` **không bảo đảm** công việc gửi dữ liệu còn được thực hiện về sau.

Đó là loại bài toán mà **Android WorkManager** được thiết kế để giải quyết: lập lịch công việc **có thể trì hoãn**, cần chạy **đáng tin cậy theo điều kiện hệ thống**, và có thể tiếp tục được lên lịch ngay cả khi tiến trình ứng dụng đã kết thúc. Tuy nhiên, WorkManager **không phải đồng hồ báo thức đúng từng giây**, **không phải giải pháp cho mọi request HTTP**, và **không tự bảo đảm một tác vụ phía server chỉ xảy ra đúng một lần**.

Bài này hướng dẫn **chọn đúng công cụ trước khi viết Worker**, sau đó triển khai một luồng đồng bộ ghi chú với `CoroutineWorker`, `Constraints`, unique work, retry/backoff, Room outbox, UI trạng thái và kiểm thử.

> **Giới hạn ví dụ:** Các endpoint, lớp `NotesSyncRepository` và thao tác đồng bộ là mô hình minh họa của một ứng dụng ghi chú. Đoạn Worker có tiêm dependency qua Hilt là khung tích hợp, cần cấu hình Hilt/WorkManager, Room và network layer tương ứng. Các ngưỡng thời gian và chính sách retry nêu trong bài là lựa chọn minh họa khi không ghi rõ là giới hạn API. Không dùng những giả định này thay cho hợp đồng backend thực tế.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **công việc tức thời theo vòng đời màn hình**, **công việc trì hoãn cần bảo đảm được lên lịch**, **công việc đúng giờ** và **công việc dài cần hiển thị cho người dùng**.
2. Chọn WorkManager cho những tác vụ Android phù hợp như đồng bộ Room outbox, upload ghi chú chưa gửi, dọn dữ liệu định kỳ và xử lý hậu kỳ có thể trì hoãn.
3. Giải thích vì sao WorkManager không bảo đảm **giờ chạy chính xác**, **thực thi ngay lập tức** hay **exactly-once** trên backend.
4. Tạo `OneTimeWorkRequest`, đặt `Constraints`, `BackoffPolicy` và yêu cầu unique work hợp lý.
5. Viết `CoroutineWorker.doWork()` trả `Result.success()`, `Result.retry()` hoặc `Result.failure()` theo ngữ nghĩa cụ thể.
6. Phân biệt `OneTimeWorkRequest` với `PeriodicWorkRequest` và biết thời gian lặp tối thiểu của periodic work.
7. Giữ dữ liệu nghiệp vụ trong Room/outbox, không đặt cả payload lớn vào `Data` của WorkManager.
8. Quan sát `WorkInfo` mà không nhầm trạng thái Worker với trạng thái đã đồng bộ của từng ghi chú.
9. Thiết kế retry an toàn với idempotency key khi mất mạng hoặc ứng dụng bị dừng giữa request và phản hồi.
10. Kiểm thử constraints, retry, việc tiếp tục khi app mở lại và hành vi Compose khi đồng bộ chậm.

## 1. Đặt câu hỏi về yêu cầu trước khi chọn công cụ

Không nên chọn WorkManager chỉ vì một hàm có chữ “background”. Hãy xác định **điều gì bắt buộc phải xảy ra** và **điều gì được phép trì hoãn**.

| Câu hỏi | Nếu câu trả lời là “Có” | Ý nghĩa khi chọn công cụ |
| --- | --- | --- |
| Công việc gắn với một màn hình và không còn cần khi rời màn? | Ví dụ tải gợi ý tìm kiếm lúc người dùng gõ. | Thường dùng coroutine trong ViewModel/lifecycle, **không cần WorkManager**. |
| Công việc cần được lên lịch bền vững dù app bị hệ thống kết thúc? | Ví dụ gửi dữ liệu local còn pending lên server. | **WorkManager rất phù hợp** nếu công việc có thể trì hoãn. |
| Công việc có thể đợi đến khi có mạng/sạc/pin đủ? | Ví dụ đồng bộ ghi chú khi có kết nối. | WorkManager hỗ trợ `Constraints`. |
| Công việc bắt buộc xảy ra vào thời điểm chính xác? | Ví dụ báo thức đúng 06:00 theo yêu cầu thiết bị. | Cân nhắc `AlarmManager` và chính sách exact alarm, **không dùng periodic WorkManager để đảm bảo đúng giờ**. |
| Công việc phải bắt đầu ngay và người dùng đang theo dõi liên tục? | Ví dụ một phiên điều hướng/vị trí thời gian thực hoặc tác vụ dài có thông báo theo luật nền. | Cân nhắc foreground service hoặc API chuyên biệt phù hợp; WorkManager không thay mọi loại foreground service. |
| Công việc chỉ là vài dòng thao tác CPU/dữ liệu và xong trước khi đóng màn? | Ví dụ kiểm tra input hoặc cập nhật UI state. | Dùng coroutine/logic ứng dụng trực tiếp, đừng enqueue Worker không cần thiết. |
| Công việc cần gửi/nhận dữ liệu rất lớn qua hạ tầng do hệ điều hành quản lý? | Ví dụ tải tệp người dùng yêu cầu. | Đánh giá `DownloadManager`, hệ thống truyền dữ liệu do người dùng khởi tạo và yêu cầu foreground phù hợp, không mặc định WorkManager luôn tối ưu. |

### Ba quyết định nhanh

1. **Phải làm ngay khi người dùng đang ở màn?** Nếu cần kết quả tức thì để vẽ UI, ưu tiên coroutine/repository và vòng đời màn hình.
2. **Có thể trì hoãn nhưng cần tiếp tục được lên lịch dù tiến trình chết?** Ưu tiên WorkManager, đặc biệt khi có constraints và retry.
3. **Phải đúng giờ hoặc có giao tiếp thời gian thực liên tục?** WorkManager **không** phải công cụ được bảo đảm cho yêu cầu này; chọn API Android tương ứng.

### Những hiểu lầm cần tránh

- **“Worker luôn chạy ngay khi tôi enqueue.”** Sai: hệ thống còn xét constraint, Doze, quota, giới hạn pin, scheduler và chính sách nền.
- **“Worker chạy đúng lúc người dùng muốn.”** Sai: thời gian bắt đầu của công việc trì hoãn không được bảo đảm chính xác.
- **“WorkManager sẽ luôn chạy ngay cả khi app bị force-stop.”** Không nên hứa như vậy: khi người dùng force-stop ứng dụng, Android hạn chế chạy nền; ứng dụng thường cần được mở lại để lập lịch phục hồi có hiệu lực. Gỡ ứng dụng cũng xóa dữ liệu/lịch của app.
- **“WorkManager bảo đảm HTTP POST chỉ tạo một ghi chú.”** Sai: job có thể thử lại; backend cần idempotency và logic đối soát.
- **“Đang có Internet thì request chắc chắn thành công.”** Sai: server có thể lỗi hoặc token hết hạn.

## 2. WorkManager thực sự bảo đảm điều gì?

WorkManager là thư viện Android Jetpack cho **persistent, deferrable work** — công việc cần được quản lý bền vững và được hệ thống xếp lịch. Khi app tạo `WorkRequest` hợp lệ và WorkManager lưu được yêu cầu, thư viện có thể phục hồi lịch chạy sau khi tiến trình bị dừng và trên các tình huống hệ thống hỗ trợ như khởi động lại thiết bị.

Điều này khác với:

```kotlin
// Coroutine thuộc vòng đời ViewModel:
viewModelScope.launch {
    repository.sendPendingNotesNow()
}
```

Nếu ViewModel bị hủy, coroutine trên bị hủy. Nếu process bị kill, toàn bộ bộ nhớ/coroutine mất. Đây là hành vi **đúng** cho nhiều thao tác UI, nhưng không phù hợp làm **cơ chế duy nhất** để bảo đảm một ghi chú đã lưu offline sẽ được gửi sau khi có mạng.

### WorkManager không bảo đảm những điều sau

| Không được bảo đảm | Hệ quả thực tế |
| --- | --- |
| Bắt đầu ngay tại thời điểm `enqueue()` | UI không nên chờ Worker để tiếp tục soạn. |
| Đúng thời điểm tuyệt đối | Không dùng WorkManager như một báo thức chính xác. |
| Một lần chạy duy nhất | Worker có thể bị dừng, chạy lại hoặc retry; code cần chịu được việc lặp. |
| Backend chỉ xử lý request đúng một lần | Cần server hỗ trợ idempotency/unique operation ID và đối soát. |
| Hoàn tất trước deadline ngắn do UI tự tưởng tượng | Không hứa “đồng bộ xong trong 5 giây” chỉ vì có mạng. |
| Chạy vô hạn | WorkManager có giới hạn thực thi và quy tắc dành cho long-running work. |
| Tồn tại sau khi người dùng gỡ app/xóa dữ liệu | WorkManager không phải nơi sao lưu dữ liệu ngoài ứng dụng. |

Khi một `CoroutineWorker` bị hệ thống dừng vì constraint không còn thỏa, WorkManager sẽ thực hiện cơ chế lập lịch lại theo điều kiện; mã coroutine phải **hợp tác với cancellation** để không cố ghi dữ liệu sau khi đã dừng.

### WorkManager có dùng được cho việc ưu tiên cao?

Có cơ chế **expedited work** để yêu cầu chạy sớm hơn cho tác vụ ngắn, quan trọng với người dùng, nhưng vẫn bị giới hạn quota, chính sách hệ điều hành và có quy tắc fallback. Expedited **không biến WorkManager thành API thời gian thực**. Với tác vụ kéo dài cần foreground, phải xem các yêu cầu foreground service và notification/permission trên phiên bản Android đang hỗ trợ.

## 3. Bảng chọn công cụ cho ứng dụng sổ tay

| Nhiệm vụ | Công cụ khuyến nghị | Giải thích |
| --- | --- | --- |
| Người dùng nhập tiêu đề và nội dung | Compose state + ViewModel | Cập nhật UI tức thời, không phải công việc nền bền vững. |
| Nhấn Lưu trên thiết bị | Repository + Room transaction | Cần ghi local nhanh; không phụ thuộc mạng. |
| Tìm kiếm server trong ô nhập | ViewModel Flow/coroutine | Có thể hủy tìm kiếm cũ khi người dùng đổi từ khóa. |
| Gửi ghi chú chưa đồng bộ từ Room sau khi có mạng | **WorkManager + Room outbox** | Cần được xếp lịch, chờ mạng và retry sau process death. |
| Upload ảnh đính kèm đã chọn, chấp nhận chạy sau | Có thể dùng WorkManager nếu phù hợp dung lượng/thời lượng và giới hạn hệ thống | Cần giữ quyền URI và xử lý long-running nếu cần. |
| Dọn bản nháp/tệp cache định kỳ khi máy rảnh | `PeriodicWorkRequest` khi có nhu cầu thật | Cho phép thời gian gần đúng, không bắt buộc chạy chính xác. |
| Hiển thị đồng hồ đếm ngược ở màn | Coroutine/Compose effect theo vòng đời | WorkManager không dành cho cập nhật mỗi giây. |
| Báo thức người dùng đặt chính xác 07:00 | `AlarmManager`/API alarm tương ứng | Cần xem quyền/chính sách exact alarm trên phiên bản Android hỗ trợ. |
| Phát nhạc hoặc theo dõi phiên người dùng theo thời gian thực | Media/session hoặc foreground service chuyên biệt | Cần liên tục và tuân các giới hạn background execution. |
| Đọc một ghi chú từ Room để vẽ danh sách | DAO `Flow` + ViewModel | Không cần tạo một Worker cho mỗi truy vấn local. |
| Thông báo cập nhật đám mây đến từ server | Cơ chế push phù hợp, rồi xếp đồng bộ có điều kiện khi cần | Không dùng WorkManager như kết nối socket liên tục. |

**Tiêu chí chủ đạo:** *Có cần tiếp tục được lên lịch sau khi người dùng rời ứng dụng, và công việc có thể trì hoãn không?* Nếu cả hai đều đúng, WorkManager thường là ứng viên mạnh. Nếu không, dùng công cụ đơn giản hơn và đúng vòng đời hơn.

## 4. Các khái niệm cốt lõi: WorkRequest, Worker, Constraints, WorkInfo

```mermaid
flowchart LR
    A["Repository: ghi note + outbox vào Room"] --> B["Enqueue WorkRequest"]
    B --> C["WorkManager: lưu lịch bền vững"]
    C --> D{"Constraints được thỏa?"}
    D -->|Chưa| E["Đợi / lên lịch lại"]
    E --> D
    D -->|Rồi| F["CoroutineWorker.doWork()"]
    F --> G["Đọc outbox từ Room và gọi API"]
    G --> H{"Kết quả"}
    H -->|Thành công| I["ACK và xóa đúng operation"]
    H -->|Tạm lỗi| J["Result.retry + backoff"]
    H -->|Cần xử lý| K["Giữ issue bền vững cho UI"]
    I --> L["Room Flow → ViewModel → Compose"]
    J --> D
    K --> L
```

### Các thành phần

- **`WorkRequest`:** mô tả công việc cần thực hiện, loại Worker, constraints, backoff, delay, tag và `inputData`.
- **`Worker` / `CoroutineWorker`:** mã xử lý công việc; `CoroutineWorker` phù hợp khi dùng repository có các hàm `suspend`.
- **`WorkManager`:** nhận và lưu yêu cầu, phối hợp với scheduler hệ thống để chạy/tiếp tục chạy theo điều kiện.
- **`Constraints`:** quy định công việc chỉ bắt đầu khi thỏa một số điều kiện như có mạng, đang sạc, pin không yếu.
- **`Result`:** nói Worker đã hoàn tất, thất bại vĩnh viễn hay cần thử lại.
- **`WorkInfo`:** thông tin quan sát gồm ID, trạng thái, tiến độ, số lần chạy, input/output liên quan.

Lưu ý quan trọng: `WorkRequest` không nhất thiết chứa **toàn bộ dữ liệu nghiệp vụ cần đồng bộ**. Với một ứng dụng ghi chú có Room, nó thường chỉ cần biết “có việc đồng bộ đang chờ” và Worker tự đọc outbox bền vững. Điều này cho phép Worker chạy lại sau restart mà không phụ thuộc một object còn nằm trong RAM.

## 5. Tạo một OneTimeWorkRequest đồng bộ khi có mạng

Ví dụ thiết thực nhất là lập lịch **một lượt xử lý outbox ghi chú** khi người dùng vừa lưu thay đổi trên thiết bị.

### 5.1. Khai báo dependency tương thích

Trong module Android, WorkManager cần dependency tương ứng với phiên bản AndroidX đang dùng. Với dự án Kotlin có `CoroutineWorker`, có thể dùng artifact WorkManager runtime KTX khi phù hợp:

```kotlin
// build.gradle.kts — đoạn minh họa, dùng version catalog của dự án.
dependencies {
    implementation("androidx.work:work-runtime-ktx:<compatible-version>")
}
```

`<compatible-version>` là **placeholder**, phải thay bằng phiên bản đã chọn và kiểm tra tương thích với Kotlin/AGP/AndroidX; không đưa nguyên chuỗi placeholder vào một Gradle build để chạy. Nếu dùng Hilt Worker, còn cần cấu hình `hilt-work`, annotation processor tương ứng, `HiltWorkerFactory` và WorkManager configuration. Mã Worker ở mục 6 dùng Hilt chỉ để minh họa một cách cấp dependency.

### 5.2. Chọn constraints phù hợp

Đồng bộ ghi chú lên server cần mạng; có thể yêu cầu:

```kotlin
import androidx.work.Constraints
import androidx.work.NetworkType

val syncConstraints = Constraints.Builder()
    .setRequiredNetworkType(NetworkType.CONNECTED)
    .build()
```

WorkManager chỉ bắt đầu công việc khi ràng buộc được thỏa theo quy tắc của hệ thống. Tuy nhiên **`CONNECTED` không chứng minh server truy cập được** hoặc token còn hợp lệ. Worker vẫn phải xử lý lỗi I/O/HTTP.

Các ràng buộc thường gặp:

| Constraint | Khi nào hữu ích | Đánh đổi |
| --- | --- | --- |
| `NetworkType.CONNECTED` | Đồng bộ ghi chú cần mạng, kể cả mạng di động. | Không chạy khi thiết bị offline; không bảo đảm backend sẵn sàng. |
| `NetworkType.UNMETERED` | Upload backup lớn, người dùng chỉ cho phép khi mạng không tính phí. | Có thể phải chờ Wi-Fi/mạng phù hợp lâu hơn; không nên mặc định cho vài KB ghi chú. |
| `setRequiresCharging(true)` | Xử lý nặng có thể đợi đến khi sạc. | Trì hoãn công việc; không phù hợp việc người dùng cần đồng bộ sớm. |
| `setRequiresBatteryNotLow(true)` | Tránh chạy khi mức pin thấp đối với tác vụ có thể đợi. | Có thể giữ pending lâu hơn. |
| `setRequiresStorageNotLow(true)` | Tác vụ cần ghi dữ liệu lớn xuống đĩa. | Không cần cho mọi request mạng nhỏ. |
| `setRequiresDeviceIdle(true)` (nếu API hỗ trợ) | Công việc chỉ nên làm lúc máy rảnh theo chính sách. | Bị trì hoãn, phụ thuộc API level và hỗ trợ. |

**Không chọn “càng nhiều constraints càng tốt”.** Đồng bộ ghi chú nhỏ thường chỉ cần mạng; thêm yêu cầu đang sạc và unmetered có thể khiến người dùng không thấy thay đổi trên thiết bị khác trong thời gian rất dài.

### 5.3. Lập lịch có backoff và unique work

```kotlin
// data/sync/NotesSyncScheduler.kt
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import java.util.concurrent.TimeUnit

class NotesSyncScheduler(
    private val workManager: WorkManager
) {
    companion object {
        const val UNIQUE_NAME = "notes-outbox-sync"
    }

    fun requestSync() {
        val constraints = Constraints.Builder()
            .setRequiredNetworkType(NetworkType.CONNECTED)
            .build()

        val request =
            OneTimeWorkRequestBuilder<UploadPendingNotesWorker>()
                .setConstraints(constraints)
                .setBackoffCriteria(
                    BackoffPolicy.EXPONENTIAL,
                    30,
                    TimeUnit.SECONDS
                )
                .addTag("notes-outbox")
                .build()

        workManager.enqueueUniqueWork(
            UNIQUE_NAME,
            ExistingWorkPolicy.KEEP,
            request
        )
    }
}
```

Các phần quan trọng:

1. **`OneTimeWorkRequestBuilder`** tạo một công việc được thực hiện một lần thành công hoặc kết thúc theo kết quả; không tự lặp theo chu kỳ.
2. **`NetworkType.CONNECTED`** chỉ cho chạy khi có mạng phù hợp.
3. **`BackoffPolicy.EXPONENTIAL`** dùng khoảng chờ tăng dần cho trường hợp Worker trả `Result.retry()`, không phải timer chính xác theo từng giây.
4. **Unique name `notes-outbox-sync`** quản lý nhiều lần gọi enqueue liên quan cùng một nhóm công việc.
5. **`ExistingWorkPolicy.KEEP`** nếu đã có work cùng tên chưa hoàn tất, giữ work đang chờ/chạy thay vì enqueue một bản sao tùy ý.

**Điểm tinh tế của KEEP:** đây là một ví dụ **coalescing cơ bản**, không phải cơ chế “không bao giờ bỏ sót” nếu dùng một mình. Có thể xảy ra race: Worker vừa đọc outbox thấy trống; người dùng thêm operation mới, gọi enqueue với `KEEP` trong khi Worker cũ vẫn ở trạng thái chưa hoàn tất; yêu cầu mới bị bỏ qua, sau đó Worker cũ kết thúc và operation mới còn chờ. Vì thế cần **catch-up lúc mở ứng dụng** hoặc cơ chế lập lịch bổ sung/atomic drain thích hợp.

Nếu yêu cầu mỗi lần phát sinh operation đều có lượt kiểm tra sau Worker trước đó, có thể xem xét `ExistingWorkPolicy.APPEND_OR_REPLACE`, nhưng phải **giới hạn chuỗi work** nếu người dùng lưu rất thường xuyên. Không dùng `REPLACE` bừa bãi chỉ để “chắc chắn có work mới”, vì mỗi lần lưu có thể hủy một upload đang diễn ra.

**`requestSync()` không đợi HTTP**, nên nút “Lưu trên thiết bị” không phụ thuộc thời gian Worker. Đồng thời, gọi `enqueueUniqueWork(...)` cũng **chưa phải xác nhận Worker đã hoàn tất**. Nếu cần theo dõi enqueue ở mức kỹ thuật, WorkManager có `Operation` để quan sát việc nhận yêu cầu; đó vẫn không phải ACK từ server.

### 5.4. Không cần truyền cả danh sách ghi chú qua WorkManager Data

Một cách dễ sai:

```kotlin
// Không nên: dữ liệu nghiệp vụ lớn không thuộc về inputData.
val request = OneTimeWorkRequestBuilder<UploadPendingNotesWorker>()
    .setInputData(
        workDataOf("allNotesJson" to hugeJsonString)
    )
    .build()
```

WorkManager `Data` dành cho các tham số nhỏ với **giới hạn kích thước khoảng 10 KiB**, không phải kho lưu tập ghi chú, ảnh hoặc file upload. Hãy giữ bản ghi đang chờ trong **Room** và chỉ truyền ID/cấu hình nhỏ nếu cần; với một Worker chuyên đồng bộ outbox, thậm chí không cần truyền ID nào vì Worker sẽ đọc chính outbox.

## 6. CoroutineWorker: quyết định success, retry và failure

`CoroutineWorker` phù hợp khi xử lý mạng qua repository có hàm `suspend`. Trước khi viết Worker, định nghĩa **kết quả nghiệp vụ** từ tầng repository:

```kotlin
// data/sync/BatchSyncOutcome.kt
enum class BatchSyncOutcome {
    DRAINED,             // Đã xử lý hết những operation có thể gửi.
    TEMPORARY_FAILURE    // Nên retry phần chưa hoàn tất.
}

interface PendingNotesSync {
    suspend fun syncNextBatch(): BatchSyncOutcome
}
```

Trong thiết kế này, nếu một operation có **lỗi không thể retry tự động** (ví dụ 401 cần đăng nhập, 409 xung đột hoặc 422 lỗi dữ liệu), repository phải **ghi trạng thái cần xử lý vào Room**, để không chọn operation đó liên tục. Sau khi đã phân loại, Worker có thể coi lô công việc “đã xử lý được trong phạm vi của nó” và trả `DRAINED` — **không có nghĩa note lỗi đã được server đồng bộ**.

### 6.1. Worker với Hilt injection (khung tích hợp)

```kotlin
// data/sync/UploadPendingNotesWorker.kt
import android.content.Context
import androidx.hilt.work.HiltWorker
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import dagger.assisted.Assisted
import dagger.assisted.AssistedInject
import java.io.IOException
import kotlinx.coroutines.CancellationException

@HiltWorker
class UploadPendingNotesWorker @AssistedInject constructor(
    @Assisted appContext: Context,
    @Assisted workerParams: WorkerParameters,
    private val repository: PendingNotesSync
) : CoroutineWorker(appContext, workerParams) {

    override suspend fun doWork(): Result {
        return try {
            when (repository.syncNextBatch()) {
                BatchSyncOutcome.DRAINED ->
                    Result.success()

                BatchSyncOutcome.TEMPORARY_FAILURE ->
                    Result.retry()
            }
        } catch (cancelled: CancellationException) {
            // WorkManager/lifecycle phải nhận được tín hiệu hủy.
            throw cancelled
        } catch (io: IOException) {
            // Lỗi transport có thể thử lại theo backoff.
            Result.retry()
        }
    }
}
```

**Để sử dụng được khung này**, dự án phải cấu hình dependency injection cho Hilt Worker, cung cấp binding của `PendingNotesSync`, dùng `HiltWorkerFactory` và cấu hình khởi tạo WorkManager thích hợp. `@HiltWorker` **không đủ** nếu WorkManager vẫn dùng WorkerFactory mặc định không tạo được Worker với constructor có dependency.

Một project không dùng Hilt có thể sử dụng `WorkerFactory` tùy chỉnh hoặc lấy dependency từ **application-scoped container** được khởi tạo đúng cách; không nên tạo một database/Retrofit mới cho từng lần gọi `doWork()`.

### 6.2. Ý nghĩa của ba Result

| Kết quả | Ý nghĩa kỹ thuật | Khi nào dùng |
| --- | --- | --- |
| `Result.success()` | WorkRequest hoàn tất thành công theo logic của Worker. | Không còn việc **có thể gửi** trong batch/queue và đã lưu trạng thái ACK hoặc blocked phù hợp. |
| `Result.retry()` | WorkManager nên lập lịch thử lại theo backoff/constraints. | Timeout, HTTP 503, lỗi mạng tạm thời khi thao tác retry an toàn. |
| `Result.failure()` | WorkRequest thất bại và không được retry tự động như `retry()`. | Việc không thể hoàn tất theo yêu cầu Worker và không có đường retry tự động; phải giữ dữ liệu và lỗi nghiệp vụ riêng nếu cần. |

Không map đơn giản **mọi HTTP 4xx thành `Result.failure()` rồi xóa pending operation**. Một ghi chú lỗi 409 vẫn phải giữ nội dung local để giải quyết xung đột. Tương tự, `Result.success()` không nói mọi note đều SYNCED nếu Worker chủ động đưa một số note vào trạng thái `BLOCKED` đã được lưu bền vững.

### 6.3. Hủy coroutine và lỗi không dự kiến

Nếu Worker bị dừng do hết điều kiện mạng hoặc hệ thống hủy chạy, coroutine có thể bị hủy. **Không nuốt `CancellationException`** trong một `catch (Exception)` rộng rồi trả “thành công giả”.

```kotlin
// Phản mẫu: có thể biến hủy thành retry ngoài ý muốn.
try {
    repository.syncNextBatch()
} catch (e: Exception) {
    return Result.retry()
}
```

Những lỗi lập trình/schema không mong đợi cũng không nên retry vô hạn. Với mạng, phân loại `IOException`/HTTP status; với dữ liệu, giữ lỗi nghiệp vụ trong Room; với lỗi bất ngờ, ghi nhận thông tin đã redact để điều tra thay vì che giấu.

`CoroutineWorker.doWork()` có thể chạy trên một dispatcher nền do WorkManager điều phối; nếu gọi API blocking dài hoặc xử lý file lớn, vẫn cần chọn context I/O phù hợp và tôn trọng cancellation. Không gọi `Thread.sleep()` để chờ mạng hoặc chờ lần retry tiếp theo; WorkManager và coroutine cung cấp cơ chế lập lịch đúng hơn.

## 7. PeriodicWorkRequest: lịch lặp không chính xác đến từng phút

Nếu cần **dọn cache ít quan trọng mỗi ngày** hoặc **kiểm tra dữ liệu định kỳ**, dùng `PeriodicWorkRequest` thay cho việc enqueue vô hạn các OneTimeRequest.

```kotlin
// data/cleanup/PeriodicCleanupScheduler.kt
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import java.util.concurrent.TimeUnit

fun scheduleDailyCleanup(workManager: WorkManager) {
    val request =
        PeriodicWorkRequestBuilder<CleanupWorker>(
            24, TimeUnit.HOURS
        ).build()

    workManager.enqueueUniquePeriodicWork(
        "notes-cache-cleanup",
        ExistingPeriodicWorkPolicy.KEEP,
        request
    )
}
```

`CleanupWorker` là Worker do app định nghĩa để dọn **cache có thể tái tạo**, không phải xóa ghi chú người dùng. Khung trên cần thêm lớp Worker đó trong dự án và có thể đặt constraints phù hợp với loại công việc.

**Các quy tắc cần nhớ:**

- Khoảng lặp **tối thiểu của periodic work là 15 phút**. Đây là giới hạn API, **không phải cam kết cứ mỗi 15 phút sẽ chạy đúng một lần**.
- Thời gian thực thi vẫn phụ thuộc constraints và lịch hệ thống. Đặt 24 giờ không có nghĩa chính xác 08:00 mỗi sáng.
- Periodic work là chuỗi thực thi tiếp diễn, không đi tới trạng thái `SUCCEEDED` cuối cùng sau mỗi lần chạy như one-time work. Mỗi lần `doWork()` hoàn tất ảnh hưởng chu kỳ tiếp theo.
- Nếu mục tiêu là một thời điểm chính xác hoặc người dùng cần báo thức, xem `AlarmManager` và các quy định exact alarm thay vì “giả lập đồng hồ” bằng periodic work.
- Với đồng bộ ghi chú sau khi người dùng nhấn Lưu, **one-time work theo sự kiện** thường hợp hơn chờ periodic work tiếp theo. Có thể bổ sung periodic catch-up có nhịp vừa phải để phục hồi outbox bị bỏ sót, nhưng không cần dùng polling dày.

## 8. Unique work: tránh tạo một Worker cho mỗi lần nhập

Khi người dùng sửa ghi chú liên tục, một màn hình có thể phát nhiều sự kiện lưu. Nếu mỗi sự kiện tạo Worker độc lập, nhiều Worker có thể gửi cùng một ghi chú đồng thời, khiến backend nhận request sai thứ tự hoặc tạo xung đột.

| Chính sách unique work | Tác động chính | Điểm cần kiểm tra |
| --- | --- | --- |
| `KEEP` | Giữ work chưa hoàn tất, bỏ qua yêu cầu enqueue trùng tên. | Có thể có race: outbox mới được thêm khi Worker cũ vừa kiểm tra thấy trống; cần catch-up. |
| `REPLACE` | Hủy chuỗi work chưa xong và thay bằng work mới. | Có thể hủy upload liên tục khi người dùng lưu nhiều; hủy không có nghĩa server chưa nhận request. |
| `APPEND` | Nối công việc mới sau các leaf hiện tại. | Work mới có thể chịu ảnh hưởng khi prerequisite bị fail/cancel; chuỗi dài khó kiểm soát. |
| `APPEND_OR_REPLACE` | Nối hoặc bắt đầu chuỗi mới khi leaf trước không thể tiếp tục. | Không tự giới hạn số Worker; phải coalesce nếu nhiều thao tác lưu. |

Với đồng bộ Room outbox, `KEEP` dễ hiểu để giảm enqueue dư, nhưng nó **không đủ để bảo đảm không bỏ sót operation ở mọi thời điểm**. Ví dụ Worker vừa đọc hàng đợi trống; người dùng thêm ghi chú mới và gọi enqueue với KEEP đúng lúc Worker cũ chưa kết thúc, khiến yêu cầu mới bị bỏ qua. Cần một lượt **startup/catch-up** quét outbox hoặc một chiến lược drain/re-enqueue thích hợp.

Nếu cần bảo đảm một lượt quét sau chuỗi work hiện hành, có thể xem xét `APPEND_OR_REPLACE` và **gộp các yêu cầu enqueue**; không tạo một WorkRequest cho từng ký tự. Khi đã có request HTTP ghi dữ liệu đang xử lý, đừng dùng `REPLACE` để “hủy cho nhanh” mà không có chính sách idempotency.

Tên unique work áp dụng cho **chuỗi work của app**, không phải ID ghi chú hay ID thao tác trên backend. Chỉ unique work không đủ để đảm bảo server không tạo hai bản ghi từ một POST bị retry.

## 9. Kết hợp Room outbox: dữ liệu phải bền vững trước khi lập lịch

Một app offline-first cần nguồn dữ liệu bền vững **độc lập với WorkManager request**. Khi người dùng lưu ghi chú, dữ liệu và thao tác chưa gửi phải nằm trong Room; Worker đọc chúng khi hệ thống cho phép chạy.

### 9.1. Entity minh họa

```kotlin
// data/local/NoteEntity.kt
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val localId: String,
    val title: String,
    val content: String,
    val localRevision: Long,
    val acknowledgedRevision: Long
)
```

```kotlin
// data/local/PendingNoteOperation.kt
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "pending_note_ops")
data class PendingNoteOperation(
    @PrimaryKey val operationId: String,
    val noteId: String,
    val targetRevision: Long,
    val titleSnapshot: String,
    val contentSnapshot: String,
    val createdAtMillis: Long,
    val status: String = "PENDING"
)
```

`operationId` phải được tạo **một lần cho một thao tác logic** và giữ nguyên qua mọi retry của thao tác đó. `titleSnapshot`/`contentSnapshot` đóng băng payload để không gửi lại nội dung khác bằng cùng key. `targetRevision` cho biết bản local nào sẽ được ACK.

Đây là **schema minh họa cho một app demo**, không phải migration của database đang có dữ liệu. Khi bổ sung outbox vào app thật, cần migration Room bảo toàn ghi chú và các thao tác chưa đồng bộ.

### 9.2. Lưu ghi chú và outbox trong cùng Room transaction

```kotlin
// Phương thức đặt trong NotesLocalRepository:
import androidx.room.withTransaction
import java.util.UUID

suspend fun saveNoteLocally(
    noteId: String,
    title: String,
    content: String
) {
    require(title.isNotBlank())

    database.withTransaction {
        val current = requireNotNull(dao.getNote(noteId))
        val newRevision = current.localRevision + 1L

        dao.updateNote(
            current.copy(
                title = title,
                content = content,
                localRevision = newRevision
            )
        )
        dao.insertOperation(
            PendingNoteOperation(
                operationId = UUID.randomUUID().toString(),
                noteId = noteId,
                targetRevision = newRevision,
                titleSnapshot = title,
                contentSnapshot = content,
                createdAtMillis = System.currentTimeMillis()
            )
        )
    }

    // Yêu cầu WorkManager chạy SAU khi Room đã commit.
    scheduler.requestSync()
}
```

Đây là **method bên trong repository**, cần các thành viên `database: NotesDatabase`, `dao` và `scheduler` cùng DAO `getNote/updateNote/insertOperation`. Ví dụ chỉ xử lý **ghi chú đã tồn tại**; tạo ghi chú mới cần chèn note lẫn operation đầu tiên trong cùng transaction. Không tự đổi schema đang dùng của app thành một phiên bản khác mà không có migration.

Nếu lưu note và operation ở hai giao dịch tách biệt, tiến trình có thể chết **ngay giữa hai bước**: note đã đổi nhưng Worker không biết nó cần gửi gì. `Room.withTransaction` bảo vệ tính nguyên vẹn **ở tầng dữ liệu local**.

### 9.3. ACK cũ không được ghi đè nội dung mới

Giả sử:

```text
notes:
  title=B
  localRevision=2
  acknowledgedRevision=0

outbox:
  op-1: targetRevision=1, titleSnapshot=A
  op-2: targetRevision=2, titleSnapshot=B

Server ACK op-1:
  acknowledgedRevision=1
  Xóa đúng op-1
  GIỮ title=B, localRevision=2 và op-2

Server ACK op-2:
  acknowledgedRevision=2
  Outbox rỗng → bản B mới đủ điều kiện báo SYNCED
```

Khi Worker nhận ACK của op-1, repository phải **đọc lại note mới nhất trong Room transaction**, chỉ cập nhật metadata ACK và xóa **đúng operation ID đã được xác nhận**. Không ghi đè toàn bộ `NoteEntity` bằng response của bản A. Với nhiều thiết bị, cần thêm `remoteRevision` hoặc ETag và chính sách conflict của backend; revision local không tự giải quyết cập nhật đồng thời xuyên thiết bị.

### 9.4. Room và WorkManager không có transaction chung

Hai sự kiện độc lập:

1. `Room.withTransaction` commit note + outbox.
2. `WorkManager.enqueueUniqueWork(...)` gửi yêu cầu lên lịch.

App có thể bị kill **sau bước 1, trước bước 2**. Vì vậy một app bền vững cần quét outbox khi khởi động/đăng nhập phù hợp và gọi schedule lại cho operation tồn đọng. Nếu scheduler lỗi sau khi Room đã commit, UI phải báo **đã lưu trên thiết bị**, không nói người dùng mất ghi chú.

Không xóa outbox khi enqueue thành công; chỉ xóa đúng operation sau **ACK hợp lệ của server**. WorkManager có thể lên lịch lại nhưng không tự giải quyết transaction business này.

### 9.5. Retry POST có thể đã được server xử lý

Nếu server đã tạo note nhưng response bị mất, WorkManager retry là hành vi bình thường. Phải dùng lại **cùng `operationId` và payload snapshot**, đồng thời backend phải có chính sách idempotency/dedup (phạm vi key, thời gian tồn tại, replay response, key trùng nhưng payload khác).

Chỉ đặt header `Idempotency-Key` không tự tạo tính chống trùng nếu backend chưa hỗ trợ. Đây là khác biệt giữa **durable scheduling** và **exactly-once business effect**.

## 10. WorkInfo không thay thế trạng thái sync trong Room

WorkManager có thông tin `WorkInfo.State` về **Worker**, không phải về **từng ghi chú**.

| WorkInfo State | Có nghĩa gì? | Không chứng minh |
| --- | --- | --- |
| `ENQUEUED` | Work đang chờ constraints/lịch. | Server đã nhận dữ liệu. |
| `RUNNING` | Worker đang thực thi. | HTTP đã thành công. |
| `SUCCEEDED` | Một one-time Worker hoàn tất theo `doWork()`. | Tất cả ghi chú đều được ACK, đặc biệt nếu có ghi chú bị blocked vì conflict. |
| `FAILED` | Worker kết thúc thất bại. | Nội dung đã lưu trong Room bị mất. |
| `CANCELLED` | Work đã bị hủy. | HTTP request chắc chắn chưa được server xử lý. |
| `BLOCKED` | Work đang chờ prerequisite trong một chuỗi. | Server hỏng; đây thường là trạng thái dependency của work. |

Nếu cần quan sát một WorkRequest theo ID:

```kotlin
// Đặt trong lớp quan sát WorkManager / ViewModel.
import androidx.work.WorkInfo
import androidx.work.WorkManager
import java.util.UUID
import kotlinx.coroutines.flow.Flow

class WorkStatusSource(
    private val manager: WorkManager
) {
    fun observe(requestId: UUID): Flow<WorkInfo?> =
        manager.getWorkInfoByIdFlow(requestId)
}
```

Đoạn này dành cho phiên bản AndroidX WorkManager hỗ trợ Flow API `getWorkInfoByIdFlow`. Nếu dùng API cũ hơn, có thể quan sát qua `getWorkInfoByIdLiveData` và kết hợp vòng đời phù hợp. Khi dùng unique work có nhiều ID, đừng giả định một ID duy nhất đại diện toàn bộ quá trình.

### 10.1. Sync UI thuộc Room, không thuộc WorkInfo

```kotlin
enum class NoteSyncPhase {
    SYNCED,
    PENDING,
    SENDING,
    RETRY_WAIT,
    NEEDS_SIGN_IN,
    CONFLICT
}

data class NoteUiState(
    val title: String = "",
    val content: String = "",
    val hasUnsavedLocalChanges: Boolean = false,
    val phase: NoteSyncPhase = NoteSyncPhase.PENDING
)
```

ViewModel thu thập Room `Flow`/repository, giữ `StateFlow`; Compose dùng `collectAsStateWithLifecycle()` để hiển thị trạng thái hiện tại. WorkManager cung cấp thông tin kỹ thuật bổ sung khi cần. Không khóa `OutlinedTextField` chỉ vì `phase == SENDING` hoặc WorkInfo đang RUNNING.

```kotlin
// Phần thân Composable, cần state và callbacks từ ViewModel.
OutlinedTextField(
    value = state.title,
    onValueChange = onTitleChanged,
    label = { Text("Tiêu đề") }
    // Không disabled do sync đang chạy.
)

Text(
    when (state.phase) {
        NoteSyncPhase.SYNCED -> "Đã đồng bộ"
        NoteSyncPhase.PENDING -> "Đã lưu máy · Chờ đồng bộ"
        NoteSyncPhase.SENDING -> "Đang đồng bộ"
        NoteSyncPhase.RETRY_WAIT -> "Sẽ đồng bộ lại"
        NoteSyncPhase.NEEDS_SIGN_IN -> "Cần đăng nhập"
        NoteSyncPhase.CONFLICT -> "Có xung đột dữ liệu"
    }
)
```

Nếu `state.hasUnsavedLocalChanges` còn true, người dùng có bản nháp **chưa commit Room**; phải hiển thị cảnh báo riêng. Đừng dùng một chữ “Đã lưu” để gộp RAM, Room và server.

WorkManager hỗ trợ `setProgress`/`WorkInfo.progress` cho dữ liệu tiến độ nhỏ. Tuy nhiên progress của Worker có thể bị reset khi restart và không phải nguồn dữ liệu nghiệp vụ bền vững. Trạng thái ACK, conflict và outbox của từng ghi chú vẫn cần Room.

## 11. Quản lý vòng đời, lỗi và khôi phục công việc

WorkManager giải quyết phần **lập lịch bền vững**, nhưng vẫn cần thiết kế dữ liệu và recovery ở tầng ứng dụng.

### 11.1. Trạng thái hệ thống và cách ứng dụng phản ứng

| Tình huống | WorkManager có thể làm gì? | Repository/UI cần làm gì? |
| --- | --- | --- |
| Không có mạng khi enqueue | Giữ request chờ constraint. | Giữ outbox, hiển thị “Chờ đồng bộ”; không khóa thao tác soạn. |
| Mạng mất trong lúc Worker chạy | Worker có thể bị stop hoặc request gặp I/O error. | Hợp tác cancellation; retry cùng operation ID/payload. |
| Process bị hệ thống kết thúc | Lịch work có thể được khôi phục theo cơ chế WorkManager. | Dữ liệu cần làm nằm ở Room, không chỉ trong biến RAM. |
| Thiết bị khởi động lại | WorkManager phục hồi lịch bền vững theo khả năng hệ thống. | Khi app hoạt động lại vẫn đối soát outbox/ACK. |
| Người dùng force-stop ứng dụng | Android hạn chế chạy nền cho app bị force-stop. | Không hứa auto-sync xảy ra ngay; khi app mở lại kiểm tra outbox và yêu cầu sync. |
| User gỡ app hoặc xóa dữ liệu | WorkManager và Room thuộc app có thể mất. | Không coi WorkManager là dịch vụ sao lưu ngoài thiết bị. |
| 401/403 | Gửi lặp thường không giải quyết quyền. | Ghi trạng thái cần đăng nhập/quyền; không retry vô hạn. |
| 409/412 conflict | Thông tin bản server khác với bản local. | Giữ dữ liệu local, yêu cầu merge/giải quyết; không tự ghi đè. |
| 422 validation | Request sai theo contract. | Giữ bản nháp, hướng người dùng sửa input. |
| 429/503 | Có thể là lỗi tạm thời. | Xét `Retry-After`/backoff, quota và giới hạn tổng số lần thử. |

**Không nuốt hủy:** với `CoroutineWorker`, khi coroutine bị hủy, hãy ném tiếp `CancellationException` và tránh tiếp tục ghi DB theo một request đã hết quyền thực thi. Nhưng lưu ý một request ghi **có thể đã được server xử lý** trước khi hủy; xử lý lại qua cùng operation ID là điều cần chuẩn bị.

### 11.2. Công việc rất dài và tác vụ cần chạy ngay

WorkManager có hỗ trợ long-running Worker với foreground execution trong các phiên bản/cấu hình tương ứng, nhưng bị ràng buộc bởi giới hạn thời lượng và quy tắc foreground service/notification của Android, đặc biệt trên các bản Android mới. Với tác vụ đòi xử lý **ngay và liên tục** trong một phiên người dùng, cần đánh giá API phù hợp thay vì đưa tất cả vào WorkManager.

`setExpedited(...)` có thể yêu cầu một số công việc ngắn được ưu tiên khởi động sớm, nhưng **quota và chính sách hệ thống vẫn áp dụng**. Nếu hết quota, chính sách `OutOfQuotaPolicy` quyết định fallback hoặc xử lý khác. Không dùng expedited cho mọi thao tác nền để “qua mặt” lịch hệ thống.

### 11.3. Dữ liệu nhạy cảm và quản trị vận hành

Với sổ tay, tiêu đề/nội dung có thể chứa dữ liệu riêng tư. Không đưa nội dung vào tag, log, `inputData` dễ ghi nhận hoặc các công cụ phân tích không được thiết kế cho dữ liệu nhạy cảm. Worker nên đọc nội dung từ Room khi cần, chỉ log mã operation/HTTP status/điều kiện sau khi đã redaction.

Nếu ứng dụng có nhiều tài khoản, pending operation cần được phân vùng theo đúng chủ sở hữu và WorkManager phải dùng xác thực phù hợp. Không được gửi outbox tài khoản A bằng token mới của tài khoản B. Khi đăng xuất, chọn chính sách rõ về dữ liệu pending, quyền và cách đồng bộ sau khi đăng nhập lại.

## 12. Kiểm thử WorkManager đúng cách

Một ca test tốt không chỉ gọi `enqueue()` rồi kiểm tra “không crash”. Nó cần chứng minh:

- Work chỉ chạy khi constraint hợp lệ.
- Worker trả `Result.retry()` trước lỗi tạm thời và không xóa pending.
- Cùng operation ID/payload được gửi lại khi retry.
- ACK của bản cũ không ghi đè bản local mới hơn.
- Sau khi process/app được mở lại, outbox chưa ACK vẫn có cơ chế được xếp lịch.
- UI phản ánh trạng thái Room mà không khóa TextField.

### 12.1. Unit test quyết định xử lý status

Trước khi kết nối Retrofit, có thể viết một hàm thuần phân loại HTTP status:

```kotlin
// data/sync/HttpSyncDecision.kt
enum class SyncHttpAction {
    VALIDATE_SUCCESS_BODY,
    RETRY_WITH_BACKOFF,
    SIGN_IN_REQUIRED,
    RESOLVE_CONFLICT,
    CORRECT_INPUT,
    REPORT_FAILURE
}

fun decideSyncHttpAction(status: Int): SyncHttpAction =
    when (status) {
        200, 201 -> SyncHttpAction.VALIDATE_SUCCESS_BODY
        401 -> SyncHttpAction.SIGN_IN_REQUIRED
        409, 412 -> SyncHttpAction.RESOLVE_CONFLICT
        422 -> SyncHttpAction.CORRECT_INPUT
        429, 502, 503, 504 ->
            SyncHttpAction.RETRY_WITH_BACKOFF
        else -> SyncHttpAction.REPORT_FAILURE
    }
```

`VALIDATE_SUCCESS_BODY` **không phải ACK tức thời**: còn phải kiểm tra response body, server ID, revision và operation tương ứng theo contract. `REPORT_FAILURE` cần xử lý có cấu trúc, không đơn giản bỏ dữ liệu local. Ứng dụng cũng cần phân loại `IOException` (không có HTTP response), token refresh, HTTP status khác và các lỗi JSON theo converter.

```kotlin
// test/HttpSyncDecisionTest.kt
import org.junit.Assert.assertEquals
import org.junit.Test

class HttpSyncDecisionTest {
    @Test
    fun retryIsOnlyForSelectedTemporaryStatuses() {
        assertEquals(
            SyncHttpAction.RETRY_WITH_BACKOFF,
            decideSyncHttpAction(503)
        )
        assertEquals(
            SyncHttpAction.RETRY_WITH_BACKOFF,
            decideSyncHttpAction(429)
        )
        assertEquals(
            SyncHttpAction.SIGN_IN_REQUIRED,
            decideSyncHttpAction(401)
        )
        assertEquals(
            SyncHttpAction.RESOLVE_CONFLICT,
            decideSyncHttpAction(409)
        )
        assertEquals(
            SyncHttpAction.CORRECT_INPUT,
            decideSyncHttpAction(422)
        )
    }
}
```

Test này là **unit test Kotlin/JUnit4 có thể chạy độc lập với Android** khi đưa hai khối mã vào đúng source set. Nó chỉ kiểm tra **logic phân loại**, chưa chứng minh WorkManager retry đúng hay server có idempotency.

### 12.2. Test Worker và constraints

AndroidX WorkManager cung cấp **work-testing** và `WorkManagerTestInitHelper` để kiểm thử trên thiết bị/Android test. Một kịch bản test nên:

1. Tạo WorkManager dành riêng cho test với cấu hình test, không dùng scheduler thật/production.
2. Enqueue một `OneTimeWorkRequest` của Worker test với constraint mạng.
3. Giữ constraint chưa thỏa; xác minh công việc chưa xử lý outbox.
4. Sử dụng `TestDriver.setAllConstraintsMet(request.id)` khi phù hợp với test API để mô phỏng điều kiện thỏa.
5. Fake network trả một lỗi tạm thời, kiểm tra worker logic trả Retry và operation còn ở Room.
6. Điều khiển lần chạy tiếp theo bằng test utilities/phương pháp test scheduler tương ứng, fake ACK hợp lệ và kiểm tra operation được xóa.
7. Kiểm tra bản đã lưu Room và `acknowledgedRevision`, không chỉ `WorkInfo.State`.

Khi sử dụng Hilt Worker từ mục 6, test phải cấu hình WorkerFactory/binding fake cho `PendingNotesSync`. Một test không cung cấp đúng factory có thể thất bại lúc khởi tạo Worker chứ không phải do logic đồng bộ.

### 12.3. Test Room transaction và retry với fake server

Một bảng ca kiểm thử quan trọng:

| Ca | Trình tự | Kỳ vọng |
| --- | --- | --- |
| Lưu offline | Tắt mạng, người dùng lưu ghi chú A. | Note và outbox cùng được commit, Work chờ network. |
| Có mạng lại | Cấp constraint CONNECTED và ACK cho A. | Outbox được xử lý, note chuyển trạng thái đã ACK. |
| Timeout sau server đã tạo | Client mất response, Worker retry op-1. | Cùng key/payload, server không tạo bản sao nếu hỗ trợ idempotency. |
| A đang gửi, người dùng sửa thành B | Lưu B vào Room, tạo op-2 trước khi ACK A. | UI không khóa nhập, note local là B. |
| ACK A đến muộn | Fake trả ACK op-1 sau khi B đã lưu. | ACK chỉ metadata op-1; **không sửa B**, op-2 còn pending. |
| HTTP 401 | Server từ chối xác thực. | Note/outbox giữ nguyên, hiển thị cần đăng nhập; không gửi vô hạn. |
| HTTP 409 | Server có revision khác. | Không tự ghi đè server; giữ bản local để giải quyết xung đột. |
| Process chết giữa commit/enqueue | Outbox có op nhưng chưa có WorkRequest mới. | Startup/catch-up tìm và lập lịch lại. |
| Process chết sau ACK server trước ACK Room | Server đã xử lý op nhưng Room chưa xóa. | Retry đúng operationId/payload, ACK idempotent. |
| Unique KEEP và race worker kết thúc | Worker vừa thấy hàng đợi trống, op mới được thêm. | Có lượt catch-up; op không bị bỏ quên. |
| Bản cài mới vs nâng cấp | App có schema/outbox thay đổi. | Migration bảo toàn dữ liệu cũ và pending; không destructive fallback. |

Ưu tiên **fake/cổng phản hồi có thể điều khiển** thay vì `Thread.sleep` để tạo race, vì thứ tự request trên mạng thật không ổn định. WorkManager test utilities kiểm tra lập lịch/constraints; Room integration test kiểm tra transaction; contract test với backend kiểm tra idempotency thực sự.

### 12.4. Kiểm tra trực tiếp trên emulator/thiết bị

Trong debug build, có thể kiểm tra log đã loại bỏ dữ liệu riêng tư:

```text
Room committed operation=op-1 (localRevision=1)
Work scheduled uniqueName=notes-outbox-sync
Work waiting network constraint
Work started operation=op-1
Remote temporary failure -> retry requested
Work started operation=op-1 (same payload)
Remote ACK op-1 -> Room removes op-1
```

Thử bật/tắt chế độ máy bay, rời ứng dụng, đổi cấu hình, mở lại app và kiểm tra Room outbox cùng WorkManager diagnostics. Các bước này bổ sung cho test tự động; riêng việc mở màn hình sau vài giây mà chưa thấy đồng bộ không đủ kết luận Worker sai vì hệ thống có thể trì hoãn hợp lệ.

## 13. Những sai lầm phổ biến khi chọn WorkManager

| Dấu hiệu | Vấn đề | Cách sửa |
| --- | --- | --- |
| Tạo Worker cho mỗi ký tự gõ | Công việc UI quá nhỏ và liên tục. | Giữ text ở Compose/ViewModel, lưu Room theo policy; lên lịch sync theo batch. |
| Dùng WorkManager cho báo thức chính xác | Scheduler không bảo đảm thời điểm. | Chọn AlarmManager/API alarm phù hợp, tuân chính sách hệ thống. |
| Gọi WorkManager rồi chờ HTTP trước khi bật lại nút soạn | Trộn local save với remote sync. | Cho người dùng tiếp tục gõ sau commit Room, hiển thị pending riêng. |
| Tạo request không có constraints dù cần Internet | Worker có thể chạy offline rồi retry vô ích. | Thêm `NetworkType.CONNECTED`, vẫn xử lý lỗi mạng. |
| Đặt thêm yêu cầu sạc/unmetered cho upload ghi chú nhỏ | Trì hoãn không cần thiết. | Chỉ yêu cầu constraints có căn cứ. |
| Dùng periodic 15 phút và đòi chạy đúng 15 phút | Chu kỳ chỉ là lịch gần đúng. | Không dùng periodic cho đồng hồ hay deadline tuyệt đối. |
| WorkInfo SUCCEEDED → mọi ghi chú Synced | Một Worker có thể đã xử lý note lỗi bằng trạng thái blocked. | Kiểm tra ACK/outbox từng note trong Room. |
| Mọi lỗi đều `Result.retry()` | 401/409/422 lặp không giải quyết; tiêu pin và mạng. | Phân loại retryable vs cần hành động, giữ lỗi bền vững. |
| `catch (Exception)` nuốt cancellation | Worker tiếp tục công việc khi đã bị dừng. | Ném lại `CancellationException`; xử lý lỗi dự kiến. |
| Dùng `Data` để truyền vài MB JSON | Vượt giới hạn kích thước và tăng rủi ro dữ liệu. | Chứa payload trong Room/file, Data chỉ chứa ID/metadata nhỏ. |
| `KEEP` là cách chắc chắn không bỏ sót work mới | Race ở thời điểm Worker vừa drain trống. | Startup/catch-up hoặc lập lịch/drain được thiết kế chặt chẽ. |
| Dùng `REPLACE` mọi lần lưu | Liên tục hủy upload in-flight. | Chọn policy theo công việc, coalesce và idempotency. |
| Retry POST với operation ID mới | Có thể tạo bản ghi trùng nếu lần đầu server đã xử lý. | Giữ key/payload bất biến, backend xử lý idempotency. |
| Xóa outbox ngay sau enqueue | Chưa có ACK server; tiến trình có thể chết. | Chỉ xóa đúng operation sau ACK hợp lệ. |
| Ghi note và outbox ở hai transaction | Crash giữa hai thao tác làm mất lịch sync nghiệp vụ. | Một Room transaction cho cả hai. |
| WorkManager chạy được nên không cần migration | Worker vẫn phải mở Room đúng schema. | Migration giữ dữ liệu cũ/outbox và kiểm thử upgrade. |
| WorkerFactory chưa biết tạo Hilt Worker | Worker với constructor injection không được khởi tạo. | Cấu hình HiltWorkerFactory và bindings theo dự án. |
| Hiển thị progress Worker như dữ liệu bền vững | Progress có thể reset khi work retry/restart. | Dùng Room cho trạng thái nghiệp vụ, WorkInfo cho chẩn đoán. |
| Log token/nội dung ghi chú khi retry | Rò rỉ dữ liệu người dùng. | Redact, log operation/status được phép. |
| Dùng Worker chạy liên tục để giữ kết nối realtime | Không phù hợp hạn mức/chính sách chạy nền. | Chọn API push/foreground/service phù hợp. |

## 14. Bài thực hành: chọn đúng công cụ và lập lịch đồng bộ ghi chú

**Bối cảnh:** Một ứng dụng ghi chú Kotlin/Jetpack Compose dùng Room làm nơi lưu dữ liệu trên thiết bị. Người dùng có thể lưu ghi chú offline; khi có mạng, app gửi những thay đổi trong Room outbox lên server. WorkManager đã được tích hợp vào dự án và backend **giả định** hỗ trợ idempotency key theo `operationId`, đồng thời kiểm tra revision để tránh ghi đè nội dung mới.

Dữ liệu xuất phát khi thiết bị offline:

| Đối tượng | Dữ liệu |
| --- | --- |
| Ghi chú local `note-7` | Title “Ôn Kotlin”, `localRevision=2`, `acknowledgedRevision=1` |
| Outbox | `op-2`, targetRevision 2, titleSnapshot “Ôn Kotlin”, status PENDING |
| Kết nối | Không có Internet |
| Yêu cầu sản phẩm | Người dùng vẫn soạn/lưu Room được; đồng bộ khi mạng phù hợp; không yêu cầu đúng một mốc giờ cụ thể |

Mỗi câu hỏi phụ ở cuối là **tình huống độc lập**, trừ khi đề nói rõ tiếp nối. Các số phiên bản là dữ liệu minh họa, không tự suy diễn chúng trùng versionCode APK hay revision server.

### Phần A — Quyết định công cụ

**1.** Với các tác vụ sau, chọn **WorkManager**, **coroutine/ViewModel**, **AlarmManager** hoặc **cơ chế foreground/API chuyên biệt** và giải thích ngắn:

| Tác vụ | Công cụ bạn chọn | Lý do |
| --- | --- | --- |
| a. Lọc danh sách ghi chú ngay khi người dùng gõ. | ? | ? |
| b. Gửi outbox lên server sau khi có mạng, kể cả khi app không còn mở. | ? | ? |
| c. Báo thức đúng 06:30 do người dùng đặt. | ? | ? |
| d. Dọn cache có thể tái tạo khoảng một lần mỗi ngày. | ? | ? |
| e. Phát âm thanh liên tục trong một phiên đang diễn ra. | ? | ? |
| f. Nhấn Lưu để ghi note vào Room ngay. | ? | ? |

**2.** Giả sử người dùng chọn “Chỉ đồng bộ khi Wi-Fi/mạng không tính phí”. WorkRequest cần network constraint nào? Nếu người dùng muốn đồng bộ cả mạng di động, constraint nào hợp lý hơn?

**3.** Dựng `OneTimeWorkRequest` cho `UploadPendingNotesWorker` với network constraint phù hợp, exponential backoff 30 giây và unique name `notes-outbox-sync`. Bạn chọn `KEEP`, `REPLACE` hay `APPEND_OR_REPLACE` trong một app có nhiều lượt lưu? Nêu ưu/nhược và cách phòng bỏ sót.

**4.** Một đồng nghiệp định gửi toàn bộ 500 ghi chú dưới dạng JSON nhiều MB vào `WorkRequest.inputData`. Có nên không? Nên lưu payload ở đâu?

### Phần B — Diễn biến đồng bộ

Tiếp tục từ bản ghi `note-7` và `op-2` ban đầu.

**5.** App đang offline. Sau khi người dùng nhấn “Lưu trên thiết bị”, UI nên báo gì? Worker `ENQUEUED` có nghĩa ghi chú đã đồng bộ chưa?

**6.** Mạng có lại; Worker gửi op-2 nhưng nhận `503 Service Unavailable`. Repository có nên xóa op-2 và Worker trả `Result.success()` không? Chọn kết quả nào và vì sao?

**7.** Worker retry op-2 sau timeout. Server có thể đã nhận op-2 trước đó. Lần retry được phép tạo operation ID mới không? Vì sao?

**8.** Trong lúc op-2 đang gửi, người dùng sửa tiêu đề thành “Ôn Kotlin và Flow” và lưu trên thiết bị, tạo `op-3` với `localRevision=3`. Sau đó server ACK op-2 (targetRevision 2). Các giá trị `title/localRevision/acknowledgedRevision` và outbox phải như thế nào?

**9.** Sau op-2 ACK, WorkManager báo Worker `SUCCEEDED` nhưng op-3 còn pending. Có được gắn nhãn `SYNCED` cho note-7 không? Vì sao?

**10.** Nếu op-3 nhận HTTP `401` rồi `409` trong hai tình huống **riêng biệt**, nhánh xử lý UI và retry khác nhau thế nào?

### Phần C — Khôi phục và kiểm thử

**11.** App bị kill giữa hai bước Room transaction commit note+outbox và enqueue Worker. Nếu chỉ dựa vào lời gọi enqueue sau commit, có thể bị bỏ sót thao tác nào? Đề xuất một cơ chế khôi phục.

**12.** `KEEP` có một race khi Worker chuẩn bị kết thúc đúng lúc có operation mới. Vẽ hoặc mô tả timeline race và một cách tránh bỏ sót.

**13.** Nếu cần dọn cache “mỗi ngày” bằng periodic work, có thể hứa nó chạy đúng 08:00 hàng ngày không? Periodic WorkManager có khoảng lặp tối thiểu bao nhiêu?

**14.** Viết ít nhất **tám ca kiểm thử** bao gồm offline, constraints, retry, 401, 409, ACK cũ đến muộn, process death và nhập liệu Compose khi Worker đang chạy.

**15.** Phân biệt ý nghĩa của ba sự kiện: **Room commit**, **WorkManager ENQUEUED** và **server ACK hợp lệ**. Sự kiện nào cho phép khẳng định ghi chú đã được đồng bộ?

### Tự đối chiếu

**1. Phân loại:** a dùng Flow/coroutine gắn ViewModel; b dùng **WorkManager + Room outbox**; c dùng AlarmManager/API alarm phù hợp với exact-time và chính sách quyền; d dùng PeriodicWorkRequest vì được phép chạy gần đúng; e dùng cơ chế media/session/foreground phù hợp thay vì một Worker chạy vô hạn; f dùng repository + Room transaction, không đợi mạng.

**2. Constraint:** mạng không tính phí chọn `NetworkType.UNMETERED`; khi được phép dùng cả mạng di động, chọn `NetworkType.CONNECTED`. Cả hai không chứng minh backend thực sự sẵn sàng.

**3. Ví dụ lịch:**

```kotlin
val constraints = Constraints.Builder()
    .setRequiredNetworkType(NetworkType.CONNECTED)
    .build()

val request =
    OneTimeWorkRequestBuilder<UploadPendingNotesWorker>()
        .setConstraints(constraints)
        .setBackoffCriteria(
            BackoffPolicy.EXPONENTIAL,
            30,
            TimeUnit.SECONDS
        )
        .build()

workManager.enqueueUniqueWork(
    "notes-outbox-sync",
    ExistingWorkPolicy.KEEP,
    request
)
```

Các import tương ứng đã có ở mục 5. `KEEP` phù hợp để coalesce lịch cơ bản, **nhưng phải có catch-up** do race worker kết thúc. `APPEND_OR_REPLACE` giảm một số trường hợp work mới bị mất do phụ thuộc chuỗi cũ, nhưng có thể tích lũy chuỗi dài; cần gộp/giới hạn. `REPLACE` thường không tốt nếu liên tục hủy upload đang gửi.

**4. InputData:** WorkManager `Data` có giới hạn nhỏ (khoảng **10 KiB**), nên không chuyển JSON hàng MB qua nó. Giữ note/outbox trong Room; Worker đọc các operation. Nếu cần tham số, truyền ID nhỏ.

**5. Offline:** sau khi Room commit thành công, UI báo “Đã lưu trên thiết bị · Chờ đồng bộ”. Work `ENQUEUED` chỉ nói đã lên lịch; chưa phải ACK server. TextField vẫn dùng được.

**6. HTTP 503:** không xóa pending; repository phân loại lỗi tạm thời, Worker trả `Result.retry()`, WorkManager backoff và tôn trọng constraints. Không hứa một thời điểm chính xác.

**7. Timeout:** retry **cùng `op-2` và cùng snapshot payload**, server phải hỗ trợ idempotency. Dùng operation ID mới có thể tạo hành động ghi trùng nếu lần trước đã xảy ra.

**8. ACK cũ sau sửa mới:** note phải giữ `title="Ôn Kotlin và Flow"`, `localRevision=3`; `acknowledgedRevision` mới lên **2** do ACK op-2; xóa đúng op-2, giữ op-3. **Không lấy response op-2 ghi đè tiêu đề mới**.

**9. WorkInfo SUCCEEDED:** không đủ. Vì op-3 vẫn pending và `acknowledgedRevision=2 < localRevision=3`, UI phải tiếp tục báo chờ đồng bộ. `SYNCED` chỉ khi bản mới nhất được ACK, không còn outbox/issue cần xử lý.

**10. 401 và 409:** 401 cần refresh token/đăng nhập theo contract, không retry bằng token cũ vô hạn. 409 cần tải phiên bản server và giải quyết xung đột, không tự gỡ điều kiện revision hay ghi đè dữ liệu khác. Hai trường hợp đều phải giữ dữ liệu local và operation để xử lý.

**11. Crash giữa commit/enqueue:** note và op tồn tại trong Room nhưng chưa có Worker mới. Cần **startup/catch-up** quét outbox, enqueue lại hoặc một cơ chế drain/reconciliation được thiết kế bền vững.

**12. Race KEEP:** Worker đọc outbox rỗng → op mới được chèn → `enqueueUniqueWork(KEEP)` bỏ yêu cầu vì Worker cũ chưa xong → Worker cũ kết thúc → op mới không còn Worker để gửi. Khắc phục bằng catch-up/re-enqueue đúng điều kiện, hoặc thiết kế APPEND_OR_REPLACE có coalescing để tạo lượt kiểm tra kế tiếp.

**13. Periodic:** không thể bảo đảm chạy đúng 08:00; periodic work có **khoảng lặp tối thiểu 15 phút** và chịu constraints/lịch OS. Dọn cache có thể được trì hoãn là phù hợp; báo thức đúng giờ thì không.

**14. Test cases:** lưu offline; chỉ chạy khi constraint phù hợp; 503 → retry và giữ outbox; timeout sau server xử lý vẫn dùng key cũ; 401 → cần xác thực; 409 → conflict; ACK op-2 khi op-3 đã lưu không ghi đè; process death sau commit trước enqueue; process death sau server ACK trước Room ACK; KEEP race; Compose vẫn nhập khi Worker RUNNING; periodic không được dùng làm đồng hồ chính xác.

**15. Ba sự kiện:** Room commit xác nhận dữ liệu **đã được lưu trên thiết bị**; WorkManager `ENQUEUED` chỉ xác nhận yêu cầu lên lịch; server ACK hợp lệ **được repository ghi nhận cho local revision mới nhất**, kết hợp outbox rỗng và không có issue, mới cho phép nói **đã đồng bộ**.

## 15. Checklist áp dụng cho dự án Android

Trước khi tích hợp WorkManager vào ứng dụng phát hành Google Play, kiểm tra:

- **Đúng loại công việc:** có thể trì hoãn, cần bền vững, không yêu cầu chính xác thời điểm; tránh dùng cho cập nhật UI tức thì.
- **Nguồn dữ liệu:** ghi note và outbox trong một transaction; không truyền payload lớn qua `WorkRequest.Data`.
- **Điều kiện chạy:** chọn CONNECTED/UNMETERED/charging theo nhu cầu thực, tránh ràng buộc quá chặt.
- **Chính sách enqueue:** unique work hợp lý, có catch-up cho race/commit-to-enqueue; không tạo vô hạn Worker.
- **WorkerFactory/DI:** constructor Worker được cấu hình đúng, đặc biệt khi có Hilt.
- **Result semantics:** lỗi tạm thời được retry, lỗi cần người dùng giải quyết được lưu Room; không làm mất ghi chú.
- **Idempotency:** mỗi operation có ID và snapshot bất biến, backend thực thi chống trùng khi retry.
- **ACK:** chỉ xóa đúng operation; không ghi đè bản local mới bởi response cũ.
- **UX:** màn soạn không khóa vì sync; nhãn lưu local khác với nhãn sync server.
- **Recovery:** process death, reboot, force-stop, đổi tài khoản và schema migration đều có kịch bản rõ.
- **Hiệu năng:** hạn chế số WorkRequest/chuỗi work, tránh polling dày, đo mức sử dụng mạng và pin khi thử nghiệm.
- **Kiểm thử:** unit test classification, Room transaction, WorkManager test utilities, fake network, Compose UI test và thử trên thiết bị thật.
- **Bảo mật:** log đã redact; không đưa token/note content nhạy cảm vào tag và input Data không cần thiết.
- **Quan sát:** theo dõi số pending operation và tình trạng sync bị kẹt, không dùng chỉ số WorkInfo SUCCEEDED thay cho dữ liệu nghiệp vụ.
- **Phát hành:** staged rollout và kiểm tra lỗi trên nhiều API level/điều kiện tiết kiệm pin; không lầm WorkManager với hệ thống báo thức.

## Ghi nhớ

**Chọn WorkManager khi công việc có thể trì hoãn nhưng cần được lên lịch bền vững qua vòng đời tiến trình**, đặc biệt khi phải chờ điều kiện như có mạng. Với ứng dụng ghi chú offline, người dùng lưu vào Room ngay; WorkManager xử lý outbox khi phù hợp, có retry/backoff và chính sách unique work.

**Không dùng WorkManager để thay coroutine UI, báo thức đúng giờ, hoặc một kết nối realtime liên tục.** Nó không bảo đảm thời điểm chạy chính xác và không tự tạo exactly-once cho backend. Giữ dữ liệu nghiệp vụ cùng operation ID trong Room, thiết kế idempotency phía server, cập nhật ACK có điều kiện và luôn cho người dùng tiếp tục soạn trong khi đồng bộ đang chờ.

### Tài liệu tham khảo chính thức

- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): tổng quan và loại tác vụ phù hợp.
- [Android Developers — Background tasks overview](https://developer.android.com/develop/background-work/background-tasks): so sánh các cơ chế background execution theo yêu cầu.
- [Android Developers — Get started with WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started): dependency, WorkRequest và Worker.
- [Android Developers — Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work): constraints, initial delay, one-time/periodic, expedited và backoff.
- [Android Developers — Manage work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work): unique work, WorkInfo và cancellation.
- [Android Developers — Observe WorkManager intermediate progress](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/observe): WorkInfo/progress và quan sát trạng thái.
- [Android Developers — Test WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing): test helper và kiểm tra constraints.
- [Android Developers — Long-running workers](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/long-running): foreground execution và các giới hạn nền.
- [Android Developers — Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first): Room là nguồn dữ liệu, queue, retry và sync offline.
- [Android Developers — Save data in a local database using Room](https://developer.android.com/training/data-storage/room): transaction, DAO, dữ liệu local và Flow.
- [Kotlin — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html): cancellation trong coroutine.
- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture): ViewModel, repository, state và tách UI/data layers.
