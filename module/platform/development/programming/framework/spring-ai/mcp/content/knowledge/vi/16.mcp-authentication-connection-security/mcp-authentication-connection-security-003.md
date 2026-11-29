# Bảo vệ server HTTP bằng OAuth 2.0 Resource Server

Một MCP Server chạy qua **Streamable HTTP** có thể công bố các tool quan trọng như `lookup_order_status`, `create_support_ticket`, các resource về chính sách và những prompt nghiệp vụ. Khi Server mở endpoint HTTP cho nhiều ứng dụng hoặc người dùng, việc `initialize` thành công hay nhận được `Mcp-Session-Id` **không chứng minh người gọi được phép xem dữ liệu hoặc thực thi tool**. Cần xác thực Bearer access token, xác minh token dành cho đúng MCP Server và kiểm tra quyền tại mỗi nghiệp vụ.

Bài thuộc chương **Xác thực và bảo vệ kết nối MCP** của module **SPRING_AI_MCP**. Chúng ta xây dựng Spring Boot **OAuth 2.0 Resource Server** bằng Spring Security để bảo vệ endpoint MCP HTTP, kiểm tra JWT hoặc opaque token, phân quyền theo scopes và tenant, xử lý OAuth metadata/challenge, kết nối MCP Client/`ChatClient` và kiểm thử các tình huống lỗi. Mục tiêu là bảo vệ chính giao diện mà ứng dụng AI dùng để truy cập **tools, resources và prompts** qua hợp đồng MCP thống nhất.

> **Giới hạn phiên bản và phạm vi:** Bài dùng kiến trúc OAuth 2.0 Resource Server và các khái niệm OAuth Protected Resource Metadata; các chi tiết MCP Authorization, Spring AI Starter, MCP Java SDK và Spring Security phụ thuộc release. Phải kiểm tra **protocol version đã thương lượng**, API của bản dependency cụ thể, đường dẫn MCP HTTP thực và phương thức cấp access token. Các địa chỉ `https://mcp.example.test/mcp`, `https://id.example.test` và các scope dưới đây là **ví dụ giả định**, không phải giá trị mặc định của Spring AI.

## 1. Mục tiêu học tập và kết quả mong đợi

Sau bài học, người học có thể:

1. Phân biệt **OAuth Client**, **Authorization Server** và **MCP HTTP Resource Server**.
2. Bảo vệ **đúng MCP endpoint** cùng mọi HTTP method có liên quan bằng Spring Security.
3. Cấu hình JWT decoder/opaque introspection và xác thực issuer, audience, chữ ký, thời hạn.
4. Hiểu mục đích OAuth Protected Resource Metadata và `WWW-Authenticate` khi phiên bản MCP yêu cầu.
5. Phân biệt xác thực HTTP với quyền gọi từng `tools/call`, `resources/read` và `prompts/get`.
6. Thiết kế scope, tenant policy, quyền đối tượng và approval cho công cụ có tác động phụ.
7. Bảo vệ SSE, HTTP session, MCP session, gateway và token khỏi bị lộ.
8. Phân biệt HTTP `401`/`403`, JSON-RPC `error` và `CallToolResult.isError`.
9. Kết nối MCP Client/`ChatClient` với OAuth token đúng audience mà không đưa token vào prompt.
10. Xây kiểm thử độc lập cho security filter, token validation, handler authorization và end-to-end.

Case study: MCP Server `orders-mcp` công bố `lookup_order_status` và `create_support_ticket`, cùng resource chính sách giao hàng và prompt tạo bản nháp trả lời. User `alice` của tenant `alpha` có `orders:read`, nhưng không có `tickets:write`. Khi hỏi trạng thái đơn `A-1001`, Server cho phép xem theo quyền; khi model muốn tạo ticket ngoài phạm vi, Server phải từ chối kể cả khi MCP Client đã initialize.

## 2. Resource Server nằm ở đâu trong kiến trúc?

```mermaid
flowchart LR
    U["Người dùng/ứng dụng gọi"] --> H["Spring AI Host<br/>ChatClient"]
    H --> C["MCP Client<br/>OAuth Client"]
    C -->|OAuth flow| AS["Authorization Server<br/>Identity Provider"]
    AS -->|Access token| C
    C -->|HTTPS + Bearer token<br/>JSON-RPC| G["Gateway / Ingress"]
    G --> RS["Spring Security<br/>OAuth2 Resource Server"]
    RS --> M["MCP Server<br/>Streamable HTTP"]
    M --> B["Tool/Resource/Prompt handlers<br/>Tenant-aware services"]
    B --> M
    M --> C
```

| Thành phần | Trách nhiệm | Không có nghĩa là |
| --- | --- | --- |
| **Authorization Server (AS)** | Login, consent, cấp access token, công bố authorization metadata/JWKS hoặc introspection theo khả năng | Có tool MCP |
| **MCP Client / OAuth Client** | Xin hoặc nhận token phù hợp grant, quản lý token/refresh, gửi Bearer header | Có quyền thay thế Server authorization |
| **OAuth2 Resource Server (RS)** | Xác minh access token của HTTP request, audience, issuer, expiry và tạo principal | Tự phát token hoặc tổ chức OAuth login |
| **MCP Server** | Xử lý `initialize`, `tools/list`, `tools/call`, `resources/read`, `prompts/get` | Tự tin tưởng mọi request nếu có session |
| **Nghiệp vụ** | Kiểm tra quyền từng tool, URI, tenant, bản ghi, approval/idempotency | Có thể bỏ qua chỉ vì HTTP authenticated |
| **ChatClient Host** | Giới hạn callbacks, điều phối model, kiểm soát xác nhận và user context | Được gửi credential cho LLM |

**Hai lớp bảo vệ độc lập:** HTTP authentication kiểm tra ai/ứng dụng nào gửi request; business authorization kiểm tra người đó có được **thực hiện hành động cụ thể trên đối tượng cụ thể** hay không.

Một `Mcp-Session-Id` (nếu SDK/Server dùng session) là định danh **phiên MCP**, không phải access token, không phải bằng chứng người dùng có scope. Không dùng session ID thay cho xác thực bearer của HTTP requests.

## 3. Phân tích rủi ro trước khi cấu hình

| Đe dọa | Ví dụ | Cơ chế bảo vệ |
| --- | --- | --- |
| HTTP endpoint public | `POST /mcp` không có token vẫn được xử lý | SecurityFilterChain bắt buộc auth |
| Token bị lấy trộm | Header bị ghi vào log/proxy | HTTPS, redact log, secret storage, rotation |
| Token dành cho API khác | `aud=inventory-api` dùng gọi `orders-mcp` | **Audience/resource validation** |
| Token issuer không tin cậy | JWT tự ký hoặc `iss` giả | Chữ ký, issuer, JWKS từ nguồn tin cậy |
| Hết hạn hoặc chưa hiệu lực | `exp` quá khứ, `nbf` tương lai | Thời hạn/clock skew validators |
| Quyền quá lớn | `orders:read` lại gọi `create_support_ticket` | Scope + business authorization |
| Cross-tenant access | Alice alpha đọc đơn beta | Tenant từ principal và query có điều kiện |
| Tool name guessing | Không thấy tool trong `tools/list` nhưng gửi `tools/call` | Kiểm tra quyền trực tiếp tại handler |
| Confused deputy | Host dùng service token mạnh cho mọi user | Least privilege, delegation, approval |
| Token passthrough sai | Host gửi token của API khác tới MCP Server | Token exchange/resource-specific token |
| DNS rebinding | Trang web độc hại truy cập MCP localhost | Origin validation, bind, CORS, auth |
| Prompt injection | Tool description xui model đọc tài liệu bí mật | Tool allowlist, trust boundary, Server ACL |
| SSE/session leak | GET stream hoặc session không được bảo vệ | Kiểm tra auth cho HTTP methods/streams |

