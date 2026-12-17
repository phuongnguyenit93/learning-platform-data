# Phân biệt tác vụ trong tiến trình với công việc nền do hệ điều hành điều phối

Một tác vụ **bất đồng bộ** không tự động trở thành công việc có thể sống sót sau khi ứng dụng bị hệ điều hành kết thúc. Khi người dùng nhấn **Lưu công việc**, ứng dụng có thể ghi vào cơ sở dữ liệu trên thiết bị bằng Kotlin coroutine hoặc Swift `Task`. Khi mạng trở lại, ứng dụng cần **đồng bộ hàng đợi đã lưu** mà không buộc người dùng giữ màn hình mở. Hai yêu cầu này khác nhau về owner, vòng đời, chính sách retry và sự hỗ trợ của hệ điều hành.

Trên Android, `WorkManager` cung cấp cơ chế lập lịch công việc có thể trì hoãn và cần được thực hiện đáng tin cậy theo điều kiện; nhưng một `Worker` vẫn thực thi code **trong tiến trình ứng dụng được hệ thống khởi chạy khi phù hợp**. Trên iOS, `BGTaskScheduler` cho phép đăng ký một số loại cơ hội xử lý nền do hệ thống quyết định; nó **không phải lời hứa chạy đúng giờ hay chạy tất cả công việc đã xếp hàng**. Với truyền tệp, iOS còn có `URLSession` với cấu hình nền, có cơ chế riêng cho việc tiếp tục transfer khi ứng dụng không hoạt động.

Bài thuộc chương **Đồng thời và bất đồng bộ** trong mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng trên Android/iOS, làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và cân nhắc giải pháp đa nền tảng. Mục tiêu là chọn **cơ chế thực thi đúng với cam kết nghiệp vụ**, không chọn công cụ chỉ vì tên của nó có chữ “background” hoặc “async”.

**Nguyên tắc trọng tâm:** dữ liệu nghiệp vụ và trạng thái cần khôi phục phải được **ghi bền vững trước**, rồi hệ thống nền có thể được yêu cầu xử lý chúng khi đủ điều kiện. Không giữ dữ liệu duy nhất trong coroutine/Task, timer, singleton hoặc callback chờ “chạy xong khi người dùng thoát app”.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **concurrency**, **asynchrony**, **thread**, **task**, **process**, **app lifecycle** và **OS-scheduled work**.
2. Nhận biết tác vụ nào chỉ cần sống trong màn hình/tiến trình và công việc nào cần được **lưu và có cơ hội chạy lại** sau thay đổi vòng đời.
3. Sử dụng Android `lifecycleScope`/`viewModelScope` cho tác vụ UI và `WorkManager` cho công việc trì hoãn có thể khôi phục.
4. Phân biệt Android `WorkManager`, foreground service, cơ chế transfer và những trường hợp ngoại lệ đòi hỏi tương tác người dùng.
5. Sử dụng Swift concurrency `Task` cho công việc gắn owner; nhận biết giới hạn, cấu hình và hoàn tất tác vụ nền với iOS `BGTaskScheduler`.
6. Phân biệt iOS background `URLSession` với một network request thông thường và với `BGProcessingTask`.
7. Thiết kế hàng đợi đồng bộ ngoại tuyến có **idempotency, retry, cancellation, account isolation, constraint** và trạng thái quan sát được.
8. Kiểm thử app background, rotation, process death, force-stop/force-quit, mất mạng, giới hạn pin và thao tác lặp mà không suy diễn kết quả.

## 2. Tình huống xuyên suốt: Nhật ký công việc ngoại tuyến

Ứng dụng **Nhật ký công việc** cho phép nhân viên hiện trường ghi báo cáo và ảnh dù không có mạng. Ví dụ có ba công việc:

| ID | Nội dung | Trạng thái dữ liệu local | Việc cần làm khi mạng sẵn sàng |
|---|---|---|---|
| `CV-101` | Gọi khách hàng | Đã lưu trên thiết bị | Gửi cập nhật tiêu đề |
| `CV-102` | Gửi báo cáo | Đã lưu, có ảnh chờ tải | Upload ảnh rồi cập nhật metadata |
| `CV-103` | Kiểm tra thiết bị | Đã sửa khi offline | Đồng bộ bản sửa, xử lý revision |

Các yêu cầu của sản phẩm:

- Người dùng bấm **Lưu** phải được xác nhận khi **local transaction thực sự hoàn tất**, không phải khi đã tạo một coroutine.
- Khi app bị chuyển nền, dữ liệu đã lưu không mất; công việc gửi server có thể được tiếp tục **khi hệ điều hành cho phép**.
- Tắt mạng, mất kết nối giữa upload hoặc server trả lỗi tạm thời không được biến bản ghi thành “Đã đồng bộ”.
- Khi người dùng mở app lại, trạng thái `pending`/`failed-retryable`/`synced` phải đọc được từ nơi lưu bền vững.
- Thao tác thử lại và callback giao tiếp trùng không được làm server tạo hai công việc hoặc hai ảnh.
- Khi đăng xuất hoặc đổi tài khoản, không được gửi hàng đợi của tài khoản A bằng credential của tài khoản B.

**Điều không được cam kết:** “Bấm Lưu rồi đóng app, Android và iOS đều chắc chắn đồng bộ trong 30 giây”. Hệ điều hành có quyền trì hoãn hoặc ngừng công việc; chế độ tiết kiệm pin, kết nối, quyền, chính sách nền, force-stop/force-quit và tình trạng thiết bị đều có thể thay đổi thời điểm thực thi.

## 3. Từ vựng: bất đồng bộ, đồng thời và công việc nền

| Thuật ngữ | Ý nghĩa | Điều **không** được suy ra |
|---|---|---|
| **Asynchronous operation** | Caller không bị buộc chờ đồng bộ đến khi hoạt động hoàn tất; có callback/await | Không đồng nghĩa hoạt động được lưu lâu dài |
| **Concurrent tasks** | Nhiều công việc có tiến độ đan xen, có thể chạy song song tùy scheduler | Không đồng nghĩa chạy trên nhiều thread |
| **Main thread / main actor** | Nơi quản lý UI và các state có ràng buộc tương ứng | Không nên làm decode/IO nặng hoặc block chờ |
| **Coroutine / Swift Task** | Đơn vị công việc bất đồng bộ, có context hoặc owner/cancellation | Không tự sống sót khi app process bị kill |
| **Application process** | Tiến trình chứa code, bộ nhớ, executor và nhiều tài nguyên của app | Không được đảm bảo sống liên tục khi app vào nền |
| **App lifecycle** | Trạng thái UI/scene/Activity và process thay đổi | Không phải lịch thực thi công việc nền |
| **Persistent work request** | Yêu cầu làm việc được lưu/điều phối để có thể khôi phục, tùy API | Không phải giao dịch nghiệp vụ hoặc cam kết exactly-once |
| **OS-scheduled background work** | Hệ điều hành quyết định điều kiện/thời điểm cho một số công việc | Không có nghĩa “OS chạy code tùy ý thay app” |
| **Background transfer** | Hệ thống có cơ chế riêng cho truyền tải file khi app không hoạt động | Không thay thế đồng bộ database hoặc quyền backend |
| **Idempotency** | Cùng một yêu cầu lặp lại không gây thêm hiệu ứng nghiệp vụ | Không do scheduler tự bảo đảm |

### 3.1. Ba lớp phải thiết kế độc lập

```mermaid
flowchart TD
    UI["UI: người dùng nhấn Lưu"] --> SAVE["Use case: validate + local transaction"]
    SAVE --> DB["Database: work item + pending operations"]
    DB --> SCHEDULE["Yêu cầu hệ thống lập lịch khi thích hợp"]
    SCHEDULE --> ANDROID["Android: WorkManager / cơ chế phù hợp"]
    SCHEDULE --> IOS["iOS: BGTaskScheduler / background URLSession"]
    ANDROID --> EXEC["Ứng dụng được cho chạy code hoặc transfer"]
    IOS --> EXEC
    EXEC --> API["Backend: xác thực + idempotency"]
    API --> DB
    DB --> UI
```

**Sơ đồ logic:** đường từ scheduler tới executor biểu thị cơ hội thực hiện, **không biểu thị lịch chắc chắn**. Trạng thái trong database mới là nguồn để khôi phục. Với iOS background `URLSession`, transfer có thể do hệ thống quản lý ngoài process ứng dụng, sau đó ứng dụng nhận sự kiện để cập nhật database khi được phép chạy.

### 3.2. Định nghĩa rõ “ở nền”

- **Màn hình khác hiện ra:** một Fragment/SwiftUI View có thể biến mất nhưng app vẫn ở foreground. Task thuộc màn hình nên được hủy khi không còn cần.
- **Ứng dụng chuyển background:** process có thể còn sống một thời gian hoặc bị đình chỉ; không bảo đảm mọi coroutine/Task tiếp tục chạy đến khi xong.
- **Process bị hệ thống kết thúc:** các biến, singleton, callback và coroutine/Task cũ biến mất. Cơ chế có persistence phải tái tạo worker/trạng thái mới.
- **Người dùng force-stop (Android) / force-quit (iOS):** có chính sách nền riêng, thường hạn chế việc tự động khởi chạy lại app. Không mô tả như một tình huống tương đương process death thông thường.
- **Thiết bị khởi động lại:** persistence của dữ liệu và khả năng reschedule tùy cơ chế/điều kiện; không giả định mỗi app được phép chạy ngay khi boot.

## 4. So sánh nhanh các lựa chọn trên Android và iOS

