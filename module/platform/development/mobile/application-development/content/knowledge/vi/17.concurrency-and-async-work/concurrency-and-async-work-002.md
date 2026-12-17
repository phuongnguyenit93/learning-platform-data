# Structured concurrency và quan hệ cha con của tác vụ

## Mục tiêu học tập

Sau khi hoàn thành bài này, người học có thể:

1. Giải thích **structured concurrency** bằng cây tác vụ, phạm vi sống (*scope*), quan hệ cha–con và điểm chờ hoàn tất.
2. Phân biệt **đồng thời (concurrency)** với **song song (parallelism)**; hiểu vì sao một hàm `async`/`suspend` không tự tạo thread mới.
3. Mô tả quy tắc **parent waits for children**, truyền tín hiệu hủy, truyền lỗi và cơ chế xử lý thất bại từng phần.
4. Viết Kotlin coroutines với `coroutineScope`, `async`, `await`, `launch`, `supervisorScope`, `Job`, `CancellationException` đúng hợp đồng.
5. Dùng `viewModelScope`, `lifecycleScope`, `repeatOnLifecycle` trong Android để tránh công việc UI sống sai vòng đời.
6. Viết Swift concurrency với `async let`, `withTaskGroup`, `withThrowingTaskGroup`, `Task`, `Task.detached` và `Task.checkCancellation`.
7. Gắn tác vụ vào SwiftUI `.task(id:)` hoặc quản lý `Task` trong UIKit, không nhầm tác vụ **unstructured** với tác vụ con thật.
8. Thiết kế tải dữ liệu, lưu ngoại tuyến, đồng bộ, retry và xử lý tài khoản thay đổi mà không mất dữ liệu hoặc tạo tác dụng phụ trùng.
9. Kiểm thử có kiểm soát đường **thành công, lỗi, hủy, timeout, race condition, process death** và báo cáo trạng thái đúng.

**Bối cảnh:** Trong module phát triển ứng dụng di động, một màn hình báo cáo hiện trường có thể đồng thời tải danh sách công việc, lấy số bản nháp đang chờ, xử lý ảnh và theo dõi trạng thái đồng bộ. Nếu người dùng đóng màn hình, một số công việc nên dừng; nhưng bản nháp đã được yêu cầu lưu có thể cần cơ chế bền vững để không mất. **Structured concurrency** giúp biểu diễn những tác vụ *phải sống và kết thúc cùng nhau*, không phải một phép màu làm mọi công việc nền sống qua việc hệ điều hành chấm dứt ứng dụng.

## 1. Vấn đề của tác vụ bất đồng bộ không có chủ sở hữu

Một đoạn code có thể khởi động ba yêu cầu:

~~~text
Màn hình Chi tiết
  → tải thông tin báo cáo
  → tải danh sách ảnh
  → lấy quyền người dùng
~~~

Nếu cả ba tự tạo callback hoặc task không liên quan:

- Màn hình đã đóng nhưng task vẫn tiếp tục cập nhật UI cũ.
- Lỗi kiểm tra quyền bị bỏ qua, nhưng ảnh nhạy cảm vẫn hiển thị.
- Một request fail làm spinner đứng mãi vì không có điểm chờ chung.
- Người dùng mở màn hình mới; kết quả request cũ ghi đè dữ liệu mới.
- Ba callback xảy ra không theo thứ tự mong đợi.
- Một tác vụ hết hạn vẫn giữ socket, bộ nhớ hoặc file handle.
- Sau logout, task của tài khoản A hoàn tất và vô tình cập nhật giao diện B.

Giải pháp không chỉ là dùng `async` thay callback. Cần trả lời: **ai khởi tạo công việc, ai đợi kết quả, ai được hủy, ai nhận lỗi và dữ liệu nào vẫn phải tồn tại sau khi màn hình đóng?**

### 1.1. Định nghĩa thực hành

**Structured concurrency** ràng buộc những tác vụ con vào một phạm vi cha có thể quan sát được:

- Task con được tạo **bên trong** phạm vi được quản lý.
- Task cha/scope **không hoàn tất** trước khi những task con có cấu trúc hoàn tất hoặc được xử lý kết thúc.
- Có quy tắc truyền **cancellation** và **failure** rõ ràng.
- Đối tượng sở hữu scope xác định **khi nào công việc còn có ý nghĩa**.
- Kết quả được kết hợp tại điểm chờ (`await`, `awaitAll`, task group).

Tác vụ tách ra hoàn toàn vẫn có chỗ dùng, nhưng phải có **owner và cleanup** độc lập; nó không được hưởng những bảo đảm cha–con chỉ vì được tạo trong một hàm async.

## 2. Nhìn tác vụ như một cây

~~~mermaid
flowchart TD
    UI["Tác vụ A: tải màn hình báo cáo"] --> META["Con A1: tải metadata"]
    UI --> PICS["Con A2: tải danh sách ảnh"]
    UI --> PERM["Con A3: kiểm tra quyền"]
    PICS --> TH1["Cháu A2.1: thumbnail số 1"]
    PICS --> TH2["Cháu A2.2: thumbnail số 2"]
    UI -. "cancel khi màn hình không còn cần" .-> C["Tín hiệu hủy"]
    C -. "lan xuống cây" .-> META
    C -. "lan xuống cây" .-> PICS
    C -. "lan xuống cây" .-> PERM
~~~

Một cây đúng cần có **gốc** với trách nhiệm và vòng đời rõ.

### 2.1. Ba hợp đồng căn bản

| Hợp đồng | Ý nghĩa | Chú ý |
| --- | --- | --- |
| **Lifespan** | Cha không coi mình kết thúc khi con còn chạy | Có thể vẫn phải chờ con hợp tác xử lý hủy |
| **Cancellation** | Hủy cha gửi tín hiệu hủy tới con có cấu trúc | Không phải buộc OS dừng mọi I/O tức thời |
| **Result/error** | Kết quả hoặc lỗi được thu ở scope/điểm await | Tùy primitive, lỗi con có thể làm hủy anh em hoặc được xử lý riêng |

Ví dụ một task con tải ảnh mà không kiểm tra hủy có thể kéo dài thời gian thoát scope. Structured concurrency **không tự sửa** một SDK blocking không hỗ trợ cancellation.

### 2.2. Cha, con và công việc “sống ngoài gia đình”

~~~text
Có cấu trúc:
Parent
  └─ child trong coroutineScope / async let / TaskGroup
       └─ grandchild

Không tự trở thành child có cấu trúc:
Parent đang chạy
  └─ tạo một task độc lập bằng Task { } (Swift)
  └─ tạo GlobalScope.launch { } (Kotlin)
  └─ tự dựng CoroutineScope(Job()) không quản lý owner
~~~

Kotlin và Swift **không có cùng API và không nên suy luận hành vi giống hệt**; phần sau phân biệt rõ.

## 3. Concurrency khác parallelism; async không có nghĩa thread mới

- **Concurrency:** các hoạt động có thể tiến triển xen kẽ và có những điểm chờ độc lập.
- **Parallelism:** hai hoặc nhiều hoạt động thực sự chạy đồng thời trên tài nguyên xử lý khác nhau.
- **Asynchrony:** code có thể nhường thực thi khi chờ một hoạt động, không buộc phải chặn thread.

Ví dụ:

~~~text
Bước 1: tải report              300 ms chờ network
Bước 2: tải số bản nháp         250 ms chờ network
~~~

Nếu hai yêu cầu độc lập và môi trường cho phép, bắt đầu gần cùng thời điểm có thể giúp tổng thời gian ít hơn thực hiện nối tiếp. Nhưng không có cam kết thời gian chính xác: mạng, server, tài nguyên, scheduling và cancellation ảnh hưởng kết quả.

**Không suy:** `suspend fun` chạy tự động trên `Dispatchers.IO`, hoặc Swift `async func` luôn chạy trên một background thread. Phải xem API, actor/dispatcher và kiểu công việc. Tránh thực hiện I/O **blocking** hay xử lý ảnh CPU nặng trên main/UI thread.

### 3.1. Chỉ chạy đồng thời khi thật sự độc lập

Nếu cần token để gọi API, hai bước có dependency:

~~~text
Lấy token hợp lệ → gọi API có token
~~~

Không được chạy cả hai song song rồi hy vọng token đến đúng thời điểm. Ngược lại, tải **metadata** và **số lượng bản nháp** độc lập là ứng viên tốt cho concurrency.

## 4. Kotlin Coroutines: CoroutineScope và Job

Trong Kotlin, `CoroutineScope` mang `coroutineContext`; thường có **Job** để theo dõi và hủy những coroutine con.

