# Kotlin coroutines với suspend, scope, dispatcher và cancellation

## 1. Bài toán: ứng dụng di động phải phản hồi khi công việc chưa kết thúc

Một màn hình Android không thể đợi vài giây để tải dữ liệu rồi mới nhận thao tác chạm. Khi người dùng mở danh sách công việc, ứng dụng có thể đồng thời thực hiện yêu cầu mạng, đọc database, xử lý ảnh và theo dõi trạng thái đồng bộ. Những việc này có thời gian hoàn thành không chắc chắn. Nếu thực hiện đồng bộ trên **main thread**, giao diện có thể bị giật, không phản hồi hoặc xảy ra **Application Not Responding (ANR)**.

**Kotlin coroutines** cung cấp cách tổ chức công việc bất đồng bộ bằng mã có cấu trúc gần với mã tuần tự. Nhưng viết được một hàm **suspend** không tự bảo đảm ứng dụng nhanh, an toàn hoặc không rò rỉ công việc. Cần hiểu đủ bốn thành phần của đề bài: **suspend**, **scope**, **dispatcher** và **cancellation**.

Ví dụ xuyên suốt: ứng dụng giả định **FieldNotes** cho kỹ thuật viên hiện trường. Màn hình báo cáo có chức năng mở công việc A, tải chi tiết qua mạng, đọc bản nháp offline, kiểm tra ảnh, lưu cục bộ và lên lịch đồng bộ. Người dùng có thể chuyển sang công việc B, khóa máy, mất kết nối hoặc rời ứng dụng giữa lúc yêu cầu A đang chạy. Ứng dụng cần giữ UI phản hồi nhanh, không hiển thị dữ liệu A trên B, không hủy công việc lưu đã cam kết và không gửi báo cáo trùng.

Bài thuộc chương **Đồng thời và bất đồng bộ** của module **MOBILE_APPLICATION_DEVELOPMENT**, trong phạm vi thiết kế, kiểm thử và phát hành Android/iOS, sử dụng SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời cân nhắc giải pháp đa nền tảng. Kotlin coroutines được trình bày chủ yếu cho Android/Kotlin; phần cuối đối chiếu ngắn với mô hình bất đồng bộ của iOS.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **bất đồng bộ, đồng thời, song song, thread và coroutine**.
2. Giải thích **suspend** là điểm có thể tạm dừng mà không buộc phải chặn thread, và không đồng nghĩa tự chạy trên nền.
3. Chọn **launch**, **async/await**, **coroutineScope** và **supervisorScope** phù hợp.
4. Sử dụng **CoroutineScope, Job, parent/child relationship** và structured concurrency.
5. Chọn **Dispatchers.Main, IO, Default** và **withContext** theo công việc thật.
6. Xử lý **cancellation hợp tác**, exception propagation, timeout và cleanup đúng.
7. Gắn coroutine với **viewModelScope, lifecycleScope, repeatOnLifecycle** và UI Compose.
8. Tách request thuộc màn hình khỏi **lưu dữ liệu bền vững và đồng bộ có thể phục hồi**.
9. Kiểm thử coroutine bằng **kotlinx-coroutines-test** với lịch chạy có thể kiểm soát, không chờ thời gian thực.

**Giới hạn phiên bản:** các ví dụ minh họa khái niệm phổ biến của Kotlin, kotlinx.coroutines và AndroidX. Tên artifact, phiên bản API, toolchain và chính sách Android có thể đổi; khi tích hợp thật cần kiểm tra bản Kotlin/Coroutines, Lifecycle, Compose, WorkManager và minSdk tương thích. Mã có interface giả định sẽ được nêu rõ, không phải project build độc lập.

## 2. Phân biệt concurrency, parallelism, asynchrony và blocking

| Khái niệm | Ý nghĩa | Ví dụ FieldNotes |
|---|---|---|
| **Bất đồng bộ (asynchronous)** | Bắt đầu việc và nhận kết quả sau thay vì chặn luồng gọi cho tới kết quả | Chờ API công việc A trả dữ liệu. |
| **Đồng thời (concurrent)** | Nhiều việc có thể tiến triển xen kẽ trong cùng khoảng thời gian | Tải thông tin A và đọc bản nháp trong lúc UI vẫn phản hồi. |
| **Song song (parallel)** | Nhiều tính toán chạy thật sự cùng lúc trên nhiều tài nguyên xử lý | Hai bộ xử lý ảnh dùng các CPU core khác nhau. |
| **Blocking** | Giữ thread không làm việc khác trong khi đợi | Gọi Thread.sleep hoặc đọc I/O blocking trên main thread. |
| **Suspension** | Tạm dừng coroutine để runtime có thể dùng thread cho việc khác | delay hoặc chờ API suspend phù hợp. |
| **Cancellation** | Yêu cầu ngừng công việc; code hợp tác để kết thúc | Người dùng rời màn hình B thì hủy request đọc B không còn cần. |

**Coroutine không đồng nghĩa một thread riêng.** Nhiều coroutine có thể dùng chung một dispatcher và một tập thread. Một coroutine có thể chạy trên main thread khi xử lý UI, rồi chuyển sang IO cho công việc blocking và trở về main để phát state.

### 2.1. Timeline: đợi mà không giữ main thread

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant M as Main dispatcher
    participant R as Repository / network
    U->>M: Chọn công việc A
    M->>R: Gọi suspend load(A)
    Note over M: Coroutine có thể suspend, main xử lý UI khác
    U->>M: Cuộn danh sách / chạm Back
    R-->>M: Kết quả A hoặc cancellation
    M->>M: Chỉ cập nhật state nếu request còn hợp lệ
~~~

Đây là **mô hình khái niệm**, không có nghĩa mọi thư viện network đều tự chạy trên một thread cụ thể. Thư viện HTTP bất đồng bộ có thể đăng ký callback và resume coroutine mà không chiếm một thread trong thời gian chờ; còn API I/O blocking sẽ cần được gọi ở dispatcher phù hợp.

## 3. Hàm suspend là gì và không phải là gì?

Một hàm có từ khóa **suspend** được phép gọi các hàm suspend khác và có thể tạm dừng rồi tiếp tục mà vẫn giữ cấu trúc điều khiển như biến cục bộ hoặc nhánh try/catch. Nó được gọi từ **coroutine** hoặc từ một hàm suspend khác trong ngữ cảnh hợp lệ.

~~~kotlin
import kotlinx.coroutines.delay

suspend fun fetchReportTitle(reportID: String): String {
    delay(200)
    return "Báo cáo " + reportID
}
~~~

**delay** là suspension hợp tác với cancellation, không phải Thread.sleep. Trong ví dụ giả lập này, không có network thật; tham số **200** là độ trễ minh họa, không phải thời gian API bảo đảm.

### 3.1. Những hiểu lầm về suspend

| Khẳng định | Đúng/sai và lý do |
|---|---|
| “suspend tự tạo thread nền” | **Sai.** Chạy trên dispatcher của coroutine gọi, trừ khi code chuyển context. |
| “suspend nghĩa là không chặn” | **Không luôn đúng.** Nội dung hàm vẫn có thể gọi Thread.sleep hoặc API blocking. |
| “suspend giúp return kết quả như code tuần tự” | **Đúng** trong luồng coroutine, với điều kiện nắm rõ exception/cancellation. |
| “delay(1000) và Thread.sleep(1000) tương đương” | **Sai.** delay suspend, Thread.sleep chặn thread. |
| “mọi lần gọi suspend chắc chắn xảy ra suspension” | **Sai.** Có thể hoàn thành ngay mà không suspend. |
| “gọi suspend từ main là nguy hiểm” | **Tùy nội dung.** API main-safe có thể được gọi trực tiếp từ viewModelScope/Main. |
| “tạo nhiều suspend function là có song song” | **Sai.** Gọi tuần tự sẽ đợi từng kết quả; cần cấu trúc đồng thời chủ đích. |

### 3.2. Ví dụ suspend nhưng vẫn chặn thread: không nên

~~~kotlin
suspend fun wrongWaitForNetwork() {
    // SAI: chặn thread hiện tại, kể cả nếu coroutine chạy trên Main.
    Thread.sleep(2_000)
}
~~~

Thay bằng **API mạng suspend không chặn** hoặc xử lý I/O blocking trên dispatcher thích hợp. Không thay mọi Thread.sleep thành delay nếu mục đích thật sự là đọc file/sử dụng SDK blocking: **delay không tự thực hiện I/O**.

## 4. Coroutine builders: launch, async và await

Từ một **CoroutineScope**, có hai công cụ nền tảng:

- **launch** khởi chạy coroutine, trả về **Job** để quan sát hoàn thành hoặc yêu cầu cancel; thích hợp cho công việc không cần một giá trị kết quả trực tiếp ở nơi gọi.
- **async** khởi chạy coroutine, trả về **Deferred<T>**; gọi **await** trong coroutine khác để nhận giá trị hoặc exception.

~~~kotlin
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.async
import kotlinx.coroutines.launch

fun startExample(scope: CoroutineScope) {
    val job = scope.launch {
        val title = fetchReportTitle("A")
        println(title)
    }

    val deferred = scope.async {
        fetchReportTitle("B")
    }

    scope.launch {
        val titleB = deferred.await()
        println(titleB)
    }

    // job và deferred có quan hệ với scope và lifetime tương ứng.
}
~~~

Đây là ví dụ cách gọi, **không phải mẫu kiến trúc tối ưu** để tách những công việc liên quan thành ba coroutine tùy tiện. Nếu công việc A/B cùng tạo thành một thao tác, nên tổ chức chúng trong **coroutineScope** của một use case, để lỗi và cancellation được quản lý có cấu trúc.

### 4.1. Không dùng async khi không cần giá trị song song

~~~kotlin
// Tuần tự: đọc A xong mới đọc B.
suspend fun sequential(): Pair<String, String> {
    val a = fetchReportTitle("A")
    val b = fetchReportTitle("B")
    return a to b
}
~~~

~~~kotlin
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope

// Đồng thời có cấu trúc: hai tác vụ con cùng thuộc một thao tác.
suspend fun concurrent(): Pair<String, String> = coroutineScope {
    val a = async { fetchReportTitle("A") }
    val b = async { fetchReportTitle("B") }
    a.await() to b.await()
}
~~~

**coroutineScope** sẽ đợi các con hoàn tất trước khi return. Nếu một child thất bại bằng exception thông thường, theo quy tắc thông thường nó có thể khiến scope và các child còn lại bị cancel. Điều đó thích hợp khi hai phần cùng thuộc một kết quả **all-or-nothing**, nhưng không phù hợp với mọi tác vụ độc lập.

### 4.2. await không chặn thread theo cách Thread.join blocking

Khi một **Deferred** chưa xong, **await** suspend coroutine gọi cho tới khi có kết quả; nó không đồng nghĩa giữ main thread chờ. Nhưng code chạy sau await vẫn có thể làm tính toán nặng nếu không được đặt ở dispatcher phù hợp.

## 5. Structured concurrency: scope là ranh giới sở hữu

**Structured concurrency** giúp một thao tác cha biết các công việc con thuộc nó; khi cha bị hủy, các con cũng nhận yêu cầu hủy. Cấu trúc này tránh những yêu cầu mạng/observer còn chạy dù màn hình hoặc nghiệp vụ tạo chúng đã kết thúc.

~~~mermaid
flowchart TD
    VM["ViewModel Job"] --> UI["Coroutine load báo cáo A"]
    UI --> NETWORK["Child: request API"]
    UI --> CACHE["Child: đọc cache"]
    VM --> OBS["Coroutine quan sát StateFlow"]
    VM -. "onCleared: cancel children" .-> UI
    VM -. "onCleared: cancel children" .-> OBS
    REPO["Repository / bền vững theo policy"] --> WORK["WorkManager cho sync tồn tại sau màn hình"]
~~~

Sơ đồ cố ý tách **công việc đọc cho UI** và **công việc đồng bộ bền vững**. Không phải mọi coroutine phải được gắn vào ViewModel: phạm vi cần phản ánh **thời hạn nghiệp vụ**.

### 5.1. Scope gồm những gì?

Về khái niệm, **CoroutineScope** mang một **CoroutineContext** chứa những phần như **Job**, **CoroutineDispatcher** và các phần tử context khác. Job tạo quan hệ cha-con; Dispatcher ảnh hưởng đến nơi phần code có thể chạy.

~~~kotlin
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob

fun makeTemporaryScope(): CoroutineScope {
    return CoroutineScope(SupervisorJob() + Dispatchers.Default)
}
~~~

