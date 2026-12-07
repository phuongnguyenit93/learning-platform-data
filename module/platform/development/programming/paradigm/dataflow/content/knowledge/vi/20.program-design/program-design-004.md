# Thiết kế đồ thị con với hợp đồng cổng rõ ràng

Một chương trình dataflow lớn thường được chia thành nhiều phần: đọc và chuẩn hóa dữ liệu, kiểm tra nghiệp vụ, làm giàu, tính toán, ghi kết quả hoặc phát sự kiện. Nếu nối trực tiếp mọi operator thành một graph duy nhất, cấu trúc nội bộ dễ rò rỉ ra caller; thay đổi nhỏ ở một nhánh có thể buộc nhiều phần khác phải sửa theo.

**Đồ thị con (subgraph)** đóng gói một nhóm operator thành một đơn vị có ranh giới. Caller kết nối với subgraph qua các **cổng vào (input ports)** và **cổng ra (output ports)**. Một subgraph có thể được thay thế hoặc tái sử dụng khi các cổng và contract của nó được giữ tương thích.

Bài thuộc chương **Thiết kế chương trình** của module **DATAFLOW_PROGRAMMING**. Nội dung trình bày cách xác định ranh giới subgraph, thiết kế cổng định kiểu, mô tả schema/version, cardinality, time/order/delivery semantics, error handling, backpressure, ownership và lifecycle. Ta cũng xây dựng cách kiểm tra contract khi ghép graph, xử lý adapter và versioning, cùng ví dụ Java 17 đóng gói luồng xử lý đơn hàng thành một subgraph có input/output contract rõ ràng.

## 1. Subgraph là đơn vị cấu trúc của chương trình dataflow

Một graph biểu diễn các node xử lý và cạnh truyền dữ liệu. Subgraph là một phần liên thông hoặc một nhóm node được chọn có chủ đích để cung cấp một chức năng.

Ví dụ một luồng xử lý đơn hàng:

~~~mermaid
flowchart LR
    S["Order source"] --> V["Validate"]
    V --> N["Normalize"]
    N --> P["Enrich product"]
    P --> R["Risk check"]
    R --> A["Aggregate result"]
    A --> O["Output"]
~~~

Có thể đóng gói các node Validate, Normalize, Enrich và Risk thành một subgraph:

~~~mermaid
flowchart LR
    I["Input port: Order"] --> SG["Order validation and enrichment"]
    SG --> O["Output port: ValidatedOrder"]
    SG --> E["Error port: RejectedOrder"]
~~~

Caller chỉ cần biết:
- Subgraph nhận loại dữ liệu nào.
- Subgraph có thể phát những loại output nào.
- Có thể phát bao nhiêu output cho mỗi input.
- Output mang timestamp, key và ordering semantics nào.
- Lỗi được phát qua cổng hay làm task fail.
- Subgraph xử lý demand/backpressure và cancellation ra sao.

Caller không cần biết subgraph dùng bao nhiêu operator hoặc chạy trên bao nhiêu worker. Đó là ranh giới đóng gói quan trọng.

### 1.1. Subgraph không chỉ là một nhóm node được đặt tên

Một nhóm node chỉ thực sự là component có thể ghép khi nó có:
- Input/output ports ổn định.
- Data contract cho từng port.
- Quy tắc ownership và lifecycle.
- Error và cancellation semantics.
- Cấu hình được kiểm tra.
- Cách quan sát và định danh.
- Quy tắc tương thích khi thay đổi.

Nếu chỉ đặt tên cho một đoạn graph nhưng caller vẫn phụ thuộc vào node nội bộ, ta chưa tạo được abstraction bền vững.

## 2. Chọn ranh giới subgraph

Ranh giới nên phản ánh một trách nhiệm có ý nghĩa trong hệ thống, ví dụ:
- Validate và normalize event.
- Enrich dữ liệu từ reference stream.
- Tính aggregate theo key/window.
- Phân loại và route message.
- Thực hiện một bước workflow.
- Đóng gói adapter tới một hệ thống bên ngoài.

Một subgraph quá nhỏ khiến graph có nhiều component vụn và contract khó quản lý. Một subgraph quá lớn khiến khó tái sử dụng, kiểm thử và thay đổi độc lập.

### 2.1. Dấu hiệu nên tách subgraph

Nên cân nhắc tách khi:
- Một nhóm operator có một mục tiêu nghiệp vụ rõ.
- Cùng một logic được dùng ở nhiều graph.
- Nhóm operator có state hoặc lifecycle riêng.
- Một nhóm có thể scale hoặc deploy độc lập.
- Caller chỉ cần một vài input/output ổn định.
- Cần cô lập lỗi hoặc chính sách retry.
- Nhóm có thể được kiểm thử như một đơn vị.

