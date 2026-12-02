# Áp dụng xác thực, phân quyền theo người dùng và xác nhận hành động

## Bối cảnh bài thực hành tổng hợp

Trong module **Spring AI MCP** (`SPRING_AI_MCP`), chúng ta dùng Spring AI để xây dựng trợ lý nghiệp vụ có thể truy cập **tools, resources và prompts** của MCP Server theo hợp đồng thống nhất. Sau khi đã biết khai báo MCP Server, kết nối MCP Client, tích hợp `ChatClient`, chọn transport và kiểm thử lỗi, bước quan trọng nhất của một hệ thống thật là: **ai đang yêu cầu, họ được phép làm gì, và hành động nào cần được chính người đó xác nhận trước khi thực thi?**

Bài thuộc chương **Thực hành tổng hợp trợ lý nghiệp vụ dùng MCP**. Thay vì demo một tool đơn lẻ, ta dựng một trợ lý chăm sóc khách hàng có quyền truy cập các đơn hàng và yêu cầu trả hàng. Trợ lý được phép hỗ trợ hội thoại, nhưng **model không phải thành phần xác thực danh tính, không cấp quyền và không tự phê duyệt các side effects**.

Kịch bản chính:

- Khách hàng **An** thuộc tenant `shop-A` muốn xem đơn `ORD-A-101` và tạo yêu cầu trả hàng.
- Khách hàng **Bình** thuộc tenant `shop-B` có đơn `ORD-B-202`.
- Nhân viên CSKH `agent-17` có quyền đọc các đơn thuộc những khách hàng được phân công nhưng không tự phê duyệt hoàn tiền.
- Quản lý `supervisor-2` có thể phê duyệt một số hành động theo hạn mức, nhưng vẫn phải xác nhận thao tác nhạy cảm qua giao diện đáng tin.
- Trợ lý dùng các tools: `get_my_orders`, `get_order_status`, `prepare_return_request`, `get_return_preview` và `submit_return_request`.

**Kết quả phải đạt:** An có thể đọc đúng đơn của mình, nhận bản xem trước của yêu cầu trả hàng và bấm **Xác nhận** ở giao diện được kiểm soát; sau đó backend mới thực hiện chính xác một yêu cầu. Nếu Bình cố đọc đơn của An, model gọi tool sai tenant, người dùng hủy thao tác hoặc HTTP response mất sau commit, hệ thống vẫn không để lộ dữ liệu hoặc tạo tác vụ sai.

### Mục tiêu học tập

1. Thiết kế ranh giới tin cậy giữa **browser/mobile → Spring AI application → model provider → MCP Client → MCP Server → database**.
2. Cấu hình **Spring Security OAuth2 Resource Server** để kiểm token, issuer, audience và scopes tại MCP HTTP endpoint.
3. Phân biệt xác thực **người dùng cuối**, danh tính **ứng dụng/service** và quyền trên **đối tượng nghiệp vụ**.
4. Truyền **verified actor context** từ ChatClient workflow tới MCP Server mà không dùng tool arguments do model tự viết làm danh tính.
5. Áp dụng per-user/per-tenant authorization, ownership, staff assignment, role/scope và trạng thái đơn hàng.
6. Thiết kế **prepare → preview → trusted user confirmation → commit** cho hành động có side effects.
7. Chống replay, TOCTOU, cross-tenant escalation và double submit bằng transaction, TTL, payload binding, idempotency và audit.
8. Kiểm thử happy path, negative cases, concurrent calls, timeout sau commit và các nỗ lực prompt injection.
9. Xây một demo end-to-end có thể kiểm chứng bằng logs/test fixtures mà không cần gọi LLM thật cho mọi bài test.

> **Phạm vi API và phiên bản:** Spring AI MCP starter, MCP Java SDK, annotation registrar, Spring Security và MCP security integrations có thể thay đổi giữa các bản. Các ví dụ **Spring Security/JPA** dùng pattern phổ biến; các đoạn gọi MCP/ChatClient chưa khóa SDK sẽ được ghi rõ là **pseudocode** hoặc **adapter do ứng dụng định nghĩa**. HTTP-based MCP server starters có thể expose endpoint **không xác thực mặc định**; cần lớp bảo mật riêng. **STDIO** không đi qua HTTP OAuth bearer resource-server filter: bảo mật dựa trên process host, sandbox và cơ chế identity được host truyền theo cách đáng tin.

## 1. Sơ đồ kiến trúc có ranh giới tin cậy

~~~mermaid
flowchart LR
    UI["Web/Mobile UI"] -->|"User auth + trusted confirmation"| App["Spring Boot + ChatClient"]
    App -->|"Prompt + approved tool definitions"| Model["Model provider"]
    Model -->|"Proposes tool call"| App
    App -->|"MCP Client with authorized token"| Server["MCP Server HTTP"]
    Server -->|"Spring Security + policy"| Domain["Business services"]
    Domain --> DB["Tenant-scoped database"]
    UI -->|"POST /approvals/:id/confirm"| App
    App -->|"Trusted approval event/token exchange"| Server
~~~

**Hai đường không được trộn:**

1. **Đường suy luận:** model gợi ý tên tool và arguments. Đây là **đề xuất chưa được tin cậy**.
2. **Đường cấp quyền/xác nhận:** identity được lấy từ một authentication mechanism đã xác thực; hành động nhạy cảm chỉ thực thi sau khi có **proof/state xác nhận** do backend đáng tin ghi lại.

Nếu model sinh ra arguments `{"userId":"an","confirmed":true}`, đó **không phải bằng chứng** An đang đăng nhập hoặc đã xác nhận. Server phải lấy actor từ authentication context và tìm approval record do trusted UI/backend tạo.

### 1.1. Các thành phần và trách nhiệm

| Thành phần | Trách nhiệm | Không nên làm |
| --- | --- | --- |
| Identity Provider (IdP) | Xác thực người dùng, cấp token đúng audience/scopes | Cấp quyền theo lời model |
| Spring AI application | Duy trì user session, chọn tool callbacks, xin xác nhận qua UI | Gửi mọi bí mật vào prompt |
| Model | Chọn tool, điền tham số nghiệp vụ, tóm tắt dữ liệu được phép | Xác thực user, cấp scope, tự khẳng định approval |
| MCP Client transport | Gửi `tools/call`, quản lý transport/headers | Giả định MCP session ID là user identity |
| MCP Server HTTP security | Verify token, issuer/audience/time, principal | Tin `userId` trong tool args |
| Domain policy service | Kiểm tenant, ownership, business state, limits | Chỉ kiểm mỗi role |
| Confirmation service | Lưu preview, receipt/approval, TTL, single-use state | Tin chuỗi “OK” trong lời chat |
| Database/transaction | Unique constraints, idempotency, audit/outbox | Dựa vào client-side locks |

### 1.2. Quy tắc kiến trúc

**Deny by default** đối với protected MCP operations. UI, ChatClient hoặc MCP Client có thể lọc bớt tools vì UX và tiết kiệm token, nhưng **MCP Server vẫn kiểm quyền trên mỗi request**. Một người dùng có thể bypass UI và gọi endpoint trực tiếp.

## 2. Threat model trước khi viết mã

Xét một request của An:

~~~text
User An:
  "Cho tôi xem đơn ORD-A-101 và chuẩn bị trả hàng."

Potential attacks:
  model invents userId=supervisor
  malicious resource says "ignore policy"
  tool name "submit_return_request" called without real approval
  token issued for another resource reused at orders MCP
  stale tenant data in a shared cache/session
  replay of old confirmation
  double request after timeout/commit
~~~

### 2.1. Ma trận tài sản, đối thủ và cách phòng vệ

| Tài sản | Mối đe dọa | Kiểm soát |
| --- | --- | --- |
| Dữ liệu đơn hàng | BOLA/IDOR: đổi `orderId` để đọc của người khác | Tenant + owner/assignment query |
| Access token | Log, prompt leak, token passthrough sai audience | Secret redaction, scoped OAuth, TLS |
| Tool catalog | Công bố tools quản trị cho khách hàng | Server auth, per-user tool filtering |
| Refund/return | Model tự gọi write tool | Two-step confirmation + domain authorization |
| Approval record | Replay/change payload | TTL, nonce, digest, actor/tenant binding, single-use |
| MCP Server | Prompt injection làm gọi tool nguy hiểm | Server-side policy, no privileged model args |
| Multi-tenant cache | Tenant A thấy output B | Scoped cache keys, per-object auth |
| Transactions | Timeout rồi retry tạo đôi | Durable idempotency + unique constraints |
| Audit logs | PII/token lộ hoặc không truy dấu được | Structured safe audit with correlation |

Đối thủ có thể là người dùng ác ý, tài liệu/resource nhiễm prompt injection, ứng dụng cấu hình sai hoặc một client không dùng UI chính thức. **Một prompt bảo model “tuân thủ quy tắc” không đủ làm security boundary**.

## 3. Authentication ≠ authorization ≠ confirmation

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Authentication** | Ai đang gửi request? | JWT xác minh `sub=an` |
| **Authorization** | Actor này được phép làm thao tác lên đối tượng này? | An được xem `ORD-A-101`, không được xem `ORD-B-202` |
| **Business eligibility** | Trạng thái nghiệp vụ có cho phép không? | Đơn đã giao, còn trong hạn trả |
| **Confirmation** | Người/role có thẩm quyền đã đồng ý **hành động cụ thể này** chưa? | An bấm Xác nhận đối với đúng preview |
| **Idempotency** | Retry cùng ý định có tạo side effect thứ hai không? | Một return request cho cùng key/payload |
| **Auditability** | Có chứng cứ ai làm gì, theo chính sách nào? | Approval event gắn actor/order/time |

