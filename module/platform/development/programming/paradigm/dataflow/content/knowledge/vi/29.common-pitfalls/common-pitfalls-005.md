# Nhầm tốc độ token cố định với thời gian thực thi cố định

Trong dataflow programming, token là đơn vị dữ liệu đi trên cạnh nối các actor hoặc node. Một graph có thể quy định mỗi lần actor firing tiêu thụ và tạo ra số token cố định. Một hệ thống cũng có thể được đo bằng throughput, chẳng hạn 1.000 token mỗi giây. Hai điều này mô tả số lượng dữ liệu và tốc độ luân chuyển dữ liệu; chúng không tự bảo đảm mỗi lần xử lý mất một khoảng thời gian cố định.

Đây là một nhầm lẫn dễ dẫn đến thiết kế sai scheduler, buffer và capacity. Một actor có thể luôn nhận đúng 2 token và phát đúng 3 token mỗi lần firing, nhưng thời gian xử lý vẫn thay đổi theo nội dung token, CPU, cache miss, I/O, lock, garbage collection hoặc tải của executor. Ngược lại, một actor có thời gian xử lý tương đối ổn định vẫn có thể có throughput thay đổi nếu dữ liệu đến theo burst hoặc scheduler không cấp CPU đều đặn.

Bài này phân biệt **token rate, production/consumption rate, service time, latency và throughput**; giải thích mô hình Synchronous Dataflow (SDF), phương trình cân bằng token và lịch firing; phân tích queueing, concurrency, backpressure và các trường hợp real-time; đồng thời minh họa bằng Java 17 cách đo thời gian xử lý từng firing thay vì suy diễn nó từ token rate.

## 1. Token rate không phải execution time

Trước hết cần thống nhất thuật ngữ. Trong bài này, token là một đơn vị dữ liệu trên cạnh của graph, ví dụ một event, record, message hoặc sample. Nó không phải token của mô hình sinh văn bản.

Có bốn đại lượng thường bị trộn lẫn:

| Đại lượng | Ý nghĩa | Đơn vị thường dùng |
| --- | --- | --- |
| Production/consumption rate | Số token actor tạo hoặc lấy đi trong một lần firing | token/firing |
| Token throughput | Số token đi qua một cạnh hoặc node trong một đơn vị thời gian | token/s |
| Service time / execution time | Thời gian actor thực thi một firing | ms/firing |
| Latency | Thời gian một token hoặc request đi từ mốc bắt đầu đến mốc hoàn tất | ms/token hoặc ms/request |

Ví dụ, một actor có contract:

- Mỗi firing lấy 2 token từ input.
- Mỗi firing tạo 3 token cho output.
- Throughput quan sát được là 600 output token/s.

Những thông tin đó chưa cho biết mỗi firing mất bao nhiêu mili giây. Actor có thể chạy 200 firing/s, mỗi firing mất trung bình 5 ms nếu các firing chạy song song trên nhiều worker. Cũng có thể nó chạy 200 firing/s với service time trung bình 5 ms nhưng có queue wait đáng kể. Cần đo riêng các đại lượng này.

### 1.1. Hai nghĩa của “rate cố định”

Trong tài liệu dataflow, cụm từ fixed rate có thể chỉ hai điều khác nhau:

1. **Số token cố định mỗi firing:** actor luôn tiêu thụ hoặc tạo một số token đã khai báo. Đây là đặc điểm quan trọng của Synchronous Dataflow.
2. **Throughput cố định theo thời gian:** hệ thống dự kiến xử lý một số token mỗi giây, ví dụ 500 token/s.

Số token mỗi firing có thể được cố định theo mô hình, còn throughput thực tế vẫn phụ thuộc tốc độ firing. Throughput có thể ổn định trong một khoảng đo nhưng không có nghĩa từng firing có execution time bằng nhau.

### 1.2. Ví dụ đơn giản

Một actor nhận 2 record và phát 3 record mỗi lần:

```text
Firing 1: 2 input tokens -> 3 output tokens, execution time = 2 ms
Firing 2: 2 input tokens -> 3 output tokens, execution time = 9 ms
Firing 3: 2 input tokens -> 3 output tokens, execution time = 4 ms
```

