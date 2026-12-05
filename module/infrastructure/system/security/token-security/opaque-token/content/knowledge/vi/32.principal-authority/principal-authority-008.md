# Principal trong controller: đọc danh tính đã xác thực khi dùng opaque token với Spring Security

**Principal trong controller** là đối tượng đại diện cho **caller đã được xác thực** mà Spring MVC có thể cung cấp trực tiếp cho phương thức xử lý HTTP. Với Spring Security **OAuth 2.0 Resource Server** sử dụng **opaque access token**, principal mặc định thường là **`OAuth2AuthenticatedPrincipal`**; nó được tạo từ kết quả **introspection RFC 7662** do Authorization Server (AS) cung cấp. Controller có thể đọc `sub`, `client_id`, metadata và authorities cần thiết, nhưng **không nên tự xác minh token, tự suy quyền từ một chuỗi định danh hoặc trả toàn bộ attributes cho client**.

Bài này thuộc chương **“Principal và authority”**, đề mục **“Principal trong controller”**, trong module **`SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`**. Phạm vi module là hiểu opaque access token trong OAuth 2.0, so sánh với JWT, xác minh qua introspection và xử lý scope, audience, thời hạn, thu hồi, caching và lỗi phụ thuộc để xây dựng hệ thống an toàn. Bài tập trung **điểm tiếp giáp giữa lớp xác thực và Spring MVC controller**: lấy đúng principal, phân biệt principal/authority/`Authentication`, kiểm tra ủy quyền trên tài nguyên, tránh lộ thông tin và kiểm thử được mọi ngõ vào.

> **Nguyên tắc quan trọng:** **Principal cho biết hệ thống đang nhận diện ai hoặc workload nào; authority cho biết những quyền nào đã được gắn với xác thực ấy; chúng không tự quyết định caller được xem mọi bản ghi.** Với opaque token, chỉ tin principal sau khi token được xác minh bằng AS/trust contract và chỉ dùng các attributes phù hợp với issuer, audience và mục đích nghiệp vụ. Không đồng nhất `Authentication#getName()` với email hoặc quyền sở hữu dữ liệu.

**Phạm vi framework:** Các ví dụ chính dùng **Spring Boot + Spring Security Servlet / Spring MVC hiện đại**. Hành vi mặc định của opaque token đã được xác nhận trên tài liệu Spring Security 7.x; nếu ứng dụng custom `OpaqueTokenAuthenticationConverter`, `OpaqueTokenIntrospector` hoặc hỗ trợ nhiều cơ chế đăng nhập, kiểu principal/`Authentication` có thể thay đổi. Những khác biệt này phải được kiểm chứng trên phiên bản của dự án.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Giải thích chính xác mối quan hệ `Principal`, `Authentication`, `OAuth2AuthenticatedPrincipal`, `BearerTokenAuthentication`, `SecurityContext` và `GrantedAuthority`.
2. Dùng `@AuthenticationPrincipal` trong Spring MVC để lấy principal opaque token mà không cast sai kiểu.
3. Biết khi nào dùng tham số `Principal`, `Authentication`, `BearerTokenAuthentication` hoặc `@CurrentSecurityContext`.
4. Đọc `sub`, `client_id`, `iss`, `aud`, `tenant_id` và scope theo **schema có kiểm tra kiểu**.
5. Phân biệt human-user token với machine-to-machine/client-credentials token.
6. Không dùng `@RequestParam userId` hoặc `X-User-Id` để thay identity đã xác thực.
7. Dùng authorities `SCOPE_...` và kiểm tra **tenant/object-level authorization** trước khi trả dữ liệu.
8. Tránh lỗi null/anonymous, SpEL sai principal type, multi-issuer subject collision và security-context leakage.
9. Giới hạn dữ liệu của endpoint `/me`; không serialize raw token hoặc toàn bộ principal.
10. Viết MockMvc/integration tests chứng minh controller nhận đúng principal, gọi đúng domain policy và từ chối request trái quyền.

## 2. Luồng opaque token tới controller

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client / BFF
    participant F as Spring Security Bearer Filter
    participant AS as Authorization Server
    participant A as Authentication Provider
    participant Z as AuthorizationFilter
    participant M as Spring MVC Resolver
    participant H as Controller
    participant D as Domain Authorization Service
    C->>F: GET /api/orders/42 + Authorization: Bearer T
    F->>A: BearerTokenAuthenticationToken(T)
    A->>AS: Authenticated introspection(T)
    AS-->>A: active=true, sub, client_id, scope, aud, exp
    A->>A: Tạo Principal và SCOPE_ authorities
    A-->>F: BearerTokenAuthentication
    F->>Z: Authentication trong SecurityContext
    Z->>Z: Kiểm tra scope/rule
    Z->>M: Request được phép tới MVC
    M->>H: @AuthenticationPrincipal OAuth2AuthenticatedPrincipal
    H->>D: subject + issuer + tenant + resourceId
    D-->>H: Chỉ dữ liệu được phép
    H-->>C: DTO tối thiểu, không credential
```

**Chú ý:** Sơ đồ thể hiện luồng logic. Nếu token không active, introspection lỗi hoặc rule từ chối, **controller không được gọi** trên route đã được bảo vệ đúng. Nếu AS xác nhận token hợp lệ, Spring Security mới tạo một `Authentication` theo chính sách. **Không có bước “controller tự parse opaque token để tìm sub”**.

## 3. Các khái niệm dễ nhầm

| Khái niệm | Ý nghĩa | Cách gặp trong controller |
|---|---|---|
| `java.security.Principal` | Interface có `getName()` | Tham số `Principal principal` |
| `Authentication` | Principal, authorities, credentials, details và trạng thái xác thực | Tham số `Authentication authentication` |
| `OAuth2AuthenticatedPrincipal` | Principal OAuth 2.0 với `getAttributes()` và `getAuthorities()` | `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal` |
| `BearerTokenAuthentication` | `Authentication` mặc định khi opaque Bearer token được xác minh | Tham số `BearerTokenAuthentication authentication` |
| `GrantedAuthority` | Một quyền cụ thể ở Spring Security | `authentication.getAuthorities()` |
| `SecurityContext` | Nơi framework giữ `Authentication` của luồng xử lý | `@CurrentSecurityContext` hoặc `SecurityContextHolder` |
| `OAuth2AccessToken` | Biểu diễn access token, **có thể chứa token gốc** | Không serialize/gửi lại trong API |
| `OAuth2User` / `OidcUser` | Principal thường dùng cho `oauth2Login()` / OIDC login | Không mặc định là principal của opaque Resource Server |
| `Jwt` | Claims đã xác minh của JWT Resource Server | Không mặc định là `OAuth2AuthenticatedPrincipal` của opaque flow |
| `UserDetails` | Principal phổ biến của username/password | Không mặc định là principal opaque token |

**Không dùng từ “principal” để chỉ tất cả các đối tượng trên.** `Authentication#getPrincipal()` trả về một đối tượng; `Authentication` chính nó giữ thêm metadata và authorities; `Principal` là abstraction đơn giản hơn với `getName()`.

## 4. Cấu trúc `Authentication` sau introspection

Giả sử AS trả phản hồi **minh họa**:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "client_id": "orders-bff",
  "scope": "orders:read orders:write",
  "aud": "https://api.example.com/orders",
  "exp": 1924992000,
  "tenant_id": "tenant-a"
}
```

Với cơ chế opaque Resource Server tiêu chuẩn:

```text
SecurityContext
└── Authentication: BearerTokenAuthentication
    ├── principal: OAuth2AuthenticatedPrincipal
    │   ├── name: typically derived from sub when available
    │   ├── attributes: sub, client_id, scope, aud, exp, ...
    │   └── authorities: SCOPE_orders:read, SCOPE_orders:write, ...
    ├── authorities: scope authorities + framework-specific authorities
    └── token / credentials: sensitive, MUST NOT return/log
```

Spring Security map các scope từ introspection thành authorities với tiền tố **`SCOPE_`**. Ở một số phiên bản mới, `Authentication` còn có **factor authority** như `FACTOR_BEARER`; **đừng assert chính xác chỉ có hai authorities** chỉ vì `scope` gồm hai quyền.

**Các fields `iss`, `aud`, `exp`, `tenant_id` không được RFC 7662 yêu cầu phải hiện diện trong mọi phản hồi.** Một ứng dụng có yêu cầu chúng phải định nghĩa contract với AS/RS; thiếu required metadata thì từ chối trước khi controller dùng nó.

## 5. Cấu hình tối thiểu của Spring Boot opaque Resource Server

Ví dụ Maven dependencies (giả định đã dùng Spring Boot BOM/parent phù hợp):

```xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-web</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
```

Cấu hình AS introspection:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${RS_INTROSPECTION_SECRET}
```

**`client-id` và `client-secret` là credentials của Resource Server để gọi AS introspection**, không phải access token của browser. Secrets lấy từ cấu hình bảo mật; không commit literal secret trong repository.

Tạo chain bảo vệ routes:

```java
import static org.springframework.http.HttpMethod.GET;
import static org.springframework.http.HttpMethod.POST;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
public class OrdersApiSecurity {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults())
            )
            .build();
    }
}
```

