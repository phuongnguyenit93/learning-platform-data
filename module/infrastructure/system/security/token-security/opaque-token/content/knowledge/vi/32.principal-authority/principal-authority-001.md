# Authentication principal trong Spring Security với opaque access token

> **Chương:** Principal và authority  
> **Bài học:** Authentication principal  
> **Phạm vi:** OAuth 2.0 opaque access token được Spring Security Resource Server (Servlet) xác thực bằng RFC 7662 introspection.  
> **Mục tiêu:** Hiểu `Authentication`, `principal`, `credentials` và `authorities`; nắm cách `OAuth2AuthenticatedPrincipal` được tạo từ metadata introspection, đọc danh tính trong Controller/Service, phân biệt user token với machine token, kiểm scope–audience–issuer–tenant–owner, bảo vệ quyền riêng tư và kiểm thử không nhầm authenticated với authorized.

## 1. Authentication principal trả lời câu hỏi nào?

Trong Spring Security, **principal** là đối tượng đại diện cho **chủ thể đã được xác định qua một cơ chế xác thực**. Khi API nhận một access token, ứng dụng thường cần biết: “Request này đại diện cho ai hoặc thực thể nào?”

Ví dụ:

```http
GET /api/orders/123 HTTP/1.1
Host: orders.example.com
Authorization: Bearer <opaque-access-token>
```

Authorization Server (AS) có thể trả thông tin introspection:

```json
{
  "active": true,
  "sub": "orders-subject-7f3d",
  "client_id": "storefront-web",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893492900
}
```

Spring Security chuyển kết quả xác minh thành `Authentication`; **principal** trong `Authentication` biểu diễn chủ thể mà Resource Server (RS) có thể dùng cho những quyết định tiếp theo.

Nhưng hai câu hỏi phải tách:

- **Authentication:** token được xác thực, đại diện cho chủ thể nào?
- **Authorization:** chủ thể đó có được đọc đơn hàng 123, thuộc đúng tenant, với đúng scope không?

**Principal không phải giấy phép truy cập mọi tài nguyên.** Một token đã xác thực vẫn có thể bị từ chối ở tầng HTTP, method security hoặc business ACL.

## 2. Mối quan hệ giữa principal, Authentication, SecurityContext

```mermaid
flowchart TD
    CLIENT[Client gửi opaque Bearer token] --> FILTER[BearerTokenAuthenticationFilter]
    FILTER --> MANAGER[AuthenticationManager]
    MANAGER --> PROVIDER[OpaqueTokenAuthenticationProvider]
    PROVIDER --> INTROSPECT[OpaqueTokenIntrospector]
    INTROSPECT --> AS[AS RFC 7662 introspection]
    AS -->|active=true + metadata| INTROSPECT
    INTROSPECT -->|OAuth2AuthenticatedPrincipal| PROVIDER
    PROVIDER -->|BearerTokenAuthentication| MANAGER
    MANAGER --> FILTER
    FILTER --> CONTEXT[SecurityContextHolder -> SecurityContext]
    CONTEXT --> AUTH[Authentication]
    AUTH --> PRINCIPAL[principal: OAuth2AuthenticatedPrincipal]
    AUTH --> AUTHORITIES[authorities: SCOPE_orders:read...]
    AUTH --> CREDS[credentials: token material]
    CONTEXT --> AUTHZ[AuthorizationFilter + business ACL]
```

Tại thời điểm controller chạy trong Servlet request hợp lệ:

```java
Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();

Object principal = authentication.getPrincipal();
Collection<? extends GrantedAuthority> authorities =
    authentication.getAuthorities();
```

Đây là **mô hình** cho request đã qua xác thực; trong endpoint public, `authentication` có thể là null hoặc anonymous tùy cấu hình. Phải kiểm kiểu và ngữ cảnh trước khi cast.

Tài liệu Spring Security mô tả `Authentication` vừa là **đầu vào chưa xác thực** của `AuthenticationManager`, vừa là **kết quả đại diện chủ thể đã xác thực**. Không phải mọi `Authentication` được tạo ra đều có quyền truy cập endpoint.

## 3. Bốn khái niệm phải phân biệt

| Khái niệm | Spring Security API | Ý nghĩa |
| --- | --- | --- |
| **Principal** | `Authentication#getPrincipal()` | Đối tượng đại diện cho chủ thể, thường là `OAuth2AuthenticatedPrincipal` với opaque token |
| **Name** | `Authentication#getName()` hoặc `principal.getName()` | Chuỗi tên/định danh principal theo mapping |
| **Credentials** | `Authentication#getCredentials()` | Bằng chứng xác thực, với Bearer có thể liên quan token; dữ liệu nhạy cảm |
| **Authorities** | `Authentication#getAuthorities()` | Quyền cấp cao được hệ thống xác thực ánh xạ, thường có `SCOPE_...` |

Ví dụ nhận metadata từ AS:

```text
sub            = orders-subject-7f3d
scope          = orders:read orders:write
client_id      = storefront-web
aud            = Orders API
raw bearer T   = secret string
```

Trong ứng dụng:

```text
principal name = orders-subject-7f3d  (nếu mapping theo sub)
authorities    = SCOPE_orders:read, SCOPE_orders:write
credentials    = không được log/serialize
client_id      = thuộc tính metadata của OAuth client, không thay sub
audience       = resource mà token được cấp phép sử dụng
```

**Principal là danh tính; authorities là quyền; credentials là bằng chứng.** Trộn ba khái niệm sẽ dẫn tới những lỗi như lấy token string làm user ID hoặc coi mọi principal đều có quyền admin.

## 4. Principal trong opaque token khác gì JWT?

Định dạng token và kiểu principal là hai tầng:

| Vấn đề | Opaque token + introspection | JWT access token xác minh offline |
| --- | --- | --- |
| Xác minh | RS hỏi AS bằng `OpaqueTokenIntrospector` | RS xác minh chữ ký và claims bằng `JwtDecoder` |
| Authentication thường gặp | `BearerTokenAuthentication` | `JwtAuthenticationToken` |
| Principal mặc định | `OAuth2AuthenticatedPrincipal` | `Jwt` |
| Dữ liệu principal | Attributes từ introspection response | Claims của JWT đã được xác minh |
| Lấy `sub` | `principal.getAttribute("sub")` | `jwt.getSubject()` |
| Mapping tên | Thường theo `sub` nếu có | Theo principal claim cấu hình (thường `sub`) |
| Thu hồi | AS có thể phản ánh trạng thái ở lần introspect mới | Cần cơ chế bổ sung nếu RS xác minh JWT offline |

**Không cast `Authentication#getPrincipal()` thành `Jwt` chỉ vì header có `Bearer`.** Cả hai đều có thể dùng Bearer scheme, nhưng loại authentication đến từ cấu hình xác minh.

Ngược lại, một chuỗi token có ba phần ngăn bằng dấu chấm vẫn có thể được RS xử lý bằng chiến lược **introspection** nếu cấu hình `opaqueToken()`. Không suy loại principal bằng regex trên token string.

## 5. Vai trò của RFC 7662 khi tạo principal

[OAuth 2.0 Token Introspection — RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html) định nghĩa cách AS trả trạng thái và metadata token.

Ví dụ AS trả:

```json
{
  "active": true,
  "sub": "orders-subject-7f3d",
  "scope": "orders:read",
  "client_id": "storefront-web",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893492900
}
```

Một luồng hợp lệ:

1. RS nhận Bearer T từ client.
2. `BearerTokenAuthenticationFilter` tạo yêu cầu xác thực.
3. `AuthenticationManager` chuyển đến opaque token provider.
4. `OpaqueTokenIntrospector` gửi T tới AS qua endpoint được cấu hình và credential RS riêng.
5. AS trả `active:true` và metadata đúng phạm vi caller.
6. Provider tạo `Authentication` đã xác thực.
7. `SecurityContext` chứa authentication trong request.
8. Controller/service dùng principal và authorities để thực hiện authorization riêng.