Đây chỉ là cách tạo scope ở mức thấp. **Ai tạo scope phải có trách nhiệm hủy scope khi owner kết thúc**. Trong Android UI, nên ưu tiên **viewModelScope** hoặc **lifecycleScope** thay vì tự tạo một scope riêng rồi quên cancel.

### 5.2. Nguy cơ của GlobalScope

**GlobalScope.launch** không có parent được ràng buộc trực tiếp với màn hình hoặc use case hiện tại. Nếu lạm dụng cho công việc UI, request có thể tiếp tục sau khi người dùng rời màn hình, gây rò rỉ state/callback và cập nhật sai.

Không dùng GlobalScope như “giải pháp” cho việc **coroutine bị hủy khi Back**. Nếu nhiệm vụ phải tiếp tục sau màn hình, hãy xác định owner thích hợp: **repository có application scope quản lý rõ** cho tác vụ chỉ cần tồn tại trong tiến trình, hoặc **WorkManager** khi cần cơ chế công việc bền vững theo policy của Android.

## 6. Job, parent-child và supervisor

Mỗi coroutine được khởi chạy thường có một **Job**. Job có thể ở trạng thái active, cancelling, completed/cancelled; nó hỗ trợ **cancel**, **join** và phản ánh kết quả hoàn thành.

| Tổ chức | Khi một child thất bại bằng exception thông thường | Khi parent bị cancel |
|---|---|---|
| **coroutineScope** | Thường làm scope thất bại và hủy sibling; exception lan tới caller | Các child nhận cancellation. |
| **supervisorScope** | Lỗi của một child không tự hủy sibling độc lập | Các child vẫn bị cancel theo parent. |
| **SupervisorJob** trong một scope | Child failure không tự làm các sibling của SupervisorJob bị hủy | Khi SupervisorJob bị cancel, các child bị cancel. |
| **Job thông thường** | Child failure thường ảnh hưởng parent/anh em theo cơ chế structured concurrency | Children bị hủy theo parent. |

### 6.1. Hai tải dữ liệu phụ thuộc nhau: coroutineScope

~~~kotlin
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope

suspend fun loadRequiredParts(
    loadMetadata: suspend () -> String,
    loadPermissions: suspend () -> Set<String>
): Pair<String, Set<String>> = coroutineScope {
    val metadata = async { loadMetadata() }
    val permissions = async { loadPermissions() }
    metadata.await() to permissions.await()
}
~~~

Nếu cả metadata và permissions **đều cần** để hiển thị chi tiết hợp lệ, thất bại của một phần khiến thao tác không có kết quả hoàn chỉnh. Trong mô hình này, cancellation của các tác vụ con phù hợp với kết quả tất cả-hoặc-không.

### 6.2. Hai phần độc lập: supervisorScope và xử lý lỗi riêng

~~~kotlin
import kotlinx.coroutines.async
import kotlinx.coroutines.supervisorScope

suspend fun loadIndependentCards(
    loadNews: suspend () -> String,
    loadTips: suspend () -> String
): Pair<Result<String>, Result<String>> = supervisorScope {
    val news = async { runCatchingNonCancellation { loadNews() } }
    val tips = async { runCatchingNonCancellation { loadTips() } }
    news.await() to tips.await()
}

suspend inline fun <T> runCatchingNonCancellation(
    crossinline block: suspend () -> T
): Result<T> {
    return try {
        Result.success(block())
    } catch (cancel: kotlinx.coroutines.CancellationException) {
        throw cancel
    } catch (error: Exception) {
        Result.failure(error)
    }
}
~~~

Ví dụ áp dụng **Result** cho hai card tùy chọn; lỗi của news không cần làm tips thất bại. Chú ý **CancellationException phải được ném tiếp**, không biến thành Result.failure rồi cho công việc tiếp tục như một lỗi HTTP bình thường. Trong trường hợp **async** tạo child thực sự thất bại ngoài block bắt lỗi, supervisorScope không tự xử lý lỗi: cần await/handler thích hợp và chính sách UI tương ứng.

### 6.3. Supervisor không có nghĩa bỏ qua mọi lỗi

Một **SupervisorJob** có thể ngăn một child làm sập sibling khác, nhưng công việc thất bại vẫn cần **logging an toàn, state lỗi, retry hoặc thông điệp phù hợp**. Nếu một exception không được xử lý trong launch, nó có thể được báo qua coroutine exception handling, kể cả khi sibling không bị cancel. **CoroutineExceptionHandler không phải nơi để biến lỗi thành thành công**.

## 7. CoroutineContext và lựa chọn dispatcher

**CoroutineDispatcher** quyết định cách công việc được dispatch lên thread/worker. Lựa chọn theo **bản chất công việc**, không theo tên hàm.

| Dispatcher | Dành cho | Không nên |
|---|---|---|
| **Dispatchers.Main** | Cập nhật state liên quan UI, điều phối interaction, gọi suspend API main-safe | Chạy mã giải mã ảnh/CPU nặng hoặc I/O blocking dài. |
| **Dispatchers.Main.immediate** | Một số trường hợp cần chạy ngay khi đã ở Main, tránh dispatch dư | Dùng không suy xét gây reentrancy/hành vi khó theo dõi. |
| **Dispatchers.IO** | I/O blocking như một SDK đọc file hoặc JDBC-style API blocking | Dùng như mặc định cho mọi tính toán CPU nặng. |
| **Dispatchers.Default** | Tính toán CPU-bound như transform ảnh nặng, mã hóa/giải mã quy mô lớn | Giữ thread chờ một network call blocking không có lý do. |
| **Dispatchers.Unconfined** | Trường hợp rất đặc thù, chủ yếu hiểu mô hình/test | Dùng làm dispatcher UI hoặc giả định thread ổn định sau suspension. |

**Main** trên Android cần thành phần dispatcher main tương ứng (thường do kotlinx-coroutines-android cung cấp trong app có Android runtime). Trong unit test JVM thuần, cần cấu hình **TestDispatcher** qua **Dispatchers.setMain/resetMain** hoặc cơ chế test tương ứng; không mặc định có Android Looper thật.

### 7.1. Main-safe repository

Một repository được thiết kế **main-safe** cho phép ViewModel gọi từ Main mà không block UI; chính repository chịu trách nhiệm chuyển những đoạn **blocking I/O** ra IO khi cần.

~~~kotlin
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

interface BlockingDraftStorage {
    fun readDraft(reportID: String): String?
}

class DraftRepository(
    private val storage: BlockingDraftStorage,
    private val ioDispatcher: CoroutineDispatcher = Dispatchers.IO
) {
    suspend fun loadDraft(reportID: String): String? =
        withContext(ioDispatcher) {
            storage.readDraft(reportID)
        }
}
~~~

**storage.readDraft** là API blocking giả định. Nếu database/thư viện mạng đã có **suspend API** main-safe, đừng tự động bọc thêm withContext(IO) chỉ theo thói quen: cần hiểu implementation và hợp đồng threading của thư viện.

### 7.2. withContext không tạo một job tách rời

~~~kotlin
suspend fun preparePhoto(
    sourceBytes: ByteArray,
    cpuDispatcher: CoroutineDispatcher
): ByteArray = withContext(cpuDispatcher) {
    // Minh họa: hàm này cần triển khai thuật toán thật.
    resizeOrCompress(sourceBytes)
}

fun resizeOrCompress(sourceBytes: ByteArray): ByteArray {
    return sourceBytes // Placeholder, không thực hiện xử lý ảnh thực tế.
}
~~~

**withContext** chuyển ngữ cảnh thực thi cho một đoạn công việc rồi trả kết quả về caller; nó **không tách công việc ra khỏi parent Job**. Khi parent bị cancel, việc chuyển dispatcher cũng tuân theo quy tắc cancellation. CPU loop bên trong vẫn cần có checkpoint nếu tính toán dài để phản hồi hủy nhanh.

### 7.3. Bảng quyết định nhanh

~~~mermaid
flowchart TD
    A["Có một công việc trong coroutine"] --> Q{"Đoạn code có chặn thread?"}
    Q -- "Có, I/O blocking" --> IO["withContext(IO) hoặc dispatcher phù hợp"]
    Q -- "Không" --> C{"Tính toán CPU nặng?"}
    C -- "Có" --> DEF["withContext(Default), thêm cancellation checkpoint"]
    C -- "Không" --> UI{"Cập nhật UI / state gần UI?"}
    UI -- "Có" --> MAIN["Main và API main-safe"]
    UI -- "Không" --> API["Giữ context hiện tại theo hợp đồng API"]
    IO --> LIFE["Đảm bảo owner scope và cancellation"]
    DEF --> LIFE
    MAIN --> LIFE
    API --> LIFE
~~~

## 8. Android: viewModelScope cho công việc thuộc màn hình

**viewModelScope** gắn coroutine với lifetime của **ViewModel**. Khi ViewModel được clear, các coroutine thuộc scope sẽ nhận cancellation. Nó thường thích hợp để:

- Tải dữ liệu phục vụ màn hình khi có lựa chọn bản ghi mới.
- Điều phối validation, refresh và cập nhật trạng thái UI.
- Thực hiện một command ngắn do người dùng kích hoạt với chính sách khi màn hình đóng rõ ràng.
- Kết hợp các Flow từ repository để tạo UI state.

Tuy nhiên, ViewModel **không sống mãi**: khi destination bị pop và owner ViewModelStore bị clear, viewModelScope bị cancel. Do đó **không giao công việc đồng bộ bắt buộc phải hoàn thành sau khi rời màn hình** cho viewModelScope rồi cho rằng nó sẽ tiếp tục ngay cả sau process death.

### 8.1. Ví dụ: đổi A sang B và hủy request cũ

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch

interface ReportReader {
    suspend fun loadReport(reportID: String): Report
}

data class Report(val id: String, val title: String)

sealed interface ReportUiState {
    data object Idle : ReportUiState
    data object Loading : ReportUiState
    data class Content(val report: Report) : ReportUiState
    data class Error(val message: String) : ReportUiState
}

class ReportViewModel(
    private val reader: ReportReader
) : ViewModel() {
    private val _state =
        MutableStateFlow<ReportUiState>(ReportUiState.Idle)
    val state: StateFlow<ReportUiState> = _state

    private var selectedReportID: String? = null
    private var loadJob: Job? = null

    fun selectReport(reportID: String) {
        selectedReportID = reportID
        loadJob?.cancel()
        loadJob = viewModelScope.launch {
            _state.value = ReportUiState.Loading
            try {
                val report = reader.loadReport(reportID)
                if (selectedReportID == reportID) {
                    _state.value = ReportUiState.Content(report)
                }
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                if (selectedReportID == reportID) {
                    _state.value =
                        ReportUiState.Error("Không tải được báo cáo")
                }
            }
        }
    }
}
~~~

**Giải thích:** một lần chọn B sẽ cancel coroutine tải A; mã còn kiểm tra **selectedReportID** để bảo vệ khi backend/callback cũ hoàn tất muộn hoặc cancellation chưa dừng phần việc thật. Interface ReportReader phải tuân thủ hợp đồng cancellation phù hợp; nếu một SDK blocking không hỗ trợ cancellation, cần bridge và xử lý kết quả đến muộn rõ hơn.

Đây là **mẫu một thao tác tải cho UI**, chưa có cơ chế debounce hay cache. Trong UI sản xuất, nếu chọn cùng ID liên tục, cân nhắc bỏ yêu cầu lặp hoặc giữ cached state; nếu cập nhật selectedReportID từ nhiều thread, cần xác định actor/serialization thay vì giả định thao tác này luôn ở Main.

### 8.2. Lifecycle của ViewModel khác lifecycle của Activity/Fragment View

Android có thể tái tạo Activity/Fragment view do thay đổi cấu hình. ViewModel với owner phù hợp thường có thể được giữ qua một số dạng recreation, còn một Fragment View cũ đã bị hủy. **Đừng giữ tham chiếu EditText, View, Activity hoặc Fragment ViewBinding trong ViewModel**: ngoài nguy cơ leak còn có nguy cơ cập nhật view đã bị hủy.

ViewModel nên phát **UI state**, để view hiện hành quan sát và render. Lệnh navigation/notification cần owner và one-shot semantics rõ, không phát lại vô hạn chỉ vì collector mới xuất hiện.

## 9. Android: lifecycleScope và repeatOnLifecycle cho collector UI

**lifecycleScope** gắn coroutine với LifecycleOwner; **repeatOnLifecycle** chạy một block khi lifecycle đạt trạng thái tối thiểu và hủy block khi lifecycle xuống dưới trạng thái đó. Điều này hữu ích cho **thu thập Flow để render UI** mà không tiếp tục cập nhật màn hình đã dừng.

### 9.1. Fragment: quan sát theo viewLifecycleOwner

