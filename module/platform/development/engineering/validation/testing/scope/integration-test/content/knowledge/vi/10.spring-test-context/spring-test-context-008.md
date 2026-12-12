# Proxy, AOP và khác biệt giữa gọi bean với tạo đối tượng thủ công

> **Chương:** Spring TestContext  
> **Phạm vi module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và các phụ thuộc bên ngoài. Bài minh họa với Java, JUnit Jupiter, Spring TestContext, PostgreSQL Testcontainers, fixture, transaction, cô lập dữ liệu và vận hành ổn định trong CI.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích cách Spring tạo và quản lý bean; phân biệt **đối tượng đích (target)** với **proxy** mà code bên ngoài có thể đang gọi.
2. Nhận biết những hành vi do AOP cung cấp như `@Transactional`, `@Async`, `@Cacheable`, method validation và retry, đồng thời hiểu rằng mỗi cơ chế phải được bật/cấu hình tương ứng.
3. Giải thích vì sao `new SomeService(...)`, `@InjectMocks` hoặc self-invocation có thể bỏ qua transaction advice dù method có annotation.
4. Viết integration test so sánh cùng một luồng ghi PostgreSQL qua **bean do Spring inject** và qua **đối tượng tạo thủ công**, dùng JUnit + Testcontainers để quan sát commit/rollback thật.
5. Xác định ranh giới HTTP, thread, message listener và propagation của transaction, tránh kết luận sai do rollback mặc định của test.
6. Đề xuất tổ chức mã test đúng mục tiêu: unit test kiểm tra logic trực tiếp; Spring integration test kiểm tra proxy, transaction và dependency thật.

## 2. Vì sao một method giống nhau nhưng test cho kết quả khác?

Giả sử service có method:

~~~java
@Transactional
public void createThenFail(String requestKey) {
    jdbc.update("insert into bookings ...");
    throw new IllegalStateException("Simulated failure");
}
~~~

Kỳ vọng nghiệp vụ: nếu exception xảy ra **trước commit** thì không còn booking trong PostgreSQL. Tuy nhiên, kết quả khác nhau tùy **đường đi của lời gọi**:

~~~java
// Trường hợp A: lấy bean được Spring quản lý (thường là proxy).
@Autowired BookingService bookingService;
bookingService.createThenFail(key);

// Trường hợp B: tự tạo đối tượng Java; không có Spring AOP tự động.
BookingService manual = new BookingService(jdbcTemplate);
manual.createThenFail(key);
~~~

Trong **proxy-based transaction management** thông thường, lời gọi A đi qua transaction interceptor nên Spring mở/điều phối transaction và rollback khi method ném unchecked exception. Lời gọi B chạy trực tiếp trên object không được Spring post-process; annotation trên method **không tự sinh transaction**. Nếu JDBC connection ở chế độ auto-commit và không có transaction khác, lệnh `INSERT` có thể được commit trước khi exception xuất hiện.

Sự khác nhau không nằm ở cú pháp của `@Transactional` mà ở **cơ chế runtime có thật được kích hoạt bởi Spring proxy**. Một unit test dùng `new` có thể kiểm tra đúng logic thuần nhưng **không thể tự chứng minh** transaction, security, caching hoặc retry do Spring AOP thực thi.

## 3. Bean, ApplicationContext và proxy là gì?

**Bean** là object được Spring container tạo ra hoặc đăng ký, quản lý vòng đời và dependency injection. Spring có thể áp dụng `BeanPostProcessor` và AOP infrastructure để đối tượng được đưa ra cho các bean khác là một **proxy** thay vì target trực tiếp.

**Proxy** là đối tượng đứng giữa caller và target. Nó có thể chạy các interceptor/advice trước, quanh hoặc sau lời gọi target. Với `@Transactional`, interceptor xác định transaction manager, propagation, rollback rules và hoàn tất transaction theo kết quả của method.

~~~mermaid
sequenceDiagram
    participant T as JUnit test / Controller
    participant P as Spring-managed proxy
    participant X as TransactionInterceptor
    participant S as Target BookingService
    participant DB as PostgreSQL
    T->>P: createThenFail(key)
    P->>X: intercept invocation
    X->>X: begin / join transaction
    X->>S: invoke target method
    S->>DB: INSERT booking (chưa commit)
    S--xX: IllegalStateException
    X->>DB: ROLLBACK
    X--xT: propagate exception
~~~

Nếu tạo thủ công, đường đi không có proxy:

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant S as new BookingService(jdbc)
    participant DB as PostgreSQL
    T->>S: createThenFail(key)
    S->>DB: INSERT booking
    DB-->>S: commit từng statement nếu auto-commit
    S--xT: IllegalStateException
    Note over DB: Không có transaction advice để rollback statement đã commit
~~~

