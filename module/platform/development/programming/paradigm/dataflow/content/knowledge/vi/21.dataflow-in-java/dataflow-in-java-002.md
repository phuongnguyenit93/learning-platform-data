# Dữ liệu bất biến và kiểm soát tác dụng phụ giữa các nút

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vai trò của dữ liệu bất biến khi truyền qua các node trong dataflow graph.
- Phân biệt shallow immutability, deep immutability, immutable view và defensive copy trong Java.
- Dùng record, immutable collection và kiểu dữ liệu phù hợp để mô hình hóa message giữa các node.
- Thiết kế pure transformation để nhiều nhánh có thể đọc chung một giá trị mà không tranh chấp.
- Quản lý state của operator bằng ownership, thread confinement hoặc cập nhật state tường minh.
- Hiểu safe publication và các rủi ro khi chia sẻ object mutable qua CompletableFuture hoặc Reactive Streams.
- Đặt database, HTTP, payment và event publication tại effect boundary có hợp đồng rõ.
- Kiểm soát retry, idempotency, ordering, concurrency và cancellation của side effect.
- Kiểm thử tính bất biến, tính xác định và hành vi effect khi có lỗi.
- Hiện thực pipeline Java 17 với immutable records và CompletableFuture.

Trong **Dataflow Programming**, dữ liệu đi từ source qua nhiều operator rồi đến sink. Các operator có thể chạy trên những thread hoặc worker khác nhau; một giá trị có thể được nhiều nhánh đọc đồng thời. Nếu node trước phát ra một object mutable rồi tiếp tục sửa object đó, node sau có thể quan sát dữ liệu thay đổi giữa lúc xử lý. Kết quả phụ thuộc vào lịch chạy, tạo ra race condition khó tái hiện.

Java cung cấp record, final field, immutable collection và các thư viện concurrency để giúp thiết kế message an toàn. Tuy nhiên, một record không tự động làm mọi object bên trong nó bất biến. Một collection không sửa được cũng chưa chắc là bản sao độc lập. Người thiết kế graph cần kiểm soát ownership của dữ liệu, cách truyền qua thread và vị trí thực thi side effect.

Bài học tập trung vào hai nguyên tắc: **truyền giá trị bất biến giữa các node**, và **đặt tác dụng phụ tại boundary có thể kiểm soát**. Khi kết hợp hai nguyên tắc này, các phép biến đổi thuần dễ chạy song song, dễ retry và dễ kiểm thử; những thao tác I/O được gom tại các node có timeout, idempotency và error contract cụ thể.

## 1. Vì sao dữ liệu bất biến quan trọng trong dataflow?

Xét một pipeline xử lý đơn hàng:

```mermaid
flowchart LR
    SRC["Order source"] --> NORMAL["Normalize"]
    NORMAL --> PRICE["Calculate price"]
    NORMAL --> RISK["Risk analysis"]
    NORMAL --> EXPORT["Export details"]
    PRICE --> PAY["Payment boundary"]
    RISK --> DECIDE["Decision"]
    PAY --> SINK["Result sink"]
    DECIDE --> SINK
```

Sau Normalize, ba nhánh cùng đọc một order. Nếu order và danh sách line item là mutable, nhánh Export có thể sửa tên sản phẩm trong khi nhánh Price đang tính tiền. Khi đó, cùng một event đầu vào có thể tạo ra kết quả khác nhau tùy thứ tự thread.

Nếu message bất biến:

- Các nhánh có thể đọc đồng thời mà không cần khóa chỉ để bảo vệ dữ liệu đầu vào.
- Retry một phép biến đổi thuần với cùng message cho cùng kết quả.
- Log, trace và replay dễ đối chiếu vì giá trị không đổi sau khi phát.
- Có thể chia sẻ cùng object reference thay vì copy toàn bộ payload ở mỗi cạnh.
- Ownership giữa producer và consumer rõ hơn.

### 1.1. Immutable message

Một message bất biến không thay đổi sau khi được tạo. Thay đổi nghiệp vụ tạo ra một message mới, có thể giữ liên kết đến message cũ bằng ID hoặc version.

Ví dụ:

```java
record OrderLine(String sku, int quantity, long unitPriceCents) {}

record OrderPlaced(String orderId, String customerId, long version) {}

record OrderPriced(
    String orderId,
    long subtotalCents,
    long taxCents,
    long totalCents,
    long version
) {}
```

Mỗi bước tạo một giá trị mới:

```text
OrderPlaced
    -> OrderValidated
    -> OrderPriced
    -> PaymentAuthorized
```

Không cần sửa OrderPlaced để biến nó thành OrderPriced. Mỗi kiểu biểu diễn một sự kiện hoặc kết quả có ý nghĩa riêng, giúp compiler và người đọc nhận biết trạng thái dữ liệu.

### 1.2. Immutability không đồng nghĩa với không có state

Một operator có thể giữ state như tổng giao dịch theo account hoặc số lượng event trong window. Điều quan trọng là state có ownership rõ và không bị chia sẻ tùy tiện.

Có hai cách phổ biến:

- Operator giữ mutable state nội bộ nhưng chỉ một execution context được phép truy cập (thread confinement).
- Mỗi lần cập nhật tạo state mới và phát state/result mới (functional state transition).

Dữ liệu đi qua cạnh graph vẫn nên bất biến, ngay cả khi operator dùng cấu trúc mutable nội bộ để tối ưu hiệu năng.

