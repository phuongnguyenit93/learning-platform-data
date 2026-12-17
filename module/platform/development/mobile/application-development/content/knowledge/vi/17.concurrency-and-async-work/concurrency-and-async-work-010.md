# Kiểm soát song song, thứ tự và kết quả đến muộn

## Mục tiêu học tập

Hoàn thành bài học, người học có thể:

1. Phân biệt **số tác vụ đang được xử lý**, **thứ tự bắt đầu/hoàn tất/ghi nhận kết quả** và **tính hợp lệ của kết quả khi nó đến** — ba vấn đề thường bị nhầm thành một.
2. Quyết định khi nào nên chạy **song song có giới hạn**, tuần tự theo từng đối tượng, **latest-wins**, **first-wins**, **FIFO**, **debounce**, **throttle**, **conflate** hoặc **backpressure**.
3. Dùng Kotlin coroutines, `Semaphore`, `Mutex`, `Channel`, `StateFlow`, `collectLatest` trên Android mà không tạo tác vụ vô hạn hoặc phụ thuộc thứ tự may rủi.
4. Dùng Swift Concurrency, `Task`, `withThrowingTaskGroup`, `actor` và `@MainActor` trên iOS để giới hạn số công việc, trả kết quả theo thứ tự cần thiết và loại phản hồi cũ.
5. Quản lý hủy tác vụ và kiểm tra **generation/request ID, entity revision, scene/session ID, account scope** nhằm ngăn callback đến muộn ghi đè state mới hoặc phát sinh giao dịch trùng.
6. Thiết kế hàng đợi đồng bộ offline có **thứ tự theo nghiệp vụ**, transaction, idempotency, retry và xử lý xung đột, không lệ thuộc một coroutine/Task trong RAM.
7. Kiểm thử deterministically các trường hợp phản hồi đảo thứ tự, giới hạn tải, lỗi giữa chừng, callback sau hủy, đổi tài khoản, process death và bản Release.

Trong **MOBILE_APPLICATION_DEVELOPMENT**, ứng dụng Android/iOS cần làm việc với SDK gốc, lifecycle, quyền truy cập, lưu offline và tác vụ nền. Một màn hình kiểm kê thường phải hiển thị danh sách phiếu, tìm kiếm từ xa, xử lý ảnh từ camera và đồng bộ nhiều thao tác. Độ trễ mạng và scheduling khiến việc A khởi động trước B **không đảm bảo A kết thúc trước B**.

**Tư duy xuyên suốt:** đừng dùng một “hàm chạy bất đồng bộ” để giải quyết mọi bài toán. Hãy đặt ba câu hỏi độc lập: **(1) tối đa bao nhiêu công việc cùng chạy? (2) điều gì phải giữ đúng thứ tự? (3) khi kết quả tới, nó còn có quyền thay đổi trạng thái hay không?**

## 1. Cùng một ứng dụng, ba lỗi khác bản chất

Giả sử nhân viên dùng ứng dụng kiểm kê:

- Nhập từ khóa tìm kiếm `"máy quét"`, rồi đổi thành `"máy quét A"` khi request đầu chưa xong.
- Chọn 60 ảnh hiện trường, ứng dụng tạo thumbnail và metadata.
- Sửa một phiếu offline theo thứ tự **tạo phiếu → thêm dòng hàng → xác nhận hoàn tất**.

Ba lỗi có thể xuất hiện:

| Triệu chứng | Bài toán chính | Điều cần bảo vệ |
| --- | --- | --- |
| Request tìm kiếm cũ trả về sau request mới, màn hình hiển thị kết quả sai. | **Kết quả đến muộn** (*stale result*). | Chỉ request phù hợp từ khóa và phiên màn hình hiện tại được render. |
| 60 ảnh cùng giải mã, bộ nhớ tăng vọt, thao tác camera giật. | **Song song quá mức** (*unbounded concurrency*). | Giới hạn số tác vụ xử lý và bộ nhớ dùng cùng lúc. |
| API nhận “xác nhận hoàn tất” trước “thêm dòng hàng”. | **Thứ tự nghiệp vụ** (*ordering*). | Các thao tác phụ thuộc nhau trên cùng phiếu phải được áp dụng đúng tiền điều kiện/phiên bản. |

Không thể sửa cả ba bằng một `Dispatchers.IO` hoặc `Task.detached`. Chuyển việc sang thread nền **không** áp đặt thứ tự, không giới hạn số job và không tự phát hiện kết quả cũ.

### 1.1. Các trục cần nhìn tách biệt

```mermaid
flowchart TD
    A["Một công việc bất đồng bộ"] --> B{"Tài nguyên có giới hạn?"}
    B -->|Có| C["Bounded concurrency / backpressure"]
    B -->|Không đáng kể| D["Kiểm tra chi phí thực tế"]
    A --> E{"Có phụ thuộc thứ tự?"}
    E -->|Có, theo phiếu| F["Serialize per key + version/transaction"]
    E -->|Không| G["Cho phép hoàn tất đảo thứ tự"]
    A --> H{"Kết quả còn hợp lệ khi tới?"}
    H -->|Chỉ giá trị mới nhất| I["Latest-wins + generation guard"]
    H -->|Mọi thao tác nghiệp vụ| J["Ghi operation bền + đối soát"]
```

Các nhánh **có thể áp dụng đồng thời**. Ví dụ đồng bộ ảnh có thể chạy tối đa ba tác vụ upload, trong khi các sửa đổi của **cùng một phiếu** phải được tuần tự hóa và mọi phản hồi vẫn cần kiểm tra revision trước khi cập nhật trạng thái.

## 2. Phân biệt thứ tự gửi, bắt đầu, hoàn thành và áp dụng

Khi nói “giữ đúng thứ tự”, phải nói rõ **thứ tự nào**:

1. **Arrival order:** sự kiện đi vào hệ thống theo thứ tự A, B, C.
2. **Start order:** công việc bắt đầu xử lý A, B, C; scheduler vẫn có thể khác.
3. **Completion order:** hoàn thành có thể là B, C, A khi thời lượng khác nhau.
4. **Delivery order:** thư viện trả kết quả cho consumer theo thứ tự nào.
5. **Commit order:** thứ tự DB/backend thực sự chấp nhận thay đổi.
6. **Presentation order:** UI chọn hiển thị snapshot/kết quả nào.

```text
Thời điểm:         t0    t1    t2    t3    t4    t5
Sự kiện nhập:      A     B     C
Xử lý A:          [--------------------------done]
Xử lý B:                [------done]
Xử lý C:                      [---------done]
Hoàn tất:                       B      C      A
UI tìm kiếm:          A pending → B → C; chỉ C còn hợp lệ
```

**Tính chất của bộ sưu tập kết quả khác thứ tự kết thúc:** Kotlin `awaitAll()` trên danh sách `Deferred` trả kết quả theo **thứ tự phần tử trong danh sách đầu vào**, không theo thời điểm từng tác vụ xong. Trong Swift task group, kết quả được lấy qua `for await`/`for try await` theo **thứ tự hoàn tất**, vì vậy phải gắn index nếu muốn dựng lại thứ tự input.

### 2.1. Khi nào thứ tự thực sự quan trọng?

| Tác vụ | Thứ tự phù hợp | Lý do |
| --- | --- | --- |
| Tạo thumbnail cho 60 ảnh | Có thể xử lý tùy thứ tự, sau đó xếp lại theo input. | Hiệu suất tốt; gallery vẫn đúng thứ tự người dùng chọn. |
| Tìm kiếm khi gõ liên tục | **Latest input wins**. | Kết quả cho từ khóa cũ không được ghi đè từ khóa mới. |
| Cập nhật số lượng trên một phiếu | Bảo vệ theo **revision/command order** của phiếu. | Tránh mất bản sửa và cập nhật trái tiền điều kiện. |
| Đồng bộ hai phiếu độc lập | Có thể song song trong giới hạn. | Không có quan hệ nghiệp vụ bắt buộc nếu domain cho phép. |
| Quét nhiều frame camera | Thường ưu tiên frame mới, có thể bỏ frame cũ theo policy. | Độ trễ tích lũy gây trải nghiệm quét kém. |
| Gửi lệnh “tạo → sửa → chốt” cùng phiếu | Duy trì dependency hoặc điều kiện server hỗ trợ out-of-order. | Lệnh sau không thể hợp lệ trước khi lệnh trước được chấp nhận. |

**Không nhầm thứ tự UI với thứ tự giao dịch.** Bạn có thể sắp lại thumbnails trên màn hình bằng index, nhưng không thể “sửa” lệnh tạo phiếu bị gửi sau lệnh xác nhận chỉ bằng cách sắp lại các thông báo success trong giao diện.

## 3. Kiểm soát song song: đo tải thay vì tạo job vô hạn

### 3.1. Vì sao chạy càng nhiều không luôn càng nhanh?

Độ thông lượng của một pipeline phụ thuộc CPU, memory, disk, mạng, số connection, giới hạn SDK và server. Tăng từ 2 lên 4 tác vụ có thể cải thiện tốc độ; tăng từ 4 lên 100 có thể gây:

- Cạnh tranh CPU, thread scheduling và lock.
- Peak RAM cao khi giữ 100 bitmap hoặc request bodies.
- Queue backlog, timeout, retry đồng loạt và hao pin.
- SDK camera/ảnh không bảo đảm thread-safe bị gọi chồng nhau.
- Backend trả `429` hoặc giới hạn connection; người dùng lại chờ lâu hơn.

Giới hạn số job đang xử lý gọi là **bounded concurrency**. Nó không nhất thiết giới hạn **tổng số job trong hàng đợi**. Với 10.000 tác vụ, một semaphore 4 permits nhưng vẫn tạo sẵn 10.000 jobs có thể tạo áp lực RAM; hãy cân nhắc **worker pool + queue có dung lượng hữu hạn**.

### 3.2. Bốn chỉ số tối thiểu