| API | Vai trò |
| --- | --- |
| **launch** | Khởi động coroutine, trả `Job`, không trả kết quả kiểu dữ liệu |
| **async** | Khởi động coroutine, trả `Deferred<T>`, nhận kết quả bằng `await()` |
| **coroutineScope** | Tạo phạm vi con có cấu trúc, đợi toàn bộ con; lỗi con thường làm phạm vi thất bại |
| **supervisorScope** | Phạm vi con có cấu trúc nhưng một child failure không tự hủy các sibling |
| **withContext** | Đổi context/dispatcher cho một block suspend, chờ hoàn tất và giữ liên hệ vòng đời |
| **Job** | Trạng thái/lệnh hủy và quan hệ parent–child |
| **SupervisorJob** | Một child thất bại không làm hủy các sibling dưới supervisor |
| **cancelAndJoin** | Gửi hủy và chờ Job kết thúc |
| **ensureActive** | Kiểm tra cancellation khi xử lý tác vụ CPU/loop |

Một `CoroutineScope` có Job không tự liên quan tới **Activity**. Owner phải tạo, giữ và hủy scope ở vòng đời thích hợp hoặc dùng scope AndroidX cung cấp.

### 4.1. launch hay async?

Dùng `async` khi caller **thật sự cần kết quả**. Dùng `launch` khi cần một công việc không trả giá trị và có cách quản lý hoàn tất/lỗi rõ.

Sai lầm:

~~~kotlin
// Không nên tạo async rồi bỏ luôn Deferred nếu cần biết lỗi/kết quả.
scope.async {
    repository.save(report)
}
~~~

Nếu kết quả lưu không được `await`, UI có thể hiển thị “Đã lưu” trước khi commit. Với child dưới non-supervisor scope, lỗi còn có thể làm hỏng cha dù Deferred bị bỏ qua.

## 5. Kotlin: coroutineScope với hai tác vụ độc lập

Ứng dụng cần tải danh sách báo cáo và số bản nháp. Nếu **cả hai bắt buộc** để dựng một kết quả, `coroutineScope` phù hợp.

~~~kotlin
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope

data class ReportSummary(val id: String, val title: String)

data class Dashboard(
    val reports: List<ReportSummary>,
    val pendingCount: Int
)

interface ReportRepository {
    suspend fun loadReports(): List<ReportSummary>
    suspend fun loadPendingCount(): Int
}

suspend fun loadDashboard(
    repository: ReportRepository
): Dashboard = coroutineScope {
    val reports = async {
        repository.loadReports()
    }
    val pendingCount = async {
        repository.loadPendingCount()
    }

    Dashboard(
        reports = reports.await(),
        pendingCount = pendingCount.await()
    )
}
~~~

**Điều diễn ra:**

1. Caller vào `coroutineScope`.
2. Hai coroutine con được bắt đầu (mặc định `CoroutineStart.DEFAULT`).
3. Cùng scope quản lý `Deferred` và kết quả.
4. `await()` lấy kết quả và có thể suspend **không chặn thread**.
5. Scope chỉ kết thúc khi những child liên quan đã hoàn tất.
6. Nếu một child lỗi không thuộc `CancellationException`, `coroutineScope` thường hủy sibling và phát lỗi tới caller.

**Không nên** đổi hai dòng `async` thành `GlobalScope.async`: như vậy phá liên hệ giữa work và scope gọi.

### 5.1. Hai `await()` theo thứ tự có làm tải nối tiếp?

Trong ví dụ trên, cả hai `async` đã được **khởi tạo trước khi await** nên chúng có thể tiến triển đồng thời. Thứ tự **thu kết quả** không có nghĩa thứ tự **bắt đầu**.

Ngược lại:

~~~kotlin
val reports = repository.loadReports()
val pending = repository.loadPendingCount()
~~~

Hai lệnh suspend này được gọi **theo thứ tự** trong cùng coroutine, trừ khi API nội bộ tự tạo công việc khác.

### 5.2. Một child fail trước khi caller await nó

Lỗi của một child dưới `coroutineScope` có thể gây hủy scope ngay cả trước khi caller chạm `await()` của child đó. Vì vậy:

- Không coi `async` luôn giữ lỗi một cách tách biệt khỏi cha.
- Không lấy `try/catch` quanh một `await()` rồi mặc định sibling chắc vẫn chạy.
- Dùng `supervisorScope` hoặc bắt lỗi **bên trong từng child** khi nghiệp vụ cho phép kết quả từng phần.

## 6. Kotlin: thất bại lan qua cây như thế nào?

~~~mermaid
sequenceDiagram
    participant P as Parent coroutineScope
    participant A as Child A: metadata
    participant B as Child B: images
    participant C as Caller
    C->>P: load()
    P->>A: async loadMetadata
    P->>B: async loadImages
    B-->>P: Throws IOException
    P-->>A: Cancel signal
    A-->>P: Hoàn tất cleanup/hủy
    P-->>C: Throw failure
~~~

Đây là **mô hình mặc định có sibling phụ thuộc nhau**, không phải quy tắc cho tất cả supervisor hoặc mọi trường hợp child tự xử lý lỗi.

### 6.1. Khi nào nên fail cùng nhau?

- Quyền truy cập không hợp lệ → không được hiển thị payload nhạy cảm.
- Một báo cáo yêu cầu đủ **metadata + chữ ký** để coi là hợp lệ.
- Một nghiệp vụ cần cả hai mảnh dữ liệu để thực hiện commit nguyên tử.

### 6.2. Khi nào thất bại từng phần chấp nhận được?

- Một số thumbnail tải lỗi, nhưng danh sách vẫn có tên và placeholder.
- Widget hiển thị metadata cached dù chưa lấy được ảnh mới.
- Tải các ảnh độc lập; lỗi một ảnh không buộc hủy hết ảnh khác nếu chính sách chấp nhận.

**Điều kiện quyết định là nghiệp vụ**, không phải thích `coroutineScope` hay `supervisorScope` hơn về mặt cú pháp.

## 7. Kotlin: supervisorScope và kết quả từng phần

Trong `supervisorScope`, lỗi của một child **không tự lan sang sibling**. Tuy nhiên, nếu caller gọi `await()` và exception thoát khỏi block `supervisorScope`, block vẫn thất bại và các child còn sống bị hủy. Vì vậy phải **thu kết quả và xử lý lỗi ở đúng biên**.

~~~kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.supervisorScope

sealed interface ThumbnailResult {
    data class Ready(val id: String, val bytes: ByteArray) :
        ThumbnailResult
    data class Failed(val id: String) : ThumbnailResult
}

interface ThumbnailSource {
    suspend fun load(id: String): ByteArray
}

suspend fun loadThumbnails(
    ids: List<String>,
    source: ThumbnailSource
): List<ThumbnailResult> = supervisorScope {
    ids.map { id ->
        async {
            try {
                ThumbnailResult.Ready(id, source.load(id))
            } catch (e: CancellationException) {
                // Cancellation không phải "lỗi ảnh" để nuốt.
                throw e
            } catch (e: Exception) {
                ThumbnailResult.Failed(id)
            }
        }
    }.awaitAll()
}
~~~

**Điểm thiết kế:**

- Mỗi child tự biến lỗi **được phép khôi phục** thành `Failed`.
- Cancellation vẫn lan ra, không biến thành thumbnail lỗi vĩnh viễn.
- `awaitAll()` thu kết quả cuối.
- `supervisorScope` vẫn đợi các child trước khi kết thúc và **cha bị hủy vẫn hủy con**.
- Ví dụ không giới hạn số request đồng thời: với hàng nghìn ảnh cần concurrency limit/queue/batching.
- Không log `ByteArray` hoặc nội dung ảnh để chẩn đoán lỗi.

### 7.1. Supervisor không phải “không cần try/catch”

Một `launch` bị lỗi trong `supervisorScope` có thể được coi là lỗi chưa xử lý và chuyển tới exception handler. Một `async` failed có lỗi nằm trong Deferred nhưng `await()` vẫn ném. Supervisor **đổi chính sách lan lỗi sibling**, không tự quyết định hiển thị error state hoặc retry.

## 8. Kotlin: cancellation là tín hiệu hợp tác

**Hủy cha** truyền tín hiệu xuống các coroutine con. Các suspension point hỗ trợ hủy như `delay` thường ném `CancellationException`, nhưng code chạy CPU hoặc API blocking phải tự phản hồi.

~~~kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive

suspend fun encodeChunks(
    chunks: List<ByteArray>,
    encode: (ByteArray) -> ByteArray
): List<ByteArray> {
    val results = ArrayList<ByteArray>(chunks.size)
    for (chunk in chunks) {
        currentCoroutineContext().ensureActive()
        results += encode(chunk)
    }
    return results
}
~~~

**Giới hạn ví dụ:** `encode` là hàm synchronous có thể mất thời gian; kiểm tra giữa các chunk không thể ngắt ngay một lần encode đang blocking. Nếu cần xử lý CPU nặng, chọn dispatcher phù hợp như `Dispatchers.Default`; với I/O blocking dùng đường thích hợp như `Dispatchers.IO` và API có hỗ trợ hủy. `withContext` tự chuyển dispatcher không biến một thư viện synchronous thành cancelable ngay lập tức.

