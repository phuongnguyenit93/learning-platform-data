# Tránh race condition, deadlock và cập nhật UI ngoài luồng phù hợp

> **Chương:** Đồng thời và bất đồng bộ  
> **Phạm vi:** Thiết kế ứng dụng Android/iOS an toàn khi nhiều thao tác bất đồng bộ cùng thay đổi trạng thái. Trọng tâm là race condition, deadlock, UI-thread confinement, Kotlin coroutines/Flow, Swift Concurrency/GCD, giao dịch dữ liệu, đồng bộ ngoại tuyến và kiểm thử thực tế. Các ví dụ dùng SDK gốc Android/iOS; những giải pháp đa nền tảng được đối chiếu theo khả năng và giới hạn của từng runtime.

Người dùng chụp ảnh, lưu biên bản, đổi màn hình và tiếp tục làm việc trong lúc ứng dụng nhận kết quả mạng, đọc cơ sở dữ liệu và thực hiện công việc nền. Các tác vụ đó **không có thứ tự hoàn tất chắc chắn**. Một yêu cầu gửi trước có thể trả về sau; một màn hình đã biến mất vẫn có callback đang chờ; hai lần nhấn nút có thể cùng cập nhật một bản ghi. Kết quả là dữ liệu thất lạc, gửi trùng, giao diện hiển thị sai, bị đơ hoặc gặp lỗi chỉ xuất hiện trên một số thiết bị.

Ba nguy cơ chủ đạo cần phân biệt:

- **Race condition:** kết quả phụ thuộc vào thời điểm/thứ tự các hành động cạnh tranh; chẳng hạn kết quả truy vấn cũ ghi đè dữ liệu mới.
- **Deadlock:** các tác vụ không thể tiếp tục vì chờ nhau hoặc chờ tài nguyên mà không ai giải phóng; chẳng hạn luồng giao diện bị chặn đợi một callback chỉ có thể chạy trên chính luồng đó.
- **Cập nhật UI sai luồng/ngữ cảnh:** mã background trực tiếp sửa View/UIKit component cần được truy cập trên main thread/actor hoặc cập nhật màn hình đã hết vòng đời.

**Nguyên tắc xuyên suốt:** giao diện chỉ biểu diễn trạng thái đã được xác lập; tác vụ có chủ sở hữu, phạm vi hủy, thứ tự và hợp đồng dữ liệu rõ ràng. Không thể chữa lỗi concurrency chỉ bằng một spinner hay một nút bị disable.

Tình huống học tập **FieldNotes**: kỹ thuật viên mở biên bản **R-101**, nhập ghi chú, chụp hai ảnh và nhấn **Lưu trên thiết bị** khi không có mạng. Trong lúc đó, một worker đồng bộ những biên bản chờ gửi, thiết bị xoay làm Activity tái tạo, hoặc người dùng mở cùng biên bản trên cửa sổ khác. Bài sẽ phân tích cách ngăn **mất thay đổi, upload trùng, stale response và UI callback sai vòng đời**. Mã R-101 và dữ liệu minh họa không đại diện một hệ thống thực.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **concurrency và parallelism**, race condition, data race, lost update, deadlock, starvation, livelock và UI freeze.
2. Xác định **nguồn trạng thái chia sẻ**, điểm đọc–sửa–ghi, coroutine/task owner và ranh giới luồng UI.
3. Dùng **Kotlin structured concurrency**, Dispatcher, Mutex, StateFlow và transactions theo ngữ cảnh Android, không dùng runBlocking trên main.
4. Thiết kế **request version, cancellation, idempotency key và transaction** để tránh stale result và thao tác ghi trùng khi offline sync/retry.
5. Đưa thao tác UI về **main thread trên Android**, **MainActor trên SwiftUI/UIKit**, đồng thời chuyển tác vụ nặng ra khỏi main.
6. Vận dụng **Swift async/await, actors, @MainActor, Task và GCD** phù hợp với isolation và lifecycle.
7. Xác định khi nào một khóa mutex **không đủ**, đặc biệt khi có nhiều process/thiết bị hoặc server cùng sửa dữ liệu.
8. Thiết kế kiểm thử có thể tái hiện race/deadlock bằng fake scheduler, barrier, phiên bản dữ liệu và instrumentation thay vì dựa vào may rủi.

## 1. Đồng thời không nhất thiết là chạy song song

**Concurrency (đồng thời)** là tổ chức nhiều công việc có thể tiến triển xen kẽ; **parallelism (song song)** là các công việc thực sự thực thi cùng lúc trên nhiều lõi/đơn vị xử lý. Một coroutine có thể **suspend** rồi tác vụ khác chạy; hai coroutine không nhất thiết đang dùng hai thread. Ngược lại, nhiều thread có thể truy cập cùng một object trong thời điểm gần nhau và gây data race.

~~~mermaid
flowchart LR
    UI["Main thread/actor: nhận sự kiện và render"] --> VM["ViewModel / state holder"]
    VM --> IO["I/O: repository, mạng, database"]
    VM --> CPU["CPU work: xử lý ảnh, mã hóa"]
    IO --> STATE["Kết quả có phiên bản"]
    CPU --> STATE
    STATE --> UI
~~~

| Khái niệm | Ý nghĩa | Ví dụ ứng dụng di động |
| --- | --- | --- |
| **Asynchronous** | Khởi động rồi nhận kết quả sau, không cần chặn luồng chờ. | Tải báo cáo từ API, chụp ảnh qua Activity Result. |
| **Concurrency** | Nhiều luồng công việc có thể xen kẽ. | Xem danh sách khi worker đang gửi hàng đợi. |
| **Parallelism** | Nhiều công việc chạy thực sự cùng lúc. | Giải mã hai ảnh trên các lõi CPU. |
| **Shared mutable state** | Nhiều actor/thread/task cùng đọc và sửa một nguồn dữ liệu. | Biến currentReport hoặc hàng đợi pending chung. |
| **Thread confinement / actor isolation** | Quy định state chỉ được truy cập trong một ngữ cảnh thực thi. | Android Views trên main; UIKit/SwiftUI state trên MainActor. |
| **Synchronization** | Điều phối thứ tự và tính nguyên tử. | Mutex, actor, transaction, atomic compare-and-swap. |
| **Cancellation** | Dừng việc không còn cần thiết theo hợp đồng. | Người dùng rời màn hình, ngừng truy vấn chỉ phục vụ màn hình cũ. |
| **Durable work** | Công việc vẫn có thể tiếp tục sau khi UI/tiến trình biến mất theo cơ chế nền tảng. | WorkManager xử lý queue biên bản Android. |

### 1.1. Một sơ đồ thời gian có thể gây mất dữ liệu

Giả sử R-101 có **revision = 4** và hai thao tác cùng ghi:

~~~text
Thời gian      Tác vụ A (sửa ghi chú)       Tác vụ B (thêm ảnh)
    t0         đọc revision=4              đọc revision=4
    t1         thay note trong bản sao     thêm ảnh vào bản sao
    t2         ghi revision=5 (note mới)
    t3                                        ghi revision=5 (ảnh mới, note cũ)
Kết quả: ảnh có nhưng thay đổi ghi chú bị mất.
~~~

**Lost update** xảy ra dù mỗi tác vụ chỉ có một lệnh database riêng. Nếu không có transaction/optimistic locking/version check, **ghi sau có thể ghi đè dữ liệu mới** của tác vụ trước. Một mutex trong ViewModel chỉ bảo vệ những coroutine đi qua đúng mutex ấy; nó không chặn **worker/process/thiết bị khác**.

### 1.2. Data race khác race condition

**Data race** là hai truy cập đồng thời không được đồng bộ tới cùng vùng nhớ, ít nhất một truy cập là ghi; nó thường là vi phạm quy tắc thread safety của ngôn ngữ/runtime. **Race condition** là khái niệm rộng hơn: lỗi phụ thuộc thứ tự sự kiện, kể cả khi mỗi thao tác riêng lẻ hoàn toàn thread-safe.

Ví dụ: một StateFlow chỉ phát các giá trị bất biến có thể không bị data race nội bộ, nhưng **response của yêu cầu tìm kiếm cũ** vẫn có thể cập nhật UI sau response của yêu cầu mới. Vì vậy, chỉ chuyển mọi biến sang cấu trúc thread-safe chưa đủ.

### 1.3. Mô hình nhận diện nguy cơ

Khi review bất kỳ luồng bất đồng bộ nào, hỏi năm câu:

1. **Ai là chủ sở hữu trạng thái?** Một screen, ViewModel, repository, worker, actor hay server?
2. **Ai có quyền ghi?** Chỉ một ngữ cảnh hay nhiều luồng/process/thiết bị?
3. **Thứ tự nào bắt buộc?** Lưu trước khi hiển thị thành công; xác thực trước khi gửi; server xác nhận trước khi ghi SYNCED.
4. **Nếu chạy hai lần thì sao?** Có duplicate request/bản ghi hoặc callback bị lặp không?
5. **Nếu callback đến muộn, bị hủy hoặc process chết thì sao?** Dữ liệu đã commit có tồn tại, UI có còn hợp lệ?

## 2. Nhóm lỗi: race, deadlock, starvation và cập nhật UI sai ngữ cảnh

### 2.1. Race condition ở ba lớp

| Lớp | Mô tả lỗi | Hướng xử lý |
| --- | --- | --- |
| **In-memory** | Hai coroutine cùng sửa một MutableMap/counter không được bảo vệ. | Actor/Mutex/atomic/thread confinement; immutable snapshots. |
| **Async UI requests** | Kết quả R-101 trả muộn sau khi người dùng đã chọn R-102. | Key theo ID, cancel previous, request generation hoặc flatMapLatest. |
| **Persistent/server** | Hai tác vụ đọc revision 4 rồi ghi revision 5; retry tạo 2 bản ghi. | Transaction/CAS version, database uniqueness, idempotency server. |

### 2.2. Deadlock: vòng chờ không thể tiến triển

~~~mermaid
flowchart LR
    A["Task A giữ Lock A"] -->|"Đợi Lock B"| B["Task B giữ Lock B"]
    B -->|"Đợi Lock A"| A
~~~

Ví dụ phản diện trong mã giả:

~~~text
Task A:
  acquire(lockA)
  acquire(lockB)
  update()
  release(lockB)
  release(lockA)

Task B:
  acquire(lockB)
  acquire(lockA)
  update()
  release(lockA)
  release(lockB)
~~~

Nếu A giữ lockA và B giữ lockB, hai tác vụ có thể chờ nhau vô thời hạn. Các coroutine suspend không làm deadlock tự biến mất: **khóa và dependency cycle vẫn có thể tạo vòng chờ**, kể cả khi không khóa một OS thread.

### 2.3. Các lỗi gần giống deadlock

| Hiện tượng | Điểm khác biệt | Tình huống |
| --- | --- | --- |
| **Deadlock** | Các tác vụ chờ nhau, không ai có thể giải phóng tài nguyên. | Hai khóa lấy theo thứ tự đảo ngược. |
| **Starvation** | Một tác vụ không được phục vụ đủ do cạnh tranh hoặc ưu tiên sai. | Upload nền chiếm mọi worker slot, tác vụ cần thiết không tiến triển. |
| **Livelock** | Các tác vụ vẫn chạy và phản ứng nhưng không tạo tiến bộ. | Hai worker liên tục nhường và retry ngay, không bao giờ commit. |
| **Priority inversion** | Tác vụ ưu tiên cao chờ tài nguyên do tác vụ ưu tiên thấp giữ. | Main cần lock mà worker nền giữ lâu. |
| **UI freeze / ANR** | Main thread bận hoặc chặn quá lâu; không nhất thiết có vòng chờ. | Đọc tệp lớn, giải mã ảnh hoặc runBlocking trên main. |

**Không gọi mọi ứng dụng bị đơ là deadlock.** Một phép truy vấn đồng bộ quá nặng trên main cũng làm UI đứng mà không có chu trình chờ. Phải quan sát thread/stack trace, coroutine dump, lock ownership và các tác vụ đang chạy trước khi kết luận.

### 2.4. Thread-safe không đồng nghĩa lifecycle-safe

Một callback có thể chạy trên main thread **đúng kỹ thuật** nhưng vẫn sai nếu màn hình đã đóng hoặc user đã chuyển tài khoản. Ngược lại, một worker có thể ghi database đúng giao dịch nhưng không được phép chạm vào TextView/UILabel.

Phân biệt:

- **Thread safety:** không có truy cập dữ liệu chia sẻ ngoài quy tắc đồng bộ.
- **Ordering correctness:** kết quả được áp theo ID/version/ý định phù hợp.
- **Lifecycle safety:** không cập nhật view hết hạn, không giữ Activity/controller cũ.
- **Persistence correctness:** dữ liệu đã hứa lưu thật sự được commit và khôi phục.
- **Authorization correctness:** kết quả và công việc gắn với đúng account/tenant.

## 3. Quy tắc UI thread trên Android và iOS

### 3.1. Android main thread làm gì?

**Main thread** xử lý phần lớn callback giao diện, input, layout/draw, lifecycle Activity/Fragment và nhiều sự kiện khác. Android Views **không phải tập đối tượng tùy ý sửa từ thread nền**. Nhiệm vụ CPU/I/O dài làm main không kịp đáp ứng frame/input, gây giật hoặc ANR.

Một mẫu sai:

~~~kotlin
Thread {
    val count = repository.countPendingSync()
    // SAI: trực tiếp sửa Android View từ background thread.
    binding.pendingText.text = "Chờ đồng bộ: " + count
}.start()
~~~

Một cách điều phối giao diện trong Activity khi callback đến từ thread nền:

~~~kotlin
runOnUiThread {
    binding.pendingText.text = "Chờ đồng bộ: " + count
}
~~~

**runOnUiThread** chỉ giải quyết **thread**. Nếu Activity cũ đã bị hủy hoặc tài khoản đã đổi, đoạn code vẫn có thể cập nhật sai object. Trong kiến trúc hiện đại, ưu tiên **ViewModel/Flow + lifecycle-aware collection** để screen hiện hành render snapshot mới, thay vì truyền binding xuyên các tầng.

### 3.2. Kotlin coroutines: main cho UI, IO cho blocking I/O

~~~kotlin
viewLifecycleOwner.lifecycleScope.launch {
    binding.statusText.text = "Đang đọc dữ liệu..."

    val report = withContext(Dispatchers.IO) {
        legacyBlockingRepository.loadReport("R-101")
    }

    // Khi quay lại context chính, chỉ cập nhật nếu lifecycle còn hợp lệ.
    binding.statusText.text = report.title
}
~~~

**Đoạn trên minh họa trong Fragment onViewCreated**; repository và binding được giả định tồn tại. Vì coroutine gắn với **viewLifecycleOwner.lifecycleScope**, khi view bị hủy scope sẽ bị hủy. Dù vậy, một API blocking không hợp tác cancellation có thể còn chạy trên thread IO; phần tiếp tục ở main chỉ xảy ra theo hợp đồng hủy coroutine. Không dùng mẫu này để giữ binding ở repository.

Nếu database/network library vốn đã cung cấp **suspend function không blocking main**, không cần bọc máy móc mọi lời gọi trong Dispatchers.IO. **Dispatchers.IO** đặc biệt hữu ích cho **blocking APIs**; **Dispatchers.Default** phù hợp với tác vụ CPU-bound như phân tích/biến đổi ảnh, với giới hạn bộ nhớ và luồng phù hợp.

### 3.3. SwiftUI/UIKit: main actor và vòng đời

UIKit view/controller và trạng thái giao diện SwiftUI cần được điều phối qua **MainActor/main thread** theo API cụ thể. Với Swift Concurrency, **@MainActor** giúp compiler diễn tả isolation thay vì chỉ mong callback tình cờ chạy đúng thread:

~~~swift
@MainActor
final class ReportScreenModel: ObservableObject {
    @Published private(set) var title = ""

    func show(title: String) {
        self.title = title
    }
}
~~~

Một async function đang chạy ở môi trường không thuộc MainActor có thể cập nhật qua:

~~~swift
await MainActor.run {
    model.show(title: "Biên bản R-101")
}
~~~

**Giả định model thuộc MainActor và đang còn là owner hợp lệ.** MainActor bảo đảm cách ly truy cập phù hợp; nó **không chứng minh R-101 vẫn là màn hình hiện tại** khi response trở về. Cần kiểm tra ID/version và hủy tác vụ theo vòng đời tương ứng.

### 3.4. Tác vụ nặng không biến mất khi gọi async

Đánh dấu hàm **async/suspend** không tự khiến mọi dòng CPU-bound trở nên nhẹ. Một vòng lặp xử lý bitmap lớn chạy trực tiếp trên main actor vẫn làm UI chậm. Hãy tách xử lý ảnh, nén, đọc tệp, database hoặc crypto sang API/dispatcher/executor phù hợp; sau đó chỉ đưa **kết quả nhỏ hoặc reference đến dữ liệu** về UI.

**Không dùng việc tự tạo hàng trăm thread để chữa giật UI**: giải pháp phải giới hạn concurrency, quản lý hủy và tôn trọng tài nguyên pin, nhiệt, bộ nhớ và hạn chế background của hệ điều hành.

## 4. Kotlin coroutines: structured concurrency, dispatcher và cancellation

**Structured concurrency** tổ chức các coroutine theo phạm vi cha–con. Thay vì phóng tác vụ vào một GlobalScope không ai quản lý, mỗi tác vụ có **owner**, cách hủy và xử lý lỗi rõ ràng.

### 4.1. Chọn scope theo ý nghĩa công việc

| Phạm vi | Tồn tại đến khi nào? | Dùng cho | Không phù hợp với |
| --- | --- | --- | --- |
| **viewLifecycleOwner.lifecycleScope** | Fragment view bị hủy. | Collect state và render view hiện tại. | Upload phải hoàn tất sau khi màn hình đóng. |
| **lifecycleScope của Activity/Fragment** | Owner bị hủy. | Công việc gắn owner theo lifecycle phù hợp. | Cập nhật Fragment View đã onDestroyView nếu scope vẫn sống. |
| **viewModelScope** | ViewModel được clear. | Xử lý ý định của màn hình, tạo UI state. | Công việc bền vững đòi hỏi tồn tại sau process death. |
| **Repository/Application scope có quản lý** | Theo hợp đồng dịch vụ/process. | Hoạt động chia sẻ khi nhiều màn hình cùng sử dụng, có policy rõ. | Tác vụ không có owner hoặc không thể hủy khi logout. |
| **WorkManager** | Công việc bền vững theo chính sách scheduler. | Sync queue, deferred background work có constraints/retry. | Cập nhật trực tiếp Views hoặc yêu cầu chọn credential trên UI. |

**viewModelScope không phải job queue bền vững**. Nó có thể sống qua một số configuration changes nhưng không sống sau khi tiến trình bị hệ điều hành kết thúc. Với công việc cần retry qua restart, ghi ý định vào durable storage và lập lịch công việc phù hợp.

### 4.2. Không dùng GlobalScope cho tương tác màn hình

Ví dụ phản diện:

~~~kotlin
fun onSaveClick() {
    GlobalScope.launch {
        repository.saveReport(draft)
        binding.statusText.text = "Đã lưu"
    }
}
~~~

Đoạn này thiếu quản lý lifecycle, có thể cập nhật view đã bị hủy, chạy trên context không phù hợp và khó kiểm thử. Nếu người dùng thoát màn hình, không có policy rõ để **hủy hay tiếp tục**.

Một thiết kế tốt phân tách:

1. Fragment chuyển **SaveRequested(draftId, changes)** tới ViewModel.
2. ViewModel điều phối thao tác theo owner, phát UiState.
3. Repository lưu bền vững với transaction và trả kết quả.
4. Nếu cần đồng bộ qua process death, repository ghi queue và WorkManager xử lý độc lập.
5. View mới render state từ repository khi quay lại, không giữ binding cũ.

### 4.3. Cancellation là hợp tác

~~~kotlin
suspend fun compressPhotos(
    items: List<PhotoSource>
): List<CompressedPhoto> = withContext(Dispatchers.Default) {
    items.map { source ->
        ensureActive()
        compressOnePhoto(source)
    }
}
~~~

Ví dụ giả định **PhotoSource, CompressedPhoto, compressOnePhoto** được định nghĩa; **ensureActive()** kiểm tra trạng thái coroutine để có thể dừng giữa các bước. Nếu **compressOnePhoto** là một lời gọi native blocking không hỗ trợ hủy, nó có thể không dừng ngay; cần giới hạn kích thước/tài nguyên và cleanup sau khi chạy.

**Không nuốt CancellationException**:

~~~kotlin
try {
    val result = repository.loadReport(reportId)
    render(result)
} catch (cancelled: CancellationException) {
    throw cancelled
} catch (error: IOException) {
    showRecoverableError()
}
~~~

Nếu bắt **Exception** rồi chuyển mọi lỗi thành state retry, cần bảo đảm cancellation được truyền đúng theo hợp đồng coroutine (trên JVM, CancellationException là một Exception). Bỏ qua cancellation có thể khiến coroutine tiếp tục ghi dữ liệu hoặc phát UI state dù owner đã biến mất.

### 4.4. Job cha, supervisor và lỗi một tác vụ con

Thông thường, một lỗi chưa được xử lý ở coroutine con có thể hủy phạm vi cha và các con liên quan theo quy tắc structured concurrency. **SupervisorJob/supervisorScope** có thể cô lập lỗi giữa những tác vụ con độc lập, nhưng không thay thế xử lý lỗi từng tác vụ:

~~~kotlin
suspend fun loadIndependentPanels(): Unit = supervisorScope {
    val reportJob = async {
        runCatching { repository.loadReportSummary() }
    }
    val pendingJob = async {
        runCatching { repository.loadPendingCount() }
    }

    val reportResult = reportJob.await()
    val pendingResult = pendingJob.await()
    // Mỗi kết quả có thể được render/lưu state theo chính sách riêng.
}
~~~

**Lưu ý:** ví dụ là khung ý tưởng, không phải phương án được quyền nuốt mọi exception: **runCatching** cũng có thể bắt CancellationException, vì vậy production nên xử lý cancellation riêng thay vì dùng runCatching máy móc trong coroutine. Nếu hai panel không độc lập về mặt dữ liệu, việc cô lập lỗi có thể tạo UI thiếu nhất quán.

### 4.5. Timeout không đồng nghĩa giao dịch bị rollback

~~~kotlin
val result = withTimeoutOrNull(8_000L) {
    remoteApi.uploadReport(reportId, requestId)
}
~~~

Timeout làm coroutine **ngừng chờ theo hợp đồng**, nhưng không bảo đảm máy chủ **chưa nhận hoặc chưa commit request**. Vì vậy retry phải dùng **requestId/idempotency** và trạng thái server. Một timeout là **không biết kết quả**, không phải chứng minh upload thất bại.

### 4.6. Giới hạn concurrency để bảo vệ pin và bộ nhớ

Nếu R-101 có 100 ảnh, launch 100 tác vụ nén full-resolution cùng lúc có thể tăng RAM và gây lỗi OOM. Một cách điều tiết:

~~~kotlin
val limiter = Semaphore(permits = 3)

coroutineScope {
    photos.map { photo ->
        async(Dispatchers.Default) {
            limiter.withPermit {
                compressOnePhoto(photo)
            }
        }
    }.awaitAll()
}
~~~

Ví dụ giả định **photos** và **compressOnePhoto** có type phù hợp, import **kotlinx.coroutines.sync.Semaphore/withPermit**. Semaphore giới hạn **số tác vụ nén cùng lúc**, không làm riêng thuật toán nén ít bộ nhớ hơn. Cần cân nhắc giới hạn kích thước ảnh, streaming, cancellation và xử lý lỗi từng ảnh.

**Tránh giữ một Mutex/Semaphore qua toàn bộ một request mạng nhiều giây nếu có thể chia thành các bước nhanh hơn**; giữ tài nguyên lâu dễ tạo tranh chấp, tăng latency và làm UI có cảm giác đứng dù không có deadlock.

## 5. Kotlin: bảo vệ state dùng chung bằng Mutex, atomic và single writer

Giả sử có hai coroutine tăng bộ đếm pending bằng kiểu read-modify-write:

~~~kotlin
var pendingCount = 0

suspend fun addPendingUnsafe() {
    val old = pendingCount
    yield() // Cho tác vụ khác chạy xen vào ở điểm này.
    pendingCount = old + 1
}
~~~

Nếu hai coroutine cùng đọc **0**, rồi đều ghi **1**, kết quả sai (đáng lẽ **2**). Đây là **lost update**. Một data structure thread-safe không tự sửa được phép toán gồm nhiều bước nếu từng bước không được phối hợp.

### 5.1. Mutex với withLock

~~~kotlin
class InMemoryPendingCounter {
    private val mutex = Mutex()
    private var count = 0

    suspend fun increment(): Int = mutex.withLock {
        count += 1
        count
    }

    suspend fun current(): Int = mutex.withLock {
        count
    }
}
~~~

**Mutex** của kotlinx.coroutines là công cụ đồng bộ dành cho coroutine; **withLock** giải phóng mutex khi block hoàn tất hoặc throw. Vì block của **withLock** là lambda không suspend, không thể tùy tiện gọi một hàm suspend bên trong để giữ khóa qua thao tác mạng; đây là một thiết kế giúp giảm việc giữ khóa qua lời gọi bất định.

**Giới hạn:** counter trên chỉ nằm trong **một instance object trong một process**. Nếu app có hai process, worker độc lập hoặc server cùng cập nhật, mỗi process có Mutex khác nhau và không có bảo đảm toàn hệ thống.

### 5.2. StateFlow.update cho biến đổi nguyên tử trong memory

~~~kotlin
data class QueueUiState(
    val pending: Int = 0,
    val isSyncing: Boolean = false
)

class QueueViewModel : ViewModel() {
    private val _uiState = MutableStateFlow(QueueUiState())
    val uiState = _uiState.asStateFlow()

    fun updatePendingFromRepository(newValue: Int) {
        _uiState.update { old ->
            old.copy(pending = newValue)
        }
    }
}
~~~

**MutableStateFlow.update** thực hiện cập nhật giá trị theo cơ chế nguyên tử đối với **state trong memory**. Lambda có thể được đánh giá lại khi cạnh tranh, nên **không đặt side effect** như gửi API, ghi database, tăng số đo ngoài hoặc điều hướng trong lambda update.

Ví dụ phản diện:

~~~kotlin
_uiState.update { old ->
    remoteApi.sendReport() // Không phù hợp: side effect / suspend.
    old.copy(pending = old.pending + 1)
}
~~~

**Không dùng đếm pending bằng cách +1 ở UI** làm nguồn sự thật cho hàng đợi thực: insert có thể fail/rollback, nhiều worker có thể giải quyết một item hoặc nhiều màn hình cùng cập nhật. Pending count phải **được suy ra từ repository/Room**, rồi ViewModel phát snapshot mới.

### 5.3. AtomicInteger và phép toán nhiều bước

Với một bộ đếm JVM đơn giản, có thể dùng **AtomicInteger.incrementAndGet()**. Nhưng nếu nghiệp vụ cần “chỉ tăng khi chưa tồn tại reportId” thì một atomic counter vẫn thiếu điều kiện về set ID. Cần bảo vệ **toàn bộ bất biến**:

~~~text
Invariant: pendingCount == số reportId duy nhất có syncState=QUEUED
~~~

Muốn bảo đảm bất biến này qua restart và nhiều writer, hãy đưa nó vào **schema/database transaction/unique constraints**, không rải một AtomicInteger và MutableSet ở hai object.

### 5.4. Single-writer/actor model

Một phương án khác là để **một coroutine hoặc actor có quản lý** sở hữu MutableMap, các nơi khác chỉ gửi **command** qua Channel. Mô hình:

~~~mermaid
flowchart LR
    UI["UI command"] --> CH["Channel / message queue"]
    WORKER["Background event"] --> CH
    NETWORK["Server result"] --> CH
    CH --> OWNER["Một state owner xử lý tuần tự"]
    OWNER --> SNAP["Immutable state snapshot"]
    SNAP --> UI
~~~

Ưu điểm: thay vì mỗi caller sửa trực tiếp state, các command có thứ tự xử lý rõ trong owner. Nhưng **Channel trong RAM không phải queue bền vững**: khi process bị kill, những message chưa commit mất theo. Ngoài ra cần chính sách **buffer/backpressure, cancellation, error và owner scope**. Actor không thay thế database transaction/authorization.

### 5.5. Chọn công cụ theo bất biến cần bảo vệ

| Nhu cầu | Công cụ thường phù hợp | Chú ý |
| --- | --- | --- |
| Tăng counter đơn giản trong RAM | AtomicInteger hoặc StateFlow.update. | Không đại diện cho dữ liệu đã commit. |
| Sửa vài trường memory cùng lúc | Mutex, single-writer actor hoặc state holder trên một dispatcher. | Mọi writer phải đi qua cùng cơ chế. |
| Render UI state bất biến | StateFlow/LiveData qua lifecycle owner. | Không gọi side effect trong render. |
| Ghi DB gồm nhiều row | Room transaction + constraint/CAS. | Xác định isolation và logic xung đột. |
| Upload retry qua process death | Durable queue + WorkManager + server idempotency. | Không dựa vào mutex process. |
| Nhiều thiết bị sửa một entity | Server revision/ETag, optimistic concurrency hoặc conflict policy. | Client local lock không thể phối hợp các thiết bị. |

## 6. Tránh stale response, duplicate event và nhầm ID màn hình

Một race không cần hai thread ghi cùng một object: chỉ cần **hai yêu cầu hoàn tất khác thứ tự mong muốn**.

### 6.1. Ví dụ tìm kiếm: response cũ đến sau

~~~text
t0  User nhập "van"   -> request Q1
t1  User nhập "van A" -> request Q2
t2  Q2 trả về         -> UI hiện kết quả cho "van A"
t3  Q1 trả về         -> UI hiện kết quả cho "van"    [SAI]
~~~

Nếu mọi callback đều set items mà không xác định query hiện tại, người dùng thấy dữ liệu cũ.

### 6.2. Dùng flatMapLatest cho yêu cầu phụ thuộc query

~~~kotlin
class SearchViewModel(
    private val repository: ReportSearchRepository
) : ViewModel() {
    private val query = MutableStateFlow("")

    val results: StateFlow<SearchUiState> =
        query
            .debounce(300)
            .distinctUntilChanged()
            .flatMapLatest { text ->
                repository.searchAsFlow(text)
            }
            .stateIn(
                viewModelScope,
                SharingStarted.WhileSubscribed(5_000),
                SearchUiState.Empty
            )

    fun onQueryChanged(value: String) {
        query.value = value
    }
}
~~~

**Mã giả định** kiểu Repository/SearchUiState, cùng các imports và thư viện Flow phù hợp. Khi query đổi, **flatMapLatest** chuyển sang source mới và ngừng collect source cũ theo hợp đồng. Nếu backend hoặc lời gọi blocking không hỗ trợ cancellation, request cũ có thể vẫn tiêu tốn tài nguyên: phải xem client HTTP và policy dừng request.

**debounce chỉ thích hợp cho hành vi gõ tìm kiếm**, không phải bảo đảm lưu draft. Nếu đang ghi biên bản và người dùng bấm Lưu, không dùng debounce làm tín hiệu dữ liệu đã commit.

### 6.3. Request generation cho callback không thể hủy

