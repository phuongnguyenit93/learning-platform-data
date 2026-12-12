# Phân quyền theo tài nguyên, tenant và dữ liệu người dùng

## 1. Vì sao đăng nhập thành công không đủ để bảo vệ API?

Giả sử ứng dụng SaaS dùng Spring Boot, PostgreSQL và JWT. Người dùng An thuộc tenant A và được quyền xem đơn hàng của chính mình. Người dùng Bình thuộc tenant B cũng đăng nhập hợp lệ. Nếu Bình thay ID trong đường dẫn:

~~~http
GET /api/tenants/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa/orders/11111111-1111-4111-8111-111111111111
Authorization: Bearer <token-của-Bình>
~~~

và ứng dụng trả thông tin đơn của An, lỗi không nằm ở xác thực JWT: Bình **đã được xác thực**, nhưng không được phép truy cập **tài nguyên cụ thể đó**.

Đây là một dạng **Broken Object Level Authorization (BOLA)**, thường được nhắc tới cùng thuật ngữ **IDOR — Insecure Direct Object Reference**. Một endpoint kiểm tra `isAuthenticated()` hoặc `hasRole("USER")` vẫn có thể rò dữ liệu nếu nó không kiểm tra order thuộc tenant nào, owner nào, và quyền hiện tại của caller đối với đúng order đó.