**Ví dụ chỉ minh họa API security.** Với mixed browser/session/BFF, CORS/CSRF, multiple filter chains, health/actuator và exception handling cần chính sách cụ thể; không sao chép một đoạn mà bỏ kiểm tra route coverage.

## 6. Cách 1 — `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal`

Đây là cách trực tiếp và rõ nghĩa với opaque token ở Spring MVC:

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class IdentityController {

    @GetMapping("/api/me/subject")
    public String subject(
        @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal
    ) {
        Object sub = principal.getAttribute("sub");

        if (!(sub instanceof String subject) || subject.isBlank()) {
            throw new IllegalStateException(
                "Authenticated token is missing required subject");
        }

        return subject;
    }
}
```

**Tại sao hoạt động?** `AuthenticationPrincipalArgumentResolver` lấy `Authentication#getPrincipal()` từ security context hiện hành và inject cho parameter. Với opaque Resource Server mặc định, principal là `OAuth2AuthenticatedPrincipal`. Đây là cơ chế được Spring Security mô tả trong tài liệu Opaque Token và Spring MVC Integration.

### Điều cần lưu ý trước production

- Đây là **protected route** theo `SecurityFilterChain`; nếu public, `principal` có thể `null`.
- Yêu cầu có `sub` là **chính sách của ví dụ**, không phải mọi client-credentials token đều mang user subject.
- Không tự động return `sub` ra mọi client; endpoint `/me/subject` là minh họa về cách đọc, không phải lời khuyên công bố định danh vô điều kiện.
- Exception khi thiếu metadata nên được chuyển thành error response có kiểm soát và không để lộ credential/PII.
- Nếu custom authentication converter thay kiểu principal, injection này có thể không còn khớp; hãy test.

## 7. Cách 2 — Nhận `Authentication` để có cả principal và authorities

Một controller cần kiểm tra thông tin quyền hoặc gọi domain policy có thể nhận `Authentication`:

```java
import java.util.List;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class PermissionController {

    @GetMapping("/api/me/scopes")
    public List<String> scopes(Authentication authentication) {
        return authentication.getAuthorities().stream()
            .map(a -> a.getAuthority())
            .filter(name -> name != null && name.startsWith("SCOPE_"))
            .sorted()
            .toList();
    }
}
```

**Đặc điểm:**

- Có `getName()`, `getPrincipal()`, `getAuthorities()` và các properties khác.
- Không cần cast sang `BearerTokenAuthentication` nếu chỉ sử dụng common APIs.
- Code có thể dễ test với các authentication types khác nhau.
- **Không serialize nguyên `Authentication`** ra response: nó có thể giữ credential, details, attributes hoặc object graph có dữ liệu nhạy cảm.
- Endpoint `/me/scopes` chỉ có giá trị nếu API contract thực sự muốn công bố tên scopes. Trong ứng dụng production, chỉ công bố **projection đã được phép**.

**Tách việc đọc authorities và quyết định quyền.** Controller hiển thị danh sách quyền không thay `hasAuthority(...)` trên route hoặc `@PreAuthorize`/business ACL.

## 8. Cách 3 — Nhận `BearerTokenAuthentication` trực tiếp

Spring Security tài liệu opaque token mô tả rằng, với converter mặc định, `Authentication` là **`BearerTokenAuthentication`**:

```java
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class BearerMetadataController {

    @GetMapping("/api/me/client")
    public String clientId(BearerTokenAuthentication authentication) {
        Object id = authentication.getTokenAttributes().get("client_id");
        return id instanceof String value ? value : "";
    }
}
```

Ưu điểm: `getTokenAttributes()` cho phép truy cập introspection metadata nhanh.

Nhược điểm:

- Code **gắn chặt với concrete authentication type**.
- Custom `OpaqueTokenAuthenticationConverter` có thể tạo một `Authentication` type khác.
- Đừng gọi getter trả raw access token/credentials chỉ để dựng DTO.
- `getTokenAttributes()` **không đồng nghĩa được phép expose toàn bộ map ra JSON**.
- Tùy grant và AS, `client_id` có thể có nhưng `sub` không phải người dùng cuối.

**Chỉ dùng concrete type khi hệ thống có contract và test chứng minh nó hiện diện.** Nếu chỉ cần principal, ưu tiên interface `OAuth2AuthenticatedPrincipal`.

## 9. Cách 4 — `Principal` chuẩn Java

Spring MVC có thể inject `java.security.Principal` trực tiếp:

```java
import java.security.Principal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class BasicIdentityController {

    @GetMapping("/api/me/name")
    public String name(Principal principal) {
        return principal.getName();
    }
}
```

**Ý nghĩa chính:** `Principal` cho biết một **tên đại diện được cấu hình**, thường phản ánh `Authentication#getName()`. Với opaque token mặc định, Spring Security cho biết `getName()` được ánh xạ từ `sub` **nếu có**. Nó **không** là bằng chứng tên đăng nhập, email hoặc quyền.

### So sánh

| Cách | Lấy được gì | Phù hợp khi |
|---|---|---|
| `Principal principal` | `getName()` | Chỉ cần tên identity ở mức interface |
| `Authentication authentication` | Name, principal, authorities | Cần quyền/context chung |
| `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal` | Metadata của principal opaque token | Cần `sub`/`client_id`/`aud` có kiểm soát |
| `BearerTokenAuthentication authentication` | Opaque-specific token attributes | Controller chủ đích gắn với mặc định opaque |
| `SecurityContextHolder` | Context thủ công | Code ngoài MVC argument injection, cần bảo vệ thread context |

**Rủi ro:** Một `Principal` từ session login không nhất thiết giống principal từ OAuth Bearer. Với API yêu cầu **Bearer-only**, cấu hình đúng chain và các allowed authentication schemes trước khi tin vào kiểu identity.

## 10. Cách 5 — `@CurrentSecurityContext`

`@CurrentSecurityContext` có thể đưa `SecurityContext` hoặc một phần thông qua expression vào tham số:

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.annotation.CurrentSecurityContext;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ContextController {

    @GetMapping("/api/me/authentication-name")
    public String authenticationName(
        @CurrentSecurityContext(expression = "authentication")
        Authentication authentication
    ) {
        return authentication.getName();
    }
}
```

**Khi dùng?** Có thể hữu ích nếu controller cần `Authentication`/context và muốn annotation rõ ràng, hoặc ứng dụng có argument resolver đặc thù.

**Đừng dùng annotation để bỏ qua authorization.** Nếu route public, auth có thể null hoặc anonymous. Nếu hệ thống cần phương thức `@AuthenticationPrincipal` mà resolver không hoạt động, phải kiểm tra Spring MVC/Security integration; `@CurrentSecurityContext` không phải “đường tắt” tự tạo identity.

## 11. `@AuthenticationPrincipal(expression = ...)` để lấy attribute

Spring Security hỗ trợ SpEL expression với **principal là root object**:

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;

@GetMapping("/api/me/subject-id")
public String subjectId(
    @AuthenticationPrincipal(expression = "attributes['sub']")
    String subject
) {
    return subject;
}
```

Với `OAuth2AuthenticatedPrincipal`, `getAttributes()` chứa claims từ introspection. Đây là một cách ngắn gọn để lấy `sub` nhưng có các rủi ro:

- Nếu principal không phải OAuth2AuthenticatedPrincipal hoặc không có property `attributes`, expression có thể không hoạt động.
- Nếu `sub` không tồn tại, kết quả có thể null.
- Nếu `sub` không phải String, có thể dẫn đến type conversion/type mismatch.
- SpEL không tự xác minh identity; nó chỉ **đọc dữ liệu đã có**.
- Không tạo expression với chuỗi do caller cung cấp (`?field=...`) nhằm truy xuất attributes tùy ý.

**Khuyến nghị:** Đối với các endpoint nhạy cảm hoặc nhiều identity modes, inject principal typed rồi dùng **một mapper kiểm tra schema** thay vì đặt logic phức tạp trong annotation expression.

## 12. `errorOnInvalidType`, null và anonymous principal

`@AuthenticationPrincipal` hỗ trợ `errorOnInvalidType`:

```java
@GetMapping("/api/me")
public MeResponse me(
    @AuthenticationPrincipal(errorOnInvalidType = true)
    OAuth2AuthenticatedPrincipal principal
) {
    return meService.fromPrincipal(principal);
}
```

Giá trị `true` giúp lỗi type mismatch được báo rõ thay vì có thể trả `null` âm thầm trong một số cấu hình resolver. Tuy nhiên:

- **Nó không thay `authenticated()`** hoặc scope rule.
- Nó **không bảo đảm `sub`/`aud` bắt buộc có mặt**.
- Nó **không tự biến principal anonymous thành OAuth2 principal**.
- Lỗi type mismatch là configuration/contract error, **không phải lý do cho phép request**.
- Hãy thiết kế exception mapping phù hợp thay vì để lỗi 500 không cần thiết hoặc log object credentials.

### Endpoint `permitAll()`

```java
@GetMapping("/public/status")
public PublicStatus status(
    @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal
) {
    boolean hasBearerPrincipal = principal != null;
    return new PublicStatus("ok", hasBearerPrincipal);
}
```

Đây chỉ là minh họa optional identity. **Một token Bearer không hợp lệ trên public route vẫn có thể bị filter từ chối trước khi controller chạy**. Không dùng `principal == null` rồi cho quyền trên dữ liệu riêng tư.

