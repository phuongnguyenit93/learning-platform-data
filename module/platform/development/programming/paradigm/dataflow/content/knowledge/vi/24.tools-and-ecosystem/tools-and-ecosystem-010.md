# Đọc mô hình thực thi thay vì suy luận từ giao diện pipeline

## Mục tiêu bài học

Một pipeline được vẽ bằng node và đường nối có thể trông giống nhau nhưng chạy theo những cách rất khác. Một đường nối có thể là lời gọi hàm trực tiếp, một queue trong bộ nhớ, một message channel, một network shuffle hoặc một durable log. Một node có thể chạy trên event loop, thread pool, task slot hoặc worker phân tán. Giao diện đồ họa thường mô tả cấu trúc logic; nó không tự cho biết toàn bộ execution model.

Trong **Dataflow Programming**, cần đọc cách runtime kích hoạt operator, lập lịch công việc, truyền dữ liệu, giới hạn buffer, quản lý state và phục hồi khi lỗi. Bài học này đưa ra một khung phân tích để hiểu pipeline đang chạy thế nào trước khi chọn cấu hình hoặc đưa vào production.

Sau bài học, người học có thể:

- Phân biệt graph logic với physical execution plan.
- Xác định cách source kích hoạt pipeline: push, pull, polling, schedule hay demand.
- Phân tích node chạy đồng bộ, bất đồng bộ, theo event loop hay thread pool.
- Xác định edge là direct call, in-memory queue, network channel hay durable log.
- Đọc parallelism, concurrency, task scheduling và operator chaining.
- Kiểm tra buffer, backpressure, queue capacity và overflow policy.
- Xác định ordering, partition key, event time và state ownership.
- Hiểu failure boundary, retry, checkpoint, replay và delivery semantics.
- So sánh execution model của Node-RED, Apache NiFi, KNIME, Beam và Flink.
- Kiểm chứng giả định bằng cấu hình, metrics, tracing và thử nghiệm tải.

## 1. Giao diện pipeline không phải execution model

Một graph logic có thể được vẽ:

~~~mermaid
flowchart LR
    S["Source"] --> V["Validate"]
    V --> E["Enrich"]
    E --> A["Aggregate"]
    A --> O["Sink"]
~~~

Sơ đồ cho biết dữ liệu có quan hệ phụ thuộc từ Source tới Validate, Enrich, Aggregate rồi Sink. Nhưng sơ đồ chưa trả lời:

- Source đẩy record vào Validate hay Validate chủ động đọc dữ liệu?
- Enrich chạy trong thread của Source, thread pool hay worker riêng?
- Cạnh giữa Validate và Enrich có queue không?
- Queue có giới hạn bao nhiêu record hoặc byte?
- Enrich chậm thì Validate bị block, pause hay tiếp tục tích lũy dữ liệu?
- Aggregate có state theo key/window hay chỉ tính từng record?
- Sink lỗi thì record được retry, ghi DLQ hay làm dừng toàn graph?
- Các node có chạy trên một máy hay nhiều worker?

### Graph logic và physical execution plan

**Logical graph** mô tả các phép biến đổi và dependency mà ứng dụng yêu cầu. **Physical plan** mô tả runtime thực thi graph đó bằng task, thread, queue, network channel, partition, operator chain và state backend cụ thể.

~~~mermaid
flowchart TD
    subgraph L["Logical graph"]
      A["Map"] --> B["Filter"]
      B --> C["Aggregate"]
    end
    subgraph P["Possible physical plan"]
      X["Task 1: Map + Filter"] --> Q["Network / buffered edge"]
      Q --> Y["Task 2: keyed Aggregate"]
    end
    L -. "compiled / translated" .-> P
~~~

Runtime có thể gộp Map và Filter vào cùng một task, chia Aggregate thành nhiều partition hoặc đặt network boundary giữa các phần. Vì vậy, số node nhìn thấy trên canvas không nhất thiết bằng số thread, process hoặc task đang chạy.

### Một đường nối có thể mang nhiều ý nghĩa

| Hình ảnh trên editor | Cách thực thi có thể có | Điều cần xác minh |
|---|---|---|
| Wire giữa hai node | Gọi callback trực tiếp | Caller có bị block không? |
| Connection | Queue trong memory | Capacity, ordering và overflow policy? |
| Edge giữa worker | Network channel | Serialization, retry và network backpressure? |
| Stream input | Demand-based subscription | Consumer request bao nhiêu phần tử? |
| Source tới sink | Durable log hoặc broker | Offset, retention, replay và ACK? |