**Lưu ý:** sơ đồ thứ hai giả định không có transaction bên ngoài và JDBC dùng auto-commit. Một đối tượng tạo thủ công vẫn có thể tham gia transaction do caller mở bằng `TransactionTemplate`, nhưng **annotation trên object thủ công không phải nguồn khởi tạo transaction đó**. Vì vậy khi thiết kế test phải khai báo rõ điều kiện transaction ban đầu.

### 3.1. Spring tạo proxy theo cách nào?

Spring AOP thường dùng một trong hai cơ chế:

| Cơ chế | Đặc điểm | Hệ quả khi test |
|---|---|---|
| **JDK dynamic proxy** | Proxy triển khai interface mà target công bố | Caller thường phụ thuộc interface; không nên ép kiểu proxy về implementation class nếu proxy chỉ có interface |
| **Class-based proxy (CGLIB)** | Tạo subclass proxy của target | Method `final` không thể bị override để advice; class `final` cũng có giới hạn proxy kiểu subclass |

Việc chọn proxy interface hay class phụ thuộc cấu hình Spring/AOP và cơ chế advisor tương ứng. Đừng mặc định mọi bean đều là proxy, hoặc mọi proxy đều subclass. `private` method không thể trở thành điểm intercept thông thường qua proxy; các method `public` trên service là lựa chọn rõ ràng nhất cho ví dụ transaction. Với Spring 6.x, một số non-public method có thể được hỗ trợ khi dùng class-based proxy trong cấu hình thích hợp; không nên suy diễn rằng tất cả method non-public đều được advice ở mọi kiểu proxy.

Spring AOP proxy chỉ intercept những lời gọi **đi qua reference proxy**. Nếu ứng dụng sử dụng AspectJ weaving thay cho proxy mode, quy tắc intercept có thể khác; bài này tập trung vào **proxy-based AOP mặc định thường gặp**.

### 3.2. `@SpringBootTest` không tự biến mọi object thành bean

~~~java
@SpringBootTest
class ExampleIT {
    @Autowired BookingService managed;  // Reference do Spring cung cấp.

    @Test
    void sample() {
        BookingService manual = new BookingService(jdbcTemplate);
        // manual vẫn chỉ là object được tạo bằng new.
    }
}
~~~

Ngay cả khi JUnit test chạy bên trong Spring TestContext, một object được tạo bằng `new` không tự nhận dependency injection, transaction advice, AOP proxy hay lifecycle callbacks của container. Spring context tồn tại **không có nghĩa** mọi object trong JVM đều do context quản lý.

## 4. Những hành vi dễ bị bỏ qua khi không đi qua proxy

| Tính năng | Điều kiện để có hiệu lực | Rủi ro khi `new`/self-invocation |
|---|---|---|
| `@Transactional` | Có transaction management, advisor và transaction manager phù hợp; lời gọi đi qua proxy | Không mở transaction theo annotation; `REQUIRES_NEW`, rollback rules không được áp dụng ở lời gọi bị bỏ qua |
| `@Async` | Đã bật và cấu hình async execution, ví dụ `@EnableAsync` trong proxy mode | Method có thể chạy đồng bộ, không chuyển sang executor như mong đợi |
| `@Cacheable` | Cache infrastructure được bật, ví dụ `@EnableCaching` | Cache interceptor không chạy; test đo cache hit/miss sai |
| `@Retryable` | Có Spring Retry và cấu hình `@EnableRetry`/advisor phù hợp | Không retry hoặc không áp dụng chính sách backoff như cấu hình |
| Method validation | Bean được đánh dấu và processor/cấu hình validation phù hợp, ví dụ `@Validated` | Ràng buộc trên method arguments/return value có thể không được intercept |
| Security method advice | Method security được bật, annotation và advisor phù hợp | Bỏ qua kiểm tra authorization ở method boundary |
| Custom aspect | Pointcut khớp và bean đã được Spring proxy | Logging, audit, metrics hoặc policy trong aspect không được kích hoạt |

Không phải annotation trong bảng nào cũng tự hoạt động chỉ vì dependency có trên classpath. Test phải kiểm tra **cấu hình đã bật**; ví dụ `@Async` thông thường cần bật async support, `@Cacheable` cần caching support, `@Retryable` cần Spring Retry. Với transaction, Spring Boot có thể tự cấu hình transaction management khi điều kiện phù hợp, nhưng test vẫn phải có transaction manager cho datasource cần kiểm chứng.

**Quy tắc thực dụng:** nếu mục tiêu test nằm ở một advice, hãy gọi **Spring-managed bean qua đường đi production tương đương**. Nếu test chỉ cần logic xử lý trong method và advice không phải phạm vi, test thuần với Mockito hoặc object thủ công có thể hợp lý.

## 5. Ví dụ tích hợp: cùng mã, khác kết quả commit/rollback

### 5.1. Giả định môi trường và hợp đồng

Ứng dụng ví dụ dùng:

- Java 17+, JUnit Jupiter, AssertJ, Spring Boot 3.1+ và Spring JDBC.
- PostgreSQL thực thi qua Testcontainers; Docker daemon cho phép khởi tạo container.
- Spring Boot Test và `spring-boot-testcontainers` để kết nối datasource bằng `@ServiceConnection`.
- Migration trong ứng dụng tạo bảng `bookings` trước khi test.
- Service dùng JDBC thuần và Spring transaction manager tương ứng. Test **không** được đánh dấu `@Transactional` và không có ambient transaction từ test.

Schema minh họa:

~~~sql
-- Ví dụ migration thuộc ứng dụng; không phải SQL cần chạy thủ công trong test.
create table bookings (
    id uuid primary key,
    request_key varchar(120) not null unique,
    status varchar(40) not null
);
~~~

Mục tiêu quan sát rất cụ thể:

1. Gọi **Spring bean đã được advice** → runtime exception → không có row đã commit.
2. Gọi **object tạo thủ công**, trong điều kiện `JdbcTemplate` không ở trong transaction và datasource mặc định auto-commit → runtime exception nhưng row đã được commit.

Trường hợp thứ hai là **minh họa bẫy**, không phải hành vi production được khuyến nghị. Test phải cleanup row của mình để không làm nhiễm bài test khác.

### 5.2. Service production cần kiểm chứng

~~~java
// src/main/java/com/example/booking/BookingService.java
package com.example.booking;

import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BookingService {

    private final JdbcTemplate jdbc;

    public BookingService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void createThenFail(String requestKey) {
        jdbc.update(
            "insert into bookings(id, request_key, status) values (?, ?, ?)",
            UUID.randomUUID(), requestKey, "PENDING");

        // Mô phỏng lỗi sau lệnh INSERT, trước commit của transaction.
        throw new IllegalStateException("forced failure before commit");
    }
}
~~~

Trong production thực, không nên để method cố ý ném exception như ví dụ; đây là một **service minh họa để giải thích transaction advice**. Khi áp dụng cho feature thật, dùng fault injection kiểm soát ở dependency hoặc một đường lỗi nghiệp vụ hợp lệ, thay vì thêm lỗi cố ý vào production.

### 5.3. Cấu hình PostgreSQL Testcontainers

~~~java
// src/test/java/com/example/booking/PgIntegrationConfig.java
package com.example.booking;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
public class PgIntegrationConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

`@ServiceConnection` cung cấp connection details từ container do Spring quản lý thay vì hard-code `localhost:5432`. Với phiên bản/configuration khác, có thể dùng `@DynamicPropertySource` và lifecycle `@Container` tương ứng; quan trọng là datasource của application và `JdbcTemplate` trong test đều trỏ đến **cùng PostgreSQL test**.

### 5.4. JUnit integration test phân biệt bean và object thủ công

~~~java
// src/test/java/com/example/booking/BookingProxyIT.java
package com.example.booking;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.aop.support.AopUtils;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest
@Import(PgIntegrationConfig.class)
class BookingProxyIT {

    @Autowired BookingService managedService;
    @Autowired JdbcTemplate jdbc;

    private long bookingCount(String key) {
        Long count = jdbc.queryForObject(
            "select count(*) from bookings where request_key = ?",
            Long.class, key);
        return count;
    }

    @Test
    void springManagedBeanRollsBackOnRuntimeException() {
        String key = "it-proxy-" + UUID.randomUUID();

        // Given: không có row cho key riêng của test.
        assertThat(bookingCount(key)).isZero();
        assertThat(AopUtils.isAopProxy(managedService)).isTrue();

        // When: gọi qua proxy, Spring tạo transaction.
        assertThatThrownBy(() -> managedService.createThenFail(key))
            .isInstanceOf(IllegalStateException.class)
            .hasMessageContaining("forced failure");

        // Then: transaction đã rollback, không có row đã commit.
        assertThat(bookingCount(key)).isZero();
    }

    @Test
    void manuallyConstructedServiceBypassesTransactionalAdvice() {
        String key = "it-manual-" + UUID.randomUUID();
        BookingService manual = new BookingService(jdbc);

        // Given: không có transaction do test tự mở;
        // giả định datasource dùng JDBC auto-commit.
        assertThat(bookingCount(key)).isZero();
        assertThat(AopUtils.isAopProxy(manual)).isFalse();

        try {
            // When: annotation trên target không tự khởi tạo transaction.
            assertThatThrownBy(() -> manual.createThenFail(key))
                .isInstanceOf(IllegalStateException.class);

            // Then: INSERT có thể đã commit trước exception.
            assertThat(bookingCount(key)).isEqualTo(1);
        } finally {
            // Dọn đúng dữ liệu riêng của test, ngay cả khi assertion lỗi.
            jdbc.update(
                "delete from bookings where request_key = ?", key);
        }
    }
}
~~~

**Điều kiện quan trọng:** ví dụ `manual` chỉ dự đoán `count == 1` khi không có transaction bao ngoài và kết nối thực thi statement ở chế độ auto-commit. Nếu ứng dụng thay đổi cấu hình datasource/transaction hoặc test được bọc `@Transactional`, kết quả phải được diễn giải lại. Ví dụ test đầu dựa vào transaction manager đúng datasource và rollback mặc định với unchecked exception. Vì vậy, không copy assertion này vào một môi trường không rõ transaction context rồi coi đó là chân lý bất biến.

