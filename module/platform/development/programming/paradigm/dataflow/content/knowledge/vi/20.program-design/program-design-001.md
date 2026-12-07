# Chuyển yêu cầu thành nguồn, phép biến đổi và đầu ra

## Mục tiêu bài học

Trong **Dataflow Programming**, thiết kế chương trình bắt đầu từ luồng dữ liệu và các phép biến đổi cần thực hiện trên luồng đó. Một yêu cầu nghiệp vụ thường được diễn đạt bằng ngôn ngữ như “nhận đơn hàng”, “kiểm tra hợp lệ”, “bổ sung thông tin khách hàng”, “tính doanh thu” và “lưu kết quả”. Nhiệm vụ thiết kế là chuyển các ý này thành một graph có source, operator, edge và sink với contract rõ ràng.

Một graph tốt cho biết:

- Dữ liệu bắt đầu từ đâu và ai chịu trách nhiệm phát dữ liệu.
- Mỗi operator nhận loại dữ liệu nào, áp dụng quy tắc gì và tạo dữ liệu nào.
- Những nhánh nào chạy độc lập, nhánh nào cần join hoặc tổng hợp.
- Kết quả được ghi ở đâu, khi nào được xem là hoàn tất và xử lý lỗi ra sao.
- Những ràng buộc về thời gian, thứ tự, state, khả năng phục hồi và tài nguyên.

Sau bài học, người học có thể:

- Tách yêu cầu nghiệp vụ thành input, transformation và output.
- Viết acceptance criteria và data contract trước khi chọn framework.
- Xác định source, schema, event identity, key và semantics của thời gian.
- Chuyển quy tắc nghiệp vụ thành các operator có trách nhiệm rõ ràng.
- Thiết kế graph tuyến tính, graph có nhánh, fan-in và stateful processing.
- Chọn sink, delivery semantics, idempotency và điểm ACK phù hợp.
- Ước lượng throughput, latency, state và backpressure từ yêu cầu.
- Hiện thực một pipeline bất đồng bộ bằng Java 17 CompletableFuture.
- Kiểm thử graph bằng ví dụ, invariant, failure cases và end-to-end criteria.

## 1. Bắt đầu từ yêu cầu nghiệp vụ

Không nên bắt đầu bằng câu hỏi “dùng Kafka, CompletableFuture hay Reactive Streams?”. Trước tiên hãy xác định hệ thống cần làm gì và kết quả nào chứng minh nó làm đúng.

Ví dụ yêu cầu:

> Khi có đơn hàng mới, hệ thống xác thực dữ liệu, bổ sung hạng khách hàng, lưu đơn hàng đã chuẩn hóa và cập nhật tổng doanh thu theo khách hàng mỗi ngày. Đơn hàng lỗi phải được giữ lại để điều tra; cùng một event không được tính doanh thu hai lần.

Yêu cầu này có thể được tách thành:

| Phần | Câu hỏi cần trả lời |
|---|---|
| Trigger | Điều gì làm pipeline bắt đầu xử lý? |
| Source | Event đến từ đâu? Có thể replay không? |
| Validation | Điều kiện nào khiến đơn hàng hợp lệ? |
| Transformation | Chuẩn hóa và bổ sung thông tin gì? |
| Enrichment | Cần đọc dữ liệu tham chiếu nào? |
| Aggregation | Doanh thu nhóm theo key và thời gian nào? |
| Output | Kết quả phải được ghi ở đâu? |
| Failure | Record lỗi được retry, reject hay đưa vào DLQ? |
| Completion | Khi nào source được ACK? |
| Correctness | Làm sao tránh mất hoặc tính trùng event? |

### Viết acceptance criteria có thể kiểm chứng

Chuyển yêu cầu thành các điều kiện quan sát được:

1. Một event có đủ event ID, order ID, customer ID, amount, currency và event time mới được xem xét.
2. Amount phải dương; currency phải thuộc tập được hỗ trợ.
3. Customer phải tồn tại tại thời điểm enrichment hoặc record phải được giữ ở trạng thái chờ theo chính sách nghiệp vụ.
4. Đơn hàng hợp lệ được lưu dưới dạng normalized order.
5. Doanh thu được cộng vào nhóm customer và business date tương ứng.
6. Gửi lại cùng event ID không làm tăng doanh thu lần thứ hai.
7. Record không hợp lệ được ghi vào vùng lỗi bền vững với nguyên nhân và vị trí nguồn.
8. Source chỉ được ACK sau khi các đầu ra bắt buộc đã commit hoặc đã được bàn giao bền vững theo contract.

Acceptance criteria giúp xác định graph cần có những node và edge nào. Nếu chưa thể viết điều kiện kiểm thử, yêu cầu vẫn còn mơ hồ.

### Phân biệt yêu cầu chức năng và phi chức năng