**`active:true` không chứng minh mọi claim đều phù hợp cho RS hiện tại.** Audience, issuer, scope, thời hạn và tenant phải được AS/RS xác minh theo trust contract. Nếu RS cần một trường nhưng không nhận được, phải từ chối theo chính sách thay vì tự giả định.

## 6. `OAuth2AuthenticatedPrincipal` là interface nào?

Trong Spring Security, interface:

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
```

cung cấp những phương thức quan trọng:

```java
String getName();
Map<String, Object> getAttributes();
<T> T getAttribute(String name);
Collection<? extends GrantedAuthority> getAuthorities();
```

Ví dụ trong một service:

```java
OAuth2AuthenticatedPrincipal principal =
    (OAuth2AuthenticatedPrincipal) authentication.getPrincipal();

String name = principal.getName();
Object subject = principal.getAttributes().get("sub");
Object audience = principal.getAttributes().get("aud");
Collection<? extends GrantedAuthority> granted =
    principal.getAuthorities();
```

Đoạn này chỉ an toàn sau khi chắc chắn authentication đã được Resource Server xác thực và `getPrincipal()` thuộc kiểu mong đợi. Trong code dùng nhiều authentication mechanisms, nên dùng `instanceof` thay vì cast vô điều kiện.

**`OAuth2AuthenticatedPrincipal` là đối tượng security metadata, không phải JPA entity `User`.** Không mặc định có quan hệ database, mật khẩu, email hay các method nghiệp vụ.

## 7. `BearerTokenAuthentication` trong Spring Security

Với opaque Bearer token, kết quả authentication thông thường là:

```java
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;
```

Một object `BearerTokenAuthentication` có thể cho phép truy cập:

```java
Authentication auth = SecurityContextHolder.getContext().getAuthentication();

if (auth instanceof BearerTokenAuthentication bearer) {
    OAuth2AuthenticatedPrincipal p = bearer.getPrincipal();

    String principalName = p.getName();
    Map<String, Object> attrs = bearer.getTokenAttributes();

    // Chỉ đọc fields cần cho quyết định, không log toàn bộ attrs.
}
```

`BearerTokenAuthentication` còn có **credentials** liên quan access token đã được xác minh. Một số API cho phép lấy token object từ Authentication. **Không đưa credentials/token vào DTO, log, audit payload hoặc exception message**.

Spring Security 7 có thể gắn thêm authority mô tả **authentication factor Bearer** (ví dụ `FACTOR_BEARER`) bên cạnh các scope authorities. Vì vậy không nên test giả định collection authorities chỉ có đúng một phần tử khi token có một scope; hãy kiểm **có authority cần thiết** thay vì so nguyên danh sách nếu không có yêu cầu rõ.

## 8. `Authentication#getName()` có luôn là user ID không?

**Không.** Với opaque token, tài liệu Spring Security cho biết `Authentication#getName()` mặc định ánh xạ đến claim `sub` **nếu có**.

Một response:

```json
{
  "active": true,
  "sub": "orders-user-42",
  "scope": "orders:read"
}
```

có thể dẫn tới:

```text
authentication.getName() -> "orders-user-42"
principal.getName()      -> "orders-user-42"
```

Nhưng RFC 7662 mô tả `sub` là metadata **tùy chọn**. Đối với token machine-to-machine hoặc token từ một AS có profile khác, `sub` có thể không tồn tại, rỗng hoặc mang semantics không phải người dùng.

Không tự làm:

```java
String userId = authentication.getName();
orderService.readAnyOrderForUser(userId);
```

nếu chưa kiểm trust contract: `name` phải biểu diễn định danh **được AS xác minh và phù hợp miền nghiệp vụ**.

**Tên hiển thị, subject ID, account ID, email và OAuth `client_id` là các khái niệm khác nhau.** Tốt nhất service/domain layer dùng một identifier có contract rõ, không dùng `getName()` như một “universal key” cho mọi mô hình token.

## 9. `sub`: chủ thể của token, không nhất thiết là con người

`sub` là viết tắt của *subject*. Trong token đại diện người dùng, nó có thể là ID người dùng; trong ngữ cảnh dịch vụ, chủ thể có thể là workload/client hoặc một thực thể không phải user.

Ví dụ token người dùng:

```json
{
  "active": true,
  "sub": "tenant-a-user-42",
  "client_id": "storefront-web",
  "scope": "orders:read"
}
```

Ví dụ token ứng dụng, tùy AS profile:

```json
{
  "active": true,
  "client_id": "reporting-worker",
  "scope": "reports:read",
  "aud": ["https://api.example.com/reports"]
}
```

**Không có quy tắc phổ quát “token client_credentials luôn có `sub` bằng `client_id`”.** AS có thể cấp hoặc bỏ `sub` theo profile và chính sách. Cần một hợp đồng rõ cách phân biệt **end-user principal** với **application principal**.

Một token có `client_id` không có nghĩa đang đại diện cho một người dùng cụ thể. Quy tắc business owner/tenant phải phản ánh loại chủ thể đã được xác thực.

## 10. `client_id` và principal khác nhau thế nào?

`client_id` trong introspection thường là **OAuth client mà access token được cấp cho/đã yêu cầu token**. `sub` là **subject** có thể là resource owner hoặc thực thể được token biểu diễn.

```text
client_id = storefront-mobile
sub       = orders-user-42

Ý nghĩa:
  storefront-mobile là ứng dụng OAuth.
  orders-user-42 là subject của token.

Không suy:
  client_id == sub
  client_id == caller Resource Server
  client_id == owner của order
```

Một người có thể dùng nhiều OAuth clients; một OAuth client có thể phục vụ nhiều người dùng.

Nếu một API cần hạn chế client applications được phép gọi, có thể kiểm `client_id` **bổ sung** theo chính sách. Nhưng không dùng `client_id` thay cho `sub` khi kiểm “đơn hàng này thuộc user nào”.

Tương tự, `client_id` của token khác với **credential mà RS dùng khi gọi introspection**. RS caller credential là identity/authorization riêng trong kết nối RS–AS.

## 11. Scope authorities: quyền không phải thuộc tính danh tính

Spring Security opaque token support thường map scope từ introspection thành `GrantedAuthority` có prefix `SCOPE_`.

AS trả:

```json
{
  "active": true,
  "sub": "orders-user-42",
  "scope": "orders:read orders:write"
}
```

Khi xác thực thành công, authentication có các authorities như:

```text
SCOPE_orders:read
SCOPE_orders:write
```

Controller/service có thể dùng:

```java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderDto getOrder(String orderId) {
    // Vẫn cần kiểm owner/tenant/ACL.
    return orders.findById(orderId);
}
```

**`hasAuthority("SCOPE_orders:read")` không giống `hasRole("orders:read")`.** Spring có conventions cho role authorities (thường `ROLE_`); dùng đúng quyền đã được provider/converter cấp.

Một token có scope rộng vẫn có thể bị từ chối nếu audience sai hoặc user không sở hữu object được yêu cầu.

## 12. Authorities có thể có nhiều nguồn; đừng tự tạo quyền

Ngoài `SCOPE_`, ứng dụng có thể thêm authorities từ chính sách AS được xác thực, role mapping hoặc kiểm tra nghiệp vụ.

Ví dụ:

```text
Token metadata:
  scope = orders:read
  role  = merchant

Mapped authorities:
  SCOPE_orders:read
  ROLE_MERCHANT (chỉ khi AS contract xác nhận role và mapping được duyệt)
```

**Không tạo `ROLE_ADMIN` từ:**

- Query parameter `?role=admin`.
- Header `X-Role: admin` do client tự gửi.
- Username/email trùng với một tên được hardcode.
- `client_id` xuất hiện trong allowlist nhưng không đủ policy.
- Mọi response `active:true`.

Custom mapping phải làm rõ **nguồn dữ liệu đáng tin**, quyền đã được grant, rule dùng để chuyển đổi và phạm vi hiệu lực. Unit/integration tests cần có negative cases cho claim sai kiểu, role không biết và scope không được cấp.

**Principal xác định “ai”; authorities cho biết “có quyền cấp cao gì”.** Quyền truy cập từng business object vẫn cần kiểm độc lập.