## 2. Shallow immutability và deep immutability trong Java

### 2.1. final chỉ cố định tham chiếu

Trường final không cho phép gán tham chiếu khác sau khi constructor hoàn tất, nhưng object được tham chiếu vẫn có thể mutable:

```java
final class Order {
    private final List<String> items;

    Order(List<String> items) {
        this.items = items;
    }

    List<String> items() {
        return items;
    }
}
```

Caller vẫn có thể sửa list ban đầu hoặc sửa list thông qua getter. Trường final không bảo vệ nội dung của list.

### 2.2. Defensive copy khi nhận dữ liệu

Một cách đơn giản là tạo bản sao bất biến ngay khi nhận collection:

```java
import java.util.List;
import java.util.Objects;

record Order(String id, List<String> items) {
    Order {
        Objects.requireNonNull(id);
        items = List.copyOf(items);
    }
}
```

List.copyOf tạo collection không thể sửa qua API của collection và tách cấu trúc collection khỏi list do caller truyền vào. Nếu caller thêm hoặc xóa phần tử khỏi list ban đầu, cấu trúc list trong Order không đổi.

List.copyOf là shallow copy. Nếu phần tử là object mutable, các phần tử đó vẫn có thể bị sửa qua một reference khác. Muốn deep immutability, phần tử cũng phải bất biến hoặc được copy/convert thành kiểu bất biến.

### 2.3. Immutable view không phải snapshot

Collections.unmodifiableList(list) tạo một view không cho người nhận gọi add/remove, nhưng view vẫn phản ánh thay đổi trên list gốc:

```java
var mutable = new java.util.ArrayList<String>();
mutable.add("A");
var view = java.util.Collections.unmodifiableList(mutable);

mutable.add("B");
System.out.println(view); // [A, B]
```

Trong khi đó:

```java
var snapshot = List.copyOf(mutable);
mutable.add("C");
System.out.println(snapshot); // [A, B]
```

Dùng immutable view khi muốn công khai quyền đọc trên một collection do một owner kiểm soát và chấp nhận view phản ánh cập nhật. Dùng copy khi cần snapshot ổn định để truyền qua graph.

### 2.4. Những kiểu Java hữu ích

| Kiểu | Đặc tính | Lưu ý |
| --- | --- | --- |
| Record | Component final, accessor sinh tự động | Không deep-freeze object bên trong |
| String | Bất biến | Phù hợp cho ID và text |
| BigDecimal | Bất biến | Phù hợp cho tiền và số thập phân |
| Instant, LocalDate | Bất biến | Phù hợp cho thời điểm/ngày |
| List.of / List.copyOf | Collection không sửa được | Phần tử vẫn phải bất biến |
| Map.of / Map.copyOf | Map không sửa được | Giá trị bên trong có thể mutable |
| Enum | Hằng số | Phù hợp cho trạng thái hữu hạn |
| UUID | Bất biến | Dùng làm identifier |

Tránh dùng Date, array hoặc collection mutable làm component public nếu không có defensive copy ở cả constructor lẫn accessor.

### 2.5. Array cần copy hai chiều

Array luôn mutable. Nếu buộc phải giữ array, copy khi nhận và khi trả:

```java
final class Payload {
    private final byte[] bytes;

    Payload(byte[] bytes) {
        this.bytes = bytes.clone();
    }

    byte[] bytes() {
        return bytes.clone();
    }
}
```

Với payload lớn, copy liên tục có thể tốn CPU và memory. Một lựa chọn khác là dùng immutable byte buffer abstraction hoặc ownership transfer: producer chuyển quyền sở hữu và cam kết không sửa sau khi publish. Hợp đồng ownership phải được tuân thủ ở mọi caller.

## 3. Records làm message giữa các node

Record là lựa chọn gọn để mô tả message/value object trong Java 17. Compact constructor cho phép validate và defensive copy:

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;

record LineItem(
    String sku,
    int quantity,
    BigDecimal unitPrice
) {
    LineItem {
        Objects.requireNonNull(sku);
        Objects.requireNonNull(unitPrice);
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException("unitPrice cannot be negative");
        }
    }
}

