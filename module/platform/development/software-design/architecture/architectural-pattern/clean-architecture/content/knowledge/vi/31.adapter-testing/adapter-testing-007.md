# Kiểm thử bootstrap và cấu hình Dependency Injection để phát hiện thiếu binding

## 1. Vì sao phải kiểm thử composition root?

Trong Clean Architecture, use case phụ thuộc vào output port; adapter bên ngoài hiện thực port đó. Khi chạy ứng dụng, **composition root** nối các interface với implementation cụ thể bằng Dependency Injection (DI).

Ví dụ, `GetOrderInteractor` cần `OrderReader`, còn `JdbcOrderReader` hiện thực interface này. Nếu cấu hình quên đăng ký adapter, ứng dụng có thể biên dịch thành công nhưng không khởi động được. Nếu đăng ký hai implementation của cùng một port mà không chỉ rõ lựa chọn, Spring không biết phải inject bean nào.

Kiểm thử bootstrap xác nhận object graph có thể được tạo với cấu hình thực tế. Nó phát hiện lỗi wiring trước khi request đầu tiên đi vào hệ thống:

```mermaid
flowchart TB
    ROOT["Composition root / Spring configuration"]
    PORT["OrderReader (application output port)"]
    ADAPTER["JdbcOrderReader (adapter)"]
    USECASE["GetOrderInteractor"]
    ROOT -->|binds| PORT
    PORT -. implemented by .-> ADAPTER
    ROOT -->|constructs| USECASE
    USECASE --> PORT
```

Bài thuộc chương **Kiểm thử adapter** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Module tập trung tách chính sách nghiệp vụ khỏi giao diện, database và framework theo Dependency Rule; người học thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc để hệ thống dễ thay đổi.

Sau bài này, bạn có thể kiểm thử cấu hình Spring bằng `ApplicationContextRunner`, phát hiện thiếu hoặc mơ hồ bean, kiểm tra profile/property condition và phân biệt lỗi bootstrap với lỗi tích hợp database.

## 2. Composition root và hướng phụ thuộc

Composition root là nơi ứng dụng biết các implementation cụ thể và lắp chúng lại. Với Spring, vai trò này thường nằm trong một hoặc nhiều lớp `@Configuration` cùng `@Bean` method.

| Thành phần | Biết về | Trách nhiệm |
| --- | --- | --- |
| Domain | Quy tắc và kiểu nghiệp vụ | Không biết Spring/DI |
| Application use case | Input/output port | Chỉ phụ thuộc interface |
| Adapter | Framework, database, broker | Hiện thực port |
| Composition root | Use case và adapter cụ thể | Tạo và kết nối object graph |

Dependency Rule vẫn áp dụng cho source code: application không import `JdbcOrderReader` để tự tạo nó. Composition root ở vòng ngoài có thể import cả `GetOrderInteractor` lẫn `JdbcOrderReader`, sau đó inject adapter qua interface `OrderReader`.

Constructor injection giúp các dependency bắt buộc được thể hiện ngay trong constructor. Nếu thiếu binding, DI container báo lỗi lúc khởi động thay vì để object ở trạng thái chưa hoàn chỉnh.

## 3. Ví dụ wiring tối thiểu

Các ví dụ dùng Java 17, Spring Boot 3 và Spring JDBC. Mỗi khối code là một tệp riêng.

### 3.1. Domain và application port

```java
// example/domain/OrderId.java
package example.domain;

public record OrderId(String value) {
    public OrderId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Order ID không hợp lệ");
        }
    }
}
```

```java
// example/domain/Order.java
package example.domain;

public record Order(OrderId id, String status) {}
```

```java
// example/application/OrderReader.java
package example.application;

import example.domain.Order;
import example.domain.OrderId;
import java.util.Optional;

/** Output port: application cần đọc đơn hàng theo ID. */
public interface OrderReader {
    Optional<Order> findById(OrderId id);
}
```

```java
// example/application/GetOrderInputPort.java
package example.application;

import example.domain.Order;
import example.domain.OrderId;
import java.util.Optional;

public interface GetOrderInputPort {
    Optional<Order> find(OrderId id);
}
```