Production/consumption rate không đổi, nhưng thời gian thực thi thay đổi. Nếu ba firing chạy tuần tự, tổng thời gian service là 15 ms. Nếu chạy đồng thời, wall-clock time có thể gần thời gian của firing chậm nhất cộng overhead scheduling, tùy số worker và tài nguyên.

## 2. Synchronous Dataflow quy định điều gì?

Trong Synchronous Dataflow (SDF), mỗi actor có số lượng token tiêu thụ và sản xuất cố định trên mỗi lần firing. Các con số này được khai báo trước, nhờ đó graph có thể phân tích tính cân bằng và lập lịch firing.

Ví dụ:

```mermaid
flowchart LR
    A["Actor A"] -->|"produce 2 tokens/firing"| B["Actor B"]
    B -->|"produce 1 token/firing"| C["Actor C"]
```

Nếu Actor B tiêu thụ đúng 2 token từ A và tạo 1 token cho C, graph có thể tính được số lần mỗi actor cần firing trong một chu kỳ để không tích lũy token vô hạn trên cạnh.

SDF thường giả định cấu trúc graph và production/consumption rates không đổi trong phạm vi mô hình. Giả định đó hỗ trợ phân tích schedule và buffer. Nó không bắt buộc thời gian thực thi của actor phải giống nhau qua mọi firing.

Từ synchronous trong SDF mô tả semantics firing và trao đổi token đã khai báo. Nó không có nghĩa mọi actor hoàn tất cùng một nhịp đồng hồ, cũng không có nghĩa execution time của mỗi firing là hằng số.

### 2.1. Phương trình cân bằng token

Với một cạnh nối actor A đến actor B:

- A tạo \(p\) token mỗi firing.
- B tiêu thụ \(c\) token mỗi firing.
- Trong một iteration graph, A firing \(q_A\) lần.
- B firing \(q_B\) lần.

Để số token không tăng hoặc giảm ròng sau một iteration:

\[
q_A \times p = q_B \times c
\]

Phương trình này là phương trình cân bằng rate. Nó mô tả số lượng token trong một chu kỳ, không mô tả thời gian chạy của A hay B.

### 2.2. Ví dụ repetition vector

Giả sử A tạo 2 token mỗi firing và B tiêu thụ 3 token mỗi firing:

\[
2q_A = 3q_B
\]

Một nghiệm nguyên dương tối giản là:

\[
q_A = 3,\quad q_B = 2
\]

Trong một graph iteration:

- A firing 3 lần, tạo tổng cộng 6 token.
- B firing 2 lần, tiêu thụ tổng cộng 6 token.

Một lịch hợp lệ cho cạnh này, nếu ban đầu có đủ dữ liệu và không có ràng buộc khác, là:

```text
A, A, B, A, B
```

Theo dõi số token tồn trong cạnh:

| Bước | Actor firing | Token sau bước |
| --- | --- | ---: |
| Ban đầu | — | 0 |
| 1 | A | 2 |
| 2 | A | 4 |
| 3 | B | 1 |
| 4 | A | 3 |
| 5 | B | 0 |

Lịch trên giúp xác định buffer tối thiểu cho cạnh trong trường hợp đơn giản này. Nó không nói A luôn mất 2 ms hoặc B luôn mất 5 ms.

### 2.3. Token balance và time schedule là hai bài toán

Phân tích SDF có thể trả lời:

- Mỗi actor cần firing bao nhiêu lần trong một iteration?
- Số token trên mỗi cạnh thay đổi thế nào?
- Có lịch firing lặp lại mà không deadlock không?
- Buffer cần capacity bao nhiêu cho lịch đã chọn?

Để trả lời thời điểm nào actor bắt đầu/kết thúc, còn cần thông tin execution time, processor assignment, communication delay, scheduler policy và các ràng buộc thời gian. Rate equation một mình không đủ.

## 3. Từ firing rate suy ra token throughput

Giả sử một actor:

- Tạo \(p\) token mỗi firing.
- Hoàn thành \(f\) firing mỗi giây.

Khi đó output throughput là:

\[
R_{out} = p \times f
\]

Nếu actor tạo 3 token mỗi firing và hoàn thành 200 firing/s:

