# Lập lịch tĩnh và lập lịch động

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích **lập lịch (scheduling)** trong dataflow và phân biệt thời điểm một task đủ điều kiện chạy với thời điểm scheduler thực sự cấp tài nguyên cho nó.
- So sánh **lập lịch tĩnh (static scheduling)** và **lập lịch động (dynamic scheduling)** về thông tin cần biết trước, chi phí điều phối, khả năng thích ứng và khả năng dự đoán.
- Xây dựng lịch tĩnh cho đồ thị phụ thuộc hoặc mạng Synchronous Dataflow (SDF), sử dụng repetition vector, thứ tự topo và giới hạn tài nguyên.
- Mô tả ready queue, dependency tracking, priority, critical path, fairness và work stealing trong scheduler động.
- Phân tích tác động của lịch đến throughput, latency, bộ nhớ, tính công bằng và tiến triển mà không nhầm lịch thực thi với kết quả logic.
- Hiểu mô hình lai: lập lịch trước phần đồ thị có cấu trúc ổn định và lập lịch động tại các vùng có điều kiện hoặc thời gian xử lý biến động.
- Hiện thực ví dụ Java với `CompletableFuture` và executor, đồng thời nhận diện những gì API giao cho runtime quyết định.

Trong **Dataflow Programming**, các tác vụ được nối với nhau bằng quan hệ phụ thuộc. Một task chỉ có thể chạy khi dữ liệu đầu vào cần thiết đã sẵn sàng, nhưng **đủ điều kiện chạy không có nghĩa là được chạy ngay**. Scheduler quyết định task nào nhận CPU, thread, kết nối hoặc tài nguyên khác, và quyết định đó ảnh hưởng đến thời gian hoàn tất, mức sử dụng tài nguyên và độ ổn định của pipeline.

Hai cách tổ chức phổ biến là **lập lịch tĩnh**, trong đó thứ tự hoặc cách phân công task được xác định trước khi thực thi, và **lập lịch động**, trong đó runtime liên tục quan sát trạng thái hiện tại rồi chọn task sẵn sàng. Không có cách nào tốt nhất cho mọi đồ thị: lựa chọn phụ thuộc vào việc ta biết trước cấu trúc, tốc độ token, thời gian xử lý và tài nguyên đến mức nào.

## 1. Lập lịch nằm ở đâu trong dataflow?

Xét một pipeline xử lý đơn hàng:

```mermaid
flowchart LR
    IN["Nhận đơn"] --> VALID["Xác thực"]
    VALID --> PRICE["Tính giá"]
    VALID --> RISK["Chấm điểm rủi ro"]
    PRICE --> JOIN["Tạo quyết định"]
    RISK --> JOIN
    JOIN --> SAVE["Lưu kết quả"]
```

Sau khi `Xác thực` hoàn tất, `Tính giá` và `Chấm điểm rủi ro` đều đủ điều kiện chạy. Scheduler có thể:

- Chạy `Tính giá` trước, sau đó chạy `Chấm điểm rủi ro`.
- Chạy hai nhánh đồng thời trên hai worker.
- Ưu tiên `Chấm điểm rủi ro` nếu nhánh đó thường chậm hơn.
- Chạy nhánh cần I/O trên executor riêng, giữ worker CPU cho phép tính.

Trong các trường hợp trên, quan hệ phụ thuộc vẫn là một: `Tạo quyết định` phải chờ cả hai nhánh. Scheduler chọn **lịch thực thi** bên trong những ràng buộc ấy.

### 1.1. Các trạng thái của một task

Một runtime thường cần phân biệt các trạng thái sau:

| Trạng thái | Ý nghĩa |
| --- | --- |
| **Blocked / waiting for dependency** | Còn thiếu kết quả hoặc token từ một phụ thuộc bắt buộc |
| **Ready** | Đã đủ dữ liệu và điều kiện để chạy |
| **Queued** | Đã được đưa vào hàng đợi chờ tài nguyên thực thi |
| **Running** | Đang sử dụng worker hoặc tài nguyên |
| **Completed** | Đã tạo kết quả thành công |
| **Failed / cancelled** | Kết thúc do lỗi hoặc bị hủy |

