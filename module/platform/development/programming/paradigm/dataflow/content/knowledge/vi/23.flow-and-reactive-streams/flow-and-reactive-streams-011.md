# Ranh giới giữa giao thức Reactive Streams và ngữ nghĩa đồ thị dataflow

## 1. Vì sao cần phân biệt protocol và graph semantics?

Trong **Dataflow Programming**, chương trình được mô tả bằng graph gồm node, port và edge. Node biểu diễn phép xử lý như map, filter, join, aggregate hoặc sink. Edge biểu diễn quan hệ dữ liệu và dependency giữa các node.

**Reactive Streams** định nghĩa giao thức để các thành phần bất đồng bộ trao đổi dữ liệu có backpressure. Giao thức chuẩn hóa cách đăng ký, phát item, yêu cầu demand, báo lỗi, hoàn tất và hủy subscription.

Hai lớp này liên quan chặt chẽ nhưng giải quyết hai câu hỏi khác nhau:

- **Reactive Streams protocol:** một Publisher và Subscriber trao đổi tín hiệu như thế nào?
- **Dataflow graph semantics:** dữ liệu có ý nghĩa gì, đi qua operator nào, được phân vùng/sắp thứ tự/tổng hợp ra sao và kết quả phải bảo đảm điều gì?

Một edge logic có thể được hiện thực bằng Flow subscription, bounded queue, channel hoặc network transport. Tuy nhiên, việc có một subscription không tự mô tả đầy đủ ý nghĩa của edge đó.

```mermaid
flowchart TB
    G["Logical dataflow graph<br/>nodes, ports, edges, semantics"] --> V["Validate graph contracts"]
    V --> P["Physical plan"]
    P --> A["Runtime adapter"]
    A --> R["Reactive Streams protocol"]
    R --> T["Signals, demand, cancellation"]
    T --> X["Transport / scheduler / buffers"]
```

Nếu chỉ nối Publisher với Subscriber, ta đã có một đường truyền tín hiệu. Để có một dataflow graph đúng nghĩa, runtime còn phải bảo toàn schema, key, ordering, event time, state, error policy và delivery guarantees mà graph yêu cầu.

## 2. Reactive Streams protocol quy định những gì?

Reactive Streams định nghĩa bốn vai trò:

| Thành phần | Vai trò ở mức protocol |
| --- | --- |
| Publisher | Cho Subscriber đăng ký và phát item theo demand. |
| Subscriber | Nhận subscription, item, terminal signal. |
| Subscription | Nhận request(n) và cancel(). |
| Processor | Vừa là Subscriber ở upstream, vừa là Publisher ở downstream. |

Java 9+ cung cấp các interface tương ứng trong java.util.concurrent.Flow. Flow API chuẩn hóa hình dạng giao tiếp; nó không tự cung cấp toàn bộ operator, planner hoặc distributed runtime.

### 2.1. Những bảo đảm quan trọng

Ở mức subscription, protocol quy định các nguyên tắc cốt lõi:

- Subscriber nhận onSubscribe trước các signal khác.
- Publisher không phát nhiều onNext hơn demand còn lại.
- Các signal tới cùng Subscriber được tuần tự hóa; onNext không được gọi đồng thời cho cùng subscription.
- onNext không được truyền null.
- onError và onComplete là terminal signal.
- request với số lượng không dương là vi phạm protocol và phải được báo lỗi.
- cancel yêu cầu Publisher ngừng phát cho subscription đó.

Demand là số lượng item mà Subscriber đã yêu cầu nhưng Publisher chưa phát. Nhiều lần request được cộng dồn, có giới hạn trên Long.MAX_VALUE.

### 2.2. Những điều protocol không quyết định

Protocol không quy định:

- Item là Order, Event, byte hay một object nghiệp vụ cụ thể.
- Node nào phải chạy trước node nào trong một graph lớn.
- Key nào dùng để partition dữ liệu.
- Hai item có cùng key có phải giữ thứ tự không.
- Timestamp nào là event time và watermark được tính thế nào.
- Một aggregate giữ state bao lâu.
- Retry có được phép tạo duplicate hay không.
- Sink đã commit dữ liệu bền vững hay chưa.
- Một Publisher nhiều Subscriber phải broadcast hay chia tải.

Đây là những phần thuộc graph semantics, operator contract hoặc runtime implementation.

## 3. Dataflow graph quy định những gì?