\[
R_{out} = 3 \times 200 = 600\ token/s
\]

Nếu thời gian giữa các lần firing thay đổi, firing rate trong các cửa sổ ngắn cũng thay đổi. Throughput trung bình trong cửa sổ dài có thể vẫn gần 600 token/s.

### 3.1. Service time và firing frequency

Với một worker chạy tuần tự, nếu service time mỗi firing là \(S\) giây và không có overhead khác, capacity lý thuyết xấp xỉ:

\[
F_{max} = \frac{1}{S}
\]

Nếu actor tạo \(p\) token mỗi firing:

\[
R_{max} = \frac{p}{S}
\]

Đây là capacity lý thuyết cho một worker trong điều kiện đơn giản. Nó chưa tính queueing, scheduling overhead, I/O, downstream blocking hoặc các giới hạn khác.

Nếu service time thay đổi, không thể dùng một giá trị cố định để dự báo mọi cửa sổ. Có thể dùng mean để ước lượng capacity trung bình, nhưng p95/p99 và burst behavior vẫn quan trọng với latency.

### 3.2. Nhiều worker

Nếu có \(m\) worker độc lập, cùng xử lý được actor và không bị bottleneck khác, capacity lý thuyết có thể tăng gần \(m/S\). Nhưng tăng worker không đảm bảo throughput tăng tuyến tính:

- CPU core có giới hạn.
- Shared lock có thể tuần tự hóa xử lý.
- Memory bandwidth hoặc cache có thể trở thành bottleneck.
- Dependency bên ngoài có quota.
- Downstream có thể không nhận kịp output.
- Context switching và coordination có overhead.

## 4. Execution time thay đổi vì những nguyên nhân nào?

Ngay cả khi số token mỗi firing không đổi, workload bên trong một token có thể khác nhau.

### 4.1. Payload và thuật toán

Hai record đều là một token nhưng kích thước payload có thể khác nhau. Parse JSON 1 KB và JSON 2 MB không có cùng chi phí. Một token có thể chứa một phần tử, token khác có thể chứa danh sách lớn hoặc cấu trúc lồng nhau.

### 4.2. Cache và memory

Một firing có thể lấy dữ liệu từ CPU cache; firing khác gây cache miss hoặc page fault. Allocation lớn có thể kích hoạt garbage collection. Execution time do đó thay đổi dù số token không đổi.

### 4.3. I/O và dependency

Actor có thể đọc database, gọi API hoặc chờ disk/network. Latency của dependency thay đổi theo tải, connection pool, network và retry.

### 4.4. Contention và scheduler

Lock, shared mutable state, executor queue, thread scheduling và CPU contention làm thời điểm bắt đầu hoặc hoàn tất thay đổi.

### 4.5. Branching và data-dependent work

Một token có thể đi qua nhánh xử lý nhẹ, token khác đi qua nhánh xử lý nặng. Nếu actor có điều kiện rẽ nhánh, execution time phụ thuộc dữ liệu dù production/consumption count vẫn cố định.

### 4.6. Bảng nguyên nhân và dấu hiệu

| Nguyên nhân | Dấu hiệu quan sát | Cần đo thêm |
| --- | --- | --- |
| Payload lớn | Service time tương quan với byte size | Payload size, allocation |
| Cache miss | Một số firing chậm đột biến | Cache hit/miss, memory profile |
| API/database chậm | Stage duration cao, CPU thấp | Dependency latency, pool wait |
| Executor queue | Queue wait cao, service time ổn định | Queue depth, active worker |
| Lock contention | Throughput không tăng khi thêm worker | Lock profile, blocked time |
| GC pause | Nhiều firing cùng bị trễ | GC pause, allocation rate |
| Data skew | Một partition chậm hơn phần còn lại | Per-partition rate/latency |

## 5. Phân biệt throughput, service time và latency

Một pipeline có thể có throughput cao nhưng latency cao nếu có nhiều công việc đồng thời và queue dài.

Các mốc thời gian cho một firing:

1. Enqueued: firing được đưa vào queue.
2. Started: worker bắt đầu thực thi.
3. Completed: firing hoàn tất và output sẵn sàng.

Ta có:

\[
T_{queue} = T_{started} - T_{enqueued}
\]

\[
T_{service} = T_{completed} - T_{started}
\]

\[
T_{response} = T_{queue} + T_{service}
\]

```mermaid
sequenceDiagram
    participant U as Upstream
    participant Q as Actor queue
    participant W as Worker
    participant D as Downstream
    U->>Q: enqueue firing
    Note over Q: queue wait
    Q->>W: dispatch
    Note over W: service time
    W->>D: emit output tokens
```

End-to-end latency của một event còn bao gồm thời gian ở các node trước đó, queue giữa stage, join wait và sink commit. Không thể suy ra nó chỉ từ một node's firing rate.

### 5.1. Ví dụ cùng throughput, khác service time

Hai cấu hình cùng đạt 600 output token/s với actor tạo 3 token mỗi firing:

| Cấu hình | Firing/s | Service time trung bình | Worker |
| --- | ---: | ---: | ---: |
| A | 200 | 5 ms | 1 worker |
| B | 200 | 8 ms | 2 worker |

Cấu hình B có thể đạt cùng firing rate dù service time trung bình cao hơn nhờ nhiều worker. Bảng chỉ là ví dụ giả định worker có thể chạy độc lập và không có bottleneck khác.

### 5.2. Một service time trung bình không đủ

Giả sử 99 firing mất 2 ms và một firing mất 500 ms. Mean có thể vẫn tương đối thấp, nhưng tail latency lớn. Nếu firing chậm giữ lock hoặc chặn một partition, nó có thể làm nhiều token phía sau chờ.

Theo dõi p50, p95, p99, max và phân bố theo partition/key khi workload có tail latency.

## 6. Queueing: khi arrival rate và service capacity khác nhau

Gọi:

- \(\lambda\): arrival rate, số firing đến mỗi giây.
- \(\mu\): service capacity, số firing một worker hoặc pool có thể hoàn thành mỗi giây.

Trong một queue ổn định đơn giản:

- Nếu \(\lambda < \mu\), hệ thống có thể đạt trạng thái ổn định.
- Nếu \(\lambda\) tiến gần \(\mu\), queue wait thường tăng nhanh.
- Nếu \(\lambda \geq \mu\) kéo dài, backlog có xu hướng tăng cho đến khi có backpressure, reject hoặc hết capacity.

Điều này không phụ thuộc production rate per firing có cố định hay không.

### 6.1. Ví dụ

Một actor nhận trung bình 80 firing/s và có capacity 100 firing/s. Nếu tải tăng lên 120 firing/s trong thời gian dài, queue sẽ tăng nếu không có cơ chế điều tiết.

Nếu mỗi firing tạo 3 token, input/output token rate có thể được quy đổi theo số token mỗi firing. Nhưng queue chứa firing hay token phải được định nghĩa rõ; một firing có thể tiêu thụ hoặc tạo nhiều token.

### 6.2. Little’s Law

Trong một hệ thống ổn định:

\[
L = \lambda W
\]

Trong đó:

- \(L\): số firing trung bình trong hệ thống (đang chờ và/hoặc đang chạy).
- \(\lambda\): throughput firing trung bình mỗi giây.
- \(W\): thời gian trung bình một firing ở trong hệ thống.

Nếu trung bình có 40 firing trong hệ thống và completion rate là 100 firing/s:

\[
W = \frac{40}{100} = 0.4s
\]

Thời gian trung bình trong hệ thống là 400 ms. Đây là thời gian chờ cộng service time theo ranh giới đã chọn, không phải execution time thuần.

Little’s Law cần hệ thống ổn định và các đại lượng đo cùng một ranh giới. Nếu backlog tăng liên tục, không dùng công thức này để khẳng định latency ổn định.

## 7. Scheduling trong dataflow

Một scheduler quyết định actor nào được chạy, khi nào và trên worker nào. Production/consumption rates giúp xác định actor có đủ token để firing và liệu một lịch có cân bằng hay không. Scheduler còn phải xét token availability, data dependency, worker availability, priority/deadline, resource affinity, backpressure và fairness.

### 7.1. Static schedule và dynamic schedule

