# Kiểm tra entity và use case có thể chạy độc lập với framework và cơ sở dữ liệu

## Mục tiêu

Sau bài học, người học có thể:

- Xác định entity và use case có phụ thuộc framework hoặc database hay không.
- Chứng minh domain/application có thể biên dịch và kiểm thử bằng Java thuần cùng các port.
- Dùng fake để kiểm thử use case mà không khởi động Spring hoặc database.
- Dùng architecture test để ngăn dependency hướng ra ngoài tái xuất hiện.
- Phân biệt bằng chứng về tính độc lập của lõi với kiểm thử adapter và toàn ứng dụng.

## 1. “Độc lập” nghĩa là gì?

Trong Clean Architecture, entity và use case là chính sách cốt lõi. Chúng không cần biết ứng dụng đang chạy trên Spring, dùng PostgreSQL hay gọi dịch vụ ngoài qua HTTP.

Một entity/use case độc lập cần đạt các điều kiện:

1. Mã nguồn lõi chỉ phụ thuộc Java và các abstraction do domain/application sở hữu.
2. Không cần annotation, base class, lifecycle hoặc container của framework để khởi tạo và thực thi.
3. Không mở kết nối, truy vấn SQL hoặc đọc security context trực tiếp.
4. Có thể kiểm thử bằng cách tạo object, truyền dependency qua constructor và dùng fake cho output port.
5. Framework/database chỉ xuất hiện ở adapter và composition root.

Điều này không có nghĩa toàn ứng dụng không dùng framework. Spring Data, JDBC, ORM và HTTP client vẫn có thể được dùng ở vòng ngoài; chúng triển khai các port mà application định nghĩa.

## 2. Nhận diện dependency làm lõi mất tính độc lập

Các dấu hiệu cần xem xét trong entity/use case:

| Dấu hiệu | Vì sao đáng ngại | Hướng xử lý |
| --- | --- | --- |
| `@Entity`, `@MappedSuperclass`, `EntityManager` trong domain | Domain bị gắn với ORM mapping/lifecycle | Tạo persistence model ở adapter và mapper sang domain |
| `JpaRepository`, `JdbcTemplate`, `DataSource` trong use case | Policy phụ thuộc persistence cụ thể | Định nghĩa repository port trong application |
| `@Transactional`, `@Service` để use case mới chạy được | Use case cần container/framework để thực thi | Giữ use case là class thuần; cấu hình transaction ở adapter/wiring |
| `RestClient`, `WebClient`, `HttpClient` trong use case | Policy biết giao thức và client cụ thể | Định nghĩa output port, triển khai HTTP adapter |
| `SecurityContextHolder`, `HttpServletRequest` trong domain/application | Policy phụ thuộc request lifecycle/security framework | Adapter ánh xạ identity đã xác thực thành ActorContext |
| Static service locator hoặc đọc environment trực tiếp | Dependency bị ẩn, test khó thay thế | Inject dependency qua constructor |

Không kết luận chỉ từ tên package. Một interface `OrderRepository` do application sở hữu có thể là port hợp lệ; một Spring Data repository là adapter cụ thể. Hãy kiểm tra lớp nào sở hữu abstraction và hướng import thực tế.

## 3. Ví dụ entity chỉ dùng Java

Giả sử đơn hàng chỉ được xác nhận khi còn ở trạng thái DRAFT. Entity bảo vệ invariant và không biết cách lưu dữ liệu:

~~~java
// domain/Order.java
package example.domain;

import java.time.Instant;
import java.util.Objects;

public final class Order {
    public enum Status { DRAFT, CONFIRMED }

    private final String id;
    private final long totalMinor;
    private Status status;
    private Instant confirmedAt;

