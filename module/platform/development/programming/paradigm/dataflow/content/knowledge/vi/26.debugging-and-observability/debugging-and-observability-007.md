# Xác định nút thắt qua tình trạng nhánh và phân vùng

## 1. Vì sao phải quan sát theo nhánh và phân vùng?

Một dataflow pipeline có thể gồm nhiều operator nối thành đồ thị: source đọc dữ liệu, các stage xác thực và biến đổi, nhánh fan-out xử lý song song, fan-in ghép kết quả rồi sink ghi dữ liệu. Khi pipeline chậm, nhìn tổng throughput hoặc CPU toàn hệ thống thường không đủ để tìm nguyên nhân.

Một nhánh có thể bị chặn bởi API chậm trong khi nhánh khác vẫn chạy bình thường. Một partition có thể nhận phần lớn key nóng và trở thành điểm nghẽn dù các partition còn lại gần như rảnh. Một operator có thể báo trạng thái RUNNING nhưng thực tế dành phần lớn thời gian chờ network hoặc chờ upstream.

Để xác định đúng bottleneck, cần quan sát ít nhất ba lớp:

- **Graph/branch:** stage nào đang chậm, bị block, retry hoặc không tiến triển; nhánh nào quyết định thời gian hoàn tất của fan-in.
- **Partition:** tải, lag, queue, lỗi và thời gian xử lý phân bố ra sao giữa các partition/key range.
- **Resource/dependency:** CPU, memory, thread pool, network, disk, database và external service có đủ năng lực không.

Mục tiêu là lần theo nơi dữ liệu ngừng tiến triển, sau đó xác định nguyên nhân ở operator, partition, scheduler hay dependency.

```mermaid
flowchart TD
    S["Source"] --> V["Validate"]
    V --> F{"Fan-out"}
    F --> A["Branch A: inventory"]
    F --> B["Branch B: pricing"]
    A --> J["Join"]
    B --> J
    J --> K["Sink"]
    A -. "partition 0..N" .-> PA["Partition metrics"]
    B -. "partition 0..N" .-> PB["Partition metrics"]
    J --> O["Observe status, lag, latency, errors"]
```

Bài học thuộc chương **Gỡ lỗi và quan sát** của module **DATAFLOW_PROGRAMMING**. Module học mô hình lập trình dataflow, nơi quan hệ phụ thuộc được biểu diễn bằng đồ thị; đồng thời học thiết kế pipeline, lập lịch, backpressure, xử lý phân tán và hiện thực bằng CompletableFuture hoặc Reactive Streams. Bài này tập trung vào cách đọc trạng thái nhánh và phân vùng để tìm điểm nghẽn trong lúc vận hành.

Sau bài học, bạn có thể:

- Phân biệt branch, operator, edge, partition và consumer.
- Diễn giải trạng thái running, idle, blocked, backpressured, failed và restarting.
- Dùng throughput, latency, queue depth, lag và utilization để tìm bottleneck.
- Phát hiện partition skew bằng phân bố tải thay vì chỉ nhìn trung bình.
- Phân tích fan-out/fan-in và critical path.
- Liên kết metric, trace và log theo pipeline, branch, partition và event.
- Viết truy vấn quan sát và đặt cảnh báo có ngữ cảnh.
- Thực hiện quy trình chẩn đoán từ triệu chứng tới nguyên nhân và xác minh sau sửa.

## 2. Mô hình cần quan sát

Trước khi đọc dashboard, cần thống nhất các thành phần trong graph:

| Thành phần | Ý nghĩa khi chẩn đoán |
|---|---|
| Source | Nơi tạo/đọc dữ liệu; có offset, polling rate hoặc input lag |
| Operator/stage | Một bước xử lý; có processing time, queue, lỗi và concurrency |
| Edge/channel | Đường chuyển dữ liệu; có buffer, demand, serialization và network |
| Branch | Một đường xử lý sau fan-out hoặc một tuyến logic trong graph |
| Fan-out | Một input được phân phối sang nhiều nhánh |
| Fan-in/join | Nhiều nhánh cần hội tụ trước khi downstream tiếp tục |
| Partition | Một phần dữ liệu được chia theo key, range hoặc shard |
| Worker/task | Đơn vị thực thi một hoặc nhiều partition/operator |
| Sink | Nơi ghi hoặc phát kết quả; có commit latency và failure rate |

### 2.1. Branch không đồng nghĩa partition

Branch là đường đi logic trong graph. Partition là cách chia dữ liệu hoặc công việc để xử lý song song. Một branch có thể gồm nhiều operator và mỗi operator có nhiều partition. Một partition không nhất thiết tương ứng một thread hay một process.

Ví dụ nhánh pricing có 8 partition, trong khi nhánh inventory có 4 partition. Hai nhánh vẫn có thể cùng hội tụ tại một join. Nếu pricing partition 3 bị key nóng, toàn bộ join có thể phải chờ dù 7 partition pricing còn lại khỏe.

### 2.2. Logical graph và physical execution

Logical graph mô tả các bước nghiệp vụ và dependency. Physical execution cho biết operator chạy trên worker nào, partition nào, thread/executor nào và edge dùng queue hay network channel.

Khi debug, cần nối hai góc nhìn:

- Logical: bước nào đang chậm hoặc không hoàn tất?
- Physical: task nào, worker nào, partition nào hoặc resource nào đang chịu tải?

Một operator logical duy nhất có thể được triển khai thành nhiều task vật lý. Một worker vật lý cũng có thể chạy nhiều operator.

### 2.3. Ghi lại topology có version

Dashboard nên gắn graph version hoặc deployment version. Khi topology thay đổi, số branch, partition và tên operator có thể thay đổi. So sánh metric trước/sau deployment mà không biết graph version dễ dẫn tới kết luận sai.