**Static schedule** được tính trước từ topology và rate cố định. Nó phù hợp với SDF khi graph và rate không đổi. Có thể dự đoán số firing, buffer occupancy và chu kỳ lặp.

**Dynamic schedule** quyết định tại runtime dựa trên token availability, workload, dependency hoặc điều kiện. Nó phù hợp khi graph thay đổi, input không đồng nhất hoặc có actor hoạt động theo sự kiện.

Static schedule không làm execution time tự cố định. Nếu actor runtime biến động, lịch có thể cần slack, deadline analysis hoặc worst-case execution time.

### 7.2. Token availability không đồng nghĩa worker availability

Một actor có đủ token đầu vào nhưng chưa chạy được vì không có worker. Ngược lại, worker rảnh nhưng actor chưa đủ token để firing. Hai điều kiện này cần metric riêng:

- Ready/eligible firing count.
- Runnable queue depth.
- Active worker count.
- Input token availability.
- Blocked/waiting reason.

### 7.3. Buffer sizing

Phương trình rate và lịch firing có thể giúp tính số token tối đa cần lưu trong một iteration. Nhưng nếu execution time và arrival pattern biến động, buffer runtime còn cần tính burst, queueing và backpressure.

Buffer quá nhỏ có thể làm producer bị block hoặc reject. Buffer quá lớn có thể che giấu overload và tăng latency/memory.

## 8. Backpressure và overload

Nếu producer tạo token nhanh hơn consumer xử lý, hệ thống phải quyết định cách điều tiết.

Các chiến lược:

- **Bounded queue:** giới hạn số token/firing đang chờ.
- **Demand-based flow control:** consumer yêu cầu số lượng token có thể xử lý.
- **Blocking backpressure:** producer chờ khi buffer đầy.
- **Reject/drop:** từ chối hoặc loại dữ liệu theo policy.
- **Durable buffering:** ghi vào storage/broker để hấp thụ burst.
- **Rate limiting:** giới hạn tốc độ phát.

Không có một chiến lược phù hợp mọi dữ liệu. Với event tài chính, drop có thể không được phép; với telemetry có thể chấp nhận sampling/drop theo policy.

### 8.1. Backpressure không làm service time cố định

Backpressure kiểm soát lượng công việc được đưa vào hệ thống. Nó có thể làm queue wait giảm hoặc giới hạn in-flight, nhưng không khiến logic actor thực thi cùng thời lượng cho mọi token.

### 8.2. Bounded queue và latency

Một queue lớn có thể giúp hấp thụ burst ngắn nhưng khiến token chờ lâu. Queue nhỏ hơn làm overload lộ sớm qua backpressure/rejection, giúp giới hạn latency và memory.

### 8.3. Admission control

Trước khi nhận firing mới, runtime có thể kiểm tra buffer còn capacity, worker/concurrency slot có sẵn, downstream có demand và deadline còn đủ hay không. Admission control giúp hệ thống từ chối hoặc trì hoãn công việc trước khi backlog tăng vô hạn.

## 9. Fixed-rate input và real-time execution

Một source phát đúng 100 token/s không có nghĩa mọi token hoàn tất sau 10 ms. Nó chỉ mô tả khoảng cách trung bình hoặc lịch phát token.

Đối với real-time system, cần thêm deadline của từng firing/flow, worst-case execution time (WCET), release time và period, scheduling policy, blocking time, communication delay, resource contention và safety margin.

### 9.1. Periodic task

Nếu một actor được kích hoạt mỗi 10 ms, period của nó là 10 ms. Điều đó không có nghĩa execution time là 10 ms. Actor có thể mất 2 ms để xử lý và còn 8 ms slack; hoặc mất 12 ms và miss deadline.

### 9.2. WCET và average execution time

Average execution time dùng cho capacity planning trung bình. Real-time schedulability thường cần WCET hoặc một bound an toàn phù hợp với mô hình và môi trường.

Không thay WCET bằng mean hoặc p95 nếu yêu cầu là hard real-time. Với hệ thống soft real-time, percentile và deadline miss ratio có thể hữu ích nhưng vẫn cần hiểu tail.

### 9.3. Token period và execution deadline