## 13. `sub` không đồng nghĩa email hoặc username

Trong OAuth, `sub` thường là **subject identifier** theo AS/profile, không phải bắt buộc tên người dùng dễ đọc. Nó có thể là:

```text
sub = "user-123"
sub = "6f1e0d92-...-opaque-reference"
sub = pairwise pseudonymous identifier
```

### Những điều không được suy

- `sub` **không bắt buộc là email**.
- `sub` **không bắt buộc là username hệ thống nội bộ**.
- `sub` **không phải tenant ID**.
- `sub` **không phải application role**.
- `sub` có thể **không có** với một số grant/profile, hoặc không biểu diễn con người.
- `sub=user-123` ở issuer A **không tự là cùng người** với `sub=user-123` ở issuer B.

### Identity key nên xét

```text
issuer / trust domain + subject
[+ tenant context, khi domain/AS profile yêu cầu]
```

**Nếu AS không trả `iss`:** RS có thể biết nguồn AS đáng tin từ **introspection configuration được xác thực**, dùng trust anchor đó trong identity mapping. Không lấy issuer từ header `X-Issuer` hoặc query string do client khai.

## 14. `client_id` và client credentials grant

Với machine-to-machine:

```json
{
  "active": true,
  "client_id": "inventory-worker",
  "scope": "orders:write",
  "aud": "https://api.example.com/orders",
  "exp": 1924992000
}
```

Có thể **không có `sub` người dùng**. Vì vậy endpoint/controller viết:

```java
String subject = principal.getAttribute("sub").toString();
```

có thể ném `NullPointerException` hoặc giả định nhầm actor là user.

### Phân biệt hai loại caller

| Caller | Nguồn identity | Authorization nên xét |
|---|---|---|
| End-user/BFF delegated token | `sub` gắn với người dùng, cộng `client_id` | User, tenant, scope, ACL |
| Client credentials M2M | `client_id`/workload identity theo contract | Client, service role, tenant binding, scope, ACL |
| Token exchange/on-behalf-of | Principal có thể có actor/delegation metadata | Grant/actor/subject/tenant theo profile |
| Session-authenticated browser | Session principal | Session authentication/CSRF/tenant policy riêng |

**Không tự gắn user identity `sub=client_id` để “tránh null”** nếu AS contract không định nghĩa như vậy. Khi nghiệp vụ chỉ chấp nhận human-user token, hãy từ chối M2M token qua validator/policy trước khi controller làm thao tác.

## 15. Principal attributes là dữ liệu xác thực, không phải tự động được công bố

Một principal có thể mang:

```json
{
  "sub": "user-123",
  "client_id": "orders-bff",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "tenant_id": "tenant-a",
  "exp": 1924992000,
  "ip": "192.0.2.10"
}
```

Không phải mọi trường đều nên được trả cho client. Dữ liệu có thể chứa:

- Pseudonymous subject có khả năng liên kết hành vi.
- `client_id` tiết lộ ứng dụng/đối tác.
- Scope cho biết quyền nội bộ.
- Audience cho biết topology tài nguyên.
- Tenant ID và metadata quyền truy cập.
- IP/device/geolocation nếu AS có trả.
- Extension claim không dành cho công bố ra API.

**Không làm:**

```java
@GetMapping("/api/me")
public Map<String, Object> me(
    @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal
) {
    return principal.getAttributes(); // RỦI RO: phơi toàn bộ metadata
}
```

**Hãy tạo response DTO được allowlist**. Ngay cả khi bạn có quyền đọc metadata để authorize, chưa chắc người gọi có quyền xem mọi metadata.

## 16. Controller response DTO: chỉ trả trường cần thiết

Một ví dụ response ổn định:

```java
public record MeResponse(
    String displayId,
    String kind,
    String tenantLabel
) {}

@RestController
public class MeController {

    private final MeProjection projection;

    public MeController(MeProjection projection) {
        this.projection = projection;
    }

    @GetMapping("/api/me")
    public MeResponse me(
        @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal
    ) {
        return projection.toPublicResponse(principal);
    }
}
```

`MeProjection` là bean ứng dụng cần implement:

```java
@Component
public final class MeProjection {

    public MeResponse toPublicResponse(
        OAuth2AuthenticatedPrincipal principal
    ) {
        // Demo response tối giản. Production cần privacy policy rõ.
        Object sub = principal.getAttribute("sub");
        if (!(sub instanceof String subject) || subject.isBlank()) {
            throw new IllegalArgumentException(
                "Required subject metadata missing");
        }

        return new MeResponse(
            subject,
            "user",
            "current"
        );
    }
}
```

**Giới hạn demo:** Hiển thị `sub` chỉ phù hợp khi contract cho phép; `kind="user"` phải được xác nhận từ token profile, không hardcode nếu endpoint cho phép M2M. `tenantLabel="current"` là nhãn demo không chứa tenant ID thật, **không phải phép kiểm tra tenant**. Ở production, lấy caller context được validate, xác định loại actor, và chỉ return trường đã được duyệt.

### Tách security principal khỏi public DTO

```text
OAuth2AuthenticatedPrincipal  (internal, sensitive)
        ↓ validated mapping & privacy policy
CurrentCallerContext         (internal, minimal identity)
        ↓ projection
MeResponse                   (external, allowlisted)
```

Không trả nguyên `Authentication`, token attributes map hay `SecurityContext` trong JSON response.

## 17. Đọc scope từ `GrantedAuthority` thay vì suy kiểu claim

Một response introspection có thể biểu diễn `scope` dưới dạng string theo RFC, nhưng Spring Security có thể **normalize** metadata trong principal thành kiểu dữ liệu khác. Do đó đọc trực tiếp:

```java
String scopes = (String) principal.getAttribute("scope");
```

có thể lỗi `ClassCastException` ở version/implementation khác.

### Cách rõ khi kiểm tra quyền ứng dụng

```java
import org.springframework.security.core.Authentication;

boolean canReadOrders(Authentication authentication) {
    return authentication.getAuthorities().stream()
        .anyMatch(authority ->
            "SCOPE_orders:read".equals(authority.getAuthority())
        );
}
```

Tuy nhiên **không đặt hàm trên làm lớp bảo vệ duy nhất ở controller**. Dùng HTTP authorization hoặc method security để chặn trước handler:

```java
.requestMatchers(GET, "/api/orders/**")
    .hasAuthority("SCOPE_orders:read")
```

### Những điểm phân biệt

| Dữ liệu | Ví dụ | Nghĩa |
|---|---|---|
| `scope` trong introspection | `orders:read` | Quyền token do AS báo |
| `GrantedAuthority` trong Spring | `SCOPE_orders:read` | Biểu diễn quyền đã map để authorization |
| `ROLE_ADMIN` | `ROLE_ADMIN` | Application role nếu được cấp từ nguồn đáng tin |
| Object ACL | User A được đọc Order 42 | Quyền theo dữ liệu nghiệp vụ |

**`SCOPE_orders:read` không chứng minh người dùng sở hữu mọi order**; chỉ qua bước coarse-grained authorization.

## 18. Controller không nên là nơi đầu tiên kiểm tra token audience

Một access token được phát cho `billing-api` có thể mang scope trùng tên với `orders-api`. Chỉ kiểm tra `SCOPE_orders:read` trong controller chưa bảo đảm token đúng **audience**.

### Kiểm tra tại ranh giới xác thực

```text
AS / introspection:
  active=true
  issuer=https://auth.example.com
  audience=[orders-api]
  scope=orders:read
  exp=...

Resource Server:
  verify AS/trust anchor and protocol
  require issuer / intended audience / time validity
  map SCOPE_orders:read
  check HTTP authorization
  expose validated principal to controller
```

**RFC 7662 không yêu cầu tất cả trường `iss`/`aud`/`exp` xuất hiện trong mọi response**, nên RS phải xác lập hợp đồng metadata với AS. Nếu audience là điều kiện bắt buộc mà không đủ bằng chứng, **deny**, không cho qua vì scope có vẻ hợp lệ.

### Một wrapper xác minh audience minh họa

```java
import java.util.Collection;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersBoundIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String resourceAudience;

    public OrdersBoundIntrospector(
        OpaqueTokenIntrospector delegate, String resourceAudience
    ) {
        this.delegate = delegate;
        this.resourceAudience = resourceAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Delegate must validate token through a trusted AS first.
        OAuth2AuthenticatedPrincipal validated = delegate.introspect(token);

        Object aud = validated.getAttribute("aud");
        boolean matches =
            aud instanceof String value
                ? resourceAudience.equals(value)
                : aud instanceof Collection<?> values
                    && values.stream().anyMatch(resourceAudience::equals);

        if (!matches) {
            throw new BadOpaqueTokenException("Wrong resource audience");
        }

        return validated;
    }
}
```

**Phạm vi snippet:** Đây là wrapper audience-only; production còn cần issuer/trust, `exp`/`nbf` theo contract, tenant, client constraints, sender proof và exception handling. Nó **không** được tạo principal khi delegate introspection thất bại.

### Tại sao không xử lý tất cả bằng if trong controller?

