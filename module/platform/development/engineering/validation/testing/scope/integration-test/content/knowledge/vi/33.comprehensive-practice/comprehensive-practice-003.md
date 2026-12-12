# Kiểm thử luồng HTTP qua controller, service và database

## 1. Mục tiêu: kiểm tra một request thật đi hết qua các lớp ứng dụng

Một integration test có giá trị phải kiểm chứng đúng ranh giới mà nó tuyên bố. Với luồng HTTP cơ bản của một ứng dụng Spring Boot, điều cần chứng minh là:

1. HTTP request đi vào embedded server và được route tới controller.
2. Controller bind request, áp dụng validation và gọi service.
3. Service thực hiện business rule trong transaction.
4. Repository/JPA hoặc JDBC ghi dữ liệu vào database thật.
5. Transaction commit thành công trước khi response thành công được trả về.
6. Client nhận status, headers và response body đúng contract.
7. Trạng thái trong database phản ánh chính xác request đã xử lý.

Bài **“Kiểm thử luồng HTTP qua controller, service và database”** thuộc chương **Thực hành tổng hợp** của mô-đun **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Mô-đun học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

Trong bài thực hành này, ta xây một endpoint tạo đơn hàng. JUnit gửi HTTP qua port thật của ứng dụng; controller gọi service; service ghi order qua Spring Data JPA vào PostgreSQL chạy bằng Testcontainers. Test xác minh cả HTTP contract lẫn persisted state.

### Kết quả học tập

Sau khi hoàn thành, bạn có thể:

- Chọn đúng phạm vi giữa **@WebMvcTest**, **@DataJpaTest** và **@SpringBootTest**.
- Tổ chức một integration test đi qua real HTTP server, controller, service, repository và PostgreSQL.
- Dùng Spring TestContext và Testcontainers để khởi tạo dependencies có thể tái lập.
- Thiết kế fixture riêng cho từng test, cleanup theo ownership.
- Kiểm tra status code, headers, JSON response và database state.
- Kiểm tra validation, duplicate request, not found và transaction boundary.
- Phân biệt test thread với HTTP server thread và hiểu vì sao test-managed rollback không bao phủ request thật.
- Tạo một CI gate chứng minh bài test thực sự được discover và execute.

## 2. Bài toán nghiệp vụ và HTTP contract

Ta xây endpoint tạo đơn hàng: **POST /api/orders**.

Request mẫu:

~~~http
POST /api/orders HTTP/1.1
Content-Type: application/json

{
  "customerId": "customer-100",
  "clientReference": "checkout-2026-001",
  "amountMinor": 259900
}
~~~

**amountMinor** là số tiền theo đơn vị nhỏ nhất của currency, ví dụ 259900 tương ứng 2.599,00 nếu currency có hai chữ số thập phân. Bài lab không thực hiện quy đổi currency; mục đích là tránh dùng floating point cho tiền.

Response khi tạo thành công:

~~~http
HTTP/1.1 201 Created
Location: /api/orders/7c6f1a0b-...
Content-Type: application/json

{
  "id": "7c6f1a0b-...",
  "customerId": "customer-100",
  "clientReference": "checkout-2026-001",
  "status": "CREATED",
  "amountMinor": 259900
}
~~~

Contract cần kiểm tra:

| Trường hợp | HTTP status | Database expectation |
| --- | ---: | --- |
| Request hợp lệ, reference mới | **201 Created** | Có đúng một order được commit |
| Thiếu customer ID hoặc amount không hợp lệ | **400 Bad Request** | Không có order được tạo |
| clientReference đã tồn tại | **409 Conflict** | Không tạo order thứ hai |
| GET tới order ID không tồn tại | **404 Not Found** | Database không thay đổi |
| Database write thất bại | **5xx** theo error policy | Transaction rollback, không để row dở dang |

Trong ví dụ, clientReference là idempotency-like business key cho request tạo đơn. Unique constraint ở database là lớp bảo vệ cuối cùng khi hai requests cùng kiểm tra một reference đồng thời.

## 3. Xác định ranh giới của integration test

Không phải test nào khởi động Spring đều chứng minh toàn bộ HTTP flow. Hãy xác định test boundary trước khi chọn annotation:

~~~mermaid
flowchart TD
    CLIENT["JUnit HTTP client"] --> HTTP["Embedded HTTP server"]
    HTTP --> FILTER["Filters / routing / argument binding"]
    FILTER --> CTRL["OrderController"]
    CTRL --> SVC["OrderService @Transactional"]
    SVC --> REPO["OrderRepository"]
    REPO --> DB[("PostgreSQL Testcontainer")]
    DB --> COMMIT["Transaction commit"]
    COMMIT --> RESP["HTTP response to JUnit"]
~~~

| Test style | Thành phần thật | Điều chứng minh tốt | Không tự chứng minh |
| --- | --- | --- | --- |
| Unit test service | Service class, mocks | Business branching | Spring transaction/JPA/HTTP |
| @WebMvcTest | MVC slice, MockMvc | Routing, binding, validation, controller mapping | Real service/database/network server |
| @DataJpaTest | JPA slice, embedded hoặc configured DB | Mapping, query, constraints | HTTP/controller/business workflow đầy đủ |
| @SpringBootTest + MockMvc | Full Spring context, in-process MVC | Wiring và HTTP pipeline qua MockMvc | Network port thật và server-thread semantics |
| @SpringBootTest(RANDOM_PORT) | Embedded server, Spring beans | Request HTTP qua controller/service/database | External gateway thật nếu bị mock |
| Full environment test | App + real dependencies | Workflow qua các boundaries đã khai báo | Những hệ thống không nằm trong test topology |