### 2.2. Dấu hiệu chưa nên tách

Chưa cần tách nếu:
- Nhóm chỉ có một phép biến đổi rất nhỏ và không có ý nghĩa tái sử dụng.
- Ranh giới làm tăng serialization/network hop không cần thiết.
- Contract phải phơi bày quá nhiều chi tiết nội bộ.
- Hai phía phụ thuộc chặt vào cùng state và không thể xác định ownership.
- Component chỉ tồn tại để tạo thêm tầng wrapper không mang lại lợi ích.

Ranh giới logic không bắt buộc là ranh giới process. Subgraph có thể được inline trong cùng runtime, chạy như một task group hoặc được triển khai thành service riêng. Chọn topology triển khai sau khi xác định semantics và yêu cầu vận hành.

## 3. Input port và output port

Mỗi port là điểm giao tiếp của subgraph với graph bên ngoài.

Một input port mô tả:
- Tên và định danh.
- Kiểu dữ liệu hoặc schema.
- Cardinality: một hay nhiều input stream.
- Required/optional.
- Key và partitioning.
- Timestamp/time domain.
- Delivery và ordering.
- Demand/backpressure.
- Validation và error behavior.

Một output port mô tả:
- Kiểu dữ liệu/schema được phát.
- Cardinality và fan-out.
- Có thể phát zero, one hay many outputs cho mỗi input.
- Ordering và timestamp propagation.
- Delivery guarantee.
- Error channel hoặc terminal failure.
- Completion và cancellation semantics.

~~~mermaid
flowchart TB
    subgraph G["Caller graph"]
      U["Upstream operator"]
      D["Downstream operator"]
    end
    subgraph SG["Subgraph: OrderRisk"]
      IP(("orders: InputPort")) --> V["Validate"]
      V --> R["Risk score"]
      R --> OP(("approved: OutputPort"))
      V --> EP(("rejected: ErrorPort"))
    end
    U --> IP
    OP --> D
~~~

Tên port nên thể hiện vai trò dữ liệu, chẳng hạn `orders`, `referenceData`, `approvedOrders`, `rejectedOrders`. Tên như `input1`, `output2` chỉ phù hợp với graph builder nội bộ hoặc generated code.

## 4. Hợp đồng dữ liệu của port

Port cần mô tả dữ liệu đủ rõ để caller và subgraph hiểu giống nhau.

Một contract có thể gồm:

| Thuộc tính | Câu hỏi cần trả lời |
| --- | --- |
| Type/schema | Record có field và kiểu nào? |
| Required fields | Field nào bắt buộc, field nào nullable? |
| Schema version | Cách thêm/bỏ/đổi field được quản lý ra sao? |
| Key | Record được định danh hoặc partition theo field nào? |
| Timestamp | Timestamp là event time hay processing time? |
| Units | Giá trị số dùng đơn vị nào? |
| Encoding | Dữ liệu truyền dạng object, bytes hay schema encoding? |
| Null semantics | Null, missing và default có khác nhau không? |
| Validation | Record không hợp lệ bị reject, quarantine hay fail? |

Ngoài schema, metadata của port còn cần làm rõ hai khái niệm cấu trúc: `required` cho biết port bắt buộc phải được nối khi build graph hay có thể bỏ trống; `cardinality` cho biết số record/luồng được chấp nhận hoặc phát ra theo contract. Một output port bắt buộc được nối vẫn có thể phát zero record trong một lần chạy nếu cardinality cho phép.

Ví dụ `Order` có `orderId`, `customerId`, `amountMinor`, `currency` và `eventTime`. Contract phải nói `amountMinor` là đơn vị nhỏ nhất của currency (ví dụ cent), không phải số tiền decimal tùy ý. Nếu không, hai graph có thể cùng nhận một kiểu `long` nhưng diễn giải khác nhau.

### 4.1. Phân biệt missing, null và default

Ba trạng thái này có thể mang ý nghĩa khác nhau:
- Field không xuất hiện trong schema/message.
- Field có mặt nhưng giá trị null.
- Field được điền default.

Khi version schema thay đổi, cần xác định consumer cũ xử lý field mới như thế nào. Không tự động coi missing là null hoặc 0 nếu điều đó làm thay đổi nghiệp vụ.

### 4.2. Schema evolution

Một quy tắc tương thích thường dùng:
- Thêm optional field có default: thường backward compatible nếu reader cũ bỏ qua field lạ.
- Thêm required field: thường breaking nếu producer cũ không cung cấp.
- Xóa field đang được consumer dùng: breaking.
- Đổi type: chỉ an toàn khi có quy tắc chuyển đổi tương thích.
- Đổi units hoặc meaning mà không đổi type: breaking về semantics dù schema kỹ thuật không đổi.

