# Đảm bảo contract custom cho OpaqueTokenIntrospector trong Spring Security

> **Chương:** Custom introspector  
> **Bài học:** Đảm bảo contract custom  
> **Ngữ cảnh:** Spring Boot/Spring Security Resource Server dùng OAuth 2.0 opaque access token và xác minh qua RFC 7662 Token Introspection.  
> **Mục tiêu:** Xác định chính xác **hợp đồng** mà một `OpaqueTokenIntrospector` tùy biến phải giữ; biết cách mở rộng implementation mặc định mà không hạ cấp authentication, scope, audience, issuer, thời hạn, revocation, cache và quyền riêng tư; xây test chứng minh hợp đồng không bị phá vỡ khi AS, thư viện hoặc policy thay đổi.

## 1. “Đảm bảo contract custom” nghĩa là gì?

Trong thiết kế phần mềm, **contract** là tập những cam kết quan sát được giữa một component và các bên dùng nó: đầu vào hợp lệ, đầu ra khi thành công, loại lỗi khi thất bại, tác động phụ, tính an toàn và ranh giới tin cậy.

Đối với `OpaqueTokenIntrospector` của Spring Security, component nhận **chuỗi opaque access token** và trả về `OAuth2AuthenticatedPrincipal` **chỉ sau khi token đã được AS xác minh và đạt điều kiện RS yêu cầu**.

Một custom introspector có thể được viết để:

- Kiểm thêm `aud`/issuer/tenant.
- Lọc hoặc ánh xạ metadata/authorities.
- Giới hạn timeout và retry.
- Bọc cache với TTL có kiểm soát.
- Gọi nhiều AS theo trust configuration.
- Thu thập metrics đã được redaction.
- Áp một contract AS–RS riêng cho một loại workload.

Nhưng nếu tùy biến khiến **token inactive được coi active, lỗi AS thành xác thực thành công hoặc scope thiếu được bổ sung quyền**, component đã **phá vỡ contract bảo mật**.

> Nguyên tắc: **Custom có thể thắt chặt xác thực, thêm kiểm tra hoặc cải thiện vận hành; không được lặng lẽ nới rộng tập token/authority được chấp nhận.**

## 2. Hai contract cùng tồn tại: RFC 7662 và ứng dụng

Không có một contract duy nhất. Có ít nhất hai lớp:

| Lớp hợp đồng | Ai định nghĩa? | Nội dung cần giữ |
| --- | --- | --- |
| **Wire/protocol contract** | RFC 7662, RFC 6750, AS API profile | `POST /introspect`, caller authentication, form token, `active` Boolean, HTTP errors, TLS |
| **Resource Server semantic contract** | Chính sách của Orders/Billing/tenant | Audience/issuer tin cậy, subject kind, scope, required metadata, expiration, privacy, cache/revoke SLO |

Ví dụ RFC 7662 cho phép `aud` và `sub` **tùy chọn**. Nhưng Orders API có thể đòi:

```text
Expected issuer   = https://auth.example.com
Expected audience = https://api.example.com/orders
Required scope    = orders:read for GET
Required subject  = end-user subject for user-owned endpoints
Tenant boundary   = tenant_id from trusted AS projection
```

Vì thế, **response đúng RFC không nhất thiết đủ điều kiện cho Orders**. Custom introspector có thể là nơi kiểm các tiền điều kiện này, trong khi kiểm quyền sở hữu từng order vẫn thuộc authorization/domain service.

## 3. Điểm nối trong Spring Security

```mermaid
flowchart TD
    REQ[HTTP Authorization: Bearer T] --> FILTER[BearerTokenAuthenticationFilter]
    FILTER --> AM[AuthenticationManager]
    AM --> OP[OpaqueTokenAuthenticationProvider]
    OP --> CUSTOM[Custom OpaqueTokenIntrospector]
    CUSTOM --> DELEGATE[SpringOpaqueTokenIntrospector]
    DELEGATE --> AS[Authorization Server RFC 7662]
    AS -->|active=false| DENY[Exception / reject]
    AS -->|active=true + metadata| DELEGATE
    DELEGATE --> CONTRACT[Issuer audience subject time checks]
    CONTRACT -->|Không đạt| DENY
    CONTRACT -->|Đạt| PRINCIPAL[OAuth2AuthenticatedPrincipal]
    PRINCIPAL --> OP
    OP --> CTX[BearerTokenAuthentication + SecurityContext]
    CTX --> AUTHZ[Scope/role/tenant/owner authorization]
```

Điểm quan trọng là **filter không tự làm introspection**. Provider gọi interface `OpaqueTokenIntrospector`. Custom implementation được nối vào **đúng chỗ này**, không cần xây thêm Servlet filter hoặc một bộ xác thực song song.

Spring Security mặc định cung cấp `SpringOpaqueTokenIntrospector` để gọi HTTP AS. Nếu chỉ cần policy bổ sung, **decorator** bọc implementation đó thường an toàn và dễ kiểm thử hơn tự viết một HTTP parser/introspection client từ đầu.

## 4. API contract của OpaqueTokenIntrospector

Interface ở Servlet Resource Server:

```java
package org.springframework.security.oauth2.server.resource.introspection;

public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

Cách đọc contract ở mức application:

| Trường hợp | Kết quả được chấp nhận |
| --- | --- |
| T hợp lệ, AS xác nhận active và đáp ứng policy RS | Trả `OAuth2AuthenticatedPrincipal` đáng tin |
| T không tồn tại, expired, revoked hoặc inactive | Ném exception thích hợp, không trả principal |
| T active nhưng sai issuer/audience/required metadata | Từ chối theo RS policy |
| AS không thể xác minh vì timeout/TLS/401 caller credential | Không trả principal thành công; phân loại lỗi hạ tầng |
| Delegate trả null, dữ liệu hỏng hoặc kiểu metadata bất ngờ | Không tự thay bằng “default authenticated principal” |
| Custom authority mapping | Không tạo quyền ngoài grant/policy đã xác minh |
| Call đồng thời nhiều T | Không trộn principal/token/tenant |
| Token được cache | Không vượt expiry/revocation SLA/partition policy |

Contract này là **bất biến cần chứng minh bằng test**, không phải chỉ là Java method signature.

## 5. Tiền điều kiện: custom introspector được tin đầu vào gì?

Đầu vào `String token` là credential mà client trình qua Bearer transport. **Chưa được tin cậy** chỉ vì đã qua HTTP filter.

Không được:

```java
String sub = token.split("\\.")[1]; // Không xác minh được opaque token.
return principalFor(sub);           // Vi phạm authentication contract.
```

Một opaque token có thể là chuỗi ngẫu nhiên; không có cấu trúc để RS tự suy subject, scope, audience.

Những kiểm tra trước HTTP call có thể thực hiện:

- Token không null hoặc rỗng.
- Độ dài tối đa phù hợp để giảm lạm dụng tài nguyên; giới hạn phải không từ chối token hợp lệ theo contract AS.
- Không đưa token vào logs, URL, exception message hay metrics labels.
- Không nhận issuer/tenant từ token bằng một parser tự chế rồi tin ngay.
- Khi sử dụng multiple AS, routing chỉ dựa vào ngữ cảnh/registration **đáng tin**, không phải query parameter hoặc chuỗi token attacker điều khiển.

**Regex, prefix hoặc token shape không thay bằng chứng AS xác nhận token.**

## 6. Hậu điều kiện: khi trả principal thì điều gì phải đúng?

Một phương thức `introspect(T)` chỉ được trả `OAuth2AuthenticatedPrincipal` nếu:

1. AS đáng tin đã xác nhận T đang active, trực tiếp hoặc qua cache còn hạn theo policy.
2. Kết quả thuộc **issuer/trust boundary** được cấu hình.
3. Token dành cho **đúng audience/resource server**.
4. Token chưa hết hiệu lực theo contract AS và kiểm tra bổ sung nếu bắt buộc.
5. Các thuộc tính bắt buộc cho profile hiện tại có kiểu đúng.
6. Authorites/roles được tạo từ scope/entitlement **đã được xác minh**.
7. Metadata không bị trộn từ một token, AS, tenant hoặc RS khác.
8. Các thông tin được trả đủ để Spring Security/authorization tiếp tục, không phải một principal “admin” do fallback tự tạo.

**Không có quyền truy cập nghiệp vụ nào được suy ra chỉ từ `active:true`.** Kết quả principal mới phục vụ lớp authorization ở HTTP, method và domain.

## 7. Ba trạng thái kết quả: success, invalid, unavailable

Đây là hợp đồng quan trọng nhất trong vận hành:

```text
SUCCESS
  AS xác minh active=true
  + metadata đủ, đúng RS
  => principal.

INVALID
  AS trả active=false hoặc RS policy từ chối
  => invalid-token/authorization-specific failure.

UNAVAILABLE
  TLS error, timeout, AS caller credential wrong, HTTP 5xx, malformed response
  => không thể xác minh; không trả principal.
