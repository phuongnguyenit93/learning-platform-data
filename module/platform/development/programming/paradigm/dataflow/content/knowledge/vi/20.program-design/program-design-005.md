# Tách mô tả đồ thị khỏi cơ chế thực thi

## 1. Vì sao cần tách graph definition khỏi runtime?

Trong **Dataflow Programming**, chương trình được biểu diễn bằng đồ thị gồm các node xử lý và các cạnh truyền dữ liệu. Một node có thể đọc nguồn, biến đổi record, lọc, join, aggregate hoặc ghi kết quả. Đồ thị mô tả dữ liệu đi qua những bước nào và phụ thuộc giữa các bước ra sao.

Nếu mô tả graph đồng thời chứa luôn cách chạy, chương trình dễ bị gắn chặt với một executor hoặc framework cụ thể. Ví dụ, phần khai báo pipeline có thể trực tiếp tạo thread pool, gọi CompletableFuture, quản lý queue hoặc mở kết nối broker. Khi muốn chuyển cùng logic sang Reactive Streams hay một engine phân tán, ta phải viết lại cả graph.

Một thiết kế tốt tách hai trách nhiệm:

- **Graph definition (mô tả đồ thị):** khai báo operator, input/output port, kiểu dữ liệu, cấu hình nghiệp vụ và quan hệ nối giữa chúng.
- **Execution mechanism (cơ chế thực thi):** quyết định graph được lập lịch, chạy đồng bộ hay bất đồng bộ, quản lý thread, queue, backpressure, checkpoint và phân phối qua worker thế nào.

```mermaid
flowchart TB
    D["Graph definition<br/>nodes, ports, edges, contracts"] --> V["Validate / compile"]
    V --> P["Engine-neutral compiled graph"]
    P --> R{"Execution runtime"}
    R --> S["Synchronous runtime"]
    R --> F["CompletableFuture runtime"]
    R --> RS["Reactive Streams runtime"]
    R --> DS["Distributed runtime"]
    S --> O["Same logical result contract"]
    F --> O
    RS --> O
    DS --> O
```

Graph definition tập trung mô tả **chương trình cần làm gì**. Runtime chịu trách nhiệm **chương trình được thực hiện như thế nào**. Nhờ vậy, cùng một graph có thể được chạy bằng nhiều cơ chế khác nhau khi các runtime đáp ứng cùng hợp đồng dữ liệu và semantics.

## 2. Hai lớp khái niệm cần phân biệt

| Thành phần | Graph definition | Execution mechanism |
| --- | --- | --- |
| Node/operator | Loại phép xử lý và cấu hình nghiệp vụ. | Instance, callback hoặc task thực thi operator. |
| Edge | Quan hệ dữ liệu giữa output port và input port. | Queue, channel, subscription hoặc network connection. |
| Data type | Schema/contract của record. | Serialization, deserialization và memory representation. |
| Key/partition | Khóa logic và yêu cầu affinity. | Hash partitioner, worker assignment hoặc routing table. |
| Dependency | Node nào cần dữ liệu từ node nào. | Scheduler, task graph và readiness tracking. |
| Error policy | Cách lỗi được biểu diễn và hợp đồng xử lý. | Retry loop, supervision, checkpoint/recovery. |
| Parallelism | Ràng buộc hoặc yêu cầu song song logic. | Thread pool, event loop, task slot hoặc worker count. |
| Backpressure | Hợp đồng demand/capacity mong muốn. | request(n), bounded queue, pause/resume hoặc admission control. |

Một graph có thể khai báo operator **normalize-order** nhận **Order** và phát **NormalizedOrder**. Graph không cần biết operator chạy trên thread nào, executor nào hoặc container nào.

## 3. Graph definition chứa những gì?

Một graph definition trung lập với runtime thường gồm:

1. **Graph identity:** tên, ID, version và metadata phục vụ quản lý.
2. **Node definitions:** ID duy nhất, operator type, cấu hình và schema.
3. **Ports:** input/output port, kiểu dữ liệu và cardinality của kết nối.
4. **Edges:** quan hệ từ output port này tới input port khác.
5. **Data contracts:** schema, nullability, key, ordering và event-time metadata.
6. **Operator semantics:** deterministic/pure hay có side effect, stateful hay stateless.
7. **Execution constraints:** yêu cầu về ordering, parallelism, delivery và resource ở mức hợp đồng.

Ví dụ graph xử lý đơn hàng:

```mermaid
flowchart LR
    S["Order source"] --> V["Validate order"]
    V --> N["Normalize fields"]
    N --> F["Filter valid orders"]
    F --> A["Aggregate by customer"]
    A --> O["Revenue sink"]
```

Graph definition có thể khai báo node **aggregate-by-customer** dùng key **(tenantId, customerId)**. Runtime có thể hiện thực yêu cầu này bằng keyed executor trong process hoặc partitioned operator trên nhiều worker.

### 3.1. ID node phải ổn định trong phạm vi graph version

ID node được dùng để nối edge, ghi metric, theo dõi lỗi và phục hồi state. Không nên dùng vị trí trong list làm identity vì thêm node có thể làm đổi index. Nên dùng ID có ý nghĩa hoặc ID ổn định do builder cấp.

### 3.2. Edge cần chỉ rõ port