    public Order(String id, long totalMinor) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("ORDER_ID_REQUIRED");
        }
        if (totalMinor <= 0) {
            throw new IllegalArgumentException("ORDER_TOTAL_MUST_BE_POSITIVE");
        }
        this.id = id;
        this.totalMinor = totalMinor;
        this.status = Status.DRAFT;
    }

    private Order(
        String id, long totalMinor, Status status, Instant confirmedAt
    ) {
        if (id == null || id.isBlank() || totalMinor <= 0) {
            throw new IllegalArgumentException("INVALID_ORDER_DATA");
        }
        this.id = id;
        this.totalMinor = totalMinor;
        this.status = Objects.requireNonNull(status);
        if ((status == Status.CONFIRMED) != (confirmedAt != null)) {
            throw new IllegalArgumentException("INVALID_CONFIRMATION_STATE");
        }
        this.confirmedAt = confirmedAt;
    }

    public static Order reconstitute(
        String id, long totalMinor, Status status, Instant confirmedAt
    ) {
        return new Order(id, totalMinor, status, confirmedAt);
    }

    public void confirm(Instant now) {
        Objects.requireNonNull(now, "confirmation time");
        if (status != Status.DRAFT) {
            throw new IllegalStateException("ORDER_NOT_DRAFT");
        }
        status = Status.CONFIRMED;
        confirmedAt = now;
    }

    public String id() { return id; }
    public long totalMinor() { return totalMinor; }
    public Status status() { return status; }
    public Instant confirmedAt() { return confirmedAt; }
}
~~~

Không có `@Entity`, `@Column`, `@Transactional` hay `EntityManager`. Entity có thể được tạo và kiểm thử bằng JUnit mà không cần Spring context hoặc database.

~~~java
import example.domain.Order;
import java.time.Instant;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OrderTest {
    @Test
    void confirmsDraftOrder() {
        var order = new Order("order-7", 250_000);
        var now = Instant.parse("2026-12-10T10:00:00Z");

        order.confirm(now);

        assertEquals(Order.Status.CONFIRMED, order.status());
        assertEquals(now, order.confirmedAt());
    }

    @Test
    void rejectsConfirmationTwice() {
        var order = new Order("order-7", 250_000);
        order.confirm(Instant.EPOCH);

        assertThrows(
            IllegalStateException.class,
            () -> order.confirm(Instant.EPOCH.plusSeconds(1))
        );
    }

    @Test
    void rejectsNonPositiveTotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new Order("order-7", 0)
        );
    }
}
~~~

## 4. Use case độc lập nhờ output port

Application định nghĩa hợp đồng đọc/ghi đơn hàng. Port mô tả nhu cầu của use case, không sao chép API của ORM:

~~~java
// application/OrderStore.java
package example.application;

import example.domain.Order;
import java.util.Optional;

public interface OrderStore {
    Optional<Order> findById(String orderId);
    void save(Order order);
}

// application/ConfirmOrderCommand.java
package example.application;

public record ConfirmOrderCommand(String orderId) {}

// application/ConfirmOrderResult.java
package example.application;

public sealed interface ConfirmOrderResult
    permits ConfirmOrderResult.Confirmed,
            ConfirmOrderResult.NotFound,
            ConfirmOrderResult.AlreadyConfirmed {
    record Confirmed(String orderId) implements ConfirmOrderResult {}
    record NotFound() implements ConfirmOrderResult {}
    record AlreadyConfirmed() implements ConfirmOrderResult {}
}
~~~

Use case nhận port và `Clock` qua constructor. Nó không khởi tạo repository, đọc biến môi trường hoặc gọi static context:

~~~java
// application/ConfirmOrderUseCase.java
package example.application;

import example.domain.Order;
import java.time.Clock;
import java.util.Objects;

public final class ConfirmOrderUseCase {
    private final OrderStore orders;
    private final Clock clock;

    public ConfirmOrderUseCase(OrderStore orders, Clock clock) {
        this.orders = Objects.requireNonNull(orders);
        this.clock = Objects.requireNonNull(clock);
    }

    public ConfirmOrderResult execute(ConfirmOrderCommand command) {
        var found = orders.findById(command.orderId());
        if (found.isEmpty()) return new ConfirmOrderResult.NotFound();

        Order order = found.orElseThrow();
        if (order.status() != Order.Status.DRAFT) {
            return new ConfirmOrderResult.AlreadyConfirmed();
        }

        order.confirm(clock.instant());
        orders.save(order);
        return new ConfirmOrderResult.Confirmed(order.id());
    }
}
~~~

### Use-case test không cần database

Fake `OrderStore` lưu object trong bộ nhớ. Test gọi use case trực tiếp và xác minh cả kết quả lẫn side effect:

~~~java
import example.application.*;
import example.domain.Order;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ConfirmOrderUseCaseTest {
    static final class FakeOrderStore implements OrderStore {
        final Map<String, Order> data = new HashMap<>();
        int saves;

        @Override
        public Optional<Order> findById(String id) {
            return Optional.ofNullable(data.get(id));
        }

        @Override
        public void save(Order order) {
            saves++;
            data.put(order.id(), order);
        }
    }

    private ConfirmOrderUseCase newUseCase(FakeOrderStore store) {
        return new ConfirmOrderUseCase(
            store,
            Clock.fixed(
                Instant.parse("2026-12-10T10:00:00Z"), ZoneOffset.UTC
            )
        );
    }

    @Test
    void confirmsAndSavesDraftOrder() {
        var store = new FakeOrderStore();
        store.data.put("order-7", new Order("order-7", 250_000));
        var useCase = newUseCase(store);

        var result = useCase.execute(new ConfirmOrderCommand("order-7"));

        assertEquals(
            new ConfirmOrderResult.Confirmed("order-7"), result
        );
        assertEquals(1, store.saves);
        assertEquals(
            Order.Status.CONFIRMED, store.data.get("order-7").status()
        );
    }

    @Test
    void missingOrderDoesNotWrite() {
        var store = new FakeOrderStore();
        var useCase = newUseCase(store);

        var result = useCase.execute(new ConfirmOrderCommand("missing"));

        assertEquals(new ConfirmOrderResult.NotFound(), result);
        assertEquals(0, store.saves);
    }

    @Test
    void alreadyConfirmedOrderDoesNotWriteAgain() {
        var store = new FakeOrderStore();
        var order = new Order("order-7", 250_000);
        order.confirm(Instant.EPOCH);
        store.data.put(order.id(), order);
        var useCase = newUseCase(store);

        var result = useCase.execute(new ConfirmOrderCommand("order-7"));

        assertEquals(new ConfirmOrderResult.AlreadyConfirmed(), result);
        assertEquals(0, store.saves);
    }
}
~~~

Nếu nhóm test này chạy bằng JUnit thuần, không có `@SpringBootTest`, `@DataJpaTest`, datasource hay test container, đó là bằng chứng thực tế rằng entity/use case có thể thực thi độc lập với database và framework. JUnit chỉ là dependency test-scope, không phải runtime dependency của lõi.

## 5. Giữ framework ở adapter

Persistence adapter triển khai `OrderStore`. Có thể dùng JPA/JDBC ở đây và chuyển đổi persistence row sang domain object. Mapper dùng `Order.reconstitute(...)` để khôi phục trạng thái đã lưu qua factory domain, không để ORM tự ghi trực tiếp field:

~~~java
// adapter/persistence/JpaOrderStore.java
package example.adapter.persistence;

import example.application.OrderStore;
import example.domain.Order;
import java.util.Optional;

public final class JpaOrderStore implements OrderStore {
    private final SpringDataOrderRepository repository;

    public JpaOrderStore(SpringDataOrderRepository repository) {
        this.repository = repository;
    }

    @Override
    public Optional<Order> findById(String id) {
        return repository.findById(id).map(OrderMapper::toDomain);
    }

    @Override
    public void save(Order order) {
        repository.save(OrderMapper.toRow(order));
    }
}
~~~

`SpringDataOrderRepository`, `OrderRow` và `OrderMapper` thuộc adapter; chúng không được import ngược vào domain/application. Adapter test kiểm tra mapping, SQL và transaction riêng. Use-case test không cần biết adapter này tồn tại.

Composition root lắp implementation cụ thể:

~~~java
@Configuration
class OrderConfiguration {
    @Bean
    ConfirmOrderUseCase confirmOrderUseCase(
        OrderStore orders, Clock clock
    ) {
        return new ConfirmOrderUseCase(orders, clock);
    }
}
~~~

Composition root có thể phụ thuộc Spring vì nó ở vòng ngoài. Điều cần giữ là `ConfirmOrderUseCase` vẫn có thể được tạo bằng `new` và chạy mà không có container.

## 6. Kiểm tra dependency bằng ArchUnit

Unit test chứng minh khả năng thực thi độc lập; architecture test kiểm soát mã nguồn để dependency sai không quay lại. Ví dụ cấm domain/application phụ thuộc ORM, Spring, JDBC và HTTP client:

~~~java
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "example")
class CoreIndependenceTest {
    @ArchTest
    static final com.tngtech.archunit.lang.ArchRule domainIsFrameworkFree =
        noClasses()
            .that().resideInAPackage("example.domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "example.application..",
                "example.adapter..",
                "org.springframework..",
                "org.hibernate..",
                "jakarta.persistence..",
                "java.sql.."
            );