Với class ở package khác hoặc application root không scan `BookingService`, cần cấu hình `@Import`/component scan đúng. Bài viết giả định ứng dụng Spring Boot thật đã tạo và đăng ký service như thông thường; các snippet không phải một project độc lập có thể chạy mà không có ứng dụng/migration tương ứng.

### 5.5. Bằng chứng của test này và giới hạn

| Kiểm chứng | Có bằng chứng trong ví dụ? | Giới hạn |
|---|---|---|
 Spring-managed bean được AOP proxy | Có: `AopUtils.isAopProxy` | Chỉ cho biết có proxy, không chứng minh mọi advisor mong muốn đều có |
 Runtime exception dẫn đến rollback | Có: query PostgreSQL sau khi method kết thúc | Đúng với transaction manager, rollback rules và đường đi đang test |
 Object tạo thủ công không có proxy | Có: `new` + `isAopProxy == false` | Object vẫn có thể tham gia transaction do caller mở bên ngoài |
 Spring JDBC và database thật tương tác | Có: SQL insert/query qua PostgreSQL Testcontainers | Không chứng minh HTTP controller, Kafka hoặc consumer |
 Hành vi API nghiệp vụ của sản phẩm | Chưa | Cần test qua controller/service thật với lỗi nghiệp vụ và assertion bổ sung |

## 6. Self-invocation: lời gọi nội bộ có thể bỏ qua advice

Ngay cả khi service là Spring bean, một method gọi method khác **trên chính object đó** bằng `this` thường không đi lại qua proxy:

~~~java
@Service
public class InventoryService {

    private final JdbcTemplate jdbc;

    public InventoryService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public void adjustThenFail(String sku) {
        // Self-invocation: không đi qua transactional proxy của method dưới.
        persistThenFail(sku);
    }

    @Transactional
    public void persistThenFail(String sku) {
        jdbc.update("update inventory set available = available - 1 " +
                    "where sku = ?", sku);
        throw new IllegalStateException("force failure");
    }
}
~~~

Nếu test inject `InventoryService` proxy rồi gọi `adjustThenFail(sku)`, lời gọi từ ngoài đi vào method **không gắn transaction**. Bên trong, `persistThenFail` được gọi trực tiếp trên target, không được transaction interceptor áp dụng cho method đó. Với JDBC auto-commit và không có transaction khác, việc giảm tồn kho có thể đã được commit trước exception.

Tuy nhiên, nếu method bên ngoài **đã có một transaction** do một proxy khác khởi tạo, lệnh JDBC bên trong vẫn có thể nằm trong transaction đó. Điều bị bỏ qua là **advice của lời gọi nội bộ**, không phải mọi transaction đang tồn tại đều biến mất. Ví dụ `@Transactional(propagation = REQUIRES_NEW)` trên method nội bộ sẽ **không mở transaction mới** khi bị self-invocation, dù outer transaction vẫn có thể tồn tại.

### 6.1. Cách sửa ưu tiên: tách trách nhiệm sang bean khác

~~~java
@Service
public class InventoryCoordinator {
    private final InventoryWriter writer;

    public InventoryCoordinator(InventoryWriter writer) {
        this.writer = writer;
    }

    public void adjustThenFail(String sku) {
        // Gọi một bean khác thông qua reference Spring inject.
        writer.persistThenFail(sku);
    }
}

@Service
public class InventoryWriter {
    private final JdbcTemplate jdbc;

    public InventoryWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void persistThenFail(String sku) {
        jdbc.update("update inventory set available = available - 1 " +
                    "where sku = ?", sku);
        throw new IllegalStateException("force failure");
    }
}
~~~

Trong cấu hình có transaction advice, `InventoryCoordinator` gọi reference `InventoryWriter` được Spring inject qua proxy; lời gọi `persistThenFail` có thể được intercept. Cấu trúc này thường dễ đọc/test hơn việc inject chính bean vào nó hoặc gọi `AopContext.currentProxy()`, vốn phụ thuộc cấu hình proxy exposure và dễ tạo coupling với AOP framework.

### 6.2. Có cần biến mọi method thành một bean riêng?

Không. Nếu nội bộ chỉ thực hiện các thao tác thuộc **cùng transaction** và chỉ entry point public là boundary, đặt `@Transactional` trên method entry point có thể đơn giản hơn:

~~~java
@Transactional
public void adjustInventory(String sku) {
    validate(sku);      // self call là helper logic, không cần advice riêng.
    updateStock(sku);   // vẫn tham gia transaction đã mở ở entry point.
}
~~~

Chỉ tách bean khi method cần **interceptor hoặc propagation độc lập**, ví dụ `REQUIRES_NEW`, cache, retry, async hoặc security kiểm tra ở boundary riêng. Không nên lạm dụng AOP để che luồng nghiệp vụ khó hiểu.