Bài lab chọn **@SpringBootTest(webEnvironment = RANDOM_PORT)** vì mục tiêu là HTTP flow qua controller, service và PostgreSQL. Ứng dụng, JPA, repository và database là thật; client HTTP của test gọi embedded server qua random port.

Nếu mục tiêu chỉ là controller mapping, @WebMvcTest thường nhanh và tập trung hơn. Không cần dùng full application context cho mọi bài test; chọn đúng test scope giúp suite nhanh mà vẫn giữ boundary cần xác minh.

## 4. Cấu trúc mã nguồn đề xuất

Một cấu trúc Maven/Gradle thông dụng:

~~~text
src/
  main/
    java/com/acme/orders/
      OrdersApplication.java
      api/
        OrderController.java
        ApiExceptionHandler.java
        CreateOrderRequest.java
        OrderResponse.java
      application/
        OrderService.java
        OrderAlreadyExistsException.java
      persistence/
        OrderEntity.java
        OrderRepository.java
    resources/
      application.yml
      db/migration/
        V1__create_orders.sql
  test/
    java/com/acme/orders/
      OrderHttpIntegrationTest.java
    resources/
      application-test.yml
      junit-platform.properties
~~~

Tách các lớp theo trách nhiệm:

- **API layer:** HTTP routes, validation, request/response DTO, exception mapping.
- **Application/service layer:** business rule và transaction boundary.
- **Persistence layer:** entity, repository, database mapping.
- **Migration:** schema version được quản lý như code.
- **Integration test:** khởi tạo dependencies, gửi HTTP, kiểm tra response và persisted state.

Không để test tự tạo một schema khác với schema production rồi tuyên bố đã kiểm tra migration. Dùng migration thực của ứng dụng là cách tốt để phát hiện schema drift.

## 5. Tạo schema PostgreSQL bằng Flyway migration

File **src/main/resources/db/migration/V1__create_orders.sql**:

~~~sql
CREATE TABLE orders (
    id VARCHAR(36) PRIMARY KEY,
    customer_id VARCHAR(100) NOT NULL,
    client_reference VARCHAR(120) NOT NULL,
    status VARCHAR(30) NOT NULL,
    amount_minor BIGINT NOT NULL CHECK (amount_minor > 0),
    created_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT uk_orders_client_reference
        UNIQUE (client_reference)
);

CREATE INDEX idx_orders_customer_created
    ON orders(customer_id, created_at DESC);
~~~

Một số quyết định schema:

- id là UUID dạng string để ví dụ dễ đọc và portable.
- client_reference unique để chống tạo hai order cho cùng logical checkout.
- amount_minor là integer/bigint, không dùng FLOAT/DOUBLE cho tiền.
- CHECK (amount_minor > 0) bảo vệ invariant ở DB ngoài Bean Validation.
- Index hỗ trợ query lịch sử theo customer.
- created_at lưu timestamp có timezone.

Migration được Flyway thực thi khi Spring Boot khởi động context. Test chỉ nên gửi request sau khi context refresh/migration hoàn tất. Nếu migration fail, test context phải fail rõ; không catch rồi tiếp tục dùng schema cũ.

## 6. Cấu hình ứng dụng và database

Ví dụ **application.yml**:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/orders
    username: orders
    password: orders
  jpa:
    hibernate:
      ddl-auto: validate
    open-in-view: false
  flyway:
    enabled: true
server:
  error:
    include-message: never
~~~

ddl-auto: validate yêu cầu Hibernate xác minh mapping với schema đã có, không tự tạo schema thay migration. open-in-view: false giúp tránh vô tình thực hiện lazy database queries trong lúc serialize HTTP response.

Test profile có thể để tại **application-test.yml**:

~~~yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
  flyway:
    enabled: true
  datasource:
    hikari:
      maximum-pool-size: 5
~~~

Các credentials trong ví dụ chỉ là local defaults minh họa; không đưa mật khẩu thật vào repository. Testcontainers sẽ override URL/username/password bằng dynamic properties.

## 7. Entity và repository

Entity **OrderEntity**:

~~~java
package com.acme.orders.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;
import java.time.Instant;

@Entity
@Table(
    name = "orders",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_orders_client_reference",
        columnNames = "client_reference"
    )
)
public class OrderEntity {

    public enum Status {
        CREATED
    }

    @Id
    @Column(length = 36, nullable = false)
    private String id;

    @Column(name = "customer_id", length = 100, nullable = false)
    private String customerId;

    @Column(
        name = "client_reference",
        length = 120,
        nullable = false
    )
    private String clientReference;

    @Enumerated(EnumType.STRING)
    @Column(length = 30, nullable = false)
    private Status status;

    @Column(name = "amount_minor", nullable = false)
    private long amountMinor;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    protected OrderEntity() {
    }

    public OrderEntity(
            String id,
            String customerId,
            String clientReference,
            long amountMinor,
            Instant createdAt) {
        this.id = id;
        this.customerId = customerId;
        this.clientReference = clientReference;
        this.amountMinor = amountMinor;
        this.status = Status.CREATED;
        this.createdAt = createdAt;
    }

    public String getId() {
        return id;
    }

    public String getCustomerId() {
        return customerId;
    }

    public String getClientReference() {
        return clientReference;
    }

    public Status getStatus() {
        return status;
    }

    public long getAmountMinor() {
        return amountMinor;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }
}
~~~

Repository:

~~~java
package com.acme.orders.persistence;

import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository
        extends JpaRepository<OrderEntity, String> {

    boolean existsByClientReference(String clientReference);

    Optional<OrderEntity> findByClientReference(String clientReference);
}
~~~

Unique constraint ở cả migration và JPA metadata giúp schema và entity mô tả cùng invariant. Migration vẫn là nguồn schema thực tế; không chỉ dựa vào annotation để tạo database trong integration test.

