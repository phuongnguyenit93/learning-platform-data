# Kiểm thử token inactive: xác minh opaque access token bị từ chối đúng cách từ Authorization Server đến API

Trong hệ thống **OAuth 2.0** dùng **opaque access token**, Resource Server (RS) thường không đọc trực tiếp được token để biết token thuộc ai, có scope gì hay còn hiệu lực không. RS xác minh token qua **Authorization Server (AS)** bằng **RFC 7662 Token Introspection**. Khi AS trả về `{"active":false}`, đây là một kết luận quan trọng: **RS không được công nhận credential đó cho request hiện tại**. Nhưng chỉ kiểm thử rằng phương thức `introspect(...)` có ném exception là **chưa đủ**. Một bug ở Spring Security filter chain, cache, audience policy hoặc gateway vẫn có thể tạo principal giả, cho phép controller chạy hay trả response mơ hồ.

**Kiểm thử token inactive** cần chứng minh xuyên suốt: AS trả lời theo chuẩn, introspector phân loại đúng, Spring Authentication pipeline từ chối token, HTTP API trả **401 `invalid_token`** khi phù hợp, không ghi/chia sẻ credential nhạy cảm, không tạo side effect nghiệp vụ, không để cache stale hoặc sự cố AS biến thành **fail-open**.

Bài thuộc chương **Testing opaque token** trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, với phạm vi học: phân biệt opaque token và JWT, Resource Server xác minh hiệu lực qua introspection, scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi để thiết kế hệ thống an toàn. Trọng tâm ở đây là **test token inactive**, không phải dạy lại toàn bộ OAuth. Ví dụ dùng **Spring Security Servlet/MVC**, Spring Boot, JUnit 5, MockMvc và WireMock; cần đối chiếu dependencies/API với phiên bản dự án. Không có ràng buộc SPECIAL_NOTE bổ sung.

> **Bất biến cần test:** Nếu AS trả `active:false` trong một introspection query hợp lệ của caller có quyền, **không có `Authentication` hợp lệ được tạo từ token đó**; protected endpoint phải từ chối, thông thường **401 với Bearer `invalid_token`**. Ngược lại, AS timeout, TLS lỗi hoặc trả HTTP 401 do credential của chính RS sai là **không có kết luận token**, không được giả thành `active:false` hoặc kết luận “user token revoked”.

## 1. Mục tiêu học tập và tiêu chí “test đạt”

Sau bài này, người học có thể:

1. Giải thích chính xác `active:false` theo RFC 7662, khác với **HTTP status 200** của introspection.
2. Xây dựng bộ token fixture **unknown, expired, revoked, visibility-denied, not-yet-valid** theo hợp đồng AS.
3. Unit test `OpaqueTokenIntrospector` và `OpaqueTokenAuthenticationProvider` khi gặp `BadOpaqueTokenException`.
4. Kiểm tra **real Bearer header qua Spring Security filter chain**, thay vì chỉ mock principal.
5. Dùng AS stub để test `POST /introspect`, authentication của RS caller, form body và response `active:false`.
6. Phân biệt 401 `invalid_token` với **400 `invalid_request`**, **403 `insufficient_scope`** và **5xx/503 verification unavailable**.
7. Test **không tạo business side effect** khi token inactive, kể cả lỗi cache/concurrency/gateway.
8. Thiết kế test revocation/TTL, negative caching, multi-resource, sender-constrained token và AS outage.
9. Đưa negative tests và privacy assertions vào CI, không dùng raw production credential.

**Tiêu chí pass tối thiểu** không chỉ là `HTTP status == 401`. Phải có đồng thời:

- **Đúng nguyên nhân test**: AS stub thực sự trả `active:false` cho token đã gửi, không phải request bị 401 do sai route hoặc AS credential.
- **Đúng contract công khai**: Bearer challenge, không lộ token/AS error nội bộ.
- **Đúng kết quả bảo mật**: không tạo principal hợp lệ, không chạy nghiệp vụ/ghi dữ liệu.
- **Đúng ranh giới phụ thuộc**: AS được gọi đúng issuer và RS caller, cache không cung cấp stale positive vượt policy.

## 2. RFC 7662: thế nào là token inactive?

Introspection query hợp lệ:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-test-credential>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_test_T_UNKNOWN&token_type_hint=access_token
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active":false}
```

**HTTP 200 ở AS nghĩa là introspection query được xử lý thành công về mặt giao thức; token vẫn inactive.** Field `active` là **Boolean bắt buộc** trong response RFC 7662. Một response có `"active":"false"` (string) hoặc thiếu field `active` **không phải** response hợp lệ để ứng dụng tự diễn giải tùy tiện.

Theo **RFC 7662 mục 2.2**, AS trả `active:false` khi token:

- không còn `active` theo trạng thái AS;
- **không tồn tại tại AS đó**;
- hoặc **Resource Server đang gọi không được phép introspect token cụ thể** dù request introspection hợp lệ và đã được xác thực.

**`active:false` cố ý không phân biệt nguyên nhân.** RS/client không được suy ra chắc chắn token bị revoke, expired hay unknown; AS nên hạn chế lộ chi tiết. Phương pháp test có thể biết nguyên nhân vì **test fixture** tự tạo token/AS state, nhưng **public response** không nên công bố chi tiết này.

## 3. AS HTTP 200 `active:false` khác AS HTTP 401 và RS HTTP 401

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: GET /api/orders/42 + Bearer T_UNKNOWN
    RS->>AS: POST introspect(T_UNKNOWN) + RS credentials
    AS-->>RS: HTTP 200 {"active":false}
    RS-->>C: HTTP 401 Bearer invalid_token
    Note over RS,AS: Một test độc lập khác
    C->>RS: GET /api/orders/42 + Bearer T_UNKNOWN
    RS->>AS: POST introspect + RS credential SAI
    AS-->>RS: HTTP 401 Unauthorized
    Note over RS: Không có verdict về token T_UNKNOWN
    RS-->>C: Dependency error; 503 nếu custom mapping
```

| Vị trí 401 | Credential liên quan | Diễn giải | Test mong đợi |
| --- | --- | --- | --- |
| **Client → RS: 401** | Bearer access token của client | Token không được RS chấp nhận làm credential hoặc thiếu credential | Bearer challenge và không cấp quyền |
| **RS → AS: HTTP 401** | Introspection client secret/mTLS hoặc caller bearer credential của RS | Caller authentication **của RS** thất bại | Không diễn giải thành user token inactive |
| **AS → RS: HTTP 200 `active:false`** | Token đang được introspect | AS không công nhận token cho caller | RS từ chối; thường 401 `invalid_token` |
| **AS → RS: HTTP 5xx/timeout** | Phụ thuộc xác minh | **Không có kết luận** token | Fail closed, dependency error |

**Đây là test phân biệt bắt buộc.** Nếu AS 401 do client secret RS sai mà hệ thống trả `401 invalid_token` cho mọi OAuth client, người dùng có thể bị ép refresh/login hàng loạt mà không sửa được vấn đề.

## 4. Lý do token bị inactive: fixture biết, API không tiết lộ

| Fixture synthetic | Trạng thái test AS | Expected introspection | Public outcome |
| --- | --- | --- | --- |
| `T_UNKNOWN` | AS không từng phát hành token | `200 {"active":false}` | 401 invalid_token |
| `T_REVOKED` | AS commit revoke/grant invalidation | `200 {"active":false}` | 401 invalid_token |
| `T_EXPIRED` | Thời gian hiệu lực đã kết thúc | `200 {"active":false}` | 401 invalid_token |
| `T_SUSPENDED` | AS policy chặn/suspend grant hoặc token | `200 {"active":false}` nếu profile AS quy định | 401 invalid_token |
| `T_FUTURE` | Token chưa đến `nbf`, nếu AS có khái niệm này | `200 {"active":false}` theo AS contract | 401 invalid_token |
| `T_OTHER_CALLER` | Token tồn tại nhưng RS caller không được xem | `200 {"active":false}` theo RFC 7662 khi query hợp lệ | 401, không tiết lộ lý do |
| `T_ACTIVE` | Hợp lệ, có đúng audience/scope | `200 {"active":true,...}` | Tiếp tục authorization |
| `T_ACTIVE_WRONG_AUD` | AS active, `aud=billing-api` tại Orders | AS có thể trả true + aud khác | Orders reject, thường 401 |
| `T_ACTIVE_NO_SCOPE` | AS active, aud đúng nhưng scope thiếu | `200 active:true` | 403 nếu operation yêu cầu scope |
| `T_AS_UNAVAILABLE` | AS timeout/5xx | **Không có valid introspection verdict** | Dependency unavailable, không tạo principal |

**Lưu ý về `T_FUTURE`/`T_SUSPENDED`:** RFC 7662 không bắt buộc AS phải có trạng thái cụ thể tên “suspended”, cũng không bắt buộc một loại token nào có `nbf`. Fixture phải **theo AS profile**. Không suy luận trạng thái sản xuất từ tên synthetic token.

## 5. Đường đi của token inactive trong Spring Security

```mermaid
flowchart TD
    H["Authorization: Bearer T_INACTIVE"] --> F["BearerTokenAuthenticationFilter"]
    F --> RES["BearerTokenResolver"]
    RES --> PROVIDER["OpaqueTokenAuthenticationProvider"]
    PROVIDER --> IN["OpaqueTokenIntrospector"]
    IN --> AS["AS /introspect"]
    AS --> ACTIVE{"active?"}
    ACTIVE -- "false" --> BAD["BadOpaqueTokenException"]
    BAD --> INVALID["InvalidBearerTokenException"]
    INVALID --> EP["BearerTokenAuthenticationEntryPoint"]
    EP --> HTTP["HTTP 401 + WWW-Authenticate\nBearer invalid_token"]
    ACTIVE -- "true" --> POLICY["aud/exp/scope/object policy"]
    AS -- "timeout / 5xx" --> UNAV["OAuth2IntrospectionException\nAuthenticationServiceException"]
    UNAV --> D["Custom unavailable response\nno Authentication"]
```