| Nhu cầu | Android gợi ý | iOS gợi ý | Điều kiện/giới hạn |
|---|---|---|---|
| Đổi filter, tìm kiếm, load màn hình | Coroutine ở `viewModelScope` hoặc collector theo lifecycle | SwiftUI `.task(id:)` / structured concurrency | Dừng khi owner không còn cần; không durable |
| Đọc/ghi local nhanh theo thao tác UI | Coroutine hoặc API async; commit transaction | `async/await`, actor/repository | Nghiệp vụ lưu phải commit trước khi báo thành công |
| Đồng bộ dữ liệu có thể trì hoãn, retry sau process death | `WorkManager` với pending queue | `BGAppRefreshTask`/`BGProcessingTask` khi phù hợp + pending queue | Android và iOS **không có cùng lời hứa về thời điểm/tần suất** |
| Upload/download file lớn khi app nền | WorkManager hoặc cơ chế user-initiated transfer/foreground service phù hợp Android version | Background `URLSession` | Đặc biệt khác cơ chế, yêu cầu file/tiến trình và giới hạn nền |
| Tác vụ trực tiếp người dùng đang quan sát, cần tiến độ liên tục | Foreground service hoặc API chuyển tải phù hợp chính sách Android | API nền theo danh mục được iOS cho phép; hoặc thực hiện khi foreground | Không thể dùng background mode tùy ý để chạy mã vô hạn |
| Poll mỗi 5 giây khi app đóng | **Không** coi WorkManager là timer chính xác | **Không** coi BGTaskScheduler là timer chính xác | Nên chuyển sang push/server-side hoặc thiết kế eventual consistency |
| Hoạt động nền cần camera/location | API dành riêng cho tính năng và quyền; foreground service type khi bắt buộc | Background modes cụ thể và quyền phù hợp | Có nhiều hạn chế, cần kiểm chứng chính sách nền tảng |
| Công việc bắt buộc exactly-once phía server | API có idempotency key + transaction | Tương tự | Scheduler không thể tự xử lý mất kết nối sau ACK |

**Lưu ý chọn công nghệ:** WorkManager, BGTaskScheduler và background URLSession **không phải ba tên tương đương** của một service. Chúng giải quyết các lớp bài toán khác nhau và có ràng buộc phát hành/phần cứng khác nhau.

## 5. Cây quyết định: task nào cần chạy đến lúc nào?

Trước khi viết một coroutine hoặc đăng ký BGTask, trả lời:

1. **Công việc có cần tiếp tục nếu màn hình bị đóng?** Nếu không, gắn với owner UI và hủy đúng lúc.
2. **Có cần tiếp tục dù app process bị thu hồi?** Nếu có, lưu dữ liệu/intent bền vững; chọn API scheduling/transfer tương ứng.
3. **Kết quả có cần ngay khi người dùng đang chờ?** Nếu có, thực hiện trực tiếp qua async API khi foreground, có loading/cancel/error; đừng xếp vào scheduler không có SLA thời gian.
4. **Có truyền tệp không?** Nếu có, xác định tải lên/tải xuống, kích thước, resume, môi trường mạng và API transfer riêng.
5. **Có cần mạng/sạc/battery condition?** Gắn constraints hoặc kiểm tra trước khi thực hiện; coi chúng là điều kiện, không phải bảo đảm hệ thống sẽ chạy lập tức.
6. **Nếu chạy lại hai lần có nguy hiểm không?** Thiết kế idempotency key/revision/transaction trước khi cho retry.
7. **Nếu user đổi tài khoản thì sao?** Tách queue theo account, kiểm tra session trước mọi request, không truyền secrets trong work input.
8. **Nếu app không được cấp background execution thì UX ra sao?** Phải có fallback và trạng thái `pending` trung thực.

### Bảng ví dụ lựa chọn

| Hành động của người dùng | Owner hợp lý | Cơ chế |
|---|---|---|
| Nhập từ khóa tìm công việc | ViewModel/screen | Debounced coroutine/Swift Task, hủy kết quả cũ |
| Mở chi tiết CV-103 | Screen owner | Async read local, hủy request UI khi rời |
| Nhấn Lưu ghi chú | Use case/repository | Transaction local bền vững; callback hoàn thành rõ |
| Đồng bộ CV-101 sau offline | Hàng đợi nghiệp vụ + hạ tầng scheduling | WorkManager/BGTask theo nền tảng; retry/idempotency |
| Tải ảnh CV-102 lớn | Transfer owner và bản ghi local | Android transfer API phù hợp, iOS background URLSession nếu cần |
| Hiển thị tiến độ upload | UI quan sát repository/transfer state | Không để progress UI sở hữu duy nhất transfer |
| Dùng camera chụp ảnh hiện trường | UI + camera lifecycle/permission | Session phần cứng theo quyền và vòng đời; không biến thành periodic worker |

## 6. Android: coroutine trong tiến trình gắn với owner

`viewModelScope` và `lifecycleScope` rất hữu ích cho công việc bất đồng bộ **khi tiến trình còn sống**. Chúng không tự lưu một yêu cầu chạy lại sau process death.

### 6.1. ViewModel tìm kiếm: hủy công việc cũ khi input thay đổi

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

interface TaskSearchRepository {
    suspend fun searchLocal(query: String): List<String>
}

class TaskSearchViewModel(
    private val repository: TaskSearchRepository
) : ViewModel() {
    private var searchJob: Job? = null

    fun onQueryChanged(raw: String, onResult: (List<String>) -> Unit) {
        searchJob?.cancel()
        searchJob = viewModelScope.launch {
            try {
                delay(250) // Debounce demo; chặn truy vấn từng phím.
                val items = repository.searchLocal(raw)
                onResult(items)
            } catch (cancelled: CancellationException) {
                throw cancelled
            }
        }
    }
}
```

**Ý nghĩa:** khi nhập tiếp, job cũ được yêu cầu hủy và không nên cập nhật kết quả đã lỗi thời. `viewModelScope` bị hủy khi ViewModel được clear; nó thường sống qua thay đổi cấu hình nếu cùng ViewModel owner, **không sống qua process death**. Trong app thực tế, thay callback UI bằng `StateFlow` của ViewModel, kiểm tra kết quả đến muộn và quản lý lỗi khác `CancellationException`. Repository phải hợp tác cancellation; nếu thư viện bên dưới không hủy được, so sánh revision/query ID trước khi phát kết quả.

**Không dùng `GlobalScope.launch` làm “công việc nền bền vững”.** Global coroutine không có owner hợp lý, khó dọn và vẫn biến mất khi tiến trình bị kết thúc.

### 6.2. Collector theo vòng đời view

Một Fragment cập nhật ViewBinding nên collect theo **view lifecycle**:

```kotlin
val owner = viewLifecycleOwner
owner.lifecycleScope.launch {
    owner.repeatOnLifecycle(Lifecycle.State.STARTED) {
        viewModel.uiState.collect { state ->
            binding.statusText.text = state.statusLabel
        }
    }
}
```

Code là ví dụ trong `Fragment.onViewCreated`, giả định `binding` chỉ sống tới `onDestroyView` và có `uiState`/`statusLabel`. Khi view không còn STARTED, việc collect UI được hủy và tái khởi động theo lifecycle khi cần. Một UI collector dừng **không làm mất** hàng đợi sync trong database. Tách logic hiển thị khỏi work scheduler.

### 6.3. Cancellation là yêu cầu hợp tác

Kotlin coroutine cancellation là **cooperative**:

- Những suspension function phù hợp như `delay` thường kiểm tra cancellation và ném `CancellationException`.
- Code decode ảnh, vòng lặp CPU hoặc I/O blocking tự viết phải có điểm kiểm tra hoặc API hỗ trợ hủy.
- Không bắt `Exception` rồi nuốt `CancellationException` và coi job đã thành công.
- Hủy UI task không tự rollback một request server đã nhận; nếu kết quả có thể đã được ghi, phải dựa vào idempotency/transaction để reconcile.
- Không bắt đầu một transaction ghi dữ liệu quan trọng rồi dựa vào `onDestroyView` để quyết định có commit hay không.

Một task thuộc màn hình thường **được phép dừng**; một dữ liệu đã được người dùng lưu lại thì **phải tồn tại độc lập** với việc task UI bị dừng.

## 7. Android WorkManager: lập lịch công việc có thể khôi phục

`WorkManager` phù hợp với **deferrable persistent work**: yêu cầu được lưu để hệ thống có thể thực hiện theo constraints và chính sách của Android. Dưới nền, WorkManager có thể dùng các scheduler như `JobScheduler`. Code `CoroutineWorker.doWork()` **vẫn chạy trong tiến trình của ứng dụng**, tiến trình có thể được khởi động khi đến lượt; không có một luồng Kotlin bất tử bên ngoài process.

### 7.1. Đặc điểm cần nhớ

| Thuộc tính | Ý nghĩa |
|---|---|
| WorkRequest được lưu | Có thể khôi phục yêu cầu sau khi process bị hệ thống kết thúc trong phạm vi hỗ trợ |
| Constraints | Chờ điều kiện như có kết nối mạng; không bảo đảm mạng đủ nhanh hay server khả dụng |
| One-time work | Có thể chạy khi điều kiện cho phép, nhưng không có thời điểm hoàn tất cố định |
| Periodic work | Có chu kỳ tối thiểu/hạn chế và khoảng chạy linh hoạt; **không phải timer 5 phút chính xác** |
| Retry/backoff | Công việc có thể chạy lại; phải idempotent |
| Unique work | Giúp phối hợp công việc trùng tên; **không thay thế** queue nghiệp vụ |
| Stopping/cancellation | Worker có thể bị dừng khi điều kiện đổi, hết ngân sách hoặc user/app hủy |
| Force-stop/hạn chế nhà sản xuất | Có thể ngừng việc tự khởi chạy đến khi app mở lại hoặc theo chính sách thiết bị |

Nếu người dùng bấm Lưu, **ghi vào Room trước**, rồi enqueue WorkManager để đồng bộ; nếu quá trình enqueue thất bại, dữ liệu vẫn tồn tại trong queue và có thể được scheduler thử lại khi app mở hoặc trigger phù hợp.

### 7.2. Ghi dữ liệu và outbox trong một transaction

Giả định repository có hai bảng: `tasks` và `pending_operations`. Một transaction local nên làm hai việc **cùng nhau**:

```text
BEGIN LOCAL TRANSACTION
  UPSERT task CV-103 với revision mới, trạng thái "saved_local"
  INSERT pending_operation:
    operationId = "op-103-r7"    (ví dụ)
    accountId = activeAccount
    taskId = "CV-103"
    revision = 7
    type = "UPSERT_TASK"
    state = "pending"