| Chỉ số | Ý nghĩa | Khi quá cao |
| --- | --- | --- |
| `activeCount` | Số tác vụ thực sự đang chạy. | CPU/I/O contention, SDK overload. |
| `queuedCount` | Số tác vụ đang chờ slot. | Độ trễ, RAM và công việc lỗi thời. |
| `timeInQueue` | Thời gian từ enqueue đến start. | UX phản hồi trễ dù mỗi task nhanh. |
| `endToEndLatency` | Thời gian enqueue đến kết quả hợp lệ. | Deadline nghiệp vụ/UX không đáp ứng. |

Đo cả tần suất hủy, số stale response và retry. Nếu latency tăng khi `activeCount` cao, việc tạo thêm task có thể làm tệ hơn.

### 3.3. Chọn giới hạn theo loại tài nguyên

Đối với tình huống **giả định** một thiết bị xử lý 60 ảnh, nhóm có thể thử 2–4 job decode đồng thời. **2–4 chỉ là giá trị ban đầu để benchmark, không phải quy tắc phổ quát**. Số thực tế phụ thuộc ảnh, chip, RAM, kích thước file, SDK, QoS và yêu cầu pin.

Không tạo một semaphore toàn cục cho mọi hoạt động. Xử lý ảnh CPU, request API, file upload và thao tác ghi DB có loại tải khác nhau; một limiter quá rộng có thể khiến tác vụ cần phản hồi tức thì phải chờ những việc không liên quan.

## 4. Kotlin coroutines: giới hạn song song bằng Semaphore

### 4.1. Ví dụ xử lý ảnh có kết quả theo thứ tự đầu vào

```kotlin
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit

data class PhotoRef(val id: String)
data class ThumbnailRef(val id: String, val localPath: String)

interface ThumbnailProcessor {
    // Implementation phải tự chọn dispatcher phù hợp,
    // giới hạn memory và tôn trọng cancellation nếu có thể.
    suspend fun prepare(photo: PhotoRef): ThumbnailRef
}

suspend fun prepareThumbnails(
    photos: List<PhotoRef>,
    processor: ThumbnailProcessor,
    maxParallel: Int = 3
): List<ThumbnailRef> = coroutineScope {
    require(maxParallel > 0)
    val limiter = Semaphore(maxParallel)
    photos.map { photo ->
        async {
            limiter.withPermit {
                processor.prepare(photo)
            }
        }
    }.awaitAll()
}
```

**Những điều mã trên đảm bảo:**

- Không quá `maxParallel` lần gọi `prepare` cùng ở trong vùng được cấp permit.
- `withPermit` trả permit ngay cả khi thao tác thoát qua exception/cancellation đúng semantics của thư viện.
- Danh sách trả về theo **thứ tự danh sách `photos`**, dù job thứ ba có thể hoàn tất trước job thứ nhất.
- `coroutineScope` ràng buộc vòng đời các child jobs; khi một child thất bại không được xử lý, scope thường hủy các siblings và phát lỗi.

**Những điều mã trên KHÔNG tự đảm bảo:**

- `prepare` không chặn main thread: implementation phải điều phối CPU/I/O đúng cách.
- Hàng nghìn child jobs vẫn có thể được tạo **trước khi đợi permit**; nếu danh sách rất lớn, dùng pool/queue hữu hạn thay vì materialize mọi job.
- Cancellation không khiến blocking SDK ngừng ngay nếu SDK không hợp tác.
- Thứ tự ghi file vào disk có thể khác thứ tự `photos`; kết quả đã xếp đúng không tự đảm bảo commit đúng nghiệp vụ.

### 4.2. Semaphore và Mutex có mục đích khác nhau

| Công cụ | Ý định | Ví dụ |
| --- | --- | --- |
| `Semaphore(3)` | Cho phép tối đa 3 công việc vào vùng tài nguyên cùng lúc. | Ba file ảnh được decode đồng thời. |
| `Mutex` | Cho phép tối đa 1 coroutine vào critical section tại một thời điểm. | Cập nhật một cấu trúc in-memory nhạy cảm. |
| `Channel` | Truyền jobs giữa producer/consumer; có thể giới hạn buffer/backpressure. | Một worker tuần tự nhận lệnh. |
| DB transaction / unique constraint | Bảo vệ invariant của dữ liệu bền vững. | Không mất update trong Room/SQLite. |
| Server revision/idempotency | Bảo vệ giao dịch giữa thiết bị và backend. | Retry không tạo phiếu trùng, thay đổi cùng phiếu không ghi đè lẫn nhau. |

`Semaphore(1)` giới hạn một job trong vùng xử lý, nhưng **không nên coi nó là lời hứa FIFO** về thứ tự chờ trong mọi trường hợp, cũng không biến thao tác network thành transaction bền vững. Nếu thứ tự command mang nghĩa nghiệp vụ, hãy mô hình hóa rõ thứ tự/sequence và xác nhận commit.

### 4.3. Lưu ý về dispatchers

Một implementation của `ThumbnailProcessor.prepare` có thể dùng `withContext(Dispatchers.Default)` cho CPU nặng và `Dispatchers.IO` cho API đọc file blocking. Bản thân `async` **không** buộc CPU chạy ở thread nền nếu scope được tạo trên `Dispatchers.Main`. Đối với suspend API thư viện đã tự xử lý I/O, không cần bọc máy móc `withContext(IO)` ở mọi tầng.

## 5. Kotlin: worker pool và hàng đợi hữu hạn

Khi danh sách công việc lớn hoặc đến liên tục, giới hạn **số job được tạo và lượng dữ liệu chờ**.

### 5.1. Một pipeline minh họa dùng Channel

```kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.launch

data class WorkItem(val id: String)

class TransientWorkerPool(
    scope: CoroutineScope,
    workers: Int,
    capacity: Int,
    private val process: suspend (WorkItem) -> Unit,
    private val onFailure: (WorkItem, Throwable) -> Unit
) {
    init {
        require(workers > 0)
        require(capacity > 0)
    }

    private val queue = Channel<WorkItem>(capacity = capacity)
    private val workerJobs: List<Job> = List(workers) {
        scope.launch {
            for (item in queue) {
                try {
                    process(item)
                } catch (cancelled: CancellationException) {
                    throw cancelled
                } catch (error: Exception) {
                    onFailure(item, error)
                }
            }
        }
    }

    suspend fun submit(item: WorkItem) {
        queue.send(item) // Suspend nếu buffer đầy và chưa có slot.
    }

    fun closeInput() {
        queue.close() // Workers xử lý các item đã nhận được khi còn sống.
    }

    suspend fun joinWorkers() {
        workerJobs.forEach { it.join() }
    }
}
```

Đây là **pool in-memory có vòng đời gắn với `scope`**, minh họa cơ chế backpressure. `submit` suspend khi queue đã đầy, nên producer không thể liên tục nhét work vào RAM vô hạn nếu dùng `send`. Khi input đóng, worker có thể xử lý nốt các item trong channel nếu scope còn sống.

**Không dùng mẫu này làm hàng đợi nghiệp vụ bền vững:** nếu process bị chấm dứt hoặc scope bị hủy, những item đang chờ trong RAM sẽ mất. Một exception từ `onFailure` cũng có thể làm worker thất bại nếu callback không an toàn. Với phiếu cần gửi server, phải ghi **outbox vào DB trước**, còn pool chỉ là một cơ chế thực thi từ nguồn đã lưu.

### 5.2. Backpressure khác với drop

| Chính sách | Hành vi khi producer nhanh hơn consumer | Ví dụ phù hợp |
| --- | --- | --- |
| **Suspend/block producer** | Producer đợi slot trống. | File pipeline muốn giữ mọi item. |
| **Bounded buffer** | Chỉ giữ số phần tử chờ giới hạn. | Worker pool cho thumbnails. |
| **Drop oldest** | Bỏ frame/event cũ để ưu tiên cái mới. | Preview camera hoặc tracking chỉ cần khung hình hiện tại. |
| **Drop latest** | Bỏ dữ liệu mới khi buffer đầy. | Luồng telemetry cho phép mất mẫu theo policy. |
| **Conflate/latest** | Chỉ giữ trạng thái gần nhất. | Slider preview hoặc tiến độ hiển thị, không phải giao dịch. |
| **Durable queue/outbox** | Ghi sự kiện nghiệp vụ vào storage bền. | Lưu phiếu offline và đồng bộ sau. |

**Không được conflate hoặc drop lệnh tạo/sửa phiếu** nếu mỗi lệnh là một giao dịch có hậu quả. Ngược lại, không có lý do xếp hàng 300 frame camera cũ để xử lý đầy đủ khi người dùng đang nhìn khung hình mới nhất.

## 6. Khi nào cần tuần tự hóa theo khóa nghiệp vụ?

Giả sử phiếu #42 có ba lệnh:

```text
C1: CREATE document #42
C2: ADD item A, quantity 2
C3: COMPLETE document #42
```

Nếu server chỉ chấp nhận `ADD` sau `CREATE`, và `COMPLETE` sau `ADD`, gửi song song cả ba có thể thất bại. Nhưng phiếu #43 hoàn toàn độc lập có thể được đồng bộ cùng lúc nếu nghiệp vụ và server cho phép.

### 6.1. Bốn chiến lược xử lý

1. **Tuần tự toàn cục:** dễ hiểu nhưng có thể làm phiếu không liên quan chờ nhau quá lâu.
2. **Tuần tự theo `documentId`:** giữ thứ tự mỗi phiếu, cho nhiều phiếu xử lý song song trong giới hạn.
3. **Dựa vào version/ETag ở server:** mỗi lệnh mang revision/tác động tiền điều kiện; server từ chối lệnh không còn hợp lệ.
4. **Dùng operation phụ thuộc nhau:** C2 chỉ được dispatch sau khi C1 được xác nhận, C3 chỉ sau C2; có thể kết hợp với retry/idempotency.

Thông thường lựa chọn thực tế là **tuần tự theo aggregate + server validation/version + giới hạn song song tổng thể**, thay vì tin rằng một queue trong RAM sẽ duy trì trật tự qua restart và nhiều thiết bị.