- Dễ có một controller quên kiểm tra audience.
- HTTP/method authorization đã có thể xử lý request trước.
- Domain services được gọi từ nhiều đường khác ngoài controller.
- Invalid token không nên đi tới controller.
- Logging/principal projection có thể bắt đầu trước khi validate metadata nếu design sai.

**Một validator thống nhất trước khi tạo authentication giúp kiểm soát trust boundary rõ hơn.**

## 19. Mẫu `CurrentCallerContext` cho domain layer

Thay vì truyền toàn bộ `OAuth2AuthenticatedPrincipal` hoặc `Authentication` xuống mọi service, có thể chuyển thành **context bất biến, tối thiểu**.

```java
public record CurrentCallerContext(
    String issuer,
    String subject,
    String clientId,
    String tenantId
) {}
```

Factory minh họa cho **endpoint chỉ chấp nhận end-user delegated tokens**:

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

public final class CurrentCallerFactory {

    public CurrentCallerContext from(
        OAuth2AuthenticatedPrincipal principal
    ) {
        return new CurrentCallerContext(
            requireString(principal, "iss"),
            requireString(principal, "sub"),
            requireString(principal, "client_id"),
            requireString(principal, "tenant_id")
        );
    }

    private static String requireString(
        OAuth2AuthenticatedPrincipal principal, String field
    ) {
        Object value = principal.getAttribute(field);

        if (!(value instanceof String text) || text.isBlank()) {
            throw new IllegalArgumentException(
                "Required authenticated metadata missing: " + field
            );
        }
        return text;
    }
}
```

**Giới hạn rất quan trọng:**

- Mẫu giả định AS trả đủ `iss`/`sub`/`client_id`/`tenant_id` đúng kiểu; đây **không phải schema chuẩn bắt buộc của mọi opaque token**.
- `tenant_id` **phải được xác minh** với tenant membership/domain policy, không chỉ kiểm tra nonempty.
- `iss` nên đến từ introspection/trust anchor được xác thực, không từ request header.
- Với client-credentials token không có `sub`, dùng **factory khác** hoặc actor model phân biệt user/workload, không tự tạo fake user.
- Exception minh họa nên được chuyển thành lỗi đã phân loại và **không log toàn bộ principal**.
- Mapper này hỗ trợ giới hạn dữ liệu, **không phải thay thế authorization**.

### Vì sao tách context?

- Service không phụ thuộc trực tiếp `SecurityContextHolder`.
- Dễ unit test với subject/tenant rõ ràng.
- Giảm vô tình truyền raw token hoặc PII.
- Giảm sai sót khi chuyển code sang async/message processing.
- Buộc kiến trúc định nghĩa actor kind và required fields.

## 20. Phân loại caller rõ ràng: user và workload

Một API có thể nhận cả delegated user token và client-credentials token. Nên có một mô hình phân biệt actor:

```java
public sealed interface CallerIdentity
    permits UserCaller, ServiceCaller {}

public record UserCaller(
    String issuer, String subject, String tenantId
) implements CallerIdentity {}

public record ServiceCaller(
    String issuer, String clientId, String tenantId
) implements CallerIdentity {}
```

**Đây là domain types do ứng dụng định nghĩa**, không phải classes Spring Security. Domain policy cần kiểm tra token profile và claim provenance trước khi quyết định loại caller.

### Ví dụ

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "client_id": "inventory-worker",
  "scope": "orders:write",
  "aud": "orders-api",
  "tenant_id": "tenant-a"
}
```

Không có `sub`. Một handler `POST /api/orders` có thể cho phép workload này tạo order theo **allowlisted client** và tenant policy; trong khi `GET /api/me/user-profile` có thể **từ chối**, vì API chỉ hợp lệ cho end-user identity.

### Không suy kiểu actor chỉ từ field vắng

Một token user có thể thiếu `sub` do AS misconfiguration; một token workload có thể có `sub` theo provider profile. Phải dựa vào **AS token type/grant/client registration contract**, không chỉ `sub != null`. Nếu thông tin này cần thiết mà không có bằng chứng tin cậy, fail closed.

## 21. Không cho client chỉ định “principal thực tế” qua request

Một lỗi **IDOR / broken object-level authorization**:

```java
@GetMapping("/api/users/{userId}/orders")
public List<OrderDto> getOrders(@PathVariable String userId) {
    return repository.findOrdersByUserId(userId); // RỦI RO
}
```

Nếu route chỉ đòi `SCOPE_orders:read`, user A có thể đổi `userId=user-B` rồi đọc B.

### Cách dùng principal đúng

```java
@GetMapping("/api/me/orders")
public List<OrderDto> myOrders(
    @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal
) {
    CurrentCallerContext caller = currentCallerFactory.from(principal);
    return ordersService.getAuthorizedOrders(caller);
}
```

`ordersService.getAuthorizedOrders` cần query gắn tenant và subject/ACL **ở server**. Không chỉ đổi tên endpoint từ `/users/{id}` sang `/me` rồi query toàn bộ dữ liệu.

### Trường hợp admin truy vấn người khác

Nếu admin endpoint có tham số `targetUserId`, đó là **target resource**, không phải caller principal. Cần:

- Admin/management authority đúng scope và audience.
- Tenant scope của admin.
- Mục đích/approval nếu dữ liệu nhạy cảm.
- Quyền trên target user.
- Audit hành vi truy cập.
- Không tự đổi `Authentication#getPrincipal()` thành target user để code “dễ hơn”.

**Caller principal và subject của đối tượng được truy cập là hai vai trò khác nhau.**

## 22. Domain authorization trong service, không chỉ trong controller

Ví dụ:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderQueryService {

    private final OrderRepository orders;
    private final OrderPolicy policy;

    public OrderQueryService(OrderRepository orders, OrderPolicy policy) {
        this.orders = orders;
        this.policy = policy;
    }

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public OrderDto getOrder(
        CurrentCallerContext caller, String orderId
    ) {
        if (!policy.canRead(caller, orderId)) {
            throw new AccessDeniedException("Order access denied");
        }
        return orders.findVisibleOrder(caller, orderId);
    }
}
```

`OrderRepository`, `OrderPolicy` và `OrderDto` là **domain interfaces/types giả định**. `findVisibleOrder` phải enforce cùng tenant/ownership ở database/query để tránh TOCTOU và race conditions; check trước rồi query không ràng buộc có thể vẫn rò data.

### Hai lớp bảo vệ

1. `@PreAuthorize("hasAuthority('SCOPE_orders:read')")` kiểm tra authority **ở tầng service** khi Spring method interception được bật.
2. `policy.canRead(caller, orderId)`/repository kiểm tra **quyền đối với bản ghi cụ thể**.

**Cần `@EnableMethodSecurity`** và kiểm thử interception thật; self-invocation cùng bean có thể bỏ qua proxy-based advice. Không dựa vào `@PreAuthorize` để tự xác minh `issuer/audience` nếu RS chưa enforce từ trước.

### Annotation trực tiếp theo object-level policy

```java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:read') " +
    "and @orderAccess.canRead(authentication, #orderId)"
)
public OrderDto read(String orderId) {
    return repository.findAuthorized(orderId);
}
```

`orderAccess` là bean ứng dụng được thiết kế để kiểm tra authority, issuer, tenant và ACL từ principal đáng tin. Cần build với compiler parameter metadata hoặc `@P` annotation khi dùng `#orderId`. Đừng tin một boolean do client truyền để thay `orderAccess`.

## 23. Tenant isolation khi principal có `tenant_id`

AS có thể trả `tenant_id=tenant-a`, nhưng chỉ có claim ấy không bảo đảm mọi Order của tenant A được xem bởi user.

```text
Caller:
  issuer = auth-main
  sub = user-123
  tenant = tenant-a
  authority = SCOPE_orders:read

Order 42:
  tenant = tenant-a
  owner = user-999
  visibility = private

Decision:
  DENY if caller is not owner and has no explicit delegated permission
```

### Policy cần xét

| Kiểm tra | Vì sao |
|---|---|
| Issuer/trust domain | Không trộn identity từ AS khác |
| Audience | Token phải dành cho Orders API |
| Scope | Có quyền loại thao tác read |
| Tenant membership | Subject được phép hoạt động trong tenant |
| Owner/ACL | Order thuộc caller hoặc quyền ủy quyền phù hợp |
| Resource state | Order có bị khóa/xóa/ẩn không |
| Audit/purpose khi nhạy cảm | Chứng minh ai truy cập và vì sao |

**Không lấy `X-Tenant` do client tự khai** làm quyền. Nếu request cho phép chọn tenant active, phải kiểm tra requested tenant thuộc **allowed tenants** trong policy source tin cậy; không để header thay principal/AS metadata.

### Ngăn leak qua pagination

```sql
-- Minh họa query ràng buộc dữ liệu theo server-verified context.
SELECT id, status, created_at
FROM orders
WHERE tenant_id = :trusted_tenant
  AND owner_subject = :trusted_subject
ORDER BY created_at DESC
LIMIT :validated_limit;
```

Các tham số từ **validated caller context**, không lấy thẳng `tenant_id` từ query string. Nhiều app có ACL phức tạp hơn owner equality; query phải dùng predicate tương ứng. Count/page tokens cũng không được suy ra số lượng record của tenant khác.

## 24. Custom annotation `@CurrentSubject` để controller gọn hơn

