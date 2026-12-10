# Triển khai use case tạo đơn với input port, repository port và payment gateway

Bài thực hành này xây dựng luồng tạo đơn hàng theo Clean Architecture. HTTP controller nhận yêu cầu và gọi **input port**; use case điều phối quy tắc tạo đơn; **repository port** lưu trạng thái đơn; **payment gateway port** yêu cầu cổng thanh toán xác thực khoản tiền. Các interface được khai báo ở phía ứng dụng, còn adapter HTTP, database và nhà cung cấp thanh toán nằm ở phía ngoài.

Luồng minh họa sử dụng trạng thái `PENDING_PAYMENT` trước khi gọi gateway. Cách này giúp xử lý timeout hoặc tiến trình dừng sau khi gateway đã chấp thuận nhưng trước khi trạng thái cuối được lưu: lần thử lại dùng cùng idempotency key để lấy lại kết quả thanh toán và hoàn tất đơn. Gọi gateway và ghi database không tạo thành một transaction phân tán nguyên tử; hệ thống cần lưu trạng thái chờ, retry và đối soát.

## 1. Xác định hợp đồng và luồng xử lý

Input port mô tả hành động mà actor có thể yêu cầu. Repository port và payment gateway port mô tả những gì use case cần từ hạ tầng.

| Thành phần | Trách nhiệm | Không phụ thuộc vào |
| --- | --- | --- |
| `CreateOrderUseCase` | Nhận command và trả kết quả tạo đơn | HTTP, SQL, SDK thanh toán |
| `OrderRepository` | Tìm đơn theo idempotency key và lưu trạng thái | ORM hoặc schema cụ thể |
| `PaymentGateway` | Yêu cầu authorize khoản tiền bằng idempotency key | HTTP client cụ thể hoặc SDK nhà cung cấp |
| HTTP controller | Ánh xạ request/response và gọi input port | Cách gateway lưu dữ liệu |
| Repository adapter | Ánh xạ domain object với database | Chính sách nghiệp vụ |
| Payment adapter | Chuyển payment request thành giao thức của nhà cung cấp | Entity hoặc ORM |

```mermaid
sequenceDiagram
    participant C as HTTP Controller
    participant U as CreateOrderUseCase
    participant R as OrderRepository
    participant P as PaymentGateway
    C->>U: execute(command)
    U->>R: findByIdempotencyKey(key)
    alt Chưa có đơn
        U->>R: save(PENDING_PAYMENT)
    end
    alt Đơn còn PENDING_PAYMENT
        U->>P: authorize(amount, key)
        P-->>U: APPROVED hoặc DECLINED
        U->>R: save(PAID hoặc PAYMENT_REJECTED)
    end
    U-->>C: CreateOrderResult
```

Idempotency key được tạo ở client hoặc inbound adapter và giữ nguyên cho mọi lần retry của cùng một yêu cầu tạo đơn. Nó không phải order ID; repository bảo đảm một key chỉ gắn với một đơn. Nên lưu thêm fingerprint của payload đã chuẩn hóa: nếu client gửi lại cùng key nhưng thay đổi khách hàng, dòng hàng hoặc số tiền, adapter phải từ chối xung đột thay vì trả nhầm kết quả của yêu cầu trước.

## 2. Tạo mô hình domain và các kiểu dữ liệu

Domain giữ các invariant của đơn hàng. Ví dụ này yêu cầu đơn có ít nhất một dòng hàng, số lượng và đơn giá dương, các dòng dùng cùng loại tiền tệ.

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

record Money(BigDecimal amount, String currency) {
    Money {
        Objects.requireNonNull(amount);
        if (amount.signum() < 0) throw new IllegalArgumentException("Số tiền không hợp lệ");
        if (currency == null || currency.isBlank()) {
            throw new IllegalArgumentException("Thiếu loại tiền tệ");
        }
    }

    Money plus(Money other) {
        if (!currency.equals(other.currency())) {
            throw new IllegalArgumentException("Không thể cộng khác loại tiền");
        }
        return new Money(amount.add(other.amount()), currency);
    }