Một operator có thể có nhiều input/output. Ví dụ filter có hai output **accepted** và **rejected**; join có input **left** và **right**. Edge nên chỉ rõ **sourceNode.sourcePort -> targetNode.targetPort**, tránh nối mơ hồ chỉ bằng node ID.

### 3.3. Cấu hình nghiệp vụ và cấu hình runtime

**currency=VND**, **minimumAmount=1000** hoặc **field=customerId** là cấu hình nghiệp vụ/operator. **threadCount=16**, **queueCapacity=500**, **workerPool=fast-io** là cấu hình runtime. Hai nhóm có vòng đời và phạm vi thay đổi khác nhau; không nên trộn vào cùng một map không có namespace hoặc schema.

## 4. Logical graph và physical execution plan

Graph definition thường biểu diễn **logical graph**: ý nghĩa của phép xử lý và quan hệ dữ liệu. Runtime hoặc planner chuyển nó thành **physical plan**: cách thực thi cụ thể trên tài nguyên.

Ví dụ logical graph:

```text
Source -> Filter(status=ACTIVE) -> GroupBy(customerId) -> Sink
```

Một physical plan có thể là:

```text
Source task 0..3
  -> local filter on each source task
  -> hash exchange by customerId
  -> aggregate task 0..7
  -> sink writer 0..1
```

Logical graph nói cần group theo **customerId**. Physical plan quyết định số partition, exchange, worker và cách ghi sink.

### 4.1. Planner có thể tối ưu mà không sửa graph gốc

Planner có thể:

- Push filter/projection về source.
- Gộp các map/filter thuần thành một stage.
- Chọn hash join, broadcast join hoặc sort-merge join.
- Chèn exchange để co-partition theo key.
- Chọn parallelism dựa trên statistics.
- Chèn buffer/checkpoint boundary khi runtime yêu cầu.

Những thay đổi này phải bảo toàn semantics của graph. Nếu optimizer thay đổi ordering, duplicate behavior hoặc side effect, đó không còn là tối ưu tương đương.

### 4.2. Logical graph có thể dùng lại với nhiều physical plan

Một graph có thể chạy:

- Trong unit test bằng runtime đồng bộ.
- Trên một process bằng executor bất đồng bộ.
- Trên Reactive Streams với demand/backpressure.
- Trên engine phân tán với partitioning và checkpoint.

Khả năng dùng lại phụ thuộc vào việc graph chỉ dùng operator contract mà các runtime đều hỗ trợ. Một runtime không có keyed state hoặc event-time semantics thì không thể thực thi đầy đủ graph yêu cầu các khả năng đó.

## 5. Operator contract: mô tả phép xử lý thay vì cách chạy

Một operator nên có hợp đồng rõ ràng:

| Thuộc tính | Câu hỏi cần trả lời |
| --- | --- |
| Input/output schema | Nhận và phát kiểu dữ liệu nào? |
| Cardinality | Một input tạo 0, 1 hay nhiều output? |
| Determinism | Cùng input và state có tạo cùng output không? |
| Purity/side effect | Có đọc/ghi external system không? |
| State | Có giữ state giữa các event không? Keyed hay global? |
| Ordering | Có yêu cầu thứ tự theo key, partition hoặc toàn cục không? |
| Error | Lỗi được phát ra, chuyển nhánh hay retry theo policy? |
| Time | Có dùng event time, watermark, timer không? |
| Resource | Có giới hạn concurrency, memory hoặc I/O không? |

### 5.1. Pure/stateless operator

Một map thuần có thể biểu diễn:

\[
output=f(input)
\]

Không đọc state ngoài và không tạo side effect. Runtime có thể chạy nó đồng thời trên nhiều record nếu thứ tự output không phải một phần hợp đồng.

### 5.2. Stateful operator

Một aggregate có dạng:

\[
(newState,output)=f(oldState,event)
\]

Operator phải khai báo key/state scope và quy tắc cập nhật. Runtime chịu trách nhiệm cấp state instance, đảm bảo ownership, checkpoint và phục hồi.

### 5.3. Side-effecting operator

Một sink ghi database hoặc gọi API không thể được xem như pure map. Nó cần khai báo delivery/idempotency/transaction semantics. Nếu planner reorder hoặc retry operator này mà không có hợp đồng phù hợp, kết quả có thể bị ghi lặp hoặc sai thứ tự.

### 5.4. Operator type và implementation

Graph definition nên tham chiếu operator type ổn định, ví dụ **map.normalize-order.v1**. Runtime có registry/factory để ánh xạ type đó sang implementation tương ứng. Không lưu lambda hoặc object thread-bound vào graph definition nếu graph cần serialize, version hoặc chạy ở process khác.

## 6. Mô hình DSL khai báo graph

DSL (Domain-Specific Language) giúp mô tả graph ngắn gọn và dễ đọc. DSL có thể là:

- Fluent Java builder.
- YAML/JSON graph specification.
- Annotation hoặc cấu hình code.
- Một ngôn ngữ khai báo riêng.

Ví dụ fluent builder:

```java
GraphDefinition graph = GraphBuilder.named("order-revenue")
    .source("orders", "source.orders")
    .operator("normalize", "map.normalize-order")
    .operator("valid", "filter.valid-order")
    .operator("revenue", "aggregate.by-customer")
    .sink("output", "sink.revenue")
    .connect("orders.out", "normalize.in")
    .connect("normalize.out", "valid.in")
    .connect("valid.accepted", "revenue.in")
    .connect("revenue.out", "output.in")
    .build();
```

Đây là DSL minh họa; một builder cụ thể có thể cung cấp các hàm tiện ích source/sink hoặc biểu diễn chúng bằng operator thông thường. DSL chỉ tạo mô tả. Lệnh **build()** không cần tạo thread, mở socket hay bắt đầu đọc dữ liệu. Việc thực thi là một thao tác riêng do runtime nhận graph đã validate.

### 6.1. Builder và immutable graph

Builder có thể mutable trong quá trình khai báo để dễ sử dụng. Sau **build()**, graph definition nên immutable:

- Danh sách node/edge không bị thay đổi ngoài ý muốn.
- Cấu hình được copy hoặc giữ dưới dạng immutable value.
- Node ID không bị trùng.
- Graph version được xác định.
- Runtime không ghi trạng thái chạy vào definition.

Immutable graph giúp nhiều runtime/test cùng đọc một definition mà không tranh chấp.

### 6.2. Không đặt executor trong DSL

Một DSL kiểu:

```java
// Trộn mô tả graph với runtime:
map.async(16, Executors.newFixedThreadPool(16), mapper);
```

gắn graph với executor cụ thể. Có thể có DSL tiện dụng cho một runtime, nhưng nếu mục tiêu là portability, nên chuyển các lựa chọn thread/queue sang **ExecutionOptions** hoặc runtime profile.

## 7. Tách graph definition, compiler và runtime

Một kiến trúc có thể chia thành các thành phần:

```mermaid
flowchart TB
    DSL["Graph DSL / config"] --> DEF["GraphDefinition"]
    DEF --> VAL["Validator"]
    VAL --> OPT["Logical optimizer"]
    OPT --> PLAN["Execution planner"]
    CAP["Runtime capabilities"] --> PLAN
    PLAN --> CP["Compiled / physical plan"]
    CP --> AD["Runtime adapter"]
    AD --> EX["Scheduler / executor"]
    EX --> RES["Execution handle / metrics"]
```

**GraphDefinition** chứa cấu trúc và semantics. **Validator** kiểm tra graph hợp lệ. **Logical optimizer** áp dụng rewrite tương đương. **Execution planner** chọn cách bố trí vật lý dựa trên capability và statistics. **Runtime adapter** chuyển plan thành cơ chế thực thi cụ thể.

### 7.1. Validator

Validator nên kiểm tra:

- Node ID duy nhất.
- Edge trỏ tới node và port tồn tại.
- Schema output tương thích schema input.
- Không có input bắt buộc bị bỏ trống.
- Không có cycle nếu graph yêu cầu DAG.
- Operator type có implementation trong registry.
- Key/partition contract tương thích ở các operator liên quan.
- Runtime hỗ trợ semantics bắt buộc.

### 7.2. Compiler/planner

Compiler có thể tạo topological order, stage, exchange và task metadata. Planner nên nhận capabilities rõ ràng thay vì dò trực tiếp loại runtime bằng các câu lệnh if rải rác trong graph definition.

### 7.3. Runtime adapter

Adapter chịu trách nhiệm:

- Tạo operator instance.
- Kết nối input/output channel.
- Lập lịch task.
- Quản lý subscription/demand hoặc queue.
- Xử lý cancellation và lỗi.
- Gắn checkpoint/metrics/tracing.
- Giải phóng resource khi hoàn tất.

## 8. ExecutionOptions và runtime capabilities

Graph definition mô tả yêu cầu logic; **ExecutionOptions** mô tả cách triển khai cho một lần chạy. Ví dụ:

```java
ExecutionOptions options = new ExecutionOptions(
    8,                    // parallelism
    512,                  // queue capacity
    Duration.ofSeconds(30),
    DeliveryGuarantee.AT_LEAST_ONCE
);
```

Một runtime có thể công bố capability:

| Capability | Ý nghĩa |
| --- | --- |
| Async execution | Hỗ trợ operator chạy bất đồng bộ. |
| Backpressure | Có cơ chế demand hoặc admission control. |
| Keyed state | Quản lý state theo key/partition. |
| Event-time | Hỗ trợ timestamp, watermark và timer. |
| Checkpoint | Snapshot state và source position. |
| Distributed exchange | Truyền dữ liệu giữa worker/process. |
| Transactional sink | Commit output theo checkpoint/transaction. |
| Dynamic rescale | Chuyển ownership/state khi thay parallelism. |

Planner phải từ chối graph nếu runtime thiếu capability bắt buộc, hoặc yêu cầu người cấu hình chọn semantics suy giảm một cách tường minh. Không được âm thầm chạy một graph cần backpressure trên runtime có queue vô hạn rồi tuyên bố semantics tương đương.

## 9. Cùng graph, nhiều cơ chế thực thi

### 9.1. Synchronous runtime

Runtime đồng bộ gọi operator trực tiếp theo topological order hoặc khi có input:

```text
record -> operator A -> operator B -> operator C
```

