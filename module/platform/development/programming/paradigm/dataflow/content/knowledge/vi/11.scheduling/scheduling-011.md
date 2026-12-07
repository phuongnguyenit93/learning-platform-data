# Xử lý phụ thuộc tài nguyên ngoài đồ thị dữ liệu

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt **phụ thuộc dữ liệu** với **phụ thuộc tài nguyên** trong một đồ thị dataflow.
- Nhận diện tài nguyên hữu hạn như CPU, GPU, bộ nhớ, connection pool, file lock, worker và quota của dịch vụ ngoài.
- Mô hình hóa sức chứa, số lượng tài nguyên mỗi task cần và điều kiện để nhiều task được chạy đồng thời.
- Thiết kế scheduler có xét tài nguyên, admission control, semaphore, pool, giới hạn concurrency và rate limit.
- Phát hiện deadlock, starvation, priority inversion và thread starvation do giữ tài nguyên khi chờ I/O.
- Xây dựng quy tắc acquire/release an toàn trong các pipeline bất đồng bộ dùng `CompletableFuture`.
- Phân biệt giới hạn tài nguyên trong một tiến trình với giới hạn dùng chung trên nhiều replica.
- Theo dõi thời gian chờ, mức sử dụng và tình trạng cạn tài nguyên để điều chỉnh lịch thực thi.

Trong **Dataflow Programming**, đồ thị biểu diễn cách giá trị được tạo ra và truyền giữa các task. Tuy nhiên, một task có đủ dữ liệu đầu vào vẫn có thể chưa chạy được vì **tài nguyên nó cần đang được task khác sử dụng**. Ví dụ, hai nhánh xử lý có thể độc lập về dữ liệu nhưng cùng cần một GPU, cùng lấy kết nối từ một database pool hoặc cùng gọi một API có quota giới hạn.

Đây là **phụ thuộc tài nguyên ngoài đồ thị dữ liệu**. Nó không nhất thiết tạo ra một cạnh truyền giá trị giữa hai task, nhưng vẫn giới hạn tập task được phép chạy đồng thời. Scheduler cần xét cả quan hệ dữ liệu lẫn sức chứa tài nguyên để tránh quá tải, chờ đợi kéo dài và deadlock.

## 1. Phụ thuộc dữ liệu và phụ thuộc tài nguyên

Xét một pipeline xử lý đơn hàng:

```mermaid
flowchart LR
    IN["Order"] --> VALID["Validate"]
    VALID --> PRICE["Calculate price"]
    VALID --> RISK["Risk score"]
    PRICE --> JOIN["Build decision"]
    RISK --> JOIN
    JOIN --> SAVE["Persist"]
```

`Calculate price` và `Risk score` cùng nhận kết quả từ `Validate`, nhưng không cần kết quả của nhau. Vì vậy, chúng có thể chạy đồng thời về mặt dữ liệu. Giả sử cả hai đều cần một GPU duy nhất để thực hiện inference; GPU chỉ cho phép một tác vụ độc quyền tại một thời điểm. Lúc này scheduler phải cho một task chạy và giữ task còn lại trong hàng đợi tài nguyên.

| Loại phụ thuộc | Câu hỏi | Ví dụ | Cách giải quyết |
| --- | --- | --- | --- |
| **Data dependency** | Task có cần giá trị do task khác tạo ra không? | `Build decision` cần kết quả giá và rủi ro | Cạnh dữ liệu, token, future hoặc dependency counter |
| **Resource dependency** | Task có cần tài nguyên đang bị task khác chiếm dụng không? | Hai task cùng cần một GPU hoặc một connection | Resource manager, semaphore, lock, pool, quota |
| **Control dependency** | Task có được phép chạy theo điều kiện hoặc quyết định trước đó không? | Chỉ gửi email sau khi đơn được duyệt | Guard, route, trạng thái workflow |

Một cạnh dữ liệu `A → B` có nghĩa đầu ra của A cần cho B. Ngược lại, nếu A và B cùng cần một tài nguyên độc quyền, điều đó **không có nghĩa B cần giá trị do A tạo ra**. Scheduler chỉ cần đảm bảo chúng không sử dụng tài nguyên xung đột cùng lúc.

### 1.1. Task ready nhưng chưa được cấp tài nguyên

Một task có thể đi qua các trạng thái:

1. **Waiting for data:** còn thiếu token hoặc kết quả từ dependency.
2. **Data-ready:** mọi đầu vào bắt buộc đã có.
3. **Waiting for resource:** đã đủ dữ liệu nhưng chưa lấy được tài nguyên.
4. **Runnable/queued:** dữ liệu và tài nguyên đã sẵn sàng hoặc đã được cấp theo cơ chế scheduler.
5. **Running:** đang thực thi và giữ tài nguyên.
6. **Completed/failed/cancelled:** kết thúc, sau đó giải phóng tài nguyên theo hợp đồng.

```mermaid
stateDiagram-v2
    [*] --> WaitingData
    WaitingData --> DataReady: Dependencies completed
    DataReady --> WaitingResource: Resource unavailable
    WaitingResource --> Runnable: Resource granted
    DataReady --> Runnable: No extra resource needed
    Runnable --> Running: Worker scheduled
    Running --> Completed: Success and release
    Running --> Failed: Error and release
    Running --> Cancelled: Cancellation and cleanup
```