```

Một custom introspector phải **phân biệt INVALID và UNAVAILABLE cho metric, retry và vận hành**, nhưng cả hai **không được tạo Authentication thành công**.

Đừng catch mọi exception rồi trả một principal tối giản với `SCOPE_read`; đó vẫn là **fail open**.

Các HTTP status trả cho external client phụ thuộc Spring Security exception mapping/custom handler, không được giả định mọi outage đều `401 invalid_token`.

## 8. RFC 7662: `active` bắt buộc, HTTP 200 không đồng nghĩa active

AS có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "sub": "orders-user-42",
  "iss": "https://auth.example.com"
}
```

Hoặc:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

Theo RFC 7662, `active` là trường Boolean **bắt buộc**. Khi caller RS được phép hỏi endpoint nhưng token inactive/unknown/revoked hoặc RS không được phép biết token cụ thể, AS phải trả `active:false`; nó **không** phải protocol error.

Với custom HTTP parser, phải từ chối các response:

```json
{}
```

```json
{"active":"true"}
```

```json
{"active":null}
```

Không được dùng truthy conversion từ string sang Boolean. Nếu dùng `SpringOpaqueTokenIntrospector` làm delegate, hãy để implementation chuẩn xử lý wire response; custom wrapper chỉ kiểm metadata/policy còn thiếu.

## 9. Caller authentication failure khác token inactive

Một request introspection:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <orders-rs-credential>
Content-Type: application/x-www-form-urlencoded

token=<opaque-T>
```

Hai phản hồi:

| Phản hồi AS | Ý nghĩa | Custom phải làm |
| --- | --- | --- |
| `200 {"active":false}` | RS caller hợp lệ, token không usable/không được thấy | Từ chối token |
| `401 Unauthorized` | Credential của RS khi gọi AS không hợp lệ (ví dụ Basic) | Báo lỗi tích hợp; không suy rằng user token revoked |
| `403`, `429`, `5xx`, timeout | Lỗi quyền caller, rate limit hoặc hệ thống | Fail closed, vận hành/retry theo policy |

Không dùng:

```java
catch (Exception ex) {
    return anonymousButAuthenticatedPrincipal();
}
```

AS caller secret sai **không được chuyển thành `active:true`** trong bất kỳ trường hợp nào. Khi cần hỗ trợ high availability, thiết kế cache và sự kiện thay đổi trạng thái riêng, không thêm đường xác thực “chấp nhận tạm token”.

## 10. Mặc định của Spring Security và điểm nào cần custom

Theo tài liệu Spring Security Resource Server, opaque token support:

- Gọi introspection endpoint với credential đã cấu hình.
- Kiểm token active theo AS.
- Chuyển `scope` thành authorities prefix `SCOPE_`.
- Tạo `BearerTokenAuthentication` và principal `OAuth2AuthenticatedPrincipal`.
- Cho `@AuthenticationPrincipal` và method security truy cập metadata sau authentication.

Custom thường cần khi:

| Nhu cầu | Nơi phù hợp |
| --- | --- |
| Audience/issuer profile riêng | Wrapper `OpaqueTokenIntrospector` hoặc AS resource-specific response contract |
| Đổi authority mapping có kiểm soát | Custom introspector / `OpaqueTokenAuthenticationConverter` theo phiên bản |
| Timeout, TLS, retry policy | HTTP client của introspector/delegate |
| Cache TTL/revocation | Decorator cache tách khỏi core validator |
| Nhiều AS/tenants | Trusted routing/`AuthenticationManagerResolver` + từng delegate |
| Owner/ACL của order | Service/authorization manager, **không** introspector |
| DPoP proof/mTLS peer validation | Sender-constraint layer, **không chỉ** metadata introspector |

**Custom không có nghĩa thay mọi tầng.** Càng giữ trách nhiệm rõ, càng dễ chứng minh contract khi nâng cấp Spring Security.

## 11. Nguyên tắc decorator: giữ implementation chuẩn làm lõi

Hình dạng tốt:

```text
CustomContractIntrospector
    └── validate preconditions
    └── delegate.introspect(token)
             └── HTTPS POST /introspect
             └── active check
             └── parse trusted metadata
    └── validate issuer/audience/required fields
    └── normalize allowed metadata if necessary
    └── return principal with justified authorities
```

Lợi ích:

- Không viết lại HTTP Basic credential, form encoding, TLS, JSON parser, RFC 7662 error semantics.
- Có thể unit test chính sách bằng fake delegate.
- Có thể HTTP contract test delegate riêng với WireMock/MockWebServer.
- Dễ kiểm soát một request thường chỉ introspect một lần.
- Cải tiến phiên bản Spring Security được hưởng từ implementation chuẩn.

**Không gọi delegate hai lần** để “kiểm lại” nếu không có yêu cầu rõ; có thể tăng tải AS, tạo race giữa hai kết quả và làm request latency khó kiểm soát.

## 12. Thiết kế contract như một tài liệu kiểm thử được

Một hợp đồng nội bộ (ví dụ `OrdersOpaqueV1`) nên liệt kê:

| Field/behavior | Required? | Nguồn tin | Invariant |
| --- | --- | --- | --- |
| Token status | Có | AS introspection | Chỉ active mới đi tiếp |
| Issuer | Có theo Orders contract | AS endpoint/`iss` đã xác minh | Chỉ issuer trong allowlist |
| Audience | Có | `aud`/resource-specific AS policy | Phải chứa đúng Orders audience |
| Scope | Theo endpoint | `scope`/authorities từ AS | Không tự cấp scope |
| `sub` | User-only operations | AS | Chuỗi hợp lệ, có namespace/tenant |
| `client_id` | Service-only operations nếu policy cần | AS | Không dùng làm user ID |
| `tenant_id` | Tenant-scoped operations | AS/trusted mapping | Không lấy từ untrusted header |
| `exp`/`nbf` | Theo profile | AS state và optional metadata | Không nhận token ngoài window |
| `cnf` | Bound-token profile | AS + proof/cert từ request | Proof khớp sender |
| Cache TTL | Nếu cache | RS config | Không vượt expiry/revocation SLO |
| Exception | Bất kỳ failure | Spring/app | Không bao giờ trả principal khi không xác minh |

Tên `OrdersOpaqueV1` chỉ là **version hợp đồng ứng dụng**, không phải tiêu chuẩn được RFC 7662 định nghĩa.

Mỗi field nên có **positive test, negative test, missing-field test và wrong-type test**. Chính cách đó biến contract từ văn bản thành rào chắn regression.

## 13. Ví dụ Java: wrapper kiểm issuer, audience và subject

Dưới đây là một implementation minh họa, **cố tình không tự cấp authorities**:

```java
package com.example.orders.security;

