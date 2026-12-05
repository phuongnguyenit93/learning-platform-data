# Map lỗi introspection trong Spring Security: phân biệt token sai với Authorization Server không khả dụng

Khi một **OAuth 2.0 Resource Server (RS)** nhận **opaque access token**, nó thường không thể tự giải mã token để suy ra danh tính, scope hay thời hạn như với một JWT tự mô tả. Thay vào đó, RS gửi token đến **Authorization Server (AS)** hoặc dịch vụ xác minh được ủy quyền thông qua **OAuth 2.0 Token Introspection (RFC 7662)**. Câu trả lời của AS quyết định liệu RS có đủ bằng chứng để tạo `Authentication` hay không. Nhưng **không phải mọi lần introspection thất bại đều có cùng ý nghĩa**.

**Map lỗi introspection** là quá trình phân loại, bảo toàn và chuyển đổi kết quả của AS thành hành vi bảo mật và HTTP response **đúng bản chất**: token không hợp lệ thường dẫn đến **401 `invalid_token`**; token có hiệu lực nhưng không đủ quyền thao tác thường dẫn đến **403**; AS timeout, TLS lỗi, credential introspection của RS bị từ chối hoặc HTTP 5xx là **lỗi xác minh/phụ thuộc**, tuyệt đối **không đồng nghĩa token đã bị thu hồi**. Khi không xác minh được, hệ thống phải **không cấp quyền**, nhưng có thể cần trả **503** theo hợp đồng API và cơ chế exception handling được kiểm thử.

Bài thuộc chương **Custom introspector** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Mục tiêu là thiết kế cơ chế lỗi cho opaque token trong Spring Security, liên kết với scope, audience, expiry, revocation, introspection caching, khả năng chịu lỗi và sự khác biệt với JWT. Nội dung chủ yếu dùng **Spring Security Servlet/MVC**; các loại exception và code Java được xác định theo Spring Security hiện đại, nhưng phải đối chiếu phiên bản dự án. **SPECIAL_NOTE không có ràng buộc bổ sung.**

> **Quy tắc bất biến:** **`active:false` là một kết luận có thẩm quyền từ AS trong ngữ cảnh caller**, còn **AS timeout là không có kết luận**. Hai trường hợp đều không được tạo `Authentication`, nhưng **không được trộn thành một loại lỗi**, không tự đánh dấu token `active:true`, không kéo dài cache quá TTL và không đưa dữ liệu nhạy cảm vào response/log.

## 1. Vì sao “map lỗi” là một bài toán an ninh, không chỉ xử lý exception?

Giả sử AS bị gián đoạn 20 giây. Có ba cách phản ứng:

| Cách xử lý | Hậu quả | Đánh giá |
| --- | --- | --- |
| Bắt mọi exception và tạo principal mặc định | Token giả, token đã revoke hoặc token sai audience có thể vào API | **Fail-open, nghiêm cấm** |
| Bắt mọi exception và trả `401 invalid_token` | Không cấp quyền, nhưng đánh đồng downtime với token sai; client có thể logout/re-authorize không cần thiết | **Bảo mật nhưng sai ngữ nghĩa, gây lỗi vận hành** |
| Phân biệt token invalid và dependency unavailable, đều không cấp quyền | Client/monitoring hiểu đúng; xử lý retry, alert, cache và SLO có kiểm soát | **Thiết kế khuyến nghị** |

Map lỗi ảnh hưởng đến:

1. **Xác thực:** có tạo `SecurityContext` hợp lệ hay không?
2. **Quyền truy cập:** token có đúng audience, scope và đối tượng không?
3. **Trải nghiệm client:** yêu cầu đăng nhập lại hay retry sau khi hạ tầng phục hồi?
4. **Khả năng chịu lỗi:** timeout, circuit breaker, retry/backoff và cache được xử lý thế nào?
5. **Thu hồi:** `active:false` sau revoke phải được phản ánh trong SLO, không bị fallback che khuất.
6. **Bảo mật thông tin:** lỗi công khai không tiết lộ token tồn tại, `sub`, `client_id` hay credential của RS.
7. **Điều tra:** 401 do token sai phải đo riêng với 5xx/503 do AS gặp sự cố.

**Không sửa một lỗi 401/503 bằng `permitAll()`**, gắn `ROLE_USER` mặc định hay chấp nhận token khi AS unreachable. Những cách đó biến lỗi availability thành lỗi bảo mật.

## 2. Bốn ranh giới và bốn nơi có thể phát sinh lỗi

```mermaid
flowchart LR
    C["OAuth Client"] -->|"Authorization: Bearer T1"| RS["Spring Resource Server"]
    RS --> BR["BearerTokenResolver"]
    BR --> AP["OpaqueTokenAuthenticationProvider"]
    AP --> IN["Custom / SpringOpaqueTokenIntrospector"]
    IN -->|"POST /introspect; RS credentials"| AS["Authorization Server"]
    AS --> IN
    IN --> AP
    AP --> AUTH["Authentication + authorities"]
    AUTH --> POL["Audience, scope, object policy"]
    POL --> HANDLER["Business API"]
```

| Ranh giới | Lỗi đặc trưng | Ai nên xử lý? |
| --- | --- | --- |
| **Client → RS, parse credential** | Không Bearer, header sai format, token lặp header | `BearerTokenResolver` / authentication filter |
| **RS → AS, network và caller auth** | Timeout, DNS/TLS, RS secret hết hạn, AS 429/5xx | HTTP client + introspector + infrastructure error mapping |
| **AS → RS, token state và schema** | `active:false`, JSON malformed, thiếu metadata bắt buộc | `OpaqueTokenIntrospector` + token-level policy |
| **RS → service, authorization** | Đúng token nhưng sai audience, scope thiếu, không sở hữu object | Authentication policy, `SecurityFilterChain`, method/domain authorization |

Không dùng một `catch (Exception)` bao quanh toàn bộ bốn bước rồi trả cùng response. Đầu vào malformed chưa cần gửi AS; lỗi transport không có nghĩa token invalid; thiếu business permission không đồng nghĩa authentication thất bại.

## 3. RFC 7662: HTTP 200 và `active` là hai lớp trạng thái khác nhau

Một request introspection:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_demo_T1&token_type_hint=access_token
```

Khi token còn hiệu lực, AS có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "sub": "user-123",
  "client_id": "sales-portal",
  "scope": "orders.read",
  "aud": "orders-api",
  "exp": 1999999999
}
```

Khi token **không active, không tồn tại ở AS, hoặc caller không có quyền introspect token cụ thể**, RFC 7662 quy định một **introspection query được xác thực và có định dạng đúng** phải nhận:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

**Hai điều cần tránh nhầm:**

- **HTTP 200 của introspection nghĩa là AS xử lý request ở tầng giao thức**, **không** chứng minh token active. Phải kiểm JSON `active`.
- **`active:false` không cho biết vì sao**: expired, revoked, unknown token hoặc caller không được phép xem token. RS không được suy ra tên user, client hoặc lý do chi tiết từ một kết quả như vậy.

RFC 7662 yêu cầu field **`active`** (Boolean). Các trường `scope`, `aud`, `sub`, `client_id`, `exp` là **tùy chọn trong chuẩn**, nhưng có thể là **bắt buộc theo hợp đồng riêng của RS** để kiểm authorization.

## 4. RFC 7662: HTTP 401 từ AS không có nghĩa token người dùng sai

RFC 7662 mục 2.3 tách **lỗi introspection endpoint** khỏi **token inactive**:

| Kết quả AS → RS | Ý nghĩa đúng | Không được suy ra |
| --- | --- | --- |
| `200 {"active":false}` | AS không công nhận token cho caller | Không suy ra token chắc chắn bị revoke |
| **401** khi RS dùng client credentials sai | **RS introspection client authentication bị từ chối** | Không suy ra access token của end user invalid |
| **401** khi RS dùng bearer credential cho introspection sai/thiếu quyền | Credential/quyền **của RS caller** không hợp lệ | Không coi credential này là token người dùng |
| **403** nếu AS triển khai policy này | Caller/endpoint chưa được phép theo AS contract; kiểm implementation | Không tự diễn giải là thiếu scope của protected API |
| **429** | AS/gateway rate-limit hoặc capacity policy | Không tự đánh dấu token inactive |
| **500/502/503/504** | Dependency/AS/network error | Không cấp quyền, nhưng không tuyên bố token revoked |
| **204, empty 200, malformed JSON** | Protocol/response contract invalid | Không coi là token active |

**Phân biệt hai Authorization headers**:

- **Client → RS**: `Authorization: Bearer T1`, credential cần xác minh.
- **RS → AS**: `Authorization: Basic ...` hoặc cơ chế AS cho phép, credential xác thực **Resource Server caller**.

Nếu AS trả 401 cho request introspection, không có cơ sở kết luận T1 bị thu hồi. Đội vận hành cần kiểm **RS client registration, secret/certificate, tenant và quyền introspection**.

## 5. Ma trận lỗi tổng hợp: nguồn, quyết định và HTTP response

| Điều xảy ra | Nhóm lỗi nội bộ | Token được nhận? | HTTP RS → Client thường áp dụng |
| --- | --- | --- | --- |
| Không token vào protected route | `missing_credential` | Không | **401** Bearer challenge |
| Bearer malformed hoặc duplicate Authorization | `invalid_request` | Không | **400** theo resolver/policy |
| AS trả `active:false` | `invalid_token` | Không | **401 `invalid_token`** |
| AS xác nhận token nhưng metadata sai audience | `invalid_token_for_resource` | Không | Thường **401 `invalid_token`** |
| AS active, aud đúng, scope thiếu | `insufficient_scope` | Đã xác thực, nhưng bị từ chối | **403** |
| AS active, scope đúng, user không sở hữu object | `object_access_denied` | Đã xác thực, nhưng bị từ chối | **403/404** theo policy |
| AS timeout, TLS/DNS lỗi | `dependency_unavailable` | Không | Có thể **503** sau khi cấu hình mapping |
| AS trả 401 cho RS caller | `introspection_client_auth_failure` | Không | **5xx/503** tại RS, alert security/operations |
| AS trả 429 | `introspection_rate_limited` | Không | **503** hoặc lỗi dependency đã chuẩn hóa; rate limit ở RS khác là 429 |
| AS trả 5xx | `introspection_upstream_error` | Không | **502/503** theo hợp đồng dịch vụ |
| JSON response không hợp lệ | `introspection_protocol_error` | Không | Lỗi dependency/protocol; không cấp quyền |
| Cache `active:true` còn TTL khi AS tạm lỗi | `cached_validation` | Có thể theo policy **đã được duyệt trước** | Tiếp tục authorization nếu cache còn hợp lệ; không fail-open |
| Cache đã hết TTL và AS lỗi | `verification_unavailable` | Không | **503** hoặc dependency error đã cấu hình |

**Các status HTTP là đích thiết kế**, không phải cam kết rằng Spring Security mặc định phân biệt mọi loại lỗi như bảng. Việc chuyển `AuthenticationServiceException` thành **503** cần cấu hình và integration test; mặc định một số cấu hình có thể trả **401/challenge hoặc lỗi server khác**.

## 6. Những lớp Spring Security cần biết khi map lỗi

Trên **Spring Security Servlet** với opaque token, các thành phần chính:

| Loại | Vai trò |
| --- | --- |
| `BearerTokenAuthenticationFilter` | Trích credential từ request, thực hiện authentication |
| `OpaqueTokenAuthenticationProvider` | Gọi introspector và chuyển principal đã xác minh thành Authentication |
| `OpaqueTokenIntrospector` | Interface `introspect(String token)` |
| `SpringOpaqueTokenIntrospector` | Implementation gọi AS theo RFC 7662 |
| `OAuth2AuthenticatedPrincipal` | Metadata/authorities từ introspection thành công |
| `BearerTokenAuthentication` | Authentication thành công của opaque bearer |
| `BadOpaqueTokenException` | Tín hiệu token opaque không hợp lệ |
| `OAuth2IntrospectionException` | Lỗi chung của introspection; bao gồm `BadOpaqueTokenException` là subclass |
| `InvalidBearerTokenException` | Authentication failure đại diện Bearer token invalid |
| `AuthenticationServiceException` | Authentication thất bại vì hệ thống/dịch vụ xác minh gặp lỗi |
| `AuthenticationEntryPoint` | Xử lý phản hồi khi authentication thất bại ở HTTP layer |
| `BearerTokenAuthenticationEntryPoint` | Tạo Bearer challenge theo RFC 6750 |
| `AccessDeniedHandler` | Xử lý authenticated caller không đủ quyền |

**Điểm chính xác về hệ phân cấp exception:** `BadOpaqueTokenException extends OAuth2IntrospectionException`; cả hai là **runtime exceptions**, không phải `AuthenticationException`. Lớp **`OpaqueTokenAuthenticationProvider`** chuyển chúng thành exception thuộc Spring Authentication pipeline.

Không viết:

```java
// SAI: thứ tự catch này khiến nhánh BadOpaqueTokenException không thể đạt.
try {
    return delegate.introspect(token);
} catch (OAuth2IntrospectionException failure) {
    // Bao trùm cả BadOpaqueTokenException.
    handleDependencyError(failure);
} catch (BadOpaqueTokenException invalid) {
    handleInvalidToken(invalid);
}
```

Phải **bắt subclass trước**, rồi parent exception.

## 7. Cách OpaqueTokenAuthenticationProvider chuyển exception

Theo mã nguồn Spring Security hiện hành, `OpaqueTokenAuthenticationProvider` có logic tương đương:

```java
// Pseudocode rút gọn diễn đạt ý nghĩa, KHÔNG copy nguyên source thư viện.
try {
    principal = introspector.introspect(bearerToken);
} catch (BadOpaqueTokenException invalid) {
    throw new InvalidBearerTokenException("Invalid token", invalid);
} catch (OAuth2IntrospectionException dependency) {
    throw new AuthenticationServiceException(
        "Unable to verify access token", dependency);
}
```

Kết quả quan trọng:

```mermaid
flowchart TD
    T["OpaqueTokenIntrospector.introspect(T1)"] --> R{"Kết quả?"}
    R -- "Principal hợp lệ" --> A["BearerTokenAuthentication"]
    R -- "BadOpaqueTokenException" --> B["InvalidBearerTokenException"]
    R -- "OAuth2IntrospectionException khác" --> D["AuthenticationServiceException"]
    B --> EP["AuthenticationEntryPoint\nBearer invalid_token / 401"]
    D --> CP["Custom dependency error mapping\n503 nếu đã cấu hình"]
    A --> AUTH["Scope, audience, object authorization"]
```

**Không phải mọi `RuntimeException` tự được provider chuẩn hóa**. Một lỗi lập trình trong custom converter hoặc lỗi parse ngoài nhánh được xử lý có thể đi thành lỗi server khác. Cần **test malformed response/schema** và không cố biến mọi `NullPointerException` thành token invalid.

**Quan trọng:** thông báo exception từ HTTP client/AS có thể chứa URL, nội dung lỗi hoặc metadata nhạy cảm; khi tạo exception mới, dùng **public message cố định** và chỉ giữ cause trong luồng observability có phân quyền, không echo `getMessage()` trực tiếp ra client.

## 8. Đề xuất taxonomy lỗi ổn định cho ứng dụng

Thay vì rải nhiều chuỗi “timeout”, “invalid” khắp log, định nghĩa **mã lỗi nội bộ với cardinality thấp**:

| Mã sự kiện nội bộ | Tầng phát hiện | Có retry tự động? | Hành động vận hành |
| --- | --- | --- | --- |
| `token_inactive` | AS introspection | **Không**, trừ request mới có token mới | Theo dõi invalid token/replay |
| `wrong_audience` | Token-level RS policy | Không | Kiểm resource indicator/AS config |
| `scope_missing` | API authorization | Không | Client xin quyền phù hợp, theo consent policy |
| `object_denied` | Domain policy | Không | Kiểm owner/tenant/business rule |
| `as_connect_timeout` | HTTP client | Có thể retry **bounded** | Cảnh báo latency/reachability |
| `as_read_timeout` | HTTP client | Có thể retry **bounded** | Điều chỉnh timeout/backpressure |
| `as_tls_error` | TLS | Không retry mù | Kiểm certificate/hostname/truststore |
| `as_client_auth_error` | AS 401 | Không retry vô hạn | Kiểm secret/cert/RS registration |
| `as_rate_limited` | AS/gateway 429 | Chỉ theo backoff/`Retry-After` tin cậy và budget | Kiểm quota/capacity |
| `as_5xx` | AS/gateway 5xx | Chỉ bounded | Circuit breaker, on-call |
| `as_protocol_error` | Malformed/empty response | Không retry vô hạn | Kiểm schema/rollout tương thích |
| `as_unavailable_cache_expired` | Cache/circuit breaker | Không fail-open | Dependency unavailable |

**Các mã này là taxonomy của ứng dụng**, không phải `error` chuẩn trong RFC 7662 hay RFC 6750. Chúng phục vụ **metrics, audit, alert và runbook**; public response chỉ công bố những gì contract cho phép.

Không lưu raw access token, refresh token hoặc `client_secret` kèm mã lỗi.

## 9. Decorate introspector để giữ đúng loại lỗi

Trong nhiều hệ thống, cách ít rủi ro nhất là **không sửa HTTP introspection từ đầu** mà bọc `OpaqueTokenIntrospector` chuẩn bằng một decorator. Wrapper có thể ghi metrics **không nhạy cảm** và làm sạch thông báo exception.

```java
package example.security;

import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class SafeErrorMappingIntrospector implements OpaqueTokenIntrospector {

    public interface ValidationMetrics {
        void record(String outcome);
    }

    private final OpaqueTokenIntrospector delegate;
    private final ValidationMetrics metrics;

    public SafeErrorMappingIntrospector(
            OpaqueTokenIntrospector delegate, ValidationMetrics metrics) {
        this.delegate = Objects.requireNonNull(delegate);
        this.metrics = Objects.requireNonNull(metrics);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        try {
            OAuth2AuthenticatedPrincipal verified = delegate.introspect(token);
            if (verified == null) {
                metrics.record("protocol_error");
                // Delegate trả null không phải bằng chứng token inactive.
                throw new OAuth2IntrospectionException(
                    "Introspection contract violation");
            }
            metrics.record("verified");
            return verified;
        } catch (BadOpaqueTokenException invalid) {
            metrics.record("token_inactive");
            // Giữ đúng subclass để provider chuyển thành InvalidBearerTokenException.
            throw new BadOpaqueTokenException("Invalid access token", invalid);
        } catch (OAuth2IntrospectionException unavailable) {
            metrics.record("verification_unavailable");
            // Giữ class cha để provider chuyển thành AuthenticationServiceException.
            throw new OAuth2IntrospectionException(
                "Access token verification unavailable", unavailable);
        }
    }
}
```

### Những bất biến của decorator

1. **Luôn gọi `delegate.introspect(token)` trước** khi công nhận principal.
2. **`BadOpaqueTokenException` được giữ là lỗi token**, không chuyển thành positive result.
3. **`OAuth2IntrospectionException` khác là lỗi xác minh**, không bị đổi thành `BadOpaqueTokenException`.
4. Nếu delegate **trả null**, coi là **vi phạm contract** và xử lý fail-closed như lỗi xác minh, không tạo principal trống.
5. **Không log `token`**, nội dung introspection body hay `principal.getAttributes()`.
6. Metrics ghi **nhóm outcome tĩnh**, không thêm token, user hoặc client ID làm label.
7. **Không catch mọi `RuntimeException`** để tự động gán nhóm lỗi; programming bugs cần được phát hiện và điều tra riêng, nhưng cũng không được cấp quyền.

Đây là **lớp phân loại ở mức exception**, chưa tự phân biệt timeout với TLS/429/AS 401: delegate chuẩn có thể wrap các lỗi HTTP trong `OAuth2IntrospectionException`. Nếu cần chi tiết nguyên nhân, bổ sung **telemetry tại HTTP client boundary** hoặc phân tích **cause type có kiểm soát**, không parse chuỗi exception.

## 10. Map lỗi transport: đừng parse chuỗi “401”, “timeout”

Ví dụ code kém tin cậy:

```java
// SAI: phụ thuộc message của RestClient/JDK/localization/phiên bản.
if (exception.getMessage().contains("401")) {
    throw new BadOpaqueTokenException("Invalid token");
}
```

Một AS HTTP 401 ở **introspection endpoint** thường nói về **credential của RS**, không phải Bearer token client. Đoạn trên biến sự cố client secret thành `invalid_token`.

Nếu cần phân loại nguyên nhân, ưu tiên **typed HTTP status** từ transport:

```java
import java.net.SocketTimeoutException;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;

static String dependencyCategory(Throwable error) {
    Throwable current = error;
    boolean resourceAccessSeen = false;
    for (int depth = 0; depth < 8 && current != null; depth++) {
        if (current instanceof RestClientResponseException http) {
            int code = http.getStatusCode().value();
            if (code == 401 || code == 403) return "as_client_auth_error";
            if (code == 429) return "as_rate_limited";
            if (code >= 500 && code < 600) return "as_5xx";
            return "as_protocol_error";
        }
        if (current instanceof SocketTimeoutException) {
            return "as_timeout";
        }
        if (current instanceof ResourceAccessException) {
            // ResourceAccessException có thể bọc SocketTimeoutException.
            // Tiếp tục duyệt cause để phân loại nguyên nhân cụ thể hơn.
            resourceAccessSeen = true;
        }
        current = current.getCause();
    }
    return resourceAccessSeen ? "as_transport_error" : "verification_unavailable";
}
```

**Đây là mã minh họa cho stack HTTP dùng Spring `RestClient`/`RestOperations`**; các client khác (`WebClient`, Apache HC, JDK HttpClient, Reactor) có exception types khác nhau. Nó giả định lớp introspector giữ lại cause khi wrap. Nếu transport không còn giữ status, phải instrument **tại nơi thực hiện HTTP request**, không đoán từ text.

**Không dùng classifier này để tự tạo principal.** Nó chỉ phục vụ metrics, SLO và hướng xử lý retry/alert. Với AS response không có status typed hoặc exception lạ, nhóm an toàn là `verification_unavailable`; tuyệt đối không “không nhận diện được lỗi thì cho qua”.

## 11. Spring Boot wiring: bean custom introspector và SecurityFilterChain

Cấu hình mẫu:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-api-introspection
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
app:
  security:
    expected-audience: orders-api
```

**`client-id`/`client-secret` là credential của RS dùng để hỏi AS**, khác `client_id` của OAuth client được cấp token. Secret phải được inject bằng secret manager/environment phù hợp, không hardcode vào source/repository/log.

Ví dụ tạo một bean decorator dùng `SpringOpaqueTokenIntrospector`. Mã sử dụng builder **`withIntrospectionUri(...)` trong phiên bản Spring Security hỗ trợ API này (6.5+)**:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class OpaqueErrorConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
        String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
        String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
        String clientSecret
    ) {
        OpaqueTokenIntrospector delegate = SpringOpaqueTokenIntrospector
            .withIntrospectionUri(uri)
            .clientId(clientId)
            .clientSecret(clientSecret)
            .build();

        SafeErrorMappingIntrospector.ValidationMetrics safeMetrics =
            outcome -> {
                // Metric với outcome được allowlist, tuyệt đối không log token.
                // TODO: nối vào MeterRegistry / security audit có phân quyền.
            };

        return new SafeErrorMappingIntrospector(delegate, safeMetrics);
    }
}
```