record OrderInput(
    String orderId,
    String customerId,
    List<LineItem> lines
) {
    OrderInput {
        Objects.requireNonNull(orderId);
        Objects.requireNonNull(customerId);
        lines = List.copyOf(lines);
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("order must contain a line");
        }
    }
}
```

LineItem cũng là record và BigDecimal bất biến, nên List.copyOf kết hợp với các phần tử này tạo ra một cấu trúc có thể chia sẻ an toàn trong phạm vi ví dụ.

### 3.1. Validate tại construction boundary

Một message nên ở trạng thái hợp lệ ngay khi được tạo. Nếu message có thể tồn tại ở trạng thái thiếu field hoặc quantity âm, mọi node downstream phải tự kiểm tra và graph dễ có nhiều cách xử lý khác nhau.

Validation ở constructor phù hợp với invariant cấu trúc đơn giản. Quy tắc nghiệp vụ phụ thuộc dữ liệu ngoài hoặc snapshot hiện tại nên được thực hiện ở node validate riêng.

### 3.2. Phân biệt command, event và result

- **Command:** yêu cầu hệ thống thực hiện điều gì, ví dụ AuthorizePayment.
- **Event:** điều đã xảy ra, ví dụ PaymentAuthorized.
- **Result:** kết quả của một phép tính hoặc lời gọi, ví dụ OrderTotal.

Dùng type riêng giúp graph tránh truyền một object chung với nhiều field optional và trạng thái mơ hồ.

### 3.3. Version và correlation ID

Message trong pipeline nên mang ID và version cần thiết:

- Event ID để deduplicate.
- Aggregate/entity ID để partition theo key.
- Version để phát hiện update cũ hoặc stale result.
- Correlation ID để liên kết trace qua nhiều node.
- Source offset/partition nếu cần replay.

Metadata này nên là field bất biến của message, không được lưu trong ThreadLocal rồi giả định các node luôn chạy trên cùng thread.

## 4. Pure operator và tạo giá trị mới

Một pure operator nhận message và trả message mới mà không thay đổi input:

```java
static OrderPriced price(OrderInput order, BigDecimal taxRate) {
    BigDecimal subtotal = order.lines().stream()
        .map(line -> line.unitPrice()
            .multiply(BigDecimal.valueOf(line.quantity())))
        .reduce(BigDecimal.ZERO, BigDecimal::add);

    BigDecimal tax = subtotal.multiply(taxRate)
        .setScale(2, java.math.RoundingMode.HALF_UP);

    return new OrderPriced(
        order.orderId(),
        subtotal,
        tax,
        subtotal.add(tax)
    );
}
```

Input order không bị sửa. Nhiều consumer có thể đọc order đồng thời, còn output OrderPriced là một value mới.

### 4.1. Map và filter không nên giấu I/O

Các operator map/filter thường được kỳ vọng chỉ biến đổi hoặc chọn record:

```java
orders.stream()
    .filter(order -> order.lines().size() > 0)
    .map(order -> price(order, taxRate));
```

Nếu predicate gọi HTTP hoặc map ghi database, mỗi lần graph tính lại có thể tạo side effect. Tách read/write thành node riêng giúp runtime và người vận hành hiểu được nơi có latency, retry và failure.

### 4.2. Tạo bản cập nhật thay vì mutate message

Nếu cần thay đổi một field, tạo record mới:

```java
record CustomerProfile(String customerId, String tier) {}
record EnrichedOrder(OrderInput order, CustomerProfile customer) {}

static EnrichedOrder enrich(
    OrderInput order,
    CustomerProfile customer
) {
    return new EnrichedOrder(order, customer);
}
```

Không thêm customer trực tiếp vào OrderInput bằng setter. Việc tạo type mới thể hiện rõ stage đã hoàn thành enrichment.

### 4.3. Không lạm dụng copy toàn bộ graph

Immutability không yêu cầu copy mọi object ở mỗi cạnh. Nếu object và toàn bộ object con đã bất biến, nhiều node có thể chia sẻ cùng reference an toàn. Copy chỉ cần thiết khi chuyển dữ liệu mutable thành snapshot hoặc khi thay đổi ownership.

Tối ưu dựa trên:

- Kích thước payload.
- Số consumer.
- Chi phí copy/serialization.
- Thời gian sống của object.
- Có thể dùng persistent data structure hoặc immutable buffer hay không.

## 5. Quản lý state của operator

Một operator stateful cần cập nhật state khi nhận record. Có thể dùng state transition tường minh:

\[
(state_{n+1}, output_n)=f(state_n,input_n)
\]

Ví dụ:

```java
record AccountState(long balanceCents, long version) {}
record Deposit(String accountId, long amountCents) {}
record Transition(AccountState state, long newBalanceCents) {}