| Loại | Ví dụ | Tác động tới graph |
|---|---|---|
| Chức năng | Validate order, enrich customer, tính doanh thu | Xác định operator và luồng dữ liệu |
| Throughput | 20.000 event/giây | Xác định partition, parallelism và capacity |
| Latency | p95 dưới 500 ms | Giới hạn queue, enrichment và sink |
| Ordering | Giữ thứ tự theo customer | Xác định partition key và concurrency |
| Reliability | Không mất event đã nhận | Xác định checkpoint, ACK và durable handoff |
| Consistency | Không cộng trùng doanh thu | Xác định event identity, idempotency và transaction |
| Retention | Có thể replay 7 ngày | Xác định source log và thời hạn lưu |
| Security | Không log thông tin thanh toán nhạy cảm | Xác định field masking và quyền truy cập |

## 2. Xác định source và hợp đồng dữ liệu đầu vào

**Source** là điểm đưa dữ liệu vào graph. Source có thể là message broker, file, database change stream, HTTP endpoint, thiết bị hoặc một collection trong bộ nhớ.

Với mỗi source, cần mô tả:

- Nguồn sở hữu dữ liệu và cách kết nối.
- Schema, version và quy tắc tương thích.
- Event ID hoặc khóa chống duplicate.
- Partition key và thứ tự được bảo đảm.
- Timestamp và timezone.
- Delivery semantics: at-most-once, at-least-once hoặc cơ chế khác.
- Retention, replay và vị trí đọc (offset/sequence).
- Tốc độ phát, burst và hành vi khi consumer chậm.

### Ví dụ schema đầu vào

~~~json
{
  "eventId": "evt-9001",
  "orderId": "ord-410",
  "customerId": "cus-22",
  "amountCents": 125000,
  "currency": "VND",
  "businessDate": "2026-12-06",
  "eventTime": "2026-12-06T09:15:30Z",
  "schemaVersion": 2
}
~~~

Các trường có vai trò khác nhau:

| Field | Vai trò trong graph |
|---|---|
| eventId | Nhận diện một lần phát event; dùng deduplication/idempotency |
| orderId | Khóa nghiệp vụ của đơn hàng |
| customerId | Join key và aggregate key |
| amountCents | Giá trị tiền theo đơn vị nhỏ nhất, tránh sai số floating point |
| currency | Kiểm tra đơn vị tiền và quy tắc chuyển đổi |
| businessDate | Ngày nghiệp vụ đã được xác định theo timezone contract |
| eventTime | Thời điểm sự kiện xảy ra |
| schemaVersion | Chọn decoder và quy tắc migration |

Không dùng timestamp làm event ID nếu nhiều event có thể cùng thời điểm. Không dùng amount dạng floating point cho tiền nếu contract yêu cầu tính toán chính xác đến đơn vị tiền nhỏ nhất.

### Event time và business time

Event time mô tả thời điểm sự kiện xảy ra. Business date là ngày dùng để nhóm báo cáo theo quy tắc nghiệp vụ. Hai giá trị này có thể khác nhau khi hệ thống xử lý nhiều timezone, đơn hàng được backdate hoặc quy tắc chốt ngày không trùng UTC.

Hãy quyết định:

- Timestamp nguồn có offset/timezone rõ ràng không?
- Business date được tính ở source hay một operator chuyên trách?
- Event đến muộn được gán vào ngày cũ hay ngày nhận?
- Khi timezone/business calendar thay đổi, có cần tính lại kết quả lịch sử không?

Không tự suy ra ngày nghiệp vụ từ đồng hồ worker nếu yêu cầu cần ngày theo thời điểm giao dịch.

### Source contract và delivery semantics

At-least-once có thể gửi lại event sau timeout, crash hoặc restart. Do đó, downstream cần event ID ổn định và idempotent sink nếu cùng event không được áp dụng nhiều lần.

At-most-once có thể bỏ mất event nếu process crash sau khi đọc nhưng trước khi xử lý xong. Exactly-once effect cần phối hợp source offset, state và sink commit; chỉ đặt tên pipeline là “exactly once” không tạo ra bảo đảm đó.

## 3. Xác định đầu ra và output contract

Đầu ra không nhất thiết chỉ là một sink. Một graph có thể tạo nhiều sản phẩm dữ liệu cho các consumer khác nhau.

Với yêu cầu đơn hàng, có thể có:

| Output | Nội dung | Consumer |
|---|---|---|
| Normalized orders | Đơn hàng đã validate và enrich | Order service/reporting |
| Daily sales aggregate | Tổng tiền và số đơn theo customer/ngày | Dashboard/finance |
| Dead-letter records | Event không xử lý được và metadata lỗi | Operations/data quality |
| Processing metrics | Throughput, latency, retry và failure count | Monitoring |

Mỗi output cần contract riêng:

- Schema và version.
- Key hoặc partitioning.
- Ordering và uniqueness.
- Update semantics: append, upsert, retract hay snapshot.
- Retention và quyền truy cập.
- Điều kiện commit và ACK.
- Cách xử lý duplicate, late update và schema evolution.

### Append và upsert khác nhau

Append tạo thêm một record cho mỗi output event. Upsert cập nhật giá trị hiện hành theo key. Nếu aggregate phát tổng mới sau mỗi event, sink thường cần upsert theo key như customer + businessDate; nếu sink cộng thêm từng delta thì event ID phải được deduplicate.

Ví dụ:

~~~text
Upsert snapshot:
  key = (customerId, businessDate)
  value = {orderCount: 12, revenueCents: 850000}

Append delta:
  key = eventId
  value = {customerId, businessDate, deltaCents: 125000}
~~~

Hai mô hình có semantics khác nhau. Không gửi snapshot tổng mới vào sink đang cộng dồn như delta, vì sẽ làm tổng bị nhân đôi.

### Định nghĩa điểm hoàn tất

Nếu pipeline có hai output bắt buộc, ví dụ normalized order và daily aggregate, phải quyết định khi nào source được ACK:

- Sau khi cả hai output commit.
- Sau khi ghi một transaction/outbox bền vững và worker downstream chịu trách nhiệm phần còn lại.
- Sau khi ghi một durable event trung gian mà các nhánh output tiêu thụ độc lập.

Nếu một nhánh thành công và nhánh kia thất bại, retry có thể chạy lại nhánh đã thành công. Sink cần idempotency hoặc transaction để xử lý trường hợp này.

## 4. Chuyển yêu cầu thành các phép biến đổi

Transformation là operator nhận input và tạo output mới. Mỗi operator nên có một trách nhiệm chính, tên thể hiện quy tắc nghiệp vụ và contract input/output rõ ràng.

Với ví dụ đơn hàng:

| Operator | Input | Quy tắc | Output |
|---|---|---|---|
| Decode | Raw bytes | Parse theo schema version | OrderEvent |
| Validate | OrderEvent | Kiểm tra ID, amount, currency | ValidatedOrder hoặc validation error |
| Normalize | ValidatedOrder | Chuẩn hóa currency/date/field | NormalizedOrder |
| Enrich | NormalizedOrder | Tra customer profile | EnrichedOrder |
| Branch | EnrichedOrder | Phân phối tới các consumer | Hai nhánh dữ liệu |
| Persist | EnrichedOrder | Upsert order theo order ID | Commit result |
| Key by | EnrichedOrder | Chọn customer ID | Keyed record |
| Window/Aggregate | Keyed record | Nhóm theo business date, tính count/sum | DailySales |
| Publish | DailySales | Upsert snapshot hoặc append delta | Output record |

### Map, filter, flatMap và aggregate

- **Map:** biến đổi một record thành một record, ví dụ chuẩn hóa tên hoặc đổi cấu trúc.
- **Filter:** giữ hoặc loại record theo predicate, ví dụ chỉ nhận order có amount dương.
- **FlatMap:** một record có thể tạo 0, 1 hoặc nhiều record, ví dụ tách các dòng hàng trong một order.
- **KeyBy/Partition:** định tuyến record theo key để stateful operator xử lý đúng phạm vi.
- **Join/Enrich:** kết hợp record với dữ liệu tham chiếu hoặc stream khác.
- **Window:** xác định nhóm record theo count hoặc time.
- **Aggregate:** cập nhật state tổng hợp như count, sum hoặc average.
- **Sink:** ghi kết quả theo output contract.

Không nên gộp mọi quy tắc vào một hàm lớn. Operator nhỏ giúp kiểm thử độc lập, quan sát lỗi và thay đổi graph dễ hơn. Tuy nhiên, các operator thuần liên tiếp có thể được runtime fusion khi vẫn giữ semantics.

### Validation và business rejection

Validation nên phân biệt:

- Lỗi cú pháp/serialization: không thể đọc record.
- Lỗi schema: thiếu field hoặc sai type.
- Lỗi nghiệp vụ: amount không hợp lệ hoặc currency không hỗ trợ.
- Lỗi tham chiếu: customer chưa tồn tại.
- Lỗi dependency: customer service tạm thời không phản hồi.

Không phải mọi trường hợp đều đi cùng một nhánh. Lỗi payload permanent có thể vào DLQ; dependency timeout cần retry có giới hạn; customer chưa tồn tại có thể là reject hoặc chờ enrichment tùy contract.

## 5. Vẽ transformation graph

Khi đã xác định source, operators và outputs, nối chúng thành graph. Graph nên thể hiện cả luồng thành công và luồng lỗi.

