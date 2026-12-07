# Phân biệt mô tả luồng dữ liệu với bảo đảm tự động về song song

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích dataflow graph mô tả dependency và luồng dữ liệu giữa các phép xử lý như thế nào.
- Phân biệt concurrency, parallelism và distributed execution.
- Phân biệt node độc lập có khả năng chạy đồng thời với node thực sự được scheduler chạy song song.
- Giải thích vai trò của scheduler, executor, worker, thread và resource limit.
- Đọc đúng semantics thực thi của CompletableFuture, Java Stream và Flow/Reactive Streams.
- Nhận biết khi nào continuation của CompletableFuture chạy inline, khi nào được gửi qua executor.
- Hiểu vì sao parallel stream hoặc reactive pipeline không bảo đảm tăng tốc tuyến tính.
- Thiết kế graph có ordering, state và side effect an toàn khi nhiều nhánh chạy đồng thời.
- Đo hiệu năng và xác minh mức song song thực tế thay vì suy luận từ hình dạng graph.
- Hiện thực một DAG nhỏ bằng CompletableFuture với executor riêng cho CPU và I/O.

Trong **Dataflow Programming**, chương trình được biểu diễn bằng các phép xử lý nối với nhau qua dependency và luồng dữ liệu. Một node chỉ có thể xử lý khi input cần thiết đã sẵn sàng; những node không phụ thuộc lẫn nhau có cơ hội chạy đồng thời. Tuy nhiên, việc mô tả hai nhánh độc lập trong graph không tự tạo ra hai thread, không cấp thêm CPU và cũng không bảo đảm hai nhánh chạy cùng một thời điểm.

Trong Java, CompletableFuture, parallel Stream và Flow/Reactive Streams cung cấp các cách mô tả hoặc điều phối computation bất đồng bộ. Mỗi API có hợp đồng riêng. Người thiết kế cần phân biệt điều API bảo đảm với điều scheduler có thể làm tùy tài nguyên, executor, cách chia dữ liệu và tải thực tế.

Ý quan trọng nhất là: **dataflow mô tả dữ liệu nào cần có trước khi một bước chạy; scheduler quyết định bước sẵn sàng nào được chạy, ở đâu và khi nào**. Hiểu đúng ranh giới này giúp tránh kỳ vọng sai về tốc độ, thread safety và thứ tự hoàn tất.

## 1. Dataflow graph mô tả điều gì?

Một graph dataflow gồm node và edge:

- Node mô tả phép đọc, biến đổi, kết hợp hoặc ghi dữ liệu.
- Edge mô tả dependency và cách output của node upstream trở thành input của node downstream.
- Một node chỉ đủ điều kiện thực thi khi các dependency cần thiết đã thỏa mãn.

Ví dụ:

```mermaid
flowchart TD
    SRC["Read input"] --> NORM["Normalize"]
    NORM --> SPLIT["Create branches"]
    SPLIT --> PRICE["Calculate price"]
    SPLIT --> RISK["Calculate risk"]
    PRICE --> JOIN["Combine result"]
    RISK --> JOIN
    JOIN --> WRITE["Write output"]
```

PRICE và RISK cùng phụ thuộc SPLIT nhưng không phụ thuộc lẫn nhau. Sau khi SPLIT phát dữ liệu, cả hai nhánh có thể trở thành ready. JOIN cần kết quả của cả hai nhánh nên phải đợi cả hai.

### 1.1. Dependency không phải thread

Edge từ A đến B có nghĩa B cần output hoặc completion từ A theo semantics của graph. Nó không có nghĩa:

- A và B bắt buộc chạy trên hai thread khác nhau.
- Mỗi node có một thread riêng.
- Mỗi cạnh graph là một network connection.
- Mọi node ready đều được chạy ngay.
- Hai node độc lập chắc chắn chạy cùng lúc.

Runtime có thể chạy A rồi B trên cùng một thread, fuse nhiều node thành một operator chain hoặc gửi chúng đến executor khác nhau. Điều đó không thay đổi dependency logic của graph.

### 1.2. Data dependency và control dependency

Data dependency xuất hiện khi node cần giá trị do node khác tạo ra. Control dependency xuất hiện khi một bước chỉ được phép chạy sau khi điều kiện hoặc bước điều khiển hoàn tất.

Ví dụ, nhánh gửi payment chỉ được chạy khi bước validate trả kết quả hợp lệ. Ngay cả khi dữ liệu order và payment configuration đã có, điều kiện validate vẫn quyết định nhánh nào được kích hoạt.

Graph cần biểu diễn đầy đủ dependency có ảnh hưởng đến kết quả. Nếu một node đọc biến global hoặc gọi dịch vụ ngoài mà không khai báo dependency, scheduler và cache không thể suy ra quan hệ thực tế đó.

