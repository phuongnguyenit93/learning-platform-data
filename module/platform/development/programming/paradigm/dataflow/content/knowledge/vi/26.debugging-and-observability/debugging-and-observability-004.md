# Quan sát thông lượng, độ trễ và thời gian chờ từng nút

Trong một dataflow graph, tổng thời gian xử lý của pipeline có thể tăng dù từng node vẫn báo “đang chạy”. Một node có thể xử lý nhanh nhưng nhận dữ liệu chậm; node khác có thể nhận dữ liệu nhanh nhưng chờ lâu trong queue; một node gọi API bất đồng bộ có thể giữ nhiều operation in-flight dù gần như không chiếm worker thread. Nếu chỉ đo thời gian toàn pipeline, rất khó xác định nút thắt nằm ở đâu.

Muốn gỡ lỗi hiệu quả, cần đo từng node theo cùng một mô hình: **số phần tử đi vào/đi ra, throughput, queue wait, thời gian thực thi, thời gian hoàn tất stage bất đồng bộ, số operation in-flight và độ trễ end-to-end**. Các số đo này giúp phân biệt node xử lý chậm, scheduler quá tải, downstream bị nghẽn và nguồn phát không đủ dữ liệu.

Bài này trình bày cách đo lường theo node, giải thích histogram và percentile, áp dụng Little’s Law để liên hệ throughput với thời gian chờ, thiết kế metric/tracing có cardinality phù hợp và minh họa bằng Java 17. Ví dụ dùng `System.nanoTime()` để đo thời lượng, instrument một `CompletionStage` và in thống kê theo từng node.

## 1. Một node có nhiều loại thời gian

Một node thường có ít nhất ba mốc:

1. **Submitted/enqueued:** phần tử được node nhận hoặc được đưa vào executor/queue.
2. **Started:** node bắt đầu gọi logic xử lý.
3. **Completed:** kết quả của node hoàn tất theo contract.

Từ ba mốc đó có thể tính:

\[
T_{queue} = T_{started} - T_{enqueued}
\]

\[
T_{stage} = T_{completed} - T_{started}
\]

\[
T_{node} = T_{completed} - T_{enqueued}
              = T_{queue} + T_{stage}
\]

```mermaid
sequenceDiagram
    participant P as Previous node
    participant Q as Node queue
    participant N as Current node
    participant D as Downstream
    P->>Q: submit item
    Note over Q: queue wait
    Q->>N: start processing
    Note over N: stage duration
    N->>D: complete output
```

**Queue wait** là thời gian phần tử chờ trước khi node bắt đầu xử lý. **Stage duration** là thời gian từ lúc node bắt đầu cho đến khi kết quả stage hoàn tất. **Node latency** bao gồm cả hai.

Ba khoảng thời gian trên có ý nghĩa khác nhau. Một node có stage duration thấp nhưng queue wait cao thường thiếu worker hoặc bị executor/queue quá tải. Một node có queue wait thấp nhưng stage duration cao có thể đang thực hiện transform nặng hoặc chờ dependency bên ngoài.

### 1.1. Ví dụ phân biệt các loại thời gian

Giả sử một event có số đo:

| Mốc | Thời gian |
| --- | ---: |
| Enqueued | 10:00:00.000 |
| Started | 10:00:00.080 |
| Completed | 10:00:00.230 |

Khi đó:

- Queue wait: 80 ms.
- Stage duration: 150 ms.
- Node latency: 230 ms.

Nếu chỉ ghi “node mất 230 ms”, ta chưa biết 80 ms đến từ queue hay 150 ms đến từ xử lý.

### 1.2. Stage bất đồng bộ cần thêm một khái niệm

Với một processor trả về `CompletionStage<R>`, method `process(input)` có thể trả về future rất nhanh, trong khi future chỉ hoàn tất sau khi HTTP request hoặc database call kết thúc.

Nên phân biệt:

- **Executor queue wait:** từ lúc submit callback đến lúc worker bắt đầu chạy callback.
- **Dispatch/worker occupancy:** thời gian worker thực thi callback cho đến khi callback trả về CompletionStage.
- **Logical stage duration:** từ lúc callback bắt đầu đến khi CompletionStage hoàn tất, có thể bao gồm network wait hoặc timer wait.
- **End-to-end node latency:** từ lúc node nhận input đến lúc stage hoàn tất.

Logical stage duration không phải CPU time. Nếu node gọi API mất 200 ms nhưng chỉ dùng worker 1 ms để gửi request và đăng ký callback, stage duration xấp xỉ 200 ms còn worker occupancy chỉ khoảng 1 ms. Cả hai số đo đều hữu ích và trả lời hai câu hỏi khác nhau.

## 2. Throughput của từng node

Throughput cho biết node hoàn thành bao nhiêu phần tử trong một đơn vị thời gian:

\[
Throughput = \frac{CompletedItems}{ElapsedTime}
\]

Ví dụ, node hoàn tất 12.000 record trong 60 giây:

\[
Throughput = 12.000 / 60 = 200 \text{ records/s}
\]

Nên đo riêng:

- Input rate: số record được nhận mỗi giây.
- Output rate: số record được phát/ghi nhận mỗi giây.
- Completion rate: số operation kết thúc thành công hoặc thất bại mỗi giây.
- Error/reject rate: số operation thất bại hoặc bị từ chối mỗi giây.

Với filter, output rate thấp hơn input rate có thể là hành vi đúng. Với map một-một, output count thường gần bằng input count sau khi loại trừ lỗi. Với flat-map, một input có thể tạo nhiều output; cần biết fan-out ratio.

### 2.1. Input rate và completion rate lệch nhau

Nếu input đến nhanh hơn output hoàn tất trong thời gian dài:

```mermaid
xychart-beta
    x-axis ["t1", "t2", "t3", "t4", "t5"]
    y-axis "records/s" 0 --> 1000
    line [300, 450, 600, 750, 900]
    line [300, 350, 400, 450, 500]
```

Khoảng cách giữa hai đường biểu diễn lượng công việc đang tích lũy. Nếu queue có giới hạn, hệ thống cuối cùng phải tạo backpressure, reject hoặc chuyển dữ liệu sang durable buffer.

### 2.2. Throughput không nói lên latency

Hai node đều có throughput 500 records/s nhưng latency có thể rất khác:

- Node A xử lý mỗi record trong 2 ms, chạy nhiều record đồng thời.
- Node B mất 500 ms mỗi record nhưng có đủ concurrency để đạt cùng throughput.

Throughput cao không có nghĩa từng record được xử lý nhanh. Luôn xem throughput cùng queue wait, stage duration và in-flight.

### 2.3. Đo theo cửa sổ thời gian

Counter tích lũy từ lúc process khởi động hữu ích để biết tổng số event. Để đo throughput hiện tại, lấy rate của counter trong cửa sổ ổn định, ví dụ 1 phút hoặc 5 phút. Cửa sổ quá ngắn làm biểu đồ dao động; cửa sổ quá dài che mất sự cố ngắn.

## 3. Độ trễ từng node và end-to-end latency

Độ trễ của node là thời gian từ lúc node nhận input đến khi kết quả node hoàn tất theo contract. End-to-end latency là thời gian từ lúc event vào graph đến lúc output cuối được xác nhận.

Ví dụ graph:

```mermaid
flowchart LR
    S["Source"] --> A["Parse"]
    A --> B["Enrich"]
    B --> C["Aggregate"]
    C --> D["Sink commit"]
```

Một event có thể có:

| Node | Queue wait | Stage duration | Node latency |
| --- | ---: | ---: | ---: |
| Parse | 2 ms | 3 ms | 5 ms |
| Enrich | 10 ms | 120 ms | 130 ms |
| Aggregate | 4 ms | 8 ms | 12 ms |
| Sink | 20 ms | 30 ms | 50 ms |

Nếu graph tuần tự cho event này, thời gian node cộng lại khoảng 197 ms. Với graph có nhánh song song, join, buffering hoặc batching, end-to-end latency không đơn giản bằng tổng latency của mọi node; nó phụ thuộc đường đi thực tế và thời điểm join hoàn tất.

### 3.1. Đo p50, p95 và p99

Average latency có thể che giấu tail latency. Ví dụ 99 record mất 10 ms và một record mất 2 giây; average vẫn có thể trông chấp nhận được trong khi một số request bị chậm nghiêm trọng.

| Thống kê | Ý nghĩa |
| --- | --- |
| p50 | Một nửa operation hoàn tất không quá thời gian này |
| p90 | 90% operation hoàn tất không quá thời gian này |
| p95 | 95% operation hoàn tất không quá thời gian này |
| p99 | 99% operation hoàn tất không quá thời gian này |
| max | Giá trị lớn nhất quan sát được; nhạy với outlier |

Đối với pipeline phục vụ latency-sensitive workload, nên theo dõi p50/p95/p99 theo node và end-to-end. Histogram thường phù hợp hơn summary nếu cần tổng hợp percentile từ nhiều instance.

### 3.2. Vì sao histogram cần bucket phù hợp?

Nếu mọi latency đều nằm trong khoảng 0–10 ms nhưng bucket bắt đầu từ 1 giây, histogram không đủ độ phân giải. Nếu bucket quá chi tiết trên mọi node và label, số time series có thể tăng rất lớn.

Chọn bucket theo SLO và đặc tính workload, ví dụ:

- 1 ms, 2 ms, 5 ms, 10 ms, 25 ms, 50 ms.
- 100 ms, 250 ms, 500 ms.
- 1 s, 2.5 s, 5 s.

Đây chỉ là ví dụ. API call có deadline 2 giây và CPU transform có mục tiêu 5 ms cần bucket khác nhau.

## 4. Queue depth, queue wait và in-flight

Ba chỉ số này bổ sung cho nhau:

- **Queue depth:** số phần tử đang chờ trong queue tại thời điểm quan sát.
- **Queue wait:** thời gian một phần tử đã chờ trước khi bắt đầu.
- **In-flight:** số operation đã nhận nhưng chưa hoàn tất.

Queue depth là gauge, không phải counter. Nó có thể tăng và giảm. Queue wait là distribution theo từng operation. In-flight là số công việc đang tồn tại trong node, gồm cả đang chạy và có thể đang chờ bất đồng bộ.

### 4.1. Phân biệt in-flight với active worker

Một worker gửi HTTP request rồi trả về event loop có thể không còn bận CPU, nhưng logical operation vẫn chưa hoàn tất. Do đó:

- Active worker count đo số worker thread đang thực thi callback.
- In-flight count đo số operation đã nhận nhưng chưa hoàn tất.

Với async I/O, in-flight có thể lớn hơn active worker rất nhiều. Nếu chỉ nhìn thread count, ta có thể bỏ sót hàng nghìn request đang chờ dependency.

### 4.2. Queue wait tăng nhưng stage duration ổn định

Đây thường là dấu hiệu:

- Worker pool thiếu capacity.
- Queue quá lớn khiến công việc chờ lâu.
- Một số callback blocking chiếm worker.
- Executor dùng chung đang cạnh tranh với node khác.

Giải pháp có thể là tách executor, giảm admission rate, tăng capacity có kiểm soát hoặc sửa callback blocking. Tăng queue size chỉ trì hoãn lúc quá tải và có thể làm latency xấu hơn.