import java.util.Collection;
import java.util.Map;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersContractIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedIssuer;
    private final String expectedAudience;
    private final boolean requireUserSubject;

    public OrdersContractIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedIssuer,
            String expectedAudience,
            boolean requireUserSubject) {

        this.delegate = Objects.requireNonNull(delegate);
        this.expectedIssuer = Objects.requireNonNull(expectedIssuer);
        this.expectedAudience = Objects.requireNonNull(expectedAudience);
        this.requireUserSubject = requireUserSubject;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        if (token == null || token.isBlank()) {
            throw new BadOpaqueTokenException("Missing access token");
        }

        OAuth2AuthenticatedPrincipal principal =
            delegate.introspect(token);

        if (principal == null || principal.getAttributes() == null) {
            throw new BadOpaqueTokenException(
                "Introspection contract not satisfied"
            );
        }

        Map<String, Object> attributes = principal.getAttributes();
        Object issuer = attributes.get("iss");
        Object audience = attributes.get("aud");

        if (!(issuer instanceof String actualIssuer)
                || !expectedIssuer.equals(actualIssuer)) {
            throw new BadOpaqueTokenException("Unacceptable issuer");
        }

        boolean audienceMatches =
            (audience instanceof String actualAudience
                && expectedAudience.equals(actualAudience))
            || (audience instanceof Collection<?> values
                && values.contains(expectedAudience));

        if (!audienceMatches) {
            throw new BadOpaqueTokenException("Unacceptable audience");
        }

        if (requireUserSubject) {
            Object subject = attributes.get("sub");
            if (!(subject instanceof String value) || value.isBlank()) {
                throw new BadOpaqueTokenException("Subject required");
            }
        }

        // Không tạo principal giả, không tự thêm authorities.
        return principal;
    }
}
```

**Lưu ý:** Hai dòng `import` cho package introspection ở ví dụ đã được xuống hàng để dễ đọc và phải được **viết lại trên một dòng** trong source Java thật. Các mục tiếp theo mô tả cấu hình và giới hạn đoạn code.

## 14. Giới hạn có chủ ý của wrapper ví dụ

Wrapper mục 13 áp quy tắc **từ chối nếu thiếu `iss` hoặc `aud`**. Điều này phù hợp một Orders AS contract bắt buộc cung cấp hai trường.

Nhưng theo RFC 7662, `iss` và `aud` có thể **tùy chọn**; một AS có thể bảo đảm caller-specific authorization mà không đưa mọi metadata. Khi đó cần:

- Viết **contract khác** ràng buộc issuer bằng introspection endpoint registration đáng tin.
- Xác định AS nào được RS hỏi và AS có trả `active:true` chỉ cho đúng resource hay không.
- Test contract đó bằng AS thật/test stub được cấu hình đúng.
- Không đơn giản tắt mọi issuer/audience validation vì “AS không trả field”.

Code cũng **chưa** kiểm `exp`/`nbf`, tenant, cache hoặc DPoP/mTLS. Đây là các lớp tùy policy, **không phải bằng chứng wrapper đã hoàn thiện cho mọi loại token**.

Nếu endpoint vừa phục vụ user token vừa machine token, biến `requireUserSubject` chung cho toàn bộ RS có thể không đủ. Cần **policy phân theo route/principal kind** mà không cho attacker tự chọn loại principal.

## 15. Các import và yêu cầu biên dịch của ví dụ Java

Các import đầy đủ trong source nên là:

```java
import java.util.Collection;
import java.util.Map;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
```

Ví dụ ở mục 13 đã dùng các import **trên một dòng đầy đủ** và cần được đặt trong file Java với package/class phù hợp. Các code snippets phản ánh cấu trúc API Spring Security nhưng chưa chạy compile trong bước soạn bài này; khi áp dụng cần dùng đúng JDK và Spring Security BOM của dự án.

**Không đưa raw token** vào exception message. Ví dụ `"Unacceptable audience"` đủ để phân loại lỗi nội bộ; thông tin issuer/audience cụ thể có thể được log an toàn theo policy, không trả nguyên metadata cho bên ngoài.

## 16. Cấu hình bean custom không tạo circular dependency

Một anti-pattern:

```java
@Bean
OpaqueTokenIntrospector introspector(OpaqueTokenIntrospector delegate) {
    return new OrdersContractIntrospector(
        delegate, issuer, audience, true
    );
}
```

Nếu chỉ có **một bean `OpaqueTokenIntrospector`**, declaration này có thể tạo **circular dependency** hoặc nhận một bean không phải delegate mong đợi.

Một cách rõ là **tạo delegate trong bean factory**, rồi bọc:

```java
@Configuration(proxyBeanMethods = false)
class OrdersIntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret,
        @Value("${app.security.expected-issuer}")
            String issuer,
        @Value("${app.security.expected-audience}")
            String audience) {

        OpaqueTokenIntrospector httpDelegate =
            SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                .clientId(clientId)
                .clientSecret(clientSecret)
                .build();

        return new OrdersContractIntrospector(
            httpDelegate, issuer, audience, true
        );
    }
}
```

**Cần imports và BOM tương thích Spring version thực tế.** Spring Boot/Spring Security sẽ dùng bean custom theo cấu hình Resource Server; không nên khai báo thêm một custom filter duplicate. Khi custom bean được tạo, cần kiểm các Boot properties **thực sự được truyền vào delegate**, không bị bỏ qua bởi một bean hardcode.

## 17. Cấu hình Spring Boot/YAML: property chuẩn và property tự định nghĩa

Ví dụ:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth/introspect
          client-id: orders-resource-server
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}

app:
  security:
    expected-issuer: https://auth.example.com
    expected-audience: https://api.example.com/orders
```

Phân biệt:

- `spring.security.oauth2.resourceserver.opaquetoken.*`: **Spring Boot Resource Server properties**.
- `app.security.expected-*`: **application properties**, chỉ có tác dụng khi code tự bind/validate/sử dụng.
- `OAUTH_INTROSPECTION_CLIENT_SECRET`: secret từ environment/secret manager; không commit vào Git.

**Không đặt default secret yếu** như `client-secret: password` trong production. Nếu secret thiếu, ứng dụng nên fail startup/validation thay vì tự dùng credential thử nghiệm.

Một custom introspector không nên cố che giấu thiếu credential bằng cách fallback sang `introspection-uri` khác hoặc một token decoder không tương đương.

## 18. Chuẩn hóa metadata không được biến dữ liệu sai thành hợp lệ

Một AS có thể trả:

```json
{
  "active": true,
  "scope": "orders:read orders:write",
  "aud": ["https://api.example.com/orders"],
  "sub": "orders-user-42"
}
```

Sau parsing bằng Spring, `scope` trong principal attributes có thể có dạng đã chuẩn hóa (chẳng hạn collection) tùy implementation/version; **đừng giả định luôn là `String`** khi làm việc trên principal.

Nguyên tắc chuẩn hóa:

- Chỉ chuẩn hóa **kiểu được contract cho phép**, không tự `toString()` bất kỳ object.
- Audience string hoặc string array/list cần được so sánh **chính xác**, không substring.
- Scope phải có đúng cú pháp và delimiter theo AS contract.
- Timestamps cần xử lý đơn vị giây Unix hoặc `Instant` theo dữ liệu thực từ parser.
- Missing required `tenant_id`/issuer/subject phải fail closed khi endpoint yêu cầu.
- Extra metadata chưa biết **không tự mang quyền**.
- Tùy biến không tự gộp scope từ token khác, HTTP request hoặc cache cũ.

`"active":"true"` là **String**, không phải Boolean. Nếu tự viết HTTP parser, không chuyển giá trị này thành true; dựa implementation chuẩn khi có thể.

## 19. Authority mapping: giữ đúng quyền, không tự nâng đặc quyền

Khi AS trả:

```json
{
  "active": true,
  "scope": "orders:read orders:write",
  "sub": "orders-user-42"
}
```

Spring Security thường có:

```text
SCOPE_orders:read
SCOPE_orders:write
```

Một custom mapper có thể cần đổi tên scope cho hệ thống cũ, nhưng phải tuân:

| Tình huống | Mapping nên làm |
| --- | --- |
| `orders:read` được grant | Có thể map `SCOPE_orders:read` |
| `orders:read` thiếu | Không tự thêm |
| `orders:write` được grant | Không mặc định map thành `ROLE_ADMIN` |
| Unknown scope | Không tự tạo superuser quyền |
| Untrusted header `X-Role` | Không dùng để sinh `GrantedAuthority` |
| Principal không có scope | Không cho endpoint yêu cầu scope qua |
| AS trả claims mở rộng | Chỉ map nếu nguồn, chữ ký/AS và policy đáng tin |

Một số phiên bản Spring Security có authority bổ sung mô tả authentication factor (ví dụ `FACTOR_BEARER`). **Test nên kiểm authority tối thiểu bắt buộc và absence of forbidden authority**, tránh phụ thuộc danh sách chính xác trừ khi kiểm đúng version.

Việc sửa authorities cần cân nhắc `OpaqueTokenAuthenticationConverter`/provider extension points ở Spring Security hiện hành; custom introspector nên giữ nhiệm vụ xác minh metadata theo contract.

## 20. Ví dụ custom authority mapping có allowlist

Một cách đơn giản là chỉ **giảm** quyền theo allowlist (không mở rộng):

```java
static OAuth2AuthenticatedPrincipal restrictAuthorities(
        OAuth2AuthenticatedPrincipal original,
        Set<String> allowedAuthorityNames) {

    var authorities = original.getAuthorities().stream()
        .filter(authority -> allowedAuthorityNames.contains(
            authority.getAuthority()
        ))
        .toList();

    return new DefaultOAuth2AuthenticatedPrincipal(
        original.getName(),
        original.getAttributes(),
        authorities
    );
}
```

Đây là **helper minh họa** trong một class thích hợp; cần import `Set`, `DefaultOAuth2AuthenticatedPrincipal`, `OAuth2AuthenticatedPrincipal`.

Những giới hạn:

- Không được làm mất authority đặc biệt mà framework yêu cầu nếu đã có contract kiểm factor; kiểm version/`AuthenticationProvider`.
- Không dùng allowlist chứa `ROLE_ADMIN` từ client request.
- Khi AS projection không trả quyền vì privacy, đừng “khôi phục” quyền từ token text.
- Khi giảm scope, không có tác động ngược tới AS grant; nó chỉ thay **quyền hiệu lực tại RS**.
- Cần test authority set bị giới hạn chính xác theo audience/tenant/policy.

Nhiều trường hợp **không cần custom authority mapping**; chỉ dùng `hasAuthority("SCOPE_orders:read")` tại authorization layer đã đủ.

## 21. Issuer: kiểm qua metadata hoặc trust endpoint

Một custom validator có thể kiểm:

```java
String expectedIssuer = "https://auth.example.com";

Object iss = principal.getAttributes().get("iss");
if (!(iss instanceof String value)
        || !expectedIssuer.equals(value)) {
    throw new BadOpaqueTokenException("Issuer mismatch");
}
```

Đây là policy **đòi AS trả `iss`**. Nếu AS profile không trả `iss` nhưng RS chỉ có đúng một fixed introspection URI tin cậy, issuer trust có thể được ràng buộc qua **AS endpoint đã cấu hình + client credential + resource policy**, không phải bằng claim từ client.