Một graph definition cần mô tả ít nhất:

1. **Node identity:** ID ổn định của từng operator.
2. **Port:** input/output port và kiểu dữ liệu.
3. **Edge:** node/port nguồn nối tới node/port đích.
4. **Schema:** cấu trúc record, nullability và schema version.
5. **Cardinality:** một input có thể tạo 0, 1 hay nhiều output.
6. **Key/partition:** quy tắc định tuyến theo key hoặc partition.
7. **Ordering:** không yêu cầu thứ tự, giữ thứ tự theo key hay toàn cục.
8. **Time semantics:** event time, processing time, watermark và window nếu có.
9. **State contract:** state scope, retention, checkpoint và restore.
10. **Failure/delivery:** lỗi record, lỗi stream, retry, idempotency và delivery guarantee.

### 3.1. Ví dụ graph xử lý đơn hàng

```mermaid
flowchart LR
    S["Order source"] --> V["Validate"]
    V --> F["Filter valid orders"]
    F --> K["Partition by customerId"]
    K --> A["Aggregate by customer"]
    A --> O["Revenue sink"]
```

Graph này có semantics rõ ràng:

- Source phát Order.
- Validate kiểm tra schema và quy tắc nghiệp vụ.
- Filter loại đơn không hợp lệ.
- Partition đảm bảo cùng customerId được định tuyến theo cùng quy tắc.
- Aggregate giữ state theo customer.
- Sink ghi kết quả doanh thu.

Reactive Streams có thể chuyên chở item giữa các operator, nhưng protocol không biết customerId là partition key hoặc aggregate phải giữ state theo key.

## 4. Một edge logic có thể ánh xạ thành subscription như thế nào?

Trong trường hợp đơn giản, edge một-một có thể được ánh xạ trực tiếp:

```text
Logical edge:
  node-A.output -> node-B.input

Runtime:
  publisher-A.subscribe(subscriber-B)
```

Ánh xạ trực tiếp phù hợp khi:

- Output schema của A tương thích input schema của B.
- Cardinality và ordering contract tương thích.
- Không cần thêm partition, serialization hoặc transformation.
- Demand từ B có thể được chuyển ngược về A đúng cách.
- Error và cancellation có thể truyền qua ranh giới đó.

Trong runtime thực tế, edge có thể cần thêm adapter:

```mermaid
flowchart LR
    A["Operator A"] --> P["Publisher adapter"]
    P --> Q["Bounded channel / exchange"]
    Q --> S["Subscriber adapter"]
    S --> B["Operator B"]
    B -. "request(n)" .-> S
    S -. "demand propagation" .-> P
```

Adapter có thể chịu trách nhiệm chuyển kiểu, buffer, executor, metric, tracing và quy đổi demand. Nếu edge đi qua process khác, adapter còn phải serialize, gửi network, xác thực schema và xử lý reconnect.

## 5. Subscription không đồng nghĩa với edge semantics

Subscription chỉ biểu diễn quan hệ truyền tín hiệu giữa một Publisher và một Subscriber. Nó không tự mang theo đầy đủ các thuộc tính của edge logic.

| Thuộc tính edge | Protocol có biểu diễn trực tiếp không? | Ai chịu trách nhiệm? |
| --- | --- | --- |
| Demand theo số item | Có, request(n). | Subscription/runtime. |
| Cancellation | Có, cancel(). | Subscription/runtime. |
| Item payload | Có, qua onNext(T). | Data contract/operator. |
| Schema version | Không. | Graph contract/serializer. |
| Partition key | Không. | Graph planner/partitioner. |
| Per-key ordering | Không. | Operator/runtime. |
| Event time/watermark | Không. | Time-aware operator/runtime. |
| Stateful aggregation | Không. | Operator/state backend. |
| Exactly-once sink commit | Không. | Checkpoint/transaction/sink. |
| Retry policy | Không. | Runtime/application policy. |

Vì vậy, không nên xem việc gọi subscribe là hoàn tất triển khai một edge dataflow. Nó mới thiết lập một phần của transport protocol.

## 6. Cardinality của operator ảnh hưởng demand

Demand được tính bằng số item mà Subscriber muốn nhận. Nhưng số input cần thiết để tạo số output đó phụ thuộc operator.