    Money times(int quantity) {
        return new Money(amount.multiply(BigDecimal.valueOf(quantity)), currency);
    }
}

record OrderLine(String sku, int quantity, Money unitPrice) {
    OrderLine {
        if (sku == null || sku.isBlank()) throw new IllegalArgumentException("Thiếu SKU");
        if (quantity <= 0) throw new IllegalArgumentException("Số lượng phải lớn hơn 0");
        Objects.requireNonNull(unitPrice);
        if (unitPrice.amount().signum() <= 0) {
            throw new IllegalArgumentException("Đơn giá phải lớn hơn 0");
        }
    }

    Money subtotal() { return unitPrice.times(quantity); }
}

enum OrderStatus { PENDING_PAYMENT, PAID, PAYMENT_REJECTED }

final class Order {
    private final UUID id;
    private final String customerId;
    private final List<OrderLine> lines;
    private final Money total;
    private final OrderStatus status;
    private final String paymentReference;
    private final String rejectionReason;

    private Order(UUID id, String customerId, List<OrderLine> lines, Money total,
                  OrderStatus status, String paymentReference, String rejectionReason) {
        this.id = id;
        this.customerId = customerId;
        this.lines = List.copyOf(lines);
        this.total = total;
        this.status = status;
        this.paymentReference = paymentReference;
        this.rejectionReason = rejectionReason;
    }

    static Order pending(String customerId, List<OrderLine> lines) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("Thiếu khách hàng");
        }
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException("Đơn hàng phải có ít nhất một dòng");
        }
        String currency = lines.get(0).unitPrice().currency();
        Money total = new Money(BigDecimal.ZERO, currency);
        for (OrderLine line : lines) {
            if (!currency.equals(line.unitPrice().currency())) {
                throw new IllegalArgumentException("Các dòng hàng phải cùng loại tiền tệ");
            }
            total = total.plus(line.subtotal());
        }
        return new Order(UUID.randomUUID(), customerId, lines, total,
            OrderStatus.PENDING_PAYMENT, null, null);
    }

    Order paid(String reference) {
        requirePending();
        if (reference == null || reference.isBlank()) {
            throw new IllegalArgumentException("Thiếu mã thanh toán");
        }
        return new Order(id, customerId, lines, total,
            OrderStatus.PAID, reference, null);
    }

    Order paymentRejected(String reason) {
        requirePending();
        return new Order(id, customerId, lines, total,
            OrderStatus.PAYMENT_REJECTED, null, reason);
    }

    private void requirePending() {
        if (status != OrderStatus.PENDING_PAYMENT) {
            throw new IllegalStateException("Đơn không còn chờ thanh toán");
        }
    }

    UUID id() { return id; }
    String customerId() { return customerId; }
    List<OrderLine> lines() { return lines; }
    Money total() { return total; }
    OrderStatus status() { return status; }
    String paymentReference() { return paymentReference; }
    String rejectionReason() { return rejectionReason; }
}
```

Các chuyển trạng thái trả về object mới để tránh thay đổi object đã lưu trong bộ nhớ khi lần ghi trạng thái cuối thất bại. Trong ứng dụng thực, domain có thể dùng mã từ chối đã chuẩn hóa thay vì lưu thông điệp thô từ nhà cung cấp thanh toán.

## 3. Khai báo input port và output port

Command là dữ liệu đầu vào của use case, không phải HTTP request. Adapter có thể ánh xạ JSON, CLI hoặc message thành cùng command.

```java
import java.util.List;
import java.util.Optional;
import java.util.UUID;

record CreateOrderLine(String sku, int quantity, Money unitPrice) {}
record CreateOrderCommand(
    String customerId,
    List<CreateOrderLine> lines,
    String idempotencyKey
) {
    CreateOrderCommand {
        lines = lines == null ? List.of() : List.copyOf(lines);
    }
}

record CreateOrderResult(
    UUID orderId,
    OrderStatus status,
    Money total,
    String paymentReference
) {}