~~~mermaid
flowchart TD
    S["Order event source"] --> D["Decode"]
    D --> V["Validate"]
    V --> N["Normalize"]
    N --> E["Enrich customer"]
    E --> B{"Branch"}
    B --> P["Persist normalized order"]
    B --> K["Key by customer"]
    K --> W["Window by business date"]
    W --> A["Aggregate count and revenue"]
    A --> O["Publish daily sales"]
    D -.-> DLQ["Decode / validation DLQ"]
    V -.-> DLQ
    E -.-> R["Retry policy"]
    R -.-> E
~~~

### Đọc graph từ trái sang phải

1. Source phát raw order event.
2. Decode biến bytes thành object có schema.
3. Validate loại record không đáp ứng contract.
4. Normalize tạo representation thống nhất.
5. Enrich bổ sung tier hoặc thuộc tính customer.
6. Branch gửi cùng dữ liệu hợp lệ tới nhánh lưu order và nhánh aggregate.
7. KeyBy đưa cùng customer về cùng logical state partition.
8. Window/Aggregate cập nhật kết quả theo business date.
9. Sink publish daily sales theo output contract.

Graph này có hai nhánh output. Nhánh aggregate có state; nhánh persist có thể stateless nếu sink hỗ trợ upsert. Cả hai cần event identity để retry an toàn.

### Fan-out và fan-in

**Fan-out** xảy ra khi một node gửi dữ liệu tới nhiều nhánh. Cần xác định:

- Các nhánh có cùng bắt buộc thành công không?
- Nhánh nào được phép xử lý độc lập?
- Nếu một nhánh chậm, backpressure có ảnh hưởng các nhánh khác không?
- Có cần durable buffer giữa branch và sink không?

**Fan-in** kết hợp nhiều input, ví dụ join order với customer hoặc merge kết quả từ nhiều partition. Cần xác định join key, thời gian chờ, duplicate semantics và cách xử lý khi một phía thiếu dữ liệu.

### Tách nhánh lỗi

Không để lỗi của một record làm mất toàn bộ thông tin đầu vào. Error path nên giữ event ID, source position, schema version, stage và error classification. Không ghi payload nhạy cảm vào log nếu không cần thiết.

## 6. Thiết kế cạnh dữ liệu (edge contract)

Node mô tả phép tính; edge mô tả cách dữ liệu đi giữa các phép tính. Edge cũng là một phần của thiết kế chương trình.

| Thuộc tính edge | Câu hỏi thiết kế |
|---|---|
| Type/schema | Producer phát type/version nào? Consumer chấp nhận gì? |
| Capacity | Buffer tối đa bao nhiêu record/byte? |
| Backpressure | Consumer chậm thì producer giảm tốc thế nào? |
| Ordering | FIFO toàn cục, theo partition hay không bảo đảm? |
| Partition | Key nào quyết định nơi xử lý? |
| Delivery | Có thể duplicate hoặc redeliver không? |
| Time | Timestamp nào đi kèm record? |
| Cancellation | Hủy nhánh downstream ảnh hưởng upstream ra sao? |
| Error | Error truyền qua edge hay được chuyển sang side output? |

### Schema contract giữa hai node

Producer không nên phát field mà consumer hiểu khác semantics. Ví dụ amountCents phải luôn là số nguyên theo đơn vị cent; nếu một phiên bản producer chuyển sang decimal currency, cần schema version và migration rõ ràng.

### Capacity và backpressure

Một edge không giới hạn có thể tích lũy dữ liệu vô hạn khi producer nhanh hơn consumer. Chọn bounded queue theo cả số record và byte nếu payload có kích thước biến động.

Khi queue đầy, policy có thể pause source, giảm demand, spill bền vững hoặc từ chối theo contract. Không drop âm thầm các record nghiệp vụ quan trọng.

### Ordering theo key

Nếu doanh thu được cập nhật theo customer, xử lý song song vẫn có thể giữ thứ tự trong từng customer bằng cách partition theo customerId và xử lý tuần tự trong partition. Không nhất thiết phải giữ thứ tự toàn cục nếu contract chỉ yêu cầu thứ tự theo key.

## 7. Chọn nơi đặt state và thời gian

Không phải mọi operator đều stateless. Aggregate, deduplication, join và window thường giữ state.

### State ownership

State cần một key và một owner rõ ràng:

~~~text
state key = (customerId, businessDate)
state value = {orderCount, revenueCents, processedEventIds}
~~~

Khi event tới, runtime định tuyến nó tới state partition tương ứng. State phải được checkpoint hoặc ghi bền vững nếu cần phục hồi sau crash.

### Window semantics

Với daily sales, window có thể là ngày nghiệp vụ. Cần quy định:

- Window được căn theo UTC hay timezone nghiệp vụ.
- Event đến muộn có được cập nhật ngày cũ không.
- Khi nào kết quả được xem là final.
- Sink nhận snapshot mới hay delta.
- State được giữ bao lâu trước khi cleanup.

Không mặc định thời điểm worker nhận event là thời điểm nghiệp vụ của order.