| Operator | Quan hệ cardinality | Hệ quả đối với demand |
| --- | --- | --- |
| Map | 1 input -> 1 output | Gần như truyền demand một-một. |
| Filter | 1 input -> 0 hoặc 1 output | Có thể phải đọc nhiều input hơn demand output. |
| FlatMap | 1 input -> 0..N output | Cần giới hạn inner subscriptions và tổng demand. |
| Batch(k) | k input -> 1 output | Một output cần tối đa k input. |
| Expand | 1 input -> N output | Một input có thể tiêu thụ nhiều demand downstream. |
| Aggregate | N input -> một hoặc nhiều output | Phụ thuộc trigger, window hoặc completion. |

### 6.1. Map

Với map một-một, downstream request 20 output thì processor thường chỉ cần tối đa 20 input mới nếu không có buffer hoặc item đang xử lý.

### 6.2. Filter

Downstream request 20 output. Nếu 15 input đầu bị filter loại, processor phải tiếp tục lấy input cho tới khi tìm đủ 20 output, upstream hoàn tất hoặc gặp lỗi.

Nếu filter liên tục loại gần hết dữ liệu, demand upstream có thể lớn hơn nhiều demand downstream. Runtime phải giới hạn vòng lặp synchronous drain để tránh chiếm thread quá lâu và phải phối hợp với upstream demand.

### 6.3. FlatMap

Một input có thể tạo một Publisher con. Nếu 100 input cùng tạo inner publisher và mỗi inner publisher phát nhanh, số item in-flight có thể tăng mạnh. Processor cần giới hạn concurrency, buffer và demand cho từng inner subscription.

### 6.4. Batch và aggregate

BatchProcessor có thể cần 100 input mới tạo một output batch. AggregateProcessor có thể chỉ phát khi window đóng hoặc watermark tiến lên. Một request từ downstream không thể luôn chuyển trực tiếp thành cùng một request upstream.

## 7. Fan-out: một node có nhiều downstream

Một Publisher có thể nhận nhiều lời gọi subscribe, nhưng protocol không quy định mọi implementation phải broadcast cùng một item cho mọi Subscriber.

Graph fan-out có thể mang các semantics khác nhau:

- **Broadcast:** mọi nhánh nhận bản sao của mỗi item.
- **Multicast có replay:** nhánh mới có thể nhận dữ liệu đã phát trước đó.
- **Load balancing:** mỗi item được giao cho một trong các consumer.
- **Branching:** operator định tuyến item theo predicate vào một nhánh cụ thể.

Đây là các semantics khác nhau, dù đều có thể dùng Publisher/Subscriber ở lớp protocol.

```mermaid
flowchart TB
    P["Source publisher"] --> B["Broadcast operator"]
    B --> S1["Audit subscriber"]
    B --> S2["Analytics subscriber"]
    B --> S3["Notification subscriber"]
```

### 7.1. Backpressure trong fan-out

Nếu broadcast tới ba nhánh và một nhánh chậm, runtime phải chọn policy:

- Làm chậm toàn bộ source theo nhánh chậm nhất.
- Giữ buffer riêng cho từng nhánh.
- Hủy nhánh chậm khi vượt giới hạn.
- Bỏ item theo drop policy được cho phép.
- Ghi nhánh chậm ra durable queue để tách tốc độ.

Không có một lựa chọn đúng cho mọi workload. Ví dụ audit log có thể cần không mất event; dashboard telemetry có thể chấp nhận drop mẫu; notification có thể cần retry.

### 7.2. Không dùng chung một Subscription cho nhiều nhánh

Mỗi quan hệ Publisher-Subscriber có Subscription riêng. Nếu một graph node broadcast cho nhiều nhánh, runtime quản lý nhiều subscription và demand riêng, rồi áp dụng fan-out policy đã khai báo.

## 8. Fan-in: nhiều upstream đi vào một operator

Một Subscriber theo protocol nhận một Subscription cho một quan hệ upstream. Nếu graph có hai input như join(left, right), không thể đơn giản gọi subscribe từ hai Publisher vào cùng một Subscriber như thể protocol tự hiểu hai luồng.

Fan-in cần một operator chuyên biệt:

```mermaid
flowchart TB
    L["Left publisher"] --> ML["Internal left subscriber"]
    R["Right publisher"] --> MR["Internal right subscriber"]
    ML --> J["Join processor / coordinator"]
    MR --> J
    J --> O["Downstream publisher"]
    O --> S["Subscriber"]
```