### 4.3. Stage duration tăng nhưng queue wait thấp

Hãy kiểm tra:

- CPU utilization và GC pause.
- Thời gian chờ database/API.
- Connection pool wait.
- Lock contention.
- Retry/backoff.
- Payload lớn hoặc skew theo key.
- Downstream response time.

### 4.4. Queue depth bằng 0 không có nghĩa node khỏe

Queue có thể bằng 0 vì source không phát dữ liệu, hoặc vì node xử lý ngay mọi thứ. Hãy đọc queue depth cùng input rate, completion rate và in-flight. Nếu input rate cũng bằng 0, node có thể đang idle chứ không phải khỏe.

## 5. Little’s Law: liên hệ throughput, in-flight và latency

Little’s Law mô tả một hệ thống ổn định:

\[
L = \lambda W
\]

Trong đó:

- \(L\): số phần tử trung bình trong hệ thống (in-flight).
- \(\lambda\): throughput trung bình (phần tử/giây).
- \(W\): thời gian trung bình một phần tử ở trong hệ thống (giây).

Ví dụ node có throughput 200 records/s và trung bình 50 record đang in-flight:

\[
W = L / \lambda = 50 / 200 = 0.25s
\]

Thời gian trung bình trong node khoảng 250 ms.

Little’s Law hữu ích để kiểm tra tính nhất quán của metric và ước lượng concurrency cần thiết. Tuy nhiên, nó giả định hệ thống ổn định trong khoảng đo và cần cùng ranh giới đo cho L, λ, W. Không lấy queue depth của một stage rồi ghép với end-to-end throughput của toàn graph để tính latency của stage.

### 5.1. Queueing và service time

Với một node đơn giản:

\[
W = W_{queue} + W_{service}
\]

Nếu trung bình queue có 20 item và throughput 100 item/s, queue wait trung bình gần 200 ms trong điều kiện ổn định:

\[
W_{queue} \approx 20 / 100 = 0.2s
\]

Đây là ước lượng từ Little’s Law cho phần queue, không phải phép đo trực tiếp từng item.

### 5.2. Khi hệ thống không ổn định

Nếu input rate liên tục cao hơn service capacity, queue không có trạng thái ổn định. Little’s Law không thể được dùng để dự báo một latency ổn định; queue và in-flight sẽ tăng cho đến khi có backpressure, reject hoặc cạn tài nguyên.

## 6. Đo thời gian đúng trong Java

### 6.1. Dùng System.nanoTime cho duration

Để đo thời lượng trong cùng JVM, dùng:

```java
long startedAt = System.nanoTime();
doWork();
long elapsedNanos = System.nanoTime() - startedAt;
```

`System.nanoTime()` là đồng hồ đơn điệu phù hợp đo duration. Không dùng `System.currentTimeMillis()` để đo thời lượng ngắn vì đồng hồ wall-clock có thể bị điều chỉnh.

Không so sánh giá trị `nanoTime()` giữa hai process hoặc hai máy. Giá trị này chỉ có ý nghĩa để lấy hiệu trong cùng môi trường JVM. Với distributed trace, dùng span duration do tracing SDK ghi nhận trong từng process.

### 6.2. Đo queue wait của Executor

Có thể bọc Runnable khi submit:

```java
long enqueuedAt = System.nanoTime();
executor.execute(() -> {
    long startedAt = System.nanoTime();
    long queueWait = startedAt - enqueuedAt;
    recordQueueWait(queueWait);
    task.run();
});
```

Queue wait ở đây là thời gian từ lúc gọi `execute` đến khi task bắt đầu. Nó không bao gồm thời gian task chờ ở một queue nội bộ khác trong thư viện HTTP hoặc database driver.

### 6.3. Đo stage trả về CompletionStage

Nếu operation trả về future, không được ghi nhận hoàn tất ngay sau khi gọi method:

```java
long startedAt = System.nanoTime();
CompletionStage<Result> stage = operation.apply(input);

stage.whenComplete((result, error) -> {
    long duration = System.nanoTime() - startedAt;
    recordStageDuration(duration, error);
});
```

Đoạn này tính logical stage duration đến lúc future hoàn tất. Nó bao gồm thời gian chờ I/O nếu future đại diện cho toàn bộ I/O operation.

### 6.4. Tránh đo nhầm thời gian

| Sai lầm | Vấn đề |
| --- | --- |
| Dừng timer ngay sau khi nhận future | Chỉ đo thời gian tạo future, không đo operation |
| Dùng currentTimeMillis cho latency ngắn | Bị ảnh hưởng bởi độ phân giải và điều chỉnh clock |
| Trừ nanoTime từ hai máy | Hai monotonic clock không cùng miền |
| Đo queue wait bằng thời gian từ lúc event vào graph | Bao gồm cả các node trước đó |
| Cộng latency của mọi node trong graph song song | Có thể đếm trùng thời gian chồng lấp |
| Gọi in-flight là active threads | Sai với async operation đang chờ I/O |

## 7. Bộ metric nên có cho mỗi node

Một bộ metric cơ bản:

| Metric | Loại | Ý nghĩa |
| --- | --- | --- |
| `dataflow_node_input_total` | Counter | Tổng input được nhận |
| `dataflow_node_output_total` | Counter | Tổng output được phát |
| `dataflow_node_succeeded_total` | Counter | Operation hoàn tất thành công |
| `dataflow_node_failed_total` | Counter | Operation thất bại |
| `dataflow_node_rejected_total` | Counter | Operation bị từ chối do quá tải |
| `dataflow_node_queue_wait_seconds` | Histogram | Thời gian chờ trước khi bắt đầu |
| `dataflow_node_dispatch_seconds` | Histogram | Thời gian worker chạy callback để tạo/nhận stage |
| `dataflow_node_stage_duration_seconds` | Histogram | Thời gian logical stage đến khi hoàn tất |
| `dataflow_node_end_to_end_seconds` | Histogram | Thời gian từ lúc node nhận đến lúc hoàn tất |
| `dataflow_node_in_flight` | Gauge | Operation đang chờ hoàn tất |
| `dataflow_node_queue_depth` | Gauge | Số item đang chờ |
| `dataflow_node_active_workers` | Gauge | Worker đang thực thi |
| `dataflow_node_retry_total` | Counter | Số lần retry |
| `dataflow_node_backpressure_seconds` | Histogram | Thời gian chờ capacity/request |

Không phải node nào cũng cần tất cả metric. Ví dụ filter cần input/output count và selectivity; sink cần commit latency và error; async HTTP node cần in-flight, dependency latency và retry count.

### 7.1. Selectivity và fan-out

Với filter:

\[
Selectivity = \frac{OutputCount}{InputCount}
\]

Nếu node nhận 10.000 event và phát 2.000 event, selectivity là 20%. Nếu output giảm bất thường, có thể predicate thay đổi hoặc input schema bị lỗi.

Với flat-map, fan-out ratio có thể lớn hơn 1:

\[
FanOut = \frac{OutputCount}{AcceptedInputCount}
\]

Fan-out tăng có thể làm downstream quá tải dù input rate không đổi.

### 7.2. Đặt tên và label

Metric nên có label tĩnh, ít giá trị:

- `graph`: tên graph hoặc pipeline.
- `node`: tên node ổn định trong graph.
- `operation`: loại operation ở tập giá trị hữu hạn.
- `outcome`: success, failure, rejected.
- `environment`: môi trường triển khai.

Không dùng event ID, user ID, order ID, trace ID, exception message hoặc URL có query làm label metric. Những giá trị này tạo cardinality rất cao và có thể làm hệ thống metrics quá tải. Dùng trace/log để lưu thông tin định danh cụ thể.

## 8. Histogram và percentile với Prometheus

Một histogram lưu số lượng quan sát theo bucket, tổng thời lượng và số lần quan sát. Với Prometheus client, một histogram thường tạo các series:

- `_bucket`: số quan sát nhỏ hơn hoặc bằng giới hạn bucket.
- `_sum`: tổng thời lượng quan sát.
- `_count`: tổng số lần quan sát.

Ví dụ truy vấn throughput thành công theo node:

```promql
sum by (graph, node) (
  rate(dataflow_node_succeeded_total[5m])
)
```

Tổng completion rate, tính cả success và failure:

```promql
sum by (graph, node) (
  rate(dataflow_node_succeeded_total[5m])
  + rate(dataflow_node_failed_total[5m])
)
```

P95 stage duration:

```promql
histogram_quantile(
  0.95,
  sum by (le, graph, node) (
    rate(dataflow_node_stage_duration_seconds_bucket[5m])
  )
)
```

P99 queue wait:

```promql
histogram_quantile(
  0.99,
  sum by (le, graph, node) (
    rate(dataflow_node_queue_wait_seconds_bucket[5m])
  )
)
```

Số operation in-flight hiện tại:

```promql
sum by (graph, node) (dataflow_node_in_flight)
```

Tỷ lệ lỗi:

```promql
sum by (graph, node) (rate(dataflow_node_failed_total[5m]))
/
clamp_min(
  sum by (graph, node) (
    rate(dataflow_node_succeeded_total[5m])
    + rate(dataflow_node_failed_total[5m])
  ),
  1
)
```

Mẫu số tính cả operation thành công và thất bại. Operation bị executor reject được theo dõi riêng; nếu muốn tính reject vào error ratio, hãy cộng `rejected_total` theo đúng định nghĩa request đã nhận của hệ thống.

### 8.1. P95 không phải average của các P95

Không lấy p95 của từng instance rồi tính trung bình để có p95 toàn cluster. Hãy aggregate histogram bucket trước, sau đó tính quantile trên histogram tổng hợp.

### 8.2. Counter reset

Counter có thể reset khi process restart. Dùng `rate()` hoặc `increase()` để xử lý counter reset theo cách Prometheus hỗ trợ; không tự lấy chênh lệch raw counter giữa hai lần scrape.

## 9. Distributed tracing theo node

Metrics cho biết node nào chậm trên diện rộng. Trace giúp tìm một event cụ thể đi qua những stage nào và mất thời gian ở đâu.

Một trace có thể có span:

```mermaid
flowchart LR
    R["ingest event"] --> P["parse"]
    P --> V["validate"]
    V --> E["enrich API"]
    E --> A["aggregate"]
    A --> S["sink commit"]
```

Mỗi span nên có:

- Tên node ổn định.
- Start/end time.
- Parent/child relationship.
- Status success/error.
- Các attribute ít cardinality như graph, node, partition class.
- Event cho retry, timeout hoặc backpressure khi cần.

Không nên tạo span cho từng thao tác rất nhỏ nếu overhead lớn hơn giá trị quan sát. Có thể sampling trace theo tỷ lệ, tăng sampling cho lỗi hoặc tail-based sampling để giữ trace chậm.

### 9.1. Context propagation qua async boundary

Khi một stage chuyển sang executor khác, trace context cần được truyền qua callback. Không giả định `ThreadLocal` tự động tồn tại trên worker thread khác. Dùng OpenTelemetry context propagation hoặc wrapper phù hợp framework.

### 9.2. Queue wait trong trace

Nếu cần thấy thời gian chờ executor, có thể tạo event/span riêng cho queue wait hoặc ghi timestamp enqueued/started trong cùng process. Không gộp queue wait vào remote call span vì hai vấn đề cần cách xử lý khác nhau.