interface CreateOrderUseCase {
    CreateOrderResult execute(CreateOrderCommand command);
}

interface OrderRepository {
    Optional<Order> findByIdempotencyKey(String key);
    void save(String idempotencyKey, Order order);
}

enum PaymentDecision { APPROVED, DECLINED }
record PaymentRequest(UUID orderId, String customerId, Money amount, String idempotencyKey) {}
record PaymentAuthorization(PaymentDecision decision, String reference, String reason) {}

interface PaymentGateway {
    PaymentAuthorization authorize(PaymentRequest request);
}
```

`OrderRepository` và `PaymentGateway` là output port: chúng thuộc hợp đồng mà ứng dụng cần. Implementation của chúng nằm ở adapter layer. Payment gateway ở đây thực hiện authorize; capture hoặc settlement có thể là bước khác tùy nghiệp vụ và hợp đồng nhà cung cấp.

## 4. Viết use case điều phối tạo đơn

Use case lưu đơn ở trạng thái chờ trước khi gọi cổng thanh toán. Khi gateway trả kết quả xác định, use case lưu trạng thái cuối. Nếu lời gọi gateway timeout hoặc kết nối bị ngắt, đơn vẫn ở `PENDING_PAYMENT`; lần retry tiếp tục dùng cùng idempotency key.

```java
final class CreateOrderService implements CreateOrderUseCase {
    private final OrderRepository orders;
    private final PaymentGateway payments;

    CreateOrderService(OrderRepository orders, PaymentGateway payments) {
        this.orders = orders;
        this.payments = payments;
    }

    @Override
    public CreateOrderResult execute(CreateOrderCommand command) {
        if (command.idempotencyKey() == null || command.idempotencyKey().isBlank()) {
            throw new IllegalArgumentException("Thiếu idempotency key");
        }

        Order order = orders.findByIdempotencyKey(command.idempotencyKey())
            .orElseGet(() -> {
                List<OrderLine> lines = command.lines().stream()
                    .map(line -> new OrderLine(line.sku(), line.quantity(), line.unitPrice()))
                    .toList();
                Order pending = Order.pending(command.customerId(), lines);
                orders.save(command.idempotencyKey(), pending);
                return pending;
            });

        if (order.status() == OrderStatus.PENDING_PAYMENT) {
            PaymentAuthorization authorization = payments.authorize(
                new PaymentRequest(order.id(), order.customerId(), order.total(),
                    command.idempotencyKey())
            );

            Order completed = authorization.decision() == PaymentDecision.APPROVED
                ? order.paid(authorization.reference())
                : order.paymentRejected(authorization.reason());

            orders.save(command.idempotencyKey(), completed);
            order = completed;
        }

        return new CreateOrderResult(
            order.id(), order.status(), order.total(), order.paymentReference()
        );
    }
}
```

Nếu đơn đã `PAID` hoặc `PAYMENT_REJECTED`, retry cùng key trả lại kết quả đã lưu và không gọi gateway lần nữa. Nếu đơn còn `PENDING_PAYMENT`, use case gọi lại gateway với cùng key. Gateway phải hỗ trợ idempotency hoặc tra cứu kết quả theo key để tránh authorize nhiều lần.

## 5. Triển khai adapter và composition root

Repository adapter ánh xạ domain object sang bản ghi database. Bảng lưu đơn nên có unique constraint trên `idempotency_key`; thao tác tạo mới phải xử lý xung đột đồng thời bằng cách tải lại bản ghi đã được request khác tạo.

```java
final class SqlOrderRepository implements OrderRepository {
    private final OrderDao dao;

    SqlOrderRepository(OrderDao dao) { this.dao = dao; }

    public Optional<Order> findByIdempotencyKey(String key) {
        return dao.findByIdempotencyKey(key).map(OrderMapper::toDomain);
    }

    public void save(String key, Order order) {
        dao.insertOrUpdate(key, OrderMapper.toRow(order));
    }
}
```

Payment adapter chuyển hợp đồng ứng dụng sang SDK hoặc HTTP API của nhà cung cấp:

```java
final class HttpPaymentGateway implements PaymentGateway {
    private final PaymentProviderClient client;

