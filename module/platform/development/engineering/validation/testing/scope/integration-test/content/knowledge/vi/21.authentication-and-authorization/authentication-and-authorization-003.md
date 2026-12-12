# Người dùng chưa xác thực, thiếu quyền và được phép truy cập

## Mục tiêu học tập

Trong một API được bảo vệ bởi Spring Security, cùng một đường dẫn có thể trả **401 Unauthorized**, **403 Forbidden**, **200 OK** hoặc **404 Not Found** tùy người gọi có được xác thực hay chưa, có quyền thực hiện thao tác hay không và có được phép truy cập chính bản ghi được yêu cầu không. Một integration test chỉ thêm `@WithMockUser` rồi assert `200` dễ bỏ qua nhiều lỗi nghiêm trọng: filter bảo mật vô tình bị tắt, token không được xác minh, dữ liệu của tenant khác bị lộ, user chỉ có quyền đọc vẫn có thể ghi, hoặc request bị từ chối nhưng database đã thay đổi.

Bài này nằm trong chương **Xác thực và phân quyền**, thuộc module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Trọng tâm là kiểm thử tích hợp tương tác thật giữa HTTP API, Spring Security, controller, service, database, messaging và các phụ thuộc ngoài; sử dụng JUnit 5, Spring TestContext, Testcontainers, fixture và cô lập dữ liệu để tạo bộ test ổn định trong CI.

Sau bài học, bạn có thể:

- Phân biệt **authentication (xác thực)** với **authorization (phân quyền)**, quyền ở URL, method và mức tài nguyên.
- Xác định khi nào kỳ vọng `401`, `403`, `200` và khi nào cố ý trả `404` để không tiết lộ sự tồn tại của tài nguyên.
- Cấu hình Spring Security resource server cho API dùng Bearer JWT, hiểu vai trò của `SecurityFilterChain` và `@EnableMethodSecurity`.
- Viết JUnit 5 + MockMvc + `spring-security-test` để kiểm ba trạng thái **chưa xác thực / thiếu quyền / được phép** trên cùng endpoint.
- Phân biệt mock security context với kiểm thử **JWT decoder, chữ ký, issuer, audience, expiry** thật.
- Kiểm soát tenant/owner, IDOR/BOLA, CSRF, role/authority mapping và side effect khi request bị từ chối.
- Đối chiếu HTTP response với PostgreSQL Testcontainers và transaction thực thay vì chỉ xác nhận status.

## 1. Xác thực và phân quyền là hai câu hỏi khác nhau

**Authentication** trả lời: *“Người gọi là ai?”* Ví dụ API nhận Bearer token, xác minh chữ ký và thời hạn, rồi tạo một `Authentication` có principal và authorities.

**Authorization** trả lời: *“Danh tính này có được làm việc này trên tài nguyên này không?”* Một principal hợp lệ vẫn có thể không được phép đọc đơn hàng, sửa cấu hình hay xem bản ghi của tổ chức khác.

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["SecurityFilterChain"]
    B --> C{"Danh tính/token hợp lệ?"}
    C -->|Không| D["401: chưa xác thực"]
    C -->|Có| E{"Có authority cho thao tác?"}
    E -->|Không| F["403: đã xác thực nhưng thiếu quyền"]
    E -->|Có| G{"Có quyền trên resource cụ thể?"}
    G -->|Không| H["403 hoặc 404 theo policy"]
    G -->|Có| I["Controller → service → DB"]
    I --> J["200/201 hoặc kết quả nghiệp vụ"]
~~~

Một response `200` không tự chứng minh phân quyền đúng. Cần chứng minh user có quyền được đọc **đúng dữ liệu**, trong khi người thiếu quyền hoặc sai tenant **không đọc/ghi** được dữ liệu đó.

### Ba trạng thái cốt lõi

| Tình huống | Danh tính | Quyền thao tác | Kết quả minh họa |
| --- | --- | --- | --- |
| Chưa xác thực | Không có token hợp lệ | Không đánh giá tiếp | `401 Unauthorized` |
| Đã xác thực nhưng thiếu quyền | Token hợp lệ | Thiếu `SCOPE_orders.read` | `403 Forbidden` |
| Đã xác thực và được phép | Token hợp lệ | Có `SCOPE_orders.read` và sở hữu bản ghi | `200 OK` |
| Có quyền đọc chung nhưng tài nguyên ngoài phạm vi | Token hợp lệ | Có scope nhưng sai tenant/owner | `404` hoặc `403` theo hợp đồng bảo mật |

**Lưu ý ngôn ngữ HTTP:** `401 Unauthorized` có tên lịch sử dễ gây hiểu nhầm: tình huống chính thường là *chưa được xác thực hợp lệ*. `403 Forbidden` chỉ ra request đã được hiểu nhưng không được phép thực hiện. Một ứng dụng sử dụng login bằng session có thể phản hồi redirect `302` đến trang đăng nhập thay vì `401`; phải kiểm theo **security architecture đang triển khai**.

## 2. Hợp đồng thử nghiệm cho API đơn hàng

Ta dùng REST API có hai thao tác:

- `GET /api/orders/{id}`: đọc đơn hàng, cần authority `SCOPE_orders.read`.
- `POST /api/orders`: tạo đơn hàng, cần authority `SCOPE_orders.write`.

Mỗi đơn hàng có `tenantId` và `ownerSub` trong database. User chỉ được đọc đơn nếu đồng thời:

1. Token/danh tính hợp lệ.
2. Có authority đọc đơn hàng.
3. Claim `tenant_id` trùng tenant của đơn.
4. `sub` trùng người sở hữu đơn (trong hợp đồng đơn giản của bài).

Policy ví dụ: nếu người dùng có scope đọc nhưng truy vấn một đơn ngoài tenant/owner của mình, API trả **404** giống bản ghi không tồn tại. Mục tiêu là tránh giúp người dùng dò ID hợp lệ thuộc người khác. Đây là **chính sách của ứng dụng**, không phải mọi API bắt buộc phải che bằng 404.

### Ma trận kỳ vọng

| Request | Xác thực | Quyền | Tài nguyên | Kết quả |
| --- | --- | --- | --- | --- |
| GET đơn A | Không token | — | Đơn A có tồn tại | `401` |
| GET đơn A | JWT bị sửa/không hợp lệ | — | Đơn A có tồn tại | `401` |
| GET đơn A | User A, token hợp lệ | Chỉ `SCOPE_profile.read` | Đơn A | `403` |
| GET đơn A | User A, token hợp lệ | `SCOPE_orders.read` | Đơn A thuộc đúng user/tenant | `200` |
| GET đơn B | User A, token hợp lệ | `SCOPE_orders.read` | Đơn B ở tenant khác | `404` theo policy |
| GET ID không tồn tại | User A, token hợp lệ | `SCOPE_orders.read` | Không có row | `404` |
| POST tạo đơn | Không token | — | Body hợp lệ | `401`, DB không đổi |
| POST tạo đơn | User A, token hợp lệ | Chỉ quyền đọc | Body hợp lệ | `403`, DB không đổi |
| POST tạo đơn | User A, token hợp lệ | `SCOPE_orders.write` | Body hợp lệ | `201`, DB tạo row với identity của token |