### 1.3. DAG và graph có feedback

Nhiều pipeline batch được mô tả bằng DAG (directed acyclic graph). Một node chỉ phụ thuộc các node đứng trước nên runtime có thể tìm các node ready theo thứ tự topo.

Stream processing có thể có feedback loop hoặc graph động. Khi đó runtime cần semantics riêng cho vòng lặp, epoch, state và tiến độ. Không thể áp dụng nguyên xi giả định DAG tĩnh cho mọi graph.

## 2. Concurrency, parallelism và distributed execution

Ba khái niệm này liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Concurrency | Nhiều công việc có tiến độ chồng lấp; runtime luân phiên hoặc phối hợp chúng | Một thread xử lý nhiều future khi chờ I/O |
| Parallelism | Nhiều công việc thực sự chạy cùng lúc trên các core/processor khác nhau | Hai nhánh CPU chạy trên hai core |
| Distributed execution | Công việc chạy ở nhiều process hoặc máy, trao đổi qua network | Hai operator chạy trên hai worker host |

Concurrency có thể tồn tại trên một core nhờ interleaving. Parallelism cần năng lực thực thi đồng thời. Distributed execution còn có network latency, serialization, partial failure và coordination.

### 2.1. Một graph có concurrency nhưng không parallel

Một executor chỉ có một thread có thể quản lý nhiều task. Khi task A chờ I/O, thread có thể chạy task B. Hai task có tiến độ chồng lấp nhưng không thực thi CPU cùng lúc trên hai core.

### 2.2. Parallelism có giới hạn vật lý

Nếu có 8 task ready nhưng executor chỉ có 2 worker thread, tối đa hai task được chạy đồng thời trên executor đó. Nếu máy chỉ cấp một core CPU, hai task CPU-bound vẫn phải chia sẻ thời gian xử lý.

Thêm task hoặc thêm node vào graph không tự tăng số core. Tăng parallelism có thể chỉ làm queue dài hơn và tăng context switching.

### 2.3. Distributed không đồng nghĩa parallel hiệu quả

Đặt operator trên nhiều máy có thể tăng tổng tài nguyên, nhưng trao đổi dữ liệu qua network có chi phí. Nếu output nhỏ hoặc computation rẻ, network shuffle có thể tốn hơn việc chạy tuần tự trên một worker.

Distributed graph còn cần xử lý:

- Serialization và schema compatibility.
- Network timeout/retry.
- Duplicate message và ordering.
- State partitioning và checkpoint.
- Worker failure và rescheduling.
- Resource quota giữa các job.

## 3. Từ node ready đến task thực thi

Một scheduler thường thực hiện các việc khái niệm sau:

1. Theo dõi dependency của mỗi node.
2. Đưa node vào tập ready khi input cần thiết đã có.
3. Chọn task theo priority, fairness, locality hoặc policy.
4. Tìm worker/executor có tài nguyên.
5. Chạy task và theo dõi completion/failure.
6. Khi output có sẵn, cập nhật trạng thái dependency của downstream.

```mermaid
flowchart TD
    INPUT["Input becomes available"] --> READY["Node is ready"]
    READY --> QUEUE["Scheduler queue"]
    QUEUE --> RESOURCE{"Worker available?"}
    RESOURCE -->|Yes| RUN["Execute task"]
    RESOURCE -->|No| WAIT["Wait for capacity"]
    WAIT --> QUEUE
    RUN --> DONE["Complete / fail"]
    DONE --> NEXT["Update downstream dependencies"]
    NEXT --> READY
```

### 3.1. Ready không có nghĩa running

Node ready chỉ đủ điều kiện chạy. Nó vẫn có thể chờ:

- Thread pool hết worker.
- CPU quota đã dùng hết.
- Memory budget không đủ.
- Connection pool hoặc rate limit đạt giới hạn.
- Scheduler ưu tiên task khác.
- Backpressure yêu cầu upstream tạm dừng phát dữ liệu.

Đây là lý do hai nhánh độc lập có thể không bắt đầu cùng lúc.

### 3.2. Task fusion và operator chaining

Runtime có thể ghép nhiều phép biến đổi liên tiếp thành một task hoặc một execution chain để giảm scheduling và serialization overhead. Một graph logic có nhiều node nhưng graph thực thi có thể ít task hơn.

Ngược lại, một node logic có thể được chia thành nhiều subtask để xử lý partition song song. Số node trong sơ đồ không cho biết trực tiếp số thread hay số worker.

### 3.3. Resource limit và backpressure

