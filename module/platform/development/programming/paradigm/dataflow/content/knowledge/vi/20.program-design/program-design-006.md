# Đặt tác dụng phụ tại ranh giới dễ kiểm soát

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt phép biến đổi thuần với tác dụng phụ trong dataflow graph.
- Áp dụng mô hình functional core, imperative shell để tách logic nghiệp vụ khỏi I/O.
- Xác định vị trí phù hợp cho source, sink, database write, API call và event publication.
- Thiết kế effect boundary với input/output rõ ràng, timeout, retry và error semantics.
- Giải thích vì sao retry có thể thực thi một đoạn code nhiều lần và cách dùng idempotency để tránh ghi trùng.
- Phân biệt at-most-once, at-least-once và exactly-once observable effects.
- Phối hợp database transaction, transactional outbox và idempotent consumer.
- Xử lý ordering, concurrency, cancellation và compensation khi workflow có nhiều effect.
- Kiểm thử phần pure transformation và effect adapter bằng các chiến lược phù hợp.
- Hiện thực pipeline Java 17 với CompletableFuture, giữ effect tại các node biên.

Trong **Dataflow Programming**, một node nhận dữ liệu, thực hiện một công việc và phát kết quả sang node tiếp theo. Có node chỉ biến đổi dữ liệu trong bộ nhớ; có node đọc database, gọi HTTP API, ghi file, gửi email hoặc publish event. Những thao tác tương tác với trạng thái hay môi trường bên ngoài này được gọi là **side effect**.

Nếu side effect xuất hiện rải rác trong nhiều phép biến đổi, graph trở nên khó hiểu và khó phục hồi. Một retry có thể gửi email hai lần; một phép tính được runtime chạy lại có thể trừ tiền lần nữa; một unit test có thể vô tình gọi dịch vụ thật. Khi đặt side effect ở những ranh giới rõ ràng, phần lớn graph có thể được tính toán, kiểm thử và chạy lại an toàn.

Nguyên tắc thiết kế cốt lõi là: giữ phần xử lý dữ liệu và quyết định nghiệp vụ càng thuần càng tốt; đặt I/O và thay đổi trạng thái bên ngoài tại source/sink hoặc effect node có hợp đồng cụ thể. Tách biệt này không loại bỏ failure, nhưng giúp hệ thống biết chính xác nơi cần timeout, retry, idempotency, transaction, quan sát và phục hồi.

## 1. Pure transformation và side effect

### 1.1. Pure function

Một hàm thuần có hai đặc điểm:

- Cùng input và cùng phiên bản logic luôn tạo cùng output.
- Không thay đổi trạng thái bên ngoài và không tạo tác động quan sát được ngoài giá trị trả về.

Ví dụ:

```java
static long calculateSubtotal(long unitPrice, int quantity) {
    return Math.multiplyExact(unitPrice, quantity);
}
```

Hàm này chỉ tính toán từ hai input. Nó không đọc clock, không truy cập database, không ghi log nghiệp vụ và không thay đổi biến toàn cục. Có thể gọi lại nhiều lần với cùng input mà không tạo thêm tác động bên ngoài.

Các thao tác như parse, validate, normalize, map, filter, tính thuế từ dữ liệu đã cung cấp, phân loại hoặc tạo command thường có thể thiết kế thành pure transformation.

### 1.2. Side effect

Một thao tác là side effect khi nó tương tác với trạng thái hoặc môi trường bên ngoài, chẳng hạn:

- Đọc/ghi database hoặc file.
- Gửi HTTP request hoặc gọi dịch vụ bên ngoài.
- Publish message, event hoặc notification.
- Gửi email/SMS.
- Trừ tiền, tạo payment authorization hoặc đặt chỗ.
- Đọc clock, random source, environment variable hoặc trạng thái global.
- Cập nhật cache dùng chung hoặc mutable state được chia sẻ.

Không phải mọi side effect đều là ghi dữ liệu. Một HTTP GET vẫn có thể phụ thuộc trạng thái dịch vụ và có thể thất bại, timeout hoặc trả kết quả khác nhau ở lần gọi sau. Vì vậy, đọc dữ liệu ngoài cũng nên nằm ở một boundary có thể kiểm soát.

### 1.3. Vì sao trộn side effect vào transformation gây khó khăn?

Xét một hàm vừa tính giá, vừa ghi database, vừa gửi email:

```java
OrderResult processOrder(Order order) {
    long total = calculateTotal(order);
    database.save(order.id(), total);
    email.send(order.customerEmail(), "Order accepted");
    return new OrderResult(order.id(), total);
}
```