**Không tạo hai bean cùng kiểu** khiến Spring Boot/Resource Server dùng nhầm delegate thô. Nếu cấu hình chain chỉ định explicit `introspector(...)`, nó có thể ưu tiên một instance khác bean đã đăng ký. Cần **integration test chứng minh request thật đi qua custom mapping**.

**Thông số HTTP client** (connect/read timeout, TLS trust, connection pool, Basic/mTLS auth) phải được tùy biến bằng API/hình thức được phiên bản cụ thể hỗ trợ; chỉ khai báo ba property trên **chưa có nghĩa** đã có circuit breaker, retry hay error mapping 503.

## 12. AuthenticationEntryPoint: chuyển lỗi dependency thành 503 có kiểm soát

Sau khi `OpaqueTokenAuthenticationProvider` đổi lỗi introspection thành `AuthenticationServiceException`, cần một **HTTP authentication failure handler** biết phân biệt nó với invalid token. Ví dụ:

```java
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.oauth2.server.resource.web.BearerTokenAuthenticationEntryPoint;

@Configuration
class ApiAuthenticationFailureConfiguration {

    @Bean
    AuthenticationEntryPoint safeBearerEntryPoint() {
        AuthenticationEntryPoint bearer = new BearerTokenAuthenticationEntryPoint();

        return (request, response, authException) -> {
            if (authException instanceof AuthenticationServiceException) {
                // Dependency failure: không phát Bearer invalid_token challenge.
                response.setStatus(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
                response.setHeader("Cache-Control", "no-store");
                response.setContentType("application/json");
                response.setCharacterEncoding("UTF-8");
                response.getWriter().write(
                    "{\"error\":\"verification_unavailable\"}");
                return;
            }
            // InvalidBearerTokenException và các lỗi bearer auth khác:
            bearer.commence(request, response, authException);
        };
    }
}
```