Scheduler phải tuân theo giới hạn CPU, memory, thread, network, connection và quota của dịch vụ ngoài. Khi downstream chậm, backpressure có thể làm upstream giảm tốc hoặc tạm ngừng phát dữ liệu.

Backpressure là điều tiết lượng dữ liệu đang được xử lý. Nó không tự tạo thêm worker và không phải cơ chế bảo đảm parallelism.

## 4. CompletableFuture: graph dependency và executor

CompletableFuture biểu diễn một kết quả có thể hoàn tất trong tương lai và các bước phụ thuộc vào kết quả đó. Nó cho phép xây dựng graph continuation, nhưng không tạo một thread cho mỗi stage.

### 4.1. thenApply

thenApply biến đổi kết quả của stage trước bằng một hàm đồng bộ:

```java
CompletableFuture<Integer> normalized =
    source.thenApply(value -> value * 2);
```

Với continuation không có hậu tố Async, hàm có thể chạy trên thread hoàn tất stage trước hoặc thread gọi đăng ký continuation nếu stage đã hoàn tất. Vì vậy không nên giả định thenApply luôn chạy trên một thread riêng hoặc luôn chạy trên thread của caller.

Nếu hàm trong thenApply là CPU-heavy hoặc blocking, nó có thể chiếm thread hoàn tất stage trước và làm chậm các continuation khác.

### 4.2. thenApplyAsync

thenApplyAsync gửi continuation đến default async execution facility hoặc executor được chỉ định:

```java
CompletableFuture<Integer> normalized =
    source.thenApplyAsync(value -> value * 2, cpuExecutor);
```

Dùng overload nhận Executor giúp kiểm soát nơi chạy. Nếu bỏ executor, CompletableFuture thường dùng common ForkJoinPool cho async stage, theo quy tắc default async execution facility của API.

Async không đồng nghĩa chạy song song với mọi stage khác. Nếu executor có một worker, các continuation vẫn có thể chạy nối tiếp. Nếu executor bận hoặc queue lớn, task phải chờ.

### 4.3. thenCompose

thenCompose nối một bước mà hàm biến đổi trả về một CompletionStage khác:

```java
CompletableFuture<Payment> payment =
    order.thenCompose(this::authorizeAsync);
```

Nó biểu diễn dependency: bước authorize chỉ được tạo từ kết quả order. Nó không tự bảo đảm authorize chạy trên thread riêng; điều đó phụ thuộc implementation của authorizeAsync và executor bên trong.

### 4.4. thenCombine

thenCombine kết hợp hai stage độc lập khi cả hai hoàn tất:

```java
CompletableFuture<Result> result =
    priceFuture.thenCombine(riskFuture, Result::new);
```

priceFuture và riskFuture có thể được khởi chạy độc lập. Nếu cả hai được submit vào executor có đủ worker, chúng có cơ hội chạy đồng thời. thenCombine không tạo thêm tài nguyên để làm điều đó.

### 4.5. allOf

CompletableFuture.allOf chờ tất cả future được cung cấp hoàn tất. Nó trả về CompletableFuture<Void>; không tự gom các kết quả thành một list typed. Caller cần giữ reference đến từng future và đọc kết quả sau khi allOf hoàn tất.

Nếu một future hoàn tất exceptionally, allOf cũng hoàn tất exceptionally sau khi các future liên quan hoàn tất; cần xác định rõ cách xử lý lỗi của cả graph.

## 5. Java Stream: parallel() không phải cam kết tăng tốc

Stream API cho phép biểu diễn pipeline xử lý collection hoặc nguồn dữ liệu:

```java
long total = values.stream()
    .filter(value -> value > 0)
    .mapToLong(Integer::longValue)
    .sum();
```

Có thể yêu cầu pipeline chạy ở parallel mode:

```java
long total = values.parallelStream()
    .filter(value -> value > 0)
    .mapToLong(Integer::longValue)
    .sum();
```

parallelStream() tạo stream có parallel mode. Runtime có thể chia nguồn thành các phần và xử lý bằng nhiều task. Hiệu quả phụ thuộc khả năng split, kích thước dữ liệu, cost mỗi phần tử, pool và overhead kết hợp.

### 5.1. Spliterator và khả năng chia nguồn

Parallel stream cần chia nguồn thành các phần có thể xử lý độc lập. ArrayList hoặc array thường dễ chia hơn một nguồn tuần tự hoặc I/O stream khó split.

Nếu source không chia tốt, một phần task có thể làm gần hết công việc và các worker khác rảnh. Parallel mode không thể tạo parallelism hiệu quả nếu dữ liệu không thể chia.

### 5.2. Chi phí chia và merge

Parallel stream có overhead:

- Tạo task và chia input.
- Điều phối worker.
- Kết hợp partial result.
- Đồng bộ với operation có state hoặc ordering.
- Cấp phát object và garbage collection.