Không suy luận từ hình dạng đường nối. Hãy đọc tài liệu runtime, cấu hình và hành vi thực tế.

## 2. Đọc cách pipeline được kích hoạt

Điểm đầu tiên cần tìm là trigger: điều gì khiến một operator bắt đầu hoặc tiếp tục xử lý?

### Push

Producer chủ động phát dữ liệu khi có event:

~~~text
event arrives
  -> source emits record
  -> downstream callback is invoked
~~~

Push thường phù hợp với message/event integration và callback. Nếu producer nhanh hơn consumer, runtime phải có cơ chế buffer, pause, reject hoặc backpressure.

### Pull

Consumer chủ động yêu cầu dữ liệu tiếp theo:

~~~text
while source has data:
  record = source.next()
  process(record)
~~~

Pull cho consumer quyền điều tiết tốc độ đọc. Iterator và nhiều batch engine sử dụng mô hình này hoặc một dạng pull nội bộ.

### Polling và scheduled trigger

Một source hoặc processor có thể được runtime gọi theo chu kỳ:

- Poll database mỗi vài giây.
- Kiểm tra thư mục để tìm file mới.
- Chạy job theo cron.
- Kích hoạt batch theo lịch.

Polling interval ảnh hưởng latency, số lần truy vấn và tải nguồn. Cần phân biệt polling không có dữ liệu với source đã hoàn tất.

### Demand-driven

Reactive Streams biểu diễn demand tường minh bằng `Subscription.request(n)`. Publisher được phép phát tối đa số phần tử còn demand. Subscriber có thể ngừng request để làm chậm upstream.

Demand-driven không đồng nghĩa với queue capacity. Demand là số phần tử consumer cho phép nhận; buffer là lượng dữ liệu runtime đang giữ.

### Eager và lazy

- Eager: công việc bắt đầu ngay khi graph hoặc operation được khởi tạo/submit.
- Lazy: công việc chỉ bắt đầu khi có action yêu cầu kết quả hoặc consumer bắt đầu đọc.

Một workflow editor có thể chỉ lưu graph cho tới khi người dùng bấm Execute. Một stream runtime có thể chạy liên tục sau khi deploy. Hãy xác định thời điểm thực sự tạo task và bắt đầu đọc source.

## 3. Đọc scheduler, task và thread model

Node trong graph không nhất thiết tương ứng với một thread. Runtime có thể chạy nhiều node trên cùng worker, hoặc một node trên nhiều worker.

### Các mô hình thường gặp

| Mô hình | Đặc điểm | Câu hỏi cần hỏi |
|---|---|---|
| Caller thread | Node chạy trong thread gọi nó | I/O có block caller không? |
| Event loop | Một thread xử lý nhiều event/callback | Node nào có thể block event loop? |
| Thread pool | Nhiều task dùng chung nhóm worker | Pool size, queue và rejection policy? |
| Dedicated worker | Node hoặc stage có worker riêng | Worker lifecycle và giới hạn concurrency? |
| Distributed task | Task chạy trên nhiều process/máy | Partition, network shuffle và recovery? |

### Thread-per-node không phải mặc định

Một canvas có 20 node không có nghĩa runtime tạo 20 thread. Runtime có thể:

- Chạy nhiều callback node trên một event loop.
- Chạy các operator đồng bộ trong một task chain.
- Dùng pool chung cho nhiều processor.
- Chia một operator thành nhiều parallel subtask.
- Gộp nhiều operator thành một task để giảm overhead.

Hãy tìm khái niệm thread, worker, task, task slot, executor, scheduler, parallelism hoặc concurrency trong tài liệu của công cụ.

### Parallelism và concurrency

- **Parallelism**: số công việc thực sự chạy đồng thời trên nhiều CPU/core hoặc worker.
- **Concurrency**: nhiều công việc có tiến độ chồng lấp, có thể luân phiên trên cùng thread.

Một event loop có thể xử lý hàng nghìn connection concurrent nhưng tại một thời điểm chỉ thực thi một callback JavaScript trên thread đó. Thread pool có thể chạy nhiều task song song nếu có đủ worker.

### CPU-bound và I/O-bound

CPU-bound operator tiêu thụ CPU để tính toán. I/O-bound operator dành nhiều thời gian chờ database, network hoặc file.

