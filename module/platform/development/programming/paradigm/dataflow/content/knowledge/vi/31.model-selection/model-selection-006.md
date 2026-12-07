# Chọn DAG hữu hạn, mạng có phản hồi hoặc luồng liên tục

> **Mục tiêu dự án:** Phân loại một bài toán theo topology của dependency graph và vòng đời dữ liệu, sau đó chọn mô hình thực thi phù hợp. Bạn sẽ thiết kế ba phương án cho ba workload: DAG hữu hạn để hoàn tất một đợt xử lý, mạng có phản hồi để lặp qua các trạng thái phụ thuộc, và luồng liên tục để xử lý event không có điểm kết thúc tự nhiên. Bài thực hành kết thúc bằng một quyết định kiến trúc có căn cứ, sơ đồ, contract dữ liệu, chiến lược state, backpressure và kế hoạch kiểm thử.

Bài thuộc chương **Lựa chọn mô hình** của module **DATAFLOW_PROGRAMMING**. Module tập trung vào lập trình dataflow, nơi tác vụ thực thi theo luồng dữ liệu và quan hệ phụ thuộc được biểu diễn bằng đồ thị; nội dung bao gồm pipeline, ghép luồng, lập lịch, backpressure, xử lý phân tán và hiện thực bằng CompletableFuture hoặc Reactive Streams.

## 1. Bài toán cần giải quyết

Một nền tảng phân tích vận hành nhận dữ liệu từ nhiều thiết bị. Đội kỹ thuật có ba yêu cầu:

1. Mỗi đêm, xử lý một tập dữ liệu hữu hạn để tạo báo cáo đối soát.
2. Hiệu chỉnh ngưỡng cảnh báo bằng cách lặp giữa bộ ước lượng, bộ kiểm tra và bộ điều chỉnh cho tới khi hội tụ hoặc chạm giới hạn vòng.
3. Trong giờ vận hành, tiếp nhận telemetry liên tục, tổng hợp theo cửa sổ thời gian và phát cảnh báo khi có bất thường.

Ba yêu cầu đều xử lý dữ liệu, nhưng có vòng đời và cấu trúc phụ thuộc khác nhau. Không nên chọn một execution model chỉ vì cả ba đều có thể được viết bằng callback hoặc stream API.

~~~mermaid
flowchart TD
    A["Phân tích workload"] --> B{"Dữ liệu có điểm kết thúc?"}
    B -->|"Có, một tập hữu hạn"| C["DAG hữu hạn"]
    B -->|"Không, đến liên tục"| D["Continuous stream"]
    A --> E{"Có dependency quay lại bước trước?"}
    E -->|"Có"| F["Feedback network"]
    E -->|"Không"| G["DAG topology"]
    C --> H["Chọn scheduler và execution plan"]
    D --> I["Chọn window, state, watermark, backpressure"]
    F --> J["Chọn initial state/token và điều kiện dừng"]
~~~

## 2. Hai trục phải phân biệt trước khi chọn mô hình

Một ngộ nhận thường gặp là coi DAG, feedback network và continuous stream như ba loại loại trừ nhau trên cùng một trục. Thực tế cần phân biệt ít nhất hai câu hỏi:

- **Topology:** dependency graph có chu trình hay không?
- **Lifecycle:** input là một tập hữu hạn có điểm kết thúc hay một nguồn liên tục?

| Topology và lifecycle | Ví dụ | Mô tả |
| --- | --- | --- |
| DAG + hữu hạn | Batch reconciliation | Graph không chu trình; một lần chạy kết thúc khi mọi dữ liệu hoàn tất |
| DAG + liên tục | Telemetry pipeline | Mỗi event đi qua graph acyclic, nhưng nguồn có thể phát vô hạn |
| Có chu trình + hữu hạn | Iterative solver với giới hạn vòng | Có feedback, nhưng dừng khi hội tụ hoặc đạt số vòng tối đa |
| Có chu trình + liên tục | Feedback control loop | Vòng xử lý tiếp tục theo thời gian và nhận dữ liệu mới |

Vì vậy, continuous stream không đồng nghĩa graph phải có chu trình. Một pipeline streaming thường vẫn là DAG operator: source → parse → filter → window → aggregate → sink. Ngược lại, feedback network là topology có cạnh quay lại, bất kể vòng đời của nó hữu hạn hay liên tục.

Bài học sẽ so sánh ba archetype chính theo yêu cầu: DAG hữu hạn, mạng có phản hồi và luồng liên tục. Khi triển khai thật, có thể kết hợp chúng trong một kiến trúc nhiều tầng.