## 13. `getAttributes()` không phải kho PII để lộ ra API

`OAuth2AuthenticatedPrincipal#getAttributes()` chứa metadata mà introspector đã trả/chuẩn hóa.

Ví dụ:

```json
{
  "sub": "orders-sub-89ac",
  "client_id": "storefront-web",
  "scope": ["orders:read"],
  "aud": ["https://api.example.com/orders"],
  "exp": 1893492900,
  "iss": "https://auth.example.com"
}
```

**Lưu ý kiểu dữ liệu:** RFC 7662 định nghĩa `scope` trong HTTP JSON response thường là **chuỗi** phân cách bằng khoảng trắng. Sau Spring introspection conversion, attribute `scope` có thể được biểu diễn thành **collection/list**. Không viết code giả định `principal.getAttribute("scope")` luôn là `String` ở mọi Spring version/profile.

Đối với quyền, ưu tiên:

```java
boolean canRead = authentication.getAuthorities().stream()
    .anyMatch(authority ->
        "SCOPE_orders:read".equals(authority.getAuthority()));
```

hoặc `hasAuthority(...)` trong cấu hình Spring Security. Nếu cần raw scope metadata vì một policy đặc biệt, cần normalize và validate theo AS contract.

**Không serialize toàn bộ `getAttributes()` vào response `/me`**. Attribute map có thể chứa `username`, client details, timestamps, tenant info hoặc confirmation metadata không cần chia sẻ.

## 14. Lấy principal trong Spring MVC bằng @AuthenticationPrincipal

Trong controller Spring MVC, cách gọn là:

```java
package com.example.orders.web;

import java.util.Map;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class MeController {

    @GetMapping("/api/me")
    Map<String, String> me(
            @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {

        if (principal == null) {
            throw new AccessDeniedException("Authentication required");
        }

        Object raw = principal.getAttributes().get("sub");

        if (!(raw instanceof String subject) || subject.isBlank()) {
            throw new AccessDeniedException("Subject required");
        }

        // Chỉ công bố định danh phù hợp chính sách; không trả full attributes.
        return Map.of("subject", subject);
    }
}
```

Giả định:

- `/api/me` được bảo vệ bằng Spring Security resource server chain.
- AS trả `sub` chuỗi đúng hợp đồng và RS chấp nhận identifier này cho người dùng.
- Response `subject` ở đây chỉ là ví dụ; nếu subject là ID nội bộ nhạy cảm, cần cân nhắc **không trả trực tiếp**.
- Đây là ví dụ Servlet MVC; WebFlux có security context semantics khác.

`@AuthenticationPrincipal` lấy principal của Authentication trong context; **nó không tự gọi endpoint introspection**. Authentication được tạo trước đó bởi filter/provider.

## 15. Controller có thể nhận Authentication trực tiếp

Nếu cần cả principal và authorities:

```java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;

@GetMapping("/api/session-info")
public Map<String, Object> sessionInfo(Authentication authentication) {

    if (authentication == null || !authentication.isAuthenticated()) {
        throw new AccessDeniedException("Authentication required");
    }

    if (!(authentication.getPrincipal()
            instanceof OAuth2AuthenticatedPrincipal principal)) {
        throw new AccessDeniedException("Unsupported principal type");
    }

    Object subject = principal.getAttributes().get("sub");

    return Map.of(
        "subjectPresent", subject instanceof String,
        "canReadOrders", authentication.getAuthorities().stream()
            .anyMatch(a -> "SCOPE_orders:read".equals(a.getAuthority()))
    );
}
```

Đoạn ví dụ dùng `Authentication` đã qua resource-server chain. **`authentication.isAuthenticated()` một mình chưa đủ xác định đây là token user hợp lệ cho use case**: Spring Security có anonymous authentication; policy `authenticated()`/authorities và kiểm principal type vẫn cần.

Cần tránh `return authentication;` vì có thể xuất ra token metadata và thông tin không dự định công bố. Trả DTO tối thiểu phù hợp API contract.

## 16. `java.security.Principal` khác `OAuth2AuthenticatedPrincipal`

Một Spring MVC handler có thể nhận:

```java
@GetMapping("/api/principal-name")
Map<String, String> principalName(java.security.Principal principal) {
    if (principal == null) {
        throw new AccessDeniedException("Authentication required");
    }
    return Map.of("name", principal.getName());
}
```

`java.security.Principal` chỉ có contract cơ bản như `getName()`. Nó **không** cung cấp `getAttributes()` hoặc `getAuthorities()` của OAuth principal.

So sánh:

| Tham số controller | Đọc được |
| --- | --- |
| `Principal principal` | Tên principal |
| `Authentication authentication` | Principal, authorities, authentication state, credentials |
| `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal` | OAuth subject name, attributes, authorities của opaque principal |
| `BearerTokenAuthentication bearer` | Token attributes và Authentication APIs nếu request thuộc kiểu này |

Với code thư viện/framework hỗ trợ nhiều authentication types, nhận `Authentication` hoặc `Principal` tổng quát có thể tốt hơn hard cast. Với domain logic cần attribute cụ thể, dùng adapter chuyên trách.

## 17. @AuthenticationPrincipal expression và kiểm kiểu

Annotation hỗ trợ Spring Expression Language để lấy thuộc tính:

```java
@GetMapping("/api/subject")
Map<String, String> subject(
        @AuthenticationPrincipal(expression = "attributes['sub']")
            String subject) {

    if (subject == null || subject.isBlank()) {
        throw new AccessDeniedException("Subject required");
    }

    return Map.of("subject", subject);
}
```

Đây là cách thuận tiện nhưng có tradeoff:

- Gắn logic controller trực tiếp với tên claim và kiểu dữ liệu.
- Dễ trả ID nhạy cảm nếu thiếu API privacy review.
- Không tự kiểm issuer, audience, tenant hoặc claim authenticity; điều đó phải xảy ra trước/đúng contract.
- Nếu principal không đúng kiểu, annotation resolution có thể trả null hoặc báo lỗi tùy cách khai báo, ví dụ `errorOnInvalidType`.

`@AuthenticationPrincipal(errorOnInvalidType = true)` giúp phát hiện kiểu principal không đúng theo cấu hình annotation. Tuy nhiên việc fail fast kiểu dữ liệu **không thay thế** bảo vệ endpoint hoặc domain authorization.

Với ứng dụng lớn, một `CurrentCaller` adapter/typed identity service thường dễ kiểm thử và quản lý hơn việc rải chuỗi `"sub"` khắp các controller.

## 18. Không đồng nhất Authentication principal với JPA User

Một anti-pattern:

```java
User user = (User) authentication.getPrincipal();
```

Code này thường phù hợp một số hình thức Spring Security username/password login khi principal được tùy biến, nhưng **không đúng mặc định** cho opaque token.

Trong Resource Server:

```text
Authentication.getPrincipal()
    -> OAuth2AuthenticatedPrincipal
    -> attributes từ AS introspection

Repository/database:
    -> UserEntity / CustomerEntity / MerchantEntity
```

Nếu ứng dụng cần JPA user:

1. Lấy subject/tenant đã được AS xác nhận.
2. Ánh xạ sang internal user ID bằng bảng liên kết có quyền truy cập.
3. Tải đúng entity theo tenant và business policy.
4. Không tìm user bằng email chưa xác minh chỉ vì có cùng tên.
5. Không coi việc tìm thấy DB entity là chứng minh Bearer token hợp lệ.

**Security principal và domain entity có vòng đời khác nhau.** Principal tồn tại theo request/authentication; domain entity có thể bị cập nhật, khóa, chuyển tenant hoặc xóa.

## 19. Identity adapter: đưa principal thành kiểu dữ liệu nghiệp vụ rõ ràng

Một hướng tốt là cô lập parsing claims vào một adapter:

```java
package com.example.orders.security;

import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.stereotype.Component;

record UserCaller(String issuer, String tenantId, String subject) {}

@Component
final class CurrentUserCaller {

    UserCaller require(Authentication authentication) {
        if (authentication == null
                || !(authentication.getPrincipal()
                    instanceof OAuth2AuthenticatedPrincipal principal)) {
            throw new AccessDeniedException("User authentication required");
        }

        String subject = requiredString(principal, "sub");
        String tenant = requiredString(principal, "tenant_id");
        String issuer = requiredString(principal, "iss");

        return new UserCaller(issuer, tenant, subject);
    }

    private static String requiredString(
            OAuth2AuthenticatedPrincipal principal, String key) {

        Object raw = principal.getAttributes().get(key);

        if (!(raw instanceof String value) || value.isBlank()) {
            throw new AccessDeniedException("Required identity attribute missing");
        }

        return value;
    }
}
```

**Quan trọng: đây là adapter minh họa**, không phải validator OAuth hoàn chỉnh:

- `tenant_id` là **trường mở rộng do AS/RS thỏa thuận**, không phải field bắt buộc của RFC 7662.
- `iss` cũng là optional theo RFC 7662; nếu AS không trả `iss`, issuer phải được ràng buộc qua endpoint/trust configuration và adapter lấy issuer từ nguồn đáng tin đó.
- Không để client tự gửi `tenant_id` rồi lấp vào principal.
- Adapter nên chỉ chạy **sau** authentication thành công và audience/issuer policy đã được kiểm.
- Với machine token không có `sub` kiểu user, method phải từ chối theo endpoint user-only; cần adapter khác cho machine callers.

Đặc điểm tích cực: code nghiệp vụ làm việc với `UserCaller` đã được validate, thay vì trực tiếp cast `Object`/đọc `Map` ở mọi nơi.

## 20. Owner và tenant: kiểm quyền trên một đơn hàng cụ thể

Giả sử token hợp lệ có:

```text
principal.sub       = orders-sub-7f3d
principal.tenant_id = tenant-A
authorities         = SCOPE_orders:read
audience            = Orders API
```

Client gọi:

```http
GET /api/orders/999 HTTP/1.1
Authorization: Bearer <opaque-token>
```

Đúng flow:

1. Xác thực token qua introspection.
2. Kiểm audience Orders, issuer và thời hạn.
3. Kiểm `SCOPE_orders:read`.
4. Lấy `UserCaller` từ principal đã xác thực.
5. Query order theo ID + subject + tenant; **không** tin subject do request body/query cung cấp.
6. Trả order nếu thuộc quyền caller, nếu không từ chối.

Ví dụ SQL:

```sql
SELECT id, tenant_id, owner_subject, total_amount
FROM orders
WHERE id = :order_id
  AND tenant_id = :trusted_tenant_id
  AND owner_subject = :trusted_subject_id;
```

Các giá trị `trusted_tenant_id` và `trusted_subject_id` phải được lấy từ **identity contract được xác thực**, không từ `?tenant=tenant-A` hay `X-User-Id` của Internet client.

Nếu subject từ AS là pseudonym khác với ID DB, cần một mapping được quản lý rõ. Không so bừa user ID global với pseudonym theo RS.

## 21. Có cần @PreAuthorize không?

Có thể kết hợp route và method security:

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfig {
}
```

Một service:

```java
@Service
class OrderReadService {

    @PreAuthorize(
        "hasAuthority('SCOPE_orders:read') " +
        "and @orderPermission.canRead(authentication, #orderId)"
    )
    public OrderDto read(String orderId) {
        return orderRepository.loadOrderDto(orderId);
    }
}
```

`orderPermission` là bean application tự viết, kiểm principal/tenant/owner theo contract và không chỉ nhìn token scope. Đây là ví dụ để minh họa **hai lớp quyền**:

- Authority `SCOPE_orders:read` cho phép nhóm hành động đọc.
- `orderPermission.canRead(...)` quyết định đối tượng cụ thể có thuộc caller không.

Lưu ý `#orderId` trong SpEL phụ thuộc cơ chế phát hiện tên tham số của Spring/Java (compiler `-parameters` hoặc annotation thích hợp). Test phải xác nhận method security hoạt động thật; self-invocation bên trong cùng bean có thể không chạy qua proxy method security theo kiểu proxy mặc định.

## 22. Application principal: luồng client_credentials không có user

Trong một API service-to-service:

```text
payment-worker -> Orders API
OAuth grant = client_credentials
scope = orders:reconcile
aud = Orders API
```

Introspection có thể trả:

```json
{
  "active": true,
  "client_id": "payment-worker",
  "scope": "orders:reconcile",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893492900
}
```

Không thể áp adapter `CurrentUserCaller.require(...)` nếu AS không có `sub` cho token này. Nhưng **không nên tự gán `sub = payment-worker` ở client**.

Thiết kế riêng:

- Xác định endpoint machine-only (ví dụ `/api/internal/reconcile`).
- AS/RS contract khai báo cách xác định **application caller** (client_id, authorized party, grant type nếu profile cung cấp, hoặc dedicated audience).
- Kiểm `client_id` từ introspection, không lấy từ request header tự khai.
- Kiểm scope riêng `orders:reconcile` và client allowlist/attestation nếu cần.
- Không cấp quyền đọc đơn hàng theo “chủ tài khoản người dùng” khi không có user identity.
- Không gộp mọi machine clients thành cùng một subject giả.

**Đừng viết `principal.getName() == "payment-worker"` rồi kết luận đó luôn là user hoặc AS grant type.** Phải có identity contract tách user/app rõ.

## 23. User token, service token và delegated token

Ba ngữ cảnh dễ nhầm:

| Ngữ cảnh | `sub` thường biểu diễn | `client_id` | Điểm cần kiểm |
| --- | --- | --- | --- |
| User delegated access | End-user hoặc subject theo RS | App OAuth | Scope, aud, user owner/tenant |
| Machine-to-machine | Có thể vắng, hoặc một service principal theo AS profile | Service OAuth client | Client entitlement, audience, service scope |
| On-behalf-of/token exchange | User hoặc actor/delegation theo profile | Downstream client | Delegation boundaries, token exchange, correct audience |

Trong token exchange (RFC 8693), metadata có thể có actor/delegation context theo profile. **Không mặc định chỉ có một `sub` đủ mô tả mọi chain ủy quyền.**

Để giảm token substitution, downstream service nên nhận token được phát cho **audience của chính nó**, không lặng lẽ dùng một token upstream chỉ vì principal name giống nhau.

Nếu RS định nghĩa `UserCaller` và `ServiceCaller` riêng, authorization code dễ đọc và giảm nguy cơ lấy một machine token để qua endpoint dành cho user.

## 24. Vì sao audience, issuer, scope và thời gian phải đi cùng principal?

Một principal có `sub` hợp lệ **không tự chứng minh token được cấp cho API hiện tại**.

Ví dụ attacker có token:

```json
{
  "active": true,
  "sub": "orders-sub-7f3d",
  "scope": "billing:read",
  "aud": ["https://api.example.com/billing"],
  "iss": "https://auth.example.com",
  "exp": 1893492900
}
```

Nếu Orders RS chỉ lấy `sub` rồi cho truy cập, nó có thể chấp nhận **token của Billing**.

Một RS cần contract:

- **Issuer:** AS thuộc trust set của Orders/tenant.
- **Audience:** token được phát cho Orders.
- **Scope/authority:** token có quyền cụ thể đối với endpoint.
- **Expiry/not-before/revocation:** token usable tại thời điểm request theo AS/policy.
- **Sender constraint:** nếu token bound DPoP/mTLS thì RS phải xác minh proof/certificate tương ứng.
- **Business ACL:** subject/tenant có quyền trên dữ liệu cụ thể.

**Không trộn kiểm danh tính principal với kiểm tính hợp lệ của token.** Principal chỉ đáng tin sau khi toàn bộ điều kiện authn tối thiểu được đáp ứng.

## 25. Khác biệt `active:true` với Authentication thành công

Có thể phân thành các tầng:

```text
AS introspection active=true
    |
    v
RS verifies issuer/audience/required claim contracts
    |
    v
Authentication established with principal + authorities
    |
    v
HTTP/method authorization
    |
    v
Domain owner/tenant/ACL
    |
    v
Business resource access
```