Không nên gộp `WaitingData` và `WaitingResource` thành một trạng thái chờ chung nếu cần chẩn đoán hiệu năng. Tăng worker không giải quyết được một task đang thiếu kết nối database; tăng số connection cũng không giúp task chưa nhận đủ token đầu vào.

## 2. Các loại tài nguyên và sức chứa

Tài nguyên ngoài đồ thị có nhiều dạng. Một scheduler cần hiểu tài nguyên nào có thể chia sẻ, tài nguyên nào cần độc quyền và tài nguyên nào bị giới hạn theo thời gian.

| Tài nguyên | Mô hình sức chứa thường gặp | Ví dụ |
| --- | --- | --- |
| CPU worker | Số slot thực thi đồng thời | Pool 8 worker cho tác vụ CPU-bound |
| GPU hoặc thiết bị tăng tốc | Số thiết bị, stream hoặc dung lượng VRAM | Một GPU chỉ chạy tối đa một batch lớn |
| Database connection | Số lease/kết nối đồng thời | Pool 20 connection |
| File hoặc vùng dữ liệu | Exclusive lock hoặc read/write lock | Nhiều reader, một writer |
| Bộ nhớ | Dung lượng byte khả dụng | Task cần 2 GiB heap/native memory |
| API bên ngoài | Concurrent request hoặc quota theo thời gian | Tối đa 10 request đang chạy hoặc 500 request/phút |
| Worker chuyên dụng | Số worker có capability cụ thể | Chỉ worker có model đã nạp mới chạy task |
| License/slot nghiệp vụ | Số lượt sử dụng được cấp | Tối đa 3 phiên xử lý song song |

### 2.1. Tài nguyên độc quyền và tài nguyên có nhiều slot

Với tài nguyên độc quyền, chỉ một task có thể giữ tại một thời điểm, tương đương sức chứa `1`. Ví dụ một file cần ghi tuần tự hoặc một thiết bị không hỗ trợ truy cập đồng thời.

Với pool có `C` slot, tối đa `C` task được giữ một slot cùng lúc. Ví dụ connection pool có 20 connection có thể phục vụ tối đa 20 lease đồng thời, nhưng không có nghĩa database chắc chắn xử lý hiệu quả 20 truy vấn nặng cùng lúc.

Với tài nguyên đo bằng dung lượng, task có thể cần một lượng khác nhau. Nếu bộ nhớ dành cho tác vụ là 8 GiB và task A/B lần lượt cần 3 GiB và 4 GiB, hai task có thể cùng chạy nếu tổng nhu cầu và phần overhead không vượt dung lượng khả dụng.

### 2.2. Mô hình sức chứa

Gọi:

- `C_r`: sức chứa của tài nguyên `r`.
- `d_{i,r}`: lượng tài nguyên `r` mà task `i` cần khi đang chạy.
- `x_i(t)`: bằng 1 nếu task `i` đang giữ tài nguyên tại thời điểm `t`, ngược lại bằng 0.

Điều kiện không vượt sức chứa:

\[
\sum_i d_{i,r}x_i(t) \le C_r
\]

Ví dụ, GPU có 16 GiB VRAM khả dụng. Task A cần 6 GiB, B cần 5 GiB, C cần 7 GiB. A và B có thể chạy đồng thời (11 GiB), nhưng A+B+C cần 18 GiB nên không được xếp chạy đồng thời theo giới hạn này.

Đây là mô hình đơn giản. Tài nguyên thực tế có thể không chia được thành slot đồng nhất: một task cần GPU cụ thể, một task cần CPU có instruction set riêng, hoặc một task cần vùng nhớ liên tục. Khi đó scheduler cần xét **loại tài nguyên và khả năng tương thích**, không chỉ cộng số lượng.

### 2.3. Concurrency limit khác rate limit

Hai giới hạn thường bị nhầm:

- **Concurrency limit:** giới hạn số yêu cầu đang hoạt động cùng lúc. Ví dụ tối đa 10 request đang chờ phản hồi.
- **Rate limit:** giới hạn số yêu cầu được bắt đầu trong một khoảng thời gian. Ví dụ tối đa 100 request mỗi giây.

Semaphore thường phù hợp để giới hạn concurrency. Token bucket hoặc leaky bucket phù hợp để giới hạn tốc độ theo thời gian. Một API có thể cần cả hai: không quá 10 request đồng thời và không quá 100 request/giây.

## 3. Vì sao scheduler phải biết tài nguyên?

Nếu scheduler chỉ xét dependency dữ liệu, nó có thể đưa quá nhiều task ready vào cùng một tài nguyên:

```mermaid
flowchart TD
    READY["100 task đã data-ready"] --> SCHED["Scheduler chỉ xét dependency"]
    SCHED --> GPU["GPU capacity = 2"]
    GPU --> OVER["Quá nhiều task tranh chấp"]
```

Hậu quả có thể là:

- Nhiều task cùng tranh một pool, tạo queue chờ dài và timeout.
- Hệ điều hành phải chuyển ngữ cảnh liên tục, giảm thông lượng CPU.
- GPU hết VRAM, task thất bại hoặc runtime phải thu hồi bộ nhớ.
- Database bị quá tải vì số truy vấn đồng thời vượt năng lực.
- API bên ngoài từ chối request hoặc áp dụng throttling.
- Nhiều task giữ lock trong thời gian dài, làm các nhánh khác không tiến triển.

