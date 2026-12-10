# Đánh giá tính thực dụng của annotation framework trong lõi và ghi nhận hệ quả

Annotation của framework có thể giúp cấu hình ứng dụng ngắn gọn, nhưng khi đặt chúng trong domain hoặc use case, mã lõi phải biết đến framework và cách framework thực thi annotation đó. Đây là một đánh đổi kiến trúc, không phải điều cấm tuyệt đối. Với Clean Architecture, hãy đánh giá lợi ích thực tế, phạm vi phụ thuộc và chi phí thay đổi; sau đó ghi quyết định cùng hệ quả để nhóm có thể xem xét lại khi bối cảnh thay đổi.

## 1. Hiểu annotation tạo ra loại phụ thuộc nào

Annotation có thể trông như metadata đơn giản, nhưng thường kéo theo dependency ở thời điểm biên dịch hoặc runtime:

| Annotation | Tác động khi đặt trong lõi | Hệ quả cần cân nhắc |
| --- | --- | --- |
| `@Component`, `@Service` | Lõi phụ thuộc Spring để được component scan và tạo bean | Khó khởi tạo use case độc lập; wiring gắn với framework |
| `@Transactional` | Lõi phụ thuộc cơ chế transaction của Spring hoặc Jakarta | Transaction được áp dụng qua proxy/configuration; hành vi có thể khó thấy trong unit test |
| `@Entity`, `@OneToMany` | Domain phụ thuộc JPA và vòng đời persistence | Mô hình nghiệp vụ bị ảnh hưởng bởi lazy loading, mapping và yêu cầu constructor của ORM |
| `@JsonProperty`, `@JsonIgnore` | Domain phụ thuộc thư viện serialization | Hợp đồng JSON và chính sách nghiệp vụ dễ bị trộn lẫn |
| `@Valid`, `@NotNull` | Lõi phụ thuộc Bean Validation hoặc cách framework kích hoạt validation | Quy tắc có thể chỉ chạy khi đi qua đúng adapter; lời gọi trực tiếp không chắc được kiểm tra |

Phân biệt annotation thuần Java như `@Override` với annotation của framework. `@Override` không kéo framework vào lõi. Ngược lại, một annotation Spring thường cần thư viện tương ứng để biên dịch, và hiệu lực của nó phụ thuộc container, proxy hoặc cơ chế quét metadata.

## 2. Đánh giá theo lợi ích và chi phí

Trước khi thêm annotation vào domain hoặc application, hãy trả lời các câu hỏi sau:

1. Annotation giải quyết vấn đề cụ thể nào: giảm wiring, mở transaction, mapping dữ liệu hay kiểm tra đầu vào?
2. Có thể đặt annotation ở adapter hoặc composition root mà vẫn giữ được hành vi không?
3. Lõi có cần biên dịch và chạy độc lập với framework không?
4. Annotation có kích hoạt hành vi ngầm qua proxy, reflection, classpath scanning hoặc runtime configuration không?
5. Khi đổi framework hoặc phiên bản, có bao nhiêu lớp lõi phải sửa và kiểm thử lại?
6. Nhóm có đủ integration test để xác nhận framework thực sự áp dụng annotation như mong đợi không?

Một quyết định có thể hợp lý trong ứng dụng Spring monolith nhỏ, đội ngũ đã cam kết dùng Spring lâu dài và ưu tiên tốc độ phát triển. Cùng quyết định đó có thể không phù hợp với domain library cần tái sử dụng, nhiều adapter hoặc hệ thống cần thay framework. Điều quan trọng là biết rõ phần lõi đang chấp nhận phụ thuộc nào và tại sao.

## 3. So sánh hai cách đặt annotation