## 3. Mô hình 1: DAG hữu hạn

DAG là directed acyclic graph: graph có hướng và không có chu trình. Mỗi node biểu diễn một phép tính hoặc tác vụ; edge biểu diễn dữ liệu đầu ra mà tác vụ downstream cần.

Một tác vụ có thể bắt đầu khi mọi dependency bắt buộc đã hoàn tất. Các nhánh độc lập có thể chạy song song. Vì graph không có chu trình, có thể sắp xếp node theo topological order.

~~~mermaid
flowchart LR
    S["Read partitions"] --> V["Validate"]
    S --> D["Deduplicate"]
    V --> J["Join"]
    D --> J
    J --> A["Aggregate"]
    A --> R["Build report"]
    R --> K["Publish report"]
~~~

### 3.1. Khi nào DAG hữu hạn phù hợp?

- Input có số lượng hữu hạn hoặc có boundary rõ như một batch, file set hay request.
- Công việc có thể mô tả bằng các bước phụ thuộc.
- Không cần một node chờ output từ chính nhánh downstream của nó.
- Có điều kiện hoàn tất rõ ràng.
- Kết quả thường được commit khi graph hoặc một phần graph hoàn tất.
- Cần retry theo task, stage hoặc partition.
- Có thể lập lịch bằng topological order và dependency readiness.

Ví dụ: đọc ba partition, validate, deduplicate, join, aggregate và ghi báo cáo. Join phải đợi hai nhánh Validate và Deduplicate; hai nhánh đó có thể chạy song song.

### 3.2. Lợi ích

- Dependency dễ kiểm tra và lập lịch.
- Có thể xác định node nào chạy song song.
- Failure propagation có thể gắn với từng node.
- Kết quả trung gian có thể cache hoặc checkpoint theo task.
- Dễ xác định điểm kết thúc và commit boundary.

### 3.3. Giới hạn

- Không biểu diễn trực tiếp một vòng dependency trong cùng graph.
- Nếu cần lặp, phải tạo iteration bên ngoài, dùng workflow loop hoặc mô hình feedback riêng.
- Một DAG hữu hạn không tự xử lý nguồn event vô hạn; cần chia thành batch/window hoặc giữ job mở theo semantics của runner.
- Graph lớn có thể cần tối ưu fusion, partition và data movement.

### 3.4. Ví dụ CompletableFuture

CompletableFuture phù hợp để biểu diễn dependency giữa các kết quả đơn lẻ. Hai nhánh validate và deduplicate có thể chạy độc lập; bước join chờ cả hai.

~~~java
ExecutorService executor = Executors.newFixedThreadPool(8);

CompletableFuture<ValidatedRows> validation =
    CompletableFuture.supplyAsync(
        () -> validate(readPartitions()),
        executor
    );

CompletableFuture<UniqueRows> deduplication =
    CompletableFuture.supplyAsync(
        () -> deduplicate(readPartitions()),
        executor
    );

CompletableFuture<JoinedRows> joined =
    validation.thenCombine(
        deduplication,
        this::join
    );

CompletableFuture<Report> report =
    joined.thenApply(this::aggregateAndBuildReport);

CompletableFuture<Void> published =
    report.thenAccept(this::publish);
~~~

Graph dependency:

~~~mermaid
flowchart LR
    V["validate"] --> J["join"]
    D["deduplicate"] --> J
    J --> A["aggregate"]
    A --> P["publish"]
~~~

Ví dụ minh họa dependency graph cho một lần xử lý hữu hạn. Trong ứng dụng thật, cần định nghĩa executor, timeout, exception handling, cancellation, retry và commit semantics. Đặc biệt, publish là side effect nên cần idempotency nếu task có thể retry.

## 4. Mô hình 2: mạng có phản hồi

Feedback network có ít nhất một đường dependency quay lại node trước đó. Một output ở vòng hiện tại trở thành input cho vòng kế tiếp.

Ví dụ hiệu chỉnh ngưỡng:
- Estimator tính ngưỡng từ dữ liệu hiện tại.
- Validator kiểm tra sai số.
- Tuner điều chỉnh tham số và gửi lại cho Estimator.
- Vòng lặp dừng khi sai số đủ nhỏ hoặc đạt giới hạn vòng.