### 8.1. Không nuốt CancellationException

Sai:

~~~kotlin
try {
    repository.refresh()
} catch (e: Exception) {
    showError(e)
}
~~~

`CancellationException` thuộc họ exception và có thể bị bắt ở nhánh tổng quát. Với coroutine đang bị hủy, việc nuốt nó có thể khiến công việc tiếp tục sai.

Tốt hơn:

~~~kotlin
try {
    repository.refresh()
} catch (e: CancellationException) {
    throw e
} catch (e: Exception) {
    showError(e)
}
~~~

Đây là code minh họa trong một coroutine UI có quyền gọi `showError`. Không thay toàn bộ hệ thống lỗi bằng `catch Exception`; cần phân loại lỗi mạng, 401, dữ liệu, retry và lỗi lập trình theo ngữ cảnh.

### 8.2. Finally và tài nguyên

Khi scope bị hủy, khối `finally` vẫn chạy:

~~~kotlin
val handle = openResource()
try {
    useResource(handle)
} finally {
    handle.close()
}
~~~

Nếu cleanup cần gọi một API **suspend** khi coroutine đã cancel, đôi khi phải dùng `withContext(NonCancellable)` cho một **đoạn cleanup nhỏ, có giới hạn**. Không đặt toàn bộ upload hoặc transaction dài vào NonCancellable: như vậy phá mục tiêu hủy và có thể giữ ứng dụng đang thoát.

### 8.3. Hủy một child không nhất thiết hủy cha

- `child.cancel()` thường hủy child và cây dưới nó, không nhất thiết hủy parent.
- Child thất bại với exception không phải cancellation dưới **regular Job** có thể khiến parent/sibling bị hủy.
- Child thất bại dưới **SupervisorJob** thường không làm hủy sibling.
- Parent bị hủy thì cả child của nó (kể cả supervised) cũng nhận tín hiệu hủy.

## 9. CoroutineExceptionHandler, timeout và xử lý lỗi

### 9.1. Exception handler không phải cơ chế recovery

`CoroutineExceptionHandler` chủ yếu nhận **lỗi không được xử lý** ở những đường propagation nhất định, chẳng hạn root `launch` hoặc child được supervise. Nó **không** thay `try/catch` quanh use case, không tự restart task và không khôi phục local transaction.

Đặc biệt, `async` biểu diễn lỗi trong `Deferred`; code cần quan sát đúng bằng `await` hoặc có quy tắc thu kết quả.

### 9.2. Timeout có cùng ngữ nghĩa hủy

~~~kotlin
import kotlinx.coroutines.withTimeout

suspend fun loadWithDeadline(
    source: ReportRepository
): List<ReportSummary> =
    withTimeout(5_000L) {
        source.loadReports()
    }
~~~

`withTimeout` có thể ném `TimeoutCancellationException`; caller cần phân biệt **timeout nghiệp vụ** với **cha bị hủy**. Không đặt một `catch (CancellationException)` tổng quát rồi biến mọi lần người dùng rời màn hình thành thông báo “Mạng quá chậm”.

**Lưu ý:** Hết timeout không bảo đảm server đã ngừng xử lý request. Với thao tác **ghi**, dùng idempotency và đối chiếu xác nhận từ backend.

### 9.3. Retry phải có giới hạn

Một chính sách tốt xác định:

- Lỗi nào retryable;
- Số lượt hoặc deadline;
- Backoff/jitter nếu phù hợp;
- Tín hiệu cancellation;
- Phiên/account và quyền còn hợp lệ không;
- Kết quả có thể đã được server commit hay chưa.

Không viết vòng `while (true)` chỉ vì muốn worker “cố đến khi thành công”.

## 10. Android: scope phải theo đúng vòng đời

Các scope phổ biến:

| Scope | Chủ sở hữu thường gặp | Dùng cho | Cảnh báo |
| --- | --- | --- | --- |
| **viewModelScope** | ViewModel | Tải UI state, xử lý ý định màn hình | Bị hủy khi ViewModel bị clear; không bền qua process death |
| **lifecycleScope** | LifecycleOwner | Công việc gắn vòng đời owner | Cần biết owner là Activity, Fragment hay Fragment View |
| **viewLifecycleOwner.lifecycleScope** | View lifecycle của Fragment | Collector cập nhật đúng View hiện tại | Không dùng binding cũ sau onDestroyView |
| **repeatOnLifecycle** | LifecycleOwner | Khởi động/hủy thu thập stream theo trạng thái STARTED | Block có thể chạy lại; đừng đặt lệnh ghi không idempotent bên trong |
| **CoroutineWorker** | WorkManager thực thi | Công việc background có lịch bền vững hơn lifecycle UI | Job vẫn phải tuân theo timeout, stop và chính sách retry |
| **Scope do app tự sở hữu** | Application/service có API `close` | Các việc cụ thể cần dài hơn một màn hình | Phải có owner, error handling, điểm hủy và tài nguyên |

**ViewModel không phải trình quản lý background job tồn tại mãi**. Sau khi process bị kill, mọi coroutine đang sống trong RAM đều mất. Dữ liệu và công việc cần phục hồi phải có **persistence**.

### 10.1. Vì sao không dùng GlobalScope cho công việc UI?

~~~kotlin
// Sai về ownership cho công việc chỉ phục vụ màn hình:
GlobalScope.launch {
    val items = repository.loadReports()
    activity.render(items)
}
~~~

- Task có thể sống lâu hơn Activity.
- Có thể giữ Activity qua lambda.
- Không tự nhận cancel khi người dùng rời màn hình.
- Kết quả có thể đến khi account/màn hình đã đổi.

Giải pháp là scope phù hợp (`viewModelScope`, `lifecycleScope`) và quản lý kết quả theo state; không nên thay bằng một `WeakReference<Activity>` rồi bỏ qua cancellation.

## 11. Android: ví dụ ViewModel tải dashboard

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch

sealed interface DashboardUiState {
    data object Loading : DashboardUiState
    data class Ready(val data: Dashboard) : DashboardUiState
    data class Error(val message: String) : DashboardUiState
}

class DashboardViewModel(
    private val repository: ReportRepository
) : ViewModel() {

    private val _uiState =
        MutableStateFlow<DashboardUiState>(
            DashboardUiState.Loading
        )
    val uiState: StateFlow<DashboardUiState> = _uiState

    fun refresh() {
        viewModelScope.launch {
            _uiState.value = DashboardUiState.Loading

            try {
                val data = loadDashboard(repository)
                _uiState.value =
                    DashboardUiState.Ready(data)
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                _uiState.value =
                    DashboardUiState.Error(
                        "Không thể tải dữ liệu; thử lại"
                    )
            }
        }
    }
}
~~~

**Đây là skeleton**, chưa có DI, tránh request trùng và xử lý lỗi cụ thể. `viewModelScope` chịu trách nhiệm hủy khi ViewModel không còn; nhưng **hai lần gọi refresh gần nhau** vẫn có thể tạo hai coroutine cùng scope, và kết quả cũ có thể về sau kết quả mới.

### 11.1. Ngăn kết quả đến muộn ghi đè dữ liệu mới

Có thể:

- Hủy Job làm mới trước đó nếu nó không còn cần;
- Gắn **request ID/generation** và chỉ chấp nhận kết quả mới nhất;
- Dùng Flow với `flatMapLatest`/`collectLatest` khi ngữ nghĩa phù hợp;
- Gắn accountId/reportId vào kết quả để không hiển thị dữ liệu khác phiên.

**Cancellation không thay check identity.** Một request có thể hoàn tất hoặc có side effect ở server trước khi tín hiệu hủy được xử lý.

## 12. Android: thu thập state theo View lifecycle

Một Fragment có thể còn sống khi **View** của nó đã bị hủy. Collector ghi trực tiếp vào binding phải đi theo vòng đời view.

~~~kotlin
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.launch

// Đặt trong Fragment, sau khi _binding đã được khởi tạo.
viewLifecycleOwner.lifecycleScope.launch {
    viewLifecycleOwner.repeatOnLifecycle(
        Lifecycle.State.STARTED
    ) {
        viewModel.uiState.collect { state ->
            render(state)
        }
    }
}
~~~

`render(state)` phải truy cập **binding hiện hành**. Trong `onDestroyView`, clear binding và tháo listener gắn với View theo hợp đồng. Scope của view bị hủy khi View lifecycle kết thúc.

### 12.1. Vì sao repeatOnLifecycle cần hiểu kỹ?

- Khi lifecycle xuống dưới STARTED, block đang chạy được cancel.
- Khi trở lại STARTED, block có thể chạy **lại**.
- Nếu block chỉ **collect StateFlow**, màn hình đọc state hiện tại là hợp lý.
- Nếu block gọi `repository.createReport()` mỗi lần chạy, người dùng có thể tạo **bản ghi trùng** chỉ vì quay lại màn hình.