Nếu caller retry khi hàm ném exception sau khi database đã ghi nhưng trước khi email hoàn tất, lần chạy sau có thể ghi lại hoặc gửi email trùng. Caller cũng không biết phần nào đã hoàn tất.

Tách logic:

1. Pure transformation tính kết quả và quyết định cần thực hiện effect nào.
2. Effect boundary thực thi database write, payment hoặc publication.
3. Kết quả effect được đưa trở lại graph dưới dạng dữ liệu thành công hoặc lỗi có cấu trúc.

Khi đó, retry policy có thể gắn đúng với từng effect thay vì chạy lại một hàm hỗn hợp không rõ trạng thái.

## 2. Functional core, imperative shell

**Functional core, imperative shell** là cách tổ chức chương trình trong đó:

- Functional core chứa logic nghiệp vụ thuần: validate, tính toán, chọn quyết định và tạo command.
- Imperative shell chứa I/O: đọc source, gọi API, ghi database, publish event và điều phối retry.

```mermaid
flowchart LR
    IN["Source / input adapter"] --> CORE["Pure transformations"]
    CORE --> DECIDE["Pure decision"]
    DECIDE --> EFFECT["Effect boundary"]
    EFFECT --> RESULT["Effect result"]
    RESULT --> CORE2["Pure result mapping"]
    CORE2 --> OUT["Sink / output adapter"]
```

Core nhận dữ liệu tường minh và trả dữ liệu tường minh. Shell chuyển dữ liệu đó thành thao tác với môi trường, sau đó chuyển kết quả thao tác về graph.

### 2.1. Core không tự tìm dependency

Một hàm tính giá nên nhận tax rate làm input:

```java
static long calculateTax(long taxableAmount, int taxBasisPoints) {
    return Math.multiplyExact(taxableAmount, taxBasisPoints) / 10_000;
}
```

Hàm không tự gọi configuration service để lấy tax rate. Adapter đọc cấu hình và đưa tax rate vào core. Nhờ vậy, cùng một input tạo cùng output và test không cần truy cập môi trường thật.

### 2.2. Shell điều phối, core quyết định

Shell có thể:

- Đọc order từ source.
- Đọc customer profile từ repository.
- Gọi core để kiểm tra điều kiện và tính kết quả.
- Chỉ gọi payment gateway khi core trả về command yêu cầu.
- Ghi kết quả hoặc outbox event.

Shell chịu trách nhiệm thứ tự I/O và failure handling. Core chịu trách nhiệm quy tắc nghiệp vụ. Không nên để core tự mở connection, tự retry HTTP hoặc tự gửi notification.

### 2.3. Không cần biến mọi thứ thành pure function

Ứng dụng vẫn cần side effect để tương tác với thế giới bên ngoài. Mục tiêu là làm cho effect dễ nhận diện, có input/output, có chủ sở hữu và có semantics rõ. Một source connector hoặc sink adapter là boundary hợp lý; giấu side effect bên trong một operator có tên như map/transform khiến hành vi khó đoán.

## 3. Đặt effect boundary trong dataflow graph

Một graph thường có bốn loại boundary:

1. **Input boundary:** nhận dữ liệu từ message broker, file, database, HTTP hoặc thiết bị.
2. **Enrichment boundary:** đọc dữ liệu ngoài như customer profile, exchange rate hoặc policy.
3. **Command/effect boundary:** ghi database, gọi payment, gửi message hoặc thay đổi trạng thái.
4. **Output boundary:** ghi sink, publish event, xuất file hoặc trả response.

```mermaid
flowchart TD
    SRC["Input boundary: consume order"] --> PARSE["Parse / validate"]
    PARSE --> ENRICH["Read boundary: load customer"]
    ENRICH --> RULES["Pure business rules"]
    RULES --> CMD["Create payment command"]
    CMD --> PAY["Effect boundary: authorize payment"]
    PAY --> MAP["Purely map payment result"]
    MAP --> OUTBOX["Effect boundary: persist result + event"]
    OUTBOX --> PUB["Publish committed event"]
```

### 3.1. Input boundary

Source adapter chịu trách nhiệm:

- Kết nối và xác thực với nguồn.
- Deserialize payload.
- Gắn source metadata như offset, partition, event ID hoặc timestamp.
- Áp dụng backpressure/flow control theo khả năng nguồn.
- Xác định ack/commit policy.

Sau boundary, graph nên xử lý một event có schema rõ ràng thay vì phụ thuộc vào chi tiết broker/client.

### 3.2. Read/enrichment boundary

Đọc dữ liệu ngoài nên được thể hiện thành một node riêng. Ví dụ node LoadCustomerProfile nhận customer ID và trả profile hoặc lỗi có cấu trúc.

Tách riêng giúp:

- Đặt timeout và concurrency limit cho dịch vụ.
- Cache theo key/version nếu phù hợp.
- Phân biệt lỗi không tìm thấy với lỗi kết nối.
- Theo dõi latency và tỷ lệ lỗi của từng dependency.
- Mock adapter trong test.

Không nên đọc dịch vụ ngoài ngầm bên trong một hàm tính toán được gọi nhiều lần hoặc chạy trên thread không kiểm soát.

### 3.3. Command/effect boundary

Core có thể tạo command bất biến:

```java
record AuthorizePayment(
    String idempotencyKey,
    String orderId,
    long amountCents
) {}
```

Command mô tả ý định. Adapter nhận command và thực hiện payment. Nhờ vậy, logic quyết định có thể test độc lập với payment provider; effect boundary có thể áp dụng idempotency, timeout, retry và audit.

### 3.4. Output boundary

Sink adapter chịu trách nhiệm ghi kết quả, publish event hoặc tạo file. Nó cần xác định:

- Khi nào một output được xem là committed?
- Retry có thể tạo duplicate không?
- Có thể ghi atomically nhiều record không?
- Cần ordering theo key hay toàn cục không?
- Source offset chỉ được ack sau khi sink commit ở thời điểm nào?

Không nên coi việc gọi hàm send hoặc save trả về là bằng chứng output đã bền vững. Cần theo hợp đồng của client và storage.

## 4. Thiết kế effect như một node có hợp đồng

Một effect node tốt có input, output, lỗi và semantics rõ ràng.

### 4.1. Input và output tường minh

Thay vì một operator đọc biến global, hãy khai báo dữ liệu cần dùng trong input:

```text
Input:
  orderId
  customerId
  amount
  requestId

Output:
  authorizationId
  approved
  providerReference
  completedAt
```

Không để output phụ thuộc vào state ẩn của thread hoặc singleton.

### 4.2. Error channel riêng

Không nên chuyển mọi lỗi thành giá trị mặc định. CustomerNotFound, PaymentDeclined, Timeout và DatabaseUnavailable có semantics khác nhau.

Một effect boundary có thể trả:

- Success(value): thao tác hoàn tất.
- RetryableFailure(error, retryAfter): có thể thử lại theo policy.
- PermanentFailure(error): không nên retry tự động.
- UnknownOutcome(error, idempotencyKey): không biết thao tác đã xảy ra ở hệ thống ngoài hay chưa.

Unknown outcome rất quan trọng với payment hoặc API ghi dữ liệu: timeout không chứng minh request chưa được thực thi.

### 4.3. Timeout và concurrency limit

Mỗi boundary cần giới hạn thời gian và số thao tác đồng thời:

- Timeout ngăn một request giữ worker vô hạn.
- Bulkhead giới hạn tác động của một dịch vụ chậm lên phần graph khác.
- Rate limit bảo vệ quota của dịch vụ ngoài.
- Bounded queue ngăn backlog tăng không giới hạn.
- Circuit breaker có thể tạm ngừng gọi dependency đang lỗi để tránh tạo retry storm.

Các cơ chế này phải được thiết kế cùng backpressure. Tăng số future hoặc tạo thread không giới hạn không làm dịch vụ ngoài xử lý nhanh hơn.

## 5. Retry, duplicate và idempotency

Trong hệ thống phân tán, timeout hoặc mất kết nối có thể xảy ra sau khi server đã thực hiện request nhưng trước khi client nhận response. Client không biết chắc effect đã xảy ra hay chưa.

### 5.1. Retry có thể chạy code nhiều lần

Ví dụ:

1. Client gửi lệnh charge 500.000 đồng.
2. Payment provider nhận và thực hiện charge.
3. Response bị mất trên network.
4. Client timeout và gửi lại request.

Nếu provider coi request thứ hai là lệnh mới, khách hàng có thể bị charge hai lần.

### 5.2. Idempotent operation

Một thao tác idempotent có thể được áp dụng nhiều lần mà trạng thái quan sát cuối cùng tương đương áp dụng một lần.

Ví dụ đặt trạng thái order thành PAID với cùng version có thể idempotent nếu update được bảo vệ bằng version. Lệnh increment balance by 100 không idempotent nếu gửi lặp.

### 5.3. Idempotency key

Gắn một key duy nhất cho một ý định nghiệp vụ:

```text
idempotencyKey = "payment:order-482:attempt-group-1"
```

Mọi retry của cùng ý định dùng cùng key. Provider hoặc adapter lưu kết quả theo key và trả lại kết quả đã có thay vì thực hiện effect lần nữa.

Một idempotency key tốt cần:

- Ổn định qua retry.
- Phân biệt hai ý định nghiệp vụ khác nhau.
- Được lưu đủ lâu theo thời gian retry/replay.
- Gắn với payload hoặc request hash để phát hiện dùng cùng key cho hai request khác nhau.
- Có xử lý đồng thời khi hai request cùng key đến gần như cùng lúc.

Không tạo UUID mới cho mỗi retry; như vậy mỗi lần thử lại sẽ trở thành một operation mới.

### 5.4. Idempotency ở consumer

Consumer nhận event có thể lưu event ID đã xử lý cùng thay đổi state trong một transaction. Khi event được giao lại, consumer phát hiện ID đã có và bỏ qua effect trùng.

Đây là mô hình inbox/deduplication. Nó đặc biệt hữu ích khi broker cung cấp at-least-once delivery.

## 6. Delivery semantics và giới hạn exactly-once

| Semantics | Điều được bảo đảm | Hệ quả |
| --- | --- | --- |
| At-most-once | Tối đa một lần thử/giao theo hợp đồng | Có thể mất dữ liệu nếu lỗi trước khi xử lý |
| At-least-once | Được thử/giao lại cho đến khi xác nhận theo policy | Có thể có duplicate |
| Exactly-once observable effect | Trạng thái/kết quả bên ngoài tương đương một lần thực hiện | Cần transaction, idempotency hoặc giao thức phối hợp |

Exactly-once thường là thuộc tính của toàn bộ đường đi từ source qua state đến sink, không phải một flag tự động làm mọi API ngoài trở nên exactly-once.

Một stream processor có thể bảo đảm state nội bộ được phục hồi đúng theo checkpoint nhưng vẫn tạo duplicate ở external API nếu sink không có transaction hoặc idempotency.

### 6.1. Source acknowledgement

Nếu source commit offset trước khi sink commit, lỗi giữa hai thao tác có thể làm mất output: source không phát lại record nhưng sink chưa lưu kết quả.

Nếu sink commit trước rồi source chưa commit offset, lỗi có thể làm record được phát lại và sink ghi duplicate.

Muốn exactly-once observable result, cần transaction coordination hoặc idempotent sink/consumer để hai phía có thể phục hồi nhất quán.

### 6.2. Không retry permanent failure

Các lỗi như schema không hợp lệ, tài khoản bị khóa hoặc payment bị decline thường không được xử lý bằng retry mù quáng. Retry chỉ phù hợp với lỗi tạm thời và phải có giới hạn, backoff, jitter, deadline và điều kiện dừng.

## 7. Transactional outbox cho database và event

Một tình huống phổ biến là cập nhật database rồi publish event:

1. Ghi order status = PAID.
2. Publish event OrderPaid lên broker.

Nếu database commit thành công nhưng publish thất bại, database và event stream lệch nhau. Nếu publish trước rồi database rollback, consumer có thể nhận event cho thay đổi chưa tồn tại.

### 7.1. Outbox pattern

Trong cùng một database transaction:

- Cập nhật business row.
- Insert event vào bảng outbox.
- Commit cả hai cùng nhau.

Một publisher riêng đọc outbox và gửi event đến broker. Khi publish thành công, nó đánh dấu hoặc lưu progress để xử lý tiếp.

```mermaid
flowchart TD
    CMD["Business command"] --> TX["Database transaction"]
    TX --> ROW["Update business row"]
    TX --> OB["Insert outbox event"]
    ROW --> COMMIT["Commit transaction"]
    OB --> COMMIT
    COMMIT --> PUB["Outbox publisher"]
    PUB --> BROKER["Message broker"]
    BROKER --> CONSUMER["Idempotent consumer"]
```

Outbox bảo đảm thay đổi nghiệp vụ và event intent được ghi atomically trong database. Publisher vẫn có thể gửi event trùng nếu crash sau publish nhưng trước khi đánh dấu đã gửi; consumer nên deduplicate theo event ID.

### 7.2. Inbox pattern

Consumer có thể dùng inbox table:

- Nhận event có event ID.
- Trong một transaction, kiểm tra ID đã xử lý chưa.
- Nếu chưa, áp dụng business update và lưu ID.
- Commit cả state update lẫn inbox marker.

Nếu event được giao lại, inbox marker ngăn effect lặp. Điều này tạo một ranh giới idempotency rõ ràng ở phía consumer.

### 7.3. Khi nào cần saga/compensation?

Nếu workflow gồm nhiều hệ thống không thể tham gia cùng một distributed transaction, có thể dùng saga:

- Mỗi bước commit effect riêng.
- Ghi nhận trạng thái workflow.
- Nếu bước sau thất bại, chạy compensation đã định nghĩa cho bước trước khi nghiệp vụ cho phép.