Một số runtime gộp `Ready` và `Queued`, nhưng về mặt khái niệm chúng khác nhau: task có thể sẵn sàng mà chưa được scheduler chọn. Khi task hoàn tất, runtime cập nhật trạng thái phụ thuộc; những task mới đủ điều kiện sẽ được đưa vào tập ready.

```mermaid
stateDiagram-v2
    [*] --> Waiting
    Waiting --> Ready: Dependencies completed
    Ready --> Queued: Scheduler enqueues
    Queued --> Running: Worker available
    Running --> Completed: Success
    Running --> Failed: Error
    Running --> Cancelled: Cancellation
    Failed --> [*]
    Completed --> [*]
    Cancelled --> [*]
```

### 1.2. Scheduling khác dependency resolution

**Dependency resolution** xác định task đã có đủ đầu vào chưa. **Scheduling** quyết định khi nào và ở đâu task đó được thực thi. Nếu một task đang chờ kết quả từ database, việc tăng số CPU worker chưa chắc giúp task sẵn sàng nhanh hơn. Ngược lại, nếu có hàng nghìn task ready nhưng chỉ có bốn worker, vấn đề nằm ở năng lực và chính sách lập lịch.

## 2. Lập lịch tĩnh

**Static scheduling** xác định trước một lịch hoặc một phần quan trọng của lịch dựa trên thông tin có sẵn về đồ thị và tài nguyên. Thông tin có thể gồm:

- Topology của đồ thị và các cạnh phụ thuộc.
- Số lần actor firing hoặc production/consumption rate.
- Số worker, loại tài nguyên và giới hạn đồng thời.
- Thời gian thực thi ước lượng hoặc thời gian WCET trong hệ thống thời gian thực.
- Dung lượng buffer và yêu cầu deadline.

Lịch sau đó được runtime thực thi theo kế hoạch đã lập. Trong trường hợp đơn giản, lịch có thể là một chuỗi actor; trong trường hợp song song, lịch còn có thể chỉ định **task nào chạy trên processor nào và tại khoảng thời gian nào**.

### 2.1. Ví dụ lịch tĩnh cho DAG

Với đồ thị đơn hàng ở trên, giả sử cấu trúc và số task cố định. Một thứ tự topo hợp lệ là:

```text
Nhận đơn -> Xác thực -> Tính giá -> Chấm điểm rủi ro
         -> Tạo quyết định -> Lưu kết quả
```

Đây là lịch tuần tự hợp lệ. Một lịch song song có thể mô tả bằng các bước:

```text
Giai đoạn 1: Nhận đơn
Giai đoạn 2: Xác thực
Giai đoạn 3: Tính giá  ||  Chấm điểm rủi ro
Giai đoạn 4: Tạo quyết định
Giai đoạn 5: Lưu kết quả
```

```mermaid
flowchart TB
    S1["Giai đoạn 1: Nhận đơn"] --> S2["Giai đoạn 2: Xác thực"]
    S2 --> S3["Giai đoạn 3: Tính giá"]
    S2 --> S4["Giai đoạn 3: Chấm điểm"]
    S3 --> S5["Giai đoạn 4: Quyết định"]
    S4 --> S5
    S5 --> S6["Giai đoạn 5: Lưu"]
```

Lịch tĩnh có thể chỉ ra hai nhánh cùng giai đoạn, nhưng runtime vẫn cần tài nguyên để chạy chúng đồng thời. Nếu chỉ có một worker, chúng sẽ chạy lần lượt theo một thứ tự hợp lệ.

### 2.2. Lịch tĩnh cho Synchronous Dataflow

Với SDF, mỗi actor tiêu thụ và sản xuất số token cố định mỗi lần firing. Ta có thể tính **repetition vector** từ các phương trình cân bằng, rồi xây dựng lịch thực hiện đủ số lần firing của mỗi actor trong một chu kỳ.

Ví dụ:

```mermaid
flowchart LR
    A["A: produce 2"] -->|"A-B"| B["B: consume 3, produce 2"]
    B -->|"B-C"| C["C: consume 1"]
```

Phương trình cân bằng:

\[
2q_A=3q_B,\qquad 2q_B=q_C
\]

Repetition vector nguyên dương nhỏ nhất:

\[
q=(q_A,q_B,q_C)=(3,2,4)
\]

Một lịch tuần hoàn hợp lệ:

```text
A, A, B, C, C, A, B, C, C
```

Lịch có thể được xác minh trước khi triển khai: mỗi firing phải đủ token đầu vào; mỗi actor chạy đúng số lần; marking cuối trở về marking đầu. Với topology và rate cố định, runtime có thể lặp lại chuỗi firing này mà không cần quyết định lại actor nào sẵn sàng ở từng bước.

### 2.3. Ưu điểm và giới hạn

| Ưu điểm | Giới hạn |
| --- | --- |
| Chi phí điều phối lúc chạy thấp hơn vì lịch đã được tính | Cần biết trước topology/rate và những ràng buộc quan trọng |
| Có thể dự đoán số lần firing và buffer peak | Khó thích ứng khi nhánh điều kiện hoặc dữ liệu đến thay đổi |
| Dễ phân tích deadline và tài nguyên trong hệ thống ổn định | Thời gian thực tế có thể lệch nếu I/O hoặc execution time biến động |
| Có thể tối ưu lịch cho locality, memory hoặc critical path | Lập lịch và tái lập lịch khi topology đổi có thể tốn chi phí |
| Hỗ trợ triển khai có kiểm chứng trước | Một task lỗi hoặc chậm có thể làm các bước sau chờ theo kế hoạch |

Static scheduling đặc biệt phù hợp với pipeline xử lý tín hiệu, đồ thị SDF, workflow có cấu trúc cố định và hệ thống cần khả năng dự đoán cao. Nó kém thuận lợi hơn khi số lượng task và quan hệ phụ thuộc chỉ được biết trong lúc chạy.

## 3. Lập lịch động

**Dynamic scheduling** để runtime chọn task dựa trên trạng thái hiện tại. Khi một task hoàn tất, scheduler cập nhật dependency, đưa các task mới ready vào queue và chọn task tiếp theo theo chính sách.

```mermaid
flowchart TD
    DONE["Task hoàn tất"] --> UPDATE["Cập nhật dependency counters"]
    UPDATE --> READY["Tìm task mới ready"]
    READY --> QUEUE["Ready queue"]
    QUEUE --> SELECT["Scheduler chọn task"]
    SELECT --> WORKER["Worker thực thi"]
    WORKER --> DONE
```

Một task có thể trở nên ready sớm hoặc muộn tùy thời gian thực thi và dữ liệu đến. Scheduler không nhất thiết biết trước toàn bộ thứ tự task.

### 3.1. Ready queue và dependency counter

Một cách triển khai phổ biến cho DAG:

1. Mỗi task lưu số dependency chưa hoàn tất (`pendingDependencies`).
2. Task có counter bằng 0 được đưa vào ready queue.
3. Worker lấy task từ queue và thực thi.
4. Khi task hoàn tất, runtime giảm counter của từng successor.
5. Successor nào vừa về 0 được đưa vào ready queue.
6. Lặp đến khi hoàn tất, lỗi hoặc hủy toàn workflow.

Queue có thể là FIFO, priority queue hoặc nhiều queue cục bộ theo worker. Cách chọn task quyết định latency, fairness và khả năng giữ worker bận.

### 3.2. Các chính sách lựa chọn task

| Chính sách | Ý tưởng | Lợi ích | Đánh đổi |
| --- | --- | --- | --- |
| **FIFO** | Task ready trước được lấy trước | Đơn giản, dễ hiểu | Không ưu tiên task trên critical path |
| **Priority-based** | Task có độ ưu tiên cao chạy trước | Phục vụ deadline/luồng quan trọng | Task ưu tiên thấp có thể bị starvation |
| **Shortest-job-first** | Ưu tiên task có thời gian ước lượng ngắn | Có thể giảm thời gian chờ trung bình | Cần ước lượng; task dài có thể chờ lâu |
| **Critical-path-first** | Ưu tiên task có ảnh hưởng lớn đến thời gian hoàn tất cuối | Có thể giảm makespan | Cần phân tích DAG và thời lượng ước lượng |
| **Round-robin** | Luân phiên giữa nhóm hoặc luồng công việc | Tăng fairness giữa nhóm | Không nhất thiết tối ưu throughput |
| **Work stealing** | Worker rảnh lấy task từ queue worker khác | Cân bằng tải khi task phân bố không đều | Có overhead đồng bộ và di chuyển task |