```java
// example/application/GetOrderInteractor.java
package example.application;

import example.domain.Order;
import example.domain.OrderId;
import java.util.Objects;
import java.util.Optional;

public final class GetOrderInteractor implements GetOrderInputPort {
    private final OrderReader orders;

    public GetOrderInteractor(OrderReader orders) {
        this.orders = Objects.requireNonNull(orders, "orders");
    }

    @Override
    public Optional<Order> find(OrderId id) {
        Objects.requireNonNull(id, "id");
        return orders.findById(id);
    }
}
```

Application chỉ biết `OrderReader`. Nó không cần biết adapter sử dụng JDBC, JPA hay một API bên ngoài.

### 3.2. Adapter hiện thực output port

```java
// example/adapter/jdbc/JdbcOrderReader.java
package example.adapter.jdbc;

import example.application.OrderReader;
import example.domain.Order;
import example.domain.OrderId;
import java.util.Optional;
import java.util.Objects;
import org.springframework.jdbc.core.JdbcTemplate;

public final class JdbcOrderReader implements OrderReader {
    private static final String SQL = """
            SELECT id, status
            FROM orders
            WHERE id = ?
            """;

    private final JdbcTemplate jdbc;

    public JdbcOrderReader(JdbcTemplate jdbc) {
        this.jdbc = Objects.requireNonNull(jdbc, "jdbc");
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return jdbc.query(SQL, rs -> {
            if (!rs.next()) {
                return Optional.empty();
            }
            return Optional.of(new Order(
                    new OrderId(rs.getString("id")),
                    rs.getString("status")));
        }, id.value());
    }
}
```

Adapter phụ thuộc Spring JDBC; đó là điều chấp nhận được ở vòng ngoài. Interface mà adapter hiện thực vẫn thuộc application, nên chiều phụ thuộc source code hướng vào trong.

### 3.3. Đăng ký binding ở composition root

```java
// example/bootstrap/OrderModuleConfiguration.java
package example.bootstrap;

import example.adapter.jdbc.JdbcOrderReader;
import example.application.GetOrderInputPort;
import example.application.GetOrderInteractor;
import example.application.OrderReader;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration(proxyBeanMethods = false)
public class OrderModuleConfiguration {
    @Bean
    @Profile("!postgres")
    OrderReader orderReader(JdbcTemplate jdbcTemplate) {
        return new JdbcOrderReader(jdbcTemplate);
    }

    @Bean
    GetOrderInputPort getOrderInputPort(OrderReader orderReader) {
        return new GetOrderInteractor(orderReader);
    }
}
```

Spring giải quyết tham số của từng `@Bean` method từ container. Khi không có bean `JdbcTemplate` hoặc `OrderReader` tương ứng, context không thể hoàn tất việc tạo bean phụ thuộc.

Ứng dụng có thể component-scan package chứa configuration hoặc import configuration từ một package khác:

```java
// example/Application.java
package example;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class Application {
    public static void main(String[] args) {
        SpringApplication.run(Application.class, args);
    }
}
```

Trong ví dụ này, `@SpringBootApplication` quét package gốc `example` nên tìm thấy `example.bootstrap.OrderModuleConfiguration`. Nếu configuration nằm ngoài package scan, thêm `@Import(OrderModuleConfiguration.class)` vào application class. Chọn component scan hoặc explicit import theo vị trí module, tránh đăng ký cùng cấu hình bằng hai cơ chế.

## 4. Kiểm thử cấu hình mà không khởi động toàn bộ ứng dụng

`ApplicationContextRunner` tạo một Spring context nhỏ cho cấu hình được chọn, chạy callback rồi đóng context. Nó phù hợp để kiểm tra wiring, profile và conditional bean mà không cần khởi động web server.

Test cần dependency `spring-boot-starter-test` (hoặc module `spring-boot-test` cùng JUnit 5). Để kiểm tra wiring, ta có thể cung cấp `JdbcTemplate` bằng object rỗng; test không gọi query nên không cần kết nối database.

### 4.1. Binding hợp lệ tạo đủ bean