Compensation không phải rollback vật lý hoàn hảo. Ví dụ hoàn tiền là một giao dịch mới bù trừ cho giao dịch charge; nó không xóa lịch sử charge. Phải mô hình hóa trạng thái trung gian và failure khi compensation cũng thất bại.

## 8. Ordering và concurrency giữa các effect

Dataflow thường xử lý nhiều record đồng thời. Nếu các effect cùng thay đổi một entity hoặc gọi dịch vụ có quota, cần định nghĩa thứ tự và concurrency.

### 8.1. Ordering theo key

Nếu các lệnh của cùng order/account phải theo thứ tự, partition theo key và xử lý tuần tự trong partition. Ví dụ CreateOrder, AuthorizePayment, MarkPaid không được chạy đảo thứ tự cho cùng order.

Không cần tuần tự hóa mọi key. Các order độc lập có thể chạy đồng thời để tăng throughput.

### 8.2. Optimistic concurrency

Một update có thể kèm expected version:

```sql
UPDATE orders
SET status = 'PAID', version = version + 1
WHERE order_id = :orderId
  AND version = :expectedVersion;
```

Nếu số row cập nhật bằng 0, state đã thay đổi hoặc version không còn khớp. Workflow cần đọc lại và quyết định tiếp theo thay vì ghi đè im lặng.

### 8.3. Race giữa hai retry

Hai worker có thể cùng retry một command. Chỉ kiểm tra idempotency key ở client không đủ; effect adapter hoặc hệ thống đích cần bảo đảm atomic deduplication. Có thể dùng unique constraint, compare-and-set, transaction hoặc provider idempotency contract.

### 8.4. Giới hạn concurrency

Một effect node gọi dịch vụ ngoài nên có concurrency limit và queue hữu hạn. Nếu số request đến lớn hơn tốc độ xử lý, backpressure phải lan ngược hoặc hệ thống phải có chính sách reject/defer rõ ràng. Queue vô hạn chỉ chuyển overload thành memory exhaustion và latency lớn.

## 9. Cancellation và timeout không tự undo effect

Hủy một future hoặc workflow không có nghĩa request đã gửi đến hệ thống ngoài bị hủy.

Ví dụ client gửi payment request, sau đó caller timeout và cancel future. Provider có thể đã xử lý charge. Trạng thái outcome lúc đó là unknown cho đến khi query theo idempotency key hoặc reconciliation.

Thiết kế effect boundary cần:

- Phân biệt cancel trước khi gửi request và cancel sau khi request đã gửi.
- Giữ idempotency key để query/retry cùng operation.
- Dùng deadline chung để không tiếp tục bắt đầu effect mới khi workflow đã hết hạn.
- Không giả định interrupt thread sẽ rollback database hoặc HTTP request.
- Có reconciliation cho effect có outcome không xác định.

Với operation có thể bù trừ, workflow ghi trạng thái và phát command compensation rõ ràng thay vì coi cancellation là rollback.

## 10. Java 17: CompletableFuture với effect boundary rõ ràng

Ví dụ sau mô phỏng pipeline đặt hàng:

1. Đọc order qua repository adapter.
2. Validate bằng pure function.
3. Gọi payment gateway với idempotency key.
4. Chuyển payment result thành order result bằng pure function.
5. Ghi event qua outbox adapter.