Với list nhỏ hoặc phép tính rất rẻ, overhead có thể lớn hơn lợi ích. Với computation nặng và có thể chia đều, parallel stream có thể hữu ích.

### 5.3. Encounter order

Một số operation giữ encounter order theo hợp đồng stream. forEach có thể xử lý theo thứ tự bất kỳ trong parallel stream; forEachOrdered giữ thứ tự encounter nhưng có thể giảm khả năng chạy song song ở phần phát kết quả.

Không nên dùng side effect vào shared mutable collection trong forEach nếu không có đồng bộ đúng:

```java
var output = new java.util.ArrayList<Integer>();
values.parallelStream().forEach(output::add); // Không an toàn
```

Ưu tiên collector có semantics kết hợp phù hợp:

```java
List<Integer> output = values.parallelStream()
    .filter(value -> value > 0)
    .toList();
```

### 5.4. Blocking I/O trong parallel stream

Parallel stream thường phù hợp hơn với CPU-bound transformation thuần. Đưa blocking HTTP/database call vào common pool có thể chiếm worker và ảnh hưởng tác vụ khác dùng cùng pool.

Với I/O cần concurrency limit, timeout và backpressure, dùng executor riêng hoặc reactive/client API có mô hình điều phối phù hợp.

## 6. Flow và Reactive Streams: demand không phải parallelism

Java Flow API có các interface:

- Publisher phát item.
- Subscriber nhận item.
- Subscription cho phép request số item và cancel.
- Processor vừa là Subscriber vừa là Publisher.

Flow API cung cấp protocol tương thích với Reactive Streams; bản thân JDK Flow không cung cấp một bộ operator map/flatMap/scheduler đầy đủ như các thư viện reactive.

### 6.1. request(n) và backpressure

Subscriber yêu cầu số phần tử có thể tiếp nhận qua request(n). Publisher cần tôn trọng demand theo protocol. Điều này giúp điều tiết luồng và tránh buộc consumer nhận lượng dữ liệu vượt khả năng.

Demand không nói rằng n item phải được xử lý đồng thời. Publisher có thể phát tuần tự; implementation hoặc thư viện có thể chọn concurrency riêng.

### 6.2. Threading là quyết định của implementation

Flow protocol không bắt buộc mỗi operator có thread riêng hoặc bắt buộc xử lý nhiều item đồng thời. Publisher, Processor hoặc thư viện xây trên Flow quyết định cách dispatch và scheduler.

Vì vậy cần đọc tài liệu của implementation đang dùng để biết:

- Callback chạy trên thread nào.
- Có thể có nhiều onNext đồng thời trên một subscription hay không.
- Operator nào đổi execution context.
- Concurrency của flatMap/merge là bao nhiêu.
- Retry/resubscribe ảnh hưởng số lần effect thế nào.

### 6.3. Reactive operator và side effect

Các operator map/filter thường mô tả transformation. Operator như flatMap có thể subscribe đến publisher con và cho phép các inner operation chạy chồng lấp tùy thư viện. concatMap thường duy trì thứ tự bằng cách xử lý inner publisher lần lượt.

Không được suy ra concurrency chỉ từ tên operator. Hãy kiểm tra semantics và cấu hình concurrency của thư viện cụ thể.

### 6.4. Backpressure và retry giải quyết hai vấn đề khác nhau

- Backpressure điều tiết tốc độ producer theo demand downstream.
- Retry thực hiện lại một operation khi lỗi theo policy.

Retry không giới hạn có thể tạo retry storm, làm downstream càng chậm. Cần retry budget, backoff, jitter, timeout và concurrency limit.

## 7. Những điều dataflow không tự bảo đảm

| Điều graph thể hiện | Điều không thể tự suy ra |
| --- | --- |
| B phụ thuộc output của A | A và B chạy trên hai thread |
| Hai nhánh không có dependency trực tiếp | Hai nhánh chắc chắn chạy đồng thời |
| Có nhiều node | Có nhiều core hoặc worker |
| Có edge giữa hai operator | Edge là network connection |
| Có nhiều record | Mỗi record được xử lý song song |
| Có async stage | Stage luôn chạy trên thread riêng |
| Có parallel mode | Throughput tăng theo số worker |
| Có backpressure | Downstream tự tăng capacity |
| Có retry | Side effect chỉ xảy ra một lần |
| Có nhiều worker | Output toàn cục giữ đúng thứ tự input |

Đây là các khác biệt quan trọng khi thiết kế hệ thống Java: graph mô tả dependency; API quy định semantics; executor/scheduler cấp tài nguyên và chọn cách chạy; ứng dụng phải quản lý state, ordering và effect.