## 7. Bẫy thường gặp khi dùng AOP trong test

| Tình huống | Điều dễ tưởng nhầm | Giải thích và cách kiểm chứng |
|---|---|---|
| Test dùng `@InjectMocks` trên service | `@Transactional` vẫn tự rollback | Mockito tạo object, không tự áp Spring transaction proxy; test unit phù hợp để kiểm tra logic |
| Test gọi `new Service(repository)` | Spring đã khởi động nên AOP tự áp dụng | `new` không đi qua Spring container; test bằng bean inject nếu muốn kiểm tra advice |
| `@Transactional` được đặt trên private method | Method sẽ có transaction riêng | Private method không được intercept theo cơ chế proxy thông thường |
| Method transactional được gọi từ cùng class | Spring bắt mọi lời gọi cùng object | Self-invocation bỏ qua proxy; sửa entry point hoặc tách bean |
| Method/class `final` với class-based proxy | Proxy có thể override mọi method | Không thể override final method; cần chọn proxy/thiết kế phù hợp |
| Test mock transaction manager/data source | Đã kiểm tra rollback PostgreSQL | Mock verification không phải bằng chứng transaction DB thật |
| Catch exception bên trong transactional method rồi return | Runtime exception luôn làm transaction rollback | Nếu lỗi bị bắt và không đánh dấu rollback, interceptor có thể commit |
| Checked exception | Mọi exception đều rollback mặc định | Cấu hình mặc định phổ biến rollback với `RuntimeException`/`Error`; cần `rollbackFor` khi hợp đồng yêu cầu checked exception rollback |
| `@Transactional(REQUIRES_NEW)` trên method tự gọi | Luôn tạo transaction mới | Self-invocation không áp dụng propagation của method nội bộ |
| `@PostConstruct` gọi transactional method cùng bean | Transaction advice đã sẵn sàng cho self-call | Lifecycle/self-invocation không phải lời gọi external qua proxy |

Các quy tắc rollback có thể được cấu hình và một số phiên bản Spring mới hỗ trợ thay đổi default rollback policy. Test cần bám vào **cấu hình và hợp đồng của dự án**, thay vì suy diễn chỉ từ annotation hoặc loại exception.

## 8. Spring TestContext và Mockito: chọn đúng mức kiểm thử

### 8.1. Unit test gọi object thuần

~~~java
@ExtendWith(MockitoExtension.class)
class BookingServiceUnitTest {
    @Mock JdbcTemplate jdbc;
    @InjectMocks BookingService service;

    @Test
    void writesThenThrows() {
        assertThatThrownBy(() -> service.createThenFail("key-1"))
            .isInstanceOf(IllegalStateException.class);
        verify(jdbc).update(anyString(), any(), any(), any());
    }
}
~~~

Đây là ví dụ **unit test**, phụ thuộc `MockitoExtension` và Mockito matchers/import phù hợp. Nó xác minh lời gọi JDBC và exception, nhưng không chứng minh SQL được database chấp nhận, statement đã commit/rollback hay proxy hoạt động. Việc có annotation `@Transactional` trong class không biến nó thành integration test.

### 8.2. Spring integration test lấy bean từ context

~~~java
@SpringBootTest
@Import(PgIntegrationConfig.class)
class BookingServiceIntegrationIT {
    @Autowired BookingService service;
    @Autowired JdbcTemplate jdbc;

    // Invoke service; query PostgreSQL thật trước khi kết luận.
}
~~~

Trong Spring TestContext, dependency injection cho test qua `@Autowired` (hoặc hỗ trợ tương đương) lấy bean từ container; advisor, proxy và transaction manager có cơ hội vận hành như cấu hình ứng dụng. Test vẫn cần kiểm tra rằng datasource không bị thay bằng mock hoặc database trong bộ nhớ khác production nếu mục tiêu là PostgreSQL.

**Mock trong Spring context** (ví dụ cơ chế override bean để dùng Mockito) có thể hợp lý cho **dependency ngoài phạm vi**, nhưng nếu override chính target/service cần kiểm chứng thành mock thì test không còn đi qua transaction code của nó. Khi dùng mock bean, phải nói rõ boundary nào đang thật, boundary nào đã bị giả lập.

### 8.3. Các annotation test không tự thay thế nhau

| Cách khởi tạo | Có Spring-managed bean/proxy? | Có database thật? | Mục tiêu phù hợp |
|---|---|---|---|
| `new Service(...)` | Không, trừ khi caller tự bọc proxy | Chỉ khi tự cấp dependency DB thật | Logic đơn lẻ hoặc kiểm soát manual |
| Mockito `@InjectMocks` | Không tự có Spring proxy | Thường không; dependency mock | Unit test |
| `@SpringBootTest` + `@Autowired` | Có, nếu bean/advisor được cấu hình | Không tự động; phụ thuộc datasource test | Integration Spring context |
| `@DataJpaTest` với Testcontainers | Bean JPA/repository trong slice test; service có thể không được load | Có thể có PostgreSQL thật | Repository, transaction persistence |
| `@SpringBootTest(RANDOM_PORT)` | Controller/service bean theo server context | Có nếu cấu hình datasource thật | HTTP qua network + service/DB |