- CPU-bound: tăng worker quá nhiều có thể gây context switching và tranh chấp CPU.
- I/O-bound: concurrency cao hơn số core có thể hữu ích, nhưng phải giới hạn connection và downstream quota.
- Blocking I/O trên event loop: có thể chặn tiến độ của nhiều callback không liên quan.

### Async không có nghĩa là non-blocking

Một API trả về future hoặc callback vẫn có thể gọi một thư viện I/O blocking bên trong. Hãy kiểm tra implementation và thread thực thi, không chỉ nhìn chữ async trong tên node hoặc method.

## 4. Đọc cách dữ liệu đi qua edge

Edge có thể được hiện thực bằng nhiều cơ chế:

1. Direct function call: ít overhead, nhưng caller thường chịu latency của callee.
2. In-memory queue: tách producer/consumer, có buffering và synchronization.
3. Async mailbox: message được xếp lịch cho actor hoặc event handler.
4. Network channel: dữ liệu được serialize và chuyển giữa worker.
5. Durable log: dữ liệu được lưu để consumer đọc theo offset và có thể replay.

### Direct call

~~~mermaid
sequenceDiagram
    participant A as Operator A
    participant B as Operator B
    A->>B: process(record)
    B-->>A: result
~~~

Direct call dễ hiểu nhưng tạo dependency về call stack và latency. Nếu B block, A thường cũng bị block.

### Buffered edge

~~~mermaid
flowchart LR
    A["Producer A"] --> Q[("Bounded queue")]
    Q --> B["Consumer B"]
~~~

Queue hấp thụ burst và tách thời điểm chạy. Khi queue đầy, producer phải chờ, pause, reject hoặc áp dụng overflow policy. Queue không tự làm consumer nhanh hơn.

### Network edge

Khi hai operator ở worker khác nhau, edge có thể cần:

- Serialize/deserialize record.
- Partition hoặc shuffle theo key.
- Buffer mạng và flow control.
- Xử lý disconnect, retry và duplicate.
- Metrics về bytes, queue, network latency.

Một graph phân tán thường có chi phí network cao hơn direct call. Runtime có thể chain operator cùng task để tránh serialization và network hop.

### Durable edge

Durable log giữ dữ liệu độc lập với vòng đời process consumer. Consumer có thể đọc lại từ offset sau restart. Nhưng durability, retention và ACK/commit semantics phải được cấu hình rõ.

Không nhầm queue trong memory với durable message broker. Nếu process crash, in-memory queue thường mất toàn bộ backlog chưa được xử lý.

## 5. Đọc buffer, backpressure và overload policy

Khi producer nhanh hơn consumer, backlog tăng. Execution model cần chỉ rõ buffer nằm ở đâu và cách hệ thống phản ứng khi đầy.

### Bounded và unbounded buffer

| Loại | Hành vi | Rủi ro |
|---|---|---|
| Bounded | Có capacity tối đa | Producer phải chờ hoặc áp dụng overflow policy |
| Unbounded | Không có giới hạn thực tế | Backlog có thể tăng tới khi cạn memory/storage |
| Windowed/batched | Giữ dữ liệu theo lô hoặc cửa sổ | Latency và state phụ thuộc kích thước cửa sổ |
| Durable queue | Lưu dữ liệu ngoài bộ nhớ process | Cần quản lý retention, disk và replay |

### Backpressure có thể biểu hiện như thế nào?

- Block: producer chờ consumer giải phóng capacity.
- Pause/resume: source tạm ngừng poll hoặc đọc.
- Demand propagation: downstream request thêm khi sẵn sàng.
- Reject: không nhận thêm và trả lỗi cho caller.
- Spill: chuyển backlog ra storage.
- Drop: bỏ record theo policy đã cho phép.

Drop chỉ phù hợp khi semantics nghiệp vụ cho phép mất dữ liệu, ví dụ một số loại telemetry best-effort. Với giao dịch hoặc event phải bảo toàn, cần block, pause, durable handoff hoặc reject có retry.

### Ước lượng backlog

Nếu source phát 12.000 record/giây và consumer xử lý 9.000 record/giây, backlog tăng khoảng 3.000 record/giây khi tải kéo dài.

Với buffer capacity 30.000 record, nếu tốc độ chênh lệch giữ nguyên thì buffer đầy sau khoảng:

\[
30.000 / (12.000 - 9.000) = 10 \text{ giây}
\]