## 8. Ordering, determinism và state safety

Hai nhánh độc lập có thể hoàn tất theo thứ tự bất kỳ. Điều đó không sai nếu output được kết hợp theo semantics không phụ thuộc thứ tự. Nhưng nếu nghiệp vụ cần ordering, phải thể hiện yêu cầu đó.

### 8.1. Ordering theo key

Nếu các event của cùng account phải được xử lý theo thứ tự, có thể partition theo accountId và xử lý tuần tự trong partition. Các account khác nhau vẫn có thể chạy đồng thời.

### 8.2. Ordering toàn cục

Giữ thứ tự toàn cục thường cần một điểm sequencing hoặc một bước merge có thể khôi phục thứ tự bằng sequence number. Cơ chế này có thể giảm throughput vì output phải chờ các phần tử trước.

### 8.3. Pure computation dễ chạy song song hơn

Nếu node chỉ tính từ immutable input và không sửa state chung, các nhánh có thể chạy độc lập mà ít đồng bộ. Nếu node ghi vào biến global, collection mutable hoặc gọi external service, concurrency cần hợp đồng bổ sung.

### 8.4. Race condition

Ví dụ hai task cùng cập nhật tổng:

```java
total += amount; // Không atomic nếu nhiều thread cùng truy cập
```

Kết quả có thể mất update. Các giải pháp:

- Mỗi task tính partial total riêng rồi merge.
- Partition state để một owner cập nhật.
- Dùng atomic/lock khi semantics phù hợp.
- Dùng database transaction hoặc compare-and-set cho state ngoài.

Concurrent collection không tự làm một chuỗi nghiệp vụ nhiều bước trở thành atomic.

### 8.5. Side effect và retry

Runtime có thể retry task hoặc resubscribe khi lỗi. Nếu node gửi payment hoặc ghi database, thao tác có thể được thực thi nhiều lần. Dùng idempotency key, deduplication, transaction hoặc outbox theo hợp đồng của sink.

Không coi graph dependency là bảo đảm exactly-once. Exactly-once observable effect cần phối hợp source position, state và sink commit.

## 9. Đo mức song song thực tế

Không nên đánh giá parallelism bằng số node hoặc số future. Cần đo:

| Chỉ số | Câu hỏi |
| --- | --- |
| Active worker/thread count | Có bao nhiêu worker thực sự bận? |
| CPU utilization | Có tận dụng được CPU hay đang chờ I/O? |
| Task queue depth | Bao nhiêu task ready nhưng chưa chạy? |
| Queue wait time | Task chờ executor bao lâu trước khi bắt đầu? |
| Task duration | Mỗi nhánh mất bao lâu? |
| Wall-clock duration | Toàn graph mất bao lâu? |
| Throughput | Bao nhiêu record/giây? |
| p95/p99 latency | Đuôi latency thay đổi thế nào? |
| Backpressured time | Node bị downstream chặn bao lâu? |
| Allocation/GC | Parallelism có làm tăng allocation và GC không? |
| Network bytes | Chi phí trao đổi giữa worker ra sao? |

### 9.1. Speedup và efficiency

Gọi T1 là thời gian chạy tuần tự và Tp là thời gian chạy với p worker:

\[
Speedup(p)=\frac{T_1}{T_p}
\]

\[
Efficiency(p)=\frac{Speedup(p)}{p}
\]

Ví dụ T1 = 100 giây, T4 = 35 giây:

\[
Speedup(4)=\frac{100}{35}\approx2.86
\]

\[
Efficiency(4)\approx0.714
\]

Hiệu suất khoảng 71,4%. Phần còn lại bị ảnh hưởng bởi công việc tuần tự, scheduling, imbalance và overhead.

### 9.2. Amdahl's Law

Nếu phần công việc có thể song song là s và phần tuần tự là 1-s, speedup lý tưởng với p worker bị giới hạn:

\[
Speedup(p)=\frac{1}{(1-s)+\frac{s}{p}}
\]

Nếu chỉ 80% công việc có thể song song, dù tăng số worker rất lớn, phần 20% tuần tự vẫn giới hạn speedup tối đa ở 5 lần trong mô hình lý tưởng. Thực tế còn có overhead nên kết quả thấp hơn.

### 9.3. Benchmark đúng cách

- Dùng cùng input và cùng semantics khi so sánh sequential/parallel.
- Warm up JVM trước khi đo.
- Chạy nhiều lần và xem median, p95/p99.
- Tách CPU-bound khỏi blocking I/O.
- Đo cả thời gian tạo graph, queue wait và merge.
- Kiểm tra source có split được và data có skew không.
- Không dùng log đồng bộ dày đặc trong vùng đo.
- So sánh kết quả và side effect, không chỉ throughput.