### 9.3. Trace không thay metrics

Trace hữu ích để điều tra một request hoặc event. Metrics hữu ích để biết xu hướng và cảnh báo. Logs cung cấp chi tiết sự kiện. Ba công cụ bổ sung nhau:

| Công cụ | Trả lời câu hỏi |
| --- | --- |
| Metrics | Node nào đang chậm, lỗi tăng hay throughput giảm? |
| Traces | Một event cụ thể đã đi qua đâu và chờ bao lâu? |
| Logs | Lỗi cụ thể là gì, input/partition nào liên quan? |

## 10. Structured logging và correlation

Log theo cấu trúc để có thể lọc theo graph/node/outcome:

```json
{
  "timestamp": "2026-12-06T10:15:30.123Z",
  "level": "WARN",
  "graph": "order-enrichment",
  "node": "customer-lookup",
  "event": "stage_slow",
  "duration_ms": 840,
  "queue_wait_ms": 12,
  "outcome": "success",
  "trace_id": "example-trace-id",
  "partition": "orders-03"
}
```

Đây là cấu trúc minh họa; trace ID và partition thực tế phải đến từ runtime. Không ghi payload nhạy cảm hoặc secret vào log. Với volume lớn, log mọi record sẽ tạo chi phí và có thể che mất tín hiệu; ưu tiên log lỗi, slow operation và sample có kiểm soát.

## 11. Dashboard và cách chẩn đoán bottleneck

Một dashboard theo graph nên có các hàng:

1. End-to-end throughput và p95/p99 latency.
2. Input/output rate theo node.
3. Queue depth và queue wait theo node.
4. Stage duration p50/p95/p99.
5. In-flight và active worker.
6. Failure, rejection, retry và backpressure.
7. Dependency latency/connection pool.

### 11.1. Mẫu chẩn đoán

| Quan sát | Khả năng nguyên nhân | Hướng kiểm tra |
| --- | --- | --- |
| Queue wait tăng, stage duration ổn định | Thiếu worker hoặc executor queue quá tải | Active workers, queue capacity, blocking callback |
| Stage duration tăng, queue wait ổn định | Node hoặc dependency chậm | CPU, GC, DB/API latency, lock |
| In-flight tăng liên tục, completion rate thấp | Operation treo hoặc downstream chậm | Timeout, connection pool, future không hoàn tất |
| Input rate > output rate lâu dài | Capacity thấp hoặc backpressure chưa hiệu quả | Queue growth, reject, admission control |
| Rejection tăng đột ngột | Executor/queue đầy | Queue capacity, traffic burst, dependency quota |
| Throughput giảm cùng CPU 100% | CPU-bound bottleneck | Profile, allocation, worker count |
| Throughput giảm, CPU thấp, I/O wait cao | Blocking I/O/dependency bottleneck | DB pool, API, network, disk |
| P99 tăng nhưng p50 ổn định | Tail latency, key skew hoặc retry | Partition-level metrics, trace slow sample |
| Queue depth bằng 0 và input rate bằng 0 | Source idle hoặc không có dữ liệu | Source health, schedule, consumer assignment |
| Sink nhanh nhưng end-to-end chậm | Bottleneck ở upstream hoặc join | Trace theo event và node latency |

### 11.2. Skew theo partition/key

Một graph có thể đạt throughput trung bình tốt nhưng một partition bị chậm do key nóng. Metrics chỉ theo node sẽ che giấu skew. Có thể dùng nhóm partition có cardinality hữu hạn hoặc sampling để xem phân bố; tránh label theo từng customer ID.

### 11.3. Join và fan-in

Node join chờ nhiều nhánh. Latency của join thường bị quyết định bởi nhánh đến muộn nhất. Đo:

- Arrival time từng input branch.
- Wait time giữa nhánh đầu và nhánh cuối.
- Số join đang pending.
- Timeout/late/missing branch count.

Nếu chỉ đo thời gian xử lý logic join sau khi đủ dữ liệu, ta bỏ lỡ thời gian chờ nhánh còn lại.

## 12. Alerting dựa trên SLO và xu hướng

Alert nên dựa trên tác động người dùng hoặc mục tiêu pipeline:

- End-to-end p95/p99 vượt SLO liên tục.
- Error ratio vượt ngưỡng.
- Throughput thấp bất thường khi source có dữ liệu.
- Queue wait hoặc queue depth tăng kéo dài.
- In-flight tăng mà completion không theo kịp.
- Rejection/backpressure tăng vượt ngưỡng.
- Checkpoint lag hoặc watermark lag tăng.

Không nên cảnh báo chỉ vì queue depth lớn trong một khoảnh khắc ngắn. Dùng cửa sổ thời gian, độ bền của tín hiệu và baseline theo workload. Một node idle có queue depth 0 không cần alert quá tải.

### 12.1. Phân biệt cảnh báo triệu chứng và nguyên nhân

End-to-end latency cao là triệu chứng. Queue wait cao ở node enrich có thể chỉ ra nguyên nhân gần hơn. Alert tốt nên dẫn người vận hành đến dashboard/traces của node liên quan thay vì chỉ phát thông báo chung.

## 13. Ví dụ Java 17: instrument một CompletionStage theo node

Ví dụ dưới đây đo riêng:

- Số operation submit, complete, fail và reject.
- Queue wait từ lúc gọi process đến khi executor bắt đầu callback.
- Dispatch time mà worker dùng để gọi operation và nhận CompletionStage.
- Logical stage duration đến khi CompletionStage hoàn tất.
- End-to-end node latency từ lúc submit đến lúc stage hoàn tất.
- In-flight và maximum in-flight.