Không có policy nào tối ưu mọi chỉ tiêu. Ví dụ, ưu tiên task ngắn có thể giảm latency trung bình nhưng làm task dài chờ lâu; ưu tiên critical path có thể tăng throughput của workflow lớn nhưng giảm fairness giữa workflow.

### 3.3. Work stealing

Trong scheduler work-stealing, mỗi worker có thể có một queue cục bộ. Worker thường lấy task từ queue của mình; khi hết việc, nó tìm cách lấy task từ worker khác.

```mermaid
flowchart LR
    subgraph W1["Worker 1"]
        Q1["Local queue: A, B"]
    end
    subgraph W2["Worker 2"]
        Q2["Local queue: C"]
    end
    subgraph W3["Worker 3"]
        Q3["Local queue: empty"]
    end
    Q3 -.->|"steal task"| Q1
```

Worker 3 có thể lấy một task từ queue của Worker 1 thay vì ngồi rảnh. Điều này hữu ích khi một nhánh tạo nhiều task con còn nhánh khác ít việc. Tuy nhiên, task có thể phải di chuyển giữa worker, mất locality cache hoặc cần đồng bộ queue. Một số runtime như `ForkJoinPool` của Java sử dụng kỹ thuật work-stealing; hành vi cụ thể phụ thuộc implementation và cách task được tạo.

## 4. So sánh lập lịch tĩnh và động

| Tiêu chí | Static scheduling | Dynamic scheduling |
| --- | --- | --- |
| Thời điểm quyết định | Trước khi chạy hoặc trước chu kỳ | Trong khi chạy |
| Thông tin cần biết | Topology, rates, tài nguyên, ước lượng thời gian | Trạng thái hiện tại, dependency, ready queue và tài nguyên hiện có |
| Cấu trúc đồ thị | Thường cố định hoặc biến đổi ít | Có thể phát sinh theo dữ liệu/điều kiện |
| Chi phí runtime | Thường thấp hơn | Có chi phí queue, đồng bộ, chọn task |
| Khả năng thích ứng | Hạn chế nếu môi trường thay đổi | Linh hoạt hơn trước độ trễ và dữ liệu bất định |
| Dự đoán buffer/thời gian | Thuận lợi khi giả định ổn định | Cần đo/ước lượng runtime, khó dự đoán chính xác hơn |
| Ví dụ | Lịch SDF tuần hoàn, pipeline cố định | Task DAG tạo theo request, actor sẵn sàng theo token |

**Một điểm cần phân biệt:** đồ thị được khai báo tĩnh không có nghĩa scheduler phải tĩnh. Một DAG có topology cố định vẫn có thể được runtime lập lịch động khi các task hoàn tất theo thời gian khác nhau. Ngược lại, một workflow có các giai đoạn động có thể dùng lịch tĩnh bên trong từng giai đoạn có cấu trúc ổn định.

## 5. Lập lịch lai

Trong thực tế, nhiều hệ thống kết hợp hai phương pháp:

- Dùng phân tích tĩnh cho phần topology và rate đã biết.
- Dùng scheduler động để phản ứng với thời gian hoàn tất, tài nguyên và dữ liệu thực tế.
- Giữ một số vùng có lịch tĩnh bên trong, nhưng quyết định thời điểm khởi chạy vùng đó theo runtime.

```mermaid
flowchart LR
    INPUT["Input"] --> STATIC1["Static stage: parse/normalize"]
    STATIC1 --> DYNAMIC{"Dynamic route"}
    DYNAMIC -->|"Type A"| A["Dynamic tasks A"]
    DYNAMIC -->|"Type B"| B["Dynamic tasks B"]
    A --> STATIC2["Static stage: aggregate"]
    B --> STATIC2
    STATIC2 --> OUT["Output"]
```