Trong chương **Xác thực và phân quyền**, bài tập trung vào **“Phân quyền theo tài nguyên, tenant và dữ liệu người dùng”**. Đây là một phần của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`: học thiết kế integration test để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt authentication, coarse-grained authorization, object-level authorization và field-level permissions.
2. Định nghĩa tenant, membership, resource ownership, role, scope và trạng thái vòng đời quyền.
3. Thiết kế quyền **default deny**, fail closed và điều kiện cần/đủ cho từng operation.
4. Xây integration test trên PostgreSQL thật để ngăn truy cập chéo tenant, chéo owner, hàng loạt ID, filter/search/count/export và thay đổi sở hữu.
5. Hiểu ranh giới Spring Security filter chain, `@PreAuthorize`, service domain policy và repository query.
6. Phân biệt test sử dụng `jwt()`/`@WithMockUser` với test xác minh chữ ký và claims của JWT thật.
7. Kiểm tra unauthorized write không gây database/cache/event side effect.
8. Tạo fixture nhiều tenant, nhiều role với ID riêng; tránh test pass giả do một user luôn có toàn quyền.
9. Bổ sung kiểm thử RLS, background jobs, cache keys, concurrency và CI theo rủi ro.
10. Thiết kế bằng chứng rõ ràng để không tuyên bố “đã test bảo mật” chỉ từ HTTP 401/403 đơn giản.

## 2. Bốn tầng cần kiểm tra riêng

| Tầng | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Authentication** | Caller là ai? Token hợp lệ, issuer/audience/expiry đúng? | JWT có `sub=user-B` |
| **Operation-level authorization** | Principal có được gọi loại operation này? | Scope `orders:read` cho phép gọi GET |
| **Tenant/resource-level authorization** | Order đó có thuộc tenant, ownership và quan hệ được phép? | User B không thể GET order tenant A |
| **Data/field-level authorization** | Caller được xem/sửa chính xác field hoặc bản ghi nào? | MEMBER chỉ thấy email đơn của mình, ADMIN có thể thấy nhiều hơn theo policy |

Một token hợp lệ chỉ trả lời được tầng đầu (và một phần role/scope nếu được tin cậy). Nó **không** chứng minh request body, resource ID hoặc tenant path đã được cấp phép.

### 2.1. Một dòng code nguy hiểm

~~~java
@GetMapping("/orders/{id}")
public OrderEntity get(@PathVariable UUID id) {
    return repository.findById(id).orElseThrow();
}
~~~

Ngay cả khi controller yêu cầu authenticated principal, query `findById(id)` không thể hiện tenant hay owner. Nếu serialization trả trực tiếp entity, còn có nguy cơ rò các fields nội bộ, associations lazy và thông tin người dùng không thuộc API contract.

### 2.2. Một lớp kiểm tra role cũng chưa đủ

~~~java
@PreAuthorize("hasRole('USER')")
public OrderView getOrder(UUID orderId) { ... }
~~~

`ROLE_USER` chỉ chứng minh người gọi có **vai trò chung**, không chứng minh họ được xem **orderId cụ thể**. Kể cả `ROLE_ADMIN` cũng không nhất thiết cho phép truy cập tất cả tenants: **tenant admin** là quyền trong một tenant, không phải superuser toàn hệ thống.

### 2.3. Security test phải bảo vệ truy vấn lẫn side effect

Một test chỉ assert:

~~~java
mvc.perform(get("/api/orders/{id}", foreignOrderId)
    .with(jwt()))
    .andExpect(status().isForbidden());
~~~

có thể chưa đủ. Vì sao?

- Endpoint thật có thể trả `404` để tránh tiết lộ tài nguyên tồn tại.
- `jwt()` có thể thiếu scope nên security filter trả `403` **trước khi đi tới service**; do đó test chưa kiểm tra cross-tenant policy.
- Nếu test không seed foreign order thật, cùng `404` có thể chỉ là not found.
- Một API write có thể return error nhưng SQL hoặc event đã xảy ra trước khi authorize.
- Một response JSON hoặc headers có thể rò fields/IDs dù status lỗi.

**Cách đúng:** cho caller đủ quyền ở lớp ngoài để chạm tới tầng object policy, tạo tài nguyên thật thuộc tenant/owner khác, rồi kiểm tra cả response và trạng thái database.

## 3. Mô hình quyền xuyên suốt: SaaS đặt hàng đa tenant

Giả sử ứng dụng có:

- **User:** danh tính ổn định (UUID), ánh xạ từ token đã xác minh.
- **Tenant:** không gian dữ liệu và tổ chức sở hữu một tập orders.
- **Membership:** quan hệ user–tenant, có `role` và `active`; cùng user có thể thuộc nhiều tenants với role khác nhau.
- **Order:** có `id`, `tenant_id`, `owner_user_id`, `status`, `buyer_email`, `customer_note` và `version`.
- **Actor:** principal hiện hành; có thể là user hoặc service account với chính sách riêng.
- **Operation:** read one, list, create, patch, delete, export, grant access.

~~~mermaid
flowchart TD
    U[User / principal] --> M[Tenant membership]
    M --> T[Tenant]
    T --> O[Order]
    O --> OW[Owner user ID]
    O --> D[User data: email/note]
    O --> V[Status + version]
    P[Policy] --> M
    P --> O
    P --> D
    P --> OP[Requested operation]
~~~

### 3.1. Bộ policy minh họa

| Operation | Tenant MEMBER | Tenant ADMIN | Ngoài tenant |
| --- | --- | --- | --- |
| GET một order | Chỉ order mình sở hữu | Mọi order trong tenant | Không |
| GET danh sách | Chỉ orders mình sở hữu | Mọi orders của tenant | Không |
| CREATE order | Có, owner là caller | Có, owner theo quy tắc nghiệp vụ | Không |
| PATCH order DRAFT | Chỉ order mình sở hữu | Mọi order trong tenant | Không |
| DELETE order | Không | Có theo policy trạng thái | Không |
| Export orders | Chỉ dữ liệu mình được xem, nếu feature cho phép | Theo scope và tenant | Không |
| Grant tenant membership | Không | Chỉ role được phép cấp | Không |

Đây là **policy của ví dụ học tập**, không phải một quy định chung. Hệ thống thực có thể cho auditor xem một số trường, chỉ admin được xuất dữ liệu, hoặc có approval workflow. Điều không thể thay đổi tùy tiện là: **policy phải được biểu đạt cụ thể để test có oracle đúng**.

### 3.2. Role không phải authority toàn cục

Một người có thể là:

~~~text
User = U-123
  Membership tenant A: TENANT_ADMIN, active
  Membership tenant B: MEMBER, active
  Membership tenant C: revoked
~~~

Nếu đưa `ROLE_TENANT_ADMIN` vào JWT rồi kiểm tra role đó trên mọi tenant ID, user có thể vô tình thành admin ở B/C. Role phải được gắn với đúng tenant; với quyền có thể bị thu hồi, kiểm tra **membership hiện hành** từ nguồn đáng tin hoặc có cơ chế thu hồi/caching được kiểm soát.

### 3.3. Owner ID là dữ liệu quan hệ, không phải bằng chứng cho phép

`order.owner_user_id == jwt.subject` có thể là một điều kiện cần khi member xem order. Nhưng nó vẫn thiếu tenant membership active, account state và operation scope. Owner đã bị thu hồi khỏi tenant không được mặc nhiên tiếp tục xem mọi thông tin.

## 4. Authentication khác authorization; token claims được tin đến đâu?

Một JWT hợp lệ thường có `sub`, `iss`, `aud`, `exp`, `scope`/`scp` hoặc tenant-related claims. **Không bao giờ coi payload do client tự gửi là danh tính**. Nếu service nhận HTTP header `X-User-ID` và tin thẳng vào nó, attacker có thể tự chọn owner của người khác.

Với OAuth2 Resource Server, cần xác minh chữ ký, issuer, audience, expiration/not-before và các quy tắc token type/clock skew phù hợp. Những việc này thuộc **authentication boundary**; resource authorization sau đó phải hỏi dữ liệu thật.

### 4.1. Scope và role khác membership

- **Scope `orders:read`:** token được phép gọi loại API đọc order.
- **Role TENANT_ADMIN ở tenant A:** principal có quyền trong chính tenant A.
- **Ownership:** order có owner là principal.
- **Resource state:** order ở trạng thái `DRAFT` mới được sửa theo policy.
- **Data sensitivity:** field email/phone không được xuất ra nếu caller chỉ có quyền đọc summary.

Một caller có scope `orders:read` nhưng không thuộc tenant A vẫn phải bị từ chối.

### 4.2. Test giả lập JWT không test chữ ký JWT

Spring Security Test cung cấp:

~~~java
mvc.perform(get("/api/tenants/{tid}/orders/{oid}", tid, oid)
        .with(jwt()
            .jwt(token -> token.subject(userId.toString()))
            .authorities(
                new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
~~~

`jwt()` thiết lập một authenticated JWT principal cho request. Nó phù hợp để test **authorization behavior** với claims/authorities đã được coi là trusted, nhưng **không** phát hành một JWT ký thật và không chứng minh `JwtDecoder` sẽ chấp nhận/loại token sai.

Muốn test chữ ký, issuer, audience, `exp`/`nbf` hoặc JWKS rotation, có một bộ **authentication integration tests** riêng dùng token ký bằng test key, test `JwtDecoder` thực và local JWKS stub nếu cần. Không gọi identity provider production khi chạy CI.

### 4.3. @WithMockUser có đúng phạm vi không?

`@WithMockUser` dùng tốt cho các authorization tests của MVC/method security mà policy dựa trên username/authorities đơn giản. Nhưng nếu code thực lấy `JwtAuthenticationToken` và `sub`, một mock user không phải JWT có thể không đại diện cho principal production.

Cần chọn fixture principal tương ứng với cách code nhận dạng actor, không dùng mọi test với superadmin mặc định.

## 5. Bản đồ ranh giới bảo vệ: không chỉ controller

~~~mermaid
sequenceDiagram
    participant C as Client
    participant SEC as Spring Security
    participant API as Controller
    participant S as Service policy
    participant DB as PostgreSQL
    participant OUT as Outbox / Kafka

    C->>SEC: GET /tenants/T/orders/O + Bearer token
    SEC->>SEC: Verify caller + operation authority
    SEC->>API: Principal trusted
    API->>S: Read order in T
    S->>DB: Check active membership in T
    DB-->>S: Role
    S->>DB: Find O scoped by tenant T
    DB-->>S: Order row or empty
    S->>S: Check owner/admin + field policy
    alt Allowed
       S-->>API: Safe DTO
       API-->>C: 200
    else Denied or hidden
       S-->>API: Not-found/denied
       API-->>C: 404/403
    end
~~~

Các lớp có trách nhiệm khác nhau:

1. **Filter chain:** authentication và permission coarse-grained theo endpoint/method.
2. **Service/method policy:** tenant, owner, state, operation, dữ liệu người dùng.
3. **Repository:** query được scope theo tenant, không tải toàn bảng rồi hy vọng controller lọc đúng.
4. **Database/RLS nếu dùng:** thêm hàng rào row-level, không thay thế application semantics.
5. **DTO/serializer:** chỉ trả fields được phép; đừng serialize JPA entity graph.
6. **Background worker:** không đi qua controller/security filter nhưng vẫn phải bảo vệ tenant/resource boundary.

Với dữ liệu đa tenant, defense in depth giảm nguy cơ một developer quên check ở đường controller mới.

## 6. Schema PostgreSQL minh họa và integrity invariants

Một schema tối giản phục vụ integration tests:

~~~sql
CREATE TABLE tenants (
    id UUID PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL
);

CREATE TABLE users (
    id UUID PRIMARY KEY,
    login_name VARCHAR(120) NOT NULL UNIQUE,
    active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE tenant_memberships (
    tenant_id UUID NOT NULL REFERENCES tenants(id),
    user_id UUID NOT NULL REFERENCES users(id),
    role VARCHAR(30) NOT NULL
        CHECK (role IN ('MEMBER', 'TENANT_ADMIN')),
    active BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE orders (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL REFERENCES tenants(id),
    owner_user_id UUID NOT NULL,
    status VARCHAR(30) NOT NULL
        CHECK (status IN ('DRAFT', 'SUBMITTED', 'PAID')),
    buyer_email VARCHAR(254) NOT NULL,
    customer_note TEXT,
    version BIGINT NOT NULL DEFAULT 0,
    FOREIGN KEY (tenant_id, owner_user_id)
        REFERENCES tenant_memberships(tenant_id, user_id)
);

CREATE INDEX idx_orders_tenant_owner
    ON orders(tenant_id, owner_user_id);

CREATE INDEX idx_orders_tenant_status
    ON orders(tenant_id, status);
~~~

Đây là **schema học tập**, không phải migration cho mọi dự án. Nếu user rời tenant mà order vẫn cần tồn tại, giữ membership row nhưng `active=false` giúp bảo toàn foreign key history. Nếu yêu cầu xóa membership, phải thiết kế ownership reassignment hoặc quan hệ lịch sử riêng.

### 6.1. Những invariant cần được bảo vệ

- Mọi order thuộc **đúng một tenant**.
- `tenant_id` trên order không được lấy thẳng từ body nếu path/actor chưa được xác minh.
- `owner_user_id` phải có membership phù hợp tại thời điểm tạo, trừ trường hợp service-level nghiệp vụ rõ ràng.
- Role được đọc trong scope tenant; role của tenant A không cho quyền ở tenant B.
- Orders của tenant A không xuất hiện trong list/count/export của B.
- Non-admin member không đọc/sửa order của member khác cùng tenant, nếu policy yêu cầu owner only.
- Write bị từ chối không được cập nhật `version`, `updated_at`, outbox hoặc gửi event.
- PII fields chỉ được trả theo **field-level contract**, không đơn thuần vì row được đọc.

### 6.2. Không dùng chỉ một foreign key để kết luận authorization

Composite FK trên `(tenant_id,owner_user_id)` giúp dữ liệu có owner thuộc tenant về mặt relational integrity. Nó **không** chứng minh membership đang active hay caller hiện tại được phép đọc/sửa. Database constraints bảo vệ cấu trúc; policy service bảo vệ hành động.

## 7. Hai mẫu truy vấn: scoped và không scoped

Phản mẫu:

~~~sql
SELECT id, tenant_id, owner_user_id, buyer_email
FROM orders
WHERE id = :orderId;
~~~

Nếu controller/service dùng row trả về mà không check tenant, có thể lộ order từ tenant khác.

Mẫu an toàn hơn ở data-access boundary:

~~~sql
SELECT id, tenant_id, owner_user_id, status,
       buyer_email, customer_note, version
FROM orders
WHERE id = :orderId
  AND tenant_id = :tenantId;
~~~

**Nhưng đây vẫn chưa phải toàn bộ quyền:** member trong tenant vẫn có thể đoán order ID của người khác cùng tenant. Cần owner/admin constraint.

### 7.1. Query cho MEMBER

~~~sql
SELECT id, status, buyer_email
FROM orders
WHERE tenant_id = :tenantId
  AND owner_user_id = :actorUserId
ORDER BY id
LIMIT :pageSize;
~~~

### 7.2. Query cho TENANT_ADMIN

~~~sql
SELECT id, status, buyer_email
FROM orders
WHERE tenant_id = :tenantId
ORDER BY id
LIMIT :pageSize;
~~~

Hai query này chỉ nên chạy sau khi đã xác minh **membership active trong tenant và operation scope**. Không tin vào query parameter `role=TENANT_ADMIN` do client gửi.

### 7.3. Lọc ở database thay vì ở Java

Phản mẫu:

~~~java
return repository.findAll().stream()
        .filter(o -> o.getTenantId().equals(tenantId))
        .filter(o -> admin || o.getOwnerUserId().equals(actorId))
        .toList();
~~~

Nó kéo dữ liệu của các tenant khác vào memory, có thể gây leak qua logging, caching, serialization, pagination và metrics. Tốt hơn là truy vấn scoped từ database; với nhiều tiêu chí, dùng specification/criteria/query được kiểm chứng và pagination database-side.

### 7.4. Tenant ID trên URL là selector, không phải authority

~~~http
GET /api/tenants/{tenantId}/orders/{orderId}
~~~

Path tenant ID là input do user chọn; service phải xác minh actor thuộc đúng tenant đó. Không xem việc user biết tenant UUID hoặc gửi header `X-Tenant-ID` là bằng chứng membership.

## 8. Spring Security: coarse-grained gate và service-level policy

Một API dùng Bearer JWT có thể có security configuration:

~~~java
@Configuration
@EnableMethodSecurity
public class SecurityConfig {

    @Bean
    SecurityFilterChain apiFilterChain(HttpSecurity http)
            throws Exception {

        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/**").authenticated()
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth -> oauth.jwt(
                    Customizer.withDefaults()));

        return http.build();
    }
}
~~~

Đây là fragment cho Spring Security 6 với JWT Resource Server được cấu hình đúng. Với REST stateless bearer-only API, CSRF policy phải được xác định theo authentication mechanism; **không** tắt CSRF máy móc nếu request còn dựa trên cookie/session. CORS, error handling và method security cũng cần cấu hình theo ứng dụng.

### 8.1. Coarse scope ở service entry point

~~~java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
@Transactional(readOnly = true)
public OrderView details(UUID tenantId, UUID orderId) {
    // Kiểm tra tenant membership và object ownership bên dưới.
}
~~~

Method security chỉ hoạt động khi annotation/proxy interception được kích hoạt, method gọi qua Spring-managed bean đúng cách. **Self-invocation** (method trong bean gọi method cùng bean qua `this`) có thể bỏ qua AOP method security trong proxy mode thông dụng.

### 8.2. Cẩn thận với authority mapping

`jwt()` trong Spring Security Test có thể tạo authorities theo setup của test; production `JwtAuthenticationConverter` có thể map claim `scope`/`scp` thành `SCOPE_*` theo cấu hình. Nếu tests gán thủ công `SCOPE_orders:read` nhưng production mapping khác, **authorization tests vẫn có thể pass**.

Tách ít nhất một test cho **authentication claim-to-authority mapping** bằng decoder/converter thực hoặc gọi converter với Jwt fixture đúng, đồng thời giữ policy tests tập trung vào tenant/resource behavior.

### 8.3. Không cấp quyền dựa trên một “global admin” ngầm

Nếu production có service operator/admin toàn cục, nó phải là loại authority riêng, có audit và policy rõ. Không để mọi token có `ROLE_ADMIN` hoặc client-supplied `isAdmin=true` tự động vượt tenant filters.

## 9. Triển khai policy nhất quán: membership, tenant, ownership

Ví dụ Java sau minh họa một service query không tin bất kỳ user ID nào từ query/body. Actor được lấy từ Spring Security context đã xác thực.

### 9.1. Abstraction CurrentActor

~~~java
@Component
public class CurrentActor {

    public UUID userId() {
        Authentication auth =
                SecurityContextHolder.getContext()
                    .getAuthentication();

        if (!(auth instanceof JwtAuthenticationToken token)
                || !auth.isAuthenticated()) {
            throw new AccessDeniedException(
                    "JWT authentication required");
        }

        String subject = token.getToken().getSubject();
        try {
            return UUID.fromString(subject);
        } catch (RuntimeException ex) {
            throw new AccessDeniedException(
                    "Invalid subject", ex);
        }
    }
}
~~~

Cần imports `UUID`, Spring Security core/context/oauth2 resourceserver. Đây là lựa chọn cho ứng dụng yêu cầu `sub` là UUID. Trong hệ khác `sub` là chuỗi opaque/IdP-specific, cần một **mapping nội bộ đã được xác minh**; không ép `UUID.fromString` bừa bãi.

### 9.2. Membership repository

~~~java
public interface MembershipRepository
        extends JpaRepository<MembershipEntity, MembershipId> {

    Optional<MembershipEntity>
        findByTenantIdAndUserIdAndActiveTrue(
                UUID tenantId, UUID userId);
}
~~~

Ví dụ giả định entity/embedded ID với property paths phù hợp; nếu `MembershipEntity` dùng embedded ID, Spring Data derived query có thể cần tên path như `findByIdTenantIdAndIdUserIdAndActiveTrue`. Cần sửa tên method theo mapping thực. SQL tương đương, không phụ thuộc vào tên property:

~~~sql
SELECT tenant_id, user_id, role, active
FROM tenant_memberships
WHERE tenant_id = :tenantId
  AND user_id = :userId
  AND active = TRUE;
~~~

### 9.3. Order repository

~~~java
public interface OrderRepository
        extends JpaRepository<OrderEntity, UUID> {

    Optional<OrderEntity> findByIdAndTenantId(
            UUID id, UUID tenantId);

    Page<OrderEntity> findByTenantIdAndOwnerUserId(
            UUID tenantId, UUID ownerId, Pageable pageable);

    Page<OrderEntity> findByTenantId(
            UUID tenantId, Pageable pageable);
}
~~~

Repository method scoped query giúp giảm nguy cơ truy cập sai tenant. Trong production có thể dùng DTO projection để chỉ lấy fields được phép và tránh lazy/N+1.

### 9.4. Service policy cho GET order

~~~java
@Service
public class OrderQueryService {

    private final OrderRepository orders;
    private final MembershipRepository memberships;
    private final CurrentActor currentActor;

    public OrderQueryService(
            OrderRepository orders,
            MembershipRepository memberships,
            CurrentActor currentActor) {
        this.orders = orders;
        this.memberships = memberships;
        this.currentActor = currentActor;
    }

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    @Transactional(readOnly = true)
    public OrderView details(UUID tenantId, UUID orderId) {
        UUID userId = currentActor.userId();

        MembershipEntity m = memberships
                .findByTenantIdAndUserIdAndActiveTrue(
                        tenantId, userId)
                .orElseThrow(() -> notFound());

        OrderEntity o = orders
                .findByIdAndTenantId(orderId, tenantId)
                .orElseThrow(() -> notFound());

        boolean admin = m.getRole() == TenantRole.TENANT_ADMIN;
        boolean owner = o.getOwnerUserId().equals(userId);

        if (!admin && !owner) {
            throw notFound();
        }

        return new OrderView(
                o.getId(), o.getStatus(),
                o.getBuyerEmail());
    }

    private ResponseStatusException notFound() {
        return new ResponseStatusException(
                HttpStatus.NOT_FOUND,
                "Order not found");
    }
}
~~~

Các types `MembershipEntity`, `TenantRole`, `OrderEntity`, DTO `OrderView` và imports là domain code giả định. Một model tối thiểu:

~~~java
public enum TenantRole {
    MEMBER, TENANT_ADMIN
}

public record OrderView(
        UUID id, String status, String buyerEmail) {
}
~~~

**Ranh giới:** caller không truyền `actorUserId` vào service như một dữ liệu tự chọn. Service lấy subject từ SecurityContext, kiểm membership ở **tenant được yêu cầu**, query order với `id + tenant_id` rồi kiểm owner/admin.

### 9.5. Vì sao 404 thay vì 403?

Ví dụ này cố ý trả `404 Not Found` cho cả ID không tồn tại, order của tenant khác và order cùng tenant mà caller không được xem. Nó giảm việc xác nhận sự tồn tại của resource. Khi principal không có operation scope, `@PreAuthorize` vẫn có thể trả `403`; khi không authenticated, filter có thể trả `401`.

Không có quy tắc chung rằng mọi unauthorized resource phải là 404. API có thể chọn 403 nếu caller đã có quyền biết resource tồn tại. **Test phải theo policy đã công bố**, không hardcode status ngẫu nhiên. Cần giữ body, message, timing và headers nhất quán đủ để không rò thông tin nhạy cảm qua response.

### 9.6. DTO chỉ trả fields hợp lệ

Trả `OrderView` thay vì entity giúp tránh tự động expose `tenantId`, `ownerUserId`, internal notes, audit details hoặc association với user khác. Nếu quyền đọc `buyerEmail` khác quyền đọc status, cần thêm field-level projection/DTO variant và test chính xác fields nào xuất hiện. DTO không tự bảo đảm authorization nếu mapping chọn quá nhiều fields.

## 10. Tạo tài nguyên: tenant và owner không đến từ payload không tin cậy

Một input DTO an toàn:

~~~java
public record CreateOrderRequest(
        String buyerEmail,
        String customerNote) {
}
~~~

Không đưa `tenantId` hoặc `ownerUserId` vào request body chỉ để entity constructor dễ dùng. Nếu tenant ID là path parameter, backend phải xác minh caller là member active; owner lấy từ authenticated principal.

~~~java
@PreAuthorize("hasAuthority('SCOPE_orders:write')")
@Transactional
public UUID create(UUID tenantId, CreateOrderRequest request) {
    UUID actorId = currentActor.userId();

    MembershipEntity m = memberships
        .findByTenantIdAndUserIdAndActiveTrue(
                tenantId, actorId)
        .orElseThrow(() -> notFound());

    UUID orderId = UUID.randomUUID();
    OrderEntity order = new OrderEntity(
            orderId, tenantId, actorId,
            "DRAFT", request.buyerEmail(),
            request.customerNote());

    orders.save(order);
    return orderId;
}
~~~

Đoạn minh họa cần tích hợp vào một command service có dependencies tương ứng; `MembershipEntity m` được dùng để xác minh membership tồn tại. Nếu chỉ admin được CREATE, phải thêm role condition; ở policy ví dụ MEMBER/ADMIN đều được CREATE.

### 10.1. Mass assignment/overposting

Nguy cơ khi controller bind JSON trực tiếp vào entity:

~~~json
{
  "buyerEmail": "example@test.invalid",
  "tenantId": "tenant-cua-nguoi-khac",
  "ownerUserId": "id-cua-admin",
  "status": "PAID",
  "role": "TENANT_ADMIN"
}
~~~

Nếu entity setters được bind vào database mà thiếu whitelist, client có thể tự chọn tenant, owner, status hoặc privilege.

**Test âm quan trọng:** gửi các fields giả mạo, rồi xác minh resource **không** bị chuyển tenant/owner, status không đổi trái policy, không tạo đặc quyền hoặc side effects. API có thể từ chối request chứa unknown fields (`400`) hoặc bỏ qua chúng theo JSON contract, nhưng không được coi chúng là authoritative.

## 11. Update/delete: authorization phải xảy ra trước side effect

Giả sử user của tenant B cố PATCH order tenant A:

~~~http
PATCH /api/tenants/{tenantA}/orders/{orderA}
Authorization: Bearer <valid-token-user-B>
Content-Type: application/json

{"status":"SUBMITTED"}
~~~

Không đủ khi controller trả `404` sau khi SQL đã chạy. Test phải xác minh:

1. Response theo policy (ví dụ 404).
2. Order tenant A vẫn nguyên status và version.
3. Không tạo audit change/outbox event tương ứng trái phép.
4. Không invalidates cache hoặc gửi notification không cần thiết.
5. Order cùng tenant nhưng owner khác cũng được chặn với MEMBER.
6. TENANT_ADMIN của A được phép đúng operation, nhưng role admin ở B không có hiệu lực ở A.

### 11.1. Phản mẫu check sau write

~~~java
orders.save(modified);
if (!canModify(actor, modified)) {
    throw new AccessDeniedException("Denied");
}
~~~

Nếu cùng transaction và exception gây rollback, SQL có thể được rollback, nhưng không nên dựa vào đó để chấp nhận thứ tự sai. Có thể đã có side effects ngoài transaction, JPA flush, outbox ở `REQUIRES_NEW` hoặc listener. **Authorize trước khi mutate/write**, và test no-side-effects trên error path.

### 11.2. Scope tenant trực tiếp trong UPDATE khi phù hợp

Với thao tác có thể diễn đạt bằng SQL update kiểm tra đồng thời:

~~~sql
UPDATE orders
SET status = :next,
    version = version + 1
WHERE id = :orderId
  AND tenant_id = :tenantId
  AND owner_user_id = :actorId
  AND status = 'DRAFT'
  AND version = :expectedVersion;
~~~

Nếu update count = 0, có thể do not found, denied, invalid transition hoặc version conflict. API phải xác định policy phản hồi mà không làm lộ resource khác tenant. Admin có thể dùng query khác đã kiểm membership/role; không lấy `isAdmin` từ client.

Ưu điểm: điều kiện owner/tenant/status/version được kiểm tra **trong cùng statement** với update, giảm khoảng race check–then–act. Tuy nhiên truy vấn này không thay kiểm membership active; nếu membership vừa bị thu hồi, cần consistency/locking phù hợp với rủi ro nghiệp vụ.

### 11.3. Xóa và cascade

DELETE order cần bảo vệ cả child tables, outbox, audit records và cross-tenant references. Test một unauthorized DELETE phải xác minh order và tất cả dữ liệu liên quan còn nguyên. Nếu dùng soft delete, kiểm tra cả API visibility, entity query filters và physical row flag; không chỉ assert repository.findById trả null.

## 12. List, search, count, export đều là authorization

BOLA không chỉ xảy ra trên endpoint `GET /orders/{id}`. Các API tập hợp dễ rò dữ liệu hơn:

- `GET /orders` với filter `tenantId` hoặc `ownerId`.
- `GET /orders/search?q=email`.
- `GET /orders/count?status=PAID`.
- `GET /orders/export.csv`.
- `POST /orders/bulk-read` với list IDs của nhiều tenants.
- `GET /tenants/{t}/customers/{u}/orders` (nested resources).
- GraphQL field resolver/connection.
- Dashboard totals và autocomplete.
- File attachment metadata/download/presigned URLs.
- Webhook events, search index hoặc analytics projection.

### 12.1. Query count và pagination phải đồng bộ scope

Nếu list data query có `WHERE tenant_id=?` nhưng count query dùng `COUNT(*)` toàn bảng, caller có thể suy ra số orders của tenants khác qua `totalElements`.

**Test:** seed tenant A 2 orders và tenant B 5 orders; user A GET list/count phải thấy đúng số theo quyền của mình, không phải tổng 7. Với MEMBER A sở hữu một trong hai orders, count theo owner phải bằng 1. Kiểm tra cả trang rỗng, sort, filters và totalPages.

### 12.2. Không cho filter owner ID mở rộng quyền

Nếu endpoint nhận `?ownerUserId={otherUser}`, phải giới hạn kết quả theo quyền caller. MEMBER không được dùng query parameter để đọc owner khác; ADMIN trong tenant có thể được phép filter owner thuộc tenant theo policy. Không xây query bằng cách bỏ điều kiện owner khi client cung cấp một field tùy chọn.

### 12.3. Bulk operations

~~~json
{
  "orderIds": [
    "11111111-1111-4111-8111-111111111111",
    "22222222-2222-4222-8222-222222222222"
  ]
}
~~~

Nếu ID thứ hai thuộc tenant khác, policy phải định nghĩa: fail toàn request, hoặc trả những entries có quyền với kết quả không tiết lộ IDs bị từ chối. Không được mặc nhiên gọi `findAllById(ids)` rồi trả toàn bộ. Bulk updates cần transaction/atomicity policy rõ để tránh cập nhật một phần trái phép.

## 13. Trường dữ liệu nhạy cảm và response contract

Quyền đọc row không đồng nghĩa quyền đọc mọi field:

| Dữ liệu | Rủi ro | Hướng bảo vệ |
| --- | --- | --- |
| Status | Có thể hiển thị cho owner | DTO theo operation |
| Buyer email | Thông tin cá nhân | Owner/role/field policy |
| Payment token, bank details | Bí mật nhạy cảm | Không đưa vào OrderView thông thường |
| Internal fraud note | Quyền nội bộ | Separate endpoint/projection/permission |
| Owner user ID | Có thể lộ sơ đồ users | Chỉ trả khi contract cần |
| Tenant internal ID | Có thể dùng dò object | Không coi UUID là secret; vẫn scope query |
| Audit actor/IP | PII và điều tra nội bộ | Restricted audit API |
| Attachments/file URLs | Truy cập dữ liệu ngoài response | Permission check ở download và TTL URL |

Không chỉ dựa vào `@JsonIgnore` trên entity: một serialization path khác có thể dùng mapper/record khác hoặc export CSV. Trả DTO/projection tối thiểu theo use case, test chính xác JSON properties, CSV columns, document links và nested objects.

### 13.1. Test field-level denial

Given member có quyền đọc status nhưng **không** có quyền internal note. When GET resource, Then JSON không chứa `internalNote`, không có raw entity nested fields, và response body không chứa giá trị sentinel đã seed. Nếu API dùng null để biểu đạt field bị ẩn, test phải theo contract; absence và null là hai lựa chọn khác nhau.

### 13.2. Không biến 404 thành oracle dò IDs

Nếu resource thuộc tenant khác, body `Order belongs to another tenant` hoặc response header chứa owner ID vẫn làm lộ thông tin dù status 404. Tránh phân biệt message cho “không có”, “tenant khác” và “owner khác” khi muốn ẩn sự tồn tại; logs nội bộ có thể ghi lý do theo correlation ID với kiểm soát truy cập phù hợp.

## 14. Ma trận integration test cần có trước khi viết code

Một suite chỉ dùng một user/tenant sẽ khó phát hiện lỗi BOLA. Hãy seed ít nhất **hai tenants, vài users và nhiều ownership combinations**.

| Caller | Membership | Order được yêu cầu | Scope | Kết quả GET mẫu |
| --- | --- | --- | --- | --- |
| Alice | MEMBER active ở A | Order của Alice tại A | `orders:read` | 200 |
| Bob | MEMBER active ở A | Order của Alice tại A | `orders:read` | 404 |
| Admin A | TENANT_ADMIN active ở A | Order của Alice tại A | `orders:read` | 200 |
| Admin B | TENANT_ADMIN active ở B | Order của Alice tại A | `orders:read` | 404 |
| Alice | MEMBER active ở A | Order thuộc tenant B | `orders:read` | 404 |
| Alice | Membership A đã revoked | Order của Alice tại A | `orders:read` | 404 |
| Alice | MEMBER active ở A | Order của Alice tại A | Scope sai | 403 |
| Anonymous | Không có principal | Order của Alice tại A | Không token | 401 |
| Alice | MEMBER active ở A | UUID không tồn tại | `orders:read` | 404 |

Các status là **policy minh họa** của mục 9; nếu sản phẩm chọn 403 đối với một trường hợp cụ thể, phải sửa oracle theo contract. Quan trọng nhất: caller ngoài tenant/khác owner không được nhìn hoặc sửa dữ liệu dù token hợp lệ.

### 14.1. Ba chiều cần luôn có mặt

Test cần thay đổi đồng thời:

- **Actor:** user ID, active state, membership, role, scope.
- **Resource:** owner, tenant, lifecycle state, deleted status, data sensitivity.
- **Operation:** GET one, list, count, create, PATCH, DELETE, export, batch.

Một ma trận đủ tốt không nhất thiết là tích Descartes mọi tổ hợp, nhưng phải bao các ranh giới quan trọng và các tình huống phủ định tương đương.

### 14.2. Phân biệt negative test thật và test pass giả

Ví dụ test “Bob không xem được order Alice” phải chắc chắn:

1. Alice và Bob là hai users khác nhau.
2. Bob có **scope read hợp lệ** nên qua được operation-level gate.
3. Bob có membership active tại **cùng tenant A** với Alice.
4. Order của Alice **thật sự tồn tại**.
5. Bài test cố tình dùng order của Alice, không phải UUID ngẫu nhiên không tồn tại.

Nếu bất kỳ điều kiện nào sai, `404` có thể không chứng minh ownership check.

## 15. Hạ tầng PostgreSQL Testcontainers và Spring TestContext

### 15.1. Vì sao dùng PostgreSQL thật?

Lỗi phân quyền có thể xuất phát từ query filter, join, composite foreign key, constraint, row-level security, transaction isolation hoặc pagination. Một mock repository `findById()` có thể được cấu hình trả `Optional.empty()` rồi test pass mà không có truy vấn tenant scope thật.

PostgreSQL Testcontainers giúp kiểm tra:

- SQL generated bởi JPA/QueryDSL/jOOQ/`JdbcTemplate`.
- Điều kiện `tenant_id` trên cả data query và count query.
- DB constraints khi client cố ghi owner/tenant sai.
- Isolation/locking khi cập nhật hoặc revoke membership đồng thời.
- RLS khi project bật đúng DB role.
- Dữ liệu đã commit qua hai requests/transactions khác nhau.

### 15.2. Dependencies chính

Fragment Maven theo Spring Boot 3.x với version management tương thích:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-jpa</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-testcontainers</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>postgresql</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
  </dependency>
</dependencies>
~~~

Nếu ứng dụng dùng Flyway, thêm `flyway-core` và module PostgreSQL đúng phiên bản; DB schema phải đến từ **migrations thật** của ứng dụng, không phải test-only DDL lén thay đổi semantics. Với Spring Boot/Testcontainers versions khác, kiểm tra artifact và annotation support phù hợp.

### 15.3. Cấp PostgreSQL container

Ví dụ Spring Boot 3.1+ hỗ trợ ServiceConnection:

~~~java
@TestConfiguration(proxyBeanMethods = false)
public class PostgresITConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

Với container bean được quản lý bởi Spring context và dependency tương thích, datasource connection details được cấp đúng vào application context. Docker runtime phải sẵn sàng trong CI. Nếu dùng `@Container` JUnit extension theo class thay vì Spring-managed container, bảo đảm container còn sống ít nhất bằng cached context dùng datasource đó.

### 15.4. JWT Decoder và policy test

Trong policy tests dùng `jwt()`, request principal được cung cấp bởi Spring Security Test; điều này không đòi IdP/JWKS thật. Tuy nhiên application context có thể yêu cầu `JwtDecoder` bean khi cấu hình Resource Server. Hãy cấp **test-only decoder** cho context policy test, hoặc cấu hình decoder bằng test key/local JWKS stub theo project.

Ví dụ test-only bean với deny-by-default cho raw bearer tokens:

~~~java
@TestConfiguration(proxyBeanMethods = false)
class AuthPolicyTestConfig {

    @Bean
    JwtDecoder jwtDecoder() {
        return token -> {
            throw new JwtException(
                "Raw bearer tokens are not used in policy tests");
        };
    }
}
~~~

Cấu hình này nhằm tránh external JWKS discovery trong policy test; `jwt()` được dùng để thiết lập principal/authorities trực tiếp cho request trong Spring Security Test. Đừng dùng decoder này khi muốn test token signature/issuer/expiry vì nó sẽ luôn từ chối raw token. Với authentication tests, thay bằng decoder và signed test tokens thực.

## 16. Fixture bốn user, hai tenant và ba orders

Bộ dữ liệu ví dụ:

~~~text
Tenant A ── Alice  [MEMBER, active]
         ├─ Bob    [MEMBER, active]
         └─ Ada    [TENANT_ADMIN, active]

Tenant B ── Mallory [TENANT_ADMIN, active]

Order OA1: tenant A, owner Alice, DRAFT, email alice-order@test.invalid
Order OA2: tenant A, owner Bob,   DRAFT, email bob-order@test.invalid
Order OB1: tenant B, owner Mallory, DRAFT, email b-order@test.invalid
~~~

Một lớp `@SpringBootTest` với Spring Security và PostgreSQL:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
@Import({PostgresITConfig.class, AuthPolicyTestConfig.class})
class OrderAuthorizationIT {

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    UUID tenantA;
    UUID tenantB;
    UUID alice;
    UUID bob;
    UUID ada;
    UUID mallory;

    UUID orderAlice;
    UUID orderBob;
    UUID orderMallory;

    @BeforeEach
    void seed() {
        tenantA = UUID.randomUUID();
        tenantB = UUID.randomUUID();
        alice = UUID.randomUUID();
        bob = UUID.randomUUID();
        ada = UUID.randomUUID();
        mallory = UUID.randomUUID();

        orderAlice = UUID.randomUUID();
        orderBob = UUID.randomUUID();
        orderMallory = UUID.randomUUID();

        insertTenant(tenantA, "A");
        insertTenant(tenantB, "B");

        insertUser(alice, "alice");
        insertUser(bob, "bob");
        insertUser(ada, "ada");
        insertUser(mallory, "mallory");

        insertMembership(tenantA, alice, "MEMBER");
        insertMembership(tenantA, bob, "MEMBER");
        insertMembership(tenantA, ada, "TENANT_ADMIN");
        insertMembership(tenantB, mallory, "TENANT_ADMIN");

        insertOrder(orderAlice, tenantA, alice,
                "alice-order@test.invalid");
        insertOrder(orderBob, tenantA, bob,
                "bob-order@test.invalid");
        insertOrder(orderMallory, tenantB, mallory,
                "b-order@test.invalid");
    }

    private void insertTenant(UUID id, String name) {
        jdbc.update("""
            INSERT INTO tenants(id, display_name)
            VALUES (?, ?)
            """, id, name);
    }

    private void insertUser(UUID id, String name) {
        jdbc.update("""
            INSERT INTO users(id, login_name, active)
            VALUES (?, ?, TRUE)
            """, id, name + "-" + id);
    }

    private void insertMembership(
            UUID tenant, UUID user, String role) {
        jdbc.update("""
            INSERT INTO tenant_memberships(
                tenant_id, user_id, role, active)
            VALUES (?, ?, ?, TRUE)
            """, tenant, user, role);
    }

    private void insertOrder(
            UUID order, UUID tenant, UUID owner,
            String email) {
        jdbc.update("""
            INSERT INTO orders(
                id, tenant_id, owner_user_id,
                status, buyer_email, customer_note, version)
            VALUES (?, ?, ?, 'DRAFT', ?, 'PRIVATE', 0)
            """, order, tenant, owner, email);
    }

    @AfterEach
    void cleanup() {
        // Xóa đúng các rows thuộc fixture của test này.
        jdbc.update("""
            DELETE FROM orders
            WHERE id IN (?, ?, ?)
            """, orderAlice, orderBob, orderMallory);

        jdbc.update("""
            DELETE FROM tenant_memberships
            WHERE tenant_id IN (?, ?)
            """, tenantA, tenantB);

        jdbc.update("""
            DELETE FROM users
            WHERE id IN (?, ?, ?, ?)
            """, alice, bob, ada, mallory);

        jdbc.update("""
            DELETE FROM tenants WHERE id IN (?, ?)
            """, tenantA, tenantB);
    }
}
~~~

Đây là khung một test class: các imports JUnit/JdbcTemplate/MockMvc/UUID/Testcontainers/Spring và ứng dụng entity/controller/service phải có sẵn; thêm các test methods ở mục tiếp theo. Nếu test tạo thêm order, audit, outbox hoặc attachment, cleanup phải mở rộng theo ownership hoặc dùng database/schema riêng. Để cleanup không che root cause khi test fail, nên có chiến lược transaction/fixtures và exception logging phù hợp.

### 16.1. Vì sao test method không nên @Transactional?

Khi `@SpringBootTest` + `MockMvc` chạy đồng bộ cùng test thread, một test-managed transaction có thể bao cả request service. Sau test, rollback khiến DB “sạch” nhưng có thể che commit boundary, cache invalidation sau commit, outbox và async consumer behavior.

Với integration test về **side effects thực**, fixture ở trên dùng JDBC auto-commit trong môi trường không có transaction test bao ngoài; test method không mang `@Transactional`. Một request service có transaction riêng và dữ liệu sau request có thể được quan sát qua transaction độc lập.

Đối với repository-only tests của mapping/query, `@DataJpaTest` rollback có thể phù hợp, nhưng không dùng nó để kết luận HTTP security và commit behavior đều đã được bảo vệ.

## 17. Positive test: owner đọc chính order của mình

Thêm vào `OrderAuthorizationIT`:

~~~java
@Test
void ownerCanReadOwnOrder() throws Exception {
    mvc.perform(get(
                "/api/tenants/{tid}/orders/{oid}",
                tenantA, orderAlice)
            .with(jwt()
                .jwt(token -> token.subject(alice.toString()))
                .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders:read"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id")
                .value(orderAlice.toString()))
        .andExpect(jsonPath("$.status")
                .value("DRAFT"))
        .andExpect(jsonPath("$.buyerEmail")
                .value("alice-order@test.invalid"));
}
~~~

**Điều test thật sự chứng minh:** với JWT principal đã được dựng bởi test, scope `orders:read` hợp lệ, membership active và order đúng tenant/owner, service trả DTO mong muốn. Đây là **authorization/persistence integration test**, không phải kiểm thử cryptographic JWT.

### 17.1. Kiểm tra DB fixture trước negative test

Một negative test `404` phải có precondition resource thật tồn tại:

~~~java
Integer exists = jdbc.queryForObject(
    "SELECT COUNT(*) FROM orders WHERE id = ?",
    Integer.class,
    orderAlice);

assertThat(exists).isEqualTo(1);
~~~

Nếu thiếu bước này, `404` có thể chỉ vì fixture không được commit hoặc sai ID.

### 17.2. Case ADMIN cùng tenant

~~~java
@Test
void tenantAdminCanReadOrderWithinOwnTenant()
        throws Exception {

    mvc.perform(get(
                "/api/tenants/{tid}/orders/{oid}",
                tenantA, orderAlice)
            .with(jwt()
                .jwt(token -> token.subject(ada.toString()))
                .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders:read"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id")
                .value(orderAlice.toString()));
}
~~~

Ada được phép theo **membership TENANT_ADMIN của A**, không do một `ROLE_ADMIN` global gán ở token test.

## 18. Negative tests: cùng tenant khác owner, khác tenant và bị thu hồi

### 18.1. Cùng tenant nhưng khác owner

~~~java
@Test
void memberCannotReadAnotherMembersOrder()
        throws Exception {

    assertThat(jdbc.queryForObject(
        "SELECT COUNT(*) FROM orders WHERE id = ?",
        Integer.class, orderAlice)).isEqualTo(1);

    mvc.perform(get(
                "/api/tenants/{tid}/orders/{oid}",
                tenantA, orderAlice)
            .with(jwt()
                .jwt(token -> token.subject(bob.toString()))
                .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders:read"))))
        .andExpect(status().isNotFound());
}
~~~

Bob có membership active ở **chính tenant A** và token đủ scope. Nếu test trả 404, nguyên nhân mong muốn là **object ownership**, không phải anonymous/token thiếu quyền hay tài nguyên không tồn tại.

### 18.2. Admin của tenant B không thành admin tenant A

~~~java
@Test
void adminOfAnotherTenantCannotReadAOrder()
        throws Exception {

    mvc.perform(get(
                "/api/tenants/{tid}/orders/{oid}",
                tenantA, orderAlice)
            .with(jwt()
                .jwt(token -> token.subject(mallory.toString()))
                .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders:read"))))
        .andExpect(status().isNotFound());
}
~~~

Đây là regression test cho bug “hasRole(TENANT_ADMIN)” không gắn tenant. Mallory được cấp role admin **thật** ở tenant B trong database, đủ để phát hiện code không check tenant.

### 18.3. User bị thu hồi membership

~~~java
@Test
void revokedMemberCannotReadPreviouslyOwnedOrder()
        throws Exception {

    jdbc.update("""
        UPDATE tenant_memberships
        SET active = FALSE
        WHERE tenant_id = ? AND user_id = ?
        """, tenantA, alice);

    mvc.perform(get(
                "/api/tenants/{tid}/orders/{oid}",
                tenantA, orderAlice)
            .with(jwt()
                .jwt(token -> token.subject(alice.toString()))
                .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders:read"))))
        .andExpect(status().isNotFound());
}
~~~

Token vẫn có `SCOPE_orders:read` và `sub=Alice` nhưng membership DB đã bị revoke. Test chứng minh policy hiện hành không chỉ tin vào role cũ có trong token. Nếu production cache membership, phải định nghĩa thời gian thu hồi có hiệu lực và kiểm tra invalidation/TTL; một test đồng bộ không thể tự chứng minh cache nhất quán toàn cluster.

### 18.4. Scope sai và anonymous

~~~java
@Test
void validPrincipalWithWrongScopeIsForbidden()
        throws Exception {

    mvc.perform(get(
                "/api/tenants/{tid}/orders/{oid}",
                tenantA, orderAlice)
            .with(jwt()
                .jwt(token -> token.subject(alice.toString()))
                .authorities(new SimpleGrantedAuthority(
                        "SCOPE_profile:read"))))
        .andExpect(status().isForbidden());
}

@Test
void anonymousCallerIsUnauthorized() throws Exception {
    mvc.perform(get(
                "/api/tenants/{tid}/orders/{oid}",
                tenantA, orderAlice))
        .andExpect(status().isUnauthorized());
}
~~~

Nếu application filter chain có cơ chế redirect-to-login hoặc HTTP Basic khác, status anonymous có thể khác. Với bearer-only REST API mẫu ở mục 8, kỳ vọng `401` hợp lý. **Không dùng hai tests này làm bằng chứng BOLA**, vì chúng có thể bị chặn trước object policy.

## 19. Negative write tests: không có row nào được thay đổi

Ví dụ policy: MEMBER chỉ PATCH order mình sở hữu và đang ở `DRAFT`; ADMIN của tenant có quyền theo status, còn user ngoài tenant không được.

### 19.1. Cần test cả response và database

~~~java
@Test
void crossTenantPatchCannotChangeRow() throws Exception {
    String before = jdbc.queryForObject(
        "SELECT status FROM orders WHERE id = ?",
        String.class, orderAlice);

    Long versionBefore = jdbc.queryForObject(
        "SELECT version FROM orders WHERE id = ?",
        Long.class, orderAlice);

    mvc.perform(patch(
                "/api/tenants/{tid}/orders/{oid}",
                tenantA, orderAlice)
            .with(jwt()
                .jwt(token -> token.subject(mallory.toString()))
                .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders:write")))
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"status":"SUBMITTED"}
                """))
        .andExpect(status().isNotFound());

    assertThat(jdbc.queryForObject(
        "SELECT status FROM orders WHERE id = ?",
        String.class, orderAlice))
        .isEqualTo(before);

    assertThat(jdbc.queryForObject(
        "SELECT version FROM orders WHERE id = ?",
        Long.class, orderAlice))
        .isEqualTo(versionBefore);
}
~~~

Đây là method minh họa dựa trên API PATCH mà ứng dụng phải implement theo policy. Nếu service gửi event ra Kafka, cache invalidation hoặc outbox, test còn phải xác minh **không có side effect trái phép** bằng đúng resource/event ID, chứ không chỉ SQL row không đổi.

### 19.2. Test DELETE và các child resources

~~~text
Given:
  Order A thuộc tenant A, có line items và audit history.
  Caller là admin tenant B với scope orders:delete.
When:
  DELETE /api/tenants/A/orders/orderA
Then:
  404/403 theo policy.
  Order vẫn tồn tại, version/status không đổi.
  Line items vẫn tồn tại, không có orphan removal.
  Không có outbox OrderDeleted event trái phép.
~~~

Đặt test trên PostgreSQL Testcontainers giúp phát hiện cascade/JPA behavior. Nếu dùng mock repository, một phép verify `delete()` không được gọi chỉ chứng minh đúng mock interaction trong test đó.

### 19.3. Create với forged owner/tenant trong JSON

~~~http
POST /api/tenants/{tenantA}/orders
Content-Type: application/json

{
  "buyerEmail":"new@test.invalid",
  "ownerUserId":"uuid-cua-admin",
  "tenantId":"uuid-cua-tenant-B",
  "status":"PAID"
}
~~~

Với strict DTO validation, request có thể bị từ chối `400` vì fields không được phép. Với DTO chỉ chọn fields hợp lệ, các extra fields có thể bị bỏ qua theo Jackson config. Test phải xác minh row mới **không** mang forged owner/tenant/status; chỉ dựa vào response code không đủ để phát hiện mass assignment.

### 19.4. Chuyển owner là operation riêng

Nếu ứng dụng cho phép chuyển ownership, không mở một setter `setOwnerUserId` qua PATCH chung. Thiết kế operation riêng có policy: admin của tenant được chuyển cho **member active cùng tenant**, audit actor/reason, kiểm constraint và concurrency. Test member thường không thể tự chuyển order của người khác cho mình hoặc sang tenant khác.

## 20. List/search/count/pagination: nơi dễ rò dữ liệu hàng loạt

Từ fixture:

~~~text
Tenant A: orderAlice, orderBob
Tenant B: orderMallory

Alice (MEMBER ở A) được thấy: orderAlice
Bob   (MEMBER ở A) được thấy: orderBob
Ada   (TENANT_ADMIN A) được thấy: orderAlice, orderBob
Mallory (TENANT_ADMIN B) được thấy: orderMallory
~~~

### 20.1. Test response và totalElements

~~~java
@Test
void memberListContainsOnlyOwnRows() throws Exception {
    mvc.perform(get("/api/tenants/{tid}/orders", tenantA)
            .with(jwt()
                .jwt(token -> token.subject(alice.toString()))
                .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders:read"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.totalElements").value(1))
        .andExpect(jsonPath("$.content.length()").value(1))
        .andExpect(jsonPath("$.content[0].id")
                .value(orderAlice.toString()));
}
~~~

Đây là contract mẫu cho một Spring `Page<OrderView>` hoặc response DTO có fields `content` và `totalElements`. Nếu ứng dụng dùng cursor pagination, thay assertions theo token/hasNext contract thực. Test cần chắc chắn order Bob và order Mallory đã tồn tại **trước request**.

### 20.2. Tenant admin vẫn phải bị giới hạn

~~~text
Given: Ada admin tenant A, Mallory admin tenant B.
When: Ada GET /api/tenants/A/orders
Then:
  content chứa orderAlice và orderBob.
  Không chứa orderMallory, kể cả khi filter/search có wildcard.
  totalElements = 2, không phải tổng hệ thống.
~~~

### 20.3. Search filter của user không được mở rộng scope

Ví dụ request:

~~~http
GET /api/tenants/{tenantA}/orders?ownerUserId={bob}&q=order
~~~

Alice có thể thử filter `ownerUserId=Bob`. Backend phải kết hợp điều kiện policy dạng **AND**, không dùng logic OR vô ý như:

~~~sql
WHERE tenant_id = :tenantId
  AND owner_user_id = :actorId
  OR owner_user_id = :requestedOwnerId;
~~~

Do precedence của SQL, câu này có thể cho rows của `requestedOwnerId` ngoài tenant. Thậm chí thêm parentheses không giải quyết việc client được tự chọn owner nếu policy chỉ cho owner tự xem. Cách đúng: policy quyết định **tập cho phép** trước, filter user chỉ được thu hẹp tập ấy:

~~~sql
WHERE tenant_id = :tenantId
  AND owner_user_id = :actorId
  AND (:filterStatus IS NULL OR status = :filterStatus);
~~~

Admin tenant A có thể dùng scoped query khác với owner filter được xác minh thuộc A. Test phải gồm filter cố ý nhắm user thuộc tenant B.

### 20.4. Export, count và batch không được bỏ policy

List, CSV export, PDF export, search index và count phải dùng cùng authorization semantics. Nếu list filtered nhưng export dùng query khác và trả tất cả rows, hệ thống vẫn bị lộ dữ liệu. Với bulk IDs thuộc nhiều tenants, xác định rõ có fail toàn yêu cầu hay chỉ trả những IDs được phép; không trả lý do chứa dữ liệu nhạy cảm của IDs bị từ chối.

## 21. Nested resources và confused deputy

Ví dụ:

~~~http
GET /api/tenants/{t}/orders/{o}/attachments/{attachmentId}
~~~

Đừng chỉ kiểm tra attachment tồn tại và order O thuộc tenant T. Phải chứng minh:

1. Caller có membership/operation quyền với tenant T.
2. Order O thực sự thuộc tenant T và caller được phép đọc order.
3. Attachment thuộc **chính order O**, không chỉ cùng tenant.
4. Loại attachment/field có được phép tải không.
5. Nếu trả pre-signed object-storage URL, token/TTL/path được tạo cho đúng object.

Nếu attacker thay `attachmentId` bằng file của order khác mà endpoint vẫn trả bytes, đó là BOLA tại **nested resource boundary**.

### 21.1. SQL bảo vệ mối quan hệ cha–con

~~~sql
SELECT a.id, a.object_key, a.file_name
FROM order_attachments a
JOIN orders o ON o.id = a.order_id
WHERE a.id = :attachmentId
  AND o.id = :orderId
  AND o.tenant_id = :tenantId
  AND (o.owner_user_id = :actorId OR :isTenantAdmin);
~~~

`isTenantAdmin` trong query chỉ được tính từ membership DB/authority nội bộ, không bind từ HTTP input. Với RLS, cần đảm bảo cả bảng attachment cũng chịu chính sách phù hợp, không chỉ bảng orders.

### 21.2. Confused deputy qua internal service

Một service có credential database/Storage đầy quyền có thể bị controller gọi với ID do user cung cấp. Nếu service tin rằng “controller đã authenticate rồi”, nó có thể lấy dữ liệu sai tenant. Mỗi operation nhạy cảm cần nhận/đọc actor context đáng tin và check resource scope **ở service boundary** nơi diễn ra tác động.

## 22. Field-level test: DTO, CSV, JSON, logs

Một user được phép xem order không tự động được xem:

- Số tài khoản hoặc payment token.
- Internal fraud flags, auditor notes, IP addresses.
- Email/phone người dùng khác khi chỉ có quyền xem summary.
- Attachments của order khác.
- Hệ thống internal IDs không thuộc API contract.
- Audit actors hoặc event payload chứa PII.
- Debug exception message in raw SQL/tenant identifiers.

### 22.1. Test sentinel data

Seed:

~~~text
buyer_email = alice-order@test.invalid
customer_note = DO_NOT_EXPOSE_INTERNAL_SECRET_7f2a
~~~

Nếu policy của endpoint chỉ cho xem summary, response phải **không chứa** `customerNote` và không chứa sentinel, kể cả trong nested objects hoặc error messages.

~~~java
mvc.perform(get("/api/tenants/{tid}/orders/{oid}/summary",
                tenantA, orderAlice)
        .with(jwt()
            .jwt(token -> token.subject(alice.toString()))
            .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders:read"))))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.internalFraudNote").doesNotExist());
~~~

Nếu trong response có field nhạy cảm tên khác, test `doesNotExist` trên một tên field có thể pass giả. Cần assert **schema/allowed-fields** hoặc inspect response body đối chiếu sentinel trong kịch bản thực.

### 22.2. Lỗi bảo mật thường xuất hiện ở export/report

JSON controller có thể map DTO an toàn, còn CSV export dùng `SELECT * FROM orders` và viết mọi field ra file. Test quyền theo field phải bao cả export, báo cáo tự động và webhook payload nếu những đường đó có thể rời boundary hệ thống.

### 22.3. Rò rỉ qua lỗi và telemetry

Một `404` có message `order belongs to tenant B` vẫn làm lộ sự tồn tại hoặc tenant mapping. Log nội bộ có thể ghi lý do deny, nhưng không log raw JWT, token bí mật hoặc PII không cần thiết. Test contract có thể xác minh problem response không chứa tên email/tenant khác hoặc stack trace.

## 23. PostgreSQL Row-Level Security là lớp phòng vệ bổ sung

PostgreSQL hỗ trợ **Row-Level Security (RLS)** để giới hạn các rows mà một database role được phép xem hoặc thay đổi. Với SaaS đa tenant, RLS có thể giúp giảm nguy cơ repository quên thêm điều kiện `tenant_id`. Tuy nhiên RLS theo tenant **không tự bảo đảm ownership của user** và không thay Spring Security/service policy.

### 23.1. Ví dụ policy tenant-level

~~~sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_policy
ON orders
USING (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
)
WITH CHECK (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
);
~~~

Giải thích:

- `USING` giới hạn rows nhìn thấy/được nhắm tới bởi operations theo policy.
- `WITH CHECK` kiểm soát rows được ghi bằng INSERT/UPDATE.
- `current_setting(..., true)` có thể trả null nếu custom setting chưa có, dẫn tới điều kiện không cho qua trong cấu hình minh họa.
- `NULLIF(...,'')` giúp không cố cast chuỗi rỗng thành UUID.
- Policy được áp dụng theo database role; role có quyền đặc biệt vẫn có thể bypass.

**Rất quan trọng:** PostgreSQL superuser và role có `BYPASSRLS` thường bỏ qua RLS. Table owner cũng có thể bypass trừ khi `FORCE ROW LEVEL SECURITY` được bật. Test chạy bằng user `postgres` superuser trong Testcontainers có thể **không kiểm chứng RLS như app role thật**.

### 23.2. Tenant context phải theo đúng transaction và connection

Sau khi backend xác minh actor có membership hợp lệ, có thể set trusted tenant context trong cùng PostgreSQL transaction:

~~~sql
SELECT set_config('app.tenant_id', :validatedTenantId, true);
~~~

Tham số cuối `true` đặt giá trị trong scope transaction. Khi sử dụng Spring/JPA pool:

~~~text
Request tenant A:
  Authenticate caller.
  Validate active membership A.
  Begin transaction with datasource app role.
  Set local tenant context = A.
  Execute scoped SQL.
  Commit/rollback.

Request tenant B:
  Start new transaction with tenant context B.
  Must never inherit A's tenant context.
~~~

Nếu dùng session-scoped `SET` và connection pool trả connection về pool mà không reset, request tenant B có thể nhận lại context A. Dùng transaction-local setting giảm loại leakage này, nhưng vẫn cần kiểm tra mọi code path và transaction boundaries.

### 23.3. Test RLS đúng nghĩa

Một test trên PostgreSQL thật nên:

1. Seed orders A/B bằng migration/test setup có quyền phù hợp.
2. Query bằng **application database role không BYPASSRLS**, không phải superuser.
3. Trong transaction T1 set tenant A, query cố tình không có `WHERE tenant_id`, assert chỉ thấy A.
4. Trong transaction T2 set tenant B, assert chỉ thấy B.
5. Trong transaction T3 không set tenant, assert không nhìn thấy A/B nếu policy default deny.
6. Trong context A thử INSERT hoặc UPDATE row với `tenant_id=B`, assert bị từ chối.
7. Reuse connection pool nhiều lần và kiểm tra không leak tenant context.

Nếu sử dụng nhiều RLS policies, phải hiểu PostgreSQL kết hợp chúng như thế nào (permissive/restrictive), không suy luận từ một policy đơn độc. Đừng tuyên bố RLS đủ bảo vệ MEMBER khỏi owner khác cùng tenant nếu policy chỉ so sánh `tenant_id`.

## 24. Cache: một đường đi dễ bypass quyền

Giả sử admin tenant A GET một order, cache chứa `OrderView` đầy đủ buyer email và internal notes. Sau đó Bob có scope read nhưng không sở hữu order. Nếu `@Cacheable` kiểm tra cache trước khi chạy business authorization, Bob có thể nhận trực tiếp value admin đã cache.

Phản mẫu:

~~~java
@Cacheable(cacheNames = "orders", key = "#orderId")
public OrderView details(UUID tenantId, UUID orderId) {
    // Policy chỉ chạy trong method body.
}
~~~

Cần trả lời:

- Authorization được kiểm tra **trước** cache hit không?
- Cache key có tenant ID và projection/permission context tương ứng không?
- Một same order có DTO khác nhau theo user/role hay không?
- Khi membership revoke, cached authorization decision bị invalidated thế nào?
- Có client/instance nào dùng local near-cache trong khi node khác invalidate Redis không?

Một key có tenant namespace có thể là:

~~~text
orders:tenant:{tenantId}:order:{orderId}:summary:v2
~~~

Nhưng **tenant-prefixed key không thay owner check**. Nếu policy khác theo actor, cần kiểm tra quyền trước khi trả cached DTO, hoặc thiết kế cache entries riêng theo permission scope một cách có quản lý và thử nghiệm cross-user.

### 24.1. Cache membership và thời điểm revoke

Nếu membership Alice bị set `active=false` trong DB nhưng Redis vẫn cache `active=true`, một JWT hợp lệ có thể tiếp tục truy cập cho tới khi cache hết hạn. Đây không chỉ là vấn đề performance; đó là **stale authorization**.

Hãy định nghĩa rõ:

- Revocation phải có hiệu lực tức thì hay trong TTL được chấp nhận?
- Cache invalidation được thực hiện sau DB commit như thế nào?
- Nếu Redis DEL thất bại, hệ thống fail closed hay chấp nhận eventual revocation?
- Một transaction service đã bắt đầu trước revocation có được hoàn thành không?

Test integration revoke → GET/PATCH không còn quyền theo SLA; đo trên PostgreSQL/Redis thật nếu hai hệ thống tham gia quyết định. `@CacheEvict` hay event hậu commit không mặc định bảo đảm global immediate revocation.

### 24.2. Search index và report cache

Một API SQL đã scope tenant nhưng Elasticsearch/OpenSearch search endpoint dùng query không filter tenant vẫn có thể lộ hits, snippets, facets hoặc total counts. Kiểm cả search index và batch/report cache khi chúng chứa dữ liệu nhiều tenants; dữ liệu được index async cần polling có deadline sau fixture setup.

## 25. Kafka, outbox và background worker không đi qua SecurityFilterChain

Một HTTP controller có thể authorize đúng, nhưng Kafka consumer hoặc scheduler có database credentials rộng hơn và nhận message chứa `tenantId` do publisher gửi.

~~~json
{
  "eventId": "test-event-001",
  "tenantId": "tenant-A",
  "orderId": "order-A",
  "action": "EXPORT"
}
~~~

Một field `tenantId` không phải bằng chứng event được ủy quyền. Cần xác định producer có được tin cậy, authentication/ACL của topic, origin principal, operation được authorize **trước khi outbox event được tạo**, và có cần recheck khi xử lý không.

Một workflow thường hợp lý:

~~~text
HTTP command:
  Authenticate actor.
  Authorize tenant + resource + operation.
  Write business change + outbox in PostgreSQL transaction.
  Commit.

Relay/consumer:
  Check trusted source/event provenance.
  Use tenant-scoped query.
  Enforce idempotency and current resource state.
  Emit only permitted data.
~~~

### 25.1. Unauthorized operation không được tạo downstream side effect

Nếu Bob cố xóa order của Alice, integration test cần kiểm tra:

- Order row, version, child records không đổi.
- Không có business outbox `OrderDeleted` trái phép.
- Không có Kafka publish, webhook/email hoặc cache invalidation do action bị từ chối.
- Security denial audit có thể tồn tại nếu policy cho phép ghi audit riêng, nhưng không phải business event.

Không nhất thiết khởi động broker trong mọi test; bảo vệ DB outbox trước, rồi bổ sung Kafka Testcontainers cho đường delivery cần chứng minh.

### 25.2. Service principal không mặc nhiên là global admin

Scheduled job, batch processor hoặc machine-to-machine API có thể dùng workload identity riêng thay vì user JWT. **Không** sửa `CurrentActor` để trả một “system admin” mặc định khi SecurityContext vắng mặt. Thiết kế service principal với allowed tenants/scopes được cấu hình đáng tin, và test phân quyền riêng.

## 26. Quyền bị thu hồi đồng thời với thao tác ghi

Một race:

~~~text
T1: Service W kiểm tra Alice có membership active.
T2: Admin service R revoke Alice và COMMIT.
T3: W tiếp tục UPDATE order.
~~~

Một check ở đầu method không tự có semantics “thu hồi tức thì”. Chính sách cần phân biệt:

- **Request-start authorization:** request được cấp quyền lúc bắt đầu có thể hoàn tất.
- **Commit-time authorization:** request không được commit nếu revoke đã có hiệu lực trước commit.
- **Eventual revocation:** cache/token có TTL giới hạn theo SLA.

Nếu cần giảm race check–then–act, một update có thể gộp điều kiện vào một câu SQL:

~~~sql
UPDATE orders AS o
SET status = :nextStatus,
    version = version + 1
WHERE o.id = :orderId
  AND o.tenant_id = :tenantId
  AND o.owner_user_id = :actorUserId
  AND o.status = 'DRAFT'
  AND o.version = :expectedVersion
  AND EXISTS (
      SELECT 1
      FROM tenant_memberships AS m
      WHERE m.tenant_id = o.tenant_id
        AND m.user_id = :actorUserId
        AND m.active = TRUE
  );
~~~

Câu này kiểm membership, tenant, owner, resource state và version **trong cùng statement**. Tuy nhiên với concurrent revoke, PostgreSQL transaction snapshots/locking vẫn quyết định kết quả thực. Khi policy đòi strict commit-time semantics, cần thiết kế locking, serializable transaction hoặc protocol tương ứng và test thực trên DB.

### 26.1. Test với hai transaction thật

1. Mở hai transactions trên hai connections khác nhau.
2. Thread W sẵn sàng update, thread R revoke membership.
3. Dùng latches/barriers xác định thứ tự, không dùng `Thread.sleep` cố định.
4. Kết thúc cả hai transactions và quan sát DB bằng transaction độc lập.
5. Assert outcome theo policy; nếu conflict, test retry/version handling.
6. Verify không có forbidden business event/side effect.
7. Cleanup thread/executor trong `finally` để CI không treo.

Hai Java references cùng một managed entity trong một JPA transaction không phải là concurrency test.

## 27. Lỗi 404/403 và logging không được lộ thông tin

Nếu chọn 404 để ẩn sự tồn tại tài nguyên, response không nên giải thích “đơn thuộc tenant B” hoặc chứa buyer email, owner ID, SQL error và stack trace. Một response ví dụ:

~~~json
{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404
}
~~~

Security logs có thể ghi **lý do nội bộ** theo correlation ID với quyền truy cập được giới hạn:

~~~text
trace=it-42 action=ORDER_READ principal=U123
requestedTenant=T-A object=O1 decision=DENY
internalReason=OWNER_MISMATCH
~~~

Không log raw JWT, token, mật khẩu hoặc PII cần thiết để ra quyết định. Metrics nên đếm 401/403/404 theo endpoint/category, tránh đưa UUID tenant/user/order vào metric labels có cardinality lớn. Test response error contract và logging policy phù hợp, nhất là khi resource bị ẩn.

## 28. Phản mẫu và cách sửa

| Phản mẫu | Rủi ro | Hướng kiểm thử/sửa |
| --- | --- | --- |
| Chỉ yêu cầu authenticated | IDOR/BOLA | Seed foreign resource và test object policy |
| Chỉ check `ROLE_USER` | Cùng role xem mọi orders | Active tenant membership + owner |
| Tenant admin role là global | Admin B xem tenant A | Scope role theo membership tenant |
| Tin `userId`/`tenantId` từ body/header | User giả mạo principal | Derive từ verified actor + DB |
| Repository `findById` không tenant filter | Lộ row khác tenant | Scoped query và DB assertions |
| Filter `findAll` bằng Java | Lộ row/memory/aggregate count | Filter ngay tại SQL |
| SQL `OR` làm nới quyền | Search/list vượt scope | Policy predicate bắt buộc AND |
| Negative 404 dùng UUID không tồn tại | Test pass giả | Fixture foreign resource thật |
| Test dùng JWT thiếu scope | Bị chặn ở filter, không test BOLA | Đủ scope, khác owner/tenant |
| Test chỉ dùng superadmin | Không thấy owner restrictions | Nhiều principal/role/tenants |
| Client bind trực tiếp JPA entity | Mass assignment, PII leak | Request DTO allowlist |
| Check authorize sau `save` | Side effects trước deny | Authorize before write |
| Count/export không scope | Lộ số lượng/dữ liệu | Test list/count/export cùng policy |
| Cache orderId không xét actor | Cross-user cached response | Authorization trước cache/projection |
| RLS test dùng superuser | Có thể bypass policy | Application DB role không BYPASSRLS |
| Session-wide SET tenant trên pooled connection | Cross-request tenant leak | Transaction-local context |
| Self-invocation bỏ @PreAuthorize | Method guard bị bypass | Gọi Spring proxy + service authorization |
| Dùng `jwt()` để kết luận chữ ký JWT đúng | Không test decoder | Signed-token/JWK integration test riêng |
| Không test async consumer | Privileged background bypass | Trust boundary và scoped messages |
| `@Transactional` trên test che commit | Outbox/DB assertions pass giả | Probe sau application transaction |

## 29. Bài tập thực hành

### Bài 1 — JWT hợp lệ nhưng order của tenant khác

Bình là TENANT_ADMIN tenant B, nhưng biết ID order của tenant A. Anh ấy gọi GET với token hợp lệ và scope `orders:read`.

**Yêu cầu:** thiết kế test khiến code chỉ check role chắc chắn thất bại.

**Gợi ý:** seed tenant A/B, membership Bình admin **chỉ ở B**, order tồn tại ở A, assert 404/403 theo policy.

### Bài 2 — Cùng tenant khác owner

Alice và Bob cùng MEMBER ở A, Bob cố GET order Alice.

**Yêu cầu:** làm sao biết 404 là do ownership chứ không vì missing scope hoặc ID không tồn tại?

**Gợi ý:** scope hợp lệ, membership active của Bob, assert order Alice tồn tại từ PostgreSQL trước request.

### Bài 3 — Mass assignment

Client POST chứa `ownerUserId`, `tenantId` và `status=PAID` ngoài các fields được phép.

**Yêu cầu:** xác minh client không thể tự gán quyền/dữ liệu.

**Gợi ý:** reject 400 hoặc bỏ qua unknown fields theo contract, rồi probe database; owner/tenant/status phải do server xác định.

### Bài 4 — SQL OR sai

~~~sql
WHERE tenant_id = :tenantId
  AND owner_user_id = :actorId
  OR owner_user_id = :requestedId
~~~

**Yêu cầu:** chứng minh query có thể trả row tenant khác. Viết query và integration test đã sửa.

**Gợi ý:** SQL operator precedence và predicate người dùng cung cấp không được mở rộng scope.

### Bài 5 — Phân trang lộ count

Alice chỉ có một order, API trả đúng một item nhưng `totalElements` lại là số orders toàn hệ thống.

**Yêu cầu:** test cần assert gì?

**Gợi ý:** content IDs, totalElements, totalPages và filters phải cùng scoped policy.

### Bài 6 — Member bị revoke

Alice còn JWT hợp lệ nhưng membership tenant A bị set inactive.

**Yêu cầu:** GET/PATCH sau revoke phải hành xử ra sao?

**Gợi ý:** xác định SLA về hiệu lực revoke, xem xét membership caching và test DB + cache response.

### Bài 7 — RLS với PostgreSQL superuser

Một test tạo RLS policy nhưng query từ `postgres` superuser thấy mọi tenants.

**Yêu cầu:** giải thích vì sao test chưa đủ và cách test đúng.

**Gợi ý:** dùng app DB role không BYPASSRLS, set tenant trong transaction và kiểm tra pool reuse.

### Bài 8 — CSRF làm test pass giả

PATCH cross-tenant trả 403 do thiếu CSRF token, trước khi service chạy.

**Yêu cầu:** sửa test để thật sự vào object policy.

**Gợi ý:** nếu test security config còn bật CSRF, thêm `.with(csrf())` với request mutating và principal đủ scope; nếu stateless bearer API cấu hình CSRF khác, phải chạy đúng chain production.

### Bài 9 — Nested attachment IDOR

Attachment X thuộc Order A, nhưng attacker dùng attachment ID X với Order B trong URL.

**Yêu cầu:** query nào phải bảo vệ nested relation?

**Gợi ý:** join attachment tới order, kiểm cả attachmentId/orderId/tenantId và owner/admin.

### Bài 10 — Cache trả giá trị của admin cho member

Admin A đọc order, cache lưu DTO chứa internal note. Member Bob đọc cùng key và nhận DTO đó.

**Yêu cầu:** sửa authorization/cache design và test two-principal.

**Gợi ý:** kiểm permission trước cache hit, cache projections riêng theo allowed fields và invalidation khi revoke.

### Bài 11 — Kafka consumer toàn quyền

Consumer dùng service credentials mạnh và nhận message chứa tenantId tùy ý.

**Yêu cầu:** xác định confused deputy và cách kiểm soát.

**Gợi ý:** event origin/trust, operation authorization, tenant scoping, idempotency và no-sensitive-data leakage.

### Bài 12 — Revoke đồng thời với update

Thread W kiểm membership, thread R revoke rồi commit, W update order.

**Yêu cầu:** policy của sản phẩm phải xác định gì, và test cách nào?

**Gợi ý:** request-start vs commit-time authorization, two independent transactions, barriers, database final state.

## 30. Checklist review integration test phân quyền

- [ ] Actor identity lấy từ authentication đáng tin; không tin userId/tenantId từ input như bằng chứng quyền.
- [ ] Có policy rõ cho operation, tenant, role, owner, resource state và fields.
- [ ] Tenant admin được scope, không suy luận từ global role.
- [ ] Membership active được kiểm tra theo revocation SLA.
- [ ] Database query GET one có tenant filter và owner/admin policy.
- [ ] List/search/count/export/pagination/nested resources có cùng scope.
- [ ] User filters không thể mở rộng tập được phép.
- [ ] Request DTO ngăn mass assignment owner, tenant, status hoặc privilege.
- [ ] Service authorize trước mutation và side effects.
- [ ] Denied PATCH/DELETE assert DB state, version và outbox không đổi.
- [ ] Negative BOLA tests có **resource thật**, caller đủ scope và membership phù hợp.
- [ ] Test nhiều tenants, owners, admin đúng tenant, admin tenant khác và revoked principal.
- [ ] JWT `jwt()` được hiểu là test principal/policy, không phải token signature.
- [ ] Có signed-token/JWK/issuer/audience tests riêng nếu thuộc scope.
- [ ] CSRF/Spring Security filters trong test phản ánh config ứng dụng.
- [ ] PostgreSQL Testcontainers dùng migrations thật và unique fixture IDs.
- [ ] Không có `@Transactional` trên HTTP tests khiến side effects bị rollback che mất.
- [ ] Nếu dùng RLS, test bằng DB role không bypass, transaction-local tenant context.
- [ ] Pooled connections không leak tenant context giữa requests.
- [ ] DTO/JSON/CSV không trả fields nhạy cảm trái policy.
- [ ] Cache hits không bypass authorization, membership revoke có invalidation policy.
- [ ] Kafka consumers/background jobs xác minh trust và tenant scope.
- [ ] Concurrency tests sử dụng transactions/connections độc lập và deadline rõ.
- [ ] Cleanup chỉ xóa rows/keys/events của fixture test, không truncate dữ liệu shared.
- [ ] CI có JUnit reports xác nhận các `*IT` tests thật sự chạy.
- [ ] Logs/error messages không lộ tài nguyên khác tenant, secrets hoặc PII.
- [ ] Chỉ kết luận điều đã được chứng minh ở boundary thực, không từ một mock.

## 31. Tổng kết

**Authentication, scope và role chỉ là các điều kiện đầu vào; quyền đối với một tài nguyên phải được quyết định theo đúng tenant, owner, operation, trạng thái và dữ liệu đang truy cập.** User có token hợp lệ vẫn có thể là người ngoài tenant hoặc không sở hữu order; tenant admin ở B không trở thành admin ở A.

Để kiểm thử có giá trị, hãy tạo fixtures đa tenant/đa owner trên PostgreSQL thật, dùng Spring Security Test principal đủ scope để đi tới resource policy và kiểm tra cả positive lẫn negative cases. Với thao tác ghi, không dừng ở HTTP 403/404 mà xác minh database, version, outbox và side effects không đổi. Với list/search/count/export và nested resources, kiểm tra từng boundary để không rò dữ liệu qua một đường khác.

JUnit, Spring TestContext, Testcontainers, DTO projections, tenant-scoped repositories và khi phù hợp PostgreSQL RLS giúp tạo nhiều lớp bảo vệ. Cache, messaging và background services cũng cần giữ tenant/resource context đáng tin. Một bộ integration test đáng tin phải chứng minh **đúng người có đúng quyền trên đúng tài nguyên và đúng dữ liệu**, có bằng chứng lặp lại được và rõ ràng trong CI.