**Những lớp nên nắm** trên Servlet stack:

| Class/interface | Vai trò test |
| --- | --- |
| `BearerTokenAuthenticationFilter` | Nhận Bearer credential từ HTTP request |
| `DefaultBearerTokenResolver` | Phân tích header; malformed credential thuộc test khác với inactive |
| `OpaqueTokenAuthenticationProvider` | Gọi introspector và tạo `BearerTokenAuthentication` nếu hợp lệ |
| `OpaqueTokenIntrospector` | Điểm seam để fake/mock AS result trong unit/component test |
| `SpringOpaqueTokenIntrospector` | Implementation thực hiện HTTP introspection (API theo version) |
| `BadOpaqueTokenException` | Inactive/invalid token từ introspector |
| `InvalidBearerTokenException` | Lỗi authentication mà provider ném khi token invalid |
| `BearerTokenAuthenticationEntryPoint` | Tạo Bearer challenge/401 tương ứng |
| `OAuth2IntrospectionException` | Lỗi chung introspection, khác `BadOpaqueTokenException` cần phân loại |
| `AuthenticationServiceException` | Lỗi phụ thuộc xác minh sau mapping ở provider |

**Không test chỉ bằng cách assert exception message**. Có phiên bản Spring Security thay thông báo; contract quan trọng là **exception type, HTTP status/challenge và không cấp quyền**.

## 6. Đừng nhầm unit test với end-to-end test

| Cấp test | Thao tác | Chứng minh | Không chứng minh |
| --- | --- | --- | --- |
| **Unit introspector decorator** | Fake delegate ném `BadOpaqueTokenException` | Wrapper giữ đúng loại lỗi | HTTP AS, Spring filter |
| **Unit provider** | Dùng `OpaqueTokenAuthenticationProvider` với fake introspector | Conversion sang `InvalidBearerTokenException` | HTTP 401 thực |
| **Spring component/MockMvc** | Bearer HTTP header, real filter chain, fake introspector bean | Request inactive bị chặn trong Spring | AS protocol thật |
| **AS-stub integration** | WireMock/MockWebServer trả HTTP 200 active:false | Form POST, RS credentials, parsing, chain, challenge | Production AS/token store |
| **AS contract/staging** | Issuer test cấp/revoke token thật trong môi trường được phép | State transition thực của AS | Production mọi vùng/replica |
| **Gateway/E2E** | Gửi request qua gateway/CDN/backend | Routing, challenge preservation, cache behavior | Điều kiện bảo mật chưa được assert |
| **Fault/chaos** | AS timeout, Redis down, revoke race | Fail-closed và khả năng chịu lỗi | Scope/object semantics nếu không test |

**Spring Security Test `with(opaqueToken())` đặt một Authentication giả vào test request**; nó tốt cho authorization test **sau khi xác thực** nhưng **không chứng minh** AS trả `active:false` được map thành HTTP 401. Để test inactive phải gửi **HTTP `Authorization: Bearer T_INACTIVE`** qua pipeline thật.

## 7. Định nghĩa test fixture và đảm bảo tính tái lập

Một bộ test nên có tập tokens giả và behavior độc lập:

```yaml
scenario: opaque-token-inactive
resourceServer: orders-api
asIntrospectionEndpoint: http://127.0.0.1:18080/introspect
testCases:
  - token: T_UNKNOWN
    asHttpStatus: 200
    asBody: {"active": false}
    expectedResourceStatus: 401
    expectedBearerError: invalid_token
  - token: T_REVOKED
    asHttpStatus: 200
    asBody: {"active": false}
    expectedResourceStatus: 401
    expectedBearerError: invalid_token
  - token: T_ACTIVE
    asHttpStatus: 200
    asBody:
      active: true
      aud: orders-api
      scope: orders.read
      sub: user-42
    expectedResourceStatus: 200
  - token: T_AS_UNAVAILABLE
    asHttpStatus: 503
    expectedResourceStatus: 503
    expectedErrorPolicy: verification_unavailable
```

Đây là **test-specification YAML minh họa**, không phải một format chuẩn của Spring Boot, WireMock hay RFC 7662. Từng case cần được map thành stub có **matcher token riêng**; không stub mọi request cùng trả active:false, vì như vậy không phân biệt được token đúng và sai.

**Dữ liệu test không phải production token**. Không dùng token đang hoạt động của người thật; không lưu client secret production trong source, snapshots hoặc CI artifacts.

## 8. Bất biến HTTP cần assert với token inactive

Một request:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer T_INACTIVE
Accept: application/json
```

Response mong đợi:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

**Các assertions nên có:**

1. Status **401** theo Bearer resource server policy.
2. Header **`WWW-Authenticate`** có **`Bearer`** và `error="invalid_token"` trong trường hợp token đã gửi nhưng bị từ chối.
3. Không tạo response nghiệp vụ success, không gọi controller nếu authentication thất bại.
4. Không có token, `sub`, `client_id`, AS response payload hoặc client secret trong header/body lỗi.
5. Nếu có JSON body, nó **không thay thế** `WWW-Authenticate`.
6. `Cache-Control: no-store` là header phòng ngừa cache nhầm thông tin xác thực; nếu project yêu cầu, test nó rõ thay vì giả định framework thêm.
7. Request thật đã được gửi đến đúng AS stub hoặc cache hợp lệ, không bị reject do một route không tồn tại.

**Không áp dụng mọi assertion vào mọi trường hợp:** request **không có token** nên có Bearer challenge nhưng theo RFC 6750 **SHOULD NOT kèm `invalid_token` error code**; nếu authenticated mà thiếu scope, response thường là **403** chứ không phải 401.

## 9. Tách 401 vì inactive khỏi 400 malformed và 403 insufficient scope

| Input | Kết quả kỳ vọng | Phần nào nên được test? |
| --- | --- | --- |
| Không Authorization | 401 Bearer challenge, thường không error | Missing credential |
| Authorization Bearer `T_INACTIVE` | 401 `invalid_token` | AS token-state verdict |
| Token malformed ở HTTP transport | 400 `invalid_request` hoặc status theo strict resolver | Parse, không nhất thiết gọi AS |
| Hai Authorization headers | Reject ambiguous credentials | Gateway + Servlet resolver |
| Token active nhưng `aud` sai | Reject token for resource (thường 401) | Audience guard, không nhầm inactive |
| Token active, aud đúng, scope thiếu | 403 `insufficient_scope`/403 | Authorization handler |
| Token active/scope đủ nhưng object tenant khác | 403/404 theo business policy | Object authorization |
| AS HTTP 401 (RS Basic sai) | Không tạo principal; lỗi dependency | Caller auth vs user token state |
| AS timeout/5xx | Không có verdict; dependency unavailable | Fail-closed và error mapping |

**Test inactive phải khóa đúng nguyên nhân**: dùng AS stub trả `200 active:false` và xác minh AS request đã xảy ra. Nếu một test kỳ vọng 401 nhưng app thật ra trả 401 vì thiếu Bearer token do gateway đã xóa header, test đó **không chứng minh chức năng introspection**.

## 10. Unit test OpaqueTokenIntrospector: giữ nguyên BadOpaqueTokenException

Khi viết custom `OpaqueTokenIntrospector` (decorator audience, caching, audit, resilience), một anti-pattern nghiêm trọng là bắt tất cả exceptions và trả principal mặc định. Trước tiên, test chính sách wrapper **không nuốt lỗi inactive**.

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class InactiveIntrospectorDecoratorTest {

    @Test
    void inactiveTokenMustBeRejectedNotConvertedToAnonymousPrincipal() {
        OpaqueTokenIntrospector delegate = token -> {
            throw new BadOpaqueTokenException("Inactive token");
        };
        // Decorator thật của dự án nên được thay vào đây.
        OpaqueTokenIntrospector underTest = token -> delegate.introspect(token);

        assertThrows(BadOpaqueTokenException.class,
            () -> underTest.introspect("T_INACTIVE"));
    }

    @Test
    void unknownAsFailureMustNotBecomeBadOpaqueToken() {
        OpaqueTokenIntrospector delegate = token -> {
            throw new OAuth2IntrospectionException("AS timeout");
        };
        OAuth2IntrospectionException failure = assertThrows(
            OAuth2IntrospectionException.class,
            () -> delegate.introspect("T_UNVERIFIED"));

        assertFalse(failure instanceof BadOpaqueTokenException);
    }
}
```

Đây là **unit test minh họa phương pháp**, không phải kiểm một decorator cụ thể vì `underTest` hiện chỉ forward. Với decorator thật, thay `underTest` bằng instance production và assert **wrapper không đổi `BadOpaqueTokenException` thành successful principal**.

### Nếu có cache decorator

Các test bổ sung:

- `T_INACTIVE` → có thể negative cache ngắn theo policy, **không positive cache**.
- AS timeout → **không lưu `active:false`** vào negative cache.
- Positive cache key `T1` không được phục vụ principal `T2` cùng `sub`.
- Cache record hết TTL → không return principal, phải hỏi AS hoặc fail-closed nếu AS outage.
- Cache value malformed/đã hết `exp` → không tạo principal.

## 11. Unit test OpaqueTokenAuthenticationProvider: mapping exception

Spring Security thường dùng `OpaqueTokenAuthenticationProvider` để chuyển kết quả introspection thành Authentication. Test dưới đây phân biệt token invalid với lỗi dịch vụ.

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

class InactiveOpaqueTokenProviderTest {

    @Test
    void badOpaqueTokenBecomesInvalidBearerToken() {
        OpaqueTokenIntrospector inactive = token -> {
            throw new BadOpaqueTokenException("AS says inactive");
        };
        var provider = new OpaqueTokenAuthenticationProvider(inactive);

        assertThrows(InvalidBearerTokenException.class,
            () -> provider.authenticate(
                new BearerTokenAuthenticationToken("T_REVOKED")));
    }