Ví dụ, hệ thống video có thể dùng lịch tĩnh cho pipeline giải mã và lọc frame với rate cố định, nhưng dùng lập lịch động để phân phối các tác vụ nhận dạng đến worker theo tải GPU hiện tại. Khi một frame không có đối tượng cần nhận dạng, nhánh đó có thể không tạo task; scheduler động không cần dành trước một firing cho nhánh rỗng.

### 5.1. Khi nào nên dùng cách nào?

| Tình huống | Hướng phù hợp |
| --- | --- |
| Rate token cố định, topology ổn định | Static schedule hoặc lịch SDF |
| Workflow có số bước cố định nhưng thời gian I/O biến động | DAG tĩnh với scheduler động |
| Số task phụ thuộc payload hoặc nhánh điều kiện | Dynamic scheduling |
| Hệ thống thời gian thực có WCET và deadline rõ | Static/partitioned scheduling sau phân tích tài nguyên |
| Pipeline có vùng ổn định và vùng bất định | Hybrid scheduling |
| Tác vụ CPU không đều và nhiều worker | Dynamic scheduling với work stealing hoặc queue cân bằng tải |

## 6. Critical path, throughput và latency

Lập lịch không chỉ là chọn task tiếp theo. Nó có thể thay đổi thời gian hoàn tất toàn workflow.

Giả sử đồ thị:

```mermaid
flowchart LR
    A["A: 2 ms"] --> B["B: 8 ms"]
    A --> C["C: 3 ms"]
    B --> D["D: 2 ms"]
    C --> D
```

Sau A, B và C độc lập. Nếu đủ worker, B và C có thể chạy đồng thời. D phải chờ cả hai. Bỏ qua overhead:

- Nhánh A-B-D: `2 + 8 + 2 = 12 ms`.
- Nhánh A-C-D: `2 + 3 + 2 = 7 ms`.
- Đường găng là A-B-D, dài 12 ms.

Giảm thời gian C từ 3 ms xuống 1 ms không làm thời gian hoàn tất cuối giảm trong ví dụ này, vì C không nằm trên đường găng. Tăng ưu tiên B hoặc giảm thời gian B có thể tác động trực tiếp hơn.

### 6.1. Ước lượng thời gian hoàn tất sớm nhất

Với task `v` có thời lượng `d(v)` và tập tiền nhiệm `pred(v)`, thời điểm hoàn tất sớm nhất trong mô hình không giới hạn tài nguyên có thể tính:

\[
EFT(v)=d(v)+\max_{u\in pred(v)} EFT(u)
\]

Nếu không có tiền nhiệm, `EFT(v)=d(v)`. Công thức này giả định các nhánh độc lập có thể chạy song song và không có tranh chấp worker. Khi số worker hữu hạn, thời gian thực tế còn phụ thuộc lịch phân công và queue.

### 6.2. Makespan và throughput

- **Makespan:** thời gian từ lúc workflow bắt đầu đến khi task cuối cùng hoàn tất.
- **Latency:** thời gian một request/phần tử đi qua pipeline.
- **Throughput:** số request/phần tử hoàn tất trong một đơn vị thời gian.
- **Utilization:** tỷ lệ thời gian tài nguyên bận làm việc hữu ích.

Tối ưu một chỉ tiêu có thể làm xấu chỉ tiêu khác. Gom nhiều phần tử thành batch có thể tăng throughput nhưng làm request đầu tiên chờ lâu hơn. Ưu tiên task nhỏ có thể giảm latency trung bình nhưng khiến một workflow lớn kéo dài.

## 7. Fairness, starvation và giới hạn tài nguyên

Scheduler phải cân bằng hiệu quả với quyền được thực thi của các luồng công việc.

### 7.1. Fairness và starvation

**Fairness** là mức độ scheduler chia cơ hội thực thi giữa các task, workflow hoặc tenant. **Starvation** xảy ra khi task luôn bị trì hoãn vì task khác liên tục được ưu tiên.

Ví dụ, nếu queue luôn chọn task priority cao nhất và nguồn ưu tiên liên tục phát task mới, task priority thấp có thể không bao giờ chạy. Có thể giảm rủi ro bằng aging (tăng ưu tiên theo thời gian chờ), quota theo tenant, weighted fair queueing hoặc giới hạn số task ưu tiên cao đang chạy.

### 7.2. CPU-bound và I/O-bound