Với multi-AS, cần test:

- Issuer A token không đi qua delegate issuer B.
- Không lấy issuer từ chuỗi token chưa xác minh.
- Không cho client tự gửi header `X-Issuer` hoặc query `issuer` để RS tin.
- Cache key phân vùng theo issuer.
- Một AS bị outage không làm RS chuyển token sang AS khác theo kiểu “hỏi tới khi có nơi trả active”.

**Tránh “try all issuers until active”** trừ khi đó là một profile đã thiết kế rất kỹ, giới hạn chi phí, privacy và trust; mặc định đây là rủi ro token disclosure và confused deputy.

## 22. Audience: đúng resource, đúng phép so sánh

Một token introspection active true có:

```json
{
  "active": true,
  "aud": ["https://api.example.com/billing"],
  "scope": "orders:read",
  "sub": "orders-user-42"
}
```

Orders API phải từ chối vì `aud` sai, dù `scope` trông đúng và `sub` có thật.

Các ca test:

```text
aud = "https://api.example.com/orders"            -> pass
aud = ["https://api.example.com/orders"]          -> pass
aud = ["https://api.example.com/billing"]         -> reject
aud = "https://api.example.com/orders-admin"      -> reject
aud = null hoặc thiếu                            -> reject khi required
aud = 42 hoặc object bất ngờ                     -> reject
aud = ["Orders", "Billing"]                        -> tùy chính sách multi-audience
```

**Không dùng substring, regex lỏng hoặc `startsWith("/orders")`** để so audience. Nếu AS dùng định dạng resource indicator riêng, phải định nghĩa canonical comparison rõ và test.

Theo RFC 7662, AS có thể trả metadata khác nhau cho từng RS; nếu AS bảo đảm token chỉ active cho đúng resource, test AS contract vẫn phải chứng minh điều đó.

## 23. Subject và client_id: hai profile khác nhau

AS trả:

```json
{
  "active": true,
  "sub": "customer-42",
  "client_id": "storefront-web",
  "scope": "orders:read"
}
```

`sub` có thể biểu diễn user subject; `client_id` biểu diễn OAuth client. Nhưng trong `client_credentials` grant:

```json
{
  "active": true,
  "client_id": "reporting-worker",
  "scope": "orders:reconcile"
}
```

có thể không có `sub` end-user.

Một contract custom cần phân biệt:

- **User-only endpoints:** yêu cầu user subject và tenant đã được xác minh.
- **Service-only endpoints:** xác minh client/workload identity, entitlement và audience; không tự gán `sub = client_id`.
- **Delegated/token exchange endpoints:** làm rõ actor/subject/authorized party theo profile AS.
- Không lấy `sub` từ `X-User-Id` untrusted request.
- Không coi `principal.getName()` luôn là global user ID.

Không bắt buộc mọi token phải có `sub` nếu AS profile có machine token hợp lệ; nhưng **khi một endpoint yêu cầu subject để kiểm owner, thiếu `sub` phải bị từ chối**.

## 24. Tenant: không lấy dữ liệu từ nơi attacker tự chọn

Giả sử AS trả claim mở rộng:

```json
{
  "active": true,
  "sub": "tenant-a-user-42",
  "tenant_id": "tenant-A",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders:read"
}
```

`tenant_id` **không phải field bắt buộc của RFC 7662**, nó là hợp đồng AS–RS riêng.

Contract cần xác định:

1. AS là nguồn có quyền khẳng định tenant hay chỉ là tenant hint?
2. Tenant ID có được kiểm trong scope/audience và token issuance không?
3. Một `sub` có thể thuộc nhiều tenant không? Caller chọn tenant bằng cơ chế tin cậy nào?
4. Resource Server dùng tenant nào để partition cache?
5. Controller/service lấy tenant từ principal hay trusted tenant resolution?
6. Mọi truy vấn DB có lọc đúng tenant không?

**Không chấp nhận header `X-Tenant-Id` do client trực tiếp gửi để thay tenant đã xác thực.** Nếu gateway nội bộ ký/xác thực identity headers, phải test trust boundary riêng.

Custom introspector chỉ có thể chuẩn hóa trusted metadata; **owner/ACL của từng đơn hàng vẫn phải được service/repository kiểm**.

## 25. Thời hạn token: active không thay mọi policy bổ sung

AS thường tính `active` theo trạng thái, revocation và time window. RFC 7662 có các metadata `exp`, `iat`, `nbf` tùy chọn.

Ví dụ:

```json
{
  "active": true,
  "exp": 1893492900,
  "nbf": 1893489300,
  "aud": ["https://api.example.com/orders"]
}
```

Nếu application cần kiểm `exp`/`nbf` bổ sung, phải định nghĩa contract của kiểu dữ liệu Spring parser trả về:

- `Number` epoch seconds từ raw JSON.
- `Instant` sau converter/framework mapping.
- Không được coi milliseconds là seconds hoặc ngược lại.
- Kiểm ranh giới bằng `Clock` giả trong unit tests.
- Xác định clock skew allowance **có giới hạn** nếu hợp đồng cho phép.
- Thiếu thời hạn có thể chấp nhận hoặc từ chối tùy AS profile; **không mặc định cache vô hạn**.

Không tự “gia hạn token” bằng cách thay `exp` khi AS trả active; một custom introspector chỉ có quyền chấp nhận/từ chối hoặc giảm quyền theo policy, không cấp lại access token mới.

## 26. Ví dụ test ranh giới `exp` và `nbf`

Dùng `Clock.fixed(...)` thay `Thread.sleep`:

```java
Clock fixed = Clock.fixed(
    Instant.parse("2030-01-01T10:00:00Z"),
    ZoneOffset.UTC
);
```

Ma trận:

| Điều kiện | Thời gian giả | Kỳ vọng |
| --- | --- | --- |
| `exp = now + 60s` | now | Có thể usable nếu điều kiện khác đạt |
| `exp = now` | now | Reject |
| `exp = now - 1s` | now | Reject |
| `nbf = now + 10s` | now | Chưa usable |
| `nbf = now` | now | Có thể usable |
| AS `active:false` trước `exp` | now | Reject |
| `exp` thiếu và AS contract cho phép | now | Không cache vô hạn; policy riêng |
| `exp` sai kiểu hoặc số quá lớn | now | Reject theo strict contract |

**Không dùng thời gian hệ thống thật trong unit test boundary** nếu có thể inject `Clock`. Với multi-region, phải xác định AS/RS clock sync và leeway, không cho client tự khai timestamp.

## 27. Exception contract và xử lý lỗi

Trong Spring Security, các kiểu cần biết:

```java
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
```

`BadOpaqueTokenException` thường biểu diễn token không đạt điều kiện hợp lệ, còn `OAuth2IntrospectionException` là lớp exception rộng hơn của introspection errors.

Nguyên tắc cho code:

- **Invalid token/policy:** ném exception phù hợp; không trả principal.
- **AS network outage/caller credential failure:** giữ nguyên/tái ánh xạ thành lỗi hệ thống có kiểm soát; **không** trả principal.
- **Malformed response:** fail closed, không cố đoán metadata.
- **Mọi unexpected exception:** không nên leak raw token trong public error.
- **Không catch rộng rồi tự ném `BadOpaqueTokenException` cho tất cả lỗi hạ tầng**, vì audit/alert sẽ nhầm “token expired” với “AS down”.

HTTP 401/403/5xx đến client phải được kiểm theo **version và error handler thực tế**. Không hứa Spring mặc định luôn trả một status cố định cho mọi loại introspection exception.

## 28. Chống lỗi “silent fallback” khi AS không sẵn sàng

Một anti-pattern:

```java
try {
    return delegate.introspect(token);
} catch (Exception error) {
    return defaultPrincipalWithReadPermission();
}
```

Về bảo mật, **`SCOPE_orders:read` vẫn là quyền đọc dữ liệu**. Nếu client đưa token ngẫu nhiên và AS timeout, cách này cấp quyền cho attacker.

Các fallback chấp nhận được cần có contract riêng:

- Không làm gì và fail closed.
- Cache **đã xác minh trước**, còn TTL, đúng issuer/RS/tenant, phù hợp revoke SLO.
- Circuit breaker báo hạ tầng không khả dụng, trả lỗi không lộ metadata.
- Điều kiện read-only degradation **không được dùng credential chưa được xác minh**.

Đừng thay introspection bằng “đoán scope từ chuỗi token” hoặc “parse JWT payload không verify” để ứng dụng tiếp tục hoạt động.

## 29. HTTP transport contract: TLS, URI, credentials

Introspection request theo RFC 7662 thông thường:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <rs-introspection-credential>
Accept: application/json
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

Phải bảo vệ:

- HTTPS và hostname/trust validation ở shared dev/staging/prod.
- Introspection client secret của RS, khác với user access token.
- HTTP `POST`, tránh gửi raw token trong query URL.
- Không forward Authorization/body sang host khác khi redirect.
- Request timeout và connection pool có giới hạn.
- Chỉ gọi AS endpoints trong allowlist/registration.
- Không log form body, raw Bearer token hoặc Basic secret.
- Khi rotate secret, kiểm overlap/rollout, không làm fail open.

