# So sánh Clean Architecture với kiến trúc phân tầng truyền thống theo hướng phụ thuộc

Clean Architecture và kiến trúc phân tầng truyền thống đều chia hệ thống thành các phần có trách nhiệm riêng. Khác biệt quan trọng nằm ở **hướng phụ thuộc mã nguồn và quyền sở hữu abstraction**. Trong cách phân tầng phổ biến, presentation gọi business/service, rồi business gọi trực tiếp data access. Trong Clean Architecture, application và domain giữ policy ở bên trong; adapter ở vòng ngoài phụ thuộc vào port do bên trong sở hữu.

Cần phân biệt hai loại mũi tên:

- **Dependency lúc biên dịch:** class/package nào tham chiếu type của class/package nào.
- **Luồng gọi lúc chạy:** request đi qua những thành phần nào khi chương trình thực thi.

Trong Clean Architecture, adapter có thể được gọi lúc runtime qua interface, trong khi mã nguồn adapter phụ thuộc vào interface bên trong. Đây là điểm cốt lõi của Dependency Rule.

Bài thuộc chương **Đối chiếu kiến trúc** của module Clean Architecture. Mục tiêu là so sánh hai cách tổ chức theo hướng phụ thuộc, nhận biết trade-off, đọc sơ đồ và code, đánh giá tác động khi thay database/framework, kiểm thử kiến trúc và chọn cách áp dụng phù hợp. Kiến trúc phân tầng có nhiều biến thể; bài viết đối chiếu với kiểu phổ biến mà business/service phụ thuộc xuống repository/data layer, đồng thời chỉ ra trường hợp layered architecture đã đảo chiều phụ thuộc bằng abstraction.

## 1. Kiến trúc phân tầng truyền thống

Một ứng dụng phân tầng thường chia thành:

- **Presentation:** nhận HTTP request, kiểm tra input cơ bản và trả response.
- **Business/service:** điều phối quy trình, thực hiện quy tắc ứng dụng.
- **Data access:** truy vấn và ghi dữ liệu.
- **Database/external systems:** nơi lưu trữ hoặc dịch vụ bên ngoài.

```mermaid
flowchart TB
    P["Presentation / Controller"]
    S["Business / Service"]
    R["Repository / Data Access"]
    DB[("Database")]
    P --> S
    S --> R
    R --> DB
```

Trong biến thể phổ biến, controller gọi service; service gọi repository; repository biết SQL/ORM. Các tầng thường được phép gọi xuống tầng thấp hơn. Cách tổ chức này dễ hiểu và phù hợp với nhiều ứng dụng CRUD có quy mô nhỏ hoặc trung bình.

Ví dụ service phụ thuộc trực tiếp implementation persistence:

```java
package com.example.orders.service;

import com.example.orders.persistence.JpaOrderRepository;
import com.example.orders.persistence.OrderRow;

public final class OrderService {
    private final JpaOrderRepository orders;

    public OrderService(JpaOrderRepository orders) {
        this.orders = orders;
    }

    public String placeOrder(String customerId) {
        var row = new OrderRow(customerId);
        return orders.insert(row);
    }
}
```

Business/service biết class cụ thể JpaOrderRepository và kiểu persistence OrderRow. Thay JPA bằng JDBC hoặc dịch vụ lưu trữ khác có thể làm service thay đổi. Unit test service cũng phải mock class persistence cụ thể hoặc dựng thêm hạ tầng hỗ trợ.

Đây không phải nhược điểm bắt buộc của mọi kiến trúc phân tầng. Một thiết kế layered có thể đặt repository interface ở business layer và adapter triển khai nó. Khi đó dependency đã được đảo chiều ở ranh giới persistence. Cần xem package và type thực tế thay vì kết luận chỉ từ tên “layered”.

## 2. Clean Architecture tổ chức theo policy và boundary

Clean Architecture vẫn có thể có presentation, application, domain và persistence. Điểm khác là policy quan trọng nằm ở vòng trong và không phụ thuộc chi tiết kỹ thuật bên ngoài.

- **Domain:** entity, value object và quy tắc nghiệp vụ.
- **Application:** use case, command/result và các input/output port mà use case cần.
- **Interface adapters:** controller, presenter, repository adapter, mapper và gateway adapter.
- **Frameworks/infrastructure:** web framework, ORM, database driver, message broker và SDK.
- **Composition root:** nơi tạo và nối các implementation cụ thể.