~~~kotlin
import android.os.Bundle
import android.view.View
import androidx.fragment.app.Fragment
import androidx.fragment.app.viewModels
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.launch

class ReportsFragment : Fragment(R.layout.fragment_reports) {
    private val model: ReportViewModel by viewModels()

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        super.onViewCreated(view, savedInstanceState)

        viewLifecycleOwner.lifecycleScope.launch {
            viewLifecycleOwner.repeatOnLifecycle(
                Lifecycle.State.STARTED
            ) {
                model.state.collect { state ->
                    renderReportState(state)
                }
            }
        }
    }

    private fun renderReportState(state: ReportUiState) {
        // Render lên ViewBinding của view hiện hành.
    }
}
~~~

**fragment_reports** là layout giả định và cần resource được khai báo; ví dụ không định nghĩa ViewBinding. Trong Fragment nên chọn **viewLifecycleOwner** thay vì lifecycle của Fragment để collector không giữ/cập nhật view cũ sau **onDestroyView**. Trạng thái **STARTED** thường phù hợp cho UI hiển thị; nếu có lý do cần RESUMED (ví dụ API tương tác khi đang foreground), phải giải thích rõ và kiểm thử.

### 9.2. repeatOnLifecycle không phải “pause một lần rồi tiếp tục từ đúng dòng”

Khi lifecycle rời trạng thái tối thiểu, block bên trong **repeatOnLifecycle** bị cancel; khi vào lại, block được **khởi chạy lại**. Điều này có thể làm đăng ký lại collector, thực hiện lại code đặt trong block và nhận giá trị hiện tại của **StateFlow**.

**Không đặt command gửi thanh toán, ghi báo cáo hoặc cấp quyền trong repeatOnLifecycle** chỉ vì muốn thao tác chạy khi app hiện. Nếu dùng Flow cold có side effect như fetch mạng ở upstream, mỗi lần collect lại có thể chạy lại tác vụ. Tầng repository nên có caching/sharing và idempotency phù hợp.

### 9.3. Compose: lifecycle-aware state collection

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun ReportScreen(model: ReportViewModel) {
    val uiState by model.state.collectAsStateWithLifecycle()

    when (val state = uiState) {
        ReportUiState.Idle -> Text("Chọn báo cáo")
        ReportUiState.Loading -> Text("Đang tải")
        is ReportUiState.Content -> Text(state.report.title)
        is ReportUiState.Error -> Text(state.message)
    }
}
~~~

**collectAsStateWithLifecycle** là API thuộc AndroidX lifecycle-runtime-compose; nó giúp collect Flow theo lifecycle thích hợp và chuyển thành Compose State. Nó **không** biến một request mạng thành công việc bền vững hay giải quyết mọi vấn đề cancellation trong repository. UI có thể được recomposed nhiều lần; command không nên chạy trực tiếp bên trong nhánh render.

## 10. Coroutine trong Compose: LaunchedEffect và rememberCoroutineScope

Compose cung cấp những scope/effect phục vụ việc hiển thị:

| Công cụ | Lifetime/trigger | Tình huống thích hợp |
|---|---|---|
| **LaunchedEffect(key)** | Vào composition, hủy/restart khi key thay đổi, hủy khi rời composition | Tải nội dung có thể hủy theo ID, animation hoặc effect UI có điều kiện. |
| **rememberCoroutineScope()** | Scope thuộc composition, được dùng trong callback UI và cancel khi rời | Snackbar, scroll animation, công việc UI ngắn khi nhấn nút. |
| **viewModelScope** | Theo lifetime ViewModel | Điều phối business action và nguồn dữ liệu của màn hình. |
| **WorkManager** | Theo chính sách scheduler Android, có thể khôi phục job | Đồng bộ/processing cần tiếp tục vượt khỏi lifetime màn hình theo yêu cầu. |

### 10.1. LaunchedEffect theo identity

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect

@Composable
fun ReportDetails(
    reportID: String,
    loadForDisplay: suspend (String) -> Unit
) {
    LaunchedEffect(reportID) {
        loadForDisplay(reportID)
    }
}
~~~

Khi đổi từ A sang B, coroutine tải dữ liệu theo A được yêu cầu hủy và effect mới cho B chạy. **LaunchedEffect** không bảo đảm việc từ chối mọi kết quả A đến muộn; tầng dữ liệu vẫn cần cơ chế cancellation/ID check. Trong ứng dụng thật, thường prefer ViewModel nhận **selectReport** rồi phát state; LaunchedEffect có thể gọi hàm điều phối đó khi destination/ID đổi, thay vì đặt business transaction trực tiếp trong effect.

### 10.2. rememberCoroutineScope cho tương tác thuộc UI

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.rememberCoroutineScope
import kotlinx.coroutines.launch

@Composable
fun ExampleScrollAction(
    animateScrollToTop: suspend () -> Unit
) {
    val uiScope = rememberCoroutineScope()

    Column {
        Button(onClick = {
            uiScope.launch {
                animateScrollToTop()
            }
        }) {
            Text("Lên đầu danh sách")
        }
    }
}
~~~

Đây là hành động **chỉ có ý nghĩa khi UI hiện hữu**, nên hủy khi composable rời composition là hợp lý. **Không thay animateScrollToTop bằng enqueue báo cáo bắt buộc**: đó là nghiệp vụ khác lifetime.

## 11. Cancellation: hợp tác, có cấu trúc và có ngữ nghĩa

Một coroutine không bị “giết thread” ngay lập tức khi gọi **cancel()**. Cancellation là một **yêu cầu**: những điểm suspension có khả năng hủy hoặc những đoạn code chủ động kiểm tra Job sẽ phản hồi bằng exception cancellation và kết thúc. Code blocking/CPU loop không kiểm tra có thể tiếp tục chạy một thời gian.

### 11.1. Đường truyền cancellation

~~~mermaid
flowchart TD
    OWNER["ViewModel / UI owner"] --> JOB["Parent Job"]
    JOB --> NET["Child request mạng"]
    JOB --> CACHE["Child đọc cache"]
    OWNER -- "clear / cancel" --> CANCEL["Job được yêu cầu cancel"]
    CANCEL --> NET
    CANCEL --> CACHE
    NET --> EXIT["CancellationException / cleanup / kết thúc"]
    CACHE --> EXIT
    EXIT --> DONE["Không cập nhật state của owner đã hết hiệu lực"]
~~~

Khi parent bị cancel, children thường nhận cancellation. **CancellationException** là tín hiệu kết thúc công việc theo điều phối, không phải một lỗi nghiệp vụ mà UI luôn cần hiện snackbar. Ngoại lệ là khi sản phẩm yêu cầu thông báo “người dùng đã hủy” tại một lệnh được điều phối rõ ràng; khi đó có thể có event riêng mà không nuốt cancellation.

### 11.2. delay phản hồi cancel

~~~kotlin
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.CoroutineScope

fun startPoll(scope: CoroutineScope) = scope.launch {
    while (true) {
        delay(1_000) // Có cancellation checkpoint.
        println("Poll khi owner còn sống")
    }
}
~~~

Coroutine dừng khi Job của scope/coroutine bị cancel và **delay** ném CancellationException. Tuy nhiên, polling đều đặn như vậy thường không phải giải pháp tối ưu cho việc cập nhật server trên mobile: ưu tiên nguồn push/Flow, caching, lifecycle và scheduler theo nhu cầu.

### 11.3. CPU loop: chủ động kiểm tra cancellation

~~~kotlin
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import kotlinx.coroutines.Dispatchers

suspend fun processLargeBatch(items: List<Int>): Long =
    withContext(Dispatchers.Default) {
        val context = currentCoroutineContext()
        var result = 0L

        for ((index, item) in items.withIndex()) {
            if (index % 128 == 0) context.ensureActive()
            result += item.toLong() * item.toLong()
        }
        result
    }
~~~

**ensureActive()** ném CancellationException khi Job không còn active. Tần suất kiểm tra là lựa chọn kỹ thuật theo khối lượng CPU; ví dụ mỗi 128 item chỉ mang tính minh họa. Với những thuật toán có thể xử lý một item rất lâu, cần kiểm tra bên trong thao tác đó hoặc chia thành các phần nhỏ hơn.

### 11.4. yield và isActive

**yield()** vừa tạo cơ hội nhường thực thi vừa là điểm kiểm tra cancellation. **isActive** là trạng thái để code quyết định thoát theo cách riêng. Không viết vòng **while(true)** làm CPU bận rồi tin rằng Job.cancel sẽ ngay lập tức dừng mọi chỉ thị.

## 12. Catch exception mà không nuốt cancellation

Đây là một lỗi nguy hiểm vì **CancellationException là một loại Exception**. Khi code bắt **Exception** và trả một giá trị mặc định mà không ném lại cancellation, công việc có thể bị coi là lỗi thường hoặc tiếp tục dù owner đã hết hiệu lực.

### 12.1. Phản ví dụ

~~~kotlin
suspend fun wrongLoad(): String {
    return try {
        fetchReportTitle("A")
    } catch (error: Exception) {
        "Báo cáo mặc định" // Có thể vô tình nuốt CancellationException.
    }
}
~~~

### 12.2. Cách bắt hợp lý

~~~kotlin
import kotlinx.coroutines.CancellationException

suspend fun safeLoad(): Result<String> {
    return try {
        Result.success(fetchReportTitle("A"))
    } catch (cancel: CancellationException) {
        throw cancel
    } catch (error: Exception) {
        Result.failure(error)
    }
}
~~~

Khi cần **Result**, bảo toàn cancellation là điều quan trọng. **runCatching { suspendCall() }** cũng bắt Throwable theo API Kotlin và có thể bắt cancellation; nếu sử dụng, cần có helper hoặc quy ước ném lại CancellationException. Đừng tự động biến mọi exception thành “mất mạng”: lỗi parse, dữ liệu không hợp lệ, 401/403, timeout, lỗi lập trình và cancellation có semantics khác nhau.

### 12.3. Cancellation do người dùng khác lỗi máy chủ

| Trường hợp | Phản ứng phù hợp |
|---|---|
| Người dùng rời màn hình đọc A | Cancel request/UI collector còn thuộc A; thường không hiện lỗi A sau khi rời. |
| Người dùng bấm Hủy upload chưa cam kết | Dừng công việc nếu có thể, hiển thị kết quả trạng thái thực tế. |
| Request timeout | Có thể cho retry, xác minh backend trước khi retry giao dịch quan trọng. |
| Server trả 401/403 | Xác thực/quyền không hợp lệ, không retry vô hạn như lỗi mạng. |
| Server trả 5xx | Có thể retry theo backoff/constraints nếu thao tác idempotent. |
| Process bị hệ thống kill | Không kỳ vọng coroutine sống tiếp; phục hồi công việc quan trọng qua storage/scheduler. |

## 13. Cleanup trong finally và NonCancellable

Khi coroutine bị cancel, **finally** vẫn có cơ hội chạy để đóng tài nguyên theo cấu trúc control flow. Nếu cleanup chỉ là thao tác đồng bộ ngắn, có thể làm trực tiếp. Nếu cần gọi **hàm suspend** trong cleanup, coroutine đã cancel có thể khiến lệnh đó lập tức ném CancellationException; lúc ấy có thể cân nhắc **withContext(NonCancellable)** cho phần thật sự thiết yếu.

~~~kotlin
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.withContext

suspend fun useTemporarySession(session: TemporarySession) {
    try {
        session.open()
        session.perform()
    } finally {
        withContext(NonCancellable) {
            session.close()
        }
    }
}

interface TemporarySession {
    suspend fun open()
    suspend fun perform()
    suspend fun close()
}
~~~

Đây là **ví dụ về cấu trúc cleanup**, không khuyến nghị mọi network call trong finally đều dùng NonCancellable. **NonCancellable** khiến phần cleanup không nhận yêu cầu cancel thông thường; nếu close treo vô hạn, app vẫn có thể kẹt trong đoạn cleanup. Hãy giữ cleanup **ngắn, hữu hạn, theo tài nguyên**; chọn API close đồng bộ nếu hợp lý, hoặc có timeout nội bộ/giới hạn riêng theo contract.

**Không bao toàn bộ upload hoặc tải dữ liệu bằng NonCancellable** chỉ để ngăn người dùng rời màn hình làm hủy; công việc bền vững phải được thiết kế ở tầng thích hợp.

## 14. Timeout và tác vụ có thời hạn

Đặt timeout giúp một thao tác không giữ UI chờ vô hạn. **withTimeout** hoặc **withTimeoutOrNull** thuộc coroutine API giúp đặt thời hạn cho các suspension/công việc hợp tác với cancellation.

~~~kotlin
import kotlinx.coroutines.withTimeoutOrNull