    HttpPaymentGateway(PaymentProviderClient client) { this.client = client; }

    public PaymentAuthorization authorize(PaymentRequest request) {
        ProviderAuthorization response = client.authorize(
            request.orderId().toString(),
            request.amount().amount(),
            request.amount().currency(),
            request.idempotencyKey()
        );
        return new PaymentAuthorization(
            response.approved() ? PaymentDecision.APPROVED : PaymentDecision.DECLINED,
            response.reference(),
            response.reasonCode()
        );
    }
}
```

Composition root tạo implementation và nối chúng với use case:

```java
CreateOrderUseCase createOrder = new CreateOrderService(
    new SqlOrderRepository(orderDao),
    new HttpPaymentGateway(paymentProviderClient)
);
```

HTTP controller chỉ xác thực cấu trúc request, ánh xạ sang `CreateOrderCommand`, gọi `createOrder.execute(...)` và ánh xạ `CreateOrderResult` thành response. Không để controller tự gọi repository hoặc payment client.

## 6. Kiểm thử use case bằng fake ports

Unit test không cần Spring, database hoặc mạng. Fake repository giữ đơn theo idempotency key; fake gateway cho phép cấu hình kết quả và mô phỏng timeout.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class CreateOrderServiceTest {
    static class FakeOrders implements OrderRepository {
        final Map<String, Order> data = new HashMap<>();

        public Optional<Order> findByIdempotencyKey(String key) {
            return Optional.ofNullable(data.get(key));
        }

        public void save(String key, Order order) { data.put(key, order); }
    }

    static class FakePayments implements PaymentGateway {
        PaymentAuthorization response = new PaymentAuthorization(
            PaymentDecision.APPROVED, "auth-42", null
        );
        boolean timeoutFirstCall;
        int calls;
        final List<String> keys = new java.util.ArrayList<>();

        public PaymentAuthorization authorize(PaymentRequest request) {
            calls++;
            keys.add(request.idempotencyKey());
            if (timeoutFirstCall && calls == 1) throw new PaymentTimeout();
            return response;
        }
    }

    static class PaymentTimeout extends RuntimeException {}

    private CreateOrderCommand command(String key) {
        return new CreateOrderCommand(
            "customer-7",
            List.of(new CreateOrderLine(
                "BOOK-1", 2, new Money(new BigDecimal("50000"), "VND")
            )),
            key
        );
    }

    @Test
    void creates_order_and_saves_payment_authorization() {
        var orders = new FakeOrders();
        var payments = new FakePayments();
        var useCase = new CreateOrderService(orders, payments);

        var result = useCase.execute(command("request-100"));

        assertEquals(OrderStatus.PAID, result.status());
        assertEquals(new BigDecimal("100000"), result.total().amount());
        assertEquals("auth-42", result.paymentReference());
        assertEquals(1, payments.calls);
        assertEquals(OrderStatus.PAID,
            orders.findByIdempotencyKey("request-100").orElseThrow().status());
    }

    @Test
    void declined_payment_is_saved_and_returned_on_retry() {
        var orders = new FakeOrders();
        var payments = new FakePayments();
        payments.response = new PaymentAuthorization(
            PaymentDecision.DECLINED, null, "LIMIT_EXCEEDED"
        );
        var useCase = new CreateOrderService(orders, payments);

        var first = useCase.execute(command("request-101"));
        var second = useCase.execute(command("request-101"));

        assertEquals(OrderStatus.PAYMENT_REJECTED, first.status());
        assertEquals(first.orderId(), second.orderId());
        assertEquals(1, payments.calls);
    }

    @Test
    void timeout_keeps_order_pending_and_retry_reuses_same_key() {
        var orders = new FakeOrders();
        var payments = new FakePayments();
        payments.timeoutFirstCall = true;
        var useCase = new CreateOrderService(orders, payments);

        assertThrows(PaymentTimeout.class,
            () -> useCase.execute(command("request-102")));
        assertEquals(OrderStatus.PENDING_PAYMENT,
            orders.findByIdempotencyKey("request-102").orElseThrow().status());

        var result = useCase.execute(command("request-102"));

        assertEquals(OrderStatus.PAID, result.status());
        assertEquals(2, payments.calls);
        assertEquals(List.of("request-102", "request-102"), payments.keys);
    }
}
```