```java
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class EffectBoundaryDemo {
    record OrderRequest(String requestId, String orderId) {}
    record Order(String id, long amountCents) {}
    record PaymentResult(String paymentId, boolean approved) {}
    record OrderResult(String orderId, String status, String paymentId) {}

    interface OrderRepository {
        Order load(String orderId);
    }

    interface PaymentGateway {
        PaymentResult authorize(String idempotencyKey, long amountCents);
    }

    interface Outbox {
        void append(String eventId, OrderResult result);
    }

    // Pure transformation: no I/O and no mutation of external state.
    static Order validate(OrderRequest request, Order order) {
        if (order == null || !order.id().equals(request.orderId())) {
            throw new IllegalArgumentException("Order not found");
        }
        if (order.amountCents() <= 0) {
            throw new IllegalArgumentException("Order amount must be positive");
        }
        return order;
    }

    // Pure transformation of an effect result.
    static OrderResult toResult(Order order, PaymentResult payment) {
        String status = payment.approved() ? "PAYMENT_AUTHORIZED" : "PAYMENT_DECLINED";
        return new OrderResult(order.id(), status, payment.paymentId());
    }

    static CompletableFuture<Void> process(
        OrderRequest request,
        OrderRepository repository,
        PaymentGateway payment,
        Outbox outbox,
        ExecutorService ioExecutor
    ) {
        return CompletableFuture
            // Read boundary: repository I/O is explicit.
            .supplyAsync(() -> repository.load(request.orderId()), ioExecutor)
            // Pure core: validation has no external effect.
            .thenApply(order -> validate(request, order))
            // Command boundary: payment is an external effect.
            .thenCompose(order ->
                CompletableFuture
                    .supplyAsync(
                        () -> payment.authorize(request.requestId(), order.amountCents()),
                        ioExecutor
                    )
                    // Pure mapping after the effect result arrives.
                    .thenApply(result -> toResult(order, result))
            )
            // Output boundary: persist an event intent through the outbox.
            .thenAcceptAsync(
                result -> outbox.append(request.requestId(), result),
                ioExecutor
            );
    }

    public static void main(String[] args) {
        ExecutorService ioExecutor = Executors.newFixedThreadPool(4);
        try {
            Map<String, Order> orders = Map.of(
                "order-482", new Order("order-482", 125_000)
            );
            Map<String, PaymentResult> paymentResults = new ConcurrentHashMap<>();
            Map<String, OrderResult> outboxEvents = new ConcurrentHashMap<>();

            OrderRepository repository = orders::get;

            // The adapter simulates provider-side idempotency by request key.
            PaymentGateway payment = (key, amount) ->
                paymentResults.computeIfAbsent(
                    key,
                    ignored -> new PaymentResult("pay-" + key, true)
                );

            // putIfAbsent simulates deduplication by event ID.
            Outbox outbox = (eventId, result) ->
                outboxEvents.putIfAbsent(eventId, result);

            OrderRequest request = new OrderRequest("request-482", "order-482");
            process(request, repository, payment, outbox, ioExecutor).join();

            System.out.println("Payment calls stored = " + paymentResults.size());
            System.out.println("Outbox events stored = " + outboxEvents.size());
            System.out.println("Result = " + outboxEvents.get("request-482"));
        } finally {
            ioExecutor.shutdown();
        }
    }
}
```

Chạy với JDK 17 trở lên:

```bash
javac EffectBoundaryDemo.java
java EffectBoundaryDemo
```

Kết quả chính có một payment result và một outbox event:

```text
Payment calls stored = 1
Outbox events stored = 1
Result = OrderResult[orderId=order-482, status=PAYMENT_AUTHORIZED, paymentId=pay-request-482]
```

Trong ví dụ:

- Repository read, payment authorization và outbox append là các effect boundary riêng.
- validate và toResult là pure transformation.
- Payment adapter dùng request ID làm idempotency key.
- Outbox adapter dùng event ID để tránh insert trùng trong mô phỏng.
- Executor được truyền từ ngoài vào, giúp caller kiểm soát tài nguyên thực thi.

**Giới hạn:** các map trong ví dụ chỉ mô phỏng idempotency trong một JVM. Production cần lưu key/result bền vững, có unique constraint hoặc transaction, xử lý key hết hạn và payload mismatch. Outbox event cần được ghi cùng transaction với business state. Nếu payment provider đã charge nhưng outbox ghi lỗi, retry phải dùng cùng idempotency key và có cơ chế query/reconcile outcome.

## 11. Kiểm thử khi side effect được cô lập

Tách core và shell làm test dễ xác định hơn.

### 11.1. Unit test pure transformation

Kiểm tra:

- Cùng input cho cùng output.
- Boundary values, overflow và dữ liệu không hợp lệ.
- Các nhánh quyết định nghiệp vụ.
- Không phụ thuộc clock, network hoặc database.

Pure function thường không cần mock. Test có thể chạy nhanh và lặp lại ổn định.

### 11.2. Contract test cho adapter

Kiểm tra adapter tuân thủ hợp đồng:

- Idempotency key được truyền đúng.
- Timeout và lỗi được map đúng loại.
- Retry không tạo operation mới.
- Payload/schema được serialize đúng.
- Transaction commit/rollback đúng.
- Duplicate event được deduplicate.

### 11.3. Integration test

Kiểm thử với database/broker giả lập hoặc môi trường kiểm thử để xác minh:

- Business row và outbox row commit atomically.
- Publisher restart không làm mất event.
- Consumer xử lý lại event mà không nhân đôi state.
- Source offset chỉ commit theo đúng sink semantics.
- Connection failure và timeout tạo outcome có thể phục hồi.

### 11.4. Failure injection

Chủ động làm lỗi tại các điểm:

1. Trước khi gửi request.
2. Sau khi gửi request nhưng trước khi nhận response.
3. Sau payment success nhưng trước khi ghi outbox.
4. Sau khi outbox commit nhưng trước khi publisher ack.
5. Sau khi consumer cập nhật state nhưng trước khi broker ack.

Kiểm tra kết quả cuối, số effect quan sát được và khả năng reconciliation. Đây là cách tìm lỗi duplicate/lost effect mà unit test pure function không thể phát hiện.