## 8. Request/response DTO và validation

Request DTO:

~~~java
package com.acme.orders.api;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;
import jakarta.validation.constraints.Size;

public record CreateOrderRequest(
    @NotBlank
    @Size(max = 100)
    String customerId,

    @NotBlank
    @Size(max = 120)
    String clientReference,

    @Positive
    long amountMinor
) {}
~~~

Response DTO:

~~~java
package com.acme.orders.api;

public record OrderResponse(
    String id,
    String customerId,
    String clientReference,
    String status,
    long amountMinor
) {}
~~~

Validation được áp dụng ở HTTP boundary bằng @Valid. Đây là lớp phản hồi lỗi sớm cho client; database constraints vẫn cần thiết để bảo vệ invariants khi request đến từ nhiều đường khác hoặc xảy ra race.

Với Java primitive long, trường thiếu trong JSON có thể bind thành giá trị mặc định 0, sau đó bị @Positive từ chối. Nếu cần phân biệt rõ “thiếu field” với số 0, có thể dùng Long và thêm @NotNull.

## 9. Business service và transaction boundary

Exception cho duplicate reference:

~~~java
package com.acme.orders.application;

public class OrderAlreadyExistsException
        extends RuntimeException {

    public OrderAlreadyExistsException(String clientReference) {
        super("Order already exists for client reference: "
            + clientReference);
    }
}
~~~

Service:

~~~java
package com.acme.orders.application;

import com.acme.orders.api.CreateOrderRequest;
import com.acme.orders.api.OrderResponse;
import com.acme.orders.persistence.OrderEntity;
import com.acme.orders.persistence.OrderRepository;
import java.time.Instant;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orders;

    public OrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public OrderResponse create(CreateOrderRequest request) {
        if (orders.existsByClientReference(
                request.clientReference())) {
            throw new OrderAlreadyExistsException(
                request.clientReference()
            );
        }

        OrderEntity entity = new OrderEntity(
            UUID.randomUUID().toString(),
            request.customerId(),
            request.clientReference(),
            request.amountMinor(),
            Instant.now()
        );

        OrderEntity saved = orders.saveAndFlush(entity);

        return toResponse(saved);
    }

    @Transactional(readOnly = true)
    public OrderResponse getById(String id) {
        OrderEntity entity = orders.findById(id)
            .orElseThrow(() -> new OrderNotFoundException(id));

        return toResponse(entity);
    }

    private OrderResponse toResponse(OrderEntity entity) {
        return new OrderResponse(
            entity.getId(),
            entity.getCustomerId(),
            entity.getClientReference(),
            entity.getStatus().name(),
            entity.getAmountMinor()
        );
    }
}
~~~

saveAndFlush đẩy SQL xuống database trong transaction hiện tại để constraint violation có thể xuất hiện sớm; **flush không phải commit**. Transaction do Spring quản lý vẫn commit khi method transactional kết thúc thành công. Nếu commit thất bại, response thành công không được coi là kết quả hợp lệ.

Kiểm tra existsByClientReference cải thiện thông báo duplicate ở trường hợp tuần tự, nhưng hai requests đồng thời vẫn có thể cùng thấy “chưa tồn tại”. Unique constraint trong PostgreSQL là bảo vệ cuối cùng. Production code nên map đúng constraint uk_orders_client_reference sang HTTP 409; không nên biến mọi DataIntegrityViolationException thành duplicate nếu ứng dụng còn các constraint khác.

## 10. Controller và HTTP exception mapping

Exception not found:

~~~java
package com.acme.orders.application;

public class OrderNotFoundException extends RuntimeException {

    public OrderNotFoundException(String id) {
        super("Order not found: " + id);
    }
}
~~~

Controller:

~~~java
package com.acme.orders.api;

import com.acme.orders.application.OrderService;
import jakarta.validation.Valid;
import java.net.URI;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService service;

    public OrderController(OrderService service) {
        this.service = service;
    }

    @PostMapping
    public ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {

        OrderResponse created = service.create(request);

        return ResponseEntity
            .created(URI.create("/api/orders/" + created.id()))
            .body(created);
    }

    @GetMapping("/{id}")
    public OrderResponse getById(@PathVariable String id) {
        return service.getById(id);
    }
}
~~~

Exception handler minh họa:

~~~java
package com.acme.orders.api;

import com.acme.orders.application.OrderAlreadyExistsException;
import com.acme.orders.application.OrderNotFoundException;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(OrderAlreadyExistsException.class)
    ResponseEntity<Map<String, String>> duplicate(
            OrderAlreadyExistsException ex) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(Map.of("code", "order_already_exists"));
    }

    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<Map<String, String>> notFound(
            OrderNotFoundException ex) {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .body(Map.of("code", "order_not_found"));
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<Map<String, String>> invalidRequest(
            MethodArgumentNotValidException ex) {
        return ResponseEntity.badRequest()
            .body(Map.of("code", "validation_failed"));
    }
}
~~~

Để xử lý race ở unique constraint, bổ sung handler riêng cho đúng constraint đã biết hoặc translate exception ở persistence boundary. Việc parse tên constraint có thể phụ thuộc database/driver; cần test với PostgreSQL thật và không bắt mọi lỗi integrity thành cùng một mã nếu điều đó làm sai contract.
## 11. Vì sao dùng PostgreSQL thật trong integration test?

Một embedded database có thể khác PostgreSQL về:

- SQL dialect, identity/UUID/timestamp behavior.
- Unique/check constraints và error details.
- Transaction isolation, lock behavior và concurrency.
- Indexes, JSONB, extensions, collation và query planner.
- Migration scripts và driver behavior.