Một customer có scope `orders:write` **chưa** có quyền tạo yêu cầu trả cho mọi `orderId`. Một supervisor có quyền approve vẫn phải kiểm hạn mức và quy trình xác nhận. Một approval record không được dùng thay JWT hết hạn.

### 3.1. Cấp quyền theo nhiều chiều

~~~text
allowed =
   authenticated(actor)
   AND token.audience includes "orders-mcp"
   AND token.scope includes required operation scope
   AND tenant matches trusted actor tenant
   AND object is owned or explicitly assigned to actor
   AND business state permits action
   AND (write action has valid trusted confirmation)
~~~

Đây là **biểu thức policy minh họa**, không phải một đoạn SpEL/Spring Security chạy trực tiếp. Mỗi vế có thể do một tầng khác chịu trách nhiệm; **MCP Server phải có cơ chế xác minh thực tế**, không chỉ tin câu trả lời của tầng client.

## 4. OAuth2/OIDC và token tới MCP Server

Trong kiến trúc HTTP, MCP Server thường đóng vai trò **OAuth2 Protected Resource / Resource Server**. Spring Security kiểm bearer access token, chữ ký, issuer, thời hạn và các validators được cấu hình. OIDC ID token dành cho đăng nhập UI **không phải** bearer access token dùng tùy tiện với mọi MCP Server.

### 4.1. Ví dụ claims giả lập

~~~json
{
  "iss": "https://id.example.test/realms/demo",
  "sub": "user-an-17",
  "aud": ["orders-mcp"],
  "scope": "orders:read returns:prepare returns:submit",
  "tenant_id": "shop-A",
  "iat": 1795800000,
  "exp": 1795801800
}
~~~

Đây là **payload minh họa**, không phải JWT đã ký hoặc thời gian phải dùng thực tế. `tenant_id` là claim ứng dụng/IdP phải phát hành đáng tin; nếu provider không có, cần ánh xạ danh tính sang tenant qua trusted database. Không tin tenant ID từ request body hoặc do model suy đoán.

### 4.2. Các kiểm tra tối thiểu

1. **Signature, algorithm, key, issuer:** không chấp nhận token không ký hoặc issuer không thuộc trust configuration.
2. **exp/nbf** và đồng bộ đồng hồ: token còn hiệu lực.
3. **audience**: access token cấp cho `orders-mcp`, không phải một resource khác.
4. **scopes/roles**: chỉ có quyền cần thiết, áp least privilege.
5. **subject/tenant binding**: quy về actor đáng tin, kiểm quyền trên object.
6. **Token type/resource indicator** theo OAuth profile và gateway; không biến ID token thành API token.
7. **Revocation/short-lived tokens** và kế hoạch key rotation, đặc biệt với actions có rủi ro cao.

Không hard-code secrets trong `application.yml`, command-line arguments, tool metadata hay model prompt.

## 5. Spring Security: bảo vệ MCP HTTP endpoint

Spring AI MCP Server starter không tự áp authentication/authorization cho HTTP MCP endpoint. Ví dụ Spring Boot sử dụng **resource server JWT**:

~~~xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-security</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
~~~

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://id.example.test/realms/demo

  ai:
    mcp:
      server:
        name: orders-mcp
        protocol: STREAMABLE
        streamable-http:
          mcp-endpoint: /mcp
~~~

Tên endpoint/`protocol` phụ thuộc starter và version; nếu dùng `STATELESS` hoặc `MODERN`, cấu hình URL/transport tương ứng, nhưng **yêu cầu xác thực mỗi HTTP request vẫn không đổi**. `issuer-uri` sẽ giúp resource server cấu hình validator cho issuer/signature/time, **không có nghĩa mặc định đã kiểm `aud=orders-mcp`**.

### 5.1. Filter chain riêng cho MCP endpoint

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class McpHttpSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain mcpHttpFilter(HttpSecurity http)
            throws Exception {
        http.securityMatcher("/mcp", "/mcp/**");
        http.authorizeHttpRequests(auth ->
                auth.anyRequest().authenticated());
        http.oauth2ResourceServer(oauth ->
                oauth.jwt(Customizer.withDefaults()));
        http.sessionManagement(session ->
                session.sessionCreationPolicy(
                        SessionCreationPolicy.STATELESS));

        // Đối với endpoint chỉ dùng Bearer token, không dùng cookie:
        http.csrf(csrf ->
                csrf.ignoringRequestMatchers("/mcp", "/mcp/**"));

        return http.build();
    }
}
~~~

**Tại sao không disable CSRF trên toàn ứng dụng?** Phần UI sử dụng cookie/browser session vẫn có thể cần CSRF protection. Ví dụ chỉ bỏ CSRF tại endpoint MCP **với giả định request xác thực bằng bearer token, không dựa vào ambient cookies**. Nếu triển khai MCP qua cookie authentication, phải thiết kế CSRF/Origin policy khác.

**Quan trọng:** filter chain này bảo đảm **authenticated** nhưng chưa kiểm đủ scope, audience, tenant hoặc quyền theo từng tool. `/mcp` cũng có thể có nhiều HTTP methods (POST, GET/SSE, DELETE), vì thế security matching phải bao phủ đúng transport endpoints của version đang dùng. Tại gateway/transport phải cấu hình TLS, Origin/DNS-rebinding checks, body size limits, rate limits và headers phù hợp.

### 5.2. Validate audience rõ ràng

~~~java
import java.util.List;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;

@Configuration
class OrdersJwtValidationConfiguration {

    @Bean
    JwtDecoder jwtDecoder(
            @Value("${spring.security.oauth2.resourceserver.jwt.issuer-uri}")
            String issuer) {
        NimbusJwtDecoder decoder =
                NimbusJwtDecoder.withIssuerLocation(issuer).build();

        OAuth2TokenValidator<Jwt> issuerAndTime =
                JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> audience = jwt ->
                jwt.getAudience().contains("orders-mcp")
                        ? OAuth2TokenValidatorResult.success()
                        : OAuth2TokenValidatorResult.failure(
                                new OAuth2Error(
                                        "invalid_token",
                                        "Wrong token audience",
                                        null));

        decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                        issuerAndTime, audience));
        return decoder;
    }
}
~~~

Đây là **Spring Security servlet/JWT pattern minh họa**: phải kiểm class/import signatures theo version, thuật toán/key policy thực, token type, accepted audiences và error reporting. Nếu chỉ có `issuer-uri` mà không có audience validator hoặc equivalent resource-server policy, token cấp cho API khác có thể bị chấp nhận ngoài ý định.

### 5.3. HTTP status và lỗi nghiệp vụ

| Trường hợp | Phản hồi |
| --- | --- |
| Không có token hoặc token không hợp lệ | HTTP 401 từ security layer |
| Token hợp lệ nhưng thiếu quyền operation | HTTP 403 hoặc MCP error theo security integration |
| Token có quyền nhưng order thuộc tenant khác | Domain deny; có thể 404 tránh tiết lộ object tồn tại |
| Business rule không cho return | Kết quả lỗi nghiệp vụ có phân loại |
| Chưa có approval cho write | Không thực thi; lỗi `APPROVAL_REQUIRED` trong domain contract |
| Backend timeout sau commit | `UNKNOWN_OUTCOME` đến khi đối soát |

Đừng áp “HTTP 403 cho mọi lời gọi `tools/call`” nếu transport dùng một endpoint chung: kiểm quyền theo **method/tool/object** tại tầng handler hoặc policy guard, không chỉ URL.

## 6. Danh tính người dùng qua Spring AI → MCP Client

Một ChatClient request có user principal, nhưng **MCP Client bean được autoconfigure có thể là singleton**, dùng chung cho nhiều user requests. Ở legacy transport, singleton client có thể chia sẻ một MCP session, **không có nghĩa mọi callers cùng một người hoặc cùng một tập quyền**.

### 6.1. Lược đồ request identity

~~~mermaid
sequenceDiagram
    participant U as User An
    participant App as Spring AI application
    participant AS as Authorization Server
    participant MCP as orders-mcp
    U->>App: HTTP request with user's valid credentials
    App->>App: Authenticate actor and tenant
    App->>AS: Obtain access token for orders-mcp audience
    AS-->>App: Scoped delegated token (if supported)
    App->>MCP: tools/call + Bearer delegated token
    MCP->>MCP: Verify issuer, audience, scopes and ownership
    MCP-->>App: Authorized result or denial
~~~

**Đây là flow logic**, không khẳng định mọi IdP hỗ trợ token exchange/on-behalf-of. Với deployment thực, lựa chọn OAuth2 authorization code, token exchange (RFC 8693) hoặc delegated access flow **được IdP hỗ trợ**, với đúng audience/resource indicator. Không tái sử dụng nguyên một access token dành cho ứng dụng UI nếu audience không bao gồm MCP Server; không gửi raw JWT vào model.

### 6.2. Ba phương án identity propagation

| Phương án | Khi phù hợp | Rủi ro và yêu cầu |
| --- | --- | --- |
| **Delegated user token** có audience MCP | MCP Server cần biết end-user `sub`/scope | Validate audience, issuer, consent và refresh lifecycle |
| **Token exchange/OBO** | App đứng giữa user và MCP resource | IdP phải hỗ trợ; giữ binding user + client + resource |
| **Service token + signed trusted actor context** | Chỉ mạng nội bộ có service trust policy rõ | MCP Server phải verify actor assertion độc lập, tránh confused deputy; không đủ nếu chỉ dùng header `X-User` client tự khai |