Chính sách này phải được áp dụng đồng nhất trên HTTP layer và service, không chỉ trong UI. Client không được tự chọn `tenantId` hoặc `ownerSub` để có thể ghi đơn thay người khác.

## 3. Ranh giới thực thi Spring Security

Trong Spring Security, một request HTTP có thể đi qua các lớp:

~~~mermaid
sequenceDiagram
    participant C as API Client
    participant F as Spring Security Filter Chain
    participant J as JwtDecoder
    participant A as AuthorizationFilter
    participant W as OrderController
    participant S as OrderService
    participant D as PostgreSQL
    C->>F: GET /api/orders/42 + Bearer JWT
    F->>J: Validate token
    J-->>F: Jwt + claims/authorities
    F->>A: Kiểm SCOPE_orders.read
    A-->>F: Permit
    F->>W: Controller method
    W->>S: read(42, sub, tenant_id)
    S->>D: SELECT ... tenant_id/owner_sub
    D-->>S: Row thuộc user hoặc không có
    S-->>W: DTO hoặc Not Found
    W-->>C: 200 hoặc 404
~~~

- **Authentication filter/token decoder** xử lý việc xác định danh tính. Token không hợp lệ không trở thành một principal đáng tin.
- **URL authorization** xác định một yêu cầu có thể đi tới controller không (ví dụ GET phải có scope đọc).
- **Method security** thêm lớp bảo vệ khi service được gọi từ scheduler, consumer, code nội bộ hoặc controller khác, miễn là invocation đi qua Spring proxy và có `SecurityContext` phù hợp.
- **Resource-level authorization** kiểm data ownership/tenant. URL đã permit không đồng nghĩa user được đọc mọi ID.
- **Database** cần thực thi truy vấn có scope chính xác để giảm khả năng IDOR/BOLA.
- **Error handling** quyết định response status/body phù hợp và không rò chi tiết bảo mật.

Không viết test chỉ gọi trực tiếp controller method mà kết luận toàn bộ filter/authorization đã hoạt động. Gọi controller trực tiếp có thể bỏ qua filter chain, argument resolver và HTTP response semantics.

## 4. Cấu hình SecurityFilterChain cho stateless Bearer API

Ví dụ sau giả định Spring Boot 3.x, Spring Security 6.x và OAuth2 Resource Server dùng JWT. API không sử dụng browser session/cookie để xác thực.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http)
            throws Exception {

        return http
                // Chỉ phù hợp cho stateless Bearer API không
                // dựa vào cookie tự gửi để xác thực.
                .csrf(AbstractHttpConfigurer::disable)
                .sessionManagement(session ->
                    session.sessionCreationPolicy(
                        SessionCreationPolicy.STATELESS))
                .authorizeHttpRequests(auth -> auth
                    .requestMatchers(
                        HttpMethod.GET, "/actuator/health")
                        .permitAll()
                    .requestMatchers(
                        HttpMethod.GET, "/api/orders/**")
                        .hasAuthority("SCOPE_orders.read")
                    .requestMatchers(
                        HttpMethod.POST, "/api/orders")
                        .hasAuthority("SCOPE_orders.write")
                    .anyRequest().denyAll())
                .oauth2ResourceServer(oauth ->
                    oauth.jwt(Customizer.withDefaults()))
                .build();
    }
}
~~~

Kết quả cần kiểm:

- GET order không có JWT bị từ chối trước khi vào controller.
- JWT có authority không phù hợp nhận `403`.
- JWT có `SCOPE_orders.read` tới được controller, **nhưng vẫn cần kiểm tenant/owner**.
- POST không được bypass quyền ghi chỉ vì người gọi có quyền đọc.
- Đường dẫn không khai báo bị `denyAll()` (trừ những rule công khai được thêm rõ).
- Các method và đường dẫn có tính đặc thù được xét đúng thứ tự rule; rule tổng quát ở trên có thể che rule phía sau nếu đặt sai.

**Cảnh báo CSRF:** Việc disable CSRF trong ví dụ chỉ phù hợp khi ứng dụng thực sự là stateless API sử dụng Bearer token trong Authorization header và không dựa trên credential tự động gửi của trình duyệt. Nếu ứng dụng có session cookie/form login, không được sao chép cấu hình này vô điều kiện; cần giữ CSRF protection cho thao tác thay đổi trạng thái và test `403` khi thiếu CSRF token.

### Role khác authority

- `hasRole("ADMIN")` theo mặc định kiểm authority `ROLE_ADMIN`.
- `hasAuthority("SCOPE_orders.read")` kiểm **đúng chuỗi** `SCOPE_orders.read`.
- Một JWT có claim `scope="orders.read"` có thể được mapping thành `SCOPE_orders.read` bởi converter chuẩn, nhưng hệ thống có custom claim hoặc custom `JwtAuthenticationConverter` cần test riêng.
- `@WithMockUser(roles="ADMIN")` tạo `ROLE_ADMIN`, **không tự cấp** `SCOPE_orders.read`.

Test quyền phải dùng chính mô hình permission của ứng dụng; đừng trộn role và scope rồi tưởng rằng framework đang tự chuyển đổi.

## 5. JWT hợp lệ không đồng nghĩa mọi claim đáng tin về mặt nghiệp vụ

Một access token thường mang thông tin như:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-a",
  "aud": ["orders-api"],
  "scope": "orders.read",
  "tenant_id": "tenant-a",
  "exp": 1893456000
}
~~~

Đây là payload minh họa, **không phải token đã ký**. Ứng dụng phải xác minh theo policy: chữ ký bằng khóa tin cậy, thuật toán được chấp nhận, issuer, expiry/`nbf`, audience nếu API yêu cầu và việc ánh xạ authority đúng. Không dùng `ObjectMapper` giải mã payload rồi tin `sub`/`tenant_id` chưa qua xác thực chữ ký.

### Các trường hợp authentication cần tách biệt