Testcontainers giúp JUnit chạy PostgreSQL image được pin version, tạo một database disposable cho test scope. Nhờ vậy migration và repository chạy trên engine gần với môi trường thật hơn.

### 11.1. Dependencies cần có

Một project Gradle/Maven cần các dependencies tương thích cho:

- spring-boot-starter-web
- spring-boot-starter-validation
- spring-boot-starter-data-jpa
- org.postgresql:postgresql
- org.flywaydb:flyway-core (và module database-specific nếu phiên bản Flyway yêu cầu)
- spring-boot-starter-test
- org.testcontainers:junit-jupiter
- org.testcontainers:postgresql

Quản lý version qua Spring Boot dependency management/Testcontainers BOM tương thích với project. Không trộn phiên bản Testcontainers/JUnit/Spring tùy tiện; compile/runtime incompatibility có thể khiến test không được discover hoặc container extension không hoạt động.

### 11.2. Không hardcode port PostgreSQL trên máy CI

Testcontainers map cổng động. Lấy URL/username/password từ chính container qua dynamic properties; không giả định container luôn dùng localhost:5432. CI cần Docker-compatible runtime và quyền truy cập Docker daemon.

## 12. Spring TestContext + Testcontainers setup

Bài test đầy đủ sẽ dùng SpringBootTest với webEnvironment RANDOM_PORT, PostgreSQL container static trong class và DynamicPropertySource:

~~~java
package com.acme.orders;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@ActiveProfiles("test")
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = {
        "spring.jpa.hibernate.ddl-auto=validate",
        "spring.flyway.enabled=true"
    }
)
class OrderContextSmokeIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(
            DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    @Test
    void applicationContextStartsWithPostgres() {
        // Context startup và migrations phải hoàn tất trước test.
    }
}
~~~

Spring TestContext tạo embedded server và application beans; Testcontainers extension quản lý lifecycle của PostgreSQL. DynamicPropertySource cung cấp địa chỉ container trước khi context khởi tạo DataSource.

### 12.1. Container lifecycle và Spring context cache

Spring có thể cache ApplicationContext để reuse giữa test classes có cấu hình tương đương. Nếu container dừng trong khi cached context vẫn còn DataSource trỏ vào nó, test class sau có thể fail connection refused.

Các lựa chọn cần cân nhắc:

- Container sống đủ lâu với context được reuse (suite-level/singleton lifecycle có quản lý).
- Tách context/cache key theo dependency configuration.
- Dùng DirtiesContext có chủ đích nếu class kết thúc container mà context không thể reuse.
- Chạy nhóm test với container/context lifecycle thống nhất.

Không gắn DirtiesContext tràn lan: context rebuild và migrations có thể làm suite chậm. Ngược lại, không reuse context đã mất dependency chỉ để tiết kiệm vài giây.

### 12.2. Readiness theo đúng tầng

PostgreSQLContainer chờ database sẵn sàng theo wait strategy của Testcontainers. Spring context refresh và Flyway migrations tiếp tục sau đó. Khi JUnit test method bắt đầu, context startup đã hoàn tất. Test không cần Thread.sleep để chờ migration; nếu migrations fail, context phải fail startup.

### 12.3. Docker là dependency thật của test

Nếu CI không có Docker-compatible runtime, container không start được. Không silently skip integration suite rồi đánh dấu gate pass. CI nên có job runner phù hợp hoặc báo test environment unavailable. Với bài học bắt buộc PostgreSQL thật, thiếu Docker là thiếu evidence.

## 13. Viết integration test qua HTTP thật

Test sẽ gửi request qua TestRestTemplate, kiểm tra HTTP response và truy vấn database bằng JdbcTemplate.

~~~java
package com.acme.orders;

import static org.assertj.core.api.Assertions.assertThat;