| Loại tác vụ | Đặc điểm | Cách lập lịch thường cân nhắc |
| --- | --- | --- |
| CPU-bound | Dùng CPU liên tục để tính toán | Worker pool gần với số CPU khả dụng, đo contention |
| I/O-bound | Phần lớn thời gian chờ mạng/đĩa/dịch vụ ngoài | Có thể dùng concurrency cao hơn nhưng phải giới hạn socket, quota và in-flight tasks |
| Blocking task | Giữ thread trong khi chờ | Tách executor hoặc dùng API bất đồng bộ phù hợp |
| GPU-bound | Chờ thiết bị/queue GPU và bộ nhớ thiết bị | Lập lịch theo năng lực GPU, memory và batch |

Không nên đưa một tác vụ blocking dài vào cùng pool nhỏ với các task CPU ngắn nếu nó có thể chiếm hết worker. Tách executor hoặc chuyển sang API non-blocking có thể giúp, nhưng cũng cần giới hạn tổng số công việc đang chờ.

### 7.3. Giới hạn concurrency và queue

Một scheduler động không nên nhận vô hạn task rồi giữ tất cả trong RAM. Cần:

- Bounded queue hoặc admission control để từ chối/điều tiết khi quá tải.
- Giới hạn số task in-flight theo dịch vụ hoặc partition.
- Timeout và cancellation để giải phóng tác vụ không còn cần thiết.
- Backpressure từ downstream khi năng lực xử lý không theo kịp.
- Quota theo tenant/nhóm để một nguồn không chiếm toàn bộ worker.

Nếu producer tạo 2.000 task/giây còn hệ thống chỉ hoàn tất 1.200 task/giây, backlog tăng khoảng 800 task/giây nếu không có điều tiết, lưu bền hoặc giảm tải. Thay đổi policy scheduler không thể bù mãi cho thiếu năng lực xử lý.

## 8. Java: DAG phụ thuộc tĩnh với scheduler runtime

Ví dụ sau khai báo trước một DAG gồm hai nhánh tính toán độc lập và một bước kết hợp. Cấu trúc phụ thuộc được biết trước, nhưng executor quyết định thời điểm thực thi từng callback.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class StaticDagDynamicRuntime {
    record Quote(long subtotalCents, boolean lowRisk) {}

    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(3);
        try {
            CompletableFuture<Integer> input =
                CompletableFuture.completedFuture(12);

            CompletableFuture<Long> price = input.thenApplyAsync(
                quantity -> quantity * 2_500L, pool);

            CompletableFuture<Boolean> risk = input.thenApplyAsync(
                quantity -> quantity < 100, pool);

            CompletableFuture<Quote> quote = price.thenCombineAsync(
                risk, Quote::new, pool);

            System.out.println(quote.join());
        } finally {
            pool.shutdown();
        }
    }
}
```

Chạy với JDK 17 trở lên:

```bash
javac StaticDagDynamicRuntime.java
java StaticDagDynamicRuntime
```

Kết quả:

```text
Quote[subtotalCents=30000, lowRisk=true]
```

Điểm cần chú ý:

1. Đồ thị phụ thuộc được khai báo trước: `input → price`, `input → risk`, rồi `price + risk → quote`.
2. `price` và `risk` có thể chạy đồng thời nếu executor có worker rảnh.
3. `thenCombineAsync` chỉ chạy khi cả hai future hoàn tất thành công.
4. Đây là **DAG tĩnh được thực thi bởi runtime scheduler**, không phải static schedule theo nghĩa chuỗi firing đã được cố định trước.
5. `CompletableFuture` không cam kết thứ tự hoàn tất giữa hai nhánh; hàm tính thuần giúp kết quả logic không phụ thuộc nhánh nào chạy trước.

## 9. Java: tạo nhánh động theo dữ liệu

Khi topology phụ thuộc vào payload, ta có thể tạo nhánh trong lúc chạy bằng `thenCompose`:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class DynamicBranchDemo {
    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<Integer> result =
                CompletableFuture.supplyAsync(() -> 7, pool)
                    .thenComposeAsync(value -> {
                        if (value % 2 == 0) {
                            return CompletableFuture.supplyAsync(
                                () -> value * 2, pool);
                        }
                        return CompletableFuture.supplyAsync(
                            () -> value * 3, pool);
                    }, pool);

            System.out.println(result.join()); // 21
        } finally {
            pool.shutdown();
        }
    }
}
```

