# Kết hợp Domain-Driven Design khi nghiệp vụ cần mô hình miền phong phú

Domain-Driven Design (DDD) giúp nhóm phát triển mô hình hóa nghiệp vụ phức tạp bằng ngôn ngữ chung, bounded context và các building block như entity, value object, aggregate, domain service và domain event. Clean Architecture tổ chức dependency để mô hình và chính sách nghiệp vụ không phụ thuộc framework hay hạ tầng. Hai cách tiếp cận bổ sung cho nhau: DDD giúp xác định *mô hình nào cần được biểu diễn*, còn Clean Architecture giúp xác định *mô hình đó nằm ở đâu và được bảo vệ khỏi chi tiết bên ngoài như thế nào*.

Không phải mọi ứng dụng đều cần mô hình miền phong phú. Với màn hình CRUD đơn giản, dữ liệu ít quy tắc và ít vòng đời, một mô hình đơn giản có thể phù hợp hơn. DDD phát huy giá trị khi có nhiều quy tắc, trạng thái, thuật ngữ nghiệp vụ hoặc các nhóm cần sở hữu những phần mô hình khác nhau.

## 1. Bắt đầu từ bounded context và ngôn ngữ chung

Bounded context xác định phạm vi mà trong đó một mô hình và ngôn ngữ nghiệp vụ có ý nghĩa nhất quán. Cùng một từ có thể mang ý nghĩa khác nhau ở hai context: `Customer` trong bán hàng có thể đại diện người mua, còn trong kế toán có thể là đối tượng công nợ. Không nên ép mọi nhóm dùng chung một entity lớn chỉ vì chúng cùng gọi là khách hàng.

Trước khi thiết kế class, hãy thống nhất:

- Thuật ngữ nghiệp vụ và định nghĩa của chúng trong context.
- Quy tắc và quyết định nào thuộc context đó.
- Context nào sở hữu dữ liệu và API của từng khái niệm.
- Cách các context tích hợp: API, event, shared kernel có kiểm soát hoặc anti-corruption layer.

Ví dụ, `Sales` phát sự kiện `OrderPlaced`; `Shipping` nhận sự kiện và tạo shipment theo mô hình riêng. Shipping không cần nhập nguyên aggregate `Order` của Sales. Adapter tích hợp chuyển đổi hợp đồng bên ngoài thành mô hình mà context Shipping hiểu được.

## 2. Đặt building block DDD vào đúng boundary

| Building block | Trách nhiệm | Vị trí thường gặp trong Clean Architecture |
| --- | --- | --- |
| Entity | Có định danh và vòng đời; bảo vệ quy tắc thay đổi trạng thái | Domain |
| Value object | Mô tả giá trị bất biến, so sánh theo giá trị và tự bảo vệ tính hợp lệ | Domain |
| Aggregate | Nhóm đối tượng nhất quán; aggregate root kiểm soát thay đổi | Domain |
| Domain service | Chứa quy tắc domain không tự nhiên thuộc một entity cụ thể | Domain |
| Domain event | Ghi nhận điều có ý nghĩa nghiệp vụ đã xảy ra | Domain; được use case/adapter chuyển tiếp |
| Repository port | Hợp đồng tải và lưu aggregate | Domain hoặc application, tùy nơi sở hữu nhu cầu |
| Application service/use case | Điều phối thao tác, transaction và các port | Application |

Aggregate xác định ranh giới nhất quán. Quy tắc phải đúng ngay trong một aggregate nên được kiểm tra tại aggregate root. Quy tắc liên quan nhiều aggregate hoặc context thường cần use case điều phối, domain service hoặc quy trình bất đồng bộ; không nên tạo một aggregate khổng lồ để gom mọi dữ liệu.

## 3. Ví dụ: mô hình đơn hàng có quy tắc nghiệp vụ

Giả sử một đơn hàng chỉ được xác nhận khi có ít nhất một dòng hàng; không được thêm hàng sau khi xác nhận; tổng tiền phải cùng loại tiền tệ. Những quy tắc này thuộc mô hình domain, không phụ thuộc REST, JPA hoặc framework.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

record Money(BigDecimal amount, String currency) {
    Money {
        if (amount == null || amount.signum() < 0) {
            throw new IllegalArgumentException("Số tiền không hợp lệ");
        }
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
        if (quantity < 0) throw new IllegalArgumentException("Số lượng không hợp lệ");
        return new Money(amount.multiply(BigDecimal.valueOf(quantity)), currency);
    }

    static Money zero(String currency) {
        return new Money(BigDecimal.ZERO, currency);
    }
}

record OrderId(UUID value) {}
record OrderConfirmed(OrderId orderId, Money total) {}
enum OrderStatus { DRAFT, CONFIRMED }

record OrderLine(String sku, int quantity, Money unitPrice) {
    OrderLine {
        if (sku == null || sku.isBlank()) throw new IllegalArgumentException("Thiếu SKU");
        if (quantity <= 0) throw new IllegalArgumentException("Số lượng phải dương");
        Objects.requireNonNull(unitPrice);
        if (unitPrice.amount().signum() <= 0) {
            throw new IllegalArgumentException("Đơn giá phải lớn hơn 0");
        }
    }