| Trường hợp | Kết quả mong đợi | Ghi chú |
| --- | --- | --- |
| Không có `Authorization` | `401` đối với endpoint protected | Không vào controller |
| `Authorization: Bearer ...` sai định dạng | `401` | Không trở thành anonymous success |
| JWT hết hạn | `401` | Token đã có chữ ký vẫn hết hiệu lực |
| Chữ ký không hợp lệ | `401` | Không chấp nhận payload bị sửa |
| Issuer không tin cậy | `401` | Validate issuer rõ ràng |
| Audience không phù hợp | `401` nếu policy API yêu cầu audience | Không chỉ dựa vào chữ ký/issuer |
| Token thiếu authority | `403` sau khi xác thực | Phân biệt với token invalid |
| Token hợp lệ, đủ quyền | Tiếp tục resource check | Có thể nhận `200` hoặc `404` |
| Claim `tenant_id` thiếu hoặc sai kiểu | Từ chối theo policy | Không dùng giá trị từ request để thay thế claim thiếu |

Trong một số cấu hình, lỗi token invalid đi qua `BearerTokenAuthenticationEntryPoint`, còn authenticated principal thiếu quyền đi qua `AccessDeniedHandler`. Header `WWW-Authenticate` và response body chính xác phụ thuộc kiểu xác thực và custom handler. Đừng bắt buộc mọi service phải có body JSON `{"error":"unauthorized"}` nếu handler chưa công bố hình dạng đó.

## 6. Schema và entity cho phép kiểm quyền ở mức bản ghi

Một thực hành quan trọng là dùng DB thật để kiểm IDOR/tenant isolation. Bảng đơn hàng minh họa:

~~~sql
CREATE TABLE orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    owner_sub VARCHAR(120) NOT NULL,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(24) NOT NULL
);

CREATE INDEX idx_orders_scope
    ON orders(tenant_id, owner_sub, id);
~~~

JPA entity:

~~~java
import jakarta.persistence.*;

@Entity
@Table(name = "orders")
class OrderEntity {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false, length = 80)
    private String tenantId;

    @Column(name = "owner_sub", nullable = false, length = 120)
    private String ownerSub;

    @Column(name = "sku", nullable = false, length = 80)
    private String sku;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @Column(name = "status", nullable = false, length = 24)
    private String status;

    protected OrderEntity() {}

    OrderEntity(String tenantId, String ownerSub,
                String sku, int quantity) {
        this.tenantId = tenantId;
        this.ownerSub = ownerSub;
        this.sku = sku;
        this.quantity = quantity;
        this.status = "CREATED";
    }

    Long getId() { return id; }
    String getTenantId() { return tenantId; }
    String getOwnerSub() { return ownerSub; }
    String getSku() { return sku; }
    int getQuantity() { return quantity; }
    String getStatus() { return status; }
}
~~~

Repository:

~~~java
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

interface OrderRepository extends JpaRepository<OrderEntity, Long> {
    Optional<OrderEntity> findByIdAndTenantIdAndOwnerSub(
            Long id, String tenantId, String ownerSub);

    boolean existsByTenantIdAndSku(
            String tenantId, String sku);
}
~~~

**Truy vấn scoped** `findByIdAndTenantIdAndOwnerSub` giúp giới hạn dữ liệu được đọc trong cùng câu SQL. Ngược lại, `findById(id)` rồi mới kiểm tenant dễ bị quên authorization ở một endpoint, batch loader hoặc đường gọi nội bộ. Không coi index là cơ chế phân quyền; index chỉ hỗ trợ hiệu năng truy vấn.

Trong kiến trúc phức tạp, ownership có thể gồm vai trò theo nhóm, tổ chức hoặc policy attribute-based access control (ABAC). Khi đó predicate repository/service phải thể hiện đúng chính sách; ví dụ owner-only là một hợp đồng đơn giản để học nguyên tắc.

## 7. Service: bảo vệ thao tác và scope dữ liệu

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

record OrderResponse(
        Long id, String sku, int quantity, String status) {}

record CreateOrderRequest(String sku, int quantity) {}

@Service
class OrderApplicationService {
    private final OrderRepository repository;

    OrderApplicationService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    public OrderResponse read(
            long id, String subject, String tenantId) {
        requireIdentity(subject, tenantId);

        return repository.findByIdAndTenantIdAndOwnerSub(
                    id, tenantId, subject)
                .map(OrderApplicationService::toResponse)
                .orElseThrow(() ->
                    new ResponseStatusException(
                        HttpStatus.NOT_FOUND));
    }

    @Transactional
    @PreAuthorize("hasAuthority('SCOPE_orders.write')")
    public OrderResponse create(
            CreateOrderRequest input,
            String subject,
            String tenantId) {
        requireIdentity(subject, tenantId);
        if (input == null
                || input.sku() == null
                || input.sku().isBlank()
                || input.quantity() <= 0) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST);
        }

        OrderEntity saved = repository.save(
                new OrderEntity(
                    tenantId, subject,
                    input.sku(), input.quantity()));
        return toResponse(saved);
    }

    private static void requireIdentity(
            String subject, String tenantId) {
        if (subject == null || subject.isBlank()
                || tenantId == null || tenantId.isBlank()) {
            throw new AccessDeniedException(
                    "Missing trusted identity claims");
        }
    }

    private static OrderResponse toResponse(OrderEntity entity) {
        return new OrderResponse(
                entity.getId(),
                entity.getSku(),
                entity.getQuantity(),
                entity.getStatus());
    }
}
~~~

### Hai lớp kiểm soát khác nhau

1. `@PreAuthorize` bảo vệ service method theo authority, kể cả khi method được gọi từ một entry point khác trong Spring và invocation đi qua proxy.
2. `findByIdAndTenantIdAndOwnerSub` bảo vệ **chính bản ghi**. Một principal có quyền chung `orders.read` vẫn không thể đọc row của user/tenant khác.

Trong ví dụ, không tìm thấy row sau truy vấn scoped trả `404`. Nghĩa là “không tồn tại” và “không thuộc phạm vi được phép” có cùng response. Đó là chủ ý giảm khả năng dò tài nguyên, **không phải** bảo đảm có thể che mọi khác biệt về timing hoặc hành vi response.

**Cảnh báo proxy:** `@PreAuthorize` với Spring AOP proxy thường không chạy khi một method trong cùng bean gọi `this.protectedMethod()`. Các đường gọi nội bộ phải được thiết kế để không bypass authorization; đừng chỉ tin annotation mà không kiểm các entry point. Security filter chỉ bảo vệ HTTP path, còn policy ở service/repository giúp bảo vệ cả consumer/scheduler/GraphQL/RPC khi được gọi đúng.

## 8. Controller chỉ lấy identity từ SecurityContext

~~~java
import java.net.URI;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderApplicationService service;

    OrderController(OrderApplicationService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    OrderResponse read(
            @PathVariable long id,
            @AuthenticationPrincipal Jwt jwt) {
        return service.read(
                id,
                jwt.getSubject(),
                jwt.getClaimAsString("tenant_id"));
    }

    @PostMapping
    ResponseEntity<OrderResponse> create(
            @RequestBody CreateOrderRequest input,
            @AuthenticationPrincipal Jwt jwt) {
        OrderResponse result = service.create(
                input,
                jwt.getSubject(),
                jwt.getClaimAsString("tenant_id"));

        return ResponseEntity
                .created(URI.create("/api/orders/" + result.id()))
                .body(result);
    }
}
~~~