~~~mermaid
flowchart LR
    E["Estimator"] --> V["Validator"]
    V --> T["Tuner"]
    T --> E
    V --> D{"Converged?"}
    D -->|"Yes"| O["Accept result"]
    D -->|"No"| T
~~~

### 4.1. Dấu hiệu bài toán cần feedback

- Kết quả bước sau ảnh hưởng tham số hoặc input của bước trước.
- Cần lặp đến khi hội tụ, ổn định hoặc đạt điều kiện dừng.
- Có state tích lũy giữa các vòng.
- Một node không thể được biểu diễn chỉ bằng một lần chạy độc lập của DAG nếu không có loop controller.
- Cần xác định rõ trạng thái ban đầu và điều kiện tiến triển.

Ví dụ khác: iterative graph algorithm, control loop, solver lặp, propagation trong mạng phụ thuộc hoặc workflow cần phản hồi từ bước kiểm tra.

### 4.2. Token ban đầu và liveness

Trong mô hình dataflow có chu trình, một cạnh feedback có thể cần token hoặc state ban đầu để vòng bắt đầu. Nếu mọi actor đều chờ token từ actor tiếp theo nhưng không actor nào có token đầu tiên, graph bị deadlock ngay khi khởi chạy.

Với Synchronous Dataflow (SDF), mỗi firing có production/consumption rate cố định. Repetition vector mô tả số lần mỗi actor cần firing trong một chu kỳ cân bằng. Initial marking quyết định lịch có thể bắt đầu hay không.

Ví dụ vòng A → B → C → A:
- A tiêu thụ 1 token từ C và phát 1 token sang B.
- B tiêu thụ 1 token từ A và phát 1 token sang C.
- C tiêu thụ 1 token từ B và phát 1 token sang A.
- Cạnh C → A có một token ban đầu.

Với rate 1:1, repetition vector tối giản là (1,1,1). Token ban đầu cho phép A firing và khởi động vòng.

### 4.3. Điều kiện dừng là một phần của semantics

Một feedback loop hữu hạn cần điều kiện dừng rõ:
- Sai số dưới epsilon.
- Không còn thay đổi đáng kể.
- Đạt số vòng tối đa.
- Hết deadline.
- Nhận tín hiệu hủy.
- Không còn token/công việc có thể tiến triển.

Không để vòng lặp chạy vô hạn chỉ vì không định nghĩa trạng thái hội tụ. Cần giới hạn iteration, timeout và quan sát số vòng, progress metric, state size và failure.

### 4.4. Phân biệt SDF và Kahn Process Network

Feedback network là mô tả topology rộng; không phải mọi feedback network đều là SDF.

| Mô hình | Đặc điểm |
| --- | --- |
| SDF | Production/consumption rate cố định mỗi firing; có thể phân tích repetition vector và lịch tĩnh |
| CSDF | Rate thay đổi theo chu kỳ phase đã biết |
| Kahn Process Network | Process giao tiếp qua FIFO; read có thể blocking; mô hình lý tưởng thường giả định channel không giới hạn |
| Dynamic dataflow | Rate hoặc graph phụ thuộc dữ liệu/runtime |

Nếu dùng buffer hữu hạn trong runtime thực tế, cần phân tích capacity và blocking behavior; không tự suy ra mọi bảo đảm từ mô hình FIFO lý tưởng.

### 4.5. Khi nào không nên dùng feedback network?

- Công việc chỉ cần chạy một lần theo dependency acyclic.
- Vòng lặp thực chất chỉ là retry có giới hạn cho một task.
- Không có state hoặc kết quả nào được đưa ngược lại bước trước.
- Có thể mô tả tốt hơn bằng workflow orchestration với loop rõ ràng.
- Chu trình làm phức tạp liveness, capacity và debugging mà không đem lại lợi ích.

## 5. Mô hình 3: luồng liên tục

Continuous stream là nguồn dữ liệu có thể tiếp tục phát trong thời gian dài mà không có điểm kết thúc tự nhiên của toàn job. Mỗi event đi qua các operator và được xử lý khi đến.

~~~mermaid
flowchart LR
    S["Telemetry source"] --> P["Parse"]
    P --> F["Filter"]
    F --> W["Event-time window"]
    W --> A["Aggregate"]
    A --> R["Alert rules"]
    R --> K["Dashboard / sink"]
~~~

Graph operator trong ví dụ vẫn là DAG. Tính liên tục đến từ lifecycle của input và job, không phải từ một cạnh graph quay ngược.

### 5.1. Dấu hiệu cần continuous stream