Ưu điểm là dễ debug, stack trace rõ và ít overhead scheduling. Nhược điểm là một operator chậm có thể chặn cả call path; I/O blocking có thể làm giảm throughput.

### 9.2. CompletableFuture runtime

Runtime có thể biểu diễn dependency bằng future:

```java
CompletableFuture<Input> source = readAsync();
CompletableFuture<Normalized> normalized =
    source.thenApplyAsync(this::normalize, cpuExecutor);
CompletableFuture<Result> result =
    normalized.thenApplyAsync(this::aggregate, stateExecutor);
```

Graph definition không cần chứa executor. Runtime adapter quyết định executor phù hợp. **thenApply** và **thenApplyAsync** cũng có semantics khác nhau về thread thực thi; adapter phải chọn có chủ ý.

CompletableFuture phù hợp với dependency một lần và pipeline async hữu hạn. Nó không tự cung cấp demand-based backpressure cho một stream vô hạn; cần giới hạn số future in-flight hoặc dùng stream abstraction phù hợp.

### 9.3. Reactive Streams runtime

Reactive Streams mô hình hóa Publisher, Subscriber, Subscription và demand. Subscriber yêu cầu số item muốn nhận; upstream không nên phát vượt demand đã được cấp.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    S->>P: subscribe()
    P-->>S: onSubscribe(subscription)
    S->>P: request(32)
    P-->>S: onNext(item 1..32)
    P-->>S: onComplete()
```

Graph definition có thể khai báo cạnh cần backpressure. Reactive runtime hiện thực bằng **request(n)** và subscription lifecycle. Graph không cần phụ thuộc vào implementation cụ thể của một thư viện reactive.

### 9.4. Distributed runtime

Distributed runtime chia graph thành task/partition trên nhiều process hoặc máy. Adapter phải triển khai serialization, exchange, routing, checkpoint, failure recovery và rescale. Graph definition vẫn giữ node/edge logic, nhưng planner có thể chèn network exchange và physical stage.

### 9.5. Khả năng tương thích có giới hạn

Cùng graph definition không có nghĩa mọi runtime tạo cùng latency, ordering hoặc failure behavior. Chỉ những semantics được khai báo và hỗ trợ mới có thể được xem là tương đương. Ví dụ runtime đồng bộ đơn giản có thể không hỗ trợ event-time watermark hoặc distributed exactly-once.

## 10. Tách data contract khỏi transport

Edge trong graph là quan hệ dữ liệu logic. Transport là cơ chế chuyển dữ liệu vật lý:

- Direct function call.
- In-memory queue.
- Reactive subscription.
- Shared-memory ring buffer.
- Message broker.
- Network channel.

Không nên để operator phụ thuộc trực tiếp vào **BlockingQueue**, **Flux**, broker client hoặc socket nếu operator chỉ cần nhận record theo contract. Adapter có thể chuyển transport event thành lời gọi operator.

### 10.1. Schema và serialization

Graph definition nên định danh schema/version. Runtime chọn serializer tương thích với transport. Nếu graph chạy phân tán, schema cần có quy tắc tương thích khi producer và consumer triển khai khác phiên bản.

### 10.2. Delivery contract

Edge hoặc sink contract có thể quy định at-most-once/at-least-once, ordering và acknowledgement. Cơ chế thực hiện có thể khác giữa runtime, nhưng phải đáp ứng contract hoặc báo capability không hỗ trợ.

### 10.3. Partition contract

Graph có thể yêu cầu cùng key tới cùng logical partition. Runtime có thể ánh xạ logical partition sang worker, shard hoặc executor. Không đưa địa chỉ máy cụ thể vào logical graph trừ khi đó thực sự là một ràng buộc topology có chủ đích.

## 11. Quản lý state và checkpoint độc lập với graph

Stateful operator khai báo state descriptor:

- Tên state.
- Key type.
- Value schema/version.
- TTL hoặc retention.
- Snapshot/restore contract.
- Quy tắc migration.

Runtime cung cấp state backend và cơ chế checkpoint. Ví dụ graph khai báo aggregate theo **customerId**; runtime cục bộ có thể dùng map trong memory, còn runtime phân tán có thể dùng state store partitioned.

Graph definition không nên chứa object state đang chạy. Nếu state nằm trong definition, graph không còn immutable và không thể dùng an toàn cho nhiều execution.

### 11.1. Checkpoint là runtime concern có contract

Graph có thể khai báo operator cần checkpointable state. Runtime quyết định barrier, snapshot format, storage và recovery. Khi runtime không hỗ trợ checkpoint, planner phải từ chối yêu cầu durability hoặc công bố rõ hạn chế.

### 11.2. State schema version

Definition version và state schema version có thể khác nhau. Đổi tên node hoặc thay operator type có thể ảnh hưởng state identity; cần migration mapping nếu muốn restore checkpoint cũ.

## 12. Lỗi, retry và cancellation

Graph definition mô tả error policy ở mức logic:

- Fail graph khi operator lỗi.
- Chuyển record lỗi sang side output.
- Retry lỗi transient theo giới hạn.
- Dead-letter record không hợp lệ.
- Cho phép operator tiếp tục với giá trị fallback nếu nghiệp vụ chấp nhận.

Runtime hiện thực retry/backoff, supervision, cancellation và cleanup. Khi hủy graph, cần truyền cancellation tới source, subscription, future và I/O đang chờ; không chỉ đánh dấu execution handle là cancelled.

### 12.1. Retry cần idempotency contract

Nếu operator có side effect, retry có thể ghi trùng. Graph definition nên mô tả operator có idempotent output hay cần transactional sink/inbox/outbox. Runtime không thể tự biến một API không idempotent thành exactly-once.

### 12.2. Error channel

Một graph có thể có output lỗi riêng:

```mermaid
flowchart LR
    I["Input"] --> P["Parse"]
    P -->|"valid"| N["Normalize"]
    P -->|"invalid"| E["Error output / DLQ"]
    N --> O["Business sink"]
