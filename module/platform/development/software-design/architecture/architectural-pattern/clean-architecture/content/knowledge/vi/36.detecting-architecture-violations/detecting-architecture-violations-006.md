# Composition root bị thay bằng service locator hoặc singleton dùng toàn cục

Composition root là nơi tập trung khởi tạo object và nối các dependency cụ thể của ứng dụng. Trong Clean Architecture, nơi này nằm ở phía ngoài cùng, thường thuộc bootstrap hoặc framework layer. Nếu use case tự tìm dependency qua service locator hoặc gọi singleton toàn cục, dependency trở nên ẩn: chữ ký constructor không còn cho biết use case cần gì, test khó cô lập và chi tiết wiring lan vào lõi.

Không phải mọi đối tượng có scope singleton đều sai. Một container DI có thể tạo một instance dùng chung cho service stateless, miễn là vòng đời được cấu hình tại composition root và dependency được truyền tường minh. Vấn đề nằm ở việc mã nghiệp vụ tự truy cập trạng thái hoặc registry toàn cục để lấy dịch vụ.

## 1. Nhận diện dấu hiệu vi phạm

Các dấu hiệu thường gặp:

- Use case gọi `ServiceLocator.get(...)`, `ApplicationContext.getBean(...)` hoặc một registry tĩnh để lấy repository, gateway hay clock.
- Domain hoặc application gọi `SomeManager.getInstance()` để lấy database, HTTP client hoặc cấu hình.
- Test phải thay đổi biến static, reset singleton hoặc chạy theo thứ tự cố định mới không ảnh hưởng lẫn nhau.
- Tạo một use case đòi hỏi khởi động container hoặc nạp cấu hình toàn ứng dụng dù chỉ muốn kiểm thử quy tắc nghiệp vụ.
- Dependency thực tế của class không thể xác định bằng constructor và các tham số method.

Service locator che giấu dependency bằng một API tra cứu chung. Singleton toàn cục còn có thể giữ trạng thái dùng chung, khiến các request hoặc test ảnh hưởng lẫn nhau. Cả hai đều làm yếu ranh giới giữa chính sách nghiệp vụ và cơ chế khởi tạo hạ tầng.

## 2. Cách làm có vấn đề

Ví dụ một locator tĩnh giữ các dịch vụ trong registry:

```java
public final class ServiceLocator {
    private static final Map<Class<?>, Object> services = new HashMap<>();

    private ServiceLocator() {}

    public static <T> void register(Class<T> type, T service) {
        services.put(type, service);
    }

    public static <T> T get(Class<T> type) {
        return type.cast(services.get(type));
    }
}
```

Use case tự lấy repository từ registry:

```java
final class CapturePayment {
    void execute(OrderId id) {
        OrderRepository orders = ServiceLocator.get(OrderRepository.class);
        PaymentPort payments = ServiceLocator.get(PaymentPort.class);

        Order order = orders.findById(id).orElseThrow();
        payments.capture(order.total());
        order.markPaid();
        orders.save(order);
    }
}
```

Nhìn vào constructor, không thể biết `CapturePayment` cần `OrderRepository` và `PaymentPort`. Test cũng phải đăng ký dịch vụ vào trạng thái static trước khi gọi use case. Nếu một test thay registry nhưng không khôi phục đúng cách, test khác có thể dùng nhầm fake hoặc adapter. Việc đổi implementation còn phụ thuộc thứ tự đăng ký và thời điểm locator được khởi tạo.

Một biến thể tương tự là `Database.getInstance()` hoặc `PaymentGateway.instance()`. Dù API có tên khác, use case vẫn phụ thuộc vào một điểm truy cập toàn cục thay vì nhận hợp đồng cần thiết qua boundary.

## 3. Đưa wiring về composition root

Khai báo dependency trực tiếp trong constructor. Use case chỉ biết port thuộc phía trong:

```java
import java.math.BigDecimal;
import java.util.Optional;

record OrderId(String value) {}
record Money(BigDecimal amount) {}
record Order(OrderId id, Money total, boolean paid) {
    Order markPaid() { return new Order(id, total, true); }
}
record PaymentResult(String reference) {}

interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}

interface PaymentPort {
    PaymentResult capture(Money amount);
}

final class CapturePayment {
    private final OrderRepository orders;
    private final PaymentPort payments;

    CapturePayment(OrderRepository orders, PaymentPort payments) {
        this.orders = orders;
        this.payments = payments;
    }

    PaymentResult execute(OrderId id) {
        Order order = orders.findById(id).orElseThrow();
        PaymentResult result = payments.capture(order.total());
        orders.save(order.markPaid());
        return result;
    }
}
```

Composition root khởi tạo adapter cụ thể và truyền chúng vào use case:

```java
final class ApplicationComposition {
    static CapturePayment createCapturePayment(
        DataSource dataSource,
        HttpClient httpClient,
        URI paymentEndpoint
    ) {
        OrderRepository orders = new SqlOrderRepository(dataSource);
        PaymentPort payments = new HttpPaymentAdapter(httpClient, paymentEndpoint);
        return new CapturePayment(orders, payments);
    }
}
```

`DataSource`, `HttpClient`, `SqlOrderRepository` và `HttpPaymentAdapter` thuộc tầng ngoài. Đoạn code bootstrap có thể dùng Spring, Guice hoặc một DI container khác; nhiệm vụ của nó là tạo object graph rồi chuyển entry point cho inbound adapter. Use case không cần biết container nào đã tạo nó.