Spring MVC tích hợp `@AuthenticationPrincipal` và cho phép tạo **meta-annotation**:

```java
import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import org.springframework.security.core.annotation.AuthenticationPrincipal;

@Target(ElementType.PARAMETER)
@Retention(RetentionPolicy.RUNTIME)
@Documented
@AuthenticationPrincipal(
    expression = "attributes['sub']",
    errorOnInvalidType = true
)
public @interface CurrentSubject {}
```

Dùng:

```java
@GetMapping("/api/me/subject")
public String currentSubject(@CurrentSubject String sub) {
    if (sub == null || sub.isBlank()) {
        throw new IllegalStateException("Subject required for this API");
    }
    return sub;
}
```

**Cần hiểu đúng:**

- Annotation chỉ đọc `Authentication#getPrincipal()` đã có từ security context.
- Nó **không thực hiện authentication** và **không thay authorization**.
- Nó giả định principal có `attributes` như `OAuth2AuthenticatedPrincipal`.
- Một API M2M-only hoặc mixed-mode không nên sử dụng annotation `@CurrentSubject` nếu `sub` không được đảm bảo.
- Không nhận expression từ tham số user input.
- Định danh cần đi cùng issuer/trust domain (và tenant khi có) ở domain layer; chỉ String `sub` đơn lẻ dễ bị nhầm.
- Spring Security bản mới còn hỗ trợ annotation template expression có tham số; chỉ dùng khi cần và sau review vì expression càng động càng khó audit.

### Khi nào annotation tùy biến hữu ích?

Nhiều controllers thuộc **cùng một trust/identity contract**, cần đọc một field ổn định, và có route/security tests bảo đảm field đó hiện diện. Với nhiều issuer, multiple grants và compliance rules khác nhau, **typed `CurrentCallerContext`** thường rõ hơn.

## 25. Null principal và anonymous request

Một số routes công khai có `permitAll()` và không có Bearer token. Trong đó:

```java
@GetMapping("/public/catalog")
public CatalogResponse catalog(
    @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal
) {
    if (principal == null) {
        return publicCatalog();
    }
    return catalogForAuthenticatedCaller(principal);
}
```

Đây là ví dụ **optional personalization**. Bởi vì `BearerTokenAuthenticationFilter` có thể kiểm tra token **nếu request gửi một giá trị Bearer**, một token invalid trên public route có thể bị từ chối trước khi controller được gọi. `permitAll()` không có nghĩa “mọi Authorization header đều được bỏ qua”.

### Anonymous token

`AnonymousAuthenticationFilter` có thể đặt `AnonymousAuthenticationToken`. Trong controller:

- `Authentication != null` **không đủ** xác nhận user đã login.
- `authentication.isAuthenticated()` đơn lẻ cũng có thể gây nhầm nếu không xét anonymous semantics.
- `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal` có thể trả null khi principal type không khớp.
- Dùng HTTP/method policy `authenticated()` và authorization trust resolver thay vì tự cast anonymous sang OAuth2 principal.

**Không tự tạo default principal `sub="anonymous"` với business authorities.** Nếu endpoint cần user/workload hợp lệ, route nên đòi auth và từ chối thiếu metadata.

## 26. Phân biệt 401 và 403 trước khi controller chạy

| Tình huống | Xác thực đã đạt? | Kết quả thông dụng |
|---|---|---|
| Không có Bearer ở Bearer-only protected route | Chưa | 401 với `WWW-Authenticate: Bearer` |
| Bearer token không tồn tại/AS xác nhận inactive | Chưa | 401 `invalid_token` |
| Bearer đã expire/revoke | Chưa | 401 theo validation |
| Token active nhưng `orders:read` thiếu | Có | 403/`insufficient_scope` khi phù hợp |
| Token active và có scope nhưng `aud` sai | Resource token validation thất bại | Thường 401, không vào controller |
| Token active và scope đúng nhưng Order khác tenant | Có nhưng domain authz deny | 403/404 theo policy |
| AS introspection timeout, cache miss | Unknown | Fail closed; có thể 503 theo handler |
| Public `permitAll()` không token | Có thể không cần auth | Controller chạy nếu không filter khác chặn |

**Mã HTTP phụ thuộc filter chain/error handlers; đây là phân loại theo nguyên lý.** Đừng map tất cả về 401 rồi bắt client refresh token, và đừng chuyển AS timeout thành “token expired”.

### Với controller

Nếu route được bảo vệ đúng, code business **không cần xử lý trường hợp raw token invalid**, vì Spring Security đã chặn trước. Controller vẫn cần xử lý **optional metadata thiếu** và **quyền domain**.

## 27. Metadata `exp`, revocation và tuổi thọ principal

Một `OAuth2AuthenticatedPrincipal` là **snapshot metadata tại thời điểm token được xác thực**. Không có nghĩa một instance principal được giữ mãi mãi sẽ tiếp tục hợp lệ.

```text
10:00:00  Token T introspected active=true, scope=orders:read
10:00:05  Resource Server tạo BearerTokenAuthentication A
10:00:10  AS revoke T
10:00:15  Một RS cache vẫn có thể còn metadata positive
10:00:30  Cache TTL hết, RS hỏi lại AS và nhận active=false
```

### Hệ quả khi controller dùng principal

- Trong một HTTP request đã vượt authentication, principal phản ánh validation policy tại thời điểm ấy.
- Khi token expire/revoke **sau đó**, các request mới cần được xác minh theo cache TTL/invalidation.
- **Không lưu `OAuth2AuthenticatedPrincipal` vào singleton** để dùng cho request của người khác.
- Không đưa `Authentication` vào thread/global cache làm “current user”.
- Không để domain ACL dựa vào principal snapshot kéo dài ngoài hạn policy.
- Không coi `getAuthorities()` là dữ liệu không bao giờ thay đổi; role/tenant access có thể đổi.
- Có SLO cho thời gian RS bắt đầu từ chối token đã revoke nếu cache dương được dùng.

**Revocation không làm Java object principal đang tồn tại bị biến mất tức thời.** Cần thiết kế token validation lifecycle và cache.

## 28. Introspection cache và sự tươi mới của caller identity

Một số hệ thống cache kết quả introspection để giảm network latency.

### Những gì cần bound

```text
cache_ttl <= configured maximum
cache_ttl <= trusted token expiration - safety margin
cache_ttl <= additional policy freshness bound (if applicable)
```

Với mỗi request:

- Verify token đang có mặt và đúng context.
- Dùng cache entry **đã được xác thực** còn TTL nếu policy cho phép.
- Không dùng cache key `null`/rỗng để trả principal request trước.
- Không dùng issuer metadata của AS A cho token của AS B.
- Không dùng cache metadata audience khác cho Orders API.
- Nếu mTLS/DPoP bound token, vẫn phải verify **sender proof hiện tại**, dù cache hit.
- Khi AS outage và không có cache hợp lệ, **fail closed**, không tạo principal mặc định.
- Có thể cache **introspection metadata**; nhưng domain ACL/tenant membership cần freshness policy riêng.

### Lưu trữ an toàn

Không dùng raw bearer token làm Redis key hiển thị trong logs/metrics; nếu cần correlation, cân nhắc HMAC fingerprint có khóa riêng và hạn chế access. Fingerprint cũng là metadata có thể theo dõi hành vi, cần giới hạn phạm vi và retention.

## 29. Không ghi raw principal, Authentication hoặc token vào logs

Ví dụ sai:

```java
log.info("controller principal={}", principal);
log.debug("auth={}", authentication);
log.info("client token={}", request.getHeader("Authorization"));
```

Ngay cả khi `toString()` không in token trong một phiên bản, **không nên dựa vào behavior đó** cho bảo vệ dữ liệu. Future version/custom types có thể in attributes hoặc credentials.

### Log thay thế

```json
{
  "event": "orders.read.authorized",
  "route": "/api/orders/{id}",
  "issuer_ref": "auth-main",
  "subject_ref": "pseudo-sub-7f",
  "tenant_ref": "tenant-a",
  "result": "allow",
  "request_id": "req-730a"
}
```

Đây chỉ là schema minh họa. `subject_ref`/`tenant_ref` cũng cần quyền xem, retention và pseudonymization khi phù hợp. **Không log raw token/refresh token/client secret, PII không cần thiết hoặc nguyên introspection response**.

### Phân loại errors

- `auth.missing`: request không có Bearer.
- `auth.invalid`: AS/validator kết luận inactive.
- `auth.wrong_audience`: resource policy reject.
- `authz.insufficient_scope`: authentication đã có nhưng thiếu authority.
- `authz.object_denied`: domain ACL deny.
- `auth.introspection_unknown`: lỗi AS/network/schema.

Không ghi `expired`/`revoked` khi không có bằng chứng chi tiết; `active:false` RFC 7662 không tự phân biệt mọi nguyên nhân.

## 30. Gọi downstream API: principal không phải access token

Một controller có thể cần gọi Billing API. `principal.getAttributes()` chứa metadata nhưng **không phải một credential để gọi API khác**.

```text
Incoming token T:
  aud = orders-api
  scope = orders:read

Orders controller wants Billing API:
  Billing API requires billing audience and billing scopes
```

**Không tự lấy token từ `BearerTokenAuthentication` và forward bừa sang Billing**, nhất là khi token chỉ có Orders audience. Cần:

- Token dành đúng audience Billing hoặc **token exchange**/on-behalf-of nếu AS và kiến trúc hỗ trợ.
- Client credentials riêng của Orders service nếu gọi bằng service identity.
- Scope, tenant/actor delegation và user consent/authorization theo contract.
- Không ghi token vào logs, URLs hoặc exception.

### BFF

Nếu browser chỉ có session cookie, BFF giữ OAuth access token ở server. Downstream RS có thể nhận Bearer token từ BFF, tạo opaque principal và kiểm tra scope. Không ép browser expose raw access token chỉ để tiện đọc `Principal` trong controller.

**`Principal` là dữ liệu về caller, không phải giấy phép tái sử dụng một credential ngoài audience.**

## 31. SecurityContext lifecycle và tác vụ bất đồng bộ

Spring Security Servlet thường sử dụng **`SecurityContextHolder` theo thread/request**. Khi code tạo thread mới hoặc chạy task async, context không tự động được chuyển sang thread khác theo mọi cấu hình.

### Anti-pattern

```java
CompletableFuture.runAsync(() -> {
    Authentication auth =
        SecurityContextHolder.getContext().getAuthentication();
    // Có thể null, context lạ hoặc không khớp request.
});
```

### Hai cách hợp lý

**Cách A — Truyền context DTO tối thiểu (thường dễ kiểm toán):**

```java
@GetMapping("/api/orders/summary")
public CompletableFuture<SummaryDto> summary(
    @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal
) {
    CurrentCallerContext caller = currentCallerFactory.from(principal);
    return orderSummaryService.computeAsync(caller);
}
```

`OrderSummaryService` là domain service cần xác minh việc vận chuyển identity và kiểm tra quyền thích hợp; **không truyền raw token** hoặc full `Authentication` nếu không cần.

**Cách B — Dùng Spring Security concurrency helpers** như `DelegatingSecurityContextExecutor`/`DelegatingSecurityContextRunnable` khi công việc thực sự cần security context. Cần lifecycle/cleanup chính xác và test. Không dùng `MODE_INHERITABLETHREADLOCAL` toàn cục như phương án “sửa nhanh” cho thread pools, vì nguy cơ context leakage.

### Background job không có HTTP request

Message handler, scheduled job hoặc worker không nên tự giả là user trước đó. Dùng **workload identity** hoặc explicit authorization context được cấp có thẩm quyền, cùng audit provenance của user action nếu cần. Bản sao serialized principal không thay identity validation ở một dịch vụ khác.

## 32. Servlet Spring MVC và Reactive WebFlux khác nhau

Với **Spring WebFlux**, cũng có thể inject `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal` ở controller, nhưng security context được quản lý theo **Reactor Context**, không dùng `SecurityContextHolder` ThreadLocal Servlet theo giả định cũ.

| Chủ đề | Servlet MVC | Reactive WebFlux |
|---|---|---|
| HTTP Security | `HttpSecurity` / `SecurityFilterChain` | `ServerHttpSecurity` / `SecurityWebFilterChain` |
| Opaque introspection | `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| Principal resolver | `@AuthenticationPrincipal` trong MVC | `@AuthenticationPrincipal` trong reactive controller |
| SecurityContext | Servlet request/thread context | Reactor context |
| Test HTTP | `MockMvc` | `WebTestClient` |
| Blocking code | Thường phù hợp với servlet thread pool | Tránh block event loop |

Ví dụ WebFlux minh họa:

```java
@GetMapping("/api/me/subject")
public Mono<String> subject(
    @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal
) {
    Object value = principal.getAttribute("sub");
    if (!(value instanceof String sub) || sub.isBlank()) {
        return Mono.error(
            new IllegalStateException("Subject claim missing")
        );
    }
    return Mono.just(sub);
}
```

**Không coi đây là mã hoàn chỉnh cho app reactive production**: route phải được bảo vệ bằng `SecurityWebFilterChain`, introspector reactive, audience/tenant policy và response projection. Không chuyển `Authentication` qua thread tự quản bằng một ThreadLocal global.

## 33. JWT/OIDC login không tự dùng cùng kiểu principal

Cùng Spring MVC controller nhưng các authentication modes tạo **principal types khác nhau**:

| Mode | Principal thường gặp | Cách đọc metadata |
|---|---|---|
| Opaque Resource Server | `OAuth2AuthenticatedPrincipal` | `getAttribute("sub")` hoặc `getAttributes()` |
| JWT Resource Server | `Jwt` | `getClaim("sub")`/`getSubject()` |
| `oauth2Login()` | `OAuth2User` | `getAttribute(...)` |
| `oidcLogin()` | `OidcUser` | `getIdToken()` / claims |
| Username/password | `UserDetails` hoặc custom principal | `getUsername()` / domain fields |
| Anonymous request | Anonymous marker, null typed principal | Không giả nhận identity |

**Lỗi thường gặp:**

```java
// SAI VỚI OPAQUE RESOURCE SERVER MẶC ĐỊNH:
@GetMapping("/api/me")
public String sub(@AuthenticationPrincipal Jwt jwt) {
    return jwt.getSubject(); // jwt có thể null!
}
```

**Đúng cho opaque default:**

```java
@GetMapping("/api/me")
public String sub(
    @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal
) {
    return (String) principal.getAttribute("sub");
}
```

Đoạn thứ hai là ngắn gọn theo tài liệu Spring; production cần type/null check và policy về khả năng công bố identity như đã nêu.

### Không tự tìm cách parse opaque token như JWT

Chuỗi opaque không có hợp đồng claims self-contained. Nếu trông có ba dấu chấm như JWT, **đừng decode payload không xác minh rồi coi đó là principal**. Chỉ dùng AS introspection hoặc validation được định nghĩa rõ theo token profile/trust.

## 34. Test controller bằng MockMvc `opaqueToken()`

Spring Security Test cung cấp **`opaqueToken()` request post-processor** để tạo một `BearerTokenAuthentication` giả lập, với `OAuth2AuthenticatedPrincipal` và authorities. Nó phù hợp để test Spring MVC argument injection và authorization mà không cần AS thật.

Ví dụ controller:

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class SubjectController {

    @GetMapping("/api/me/subject")
    public String currentSubject(
        @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal
    ) {
        Object sub = principal.getAttribute("sub");
        return sub instanceof String value ? value : "";
    }
}
```

Test với Spring MVC:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.web.servlet.MockMvc;

class SubjectControllerTest {

    @Autowired MockMvc mockMvc;

    @Test
    void injectsPrincipalWithSubject() throws Exception {
        mockMvc.perform(get("/api/me/subject")
                .with(opaqueToken()
                    .attributes(attrs -> attrs.put("sub", "user-123"))))
            .andExpect(status().isOk())
            .andExpect(content().string("user-123"));
    }
}
```

**Khung test cần test context**, ví dụ `@SpringBootTest` + `@AutoConfigureMockMvc` hoặc `@WebMvcTest` có security configuration phù hợp. Nếu controller test chưa được đăng ký hoặc có method/domain policy khác, expected 200 cần điều chỉnh fixture.

### Test này chứng minh gì?

- `@AuthenticationPrincipal` thực sự resolve được `OAuth2AuthenticatedPrincipal`.
- Controller đọc đúng `sub` từ principal đã được đưa vào `SecurityContext` mô phỏng.
- Response projection đúng theo fixture.

### Không chứng minh gì?

- Credential được AS introspect hoặc token `active:true`.
- URI/credential/TLS tới introspection endpoint đúng.
- Wrapper issuer/audience/expiration thực sự chạy.
- Revocation, cache, sender-binding và roles do AS thật cấp.

**`opaqueToken()` tạo mock principal, không gọi AS.** Phải có integration test riêng với raw Bearer header.

## 35. Test authorities, custom principal và thiếu scope

Để test route yêu cầu `SCOPE_orders:read`:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;

@Test
void validReadScopeCanPassHttpRule() throws Exception {
    mockMvc.perform(get("/api/orders/42")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))))
        .andExpect(status().isOk());
}

@Test
void unrelatedScopeIsForbidden() throws Exception {
    mockMvc.perform(get("/api/orders/42")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_billing:read"))))
        .andExpect(status().isForbidden());
}
```

**Điều kiện:** Test có route `/api/orders/42` với Order 42 tồn tại, domain ACL cho phép caller của ca dương tính. Nếu không có fixture, `404` có thể là kết quả hợp lệ và test phải thiết kế khác.

### Test custom principal

```java
import java.util.List;
import java.util.Map;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

OAuth2AuthenticatedPrincipal custom =
    new DefaultOAuth2AuthenticatedPrincipal(
        "display-name-not-equal-sub",
        Map.of(
            "sub", "user-123",
            "client_id", "orders-bff",
            "tenant_id", "tenant-a"
        ),
        List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
    );

mockMvc.perform(get("/api/me/subject")
    .with(opaqueToken().principal(custom)))
    .andExpect(status().isOk())
    .andExpect(content().string("user-123"));
```

**Ý nghĩa:** `principal.getName()` có thể khác `principal.getAttribute("sub")` nếu ứng dụng tùy biến. Không dùng name hiển thị thay identity key có issuer/tenant.