### 6.2. Không giữ mutex qua network dài nếu tránh được

Ví dụ:

```kotlin
// Phản mẫu về phạm vi lock:
// mutex.withLock {
//     val data = repository.read()
//     api.upload(data) // Có thể mất 30 giây, timeout, retry.
//     repository.markDone()
// }
```

Giữ một mutex trong RAM suốt request mạng dài có thể làm mọi lệnh khác kẹt, tạo lock contention và cũng **không** ngăn worker ở process/thiết bị khác thay đổi cùng bản ghi.

Thiết kế tốt hơn:

- Lấy một **operation bền vững có trạng thái lease/claim** bằng transaction DB.
- Gửi operation theo idempotency key, không giữ critical section in-memory rộng.
- Khi nhận response, kiểm tra operation/revision vẫn phù hợp.
- Đánh dấu ACK hoặc retry bằng transaction; bảo vệ trước worker khác.

Nếu bắt buộc serialize trên client trong một process, mutex hoặc một actor/channel theo `documentId` có thể giúp, nhưng vẫn cần transaction và protocol phía server để bảo đảm đúng khi restart.

### 6.3. Lưu thứ tự bằng sequence và dependency

Outbox có thể chứa:

| operationId | documentId | sequence | action | dependsOn | trạng thái |
| --- | --- | ---: | --- | --- | --- |
| op-101 | doc-42 | 1 | CREATE | — | ACK |
| op-102 | doc-42 | 2 | ADD_ITEM | op-101 | PENDING |
| op-103 | doc-42 | 3 | COMPLETE | op-102 | PENDING |
| op-104 | doc-43 | 1 | CREATE | — | PENDING |

Đây là **dữ liệu minh họa**, không phải cấu trúc DB mặc định. Worker có thể chạy op-104 đồng thời với op-102 vì chúng thuộc hai document khác nhau; op-103 phải đợi op-102 được xử lý hợp lệ. `sequence` giúp truy vết ý định theo thứ tự, nhưng chỉ ghi con số **không tự khiến server thực thi đúng** — cần enforcement của worker và server.

## 7. Kotlin Flow: dùng đúng latest-wins cho tìm kiếm

### 7.1. Vì sao search cần bỏ kết quả cũ?

Khi người dùng gõ liên tục, query A không còn đại diện màn hình sau khi query B xuất hiện. Một UI tốt cần:

1. Không gọi API với mỗi ký tự nếu không cần (**debounce**).
2. Bỏ lần kiểm tra không liên quan (**cancel**).
3. Dù SDK không cancel ngay, chỉ chấp nhận kết quả cho query hiện tại (**identity/generation guard**).
4. Trạng thái lỗi/loading cũng phải thuộc **query hiện tại**, tránh spinner hoặc lỗi từ A phủ lên B.

**Latest-wins không có nghĩa mọi dữ liệu cũ bị xóa khỏi repository.** Nó chỉ quyết định kết quả nào được quyền **render** trên màn hình tìm kiếm. Với thao tác Save, người dùng thường muốn **mọi giao dịch đã cam kết** được xử lý, không phải chỉ giao dịch mới nhất.

### 7.2. ViewModel sử dụng collectLatest và generation

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.launch

data class DocumentSummary(val id: Long, val title: String)

interface DocumentSearch {
    suspend fun find(query: String): List<DocumentSummary>
}

data class SearchState(
    val query: String = "",
    val loading: Boolean = false,
    val results: List<DocumentSummary> = emptyList(),
    val errorText: String? = null
)

@OptIn(FlowPreview::class)
class SearchViewModel(
    private val search: DocumentSearch
) : ViewModel() {
    private val query = MutableStateFlow("")
    private val mutableState = MutableStateFlow(SearchState())
    val uiState: StateFlow<SearchState> = mutableState

    // Các event của owner này phải được tuần tự hóa trên main.
    private var generation = 0L

    init {
        viewModelScope.launch {
            query
                .debounce(300L)
                .distinctUntilChanged()
                .collectLatest { value ->
                    val current = generation
                    if (value.isBlank()) {
                        mutableState.value = SearchState(query = value)
                        return@collectLatest
                    }
                    mutableState.value = SearchState(
                        query = value,
                        loading = true
                    )
                    try {
                        val matches = search.find(value)
                        if (current == generation &&
                            query.value == value) {
                            mutableState.value = SearchState(
                                query = value,
                                results = matches
                            )
                        }
                    } catch (cancelled: CancellationException) {
                        throw cancelled
                    } catch (error: Exception) {
                        if (current == generation &&
                            query.value == value) {
                            mutableState.value = SearchState(
                                query = value,
                                errorText = "Chưa tìm được phiếu."
                            )
                        }
                    }
                }
        }
    }

    fun onQueryChanged(value: String) {
        generation += 1
        query.value = value
        // Phản ánh input mới ngay, trước khi debounce kết thúc.
        mutableState.value = SearchState(query = value)
    }
}
```

**Phân tích:**

- `debounce(300L)` là ngưỡng minh họa 300 ms, không phải chuẩn bắt buộc; điều chỉnh bằng dữ liệu sử dụng và độ trễ thực.
- `collectLatest` hủy khối xử lý trước khi có giá trị mới **được emit sau debounce**, nên `generation` cập nhật ngay trong `onQueryChanged` để loại kết quả cũ **trong khoảng đang chờ debounce**.
- `query.value == value` và `generation` kiểm tra input còn hợp lệ khi kết quả tới.
- Đoạn code giả định các hàm ViewModel và Flow collector chạy dưới main dispatcher theo cấu trúc thông thường; implementation `DocumentSearch.find` phải cung cấp API suspend an toàn, không chặn UI.
- `CancellationException` được tái ném, không bị biến thành lỗi mạng.

**Giới hạn:** ví dụ chưa xử lý paging, cache hoặc hiển thị kết quả trước trong khi đang tải. Với API callback không tuân thủ cancellation, một wrapper có thể phát callback muộn ngoài coroutine; vẫn cần request ID và owner check ngay trong callback adapter. Nếu hai query giống hệt nhau nhưng đã đổi tài khoản hoặc bộ lọc, **khóa identity phải bao gồm account/filter**, không chỉ chuỗi tìm kiếm.

### 7.3. Debounce khác throttle, collectLatest và conflate

| Phép xử lý | Ý nghĩa | Đúng với |
| --- | --- | --- |
| **Debounce** | Chờ input ngừng đổi một khoảng trước khi phát. | Gõ từ khóa/kiểm tra định dạng có API. |
| **Throttle / sample** | Giới hạn tần suất phát, có quy tắc chọn giá trị. | Theo dõi vị trí/scroll hoặc telemetry. |
| `collectLatest` | Hủy việc xử lý emission cũ khi emission mới tới. | Kết quả tìm kiếm chỉ quan tâm bản mới. |
| `conflate` | Khi consumer chậm, có thể bỏ qua intermediate states. | UI progress, không phải các command giao dịch. |
| `buffer` | Cho phép producer/consumer lệch nhịp với buffer theo policy. | Pipeline có backpressure rõ. |
| `mapLatest`/`flatMapLatest` | Chuyển sang công việc/luồng mới, hủy luồng trước theo semantics. | Tải dữ liệu phụ thuộc input, cân nhắc availability/API. |

Không gắn `conflate` lên luồng sự kiện **mỗi đơn hàng đã được đặt** nếu mất một emission nghĩa là mất giao dịch. Với dữ liệu state mang trạng thái hiện tại, bỏ trạng thái trung gian có thể chấp nhận, miễn state cuối cùng phản ánh đúng nguồn sự thật.

## 8. Hủy yêu cầu không xóa quyền kiểm tra kết quả muộn

### 8.1. Cancellation thường là hợp tác

Trong Kotlin, `Job.cancel()` đánh dấu hủy và những API suspending hợp tác thường thoát. Một SDK legacy có thể tiếp tục chạy trên thread/executor, gọi callback sau khi owner hủy. Tương tự trên iOS, `Task.cancel()` **không** rollback request mà server đã nhận.

**Bộ ba bảo vệ cho truy vấn UI:**

1. **Cancel** để tiết kiệm tài nguyên nếu có thể.
2. **Generation hoặc request ID** để quyết định response còn hợp lệ.
3. **Owner/session/account check** để tránh đưa dữ liệu vào màn hình không còn quyền.

Không chỉ so ID request nếu một ID bị tái sử dụng sau khi object/view model được khởi tạo lại. Có thể dùng phiên owner riêng, UUID hoặc counter kết hợp identity/epoch theo thiết kế.

### 8.2. Kết quả đến muộn có thể không phải kết quả “sai”

Ví dụ kết quả từ API tải chi tiết phiếu #42 đến sau khi người dùng đã sang #43:

- **Đối với UI #43:** response của #42 là **stale**; không render vào #43.
- **Đối với cache của #42:** nó có thể là dữ liệu hợp lệ nếu revision và quyền đúng; repository có thể lưu theo chính sách cache.
- **Đối với server:** request có thể đã thành công, ngay cả khi client không còn chờ.

**Không đánh đồng** “không render” với “xóa dữ liệu” hoặc “giao dịch chưa từng xảy ra”. Hủy UI task không được làm mất operation đã commit cục bộ.

### 8.3. Sơ đồ kết quả đảo thứ tự

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant V as UI state holder
    participant A as API request A
    participant B as API request B
    U->>V: Query A
    V->>A: Gửi A, generation=1
    U->>V: Query B
    V->>V: generation=2; cancel A
    V->>B: Gửi B
    B-->>V: Trả kết quả B
    V->>V: generation=2 → render B
    A-->>V: Callback A đến muộn
    V->>V: generation=1 ≠ 2 → bỏ qua UI
```

**Kiểm tra generation phải diễn ra ngay trước khi mutate state**, không chỉ trước `await`. Sau một `await` khác, actor/coroutine có thể đã xử lý sự kiện thay đổi identity.

## 9. Swift Concurrency: giới hạn task group và xếp lại kết quả

### 9.1. Task group cho công việc độc lập