    @ArchTest
    static final com.tngtech.archunit.lang.ArchRule applicationIsIndependent =
        noClasses()
            .that().resideInAPackage("example.application..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "example.adapter..",
                "org.springframework..",
                "org.hibernate..",
                "jakarta.persistence..",
                "java.sql..",
                "java.net.http.."
            );
}
~~~

Điều chỉnh package pattern theo dự án thật. Nếu application cần một thư viện tiện ích, đánh giá nó có kéo framework/runtime vào lõi hay không trước khi whitelist. Không dùng rule quá rộng hoặc bỏ qua toàn bộ package để làm test xanh.

## 7. Tổ chức module để chứng minh bằng build

Một cấu trúc multi-module có thể diễn đạt dependency direction ngay ở build:

~~~text
domain/
  src/main/java/...
application/
  src/main/java/...
adapter-persistence/
  src/main/java/...
bootstrap/
  src/main/java/...
~~~

| Module | Được phụ thuộc vào | Không nên phụ thuộc vào |
| --- | --- | --- |
| `domain` | JDK | application, adapter, Spring, ORM |
| `application` | domain, JDK | adapter, Spring, ORM, JDBC |
| `adapter-persistence` | application, domain, JDBC/ORM | — |
| `bootstrap` | application và adapter cần wire | — |

Ví dụ dependency Gradle:

~~~groovy
// application/build.gradle
plugins { id 'java-library' }
dependencies {
    api project(':domain')
    testImplementation 'org.junit.jupiter:junit-jupiter'
}

// adapter-persistence/build.gradle
plugins { id 'java-library' }
dependencies {
    implementation project(':application')
    implementation 'org.springframework.boot:spring-boot-starter-jdbc'
}
~~~

Nếu `application` cần Spring/JDBC để biên dịch, dependency graph của build đã cho thấy lõi chưa độc lập. Tách module tạo rào chắn mạnh hơn quy ước package đơn thuần: adapter không thể bị import ngầm nếu build không cho application nhìn thấy module adapter.

## 8. Ma trận bằng chứng và giới hạn

| Kiểm tra | Chứng minh | Không chứng minh |
| --- | --- | --- |
| Domain unit test | Entity chạy và bảo vệ invariant bằng Java thuần | Mapping database |
| Use-case unit test với fake | Policy chạy không cần Spring/database | SQL, transaction hoặc HTTP |
| ArchUnit | Không có dependency bytecode thuộc nhóm bị cấm | Use case có logic nghiệp vụ đúng |
| Module build | Dependency compile-time giữa module đi đúng hướng | Cấu hình runtime production |
| Adapter integration test | ORM/JDBC mapping, query và transaction | Tính độc lập của core nếu chỉ chạy test này |
| End-to-end | Wiring và hành vi của luồng tích hợp | Mọi invariant hoặc mọi dependency direction |

Không dùng một loại test thay cho loại khác. Một ứng dụng có thể có integration test xanh nhưng domain vẫn bị gắn với JPA; ngược lại, core có thể độc lập nhưng adapter SQL vẫn sai.

## 9. Checklist review

- [ ] Entity không có annotation/base class/lifecycle của ORM.
- [ ] Use case không import Spring, JDBC, ORM, HTTP client hoặc security context.
- [ ] Output port được định nghĩa trong application và chỉ mô tả nhu cầu của use case.
- [ ] Dependency được truyền qua constructor; không dùng service locator/static context.
- [ ] Domain và use-case test chạy mà không khởi động framework hoặc database.
- [ ] Fake kiểm tra được kết quả và side effect quan trọng.
- [ ] ArchUnit hoặc module build ngăn dependency hướng ra ngoài.
- [ ] Adapter integration test riêng xác minh persistence và framework mapping.

## Ghi nhớ

**Cách kiểm tra mạnh nhất là vừa chạy entity/use case độc lập, vừa khóa dependency direction bằng architecture test hoặc module boundary.** Domain bảo vệ invariant; use case điều phối qua port; adapter mới biết framework và database.

Khi unit test lõi có thể chạy bằng Java thuần, không cần container hay database, nhóm có bằng chứng rằng chính sách nghiệp vụ không bị ràng buộc vào công nghệ triển khai. Adapter vẫn cần integration test riêng để chứng minh phần kết nối hoạt động đúng.