Các số trung bình trong demo giúp hiểu cách tính. Production nên ghi duration vào histogram backend để tính p50/p95/p99; không tự lưu mọi sample trong memory.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.LongAdder;
import java.util.function.Function;

public class DataflowNodeObservabilityDemo {
    record RawOrder(String orderId, String customerId) {}
    record NormalizedOrder(String orderId, String customerId) {}
    record EnrichedOrder(
            String orderId,
            String customerId,
            String riskLabel) {}

    static final class NodeMetrics {
        private final String node;
        private final LongAdder submitted = new LongAdder();
        private final LongAdder completed = new LongAdder();
        private final LongAdder failed = new LongAdder();
        private final LongAdder rejected = new LongAdder();
        private final LongAdder queueWaitTotal = new LongAdder();
        private final LongAdder dispatchTotal = new LongAdder();
        private final LongAdder stageDurationTotal = new LongAdder();
        private final LongAdder endToEndTotal = new LongAdder();
        private final LongAdder started = new LongAdder();
        private final AtomicInteger inFlight = new AtomicInteger();
        private final AtomicInteger maxInFlight = new AtomicInteger();
        private final AtomicLong maxQueueWait = new AtomicLong();
        private final AtomicLong maxStageDuration = new AtomicLong();

        NodeMetrics(String node) {
            this.node = Objects.requireNonNull(node);
        }

        void onSubmitted() {
            submitted.increment();
            int current = inFlight.incrementAndGet();
            maxInFlight.accumulateAndGet(current, Math::max);
        }

        void onStarted(long queueWaitNanos) {
            started.increment();
            queueWaitTotal.add(queueWaitNanos);
            maxQueueWait.accumulateAndGet(queueWaitNanos, Math::max);
        }

        void onDispatchReturned(long dispatchNanos) {
            dispatchTotal.add(dispatchNanos);
        }

        void onFinished(
                long stageNanos,
                long endToEndNanos,
                Throwable error) {
            stageDurationTotal.add(stageNanos);
            endToEndTotal.add(endToEndNanos);
            maxStageDuration.accumulateAndGet(stageNanos, Math::max);
            if (error == null) {
                completed.increment();
            } else {
                failed.increment();
            }
            inFlight.decrementAndGet();
        }

        void onRejected() {
            rejected.increment();
            inFlight.decrementAndGet();
        }

        String snapshot() {
            long startedCount = started.sum();
            long finishedCount = completed.sum() + failed.sum();
            double averageQueueMs = startedCount == 0
                    ? 0.0
                    : queueWaitTotal.sum() / 1_000_000.0 / startedCount;
            double averageDispatchMs = startedCount == 0
                    ? 0.0
                    : dispatchTotal.sum() / 1_000_000.0 / startedCount;
            double averageStageMs = finishedCount == 0
                    ? 0.0
                    : stageDurationTotal.sum() / 1_000_000.0 / finishedCount;
            double averageNodeMs = finishedCount == 0
                    ? 0.0
                    : endToEndTotal.sum() / 1_000_000.0 / finishedCount;

            return String.format(
                    Locale.ROOT,
                    "%s submitted=%d completed=%d failed=%d rejected=%d "
                            + "inFlight=%d maxInFlight=%d "
                            + "avgQueueMs=%.2f maxQueueMs=%.2f "
                            + "avgDispatchMs=%.2f avgStageMs=%.2f "
                            + "maxStageMs=%.2f avgNodeMs=%.2f",
                    node,
                    submitted.sum(),
                    completed.sum(),
                    failed.sum(),
                    rejected.sum(),
                    inFlight.get(),
                    maxInFlight.get(),
                    averageQueueMs,
                    maxQueueWait.get() / 1_000_000.0,
                    averageDispatchMs,
                    averageStageMs,
                    maxStageDuration.get() / 1_000_000.0,
                    averageNodeMs);
        }
    }

    static final class InstrumentedProcessor<I, O> {
        private final Executor executor;
        private final Function<I, CompletionStage<O>> operation;
        private final NodeMetrics metrics;

        InstrumentedProcessor(
                Executor executor,
                Function<I, CompletionStage<O>> operation,
                NodeMetrics metrics) {
            this.executor = Objects.requireNonNull(executor);
            this.operation = Objects.requireNonNull(operation);
            this.metrics = Objects.requireNonNull(metrics);
        }

        CompletionStage<O> process(I input) {
            long enqueuedAt = System.nanoTime();
            metrics.onSubmitted();
            CompletableFuture<O> result = new CompletableFuture<>();

            try {
                executor.execute(() -> {
                    long startedAt = System.nanoTime();
                    metrics.onStarted(startedAt - enqueuedAt);

                    try {
                        CompletionStage<O> stage =
                                Objects.requireNonNull(
                                        operation.apply(input),
                                        "operation returned null stage");
                        long dispatchReturnedAt = System.nanoTime();
                        metrics.onDispatchReturned(
                                dispatchReturnedAt - startedAt);

                        stage.whenComplete((value, error) -> {
                            long completedAt = System.nanoTime();
                            metrics.onFinished(
                                    completedAt - startedAt,
                                    completedAt - enqueuedAt,
                                    error);
                            if (error != null) {
                                result.completeExceptionally(unwrap(error));
                            } else {
                                result.complete(value);
                            }
                        });
                    } catch (RuntimeException error) {
                        long completedAt = System.nanoTime();
                        metrics.onDispatchReturned(
                                completedAt - startedAt);
                        metrics.onFinished(
                                completedAt - startedAt,
                                completedAt - enqueuedAt,
                                error);
                        result.completeExceptionally(error);
                    }
                });
            } catch (RejectedExecutionException error) {
                metrics.onRejected();
                result.completeExceptionally(error);
            }

            return result;
        }
    }