Nếu chỉ tùy biến issuer/audience validation, **tái dùng Spring HTTP delegate** thay tự viết HTTP client để giảm khả năng vi phạm các quy tắc này.

## 30. Timeout, retry và circuit breaker: contract khả dụng

Với AS ngoài mạng, các biến cần đo:

```text
connect timeout
response/read timeout
total request budget
max retry attempts
retry backoff/jitter
connection pool capacity
circuit breaker policy
AS rate limit
```

Ví dụ policy minh họa:

```yaml
app:
  introspection:
    connect-timeout: 1s
    read-timeout: 2s
    total-budget: 3s
    max-attempts: 2
```

**`app.introspection.*` là properties tự định nghĩa**, Spring Security không tự áp các giá trị này nếu code không bind/configure client.

Contract:

- Retry phải có số lần, thời gian và load budget hữu hạn.
- Không retry vô hạn trên AS outage.
- Không “retry AS B” bằng token của AS A theo routing không đáng tin.
- Circuit breaker open → không authenticate mới khi thiếu cache hợp lệ.
- Không để một AS lỗi làm thread pool cạn kiệt toàn RS.
- Metrics phân biệt active=false với outage và caller auth failure.

**Availability không được đổi thành bypass authentication.**

## 31. Cache decorator: performance nhưng có nghĩa vụ bảo mật

RFC 7662 cho phép RS cache introspection response, nhưng cảnh báo nguy cơ dữ liệu cũ trong quyết định authorization.

Một cache contract tối thiểu:

| Invariant | Lý do |
| --- | --- |
| Cache chỉ kết quả đã xác minh thành công | Không biến lỗi thành principal |
| TTL ≤ remaining access token lifetime | Không nhận token quá `exp` |
| TTL ≤ revocation visibility SLA | Không kéo dài trạng thái `active:true` |
| Key không chứa raw token | Giảm token disclosure ở cache/log |
| Partition theo issuer, RS, tenant, policy version | Không lẫn metadata/trust boundary |
| Không tự dùng cached principal với scope tăng thêm | Tránh privilege escalation |
| Invalidate khi revoke/policy đổi, nếu hệ thống hỗ trợ | Giảm stale window |
| Cache outage không làm fallback accept-any | Không biến availability thành security bypass |

Ví dụ cache key khái niệm:

```text
issuer_id | resource_server_id | tenant_id | policy_version
    | HMAC-SHA256(K_cache, raw_token)
```

HMAC key phải được quản lý như secret, có rotation policy. Không dùng raw token hoặc một hash ngắn dễ đoán làm metric label.

**Không đặt TTL “vĩnh viễn”** vì token opaque có thể revoked dù `exp` còn xa.

## 32. Cache và revocation: contract phải mô tả stale window

```mermaid
sequenceDiagram
    autonumber
    participant Client
    participant RS as Orders Resource Server
    participant Cache
    participant AS as Authorization Server

    Client->>RS: Bearer T
    RS->>Cache: lookup T
    Cache-->>RS: miss
    RS->>AS: introspect T
    AS-->>RS: active=true
    RS->>Cache: save bounded TTL
    AS->>AS: revoke T
    Client->>RS: Bearer T sau revoke
    RS->>Cache: lookup T
    Cache-->>RS: active=true nếu còn TTL
    Note over RS,AS: stale window phải được chấp nhận/giám sát rõ
    RS->>AS: introspect sau TTL hoặc event invalidation
    AS-->>RS: active=false
    RS-->>Client: DENY
```

Có hai lựa chọn bảo mật:

- **Không cache:** introspect mỗi request, ít stale do cache hơn nhưng phụ thuộc latency/availability AS.
- **Cache TTL ngắn:** giảm load/latency nhưng có revoked token visibility delay.

Không có con số TTL chuẩn cho mọi ứng dụng. Cần đo revocation SLO với risk level của Orders/Billing/financial operations. Có thể tắt cache ở endpoint nhạy cảm hơn, nhưng policy phải minh bạch và không tạo route bypass.

## 33. Multi-tenant và multi-resource contracts

Trong hệ thống nhiều RS hoặc tenant:

```text
Orders RS -> AS introspection caller = orders-rs
Billing RS -> AS introspection caller = billing-rs

Tenant A -> trusted tenant A context
Tenant B -> trusted tenant B context
```

RFC 7662 cho phép AS trả **metadata khác nhau cho từng protected resource**. Nếu custom cache chỉ dùng token T làm key, Billing có thể nhận Orders projection và lộ `sub`/scope hoặc quyết định sai.

Các bất biến:

1. AS credential của caller đúng RS.
2. Token được AS chấp nhận cho đúng caller/resource.
3. `aud` đúng resource, tenant context đúng.
4. Cache key/response partition theo caller, issuer, tenant.
5. Pseudonymous `sub` theo RS không bị trộn hoặc globalize ngoài ý muốn.
6. Không dùng một shared static field để lưu “current tenant”.
7. Không chọn delegate dựa trên untrusted tenant header.
8. Policy version/caller permission thay đổi thì cache cũ không được tái sử dụng tùy tiện.

**Resource-specific privacy projection là một phần của contract**, không phải lỗi thiếu dữ liệu cần tự bù bằng cách query thêm mọi AS.

## 34. Quyền riêng tư của custom introspector

Introspection response có thể chứa:

```json
{
  "active": true,
  "sub": "orders-user-42",
  "client_id": "storefront-web",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "username": "example.user@invalid.test"
}
```

Không vì custom implementation dễ truy cập `principal.getAttributes()` mà:

- Log toàn bộ attributes hoặc raw HTTP response.
- Trả toàn bộ attributes qua `/api/me`.
- Gắn `sub`/username/email làm metric label.
- Cho Orders đọc dữ liệu billing-only vì muốn map role.
- Lưu mãi introspection response vào persistent cache hoặc debug artifact.
- Gắn token fingerprint cố định xuyên mọi RS để correlate người dùng ngoài chính sách.

Tốt hơn: metrics theo `result_category`, `issuer_id` được approve, `resource_server_id`, latency bucket và correlation ID không bí mật.

Nếu cần audit subject, dùng bí danh/trust mapping có retention và truy cập được kiểm soát; không log credential.

## 35. DPoP/mTLS: contract không dừng ở `cnf`

Một opaque token sender-constrained có thể introspect thành:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "cnf": {
    "jkt": "<public-key-thumbprint>"
  }
}
```

Hoặc mTLS confirmation thumbprint `cnf.x5t#S256`.

**Có metadata `cnf` không chứng minh request này sở hữu private key.**

Với DPoP cần kiểm proof JWT, signature, `htm`, `htu`, `ath`, freshness, replay `jti`, nonce (khi dùng) và key binding theo RFC 9449. Với mTLS-bound token phải kiểm certificate chain/peer certificate và thumbprint theo RFC 8705.

Một custom introspector có thể **giữ/kiểm định dạng `cnf`**, nhưng proof/certificate binding thường cần request security layer phù hợp. Nếu chỉ có `BearerTokenAuthenticationFilter` mặc định, **không tự kết luận toàn bộ sender constraint đã được enforce**.

Test phải chứng minh token bound được dùng với proof/cert sai thì bị từ chối.

## 36. Cấu hình provider và DSL, tránh duplicate introspection