static Transition applyDeposit(AccountState current, Deposit deposit) {
    long nextBalance = Math.addExact(
        current.balanceCents(),
        deposit.amountCents()
    );
    AccountState next = new AccountState(nextBalance, current.version() + 1);
    return new Transition(next, nextBalance);
}
```

Hàm nhận state cũ và input, trả state mới. Không thay đổi AccountState cũ. Cách này dễ test, replay và so sánh state.

### 5.1. Thread confinement

Trong một số runtime, mỗi keyed partition hoặc subtask có một execution thread sở hữu state. Mutable map nội bộ có thể được dùng nếu chỉ thread owner truy cập và runtime bảo đảm không có callback đồng thời trên cùng state.

Hợp đồng thread confinement cần rõ:

- Ai sở hữu state?
- Callback nào được phép đọc/ghi?
- Có thể gọi operator đồng thời từ nhiều thread không?
- Khi rescale/checkpoint, state được snapshot ở thời điểm nào?
- State có bị chia sẻ qua static field hoặc singleton không?

Nếu không chứng minh được confinement, dùng cấu trúc đồng bộ hoặc thiết kế state transition tường minh.

### 5.2. Concurrent collection không giải quyết mọi race

ConcurrentHashMap bảo vệ một số thao tác map, nhưng không làm cho một chuỗi nghiệp vụ nhiều bước trở thành atomic:

```java
if (!processed.containsKey(eventId)) {
    chargeAccount(accountId, amount);
    processed.put(eventId, true);
}
```

Hai thread có thể cùng vượt qua containsKey rồi cùng charge. Cần một thao tác atomic có semantics phù hợp, transaction, unique constraint hoặc idempotency tại hệ thống đích.

### 5.3. State checkpoint và immutable snapshot

Khi checkpoint state, runtime cần snapshot không bị thay đổi trong lúc ghi. Có thể:

- Chặn operator trong khoảng snapshot.
- Dùng copy-on-write hoặc snapshot structure.
- Dùng immutable state value và thay reference khi update.
- Dùng backend có snapshot consistency.

Chỉ gọi Map.copyOf trên một map đang bị thread khác sửa không tự tạo ra một snapshot nhất quán nếu không có synchronization/ownership phù hợp.

## 6. Safe publication và Java Memory Model

Một object có thể bất biến nhưng vẫn cần được publish đúng cách. Java Memory Model quy định quan hệ happens-before để một thread nhìn thấy dữ liệu được thread khác khởi tạo.

Các cơ chế như:

- Gán object vào final field trong constructor đúng cách.
- Đưa task qua ExecutorService.
- Hoàn tất CompletableFuture và lấy kết quả qua Future/CompletionStage.
- Dùng volatile, synchronized hoặc concurrent collection phù hợp.

có thể tạo đường truyền an toàn giữa các thread theo hợp đồng Java.

### 6.1. Không mutate sau khi publish

Ví dụ nguy hiểm:

```java
var values = new java.util.ArrayList<Integer>();
values.add(1);
publisher.submit(values);
values.add(2); // Consumer có thể nhìn thấy thay đổi này
```

Consumer có thể đọc list trước hoặc sau khi phần tử 2 được thêm, tùy lịch chạy. Hãy copy thành List.copyOf trước khi publish, hoặc chuyển ownership và không sửa nữa.

### 6.2. CompletableFuture không biến object mutable thành immutable

CompletableFuture giúp truyền kết quả giữa các bước bất đồng bộ. Nó không bảo vệ object khỏi việc caller khác sửa:

```java
var list = new java.util.ArrayList<String>();
var future = CompletableFuture.completedFuture(list);
list.add("changed");
```

Future đã hoàn tất nhưng object bên trong vẫn mutable. Hãy hoàn tất future bằng immutable message hoặc bản snapshot có ownership rõ.

### 6.3. Tránh shared mutable accumulator

Không dùng một ArrayList hoặc HashMap chung cho nhiều callback chạy song song nếu không có synchronization. Ưu tiên:

- Mỗi task tạo accumulator riêng rồi merge.
- Partition state theo key và confinement.
- Dùng immutable result để hợp nhất.
- Dùng concurrent data structure khi semantics của thao tác phù hợp.

## 7. Kiểm soát side effect tại boundary

Pure operator không nên tự gọi database, payment provider hoặc message broker. Đặt side effect ở node riêng để kiểm soát:

- Input command và output result.
- Timeout/deadline.
- Retryable, permanent và unknown outcome.
- Idempotency key.
- Concurrency/rate limit.
- Transaction/commit.
- Telemetry và audit.

```mermaid
flowchart TD
    SRC["Source adapter"] --> VALIDATE["Pure validation"]
    VALIDATE --> CALC["Pure calculation"]
    CALC --> COMMAND["Immutable command"]
    COMMAND --> EFFECT["Effect boundary"]
    EFFECT --> RESULT["Immutable effect result"]
    RESULT --> MAP["Pure result mapping"]
    MAP --> SINK["Output adapter"]
```

### 7.1. Command bất biến

Một command có thể là record:

```java
record AuthorizePayment(
    String idempotencyKey,
    String orderId,
    java.math.BigDecimal amount
) {}
```

Command được tạo từ pure core. Effect adapter nhận command và gọi provider. Retry của cùng business intent phải dùng lại cùng idempotency key.

### 7.2. Error là dữ liệu có cấu trúc

Không nên biến mọi lỗi thành null hoặc giá trị mặc định. Có thể mô hình hóa:

| Loại kết quả | Ý nghĩa | Hành động thường gặp |
| --- | --- | --- |
| Success | Effect hoàn tất | Phát result tiếp |
| Retryable failure | Lỗi tạm thời, chưa có kết quả cuối | Retry có giới hạn/backoff |
| Permanent failure | Input hoặc nghiệp vụ không hợp lệ | Đưa sang error branch |
| Unknown outcome | Request có thể đã được thực hiện | Query/reconcile bằng idempotency key |

Timeout của HTTP write không chứng minh server chưa thực hiện request. Nếu retry, phải giữ key ổn định hoặc xác minh outcome trước.

### 7.3. Outbox và idempotent consumer

Nếu cập nhật database rồi publish event, hai thao tác riêng có thể lệch nhau khi crash. Transactional outbox ghi business state và event intent trong cùng database transaction. Publisher gửi event sau commit; consumer deduplicate bằng event ID.

Message truyền giữa node nên chứa event ID bất biến. Consumer lưu ID đã xử lý cùng business update trong một transaction để event giao lại không tạo side effect lần nữa.

### 7.4. Cancellation không rollback effect

Cancel CompletableFuture hoặc subscription không bảo đảm HTTP server, database hay payment provider dừng thao tác đã nhận. Workflow cần lưu correlation/idempotency key, phân biệt cancel trước và sau khi gửi request, và có reconciliation hoặc compensation khi outcome chưa rõ.

## 8. CompletableFuture: truyền immutable value giữa các bước

CompletableFuture phù hợp để mô hình hóa chuỗi hoặc nhánh computation bất đồng bộ. Dùng executor phù hợp cho từng loại công việc:

- CPU-bound transformation dùng executor có số thread gần với năng lực CPU.
- Blocking I/O dùng executor riêng có giới hạn.
- Không mặc định đưa blocking database/HTTP call vào common ForkJoinPool.

### 8.1. thenApply và thenCompose

- thenApply biến đổi giá trị đồng bộ trong continuation.
- thenCompose nối một bước trả về CompletionStage khác, tránh tạo CompletionStage lồng nhau.
- thenCombine kết hợp kết quả của hai stage độc lập.
- allOf chờ nhiều future hoàn tất nhưng không tự thu thập kết quả typed.

Ví dụ hai nhánh đọc độc lập có thể chạy song song rồi kết hợp thành immutable record:

```java
record Enrichment(String customerTier, int riskScore) {}