    @Test
    void asFailureMustNotMasqueradeAsInvalidUserToken() {
        OpaqueTokenIntrospector unavailable = token -> {
            throw new OAuth2IntrospectionException("AS unavailable");
        };
        var provider = new OpaqueTokenAuthenticationProvider(unavailable);

        assertThrows(AuthenticationServiceException.class,
            () -> provider.authenticate(
                new BearerTokenAuthenticationToken("T_ACTIVE_UNKNOWN")));
    }
}
```

**Vì sao unit test provider hữu ích?** `BadOpaqueTokenException` là **subclass của `OAuth2IntrospectionException`**, không trực tiếp là `AuthenticationException`. Provider sẽ mapping các lỗi sang pipeline Spring Authentication. Nếu tự viết provider mà catch parent trước subclass, invalid token có thể bị phân loại thành outage, hoặc ngược lại.

**Giới hạn:** unit test provider **chưa chứng minh HTTP 401/header `WWW-Authenticate`**. Muốn biết kết quả client thật, cần dùng MockMvc với Bearer HTTP header và filter chain.

## 12. Spring Boot configuration: một RS thực sự đang kiểm opaque token

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: ${RS_INTROSPECTION_CLIENT_SECRET}
app:
  security:
    expected-audience: orders-api
```

**Đây là cấu hình cho một Resource Server Servlet**. `client-id`/`client-secret` là credential RS dùng xác thực tại AS introspection endpoint, **khác** OAuth client (ví dụ `sales-portal`) cầm access token. Không đưa secret vào log/CI snapshot.

Một SecurityFilterChain ví dụ:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersApiSecurity {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            // Chỉ cho Bearer-only API không xác thực bằng browser cookie.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(s -> s
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(a -> a
                .requestMatchers("/health/liveness").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
```

**Những điều cấu hình chưa tự giải quyết:**

- Resource Server cần kiểm **`audience`** theo policy (và issuer/exp/binding khi cần).
- `hasAuthority("SCOPE_orders.read")` không kiểm **owner/tenant** của order.
- `csrf.disable()` chỉ phù hợp khi API thực sự không có browser cookie credential; không dùng cho BFF/session-cookie endpoints một cách máy móc.
- `anyRequest().denyAll()` ngăn route mới vô tình public; test phải biết endpoint test đang thuộc đúng matcher.

## 13. MockMvc chạy filter chain thật với fake introspector

Một cách test **HTTP 401 cho inactive token** mà không cần AS network là tạo `OpaqueTokenIntrospector` test bean. Ví dụ Spring Boot:

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
@Import(InactiveTokenHttpTest.FakeIntrospection.class)
class InactiveTokenHttpTest {

    @Autowired MockMvc mvc;

    @TestConfiguration
    static class FakeIntrospection {
        @Bean @Primary
        OpaqueTokenIntrospector syntheticIntrospector() {
            return token -> {
                if ("T_ACTIVE".equals(token)) {
                    return new DefaultOAuth2AuthenticatedPrincipal(
                        "user-42",
                        Map.of("sub", "user-42", "aud", "orders-api",
                               "scope", "orders.read"),
                        List.of(new SimpleGrantedAuthority("SCOPE_orders.read")));
                }
                throw new BadOpaqueTokenException("Invalid access token");
            };
        }
    }

    @Test
    void inactiveTokenGets401BearerInvalidToken() throws Exception {
        mvc.perform(get("/api/orders/42")
                .header(HttpHeaders.AUTHORIZATION, "Bearer T_INACTIVE"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE, containsString("Bearer")))
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE, containsString("invalid_token")));
    }

    @Test
    void missingTokenGetsChallengeWithoutInvalidTokenReason() throws Exception {
        mvc.perform(get("/api/orders/42"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE, containsString("Bearer")));
        // Bổ sung assertion rằng challenge KHÔNG có invalid_token
        // nếu API theo RFC 6750 SHOULD NOT công bố error khi thiếu token.
    }
}
```

**Điều kiện để test thực sự có ý nghĩa:**

1. Test context phải load **Spring Security filter chain**; `@AutoConfigureMockMvc`/Spring Security Test được tích hợp đúng.
2. Bean fake thật sự được filter chain sử dụng. Nếu application gọi `.introspector(explicitBean)` ở DSL, `@Primary` có thể **không thay thế**; cần wiring/integration assertion.
3. URL `/api/orders/42` phải thuộc protected matcher và test fixture/domain sẵn sàng.
4. Case active cần **không tự bypass audience check**, và API object fixture có thể deny dù authentication thành công. Tách kiểm scope/object ra suite khác.
5. Không dùng `with(opaqueToken())` trong test muốn chứng minh 401.
6. Test fake này **không chứng minh AS protocol parsing**; mục 15 dùng AS stub HTTP thật.

## 14. 401 không có ý nghĩa nếu controller vẫn được chạy

Một test nguy hiểm:

```java
// Quá yếu: chỉ nhìn status, không chứng minh business không chạy.
mvc.perform(get("/api/orders/42")
        .header("Authorization", "Bearer T_INACTIVE"))
    .andExpect(status().isUnauthorized());
```

Đối với endpoints đọc dữ liệu, hãy kiểm **controller/service repository không bị gọi**; đối với endpoints ghi (POST transfer, approve, delete), kiểm **không có side effect**. Có thể dùng một `@SpyBean`/test recorder, fake domain service với bộ đếm, hoặc đọc trạng thái test DB sau request:

```java
// Fragment minh họa với test-only service spy đã được inject:
@Test
void inactiveTokenMustNotChangeOrder() throws Exception {
    long before = orderRepository.countApprovedOrders();

    mvc.perform(post("/api/orders/42/approve")
            .header("Authorization", "Bearer T_INACTIVE"))
        .andExpect(status().isUnauthorized());

    long after = orderRepository.countApprovedOrders();
    assertEquals(before, after);
}
```

**Các biến/import/repository trên là test pseudocode**, cần thay bằng API repo/test fixture thực. Quan trọng là xác minh **security outcome**, không phải chỉ string `401`.

Một filter được cấu hình sai có thể gọi controller rồi sau đó exception mới trả 401 (hoặc reverse proxy rewrite response); **test state hậu request sẽ bắt lỗi** mà status assertion bỏ sót.

## 15. AS-stub integration: thật sự nhận `200 active:false`

Để kiểm **HTTP introspection thực**, dùng WireMock hoặc MockWebServer làm AS **trong test environment**, rồi khởi chạy Spring Boot Resource Server với AS URI trỏ stub. Ví dụ:

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class InactiveWithAsStubIntegrationTest {
    static final WireMockServer AS = new WireMockServer(options().dynamicPort());
    static { AS.start(); }

    @Autowired MockMvc mvc;

    @DynamicPropertySource
    static void asProperties(DynamicPropertyRegistry props) {
        props.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> AS.baseUrl() + "/oauth2/introspect");
        props.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "orders-rs-test");
        props.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "only-in-test");
    }

    @BeforeEach
    void resetAs() {
        AS.resetAll();
    }

    @AfterAll
    static void stopAs() {
        AS.stop();
    }

    @Test
    void inactiveResponseFromAsMustBecomeResourceServer401() throws Exception {
        AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
            .withRequestBody(containing("token=T_INACTIVE"))
            .willReturn(okJson("{\"active\":false}")));

        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_INACTIVE"))
            .andExpect(status().isUnauthorized());

        AS.verify(1, postRequestedFor(urlEqualTo("/oauth2/introspect"))
            .withRequestBody(containing("token=T_INACTIVE"))
            .withHeader("Authorization", matching("Basic .+")));
    }
}
```

**Giới hạn test minh họa:**

- Dùng dependency WireMock **tương thích với JUnit/Spring Boot** phiên bản dự án; ứng dụng phải bật opaque Resource Server và controller route.
- `contains("token=T_INACTIVE")` là matcher dễ hiểu, nhưng **chưa đủ chặt**: cần thêm test form parser/token exact match, `Content-Type` và encoding; tránh false match khi chuỗi nằm trong parameter khác.
- `matching("Basic .+")` chỉ xác minh scheme; test credential RS đúng identity/secret cần stub/verify test-only policy riêng, **không log secret**.
- Nếu app có **custom introspector bean** đang trỏ một URI khác, `@DynamicPropertySource` không bảo đảm bean đó nhận AS URL. Phải test actual request count và expected context.
- Nếu app có introspection cache, dùng key namespace riêng/clear synthetic entries để tránh **hit cũ** khiến AS không được gọi.

**Test này có giá trị hơn việc mock `OpaqueTokenAuthenticatedPrincipal`**, vì nó thực sự đi qua AS HTTP → parser → provider → Bearer filter → HTTP response.

## 16. Kiểm thử tham số hóa: nhiều lý do inactive nhưng cùng public outcome

Thay vì tạo năm test copy-paste, dùng `@ParameterizedTest` cho một tập token synthetic có các trạng thái khác nhau trong AS stub. Đây là cách kiểm **không để client đoán nguyên nhân nhạy cảm từ response**.

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;

import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.springframework.http.HttpHeaders;

// Fragment nằm trong class @SpringBootTest ở mục 15,
// tái sử dụng AS WireMockServer và MockMvc mvc đã khai báo.
static Stream<Arguments> inactiveCases() {
    return Stream.of(
        Arguments.of("T_UNKNOWN", "unknown"),
        Arguments.of("T_EXPIRED", "expired"),
        Arguments.of("T_REVOKED", "revoked"),
        Arguments.of("T_SUSPENDED", "suspended"),
        Arguments.of("T_OTHER_CALLER", "caller-not-authorized-to-see-token")
    );
}

@ParameterizedTest(name = "{1} should receive invalid_token")
@MethodSource("inactiveCases")
void allInactiveReasonsHaveSamePublicBearerError(
        String token, String fixtureReason) throws Exception {

    AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
        .withRequestBody(containing("token=" + token))
        .willReturn(okJson("{\"active\":false}")));

    mvc.perform(get("/api/orders/42")
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
            HttpHeaders.WWW_AUTHENTICATE, containsString("invalid_token")));

    AS.verify(1, postRequestedFor(urlEqualTo("/oauth2/introspect"))
        .withRequestBody(containing("token=" + token)));
}
```