Với bean custom:

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults())
        );
    return http.build();
}
```

Nếu định nghĩa `OpaqueTokenIntrospector` bean duy nhất phù hợp, Spring Boot/Security có thể sử dụng bean đó làm Resource Server introspector. Có thể truyền trực tiếp bằng DSL:

```java
.oauth2ResourceServer(oauth2 -> oauth2
    .opaqueToken(opaque -> opaque
        .introspector(ordersIntrospector)
    )
)
```

**Đừng vừa đăng ký custom filter tự xử lý Bearer, vừa bật Resource Server DSL** mà không có thiết kế rõ; có thể làm duplicate authentication và gây bypass khác nhau giữa chains.

`securityMatcher("/api/**")` chỉ bảo vệ phạm vi chain đó. Những route khác phải có chain/authorization policy riêng.

## 37. Kiểm thử contract từ unit tới integration

Một bộ test nên có bốn mức:

| Mức | Cách | Chứng minh |
| --- | --- | --- |
| **Unit wrapper** | Fake/mock delegate trả `OAuth2AuthenticatedPrincipal` | Issuer/audience/required metadata/policy checks |
| **Filter integration** | MockMvc gửi raw `Authorization: Bearer T` và mock/decorator bean | Security chain → provider → introspector thật về cấu trúc |
| **HTTP contract** | WireMock/MockWebServer AS, `SpringOpaqueTokenIntrospector` thật | POST form, AS credential, `active:true/false`, parser/errors |
| **Staging E2E** | AS hợp pháp, test-only grants/tokens | TLS, registration, revoke, scope/aud, multi-tenant và cache SLO |

**`opaqueToken()` của Spring Security Test tạo Authentication giả**, rất hữu ích cho controller/method permission tests nhưng **không gọi AS introspection**. Không báo “custom introspector contract đã test” nếu chỉ dùng `.with(opaqueToken())`.

Trên mỗi mức cần **positive + negative + malformed + outage** cases theo năng lực của tầng đó.

## 38. Unit test cho wrapper: policy đúng và không tăng quyền

Ví dụ JUnit/Mockito:

```java
@Test
void wrongAudienceMustBeRejected() {
    OpaqueTokenIntrospector delegate = mock(OpaqueTokenIntrospector.class);

    var principal = new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        Map.of(
            "sub", "user-42",
            "iss", "https://auth.example.com",
            "aud", List.of("https://api.example.com/billing")
        ),
        List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
    );

    when(delegate.introspect("test-token")).thenReturn(principal);

    var custom = new OrdersContractIntrospector(
        delegate,
        "https://auth.example.com",
        "https://api.example.com/orders",
        true
    );

    assertThrows(BadOpaqueTokenException.class,
        () -> custom.introspect("test-token"));

    verify(delegate).introspect("test-token");
}
```

Cần imports JUnit, Mockito, Spring Security và `java.util`; ví dụ này không chạy compile trong bài học.

Các test bổ sung:

- Đúng issuer/audience/sub → trả **chính principal từ delegate**, authorities không tự tăng.
- Thiếu `aud`, sai kiểu `aud`, audience gần giống → reject.
- Issuer sai, thiếu `iss` theo contract này → reject.
- Thiếu/blank `sub` khi `requireUserSubject=true` → reject.
- Machine profile với `requireUserSubject=false` cần policy riêng ở authorization layer.
- Delegate throw inactive exception → custom không swallow.
- Delegate throw HTTP outage exception → custom không tạo principal.
- Delegate trả null → reject.

## 39. Test một nguyên tắc quan trọng: exception không bị “nuốt”

```java
@Test
void delegateFailureNeverBecomesSuccess() {
    OpaqueTokenIntrospector delegate = mock(OpaqueTokenIntrospector.class);
    when(delegate.introspect("T"))
        .thenThrow(new BadOpaqueTokenException("Inactive test token"));

    var custom = new OrdersContractIntrospector(
        delegate,
        "https://auth.example.com",
        "https://api.example.com/orders",
        true
    );

    assertThrows(BadOpaqueTokenException.class,
        () -> custom.introspect("T"));

    verify(delegate).introspect("T");
}
```

Với AS outage, mock một exception thích hợp từ delegate và assert **không có principal trả về**. Nếu production có circuit breaker/caching, test theo chính sách fallback cache còn hạn thay vì luôn mong kiểu exception nguyên vẹn.

Không dùng test “throws any Exception” rồi kết luận phân loại lỗi chính xác. Ít nhất nên kiểm log/metric nội bộ phân biệt inactive vs unavailable để tránh vận hành hiểu sai.

## 40. HTTP contract test cho `SpringOpaqueTokenIntrospector`

Một HTTP mock AS nên nhận:

```http
POST /oauth/introspect HTTP/1.1
Authorization: Basic <test-rs-credential>
Content-Type: application/x-www-form-urlencoded

token=test-token-orders
```

Test responses:

```json
{"active":true,"scope":"orders:read","aud":["https://api.example.com/orders"],"iss":"https://auth.example.com","sub":"user-42"}
```

```json
{"active":false}
```

Và lỗi:

```text
AS HTTP 401: RS credential invalid
AS HTTP 429: rate limited
AS HTTP 503: unavailable
AS timeout / malformed JSON
```

Assertions:

1. HTTP POST, không GET với token query.
2. Authorization header tới AS là caller credential đúng.
3. Token ở form body; không bị log ra URL.
4. `200 active:false` không tạo principal.
5. `200 active:true` nhưng sai audience bị wrapper từ chối.
6. AS 401/503/timeout không làm API trả protected data.
7. Headers/redirects không gửi token và RS credential tới host lạ.
8. Principal và authorities sau parsing khớp contract.

`SpringOpaqueTokenIntrospector` có thể thay đổi builder/constructor giữa releases; dùng bản BOM chính thức của project để kiểm tests thay vì hardcode API của release khác.

## 41. MockMvc: test Bearer authentication pipeline không bypass custom

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrdersIntrospectionContractIT {

    @Autowired MockMvc mvc;

    @Test
    void rejectsWrongAudienceFromRealCustomIntrospector() throws Exception {
        // AS mock phải được cấu hình trả active=true
        // nhưng aud=Billing cho token test-token-billing.
        // ordersIntrospector bean phải thực sự dùng HTTP stub.

        mvc.perform(get("/api/orders/123")
                .header("Authorization", "Bearer test-token-billing"))
            .andExpect(status().isUnauthorized());
    }
}
```

Đây là **skeleton**, cần mock AS setup, REST controller, test-only AS credential, Spring profiles và HTTP stubs phù hợp. Khi custom Bean được cấu hình qua DSL, test phải xác minh **đúng custom wrapper** đang được dùng.

Cảnh báo quan trọng:

```java
mvc.perform(get("/api/orders/123").with(opaqueToken()))
```

không gọi `OpaqueTokenIntrospector`. Kết quả `200` hay `403` trong kiểu test đó **không chứng minh** audience, HTTP caller credentials hoặc AS error semantics.

## 42. Contract tests cho các trường hợp metadata đặc biệt

| AS metadata | Custom contract mong đợi |
| --- | --- |
| `aud` String Orders | Accept nếu issuer/subject hợp lệ |
| `aud` List chứa Orders | Accept nếu multi-audience policy cho phép |
| `aud` Billing | Reject |
| `aud` Orders-admin gần giống | Reject |
| `aud` null/sai kiểu | Reject nếu Orders required |
| `iss` sai/thiếu theo strict profile | Reject |
| `sub` thiếu trên user-only | Reject |
| `sub` thiếu trên machine profile | Tùy profile, không tự tạo user |
| `scope` string rỗng | Không cấp read/write |
| `scope` lạ/sai kiểu | Không tự nâng quyền |
| `exp` quá khứ | Reject theo time policy |
| `nbf` trong tương lai | Reject theo time policy |
| `active:false` | Always reject |
| `active:"true"` | Reject malformed |
| `active` thiếu | Reject malformed |
| `cnf` có DPoP key | Cần proof check ngoài introspector |
| AS per-RS projection khác nhau | Không mix cached metadata |
| AS trả thêm `username`/email | Không log/serialize nếu không cần |

Một test chỉ có dữ liệu “đẹp” không đủ chứng minh contract an toàn. Đặc biệt cần test **missing fields**, **wrong types** và **right subject but wrong audience**.

## 43. Test concurrency và idempotence của custom introspector

Một `OpaqueTokenIntrospector` thường là singleton bean dùng bởi nhiều requests. Không được lưu mutable “current token/current principal” trên instance field:

```java
class UnsafeIntrospector implements OpaqueTokenIntrospector {
    private String currentToken;  // Anti-pattern shared mutable state.
    private OAuth2AuthenticatedPrincipal currentPrincipal;
}
```

Test đồng thời:

- T1 và T2 gọi cùng lúc trả đúng principal tương ứng.
- Tenant A/B không đổi context lẫn nhau.
- Issuer A/B có delegate đúng từng trust config.
- Cache miss đồng loạt không làm stampede vô giới hạn.
- Khi AS revoke T trong lúc requests đang chạy, hành vi nằm trong consistency/revocation SLO.
- Timeout/cancellation của một request không set “last successful principal” cho request khác.
- Không lưu raw token trong static field/shared queue.

`OpaqueTokenIntrospector` **không nên có side effect cấp token hoặc ghi business data**. Việc nó gọi AS là side effect mạng có thể quan sát; nhiều lần introspect cùng T thường là read operation nhưng AS policy có thể ghi audit/rate limiting, nên cần retry budget.

## 44. API versioning: contract thay đổi ra sao?

Khi AS đổi metadata:

```text
V1: aud = "https://api.example.com/orders"     (String)
V2: aud = ["https://api.example.com/orders"]   (array)
V3: aud omitted; AS enforces RS caller binding
```

Nếu custom wrapper V1 chỉ chấp nhận String, V2 có thể làm mọi token bị từ chối. Nếu tự “tạm chấp nhận mọi kiểu”, V3 có thể tạo token substitution.

Quy trình quản lý:

1. Version **hợp đồng AS–RS** rõ ràng, không chỉ version JAR.
2. Xác định field nào normative RFC và field nào custom.
3. Viết **consumer-driven contract tests** cho mỗi AS version.
4. Có compatibility window/canary khi đổi metadata shape.
5. Không nới policy chỉ để vượt lỗi production mà chưa có trust evidence.
6. Kiểm behavior khi thiếu field và thêm unknown field.
7. Nếu support cả hai dạng, **mỗi dạng được normalize và test explicit**.
8. Sau migration, loại bỏ compatibility path cũ và cập nhật tests.