Capacity chỉ hấp thụ burst ngắn. Nếu tốc độ input dài hạn vượt output, phải giảm input, tăng consumer capacity hoặc spill sang nơi có dung lượng phù hợp.

### Little's Law

Trong hệ thống ổn định:

\[
L = \lambda W
\]

L là số công việc trung bình trong hệ thống, λ là throughput và W là thời gian trung bình một công việc ở trong hệ thống. Dùng công thức này để ước lượng số record in-flight; đừng dùng nó thay cho đo p95/p99 hoặc sizing theo burst.

### Đừng chỉ nhìn queue depth

Theo dõi thêm:

- Queue utilization và oldest record age.
- Thời gian producer bị block.
- Demand outstanding và tốc độ request.
- Retry queue depth.
- In-flight record/byte.
- Consumer processing latency.

Queue depth thấp nhưng oldest age cao có thể chỉ ra một record bị kẹt hoặc head-of-line blocking.

## 6. Đọc ordering, partition và data locality

Concurrency có thể làm thay đổi thứ tự xử lý. Cần xác định contract ordering:

- Global FIFO.
- FIFO trong một partition.
- FIFO theo key.
- Event-time order trong phạm vi watermark/window.
- Không bảo đảm thứ tự.

### Partition key

Nếu mọi event của cùng customer cần cập nhật một state tuần tự, runtime thường định tuyến theo customerId để các event của cùng key tới cùng logical partition.

~~~mermaid
flowchart TD
    S["Events"] --> P["Partition by customerId"]
    P --> A["Partition 0"]
    P --> B["Partition 1"]
    P --> C["Partition 2"]
    A --> W0["Worker 0"]
    B --> W1["Worker 1"]
    C --> W2["Worker 2"]
~~~

Partition theo key giữ data locality và state ownership, nhưng key skew có thể làm một partition quá tải. Tăng parallelism không tự giải quyết hot key nếu mọi event của key đó vẫn phải đi tới một owner.

### Ordering của input và output

Một queue FIFO chỉ giữ thứ tự enqueue. Nhiều consumer có thể hoàn tất record không theo thứ tự lấy ra. Một runtime distributed có thể giữ per-key ordering nhưng không giữ global ordering.

Nếu downstream yêu cầu thứ tự, hãy xác định sequence number, reorder buffer, gap policy và head-of-line blocking.

### Event time và processing time

Event time đến từ timestamp của dữ liệu. Processing time là thời điểm runtime xử lý. Với event đến muộn, window và trigger có thể phát kết quả tạm thời rồi cập nhật sau. Hãy xem runtime hỗ trợ watermark, allowed lateness và late-data correction thế nào.

## 7. Đọc state, checkpoint và recovery

Graph stateless có thể xử lý mỗi record độc lập. Graph stateful cần lưu dữ liệu qua nhiều record:

- Window aggregate.
- Keyed counter.
- Stream join.
- Deduplication state.
- Session hoặc workflow state.

Khi đọc execution model, cần xác định:

1. State thuộc operator, partition hay key nào?
2. State nằm trong memory, local disk hay external state backend?
3. Khi nào state được checkpoint?
4. Source offset và sink commit có nhất quán với checkpoint không?
5. Khi restart, runtime restore state và replay record ra sao?
6. Khi đổi graph hoặc schema, state migration có được hỗ trợ không?

### Checkpoint và replay

Checkpoint lưu trạng thái cần thiết để tiếp tục xử lý sau failure. Nhưng checkpoint chỉ có ý nghĩa khi phối hợp đúng với source position, in-flight data và sink commit.

At-least-once có thể xử lý lại record sau restart; sink cần idempotency nếu side effect không được lặp. Exactly-once effect cần một commit protocol hoặc transactional sink phù hợp; không thể suy ra chỉ từ việc runtime có checkpoint.

### State migration

Khi thay đổi partition key, operator identity hoặc schema state, checkpoint cũ có thể không restore trực tiếp. Cần versioning và migration plan, cùng kiểm thử restore từ snapshot trước nâng cấp.

## 8. Đọc failure boundary và retry

Hãy hỏi một lỗi ảnh hưởng tới phạm vi nào:

| Failure boundary | Ví dụ | Câu hỏi |
|---|---|---|
| Record | Payload không hợp lệ | Có side output/DLQ không? |
| Operator | Processor ném exception | Restart node, task hay graph? |
| Partition | Worker xử lý key group lỗi | Partition được khôi phục từ đâu? |
| Process | JVM/container crash | Queue và state nào còn tồn tại? |
| Cluster | Worker mất kết nối | Task được reschedule thế nào? |
| External system | Database/broker unavailable | Retry, circuit breaker hay pause? |