```java
// test/example/bootstrap/OrderModuleConfigurationTest.java
package example.bootstrap;

import example.application.GetOrderInputPort;
import example.application.OrderReader;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.jdbc.core.JdbcTemplate;
import static org.junit.jupiter.api.Assertions.*;

class OrderModuleConfigurationTest {
    private final ApplicationContextRunner contextRunner =
            new ApplicationContextRunner()
                    .withBean(JdbcTemplate.class, JdbcTemplate::new)
                    .withUserConfiguration(OrderModuleConfiguration.class);

    @Test
    void registersOutputAdapterAndUseCase() {
        contextRunner.run(context -> {
            assertNull(context.getStartupFailure());
            assertNotNull(context.getBean(OrderReader.class));
            assertNotNull(context.getBean(GetOrderInputPort.class));
            assertEquals(1, context.getBeanNamesForType(OrderReader.class).length);
            assertEquals(1,
                    context.getBeanNamesForType(GetOrderInputPort.class).length);
        });
    }

    @Test
    void postgresProfileSelectsExactlyOneReaderBinding() {
        new ApplicationContextRunner()
                .withBean(JdbcTemplate.class, JdbcTemplate::new)
                .withInitializer(context ->
                        context.getEnvironment().setActiveProfiles("postgres"))
                .withUserConfiguration(
                        OrderModuleConfiguration.class,
                        PostgresOrderConfiguration.class)
                .run(context -> {
                    assertNull(context.getStartupFailure());
                    assertEquals(1,
                            context.getBeanNamesForType(OrderReader.class).length);
                });
    }
}
```

Test xác nhận container tạo được graph và mỗi port có đúng một binding. Nó chưa kiểm tra SQL hoặc khả năng kết nối database; đó là trách nhiệm của integration test cho `JdbcOrderReader`.

### 4.2. Phát hiện thiếu binding

Tạo một cấu hình cố ý thiếu `OrderReader`:

```java
// test/example/bootstrap/MissingOrderReaderConfiguration.java
package example.bootstrap;

import example.application.GetOrderInputPort;
import example.application.GetOrderInteractor;
import example.application.OrderReader;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class MissingOrderReaderConfiguration {
    @Bean
    GetOrderInputPort getOrderInputPort(OrderReader orderReader) {
        return new GetOrderInteractor(orderReader);
    }
}
```

Container phải thất bại khi không tìm được bean cho tham số cấu hình:

```java
// test/example/bootstrap/MissingBindingTest.java
package example.bootstrap;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.beans.factory.NoSuchBeanDefinitionException;
import static org.junit.jupiter.api.Assertions.*;

class MissingBindingTest {
    @Test
    void reportsMissingOutputPortBindingAtStartup() {
        new ApplicationContextRunner()
                .withUserConfiguration(MissingOrderReaderConfiguration.class)
                .run(context -> {
                    Throwable failure = context.getStartupFailure();

                    assertNotNull(failure);
                    assertTrue(hasCause(
                            failure, NoSuchBeanDefinitionException.class));
                });
    }

    private static boolean hasCause(
            Throwable error, Class<? extends Throwable> expectedType) {
        for (Throwable current = error;
                current != null;
                current = current.getCause()) {
            if (expectedType.isInstance(current)) {
                return true;
            }
        }
        return false;
    }
}
```

Spring thường bọc lỗi thiếu dependency trong `UnsatisfiedDependencyException`; vì vậy test duyệt chuỗi cause để xác nhận nguyên nhân gốc là `NoSuchBeanDefinitionException`, thay vì phụ thuộc vào message có thể đổi theo phiên bản.

### 4.3. Phát hiện binding mơ hồ

Nếu có hai implementation cùng type và không có chỉ định, Spring có thể báo `NoUniqueBeanDefinitionException`.

```java
// test/example/bootstrap/AmbiguousOrderReaderConfiguration.java
package example.bootstrap;

import example.application.GetOrderInputPort;
import example.application.GetOrderInteractor;
import example.application.OrderReader;
import java.util.Optional;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class AmbiguousOrderReaderConfiguration {
    @Bean
    OrderReader liveOrderReader() {
        return id -> Optional.empty();
    }

    @Bean
    OrderReader archiveOrderReader() {
        return id -> Optional.empty();
    }

    @Bean
    GetOrderInputPort getOrderInputPort(OrderReader reader) {
        return new GetOrderInteractor(reader);
    }
}
```