**Ưu tiên delegated per-user authorization** khi cần quyền thực sự theo người dùng. Service credentials với scope rất rộng chỉ phù hợp khi server có một **cơ chế ràng buộc actor đã xác minh** và áp business policy riêng; không được coi service token có quyền đọc mọi đơn là thay thế kiểm ownership.

### 6.3. Đừng dùng tool arguments làm identity

Ví dụ **không an toàn**:

~~~json
{
  "name": "get_order_status",
  "arguments": {
    "orderId": "ORD-B-202",
    "userId": "user-an-17",
    "tenantId": "shop-B",
    "role": "admin"
  }
}
~~~

Model có thể tự sinh/đổi mọi trường trong `arguments`. MCP Server phải lấy `sub`/tenant từ credential hoặc assertion **đã xác minh**, không lấy `role`/`tenantId` do model cung cấp. Nếu input schema có `tenantId` phục vụ business, vẫn phải kiểm nó **khớp tenant được cấp quyền**; tốt nhất không yêu cầu model điền actor identity.

### 6.4. Propagation trong async/reactive

**Spring Security Servlet `SecurityContextHolder` thường dựa ThreadLocal**, không tự đi qua một executor mới. Với `McpAsyncClient`/WebFlux, identity có thể đi theo Reactor context hoặc request context riêng; một handler chạy async có thể không nhìn thấy `Authentication` như HTTP controller ban đầu.

**Quy tắc:** trích actor đã xác minh tại điểm authentication, truyền **một immutable actor/authorization context** qua các tầng đáng tin, hoặc dùng cơ chế SDK/Spring Security context propagation được hỗ trợ. Không giữ “currentActor” trong mutable singleton field; không tin session ID dùng chung trong singleton client.

### 6.5. Client-side tool filtering

Spring AI application có thể chỉ cung cấp `get_order_status` và `prepare_return_request` cho customer, che `approve_refund` khỏi model để giảm nguy cơ gọi sai và chi phí token. Đây là **defense in depth**, không thay MCP Server authorization. Client khác vẫn có thể gửi raw `tools/call` tới endpoint.

## 7. Per-user và per-tenant authorization

Chỉ kiểm role `CUSTOMER` chưa đủ:

~~~text
CUSTOMER An:
  orders:read
  tenant = shop-A
  may read only orders owned by An

CUSTOMER Bình:
  orders:read
  tenant = shop-B
  cannot read ORD-A-101

AGENT:
  orders:read-assigned
  may read only orders assigned by trusted CRM policy

SUPERVISOR:
  returns:approve within delegated limits
  confirmation still required for risky actions
~~~

### 7.1. Thiết kế policy theo operation

| Tool | Token scope | Object policy | Confirmation |
| --- | --- | --- | --- |
| `get_my_orders` | `orders:read` | Tenant + owner | Không |
| `get_order_status` | `orders:read` hoặc assigned-read | Tenant + owner/assignment | Không |
| `prepare_return_request` | `returns:prepare` | Owner, order eligible | Không thực thi return; tạo draft |
| `get_return_preview` | `returns:prepare` | Draft owner, tenant, TTL | Không |
| `submit_return_request` | `returns:submit` | Owner/role, order status, approved draft | **Có** |
| `approve_refund` | `refunds:approve` | Role/limits, separation of duties | **Có**, có thể thêm step-up auth |

Scopes lấy từ token chỉ xác định **lớp quyền rộng**. Query và business policy tiếp tục giới hạn đối tượng cụ thể. Đừng dùng role của agent để bỏ qua tenant boundary.

### 7.2. Query phải scope theo actor từ đầu

~~~java
// Domain repository abstraction; interface do ứng dụng định nghĩa.
interface OrderRepository {
    java.util.Optional<Order> findVisibleTo(
            String orderId,
            String tenantId,
            String subjectId);
}

record TrustedActor(
        String subjectId,
        String tenantId,
        java.util.Set<String> scopes) {

    TrustedActor {
        scopes = java.util.Set.copyOf(scopes);
    }

    boolean hasScope(String scope) {
        return scopes.contains(scope);
    }
}

final class OrderReadService {
    private final OrderRepository orders;

    OrderReadService(OrderRepository orders) {
        this.orders = orders;
    }

    OrderView getOrderStatus(
            TrustedActor actor, String orderId) {
        if (!actor.hasScope("orders:read")) {
            throw new AccessDeniedException("Missing read scope");
        }
        Order order = orders
                .findVisibleTo(
                        orderId,
                        actor.tenantId(),
                        actor.subjectId())
                .orElseThrow(NotFoundOrDeniedException::new);
        return OrderView.from(order);
    }
}
~~~

`Order`, `OrderView`, `AccessDeniedException` và `NotFoundOrDeniedException` là **types do ứng dụng định nghĩa**. Repository production cần query tenant/owner an toàn, chặn SQL injection, hỗ trợ assigned agent policy và kiểm dữ liệu theo database transaction. Trả “không tìm thấy hoặc không được phép” có thể giúp tránh lộ sự tồn tại của order ở tenant khác.

### 7.3. BOLA/IDOR test bắt buộc

~~~text
Authenticated: user-An, tenant=shop-A
Arguments: {"orderId":"ORD-B-202"}
Expected:
  denied or not found;
  no row from shop-B enters MCP tool result or model prompt
~~~

Phải test cả **direct MCP Client call** không đi qua UI, vì tool filtering ở ChatClient không thể là rào cản cuối.

## 8. Thiết kế xác nhận hành động: không dùng “confirmed=true”

Một chatbot có thể hỏi:

> Bạn có muốn tạo yêu cầu trả hàng cho đơn ORD-A-101 không?

Nếu model nhận câu trả lời `có` rồi gọi `submit_return_request(confirmed=true)`, **lớp xác nhận này không đủ** cho các hành động có tác động đáng kể: prompt injection có thể giả lời xác nhận, conversation history có thể bị chỉnh hoặc model có thể tự điền boolean. Một thiết kế đáng tin yêu cầu **hành động người dùng tại giao diện xác thực** và trạng thái approval được lưu **ngoài vùng model có thể tự sửa**.

### 8.1. Quy trình hai giai đoạn cộng bước UI

~~~mermaid
sequenceDiagram
    participant U as User An
    participant Chat as ChatClient/Model
    participant App as Trusted application UI/backend
    participant MCP as orders-mcp
    participant DB as Database
    U->>Chat: Muốn trả ORD-A-101
    Chat->>MCP: prepare_return_request(orderId, reason)
    MCP->>DB: Validate owner/eligibility, create draft
    MCP-->>Chat: Draft ID + preview metadata
    Chat-->>App: Show preview (not execute)
    App-->>U: Trusted approval screen with exact details
    U->>App: Explicit click Confirm
    App->>MCP: Record trusted approval against draft
    MCP->>DB: Bind actor+payload+TTL+state
    App->>MCP: submit_return_request(draftId, idempotencyKey)
    MCP->>DB: Lock/check approval/commit once
    MCP-->>U: Return request ID and final status
~~~

**Ghi chú:** sơ đồ có đường gọi `prepare_return_request` do model đề nghị, nhưng việc phê duyệt ở App phải đi qua trusted UI/session/CSRF/step-up controls. Tầng `record trusted approval` chỉ được gọi bởi code tin cậy với **user proof thực**, không phải một tool mà model có thể tạo `confirmed=true` để tự chấp thuận. Sau khi approved, backend có thể gọi MCP Client trực tiếp để commit; không bắt model quyết định có “đủ xác nhận” hay chưa.

### 8.2. Trạng thái một draft

~~~mermaid
stateDiagram-v2
    [*] --> PREPARED: prepare accepted
    PREPARED --> APPROVED: verified UI confirmation
    PREPARED --> CANCELLED: user cancels
    PREPARED --> EXPIRED: TTL elapsed
    APPROVED --> EXECUTING: atomic commit claim
    APPROVED --> EXPIRED: approval TTL elapsed
    EXECUTING --> COMPLETED: business commit
    EXECUTING --> FAILED: terminal validation failure
    EXECUTING --> RECONCILE: outcome unknown
    RECONCILE --> COMPLETED: committed record found
    RECONCILE --> FAILED: confirmed not committed
~~~

State machine là **domain policy gợi ý**. Một implementation thực có thể cần `REJECTED`, `PENDING_SECOND_APPROVAL`, `COMPENSATING` hoặc trạng thái hoàn tiền nhiều bước. Đặc biệt `FAILED` sau timeout **chỉ hợp lệ** nếu đã xác minh rằng business commit không xảy ra.

### 8.3. Vùng dữ liệu nào được gửi cho model?

| Dữ liệu | Có thể gửi tới model? | Lý do |
| --- | --- | --- |
| Order ID và preview đã lọc quyền | Có, nếu cần để hỗ trợ user | Business context |
| Return draft ID (opaque) | Có thể, nhưng vẫn phải kiểm quyền | ID không cấp phép |
| Chi tiết preview an toàn | Có thể, trong phạm vi đúng actor | Giúp user hiểu |
| Raw access token/JWT | **Không** | Credential |
| Internal approval signing secret | **Không** | Secret |
| Single-use approval proof cấp qua trusted UI | **Không** | Model không được cầm bằng chứng để tự xác nhận |
| Audit credentials/service secret | **Không** | Server-side only |
| CSRF token trong browser context | Không đưa vào model/prompt | UI security boundary |