```

Tách error output giúp graph biểu diễn rõ record nào tiếp tục, record nào cần quarantine. Runtime chịu trách nhiệm đảm bảo error sink cũng có delivery/retry policy.

## 13. Configuration, environment và dependency injection

Configuration nên chia thành các lớp:

| Lớp | Ví dụ | Ai quản lý? |
| --- | --- | --- |
| Graph config | Operator type, field mapping, filter expression. | Graph author/configuration service. |
| Business config | Tax rate version, threshold, tenant policy. | Domain/application. |
| Runtime config | Parallelism, queue capacity, timeout, executor. | Deployment/operator. |
| Environment config | Credentials, endpoint, secret, region. | Secret/configuration manager. |

Không nhúng password, token hoặc connection string nhạy cảm vào graph definition có thể export/serialize. Dùng secret reference và inject khi runtime khởi tạo adapter.

Dependency injection giúp runtime cung cấp implementation:

- **OperatorRegistry** ánh xạ operator type tới factory.
- **SourceRegistry** tạo source connector.
- **SinkRegistry** tạo sink connector.
- **RuntimeRegistry** chọn execution adapter.
- **StateBackendProvider** cung cấp state backend.

Graph definition chỉ lưu tên type và cấu hình không nhạy cảm; registry và dependency injection cung cấp implementation cụ thể.

## 14. Versioning và khả năng serialize graph

Nếu graph được lưu trong repository, database hoặc gửi qua network, definition cần có schema/version:

```json
{
  "graphId": "order-revenue",
  "version": 3,
  "operators": [
    {
      "id": "normalize",
      "type": "map.normalize-order.v1",
      "config": {
        "trimCustomerId": true
      }
    }
  ],
  "edges": []
}
```

Ví dụ trên chỉ minh họa cấu trúc; một graph đầy đủ còn cần node/port/schema/edge definitions.

### 14.1. Tương thích ngược

Khi đổi graph schema:

- Thêm field optional có default thường dễ tương thích hơn đổi kiểu field.
- Đổi operator type cần mapping hoặc migration.
- Đổi semantics của operator cần version mới, kể cả schema không đổi.
- Xóa node/edge có thể làm checkpoint hoặc saved graph cũ không restore được.

### 14.2. Deterministic serialization

Nếu graph hash được dùng để cache plan hoặc so sánh version, serialization cần canonical: thứ tự field, map key, numeric representation và default value phải ổn định. Hash của object Java tùy ý không phải graph fingerprint bền vững.

### 14.3. Graph definition không phải execution snapshot

Definition mô tả chương trình. Execution snapshot lưu trạng thái đang chạy như offset, operator state, timer và in-flight metadata. Hai artifact có vòng đời khác nhau; không gộp chúng thành một file cấu hình không phân biệt.

## 15. Testing graph độc lập với runtime

Tách definition khỏi execution giúp kiểm thử theo nhiều lớp:

1. **Definition test:** node/edge/port/config có đúng không?
2. **Validation test:** graph thiếu port, sai schema hoặc có cycle có bị từ chối không?
3. **Operator unit test:** input/output và state transition có đúng không?
4. **Logical plan test:** optimizer tạo rewrite tương đương không?
5. **Runtime contract test:** adapter đáp ứng ordering, error, cancellation và backpressure không?
6. **Integration test:** source, network, state backend và sink phối hợp ra sao?
7. **Portability test:** graph chạy trên runtime khác có cùng business semantics không?

### 15.1. Test bằng deterministic synchronous runtime

Runtime đồng bộ có thể chạy từng record theo thứ tự xác định, rất hữu ích cho test logic. Nó không chứng minh runtime bất đồng bộ không có race condition; cần thêm concurrency test và failure injection cho adapter.

### 15.2. Contract test cho nhiều runtime

Cùng một bộ test có thể chạy trên synchronous, CompletableFuture và Reactive adapter để xác minh:

- Cùng input tạo cùng logical output.
- Lỗi được truyền theo contract.
- Cancellation không để lại resource.
- Backpressure không làm vượt capacity.
- Retry không nhân side effect nếu contract yêu cầu idempotency.

Không nên so sánh thứ tự output giữa runtime nếu graph không khai báo ordering guarantee.

## 16. Tối ưu graph mà không làm rò rỉ runtime detail

Optimizer có thể dùng metadata và runtime capabilities để tạo plan. Tuy nhiên, logical definition nên tiếp tục mô tả semantics, không bị sửa thành danh sách thread/queue cụ thể.

Một số rewrite:

| Rewrite | Điều kiện |
| --- | --- |
| Filter pushdown | Predicate tương đương và source hỗ trợ. |
| Projection pushdown | Downstream không cần field bị loại. |
| Map fusion | Operator thuần, không làm thay đổi error/ordering semantics. |
| Local aggregation | Partial aggregate có phép merge đúng. |
| Join strategy selection | Statistics và runtime capability phù hợp. |
| Partition insertion | Key/ordering contract được giữ. |
| Stage fusion | Không phá checkpoint, backpressure hoặc isolation boundary. |

### 16.1. Runtime capability ảnh hưởng plan

Nếu graph yêu cầu event-time timer nhưng runtime không có event-time support, planner không được âm thầm thay bằng processing-time timer. Nếu graph yêu cầu keyed ordering, runtime phải cung cấp partition affinity và serialized update hoặc báo không hỗ trợ.

### 16.2. Không tối ưu bằng cách đổi semantics

Ví dụ, chuyển từ at-least-once sang at-most-once có thể giảm overhead retry nhưng làm mất event. Đây là thay đổi delivery contract, không phải optimization tương đương. Cần được khai báo như lựa chọn semantics riêng.

## 17. Quan sát execution mà không làm bẩn graph definition

Observability thường cần:

- Graph ID và graph version.
- Node/operator ID.
- Execution ID.
- Input/output record count và byte count.
- Processing latency, queue wait và backpressure time.
- Error/retry/cancel count.
- State size và checkpoint duration.
- Runtime name/version và physical plan ID.

Runtime gắn metadata này khi thực thi. Không cần nhúng metric registry, logger hoặc tracer instance vào graph definition.

### 17.1. Correlation ID

Mỗi execution có thể có execution ID; mỗi event có event/correlation ID. Các ID này giúp nối log qua nhiều node và worker. Không dùng ID có cardinality vô hạn làm metric label nếu backend metrics không phù hợp.

### 17.2. Compare plan và runtime

Khi hiệu năng thay đổi, cần biết:

- Graph definition version có đổi không?
- Optimized/physical plan có đổi không?
- Runtime hoặc parallelism có đổi không?
- Statistics có cũ không?
- Workload distribution có đổi không?

Tách các identity này giúp phân biệt thay đổi logic với thay đổi cách chạy.

## 18. Ví dụ Java 17: graph definition và runtime interface

Ví dụ dưới đây xây một graph đơn giản, kiểm tra node/edge và tạo topological order. Runtime được inject qua interface; definition không tạo thread hoặc queue.

Mã **Java 17+**, lưu thành **GraphSeparationDemo.java**:

```java
import java.time.Duration;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.CompletionStage;