- Event đến liên tục và cần xử lý khi dữ liệu xuất hiện.
- Yêu cầu freshness hoặc latency thấp.
- Không thể chờ toàn bộ dataset hoàn tất.
- Cần window theo event time hoặc processing time.
- Cần xử lý late event, duplicate và replay.
- Cần checkpoint/state lâu dài.
- Producer và consumer có tốc độ khác nhau, nên cần backpressure hoặc buffering.

### 5.2. Window và state

Nguồn liên tục thường cần chia dữ liệu theo cửa sổ:
- Tumbling window: các khoảng cố định không chồng lấp.
- Sliding window: các khoảng chồng lấp.
- Session window: gom event theo khoảng hoạt động và thời gian im lặng.

Aggregate theo key/window giữ state cho tới khi window được emit và cleanup theo allowed lateness, trigger và policy của runner.

Không giữ một map global vô hạn cho mọi key. Cần TTL hoặc window cleanup, giới hạn cardinality, state backend và checkpoint phù hợp.

### 5.3. Event time và watermark

Event time là thời điểm sự kiện xảy ra theo nguồn. Processing time là thời điểm hệ thống xử lý event. Watermark là ước lượng tiến độ event time mà hệ thống cho rằng phần lớn event trước mốc đó đã đến.

Watermark giúp window quyết định khi nào có thể phát kết quả, nhưng không bảo đảm tuyệt đối không còn late event. Cần định nghĩa allowed lateness, late data handling và trigger.

### 5.4. Backpressure và bounded capacity

Khi producer nhanh hơn consumer:
- Queue có thể tăng.
- Event age tăng.
- Memory giữ nhiều payload hơn.
- Latency tăng.
- Cuối cùng có thể reject, drop hoặc hết tài nguyên.

Một stream runtime cần demand/backpressure hoặc một chính sách buffer hữu hạn/admission control rõ ràng. Buffer không giới hạn chỉ trì hoãn lúc quá tải bộc lộ.

Reactive Streams mô tả demand giữa Publisher và Subscriber bằng request(n). Framework streaming phân tán có thể cung cấp cơ chế backpressure, checkpoint và state riêng; cần kiểm tra semantics của runner đang chọn.

### 5.5. Khi nào không nên dùng continuous stream?

- Input là một tập hữu hạn và có thể xử lý trong một batch.
- Không có yêu cầu freshness thấp hoặc event-by-event.
- Chi phí vận hành job lâu dài lớn hơn lợi ích.
- Window/state/checkpoint không cần thiết.
- Một DAG hữu hạn hoặc batch schedule đáp ứng SLA đơn giản hơn.

## 6. So sánh ba archetype

| Tiêu chí | DAG hữu hạn | Feedback network | Continuous stream |
| --- | --- | --- | --- |
| Topology | Acyclic | Có chu trình | Thường là DAG operator, nhưng không bắt buộc |
| Vòng đời input | Hữu hạn | Hữu hạn hoặc liên tục | Thường không có điểm kết thúc tự nhiên |
| Điều kiện tiến triển | Dependency hoàn tất | Token/state feedback sẵn sàng | Event đến và demand/capacity cho phép |
| Điều kiện kết thúc | Tất cả task hoàn tất | Hội tụ, giới hạn vòng hoặc điều kiện nghiệp vụ | Shutdown/cancel hoặc policy kết thúc |
| State | Thường theo task/partition | State giữa các vòng | State theo key/window |
| Lập lịch | Topological readiness | Actor enabled và token availability | Event scheduling, partition, watermark |
| Buffer | Theo edge/task | FIFO giữa actor | Queue/buffer giữa operator |
| Backpressure | Theo task queue/admission | Theo FIFO capacity và actor blocking | Theo demand, buffer và source control |
| Replay | Task/partition | Token/state checkpoint hoặc replay | Offset/checkpoint và event replay |
| Độ trễ | Sau khi dependency sẵn sàng | Theo từng vòng feedback | Event-to-output latency |
| Phù hợp | Batch/report/build graph | Iteration/control/solver | Telemetry/CDC/event processing |

Không dùng bảng như một luật cứng. Ví dụ một continuous stream có topology DAG; một feedback control loop có thể chạy liên tục; một workflow DAG có thể được kích hoạt lại mỗi giờ.

## 7. Quy trình chọn mô hình

Dùng các câu hỏi theo thứ tự:

1. **Input có boundary không?** Nếu một lần chạy xử lý tập hữu hạn, xem xét DAG.
2. **Có dependency quay lại không?** Nếu output của bước sau trở thành input cho bước trước, xem xét feedback hoặc loop orchestration.
3. **Có yêu cầu xử lý khi event đến không?** Nếu cần freshness liên tục, xem xét stream processing.
4. **Có cần event time/window/state?** Nếu có, cần stream runtime hoặc một thiết kế tương đương có quản lý lifecycle.
5. **Có điều kiện hội tụ/dừng?** Nếu feedback, phải định nghĩa rõ.
6. **Có thể buffer toàn bộ dữ liệu không?** Nếu không, cần streaming/incremental processing.
7. **Nguồn có thể replay hoặc pause không?** Điều này ảnh hưởng backpressure và recovery.
8. **Cần latency, throughput và consistency nào?** Đặt SLO trước khi chọn engine.
9. **Ai sở hữu state và side effect?** Chọn managed state, database transaction hoặc sink contract.
10. **Đội vận hành có thể quản lý runtime không?** Tính đến checkpoint, monitoring, scaling và incident response.

~~~mermaid
flowchart TD
    A["Bắt đầu từ workload"] --> B{"Cần lặp vì output quay lại input?"}
    B -->|"Có"| C["Feedback network / workflow loop"]
    B -->|"Không"| D{"Input có liên tục và cần freshness?"}
    D -->|"Có"| E["Continuous stream"]
    D -->|"Không"| F["Finite DAG"]
    C --> G["Xác định initial state, progress và stop condition"]
    E --> H["Xác định window, watermark, state và backpressure"]
    F --> I["Xác định dependency, topological schedule và commit"]
~~~

## 8. Bài toán mẫu A: đối soát cuối ngày

Yêu cầu:
- Source là các file giao dịch của ngày đã đóng.
- Mỗi file có số record hữu hạn.
- Validate và deduplicate có thể chạy song song.
- Join cần cả hai nhánh.
- Báo cáo được publish sau khi aggregate hoàn tất.
- Nếu một partition lỗi, retry partition đó.

**Lựa chọn:** finite DAG.

Lý do:
- Input có boundary theo ngày.
- Dependency rõ.
- Không cần event liên tục.
- Không có feedback dependency.
- Có điều kiện hoàn tất và commit.

Thiết kế:

~~~mermaid
flowchart LR
    A["Read files"] --> B["Validate"]
    A --> C["Deduplicate"]
    B --> D["Join"]
    C --> D
    D --> E["Aggregate"]
    E --> F["Publish report"]
~~~

Điểm cần xác định:
- Partition key và idempotent output.
- Retry boundary.
- Khi nào báo cáo được coi là committed.
- Có cho phép publish partial result không.
- Cách phát hiện file đến muộn sau khi batch đã đóng.

Nếu file có thể đến trễ, cần một quy tắc đóng batch hoặc chạy correction workflow; không nên âm thầm biến DAG hữu hạn thành một stream không giới hạn.

## 9. Bài toán mẫu B: hiệu chỉnh ngưỡng bằng phản hồi

Yêu cầu:
- Estimator tính threshold từ dữ liệu.
- Validator đo sai số.
- Tuner điều chỉnh threshold.
- Threshold mới quay lại Estimator.
- Dừng khi sai số nhỏ hơn epsilon hoặc đạt 20 vòng.
- Cần ghi lại lịch sử mỗi vòng để audit.

**Lựa chọn:** feedback network hoặc workflow loop có state rõ.

Thiết kế:

~~~mermaid
flowchart LR
    E["Estimate"] --> V["Validate error"]
    V --> D{"error < epsilon?"}
    D -->|"Yes"| A["Accept"]
    D -->|"No"| T["Tune threshold"]
    T --> E
    D -->|"iteration = 20"| F["Stop with limit"]
~~~

Điểm cần xác định:
- Initial threshold.
- State gồm iteration, threshold và error.
- Progress metric.
- Điều kiện dừng và timeout.
- Cách xử lý vòng không hội tụ.
- Cách lưu lịch sử để khôi phục sau restart.
- Giới hạn concurrency nếu nhiều thiết bị được hiệu chỉnh độc lập.

Nếu mỗi thiết bị có state riêng, có thể partition theo device key. Nếu thuật toán có rate cố định và actor giao tiếp bằng token, SDF có thể phù hợp; nếu số bước hoặc rate thay đổi theo kết quả, workflow/dynamic dataflow thường diễn tả rõ hơn.

## 10. Bài toán mẫu C: telemetry liên tục

