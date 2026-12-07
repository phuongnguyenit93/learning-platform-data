# Theo dõi bản ghi bằng mã định danh và thông tin nguồn gốc

## 1. Vì sao cần theo dõi từng bản ghi?

Trong **Dataflow Programming**, một bản ghi có thể đi qua nhiều source, operator, queue, partition và sink. Dữ liệu có thể được biến đổi, chia nhánh, ghép với dữ liệu khác, xử lý bất đồng bộ hoặc phát lại sau lỗi. Khi kết quả sai, chỉ nhìn log của một operator thường không đủ để trả lời:

- Bản ghi này đến từ hệ thống, topic, file hoặc request nào?
- Nó đã đi qua những operator nào?
- Operator nào tạo ra giá trị sai hoặc loại bỏ bản ghi?
- Bản ghi có bị xử lý trùng, trễ hoặc sai thứ tự không?
- Kết quả ở sink được tạo từ những bản ghi đầu vào nào?
- Lần xử lý hiện tại là lần đầu, retry hay replay sau checkpoint?

Để trả lời, mỗi bản ghi cần có **định danh ổn định** và **thông tin nguồn gốc (provenance)**. Các metadata này phải được truyền qua pipeline theo một quy ước nhất quán.

```mermaid
flowchart LR
    S["Source"] --> V["Validate"]
    V --> T["Transform"]
    T --> A["Aggregate"]
    A --> K["Sink"]
    S -. "event ID + source position" .-> V
    V -. "lineage" .-> T
    T -. "parent IDs" .-> A
    A -. "aggregate provenance" .-> K
```

Mục tiêu không phải ghi thật nhiều log. Mục tiêu là giữ đủ bằng chứng để truy ngược một output về input, hiểu đường đi của nó và xác định operator hoặc boundary gây ra vấn đề.

## 2. Phân biệt các loại mã định danh

Không nên dùng một ID duy nhất cho mọi mục đích. Các loại ID khác nhau có vòng đời và phạm vi khác nhau.

| Loại ID | Đại diện cho | Vòng đời điển hình |
| --- | --- | --- |
| Event ID / Record ID | Một sự kiện hoặc bản ghi logic. | Ổn định qua retry/replay của cùng sự kiện. |
| Correlation ID | Một luồng nghiệp vụ hoặc request lớn hơn. | Có thể bao trùm nhiều event và nhiều service. |
| Causation ID | Sự kiện trực tiếp gây ra event hiện tại. | Trỏ tới parent event. |
| Trace ID | Một distributed trace hoặc execution flow được quan sát. | Chia sẻ giữa các span thuộc cùng trace. |
| Span ID | Một operation cụ thể trong trace. | Riêng cho từng span. |
| Business key | Đối tượng nghiệp vụ mà record thuộc về. | Có thể tồn tại lâu dài, ví dụ accountId. |
| Source position | Vị trí record trong nguồn. | Ví dụ topic/partition/offset hoặc file/row. |
| Attempt ID | Một lần thử xử lý. | Thay đổi giữa các retry attempt. |

### 2.1. Event ID

Event ID nhận diện một sự kiện logic. Nếu cùng một event được replay sau checkpoint hoặc gửi lại do retry, event ID nên giữ nguyên. Điều này hỗ trợ deduplication, idempotency và điều tra duplicate.

Không nên tạo event ID mới mỗi lần consumer nhận lại cùng một message. Nếu làm vậy, hệ thống sẽ không nhận ra đó là cùng một sự kiện được phát lại.

### 2.2. Correlation ID

Correlation ID liên kết các bản ghi hoặc thao tác thuộc cùng một nghiệp vụ. Ví dụ một yêu cầu đặt hàng có thể sinh các event OrderCreated, PaymentRequested, PaymentAuthorized và ShipmentCreated. Chúng có event ID riêng nhưng có thể chia sẻ correlation ID của đơn hàng.

Correlation ID không nhất thiết là event ID đầu tiên. Nó là khóa để tìm các hoạt động liên quan trong một business flow.

### 2.3. Causation ID

Causation ID cho biết event hiện tại được tạo trực tiếp bởi event nào. Nếu một event được tạo từ nhiều parent, một trường causation đơn lẻ không đủ; cần lưu danh sách parent event ID hoặc lineage relation.

### 2.4. Trace ID và Span ID

Trace ID thuộc distributed tracing. Span ID nhận diện một operation/span trong trace. Một trace có thể gồm nhiều span qua nhiều service, thread hoặc process.

Trace ID không thay thế event ID. Một trace có thể xử lý nhiều event; một event có thể được xử lý lại trong attempt khác hoặc liên kết tới trace mới tùy chính sách quan sát.

### 2.5. Business key không phải ID duy nhất của event

Nhiều event có thể cùng customerId hoặc accountId. Business key hữu ích cho partitioning, keyed state và lọc log, nhưng không thể dùng thay event ID nếu cần phân biệt từng sự kiện.

## 3. Chọn định danh ổn định và đúng phạm vi

Định danh tốt cần trả lời rõ nó nhận diện cái gì và tồn tại trong bao lâu.