## 10. Java 17: xây DAG bằng CompletableFuture

Ví dụ sau có hai nhánh độc lập sau bước normalize:

- Nhánh A tính giá trị điều chỉnh.
- Nhánh B tính điểm rủi ro.
- Hai nhánh được gửi vào CPU executor có hai worker.
- join kết hợp kết quả.
- Sink chạy trên I/O executor.

Graph mô tả dependency; executor cung cấp khả năng chạy đồng thời cho các nhánh.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

public class DataflowSchedulingDemo {
    record Input(int value) {}
    record Normalized(int value) {}
    record Result(int adjustedValue, int riskScore) {}

    static ExecutorService namedPool(String prefix, int size) {
        AtomicInteger sequence = new AtomicInteger();
        ThreadFactory factory = task ->
            new Thread(task, prefix + "-" + sequence.incrementAndGet());
        return Executors.newFixedThreadPool(size, factory);
    }

    static void pause(long millis) {
        try {
            Thread.sleep(millis);
        } catch (InterruptedException exception) {
            Thread.currentThread().interrupt();
            throw new CompletionException(exception);
        }
    }

    static Normalized normalize(Input input) {
        System.out.println("normalize on " + Thread.currentThread().getName());
        return new Normalized(Math.max(0, input.value()));
    }

    static int calculatePrice(Normalized input) {
        System.out.println("price branch on " + Thread.currentThread().getName());
        pause(300);
        return input.value() * 3;
    }

    static int calculateRisk(Normalized input) {
        System.out.println("risk branch on " + Thread.currentThread().getName());
        pause(300);
        return input.value() > 50 ? 80 : 20;
    }

    static Result combine(int price, int risk) {
        System.out.println("join on " + Thread.currentThread().getName());
        return new Result(price, risk);
    }

    static void writeResult(Result result) {
        System.out.println(
            "sink on " + Thread.currentThread().getName() + ": " + result
        );
    }