Đây là ví dụ quan trọng: **structured lifetime đúng nhưng ngữ nghĩa nghiệp vụ vẫn sai** nếu side effect được đặt ở ranh giới restart.

## 13. Swift concurrency: async let và TaskGroup

Swift có những primitive thực sự tạo **child tasks có cấu trúc**:

| Primitive | Dùng khi | Bảo đảm quan trọng |
| --- | --- | --- |
| **async let** | Số công việc con đã biết lúc viết code | Child thuộc phạm vi từ vựng của declaration |
| **withTaskGroup** | Số child động, các child không ném lỗi ra group | Group đợi các child trước khi thoát |
| **withThrowingTaskGroup** | Child có thể throw | Lỗi thoát khỏi group body làm hủy các child còn lại, rồi đợi chúng kết thúc |
| **group.cancelAll()** | Muốn hủy phần việc con còn lại theo policy | Gửi tín hiệu; không ngắt công việc bất hợp tác ngay |
| **Task.checkCancellation()** | Check hợp tác | Ném `CancellationError` nếu task đã bị hủy |
| **Task.isCancelled** | Chọn đường cleanup/partial result | Không tự throw |
| **Task { }** | Tạo tác vụ unstructured theo actor/context thích hợp | **Không** tự trở thành child task có cấu trúc |
| **Task.detached { }** | Tác vụ unstructured không kế thừa actor context như Task thông thường | Phải quản lý context, ownership, cancellation tường minh |

**Không suy `Task { }` tạo trong một `Task { }` khác là quan hệ cha–con structured**. Swift chỉ có quan hệ structured child thông qua các primitive như `async let` và task group, ngoài những API có cấu trúc khác.

## 14. Swift: async let cho hai yêu cầu độc lập

~~~swift
import Foundation

struct ReportSummary: Sendable {
    let id: String
    let title: String
}

struct Dashboard: Sendable {
    let reports: [ReportSummary]
    let pendingCount: Int
}

protocol ReportService: Sendable {
    func loadReports() async throws -> [ReportSummary]
    func loadPendingCount() async throws -> Int
}

func loadDashboard(
    service: any ReportService
) async throws -> Dashboard {
    async let reports = service.loadReports()
    async let pending = service.loadPendingCount()

    let items = try await reports
    let count = try await pending

    return Dashboard(
        reports: items,
        pendingCount: count
    )
}
~~~

**Phân tích:**

- Hai `async let` tạo hai child tasks cho các phép tính độc lập.
- Cả hai có thể bắt đầu làm việc trước khi dòng `await` đầu tiên lấy giá trị.
- Scope từ vựng bảo đảm child không thoát khỏi lifetime của phạm vi.
- Nếu scope rời sớm do throw, các child chưa hoàn thành được xử lý hủy và chờ theo quy tắc Swift.
- `Sendable` là hợp đồng an toàn truyền dữ liệu giữa các miền đồng thời, không bảo đảm nghiệp vụ được xác thực.

**Lưu ý:** Không dùng `try?` bừa để biến một lỗi kiểm tra quyền hoặc dữ liệu nhạy cảm thành kết quả rỗng.

### 14.1. Vì sao `await` không đồng nghĩa “tạo task”?

Một lời gọi:

~~~swift
let reports = try await service.loadReports()
let count = try await service.loadPendingCount()
~~~

chờ lần lượt trong cùng tác vụ. Muốn khởi động **hai child song hành** theo structured concurrency với số lượng biết trước, `async let` là cách rõ ràng.

## 15. Swift: withThrowingTaskGroup cho số lượng động

Giả sử mỗi báo cáo có một tập ảnh và ứng dụng cần tải thumbnail:

~~~swift
import Foundation

struct PhotoReference: Sendable {
    let id: String
}

protocol ThumbnailService: Sendable {
    func loadThumbnail(
        for photo: PhotoReference
    ) async throws -> Data
}

func loadThumbnails(
    photos: [PhotoReference],
    service: any ThumbnailService
) async throws -> [String: Data] {
    try await withThrowingTaskGroup(
        of: (String, Data).self
    ) { group in
        for photo in photos {
            group.addTask {
                let bytes = try await service
                    .loadThumbnail(for: photo)
                return (photo.id, bytes)
            }
        }

        var result: [String: Data] = [:]

        for try await (id, bytes) in group {
            result[id] = bytes
        }

        return result
    }
}
~~~

**Những bảo đảm và giới hạn:**

- `group.addTask` tạo child thực của group.
- Kết quả đến theo **thời điểm hoàn thành**, không mặc định theo thứ tự mảng `photos`.
- `for try await` có thể ném lỗi từ một child.
- Khi lỗi **thoát khỏi group body**, group gửi cancellation tới các child chưa hoàn tất và **đợi** việc kết thúc trước khi trả/ném cho caller.
- Nếu source không hợp tác với cancellation, thời gian chờ có thể kéo dài.
- Dictionary theo ID là lựa chọn minh họa: ID trùng có thể ghi đè; production cần chính sách duplicate.
- Với hàng nghìn ảnh, thêm **giới hạn số child đồng thời** để tránh bão request và RAM.

### 15.1. Group không thoát chỉ vì có kết quả đầu tiên

~~~swift
let first = await withTaskGroup(of: String.self) { group in
    group.addTask { "A" }
    group.addTask { "B" }
    return await group.next()
}
~~~

Ngay cả khi `group.next()` trả kết quả đầu, **group vẫn chờ những child còn lại** khi thoát scope, trừ khi có cơ chế hủy phù hợp và các child hợp tác. Nếu muốn **first success wins**, thiết kế `cancelAll()` tại thời điểm thắng, đồng thời xử lý lỗi và đợi cleanup. Không coi group là “fire-and-forget”.

## 16. Swift: xử lý lỗi từng phần trong TaskGroup

Nếu thumbnail bị lỗi nhưng cả màn hình vẫn nên mở, có thể biến lỗi từng ảnh thành một **giá trị**.

~~~swift
import Foundation

enum ThumbnailOutcome: Sendable {
    case ready(id: String, data: Data)
    case failed(id: String)
}

func loadPartially(
    photos: [PhotoReference],
    service: any ThumbnailService
) async throws -> [ThumbnailOutcome] {
    try await withThrowingTaskGroup(
        of: ThumbnailOutcome.self
    ) { group in
        for photo in photos {
            group.addTask {
                do {
                    let bytes = try await service
                        .loadThumbnail(for: photo)
                    return .ready(
                        id: photo.id,
                        data: bytes
                    )
                } catch is CancellationError {
                    throw CancellationError()
                } catch {
                    return .failed(id: photo.id)
                }
            }
        }

        var outcomes: [ThumbnailOutcome] = []

        for try await outcome in group {
            outcomes.append(outcome)
        }

        return outcomes
    }
}
~~~

**Nguyên tắc:** lỗi ảnh bình thường có thể trả `.failed`, nhưng **hủy task cha** vẫn phải lan ra; đừng chuyển `CancellationError` thành một ảnh lỗi và tiếp tục vô thời hạn.

Một API underlying khi bị cancel có thể trả loại lỗi riêng (ví dụ lỗi networking) thay vì chính `CancellationError`. Khi xử lý cần kiểm tra thêm `Task.isCancelled` và hợp đồng của SDK nếu muốn tránh coi cancellation là một failure bình thường.

### 16.1. So sánh Kotlin supervisorScope và Swift TaskGroup

- Kotlin `supervisorScope` **thay đổi cách lỗi child lan tới siblings**, nhưng lỗi từ `await` thoát khỏi scope vẫn khiến scope thất bại.
- Swift `withThrowingTaskGroup` không cung cấp một cờ **supervisor** cùng tên. Để có partial success, xử lý lỗi **bên trong mỗi child** và trả kiểu `Outcome` hoặc điều phối rõ cách throw/cancel.
- Cả hai đều **đợi các child kết thúc** trước khi thoát phạm vi structured.
- Cả hai yêu cầu cancellation được thực thi hợp tác bởi code và SDK.

## 17. Swift Task và Task.detached: hai lựa chọn không có cấu trúc

Một `Task { }` hữu ích khi cần **cầu nối từ một callback synchronous vào async**, ví dụ một UIKit button handler. Nhưng nó tạo **unstructured task**; vì vậy chủ sở hữu cần giữ handle và gọi `cancel` nếu công việc gắn màn hình.

~~~swift
import UIKit

@MainActor
final class ReportListViewController: UIViewController {
    private var loadTask: Task<Void, Never>?

    func reload() {
        loadTask?.cancel()

        loadTask = Task { [weak self] in
            do {
                // Lời gọi giả định dùng service
                // được capture thay vì giữ ViewController
                // trong toàn bộ tác vụ chờ mạng.
                try Task.checkCancellation()
                self?.renderLoading()
            } catch is CancellationError {
                return
            } catch {
                self?.renderError()
            }
        }
    }