    static Throwable unwrap(Throwable error) {
        while (error instanceof CompletionException
                && error.getCause() != null) {
            error = error.getCause();
        }
        return error;
    }

    static ThreadFactory namedFactory(String prefix) {
        AtomicInteger sequence = new AtomicInteger();
        return task -> new Thread(
                task, prefix + "-" + sequence.incrementAndGet());
    }

    static ThreadPoolExecutor boundedPool(String name, int workers) {
        return new ThreadPoolExecutor(
                workers,
                workers,
                0L,
                TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(32),
                namedFactory(name),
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

    static void shutdown(ScheduledExecutorService executor) {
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
        ThreadPoolExecutor cpuExecutor = boundedPool("cpu", 2);
        ThreadPoolExecutor ioDispatchExecutor = boundedPool("io-dispatch", 2);
        ScheduledExecutorService remoteSimulator =
                java.util.concurrent.Executors.newScheduledThreadPool(2);

        NodeMetrics normalizeMetrics = new NodeMetrics("normalize");
        NodeMetrics enrichMetrics = new NodeMetrics("enrich");
        NodeMetrics sinkMetrics = new NodeMetrics("sink");

        InstrumentedProcessor<RawOrder, NormalizedOrder> normalize =
                new InstrumentedProcessor<>(
                        cpuExecutor,
                        raw -> CompletableFuture.completedFuture(
                                new NormalizedOrder(
                                        raw.orderId().strip().toUpperCase(Locale.ROOT),
                                        raw.customerId().strip().toUpperCase(Locale.ROOT))),
                        normalizeMetrics);

        InstrumentedProcessor<NormalizedOrder, EnrichedOrder> enrich =
                new InstrumentedProcessor<>(
                        ioDispatchExecutor,
                        order -> {
                            CompletableFuture<EnrichedOrder> future =
                                    new CompletableFuture<>();
                            remoteSimulator.schedule(
                                    () -> future.complete(
                                            new EnrichedOrder(
                                                    order.orderId(),
                                                    order.customerId(),
                                                    "LOW")),
                                    40,
                                    TimeUnit.MILLISECONDS);
                            return future;
                        },
                        enrichMetrics);

        InstrumentedProcessor<EnrichedOrder, String> sink =
                new InstrumentedProcessor<>(
                        ioDispatchExecutor,
                        order -> {
                            System.out.println("SINK " + order);
                            return CompletableFuture.completedFuture("stored");
                        },
                        sinkMetrics);

        try {
            List<RawOrder> input = List.of(
                    new RawOrder("o-101", "customer-1"),
                    new RawOrder("o-102", "customer-2"),
                    new RawOrder("o-103", "customer-3")
            );

            List<CompletableFuture<String>> results = new ArrayList<>();
            for (RawOrder raw : input) {
                CompletableFuture<String> result =
                        normalize.process(raw)
                                .thenCompose(enrich::process)
                                .thenCompose(sink::process)
                                .toCompletableFuture();
                results.add(result);
            }

            CompletableFuture.allOf(
                    results.toArray(CompletableFuture<?>[]::new)).join();

            System.out.println(normalizeMetrics.snapshot());
            System.out.println(enrichMetrics.snapshot());
            System.out.println(sinkMetrics.snapshot());
            System.out.println(
                    "ioDispatch queueDepth="
                            + ioDispatchExecutor.getQueue().size()
                            + " activeWorkers="
                            + ioDispatchExecutor.getActiveCount());
        } finally {
            shutdown(cpuExecutor);
            shutdown(ioDispatchExecutor);
            shutdown(remoteSimulator);
        }
    }
}
```

Lưu thành `DataflowNodeObservabilityDemo.java`, biên dịch và chạy bằng JDK 17+:

```text
javac DataflowNodeObservabilityDemo.java
java DataflowNodeObservabilityDemo
```

Output có dạng; thứ tự các dòng SINK có thể thay đổi do các nhánh chạy đồng thời:

```text
SINK EnrichedOrder[orderId=O-101, customerId=CUSTOMER-1, riskLabel=LOW]
SINK EnrichedOrder[orderId=O-102, customerId=CUSTOMER-2, riskLabel=LOW]
SINK EnrichedOrder[orderId=O-103, customerId=CUSTOMER-3, riskLabel=LOW]
normalize submitted=3 completed=3 failed=0 rejected=0 inFlight=0 ...
enrich submitted=3 completed=3 failed=0 rejected=0 inFlight=0 ...
sink submitted=3 completed=3 failed=0 rejected=0 inFlight=0 ...
ioDispatch queueDepth=0 activeWorkers=0
```

Thời gian thực tế phụ thuộc scheduler và máy chạy; không nên kiểm tra test bằng cách assert một con số latency cố định.

### Phân tích ví dụ

- `process` ghi nhận thời điểm enqueue bằng `System.nanoTime`.
- `executor.execute` tạo ranh giới để đo queue wait.
- `operation.apply` chạy khi worker bắt đầu; thời gian đến lúc nhận CompletionStage là dispatch/worker occupancy.
- `whenComplete` ghi logical stage duration khi operation thực sự hoàn tất.
- `inFlight` tăng khi submit và giảm khi complete, fail hoặc bị executor reject.
- `CompletableFuture` nối ba node; mỗi node có bộ metric riêng.
- `enrich` mô phỏng remote I/O bất đồng bộ bằng ScheduledExecutorService. Worker dispatch không bị giữ trong toàn bộ 40 ms chờ.
- Queue depth và active worker được đọc riêng từ ThreadPoolExecutor.

Demo dùng số liệu tổng hợp và max để minh họa; nó không lưu histogram sample và không tính percentile. Production nên gửi duration vào metrics backend như Micrometer/Prometheus histogram, đồng thời giới hạn admission để tránh nhận quá nhiều future cùng lúc.

## 14. Giới hạn đo lường và overhead

Instrumentation cũng tiêu thụ CPU, memory và network. Nếu đo quá chi tiết, công cụ quan sát có thể làm thay đổi chính hệ thống đang đo.

Một số nguyên tắc:

- Dùng counter/gauge/histogram cho số liệu tổng hợp.
- Không lưu mọi duration sample trong một list không giới hạn.
- Sample trace theo policy; ưu tiên trace lỗi/chậm nếu hỗ trợ tail sampling.
- Tránh log mọi event trong pipeline throughput cao.
- Dùng label cardinality thấp.
- Không serialize payload chỉ để đo latency.
- Đo overhead của instrumentation trong benchmark riêng.
- Đồng bộ scrape interval với độ dài sự cố cần phát hiện.

### 14.1. Metric theo node và theo partition

Metric theo node thường đủ cho dashboard tổng quan. Khi cần điều tra skew, có thể chia partition thành một tập nhóm hữu hạn hoặc ghi thông tin chi tiết trong trace/log. Tránh label theo từng key người dùng nếu số lượng key lớn.

### 14.2. Clock và distributed systems

`nanoTime` chỉ dùng để đo duration trong cùng process. Với event đi qua nhiều máy:

- Tạo span ở mỗi process và truyền trace context.
- Dùng duration của từng span thay vì trừ monotonic timestamp giữa máy.
- Đồng bộ wall clock để hỗ trợ correlation, nhưng không giả định clock các máy hoàn toàn chính xác.
- Phân biệt thời gian event xảy ra với thời gian hệ thống xử lý event.

## 15. Bài tập áp dụng

### Bài 1 — Tách queue wait và stage duration

Một node nhận event lúc 09:00:00.000, bắt đầu lúc 09:00:00.150 và hoàn tất lúc 09:00:00.210. Tính queue wait, stage duration và node latency.

**Gợi ý:** 150 ms, 60 ms và 210 ms.

### Bài 2 — Xác định bottleneck

Queue wait p95 tăng từ 5 ms lên 400 ms, nhưng stage duration p95 vẫn ở 20 ms. Nên kiểm tra gì trước?

**Gợi ý:** Executor queue, active worker, blocking callback, pool sharing và input burst.

### Bài 3 — Async I/O

Node gửi HTTP request mất 300 ms nhưng callback gửi request chỉ mất 2 ms. Nên đo metric nào?

**Gợi ý:** Dispatch/worker occupancy khoảng 2 ms và logical stage duration khoảng 300 ms; theo dõi thêm in-flight và dependency latency.

### Bài 4 — Little’s Law

Một node ổn định ở 400 records/s và có trung bình 80 operation in-flight. Ước lượng thời gian trung bình trong node.

**Gợi ý:** \(W = 80 / 400 = 0.2s\), tức khoảng 200 ms nếu các đại lượng dùng cùng ranh giới đo.

### Bài 5 — Tail latency

P50 là 12 ms nhưng p99 là 1,8 giây. Average không quá cao. Điều này gợi ý điều gì?

**Gợi ý:** Một nhóm nhỏ operation bị chậm; kiểm tra key skew, retry, timeout, dependency tail latency và queueing.

### Bài 6 — Metric cardinality

Có nên thêm eventId hoặc customerId làm label cho histogram latency không?

**Gợi ý:** Không. Dùng label ổn định như graph/node/outcome; event ID và customer ID nên nằm trong trace/log có kiểm soát.

## 16. Checklist quan sát một dataflow graph

Trước khi đưa graph vào production, hãy xác định:

1. Mỗi node có input/output counter chưa?
2. Throughput được đo theo cửa sổ thời gian nào?
3. Queue wait và stage duration có tách riêng không?
4. Async stage có đo đến lúc CompletionStage hoàn tất không?
5. Worker occupancy có tách khỏi logical in-flight không?
6. Có gauge queue depth, active worker và in-flight không?
7. Có histogram p50/p95/p99 với bucket phù hợp SLO không?
8. Có đo reject, retry, failure và backpressure không?
9. Metric label có cardinality thấp không?
10. Trace context có qua các async boundary không?
11. Có thể tìm một event từ source đến sink qua trace/log không?
12. Dashboard có chỉ ra node đầu tiên bắt đầu chậm không?
13. Alert có dựa trên SLO và tín hiệu kéo dài không?
14. Clock dùng để đo duration có đúng phạm vi process không?
15. Instrumentation overhead đã được đánh giá chưa?

## 17. Tổng kết

Quan sát dataflow graph cần tách **throughput, queue wait, dispatch time, logical stage duration, in-flight và end-to-end latency**. Queue wait cao thường chỉ ra vấn đề scheduler hoặc capacity; stage duration cao hướng đến logic node hoặc dependency; in-flight tăng liên tục báo hiệu operation chưa hoàn tất kịp.

Counter cho biết số lượng, gauge cho biết trạng thái hiện tại, histogram cho biết phân bố latency. Metrics giúp phát hiện xu hướng, trace giúp theo dõi một event qua nhiều node và structured log cung cấp chi tiết để điều tra. Little’s Law liên hệ throughput, in-flight và latency khi hệ thống ổn định.

Một hệ thống quan sát tốt phải cho biết **node nào chậm, phần thời gian nằm ở queue hay xử lý, và bottleneck đang lan sang stage nào**. Đo đúng ranh giới async và giữ cardinality thấp giúp số liệu có ích mà không làm hệ thống quá tải thêm.