```java
// test/example/bootstrap/AmbiguousBindingTest.java
package example.bootstrap;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.beans.factory.NoUniqueBeanDefinitionException;
import static org.junit.jupiter.api.Assertions.*;

class AmbiguousBindingTest {
    @Test
    void reportsMultipleCandidatesForOnePort() {
        new ApplicationContextRunner()
                .withUserConfiguration(AmbiguousOrderReaderConfiguration.class)
                .run(context -> {
                    Throwable failure = context.getStartupFailure();
                    assertNotNull(failure);
                    assertTrue(hasCause(
                            failure, NoUniqueBeanDefinitionException.class));
                });
    }

    private static boolean hasCause(
            Throwable error, Class<? extends Throwable> expectedType) {
        for (Throwable current = error;
                current != null;
                current = current.getCause()) {
            if (expectedType.isInstance(current)) return true;
        }
        return false;
    }
}
```

Sửa bằng `@Primary` nếu một implementation là mặc định:

```java
@Bean
@Primary
OrderReader liveOrderReader() {
    return id -> Optional.empty();
}
```

Đoạn trên cần import `org.springframework.context.annotation.Primary` trong configuration class.

Hoặc dùng `@Qualifier` tại điểm inject nếu use case cần implementation cụ thể:

```java
import org.springframework.beans.factory.annotation.Qualifier;

@Bean
GetOrderInputPort getOrderInputPort(
        @Qualifier("liveOrderReader") OrderReader reader) {
    return new GetOrderInteractor(reader);
}
```

Chỉ thêm `@Primary`/`@Qualifier` khi đó là lựa chọn có ý nghĩa trong cấu hình. Nếu hai implementation biểu diễn hai nguồn dữ liệu cần được chọn động theo nghiệp vụ, hãy định nghĩa một abstraction rõ ràng cho việc chọn nguồn thay vì dựa vào tên bean rải rác.

## 5. Profile và conditional configuration

Bean có thể chỉ tồn tại khi profile hoặc property được bật. Ví dụ adapter PostgreSQL chỉ đăng ký trong profile `postgres`:

```java
// example/bootstrap/PostgresOrderConfiguration.java
package example.bootstrap;

import example.adapter.jdbc.JdbcOrderReader;
import example.application.OrderReader;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration(proxyBeanMethods = false)
@Profile("postgres")
class PostgresOrderConfiguration {
    @Bean
    OrderReader orderReader(JdbcTemplate jdbcTemplate) {
        return new JdbcOrderReader(jdbcTemplate);
    }
}
```

Đây là cấu hình cho profile `postgres`; binding mặc định trong `OrderModuleConfiguration` chỉ hoạt động khi profile này không bật (`@Profile("!postgres")`). Nhờ vậy, mỗi profile có đúng một binding. Nếu test không bật profile, bean PostgreSQL không được đăng ký. Dùng `ApplicationContextRunner.withPropertyValues(...)` để kiểm tra property; với profile, kích hoạt profile tương ứng hoặc dùng `@ActiveProfiles` trong Spring test. Nên có test cho profile/property bật, tắt và cấu hình production.

Với `@ConditionalOnProperty`, kiểm tra giá trị bật, tắt và trường hợp property không được khai báo. Đừng để một property tùy chọn vô tình tắt adapter bắt buộc mà không có kiểm tra startup.

## 6. Các lỗi bootstrap khác cần phát hiện

| Lỗi | Dấu hiệu | Cách kiểm tra/sửa |
| --- | --- | --- |
| Thiếu bean | `NoSuchBeanDefinitionException` trong cause chain | Test mỗi port bắt buộc có binding |
| Nhiều bean cùng type | `NoUniqueBeanDefinitionException` | `@Primary`, `@Qualifier` hoặc abstraction chọn adapter |
| Dependency cycle | Context báo circular reference/bean đang tạo | Tách trách nhiệm, đảo chiều qua port hoặc tạo use case điều phối |
| Sai profile/property | Bean không xuất hiện ở môi trường cần dùng | Test ma trận profile/property thực tế |
| Thiếu cấu hình kết nối | `DataSource`/client không tạo được | Kiểm tra properties và secret injection trong bootstrap test phù hợp |
| Scope không tương thích | Singleton giữ reference tới request-scoped bean | Dùng scope proxy/provider hoặc thiết kế lại lifecycle |
| Đăng ký trùng cách | Bean bị tạo hai lần hoặc cấu hình khó đoán | Chọn component scan hoặc explicit `@Bean`/`@Import` rõ ràng |

Không dùng `@Lazy` để che dependency bắt buộc bị thiếu. Lazy initialization có thể trì hoãn lỗi tới request đầu tiên; với binding bắt buộc, fail-fast khi khởi động thường dễ vận hành hơn.