Schema registry hoặc contract tests có thể kiểm tra cấu trúc, nhưng không tự phát hiện mọi thay đổi ý nghĩa nghiệp vụ.

## 5. Cardinality và fan-in/fan-out

Port phải nói rõ quan hệ số lượng giữa input và output.

Một operator có thể:
- 1 input → 0..1 output: filter.
- 1 input → 1 output: map.
- 1 input → 0..N output: flatMap/split.
- N inputs → 1 output: join/aggregate.
- N inputs → N outputs: routing hoặc multiplexing.

| Cardinality | Ví dụ | Điều cần làm rõ |
| --- | --- | --- |
| One-to-one | Chuẩn hóa record | Có giữ identity/key không? |
| One-to-zero-or-one | Filter | Điều kiện nào loại record? |
| One-to-many | Expand order thành order lines | Có giới hạn fan-out không? |
| Many-to-one | Aggregate | Window/key và completion semantics |
| Many-to-many | Join hai stream | Join key, time bounds, state retention |

Nếu subgraph có fan-out không giới hạn, downstream chậm có thể làm buffer tăng không kiểm soát. Contract cần giới hạn số output, kích thước batch hoặc policy khi vượt quota.

## 6. Time, ordering và partition contract

Hai graph có thể trao đổi cùng một schema nhưng vẫn không tương thích nếu hiểu timestamp hoặc thứ tự khác nhau.

### 6.1. Time domain

Port cần xác định timestamp là:
- **Event time:** thời điểm sự kiện xảy ra trong miền nghiệp vụ.
- **Processing time:** thời điểm runtime xử lý.
- **Ingestion time:** thời điểm source nhận dữ liệu.

Nếu input port nhận event time, subgraph không nên âm thầm thay bằng processing time. Output cần nói timestamp được giữ, biến đổi, tổng hợp hay tạo mới.

Với windowed subgraph, contract có thể yêu cầu:
- Watermark input.
- Allowed lateness.
- Late event policy.
- Window alignment.
- Timer semantics.
- Finalization behavior.

### 6.2. Ordering

Cần xác định thứ tự được bảo đảm ở phạm vi nào:
- Không có ordering guarantee.
- FIFO trong một input partition.
- Per-key ordering.
- Global ordering.
- Ordering theo sequence/version.

Global ordering thường tốn chi phí và hạn chế parallelism. Nếu nghiệp vụ chỉ cần per-key ordering, nên ghi rõ key để runtime có thể phân vùng độc lập.

### 6.3. Partitioning và key affinity

Subgraph stateful có thể cần mọi record của cùng key đi tới cùng state owner. Port cần khai báo partition key và yêu cầu affinity. Nếu upstream partition theo `customerId` còn subgraph state theo `accountId`, cần repartition hoặc mapping rõ ràng.

Không được mặc định partitioning được giữ sau mọi transform. Một phép đổi key có thể làm mất locality và cần network shuffle.

## 7. Delivery, retry và error contract

Input/output port cần nói rõ semantics giao nhận:
- At-most-once.
- At-least-once.
- Exactly-once trong một phạm vi transaction/checkpoint.
- Best-effort nếu mất dữ liệu được chấp nhận.

Nếu input at-least-once nhưng subgraph có state mutation không idempotent, duplicate có thể làm sai kết quả. Contract cần yêu cầu stable event ID, sequence hoặc dedupe behavior.

### 7.1. Error port và terminal failure

Có hai loại lỗi cần phân biệt:

- **Data error:** một record không hợp lệ nhưng graph vẫn có thể tiếp tục. Có thể phát ra `rejected`/`deadLetter` port.
- **Execution error:** operator, resource hoặc dependency lỗi khiến subgraph không thể tiếp tục. Có thể fail task/subgraph và yêu cầu retry/recovery.

Không nên đưa mọi exception vào error port rồi tiếp tục vô điều kiện. Lỗi hệ thống như state store unavailable hoặc corrupted checkpoint có thể cần dừng task để giữ correctness.

Một error port nên có schema chứa:
- Original record hoặc reference tới record.
- Error code/category.
- Message có thể chẩn đoán.
- Operator/stage phát sinh lỗi.
- Attempt và timestamp.
- Correlation/event ID.

Tránh đưa secret hoặc payload nhạy cảm vào error message/log.

### 7.2. Retry ownership

Contract phải xác định ai retry:
- Source connector retry đọc.
- Operator retry một operation.
- Runtime retry task/subgraph từ checkpoint.
- Caller retry toàn subgraph.