Nếu AS trả `active:true` nhưng RS cần `aud` mà field vắng, **không được tạo một principal có đầy đủ quyền bằng cách tự bù audience**. Có thể để custom introspector/validator từ chối trước khi provider trả Authentication.

Nếu principal đã xác thực nhưng thiếu scope, authorization thường trả `403` theo Bearer policy. Nếu token bị AS xác nhận `active:false`, request thường không có Authentication thành công và trả `401`.

Không dùng exception “invalid user” thay cho AS outage. Timeout không chứng minh bearer token inactive, nhưng RS vẫn phải **fail closed**.

## 26. Custom OpaqueTokenIntrospector để kiểm hợp đồng principal

Một ứng dụng có thể dùng decorator để kiểm metadata và chỉ nhận token đúng Orders:

```java
package com.example.orders.security;

import java.util.Collection;
import java.util.Objects;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersIntrospector implements OpaqueTokenIntrospector {

    private static final String AUDIENCE =
        "https://api.example.com/orders";

    private final OpaqueTokenIntrospector delegate;

    public OrdersIntrospector(OpaqueTokenIntrospector delegate) {
        this.delegate = Objects.requireNonNull(delegate);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);

        Object aud = principal.getAttributes().get("aud");

        boolean allowed =
            (aud instanceof String value && AUDIENCE.equals(value)) ||
            (aud instanceof Collection<?> values && values.contains(AUDIENCE));

        if (!allowed) {
            throw new BadOpaqueTokenException("Unacceptable audience");
        }

        return principal;
    }
}
```

Decorator này:

- Dựa vào **delegate đã thực hiện introspection thật**.
- Kiểm đúng audience (string hoặc collection).
- Fail closed khi `aud` thiếu/sai.
- Giữ nguyên principal/authorities do AS + parser cung cấp khi qua kiểm.

**Ví dụ chưa phải production implementation đầy đủ.** Cần issuer, tenant, time/sender-binding validation theo contract; `sub` có thể là optional với machine tokens. Nếu AS chỉ trả metadata audience đã được lọc theo caller mà không có `aud`, phải có alternative contract được kiểm chứng; không bỏ validation vô điều kiện.

## 27. Tùy chỉnh principal nhưng không tự tăng quyền

Đôi khi cần một tên principal thân thiện với service hoặc subject pseudonym đã được AS xác nhận.

`DefaultOAuth2AuthenticatedPrincipal` cho phép tạo principal từ name, attributes và authorities:

```java
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

OAuth2AuthenticatedPrincipal original = delegate.introspect(token);

// Tên phải lấy từ dữ liệu đã được AS xác minh và mapping được phê duyệt.
Object raw = original.getAttributes().get("sub");
if (!(raw instanceof String sub) || sub.isBlank()) {
    throw new BadOpaqueTokenException("Required subject missing");
}

OAuth2AuthenticatedPrincipal mapped =
    new DefaultOAuth2AuthenticatedPrincipal(
        sub,
        original.getAttributes(),
        original.getAuthorities()
    );
```

Code này có mục tiêu **giữ đúng authorizations đã có**, không tự phát authority mới. Nó thích hợp cho một user-only RS bắt buộc `sub`; không áp mù quáng cho mọi `client_credentials` token.

Không dùng:

```java
new DefaultOAuth2AuthenticatedPrincipal(
    "admin",
    original.getAttributes(),
    List.of(new SimpleGrantedAuthority("ROLE_ADMIN"))
);
```

chỉ vì client gửi `?asAdmin=true` hoặc vì principal thiếu subject. Đây là **security escalation** do ứng dụng tự tạo.

Một cách tốt hơn khi cần identity domain riêng là giữ security principal chuẩn và tạo typed adapter cho nghiệp vụ, tránh thay đổi authentication object toàn cục.

## 28. Lấy nguyên SecurityContext qua @CurrentSecurityContext

Trong Spring MVC, có thể dùng annotation:

```java
import org.springframework.security.core.annotation.CurrentSecurityContext;
import org.springframework.security.core.context.SecurityContext;

@GetMapping("/api/context-demo")
Map<String, Object> context(
        @CurrentSecurityContext SecurityContext securityContext) {

    Authentication auth = securityContext.getAuthentication();

    if (auth == null) {
        throw new AccessDeniedException("Authentication required");
    }

    return Map.of(
        "principalNamePresent", auth.getName() != null,
        "authenticated", auth.isAuthenticated()
    );
}
```

Đây là ví dụ đọc ngữ cảnh chứ **không nên public một endpoint debug `/api/context-demo` trong production**. Tùy principal và policy, `auth.getName()` có thể là định danh nhạy cảm.

So với `@AuthenticationPrincipal`:

- `@AuthenticationPrincipal` thích hợp khi chỉ cần principal.
- `Authentication` thích hợp khi cần cả authorities/loại authentication.
- `@CurrentSecurityContext` thích hợp khi cần full context vì lý do kỹ thuật rõ ràng.

Không return `securityContext` hoặc `authentication` trực tiếp ra JSON.

## 29. Anonymous Authentication và `isAuthenticated()`

Một lỗi rất phổ biến:

```java
if (authentication != null && authentication.isAuthenticated()) {
    return sensitiveData;
}
```

Ở một số Spring Security configurations, **AnonymousAuthenticationToken** có thể có `isAuthenticated() == true` theo semantics của token type, dù người dùng chưa thực sự đăng nhập bằng Bearer token.

Vì vậy:

- Để chặn request unauthenticated, dùng `authenticated()`/`isAuthenticated()` theo **authorization DSL của Spring** thay vì tự viết boolean gate.
- Ở endpoint chỉ dành cho opaque bearer, kiểm loại Authentication phù hợp hoặc dùng một typed caller adapter được tích hợp với chain.
- Dùng `hasAuthority("SCOPE_...")` khi thao tác yêu cầu quyền.
- Không coi anonymous principal name (ví dụ `anonymousUser`) là `sub` thật.
- Nếu cần phân biệt user và service caller, dùng policy xác thực đã được kiểm chứng, không chỉ `isAuthenticated()`.

Câu hỏi quan trọng là **“authentication loại nào, từ nguồn nào, quyền nào, cho audience nào?”**, không chỉ một boolean.

## 30. Principal và xử lý HTTP 401/403

| Tình huống | Authentication/principal | Phản hồi điển hình |
| --- | --- | --- |
| Không có Bearer token ở API yêu cầu authenticated | Không có Bearer principal hợp lệ | `401` |
| Token inactive/revoked/expired | Không tạo principal đã xác thực | `401 invalid_token` theo handler |
| Token đúng nhưng `aud` sai | Validator từ chối Authentication | Thường `401` nếu coi token không acceptable |
| Token active, principal đúng nhưng thiếu scope | Principal hợp lệ; authorization thiếu | `403 insufficient_scope` khi phù hợp |
| Scope đủ nhưng sai owner/tenant | Principal hợp lệ; domain ACL từ chối | `403` hoặc `404` theo privacy policy |
| Introspection AS timeout | Không thể xác minh principal đáng tin | Fail closed; HTTP cụ thể tùy error mapping |
| RS introspection credential sai | Lỗi RS–AS, không phải user token revoke | Lỗi hạ tầng, không fail open |

Không luôn trả `401 invalid_token` cho bất cứ lỗi hệ thống nào. Nếu AS outage, không có bằng chứng token inactive; nhưng cũng **không được tạo principal giả để tiếp tục**.

Lỗi phản hồi công khai không nên chứa `sub`, raw token, `client_id` nhạy cảm, full scope, AS client secret hoặc thông tin tenant khác.

## 31. SecurityContextHolder trong Servlet request

Spring Security thường dùng `SecurityContextHolder` (mặc định dựa trên thread-local trong Servlet) để đưa Authentication đến các component chạy trong request.

```text
Request R1:
  Bearer T1 -> AS active=true -> principal sub=A
  SecurityContext contains Authentication(A)
  Controller handles order for A
  Framework clears context after request

Request R2:
  Bearer T2 -> AS active=true -> principal sub=B
  SecurityContext contains Authentication(B)
```