Test thêm `sub` thiếu/null/sai kiểu, `client_id` M2M, principal từ `oauth2Login()` khác type, và `@AuthenticationPrincipal(errorOnInvalidType=true)` để bảo đảm lỗi schema/type không vô tình thành quyền truy cập.

## 36. Integration test: raw Bearer → introspection → controller

Muốn test pipeline xác thực thật, gửi header:

```http
GET /api/me/subject HTTP/1.1
Host: localhost
Authorization: Bearer opaque-test-123
```

**Hai cấp test khác nhau:**

| Cấp | Cách làm | Xác minh được |
|---|---|---|
| **Filter wiring** | Test-specific mock `OpaqueTokenIntrospector` + raw Bearer header | Filter có gọi đúng bean, tạo Authentication và MVC inject đúng |
| **AS contract** | Mock HTTP AS + production introspector/wrappers | HTTP credentials/response parsing, `active`, issuer/aud, error paths, timeout |
| **Domain integration** | DB/test data tenant A/B, principal từ filter | Scope + ownership/ACL không rò dữ liệu |
| **Production smoke** | Synthetic token qua thật ingress/gateway/RS/AS test tenant | Routing/TLS/headers/audience/authorization end-to-end |

Ví dụ **pseudocode** để minh họa wiring:

```java
// Pseudocode: giả định Spring Test context, Mockito,
// @MockitoBean hoặc TestConfiguration tương thích,
// helpers và controller fixtures tồn tại.
@Test
void rawBearerUsesConfiguredIntrospector() throws Exception {
    when(introspector.introspect("opaque-test-123"))
        .thenReturn(testPrincipalWithAttributes(
            "user-123", "orders-bff", "tenant-a", "SCOPE_orders:read"));

    mockMvc.perform(get("/api/me/subject")
            .header("Authorization", "Bearer opaque-test-123"))
        .andExpect(status().isOk())
        .andExpect(content().string("user-123"));

    verify(introspector).introspect("opaque-test-123");
}
```

`testPrincipalWithAttributes` là **helper giả định**, không phải Spring API. Nếu chain chỉ định `.introspector(explicitBean)`, mock bean cùng type khác **không nhất thiết được dùng**. Test bean selection theo cấu hình sản xuất.

### Test âm bắt buộc

```text
Authorization: Bearer invalid-token
AS stub: {"active":false}

Expected:
  401 / no authenticated principal
  Controller/service handler not invoked
  No Order data or side effect
  No raw token in log/error payload
```

**Không dùng @WithMockUser hoặc `opaqueToken()` rồi coi như đã kiểm tra AS.**

## 37. Hai tình huống nghiệp vụ về principal

### Tình huống A — IDOR dù có principal hợp lệ

AS trả:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "user-a",
  "client_id": "orders-bff",
  "tenant_id": "tenant-a",
  "scope": "orders:read",
  "aud": "orders-api"
}
```

Caller gọi `GET /api/orders/9901` nhưng Order 9901 thuộc `tenant-b` và `user-b`.

**Lỗi:**

```java
@GetMapping("/api/orders/{id}")
public OrderDto read(
    @PathVariable String id,
    @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal
) {
    return orders.findById(id).orElseThrow(); // Không kiểm ACL!
}
```

Có `SCOPE_orders:read` nên request vượt HTTP scope check, nhưng **không có quyền trên Order 9901**. Đó là broken object-level authorization.

**Sửa:**

```java
@GetMapping("/api/orders/{id}")
public OrderDto read(
    @PathVariable String id,
    @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal
) {
    CurrentCallerContext caller = callerFactory.from(principal);
    return ordersService.findAuthorizedOrder(caller, id);
}
```

`findAuthorizedOrder` phải thực thi tenant/owner/ACL trong service/repository query đáng tin. Có thể trả 403 hoặc 404 theo anti-enumeration policy, nhưng **không trả dữ liệu của tenant B**.

### Tình huống B — Client credentials không có user `sub`

AS trả:

```json
{
  "active": true,
  "client_id": "inventory-worker",
  "scope": "orders:write",
  "aud": "orders-api",
  "tenant_id": "tenant-a"
}
```

Handler người dùng làm:

```java
String userId = principal.getAttribute("sub").toString();
```

sẽ gặp null hoặc suy diễn sai. **Đừng sửa bằng `sub=client_id`** tùy ý. Hãy tách:

- User-profile endpoint yêu cầu **delegated user token** với `sub` và policy phù hợp.
- Workload endpoint dùng **client ID/identity** từ grant đã xác minh, cùng scope và tenant policy.
- Nếu worker thao tác thay người dùng, cần **delegation contract** đáng tin, không tự nhận `X-On-Behalf-Of` do caller khai.

## 38. Ma trận 64 trường hợp kiểm thử principal trong controller

Mỗi ca cần chọn tầng unit/MockMvc/introspection/domain phù hợp. Khi từ chối, kiểm tra **không có dữ liệu trái quyền, không side effect và không rò token**.

| # | Tình huống | Kỳ vọng |
|---:|---|---|
| 1 | Valid opaque token với `sub=user-a` | Controller nhận đúng subject |
| 2 | Token có `client_id=orders-bff` | Đọc đúng client identity |
| 3 | `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal` | Resolve đúng type trong opaque default |
| 4 | `BearerTokenAuthentication` trực tiếp | Hợp lệ khi converter mặc định |
| 5 | `Authentication` trực tiếp | Đọc được name/authorities |
| 6 | `Principal` interface | Đọc `getName()` theo contract |
| 7 | `@CurrentSecurityContext` | Đọc authentication đã được xác thực |
| 8 | SpEL `attributes['sub']` | Đọc đúng String khi schema hợp lệ |
| 9 | `sub` vắng trên user-only endpoint | Deny/mapping error theo contract |
| 10 | `sub` sai kiểu number/map | Không cast mù, không cấp quyền |
| 11 | M2M token không có `sub` | Không tự tạo user giả |
| 12 | M2M token gọi user-profile | Từ chối theo user-only policy |
| 13 | Custom principal name khác `sub` | Không nhập làm một |
| 14 | Cùng `sub` nhưng khác issuer | Không trộn user identity |
| 15 | `sub` là email-like string | Không tự công bố như email |
| 16 | Principal có PII/attributes nhạy cảm | Projection không xuất dữ liệu dư |
| 17 | `/me` trả raw token | Test fail |
| 18 | `/me` trả `Authentication` nguyên object | Test privacy fail |
| 19 | `/me` dùng DTO allowlisted | Đúng contract |
| 20 | Log `principal.toString()` chứa PII | Test redaction fail |
| 21 | Log Authorization header | Test security fail |
| 22 | `scope` normalized thành List, code cast String | Test phát hiện type bug |
| 23 | `scope=orders:read` | Có `SCOPE_orders:read` |
| 24 | Chỉ có `orders:write` vào GET read | Không được truy cập |
| 25 | `SCOPE_admin` tự map `ROLE_ADMIN` | Test fail |
| 26 | Authentication có thêm `FACTOR_BEARER` | Không nhầm factor với scope |
| 27 | `hasRole("orders:read")` thay hasAuthority | Test phát hiện sai prefix |
| 28 | Token `aud=billing-api` ở Orders API | Không vào controller |
| 29 | Token issuer lạ | Không tạo principal hợp lệ |
| 30 | Token thiếu `aud` bắt buộc | Deny |
| 31 | Token quá `exp` | Deny |
| 32 | Token revoked và AS trả inactive | Deny theo cache SLO |
| 33 | Token active, tenant không hợp lệ | Domain policy deny |
| 34 | Token scope đúng, Order tenant khác | Domain policy deny |
| 35 | Order cùng tenant nhưng owner khác | ACL deny nếu không có delegation |
| 36 | Caller sửa `userId` trên path | Không biến target thành caller |
| 37 | Caller tự khai `X-User-Id` | Không thay principal |
| 38 | Caller tự khai `X-Tenant` | Không mở tenant |
| 39 | Caller tự khai `X-Role=ADMIN` | Không cấp authority |
| 40 | Admin xem target user khác | Tách caller/target và audit |
| 41 | Request protected không Bearer | 401, handler không chạy |
| 42 | Request Bearer malformed | Không tạo principal |
| 43 | Request Bearer inactive | Không gọi domain handler |
| 44 | Valid token thiếu required scope | Thường 403 |
| 45 | Public route không token | Null/anonymous xử lý đúng |
| 46 | Public route với invalid Bearer | Test filter trước `permitAll` |
| 47 | `errorOnInvalidType=true`, principal sai type | Fail predictable, không allow |
| 48 | Session `UserDetails` thay opaque principal | Không cast sai |
| 49 | JWT principal là `Jwt` | Không coi như OAuth2AuthenticatedPrincipal mặc định |
| 50 | OIDC principal là `OidcUser` | Dùng đúng mode |
| 51 | `@EnableMethodSecurity` thiếu | Test phát hiện annotation không chạy |
| 52 | Self-invocation bỏ method interceptor | Test phát hiện bypass |
| 53 | Method scope pass, domain ACL bỏ qua | Test phát hiện IDOR |
| 54 | Query lọc theo tenant user input | Test cross-tenant fail |
| 55 | Pagination/count trên tenant khác | Không lộ dữ liệu |
| 56 | Request A valid → request B missing | B không giữ context A |
| 57 | Async worker đọc ThreadLocal không hợp lệ | Test phát hiện thiếu/leak context |
| 58 | Async service chỉ dùng caller DTO tối thiểu | Không forward token dư |
| 59 | Background job không HTTP principal | Workload identity riêng |
| 60 | Cache positive vượt `exp` | Không cho phép |
| 61 | AS timeout, cache miss | Fail closed |
| 62 | AS timeout nhưng tạo fake principal | Security test fail |
| 63 | mTLS/DPoP token thiếu sender proof | Deny |
| 64 | Production dùng fake allow-all introspector | Startup/security tests chặn |

### Given–When–Then mẫu

```text
Given:
  Token T đã được AS xác minh active=true
  issuer=auth-main, sub=user-a, tenant=tenant-a
  aud=orders-api, scope=orders:read
  Order 42 thuộc tenant-b, owner=user-b