Ví dụ `@Transactional` trực tiếp trên use case:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class ConfirmOrderService {
    private final OrderRepository orders;
    private final EventOutbox outbox;

    ConfirmOrderService(OrderRepository orders, EventOutbox outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public void execute(OrderId id) {
        Order order = orders.findById(id).orElseThrow();
        OrderConfirmed event = order.confirm();
        orders.save(order);
        outbox.append(event);
    }
}
```

Ưu điểm là dễ đọc và ít mã cấu hình. Đổi lại, application class phải biên dịch với Spring; việc transaction có hiệu lực phụ thuộc bean được quản lý và lời gọi đi qua proxy. Với proxy mặc định, self-invocation (một method trong cùng object gọi method `@Transactional` khác) thường không đi qua proxy nên không mở transaction như mong đợi. Unit test khởi tạo `new ConfirmOrderService(...)` cũng không kích hoạt transaction.

Một lựa chọn khác là giữ use case thuần Java, còn transaction được áp dụng ở lớp ngoài bằng decorator:

```java
interface ConfirmOrderUseCase {
    void execute(OrderId id);
}

final class ConfirmOrderService implements ConfirmOrderUseCase {
    private final OrderRepository orders;
    private final EventOutbox outbox;

    ConfirmOrderService(OrderRepository orders, EventOutbox outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    public void execute(OrderId id) {
        Order order = orders.findById(id).orElseThrow();
        OrderConfirmed event = order.confirm();
        orders.save(order);
        outbox.append(event);
    }
}
```

Decorator thuộc adapter/framework layer:

```java
import org.springframework.transaction.annotation.Transactional;

class TransactionalConfirmOrder implements ConfirmOrderUseCase {
    private final ConfirmOrderUseCase delegate;

    TransactionalConfirmOrder(ConfirmOrderUseCase delegate) {
        this.delegate = delegate;
    }

    @Override
    @Transactional
    public void execute(OrderId id) {
        delegate.execute(id);
    }
}
```

Composition root đăng ký `ConfirmOrderService` và bọc nó bằng `TransactionalConfirmOrder`. Khi đó use case không cần import Spring; transaction vẫn được quản lý bởi adapter bên ngoài. Cần bảo đảm lời gọi đi qua bean proxy do Spring quản lý và cấu hình đúng transaction manager. Nếu không muốn dùng decorator, có thể khai báo `TransactionBoundary` port để use case yêu cầu transaction một cách tường minh; lựa chọn đó thêm một abstraction và nên được dùng khi transaction là phần quan trọng của hợp đồng ứng dụng.

## 4. Không đưa annotation persistence và serialization vào domain

Với `@Entity` hoặc `@JsonProperty`, thường có thể tách mô hình theo boundary:

```java
// Domain: không có annotation ORM hoặc JSON
record Customer(CustomerId id, Email email, DisplayName name) {}

// Persistence adapter
@Entity
@Table(name = "customers")
class CustomerRow {
    @Id
    UUID id;
    String email;
    String displayName;
}

// HTTP adapter
record CustomerResponse(String id, String email, String displayName) {}
```

Persistence adapter ánh xạ `CustomerRow` sang `Customer`; presenter hoặc controller ánh xạ domain/output model sang `CustomerResponse`. Cách này tạo thêm mapper và kiểu dữ liệu, nhưng giữ schema database và hợp đồng JSON độc lập với mô hình nghiệp vụ. Nếu dữ liệu đơn giản và thay đổi cùng nhau, có thể chấp nhận một mô hình dùng chung; hãy ghi nhận rằng đổi schema hoặc serializer sẽ tác động trực tiếp tới lõi.

## 5. Kiểm thử để làm rõ quyết định

Unit test nên khởi tạo use case bằng constructor và fake port. Nó chứng minh quy tắc nghiệp vụ không cần Spring để chạy:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.Test;

// Các fake dưới đây triển khai port của application.
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<OrderId, Order> data = new HashMap<>();

    InMemoryOrderRepository(Order initial) { data.put(initial.id(), initial); }

    public Optional<Order> findById(OrderId id) {
        return Optional.ofNullable(data.get(id));
    }

    public void save(Order order) { data.put(order.id(), order); }
}

final class InMemoryEventOutbox implements EventOutbox {
    private final List<OrderConfirmed> recorded = new ArrayList<>();
    public void append(OrderConfirmed event) { recorded.add(event); }
    List<OrderConfirmed> events() { return List.copyOf(recorded); }
}

final class OrderFixture {
    static Order draftWithOneLine(OrderId id) {
        var order = new Order(id);
        order.addLine(new OrderLine(
            "BOOK-1", 1, new Money(new BigDecimal("50000"), "VND")
        ));
        return order;
    }
}

class ConfirmOrderServiceTest {
    @Test
    void confirms_order_without_framework_container() {
        var id = new OrderId(java.util.UUID.randomUUID());
        var order = OrderFixture.draftWithOneLine(id);
        var repository = new InMemoryOrderRepository(order);
        var outbox = new InMemoryEventOutbox();
        var useCase = new ConfirmOrderService(repository, outbox);

        useCase.execute(id);

        assertEquals(OrderStatus.CONFIRMED, repository.findById(id).orElseThrow().status());
        assertEquals(1, outbox.events().size());
    }
}
```

`OrderFixture`, `InMemoryOrderRepository` và `InMemoryEventOutbox` là fixture/fake kiểm thử được định nghĩa trong test source set. Không cần mock framework nếu fake đơn giản đủ để thể hiện hợp đồng.

Có thể dùng ArchUnit để chặn dependency framework trong package lõi:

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
class CoreDependencyTest {
    @ArchTest
    static final ArchRule domain_and_application_do_not_depend_on_frameworks =
        noClasses()
            .that().resideInAnyPackage("..domain..", "..application..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "org.springframework..",
                "jakarta.persistence..",
                "com.fasterxml.jackson.."
            );
}
```

Nếu đội ngũ quyết định giữ một annotation Spring trong application, đừng bỏ qua toàn bộ package. Thu hẹp ngoại lệ tới đúng lớp hoặc đúng loại annotation, ghi mã ADR và thêm integration test xác nhận hành vi proxy/transaction thực tế. Ví dụ transaction test cần gây lỗi sau khi ghi dữ liệu, sau đó đọc bằng transaction mới để xác nhận cả dữ liệu và outbox đã rollback. Unit test gọi object trực tiếp không thể chứng minh transaction của Spring hoạt động.

## 6. Ghi quyết định và hệ quả bằng ADR

Khi chấp nhận annotation framework trong lõi, ghi lại tối thiểu:

| Mục ADR | Nội dung cần ghi |
| --- | --- |
| Context | Vấn đề thực tế và lý do cần annotation |
| Decision | Annotation nào được phép, ở package/lớp nào và ai sở hữu |
| Alternatives | Wiring tại composition root, decorator, port hoặc mapper riêng |
| Positive consequences | Ít cấu hình, tận dụng cơ chế framework, tốc độ triển khai |
| Negative consequences | Dependency compile-time, runtime magic, proxy, khó thay framework hoặc test độc lập |
| Guardrails | ArchUnit rule, integration test, phạm vi allowlist và review |
| Revisit trigger | Khi tách domain library, thêm adapter, đổi framework hoặc chi phí nâng cấp vượt ngưỡng |

Ví dụ quyết định ngắn:

```text
ADR-014: Cho phép @Transactional trên application facade

Context: Các use case ghi Order và Outbox cần cùng transaction.
Decision: Annotation chỉ được đặt trên facade thuộc adapter layer.
Alternatives: TransactionBoundary port hoặc decorator cấu hình tường minh.
Positive: Tận dụng Spring transaction manager hiện có.
Negative: Runtime phụ thuộc proxy và cấu hình Spring.
Guardrails: Domain/application service không import Spring; integration test
           xác nhận rollback Order và Outbox khi ghi outbox thất bại.
Revisit: Khi tách application core thành thư viện độc lập framework.
```

ADR không chỉ ghi lựa chọn mà còn ghi rõ cái giá phải trả. Khi hệ thống thay đổi, nhóm có thể đối chiếu quyết định cũ với bối cảnh mới thay vì để annotation lan rộng theo thói quen.

## 7. Checklist trước khi chấp nhận annotation trong lõi

- Annotation giải quyết một vấn đề cụ thể và có lợi ích đo được.
- Đã xem xét đặt annotation tại adapter hoặc composition root.
- Đã hiểu dependency compile-time, runtime, proxy và reflection đi kèm.
- Unit test lõi vẫn chạy bằng cách khởi tạo trực tiếp khi đó là mục tiêu kiến trúc.
- Integration test kiểm tra hành vi framework mà unit test không thể chứng minh.
- Ngoại lệ có phạm vi nhỏ, được kiểm tra tự động và ghi trong ADR.
- Có điều kiện xem xét lại khi ranh giới module, framework hoặc yêu cầu triển khai thay đổi.

Clean Architecture không đòi hỏi loại bỏ mọi annotation bằng mọi giá. Nó yêu cầu nhóm hiểu dependency và đặt nó ở boundary có chủ đích. Một annotation trong lõi có thể là lựa chọn thực dụng nếu lợi ích rõ ràng, phạm vi được giới hạn, hệ quả được ghi nhận và có kiểm thử bảo vệ quyết định đó.