| Nguồn | Định danh thường dùng |
| --- | --- |
| Kafka | Topic + partition + offset, kết hợp event ID nghiệp vụ nếu có. |
| File | URI/object key + version/etag + row number hoặc record offset. |
| Database CDC | Database/table + primary key + log sequence/transaction position. |
| HTTP/API | Request ID hoặc idempotency key do boundary tạo. |
| Message queue | Message ID của broker và event ID trong payload. |
| Internal operator | Parent event ID + operator identity + child index hoặc output key. |

### 3.1. ID từ source

Ưu tiên ID do producer hoặc source cấp nếu nó ổn định qua redelivery. Nếu source không có event ID, adapter có thể tạo một ID từ source position ổn định.

Ví dụ với message broker, topic/partition/offset có thể nhận diện một vị trí message trong log. Nếu message được copy sang topic khác, source position mới sẽ khác; event ID nghiệp vụ trong payload giúp liên kết cùng sự kiện qua nhiều transport.

### 3.2. ID dẫn xuất

Khi một input tạo ra output mới, cần xác định output có phải cùng một sự kiện logic hay một sự kiện mới:

- Projection hoặc đổi representation có thể giữ event ID nếu vẫn là cùng record logic.
- Một operator tạo event nghiệp vụ mới nên cấp ID mới và lưu parent event ID.
- Split một event thành nhiều child cần ID riêng cho từng child.
- Aggregate tạo kết quả từ nhiều input cần lưu lineage tới tất cả parent hoặc một lineage summary phù hợp.

Không tạo ID ngẫu nhiên mới cho mỗi lần retry nếu cần deduplicate output. Có thể tạo ID dẫn xuất ổn định từ parent ID, operator identity và child identity khi semantics cho phép.

### 3.3. ID dẫn xuất phải tính đến version của operator

Nếu logic operator thay đổi, cùng input có thể tạo output khác. Khi ID output được tạo deterministic từ input, cân nhắc đưa operator/version hoặc transformation version vào namespace để tránh hai semantics khác nhau dùng chung ID.

## 4. Record envelope: mang metadata cùng payload

Một cách phổ biến là bọc payload trong một envelope. Envelope chứa định danh, thời gian, source position và provenance.

```java
import java.time.Instant;
import java.util.List;

record SourcePosition(
        String system,
        String stream,
        Integer partition,
        String offset,
        Instant ingestedAt
) {}

record TransformationStep(
        String operatorId,
        String operatorVersion,
        Instant processedAt
) {}

record Provenance(
        List<SourcePosition> sources,
        List<String> parentEventIds,
        List<TransformationStep> transformations
) {}

record RecordEnvelope<T>(
        String eventId,
        String correlationId,
        String causationId,
        String traceId,
        String spanId,
        Instant eventTime,
        int schemaVersion,
        Provenance provenance,
        T payload
) {}
```

Envelope giúp operator nhận cả dữ liệu lẫn ngữ cảnh cần thiết để theo dõi. Tuy nhiên, metadata phải có schema và quy tắc cập nhật rõ ràng; không nên thêm field tùy tiện ở từng operator.

### 4.1. Event time và ingestion time

Event time là thời điểm sự kiện xảy ra theo nguồn nghiệp vụ. Ingestion time là thời điểm hệ thống tiếp nhận record. Hai thời điểm có thể cách nhau đáng kể khi mạng chậm, source retry hoặc dữ liệu được backfill.

Không dùng ingestion time thay event time nếu logic window hoặc SLA dựa trên thời điểm nghiệp vụ.

### 4.2. Source position

Source position giúp tìm lại record gốc. Tùy nguồn, nó có thể là:

- Topic, partition, offset.
- File path, object version, row number.
- Database log sequence, transaction ID, table và primary key.
- API endpoint, request ID và ingestion batch.

Chỉ lưu các trường thực sự có ý nghĩa cho source. Không giả định mọi source đều có partition/offset.

### 4.3. Schema version

Schema version giúp xác định payload được diễn giải theo cấu trúc nào. Khi debug lỗi parse hoặc migration, schema version có thể quan trọng không kém event ID.

## 5. Propagate metadata qua operator

Mỗi operator cần quy định metadata nào được giữ, cập nhật, tạo mới hoặc tổng hợp.

| Operator | Quy tắc metadata gợi ý |
| --- | --- |
| Map cùng record logic | Giữ event ID; thêm transformation step. |
| Filter | Giữ metadata của record bị loại trong audit/metric nếu cần. |
| FlatMap/split | Tạo ID riêng cho từng child; lưu parent event ID. |
| Batch | Tạo batch ID; giữ danh sách hoặc summary các parent. |
| Join | Lưu parent ID từ mọi input tham gia output. |
| Aggregate | Lưu window/key và lineage summary hoặc input range. |
| Sink | Ghi event ID, correlation ID và source/commit metadata cần tra cứu. |

### 5.1. Map

Nếu map chỉ đổi representation của cùng một event, có thể giữ event ID và correlation ID. Thêm operator ID/version vào provenance để biết record đã qua transformation nào.

Nếu map tạo ra event mới về mặt nghiệp vụ, hãy cấp event ID mới và đặt causation ID trỏ về parent.

### 5.2. Filter