### Retry scope

Retry toàn graph có thể chạy lại operator đã thành công. Retry một operator có thể làm mất state trung gian nếu state chưa durable. Retry chỉ an toàn khi:

- Operation idempotent hoặc có idempotency key.
- Side effect có transaction/outbox.
- Source có thể replay record.
- Retry budget và deadline hữu hạn.
- Lỗi permanent được route riêng.

### Dead-letter và quarantine

DLQ nên giữ event identity, source position, schema version, operator/stage và nguyên nhân lỗi. Nếu DLQ cũng không ghi được, không được âm thầm ACK record như đã xử lý xong.

### Cancellation và shutdown

Execution model cần chỉ rõ cách stop source, drain in-flight record, flush state/sink, commit checkpoint và đóng resource. Cancel một callback không nhất thiết rollback side effect đã commit.

## 9. Cách đọc execution model trong các công cụ phổ biến

Không có một mô hình thực thi chung cho mọi công cụ có giao diện pipeline. Các ví dụ dưới đây minh họa những câu hỏi cần đặt ra khi đọc từng runtime.

### Node-RED

Node-RED sử dụng flow-based editor và runtime dựa trên Node.js. Message được truyền giữa node qua wire. Nhiều node xử lý message theo event-driven callback; node có thể hoàn tất đồng bộ hoặc bất đồng bộ tùy implementation.

Khi đọc flow Node-RED, hãy kiểm tra:

- Node nào xử lý ngay trong callback và node nào gọi API bất đồng bộ?
- Node custom có block event loop bằng synchronous I/O không?
- Node có gọi `send`/`done` đúng lifecycle không?
- Message có được clone hoặc giữ reference mutable không?
- Context được lưu trong memory hay persistent store?
- Khi node lỗi, message được route qua Catch node hay flow dừng?
- Có queue hoặc giới hạn concurrency ở các node tích hợp không?

Không giả định mỗi wire là một queue độc lập hoặc mỗi node có thread riêng. Event loop có thể bị block nếu node thực hiện công việc đồng bộ lâu.

### Apache NiFi

NiFi thiết kế flow bằng Processor và Connection. Connection giữ FlowFile trong queue giữa các processor. Runtime lập lịch processor và cho phép cấu hình concurrent tasks cùng backpressure thresholds.

Khi đọc flow NiFi, hãy kiểm tra:

- Scheduling strategy và scheduling period của processor.
- Concurrent tasks và mức parallelism thực tế.
- Connection queue thresholds theo số FlowFile và data size.
- Backpressure khi queue đạt threshold.
- Prioritizer có làm thay đổi thứ tự xử lý không?
- Relationship success/failure/retry được route ra sao?
- FlowFile provenance, content repository và flowfile repository được lưu ở đâu?
- Cluster load balancing và node failure ảnh hưởng partition/queue thế nào?

Một connection trên canvas có queue semantics rõ hơn một wire callback, nhưng durability và recovery vẫn phụ thuộc repository, cấu hình cluster và processor behavior.

### KNIME

KNIME mô tả workflow bằng node và port, thường xử lý data table hoặc các đối tượng phân tích. Workflow engine điều phối node theo dependency; một node thường chờ input cần thiết rồi mới thực thi. Một số node có thể hỗ trợ streaming hoặc loop, nhưng không nên mặc định toàn bộ workflow là continuous stream.

Khi đọc workflow KNIME, hãy kiểm tra:

- Node xử lý table hoàn chỉnh hay hỗ trợ streaming execution?
- Dữ liệu trung gian có materialize ra memory/disk không?
- Node nào là bottleneck do materialize hoặc đọc toàn bảng?
- Các node độc lập có được thực thi song song theo cấu hình không?
- Loop/component có semantics state và iteration thế nào?
- Workflow có thể chạy headless/server hay cần desktop session?
- Cache, execution state và restart được quản lý ra sao?

KNIME phù hợp với workflow analytics/ETL, nhưng cần xem rõ chi phí materialization và khả năng chạy production theo môi trường triển khai.

### Apache Beam

Beam định nghĩa pipeline qua PCollection và transform. SDK mô tả graph logic; runner chuyển graph thành physical execution plan và thực thi trên backend cụ thể.