**Không coi `@SpringBootTest` là bảo chứng mọi thứ đều thật.** Việc thay bean bằng mock, test context slice, profile test khác, transaction rollback và dependency HTTP stub đều làm thay đổi ranh giới kiểm chứng.

## 9. Transaction của test khác với transaction của service

Một bẫy quan trọng của Spring TestContext là đặt `@Transactional` trên method test:

~~~java
@SpringBootTest
@Transactional
class OrderIntegrationIT {
    // Test-managed transaction có thể rollback khi test kết thúc.
}
~~~

Test-managed transaction giúp dọn dữ liệu cho một số repository test, nhưng có thể che mất mục tiêu **“service đã commit thật”**. Với request qua `MockMvc` trong cùng process, các thao tác ứng dụng có thể tham gia transaction đang gắn với test thread tùy propagation; query trong test nhìn thấy uncommitted state, rồi Spring rollback cuối test. Bài test có thể PASS dù hành vi after-commit không hề chạy.

Với `@SpringBootTest(webEnvironment = RANDOM_PORT)`, request được xử lý trong **server thread**; transaction của test thread **không tự bao trùm** transaction của server. Với Kafka listener/`@Async` cũng tương tự: transaction thread-local không tự lan sang thread khác.

### 9.1. Chọn chiến lược đúng với mục tiêu

| Mục tiêu | Transaction/fixture gợi ý | Điểm quan sát |
|---|---|---|
| Kiểm tra repository query/constraint | Có thể dùng transaction test-managed rollback khi phù hợp | Query trong phạm vi repository test |
| Chứng minh service rollback khi exception | Không bọc test trong transaction rollback che kết quả | Query bằng connection/transaction độc lập sau method |
| Chứng minh API đã commit đơn | Fixture seed commit trước request, request đi qua service thật | Query sau request hoàn tất |
| Chứng minh `AFTER_COMMIT` event | Transaction thực sự commit; không rollback toàn test trước mốc event | Outbox/broker/consumer theo oracle |
| Chứng minh consumer idempotent | Broker và database downstream thật | Side effect cuối, đã xử lý duplicate event |

`@TransactionalEventListener(phase = AFTER_COMMIT)` cần có transaction thực sự được commit để chạy theo ý nghĩa đó. Một test chỉ rollback ở cuối có thể không kích hoạt listener như production; đừng kết luận listener bị hỏng từ một môi trường test tạo sai ranh giới.

### 9.2. `@Transactional` không phải transaction phân tán

Database transaction không tự rollback HTTP call, message Kafka, email hoặc ghi ở một service khác. Nếu gửi event ra broker trước DB commit rồi service rollback, event có thể đã được broker nhận. Mô hình transactional outbox — ghi event vào cùng DB transaction, publisher đẩy sau commit — giúp giảm rủi ro dual-write không nguyên tử, nhưng vẫn cần test về at-least-once delivery và idempotent consumer.

## 10. Từ lời gọi bean đến kiểm thử API và messaging

### 10.1. API phải gọi bean được Spring inject

~~~java
@RestController
@RequestMapping("/bookings")
class BookingController {
    private final BookingService bookingService;

    BookingController(BookingService bookingService) {
        this.bookingService = bookingService;
    }

    @PostMapping("/simulate-failure")
    ResponseEntity<Void> fail(@RequestBody BookingRequest request) {
        bookingService.createThenFail(request.requestKey());
        return ResponseEntity.status(201).build();
    }
}

record BookingRequest(String requestKey) {}
~~~

Trong đoạn minh họa, controller inject bean qua constructor; exception xảy ra trước dòng return và sẽ được truyền vào cơ chế xử lý lỗi của Spring MVC. **Mã HTTP thực tế phụ thuộc exception handler trong ứng dụng**; không được assert cứng một status nếu hợp đồng error mapping chưa được xác định. Test HTTP có thể dùng `MockMvc` hoặc `RANDOM_PORT`, sau đó query database theo `requestKey` để xác minh rollback.

Nếu controller tự gọi `new BookingService(jdbc)`, nó không dùng reference được Spring inject; transaction advice không được áp dụng vào object mới, và test từ HTTP boundary có thể phát hiện side effect bất thường sau exception.

### 10.2. Messaging listener và async boundary

~~~mermaid
flowchart LR
    API[Controller / API] --> Proxy[Spring proxy]
    Proxy --> Service[Order service]
    Service --> DB[(PostgreSQL)]
    DB --> Outbox[(Outbox)]
    Outbox --> Broker[Kafka]
    Broker --> Listener[Consumer bean]
    Listener --> PayProxy[Payment service proxy]
    PayProxy --> PayDB[(Payment DB)]