suspend fun loadWithDeadline(
    reader: ReportReader,
    reportID: String
): Report? {
    return withTimeoutOrNull(5_000) {
        reader.loadReport(reportID)
    }
}
~~~

Trong ví dụ này, **null** có thể biểu thị timeout hoặc có thể lẫn với kết quả hợp lệ nếu hàm bên trong cũng trả null. Với API cần phân biệt thành công, timeout, thiếu bản ghi và lỗi nghiệp vụ, hãy dùng **sealed result** rõ hơn. Đây cũng chỉ là thời hạn của thao tác suspend; một SDK blocking không hợp tác với cancellation có thể vẫn giữ tài nguyên và cần xử lý đặc thù.

### 14.1. withTimeout ném TimeoutCancellationException

**withTimeout** ném **TimeoutCancellationException**, là một dạng CancellationException. Khi muốn chuyển timeout thành một lỗi nghiệp vụ có thể hiển thị, cần bắt timeout ở **ranh giới cụ thể** sau khi xác định công việc có thể hủy, nhưng vẫn ném tiếp cancellation của parent.

Ví dụ nếu dùng withTimeoutOrNull cho thao tác đọc có kết quả non-null thì có thể tránh trộn exception propagation với lỗi thông thường. Tuy nhiên, **timeout không chứng minh request server chưa thực thi**. Đặc biệt với **lệnh ghi**, server có thể đã lưu biên bản rồi client mới timeout; retry phải dùng **idempotency key/đối soát** để tránh tạo bản ghi trùng.

### 14.2. Backoff và retry

Chỉ retry những lỗi được xác định là có thể retry, ví dụ lỗi mạng tạm thời; không retry vô hạn 401/403, lỗi parse bất biến hoặc request đã bị user cancel. Dùng **delay** có backoff để không chặn thread, có số lần thử hoặc giới hạn chính sách, và kiểm tra cancellation giữa các lần.

~~~kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay

suspend fun <T> retryTemporaryFailure(
    maxAttempts: Int,
    shouldRetry: (Exception) -> Boolean,
    operation: suspend () -> T
): T {
    require(maxAttempts > 0)
    var attempt = 0

    while (true) {
        attempt += 1
        try {
            return operation()
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (error: Exception) {
            if (attempt >= maxAttempts || !shouldRetry(error)) {
                throw error
            }
            delay(attempt * 300L)
        }
    }
}
~~~

Ví dụ dùng backoff tuyến tính để dễ học, **không phải chiến lược retry chuẩn cho mọi backend**. Hệ thống thật thường cân nhắc **exponential backoff, jitter, Retry-After, tính idempotent và giới hạn pin/mạng**. Với công việc offline bền vững, WorkManager có retry/constraints thích hợp hơn một vòng lặp vô hạn còn sống trong ViewModel.

## 15. Exceptions trong launch, async và CoroutineExceptionHandler

**CoroutineExceptionHandler** được dùng trong những ngữ cảnh xử lý exception không được bắt ở coroutine tương ứng. Nó không phải một try/catch toàn cục khiến mọi child hoặc Deferred trở thành thành công.

### 15.1. launch

Nếu một coroutine **launch** ném exception không được xử lý, exception có thể lan qua Job hierarchy và được báo qua handler của coroutine có trách nhiệm cuối. Điều đó có thể hủy siblings nếu dùng quan hệ parent-child thông thường. Trong ViewModel, nên bắt **lỗi nghiệp vụ mong đợi** và phát UI state, còn cancellation ném tiếp.

### 15.2. async

**async** lưu kết quả/exception trong **Deferred**; **await** có thể ném exception đó. Nhưng nếu async là child trong **coroutineScope** thông thường, failure cũng có thể cancel parent ngay, nên **không** mặc định rằng chỉ cần bọc await trong try/catch là đủ cô lập lỗi. Nếu các việc độc lập cần tiếp tục, dùng **supervisorScope** và xử lý lỗi riêng theo cấu trúc.

### 15.3. Những gì handler không thay thế

- Validation của dữ liệu và phân loại HTTP lỗi.
- Retry có điều kiện.
- Cancellation hợp tác và cleanup.
- UI state lỗi có thông điệp phù hợp.
- Báo cáo crash/log không chứa dữ liệu riêng tư.
- Quản lý idempotency của thao tác ghi.

**Đừng dùng một handler như cách “bắt mọi exception rồi bỏ qua”.** Lỗi không được xử lý vẫn cần triage, đặc biệt khi biểu mẫu đã báo lưu nhưng repository thất bại.

## 16. Từ API callback cũ sang suspend

Không phải SDK Android hoặc thư viện bên thứ ba nào cũng cung cấp một hàm suspend. Một số API trả kết quả bằng callback:

~~~text
legacyLookup.find(reportID, onSuccess, onError)
    → trả về một handle để cancel
    → callback có thể được gọi sau vài giây
~~~

Để dùng nó trong coroutine, Kotlin có **suspendCancellableCoroutine**. Mục tiêu là:

1. Suspend mà không block thread chờ callback.
2. Resume với dữ liệu hoặc exception khi SDK báo kết quả.
3. Nếu coroutine bị cancel, truyền cancellation cho SDK qua handle (nếu SDK hỗ trợ).
4. Xử lý callback trả về khi màn hình đã rời và tránh resume hai lần.

### 16.1. Mẫu chuyển một callback thành suspend

~~~kotlin
import java.util.concurrent.atomic.AtomicBoolean
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException
import kotlinx.coroutines.suspendCancellableCoroutine

interface CancelHandle {
    fun cancel()
}

interface LegacyLookup {
    fun find(
        reportID: String,
        callback: (Result<Report>) -> Unit
    ): CancelHandle
}

suspend fun LegacyLookup.awaitReport(
    reportID: String
): Report = suspendCancellableCoroutine { continuation ->
    val completed = AtomicBoolean(false)
    val handle = find(reportID) { result ->
        if (completed.compareAndSet(false, true) && continuation.isActive) {
            result.onSuccess { value ->
                continuation.resume(value)
            }.onFailure { error ->
                continuation.resumeWithException(error)
            }
        }
    }

    continuation.invokeOnCancellation {
        completed.set(true)
        handle.cancel()
    }
}
~~~

**Giả định quan trọng:** LegacyLookup trong ví dụ về mặt nghiệp vụ phải là **callback một lần** (one-shot); AtomicBoolean giúp bỏ callback trùng, còn handle.cancel phải idempotent và cơ chế resume/cancel của SDK phải phù hợp. **Kiểm tra isActive rồi resume** không tự loại bỏ hoàn toàn mọi race giữa hủy và trả kết quả; ở API thật cần đối chiếu ngữ nghĩa CancellableContinuation, cân nhắc tryResume theo phiên bản coroutines hoặc adapter được thư viện cung cấp, và viết test race. Việc continuation bị cancel cũng **không tự cancel yêu cầu gốc** nếu handle.cancel không thật sự hủy.

### 16.2. Callback liên tục không dùng một continuation một lần

Nếu SDK phát **nhiều giá trị** (vị trí GPS, thay đổi kết nối, camera frames), không dùng một suspendCancellableCoroutine rồi resume nhiều lần. Có thể dùng **callbackFlow**, đăng ký listener và giải phóng ở **awaitClose**.

~~~kotlin
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.callbackFlow

interface ChangeListener {
    fun onChanged(value: String)
}

interface LegacyObserver {
    fun register(listener: ChangeListener)
    fun unregister(listener: ChangeListener)
}

fun LegacyObserver.observeChanges(): Flow<String> = callbackFlow {
    val listener = object : ChangeListener {
        override fun onChanged(value: String) {
            trySend(value)
        }
    }

    register(listener)
    awaitClose {
        unregister(listener)
    }
}
~~~

**awaitClose** cần gỡ listener chính xác, kể cả khi collector bị cancel. Nếu đăng ký/cancel listener yêu cầu main thread hoặc một lifecycle đặc thù, phải tuân theo contract SDK. **trySend** có thể thất bại khi channel đã đóng hoặc quá tải, nên một nguồn sự kiện không được phép mất dữ liệu cần cơ chế buffer/backpressure phù hợp và xử lý kết quả. Không mặc định callbackFlow luôn mang semantics “mỗi event được xử lý chính xác một lần”.

### 16.3. Vì sao không dùng runBlocking để bọc callback trên UI?

**runBlocking** chặn thread gọi cho tới khi coroutine hoàn thành. Nó hữu ích trong một số main function hoặc bridge/test có bối cảnh rất đặc biệt, nhưng **không nên gọi trên Android main thread** để “đợi một API suspend”. Làm vậy có thể khiến UI đóng băng hoặc deadlock khi callback cần main thread để hoàn thành.

## 17. Flow, StateFlow và SharedFlow: luồng dữ liệu khác một lần suspend

Một hàm **suspend** thường biểu diễn một thao tác trả về một kết quả hoặc exception. **Flow<T>** biểu diễn **nhiều giá trị theo thời gian**. Trong ứng dụng di động, Flow thích hợp để quan sát danh sách báo cáo trong database, trạng thái kết nối hoặc UI state.

| Công cụ | Ngữ nghĩa nổi bật | Ví dụ |
|---|---|---|
| **suspend fun load(id)** | Một lần gọi, một kết quả | Tải chi tiết công việc B. |
| **Flow<T>** | Chuỗi giá trị, thường **cold** theo mặc định khi tạo bằng flow | Observe những thay đổi database. |
| **StateFlow<T>** | Hot state có **giá trị hiện tại** và phát cập nhật trạng thái | Loading/Content/Error của màn hình. |
| **SharedFlow<T>** | Hot broadcast với replay/buffer tùy cấu hình | Sự kiện/ tín hiệu nhiều collector; cần policy delivery. |
| **Channel<T>** | Gửi/nhận item qua channel với capacity/buffer | Hàng đợi trong tiến trình cho producer-consumer; không tự là storage bền vững. |

**Flow và coroutine liên quan nhưng không đồng nhất.** Một Flow cold có thể chạy lại producer cho mỗi collector. StateFlow có thể phục vụ nhiều collector nhưng không nên dùng làm hàng đợi giao dịch đã cam kết. SharedFlow/Channel cũng không bảo đảm giao việc qua process death; những nghiệp vụ bền vững cần database/scheduler.

### 17.1. Đọc database một cách khai báo

~~~kotlin
import kotlinx.coroutines.flow.Flow

interface ReportDao {
    fun observeReports(): Flow<List<Report>>
}

class ReportsRepository(private val dao: ReportDao) {
    val reports: Flow<List<Report>> = dao.observeReports()
}
~~~

**ReportDao** là hợp đồng minh họa; trong sản phẩm có thể được Room tạo implementation. Nếu hai màn hình cùng collect cold Flow có upstream tốn kém, cần xác định cơ chế chia sẻ và caching phù hợp. Với Room, quan sát dữ liệu khác với việc gửi request mạng; không mặc định một flow database sẽ làm đồng bộ server.

### 17.2. stateIn trong ViewModel

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn

class ReportsListViewModel(
    repository: ReportsRepository
) : ViewModel() {
    val reports: StateFlow<List<Report>> =
        repository.reports.stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = emptyList()
        )
}
~~~

**WhileSubscribed(5_000)** có thể giữ upstream active một khoảng thời gian ngắn sau khi subscriber cuối rời, hữu ích khi cấu hình/điều hướng thay đổi nhanh. Con số chỉ là ví dụ UX, **không phải thời gian tối ưu cho mọi app**. StateFlow bắt đầu bằng emptyList có thể làm UI không phân biệt **chưa tải** với **thật sự không có báo cáo**; sản phẩm thường nên dùng sealed UI state có Loading/Empty/Error nếu cần.

### 17.3. collectLatest khi kết quả cũ không còn cần

~~~kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.collectLatest

suspend fun renderSearchResults(
    queries: Flow<String>,
    search: suspend (String) -> List<Report>,
    show: suspend (List<Report>) -> Unit
) {
    queries.collectLatest { query ->
        val items = search(query)
        show(items)
    }
}
~~~

Nếu query mới đến trong lúc search/show query cũ còn suspend, block cũ bị cancel và block mới chạy. Điều này **phù hợp cho tìm kiếm UI** cần kết quả mới nhất. Nhưng **không dùng collectLatest để thực hiện những lệnh lưu giao dịch** mà mỗi giá trị phải được ghi: lệnh cũ bị hủy có thể làm mất dữ liệu. Với tìm kiếm gõ nhanh, còn có thể thêm debounce/distinctUntilChanged theo chính sách.

### 17.4. flowOn và bối cảnh upstream