Khi đọc Beam pipeline, hãy kiểm tra:

- Runner đang dùng và capability của runner đó.
- Transform có thể được fusion thành stage nào?
- Window, trigger, watermark và allowed lateness được cấu hình ra sao?
- State và timer được runner hỗ trợ thế nào?
- Source/sink có checkpoint, replay và commit semantics gì?
- Side input, shuffle và partition có chi phí nào?
- Semantics hoặc capability nào phụ thuộc runner?

Không suy ra physical plan chỉ từ thứ tự transform trong code. Runner có thể fusion, phân phối và lập lịch khác nhau.

### Apache Flink

Flink xây dựng execution graph từ source, transformation và sink. Runtime có thể chain operator trong cùng task, phân phối task qua task slot và trao đổi dữ liệu qua network edges.

Khi đọc Flink job, hãy kiểm tra:

- Operator parallelism và task slot allocation.
- Operator chaining và network shuffle boundary.
- Partitioning/keyBy và data skew.
- Buffer/network backpressure.
- Checkpoint mode, interval, timeout và storage.
- State backend và checkpoint restore.
- Event time, watermark, window và late event.
- Restart strategy, failure region và sink commit semantics.

Flink có execution model cho distributed stateful stream processing; giao diện hoặc DataStream code chỉ mô tả một phần, còn JobGraph, scheduling, network và checkpoint mới cho thấy cách chạy thực tế.

### So sánh nhanh

| Runtime/tool | Đơn vị thực thi cần xem | Buffer/flow control cần xem | State/recovery cần xem |
|---|---|---|---|
| Node-RED | Node callback, event loop, async operation | Node behavior, context và integration queues | Context store, external persistence |
| NiFi | Processor, concurrent task, scheduling | Connection queue, backpressure thresholds | Repositories, provenance, cluster state |
| KNIME | Workflow node, execution dependency | Materialization, streaming node và cache | Workflow execution state, data cache |
| Beam | Transform, stage, runner task | Runner buffering, shuffle, flow control | Runner state, timer, checkpoint capability |
| Flink | Operator, chain, task, slot | Network buffers và backpressure | Keyed state, checkpoint, restart |

## 10. Quy trình đọc một pipeline trước khi triển khai

Hãy dùng cùng một quy trình cho mọi công cụ.

### Bước 1: Xác định graph logic

- Liệt kê source, operator, branch, join và sink.
- Ghi input/output type hoặc schema cho từng node.
- Xác định node stateless và stateful.
- Xác định key, timestamp và ordering contract.

### Bước 2: Tìm physical execution unit

- Node chạy trong thread nào?
- Runtime có task/worker riêng không?
- Operator nào được chain/fuse?
- Có network boundary hoặc process boundary không?
- Parallelism được cấu hình ở node, stage hay job?

### Bước 3: Tìm edge implementation

- Direct call, callback, queue, mailbox hay network channel?
- Có durable storage hay chỉ in-memory?
- Capacity theo record/byte là bao nhiêu?
- Producer chậm hoặc consumer chậm thì chuyện gì xảy ra?

### Bước 4: Tìm lifecycle và scheduling

- Source được trigger theo event, pull, polling hay schedule?
- Job chạy liên tục hay chỉ khi submit?
- Có lazy execution hoặc materialization không?
- Worker nào sở hữu resource và đóng resource khi nào?

### Bước 5: Tìm failure/recovery contract

- Error route và retry boundary?
- Source ACK/offset commit khi nào?
- State checkpoint và restore?
- Sink idempotency hoặc transaction?
- Graceful shutdown và forced cancellation?

### Bước 6: Đo thay vì đoán

- Thread/task count.
- Queue depth, oldest age và backpressure time.
- CPU, memory, network và disk.
- Throughput và p50/p95/p99 latency.
- Retry, failure, duplicate và recovery duration.

## 11. Ví dụ phân tích một pipeline telemetry

Giả sử graph:

~~~mermaid
flowchart LR
    S["MQTT source"] --> V["Validate"]
    V --> N["Normalize"]
    N --> K["Key by device"]
    K --> W["5-minute window"]
    W --> A["Average"]
    A --> O["Alert + storage"]
~~~

Giao diện chỉ cho biết thứ tự logic. Trước khi triển khai, hãy điền execution model:

| Câu hỏi | Ví dụ quyết định cần có |
|---|---|
| Source trigger | MQTT push hay runtime poll? |
| Validate | Callback đồng bộ hay worker task? |
| Normalize | Pure map hay gọi service bên ngoài? |
| Key by | Device ID, partition count và ownership? |
| Window | Event-time hay processing-time? |
| Buffer | Capacity giữa normalize và window? |
| Backpressure | Pause MQTT, bounded queue hay durable broker? |
| Ordering | Per-device FIFO hay chấp nhận out-of-order? |
| State | Window state lưu ở đâu và checkpoint thế nào? |
| Sink | Alert và storage có independent commit không? |
| Failure | Invalid record vào DLQ; sink timeout retry ra sao? |
| Completion | Continuous stream hay batch kết thúc? |

### Cùng graph, hai execution model khác nhau

**Thiết kế trong một process:**

- MQTT callback nhận event.
- Các node gọi nhau qua callback hoặc in-memory queue.
- State nằm trong memory.
- Khi process restart, source cần phát lại hoặc dữ liệu đang chờ có thể mất.
- Backpressure cần pause source hoặc bounded queue.

**Thiết kế phân tán:**

- Broker lưu event bền vững.
- Runtime partition theo device ID.
- Window state được checkpoint.
- Sink commit phối hợp với checkpoint hoặc idempotency.
- Worker có thể restart và khôi phục từ checkpoint.

Hai thiết kế có thể dùng cùng logical graph nhưng khác độ tin cậy, latency, chi phí và cách vận hành.

## 12. Kiểm chứng execution model bằng thử nghiệm

Đừng chỉ dựa vào mô tả sản phẩm. Hãy thiết kế các thử nghiệm nhỏ để kiểm tra giả định.

### Kiểm tra scheduling

- Gắn timestamp lúc record vào/ra từng node.
- Ghi thread name hoặc worker ID.
- Chạy hai nhánh độc lập với delay khác nhau để xem có overlap không.
- Block một node có làm các node khác dừng không?

### Kiểm tra buffering và backpressure

- Làm chậm consumer có kiểm soát.
- Theo dõi queue depth và producer wait.
- Tăng tốc source cho tới khi đạt capacity.
- Xác định hệ thống block, pause, reject, spill hay drop.
- Kiểm tra buffer có tăng vô hạn không.

### Kiểm tra ordering

- Gắn sequence number theo source hoặc key.
- Tạo thời gian xử lý khác nhau giữa record.
- So sánh arrival, processing và completion order.
- Kiểm tra per-key ordering sau khi tăng parallelism.

### Kiểm tra failure và recovery

- Dừng worker khi có record in-flight.
- Làm sink timeout sau khi có thể đã commit.
- Restart process hoặc task.
- Kiểm tra duplicate, replay và checkpoint restore.
- Làm DLQ unavailable để xem source có bị ACK sai không.

### Kiểm tra state

- Tạo state qua nhiều record.
- Trigger checkpoint rồi restart.
- So sánh state sau restore với state mong đợi.
- Thay đổi parallelism hoặc schema và kiểm tra migration.

## 13. Những dấu hiệu vận hành và cách diễn giải

| Triệu chứng | Khả năng cần kiểm tra |
|---|---|
| Queue tăng liên tục | Consumer capacity thấp hơn input hoặc downstream bị block |
| Queue thấp nhưng latency cao | Một task chậm, head-of-line blocking hoặc I/O latency |
| CPU thấp nhưng throughput thấp | Chờ I/O, lock contention hoặc concurrency bị giới hạn |
| CPU cao và queue tăng | Compute bottleneck hoặc quá nhiều serialization |
| Một partition luôn nóng | Key skew hoặc partition key không cân bằng |
| Tăng parallelism nhưng chậm hơn | Shuffle, contention, sink limit hoặc overhead scheduling |
| Restart gây duplicate | At-least-once replay và sink thiếu idempotency |
| Checkpoint kéo dài | State lớn, storage chậm hoặc backpressure |
| Event đến muộn làm kết quả đổi | Watermark/allowed lateness và correction semantics |
| Một node block cả flow | Shared event loop, worker pool nhỏ hoặc synchronous edge |

Không kết luận chỉ từ một metric. Đối chiếu trace, queue age, thread dump, task metrics và source/sink behavior.

## 14. Những lỗi thường gặp khi đọc giao diện pipeline