**Giới hạn fragment:** phải đặt các method trong test class có `AS`/`mvc`; nếu cache hoặc WireMock journal không được reset giữa test methods thì cần setup lại. `fixtureReason` chỉ để đặt tên test, **không** đưa vào public error description. Đừng sử dụng matcher `containing(...)` cho production contract test khó tính: URL-encoded form parser hoặc equals matcher sẽ đáng tin hơn.

**Security assertion bổ sung:** hai request sử dụng T_UNKNOWN và T_REVOKED không được làm lộ thông tin phân biệt token có từng tồn tại hay không. Public 401 + `invalid_token` nên ổn định, trừ khi business contract có chính sách công bố khác được phê duyệt.

## 17. Test AS response schema: `active` bắt buộc là Boolean

Một AS stub có thể trả HTTP 200 nhưng payload không tuân thủ RFC 7662. Các case quan trọng:

```json
{"active": false}
```

```json
{"active": "false"}
```

```json
{"sub": "user-42", "scope": "orders.read"}
```

```json
{"active": null}
```

| AS body | Có phải response `active:false` chuẩn? | Kỳ vọng test |
| --- | --- | --- |
| `{"active":false}` | Có | Không cấp quyền; map token invalid |
| `{"active":true,...}` | Có nếu đúng metadata contract | Tiếp tục kiểm aud/scope/exp |
| `{"active":"false"}` | **Không** (sai kiểu Boolean) | Không tự parse bằng so sánh string |
| `{"active":null}` | Không | Không tạo principal |
| `{"scope":"orders.read"}` | Không, thiếu `active` | Không tạo principal |
| `{}` | Không | Fail closed, alert protocol error |
| Empty HTTP 200 body | Không | Không tạo principal |
| Malformed JSON, HTML 200 | Không | Không tạo principal |
| `{"active":1}` | Không | Không mặc định true |

**Không được dùng logic sai**:

```java
// SAI: mọi response 200 đều được coi token active.
if (asResponse.statusCode() == 200) {
    return new DefaultOAuth2AuthenticatedPrincipal(
        "unknown", Map.of(), List.of());
}
```

**Cũng không nên đánh tráo mọi protocol error thành `active:false`.** Một JSON malformed có thể do AS deploy lỗi; trạng thái phải là **verification failed**, không phải chắc chắn token bị revoke. HTTP policy có thể trả 5xx/503; trọng tâm bắt buộc là **không cấp quyền**, ghi nhận nguồn lỗi và không làm ô nhiễm negative cache.

## 18. Đảm bảo AS caller credentials đúng: không tạo 401 giả

Introspection request có **hai credential khác nhau trên hai hop**:

```text
Client -> Orders RS:
  Authorization: Bearer T_INACTIVE

Orders RS -> AS:
  Authorization: Basic BASE64(RS_CLIENT_ID:RS_CLIENT_SECRET)
  body: token=T_INACTIVE
```

Test phải có:

1. **Positive protocol case:** AS nhận đúng RS caller identity, trả HTTP 200 `active:false`, RS trả 401 `invalid_token`.
2. **Negative caller case:** AS trả **HTTP 401** cho introspection credential sai, RS **không tự kết luận** T_INACTIVE.
3. **Permission case:** RS caller được AS xác thực nhưng **không có quyền introspect token cụ thể**; RFC 7662 quy định response hợp lệ là **`active:false`**, không tiết lộ token.
4. **Transport case:** AS introspection URI sai/TLS handshake fail; RS không tạo `Authentication`.

**Phân biệt AS caller unauthorized và token unknown:** cả hai có thể dẫn đến từ chối request cuối, nhưng chúng cần **metrics/alert khác nhau**. Khi secret rotation gây AS HTTP 401, không kích hoạt logic “hàng triệu OAuth client token đã revoke”.

Một AS stub test có thể xác thực Basic **chỉ trong test**, nhưng tuyệt đối không xuất raw credential vào log:

```java
// Fragment WireMock test policy: dùng credential tổng hợp, không production.
String basic = java.util.Base64.getEncoder().encodeToString(
    "orders-rs-test:only-in-test".getBytes(
        java.nio.charset.StandardCharsets.UTF_8));

AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
    .withHeader("Authorization", equalTo("Basic " + basic))
    .willReturn(okJson("{\"active\":false}")));
```

**Test này mới kiểm đúng credential ở AS stub**; nên bổ sung default stub trả 401 khi credential khác và assert RS không coi đó là token invalid. Không xuất test secret/Basic header trong CI artifacts nếu công cụ capture request full có thể được tái dùng với production.

## 19. Phân biệt token inactive với wrong audience: test hai đường từ chối

Với opaque token, AS có thể trả `active:false` cho một RS không được phép nhìn token; hoặc trả `active:true` kèm `aud` rồi để RS xác minh audience. Vì vậy, một test “token Billing không dùng được ở Orders” chỉ với AS returning `active:false` **không chứng minh audience guard của Orders**.

### Case A: AS active false

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

Expected: RS 401 `invalid_token`.

### Case B: AS active true nhưng audience sai

```json
{
  "active": true,
  "aud": "billing-api",
  "scope": "orders.read",
  "sub": "user-42",
  "exp": 1999999999
}
```

Expected: **Orders RS từ chối** token đó dù `orders.read` trông phù hợp; thường dùng `BadOpaqueTokenException` cho wrong-audience admission policy để provider map 401.