### Join/enrichment state

Nếu customer profile nằm trong database hoặc stream khác, enrichment cần quy định:

- Lookup theo customerId hay join theo version.
- Cache có TTL không.
- Customer không tồn tại thì reject, retry hay chờ.
- Nếu customer thay đổi sau khi order được enrich, order lịch sử có được cập nhật lại không.

Quyết định này ảnh hưởng đến việc lưu snapshot customer data trong order hay chỉ lưu customerId rồi join khi đọc.

## 8. Thiết kế lỗi, retry và khả năng phục hồi

Mỗi operator nên khai báo lỗi có thể xảy ra và cách xử lý:

| Stage | Lỗi ví dụ | Xử lý |
|---|---|---|
| Decode | Payload hỏng | DLQ hoặc reject |
| Validate | Amount âm | Permanent business rejection |
| Normalize | Currency không hỗ trợ | Reject hoặc DLQ theo contract |
| Enrich | Timeout customer service | Retry có backoff/jitter và deadline |
| Persist | Connection reset | Retry idempotent upsert |
| Aggregate | State backend lỗi | Retry/restart từ checkpoint |
| Publish | Sink unavailable | Bounded retry queue và backpressure |

### ACK và commit boundary

Source offset chỉ nên được commit sau khi pipeline đạt điều kiện hoàn tất. Nếu graph có nhiều sink, hãy xác định:

- Tất cả sink phải thành công trước ACK?
- Có một durable outbox đứng giữa source và các nhánh không?
- Có thể commit state và source offset trong cùng transaction không?
- Nếu một nhánh thành công, nhánh khác thất bại thì replay có an toàn không?

### Idempotency

Dùng eventId làm idempotency key ở sink hoặc lưu processed marker cùng state update. Nếu retry sau timeout, sink phải nhận ra event đã commit và không áp dụng side effect lần nữa.

### Dead-letter path

DLQ cần giữ payload hoặc reference bất biến, event ID, source position, stage, error class, attempt count và thời điểm lỗi. Redrive cần giữ business identity gốc, có rate limit và theo dõi riêng.

## 9. Chọn mô hình thực thi cho graph

Yêu cầu graph giúp chọn mô hình runtime:

| Mô hình | Phù hợp khi | Điểm cần chú ý |
|---|---|---|
| Đồng bộ/iterator | Batch nhỏ, pipeline đơn giản | Thread bị giữ trong lúc I/O |
| CompletableFuture | Một số tác vụ bất đồng bộ, cần compose/fan-out/fan-in | Phải quản lý executor, timeout và exception |
| Reactive Streams | Stream liên tục, demand/backpressure là contract | Cần hiểu subscription, request và cancellation |
| Actor/message passing | State sở hữu theo actor/key, giao tiếp qua message | Mailbox, ordering và supervision |
| Distributed dataflow engine | Dữ liệu lớn, partition, checkpoint và scale-out | Shuffle, state backend, deployment và vận hành |

Không chọn framework chỉ vì nó hỗ trợ nhiều operator. Hãy chọn theo throughput, latency, state, ordering, failure model và năng lực vận hành.

### CompletableFuture và graph bất đồng bộ

CompletableFuture phù hợp để mô tả:

- Chuỗi phụ thuộc bằng thenApply/thenCompose.
- Hai nhánh độc lập bằng thenCombine hoặc allOf.
- Chuyển lỗi bằng exceptionally/handle/whenComplete.
- Chạy tác vụ trên executor phù hợp bằng các biến thể Async.

CompletableFuture không tự cung cấp backpressure cho một stream vô hạn. Nếu source có thể phát liên tục, cần bounded admission, semaphore, queue có giới hạn hoặc Reactive Streams.

### Reactive Streams

Reactive Streams biểu diễn quan hệ publisher/subscriber có demand. Subscriber yêu cầu số phần tử qua request(n); publisher không được phát vượt demand đã nhận. Điều này giúp đưa backpressure vào contract giữa các node.

Khi thiết kế cần xác định:

- Ai sở hữu subscription và cancel?
- Demand được truyền qua operator ra sao?
- Buffer nội bộ có giới hạn không?
- Một subscriber lỗi có hủy toàn graph hay chỉ một nhánh?
- Fan-out có chia demand hay mỗi nhánh có queue riêng?

## 10. Java 17: mô tả pipeline đơn hàng bằng CompletableFuture

Ví dụ sau thể hiện chuỗi validate → enrich, sau đó fan-out sang hai sink: lưu normalized order và cập nhật daily sales. Các interface là contract của source dependency và sink; implementation kết nối database hoặc message broker nằm ngoài ví dụ.

~~~java
import java.time.LocalDate;
import java.util.Optional;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Executor;

record OrderEvent(
    String eventId,
    String orderId,
    String customerId,
    long amountCents,
    String currency,
    LocalDate businessDate
) {}