```mermaid
flowchart TB
    A[Composition root / Bootstrap] --> B[CapturePayment]
    A --> C[SqlOrderRepository]
    A --> D[HttpPaymentAdapter]
    B --> E[OrderRepository port]
    B --> F[PaymentPort]
    C -. implements .-> E
    D -. implements .-> F
```

Các dependency được truyền qua constructor nên có thể đọc trực tiếp, thay thế trong test và kiểm tra khi ứng dụng khởi động. Composition root nên tập trung ở một điểm dễ tìm; tránh biến nó thành một service locator mà mọi class có thể truy cập.

## 4. Phân biệt singleton scope với singleton toàn cục

| Cách dùng | Đánh giá | Lý do |
| --- | --- | --- |
| DI container tạo một `Clock` hoặc mapper stateless dùng chung và inject qua constructor | Thường phù hợp | Scope được quản lý ở bootstrap; dependency vẫn tường minh |
| `CapturePayment` gọi `GlobalServices.paymentPort()` | Vi phạm ranh giới | Use case tự tra cứu dependency toàn cục |
| `Database.getInstance()` trả về connection pool được quản lý bởi bootstrap | Cần xem xét cách truy cập | Pool có thể là singleton về vòng đời, nhưng lõi không nên tự lấy nó |
| Một singleton mutable lưu user hiện tại hoặc request context | Rủi ro cao | Trạng thái có thể rò giữa request và gây race condition |

Một service stateless được tạo một lần bởi container không đồng nghĩa với singleton anti-pattern. Hãy xem ai sở hữu vòng đời và cách dependency được cung cấp. Nếu class nghiệp vụ phải biết tên registry hoặc gọi phương thức static để lấy dịch vụ, đó là dấu hiệu cần tái cấu trúc.

## 5. Kiểm thử use case mà không cần registry

Constructor injection cho phép tạo fake đơn giản và kiểm tra hành vi một cách độc lập:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class CapturePaymentTest {
    static class FakeOrders implements OrderRepository {
        final Map<OrderId, Order> data = new HashMap<>();

        public Optional<Order> findById(OrderId id) {
            return Optional.ofNullable(data.get(id));
        }

        public void save(Order order) { data.put(order.id(), order); }
    }

    static class FakePayments implements PaymentPort {
        Money captured;

        public PaymentResult capture(Money amount) {
            captured = amount;
            return new PaymentResult("payment-42");
        }
    }

    @Test
    void captures_payment_and_saves_paid_order() {
        var id = new OrderId("order-1");
        var orders = new FakeOrders();
        orders.data.put(id, new Order(id, new Money(new BigDecimal("125.00")), false));
        var payments = new FakePayments();
        var useCase = new CapturePayment(orders, payments);

        var result = useCase.execute(id);

        assertEquals("payment-42", result.reference());
        assertEquals(new BigDecimal("125.00"), payments.captured.amount());
        assertTrue(orders.findById(id).orElseThrow().paid());
    }

    @Test
    void missing_order_does_not_call_payment_port() {
        var orders = new FakeOrders();
        var payments = new FakePayments();
        var useCase = new CapturePayment(orders, payments);

        assertThrows(java.util.NoSuchElementException.class,
            () -> useCase.execute(new OrderId("missing")));

        assertNull(payments.captured);
    }
}
```

Mỗi test tự tạo fake và use case, nên không cần dọn static state hoặc phụ thuộc thứ tự chạy. Có thể tạo hai instance cùng loại use case với hai fake khác nhau trong một test để xác nhận dependency được cô lập. Adapter thật được kiểm tra riêng bằng integration test.

## 6. Phát hiện service locator bằng kiểm thử kiến trúc

Nếu quy ước package đặt composition root trong `com.acme.bootstrap`, ArchUnit có thể ngăn domain và application phụ thuộc ngược vào bootstrap:

```java
import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(
    packages = "com.acme",
    importOptions = ImportOption.DoNotIncludeTests.class
)
class DependencyDirectionTest {
    @ArchTest
    static final ArchRule core_must_not_depend_on_bootstrap =
        noClasses()
            .that().resideInAnyPackage("..domain..", "..application..")
            .should().dependOnClassesThat()
            .resideInAnyPackage("com.acme.bootstrap..");
}
```

Rule này không thay thế review mọi singleton toàn cục. Nếu locator nằm ở package khác, thêm package đó vào quy tắc hoặc tạo rule cấm phụ thuộc vào đúng class locator. Giữ phạm vi rule theo cấu trúc thực tế của dự án và chạy test trên toàn bộ bytecode production cần kiểm soát.

## 7. Checklist khi review

- Use case khai báo mọi dependency cần thiết qua constructor hoặc tham số method.
- Domain và application không gọi `ServiceLocator`, `ApplicationContext` hoặc `getInstance()` để lấy adapter.
- Composition root là nơi tạo adapter, use case và inbound adapter.
- Singleton scope chỉ được dùng cho object có vòng đời phù hợp; tránh trạng thái mutable dùng chung giữa request.
- Unit test tạo use case bằng fake mà không khởi động container.
- Architecture test ngăn dependency từ lõi về bootstrap hoặc registry.

Khi composition root giữ quyền tạo object graph và truyền dependency vào lõi, ứng dụng có thể thay adapter, kiểm thử use case độc lập và kiểm soát vòng đời rõ ràng. Service locator hoặc singleton toàn cục trong lõi làm các quan hệ đó trở nên ẩn và khiến việc thay đổi khó dự đoán hơn.