Sơ đồ phụ thuộc mã nguồn:

```mermaid
flowchart BT
    D["Domain"]
    A["Application + ports"]
    I["Interface adapters"]
    F["Frameworks / infrastructure"]
    B["Composition root"]
    A --> D
    I --> A
    I --> D
    I --> F
    B --> I
    B --> F
    B --> A
```

Sơ đồ này biểu diễn dependency ở mức mã nguồn: application phụ thuộc domain; adapter phụ thuộc port/model bên trong; composition root biết implementation để wiring. Domain không biết application, adapter hoặc framework.

Luồng gọi lúc runtime có thể là:

```mermaid
flowchart LR
    C["HTTP controller"]
    U["PlaceOrder use case"]
    PORT["OrderRepository port"]
    AD["JpaOrderRepository adapter"]
    DB[("Database")]
    C --> U
    U --> PORT
    PORT -. "dispatch tới implementation" .-> AD
    AD --> DB
```

Controller gọi use case. Use case gọi method trên interface port. Runtime dispatch đưa lời gọi tới adapter đã được inject. Dù runtime gọi adapter, source code của use case chỉ cần biết port; adapter mới phụ thuộc vào port để triển khai nó.

**Không nhầm hai sơ đồ:** mũi tên gọi lúc chạy không nhất thiết cùng chiều với dependency của source code.

## 3. So sánh trực tiếp theo hướng phụ thuộc

| Khía cạnh | Phân tầng phổ biến | Clean Architecture |
| --- | --- | --- |
| Cách chia | Presentation, service/business, data access | Domain, application, adapters, infrastructure |
| Dependency thường gặp | Tầng trên tham chiếu tầng dưới | Adapter tham chiếu port ở bên trong |
| Repository contract | Có thể nằm trong data layer hoặc business layer | Thường do application sở hữu nếu phục vụ use case |
| Domain model | Có thể gắn ORM/serialization annotation | Độc lập framework và persistence |
| Thay database | Có thể lan tới service nếu service dùng implementation/DTO cụ thể | Thay adapter nếu port và semantics không đổi |
| Kiểm thử use case | Có thể cần mock data layer cụ thể hoặc hạ tầng | Inject fake qua output port |
| Wiring | Có thể nằm trong framework/service configuration | Tập trung ở composition root bên ngoài |
| Độ phức tạp ban đầu | Thường ít abstraction hơn | Cần port, adapter và mapping rõ ràng |
| Phù hợp | CRUD đơn giản, yêu cầu ít thay đổi | Policy quan trọng, nhiều tích hợp hoặc cần thay đổi hạ tầng |

Clean Architecture không đồng nghĩa phải có nhiều module hoặc package hơn. Một ứng dụng nhỏ có thể giữ ít package nhưng vẫn bảo vệ hướng phụ thuộc. Ngược lại, dự án có folder tên domain và application chưa chắc là Clean Architecture nếu hai folder đó import trực tiếp ORM và adapter.

## 4. Cùng một use case theo hai cách

Giả sử ứng dụng đặt đơn hàng. Khi tạo đơn, hệ thống phải kiểm tra đơn có hợp lệ, lưu đơn và trả mã đơn.

### 4.1. Service phụ thuộc implementation

```java
public final class PlaceOrderService {
    private final JpaOrderRepository repository;

    public PlaceOrderService(JpaOrderRepository repository) {
        this.repository = repository;
    }

    public String execute(String customerId, List<String> productIds) {
        var row = OrderRow.from(customerId, productIds);
        return repository.save(row);
    }
}
```

Điểm coupling:

- Service phụ thuộc class cụ thể của JPA.
- Service tạo hoặc sử dụng persistence row.
- Quy tắc tạo đơn có nguy cơ bị trộn với mapping lưu trữ.
- Test service phải biết cách tạo hoặc giả lập implementation persistence.

Cách này có thể chấp nhận trong ứng dụng đơn giản nếu chi phí thay đổi thấp. Vấn đề xuất hiện khi business policy ngày càng quan trọng hoặc có nhiều adapter cần thay thế.

### 4.2. Application sở hữu port

Application định nghĩa contract theo nhu cầu use case:

```java
package com.example.orders.application.port.out;

import com.example.orders.domain.Order;
import java.util.UUID;

public interface OrderRepository {
    void save(Order order);
}
```

Một port khác có thể cấp mã đơn hàng:

```java
package com.example.orders.application.port.out;

import java.util.UUID;

public interface OrderIdGenerator {
    UUID nextId();
}
```

Domain model minh họa có thể là một object thuần, không mang annotation ORM:

```java
package com.example.orders.domain;

import java.util.List;
import java.util.UUID;

public record Order(
        UUID id, String customerId, List<String> productIds) {
    public Order {
        if (id == null || customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("INVALID_ORDER");
        }
        productIds = List.copyOf(productIds);
        if (productIds.isEmpty()) {
            throw new IllegalArgumentException("ORDER_REQUIRES_ITEMS");
        }
    }

    public static Order create(
            UUID id, String customerId, List<String> productIds) {
        return new Order(id, customerId, productIds);
    }
}
```

Use case chỉ phụ thuộc port:

```java
package com.example.orders.application;

import com.example.orders.application.port.out.OrderRepository;
import com.example.orders.application.port.out.OrderIdGenerator;
import com.example.orders.domain.Order;

import java.util.List;
import java.util.UUID;

public final class PlaceOrder {
    private final OrderRepository orders;
    private final OrderIdGenerator ids;

    public PlaceOrder(OrderRepository orders, OrderIdGenerator ids) {
        this.orders = orders;
        this.ids = ids;
    }

    public UUID execute(String customerId, List<String> productIds) {
        if (productIds == null || productIds.isEmpty()) {
            throw new IllegalArgumentException("ORDER_REQUIRES_ITEMS");
        }

        var order = Order.create(
                ids.nextId(), customerId, productIds);
        orders.save(order);
        return order.id();
    }
}
```

ID generator cũng là một output port do application sở hữu. Test có thể inject implementation trả UUID cố định; production có thể dùng UUID generator ở vòng ngoài. Nhờ vậy use case không phụ thuộc randomness của hệ thống.

Adapter persistence triển khai port:

```java
package com.example.orders.adapters.persistence;

import com.example.orders.application.port.out.OrderRepository;
import com.example.orders.domain.Order;

public final class JpaOrderRepositoryAdapter implements OrderRepository {
    private final SpringDataOrderRepository repository;
    private final OrderMapper mapper;

    public JpaOrderRepositoryAdapter(
            SpringDataOrderRepository repository,
            OrderMapper mapper) {
        this.repository = repository;
        this.mapper = mapper;
    }

    @Override
    public void save(Order order) {
        repository.save(mapper.toEntity(order));
    }
}
```

Adapter phụ thuộc application port và persistence framework. Application không cần biết SpringDataOrderRepository, JPA entity hoặc SQL.

ID generator production cũng có thể là adapter đơn giản:

```java
package com.example.orders.adapters.ids;

import com.example.orders.application.port.out.OrderIdGenerator;
import java.util.UUID;

public final class UuidOrderIdGenerator implements OrderIdGenerator {
    @Override
    public UUID nextId() {
        return UUID.randomUUID();
    }
}
```

### 4.3. Composition root ghép implementation

Một cấu hình bên ngoài tạo use case với adapter:

```java
package com.example.orders.bootstrap;

import com.example.orders.application.PlaceOrder;
import com.example.orders.adapters.persistence.JpaOrderRepositoryAdapter;
import com.example.orders.adapters.ids.UuidOrderIdGenerator;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderConfiguration {
    @Bean
    PlaceOrder placeOrder(
            JpaOrderRepositoryAdapter adapter,
            UuidOrderIdGenerator ids) {
        return new PlaceOrder(adapter, ids);
    }
}
```

Trong dự án Spring, class cấu hình thuộc bootstrap/infrastructure. Nếu muốn giữ composition root thuần hơn, có thể tạo object graph trong entry point. Dù cách nào, việc chọn adapter cụ thể nằm ở vòng ngoài.

## 5. Điều gì xảy ra khi thay database hoặc framework?

Giả sử nhóm chuyển từ JPA sang JDBC.

**Trong service phụ thuộc implementation:** nếu service nhận JpaOrderRepository hoặc dùng OrderRow, có thể phải sửa constructor, mapping và test. Dependency persistence đã lan vào business layer.

**Trong Clean Architecture:** tạo JdbcOrderRepositoryAdapter triển khai cùng OrderRepository. Composition root đổi implementation được inject. Use case không cần sửa nếu contract và semantics vẫn giữ nguyên.