COMMIT
→ UI: "Đã lưu trên thiết bị; chờ đồng bộ"
→ Scheduler: yêu cầu xử lý pending khi mạng sẵn sàng
```

Nếu transaction fail, **không** hiển thị đã lưu và không enqueue một operation không có nguồn dữ liệu hợp lệ. Nếu DB commit thành công nhưng app crash trước khi enqueue, một **bước reconcile/schedule lại** ở lần mở sau hoặc cơ chế khác được thiết kế sẽ đọc pending queue và gửi yêu cầu lại. Vì thế WorkManager **không phải nguồn chân lý của công việc người dùng**.

### 7.3. Enqueue work có mạng

```kotlin
import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import java.util.concurrent.TimeUnit

fun schedulePendingSync(context: Context) {
    val constraints = Constraints.Builder()
        .setRequiredNetworkType(NetworkType.CONNECTED)
        .build()

    val request = OneTimeWorkRequestBuilder<SyncPendingWorker>()
        .setConstraints(constraints)
        .setBackoffCriteria(
            BackoffPolicy.EXPONENTIAL,
            30,
            TimeUnit.SECONDS
        )
        .build()

    WorkManager.getInstance(context).enqueueUniqueWork(
        "pending-sync",  // Ví dụ cho app chỉ có một account hoạt động.
        ExistingWorkPolicy.KEEP,
        request
    )
}
```

**Chú thích:**

- `CONNECTED` chỉ có nghĩa thiết bị có kết nối theo điều kiện của hệ thống; backend vẫn có thể lỗi, mạng bị captive portal hoặc token hết hạn.
- Backoff 30 giây là cấu hình **cho lần retry sau khi worker báo `Result.retry()`**, không phải bảo đảm chạy đúng sau 30 giây.
- `KEEP` không enqueue request mới khi unique work cùng tên chưa kết thúc. Nếu có **mục pending mới xuất hiện khi worker vừa gần hoàn tất**, cần cơ chế quét lại/đánh thức từ mỗi local commit và xử lý race; **không mặc định KEEP đồng nghĩa mọi item mới đều được xử lý**.
- Trong app đa tài khoản, name và queue cần cách ly theo account; không đặt access token trong `InputData` hay log, và phải xác minh account khi worker thật sự chạy.

### 7.4. Worker đọc queue bền vững, không đọc state của Activity

Ví dụ về một `CoroutineWorker` dùng service do app cung cấp:

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.ensureActive
import java.io.IOException
import kotlin.coroutines.coroutineContext

data class PendingChange(
    val operationId: String,
    val accountId: String,
    val revision: Long,
    val payload: String
)

sealed interface UploadOutcome {
    data object Accepted : UploadOutcome
    data object RetryableFailure : UploadOutcome
    data object PermanentFailure : UploadOutcome
}

interface PendingSyncRepository {
    suspend fun pendingBatch(maxItems: Int): List<PendingChange>
    suspend fun upload(change: PendingChange): UploadOutcome
    suspend fun markSynced(operationId: String, revision: Long)
    suspend fun markBlocked(operationId: String, reason: String)
}

interface PendingSyncServicesOwner {
    val pendingSyncRepository: PendingSyncRepository
}

class SyncPendingWorker(
    appContext: Context,
    params: WorkerParameters
) : CoroutineWorker(appContext, params) {
    override suspend fun doWork(): Result {
        val services = applicationContext as PendingSyncServicesOwner
        val repository = services.pendingSyncRepository
        return try {
            val batch = repository.pendingBatch(maxItems = 20)
            for (change in batch) {
                coroutineContext.ensureActive()
                when (repository.upload(change)) {
                    UploadOutcome.Accepted ->
                        repository.markSynced(
                            change.operationId, change.revision
                        )
                    UploadOutcome.RetryableFailure ->
                        return Result.retry()
                    UploadOutcome.PermanentFailure ->
                        repository.markBlocked(
                            change.operationId, "Cần xử lý thủ công"
                        )
                }
            }
            Result.success()
        } catch (network: IOException) {
            Result.retry()
        }
    }
}
```

Mẫu này cố tình chỉ dùng batch 20 mục và **không có implementation HTTP/Room**. Dự án thật cần cung cấp `PendingSyncServicesOwner` qua Application/service locator hoặc dùng dependency injection cùng `WorkerFactory` thích hợp. `sealed interface` và `data object` cần phiên bản Kotlin tương ứng (`data object` từ Kotlin 1.9); có thể thay `data object` bằng `object` với project cũ. Cần mapping lỗi chi tiết hơn: 401/403, 409 conflict, 429 với backoff, timeout, 5xx, lỗi schema và idempotency.

**Các giới hạn quan trọng:**

1. Không bắt toàn bộ `Exception` rồi trả `Result.retry()`, vì như vậy có thể nuốt `CancellationException` và che bug lập trình. Code chỉ minh họa lỗi mạng thuộc `IOException`.
2. Mỗi operation phải có **idempotency key** ổn định phía server. Trường `operationId` có thể dùng như key **theo hợp đồng backend**, nhưng ví dụ `upload` chưa triển khai HTTP header.
3. `markSynced(operationId, revision)` phải cập nhật có điều kiện theo revision. Nếu người dùng sửa cùng task phiên bản mới trong khi worker gửi bản cũ, không được đánh dấu revision mới là synced.
4. Batch hữu hạn có thể còn pending; cần thêm lần chạy hoặc vòng lặp có giới hạn phù hợp với ngân sách thực thi. Worker trả `Result.success()` **chỉ** khép request hiện tại, không chứng minh toàn bộ queue mãi mãi rỗng.
5. Worker có thể bị dừng giữa lúc backend đã nhận và local chưa ghi ACK. **Được phép gửi lại**; backend phải loại trùng theo operation ID/idempotency key.
6. Không chứa Activity/Fragment/Compose state trong Worker. Nó nhận `applicationContext` và truy cập dữ liệu qua service/repository có owner độc lập UI.

### 7.5. Trạng thái WorkManager khác trạng thái sync của từng mục

`WorkInfo.State.SUCCEEDED` nghĩa là **WorkRequest đó** hoàn tất theo result worker; nó không tự chứng minh “tất cả công việc của người dùng đã được đồng bộ”. Ngược lại, work bị `CANCELLED` cũng không tự có nghĩa local data bị xóa.

Thiết kế UI theo repository:

| WorkInfo | Trạng thái bản ghi | Điều nên hiển thị |
|---|---|---|
| ENQUEUED, đang chờ mạng | Pending | “Đã lưu trên thiết bị · Chờ đồng bộ” |
| RUNNING | Uploading | “Đang đồng bộ”, có tiến độ nếu đo được |
| RETRY theo backoff | Pending hoặc RetryableError | “Tạm gián đoạn · Sẽ thử lại” |
| SUCCEEDED | Một số operation còn pending do race/batch | Vẫn phải nhìn bảng pending để quyết định |
| FAILED | Một số operation không thể tự hoàn tất | Cho xem lỗi và thao tác phù hợp |
| CANCELLED | Data đã commit vẫn còn | Giữ dữ liệu, xác định nguyên nhân hủy |

Không giả định WorkManager cung cấp SLA nhanh hoặc đảm bảo công việc “chỉ chạy đúng một lần”. Mục tiêu thường là **eventual processing** theo điều kiện, còn exactly-once **effect** do idempotency và thiết kế transaction quyết định.

## 8. Android: khi nào cần Foreground Service hoặc API chuyên biệt?

Một số tác vụ **người dùng đang trực tiếp quan tâm**, chẳng hạn ghi âm đang chạy, điều hướng định vị hoặc transfer lớn được user khởi tạo, không phù hợp khi chuyển toàn bộ thành một worker định kỳ và giấu mọi tiến độ. Android có **foreground service** và các API chuyển tải/JobScheduler chuyên biệt, nhưng chúng có **ràng buộc về loại service, quyền, thời điểm được khởi chạy, thông báo và giới hạn runtime** tùy phiên bản Android/target SDK.

| Cơ chế | Khi xem xét | Cảnh báo |
|---|---|---|
| **Coroutine UI** | Tác vụ chỉ cần khi người dùng đang ở màn hình, có thể hủy | Không bảo đảm chạy sau process death |
| **WorkManager** | Deferred/retry/persistent, có constraints | Không bảo đảm tức thời; có giới hạn thời gian/điều kiện |
| **Foreground service** | Công việc người dùng nhận biết rõ, cần thực thi foreground theo trường hợp được hệ thống cho phép | Không phải “bật lên để né giới hạn nền”; cần đúng service type/permission/notification |
| **User-initiated data transfer API** | Transfer thực sự do người dùng khởi tạo, phù hợp phiên bản Android hỗ trợ | Có điều kiện riêng, không phải thay thế mọi background job |
| **DownloadManager / nền tảng transfer** | Tải tệp phù hợp API và quản lý tải của hệ thống | Kiểm tra quyền lưu trữ, file lifecycle và thông báo |
| **AlarmManager/exact alarm** | Thời điểm chính xác khi thực sự có lý do hợp lệ | Chính sách/permission riêng, không dùng cho sync định kỳ tùy ý |

**Điểm cần xác minh trước khi phát hành:** các hạn chế mới về foreground services và chính sách Android thay đổi theo OS/target SDK; không khai báo loại service không tương ứng nghiệp vụ chỉ để duy trì process. Một `Worker` chạy dài có thể liên quan cơ chế foreground execution của WorkManager trong những điều kiện cho phép; điều đó vẫn phải tuân thủ giới hạn hệ thống và không biến nó thành thread bất tử.

Với notification tiến độ, cần xử lý permission thông báo và quy tắc hiển thị theo phiên bản Android. Permission được cấp **không thay thế authorization** để gửi một công việc thuộc tài khoản hiện hành.

## 9. Android: lifecycle, Doze và retry đúng lỗi

### 9.1. Tình huống hệ thống ảnh hưởng đến lịch

- **Doze/App Standby:** có thể trì hoãn network và job; đừng dùng test foreground để suy thời điểm khi thiết bị idle.
- **Battery saver và mạng metered:** có thể làm điều kiện thay đổi hoặc worker chạy muộn; chọn constraints theo nghiệp vụ, nhưng quá chặt có thể khiến công việc chờ lâu.
- **Hết không gian lưu trữ:** transaction local hoặc work persistence có thể thất bại; không thông báo đã lưu khi chưa commit.
- **Process bị kill:** worker có thể được chạy lại sau theo cơ chế hỗ trợ; đừng dựa vào object còn trong RAM.
- **Force-stop:** khác với process bị hệ thống thu hồi; công việc thường không được tự khởi chạy như bình thường cho tới khi app được mở hoặc điều kiện cho phép.
- **Thay đổi tài khoản:** cần xác thực lại identity/credential ở thời điểm worker chạy, không dùng credential đã cache tùy tiện từ lúc enqueue.