Nhiều tầng retry không có coordination có thể nhân số lần thử theo cấp số nhân. Nên chỉ định một retry owner chính, giới hạn attempt/deadline và truyền cancellation khi retry không còn cần thiết.

## 8. Backpressure và flow-control contract

Subgraph phải nói rõ cách nó phản ứng khi downstream chậm hoặc upstream phát quá nhanh.

Các lựa chọn:
- Propagate demand/backpressure ngược về upstream.
- Dùng bounded buffer.
- Pause/resume source.
- Throttle theo quota.
- Reject hoặc drop theo policy được công bố.
- Spill to disk nếu có durability và cleanup contract.

~~~mermaid
flowchart LR
    U["Upstream"] -->|Demand/data| I["Input port"]
    I --> P["Subgraph operators"]
    P --> O["Output port"]
    O --> D["Downstream"]
    D -. "Demand giảm" .-> O
    O -. "Backpressure" .-> P
    P -. "Pause/throttle" .-> I
~~~

Contract cần nêu:
- Buffer capacity theo record/byte.
- Hành vi khi buffer đầy.
- Timeout và cancellation.
- Có drop dữ liệu hay không.
- Có thể pause source không.
- Có đảm bảo fairness giữa nhiều input port không.

Một subgraph không được quảng bá backpressure support nếu nó thực tế gom toàn bộ input vào unbounded queue.

## 9. Lifecycle và resource ownership

Khi graph được tạo, chạy, dừng hoặc restore, caller và subgraph phải thống nhất ai sở hữu resource nào.

Lifecycle phổ biến:
1. **Build:** xác thực port, schema và cấu hình.
2. **Prepare:** tạo connection, state handle và operator.
3. **Start:** bắt đầu nhận demand và xử lý.
4. **Run:** xử lý record/batch.
5. **Checkpoint:** snapshot state và progress.
6. **Stop:** ngừng nhận input, drain hoặc cancel in-flight work.
7. **Close:** giải phóng resource.

Cần quy định:
- Ai tạo và đóng connection.
- Subgraph có thể chạy nhiều instance song song không.
- State có shared hay per-instance.
- Restart có giữ stable operator ID không.
- Cancellation có truyền tới source và child operator không.
- Shutdown graceful cần drain bao lâu.
- Resource nào được inject từ caller và resource nào do subgraph tạo.

Nếu cả caller lẫn subgraph cùng đóng một shared connection, có thể gây lỗi cho component khác. Ownership phải duy nhất hoặc có reference counting/managed lifecycle rõ.

## 10. Configuration và dependency injection

Cấu hình là một phần của contract. Không nên để caller truy cập trực tiếp field nội bộ của operator.

Ví dụ config công khai:
- `maxInFlight`.
- `bufferCapacity`.
- `validationMode`.
- `allowedLateness`.
- `retryPolicy`.
- `parallelism`.
- `outputMode`.

Mỗi field cần:
- Type và default.
- Miền giá trị hợp lệ.
- Có thể thay đổi lúc runtime hay chỉ lúc build.
- Có ảnh hưởng tới semantics hay chỉ performance.
- Cách version hóa.

Dependency như database client, schema registry, clock hoặc metrics registry nên được inject qua factory/context. Điều này giúp test bằng fake dependency và tránh subgraph tự tạo kết nối toàn cục khó quản lý.

## 11. Ghép subgraph và kiểm tra contract

Graph builder cần kiểm tra compatibility trước khi chạy.

~~~mermaid
flowchart TD
    A["Caller output port"] --> B{"Type/schema compatible?"}
    B -->|No| X["Build error hoặc adapter tường minh"]
    B -->|Yes| C{"Time/key/order compatible?"}
    C -->|No| Y["Yêu cầu transform/repartition"]
    C -->|Yes| D{"Delivery/backpressure compatible?"}
    D -->|No| Z["Yêu cầu adapter/policy"]
    D -->|Yes| E["Connect ports"]
~~~

Các kiểm tra cơ bản:
1. Kiểu dữ liệu và schema tương thích.
2. Required fields được cung cấp.
3. Units, null semantics và version tương thích.
4. Cardinality phù hợp với downstream.
5. Timestamp/time domain không bị mất.
6. Partition key và ordering đáp ứng yêu cầu.
7. Delivery guarantee không yếu hơn contract mà consumer cần.
8. Backpressure và buffer limits tương thích.
9. Error port được nối hoặc có policy xử lý.
10. Lifecycle và resource ownership không xung đột.

Build-time validation giúp lỗi cấu hình xuất hiện trước khi job chạy, thay vì chỉ lộ ra khi có record đầu tiên.

## 12. Adapter tại ranh giới