public final class GraphSeparationDemo {
    public record OperatorSpec(
            String id, String type, Map<String, String> config) {
        public OperatorSpec {
            Objects.requireNonNull(id);
            Objects.requireNonNull(type);
            config = Map.copyOf(config);
            if (id.isBlank() || type.isBlank()) {
                throw new IllegalArgumentException("Blank operator id/type");
            }
        }
    }

    public record EdgeSpec(
            String fromNode, String fromPort,
            String toNode, String toPort) {}

    public record GraphDefinition(
            String name,
            List<OperatorSpec> operators,
            List<EdgeSpec> edges) {
        public GraphDefinition {
            Objects.requireNonNull(name);
            operators = List.copyOf(operators);
            edges = List.copyOf(edges);
            if (name.isBlank()) {
                throw new IllegalArgumentException("Blank graph name");
            }
        }
    }

    public static final class GraphBuilder {
        private final String name;
        private final Map<String, OperatorSpec> operators =
                new LinkedHashMap<>();
        private final List<EdgeSpec> edges = new ArrayList<>();

        private GraphBuilder(String name) {
            this.name = Objects.requireNonNull(name);
        }

        public static GraphBuilder named(String name) {
            return new GraphBuilder(name);
        }

        public GraphBuilder operator(
                String id, String type, Map<String, String> config) {
            OperatorSpec previous = operators.putIfAbsent(
                    id, new OperatorSpec(id, type, config));
            if (previous != null) {
                throw new IllegalArgumentException(
                        "Duplicate operator id: " + id);
            }
            return this;
        }

        public GraphBuilder connect(
                String fromNode, String fromPort,
                String toNode, String toPort) {
            edges.add(new EdgeSpec(fromNode, fromPort, toNode, toPort));
            return this;
        }

        public GraphDefinition build() {
            return new GraphDefinition(
                    name, new ArrayList<>(operators.values()), edges);
        }
    }

    public record CompiledGraph(
            GraphDefinition definition, List<String> topologicalOrder) {
        public CompiledGraph {
            topologicalOrder = List.copyOf(topologicalOrder);
        }
    }