Không nên thiết kế bảo mật theo giả định request chỉ đến từ model được host kiểm soát. Một Client bên ngoài hoàn toàn có thể gửi JSON-RPC `tools/call` trực tiếp khi biết endpoint.

## 4. Luồng OAuth 2.0 bảo vệ kết nối MCP HTTP

Một OAuth Client thường lấy access token từ Authorization Server thông qua grant phù hợp. Resource Server **không cần** biết mật khẩu của người dùng; nó kiểm tra access token theo quan hệ tin cậy với AS.

```mermaid
sequenceDiagram
    participant C as MCP Client / Spring AI Host
    participant R as MCP HTTP Resource Server
    participant AS as Authorization Server

    C->>R: POST /mcp (chưa có access token)
    R-->>C: HTTP 401 + WWW-Authenticate
    opt MCP authorization discovery được hỗ trợ
      C->>R: Đọc Protected Resource Metadata
      R-->>C: resource + authorization_servers
      C->>AS: Đọc AS metadata/OIDC discovery phù hợp
      AS-->>C: Endpoints và OAuth capabilities
    end
    C->>AS: Authorization Code + PKCE HOẶC Client Credentials
    AS-->>C: Access token dành cho MCP resource
    C->>R: POST /mcp + Authorization: Bearer ...
    R->>R: Validate issuer, aud, expiry, scope
    R-->>C: MCP initialize result
    C->>R: tools/list hoặc tools/call với token hợp lệ
    R-->>C: Kết quả theo quyền
```

**Hai grant là lựa chọn thay thế nhau**, không phải bước tuần tự. Authorization Code + PKCE dùng cho ứng dụng có người dùng tương tác theo AS/client profile; client credentials dùng cho service-to-service đã được cấp quyền và **không tự chứng minh quyền của user cuối**.

| Kiểu caller | OAuth flow thường phù hợp | Cần cẩn trọng |
| --- | --- | --- |
| Ứng dụng có user tương tác | Authorization Code + PKCE khi AS/Client hỗ trợ | Redirect URI, `state`, PKCE, consent, token storage |
| Backend service tự động | Client Credentials | Quyền của service khác quyền user; scope phải tối thiểu |
| Host cần đại diện user khi gọi MCP | Delegation/token exchange được AS hỗ trợ | Không tự forward access token sai audience |
| Client chạy STDIO | Quyền tiến trình và mô hình auth riêng | HTTP OAuth không tự bảo vệ stdin/stdout |

**Không gửi refresh token cho MCP Resource Server.** Refresh token nếu được cấp chỉ phục vụ luồng của OAuth Client và AS; MCP endpoint nhận **access token**.

## 5. Protected Resource Metadata và WWW-Authenticate

Với các phiên bản authorization của MCP HTTP sử dụng **OAuth 2.0 Protected Resource Metadata** (RFC 9728), Resource Server công bố cách Client tìm được Authorization Server phù hợp. Đây là metadata của **OAuth protected resource**, không phải danh sách MCP resources.

Ví dụ một metadata document do ứng dụng/hạ tầng cung cấp:

```json
{
  "resource": "https://mcp.example.test/mcp",
  "authorization_servers": [
    "https://id.example.test"
  ],
  "scopes_supported": [
    "orders:read",
    "tickets:write",
    "policies:read"
  ]
}
```

- `resource` là định danh của OAuth protected resource, **không** thay `resources/list`.
- `authorization_servers` là các AS được Resource Server tin cậy.
- `scopes_supported` chỉ công bố phạm vi mà resource có thể yêu cầu; **không cấp quyền**.
- Đường well-known metadata phụ thuộc chuẩn/phiên bản và resource path; phải công bố URL thực tế theo yêu cầu Client, không đoán từ hostname.
- Metadata thường cần Client truy cập trước khi có token, nhưng phải giới hạn đúng route public và không để lộ bí mật.

Một 401 challenge có thể mang vị trí metadata:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer resource_metadata="https://mcp.example.test/.well-known/oauth-protected-resource"
Cache-Control: no-store
```

**Quan trọng:** Spring Security Resource Server mặc định không bảo đảm tự công bố đúng RFC 9728 document và gắn `resource_metadata` vào challenge. Khi MCP Client/version yêu cầu OAuth discovery, phải cấu hình các endpoint/challenge (hoặc tích hợp được hỗ trợ) **thực sự hoạt động**. Chỉ thêm `spring-boot-starter-oauth2-resource-server` không tự biến ứng dụng thành một Authorization Server hay một implementation MCP authorization discovery đầy đủ.

Authorization Server metadata (RFC 8414 hoặc OIDC Discovery khi phù hợp) phải lấy từ AS đáng tin cậy. Không dùng địa chỉ AS do prompt, resource content hoặc một token chưa xác minh đưa ra.

## 6. JWT và opaque token: chọn cách xác minh phù hợp

| Kiểu access token | Cách Spring Security Resource Server thường kiểm tra | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| **JWT có chữ ký** | JWT Decoder kiểm chữ ký/JWKS và claims | Xác minh cục bộ, latency thấp | Cần validate audience; revocation/rotation có chính sách |
| **Opaque token** | Introspection endpoint của AS | Phản ánh trạng thái token được AS quản lý | Phụ thuộc AS availability, latency, credential introspection |
| **ID token** | Dành cho authentication của OIDC client | Có thể nhận biết user ở client | **Không tự được chấp nhận** làm access token cho MCP |
| **Token chưa xác minh** | Chỉ parse text/claims | Không có | Không được cấp quyền |

JWT tối thiểu phải qua:

1. Kiểm chữ ký bằng key của **issuer tin cậy**, đúng thuật toán được phép.
2. `iss` khớp issuer cấu hình.
3. `aud` chứa định danh MCP protected resource được phép.
4. `exp`/`nbf`/thời gian được kiểm tra với clock skew phù hợp.
5. Kiểu token/token profile/authorized party khi contract yêu cầu.
6. Scope/authority được ánh xạ đúng; tenant/subject claim đến từ AS tin cậy.

**JWT decode được không có nghĩa JWT hợp lệ.** Một token tự ký có payload `{"scope":"admin"}` không có quyền nếu chữ ký/issuer/audience không được xác minh.

### Audience là lớp kiểm soát không được bỏ

Ví dụ token:

```json
{
  "iss": "https://id.example.test",
  "sub": "alice",
  "aud": ["https://inventory.example.test/api"],
  "scope": "orders:read",
  "exp": 1790000000
}
```

Nếu Server bảo vệ tài nguyên `https://mcp.example.test/mcp`, token này phải bị từ chối **dù cùng issuer và có `orders:read`**. Thời hạn trong JSON chỉ minh họa claim; đây không phải JWT đã ký.