Nếu hai port chưa tương thích, dùng adapter có chủ đích thay vì ngầm ép kiểu hoặc bỏ metadata.

Ví dụ:
- Schema adapter: đổi tên field, thêm default, cast có kiểm tra.
- Time adapter: chuyển timezone hoặc gắn timestamp từ nguồn đã xác định.
- Key adapter: đổi partition key và thực hiện repartition.
- Delivery adapter: thêm inbox/dedupe hoặc transactional sink.
- Rate adapter: buffer/throttle để đáp ứng demand.
- Error adapter: chuyển exception/data error thành error record theo schema.

Adapter có chi phí và semantics riêng. Nên thể hiện nó trong graph plan để quan sát được latency, bytes, retry và state. Không nên che một network shuffle hoặc durable queue lớn bên trong adapter nhỏ không có metric.

## 13. Subgraph composition và tái sử dụng

Một subgraph có thể được dùng theo nhiều cách:
- Inline trong graph caller.
- Instantiate nhiều lần với config khác nhau.
- Dùng như template/factory.
- Deploy thành remote stage nếu cần process boundary.
- Lồng subgraph bên trong subgraph khác.

Để tái sử dụng an toàn:
- Giữ port names và semantics ổn định.
- Không để output phụ thuộc thứ tự nội bộ không được khai báo.
- Không chia sẻ mutable state giữa instances trừ khi contract cho phép.
- Định danh state/operator ổn định khi restore.
- Cho phép config khác nhau mà không thay đổi schema bất ngờ.
- Tách interface công khai khỏi internal node IDs.

Composition không có nghĩa mọi subgraph đều nên chạy remote. Nếu subgraph chỉ là nhóm operator rẻ và trao đổi nhiều record, inline có thể hiệu quả hơn. Remote deployment phù hợp khi cần isolation, scaling, independent release hoặc resource boundary.

## 14. Versioning và compatibility của subgraph

Một subgraph có ít nhất hai loại version:
- **Contract version:** schema và semantics của input/output ports.
- **Implementation version:** code/operator graph bên trong.

Implementation có thể đổi mà không đổi contract nếu hành vi quan sát được vẫn tương thích. Ngược lại, đổi đơn vị tiền hoặc ordering guarantee là contract change dù code/API không đổi.

### 14.1. Thay đổi tương thích

Thường có thể tương thích nếu:
- Thêm output optional mà caller cũ bỏ qua.
- Thêm input optional có default.
- Tối ưu internal graph nhưng giữ kết quả và error semantics.
- Thay physical operator nhưng giữ ordering/delivery contract.

### 14.2. Thay đổi phá vỡ tương thích

Có thể breaking nếu:
- Đổi type hoặc units.
- Xóa/đổi tên required field.
- Đổi event time sang processing time.
- Yếu ordering guarantee.
- Đổi one-to-one thành one-to-many mà caller không xử lý.
- Chuyển error thành silent drop.
- Thay at-least-once bằng at-most-once.
- Thay đổi partition key hoặc state identity làm restore không tương thích.

Có thể dùng expand-migrate-contract:
1. Mở rộng schema để reader cũ và mới cùng đọc.
2. Deploy consumer hỗ trợ schema mới.
3. Chuyển producer.
4. Theo dõi và migrate state.
5. Sau thời gian tương thích, bỏ field cũ ở version contract tiếp theo.

## 15. Quan sát và kiểm thử subgraph

Mỗi instance nên có identity để trace dữ liệu xuyên qua ranh giới:
- `subgraphId`.
- `instanceId`.
- `contractVersion`.
- `graphVersion`.
- `inputPort`/`outputPort`.
- `operatorId`.
- `partitionKey` hoặc partition ID.
- `eventId`/correlation ID.

Metric hữu ích:
- Records/bytes vào và ra mỗi port.
- Input/output rate.
- Buffer occupancy.
- Backpressure duration.
- Queue wait và processing latency.
- Rejected/error records.
- Retry và duplicate count.
- Checkpoint/restore duration.
- Active instances và resource usage.

### 15.1. Contract tests

Kiểm thử độc lập từng subgraph:
- Input hợp lệ cho output mong đợi.
- Field thiếu/null và schema version cũ.
- Cardinality zero/one/many.
- Ordering và timestamp propagation.
- Late event và watermark behavior.
- Backpressure khi downstream chậm.
- Cancellation và graceful shutdown.
- Retry sau lỗi transient.
- State restore sau checkpoint.
- Error port và terminal failure.
- Nhiều instance chạy song song không chia sẻ state ngoài ý muốn.

Ngoài unit test, cần integration test khi ghép subgraph với source/sink thật hoặc adapter. Một contract có thể đúng trong fake runtime nhưng sai khi connector thực tế không hỗ trợ demand, ordering hoặc transaction như kỳ vọng.