Yêu cầu:
- Thiết bị phát telemetry liên tục.
- Cần cảnh báo trong vòng vài giây.
- Tổng hợp theo device và cửa sổ event-time một phút.
- Chấp nhận event đến trễ tối đa hai phút.
- Cần phục hồi từ checkpoint.
- Khi sink chậm, không được giữ queue vô hạn.

**Lựa chọn:** continuous stream.

Thiết kế:

~~~mermaid
flowchart LR
    S["Device source"] --> P["Parse / validate"]
    P --> K["Key by device"]
    K --> W["1-minute event-time window"]
    W --> A["Aggregate"]
    A --> L["Late-data handling"]
    L --> O["Alert / storage"]
~~~

Điểm cần xác định:
- Event schema, event ID và event timestamp.
- Watermark strategy.
- Allowed lateness hai phút.
- State TTL và cleanup.
- Checkpoint interval và recovery point.
- Source offset/replay.
- Backpressure, queue capacity và sink rate limit.
- Idempotent sink hoặc deduplication.

Một stream pipeline có thể được biểu diễn bằng DAG operator. Nó vẫn cần xử lý lifecycle vô hạn, state và recovery theo thời gian.

## 11. Kiểm tra lựa chọn bằng ma trận điểm

Đối với mỗi workload, chấm mức phù hợp 0–2:
- 0: không phù hợp hoặc cần workaround lớn.
- 1: có thể làm nhưng có trade-off đáng kể.
- 2: phù hợp tự nhiên với semantics.

| Tiêu chí | Finite DAG | Feedback | Continuous stream |
| --- | ---: | ---: | ---: |
| Input hữu hạn, có boundary | 2 | 1 | 0 |
| Dependency acyclic | 2 | 0 | 2 |
| Output quay lại input | 0 | 2 | 0–1 |
| Cần lặp đến hội tụ | 0–1 | 2 | 0–1 |
| Event đến liên tục | 0–1 | 1 | 2 |
| Event-time window | 0–1 | 0–1 | 2 |
| Cần state giữa các event/vòng | 1 | 2 | 2 |
| Cần hoàn tất rồi commit toàn job | 2 | 1 | 0 |
| Cần demand/backpressure liên tục | 1 | 1–2 | 2 |

Điểm chỉ hỗ trợ thảo luận. Không cộng điểm rồi chọn máy móc; một yêu cầu bắt buộc như event-time window hoặc feedback dependency có thể quyết định kiến trúc dù tổng điểm thấp hơn.

## 12. Các trade-off vận hành cần đánh giá

### 12.1. Latency

- DAG hữu hạn: kết quả cuối có thể phải chờ dependency hoặc toàn batch.
- Feedback: latency tích lũy qua từng vòng; cần giới hạn vòng.
- Continuous stream: có thể phát output sớm, nhưng queue, window và watermark làm tăng độ trễ.

### 12.2. Memory và state

- DAG: memory phụ thuộc task in-flight, shuffle và intermediate result.
- Feedback: memory/state phụ thuộc số token, buffer, iteration history và actor state.
- Stream: state phụ thuộc active key, window, allowed lateness, timer và backlog.

### 12.3. Failure và recovery

- DAG: retry task/partition và commit output theo stage.
- Feedback: checkpoint state của vòng, iteration và token marking.
- Stream: checkpoint source offset, operator state và sink transaction/idempotency.

### 12.4. Scale

- DAG: scale theo partition/task độc lập.
- Feedback: scale theo actor/partition, nhưng cycle và ordering có thể giới hạn parallelism.
- Stream: scale theo partition/key; hot key và state migration có thể giới hạn scale.

## 13. Các lỗi chọn mô hình thường gặp

1. Chọn continuous stream cho file batch hữu hạn mà không có yêu cầu freshness.
2. Dùng DAG thuần để mô tả dependency vòng nhưng giấu loop trong callback.
3. Dùng feedback network dù bài toán chỉ cần retry hữu hạn.
4. Cho rằng stream phải có cạnh graph quay lại.
5. Cho rằng graph DAG không thể xử lý dữ liệu vô hạn.
6. Bỏ qua initial token/state khiến feedback loop không khởi chạy.
7. Không định nghĩa điều kiện hội tụ hoặc giới hạn iteration.
8. Dùng queue vô hạn để hấp thụ sustained overload.
9. Không đặt watermark/allowed lateness cho event-time window.
10. Không định nghĩa replay, duplicate và idempotency.
11. Chọn engine theo độ phổ biến thay vì lifecycle, state và SLO.
12. Gộp topology, scheduling và delivery semantics thành một quyết định duy nhất.