Một source phát token mỗi 5 ms nhưng actor mất 7 ms để xử lý trên một worker tuần tự sẽ không theo kịp lâu dài. Cần tăng capacity, giảm work, parallelize an toàn hoặc áp dụng admission/backpressure. Tăng buffer chỉ trì hoãn thời điểm backlog xuất hiện.

## 10. Cách đo để không suy diễn sai

Đo riêng các chỉ số:

| Metric | Câu hỏi |
| --- | --- |
| Input token rate | Source/edge phát bao nhiêu token mỗi giây? |
| Output token rate | Node phát bao nhiêu token mỗi giây? |
| Firing rate | Actor hoàn thành bao nhiêu firing mỗi giây? |
| Queue wait | Firing chờ bao lâu trước khi worker bắt đầu? |
| Service time | Worker thực thi firing bao lâu? |
| End-to-end latency | Event đi từ source đến sink mất bao lâu? |
| Queue depth | Có bao nhiêu token/firing đang chờ? |
| In-flight | Có bao nhiêu firing đã nhận nhưng chưa hoàn tất? |
| Deadline miss | Có bao nhiêu firing hoàn tất sau deadline? |

### 10.1. Dùng monotonic clock

Trong Java, dùng `System.nanoTime()` để đo duration:

```java
long startedAt = System.nanoTime();
process(input);
long elapsed = System.nanoTime() - startedAt;
```

Không dùng wall-clock để đo duration ngắn vì thời gian hệ thống có thể bị điều chỉnh. Không so sánh nanoTime() giữa hai process hoặc hai máy.

### 10.2. Đo async stage đến khi hoàn tất

Nếu actor trả về `CompletionStage`, không dừng timer ngay khi method trả future:

```java
long startedAt = System.nanoTime();
CompletionStage<Result> stage = processAsync(input);

stage.whenComplete((value, error) -> {
    long elapsed = System.nanoTime() - startedAt;
    recordServiceDuration(elapsed, error);
});
```

Đoạn này đo logical stage duration, có thể bao gồm I/O wait. Nếu cần biết worker occupancy, đo riêng thời gian callback chạy cho đến khi future được trả về.

### 10.3. Histogram thay vì chỉ average

Theo dõi p50/p95/p99 và max service time. Average có thể che giấu firing rất chậm. Gắn metric theo graph/node và outcome; không dùng token ID hoặc payload làm label cardinality cao.

## 11. Ví dụ Java 17: số token mỗi firing cố định, service time biến đổi

Ví dụ dưới đây tạo một actor có contract:

- Mỗi firing tiêu thụ đúng 2 token.
- Mỗi firing tạo đúng 3 token.
- Workload CPU phụ thuộc trường workUnits trong token.
- Thời gian queue wait và service time được đo riêng.
- Ba firing có input work khác nhau được gửi qua executor.

Do đó, số token mỗi firing cố định trong khi thời gian thực thi có thể khác nhau.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.LongAdder;

public class FixedRateVariableTimeDemo {
    record Token(int value, int workUnits) {}

    static final class Metrics {
        private final LongAdder firings = new LongAdder();
        private final LongAdder inputTokens = new LongAdder();
        private final LongAdder outputTokens = new LongAdder();
        private final LongAdder queueWaitNanos = new LongAdder();
        private final LongAdder serviceNanos = new LongAdder();
        private final AtomicLong maxServiceNanos = new AtomicLong();

        void onStart(long queueWait) {
            queueWaitNanos.add(queueWait);
        }

        void onComplete(
                int consumed,
                int produced,
                long serviceTime) {
            firings.increment();
            inputTokens.add(consumed);
            outputTokens.add(produced);
            serviceNanos.add(serviceTime);
            maxServiceNanos.accumulateAndGet(serviceTime, Math::max);
        }