Một task group cho phép xử lý nhiều child tasks trong **structured concurrency**, nhưng việc thêm hết 60 child tasks cùng lúc không tự tạo giới hạn 3 job. Cách đơn giản là **chỉ khởi tạo tối đa N child tasks ban đầu**, sau mỗi kết quả mới thêm một task.

```swift
import Foundation

struct IndexedPreview: Sendable {
    let index: Int
    let thumbnailPath: String
}

protocol PreviewService: Sendable {
    func makeThumbnail(photoID: String) async throws -> String
}

func makeThumbnailsBounded(
    photoIDs: [String],
    service: any PreviewService,
    maxConcurrent: Int = 3
) async throws -> [String] {
    guard !photoIDs.isEmpty else { return [] }
    let limit = max(1, maxConcurrent)

    return try await withThrowingTaskGroup(
        of: IndexedPreview.self,
        returning: [String].self
    ) { group in
        let initial = min(limit, photoIDs.count)
        for index in 0..<initial {
            group.addTask {
                let path = try await service.makeThumbnail(
                    photoID: photoIDs[index]
                )
                try Task.checkCancellation()
                return IndexedPreview(index: index, thumbnailPath: path)
            }
        }

        var output = Array(repeating: "", count: photoIDs.count)
        var nextIndex = initial

        // Kết quả task group tới theo thứ tự hoàn tất,
        // không theo thứ tự ID ảnh đầu vào.
        for try await item in group {
            output[item.index] = item.thumbnailPath
            if nextIndex < photoIDs.count {
                let index = nextIndex
                nextIndex += 1
                group.addTask {
                    let path = try await service.makeThumbnail(
                        photoID: photoIDs[index]
                    )
                    try Task.checkCancellation()
                    return IndexedPreview(
                        index: index,
                        thumbnailPath: path
                    )
                }
            }
        }
        return output
    }
}
```

Ở một thời điểm, số child tasks đang xử lý không vượt quá `limit`; mỗi kết quả hoàn tất tạo slot cho task tiếp theo. Dù hoàn tất theo thứ tự 2, 0, 1, `output[index]` trả danh sách theo đúng thứ tự `photoIDs`.

**Giới hạn và lưu ý:**

- `PreviewService` phải quản lý CPU/I/O đúng nơi; tạo child task không đồng nghĩa mọi xử lý tự rời `MainActor` nếu service/closure bị actor-isolated sai cách.
- Cấu trúc dùng `Sendable` cho dữ liệu/service để phù hợp mô hình concurrency hiện đại; kiểm tra quy tắc actor isolation/Swift version của dự án.
- Khi một child ném lỗi, throwing task group sẽ kết thúc theo semantics của structured concurrency và hủy/đợi các child còn lại khi thoát; caller phải có cách hiển thị lỗi và dọn file trung gian.
- `maxConcurrent=3` là tham số giả định để đo hiệu năng, không phải giá trị mặc định do iOS quy định.
- Dùng `withThrowingTaskGroup` với công việc độc lập. Không khởi tạo hàng loạt POST giao dịch có phụ thuộc thứ tự theo cùng mẫu chỉ để tăng tốc.

### 9.2. Không dùng task group làm “hàng đợi bền”

Child tasks sống trong phạm vi hàm/scope, không sống qua process death. Nếu cần upload những ảnh đã cam kết offline sau khi người dùng đóng app, hãy ghi file/metadata/outbox bền vững rồi dùng service nền phù hợp. Task group có thể là **thành phần xử lý một lượt** từ các operation đã lấy trong DB, không phải cơ sở dữ liệu.

## 10. SwiftUI: chặn phản hồi cũ trong @MainActor model

### 10.1. Ví dụ debounce, hủy và generation

```swift
import Foundation
import SwiftUI

struct DocumentHit: Identifiable, Sendable {
    let id: Int
    let title: String
}

protocol SearchService: Sendable {
    func search(text: String) async throws -> [DocumentHit]
}

@MainActor
final class DocumentSearchModel: ObservableObject {
    @Published private(set) var text = ""
    @Published private(set) var hits: [DocumentHit] = []
    @Published private(set) var isLoading = false
    @Published private(set) var errorText: String?

    private let service: any SearchService
    private var task: Task<Void, Never>?
    private var generation = 0

    init(service: any SearchService) {
        self.service = service
    }

    func updateSearchText(_ newText: String) {
        generation += 1
        let expected = generation
        task?.cancel()
        text = newText
        hits = []
        errorText = nil
        isLoading = false

        guard !newText.trimmingCharacters(in: .whitespacesAndNewlines)
            .isEmpty else { return }

        let service = self.service
        task = Task { [weak self] in
            do {
                try await Task.sleep(nanoseconds: 300_000_000)
                guard !Task.isCancelled else { return }
                guard let self, self.generation == expected else { return }
                self.isLoading = true

                let result = try await service.search(text: newText)
                guard !Task.isCancelled,
                      self.generation == expected else { return }
                self.hits = result
            } catch is CancellationError {
                // Hủy có chủ đích; không báo lỗi mạng.
            } catch {
                guard let self, !Task.isCancelled,
                      self.generation == expected else { return }
                self.errorText = "Chưa tìm được phiếu."
            }
            if let self, self.generation == expected {
                self.isLoading = false
                self.task = nil
            }
        }
    }

    func stop() {
        generation += 1
        task?.cancel()
        task = nil
        isLoading = false
    }
}
```

**Cơ chế:**

- Model được cô lập trên `@MainActor`, các thay đổi `@Published` được điều phối trên actor của UI.
- Mỗi thay đổi text tăng generation **ngay**, chứ không đợi hết debounce; kết quả cũ không có quyền cập nhật state sau khi người dùng đã gõ giá trị khác.
- `Task.sleep` suspend thay vì chặn main thread. `URLSession` hoặc implementation service phải dùng API async đúng cách, không thực hiện I/O blocking trên main.
- `Task.cancel()` giúp giảm việc dư; generation bảo vệ trong trường hợp callback/API không dừng đúng thời điểm.
- `stop()` dùng khi owner không còn muốn nhận kết quả màn hình này.

**Cẩn trọng:** nếu kết quả cần được cô lập theo tài khoản, warehouse filter hoặc scene, generation cũng phải thay đổi khi những context đó thay đổi. Mẫu tìm kiếm này không tự động thực thi chính sách đăng nhập hoặc bảo mật dữ liệu cache.

### 10.2. SwiftUI View không nên phát request trong body

```swift
struct SearchScreen: View {
    @StateObject var model: DocumentSearchModel

    var body: some View {
        VStack {
            TextField(
                "Tìm phiếu",
                text: Binding(
                    get: { model.text },
                    set: { model.updateSearchText($0) }
                )
            )
            if model.isLoading { ProgressView() }
            if let error = model.errorText { Text(error) }
            List(model.hits) { hit in Text(hit.title) }
        }
        .onDisappear {
            model.stop()
        }
    }
}
```

Ví dụ giả định owner tạo và inject `DocumentSearchModel` đúng phạm vi; nếu model được tạo bên ngoài rồi truyền vào view, `@ObservedObject` có thể phù hợp hơn `@StateObject` theo mô hình dự án. Không chạy `model.updateSearchText(...)` từ thân `body`. Một thay đổi layout/theme hoặc render mới không phải sự kiện tìm kiếm mới.

## 11. Actor bảo vệ state nhưng không bảo đảm thứ tự logic qua await

### 11.1. Tránh nhầm actor với hàng đợi FIFO bền vững

Swift `actor` cô lập mutable state. Tuy nhiên một phương thức actor có thể suspend ở `await`; trong khi chờ, actor có thể tiếp nhận việc khác (**reentrancy**). Vì vậy:

```swift
actor DocumentCache {
    private var currentRevision = 0
    private var title = ""

    func updateIfCurrent(
        expectedRevision: Int,
        newTitle: String
    ) -> Bool {
        guard expectedRevision == currentRevision else {
            return false
        }
        currentRevision += 1
        title = newTitle
        return true
    }

    func snapshot() -> (revision: Int, title: String) {
        (currentRevision, title)
    }
}
```

Hàm `updateIfCurrent` thực hiện kiểm tra và thay đổi trong **một đoạn actor-isolated không có await**, giúp giữ invariant in-memory cho actor này. Nếu tách ra thành `await cache.snapshot()` rồi về sau `await cache.set(...)`, một task khác có thể thay đổi revision ở giữa hai lời gọi.

**Không suy rộng:** actor này không bảo vệ database trong process khác hoặc server trên nhiều thiết bị. Dữ liệu bền cần transaction/version do repository/backend thực thi.

### 11.2. Reentrancy khi network request dài

```text
Task A: actor đọc revision 5
Task A: await network ~1s ------------------┐
Task B: actor cập nhật revision thành 6     |
Task A: quay lại, muốn ghi kết quả rev 5 <--┘
```

Giải pháp: trước khi ghi kết quả, gọi một thao tác actor-isolated **kiểm tra version và cập nhật cùng nhau**, hoặc thực thi điều kiện phiên bản trong DB/server. Không giữ một giả định về state xuyên `await` mà không xác minh lại.

### 11.3. MainActor không phải scheduler cho mọi việc

`@MainActor` phù hợp cập nhật view state, không phù hợp giữ CPU-heavy decode hay đọc file blocking. `Task { ... }` được tạo trong main-actor context có thể kế thừa actor isolation; muốn thực thi CPU nặng ngoài main cần một service/executor với ranh giới concurrency rõ ràng. Không dùng `Task.detached` bừa bãi vì nó thay đổi owner/actor context, không tự đảm bảo an toàn hoặc background execution của hệ điều hành.

## 12. Thứ tự sự kiện không phải “một mutex cho tất cả”

### 12.1. Tách thứ tự cần bảo đảm khỏi việc nhận event

Trong một màn hình, các event có thể tới như sau:

```text
E1: User bấm "Lưu nháp" cho phiếu 42
E2: User bấm "Đồng bộ ngay"
E3: System phát connectivity = online
E4: Sync worker nhận một lịch chạy khác
```