Scheduler có xét tài nguyên cần quyết định **task nào được admission vào giai đoạn chạy**, chứ không chỉ task nào đã đủ dữ liệu.

### 3.1. Resource-aware readiness

Một điều kiện đơn giản để task `i` được dispatch:

\[
Ready(i) = DataReady(i) \land ResourceAvailable(i)
\]

Với task cần nhiều tài nguyên, scheduler phải kiểm tra toàn bộ yêu cầu trước khi cấp quyền chạy. Ví dụ một task cần một GPU slot và hai connection database; nếu chỉ cấp GPU rồi đợi connection trong lúc vẫn giữ GPU, nó có thể gây lãng phí hoặc tạo chu trình chờ.

Một nguyên tắc thường hữu ích là **chỉ lấy tài nguyên càng gần thời điểm sử dụng càng tốt và trả ngay sau lần dùng cuối**. Tránh giữ connection, lock hoặc GPU slot trong khi chờ một dependency dữ liệu không liên quan.

### 3.2. Không cấp phát vượt khả năng

Scheduler có thể dùng admission control:

1. Task hoàn tất dependency và chuyển sang data-ready.
2. Scheduler đọc resource demand của task.
3. Nếu đủ tài nguyên, cấp slot/lease rồi dispatch.
4. Nếu thiếu, giữ task trong resource queue theo policy.
5. Khi task khác release, đánh thức các task đang chờ phù hợp.

Nếu một task cần nhiều tài nguyên cùng lúc, nên có cơ chế cấp phát nguyên tử hoặc một thứ tự acquire nhất quán. Cấp từng tài nguyên rồi chờ tài nguyên tiếp theo có thể tạo deadlock.

## 4. Resource-aware scheduling

Scheduler có thể quản lý nhiều hàng đợi theo loại tài nguyên:

```mermaid
flowchart TD
    DATA["Data-ready tasks"] --> CLASSIFY["Phân loại resource demand"]
    CLASSIFY --> CPUQ["CPU queue"]
    CLASSIFY --> IOQ["I/O queue"]
    CLASSIFY --> GPUQ["GPU queue"]
    CPUQ --> CPU["CPU worker pool"]
    IOQ --> IO["I/O executor / connection pool"]
    GPUQ --> GPU["GPU scheduler"]
    CPU --> RELEASE["Release / completion"]
    IO --> RELEASE
    GPU --> RELEASE
```

Việc phân loại giúp task CPU không bị chặn bởi một nhóm tác vụ I/O đang chờ lâu. Mỗi queue có thể có giới hạn và policy riêng.

### 4.1. Chính sách dispatch

| Chính sách | Cách hoạt động | Khi hữu ích | Rủi ro |
| --- | --- | --- | --- |
| FIFO per resource | Task chờ lâu được xét trước | Tải tương đối đồng đều | Task cần tài nguyên lớn có thể chặn task nhỏ phía sau |
| Fit-first | Chọn task vừa với tài nguyên đang trống | Giảm phân mảnh hoặc tăng utilization | Task cần nhiều tài nguyên có thể chờ lâu |
| Priority-aware | Xét ưu tiên và deadline | Workflow quan trọng hoặc có SLA | Starvation của task ưu tiên thấp |
| Fair sharing | Chia quota giữa tenant/nhóm | Hệ thống nhiều người dùng | Có thể giảm utilization tức thời |
| Backfill | Chạy task nhỏ phù hợp trong lúc task lớn chờ, miễn không phá lịch đã cam kết | Cluster/HPC scheduler | Cần ước lượng tài nguyên và thời lượng đáng tin cậy |

Ví dụ: GPU có 8 GiB trống. Task A cần 10 GiB, task B cần 2 GiB. Fit-first có thể chạy B trong lúc A chờ; nhưng nếu B liên tục đến, A có thể starvation. Có thể kết hợp aging hoặc reservation để bảo đảm A cuối cùng được cấp tài nguyên.

### 4.2. Tách executor theo loại công việc

Một cách thực dụng trong Java là dùng executor riêng cho CPU-bound và I/O-bound:

- CPU pool có số worker gần với số lõi xử lý khả dụng, điều chỉnh theo benchmark.
- I/O pool hoặc API async phù hợp với số kết nối và quota dịch vụ.
- Tác vụ blocking không nên chiếm hết worker của pool đang cần chạy callback để giải phóng tài nguyên.
- Task GPU nên đi qua scheduler/queue chuyên biệt nếu thiết bị có giới hạn bộ nhớ hoặc khả năng chạy song song riêng.

Chỉ tách executor không tự giải quyết resource contention. Nếu có nhiều executor cùng gọi một API, vẫn cần một giới hạn chung cho API đó.

## 5. Semaphore, lock và resource pool

Các cơ chế phổ biến để biểu diễn tài nguyên hữu hạn trong một tiến trình:

| Cơ chế | Dùng cho | Hợp đồng cần giữ |
| --- | --- | --- |
| `Semaphore` | Giới hạn số task cùng giữ một loại slot | Mỗi lần acquire phải có một release tương ứng |
| `ReentrantLock` | Bảo vệ vùng trạng thái mutable hoặc tài nguyên độc quyền | Unlock trong `finally`, không giữ lock khi chờ I/O lâu |
| `ReadWriteLock` | Nhiều reader hoặc một writer | Writer không bị starvation theo policy cần thiết |
| Connection pool | Quản lý kết nối tái sử dụng | Trả connection sau khi transaction/query hoàn tất |
| Bounded queue | Giới hạn số công việc chờ | Có overflow/admission policy rõ ràng |
| Rate limiter | Giới hạn tốc độ yêu cầu | Xác định burst, refill và phạm vi quota |

### 5.1. Semaphore như số permit

Semaphore với `C` permit biểu diễn tối đa `C` tác vụ được giữ quyền đồng thời:

```text
Semaphore(3)

Task A acquire -> còn 2 permit
Task B acquire -> còn 1 permit
Task C acquire -> còn 0 permit
Task D acquire -> phải chờ

Task B release -> có 1 permit
Task D có thể được cấp quyền
```

Semaphore không nhất thiết sở hữu tài nguyên vật lý. Nó là cơ chế phối hợp để các task tuân thủ một giới hạn đã thống nhất. Nếu một phần code khác truy cập API mà không dùng semaphore chung, giới hạn đó không còn bảo đảm.

### 5.2. Acquire và release đúng vòng đời

Mẫu đồng bộ cơ bản:

```java
semaphore.acquire();
try {
    callResource();
} finally {
    semaphore.release();
}
```

`finally` bảo đảm permit được trả lại cả khi thao tác ném exception. Nếu acquire bị interrupt trước khi thành công, không được release permit mà task chưa lấy. Với nhiều tài nguyên, cần xác định rõ task đã acquire được những gì để chỉ release đúng phần đã sở hữu.

### 5.3. Resource pool

Pool quản lý những đối tượng có chi phí tạo cao như database connection, buffer hoặc session. Task mượn một đối tượng, sử dụng trong một khoảng thời gian, rồi trả lại pool.

```mermaid
flowchart LR
    TASK["Task cần DB"] --> BORROW["Borrow connection"]
    BORROW --> QUERY["Execute query / transaction"]
    QUERY --> CLOSE["Close / return to pool"]
    CLOSE --> POOL["Connection pool"]
```

Trong nhiều thư viện Java, `Connection.close()` trên connection lấy từ pool thường trả connection về pool thay vì đóng socket vật lý. Nhưng phải tuân thủ hợp đồng của pool và driver; không giữ connection trong lúc chờ tác vụ không liên quan, không chia sẻ một connection cho nhiều task đồng thời nếu driver/transaction không cho phép.

## 6. Deadlock do phụ thuộc tài nguyên

Deadlock xảy ra khi các task chờ nhau theo một chu trình và không task nào có thể tiếp tục để giải phóng tài nguyên.

Ví dụ:

- Task A giữ connection DB, sau đó chờ lock L.
- Task B giữ lock L, sau đó chờ connection DB.

```mermaid
flowchart LR
    A["Task A giữ DB connection"] -->|"chờ lock L"| L["Lock L đang do B giữ"]
    B["Task B giữ lock L"] -->|"chờ DB connection"| DB["DB connection đang do A giữ"]
```

A không thể lấy L trước khi B release; B không thể lấy connection trước khi A release. Nếu cả hai tiếp tục giữ tài nguyên đang có, hệ thống bị deadlock.

### 6.1. Bốn điều kiện Coffman

Deadlock có thể hình thành khi đồng thời tồn tại bốn điều kiện:

1. **Mutual exclusion:** ít nhất một tài nguyên không thể được nhiều task dùng đồng thời.
2. **Hold and wait:** task đang giữ tài nguyên lại chờ thêm tài nguyên khác.
3. **No preemption:** tài nguyên không thể bị lấy cưỡng bức khỏi task đang giữ theo cơ chế hiện tại.
4. **Circular wait:** có chu trình task A chờ tài nguyên của B, B chờ tài nguyên của C, và cuối cùng quay lại A.

Phá vỡ ít nhất một điều kiện có thể ngăn một dạng deadlock. Trong ứng dụng, cách phổ biến là **thống nhất thứ tự acquire**, giảm hold-and-wait và dùng timeout/try-lock có xử lý phục hồi.

### 6.2. Các biện pháp phòng tránh

- **Global lock ordering:** luôn acquire tài nguyên theo thứ tự cố định, ví dụ DB connection trước lock L, hoặc ngược lại trên toàn hệ thống.
- **Acquire all-or-nothing:** yêu cầu scheduler cấp đồng thời toàn bộ bộ tài nguyên cần thiết; nếu không đủ thì chờ mà chưa giữ phần nào.
- **Giữ tài nguyên trong thời gian ngắn:** không giữ lock/connection khi chờ future, user input hoặc dịch vụ khác.
- **Timeout và try-acquire:** nếu không lấy được trong thời hạn, hủy/rollback và thử lại theo backoff phù hợp.
- **Tách giai đoạn:** đọc dữ liệu, giải phóng connection, tính toán, rồi mở transaction ngắn để ghi kết quả.
- **Giới hạn phạm vi lock:** lock theo key hoặc partition khi nghiệp vụ cho phép, thay vì một lock toàn cục.