**Backward compatibility không có nghĩa chấp nhận token không đáp ứng ranh giới bảo mật mới.**

## 45. Contract dưới dạng sơ đồ quyết định

```mermaid
flowchart TD
    T[Opaque token T] --> SHAPE{Token input acceptable?}
    SHAPE -->|No| INVALID[Reject invalid token]
    SHAPE -->|Yes| ROUTE[Choose trusted AS configuration]
    ROUTE --> CALL[Delegate.introspect T]
    CALL --> RESULT{Delegate result}
    RESULT -->|Active trusted principal| ISSUER{Issuer contract met?}
    RESULT -->|Inactive or rejected| INVALID
    RESULT -->|Unavailable/malformed| FAIL[Fail closed + infrastructure error]
    ISSUER -->|No| INVALID
    ISSUER -->|Yes| AUD{Audience matches RS?}
    AUD -->|No| INVALID
    AUD -->|Yes| REQ{Required metadata valid?}
    REQ -->|No| INVALID
    REQ -->|Yes| PASS[Return principal without privilege inflation]
    PASS --> AUTHZ[Scope + tenant + owner authorization]
```

Luồng này không có cạnh nối từ lỗi mạng sang `PASS`. **Đó là hình ảnh trực quan của hợp đồng fail closed**.

Nếu có cache:

```text
cache hit chỉ được dẫn đến PASS
khi entry được xác minh trước đó,
chưa hết hạn, đúng context,
và nằm trong revocation policy.
```

Không có đường tắt “AS down, skip issuer/audience”.

## 46. Deployment theo profile: một bean contract, nhiều AS endpoints

Một ứng dụng dùng:

```text
local   -> test AS
dev     -> dev AS
staging -> staging AS
prod    -> production AS
```

Phải đảm bảo **cùng invariants bảo mật**, dù URI, credential và timeout khác nhau.

Test:

- Production RS không gửi bearer token tới test AS.
- Secret của production không xuất hiện trong `application-local.yml`.
- Env/command-line override không đưa production endpoint sang dev.
- Custom bean thực sự đọc effective properties, không hardcode localhost.
- Mock introspector chỉ tồn tại trong `src/test/java`/isolated test context.
- Không cấu hình `@Profile("!prod")` để chấp nhận mọi token.
- AS outage trong staging/prod không bật accept-all fallback.
- Secret rotation không thay đổi issuer/audience authorization semantics.

**Profile là cấu hình môi trường, không là điều kiện cho phép bỏ authentication.**

## 47. Quan sát contract tại runtime mà không lộ credential

Các metrics hữu ích:

```text
introspection_calls_total{result="active"}
introspection_calls_total{result="inactive"}
introspection_calls_total{result="as_auth_failure"}
introspection_calls_total{result="timeout"}
introspection_calls_total{result="malformed"}
custom_contract_rejections_total{reason="wrong_audience"}
custom_contract_rejections_total{reason="wrong_issuer"}
custom_contract_rejections_total{reason="missing_subject"}
introspection_latency_seconds_bucket{...}
introspection_cache_hits_total
revocation_visibility_lag_seconds
```

Các label trong ví dụ là **mẫu thiết kế metrics**, không phải tự động có sẵn trong Spring.

Không dùng:

```text
introspection_calls_total{token="raw-access-token"}
introspection_calls_total{sub="alice@example.com"}
```

Dữ liệu nhạy cảm và high cardinality gây rủi ro và tăng chi phí. Nếu cần correlation, dùng request ID hoặc fingerprint HMAC được kiểm soát, không log raw Bearer token.

Runtime alert nên tách:

- Spike `active:false`: client/token lifecycle.
- Spike `AS caller auth failure`: RS credential/rotation.
- Spike `timeout/503`: AS/network outage.
- Spike `wrong_audience`: token substitution hoặc deployment mismatch.
- Spike `missing metadata`: AS contract drift.

## 48. Những anti-pattern phá contract custom

| Anti-pattern | Vi phạm | Cách sửa |
| --- | --- | --- |
| Catch mọi exception rồi tạo principal | Fail open | Propagate/handle lỗi, không authenticate |
| Tự parse token opaque thành subject | Token untrusted | Delegate AS introspection |
| Coi HTTP 200 của AS là active | `active:false` cũng 200 | Kiểm Boolean active |
| Chuyển `"active":"true"` thành true | Sai RFC response type | Reject malformed |
| Dùng `client_id` thay `sub` luôn | Sai subject semantics | Tách user/service profiles |
| Trỏ AS theo query/header client | SSRF/credential leakage/trust confusion | Trusted AS routing |
| Thêm `ROLE_ADMIN` khi scope thiếu | Privilege escalation | Strict allowlist mapping |
| Bỏ audience vì scope đúng | Token substitution | Audience/resource validation |
| Substring match audience | Tăng accept set sai | Exact/canonical comparison |
| Ghi raw token trong URL/cache key | Credential leak | Header/form + HMAC key |
| Cache active vô hạn | Revoked token usable | Bounded TTL/revocation |
| Cache chỉ theo raw token ở multi-RS | Projection leak | Partition issuer/RS/tenant |
| Delegate hai lần tùy tiện | Load/latency/race | Single authoritative call |
| Custom bean injection chính kiểu nó | Circular dependency | Build delegate riêng |
| Đăng ký thêm filter Bearer riêng | Double auth/bypass | Resource-server DSL |
| Mock `opaqueToken()` rồi kết luận HTTP contract pass | Bỏ qua introspection | HTTP stub + filter test |
| Dùng JS truthiness khi parse AS JSON | String accepted as Boolean | Strict schema validation |
| Bỏ TLS hostname verification ở staging | MITM token/secret | Trusted TLS config |
| Thấy `cnf` là đã kiểm DPoP/mTLS | Proof bypass | Verify sender proof/cert |
| Nuốt AS 401 thành invalid user token | Sai incident diagnosis | Phân loại caller auth failure |
| Đưa cả principal attrs ra response | Privacy disclosure | Minimum metadata/DTO |

## 49. Ma trận kiểm thử contract custom

| # | Input/trạng thái | Kỳ vọng |
| --- | --- | --- |
| 1 | Token null/rỗng | Reject |
| 2 | Token hợp lệ + đúng issuer/aud/sub | Principal hợp lệ |
| 3 | Token không biết | Reject |
| 4 | Token revoked | Reject |
| 5 | Token expired | Reject |
| 6 | AS trả `200 active:false` | Reject |
| 7 | AS trả `200 active:true` | Chỉ đi tiếp sau contract validations |
| 8 | `active` thiếu | Reject |
| 9 | `active:"true"` | Reject |
| 10 | AS 401 caller credential | Fail closed, infra category |
| 11 | AS 429/503 | Fail closed, bounded retry |
| 12 | AS timeout/TLS error | Fail closed |
| 13 | Wrong issuer | Reject |
| 14 | Missing issuer với strict profile | Reject |
| 15 | Wrong audience Billing | Reject |
| 16 | Near-match audience Orders-admin | Reject |
| 17 | Audience String đúng | Accept nếu các rule khác đạt |
| 18 | Audience Collection đúng | Accept nếu policy cho phép |
| 19 | Audience thiếu/sai kiểu | Reject khi required |
| 20 | Subject thiếu ở user-only | Reject |
| 21 | Machine token thiếu user sub | Policy service-only, không tự tạo user |
| 22 | Tenant khác | Reject theo context |
| 23 | Scope không có `orders:read` | Không cấp `SCOPE_orders:read` |
| 24 | Unknown scope | Không cấp quyền nhạy cảm |
| 25 | Raw request header `X-Role: admin` | Không có tác động |
| 26 | `exp` = now | Reject theo policy |
| 27 | `nbf` trong tương lai | Reject |
| 28 | Cache TTL vượt `exp` | Bị giới hạn |
| 29 | Revocation trong TTL | Quan sát đúng stale SLA |
| 30 | Cache context Orders/Billing | Không trộn |
| 31 | Cache tenant A/B | Không trộn |
| 32 | AS outage + cache expired | Reject |
| 33 | 100 concurrent calls T | Không leak principal/race |
| 34 | HTTP request to AS | POST form, không token query |
| 35 | AS auth header | Đúng RS credential, không leak |
| 36 | Malformed JSON | Không tạo principal |
| 37 | Redirect AS sang host lạ | Không forward token/credential |
| 38 | Spring Security filter chain | Gọi đúng custom introspector |
| 39 | Test `opaqueToken()` | Không coi là HTTP introspection test |
| 40 | Spring version upgrade | Contract tests vẫn pass hoặc migration rõ |
| 41 | DPoP-bound thiếu proof | Reject theo sender-binding policy |
| 42 | mTLS-bound sai cert | Reject |
| 43 | Logs/metrics có raw token | Test fail/redaction |
| 44 | New AS metadata version | Compatibility tests đúng |
| 45 | Principal bị return từ outage fallback | Test phải phát hiện security violation |
| 46 | Custom authority mapper | Không tự tăng authorities |
| 47 | Principal thiếu attributes do AS projection | Theo contract: explicit reject/approved fallback |
| 48 | Production uses test AS URI | Startup/deployment validation fail |
| 49 | Owner/tenant ACL phía service | Reject dù principal có scope |
| 50 | Refresh/revoke token rotation | Không reuse metadata từ token cũ quá policy |