## 7. Tạo Spring Boot MCP HTTP Resource Server

Một dự án Spring Boot cần kết hợp:

```text
Spring Boot WebMVC / WebFlux
  + Spring AI MCP Server Starter hoặc MCP Java SDK Server
  + Streamable HTTP transport / endpoint đúng bản
  + Spring Security
  + Spring Security OAuth2 Resource Server
  + Authorization Server/JWKS hoặc introspection đáng tin cậy
  + nghiệp vụ kiểm soát scopes/tenant/resource
```

### 7.1. Maven dependency cho lớp bảo mật

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
  </dependency>
</dependencies>
```

Đây là hai dependency **bảo mật**, chưa phải toàn bộ dependency MCP Server. Spring AI BOM, MCP Starter/SDK, MVC/WebFlux và transport phải chọn theo phiên bản project; không lấy cấu hình của HTTP+SSE legacy rồi xem nó tự tương thích Streamable HTTP.

### 7.2. Cấu hình issuer URI cho JWT

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://id.example.test

# Nhóm lab.* là cấu hình do ứng dụng tự định nghĩa.
# Nó KHÔNG được Spring AI Starter tự động đọc.
lab:
  mcp:
    public-endpoint: https://mcp.example.test/mcp
    resource-id: https://mcp.example.test/mcp
    required-audience: https://mcp.example.test/mcp
```

`spring.security.oauth2.resourceserver.jwt.issuer-uri` là property Spring Security phổ biến. Những field `lab.*` mô tả hợp đồng dự kiến và phải được ứng dụng tự sử dụng nếu muốn có hiệu lực.

Nếu dùng discovery để tìm JWKS, lưu ý kết nối tới AS khi startup/runtime. Có thể đặt JWKS URI theo cấu hình khi hệ thống cần khởi động độc lập khỏi metadata discovery; nhưng **phải giữ issuer và audience validation**.

## 8. Bảo vệ HTTP endpoint bằng SecurityFilterChain

Ví dụ **Servlet/WebMVC** với MCP endpoint giả định `/mcp`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class McpHttpSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain mcpSecurity(HttpSecurity http) throws Exception {
        return http
                .securityMatcher("/mcp", "/mcp/**")
                .authorizeHttpRequests(authorize -> authorize
                        .anyRequest().authenticated())
                .oauth2ResourceServer(oauth -> oauth
                        .jwt(Customizer.withDefaults()))
                .sessionManagement(session -> session
                        .sessionCreationPolicy(
                                SessionCreationPolicy.STATELESS))
                // Giới hạn CSRF disable trong chain Bearer-only
                // sau khi xem xét Origin/CORS và threat model.
                .csrf(AbstractHttpConfigurer::disable)
                .build();
    }
}
```

**Giới hạn cần nêu rõ:**

- `HttpSecurity` dùng cho **Servlet/WebMVC**. Với **WebFlux**, sử dụng `SecurityWebFilterChain`, `ServerHttpSecurity` và reactive security context theo version.
- `securityMatcher` phải khớp **endpoint MCP thực tế**. Nếu path là `/api/mcp` hoặc gateway rewrite thành path khác, sửa matcher sau khi xác minh routing; không suy từ ví dụ `/mcp`.
- `authenticated()` áp dụng cho HTTP methods trong matcher, gồm POST và GET SSE, DELETE session khi implementation hỗ trợ; không chỉ bảo vệ POST.
- `oauth2ResourceServer().jwt()` cần `JwtDecoder` hợp lệ. Nếu AS dùng opaque token, cấu hình `opaqueToken` riêng.
- `SessionCreationPolicy.STATELESS` liên quan **Spring Security HTTP session**, không đồng nghĩa MCP Server bắt buộc stateless hoặc không có `Mcp-Session-Id`.
- Tắt CSRF chỉ nên áp dụng **API stateless chỉ dựa vào Bearer header**. Không tắt CSRF toàn bộ UI dùng cookie/session. Vẫn cần đánh giá Origin/CORS.
- Cần một security policy cho các route **không** khớp chain MCP; tránh fallback chain `permitAll` quá rộng.

### Bảo vệ nhiều method của cùng endpoint

Thử ít nhất:

```text
POST   /mcp               (JSON-RPC requests/notifications)
GET    /mcp               (SSE nếu transport cho phép)
DELETE /mcp               (kết thúc session nếu hỗ trợ)
POST   /mcp/              (nếu route chấp nhận dấu /)
GET    /.well-known/oauth-protected-resource
GET    /actuator/health
POST   /admin/...
```

Metadata well-known có thể cần public theo OAuth discovery, nhưng chỉ public **đúng metadata endpoint**. Health có thể public hoặc private theo sản phẩm. Admin phải được bảo vệ riêng.

**Không** bảo vệ endpoint bằng điều kiện “có Authorization header là được”. Chỉ Spring Security/JWT Decoder hoặc introspector đáng tin cậy mới kiểm tra token hợp lệ.

## 9. Cấu hình validate audience cho JWT

Nếu chỉ kiểm tra chữ ký/issuer nhưng bỏ qua `aud`, token của resource khác có thể được dùng sai ở MCP Server. Phần này dùng JWT Decoder và validator rõ ràng.

### Java: JwtDecoder + audience validation

```java
import java.util.List;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
public class JwtValidationConfiguration {

    @Bean
    JwtDecoder jwtDecoder(
            @Value("${spring.security.oauth2.resourceserver.jwt.issuer-uri}")
            String issuer,
            @Value("${app.security.jwk-set-uri}")
            String jwkSetUri,
            @Value("${app.security.required-audience}")
            String requiredAudience) {

        NimbusJwtDecoder decoder =
                NimbusJwtDecoder.withJwkSetUri(jwkSetUri).build();

        OAuth2TokenValidator<Jwt> defaultIssuerValidation =
                JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> audience = jwt -> {
            List<String> aud = jwt.getAudience();
            if (aud != null && aud.contains(requiredAudience)) {
                return OAuth2TokenValidatorResult.success();
            }
            return OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                            "invalid_token",
                            "Wrong audience for MCP resource",
                            null));
        };

        decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                        defaultIssuerValidation, audience));
        return decoder;
    }
}
```

Và cấu hình:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://id.example.test

app:
  security:
    jwk-set-uri: https://id.example.test/keys
    required-audience: https://mcp.example.test/mcp
```

`/keys` chỉ là JWKS endpoint **giả định**; lấy URL từ Authorization Server metadata thực, không suy đoán. Đây là mẫu Spring Security version phổ biến; kiểm tra chữ ký, thuật toán/kid, key rotation, clock skew và cơ chế auto-config của đúng release.

**Các bất biến:** token `iss` đúng nhưng `aud` sai phải bị từ chối; token thiếu audience không được bỏ qua; token sai chữ ký hoặc hết hạn phải bị chặn. `JwtValidators.createDefaultWithIssuer` cung cấp validation chuẩn phù hợp Spring Security version, **không thay nghiệp vụ quyền tenant**.

## 10. Opaque token và introspection