Record bị filter loại thường không xuất hiện ở downstream. Nếu cần điều tra vì sao record biến mất, operator có thể phát audit event, tăng counter theo reason code hoặc route record sang side output.

Không log toàn bộ payload bị loại nếu payload chứa dữ liệu nhạy cảm. Thường chỉ cần event ID, operator ID, reason code và source position.

### 5.3. FlatMap và split

Một input có thể tạo nhiều output. Mỗi child cần nhận diện riêng. ID child có thể được tạo deterministic từ parent event ID, operator ID/version và child index hoặc child business key.

Nếu thứ tự child không ổn định, không dùng index dựa trên iteration order tình cờ. Hãy dùng key ổn định hoặc quy tắc canonicalization.

### 5.4. Join

Output của join có nhiều parent. Lưu tất cả parent event ID nếu số lượng hữu hạn và phù hợp. Với join cardinality lớn, có thể lưu lineage reference, key/window và summary thay vì nhúng toàn bộ ID vào mỗi output.

### 5.5. Aggregate

Một aggregate có thể đại diện hàng triệu input. Lưu toàn bộ event ID trong output thường không thực tế. Thay vào đó, giữ key, window, source partition/offset range, count, lineage handle hoặc tham chiếu tới lineage store.

## 6. Data provenance và data lineage

Hai khái niệm gần nhau nhưng có phạm vi khác:

- **Provenance:** bằng chứng về nguồn gốc của một record cụ thể hoặc một kết quả cụ thể.
- **Lineage:** quan hệ phụ thuộc/biến đổi giữa dữ liệu, dataset, operator và output trong graph.

Ví dụ:

```mermaid
flowchart LR
    A["Event A<br/>source offset 10"] --> M["Normalize"]
    B["Event B<br/>source offset 11"] --> M
    M --> J["Join by orderId"]
    C["Payment C<br/>source offset 55"] --> J
    J --> O["OrderPayment result"]
    O --> S["Sink row"]
```

Khi điều tra một sink row, provenance trả lời row được tạo từ input nào; lineage cho thấy các input đã qua operator nào và graph version nào.

### 6.1. Record-level lineage

Record-level lineage liên kết một output với parent record cụ thể. Nó hữu ích cho điều tra chính xác, nhưng có thể tạo metadata lớn ở aggregate hoặc join nhiều-nhiều.

### 6.2. Dataset/operator-level lineage

Dataset-level lineage mô tả quan hệ giữa source, transformation và sink ở mức graph. Nó giúp trả lời dữ liệu nào phụ thuộc vào bảng/topic nào, nhưng không luôn chỉ ra một record cụ thể.

### 6.3. Hybrid lineage

Một thiết kế thực tế có thể lưu graph-level lineage đầy đủ và record-level lineage có chọn lọc. Với output aggregate, lưu key/window/offset range và lineage reference để truy xuất chi tiết khi cần.

## 7. Correlation ID, causation ID và distributed trace

Các ID này trả lời những câu hỏi khác nhau:

```mermaid
flowchart TB
    C["Correlation ID: order-42"] --> A["Event A: OrderCreated"]
    A -->|"causes"| B["Event B: PaymentRequested"]
    A -->|"causes"| D["Event C: InventoryReserved"]
    B --> E["Event D: PaymentAuthorized"]
    T["Trace ID: request execution"] -. "observes spans" .-> A
    T -. "observes spans" .-> B
    T -. "observes spans" .-> D
    T -. "observes spans" .-> E
```

- Correlation ID liên kết các event trong cùng business flow.
- Causation ID chỉ quan hệ trực tiếp giữa event cha và event con.
- Trace ID liên kết các span của một execution trace.
- Event ID nhận diện từng event riêng.

Không nên đặt trace ID làm event ID hoặc dùng correlation ID làm partition key nếu hai khái niệm có semantics khác nhau.

### 7.1. W3C Trace Context

W3C Trace Context định nghĩa cách truyền trace context qua boundary, phổ biến nhất là header traceparent. Header chứa version, trace ID, parent span ID và trace flags. tracestate có thể mang thông tin vendor-specific theo chuẩn.

Khi một service nhận request, instrumentation có thể tiếp tục trace hiện tại hoặc tạo trace mới nếu không có context hợp lệ. Khi gửi request downstream, nó inject context vào carrier tương ứng.

### 7.2. Trace không thay thế lineage

Distributed trace tập trung vào execution: operation nào gọi operation nào, latency bao lâu, lỗi ở span nào. Data lineage tập trung vào dữ liệu: record/dataset nào tạo ra output nào.

Một trace có thể kết thúc khi request hoàn tất, trong khi event được lưu và xử lý nhiều giờ sau đó. Vì vậy, lưu event ID/correlation ID/provenance trong dữ liệu hoặc metadata bền vững là cần thiết.

### 7.3. Fan-in và span links

Khi một operation nhận nhiều parent từ các trace khác nhau, không nên tùy tiện chọn một trace làm parent duy nhất rồi bỏ mất các quan hệ còn lại. OpenTelemetry hỗ trợ span links để liên kết một span với nhiều span context liên quan, phù hợp với một số mô hình batch/fan-in.