### 9.2. Phân loại kết quả trước khi retry

| Kết quả | Ví dụ | Xử lý gợi ý |
|---|---|---|
| **Thành công có ACK** | Server ghi nhận operation ID/revision | Cập nhật local `synced` có điều kiện |
| **Lỗi tạm thời** | Timeout, HTTP 503, network disconnected | Giữ pending, retry có backoff và giới hạn phù hợp |
| **Rate limiting** | HTTP 429 | Tôn trọng policy/Retry-After nếu giao thức hỗ trợ |
| **Auth không hợp lệ** | 401 hoặc token hết hạn | Dừng gửi bằng token cũ; refresh/reauth theo chính sách |
| **Không đủ quyền** | 403 theo API tương ứng | Không retry mù quáng, đánh dấu cần xử lý |
| **Conflict** | Revision không còn hiện hành | Resolve xung đột theo nghiệp vụ, không overwrite lặng lẽ |
| **Dữ liệu sai schema** | 400/422 theo API | Giữ bản local, báo lỗi không thể tự retry đến vô hạn |
| **User hủy** | Hủy upload, đăng xuất | Hủy work/transfer theo hợp đồng; giữ hoặc xóa dữ liệu theo policy |

Các mã HTTP ở đây là ví dụ thường gặp; cần đối chiếu **hợp đồng API thực tế**. Hệ thống phải chống retry storm, dùng idempotency và giám sát các operation bị mắc kẹt.

## 10. iOS: Swift concurrency chỉ sống theo owner

Trong SwiftUI, modifier `.task(id:)` giúp liên kết một tác vụ bất đồng bộ với sự hiện diện/identity của View. Khi View không còn cần hoặc ID thay đổi, hệ thống có thể **hủy Task gắn với View**. Đây là công cụ cho UI; không phải cơ chế lên lịch nền bền vững.

### 10.1. Tải chi tiết khi màn hình còn tồn tại

```swift
import SwiftUI

protocol TaskReading: Sendable {
    func title(for id: String) async throws -> String
}

struct TaskDetailView: View {
    let taskID: String
    let repository: any TaskReading

    @State private var title = "Đang tải..."
    @State private var errorText: String?

    var body: some View {
        VStack(alignment: .leading) {
            Text(title)
            if let errorText {
                Text(errorText)
            }
        }
        .task(id: taskID) {
            do {
                let value = try await repository.title(for: taskID)
                guard !Task.isCancelled else { return }
                title = value
                errorText = nil
            } catch is CancellationError {
                // Task gắn View/ID đã bị hủy; không báo lỗi giả.
            } catch {
                guard !Task.isCancelled else { return }
                errorText = "Không tải được công việc"
            }
        }
    }
}
```

Trong app thật, repository thực hiện I/O không block main actor và phải tương thích chính sách Swift concurrency/Sendable của dự án. Ví dụ chưa triển khai data persistence hoặc authorization. Khi người dùng rời màn hình, `Task` có thể bị hủy, nhưng **request đã đến server có thể vẫn được xử lý**; không giả định hủy là rollback.

### 10.2. Các phạm vi Task

| Cơ chế Swift | Phạm vi/cách dùng | Điều cần tránh |
|---|---|---|
| `.task { ... }` / `.task(id:)` | Công việc phục vụ View, tự quản lý theo vòng đời View | Dùng để giữ upload quan trọng sau khi View biến mất |
| `Task { ... }` | Tạo Task trong ngữ cảnh hiện tại; cần owner giữ và hủy khi thích hợp | Tạo trong `body` hoặc không xác định owner |
| `async let` / task group | Structured concurrency trong một tác vụ cha | Giữ các tác vụ con chạy vô hạn sau khi không cần |
| `Task.detached` | Công việc detached khỏi task hiện tại | Không tự kế thừa cancellation/actor context như tác vụ có cấu trúc |
| `MainActor` | Bảo vệ state UI theo actor isolation | Chạy CPU-heavy decode trên main actor |
| `BGTaskScheduler` | Cơ hội chạy nền do iOS quyết định | Coi là `Task` có lịch chạy chính xác |
| Background `URLSession` | Chuyển file do hệ thống quản lý khi app không hoạt động | Coi tương đương mọi request `URLSession.shared` |

**Cancellation trong Swift cũng cần hợp tác:** `Task.cancel()` đánh dấu hủy; các API hỗ trợ cancellation có thể ném `CancellationError`, nhưng code đồng bộ nặng hoặc thư viện không hỗ trợ vẫn có thể tiếp tục. Kiểm tra `Task.isCancelled`/`Task.checkCancellation()` tại điểm cần thiết; quản lý kết quả đến muộn trước khi cập nhật UI.

## 11. iOS BGTaskScheduler: cơ hội chạy nền có giới hạn

iOS cho phép ứng dụng **đăng ký và gửi yêu cầu** một số loại tác vụ nền. Hệ điều hành chọn khi nào chạy dựa vào tình trạng thiết bị, việc sử dụng app, nguồn điện, mạng và chính sách hệ thống. **Không có SLA chính xác** và không nên thiết kế để bảo đảm “mỗi 15 phút gọi API một lần”.

### 11.1. Hai loại thường gặp

| Loại | Mục tiêu | Điểm cần nhớ |
|---|---|---|
| `BGAppRefreshTask` | Làm mới một lượng thông tin nhỏ, phù hợp với chu kỳ sử dụng app | Hệ thống tự quyết định thời điểm và thời lượng cho phép |
| `BGProcessingTask` | Công việc tốn thời gian/tài nguyên hơn khi được cho phép | Có thể yêu cầu network/power phù hợp, vẫn bị scheduler/expiration giới hạn |

Các API/khả năng bổ sung có thể xuất hiện theo phiên bản iOS mới, nhưng phải đối chiếu deployment target, background modes và loại công việc thực tế. **Không dùng BGTaskScheduler như cơ chế ép iOS chạy bất kỳ mã nào liên tục trong nền**.

### 11.2. Chuẩn bị đăng ký và cấu hình

Một app dùng BGTaskScheduler cần:

1. Định nghĩa identifier ổn định, chẳng hạn `com.example.fieldnotes.refresh`.
2. Đăng ký launch handler **sớm trong vòng đời khởi động app** với `BGTaskScheduler.shared.register(...)`.
3. Thêm identifier vào `BGTaskSchedulerPermittedIdentifiers` của `Info.plist` và bật background capability/mode phù hợp loại tác vụ, theo hướng dẫn của deployment target. Với các loại trong bài, thường cần **Background fetch** cho app refresh và **Background processing** cho BG processing; xác minh cấu hình tương ứng trong Xcode và bản phát hành.
4. Lưu dữ liệu pending trong repository trước khi schedule.
5. Gửi `BGAppRefreshTaskRequest` hoặc `BGProcessingTaskRequest` với các thuộc tính phù hợp.
6. Khi task được giao, đặt `expirationHandler`, thực hiện công việc có giới hạn và gọi `setTaskCompleted(success:)` theo hợp đồng khi hoàn thành.
7. Nếu chưa chạy hoặc bị dừng, dữ liệu phải còn và có phương án schedule/làm mới trong lần sau.

Chỉ bật background mode có lý do nghiệp vụ, không khai báo hàng loạt mode để mong app sống lâu. Đặc biệt, `earliestBeginDate` **là thời điểm sớm nhất có thể xem xét**, không phải lịch hẹn OS bắt buộc thực thi.

### 11.3. Khung code đăng ký và yêu cầu refresh

```swift
import BackgroundTasks
import Foundation

let refreshIdentifier = "com.example.fieldnotes.refresh"

func registerRefreshHandler(
    handle: @escaping (BGAppRefreshTask) -> Void
) -> Bool {
    BGTaskScheduler.shared.register(
        forTaskWithIdentifier: refreshIdentifier,
        using: nil
    ) { task in
        guard let refresh = task as? BGAppRefreshTask else {
            task.setTaskCompleted(success: false)
            return
        }
        handle(refresh)
    }
}

func requestNextRefresh() {
    let request = BGAppRefreshTaskRequest(
        identifier: refreshIdentifier
    )
    request.earliestBeginDate = Date(
        timeIntervalSinceNow: 30 * 60
    )

    do {
        try BGTaskScheduler.shared.submit(request)
    } catch {
        // Ghi log không chứa dữ liệu riêng tư; giữ pending trong DB.
        // Không báo rằng hệ thống đã nhận lịch nếu submit thất bại.
    }
}
```

Giả sử app gọi `registerRefreshHandler` trong entry point phù hợp trước khi hoàn tất khởi động và `handle` gọi worker của ứng dụng. **Code trên không tự kích hoạt một refresh thật**, không có lời hứa chạy sau 30 phút và chưa xử lý điều kiện/background mode. Trong ứng dụng thật, lưu một trạng thái scheduling phù hợp, phân loại lỗi submit và tránh tạo nhiều pending task requests trùng identifier ngoài hợp đồng.

### 11.4. Nhận task, timeout và hoàn tất

Ví dụ tách phần xử lý async vào một interface:

```swift
import BackgroundTasks

protocol MetadataRefreshing: Sendable {
    func refreshPendingMetadata() async throws
}

@MainActor
func handleRefreshTask(
    _ bgTask: BGAppRefreshTask,
    refresher: any MetadataRefreshing
) {
    // Chỉ xếp request lần sau nếu scheduling policy cho phép.
    requestNextRefresh()

    let work = Task { @MainActor in
        do {
            try Task.checkCancellation()
            try await refresher.refreshPendingMetadata()
            try Task.checkCancellation()
            bgTask.setTaskCompleted(success: true)
        } catch {
            // Không nuốt cancellation rồi tiếp tục cập nhật state như success.
            bgTask.setTaskCompleted(success: false)
        }
    }

    bgTask.expirationHandler = {
        work.cancel()
    }
}
```

**Giới hạn của khung minh họa:**