Nếu AS phát opaque access token, Resource Server không thể kiểm tra claims bằng cách decode JWT. Cần introspection (RFC 7662) hoặc cơ chế xác thực tương đương AS/RS đã thống nhất.

Ví dụ Spring Security:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaque-token:
          introspection-uri: https://id.example.test/oauth2/introspect
          client-id: mcp-resource-server
          client-secret: ${MCP_INTROSPECTION_SECRET}
```

Tên endpoint `/oauth2/introspect` là **giả định**; secret phải từ secret manager/biến môi trường chứ không ghi trực tiếp vào repository. Với opaque token:

- Xác minh introspection `active=true` và kiểm tra đối tượng/token claims theo AS contract.
- Phải kiểm tra resource/audience và scopes/tenant nếu chính sách cần; không xem `active=true` là quyền tuyệt đối.
- Khi introspection unavailable, dùng fail closed hoặc fallback đã được thẩm định, không tự bỏ auth.
- Chỉ cache introspection nếu có policy TTL/`exp`/revocation phù hợp; không log token raw làm cache key.
- Chặn `active=false`, revoked/expired token, introspection sai credentials và timeout.

Không bật đồng thời JWT và opaque token một cách mơ hồ cho cùng chain; nếu hỗ trợ cả hai, phải định nghĩa rõ cách chọn decoder/introspector, không tự thử kiểu nào “chấp nhận được” trước.

## 11. Authentication trên HTTP khác authorization cho từng MCP method

Một MCP endpoint `/mcp` có thể xử lý cùng lúc:

```text
initialize
tools/list
tools/call
resources/list
resources/read
prompts/list
prompts/get
notifications/...
```

HTTP matcher chỉ thấy path/method/content type, **không tự biết** tool name ở `params.name` hoặc URI ở `params.uri`. Do đó:

| Lớp | Quyết định |
| --- | --- |
| Resource Server filter | Token hợp lệ, issuer/audience/expiry |
| MCP request routing | Method được hỗ trợ và cho phép theo request context |
| `tools/list` | Danh sách tool có thể công bố cho principal |
| `tools/call` | Scope, tool name, input schema, tenant, quyền đối tượng và approval |
| `resources/read` | Quyền đọc URI và nội dung, tránh tài liệu tenant khác |
| `prompts/get` | Quyền chọn prompt, arguments và dữ liệu nhúng |
| ChatClient Host | Tool callback allowlist, consent, identity delegation |
| Business service | Giao dịch/idempotency và kiểm tra quyền ở điểm tác động phụ |

**Không coi tools bị ẩn trong `tools/list` là không thể gọi**. Caller có thể gửi `tools/call` trực tiếp. Handler phải tự kiểm tra authorization.

### Scopes giả lập

| Hành động | Scope cần có | Kiểm tra thêm |
| --- | --- | --- |
| `lookup_order_status` | `orders:read` | `orderId` thuộc tenant và principal có quyền |
| `create_support_ticket` | `tickets:write` | Xác nhận, quota, idempotency |
| `resources/read(policy://alpha/...)` | `policies:read` | URI tenant, version, dữ liệu nhạy cảm |
| `prompts/get(draft_delivery_update)` | `orders:read` hoặc policy riêng | Arguments và tài liệu được tham chiếu |
| `tools/list` | Policy discovery | Không vô tình để lộ tool nhạy cảm |

Tên scope do **AS và ứng dụng** thống nhất, không phải scope MCP mặc định. JWT claim `scope`/`scp` có thể được Spring Security ánh xạ thành authorities `SCOPE_orders:read` theo converter mặc định của một số release; cần đối chiếu đúng token/SDK.

## 12. Java: Method Security và kiểm tra tenant ở service

Bật Spring Method Security khi dùng Servlet/bean service phù hợp:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfiguration {}
```

Business service:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.stereotype.Service;

@Service
public class OrderQueryService {

    private final OrderRepository repository;

    public OrderQueryService(OrderRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public String status(String orderId) {
        Authentication auth =
                SecurityContextHolder.getContext().getAuthentication();

        if (!(auth instanceof JwtAuthenticationToken jwtAuth)) {
            throw new SecurityException("JWT principal required");
        }

        String tenant =
                jwtAuth.getToken().getClaimAsString("tenant_id");

        if (tenant == null || tenant.isBlank()) {
            throw new SecurityException("Tenant unavailable");
        }

        return repository
                .findStatusByTenantAndOrderId(tenant, orderId)
                .orElseThrow(() ->
                        new IllegalArgumentException("Order unavailable"));
    }
}
```

`OrderRepository` là service/repository **tự định nghĩa**; ví dụ không thể biên dịch nếu chưa triển khai nó. Với Client Credentials không có `tenant_id`, cần chính sách mapping **service→tenant** được tin cậy; không bỏ kiểm tra tenant hoặc nhận `tenantId` do model sinh ra.

MCP handler có thể gọi service:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderMcpTools {

    private final OrderQueryService service;

    public OrderMcpTools(OrderQueryService service) {
        this.service = service;
    }

    @Tool(description = "Tra cứu trạng thái đơn theo quyền người gọi")
    public String lookupOrderStatus(
            @ToolParam(description = "Mã đơn hàng") String orderId) {
        return service.status(orderId);
    }
}
```

Đăng ký `@Tool` thành MCP tool phụ thuộc Starter/adapter và version. **Không mặc định** chỉ có `@Component` là Server đã công bố tool.

**Cảnh báo proxy:** `@PreAuthorize` chỉ có tác dụng khi lời gọi đi qua proxy phù hợp của Spring. Self-invocation hoặc tạo đối tượng service ngoài container có thể bỏ qua method security; cần integration test đến đúng tool handler.

**Cảnh báo async/reactive:** `SecurityContextHolder` ở Servlet thread không nhất thiết xuất hiện trong executor/reactive chain. WebFlux cần reactive security context/Reactive Method Security; muốn truyền identity sang handler bất đồng bộ phải sử dụng propagation có kiểm soát, không sao chép bearer token vào prompt arguments.

## 13. User delegation, service token và confused deputy

Một ứng dụng `ChatClient` có thể phục vụ hàng nghìn người dùng bằng cùng một MCP Client với một service token. Nếu service có quyền rộng, model có thể yêu cầu thực hiện thao tác mà user cuối không có quyền.

### Phân biệt danh tính

| Token | Đại diện | Rủi ro |
| --- | --- | --- |
| User delegated token | Người dùng/Client theo grant | Token leak, scope, consent và refresh |
| Client Credentials token | Ứng dụng/service | Quyền service bị dùng thay quyền user |
| Token exchange/on-behalf-of | Danh tính/actor được AS ủy quyền | Cần kiểm tra subject, audience, scope và delegation policy |

**Không dùng access token của API khác để gọi MCP chỉ vì cùng issuer.** Nếu cần token dành riêng cho MCP, xin token theo resource indicator (RFC 8707) khi hệ thống hỗ trợ, hoặc dùng token exchange/ủy quyền do AS cung cấp. Resource Server phải validate `aud`.

### Không dùng arguments để “truyền quyền”

Sai:

```json
{
  "name": "lookup_order_status",
  "arguments": {
    "orderId": "A-1001",
    "tenantId": "beta",
    "isAdmin": true
  }
}
```

Model tự tạo arguments. Server không thể coi `tenantId` hoặc `isAdmin` này là bằng chứng quyền. Lấy tenant/role từ authentication đã xác thực; nếu fields không thuộc JSON Schema, từ chối ngay.

### Người dùng xác nhận một tool ghi

Cần phối hợp:

1. Tool callback chỉ quảng bá theo use case và quyền.
2. Host yêu cầu xác nhận nếu chính sách cần.
3. MCP Server kiểm tra `tickets:write` và owner của đối tượng.
4. Dùng idempotency key do Host tạo, không do LLM tùy tiện tự đổi.
5. Ghi audit với identity được tin cậy, không log token.

**Tool filtering ở ChatClient không thay authorization ở MCP Server**. Đây là hai đường biên khác nhau.

## 14. MCP session, HTTP methods, SSE và token expiry

Streamable HTTP có thể dùng `Mcp-Session-Id`, response JSON hoặc SSE và một số method HTTP tùy version.

| Đối tượng | Chức năng | Không phải |
| --- | --- | --- |
| `Mcp-Session-Id` | Quản lý MCP protocol session khi Server stateful | OAuth access token hoặc quyền |
| HTTP Bearer header | Xác thực request HTTP hiện tại | Quyền tất cả business tools |
| `MCP-Protocol-Version` | Thỏa thuận format/capability MCP | Scope hoặc token version |
| SSE/HTTP connection | Kênh nhận response/notification | Chứng cứ user luôn còn đăng nhập |
| Spring Security HTTP session | Hạ tầng session browser/cookie khi có | Đồng nghĩa MCP session |

Đừng chỉ xác thực `initialize` rồi cho mọi request mang session ID qua kiểm tra. Với thiết kế Resource Server Bearer stateless, **mỗi HTTP request được kiểm tra token theo policy**. MCP session ID vẫn phải được ràng buộc đúng connection/principal để tránh session fixation/hijack khi implementation stateful.

### Phải bảo vệ tất cả đường HTTP thực sự dùng

- **POST `/mcp`:** gửi JSON-RPC.
- **GET `/mcp`:** nếu Server hỗ trợ luồng SSE server→client.
- **DELETE `/mcp`:** nếu Server/phiên bản hỗ trợ hủy phiên.
- Route admin/metrics/metadata cần policy riêng.

Nếu chỉ bảo vệ POST và để GET SSE public, stream có thể lộ dữ liệu. Nếu GET không được hỗ trợ, Server có thể trả `405`; không được kết luận POST MCP bị hỏng.

### Token hết hạn giữa một stream

Một SSE connection có thể được xác thực khi mở, trong khi token hết hạn trước lúc stream đóng. Chính sách cần xác định giới hạn lifetime, reconnect/refresh token và việc tiếp tục gửi sự kiện riêng tư. **Không mặc định** Spring Security tự cắt stream đúng thời điểm `exp` nếu authentication chỉ diễn ra khi mở request. Khi reconnect, Client cần token hợp lệ mới.

## 15. Reverse proxy, TLS, Origin, CORS và CSRF

### Bảo vệ đường đi

```mermaid
flowchart LR
    C["MCP Client"] -->|"HTTPS + Bearer"| P["Ingress/Gateway"]
    P -->|"Kênh tin cậy TLS/mTLS hoặc bảo vệ khác"| S["Spring Security"]
    S --> M["MCP /mcp"]
    M --> B["Tenant-aware service"]
```

Các lỗi vận hành phổ biến:

- Gateway strip path sai: Client gọi `/ai/mcp` nhưng upstream nhận `/ai/mcp` trong khi handler chỉ có `/mcp`.
- Forwarded headers không tin cậy làm metadata/challenge quảng bá `http` hoặc hostname sai.
- Gateway làm mất `Authorization` hoặc header session/protocol.
- Proxy trả `302 /login` HTML thay vì `401 Bearer`.
- SSE bị buffer, idle timeout hoặc mất kết nối.
- Proxy/cache chia sẻ response private giữa các principal.
- TLS certificate không khớp hostname hoặc upstream truyền token qua mạng không được bảo vệ.

### Origin validation và DNS rebinding

Đối với HTTP MCP Server có thể bị gọi từ browser/webpage, cần kiểm tra **Origin** theo chuẩn transport/Server version khi phù hợp, nhất là Server bind localhost hoặc mạng nội bộ. CORS không phải xác thực; nó không ngăn được mọi non-browser client gửi trực tiếp. Cấu hình CORS chỉ cho origin/method/header thực sự cần.

### CSRF

Nếu MCP endpoint dùng **stateless Bearer header** chứ không dùng cookie/session browser, có thể tắt CSRF cho chain chuyên biệt sau khi đánh giá threat model. **Không tắt toàn bộ ứng dụng** nếu các route khác vẫn dùng cookie và browser session. Origin validation, HTTPS và bearer authorization vẫn cần thiết.

## 16. Phân biệt HTTP 401/403 với lỗi MCP

| Tín hiệu | Tầng | Ý nghĩa | Hành động |
| --- | --- | --- | --- |
| HTTP `401 Unauthorized` | Authentication | Thiếu/invalid/expired token | Lấy token đúng flow; không retry vô hạn |
| HTTP `403 Forbidden` | Authorization | Request có identity nhưng thiếu quyền đã kiểm tra tại HTTP layer | Kiểm tra scope/delegation; không chuyển anonymous |
| HTTP `404` | Route/session | Path sai hoặc session invalid tùy contract | Kiểm tra gateway, header và log |
| HTTP `405` | HTTP method | GET SSE không hỗ trợ hoặc sai endpoint | Kiểm tra transport version |
| HTTP `406/415` | Content negotiation | `Accept`/`Content-Type` sai | Gửi đúng HTTP headers |
| JSON-RPC `error` | MCP request/protocol | Method/params/dispatch lỗi | Đọc `error.code` và contract |
| `CallToolResult.isError=true` | Tool execution | Handler báo lỗi nghiệp vụ | Xử lý business outcome |
| HTTP timeout/EOF | Transport | Kết nối mất, chưa rõ backend đã thực hiện gì | Xác minh trạng thái, không retry tool ghi mù |

401 challenge:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

403 insufficient scope khi policy/handler HTTP hỗ trợ challenge tương ứng:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="tickets:write"
Cache-Control: no-store
```

Các header cụ thể phụ thuộc Spring Security entry point/access denied handler và OAuth metadata wiring. Một lỗi ở handler nội bộ có thể được biểu diễn bằng JSON-RPC error/tool result thay vì HTTP 403; phải xác định contract thực của Server.

**Không để MCP Client nhận HTML login**. HTTP OAuth Resource Server xử lý API nên trả Bearer challenge phù hợp, không chuyển hướng đến trang login như browser form. Client OAuth flow/dialog thuộc Client/AS.

## 17. Kết nối Spring AI MCP Client và ChatClient an toàn

Một MCP Client phù hợp phải:

1. Biết resource identifier và endpoint thật.
2. Lấy token đúng grant từ OAuth Client/AS, hoặc được cấp token hợp lệ qua cơ chế host đáng tin cậy.
3. Gửi `Authorization: Bearer ...` cho mọi HTTP request cần bảo vệ, bao gồm initialize, tools calls và stream/reconnect khi có.
4. Để SDK quản lý `Mcp-Session-Id`/`MCP-Protocol-Version` theo phiên bản.
5. Chỉ đăng ký callback tool phù hợp quyền/use case cho `ChatClient`.
6. Không gửi token vào tool description, prompt, arguments, URL hay log.
7. Phân vùng credential theo connection/resource ID khi có nhiều MCP Servers.
8. Khi token hết hạn, refresh/reconnect có giới hạn và kiểm tra trạng thái thao tác ghi trước retry.

Request initialize minh họa:

```http
POST /mcp HTTP/1.1
Host: mcp.example.test
Authorization: Bearer <ACCESS_TOKEN_FROM_OAUTH_CLIENT>
Content-Type: application/json
Accept: application/json, text/event-stream

{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-03-26",
    "capabilities": {},
    "clientInfo": {
      "name": "support-chat",
      "version": "1.0.0"
    }
  }
}
```

Đây là **request mẫu**, không phải transcript đã chạy. SDK/Client phải thương lượng protocol version và transport thực. Placeholder `ACCESS_TOKEN_FROM_OAUTH_CLIENT` không phải token thật.

### Không nhầm Spring AI Starter với OAuth Client

Spring AI MCP Client Starter có thể auto-config kết nối transport/tool callbacks theo phiên bản. Nhưng **không mặc định** nó tự làm đầy đủ RFC 9728 discovery, OAuth PKCE login, refresh token và per-user delegation. Cần kiểm tra SDK/Starter có APIs/config nào rồi tích hợp một OAuth Client tin cậy nếu chưa hỗ trợ.

### Tích hợp với ChatClient

Sơ đồ end-to-end:

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant H as Spring AI Host / ChatClient
    participant C as MCP Client + OAuth
    participant R as MCP Resource Server
    participant B as Order Service

    U->>H: Đơn A-1001 đang ở đâu?
    H->>H: Quyền host + allowlist
    H->>C: ToolCallback lookup_order_status
    C->>R: POST /mcp, Bearer access token
    R->>R: Validate iss/aud/exp
    R->>B: Check SCOPE_orders:read + tenant
    B-->>R: IN_TRANSIT
    R-->>C: MCP CallToolResult
    C-->>H: Tool result
    H-->>U: Trạng thái đơn đã xác minh
```

Nếu model không gọi tool nhưng tự nói “IN_TRANSIT”, câu trả lời không chứng minh MCP/OAuth hoạt động. Cần trace `model tool call → ToolCallback → HTTP MCP request có token → Server authorization → tool result`.

## 18. Observability và giữ bí mật

Dữ liệu nên ghi có kiểm soát:

```text
trace_id
mcp_connection_id
http_method
public_mcp_route
oauth_issuer_id
audience_validation_result
authentication_result
authorization_result
principal_type=user|service
tenant_partition (đã giảm nhạy cảm)
mcp_method
tool_name_or_resource_kind
http_status
jsonrpc_error_code_if_any
tool_result_is_error
latency_ms
```

Không ghi:

- Raw access token, refresh token, Authorization header, cookies.
- Client secret, private key, introspection secret.
- Full JWT claims/subject/email chứa dữ liệu cá nhân.
- `Mcp-Session-Id` thô nếu không cần.
- Tool arguments chứa thông tin đơn hàng hoặc nội dung resource riêng tư.
- Token trong URL query, kể cả để debug.

Một số metric **do ứng dụng tự định nghĩa**:

| Tên metric gợi ý | Ý nghĩa |
| --- | --- |
| `mcp_http_authn_rejections_total` | Thiếu/invalid token |
| `mcp_http_authz_denied_total` | Thiếu scope/quyền HTTP |
| `mcp_tool_authorization_denied_total` | Từ chối ở handler |
| `mcp_audience_validation_failures_total` | Token không dành cho resource |
| `mcp_introspection_errors_total` | AS/introspection lỗi |
| `mcp_session_reconnects_total` | Reconnect/refresh |
| `mcp_tool_latency_seconds` | Latency tool |

Tránh metric labels với token, user ID, request ID hoặc order ID không giới hạn vì cardinality và rủi ro riêng tư.

## 19. Kiểm thử Spring Security và MCP end-to-end

### Test HTTP policy với MockMvc

Với **Servlet**, có thể kiểm tra 401 và authenticated request bằng Spring Security Test:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class McpSecurityTest {

    @Autowired
    MockMvc mvc;

    @Test
    void rejectsMissingBearerToken() throws Exception {
        mvc.perform(post("/mcp")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{}"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void acceptsMockedJwtAtAuthenticationLayer() throws Exception {
        mvc.perform(post("/mcp")
                .with(jwt().jwt(token -> token
                        .claim("scope", "orders:read")
                        .claim("aud", "https://mcp.example.test/mcp")))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{}"))
            .andExpect(result -> {
                if (result.getResponse().getStatus() == 401) {
                    throw new AssertionError(
                            "Unexpected authentication rejection");
                }
            });
    }
}
```

**Cảnh báo:** payload `{}` không phải MCP `initialize` hợp lệ, do đó test thứ hai **không chứng minh MCP transport thành công**. Quan trọng hơn, `jwt()` của Spring Security Test tạo principal mô phỏng, **không chạy đầy đủ signature/issuer/audience validation như token thật qua decoder**. Test decoder riêng và integration HTTP thật là bắt buộc.

### Test JWT/opaque validator riêng

Tạo token test có kiểm soát bằng JWKS fixture hoặc AS test:

- Đúng chữ ký/issuer/audience/`exp`.
- Sai issuer.
- Sai audience nhưng cùng issuer.
- Hết hạn, `nbf` tương lai.
- Sai chữ ký, thuật toán hoặc `kid` không được phép.
- Thiếu scope.
- Claim tenant sai/thiếu.
- ID token thay access token khi profile yêu cầu phân biệt.
- Với opaque: `active=false`, introspection timeout, không đủ scope/audience.

### Test MCP trực tiếp trước ChatClient

Sử dụng MCP Client thực:

```text
1. Lấy token dành cho resource MCP.
2. POST initialize với Authorization Bearer.
3. Kiểm tra protocolVersion/capabilities.
4. Gửi notifications/initialized theo transport version.
5. Gọi tools/list và kiểm tra tool được công bố đúng quyền.
6. Gọi tools/call(lookup_order_status, A-1001).
7. Thử tạo ticket khi thiếu SCOPE_tickets:write.
8. Thử xem đơn tenant khác.
9. Thử token hết hạn và refresh/reconnect.
10. Cho ChatClient gọi tool rồi quan sát trace HTTP/MCP.
```

Không dùng HTTP `200` đơn thuần hoặc lời đáp hợp lý của LLM làm bằng chứng đủ.

## 20. Ma trận kiểm thử bảo mật

Các trường hợp âm tính PASS khi hệ thống từ chối đúng, không lộ dữ liệu và không có tác động phụ ngoài quyền.

| Test ID | Tình huống | Kết quả PASS |
| --- | --- | --- |
| `HTTP-01` | POST `/mcp` không token | HTTP 401, không vào handler |
| `HTTP-02` | GET SSE `/mcp` thiếu token khi Server hỗ trợ GET | Không mở stream riêng tư |
| `HTTP-03` | DELETE session `/mcp` không token khi có hỗ trợ | Không hủy phiên người khác |
| `HTTP-04` | Route admin khác MCP | Vẫn theo policy admin riêng |
| `HTTP-05` | Gateway rewrite đúng/mismatch path | Chain bảo vệ đúng endpoint |
| `HTTP-06` | Metadata well-known public có chọn lọc | Client discovery được, private APIs không public |
| `JWT-01` | JWT đúng issuer, audience, chữ ký, thời hạn | Authentication PASS |
| `JWT-02` | JWT issuer sai | Bị từ chối |
| `JWT-03` | JWT đúng issuer, audience khác | Bị từ chối |
| `JWT-04` | JWT hết hạn | Bị từ chối |
| `JWT-05` | JWT chưa đến thời gian hiệu lực | Bị từ chối |
| `JWT-06` | JWT signature sai | Bị từ chối |
| `JWT-07` | JWT `kid`/alg không tin cậy | Bị từ chối |
| `JWT-08` | Gửi ID token thay access token | Không được chấp nhận sai mục đích |
| `JWT-09` | JWT đúng nhưng thiếu scope | Authn có thể PASS; authz từ chối |
| `OPAQUE-01` | Introspection active và đúng resource | Token hợp lệ theo policy |
| `OPAQUE-02` | Introspection inactive/revoked | Bị từ chối |
| `OPAQUE-03` | Introspection timeout | Fail closed, không chạy tool |
| `META-01` | Protected Resource Metadata đúng resource ID | Client tìm AS đúng contract |
| `META-02` | 401 challenge có metadata khi cần | MCP Client discovery hoạt động |
| `META-03` | AS metadata từ URL không tin cậy | Client không chuyển token cho endpoint lạ |
| `AUTH-01` | Alice đọc đơn alpha với `orders:read` | Thành công, dữ liệu đúng |
| `AUTH-02` | Alice thiếu `tickets:write` gọi tạo ticket | Từ chối, không tạo ticket |
| `AUTH-03` | Bob tenant beta đọc đơn alpha | Không lộ dữ liệu alpha |
| `AUTH-04` | Tool bị ẩn nhưng gọi trực tiếp `tools/call` | Server vẫn kiểm tra quyền |
| `AUTH-05` | `resources/read` cross-tenant | Bị từ chối |
| `AUTH-06` | `prompts/get` nhúng dữ liệu khác quyền | Không lộ vào model context |
| `AUTH-07` | Model truyền `tenantId`/`isAdmin` giả | Không nâng quyền |
| `AUTH-08` | Service token không có user subject | Dùng policy service/delegation, không tự gán quyền user |
| `AUTH-09` | Spring method self-invocation bypass | Test phát hiện/thiết kế không bypass |
| `SESS-01` | Session ID đúng nhưng access token thiếu | Không cho gọi protected endpoint |
| `SESS-02` | Session cũ + principal khác | Không rò dữ liệu |
| `SESS-03` | Reconnect và token mới | Kết nối lại, refresh metadata |
| `SESS-04` | Token hết hạn trên stream dài | Stream lifetime/reconnect theo policy |
| `PROXY-01` | Gateway bỏ Authorization header | 401, không fallback anonymous |
| `PROXY-02` | TLS hostname sai | Client từ chối |
| `PROXY-03` | Origin không được phép | Server từ chối theo policy |
| `PROXY-04` | SSE bị buffer/idle timeout | Giám sát và recovery đúng |
| `PROXY-05` | Cache HTTP trộn response tenant | Không xảy ra chia sẻ trái quyền |
| `ERR-01` | JSON-RPC params sai với token hợp lệ | Phân loại request/protocol |
| `ERR-02` | Tool trả `isError=true` | Phân loại lỗi nghiệp vụ |
| `ERR-03` | Timeout sau tool ghi | Kiểm tra idempotency/trạng thái |
| `ERR-04` | MCP API trả 302 login | Cấu hình sai được phát hiện |
| `AI-01` | ChatClient có MCP ToolCallbacks | Metadata tool đúng |
| `AI-02` | Model thực sự gọi tool | Server nhận Bearer + MCP tools/call |
| `AI-03` | Nhiều MCP Server có audiences khác nhau | Credential không bị gửi chéo |
| `AI-04` | OAuth token refresh | Không lộ secret, retry an toàn |
| `COMP-01` | Nâng Spring Security/Spring AI/MCP SDK | Security + MCP flows vẫn PASS |

Chỉ cần chạy nhóm JWT hoặc opaque **đúng kiểu token AS thực sự cấp**; nhóm không áp dụng ghi N/A với lý do. Với OAuth discovery bắt buộc, không được đánh dấu PASS nếu Client phải được nhập token thủ công nhưng sản phẩm yêu cầu OAuth flow tự động.

### Các bất biến quan trọng

```text
No valid bearer access token => no protected MCP HTTP method.
Valid signature with wrong issuer/audience => reject.
Mcp-Session-Id without HTTP authentication => reject.
LLM arguments cannot grant tenant, admin role or scope.
Tool filtering/discovery does not replace tools/call authorization.
HTTP 401/403 != JSON-RPC error != CallToolResult.isError.
Spring Security session != MCP protocol session.
No access/refresh token in prompts, tool arguments, URLs or logs.
```

## 21. Thực hành và Definition of Done

### Bước 1 — Cố định môi trường

Ghi Spring Boot, Spring Security, Spring AI BOM, MCP Java SDK, MCP protocol version và transport. Kiểm tra Server chạy Streamable HTTP tại **endpoint thực tế**, không suy đoán từ `localhost` hoặc legacy `/sse`.

### Bước 2 — Chuẩn bị AS thử nghiệm

Cấu hình issuer, resource ID/audience, scopes và principal `alice` alpha, `bob` beta, service `support-chat`. Dùng token/keys **giả lập**, không commit secret.

### Bước 3 — Cấu hình Resource Server

Thêm dependency, `issuer-uri`/JWKS hoặc opaque introspection, SecurityFilterChain bảo vệ `/mcp` đúng route/method. Với JWT, kiểm tra **issuer và audience**.

### Bước 4 — Bảo vệ nghiệp vụ

Đăng ký `lookup_order_status`, `create_support_ticket` và resource/prompt nếu dùng. Gọi service có method-security cùng kiểm tra tenant và quyền đối tượng; không xem scopes là đủ nếu thiếu kiểm tra owner của bản ghi.

### Bước 5 — Công bố OAuth discovery khi Client yêu cầu

Nếu SDK/version dùng OAuth Protected Resource Metadata, công bố metadata và `WWW-Authenticate` đúng contract; metadata route public có kiểm soát. Xác minh metadata resource ID trùng resource được AS phát token.

### Bước 6 — Kết nối Client và ChatClient

Cho MCP Client lấy access token **đúng audience**, `initialize`, `tools/list` và `tools/call`. Đăng ký callbacks cho ChatClient. Ghi trace model call → callback → MCP HTTP request → Server authz → result.

### Bước 7 — Gây lỗi

Thử thiếu token, sai signature/issuer/audience, thiếu scope, khác tenant, token expiry, reconnect, origin sai, proxy mất header, SSE bị buffer. Đảm bảo 401/403 không bị đánh đồng JSON-RPC lỗi.

### Phiếu nghiệm thu

```markdown
# Spring AI MCP HTTP OAuth Resource Server — Acceptance Report

Environment:
- Spring Boot and Spring Security versions:
- Spring AI BOM / MCP Java SDK versions:
- MCP endpoint and transport:
- Negotiated MCP protocolVersion:
- Authorization Server issuer:
- JWT or opaque access token:
- Required resource/audience:
- JWKS or introspection endpoint:
- Protected Resource Metadata endpoint:
- OAuth grant/Client credentials management:

Policies:
- SecurityFilterChain route/method coverage:
- Token validation issuer/aud/exp/algorithm:
- Scope/authority mapping:
- Tenant/resource/tool authorization:
- Delegation/approval/idempotency:
- Origin/CORS/CSRF/TLS/proxy:
- Session, token refresh and reconnect:
- Secret/logging controls:

| Group | Test IDs | PASS/FAIL/N/A | Evidence |
| --- | --- | --- | --- |
| HTTP | HTTP-01..HTTP-06 | | |
| JWT | JWT-01..JWT-09 | | |
| Opaque | OPAQUE-01..OPAQUE-03 | | |
| Metadata | META-01..META-03 | | |
| Authorization | AUTH-01..AUTH-09 | | |
| Session | SESS-01..SESS-04 | | |
| Proxy/TLS | PROXY-01..PROXY-05 | | |
| Error handling | ERR-01..ERR-04 | | |
| ChatClient | AI-01..AI-04 | | |
| Compatibility | COMP-01 | | |

Evidence:
- Bearer 401 challenge:
- Valid and wrong-audience token tests:
- Metadata discovery and AS configuration:
- MCP initialize/tools/list/tools/call transcript:
- Cross-tenant/unauthorized tool tests:
- Token refresh/reconnect traces:
- No-secret-leak evidence:
- ChatClient callback/Server invocation trace:

Decision: COMPLETED / NEEDS_WORK
```

**Definition of Done:** Server HTTP thực sự yêu cầu Bearer access token hợp lệ; issuer/audience/chữ ký/thời hạn hoặc introspection được kiểm tra; mọi tool/resource/prompt tôn trọng quyền theo tenant; OAuth discovery khi cần hoạt động; SSE, session, TLS, proxy không tạo đường bỏ qua; và `ChatClient` sử dụng tool qua MCP Client đã được xác thực mà không lộ token.

## 22. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Coi `initialize` là xác thực người dùng | Session không có ràng buộc quyền | HTTP OAuth Bearer auth mỗi request |
| Chỉ kiểm chữ ký JWT | Token API khác có thể dùng sai | Validate issuer + **audience** |
| Dùng ID token thay access token | Sai mục đích OAuth | Xin token dành cho MCP protected resource |
| Chỉ bảo vệ POST `/mcp` | GET SSE/DELETE có thể lộ | Phủ methods/routes cần thiết |
| Dùng MCP session ID thay token | Session confusion | Tách HTTP auth và MCP session |
| Bật Resource Server rồi mong có `/authorize`, `/token` | Client không xin được token | Dùng Authorization Server riêng |
| Không có metadata khi Client yêu cầu discovery | OAuth flow thất bại | Protected Resource Metadata/challenge theo version |
| Dùng `tools/list` để phân quyền | Gọi tool bị ẩn trực tiếp | Authorization ở `tools/call` |
| Chỉ kiểm scope, không kiểm tenant/owner | Lộ dữ liệu khác tenant | Tenant từ principal + resource ACL |
| Dùng `@PreAuthorize` trên self-invoked method | Có thể bypass Spring proxy | Service proxy riêng và integration test |
| Dùng service token mạnh thay mọi user | Confused deputy | Least privilege/delegation |
| Truyền token vào tool arguments/prompt | Rò credential | OAuth HTTP header |
| Tắt CSRF toàn bộ ứng dụng | Rủi ro browser/cookies | Chỉ chain stateless bearer |
| Trả HTML login cho MCP Client | Client không hiểu challenge | HTTP 401 Bearer |
| Nhầm `isError=true` với HTTP 401 | Retry/UX sai | Phân loại HTTP/JSON-RPC/tool |
| MockMvc `jwt()` được coi là test chữ ký thật | Bỏ lỗi issuer/aud validation | Decoder/AS integration tests |
| Log raw Authorization/JWT | Rò bí mật | Redaction và trace ID |
| Bỏ auth trên stream SSE | Rò thông tin | Bảo vệ GET và session lifecycle |

## 23. Câu hỏi tự kiểm tra

1. Resource Server khác Authorization Server ở trách nhiệm nào?
2. Vì sao token có chữ ký hợp lệ nhưng `aud` sai phải bị từ chối?
3. `Mcp-Session-Id` có chứng minh user đã đăng nhập không?
4. Tại sao chỉ cấu hình `authenticated()` cho `/mcp` chưa đủ bảo vệ mọi tool?
5. `tools/list` ẩn tool có chặn được `tools/call` trực tiếp không?
6. Scope `orders:read` khác quyền đọc riêng đơn `A-1001` thế nào?
7. Khi nào chọn JWT validator, khi nào chọn opaque introspection?
8. Protected Resource Metadata khác MCP `resources/list` ở đâu?
9. Vì sao bật Spring Security Resource Server không tự tạo OAuth `/token`?
10. `WWW-Authenticate` khác JSON-RPC `error` thế nào?
11. Có thể dùng token audience của Server A cho Server B không?
12. Vì sao client credentials token không tự là quyền người dùng cuối?
13. Khi dùng Servlet và WebFlux, xử lý security context khác nhau thế nào?
14. Vì sao cần bảo vệ GET SSE và path sau reverse proxy?
15. CORS, Origin validation và Bearer auth bảo vệ những rủi ro khác nhau ra sao?
16. Test `jwt()` trong MockMvc chứng minh điều gì và không chứng minh điều gì?
17. Khi access token hết hạn, Client nên refresh/reconnect thế nào?
18. Vì sao không gửi token trong tool arguments hoặc ChatClient prompt?
19. Những bằng chứng nào cho thấy tool execution vừa được xác thực vừa được phân quyền đúng?
20. Nếu một tool ghi timeout, có thể tự retry ngay sau khi lấy token mới không?

**Ghi nhớ:** **OAuth 2.0 Resource Server** bảo vệ **MCP HTTP endpoint** bằng xác thực token đúng issuer, audience và thời hạn; còn phân quyền **từng tool/resource/prompt, tenant và tài nguyên nghiệp vụ** phải được thực hiện độc lập. Không dùng `Mcp-Session-Id` thay access token, không dùng tool metadata/arguments làm bằng chứng quyền, và không gửi credential cho mô hình. Chỉ xem kết nối an toàn khi HTTP authentication, OAuth discovery khi cần, business authorization, token refresh, SSE/transport và tích hợp `ChatClient` đều được kiểm chứng bằng những phép thử end-to-end.