    Money subtotal() { return unitPrice.times(quantity); }
}

final class DomainRuleViolation extends RuntimeException {
    DomainRuleViolation(String message) { super(message); }
}

final class Order {
    private final OrderId id;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status = OrderStatus.DRAFT;

    Order(OrderId id) { this.id = Objects.requireNonNull(id); }

    void addLine(OrderLine line) {
        requireDraft();
        Objects.requireNonNull(line);
        if (!lines.isEmpty() && !lines.get(0).unitPrice().currency()
                .equals(line.unitPrice().currency())) {
            throw new DomainRuleViolation("Đơn hàng chỉ dùng một loại tiền tệ");
        }
        lines.add(line);
    }

    Money total() {
        String currency = lines.isEmpty() ? "VND" : lines.get(0).unitPrice().currency();
        return lines.stream().map(OrderLine::subtotal)
            .reduce(Money.zero(currency), Money::plus);
    }

    OrderConfirmed confirm() {
        requireDraft();
        if (lines.isEmpty()) {
            throw new DomainRuleViolation("Đơn hàng phải có ít nhất một dòng hàng");
        }
        status = OrderStatus.CONFIRMED;
        return new OrderConfirmed(id, total());
    }

    OrderId id() { return id; }
    OrderStatus status() { return status; }
    List<OrderLine> lines() { return List.copyOf(lines); }

    private void requireDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new DomainRuleViolation("Chỉ có thể sửa đơn ở trạng thái DRAFT");
        }
    }
}
```

`Order` là aggregate root; callers không nhận danh sách nội bộ để sửa trực tiếp. `Money` là value object bất biến, còn `OrderId` biểu diễn định danh. Các kiểm tra được thực hiện tại constructor hoặc hành vi công khai, nhờ đó aggregate không thể bị đưa vào trạng thái sai thông qua adapter.

## 4. Để use case điều phối repository và domain event

Use case tải aggregate, gọi hành vi domain, lưu thay đổi và ghi domain event qua các port. Với outbox cùng database, việc lưu aggregate và thêm event cần nằm trong cùng transaction để không xảy ra tình trạng đơn đã xác nhận nhưng event bị mất.

```java
import java.util.Optional;
import java.util.function.Supplier;

interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}

interface EventOutbox {
    void append(OrderConfirmed event);
}

interface TransactionBoundary {
    <T> T inTransaction(Supplier<T> work);
}

final class ConfirmOrder {
    private final TransactionBoundary transaction;
    private final OrderRepository orders;
    private final EventOutbox outbox;

    ConfirmOrder(TransactionBoundary transaction, OrderRepository orders,
                 EventOutbox outbox) {
        this.transaction = transaction;
        this.orders = orders;
        this.outbox = outbox;
    }

    void execute(OrderId id) {
        transaction.inTransaction(() -> {
            Order order = orders.findById(id)
                .orElseThrow(() -> new IllegalArgumentException("Không tìm thấy đơn hàng"));
            OrderConfirmed event = order.confirm();
            orders.save(order);
            outbox.append(event);
            return null;
        });
    }
}
```

Repository interface là port; adapter JPA chuyển đổi giữa `Order` và persistence model. `TransactionBoundary` là port do adapter giao dịch thực hiện. Domain không gọi database, broker hoặc logger trực tiếp. Event relay đọc outbox sau commit để chuyển sự kiện sang context khác; relay cần retry và idempotency vì message có thể được giao nhiều lần.

## 5. Kiểm thử invariant và hành vi của aggregate

Domain test gọi trực tiếp hành vi công khai, không cần database hay mock framework:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderTest {
    private Order newOrder() {
        return new Order(new OrderId(UUID.randomUUID()));
    }

    private OrderLine line(String sku, int quantity, String price) {
        return new OrderLine(
            sku, quantity, new Money(new BigDecimal(price), "VND")
        );
    }

    @Test
    void cannot_confirm_an_empty_order() {
        var order = newOrder();

        assertThrows(DomainRuleViolation.class, order::confirm);
        assertEquals(OrderStatus.DRAFT, order.status());
    }

    @Test
    void confirms_order_and_calculates_total() {
        var order = newOrder();
        order.addLine(line("BOOK-1", 2, "50000"));
        order.addLine(line("PEN-1", 3, "10000"));

        var event = order.confirm();

        assertEquals(OrderStatus.CONFIRMED, order.status());
        assertEquals(new BigDecimal("130000"), event.total().amount());
        assertEquals("VND", event.total().currency());
    }

    @Test
    void cannot_add_line_after_confirmation() {
        var order = newOrder();
        order.addLine(line("BOOK-1", 1, "50000"));
        order.confirm();

        assertThrows(
            DomainRuleViolation.class,
            () -> order.addLine(line("PEN-1", 1, "10000"))
        );
        assertEquals(1, order.lines().size());
    }

    @Test
    void money_rejects_mixed_currencies() {
        var vnd = new Money(new BigDecimal("100"), "VND");
        var usd = new Money(new BigDecimal("10"), "USD");

        assertThrows(IllegalArgumentException.class, () -> vnd.plus(usd));
    }

    @Test
    void order_rejects_a_line_with_a_different_currency() {
        var order = newOrder();
        order.addLine(line("BOOK-1", 1, "50000"));
        var usdLine = new OrderLine(
            "PEN-1", 1, new Money(new BigDecimal("2"), "USD")
        );

        assertThrows(DomainRuleViolation.class, () -> order.addLine(usdLine));
        assertEquals(1, order.lines().size());
    }
}
```