Join operator tạo subscriber nội bộ riêng cho từng input, quản lý subscription và state cho hai phía, sau đó phát output qua một Publisher downstream.

### 8.1. Semantics của join

Graph cần khai báo:

- Join key và schema của hai phía.
- Inner, left outer, semi hoặc anti join.
- Cách xử lý duplicate key.
- Ordering guarantee của output.
- State retention và cleanup.
- Với stream vô hạn, window/time bound để tránh state tăng mãi.

Reactive Streams chỉ chuyên chở item và demand. Nó không định nghĩa phép join hoặc state matching.

### 8.2. Ghép hai nhánh độc lập không giống join theo key

thenCombine của CompletableFuture đợi hai future hoàn tất rồi ghép hai giá trị. Stream join thường phải ghép nhiều item đến theo thời gian, có thể cần key, window, watermark và state. Không thể thay stream join bằng một lần combine hai future nếu dữ liệu là vô hạn.

## 9. Ordering: protocol order và business order

Protocol yêu cầu signal của một subscription được tuần tự hóa. Điều đó không đồng nghĩa graph đã có mọi ordering guarantee mà nghiệp vụ cần.

Phân biệt:

- **Signal serialization:** không gọi đồng thời nhiều onNext trên cùng Subscriber.
- **Publisher emission order:** thứ tự item mà Publisher phát trên subscription.
- **Source order:** thứ tự dữ liệu gốc tại source.
- **Per-key order:** thứ tự event của cùng key.
- **Global order:** thứ tự toàn bộ event qua nhiều partition.

Một Publisher có thể phát tuần tự nhưng source đã được xử lý song song trước đó, khiến thứ tự business ban đầu không còn.

### 9.1. Global order có chi phí cao

Để giữ global order khi xử lý phân tán, hệ thống có thể cần sequence number, reorder buffer hoặc single coordinator. Điều này tăng memory, latency và có thể giảm parallelism.

### 9.2. Per-key order thường thực tế hơn

Nhiều ứng dụng chỉ cần thứ tự trong cùng customerId, accountId hoặc deviceId. Graph có thể partition theo key và đảm bảo một key được xử lý theo thứ tự. Protocol không biết key này; partitioner và keyed operator chịu trách nhiệm.

### 9.3. Unordered có thể mở rộng khả năng tối ưu

Nếu nghiệp vụ không yêu cầu order, graph có thể khai báo unordered. Runtime được phép reorder, batch hoặc combine trong giới hạn semantics. Chỉ bỏ ordering khi downstream thực sự không cần.

## 10. Partitioning và key affinity

Reactive Streams request(n) tính theo số item, không mô tả partition key. Một dataflow engine thường cần partition contract để định tuyến record:

```text
partition = hash(key) mod partitionCount
```

Ví dụ, mọi event có cùng accountId được đưa tới cùng logical partition để cập nhật state tuần tự.

### 10.1. Logical partition và worker

Graph nên khai báo logical partitioning như hash-by-accountId. Physical planner ánh xạ partition tới worker, thread hoặc process cụ thể. Không nên ghi cứng hostname vào graph definition nếu đó không phải ràng buộc topology nghiệp vụ.

### 10.2. Repartition và exchange

Khi hai input join theo key nhưng đang partition theo key khác nhau, runtime có thể cần shuffle/exchange. Exchange là chi tiết physical plan, nhưng semantics partition key và join key đến từ graph.

### 10.3. Skew

Một key chiếm 80% record có thể làm một partition nóng dù demand protocol hoàn toàn hợp lệ. Cần thống kê key distribution, local pre-aggregation hoặc salting nếu phép tính cho phép.

## 11. Event time, processing time và watermark

Reactive Streams protocol không có khái niệm event time hoặc watermark. onNext chỉ chuyển một item. Nếu graph cần xử lý theo thời gian sự kiện, thời gian phải được mang trong envelope hoặc metadata và được runtime/operator hiểu.

Ví dụ:

```java
import java.time.Instant;

record EventEnvelope<T>(
        String key,
        Instant eventTime,
        long sequence,
        T payload
) {}
```

Envelope này mang:

- key để partition hoặc giữ per-key order.
- eventTime để tính window.
- sequence để phát hiện duplicate hoặc sắp xếp lại nếu cần.
- payload là dữ liệu nghiệp vụ.