~~~

Spring-managed listener và service là các bean, nhưng transaction của API thread không tự lan sang consumer thread. Để kiểm tra transaction của consumer, gọi theo đúng ranh giới listener → service proxy hoặc khởi động broker Testcontainers và quan sát database sau khi listener hoàn tất.

**Không dùng mock invocation count thay cho side effect.** Ví dụ `verify(paymentService).save(...)` không chứng minh payment đã commit; query payment database với event/order ID mới là bằng chứng theo phạm vi consumer integration.

## 11. Kiểm tra proxy và advisor mà không lạm dụng implementation detail

Spring cung cấp `AopUtils` để hỗ trợ chẩn đoán:

~~~java
assertThat(AopUtils.isAopProxy(service)).isTrue();
assertThat(AopUtils.isJdkDynamicProxy(service)).isFalse();
// isCglibProxy chỉ nên assert khi cấu hình yêu cầu class-based proxy.
~~~

Các phép kiểm trên trả thông tin **cấu trúc proxy**, không tự chứng minh một advisor `@Transactional` cụ thể được áp dụng cho đúng method. Bằng chứng mạnh hơn là **hành vi**: lỗi runtime dẫn đến rollback DB, method cache có hit theo hợp đồng hoặc retry gọi dependency đúng số lần.

Nếu cần debug trong một môi trường test:

- Kiểm tra instance bean thực sự được inject, transaction manager và advisor infrastructure.
- Kiểm tra annotation nằm ở method nào, class có `final` hay không và caller có đi qua proxy không.
- Kiểm tra propagation và exception được throw ra ngoài boundary như thế nào.
- Quan sát SQL state/row count sau commit/rollback thay vì chỉ đọc log “transaction started”.

Đừng ép test phụ thuộc mọi chi tiết proxy type nếu sản phẩm chỉ yêu cầu transaction đúng; Spring hoặc cấu hình có thể đổi loại proxy trong khi hành vi vẫn đúng.

## 12. Ma trận tình huống nên có trong integration suite

Giả sử ứng dụng đặt hàng dùng Spring Boot + PostgreSQL và outbox, có thể chia test:

| Case | Given / When | Then quan sát được | Ranh giới |
|---|---|---|---|
| AOP-01 | Gọi bean `BookingService` được inject, lỗi trước commit | Không có booking theo key | Spring bean proxy + PostgreSQL |
| AOP-02 | Gọi object mới bằng `new` trong điều kiện auto-commit | Row có thể commit dù method ném lỗi | Đối chứng bypass proxy |
| AOP-03 | Method không annotated gọi `@Transactional(REQUIRES_NEW)` cùng class | Không có transaction mới như annotation kỳ vọng | Self-invocation |
| AOP-04 | Coordinator gọi một bean writer transactional khác | Transaction/advice được áp dụng theo cấu hình | Bean-to-bean call + PostgreSQL |
| AOP-05 | HTTP controller gọi service proxy, dependency lỗi | HTTP lỗi đúng hợp đồng, không có order/outbox commit sai | MVC/API + service + PostgreSQL |
| AOP-06 | Service commit outbox, publisher chạy | Event đúng correlation được broker nhận | Transaction + broker |
| AOP-07 | Consumer nhận event trùng | Chỉ một hiệu ứng nghiệp vụ downstream | Consumer proxy + database |

Không cần đặt tất cả vào một test E2E. Chọn **ranh giới nhỏ nhất có thể quan sát lỗi mục tiêu**. AOP-02 là bài đối chứng, không nên trở thành kiểm thử thường trực buộc ứng dụng production phải viết thiếu transaction. AOP-03 nên kiểm tra đúng hành vi đang triển khai, không khẳng định “mọi self-invocation đều không dùng được transaction” khi có outer transaction.

## 13. Cách giữ bài test ổn định trong CI

1. **Database thật:** Dùng PostgreSQL Testcontainers khi mục tiêu là commit, FK, unique constraint, isolation hoặc dialect. Không thay bằng mock repository rồi tuyên bố rollback đã được kiểm chứng.
2. **Fixture có owner:** Mỗi test có `requestKey`/UUID riêng; query và cleanup theo owner, không `TRUNCATE` bảng dùng chung khi song song.
3. **Transaction rõ:** Tránh `@Transactional` trên toàn class test có nhiệm vụ kiểm chứng after-commit. Seed dữ liệu trước request và quan sát sau khi transaction hoàn tất.
4. **Context ổn định:** Spring TestContext cache context giữa cấu hình tương đương; không lạm dụng `@DirtiesContext` để dọn dữ liệu. Container lifecycle và datasource phải hợp lệ trong toàn vòng đời context.
5. **Proxy được bật:** Transaction/advisor configuration và bean scan của profile test nên tương thích với boundary production; không mock chính service đang cần kiểm chứng.
6. **Lỗi được kiểm soát:** Dùng fault injection hoặc stub HTTP có điều kiện thay vì dựa vào network/Internet thật để gây lỗi.
7. **Async có mốc kết thúc:** Dùng correlation ID, timeout hữu hạn và polling theo condition thay vì `Thread.sleep` đoán trước.
8. **Log chẩn đoán:** Khi lỗi, ghi request key, event ID, exception, transaction/SQL status và container logs ở mức phù hợp; không log token hay dữ liệu nhạy cảm.
9. **Chạy đúng task:** Bảo đảm Maven/Gradle thực sự discover những class `*IT`; đừng nhầm “build xanh” với “integration suite đã chạy”.
10. **Phân loại lỗi:** Không khởi động được Docker/không pull image là lỗi môi trường; proxy bypass/rollback sai là lỗi cấu hình hoặc hành vi, cần phân tích tách biệt.