Nếu cả E2, E3, E4 cùng khởi chạy upload phiếu 42, một mutex trong mỗi ViewModel **không** ngăn được chúng chạy trùng, vì chúng có owner khác nhau hoặc thậm chí khác process. Cần một nơi có thẩm quyền **claim operation**, cập nhật trạng thái bằng transaction và gửi cùng idempotency key.

Thứ tự nhận event ở một view không bảo đảm thứ tự ghi DB hoặc server. Khi phân tích, hãy chỉ rõ một trong các quy tắc:

- **At-most-once attempt:** chỉ thử gửi một lần; dễ mất thao tác nếu request lỗi.
- **At-least-once delivery:** retry tới khi có kết luận; có thể gửi trùng, cần idempotency.
- **Exactly-once effect (mục tiêu nghiệp vụ):** mỗi operation chỉ gây tác động được chấp nhận một lần nhờ giao thức/idempotency/transaction; không thể chỉ dựa vào “gửi HTTP đúng một lần”.
- **Ordered processing per entity:** lệnh phụ thuộc cùng phiếu có điều kiện revision/sequence, không được vượt lệnh trước.

**Không hứa exactly-once chỉ vì một app sử dụng `Channel` có một consumer.** Network mất response hoặc tiến trình restart có thể khiến client không biết server đã commit hay chưa. Hiệu ứng đúng phải được bảo vệ ở server cùng với ID thao tác ổn định.

### 12.2. “First-wins” và “latest-wins” khác nhau

| Tình huống | Chính sách nên cân nhắc | Lý do |
| --- | --- | --- |
| Hai lần bấm xác nhận **cùng một** phiếu | **First accepted operation wins**, idempotency cho các lần thử sau. | Không tạo hai phiếu từ cùng một thao tác ý định. |
| Người dùng đổi từ khóa A → B → C | **Latest intent wins** ở UI. | A, B không còn đại diện màn hình. |
| Hai nhân viên sửa cùng một phiếu | **Version/conflict resolution**, không đơn giản latest response wins. | Bản sửa có quy tắc và quyền nghiệp vụ. |
| Thanh trượt kéo liên tục | **Latest sample/conflate** phù hợp cho preview. | Không cần xử lý mọi vị trí trung gian. |
| Mọi sự kiện thanh toán/giao hàng | **Không drop**; transaction và audit. | Mỗi thao tác có thể có hậu quả pháp lý/nghiệp vụ. |

Đặc biệt, không dùng **latest-wins dựa trên giờ nhận response** cho dữ liệu server. Một response tới sau chưa chắc là phiên bản mới hơn; phải so version/revision/ETag hoặc điều kiện nghiệp vụ.

### 12.3. Bảo vệ ghi DB bằng transaction, không bằng UI disable

Giao diện nên vô hiệu hóa nút trong lúc gửi để giảm thao tác trùng, nhưng người dùng có thể có hai cửa sổ hoặc thiết bị. Server cần kiểm unique constraints và version/authorization tại thời điểm ghi.

```text
Client:
  operationId = cố định cho lần tạo phiếu này
  documentId = 42
  expectedRevision = 7
  request = { action: "UPDATE", expectedRevision: 7 }

Server transaction:
  xác thực account/quyền
  kiểm idempotency key
  kiểm revision hiện tại == 7
  cập nhật dữ liệu + revision = 8
  lưu kết quả operation
  commit

Client:
  chỉ nhận ack ứng với operationId/revision phù hợp
```

Đây là **mô hình giao thức**, không phải SQL có thể copy nguyên văn. Tùy backend, idempotency cần được scope theo người dùng/tenant và loại operation; unique constraint cần bảo đảm concurrent requests không cùng tạo hiệu ứng. Khi server trả xung đột, client phải đưa người dùng tới bước đối chiếu/giải quyết, không âm thầm đảo thứ tự response để hợp thức hóa dữ liệu sai.

## 13. Đồng bộ offline: giới hạn song song và giữ thứ tự theo phiếu

### 13.1. Nguồn sự thật là outbox trên đĩa

Ứng dụng Android/iOS thường cần lưu phiếu khi không có mạng. Một quy trình bền vững:

1. User nhấn **Lưu phiếu**; use case validate dữ liệu.
2. Repository **transaction** ghi phiếu, revision cục bộ và operation vào outbox.
3. Chỉ sau commit mới báo **“Đã lưu trên thiết bị · Chờ đồng bộ”**.
4. Sync engine lấy những operation đã sẵn sàng và **claim** an toàn, tránh nhiều worker cùng gửi một operation không cần thiết.
5. Được phép xử lý các phiếu khác nhau song song trong giới hạn đã đo.
6. Với cùng phiếu, giữ dependency/sequence và dùng expected revision hoặc giao thức kiểm tra thứ tự phía server.
7. Khi có ACK, repository transaction cập nhật operation và dữ liệu tương ứng; khi lỗi transient, retry với backoff/idempotency; khi lỗi nghiệp vụ, giữ bản ghi để sửa.

```mermaid
flowchart TD
    A["User Save"] --> B["Repository transaction"]
    B --> C["Local document + outbox"]
    C --> D["Dispatcher: chọn operation sẵn sàng"]
    D --> E["Limit tổng số upload"]
    E --> F["Tuần tự/dependsOn theo documentId"]
    F --> G["Server auth + idempotency + expectedRevision"]
    G -->|ACK| H["Transaction: mark ACK/synced"]
    G -->|Transient| I["Retry/backoff giữ operationId"]
    G -->|Conflict| J["NEEDS_CORRECTION / reconcile"]
    H --> K["UI observes repository"]
    I --> D
```

Giới hạn tổng số upload **không đủ** để bảo đảm thứ tự mỗi phiếu. Ngược lại, tuần tự hóa mọi phiếu chỉ để bảo đảm thứ tự của một phiếu có thể làm giảm thông lượng không cần thiết.

### 13.2. Một thuật toán lập lịch khái niệm

```text
for each scheduling cycle:
  lấy danh sách operation PENDING đủ điều kiện retry
  chỉ chọn operation không còn dependency chưa ACK
  trong một documentId, chọn tối đa 1 operation đang in-flight
  toàn cục, cho tối đa N documentIds có operation đang gửi
  claim bằng DB transaction/lease
  gọi API bằng idempotency key gắn với operationId
  sau response, đối chiếu lease + account + revision
  nếu ACK: mark ACK và mở dependency kế tiếp
  nếu transient: lưu retryAt và backoff
  nếu conflict: giữ payload, chuyển NEEDS_CORRECTION
```

Thuật toán trên là **pseudocode**, chưa phải worker hoàn chỉnh. Với nhiều worker/process, `claim` cần atomic operation hoặc lease bền. Lease có thể hết hạn khi worker chết và operation phải được thử lại an toàn. Nếu worker được khởi động lại, dùng `operationId` cũ thay vì tạo ID mới.

### 13.3. Thứ tự đến server khác thứ tự được server chấp nhận

Giả sử hai request cùng phiếu gửi gần như cùng lúc:

```text
Lệnh A: set quantity = 3, expectedRevision = 10
Lệnh B: set quantity = 4, expectedRevision = 11

Nếu B đến trước A:
  Server currentRevision = 10
  B bị từ chối vì thiếu revision 11
  A được chấp nhận, revision -> 11
  Worker thử B theo policy, giờ mới có thể được chấp nhận
```

Nếu backend dùng optimistic concurrency/version đúng cách, việc request hoàn tất sai thứ tự **không thể lặng lẽ ghi đè** dữ liệu. Nhưng worker vẫn cần điều phối dependency và xử lý retry/reconciliation, không coi mọi conflict là lỗi mạng để thử vô hạn.

### 13.4. Trường hợp ảnh upload độc lập

Nếu mỗi ảnh được gắn với phiếu #42 nhưng server cho phép upload asset riêng với ID ổn định, có thể upload **các file ảnh** song song có giới hạn, sau đó gửi command **FINALIZE** khi tất cả asset bắt buộc đã được server xác nhận. Dependency graph có thể là:

```mermaid
flowchart LR
    A["CREATE document"] --> B["UPLOAD photo 1"]
    A --> C["UPLOAD photo 2"]
    A --> D["UPLOAD photo 3"]
    B --> E["FINALIZE"]
    C --> E
    D --> E
```

Đây là ví dụ dependency **không tuyến tính**. Không nên ép toàn bộ thành một chuỗi nếu ba upload độc lập; cũng không được gửi FINALIZE sớm chỉ vì một upload hoàn tất trước. Khi upload thất bại, dữ liệu local và trạng thái file còn để retry.

## 14. Background execution không thay luật thứ tự và dữ liệu

### 14.1. Android

WorkManager có thể điều phối tác vụ cần tiếp tục theo điều kiện hệ thống. Nếu có nhiều worker hoặc lịch đồng bộ bị kích hoạt bởi foreground, connectivity và người dùng bấm “Thử lại”, những điểm khởi chạy này **phải cùng đọc trạng thái từ repository**, không tạo mỗi nơi một outbox riêng.

- Dùng unique work/điều phối thích hợp để giảm lịch chạy trùng.
- Dùng transaction claim/lease và idempotency vì vẫn có thể gặp retry/crash.
- Không truyền danh sách file lớn vào WorkManager `Data` thay cho kho bền.
- Không đặt invariant thứ tự chỉ trong `viewModelScope`; ViewModel không sống qua process death.
- Xử lý constraints mạng và backoff theo chính sách nền của Android; không hứa worker chạy ngay.

### 14.2. iOS

Swift `Task` hoặc một `TaskGroup` không tự sống xuyên việc iOS đình chỉ/chấm dứt ứng dụng. Tùy loại công việc, cần `BGTaskScheduler`, background `URLSession` hoặc cơ chế thực thi phù hợp và được hệ điều hành cho phép.