    override func viewDidDisappear(_ animated: Bool) {
        super.viewDidDisappear(animated)
        loadTask?.cancel()
        loadTask = nil
    }

    private func renderLoading() {}
    private func renderError() {}
}
~~~

**Đây là mẫu minh họa handle**, không phải ví dụ tải mạng đầy đủ. Khi cần load thật, nên capture service `Sendable` độc lập trước khi tạo task, await kết quả, kiểm tra hủy và chỉ cập nhật UI nếu view/account/report vẫn phù hợp. Code trên chỉ minh họa việc tạo, giữ và hủy handle.

### 17.1. `Task { }` có thể kế thừa context nhưng không phải child

Task thường có thể **kế thừa actor context, priority hoặc task-local values** tùy ngữ cảnh tạo, nhưng **không** có bảo đảm structured parent–child như `async let`/group.

Đừng lý luận: “Tôi đã tạo Task bên trong một hàm `@MainActor`, vậy khi cha cancel Task này sẽ tự hủy”. **Không đúng một cách tổng quát.**

### 17.2. `Task.detached` dùng khi nào?

`Task.detached` tạo task unstructured **không kế thừa actor context** như cách `Task { }` thường dùng. Nó phù hợp một số công việc thực sự tách biệt và có ownership/priority rõ; không phải lựa chọn mặc định để “đẩy mọi code ra nền”.

Dùng detached không tự bảo đảm:

- Có cancellation đi từ màn hình;
- Trạng thái tài khoản được kiểm tra;
- Kết quả trở về MainActor;
- Tác vụ sống qua process death;
- Dữ liệu được truyền an toàn giữa actor.

**Nếu chỉ muốn tính toán nặng hoặc I/O async**, hãy hiểu API/actor và tạo scope đúng thay vì mặc định dùng detached.

## 18. Swift cancellation và actor isolation

Swift cancellation là **cooperative**:

~~~swift
import Foundation

func transform(
    parts: [Data]
) async throws -> [Data] {
    var output: [Data] = []

    for part in parts {
        try Task.checkCancellation()

        // Xử lý đồng bộ minh họa;
        // phần CPU nặng cần thiết kế executor thích hợp.
        output.append(part)
    }

    return output
}
~~~

Nếu SDK network/stream không quan sát cancellation, `Task.checkCancellation()` giữa các lần đọc có thể không ngắt ngay một thao tác blocking. Khi cần dọn resource hoặc huỷ yêu cầu ở lớp thấp, xem xét API cancellation handler của Swift và hợp đồng của thư viện.

### 18.1. Task group cancellation handler không phá quy tắc đồng bộ

`withTaskCancellationHandler` có thể báo cho code khi task bị hủy. Tuy nhiên handler và operation có thể tương tác từ các execution contexts khác nhau; nếu cùng sửa state không được bảo vệ, bạn có thể tạo **data race**. Hãy sử dụng actor, lock hoặc API hỗ trợ hủy thread-safe theo thiết kế.

### 18.2. `@MainActor` để cập nhật UI, không quản lý lifetime

- UIKit/SwiftUI state liên quan UI cần actor/thread phù hợp.
- `@MainActor` giúp cô lập một số truy cập UI.
- Nó **không tự hủy Task** khi view biến mất.
- Một `await` trên actor có thể tạo khoảng thời gian actor thực hiện công việc khác; dữ liệu màn hình có thể đã đổi khi kết quả trở về.

Ví dụ:

~~~swift
@MainActor
final class ReportDetailModel {
    private(set) var selectedID: String?

    func select(_ id: String) {
        selectedID = id
    }

    func shouldRender(resultFor id: String) -> Bool {
        selectedID == id
    }
}
~~~

Sau `await service.loadReport(id)`, code cần kiểm tra `selectedID == id` trước khi render. **Actor isolation không thay kiểm tra identity và authorization**.

## 19. SwiftUI `.task(id:)` và UIKit Task lifecycle

### 19.1. SwiftUI có quản lý lifetime của task modifier

~~~swift
import SwiftUI

struct ReportDetailView: View {
    let reportID: String
    let service: any ReportService

    @State private var pendingCount: Int?

    var body: some View {
        VStack {
            Text("Biên bản " + reportID)

            if let pendingCount {
                Text("Đang chờ: " + String(pendingCount))
            }
        }
        .task(id: reportID) {
            do {
                let count = try await service
                    .loadPendingCount()
                try Task.checkCancellation()
                pendingCount = count
            } catch is CancellationError {
                // View/id thay đổi: không báo lỗi.
            } catch {
                // Hiển thị trạng thái lỗi phù hợp.
            }
        }
    }
}
~~~

Ví dụ dùng service để minh họa `.task(id:)`; trong sản phẩm thực, API phải tải dữ liệu **đúng reportID**, không chỉ một pending count toàn cục. Service nên là dependency có lifetime rõ, phù hợp với Sendable/actor isolation của toolchain.

**Điểm chính:** SwiftUI quản lý cancellation của task modifier khi view bị loại hoặc `id` thay đổi. Nhưng đó là **tín hiệu hủy**, không cam kết server dừng lập tức. Nếu một save request phải hoàn tất sau khi view đóng, không đặt toàn bộ trách nhiệm nghiệp vụ vào task chỉ phục vụ view.

### 19.2. UIKit cần tự quản lý Task handle

Một controller có thể giữ `Task<Void, Never>?` và hủy khi màn hình không còn cần kết quả. Cần chọn điểm hủy theo semantics:

- `viewDidDisappear`: phù hợp khi chỉ cần load trong lúc nhìn thấy;
- `deinit` hoặc coordinator cleanup: bảo hiểm cuối, không phải cơ chế chủ lực;
- Khi đổi reportID: hủy task cũ và dùng request generation;
- Khi logout: hủy/tách biệt các công việc của account cũ.

**Không tự hủy mọi công việc trong viewDidDisappear** nếu một tác vụ đã được xác nhận và cần tiếp tục ở repository. Chuyển ownership đúng tầng trước khi màn hình biến mất.

## 20. Công việc nền và process death không nằm trong task tree RAM

Một quan hệ cha–con **chỉ có ý nghĩa khi process/runtime tương ứng còn tồn tại**. Khi hệ điều hành chấm dứt app, các task/coroutine trong bộ nhớ **không tự hồi sinh**.

| Mục tiêu | Android | iOS |
| --- | --- | --- |
| Load dữ liệu để render màn hình | `viewModelScope`, `repeatOnLifecycle` | SwiftUI `.task`, UIKit managed Task |
| Thao tác UI có thể hủy khi rời màn hình | Scope của view/VM | Task handle/View task modifier |
| Đồng bộ có thể được OS lên lịch sau này | WorkManager hoặc API nền phù hợp | BGTaskScheduler / background URLSession theo loại công việc |
| Dữ liệu phải tồn tại sau process death | Room/database/file với commit | Persistent store/file/Keychain theo chính sách |
| Tác vụ ghi có thể được retry | Outbox + requestId/idempotency | Outbox + requestId/idempotency |
| Tải lên tệp nền | WorkManager/OS network constraints tùy thiết kế | Background URLSession file upload theo contract |

**Không coi WorkManager và BGTaskScheduler là API “structured child của màn hình”.** Chúng có scheduler, giới hạn thực thi, stop/cancellation và persistence semantics riêng. WorkManager có thể khôi phục mô tả công việc theo policy, nhưng không có nghĩa object coroutine ban đầu còn sống.

### 20.1. Lưu local trước rồi đồng bộ sau

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant UI as Form
    participant VM as ViewModel
    participant Repo as Repository
    participant DB as Local DB + Outbox
    participant Worker as Background job
    participant API as Backend

    U->>UI: Nhấn Lưu
    UI->>VM: saveRequested(data)
    VM->>Repo: validate + commit
    Repo->>DB: Ghi báo cáo và lệnh outbox
    DB-->>Repo: Local commit OK
    Repo-->>VM: SavedLocally
    VM-->>UI: Đã lưu trên thiết bị, chờ đồng bộ
    Note over Worker,DB: Sau này khi OS cho chạy
    Worker->>DB: Đọc PENDING
    Worker->>API: Gửi với requestId ổn định
    API-->>Worker: Xác nhận
    Worker->>DB: Ghi SYNCED
~~~

Việc lưu file ảnh và row database **không tự nguyên tử với nhau**; nếu công việc cần cả hai, phải có staging/commit/recovery. Không báo đã lưu khi một bước cần thiết còn đang chạy.

### 20.2. `CoroutineWorker` cũng cần xử lý stop

Trong WorkManager, `CoroutineWorker.doWork()` là một suspend entry point, nhưng công việc có thể bị stop/hủy do ràng buộc hệ thống. Code cần:

- Kiểm tra cancellation;
- Không nuốt `CancellationException`;
- Giao dịch local nhất quán;
- Trả Success/Retry/Failure theo nghĩa đã xử lý thực;
- Không đếm “Job được chạy” là “Server đã đồng bộ”;
- Dùng ID thao tác ổn định để tránh ghi trùng khi retry.

Với iOS, BGTaskScheduler không bảo đảm thời điểm thực hiện; expiration handler/tín hiệu hủy phải được nối vào logic công việc phù hợp. Background URLSession có lifecycle truyền tải riêng, không phải child task SwiftUI được tự duy trì.

## 21. Resource ownership, giới hạn concurrency và backpressure

Structured concurrency giúp đợi/huỷ, nhưng nếu tạo **10.000 child** cùng tải ảnh thì vẫn có thể làm nghẽn mạng và bộ nhớ.

### 21.1. Giới hạn số công việc đang chạy

Một thiết kế nên đặt:

- Mức concurrency tối đa theo loại tài nguyên.
- Thứ tự ưu tiên foreground/background phù hợp.
- Queue có giới hạn cho ảnh và upload.
- Cancellation/timeout cho việc không còn cần thiết.
- Backpressure với stream dữ liệu hoặc danh sách dài.
- Chính sách partial failure, retry có giới hạn.

Không tự chọn con số tối đa 8 hoặc 16 cho mọi thiết bị; đo theo workload, network, OS và server.

### 21.2. Cẩn thận khi cấp phát tài nguyên trong child

Ví dụ mỗi child mở file, buffer và network connection. Nếu cha cancel:

- Child phải đóng file/socket đúng API.
- Group/scope đợi cleanup của child.
- Thông báo **“Đã hủy”** chỉ có ý nghĩa theo hợp đồng, không chứng minh mọi request server đã rollback.
- Không đặt cleanup bất đồng bộ kéo dài vô hạn trong phần được miễn cancellation.

### 21.3. Progress tổng hợp có ngữ nghĩa

Nếu 6/10 ảnh upload thành công:

- UI có thể hiển thị “6/10 ảnh đã xử lý; 4 ảnh đang chờ”.
- Không coi toàn bộ báo cáo đã SYNCED khi còn dữ liệu bắt buộc.
- Nếu chính sách partial success cho phép, hiển thị kết quả từng mục.
- Với screen reader, không phát announcement sau mỗi byte hoặc mỗi frame.

## 22. Race condition: task tree đúng vẫn có thể sai nghiệp vụ

### 22.1. Kết quả cũ đến sau kết quả mới

~~~text
T0: mở báo cáo A → Task A
T1: chuyển sang B → Task B
T2: Task B hoàn thành → UI hiện B
T3: Task A hoàn thành → UI bị ghi đè thành A (sai)
~~~

Giải pháp cần **identity gating**, cancellation và nguồn state đúng. Cancellation là một tối ưu để dừng việc không cần; nó **không thay** kiểm tra request/report ID khi render.

### 22.2. Account đổi giữa hai `await`

Người dùng đang ở tài khoản A, task tải quyền rồi await report. Trước khi report về, user chuyển B. Một task chỉ dựa vào `isActive` có thể vẫn chạy thành công nhưng thuộc **account cũ**.

Dùng:

~~~text
RequestContext = (accountId, reportId, requestGeneration)
→ lấy dữ liệu bằng quyền tương ứng
→ sau await đối chiếu context với session/UI hiện tại
→ chỉ render khi vẫn được phép và đúng identity
~~~

**Không** sử dụng token của B để gửi outbox báo cáo của A. Dữ liệu offline cũng cần phân vùng theo account.

### 22.3. Timeout sau khi backend đã ghi

Nếu thao tác upload/tạo báo cáo có thể đã được backend commit nhưng response bị mất:

- Hủy task UI **không rollback** backend.
- Retry với **requestId/idempotency key ổn định**.
- Khi có mạng, truy vấn trạng thái để đối chiếu nếu API hỗ trợ.
- Chỉ báo SYNCED khi đã có xác nhận hợp lệ và client lưu được state kết quả.

### 22.4. Cancellation và transaction

Một DB transaction có thể bị hủy giữa các lệnh. Nếu API transaction cung cấp atomicity, rollback/commit theo hợp đồng thư viện. Nếu còn file ảnh/tệp staging nằm ngoài transaction đó, cần cơ chế reconciliation.

Không dùng `NonCancellable` để làm “mọi transaction không bao giờ bị hủy” mà không đánh giá timeout, lỗi thiết bị hoặc nguồn lực.

## 23. Bảng so sánh Kotlin và Swift

| Câu hỏi | Kotlin coroutines (Android) | Swift concurrency (iOS) |
| --- | --- | --- |
| Đơn vị công việc async | `Job`, `Deferred`, coroutine | `Task`, child tasks |
| Scope con từ vựng | `coroutineScope` | `async let`, `withTaskGroup` |
| Số child động | `launch`/`async` trong coroutineScope | `group.addTask` |
| Có thể nhận kết quả | `async { ... }.await()` | `async let`, task group results |
| Thất bại sibling | Regular Job thường hủy sibling | Lỗi thoát throwing group body làm hủy child còn lại |
| Partial success | `supervisorScope`, xử lý lỗi từng child | Child trả Outcome, xử lý lỗi trong group |
| Parent cancellation | Hủy con qua Job hierarchy | Hủy con qua structured child hierarchy |
| Kiểm tra hủy | `ensureActive`, suspend cancellable APIs | `Task.checkCancellation`, `Task.isCancelled` |
| Tác vụ không cấu trúc | `GlobalScope`, scope mới tự tạo sai owner | `Task { }`, `Task.detached` |
| Scope theo màn hình | `viewModelScope`, `repeatOnLifecycle` | SwiftUI `.task`, UIKit managed Task |
| Đảm bảo sống qua process death | **Không** | **Không** |
| Cơ chế công việc nền | WorkManager/API OS | BGTaskScheduler, background URLSession |
| UI thread/actor | Main dispatcher/UI thread | MainActor |
| Chống stale result | Request ID, account ID, generation | Request ID, account ID, generation |

**Cảnh báo:** Đây là so sánh định hướng. Kotlin `SupervisorJob` và Swift `TaskGroup` **không** có chính sách exception giống hệt; `viewModelScope` và SwiftUI `.task` cũng không có cùng vòng đời.

## 24. Case study: dashboard và đồng bộ của FieldReports

### 24.1. Yêu cầu

Màn hình chính hiển thị:

- Danh sách biên bản người dùng được phép xem;
- Số báo cáo chờ đồng bộ;
- Thumbnail của những báo cáo có ảnh;
- Trạng thái mạng và tiến độ local upload.

Khi user đóng dashboard, tải thumbnail không còn quan trọng có thể hủy. Nhưng các bản nháp đã commit vẫn phải **được giữ trong database và hàng đợi đồng bộ**.

### 24.2. Chia nhóm công việc

~~~mermaid
flowchart TD
    VIEW["Dashboard UI owner"] --> LOAD["LoadDashboard: structured"]
    LOAD --> REPORTS["Load reports"]
    LOAD --> COUNT["Load pending count"]
    LOAD --> THUMBS["Load thumbnails<br/>partial failure allowed"]
    REPORTS --> DATA["Repository data"]
    COUNT --> DATA
    THUMBS --> CACHE["Image cache"]

    COMMIT["Save use case"] --> DB["Local commit"]
    DB --> OUTBOX["Persistent outbox"]
    OUTBOX --> BG["OS-managed background work"]
    BG --> SERVER["Backend"]
~~~

**Nhóm 1: phụ thuộc màn hình**

- Load list/count: nếu thiếu một phần bắt buộc, trả error state có nghĩa.
- Thumbnail: có thể dùng placeholder khi một ảnh lỗi.
- Khi rời dashboard, những request chỉ phục vụ màn hình được hủy đúng scope.
- Khi quay lại, đọc state đã lưu, không tin callback của view cũ.

**Nhóm 2: nghiệp vụ bền vững**

- Tạo/sửa báo cáo là use case có giao dịch local.
- Kết quả SavedLocally chỉ sau commit.
- Outbox sống trong storage, không trong một `Task` UI.
- Worker nền retry theo policy OS, có idempotency và account scope.

### 24.3. Tình huống thất bại

| Tình huống | Hành vi đúng |
| --- | --- |
| Thumbnail 3 lỗi | Placeholder cho 3; report list vẫn hiển thị nếu được phép |
| Quyền xem report bị thu hồi | Không render nội dung chưa được xác thực |
| User rời màn hình lúc load | Hủy tác vụ chỉ phục vụ màn hình; không giữ View cũ |
| User đổi tài khoản | Kết quả load của A không được render trong B |
| Lưu local thành công, mất mạng | Trạng thái SAVED_LOCALLY/PENDING_SYNC |
| Worker bị OS dừng | Outbox còn, không báo SYNCED |
| API đã xử lý nhưng timeout | Retry/đối chiếu cùng requestId, tránh trùng |
| Process bị kill | Khôi phục local report/outbox, không kỳ vọng task RAM còn |
| Một ảnh lớn gây quá tải | Giới hạn số tác vụ song song và buffer |