    public static final class GraphCompiler {
        public CompiledGraph compile(GraphDefinition graph) {
            Map<String, OperatorSpec> nodes = new LinkedHashMap<>();
            for (OperatorSpec operator : graph.operators()) {
                if (nodes.putIfAbsent(operator.id(), operator) != null) {
                    throw new IllegalArgumentException(
                            "Duplicate node: " + operator.id());
                }
            }

            Map<String, List<String>> outgoing = new HashMap<>();
            Map<String, Integer> indegree = new LinkedHashMap<>();
            for (String id : nodes.keySet()) {
                outgoing.put(id, new ArrayList<>());
                indegree.put(id, 0);
            }

            for (EdgeSpec edge : graph.edges()) {
                if (!nodes.containsKey(edge.fromNode())
                        || !nodes.containsKey(edge.toNode())) {
                    throw new IllegalArgumentException(
                            "Edge references an unknown node: " + edge);
                }
                outgoing.get(edge.fromNode()).add(edge.toNode());
                indegree.compute(
                        edge.toNode(), (key, value) -> value + 1);
            }

            ArrayDeque<String> ready = new ArrayDeque<>();
            indegree.forEach((id, degree) -> {
                if (degree == 0) {
                    ready.add(id);
                }
            });

            List<String> order = new ArrayList<>();
            while (!ready.isEmpty()) {
                String current = ready.removeFirst();
                order.add(current);
                for (String next : outgoing.get(current)) {
                    int remaining = indegree.compute(
                            next, (key, value) -> value - 1);
                    if (remaining == 0) {
                        ready.addLast(next);
                    }
                }
            }

            if (order.size() != nodes.size()) {
                throw new IllegalArgumentException(
                        "Graph contains a cycle");
            }
            return new CompiledGraph(graph, order);
        }
    }

    public enum DeliveryGuarantee {
        AT_MOST_ONCE, AT_LEAST_ONCE
    }

    public record ExecutionOptions(
            int parallelism,
            int queueCapacity,
            Duration shutdownTimeout,
            DeliveryGuarantee deliveryGuarantee) {
        public ExecutionOptions {
            if (parallelism <= 0 || queueCapacity <= 0) {
                throw new IllegalArgumentException("Invalid capacity");
            }
            Objects.requireNonNull(shutdownTimeout);
            if (shutdownTimeout.isNegative()) {
                throw new IllegalArgumentException("Negative shutdown timeout");
            }
            Objects.requireNonNull(deliveryGuarantee);
        }
    }

    public interface ExecutionHandle {
        CompletionStage<Void> completion();
        void cancel();
    }

    public interface ExecutionRuntime {
        ExecutionHandle execute(
                CompiledGraph graph, ExecutionOptions options);
    }