Không dùng:

```java
public static Authentication LAST_AUTHENTICATION;
```

hoặc biến mutable singleton để lưu principal mới nhất. Các request chạy đồng thời có thể lẫn danh tính và gây rò dữ liệu.

**SecurityContext là request execution context, không phải session người dùng vĩnh viễn.** Khi Resource Server dùng Bearer token stateless, mỗi request cần được xác thực theo token và chính sách cache/introspection, không lấy một principal cũ từ biến toàn cục.

## 32. Async tasks và thread propagation

Khi xử lý `@Async`, `CompletableFuture`, executor pool hoặc custom thread:

- Spring Security context của Servlet thread **không tự động** có ở mọi thread mới.
- Context có thể được propagate qua `DelegatingSecurityContextExecutor` hoặc cơ chế tích hợp được hỗ trợ.
- Sao chép principal vào async work không tự đảm bảo token còn hợp lệ ở thời điểm công việc thực hiện.
- Không capture raw `Authentication` lâu dài trong job queue chứa credentials.
- Tránh để thread-pool worker giữ principal từ request trước vì context cleanup sai.
- Với job dài, nên truyền **định danh nghiệp vụ tối thiểu** và ủy quyền thực thi ở thời điểm chạy theo policy.

Ví dụ tốt hơn cho một background job:

```json
{
  "job_type": "export_orders",
  "request_id": "req-4d92",
  "tenant_ref": "tenant-A",
  "requested_by_subject_ref": "orders-sub-7f3d"
}
```

Job payload này **không chứa raw access token**. Worker phải xác thực nguồn tạo job, kiểm quyền theo trust contract và tránh coi một subject ID nằm trong queue là đủ chứng minh authorization nếu queue có thể bị sửa hoặc dùng lại.

## 33. Reactive WebFlux: principal nằm trong Reactor context

Các khái niệm principal/authorities vẫn tồn tại trong Spring WebFlux, nhưng không nên dùng `SecurityContextHolder` thread-local theo giả định Servlet.

| Khái niệm | Servlet MVC | Reactive WebFlux |
| --- | --- | --- |
| Security chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Introspector | `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| Principal access | `@AuthenticationPrincipal`, `Authentication`, `SecurityContextHolder` | `@AuthenticationPrincipal`, Reactor SecurityContext |
| Context propagation | Servlet thread / delegates | Reactor subscriber context |
| Test HTTP | `MockMvc` | `WebTestClient` |

Ví dụ controller reactive:

```java
@GetMapping("/api/me")
Mono<Map<String, String>> me(
        @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {

    Object raw = principal == null ? null : principal.getAttributes().get("sub");

    if (!(raw instanceof String subject) || subject.isBlank()) {
        return Mono.error(new AccessDeniedException("Subject required"));
    }

    return Mono.just(Map.of("subject", subject));
}
```

Snippet giả định có imports/`@RestController` và reactive security chain phù hợp. Nó **không** làm `BearerTokenAuthenticationFilter` của Servlet chạy trong WebFlux.

## 34. Opaque principal và BFF/session authentication

Một Backend for Frontend (BFF) có thể:

1. Nhận OAuth authorization code, đổi token phía server.
2. Giữ opaque access/refresh token trong backend/session storage được bảo vệ.
3. Cấp browser một secure session cookie riêng.
4. Gọi Resource Server thay browser, gửi access token của grant phù hợp.

Trong kiến trúc này:

```text
Browser -> BFF:
  Authentication của browser có thể là session principal BFF.

BFF -> Orders RS:
  Authentication của Orders RS là opaque bearer principal
  lấy từ introspection.
```

**Không mặc định hai principal objects giống nhau** hoặc có chung lifecycle. BFF session principal có thể là `UserDetails` hoặc custom session principal; Orders RS vẫn nhận `OAuth2AuthenticatedPrincipal` qua Bearer authentication.

Nếu BFF muốn truyền identity cho downstream, nên dùng **access token được cấp đúng audience** thay vì đặt `X-User-Id` do BFF/frontend tự khai mà không có bảo vệ trust boundary.

## 35. Quyền riêng tư: principal có thể tạo khả năng liên kết giữa APIs

Giả sử AS trả cùng `sub` toàn cục:

```text
Orders RS principal: sub=global-user-42
Billing RS principal: sub=global-user-42
Health RS principal:  sub=global-user-42
```

Nhiều RS có thể dùng `sub` để nối hoạt động của cùng người dùng. Nếu không cần correlation, AS có thể dùng **service-specific/pairwise subject identifiers** theo RFC 7662 privacy considerations:

```text
Orders RS principal: sub=orders-user-68cf
Billing RS principal: sub=billing-user-901a
Health RS principal:  sub=health-user-b2e1
```

**Pseudonymous không có nghĩa anonymous tuyệt đối.** Mỗi RS vẫn có thể gắn pseudonym với hồ sơ người dùng của nó; AS vẫn biết mapping. Cần RBAC, retention và purpose limitation.

Đừng dùng email, số điện thoại hoặc `username` làm primary principal name khi không cần. `username` là field tùy chọn và có thể là PII.

Nếu cần liên kết có kiểm soát giữa các RS, nên dùng một mapping service được phân quyền thay vì dùng chung một global `sub` chỉ để tiện join logs.

## 36. Logging và tracing Authentication principal an toàn

Không dùng:

```java
logger.info("authentication={}", authentication);
logger.info("principal={}", authentication.getPrincipal());
logger.info("attributes={}", principal.getAttributes());
logger.info("credentials={}", authentication.getCredentials());
```

Vì `Authentication` có thể chứa token credentials, attributes có thể có PII/client/scope/audience và `toString()` không phải API được thiết kế để đảm bảo redaction theo chính sách bảo mật.

Log nên dựa trên **sự kiện ít dữ liệu**:

```json
{
  "event": "api_authorization_result",
  "resource": "orders-api",
  "route": "/api/orders/{id}",
  "result": "denied",
  "reason_category": "owner_mismatch",
  "correlation_id": "req-4d92",
  "caller_kind": "end_user"
}
```

Nếu cần nối các events theo chủ thể, dùng subject reference/fingerprint đã được phê duyệt, HMAC salt/key bảo vệ và retention ngắn. Không đưa raw `sub` có tính liên kết lâu dài thành **metric labels** có cardinality cao.

**Không log raw bearer token, refresh token, Authorization header, introspection client secret hoặc toàn bộ JSON introspection response.**

## 37. Caching, revocation và principal cũ

Opaque token hữu ích vì AS có thể trả `active:false` sau revocation. Nhưng nếu RS cache principal/introspection response:

```text
10:00  RS introspects T -> active=true, principal A.
10:01  AS revokes T.
10:02  RS cache still returns principal A within TTL.
10:05  Cache expires, introspection returns active=false.
```

Một principal đã được cache là **ảnh chụp trạng thái xác thực tại thời điểm trước**. Không vì đã tạo object `OAuth2AuthenticatedPrincipal` mà coi token luôn hợp lệ.

Cache policy cần:

- TTL ≤ thời gian access token còn hạn nếu AS trả `exp`.
- TTL phù hợp revocation SLO và privacy retention.
- Không cache `active:true` vô hạn để chống AS outage.
- Invalidation event hoặc purge khi revoke nếu kiến trúc có.
- Phân vùng theo issuer, Resource Server, tenant và policy version.
- Không dùng raw token làm key/log; nếu cần lookup, dùng HMAC fingerprint có bảo vệ.
- Không reuse principal của Orders cho Billing nếu AS trả metadata per-RS.

**SecurityContextHolder tự nó không phải token cache xuyên requests.** Nếu có stale principal, thường cần xem xét custom cache, session persistence, gateway hoặc downstream principal propagation.

## 38. Sender-constrained token: principal không đủ chứng minh possession

Một opaque token có thể là **Bearer** hoặc **sender-constrained** (DPoP/mTLS).

Ví dụ introspection DPoP-bound:

```json
{
  "active": true,
  "sub": "orders-user-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "cnf": {
    "jkt": "<public-key-thumbprint>"
  }
}
```

RS cần:

- DPoP: kiểm signed proof, method/URI, `ath`, nonce/freshness, `jti` và key thumbprint `cnf.jkt`.
- mTLS: kiểm peer client certificate đáng tin và `cnf.x5t#S256`.
- Sau đó mới dùng principal/authorities cho business authorization.