### Unit test exact audience

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class AudienceAdmissionTest {
    @Test
    void activeTokenForBillingIsNotValidForOrders() {
        OpaqueTokenIntrospector delegate = token ->
            new DefaultOAuth2AuthenticatedPrincipal(
                "user-42",
                Map.of("sub", "user-42", "aud", "billing-api",
                       "scope", "orders.read"),
                List.of());

        // Guard là implementation thực trong ứng dụng:
        var ordersGuard = new AudienceCheckingIntrospector(
            delegate, "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> ordersGuard.introspect("T_ACTIVE_FOR_BILLING"));
    }
}
```

**Đây là ví dụ test dựa trên `AudienceCheckingIntrospector` do bài thực hành tự triển khai**, không phải class Spring Security sẵn có. Test cần thêm `aud` list đúng/sai, empty/null, unknown types, và expected audience đến từ trusted server config chứ không phải `X-Audience` do client gửi.

## 20. Clock, exp, nbf và tính tái lập khi token trở nên inactive

Các tình huống “token hết hạn” dễ flaky nếu test chờ theo đồng hồ thật. Tốt hơn là:

- Dùng **`Clock.fixed(...)`** cho AS token policy và ứng dụng tự kiểm expiry.
- Dùng token synthetic có `exp` được AS stub trả phù hợp với thời điểm test.
- Với AS/token store thật, dùng **test-only token lifetime** ngắn và **deadline bounded**; không dùng `Thread.sleep` ngẫu nhiên rồi đoán trạng thái.
- Nếu có cache, kiểm cả **AS expiry** và **local cache absolute deadline**.

Ví dụ unit test clock của một policy:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class TokenExpiryPolicyTest {
    private static boolean expired(Instant exp, Clock clock) {
        // Production policy có thể dùng safety skew hữu hạn.
        return exp == null || !Instant.now(clock).isBefore(exp);
    }

    @Test
    void tokenBecomesExpiredAtExactExpBoundary() {
        Instant exp = Instant.parse("2026-12-05T10:00:10Z");
        var before = Clock.fixed(exp.minusMillis(1), ZoneOffset.UTC);
        var at = Clock.fixed(exp, ZoneOffset.UTC);

        assertFalse(expired(exp, before));
        assertTrue(expired(exp, at));
        assertTrue(expired(null, at)); // Khi policy yêu cầu exp.
    }
}
```

**Chính sách của AS và RS phải được phân biệt:** RFC 7662 `exp` là field tùy chọn, và AS có thể đã áp expiry vào `active`. Nếu RS bắt buộc `exp` để cache/authorization, nó phải đưa điều kiện này vào **contract rõ ràng**; không suy thiếu `exp` đồng nghĩa token luôn hợp lệ.

**`nbf`/suspended:** không tự mặc định mọi AS dùng các field/trạng thái này. Test các state mà AS đã cam kết hỗ trợ.

## 21. Kiểm thử revoke: từ active thành inactive

Kiểm thử revoke tốt phải có **state transition** thật thay vì chỉ hai stub độc lập:

```mermaid
sequenceDiagram
    autonumber
    participant T as Test Coordinator
    participant RS as Resource Server
    participant AS as Test Authorization Server
    T->>RS: Request Bearer T_REVOKABLE
    RS->>AS: Introspect(T_REVOKABLE)
    AS-->>RS: active=true
    RS-->>T: Authorized response nếu đúng policy
    T->>AS: Revoke T_REVOKABLE bằng test admin/caller
    AS->>AS: Commit token/grant state
    AS-->>T: Revocation acknowledged
    T->>RS: Request Bearer T_REVOKABLE lần nữa
    RS->>AS: Introspect again (hoặc cache đến TTL)
    AS-->>RS: active=false
    RS-->>T: 401 invalid_token
```

**Điểm cần xác nhận:**

1. Token thật sự **được cấp/active** trước revoke, thay vì luôn inactive.
2. Test dùng một test-only revoke mechanism: **RFC 7009 revocation endpoint** hoặc API test harness/AS admin được cấp phép.
3. AS đã commit revoke; không dùng “request revoke đã gửi” làm bằng chứng mọi replica đã biết.
4. Sau revoke, **introspection trả `active:false`** trong phạm vi propagation SLO theo AS contract.
5. RS không cho controller chạy dù token string và `sub` không đổi.
6. Positive cache có thể trì hoãn 401 trong TTL được chấp nhận; test đo **cửa sổ stale** thay vì khẳng định ngay lập tức nếu không có strong invalidation.
7. Nếu revocation kéo theo **refresh-token family/grant**, test hệ quả theo chính sách AS. Không đoán RFC 7009 tự bảo đảm revoke mọi token trong mọi hệ thống.

**Không dùng token sản xuất hoặc AS production endpoint** trong test revoke tự động. Mục tiêu là kiểm contract một cách lặp lại, không gây logout người dùng thực.

## 22. Positive introspection cache: inactive có thể bị che bởi state cũ

Giả sử RS cache result `active:true` của T1 trong 10 giây:

```text
t=00s   AS trả active=true, RS cache T1 đến t=10s
t=03s   AS revoke T1 (commit)
t=05s   RS cache hit active=true còn TTL
t=11s   RS cache expired; AS introspect T1 -> active=false
        RS từ chối T1 với 401 invalid_token
```

### Những assertions cần có

| Thời điểm | Nguồn tin RS | Outcome cho phép theo cache policy |
| --- | --- | --- |
| Trước revoke, positive còn TTL | Verified AS cache | Có thể tiếp tục authorization |
| Vừa revoke, cache chưa bị invalidate | Positive cache cũ trong TTL | Có thể tạm stale trong **revocation SLO đã duyệt** |
| Cache đã bị invalidation event xóa | Missing cache/tombstone | Re-introspect hoặc reject theo policy |
| Cache đã hết TTL, AS trả inactive | AS verdict mới | 401 invalid_token |
| Cache hết TTL, AS timeout | Không còn verified evidence | Không cấp quyền; dependency error |

**RFC 7662** cho phép RS cache introspection result nhưng **MUST NOT cache vượt `exp` nếu field này có mặt**. Test cần kiểm cả hạn theo `exp` và hạn theo **revocation budget**. Không refresh TTL ở mỗi hit; không dùng stale-while-revalidate vô hạn khi AS unavailable.

**Hai test độc lập thiết yếu:**

1. **Positive cache không cho token đã revoke “sống mãi”** vì sliding TTL.
2. **AS `active:false` sau revoke không bị ghi đè bởi cached `active:true`** bị write muộn từ một request trước revoke, nếu hệ thống có cơ chế invalidation mạnh.

## 23. Negative cache: chỉ cache AS verdict, không cache lỗi kết nối

**Negative cache** có thể lưu `active:false` trong thời gian ngắn để giảm tải AS khi nhiều request lặp lại token sai. Nhưng cần phân biệt:

```text
AS response = HTTP 200 {"active":false}
=> confirmed inactive for this AS caller/context at verification time
=> có thể lưu negative result TTL ngắn theo policy

AS response = HTTP 503 / timeout / TLS fail / AS HTTP 401 caller auth
=> Không có token verdict
=> KHÔNG được negative-cache như active:false
```

| Negative test | Kỳ vọng |
| --- | --- |
| AS active:false, negative cache enabled | Có thể lưu deny entry TTL nhỏ |
| Cùng T_INACTIVE trong TTL | Có thể reject từ negative cache, không lộ lý do |
| Cache key chỉ theo `sub` | Test fail; unknown token không có subject đáng tin |
| Invalid tokens ngẫu nhiên hàng triệu | Có size/admission/rate limits chống cache pollution |
| Cache negative tồn tại quá TTL | Không dùng làm verdict mới nếu policy yêu cầu revalidation |
| AS timeout sau cache miss | Không ghi active:false giả |
| AS 401 vì RS caller secret sai | Không ghi negative entry |
| Negative cache value malformed | Không tạo principal; verify/reject theo failure policy |
| Token đang có trạng thái chưa active rồi trở thành active theo AS profile | Negative TTL đủ thận trọng để không deny sai quá lâu |

**Không dùng cùng mã lỗi metrics** cho `token_inactive` và `verification_unavailable`. Cả hai đều không cấp quyền, nhưng client retry/operations phản ứng khác nhau.

## 24. Multi-RS: active false có thể phụ thuộc introspection caller

**RFC 7662** cho phép AS **trả metadata khác nhau cho các protected resources**. Một token có thể hợp lệ tại Orders nhưng AS trả `active:false` cho Billing vì caller Billing không được phép introspect token đó.

```mermaid
flowchart TD
    T["Opaque token T_ORDER"] --> OA["Orders RS caller"]
    T --> BI["Billing RS caller"]
    OA --> AS["Authorization Server"]
    BI --> AS
    AS --> O["Orders introspection\nactive=true, aud=orders-api"]
    AS --> B["Billing introspection\nactive=false"]
    O --> ALLOW["Orders tiếp tục aud/scope checks"]
    B --> DENY["Billing 401 invalid_token"]
```

**Test yêu cầu:**

- AS stub nhận credential caller **Orders** và trả metadata tương ứng.
- AS stub nhận credential caller **Billing** và trả `active:false` cho cùng token theo test policy.
- Orders **không** chia sẻ cached principal cho Billing.
- Cache key cần tách trusted **issuer/AS, RS introspection caller, expected resource/policy projection, token fingerprint HMAC**.
- Billing **không** dùng credential Orders để “thử lại” khi nhận `active:false`.
- Token sai audience nhưng AS vẫn trả `active:true` phải bị guard Billing/Orders từ chối độc lập.
- Public API không tiết lộ “token được Orders chấp nhận nhưng Billing bị từ chối do caller policy”.

**Cảnh báo:** `active:false` tại một AS/caller **không phải bằng chứng token đã bị thu hồi trên mọi RS**. Test suite không được kết luận global revocation chỉ từ một negative introspection response.

## 25. Sender-constrained opaque token: inactive và proof failure là hai bài test

Opaque access token có thể là bearer thuần, hoặc được gắn với khóa/chứng chỉ:

- **DPoP (RFC 9449):** introspection metadata có `cnf.jkt`; Resource Server kiểm **proof JWT trên mỗi request** (signature, key thumbprint, `htm`, `htu`, `iat`, `jti`, `ath` và nonce khi áp dụng).
- **mTLS certificate-bound (RFC 8705):** introspection metadata có `cnf["x5t#S256"]`; RS đối chiếu với client certificate đã được TLS stack/trusted gateway xác minh.

| Token verdict | Proof/cert | Outcome test |
| --- | --- | --- |
| `active:false` | Proof DPoP hợp lệ | **Reject**, proof không làm token active |
| `active:false` | mTLS cert khớp binding cũ | **Reject**, revoke/token state vẫn có hiệu lực |
| `active:true` | DPoP proof thiếu | **Reject request**, không downgrade thành Bearer |
| `active:true` | DPoP `ath` sai | Reject |
| `active:true` | DPoP `jti` replay | Reject |
| `active:true` | DPoP proof đúng key nhưng `htu` sai RS | Reject |
| `active:true` | mTLS cert không khớp `cnf` | Reject |
| `active:true` | Header `X-Client-Cert` tự khai | Reject nếu không có trusted verification |
| AS timeout | DPoP proof hợp lệ | **Không suy token active** |

**Không đồng nhất DPoP proof failure với `active:false`**. RFC 9449 có các error/challenge riêng theo DPoP profile, chẳng hạn `invalid_dpop_proof`/`use_dpop_nonce`. Test thực sự phải chạy request-level proof validator; `with(opaqueToken())` hoặc cache `cnf` không chứng minh proof đã được kiểm.

## 26. AS unavailable, circuit breaker OPEN và bất biến fail-closed

Khi AS không khả dụng, RS vẫn phải từ chối token mà nó chưa xác minh được, nhưng **không nên tạo verdict inactive giả**:

```mermaid
flowchart LR
    R["Bearer T_UNVERIFIED"] --> C{"Verified positive cache còn hạn?"}
    C -- "Có, đúng policy" --> P["Tiếp tục aud/scope/object checks"]
    C -- "Không" --> CB["AS introspection / breaker"]
    CB -- "HTTP 200 active=false" --> E401["401 invalid_token"]
    CB -- "AS timeout/TLS/5xx" --> E503["Verification unavailable\nno Authentication"]
    CB -- "Circuit OPEN" --> E503
    CB -- "HTTP 200 active=true" --> P
```

### Cần fault inject những gì?

1. AS **connect timeout**.
2. AS **read timeout** sau khi đã nhận request.
3. HTTP 429/500/502/503/504 từ AS.
4. TLS CA/hostname verification fail.
5. AS HTTP 401 do **RS Basic secret** sai.
6. Circuit breaker OPEN không cho remote call.
7. Redis cache down, AS healthy → có thể direct verification nếu cache chỉ optimization.
8. Redis cache down **và** AS down → không tạo principal.
9. Positive cache còn hạn theo policy → có thể tiếp tục nhưng không làm sliding TTL.
10. Positive cache hết TTL → không dùng stale data khi AS outage.

**Trường hợp AS timeout thường được biểu diễn là `OAuth2IntrospectionException` và provider có thể mapping thành `AuthenticationServiceException`.** Nếu muốn HTTP **503**, phải cấu hình handler/entry point phù hợp và kiểm integration test; **không khẳng định 503 là mặc định của mọi phiên bản Spring Security**.

**Circuit breaker** không phải công cụ xác minh token. OPEN có nghĩa phụ thuộc chưa được hỏi, không phải token invalid và cũng không phải token active. Không dùng fallback principal `ROLE_USER`/`SCOPE_orders.read`.

## 27. Tối thiểu hóa thông tin lỗi: 401 không tiết lộ token state

Một 401 có thể vô tình tiết lộ:

- Token có tồn tại hay không.
- Token thuộc subject/user/client nào.
- Token vừa bị revoke lúc nào và ai revoke.
- AS introspection endpoint/RS client secret.
- Audience/scope nội bộ và dữ liệu tenant.

**Public response khuyến nghị cho token inactive:**

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
Content-Type: application/json

{"error":"invalid_token","request_id":"req-test-014"}
```

**Body JSON là API contract tùy chọn**, còn `WWW-Authenticate` là HTTP challenge theo RFC 9110/RFC 6750. Không echo `exception.getMessage()` ra header/body. `realm` phải là trusted static configuration; không build trực tiếp từ `Host`/`X-Tenant` của client.

**Trong logs/audit**, có thể ghi loại sự kiện nội bộ từ fixture/AS **nếu được phép và có kiểm soát truy cập**, nhưng:

- Không log raw access/refresh token, Authorization Basic của RS, AS request body hoặc credential.
- Không log toàn bộ `OAuth2AuthenticatedPrincipal.attributes` vì có PII.
- Không đưa token/user fingerprint vào metric labels.
- Không bật raw HTTP tracing của proxy/WAF/AS client ở production để “debug token inactive”.
- Nếu dùng correlation ID, tạo ID phía server hoặc validate đầu vào, không cho client chèn token vào nó.

## 28. Kiểm thử đồng thời: revoke race, positive cache và active:false

Tình huống nâng cao:

```mermaid
sequenceDiagram
    autonumber
    participant A as RS pod A
    participant AS as Authorization Server
    participant E as Revocation event consumer
    participant R as Shared cache
    participant B as RS pod B
    A->>AS: Introspect T1 (trước revoke)
    AS-->>A: active=true
    AS->>AS: Commit revoke T1
    AS-->>E: Revoke event
    E->>R: Invalidate positive T1
    A->>R: Late SET positive T1 (race!)
    B->>R: Read cached active=true
    Note over B: Có thể chấp nhận stale nếu thiếu fencing
```

**Test muốn chặn stale fill sau khi event được áp dụng** cần cơ chế **generation/tombstone/fencing**:

1. RS A đọc generation trước khi introspect.
2. AS revoke và event consumer tăng generation/đánh tombstone atomically.
3. A cố ghi result `active:true` chỉ khi generation chưa thay đổi và không có tombstone.
4. Nếu điều kiện CAS fail, **không ghi positive**; revalidate hoặc fail-closed theo policy.
5. RS B sau event phải không nhận cached positive cũ do late write.

**Giới hạn:** event chưa đến vùng hoặc AS replica chưa cập nhật vẫn có thể tạo stale window; **fencing không tự bảo đảm revocation toàn cầu tức thời**. Test phải đo SLO thực và absolute TTL kể cả multi-region/Redis failover.

**Không để lock đơn thuần thay CAS:** distributed single-flight lock giảm stampede nhưng không bảo đảm value ghi sau revoke còn đúng. Test concurrency cần cố tình điều phối thứ tự AS response, revoke event, Redis write và RS read để lộ race.

## 29. Kiểm thử request bất thường và chống credential confusion

**Trước khi introspection**, RS phải xử lý Bearer header đúng:

| Request | Test kỳ vọng | Vì sao cần riêng khỏi inactive test? |
| --- | --- | --- |
| Không Authorization | 401 Bearer challenge, thường không `invalid_token` | Không có token để AS kiểm |
| `Authorization: Bearer T_INACTIVE` | Gọi AS, 200 active:false, RS 401 | Inactive test chuẩn |
| `Authorization: Basic ...` | Không coi là Bearer token | Unsupported scheme |
| Hai `Authorization` fields | Reject ambiguity theo resolver/gateway policy | Tránh first/last wins |
| Bearer token header + query `access_token` | Reject multiple presentation methods | RFC 6750 invalid_request |
| Bearer token nằm URL query | Ưu tiên reject theo security policy | Logging/history/referrer leakage |
| `Authorization: Bearer` không có token | Reject malformed header | Không giả token active:false |
| Bearer token quá dài/bất thường | Có size limits và validation | DoS, HTTP parsing |
| Header CR/LF injection | Reject tại HTTP server/proxy | Không lộ credential |
| Proxy bỏ Authorization | Backend trả missing credential 401 | Không chứng minh inactive nếu AS không được gọi |

**RFC 6750 `invalid_request`** thường tương ứng **400** khi request malformed hoặc dùng nhiều nguồn token; một missing Bearer credential trên protected route thường là **401**. Test status phải theo framework/gateway config, nhưng invariant là **không cấp quyền bằng một credential mơ hồ**.

**RFC 9700 khuyến nghị không truyền access token qua URI query**; negative tests phải kiểm proxy, gateway, CDN và application logs không lộ query token. Một 401 đúng HTTP nhưng token đã bị ghi vào query log vẫn là sự cố bảo mật.

## 30. Ma trận kiểm thử âm cho token inactive (60 trường hợp)

| ID | Input/điều kiện | Kỳ vọng test |
| --- | --- | --- |
| **TI-01** | AS 200 `{"active":false}` | RS 401 invalid_token |
| **TI-02** | AS 200 `{"active":true}`, metadata hợp lệ | Không 401 vì token inactive; tiếp tục authz |
| **TI-03** | Unknown token fixture | AS active:false, RS 401 |
| **TI-04** | Revoked token fixture | AS active:false, RS 401 |
| **TI-05** | Expired token fixture | AS active:false, RS 401 |
| **TI-06** | Suspended token theo AS profile | AS active:false, RS 401 |
| **TI-07** | Token chưa tới `nbf` theo AS profile | Không active nếu AS policy quy định |
| **TI-08** | Caller không được introspect token cụ thể | AS active:false, không lộ token tồn tại |
| **TI-09** | AS inactive response có `sub` lạ | Không tạo principal từ extra fields |
| **TI-10** | AS HTTP 200 nhưng thiếu `active` | Reject protocol error, không principal |
| **TI-11** | `active` là string `"false"` | Reject invalid type |
| **TI-12** | `active` là null/object/array | Reject invalid type |
| **TI-13** | AS HTTP 200 empty body | Không principal |
| **TI-14** | AS HTTP 200 invalid JSON | Không principal, protocol alert |
| **TI-15** | AS HTTP 204 | Không coi token active |
| **TI-16** | AS HTTP 401 vì RS secret sai | Không đánh dấu user token invalid |
| **TI-17** | AS HTTP 403 vì RS caller policy | Không phân loại là `active:false` |
| **TI-18** | AS HTTP 429 | No principal, bounded backoff |
| **TI-19** | AS HTTP 500/502/503/504 | No principal, dependency error |
| **TI-20** | AS TLS hostname verification fail | Không disable TLS để pass |
| **TI-21** | AS connect timeout | Không fail-open, không negative-cache |
| **TI-22** | AS read timeout | Không fail-open, không negative-cache |
| **TI-23** | Breaker OPEN | Không gọi AS mới, không tạo principal |
| **TI-24** | `BadOpaqueTokenException` | Provider ném InvalidBearerTokenException |
| **TI-25** | `OAuth2IntrospectionException` không phải BadOpaque | Provider ném AuthenticationServiceException |
| **TI-26** | Wrapper bắt mọi exception rồi trả default principal | Test fail: bypass security |
| **TI-27** | Missing Bearer token | 401 Bearer challenge, không nhận là inactive |
| **TI-28** | Duplicate Authorization fields | Reject ambiguous credential |
| **TI-29** | Bearer token trong header và query | Reject multiple methods |
| **TI-30** | Malformed Bearer syntax | Không tạo Authentication |
| **TI-31** | RS 401 thiếu `WWW-Authenticate` | HTTP contract test fail |
| **TI-32** | Inactive 401 thiếu `invalid_token` khi API contract yêu cầu | Test fail |
| **TI-33** | 401 `error_description` chứa token | Privacy test fail |
| **TI-34** | 401 lộ expired/revoked/unknown chi tiết | Privacy policy test fail |
| **TI-35** | Spring Boot bean fake chưa thực sự được filter dùng | AS-stub/wiring test phát hiện |
| **TI-36** | `with(opaqueToken())` test xanh, AS parser hỏng | Integration test vẫn phát hiện |
| **TI-37** | T_INACTIVE gọi GET Orders | Không vào controller |
| **TI-38** | T_INACTIVE gọi POST approve/payment | Không có business side effect |
| **TI-39** | Token active, aud Billing tại Orders | Reject wrong audience |
| **TI-40** | Token active, aud đúng, scope thiếu | 403, không gắn inactive |
| **TI-41** | Token active/scope đủ, object khác tenant | 403/404 |
| **TI-42** | Token active với `exp` đã qua | Reject theo RS policy; consistency alert |
| **TI-43** | Token active thiếu `exp` khi RS profile bắt buộc | Fail-closed theo contract |
| **TI-44** | Positive cache T1 còn TTL ngay sau revoke | Chỉ theo revocation SLO đã duyệt |
| **TI-45** | Positive cache T1 hết TTL, AS active:false | RS 401; không sliding TTL |
| **TI-46** | Positive cache T1 hết TTL, AS down | Không reuse stale positive |
| **TI-47** | AS active:false, negative cache enabled | Deny TTL ngắn, bounded entries |
| **TI-48** | AS timeout bị negative-cache như active:false | Test fail |
| **TI-49** | Redis cache down, AS healthy | Direct AS verify nếu cache chỉ optimization |
| **TI-50** | Redis và AS đều down | No Authentication |
| **TI-51** | Cache key theo `sub` thay token/context | Test fail: cross-token authority leak |
| **TI-52** | Revoke event trước late positive write | CAS/tombstone chặn stale fill nếu triển khai |
| **TI-53** | Redis failover phục hồi record cũ | Absolute TTL/ledger giữ policy |
| **TI-54** | Region B nhận revoke muộn | Propagation lag đo vào SLO |
| **TI-55** | AS active:false cho caller Billing, true cho Orders | Per-caller isolation/cache split |
| **TI-56** | Token Bearer inactive dù DPoP proof valid | Không cấp quyền |
| **TI-57** | Cached active sender-bound token thiếu DPoP proof | Reject request |
| **TI-58** | mTLS-bound token inactive dù cert khớp | Reject |
| **TI-59** | Metrics label chứa raw token/`sub` | Privacy/cardinality test fail |
| **TI-60** | CDN/gateway cache/rewrite 401 nhầm client | No-store/challenge preserved |

**Ma trận này không có nghĩa tất cả 60 tests phải chạy bằng cùng một framework.** Chia thành unit, Spring HTTP component, AS contract, Redis concurrency, gateway E2E và chaos tests; ưu tiên bảo vệ invariant mỗi cấp thay vì tạo một test khổng lồ flaky.

## 31. Kịch bản xuyên suốt: cùng token, trạng thái AS thay đổi theo thời gian

Giả sử `sales-portal` có opaque token T1 cho `orders-api` với scope `orders.read`. AS và RS đã có cache contract với **positive TTL tối đa 8 giây**, revocation SLO cho toàn hệ thống **15 giây** (trong đó cache tiêu thụ một phần budget), và RS kiểm audience/subject/owner riêng.

| Mốc kiểm thử | AS state | Cache RS | Request | Expected |
| --- | --- | --- | --- | --- |
| **10:00:00** | T1 active=true | Miss | GET order của user | AS call, cho phép nếu scope/owner đạt |
| **10:00:03** | T1 vẫn active | Positive cache T1 còn TTL | GET order của user | Có thể cache hit; không tự refresh TTL |
| **10:00:04** | AS commit revoke T1 | Positive cũ có thể còn tới 10:00:08 | GET T1 | Có thể còn được cho phép **trong revoke SLO**, nếu policy chấp nhận |
| **10:00:05** | AS active=false | Nếu đã nhận event invalidate | GET T1 | Re-introspect và 401, hoặc reject bằng trusted revoke marker |
| **10:00:09** | AS active=false | Positive hết TTL | GET T1 | AS trả inactive → **401 invalid_token** |
| **10:00:10** | AS down | Positive hết TTL | GET T1 | **Không dùng stale positive**; dependency unavailable |
| **10:00:12** | AS hồi phục, inactive | Miss/negative cache hợp lệ | GET T1 | 401 invalid_token |
| **10:00:13** | AS active=true cho một token T2 khác | Cache T2 riêng | GET T2 | Chỉ cho phép nếu aud/scope/owner đạt |

**Cần kiểm riêng hai kết luận:**

1. **Sau revoke, T1 có thể tạm được RS chấp nhận do cache** nhưng chỉ trong cửa sổ bảo mật đã định; không có phát biểu “revoke luôn dẫn đến 401 ngay lập tức” nếu caching async được cho phép.
2. **Khi T1 đã inactive và RS hỏi AS thành công**, phải từ chối. Khi **AS bị lỗi**, không được giả token inactive hoặc active; báo dependency error và không tạo principal.

**Đừng dùng `Thread.sleep` cố định dựa trên đồng hồ CI** để chứng minh các mốc này nếu có cách tốt hơn. Dùng controllable clock + fake cache cho unit, **Redis real TTL + deterministic AS stub** cho integration, và SLO probe **có deadline/ retry polling có giới hạn** cho E2E.

## 32. Property-based và mutation testing: tìm đường fail-open không nằm trong fixtures

Một vài fixtures chỉ bắt những lỗi đã biết. Với introspection response, có thể bổ sung **property-based testing** hoặc fuzzing có kiểm soát:

### Các thuộc tính nên giữ

- **Không có `active:true` đã xác minh → không có authenticated principal**.
- `active:false` với mọi bộ extra claims **không làm Authentication thành công**.
- `active` sai kiểu/missing → không cho phép, bất kể `scope="admin"` hoặc `sub="trusted"` có mặt.
- AS timeout/5xx/401 caller auth → không tự biến thành `active:true`.
- Cache record sai `issuerId`, RS caller, policy version, absolute expiry → không tạo principal.
- DPoP/mTLS proof sai → không cấp quyền dù introspection metadata active.
- Không có raw token/secret xuất hiện trong public errors/logs/metrics labels.

Ví dụ dữ liệu JSON cần fuzz ở AS stub:

```json
{"active":false,"scope":"orders.admin","aud":"orders-api"}
```

```json
{"active":null,"scope":"orders.read","aud":"orders-api"}
```

```json
{"active":[],"sub":{"unexpected":"object"}}
```

```json
{"active":true,"aud":["orders-api",123],"scope":"orders.read"}
```

**Mỗi payload cần được parse theo contract**; JSON tùy ý không phải bằng chứng token active. Nếu AS trả `active:false` kèm `scope` hoặc `sub`, RS vẫn **không được sử dụng các field đó để tạo Authentication**.

### Mutation testing cần bắt những lỗi nào?

| Mutation cố tình đưa vào code | Test nào phải fail? |
| --- | --- |
| Đảo `if (!active) reject` thành allow | AS active:false component test |
| Catch `BadOpaqueTokenException` rồi trả dummy principal | Provider/decorator unit + HTTP integration |
| Xóa `WWW-Authenticate` khỏi 401 | HTTP challenge assertions |
| Đổi AS HTTP 401 caller auth thành `BadOpaqueTokenException` | Fault-test phân biệt dependency |
| Dùng `equalsIgnoreCase`/substring cho audience | Wrong-audience negative |
| Dùng token cache key theo `sub` | Cross-token cache isolation |
| Reset TTL khi cache hit | Expiry/revoke transition |
| Cho phép khi Redis timeout | Cache/AS outage fail-closed |
| Skip DPoP proof khi cached token active | Sender-bound negative tests |
| Chuyển routes từ `denyAll` sang `permitAll` | Real filter-chain no-auth tests |

Mục tiêu không phải “fuzz để crash AS thật”. Chỉ dùng **AS stub và synthetic tokens**, tránh gửi traffic nguy hiểm vào hệ ngoài quyền kiểm soát.

## 33. Observability: inactive token tăng có đồng nghĩa bị tấn công?

**Không nhất thiết.** Tỷ lệ `active:false` tăng có thể do:

- Client giữ token cũ sau logout/revoke.
- Refresh/token rotation khiến nhiều access token cũ bị gửi lại.
- Clock skew hoặc timeout/expiry policy vừa thay đổi.
- Gateway route token tới sai resource/AS caller.
- Một client lỗi retry cùng token invalid nhiều lần.
- Attacker thực hiện credential stuffing/replay/probing.

**Không gộp tất cả thành “AS unhealthy”**: RFC 7662 `active:false` là AS trả kết luận hợp lệ. Lỗi hạ tầng phải đo riêng.

| Metric / event | Phục vụ | Label không được đưa vào |
| --- | --- | --- |
| `introspection_result_total{outcome=active/inactive}` | Tỷ lệ token được AS công nhận | Raw access token |
| `invalid_bearer_total{resource}` | 401 invalid token theo RS | User ID/token fingerprint |
| `introspection_dependency_error_total{reason}` | Timeout/TLS/AS 401/5xx | AS response body |
| `introspection_latency_seconds` | Hiệu năng AS | Full URL/token |
| `cache_hit_total{kind=positive/negative}` | Cache behavior | Token key/subject |
| `token_revocation_lag_seconds` | Revoke commit đến RS deny | Token ID public |
| `cross_resource_rejection_total` | Audience isolation | User-supplied issuer URL |
| `unauthenticated_business_call_total` | Phát hiện bypass | PII |
| `bearer_challenge_missing_total` | RFC 9110 compliance | Token |

Metrics labels phải đến từ **allowlist giá trị cardinality thấp**; không dùng `sub`, token hash, `client_secret` hay full query. Security audit có thể ghi thêm correlation ID và outcome category với retention/access control phù hợp.

### Cần đọc log gì khi test thất bại?

```json
{
  "event": "oauth.introspection.denied",
  "resource_server": "orders-api",
  "as_cluster": "auth-test",
  "http_status": 401,
  "reason_class": "token_inactive",
  "correlation_id": "req-test-781"
}
```

**Không log `Authorization`, request form body `token=...`, toàn bộ principal hoặc Basic credentials của RS**. Nếu test biết T_REVOKED là fixture, chỉ nội bộ test harness được gắn tên case đó; public API không được trả lý do cụ thể.

## 34. Đưa test vào CI: thứ tự, tốc độ và độ tin cậy

Một pipeline có thể tổ chức:

```text
PR / fast security gates:
  1. Unit introspector/provider exception mapping
  2. MockMvc with Authorization: Bearer T_INACTIVE
  3. Header challenge and no-business-side-effect assertions
  4. Audience/scope/issuer negative policy tests

Integration on PR / pre-merge:
  5. AS WireMock HTTP 200 active=false
  6. AS HTTP 401 caller auth, 429/5xx, malformed body
  7. Cache positive/negative isolation and TTL
  8. Gateway preserves Authorization and WWW-Authenticate

Nightly / release security:
  9. AS test issuer issue -> introspect -> revoke -> inactive
 10. Multi-RS and region revocation SLO
 11. Cache stale-write/CAS race and Redis failover
 12. DPoP/mTLS proof negative suite
 13. Load/chaos with AS circuit breaker and pool limits
 14. Privacy/logging scan and observability assertions
```

**Chất lượng test cần được duy trì:**

- Mỗi test có **synthetic token riêng** hoặc namespace riêng để tránh cache hit ngoài ý muốn.
- AS stub **reset journal và stubs** giữa tests; kiểm cả request count để biết AS thực sự được gọi.
- Không dùng production secrets/AS, không gửi test token vào URL query khi không phải test security rejection.
- Không phụ thuộc thứ tự chạy; tránh shared Spring contexts có state/stub mutable mà không reset.
- Đối với concurrency, dùng barriers/clock/test clock hoặc latch thay vì ngủ đoán.
- Đối với multi-region, ghi propagation budget/SLO rõ ràng thay vì đòi 401 instant vô điều kiện.
- Chỉ nâng dependency khi BOM cho phép; không copy API của phiên bản Spring Security khác mà chưa kiểm build trong bước QA riêng.
- Khi test fail, giữ **đủ evidence an toàn**: HTTP status/challenge, AS stub request count, reason category, không dump raw token.

**Một test xanh nhưng AS chưa hề được gọi là tín hiệu đáng nghi**, trừ khi case chủ đích là cache hit hoặc credential bị reject trước introspection. Mỗi test cần nêu rõ nó kỳ vọng AS call hay không.

## 35. Runbook: khi token inactive vẫn truy cập API được

### Bước 1 — Xác minh vấn đề có thật

Dùng **synthetic token bị AS trả `active:false`** trong môi trường test được phép, xác nhận request đến đúng protected path và không dùng `with(opaqueToken())`. Chụp bằng chứng an toàn: 401/200, AS stub response category, controller/DB state, không ghi raw token.

### Bước 2 — Tìm security boundary bị bỏ qua

Kiểm `SecurityFilterChain` nào match route, có `permitAll()`/anonymous authentication hay không; `OpaqueTokenIntrospector` bean nào thực sự được inject; có catch exception rồi tạo principal không; gateway có chuyển `X-Authenticated-User` tự khai thành identity tin cậy không.

### Bước 3 — Kiểm AS/caller/response

Phân biệt AS **HTTP 200 active:false** với **AS HTTP 401** do RS credential sai hoặc network error. AS client secret rotation có thể gây lỗi 5xx, nhưng không tạo principal hợp lệ nếu chain đúng.

### Bước 4 — Kiểm cache

Xác định cache positive TTL, `exp`, issuer/caller/resource context, event invalidation và stale write races. Nếu có active cached result quá hạn, ngăn sử dụng record đó, **không** gia hạn TTL để “giữ uptime”.

### Bước 5 — Chặn đường truy cập và đánh giá ảnh hưởng

Sửa endpoint matcher, khôi phục deny khi inactive, vô hiệu cache bị ô nhiễm có kiểm soát và xử lý revoke/credential rotation theo policy. Không đổi 401 thành 200, không cấp `SCOPE_*` mặc định. Nếu phát hiện token sai audience được chấp nhận, đánh giá các Resource Server/tenants bị ảnh hưởng.

### Bước 6 — Viết regression

Thêm test tái hiện đúng nguyên nhân: AS active:false + real Bearer HTTP request + assertion **no side effect**. Nếu lỗi do race/cache, thêm deterministic concurrency test và multi-pod validation. Đảm bảo lỗi AS outage vẫn được test riêng để tránh “sửa” bằng cách coi mọi exception là inactive.

## 36. Checklist triển khai kiểm thử token inactive trước production

- [ ] Đã phân biệt RFC 7662 **AS HTTP 200 `active:false`** với AS HTTP 401 cho RS caller.
- [ ] Có fixtures **unknown, expired, revoked, visibility-denied**; suspended/nbf chỉ nếu AS hỗ trợ.
- [ ] Test đơn vị `OpaqueTokenIntrospector`/decorator không nuốt `BadOpaqueTokenException`.
- [ ] Test `OpaqueTokenAuthenticationProvider` map `BadOpaqueTokenException` thành `InvalidBearerTokenException`.
- [ ] Test dependency error `OAuth2IntrospectionException` không bị đổi thành invalid user token.
- [ ] Có HTTP test với **`Authorization: Bearer T_INACTIVE`** qua **real filter chain**.
- [ ] HTTP RS trả 401 + `WWW-Authenticate: Bearer` và `invalid_token` khi đã gửi credential inactive.
- [ ] Request thiếu token nhận Bearer challenge mà không bị hiểu là token inactive.
- [ ] Test xác minh **controller/business side effect không xảy ra** khi token inactive.
- [ ] AS stub thực sự nhận `POST` form-encoded và credential RS test đúng identity.
- [ ] Test AS trả `active:false` (không phải chỉ test 401 vì header bị mất).
- [ ] Test missing/malformed `active`/JSON không bao giờ tạo principal.
- [ ] Có test token active nhưng sai audience, và active đúng audience nhưng thiếu scope; hai trường hợp không bị trộn.
- [ ] Đã test `401 invalid_token` khác `403 insufficient_scope` và dependency 5xx/503.
- [ ] Custom `AuthenticationEntryPoint`/`AccessDeniedHandler` được wiring vào đúng chain, kiểm header challenge.
- [ ] AS timeout/TLS/5xx/RS client-secret lỗi **không** làm hệ thống fail-open.
- [ ] Positive cache có deadline, không vượt `exp`, không sliding TTL; đo revocation SLO.
- [ ] Negative cache nếu bật chỉ giữ AS inactive verdict, không giữ timeout/HTTP 401 caller auth.
- [ ] Cache keys tách token, issuer, RS caller, expected resource/policy; không cache theo `sub`.
- [ ] Revoke transition và stale-fill-after-invalidation có tests nếu dùng distributed cache.
- [ ] DPoP/mTLS sender-bound token: `active:false` luôn từ chối dù proof/cert hợp lệ.
- [ ] Đã kiểm request malformed/duplicate Authorization/query Bearer rejection.
- [ ] Gateway/CDN không bỏ `WWW-Authenticate` hoặc cache 401 sai client.
- [ ] Tests không sử dụng production token/secret và không ghi raw token/PII vào logs/metrics.
- [ ] Unit, MockMvc, AS-stub integration, revoke E2E và fault/chaos suites có phân cấp CI hợp lý.
- [ ] Có runbook khi inactive token vẫn được chấp nhận hoặc AS failure bị nhầm thành 401.

## 37. Câu hỏi tự kiểm tra

1. RFC 7662 định nghĩa `active:false` như thế nào? Vì sao HTTP 200 introspection không chứng minh token active?
2. Có thể suy chắc token `active:false` đã bị revoke không? Vì sao?
3. AS HTTP 401 khi RS secret sai khác RS HTTP 401 khi token bị từ chối thế nào?
4. Khi token inactive, Spring Security `OpaqueTokenIntrospector` thường ném exception nào?
5. `OpaqueTokenAuthenticationProvider` chuyển exception inactive thành loại authentication exception gì?
6. Vì sao test chỉ gọi `provider.authenticate()` chưa chứng minh HTTP 401 + Bearer challenge?
7. `with(opaqueToken())` của MockMvc bỏ qua phần kiểm thử nào trong pipeline?
8. Nếu AS stub luôn trả active:false cho mọi token, có chứng minh audience guard hoạt động không?
9. Để chứng minh wrong audience guard, AS stub cần trả loại response gì?
10. Một test token inactive tốt cần assert gì ngoài HTTP status?
11. Vì sao `{"active":"false"}` phải được xử lý khác `{"active":false}`?
12. Test TTL với `Clock.fixed` giúp tránh lỗi flaky ở `exp` boundary như thế nào?
13. Token bị revoke tại AS nhưng vẫn được RS chấp nhận trong 5 giây có nhất thiết là bug không?
14. Khi AS timeout, vì sao không nên ghi negative cache `active:false`?
15. Khi circuit breaker OPEN và positive cache hết TTL, RS có được trả principal không?
16. Negative cache kích thước vô hạn có thể bị attacker khai thác ra sao?
17. Khi một token có `active:false` tại Billing, có suy token đó bị revoke tại Orders không?
18. DPoP proof hợp lệ có làm một opaque token `active:false` trở thành hợp lệ không?
19. Test nào chứng minh một POST dùng T_INACTIVE **không sửa database**?
20. Những anti-pattern nào có thể khiến Spring Security test xanh dù production không hề chạy introspection?
21. Hai loại lỗi public 401 và 503 nên kích hoạt hành vi client khác nhau như thế nào?
22. Vì sao không dùng raw token hoặc HMAC token fingerprint làm metrics labels?
23. Một deterministic test cần điều phối những bước gì để bắt stale cache write sau revoke?
24. Nếu sửa provider để catch mọi exception rồi ném `BadOpaqueTokenException`, điều gì sai về ngữ nghĩa?
25. Bốn lớp test nào cần có để xác minh từ AS response đến business API không cấp quyền?

**Ghi nhớ:** **Kiểm thử token inactive là kiểm tra một quyết định bảo mật xuyên suốt từ AS đến RS và business handler**, không chỉ kiểm một chuỗi JSON. **AS HTTP 200 với `active:false`** phải dẫn đến từ chối opaque credential, thường **RS 401 `invalid_token`**; **AS HTTP 401 vì credential introspection của chính RS sai** là lỗi phụ thuộc, **không có verdict token**. Unit test exception, Spring MockMvc với Bearer header thật, AS-stub integration, revoke/cache/time-based tests và assertion không có side effect phải bổ trợ nhau. Khi AS/Redis lỗi, **không fail-open và không đánh tráo lỗi hạ tầng thành token inactive**.

**Tài liệu chuẩn, Spring Security và công cụ kiểm thử:**

- RFC 7662 — *OAuth 2.0 Token Introspection*, mục 2.2 (response), 2.3 (error), 4 (caching): https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*, mục 2–3.1: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 9110 — *HTTP Semantics*, mục HTTP 401 và header `WWW-Authenticate`: https://www.rfc-editor.org/rfc/rfc9110.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 8707 — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
- Spring Security — *OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *Bearer Token Authentication*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html
- Spring Security — *Testing OAuth 2.0 with MockMvc*: https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html
- Spring Security API — *OpaqueTokenIntrospector*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html
- Spring Security API — *BadOpaqueTokenException*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/BadOpaqueTokenException.html
- Spring Security API — *BearerTokenAuthenticationEntryPoint*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/BearerTokenAuthenticationEntryPoint.html
- Spring Security source — *OpaqueTokenAuthenticationProvider.java*: https://github.com/spring-projects/spring-security/blob/main/oauth2/oauth2-resource-server/src/main/java/org/springframework/security/oauth2/server/resource/authentication/OpaqueTokenAuthenticationProvider.java
- WireMock — *Java Stubbing*: https://wiremock.org/docs/stubbing/
- WireMock — *Request Matching*: https://wiremock.org/docs/request-matching/
- JUnit 5 — *Parameterized Tests*: https://docs.junit.org/current/user-guide/#writing-tests-parameterized-tests