record ValidatedOrder(
    String eventId,
    String orderId,
    String customerId,
    long amountCents,
    LocalDate businessDate
) {}

record Customer(String id, String tier) {}

record EnrichedOrder(
    String eventId,
    String orderId,
    String customerId,
    String customerTier,
    long amountCents,
    LocalDate businessDate
) {}

interface CustomerRepository {
    CompletionStage<Optional<Customer>> findById(String customerId);
}

interface OrderSink {
    CompletionStage<Void> upsert(EnrichedOrder order);
}

interface DailySalesSink {
    // eventId phải được dùng để deduplicate lần áp dụng.
    CompletionStage<Void> add(
        String customerId,
        LocalDate businessDate,
        long amountCents,
        String eventId
    );
}

public class OrderDataflow {
    static ValidatedOrder validate(OrderEvent event) {
        if (event == null
                || event.eventId() == null
                || event.orderId() == null
                || event.customerId() == null
                || event.businessDate() == null) {
            throw new IllegalArgumentException("Missing required order field");
        }
        if (event.amountCents() <= 0) {
            throw new IllegalArgumentException("amountCents must be positive");
        }
        if (!"VND".equals(event.currency())) {
            throw new IllegalArgumentException("Unsupported currency");
        }

        return new ValidatedOrder(
            event.eventId(),
            event.orderId(),
            event.customerId(),
            event.amountCents(),
            event.businessDate()
        );
    }

    static CompletionStage<String> process(
            OrderEvent event,
            CustomerRepository customers,
            OrderSink orders,
            DailySalesSink dailySales,
            Executor ioExecutor) {

        CompletionStage<EnrichedOrder> enriched =
            CompletableFuture.completedFuture(event)
                .thenApply(OrderDataflow::validate)
                .thenComposeAsync(validated ->
                    customers.findById(validated.customerId())
                        .thenApply(found -> found.orElseThrow(
                            () -> new IllegalArgumentException(
                                "Customer not found: " + validated.customerId()
                            )
                        ))
                        .thenApply(customer -> new EnrichedOrder(
                            validated.eventId(),
                            validated.orderId(),
                            validated.customerId(),
                            customer.tier(),
                            validated.amountCents(),
                            validated.businessDate()
                        )),
                    ioExecutor
                );

        CompletionStage<Void> persistOrder =
            enriched.thenComposeAsync(orders::upsert, ioExecutor);

        CompletionStage<Void> updateDailySales =
            enriched.thenComposeAsync(order ->
                dailySales.add(
                    order.customerId(),
                    order.businessDate(),
                    order.amountCents(),
                    order.eventId()
                ),
                ioExecutor
            );

        return persistOrder.thenCombine(
            updateDailySales,
            (ignoredOrder, ignoredSales) -> event.eventId()
        );
    }
}
~~~

### Đọc luồng thực thi

1. Event được validate bằng hàm thuần; lỗi validation làm CompletionStage thất bại.
2. Customer lookup là I/O bất đồng bộ; thenCompose nối stage trả về CompletionStage khác.
3. Khi enrichment hoàn tất, hai nhánh sink được khởi chạy độc lập.
4. thenCombine tạo kết quả hoàn tất sau khi cả hai nhánh thành công.
5. Caller chỉ ACK source sau khi CompletionStage cuối hoàn tất thành công và output contract đã được đáp ứng.

### Các điều kiện production cần bổ sung

- OrderSink.upsert phải idempotent theo order ID/event ID.
- DailySalesSink.add phải deduplicate theo event ID, hoặc dùng transaction/outbox để tránh cộng trùng.
- Nếu một sink thành công và sink kia thất bại, retry phải an toàn cho nhánh đã thành công.
- Cần deadline, timeout, retry classifier và bounded concurrency cho customer lookup.
- Executor phải được quản lý theo lifecycle; không tạo một thread pool mới cho mỗi event.
- Không block event loop bằng get() hoặc join() trong đường xử lý bất đồng bộ.
- Validation error và customer-not-found cần được phân loại theo business contract, không tự động retry như lỗi mạng.

Ví dụ dùng CompletableFuture để minh họa graph phụ thuộc và fan-out/fan-in. Nó chưa phải một stream runtime hoàn chỉnh và không tự cung cấp backpressure, durable checkpoint hay transaction phân tán.

## 11. Kiểm thử graph từ contract

Mỗi acceptance criterion nên có ít nhất một test. Nên kiểm tra từng operator và toàn graph.

### Unit test cho transformation

- Decode đúng schema version và từ chối payload sai.
- Validate amount, currency và required fields.
- Normalize giữ đúng giá trị tiền và business date.
- Enrichment ánh xạ đúng customer tier.
- Aggregate cập nhật count/sum theo đúng key và ngày.

### Integration test cho source và sink