## 16. Java 17: subgraph xử lý đơn hàng với typed ports

Ví dụ sau mô tả một subgraph có:
- Input port nhận `Order`.
- Output port phát `ValidatedOrder`.
- Error port phát `RejectedOrder`.
- Contract khai báo schema version, cardinality và delivery semantics.
- Factory tạo subgraph từ dependency được inject.

Ví dụ dùng interface để minh họa ranh giới. Runtime graph builder thực tế sẽ nối các port vào operator implementation và kiểm tra contract trước khi start.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.List;
import java.util.Objects;

public final class OrderValidationSubgraph {
    public record Order(
        String eventId,
        String orderId,
        String customerId,
        long amountMinor,
        String currency,
        Instant eventTime
    ) {}

    public record ValidatedOrder(
        String eventId,
        String orderId,
        String customerId,
        long amountMinor,
        String currency,
        Instant eventTime,
        int schemaVersion
    ) {}

    public record RejectedOrder(
        String eventId,
        String orderId,
        String errorCode,
        String reason,
        Instant rejectedAt
    ) {}

    public enum Delivery {
        AT_MOST_ONCE,
        AT_LEAST_ONCE,
        EXACTLY_ONCE_WITHIN_CHECKPOINT
    }

    public enum Cardinality {
        ZERO_OR_ONE,
        ONE,
        ZERO_OR_MANY,
        ONE_OR_MANY
    }

    public record PortContract<T>(
        String name,
        Class<T> type,
        int schemaVersion,
        boolean required,
        Cardinality cardinality,
        Delivery delivery
    ) {
        public PortContract {
            Objects.requireNonNull(name);
            Objects.requireNonNull(type);
            Objects.requireNonNull(cardinality);
            Objects.requireNonNull(delivery);

            if (name.isBlank() || schemaVersion < 1) {
                throw new IllegalArgumentException("Invalid port contract");
            }
        }
    }

    public record InputPort<T>(PortContract<T> contract) {}
    public record OutputPort<T>(PortContract<T> contract) {}

    public record Ports(
        InputPort<Order> orders,
        OutputPort<ValidatedOrder> validated,
        OutputPort<RejectedOrder> rejected
    ) {}

    public record Config(
        long maximumAmountMinor,
        boolean rejectUnknownCurrency
    ) {
        public Config {
            if (maximumAmountMinor < 0) {
                throw new IllegalArgumentException(
                    "maximumAmountMinor must be non-negative"
                );
            }
        }
    }

    public interface CurrencyPolicy {
        boolean isSupported(String currency);
    }

    public interface Sink<T> {
        void emit(T value) throws Exception;
    }

    public interface ErrorSink<T> {
        void emit(T error) throws Exception;
    }

    public interface Subgraph {
        Ports ports();

        void onOrder(
            Order order,
            Sink<ValidatedOrder> validated,
            ErrorSink<RejectedOrder> rejected
        ) throws Exception;
    }

    public static Subgraph create(
            Config config,
            CurrencyPolicy currencyPolicy,
            Clock clock) {
        Objects.requireNonNull(config);
        Objects.requireNonNull(currencyPolicy);
        Objects.requireNonNull(clock);

        Ports ports = new Ports(
            new InputPort<>(new PortContract<>(
                "orders",
                Order.class,
                1,
                true,
                Cardinality.ONE_OR_MANY,
                Delivery.AT_LEAST_ONCE
            )),
            new OutputPort<>(new PortContract<>(
                "validated",
                ValidatedOrder.class,
                1,
                true,
                Cardinality.ZERO_OR_ONE,
                Delivery.AT_LEAST_ONCE
            )),
            new OutputPort<>(new PortContract<>(
                "rejected",
                RejectedOrder.class,
                1,
                true,
                Cardinality.ZERO_OR_ONE,
                Delivery.AT_LEAST_ONCE
            ))
        );

        return new Subgraph() {
            @Override
            public Ports ports() {
                return ports;
            }

            @Override
            public void onOrder(
                    Order order,
                    Sink<ValidatedOrder> validated,
                    ErrorSink<RejectedOrder> rejected) throws Exception {
                Objects.requireNonNull(order);

                String error = validate(order, config, currencyPolicy);
                if (error != null) {
                    rejected.emit(new RejectedOrder(
                        order.eventId(),
                        order.orderId(),
                        "ORDER_REJECTED",
                        error,
                        clock.instant()
                    ));
                    return;
                }

                validated.emit(new ValidatedOrder(
                    order.eventId(),
                    order.orderId(),
                    order.customerId(),
                    order.amountMinor(),
                    order.currency(),
                    order.eventTime(),
                    1
                ));
            }
        };
    }