import com.acme.orders.api.CreateOrderRequest;
import com.acme.orders.api.OrderResponse;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@ActiveProfiles("test")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderHttpIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    private String ownedReference;

    @AfterEach
    void cleanOwnedOrder() {
        if (ownedReference != null) {
            jdbc.update(
                "DELETE FROM orders WHERE client_reference = ?",
                ownedReference
            );
        }
    }

    @Test
    void createsOrderThroughHttpControllerServiceAndPostgres() {
        ownedReference = "it-" + UUID.randomUUID();

        CreateOrderRequest request = new CreateOrderRequest(
            "customer-100",
            ownedReference,
            259900
        );

        ResponseEntity<OrderResponse> response =
            http.postForEntity(
                "/api/orders",
                request,
                OrderResponse.class
            );

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();

        OrderResponse body = response.getBody();
        assertThat(body.clientReference()).isEqualTo(ownedReference);
        assertThat(body.customerId()).isEqualTo("customer-100");
        assertThat(body.status()).isEqualTo("CREATED");
        assertThat(body.amountMinor()).isEqualTo(259900);

        assertThat(response.getHeaders().getLocation())
            .isNotNull();
        assertThat(response.getHeaders().getLocation().toString())
            .endsWith("/api/orders/" + body.id());

        Integer count = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM orders
            WHERE client_reference = ?
            """,
            Integer.class,
            ownedReference
        );

        assertThat(count).isEqualTo(1);
    }
}
~~~

Đây là phiên bản tự chứa của test class: container và dynamic properties nằm ngay trong class. Nếu nhiều classes cần cùng database setup, có thể trích chúng thành base class như phần tiếp theo; khi đó bỏ các field/method tương ứng ở đây để tránh khai báo trùng.

Test này kiểm chứng:

- HTTP request đi qua embedded server.
- Request JSON được bind thành DTO.
- Controller gọi service và response được serialize.
- Service/repository ghi vào PostgreSQL.
- Row đã được commit và có thể được test thread đọc qua JDBC.
- Response body và Location phản ánh resource đã tạo.

## 14. Tổ chức base class cho database dùng chung trong test scope

Nếu nhiều integration test classes cần cùng cách wiring, có thể trích base class. Ví dụ:

~~~java
package com.acme.orders;

import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
public abstract class PostgresIntegrationTestBase {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void registerDatabase(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }
}
~~~

Các test classes extend base class và dùng cùng static container lifecycle theo JUnit/Testcontainers extension. Tuy nhiên, cần kiểm tra chính xác lifecycle khi có nhiều subclasses, context cache và test parallelism; không mặc định một container static trong base luôn được quản lý đúng theo mọi cấu hình runner. Một lựa chọn khác là composition/suite-level container manager có ownership rõ.

Để đơn giản hóa lab, có thể đặt container và dynamic properties ngay trong OrderHttpIntegrationTest; tránh vừa khai báo ở base class vừa khai báo lại ở subclass.

## 15. Kiểm tra validation và xác nhận không ghi dữ liệu

Test request thiếu customer ID:

~~~java
@Test
void rejectsInvalidRequestBeforePersistingOrder() {
    ownedReference = "it-invalid-" + UUID.randomUUID();

    CreateOrderRequest request = new CreateOrderRequest(
        " ",
        ownedReference,
        259900
    );

    ResponseEntity<String> response =
        http.postForEntity(
            "/api/orders",
            request,
            String.class
        );

    assertThat(response.getStatusCode())
        .isEqualTo(HttpStatus.BAD_REQUEST);

    Integer count = jdbc.queryForObject(
        "SELECT COUNT(*) FROM orders WHERE client_reference = ?",
        Integer.class,
        ownedReference
    );

    assertThat(count).isZero();
}
~~~

Test này xác minh validation được áp dụng ở HTTP boundary trước khi service tạo row. Nó cũng kiểm tra negative side effect ở database. Không chỉ assert status 400: một controller lỗi có thể trả 400 sau khi service đã ghi dữ liệu nếu validation đặt sai tầng.

Có thể thêm các cases:

- customerId là null/blank.
- clientReference rỗng hoặc vượt giới hạn.
- amountMinor bằng 0 hoặc âm.
- JSON malformed.
- Content-Type không hỗ trợ.

Mỗi test dùng reference riêng nếu cần kiểm tra database state. Trường hợp request không thể bind JSON, không có clientReference hợp lệ; có thể assert không phát sinh bất kỳ row nào theo test-specific correlation/DB count baseline thay vì cleanup toàn bảng.

## 16. Kiểm tra duplicate request và unique constraint

~~~java
@Test
void rejectsDuplicateClientReferenceWithoutCreatingSecondOrder() {
    ownedReference = "it-duplicate-" + UUID.randomUUID();

    CreateOrderRequest request = new CreateOrderRequest(
        "customer-200",
        ownedReference,
        12500
    );

    ResponseEntity<OrderResponse> first =
        http.postForEntity(
            "/api/orders", request, OrderResponse.class
        );

    assertThat(first.getStatusCode()).isEqualTo(HttpStatus.CREATED);

    ResponseEntity<String> second =
        http.postForEntity(
            "/api/orders", request, String.class
        );

    assertThat(second.getStatusCode())
        .isEqualTo(HttpStatus.CONFLICT);

    Integer count = jdbc.queryForObject(
        "SELECT COUNT(*) FROM orders WHERE client_reference = ?",
        Integer.class,
        ownedReference
    );

    assertThat(count).isEqualTo(1);
}
~~~

Test trên kiểm tra trường hợp duplicate tuần tự. Nó chưa tạo race giữa hai requests đồng thời. Unique constraint vẫn cần thiết vì check-then-insert trong service không atomic với hai requests cạnh tranh. Nếu cần kiểm thử race, hãy dùng hai HTTP requests song song với barrier, cùng clientReference, và xác minh chỉ một transaction tạo row, request còn lại được map thành 409 theo constraint cụ thể.

## 17. Kiểm tra GET: dữ liệu HTTP response khớp database

~~~java
@Test
void readsPersistedOrderThroughHttp() {
    ownedReference = "it-read-" + UUID.randomUUID();

    CreateOrderRequest request = new CreateOrderRequest(
        "customer-300",
        ownedReference,
        8800
    );

    ResponseEntity<OrderResponse> created =
        http.postForEntity(
            "/api/orders", request, OrderResponse.class
        );

    assertThat(created.getStatusCode()).isEqualTo(HttpStatus.CREATED);
    assertThat(created.getBody()).isNotNull();

    String id = created.getBody().id();

    ResponseEntity<OrderResponse> read =
        http.getForEntity(
            "/api/orders/" + id,
            OrderResponse.class
        );

    assertThat(read.getStatusCode()).isEqualTo(HttpStatus.OK);
    assertThat(read.getBody()).isNotNull();
    assertThat(read.getBody().id()).isEqualTo(id);
    assertThat(read.getBody().clientReference())
        .isEqualTo(ownedReference);
    assertThat(read.getBody().amountMinor()).isEqualTo(8800);
}
~~~

Đây là test qua hai HTTP requests và database state đã commit. Nó có thể phát hiện lỗi mapping DTO, persistence hoặc query. Nếu GET endpoint lấy dữ liệu từ cache/read model khác, hãy nêu rõ boundary đó; trong lab này GET dùng cùng repository và PostgreSQL source table.

## 18. Kiểm tra not found và không tạo side effect

~~~java
@Test
void returnsNotFoundForUnknownOrderId() {
    ResponseEntity<String> response =
        http.getForEntity(
            "/api/orders/" + UUID.randomUUID(),
            String.class
        );

    assertThat(response.getStatusCode())
        .isEqualTo(HttpStatus.NOT_FOUND);
}
~~~

Trường hợp này kiểm tra HTTP mapping từ OrderNotFoundException sang 404. Không nên chỉ bắt mọi exception rồi trả 404; lỗi database connectivity hoặc programming error cần giữ nguyên phân loại 5xx để không che sự cố.
## 19. Transaction boundary: vì sao không gắn @Transactional lên HTTP test?

Một lỗi phổ biến là thêm @Transactional vào test class với ý định rollback dữ liệu sau mỗi method:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Transactional
class OrderHttpIntegrationTest {
    // ...
}
~~~

Với real HTTP server, request được xử lý trên server thread khác test thread. Test-managed transaction do Spring Test mở cho method không tự lan sang server thread. Khi service commit transaction riêng, rollback sau test không undo commit đó.

Một số hậu quả:

- Fixture do test thread insert nhưng chưa commit không nhìn thấy từ server thread.
- EntityManager.flush() gửi SQL nhưng không commit transaction.
- HTTP request có thể commit row dù test transaction rollback.
- Kafka listener/async executor cũng chạy trên thread khác.
- Test khác nhìn thấy data còn sót và fail theo thứ tự chạy.

**Cách làm phù hợp cho bài này:** không đặt outer @Transactional lên real HTTP integration test. Tạo fixture qua transaction đã commit; test tạo dữ liệu qua HTTP thì cleanup theo clientReference/ID riêng sau khi mọi công việc async liên quan đã hoàn tất. Với DB disposable per class/suite, có thể bỏ cleanup row nhưng vẫn phải giữ fixture isolation nếu test classes dùng chung container.

## 20. Transaction rollback được kiểm tra ở đâu?

Có hai loại assertion khác nhau:

1. **HTTP workflow:** kiểm tra commit boundary và persisted state sau khi server xử lý request.
2. **Service transaction atomicity:** cố ý tạo exception sau một số writes bên trong cùng service transaction rồi xác minh tất cả writes rollback.

Không nên cố dùng rollback của test thread để chứng minh server transaction rollback. Để kiểm tra atomicity, có thể thiết kế một business operation có nhiều writes trong cùng transaction và inject lỗi có kiểm soát sau write đầu tiên (test seam/profile riêng). Sau HTTP 5xx, query bằng connection độc lập và xác minh không có partial rows. Test hook phải được giới hạn trong test profile, không làm thay đổi production semantics.

Ví dụ pseudo-flow:

~~~text
HTTP POST /api/orders
  → Controller
  → @Transactional OrderService
  → INSERT order
  → injected failure before second write/commit
  → transaction rollback
  → HTTP error response

Independent JDBC query:
  → no order row
  → no dependent/audit row
~~~

Nếu test chỉ gửi amount âm và Bean Validation từ chối trước khi vào service, nó chứng minh validation chặn write; nó **không** chứng minh rollback của một transaction đã bắt đầu.

### 20.1. Một cách triển khai fault seam

Có thể inject một interface chỉ được bật trong test profile, ví dụ OrderCreationCheckpoint, với method sau lần persist đầu tiên. Test implementation ném exception khi checkpoint được gọi. Production implementation là no-op hoặc không được đăng ký trong production profile.

Không nên thêm một endpoint debug để cố tình gây lỗi transaction. Fault seam phải nằm ở application boundary có kiểm soát, không được lộ ra ngoài HTTP contract production.

## 21. Fixture isolation và cleanup an toàn

### 21.1. Dùng unique business keys

~~~java
String reference = "it-" + UUID.randomUUID();
~~~

Không dùng IT-ORDER-1 cố định trong suite chạy parallel. Hai tests có thể insert cùng reference, một test cleanup row của test còn lại hoặc test duplicate ngoài ý muốn.

### 21.2. Cleanup theo owner

~~~java
@AfterEach
void cleanup() {
    if (ownedReference != null) {
        jdbc.update(
            "DELETE FROM orders WHERE client_reference = ?",
            ownedReference
        );
    }
}
~~~

Nếu có child tables, xóa theo thứ tự foreign keys hoặc thiết kế cascade phù hợp. Không dùng TRUNCATE TABLE orders CASCADE trên database được nhiều tests dùng chung. Với async workers, chờ completion trước cleanup; nếu worker còn pending, cleanup sớm có thể gây FK errors hoặc row xuất hiện lại.

### 21.3. Khi nào dùng transaction rollback fixture?

Rollback phù hợp với repository/service tests mà toàn bộ thao tác nằm trong cùng transaction/thread và không cần các process khác nhìn thấy fixture. Với real HTTP, Kafka listener hoặc async worker, cần fixture đã commit và cleanup riêng. Chọn theo boundary thực sự được test.

## 22. Test data và clock: giữ test deterministic

Không phụ thuộc thời gian thực quá chặt trong assertion. Entity dùng Instant.now(); nếu test assert timestamp bằng đúng thời điểm tạo request, có thể fail do precision/timezone. Hãy kiểm tra timestamp tồn tại và nằm trong khoảng hợp lý, hoặc inject Clock vào service để điều khiển thời gian.

Ví dụ service nhận Clock:

~~~java
@Service
public class OrderService {

    private final OrderRepository orders;
    private final Clock clock;

    public OrderService(OrderRepository orders, Clock clock) {
        this.orders = orders;
        this.clock = clock;
    }

    // ...
    // Instant createdAt = clock.instant();
}
~~~

Production cấu hình Clock.systemUTC(); test có thể dùng fixed clock khi cần kiểm tra ngày giờ. Đừng hardcode timezone máy CI. Dữ liệu test nên synthetic, không dùng thông tin khách hàng thật.

## 23. Mở rộng: kiểm tra HTTP boundary và database behavior

Sau khi happy path ổn định, thêm những test cases có rủi ro nghiệp vụ:

| Nhóm | Kịch bản | Assertions |
| --- | --- | --- |
| Validation | Thiếu field/blank/amount <= 0 | 400; không có row |
| Uniqueness | Reference trùng | 409; đúng một row |
| Persistence | GET sau POST | Body khớp row đã commit |
| Not found | ID không tồn tại | 404 |
| Transaction | Failure giữa các writes | Không có partial state |
| Concurrency | Hai requests cùng reference | Một thành công, một conflict; một row |
| Mapping | Enum/amount/timestamp | DB values và JSON contract đúng |
| Migration | Context start với schema migration mới | Hibernate validate thành công |
| Database failure | DB unavailable/constraint violation | Error policy đúng; không trả success giả |
| Security (nếu áp dụng) | Request thiếu/sai principal | 401/403; không có row |

Không cần nhồi tất cả scenarios vào một method dài. Mỗi test nên có một mục tiêu chính và assertions đủ chứng minh behavior. Shared setup có thể dùng helper, nhưng không che giấu boundary hay transaction ownership.

### 23.1. Race test cho unique reference

Để kiểm tra hai requests đồng thời, dùng ExecutorService và CountDownLatch/CyclicBarrier:

~~~text
Create one clientReference shared by two concurrent requests.
Both requests wait at a barrier before POST.
Release both requests at once.
Collect both HTTP responses with a bounded timeout.

Expected:
  exactly one response is 201 Created
  exactly one response is 409 Conflict
  database contains exactly one row for clientReference
~~~

Test này chỉ có ý nghĩa khi production path xử lý unique constraint race thành 409. Nếu chỉ có existsByClientReference rồi insert mà không translate unique violation, một request có thể trả 500; bài test sẽ phát hiện thiếu behavior. Không dùng sleep để ép race; barrier và timeout giúp tái hiện có chủ đích.

## 24. Chạy test trong Gradle và Maven

### 24.1. Gradle

Nếu tests nằm trong src/test/java và class tên *IT, cần một integrationTest task với filters đúng; chỉ gọi test có thể không chạy class suffix IT nếu cấu hình loại chúng ra.

Lệnh minh họa:

~~~bash
./gradlew clean test integrationTest
~~~

Kiểm tra output task graph và test reports. Nếu project đã cấu hình check phụ thuộc integrationTest, có thể chạy ./gradlew check; hãy xác minh dependency graph thay vì giả định.

### 24.2. Maven Surefire/Failsafe

Surefire thường chạy unit tests ở phase test; Failsafe chạy integration tests ở integration-test và xác nhận ở verify khi goals đã được bind.

Lệnh:

~~~bash
mvn -B clean verify
~~~

Nếu chỉ chạy mvn test, integration tests gắn với Failsafe có thể không được thực thi. Kiểm tra target/failsafe-reports và task/module scope.

### 24.3. Docker và Testcontainers trên CI

Runner phải có Docker-compatible environment. Pin image versions, giữ logs khi container fail và không skip mandatory integration suite vì Docker unavailable mà vẫn đánh dấu pipeline pass. CI nên phân biệt infrastructure unavailable với test assertion failure.

## 25. Chẩn đoán khi test HTTP qua controller/service/database thất bại

| Triệu chứng | Nguyên nhân có thể | Bằng chứng cần xem |
| --- | --- | --- |
| Connection refused tới HTTP port | App server chưa start hoặc context fail | Spring startup logs, random port, context exception |
| Connection refused tới PostgreSQL | Container lifecycle/readiness | Container logs, JDBC URL, wait strategy |
| relation does not exist | Flyway chưa chạy/sai schema | Flyway history, current schema, DataSource |
| HTTP 400 không mong đợi | JSON binding/validation/content type | Response body, DTO constraints |
| HTTP 409 dù reference mới | Fixture collision hoặc stale data | Query theo reference, cleanup, DB schema |
| HTTP 201 nhưng row không có | Đọc sai DB/schema hoặc transaction contract sai | JDBC URL, DB name, commit logs |
| Test thấy row nhưng server 404 | Fixture chưa commit/snapshot/tenant mismatch | Test transaction, server connection, query params |
| Duplicate rows | Thiếu unique constraint hoặc ID mapping sai | Migration, constraint, concurrent request |
| Row còn sau test | Server transaction đã commit; test rollback không bao phủ | Transaction manager/thread boundary |
| Fail chỉ khi parallel | Fixed IDs, global cleanup, DB locks | Fixture owner, test order, SQL lock graph |
| Test timeout sau POST | Server/DB pool saturation hoặc lock wait | HTTP timing, Hikari pending, PostgreSQL locks |

### 25.1. Giữ lại failure evidence

Khi fail, ghi:

- Test class/method, CI run ID, commit SHA.
- Request correlation ID và synthetic clientReference.
- HTTP status/body đã sanitize.
- JDBC URL host/database/schema (không log password).
- PostgreSQL container logs và Flyway migration state.
- Transaction/SQL exception và constraint name.
- App startup/first request timestamps.
- JUnit worker/fork nếu test chạy parallel.

Không chỉ rerun đến khi xanh. Phân loại lỗi và tạo một test chống tái phát.

## 26. Bài tập thực hành tổng hợp

### 26.1. Nhiệm vụ

Từ skeleton trong bài, triển khai đầy đủ một luồng order:

1. Tạo PostgreSQL Testcontainer với version pin.
2. Chạy Flyway migration thật khi Spring context khởi động.
3. Viết entity/repository và service transaction.
4. Tạo POST /api/orders với validation.
5. Trả 201 + Location + response DTO.
6. Tạo GET /api/orders/{id} trả 200 hoặc 404.
7. Tạo exception mapping cho duplicate reference thành 409.
8. Viết integration test dùng RANDOM_PORT và HTTP client thật.
9. Assert response và query DB bằng JdbcTemplate độc lập.
10. Test invalid request không tạo row.
11. Test duplicate request không tạo row thứ hai.
12. Test GET trả dữ liệu đã commit.
13. Tạo test concurrency cho hai POST cùng clientReference.
14. Tạo test rollback với lỗi được inject sau write đầu tiên trong service transaction.
15. Đảm bảo cleanup theo fixture owner, không truncate toàn bảng.
16. Chạy test riêng và cả suite; xác minh Docker, migration, context lifecycle và reports.

### 26.2. Acceptance criteria

- Happy path gọi qua HTTP server thật và lưu row trong PostgreSQL thật.
- Không mock controller, service, repository hoặc database boundary của bài.
- Response status/header/body được kiểm tra.
- DB state được đọc sau commit từ connection/transaction phù hợp.
- Validation failure không tạo dữ liệu.
- Duplicate request được bảo vệ ở service và unique constraint.
- Transaction failure không để partial state.
- Fixture ID riêng và cleanup theo owner.
- Không dùng fixed sleep để chờ startup hoặc database.
- CI có task thực thi bài integration và report tương ứng.
- Failure logs có đủ metadata để tái hiện mà không lộ secrets.

### 26.3. Câu hỏi tự đánh giá

**A.** Vì sao @DataJpaTest không đủ để chứng minh POST /api/orders trả đúng 201 Created?

Vì nó không kiểm tra HTTP routing, controller binding, exception mapping hoặc server response. Nó phù hợp kiểm tra JPA slice và database behavior.

**B.** Vì sao @Transactional trên test không rollback order được tạo qua TestRestTemplate?

Vì HTTP request được xử lý trên server thread/transaction riêng; test-managed transaction của JUnit không bao trùm transaction đó.

**C.** saveAndFlush() có nghĩa database đã commit chưa?

Chưa. Nó flush SQL trong transaction hiện tại; commit xảy ra khi transaction boundary hoàn tất thành công.

**D.** Vì sao vừa kiểm tra existsByClientReference vừa cần unique constraint?

Hai requests cạnh tranh có thể cùng thấy reference chưa tồn tại. Unique constraint thực thi invariant atomically tại database.

**E.** Vì sao phải kiểm tra cả response lẫn database?

HTTP response xác minh contract của client; database assertion xác minh side effect/persistence. Một status 201 không tự chứng minh dữ liệu đã được lưu đúng.

**F.** Nếu HTTP test fail vì relation does not exist, nên tăng Awaitility timeout không?

Không. Đây là dấu hiệu schema/migration/database configuration, cần kiểm tra Flyway và DataSource.

## 27. Checklist review trước khi merge

- [ ] Test scope đúng với mục tiêu HTTP → controller → service → database.
- [ ] Dùng SpringBootTest RANDOM_PORT nếu cần real network server.
- [ ] Không mock boundary mà bài cần xác minh.
- [ ] PostgreSQL/Testcontainers image được pin và có Docker trên CI.
- [ ] Flyway migration thật chạy khi Spring context khởi động.
- [ ] Hibernate dùng validate, không âm thầm tạo schema khác migration.
- [ ] DTO validation và exception mapping có test.
- [ ] Service transaction boundary rõ ràng.
- [ ] flush không bị nhầm với commit.
- [ ] Test không dựa vào rollback của test thread cho server-side writes.
- [ ] Fixtures đã commit trước khi server/worker khác đọc.
- [ ] Mỗi test có unique business reference.
- [ ] Cleanup xóa đúng rows do test sở hữu.
- [ ] Không TRUNCATE/reset toàn cục trong suite song song.
- [ ] Happy path kiểm tra status, Location, response body và DB row.
- [ ] Negative paths kiểm tra status và absence of side effects.
- [ ] Duplicate protection có cả service check và DB unique constraint.
- [ ] Concurrency tests dùng barrier/deadline, không dựa vào sleep.
- [ ] Test đọc DB qua DataSource/schema đúng và không giữ stale snapshot.
- [ ] Container lifecycle tương thích Spring TestContext cache.
- [ ] CI gọi đúng integrationTest hoặc Maven verify.
- [ ] Report chứng minh test được discover và execute.
- [ ] Logs có run/test/reference/SQL/HTTP metadata đã sanitize.
- [ ] Failure được phân loại và có test chống tái phát.

## 28. Kết luận

Một integration test HTTP đáng tin phải đi qua đúng đường chạy mà client sử dụng: **HTTP server → controller → service transaction → repository → database commit → HTTP response**. Kiểm tra status code riêng lẻ là chưa đủ; cần xác minh persisted state bằng một transaction/connection có thể nhìn thấy commit. Ngược lại, query DB riêng lẻ cũng không chứng minh controller mapping và response contract đúng.

Trong bài thực hành này, Spring TestContext khởi tạo application, Testcontainers cung cấp PostgreSQL thật, Flyway tạo schema, JUnit gửi request qua random port và JdbcTemplate xác minh kết quả. Fixture ownership, transaction boundaries và cleanup quyết định test có ổn định khi chạy song song trong CI hay không.

Khi mở rộng sang messaging hoặc external services, giữ nguyên nguyên tắc: xác định boundary cần chứng minh, chờ đúng readiness/completion signal, kiểm tra side effect đã commit và thu đủ evidence. Một test tốt vừa xác minh **đường đi của request**, vừa chứng minh **trạng thái bền vững mà request tạo ra**.