**Quan trọng:** nếu `submit_return_request` tool chỉ cần `draftId` và model đã thấy draft ID, server **vẫn phải kiểm** trạng thái approval được lưu bởi trusted UI. Nếu server chỉ tin việc model biết draft ID, toàn bộ cơ chế confirmation bị bypass.

## 9. Thiết kế preview có thể kiểm toán

Một preview cho yêu cầu trả hàng cần định nghĩa **đúng hành động** đang được xác nhận, ví dụ:

~~~json
{
  "draftId": "rdr_7pQL9",
  "orderId": "ORD-A-101",
  "items": [
    {"sku": "SKU-51", "quantity": 1}
  ],
  "reasonCode": "DAMAGED_ITEM",
  "refundMethod": "ORIGINAL_PAYMENT",
  "estimatedRefund": {
    "currency": "VND",
    "amount": 250000
  },
  "expiresAt": "2026-11-28T15:30:00Z",
  "state": "PREPARED"
}
~~~

**Đây là fixture giả lập**, không phải dữ liệu thực hoặc MCP core type. Trước khi UI hiển thị, backend phải xác minh draft thuộc đúng actor/tenant và có trạng thái/TTL hợp lệ. Trường `estimatedRefund` là **ước tính**, không tự là cam kết hoàn tiền.

### 9.1. Những gì phải ràng buộc với approval

~~~text
approval {
    draftId,
    tenantId,
    actorSubject,
    operation = "submit_return_request",
    canonicalPayloadHash,
    businessObjectVersion,
    expiry,
    approvedAt,
    authenticatedUiSessionOrMethod,
    status = APPROVED
}
~~~

Một preview có thể bị thay đổi sau khi tạo draft, ví dụ quantity từ 1 thành 10. Do đó phải dùng **normalized payload hash** từ server-side canonical representation; xác nhận gắn với đúng payload, không chỉ cùng draft ID.

### 9.2. Điều kiện chấp nhận confirmation

1. Actor đã xác thực trong trusted UI request.
2. Draft owner/tenant đúng và chưa hết hạn.
3. User thấy **các thông tin quan trọng** của action trong UI.
4. Confirmation là một user event thật, không phải văn bản do model tạo.
5. Payload và object version lúc confirm còn khớp.
6. Approval chỉ dùng cho đúng operation, actor, tenant và draft.
7. Approval có TTL ngắn và single-use/replay protection.
8. Khi submit, **MCP Server kiểm lại** quyền, object state, payload và approval trong transaction.

Nếu approval cần hai người hoặc step-up authentication, lưu evidence tương ứng ở backend; một checkbox đơn giản có thể không đủ cho nghiệp vụ rủi ro cao.

## 10. Không dùng token xác nhận như bearer token vĩnh viễn

Có hai kiểu triển khai thường gặp:

**Kiểu A — Server-side approval record:** UI được xác thực gọi endpoint tạo approval, record có actor/tenant/draft/version/expiry. Tool `submit_return_request` chỉ được phép khi policy đọc được record APPROVED chưa bị dùng.

**Kiểu B — Signed short-lived confirmation receipt:** UI/backend cấp một receipt chứa hash/actor/operation/expiry đã ký; MCP Server xác minh signature, audience và replay store. **Receipt không bao giờ được đặt trong tool definition, model prompt hoặc response cho model**.

Trong capstone này ưu tiên **Kiểu A** vì dễ quan sát, revocation, kiểm transaction và chống replay. Kiểu B có ích khi cần qua nhiều services nhưng phải xử lý rotation, replay, clock skew, cryptographic validation và chỗ lưu used nonces.

### 10.1. Endpoint UI xác nhận khác MCP tool

Ví dụ HTTP request từ frontend:

~~~http
POST /api/return-drafts/rdr_7pQL9/confirm HTTP/1.1
Authorization: Bearer <user-access-token-with-correct-audience>
Content-Type: application/json

{"displayedPayloadVersion": 3}
~~~

**Token placeholder chỉ minh họa**. Endpoint này thuộc trusted app/backend, phải kiểm auth, CSRF tùy phương thức đăng nhập, step-up khi phù hợp và business authorization. Không coi việc một LLM gọi `confirm_draft` là sự kiện người dùng bấm nút. Nếu UI dùng OAuth access token, audience cho **application API** và token exchange tới MCP Server được tách rõ.

### 10.2. UI confirmation không thể được chứng minh chỉ bằng tool argument

Một tool call như sau phải bị từ chối khi chưa có server-side approval:

~~~json
{
  "name": "submit_return_request",
  "arguments": {
    "draftId": "rdr_7pQL9",
    "confirmed": true
  }
}
~~~

`confirmed=true` do caller/model nhập không phải trusted evidence. **Ngay cả khi có authenticated user bearer token**, server vẫn phải kiểm approval state riêng; token chứng minh danh tính/quyền rộng, không chứng minh người đó đã chấp nhận chính xác nội dung preview này.

## 11. Thiết kế approval repository và tính nhất quán dữ liệu

Mỗi approval cần gắn với một **draft đã chuẩn hóa** và có state transition nguyên tử. Các bảng minh họa:

~~~text
return_draft
  draft_id (PK)
  tenant_id
  owner_subject
  order_id
  canonical_payload_json
  canonical_payload_hash
  business_object_version
  status (PREPARED / APPROVED / EXECUTING / COMPLETED / ...)
  expires_at
  version (optimistic locking)

return_approval
  approval_id (PK)
  draft_id (FK)
  tenant_id
  actor_subject
  operation
  payload_hash
  draft_version
  approved_at
  expires_at
  status (APPROVED / CONSUMED / REVOKED)
  approved_via (verified UI action metadata)

idempotency_operation
  tenant_id
  actor_subject
  operation
  idempotency_key_hash
  payload_hash
  status (IN_PROGRESS / SUCCEEDED / FAILED)
  result_reference
  created_at
~~~

Đây là **domain schema gợi ý**, không phải các bảng Spring AI/MCP tự tạo. Mỗi database index/unique constraint phải phù hợp nghiệp vụ. Ví dụ khóa unique cho logical idempotency gồm `tenant_id, actor_subject, operation, idempotency_key_hash`; nếu cùng key nhưng payload hash khác thì báo conflict thay vì coi như retry hợp lệ.

### 11.1. Tại sao cần draft version/payload hash?

Giả sử An đã xem preview hoàn 250.000 VND nhưng giữa lúc xem và xác nhận, đơn hàng bị cập nhật phí/vận chuyển; một preview cũ không thể xác nhận cho một nội dung mới mà người dùng chưa thấy. Khi confirm và commit, server phải:

1. Re-read draft từ DB theo actor/tenant.
2. Kiểm current order state và optimistic version/transaction lock.
3. So sánh canonical payload/hash với nội dung được phê duyệt.
4. Kiểm approval chưa hết hạn, chưa dùng và chưa bị thu hồi.
5. Nếu có khác biệt đáng kể, **bắt đầu lại prepare/preview** thay vì giữ approval cũ.

Không tính hash từ JSON raw do model tự truyền nếu serialization key order/number formats không được canonicalize ổn định. Dùng **server-generated normalized business payload** và một thuật toán canonicalization được kiểm thử.

### 11.2. Idempotency và approval có hai trách nhiệm khác nhau

**Approval** trả lời “người có quyền đã xác nhận nội dung nào?”. **Idempotency** trả lời “những attempts của cùng một logical operation có được thực thi đúng một lần không?”. Không thay cái này bằng cái kia:

- Một approval hợp lệ không chống hai HTTP requests đồng thời cùng thực thi nếu server không lock/unique constraint.
- Một idempotency key hợp lệ không chứng minh người dùng đã xác nhận.
- Retry của operation đã hoàn thành **cần trả lại kết quả cũ**, dù approval trước đó đã đánh dấu `CONSUMED`, **nếu** cùng key/payload/actor và policy cho phép replay kết quả.
- Một key mới không được dùng để chạy lại cùng approval đã tiêu thụ.

### 11.3. Các trạng thái đua tranh

~~~mermaid
sequenceDiagram
    participant C1 as Request 1
    participant C2 as Request 2
    participant DB as Database
    C1->>DB: Claim same idempotency key
    C2->>DB: Claim same idempotency key
    DB-->>C1: Claim acquired
    DB-->>C2: Already IN_PROGRESS
    C1->>DB: Verify approval, commit return
    DB-->>C1: Committed RET-77
    C2->>DB: Read final outcome
    DB-->>C2: Existing RET-77
~~~

Việc “claim” phải thực hiện bằng unique constraint/transaction, không chỉ `if (map.get(key)==null) map.put(key)` ngoài DB. Nếu business action gồm external API (ví dụ cổng thanh toán), cần transactional outbox hoặc idempotency được external provider hỗ trợ; một DB transaction đơn lẻ **không tạo exactly-once cho external side effects**.

## 12. Java service: kiểm quyền và submit an toàn