Gắn handler vào chain:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersApiSecurity {

    @Bean
    SecurityFilterChain apiSecurity(
            HttpSecurity http, AuthenticationEntryPoint safeBearerEntryPoint)
            throws Exception {
        http
            // Chỉ áp dụng nếu API không xác thực bằng browser cookies.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/health/liveness").permitAll()
                .requestMatchers("/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .authenticationEntryPoint(safeBearerEntryPoint)
                .opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
```

**Đây là một HTTP policy minh họa**, không phải mặc định Spring Security. Tùy phiên bản/filter chain, `AuthenticationServiceException` có thể được wrapper khác xử lý và các exception ngoài `AuthenticationException` có thể đi đường khác. **Integration test** phải kiểm AS timeout thực sự trả 503 chứ không phải 401, 500 hoặc một response khác. Đối với ứng dụng có nhiều chain, cần đặt handler trên **đúng chain Resource Server**.

**Không trả cause/message từ AS** trong JSON công khai. `verification_unavailable` là mã lỗi ứng dụng cố định, không phải `invalid_token` theo RFC 6750. Nếu muốn dùng `Retry-After`, chỉ gửi khi có chính sách retry thực tế và giá trị đáng tin; không hứa AS sẽ hồi phục trong một thời gian chưa biết.

## 13. Phân biệt AuthenticationEntryPoint và AccessDeniedHandler

Một sai lầm phổ biến: cứ thấy 401/403 là sửa `OpaqueTokenIntrospector`. Thực ra:

```mermaid
flowchart TD
    REQ["Request protected API"] --> CREDS{"Bearer token hợp lệ?"}
    CREDS -- "Không" --> EP["AuthenticationEntryPoint\n401 invalid_token/missing"]
    CREDS -- "AS unavailable" --> DEP["Custom entry point\n503 verification_unavailable"]
    CREDS -- "Có" --> AUTH["Authentication đã xác minh"]
    AUTH --> RIGHTS{"Có scope/authority cần?"}
    RIGHTS -- "Không" --> AD["AccessDeniedHandler\n403"]
    RIGHTS -- "Có" --> OBJECT{"Có quyền trên object?"}
    OBJECT -- "Không" --> O["403/404 theo domain policy"]
    OBJECT -- "Có" --> OK["Controller xử lý"]
```

- **`AuthenticationEntryPoint`** xử lý authentication chưa thành công: thiếu credential, token invalid hoặc lỗi dịch vụ xác minh được đưa vào authentication pipeline.
- **`AccessDeniedHandler`** xử lý authorization bị từ chối khi caller đã có authentication phù hợp.
- **Domain policy** có thể chọn `403` hay `404` để hạn chế enumeration tài nguyên.
- **Global exception handler** của MVC không nhất thiết bắt lỗi phát sinh trong security filters **trước controller**; đừng dựa độc nhất vào `@ControllerAdvice` để map introspection exceptions.

Scope thiếu sau khi token active thường là **403**, không phải `active:false` và không phải lỗi AS. Wrong audience có thể được xử lý tại token validation bằng `BadOpaqueTokenException` (thường 401) hoặc bằng policy khác theo thiết kế; cần thống nhất với API contract.

## 14. Kiểm audience và metadata lỗi: không được mở quyền khi thiếu trường

Một token có:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": "billing-api"
}
```

Token có thể active đối với AS nhưng **không dành cho Orders API**. Nếu RS không kiểm `aud`, token của Billing có thể bị dùng sai đích. Decorator đơn giản:

```java
import java.util.Collection;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

final class OrdersAudienceIntrospector implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;

    OrdersAudienceIntrospector(OpaqueTokenIntrospector delegate) {
        this.delegate = delegate;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal p = delegate.introspect(token);
        Object aud = p.getAttribute("aud");
        boolean allowed = "orders-api".equals(aud)
            || (aud instanceof Collection<?> values
                && values.contains("orders-api")
                && values.stream().allMatch(String.class::isInstance));

        if (!allowed) {
            throw new BadOpaqueTokenException("Token not valid for this resource");
        }
        return p;
    }
}
```

Đây là **policy chặn token ở RS**, do đó lựa chọn `BadOpaqueTokenException` làm lỗi **không chấp nhận token tại resource hiện tại**. Nhưng **AS timeout phải giữ `OAuth2IntrospectionException`**, không được dùng cùng exception như wrong audience.

**Giới hạn ví dụ:** expected audience được hard-code từ **cấu hình đáng tin**, không từ `Host` hoặc `X-Audience` do client khai. Với nhiều audience/issuer cần contract chặt và chính sách điều phối riêng. Nếu `aud` thiếu trong response, có thể là AS cố ý không cung cấp metadata; RS cần nó thì **fail-closed**, không tự gán đúng audience.

## 15. Expiration, token state và lỗi schema

AS có thể trả `active:true` kèm `exp`, `nbf`, `iat` và những field khác. Trong RFC 7662, `active` là kết luận tổng hợp do AS đưa ra theo chính sách và trạng thái nó biết.

**Đặt ranh giới trách nhiệm:**

- **AS** kiểm token existence, grant status, expiry, revocation và token binding theo hợp đồng của mình.
- **RS** có thể kiểm lại `exp`/`nbf`, issuer, audience và schema nếu policy đòi hỏi; khi có cache, `exp` giúp giới hạn TTL.
- **RS authorization** kiểm scope, client/subject/tenant và quyền object.

| Dữ liệu lỗi | Kết luận nên có |
| --- | --- |
| `active:false` | `invalid_token`, không đoán revoked vs expired |
| `active:true` nhưng thiếu `exp` trong contract bắt buộc | **Không đủ metadata**; fail-closed |
| `exp` sai kiểu, ví dụ object/array | **Malformed introspection metadata**; không parse tùy tiện |
| `exp` đã qua dù AS nói active | Token không được chấp nhận theo RS policy; điều tra AS consistency |
| `nbf` trong tương lai | Token chưa hợp lệ theo RS policy |
| `aud` thiếu/sai loại | Không đủ bằng chứng đúng RS |
| `scope` thiếu nhưng route cần `orders.read` | Không cấp scope authority; protected operation bị từ chối |

Spring Security có thể **chuẩn hóa `exp` thành `Instant`** sau khi đọc JSON number; converter không nên giả định luôn nhận `Long`. Không đọc claim bằng cách decode chuỗi opaque như JWT. Khi schema response sai và parser ném exception, phải **không cấp quyền** và ghi nhận lỗi contract AS–RS (có thể cần phân biệt lỗi vận hành với token sai).

## 16. Thiết kế cache introspection: không biến outage thành token revoked

**Caching RFC 7662** là lựa chọn thiết kế với trade-off giữa latency và độ mới trạng thái. Một result `active:true` đã xác minh có thể được dùng trong **cửa sổ TTL ngắn được phê duyệt**, nhưng không thể làm mới vô hạn khi AS lỗi.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Spring Resource Server
    participant Cache as Introspection cache
    participant AS as Authorization Server
    C->>RS: Bearer T1, request #1
    RS->>Cache: Lookup
    Cache-->>RS: Miss
    RS->>AS: POST introspect T1
    AS-->>RS: active=true, exp, scope, aud
    RS->>Cache: Store positive result theo TTL
    RS-->>C: Response theo authorization
    AS->>AS: Revoke T1 (commit)
    C->>RS: Bearer T1, request #2
    RS->>Cache: Lookup
    alt Positive cache còn TTL
        Cache-->>RS: Có thể là active=true cũ
        Note over RS: Chỉ dùng trong revocation SLO đã chấp nhận
    else Cache hết TTL
        RS->>AS: Introspect lại
        AS--xRS: Timeout
        RS-->>C: Verification unavailable; không cho phép
    end
```

**Không trộn bốn trạng thái:**

1. **Cache miss**: chưa có kết quả, cần hỏi AS.
2. **Negative cache `active:false`**: AS từng xác minh token inactive ở thời điểm t.
3. **Dependency error**: AS không phản hồi; **không phải negative result**.
4. **Positive cache hết TTL**: bằng chứng cũ không còn được phép sử dụng.

### Quy tắc cache bắt buộc

- Cache key cần xem xét **issuer/AS, fingerprint token được bảo vệ, RS introspection caller, policy projection/version**.
- **Không cache theo `sub` hoặc `client_id`**: nhiều token cùng user/client có scope/audience/binding/expiration khác nhau.
- TTL không vượt `exp` nếu có và không vượt **revocation SLO** đã được thiết kế.
- Không dùng stale-while-revalidate vô hạn cho `active:true` khi AS outage.
- Không trả cached principal của RS A cho RS B nếu metadata disclosure khác nhau.
- Không đưa raw bearer token/fingerprint ổn định vào logs hay metric labels.
- Nếu token sender-constrained, cache introspection **không thay** DPoP/mTLS proof trên request hiện tại.

## 17. Negative caching, retry và tránh thăm dò trạng thái token

`active:false` có thể xuất hiện khi token hết hạn, đã revoke, không tồn tại hoặc caller không được xem token. Negative caching đôi khi giảm tải AS khi attacker gửi nhiều token sai, nhưng **không nên cho phép kẻ tấn công dễ dàng tạo vô số cache entries** gây bộ nhớ tăng vô hạn.

**Thiết kế negative cache:**

- TTL ngắn, giới hạn số entry và eviction policy.
- Cache key là token fingerprint có HMAC/key bảo mật, **không lưu raw token trong metrics**.
- Không lưu `active:false` để kết luận cụ thể “revoked” hay “unknown” khi AS không cung cấp.
- Không cache timeout/TLS/401 caller auth như một kết quả token inactive.
- Khi policy/AS configuration thay đổi, cần đánh giá invalidation/version.

**Retry có kiểm soát:**

| Lỗi | Retry ngay? | Lý do |
| --- | --- | --- |
| `active:false` | **Không** | AS đã có kết luận về token cho caller |
| AS 401 cho credential RS | **Không lặp vô hạn** | Cần sửa/rotate credential |
| Wrong audience/scope | **Không** | Đổi token/quyền hoặc cấu hình client |
| Timeout hoặc AS 502/503 | Có thể **bounded** và jitter | Lỗi có thể nhất thời, nhưng phải nằm trong request budget |
| AS 429 | Chỉ theo quota/backoff và giới hạn | Retry storm làm AS tệ hơn |
| Malformed response | Không retry vô hạn | Có thể là incompatibility sau release |
| Circuit breaker mở | Không retry từ mọi request | Giảm áp lực AS, fail closed |

Nếu có `Retry-After`, chỉ công bố/tuân theo khi là header đáng tin phù hợp policy. Không tự gửi raw bearer token đến AS khác chỉ để “thử lại ở nơi khác”.

## 18. Timeout, TLS, credential rotation và circuit breaker

Khi RS phụ thuộc introspection online, **lỗi verification** có thể trở thành vấn đề availability của toàn API. Mục tiêu là giảm tác động mà vẫn bảo mật.

| Cơ chế | Việc cần xác minh | Lỗi map thế nào? |
| --- | --- | --- |
| Connect timeout | AS không reachable | `verification_unavailable` |
| Read timeout | AS không trả kịp | `verification_unavailable` |
| TLS certificate/hostname | Không bỏ qua CA, hostname verification | `as_tls_error` nội bộ, API không cấp quyền |
| Introspection client secret | Secret đúng AS/tenant/environment, rotation có plan | AS 401 → cấu hình/caller auth failure, không phải invalid user token |
| Client certificate mTLS | RS thực sự có private key/cert đúng | Lỗi TLS/RS identity, không tự hạ cấp Basic |
| Connection pooling | Không để AS chậm chiếm hết threads | Dependency failure/circuit breaker |
| Retry budget | Không thổi phồng latency hoặc request rate | Giới hạn retry và backoff |
| Circuit breaker | Khi open, không cho token qua “đường tắt” | Fail-closed; có thể trả 503 |
| Regional fallback | AS của token phải đúng issuer/trust mapping | Không gửi token sang AS không sở hữu |

**Không có một timeout chuẩn cho mọi API**. Giá trị phụ thuộc latency budget và SLO. Việc dùng cache còn hạn theo policy không phải fail-open; **dùng stale cache quá hạn hoặc tự đánh dấu active** mới là fail-open.

## 19. Log, metrics và privacy: map lỗi mà không rò credential

Vì `OpaqueTokenIntrospector.introspect(String token)` nhận raw bearer token, một đoạn logging kém an toàn dễ biến hệ thống điều tra lỗi thành nguồn lộ bí mật:

```java
// SAI: có thể ghi bearer token, AS response, client secret và PII.
log.error("Introspection failed token=" + token, exception);

// NÊN: ghi mã lỗi và correlation ID do server tạo.
log.warn("Token verification failed category={} dependency={}",
         "as_timeout", "authorization-server");
```

Ví dụ security event tối thiểu:

```json
{
  "event": "oauth.introspection.verification_failure",
  "timestamp": "2026-12-05T10:00:00Z",
  "rs": "orders-api",
  "error_category": "as_timeout",
  "as_cluster": "auth-prod",
  "outcome": "fail_closed",
  "correlation_id": "req-demo-092"
}
```

**Nên có metrics** về số lượng `token_inactive`, `wrong_audience`, `scope_denied`, `as_timeout`, `as_client_auth_error`, `as_rate_limited`, `as_5xx`, `as_protocol_error`; latency introspection theo vùng/AS; cache hit/TTL; circuit-breaker state và revocation delay.

**Không log:**

- Raw `Authorization: Bearer`, access/refresh token, client secret, HTTP Basic header của RS.
- Request/response body introspection nguyên vẹn có `token`, `sub`, `client_id` hoặc extension claims.
- Private key/DPoP JWT, certificate content, session ID nhạy cảm.
- Full URL/query có `access_token`.
- Mọi user ID/token fingerprint làm metric label high-cardinality.

Nếu cần điều tra chuyên sâu, sử dụng **security audit có phân quyền, retention, mã hóa và cơ chế redaction**, không bật DEBUG raw HTTP ở production.

## 20. Phân biệt lỗi introspection với revocation endpoint RFC 7009

**RFC 7662** và **RFC 7009** phục vụ hai hành động khác nhau:

| Hành động | Endpoint | Ý nghĩa của HTTP 200 |
| --- | --- | --- |
| **Introspection** | `POST /introspect` | Query được xử lý; cần đọc JSON `active` |
| **Revocation** | `POST /revoke` | Revocation request thành công về mặt giao thức **kể cả token không hợp lệ/không tồn tại**, với caller/request hợp lệ |

Không được:

- Thấy revocation HTTP 200 rồi suy token **đang active**.
- Thấy introspection HTTP 200 rồi bỏ qua `active:false`.
- Thấy AS 401 ở introspection rồi đoán user token **bị thu hồi**.
- Bắt mọi lỗi revocation/introspection rồi trả một JSON “invalid_token” chung, khiến client hiểu sai.

Nếu user rút consent hoặc admin thu hồi grant, AS phải cập nhật token state; RS introspection nhận `active:false` sau khi trạng thái đã có hiệu lực. Caching/replication có thể làm việc phản ánh revoke bị trễ và cần đo **revocation SLO**, không đổ lỗi cho map HTTP.

## 21. Sender-constrained token: lỗi DPoP/mTLS không phải AS outage

Opaque token có thể là Bearer hoặc được ràng buộc với khóa/chứng chỉ:

- **DPoP (RFC 9449)**: AS có thể trả `cnf.jkt`; RS phải kiểm DPoP proof JWT **trên request hiện tại** (chữ ký, `htm`, `htu`, `iat`, `jti`, `ath`, nonce theo profile) và so key thumbprint.
- **mTLS certificate-bound (RFC 8705)**: RS phải xác minh client certificate thật và thumbprint `cnf["x5t#S256"]`.

| Lỗi | Phân loại | Không được làm |
| --- | --- | --- |
| AS introspection timeout với token DPoP | `verification_unavailable` | Không bỏ qua AS rồi chấp nhận proof JWT |
| Token active nhưng thiếu DPoP proof | Proof/authentication failure | Không tự chuyển sang Bearer |
| DPoP `ath` không khớp access token | Invalid proof | Không coi là scope thiếu |
| DPoP `jti` replay | Invalid/replayed proof | Không thử proof khác để tìm cái chấp nhận |
| mTLS client cert chưa được xác minh | Binding failure | Không tin header `X-Client-Cert` từ Internet |
| `cnf` thiếu khi RS bắt buộc sender constraint | Token/profile không đạt | Không tự cấp quyền |

**`OpaqueTokenIntrospector` chỉ nhận raw token**, không có đầy đủ HTTP method, URI, proof JWT và verified TLS certificate. Do đó **map lỗi DPoP/mTLS ở request-aware security component**, không cố nhét toàn bộ vào `introspect(String token)`.

## 22. Multi-issuer và failover: không dò token bằng cách gửi tới mọi AS

Opaque token **không chứa issuer claim tự đọc và xác minh được** theo một chuẩn JWT chung. Với nhiều Authorization Server, lỗi map sẽ sai nếu:

```text
Client -> RS: opaque token T1
RS thử AS-A: network error
RS thử AS-B: active=false
RS kết luận "token invalid" và không biết AS-A bị lỗi
```

**Điều không được làm:**

- Lấy issuer từ `X-Issuer` hoặc URL do client tự khai rồi gửi raw token đến đó.
- Quét mọi AS trong danh sách cho đến khi nơi nào trả `active:true`.
- Cho `active:false` của AS không sở hữu token phủ định kết quả của AS có thẩm quyền.
- Cache trạng thái token theo raw value mà không tách issuer/caller.
- Fallback từ opaque introspection sang `JwtDecoder` bất kỳ khi AS lỗi.

**Hướng đúng:** issuer selection phải dựa trên **configuration, token namespace/registry hoặc một luồng trust mapping đã được thiết kế**, có authentication và audit; lỗi của AS đúng issuer vẫn là `verification_unavailable` nếu không có cache còn hạn hợp lệ. Một token chỉ được gửi đến **issuer được ủy quyền xử lý nó**.

## 23. Unit test: lỗi token được giữ, lỗi dependency không bị biến dạng

Các unit test sau sử dụng JUnit 5 và **fake delegate** để kiểm `SafeErrorMappingIntrospector`, không cần kết nối AS.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class SafeErrorMappingIntrospectorTest {

    @Test
    void inactiveTokenStaysBadOpaqueTokenException() {
        OpaqueTokenIntrospector delegate = token -> {
            throw new BadOpaqueTokenException("AS says inactive");
        };
        List<String> metrics = new ArrayList<>();
        var wrapper = new SafeErrorMappingIntrospector(delegate, metrics::add);

        BadOpaqueTokenException error = assertThrows(
            BadOpaqueTokenException.class,
            () -> wrapper.introspect("synthetic-token"));

        assertEquals("Invalid access token", error.getMessage());
        assertEquals(List.of("token_inactive"), metrics);
    }

    @Test
    void dependencyFailureStaysIntrospectionException() {
        OpaqueTokenIntrospector delegate = token -> {
            throw new OAuth2IntrospectionException("AS timeout");
        };
        List<String> metrics = new ArrayList<>();
        var wrapper = new SafeErrorMappingIntrospector(delegate, metrics::add);

        OAuth2IntrospectionException error = assertThrows(
            OAuth2IntrospectionException.class,
            () -> wrapper.introspect("synthetic-token"));

        assertFalse(error instanceof BadOpaqueTokenException);
        assertEquals("Access token verification unavailable", error.getMessage());
        assertEquals(List.of("verification_unavailable"), metrics);
    }

    @Test
    void verifiedPrincipalIsPassedThrough() {
        var principal = new DefaultOAuth2AuthenticatedPrincipal(
            "user-123",
            Map.of("sub", "user-123", "aud", "orders-api"),
            List.of());
        OpaqueTokenIntrospector delegate = token -> principal;
        var wrapper = new SafeErrorMappingIntrospector(delegate, outcome -> {});

        assertSame(principal, wrapper.introspect("synthetic-token"));
    }

    @Test
    void nullPrincipalNeverBecomesValidAuthentication() {
        OpaqueTokenIntrospector delegate = token -> null;
        var wrapper = new SafeErrorMappingIntrospector(delegate, outcome -> {});

        assertThrows(OAuth2IntrospectionException.class,
            () -> wrapper.introspect("synthetic-token"));
    }
}
```

**Giới hạn:** test trên chứng minh **mapping của decorator**, không chứng minh transport HTTP, AS response schema, Spring provider hay error handler HTTP đã được wiring. Từng tầng cần một loại test khác.

## 24. Unit test provider: BadOpaqueTokenException khác lỗi verification

Có thể trực tiếp xác minh Spring `OpaqueTokenAuthenticationProvider` biến hai loại introspection exception thành hai loại `AuthenticationException` khác nhau:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.oauth2.server.resource.InvalidBearerTokenException;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthenticationToken;
import org.springframework.security.oauth2.server.resource.authentication.OpaqueTokenAuthenticationProvider;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class SpringProviderMappingTest {

    @Test
    void badOpaqueTokenBecomesInvalidBearerToken() {
        OpaqueTokenIntrospector introspector = token -> {
            throw new BadOpaqueTokenException("inactive");
        };
        var provider = new OpaqueTokenAuthenticationProvider(introspector);

        assertThrows(InvalidBearerTokenException.class,
            () -> provider.authenticate(new BearerTokenAuthenticationToken("bad")));
    }

    @Test
    void dependencyErrorBecomesAuthenticationServiceError() {
        OpaqueTokenIntrospector introspector = token -> {
            throw new OAuth2IntrospectionException("AS unreachable");
        };
        var provider = new OpaqueTokenAuthenticationProvider(introspector);

        assertThrows(AuthenticationServiceException.class,
            () -> provider.authenticate(new BearerTokenAuthenticationToken("t1")));
    }
}
```

**Tại sao kiểm test này?** Không cần đoán từ tên exception rằng lỗi nào tự thành 401/503. Đây là **điểm chuyển exception cụ thể** mà handler HTTP có thể dùng. Mã dùng các loại Spring Security hiện hành và cần chạy với dependency phiên bản dự án khi test/QA về sau.

## 25. Integration test: AS stub, filter chain và HTTP mapping thật

```mermaid
sequenceDiagram
    autonumber
    participant T as HTTP Integration Test
    participant RS as Spring Boot RS + SecurityFilterChain
    participant AS as Introspection Stub
    T->>RS: GET /api/orders/42, Bearer T_ACTIVE
    RS->>AS: POST /introspect
    AS-->>RS: 200 active=true, aud=orders-api, scope=orders.read
    RS-->>T: 200 nếu ownership hợp lệ
    T->>RS: Bearer T_INACTIVE
    RS->>AS: POST /introspect
    AS-->>RS: 200 active=false
    RS-->>T: 401 invalid_token
    T->>RS: Bearer T_UNKNOWN khi AS timeout
    RS->>AS: POST /introspect
    AS--xRS: Timeout
    RS-->>T: 503 verification_unavailable (nếu handler cấu hình)
    T->>RS: Bearer T_ACTIVE khi AS trả 401
    RS->>AS: POST /introspect, RS credential sai
    AS-->>RS: 401 Unauthorized
    RS-->>T: Dependency failure; không trả token invalid giả
```

**Một integration test đúng cần chứng minh:**

1. Request vào app đi qua **`BearerTokenAuthenticationFilter` và `SecurityFilterChain` thật**, không dùng principal giả.
2. App gửi **POST form** `token=...` tới **AS stub** đúng URI và dùng **credential test của RS**.
3. **AS HTTP 200 + `active:false`** dẫn tới token invalid, không gọi controller.
4. **AS timeout/TLS failure/5xx** không tạo `Authentication`, và trả đúng status theo handler đã cấu hình.
5. **AS 401 cho RS client secret** không bị hiểu là token của user đã hết hạn.
6. **Audience sai** bị từ chối dù `active:true`.
7. **Scope thiếu** trên authenticated principal dẫn đến 403, không phải `invalid_token`.
8. **Cache hết TTL** không làm hết lỗi timeout bằng cách dùng dữ liệu cũ.
9. **AS malformed response** không tạo principal hợp lệ, có metrics/alert.
10. Không có raw bearer token/introspection credential trong application logs, traces hoặc error response.

**`with(opaqueToken())` trong Spring Security Test không chạy introspection HTTP thật**. Nó phù hợp test controller authorization đã có authentication, **không đủ** chứng minh custom introspector, error mapping hay AS credentials đang hoạt động.

## 26. Ma trận test âm: trường hợp nào phải bị từ chối?

| Input / điều kiện | Outcome kỳ vọng |
| --- | --- |
| Không token vào route protected | 401, không tạo principal |
| Bearer token sai cú pháp | Authentication failure, không introspect token malformed |
| Hai Authorization headers chứa hai token | Reject theo strict resolver, không chọn một |
| AS `200 {"active":true}` đúng aud/scope | Cho phép **chỉ sau object policy** |
| AS `200 {"active":false}` | 401 `invalid_token` |
| AS `active:false` với token unknown | Không phân biệt public với revoked |
| AS `active:false` cho caller không được biết token | Không lộ token existence |
| AS HTTP 401 cho RS caller | Không đổi thành invalid user token |
| AS HTTP 403 vì caller policy | Dependency/caller authorization error |
| AS HTTP 429 | Không retry storm, fail closed |
| AS HTTP 500 | Dependency failure, không cấp quyền |
| AS HTTP 502/503/504 | Dependency failure, kiểm timeout/budget |
| AS TLS certificate mismatch | Không tắt TLS validation |
| DNS/connect timeout | Không tự tạo `Authentication` |
| Read timeout sau request gửi AS | Không coi token inactive, không log raw body |
| HTTP 200 + body trống | Protocol error; không cấp quyền |
| HTTP 200 + invalid JSON | Protocol error; không cấp quyền |
| HTTP 200 + `active` thiếu | Không cấp quyền, phát hiện contract violation |
| HTTP 200 + `active` sai kiểu | Không mặc định active |
| HTTP 200 + `active:true` nhưng thiếu `aud` bắt buộc | Token không đạt RS policy |
| HTTP 200 + `active:true`, aud là RS khác | Reject trước authorization |
| HTTP 200 + `active:true`, scope thiếu | 403 cho operation đòi scope |
| HTTP 200 + scope không đủ | 403; không đổi thành AS error |
| HTTP 200 + subject đúng nhưng object thuộc tenant khác | 403/404 theo domain policy |
| AS trả `exp` đã qua mà nói active | Reject theo RS policy và alert consistency |
| Mapping wrapper bắt sai thứ tự exception | Test phát hiện invalid bị ghi thành unavailable |
| Wrapper bắt `Exception` rồi trả principal mặc định | Test phải fail: không được cấp quyền |
| Provider nhận `BadOpaqueTokenException` | Spring mapping thành `InvalidBearerTokenException` |
| Provider nhận `OAuth2IntrospectionException` khác | Spring mapping thành `AuthenticationServiceException` |
| HTTP entry point gặp AuthenticationServiceException | 503 theo custom policy, không `invalid_token` |
| HTTP entry point gặp InvalidBearerTokenException | Bearer 401 challenge |
| AS credential rotation gây lỗi 401 | Alert config/credential, không ép user login lại |
| Cache `active:true` còn TTL | Dùng theo SLO và tiếp tục scope/aud checks |
| Cache `active:true` hết TTL, AS timeout | Không kéo dài TTL; verification unavailable |
| AS timeout bị lưu negative cache | Test phát hiện và loại bỏ |
| Cache chỉ theo `sub`, hai token khác aud/scope | Test fail; phải partition theo token/issuer/caller |
| DPoP token thiếu proof | Request-level validation từ chối |
| mTLS token có cert header giả | Từ chối, không tin Internet header |
| Multi-issuer gửi raw token đến AS không sở hữu | Test phát hiện exfil/trust error |
| Debug logs chứa `Authorization`/`token` | Redaction test fail |
| Prometheus labels dùng raw token/user ID | Không được phép |

**Test với token synthetic, AS stub và môi trường được cấp phép.** Không thử credential sản xuất trên hệ thống ngoài phạm vi cho phép và không đưa dữ liệu bí mật vào snapshot.

## 27. Tình huống xuyên suốt: AS lỗi nhưng client không cần đăng nhập lại

Giả sử `sales-portal` sử dụng opaque token T1 dành cho `orders-api`, scope `orders.read`:

| Thời điểm | Sự kiện | Ý nghĩa đúng | Response/policy |
| --- | --- | --- | --- |
| **10:00** | AS trả `active:true`, đúng audience/scope | T1 được công nhận | RS có thể cho phép sau ownership check |
| **10:01** | Client dùng token T2 không tồn tại, AS trả `active:false` | T2 không hợp lệ | **401 invalid_token** |
| **10:02** | AS timeout khi introspect T1 lần mới | RS **không biết** T1 còn active | **503** theo handler; không ép client re-login do “invalid token” |
| **10:03** | AS trả 401 cho RS vì secret hết hạn | **RS authentication** tới AS lỗi | Incident credential rotation; không khẳng định T1 revoked |
| **10:04** | Client có token đúng scope nhưng `aud=billing-api` | Token sai RS | RS từ chối invalid for resource |
| **10:05** | T1 active/aud đúng, client đọc order người khác | Domain policy từ chối | **403/404**, không đổ cho AS |
| **10:06** | AS hoạt động trở lại, user đã revoke T1 | AS trả `active:false` | **401 invalid_token** |
| **10:07** | Một replica RS còn cached active từ trước revoke | Có thể stale đến hết TTL | Thu hồi trong SLO đã duyệt, không gia hạn cache |

**Hai loại điều tra khác nhau:** invalid-token spike có thể do client dùng token cũ/replay; verification-unavailable spike có thể do outage, secret rotation, TLS/certificate hoặc AS capacity. Trộn chúng thành một dashboard `401_total` sẽ khiến đội vận hành phản ứng sai.

## 28. Runbook: điều tra lỗi introspection mà không tắt bảo mật

### Bước 1 — Kiểm nơi phát sinh

Theo **correlation ID**, xác định request đã đến `BearerTokenResolver` chưa, token đã được gửi đến AS chưa, AS trả JSON gì ở mức **outcome đã redact**, và exception được provider/entry point chuyển thành loại nào.

### Bước 2 — Phân biệt AS response và RS response

AS `HTTP 200 {"active":false}` → RS `401 invalid_token`. AS `HTTP 401` do RS secret sai → RS dependency failure, không phải `401 invalid_token` do token user. RS `403` có thể do scope/tenant, không phải introspection.

### Bước 3 — Kiểm chứng AS dependency

Xem TLS trust, DNS, latency, connection pool, `client-id`/secret/cert, quyền introspection, quota/rate-limit và gần đây có rotation/deploy không. Không ghi raw header/form body vào ticket.

### Bước 4 — Kiểm cache và revocation

Xác định token lookup cache có còn TTL, dữ liệu theo đúng issuer/RS caller không, replication lag và thời gian phản ánh revoke. **Không bật stale cache vô hạn** để giải quyết AS outage.

### Bước 5 — Khôi phục có kiểm soát

Sửa credential/AS/network/capacity, rollback cấu hình sai nếu cần; **không chuyển `denyAll` sang `permitAll`**, không bỏ audience check, không nhận JWT fallback ngoài chính sách.

### Bước 6 — Gắn regression tests

Với incident từng xảy ra, thêm AS-stub test đúng nguyên nhân (401 credential, TLS, timeout, 429, malformed JSON, active false), test HTTP status và log redaction. Đo thời gian phục hồi AS riêng với revocation SLO.

## 29. Checklist cuối và câu hỏi tự kiểm tra

### Checklist triển khai

- Nắm rõ khác biệt **token invalid**, **AS unavailable**, **RS caller auth failure**, **insufficient scope** và **object denied**.
- RFC 7662: HTTP 200 không thay `active`; inactive/unknown/out-of-scope caller → `active:false` khi query hợp lệ.
- AS 401 introspection thường thuộc **credential của RS**, không phải access token client.
- Spring provider phân biệt `BadOpaqueTokenException` và `OAuth2IntrospectionException` khác; test đúng phiên bản.
- Converter/decorator bắt subclass **trước superclass**, không catch mọi exception để tạo principal.
- Public response không echo `getMessage()` của HTTP client hoặc raw token.
- Đã cấu hình **AuthenticationEntryPoint** thích hợp nếu muốn dependency errors thành 503; không dựa vào mặc định.
- **AccessDeniedHandler**/domain policy riêng cho 403 thiếu scope và quyền object.
- Kiểm audience từ **cấu hình RS đáng tin**; thiếu metadata contract → fail-closed.
- Introspection HTTP client dùng HTTPS, TLS verification, timeout, retry budget, circuit breaker và secret manager.
- Cache key theo issuer/token fingerprint/caller, TTL/revocation SLO; không stale-extend khi AS outage.
- Không cache network failure như token inactive; negative cache có size/TTL hợp lý.
- Với sender-constrained token, kiểm DPoP/mTLS proof **mỗi request**, không chỉ `cnf` khi introspect.
- Không quét token qua nhiều AS, không dùng `X-Issuer` tự khai làm trusted routing.
- Log outcomes có cardinality thấp; không log Bearer/refresh token, client secret, introspection body.
- Unit test wrapper/provider; AS-stub integration test; HTTP filter-chain/entry-point test; fault injection/proxy test.
- Giám sát riêng 401 invalid token, 403 policy, 503 verification unavailable và AS 401 client auth.

### Câu hỏi tự kiểm tra

1. Khi AS trả `HTTP 200 {"active":false}`, token có hợp lệ không?
2. Khi AS trả **HTTP 401** cho introspection do RS client secret sai, có nên báo `invalid_token` cho OAuth client không?
3. `BadOpaqueTokenException` kế thừa từ loại exception nào?
4. `OpaqueTokenAuthenticationProvider` chuyển `BadOpaqueTokenException` và `OAuth2IntrospectionException` khác thành loại authentication exception nào?
5. Vì sao `401 invalid_token` và `503 verification_unavailable` không thể được dùng thay nhau?
6. Có cần **custom AuthenticationEntryPoint** để bảo đảm AS outage trả 503 không?
7. Khác biệt giữa `AuthenticationEntryPoint` và `AccessDeniedHandler` là gì?
8. Vì sao token `active:true` đúng scope nhưng `aud=billing-api` vẫn phải bị từ chối bởi `orders-api`?
9. Vì sao HTTP 200 từ AS chưa đủ để tạo `Authentication`?
10. Khi AS timeout, được phép tự tạo principal với `SCOPE_orders.read` để tránh outage không?
11. Nếu positive cache đã hết TTL, AS đang lỗi thì có được kéo dài TTL hay không?
12. Nếu HTTP client chỉ còn exception message “401”, có an toàn khi coi token invalid không?
13. `with(opaqueToken())` trong MockMvc có test được introspection HTTP và exception mapping của AS không?
14. DPoP `cnf.jkt` có thay thế proof JWT của request hiện tại không?
15. Muốn biết TLS/RS secret rotation làm AS 401, nên ghi những thông tin gì mà không lộ credential?

**Ghi nhớ:** **Map lỗi introspection là giữ đúng sự thật về token và hệ thống xác minh**. Trong Spring Security opaque Resource Server, **`BadOpaqueTokenException`** biểu diễn token không được công nhận và thường chuyển thành **`InvalidBearerTokenException`**; **`OAuth2IntrospectionException` khác** biểu diễn sự cố xác minh và thường chuyển thành **`AuthenticationServiceException`**. **HTTP 200 + `active:false`** không phải token active; **AS 401 cho RS** không phải bằng chứng user token sai; **scope thiếu** là authorization failure khác. Hệ thống phải **fail-closed nhưng không đánh tráo lỗi**, map 503 có chủ đích và kiểm thử, bảo vệ token/credential trong logs, đồng thời duy trì TTL/revocation SLO.

**Tài liệu chuẩn và mã nguồn tham khảo:**

- **RFC 7662** — *OAuth 2.0 Token Introspection*, đặc biệt mục 2.2–2.3: https://www.rfc-editor.org/rfc/rfc7662.html
- **RFC 6750** — *OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- **RFC 7009** — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- **RFC 8705** — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- **RFC 9449** — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- **RFC 9700** — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
- **Spring Security** — *Servlet OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- **Spring Security API** — *OAuth2IntrospectionException*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OAuth2IntrospectionException.html
- **Spring Security API** — *BadOpaqueTokenException*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/BadOpaqueTokenException.html
- **Spring Security source** — *OpaqueTokenAuthenticationProvider.java*: https://github.com/spring-projects/spring-security/blob/main/oauth2/oauth2-resource-server/src/main/java/org/springframework/security/oauth2/server/resource/authentication/OpaqueTokenAuthenticationProvider.java
- **Spring Security source** — *SpringOpaqueTokenIntrospector.java*: https://github.com/spring-projects/spring-security/blob/main/oauth2/oauth2-resource-server/src/main/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.java
- **Spring Security** — *Servlet Authentication Architecture*: https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html
- **Spring Security** — *Testing OAuth 2.0 with MockMvc*: https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html