## 8. Propagation qua async boundary và thread

Trong pipeline bất đồng bộ, callback có thể chạy trên thread khác. ThreadLocal hoặc logging MDC không tự động được truyền qua mọi executor.

Các lựa chọn:

1. Đưa metadata vào RecordEnvelope hoặc ProcessingContext và truyền tường minh.
2. Dùng executor wrapper để capture/restore context.
3. Dùng instrumentation hỗ trợ context propagation.
4. Khôi phục MDC trước callback và xóa/restore sau callback.

### 8.1. Không dựa vào ThreadLocal làm nguồn chân lý

ThreadLocal phù hợp cho context tạm thời trong một execution thread. Nó không nên là nơi duy nhất lưu event ID hoặc correlation ID của record. Khi task chuyển thread, context có thể mất hoặc bị rò rỉ từ request trước.

### 8.2. Context trong CompletableFuture

Khi dùng thenApplyAsync/thenComposeAsync với executor, hãy đảm bảo context được capture tại nơi đăng ký callback và restore khi callback chạy. Một cách đơn giản hơn cho business correctness là truyền envelope/context như tham số.

### 8.3. Context trong Reactive Streams

Không giả định onNext chạy trên thread đã gọi subscribe hoặc request. Metadata cần theo record hoặc được truyền bằng cơ chế context propagation của thư viện/runtime. Không giữ context chỉ trong mutable field của Subscriber nếu nhiều subscription có thể chia sẻ instance.

## 9. Structured logging để tìm record

Log dạng structured fields giúp truy vấn theo ID và operator dễ hơn log text tự do.

Ví dụ một log event có thể có:

```json
{
  "timestamp": "2026-12-06T10:15:30Z",
  "level": "WARN",
  "service": "order-enricher",
  "operator_id": "enrich-customer",
  "operator_version": "3",
  "event_id": "evt-7f31",
  "correlation_id": "order-42",
  "causation_id": "evt-parent-12",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "source": "orders-topic",
  "partition": 4,
  "offset": "98125",
  "reason": "CUSTOMER_LOOKUP_TIMEOUT"
}
```

Đây là cấu trúc minh họa. Tên field cần nhất quán giữa service và pipeline.

### 9.1. Log tại boundary có giá trị cao

Ưu tiên log:

- Khi record vào source hoặc được nhận từ external boundary.
- Khi validation reject record.
- Khi record được retry hoặc gửi DLQ.
- Khi operator thay đổi cardinality hoặc tạo output mới.
- Khi sink commit hoặc từ chối output.
- Khi checkpoint/recovery ảnh hưởng tiến độ record.

Không nhất thiết log mọi record ở mọi operator. Với throughput cao, log từng item có thể tạo chi phí I/O và làm hệ thống chậm hơn.

### 9.2. Log lỗi có ID và reason code

Khi xử lý lỗi, log event ID, source position, operator ID/version, attempt ID, error class và reason code. Nếu có trace context, thêm trace ID/span ID để đi từ log sang trace.

### 9.3. Tránh log payload nhạy cảm

Không ghi access token, password, payment data, personal data hoặc payload thô nếu không có lý do và kiểm soát phù hợp. Có thể log hash/key đã được bảo vệ, schema version, payload size và reason code.

## 10. Metrics và cardinality

ID duy nhất hữu ích trong log/trace nhưng thường không phù hợp làm metric label.

Ví dụ không nên tạo metric label event_id hoặc user_id có hàng triệu giá trị. Điều này làm cardinality tăng rất cao, gây tốn memory và chi phí cho hệ thống metrics.

| Dùng ở đâu | Field phù hợp |
| --- | --- |
| Logs | event_id, correlation_id, source position, operator_id. |
| Traces | trace_id, span_id, service, operation, selected event attributes. |
| Metrics | operator, pipeline, status, reason class, bounded partition group. |
| Lineage store | parent event IDs, graph version, source references. |

Metrics nên tổng hợp số lượng và latency theo chiều có cardinality giới hạn: operator, pipeline, result status, error class hoặc connector.

## 11. Theo dõi record qua các kiểu operator

Một policy rõ ràng giúp debug không bị đứt lineage.

### 11.1. Map

Nếu output vẫn là cùng event logic:

- Giữ event ID.
- Giữ correlation ID.
- Giữ source position.
- Thêm transformation step.

Nếu output là event nghiệp vụ mới:

- Tạo event ID mới.
- Đặt causation ID là parent event ID.
- Giữ correlation ID nếu vẫn cùng business flow.
- Ghi operator ID/version.

### 11.2. Filter

Khi filter loại record, không có downstream record để truy vết. Hãy ghi một decision event hoặc metric có reason code nếu việc giải thích record bị loại là yêu cầu vận hành.

### 11.3. Split/flatMap

Mỗi child cần event ID riêng và parent reference. Nếu có child key ổn định, dùng key đó để tạo ID dẫn xuất deterministic.

### 11.4. Join

Output cần giữ parent references của tất cả input. Nếu join nhiều-nhiều, lineage có thể lớn; dùng lineage store hoặc compact representation.

### 11.5. Aggregate/window