Trong Flow thông thường, **flowOn(dispatcher)** thay bối cảnh của phần upstream trước nó; downstream collector vẫn chạy trong context collector. Không gọi **withContext(IO) { emit(...) }** tùy tiện bên trong một **flow { }** nếu vi phạm context preservation của Flow. Dùng operator, flowOn và nguồn dữ liệu có hợp đồng threading đúng:

~~~kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.flowOn

fun transformForDisplay(
    source: Flow<List<Report>>
): Flow<List<String>> =
    source.map { reports ->
        reports.map { report -> report.title.uppercase() }
    }.flowOn(Dispatchers.Default)
~~~

Chỉ dùng Default nếu transform thực sự đáng kể về CPU; một phép map nhỏ không nhất thiết phải chuyển dispatcher. Với nguồn dữ liệu đã main-safe, đừng thêm nhiều lần chuyển context không cần thiết.

## 18. Race condition và cập nhật state đồng thời

Khi hai coroutine xử lý cùng một biến hoặc bản ghi, kết quả có thể phụ thuộc thứ tự hoàn thành. **Dispatcher.Default/IO** không tự bảo vệ khỏi data race, còn viewModelScope trên Main chỉ đơn giản hóa một số loại cập nhật UI, không thay transaction của database.

### 18.1. Ví dụ nguy hiểm: read-modify-write

~~~kotlin
// Không an toàn khi nhiều coroutine cùng tăng một biến có thể thay đổi.
var completedCount = 0

// Trong các coroutine khác nhau:
completedCount = completedCount + 1
~~~

Hai coroutine có thể cùng đọc một giá trị rồi ghi lại, làm mất một lần tăng. Giải pháp phụ thuộc dữ liệu:

- **MutableStateFlow.update** cho cập nhật state dạng hàm nguyên tử phù hợp.
- **Mutex** cho một đoạn critical section trong tiến trình.
- **Actor/channel** hoặc một bộ điều phối tuần tự nếu có nhiều command.
- **Database transaction** và constraint khi cần đảm bảo dữ liệu bền vững.
- **Idempotency/backend validation** khi liên quan giao dịch qua mạng.

### 18.2. StateFlow.update cho UI counter

~~~kotlin
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.update

class ProgressCounter {
    private val _completed = MutableStateFlow(0)
    val completed = _completed

    fun increment() {
        _completed.update { old -> old + 1 }
    }
}
~~~

Đây là counter minh họa trong **một tiến trình**. Nó không thay yêu cầu transaction nếu lưu số lượng vật tư hoặc số bản nháp đã gửi; các state bền vững không thể dựa vào MutableStateFlow trong RAM.

### 18.3. Mutex cho trạng thái chia sẻ

~~~kotlin
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

class LocalSequence {
    private val mutex = Mutex()
    private var nextValue = 1L

    suspend fun takeNext(): Long = mutex.withLock {
        val result = nextValue
        nextValue += 1
        result
    }
}
~~~

**Mutex.withLock** không khóa thread theo cơ chế Thread.sleep trong lúc chờ lấy mutex; coroutine chờ có thể suspend. Tuy nhiên, critical section vẫn nên **ngắn**; đừng giữ mutex qua một network request dài. Ví dụ chỉ an toàn trong phạm vi **một instance trong một process**; ID của giao dịch thực tế nên được tạo bằng cơ chế bền vững/duy nhất phù hợp, không dựa vào một counter RAM như trên.

### 18.4. Kết quả A đến muộn sau B

Một loại race quan trọng với UI:

~~~text
T0: Người dùng mở A  → load(A) bắt đầu.
T1: Người dùng mở B  → load(A) cancel, load(B) bắt đầu.
T2: load(B) hoàn thành, UI hiển thị B.
T3: Callback của A vẫn báo thành công do SDK không hủy kịp.
~~~

Nếu không kiểm tra **request ID/generation**, kết quả A có thể ghi đè UI B. Giải pháp là **cancel + kiểm tra identity trước khi phát state**; không tin cancellation sẽ luôn ngăn mọi callback sau đó. Nếu cần quản lý nhiều request tới cùng bản ghi, có thể dùng generation token để phân biệt những lượt tải khác nhau dù ID giống nhau.

## 19. Lưu trữ ngoại tuyến, dữ liệu đã cam kết và WorkManager

Nếu một kỹ thuật viên bấm **Lưu bản nháp**, ứng dụng phải bảo vệ nội dung khỏi việc màn hình bị đóng hoặc tiến trình kết thúc sau khi đã báo thành công. Một coroutine trong viewModelScope có thể giúp điều phối hành động, nhưng **cam kết lưu thuộc về repository và storage bền vững**.

### 19.1. Ranh giới công việc

| Công việc | Scope/cơ chế thường thích hợp | Lý do |
|---|---|---|
| Hiển thị spinner và fetch chi tiết A | viewModelScope hoặc LaunchedEffect theo màn hình | Không còn cần khi rời/đổi A, có thể cancel. |
| Thu thập StateFlow để render Fragment View | viewLifecycleOwner.lifecycleScope + repeatOnLifecycle | Không update view đã bị hủy. |
| Scroll animation hoặc snackbar | rememberCoroutineScope/LaunchedEffect | Chỉ có nghĩa khi UI còn hiện diện. |
| Lưu nháp trên thiết bị | Domain/repository command, transaction và xác nhận trước khi báo thành công | Dữ liệu phải bền vững trước khi UI nói đã lưu. |
| Đồng bộ hàng đợi khi app vào nền/khôi phục sau kill | WorkManager và nguồn dữ liệu persistent khi đáp ứng tiêu chí | Không phụ thuộc ViewModel còn sống. |
| Camera preview, cảm biến thuộc màn hình | Scope theo lifecycle tài nguyên và quyền tương ứng | Cần đóng khi UI không còn tương tác hoặc OS yêu cầu. |
| Một request HTTP đồng bộ duy nhất | Coroutine được owner rõ, có timeout/cancel/retry | Tránh thread blocking và kết quả đến muộn. |

**WorkManager không bảo đảm tác vụ chạy đúng một giây cụ thể**; OS quyết định lịch theo constraints, pin và chính sách nền. Nó có thể retry theo backoff/điều kiện và giữ yêu cầu công việc bền vững theo contract, nhưng vẫn cần backend idempotency và ghi nhận tiến độ đúng. Khi user **force-stop**, có những hạn chế riêng của Android; không hứa job chạy ngay trong trạng thái đó.

### 19.2. Ví dụ CoroutineWorker

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException
import java.io.IOException

