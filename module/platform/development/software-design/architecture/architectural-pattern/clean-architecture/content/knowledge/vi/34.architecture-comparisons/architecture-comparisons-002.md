# Đối chiếu Hexagonal Architecture qua khái niệm port và adapter

Hexagonal Architecture (kiến trúc lục giác), còn gọi là Ports and Adapters, đặt ứng dụng và chính sách nghiệp vụ ở lõi. Lõi công bố các **port** mô tả cách nó nhận yêu cầu hoặc cần giao tiếp với bên ngoài; **adapter** chuyển đổi giao thức, framework và công nghệ cụ thể sang hợp đồng của port. Hình lục giác chỉ mang tính biểu tượng: điều quan trọng là có thể thay một adapter mà không phải viết lại nghiệp vụ.

Clean Architecture và Hexagonal Architecture cùng hướng dependency vào trong, tách chính sách khỏi chi tiết hạ tầng và dựa vào Dependency Inversion. Hexagonal Architecture nhấn mạnh ranh giới giao tiếp qua port/adapter; Clean Architecture mô tả rõ hơn các vòng trách nhiệm như entity, use case, interface adapter và framework. Có thể dùng port/adapter để triển khai các boundary của Clean Architecture.

## 1. Phân biệt port và adapter

Port là hợp đồng thuộc về lõi ứng dụng. Adapter nằm bên ngoài và thực hiện việc chuyển đổi giữa hợp đồng đó với một công nghệ hoặc giao thức.

| Loại | Vai trò | Ví dụ |
| --- | --- | --- |
| Inbound (driving) port | Cung cấp khả năng để bên ngoài yêu cầu ứng dụng thực hiện nghiệp vụ | `PlaceOrderUseCase` |
| Inbound adapter | Nhận yêu cầu từ bên ngoài và gọi inbound port | REST controller, CLI command, consumer của message broker |
| Outbound (driven) port | Khai báo dịch vụ mà lõi cần từ bên ngoài | `PaymentPort`, `OrderRepository` |
| Outbound adapter | Thực hiện outbound port bằng công nghệ cụ thể | HTTP payment client, JPA repository, email sender |

Inbound adapter điều khiển ứng dụng; outbound adapter được ứng dụng gọi thông qua port. Cả hai đều nằm ngoài lõi. Port không nhất thiết là một endpoint mạng hoặc một interface Java; đó là một hợp đồng tại boundary, có thể được biểu diễn bằng interface, function hoặc API phù hợp.

## 2. Theo dõi luồng qua một ví dụ

Giả sử use case đặt hàng cần thu tiền và lưu đơn. Lõi chỉ biết hai outbound port, không biết nhà cung cấp thanh toán hoặc ORM nào được dùng.

```mermaid
flowchart LR
    A[REST Controller<br/>Inbound adapter] --> B[PlaceOrderUseCase<br/>Inbound port]
    B --> C[PlaceOrderService<br/>Application core]
    C --> D[PaymentPort<br/>Outbound port]
    C --> E[OrderRepository<br/>Outbound port]
    D --> F[HTTP Payment Adapter]
    E --> G[JPA Repository Adapter]
```

Ví dụ hợp đồng và use case bằng Java:

```java
import java.math.BigDecimal;

record PlaceOrderCommand(String orderId, BigDecimal total) {}
record Money(BigDecimal amount) {}
record PaymentResult(boolean approved, String reference) {}
record Order(String id, Money total, String paymentReference) {}
record OrderReceipt(String orderId, String paymentReference) {}

interface PlaceOrderUseCase {
    OrderReceipt place(PlaceOrderCommand command);
}

interface PaymentPort {
    PaymentResult charge(Money amount);
}

interface OrderRepository {
    void save(Order order);
}

final class PaymentDeclined extends RuntimeException {}

final class PlaceOrderService implements PlaceOrderUseCase {
    private final PaymentPort payments;
    private final OrderRepository orders;

    PlaceOrderService(PaymentPort payments, OrderRepository orders) {
        this.payments = payments;
        this.orders = orders;
    }

    @Override
    public OrderReceipt place(PlaceOrderCommand command) {
        if (command.total() == null || command.total().signum() <= 0) {
            throw new IllegalArgumentException("Tổng tiền phải lớn hơn 0");
        }

        Money total = new Money(command.total());
        PaymentResult payment = payments.charge(total);
        if (!payment.approved()) {
            throw new PaymentDeclined();
        }

        orders.save(new Order(command.orderId(), total, payment.reference()));
        return new OrderReceipt(command.orderId(), payment.reference());
    }
}
```

REST controller là inbound adapter gọi `PlaceOrderUseCase`. Một HTTP client triển khai `PaymentPort`, còn adapter persistence triển khai `OrderRepository`. Nếu đổi nhà cung cấp thanh toán hoặc chuyển từ JPA sang một database khác, thay adapter tương ứng; hợp đồng và chính sách của use case vẫn ổn định.

Trong hệ thống thực, việc thu tiền và lưu đơn cần được thiết kế cùng với xử lý lỗi phân tán, idempotency và quy trình bù trừ hoặc reservation phù hợp. Ví dụ trên tập trung minh họa hướng phụ thuộc và boundary, không phải một giao dịch phân tán nguyên tử.