Watermark là metadata cho biết runtime tin rằng event time đã tiến tới một mốc nhất định theo policy. Nó không phải một signal chuẩn trong Flow.Subscriber. Một runtime có thể biểu diễn watermark như control event riêng hoặc metadata side channel.

### 11.1. Late events

Graph cần policy cho event tới trễ:

- Cho phép cập nhật window đã đóng trong một khoảng grace period.
- Route late event sang side output.
- Bỏ event quá trễ.
- Reopen window và phát correction.

Các quyết định này thuộc time/window semantics, không thuộc request(n).

## 12. State, checkpoint và delivery guarantee

Reactive Streams protocol không lưu state của operator. Processor có thể giữ state trong memory, nhưng protocol không quy định cách checkpoint, restore hoặc migrate state.

Graph state contract nên chỉ rõ:

- State global hay keyed.
- Schema và version của state.
- Retention/TTL.
- Snapshot/restore requirement.
- Quy tắc rescale hoặc migration.

### 12.1. Demand không phải acknowledgement bền vững

request(10) có nghĩa Subscriber sẵn sàng nhận tối đa 10 item theo demand. Nó không có nghĩa 10 item đó đã được xử lý thành công hoặc commit vào database.

### 12.2. onNext không phải durable commit

Publisher gọi onNext là chuyển item cho Subscriber theo protocol. Nếu Subscriber cập nhật memory rồi process crash trước khi sink commit, protocol không tự khôi phục dữ liệu.

### 12.3. Exactly-once cần cơ chế ngoài protocol

Exactly-once end-to-end thường cần phối hợp source offsets, checkpoint state, transactional sink hoặc idempotent write. Chỉ dùng Flow Publisher/Subscriber không tạo ra exactly-once.

### 12.4. Retry có thể tạo duplicate

Nếu runtime phát lại item sau failure, Subscriber có thể thấy cùng event nhiều lần. Graph cần idempotency key, deduplication hoặc transaction semantics phù hợp.

## 13. Error semantics: lỗi stream và lỗi record

Protocol có onError là terminal signal cho một subscription. Khi phát onError, Publisher kết thúc subscription đó.

Trong graph, cần phân biệt:

| Loại lỗi | Ý nghĩa | Cách xử lý thường gặp |
| --- | --- | --- |
| Stream failure | Source hoặc operator không thể tiếp tục stream. | onError, retry/restart theo runtime policy. |
| Record failure | Một record không hợp lệ hoặc không xử lý được. | Side output, DLQ, skip hoặc correction. |
| Infrastructure failure | Network, worker hoặc storage lỗi. | Retry, failover, checkpoint recovery. |
| Business rejection | Record vi phạm rule nghiệp vụ. | Kết quả reject bình thường hoặc error branch. |

Không nên dùng onError cho mọi lỗi validation nếu graph cần tiếp tục xử lý các record khác. Có thể bọc kết quả thành Success/Failure data hoặc route lỗi qua side output.

### 13.1. Retry không được protocol quy định

Protocol không định nghĩa retry count, backoff, jitter hay retryable exception. Runtime/application phải quy định policy. Retry side effect cần idempotency hoặc transaction.

### 13.2. Terminal signal và graph lifecycle

onComplete kết thúc một subscription bình thường. Nó không nhất thiết có nghĩa toàn graph đã hoàn tất: graph có thể có nhiều source, nhánh hoặc window đang hoạt động. Graph coordinator phải xác định điều kiện hoàn tất toàn cục.

## 14. Cancellation ở protocol và cancellation của graph

Subscription.cancel() hủy một quan hệ Publisher-Subscriber. Graph cancellation có phạm vi rộng hơn:

- Hủy source subscriptions.
- Hủy inner subscriptions của flatMap.
- Ngừng scheduled tasks/timers.
- Dừng network exchange.
- Flush hoặc rollback buffer theo policy.
- Giải phóng state/resource.
- Ngăn sink nhận thêm output.

Nếu một nhánh graph thất bại, coordinator có thể hủy các nhánh còn lại theo failure policy. Đây là orchestration ở cấp graph, không tự động được Flow protocol thực hiện.

Cancellation thường là best effort. Nó không rollback side effect đã commit; nếu cần compensation, graph phải định nghĩa riêng.

## 15. Runtime adapter: nơi nối hai lớp

Một kiến trúc tách lớp có thể gồm:

```mermaid
flowchart TB
    GD["Graph definition<br/>node / edge / schema / semantics"] --> VA["Graph validator"]
    VA --> PP["Physical planner"]
    CAP["Runtime capabilities"] --> PP
    PP --> RA["Reactive runtime adapter"]
    RA --> SUB["Flow subscriptions"]
    RA --> BUF["Bounded buffers"]
    RA --> EX["Executor / scheduler"]
    RA --> ST["State / checkpoint adapter"]
    SUB --> OPS["Operator implementations"]
    BUF --> OPS
    EX --> OPS
    ST --> OPS
```

Runtime adapter là nơi chuyển logical contract thành protocol và resource cụ thể. Nó cần:

1. Validate schema/port compatibility.
2. Kiểm tra runtime có capability cần thiết không.
3. Tạo operator instance.
4. Nối Publisher/Subscriber hoặc Processor.
5. Chuyển demand theo cardinality.
6. Áp dụng partition, ordering và buffer policy.
7. Truyền error/cancel theo graph policy.
8. Gắn metrics, tracing và lifecycle.

### 15.1. Capability negotiation

Ví dụ graph yêu cầu per-key ordering và bounded backpressure. Runtime phải chứng minh có partition affinity và demand control. Nếu graph yêu cầu event-time watermark nhưng runtime chỉ hỗ trợ processing time, planner phải từ chối hoặc yêu cầu người cấu hình chấp nhận semantics khác một cách tường minh.

### 15.2. Một logical edge không nhất thiết là một physical connection

Một edge logic có thể được chia thành nhiều channel theo partition. Ngược lại, nhiều edge logic có thể dùng chung một network connection hoặc multiplexed channel. Logical graph và physical topology có quan hệ nhưng không đồng nhất.

## 16. Ví dụ Java 17: khai báo edge contract và nối Flow

Ví dụ sau minh họa graph contract tách khỏi Flow subscription. Nó định nghĩa key, ordering và giới hạn in-flight ở lớp graph; adapter chịu trách nhiệm kiểm tra rồi kết nối Publisher với Subscriber.

Mã Java 17+, lưu thành FlowGraphBoundaryDemo.java:

```java
import java.util.Objects;
import java.util.concurrent.Flow;

public final class FlowGraphBoundaryDemo {
    enum Ordering {
        UNORDERED,
        PER_KEY,
        GLOBAL
    }

    enum Partitioning {
        NONE,
        HASH_BY_KEY
    }

    record EdgeContract(
            String edgeId,
            String keyField,
            Partitioning partitioning,
            Ordering ordering,
            int maxInFlight) {
        EdgeContract {
            Objects.requireNonNull(edgeId);
            Objects.requireNonNull(partitioning);
            Objects.requireNonNull(ordering);
            if (edgeId.isBlank() || maxInFlight <= 0) {
                throw new IllegalArgumentException("Invalid edge contract");
            }
            if (partitioning == Partitioning.HASH_BY_KEY
                    && (keyField == null || keyField.isBlank())) {
                throw new IllegalArgumentException(
                        "HASH_BY_KEY requires keyField");
            }
        }
    }

    record RuntimeCapabilities(
            boolean boundedDemand,
            boolean perKeyOrdering,
            boolean globalOrdering,
            boolean keyedPartitioning) {}

    static void validate(
            EdgeContract edge, RuntimeCapabilities capabilities) {
        if (edge.maxInFlight() > 0 && !capabilities.boundedDemand()) {
            throw new IllegalStateException(
                    "Runtime does not support bounded demand");
        }
        if (edge.partitioning() == Partitioning.HASH_BY_KEY
                && !capabilities.keyedPartitioning()) {
            throw new IllegalStateException(
                    "Runtime does not support keyed partitioning");
        }
        if (edge.ordering() == Ordering.PER_KEY
                && !capabilities.perKeyOrdering()) {
            throw new IllegalStateException(
                    "Runtime does not support per-key ordering");
        }
        if (edge.ordering() == Ordering.GLOBAL
                && !capabilities.globalOrdering()) {
            throw new IllegalStateException(
                    "Runtime does not support global ordering");
        }
    }

    static <T> void connectDirectly(
            EdgeContract edge,
            RuntimeCapabilities capabilities,
            Flow.Publisher<T> publisher,
            Flow.Subscriber<T> subscriber) {
        validate(edge, capabilities);

        // Direct subscription only wires the protocol.
        // A production adapter must also enforce key, ordering,
        // buffering and max-in-flight semantics.
        publisher.subscribe(subscriber);
    }
}
```