```mermaid
flowchart TD
    PORT["OrderRepository port"]
    JPA["JpaOrderRepositoryAdapter"]
    JDBC["JdbcOrderRepositoryAdapter"]
    DB1[("JPA / relational DB")]
    DB2[("JDBC / relational DB")]
    PORT -. "implemented by" .-> JPA
    PORT -. "implemented by" .-> JDBC
    JPA --> DB1
    JDBC --> DB2
```

Khả năng thay thế không tự động có được chỉ vì có interface. Cả hai adapter phải tuân thủ cùng semantics: cách xử lý not found, transaction, optimistic locking, lỗi ghi và thứ tự dữ liệu. Nếu adapter mới có hành vi khác, use case vẫn có thể cần điều chỉnh.

Tương tự, đổi Spring MVC sang HTTP framework khác chủ yếu ảnh hưởng input adapter và composition root nếu application không phụ thuộc annotation hoặc request/response type của Spring.

## 6. Tác động đến kiểm thử

Khác biệt hướng phụ thuộc thể hiện rõ trong cách test.

### 6.1. Test service phân tầng phụ thuộc repository cụ thể

Nếu service dùng class JPA cụ thể, test có thể cần mock implementation hoặc dựng persistence context. Nếu repository class bị ràng buộc với Spring Data, test đơn vị trở nên nặng hơn.

```java
package com.example.orders.service;

import static org.mockito.Mockito.verify;
import static org.mockito.ArgumentMatchers.any;

import com.example.orders.persistence.JpaOrderRepository;
import com.example.orders.persistence.OrderRow;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class PlaceOrderServiceTest {
    @Mock
    JpaOrderRepository repository;

    @Test
    void savesOrder() {
        var service = new OrderService(repository);

        service.placeOrder("customer-1");

        verify(repository).insert(any(OrderRow.class));
    }
}
```

Test này xác minh service gọi repository, nhưng chưa kiểm tra mapping hoặc behavior database. Mock concrete class cũng làm test gắn với implementation.

### 6.2. Test use case bằng fake port

```java
package com.example.orders.application;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.example.orders.application.port.out.OrderIdGenerator;
import com.example.orders.application.port.out.OrderRepository;
import com.example.orders.domain.Order;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class PlaceOrderTest {
    private static final class InMemoryOrderRepository
            implements OrderRepository {
        private Order saved;

        @Override
        public void save(Order order) {
            saved = order;
        }

        Order savedOrder() {
            return saved;
        }
    }

    @Test
    void placeOrderStoresDomainOrder() {
        var repository = new InMemoryOrderRepository();
        var expectedId = UUID.fromString(
                "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa");
        OrderIdGenerator ids = () -> expectedId;
        var useCase = new PlaceOrder(repository, ids);

        var orderId = useCase.execute(
                "customer-1", List.of("product-1"));

        assertEquals(expectedId, orderId);
        assertEquals(expectedId, repository.savedOrder().id());
        assertEquals("customer-1", repository.savedOrder().customerId());
    }
}
```

Test này kiểm tra use case qua contract. Để test hoàn toàn xác định, nên inject ID generator thay cho UUID.randomUUID() trong ví dụ production; fixture test có thể dùng generator trả UUID cố định.

### 6.3. Test adapter riêng

Fake repository không chứng minh adapter JPA lưu đúng. Adapter cần integration test riêng để kiểm tra mapper, query, transaction và constraint với database phù hợp. Clean Architecture không loại bỏ integration test; nó giúp phân định test nào kiểm tra policy, test nào kiểm tra chi tiết kỹ thuật.

### 6.4. Test kiến trúc bảo vệ hướng phụ thuộc

Có thể dùng ArchUnit để ngăn application import adapter/framework:

```java
package com.example.orders.architecture;

import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(
        packages = "com.example.orders",
        importOptions = ImportOption.DoNotIncludeTests.class
)
class ArchitectureTest {
    @ArchTest
    static final ArchRule domain_does_not_depend_on_outer_layers =
            noClasses()
                    .that().resideInAPackage("..domain..")
                    .should().dependOnClassesThat().resideInAnyPackage(
                            "..application..",
                            "..adapters..",
                            "org.springframework..",
                            "jakarta.persistence.."
                    );

    @ArchTest
    static final ArchRule application_does_not_depend_on_adapters =
            noClasses()
                    .that().resideInAPackage("..application..")
                    .should().dependOnClassesThat().resideInAnyPackage(
                            "..adapters..",
                            "org.springframework..",
                            "jakarta.persistence.."
                    );
}
```