| Nhận định sai | Vì sao sai | Cần kiểm tra |
|---|---|---|
| Mỗi node là một thread | Runtime có thể chain nhiều node hoặc dùng event loop | Thread/task mapping |
| Mỗi wire là một queue | Wire có thể là direct call hoặc network edge | Edge implementation |
| Node có chữ async nghĩa là non-blocking | Callback có thể gọi blocking I/O | Thread và client behavior |
| Tăng parallelism luôn tăng throughput | Có thể tăng shuffle, contention hoặc sink overload | End-to-end benchmark |
| Buffer lớn giải quyết overload | Chỉ trì hoãn khi input dài hạn lớn hơn output | Rate, backlog và oldest age |
| FIFO queue bảo đảm output order | Nhiều consumer hoàn tất không theo thứ tự | Completion order và sequence |
| Có checkpoint là exactly-once | Sink commit và source offset có thể không nhất quán | Transaction/idempotency protocol |
| onComplete nghĩa sink đã commit | Downstream còn có thể flush hoặc commit | Completion barrier |
| Canvas thể hiện physical plan | Runtime có thể fusion/partition/chain | Physical execution graph |
| Job idle nghĩa đã complete | Stream có thể đang chờ event | Terminal signal và source lifecycle |

## 15. Bài tập vận dụng

### Bài 1 — Logical hay physical?

Một canvas có 12 node và 14 connection. Hãy nêu ít nhất sáu thông tin cần biết trước khi kết luận hệ thống có 12 thread hoặc 14 queue.

### Bài 2 — Phân tích event loop

Một flow Node-RED có node gọi HTTP đồng bộ và node gọi HTTP bất đồng bộ. Dự đoán ảnh hưởng lên event loop khi endpoint đầu tiên mất 5 giây mới trả lời. Đề xuất cách kiểm chứng.

### Bài 3 — Queue của NiFi

Một connection NiFi có backpressure threshold theo số FlowFile và kích thước dữ liệu. Hãy giải thích vì sao cần cả hai ngưỡng và metric nào giúp phát hiện queue đang bị nghẽn.

### Bài 4 — KNIME batch execution

Một workflow có node đọc 20 GB CSV, filter và aggregate. Xác định các câu hỏi về materialization, memory, streaming execution và parallelism cần trả lời trước khi tăng kích thước dữ liệu.

### Bài 5 — Beam runner

Hai runner thực thi cùng Beam pipeline nhưng có khả năng khác nhau về state, timer và window trigger. Hãy lập bảng capability cần kiểm tra trước khi chuyển runner.

### Bài 6 — Flink physical plan

Một graph có map → filter → keyBy → window aggregate. Xác định node nào có thể chain, edge nào có thể shuffle và metric nào dùng để phát hiện backpressure.

### Bài 7 — Failure recovery

Sink đã commit nhưng worker crash trước khi source offset được commit. Dự đoán hành vi replay và đề xuất idempotency key hoặc transaction protocol.

### Bài 8 — POC execution model

Thiết kế POC cho một pipeline telemetry: workload, data shape, concurrency, failure injection, checkpoint, queue saturation, metrics và acceptance criteria.

### Checklist đọc execution model

- Logical graph và physical execution plan đã được phân biệt chưa?
- Source trigger là push, pull, polling, schedule hay demand?
- Operator chạy trên caller thread, event loop, pool hay distributed task?
- Async operation có thực sự non-blocking không?
- Edge là direct call, queue, mailbox, network channel hay durable log?
- Queue/buffer có bounded theo record và byte không?
- Backpressure, pause, reject, spill và drop policy đã rõ chưa?
- Parallelism, concurrency, task chaining và partitioning đã rõ chưa?
- Ordering là global, per-partition, per-key hay event-time?
- State owner, checkpoint, replay và migration có được hỗ trợ không?
- Error boundary, retry, DLQ, ACK và sink idempotency đã rõ chưa?
- Shutdown có drain, flush, commit và cleanup không?
- Metrics/tracing có đo queue age, task latency và end-to-end behavior không?
- Các giả định quan trọng đã được kiểm chứng bằng load/failure test chưa?

Đọc execution model là bước cần thiết trước khi đánh giá một pipeline. Giao diện cho biết các phép tính và quan hệ kết nối ở mức logic; runtime mới quyết định trigger, scheduler, thread/task, edge transport, buffer, ordering, state và recovery. Khi tìm được các ranh giới thực thi và kiểm chứng chúng bằng metrics cùng thử nghiệm, người thiết kế có thể dự đoán chính xác hơn về throughput, latency, backpressure và hành vi khi lỗi xảy ra.