## 3. Kiểm thử lõi không cần hạ tầng

Vì use case phụ thuộc port, có thể cung cấp fake trong unit test. Test dưới đây xác nhận thanh toán được chấp thuận sẽ lưu đúng đơn:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class PlaceOrderServiceTest {
    static class FakePayments implements PaymentPort {
        PaymentResult result = new PaymentResult(true, "pay-42");
        int calls;

        public PaymentResult charge(Money amount) {
            calls++;
            return result;
        }
    }

    static class FakeOrders implements OrderRepository {
        final List<Order> saved = new ArrayList<>();
        public void save(Order order) { saved.add(order); }
    }

    @Test
    void approved_payment_saves_order_and_returns_receipt() {
        var payments = new FakePayments();
        var orders = new FakeOrders();
        var useCase = new PlaceOrderService(payments, orders);

        var receipt = useCase.place(
            new PlaceOrderCommand("order-1", new BigDecimal("125.00"))
        );

        assertEquals("pay-42", receipt.paymentReference());
        assertEquals(1, payments.calls);
        assertEquals(1, orders.saved.size());
        assertEquals("order-1", orders.saved.get(0).id());
        assertEquals("pay-42", orders.saved.get(0).paymentReference());
    }

    @Test
    void declined_payment_does_not_save_order() {
        var payments = new FakePayments();
        payments.result = new PaymentResult(false, null);
        var orders = new FakeOrders();
        var useCase = new PlaceOrderService(payments, orders);

        assertThrows(PaymentDeclined.class, () -> useCase.place(
            new PlaceOrderCommand("order-2", new BigDecimal("125.00"))
        ));

        assertEquals(1, payments.calls);
        assertTrue(orders.saved.isEmpty());
    }
}
```

Test này không cần Spring, HTTP server hoặc database. Nó xác nhận chính sách của use case thông qua port. Adapter vẫn cần integration test riêng để kiểm tra việc ánh xạ request/response HTTP, truy vấn SQL, timeout, lỗi kết nối và cách chuyển lỗi công nghệ thành kết quả mà lõi hiểu được.

## 4. So sánh với Clean Architecture

| Góc nhìn | Hexagonal Architecture | Clean Architecture |
| --- | --- | --- |
| Trọng tâm | Lõi ứng dụng giao tiếp với thế giới ngoài qua port và adapter | Chính sách nghiệp vụ được tổ chức thành các vòng trách nhiệm |
| Boundary | Port mô tả hợp đồng; adapter chuyển đổi công nghệ/giao thức | Input/output boundary, use case, presenter, gateway và adapter |
| Dependency | Adapter phụ thuộc vào port của lõi | Dependency Rule hướng về entity và use case |
| Cách trình bày | Lõi ở giữa, nhiều adapter có thể kết nối quanh lõi | Các vòng đồng tâm từ domain ra framework |
| Kiểm thử | Thay adapter bằng fake hoặc adapter kiểm thử | Kiểm thử domain/use case độc lập, kiểm thử adapter ở boundary |

Đây là hai cách diễn đạt có nhiều điểm giao nhau, không phải hai bộ quy tắc loại trừ nhau. Một hệ thống có thể tổ chức use case theo Clean Architecture và dùng port/adapter để triển khai các cổng vào/ra. Tên gọi ít quan trọng hơn việc hợp đồng được sở hữu bởi phía trong và chi tiết kỹ thuật không kéo dependency ngược vào chính sách.

## 5. Khi nào nên dùng cách tiếp cận port/adapter

Port/adapter đặc biệt hữu ích khi ứng dụng có nhiều cách giao tiếp hoặc cần thay thế hạ tầng: cùng một use case được gọi từ REST và message consumer; cùng một outbound port có adapter cho nhà cung cấp thật và fake; hoặc cần thay database mà không sửa quy tắc nghiệp vụ.

Không cần tạo interface cho mọi class. Hãy tạo port ở nơi có boundary thực sự: giao tiếp với actor bên ngoài, tài nguyên hạ tầng hoặc chính sách thay đổi độc lập. Một abstraction không có nhu cầu thay thế, kiểm thử hoặc cô lập rõ ràng chỉ làm tăng số lớp mà không cải thiện ranh giới.

Checklist review:

- Port được định nghĩa ở phía lõi và mô tả nhu cầu nghiệp vụ hoặc hợp đồng ứng dụng.
- Inbound adapter chỉ chuyển đổi giao thức rồi gọi inbound port.
- Outbound adapter triển khai port và giữ chi tiết công nghệ bên ngoài lõi.
- Unit test của use case dùng fake thay cho database hoặc dịch vụ thật.
- Adapter có integration/contract test riêng cho giao thức và công nghệ cụ thể.
- Không có dependency từ domain/use case ngược vào framework hoặc adapter.

Hexagonal Architecture giúp nhìn rõ các hướng giao tiếp của ứng dụng. Khi kết hợp với Dependency Rule của Clean Architecture, port bảo vệ hợp đồng bên trong còn adapter cô lập chi tiết bên ngoài, nhờ đó nghiệp vụ có thể được kiểm thử và thay đổi độc lập hơn.