## 3. Đọc trạng thái của branch và operator

Runtime khác nhau có thể dùng tên trạng thái khác nhau. Bảng sau là mô hình diễn giải chung; cần đối chiếu với semantics cụ thể của framework.

| Trạng thái quan sát | Ý nghĩa thường gặp | Câu hỏi chẩn đoán |
|---|---|---|
| RUNNING/ACTIVE | Task đang thực thi hoặc được scheduler xem là hoạt động | Nó xử lý dữ liệu hay chỉ giữ thread? |
| IDLE | Không có input hoặc không có công việc sẵn sàng | Source hết dữ liệu hay upstream đang ngừng? |
| WAITING | Chờ dependency, event, lock hoặc tài nguyên | Đang chờ điều gì và chờ bao lâu? |
| BLOCKED | Không thể tiếp tục do lock, buffer, downstream hoặc scheduler | Ai đang giữ tài nguyên/không nhận dữ liệu? |
| BACKPRESSURED | Downstream demand/capacity thấp hơn tốc độ upstream | Queue/lag có tăng và áp lực lan ngược từ đâu? |
| RETRYING | Đang thử lại sau lỗi | Lỗi transient hay retry storm? |
| FAILED | Task đã thất bại | Lỗi gốc, restart count và phạm vi ảnh hưởng? |
| RESTARTING | Runtime đang khởi tạo lại task/partition | Recovery có tiến triển hay lặp restart? |
| COMPLETED | Nhánh/task đã xử lý xong theo contract | Fan-in còn chờ nhánh nào khác? |

### 3.1. RUNNING không có nghĩa là có throughput

Một thread có thể ở trạng thái RUNNABLE nhưng chủ yếu thực hiện spin, serialization, GC-related work hoặc liên tục thử lấy lock. Cần kết hợp trạng thái với completed records, processing latency, CPU time và queue movement.

### 3.2. IDLE có thể là triệu chứng upstream

Operator idle có thể do không có dữ liệu mới, nhưng cũng có thể do upstream bị block, source partition mất kết nối hoặc scheduler chưa cấp task. Hãy kiểm tra input rate và trạng thái edge trước khi kết luận operator không cần capacity.

### 3.3. BLOCKED và BACKPRESSURED khác nhau

Blocked thường chỉ một điều kiện cụ thể ngăn task tiến triển, như lock hoặc tài nguyên. Backpressure là tín hiệu capacity/demand lan truyền từ consumer chậm về producer. Một runtime có thể biểu diễn cả hai bằng cùng trạng thái hoặc metric riêng.

### 3.4. Trạng thái cần có thời gian và chuyển tiếp

Một snapshot trạng thái đơn lẻ có thể gây hiểu nhầm. Hãy xem thời gian ở trạng thái đó, số lần chuyển trạng thái và tốc độ tiến triển. Một task WAITING 5 ms có thể bình thường; WAITING 10 phút kèm queue tăng là dấu hiệu cần điều tra.

## 4. Các metric cơ bản để tìm nút thắt

Không có một metric đơn lẻ xác định bottleneck. Cần xem chúng cùng nhau và theo từng stage/branch/partition.

| Metric | Cách hiểu | Dấu hiệu cần chú ý |
|---|---|---|
| Input rate | Số record/byte đi vào mỗi giây | Giảm đột ngột, lệch giữa partition |
| Output rate | Số record/byte đi ra mỗi giây | Thấp hơn input kéo dài |
| Processing latency | Thời gian xử lý tại stage | p95/p99 tăng ở một stage |
| End-to-end latency | Thời gian từ source tới sink | Tăng dù stage latency có vẻ ổn |
| Queue depth | Số item đang chờ | Tăng liên tục hoặc gần capacity |
| Consumer lag | Khoảng cách giữa vị trí source và vị trí đã xử lý/commit | Lag tăng, không bắt kịp |
| In-flight | Công việc đã nhận nhưng chưa hoàn tất | Tăng không giới hạn |
| Error/retry rate | Lỗi và lần retry trên một đơn vị thời gian | Một partition/branch tăng bất thường |
| Utilization | Mức sử dụng CPU, thread, connection, disk hoặc network | Một resource bão hòa |
| Skew | Độ lệch tải giữa partition | Max/median hoặc p95/p50 lớn |
| Backpressure time | Thời gian upstream bị chặn bởi downstream | Tập trung ở một edge/branch |

### 4.1. Dùng rate thay vì chỉ dùng counter

Counter thường tăng theo thời gian. Muốn biết tốc độ, tính rate trên một cửa sổ phù hợp. So sánh input/output rate trong cùng khoảng thời gian, có tính đến batch, retry và record bị filter.

### 4.2. Latency cần percentile

Average có thể che giấu một số ít request rất chậm. Theo dõi p50, p90, p95 và p99; với workload có tail latency lớn, p99 thường giúp tìm partition hoặc dependency bất thường.

### 4.3. Queue depth cần capacity và xu hướng

Queue depth 500 có thể nhỏ nếu capacity 100.000, nhưng nghiêm trọng nếu capacity 512. Xem cả queue capacity, tốc độ tăng và thời gian item nằm trong queue (queue age).

### 4.4. Lag cần đúng định nghĩa

Lag có thể là số offset chưa xử lý, thời gian event age, số message chưa ack hoặc khoảng cách watermark. Không so sánh trực tiếp các loại lag khác nhau. Dashboard phải ghi rõ đơn vị và vị trí đo.

## 5. Phân biệt bottleneck theo stage và theo edge

Một pipeline có thể chậm do operator xử lý chậm hoặc do dữ liệu không đến được operator.

### 5.1. Operator-bound

Dấu hiệu thường gặp:

- input rate ổn định;
- output rate thấp;
- processing latency cao;
- CPU hoặc GPU utilization cao, hoặc một dependency bên trong stage chậm;
- queue phía trước tăng.

Hướng điều tra: thuật toán, batch size, serialization, lock contention, thread pool, database/API call và mức song song.

### 5.2. Edge-bound

Dấu hiệu:

- operator có thể xử lý nhanh khi có input nhưng thường idle;
- queue/channel hoặc network transfer chậm;
- serialization, compression hoặc copy dữ liệu chiếm nhiều thời gian;
- buffer đầy hoặc demand không đủ.

Hướng điều tra: queue capacity, network, partition routing, batching, buffer ownership và backpressure policy.

### 5.3. Source-bound

Dấu hiệu:

- input rate thấp hơn nhu cầu downstream;
- operator downstream idle;
- source poll latency hoặc broker fetch latency cao;
- số partition nguồn active thấp hoặc có lỗi kết nối.

Không nên tăng worker downstream nếu source không tạo thêm dữ liệu hoặc partition nguồn không thể chia thêm.

### 5.4. Sink-bound

Dấu hiệu:

- output queue trước sink tăng;
- sink commit latency và error rate cao;
- downstream backpressure lan ngược tới operator;
- connection pool hoặc quota external service cạn.

Kiểm tra batching, transaction size, connection pool, rate limit và khả năng scale sink.

## 6. Đọc fan-out/fan-in và critical path

Khi một node phát dữ liệu sang nhiều branch, mỗi branch có thể có latency và throughput khác nhau. Nếu downstream join cần kết quả từ tất cả nhánh, branch chậm nhất thường quyết định thời gian hoàn tất của một nhóm dữ liệu.

### 6.1. Fan-out

Fan-out có thể nhân số lượng công việc. Nếu một event tạo 3 request tới 3 dependency, input rate 2.000 event/s có thể tạo tới 6.000 request/s trước khi tính retry. Theo dõi amplification factor:

\[
Amplification=\frac{Downstream\ operations}{Input\ events}
\]

Amplification tăng bất thường có thể do retry, duplicate delivery hoặc một thay đổi logic làm mỗi input tạo thêm nhiều work.

### 6.2. Fan-in

Join có thể phải chờ tất cả branch, một quorum hoặc một điều kiện timeout. Phải biết chính xác contract của join. Nếu join đợi tất cả, một partition chậm trong một branch có thể kéo dài end-to-end latency.

### 6.3. Critical path

Với graph DAG, critical path là đường có tổng thời gian phụ thuộc lớn nhất theo mô hình thực thi. Không nhất thiết operator có processing time lớn nhất riêng lẻ nằm trên critical path; nhiều stage nhỏ nối tiếp cũng có thể quyết định latency.

Đo:

- thời gian chờ trước khi stage bắt đầu;
- thời gian xử lý;
- thời gian chờ output được downstream nhận;
- thời gian chờ join đủ input;
- thời gian commit sink.

### 6.4. So sánh branch bằng cùng cohort

Không so sánh latency của các branch nếu chúng xử lý các tập event khác nhau hoặc cửa sổ thời gian khác nhau. Gắn correlation/event ID và đo cùng một cohort để biết branch nào làm chậm cùng một giao dịch.

## 7. Partitioning và partition skew

Partitioning chia dữ liệu để tăng song song. Một partition thường được xác định bởi hash key, range, topic partition hoặc shard. Hiệu năng phụ thuộc vào cách key phân bố và mức độ đồng đều của chi phí xử lý.

### 7.1. Skew là gì?

Partition skew xảy ra khi một số partition nhận nhiều dữ liệu hoặc công việc đắt hơn đáng kể so với phần còn lại. Tổng cluster có thể chỉ dùng 40% CPU nhưng một task/partition đã bão hòa và quyết định throughput toàn pipeline.

Ví dụ:

| Partition | Input records/s | CPU utilization | Consumer lag |
|---|---:|---:|---:|
| p0 | 1.000 | 35% | 120 |
| p1 | 980 | 33% | 100 |
| p2 | 1.050 | 38% | 140 |
| p3 | 5.800 | 99% | 48.000 |
| p4 | 1.020 | 36% | 110 |
| p5 | 990 | 34% | 105 |

Trong ví dụ, p3 có lượng input cao hơn nhiều. Tăng số worker chung có thể không giúp nếu key của p3 vẫn được định tuyến vào cùng một partition.

### 7.2. Đo độ lệch

Có thể dùng:

\[
SkewRatio=\frac{Max(Partition\ Load)}{Median(Partition\ Load)}
\]

Hoặc hệ số biến thiên:

\[
CV=\frac{StandardDeviation(Partition\ Load)}
{Mean(Partition\ Load)}
\]

SkewRatio dễ giải thích khi tìm partition nóng; CV giúp theo dõi mức phân tán toàn bộ. Cần tính trên metric phù hợp như records/s, bytes/s, processing time hoặc lag; record count đơn thuần không phản ánh record có chi phí khác nhau.

### 7.3. Hot key

Một key có lưu lượng rất cao có thể dồn về một partition nếu partitioning dùng hash(key). Kiểm tra top key theo event count, byte size và processing cost. Không đưa raw key có độ cardinality cao vào label metric; dùng top-key report hoặc sampling có kiểm soát.

### 7.4. Uneven processing cost

Ngay cả khi record count đồng đều, một số record có thể kích hoạt join lớn, lookup chậm hoặc payload nặng. Theo dõi processing time theo loại operation, key group hoặc event class.

## 8. Xác định nguyên nhân partition skew

Các nguyên nhân thường gặp:

- key phân bố lệch hoặc có một tenant lớn;
- partition key có cardinality thấp;
- hash function hoặc range boundary không cân bằng;
- một partition chứa record payload lớn hơn;
- một partition gọi dependency chậm hoặc bị rate limit;
- worker được gán partition có CPU/memory/network yếu hơn;
- rebalance làm partition chuyển worker liên tục;
- partition có poison event gây retry;
- state của một key group quá lớn hoặc state backend truy cập chậm.

### 8.1. Phân biệt hot partition với slow worker

Nếu cùng partition vẫn chậm sau khi chuyển sang worker khỏe, khả năng cao là data skew hoặc state/key issue. Nếu nhiều partition trên cùng worker đều chậm, kiểm tra host resource, GC, disk, network và executor.

### 8.2. Kiểm tra rebalance

Partition movement có thể gây tạm dừng, state restore và network transfer. Theo dõi số lần rebalance, duration, assignment churn và recovery time. Một hệ thống có throughput trung bình tốt nhưng rebalance liên tục vẫn có thể có latency rất xấu.

### 8.3. Kiểm tra state size

Partition có state lớn có thể tốn thời gian snapshot/restore, gây checkpoint duration dài và tăng recovery time. Theo dõi state bytes, key count, checkpoint bytes và restore duration theo operator/partition.

## 9. Backpressure lan truyền qua graph

Backpressure xảy ra khi consumer không thể nhận dữ liệu nhanh bằng tốc độ producer tạo ra. Với graph có nhiều stage, áp lực có thể lan ngược từ sink tới source.

```mermaid
flowchart LR
    S["Source"] --> A["Operator A"]
    A --> B["Operator B"]
    B --> K["Slow sink"]
    K -. "capacity exhausted" .-> B
    B -. "queue full / demand low" .-> A
    A -. "pause or reduce demand" .-> S
```

### 9.1. Phân biệt backpressure thật và queue tăng

Queue tăng là dấu hiệu producer nhanh hơn consumer trong một khoảng thời gian. Backpressure là cơ chế phản ứng để giới hạn tốc độ hoặc lượng in-flight. Một hệ thống có queue tăng nhưng không có cơ chế backpressure có thể tiếp tục nhận dữ liệu cho tới khi hết memory.

### 9.2. Đo áp lực theo edge

Theo dõi:

- queue depth và capacity;
- enqueue/dequeue rate;
- oldest item age;
- demand/requested count nếu API có;
- time blocked on submit/send;
- dropped/rejected item count;
- in-flight requests.

### 9.3. Một nhánh chậm có thể chặn nhánh khác

Nếu fan-out dùng một nguồn chung và policy yêu cầu tất cả subscriber nhận đủ, subscriber chậm có thể làm producer chờ hoặc buffer đầy. Nếu các branch độc lập và có buffer riêng, branch nhanh có thể tiếp tục tạm thời. Hãy đọc semantics của operator multicast/join thay vì giả định mọi graph đều cô lập.

### 9.4. Backpressure và partition skew kết hợp

Một partition nóng có thể làm consumer của partition đó chậm; queue của partition tăng; upstream partition bị backpressure. Nếu metric chỉ tổng hợp theo operator, hiện tượng này có thể trông như toàn operator chậm. Luôn drill down tới partition và edge.

## 10. Metric và label cho observability

Metric cần trả lời câu hỏi vận hành nhưng cũng phải kiểm soát cardinality.

### 10.1. Bộ metric gợi ý

| Metric | Type thường dùng | Label nên có |
|---|---|---|
| `dataflow_records_in_total` | Counter | pipeline, operator, branch, partition |
| `dataflow_records_out_total` | Counter | pipeline, operator, branch, partition |
| `dataflow_processing_seconds` | Histogram | pipeline, operator, branch |
| `dataflow_queue_depth` | Gauge | pipeline, edge, partition |
| `dataflow_queue_capacity` | Gauge | pipeline, edge |
| `dataflow_consumer_lag` | Gauge | pipeline, source, partition |
| `dataflow_inflight_records` | Gauge | pipeline, operator, partition |
| `dataflow_errors_total` | Counter | pipeline, operator, error_class |
| `dataflow_retries_total` | Counter | pipeline, operator, retry_reason |
| `dataflow_backpressure_seconds_total` | Counter | pipeline, operator, edge |
| `dataflow_partition_state_bytes` | Gauge | pipeline, operator, partition |
| `dataflow_checkpoint_duration_seconds` | Histogram | pipeline, checkpoint_type |

Tên metric chỉ là ví dụ. Khi triển khai, tuân thủ naming convention và instrumentation của hệ thống đang dùng.

### 10.2. Label cardinality

Các label như event_id, request_id, raw customer_id hoặc full URL có thể tạo hàng triệu time series. Dùng label có tập giá trị hữu hạn như pipeline, operator, branch, status, error_class và partition ID trong phạm vi có kiểm soát.

Với hot key, dùng log/trace sampling hoặc top-N diagnostic report thay vì tạo metric series cho mọi key.

### 10.3. Histogram bucket

Chọn bucket latency theo SLO thực tế. Nếu SLO là p99 dưới 500 ms, bucket cần đủ độ phân giải quanh 500 ms. Bucket quá thưa làm percentile khó diễn giải; quá nhiều bucket tăng storage và query cost.

### 10.4. Metric cần metadata

Gắn deployment version, graph version, worker pool và environment vào resource metadata hoặc label có cardinality thấp. Điều này giúp so sánh trước/sau deploy và phân biệt môi trường.

## 11. Tracing và log theo branch/partition

Metric cho biết xu hướng; trace cho biết đường đi của một event; log giải thích quyết định và lỗi cụ thể.

### 11.1. Trace context

Giữ trace ID và span context xuyên qua async boundary, queue và worker transfer. Mỗi stage có thể tạo span hoặc event span với:

- operator/branch name;
- partition hoặc shard ID;
- event/correlation ID ở dạng an toàn;
- queue wait duration;
- processing duration;
- dependency call duration;
- retry count và outcome.

Không tạo span riêng cho mọi record ở throughput rất cao nếu chi phí quá lớn; dùng sampling, batch span hoặc exemplar theo khả năng tracing system.

### 11.2. Log có cấu trúc

Log nên có timestamp, severity, pipeline, graph version, operator, branch, partition, worker, event/correlation ID, attempt và error class. Dùng structured field để lọc, tránh chỉ ghép chuỗi message tự do.

### 11.3. Không log payload nhạy cảm

Payload có thể chứa thông tin cá nhân, token hoặc dữ liệu nghiệp vụ. Dùng event ID, schema version, field summary hoặc hash khi cần correlation. Redact dữ liệu nhạy cảm trước khi ghi log.

### 11.4. Nối metric với trace

Histogram exemplar hoặc liên kết từ dashboard tới trace mẫu giúp chuyển từ “p99 branch B tăng” sang “event này chờ 4 giây ở queue trước operator C”. Exemplar cần sampling để không làm metric cardinality tăng.

## 12. Truy vấn metric để tìm bottleneck

Ví dụ dưới đây dùng cú pháp PromQL và tên metric minh họa ở mục trước. Cần điều chỉnh label và metric theo instrumentation thực tế.

### 12.1. Input/output rate theo operator

```promql
sum by (pipeline, operator) (
  rate(dataflow_records_in_total[5m])
)
```

So sánh với output:

```promql
sum by (pipeline, operator) (
  rate(dataflow_records_out_total[5m])
)
```

Output thấp hơn input kéo dài có thể do filter có chủ đích, batching, queue tăng hoặc operator không theo kịp. Cần so sánh với semantics của stage.

### 12.2. Queue depth theo edge/partition

```promql
max by (pipeline, edge, partition) (
  dataflow_queue_depth
)
```

Xem queue tăng theo thời gian, không chỉ một snapshot. Queue gần capacity và oldest item age tăng là tín hiệu mạnh hơn queue depth riêng lẻ.

### 12.3. p95 processing latency theo branch

```promql
histogram_quantile(
  0.95,
  sum by (le, pipeline, branch) (
    rate(dataflow_processing_seconds_bucket[5m])
  )
)
```

### 12.4. Phát hiện partition lệch

```promql
max by (pipeline, operator) (
  rate(dataflow_records_in_total[5m])
)
/
clamp_min(
  avg by (pipeline, operator) (
    rate(dataflow_records_in_total[5m])
  ),
  0.001
)
```

Tỷ lệ max/average cao gợi ý skew nhưng cần xem thêm median, record cost và key distribution. Nếu partition có lưu lượng bằng nhau nhưng processing time khác nhau, nguyên nhân có thể là dependency hoặc state size.

### 12.5. Error rate theo branch

```promql
sum by (pipeline, branch, error_class) (
  rate(dataflow_errors_total[5m])
)
```

Không alert chỉ theo tổng error count nếu pipeline có traffic rất khác nhau. Có thể cần error ratio trên số record đã xử lý và một ngưỡng tối thiểu về volume.

## 13. Dùng Little's Law để hiểu queue và latency

Trong một hệ thống ổn định, Little's Law cho quan hệ:

\[
L=\lambda W
\]

Trong đó:

- L: số công việc trung bình đang ở trong hệ thống (WIP);
- λ: throughput trung bình (record/giây);
- W: thời gian trung bình một công việc ở trong hệ thống.

Ví dụ, nếu pipeline giữ trung bình 2.000 record in-flight và xử lý 1.000 record/s, thời gian lưu trú trung bình xấp xỉ 2 giây, với giả định hệ thống ổn định và đo cùng một ranh giới.

### 13.1. Khi hệ thống không ổn định

Nếu queue đang tăng liên tục, không thể dùng một snapshot L và λ để kết luận W ổn định. Hãy xem xu hướng queue, input/output rate và oldest item age. Little's Law là quan hệ đo lường cho hệ thống ổn định, không phải công thức dự báo chính xác trong mọi tình huống overload.

### 13.2. Queue age đôi khi hữu ích hơn queue depth

Queue 10.000 item có thể bình thường nếu xử lý rất nhanh, nhưng một item cũ nhất đã chờ 20 phút có thể vi phạm SLA. Theo dõi age/lag và phân vị thời gian chờ để nhận diện dữ liệu bị mắc kẹt.

## 14. Quy trình chẩn đoán từ triệu chứng

Đi theo thứ tự để thu hẹp phạm vi trước khi thay đổi capacity.

1. **Xác định impact:** pipeline nào, graph version nào, từ khi nào, SLO nào bị ảnh hưởng?
2. **Kiểm tra end-to-end:** input rate, output rate, latency, error ratio và backlog.
3. **Khoanh vùng stage:** tìm operator/branch có latency, queue hoặc retry bất thường.
4. **Drill down partition:** so sánh max, median, p95 và lag của từng partition.
5. **Xác định resource/dependency:** CPU, memory/GC, thread pool, connection pool, network, disk, database/API.
6. **Đọc trace/log:** chọn event đại diện và theo dõi queue wait, processing, retry, join và sink commit.
7. **Nêu giả thuyết:** ví dụ một hot key làm partition p7 bão hòa.
8. **Thử thay đổi nhỏ:** điều chỉnh key distribution, concurrency, batch hoặc dependency limit trong môi trường phù hợp.
9. **Đo lại:** xác nhận queue giảm, throughput tăng, tail latency và error rate không xấu đi.
10. **Lưu bằng chứng:** graph version, query, trace, thay đổi và kết quả trước/sau.