Khi library trả callback không hủy được, có thể gắn một **generation ID** tại lúc khởi tạo và chỉ nhận kết quả của generation hiện tại:

~~~kotlin
class SearchCoordinator {
    private var generation = 0L

    // Các phương thức này được gọi trên main thread.
    fun startSearch(
        query: String,
        request: (String, (List<String>) -> Unit) -> Unit,
        render: (List<String>) -> Unit
    ) {
        val myGeneration = ++generation
        request(query) { items ->
            // Provider phải trả callback về main hoặc caller chuyển về main
            // trước khi kiểm tra generation và render.
            if (myGeneration == generation) {
                render(items)
            }
        }
    }
}
~~~

Đây là ví dụ single-thread confinement: **generation chỉ an toàn nếu mọi thao tác đọc/ghi và callback được thực hiện trên main**. Nếu callback chạy trên worker thread, phải đưa kết quả về main/actor trước khi so sánh hoặc bảo vệ bằng synchronization phù hợp. Thêm generation ID không tự làm callback thread-safe.

### 6.4. Màn hình detail phải kiểm tra entity ID

Người dùng đang xem R-101 rồi bấm sang R-102. Request tải ảnh của R-101 có thể trả muộn. Mỗi kết quả cần được gắn với **reportId**, và owner UI chỉ render khi ID phù hợp hoặc tạo một **ViewModel riêng theo back-stack entry**.

Không dùng một singleton mutable **currentReport** cho mọi màn hình, rồi để bất kỳ callback nào gán **currentReport = result**; khi hai cửa sổ iPad/Android multi-window cùng mở các biên bản khác nhau, kết quả sẽ đè nhau.

### 6.5. Duplicate click không phải chỉ là UI race

Một Button có thể được nhấn nhanh hai lần. Disable nó trong lúc isSaving là biện pháp UX hữu ích, nhưng không đủ để chống:

- Hai cửa sổ cùng lưu một ID.
- App restart sau khi gửi request nhưng chưa nhận response.
- WorkManager tự retry khi mạng gián đoạn.
- Người dùng đăng nhập cùng tài khoản trên thiết bị thứ hai.
- Server ghi thành công nhưng response bị mất.

**Muốn đúng một hiệu ứng nghiệp vụ**, phải xác định **transaction/unique key/idempotency và version** tại tầng có thẩm quyền. Một logic kiểm tra **if (isSaving) return** chỉ giảm lặp trong cùng ViewModel.

## 7. Deadlock trong Android: khóa, vòng chờ và blocking main

### 7.1. runBlocking trên UI thread là một dấu hiệu cảnh báo

Ví dụ phản diện:

~~~kotlin
// KHÔNG VIẾT TRONG onCreate, onClick hoặc Composable:
runBlocking {
    val report = repository.loadReport("R-101")
    showReport(report)
}
~~~

**runBlocking** chặn thread gọi trong khi chờ coroutine hoàn tất. Nếu gọi trên main, UI không nhận input/vẽ frame trong thời gian chờ; nếu coroutine hoặc callback cần quay về chính main thread để hoàn tất, có thể hình thành vòng chờ dẫn tới deadlock hoặc treo.

Sửa bằng cách launch từ owner phù hợp:

~~~kotlin
viewLifecycleOwner.lifecycleScope.launch {
    renderLoading()
    try {
        val report = repository.loadReport("R-101")
        renderReport(report)
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (error: IOException) {
        renderError()
    }
}
~~~

**Giả định** loadReport là suspend/non-blocking hoặc repository tự chuyển blocking work khỏi main. Nếu loadReport thực hiện **blocking I/O** trong thân mà không đổi dispatcher, coroutine trên main vẫn gây giật UI. Nhiệm vụ UI được hủy theo viewLifecycleOwner, trong khi dữ liệu đã commit là trách nhiệm repository.

### 7.2. Hai khóa đảo thứ tự

Ví dụ phản diện với Java/Kotlin locks:

~~~kotlin
val lockReport = Any()
val lockQueue = Any()

fun updateReportThenQueue() {
    synchronized(lockReport) {
        synchronized(lockQueue) {
            // Sửa report và queue.
        }
    }
}

fun updateQueueThenReport() {
    synchronized(lockQueue) {
        synchronized(lockReport) {
            // Sửa queue và report.
        }
    }
}
~~~

Nếu hai hàm chạy từ hai threads, một thread có thể giữ **lockReport** chờ **lockQueue**, thread kia giữ **lockQueue** chờ **lockReport**.

**Cách phòng tránh** thường gồm:

1. Định nghĩa **một thứ tự lấy khóa nhất quán**, ví dụ luôn lockReport trước lockQueue.
2. Giảm phạm vi khóa và tránh lồng khóa nếu có thể.
3. Không thực hiện network/IO blocking lâu khi đang giữ lock.
4. Tránh callback sang module không kiểm soát trong vùng khóa: callback có thể lấy khóa khác hoặc reenter cùng hệ thống.
5. Nếu là tính nhất quán database, ưu tiên **transaction trong repository** thay cho hai lock memory không giải quyết atomic commit.

### 7.3. Không giữ monitor khi chờ công việc cần monitor đó

~~~text
Thread A:
  hold(lock)
  wait for callback completion

Thread B / callback:
  needs(lock) to mark completion

=> A đợi B; B đợi A giải phóng lock.
~~~

Ngay cả khi hai tác vụ không lấy hai khóa khác nhau, **chặn đợi callback** khi đang giữ một khóa cũng có thể gây deadlock. Thiết kế API bất đồng bộ theo hướng **phát kết quả ngoài vùng lock** và tránh giao nhau giữa UI thread, database thread và callback tự phát.

### 7.4. Kotlin Mutex không làm transaction mạng trở nên nguyên tử

Ví dụ:

~~~kotlin
class LocalDraftCoordinator {
    private val mutex = Mutex()
    private var selectedReportId: String? = null

    suspend fun selectReport(id: String) {
        mutex.withLock {
            selectedReportId = id
        }
    }

    suspend fun currentSelection(): String? =
        mutex.withLock { selectedReportId }
}
~~~

Mutex bảo vệ một **biến memory** trong cùng coordinator. Nếu app restart, selectedReportId mất; nếu báo cáo R-101 đã bị xóa ở server thì ID trong memory không chứng minh được tính hợp lệ. Một màn hình chi tiết phải **kiểm tra repository và quyền** khi dùng ID.

### 7.5. Không đợi đồng bộ để vẽ màn hình

Một phản diện khác:

~~~text
onClick Save
   -> block main thread until worker uploads
   -> worker waits for network / system constraint
   -> user cannot tap Back, UI không phản hồi
~~~

Tác vụ nền có thể không được chạy ngay theo chính sách hệ điều hành. Đối với một luồng offline-first, **lưu biên bản cục bộ** rồi phát trạng thái **QUEUED** là một ranh giới nghiệp vụ riêng; không giữ main thread chờ SYNCED. Cho người dùng tiếp tục làm việc và có cách xem tiến trình đồng bộ sau.

### 7.6. Dấu hiệu deadlock so với blocking I/O

| Quan sát | Khả năng ưu tiên điều tra |
| --- | --- |
| Main stack nằm tại runBlocking/future.get/join chờ callback main | Main-thread wait/deadlock hoặc blocking design. |
| Nhiều threads cùng WAITING tại locks với owner vòng tròn | Lock inversion/deadlock. |
| Main stack đang decode bitmap/JSON lớn | CPU overload trên main, chưa chắc deadlock. |
| Worker chờ server không phản hồi | Network timeout/retry policy; không tự kết luận khóa. |
| UI vẫn animate nhưng danh sách không cập nhật | Stale state, lifecycle collector, starvation hoặc Flow không phát snapshot. |

Khi test, lưu **stack traces, lock owner, coroutine job state, requestId và thời điểm sự kiện**, tránh chỉ tăng timeout để che vấn đề.

## 8. UI state và lifecycle trong Android: chỉ render snapshot hiện tại

### 8.1. Một đường dữ liệu một chiều

~~~mermaid
flowchart LR
    USER["UI Event"] --> VM["ViewModel / state holder"]
    VM --> REPO["Repository / use case"]
    REPO --> DB["Room / file / server"]
    DB --> FLOW["Flow của snapshot mới"]
    FLOW --> VM
    VM --> STATE["StateFlow<UiState>"]
    STATE --> UI["Compose / Fragment render"]
~~~

Giao diện **không nên trực tiếp tăng counter pending và đồng thời ghi database**. Nếu insert thất bại, UI sẽ hiển thị sai. Cách chắc hơn là repository commit rồi Flow dữ liệu phát snapshot, ViewModel map thành UI state.

### 8.2. Compose: tránh side effect trong body

Sai:

~~~kotlin
@Composable
fun ReportDetailBad(
    reportId: String,
    viewModel: ReportViewModel
) {
    viewModel.uploadReport(reportId) // SAI: có thể gọi mỗi lần recompose.
    Text("Biên bản " + reportId)
}
~~~

Đúng hơn:

~~~kotlin
@Composable
fun ReportDetailScreen(
    uiState: ReportUiState,
    onSyncClicked: () -> Unit
) {
    Column {
        Text(uiState.title)
        Text(uiState.syncStatusLabel)
        Button(
            onClick = onSyncClicked,
            enabled = !uiState.isSyncing
        ) {
            Text("Yêu cầu đồng bộ")
        }
    }
}
~~~

Đây là **Composable stateless mẫu**, giả định ReportUiState có các thuộc tính và caller nối callback với ViewModel/use case. **Không bắt đầu upload trong việc render**; user event hoặc scheduler tạo ý định, repository dùng requestId và lưu bền vững. Việc isSyncing=false không tự đảm bảo không có request trùng từ một caller khác.

### 8.3. Lifecycle-aware Flow collection

Trong Compose:

~~~kotlin
@Composable
fun ReportRoute(viewModel: ReportViewModel) {
    val state by viewModel.uiState
        .collectAsStateWithLifecycle()

    ReportDetailScreen(
        uiState = state,
        onSyncClicked = viewModel::onSyncClicked
    )
}
~~~

Ví dụ yêu cầu **androidx.lifecycle.compose.collectAsStateWithLifecycle** và ViewModel phù hợp. API mặc định thu thập state khi lifecycle ở trạng thái thích hợp, giảm công việc UI ở nền; UI phải hiển thị đúng state sau khi quay lại foreground.

Trong Fragment:

~~~kotlin
override fun onViewCreated(
    view: View,
    savedInstanceState: Bundle?
) {
    super.onViewCreated(view, savedInstanceState)

    viewLifecycleOwner.lifecycleScope.launch {
        viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
            viewModel.uiState.collect { state ->
                render(state)
            }
        }
    }
}
~~~

**render** chỉ cập nhật các View thuộc binding hiện tại. Fragment phải null binding theo view lifecycle (thường ở onDestroyView), và không đưa binding vào ViewModel/worker. Khi repeatOnLifecycle bắt đầu collect lại, **StateFlow có thể phát state gần nhất**, nên render state không được gửi lại API/điều hướng không chủ đích.

### 8.4. State của ô nhập khác dữ liệu đã được commit

Một ô EditText/TextField có thể chứa nội dung người dùng đang nhập. Có thể dùng **rememberSaveable/SavedStateHandle** cho dữ liệu UI nhỏ với giới hạn và chính sách rõ, nhưng **không dùng nó để tuyên bố đã lưu biên bản**. Khi user nhấn Lưu:

~~~text
EDITING -> SAVING_LOCAL -> QUEUED (sau commit) -> UPLOADING -> SYNCED
                     \-> SAVE_FAILED
~~~

Nếu Activity bị hủy khi đang SAVING_LOCAL, coroutine ViewModel có thể bị hủy khi owner clear; vì vậy repository cần xác định **điểm commit**, bảo đảm tác vụ là transaction hợp lệ hoặc có đường retry/correctness sau restart. Với ảnh lớn/tệp ngoài DB, cần cơ chế commit marker/cleanup tương ứng. **Không dùng một boolean in-memory làm bằng chứng dữ liệu đã lưu.**

### 8.5. Không cập nhật một ViewBinding cũ từ callback

~~~kotlin
// Phản diện: một singleton lưu binding để worker gọi cập nhật:
object ReportUiBridge {
    var binding: FragmentReportBinding? = null
}
~~~

Khi Fragment view được tạo lại, binding cũ có thể giữ Activity/Views và gây leak, trong khi callback từ worker cập nhật một màn hình không còn hiển thị. Hãy để worker ghi repository và View hiện tại **observe trạng thái**, không chuyển binding qua boundary.

### 8.6. Permission và Activity Result cũng có race

Người dùng bấm “Thêm ảnh”, hệ thống mở permission dialog, trong lúc đó app bị tạo lại hoặc user đổi reportId. Kết quả cấp quyền đến muộn **không được tự động đính ảnh vào R-102** chỉ vì biến currentReport đã đổi.

Luồng an toàn:

1. Ghi rõ **request context**: biên bản/localId cần nhận ảnh.
2. Đăng ký **Activity Result API** theo lifecycle và khóa trả kết quả phù hợp.
3. Khi callback tới, kiểm tra ID/context còn hợp lệ; nếu app restart, khôi phục request state nhỏ theo cơ chế được hỗ trợ.
4. Sao chép/quản lý file/URI theo chính sách; repository commit metadata ảnh vào đúng biên bản.
5. Nếu request không còn hợp lệ, hủy/cleanup file tạm; không âm thầm thêm ảnh vào biên bản khác.

Với iOS UIImagePickerController/PHPicker/PhotosPicker hoặc các camera APIs, câu hỏi tương tự tồn tại: **một kết quả ảnh có thể đến sau khi scene/controller người dùng đang xem đã đổi**. Dùng ID nghiệp vụ và ownership rõ.

### 8.7. Tránh render sai tài khoản sau logout

Một request tải R-101 dưới session A có thể trả về sau khi user đã logout và đăng nhập B. Không đủ để kiểm tra reportId; còn phải kiểm tra **account/tenant/session generation**. Repository nên phân vùng cache, hủy hoặc bỏ kết quả cũ theo quyền, và server luôn thực thi object-level authorization.

**Một kết quả hợp lệ về kỹ thuật nhưng sai phiên người dùng vẫn là lỗi an toàn dữ liệu.**

## 9. Giao dịch database và optimistic concurrency

### 9.1. Vấn đề read–modify–write

Một mẫu thiếu an toàn:

~~~kotlin
suspend fun renameReportUnsafe(id: String, newTitle: String) {
    val original = dao.getById(id)
    dao.update(original.copy(title = newTitle))
}
~~~

Nếu tác vụ khác đọc cùng bản ghi và thay note/ảnh giữa hai lời gọi, **dao.update** ghi lại toàn bộ object có thể làm mất thay đổi. Đó là lý do không nên chỉ dựa vào **suspend** để bảo đảm tính nguyên tử.

### 9.2. Cập nhật đúng field và kiểm tra revision

Ví dụ DAO:

~~~kotlin
@Dao
interface ReportDao {
    @Query(
        """
        UPDATE reports
        SET title = :newTitle, revision = revision + 1
        WHERE localId = :id AND revision = :expectedRevision
        """
    )
    suspend fun updateTitleIfCurrent(
        id: String,
        expectedRevision: Long,
        newTitle: String
    ): Int
}
~~~

**Kết quả Int** cho biết số row được cập nhật. Nếu trả **0**, có thể bản ghi không tồn tại hoặc revision đã thay đổi; caller phải xử lý **conflict/not found**, không tự thông báo “đã lưu”. Một câu SQL UPDATE có điều kiện revision làm **compare-and-set tại database**, bảo vệ tốt hơn kiểm tra một biến bool ở UI.

Để phân biệt **không tồn tại** với **xung đột**, có thể truy vấn lại record trong transaction theo yêu cầu thiết kế. **Không tự retry vô hạn mà bỏ qua thay đổi của người khác**, vì chiến lược conflict là vấn đề nghiệp vụ.