Output aggregate nên mang group key, window start/end, count, operator version và lineage reference. Với nguồn có offset, có thể lưu partition/offset ranges nếu semantics cho phép.

## 12. Retry, replay và duplicate

Retry/replay là lúc ID và provenance đặc biệt quan trọng.

Một event có thể được xử lý nhiều lần vì:

- Consumer chưa commit offset trước khi crash.
- Task được khôi phục từ checkpoint.
- Network timeout khiến producer không biết request đã được xử lý chưa.
- Retry policy gửi lại cùng message.
- Operator tạo side effect rồi fail trước khi ghi nhận completion.

### 12.1. Giữ event ID qua retry

Cùng một event logic nên giữ event ID ổn định qua retry. Attempt ID thay đổi để phân biệt từng lần thử.

### 12.2. Idempotency key

Sink hoặc external service có thể dùng event ID/idempotency key để nhận biết request lặp. Điều này hữu ích cho write API, payment, notification hoặc command có side effect.

### 12.3. Causation và retry

Retry cùng một event không nhất thiết tạo event con mới. Nếu một attempt phát sinh event nghiệp vụ mới, cần lưu causation và attempt metadata để điều tra.

### 12.4. Replay sau thay đổi code

Khi replay dữ liệu bằng operator version mới, lineage cần ghi graph version/operator version để phân biệt output được tạo từ logic cũ hay mới.

## 13. Batch, join và lineage lớn

Không phải lúc nào cũng nhúng toàn bộ parent IDs vào output.

| Trường hợp | Cách lưu lineage |
| --- | --- |
| Map một-một | Parent ID trực tiếp hoặc giữ event ID. |
| Split một-nhiều | Parent ID + child identity. |
| Join hai-nhiều | Danh sách parent IDs hoặc lineage reference. |
| Aggregate hàng triệu input | Key/window/count + offset ranges hoặc lineage store. |
| Batch ingestion | Batch ID + record range/index. |

### 13.1. Lineage reference

Một output có thể chứa lineage reference trỏ tới bản ghi lineage trong store chuyên dụng. Store đó giữ parent edges và graph version. Cách này giảm kích thước payload nhưng thêm một dependency cần bảo vệ, backup và retention.

### 13.2. Lineage sampling

Với dữ liệu có volume lớn, có thể chọn sampling cho debug chi tiết nếu nghiệp vụ cho phép. Tuy nhiên, audit hoặc compliance có thể yêu cầu lineage đầy đủ. Sampling policy phải theo yêu cầu domain, không tùy tiện bỏ record.

## 14. Debugging workflow: từ output truy ngược về source

Khi phát hiện một output sai:

1. Lấy event ID hoặc sink row ID.
2. Tìm log/lineage entry của output.
3. Xác định operator ID/version và graph version.
4. Lấy parent event IDs hoặc lineage reference.
5. Truy ngược source position và payload đã được phép xem.
6. Kiểm tra transformation, validation decision và retry history.
7. So sánh event time, ingestion time và processing time.
8. Kiểm tra partition/key, offset và thứ tự event.
9. Xem trace để xác định latency/error giữa các service.
10. Xác định lỗi ở source, operator, transport hay sink.

```mermaid
flowchart TB
    O["Sai output tại sink"] --> I["Tìm output/event ID"]
    I --> L["Đọc lineage và operator version"]
    L --> P["Lấy parent event IDs"]
    P --> S["Truy source position"]
    S --> H["Kiểm tra log/trace/retry"]
    H --> R["Khoanh vùng operator hoặc boundary"]
```

### 14.1. Phân biệt latency với sai dữ liệu

Trace giúp xác định operation nào chậm. Provenance/lineage giúp xác định output đến từ input nào. Một trace chậm không tự giải thích vì sao giá trị sai; một lineage đúng không tự giải thích vì sao request timeout.

### 14.2. Debug record bị mất

Nếu không tìm thấy event ở sink:

- Xác minh source đã đọc record chưa.
- Kiểm tra filter/reject branch.
- Kiểm tra operator error/DLQ.
- Kiểm tra demand/backpressure và buffer.
- Kiểm tra cancellation/restart.
- Kiểm tra sink commit và transaction.

Event ID cùng source position giúp xác định boundary cuối cùng đã nhìn thấy record.

## 15. Ví dụ Java 17: giữ provenance qua transformation

Ví dụ dưới đây minh họa envelope bất biến, source position và transformation metadata. Một phép map giữ event identity khi chỉ thay representation; phép derive tạo event mới với parent reference và ID deterministic.

Lưu thành RecordProvenanceDemo.java:

```java
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.List;
import java.util.UUID;

public final class RecordProvenanceDemo {
    record SourcePosition(
            String system,
            String stream,
            int partition,
            long offset,
            Instant ingestedAt) {}

    record TransformationStep(
            String operatorId,
            String operatorVersion,
            Instant processedAt) {}

    record Provenance(
            List<SourcePosition> sources,
            List<String> parentEventIds,
            List<TransformationStep> steps) {
        Provenance {
            sources = List.copyOf(sources);
            parentEventIds = List.copyOf(parentEventIds);
            steps = List.copyOf(steps);
        }

        Provenance append(String operatorId, String version) {
            var updated = new java.util.ArrayList<>(steps);
            updated.add(new TransformationStep(
                    operatorId, version, Instant.now()));
            return new Provenance(sources, parentEventIds, updated);
        }
    }

    record Envelope<T>(
            String eventId,
            String correlationId,
            String causationId,
            String traceId,
            Instant eventTime,
            int schemaVersion,
            Provenance provenance,
            T payload) {}

    record RawOrder(String orderId, long amountCents) {}
    record NormalizedOrder(String orderId, long amountCents) {}
    record AuditEvent(String orderId, long amountCents, String status) {}

    static Envelope<NormalizedOrder> normalize(
            Envelope<RawOrder> input) {
        var output = new NormalizedOrder(
                input.payload().orderId(),
                input.payload().amountCents());

        // Same logical event: preserve event and correlation identity.
        return new Envelope<>(
                input.eventId(),
                input.correlationId(),
                input.causationId(),
                input.traceId(),
                input.eventTime(),
                2,
                input.provenance().append("normalize-order", "2"),
                output);
    }

    static Envelope<AuditEvent> deriveAuditEvent(
            Envelope<NormalizedOrder> parent,
            String operatorId,
            int childIndex) {
        String material = parent.eventId()
                + ":" + operatorId
                + ":" + childIndex;
        String childId = UUID.nameUUIDFromBytes(
                material.getBytes(StandardCharsets.UTF_8)).toString();

        var provenance = new Provenance(
                parent.provenance().sources(),
                List.of(parent.eventId()),
                parent.provenance().steps())
                .append(operatorId, "1");

        return new Envelope<>(
                childId,
                parent.correlationId(),
                parent.eventId(),
                parent.traceId(),
                parent.eventTime(),
                1,
                provenance,
                new AuditEvent(
                        parent.payload().orderId(),
                        parent.payload().amountCents(),
                        "NORMALIZED"));
    }

    public static void main(String[] args) {
        var source = new SourcePosition(
                "kafka",
                "orders",
                2,
                98125L,
                Instant.now());
        var provenance = new Provenance(
                List.of(source),
                List.of(),
                List.of());
        var input = new Envelope<>(
                "evt-100",
                "order-42",
                null,
                "4bf92f3577b34da6a3ce929d0e0e4736",
                Instant.parse("2026-12-06T10:15:00Z"),
                1,
                provenance,
                new RawOrder("order-42", 12_500));

        var normalized = normalize(input);
        var audit = deriveAuditEvent(
                normalized, "audit-normalized-order", 0);

        System.out.println("source event = " + input.eventId());
        System.out.println("normalized event = " + normalized.eventId());
        System.out.println("audit event = " + audit.eventId());
        System.out.println("audit parent = "
                + audit.provenance().parentEventIds());
        System.out.println("source position = "
                + audit.provenance().sources());
    }
}
```

### 15.1. Ý nghĩa của ví dụ

- normalize chỉ đổi representation của cùng event nên giữ event ID.
- deriveAuditEvent tạo event mới nên có ID riêng.
- Causation ID trỏ tới event cha trực tiếp.
- Provenance giữ source position và transformation steps.
- Correlation ID tiếp tục liên kết event mới với business flow.

UUID.nameUUIDFromBytes trong ví dụ tạo ID deterministic từ chuỗi đầu vào theo cơ chế name-based UUID. Đây là minh họa; production cần namespace, canonical encoding, operator version và collision policy phù hợp. Không đưa dữ liệu nhạy cảm trực tiếp vào material tạo ID.

### 15.2. Lưu ý về trace context

Ví dụ giữ traceId để minh họa việc liên kết execution context. Ứng dụng có OpenTelemetry nên dùng API/context propagation chính thức để tạo span và inject/extract W3C Trace Context; không tự tạo span ID hoặc sửa traceparent bằng tay.

## 16. Ví dụ structured logging và truy vấn

Một log event nên dùng field có tên ổn định:

```json
{
  "level": "INFO",
  "message": "record_processed",
  "event_id": "evt-100",
  "correlation_id": "order-42",
  "operator_id": "normalize-order",
  "operator_version": "2",
  "source_system": "kafka",
  "source_stream": "orders",
  "source_partition": 2,
  "source_offset": 98125,
  "attempt": 1,
  "result": "SUCCESS"
}
```

Truy vấn điều tra có thể lọc:

- event_id để tìm một record.
- correlation_id để tìm business flow.
- source_stream + partition + offset để tìm source position.
- operator_id + result để xem lỗi theo operator.
- trace_id để mở distributed trace.

Nếu log backend hỗ trợ structured query, dùng field thay vì parse chuỗi message.

## 17. Bảo mật và quyền riêng tư của metadata

Metadata có thể nhạy cảm dù không chứa payload:

- Correlation ID có thể để lộ mã đơn hàng hoặc quan hệ khách hàng.
- Source URI có thể chứa tên bucket/path nội bộ.
- Partition/offset có thể tiết lộ cấu trúc hệ thống.
- Trace attributes có thể vô tình chứa email, token hoặc query parameter.

Áp dụng:

1. Chỉ thu thập field cần cho vận hành.
2. Không ghi secret/token hoặc payload nhạy cảm.
3. Mask/hash định danh nghiệp vụ nếu cần.
4. Giới hạn quyền truy cập log, trace và lineage store.
5. Đặt retention phù hợp với yêu cầu domain.
6. Kiểm soát export và chia sẻ trace/log.
7. Tránh dùng ID có thể đoán được nếu nó trở thành public reference.

Không dùng hash đơn giản để ẩn dữ liệu có miền giá trị nhỏ mà không có secret/salt phù hợp; kẻ tấn công có thể dò ngược bằng dictionary.

## 18. Hiệu năng và chi phí metadata

Mỗi metadata field đều có chi phí serialization, memory, network và storage. Một pipeline có hàng triệu record/giây không nên mang một danh sách lineage không giới hạn trong từng record.

Các cách kiểm soát:

- Dùng ID compact và encoding hiệu quả.
- Tránh sao chép metadata lớn qua mọi transformation.
- Dùng immutable envelope hoặc cấu trúc chia sẻ an toàn.
- Lưu lineage chi tiết ở store riêng khi cần.
- Dùng summary cho aggregate.
- Chọn sampling cho tracing theo policy.
- Giữ metric labels có cardinality giới hạn.
- Đo overhead của logging và serialization.

### 18.1. Tracing không cần một span cho mọi record trong mọi pipeline

Với throughput cao, tạo span riêng cho từng record có thể rất tốn kém. Có thể dùng span theo batch/operator, thêm event ID vào log hoặc span event có chọn lọc, và dùng sampling. Nếu cần audit đầy đủ, lưu provenance bền vững riêng thay vì dựa hoàn toàn vào trace backend có sampling/retention.

### 18.2. Không làm mất khả năng điều tra khi tối ưu

Nếu giảm metadata, phải xác định câu hỏi điều tra nào vẫn trả lời được. Ví dụ aggregate có thể bỏ danh sách parent đầy đủ nhưng phải giữ lineage reference và key/window/source range.

## 19. Kiểm thử propagation và provenance

Kiểm thử metadata như một phần của data contract:

| Test | Điều cần xác minh |
| --- | --- |
| Source ingestion | Event ID ổn định và source position chính xác. |
| Map representation | Event ID/correlation ID được giữ đúng. |
| Derived event | Có ID mới và parent/causation reference đúng. |
| Split | Mỗi child có ID riêng, deterministic theo policy. |
| Join | Output có lineage của mọi parent cần thiết. |
| Aggregate | Có key/window/count và lineage reference. |
| Async boundary | Context không mất hoặc rò rỉ giữa request. |
| Retry/replay | Event ID giữ nguyên, attempt ID phân biệt. |
| Sink | Output ID và commit metadata có thể tra cứu. |
| Privacy | Không log secret hoặc field bị cấm. |

### 19.1. Test không phụ thuộc timing

Không dùng sleep để hy vọng context đã được truyền. Dùng future/latch hoặc test executor để đợi callback và kiểm tra metadata sau synchronization boundary.

### 19.2. Test deterministic ID

Với ID dẫn xuất, cùng parent/operator/version/child key phải tạo cùng ID trong điều kiện input giống nhau. Input khác phải tạo ID khác theo collision policy đã chọn.

### 19.3. Test lineage completeness

Với join, kiểm tra mọi parent cần thiết đều xuất hiện. Với aggregate, kiểm tra lineage reference có thể truy xuất và graph/operator version không bị thiếu.

## 20. Debugging workflow theo loại vấn đề

### 20.1. Output sai giá trị

1. Tìm output event ID.
2. Đọc operator/graph version.
3. Truy parent IDs.
4. Kiểm tra source position và schema version.
5. Tái chạy transformation với input đã lưu nếu được phép.
6. So sánh output từng bước.

### 20.2. Record bị mất

1. Tìm event ID tại source.
2. Xác minh source offset/position đã được đọc.
3. Tìm filter/reject reason.
4. Kiểm tra error branch/DLQ.
5. Kiểm tra cancellation, restart và checkpoint.
6. Xác minh sink commit.

### 20.3. Duplicate output

1. Nhóm output theo event ID/idempotency key.
2. So sánh source position và attempt history.
3. Kiểm tra retry/replay.
4. Kiểm tra sink transaction/commit.
5. Xác minh deduplication scope và retention.

### 20.4. Latency cao

1. Tìm trace ID/correlation ID.
2. Xem span chậm nhất.
3. Dùng event ID để nối trace với record.
4. Kiểm tra queue/partition lag và backpressure.
5. So sánh event time, ingestion time và processing time.