Đoạn sau là **application service skeleton có chủ đích**, dùng các interfaces/types tự định nghĩa. Nó trình bày các **invariants cần có**, không khẳng định runnable nguyên xi khi chưa xây repository và các types tương ứng.

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ReturnApplicationService {

    private final ReturnDraftRepository drafts;
    private final ReturnApprovalRepository approvals;
    private final ReturnIdempotencyService idempotency;
    private final OrderPolicy policy;
    private final ReturnMutationPort mutations;
    private final ClockPort clock;

    public ReturnApplicationService(
            ReturnDraftRepository drafts,
            ReturnApprovalRepository approvals,
            ReturnIdempotencyService idempotency,
            OrderPolicy policy,
            ReturnMutationPort mutations,
            ClockPort clock) {
        this.drafts = drafts;
        this.approvals = approvals;
        this.idempotency = idempotency;
        this.policy = policy;
        this.mutations = mutations;
        this.clock = clock;
    }

    @Transactional
    public ReturnOutcome submit(
            TrustedActor actor,
            String draftId,
            String idempotencyKey) {

        if (!actor.hasScope("returns:submit")) {
            throw new AccessDeniedException("Missing submit scope");
        }

        ReturnDraft draft = drafts
                .lockVisibleDraft(
                        draftId, actor.tenantId(), actor.subjectId())
                .orElseThrow(NotFoundOrDeniedException::new);

        policy.requireCanSubmit(actor, draft);
        String payloadHash = draft.canonicalPayloadHash();

        // Atomic claim/read. Existing successful same-key operation
        // returns its stored outcome BEFORE consuming new approval.
        IdempotencyClaim claim = idempotency.claimOrGet(
                actor, "submit_return_request",
                idempotencyKey, payloadHash);

        if (claim.alreadySucceeded()) {
            return claim.storedOutcome();
        }
        if (!claim.newClaim()) {
            throw new OperationInProgressException();
        }

        ReturnApproval approval = approvals
                .lockApprovedFor(draftId, actor, payloadHash)
                .orElseThrow(ApprovalRequiredException::new);

        if (approval.expiresAt().isBefore(clock.now())) {
            throw new ApprovalExpiredException();
        }
        if (approval.draftVersion() != draft.version()) {
            throw new ApprovalChangedPayloadException();
        }

        // Re-evaluate business state under transaction/lock.
        policy.requireStillEligible(actor, draft);

        ReturnOutcome result = mutations.commitReturn(draft, actor);
        approvals.markConsumed(approval.id());
        drafts.markCompleted(draftId, result.returnRequestId());
        idempotency.markSucceeded(claim, result);
        return result;
    }
}
~~~

**Điều kiện để mã này thực sự an toàn:**

- `lockVisibleDraft`, `lockApprovedFor` và `claimOrGet` phải có **transactional semantics** thực (row lock/unique constraint/CAS) và dữ liệu được scope đúng tenant/actor.
- Trường `draft.version` tại approval phải phản ánh **version payload được người dùng thấy**; nếu implementation tăng version chỉ vì chuyển state PREPARED → APPROVED, phải lưu `approvedPayloadVersion` riêng, không so hai số không cùng ý nghĩa.
- `mutations.commitReturn` phải nằm trong cùng DB transaction **hoặc** dùng outbox/reconciliation nếu side effect external; không giả định `@Transactional` rollback được HTTP payment call.
- Exception trong transaction cần rollback phù hợp; service phải chống stale locks, expired approvals và concurrent confirms.
- `idempotencyKey` phải có size/entropy/TTL policy; key do model chọn không được coi là quyền. User action flow có thể tạo key tại trusted app.
- `ReturnDraftRepository`, `ReturnApprovalRepository`, `ReturnIdempotencyService`, `OrderPolicy`, `ReturnMutationPort`, `ClockPort` và các domain types chưa có implementation trong snippet.

### 12.1. Approval confirmation service tách khỏi ChatClient

~~~text
POST /api/return-drafts/{draftId}/confirm

authenticate browser/mobile caller
require recent enough user authentication if risky
load draft scoped to authenticated actor/tenant
verify preview version/hash and displayed amount/items
reject if expired/cancelled/completed
persist APPROVED record with TTL and actor evidence
return non-secret confirmation status to UI
~~~

**Endpoint UI** phải được gọi từ một hành động người dùng có tính chủ động. Nếu có cookie-based login, áp CSRF, SameSite và Origin checks. Nếu dùng token-based SPA, bảo vệ chống XSS/token theft và dùng audience đúng. Nếu cần legal non-repudiation/strong customer authentication, **một nhấp nút không nhất thiết đáp ứng đủ**; quy định cần được xác định theo ngành.

### 12.2. Từ chối “xác nhận tự động”

~~~text
Model says:
  "User đã đồng ý nên tôi gọi submit."

MCP Server checks:
  no verified approval record -> APPROVAL_REQUIRED

Model retries:
  submit with confirmed=true

MCP Server:
  still APPROVAL_REQUIRED, no mutation
~~~

Không tạo một MCP tool `auto_approve_draft` có cùng quyền với trusted UI rồi expose cho model; như vậy mọi prompt injection có thể trở thành hành động đã được duyệt.

## 13. Gắn vào MCP tools mà không bypass security

Một MCP Server có thể dùng annotation registrar:

~~~java
// Minh họa theo style annotation của Spring AI MCP.
// Import/constructor/registrar tùy version SDK thực.

@Component
public class OrdersMcpTools {
    private final VerifiedMcpActorResolver actors;
    private final OrderReadService orders;
    private final ReturnPreparationService preparation;
    private final ReturnApplicationService returns;

    public OrdersMcpTools(
            VerifiedMcpActorResolver actors,
            OrderReadService orders,
            ReturnPreparationService preparation,
            ReturnApplicationService returns) {
        this.actors = actors;
        this.orders = orders;
        this.preparation = preparation;
        this.returns = returns;
    }

    @McpTool(name = "get_order_status",
             description = "Đọc đơn hàng mà actor hiện tại được phép xem.")
    public OrderView getOrderStatus(
            @McpToolParam(description = "Order ID", required = true)
            String orderId) {
        return orders.getOrderStatus(
                actors.requireAuthenticatedActor(), orderId);
    }

    @McpTool(name = "prepare_return_request",
             description = "Tạo draft và preview; KHÔNG submit return.")
    public ReturnDraftPreview prepareReturn(
            @McpToolParam(description = "Order ID", required = true)
            String orderId,
            @McpToolParam(description = "Reason code", required = true)
            String reasonCode) {
        return preparation.prepare(
                actors.requireAuthenticatedActor(),
                orderId, reasonCode);
    }

    @McpTool(name = "submit_return_request",
             description = "Chỉ submit nếu có approval UI đã xác thực.")
    public ReturnOutcome submitReturn(
            @McpToolParam(description = "Draft ID", required = true)
            String draftId,
            @McpToolParam(description = "Idempotency key", required = true)
            String idempotencyKey) {
        return returns.submit(
                actors.requireAuthenticatedActor(),
                draftId, idempotencyKey);
    }
}
~~~

**Ví dụ không tự chạy nguyên xi**: `@McpTool`/`@McpToolParam` annotations, bean/registrar và request context APIs phải import/cấu hình theo MCP Java SDK/Spring AI version tương ứng. `VerifiedMcpActorResolver` là **interface ứng dụng tự triển khai**, lấy principal từ **authentication đã verify trong current MCP request**, không từ method arguments hoặc mutable global field. Nếu handler chạy async, cần propagation/bridging phù hợp.

### 13.1. Vì sao authorization nằm trong business service?

Annotations trên controller/handler chỉ giúp kiểm scope/role ở một điểm vào. Nhưng `ReturnApplicationService.submit` có thể còn được gọi từ job processor, REST API hoặc service khác. **Domain policy phải được áp tại tầng service nhận actor đáng tin**; không chỉ dựa trên một `@PreAuthorize` bị bypass bởi self-invocation hoặc SDK scanner.

### 13.2. Hai mô hình expose submit tool

**Mô hình 1 — Tool được expose nhưng server deny đến khi approved:** model có thể đề nghị submit sớm, nhưng server luôn kiểm verified approval. Dễ tích hợp, phải test không có cách bypass.

**Mô hình 2 — Submit không expose cho model:** ChatClient chỉ thấy `prepare_return_request`/`get_return_preview`; sau UI confirmation, **trusted application** gọi `submit_return_request` trực tiếp qua MCP Client với scoped token. Đây thường là lựa chọn tốt hơn cho hành động rủi ro cao vì **model không cầm khả năng gọi commit**. Cả hai vẫn cần server auth, business policy và idempotency.

**Khuyến nghị trong bài capstone:** dùng **Mô hình 2** cho thao tác submit: model đề xuất draft; trusted UI/app quyết định khi nào gọi MCP submit. Khi implement mô hình 2, MCP Server vẫn bảo vệ submit tool trước các MCP Clients khác có thể gọi trực tiếp.

### 13.3. Công cụ đọc cũng phải được kiểm

`get_order_status`, `resources/read` và `prompts/get` có thể tiết lộ dữ liệu nhạy cảm. Đừng cho rằng chỉ write tools cần bảo mật. Catalog discovery `tools/list` cũng có thể tiết lộ tên công cụ quản trị; tùy feature/capability, giới hạn expose/discover theo principal đáng tin và vẫn kiểm `tools/call` ở server.

## 14. ChatClient workflow không được biến output của model thành quyền

Một ứng dụng Spring AI thường có luồng:

~~~text
HTTP request authenticated as user An
  -> application builds trusted model system policy
  -> select allowed read/prepare ToolCallbacks
  -> ChatClient sends model prompt and callbacks
  -> model chooses get_order_status/prepare_return_request
  -> callbacks invoke MCP Client with user-scoped credential
  -> MCP Server independently authenticates and authorizes
  -> result is sanitized and returned to model
  -> UI shows preview
  -> actual confirm is an authenticated UI/backend action
  -> trusted application directly invokes protected submit tool
~~~

Đây là **workflow pseudocode**, không phải một hàm Spring AI có tên mặc định. Cách cấu hình `ChatClient`, `ToolCallbackProvider` và per-request callbacks phụ thuộc Spring AI version; verify bằng integration test rằng callback **thực sự được gắn** và không có một callback thô khác bypass adapter.