CompletableFuture<Enrichment> combined =
    customerFuture.thenCombine(
        riskFuture,
        (customer, risk) -> new Enrichment(customer.tier(), risk.score())
    );
```

Các object customer và risk cần bất biến hoặc được chuyển thành snapshot trước khi kết hợp.

### 8.2. Executor và backpressure

CompletableFuture không cung cấp backpressure cho một stream không giới hạn. Nếu source tạo future nhanh hơn tốc độ I/O, số task pending có thể tăng và chiếm memory.

Cần giới hạn:

- Số request đang in-flight.
- Kích thước queue.
- Số connection.
- Tốc độ phát từ source.
- Thời gian chờ tối đa.

Có thể dùng semaphore, bounded ThreadPoolExecutor hoặc một stream API có demand/backpressure. Không tạo một future cho mọi record vô hạn rồi hy vọng executor tự cân bằng.

## 9. Reactive Streams và immutable message

Reactive Streams chuẩn hóa giao thức Publisher, Subscriber, Subscription và demand. Java có Flow API từ Java 9; các thư viện như Reactor hoặc RxJava cung cấp thêm operator composition.

Khi một publisher phát message:

- Subscriber không nên sửa message nhận được.
- Publisher không được tiếp tục mutate object sau onNext.
- Nhiều subscriber có thể cùng nhận reference tới một object; immutable message giúp chia sẻ an toàn.
- Backpressure điều khiển số phần tử subscriber sẵn sàng nhận, nhưng không làm object mutable trở nên thread-safe.

### 9.1. Side effect trong stream operator

Các phép map/filter nên tập trung vào transformation. Nếu gọi API trong map, số lần gọi có thể thay đổi khi retry/resubscribe hoặc khi operator được chạy lại.

Đặt effect trong flatMap/concatMap hoặc adapter tương ứng tùy semantics:

- flatMap thường cho phép nhiều effect đồng thời.
- concatMap giữ thứ tự bằng cách xử lý inner publisher tuần tự.
- Các operator giới hạn concurrency có thể cân bằng throughput và quota.

Tên và semantics cụ thể phụ thuộc thư viện. Phải kiểm tra hành vi retry, cancellation và ordering của operator đang dùng.

### 9.2. Backpressure không phải retry

Backpressure điều tiết tốc độ producer theo demand của consumer. Retry thực hiện lại một operation khi lỗi theo policy. Hai cơ chế giải quyết vấn đề khác nhau:

- Backpressure ngăn queue tăng không giới hạn khi downstream chậm.
- Retry phục hồi lỗi tạm thời, nhưng có thể làm tải tăng nếu không có backoff/jitter.

Retry storm có thể làm downstream chậm hơn và tạo vòng lặp backpressure. Cần phối hợp retry budget với concurrency limit và deadline.

## 10. Java 17: immutable messages và effect boundary với CompletableFuture

Ví dụ sau mô phỏng pipeline xử lý order:

1. Nhận OrderInput bất biến.
2. Tính subtotal, tax và total bằng pure transformation.
3. Tạo ChargeCommand bất biến.
4. Gọi PaymentPort tại effect boundary với idempotency key.
5. Tạo OrderPaid event bất biến.
6. Publish event qua sink adapter có deduplication.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ImmutableDataflowDemo {
    record LineItem(String sku, int quantity, BigDecimal unitPrice) {
        LineItem {
            Objects.requireNonNull(sku);
            Objects.requireNonNull(unitPrice);
            if (quantity <= 0 || unitPrice.signum() < 0) {
                throw new IllegalArgumentException("Invalid line item");
            }
        }
    }

    record OrderInput(String orderId, List<LineItem> lines) {
        OrderInput {
            Objects.requireNonNull(orderId);
            lines = List.copyOf(lines);
            if (lines.isEmpty()) {
                throw new IllegalArgumentException("Order must not be empty");
            }
        }
    }

    record TaxPolicy(BigDecimal rate) {
        TaxPolicy {
            Objects.requireNonNull(rate);
            if (rate.signum() < 0 || rate.compareTo(BigDecimal.ONE) > 0) {
                throw new IllegalArgumentException("Invalid tax rate");
            }
        }
    }

    record OrderSummary(
        String orderId,
        BigDecimal subtotal,
        BigDecimal tax,
        BigDecimal total
    ) {}

    record ChargeCommand(
        String idempotencyKey,
        String orderId,
        BigDecimal amount
    ) {}

    record PaymentResult(String paymentId, boolean approved) {}

    record OrderPaid(
        String eventId,
        String orderId,
        BigDecimal amount,
        String paymentId
    ) {}

    interface PaymentPort {
        PaymentResult authorize(ChargeCommand command);
    }

    interface OrderEventSink {
        void publish(OrderPaid event);
    }

    // Pure transformation: input is immutable and no external state is changed.
    static OrderSummary summarize(OrderInput order, TaxPolicy policy) {
        BigDecimal subtotal = order.lines().stream()
            .map(line -> line.unitPrice()
                .multiply(BigDecimal.valueOf(line.quantity())))
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        BigDecimal tax = subtotal.multiply(policy.rate())
            .setScale(2, RoundingMode.HALF_UP);

        return new OrderSummary(
            order.orderId(),
            subtotal,
            tax,
            subtotal.add(tax)
        );
    }

    // Pure command construction. The key is stable for this business intent/version.
    static ChargeCommand toCommand(OrderSummary summary) {
        String key = "payment:" + summary.orderId() + ":v1";
        return new ChargeCommand(key, summary.orderId(), summary.total());
    }

    static CompletableFuture<OrderPaid> process(
        OrderInput order,
        TaxPolicy policy,
        PaymentPort payment,
        OrderEventSink eventSink,
        Executor cpuExecutor,
        Executor ioExecutor
    ) {
        return CompletableFuture
            .supplyAsync(() -> summarize(order, policy), cpuExecutor)
            .thenApply(ImmutableDataflowDemo::toCommand)
            .thenCompose(command ->
                CompletableFuture
                    .supplyAsync(() -> payment.authorize(command), ioExecutor)
                    .thenApply(result -> {
                        if (!result.approved()) {
                            throw new CompletionException(
                                new IllegalStateException("Payment declined")
                            );
                        }
                        String eventId = "order-paid:" + command.orderId() + ":v1";
                        return new OrderPaid(
                            eventId,
                            command.orderId(),
                            command.amount(),
                            result.paymentId()
                        );
                    })
            )
            .thenApplyAsync(event -> {
                eventSink.publish(event);
                return event;
            }, ioExecutor);
    }

    public static void main(String[] args) {
        ExecutorService cpuExecutor = Executors.newFixedThreadPool(2);
        ExecutorService ioExecutor = Executors.newFixedThreadPool(4);

        try {
            var mutableLines = new ArrayList<LineItem>();
            mutableLines.add(
                new LineItem("BOOK-01", 2, new BigDecimal("12.50"))
            );
            mutableLines.add(
                new LineItem("PEN-02", 1, new BigDecimal("2.50"))
            );

            // Constructor snapshots the list; later mutation of mutableLines is isolated.
            OrderInput order = new OrderInput("order-482", mutableLines);
            mutableLines.clear();

            TaxPolicy policy = new TaxPolicy(new BigDecimal("0.10"));
            Map<String, PaymentResult> payments = new ConcurrentHashMap<>();
            Set<String> publishedEventIds = ConcurrentHashMap.newKeySet();

            // Demo adapter: production must persist idempotency results durably.
            PaymentPort payment = command ->
                payments.computeIfAbsent(
                    command.idempotencyKey(),
                    key -> new PaymentResult("pay-" + key, true)
                );

            // Demo sink: production needs durable atomic deduplication/outbox semantics.
            OrderEventSink eventSink =
                event -> publishedEventIds.add(event.eventId());

            OrderPaid result = process(
                order,
                policy,
                payment,
                eventSink,
                cpuExecutor,
                ioExecutor
            ).join();

            System.out.println("Order = " + result.orderId());
            System.out.println("Amount = " + result.amount());
            System.out.println("Payment records = " + payments.size());
            System.out.println("Published events = " + publishedEventIds.size());
        } finally {
            cpuExecutor.shutdown();
            ioExecutor.shutdown();
        }
    }
}
```