        void print(long wallElapsedNanos) {
            long count = firings.sum();
            double averageServiceMs = count == 0
                    ? 0.0
                    : serviceNanos.sum() / 1_000_000.0 / count;
            double averageQueueMs = count == 0
                    ? 0.0
                    : queueWaitNanos.sum() / 1_000_000.0 / count;
            double outputRate = wallElapsedNanos == 0
                    ? 0.0
                    : outputTokens.sum() * 1_000_000_000.0
                            / wallElapsedNanos;

            System.out.printf(
                    "firings=%d inputTokens=%d outputTokens=%d "
                            + "avgQueueMs=%.3f avgServiceMs=%.3f "
                            + "maxServiceMs=%.3f outputTokensPerSecond=%.1f%n",
                    count,
                    inputTokens.sum(),
                    outputTokens.sum(),
                    averageQueueMs,
                    averageServiceMs,
                    maxServiceNanos.get() / 1_000_000.0,
                    outputRate);
        }
    }

    static final class Actor {
        private final int consumePerFiring;
        private final int producePerFiring;
        private final ThreadPoolExecutor executor;
        private final Metrics metrics;

        Actor(
                int consumePerFiring,
                int producePerFiring,
                ThreadPoolExecutor executor,
                Metrics metrics) {
            if (consumePerFiring <= 0 || producePerFiring < 0) {
                throw new IllegalArgumentException("Invalid token rates");
            }
            this.consumePerFiring = consumePerFiring;
            this.producePerFiring = producePerFiring;
            this.executor = Objects.requireNonNull(executor);
            this.metrics = Objects.requireNonNull(metrics);
        }

        CompletionStage<List<Token>> fire(List<Token> input) {
            if (input.size() != consumePerFiring) {
                return CompletableFuture.failedFuture(
                        new IllegalArgumentException(
                                "Expected " + consumePerFiring
                                        + " input tokens, got " + input.size()));
            }

            List<Token> immutableInput = List.copyOf(input);
            long enqueuedAt = System.nanoTime();

            return CompletableFuture.supplyAsync(() -> {
                long startedAt = System.nanoTime();
                metrics.onStart(startedAt - enqueuedAt);

                long checksum = 0;
                int totalWork = 0;
                for (Token token : immutableInput) {
                    totalWork = Math.addExact(totalWork, token.workUnits());
                    int iterations = Math.max(1, token.workUnits()) * 20_000;
                    for (int i = 0; i < iterations; i++) {
                        checksum = checksum * 31 + token.value() + i;
                    }
                }

                List<Token> output = new ArrayList<>(producePerFiring);
                for (int i = 0; i < producePerFiring; i++) {
                    output.add(new Token(
                            (int) (checksum + i),
                            Math.max(1, totalWork / Math.max(1, producePerFiring))));
                }

                long completedAt = System.nanoTime();
                metrics.onComplete(
                        immutableInput.size(),
                        output.size(),
                        completedAt - startedAt);
                return List.copyOf(output);
            }, executor);
        }
    }

    static ThreadPoolExecutor newExecutor() {
        return new ThreadPoolExecutor(
                2,
                2,
                0L,
                TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(8),
                new ThreadPoolExecutor.AbortPolicy());
    }