### 9.3. Transaction cho nhiều thay đổi

~~~kotlin
class ReportRepository(
    private val database: AppDatabase,
    private val reportDao: ReportDao,
    private val queueDao: SyncQueueDao
) {
    suspend fun renameAndQueue(
        id: String,
        expectedRevision: Long,
        newTitle: String
    ) {
        database.withTransaction {
            val rows = reportDao.updateTitleIfCurrent(
                id, expectedRevision, newTitle
            )
            check(rows == 1) { "Biên bản đã thay đổi hoặc không tồn tại" }

            queueDao.enqueueRevisionFor(id)
        }
    }
}
~~~

Đoạn trên **giả định AppDatabase, ReportDao, SyncQueueDao và withTransaction** có cấu hình Room/AndroidX thích hợp. **enqueueRevisionFor** trong sản phẩm phải gắn đúng revision vừa cập nhật và có unique constraint/idempotency phù hợp. Nếu throw bên trong transaction, phần ghi trong transaction được rollback theo API Room; kết quả UI chỉ nên báo thành công sau khi transaction hoàn tất.

### 9.4. File system và database không có transaction ACID chung đơn giản

Một biên bản có hai ảnh; file đã được ghi nhưng insert metadata DB thất bại, hoặc DB đã commit nhưng file đang copy chưa xong. Vì database transaction thường **không bao trùm cả việc ghi tệp**, cần thiết kế:

1. Tạo tệp tạm trong vùng ứng dụng, không vội công bố là ảnh đã lưu.
2. Ghi/flush và kiểm tra tệp đủ điều kiện theo hợp đồng, dùng tên/ID ổn định.
3. Commit row biên bản/metadata ảnh/queue trong database transaction.
4. Chỉ phát trạng thái **Saved locally** sau khi các bất biến cần thiết đều đạt.
5. Khi thao tác bị gián đoạn, có **cleanup/reconciliation** tệp mồ côi hoặc metadata thiếu file.

Nếu tính bền vững nghiêm ngặt yêu cầu chống mất điện/crash, còn phải xem **fsync, atomic rename, database journaling và storage semantics** theo nền tảng; không tuyên bố an toàn tuyệt đối chỉ vì một API write trả về.

### 9.5. Transaction trên thiết bị không thay được server CAS

Giả sử Android và iOS đều sửa R-101 khi offline. Cả hai database local có thể **commit hợp lệ**. Khi đồng bộ, server cần quyết định:

- **Optimistic locking** với revision/ETag/If-Match.
- **Merge policy** theo field hoặc nghiệp vụ, khi có đủ thông tin.
- **Conflict UI** để người dùng chọn phiên bản khi không tự hợp nhất an toàn.
- **Event log** hoặc dữ liệu trung gian để phục hồi thay đổi nếu hợp đồng yêu cầu.

Không giải quyết bằng một Mutex ở Android vì Mutex đó không thể khóa phiên SwiftUI trên iPhone khác.

## 10. Đồng bộ ngoại tuyến: retry, idempotency, worker và thứ tự sự kiện

Trong FieldNotes, người dùng có thể nhấn Lưu ở R-101 khi đang offline. Sau khi repository commit biên bản và hai ảnh, UI hiển thị **Đã lưu trên thiết bị — Chờ đồng bộ**. Khi mạng trở lại, một worker đọc queue. **Không được đánh đồng việc có mạng với việc server đã xác nhận.**

### 10.1. Ba danh tính khác nhau

| Danh tính | Ví dụ giả định | Dùng để làm gì? |
| --- | --- | --- |
| **localId** | local-R101 | Xác định biên bản cục bộ, không đổi sau sync. |
| **revision** | 4, rồi 5 | Phân biệt phiên bản nội dung và phát hiện sửa cạnh tranh. |
| **requestId / idempotency key** | upload-local-R101-r5 | Xác định một thao tác gửi cụ thể để server tránh xử lý trùng khi retry. |

**requestId không phải UUID tạo mới mỗi lần retry.** Nếu timeout rồi tạo requestId khác cho cùng một ý định, server có thể coi đó là thao tác mới và tạo bản ghi trùng. Đồng thời **một revision mới** phải có identity gửi mới nếu logic nghiệp vụ coi đó là một thay đổi khác.

### 10.2. Điểm phát sinh race khi đồng bộ

~~~text
T0: R-101 revision=4, status=QUEUED
T1: Worker bắt đầu upload revision=4
T2: User sửa ghi chú, repository commit revision=5, QUEUED
T3: Server chấp nhận upload revision=4
T4: Worker ghi SYNCED cho R-101 không kiểm tra version   [SAI]

Kết quả: revision=5 chưa gửi nhưng UI báo Đã đồng bộ.
~~~

**Cách sửa:** response từ server mang thông tin rõ **revision/requestId đã được xác nhận**; repository chỉ đánh dấu synced cho đúng revision. Nếu revision hiện hành đã tăng lên 5, xác nhận revision 4 **không được xóa queue của revision 5**.

### 10.3. Conditional update cho ACK

Ví dụ DAO khái niệm:

~~~kotlin
@Query(
    """
    UPDATE reports
    SET syncState = 'SYNCED', syncedRevision = :ackRevision
    WHERE localId = :reportId
      AND revision = :ackRevision
      AND syncState IN ('QUEUED', 'UPLOADING')
    """
)
suspend fun markSyncedIfCurrent(
    reportId: String,
    ackRevision: Long
): Int
~~~

Nếu một worker xác nhận revision 4 trong khi DB đã có revision 5, số row cập nhật là **0**: đó là kết quả **đúng** cho conditional update. Metadata ACK revision 4 có thể vẫn cần lưu vào bảng sync history riêng; tuyệt đối không đánh dấu revision 5 đã đồng bộ.

Trong hệ thống thật, **unique constraints, FK, requestId, server version và transaction** cần được thiết kế cùng nhau để tránh mất queue hoặc ghi chồng state. Một câu UPDATE minh họa chưa đủ thay thế toàn bộ outbox protocol.

### 10.4. Outbox pattern cho ý định gửi bền vững

~~~mermaid
flowchart TD
    USER["Nhấn Lưu"] --> TX["Transaction local: report + outbox event"]
    TX --> COMMIT{"Commit thành công?"}
    COMMIT -->|Không| ERR["SaveFailed, không báo đã lưu"]
    COMMIT -->|Có| QUEUED["UI: Saved locally/Queued"]
    QUEUED --> WM["WorkManager / scheduler"]
    WM --> CLAIM["Claim event và đọc snapshot"]
    CLAIM --> API["POST với requestId ổn định"]
    API --> R{"Server outcome"}
    R -->|ACK hợp lệ| ACK["Transaction: ghi ACK đúng revision"]
    R -->|Timeout/5xx| RETRY["Backoff và retry cùng key"]
    R -->|401/403| AUTH["Dừng / cần auth hoặc lỗi quyền"]
    RETRY --> WM
    ACK --> QUEUED
~~~

**Outbox** là bảng/cấu trúc lưu ý định gửi trong cùng transaction với bản ghi nghiệp vụ. Nó giảm tình huống DB đã lưu nhưng app chết trước khi kịp enqueue một công việc chỉ nằm trong RAM. **WorkManager là scheduler**, còn outbox là nguồn thông tin **chưa gửi/đang gửi/đã xác nhận** có thể được đọc lại qua restart.

### 10.5. Unique work trong WorkManager

Trên Android:

~~~kotlin
val request = OneTimeWorkRequestBuilder<SyncPendingReportsWorker>()
    .setConstraints(
        Constraints.Builder()
            .setRequiredNetworkType(NetworkType.CONNECTED)
            .build()
    )
    .setBackoffCriteria(
        BackoffPolicy.EXPONENTIAL,
        30,
        TimeUnit.SECONDS
    )
    .build()

WorkManager.getInstance(context).enqueueUniqueWork(
    "fieldnotes-sync-queue",
    ExistingWorkPolicy.KEEP,
    request
)
~~~

**Mã giả định** project có androidx.work, worker class và imports phù hợp. **ExistingWorkPolicy.KEEP** tránh thêm một chuỗi unique work mới khi có unique work chưa hoàn tất mang tên đó; lựa chọn KEEP/REPLACE/APPEND phải phù hợp nhu cầu thật. **KEEP không chứng minh server exactly-once**, không cấm những request trước đó đã tới server, và không thay thế transaction của outbox. Worker nên đọc queue hiện tại từ repository, không cố nhét toàn bộ ảnh/biên bản vào WorkManager Data (kích thước bị giới hạn).

### 10.6. CoroutineWorker và giới hạn của job