Ở đây chỉ sau khi có giá trị `7`, chương trình mới chọn nhánh nhân 3. Nếu đầu vào là số chẵn, nhánh nhân 2 được tạo. Đây là một dạng **điều khiển topology theo dữ liệu**; runtime không thể lập lịch toàn bộ nhánh trước khi biết payload.

`thenComposeAsync` làm phẳng future được trả về từ callback thành một future kết quả. Ví dụ chỉ minh họa lựa chọn nhánh; hệ thống thực tế còn cần xử lý lỗi, timeout, cancellation và giới hạn số nhánh được tạo. Nếu một request có thể sinh hàng nghìn task con, cần admission control và bounded concurrency.

## 10. Các lỗi thường gặp khi thiết kế scheduler

| Lỗi | Hậu quả | Hướng xử lý |
| --- | --- | --- |
| Coi task ready là task đang chạy | Đánh giá sai năng lực và latency | Đo riêng ready queue, running và blocked |
| Chọn lịch tĩnh khi rate phụ thuộc payload | Lịch không phản ánh số firing thực tế | Dùng dynamic hoặc hybrid scheduling |
| Cho mọi task vào một queue không giới hạn | Backlog và bộ nhớ tăng không kiểm soát | Bounded queue, admission control, backpressure |
| Ưu tiên tuyệt đối một nhóm | Nhóm khác starvation | Aging, quota, fairness policy |
| Chạy blocking I/O trên pool CPU nhỏ | Worker bị giữ, task CPU không có chỗ chạy | Tách pool hoặc dùng I/O non-blocking |
| Tạo quá nhiều task con | Overhead điều phối vượt lợi ích song song | Batch, giới hạn fan-out/concurrency |
| Tối ưu từng task ngắn mà bỏ qua critical path | Makespan không giảm | Ưu tiên task ảnh hưởng thời gian hoàn tất cuối |
| Giả định scheduler quyết định kết quả logic | Race và phụ thuộc thứ tự khó phát hiện | Giữ dependency rõ, hàm thuần, state có khóa/thứ tự |
| Không xử lý task lỗi/hủy | Successor chờ mãi hoặc state rò rỉ | Quy định failure propagation và cleanup |

## 11. Quy trình chọn và kiểm chứng chiến lược lập lịch

1. **Mô tả topology:** task, dependency, nhánh điều kiện, vòng lặp và các điểm I/O.
2. **Đánh giá tính biết trước:** rate, số task, thời gian thực thi và tài nguyên có cố định hay không.
3. **Xác định mục tiêu:** makespan, latency, throughput, buffer, deadline hay fairness.
4. **Chọn static, dynamic hoặc hybrid:** dựa trên cấu trúc và mức độ biến động.
5. **Đặt giới hạn tài nguyên:** worker, queue, in-flight task, connection, memory và quota.
6. **Xác định chính sách scheduler:** FIFO, priority, critical path, round-robin hoặc work stealing.
7. **Xử lý lỗi và cancellation:** successor được xử lý thế nào khi predecessor fail hoặc timeout?
8. **Đo và kiểm thử:** ready wait time, queue depth, task duration, utilization, throughput, latency và starvation.
9. **Kiểm tra nhiều tải:** tải thấp, burst, nhánh chậm, một worker chết, I/O timeout và topology thay đổi.

Không nên chỉ đo tổng thời gian workflow. Hãy đo **thời gian chờ trong queue** và **thời gian thực thi** riêng; nếu task chạy nhanh nhưng đợi lâu, vấn đề nằm ở scheduler hoặc giới hạn tài nguyên chứ không phải thuật toán bên trong task.

## 12. Bài tập thực hành

### Bài 1: chọn chiến lược

Chọn static, dynamic hay hybrid cho từng tình huống và giải thích:

1. Pipeline DSP có topology cố định, mỗi actor có production/consumption rate cố định.
2. API nhận request, mỗi request có thể tạo số task con khác nhau tùy payload.
3. Pipeline parse/normalize cố định, sau đó rẽ nhánh theo loại tài liệu và số bước xử lý khác nhau.
4. Workflow thời gian thực có deadline và thời gian thực thi tối đa đã phân tích.