When:
  GET /api/orders/42 với Authorization: Bearer T

Then:
  Authentication và HTTP scope check có thể thành công
  Domain authorization từ chối Order 42
  Không trả record/counter/pagination của tenant-b
  Không có side effect trái quyền
  Không đưa token hoặc principal map vào audit/log
```

## 39. Checklist triển khai principal trong Spring MVC controller

### Framework và types

- [ ] Xác định Servlet MVC hay WebFlux, Boot/Security version.
- [ ] Resource Server dùng `opaqueToken` và trusted AS introspection.
- [ ] Hiểu `OAuth2AuthenticatedPrincipal` là default principal opaque.
- [ ] Phân biệt `Principal`, `Authentication`, `BearerTokenAuthentication` và `GrantedAuthority`.
- [ ] Có test `@AuthenticationPrincipal` và `@CurrentSecurityContext` nếu dùng.
- [ ] Định nghĩa chính sách cho null/anonymous/type mismatch.
- [ ] Custom authentication converter được test với argument resolver thực.
- [ ] Không coi `Authentication != null` là bằng chứng đã login.

### Identity, token và authority

- [ ] Kiểm issuer/trust domain, audience, expiration và sender binding theo contract.
- [ ] Không suy `sub` luôn là email, user name hoặc end-user.
- [ ] M2M `client_id` có authorization contract riêng.
- [ ] Identity key xét issuer+subject, tenant theo domain.
- [ ] Metadata bắt buộc được validate schema/type từ nguồn AS tin cậy.
- [ ] Không lấy identity từ `X-User-Id`, `X-Tenant` hoặc path parameter.
- [ ] Scope `SCOPE_...` chỉ là coarse-grained authority.
- [ ] Domain ACL/ownership check theo từng Order/tenant.
- [ ] Cache không dùng principal stale quá `exp`/revocation SLO.
- [ ] Không tạo authenticated principal khi AS timeout, cache miss.

### Privacy và response

- [ ] `/me` chỉ trả DTO field allowlist cần thiết.
- [ ] Không serialize `Authentication` hoặc `getAttributes()` nguyên map.
- [ ] Không trả raw access/refresh token, client secret, sender proof.
- [ ] Không log full principal, `SecurityContext` hoặc Authorization header.
- [ ] Pseudonymous identity refs cũng được phân loại và giới hạn retention.
- [ ] Tách caller identity khỏi target user/resource.

### Test và vận hành

- [ ] MockMvc `opaqueToken()` test principal injection/authorities.
- [ ] Raw Bearer + mock AS test introspection thật/bean selection.
- [ ] Test 401 missing/invalid và 403 missing scope/ACL.
- [ ] Test user/M2M, issuer collision, wrong aud, expiry/revocation.
- [ ] Test request A valid → B no token không leak SecurityContext.
- [ ] Test async/background identity isolation.
- [ ] Test DTO/logs không chứa credentials/PII không được phép.
- [ ] Có integration regression tests sau framework upgrade.

## 40. 20 câu hỏi tự kiểm tra

**1. Principal trong controller có phải raw access token không?**

Không. Principal đại diện caller đã được Spring Security xác thực; raw token là credential nhạy cảm và không nên serialize.

**2. Principal mặc định của opaque Resource Server là gì?**

`OAuth2AuthenticatedPrincipal`, thường nằm trong `BearerTokenAuthentication` nếu dùng authentication converter mặc định.

**3. Cách inject principal trong Spring MVC?**

Dùng `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal` sau khi cấu hình Spring MVC/Security integration.

**4. Cần xem authorities thì inject loại gì?**

`Authentication` hoặc đọc authorities của principal đã xác thực; enforce bằng `hasAuthority(...)`/method/domain policy.

**5. `Principal#getName()` có luôn là email không?**

Không. Với opaque default, Spring thường map từ `sub` nếu có; custom principal name có thể khác.

**6. Client credentials token có cần `sub` người dùng không?**

Không mặc định. Workload identity thường dựa trên `client_id`/AS contract.

**7. `@AuthenticationPrincipal(expression="attributes['sub']")` có xác thực token không?**

Không. Nó chỉ trích attribute từ principal đã có.

**8. `errorOnInvalidType=true` có bảo đảm claim `sub` hiện diện không?**

Không. Chỉ giúp xử lý type mismatch, không validate schema hoặc audience.

**9. Vì sao không return `principal.getAttributes()`?**

Có thể lộ metadata/PII/scope/tenant không được phép; hãy tạo DTO allowlisted.

**10. Tại sao identity key cần issuer cùng subject?**

`sub` có thể trùng giữa các AS không cùng trust domain.

**11. `SCOPE_orders:read` có đủ quyền xem order của tenant khác không?**

Không. Cần resource audience, tenant membership và object-level ACL.

**12. Header `X-User-Id: admin` có thể thay principal không?**

Không. Đây là input do caller điều khiển nếu không có trust contract và verification chặt chẽ.

**13. Vì sao inject `Jwt` trong opaque controller mặc định thường sai?**

Principal là `OAuth2AuthenticatedPrincipal` từ introspection; `Jwt` thuộc JWT Resource Server path.

**14. Route protected không Bearer có gọi controller không?**

Thường không khi Bearer-only chain cấu hình đúng: trả 401.

**15. AS timeout, không có cache valid thì có principal để dùng không?**

Không. Fail closed, không tạo authentication giả.

**16. Principal đã tạo có tự biến mất khi AS revoke token không?**

Không. Validation/cache freshness cho những request tiếp theo phải bảo đảm enforcement.

**17. Có thể forward principal sang Billing API như credential không?**

Không. Billing cần token đúng audience/scope và delegation contract.

**18. Tại sao không đọc `SecurityContextHolder` tùy ý trong thread async?**

Context thường gắn với thread, có thể thiếu/leak; truyền context DTO tối thiểu hoặc dùng Spring concurrency helpers.

**19. MockMvc `opaqueToken()` có thực hiện introspection thật không?**

Không. Nó mô phỏng authentication; AS contract phải test bằng raw Bearer/AS stub.

**20. Sau custom `OpaqueTokenAuthenticationConverter` phải test lại gì?**

Type của principal/Authentication, MVC binding, scope authority, issuer/audience policy và bảo vệ dữ liệu response/log.

## Ghi nhớ

**Trong Spring Security opaque Resource Server, controller nhận principal đã được tạo từ kết quả introspection đáng tin.** Dùng `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal` để lấy metadata, `Authentication` để đọc authorities, `BearerTokenAuthentication` nếu cần opaque-specific token attributes và `Principal` nếu chỉ cần tên đại diện. `sub`, `client_id` và `getName()` **không phải một khái niệm**, nhất là với client-credentials grant hoặc nhiều issuers.

**Principal hợp lệ chưa đủ quyền trên tài nguyên.** Cần validate issuer/audience/expiry/binding trước controller, enforce `SCOPE_...` tại HTTP/method layer, kiểm tra tenant/owner/ACL trong domain service. Không lấy user identity từ path/header, không serialize principal/Authentication và không lưu context của request cũ. Khi AS không xác minh được hoặc token bị revoke, bảo đảm cache freshness và fail closed. Kiểm thử cả `@AuthenticationPrincipal` bằng MockMvc và pipeline **raw Bearer → introspection → controller**.

### Tài liệu tham khảo

- [Spring Security — Opaque Token Resource Server (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): default principal, `BearerTokenAuthentication`, authorities và controller access.
- [Spring Security — Spring MVC Integration](https://docs.spring.io/spring-security/reference/servlet/integrations/mvc.html): `@AuthenticationPrincipal` và meta-annotations.
- [Spring Security — Testing OAuth 2.0](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()`, `attributes()`, `authorities()`, `principal()`.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@PreAuthorize` và object-level policy.
- [Spring Security — Concurrency Support](https://docs.spring.io/spring-security/reference/servlet/integrations/concurrency.html): security context trong async processing.
- [Spring Security — Authorization HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html).
- [Spring Security — Opaque Token (Reactive)](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html).
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662).
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750).
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009).
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700).

**Ghi chú triển khai:** Các ví dụ cần phiên bản Spring Security phù hợp, test context/imports và domain collaborators được mô tả rõ trong từng mục; code với helpers/repositories giả định phải được hoàn thiện trước khi chạy. Đây là bài viết kiến thức STEP 4, **không phải kết quả Content QA chuyên sâu STEP 6**.