## 7. Phân biệt bootstrap test và adapter integration test

| Loại test | Câu hỏi | Phạm vi |
| --- | --- | --- |
| Bootstrap/configuration test | Object graph có tạo được và port có binding đúng? | Spring context nhỏ, không cần gọi database |
| Adapter integration test | Adapter có giao tiếp đúng với hệ thống ngoài? | JDBC với database test, HTTP client với mock server |
| End-to-end test | Luồng từ entry point tới hạ tầng có hoạt động cùng nhau? | Ứng dụng chạy với cấu hình gần production |

Ví dụ `OrderModuleConfigurationTest` dùng `new JdbcTemplate()` chỉ xác nhận wiring. Để kiểm tra `JdbcOrderReader`, hãy dùng database test (ví dụ Testcontainers hoặc database nhúng tương thích), tạo schema và dữ liệu, rồi xác nhận:

1. ID có row trả đúng `Order`.
2. ID không có row trả `Optional.empty()`.
3. Lỗi SQL được xử lý theo contract.
4. Cấu hình `DataSource` thật có thể khởi tạo.

Không cần chạy tất cả các test qua Spring Boot đầy đủ. Giữ bootstrap test nhỏ để lỗi binding được định vị nhanh; dùng integration test tại đúng adapter cần kiểm chứng.

## 8. Checklist kiểm thử Dependency Injection

1. Mỗi output port bắt buộc có đúng một binding trong cấu hình production?
2. Use case được tạo bằng constructor injection?
3. Composition root là nơi duy nhất biết implementation cụ thể cần nối?
4. Có test khởi tạo cấu hình module và lấy được input port?
5. Có test xác nhận thiếu binding làm context thất bại?
6. Có test cho nhiều implementation cùng type và cách chọn rõ ràng?
7. Profile/property condition được kiểm tra cả bật và tắt?
8. Có phát hiện dependency cycle và scope mismatch?
9. Adapter integration test riêng xác nhận database/client thực sự hoạt động?
10. Test dùng cấu hình gần production, không vô tình thay adapter bắt buộc bằng mock?

## 9. Bài tập tự đánh giá

**Bài tập A — Thiếu binding.** `GetOrderInteractor` cần `OrderReader`, nhưng composition root chỉ đăng ký use case. Context sẽ phản ứng thế nào và test nên kiểm tra gì?

*Gợi ý:* Context không khởi động; kiểm tra `startupFailure` có cause là `NoSuchBeanDefinitionException`.

**Bài tập B — Hai adapter.** Ứng dụng có `JdbcOrderReader` và `CachedOrderReader`, cả hai cùng implement `OrderReader`. Làm sao chọn implementation?

*Gợi ý:* Chọn `@Primary` cho mặc định hoặc `@Qualifier` tại injection point. Nếu cần lựa chọn theo request/ngữ cảnh, thiết kế một port/factory có ý nghĩa nghiệp vụ.

**Bài tập C — Profile.** Adapter chỉ có trong profile `postgres`; test pass ở máy phát triển nhưng production không bật profile. Cần kiểm tra điều gì?

*Gợi ý:* Test cấu hình theo profile production và xác nhận mọi port bắt buộc đều có binding.

**Bài tập D — Phân loại test.** Test context tạo được `JdbcOrderReader` nhưng database chưa chạy. Test đó chứng minh điều gì?

*Gợi ý:* Nó chứng minh DI graph được tạo; không chứng minh SQL, schema, credentials hoặc kết nối database hoạt động.

## 10. Ghi nhớ

**Bootstrap test bảo vệ object graph của ứng dụng.** Composition root nối application port với adapter cụ thể; constructor injection khiến dependency bắt buộc được khai báo rõ và giúp Spring phát hiện thiếu hoặc mơ hồ binding ngay khi tạo context.

Dùng `ApplicationContextRunner` để kiểm tra cấu hình nhỏ, bao gồm binding hợp lệ, thiếu bean, nhiều ứng viên và profile/property condition. Giữ test wiring tách khỏi adapter integration test: tạo được bean không có nghĩa database đã hoạt động. Nhờ kiểm tra đúng boundary, lỗi cấu hình được phát hiện sớm mà application vẫn độc lập với framework DI theo Dependency Rule.