Các request không có principal JWT phù hợp bị chặn ở filter trước controller theo cấu hình stateless API. Nếu sử dụng nhiều authentication mechanisms, phải kiểm kiểu principal trước khi cast/bind, hoặc thiết kế abstraction như `CurrentUser` có validation.

**Không** lấy `tenantId`/`ownerSub` từ request body/query/header do client tùy ý gửi để làm authority. Nếu hệ thống có header tenant do gateway tin cậy gắn, phải có cơ chế bảo đảm header đã được xác thực/không thể giả mạo và kiểm integration theo kiến trúc đó.

### Body `401` và `403` không tự động theo OrderResponse

Security error có thể xảy ra **trước** controller hoặc `@ControllerAdvice` thông thường. `AuthenticationEntryPoint`/`AccessDeniedHandler` xử lý chúng ở filter chain. Nếu API yêu cầu `application/problem+json` cho 401/403, cần cấu hình handler phù hợp và kiểm response thực; không mặc định vì service dùng `ProblemDetail` thì lỗi ở security filter cũng giống hệt.

## 9. Ba trạng thái trên cùng một GET: bộ test cốt lõi

Để kiểm cùng endpoint có kết quả `401`, `403` và `200`, dùng `spring-security-test` và `MockMvc` với filter chain **được bật**.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.*;

import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.junit.jupiter.api.Test;

@Test
void withoutJwt_returns401() throws Exception {
    long id = seedOrder("tenant-a", "user-a", "SKU-A");
    mvc.perform(get("/api/orders/{id}", id))
        .andExpect(status().isUnauthorized());
}