### 14.1. Không scale mù

Tăng worker có thể giúp operator-bound workload nhưng không giải quyết hot key bị pin vào một partition. Tăng concurrency có thể làm database quá tải hơn. Tăng queue capacity có thể chỉ trì hoãn memory exhaustion. Hãy xác định resource giới hạn trước khi scale.

### 14.2. Thay đổi một biến mỗi lần

Khi có thể, chỉ thay đổi một yếu tố trong mỗi thử nghiệm. Nếu cùng lúc tăng worker, batch size, queue capacity và connection pool, sẽ khó biết thay đổi nào tạo tác động.

## 15. Case study: một branch làm chậm toàn pipeline

Giả sử pipeline xử lý đơn hàng:

```text
Source -> Validate -> Fan-out
                     |-> Inventory lookup --\
                     |-> Pricing lookup -----+-> Join -> Persist
                     |-> Fraud score --------/
```

Dashboard cho thấy:

| Nhánh | p95 latency | Input rate | Queue age | Trạng thái |
|---|---:|---:|---:|---|
| Inventory | 80 ms | 2.000/s | 15 ms | RUNNING |
| Pricing | 110 ms | 2.000/s | 20 ms | RUNNING |
| Fraud | 1.8 s | 2.000/s | 1.2 s | BACKPRESSURED |

Join đợi cả ba nhánh. Fraud là nhánh có tail latency và queue age lớn nhất.

### 15.1. Drill down partition

Fraud có 8 partition. p6 có input 5 lần median, CPU 98%, queue tăng; 7 partition còn lại có CPU dưới 45%. Trace cho thấy nhiều event cùng merchant key đi vào p6 và lookup feature store chậm.

### 15.2. Giả thuyết

Một merchant key nóng làm tải dồn vào p6; feature store cho key đó cũng chậm. Tăng số worker không tự chia key nếu partitioner vẫn ánh xạ key vào p6.

### 15.3. Thử nghiệm

- đo top key và processing cost;
- xác nhận semantics có cho phép tách hot key bằng sub-key/salting không;
- kiểm tra feature lookup có thể cache hoặc batch không;
- đặt giới hạn concurrency để không làm feature store quá tải;
- thử ở staging và đối chiếu kết quả nghiệp vụ.

### 15.4. Xác minh sau thay đổi

So sánh p95/p99 fraud latency, p6 queue age, skew ratio, feature-store error rate, end-to-end latency và output correctness. Nếu latency giảm nhưng kết quả fraud không còn đúng do thay đổi grouping semantics, thay đổi không đạt.

## 16. Điều chỉnh sau khi đã tìm ra bottleneck

Biện pháp phụ thuộc nguyên nhân:

| Nguyên nhân | Biện pháp có thể thử | Rủi ro cần đo |
|---|---|---|
| Operator CPU-bound | Tối ưu thuật toán, batch, tăng parallelism | CPU contention, ordering |
| Blocking I/O trong event loop | Tách executor/pool cho blocking work | Thread growth, queue |
| Slow external dependency | Cache, batch, rate limit, connection tuning | Stale data, quota |
| Hot partition/key | Repartition, key salting, split hot key | Ordering/state semantics |
| Network/serialization | Batch, compression, data locality | Latency, CPU |
| Queue capacity quá nhỏ | Điều chỉnh buffer có giới hạn | Memory usage, latency |
| Unbounded queue | Đặt bound và backpressure | Producer slowdown |
| Fan-in chờ branch chậm | Tối ưu branch, timeout/quorum nếu nghiệp vụ cho phép | Partial result correctness |
| Retry storm | Backoff, jitter, retry budget, circuit breaker | Recovery delay |
| State backend chậm | Tối ưu key/state layout, checkpoint, storage | Restore compatibility |

### 16.1. Repartition không phải thuốc chữa mọi skew

Nếu skew do một key duy nhất, hash partitioning vẫn đưa key đó vào một partition. Key salting có thể chia tải nhưng làm thay đổi grouping và yêu cầu bước merge lại. Chỉ áp dụng khi nghiệp vụ cho phép và state có thể tổng hợp an toàn.

### 16.2. Timeout và partial result

Nếu fan-in chờ tất cả branch, timeout/quorum có thể giảm latency nhưng thay đổi semantics. Chỉ dùng khi nghiệp vụ định nghĩa rõ nhánh nào optional, dữ liệu thiếu được biểu diễn thế nào và có reconciliation sau đó hay không.

## 17. Alert và dashboard có ngữ cảnh

Một dashboard hữu ích nên có nhiều mức drill-down:

- **Pipeline overview:** input/output rate, end-to-end p50/p95/p99, backlog, error ratio, deployment version.
- **Graph view:** node/edge status, queue, backpressure, branch latency và critical path.
- **Branch view:** input/output rate, processing latency, retry, dependency duration.
- **Partition view:** lag, queue age, load, state size, worker assignment và skew.
- **Resource view:** CPU, memory/GC, disk, network, thread/connection pool.
- **Trace/log view:** event cụ thể đi qua graph và lỗi phát sinh.

### 17.1. Alert theo triệu chứng và thời gian

Ví dụ alert:

- end-to-end p99 vượt SLO liên tục;
- consumer lag tăng trong nhiều cửa sổ;
- queue age vượt ngưỡng;
- một partition có skew ratio cao kéo dài;
- output/input ratio thấp bất thường;
- branch retry/error ratio tăng;
- checkpoint/restore duration vượt ngân sách.

Alert cần có threshold, duration, severity, owner và link tới dashboard/runbook. Tránh alert chỉ vì một snapshot ngắn hoặc một partition tạm thời nhận burst.

### 17.2. Alert theo ratio