## 14. Thiết kế hybrid: kết hợp ba mô hình đúng ranh giới

Một hệ thống lớn có thể dùng:
- DAG hữu hạn cho nightly reconciliation.
- Feedback loop cho calibration theo từng device.
- Continuous stream cho telemetry ingestion.
- Một DAG hữu hạn được kích hoạt theo mỗi window để tạo báo cáo.
- Một feedback workflow được kích hoạt bởi event trong stream.

~~~mermaid
flowchart TD
    S["Continuous telemetry stream"] --> W["Window aggregation"]
    W --> E["Anomaly event"]
    E --> F["Feedback calibration workflow"]
    F --> C["Updated threshold"]
    C --> S
    D["Nightly finite DAG"] --> R["Daily report"]
    W --> D
~~~

Sơ đồ hybrid cần ghi rõ boundary:
- Stream phát event anomaly.
- Feedback workflow cập nhật threshold.
- Threshold mới được publish thành configuration/event.
- Stream operator dùng threshold mới theo version.
- DAG nightly đọc dữ liệu đã đóng để tạo report.

Không nối các graph chỉ bằng mũi tên hình thức. Phải xác định schema, version, ordering, ownership, retry và consistency tại từng boundary.

## 15. Checklist trước khi chốt kiến trúc

### Dữ liệu và lifecycle
- [ ] Input hữu hạn hay liên tục?
- [ ] Có boundary để đóng batch/window không?
- [ ] Event có thể đến trễ hoặc được replay không?
- [ ] Có cần giữ lịch sử hay chỉ aggregate hiện tại?

### Topology và dependency
- [ ] Graph có chu trình thật hay chỉ có nhiều nhánh?
- [ ] Output nào quay lại input nào?
- [ ] Nếu có feedback, initial state/token là gì?
- [ ] Điều kiện dừng/hội tụ được định nghĩa chưa?

### Runtime và capacity
- [ ] Scheduler nào đáp ứng dependency?
- [ ] Queue/buffer có capacity hữu hạn không?
- [ ] Backpressure được truyền tới source ở đâu?
- [ ] State có key, window, TTL và cleanup không?
- [ ] Có checkpoint, replay và recovery plan không?

### Correctness và vận hành
- [ ] Ordering contract là gì?
- [ ] Duplicate được xử lý ra sao?
- [ ] Side effect có idempotent không?
- [ ] SLO throughput, latency, freshness và recovery là gì?
- [ ] Có metric để phát hiện backlog, watermark lag và state growth không?

## 16. Bài thực hành tổng hợp

Một nền tảng thiết bị có ba workload:

**Workload A – Báo cáo ngày**
- Dữ liệu được đóng lúc 00:00.
- Có 12 file partition.
- Validate và deduplicate chạy độc lập.
- Join và aggregate cần kết quả từ cả hai nhánh.
- Báo cáo publish một lần sau khi tất cả partition hoàn tất.

**Workload B – Hiệu chỉnh ngưỡng**
- Mỗi thiết bị có threshold ban đầu.
- Estimator → Validator → Tuner → Estimator.
- Dừng khi error dưới 0,01 hoặc đạt 15 vòng.
- Lịch sử vòng phải lưu để audit và resume.

**Workload C – Giám sát trực tuyến**
- Event đến liên tục.
- Cảnh báo cần phát trong 3 giây.
- Aggregate theo device trong cửa sổ event-time 1 phút.
- Chấp nhận late event 90 giây.
- Sink có thể chậm trong vài phút.
- Không được để memory tăng vô hạn.

Hãy hoàn thành các yêu cầu:

1. Chọn mô hình chính cho A, B và C.
2. Vẽ graph cho từng workload và đánh dấu node/edge.
3. Với A, xác định topological dependency và điểm commit.
4. Với B, xác định initial state, progress metric, stop condition và recovery state.
5. Với C, xác định key, window, watermark, allowed lateness và state cleanup.
6. Xác định boundary nào cần backpressure hoặc bounded queue.
7. Chọn chiến lược retry và idempotency cho từng sink.
8. Đề xuất metric vận hành cho throughput, latency, backlog, iteration và watermark lag.
9. Nêu điều kiện khiến lựa chọn ban đầu phải thay đổi.
10. Đề xuất một kiến trúc hybrid nếu ba workload dùng chung source hoặc storage.