@Test
void authenticatedWithoutReadPermission_returns403()
        throws Exception {
    long id = seedOrder("tenant-a", "user-a", "SKU-A");

    mvc.perform(get("/api/orders/{id}", id)
            .with(jwt()
                .jwt(token -> token
                    .subject("user-a")
                    .claim("tenant_id", "tenant-a"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_profile.read"))))
        .andExpect(status().isForbidden());
}

@Test
void authenticatedAuthorizedOwner_returns200()
        throws Exception {
    long id = seedOrder("tenant-a", "user-a", "SKU-A");

    mvc.perform(get("/api/orders/{id}", id)
            .with(jwt()
                .jwt(token -> token
                    .subject("user-a")
                    .claim("tenant_id", "tenant-a"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.read"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id").value(id))
        .andExpect(jsonPath("$.sku").value("SKU-A"))
        .andExpect(jsonPath("$.status").value("CREATED"));
}
~~~

Các method này đặt trong test class Spring có `MockMvc` và helper `seedOrder` ở mục tiếp theo; các import cho `@Test` và matcher được trình bày theo hướng minh họa. Mục tiêu không phải kiểm một controller method thuần Java mà là kiểm **request qua Spring Security filter chain, controller, service, repository và database thật**.

### Vì sao `with(jwt())` hữu ích nhưng chưa đủ?

`jwt()` của `spring-security-test` tạo authentication test và gắn vào request. Nó phù hợp để kiểm **authorization của URL/method/resource** nhanh chóng. Nhưng nó **không kiểm chữ ký JWT, issuer, audience hay `JwtDecoder` thực** như một request có raw Bearer token. `authorities(...)` ở đây còn **cấp authorities trực tiếp**, không chứng minh converter production tự ánh xạ claim `scope` thành chuỗi đó.

Vì vậy tách hai nhóm kiểm thử: một nhóm permission matrix với `jwt()` và một nhóm token authentication thực qua Authorization header/decoder/JWKS test.

## 10. Test class với PostgreSQL Testcontainers và security filter thật

Môi trường ví dụ: Spring Boot 3.x có `@ServiceConnection`, Spring Security, Spring Data JPA, Spring TestContext, JUnit 5 và PostgreSQL container.

~~~java
import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.security.oauth2.jwt.BadJwtException;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@AutoConfigureMockMvc // Không addFilters=false
@Testcontainers
@Import(OrderAuthorizationIT.RejectedRawTokenDecoder.class)
class OrderAuthorizationIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @TestConfiguration(proxyBeanMethods = false)
    static class RejectedRawTokenDecoder {
        @Bean
        JwtDecoder jwtDecoder() {
            return rawToken -> {
                throw new BadJwtException(
                    "Raw tokens are rejected in this test class");
            };
        }
    }

    @Autowired MockMvc mvc;
    @Autowired OrderRepository repository;

    private final List<Long> createdIds = new ArrayList<>();

    private long seedOrder(
            String tenantId, String ownerSub, String sku) {
        OrderEntity saved = repository.saveAndFlush(
                new OrderEntity(
                    tenantId, ownerSub, sku, 1));
        createdIds.add(saved.getId());
        return saved.getId();
    }

    @AfterEach
    void cleanup() {
        for (Long id : createdIds) {
            repository.deleteById(id);
        }
    }

    // Các @Test ở mục 9, 11 và 12 đặt trong class này.
}
~~~

**Lý do có `JwtDecoder` test bean:** Resource server cần decoder bean, nhưng nhóm test `jwt()` kiểm permission, **không kiểm cryptographic JWT validation**. Decoder ví dụ từ chối mọi raw token để có thể test một trường hợp token không hợp lệ mà không cần gọi identity provider. Nhóm test riêng cho JWT thật phải thay decoder này bằng decoder thật và JWKS/keys test được kiểm soát.

Với dự án dùng issuer/JWK configuration đặc thù, cần điều chỉnh context để bean không bị trùng và tránh gọi Internet. Database container cần migration thật cho bảng `orders`; có thể bật `spring.jpa.hibernate.ddl-auto=validate` để xác minh schema. Mọi ví dụ test giả định môi trường runtime và dependency đã được cấu hình thích hợp; đây không phải một dự án Java độc lập được cung cấp nguyên vẹn.

### Không vô tình tắt filter

`@AutoConfigureMockMvc(addFilters = false)` hoặc dựng standalone MockMvc không có Spring Security filter sẽ làm mất ý nghĩa của test `401/403`. Khi kiểm security integration, giữ filter và để request thực thi qua Spring context. Nếu test chỉ pass sau khi tắt filter, đó là dấu hiệu thiếu thiết kế fixture/xác thực chứ không phải lý do bỏ security.

## 11. Test JWT raw không hợp lệ khác test thiếu authority

Với decoder test ở mục 10, một Bearer token bất kỳ bị decoder từ chối:

~~~java
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

@Test
void invalidBearerToken_returns401() throws Exception {
    long id = seedOrder("tenant-a", "user-a", "SKU-A");

    mvc.perform(get("/api/orders/{id}", id)
            .header("Authorization", "Bearer invalid-token"))
        .andExpect(status().isUnauthorized());
}
~~~

Test này chứng minh **Bearer token failure đi qua filter và được trả 401**, nhưng **không chứng minh parser/validator production nhận diện chữ ký sai hoặc expiry đúng** vì decoder chỉ là stub từ chối.

### Test JWT thực cần gì?

Để kiểm validation thực, thêm một nhóm integration test riêng với:

1. **Khóa ký RSA/EC dành riêng test** (không sử dụng secret production).
2. Một **JWKS endpoint local** qua WireMock/MockWebServer hoặc test issuer tin cậy.
3. `JwtDecoder` thật (ví dụ Nimbus) được cấu hình thuật toán, issuer và audience đúng hợp đồng.
4. JWT ký bằng test key với `iss`, `aud`, `sub`, `scope`, `tenant_id`, `iat`, `nbf`, `exp` phù hợp.
5. Các trường hợp **valid**, **tampered signature**, **expired**, **issuer sai**, **audience sai**, **key ID không hợp lệ** và **scope không đủ**.
6. Kiểm converter authority production ánh xạ claim thành `SCOPE_orders.read` hoặc role tương ứng.
7. Chỉ trỏ HTTP client/decoder vào JWKS server local; không cần Internet public trong CI.

Không tự giả định việc cấu hình `issuer-uri` tự động kiểm audience cho mọi phiên bản/provider. Nếu audience là ràng buộc của API, hãy cấu hình `OAuth2TokenValidator<Jwt>` hoặc cơ chế tương đương và test thực.

## 12. Kiểm 404 khi sai tenant, khác với 403 thiếu scope

Một user có scope đọc vẫn không được phép đọc đơn của tenant khác hoặc user khác trong cùng tenant.

~~~java
@Test
void readScopeButOtherTenant_returns404() throws Exception {
    long id = seedOrder("tenant-b", "user-b", "SKU-SECRET");

    mvc.perform(get("/api/orders/{id}", id)
            .with(jwt()
                .jwt(token -> token
                    .subject("user-a")
                    .claim("tenant_id", "tenant-a"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.read"))))
        .andExpect(status().isNotFound());
}

@Test
void readScopeButDifferentOwner_returns404() throws Exception {
    long id = seedOrder("tenant-a", "user-b", "SKU-PRIVATE");

    mvc.perform(get("/api/orders/{id}", id)
            .with(jwt()
                .jwt(token -> token
                    .subject("user-a")
                    .claim("tenant_id", "tenant-a"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.read"))))
        .andExpect(status().isNotFound());
}

@Test
void missingOrder_returnsSame404() throws Exception {
    // Fixture ở schema test riêng, ID này được đảm bảo không tồn tại.
    long absentId = -999999L;

    mvc.perform(get("/api/orders/{id}", absentId)
            .with(jwt()
                .jwt(token -> token
                    .subject("user-a")
                    .claim("tenant_id", "tenant-a"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.read"))))
        .andExpect(status().isNotFound());
}
~~~

Đây là cách bảo vệ chống **IDOR** (*Insecure Direct Object Reference*) hoặc **BOLA** (*Broken Object Level Authorization*). Không đủ nếu chỉ kiểm user không có scope; user có scope nhưng sai owner/tenant là tình huống quan trọng hơn để phát hiện lộ dữ liệu.

### 403 hay 404 ở mức tài nguyên?

Có hai lựa chọn hợp lý:

- `403` khi đã xác định người gọi được phép biết tài nguyên tồn tại nhưng không có quyền với tài nguyên đó.
- `404` khi ứng dụng cố ý che sự tồn tại tài nguyên ngoài phạm vi.

Không trả `404` chỉ để che lỗi logic hoặc biến mọi `AccessDeniedException` thành not-found. Policy phải được công bố và test nhất quán. Truy vấn scoped thường giúp trả cùng 404 cho ID không tồn tại và ID ngoài phạm vi, nhưng còn cần tránh lộ dữ liệu qua response message, timing và các endpoint khác.

## 13. Kiểm quyền ghi và xác minh database không đổi khi bị từ chối

Kiểm HTTP status là cần nhưng **chưa đủ**: nếu request trả `403` sau khi đã insert/update hoặc phát event, đó là lỗi nghiêm trọng.

~~~java
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;
import org.springframework.http.MediaType;
import java.util.UUID;

@Test
void readerCannotCreateOrder_andDbRemainsUnchanged()
        throws Exception {
    String sku = "DENIED-" + UUID.randomUUID();

    mvc.perform(post("/api/orders")
            .with(jwt()
                .jwt(token -> token
                    .subject("user-a")
                    .claim("tenant_id", "tenant-a"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.read")))
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"sku":"%s","quantity":2}
                """.formatted(sku)))
        .andExpect(status().isForbidden());

    assertThat(repository.existsByTenantIdAndSku(
            "tenant-a", sku)).isFalse();
}

@Test
void writerCanCreateOrderWithTrustedIdentity()
        throws Exception {
    String sku = "ALLOWED-" + UUID.randomUUID();

    var result = mvc.perform(post("/api/orders")
            .with(jwt()
                .jwt(token -> token
                    .subject("user-a")
                    .claim("tenant_id", "tenant-a"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.write")))
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"sku":"%s","quantity":2}
                """.formatted(sku)))
        .andExpect(status().isCreated())
        .andExpect(jsonPath("$.sku").value(sku))
        .andReturn();

    // Kiểm dữ liệu đã được lưu với owner/tenant lấy từ token.
    String location = result.getResponse().getHeader("Location");
    assertThat(location).startsWith("/api/orders/");

    long id = Long.parseLong(
            location.substring(location.lastIndexOf('/') + 1));
    createdIds.add(id);

    OrderEntity persisted =
            repository.findById(id).orElseThrow();
    assertThat(persisted.getTenantId())
            .isEqualTo("tenant-a");
    assertThat(persisted.getOwnerSub())
            .isEqualTo("user-a");
    assertThat(persisted.getQuantity()).isEqualTo(2);
}
~~~

Trong ví dụ, POST dùng token với quyền ghi; service tự lấy owner/tenant từ claims của principal đã xác thực. Nếu client gửi thêm `tenantId`/`ownerSub` trong body, server phải **không được dùng các giá trị đó để cấp quyền**, hoặc từ chối unknown fields theo input contract. Viết một test giả mạo owner/tenant riêng để chứng minh.

Đối với negative test, việc assert DB không đổi chỉ an toàn khi quan sát đúng database/transaction. Nếu controller có side effect ngoài DB (Kafka, email, HTTP reserve), phải assert không có event hoặc external operation thành công ngoài dự kiến.

### Với token thiếu tenant_id

Một JWT có scope hợp lệ nhưng không có `tenant_id` không được mặc định đọc mọi tenant. Trong code service mẫu, `requireIdentity` từ chối bằng `AccessDeniedException`. Test nên assert `403` (hoặc policy khác được công bố), đồng thời kiểm không có query/service call vượt quyền và không ghi DB.

## 14. Không dùng HTTP status một cách máy móc

### 401: không phải lúc nào cũng có JSON body

Với Bearer resource server, `401` thường đi cùng `WWW-Authenticate: Bearer`. Với Basic auth có thể là `Basic` challenge; với form-login có thể redirect `302`. Security entry point được tùy biến có thể gửi ProblemDetail JSON. Test nên assert những gì **API thực sự công bố**.

### 403: có thể do CSRF, không phải authority

Nếu ứng dụng dùng session cookie và CSRF protection, một POST thiếu CSRF token có thể nhận `403` ngay cả khi user có role/authority cần thiết. Kết quả đó không chứng minh phân quyền thao tác đúng.

Ví dụ với MockMvc cho **session-based form login**:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;

mvc.perform(post("/api/orders")
        .with(user("writer").roles("WRITER"))
        .contentType(MediaType.APPLICATION_JSON)
        .content(validJson))
    .andExpect(status().isForbidden()); // có thể do CSRF

mvc.perform(post("/api/orders")
        .with(user("writer").roles("WRITER"))
        .with(csrf())
        .contentType(MediaType.APPLICATION_JSON)
        .content(validJson));
        // Kỳ vọng cuối tùy rule ROLE_WRITER và controller.
~~~

Đoạn trên minh họa cơ chế, không chạy cùng security config stateless Bearer ở mục 4. Để test quyền POST trong ứng dụng session-based, cần dùng principal có đúng authority/role, cung cấp CSRF hợp lệ nếu chính sách yêu cầu, rồi **mới** đánh giá authorization.

### 200: body phải thuộc đúng danh tính

API trả `200` với dữ liệu của user khác là lỗi quyền truy cập dù status “thành công”. Assert field, tenant/owner scope và absence của dữ liệu bị cấm; chỉ assert status không phát hiện được lỗi.

### 404: có thể là quyết định bảo mật

Với BOLA/IDOR, 404 có thể che việc order của tenant khác có tồn tại. Nhưng với một API quản trị công khai mức quyền tài nguyên, 403 có thể phù hợp hơn. Đừng gộp hai trường hợp khi chưa có policy.

## 15. Authentication và authorization cần được kiểm ở nhiều lối vào

Trong một hệ thống tích hợp, cùng service có thể được gọi từ:

- REST controller (GET/POST/PUT/PATCH/DELETE).
- GraphQL resolver.
- Messaging consumer (Kafka/RabbitMQ).
- Scheduled job hoặc background executor.
- Internal RPC endpoint.
- Một method/service khác trong cùng process.

Security filter HTTP **không bảo vệ** lời gọi không đi qua HTTP. Tùy kiến trúc, có thể dùng `@PreAuthorize`, policy service, tenant-aware repository và trusted service principal. Với consumer/scheduler không có người dùng đăng nhập, phải xác định **service identity** và phạm vi quyền của nó; không dùng default principal toàn quyền im lặng.

### Bypass thường gặp

| Đường gọi | Rủi ro | Test nên có |
| --- | --- | --- |
| Controller trực tiếp gọi service không scope | URL check pass nhưng lộ order khác tenant | Authenticated cross-tenant GET |
| Service method không qua Spring proxy | `@PreAuthorize` không được chạy | Test entry point gọi qua bean thực |
| GraphQL field resolver truy cập repository riêng | Bỏ qua guard ở REST service | GraphQL BOLA test |
| Message consumer xử lý tenant lấy từ payload | Payload giả mạo tenant/owner | Consumer authorization/policy test |
| `@Async` chạy ở thread khác | SecurityContext không truyền hoặc truyền sai | Async principal/tenant propagation test |
| Background job dùng service credential quá rộng | Quét/ghi dữ liệu sai tenant | Fixture nhiều tenant, least privilege |
| Cache dùng key chỉ bằng `orderId` | Rò kết quả giữa user/tenant | Hai request của hai principal, cache isolation |

Nếu sử dụng `@Async`, truyền security context phải tuân theo cơ chế Spring phù hợp hoặc truyền **identity đã được kiểm chứng** dưới dạng dữ liệu có chính sách rõ. Không tự chia sẻ một mutable `SecurityContext` xuyên thread.

## 16. Kiểm tra phân quyền ở database: entity, row và truy vấn batch

Với database multi-tenant, giới hạn trong câu query là một tuyến phòng thủ quan trọng:

~~~java
Optional<OrderEntity> findByIdAndTenantIdAndOwnerSub(
        Long id, String tenantId, String ownerSub);
~~~

So với:

~~~java
OrderEntity order = repository.findById(id).orElseThrow();
return toResponse(order); // dễ quên kiểm tenant/owner
~~~

Khi có list endpoint, tuyệt đối không chỉ kiểm một GET theo ID rồi dùng `findAll()` cho danh sách. Mỗi path truy vấn phải có scope tương ứng, ví dụ `findByTenantIdAndOwnerSubOrderByIdAsc` và pagination. Trong những hệ thống có PostgreSQL Row-Level Security (RLS), database có thể thêm lớp bảo vệ, nhưng test cần chạy bằng đúng DB role và session tenant context; kết nối pool/session state không được rò giữa các request.

### Fixture kiểm soát chéo tenant

Hãy tạo bốn đơn:

| Đơn | Tenant | Owner | Mục đích |
| --- | --- | --- | --- |
| A1 | `tenant-a` | `user-a` | Positive: được đọc |
| A2 | `tenant-a` | `user-b` | Cùng tenant nhưng khác owner |
| B1 | `tenant-b` | `user-a` | Cùng subject string nhưng khác tenant |
| B2 | `tenant-b` | `user-b` | Khác cả tenant và owner |

Với token `sub=user-a`, `tenant_id=tenant-a`, scope `orders.read`:

- A1 trả 200.
- A2, B1, B2 trả 404 theo policy.
- Danh sách chỉ chứa A1.
- Không được lấy user/tenant từ query parameter để mở rộng scope.
- Với user thiếu read authority, tất cả GET trả 403 **trước khi** service công khai dữ liệu.

Fixture như vậy bắt nhiều lỗi mà dữ liệu chỉ có một user/tenant không phát hiện được.

## 17. HTTP thực, MockMvc và ranh giới kiểm thử token

| Mức kiểm thử | Công cụ | Chứng minh điều gì? |
| --- | --- | --- |
| Unit policy | JUnit + pure Java/Mockito | Hàm kiểm tra quyền/owner đúng với dữ liệu giả |
| MVC security | `@WebMvcTest` + spring-security-test | Filter/controller/mapping với dependency mock; cần import security config |
| Full Spring context | `@SpringBootTest + @AutoConfigureMockMvc` | Filter, controller, service, repository và DB thật khi cấu hình |
| HTTP socket thật | `@SpringBootTest(RANDOM_PORT)` + HTTP client | HTTP server, headers, TLS/proxy nếu test setup có, cookie/redirect, request transaction |
| JWT validation thực | Decoder + local test JWKS / signed JWT | Signature, issuer/audience/expiry/converter theo cấu hình thật |
| End-to-end nghiệp vụ | PostgreSQL/broker Testcontainers + auth | DB commit, event, tenant isolation và side effect |

**MockMvc mặc định không mở cổng HTTP thật**. Nó đưa request qua servlet infrastructure và filter chain, nên rất hiệu quả cho security integration nhưng chưa chứng minh hành vi network socket/proxy. Nếu mục tiêu là xác minh `WWW-Authenticate`, CORS preflight, cookies hoặc reverse proxy header ngoài thực tế, bổ sung một nhóm `RANDOM_PORT` hoặc environment test phù hợp.

### Không dựa vào @WithMockUser cho token validation

`@WithMockUser`/`with(user(...))` đưa authentication giả vào security context. Chúng rất hữu ích cho authorization của ứng dụng nhưng **bỏ qua đăng nhập hoặc JWT cryptography**. Tương tự, `with(jwt())` không chạy decoder chữ ký thật. Cần giữ ít nhất một nhóm test đưa raw signed token qua Authorization header khi sản phẩm yêu cầu bảo đảm JWT handling.

## 18. Lỗi an ninh liên quan các HTTP method và metadata

### CORS không thay thế authorization

CORS quyết định browser script từ origin nào được phép thực hiện/đọc cross-origin response. Nó không thay thế xác thực/phân quyền API, và client ngoài trình duyệt có thể gửi request trực tiếp. Test CORS là cần thiết nếu API phục vụ browser, nhưng pass CORS không chứng minh owner/tenant được bảo vệ.

### OPTIONS và preflight

Preflight `OPTIONS` có thể được trình duyệt gửi trước request cross-origin. Khi có CORS config, kiểm OPTIONS/headers theo hợp đồng; tránh bắt preflight gửi Bearer token như request chính khi browser không làm như vậy.

### HEAD, DELETE, PATCH và method mismatch

Spring MVC có thể xử lý HEAD liên quan GET mapping tùy framework. URL authorization matchers cần phản ánh những method thực sự được expose. Đừng chỉ cho phép GET rồi bỏ sót PATCH/DELETE có security rule quá rộng ở dưới, hoặc vô tình permit một đường administrative endpoint.

### Header forwarding và giả mạo identity

`X-User-Id`/`X-Tenant-Id`/`X-Forwarded-*` do client gửi không được mặc nhiên tin. Nếu gateway xác thực rồi inject header, backend cần bảo vệ ranh giới tin cậy (mTLS/private network, strip client-supplied headers, signed context hoặc cơ chế tương đương). Test từ một client bên ngoài có header tự tạo phải không vượt được authorization.

### Error body và information disclosure

401/403/404 không được lộ stack trace, access token, tên permission nội bộ nhạy cảm hoặc nguyên văn SQL exception. Nếu API dùng ProblemDetail, kiểm `status`, `code` và message đã chuẩn hóa. Đừng log toàn bộ Bearer token trong test logs.

## 19. Transaction, message và side effect khi request bị từ chối

Giả sử POST đơn hàng thực hiện:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant F as Security Filter
    participant S as OrderService
    participant D as PostgreSQL
    participant O as Outbox/Broker
    C->>F: POST /api/orders
    alt Chưa xác thực hoặc thiếu quyền
        F-->>C: 401 hoặc 403
        Note over S,D,O: Không thực thi nghiệp vụ ghi
    else Có quyền ghi
        F->>S: create(command, trusted identity)
        S->>D: INSERT order
        S->>O: Ghi outbox trong DB transaction (nếu dùng)
        D-->>S: COMMIT
        S-->>C: 201 Created
    end
~~~

Đối với test lỗi:

- Assert HTTP status `401`/`403`.
- Assert không có row mới trong DB, không đổi trạng thái row cũ.
- Assert không có outbox event `OrderCreated` thành công.
- Assert không có outbound request không cần thiết tới inventory/payment khi filter đã từ chối.
- Nếu request có tác động đến cache hoặc rate counter, xác minh policy mong đợi.

**Tránh nhầm rollback của test với hành vi nghiệp vụ:** Nếu `@SpringBootTest + MockMvc` method test có `@Transactional`, một số service đồng bộ có thể tham gia transaction test và rollback cuối test, làm test trông như “không ghi dữ liệu” dù authorization đã bị bỏ qua. Đối với phép kiểm request bị từ chối **không được thực thi ghi ngay từ đầu**, hãy quan sát số lần gọi/dependency và DB state trên transaction phù hợp, đồng thời có positive control chứng minh endpoint thật sự ghi khi được phép.

Với `RANDOM_PORT`, request server chạy trong transaction/thread khác; rollback của test **không tự rollback** row do HTTP request đã commit. Cần cleanup riêng.

## 20. Bộ test phải phân biệt các lỗi khác nhau gây cùng status

Có nhiều nguyên nhân tạo `403` hoặc `401`:

| Status | Nguyên nhân có thể | Cách tách bằng test |
| --- | --- | --- |
| `401` | Không có token | Request không gửi Authorization |
| `401` | Chữ ký/expiry/issuer sai | Raw token qua JwtDecoder thật |
| `403` | Thiếu authority | Principal hợp lệ, scope không đủ |
| `403` | CSRF missing | Session-auth POST thiếu token, thêm `csrf()` để kiểm quyền riêng |
| `403` | Deny ở method/resource | User có URL authority nhưng service policy từ chối |
| `404` | ID không có | Fixture absent ID |
| `404` | ID có nhưng ngoài phạm vi | Fixture cross-tenant/owner, policy che tồn tại |
| `200` | Allowed read | Đúng bản ghi và nội dung |
| `200` nhưng dữ liệu sai | BOLA/tenant leakage | So sánh row owner/tenant và field response |

Nếu thiếu quyền nhưng API trả `401`, có thể entry point/access denied handler hoặc authentication state bị xử lý sai. Nếu token invalid vẫn nhận `403`, có thể context đã bị set authentication giả hoặc token validation bị bỏ qua. Nếu `403` chỉ xuất hiện khi thiếu CSRF, chưa thể kết luận role authorization hoạt động.

## 21. Fixture, Testcontainers và CI isolation

Các nguyên tắc để bộ test ổn định:

1. **Tạo ID/sku riêng cho từng test:** Dùng UUID hoặc namespace để tránh clash, không giả định sequence luôn bắt đầu tại 1.
2. **DB thật:** PostgreSQL Testcontainers chạy migration; không mock `OrderRepository` trong nhóm kiểm BOLA/tenant persistence.
3. **Không xóa dữ liệu test khác:** Cleanup đúng ID đã tạo, theo FK và outbox liên quan.
4. **Bảo toàn filter:** Không set `addFilters=false`, không dùng standalone MockMvc để tuyên bố kiểm security end-to-end.
5. **Tách auth matrix khỏi JWT crypto:** `jwt()` cho permission, raw signed JWT + JWKS server local cho validation thực.
6. **Kiểm role/authority production mapping:** Một test tự cấp `SCOPE_orders.read` không chứng minh scope claim được map đúng.
7. **Không share security context/caches giữa test:** `SecurityContextHolder` phải được framework reset; DataLoader/cache tenant phải scoped đúng.
8. **Tạo negative và positive control:** Nếu tất cả test chỉ trả lỗi, bộ test có thể pass khi API vô tình luôn từ chối tất cả.
9. **Không dựa vào thứ tự chạy:** Mỗi test có fixture và cleanup riêng; tránh dùng test A tạo user cho test B.
10. **Không sử dụng secret production:** Keys/token test do suite tạo, JWKS/IdP test local hoặc sandbox được phê duyệt.
11. **Kiểm asynchronous effects với deadline:** Khi event/outbox/broker có mặt, dùng polling có timeout thay vì `Thread.sleep` tùy ý.
12. **Cẩn thận với transactional tests:** Đảm bảo các assertion trên DB nhìn thấy thay đổi đã commit hoặc chứng minh request chưa ghi; không dựa vào rollback của test để che authorization bug.

Với security test quan trọng, thêm một nhóm chạy qua HTTP socket thật với token ký test và application DB/broker test cô lập, nhưng giữ phần lớn permission matrix ở MockMvc để thời gian CI phù hợp.

## 22. Bài thực hành

**Bối cảnh:** Một Spring Boot Orders API dùng OAuth2 Resource Server JWT; user có `sub`, `tenant_id` và scope; bảng `orders` lưu `tenant_id` và `owner_sub`. Mỗi người chỉ được đọc đơn của mình trong cùng tenant; quyền ghi cần scope riêng.

Triển khai:

1. Tạo bảng `orders`, entity/repository có các field tenant/owner theo mục 6 và migration PostgreSQL.
2. Cấu hình `SecurityFilterChain`: GET cần `SCOPE_orders.read`, POST cần `SCOPE_orders.write`, những path khác deny; bật method security.
3. Viết service kiểm authority và truy vấn `findByIdAndTenantIdAndOwnerSub`, controller lấy identity từ JWT đã xác thực.
4. Tạo `@SpringBootTest + @AutoConfigureMockMvc`, PostgreSQL Testcontainers và `spring-security-test`, không tắt filter.
5. Với **cùng một ID**, viết test không có JWT → `401`, JWT sai scope → `403`, JWT đúng scope/owner/tenant → `200`.
6. Thêm user cùng tenant khác owner và user khác tenant, bảo đảm GET → `404` theo policy.
7. Viết test POST: user có read nhưng không có write → `403` và DB không đổi; user có write → `201` và DB ghi đúng `sub`/`tenant_id` từ token.
8. Thử gửi `tenantId`/`ownerSub` giả trong body/header; đảm bảo không thể ghi/đọc thay user khác.
9. Bổ sung nhóm raw JWT signed/invalid/expired/issuer/audience tests dùng JWKS local và converter thật.
10. Nếu ứng dụng dùng cookie/session, viết test thiếu/đủ CSRF riêng; không dùng policy stateless Bearer để kết luận về form-login.
11. Nếu có outbox/Kafka hoặc HTTP reserve, assert request 401/403 không tạo side effect và request hợp lệ phát event sau commit.
12. Chạy độc lập và song song với fixture riêng, không hardcode ID/secret và không dùng dữ liệu từ test trước.

**Tiêu chí hoàn thành:** Bộ test chứng minh được ba trạng thái **chưa xác thực → 401**, **đã xác thực nhưng thiếu quyền → 403**, **đủ quyền và đúng resource → 200/201**, cùng **404 theo chính sách che tồn tại**. Ngoài HTTP status, test xác minh nội dung dữ liệu và **không có side effect trái phép** ở DB/messaging/HTTP dependency.

## 23. Checklist trước khi review

| Câu hỏi | Bằng chứng mong đợi |
| --- | --- |
| Đã phân biệt authentication và authorization? | 401 không token, 403 valid token thiếu quyền |
| JWT decoder production có được kiểm thật? | Raw signed/invalid/expired JWT với test JWKS |
| Role và scope authority có được mapping đúng? | Assert converter/endpoint với claims thực |
| Filter chain có hoạt động trong MockMvc? | Không `addFilters=false`, negative/positive controls |
| URL method có yêu cầu scope phù hợp? | GET read, POST write; unknown method/path denied |
| Service có bảo vệ lời gọi ngoài HTTP? | `@PreAuthorize` và policy entry point tests |
| Resource-level scope có được kiểm? | Cross-tenant và same-tenant-other-owner tests |
| Có tránh IDOR/BOLA? | Query scoped trong DB và response không rò row |
| 401/403/404 body/headers có đúng contract? | Entry point/access denied handler assertions |
| Có phân biệt 403 CSRF với thiếu authority? | Session-auth POST test có/không `csrf()` |
| Request lỗi có làm thay đổi DB? | Repository/JDBC assertion + fixture riêng |
| Có phát event hoặc HTTP side effect khi bị từ chối? | Broker/outbox/WireMock verify không có success action |
| Allowed request trả đúng data? | 200/201 + ID/owner/tenant/status đúng |
| Có kiểm security ở GraphQL/consumer/async nếu dùng? | Entry point và security context tests |
| CI có cô lập token/key/DB/fixture? | Test JWT keys, Testcontainers, cleanup, no shared secrets |
| Có phân biệt rollback của test với commit service? | Dữ liệu được kiểm sau request đúng transaction |

**Ghi nhớ:** **401** chứng minh request chưa có danh tính hợp lệ; **403** chứng minh principal không có quyền thao tác; **200/201** chỉ là thành công khi dữ liệu và side effect đều đúng **người và đúng tenant**. Một API an toàn cần kiểm cả filter, method, tài nguyên và database thực — không chỉ ba con số HTTP status.