Chạy với JDK 17 trở lên:

```bash
javac ImmutableDataflowDemo.java
java ImmutableDataflowDemo
```

Kết quả chính:

```text
Order = order-482
Amount = 30.25
Payment records = 1
Published events = 1
```

Trong ví dụ:

- OrderInput chụp snapshot list bằng List.copyOf.
- LineItem, TaxPolicy, OrderSummary, ChargeCommand, PaymentResult và OrderPaid là immutable records; BigDecimal cũng bất biến.
- summarize và toCommand là pure transformation.
- PaymentPort và OrderEventSink là effect boundary.
- CPU transformation và blocking I/O dùng executor riêng.
- Payment key và event ID ổn định cho business intent trong ví dụ.

**Giới hạn:** map và set trong main chỉ mô phỏng idempotency trong một JVM, không thay thế database transaction hoặc provider idempotency bền vững. Event production nên được ghi bằng transactional outbox; payment adapter cần lưu kết quả theo idempotency key và xử lý unknown outcome. Ví dụ không triển khai retry, timeout, rate limit hoặc checkpoint.

## 11. Kiểm thử dữ liệu bất biến và effect boundary

### 11.1. Kiểm thử defensive copy

Tạo collection mutable, truyền vào message, sau đó sửa collection gốc. Message phải giữ nguyên cấu trúc snapshot.

### 11.2. Kiểm thử deep immutability

Nếu record chứa nested object, kiểm tra nested object cũng không thể bị sửa từ reference bên ngoài. List.copyOf không bảo vệ phần tử mutable.

### 11.3. Kiểm thử pure transformation

Với cùng input và policy, gọi summarize nhiều lần phải cho kết quả bằng nhau. Kiểm tra rounding, overflow, input biên và invariant.