Rule cần điều chỉnh package root và framework namespace theo dự án. Nó kiểm tra dependency tĩnh từ bytecode; context test vẫn cần để kiểm tra wiring lúc runtime.

## 7. Layered architecture có luôn sai không?

Không. Phân tầng là cách tổ chức hữu ích và có thể đủ tốt khi:

- Ứng dụng CRUD nhỏ, quy tắc nghiệp vụ đơn giản.
- Database/framework ít khả năng thay đổi.
- Nhóm nhỏ, yêu cầu triển khai nhanh.
- Ranh giới module chưa cần tách riêng.
- Chi phí abstraction và mapping lớn hơn lợi ích dự kiến.

Một layered architecture có thể đảo chiều dependency bằng cách đặt interface ở business layer, để data layer triển khai. Khi đó nó đã áp dụng một phần tư tưởng Dependency Inversion và có thể đạt nhiều lợi ích của Clean Architecture mà không cần đổi toàn bộ cấu trúc.

Clean Architecture thường đáng cân nhắc khi:

- Domain policy phức tạp và cần được bảo vệ khỏi framework.
- Có nhiều nguồn dữ liệu hoặc nhà cung cấp bên ngoài.
- Cần thay adapter theo tenant, deployment hoặc môi trường.
- Use case cần unit test nhanh, không khởi động infrastructure.
- Hệ thống có vòng đời dài và nhiều nhóm phát triển.
- Muốn kiểm soát dependency giữa module bằng rule tự động.

Không nên thêm port cho mọi class chỉ để “đạt Clean Architecture”. Abstraction cần bảo vệ một ranh giới có ý nghĩa. Một adapter đơn giản, ít biến động và không có policy có thể không cần nhiều lớp trung gian.

## 8. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu chính xác |
| --- | --- |
| Clean Architecture chỉ là nhiều vòng tròn/package | Cốt lõi là policy ở trong và dependency hướng vào trong |
| Layered architecture luôn phụ thuộc xuống database | Đó là một biến thể phổ biến; layered có thể dùng interface do business sở hữu |
| Adapter được gọi lúc runtime thì use case phụ thuộc adapter | Runtime dispatch khác source dependency; use case chỉ tham chiếu port |
| Có interface là đã đảo chiều dependency | Interface phải thuộc layer có nhu cầu; implementation bên ngoài phụ thuộc vào nó |
| Clean Architecture làm ứng dụng chạy nhanh hơn | Chủ yếu cải thiện khả năng thay đổi và kiểm thử; runtime performance không tự tăng |
| Clean Architecture không cần integration test | Adapter/database/framework vẫn cần integration và context tests |
| Phải tách mỗi layer thành một deployable service | Layer/package/module không đồng nghĩa với process hoặc microservice |
| Domain không được dùng bất kỳ thư viện nào | Có thể dùng thư viện thuần nếu không kéo framework/infrastructure vào policy |

## 9. Chuyển từ phân tầng sang Clean Architecture từng bước

Không cần viết lại toàn hệ thống. Chọn một use case có thay đổi thường xuyên hoặc đang phụ thuộc trực tiếp vào persistence:

1. **Xác định policy:** tách quy tắc nghiệp vụ khỏi controller, ORM entity và repository implementation.
2. **Định nghĩa use case:** tạo input/output model phù hợp với hành động ứng dụng.
3. **Đặt port ở bên trong:** application sở hữu interface cho khả năng cần từ bên ngoài.
4. **Tạo adapter:** chuyển dữ liệu domain/application sang DTO/ORM/provider model và ngược lại.
5. **Di chuyển wiring:** composition root tạo use case với adapter cụ thể.
6. **Viết test:** domain test, use case test bằng fake, adapter integration test.
7. **Thêm architecture rule:** ngăn application/domain tham chiếu adapter/framework.
8. **Lặp lại theo use case:** chỉ mở rộng khi có lợi ích rõ, giữ tương thích với phần còn lại trong quá trình chuyển đổi.

Ví dụ, có thể chuyển PlaceOrderService trước: tạo OrderRepository port trong application, để adapter JPA triển khai, rồi sửa wiring. Các service khác có thể tiếp tục ở cấu trúc cũ cho tới khi được chọn chuyển đổi.

## 10. Tiêu chí chọn kiến trúc