### Bài 2: xác định task ready

Cho DAG:

```text
A -> C -> E
B -> C
B -> D -> E
```

1. Ban đầu task nào ready?
2. Khi A hoàn tất nhưng B chưa hoàn tất, C có ready không?
3. Khi A và B hoàn tất, những task nào có thể được đưa vào ready queue?
4. Vì sao task ready vẫn có thể chưa chạy?

### Bài 3: critical path

Đồ thị:

```text
S(2 ms) -> A(6 ms) -> C(3 ms)
       \-> B(2 ms) -> C(3 ms)
```

1. Đường găng là đường nào?
2. Thời gian hoàn tất lý tưởng nếu A và B chạy song song sau S là bao nhiêu?
3. Nếu giảm B từ 2 ms xuống 1 ms, makespan có thay đổi không? Vì sao?

### Bài 4: fairness và queue

Scheduler luôn chọn task priority cao nhất. Một tenant liên tục tạo task ưu tiên cao, trong khi tenant khác có task ưu tiên thấp chờ lâu.

1. Rủi ro gì xảy ra?
2. Nêu hai chính sách giảm starvation.
3. Vì sao bounded queue và fairness là hai vấn đề khác nhau?

### Bài 5: phân biệt graph và schedule

Một DAG được khai báo hoàn toàn trước, nhưng runtime chỉ đưa successor vào ready queue khi predecessor hoàn tất. Đây là lập lịch tĩnh hay động? Giải thích sự khác nhau giữa **topology tĩnh** và **lịch thực thi tĩnh**.

### Đáp án tham khảo

- **Bài 1:** (1) Static, vì topology và rate cố định; (2) Dynamic, vì số task phụ thuộc payload; (3) Hybrid, vì phần đầu ổn định còn phần sau phụ thuộc loại tài liệu; (4) Static hoặc partitioned static sau phân tích WCET/deadline, có thể kết hợp giám sát runtime tùy yêu cầu.
- **Bài 2:** Ban đầu A và B ready. Khi chỉ A hoàn tất, C vẫn chưa ready vì còn phụ thuộc B. Khi A và B hoàn tất, C và D có thể ready. Cần thêm C và D hoàn tất trước khi E đủ điều kiện. Task ready có thể chờ vì không có worker, queue ưu tiên task khác hoặc tài nguyên giới hạn.
- **Bài 3:** Đường găng `S → A → C`, dài `2 + 6 + 3 = 11 ms`. A và B có thể chạy song song; C chờ nhánh A dài hơn. Giảm B không làm makespan thay đổi vì B không nằm trên đường găng.
- **Bài 4:** Task ưu tiên thấp có thể starvation. Có thể dùng aging, quota theo tenant, weighted fair queue hoặc giới hạn số task ưu tiên cao in-flight. Bounded queue giới hạn số phần tử được giữ; fairness quyết định cách chia cơ hội xử lý giữa các nhóm task.
- **Bài 5:** Topology là tĩnh, nhưng runtime lựa chọn task ready theo trạng thái hoàn tất và worker hiện có, nên đó là dynamic scheduling. Static execution schedule phải xác định trước thứ tự hoặc phân công thực thi; chỉ biết trước các cạnh phụ thuộc chưa đủ để gọi là lịch tĩnh.

## Tổng kết

**Lập lịch tĩnh** xác định trước thứ tự hoặc phân công task khi topology, token rate và ràng buộc tài nguyên đủ ổn định; nó thuận lợi cho dự đoán buffer, thời gian và deadline. **Lập lịch động** chọn task từ trạng thái ready thực tế, thích ứng tốt với nhánh điều kiện, thời gian I/O và tải biến động, nhưng cần quản lý queue, fairness và overhead điều phối. Nhiều hệ thống kết hợp cả hai: phân tích trước phần ổn định, rồi dùng runtime scheduler cho những phần chưa thể biết trước. Khi đánh giá một chiến lược, cần xét dependency, critical path, throughput, latency, memory, fairness và failure handling cùng nhau.