class PendingDraftSyncWorker(
    appContext: Context,
    params: WorkerParameters
) : CoroutineWorker(appContext, params) {
    override suspend fun doWork(): Result {
        return try {
            val app = applicationContext as FieldNotesApplication
            app.syncPendingDrafts()
            Result.success()
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (io: IOException) {
            Result.retry()
        } catch (error: Exception) {
            Result.failure()
        }
    }
}
~~~

**FieldNotesApplication** là application class giả định có **suspend fun syncPendingDrafts()**; dự án thật nên dùng dependency injection và WorkerFactory phù hợp thay vì cast tùy tiện. **IOException** là lỗi retry minh họa; hệ thống thật phải phân loại cả HTTP error, timeout và những tình huống không thể retry. Trong CoroutineWorker, **cancellation và stop signal** cần được tôn trọng; không nuốt CancellationException.

### 19.3. Một lần nhấn Gửi có thể có hai kết quả khác nhau

1. App phát request gửi báo cáo A.
2. Backend lưu A thành công.
3. Phản hồi bị mất vì mạng ngắt; coroutine client timeout.
4. WorkManager retry sau khi có mạng.

Nếu request không có **ID/idempotency key ổn định** hoặc server không có cách đối soát, retry có thể tạo A lần thứ hai. Cancellation và structured concurrency **không giải quyết exactly-once delivery qua mạng**. Cần hợp đồng nghiệp vụ idempotent, database local ghi trạng thái **đang chờ xác minh** và hiển thị “Đã đồng bộ” **chỉ sau khi được xác nhận**.

### 19.4. Android và iOS khác nhau ở scheduler

Trên iOS, Swift concurrency có **async/await, Task và cancellation**, còn lịch background chịu các API như **BGTaskScheduler** và background modes theo yêu cầu. Không giả định một Task iOS sẽ tiếp tục sau khi app bị OS terminate. Khi chọn Flutter/React Native hoặc Kotlin Multiplatform, **business logic có thể chia sẻ**, nhưng Android WorkManager và chính sách nền của iOS vẫn phải được thiết kế/kiểm thử theo nền tảng.

## 20. Quyền truy cập, camera và tài nguyên thuộc lifecycle

Không nên coi mọi callback camera/permission là một luồng network suspend. Camera preview, quét mã và tác vụ định vị có **vòng đời tài nguyên, permission và threading** riêng.

### 20.1. Camera scanner trong FieldNotes

~~~mermaid
flowchart TD
    U["Người dùng chọn Quét mã"] --> PERM{"Quyền camera hiện hợp lệ?"}
    PERM -- "Không" --> ASK["Giải thích / xin quyền theo API hệ điều hành"]
    ASK --> PERM
    PERM -- "Có" --> START["Bắt đầu camera/scanner theo lifecycle"]
    START --> RESULT["Callback kết quả quét"]
    RESULT --> VALID["Kiểm tra định dạng và quyền dữ liệu"]
    VALID --> STATE["Cập nhật field state với ID bản ghi đúng"]
    START --> STOP["Rời màn hình / permission thu hồi"]
    STOP --> CLEAN["Hủy collection, giải phóng camera session"]
~~~

**Không dùng GlobalScope** để giữ camera session “sống” khi UI đóng. Nếu callback scanner được chuyển sang Flow, cần unregister listener trong awaitClose và dừng preview theo lifecycle thực tế. Quyền camera có thể bị thu hồi ở Settings; đọc lại trạng thái quyền khi cần thay vì tin một boolean đã lưu.

### 20.2. Cancellation không được làm mất bản nháp

Tình huống người dùng nhập mã thủ công, sau đó mở scanner rồi rời màn hình:

- Coroutine thuộc scanner có thể cancel và giải phóng camera.
- Giá trị mã đã ghi bền vững vẫn phải còn trong repository.
- Raw input chưa cam kết cần được xử lý theo chính sách autosave/explicit save, không để callback onStop tự quyết định mọi thứ.
- Không tự tạo một request gửi server vì scanner trả về giá trị mới.

## 21. Lỗi giao diện do exception, timeout và cancellation bị nhập nhằng

Một màn hình có thể hiển thị **Loading, Content, Empty, Error, Offline, PendingSync**. Một lỗi phổ biến là gộp tất cả trường hợp không có response vào **Error("Mất mạng")**.

| Sự kiện thực tế | UI state hoặc hành động thích hợp |
|---|---|
| Request còn chờ, màn hình vẫn hiển thị | Loading có thể hủy, không block main. |
| User rời A khi request A chưa xong | Cancel, không hiện lỗi A trên B. |
| Repository trả danh sách rỗng hợp lệ | Empty, không báo exception. |
| Không có mạng nhưng có bản nháp đã lưu | Content offline + nhãn trạng thái dữ liệu. |
| Request timeout trước khi biết server có ghi hay chưa | PendingVerification/Retry có đối soát; không kết luận thất bại tuyệt đối. |
| API trả 403 | Không có quyền, không tự retry vô hạn. |
| Lỗi parse dữ liệu | Error nội bộ có kiểm soát, log an toàn; không lẫn với cancellation. |
| User bấm Hủy | Sự kiện hủy có ngữ nghĩa, không nhất thiết hiện snackbar lỗi. |
| Parent scope bị cancel khi onCleared | Kết thúc công việc thuộc ViewModel, không giữ callback UI cũ. |

### 21.1. “Đang gửi” khác “đã gửi”

Trong UI, action Gửi nên có trạng thái để chống nhấn liên tiếp. Một coroutine chạy trên IO hoặc một job đã enqueue không có nghĩa **backend xác nhận**. Bộ đồng bộ cần ghi trạng thái vào repository và phát lại cho UI sau process death.

### 21.2. Thông báo lỗi phải hữu ích nhưng không rò thông tin

Không đưa **response body có token, nội dung biên bản, vị trí GPS, số điện thoại** vào Toast/log. Lỗi cho người dùng nên ngắn, chỉ ra bước khắc phục, đồng thời telemetry dùng mã lỗi/ID thử nghiệm không nhạy cảm theo policy.

## 22. Kiểm thử coroutine bằng thời gian ảo và TestDispatcher

Kiểm thử code bất đồng bộ bằng **Thread.sleep** hoặc chờ một số giây không kiểm soát rất dễ tạo test chậm và không ổn định. Thư viện **kotlinx-coroutines-test** cung cấp các công cụ như **runTest, TestScope, TestDispatcher, TestCoroutineScheduler, runCurrent, advanceTimeBy, advanceUntilIdle**.

**Nguyên tắc:** test điều khiển lịch chạy và nguồn dữ liệu giả để kiểm chứng **trạng thái cùng cancellation**, thay vì phụ thuộc mạng thật hoặc thời gian tường thực.

### 22.1. Những công cụ cần phân biệt

| API | Vai trò | Lưu ý |
|---|---|---|
| **runTest** | Tạo test coroutine scope và scheduler cho test | Kiểm soát những coroutine dùng TestDispatcher/scheduler tương ứng. |
| **StandardTestDispatcher** | Dispatcher test dispatch có thể dự đoán, thường không chạy tác vụ ngay | Cần runCurrent/advanceUntilIdle tùy test. |
| **UnconfinedTestDispatcher** | Test dispatcher thực hiện một số tác vụ sớm hơn theo ngữ nghĩa test | Không tương đương mọi hành vi Main thật; tránh lạm dụng để che race. |
| **runCurrent** | Chạy các công việc đã lên lịch ở thời điểm ảo hiện tại | Phù hợp khi muốn cho coroutine bắt đầu trước khi đổi điều kiện. |
| **advanceTimeBy** | Tiến thời gian ảo một lượng được xác định | Chỉ tác động những delay dùng cùng scheduler. |
| **advanceUntilIdle** | Chạy công việc còn chờ tới khi scheduler không còn việc có thể chạy | Cẩn trọng với vòng producer vô tận; dùng backgroundScope/giới hạn thích hợp. |
| **Dispatchers.setMain/resetMain** | Thay Main dispatcher trong unit test JVM | Dọn lại trong finally hoặc JUnit rule để không làm hỏng test khác. |

### 22.2. Ví dụ test: khi chọn B, A không được ghi đè B

~~~kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.delay
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.Dispatchers
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class ReportViewModelTest {
    @Test
    fun choosingBPreventsResultAFromOverwritingB() = runTest {
        val dispatcher = StandardTestDispatcher(testScheduler)
        Dispatchers.setMain(dispatcher)
        try {
            val reader = object : ReportReader {
                override suspend fun loadReport(reportID: String): Report {
                    delay(if (reportID == "A") 1_000 else 10)
                    return Report(reportID, "Tiêu đề " + reportID)
                }
            }
            val viewModel = ReportViewModel(reader)

            viewModel.selectReport("A")
            runCurrent() // Cho coroutine A khởi động và vào delay.
            viewModel.selectReport("B") // A được yêu cầu cancel.
            advanceUntilIdle() // Cho B hoàn tất theo scheduler ảo.

            assertEquals(
                ReportUiState.Content(Report("B", "Tiêu đề B")),
                viewModel.state.value
            )
        } finally {
            Dispatchers.resetMain()
        }
    }
}
~~~

Đây là ví dụ **unit test JVM** tham chiếu các kiểu đã định nghĩa ở mục 8; dự án cần khai báo dependency test, JUnit và AndroidX Lifecycle tương thích. **Dispatcher Main được thay tạm** để viewModelScope trong test sử dụng scheduler điều khiển được. Nếu code dùng dispatcher thật khác không được inject, runTest **không tự biến mọi thread thật thành thời gian ảo**.

### 22.3. Test cancellation đúng nghĩa

Chỉ kiểm tra state cuối là B chưa chứng minh **request A thật sự dừng tài nguyên**. Nên có test fake kiểm tra:

1. A đã bắt đầu xử lý.
2. Người dùng chuyển B.
3. Job của A nhận yêu cầu hủy.
4. Repository/Sdk adapter nhận cancellation/close handle theo contract.
5. Không có callback A làm đổi UI B.
6. B được hiển thị đúng sau khi hoàn tất.

Nếu dùng fake callback API cố tình báo A sau khi cancel, cần test adapter **không phát response A vào UI**. Không gọi một coroutine “đã hủy” là thành công chỉ vì cancel() đã được gọi; phải kiểm tra tài nguyên và tác dụng phụ thực tế khi phù hợp.

### 22.4. Test timeout và retry

Dùng delay ảo, error fake và counter:

- Lần 1 lỗi I/O tạm, lần 2 thành công → retry đúng một lần.
- Lỗi quyền 403 → không retry.
- Parent cancel giữa backoff → không chạy attempt tiếp theo.
- Timeout ở request đọc → UI hiển thị trạng thái phù hợp.
- Timeout ở request ghi có backend xác nhận muộn → reconciliation/idempotency không tạo bản ghi trùng.

Nếu có Flow phát mãi, dùng **backgroundScope** do runTest cung cấp hoặc chủ động cancel collection để test có thể kết thúc. Tránh advanceUntilIdle với nguồn có vòng lặp/timer vô hạn không dừng.

## 23. Thiết kế các test độc lập với Android UI framework

Để kiểm thử dễ, tách **domain/repository** khỏi **ViewModel/Fragment/Composable** và inject dependency:

~~~text
Screen (SwiftUI/Compose/Views)
    → ViewModel state + user action
        → ReportReader / DraftRepository
            → HTTP client / Room DAO / blocking SDK
        → SyncCoordinator
            → WorkManager hoặc service theo policy
~~~

Một **DispatcherProvider** có thể giúp inject IO/Default/test dispatcher khi code thật cần chuyển context. Không tạo quá nhiều abstraction chỉ để bọc mỗi hàm suspend; inject dispatcher khi nó giúp kiểm tra threading và tránh hardcode trong business logic.

### 23.1. Ví dụ provider

~~~kotlin
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers

interface DispatcherProvider {
    val io: CoroutineDispatcher
    val default: CoroutineDispatcher
}

class AndroidDispatcherProvider : DispatcherProvider {
    override val io: CoroutineDispatcher = Dispatchers.IO
    override val default: CoroutineDispatcher = Dispatchers.Default
}
~~~

Trong test, cung cấp **StandardTestDispatcher(testScheduler)** cho những đoạn code cần kiểm soát. **Dispatchers.Main** của ViewModel vẫn cần được setup qua test rule hoặc setMain khi chạy unit test JVM. Một hàm suspend từ thư viện mạng main-safe không cần chuyển sang IO chỉ vì có provider.

### 23.2. Test database và lifecycle khác unit test dispatcher

| Vấn đề | Tầng test phù hợp |
|---|---|
| Pure validation/parser/backoff | Unit test với dữ liệu fake. |
| coroutineScope vs supervisorScope | Unit test error propagation/cancellation. |
| ViewModel phát Loading/Content/Error | Unit test với fake repository và TestDispatcher. |
| Room transactions và migration | Integration/instrumentation test với DB cấu hình phù hợp. |
| repeatOnLifecycle STARTED/STOPPED | Lifecycle/UI instrumentation hoặc test framework mô phỏng lifecycle. |
| Compose click/recomposition | Compose UI test; xác nhận action không chạy lặp. |
| WorkManager constraints/stop/retry | Worker test harness/instrumentation, không chỉ coroutine unit test. |
| Process death, offline thật | Device/emulator scenario được kiểm soát, xác minh dữ liệu persistent. |
| Quyền camera và background policy | Thiết bị thật với phiên bản OS được hỗ trợ. |

### 23.3. Không nhầm test xanh với bảo đảm nền

Một **CoroutineWorker** có thể chạy đúng trong unit test hoặc được gọi trực tiếp, nhưng thực tế WorkManager còn chịu constraints, chính sách tiết kiệm pin và stop của OS. Cần test trên thiết bị với lịch việc, offline/online, restart app và quan sát trạng thái database. Không tuyên bố một job chắc chắn chạy đúng giờ vì testDispatcher đã advanceTimeBy.

## 24. Debug coroutine: lần theo Job, ID và lifetime

Lỗi đồng thời thường không tái hiện khi step-debug từng dòng vì lịch chạy thay đổi. Nên có cơ chế chẩn đoán có cấu trúc, dữ liệu không nhạy cảm.

### 24.1. Những trường thông tin nên ghi khi phù hợp

| Trường | Ý nghĩa |
|---|---|
| **operationID** | Phân biệt lần tải A thứ nhất và thứ hai. |
| **reportID không nhạy cảm hoặc mã test** | Gắn kết quả với đúng đối tượng. |
| **owner scope** | ViewModel, Fragment View, Worker hay application. |
| **event** | started, suspended, cancelled, completed, error, retry. |
| **reason** | User navigated, timeout, lifecycle stopped, network unavailable. |
| **attempt** | Lần retry thứ mấy. |
| **state transition** | Loading → Content, PendingSync → Synced. |

Không log nội dung biên bản, token, thông tin vị trí, ảnh, OTP hoặc email thực. Với dữ liệu nhạy cảm, cần hạn chế log ở production, thiết kế retention và quyền truy cập telemetry theo yêu cầu sản phẩm.

### 24.2. Công cụ hữu ích

- **Android Studio debugger** có hỗ trợ theo dõi coroutine trong những cấu hình phù hợp.
- **Kotlin coroutine debug facilities** và coroutine naming giúp liên hệ công việc khi kiểm thử.
- **Android Profiler/Perfetto** giúp tìm main-thread blocking, CPU-bound workload hoặc frame jank.
- **Log/timeline từ repository và backend** giúp phân biệt request bị cancel ở client với giao dịch đã được server xác nhận.
- **StrictMode** có thể giúp phát hiện một số I/O blocking hoặc hành vi đáng ngờ trên main thread trong build debug.

**Lưu ý:** debugger có thể làm thay đổi thời điểm/cách thread chạy và che lấp một race. Dùng test có scheduler điều khiển, load test hợp lý và log sự kiện để tái hiện thay vì chỉ đặt breakpoint.

### 24.3. Tín hiệu cảnh báo trong code review

~~~text
GlobalScope.launch ở View/Fragment/ViewModel
Thread.sleep hoặc runBlocking trong callback UI
catch (Exception) nhưng không ném tiếp CancellationException
withContext(Dispatchers.IO) bao quanh mọi code không cần thiết
CoroutineScope(...) được tạo mà không rõ ai cancel
launch upload từ LaunchedEffect mỗi khi composable xuất hiện
delay và while(true) polling trên mobile không có lifecycle/constraint
callbackFlow không awaitClose/unregister listener
viewModelScope làm công việc phải sống qua process death
ViewModel giữ tham chiếu Activity/ViewBinding
collect Flow ngoài lifecycle rồi cập nhật View đã bị hủy
MutableStateFlow.value = old + 1 trong nhiều coroutine đồng thời
~~~

Danh sách trên là **tín hiệu cần kiểm tra**, không có nghĩa mỗi lần xuất hiện đều là bug. Ví dụ runBlocking có phạm vi hợp lệ trong một số main program hoặc test; hãy đánh giá **owner, threading, cancellation và yêu cầu nghiệp vụ** trước khi quyết định.

## 25. Đối chiếu ngắn với Swift Concurrency và đa nền tảng

Kotlin coroutines và **Swift concurrency** đều hỗ trợ bất đồng bộ có cấu trúc nhưng **không phải cùng API hay cùng hệ thống scheduler**.

| Khía cạnh | Android/Kotlin | iOS/Swift |
|---|---|---|
| Hàm bất đồng bộ | **suspend fun** | **async func** |
| Gọi đợi kết quả | Gọi suspend/await trên Deferred | **await** với async function |
| Công việc có cấu trúc | coroutineScope/Job children | Task/structured task groups theo Swift concurrency |
| Điều phối UI | Dispatchers.Main, ViewModel/lifecycle | MainActor và vòng đời SwiftUI/UIKit |
| Tải song song | async/await, coroutineScope | async let, TaskGroup trong trường hợp phù hợp |
| Cancellation | Job.cancel, isActive, ensureActive | Task.cancel, Task.isCancelled, Task.checkCancellation |
| Xử lý background | WorkManager và Android OS policies | BGTaskScheduler/background modes và iOS policies |
| Dữ liệu bền vững | Room/database, repository | SwiftData/Core Data/database, repository |

**Không có mapping 1-1 đầy đủ** giữa coroutine scope và Task/actor hoặc giữa Dispatchers.IO và một cơ chế iOS cụ thể. Kotlin Multiplatform có thể chia sẻ domain code và một phần repository, nhưng UI lifecycle, permission, camera, notification và background scheduler vẫn phải được kiểm thử theo từng OS.

### 25.1. Khi cân nhắc Flutter/React Native

Các framework đa nền tảng cũng có async primitives; một plugin camera hoặc mạng có thể ẩn API native bên dưới. Dù vậy, ứng dụng vẫn phải quyết định:

- Ai hủy request khi người dùng đổi route?
- Ai lưu dữ liệu đã cam kết nếu UI bị unmount?
- Scheduler OS nào chịu trách nhiệm đồng bộ sau process death?
- Làm sao xử lý callback native đến muộn và không cập nhật sai màn hình?
- Làm sao bảo đảm backend idempotency và permission checks?

Không chọn nền tảng chỉ vì nó có cú pháp async ngắn hơn; xét **lifecycle, sự ổn định của plugin, offline sync, testing và chi phí bảo trì dài hạn**.

## 26. Ma trận kiểm thử coroutine, dispatcher và cancellation

Các tình huống sau nên được kiểm thử ở tầng phù hợp với dữ liệu fake và trên Android device/emulator khi cần quan sát lifecycle/OS:

| Mã | Điều kiện và hành động | Kết quả mong đợi |
|---|---|---|
| **C01 — Suspend** | Gọi delay trong viewModelScope | Main vẫn xử lý UI; không block thread chờ. |
| **C02 — Blocking** | Code giả lập I/O blocking | Không chạy trực tiếp trên Main; dispatch đúng theo trách nhiệm. |
| **C03 — CPU** | Xử lý một tập dữ liệu lớn | Workload chạy trên dispatcher phù hợp, không làm UI giật quá yêu cầu. |
| **C04 — Sequential** | Gọi load A rồi load B tuần tự | B chỉ bắt đầu khi A trả kết quả. |
| **C05 — Concurrent** | Gọi async A/B trong coroutineScope | Hai child có thể tiến triển đồng thời, scope đợi kết quả. |
| **C06 — Fail-fast scope** | Một child trong coroutineScope ném lỗi | Scope thất bại và sibling được yêu cầu cancel đúng. |
| **C07 — Supervisor** | Một card tùy chọn lỗi, card còn lại thành công | Card độc lập vẫn có thể hiển thị và lỗi riêng được xử lý. |
| **C08 — ViewModel clear** | Rời destination khiến ViewModel bị clear | Request UI thuộc viewModelScope nhận cancellation. |
| **C09 — Fragment View destroy** | Fragment onDestroyView trong lúc collect Flow | Collector cũ hủy, không render lên View đã hủy. |
| **C10 — STARTED/STOPPED** | Dừng và mở lại màn hình dùng repeatOnLifecycle | Collector dừng rồi khởi chạy lại theo lifecycle; không nhân đôi collector. |
| **C11 — Compose key** | Đổi reportID A → B trong LaunchedEffect | Effect A cancel/restart cho B, không hiển thị sai dữ liệu. |
| **C12 — Latest wins** | A trả về sau B khi đã chọn B | UI B không bị kết quả A ghi đè. |
| **C13 — Parent cancel** | Cancel parent có hai child | Children nhận cancellation và cleanup phù hợp. |
| **C14 — CPU cancellation** | Cancel CPU loop dài | ensureActive/yield giúp dừng trong thời gian hợp lý. |
| **C15 — Catch trap** | Throw CancellationException vào try/catch | Cancellation được ném lại, không biến thành dữ liệu thành công. |
| **C16 — NonCancellable** | Hủy khi session đang đóng | Cleanup ngắn hoàn thành theo chính sách; không giữ công việc dài vô hạn. |
| **C17 — Timeout read** | Request đọc chậm hơn deadline | UI phân biệt timeout và trường hợp không có bản ghi. |
| **C18 — Timeout write** | Server ghi xong nhưng response mất | Retry/đối soát không tạo bản báo cáo trùng. |
| **C19 — Retryable** | Lần đầu IOException, lần hai thành công | Retry có delay và giới hạn, phản hồi thành công đúng. |
| **C20 — Non-retryable** | Trả 403 hoặc validation error | Không retry vô hạn; hiển thị lỗi phù hợp. |
| **C21 — Cancel during backoff** | Parent cancel giữa delay retry | Không khởi chạy attempt tiếp theo. |
| **C22 — Callback bridge** | Callback trả kết quả một lần | suspend resume đúng kết quả hoặc exception. |
| **C23 — Late callback** | Callback về sau khi coroutine cancel | Không cập nhật UI; handle được cancel nếu SDK hỗ trợ. |
| **C24 — Repeated callbacks** | SDK phát hai callback do lỗi | Adapter giữ one-shot semantics, không crash vì resume hai lần. |
| **C25 — callbackFlow close** | Collector Flow bị hủy | Listener được unregister qua awaitClose. |
| **C26 — Hot/cold Flow** | Hai collector khác nhau đăng ký | Upstream được chia sẻ/chạy lại đúng theo lựa chọn stateIn/shareIn. |
| **C27 — collectLatest** | Query tìm kiếm mới đến khi query cũ chưa xong | Kết quả mới nhất được render; không lạm dụng cho lệnh ghi. |
| **C28 — Shared counter** | Hai coroutine cùng tăng state | Cập nhật không mất lượt nhờ phép update/transaction. |
| **C29 — Offline save** | Mất mạng rồi lưu nháp A | Repository ghi cục bộ, báo Đã lưu trên thiết bị sau xác nhận. |
| **C30 — Worker retry** | Enqueue sync khi offline, mạng trở lại | WorkManager retry theo constraints, dữ liệu sync được đối soát. |
| **C31 — Process death** | Lưu A, app nền bị kill, mở lại | A được đọc lại từ storage, không phụ thuộc ViewModel cũ. |
| **C32 — Force-stop** | User force-stop app rồi kiểm tra lịch nền | Không hứa Worker chạy ngay; UI phục hồi đúng khi app được mở lại. |
| **C33 — Camera** | Rời màn scanner khi camera đang chạy | Listener/session được giải phóng, không dùng quyền cũ tùy tiện. |
| **C34 — Threading test** | Unit test JVM không có Main Looper | setMain/test rule hoạt động, resetMain sau test. |
| **C35 — Test virtual time** | Delay và retry dùng TestDispatcher | Test nhanh/deterministic, không Thread.sleep. |
| **C36 — Privacy** | Một lỗi network từ API biên bản | Log không chứa token, nội dung biên bản hoặc thông tin cá nhân. |

### 26.1. Không test một tình huống trong sai môi trường

**runTest** tốt cho scheduling, exception và cancellation có thể điều khiển, nhưng **không chứng minh** WorkManager sẽ được OS gọi đúng thời điểm khi pin yếu hoặc máy bị force-stop. **Compose UI test** tốt cho thao tác/route, nhưng không thay test camera permission và lifecycle thiết bị thật. Cần phối hợp unit, integration, instrumentation, backend và end-to-end theo rủi ro.

### 26.2. Điều kiện ghi bằng chứng

Ghi rõ build, Android API level, thiết bị, coroutine/test dispatcher, trạng thái app, mạng, ID báo cáo thử, kết quả từ repository và backend, số lần action chạy. Với lỗi hiếm do race, bổ sung event timeline và operation ID không nhạy cảm để phân biệt thứ tự gọi/hoàn thành.

## 27. Kịch bản Gherkin để nghiệm thu

~~~gherkin
Feature: Coroutine thực thi an toàn theo vòng đời Android

  Scenario: Tải dữ liệu không chặn màn hình
    Given kỹ thuật viên đang xem danh sách báo cáo
    And repository có một yêu cầu đọc mạng đang chờ
    When kỹ thuật viên mở báo cáo A
    Then UI có thể hiển thị trạng thái Đang tải
    And main thread vẫn xử lý tương tác không liên quan
    And kết quả được render khi coroutine còn hợp lệ

  Scenario: Chuyển từ A sang B hủy kết quả cũ
    Given yêu cầu tải A đã bắt đầu và chưa hoàn thành
    When kỹ thuật viên chuyển nhanh sang báo cáo B
    And B được tải thành công
    And callback A tới muộn
    Then coroutine tải A đã được yêu cầu cancel
    And UI vẫn hiển thị đúng báo cáo B
    And nội dung A không ghi đè state của B

  Scenario: Scope cha bị hủy thì công việc con hợp tác dừng
    Given ViewModel có hai child coroutine tải dữ liệu
    When ViewModel bị clear
    Then cả hai child nhận cancellation
    And listener/tài nguyên của các child được giải phóng đúng
    And không cập nhật View đã bị hủy

  Scenario: Hai card độc lập xử lý lỗi riêng
    Given màn hình có card thông tin thời tiết và card hướng dẫn
    And card thông tin thời tiết gặp lỗi tạm thời
    When hai card được tải trong supervisorScope với xử lý lỗi phù hợp
    Then card hướng dẫn vẫn có thể hiển thị
    And lỗi thời tiết có trạng thái riêng và không bị bỏ qua

  Scenario: Cancellation không bị catch Exception nuốt
    Given một repository call đang suspend
    When parent Job bị cancel
    Then CancellationException được lan truyền đúng
    And không chuyển cancellation thành dữ liệu tải thành công
    And không tự retry vì hiểu nhầm thành lỗi HTTP

  Scenario: Không gửi trùng sau timeout
    Given báo cáo A có ID đồng bộ ổn định
    And backend đã lưu A nhưng phản hồi đầu tiên bị mất
    When worker thực hiện retry sau khi có mạng
    Then hệ thống dùng idempotency hoặc đối soát backend
    And không tạo bản ghi A thứ hai
    And UI chỉ báo Đã đồng bộ khi có xác nhận

  Scenario: Bản nháp vẫn tồn tại sau process death
    Given kỹ thuật viên đã lưu bản nháp A trên thiết bị
    And repository đã xác nhận ghi bền vững thành công
    When hệ điều hành kết thúc tiến trình ở nền
    And kỹ thuật viên khởi chạy ứng dụng lại
    Then bản nháp A được đọc lại từ kho dữ liệu
    And không phụ thuộc vào coroutine hay ViewModel của tiến trình cũ

  Scenario: Thu thập Flow chỉ khi màn hình ở trạng thái cần thiết
    Given một Fragment đang thu thập StateFlow bằng repeatOnLifecycle STARTED
    When Fragment rời STARTED
    Then collector thuộc view hiện tại bị cancel
    When Fragment vào STARTED trở lại
    Then collector mới được tạo theo lifecycle
    And không có hai collector cũ mới cùng cập nhật view

  Scenario: Quyền camera bị thu hồi trong khi scanner dừng
    Given kỹ thuật viên đang ở màn hình quét mã
    When ứng dụng vào nền và quyền camera bị thu hồi
    And người dùng quay lại FieldNotes
    Then scanner không tiếp tục dùng một permission state cũ
    And tài nguyên đã được quản lý theo lifecycle
    And có đường nhập mã thủ công nếu nghiệp vụ cho phép
~~~

## 28. Bài thực hành: đồng thời trong ứng dụng FieldNotes

### 28.1. Đề bài và dữ kiện

Đội Android cần xây màn hình chi tiết báo cáo FieldNotes bằng **Kotlin, ViewModel, StateFlow và Jetpack Compose**. Dữ liệu chi tiết có thể lấy từ API hoặc cache. Bản nháp được lưu trong database ngoại tuyến; khi có mạng, một công việc đồng bộ độc lập màn hình gửi lên server.

Các dữ kiện dưới đây **chỉ là giả định bài tập**, không phải số liệu của sản phẩm thực tế:

| Thao tác | Dữ kiện |
|---|---|
| **Mở báo cáo A** | API A có độ trễ giả lập **1.200 ms**. |
| **Mở báo cáo B** | API B có độ trễ giả lập **100 ms**. |
| **Chuyển A → B** | Người dùng chọn B sau **200 ms** kể từ lúc yêu cầu A bắt đầu. |
| **Lưu nháp A** | Database hỗ trợ một command ghi có phản hồi thành công/thất bại. |
| **Đồng bộ A** | Mạng có thể ngắt sau khi server đã nhận request nhưng trước khi client thấy response. |
| **Retry** | Với bài tập, tối đa **3 lần** cho lỗi I/O tạm; không retry lỗi quyền. |
| **Camera** | Scanner callback một lần trả mã tài sản, có CancelHandle. |
| **UI** | Fragment dùng ComposeView hoặc màn hình Compose trong Navigation; ViewModel là owner UI state. |
| **Persistence** | Có bảng Draft với localDraftID ổn định, syncStatus và revision. |

**Mục tiêu hành vi:** khi B đang mở, dữ liệu A không được ghi đè; lệnh tải phục vụ UI được cancel khi owner không còn; lưu nháp đã báo thành công phải tồn tại sau process death; trạng thái **Đã đồng bộ** chỉ xuất hiện sau xác nhận backend. **Hai request A và B là tình huống độc lập với hoạt động gửi bản nháp**, không cộng thời gian của chúng thành thời gian một giao dịch.

### 28.2. Nhiệm vụ 1 — Giải thích suspend và dispatcher

Viết một hàm **suspend fun loadDetails(reportID)** gọi repository. Chỉ ra:

1. Dòng nào có thể suspend và vì sao main thread không nhất thiết bị block.
2. Khi nào dùng **withContext(IO)** vì SDK blocking và khi nào **không cần** nếu HTTP/Room đã main-safe.
3. Một tác vụ resize ảnh CPU-heavy nên dùng dispatcher nào và đặt checkpoint ở đâu.
4. Vì sao **runBlocking** trên callback nút bấm là cách làm nguy hiểm.

**Yêu cầu trình bày:** có một đoạn Kotlin cho repository và một bảng giải thích công việc UI, I/O, CPU.

### 28.3. Nhiệm vụ 2 — Scope và trạng thái chi tiết

Thiết kế **ReportViewModel** với các UI state **Idle, Loading, Content, Error**. Khi người dùng chọn A, khởi chạy tải; khi chọn B sau 200 ms, hủy job A, chuyển sang Loading B; sau 100 ms B được hiển thị. Khi A có callback hoàn tất muộn, phải bỏ kết quả cũ.

Giải thích **tại sao chỉ gọi cancel chưa đủ nếu SDK không hợp tác**, và sử dụng ID/generation để bảo vệ state. Cho biết ViewModel bị clear trong lúc chờ thì hành vi của coroutine là gì.

### 28.4. Nhiệm vụ 3 — Phân biệt coroutineScope và supervisorScope

Hai bộ dữ liệu:

- **Metadata + quyền truy cập** đều bắt buộc để mở báo cáo: lỗi một phần phải làm kết quả toàn thao tác không hợp lệ.
- **Tin tức nội bộ + mẹo sử dụng** là hai card tùy chọn: lỗi một card không cần ẩn card kia.

Chọn giữa **coroutineScope** và **supervisorScope**, trình bày cách dùng async/await và catch lỗi phù hợp; bảo đảm CancellationException không bị biến thành Result.failure.

### 28.5. Nhiệm vụ 4 — Cancellation, timeout và retry

1. Viết một CPU loop có **ensureActive** hoặc **yield**.
2. Viết một thao tác đọc có timeout và kết quả phân biệt timeout/không có dữ liệu.
3. Viết retry tối đa 3 lần cho lỗi I/O tạm với **delay**; dừng khi parent bị cancel.
4. Giải thích vì sao **timeout gửi báo cáo** không chứng minh backend chưa nhận.
5. Mô tả cách WorkManager và repository persistent ghi nhận/cấp lại công việc đồng bộ.

### 28.6. Nhiệm vụ 5 — Cầu nối callback và Flow

1. Chuyển API scanner one-shot có **CancelHandle** thành suspend với cancellation.
2. Mô tả cách xử lý callback đến muộn hoặc bị gọi hai lần.
3. Với listener trạng thái máy quét nhiều lần, dùng **callbackFlow** và **awaitClose** để gỡ listener.
4. Cho biết khi người dùng rời màn hình scanner thì coroutine/tài nguyên nào phải dừng, còn bản nháp nào vẫn phải giữ.

### 28.7. Nhiệm vụ 6 — Kiểm thử có thời gian ảo

Sử dụng **runTest** và **StandardTestDispatcher** để chứng minh:

- A bắt đầu và vào delay, sau đó B được chọn.
- Scheduler tiến theo thời gian ảo và B hiển thị đúng.
- A không ghi đè B sau khi hủy.
- CancellationException không bị catch thông thường nuốt.
- Retry có giới hạn, lỗi 403 không retry và cancel giữa backoff dừng được.
- ViewModel collector/coroutine không giữ View đã bị hủy.

Không dùng Thread.sleep, mạng thật hoặc đợi 1.200 ms thời gian tường thực trong unit test.

### 28.8. Nhiệm vụ 7 — Lập bảng kiểm thử và vận hành

Viết ít nhất **10 test case** bao gồm chuyển A/B, CPU cancellation, Fragment STARTED/STOPPED, callback đến muộn, timeout, retry, offline save, process death, WorkManager và camera permission. Đặt tiêu chí quan sát **state transition, số request, ID báo cáo, worker result** và cách logging an toàn.

### 28.9. Gợi ý tự đối chiếu

Một lời giải đạt yêu cầu khi:

- **suspend** không bị mô tả như lệnh tạo thread nền.
- Scope được chọn theo **lifetime nghiệp vụ**, ViewModel không được xem là job scheduler bền vững.
- **withContext(IO)** dùng cho I/O blocking có lý do; **Default** cho CPU nặng.
- **coroutineScope** và **supervisorScope** phân biệt theo mức phụ thuộc giữa các child.
- CancellationException được **ném tiếp**; CPU loop hợp tác với cancel.
- Callback được chuyển qua adapter có cancellation/cleanup và kiểm tra late result.
- Dữ liệu A không thể ghi đè màn B; điều hướng dựa vào ID ổn định.
- Hàng đợi sync nằm trong storage bền vững; worker/OS policies được tôn trọng.
- Offline save và backend sync có các trạng thái xác nhận khác nhau.
- Test dùng scheduler điều khiển, không đợi thời gian thật một cách ngẫu nhiên.

## 29. Những lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Cho rằng suspend tự chạy trên background | Code CPU/blocking vẫn chặn Main | Chọn dispatcher theo tính chất công việc. |
| Dùng Thread.sleep trong suspend Main | UI giật, có thể ANR | delay cho việc đợi giả lập; API không chặn hoặc chuyển I/O thực. |
| runBlocking trong callback nút | Main thread bị block/deadlock | Khởi chạy coroutine ở owner scope phù hợp. |
| Dùng GlobalScope cho UI request | Tác vụ sống quá màn hình, cập nhật UI cũ | viewModelScope/lifecycleScope hoặc scope có owner rõ. |
| Tạo CoroutineScope riêng mà không cancel | Rò rỉ công việc và listener | Tài liệu hóa owner và hủy scope đúng lúc. |
| Mọi code đều withContext(IO) | Chuyển dispatcher không cần thiết, CPU có thể dùng sai pool | Hiểu blocking và library main-safety. |
| async dùng chỉ vì muốn “bất đồng bộ” | Cấu trúc khó hiểu, exception chưa await | Dùng suspend tuần tự khi phù hợp, async cho concurrent result. |
| Dùng coroutineScope cho các card độc lập không xử lý lỗi | Một card lỗi khiến toàn bộ mất dữ liệu | supervisorScope hoặc isolate error theo ngữ nghĩa. |
| Dùng supervisor rồi bỏ qua lỗi child | Lỗi không hiển thị/không triage | Result/UI state/handler có trách nhiệm. |
| catch(Exception) và trả mặc định khi cancel | Tiếp tục công việc đã hủy, gây state sai | Ném tiếp CancellationException. |
| runCatching che cancellation | Xem cancel như lỗi thường | Helper bảo toàn cancellation. |
| Loop CPU không ensureActive/yield | Job.cancel không dừng kịp | Checkpoint cancellation trong vòng lặp. |
| NonCancellable bọc cả network request | Công việc không thể cancel khi rời UI | Chỉ dùng cleanup ngắn nếu thật sự cần. |
| timeout được hiểu là server chưa xử lý | Retry tạo bản ghi trùng | ID và đối soát/idempotency. |
| Retry vô hạn trên 401/403 | Tốn pin/mạng, không sửa được lỗi | Phân loại lỗi, giới hạn retry/backoff. |
| launch upload trong LaunchedEffect | Dễ gửi lại khi navigation/recomposition | Domain command + persistent queue/worker. |
| viewModelScope được dùng cho sync phải sống qua kill | Công việc biến mất khi ViewModel/process mất | WorkManager + storage và trạng thái bền vững. |
| collect Flow theo Fragment lifecycle thay vì View lifecycle | Callback dùng View đã onDestroyView | viewLifecycleOwner + repeatOnLifecycle. |
| Không phân biệt Flow cold và StateFlow hot | Fetch/subscribe trùng khi collector mới | Chia sẻ upstream đúng bằng stateIn/shareIn/cache. |
| callbackFlow không unregister listener | Leak camera/location/event listener | awaitClose dọn đúng resource. |
| Callback one-shot resume hai lần | Crash hoặc hành vi không xác định | Bảo vệ one-shot/atomic state và test race. |
| Dùng MutableStateFlow.value = old + 1 từ nhiều coroutine | Lost update | update/Mutex/transaction theo scope. |
| Giữ Mutex qua request mạng dài | Tắc nghẽn công việc khác | Critical section ngắn, lock đúng dữ liệu. |
| B chỉ dựa vào cancel A, không so ID khi response | Dữ liệu A có thể hiển thị trên B | Cancellation + identity/generation check. |
| Test bằng Thread.sleep | Chậm, flaky, lệ thuộc môi trường | runTest + TestDispatcher + fake dependency. |
| Tưởng runTest kiểm được lịch nền của OS | Bỏ qua constraints/pin/force-stop | Instrumentation và device test riêng. |
| Log payload báo cáo khi coroutine lỗi | Rò rỉ thông tin người dùng | Log operation/event code và dữ liệu không nhạy cảm. |

## 30. Tài liệu chính thức nên tham khảo

- [Kotlin — Coroutines overview](https://kotlinlang.org/docs/coroutines-overview.html): giới thiệu coroutine, suspend và quản lý concurrency.
- [Kotlin — Coroutine context and dispatchers](https://kotlinlang.org/docs/coroutine-context-and-dispatchers.html): Dispatcher, Job và CoroutineContext.
- [Kotlin — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html): cancellation hợp tác, cleanup và timeout.
- [Kotlin — Composing suspending functions](https://kotlinlang.org/docs/composing-suspending-functions.html): chạy tuần tự, concurrent async/await và structured concurrency.
- [Kotlin — Exception handling](https://kotlinlang.org/docs/exception-handling.html): Job hierarchy và supervisor.
- [Kotlin — Asynchronous Flow](https://kotlinlang.org/docs/flow.html): flow operators, cancellation, context và collection.
- [kotlinx.coroutines API](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines/): tài liệu API về scopes, dispatchers, jobs và synchronization.
- [Android Developers — Kotlin coroutines on Android](https://developer.android.com/kotlin/coroutines): coroutines trong Android app và threading.
- [Android Developers — Lifecycle-aware coroutines](https://developer.android.com/topic/libraries/architecture/coroutines): viewModelScope, lifecycleScope, repeatOnLifecycle.
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): quản lý state/luồng hot.
- [Android Developers — Using coroutines with WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/threading/coroutineworker): CoroutineWorker và công việc persistent.
- [Android Developers — Testing Kotlin coroutines](https://developer.android.com/kotlin/coroutines/test): TestDispatcher và test scheduling.
- [Android Developers — State in Compose](https://developer.android.com/develop/ui/compose/state): state và quan sát trong Compose.
- [Apple — Swift concurrency](https://developer.apple.com/documentation/swift/concurrency): đối chiếu mô hình async/cancellation trên iOS.

**Lưu ý cập nhật:** Kotlin, kotlinx.coroutines, AndroidX Lifecycle/Compose và WorkManager phát triển liên tục. Trước khi đưa đoạn mã vào ứng dụng thật, kiểm tra compatibility và chi tiết API hiện hành; không suy diễn thời điểm worker nền được chạy từ ví dụ delay hoặc test dispatcher.

## 31. Kết luận

**Kotlin coroutines giúp viết công việc bất đồng bộ dễ đọc, nhưng tính đúng đắn phụ thuộc bốn quyết định: suspend làm gì, scope sở hữu công việc trong bao lâu, dispatcher phù hợp loại thao tác nào và cancellation được lan truyền/hoàn tất ra sao.** Một hàm suspend không tự chạy nền; launch/async cần structured concurrency và chính sách xử lý lỗi; Main chỉ an toàn khi code không block, IO cho I/O blocking, Default cho CPU-heavy. Với Android, viewModelScope phù hợp tác vụ phục vụ màn hình; lifecycleScope/repeatOnLifecycle phù hợp collect UI; LaunchedEffect theo identity không phải nơi gửi giao dịch bắt buộc. Cancellation cần hợp tác, không được bị catch(Exception) nuốt; timeout không đồng nghĩa backend chắc chắn chưa xử lý. Dữ liệu đã báo lưu phải ở repository bền vững, còn đồng bộ vượt lifetime màn hình cần WorkManager và idempotency phù hợp. Khi kết hợp Flow, callback adapters, TestDispatcher và kiểm thử lifecycle/process death, ứng dụng Android có thể phản hồi mượt mà mà vẫn giữ đúng dữ liệu trước những tình huống mạng yếu, chuyển màn hình và gián đoạn thực tế.