- Source redelivery cùng event ID không làm sink duplicate.
- Sink timeout sau commit không tạo side effect lần hai.
- Schema version cũ được xử lý theo compatibility policy.
- Source ACK chỉ sau durable output hoặc DLQ handoff.
- Một nhánh sink lỗi không làm mất output nhánh đã thành công.

### End-to-end scenarios

| Scenario | Kết quả mong đợi |
|---|---|
| Order hợp lệ | Persist và aggregate đúng một lần |
| Order amount âm | Reject/DLQ theo contract, không cộng doanh thu |
| Customer service timeout | Retry có giới hạn; không ACK sớm |
| Customer không tồn tại | Xử lý theo policy nghiệp vụ |
| Event gửi lại | Không duplicate order hoặc revenue |
| Một sink lỗi sau khi sink kia commit | Retry an toàn, không cộng trùng |
| Event đến muộn | Cập nhật business date theo late-data policy |
| Source restart | Tiếp tục từ checkpoint/offset nhất quán |
| Queue đầy | Backpressure hoặc pause source, không mất record |

### Invariant

- Mỗi event hợp lệ có một business identity ổn định.
- Record invalid không được đi vào aggregate hợp lệ.
- Tổng doanh thu bằng tổng amount của các order đã commit theo cùng key/date.
- Một event ID chỉ đóng góp một lần theo contract.
- Không ACK trước khi có durable outcome.
- State và source position phục hồi nhất quán sau restart.
- Các nhánh output tuân thủ schema và update semantics đã khai báo.

## 12. Ước lượng capacity và điểm nghẽn

Thiết kế graph cần tính cả tốc độ đầu vào và khả năng của từng operator.

Ví dụ:

~~~text
Source:          10.000 events/s
Validation:      30.000 events/s
Customer lookup:  4.000 events/s
Order sink:      12.000 events/s
Sales sink:      15.000 events/s
~~~

Customer lookup là stage chậm nhất. Nếu không giới hạn concurrency và buffer, queue trước enrichment sẽ tăng liên tục.

### Little's Law

Trong hệ thống ổn định:

\[
L = \lambda W
\]

Trong đó:

- L là số công việc trung bình đang ở trong hệ thống.
- λ là throughput trung bình (công việc/giây).
- W là thời gian trung bình một công việc ở trong hệ thống.

Nếu pipeline nhận 4.000 event/giây và thời gian xử lý trung bình là 0,25 giây, số event trung bình đang được xử lý hoặc chờ là khoảng 1.000. Đây là ước lượng để sizing concurrency/buffer, không phải giới hạn queue nên cấu hình cứng.

### Backpressure và bounded capacity

Đặt giới hạn cho:

- Số event đang chờ mỗi stage.
- Số request enrichment đồng thời.
- Số batch và tổng byte trong flight.
- Retry queue và DLQ handoff buffer.
- State size theo key/window.

Khi downstream chậm, source cần giảm tốc hoặc pause. Không dùng queue vô hạn để che giấu việc công suất downstream thấp hơn input.

### Tách tài nguyên theo loại công việc

CPU-bound transformation và I/O-bound enrichment có đặc điểm khác nhau. Có thể dùng executor riêng hoặc concurrency limit riêng để I/O chờ không chiếm hết worker CPU. Tuy nhiên quá nhiều pool gây context switching, khó quan sát và khó shutdown; hãy bắt đầu với số pool tối thiểu theo loại tài nguyên thực sự khác nhau.

## 13. Quan sát và vận hành graph

Đặt tên stage theo ngôn ngữ nghiệp vụ để người vận hành hiểu được luồng:

~~~text
orders.decode
orders.validate
orders.normalize
orders.enrich_customer
orders.persist
sales.aggregate_daily
sales.publish
orders.dead_letter
~~~

Metric cơ bản:

| Metric | Mục đích |
|---|---|
| source_records_total | Số record nhận từ source |
| stage_input_total / stage_output_total | Đếm record vào/ra mỗi stage |
| stage_duration_seconds | Đo latency từng operator |
| edge_queue_depth | Phát hiện backlog |
| in_flight_records | Số record đang xử lý |
| retry_attempts_total | Theo dõi retry |
| dlq_records_total | Theo dõi record lỗi |
| sink_commit_total | Số output commit |
| duplicate_events_total | Phát hiện deduplication |
| checkpoint_duration_seconds | Theo dõi phục hồi state |

Trace nên mang event ID hoặc correlation ID qua các stage. Không đưa customer ID hoặc payload nhạy cảm thành metric label có cardinality cao.

### Data lineage

Với mỗi output, cần truy được:

- Source topic/file/table và source position.
- Schema version.
- Các operator/version đã xử lý.
- Transformation/configuration version.
- Output key và commit reference.

Lineage giúp giải thích tại sao một kết quả được tạo ra và hỗ trợ replay/rebuild khi quy tắc nghiệp vụ thay đổi.