### 11.4. Kiểm thử concurrency

Gửi cùng immutable message đến nhiều worker và xác minh output ổn định. Nếu có stateful operator, kiểm tra ownership/thread confinement và cập nhật đồng thời.

### 11.5. Kiểm thử effect

- Gọi lại cùng command với cùng idempotency key.
- Mô phỏng timeout sau khi provider đã thực hiện request.
- Gửi duplicate event đến consumer.
- Làm lỗi outbox publisher sau publish nhưng trước acknowledgement.
- Hủy workflow sau khi effect đã gửi.

Xác minh số side effect quan sát được, trạng thái cuối và khả năng query/reconcile. Unit test của pure core không thể thay thế integration/failure-injection test ở boundary.

## 12. Quan sát vận hành

Các metric hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| messages_in_total / messages_out_total | Lưu lượng record qua node |
| operator_processing_duration | Thời gian xử lý transformation |
| effect_duration_seconds | Latency của API/database effect |
| effect_failures_total | Số lỗi theo loại effect |
| effect_retry_total | Số lần retry |
| effect_inflight | Số request đang chạy |
| effect_queue_depth | Backlog trước effect boundary |
| backpressured_time_ratio | Thời gian node bị downstream chặn |
| idempotency_replays_total | Số request được trả lại kết quả cũ |
| unknown_outcome_total | Số operation chưa xác định kết quả |
| duplicate_events_total | Số event duplicate được phát hiện |
| allocation_bytes | Áp lực cấp phát object/copy |

Đây là tên metric gợi ý; tên thực tế tùy runtime. Không dùng order ID, customer ID, event ID hoặc idempotency key làm metric label có cardinality cao. Dùng trace/log có kiểm soát để điều tra từng request.

### 12.1. Dấu hiệu cần điều tra

- Allocation tăng mạnh sau khi thêm defensive copy: kiểm tra kích thước payload và có thể dùng immutable value chia sẻ.
- Một node có latency cao nhưng pure CPU thấp: kiểm tra I/O ẩn hoặc blocking call.
- Retry tăng cùng effect queue depth: kiểm tra timeout, downstream capacity và backoff.
- Duplicate effect sau restart: kiểm tra idempotency key, transaction và checkpoint/offset coordination.
- Kết quả khác nhau giữa các lần replay: tìm mutable shared state, hidden dependency, clock/random hoặc ordering không xác định.

## 13. Lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng record nhưng component là ArrayList mutable | Consumer có thể sửa dữ liệu chung | Defensive copy và dùng phần tử bất biến |
| Chỉ dùng final reference | Nội dung object vẫn có thể thay đổi | Phân biệt shallow và deep immutability |
| Dùng unmodifiable view như snapshot | Thay đổi list gốc vẫn xuất hiện | Dùng List.copyOf khi cần snapshot |
| Publish object rồi tiếp tục mutate | Race giữa producer và consumer | Không mutate sau publish hoặc chuyển ownership |
| Chia sẻ HashMap/ArrayList giữa callback | Data race hoặc corruption | Thread confinement, immutable state hoặc synchronization |
| Cho rằng ConcurrentHashMap làm transaction atomic | Chuỗi check-then-act vẫn race | Dùng atomic API, transaction hoặc unique constraint |
| Gọi HTTP trong map/filter | Retry/replay có thể gọi API lặp | Tách effect boundary |
| Dùng common pool cho blocking I/O | CPU task bị starvation | Executor I/O riêng, bounded concurrency |
| Tạo future không giới hạn | Pending task và memory tăng | Giới hạn in-flight và queue |
| Cancel future rồi giả định request bị rollback | External effect vẫn có thể hoàn tất | Idempotency, query/reconciliation hoặc compensation |
| Copy mọi object ở mọi cạnh | Allocation và GC tăng | Chia sẻ immutable object, copy đúng ownership boundary |
| Dùng mutable static accumulator | Kết quả phụ thuộc lịch chạy | State theo subtask/key hoặc transition tường minh |

## 14. Quy trình thiết kế node Java an toàn

1. **Xác định message:** tạo record/type riêng cho input, command, event và result.
2. **Chọn component bất biến:** ưu tiên String, BigDecimal, Instant, enum và immutable value object.
3. **Copy collection đầu vào:** dùng List.copyOf/Map.copyOf khi cần snapshot; kiểm tra phần tử có mutable không.
4. **Kiểm tra array/nested object:** copy hoặc chuyển thành immutable representation.
5. **Tách pure operator:** validate, map, filter, calculation và decision chỉ dùng input tường minh.
6. **Xác định ownership:** object được chia sẻ, chuyển giao hay chỉ dùng nội bộ một thread?
7. **Quản lý state:** dùng thread confinement hoặc state transition có version rõ.
8. **Thiết lập safe publication:** truyền qua executor/future/queue theo cơ chế concurrency có hợp đồng.
9. **Đặt effect boundary:** source, repository, HTTP, payment, database write và sink.
10. **Thiết kế retry/idempotency:** key ổn định, error taxonomy, timeout, backoff và unknown outcome.
11. **Giới hạn concurrency:** executor riêng, bounded queue và backpressure.
12. **Kiểm thử:** defensive copy, replay, race, duplicate, cancellation và failure injection.
13. **Quan sát:** allocation, latency, queue, retry, duplicate và backpressure theo node.