| Câu hỏi | Nếu câu trả lời là “có” |
| --- | --- |
| Policy nghiệp vụ có phức tạp hoặc thay đổi thường xuyên? | Ưu tiên giữ domain/application độc lập |
| Có nhiều adapter cho cùng một capability? | Định nghĩa port ổn định và contract test |
| Framework/database thường xuyên đổi? | Đảo chiều dependency ở ranh giới phù hợp |
| Ứng dụng chủ yếu CRUD đơn giản, ít thay đổi? | Phân tầng đơn giản có thể đủ |
| Team chưa thống nhất ownership của port? | Làm rõ use case cần gì trước khi tạo interface |
| Có nhiều abstraction trùng lặp, khó theo dõi? | Đơn giản hóa; giữ port ở nơi có policy sử dụng |

Quyết định không nên dựa vào tên kiến trúc hoặc số package. Hãy xem thay đổi thường gặp nhất của hệ thống: nếu đổi database buộc sửa domain/use case, dependency đang đi quá sâu vào trong; nếu thêm abstraction làm code khó đọc mà không bảo vệ ranh giới nào, thiết kế đang quá mức cần thiết.

## 11. Bài tập thực hành

**Bài tập A — Vẽ hai loại mũi tên:** Với controller, use case, repository port, JPA adapter và database, vẽ dependency source và luồng gọi runtime. Giải thích vì sao hai sơ đồ không giống nhau.

**Bài tập B — Nhận diện coupling:** Cho một service import JpaOrderRepository và OrderEntity. Xác định type nào thuộc framework/adapter và những thay đổi nào có thể lan tới service.

**Bài tập C — Đảo chiều dependency:** Định nghĩa OrderRepository trong application, để JpaOrderRepositoryAdapter triển khai và chuyển việc wiring sang composition root.

**Bài tập D — So sánh test:** Viết test service dùng mock concrete repository, sau đó viết test use case dùng fake port. So sánh dependency và phạm vi assertion của hai test.

**Bài tập E — Đánh giá layered architecture:** Chọn một ứng dụng CRUD nhỏ. Xác định có cần port riêng không; nêu lợi ích và chi phí nếu đảo chiều dependency.

**Bài tập F — Migration:** Chọn một use case có nhiều thay đổi. Lập thứ tự tách policy, port, adapter, wiring, test và architecture rule mà không phải viết lại toàn hệ thống.

### Câu hỏi tự kiểm tra

1. Khác biệt chính giữa Clean Architecture và layered architecture phổ biến là gì?
2. Dependency lúc biên dịch khác luồng gọi runtime như thế nào?
3. Vì sao port nên thuộc application khi phục vụ một use case?
4. Domain có nên import JPA annotation không? Vì sao?
5. Một layered architecture có thể áp dụng Dependency Inversion không?
6. Khi thay JPA bằng JDBC, thành phần nào nên thay đổi trong Clean Architecture?
7. Vì sao có interface chưa đủ để bảo đảm dependency đi đúng chiều?
8. Clean Architecture ảnh hưởng thế nào đến unit test và integration test?
9. Khi nào phân tầng truyền thống là lựa chọn hợp lý?
10. Khi nào abstraction trở thành overengineering?
11. Composition root có trách nhiệm gì?
12. Architecture test có thể bảo vệ điều gì và không thể bảo vệ điều gì?
13. Vì sao Clean Architecture không tự làm runtime nhanh hơn?
14. Có cần tách mỗi layer thành service riêng không?
15. Có thể chuyển đổi hệ thống theo từng use case như thế nào?

## 12. Kết luận

**So sánh Clean Architecture với kiến trúc phân tầng truyền thống theo hướng phụ thuộc** cho thấy khác biệt không nằm đơn thuần ở số tầng. Trong kiểu phân tầng phổ biến, business/service thường gọi xuống repository implementation. Clean Architecture đặt port ở phía policy cần nó và để adapter bên ngoài phụ thuộc vào port đó; composition root ghép implementation tại runtime.

Layered architecture vẫn phù hợp với nhiều ứng dụng đơn giản và cũng có thể đảo chiều dependency bằng interface đặt đúng nơi. Clean Architecture có lợi khi cần bảo vệ domain/application khỏi framework, thay adapter và kiểm thử use case độc lập. Hãy đánh giá dependency thực tế, mức độ thay đổi và chi phí abstraction thay vì chọn kiến trúc theo tên gọi.