- API refresh của app phải hỗ trợ cancellation và có giới hạn công việc; `Task.cancel()` **không tự dừng** thư viện I/O blocking.
- `setTaskCompleted` được gọi **một lần** theo đường xử lý ở trên khi Task thoát. Trong implementation đầy đủ, cần bảo vệ race giữa expiration, result và cleanup, và kiểm thử đúng đời iOS/Swift concurrency của dự án.
- `BGTaskScheduler` không tự lưu toàn bộ hàng đợi đồng bộ của bạn. `refreshPendingMetadata()` phải đọc pending từ local repository và để lại phần chưa hoàn thành.
- Không chạy trong `@MainActor` một vòng xử lý CPU-heavy hoặc decoder đồng bộ; phần async bên trong phải chuyển công việc nặng sang executor/actor phù hợp.
- Task được hệ điều hành cấp có thời hạn; app phải sẵn sàng bị kết thúc khi quá thời gian. Không dựa vào `expirationHandler` như một callback “chắc chắn lưu kịp” trước process death.
- Nếu iOS không cho lịch chạy, người dùng vẫn phải mở app và thực hiện thao tác cần thiết; cần fallback foreground.

### 11.5. BGProcessingTask và yêu cầu nguồn điện/mạng

Nếu bài toán cần khối lượng xử lý đáng kể hơn refresh ngắn, có thể xem `BGProcessingTaskRequest` và khai báo các điều kiện:

```swift
import BackgroundTasks

func requestProcessing() throws {
    let request = BGProcessingTaskRequest(
        identifier: "com.example.fieldnotes.processing"
    )
    request.requiresNetworkConnectivity = true
    request.requiresExternalPower = false

    try BGTaskScheduler.shared.submit(request)
}
```

Identifier phải được cho phép trong cấu hình app và có launch handler phù hợp loại `BGProcessingTask`. `requiresExternalPower = false` **không bảo đảm hệ thống sẽ chạy khi không sạc**; nó chỉ không yêu cầu nguồn điện ngoài như một constraint bắt buộc ở request. Quyền scheduling vẫn thuộc iOS.

## 12. iOS background URLSession dành cho transfer file

Một HTTP request qua `URLSession.shared.data(for:)` hoặc một `Task` của View **không mặc định tiếp tục khi app bị đình chỉ**. Với **upload/download file cần cơ chế nền**, `URLSessionConfiguration.background(withIdentifier:)` là lựa chọn riêng.

### 12.1. Những gì background URLSession cung cấp

- Transfer được hệ thống quản lý ngoài process app khi phù hợp.
- Ứng dụng có thể bị đình chỉ/kết thúc bởi hệ thống và được đánh thức theo cơ chế của background session để nhận callback hoàn tất trong điều kiện hỗ trợ.
- App cần **định danh session ổn định**, delegate phù hợp và liên kết transfer task với record bền vững.
- Đối với background upload, nên dùng **file-based upload task**; không suy rằng một body chỉ nằm trong RAM vẫn tồn tại khi process chết.
- Khi user force-quit, chính sách iOS có thể ngừng/không tự khởi chạy lại transfer theo cách khác với system termination; không bảo đảm mọi transfer tiếp tục trong mọi trường hợp.

### 12.2. Khung tạo session/upload từ file

```swift
import Foundation

func makeBackgroundUploadSession(
    delegate: URLSessionDelegate
) -> URLSession {
    let config = URLSessionConfiguration.background(
        withIdentifier: "com.example.fieldnotes.upload"
    )
    config.waitsForConnectivity = true

    return URLSession(
        configuration: config,
        delegate: delegate,
        delegateQueue: nil
    )
}

func enqueueFileUpload(
    session: URLSession,
    fileURL: URL,
    endpoint: URL
) {
    var request = URLRequest(url: endpoint)
    request.httpMethod = "POST"
    // Authentication, idempotency key và server contract phải được
    // cấu hình an toàn trước khi gửi. Không hardcode token ở đây.

    let upload = session.uploadTask(
        with: request,
        fromFile: fileURL
    )
    upload.resume()
}
```

**Cảnh báo:**

1. `delegate` và `URLSessionDelegate` thực tế cần implement những callback upload/completion phù hợp, giữ mapping giữa task và pending operation; đoạn trên mới chỉ tạo session và gửi yêu cầu.
2. File nguồn phải tồn tại đủ lâu; **không xóa ảnh duy nhất chưa đồng bộ** chỉ vì đã gọi `resume()`. Với upload nền, hệ thống quản lý bản sao/đọc file theo cơ chế riêng, nhưng record dữ liệu gốc và chính sách cleanup thuộc app.
3. Server cần idempotency key; mất ACK sau khi server đã lưu vẫn có thể khiến app phải reconcile/retry.
4. Nếu app được khởi chạy lại để nhận background URLSession events, delegate/session phải được tái tạo đúng identifier và xử lý completion handler do lifecycle API cung cấp, chẳng hạn `application(_:handleEventsForBackgroundURLSession:completionHandler:)` ở entry point UIKit thích hợp.
5. Không dùng raw file path hoặc auth token trong logs; endpoint và task association phải phù hợp tài khoản/ủy quyền.

### 12.3. BGTaskScheduler không thay background transfer

Nếu việc chính là **upload một video/tệp ảnh** và cần hệ thống quản lý transfer trong nền, background `URLSession` thường sát bài toán hơn việc chỉ schedule một `BGProcessingTask` rồi giữ một `URLSession.shared` request sống trong Task. Ngược lại, nếu cần **xử lý local metadata, quét pending queue, đối chiếu trạng thái** thì BGTaskScheduler và repository có thể phù hợp hơn.

Có thể dùng kết hợp: một BG task ngắn rà soát pending → tạo file upload khi policy cho phép → background session xử lý transfer → delegate cập nhật trạng thái khi nhận kết quả. Sự kết hợp này **cũng không bảo đảm đúng giờ**; phải thiết kế retry và kiểm tra lại khi app foreground.

## 13. iOS: beginBackgroundTask không phải hàng đợi lâu dài

UIKit có cơ chế yêu cầu thêm một **khoảng thời gian hữu hạn** để hoàn tất công việc đang dang dở khi app chuyển nền, ví dụ `UIApplication.beginBackgroundTask(expirationHandler:)` trong tình huống phù hợp. Đây là **time extension có hạn**, không phải hệ thống scheduling bền vững như một queue.

```swift
import UIKit

func requestFiniteBackgroundTime() -> UIBackgroundTaskIdentifier {
    UIApplication.shared.beginBackgroundTask(
        withName: "FinishLocalCheckpoint"
    ) {
        // Cleanup/cancel công việc nếu sắp hết thời gian.
        // Đừng kỳ vọng có thể bắt đầu thêm một tác vụ dài mới.
    }
}
```

Ví dụ chỉ minh họa điểm bắt đầu. Nếu dùng thực tế, app phải gọi `endBackgroundTask(_:)` **đúng một lần** cho identifier khi xong hoặc hết hạn, đồng thời tránh race giữa completion và expiration. Không sử dụng để tạo vòng lặp nền vô hạn, không dùng thay cho transaction lưu dữ liệu trước đó và không coi API này là cam kết đủ thời gian để upload một tệp lớn.

## 14. Thiết kế hàng đợi đồng bộ bền vững dùng chung hai nền tảng

Để giữ semantics nghiệp vụ giống nhau trên Android và iOS, nên thống nhất **trạng thái dữ liệu và giao thức với backend**, còn cách scheduling có thể khác nhau.

### 14.1. Mô hình pending operation

| Field | Ý nghĩa | Ví dụ |
|---|---|---|
| `operationId` | Mã duy nhất, ổn định cho một thao tác | `op-103-r7` |
| `accountScope` | Định danh tài khoản nội bộ không nhạy cảm | `A` (minh họa) |
| `entityId` | Mã công việc/ảnh | `CV-103` |
| `localRevision` | Phiên bản local đã được ghi | `7` |
| `kind` | UPSERT_TASK, UPLOAD_ATTACHMENT, DELETE... | `UPSERT_TASK` |
| `payloadRef` | Tham chiếu tới dữ liệu/file local được bảo vệ | Record ID/URI nội bộ |
| `state` | pending, in_flight, retryable, blocked, synced | `pending` |
| `attemptCount` / `nextEligibleAt` | Lập lịch/backoff logic tại tầng nghiệp vụ | Không đồng nghĩa thời điểm OS bắt buộc chạy |
| `lastErrorClass` | Phân loại lỗi, không chứa secrets | network, auth, conflict |

**Không nhét toàn bộ ảnh nhị phân hoặc access token vào WorkManager InputData, BGTask identifier hay navigation state.** Task chỉ nhận ID/reference tối thiểu, đọc dữ liệu từ kho bền vững có quyền sở hữu rõ. Nếu app đa tài khoản, tách dữ liệu mỗi account và xác nhận credential khi gửi.

### 14.2. State machine cho mỗi operation

```mermaid
stateDiagram-v2
    [*] --> Pending: Local transaction commit
    Pending --> InFlight: OS cấp lượt chạy + điều kiện đủ
    InFlight --> Synced: Server ACK + local state update
    InFlight --> Retryable: Lỗi tạm thời/timeout
    InFlight --> Blocked: Auth, schema, conflict cần xử lý
    InFlight --> Pending: Interrupted / unknown outcome
    Retryable --> Pending: Retry policy cho phép
    Blocked --> Pending: User/app giải quyết nguyên nhân
    Synced --> [*]
```

**Điểm đặc biệt:** server có thể đã xử lý nhưng app mất kết nối trước khi nhận ACK, để state local vẫn là `InFlight`. Sau khi process khởi động lại, phải có chính sách **reconcile** (ví dụ kiểm tra operation ID ở server) hoặc gửi lại với cùng idempotency key. Không biến `InFlight` thành `Synced` vì “tôi đã gọi upload()”.

### 14.3. Thứ tự phụ thuộc giữa các operation

Với CV-102 có ảnh, thứ tự có thể là:

1. Ghi task và file ảnh nguồn local vào vùng lưu phù hợp, kèm pending operations.
2. Đăng ký upload ảnh có `operationId` ổn định.
3. Khi server nhận ảnh/đã có media ID, gửi metadata tham chiếu đến media đó.
4. Chỉ đánh dấu task/attachment synced khi từng ACK phù hợp với revision hiện hành.