- Ghi file/payload/operation và dependency bền vững **trước khi lập lịch**.
- Khi được gọi lại, worker đọc outbox và tiếp tục bằng cùng operation identity.
- Tôn trọng expiration/cancellation; không giả định toàn bộ chuỗi upload sẽ hoàn thành trong một phiên background.
- Background URLSession có semantics riêng về lifecycle và delegate/result; adapter vẫn phải đối chiếu operation hiện hành.
- Nếu một task hoàn tất sau khi scene đã đóng, **repository** xử lý trạng thái nghiệp vụ; không cố gọi trực tiếp vào view không còn tồn tại.

**Cả Android và iOS:** “chạy ở thread nền” chỉ là lựa chọn thực thi trong tiến trình. “Có cơ hội thực hiện khi app nền” là chính sách OS. “Bảo đảm dữ liệu/đúng thứ tự” là nhiệm vụ của storage, giao thức và server. Ba lớp không thay thế nhau.

## 15. Callback từ SDK gốc: frame mới, phiên mới và kết quả cũ

Camera, barcode scanner, GPS, Bluetooth và native file picker là ví dụ thực tế của **producer phát dữ liệu không chờ UI consumer**.

### 15.1. Camera frames và kết quả quét là hai loại sự kiện

| Dữ liệu | Chính sách phù hợp | Lý do |
| --- | --- | --- |
| Preview frame mỗi vài chục mili giây | Có thể bỏ frame cũ khi xử lý không kịp. | Giảm lag, giữ hình đang nhìn phù hợp thực tại. |
| Kết quả quét mã khi người dùng xác nhận | Cần xác thực/khử trùng theo session và use case. | Một mã quét có thể tạo một giao dịch cần audit. |
| Mọi frame lưu vào file theo yêu cầu ghi hình | Pipeline/encoder với backpressure và policy rõ. | Bỏ frame có thể ảnh hưởng chất lượng/định dạng, tùy use case. |
| Permission changed/interruption | Sự kiện trạng thái OS cần xử lý. | Không được coi là một frame có thể bỏ tùy ý. |

Với **CameraX ImageAnalysis**, xem xét backpressure strategy của API và đóng `ImageProxy` theo hợp đồng sau khi xử lý. Không giữ 100 khung hình cùng lúc chỉ vì analyzer xử lý chậm; cũng không được làm rơi một event nghiệp vụ đã được người dùng xác nhận mà không có chính sách.

### 15.2. SDK callback đến sau khi màn hình đóng

Giả sử:

1. Mở scanner session `S7`.
2. SDK đang decode ảnh.
3. Người dùng đóng scanner.
4. Mở scanner lần nữa, session `S8`.
5. Callback từ `S7` đến sau callback `S8`.

Nếu callback chỉ ghi `selectedCode` toàn cục, `S7` có thể ghi đè mã của S8, hoặc tạo giao dịch trùng. Adapter cần lưu **session generation/token** và trạng thái hủy; khi callback tới, kiểm tra token phù hợp trước khi cập nhật model.

```text
ScannerAdapter:
  start() -> session S8
  cancel(S7) -> S7 không còn hợp lệ
  callback(session=S7, code="X"):
      bỏ qua, log safe metadata
  callback(session=S8, code="Y"):
      kiểm tra quyền/context
      phát một kết quả đã chuẩn hóa
```

Đừng dùng “callback đến cuối cùng thắng” cho scanner. Callback cuối cùng có thể thuộc phiên cũ. Cần so **owner identity**, không chỉ đồng hồ.

### 15.3. Tránh nhầm hủy camera và hủy giao dịch

Đóng scanner có thể hủy việc decode hình đang chạy, nhưng **không** có nghĩa rollback phiếu đã được ghi vào database trước đó. Khi camera vào nền hoặc permission bị thu hồi, dừng session theo hợp đồng SDK; dữ liệu đã commit vẫn phải tồn tại. Tầng UI và tầng repository có vòng đời khác nhau.

### 15.4. Threading và giới hạn tài nguyên

Khi SDK gọi delegate trên một queue riêng:

- Decode/transform nặng ở context phù hợp và giới hạn số việc.
- Chuyển kết quả nhẹ đến `Dispatchers.Main` hoặc `@MainActor` để cập nhật state UI, sau khi đã kiểm tra owner.
- Không để một native callback từ background thread thao tác trực tiếp Android View/UIKit object trái contract.
- Hủy listener/observer/session khi cần; không dựa vào callback `deinit` hoặc `onDispose` như sự kiện luôn xảy ra trước process termination.

## 16. Authentication, đa cửa sổ và session đổi khi đang chờ

### 16.1. Generation của query chưa đủ nếu tài khoản thay đổi

Một query `"phiếu 42"` được gửi ở tài khoản A, sau đó người dùng đăng xuất và đăng nhập tài khoản B. Nếu client chỉ so chuỗi query, response A có thể được xem là “đúng query” và render vào màn hình B.

**Identity của một kết quả có thể phải bao gồm:**

- Account/tenant hoặc security context hiện hành.
- Scene/window/screen instance, nếu kết quả chỉ thuộc một màn hình.
- Query/filter/sort/page cursor hiện tại.
- Request generation/attempt ID.
- Document revision hoặc server token cho dữ liệu nghiệp vụ.
- Permission/session state còn hiệu lực khi áp kết quả.

Không đưa token đăng nhập thô vào ID hiển thị hoặc log; chỉ dùng **định danh ngữ cảnh an toàn** và xác thực thực sự ở auth/repository/backend.

### 16.2. iPad nhiều cửa sổ và Android multi-window

Một iPad có scene A tìm kiếm “kho 1”, scene B tìm kiếm “kho 2”. Hai kết quả không được dùng một biến `latestSearchResults` toàn cục rồi cập nhật vào cả hai scene. Tương tự, Android multi-window có thể có nhiều UI owners và lifecycle khác nhau.

Thiết kế:

1. **Screen/scene state holder** giữ query, generation và trạng thái loading riêng.
2. **Repository** giữ nguồn dữ liệu nghiệp vụ được partition theo account và phát snapshot nhất quán.
3. **Sync engine** dùng outbox chung nhưng không gắn kết quả nghiệp vụ với một Activity/View cụ thể.
4. Logout/đổi tài khoản làm invalidation các yêu cầu liên quan, cập nhật phạm vi dữ liệu theo chính sách bảo mật.

Nếu một scene đóng, task chỉ phục vụ scene đó nên được hủy; operation đã commit vào DB không được xóa chỉ vì scene đóng.

### 16.3. Timeout và deadline không cho phép bỏ qua quyền

Nếu một request vượt deadline UI, có thể hiển thị timeout và cho người dùng sửa/tải lại. Nhưng nếu response đến muộn:

- Không render dữ liệu vào account/scene đã thay đổi.
- Không coi timeout là bằng chứng server **chưa** commit.
- Không tự retry với operation ID mới nếu thao tác có side effect.
- Không bỏ qua kết quả **thu hồi quyền** hoặc trạng thái đăng xuất cần áp dụng ở tầng auth chỉ vì query màn hình đã đổi.

**Kiểm soát kết quả đến muộn là bài toán về tính hợp lệ và quyền**, không chỉ tối ưu hiệu năng.

## 17. Giám sát tải và điều chỉnh giới hạn

### 17.1. Đo trước khi tăng concurrency

Một bộ giới hạn tốt cần theo dõi:

| Chỉ số | Cách diễn giải |
| --- | --- |
| Active uploads / CPU jobs | Đang dùng bao nhiêu slot? |
| Queue depth / oldest age | Có backlog khiến thao tác quá cũ không? |
| P50/P95 latency | Phần lớn và nhóm chậm đang trải nghiệm thế nào? |
| Timeout / cancel / retry rate | Hệ thống có đang tự gây quá tải? |
| Peak RAM và số ảnh đang giải mã | Có nguy cơ bị OS thu hồi tiến trình không? |
| Stale callbacks bị loại | Có quá nhiều request dư do input thay đổi không? |
| DB lock wait, duplicate claim | Claim/transaction có tranh chấp không? |
| Battery/network consumption | Retry/polling có làm hao pin hoặc dữ liệu không? |

Thử nhiều cấu hình, ví dụ giả định `maxConcurrent = 1, 2, 3, 4` rồi so kết quả trên thiết bị thấp và cao cấp. Không công bố “4 luôn tối ưu” từ một máy hoặc một kiểu ảnh.

### 17.2. Giới hạn thích ứng và công bằng

Khi mạng chập chờn, tác vụ gửi file lớn có thể chiếm hết slot khiến request đăng nhập hoặc thao tác người dùng bị chậm. Có thể tách pool hoặc dùng mức ưu tiên có giới hạn để bảo đảm **tác vụ tương tác không bị đói tài nguyên**.

Nhưng ưu tiên quá mạnh lại khiến outbox cũ không bao giờ được gửi. Một chính sách hợp lý cân nhắc:

- Số slot cho việc foreground và background.
- Deadline, kích thước file, điều kiện mạng/pin.
- Thời gian chờ tối đa và thứ tự hợp lệ.
- Fairness giữa các documentIds hoặc người dùng.
- Giới hạn retry và backoff có jitter để tránh dồn request khi mạng phục hồi.

Không giả định `Semaphore` tự giải quyết công bằng/FIFO trong mọi runtime. Nếu fairness là cam kết sản phẩm, cần scheduler có chính sách tường minh và kiểm thử.

### 17.3. Những điều không nên đo bằng log nhạy cảm

Log có thể chứa `requestId`, `operationId` đã xử lý an toàn, generation, tài khoản dạng định danh ẩn, session ID, trạng thái job và thời gian. **Không log** token, toàn bộ ảnh, nội dung phiếu, mã khách hàng hay payload nhạy cảm. Trong sản phẩm thật, cần tuân thủ chính sách bảo vệ dữ liệu và retention.

## 18. Kiểm thử deterministic cho thứ tự và kết quả đến muộn

### 18.1. Vì sao sleep ngẫu nhiên là test yếu?