## 15. Bài tập thực hành

### Bài 1: shallow hay deep immutable?

Một record chứa String orderId và List<MutableLine>. Constructor dùng List.copyOf.

1. Cấu trúc list có thể bị add/remove qua accessor không?
2. MutableLine có thể bị sửa từ reference bên ngoài không?
3. Cần thay đổi gì để message deep immutable?

### Bài 2: unmodifiable view hay snapshot?

Một operator tạo Collections.unmodifiableList từ ArrayList rồi phát cho hai nhánh. Producer tiếp tục thêm phần tử vào ArrayList.

1. Hai nhánh có thể nhìn thấy phần tử mới không?
2. Dùng API nào để phát snapshot?
3. Khi nào immutable view vẫn phù hợp?

### Bài 3: pure transformation

Một map operator tính tổng tiền và gọi HTTP để lấy tỷ giá.

1. Phần nào là pure transformation?
2. Phần nào là read effect boundary?
3. Nếu retry map operator, điều gì có thể xảy ra?

### Bài 4: ownership và concurrency

Một ArrayList được đưa vào CompletableFuture rồi producer tiếp tục sửa list.

1. Vì sao CompletableFuture không ngăn race?
2. Đưa bản snapshot vào future như thế nào?
3. Nếu payload rất lớn, có cách nào tránh copy mà vẫn an toàn?

### Bài 5: stateful operator

Một operator cập nhật balance theo accountId bằng HashMap dùng chung cho nhiều thread.

1. Nêu rủi ro khi hai record cùng account đến đồng thời.
2. Đề xuất thread confinement hoặc state transition.
3. Vì sao ConcurrentHashMap chưa chắc đủ?

### Bài 6: retry và side effect

Payment provider đã charge nhưng response timeout. Workflow retry command.

1. Command cần mang field nào để retry an toàn?
2. Vì sao key phải giữ nguyên qua retry?
3. Nếu provider không hỗ trợ idempotency, cần xử lý unknown outcome ra sao?

### Bài 7: Reactive Streams

Một publisher phát cùng một record mutable đến ba subscriber.

1. Vì sao subscriber thứ nhất sửa record có thể ảnh hưởng subscriber khác?
2. Backpressure có giải quyết vấn đề mutation không?
3. Nên thiết kế message và effect operator như thế nào?

### Đáp án tham khảo

- **Bài 1:** List.copyOf ngăn thay đổi cấu trúc qua list trả về và tách khỏi list gốc, nhưng MutableLine vẫn có thể bị sửa. Chuyển phần tử thành immutable record/value object hoặc deep-copy thành immutable representation.
- **Bài 2:** Có, unmodifiable view vẫn phản ánh thay đổi trên list gốc. Dùng List.copyOf để phát snapshot. View phù hợp khi owner kiểm soát mutation và consumer chỉ cần quyền đọc dữ liệu hiện hành.
- **Bài 3:** Tính tổng từ input đã có là pure. Lấy tỷ giá HTTP là read effect. Retry có thể gọi HTTP nhiều lần và nhận tỷ giá khác, làm kết quả không xác định; tách lookup, gắn rate/version vào message rồi tính thuần.
- **Bài 4:** Future truyền reference, không đóng băng object. Dùng List.copyOf trước khi submit. Với payload lớn, chuyển ownership và cam kết không mutate, dùng immutable buffer hoặc shared immutable storage.
- **Bài 5:** Hai thread có thể đọc cùng balance rồi ghi đè kết quả, gây mất update. Partition theo account và confinement một owner, hoặc dùng state transition/atomic transaction. ConcurrentHashMap chỉ bảo vệ thao tác map, không tự làm chuỗi read-modify-write nghiệp vụ atomic.
- **Bài 6:** Command cần idempotency key ổn định, order ID, amount và correlation/reference. Cùng key giúp provider trả lại kết quả cũ thay vì charge lần nữa. Nếu provider không hỗ trợ, query theo business/provider reference, reconcile và không tạo operation mới cho đến khi xác định outcome.
- **Bài 7:** Ba subscriber có thể cùng tham chiếu một object; mutation của một subscriber ảnh hưởng subscriber khác. Backpressure chỉ điều tiết demand, không bảo vệ object. Phát immutable message, không mutate sau onNext và đặt I/O trong effect operator có concurrency/retry policy rõ.

## Tổng kết

Dữ liệu bất biến giúp các node Java chia sẻ message an toàn, dễ replay và ít phụ thuộc lịch chạy. Record và final field hữu ích nhưng không bảo đảm deep immutability; cần defensive copy cho collection/array và kiểm tra các object lồng bên trong. List.copyOf tạo snapshot cấu trúc, còn unmodifiable view vẫn phản ánh thay đổi ở nguồn. Pure transformation nên tạo value mới và không giấu I/O. Stateful operator cần ownership/thread confinement hoặc state transition rõ; safe publication không làm object mutable trở nên bất biến. Side effect nên nằm ở source, repository, payment, database và sink boundary với timeout, retry, idempotency và transaction. CompletableFuture/Reactive Streams hỗ trợ truyền kết quả bất đồng bộ và điều tiết luồng, nhưng không tự giải quyết mutation, duplicate hay rollback. Thiết kế message bất biến cùng effect contract rõ ràng giúp dataflow Java dễ kiểm thử, mở rộng và phục hồi hơn.