## 21. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng business key làm event ID | Không phân biệt được nhiều event cùng đối tượng. | Dùng event ID riêng. |
| Tạo event ID mới mỗi lần retry | Deduplication không nhận ra replay. | Giữ ID ổn định; dùng attempt ID riêng. |
| Dùng trace ID thay event ID | Một trace có thể chứa nhiều record. | Phân biệt execution identity và data identity. |
| Không giữ source position | Không thể truy về record gốc. | Lưu source-specific position. |
| Map làm mất metadata | Đứt lineage giữa các operator. | Chuẩn hóa envelope/propagation contract. |
| Split dùng ID giống parent cho mọi child | Không phân biệt output con. | Tạo child ID và parent reference. |
| Join chỉ lưu một parent | Mất nguồn gốc của các input khác. | Lưu multi-parent lineage. |
| Aggregate lưu toàn bộ parent IDs trong payload | Metadata phình to. | Lineage store/reference hoặc summary. |
| Dùng ThreadLocal làm nguồn context duy nhất | Mất hoặc rò rỉ context qua async boundary. | Truyền context tường minh/instrumentation. |
| Log toàn bộ payload | Rò rỉ dữ liệu và tăng chi phí. | Log IDs, reason code và metadata tối thiểu. |
| Dùng event ID làm metric label | Cardinality metrics tăng rất cao. | Dùng ID trong log/trace, metric theo chiều bounded. |
| Coi trace là lineage | Không truy được dữ liệu sau khi trace hết retention. | Lưu provenance bền vững riêng. |

## 22. Quy trình thiết kế record observability

### Bước 1 — Xác định câu hỏi vận hành

Làm rõ cần tìm một event, một business flow, một operation chậm hay nguồn gốc một output.

### Bước 2 — Chọn ID theo vai trò

Định nghĩa event ID, correlation ID, causation ID, trace ID, span ID, business key và attempt ID.

### Bước 3 — Định nghĩa source position

Ghi system/stream/partition/offset hoặc file/database/API reference phù hợp với source.

### Bước 4 — Chuẩn hóa envelope

Chọn field, kiểu dữ liệu, schema version và quy tắc nullability. Giữ metadata bất biến hoặc cập nhật bằng hàm rõ ràng.

### Bước 5 — Định nghĩa propagation cho từng operator

Ghi rõ map, filter, split, join, aggregate và sink giữ/tạo/tổng hợp metadata ra sao.

### Bước 6 — Tích hợp tracing và logging

Truyền W3C trace context qua service boundary; log structured fields có event/correlation/source/operator IDs.

### Bước 7 — Quản lý privacy và retention

Mask field nhạy cảm, giới hạn quyền truy cập và đặt retention cho logs/traces/lineage.

### Bước 8 — Kiểm soát chi phí

Đo metadata size, log volume, trace sampling và metric cardinality.

### Bước 9 — Kiểm thử propagation

Test retry, replay, split, join, aggregate, async context và sink commit.

### Bước 10 — Chuẩn hóa quy trình điều tra

Tạo hướng dẫn tra từ sink output về parent, source position, operator version và trace.

## 23. Bài tập tự đánh giá

**Bài A — Event ID.** Vì sao event ID nên giữ nguyên khi cùng message được replay sau lỗi?

**Gợi ý:** Để nhận diện cùng một sự kiện logic, hỗ trợ deduplication và idempotency.

**Bài B — Correlation ID.** Một đơn hàng có bốn event riêng. Chúng nên có event ID và correlation ID như thế nào?

**Gợi ý:** Mỗi event có event ID riêng; các event thuộc cùng business flow có thể chia sẻ correlation ID.

**Bài C — Trace ID.** Vì sao không dùng trace ID làm event ID?

**Gợi ý:** Một trace có thể chứa nhiều event/operation; trace identity mô tả execution, không nhận diện một record logic.

**Bài D — Causation.** Một output join được tạo từ hai event. Một causation ID có đủ không?

**Gợi ý:** Không. Cần parent event IDs hoặc lineage relation chứa cả hai input.

**Bài E — Split.** Một event tạo ba child. Vì sao không gán cùng event ID cho cả ba?

**Gợi ý:** Vì mỗi child là một output riêng cần phân biệt; lưu parent ID chung và child ID riêng.

**Bài F — Aggregate.** Vì sao không nhúng hàng triệu parent IDs vào output aggregate?

**Gợi ý:** Metadata quá lớn. Dùng lineage reference, offset range, key/window/count hoặc summary.

**Bài G — Async context.** Vì sao ThreadLocal có thể làm mất correlation ID khi dùng executor?

**Gợi ý:** Callback có thể chạy trên thread khác; ThreadLocal không tự truyền context qua mọi async boundary.

**Bài H — Observability.** Vì sao event ID phù hợp làm log field nhưng thường không phù hợp làm metric label?

**Gợi ý:** Event ID có cardinality rất cao, làm hệ thống metrics tốn tài nguyên. Metrics nên dùng dimension có miền giá trị giới hạn.

## 24. Ghi nhớ

**Theo dõi bản ghi hiệu quả cần tách event identity, business correlation, causation, distributed trace và source position.** Event ID nhận diện record logic; correlation ID liên kết business flow; causation ID mô tả quan hệ cha-con; trace/span ID theo dõi execution; source position giúp truy về nguồn.

Hãy mang metadata qua pipeline bằng envelope có schema và quy tắc propagation rõ ràng. Map, split, join và aggregate cần xử lý lineage khác nhau. Structured logs và traces hỗ trợ điều tra, còn provenance/lineage bền vững giúp truy nguồn dữ liệu sau khi trace hết hạn. Kiểm soát privacy, cardinality và chi phí metadata để observability hữu ích mà không làm pipeline quá tải.