Kiểm thử kiểu “request A ngủ 1 giây, B ngủ 0,2 giây” có thể pass trên CI hôm nay và fail ngày mai vì scheduler/máy khác. Khi muốn kiểm soát **thứ tự hoàn tất**, dùng fake service với barrier/promise/deferred cho test chủ động giải phóng A/B.

### 18.2. Kotlin: giả lập hai request hoàn tất đảo thứ tự

Ví dụ phác họa dùng `CompletableDeferred`:

```kotlin
import kotlinx.coroutines.CompletableDeferred

class FakeSearchService : DocumentSearch {
    val requestedA = CompletableDeferred<Unit>()
    val requestedB = CompletableDeferred<Unit>()
    val resultA = CompletableDeferred<List<DocumentSummary>>()
    val resultB = CompletableDeferred<List<DocumentSummary>>()

    override suspend fun find(query: String): List<DocumentSummary> {
        return when (query) {
            "A" -> {
                requestedA.complete(Unit)
                resultA.await()
            }
            "B" -> {
                requestedB.complete(Unit)
                resultB.await()
            }
            else -> emptyList()
        }
    }
}
```

Trong unit test, với `runTest` và dispatcher test phù hợp, ta điều khiển chu trình:

1. Gọi `onQueryChanged("A")`, advance virtual time để debounce bắt đầu A.
2. Đợi `requestedA` (test scheduler/await phù hợp), sau đó đổi query thành B.
3. Advance để B bắt đầu, hoàn tất `resultB` với danh sách B.
4. Xác nhận UI hiển thị B.
5. Cố hoàn tất `resultA` sau đó; xác nhận UI **không** bị ghi đè.

**Lưu ý:** vì fake `Deferred.await()` hợp tác với cancellation, một collector A đã hủy có thể không bao giờ đọc kết quả A; để kiểm tra callback **không hỗ trợ cancel**, tạo một fake callback adapter khác cố tình trả A sau khi owner đã hủy. Như vậy mới thử được **generation guard** độc lập với cancellation.

### 18.3. Swift: test fake theo tín hiệu

Với Swift Concurrency/XCTest, fake service có thể giữ các `CheckedContinuation` được quản lý trong một actor test helper và cho test chủ động trả B trước A. Cần:

- Không resume cùng continuation hai lần.
- Có cleanup/cancellation để continuation không bị treo khi test thất bại.
- Kiểm tra kết quả màn hình trên `@MainActor` sau khi test đã điều khiển đúng các điểm suspend.
- Có một fake **cố tình trả về dù task đã cancel**, để chứng minh check generation.

Không tạo assertion dựa vào “sau 500 ms chắc chắn response xong” nếu có thể dùng tín hiệu hoàn thành và scheduler/continuation có kiểm soát.

### 18.4. Kiểm thử tính giới hạn song song

Tạo fake processor tăng `activeCount` lúc bắt đầu và giảm trong `finally/defer`, đồng thời ghi `peakActiveCount` bằng cấu trúc đồng bộ an toàn. Chỉ trả kết quả khi test cho phép. Khẳng định:

- Với `maxParallel = 3`, peak không vượt 3.
- Sau khi một job hoàn tất, một job chờ mới có thể bắt đầu.
- Khi lỗi/cancel, permit được giải phóng; test không treo.
- Đầu ra được trả theo **thứ tự input** nếu API hứa thứ tự đó.
- Không để 60 ảnh gốc cùng tồn tại trong bộ nhớ chỉ vì UI hiển thị 60 thumbnails.

### 18.5. Kiểm thử thứ tự giao dịch

Tạo fake server:

1. Nhận `CREATE doc-42`; giữ chưa ACK.
2. Xác minh worker **chưa** gửi `ADD_ITEM doc-42`.
3. ACK CREATE; xác minh ADD bắt đầu.
4. Giữ ADD, xác minh COMPLETE chưa gửi.
5. Đưa một operation của doc-43 vào outbox, xác minh có thể chạy song song nếu còn slot.
6. Tạo timeout sau khi server đã commit một operation; retry cùng idempotency key không tạo bản ghi mới.
7. Mô phỏng worker chết sau commit nhưng trước ACK local; kiểm tra khi restart có reconcile/retry an toàn.

Đây mới là bằng chứng **thứ tự nghiệp vụ**, khác với test kết quả thumbnails được sắp lại đúng vị trí.

## 19. Ma trận kiểm thử tổng hợp

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Tìm kiếm A rồi B, B hoàn tất trước A | Chỉ B được hiển thị; lỗi/loading A không phủ B. |
| Query thay đổi trong thời gian debounce | Kết quả query cũ bị loại ngay dù B chưa được gọi mạng. |
| Callback SDK A đến sau khi request đã cancel | Adapter/model bỏ A nếu generation/owner không hợp lệ. |
| Chuyển tài khoản A → B khi request đang chạy | Không hiển thị dữ liệu tài khoản cũ; auth/repository enforce scope. |
| SwiftUI scene đóng rồi callback đến | View không bị cập nhật trái owner; operation bền vẫn còn. |
| 60 ảnh được xử lý với giới hạn 3 | Peak active không quá 3; kết quả gallery đúng thứ tự chọn. |
| Một job decode lỗi giữa chừng | Có trạng thái lỗi rõ, permit/child tasks được dọn theo contract. |
| Queue có 32 slots, producer gửi nhanh hơn consumer | Producer chịu backpressure; không tăng queue vô hạn. |
| Camera phát 100 frame khi analyzer chậm | Áp backpressure/drop theo policy; không nhân đôi giao dịch khi quét. |
| Có ba lệnh CREATE → ADD → COMPLETE của một phiếu | Không dispatch lệnh sau trước khi dependency hợp lệ. |
| Hai phiếu độc lập | Có thể xử lý song song trong giới hạn chung. |
| Hai worker cùng claim một operation | Transaction/lease bảo vệ không xử lý trùng ngoài policy; idempotency vẫn có. |
| Timeout sau server commit | Retry cùng operation ID; kết quả được đối soát, không tạo phiếu thứ hai. |
| Server trả ACK cho revision cũ | Không đánh dấu phiên bản mới hơn là SYNCED sai. |
| Phiếu bị sửa bởi hai thiết bị | Version/conflict policy, không dựa thứ tự response tới UI. |
| Offline và process bị hệ thống chấm dứt | Phiếu/ảnh/outbox đã commit còn, chờ sync đúng state. |
| Android WorkManager hoặc iOS background task bị hoãn | Không báo synced khi chưa có ACK; retry theo điều kiện. |
| Quyền camera thay đổi khi scanner đang xử lý | Session dừng/kiểm tra lại, không nhận kết quả của phiên lỗi thời. |
| VoiceOver/TalkBack với spinner/lỗi | Trạng thái có text và nhãn phù hợp, không chỉ màu hoặc animation. |
| Build Release trên thiết bị thấp RAM | Peak memory/latency chấp nhận được, không có callback leak. |

### 19.1. Những gì một screenshot không chứng minh được

Screenshot đúng màu và đúng dữ liệu cuối cùng **không chứng minh** pipeline đã không chạy 100 tác vụ thừa, không nhận dữ liệu tài khoản khác hoặc không gửi lệnh COMPLETE trước CREATE. Cần trace, fake scheduler, instrument và kiểm thử quá trình giữa các mốc.

### 19.2. Khi lỗi chỉ xuất hiện trên thiết bị thật

Kiểm tra thêm:

- Main-thread hangs, frame drops, tài nguyên CPU/RAM và nhiệt độ khi xử lý ảnh.
- Thư viện SDK camera có callback thread/executor riêng hay không.
- Network loss, chuyển Wi-Fi/di động, timeout và server rate limits.
- App background/foreground, Android process recreation, iOS scene lifecycle.
- Kích thước cửa sổ, rotation, multitasking và accessibility khi thao tác đang chạy.
- Debug/Release, optimization và cấu hình logging/signing phù hợp.

Nếu chỉ thử trên emulator/simulator với mạng ổn định, nhiều race và giới hạn tài nguyên sẽ không lộ ra.

## 20. Tình huống xuyên suốt: 60 ảnh, hai phiếu và một callback cũ

### 20.1. Bối cảnh giả định

Ứng dụng kiểm kê chạy trên Android Compose và iOS SwiftUI. Người dùng:

1. Tìm `"kho A"`, rồi đổi sang `"kho B"`.
2. Chọn **60 ảnh** để tạo thumbnail và thêm vào phiếu `doc-42`.
3. Tạo phiếu `doc-42`, thêm ba dòng hàng rồi xác nhận hoàn tất khi mạng yếu.
4. Đồng thời một phiếu độc lập `doc-43` được gửi từ cùng outbox.
5. Đóng scanner S7 và mở scanner S8; kết quả S7 được SDK trả muộn.

Quy tắc giả định của bài:

- Tối đa **3 tác vụ chuẩn bị ảnh** cùng chạy cho lượt xử lý này.
- Gallery hiển thị ảnh theo **thứ tự người dùng chọn**.
- Search chỉ render kết quả phù hợp từ khóa và account/scene hiện hành.
- Operation thuộc cùng một phiếu phải tôn trọng **dependency/expected revision**; hai phiếu độc lập có thể chạy song song trong giới hạn.
- Mọi phiếu đã lưu phải tồn tại qua process death; chỉ server ACK mới đưa operation sang trạng thái được chấp nhận.
- Scanner chỉ nhận callback thuộc **session còn hiệu lực**.

Các con số **60 và 3** là dữ liệu học tập của tình huống, không phải giá trị tối ưu chung của Android/iOS.

### 20.2. Kiến trúc đề xuất

```mermaid
flowchart TD
    A["UI search + scene identity"] --> B["Debounce + generation guard"]
    B --> C["Search API/cache"]
    D["60 ảnh đầu vào"] --> E["Bounded thumbnail workers, N=3"]
    E --> F["Kết quả index theo input"]
    F --> G["User Save / use case"]
    H["Scanner S7/S8"] --> I["Session ID filter"]
    I --> G
    G --> J["Local DB + files + outbox transaction"]
    J --> K["Sync scheduler"]
    K --> L["Per-document dependencies"]
    L --> M["Bounded uploads"]
    M --> N["Server idempotency + revision + auth"]
    N -->|ACK/Conflict| J
    J --> O["UI observe pending/synced"]
```