Một **bộ test chất lượng** nên phân chia cases thành unit của wrapper, HTTP contract AS stub, Spring filter integration và staging E2E. Không mọi ca đều cần chạy ở tất cả tầng, nhưng phải có ít nhất một tầng chứng minh từng invariant.

## 50. Checklist trước khi đưa custom introspector vào production

### Contract security

- [ ] Xác định rõ issuer, audience, scope, subject kind, tenant và required metadata.
- [ ] `active:false` luôn bị từ chối.
- [ ] AS/network/credential failure không tạo principal.
- [ ] Không parse opaque token để tự xác thực.
- [ ] Không tự tăng authorities vượt quyền được AS cấp.
- [ ] Audience/issuer được so sánh theo contract, không substring.
- [ ] User và service tokens có policy riêng.
- [ ] Sender-binding proof/cert được kiểm nếu token bound.
- [ ] Owner/tenant business authorization tồn tại ngoài introspector.

### Integration và vận hành

- [ ] Dùng delegate `SpringOpaqueTokenIntrospector` khi đủ nhu cầu.
- [ ] Bean custom không circular dependency; không duplicate filter.
- [ ] HTTP POST/credential/TLS/timeout được cấu hình và test.
- [ ] AS URI và secret theo từng profile, không commit secret.
- [ ] Cache TTL ≤ expiry/revocation SLA; key phân vùng issuer/RS/tenant.
- [ ] Không log raw token, AS secret hoặc full metadata.
- [ ] Metrics phân biệt invalid token, wrong audience và AS outage.
- [ ] Có budget retry/circuit breaker nhưng luôn fail closed.
- [ ] Có runbook credential rotation, AS outage và contract drift.
- [ ] AS response per-RS privacy projection được tôn trọng.

### Kiểm thử và migration

- [ ] Unit tests cho required/missing/wrong-type metadata.
- [ ] HTTP stub tests cho `active:true/false`, AS 401/429/5xx và timeout.
- [ ] MockMvc raw Bearer header kiểm filter/provider/custom wiring.
- [ ] Không đánh đồng `opaqueToken()` với introspection test.
- [ ] Concurrency, cache isolation và revocation tests được viết.
- [ ] Canary/contract tests khi AS thay schema hoặc Spring nâng version.
- [ ] Staging E2E xác minh token lifecycle/issuer/audience với AS thật.
- [ ] Regression suite phát hiện khi bỏ validation hoặc thêm fallback allow.
- [ ] Rollback không tái kích hoạt version custom không an toàn.

## 51. Câu hỏi tự kiểm tra

**1. “Contract custom” của introspector gồm những gì?**  
Gồm tiền điều kiện đầu vào, điều kiện trả principal, error semantics, metadata/authority, AS trust, timeout/cache và security/privacy invariants.

**2. Tại sao custom nên bọc `SpringOpaqueTokenIntrospector` thay vì tự viết HTTP?**  
Để tái sử dụng xử lý RFC 7662, caller credentials, active status và parser, giảm nguy cơ viết sai.

**3. `active:true` có đủ cho Orders API không?**  
Không. Còn audience, issuer, scopes, tenant/subject và owner/ACL theo contract.

**4. `200 {"active":false}` là thành công hay thất bại?**  
HTTP introspection request thành công, nhưng **token inactive**, không được tạo principal.

**5. AS HTTP 401 khác `active:false` thế nào?**  
401 có thể là RS caller credential sai; `active:false` là kết quả được AS trả cho một query introspection hợp lệ.

**6. Nếu AS timeout có được cấp `SCOPE_orders:read` tạm không?**  
Không. Đó là fail open.

**7. `aud` thiếu theo RFC 7662 có luôn sai chuẩn không?**  
Không. `aud` là optional theo RFC; có thể bị từ chối theo **RS contract** nếu required.

**8. Vì sao không dùng `startsWith` để so audience?**  
Có thể chấp nhận nhầm resource gần giống như Orders-admin.

**9. `sub` có luôn biểu diễn người dùng không?**  
Không. Machine/client_credentials token có thể thiếu hoặc dùng subject theo profile khác.

**10. Tại sao không tạo bean wrapper nhận `OpaqueTokenIntrospector` cùng kiểu một cách mù quáng?**  
Dễ gặp circular dependency hoặc tự inject wrapper. Nên tạo delegate riêng rồi bọc.

**11. Cache intropection cần phân vùng theo gì?**  
Issuer, RS/caller, tenant và policy version bên cạnh token fingerprint được bảo vệ.

**12. Token revoked có bị chặn tức thì nếu cache còn TTL không?**  
Không chắc; phải đo stale window và bảo đảm revocation SLO.

**13. Authority mapping có được tự tạo `ROLE_ADMIN` không?**  
Không, trừ khi có entitlement/policy đáng tin và được phê duyệt; không dựa trên token text/request header.

**14. Custom có thể bỏ qua `issuer` nếu AS không trả field không?**  
Không được bỏ trust issuer; có thể dùng contract endpoint/caller binding được kiểm chứng thay cho field, với tests tương ứng.

**15. `opaqueToken()` trong MockMvc có test AS HTTP không?**  
Không. Nó inject Authentication.

**16. Test nào kiểm đúng HTTP wire contract?**  
WireMock/MockWebServer AS với `SpringOpaqueTokenIntrospector` thật, assert POST/form/auth header và response semantics.

**17. Vì sao `cnf` không đủ để khẳng định DPoP/mTLS an toàn?**  
Phải kiểm proof/cert của request hiện tại và binding với token.

**18. Tại sao cần test wrong-type metadata?**  
Để ngăn parser/mapper coi chuỗi Boolean, object lạ hoặc timestamp sai kiểu là hợp lệ.

**19. Nâng cấp Spring Security cần làm gì với custom introspector?**  
Kiểm API/exception/authority/attribute mapping và chạy consumer-driven contract tests, không chỉ compile thành công.

**20. Một custom introspector an toàn có tính chất quan trọng nhất gì?**  
**Khi không có bằng chứng token hợp lệ đúng resource, nó không trả một Authentication principal thành công và không tự cấp thêm quyền.**

## 52. Tài liệu tham khảo

- [Spring Security — Servlet OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): cấu hình, `SpringOpaqueTokenIntrospector`, `OpaqueTokenAuthenticationProvider`, custom introspector và scope authorities.
- [Spring Security — OpaqueTokenIntrospector Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): interface và `introspect(String)` contract.
- [Spring Security — SpringOpaqueTokenIntrospector Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html): HTTP delegate/builder cấu hình.
- [Spring Security — BadOpaqueTokenException Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/BadOpaqueTokenException.html): invalid opaque token exception.
- [Spring Security — OAuth2IntrospectionException Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OAuth2IntrospectionException.html): base introspection exception.
- [Spring Security — Testing OAuth 2.0](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()` và giới hạn test support.
- [Spring Security — Servlet Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html): extraction bearer token và header security.
- [Spring Security — Reactive Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): `ReactiveOpaqueTokenIntrospector` và WebFlux khác Servlet.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): config data, env/secret và property precedence.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, caller authentication, status, privacy, cache.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): HTTP Bearer transport và error challenge.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): OAuth AS, RS, client, access tokens.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revoke và token state.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): audience/resource constraints.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): audience restriction, replay, credential protection.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): DPoP key confirmation và replay protection.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): mTLS sender-constrained access tokens.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): OAuth implementation hardening.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny-by-default, least privilege, resource authorization.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): redact credentials và hạn chế dữ liệu nhạy cảm trong logs.

> **Ghi nhớ:** **Đảm bảo contract custom** nghĩa là custom `OpaqueTokenIntrospector` giữ nguyên nền tảng **RFC 7662 introspection + Spring Security authentication**, rồi chỉ bổ sung những quy tắc RS cần: **issuer/audience/subject kind/tenant/authority/time/privacy**. Thành công chỉ khi token được xác minh hợp lệ và metadata đáp ứng contract; token `active:false`, AS timeout/401/5xx, metadata sai hoặc scope không đủ **không bao giờ tạo đường tăng quyền/fail open**. Ưu tiên bọc `SpringOpaqueTokenIntrospector`, giữ mapper quyền tối thiểu, kiểm cache theo expiry/revocation và phân vùng issuer/RS/tenant, kiểm thực bằng unit + HTTP stub + MockMvc + staging E2E. **Một bản custom đáng tin là bản có thể chứng minh bằng tests rằng mọi đường bypass, thiếu metadata, sai resource và lỗi hạ tầng đều không được tạo principal có quyền.**