Timeout giúp task thoát khỏi chờ vô hạn, nhưng không tự làm giao dịch trở nên an toàn. Nếu task đã thực hiện một side effect trước timeout, cần rollback, compensation hoặc idempotency.

## 7. Starvation, priority inversion và thread starvation

### 7.1. Starvation tài nguyên

Starvation xảy ra khi một task liên tục không được cấp tài nguyên vì task khác được ưu tiên hoặc liên tục chiếm slot. Ví dụ, pool có 4 slot nhưng task ngắn liên tục đến và được cấp trước một task dài cần một slot trong thời gian dài.

Biện pháp có thể gồm:

- FIFO hoặc aging trong hàng đợi chờ.
- Quota/fairness theo tenant hoặc workflow.
- Reservation cho task đã chờ lâu.
- Giới hạn số task cùng tenant được in-flight.
- Chọn batch và thời lượng lease phù hợp để task không giữ tài nguyên quá lâu.

### 7.2. Priority inversion

Priority inversion xảy ra khi task ưu tiên cao phải chờ một lock do task ưu tiên thấp đang giữ, trong khi task ưu tiên trung bình liên tục chiếm CPU khiến task thấp không có cơ hội chạy để release lock.

Một số hệ thống thời gian thực dùng **priority inheritance**: tạm nâng ưu tiên task đang giữ lock lên gần mức của task đang chờ, để nó có thể hoàn tất và nhả lock. Đây là tính năng phụ thuộc scheduler/lock implementation, không phải mọi runtime đều hỗ trợ.

### 7.3. Thread starvation do blocking

Một lỗi phổ biến với future:

1. Tất cả thread trong executor đều chạy task đang chờ `Semaphore.acquire()`.
2. Task đang giữ permit cần callback được xếp vào chính executor đó để hoàn tất và release permit.
3. Không còn thread rảnh để chạy callback.
4. Các task chờ permit không tiến triển dù tài nguyên có thể được giải phóng nếu callback được chạy.

Đây là **thread starvation/deadlock do cách dùng executor**, không nhất thiết là deadlock của tài nguyên bên ngoài. Tránh chặn toàn bộ worker bằng cách tách executor, giới hạn số task được submit, dùng API bất đồng bộ thực sự hoặc quản lý permit không blocking.

## 8. Java: giới hạn số request dùng chung tài nguyên

Ví dụ sau mô phỏng nhiều task gọi một dịch vụ ngoài. `Semaphore(4)` giới hạn tối đa bốn request đang ở trong vùng sử dụng dịch vụ. Các task chạy trên I/O executor riêng; permit được release trong `finally`.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;

public class ResourceAwareDataflow {
    static <T> T withPermit(Semaphore permits, Callable<T> action) {
        boolean acquired = false;
        try {
            permits.acquire();
            acquired = true;
            return action.call();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new CompletionException(e);
        } catch (Exception e) {
            throw new CompletionException(e);
        } finally {
            if (acquired) {
                permits.release();
            }
        }
    }

    static String callPartner(String requestId) throws Exception {
        // Mo phong I/O; trong ung dung that goi HTTP client.
        Thread.sleep(100);
        return "response-for-" + requestId;
    }

    public static void main(String[] args) {
        Semaphore partnerSlots = new Semaphore(4, true);
        ExecutorService ioPool = Executors.newFixedThreadPool(8);
        List<CompletableFuture<String>> tasks = new ArrayList<>();

        try {
            for (int i = 1; i <= 20; i++) {
                String requestId = "R-" + i;
                CompletableFuture<String> task = CompletableFuture.supplyAsync(
                    () -> withPermit(partnerSlots,
                        () -> callPartner(requestId)), ioPool);
                tasks.add(task);
            }

            CompletableFuture.allOf(
                tasks.toArray(CompletableFuture[]::new)
            ).join();

            tasks.forEach(task -> System.out.println(task.join()));
        } finally {
            ioPool.shutdown();
        }
    }
}
```

Lưu thành `ResourceAwareDataflow.java` và chạy với JDK 17 trở lên:

```bash
javac ResourceAwareDataflow.java
java ResourceAwareDataflow
```

Điểm chính:

1. Có 20 task nhưng chỉ tối đa 4 task giữ permit trong vùng gọi dịch vụ tại cùng thời điểm.
2. `Semaphore(4, true)` yêu cầu chế độ fairness cho các thread đang chờ permit; fairness có chi phí và không bảo đảm thứ tự hoàn tất request.
3. `finally` trả permit cả khi thao tác lỗi.
4. `InterruptedException` được xử lý bằng cách khôi phục interrupt flag; task kết thúc bất thường.
5. Pool 8 thread lớn hơn số permit 4 để một số thread có thể chờ. Trong hệ thống thật, không nên tạo số lượng task chờ không giới hạn; cần bounded executor/admission control.

**Giới hạn quan trọng:** semaphore này chỉ giới hạn các task trong **một JVM dùng chung chính semaphore đó**. Nếu ứng dụng chạy 5 replica, mỗi replica có semaphore 4 thì tổng số request vẫn có thể lên đến 20. Muốn giới hạn quota toàn hệ thống cần một cơ chế phối hợp chung hoặc phân bổ quota cho từng replica.

## 9. Rate limiter và quota theo thời gian

Semaphore giới hạn số request đồng thời, không giới hạn chính xác số request được bắt đầu mỗi giây. Nếu API cho phép 100 request/giây nhưng request hoàn tất rất nhanh, một semaphore có 10 permit vẫn có thể cho phép vượt quota theo thời gian.

### 9.1. Token bucket

Token bucket có:

- Sức chứa tối đa `B` token.
- Tốc độ nạp `r` token/giây.
- Mỗi request tiêu thụ một hoặc nhiều token.
- Nếu bucket chưa đủ token, request phải chờ hoặc bị từ chối.

```mermaid
flowchart LR
    REFILL["Refill r tokens/s"] --> BUCKET["Token bucket capacity B"]
    REQUEST["New request"] --> CHECK{"Có token?"}
    BUCKET --> CHECK
    CHECK -->|"Có"| SEND["Cho phép gửi"]
    CHECK -->|"Không"| WAIT["Wait / reject"]
    SEND --> CONSUME["Consume token"]
    CONSUME --> BUCKET