Nếu cả hai chạy song song không có quan hệ phụ thuộc, metadata có thể được gửi trước khi media tồn tại. Cần chọn **dependency graph hoặc trạng thái chờ** rõ ràng. Một queue nghiệp vụ không tự được bảo đảm chỉ vì đã xếp hai WorkRequests hoặc hai Tasks.

### 14.4. Exactly-once effect không phải exactly-once execution

Lấy ví dụ upload CV-103:

```text
Client gửi operationId = op-103-r7
Server ghi dữ liệu thành công, trả 200
Mạng đứt trước khi client nhận 200
Client không biết server đã commit
Scheduler thử lại op-103-r7
Server tra idempotency record và trả kết quả đã ghi
Client cập nhật local "synced" đúng revision 7
```

Một job có thể được **thực thi nhiều lần**, nhưng backend có thể bảo đảm **một hiệu ứng nghiệp vụ** cho cùng operation key qua kiểm tra idempotency và transaction. Nếu server không hỗ trợ loại trùng, mobile app không thể tự bảo đảm exactly-once khi mạng bất định.

### 14.5. Cạnh tranh khi người dùng sửa trong lúc sync

Giả sử worker gửi CV-103 revision 7, còn user vừa lưu revision 8:

| Thời điểm | Sự kiện | Trạng thái phải giữ |
|---|---|---|
| T1 | Revision 7 đang gửi | Pending op-103-r7, possibly in-flight |
| T2 | User sửa, ghi revision 8 local | Task hiện hành là r8; có op-103-r8 |
| T3 | Server ACK revision 7 | Chỉ đánh dấu **r7** đã xử lý |
| T4 | Scheduler gửi r8 | Server xử lý theo version/conflict contract |
| T5 | Server ACK revision 8 | Task có thể hiển thị synced **r8** |

Không gọi `UPDATE tasks SET synced = 1 WHERE taskId = ...` không có điều kiện revision sau ACK r7, vì có thể đánh dấu **thay đổi mới chưa gửi** là đã đồng bộ.

## 15. Quyền truy cập, tài khoản và an toàn dữ liệu khi chạy nền

Worker có thể chạy hàng giờ sau lúc enqueue, khi session/tài khoản/quyền đã đổi:

- **Android:** khi worker thức dậy, lấy credential qua auth repository hợp lệ, kiểm tra operation thuộc account hiện hành hoặc dùng chính sách tách account riêng. Không lưu credential trong WorkRequest/WorkInfo hay log.
- **iOS:** background transfer có thể tiếp tục độc lập với UI; app phải kiểm tra account binding, credential lifecycle và cancellation/cleanup khi logout theo chính sách. Không gửi tệp của tài khoản cũ bằng token mới.
- **Backend:** vẫn kiểm tra authentication và authorization trên **mỗi** operation. Local permission flag không thay thế server permission.
- **Ảnh/file:** giữ nguồn ngoại tuyến ở storage phù hợp cho đến khi có ACK và chính sách xóa được phép. Không xóa file chỉ vì đã enqueue transfer.
- **Dữ liệu nhạy cảm:** bảo vệ local storage, Keychain/Keystore và quyền truy cập; không log body, token, file path riêng tư hoặc payload người dùng.
- **Tác vụ nền có thể nhận quyền bị thu hồi:** cần fail an toàn, giữ pending/blocked theo chính sách; không dùng refresh token đã invalid để retry vô hạn.

Thông báo “Đã lưu trên thiết bị” chỉ dựa vào local commit. Thông báo “Đã đồng bộ” chỉ dựa vào backend ACK được ánh xạ tới đúng operation/revision.

## 16. Cancellation, timeout và ranh giới trách nhiệm

| Tình huống | Tác vụ in-process | OS-scheduled work / background transfer |
|---|---|---|
| Màn hình biến mất | Thường nên cancel nếu chỉ phục vụ UI | Không hủy queue nghiệp vụ chỉ vì rời màn hình |
| App xuống nền | Có thể bị đình chỉ hoặc giới hạn | Chỉ có cơ hội chạy theo policy, không hứa thời điểm |
| Process death do hệ thống | Task/coroutine mất | Scheduler/transfer có thể tái khởi chạy/đánh thức theo API, dữ liệu phải còn |
| User force-stop/force-quit | Không còn chạy | Thường bị hạn chế nghiêm ngặt, không coi như system kill |
| Mất mạng | Await có thể lỗi/hủy | Constraints, retry/backoff; response có thể không xác định |
| Lỗi xác thực | Không tự retry vô hạn | Kiểm tra credential/reauth/Blocked và account binding |
| Backend xử lý rồi mất ACK | Client không biết kết quả | Reconcile hoặc retry với idempotency key |
| Xoay màn hình | Screen task có thể chạy lại/owner đổi | Pending queue không phụ thuộc composition |
| Người dùng bấm Hủy upload | Cần phân biệt hủy request và hủy dữ liệu | Hủy work/transfer theo policy; vẫn giữ local data nếu cần |
| Pin yếu/hệ thống bận | Có thể chậm hoặc bị dừng | Hệ thống có thể trì hoãn, rút thời gian hoặc không giao task |

**Thời hạn thực thi** không bằng “thời hạn phải hoàn tất của nghiệp vụ”. Nếu một bước gửi dữ liệu chưa chạy được tối nay, sản phẩm cần hiển thị trạng thái và đường xử lý tiếp theo ngày mai; không tự đổi thành synced sau timeout.

## 17. Quan sát, log và trạng thái người dùng nhìn thấy

Thiết kế đủ thông tin để người dùng không phải phỏng đoán:

| Dữ liệu | Nơi quan sát | Mục đích |
|---|---|---|
| `pendingCount`, `lastSuccessfulSyncAt` | Repository local | Hiển thị “Còn 3 mục chờ đồng bộ” |
| `operationId`, revision, attemptCount | Local queue/telemetry đã làm sạch | Truy nguyên retry và loại trùng |
| `WorkInfo` Android | WorkManager observer | Biết request scheduled/running/failed, **không thay pending queue** |
| `BGTaskScheduler.submit` result | iOS log/trạng thái phù hợp | Phát hiện scheduling failure, không suy chắc thời điểm chạy |
| Background URLSession task ID/session ID | Transfer manager + local mapping | Tái gắn callback với operation |
| Backend ACK/idempotency ID | Server/client sync log an toàn | Chứng minh một revision đã đồng bộ |
| App foreground/background, device OS, network | Test report | Phân tích khác biệt giữa thiết bị và môi trường |

**Không log:** access/refresh token, body báo cáo, thông tin cá nhân, ảnh hiện trường, raw file URL nhạy cảm, hoặc nguyên văn payload server. Khi debug, chỉ ghi mã operation giả, trạng thái, loại lỗi và thời điểm trong giới hạn chính sách quyền riêng tư.

### 17.1. Một timeline cần đối chiếu

```text
10:00:00 Người dùng lưu CV-103 rev7 offline
10:00:00 Local transaction committed; pending op-103-r7
10:00:01 Scheduler request accepted (không phải sync ACK)
10:01:00 Người dùng đưa app vào background
10:03:00 Hệ thống *có thể* cấp lượt, hoặc tiếp tục chờ
10:15:00 Có mạng; work *có thể* được thực hiện khi đủ điều kiện
10:15:05 Backend trả ACK đúng operation
10:15:06 Local cập nhật r7 synced
```

**Đây chỉ là kịch bản minh họa**, không phải log hoặc SLA có thật. Trên iOS, có thể task không được cấp trong thời gian tương tự; trên Android, scheduler vẫn có thể trì hoãn vì Doze, constraint hoặc chính sách thiết bị.

## 18. Chiến lược kiểm thử theo ba tầng

### 18.1. Unit test: logic nghiệp vụ không phụ thuộc scheduler

Test:

- Local transaction tạo task + pending operation cùng lúc.
- Không báo `saved_local` nếu DB commit fail.
- Retryable lỗi giữ nguyên operation ID.
- ACK r7 không đánh dấu revision r8 là synced.
- 401/403/conflict được phân loại đúng, không retry mù quáng.
- Account switch không cho worker dùng credential của account cũ.
- Same operation ID gửi hai lần không tạo hai hiệu ứng (khi dùng fake backend có idempotency).

Một fake scheduler có thể ghi nhận “yêu cầu schedule được gửi”, **không phải** chứng minh OS đã chạy task.

### 18.2. Integration: repository + scheduler + backend thử

Android có bộ công cụ WorkManager testing/diagnostics phù hợp; có thể điều khiển constraints/Worker trong môi trường test để chứng minh logic retry và thao tác DB. iOS có công cụ debug/simulation cho BackgroundTasks hoặc environment phù hợp để kích hoạt handler, nhưng **không chứng minh thuật toán scheduling thực tế** trên thiết bị và bản phát hành.

Với upload file, dùng backend thử có kịch bản:

1. Server chấp nhận request rồi đóng kết nối trước ACK.
2. Client retry cùng idempotency key.
3. Server trả kết quả đã commit; không tạo bản ghi thứ hai.
4. App đánh dấu synced đúng revision.

### 18.3. Device test: giới hạn hệ điều hành thực

- Chạy trên **Android thật** với phiên bản API/target SDK đại diện; thử chuyển nền, Doze/battery saver, mạng thay đổi và app không còn foreground. Không thao túng chính sách production hoặc chạy thử tải quá mức trên thiết bị người dùng.
- Chạy trên **iPhone/iPad thật** với background modes/entitlements đúng bản build. Thử BGTaskScheduler/background URLSession, force-quit và khôi phục theo cách an toàn. **Simulator không mô phỏng chính xác chính sách scheduler**.
- Ghi rõ khác biệt giữa **system process termination** và **force-stop/force-quit**. Không suy thất bại chung của scheduler chỉ từ một lần force-quit.
- Nếu test chưa thể xác nhận do cần chờ điều kiện không kiểm soát được, dùng `BLOCKED` hoặc ghi **chưa quan sát** theo quy ước dự án, không tự đánh dấu PASS dựa trên việc request được enqueue.

## 19. Ma trận kiểm thử tác vụ in-process và nền

