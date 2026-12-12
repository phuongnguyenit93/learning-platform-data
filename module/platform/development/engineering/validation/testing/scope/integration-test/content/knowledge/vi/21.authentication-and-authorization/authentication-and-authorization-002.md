# Kiểm tra security filter chain bằng request thực tế

> **Chương:** Xác thực và phân quyền  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Bài học sử dụng JUnit, Spring TestContext, Spring Security, Testcontainers, fixture, transaction và cô lập dữ liệu để kiểm chứng bảo mật qua những request có thể tái lập trong CI.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích đường đi của **request HTTP thực** qua servlet filter, `DelegatingFilterProxy`, `FilterChainProxy`, `SecurityFilterChain` và controller; phân biệt **authentication** với **authorization**.
2. Xác định đúng **filter chain được chọn** khi ứng dụng có nhiều `SecurityFilterChain`, tránh lỗi endpoint nằm ngoài `securityMatcher` hoặc rule quá rộng.
3. Viết integration test `@SpringBootTest(RANDOM_PORT)` gửi request qua socket thật, không sử dụng `@WithMockUser` để giả định token đã được giải mã.
4. Kiểm tra một JWT được **ký thật** và được `JwtDecoder` xác minh signature, issuer, audience, thời hạn; phân biệt lỗi `401 Unauthorized` với `403 Forbidden`.
5. Kiểm thử **scope/authority**, quyền truy cập dữ liệu theo chủ sở hữu và các hành động thực sự bị ngăn chặn **trước khi ghi PostgreSQL**.
6. Biết khi nào `MockMvc` có filter là đủ và khi nào cần HTTP server thật; hiểu chính xác giới hạn của `with(jwt())`, `@WithMockUser` và `addFilters=false`.
7. Phân tích CSRF, CORS preflight, session/cookie, thứ tự filter, error handler, method security, actuator và các đường “permitAll” có điều kiện.
8. Thiết kế fixture, token test, log và cleanup an toàn để suite không rò state khi chạy song song trong CI.

## 1. Vì sao kiểm tra controller là chưa đủ?

Giả sử API cho phép học viên tạo và xem đơn hàng:

```text
POST /api/orders                 -> cần scope orders.write
GET  /api/orders/{orderId}       -> cần scope orders.read
GET  /api/orders/{orderId}       -> chỉ xem được đơn của mình
```

Một test gọi thẳng:

```java
OrderView result = orderController.create(body, fakePrincipal);
assertThat(result.status()).isEqualTo("CREATED");
```

không đưa request qua servlet filter chain. Test có thể xanh khi production đã vô tình:

- Bỏ `oauth2ResourceServer(...).jwt(...)`.
- Để `/api/orders` nằm ngoài mọi security chain hoặc matcher sai.
- Cho phép mọi user có token đọc đơn của người khác.
- Chỉ kiểm tra JWT tồn tại, không validate signature/issuer/audience.
- Cấu hình sai scope làm account chỉ có quyền đọc vẫn gọi POST được.
- Trả 200/500 thay vì 401/403 khi bị chặn; lộ thông tin về tài nguyên không thuộc quyền.
- Viết database trước khi thực hiện kiểm tra quyền.

**Security filter chain là một phần của hành vi hệ thống.** Muốn chứng minh nó được áp dụng trên đường HTTP, cần gửi request qua một điểm vào thực sự chạy các filter, kiểm tra response và **tác dụng phụ không mong muốn**.

## 2. Một request đi qua những gì?

Trong ứng dụng Servlet với Spring MVC và Spring Security 6, sơ đồ tổng quát:

```mermaid
sequenceDiagram
    participant Client as HTTP client / JUnit
    participant Servlet as Servlet container
    participant Proxy as DelegatingFilterProxy
    participant FCP as FilterChainProxy
    participant Chain as SecurityFilterChain
    participant MVC as DispatcherServlet
    participant Service as OrderService
    participant DB as PostgreSQL
    Client->>Servlet: POST /api/orders + Bearer token
    Servlet->>Proxy: Servlet Filter invocation
    Proxy->>FCP: springSecurityFilterChain
    FCP->>FCP: Chọn chain đầu tiên khớp securityMatcher
    FCP->>Chain: Các security filters theo cấu hình
    Note over Chain: Parse Bearer + verify JWT<br/>set SecurityContext, authorize
    alt Thiếu/sai token hoặc thiếu quyền
        Chain-->>Client: 401 hoặc 403
    else Được phép qua lớp HTTP
        Chain->>MVC: Tiếp tục filter chain
        MVC->>Service: Controller/service
        Service->>DB: SQL trong transaction
        DB-->>Service: Kết quả / commit
        Service-->>Client: 201 + JSON
    end
```

Các tên filter thực tế khác nhau theo loại ứng dụng, phiên bản Spring Security và cơ chế authentication. Với resource server Bearer/JWT, có thể gặp:

- `SecurityContextHolderFilter`: liên quan đến ngữ cảnh bảo mật trong request.
- `BearerTokenAuthenticationFilter`: trích xuất Bearer token, chuyển cho authentication manager/decoder.
- `ExceptionTranslationFilter`: chuyển một số lỗi authentication/authorization thành HTTP response theo policy.
- `AuthorizationFilter`: thực thi rule cấp HTTP sau khi tìm được authentication.
- Các filter liên quan headers, CORS, CSRF, session, anonymous authentication tùy cấu hình.

**Không dựa vào một sơ đồ thứ tự tuyệt đối** rồi đoán behavior: filter chain được chọn, filter nào được bật và vị trí của custom filter mới là những điều cần kiểm chứng trong ứng dụng cụ thể.

### 2.1. Authentication và authorization khác nhau

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Authentication** | Request đại diện cho principal nào và bằng chứng có hợp lệ? | JWT signature đúng, chưa hết hạn, issuer/audience được tin cậy |
| **Authorization ở HTTP boundary** | Principal này có quyền gọi path/method? | `SCOPE_orders.write` được POST `/api/orders` |
| **Authorization ở domain/resource** | Principal có quyền với tài nguyên/dữ liệu cụ thể? | `owner_sub` của order khớp `sub` trong JWT |
| **Business validation** | Dù có quyền, thao tác có đúng rule? | `quantity > 0`, còn tồn kho, không duplicate request |
| **Persistence/side effect** | Không được phép thì dữ liệu có thực sự không đổi? | Không INSERT order/outbox, không gọi payment provider |

Một request JWT hợp lệ vẫn có thể bị từ chối. “Authenticated” **không** đồng nghĩa “có mọi quyền”.

### 2.2. 401, 403 và 404 nên được kiểm tra theo contract

| Request | Kết quả kỳ vọng phổ biến | Diễn giải |
| --- | --- | --- |
| Không có Bearer token vào endpoint bảo vệ | **401** | Chưa xác thực được principal |
| JWT sai format/signature/issuer/audience hoặc expired | **401** | Authentication không hợp lệ |
| Token hợp lệ, thiếu scope cho thao tác | **403** | Đã xác thực nhưng không đủ quyền |
| Token hợp lệ, scope đúng nhưng tài nguyên thuộc user khác | **403 hoặc 404** theo policy | Domain authorization không cho truy cập |
| Token hợp lệ, quyền đúng, dữ liệu hợp lệ | 200/201/... theo API | Được đi qua các lớp bảo mật |
| Token hợp lệ nhưng input nghiệp vụ sai | 400/409/... theo API | Không đánh đồng business error với authentication |

Với resource server chuẩn, response 401 thường có header `WWW-Authenticate: Bearer`; chi tiết lỗi có thể thay đổi theo implementation và cấu hình. Không viết test phụ thuộc nguyên văn error description nếu nó không nằm trong hợp đồng công bố. Tránh trả token, stacktrace hay thông tin nhạy cảm trong body lỗi.

## 3. “Request thực tế” có nhiều mức

| Cách chạy | Có dùng filter chain thật? | Có socket HTTP thật? | Kiểm tra tốt |
| --- | --- | --- | --- |
| Gọi controller method trực tiếp | Không | Không | Logic/controller unit |
| `@WithMockUser` trong test method gọi service | Không qua HTTP filter | Không | Method security và SecurityContext trong JVM nếu được cấu hình |
| `MockMvc` với filters được đăng ký | **Có thể có** filter thật | Không | Servlet/Spring Security/MVC trong mock request pipeline |
| `MockMvc` + `with(jwt())` | Có thể có authorization filters, nhưng JWT decoder được **bỏ qua** cho token giả lập | Không | Scope/authority rule, không phải signature/issuer validation |
| `@SpringBootTest(RANDOM_PORT)` + `TestRestTemplate` | **Có**, nếu security được đăng ký đúng | **Có** | Client → socket → servlet filters → controller → service → DB |
| Live app + IdP/JWKS stub qua HTTP | Có | Có ở các ranh giới đã dựng | Xử lý token/JWKS network, refresh key, cache, lỗi IdP |
| Staging/sandbox có IdP thật | Có | Có, qua TLS/network thật | Một số điều kiện vận hành, IAM và provider thực |