    private static String validate(
            Order order,
            Config config,
            CurrencyPolicy currencyPolicy) {
        if (order.eventId() == null || order.eventId().isBlank()) {
            return "eventId is required and must remain stable across retries";
        }
        if (order.orderId() == null || order.orderId().isBlank()) {
            return "orderId is required";
        }
        if (order.customerId() == null || order.customerId().isBlank()) {
            return "customerId is required";
        }
        if (order.amountMinor() <= 0
                || order.amountMinor() > config.maximumAmountMinor()) {
            return "amountMinor is outside the accepted range";
        }
        if (order.currency() == null || order.currency().isBlank()) {
            return "currency is required";
        }
        if (config.rejectUnknownCurrency()
                && !currencyPolicy.isSupported(order.currency())) {
            return "currency is not supported";
        }
        if (order.eventTime() == null) {
            return "eventTime is required";
        }
        return null;
    }

    public static void main(String[] args) throws Exception {
        Config config = new Config(5_000_000, true);
        CurrencyPolicy currencyPolicy =
            currency -> List.of("USD", "EUR", "VND").contains(currency);

        Subgraph subgraph = create(
            config, currencyPolicy, Clock.systemUTC()
        );

        Order order = new Order(
            "event-42",
            "order-42",
            "customer-7",
            250_000,
            "VND",
            Instant.parse("2026-12-06T03:00:00Z")
        );

        subgraph.onOrder(
            order,
            value -> System.out.println("validated=" + value),
            error -> System.out.println("rejected=" + error)
        );
    }
}
~~~

### 16.1. Đọc contract trong ví dụ

`orders` nhận một hoặc nhiều `Order` và khai báo at-least-once. `eventId` được giữ nguyên qua retry/redelivery và được chuyển sang cả hai output để downstream có thể deduplicate theo logical event.

`validated` và `rejected` đều là output zero-or-one cho mỗi input: một order hợp lệ tạo một validated record; một order không hợp lệ tạo một rejected record. Trong thiết kế này, một input không phát đồng thời cả hai output.

Trong `PortContract`, `required=true` nghĩa là graph builder phải nối port khi tạo graph; nó không có nghĩa mỗi lần gọi đều phải có record hoặc output. `ONE_OR_MANY` ở input mô tả stream có thể mang nhiều order trong vòng đời chạy, còn `ZERO_OR_ONE` ở từng output mô tả số record mà lần xử lý một order có thể phát.

`schemaVersion=1` cho biết version contract của port. Implementation có thể thay đổi cách validate bên trong nhưng phải giữ semantics của version này. Nếu `amountMinor` đổi đơn vị hoặc `eventTime` đổi time domain, cần version contract mới hoặc adapter/migration rõ ràng.

### 16.2. Những phần production cần bổ sung

- `Clock` được inject để test deterministic và phân biệt event time với rejection processing time.
- Delivery exactly-once cần state/checkpoint hoặc sink protocol thật; enum chỉ mô tả contract, không tự cung cấp guarantee.
- Port contract cần thêm key, partition, ordering, backpressure và error metadata.
- `onOrder` đồng bộ chỉ minh họa API; runtime thực tế có thể dùng Publisher/Subscriber hoặc async channel.
- Validation error được phát ra error port; lỗi infrastructure cần propagate thành task failure.
- Runtime graph builder cần kiểm tra schema compatibility và nối port trước khi chạy.

## 17. Checklist thiết kế trước khi công bố subgraph

Trước khi công bố một subgraph để graph khác sử dụng, cần trả lời:

1. Subgraph giải quyết trách nhiệm nào và ranh giới nằm ở đâu?
2. Tên input/output ports có phản ánh vai trò dữ liệu không?
3. Schema, required fields, null, units và version đã rõ chưa?
4. Cardinality và fan-out tối đa là gì?
5. Key, partitioning, timestamp và ordering guarantee nào được giữ?
6. Delivery semantics và retry owner là ai?
7. Data error đi qua port nào; execution error làm gì?
8. Buffer có giới hạn và backpressure hoạt động ra sao?
9. Ai sở hữu connection, state, timer và resource?
10. Start/stop/checkpoint/restore được phối hợp thế nào?
11. Caller có thể thay implementation mà không biết internal node IDs không?
12. Contract tests và explain/metrics đã có chưa?

Nếu không thể trả lời một câu hỏi, hãy ghi rõ phần contract còn chưa xác định trước khi cho phép graph phụ thuộc vào nó.