## 14. Bài tập thực hành

### Bài tập A — Đọc đường đi lời gọi

Cho service:

~~~java
@Service
class PaymentService {
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void saveAudit(String eventId) { /* insert audit */ }

    public void processEvent(String eventId) {
        saveAudit(eventId);
        throw new IllegalStateException("payment failed");
    }
}
~~~

Hỏi:

1. Nếu controller gọi `paymentService.processEvent(...)`, lời gọi `saveAudit` có tự tạo transaction `REQUIRES_NEW` không?
2. Nếu controller đã chạy trong outer transaction, điều gì thay đổi?
3. Làm thế nào để cố ý lưu audit trong transaction độc lập và kiểm chứng kết quả bằng PostgreSQL?

**Gợi ý:** Trong proxy mode, `saveAudit` là self-invocation nên advice `REQUIRES_NEW` trên method này không được áp dụng. Nếu đã có outer transaction, SQL trong method có thể tham gia outer transaction; nếu không có transaction, SQL có thể auto-commit. Muốn một transaction mới đúng thiết kế, tách `AuditWriter.saveAudit` thành bean riêng và gọi qua Spring-managed reference, hoặc sử dụng `TransactionTemplate` với propagation phù hợp. Khi test, assert đúng row audit nào được commit sau khi outer flow thất bại; luôn dọn dữ liệu theo event ID.

### Bài tập B — Chọn đúng loại test

| Yêu cầu | Kiểu test tối thiểu nên có | Oracle |
|---|---|---|
| Tính phí từ quantity/price đúng | Unit test thuần | Expected amount |
| Runtime exception phải rollback order/outbox | Spring integration + PostgreSQL | Không có row đã commit |
| HTTP mapping lỗi trong transaction | API integration | Status/error body + SQL query |
| Retry HTTP dependency theo policy | Integration HTTP client + stub (và AOP nếu áp dụng) | Request count, outcome, không nhân đôi side effect |
| Kafka consumer ghi payment idempotent | Broker + consumer + database | Chỉ một hiệu ứng payment cho event ID |

**Yêu cầu tự thực hành:** viết một test dùng `@Autowired` service, một test dùng `new`, sau đó thay lời gọi self-invocation bằng lời gọi sang bean `AuditWriter`. Với mỗi bước, giải thích **transaction nào tồn tại, khi nào commit/rollback và phép query nào đủ chứng minh**. Đừng dùng chỉ dấu “service method được gọi” làm oracle cho tính nguyên tử.

### Checklist tự đánh giá

- [ ] Test gọi đúng Spring-managed bean qua boundary cần kiểm chứng.
- [ ] Cấu hình AOP/transaction manager và proxy mode được xác nhận.
- [ ] Không tự tạo service bằng `new` nếu mục tiêu là transaction/async/cache/retry/security advice.
- [ ] Đã kiểm tra self-invocation, method visibility, final method và interface/class proxy khi có biểu hiện lạ.
- [ ] Biết có ambient transaction hay không, propagation và rollback rules là gì.
- [ ] Negative assertion quan sát database sau khi transaction hoàn tất, trước cleanup.
- [ ] Fixture, connection và Testcontainers trỏ cùng môi trường DB kiểm thử.
- [ ] Async/messaging có mốc hoàn tất và correlation ID, không dựa vào sleep cố định.
- [ ] Kết quả test không phụ thuộc thứ tự, dữ liệu còn lại hoặc context tái sử dụng.

## 15. Tổng kết

Trong Spring TestContext, **gọi bean qua Spring proxy** và **gọi object tạo thủ công bằng `new`** có thể cho kết quả khác nhau dù cùng method body và annotation. Proxy/AOP mới là nơi áp dụng nhiều hành vi như transaction, retry, cache hoặc async trong các cấu hình tương ứng; self-invocation, final/private method và test-managed transaction dễ khiến kết luận sai. Hãy chọn đúng đường đi giống production, kiểm chứng trạng thái PostgreSQL **sau ranh giới commit/rollback**, tách fixture và side effect messaging, rồi cô lập dữ liệu bằng Testcontainers và khóa riêng để bộ integration test đáng tin cậy trong CI.