**Điểm quan trọng:** `@SpringBootTest` không tự bảo đảm security chain được bật đúng. Cấu hình ứng dụng có thể bỏ security filter, áp dụng sai matcher hoặc có profile test vô tình `permitAll`. Vì vậy test phải có **negative cases**: request thiếu token, sai token và thiếu quyền **phải bị chặn**.

### 3.1. `@WithMockUser` không đi theo HTTP qua cổng khác

`@WithMockUser` thường đặt authentication vào `SecurityContext` của **test thread**. Với `RANDOM_PORT`, HTTP server xử lý request trong thread/connection riêng. SecurityContext của test method không tự “bay” qua socket.

Do đó:

```java
@WithMockUser(username = "alice", authorities = "SCOPE_orders.write")
@Test
void example() {
    // Không mặc nhiên tạo Bearer header khi gọi TestRestTemplate.
}
```

không thay cho header `Authorization` của request thật. Nếu endpoint bảo vệ trả 401, đó có thể là kết quả đúng.

### 3.2. `MockMvc.with(jwt())` kiểm gì và không kiểm gì?

`SecurityMockMvcRequestPostProcessors.jwt()` tạo hoặc cung cấp `JwtAuthenticationToken` cho mock request, thuận tiện để kiểm tra rule:

```java
mockMvc.perform(post("/api/orders")
        .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.write")))
        .with(csrf())
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
                {"requestId":"...","sku":"BOOK-1","quantity":1}
                """))
    .andExpect(status().isCreated());
```

Đây là **minh họa mức MockMvc**, cần cấu hình/import và fixture phù hợp. `with(jwt())` không gửi chuỗi JWT được ký qua `BearerTokenAuthenticationFilter` như HTTP thật, và không chứng minh `JwtDecoder` xác minh signature/issuer/audience. `with(csrf())` chỉ cần khi CSRF được bật cho request; không áp dụng máy móc cho bearer-only API đã quyết định tắt CSRF an toàn.

Muốn kiểm **JWT thật**, hãy tự phát hành token test được ký bằng private key trong test context và gửi nó qua `Authorization: Bearer ...`.

## 4. Cấu hình bảo mật của ứng dụng mẫu

### 4.1. Hợp đồng nghiệp vụ

Giả sử Spring Boot Servlet API dùng:

- `POST /api/orders`: cần JWT hợp lệ mang scope `orders.write`. Khi thành công, tạo order mới cho `sub` của token và trả 201.
- `GET /api/orders/{id}`: cần scope `orders.read`. Chỉ principal sở hữu order được đọc.
- Các đường `/api/**` còn lại: bị từ chối nếu chưa được quy định.
- Các đường ngoài `/api/**`: cũng bị từ chối mặc định trong ví dụ, để không để lộ endpoint ngoài ý muốn.
- Ứng dụng nhận Bearer token trong `Authorization`, **không dùng cookie/session làm credential cho API này**.
- PostgreSQL là nguồn dữ liệu thật; migrations tạo bảng trước test.

Đây là hợp đồng **minh họa**, không phải policy áp dụng cho mọi sản phẩm. Cần điều chỉnh security, scope, URL, error masking, CSRF/CORS, health check và nghiệp vụ theo dự án.