**Có principal với `active:true` không đồng nghĩa request đã chứng minh sở hữu private key.** `BearerTokenAuthenticationFilter` và opaque introspection mặc định không tự thực hiện toàn bộ DPoP/mTLS sender binding.

Nếu token được AS cấp như sender-constrained, không nhận nó như bearer chỉ để giữ tương thích.

## 39. Kiểm thử principal bằng Spring Security Test

Để kiểm controller/method security nhanh, Spring Security Test hỗ trợ `opaqueToken()`:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

OAuth2AuthenticatedPrincipal principal =
    new DefaultOAuth2AuthenticatedPrincipal(
        "orders-user-42",
        Map.of(
            "sub", "orders-user-42",
            "tenant_id", "tenant-A",
            "aud", List.of("https://api.example.com/orders")
        ),
        List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
    );

mvc.perform(get("/api/orders/123")
        .with(opaqueToken().principal(principal)))
   .andExpect(status().isOk());
```

**`opaqueToken()` không gọi HTTP introspection**. Nó dựng Authentication cho test; phù hợp test authorization theo principal đã được tạo trước, **không** chứng minh token được AS chấp nhận.

Để test filter/provider/introspector thật hơn:

- Gửi HTTP `Authorization: Bearer test-token` qua `MockMvc`.
- Mock bean `OpaqueTokenIntrospector`, trả `OAuth2AuthenticatedPrincipal` được kiểm soát.
- Assert `verify(introspector).introspect("test-token")`.
- Dùng WireMock/MockWebServer khi muốn kiểm HTTP RFC 7662.
- Test AS `active:false`, sai audience, thiếu `sub` và lỗi AS.

## 40. Ma trận kiểm thử Authentication principal

| Case | Input/condition | Kết quả mong đợi |
| --- | --- | --- |
| 1 | Opaque token `active:true`, `sub` hợp lệ | Principal có subject đã xác minh |
| 2 | `active:false` | Không tạo principal authenticated |
| 3 | Token unknown/revoked | Không truy cập API |
| 4 | Introspection AS timeout | Không tạo principal tùy tiện; fail closed |
| 5 | AS client credential sai | Lỗi RS–AS, không coi user token revoked |
| 6 | `sub` vắng ở endpoint user-only | Bị từ chối |
| 7 | `sub` vắng ở endpoint machine-only, contract cho phép | Dùng service identity hợp lệ theo policy |
| 8 | `sub` sai kiểu/rỗng | User caller adapter từ chối |
| 9 | `client_id` đúng nhưng `sub` sai | Không dùng client_id làm user |
| 10 | Scope chỉ `orders:read` | Chỉ có quyền đọc tương ứng |
| 11 | Scope thiếu `orders:write` | POST viết bị từ chối |
| 12 | Authorities có thêm `FACTOR_BEARER` trên Spring 7 | Test không assert exact list tùy phiên bản |
| 13 | Token đúng `sub` nhưng audience Billing | Orders từ chối |
| 14 | Token đúng `sub` nhưng issuer lạ | Từ chối |
| 15 | Token đúng scope/audience nhưng tenant khác | Từ chối |
| 16 | Token đúng scope/tenant nhưng order owner khác | Từ chối |
| 17 | `authentication.getPrincipal()` là kiểu ngoài dự kiến | Không cast vô điều kiện |
| 18 | `@AuthenticationPrincipal` nhận principal đúng | Controller nhận đúng attributes |
| 19 | Controller trả raw `getAttributes()` | Privacy test phát hiện lỗi |
| 20 | Controller trả `getCredentials()` | Security test phát hiện token leak |
| 21 | HTTP header `X-User-Id` khác `sub` | Không tin client header |
| 22 | Anonymous authentication | Không được coi là Bearer principal user |
| 23 | Hai Servlet requests A và B | Không leak principal giữa requests |
| 24 | Async task sử dụng context | Propagation/clear theo policy |
| 25 | Principal cached sau revoke | Không vượt TTL/revocation SLO |
| 26 | Cùng token qua hai RS khác nhau | Không trộn metadata per-RS |
| 27 | Pairwise `sub` của Orders/Billing | Không đòi giá trị giống nhau |
| 28 | Machine token gọi user-only endpoint | Từ chối |
| 29 | User token gọi machine-only endpoint | Từ chối nếu policy yêu cầu client grant riêng |
| 30 | DPoP-bound token không có proof | Từ chối khi sender binding required |
| 31 | mTLS-bound token sai cert | Từ chối |
| 32 | WebFlux reactive principal | Test bằng `WebTestClient`/Reactor context |
| 33 | `opaqueToken()` mock test | Chỉ chứng minh authorization, không introspection |
| 34 | Mock introspector + Bearer header | Kiểm wiring filter/provider thật |
| 35 | AS HTTP stub `active:false` | Provider không dựng Authentication thành công |
| 36 | Logs/metrics nhận principal | Không chứa raw token/PII ngoài policy |

Với các case dùng dữ liệu nghiệp vụ, cần kiểm cả HTTP status **và** nội dung/owner của response. Một endpoint trả `200` nhưng truy xuất order của tenant khác là lỗi dù mock principal có đúng `sub`.

## 41. Những lỗi triển khai thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Cast principal thành `UserDetails` trong opaque RS | ClassCastException hoặc null | Dùng `OAuth2AuthenticatedPrincipal`/adapter |
| Cast thành `Jwt` chỉ vì Bearer scheme | Nhầm JWT và introspection | Xem authentication type/verification strategy |
| Coi `getName()` luôn là end-user ID | Sai với client_credentials/AS profile khác | Contract cho `sub`/subject kind |
| Dùng `client_id` làm owner of order | Một OAuth client đại diện nhiều user | Kiểm `sub` + tenant + ACL |
| Chỉ kiểm `isAuthenticated()` | Có thể nhầm anonymous authentication | Spring authz rules, principal type, authorities |
| Coi `sub` có nghĩa mọi endpoint được phép | IDOR/BOLA | Scope, audience, owner/tenant |
| Bỏ audience check vì principal name đúng | Token substitution | AS/RS resource binding |
| Dùng `hasRole("orders:read")` cho scope | Sai mapping authority | `hasAuthority("SCOPE_orders:read")` |
| Map mọi `active:true` thành `ROLE_ADMIN` | Privilege escalation | Allowlist mapping từ metadata tin cậy |
| Trả `principal.getAttributes()` ra client | Metadata privacy leakage | DTO tối thiểu |
| Log `authentication` hoặc `credentials` | Có thể lộ bearer token | Structured redacted logging |
| Không kiểm thiếu `sub` ở user endpoint | Dữ liệu mồ côi hoặc mix identity | Fail closed ở user adapter |
| Hardcode subject toàn cục qua tenants | Cross-tenant identity confusion | Namespace issuer/tenant/RS |
| Cache principal vô hạn | Token revoked còn usable | TTL, invalidation và contract |
| Dùng static/global principal | Cross-request user leak | SecurityContext lifecycle chuẩn |
| Truyền raw Authentication trong job queue | Token/PII leak và auth stale | Job identity tối thiểu + reauthorize |
| Chỉ test `opaqueToken()` | Bỏ qua AS introspection path | HTTP stub + Bearer filter tests |
| Coi có `cnf` là đã xác minh DPoP | Token replay vẫn có thể xảy ra | Kiểm proof/certificate đúng chuẩn |

## 42. Checklist production cho Authentication principal

### Principal contract

- [ ] Biết chính xác Authentication type của opaque Resource Server.
- [ ] `OAuth2AuthenticatedPrincipal` được tạo từ introspection đáng tin.
- [ ] Phân biệt user/app/delegation subject.
- [ ] `getName()` chỉ dùng làm identity khi contract bảo đảm.
- [ ] `sub`/`client_id`/`tenant_id` có semantics rõ.
- [ ] Không cast mặc định thành `UserDetails` hoặc `Jwt`.
- [ ] Không coi scope string là subject identity.

### Authentication và authorization

- [ ] AS introspection dùng TLS/credential riêng, `active` được kiểm.
- [ ] Issuer, audience, expiry, `nbf`, revocation theo contract.
- [ ] Sender binding DPoP/mTLS được thực thi nếu token bound.
- [ ] Authorities map từ scopes/quyền đã xác minh, không tự tạo admin.
- [ ] HTTP/method security kiểm `SCOPE_` đúng.
- [ ] Service kiểm owner/tenant/ACL từ identity đáng tin.
- [ ] API xử lý machine-only tokens bằng policy riêng.
- [ ] Thiếu principal/subject/required attributes thì fail closed.

### Runtime, privacy và tests

- [ ] Không return `Authentication`, raw attributes hoặc credentials từ controller.
- [ ] Không log raw token, `Authorization`, AS credential hay full principal.
- [ ] SecurityContext không leak giữa requests/threads.
- [ ] Async jobs không giữ bearer token lâu dài.
- [ ] Introspection cache có TTL/partition và revoke handling.
- [ ] Có test `opaqueToken()` cho controller/method rules.
- [ ] Có test raw Bearer header với mock introspector/AS HTTP stub.
- [ ] Có negative tests: wrong audience, wrong tenant, wrong owner, no `sub`.
- [ ] Test user vs app principal không lẫn quyền.
- [ ] Test sender-constrained token nếu ứng dụng hỗ trợ.
- [ ] Kiểm phiên bản Spring Security cho authority factor/converter changes.

## 43. Câu hỏi tự kiểm tra

**1. Authentication principal là gì?**  
Là đối tượng đại diện cho chủ thể trong `Authentication` đã được hệ thống xác thực theo trust contract.

**2. Với opaque token trong Spring Security, principal mặc định có kiểu gì?**  
Thông thường là `OAuth2AuthenticatedPrincipal`, nằm trong `BearerTokenAuthentication`.

**3. `getName()` có luôn là email hoặc ID người dùng không?**  
Không. Nó thường dựa vào `sub` nếu có; semantics phụ thuộc AS profile và loại token.

**4. `getCredentials()` có phải nơi lấy user ID không?**  
Không. Đây là dữ liệu bằng chứng xác thực, có thể liên quan access token và cần được bảo vệ.

**5. `getAuthorities()` dùng để làm gì?**  
Chứa những quyền cấp cao như `SCOPE_orders:read` để HTTP/method authorization kiểm.

**6. `sub` và `client_id` có giống nhau không?**  
Không. `sub` mô tả subject; `client_id` mô tả OAuth client liên quan việc cấp token.

**7. Khi gọi `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal`, Spring có gọi AS lần nữa không?**  
Không vì annotation; nó chỉ lấy principal từ Authentication đã được thiết lập trong request.

**8. Khi nào dùng `Authentication` thay vì chỉ principal?**  
Khi cần thêm authorities, loại Authentication hoặc trạng thái xác thực.

**9. Tại sao principal đúng nhưng token của Billing không được gọi Orders?**  
Vì audience/resource constraint phải khớp Orders; subject giống nhau không cho phép token substitution.

**10. Vì sao có scope `orders:read` vẫn không được đọc mọi order?**  
Còn phải kiểm owner, tenant và ACL từng tài nguyên.

**11. `client_credentials` token có luôn `sub` là một người không?**  
Không. Có thể không có `sub` hoặc `sub` mang semantics service/client theo AS.

**12. Có nên ép máy gọi user-only API bằng cách đặt `sub = client_id` không?**  
Không. Cần policy service caller riêng và AS-authoritative identity contract.

**13. Một controller có nên trả `principal.getAttributes()` để debug không?**  
Không. Metadata có thể tiết lộ PII, tenant, scopes, client và thông tin nhạy cảm.

**14. Có thể dùng `authentication.isAuthenticated()` đơn lẻ làm cổng business authorization không?**  
Không an toàn. Anonymous và các loại Authentication khác có semantics riêng; cần security rules/authority/type/domain checks.

**15. `opaqueToken()` trong MockMvc có kiểm introspection không?**  
Không. Nó inject Authentication giả; cần test Bearer HTTP + introspector/AS riêng.

**16. Vì sao principal cached có thể nguy hiểm sau revocation?**  
Vì nó phản ánh trạng thái cũ và có thể được chấp nhận tới khi TTL/invalidation có hiệu lực.

**17. Pairwise `sub` có lợi gì?**  
Giảm khả năng nối hoạt động của cùng người dùng giữa các Resource Servers.

**18. Spring WebFlux có nên đọc principal từ Servlet ThreadLocal không?**  
Không. Dùng Reactor security context và reactive APIs phù hợp.

**19. Token DPoP-bound có `active:true` và principal đúng là đủ chưa?**  
Chưa. RS phải kiểm proof chữ ký, `ath`, `htm`, `htu`, nonce/replay và key binding.

**20. Nguyên tắc tổng quát khi dùng principal trong ứng dụng là gì?**  
**Chỉ tin metadata đã xác minh; tách danh tính khỏi quyền; kiểm owner/tenant của tài nguyên; không bao giờ công bố credentials.**

## 44. Tài liệu tham khảo

- [Spring Security — Servlet Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): `Authentication`, principal, credentials, authorities và `SecurityContextHolder`.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OAuth2AuthenticatedPrincipal`, `BearerTokenAuthentication`, scope mapping và principal attributes.
- [Spring Security — BearerTokenAuthentication Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/authentication/BearerTokenAuthentication.html): authentication result, verified access token credentials và `getTokenAttributes()`.
- [Spring Security — OAuth2AuthenticatedPrincipal Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/core/OAuth2AuthenticatedPrincipal.html): `getName()`, `getAttributes()`, `getAttribute()` và authorities.
- [Spring Security — Spring MVC Integration](https://docs.spring.io/spring-security/reference/servlet/integrations/mvc.html): `@AuthenticationPrincipal`, expressions, meta-annotation và MVC.
- [Spring Security — Servlet OAuth2 Resource Server Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html): filter, Bearer resolver và authentication flow.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize` và domain authorization.
- [Spring Security — MockMvc OAuth2 Tests](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()` test support và injected authentication.
- [Spring Security — Reactive OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): reactive principal và introspection.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, optional `sub`, `client_id`, `aud`, `scope` và privacy considerations.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): OAuth roles, grant types, resource owners và clients.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer tokens và HTTP challenge.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): resource audience và token substitution prevention.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693.html): delegation, actor và subject tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): audience/scope/credential protection.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): sender-constrained token proof.
- [RFC 8705 — OAuth mTLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): certificate binding.
- [OWASP API Security — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): IDOR/BOLA khi chỉ xác thực mà không kiểm owner/resource.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): ngăn lộ token và metadata trong logs.

> **Ghi nhớ:** Trong Spring Security opaque Resource Server, **principal** mặc định là `OAuth2AuthenticatedPrincipal` nằm trong `BearerTokenAuthentication` đã được tạo sau RFC 7662 introspection. Principal trả lời **“chủ thể nào?”**; authorities trả lời **“có quyền cấp cao nào?”**; credentials là **bằng chứng nhạy cảm không được công bố**. `getName()` có thể dựa vào `sub`, nhưng `sub` không bắt buộc và không phải mọi token đều đại diện end-user. Controller dùng `@AuthenticationPrincipal` hoặc `Authentication` để đọc danh tính đã xác minh; service phải tiếp tục kiểm **issuer, audience, scope, thời hạn, revocation, tenant và owner/ACL** theo contract. **Không biến `active:true` hoặc một principal name thành quyền truy cập mọi tài nguyên**, không dùng `client_id` thay user và không đưa raw Authentication/token metadata vào response/log.