## 25. Kiểm thử cha–con, hủy và lỗi có kiểm soát

### 25.1. Android: test cancellation bằng runTest

Đoạn ví dụ trong một unit test dùng thư viện `kotlinx-coroutines-test`:

~~~kotlin
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlin.test.Test
import kotlin.test.assertTrue

class CancellationTest {
    @Test
    fun cancellingParentCancelsChild() = runTest {
        val childFinished =
            CompletableDeferred<Unit>()

        val parent = launch {
            coroutineScope {
                launch {
                    try {
                        awaitCancellation()
                    } finally {
                        childFinished.complete(Unit)
                    }
                }
            }
        }

        runCurrent()
        parent.cancelAndJoin()

        assertTrue(childFinished.isCompleted)
    }
}
~~~

Mục tiêu bài test là chứng minh child đã nhận hủy và chạy `finally`, **không** chỉ đo elapsed time. Với các test cần child thực sự đã khởi động, đồng bộ bằng scheduler/handshake rõ; không dùng `Thread.sleep(100)` để may rủi.

### 25.2. iOS: kiểm tra task tree có hủy đúng

Một tập test có thể dùng fake service có khả năng:

- Chờ bằng continuation/task-controlled gate;
- Ghi số lần started/completed/cancelled;
- Trả lỗi từ một child;
- Giữ child khác trong trạng thái chờ;
- Kiểm tra caller chỉ hoàn tất khi child cleanup xong;
- Xác nhận `withThrowingTaskGroup` không để child chạy mồ côi sau throw.

Swift Testing/XCTest có thể chạy những test async có kiểm soát, nhưng dùng timer thật có thể gây flaky. Hãy tránh giả định cancellation dừng ngay lập tức một mock không quan sát `Task.isCancelled`.

### 25.3. Ma trận kiểm thử chính

| Mã | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| **SC01** | Hai child độc lập hoàn thành | Cha ghép kết quả đúng |
| **SC02** | Regular Kotlin scope, một child lỗi | Scope lỗi và sibling được hủy |
| **SC03** | Kotlin supervisor, một thumbnail lỗi | Những thumbnail khác tiếp tục theo policy |
| **SC04** | Kotlin child bị cancel đơn lẻ | Cha/sibling không tự coi là lỗi chung |
| **SC05** | Parent bị cancel | Mọi child cấu trúc nhận hủy |
| **SC06** | Child không hợp tác với cancellation | Test phát hiện scope vẫn chờ; có deadline/giải pháp |
| **SC07** | Kotlin catch tổng quát | Không nuốt CancellationException |
| **SC08** | Kotlin timeout | Không nhầm hủy cha và timeout nghiệp vụ |
| **SC09** | Fragment view bị hủy | Collector view dừng; binding không bị truy cập |
| **SC10** | Fragment STOP rồi START | Collector được khởi động lại, không tạo lệnh ghi trùng |
| **SC11** | ViewModel bị clear | Công việc UI bị hủy theo scope |
| **SC12** | Swift async let, một child lỗi | Scope xử lý hủy sibling và không thoát sớm sai |
| **SC13** | Swift task group dynamic results | Kết quả được thu đúng dù thứ tự hoàn tất khác |
| **SC14** | Throwing group child lỗi | Lỗi propagation/cancel/cleanup đúng |
| **SC15** | Group nhận `cancelAll` | Child hợp tác dừng, group chờ kết thúc |
| **SC16** | Swift `.task(id:)` ID đổi | Task cũ nhận hủy, không render stale result |
| **SC17** | UIKit controller dismiss | Task chỉ phục vụ UI được cancel |
| **SC18** | Tác vụ mạng không cancel ngay | Không có kết luận sai về rollback server |
| **SC19** | Hai lần refresh dashboard | Không để result cũ đè result mới |
| **SC20** | User A sang B khi đang await | Không lộ/ghi dữ liệu sai account |
| **SC21** | Lưu local thành công rồi thoát app | Bản nháp và outbox còn |
| **SC22** | Worker nền bị stop/retry | Không đánh dấu SYNCED giả |
| **SC23** | API timeout sau commit | Idempotency tránh bản ghi trùng |
| **SC24** | Ảnh số lượng lớn | Có concurrency limit, tránh tăng RAM bất thường |
| **SC25** | Không có mạng | Lỗi retryable có phản hồi UI đúng |
| **SC26** | Process death giữa công việc UI | UI phục hồi từ storage, không tin task RAM còn |
| **SC27** | Một child cleanup lỗi | Tài nguyên được xử lý và lỗi có đường báo rõ |
| **SC28** | Nhiều output progress | TalkBack/VoiceOver không bị announcement spam |

### 25.4. Phân biệt test logic và test OS

Unit test với fake child giúp kiểm chứng **quan hệ cancellation và kết quả**. Nó không chứng minh:

- Hệ điều hành cấp thời gian cho WorkManager/BGTaskScheduler đúng lúc;
- Background URLSession hoạt động sau process termination;
- Một SDK blocking tự hỗ trợ cancellation;
- App được khôi phục đúng sau reboot;
- Server chưa commit khi client timeout.

Các điều này cần **integration, thiết bị thật và backend test** theo hợp đồng.

## 26. Những sai lầm thường gặp

**1. Coi `suspend` hoặc `async` là thread mới.** Chúng biểu diễn bất đồng bộ và điểm suspension; chọn executor/dispatcher đúng theo API và loại công việc.

**2. Khởi tạo child rồi bỏ `Job`/`Deferred`.** Không có người đợi/nhận lỗi, UI có thể báo thành công sai.

**3. Dùng `GlobalScope` cho màn hình Android.** Công việc không đi theo lifecycle; có thể giữ Activity và render kết quả cũ.

**4. Tạo `CoroutineScope(Job())` trong mỗi hàm mà không hủy.** Sinh các gốc lifetime độc lập không ai sở hữu.

**5. Nghĩ `supervisorScope` làm mọi lỗi biến mất.** Nó chỉ cô lập sibling failure; vẫn cần xử lý exception/result.

**6. Nuốt `CancellationException`.** Tác vụ lẽ ra dừng nhưng tiếp tục làm việc hoặc báo lỗi không đúng.

**7. Dùng `NonCancellable` cho toàn bộ luồng.** Làm việc không phản hồi hủy và có thể giữ resource.

**8. Dùng `CoroutineExceptionHandler` thay `try/catch`.** Handler không tự phục hồi transaction, không thu kết quả `Deferred`.

**9. Chạy side effect trong `repeatOnLifecycle` collector.** UI STARTED lại có thể tạo bản ghi hoặc upload trùng.

**10. Coi Swift `Task { }` là child của task gọi nó.** Task unstructured không tự hưởng parent cancellation.

**11. Dùng `Task.detached` chỉ vì muốn tránh MainActor.** Dễ mất context/ownership và rủi ro data race.

**12. Tin `cancelAll()` dừng mọi child ngay.** Child không hợp tác có thể tiếp tục; group vẫn đợi nó kết thúc.

**13. Dùng `[weak self]` rồi `guard let self` trước một `await` dài.** Strong reference tiếp tục giữ controller qua await trong nhiều trường hợp.

**14. Chỉ kiểm tra task còn active mà không kiểm tra report/account ID.** Result cũ có thể ghi đè UI mới.

**15. Cho rằng hủy client đồng nghĩa server rollback.** Cần idempotency, đối chiếu trạng thái và contract backend.

**16. Đặt upload bắt buộc sống qua process death trong viewModelScope/SwiftUI `.task`.** Cần persistence và scheduler nền của OS.

**17. Không giới hạn số child động.** Ảnh/network fan-out lớn có thể gây cạn bộ nhớ và throttling.

**18. Báo SAVED_LOCALLY/SYNCED ngay khi vừa enqueue task.** Phải chờ commit local hoặc xác nhận backend tương ứng.

**19. Sửa race bằng `delay(500)`.** Không có bảo đảm về thứ tự; cần identity/state và đồng bộ có cấu trúc.

**20. Chỉ test đường thành công.** Bỏ qua cancellation/error/timeout/process death là bỏ qua lý do chính dùng structured concurrency.

## 27. Bài tập thực hành

### 27.1. Đề bài

Ứng dụng **FieldReports** chạy trên Android và iOS có màn hình Dashboard:

- Tải danh sách báo cáo và số bản nháp đang chờ;
- Tải tối đa 30 thumbnail ảnh;
- Cho phép lưu biên bản khi offline;
- Khi người dùng rời dashboard, những yêu cầu tải chỉ phục vụ UI có thể hủy;
- Khi user đã bấm Lưu, dữ liệu phải bền vững và có thể đồng bộ sau;
- Có thể thay đổi tài khoản A sang B trong lúc mạng chậm;
- Server có thể xử lý thành công request nhưng client timeout.