    static void shutdown(ThreadPoolExecutor executor) {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException error) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) {
        ThreadPoolExecutor executor = newExecutor();
        Metrics metrics = new Metrics();
        Actor actor = new Actor(2, 3, executor, metrics);

        List<List<Token>> inputs = List.of(
                List.of(new Token(1, 1), new Token(2, 1)),
                List.of(new Token(3, 4), new Token(4, 5)),
                List.of(new Token(5, 12), new Token(6, 18))
        );

        long wallStartedAt = System.nanoTime();
        try {
            List<CompletableFuture<List<Token>>> firings = new ArrayList<>();
            for (List<Token> input : inputs) {
                firings.add(actor.fire(input).toCompletableFuture());
            }

            CompletableFuture.allOf(
                    firings.toArray(CompletableFuture<?>[]::new)).join();
            long wallElapsed = System.nanoTime() - wallStartedAt;

            for (int i = 0; i < firings.size(); i++) {
                System.out.println(
                        "firing-" + (i + 1)
                                + " outputCount=" + firings.get(i).join().size());
            }
            metrics.print(wallElapsed);
        } finally {
            shutdown(executor);
        }
    }
}
```

Lưu thành `FixedRateVariableTimeDemo.java`, biên dịch và chạy bằng JDK 17+:

```text
javac FixedRateVariableTimeDemo.java
java FixedRateVariableTimeDemo
```

Các dòng output sẽ có dạng:

```text
firing-1 outputCount=3
firing-2 outputCount=3
firing-3 outputCount=3
firings=3 inputTokens=6 outputTokens=9 avgQueueMs=... avgServiceMs=... maxServiceMs=... outputTokensPerSecond=...
```

Các số thời gian phụ thuộc JVM, CPU và scheduler; không assert chúng bằng một giá trị cố định. Điều cần quan sát là mọi firing đều nhận 2 và phát 3 token, trong khi service time thay đổi theo workUnits.

### 11.1. Phân tích ví dụ

- consumePerFiring và producePerFiring xác định số token cố định cho mỗi firing.
- fire từ chối input có số token không đúng contract.
- enqueuedAt và startedAt dùng để đo queue wait.
- startedAt và completedAt dùng để đo service time.
- workUnits làm lượng CPU work khác nhau giữa các firing.
- outputTokensPerSecond được tính từ tổng output và wall-clock elapsed time của batch.
- Tổng service time có thể lớn hơn wall-clock elapsed khi hai worker chạy song song.
- Executor dùng bounded queue; nếu overload, submission có thể bị reject thay vì tăng queue vô hạn.

Demo đo average và max để dễ đọc. Production nên ghi duration vào histogram để theo dõi p50/p95/p99, đồng thời đếm rejected firing và queue depth.

## 12. Các lỗi thiết kế thường gặp

| Nhầm lẫn | Hậu quả | Cách sửa |
| --- | --- | --- |
| Token/firing cố định nghĩa là firing time cố định | Ước lượng sai deadline và capacity | Đo service time riêng |
| Throughput trung bình cố định nghĩa là latency cố định | Bỏ qua queue wait và tail latency | Theo dõi p95/p99 và queue depth |
| Static schedule bảo đảm actor chạy đúng thời điểm | Bỏ qua scheduler/worker contention | Phân tích execution time và resource assignment |
| Buffer lớn giải quyết overload | Backlog và latency tăng âm thầm | Bounded buffer và backpressure |
| Thêm worker luôn tăng throughput tuyến tính | Tăng contention và dependency load | Benchmark theo concurrency |
| Dùng average làm WCET | Miss deadline trong real-time | Xác định WCET/bound phù hợp |
| Đo async method đến lúc trả future | Đánh giá thấp logical stage duration | Đo đến khi future hoàn tất |
| Cộng duration của các node song song | Tính sai end-to-end latency | Dùng trace/timeline theo event |

## 13. Checklist khi đọc thông số token rate

Khi một tài liệu hoặc dashboard ghi “rate cố định”, hãy hỏi:

1. Rate đang nói về token/firing hay token/second?
2. Đây là production rate hay consumption rate?
3. Số token có cố định cho mọi firing không?
4. Throughput được đo ở edge, node hay toàn graph?
5. Execution time là mean, percentile, max hay WCET?
6. Có bao gồm queue wait và I/O wait không?
7. Actor chạy tuần tự hay nhiều firing đồng thời?
8. Buffer có giới hạn không?
9. Backpressure/rejection được xử lý ra sao?
10. Scheduler dùng static hay dynamic schedule?
11. Có deadline/period hay chỉ có mục tiêu throughput?
12. Số liệu đo trong tải thực tế hay chỉ là benchmark lý tưởng?

## 14. Tổng kết

Số token một actor tiêu thụ hoặc tạo ra mỗi firing là một đặc tính của dataflow contract. Token throughput mô tả số token di chuyển trong một đơn vị thời gian. Execution time mô tả thời gian actor thực thi một firing; latency còn bao gồm queue wait và các khoảng chờ trên đường đi của dữ liệu.

Trong SDF, production/consumption rates giúp tính repetition vector, cân bằng token và xây dựng static schedule. Chúng không tự cung cấp execution time. Muốn dự báo throughput hoặc deadline cần thêm service-time distribution hoặc WCET, worker capacity, communication delay, scheduler và queueing behavior.

Đừng suy ra thời gian thực thi từ token rate. Hãy đo riêng firing rate, service time, queue wait, end-to-end latency, buffer occupancy và deadline miss. Khi arrival vượt capacity, dùng bounded queue, admission control và backpressure để bảo vệ graph.