## 12. Quan sát effect boundary trong production

Mỗi boundary nên có telemetry riêng:

| Metric | Ý nghĩa |
| --- | --- |
| effect_requests_total | Số request effect được bắt đầu |
| effect_success_total | Số effect hoàn tất thành công |
| effect_failures_total | Số effect thất bại theo loại |
| effect_timeout_total | Số timeout |
| effect_retry_total | Số lần retry |
| effect_duration_seconds | Latency của effect |
| effect_inflight | Số effect đang chạy |
| effect_queue_depth | Số command đang chờ |
| idempotency_replays_total | Số lần trả lại kết quả đã có theo idempotency key |
| unknown_outcome_total | Số operation có kết quả chưa xác định |
| outbox_pending | Số event chờ publish |
| outbox_oldest_age_seconds | Tuổi event cũ nhất chưa publish |
| consumer_duplicates_total | Số event duplicate bị deduplicate |

Không đưa order ID, customer ID, request ID hoặc idempotency key có cardinality cao vào metric label. Dùng trace/log có kiểm soát để liên kết source event, command và effect result.

### 12.1. Trace qua effect boundary

Một trace hữu ích thể hiện:

```text
consume order event
  -> load order
  -> validate order
  -> authorize payment
  -> map payment result
  -> append outbox event
  -> publish outbox event
  -> consume event
```

Mỗi span effect nên có operation name, dependency, duration, outcome class, retry count và correlation ID. Không ghi thông tin thẻ, token, secret hoặc dữ liệu cá nhân nhạy cảm vào log.

## 13. Quy trình thiết kế side effect boundary

1. **Liệt kê side effect:** database, broker, file, HTTP, clock, random và shared mutable state.
2. **Vẽ graph:** đánh dấu source, read/enrichment, pure transform, command/effect và sink.
3. **Tách core:** chuyển validate, calculation và decision thành pure function nhận input tường minh.
4. **Tạo command/result type:** mô tả ý định effect và kết quả bằng dữ liệu bất biến.
5. **Định nghĩa error semantics:** phân biệt permanent, retryable và unknown outcome.
6. **Đặt timeout/deadline:** tránh giữ worker vô hạn và tránh bắt đầu effect sau deadline.
7. **Đặt concurrency/backpressure:** bounded queue, rate limit, bulkhead và circuit breaker khi phù hợp.
8. **Thiết kế idempotency:** key ổn định, deduplication atomic và retention phù hợp.
9. **Chọn transaction protocol:** transaction database, outbox/inbox, idempotent sink hoặc saga.
10. **Định nghĩa ordering:** tuần tự theo key hay cho phép chạy đồng thời.
11. **Thiết kế cancellation/reconciliation:** xử lý operation đã gửi nhưng caller không biết kết quả.
12. **Kiểm thử failure:** inject lỗi ở từng ranh giới và xác minh không mất/nhân đôi effect ngoài hợp đồng.
13. **Đo production:** latency, retry, unknown outcome, outbox backlog và duplicate rate.

## 14. Lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Gửi email trong map/transform | Runtime retry làm gửi email lặp | Tách notification effect ở sink/boundary |
| Gọi API trong hàm tính nghiệp vụ | Unit test phụ thuộc network, khó kiểm soát retry | Inject port/adapter riêng |
| Tạo idempotency key mới mỗi retry | Mỗi lần thử thành operation mới | Giữ key theo business intent |
| Retry mọi exception | Lặp permanent failure hoặc retry storm | Phân loại lỗi, backoff, jitter và giới hạn |
| Coi timeout là request chưa chạy | Duplicate charge/write | Xử lý unknown outcome bằng idempotency/query |
| Commit source offset trước sink | Có thể mất output | Phối hợp offset và sink commit |
| Ghi DB rồi publish broker riêng rẽ | DB/event có thể lệch | Transactional outbox |
| Consumer ack trước khi commit state | Mất effect khi crash | Commit state và inbox marker atomically trước ack |
| Dùng queue vô hạn cho effect | Memory tăng và latency không giới hạn | Bounded queue và backpressure |
| Hủy future và nghĩ effect đã rollback | External operation vẫn có thể hoàn tất | Query/reconcile hoặc compensation |
| Tuần tự hóa toàn graph | Throughput thấp | Ordering theo key khi nghiệp vụ cho phép |
| Log payload/secret ở boundary | Rò rỉ thông tin | Log metadata và correlation ID đã kiểm soát |

## 15. Bài tập thực hành

### Bài 1: nhận diện side effect

Phân loại từng thao tác:

1. Tính subtotal từ unit price và quantity.
2. Đọc tax rate từ configuration service.
3. Chuẩn hóa chuỗi địa chỉ từ input.
4. Ghi order vào database.
5. Tạo command AuthorizePayment.
6. Gửi request đến payment provider.
7. Publish OrderPaid event.

### Bài 2: functional core

Một hàm vừa kiểm tra tồn kho, vừa tính discount, vừa gọi email service.

1. Phần nào nên chuyển thành pure function?
2. Phần nào thuộc effect boundary?
3. Đề xuất input/output cho core.

### Bài 3: timeout và retry

Payment request timeout sau khi provider đã nhận request nhưng client chưa nhận response.

1. Vì sao không thể kết luận payment thất bại?
2. Retry phải dùng idempotency key nào?
3. Nếu provider không hỗ trợ idempotency, cần quy trình nào để xác định outcome?

### Bài 4: transactional outbox

Ứng dụng cập nhật order trong database rồi publish event đến broker.

1. Nêu failure window của cách làm hai thao tác riêng.
2. Outbox giải quyết atomicity giữa những dữ liệu nào?
3. Vì sao consumer vẫn cần deduplication?

### Bài 5: ordering và parallelism

Hai command cập nhật cùng account phải theo thứ tự; command của account khác độc lập.

1. Chọn partition key nào?
2. Có cần serialize toàn bộ graph không?
3. Điều gì xảy ra nếu hai worker cùng xử lý một account do mapping không nhất quán?

### Bài 6: cancellation

Caller cancel CompletableFuture sau khi HTTP request đã gửi.

1. Cancellation có bảo đảm server dừng operation không?
2. Cần giữ metadata nào để query/reconcile?
3. Khi nào dùng compensation?

### Bài 7: thiết kế kiểm thử

Một workflow có các bước load order, authorize payment, ghi outbox và publish event.

1. Viết test nào chỉ cần pure function?
2. Viết contract test nào cho payment adapter?
3. Nêu hai điểm failure injection quan trọng.

### Đáp án tham khảo

- **Bài 1:** (1) Pure transformation; (2) Read effect; (3) Pure nếu chỉ dựa trên input; (4) Write effect; (5) Pure command construction; (6) External effect; (7) External publication effect.
- **Bài 2:** Validate tồn kho dựa trên snapshot input, tính discount và quyết định có thể là pure core. Đọc inventory, gọi email là effects. Core nhận order, inventory snapshot, customer policy và trả decision/command cùng lý do.
- **Bài 3:** Request có thể đã được thực hiện dù response mất. Dùng cùng idempotency key của business intent qua mọi retry. Nếu provider không hỗ trợ, query theo provider reference/business key, reconciliation với statement hoặc thiết kế adapter có unique operation record và xử lý unknown outcome thủ công.
- **Bài 4:** DB commit thành công nhưng publish thất bại hoặc publish thành công nhưng DB rollback. Outbox ghi business row và event intent trong cùng transaction. Publisher có thể gửi lại sau crash, nên consumer vẫn phải deduplicate event ID.
- **Bài 5:** Partition theo accountId và tuần tự trong partition. Không cần serialize key khác nhau. Mapping không nhất quán có thể khiến hai worker cập nhật state cùng account cạnh tranh và ghi đè/làm sai thứ tự.
- **Bài 6:** Cancel phía client không chứng minh server dừng operation. Giữ request/idempotency key, correlation ID và provider reference để query. Compensation phù hợp khi effect đã xảy ra và nghiệp vụ định nghĩa được hành động bù.
- **Bài 7:** Pure unit test cho validation/decision/result mapping. Contract test xác minh idempotency key, timeout/error mapping và payload. Failure injection sau provider success trước outbox commit, và sau broker publish trước publisher ack là hai điểm quan trọng.

## Tổng kết

Đặt side effect tại ranh giới dễ kiểm soát giúp dataflow graph có thể tính toán, kiểm thử và retry với semantics rõ ràng. Pure transformation nên nhận input tường minh và chỉ trả output; source, repository, API, payment, database write và publisher được cô lập thành effect node có timeout, concurrency limit và error contract. Retry có thể chạy code nhiều lần, nên effect ghi dữ liệu cần idempotency key, deduplication hoặc transaction. Outbox/inbox giải quyết failure window giữa database và broker; saga/compensation xử lý workflow qua nhiều hệ thống không có transaction chung. Ordering nên giới hạn theo key khi có thể, cancellation không được xem là rollback, và production cần quan sát retry, unknown outcome, effect latency cùng backlog. Khi core và shell được tách rõ, logic nghiệp vụ vẫn dễ kiểm chứng trong khi các tương tác bên ngoài có thể được vận hành và phục hồi có kiểm soát.