    public static void main(String[] args) {
        ExecutorService cpuPool = namedPool("cpu", 2);
        ExecutorService ioPool = namedPool("io", 2);

        try {
            CompletableFuture<Normalized> normalized =
                CompletableFuture
                    .supplyAsync(() -> new Input(42), ioPool)
                    // Non-async continuation may run on the completing thread.
                    .thenApply(DataflowSchedulingDemo::normalize);

            CompletableFuture<Integer> price =
                normalized.thenApplyAsync(
                    DataflowSchedulingDemo::calculatePrice,
                    cpuPool
                );

            CompletableFuture<Integer> risk =
                normalized.thenApplyAsync(
                    DataflowSchedulingDemo::calculateRisk,
                    cpuPool
                );

            CompletableFuture<Result> joined =
                price.thenCombine(risk, DataflowSchedulingDemo::combine);

            joined.thenAcceptAsync(
                DataflowSchedulingDemo::writeResult,
                ioPool
            ).join();
        } finally {
            cpuPool.shutdown();
            ioPool.shutdown();
        }
    }
}
```

Chạy với JDK 17 trở lên:

```bash
javac DataflowSchedulingDemo.java
java DataflowSchedulingDemo
```

Một lần chạy có thể hiển thị tên thread tương tự:

```text
normalize on io-1
price branch on cpu-1
risk branch on cpu-2
join on cpu-2
sink on io-1: Result[adjustedValue=126, riskScore=20]
```

Thứ tự log của hai nhánh có thể thay đổi. Với executor có hai worker, hai nhánh có thể chạy đồng thời; đây không phải bảo đảm về thời điểm chính xác vì scheduler và hệ điều hành quyết định việc cấp CPU. Nếu thay cpuPool bằng executor một thread, hai nhánh vẫn độc lập trong graph nhưng sẽ chạy nối tiếp trên executor đó.

### 10.1. Điều ví dụ chứng minh

- normalized là dependency chung của hai nhánh.
- price và risk không phụ thuộc nhau nên có thể được submit độc lập.
- thenCombine đợi cả hai kết quả trước khi tạo Result.
- Executor xác định nhóm worker có thể thực thi async stage.
- thenApply không tạo thread riêng.
- Kết quả không phụ thuộc thứ tự hai nhánh hoàn tất vì combine nhận cả hai giá trị.

### 10.2. Điều ví dụ không bảo đảm

- Không bảo đảm hai nhánh bắt đầu cùng một nanosecond.
- Không bảo đảm speedup đúng hai lần.
- Không tạo hai worker vật lý hoặc hai máy.
- Không có backpressure cho nguồn record không giới hạn.
- Không có retry, checkpoint hoặc exactly-once sink.
- Không chứng minh blocking I/O an toàn chỉ vì dùng CompletableFuture.

## 11. Chọn API Java theo yêu cầu

| Nhu cầu | Công cụ thường phù hợp | Điều cần tự quản lý |
| --- | --- | --- |
| Biến đổi collection đồng bộ | Stream | Pure function, cost và ordering |
| Chia computation CPU trên collection | Parallel Stream | Source split, common pool, merge và side effect |
| Nối các stage bất đồng bộ | CompletableFuture | Executor, exception, timeout và cancellation |
| Kết hợp các stage độc lập | thenCombine / allOf | Resource limit và error aggregation |
| Xử lý stream có demand/backpressure | Flow hoặc thư viện Reactive Streams | Scheduler, operator concurrency, retry và lifecycle |
| Pipeline phân tán/stateful | Stream processing/dataflow runtime | Partitioning, checkpoint, state, network và recovery |

Không chọn API chỉ vì tên có chữ parallel hoặc async. Chọn theo semantics cần có: nguồn dữ liệu, khả năng chia, backpressure, ordering, state, failure handling và cách triển khai executor.

## 12. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Thấy hai nhánh trong graph và giả định có hai thread | Kỳ vọng sai về latency | Kiểm tra executor và active worker |
| Dùng thenApply rồi giả định chạy async | Blocking continuation có thể chiếm thread hoàn tất upstream | Dùng thenApplyAsync với executor phù hợp khi cần |
| Dùng thenApplyAsync không kiểm soát executor | Nhiều loại workload tranh common pool | Truyền executor riêng |
| Dùng executor một thread nhưng kỳ vọng parallel | Các task bị xếp hàng | Cấp worker phù hợp và đo capacity |
| Gọi parallelStream cho list nhỏ | Overhead lớn hơn lợi ích | Benchmark sequential và parallel |
| Dùng parallelStream với blocking I/O | Worker common pool bị chiếm | Dùng I/O executor/client có giới hạn |
| Sửa shared ArrayList trong parallel forEach | Race condition hoặc dữ liệu hỏng | Dùng collector hoặc partial result rồi merge |
| Cho rằng Flow tự chạy nhiều thread | Sai kỳ vọng về scheduling | Đọc contract của Publisher/library |
| Nhầm backpressure với parallelism | Tăng demand nhưng không tăng compute capacity | Đo worker và downstream throughput |
| Nhầm retry với exactly-once | Side effect có thể lặp | Idempotency, transaction hoặc deduplication |
| Không xét ordering | Output có thể đảo thứ tự | Ordering theo key hoặc sequence number |
| Tạo task không giới hạn | Queue và memory tăng | Bounded queue, admission control và backpressure |
| Đo mỗi wall-clock một lần | Kết luận nhiễu do JIT/GC/scheduler | Warm up và benchmark nhiều lần |

## 13. Quy trình đánh giá parallelism

1. **Vẽ dependency graph:** xác định node, edge, fan-out, join và feedback.
2. **Xác định node độc lập:** tìm các nhánh không có dependency trực tiếp.
3. **Đánh giá khả năng chia dữ liệu:** source có partition/split phù hợp không?
4. **Xác định loại công việc:** CPU-bound, blocking I/O hay network-bound.
5. **Chọn executor/scheduler:** tách CPU và blocking I/O khi phù hợp.
6. **Đặt giới hạn tài nguyên:** worker count, queue, connection, memory và quota.
7. **Định nghĩa ordering/state:** theo key, toàn cục hay không yêu cầu thứ tự.
8. **Kiểm tra side effect:** retry có an toàn không, có idempotency không?
9. **Đo baseline tuần tự:** ghi throughput, latency và resource utilization.
10. **Tăng parallelism từng bước:** đo queue wait, active workers, CPU, backpressure và GC.
11. **So sánh speedup/efficiency:** tìm điểm mà overhead bắt đầu vượt lợi ích.
12. **Thử failure và overload:** bảo đảm concurrency không phá correctness hoặc làm queue vô hạn.

## 14. Bài tập thực hành

### Bài 1: đọc dependency graph

Một graph có A -> B, B -> C và B -> D; C và D cùng nối vào E.

1. Node nào có thể trở thành ready sau B?
2. E cần chờ những node nào?
3. Vì sao không thể kết luận C và D chạy trên hai thread?

### Bài 2: concurrency hay parallelism?

Một thread quản lý hai future. Future thứ nhất chờ HTTP response; trong lúc chờ, thread tiếp tục xử lý future thứ hai.

1. Đây là concurrency hay parallelism?
2. Khi nào hai computation CPU có thể thực sự chạy song song?
3. Executor một thread có thể tạo parallel execution không?

### Bài 3: CompletableFuture continuation

Một stage dùng thenApply để parse payload; stage trước hoàn tất trên I/O thread.

1. thenApply có bắt buộc tạo thread mới không?
2. Điều gì xảy ra nếu parse tốn CPU và blocking?
3. Dùng API nào để chọn CPU executor?

### Bài 4: thenCombine

Hai future độc lập được tạo bằng supplyAsync trên fixed thread pool có hai worker.

1. Vì sao chúng có thể chạy đồng thời?
2. Điều gì xảy ra nếu pool chỉ có một worker?
3. thenCombine có tự cấp thêm worker không?

### Bài 5: parallel Stream

Một parallel stream xử lý 100 phần tử, mỗi phần tử chỉ cộng một số nhỏ.

1. Vì sao parallel có thể chậm hơn sequential?
2. Source cần đặc tính nào để chia hiệu quả?
3. Vì sao không nên sửa ArrayList chung trong forEach?

### Bài 6: Flow và backpressure

Subscriber gọi request(100) nhưng implementation xử lý từng item một.

1. Demand 100 có nghĩa phải xử lý 100 item song song không?
2. Ai quyết định threading/concurrency?
3. Backpressure giải quyết vấn đề gì?

### Bài 7: đo speedup

Sequential time là 120 giây, parallel time trên 4 worker là 50 giây.

1. Tính speedup.
2. Tính efficiency.
3. Nêu ba nguyên nhân khiến speedup thấp hơn 4 lần.

### Bài 8: side effect

Hai nhánh độc lập cùng gọi payment API cho một order do graph bị retry.

1. Dependency graph có ngăn duplicate payment không?
2. Cần dùng cơ chế nào?
3. Vì sao parallelism và retry phải được thiết kế cùng idempotency?

### Đáp án tham khảo

- **Bài 1:** C và D có thể ready sau B. E phải chờ cả C và D. Chúng chỉ có cơ hội chạy đồng thời; executor và tài nguyên quyết định việc thực thi.
- **Bài 2:** Đây là concurrency vì hai công việc có tiến độ chồng lấp. CPU computation chạy song song khi có nhiều worker/core khả dụng và scheduler cấp chúng cùng lúc. Executor một thread không thực thi hai task CPU đồng thời.
- **Bài 3:** thenApply không bắt buộc tạo thread mới; continuation có thể chạy trên thread hoàn tất stage trước hoặc thread đăng ký nếu stage đã hoàn tất. Parse nặng có thể chiếm I/O thread. Dùng thenApplyAsync với CPU executor.
- **Bài 4:** Hai task có thể được hai worker nhận và chạy đồng thời. Pool một worker sẽ xếp hàng và chạy lần lượt. thenCombine chỉ kết hợp kết quả, không tạo worker.
- **Bài 5:** Chi phí chia task, điều phối và merge có thể lớn hơn phép cộng nhỏ. Source cần Spliterator có khả năng chia tốt và cân bằng. ArrayList chung không thread-safe cho concurrent add; dùng collector phù hợp.
- **Bài 6:** Không. request(100) là demand, không phải concurrency degree. Publisher/library và scheduler quyết định dispatch. Backpressure điều tiết lượng item để consumer không bị quá tải.
- **Bài 7:** Speedup = 120/50 = 2,4. Efficiency = 2,4/4 = 0,6 (60%). Nguyên nhân: phần tuần tự, task imbalance, scheduling/merge overhead, source khó split, CPU quota hoặc blocking.
- **Bài 8:** Không. Graph chỉ mô tả dependency; retry có thể chạy effect nhiều lần. Dùng idempotency key ổn định theo order/business intent, transaction hoặc deduplication. Parallelism làm các attempt có thể chồng lấp, nên idempotency phải atomic ở effect boundary.

## Tổng kết

Dataflow graph mô tả dependency và cách dữ liệu đi giữa các node. Những node độc lập có thể trở thành ready cùng lúc, nhưng scheduler, executor và tài nguyên mới quyết định chúng chạy khi nào, ở đâu và có thực sự song song hay không. Concurrency là tiến độ chồng lấp; parallelism là thực thi đồng thời; distributed execution còn thêm network và failure giữa process. Trong Java, thenApply không tạo thread riêng, thenApplyAsync dùng default executor hoặc executor được chỉ định, thenCombine chỉ kết hợp các stage độc lập. Parallel Stream có overhead chia/merge và phụ thuộc source; Flow/Reactive Streams quy định demand/backpressure nhưng không tự áp đặt một scheduler song song. Muốn xác nhận lợi ích, hãy đo active worker, queue wait, throughput, latency, CPU, backpressure và speedup. Đồng thời giữ ordering, state và side effect an toàn để việc chạy đồng thời không làm thay đổi correctness.