Error count 100 có ý nghĩa khác khi traffic là 1.000 record và 10 triệu record. Dùng error ratio, nhưng kết hợp minimum traffic để tránh chia cho mẫu số quá nhỏ.

### 17.3. Không alert trên raw high-cardinality key

Alert theo partition hoặc operator có giới hạn. Với raw key, tạo diagnostic report/top-N hoặc trace sample, tránh tạo một alert/time series cho từng customer.

## 18. Ví dụ Java: instrumentation theo stage và partition

Ví dụ sau cho thấy một wrapper đo số record, thời gian xử lý và lỗi theo operator/partition. Metrics interface là abstraction; có thể nối với Micrometer, OpenTelemetry metrics hoặc hệ thống nội bộ.

```java
interface PipelineMetrics {
    void recordInput(String operator, int partition);
    void recordOutput(String operator, int partition);
    void recordProcessingNanos(
            String operator, int partition, long nanos);
    void recordFailure(
            String operator, int partition, String errorClass);
}

@FunctionalInterface
interface ThrowingFunction<T, R> {
    R apply(T value) throws Exception;
}

final class InstrumentedStage {
    private final PipelineMetrics metrics;
    private final String operator;

    InstrumentedStage(PipelineMetrics metrics, String operator) {
        this.metrics = metrics;
        this.operator = operator;
    }

    <T, R> R process(
            int partition,
            T input,
            ThrowingFunction<T, R> operation) throws Exception {
        metrics.recordInput(operator, partition);
        long started = System.nanoTime();
        try {
            R output = operation.apply(input);
            metrics.recordOutput(operator, partition);
            return output;
        } catch (Exception failure) {
            metrics.recordFailure(
                    operator,
                    partition,
                    failure.getClass().getSimpleName());
            throw failure;
        } finally {
            metrics.recordProcessingNanos(
                    operator,
                    partition,
                    System.nanoTime() - started);
        }
    }
}
```

Wrapper này đo thời gian xử lý đồng bộ trong operation. Nếu operation chỉ tạo CompletableFuture rồi trả về ngay, metric sẽ đo thời gian tạo future chứ không đo thời gian computation hoàn tất. Với async stage, cần gắn timer vào completion callback và bảo đảm callback không làm thay đổi outcome.

Trong production, PipelineMetrics nên là adapter non-blocking và không ném RuntimeException vào processing path. Lỗi exporter/registry không được làm hỏng record đang xử lý; có thể đếm lỗi telemetry bằng một kênh dự phòng độc lập.

### 18.1. Instrumentation cho async stage

```java
import java.util.concurrent.CompletableFuture;
import java.util.function.BiConsumer;

static <T> CompletableFuture<T> observeCompletion(
        CompletableFuture<T> source,
        BiConsumer<T, Throwable> observer) {
    long started = System.nanoTime();
    return source.whenComplete((value, error) -> {
        long elapsed = System.nanoTime() - started;
        try {
            observer.accept(value, error);
        } catch (RuntimeException observationFailure) {
            try {
                safeReport(observationFailure);
            } catch (RuntimeException ignored) {
                // Observer and fallback reporting must not escape.
            }
        }
        try {
            recordAsyncDuration(elapsed);
        } catch (RuntimeException metricsFailure) {
            try {
                safeReport(metricsFailure);
            } catch (RuntimeException ignored) {
                // Metrics reporting must not change the future outcome.
            }
        }
    });
}
```

Đây là ví dụ minh họa; cần import CompletableFuture và BiConsumer. `recordAsyncDuration` và `safeReport` là hàm của ứng dụng. Observer phải best-effort và không ném lỗi trở lại completion path; không thực hiện blocking I/O trong callback.

## 19. Những sai lầm thường gặp khi đọc dashboard

| Sai lầm | Vì sao sai | Cách kiểm tra tốt hơn |
|---|---|---|
| Chỉ nhìn CPU toàn cluster | Một partition có thể bão hòa trong khi tổng CPU thấp | Drill down worker/task/partition |
| Dùng average latency | Che giấu tail latency | Xem p95/p99 và trace |
| Thấy RUNNING rồi kết luận khỏe | Thread có thể không tạo output | So input/output, queue và processing |
| Thấy IDLE rồi tăng worker | Có thể source hoặc upstream không phát dữ liệu | Kiểm tra source/edge state |
| Chỉ nhìn queue depth | Không biết queue capacity và age | Xem depth, capacity, oldest age, rate |
| Scale worker để sửa hot key | Key vẫn có thể nằm trên một partition | Đo key distribution và partitioner |
| Tăng buffer vô hạn | Chỉ trì hoãn overload và gây OOM | Buffer bounded, backpressure, spill/drop policy |
| Retry mọi lỗi | Tạo retry storm và giữ poison event | Phân loại lỗi, budget, DLQ |
| Alert theo raw event ID | Cardinality tăng không giới hạn | Dùng aggregate và trace sampling |
| So sánh hai graph version khác nhau | Topology/partition có thể đã đổi | Lọc theo deployment/graph version |
| Chỉ nhìn branch average | Một partition chậm có thể bị che | Xem partition distribution trong branch |
| Tối ưu trước khi có baseline | Không chứng minh được cải thiện | Đo trước/sau cùng workload |

## 20. Checklist điều tra bottleneck

Khi pipeline chậm hoặc lag tăng, thu thập theo thứ tự:

- [ ] Xác định pipeline, graph version, thời điểm bắt đầu và SLO bị ảnh hưởng.
- [ ] So sánh input/output rate, end-to-end latency và backlog.
- [ ] Xác định branch có latency, retry hoặc backpressure cao nhất.
- [ ] Kiểm tra operator và edge: processing time, queue depth, queue age, demand.
- [ ] So sánh partition bằng max/median, p95/p50, lag và state size.
- [ ] Tìm hot key hoặc record class có processing cost cao.
- [ ] Kiểm tra worker resource, thread/connection pool và external dependency.
- [ ] Mở trace đại diện để xác nhận queue wait, processing và dependency duration.
- [ ] Viết giả thuyết có thể kiểm chứng và thử một thay đổi nhỏ.
- [ ] Đo lại correctness, throughput, tail latency, error rate và resource usage.
- [ ] Lưu query, trace, graph version, thay đổi và kết quả vào incident record.

## 21. Bài tập tự thực hành

**Bài 1 — Operator hay source?** Một operator có CPU thấp, input rate bằng 0 và trạng thái IDLE. Cần kiểm tra những thành phần nào trước khi tăng worker?

**Bài 2 — Partition skew.** Sáu partition có input rate lần lượt 1.000, 1.020, 980, 1.050, 990 và 5.800 record/s. Partition nào cần điều tra? Vì sao CPU tổng cluster có thể vẫn thấp?

**Bài 3 — Fan-in.** Ba branch có p95 latency 80 ms, 120 ms và 1.4 s. Join đợi cả ba. Branch nào chi phối latency và metric nào giúp xác nhận?

**Bài 4 — Queue.** Queue depth giữ ổn định ở 10.000 nhưng oldest item age tăng liên tục. Có thể kết luận queue đang khỏe không? Cần xem metric nào?

**Bài 5 — Little's Law.** Hệ thống ổn định có throughput 2.500 record/s và WIP trung bình 5.000 record. Thời gian lưu trú trung bình xấp xỉ bao nhiêu?

**Bài 6 — Hot key.** Tăng worker từ 8 lên 16 nhưng một partition vẫn bão hòa vì tất cả event của một tenant đi cùng key. Nêu hai hướng giải quyết và điều kiện cần kiểm tra trước khi áp dụng.

**Bài 7 — Backpressure.** Sink giảm tốc độ ghi, queue upstream tăng và source bị pause. Đây là dấu hiệu gì? Khi nào cần kiểm tra queue bound hoặc spill-to-disk?

**Bài 8 — Metric cardinality.** Vì sao không nên dùng customerId hoặc eventId làm label Prometheus? Có thể dùng gì thay thế?

**Bài 9 — Async instrumentation.** Một method trả CompletableFuture trong 1 ms nhưng future hoàn tất sau 2 giây. Timer đặt quanh lời gọi method đang đo điều gì? Cần đo thế nào để biết completion latency?

**Bài 10 — Chẩn đoán tổng hợp.** Fraud branch có p99 cao, một partition có queue age lớn, CPU partition đó gần 100%, trace cho thấy lookup feature store chậm. Hãy nêu giả thuyết, dữ liệu cần xác minh và một thử nghiệm an toàn.

### Gợi ý đáp án

- **Bài 1:** Kiểm tra source input rate, source partition status, edge queue/demand, upstream blocked/failed và scheduler assignment. Operator idle có thể chỉ vì không có input.
- **Bài 2:** p3 với 5.800 record/s. Tổng CPU có thể thấp vì chỉ một task/worker/partition bão hòa còn các worker khác rảnh.
- **Bài 3:** Branch 3 với 1,4 giây. Xem cùng cohort trace, branch queue wait, processing latency và join wait time.
- **Bài 4:** Không. Queue age tăng cho thấy record cũ bị mắc kẹt hoặc drain rate không theo kịp; xem enqueue/dequeue rate, capacity, consumer lag và processing latency.
- **Bài 5:** Theo L = λW, W = 5.000 / 2.500 = 2 giây.
- **Bài 6:** Có thể salting/splitting hot key hoặc xử lý hot tenant bằng lane riêng; phải kiểm tra ordering, keyed state, aggregate merge và idempotency trước khi thay đổi.
- **Bài 7:** Backpressure đang truyền ngược từ sink. Kiểm tra capacity, queue age, in-flight, memory và spill policy để tránh queue tăng vô hạn.
- **Bài 8:** Cardinality tạo quá nhiều time series. Dùng pipeline/operator/branch/partition/error_class có giới hạn; dùng trace/log/top-N report cho customer/event cụ thể.
- **Bài 9:** Timer quanh lời gọi method chỉ đo thời gian tạo/nhận future. Đo completion bằng whenComplete hoặc instrumentation tại executor/task kết thúc, đồng thời bảo vệ observer khỏi làm đổi outcome.
- **Bài 10:** Giả thuyết hot tenant key làm p6 quá tải và feature store lookup chậm. Xác minh top key, per-partition rate/latency, feature-store latency/error/quota và worker assignment. Thử cache/batch hoặc tách hot key ở staging với kiểm tra ordering/state, giới hạn concurrency và so sánh correctness cùng p99.

## 22. Tổng kết

Muốn tìm bottleneck trong dataflow graph, cần đọc đồng thời trạng thái branch, operator, edge và partition. RUNNING không bảo đảm có throughput; IDLE có thể bắt nguồn từ source; BACKPRESSURED thường chỉ ra capacity của downstream; một partition nóng có thể quyết định throughput dù tổng cluster còn dư tài nguyên.

Trong **DATAFLOW_PROGRAMMING**, hãy kết hợp input/output rate, latency percentile, queue depth/age, lag, in-flight, retry và resource utilization. Theo dõi branch qua fan-out/fan-in để tìm critical path, drill down partition để phát hiện skew, rồi dùng trace/log xác nhận nguyên nhân. Chỉ scale hoặc repartition sau khi hiểu key distribution, dependency và semantics ordering/state. Đo trước/sau cùng workload, kiểm tra correctness và lưu bằng chứng để biến sự cố thành tri thức vận hành có thể lặp lại.