### 20.3. Phân tích thất bại

| Lỗi QA | Sai ở đâu | Sửa tại lớp nào |
| --- | --- | --- |
| Kết quả “kho A” đè “kho B”. | Response cũ được render sau input mới. | Screen state holder: cancel + generation/owner check. |
| Máy hết RAM khi xử lý 60 ảnh. | Unbounded tasks và bitmap cùng sống. | Thumbnail pipeline: worker pool/limit, thumbnail streaming và cleanup. |
| Gallery đảo ảnh. | Kết quả từ task group lấy theo completion order. | Aggregator: giữ `index` của input. |
| COMPLETE tới backend trước ADD_ITEM. | Dependency không được enforce. | Outbox dispatcher và server version/precondition. |
| Hai lần gửi một operation tạo hai phiếu. | Không có idempotency khi timeout/retry. | Backend + operationId bền. |
| Đóng scanner S7 rồi S7 tạo bản ghi ở S8. | Callback không kiểm tra session. | SDK adapter: session token + state check. |
| Process chết thì phiếu pending biến mất. | Queue chỉ có RAM/Task. | Repository transaction DB/file/outbox. |

### 20.4. Tiêu chí nghiệm thu

| ID | Điều kiện đạt | Phép thử |
| --- | --- | --- |
| CO-01 | Tìm kiếm latest-wins. | Trả B trước A; render B. |
| CO-02 | Search scope không rò dữ liệu. | Logout/login giữa request; A không hiển thị ở B. |
| CO-03 | Giới hạn 3 thumbnail workers. | Fake đo `peakActive <= 3`. |
| CO-04 | Gallery giữ input order. | Cho ảnh 59 hoàn tất đầu tiên, ảnh 0 cuối cùng; thứ tự UI vẫn đúng. |
| CO-05 | Scanner không nhận callback cũ. | S7 đóng, S8 mở, phát callback S7. |
| CO-06 | Lệnh một phiếu theo dependency. | CREATE chưa ACK thì ADD/COMPLETE chưa gửi. |
| CO-07 | Phiếu độc lập không bị khóa toàn cục vô lý. | doc-43 chạy khi doc-42 đang đợi server, nếu còn slot và policy cho phép. |
| CO-08 | Outbox bền. | Lưu offline, tắt tiến trình, khởi động lại và kiểm tra operation. |
| CO-09 | Retry không tạo trùng. | Server commit rồi mất response; retry cùng operationId. |
| CO-10 | Trạng thái trung thực. | Chỉ SYNCED sau ACK đúng operation/revision. |
| CO-11 | Trợ năng và hiệu năng. | Font lớn, TalkBack/VoiceOver, trace trên thiết bị thấp RAM. |
| CO-12 | Bản phát hành thật. | Kiểm tra Android/iOS Release với SDK camera và mạng yếu. |

## 21. Bài tập thực hành

**Đề bài:** Một nhóm phát triển ứng dụng ghi nhận chứng từ vận chuyển trên Android/iOS. Nhân viên chọn 24 ảnh, tìm mã đơn hàng, tạo phiếu và gửi offline. Ứng dụng có camera SDK chỉ cung cấp callback, server hỗ trợ expected revision và idempotency key.

Các yêu cầu nghiệp vụ:

- Có thể chuẩn bị tối đa **4 ảnh cùng lúc** trên thiết bị theo cấu hình thử nghiệm; gallery phải giữ thứ tự chọn.
- Một phiếu phải được **CREATE → ATTACH_FILES → COMPLETE** đúng dependency. Các phiếu khác nhau có thể xử lý đồng thời.
- Kết quả tìm kiếm cũ không được hiển thị nếu input/account/scene đã đổi.
- Nếu người dùng đóng scanner, callback từ session trước phải bị loại.
- Khi không có mạng, phiếu và operation đã bấm Lưu phải được lưu bền; khi server từ chối, dữ liệu cần sửa không bị xóa.

### 21.1. Nhiệm vụ

1. Vẽ timeline A/B với request B đến trước A, chỉ ra **generation tăng ở thời điểm nào**, lúc cancel và điểm kiểm tra trước khi cập nhật UI.
2. Viết hàm Kotlin dùng `Semaphore(4)` và `awaitAll()` để chuẩn bị 24 ảnh; giải thích tác động nếu tạo 10.000 child jobs thay vì 24.
3. Viết hàm Swift dùng `withThrowingTaskGroup` giới hạn 4 child tasks và gắn `index` để kết quả đúng thứ tự input.
4. So sánh **Semaphore**, **Mutex**, **Channel**, **actor**, **transaction** và **idempotency**: công cụ nào giải quyết giới hạn tải, công cụ nào bảo vệ state/giao dịch?
5. Thiết kế schema outbox tối thiểu gồm `operationId`, `documentId`, `sequence`, `dependsOn`, `expectedRevision`, `status`, `retryAt`.
6. Vẽ dependency giữa CREATE, ba ATTACH_FILES độc lập và COMPLETE; cho biết lúc nào được chạy song song, lúc nào phải chờ ACK.
7. Thiết kế state machine cho camera session S1/S2 và viết điều kiện từ chối callback muộn.
8. Mô tả cách xử lý một POST đã commit tại server nhưng client timeout; giải thích vì sao `Task.cancel()` không rollback được POST.
9. Lập ít nhất mười ca kiểm thử có kiểm soát thứ tự, giới hạn 4, account change, worker chết, network offline, callback sau hủy và bản Release.

### 21.2. Gợi ý tự đối chiếu

- `awaitAll()` trên danh sách `Deferred` khôi phục **thứ tự input của danh sách**, còn task group Swift trả child results theo **completion order**; cần index khi tập hợp.
- `Semaphore(4)` giới hạn số job vào vùng xử lý, nhưng không tự bảo vệ outbox qua restart.
- Hàng đợi in-memory cần backpressure; hàng đợi nghiệp vụ cần DB transaction/outbox.
- Tìm kiếm dùng cancel + generation/account/scene check, **không chỉ so query**.
- CREATE, ATTACH_FILES và COMPLETE có dependency; upload file độc lập có thể song song sau CREATE nếu backend cho phép.
- Server phải enforce idempotency, quyền và expected revision; thứ tự delivery trên mạng không đáng tin để xác định kết quả nghiệp vụ.
- Một timeout sau server commit không được xem là “chưa tạo phiếu”; dùng operationId cũ để đối soát.
- Test bằng fake service điều khiển kết quả và số active jobs, tránh phụ thuộc sleep thực.

## 22. Checklist trước khi phát hành

- [ ] Đã phân biệt concurrency limit, thứ tự xử lý và kết quả lỗi thời thành ba trách nhiệm riêng.
- [ ] Mỗi pipeline có giới hạn số job hoạt động và chính sách queue/backpressure phù hợp với tài nguyên.
- [ ] Không materialize hàng chục nghìn job chờ permit nếu có giải pháp worker pool hữu hạn.
- [ ] Coroutine/Swift task không làm blocking I/O/CPU nặng trên main thread/MainActor.
- [ ] Kết quả thumbnails được gắn index nếu UI cần giữ input order.
- [ ] Tìm kiếm và kiểm tra async có cancellation, debounce và generation guard.
- [ ] Khi query, account, filter, scene hoặc route đổi, response cũ không được cập nhật UI hiện tại.
- [ ] Cancellation không bị nhầm với rollback của request/network hoặc transaction đã commit.
- [ ] Callback camera/SDK có owner và session token; dữ liệu đến muộn được xác minh trước khi áp dụng.
- [ ] Không dùng latest-wins/conflate cho các lệnh nghiệp vụ không được phép mất.
- [ ] Thứ tự nghiệp vụ được mô tả bằng dependency/sequence và được enforcement ở repository/backend.
- [ ] Có transaction/claim/lease cho outbox và cơ chế đối soát sau khi worker restart.
- [ ] Không giữ mutex in-memory xuyên network dài như cơ chế duy nhất bảo vệ giao dịch.
- [ ] Các thao tác cùng phiếu có version/ETag/optimistic concurrency phù hợp.
- [ ] Retry mang cùng idempotency key để không gây tác động lặp ngoài ý muốn.
- [ ] Đồng bộ offline không phụ thuộc ViewModel/Task/Channel chỉ sống trong RAM.
- [ ] Android WorkManager và iOS background APIs được dùng theo chính sách thực thi thực tế, không hứa chạy ngay.
- [ ] Lỗi server có thể sửa giữ nguyên nháp/file và trạng thái cần đối soát; không retry vô hạn.
- [ ] Có test deterministic cho A/B đảo thứ tự, callback không cancel và worker bị chấm dứt.
- [ ] Đã kiểm tra peak active jobs, memory, latency, fairness, battery và số retry trên thiết bị mục tiêu.
- [ ] UI pending/failed/synced có thông báo tiếp cận được với TalkBack/VoiceOver và không tiết lộ dữ liệu nhạy cảm.
- [ ] Đã thử cả Android/iOS Release với mạng yếu, background/foreground, đa scene và native SDK thực.

**Ghi nhớ:** **Kiểm soát song song** giúp ứng dụng không quá tải; **kiểm soát thứ tự** bảo vệ các thao tác phụ thuộc nhau; **loại kết quả đến muộn** bảo đảm màn hình không lùi về state đã lỗi thời. Chúng giải quyết những vấn đề khác nhau, nên phải kết hợp đúng công cụ: **Semaphore/worker pool cho tải, dependency và transaction cho nghiệp vụ, cancellation + generation cho UI, revision/idempotency cho server, outbox bền vững cho offline**. Một ứng dụng Android/iOS đáng tin cậy không chỉ hoàn tất công việc nhanh, mà còn phải hoàn tất **đúng việc, đúng phiên, đúng thứ tự và không mất dữ liệu khi tiến trình bị dừng**.