## 18. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Expose internal node ID như API | Caller phụ thuộc cấu trúc implementation | Chỉ công bố port ổn định |
| Port chỉ khai báo Java type | Không biết units, time, ordering và delivery | Bổ sung data/runtime contract |
| Không khai báo cardinality | Downstream không biết có thể nhận zero/many output | Mô tả output count/fan-out |
| Dùng chung mutable state giữa instances | Race và rò rỉ dữ liệu | Ownership và state scope rõ ràng |
| Nuốt mọi exception thành error record | Infrastructure failure bị che giấu | Phân biệt data error và execution error |
| Retry ở nhiều tầng không giới hạn | Retry amplification | Chọn retry owner và deadline |
| Không giới hạn buffer | Memory tăng không kiểm soát | Bounded buffer và backpressure |
| Đổi event time sang processing time ngầm | Window và lateness sai | Khai báo time domain |
| Thay type nhưng giữ contract version | Consumer đọc sai dữ liệu | Version schema/semantics |
| Dùng remote subgraph cho mọi component | Tăng serialization và network cost | Chọn inline hay remote theo isolation/scale |
| Caller đóng resource mà subgraph cũng đóng | Lỗi lifecycle | Xác định ownership duy nhất |
| Chỉ unit test operator nội bộ | Ghép port vẫn có thể sai contract | Contract và integration tests |

## 19. Bài tập tự luyện

**Bài 1 — Chọn ranh giới.**

Một graph có các bước parse, validate, enrich customer, tính risk và ghi database. Nhóm nào nên được đóng gói thành subgraph? Nêu input/output contract.

*Gợi ý:* Có thể đóng gói validate + enrich + risk thành `CustomerRiskAssessment`, nhận `Order` và phát `ApprovedOrder` hoặc `RejectedOrder`. Ghi rõ dependency reference data và error policy.

**Bài 2 — Cardinality.**

Một input order được mở rộng thành nhiều order lines. Output port nên khai báo cardinality nào?

*Gợi ý:* Zero-or-many hoặc one-or-many tùy order rỗng có hợp lệ không.

**Bài 3 — Required fields.**

Subgraph chỉ trả `customerId` và `riskLevel`, nhưng cần `eventTime` để gán window. Có thể loại `eventTime` khỏi input contract không?

*Gợi ý:* Không. Field cần cho semantics nội bộ vẫn phải có trong input contract, dù không xuất hiện ở output.

**Bài 4 — Delivery mismatch.**

Input port at-least-once nhưng downstream sink chỉ nhận update cộng dồn không idempotent. Rủi ro là gì và adapter nào có thể giải quyết?

*Gợi ý:* Duplicate delivery có thể cộng hai lần; thêm stable event ID/inbox hoặc chuyển sink sang upsert theo sequence.

**Bài 5 — Backpressure.**

Subgraph nhận hai input stream, một stream nhanh gấp mười lần stream còn lại. Contract cần nói gì?

*Gợi ý:* Buffer quota theo port, fairness, pause/throttle, join retention và behavior khi buffer đầy.

**Bài 6 — Schema evolution.**

Caller v1 không biết field `riskReason` mới. Khi nào thêm field này là compatible?

*Gợi ý:* Nếu optional, có default/reader bỏ qua field lạ và semantics cũ giữ nguyên. Nếu required hoặc làm thay đổi meaning, cần migration/version mới.

**Bài 7 — Lifecycle.**

Caller inject một shared database client vào hai subgraph instances. Ai được đóng client?

*Gợi ý:* Caller/container sở hữu shared client; subgraph chỉ dùng nó. Nếu subgraph tự tạo client riêng, nó chịu trách nhiệm close.

**Bài 8 — Inline hay remote.**

Một subgraph gồm ba phép map rất nhẹ nhưng trao đổi hàng triệu record mỗi giây. Có nên deploy thành service riêng?

*Gợi ý:* Thường inline hiệu quả hơn vì remote boundary thêm serialization, network và operational cost; chỉ tách khi cần isolation hoặc independent scaling/release.

## Kết luận

Subgraph là đơn vị đóng gói một phần dataflow graph để có thể ghép, kiểm thử, thay thế và tái sử dụng. Ranh giới của nó được xác định bởi input/output ports cùng contract về schema, required fields, cardinality, key, time, ordering, delivery, error, backpressure và lifecycle.

Một port chỉ rõ kiểu dữ liệu là chưa đủ. Caller và subgraph còn phải thống nhất cách hiểu timestamp, thứ tự, retry, ownership và resource. Graph builder nên kiểm tra compatibility trước khi start; adapter phải biểu diễn tường minh khi cần chuyển schema, key, time hoặc delivery semantics. Khi contract ổn định và implementation được đóng gói đúng, nội bộ subgraph có thể thay đổi mà không buộc caller biết cấu trúc operator bên trong.