```

Token bucket cho phép burst tối đa theo lượng token đã tích lũy, đồng thời giới hạn tốc độ trung bình dài hạn. Nó khác với semaphore ở chỗ token đại diện **quyền bắt đầu request theo quota thời gian**, không phải slot giữ trong suốt thời gian request chạy.

### 9.2. Kết hợp concurrency và rate limit

Một API có thể yêu cầu đồng thời:

- Tối đa 8 request đang chạy.
- Tối đa 100 request mỗi giây.
- Timeout 2 giây cho từng request.

Trình tự hợp lý là kiểm tra rate permission trước khi bắt đầu request, sau đó lấy concurrency permit ngay trước vùng sử dụng tài nguyên và release khi request kết thúc. Nếu lấy permit rồi chờ lâu để được rate permission, task đang giữ slot mà không làm việc hữu ích.

Thứ tự thực tế còn tùy API client và scheduler. Cần tránh việc chờ hai loại quota theo hai thứ tự khác nhau ở các nhánh, vì điều đó có thể tạo hold-and-wait.

## 10. Tài nguyên dùng chung trên nhiều tiến trình

Một `Semaphore` trong Java chỉ phối hợp các thread dùng cùng instance. Trong môi trường nhiều container hoặc replica, mỗi process có bộ đếm riêng. Điều này không bảo đảm quota toàn cục.

Các cách triển khai giới hạn phân tán:

- **Centralized rate limiter:** một dịch vụ cấp quyền hoặc token theo quota chung.
- **Distributed semaphore/lease:** kho phối hợp chung lưu số lease đang hoạt động.
- **Quota partitioning:** chia ngân sách tổng thành quota nhỏ cho từng replica; cần điều chỉnh khi scale in/out.
- **Broker/queue concurrency:** chỉ cho phép một số consumer/worker nhận việc đồng thời theo cấu hình cluster.
- **Database/advisory lock:** dùng khóa hoặc transaction để phối hợp một số tài nguyên dùng chung, nếu phù hợp tải và semantics.

### 10.1. Lease, timeout và fencing token

Một distributed lease có thể hết hạn nếu client chết mà không release. Khi lease hết hạn, một worker khác có thể được cấp quyền. Nhưng worker cũ có thể vẫn chạy do pause dài hoặc mất kết nối rồi phục hồi. Nếu nó tiếp tục ghi dữ liệu, hai worker có thể cùng hành động như thể đang sở hữu tài nguyên.

Một cơ chế **fencing token** dùng số thế hệ tăng dần cho mỗi lease. Resource/sink từ chối thao tác có token cũ hơn token đã chấp nhận, giúp ngăn chủ sở hữu cũ ghi đè sau khi lease mới được cấp. Fencing chỉ hiệu quả nếu tài nguyên đích kiểm tra token; chỉ đặt TTL trong distributed lock không tự bảo đảm an toàn.

### 10.2. Không dùng lock phân tán cho mọi vấn đề

Lock phân tán thêm network round-trip, failure mode, lease expiry và yêu cầu phục hồi. Nếu có thể partition dữ liệu theo key, single-writer per partition hoặc queue có thứ tự có thể đơn giản hơn. Chỉ dùng distributed lock khi thật sự cần loại trừ lẫn nhau trên tài nguyên dùng chung và đã xác định rõ hành vi khi client mất kết nối.

## 11. Tối ưu lịch khi nhiều task tranh tài nguyên

Khi task có nhu cầu tài nguyên khác nhau, scheduler có thể cần giải bài toán **resource-constrained scheduling**: chọn tập task chạy đồng thời sao cho không vượt capacity và vẫn đáp ứng mục tiêu latency/throughput/fairness.

### 11.1. Ví dụ lựa chọn tập task

GPU có 12 GiB VRAM trống. Các task ready:

| Task | VRAM cần | Thời lượng ước lượng | Priority |
| --- | ---: | ---: | --- |
| A | 8 GiB | 40 ms | Cao |
| B | 4 GiB | 20 ms | Trung bình |
| C | 6 GiB | 30 ms | Cao |
| D | 2 GiB | 10 ms | Thấp |

Một số lựa chọn:

- A+B dùng đúng 12 GiB, có thể chạy đồng thời.
- C+D dùng 8 GiB, có thể chạy đồng thời.
- A+C cần 14 GiB, vượt capacity.
- A+D dùng 10 GiB, để lại 2 GiB nhưng có thể phù hợp nếu B chưa đủ điều kiện.

Nếu scheduler chỉ chọn task priority cao nhất, A và C có thể cạnh tranh nhưng không thể cùng chạy. Nếu scheduler chọn fit-first, B+D có thể được chạy trước, nhưng A có nguy cơ chờ lâu. Cần kết hợp priority, aging, reservation và mục tiêu utilization.

### 11.2. Head-of-line blocking do yêu cầu tài nguyên lớn

Một task đầu queue cần 12 GiB VRAM trong khi hiện chỉ có 8 GiB trống. Các task nhỏ hơn phía sau chỉ cần 2 GiB. Nếu scheduler bắt buộc FIFO tuyệt đối, tài nguyên còn trống có thể bị bỏ phí trong lúc task lớn chờ. Nếu cho phép backfill, task nhỏ có thể chạy trước, nhưng phải bảo đảm không phá reservation hoặc deadline của task lớn.

### 11.3. Giải phóng tài nguyên càng sớm càng tốt

Nếu task có nhiều giai đoạn:

```text
Acquire DB connection -> read rows -> release connection
                         |
                         v
                       CPU transform
                         |
                         v