Điểm cần quan sát:

- EdgeContract mô tả yêu cầu logic của cạnh.
- RuntimeCapabilities mô tả khả năng của runtime.
- validate từ chối graph khi runtime thiếu capability bắt buộc.
- connectDirectly chỉ thiết lập Flow subscription.
- Comment trong adapter nhắc rằng subscription không tự thực thi key/order/buffer policy.

### 16.1. Giới hạn của ví dụ

- Đây là skeleton minh họa ranh giới kiến trúc, không phải một Flow runtime hoàn chỉnh.
- maxInFlight cần được enforce bởi Subscriber demand và bounded buffer thực tế; validate đơn thuần chưa giới hạn số item.
- Keyed partitioning và ordering cần operator/transport hỗ trợ.
- Ví dụ chưa xử lý fan-in, fan-out, checkpoint, retry hoặc distributed exchange.

## 17. Kiểm thử protocol và graph semantics riêng biệt

Hai lớp cần hai nhóm test khác nhau.

### 17.1. Protocol tests

Kiểm tra:

- onSubscribe xuất hiện trước signal khác.
- Không phát vượt demand.
- request không hợp lệ dẫn tới lỗi.
- Signal được tuần tự hóa.
- onError/onComplete là terminal.
- cancel được tôn trọng.
- Không phát null.

Nếu tự triển khai Publisher/Processor tổng quát, dùng Reactive Streams TCK hoặc bộ contract test tương ứng.

### 17.2. Graph semantics tests

Kiểm tra:

- Schema output/input tương thích.
- Filter giữ đúng record.
- Key được partition đúng.
- Per-key ordering được bảo toàn.
- Join/aggregate cho kết quả đúng.
- Watermark/window và late event đúng policy.
- State được checkpoint/restore.
- Retry không làm nhân side effect ngoài contract.
- Sink commit theo delivery guarantee đã khai báo.

### 17.3. Adapter integration tests

Kiểm tra ranh giới giữa hai lớp:

- Demand được chuyển qua operator chain đúng.
- Filter/flatMap không làm vượt buffer.
- Cancellation tới source và inner subscriptions.
- Error được chuyển theo graph policy.
- Serialization/schema version tương thích.
- Subscriber chậm không làm memory tăng không giới hạn.

Một protocol test pass không chứng minh graph semantics đúng. Một graph unit test pass cũng không chứng minh implementation tuân thủ Reactive Streams protocol.

## 18. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Xem subscribe là đã triển khai xong edge | Thiếu key, schema, ordering và lifecycle. | Xác định edge contract và adapter. |
| Nghĩ request(n) là acknowledgement | Nhầm demand với xử lý/commit thành công. | Tách demand khỏi ack/checkpoint. |
| Nghĩ Flow tự cung cấp exactly-once | Có thể mất hoặc nhân output khi retry/replay. | Dùng transaction, checkpoint hoặc idempotency. |
| Nối hai Publisher vào cùng một Subscriber để join | Vi phạm mô hình một subscription cho subscriber. | Tạo join operator với subscriber nội bộ riêng. |
| Nghĩ nhiều Subscriber luôn nhận bản sao | Sai với unicast/load-balancing publisher. | Khai báo broadcast/multicast semantics. |
| Truyền demand một-một qua filter | Downstream có thể không nhận đủ output. | Quy đổi demand theo cardinality. |
| Bỏ qua event time và watermark | Window/late event xử lý sai. | Khai báo time semantics trong graph. |
| Nhầm signal serialization với business ordering | Event có thể sai thứ tự theo key/source. | Khai báo ordering và partition contract. |
| Dùng queue vô hạn làm adapter | Memory tăng khi downstream chậm. | Bounded buffer và demand propagation. |
| Dùng onError cho record rejection | Một record lỗi làm chết cả subscription. | Side output hoặc result envelope. |
| Cho rằng cancel rollback side effect | Dữ liệu đã commit không được hoàn tác. | Transaction hoặc compensation riêng. |
| Chỉ kiểm thử protocol | Logic join/window/state có thể vẫn sai. | Test protocol, graph và adapter riêng. |

## 19. Quy trình thiết kế ranh giới Reactive Streams/dataflow

### Bước 1 — Định nghĩa graph semantics