Ba test bảo vệ các hợp đồng chính: thành công lưu mã authorize; từ chối được lưu và retry không gọi gateway lần hai; timeout giữ đơn ở trạng thái chờ và retry dùng lại key. Có thể bổ sung test cho command thiếu key, danh sách hàng rỗng, khác loại tiền tệ, repository lỗi trước khi gọi gateway và lỗi lưu trạng thái cuối.

## 7. Kiểm thử adapter và các tình huống vận hành

Unit test không chứng minh SQL, transaction hoặc giao thức nhà cung cấp hoạt động đúng. Cần các kiểm thử ở boundary:

- **Repository integration test:** dùng database phù hợp production; kiểm tra unique constraint của idempotency key, mapping trạng thái, tổng tiền và việc tải lại đơn sau restart.
- **Payment adapter contract test:** kiểm tra request, currency, amount, idempotency key, mapping mã approve/decline và timeout. Dùng sandbox hoặc mock server theo hợp đồng của provider.
- **Composition test:** khởi tạo graph thực và xác nhận controller gọi đúng use case cùng adapter.
- **Recovery test:** mô phỏng gateway đã authorize nhưng ứng dụng dừng trước khi lưu `PAID`; lần retry phải lấy lại cùng kết quả mà không tạo authorization mới.

Một số quy tắc vận hành cần quyết định trước khi production:

1. **Tính duy nhất:** database có unique index trên idempotency key; request đồng thời cùng key phải tải lại cùng một order.
2. **Timeout không rõ kết quả:** không coi timeout là thanh toán bị từ chối. Giữ `PENDING_PAYMENT`, retry hoặc truy vấn trạng thái theo key.
3. **Lỗi lưu sau authorize:** đơn vẫn pending trong database; retry cùng key hoàn tất cập nhật. Có job đối soát các đơn pending quá lâu.
4. **Thời hạn key:** thời gian lưu idempotency key ở gateway phải bao phủ khoảng retry và đối soát của hệ thống.
5. **Bảo mật:** không lưu hoặc ghi log dữ liệu thẻ/token; chỉ giữ payment reference và mã kết quả cần thiết.

Không dùng một transaction database mở trong suốt lời gọi mạng dài. Lưu trạng thái pending trong transaction ngắn, gọi gateway ngoài transaction, rồi lưu kết quả trong transaction khác. Với yêu cầu phức tạp hơn, có thể chuyển phần xử lý này thành workflow/saga có retry, timeout và thao tác bù trừ.

## 8. Checklist hoàn thành

- Controller gọi input port và không biết repository hoặc SDK thanh toán.
- Use case chỉ phụ thuộc `OrderRepository` và `PaymentGateway` ports.
- Domain kiểm tra dòng hàng, số tiền, currency và trạng thái hợp lệ.
- Đơn pending được lưu trước khi gọi gateway.
- Mọi lần retry của cùng yêu cầu sử dụng cùng idempotency key.
- Test bao phủ approve, decline, timeout/retry và ngăn authorize lặp sau kết quả cuối.
- Adapter được kiểm tra với database và hợp đồng gateway phù hợp.
- Có unique constraint, quan sát đơn pending và quy trình đối soát.

Kết quả của bài thực hành là một use case tạo đơn có thể kiểm thử độc lập, trong đó input port xác định khả năng ứng dụng, repository port cô lập lưu trữ và payment gateway port cô lập nhà cung cấp thanh toán. Composition root nối các adapter cụ thể, còn trạng thái pending cùng idempotency giúp xử lý lỗi giữa database và dịch vụ thanh toán một cách có kiểm soát.