<details>
<summary>Gợi ý lời giải</summary>

- **A:** Finite DAG. Đọc 12 partition; validate và deduplicate chạy song song; join chờ cả hai; aggregate rồi publish. Commit sau khi mọi partition và output được xác minh. Retry theo partition với output idempotent.
- **B:** Feedback network hoặc workflow loop có state rõ. Lưu threshold, iteration, error và version. Dừng khi error dưới 0,01 hoặc iteration đạt 15. Checkpoint state để resume; nếu không hội tụ thì phát trạng thái failure/needs-review.
- **C:** Continuous stream. Key theo device; event-time tumbling window một phút; watermark theo source progress; allowed lateness 90 giây; cleanup sau khi window và lateness policy hoàn tất. Sink chậm cần bounded buffer, demand/backpressure, source retention hoặc durable backlog.
- **Hybrid:** Stream phát anomaly event; event kích hoạt feedback calibration; threshold mới được publish có version để stream áp dụng. Nightly DAG đọc snapshot/window đã đóng để tạo báo cáo. Mỗi boundary cần schema, version, ordering, idempotency và replay contract.

</details>

### Câu hỏi tự kiểm tra

1. **DAG là gì?** Directed acyclic graph, graph có hướng không có chu trình.
2. **Vì sao DAG dễ lập lịch?** Có thể xác định dependency readiness và topological order.
3. **Feedback network cần gì để khởi chạy?** Initial token hoặc initial state phù hợp với dependency cycle.
4. **Repetition vector thuộc mô hình nào?** SDF, nơi production/consumption rate cố định theo firing.
5. **Continuous stream có bắt buộc graph cyclic không?** Không; operator topology thường có thể là DAG.
6. **Watermark dùng để làm gì?** Ước lượng tiến độ event time để quản lý window và late data.
7. **Backpressure giải quyết điều gì?** Điều tiết producer theo capacity downstream.
8. **Vì sao queue vô hạn nguy hiểm?** Nó chuyển overload thành memory growth và latency tăng.
9. **Khi nào cần keyed/window state?** Khi aggregate hoặc logic phụ thuộc entity và thời gian.
10. **Có thể kết hợp ba mô hình không?** Có, nếu boundary, state ownership và delivery contract rõ.

## 17. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **DAG** | Directed acyclic graph, graph có hướng không có chu trình |
| **Topological order** | Thứ tự node tôn trọng dependency của DAG |
| **Finite workload** | Tập công việc có boundary và điểm hoàn tất |
| **Feedback network** | Graph có dependency quay lại node/actor trước |
| **Initial marking** | Số token ban đầu trên các FIFO edge |
| **Repetition vector** | Số lần actor firing trong chu kỳ cân bằng SDF |
| **SDF** | Dataflow có production/consumption rate cố định mỗi firing |
| **KPN** | Kahn Process Network, process giao tiếp qua FIFO |
| **Continuous stream** | Dòng event có thể tiếp tục đến mà không có điểm kết thúc tự nhiên |
| **Window** | Nhóm event theo khoảng hoặc phiên thời gian |
| **Event time** | Thời điểm event xảy ra theo nguồn |
| **Watermark** | Ước lượng tiến độ event time |
| **Allowed lateness** | Khoảng cho phép event đến trễ sau mốc window |
| **Backpressure** | Điều tiết upstream theo khả năng downstream |
| **Checkpoint** | Snapshot state/offset để khôi phục |
| **Idempotency** | Thực hiện lặp không tạo side effect sai |
| **Hybrid architecture** | Kiến trúc kết hợp nhiều execution model qua boundary rõ |

## 18. Kết luận

Chọn mô hình bắt đầu từ dependency graph và vòng đời dữ liệu. DAG hữu hạn phù hợp với tập input có boundary, dependency acyclic và điểm commit rõ. Feedback network phù hợp khi output của một bước trở thành input cho bước trước, cần initial state/token và điều kiện tiến triển/dừng. Continuous stream phù hợp với event đến liên tục, yêu cầu freshness, window, state, watermark, replay và backpressure.

Hai trục topology và lifecycle cần được đánh giá riêng: stream có thể chạy trên DAG; feedback loop có thể hữu hạn hoặc liên tục. Hệ thống lớn thường kết hợp cả ba mô hình. Quyết định tốt phải chỉ ra dependency, state ownership, capacity, failure/recovery, ordering và SLO tại từng boundary thay vì chỉ chọn tên framework.