    public static ExecutionHandle submit(ExecutionRuntime runtime) {
        GraphDefinition graph = GraphBuilder.named("order-revenue")
                .operator("source", "source.orders", Map.of())
                .operator("normalize", "map.normalize-order", Map.of())
                .operator("filter", "filter.valid-order", Map.of())
                .operator("aggregate", "aggregate.by-customer",
                        Map.of("key", "tenantId,customerId"))
                .operator("sink", "sink.revenue", Map.of())
                .connect("source", "out", "normalize", "in")
                .connect("normalize", "out", "filter", "in")
                .connect("filter", "accepted", "aggregate", "in")
                .connect("aggregate", "out", "sink", "in")
                .build();

        CompiledGraph compiled = new GraphCompiler().compile(graph);
        ExecutionOptions options = new ExecutionOptions(
                8, 512, Duration.ofSeconds(30),
                DeliveryGuarantee.AT_LEAST_ONCE);
        return runtime.execute(compiled, options);
    }
}
```

Điểm quan trọng:

- **GraphBuilder** chỉ tạo dữ liệu mô tả.
- **GraphCompiler** kiểm tra node/edge và phát hiện cycle.
- **CompiledGraph** lưu definition cùng topological order.
- **ExecutionOptions** chứa lựa chọn cho một lần chạy.
- **ExecutionRuntime** nhận graph đã compile và trả execution handle.
- Runtime implementation có thể dùng synchronous calls, CompletableFuture, Reactive Streams hoặc distributed tasks.

### 18.1. Giới hạn của ví dụ

- Ví dụ chỉ kiểm tra node và cycle; production cần kiểm tra port, schema, operator registry và capability.
- Topological order phù hợp với DAG; graph feedback/loop cần model iteration riêng.
- Code chưa tạo runtime implementation hoặc source/sink connector.
- **ExecutionOptions** minh họa cấu hình chung; runtime cụ thể có thể cần profile riêng.
- Ví dụ chưa xử lý state schema migration, checkpoint và distributed deployment.

## 19. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Graph definition tạo thread pool trực tiếp | Logic bị gắn với một runtime. | Đưa executor vào runtime adapter/options. |
| Lưu lambda/closure trong graph cần serialize | Không thể version hoặc gửi graph qua process. | Dùng operator type và registry/factory. |
| Trộn business config với thread/queue config | Khó tái sử dụng graph ở môi trường khác. | Tách graph config và execution profile. |
| Đưa state đang chạy vào graph definition | Definition mutable và khó chạy nhiều execution. | Quản lý state qua runtime/state backend. |
| Edge không chỉ rõ port/schema | Nối nhầm dữ liệu hoặc lỗi chỉ xuất hiện khi chạy. | Khai báo port và validate schema trước execution. |
| Coi logical graph là physical plan | Rò rỉ chi tiết worker/exchange vào chương trình. | Tách planner và runtime adapter. |
| Giả định mọi runtime có cùng capability | Graph chạy với semantics bị suy giảm. | Capability negotiation và fail-fast. |
| Reorder operator có side effect | Thay đổi kết quả quan sát được. | Khai báo purity/side effect và giới hạn rewrite. |
| Runtime tự ý đổi delivery guarantee | Có thể mất hoặc nhân đôi output. | Giữ delivery semantics trong contract. |
| Không version graph/operator/state | Checkpoint hoặc saved graph cũ không tương thích. | Version schema và migration policy. |
| Chỉ test bằng synchronous runtime | Bỏ sót race, cancellation và backpressure bug. | Contract test trên từng adapter. |

## 20. Quy trình thiết kế chương trình dataflow có thể đổi runtime

### Bước 1 — Mô tả semantics nghiệp vụ

Liệt kê input/output, operator, key, ordering, time, state và side effect. Tránh chọn executor trước khi hiểu hợp đồng dữ liệu.

### Bước 2 — Tạo graph definition

Đặt node ID ổn định, khai báo operator type, input/output port, schema và edge. Giữ definition immutable sau khi build.

### Bước 3 — Khai báo operator contract

Nêu rõ stateless/stateful, pure/side effect, cardinality, determinism, error, ordering và idempotency.

### Bước 4 — Validate graph

Kiểm tra node/port/schema, dependency, cycle, operator registry và data contract trước khi khởi tạo resource.

### Bước 5 — Tạo logical plan

Áp dụng rewrite tương đương như filter/projection pushdown, map fusion và join reordering khi có đủ bằng chứng.

### Bước 6 — Chọn runtime theo capability

Chọn synchronous, CompletableFuture, Reactive Streams hoặc distributed runtime dựa trên yêu cầu throughput, latency, backpressure, state, checkpoint và deployment.

### Bước 7 — Compile thành execution plan

Planner chọn parallelism, exchange, queue, task mapping và physical operator. Giữ riêng graph definition để audit/version.

### Bước 8 — Thực thi và quan sát

Runtime tạo operator instance, kết nối channel, quản lý cancellation, metrics, tracing và resource lifecycle.

### Bước 9 — Kiểm thử contract và portability

Chạy cùng test suite trên các runtime được hỗ trợ. Xác minh output semantics, ordering, error, retry, backpressure và state recovery.

### Bước 10 — Version và migration

Version graph/operator/state schema. Khi thay đổi definition, xác định compatibility và migration trước khi restore execution cũ.

## 21. Bài tập tự đánh giá

**Bài A — Phân lớp.** Một graph có node **aggregate-by-customer**, key là **(tenantId, customerId)**. Việc chọn thread pool 8 thread thuộc graph definition hay runtime configuration?

**Gợi ý:** Key là semantics/state contract của graph; thread pool 8 thread là runtime configuration.

**Bài B — Portability.** Vì sao lưu **Executors.newFixedThreadPool(8)** trực tiếp trong graph definition làm giảm khả năng chạy trên Reactive Streams?

**Gợi ý:** Definition phụ thuộc executor Java cụ thể; runtime reactive cần subscription/demand và scheduler riêng.

**Bài C — Logical/physical plan.** Graph khai báo group theo **customerId**. Việc chèn hash exchange và chọn 16 partition thuộc lớp nào?

**Gợi ý:** Physical planner/runtime vì đó là cách triển khai logic group trên tài nguyên cụ thể.

**Bài D — Operator contract.** Vì sao sink gọi API thanh toán cần khai báo idempotency/side effect?

**Gợi ý:** Retry có thể gọi lại API; runtime và planner cần biết side effect để tránh duplicate hoặc reorder không an toàn.

**Bài E — Capability.** Graph yêu cầu event-time watermark nhưng runtime chỉ hỗ trợ processing time. Planner nên làm gì?

**Gợi ý:** Từ chối hoặc yêu cầu semantics suy giảm được chấp thuận rõ; không âm thầm thay event time bằng processing time.

**Bài F — Validation.** Graph có ba node nhưng edge trỏ tới node không tồn tại. Lỗi nên xuất hiện ở thời điểm nào?

**Gợi ý:** Khi validate/compile graph, trước khi runtime mở resource hoặc bắt đầu xử lý.

**Bài G — Testing.** Synchronous runtime test pass nhưng CompletableFuture runtime có race condition. Vì sao?

**Gợi ý:** Synchronous runtime không tạo concurrency thực tế; cần contract/concurrency test trên adapter bất đồng bộ.

**Bài H — Versioning.** Operator **aggregate.v1** đổi semantics nhưng schema output không đổi. Có cần version operator không?

**Gợi ý:** Có. Semantics thay đổi có thể làm checkpoint, replay hoặc kết quả cũ không còn tương thích dù schema giống nhau.

## 22. Ghi nhớ

**Graph definition mô tả operator, port, edge, schema và semantics; execution mechanism quyết định cách lập lịch, truyền dữ liệu, quản lý concurrency, state và failure.** Giữa hai lớp có thể có validator, logical optimizer, planner và runtime adapter.

Hãy giữ graph definition immutable, version được và không chứa thread, queue, socket hay object state đang chạy. Đưa executor, parallelism, backpressure implementation và deployment vào runtime profile; khai báo capability để planner biết runtime có đáp ứng hợp đồng không. Cùng một graph có thể dùng nhiều runtime khi tất cả đều giữ đúng semantics đã cam kết.