Ngoài domain test, use case test dùng fake `OrderRepository`, `EventOutbox` và transaction để xác nhận aggregate được lưu và event được thêm đúng một lần. Integration test kiểm tra adapter lưu/đọc aggregate, mapping các value object và transaction/outbox trên database thực. Mỗi tầng kiểm thử bảo vệ một hợp đồng khác nhau.

Ví dụ test use case với fake để xác nhận cả hiệu ứng bắt buộc lẫn hiệu ứng bị cấm:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import java.util.function.Supplier;
import org.junit.jupiter.api.Test;

class ConfirmOrderTest {
    static class FakeOrders implements OrderRepository {
        Order loaded;
        Order saved;
        public Optional<Order> findById(OrderId id) { return Optional.ofNullable(loaded); }
        public void save(Order order) { saved = order; }
    }

    static class FakeOutbox implements EventOutbox {
        final List<OrderConfirmed> events = new ArrayList<>();
        public void append(OrderConfirmed event) { events.add(event); }
    }

    private TransactionBoundary directTransaction() {
        return new TransactionBoundary() {
            public <T> T inTransaction(Supplier<T> work) { return work.get(); }
        };
    }

    @Test
    void saves_confirmed_order_and_appends_one_event() {
        var orders = new FakeOrders();
        orders.loaded = new Order(new OrderId(UUID.randomUUID()));
        orders.loaded.addLine(new OrderLine(
            "BOOK-1", 1, new Money(new BigDecimal("50000"), "VND")
        ));
        var outbox = new FakeOutbox();
        var useCase = new ConfirmOrder(directTransaction(), orders, outbox);

        useCase.execute(orders.loaded.id());

        assertSame(orders.loaded, orders.saved);
        assertEquals(OrderStatus.CONFIRMED, orders.saved.status());
        assertEquals(1, outbox.events.size());
        assertEquals(orders.loaded.id(), outbox.events.get(0).orderId());
    }

    @Test
    void invalid_order_is_not_saved_and_emits_no_event() {
        var orders = new FakeOrders();
        orders.loaded = new Order(new OrderId(UUID.randomUUID()));
        var outbox = new FakeOutbox();
        var useCase = new ConfirmOrder(directTransaction(), orders, outbox);

        assertThrows(DomainRuleViolation.class, () -> useCase.execute(orders.loaded.id()));

        assertNull(orders.saved);
        assertTrue(outbox.events.isEmpty());
        assertEquals(OrderStatus.DRAFT, orders.loaded.status());
    }
}
```

## 6. Xử lý quy tắc vượt qua một aggregate

Không phải mọi quy tắc đều có thể được kiểm tra bên trong một aggregate. Ví dụ hạn mức tín dụng của khách hàng và tổng đơn hàng có thể thuộc hai aggregate khác nhau. Use case có thể phối hợp `CreditPolicyPort` và `OrderRepository`, hoặc một domain service thực hiện quy tắc thuần nghiệp vụ. Nếu quyết định liên quan nhiều context và không thể cập nhật nguyên tử trong một database, dùng domain event, process manager/saga và xử lý eventual consistency thay vì giả định có một transaction toàn cục.

Anti-corruption layer bảo vệ mô hình nội bộ khi tích hợp với hệ thống có ngôn ngữ hoặc cấu trúc khác. Adapter dịch DTO hoặc event bên ngoài thành command/value object của bounded context; không để kiểu dữ liệu và thuật ngữ của đối tác lan vào domain.

## 7. Checklist kết hợp DDD và Clean Architecture

- Bounded context và ngôn ngữ chung có ranh giới, chủ sở hữu rõ ràng.
- Aggregate root bảo vệ invariant và chỉ công khai hành vi hợp lệ.
- Value object bất biến, kiểm tra giá trị và không phụ thuộc framework.
- Use case điều phối aggregate, repository port, transaction và event.
- Adapter giữ mapping, database, broker và giao thức ở phía ngoài.
- Domain test kiểm tra quy tắc; use case test kiểm tra điều phối; integration test kiểm tra adapter.
- Quy tắc xuyên aggregate/context có chiến lược nhất quán, retry và idempotency phù hợp.

DDD cung cấp mô hình nghiệp vụ đủ sâu khi domain thực sự phức tạp; Clean Architecture giữ mô hình đó độc lập với hạ tầng. Khi bounded context, aggregate và port được đặt đúng chỗ, nhóm có thể thay đổi adapter mà không làm suy yếu các invariant và ngôn ngữ nghiệp vụ cốt lõi.