Khai báo node, port, schema, cardinality, key, ordering, time, state và failure policy trước khi chọn transport.

### Bước 2 — Xác định protocol boundary

Chọn cạnh nào dùng Flow Publisher/Subscriber, cạnh nào cần channel, exchange hoặc adapter riêng.

### Bước 3 — Định nghĩa demand policy

Xác định max in-flight, batch size, buffer capacity và cách operator chuyển demand upstream.

### Bước 4 — Xác định fan-in/fan-out

Chọn broadcast, load balancing, merge, join hoặc branch routing. Ghi rõ policy khi một nhánh chậm.

### Bước 5 — Chọn ordering và partition contract

Xác định unordered, per-key hay global ordering. Chọn partition key và chiến lược xử lý skew.

### Bước 6 — Định nghĩa time/state semantics

Chọn event time, watermark, window, state retention, checkpoint và restore behavior.

### Bước 7 — Định nghĩa failure/delivery semantics

Phân biệt record failure và stream failure; quy định retry, idempotency, duplicate handling và sink commit.

### Bước 8 — Kiểm tra runtime capabilities

Đảm bảo runtime hỗ trợ mọi semantics bắt buộc. Fail-fast khi capability thiếu.

### Bước 9 — Triển khai adapter

Nối Publisher/Subscriber, quản lý Processor, buffer, executor, serialization, metrics và cancellation.

### Bước 10 — Kiểm thử từng lớp

Chạy protocol tests, graph semantics tests và adapter integration tests với subscriber nhanh/chậm, lỗi, cancel và workload lệch.

## 20. Bài tập tự đánh giá

**Bài A — Phân biệt lớp.** request(100) thuộc Reactive Streams protocol hay graph semantics?

**Gợi ý:** Protocol. Nó thể hiện demand theo số item.

**Bài B — Partition key.** Việc mọi Order cùng customerId tới một logical partition thuộc lớp nào?

**Gợi ý:** Graph/partition semantics và physical runtime; Flow protocol không biết key.

**Bài C — Exactly-once.** Subscriber nhận onNext có đồng nghĩa item đã commit bền vững không?

**Gợi ý:** Không. Protocol chỉ chuyển item; commit cần sink/transaction/checkpoint contract.

**Bài D — Fan-in.** Vì sao hai Publisher không thể tùy tiện gọi subscribe với cùng một Subscriber để tạo join?

**Gợi ý:** Mỗi Subscriber protocol quản lý một subscription upstream; join cần operator quản lý nhiều subscription riêng và state matching.

**Bài E — Filter demand.** Downstream request 5 output nhưng filter loại 20 input đầu. Processor cần làm gì?

**Gợi ý:** Tiếp tục lấy input trong giới hạn buffer/concurrency cho tới khi đủ 5 output hoặc upstream kết thúc/lỗi.

**Bài F — Ordering.** Các onNext được tuần tự hóa có bảo đảm event theo accountId đúng thứ tự source không?

**Gợi ý:** Không. Signal serialization chỉ ngăn callback đồng thời; per-key order cần partitioner và ordering contract.

**Bài G — Event time.** Flow API có signal watermark chuẩn không?

**Gợi ý:** Không. Event time/watermark là semantics của graph/runtime, có thể được mang bằng envelope hoặc control channel.

**Bài H — Testing.** Vì sao protocol TCK pass vẫn chưa đủ để kết luận dataflow graph đúng?

**Gợi ý:** TCK kiểm tra protocol behavior; nó không xác minh join, partition, ordering, window, state hay delivery semantics nghiệp vụ.

## 21. Ghi nhớ

**Reactive Streams là giao thức trao đổi tín hiệu và demand; dataflow graph là mô hình mô tả ý nghĩa xử lý và các bảo đảm dữ liệu.** Publisher, Subscriber, Subscription và Processor tạo nền tảng vận chuyển bất đồng bộ có backpressure. Graph bổ sung schema, cardinality, key, ordering, event time, state, error và delivery semantics.

Một edge logic có thể dùng subscription, nhưng subscription không tự thực hiện toàn bộ hợp đồng của edge. Runtime adapter phải chuyển demand theo cardinality, quản lý fan-in/fan-out, partition, buffer, state, cancellation và lỗi. Hãy kiểm thử riêng protocol, graph semantics và adapter để biết chính xác mỗi lớp đang bảo đảm điều gì.