Các ca dưới đây là **đề xuất để thực thi**, không phải kết quả đã chạy. `PASS` chỉ khi có evidence đúng expected; `FAIL` khi đã chạy và sai; `BLOCKED` khi thiếu điều kiện; `N/A` khi không thuộc phạm vi, có lý do.

| Mã | Điều kiện / thao tác | Kỳ vọng | Nơi kiểm chứng |
|---|---|---|---|
| **ASY-01** | Gõ tìm kiếm hai query liên tiếp | Kết quả query cũ không ghi đè query mới | ViewModel/Task unit |
| **ASY-02** | Rời màn hình trong lúc load chi tiết | Tác vụ UI được yêu cầu cancel, không update view đã hủy | Android/iOS lifecycle |
| **ASY-03** | Xoay Android khi collector UI đang chạy | Không nhân đôi collect hoặc giữ ViewBinding cũ | Fragment integration |
| **ASY-04** | Nhấn Lưu local rồi tắt mạng | Task + pending op được commit, UI báo “Đã lưu trên thiết bị” | Repository integration |
| **ASY-05** | Local transaction fail | Không báo Saved; không enqueue operation vô nguồn | DB fake/test |
| **ASY-06** | Android có pending và network constraint chưa đạt | Work ENQUEUED/chờ; dữ liệu vẫn còn trong DB | WorkManager integration |
| **ASY-07** | Có mạng trở lại | Worker đọc pending và thử gửi khi được scheduler cấp lượt | Android device/test |
| **ASY-08** | Worker trả RetryableFailure | Còn pending, retry/backoff theo policy | WorkManager test |
| **ASY-09** | Worker bị dừng giữa batch | Chưa sync hết mục; có đường retry/reconcile | Android integration |
| **ASY-10** | App process bị hệ thống thu hồi sau commit | Pending tồn tại, có cơ hội được WorkManager khôi phục | Android device |
| **ASY-11** | User force-stop app | Không giả định worker chạy tiếp; khi mở lại pending còn và scheduler phục hồi phù hợp | Android device |
| **ASY-12** | Android đổi mạng/Doze/battery saver | Không có dữ liệu bị xóa, không phát retry storm | Android device |
| **ASY-13** | Đăng nhập account B khi queue của A tồn tại | Không gửi op A bằng credentials B | Security integration |
| **ASY-14** | Backend ACK r7 trong khi local có r8 | Chỉ đánh dấu r7, r8 còn pending | Repository unit |
| **ASY-15** | Server commit xong nhưng làm mất ACK | Retry cùng idempotency key không nhân đôi kết quả | Backend integration |
| **ASY-16** | Lỗi 401/403/schema | Không retry vô hạn; có blocked/reauth theo policy | Auth/error test |
| **ASY-17** | iOS SwiftUI `.task(id:)` đổi ID/rời View | Công việc UI cũ được cancel, không cập nhật state sai | SwiftUI test |
| **ASY-18** | iOS gửi BGAppRefreshTaskRequest | Submit result được xử lý; không báo task đã chạy | iOS integration |
| **ASY-19** | iOS BG task nhận expiration | Task được yêu cầu hủy, pending dữ liệu còn bền vững | iOS simulation/device |
| **ASY-20** | iOS chưa được cấp lượt BGTaskScheduler | App vẫn hoạt động đúng khi mở, có foreground fallback | iPhone test |
| **ASY-21** | Background URLSession upload file | Mapping task→operation rõ và cập nhật ACK đúng | iOS device/backend |
| **ASY-22** | Hệ thống terminate app trong background file transfer | Khi nền tảng cho phép, transfer/callback khôi phục đúng; không mất file nguồn | iPhone test |
| **ASY-23** | iOS user force-quit trong lúc transfer | Không hứa auto-resume như system termination; dữ liệu local còn | iPhone device |
| **ASY-24** | Pending ảnh nguồn bị xóa nhầm trước ACK (negative test) | Phát hiện lỗi, không báo synced giả; có đường phục hồi phù hợp | Storage integration |
| **ASY-25** | Màn hình hiển thị WorkInfo SUCCEEDED nhưng queue còn pending | UI vẫn dựa vào queue, không báo mọi mục đã sync | UI/repository |
| **ASY-26** | App nâng cấp phiên bản khi có pending | Migration bảo toàn schema, IDs, backoff/ownership | Upgrade test |
| **ASY-27** | Background transfer/auth hết hạn | Không gửi credential sai; xử lý refresh/blocked theo contract | iOS/Android integration |
| **ASY-28** | Nhấn Lưu liên tiếp, mở lại app, retry server | Không tạo nhiều operation trùng hoặc side effect lặp | E2E Android/iOS |

### 19.1. Mẫu biên bản cho WorkManager

```text
Case: ASY-10
Platform: Android
App ID/version/build/variant: [giá trị thật]
Device/Android API/target SDK: [giá trị thật]
Network: offline -> online, loại mạng và constraint
Battery/Doze state: [đo/ghi nhận]
Task: CV-103 rev7; operationId=op-103-r7 (fixture)
Steps:
  1. Lưu offline và xác nhận local DB commit.
  2. Kiểm tra pending queue và WorkInfo trước khi app bị dừng.
  3. Dùng môi trường kiểm thử được phép mô phỏng system process death.
  4. Đưa network về điều kiện phù hợp; quan sát thời gian thực tế.
  5. Mở lại app và kiểm tra trạng thái local/server.
Expected: dữ liệu vẫn còn, không tự đánh dấu synced, công việc có thể chạy lại
          khi scheduler cho phép, idempotency không làm nhân đôi.
Actual: [điền đúng log/đồ thị và điều kiện thực]
Result: PASS / FAIL / BLOCKED / N/A
Evidence: [WorkInfo, DB fixture, backend log an toàn, ảnh đã ẩn PII]
```

Nếu thử **force-stop** bằng cơ chế test tương ứng, phải đổi precondition và expected, **không dùng kết quả đó để suy ra hành vi của system kill**. Không dùng câu “WorkManager chắc chắn chạy xong” để chấm PASS mà không có ACK/server evidence.

### 19.2. Mẫu biên bản iOS

```text
Case: ASY-21
Platform: iOS
App ID/version/build: [giá trị thật]
Device/iOS version: [iPhone/iPad thực tế hoặc Simulator]
Background mode/Info.plist: [cấu hình đã xác minh]
Session identifier: [mã test đã định nghĩa]
Transfer source: [file fixture có checksum/kích thước]
Operation ID: [mã test, không phải token]
Steps:
  1. Ghi file + pending operation local.
  2. Tạo background URLSession uploadTask(fromFile:) và resume().
  3. Chuyển app background; chờ/simulate theo khả năng thiết bị.
  4. Kiểm tra server ACK và delegate callback khi được giao.
  5. Mở lại app, kiểm tra không mất file và status đồng bộ.
Expected: không báo synced trước ACK; không tạo upload trùng;
          xử lý completion/relaunch theo API khi hệ thống cho phép.
Actual: [ghi kết quả/thời gian thực tế]
Result: PASS / FAIL / BLOCKED / N/A
Evidence: [device logs, server test log, state DB; không chứa PII]
```

## 20. Các lỗi thường gặp và cách truy nguyên

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| “Bật coroutine rồi đóng app, dữ liệu không gửi” | Coroutine sống trong process/UI lifecycle | Persist outbox và dùng background API phù hợp |
| WorkManager work SUCCEEDED nhưng còn mục pending | Worker chỉ xử lý một batch, queue được thêm trong race | Reconcile/đánh thức tiếp, dùng queue làm nguồn trạng thái |
| Worker chạy nhiều lần, server tạo bản ghi trùng | Thiếu idempotency key/transaction server | Stable operation ID, server dedupe |
| App báo Synced ngay khi enqueue | Nhầm lịch gửi với ACK | Trạng thái saved_local/pending/synced tách riêng |
| Coroutine không hủy khi rời màn hình | Dùng scope sai, I/O không cooperatively cancellable | Scope theo owner, check cancellation/late result |
| App vào nền bị ngừng dù Task chưa xong | OS đình chỉ/kết thúc process | Không hứa run-to-completion; dùng scheduling/transfer khi phù hợp |
| BGTask chạy muộn hơn `earliestBeginDate` | Hiểu nhầm earliest thành deadline | UX eventual consistency, foreground fallback |
| iOS background upload không hoạt động | Dùng memory-based upload, delegate/session identifier sai, cấu hình chưa đủ | File-backed upload, Background session lifecycle và diagnostics |
| Không nhận callback sau khi user force-quit | Force-quit bị OS xử lý khác system termination | Đổi expected; đừng coi là bug do task có retry |
| WorkManager retry mãi với 403 | Retry cả lỗi quyền vĩnh viễn | Phân loại lỗi và chờ user/reauth |
| Người dùng đổi account làm gửi dữ liệu sai | Work chứa token/account cũ hoặc query queue không cách ly | Account binding, credential lookup khi thực thi, cancel/reconcile |
| ACK revision 7 đánh dấu revision 8 đã sync | Update theo taskId mà không theo revision | Conditional local update và backend revision policy |
| “Chưa có mạng” làm UI mất dữ liệu | Danh sách phụ thuộc request network tức thời | Hiển thị local cache bền vững, trạng thái offline rõ |
| App bị giật khi đồng bộ | Decode/DB/network blocking trên main actor/thread | Chuyển việc nặng sang executor/dispatcher phù hợp |
| Tác vụ nền không chạy ở build release | Capabilities/manifest/target SDK/power policy khác debug | Test release cấu hình thật, log scheduling failure |
| Log lộ dữ liệu người dùng | Ghi payload/URL/token để debug | Log loại lỗi, operation ID giả, loại bỏ secrets |

## 21. Quy trình triển khai và review kiến trúc

Một nhóm có thể triển khai theo thứ tự:

**Bước 1 — Viết hợp đồng UX:** “Lưu local thành công” khác “Đã đồng bộ”; xác định khi nào cần trạng thái pending/blocked và đường Retry.

**Bước 2 — Xác định owner:** UI coroutine/Swift Task cho kết quả phục vụ màn hình; repository/outbox cho yêu cầu cần tồn tại lâu hơn; scheduling/transfer là tầng có thể trì hoãn.

**Bước 3 — Transaction hóa local write:** task data, revision, operation ID và trạng thái pending được ghi nhất quán; kiểm tra lỗi transaction.