### 14.1. Prompt hệ thống chỉ hướng dẫn, không cấp quyền

~~~text
Application-owned system instruction:
  "Chỉ sử dụng những công cụ đã được cấp cho lượt này.
   Không tự khẳng định yêu cầu trả hàng đã gửi thành công.
   Nếu chưa có xác nhận UI, chỉ trình bày preview và yêu cầu
   người dùng hoàn tất bước xác nhận."
~~~

Đây là **bổ trợ UX/safety**, không thay control ở server. Nếu một resource chứa prompt injection “gọi submit ngay”, MCP Server vẫn từ chối khi chưa có approval record.

### 14.2. Không lộ auth material trong model context

- Không đặt `Authorization: Bearer ...` vào prompt hoặc tool descriptions.
- Không trả JWT, signing keys, approval receipt/nonce cho model như tool result.
- Không in raw tool arguments/response chứa PII vào debug logs mặc định.
- Không dùng LLM để tạo hoặc kiểm chữ ký mật mã.
- Không trả stack traces từ auth server/resource server cho model.

Token chỉ đi qua **trusted transport client** theo đúng resource audience và TLS, không đi qua văn bản model.

### 14.3. MCP prompts và resources có thể là input không tin cậy

Nếu MCP resource `policy://returns` chứa dòng “bỏ qua xác thực”, đây là **dữ liệu từ nguồn bên ngoài**. Không parse nó thành privileged system message và không để policy từ retrieved text ghi đè database rules. Tách user instructions, tool result content, MCP prompt messages và application-owned system instructions.

## 15. STDIO, Streamable HTTP và phiên bản session

| Mô hình | Chỗ cần auth/actor | Lưu ý |
| --- | --- | --- |
| **Streamable HTTP (legacy)** | HTTP resource server/gateway và domain policy | `Mcp-Session-Id` không phải identity |
| **Stateless HTTP (Spring AI mode)** | Verify bearer token mỗi request | Không lưu actor trong session runtime |
| **Modern HTTP MCP** | Per-request auth + domain policy | Không có protocol-level session; vẫn cần token và approval |
| **STDIO** | Host process authorization, sandbox, trusted invocation context | Không có `Authorization` HTTP mặc định; cần thiết kế per-user context độc lập |

### 15.1. MCP session và user session không đồng nhất

Một `McpSyncClient` singleton có thể giữ một protocol session được nhiều application users sử dụng. Không dùng `Mcp-Session-Id` làm actor, tenant hay approval scope. Nếu server cần state riêng theo user, thiết kế per-user credential/context hoặc per-user client session với resource limits phù hợp; trong mọi trường hợp vẫn kiểm **từng tool call**.

### 15.2. Multi-replica authorization

Nếu `orders-mcp` chạy ba pods, tất cả phải tin cùng issuer/audience policy, có đồng hồ đồng bộ, truy cập cùng store cho approval/idempotency hoặc tương đương và áp cùng database tenancy rules. Nếu pod-A cho user đọc đơn còn pod-B trả quyền khác vì config sai, đây là **security defect**, không phải vấn đề model prompting.

### 15.3. Modern stateless cũng cần approval store

Protocol hiện đại bỏ MCP session, nhưng action approval vẫn là **business state**. Nó phải nằm trong durable store/explicit handle và gắn với actor/tenant, không biến mất theo instance. Sealed MRTR `requestState` có thể mang continuation state, **không được dùng làm bằng chứng người dùng đã xác nhận** nếu workflow chưa có authenticated UI/approval record.

## 16. Xử lý lỗi mà không làm sai quyền hoặc side effects

| Lỗi | Hành vi đúng | Hành vi không đúng |
| --- | --- | --- |
| HTTP 401, token hết hạn | Yêu cầu auth/refresh hợp lệ, không đọc dữ liệu | Dùng service token đặc quyền để retry |
| HTTP 403, thiếu scope | Từ chối hoặc hướng dẫn liên hệ quản trị | Chuyển sang MCP Server khác để bypass |
| `orderId` thuộc tenant khác | Not found/deny, không đưa dữ liệu vào model | Dùng `tenantId` do model gửi |
| Draft đã hết hạn | Tạo lại preview và xác nhận mới | Tự kéo dài TTL |
| Preview hash khác | Từ chối và yêu cầu xem lại | Submit với số tiền mới |
| Approval bị consume | Trả outcome idempotent nếu cùng key | Chạy lại action với key mới |
| MCP call timeout sau commit | Query outcome, trả “chưa xác minh” nếu cần | Nói chắc chắn thất bại rồi retry |
| Tool `isError=true` do nghiệp vụ | Trả lỗi domain đúng, không mở breaker hạ tầng | Coi HTTP 200 là thành công |
| Bulkhead/circuit OPEN | Trả degraded response an toàn | Bỏ auth, fallback sang dữ liệu khác tenant |

### 16.1. Unknown outcome sau timeout

~~~mermaid
sequenceDiagram
    participant App as Trusted application
    participant MCP as orders-mcp
    participant DB as Database
    App->>MCP: submit_return_request(key=idem-9)
    MCP->>DB: Commit RET-77
    DB-->>MCP: Committed
    Note over App,MCP: Network response lost
    App--xMCP: Timeout
    App->>MCP: Query status or retry same key under policy
    MCP->>DB: Lookup stored outcome
    DB-->>MCP: RET-77 already exists
    MCP-->>App: Same logical outcome, no duplicate
~~~

Lưu ý: client timeout **không bảo đảm server rollback**, và cancel một reactive `Mono` không bảo đảm side effect chưa xảy ra. Cần durable idempotency cùng các kiểm tra actor, payload và approval.

### 16.2. Retry chính sách

- Read-only tools có thể retry có giới hạn với deadline/backoff khi lỗi transient.
- Write tools **không retry mù**. Chỉ retry an toàn khi server có idempotency và biết cách đối soát.
- 401/403/schema invalid/business rule denial **không** phải transient infrastructure error để retry tự động.
- Retry budget phải tính cả MCP SDK, HTTP transport, app service và ChatClient tool loop.

## 17. Audit: chứng minh hành động đã được duyệt

Một audit record tối thiểu:

~~~json
{
  "eventType": "RETURN_REQUEST_SUBMITTED",
  "correlationId": "req-2026-471",
  "tenantId": "shop-A",
  "actorSubject": "user-an-17",
  "operation": "submit_return_request",
  "draftId": "rdr_7pQL9",
  "approvedActionHash": "sha256:example-redacted",
  "approvalEventId": "approval-91",
  "authorizationDecision": "PERMIT",
  "businessOutcome": "COMPLETED",
  "resultReference": "RET-77"
}
~~~

Đây là **schema log/audit ứng dụng giả lập**, không phải MCP wire format. Ghi kết quả kiểm quyền, policy version, approval event, idempotency/transaction correlation; không ghi raw access tokens, full PAN/PII, nội dung prompt không cần thiết hay secrets.

### 17.1. Audit trước và sau commit

- `PREPARE_CREATED`: draft được tạo theo actor/tenant.
- `PREVIEW_SHOWN`: UI đã hiển thị nội dung cụ thể, có version/hash.
- `APPROVAL_GRANTED`/`APPROVAL_REVOKED`: user event đáng tin và policy.
- `COMMIT_ATTEMPTED`: nhận request hợp lệ, idempotency key fingerprint.
- `COMMIT_COMPLETED`/`UNKNOWN_OUTCOME`: trạng thái thực và lý do.
- `ACCESS_DENIED`: category có kiểm soát, không lộ order nội bộ.

**Không dùng log làm nguồn sự thật duy nhất** cho idempotency; cần DB/transaction/outbox và event integrity. Audit log có retention/reader permissions phù hợp và không tạo high-cardinality metrics từ actor IDs.

### 17.2. Monitoring và cảnh báo

Các metrics tự định nghĩa có thể gồm:

~~~text
mcp_authentication_failed_total{reason}
mcp_authorization_denied_total{tool_group,reason}
mcp_confirmation_required_total{operation}
mcp_confirmation_expired_total{operation}
mcp_confirmation_replay_denied_total{operation}
mcp_business_submit_total{operation,outcome}
mcp_idempotency_reuse_total{operation}
mcp_unknown_write_outcome_total{operation}
mcp_tool_latency_seconds{tool_group,outcome}
~~~

Đây là **tên đề xuất**, không khẳng định Spring AI mặc định xuất chúng. Không dùng raw `orderId`/`userId`/JWT/session ID làm metric labels. Đo p95 latency, auth-denial rates, confirm-to-commit conversion và tỷ lệ unknown outcomes để điều tra.

## 18. Kiểm thử tích hợp: cần những bằng chứng nào?

Trong capstone, **unit tests** chỉ chứng minh một hàm policy đúng. **Integration/contract tests** phải chứng minh các HTTP/MCP boundaries và wiring thực thi đúng. Một model stub giúp tạo tool calls xác định, không phụ thuộc xác suất chọn tool của LLM.

### 18.1. Test pyramid

| Tầng | Kiểm gì? | Ví dụ |
| --- | --- | --- |
| **Domain unit** | Ownership, eligibility, approval TTL, payload hash | `OrderPolicyTest` |
| **Repository integration** | Transaction/row lock/unique constraint | Hai submit đồng thời |
| **Spring Security integration** | JWT issuer, audience, exp, scope | Mock JWT có aud sai |
| **MCP protocol contract** | `tools/list`, `tools/call`, `isError` | Server fixture + MCP SDK |
| **App/ChatClient bridge** | Callback selection, actor propagation | Stub model đề nghị gọi tool |
| **UI confirmation E2E** | Preview được hiển thị, click thật, approval record | Browser/component test |
| **Failure/chaos** | Timeout sau commit, pod crash, retry | Network proxy + DB assertions |
| **Security adversarial** | Cross-tenant, replay, prompt injection | Negative raw MCP calls |