## 14. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Bắt đầu từ framework thay vì yêu cầu | Graph có nhiều node nhưng không đáp ứng nghiệp vụ | Viết acceptance criteria trước |
| Source không có event identity | Không thể deduplicate đáng tin cậy | Định nghĩa event ID ổn định |
| Schema không version hóa | Producer/consumer thay đổi không tương thích | Data contract và schema evolution |
| Trộn validation với I/O | Khó phân loại lỗi và kiểm thử | Tách pure transformation khỏi effect |
| Một operator làm quá nhiều việc | Khó quan sát, retry và thay đổi | Chia trách nhiệm theo operator |
| Không định nghĩa output semantics | Snapshot bị hiểu thành delta hoặc ngược lại | Append/upsert/retract contract |
| ACK trước sink commit | Có thể mất event | ACK sau durable outcome |
| Nhiều nhánh nhưng không có idempotency | Retry gây side effect trùng | Event ID, transaction hoặc outbox |
| Queue không giới hạn | Memory tăng và latency kéo dài | Bounded buffer và backpressure |
| Không xác định time/key | Aggregate sai nhóm hoặc sai ngày | Key/time contract rõ ràng |
| Không có error path | Record lỗi bị mất hoặc chặn pipeline | Retry, reject và DLQ policy |
| Không đo stage | Khó tìm bottleneck | Metrics, tracing và queue depth |

## 15. Bài tập vận dụng

### Bài 1 — Tách yêu cầu thành graph

Yêu cầu: nhận telemetry thiết bị, loại sample lỗi, đổi đơn vị nhiệt độ, bổ sung vị trí thiết bị, tính nhiệt độ trung bình mỗi 5 phút và cảnh báo khi vượt ngưỡng. Liệt kê source, schema field, operator, state, output và error path.

### Bài 2 — Viết source contract

Thiết kế schema cho order event gồm event ID, entity key, amount, currency, event time và schema version. Nêu delivery semantics, partition key, retention và replay policy.

### Bài 3 — Thiết kế fan-out

Một event sau enrichment cần ghi order database, cập nhật sales aggregate và phát notification. Nhánh nào bắt buộc thành công trước ACK? Thiết kế idempotency cho từng sink và giải thích khi notification được retry.

### Bài 4 — Fan-in và enrichment

Order cần kết hợp customer profile và exchange rate. Hai lookup có thể chạy song song. Hãy vẽ graph fan-out/fan-in và xác định deadline chung, lỗi thiếu một phía và version dữ liệu tham chiếu.

### Bài 5 — Backpressure

Source phát 8.000 event/giây, enrichment xử lý 3.000 event/giây. Tính backlog tăng thêm mỗi giây nếu không có giới hạn. Đề xuất queue capacity, concurrency limit và hành vi pause source.

### Bài 6 — Output semantics

Daily aggregate có thể được ghi bằng append delta hoặc upsert snapshot. Viết key/value cho cả hai cách và mô tả cách tránh cộng trùng khi cùng event được retry.

### Bài 7 — CompletableFuture

Mở rộng ví dụ Java để thêm lookup exchange rate chạy song song với customer lookup, sau đó combine thành EnrichedOrder. Mô tả cách xử lý khi một lookup timeout và deadline tổng hết hạn.

### Bài 8 — End-to-end correctness

Thiết kế test cho trường hợp order sink commit thành công nhưng daily sales sink timeout. Sau restart, làm sao đảm bảo order không duplicate và doanh thu không cộng hai lần?

### Checklist trước khi triển khai dataflow program

- Yêu cầu nghiệp vụ và acceptance criteria đã kiểm chứng được chưa?
- Source, schema, event ID, key, timestamp và delivery semantics đã rõ chưa?
- Mỗi transformation có input/output contract và trách nhiệm riêng chưa?
- Graph đã thể hiện nhánh thành công, lỗi, fan-out và fan-in chưa?
- Output có key, schema, append/upsert/retract semantics và retention chưa?
- State ownership, window, timezone và late-data policy đã rõ chưa?
- Edge có capacity, ordering, partition và backpressure policy chưa?
- Retry, DLQ, idempotency, checkpoint và ACK boundary đã thống nhất chưa?
- Throughput, latency, concurrency và buffer đã được ước lượng chưa?
- Metrics, tracing, lineage và end-to-end tests có bao phủ acceptance criteria không?

Thiết kế dataflow là quá trình chuyển yêu cầu thành một hợp đồng dữ liệu có thể thực thi: xác định source và identity, mô tả từng transformation, nối các operator thành graph, rồi định nghĩa output và điều kiện hoàn tất. Khi key, time, ordering, state, error và backpressure được quyết định cùng với graph, chương trình vừa đáp ứng nghiệp vụ vừa có cơ sở để triển khai, kiểm thử và vận hành ổn định.