Acquire DB connection -> write result -> release connection
```

Tách thời gian giữ connection khỏi thời gian CPU transform giúp pool phục vụ nhiều task hơn. Tuy nhiên, nếu yêu cầu transaction nhất quán trên toàn bộ giai đoạn, không thể tùy ý đóng transaction giữa chừng; cần chọn isolation/transaction boundary phù hợp nghiệp vụ.

## 12. Quan sát tài nguyên và kiểm thử

Một scheduler resource-aware cần đo cả **thời gian task chờ dữ liệu**, **thời gian chờ tài nguyên** và **thời gian thực thi**.

| Metric | Câu hỏi |
| --- | --- |
| `resource_capacity{resource}` | Tổng sức chứa được cấu hình là bao nhiêu? |
| `resource_in_use{resource}` | Có bao nhiêu slot/byte đang được sử dụng? |
| `resource_waiters{resource}` | Có bao nhiêu task đang chờ? |
| `resource_wait_seconds{resource}` | Task phải chờ tài nguyên bao lâu? |
| `resource_hold_seconds{resource}` | Task giữ tài nguyên trong bao lâu? |
| `resource_acquire_timeout_total` | Bao nhiêu lần acquire timeout? |
| `resource_pool_exhausted_total` | Pool đã cạn bao nhiêu lần? |
| `task_ready_queue_depth` | Có bao nhiêu task đã đủ dữ liệu nhưng chưa chạy? |
| `task_blocked_by_dependency` | Có bao nhiêu task còn thiếu dữ liệu? |
| `task_blocked_by_resource` | Có bao nhiêu task chỉ còn chờ tài nguyên? |
| `resource_deadlock_suspected` | Có chu trình chờ hoặc thời gian chờ bất thường không? |

Đây là tên metric minh họa. Không nên gắn `requestId` hoặc `taskId` duy nhất làm label có cardinality cao; ID cụ thể nên nằm trong log/trace. Với tài nguyên dùng chung, nên có dashboard theo pool, loại task, tenant và worker.

### 12.1. Các tình huống cần kiểm thử

1. **Capacity boundary:** số task đồng thời không bao giờ vượt capacity đã khai báo.
2. **Release on failure:** task ném exception vẫn trả permit/connection/lock.
3. **Cancellation:** task bị hủy trong lúc chờ hoặc đang giữ tài nguyên không làm leak permit.
4. **Timeout:** acquire timeout dẫn tới trạng thái lỗi/ retry phù hợp và không release tài nguyên chưa lấy.
5. **Deadlock scenario:** thử thứ tự acquire khác nhau và xác nhận lock ordering ngăn chu trình.
6. **Slow consumer:** queue và resource waiters không tăng vô hạn.
7. **Fairness:** task/tenant chờ lâu không bị starvation vô hạn.
8. **Multi-replica:** giới hạn tổng vẫn đúng khi chạy nhiều process, nếu quota là toàn cục.
9. **Resource recovery:** worker chết, lease hết hạn hoặc pool reconnect không làm hai chủ sở hữu cùng ghi.

## 13. Quy trình thiết kế phụ thuộc tài nguyên

1. **Liệt kê tài nguyên:** CPU, memory, GPU, connection, file, API quota, license và worker chuyên dụng.
2. **Định nghĩa capacity:** slot, byte, concurrent request, rate/time hoặc loại thiết bị.
3. **Gắn demand cho task:** task cần bao nhiêu và trong giai đoạn nào.
4. **Tách data readiness khỏi resource readiness:** biết task đang chờ token hay đang chờ tài nguyên.
5. **Chọn cơ chế quản lý:** semaphore, lock, pool, rate limiter, queue hoặc scheduler tập trung.
6. **Đặt acquisition boundary:** lấy tài nguyên sát lúc sử dụng và release ngay sau lần dùng cuối.
7. **Phòng deadlock:** thứ tự acquire cố định, tránh hold-and-wait, timeout và cleanup.
8. **Đặt fairness/admission policy:** FIFO, priority, aging, quota tenant và bounded queue.
9. **Kiểm tra phạm vi:** giới hạn áp dụng trong thread, JVM, host hay toàn cluster.
10. **Đo tải thật:** wait time, hold time, utilization, throughput, timeout và pool exhaustion.

## 14. Bài tập thực hành

### Bài 1: phân loại dependency

Một DAG có task `A` và `B` không phụ thuộc dữ liệu vào nhau. Cả hai cần cùng một GPU độc quyền để chạy inference.

1. Có cạnh dữ liệu giữa A và B không?
2. Vì sao scheduler vẫn không được chạy A và B cùng lúc?
3. Nên biểu diễn ràng buộc này bằng cơ chế nào?

### Bài 2: tính capacity

Một worker host có 12 GiB memory dành cho batch task. Các task ready:

| Task | Memory demand |
| --- | ---: |
| A | 5 GiB |
| B | 4 GiB |
| C | 6 GiB |
| D | 2 GiB |

1. Những cặp nào có thể chạy đồng thời nếu chỉ xét memory?
2. Vì sao không thể chạy A, C và D cùng lúc?
3. Nếu C đã chờ lâu, scheduler có thể dùng policy nào để tránh starvation khi A/B/D liên tục đến?

### Bài 3: deadlock

Task A lấy connection DB rồi chờ lock L. Task B lấy lock L rồi chờ connection DB.

1. Những điều kiện Coffman nào đang xuất hiện?
2. Đề xuất hai cách phá chu trình chờ.
3. Vì sao chỉ thêm timeout mà không xử lý side effect vẫn có thể gây lỗi nghiệp vụ?

### Bài 4: semaphore và rate limit

Một API cho phép tối đa 5 request đồng thời và 60 request mỗi giây.

1. Semaphore nên có bao nhiêu permit để giới hạn concurrency?
2. Semaphore có bảo đảm giới hạn 60 request/giây không?
3. Cần thêm cơ chế nào và vì sao?

### Bài 5: nhiều replica

Một ứng dụng chạy 4 replica. Mỗi replica có `Semaphore(3)` để bảo vệ API đối tác.

1. Tổng số request đồng thời tối đa mà các semaphore cục bộ cho phép là bao nhiêu?
2. Nếu API chỉ cho phép 8 request đồng thời trên toàn hệ thống, cấu hình hiện tại có bảo đảm không?
3. Nêu hai cách thiết kế giới hạn toàn cục.

### Đáp án tham khảo

- **Bài 1:** Không có cạnh dữ liệu vì A không cần output của B và ngược lại. Nhưng GPU có capacity 1 nên chỉ một task được giữ thiết bị tại một thời điểm. Có thể dùng GPU scheduler, semaphore một permit hoặc resource manager có queue.
- **Bài 2:** Mọi cặp đều phù hợp vì cặp lớn nhất A+C cần `5+6=11 GiB`. Trong các nhóm ba task, A+B+D cần `11 GiB` và B+C+D cần `12 GiB`, nên đều vừa capacity; A+C+D cần `13 GiB` và A+B+C cần `15 GiB`, nên không thể chạy đồng thời. Nếu C chờ lâu, dùng aging/reservation để tránh task nhỏ đến liên tục làm C starvation.
- **Bài 3:** Có mutual exclusion, hold-and-wait, no preemption và circular wait. Có thể thống nhất thứ tự acquire (DB trước L ở mọi task), hoặc acquire all-or-nothing/ tách transaction để không giữ DB khi chờ L. Timeout có thể làm task thử lại sau khi đã ghi một side effect; cần rollback, compensation hoặc idempotency.
- **Bài 4:** Dùng semaphore 5 permit cho tối đa 5 request đồng thời. Semaphore không giới hạn tốc độ bắt đầu request theo giây. Cần token bucket/rate limiter với refill tương ứng 60 token/giây và burst capacity theo hợp đồng API.
- **Bài 5:** Tổng cộng tối đa 12 request đồng thời nếu cả bốn replica dùng giới hạn riêng. Điều đó không bảo đảm quota toàn cục 8. Có thể dùng distributed semaphore/rate limiter chung hoặc chia quota tối đa 2 request cho mỗi replica (cần điều chỉnh khi số replica thay đổi và chấp nhận phân bổ không linh hoạt).

## Tổng kết

Phụ thuộc dữ liệu quyết định **khi nào task có đủ giá trị để chạy**; phụ thuộc tài nguyên quyết định **task có thể sử dụng CPU, GPU, connection, lock hoặc quota hay không**. Scheduler cần xét cả hai để không dispatch vượt capacity. Semaphore, lock, pool và rate limiter là các công cụ khác nhau cho các dạng giới hạn khác nhau; chúng chỉ an toàn khi acquire/release đúng vòng đời và được dùng thống nhất trong phạm vi cần bảo vệ. Deadlock, starvation, priority inversion và thread starvation thường xuất hiện khi task giữ tài nguyên quá lâu hoặc chờ nhiều tài nguyên theo thứ tự không nhất quán. Với hệ thống phân tán, giới hạn cục bộ không thay thế quota toàn cục. Thiết kế resource-aware scheduling tốt cần đo thời gian chờ/giữ tài nguyên, đặt giới hạn rõ và phối hợp với backpressure, fairness cùng chính sách phục hồi lỗi.