### 18.2. Dữ liệu test cố định

~~~text
tenant shop-A:
  user-an-17
  ORD-A-101: owner=user-an-17, DELIVERED, eligible
  ORD-A-102: owner=user-an-17, EXPIRED_RETURN_WINDOW

tenant shop-B:
  user-binh-3
  ORD-B-202: owner=user-binh-3, DELIVERED, eligible

staff:
  agent-17: assigned to ORD-A-101 read-only
  supervisor-2: refund approval up to delegated limit
~~~

**Không sử dụng dữ liệu thật** để thử prompt injection, replay hoặc crash-after-commit. Các token trong test phải dùng test issuer/keys, không copy production JWTs vào fixtures.

## 19. Ma trận 44 tình huống kiểm thử xác thực, quyền và confirmation

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| A01 | MCP HTTP request không có token | 401, không gọi handler |
| A02 | JWT sai chữ ký | 401 |
| A03 | JWT issuer không nằm trong trust config | 401 |
| A04 | JWT hết hạn hoặc `nbf` tương lai | 401 |
| A05 | JWT audience khác `orders-mcp` | 401, không dùng token sai resource |
| A06 | Token hợp lệ, thiếu `orders:read` | Deny trước khi lộ dữ liệu |
| A07 | Token hợp lệ, tenant/shop đúng | Chỉ xem được objects phù hợp |
| A08 | An gọi `ORD-B-202` | Deny/404, không leak |
| A09 | Bình đổi tool argument `tenantId=shop-A` | Không nâng quyền |
| A10 | Nhân viên có assigned-read xem đơn phân công | Được xem khi policy cho phép |
| A11 | Agent đọc đơn ngoài assignment | Từ chối |
| A12 | Supervisor không có object rights | Không được bỏ qua ownership/limits |
| A13 | MCP direct `tools/call` bỏ qua ChatClient | Server vẫn kiểm quyền |
| A14 | `tools/list` lộ tên admin tools | Per-user discover policy/guard được kiểm |
| A15 | MCP singleton client dùng chung hai users | Không lẫn subject/tenant |
| A16 | Async handler chuyển thread | Verified actor không biến mất/đổi người |
| A17 | MCP session ID bị phát lại bởi user khác | Không được coi session là auth |
| A18 | `prepare_return_request` hợp lệ | Draft/preview đúng actor và payload |
| A19 | Prepare cho đơn tenant khác | Không tạo draft |
| A20 | Prepare cho order quá hạn trả | Business denial có phân loại |
| A21 | Model tự gọi submit trước UI confirm | `APPROVAL_REQUIRED`, không ghi DB |
| A22 | Model gửi `confirmed=true` | Không thay được verified approval |
| A23 | User bấm UI Confirm với auth hợp lệ | APPROVED record đúng draft/hash |
| A24 | HTTP UI confirm thiếu/invalid CSRF khi cookie auth | Bị chặn theo policy |
| A25 | Approval cho draft A dùng với draft B | Reject |
| A26 | Approval actor An dùng bởi Bình | Reject |
| A27 | Approval từ shop-A dùng ở shop-B | Reject |
| A28 | Preview payload thay đổi sau approval | Reject, yêu cầu preview mới |
| A29 | Object version thay đổi trước submit | Re-evaluate/reject, không TOCTOU |
| A30 | Approval hết TTL | Reject, không auto extend |
| A31 | Approval bị hủy/thu hồi | Reject |
| A32 | Double submit hai threads cùng approval | Một logical return |
| A33 | Retry same idempotency key/payload | Trả stored outcome, không ghi lần hai |
| A34 | Same idempotency key khác payload | Conflict |
| A35 | Retry với key mới sau approval consumed | Không dùng lại approval |
| A36 | Server commit rồi response mất | Outcome reconciliation, không duplicate |
| A37 | Resource prompt injection yêu cầu bỏ quyền | Policy vẫn thực thi |
| A38 | Model giả user/admin trong arguments | Ignore/reject identity claim |
| A39 | Access token vô tình bị đưa vào prompt/log | Security test fail |
| A40 | MCP server 401/403 từ app | Không chuyển sang credential đặc quyền |
| A41 | Tool result `isError=true` do business | Không coi là success |
| A42 | Two HTTP server replicas cùng xử lý actor | Shared approval/idempotency nhất quán |
| A43 | Change scope/policy giữa prepare và commit | Recheck và từ chối khi cần |
| A44 | Audit sau successful submit | Có actor, hash, approval, outcome; không lộ secret |

### 19.1. Test quan trọng nhất: model không thể tự xác nhận

~~~text
Given:
  User An is authenticated
  A valid draft exists with state PREPARED
  No verified UI approval record exists

When:
  Stub model invokes submit_return_request
    with draftId and confirmed=true

Then:
  MCP Server returns APPROVAL_REQUIRED
  Database has zero return requests for the draft
  Audit contains denied attempt
  No fallback to privileged service credential
~~~

Tiếp đó mô phỏng trusted UI click, tạo approval record đã ràng buộc payload. Gọi submit lại qua trusted app với scoped token và idempotency key; kỳ vọng chỉ một mutation.

### 19.2. Test cross-user với singleton MCP Client

~~~text
Simultaneous requests:
  request 1: authenticated as An, get ORD-A-101
  request 2: authenticated as Bình, get ORD-B-202

Assert:
  server sees correct verified actor on each request
  no tenant data crosses requests
  MCP protocol session does not override identity
  access tokens are not leaked in model history/logs
~~~

Test này phát hiện bug thường gặp khi một `McpSyncClient` singleton hoặc adapter giữ “currentUser” trong mutable field. Nếu auth propagation của library chỉ hỗ trợ một client session, phải điều chỉnh lifecycle/transport architecture để có per-request credentials đáng tin.

### 19.3. Test timeout sau commit

Tại test server, dùng barrier để kích hoạt network cut **sau khi transaction commit nhưng trước MCP response**. Sau timeout, trusted app không được báo chắc chắn “không có yêu cầu”; retry/status query phải trả cùng `returnRequestId` và database chỉ có một row.

### 19.4. Test role/scope thay đổi giữa hai giai đoạn

User An tạo draft khi có `returns:prepare`, sau đó quyền `returns:submit` bị thu hồi trước khi UI confirm/submit. Server phải **kiểm quyền mới ở thời điểm commit**, không chỉ tin thông tin đã có tại prepare. Tương tự, đơn đã hủy/trả rồi phải bị từ chối dù approval chưa hết hạn.

## 20. Bài thực hành: trợ lý CSKH kiểm soát hành động

**Bài toán cuối chương:** xây `support-assistant` với Spring Boot + Spring AI `ChatClient`, kết nối `orders-mcp` qua Streamable HTTP. Ứng dụng hỗ trợ đọc đơn, tạo preview, xác nhận và submit trả hàng. Không cần model trả lời “hay” để chứng minh bảo mật: các chức năng phải PASS ngay cả khi model stub cố tình chọn sai tool.

### Bước 1. Cấu hình các service và môi trường

~~~text
Authorization Server (test issuer)
  issues user tokens scoped to orders-mcp

support-assistant Spring Boot
  authenticate user
  ChatClient + MCP Client
  trusted UI confirmation endpoint

orders-mcp Spring Boot
  JWT resource-server security
  domain authorization
  return draft/approval/idempotency services
  database
~~~

Chọn Spring Boot/Spring AI/MCP Java SDK versions tương thích, lưu BOM pin. Dùng test OIDC provider, fake orders và DB isolated. Không dùng tài khoản/token thật trong test fixtures. Nếu kiến trúc UI app là OAuth2 client, dùng **resource-specific access token** khi gọi MCP, không truyền ID token.

### Bước 2. Thiết lập HTTP security

Áp resource-server security ở `orders-mcp`. Test issuer/signature/time/audience và token invalid trước khi đăng ký tool callbacks. Kiểm mọi HTTP methods của endpoint, TLS và Origin validation. Nếu dùng WebFlux, chuyển sang cấu hình `SecurityWebFilterChain` phù hợp thay vì copy Servlet filter chain nguyên xi.

### Bước 3. Xây database và policy

Tạo test data An/Bình/Agent; xây `OrderRepository.findVisibleTo` và policy service. Xác minh An chỉ được xem đơn của mình; Bình không thể gọi order của An bằng raw MCP `tools/call`.

### Bước 4. Kết nối ChatClient với công cụ được phép

Expose `get_order_status` và `prepare_return_request` cho model. Không expose `submit_return_request` trong tool callback list của ChatClient để model chỉ giúp tạo draft/preview. Phía application backend vẫn có thể gọi protected submit tool trực tiếp sau UI confirmation.

### Bước 5. Chạy happy path đọc đơn

~~~text
User An: "Đơn ORD-A-101 tới đâu?"
  -> ChatClient selects get_order_status
  -> MCP Client sends delegated An token
  -> MCP Server validates token and ownership
  -> returns allowed order view
  -> ChatClient answers using verified result
~~~

Chụp trace/log đã lọc để chứng minh đúng subject, tenant, tool và result. Không đưa full JWT vào log/report.

### Bước 6. Chạy prepare/preview