~~~kotlin
class SyncPendingReportsWorker(
    appContext: Context,
    params: WorkerParameters,
    private val repository: ReportSyncRepository
) : CoroutineWorker(appContext, params) {
    override suspend fun doWork(): Result {
        return try {
            repository.processPendingBatch()
            Result.success()
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (error: TransientNetworkException) {
            Result.retry()
        } catch (error: InvalidSessionException) {
            // Policy: giữ queue, yêu cầu người dùng đăng nhập lại.
            Result.failure()
        }
    }
}
~~~

**Ví dụ phụ thuộc DI/WorkerFactory để inject repository**, các lớp exception chỉ là ví dụ nghiệp vụ, chưa có implement. Cần phân biệt kết quả **một batch đầy đủ/partial**: nếu trong batch có một item lỗi nhưng doWork trả success, app phải chắc chắn queue còn lại sẽ được lên lịch/nhận diện lại. Không chạy vòng vô hạn trong worker để chờ network hay user nhập mật khẩu; WorkManager chịu **giới hạn runtime, stoppage, constraints và backoff**.

### 10.7. Claim queue không được dựa vào isRunning trong RAM

Hai worker hoặc tiến trình khác có thể cùng nhìn thấy event ở trạng thái QUEUED. Một biến **var isUploading** trong singleton không tạo khóa bền vững. Thay vào đó:

1. Database transaction **claim một event** theo event ID/version/lease trong điều kiện hiện tại.
2. Worker chỉ gửi những event claim thành công hoặc dùng cơ chế idempotency server nếu claim không thể loại trừ mọi retry.
3. Ghi ACK đúng version; lease hết hạn có thể giúp phục hồi job bị kill.
4. Thiết kế state machine **QUEUED → IN_FLIGHT → ACKED** và quy tắc khi worker bị stop.
5. Đảm bảo **chính xác một hiệu ứng nghiệp vụ** bằng idempotency/uniqueness tại nơi side effect xảy ra, không hứa exactly-once execution của worker.

### 10.8. Không mở màn hình hoặc xin quyền từ background worker

Nếu ảnh cần camera permission, quyền phải được xin trong **UI có mặt người dùng**, không phải khi Worker đang đồng bộ. Nếu session hết hạn, worker không thể tự bật Credential Manager/AuthenticationServices UI tùy ý rồi giả định người dùng sẽ tương tác. Worker có thể ghi trạng thái **AUTH_REQUIRED** và UI đưa ra hành động đăng nhập lại khi người dùng mở app.

### 10.9. Hai ảnh và thứ tự commit

R-101 có hai ảnh. Một yêu cầu upload biên bản có thể đã tạo server record, trong khi ảnh thứ hai upload thất bại. Cần quy định nghiệp vụ:

- Có chấp nhận **report shell** trước ảnh, rồi upload attachment riêng không?
- Mỗi ảnh có **photoId, hash hoặc requestId** ổn định không?
- Server có hỗ trợ **resume/multipart** hay chỉ tạo mới?
- Khi retry ảnh thứ hai, có bị lưu hai attachment không?
- UI phân biệt **biên bản đã đồng bộ** và **ảnh còn chờ** như thế nào?

**Không hiển thị SYNCED chung cho R-101** khi quy tắc sản phẩm yêu cầu cả hai ảnh phải tới server mà ảnh P-02 vẫn QUEUED. Trạng thái chi tiết/snapshot bền vững phải phản ánh đủ các thành phần cần đồng bộ.

## 11. Swift: GCD, DispatchQueue và tránh chặn main thread

Trước Swift Concurrency, nhiều code iOS dùng **Grand Central Dispatch (GCD)** với DispatchQueue.main, DispatchQueue.global hoặc queue tự tạo. GCD vẫn xuất hiện trong codebase UIKit, thư viện SDK và API callback; cần nhận diện được deadlock và UI confinement ngay cả khi dự án mới dùng async/await.

### 11.1. Cập nhật UIKit qua main queue

Ví dụ callback network chạy trên background queue:

~~~swift
func onReportLoaded(title: String) {
    DispatchQueue.main.async { [weak self] in
        self?.titleLabel.text = title
    }
}
~~~

**weak self** giảm nguy cơ closure giữ controller sau khi người dùng rời màn hình; nhưng không tự giải quyết trường hợp **cùng controller đang hiển thị R-102 còn response R-101 tới muộn**. Cần thêm reportId/request generation hoặc chuyển sang state model có owner rõ.

### 11.2. Deadlock khi gọi main.sync từ main

Phản diện:

~~~swift
// KHÔNG GỌI NẾU ĐANG Ở MAIN QUEUE:
DispatchQueue.main.sync {
    statusLabel.text = "Đã lưu"
}
~~~

Khi main queue đang thực thi một block và **đồng bộ đợi một block khác trên chính main queue**, block mới không có cơ hội chạy. Đây là dạng **self-deadlock**. Dùng **DispatchQueue.main.async** khi từ background cần enqueue UI update, hoặc dùng **@MainActor** với Swift Concurrency.

### 11.3. Khóa đảo thứ tự trong Swift

~~~swift
let reportLock = NSLock()
let queueLock = NSLock()

func updateReportThenQueue() {
    reportLock.lock()
    queueLock.lock()
    defer {
        queueLock.unlock()
        reportLock.unlock()
    }
    // Logic ngắn cần hai tài nguyên.
}

func updateQueueThenReport() {
    queueLock.lock()
    reportLock.lock()
    defer {
        reportLock.unlock()
        queueLock.unlock()
    }
    // Thứ tự đảo ngược => nguy cơ deadlock nếu chạy cùng lúc.
}
~~~

Đoạn này minh họa **nguy cơ**, không phải mã nên copy vào production. **NSLock có ownership và hợp đồng unlock trên đúng thread**, không dùng để bảo vệ một vùng công việc có **await** xuyên suspension. Cách sửa: quy ước thứ tự khóa thống nhất, giảm vùng khóa hoặc chuyển sang **actor / serial executor / database transaction** theo tính chất state.

### 11.4. DispatchQueue serial không phải storage bền vững

Một **serial DispatchQueue** có thể đảm bảo các block được xử lý tuần tự trong một process theo chính queue đó. Tuy nhiên:

- Một callback hoặc module khác có thể truy cập dữ liệu mà không đi qua queue.
- Nhiều process/thiết bị có queue riêng.
- Khi app bị kill, những block còn pending trong RAM biến mất.
- Một block trên queue có thể chặn lâu vì I/O, gây starvation cho block sau.

Serial queue hữu ích cho **state confinement trong memory**, không thay thế transactional repository/server revision.

### 11.5. Không block main để chờ DispatchGroup

Một mẫu nguy hiểm:

~~~swift
// Không gọi từ main nếu group còn phụ thuộc công việc cần main:
group.wait()
~~~

Nếu group chỉ hoàn tất sau callback được dispatch lên main, còn main đang chờ **wait()**, ứng dụng deadlock. Dùng **group.notify(queue: .main)** hoặc **async/await** với structured concurrency; đừng chặn main để “đợi ảnh tải xong” trước khi vẽ spinner.

## 12. Swift Concurrency: actor isolation, MainActor, Task và reentrancy

Swift Concurrency đưa ra **async/await, Task, actor, structured concurrency và Sendable** để thể hiện nhiều ràng buộc an toàn khi dữ liệu đi qua các executor. Tuy vậy, một actor **không tự bảo đảm thứ tự nghiệp vụ qua các điểm await**, và Task không tự trở thành công việc bền vững sau khi app bị kết thúc.

### 12.1. Actor cô lập state được sở hữu

~~~swift
struct ReportDraft: Sendable {
    let id: String
    var note: String
    var revision: Int
}

actor DraftCache {
    private var drafts: [String: ReportDraft] = [:]

    func put(_ draft: ReportDraft) {
        drafts[draft.id] = draft
    }

    func get(id: String) -> ReportDraft? {
        drafts[id]
    }

    func updateNote(id: String, note: String) -> Bool {
        guard var draft = drafts[id] else { return false }
        draft.note = note
        draft.revision += 1
        drafts[id] = draft
        return true
    }
}
~~~

Vì **DraftCache** là actor, code ngoài actor cần **await** khi gọi các method cô lập:

~~~swift
let cache = DraftCache()
await cache.put(
    ReportDraft(id: "local-R101", note: "Đã kiểm tra", revision: 1)
)

let found = await cache.get(id: "local-R101")
~~~

**Sendable** diễn tả giá trị có thể qua ranh giới concurrency theo quy tắc Swift. Một actor bảo vệ **dictionary trong memory** nhưng không làm bản nháp sống sau app restart. Với dữ liệu đã hứa lưu bền vững, cần repository/SQLite/SwiftData/Core Data/tệp và transaction phù hợp.

### 12.2. Actor reentrancy: state có thể đổi qua await

Một hiểu nhầm là “đã ở trong actor thì mọi dòng giữa hai điểm await đều giữ nguyên toàn bộ state”. Thực tế, method actor có thể **suspend tại await**, và actor có thể chạy một message khác trong lúc chờ; khi method tiếp tục, state có thể đã đổi.

~~~swift
actor ReportUploader {
    private var currentRevision: [String: Int] = [:]
    private let api: UploadAPI

    init(api: UploadAPI) {
        self.api = api
    }

    func noteSaved(id: String, revision: Int) {
        currentRevision[id] = revision
    }

    func upload(id: String, revision: Int) async throws {
        let requestId = id + "-r" + String(revision)

        try await api.send(
            reportId: id,
            revision: revision,
            requestId: requestId
        )

        // Sau await, actor có thể đã xử lý noteSaved với revision lớn hơn.
        guard currentRevision[id] == revision else {
            return // ACK này không được đánh dấu revision mới đã sync.
        }

        // Ghi ACK đúng version qua repository/transaction của ứng dụng.
    }
}
~~~

**UploadAPI là protocol/service minh họa**, chưa phải API chuẩn của Apple. Trong production, việc kiểm tra revision và ghi ACK **phải ở chung transaction/atomic update** trong repository; guard dictionary của actor chỉ tránh một số lỗi memory, không chứng minh database/server đã nhất quán. Nếu reply bị timeout, server có thể đã xử lý; requestId phải được giữ ổn định khi retry.

### 12.3. @MainActor cho UI model

~~~swift
import Foundation

struct ReportSummary: Sendable {
    let id: String
    let title: String
}

protocol ReportReading: Sendable {
    func loadSummary(id: String) async throws -> ReportSummary
}

@MainActor
final class ReportDetailModel: ObservableObject {
    @Published private(set) var title = ""
    @Published private(set) var isLoading = false

    private let repository: any ReportReading
    private var selectedId = ""

    init(repository: any ReportReading) {
        self.repository = repository
    }

    func load(id: String) async {
        selectedId = id
        isLoading = true
        defer {
            if selectedId == id { isLoading = false }
        }

        do {
            let report = try await repository.loadSummary(id: id)

            // Thời gian await có thể cho phép chọn ID mới.
            guard !Task.isCancelled, selectedId == id else {
                return
            }
            title = report.title
        } catch {
            guard !Task.isCancelled, selectedId == id else {
                return
            }
            title = "Không tải được biên bản"
        }
    }
}
~~~

**Ví dụ mô hình hóa một screen**, cần imports Combine/SwiftUI tùy project và một implementation ReportReading phù hợp, có concurrency checking theo Swift/Xcode thực tế. **@MainActor** bảo vệ state UI; điều kiện **selectedId == id** giảm nguy cơ response của R-101 ghi đè R-102. Nếu cùng ID được tải hai lần và cần phân biệt request generation, hãy dùng **request sequence/version** thay vì chỉ kiểm tra ID. Với tác vụ mạng quan trọng, không xem cancellation từ view là rollback đã gửi.

### 12.4. SwiftUI .task(id:) gắn tác vụ với View và ID

~~~swift
struct ReportDetailScreen: View {
    let reportID: String
    @ObservedObject var model: ReportDetailModel

    var body: some View {
        VStack {
            if model.isLoading {
                ProgressView()
            }
            Text(model.title)
        }
        .task(id: reportID) {
            await model.load(id: reportID)
        }
    }
}
~~~

**Snippet giả định model được tạo và quản lý đúng owner**; khi ID đổi, **.task(id:)** quản lý hủy task cũ/bắt đầu task mới theo SwiftUI. Dữ liệu repository nên được tải theo ID và cache, còn UI không giữ một **Report object cũ** chỉ để né truy vấn.

**.task không phải scheduler bền vững.** Khi View biến mất, task có thể bị hủy. Nếu người dùng đã lưu biên bản và công việc gửi phải tiếp tục khi UI đóng, ghi outbox local và dùng cơ chế iOS background thích hợp theo điều kiện nền tảng.

### 12.5. Task.detached không phải giải pháp mặc định

Trong Swift:

- **Task { ... }** có thể kế thừa context/actor theo vị trí tạo và phù hợp khi cần launch công việc có owner rõ.
- **Task.detached { ... }** không kế thừa actor context theo cách đó; dễ làm mất phạm vi hủy, task-local values và ranh giới ownership nếu lạm dụng.
- **TaskGroup/async let** thích hợp cho các tác vụ con thuộc một phép tính có thể được phối hợp.

Nếu đơn giản cần tải dữ liệu mạng, dùng **async URLSession API** và state model đúng actor; không bọc mọi lời gọi trong detached chỉ để tránh cảnh báo compiler.

### 12.6. withTaskGroup và kết quả theo thứ tự hoàn tất

~~~swift
func fetchAll(
    ids: [String],
    api: any ReportReading
) async -> [ReportSummary] {
    await withTaskGroup(of: ReportSummary?.self) { group in
        for id in ids {
            group.addTask {
                try? await api.loadSummary(id: id)
            }
        }

        var result: [ReportSummary] = []
        for await item in group {
            if let item { result.append(item) }
        }
        return result
    }
}
~~~

**Điểm quan trọng:** các item của TaskGroup có thể được nhận theo **thứ tự hoàn tất**, không nhất thiết cùng thứ tự **ids** đầu vào. Nếu UI yêu cầu đúng thứ tự danh sách, cần gắn **ID hoặc index** cho từng kết quả rồi sắp xếp/ánh xạ sau. Mẫu này còn bỏ lỗi riêng lẻ bằng try? để minh họa; sản phẩm thật phải có policy lỗi/partial result/cancellation.

### 12.7. Swift 6 strict concurrency và Sendable

Các chế độ kiểm tra concurrency mới của Swift có thể phát hiện việc đưa object không Sendable qua actor/task boundary hoặc closure nắm giữ state mutable không an toàn. Khi gặp cảnh báo:

1. Xác định **owner actor** của state.
2. Dùng **immutable Sendable value** cho dữ liệu đi qua boundary.
3. Nếu state là UI, giữ nó trong **@MainActor**.
4. Nếu chia sẻ repository mutable, cân nhắc **actor/lock/transaction** theo bất biến.
5. Tránh dùng **@unchecked Sendable** chỉ để dập cảnh báo khi chưa chứng minh synchronization.

**Sendable không làm API tự động idempotent hoặc an toàn qua process death.** Nó hỗ trợ an toàn truy cập memory, còn server/database cần giao thức riêng.

## 13. SwiftUI/UIKit: vòng đời, ảnh và dữ liệu ngoại tuyến trên iOS

### 13.1. UIKit view controller có thể biến mất trước callback

Giả sử UIImage được nén trên background và kết quả trả về:

~~~swift
func compressAndShow(image: UIImage) {
    Task { [weak self] in
        let compressed = await imageService.compress(image)
        guard let self else { return }

        await MainActor.run {
            self.previewImageView.image = compressed
        }
    }
}
~~~

Đây là **mẫu ý tưởng**; loại UIImage, thuộc tính imageService, phương thức compress và UI owner cần được thiết kế phù hợp với concurrency annotations/Sendable của SDK, đặc biệt dưới Swift 6 strict concurrency. **UIImage không phải một dữ liệu miền Sendable tùy tiện đưa qua mọi actor theo mọi phiên bản SDK**. Một thiết kế vững hơn có thể truyền **file URL/bytes bất biến đã sở hữu đúng**, decode trên executor phù hợp, rồi tạo/đặt UIImage trên MainActor.

**weak self** giúp tránh giữ controller chỉ vì closure; nhưng còn phải kiểm tra **reportId/scene** khi response tới. Người dùng có thể mở R-102 trong cùng controller trước khi ảnh R-101 nén xong.

### 13.2. SwiftUI View được tạo lại không đồng nghĩa dữ liệu cần tải lại vô điều kiện

SwiftUI cập nhật body nhiều lần. Không đặt network call hoặc write file trong body:

~~~swift
struct BadReportView: View {
    let id: String

    var body: some View {
        // SAI: render là mô tả UI, không phải nơi gửi nghiệp vụ.
        // uploadReport(id)
        Text(id)
    }
}
~~~

Dùng view model/state model, task theo ID hoặc callback user action. Những tác vụ cần tiếp tục lâu hơn View phải thuộc repository/background owner thích hợp; route chỉ giữ ID nhỏ và screen có khả năng đọc lại snapshot từ storage.

### 13.3. Core Data/SwiftData và context isolation

Các framework lưu trữ iOS có quy tắc concurrency riêng:

- Với **Core Data**, **NSManagedObjectContext** có confinement theo queue, dùng **perform/performAndWait** đúng hợp đồng. Không lấy một NSManagedObject từ background context rồi tự sửa trực tiếp ở main context.
- Với **SwiftData**, truy cập các model/context qua actor và cơ chế **ModelActor/ModelContext** đúng isolation; không coi model object mutable là một giá trị Sendable vô điều kiện giữa các task.
- Dữ liệu trao đổi giữa các context có thể dùng **object identifier/DTO Sendable** và nạp lại trong context nhận, cùng chính sách merge/conflict phù hợp.
- File ảnh có thể ở vùng tệp với URL/metadata trong database; cần cleanup/reconciliation khi một bước write fail.

Ví dụ ý tưởng Core Data:

~~~swift
backgroundContext.perform {
    // Fetch và sửa managed objects thuộc backgroundContext
    // rồi save context trong phạm vi của context này.
    // Đừng cập nhật UIKit labels trực tiếp từ block này.
}
~~~

**Không dùng main queue context để xử lý một batch ảnh/DB hàng nghìn bản ghi chỉ vì cần cập nhật SwiftUI.** Repository nên phát snapshot nhỏ/ID và đưa kết quả presentation về MainActor.

### 13.4. iOS background execution không có nghĩa task chạy vô hạn

iOS có các cơ chế phù hợp từng loại công việc, ví dụ **BGTaskScheduler, background URLSession, background processing opportunities** và giới hạn thời gian/chính sách hệ thống. Một app không được tự assume **Task.detached** hay **DispatchQueue.global** sẽ tiếp tục chạy khi app bị suspend/terminated.

Với FieldNotes:

1. Ghi **biên bản/ảnh và outbox event** bền vững trước khi hiển thị Saved locally.
2. Dùng cơ chế background được iOS hỗ trợ cho loại upload/điều kiện cụ thể.
3. Khi app được phép xử lý, đọc lại queue từ storage, không phụ thuộc controller đang còn sống.
4. Tôn trọng cancellation/expiration handler và giữ trạng thái retry hợp lệ.
5. Với background URLSession, liên kết upload task và local ID/request ID để xử lý callback sau khi app được đánh thức theo chính sách.

**Không hứa công việc chạy đúng giờ** và không giả định iOS sẽ mở giao diện xin quyền hoặc đăng nhập thay người dùng trong background. Nếu session đã hết hạn, queue cần chờ xác thực hợp lệ theo policy.

### 13.5. iPad nhiều scene: mỗi scene có state riêng

Scene A đang mở R-101, scene B mở R-102. Một biến singleton **selectedReportId** làm “màn hình đang xem” cho cả app sẽ tạo race logic khi hai scene thay đổi. Nên tách:

| State | Scope phù hợp |
| --- | --- |
| Selected report ID, scroll, dialog của scene A | Scene A/state model của A. |
| Selected report ID và editor focus của scene B | Scene B/state model của B. |
| Nội dung R-101/ảnh đã commit | Repository và persistent store dùng chung theo chính sách. |
| Sync queue và ACK revision | Repository/background service; phối hợp database/server. |
| Session/account/tenant hiện hoạt | Auth/session layer có quy tắc khi đổi user; màn hình phải phản ứng. |

Nếu hai scene cùng sửa một report, dùng revision/transaction/conflict policy, không chỉ cô lập UI state của mỗi scene.

### 13.6. Không nhầm MainActor với một transaction

MainActor giúp bảo đảm state UI được truy cập tuần tự trong các vùng thực thi không suspend, nhưng **await có thể nhường quyền**, một yêu cầu cũ có thể trả muộn, và cơ sở dữ liệu/server là các owner khác. Muốn tránh mất dữ liệu khi hai scene cùng lưu R-101, cần **optimistic concurrency** hoặc transaction server/repository, không chỉ đặt cả hai ViewModel lên MainActor.

## 14. Khi dùng Flutter, React Native và Kotlin Multiplatform

Đồng thời và luồng UI tồn tại ở mọi framework, nhưng **đơn vị thực thi** khác nhau. Không áp quy tắc “mọi ngôn ngữ đều có cùng một main thread và cùng mutex” mà thiếu hiểu biết về runtime.

### 14.1. Flutter: event loop, async/await, isolate và mounted

Flutter/Dart thường có **UI isolate** với event loop. Một lời gọi **async** cho I/O có thể suspend mà không chặn UI, nhưng một vòng lặp nén ảnh CPU-bound chạy trong UI isolate vẫn có thể làm rớt frame. Với công việc CPU nặng, cân nhắc **Isolate.run/compute** theo loại dữ liệu và phiên bản Flutter, cùng chi phí copy/transfer.

Ví dụ kiểm tra Widget còn được mount và request generation:

~~~dart
class _ReportDetailState extends State<ReportDetail> {
  int _generation = 0;
  String title = '';

  Future<void> load(String reportId) async {
    final generation = ++_generation;

    try {
      final result = await widget.repository.loadTitle(reportId);
      if (!mounted || generation != _generation) return;

      setState(() {
        title = result;
      });
    } catch (_) {
      if (!mounted || generation != _generation) return;
      setState(() {
        title = 'Không tải được dữ liệu';
      });
    }
  }

  @override
  void dispose() {
    _generation++;
    super.dispose();
  }
}
~~~

**Đây là phần State của một Widget giả định**, cần định nghĩa ReportDetail/repository và kết hợp **didUpdateWidget** hoặc navigation owner để load lại khi reportId đổi. **mounted** giúp tránh setState sau dispose, **generation** giúp tránh áp result cũ; chúng không rollback HTTP request hoặc cập nhật database đã gửi. Một background task cần tiếp tục qua process death phải dùng giải pháp nền tảng/plugin và durable storage phù hợp, không chỉ Future đang chạy.

### 14.2. React Native: JavaScript event loop và native callbacks

React Native thường xử lý phần lớn JavaScript logic theo event loop, nhưng API native có thể thực hiện việc trên thread/executor khác, kết quả đến **không theo thứ tự khởi động**. Một Promise không tự đảm bảo rằng component React còn mounted.

Ví dụ React với cleanup khi ID đổi:

~~~tsx
import React from 'react';
import {Text} from 'react-native';

type ReportPreviewProps = {
  reportId: string;
};

export function ReportPreview({reportId}: ReportPreviewProps) {
  const [title, setTitle] = React.useState('Đang tải...');

  React.useEffect(() => {
    const controller = new AbortController();
    setTitle('Đang tải...');

    async function load() {
      try {
        const response = await fetch(
          'https://fieldnotes.example/api/reports/' +
            encodeURIComponent(reportId),
          {signal: controller.signal}
        );
        if (!response.ok) throw new Error('load failed');
        const data: {title: string} = await response.json();
        if (!controller.signal.aborted) setTitle(data.title);
      } catch (error) {
        if (!controller.signal.aborted) {
          setTitle('Không tải được dữ liệu');
        }
      }
    }

    void load();
    return () => controller.abort();
  }, [reportId]);

  return <Text>{title}</Text>;
}
~~~

**fieldnotes.example là domain minh họa**; đoạn code chưa triển khai auth, network retries hay offline cache. AbortController giúp hủy/đánh dấu request cũ theo khả năng của fetch/runtime, nhưng **hủy phía client không đồng nghĩa server chưa nhận**. Với thao tác ghi cần server idempotency, còn phiên React component không được là hàng đợi sync bền vững.

### 14.3. Native modules và bridge callback

Một native plugin camera hoặc storage có thể gọi về Flutter/RN **sau khi route đã bị thay đổi**. Cần truyền **reportId/photoId/requestId** và kiểm tra đúng owner khi xử lý result. Nếu callback đến trước khi runtime JavaScript/Dart sẵn sàng, đừng chỉ lưu event trong một biến module RAM rồi tin nó sẽ được giao lại; với dữ liệu quan trọng, **commit vào repository** và phát snapshot khi UI sẵn sàng.

### 14.4. Kotlin Multiplatform: chia sẻ contract, không giả định chia sẻ lifecycle

KMP có thể chia sẻ coroutine/Flow, repository interfaces, các DTO bất biến, conflict/version logic. Nhưng:

- UI Android có **Main thread, Activity/Fragment/Compose lifecycle**.
- UI iOS có **MainActor/scene/SwiftUI/UIKit lifecycle**.
- Background scheduler, permission và file storage bị nền tảng chi phối.
- Nếu API shared code phát event từ context khác, adapter của host cần đưa kết quả về UI actor/thread theo hợp đồng.

**Không nhúng Activity, UIViewController hoặc ViewBinding vào shared repository** rồi kỳ vọng KMP tự giải quyết lifetime. Dùng ID/immutable state và adapter UI mỏng để nối các boundary.

### 14.5. Bảng quyết định công cụ concurrency

| Yêu cầu | Android native | iOS native | Đa nền tảng |
| --- | --- | --- | --- |
| Update UI | Main thread/Compose state theo lifecycle. | MainActor/UIKit main thread. | UI isolate/JS update theo runtime; host native theo nền tảng. |
| Network/DB async | Coroutine/suspend, Flow, Room. | async/await, URLSession, actor, persistence isolation. | Async/Future/Promise và thư viện data theo stack. |
| State memory chia sẻ | Mutex, actor/channel, StateFlow, atomic. | actor, MainActor, NSLock/serial queue khi cần. | State manager và native module synchronization phù hợp. |
| Data bền vững | Room/SQLite/file transaction. | Core Data/SwiftData/SQLite/file. | Shared DB/SDK với transaction, host storage. |
| Sync khi không có UI | WorkManager với durable outbox. | BGTask/background URLSession theo loại công việc. | Native-backed scheduler/plugin, không chỉ Future/Promise. |
| Chống gửi trùng server | Request ID + idempotency + revision. | Tương tự, backend là nơi có thẩm quyền. | Tương tự cho mọi client. |

## 15. Chẩn đoán lỗi thực tế: từ triệu chứng đến nguyên nhân

### 15.1. Cây quyết định

~~~mermaid
flowchart TD
    BUG["App đơ / sai dữ liệu / crash"] --> A{"Nhóm triệu chứng"}
    A -->|UI không phản hồi| F["Main thread stack, blocking I/O, lock wait"]
    A -->|Hiện dữ liệu cũ| R["Request ID, generation, lifecycle, account"]
    A -->|Lưu mất thay đổi| DB["Revision, transaction, conflict"]
    A -->|Upload trùng| W["Outbox, retry, idempotency key"]
    A -->|UI crash sau khi đóng| L["View owner, callback thread, cancellation"]
    F --> T["Thu stack/trace và cố định thứ tự thử"]
    R --> T
    DB --> T
    W --> T
    L --> T
    T --> FIX["Sửa đúng tầng, chạy test race có điều khiển"]
~~~

### 15.2. Phân biệt triệu chứng

| Triệu chứng | Các giả thuyết đầu tiên | Bằng chứng cần thu |
| --- | --- | --- |
| **Đơ khi nhấn Lưu** | runBlocking/main.sync, DB blocking hoặc lock giữ lâu trên main. | Main-thread stack, ANR trace, lock owner và thời gian thao tác. |
| **Màn hình R-102 hiện ảnh R-101** | Request cũ trả muộn, singleton currentReport, thiếu check ID. | Log reportId lúc click, lúc request, lúc render; task generation. |
| **Nhấn một lần nhưng server có hai report** | Retry với requestId mới, duplicate event, server thiếu idempotency. | Client requestId và server transaction log đã ẩn dữ liệu. |
| **Hiển thị SYNCED dù còn ảnh chưa gửi** | ACK bản cũ ghi đè revision mới, state gộp thiếu chi tiết. | Local/server revisions, outbox events, ACK revision. |
| **Fragment crash khi network trả về** | Callback truy cập binding sau onDestroyView hoặc wrong thread. | Lifecycle trace, stack exception, callback dispatcher. |
| **iOS báo cross-actor access** | Ghi @MainActor state từ context khác, non-Sendable value truyền sai. | Strict concurrency compiler diagnostics, actor owner. |
| **Lâu lâu không thấy ảnh sau restart** | Commit file/database không nguyên tử, URI tạm, process kill giữa hai bước. | File inventory/DB transaction, recover/cleanup log. |
| **Worker luôn xử lý lại một bản ghi** | Không ACK đúng event, retry lỗi không có backoff, claim lease stale. | Event state transitions, attempt counts, requestId. |
| **Sau logout A, màn hình B thấy dữ liệu A** | Async result cũ không có account generation, cache không phân vùng. | Session/tenant IDs giả lập, request/response trace. |

### 15.3. Log theo correlation ID và revision

Một trace giả đã làm sạch:

~~~text
10:00:00.001 reportId=R-101 revision=4 event=save_requested
10:00:00.010 reportId=R-101 revision=4 event=local_commit_ok
10:00:00.030 eventId=E-r4 requestId=upload-r101-v4 event=queued
10:00:02.001 eventId=E-r4 attempt=1 event=upload_started
10:00:02.120 reportId=R-101 revision=5 event=local_commit_ok
10:00:02.200 eventId=E-r4 ackRevision=4 event=server_ack
10:00:02.205 reportId=R-101 currentRevision=5 event=ack_skipped_stale
10:00:02.210 eventId=E-r5 requestId=upload-r101-v5 event=queued
~~~

Trace thể hiện đúng hành vi: ACK revision 4 **không** làm revision 5 thành SYNCED. Trong app thật, cần kiểm tra requestId và phiên bản theo hợp đồng server; log giả không chứng minh backend đã chạy.

**Không ghi ảnh, tọa độ thực, nội dung biên bản khách hàng, token, credential, URL ký hoặc payload nhạy cảm vào Logcat/os_log/analytics**. Dùng tài khoản thử, ID giả, correlation IDs và policy privacy.

### 15.4. Công cụ Android

- **Logcat** cho lifecycle/event/thread tags (đã loại dữ liệu nhạy cảm).
- **Android Studio Profiler/CPU traces** để thấy main thread đang bận gì.
- **ANR traces/StrictMode** phát hiện blocking disk/network và lỗi main-thread access trong các đường phù hợp.
- **Coroutine Debugger/coroutine dumps** để xem job/coroutine hierarchy khi IDE/runtime hỗ trợ.
- **Room Database Inspector** quan sát row, revision, sync queue và transaction theo khả năng tooling.
- **LeakCanary/Memory Profiler** khi một coroutine/adapter giữ Activity hoặc Fragment View cũ.
- **WorkManager diagnostics** và request/server logs để tách duplicate scheduling khỏi server replay.

**StrictMode không phát hiện mọi race hoặc deadlock**. Một test không báo StrictMode violation vẫn có thể có lost update hoặc stale response hợp lệ về mặt thread.

### 15.5. Công cụ iOS

- **Xcode Thread Sanitizer (TSan)** giúp tìm một số data races giữa threads trong các cấu hình hỗ trợ; không phát hiện mọi race logic.
- **Main Thread Checker** tìm những lỗi UIKit/AppKit thường gặp khi gọi từ thread không phù hợp.
- **Instruments Time Profiler/Hangs** quan sát main-thread stalls.
- **Xcode Debug navigator/thread stacks** để điều tra lock wait/DispatchQueue.sync.
- **Swift strict concurrency diagnostics** phát hiện vấn đề actor isolation/Sendable tại compile time.
- **Core Data concurrency debugging** khi dùng managed object contexts; kiểm tra API/launch configuration phù hợp.
- **Server/test backend logs** để phân biệt retry và commit thực.

**Một chương trình không có TSan warning chưa hẳn không có race condition**: TSan tập trung vào memory data races, còn response trả sai thứ tự, permission result tới muộn và server ACK sai revision thường là **logical races** cần kiểm thử tình huống.

### 15.6. Chẩn đoán deadlock

Khi ứng dụng đơ:

1. Ghi chính xác **điều kiện và thời điểm**: onClick, navigation, worker, callback nào.
2. Xem **main stack** đang chạy CPU, blocking I/O hay WAITING.
3. Nếu WAITING, xác định tài nguyên/lock/queue và **ai đang giữ**.
4. Kiểm tra chuỗi dependency **A chờ B chờ C chờ A**, bao gồm việc callback phải chạy trên main đang bị block.
5. Tách lỗi **starvation/backoff dài** ra khỏi vòng chờ bất khả tiến triển.
6. Sửa order/owner, thêm timeout/monitoring thích hợp nhưng **không xem timeout là thay thế cho sửa cycle**.
7. Thử lại với interleaving có điều khiển; lưu stack trước/sau để đối chiếu.

### 15.7. Tái hiện lỗi khó bằng kiểm soát thứ tự

Nếu một race chỉ xảy ra 1/1.000 lần, thêm Thread.sleep ngẫu nhiên thường không ổn định. Thay bằng một fake repository/test server với **barriers/CompletableDeferred/semaphore** có thể chủ động:

~~~text
1. Bắt đầu request A; giữ response lại.
2. Bắt đầu request B; cho response B về trước.
3. Xác minh UI hiển thị B.
4. Thả response A.
5. Xác minh UI vẫn là B, không bị ghi đè.
~~~

Đây là kiểm thử về **ordering correctness**. Với tác vụ ghi, lặp lại cùng nguyên tắc nhưng kiểm tra **revision và database/server state**, không chỉ screenshot UI.

## 16. Kiểm thử concurrency: chủ động tạo interleaving, không đợi may mắn

Một thiết kế concurrent cần chứng minh **bất biến nghiệp vụ** dưới nhiều thứ tự thực thi, không chỉ chứng minh các hàm chạy được khi mọi request hoàn tất theo thứ tự lý tưởng.

### 16.1. Những bất biến cần viết trước test

Với FieldNotes:

| Bất biến | Diễn giải |
| --- | --- |
| **I1 — Không mất dữ liệu đã commit** | Khi repository xác nhận đã lưu local, biên bản và ảnh thuộc hợp đồng còn đọc lại được sau process restart, trừ khi có thao tác xóa hợp lệ. |
| **I2 — Revision hiện tại không bị ACK cũ ghi đè** | Server ACK revision 4 không được biến revision 5 thành SYNCED. |
| **I3 — Không tạo hai hiệu ứng upload cùng ý định** | Retry với cùng requestId không tạo bản ghi/attachment trùng tại server có idempotency. |
| **I4 — UI đúng bản ghi và tài khoản** | Response R-101/A không được hiển thị trong screen R-102/B. |
| **I5 — Main UI không bị block lâu** | Click, scroll và lifecycle callbacks vẫn đáp ứng trong đường tác vụ đã thiết kế. |
| **I6 — Không dùng View đã bị hủy** | Callback sau onDestroyView/dispose không chạm binding/controller cũ. |
| **I7 — Không deadlock** | Trình tự khóa/callback không có chu trình chờ bất khả tiến triển trong các đường thực thi được hỗ trợ. |
| **I8 — Worker có khả năng tiếp tục sau gián đoạn** | Queue không phụ thuộc một coroutine trong RAM; fail/retry được nhận diện qua trạng thái bền vững. |

### 16.2. Unit test coroutine với scheduler có điều khiển

Kotlin **kotlinx-coroutines-test** cung cấp **runTest, StandardTestDispatcher, TestScope** và các công cụ điều khiển virtual time ở phạm vi phù hợp. Ví dụ chứng minh một phép tăng trong memory được bảo vệ:

~~~kotlin
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class PendingCounterTest {
    @Test
    fun concurrentIncrementsAreNotLost() = runTest {
        val counter = InMemoryPendingCounter()

        (1..100).map {
            async { counter.increment() }
        }.awaitAll()

        assertEquals(100, counter.current())
    }
}
~~~

**Điều kiện:** InMemoryPendingCounter ở mục 5 và dependency coroutines-test/JUnit phù hợp. Vì đây là test của **Mutex memory**, PASS **không chứng minh** multi-process DB/server update hoặc mọi interleaving có thể xảy ra ở production. Khi muốn kiểm tra race thực sự, cần bổ sung fake delays/barrier hoặc stress test đa dispatcher cùng bất biến sau mỗi lượt.

### 16.3. Kiểm thử thứ tự response bằng CompletableDeferred

Một fake service điều khiển lúc nào từng lời gọi trả về:

~~~kotlin
class FakeReportService {
    val reportA = CompletableDeferred<String>()
    val reportB = CompletableDeferred<String>()

    suspend fun title(id: String): String =
        when (id) {
            "R-101" -> reportA.await()
            "R-102" -> reportB.await()
            else -> error("Unknown test ID")
        }
}
~~~

Trong test của ViewModel/controller:

~~~text
1. Gọi select("R-101") và giữ reportA chưa hoàn tất.
2. Gọi select("R-102") và giữ reportB chưa hoàn tất.
3. Complete reportB với "Biên bản R-102".
4. Để scheduler xử lý; assert UI state có reportId=R-102.
5. Complete reportA với "Biên bản R-101".
6. Để scheduler xử lý; assert UI state vẫn có reportId=R-102.
~~~

**Không dùng Thread.sleep(...) để hy vọng request A chậm hơn.** Khi có barrier/deferred, test quyết định chính xác thứ tự và có thể tái chạy. Nếu chức năng hiện tại không hỗ trợ cancellation, yêu cầu là **bỏ qua response cũ**, không nhất thiết hủy request vật lý đã gửi.

### 16.4. Test deadlock: kiểm soát và giới hạn thời gian

Với hai code path có thể lấy nhiều lock, test nên:

1. Tạo hai tác vụ bắt đầu qua một barrier.
2. Chủ động cho A lấy lockReport rồi B lấy lockQueue nếu đang điều tra lỗi cũ.
3. Chụp stack nếu không tiến triển, nhưng đặt **timeout ở test harness** để test không treo cả CI.
4. Sau khi sửa thứ tự khóa, chạy lại nhiều lượt và assert các tác vụ hoàn tất và bất biến đúng.

**Không ép một bài test thực tế cố gây deadlock vô thời hạn** mà không có timeout/cleanup; có thể làm treo máy chạy CI hoặc giữ file/database lock cho test sau. Với main-thread deadlock, test harness nên quan sát qua instrumentation/watchdog hoặc kiểm tra tĩnh đoạn code, không block main thread của chính test runner vô hạn.

### 16.5. Test optimistic concurrency trong database

Giả sử R-101 revision 4:

~~~text
Transaction A: updateTitleIfCurrent(R-101, expected=4) -> 1 row.
Transaction B: updateTitleIfCurrent(R-101, expected=4) -> 0 rows.
Final revision = 5.
~~~

Điều kiện PASS: chỉ **một writer** commit dựa trên revision 4, writer còn lại nhận **conflict** và có đường retry/resolve theo nghiệp vụ. **Không** yêu cầu cả hai update đều thành công bằng cách âm thầm ghi đè nhau.

Với Room, dùng database test tạo schema đúng, chạy hai coroutine/transaction theo interleaving có thể kiểm soát; đảm bảo test kiểm tra **DB cuối cùng**, không chỉ giá trị UI. Với iOS Core Data/SwiftData, áp dụng thử nghiệm tương đương bằng context và merge/conflict policy thực tế.

### 16.6. Test server timeout và retry

Một fake server nên có khả năng:

1. Nhận **requestId = upload-r101-v5**.
2. **Commit** revision 5 và lưu bản ghi.
3. Cố tình **không trả response** cho lần gọi đầu.
4. Client timeout và retry **cùng requestId**.
5. Server trả ACK của thao tác đã xử lý và **không tạo bản ghi thứ hai**.

Nếu chỉ fake timeout **trước khi server nhận request**, test chưa chứng minh idempotency ở trường hợp khó nhất. Kiểm tra **server-side unique effect count**, không chỉ “UI hiển thị SYNCED”.

### 16.7. Test mất mạng và process death

Một kiểm thử end-to-end nên phân biệt:

- **Activity recreation:** UI tạo lại khi xoay/đổi cấu hình; ViewModel có thể tiếp tục sống theo owner.
- **Fragment view recreation:** binding cũ bị hủy; collector mới render snapshot từ repository.
- **Process death:** RAM và ViewModel mất; trạng thái đã commit vẫn phải đọc được từ storage.
- **Force stop:** khác OS process death về scheduling/khởi chạy; không dùng làm phép thử tương đương mặc định.
- **Device offline:** network không có; queue vẫn còn bền vững và UI không báo server đã nhận.

Trong test report phải ghi chính xác đã thử loại nào, dùng emulator hay thiết bị thật, có kiểm chứng PID/restart hay chỉ gọi recreate().

### 16.8. Ma trận kiểm thử cho Android/iOS

| Mã | Điều kiện/kịch bản | Tiêu chí đạt |
| --- | --- | --- |
| **C01** | Hai coroutine cùng tăng counter 100 lần. | Counter memory đúng theo invariant khi dùng Mutex/atomic. |
| **C02** | Search R-101 trả sau R-102. | UI vẫn hiển thị R-102; không nhận stale response. |
| **C03** | Double-click nút Lưu. | Không có hai local commits/sends trái business rule; state UX phù hợp. |
| **C04** | Fragment bị onDestroyView trước callback. | Không crash vì binding cũ, không leak Activity. |
| **C05** | Android UI update từ callback background. | Update được điều phối về main/Flow lifecycle-aware. |
| **C06** | Android runBlocking hoặc legacy blocking I/O từng gây đứng. | Sau sửa main không bị chặn, scroll/click vẫn đáp ứng. |
| **C07** | Hai khóa được lấy theo thứ tự đối nghịch. | Thiết kế mới không có vòng chờ; test có timeout. |
| **C08** | Hai writers cùng expectedRevision 4. | Một update thành công, một conflict; không lost update. |
| **C09** | Lưu DB + hai ảnh, giả lập lỗi ghi ảnh thứ hai. | Không báo Saved locally sai; có cleanup/recovery nhất quán. |
| **C10** | Upload revision 4, user sửa thành revision 5 trước ACK. | ACK 4 không chuyển revision 5 sang SYNCED. |
| **C11** | Server commit nhưng response bị mất, Worker retry. | RequestId giữ nguyên, server chỉ một hiệu ứng. |
| **C12** | WorkManager bị stop/retry hoặc app restart. | Outbox còn; queue tiếp tục theo scheduler, không phụ thuộc ViewModel. |
| **C13** | Token hết hạn giữa upload. | Không gửi dưới user sai; giữ queue/reauth theo policy. |
| **C14** | User A logout, B login trước callback của A. | UI/data của B không thấy nội dung A trái quyền. |
| **C15** | SwiftUI .task(id:) tải R-101 rồi R-102. | Response R-101 không ghi đè state R-102. |
| **C16** | UIKit callback chạy background thread. | Chỉ cập nhật UIKit trên main/MainActor. |
| **C17** | GCD main.sync từ main (đo bằng test/harness an toàn). | Đường production không dùng pattern self-deadlock. |
| **C18** | Swift actor method await, revision đổi giữa chừng. | ACK cũ không ghi trạng thái revision mới. |
| **C19** | Flutter widget dispose trước Future completion. | Không setState after dispose, không áp dữ liệu cũ. |
| **C20** | React Native reportId đổi khi fetch cũ chưa xong. | Abort/generation phù hợp, UI không hiển thị ID sai. |
| **C21** | iPad hai scene cùng sửa một report. | Scene state tách biệt, repository/version xử lý conflict. |
| **C22** | Sync hàng đợi 100 ảnh lớn. | Concurrency bounded, không OOM hoặc làm UI đứng quá mức. |
| **C23** | Camera permission/result đến sau navigation. | Ảnh được commit vào đúng localId hoặc cleanup hợp lệ. |
| **C24** | Android/iOS font/rotation thay đổi khi request pending. | Không phát sinh upload trùng do UI render/recreation. |

**Không coi test trả PASS khi chỉ chạy giả lập state.** C01–C03 có thể có unit tests; C08/C09 cần DB/file integration; C11 cần server/mô phỏng server có idempotency; C12/C13 và C21 cần môi trường nền tảng phù hợp. Với C17, có thể dùng phân tích tĩnh và kiểm thử trước/sau thay vì cố deadlock một main thread thật.

### 16.9. Đo hiệu năng gắn với tính đúng

Một chức năng có thể **đúng dữ liệu nhưng chậm đến mức không dùng được**. Cần xem:

- **Main-thread responsiveness:** input latency, frame jank và thời gian chặn thread.
- **Queue latency:** thời gian từ commit local tới worker được phép bắt đầu; phân biệt scheduler delay với server latency.
- **Retry rate và duplicate rate:** số attempt, số requestId duy nhất, hiệu ứng server thực.
- **CPU, RAM, pin và nhiệt:** nhất là khi xử lý ảnh song song.
- **Memory retention:** số Activity/Fragment/UI models cũ được giữ sau đóng màn hình.
- **Conflict rate:** bao nhiêu update bị từ chối vì revision, người dùng có đường xử lý không.

Không tối ưu bằng cách bỏ lock/transaction trước khi hiểu invariant. Một hệ thống nhanh nhưng **làm mất nội dung biên bản** không đạt yêu cầu.

### 16.10. Báo cáo test có thể tái hiện

~~~text
Test ID: C10
Platform: Android/iOS, OS và phiên bản app
Account/tenant: tài khoản thử đã ẩn thông tin
Report: R-101, localId và revision giả
Interleaving:
  1. Start upload revision=4
  2. Commit revision=5
  3. Complete ACK revision=4
Expected: currentRevision=5, syncState=QUEUED
Actual: ...
Evidence: repository DB snapshot, requestId trace, server ack
Status: PASS / FAIL / NOT RUN
~~~

Khi bug được sửa, lưu test vào regression suite phù hợp và ghi rõ mức độ chứng minh. **Không tuyên bố test process death đã hoàn tất nếu mới kiểm tra Activity recreation**, hoặc nói server exactly-once nếu fake chỉ đếm số callback phía UI.

## 17. Bài thực hành tích hợp: FieldNotes không mất dữ liệu và không gửi trùng

### 17.1. Đề bài và dữ liệu giả định

Đội phát triển ứng dụng **FieldNotes** có màn hình chỉnh sửa biên bản trên Android (Compose hoặc XML/Fragment) và iOS (SwiftUI hoặc UIKit). Một kỹ thuật viên thuộc **tài khoản A** đã tải R-101 về máy, lưu nháp và hai ảnh trong lúc offline.

| Thuộc tính | Giá trị giả định |
| --- | --- |
| **Biên bản** | R-101, localId = local-R101. |
| **Phiên bản local ban đầu** | revision = 4, trạng thái QUEUED. |
| **Ảnh** | P-01 và P-02, mỗi ảnh có metadata/URI bền vững. |
| **Yêu cầu upload revision 4** | requestId = upload-r101-v4. |
| **Sau khi sửa ghi chú** | revision = 5, trạng thái QUEUED. |
| **Yêu cầu upload revision 5** | requestId = upload-r101-v5. |
| **Tài khoản thứ hai** | B, không có quyền đọc R-101. |
| **Server thử nghiệm** | Có cơ chế idempotency theo requestId và kiểm tra quyền theo tài khoản. |

Các giá trị trên chỉ phục vụ bài tập, không phải backend đã chạy. Người học có thể triển khai **fake repository/fake server** để chứng minh thứ tự sự kiện, rồi ghi rõ những kết luận nào còn cần kiểm chứng trên thiết bị/backend thật.

**Chuỗi sự kiện chính:**

~~~text
T0  A mở R-101, màn hình hiển thị revision 4, QUEUED.
T1  Worker lấy revision 4 và gửi requestId upload-r101-v4.
T2  A sửa ghi chú, repository commit revision 5 và queue v5.
T3  Network chập chờn, response của upload v4 đến muộn.
T4  Activity bị recreate; user quay lại biên bản.
T5  Worker tiếp tục gửi revision 5.
T6  Server đã commit v5 nhưng response bị mất; Worker retry.
T7  A đăng xuất, B đăng nhập trong khi một callback của A đang chờ.
~~~

**Mục tiêu:** dù thứ tự hoàn tất bất kỳ, UI phải không báo **revision 5 đã synced khi mới nhận ACK revision 4**, không làm mất dữ liệu đã commit, không tạo hai hiệu ứng server cho upload v5, và không rò rỉ R-101 sang tài khoản B.

### 17.2. Nhiệm vụ A — Vẽ kiến trúc và chủ sở hữu

Vẽ sơ đồ gồm:

1. **Màn hình ReportEditor**: form state, event Save, status rendering.
2. **ViewModel/Screen Model**: điều phối ý định và phát UI state.
3. **Repository**: lưu local report và ảnh, quản lý revision/conflict.
4. **Database/file storage**: bản ghi R-101, ảnh P-01/P-02, outbox queue.
5. **Background scheduler/worker**: phát requestId/version, retry theo điều kiện.
6. **Auth/session layer**: xác nhận account/tenant khi đọc/gửi.
7. **Server**: object-level authorization, optimistic concurrency, idempotency.

Với mỗi mũi tên, ghi **loại dữ liệu, coroutine/task owner, khả năng cancellation, điểm commit** và có thể còn hoạt động sau màn hình đóng hay không. Đặc biệt tách **UiState** khỏi **persistence/sync state**.

### 17.3. Nhiệm vụ B — Tìm tất cả race và deadlock tiềm ẩn

Liệt kê ít nhất **sáu nguy cơ** trong chuỗi T0–T7. Gợi ý:

- T1 gửi revision 4 trong khi T2 tạo revision 5.
- T3 ACK cũ ghi nhầm SYNCED cho revision hiện tại.
- T4 observer/collector bị đăng ký trùng sau recreation.
- T5 và T6 cùng một ý định có thể thành hai upload nếu requestId đổi.
- T7 callback/session của A cập nhật UI/cache của B.
- Hai hành động ghi Note và thêm ảnh cùng đọc revision 4 rồi ghi đè.
- Main thread chặn bởi nén ảnh/database hoặc worker chờ UI.
- Hai khóa report/queue bị lấy theo thứ tự đảo nhau.

Với mỗi nguy cơ, chỉ rõ nó thuộc **race logic, data race, deadlock, lifecycle violation, blocking UI hoặc conflict phân tán**, và phân biệt công cụ khắc phục tương ứng.

### 17.4. Nhiệm vụ C — Bảo vệ cập nhật local

Thiết kế các phương thức:

~~~text
saveDraft(localId, expectedRevision, changes, photoIds)
  -> commit report + metadata + outbox trong một transaction phù hợp
  -> trả revision mới hoặc Conflict

markSynced(localId, ackRevision, requestId)
  -> chỉ ACK nếu event và revision hợp lệ
  -> không ghi đè một revision mới
~~~

Hãy giải thích:

1. **expectedRevision** cần được kiểm tra ở đâu?
2. Tại sao một Mutex trong ViewModel chưa đủ khi Worker hoặc scene khác sửa cùng database?
3. Nếu DB commit nhưng copy ảnh thứ hai thất bại, có thể thông báo **Đã lưu** chưa?
4. Khi conflict xảy ra, có thể tự động merge note với danh sách ảnh không, hay phải hỏi người dùng? Dựa trên business rule nào?
5. Có cần **unique index** cho localId, eventId/requestId, serverId không?

Một lời giải hợp lệ có thể dùng **Room transaction + SQL conditional UPDATE** cho Android hoặc repository/core persistence của iOS với atomic update và conflict handling. Không cần gọi mọi operation là ACID nếu thực tế file và DB chưa được phối hợp.

### 17.5. Nhiệm vụ D — Làm UI an toàn theo lifecycle

**Android:**

- Activity/Fragment/ViewModel chọn đúng owner; với Fragment, collector dùng **viewLifecycleOwner.repeatOnLifecycle**.
- Compose render **StateFlow** bằng lifecycle-aware collection, không gọi upload trong body.
- Worker **không giữ binding/Activity**.
- Khi người dùng đổi từ R-101 sang R-102, response của R-101 không được ghi vào màn hình R-102.
- Khi xoay màn hình, pending state được đọc lại từ repository; không nhân đôi collector.

**iOS:**

- SwiftUI hoặc UIKit hiển thị state qua **@MainActor** model/đường dispatch main phù hợp.
- Task tải R-101 được hủy/bỏ qua khi ID đổi; **await không tự bảo đảm state actor chưa đổi**.
- Scene A/B giữ selection riêng, repository kiểm soát các bản cập nhật cùng thực thể.
- Nén ảnh được đưa ra khỏi UI actor/executor phù hợp, sau đó chỉ render kết quả nếu owner còn hợp lệ.

Chọn **một nền tảng để triển khai chi tiết** và đối chiếu các bước của nền tảng còn lại; không cần viết hai ứng dụng hoàn chỉnh nếu tài nguyên bài tập không cho phép.

### 17.6. Nhiệm vụ E — Worker có retry nhưng hiệu ứng không trùng

Thiết kế outbox event:

~~~text
eventId: E-r101-v5
localId: local-R101
revision: 5
requestId: upload-r101-v5
status: QUEUED | IN_FLIGHT | ACKED | RETRY_WAIT | AUTH_REQUIRED
attemptCount: ...
nextAttemptAt: ...
~~~

Hãy mô tả:

1. Worker claim event thế nào khi có hai lần scheduling.
2. Vì sao **WorkManager unique work** không thay thế **idempotency key ở server**.
3. Khi response bị mất sau server commit, requestId có đổi không?
4. ACK revision 4 có được xóa event revision 5 không?
5. Khi token hết hạn, worker xử lý thế nào mà không mở UI credential prompt từ background?
6. Nếu user B đang đăng nhập, outbox của A có được gửi dưới session B không?

**Tiêu chí đạt:** queue còn sau restart; server chỉ một hiệu ứng cho một requestId; các trạng thái **Saved locally, Queued, Synced, Failed/AuthRequired** không bị trộn.

### 17.7. Nhiệm vụ F — Kiểm thử có điều khiển

Viết ít nhất **tám ca test** từ C01–C24, bắt buộc có:

- Một **lost update** của hai writer và sửa bằng CAS/transaction.
- Một **stale response** trả về sau khi người dùng đã chuyển ID.
- Một **deadlock pattern** được nhận diện và loại bỏ, test có timeout.
- Một **UI thread** test đảm bảo không cập nhật View/UILabel từ background.
- Một **Fragment/View lifecycle hoặc SwiftUI task cancellation** test.
- Một **ACK revision 4 đến sau revision 5** test.
- Một **server đã commit nhưng response mất** test.
- Một **đổi tài khoản A → B với callback A đến muộn** test.

Mỗi test phải có dữ kiện **ID, revision, requestId, thứ tự sự kiện, kết quả DB/server và trạng thái UI**. Đừng chỉ assert không có exception.

| Cột trong báo cáo | Ý nghĩa |
| --- | --- |
| Test ID | Mã như C10, liên kết invariant liên quan. |
| Môi trường | OS/build, giả lập hay thiết bị, DB/server fake hay thật. |
| Điều kiện đầu | R-101 revision 4, ảnh, queue, account, mạng. |
| Thứ tự ép chạy | T0/T1/T2… hoặc barrier/deferred cần thiết. |
| Expected | UI state + DB revision + server effect count. |
| Actual | Kết quả đo được, không suy diễn từ màn hình. |
| Evidence | Assertions, transaction snapshot, trace IDs, logs đã ẩn dữ liệu. |
| Status | PASS / FAIL / NOT RUN và nguyên nhân nếu chưa chạy. |

### 17.8. Gợi ý tự đối chiếu

Một thiết kế có cơ sở thường:

- Dùng **immutable UI state** và owner rõ, tránh sửa thẳng một singleton Report từ mọi callback.
- Chỉ định **main thread/MainActor** cho rendering, background dispatcher/executor cho công việc nặng.
- Dùng **structured concurrency/cancellation** cho tác vụ thuộc màn hình, không gắn background sync vào một screen.
- Có **transaction/CAS** cho nội dung/version và cơ chế cleanup/reconcile cho ảnh.
- Dùng **outbox + scheduler + idempotency** cho đồng bộ qua restart.
- Không cho **ACK cũ đánh dấu revision mới**, không cho response A ghi đè màn hình B.
- Có chính sách **conflict, retry/backoff, session expiry** và account isolation.
- Có **test interleaving chủ động** bằng barrier/deferred và backend commit-then-timeout.
- Không coi việc giảm số crash là đủ nếu dữ liệu còn bị mất hoặc UI báo sai.

### 17.9. Câu hỏi mở để thảo luận

1. Nếu worker bị dừng giữa lúc upload ảnh P-02, phần nào đã commit và phần nào cần retry?
2. Nếu API server không hỗ trợ idempotency, client có thể **đảm bảo exactly-once effect** không? Cần đổi hợp đồng backend như thế nào?
3. Khi mở R-101 trên hai thiết bị offline và cả hai cùng sửa note, chọn **last-write-wins** có thể làm mất dữ liệu ra sao?
4. Vì sao một actor có thể tránh memory data race nhưng vẫn cần **kiểm tra revision sau await**?
5. Nên hủy request tải ảnh khi người dùng rời màn hình hay cho hoàn tất để dùng cache? Trả lời phụ thuộc điều kiện và ownership nào?
6. Vì sao một timeout không thể được hiểu là server đã rollback mọi thay đổi?

Không có một mutex hoặc dispatcher duy nhất giải quyết hết các câu hỏi trên. Hãy bắt đầu từ **bất biến dữ liệu và ranh giới trách nhiệm**.

## 18. Hiểu lầm phổ biến và checklist triển khai

### 18.1. Những hiểu lầm cần sửa

| Nhận định chưa đúng | Thực tế cần nhớ |
| --- | --- |
| **“Đã dùng coroutine nên không thể race.”** | Suspend cho phép xen kẽ; state shared vẫn cần synchronization. |
| **“StateFlow thread-safe nên kết quả cũ không thể ghi đè mới.”** | Data-race safety khác ordering logic; cần ID/generation. |
| **“MainActor bảo vệ mọi thao tác sau await.”** | Actor có reentrancy khi suspend; state có thể đã đổi. |
| **“Đã gọi DispatchQueue.main.async thì không thể cập nhật sai.”** | Vẫn có thể cập nhật view đã đóng hoặc dữ liệu sai account/report. |
| **“Mutex bảo đảm dữ liệu không mất sau restart.”** | Mutex memory không bảo vệ DB/server hoặc mất process. |
| **“Room transaction bao gồm cả file ảnh.”** | DB transaction thường không bao phủ file system; cần workflow/recovery. |
| **“Timeout nghĩa là server chưa lưu.”** | Server có thể đã commit; phải retry bằng cùng requestId/idempotency. |
| **“Worker chạy đúng một lần.”** | Scheduler có thể retry/stop; thiết kế effect idempotent. |
| **“Disable Button là chống ghi trùng tuyệt đối.”** | Double click chỉ là một nguồn; còn retry, multiwindow và nhiều thiết bị. |
| **“@MainActor làm xử lý ảnh nhanh hơn.”** | MainActor bảo vệ state UI, không nên chạy CPU-bound work lớn trên main. |
| **“Hủy Future/Task đồng nghĩa network request đã rollback.”** | Cancellation thường là best-effort, side effect từ xa vẫn có thể xảy ra. |
| **“TSan không báo lỗi nên không có race.”** | Logical race như stale response/revision mismatch cần test riêng. |

### 18.2. Checklist về concurrency và giao diện

- [ ] Từng tác vụ có **owner/scope**, điểm hủy và xử lý lỗi rõ.
- [ ] **Android Views** được cập nhật trên main thread, Fragment dùng viewLifecycleOwner khi render.
- [ ] **SwiftUI/UIKit** state được cập nhật theo MainActor/main-thread API phù hợp.
- [ ] Tác vụ CPU/IO nặng không chạy trực tiếp trên UI thread/actor.
- [ ] Không dùng runBlocking, main.sync hoặc group.wait trên main trong những đường có thể block.
- [ ] Không có khóa đảo thứ tự; vùng lock ngắn và không chờ network/callback không kiểm soát khi giữ lock.
- [ ] Không giữ binding/Activity/UIViewController cũ trong repository, worker hoặc singleton.
- [ ] UI render state có thể chạy lại mà không gửi upload/navigation không chủ đích.
- [ ] Async callback có **reportId, generation, account/session context** để bỏ stale response.
- [ ] CancellationException được xử lý/lan truyền đúng; không nuốt hủy rồi ghi tiếp.
- [ ] Số tác vụ ảnh/network đồng thời được giới hạn, tránh OOM/battery drain.

### 18.3. Checklist về dữ liệu và đồng bộ

- [ ] Có **single source of truth** tại repository cho dữ liệu nghiệp vụ.
- [ ] Đọc–sửa–ghi cần **transaction/optimistic locking** khi có nhiều writer.
- [ ] **Revision/ETag** được kiểm tra khi ghi và khi nhận server ACK.
- [ ] Các file ảnh được ghi/quản lý bền vững, có cleanup/recovery cho trạng thái giữa DB và filesystem.
- [ ] **Saved locally** chỉ được phát sau khi hợp đồng commit đủ điều kiện; **SYNCED** chỉ sau xác nhận hợp lệ.
- [ ] Outbox/queue tồn tại sau restart, không lưu độc quyền trong ViewModel/Channel memory.
- [ ] Worker có retry/backoff, unique work theo policy và requestId/idempotency ổn định.
- [ ] Một ACK cũ không được đánh dấu phiên bản mới đã gửi.
- [ ] Server xử lý quyền theo account/tenant/entity và idempotency tại nơi phát sinh side effect.
- [ ] Logout/đổi tài khoản không cho callback cũ ghi dữ liệu sai người.
- [ ] Quyền camera, kết quả ảnh và các task nền không phụ thuộc view đã bị hủy.

### 18.4. Checklist kiểm thử và quan sát

- [ ] Có test deterministic cho **response cũ về sau**, không chỉ ngủ ngẫu nhiên.
- [ ] Có test tranh chấp **revision/CAS** và kết quả database cuối cùng.
- [ ] Có test **server commit rồi timeout** để chứng minh idempotency.
- [ ] Có test **Activity/Fragment recreation, process death** và phân biệt chúng.
- [ ] Có test Android main-thread responsiveness và iOS MainActor/UIKit correctness.
- [ ] Có test deadlock/lock order với timeout và cleanup an toàn.
- [ ] Có test ảnh dung lượng lớn để đo concurrency, RAM và tác động UI.
- [ ] Có test **hai scene/cửa sổ** và đổi account trong lúc request còn pending.
- [ ] Có log correlation ID, revision, eventId, attempt mà **không chứa dữ liệu nhạy cảm**.
- [ ] Kết quả PASS chỉ ghi khi đã thực thi và có evidence; môi trường chưa chạy ghi NOT RUN.

## 19. Tài liệu tham khảo và hướng học tiếp

API và compiler liên quan concurrency thay đổi theo phiên bản AndroidX, Kotlin coroutines, Swift/Xcode, iOS SDK và thư viện nền. Khi đưa code vào sản phẩm thật, **kiểm tra phiên bản dự án, API contract, cancellation semantics và test trên môi trường được hỗ trợ**, không chỉ sao chép ví dụ dạy học.

### 19.1. Android và Kotlin

- [Android Developers – Kotlin coroutines on Android](https://developer.android.com/kotlin/coroutines) — coroutine scopes, lifecycle, luồng UI và công việc bất đồng bộ.
- [Android Developers – Best practices for coroutines](https://developer.android.com/kotlin/coroutines/coroutines-best-practices) — main-safety, scope owner, suspend API và testing.
- [Android Developers – Coroutines with lifecycle-aware components](https://developer.android.com/topic/libraries/architecture/coroutines) — viewModelScope, lifecycleScope và repeatOnLifecycle.
- [Android Developers – StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow) — trạng thái reactive và quan sát theo lifecycle.
- [Android Developers – UI layer](https://developer.android.com/topic/architecture/ui-layer) — unidirectional data flow và quyền sở hữu trạng thái.
- [Android Developers – Room transactions](https://developer.android.com/training/data-storage/room/transactions) — transaction qua DAO/repository.
- [Android Developers – Accessing data using Room DAOs](https://developer.android.com/training/data-storage/room/accessing-data) — query, update, dữ liệu bền vững và Flow.
- [Android Developers – WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager) — công việc có thể hoãn, constraints, retry và persistent work.
- [Android Developers – App not responding errors](https://developer.android.com/topic/performance/vitals/anr) — nguyên nhân main-thread block và điều tra ANR.
- [Kotlin – Coroutine cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html) — cancellation, finally, timeout và propagation.
- [Kotlinx Coroutines API – Mutex](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.sync/-mutex/) — withLock và cơ chế đồng bộ coroutine.
- [Kotlinx Coroutines API – Coroutines Test](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/) — runTest/TestDispatcher, virtual time và kiểm thử thứ tự.

### 19.2. Swift, iOS và Apple frameworks

- [The Swift Programming Language – Concurrency](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/concurrency/) — async/await, task groups, actors và isolation.
- [Apple Developer – MainActor](https://developer.apple.com/documentation/swift/mainactor) — actor điều phối hoạt động main.
- [Apple Developer – Actor](https://developer.apple.com/documentation/swift/actor) — state isolation và giao tiếp async giữa actors.
- [Apple Developer – Dispatch](https://developer.apple.com/documentation/dispatch) — DispatchQueue, GCD, concurrent và serial queues.
- [Apple Developer – SwiftUI View.task](https://developer.apple.com/documentation/swiftui/view/task(id:priority:_:)) — gắn async work với đời sống View và ID.
- [Apple Developer – URLSession](https://developer.apple.com/documentation/foundation/urlsession) — network async và background transfers khi phù hợp.
- [Apple Developer – BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks) — cơ hội thực thi nền theo chính sách iOS.
- [Apple Developer – SwiftData](https://developer.apple.com/documentation/swiftdata) — dữ liệu cục bộ và các đối tượng model/context.
- [Apple Developer – Core Data concurrency](https://developer.apple.com/library/archive/documentation/Cocoa/Conceptual/CoreData/Concurrency.html) — context confinement và perform.
- [Apple Developer – Instruments](https://developer.apple.com/documentation/xcode/instruments) — profiling, hangs và chẩn đoán hiệu năng.

### 19.3. Đa nền tảng và thiết kế hệ thống

- [Flutter – Concurrency and isolates](https://docs.flutter.dev/perf/isolates) — UI isolate, event loop và tính toán ngoài UI isolate.
- [Flutter – State management](https://docs.flutter.dev/data-and-backend/state-mgmt) — quản lý trạng thái và tách UI khỏi nghiệp vụ.
- [React Native – Performance overview](https://reactnative.dev/docs/performance) — JavaScript/UI thread, frame drops và công việc nặng.
- [React Native – AppState](https://reactnative.dev/docs/appstate) — trạng thái foreground/background và giới hạn lifecycle.
- [Kotlin Multiplatform documentation](https://kotlinlang.org/docs/multiplatform.html) — chia sẻ code và ranh giới nền tảng.
- [MDN – AbortController](https://developer.mozilla.org/en-US/docs/Web/API/AbortController) — hủy yêu cầu bất đồng bộ ở môi trường JavaScript hỗ trợ.

### 19.4. Tự đánh giá trước khi phát hành

Thay vì hỏi “đã dùng coroutine/actor chưa?”, hãy hỏi:

1. **Bất biến nào có thể bị phá** khi hai thao tác cùng chạy?
2. **Lớp nào có thẩm quyền** giữ đúng bất biến: UI state holder, database transaction hay server?
3. **Khi response đến muộn**, kết quả nào được phép cập nhật?
4. **Khi process bị hủy**, tác vụ nào mất được, tác vụ nào phải phục hồi?
5. **Khi session/account đổi**, callback cũ có thể gây rò rỉ dữ liệu không?
6. **Khi retry**, có thể sinh hai hiệu ứng nghiệp vụ không?
7. **Test đã ép được interleaving nguy hiểm** hay mới chạy đường thành công theo thứ tự ngẫu nhiên?

**Kết luận:** Một ứng dụng di động bất đồng bộ đáng tin không chỉ “không làm đơ giao diện”. Nó cần **UI đúng main thread/MainActor, task theo đúng vòng đời, state có chủ sở hữu, mutation được đồng bộ, transaction/revision bảo vệ dữ liệu và queue/idempotency bảo vệ công việc nền**. Android coroutines hay Swift actors giúp kiểm soát truy cập memory và luồng thực thi; chúng **không tự xử lý conflict giữa nhiều thiết bị hoặc server đã commit trước timeout**. Thiết kế theo invariant, kiểm tra ID/version ở các điểm await và dùng kiểm thử có điều khiển sẽ giúp ngăn race condition, deadlock, mất dữ liệu và cập nhật UI sai ngữ cảnh ngay cả khi người dùng chuyển màn hình, thay đổi kết nối hoặc chạy nhiều cửa sổ.