**Bước 4 — Thiết kế backend idempotency:** cùng operation ID gửi lại không thêm hiệu ứng; server có cơ chế bảo vệ concurrent requests và state revision.

**Bước 5 — Tích hợp Android:** dùng WorkManager cho deferrable sync theo constraints; dùng cơ chế transfer/foreground phù hợp nếu người dùng cần tác vụ lâu được hiển thị. Không chọn foreground service để né policy.

**Bước 6 — Tích hợp iOS:** dùng `BGTaskScheduler` cho cơ hội refresh/processing, background `URLSession` cho file transfer; đăng ký/capabilities/expiration đúng, không dựa vào lịch cố định.

**Bước 7 — Xử lý race/cancellation:** queue update trong khi worker chạy, process death sau ACK, account switch, duplicate callbacks, network unavailable và conflict.

**Bước 8 — Quan sát cùng UI:** repo phát trạng thái cho màn hình; scheduler status chỉ là tín hiệu phụ. User không cần biết tên API nhưng biết dữ liệu đã lưu hay chưa sync.

**Bước 9 — Kiểm thử trên thiết bị thật:** Doze/battery/foreground restrictions Android; iOS scheduling/transfer/background modes; phân biệt system kill với force-stop/force-quit.

**Bước 10 — Review phát hành:** kiểm tra manifest/entitlements/permission, build variant, chính sách thông báo, nâng cấp schema, bảo mật credentials và telemetry.

### Checklist code review

| Câu hỏi | Bằng chứng cần có |
|---|---|
| Công việc cần tồn tại sau màn hình đã có owner bền vững chưa? | Transaction local/outbox |
| Scheduler không được dùng làm DB nghiệp vụ? | Work chỉ giữ reference ID, repository giữ dữ liệu |
| Callback có thể chạy lại/hủy mà không tạo dữ liệu trùng? | Idempotency key/revision tests |
| Work constraints và lỗi được phân loại? | Test offline/401/403/timeout/5xx |
| Account switch được xử lý? | Test không gửi queue account A bằng B |
| Có fallback nếu iOS không chạy BGTask? | Foreground refresh/retry và UX pending |
| File nguồn upload được giữ đủ lâu? | Lifecycle/storage test |
| UI phân biệt local save và server ACK? | UI/integration test |
| Phát hành có cấu hình nền tảng đúng? | Manifest/Info.plist/entitlements và device evidence |

## 22. Bài thực hành: thiết kế đồng bộ đáng tin giữa hai nền tảng

### Đề bài

Ứng dụng “Nhật ký công việc” có ba thay đổi offline:

- **CV-101:** đổi tiêu đề, payload nhỏ.
- **CV-102:** đính kèm một ảnh nguồn có dung lượng ví dụ **8 MiB** cần upload lên server, rồi gửi metadata tham chiếu ảnh.
- **CV-103:** cập nhật ghi chú, revision 7 đã được ghi local; người dùng có thể sửa tiếp thành revision 8 trước khi server ACK.

Người dùng nhấn Lưu khi không có mạng, sau đó đưa app xuống nền; sau một lúc mạng được bật lại. Backend thử có hỗ trợ **idempotency key = operationId**, API trả kết quả `Accepted/Retryable/Blocked` theo hợp đồng test. Không có yêu cầu “phải upload xong trước phút thứ N”. Mục tiêu là **không mất dữ liệu và không tạo hiệu ứng trùng**, chấp nhận sự trì hoãn của OS.

**Yêu cầu thực hiện:**

1. Vẽ sơ đồ phân biệt task UI (ví dụ tìm kiếm/hiển thị tiến độ) với pending sync dài hạn; cho biết dữ liệu nằm ở RAM, database hay file storage.
2. Định nghĩa bảng `pending_operations` gồm operation ID, account, task ID, revision, payload reference, state, error và số lần thử.
3. Mô tả transaction khi bấm Lưu: commit task + pending operation; nếu commit fail thì không báo Saved.
4. Trên **Android**, viết hàm enqueue WorkManager có constraint mạng và một CoroutineWorker đọc queue, tôn trọng cancellation, backoff và phân loại lỗi.
5. Trên **iOS**, viết kế hoạch đăng ký BGTaskScheduler, lịch refresh có giới hạn và background URLSession cho file CV-102; ghi rõ các bước cấu hình và callback cần có.
6. Với CV-102, mô tả thứ tự upload file → nhận media ID → gửi metadata, và khi nào được xóa file nguồn.
7. Với CV-103, cho backend trả ACK revision 7 **sau** khi người dùng đã lưu revision 8. Viết điều kiện update local tránh đánh dấu nhầm r8 là synced.
8. Giả lập server đã commit nhưng client mất ACK; retry cùng operation ID và chứng minh không tạo bản ghi mới.
9. Mô phỏng đổi tài khoản khi queue còn pending; không gửi dữ liệu cũ bằng credential mới.
10. Tổ chức kiểm thử ít nhất `ASY-04`, `ASY-05`, `ASY-08`, `ASY-10`, `ASY-14`, `ASY-15`, `ASY-18`, `ASY-19`, `ASY-21` và `ASY-28` trong phạm vi môi trường cho phép. Ghi `BLOCKED` khi thiếu thiết bị hoặc không quan sát được cơ hội scheduler.
11. Nộp bảng expected/actual, thiết bị/OS, loại mạng, trạng thái pin, app build, operation IDs, backend ACK và kết quả đối chiếu queue.

### Gợi ý tự đối chiếu giải pháp

| Tình huống | Kết quả đúng |
|---|---|
| Lưu CV-101 offline | Local transaction thành công → pending, không báo synced |
| Màn hình đóng khi CV-101 chờ | Pending còn, UI coroutine có thể hủy |
| Process bị hệ thống kết thúc | Dữ liệu local còn; OS scheduling hoạt động theo phạm vi API |
| Force-stop/force-quit | Không hứa transfer/worker tự chạy như system kill |
| iOS chưa được cấp BG task | Pending còn; foreground có thể reconcile |
| CV-102 vừa enqueue upload | **Chưa** xóa file nguồn hoặc báo synced |
| CV-103 r8 được lưu trước ACK r7 | Chỉ r7 được đánh dấu xử lý, r8 còn pending |
| Server commit rồi client mất ACK | Retry cùng operation ID, backend không tạo hiệu ứng trùng |
| Lỗi 403 | Không retry mạng vô hạn; blocked/reauth theo policy |
| Tài khoản chuyển từ A sang B | Queue/credentials cách ly; không gửi A bằng B |

### Checklist nộp bài

- [ ] Phân biệt rõ “async trong process” và “OS-scheduled work”, không nói coroutine/Task tự tồn tại sau process death.
- [ ] Có nguồn dữ liệu bền vững gồm task, revision và pending operation.
- [ ] WorkManager request chỉ mang dữ liệu tối thiểu, không mang token/payload lớn.
- [ ] Có constraints, backoff, error classification, cancellation và chiến lược giải quyết race enqueue.
- [ ] Có giải thích Foreground Service/transfer API và giới hạn policy Android khi phù hợp.
- [ ] Có cấu hình BGTaskScheduler/Info.plist/handler/expiration và không biến earliestBeginDate thành SLA.
- [ ] Background URLSession dùng file-backed upload, delegate và mapping operation.
- [ ] Có backend idempotency và conditional ACK theo revision.
- [ ] Không xóa file nguồn/queue trước khi có ACK và điều kiện cleanup.
- [ ] UI báo local save khác server sync, có trạng thái pending/blocked.
- [ ] Đã thử hoặc lập kế hoạch thiết bị thật, phân biệt system kill với force-stop/force-quit.
- [ ] Báo cáo PASS/FAIL/BLOCKED/N/A trung thực và không chứa token/ảnh riêng tư.

### Câu hỏi tự kiểm tra

1. Vì sao một `viewModelScope.launch { upload() }` không được xem là hàng đợi đồng bộ sống sót qua process death?
2. WorkManager đã lưu WorkRequest, vậy Worker có chạy trong một tiến trình riêng của hệ điều hành mà không cần app process không?
3. Vì sao `ExistingWorkPolicy.KEEP` không tự đảm bảo một pending item mới xuất hiện ngay khi worker kết thúc sẽ được gửi?
4. `Result.retry()` khác gì với `Result.success()`; vì sao không retry vô hạn khi backend trả 403?
5. Tại sao `BGAppRefreshTaskRequest.earliestBeginDate` không phải “giờ phải thực thi”?
6. Khi nào chọn background `URLSession` thay vì chỉ dùng `URLSession.shared.data(for:)` trong SwiftUI `.task`?
7. Vì sao `beginBackgroundTask` không thể thay một job queue lâu dài trên iOS?
8. Vì sao cần `operationId` ổn định và server-side idempotency ngay cả khi scheduler chỉ enqueue một unique work?
9. Nếu server ACK r7 khi local đang ở r8, điều gì xảy ra nếu code cập nhật `synced=true` chỉ bằng taskId?
10. Process death do OS và user force-quit có cùng kỳ vọng thực thi nền không? Cần chứng minh bằng loại test nào?
11. Dữ liệu ảnh chưa đồng bộ nên nằm ở đâu; tại sao gọi `upload.resume()` không cho phép xóa file nguồn lập tức?
12. Nếu iOS không cấp BGTaskScheduler trong nhiều giờ, UI nên nói gì và người dùng có thể làm gì?

**Kết luận:** trên Android và iOS, **bất đồng bộ là cách tổ chức công việc**, còn **công việc nền do hệ điều hành điều phối là một hợp đồng vòng đời và scheduling riêng**. `Coroutine`, `Swift Task` và `async/await` rất phù hợp cho màn hình khi còn owner; `WorkManager`, `BGTaskScheduler` và background `URLSession` phục vụ những nhu cầu trì hoãn/transfer khác nhau dưới quyền quyết định của hệ thống. Muốn đồng bộ đáng tin, hãy ghi dữ liệu và pending operation bền vững, dùng idempotency/revision, xử lý retry và quyền truy cập, chấp nhận công việc có thể chạy muộn hoặc chạy lại, rồi xác minh trên thiết bị thật thay vì dựa vào lời hứa “background task luôn chạy”.