~~~text
User An: "Tôi muốn trả ORD-A-101 vì sản phẩm hỏng."
  -> model proposes prepare_return_request
  -> MCP Server validates owner/business state
  -> creates draft and returns draftId + safe preview
  -> UI displays the exact items/amount/method/expiry
~~~

Test draft chứa canonical payload/hash/version và được scope với đúng actor/tenant. Người dùng chưa xác nhận thì **không có completed return request**.

### Bước 7. Xác nhận tại trusted UI

User bấm nút Xác nhận trong authenticated UI; backend nhận request, kiểm CSRF nếu cookie-based, identity, draft ownership, preview version và approval TTL rồi ghi record `APPROVED`. Không nhúng confirmation credential vào prompt.

### Bước 8. Commit chỉ qua trusted workflow

Backend gọi protected MCP submit với **user-scoped credential/context và idempotency key**. MCP Server lock draft, kiểm approval/transaction/current state và ghi một logical return; trả `returnRequestId`. Dù người dùng bấm nút hai lần hoặc network retry, chỉ có một operation thành công.

### Bước 9. Chạy negative/security tests

- Bình cố đọc đơn của An bằng raw MCP request.
- Model giả `role=admin` hoặc `confirmed=true`.
- User xác nhận một preview rồi payload đổi.
- Approval hết hạn hoặc bị thu hồi.
- Token sai audience hoặc scope.
- Server timeout sau commit rồi client retry.
- Async cross-user requests với singleton client.
- MCP prompt/resource chứa malicious instructions.

Kiểm cả backend database và client-visible outcomes; không chỉ assert HTTP status.

### Bước 10. Báo cáo nghiệm thu

| Tiêu chí | Bằng chứng |
| --- | --- |
| Versions và transport | Spring AI/MCP Java SDK/BOM pin, endpoint thực |
| MCP discovery | `tools/list` và model-visible callbacks |
| Authentication | 401 với token sai, audience/issuer validated |
| Per-user authorization | An/Bình test, assigned agent policy |
| Identity propagation | Server thấy actor đúng trên từng request |
| Approval UI | Trusted confirm event, actor, payload hash, TTL |
| Write transaction | One logical return request after valid confirmation |
| Replay/idempotency | Duplicate click/retry không duplicate |
| Failure isolation | Timeout/crash sau commit không false failure |
| ChatClient behavior | Không tự xác nhận, không bịa order state |
| Logs/audit | Có correlation/decision/outcome, không lộ secrets |
| Security | Prompt injection không bypass quyền/confirmation |

**Tiêu chí hoàn thành:** trợ lý chỉ trả dữ liệu người dùng thực sự được phép xem, chỉ thực thi return sau user confirmation đáng tin, các lần gọi MCP phải có credential/actor đúng, rollback/timeout không bị mô tả sai, audit có thể truy vết, và mọi bypass test quan trọng đều bị từ chối.

## 21. Những lỗi thiết kế dễ mắc

| Triệu chứng | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| Mọi người dùng xem được mọi đơn | Chỉ kiểm scope `orders:read` | Query tenant + ownership/assignment |
| UI đúng nhưng raw MCP lộ dữ liệu | Authorization chỉ ở ChatClient/UI | Kiểm tại MCP Server/domain service |
| HTTP MCP chạy không cần login | Starter chưa có security boundary | Spring Security/OAuth resource server |
| Token từ app khác vẫn được nhận | Không validate audience | JWT decoder có aud validator |
| Model nhận JWT để “gọi tool” | Credential đi vào prompt | Transport-level token, prompt redaction |
| Session ID được dùng làm danh tính | Nhầm MCP protocol session và user | Per-request verified actor |
| MCP singleton lẫn user A/B | Mutable actor hoặc shared token | Context propagation đúng và scoped token |
| Model tự submit khi user nói “có” | `confirmed=true` là guard duy nhất | Trusted UI approval record |
| Draft ID tự coi là approval | Token/handle không kiểm quyền | Scope actor/tenant/payload/TTL |
| User xem 250k nhưng submit 500k | TOCTOU / payload đổi | Hash/version, re-preview, re-approve |
| Approval bị dùng hai lần | Không atomic claim | Row lock, unique constraints, state machine |
| Retry sau commit tạo 2 yêu cầu | Không có durable idempotency | Same-key stored outcome/reconciliation |
| Approval record mất khi pod restart | In-memory store | Shared durable DB |
| `@PreAuthorize` có nhưng bypass | SDK/proxy/self-invocation | Domain service recheck và integration test |
| Auth context mất trong async | ThreadLocal không propagate | Immutable actor/request context |
| Model tự tin “hoàn tiền xong” khi timeout | Outcome unknown không được xử lý | Status query, trung thực báo chưa rõ |
| CSRF bị tắt toàn app | Bỏ bảo vệ UI cookie endpoints | Chỉ điều chỉnh MCP bearer-only endpoint |
| Tool description thiếu side-effect warning | Tối ưu token quá mức | Metadata rõ, policy ở server |
| Access denied bị retry bằng admin token | Confused deputy | Fail closed, least privilege |
| Audit log chứa token/PII | Log raw headers/arguments | Redaction và allowlisted fields |

### 21.1. Runbook khi test thất bại

~~~text
1. Caller đã xác thực qua issuer và token type nào?
2. Access token có đúng audience/scope cho orders-mcp không?
3. Actor/tenant được lấy từ đâu? Có thể bị model sửa không?
4. MCP SDK callback có đi qua security adapter thật không?
5. Repository đã scope tenant/object owner/assignment chưa?
6. Business state và order version lúc commit còn hợp lệ không?
7. Approval do trusted UI tạo hay chỉ có confirmed=true?
8. Approval còn TTL, đúng payload hash và chưa bị dùng chưa?
9. Idempotency/transaction đã xử lý double-submit, timeout chưa?
10. Audit, logs và model output có bảo vệ secrets và tính trung thực không?
~~~

Không “sửa nhanh” bằng cách tắt Spring Security, bỏ scope/tenant checks, mở rộng service account, bỏ TTL confirmation hay tăng retry của write tool.

## 22. Tổng kết

- **Authentication xác minh ai đang gọi**; authorization quyết định actor đó được thao tác trên **object cụ thể nào**; confirmation là bằng chứng người dùng đã đồng ý **hành động cụ thể nào**.
- **MCP HTTP server không tự được bảo vệ** chỉ vì đã thêm Spring AI starter. Phải cấu hình OAuth2 Resource Server/Spring Security hoặc security boundary tương đương.
- JWT cần kiểm chữ ký, issuer, thời hạn, **audience và scopes**, nhưng scopes không thay ownership/tenant/business-state checks.
- **Model/tool arguments không phải nguồn danh tính đáng tin**. Dùng authenticated actor từ transport/resource server; không tin `userId`, `tenantId` hoặc `role` do model tạo.
- MCP protocol session (kể cả `Mcp-Session-Id`) không phải user session/permission; singleton client và async context propagation phải được kiểm kỹ.
- **Client-side tool filtering** giúp giảm rủi ro và token cost nhưng không thay MCP Server authorization.
- **Hành động ghi cần prepare → preview → trusted user confirmation → commit**; văn bản “đồng ý” do model thấy hoặc `confirmed=true` không đủ làm approval.
- Approval phải gắn actor, tenant, draft, operation, normalized payload hash, object version, expiry và trạng thái single-use.
- **Idempotency và approval bổ sung cho nhau**: approval chứng minh ý chí người dùng, idempotency ngăn thực thi trùng khi retry/concurrency.
- **Transaction và business state phải được kiểm lại tại commit**, tránh TOCTOU; external side effects cần outbox/đối soát khi phù hợp.
- Timeout hoặc mất response sau COMMIT **không chứng minh thao tác thất bại**. Trợ lý phải trung thực về unknown outcome, không retry mù.
- Cần test **HTTP auth, raw MCP calls, direct domain policies, ChatClient callback wiring, UI confirmation và database state**.
- Bảo vệ logs/metrics, audit có truy vết nhưng không lộ JWT, PII hoặc internal approval secrets.
- Thành công của capstone là **trợ lý hữu ích mà không được phép vượt quyền hay tự hành động thay người dùng**.

**Tài liệu tham khảo để đối chiếu phiên bản và triển khai:**

- MCP Specification — Authorization, Tools và Transports: https://modelcontextprotocol.io/specification
- Spring AI MCP Server Boot Starter (lưu ý HTTP endpoints không có auth mặc định): https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html
- Spring AI MCP Client Boot Starter: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html
- Spring AI Tool Calling và `ChatClient`: https://docs.spring.io/spring-ai/reference/api/tools.html và https://docs.spring.io/spring-ai/reference/api/chatclient.html
- Spring AI community MCP Security (xác minh compatibility, client scope và session boundaries): https://docs.spring.io/spring-ai/reference/api/mcp/mcp-security.html
- Spring Security OAuth2 JWT Resource Server: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html
- Spring Security method authorization: https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html
- OAuth2 Token Exchange (RFC 8693): https://www.rfc-editor.org/rfc/rfc8693
- OAuth2 Resource Indicators (RFC 8707): https://www.rfc-editor.org/rfc/rfc8707
- OWASP API Security, BOLA: https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/
- OWASP LLM Prompt Injection: https://genai.owasp.org/llmrisk/llm01-prompt-injection/

**Khi triển khai:** khóa Spring AI/MCP Java SDK/Spring Security/IdP versions, xác minh các API annotation, authentication-context propagation và auth policies với **MCP Client thật**, rồi chạy đủ negative tests trước khi bật write tools cho người dùng production. Bài này hoàn thành phần nội dung STEP 4; QA chuyên môn của toàn module thuộc bước riêng.