### 4.2. SecurityFilterChain: chọn path và rule theo HTTP method

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ApiSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            // Chỉ hợp lệ cho API Bearer-only không dựa vào cookie
            // hoặc credential browser tự đính kèm.
            .csrf(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders.write")
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain fallbackChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().denyAll())
            .build();
    }
}
```

**Tại sao cần hai chain?**

- `securityMatcher("/api/**")` ở chain 1 quyết định **chain đó có được chọn** cho request hay không.
- `requestMatchers(...)` **bên trong chain** chỉ quyết định quyền ở những request đã đi vào chain.
- `FilterChainProxy` chọn **chain đầu tiên** match, không ghép filter của mọi chain với nhau.
- Fallback chain 2 bảo đảm path ngoài `/api/**` **không bị bỏ trống bảo mật** trong ví dụ.

**Lưu ý vận hành:** Fallback deny-all cố ý chặn cả health/readiness, actuator và tài nguyên tĩnh. Một ứng dụng production có thể cho phép một số endpoint cần thiết theo policy, nhưng phải định nghĩa chúng rõ ràng và kiểm thử để tránh `permitAll` quá rộng. Nếu ứng dụng đã có nhiều chain, thứ tự `@Order` và matcher phải được rà soát đầy đủ.

### 4.3. Scope mapping

Spring Security resource server với cấu hình JWT mặc định thường dùng `JwtGrantedAuthoritiesConverter` để đọc scope từ claim `scope` hoặc `scp` và thêm prefix `SCOPE_`:

```text
JWT claim: "scope": "orders.read orders.write"
              -> authorities:
                 SCOPE_orders.read
                 SCOPE_orders.write
```

Nếu provider thật sử dụng claim khác (ví dụ `roles`, `permissions`) hoặc scope format khác, cần `JwtAuthenticationConverter` phù hợp. Đừng vừa tùy chỉnh converter vừa viết test dùng một format không có trong token production.

Một lỗi thường gặp: JWT có `scope=orders.write` nhưng rule kiểm `ROLE_ADMIN` hoặc `orders.write` không có prefix. Test phải dùng **token claim thật** và assert 401/403 đúng, thay vì đưa authorities trực tiếp qua `@WithMockUser` rồi bỏ qua mapping.

### 4.4. CSRF phải dựa trên cơ chế credential

Trong ví dụ, API chỉ nhận Bearer token trong header do client chủ động gửi, không dùng session cookie hoặc browser credential tự gửi. Vì vậy ví dụ **chủ động** tắt CSRF cho chain này.

Không kết luận “stateless = luôn tắt CSRF an toàn”. Nếu ứng dụng dùng cookie, Basic authentication được browser tự gửi, session-based login hoặc mixed credential, CSRF threat model có thể khác. Khi cần CSRF, test phải kiểm tra POST không token CSRF bị 403 và POST có token CSRF được phép đi tiếp; không đưa `csrf().disable()` vào production chỉ để bài test xanh.

## 5. Dữ liệu và quyền sở hữu: bảo mật không dừng ở filter

### 5.1. Migration PostgreSQL minh họa

File SQL migration trong **dự án mẫu** có thể là:

```sql
-- db/migration/V1__create_orders.sql
CREATE TABLE orders (
    id         UUID PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE,
    owner_sub  VARCHAR(160) NOT NULL,
    sku        VARCHAR(100) NOT NULL,
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    status     VARCHAR(30) NOT NULL
);

CREATE INDEX ix_orders_owner
    ON orders(owner_sub);
```

Trong bài kiểm thử thật, để Flyway/Liquibase chạy migration lên PostgreSQL Testcontainers trước khi API nhận request. Không dựa vào bảng đã có từ máy developer hoặc Hibernate `ddl-auto=create` để che migration thiếu.

### 5.2. Controller giữ identity do Spring Security xác thực

```java
import java.net.URI;
import java.util.UUID;

import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

record CreateOrderRequest(
        UUID requestId, String sku, int quantity) {}

record OrderView(
        UUID orderId,
        UUID requestId,
        String ownerSub,
        String status) {}

@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @PostMapping
    ResponseEntity<OrderView> create(
            @RequestBody CreateOrderRequest request,
            Authentication authentication) {
        OrderView result = service.create(
                request, authentication.getName());
        return ResponseEntity
                .created(URI.create("/api/orders/" + result.orderId()))
                .body(result);
    }

    @GetMapping("/{id}")
    OrderView get(@PathVariable UUID id,
                  Authentication authentication) {
        return service.get(id, authentication.getName());
    }
}
```

Ở đây `authentication.getName()` thường tương ứng claim `sub` với cấu hình `JwtAuthenticationToken` mặc định. Nếu dự án đổi principal claim hoặc dùng token exchange, phải xác định rõ **identity authoritative**.

**Không** nhận `ownerSub` từ JSON request rồi tin đó là người đang tạo order:

```java
// Sai nếu không kiểm chứng:
// service.create(request, request.ownerSub());
```

Một attacker có thể tự đặt owner ID của người khác. Principal phải đến từ authentication/authorization context tin cậy, rồi tiếp tục được kiểm tra ở service/data layer.

### 5.3. Service ngăn IDOR/BOLA bằng truy vấn theo owner

```java
import java.util.List;
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
class OrderService {
    private final JdbcTemplate jdbc;

    OrderService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public OrderView create(CreateOrderRequest request,
                            String subject) {
        if (request.quantity() <= 0) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "quantity must be positive");
        }

        UUID id = UUID.randomUUID();
        jdbc.update("""
            INSERT INTO orders(
                id, request_id, owner_sub, sku, quantity, status)
            VALUES (?, ?, ?, ?, ?, 'CREATED')
            """,
            id, request.requestId(), subject,
            request.sku(), request.quantity());

        return new OrderView(
                id, request.requestId(), subject, "CREATED");
    }

    @Transactional(readOnly = true)
    public OrderView get(UUID id, String subject) {
        List<OrderView> rows = jdbc.query("""
            SELECT id, request_id, owner_sub, status
            FROM orders
            WHERE id = ? AND owner_sub = ?
            """,
            (rs, rowNum) -> new OrderView(
                rs.getObject("id", UUID.class),
                rs.getObject("request_id", UUID.class),
                rs.getString("owner_sub"),
                rs.getString("status")),
            id, subject);

        return rows.stream().findFirst().orElseThrow(
                () -> new ResponseStatusException(
                    HttpStatus.NOT_FOUND, "order not found"));
    }
}
```

**Vì sao cần cả SQL predicate `owner_sub = ?`?**

HTTP rule chỉ biết principal có scope `orders.read`. Một user B có scope đọc vẫn không được xem order của user A. Dùng predicate cùng lúc `id` và `owner_sub` giúp tránh trả nhầm row; API trong ví dụ trả 404 để không làm lộ việc order của người khác tồn tại. Nếu domain dùng 403, test phải đổi expected theo policy.

**Giới hạn của code minh họa:** Chưa có catalog, kiểm tra SKU, outbox, idempotent replay, optimistic locking, audit hoặc rule thực về tồn kho. Những phần đó cần được triển khai và test riêng khi thuộc scope của Order API thực tế.

## 6. Test JWT thật mà không phụ thuộc IdP công khai

### 6.1. Chúng ta muốn kiểm tra gì?

Một bài test có `RANDOM_PORT` và Bearer token **được ký thật** nên chứng minh:

- `BearerTokenAuthenticationFilter` thực sự nhận request.
- `JwtDecoder` kiểm tra **chữ ký**, **issuer**, **audience** và **expiration** theo chính sách.
- Claim `scope` được chuyển thành authority đúng.
- HTTP authorization chặn POST với scope đọc, GET với scope ghi.
- Phần domain chặn người khác đọc order, ngay cả khi có scope đọc.
- Khi security từ chối request, **không có INSERT order**, không gọi bước nghiệp vụ phải nằm sau authorization.
- Khi hợp lệ, request thực đi tới controller/service và dữ liệu được commit vào PostgreSQL.

Để test độc lập khỏi IdP thật, test có thể tạo **RSA KeyPair** lúc Spring context khởi động, phát JWT bằng `JwtEncoder` và cấu hình `JwtDecoder` với public key tương ứng.

Phương án này **không mock `JwtDecoder.decode(...)`** và không bỏ qua filter: JWT vẫn được parse, verify chữ ký và validate claims thật. Nhưng nó **không kiểm tra network tới JWKS endpoint**, key rotation hoặc TLS của IdP; những ranh giới đó cần bài integration riêng (xem mục 11).

### 6.2. Dependencies minh họa

Với Spring Boot 3.x, Java 17+ và Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    implementation("org.flywaydb:flyway-core")
    implementation("org.flywaydb:flyway-database-postgresql")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-testcontainers")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testImplementation("org.springframework.security:spring-security-test")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Danh sách là ví dụ; module Flyway/phiên bản dependency phải thống nhất theo Spring Boot BOM và build hiện có. `spring-security-test` hữu ích cho MockMvc và annotation tests, nhưng bài HTTP JWT dưới đây **không dùng mock-user**.

### 6.3. Test-only signer và decoder có validation

Đặt `@TestConfiguration` sau **trong test class** hoặc import qua Spring test context. KeyPair được **sinh tại runtime**, không hardcode private key vào repository.

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;
import java.util.List;

import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.jwk.source.ImmutableJWKSet;
import com.nimbusds.jose.jwk.source.JWKSource;
import com.nimbusds.jose.proc.SecurityContext;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.*;

@TestConfiguration(proxyBeanMethods = false)
class TestJwtMaterial {

    static final String ISSUER = "https://issuer.integration.test";
    static final String AUDIENCE = "orders-api";

    @Bean
    KeyPair testKeyPair() throws Exception {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("RSA");
        generator.initialize(2048);
        return generator.generateKeyPair();
    }

    @Bean
    JwtEncoder jwtEncoder(KeyPair keyPair) {
        RSAKey jwk = new RSAKey.Builder(
                (RSAPublicKey) keyPair.getPublic())
                .privateKey((RSAPrivateKey) keyPair.getPrivate())
                .keyID("it-rsa")
                .build();

        JWKSource<SecurityContext> source =
                new ImmutableJWKSet<>(new JWKSet(jwk));
        return new NimbusJwtEncoder(source);
    }

    @Bean
    JwtDecoder jwtDecoder(KeyPair keyPair) {
        NimbusJwtDecoder decoder =
                NimbusJwtDecoder.withPublicKey(
                    (RSAPublicKey) keyPair.getPublic())
                .build();

        var defaultWithIssuer =
                JwtValidators.createDefaultWithIssuer(ISSUER);

        JwtClaimValidator<List<String>> audienceRule =
                new JwtClaimValidator<>(
                    JwtClaimNames.AUD,
                    audiences -> audiences != null
                        && audiences.contains(AUDIENCE));

        decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                    defaultWithIssuer, audienceRule));
        return decoder;
    }
}
```

**Vì sao đoạn test config có ích?**

- JWT được ký RS256 bằng private key sinh trong test; decoder chỉ biết public key.
- Một token tự ý sửa payload hoặc ký bằng key khác không pass signature.
- `JwtValidators.createDefaultWithIssuer` bao gồm kiểm tra thời gian mặc định liên quan và issuer.
- Audience validator riêng chặn token dành cho resource khác.
- Test vẫn đi qua security filter chain và `JwtDecoder` thay vì tự đặt `SecurityContextHolder`.

**Điểm cần kiểm soát:** Nếu production đã khai báo một `JwtDecoder` bean riêng, import test bean có thể gây conflict/override. Khi áp dụng phải cấu hình profile test rõ ràng, dùng chung **policy validation production** và chỉ thay nguồn key khi cần; không “đè decoder” khiến test che rule production. Mẫu dưới đây giả định ứng dụng dùng resource-server auto-configuration và chưa có một bean decoder khác trùng tên.

## 7. JUnit + Spring Boot + PostgreSQL Testcontainers: HTTP thật qua filter chain

### 7.1. Khởi tạo lớp test

Ví dụ này giả định `ApiSecurityConfig`, `OrderController`, `OrderService` và migration ở mục 4–5 tồn tại trong application. Lớp test gắn `TestJwtMaterial` vào context, nhưng **không thay SecurityFilterChain bằng mock**.

```java
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Import;
import org.springframework.http.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.*;
import org.springframework.test.annotation.DirtiesContext;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Import(TestJwtMaterial.class)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class RealBearerSecurityHttpIT {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired TestRestTemplate http;
    @Autowired JwtEncoder encoder;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper mapper;

    private String issueToken(
            String subject, String scope,
            String issuer, String audience,
            Instant issuedAt, Instant expiresAt) {
        JwtClaimsSet claims = JwtClaimsSet.builder()
                .subject(subject)
                .issuer(issuer)
                .audience(List.of(audience))
                .issuedAt(issuedAt)
                .expiresAt(expiresAt)
                .claim("scope", scope)
                .build();

        JwsHeader header = JwsHeader.with(SignatureAlgorithm.RS256)
                .keyId("it-rsa")
                .build();

        return encoder.encode(
                JwtEncoderParameters.from(header, claims))
                .getTokenValue();
    }

    private String validToken(String subject, String scope) {
        Instant now = Instant.now();
        return issueToken(
                subject, scope,
                TestJwtMaterial.ISSUER,
                TestJwtMaterial.AUDIENCE,
                now.minusSeconds(5),
                now.plusSeconds(600));
    }

    private HttpHeaders headersWithBearer(String token) {
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        if (token != null) {
            headers.setBearerAuth(token);
        }
        return headers;
    }

    private ResponseEntity<String> create(
            UUID requestId, String token) {
        HttpEntity<Map<String, Object>> request = new HttpEntity<>(
                Map.of(
                    "requestId", requestId.toString(),
                    "sku", "BOOK-IT",
                    "quantity", 2),
                headersWithBearer(token));

        return http.exchange(
                "/api/orders", HttpMethod.POST,
                request, String.class);
    }

    private ResponseEntity<String> get(
            UUID orderId, String token) {
        return http.exchange(
                "/api/orders/" + orderId,
                HttpMethod.GET,
                new HttpEntity<>(headersWithBearer(token)),
                String.class);
    }

    private int rowsFor(UUID requestId) {
        return jdbc.queryForObject("""
                SELECT COUNT(*) FROM orders WHERE request_id = ?
                """, Integer.class, requestId);
    }

    private void cleanup(UUID requestId) {
        // Chỉ xóa row do bài test này sở hữu.
        jdbc.update(
                "DELETE FROM orders WHERE request_id = ?",
                requestId);
    }

    @Test
    void noBearerTokenGets401AndDoesNotWriteDb() {
        UUID requestId = UUID.randomUUID();
        try {
            ResponseEntity<String> response =
                    create(requestId, null);

            assertThat(response.getStatusCode())
                    .isEqualTo(HttpStatus.UNAUTHORIZED);
            assertThat(rowsFor(requestId)).isZero();
        } finally {
            cleanup(requestId);
        }
    }

    @Test
    void validJwtAndWriteScopePassRealHttpAndCommit() throws Exception {
        UUID requestId = UUID.randomUUID();
        String alice = "learner-alice";
        String bothScopes = "orders.read orders.write";

        try {
            ResponseEntity<String> response =
                    create(requestId, validToken(alice, bothScopes));

            assertThat(response.getStatusCode())
                    .isEqualTo(HttpStatus.CREATED);
            assertThat(response.getHeaders().getLocation())
                    .isNotNull();

            JsonNode body = mapper.readTree(response.getBody());
            UUID orderId = UUID.fromString(
                    body.path("orderId").asText());
            assertThat(body.path("requestId").asText())
                    .isEqualTo(requestId.toString());
            assertThat(body.path("ownerSub").asText())
                    .isEqualTo(alice);
            assertThat(body.path("status").asText())
                    .isEqualTo("CREATED");

            // JDBC đọc sau HTTP response ở test thread,
            // không nằm trong transaction server.
            Map<String, Object> db = jdbc.queryForMap("""
                    SELECT owner_sub, status, quantity
                    FROM orders
                    WHERE id = ? AND request_id = ?
                    """, orderId, requestId);
            assertThat(db.get("owner_sub")).isEqualTo(alice);
            assertThat(db.get("status")).isEqualTo("CREATED");
            assertThat(((Number) db.get("quantity")).intValue())
                    .isEqualTo(2);

            // Cùng JWT có read scope: GET được phép.
            ResponseEntity<String> read = get(
                    orderId, validToken(alice, bothScopes));
            assertThat(read.getStatusCode()).isEqualTo(HttpStatus.OK);
            assertThat(read.getBody()).contains(
                    orderId.toString());
        } finally {
            cleanup(requestId);
        }
    }

    @Test
    void authenticatedButMissingWriteScopeGets403() {
        UUID requestId = UUID.randomUUID();
        try {
            // JWT thật và hợp lệ, nhưng chỉ có quyền đọc.
            ResponseEntity<String> response = create(
                    requestId, validToken("reader", "orders.read"));

            assertThat(response.getStatusCode())
                    .isEqualTo(HttpStatus.FORBIDDEN);
            assertThat(rowsFor(requestId)).isZero();
        } finally {
            cleanup(requestId);
        }
    }

    @Test
    void badSignatureIssuerAudienceAndExpiryGet401() {
        UUID requestId = UUID.randomUUID();
        Instant now = Instant.now();

        String signedButWrongIssuer = issueToken(
                "alice", "orders.write",
                "https://wrong-issuer.test",
                TestJwtMaterial.AUDIENCE,
                now.minusSeconds(20), now.plusSeconds(600));

        String signedButWrongAudience = issueToken(
                "alice", "orders.write",
                TestJwtMaterial.ISSUER,
                "another-resource",
                now.minusSeconds(20), now.plusSeconds(600));

        // Expired lâu hơn default clock skew của JwtDecoder.
        String expired = issueToken(
                "alice", "orders.write",
                TestJwtMaterial.ISSUER,
                TestJwtMaterial.AUDIENCE,
                now.minusSeconds(3600), now.minusSeconds(600));

        String good = validToken("alice", "orders.write");
        String wrongSignature = good.substring(
                0, good.lastIndexOf('.') + 1) + "AAAA";

        try {
            for (String bad : List.of(
                    signedButWrongIssuer,
                    signedButWrongAudience,
                    expired,
                    wrongSignature,
                    "not.a.valid.jwt")) {
                assertThat(create(requestId, bad).getStatusCode())
                        .isEqualTo(HttpStatus.UNAUTHORIZED);
            }
            assertThat(rowsFor(requestId)).isZero();
        } finally {
            cleanup(requestId);
        }
    }

    @Test
    void readerCannotGetAnotherUsersOrder() throws Exception {
        UUID requestId = UUID.randomUUID();
        try {
            ResponseEntity<String> created =
                    create(requestId,
                        validToken("alice", "orders.write"));
            assertThat(created.getStatusCode())
                    .isEqualTo(HttpStatus.CREATED);
            UUID orderId = UUID.fromString(
                    mapper.readTree(created.getBody())
                        .path("orderId").asText());

            ResponseEntity<String> forbiddenOwner = get(
                    orderId, validToken("bob", "orders.read"));

            // Policy demo: không tiết lộ order của người khác.
            assertThat(forbiddenOwner.getStatusCode())
                    .isEqualTo(HttpStatus.NOT_FOUND);

            ResponseEntity<String> ownRead = get(
                    orderId, validToken("alice", "orders.read"));
            assertThat(ownRead.getStatusCode())
                    .isEqualTo(HttpStatus.OK);
            assertThat(rowsFor(requestId)).isEqualTo(1);
        } finally {
            cleanup(requestId);
        }
    }
}
```

### 7.2. Tại sao đây là integration test bảo mật thực sự?

1. `TestRestTemplate` gửi HTTP tới **server chạy ở cổng ngẫu nhiên**, không gọi trực tiếp controller.
2. Request thật mang chuỗi `Authorization: Bearer <signed JWT>`; Spring Security phải parse, verify và tạo authentication.
3. Cấu hình `SecurityFilterChain` thật quyết định POST/GET dựa trên scope.
4. Test khẳng định **thiếu token → 401** và **thiếu quyền → 403**; nếu chain bị bỏ qua, negative test sẽ fail.
5. JWT đúng signature nhưng sai `iss`/`aud`/`exp` vẫn bị từ chối; đây là bằng chứng về token validation, không chỉ principal giả.
6. Quyền sở hữu order được kiểm tra **sau** khi JWT đã được xác thực: user B có scope đọc vẫn nhận 404 với order của A.
7. PostgreSQL Testcontainers xác nhận order thật được commit với user A; các request bị chặn **không ghi order**.

### 7.3. Những giả định phải làm rõ trước khi áp dụng

- Lớp `ApiSecurityConfig`, `OrderController`, `OrderService`, migration và các DTO phải tồn tại trong ứng dụng.
- Test dùng Spring Boot 3.1+ với `@ServiceConnection` và PostgreSQL. Với setup khác, dùng `@DynamicPropertySource` để khai báo JDBC URL/credentials.
- Test JWT material phải là nguồn `JwtDecoder` được sử dụng trong test profile; không vô tình có hai decoder beans.
- Token và subject trong ví dụ là **dữ liệu giả**. Token được ký và đưa vào request chỉ để kiểm thử, không được dùng key/secret production.
- Test không kiểm tra fetch JWKS qua mạng, key rotation hoặc issuer discovery (mục 11).
- `@DirtiesContext(AFTER_CLASS)` có thể cần để tránh cached Spring context trỏ tới container được JUnit dừng sau class; nó tốn thời gian startup. Suite lớn cần thiết kế lifecycle nhất quán.
- `cleanup` chỉ xóa `orders` theo requestId. Nếu ứng dụng thật có `outbox_events`, order items hoặc FK khác, phải dọn các rows test sở hữu theo thứ tự an toàn.
- Khi HTTP status 201 được trả theo contract đồng bộ, `JdbcTemplate` đọc sau response kiểm chứng dữ liệu đã commit. Với `202 Accepted` hoặc background work, cần polling theo business key và deadline.
- Test không gắn `@Transactional` trên JUnit method: transaction của server request chạy ở thread khác và không bị rollback bởi transaction test.

## 8. Ma trận case cần có cho security filter chain

Không nên chỉ có một case happy path. Một bộ kiểm tra đủ thông tin thường gồm:

| ID | Request | Kỳ vọng | Chứng cứ phụ |
| --- | --- | --- | --- |
| S01 | POST không `Authorization` | 401 | Không có order/outbox mới |
| S02 | GET không `Authorization` | 401 | Không trả dữ liệu nhạy cảm |
| S03 | Bearer token hỏng format | 401 | Không tạo principal |
| S04 | JWT chữ ký sai | 401 | Decoder không chấp nhận token giả |
| S05 | JWT expired | 401 | Không có side effect |
| S06 | JWT sai issuer | 401 | Reject untrusted issuer |
| S07 | JWT sai audience | 401 | Reject token dành cho resource khác |
| S08 | JWT hợp lệ, chỉ `orders.read`, gọi POST | 403 | Không ghi database |
| S09 | JWT hợp lệ, chỉ `orders.write`, gọi GET | 403 | Không lộ order |
| S10 | JWT hợp lệ, scope write, POST đúng | 201 | DB row gắn `sub` thật |
| S11 | JWT hợp lệ, scope read, GET own order | 200 | Body nhất quán DB |
| S12 | JWT hợp lệ, scope read, GET order của user khác | 403/404 theo policy | Không lộ row |
| S13 | Gọi `/api/internal/unknown` | 403/401/404 theo policy | Không rơi sang permitAll |
| S14 | Gọi ngoài `/api/**` | Theo fallback chain | Không có endpoint bỏ bảo vệ |
| S15 | POST cookie/session không có CSRF nếu ứng dụng dùng cookie | 403 theo policy | CSRF thật sự được bật cho chain liên quan |
| S16 | CORS preflight từ origin được phép | Đúng Access-Control-Allow-* | Không nhầm preflight với bearer auth |
| S17 | CORS preflight từ origin bị cấm | Không có CORS grant cho origin đó | Browser không thể đọc response |
| S18 | Token hợp lệ nhưng bị method security deny | 403 | Service mutation chưa xảy ra |
| S19 | Request đến actuator/admin path | Theo matcher/order cụ thể | Không lộ endpoint vận hành |
| S20 | 2 request song song từ hai users | Mỗi user đúng quyền | SecurityContext không lẫn user |

Các mã S13/S14/S16/S17 phụ thuộc policy và cấu hình cụ thể. Không cứng hóa một status duy nhất cho mọi Spring Security version khi route không tồn tại; điều cần chứng minh là **không có đường đi không được phép đến handler hoặc dữ liệu**.

## 9. SecurityMatcher, requestMatchers và nhiều filter chain

### 9.1. Chain được chọn trước, rule được xét sau

```text
GET /api/orders/{id}
  -> SecurityFilterChain @Order(1), securityMatcher("/api/**")
  -> requestMatcher GET "/api/orders/**"
  -> needs SCOPE_orders.read

GET /actuator/env
  -> Chain @Order(1) KHÔNG match
  -> Chain @Order(2) fallback
  -> denyAll
```

Nếu developer đổi nhầm:

```java
http.securityMatcher("/api/admin/**")
    .authorizeHttpRequests(auth -> auth
        .requestMatchers("/api/orders/**").authenticated());
```

thì rule `/api/orders/**` **không hề được xét trong chain đó**. Request có thể rơi sang một chain khác, hoặc nếu không có fallback thì không được Spring Security bảo vệ.

Cần test cả path dương và **path nằm ngoài matcher**; không chỉ kiểm tra matcher bằng lý luận.

### 9.2. Matcher order trong cùng chain cũng quan trọng

Ví dụ:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/**").permitAll()
    .requestMatchers(HttpMethod.POST, "/api/orders")
        .hasAuthority("SCOPE_orders.write"))
```

Rule rộng `/api/**` đứng trước có thể match POST rồi `permitAll`, khiến rule cụ thể không có cơ hội áp dụng. Với Spring Security authorization rule, **thứ tự khai báo matcher là một phần của contract**.

Test `POST không có token phải trả 401` sẽ bắt loại lỗi này, trong khi test chỉ gửi token hợp lệ không bắt được.

### 9.3. `permitAll` không có nghĩa bypass filter

Một endpoint `permitAll` thường **vẫn đi qua các filter của chain**. Ví dụ, nếu request tự gửi header Bearer token sai tới endpoint công khai, token filter có thể thử authenticate và trả 401 trước khi authorization rule `permitAll` được xét.

Đây là lý do không nên tuyên bố “health endpoint permitAll luôn trả 200 bất kể header gì” nếu chưa test và định nghĩa policy. Nếu thực sự cần một endpoint không qua security filters, cấu hình must be deliberate; Spring Security thường khuyến nghị giữ các filter để áp dụng headers/protection thay vì dùng `web.ignoring()` tùy tiện.

### 9.4. FilterChainProxy và filter order là vấn đề vận hành

Khi có custom `OncePerRequestFilter` để audit/correlation, cần xác định nó:

- Là servlet filter được đăng ký **ngoài** Spring Security chain hay filter được thêm vào **trong** chain?
- Có bị đăng ký **hai lần** (vừa `@Component` global, vừa `http.addFilterBefore(...)`) không?
- Chạy trước hay sau authentication, nên nhìn thấy principal hay chỉ raw request?
- Có được gọi lại trên error dispatch/async dispatch không?
- Có vô tình đọc request body rồi làm controller không còn dữ liệu?

Đừng tự suy rằng `OncePerRequestFilter` đảm bảo “một lần duy nhất cho toàn bộ business transaction”. Nó có semantics theo request dispatch và cấu hình. Kiểm thử nên đo số lần callback **trên đúng request/path/dispatch**, không đo một biến static chung giữa các test.

## 10. CSRF và CORS: hai lớp hoàn toàn khác

### 10.1. CSRF bảo vệ thao tác dùng credential browser tự gửi

Ví dụ app dùng session cookie:

```text
Browser lưu session cookie
POST /account/change-email
  -> browser có thể tự kèm cookie
  -> cần kiểm soát cross-site request forgery
```

Nếu ứng dụng bật CSRF, một POST authenticated nhưng thiếu CSRF token có thể bị **403 trước controller**. Đây là điều phải có test âm; không nên vì unit test khó pass mà tắt CSRF cho toàn hệ thống.

`MockMvc` có helper `with(csrf())` để mô phỏng token CSRF trong servlet mock tests. Với HTTP thật, cần đi qua cơ chế cấp CSRF token/cookie/header thực của ứng dụng nếu đây là một phần contract.

**Ví dụ tài liệu dùng Bearer-only API** nên không kiểm `with(csrf())` trong live HTTP test vì chain đã disable CSRF sau phân tích threat model. Không sao chép quyết định này sang ứng dụng dùng cookie/session.

### 10.2. CORS không phải authentication

CORS kiểm soát việc browser có thể đọc một cross-origin response hoặc gửi một số cross-origin request hay không. CORS **không thay thế** authentication/authorization. Một non-browser client có thể gọi API trực tiếp bất kể CORS policy.

Một preflight request có dạng:

```http
OPTIONS /api/orders HTTP/1.1
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

Nếu cho phép origin/method/headers đó, server cần trả response CORS thích hợp trước khi browser gửi request chính thức. Với Spring Security, cần bảo đảm CORS được tích hợp đúng vị trí; nếu preflight chưa có Bearer token mà bị coi là request POST chưa xác thực, browser có thể chặn toàn bộ luồng.

Chỉ gọi `http.cors(Customizer.withDefaults())` chưa đủ nếu application không có nguồn `CorsConfigurationSource`/MVC CORS config đúng. Ví dụ:

```java
@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(List.of("https://app.example.test"));
    cors.setAllowedMethods(List.of("GET", "POST"));
    cors.setAllowedHeaders(
            List.of("Authorization", "Content-Type"));
    cors.setAllowCredentials(false); // Bearer header, không dùng cookies.

    UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", cors);
    return source;
}
```

Để sử dụng, chain phải bật `cors(Customizer.withDefaults())` và import đúng các lớp Spring Web CORS. Code là **phương án cấu hình bổ sung**, không ngầm có mặt trong mẫu `ApiSecurityConfig` ở mục 4.

Bài test CORS nên assert những header thực như `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods` và phản ứng với origin không hợp lệ; không suy từ HTTP status duy nhất rằng browser được phép truy cập.

### 10.3. Preflight pass không cấp quyền POST

Ngay cả khi OPTIONS preflight thành công, request POST thực **vẫn** cần Bearer JWT có scope write. CORS cho phép browser gửi/đọc theo policy origin; nó không cấp quyền tạo order. Hãy có **hai bài test riêng**: CORS preflight và authenticated POST.

## 11. Kiểm thử JWKS/issuer qua network: khi nào cần?

Trong ví dụ mục 7, `JwtDecoder` dùng RSA public key tạo trong context. Nó kiểm tra ký JWT thật và claim validators, nhưng không đi qua luồng lấy public key từ provider.

Nếu production dùng `issuer-uri` hoặc `jwk-set-uri`, cần thêm một bài tích hợp:

1. Khởi chạy WireMock/HTTP stub ở cổng động để phát **OIDC discovery document/JWKS** theo cơ chế app sử dụng.
2. Cấu hình resource server test profile trỏ vào stub issuer/JWKS URL tương ứng, không trỏ tới IdP production.
3. Dùng private key test ký JWT có `kid=A`; JWKS stub trả public key A.
4. Gửi HTTP request thật tới app; assert 200/201 theo scope.
5. Gửi token với `kid=B` khi JWKS chưa có B; kiểm tra policy reject/refetch phù hợp.
6. Mô phỏng JWKS rotation theo policy và cache của decoder; assert token B được chấp nhận **sau khi key hợp lệ xuất hiện**, còn token A xử lý đúng theo rotation policy.
7. Mô phỏng JWKS timeout/5xx; ứng dụng không được fail-open. Có deadline cho cache/network.
8. Kiểm tra issuer/audience, TLS/truststore và metadata theo ranh giới test. Stub local **không tự chứng minh** IdP sandbox/production có issuer/audience tương đương.

**Không** thay `JwtDecoder` bằng Mockito trong bài JWKS này, vì như vậy sẽ loại bỏ chính đường network/validation cần test.

### 11.1. Điểm dễ nhầm: chỉ kiểm `kid` là chưa đủ

`kid` giúp chọn key, không phải chữ ký. Một attacker có thể đưa header `kid` bất kỳ. Decoder phải xác minh signature với key tin cậy và algorithm phù hợp, đồng thời issuer, audience và thời gian.

Test không được chấp nhận token `alg=none` hay algorithm không được cấu hình. Nếu ID provider phục vụ JWKS từ host không tin cậy, nguy cơ tăng; production phải lấy key từ nguồn được cấu hình tin cậy, không từ URL do token/header tùy ý chỉ định.

### 11.2. Khi nào dùng IdP sandbox thật?

Một stub không kiểm được toàn bộ:

- Phân quyền thực của client registration/service account.
- Token endpoint grant/scope/consent policy.
- TLS certificate, mTLS, proxy, firewall, DNS, cloud identity.
- Provider-specific claims, session/logout/revocation, rate limits.
- Key rotation vận hành thực tế và clock skew giữa hệ thống.

Có thể có pipeline sandbox có quota/credentials test được quản lý riêng. Không sử dụng tài khoản thật, production token hoặc dữ liệu người dùng để “tăng tính thực tế” của CI.

## 12. Method security và object-level authorization

### 12.1. HTTP scope chưa bảo vệ toàn bộ dữ liệu

`hasAuthority("SCOPE_orders.read")` cho phép người dùng có scope đọc gọi endpoint, nhưng không xác định họ được đọc **order nào**. Đây là nhóm lỗi thường gọi BOLA/IDOR: Broken Object Level Authorization / Insecure Direct Object Reference.

Đừng chỉ test GET một order do chính user tạo. Phải có case:

```text
Alice tạo order A.
Bob có JWT hợp lệ và scope orders.read.
Bob gọi GET /api/orders/A.
Expected: 404 hoặc 403 theo policy; không có dữ liệu của Alice.
```

Bài ở mục 7 đã minh họa bằng SQL predicate `owner_sub = subject`. Nếu hệ thống có tenant ID, kiểm cả `tenant_id` **và** owner/role. Đừng chỉ so một owner field từ request mà client có thể tự sửa.

### 12.2. Method security bổ sung, không thay filter

Spring Security hỗ trợ `@EnableMethodSecurity` và các annotation như `@PreAuthorize`:

```java
@EnableMethodSecurity
@Configuration
class MethodSecurityConfig {
}

// Ví dụ trên method/service thích hợp:
// @PreAuthorize("hasAuthority('SCOPE_orders.read')")
public OrderView getOrder(UUID id) { ... }
```

Method security giúp kiểm soát call đi vào service từ các đường ngoài HTTP như scheduled jobs hoặc message consumers, **nếu chúng thực sự đi qua Spring proxy và có authentication context**. Self-invocation/call nội bộ có thể không kích hoạt AOP advisor, tùy thiết kế.

Bài HTTP integration cần kiểm tra cả filter và method security:

- Token hợp lệ nhưng thiếu scope bị chặn tại HTTP boundary.
- Một path được permit ở HTTP layer nhưng method service cần quyền vẫn trả 403.
- Nếu method bị gọi từ Kafka consumer/background job, cần mô hình service identity phù hợp; không mặc định có user SecurityContext từ HTTP.

### 12.3. Post-filtering và thông tin nhạy cảm

Một số dự án dùng `@PostAuthorize` hoặc `@PostFilter` sau khi service đã chạy. Các cơ chế này có thể kiểm soát kết quả trả về nhưng **không tự rollback** side effect đã xảy ra trước khi authorization bị từ chối nếu transaction/annotation không được tổ chức đúng.

Với lệnh thay đổi dữ liệu, ưu tiên kiểm tra quyền **trước mutation** trong cùng boundary cần thiết. Negative integration test phải assert **database không thay đổi**, không chỉ HTTP trả 403.

## 13. Trạng thái SecurityContext, session và concurrency

### 13.1. ThreadLocal context không được phép rò giữa request

Trong ứng dụng Servlet thông thường, Spring Security quản lý context theo request/thread và cleanup theo filter lifecycle. Nếu custom filter tự set `SecurityContextHolder` rồi không clear đúng, có nguy cơ principal từ request trước ảnh hưởng request sau trong thread pool.

Một kịch bản hữu ích:

1. Request A với token Alice tạo/read order A.
2. Request B không có token, nhưng dùng lại HTTP connection hoặc đi qua cùng worker pool.
3. B **vẫn phải 401**, không được hưởng identity Alice.
4. Request C với token Bob không được đọc order A.

Bài test cần nhiều HTTP requests có correlation ID riêng. Đừng chỉ gọi `SecurityContextHolder.clearContext()` ở test thread rồi cho rằng server threads đã an toàn.

### 13.2. Stateless không có nghĩa không có state ở mọi nơi

`SessionCreationPolicy.STATELESS` thể hiện policy của Spring Security đối với HTTP session trong chain, nhưng:

- Load balancer, application cache, token revocation list hoặc business session khác vẫn có state.
- JWT access token có thể còn hợp lệ đến `exp` dù user vừa logout nếu không có cơ chế revocation.
- Nếu hệ thống cho phép bearer token từ cookie, threat model CSRF khác với header token chủ động.
- Custom filter có thể dùng shared mutable fields dẫn tới race.

Một security filter nên chủ yếu là **stateless per-request**; không lưu principal cuối vào field của singleton filter.

### 13.3. Async/thread-hop

Nếu servlet async, `@Async` hoặc Reactor/WebFlux tham gia workflow, SecurityContext propagation phụ thuộc cơ chế, không tự động an toàn qua mọi thread. Đừng dùng thông tin user từ ThreadLocal ở background thread mà không có một mô hình identity được truyền/kiểm soát rõ.

Trong WebFlux, tương đương security context thường gắn với **Reactor Context**, không phải chỉ ThreadLocal servlet. Bài test WebFlux phải dùng `WebTestClient` live server và xác minh tương tự; không copy nguyên cấu hình servlet `HttpSecurity` sang `ServerHttpSecurity`.

### 13.4. Hãy kiểm tra nhiều security chains khi chạy song song

Một test concurrency có thể gửi đồng thời request Alice/Bob với khác scope và order IDs, sau đó assert từng response, ownerSub và DB state. Dùng barrier/structured executor để kiểm soát đồng thời, timeout hữu hạn và key riêng; không dùng `Thread.sleep` cố định để “tạo race”.

Không suy từ nhiều request pass rằng hệ thống đã an toàn trước mọi race: những test này chỉ bảo vệ các case và timing được dựng.

## 14. Khả năng tương thích giữa request, transaction và messaging

```mermaid
flowchart LR
    C["HTTP client + JWT"] --> F["Spring Security filter chain"]
    F -->|"401 / 403"| D["Không vào business mutation"]
    F -->|"Được phép"| S["OrderService<br/>domain authorization"]
    S -->|"Deny owner/tenant"| E["403 / 404"]
    S -->|"Allowed"| DB[("PostgreSQL<br/>orders")]
    DB --> O["Transactional outbox"]
    O --> K["Kafka broker"]
    K --> R["Consumer / read model"]
```

Những ranh giới phải tách riêng:

| Bằng chứng | Kiểm tra | Chưa chứng minh |
| --- | --- | --- |
| 401 khi thiếu token | Filter chain/authentication chạy theo policy | Token hợp lệ có đúng scope? |
| 403 khi thiếu scope | HTTP authorization đúng | Owner/tenant authorization đúng? |
| 404/403 cho user khác | Domain authorization đúng | Không có side effect khác trước đó nếu chưa assert |
| HTTP 201 + row đã commit | API, service và DB đúng | Kafka đã nhận outbox event? |
| Outbox row tồn tại | Ý định phát event đã commit | Broker/consumer đã xử lý? |
| Kafka consumer nhận event | Messaging path hoạt động | Projection cuối đúng/idempotent? |

**Nguyên tắc khi test security âm:** Đừng chỉ assert HTTP status. Nếu endpoint có khả năng charge, gửi email, xuất Kafka event hoặc cập nhật database, hãy assert **không phát sinh effect trái phép** đúng phạm vi. Với tác vụ async, quan sát trạng thái cuối bằng polling có deadline và correlation ID, tránh kết luận quá sớm.

### 14.1. Token cho HTTP request không tự trở thành quyền của Kafka consumer

Một consumer chạy background có thể dùng service identity riêng. Không forward Bearer token của người dùng vô hạn vào Kafka message rồi dùng lại sau khi token đã hết hạn hoặc khi trust boundary khác. Khi event chứa actor ID và audit metadata, cần chính sách xác minh, ký và hạn chế PII thích hợp.

Nếu workflow authorization quyết định tại thời điểm HTTP command được chấp nhận, test cần chứng minh action đã được authorize và event phản ánh đúng actor/business intent. Nếu consumer phải re-check quyền ở thời điểm xử lý, đó là **quy tắc khác**, cần test riêng.

## 15. Tổ chức bộ test để không che lỗi bảo mật

### 15.1. Slices nhỏ và full integration

- **Controller/validation slice**: `@WebMvcTest` có `MockMvc` để kiểm route, Jackson, Bean Validation, một số security mappings.
- **HTTP auth integration**: `@SpringBootTest(RANDOM_PORT)` + signed JWT + actual filter chain, xác minh status/scope/token validation.
- **Persistence authorization**: live HTTP + PostgreSQL Testcontainers, kiểm tra owner/tenant isolation và không ghi DB khi bị từ chối.
- **JWKS/IdP integration**: app thật + WireMock key endpoint hoặc sandbox, xác minh refresh/caching/rotation theo policy.
- **Messaging follow-on**: Kafka Testcontainers + consumer, chỉ khi cần chứng minh event và downstream state.
- **Deployment/perimeter**: staging cho ingress/TLS/mTLS/WAF/reverse proxy/security headers nếu có; local RANDOM_PORT không thay thế chúng.

Đặt bài test đúng tầng giúp CI nhanh hơn. Nhưng các quyền quan trọng nên có ít nhất một bài integration đi qua **đường HTTP thật**.

### 15.2. `@AutoConfigureMockMvc(addFilters=false)` là một quyết định có giới hạn

Nếu dùng:

```java
@AutoConfigureMockMvc(addFilters = false)
```

Spring Security filter registrations có thể bị loại khỏi MockMvc pipeline. Điều này phù hợp **một số bài controller thuần** nhưng hoàn toàn không phù hợp khi bạn tuyên bố đang kiểm `SecurityFilterChain`.

Với `MockMvc`, nên đăng ký đúng Spring Security filters và config thật; có thể sử dụng `@AutoConfigureMockMvc(addFilters = true)` nếu setup phù hợp. Nhưng ngay cả khi đã bật, test `with(jwt())` vẫn không thay thế bằng chứng verify signed JWT.

### 15.3. `@WebMvcTest` có thể không nạp đúng security config

Slice test thường chỉ nạp một phần Spring context. Một security chain do ứng dụng tự khai báo có thể không được đưa vào slice theo cách bạn tưởng. Nếu test có mục tiêu kiểm authorization rule của ứng dụng, import chính security configuration tương ứng và kiểm chứng negative cases.

Không kết luận “production security đã pass” chỉ vì `@WebMvcTest` default security trả 401 cho mọi request; điều đó có thể chỉ là Spring Boot auto-configuration không giống policy production.

### 15.4. Security test không dùng tài khoản production

- JWT private key chỉ sinh trong test scope, không commit private key của môi trường thật.
- Không hardcode client secret, bearer token hoặc production access token trong source/CI logs.
- Nếu dùng IdP sandbox, credentials riêng có scopes tối thiểu, rotation và quota được quản lý.
- Không xuất raw `Authorization` trong request logging khi test fail; dùng status, requestId và traceId an toàn.
- Test dữ liệu cá nhân thật không cần thiết để chứng minh scope/owner policy; dùng synthetic UUID/subject.

### 15.5. CI timeout, Testcontainers và isolation

- PostgreSQL container cần readiness và migration hoàn tất trước khi test HTTP.
- `@ServiceConnection` và dynamic mapping tránh hardcode host/port.
- `static @Container` theo class có thể dừng trước khi cached Spring context bị evict; `@DirtiesContext(AFTER_CLASS)` hoặc shared lifecycle đúng sẽ tránh datasource chết.
- Mỗi test có `requestId`/owner/order ID riêng; cleanup đúng bảng/foreign key thuộc quyền sở hữu.
- Không dùng `TRUNCATE CASCADE` trên DB chia sẻ giữa các test parallel.
- JWT expiry test dùng token đã hết hạn với khoảng lệch lớn hơn clock skew, không `Thread.sleep` đến token expiration.
- Timeout network/JUnit/Awaitility hữu hạn; báo lỗi security hay infrastructure riêng thay vì tăng timeouts vô hạn.
- Nếu test kiểm Kafka eventual consistency, dùng polling có deadline và correlation key, không ngủ cố định.

## 16. Chẩn đoán lỗi khi test không đạt

| Triệu chứng | Khả năng nguyên nhân | Kiểm tra tiếp |
| --- | --- | --- |
| Request thiếu JWT vẫn nhận 201 | Chain không match; rule `permitAll` quá rộng; filter registration thiếu | `securityMatcher`, `@Order`, `requestMatchers`, integration negative test |
| Tất cả JWT đều 401 | Sai key/issuer/audience/algorithm/clock hoặc filter decode | JWT claims, decoder validators, test key và Spring profile |
| JWT hợp lệ nhưng POST 403 | Thiếu `SCOPE_` prefix hoặc scope parser khác | Claim `scope`/`scp` và authority converter |
| GET user B thấy order của user A | BOLA/IDOR, domain check thiếu | Query owner/tenant predicate và service tests |
| MockMvc pass, live HTTP fail | `with(jwt())` bỏ token decoder; config thật khác slice | JWT signed + RANDOM_PORT test |
| HTTP 403 nhưng DB vẫn có row | Permission check sau mutation, async side effect detached | Transaction boundary, outbox/external calls |
| CSRF 403 ở POST có session | Thiếu token CSRF hoặc cấu hình intended | Login/cookie + CSRF flow, không disable tùy tiện |
| CORS OPTIONS 401 | Preflight chưa được xử lý đúng trước auth | CorsConfigurationSource + http.cors + request headers |
| Public route có bad Bearer nhận 401 | Token filter xử lý authentication dù `permitAll` | Phân biệt filter vs authorization |
| Unknown `/api/internal` trả 200 | Matcher rộng, fallback fail-open | Test mọi route quan trọng và chain ordering |
| Test pass đơn lẻ, fail khi parallel | Dùng chung requestId, cache context, container lifecycle | UUID per test, cleanup và @DirtiesContext |
| JWT expired vẫn pass | Clock skew, token chưa thực hết hạn hoặc decoder mock | Token exp đủ xa, real decoder validators |
| JWT sai audience vẫn pass | Audience validator chưa được cấu hình | JwtDecoder validation policy |
| Key rotation không được nhận | JWKS cache/fetch/provider stub chưa đúng | Stub keys, kid, cache/timeout, issuer |
| Server có user Alice ở request không token | SecurityContext leak trong custom code/filter | Consecutive requests/concurrency, context cleanup |
| Response 401 lộ token | Error handler/logging không redact | Log capture, exception/headers và logging filters |

Khi debug, dùng `traceId`/correlation ID không nhạy cảm, status, method/path đã được chuẩn hóa và loại lỗi. Đừng dump full Authorization header hoặc bearer JWT vào CI artifact để “dễ đọc”.

## 17. Bài tập: bảo vệ Enrollment API bằng request thực tế

**Bối cảnh:** Nền tảng học tập có `POST /api/enrollments`, `GET /api/enrollments/{id}` và `DELETE /api/enrollments/{id}`. Dữ liệu nằm trong PostgreSQL, event được ghi vào transactional outbox, relay chuyển đến Kafka.

**Policy minh họa:**

- `POST` cần `SCOPE_enrollments.write`; principal tạo enrollment cho chính mình.
- `GET` cần `SCOPE_enrollments.read` và cùng `learner_sub` hoặc quyền admin được định nghĩa rõ.
- `DELETE` cần `SCOPE_enrollments.delete` và quyền của owner/admin.
- Token phải có issuer `https://issuer.integration.test` và audience `enrollments-api`.
- Bị từ chối phải **không có row mới, không xóa row, không ghi outbox event**.
- Một request không có token trả 401; token hợp lệ nhưng thiếu scope trả 403.
- API thật chạy qua HTTP cổng ngẫu nhiên; fixture và order IDs riêng; không dùng production credentials.

### 17.1. Ma trận thực hành

| Case | Request | Kỳ vọng | Side-effect assertion |
| --- | --- | --- | --- |
| E01 | POST không token | 401 | Không có enrollment/outbox mới |
| E02 | POST token sai chữ ký | 401 | Không ghi database |
| E03 | POST token sai issuer/audience | 401 | Không ghi database |
| E04 | POST token expired | 401 | Không ghi database |
| E05 | POST token chỉ có scope read | 403 | Không ghi database |
| E06 | POST token hợp lệ scope write | 201 | Enrollment gắn `sub` từ token |
| E07 | GET enrollment của chính user | 200 | Body khớp row DB |
| E08 | GET enrollment user khác | 403/404 theo policy | Không lộ learner/course data |
| E09 | DELETE thiếu scope delete | 403 | Enrollment còn, không có outbox delete |
| E10 | DELETE hợp lệ | 204/200 theo contract | Row/state và outbox đúng sau commit |
| E11 | JWT còn scope nhưng account bị disabled theo policy | Theo security policy | Không phát sinh side effect |
| E12 | OPTIONS CORS từ origin cho phép | Preflight trả đúng headers | POST thực vẫn cần JWT |
| E13 | Public health có Bearer token không hợp lệ | Theo filter/config policy | Không lộ dữ liệu |
| E14 | Hai user cùng gọi GET/DELETE | Owner/tenant isolation | Không dùng nhầm SecurityContext |
| E15 | Outbox relay sang Kafka | Event/consumer theo contract | Poll downstream với deadline |

### 17.2. Các bước thực hiện

1. Khai báo `SecurityFilterChain` và fallback chain fail-closed; để `POST`/`GET`/`DELETE` có authorities khác nhau.
2. Viết migration PostgreSQL tạo `enrollments` và `outbox_events` với khóa `learner_sub`/`request_id` phù hợp.
3. Dùng PostgreSQL Testcontainers, `@SpringBootTest(RANDOM_PORT)` và HTTP client thật.
4. Sinh RSA keypair test; phát JWT có `sub`, `scope`, `iss`, `aud` và `exp`; ký bằng private key test.
5. Cấu hình `JwtDecoder` xác minh signature/issuer/audience/time và không mock nó trong bài này.
6. Viết bài 401 và 403 **trước** happy path, vì negative cases bắt lỗi chain bị bỏ qua.
7. Gửi POST hợp lệ; đọc DB sau commit, xác minh `learner_sub` không lấy từ payload do caller tự khai.
8. Dùng token người khác để GET/DELETE enrollment đã tạo; kiểm cả status và DB/outbox không đổi.
9. Nếu có CSRF/CORS theo mô hình client, thêm kịch bản preflight và mutation phù hợp; không tắt bảo vệ chỉ để test pass.
10. Thêm một bài JWKS stub/IdP sandbox riêng nếu mục tiêu cần xác minh network hoặc key rotation.
11. Dọn đúng rows do test tạo, theo FK; không xóa toàn bộ schema/topic của runner khác.
12. Nêu rõ ranh giới đã được thử: filter chain, JWT decoder, HTTP, DB và event/consumer nếu có.

### 17.3. Hướng giải logic

```text
HTTP request đến /api/enrollments
    -> FilterChainProxy chọn API chain
    -> BearerTokenAuthenticationFilter đọc header
    -> JwtDecoder kiểm signature, iss, aud, exp
       -> lỗi: 401; dừng trước mutation
    -> authority converter map scope -> SCOPE_*
    -> AuthorizationFilter kiểm HTTP method/path
       -> thiếu quyền: 403; dừng trước mutation
    -> controller lấy authenticated subject
    -> service kiểm owner/tenant/business invariants
       -> deny: 403/404; không ghi dữ liệu
    -> transaction lưu enrollment + outbox
    -> commit
    -> response 201/204 theo contract
    -> relay/Kafka/consumer xử lý theo workflow riêng
```

### 17.4. Câu hỏi tự đánh giá

1. **Gọi controller method trực tiếp có test `FilterChainProxy` không?** Không.
2. **`with(jwt())` trong MockMvc có chứng minh signature JWT đã được verify không?** Không; nó chủ yếu cấp authentication giả để kiểm rule.
3. **Vì sao `@WithMockUser` trong JUnit không tự tạo authentication cho request qua RANDOM_PORT?** Vì SecurityContext ở test thread không đi qua socket.
4. **JWT hợp lệ nhưng thiếu scope nên nhận 401 hay 403?** Thường 403 khi đã authenticated, theo policy.
5. **Vì sao chỉ test POST hợp lệ không đủ?** Chain có thể bị bỏ qua hoặc permitAll; happy path vẫn xanh.
6. **Vì sao phải test user B GET đơn của A dù B có scope read?** Để bắt BOLA/IDOR ở domain authorization.
7. **`securityMatcher` khác `requestMatchers` thế nào?** Cái đầu chọn chain; cái sau xét rule trong chain đã chọn.
8. **`permitAll` có làm filter bỏ qua JWT xấu không?** Không nhất thiết; filter vẫn có thể xử lý header.
9. **Khi nào CSRF cần thiết?** Khi cơ chế authentication/trình duyệt cho phép credentials tự được đính kèm và có nguy cơ CSRF; phải theo threat model.
10. **OPTIONS preflight thành công có nghĩa POST được phép không?** Không; POST vẫn phải qua authentication/authorization.
11. **Vì sao token đúng issuer nhưng sai audience phải bị chặn?** Token có thể được cấp cho resource khác, không dành cho API hiện tại.
12. **Vì sao JWKS stub test khác ký JWT bằng key test inject vào decoder?** Test trước có đường network/key rotation, test sau chủ yếu kiểm decoder/filters.
13. **Vì sao HTTP 403 chưa đủ chứng minh dữ liệu an toàn?** Side effect có thể đã xảy ra nếu quyền bị kiểm sau mutation.
14. **Vì sao `@Transactional` trên test không rollback dữ liệu do HTTP server commit?** Vì request được xử lý trong transaction/server thread riêng.
15. **Một outbox row có chứng minh Kafka consumer đã hoàn tất không?** Không; broker/consumer là những ranh giới khác.

## 18. Checklist trước khi đưa security filter chain integration test vào CI

- [ ] Tôi dùng đúng **application security configuration**, không mock/disable chính filter đang cần kiểm tra.
- [ ] Bài mục tiêu HTTP thực dùng `@SpringBootTest(RANDOM_PORT)` và client gửi request có headers thật.
- [ ] Tôi biết `FilterChainProxy` chọn chain đầu tiên match `securityMatcher`, không ghép mọi chain.
- [ ] Có fallback chain hoặc chính sách rõ cho những request không match API chain.
- [ ] Thứ tự `@Order` và `requestMatchers` được kiểm tra bằng cả path được phép và bị từ chối.
- [ ] Request không token/bad token trả 401 theo contract; không đi vào business mutation.
- [ ] Token hợp lệ nhưng thiếu scope trả 403; DB/outbox không phát sinh effect.
- [ ] JWT test được ký thật và decoder thực sự verify signature, issuer, audience và expiration.
- [ ] Các case wrong signature, wrong iss, wrong aud, expired có dữ liệu/clock skew được kiểm soát.
- [ ] Scope/authority mapping khớp claim thực từ identity provider, không chỉ authorities giả trong test.
- [ ] Domain authorization kiểm tra owner/tenant/role với row thật, không tin owner ID từ payload.
- [ ] User B không đọc/sửa/xóa được tài nguyên user A dù cả hai authenticated.
- [ ] Method security được bật/test nếu service còn được gọi ngoài HTTP.
- [ ] Nếu dùng MockMvc, filter registration và `addFilters` đúng; `with(jwt())` không bị coi là chứng minh token validation.
- [ ] `@WithMockUser` trong test không được nhầm với request Bearer thực qua RANDOM_PORT.
- [ ] CSRF được bật/tắt theo threat model; test cookie/session phù hợp thay vì disable tùy tiện.
- [ ] CORS preflight và actual request được kiểm tra riêng; CORS không thay authentication.
- [ ] Các route ngoài API, actuator, admin, error path và static resources có policy và test rõ.
- [ ] `permitAll` không được nhầm với bypass authentication filters.
- [ ] Nếu có custom filter, kiểm tra thứ tự, duplicate registration, error/async dispatch và cleanup context.
- [ ] JWT test keys/credentials là synthetic runtime-only; không dùng token hay private key production.
- [ ] Nếu cần JWKS/rotation, có bài stub network hoặc sandbox riêng, không chỉ test decoder injected.
- [ ] HTTP 201 được đối chiếu với PostgreSQL state sau commit theo contract; request âm có no-side-effect assertions.
- [ ] Nếu outbox/Kafka tham gia, kiểm tra publish/consumer riêng với deadline và correlation ID.
- [ ] Test HTTP không dựa vào `@Transactional` JUnit để rollback server transaction; cleanup theo business key.
- [ ] PostgreSQL Testcontainers chạy migration thật, fixture mỗi test có UUID riêng.
- [ ] Spring context cache, Testcontainers lifecycle, port động và readiness được kiểm soát trên CI.
- [ ] Test song song không dùng shared mutable principal/token/row hoặc static SecurityContext.
- [ ] Báo cáo test nêu status, endpoint, lỗi auth/authz/domain, nhưng không dump Authorization header.
- [ ] Không ghi JWT, token, secret, session cookie hoặc PII vào logs/traces/fixtures công khai.
- [ ] Kết luận ghi rõ mức đã xác minh: MockMvc filter, live HTTP, signed JWT, JWKS network, database hoặc messaging.

## Ghi nhớ

**Kiểm tra security filter chain bằng request thực tế** không chỉ là đưa một mock principal vào controller: phải gửi HTTP request đi qua **Spring Security filters thật**, xác minh JWT/credential hợp lệ, kiểm tra scope/authority và bảo vệ dữ liệu theo owner/tenant. Những bài test **401/403 âm** đặc biệt quan trọng vì chúng phát hiện cấu hình `permitAll` hoặc matcher bỏ sót mà happy path không thấy. Dùng **JUnit, Spring TestContext, RANDOM_PORT, JWT được ký thật và PostgreSQL Testcontainers** để chứng minh request được phép đi vào transaction, request bị từ chối **không ghi dữ liệu**. Mở rộng bằng CORS/CSRF, JWKS stub, method security và messaging tests đúng ranh giới; với token/fixture riêng, cleanup rõ ràng và logs không lộ secret, bộ kiểm thử bảo mật sẽ ổn định và có ý nghĩa trên CI.