Đội phát triển có bản thiết kế chưa hoàn chỉnh:

~~~text
Kotlin Android:
  GlobalScope.launch { loadReports(); render() }
  GlobalScope.async  { loadCount() }
  GlobalScope.launch { uploadSavedReport() }

Swift iOS:
  Task.detached { loadReports(); updateUI() }
  Task { thumbnail1() }
  Task { thumbnail2() }

Cả hai:
  Khi người dùng bấm Lưu, hiện ngay "Đã đồng bộ".
  Khi user đóng màn hình, giả định tất cả task tự hủy.
  Khi timeout, retry upload bằng requestId mới.
~~~

**Yêu cầu:**

1. Phân tích **ít nhất 8 lỗi hoặc rủi ro** của thiết kế.
2. Vẽ cây task cho nhóm Dashboard; tách rõ task nghiệp vụ lưu/đồng bộ.
3. Viết Kotlin `coroutineScope` ghép list/count. Giải thích xử lý nếu một child lỗi.
4. Viết Kotlin `supervisorScope` cho thumbnail partial failure, không nuốt cancellation.
5. Chọn `viewModelScope`, `viewLifecycleOwner.repeatOnLifecycle`, WorkManager theo trách nhiệm; giải thích vì sao.
6. Viết Swift `async let` cho list/count và `withThrowingTaskGroup` cho thumbnail.
7. Giải thích vì sao `Task { }` và `Task.detached` **không mặc nhiên là child** của task tạo ra chúng.
8. Mô tả khác biệt giữa `CancellationException` Kotlin và `Task.checkCancellation()` Swift khi code bị hủy.
9. Thiết kế kiểm tra `accountId`, `reportId`, generation sau mỗi điểm await có nguy cơ kết quả cũ.
10. Đặt state rõ `SAVING`, `SAVED_LOCALLY`, `PENDING_SYNC`, `SYNCED`, `FAILED`.
11. Nêu cơ chế idempotency khi upload timeout nhưng backend có thể đã commit.
12. Đề xuất ít nhất 10 test, gồm sibling failure, supervisor, cancel, timeout, stale result, background retry và process death.

### 27.2. Gợi ý tự đối chiếu

<details>
<summary>Mở gợi ý sau khi tự giải</summary>

**Ownership:** Dashboard load đi theo scope của màn hình; hai child list/count là structured children. Thumbnail là partial result: một ảnh lỗi không bắt buộc hủy toàn bộ, nhưng hủy dashboard cần lan tới tất cả. Save use case phải commit local và đưa work vào persistent outbox; background sync độc lập với view.

**Kotlin:** coroutineScope với async + await cho list/count. Supervisor scope với try/catch bên trong mỗi child; CancellationException phải rethrow. Trong Fragment thu thập `StateFlow` theo `viewLifecycleOwner.repeatOnLifecycle`, không tạo báo cáo mới trong block restart.

**Swift:** async let cho số tác vụ cố định; TaskGroup cho số ảnh động. Throwing group thất bại nếu lỗi thoát body; cần partial outcome nếu ảnh lỗi được phép. Task unstructured cần owner/cancel, không tự hưởng quan hệ cha–con.

**Bất biến nghiệp vụ:** Chỉ SAVED_LOCALLY sau local commit; SYNCED sau server acknowledgment. Retry giữ requestId, kiểm tra account/reportId và quyền. Cancel UI không đồng nghĩa rollback server.

**Kiểm thử:** Child failure cancels sibling; supervisor giữ sibling; parent cancellation; cleanup; TaskGroup waits for all; view stop/start; account switch; stale response; worker retry; process death; large image batch; no network.

</details>

## 28. Checklist triển khai

- [ ] Biết phân biệt concurrency, parallelism và suspension.
- [ ] Với mọi công việc async, xác định **owner, scope, lifetime và kết quả**.
- [ ] Vẽ được quan hệ parent–child cho những tác vụ bắt buộc sống/kết thúc cùng nhau.
- [ ] Không tạo `GlobalScope` hoặc unstructured Task vô chủ trong UI code.
- [ ] Với Kotlin, dùng `coroutineScope` cho kết quả phải có đủ các phần.
- [ ] Dùng `supervisorScope`/SupervisorJob khi nghiệp vụ cho phép sibling failure độc lập.
- [ ] Không nuốt `CancellationException`; biết cơ chế cleanup khi cancel.
- [ ] Có xử lý timeout và lỗi riêng, không lẫn với hủy từ lifecycle.
- [ ] `viewModelScope` dùng đúng trách nhiệm; không coi nó bền qua process death.
- [ ] Fragment thu thập Flow theo **view lifecycle**, không dùng binding đã hủy.
- [ ] `repeatOnLifecycle` không chứa lệnh ghi bị chạy lại ngoài ý muốn.
- [ ] Với Swift, dùng `async let` khi số child cố định.
- [ ] Với Swift, dùng TaskGroup cho số child động và có giới hạn concurrency khi cần.
- [ ] Biết task group luôn đợi child trước khi thoát; cancellation là hợp tác.
- [ ] Không nhầm Swift `Task { }` với child task; Task detached phải có owner.
- [ ] UIKit Task được quản lý/hủy theo vòng đời và ý nghĩa nghiệp vụ.
- [ ] SwiftUI `.task(id:)` được gắn với view, không dùng làm worker bền vững.
- [ ] UI được cập nhật trên MainActor/main thread, nhưng vẫn cần identity gating.
- [ ] Result đến muộn không ghi đè report/account mới.
- [ ] Local commit, pending sync và server acknowledgment là ba mốc khác nhau.
- [ ] Công việc cần qua process death có **persistent outbox** và scheduler OS đúng hợp đồng.
- [ ] Retry thao tác ghi dùng requestId/idempotency; không tin client cancellation = server rollback.
- [ ] Tác vụ mạng/ảnh có giới hạn song song và cleanup tài nguyên.
- [ ] Có test deterministic cho child success/failure/cancel/timeout.
- [ ] Có integration/device test cho WorkManager/BGTaskScheduler, process death, account switch và offline.
- [ ] Không log token, nội dung báo cáo, ảnh hoặc dữ liệu cá nhân khi debug concurrency.

## Tài liệu tham khảo chính thức

1. [Kotlin — Coroutines basics](https://kotlinlang.org/docs/coroutines-basics.html).
2. [Kotlin — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html).
3. [Kotlin — Coroutine exceptions handling](https://kotlinlang.org/docs/exception-handling.html).
4. [Kotlin — CoroutineScope API](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines/-coroutine-scope/).
5. [Kotlin — coroutineScope API](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines/coroutine-scope.html).
6. [Kotlin — supervisorScope API](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines/supervisor-scope.html).
7. [Kotlin — async API](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines/async.html).
8. [Kotlin — launch API](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines/launch.html).
9. [Android Developers — Kotlin coroutines on Android](https://developer.android.com/kotlin/coroutines).
10. [Android Developers — Use coroutines with lifecycle-aware components](https://developer.android.com/topic/libraries/architecture/coroutines).
11. [Android Developers — Coroutines and patterns for Android](https://developer.android.com/kotlin/coroutines/coroutines-best-practices).
12. [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
13. [Android Developers — Threading in CoroutineWorker](https://developer.android.com/develop/background-work/background-tasks/persistent/threading/coroutineworker).
14. [Swift — Concurrency in The Swift Programming Language](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/concurrency/).
15. [Swift — TaskGroup](https://developer.apple.com/documentation/swift/taskgroup).
16. [Swift — ThrowingTaskGroup](https://developer.apple.com/documentation/swift/throwingtaskgroup).
17. [Swift — Task](https://developer.apple.com/documentation/swift/task).
18. [Swift — MainActor](https://developer.apple.com/documentation/swift/mainactor).
19. [SwiftUI — View.task](https://developer.apple.com/documentation/swiftui/view/task(priority:_:)).
20. [SwiftUI — View.task(id:priority:_:)](https://developer.apple.com/documentation/swiftui/view/task(id:priority:_:)).
21. [Apple — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks).
22. [Apple — URLSession background transfers](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background).

**Ghi nhớ:** Structured concurrency là **hợp đồng về vòng đời và kết quả**, không chỉ là cú pháp chạy nhiều việc cùng lúc. Tác vụ con phải có cha, cancellation phải được xử lý hợp tác, lỗi phải có chính sách rõ, và dữ liệu cần tồn tại sau khi ứng dụng đóng phải được lưu bền vững ngoài task tree trong RAM. Hãy chọn scope theo trách nhiệm và xác nhận đúng từng mốc **đã lưu trên thiết bị** hay **đã đồng bộ**.
