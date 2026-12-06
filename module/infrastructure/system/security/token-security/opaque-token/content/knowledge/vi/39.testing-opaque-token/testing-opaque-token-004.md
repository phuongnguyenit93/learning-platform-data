# Kiểm thử scope cho OAuth 2.0 opaque access token

> **Chương:** Testing opaque token  
> **Bài học:** Kiểm thử scope  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu:** Thiết kế và triển khai bộ kiểm thử chứng minh Resource Server chỉ cho phép thao tác khi **opaque access token đã được xác minh**, có **đúng scope được cấp**, đúng **audience**, chưa hết hạn hoặc bị thu hồi, đồng thời đáp ứng điều kiện **tenant, subject, ownership và business authorization**. Phân biệt kiểm thử logic scope, kiểm thử Spring Security với principal giả, kiểm thử **BearerTokenAuthenticationFilter → OpaqueTokenIntrospector → Authorization Server**, và kiểm thử contract AS/RS. Biết khẳng định **401 invalid_token** khác **403 insufficient_scope**, kiểm thử AND/OR và exact-match, scope metadata thiếu/sai kiểu, cache stale, AS outage và tránh test false positive.

## 1. Tại sao phải kiểm thử scope riêng cho opaque token?

Trong OAuth 2.0, **scope** biểu thị phạm vi quyền mà Authorization Server (AS) đã cấp cho access token. Một Resource Server (RS) không chỉ cần biết token có hợp lệ mà còn phải kiểm tra token **được phép làm gì**.

Ví dụ, Client gửi yêu cầu:

~~~http
POST /orders/123/cancel HTTP/1.1
Host: orders-api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

AS có thể trả kết quả introspection theo RFC 7662:

~~~json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Token active nhưng chỉ có quyền **orders:read**. Nếu endpoint yêu cầu **orders:cancel**, hệ thống phải từ chối; Bearer Resource API thường trả **403 Forbidden** với **insufficient_scope** theo RFC 6750.

~~~text
Token: active=true, aud=orders-api, scope=orders:read
Request: POST /orders/123/cancel
Required scope: orders:cancel

Result:
  Token validation succeeds.
  Authorization fails.
  HTTP 403 Forbidden is appropriate for insufficient_scope.
~~~

Điểm quan trọng: 403 không bắt buộc chứng minh trước đó đã xác thực một token. HTTP 403 còn có thể đến từ WAF, IP allowlist hoặc CSRF. Phải biết **lớp nào** đã từ chối request.

### 1.1. Mục tiêu an toàn

- Không coi active=true là quyền trên mọi endpoint.
- Không dùng 403 để che token invalid hoặc AS outage.
- Không gọi thiếu scope khi nguyên nhân thực là sai tenant/object owner.
- Không tiết lộ raw token, scopes nhạy cảm, tenant/object metadata qua lỗi.
- Giúp Client phân biệt cần login, xin quyền, sửa request hay xử lý sự cố tạm thời.

## 2. Scope nằm ở đâu trong luồng opaque introspection?

Opaque access token có thể là một chuỗi khó đoán mà RS không giải mã trực tiếp thành claims. RS thường gọi AS qua HTTPS introspection:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RS_INTROSPECTION_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

Phản hồi được AS xác minh:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders:read orders:write",
  "client_id": "orders-web",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Với response này, RS có thể tạo authenticated principal mang các authorities tương ứng.

### 2.1. Scope là dữ liệu đã được cấp, không phải dữ liệu Client tự gửi

**Không lấy scope từ** một request tự khai:

~~~http
X-Scope: orders:admin
X-Role: ADMIN
~~~

hoặc body/query của protected request để tự cấp quyền. Scope dùng cho authorization phải đến từ **trusted AS metadata** hoặc một policy mapping có nguồn được xác minh.

### 2.2. Phân biệt scope được yêu cầu và scope đã được cấp

Ở token/authorization endpoint, Client có thể **xin** scopes. AS quyết định cấp các scopes nào theo Client registration, grant, user consent và security policy.

Ở Resource Server, ta kiểm **granted scopes trong access token đang được trình**, không kiểm danh sách scopes mà Client nói nó từng yêu cầu.

### 2.3. RFC 7662 không yêu cầu mọi response phải có scope

RFC 7662 định nghĩa **active** là trường cốt lõi trong introspection response; các metadata khác như scope, client_id, aud, exp là tùy tình huống/profile.

Nếu API cần scope để bảo vệ một endpoint, **thiếu scope không được mặc định thành tất cả scopes**. Tuỳ AS–RS contract, RS có thể coi response thiếu required metadata là không tương thích profile hoặc để authorization check từ chối vì không có authority cần thiết. Test phải phản ánh lựa chọn đó.

### 2.4. AS caller auth khác end-user token

RS dùng credential riêng khi introspect. HTTP 401/403 từ AS vì **RS caller không được xác thực/ủy quyền** là integration failure, không phải bằng chứng token của user thiếu scope.

### 2.5. token_type_hint chỉ là gợi ý

Tham số **token_type_hint=access_token** không tự chứng minh một chuỗi là access token. RS/AS contract phải chống việc dùng refresh token/ID token làm credential cho Resource API.

## 3. Định nghĩa test oracle: khi nào cho phép và khi nào từ chối?

**Test oracle** là quy tắc xác định kết quả đúng của test, tránh test viết theo implementation sai.

Ví dụ orders-api:

| HTTP operation | Required scope | Additional authorization |
|---|---|---|
| GET /orders/{id} | orders:read | Tenant + order ownership |
| GET /orders | orders:read | Tenant filter |
| POST /orders | orders:write | Business policy |
| PATCH /orders/{id} | orders:write | Tenant + editor rights |
| POST /orders/{id}/cancel | orders:cancel | Ownership + cancellable state |
| GET /orders/export | orders:export | Data classification/approval |
| DELETE /orders/{id} | orders:delete | Admin approval + tenant |

### 3.1. Chỉ đặt scope cần thiết, không tự suy hierarchy

Nếu token có **orders:write**, không mặc định nó có **orders:cancel** trừ khi contract AS–RS đã định nghĩa rõ. Một access token có **orders:read** cũng không tự có **orders:export**.

### 3.2. Positive test

Token có active=true, aud=orders-api, exp hợp lệ, đúng scope và domain permission; HTTP operation được thực hiện.

### 3.3. Negative test

Token vẫn hợp lệ nhưng thiếu scope, gọi endpoint yêu cầu scope đó; RS phải từ chối và **không thực hiện side effects**.

### 3.4. Authentication-negative test

Token inactive, revoked, expired, wrong audience hoặc class sai; không được cho qua chỉ vì metadata có chuỗi scope mong muốn.

### 3.5. Domain-negative test

Token có đúng scope nhưng object thuộc tenant khác hoặc user không có owner/delegation permission; phải từ chối dù scope check pass.

### 3.6. Vì sao cần ghi expected reason?

Nếu test chỉ mong HTTP 403, POST có thể bị chặn do **CSRF**, chứ không phải thiếu scope. Test phải kiểm cả điều kiện setup, execution path và denial reason khi cần.

## 4. Mô hình quyền và bộ tokens test tối thiểu

Một tập fixtures gồm:

~~~yaml
# Bộ test data khái niệm, không phải chuẩn khai báo AS.
tokens:
  read:
    active: true
    audience: orders-api
    scope: "orders:read"
    tenant: alpha
    exp: future

  write:
    active: true
    audience: orders-api
    scope: "orders:write"
    tenant: alpha
    exp: future

  read_and_cancel:
    active: true
    audience: orders-api
    scope: "orders:read orders:cancel"
    tenant: alpha
    exp: future

  no_scope:
    active: true
    audience: orders-api
    scope: ""
    tenant: alpha
    exp: future

  wrong_resource:
    active: true
    audience: payments-api
    scope: "orders:read orders:cancel"
    tenant: alpha
    exp: future

  inactive:
    active: false

  revoked:
    active: false

  expired:
    active: true
    audience: orders-api
    scope: "orders:cancel"
    exp: past

  other_tenant:
    active: true
    audience: orders-api
    scope: "orders:read"
    tenant: beta
    exp: future
~~~

### 4.1. Mọi test tokens chỉ là synthetic data

Không dùng access token/refresh token thật của production, hoặc live Client secrets để làm fixtures. Không print raw Authorization headers vào CI logs.

### 4.2. Date/times phải deterministic

Dùng **Clock.fixed** cho chính sách exp và fake ticker cho cache TTL nếu cache hỗ trợ inject clock/ticker. Test token exp không nên phụ thuộc vào một UNIX timestamp có thể trở thành quá khứ khi test chạy sau này.

### 4.3. Fixtures phải khác nhau đúng một điều kiện khi cần

Một token muốn test thiếu scope phải **đúng aud, exp, active và tenant**, nếu không test có thể pass vì sai audience trước khi scope check. Negative tests tốt là **kiểm soát từng biến độc lập**.

### 4.4. Tạo phân nhóm theo test layer

- Unit policy tests: principal/authorities giả lập.
- Spring web authorization: MockMvc opaqueToken helper.
- Spring real authentication path: raw Bearer header với test introspector.
- AS HTTP contract: mock AS/staging.
- Caching/resilience: fake time/chaos/concurrency.

Không coi một test ở lớp này thay thế lớp khác.

## 5. Kiểm thử exact match: tránh so sánh scope sai

Spring Security thường biểu diễn OAuth scopes thành **GrantedAuthority** có tiền tố **SCOPE_**.

~~~text
Introspection metadata:
  scope = "orders:read orders:cancel"

Authenticated principal:
  SCOPE_orders:read
  SCOPE_orders:cancel
~~~

### 5.1. Anti-pattern: startsWith/contains

~~~java
boolean allowed = authorities.stream().anyMatch(
    a -> a.getAuthority().startsWith("SCOPE_orders:")
);
~~~

Logic này có thể cho phép **orders:read** đi qua check cần **orders:cancel**, hoặc coi **orders:admin-test** là orders:admin.

### 5.2. Exact match

~~~java
boolean hasCancel = authorities.stream().anyMatch(
    a -> "SCOPE_orders:cancel".equals(a.getAuthority())
);
~~~

### 5.3. Các variations cần thử

| Granted authority của token | Required authority | Kết quả |
|---|---|---|
| SCOPE_orders:read | SCOPE_orders:read | Allow cho scope condition |
| SCOPE_orders:read | SCOPE_orders:cancel | Deny |
| SCOPE_orders:cancel-other | SCOPE_orders:cancel | Deny |
| SCOPE_orders:cancel | SCOPE_orders:cancel | Allow cho scope condition |
| SCOPE_orders:Cancel | SCOPE_orders:cancel | Deny nếu exact/case-sensitive policy |
| ROLE_ADMIN | SCOPE_orders:cancel | Deny nếu không có explicit mapping |
| SCOPE_orders:* | SCOPE_orders:cancel | Deny nếu wildcard không được định nghĩa |
| (empty) | SCOPE_orders:read | Deny |

### 5.4. Scope không phải role tự động

Đừng chuyển mọi scope có từ admin thành ROLE_ADMIN. Nếu có mapping domain permissions, nên dùng explicit allowlist và test unknown scopes không cấp thêm quyền.

### 5.5. Scope không phải token class

Một chuỗi orders:cancel không khiến token active/revoked/expired trở nên hợp lệ. Authentication checks vẫn phải chạy trước scope authorization.

## 6. AND, OR và nhiều scopes: kiểm logic chính xác

Một số API đòi **tất cả** scopes; số khác cho phép **một trong nhiều** scopes. Hai hợp đồng khác nhau và cần test riêng.

### 6.1. AND: phải có cả read và export

Ví dụ endpoint xuất báo cáo nhạy cảm cần hai scopes:

~~~text
required = ["orders:read", "orders:export"]
policy = ALL

Token A: orders:read                -> DENY
Token B: orders:export              -> DENY
Token C: orders:read orders:export  -> ALLOW scope check
Token D: no scopes                  -> DENY
~~~

### 6.2. OR: có một trong read hoặc audit

Một endpoint có thể cho:

~~~text
required = ["orders:read", "orders:audit"]
policy = ANY

Token A: orders:read     -> ALLOW scope check
Token B: orders:audit    -> ALLOW scope check
Token C: profile:read    -> DENY
~~~

### 6.3. Spring request authorization

Đối với một scope:

~~~java
.requestMatchers(HttpMethod.GET, "/orders/**")
.hasAuthority("SCOPE_orders:read")
~~~

Nếu dùng .hasAnyAuthority("SCOPE_orders:read", "SCOPE_orders:audit"), semantics là **OR**. Nếu yêu cầu tất cả, dùng policy AND rõ (ví dụ lambda AuthorizationManager hoặc method-security expression kiểm cả hai), không gọi hasAnyAuthority.

### 6.4. Method-security AND example

~~~java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:read') and "
  + "hasAuthority('SCOPE_orders:export')"
)
public ExportResult exportOrders() {
    // Domain authorization and export auditing still required.
}
~~~

Các kiểu ExportResult và implementation là của ứng dụng, không phải Spring built-in.

### 6.5. Test policy matrix

Với hai required scopes **A** và **B**, kiểm cả 4 trường hợp: không có, chỉ A, chỉ B, cả A+B. Thêm unknown/near-match scope để phát hiện accidental wildcard.

## 7. Phân biệt 401 invalid_token và 403 insufficient_scope

**RFC 6750 §3.1** mô tả các Bearer error semantics:

| Lỗi | Bối cảnh | Status thường tương ứng |
|---|---|---:|
| invalid_request | Bearer credential truyền không hợp lệ (theo quy tắc RFC) | 400 |
| invalid_token | Token hết hạn, revoked, malformed hoặc invalid | 401 |
| insufficient_scope | Token hợp lệ nhưng thiếu đặc quyền cần thiết | 403 |

### 7.1. Token thiếu scope

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope"
Cache-Control: no-store
~~~

### 7.2. Token inactive

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

### 7.3. Không có token

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
~~~

Khi không có authentication information, RFC 6750 khuyến cáo không kèm chi tiết error code như thể token invalid đã được trình.

### 7.4. AS introspection unavailable

Khi AS timeout, không có verified state mới. **Không được tạo principal** và không gọi lỗi này là insufficient_scope. Một API có thể thiết kế 503 nhưng cần mapping ở đúng Spring Security authentication boundary, không mặc định framework luôn trả 503.

### 7.5. Domain permission denial

Token có scope cần thiết nhưng sai tenant hoặc không sở hữu object có thể trả **403 hoặc concealment 404** theo policy. Không tự gắn scope=orders:read vào challenge nếu token đã có scope đó.

### 7.6. Đừng assert 403 cho mọi negative test

Một test revoked token mà mong 403 có thể hợp thức hóa implementation sai. Test phải đi từ **nguyên nhân → expected error code/status → side effects**.

## 8. Sơ đồ kiến trúc các lớp kiểm thử

~~~mermaid
flowchart TB
    A["Scope policy unit tests"] --> B["Spring HTTP authorization with fake principal"]
    B --> C["Real Bearer filter + test OpaqueTokenIntrospector"]
    C --> D["HTTP AS introspection contract tests"]
    D --> E["Cache, revocation, AS outage, multi-tenant chaos"]
    E --> F["Production observability and regression gates"]
    G["Client requests"] --> H["BearerTokenAuthenticationFilter"]
    H --> I["OpaqueTokenIntrospector"]
    I --> J["Authorization Server /introspect"]
    H --> K["SecurityFilterChain scope check"]
    K --> L["Method/domain tenant + owner checks"]
~~~

### 8.1. Mỗi tầng chứng minh điều khác nhau

| Tầng | Chứng minh được | Chưa chứng minh |
|---|---|---|
| Unit predicate | Exact scope, AND/OR | SecurityFilterChain và AS |
| MockMvc opaqueToken helper | Rule theo authorities | Bearer extraction / introspection |
| Raw-header MockMvc | Filter bean wiring + denied status | AS HTTP/TLS nếu delegate fake |
| AS HTTP stub | JSON contract, caller auth, mapping | Production AS infrastructure thực |
| AS staging/E2E | OAuth issuance, real scopes, revocation | Không tự phủ mọi failure mode |
| Chaos/load tests | Resilience, concurrency, caching | Không thay unit correctness |

### 8.2. Không chỉ test bằng một cách

Nếu chỉ dùng helper opaqueToken(), tests có thể xanh khi production introspector thực tế **không tạo SCOPE_ authorities**. Nếu chỉ test AS staging, dễ bỏ sót route matcher hoặc domain authorization. Cần kết hợp nhiều lớp.

## 9. Cấu hình Spring Security Resource Server để scope test có ý nghĩa

Với Spring Security Servlet stack, HTTP security policies cần được khai báo rõ cho từng action. Sau đó tests phải chứng minh request thực sự đi qua đúng filter chain.

### 9.1. Cấu hình minh họa

~~~java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.authorization.AuthorizationManagers;
import org.springframework.security.authorization.AuthorityAuthorizationManager;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiChain(
            HttpSecurity http,
            OpaqueTokenIntrospector introspector) throws Exception {

        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    HttpMethod.POST, "/orders/*/cancel")
                    .hasAuthority("SCOPE_orders:cancel")
                .requestMatchers(
                    HttpMethod.GET, "/orders/export")
                    .access(AuthorizationManagers.allOf(
                        AuthorityAuthorizationManager.hasAuthority(
                            "SCOPE_orders:read"),
                        AuthorityAuthorizationManager.hasAuthority(
                            "SCOPE_orders:export")))
                .requestMatchers(
                    HttpMethod.GET, "/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(
                    HttpMethod.POST, "/orders")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth -> oauth
                .opaqueToken(opaque -> opaque
                    .introspector(introspector)))
            .build();
    }
}
~~~

**Chú ý:** Ví dụ dùng AuthorizationManagers.allOf với hai AuthorityAuthorizationManager để biểu diễn **AND tường minh**. Đối chiếu API/generic types với đúng Spring Security BOM; nếu version khác, dùng AuthorizationManager hoặc method security tương đương có phép AND. Mục đích là mô tả policy có thể kiểm thử, không giả định một DSL có sẵn trên mọi phiên bản.

### 9.2. Route matcher ordering

Đặt **GET /orders/export** trước **GET /orders/** nếu matcher tổng quát có thể bao phủ export. Một test cần chứng minh route export không vô tình chỉ yêu cầu orders:read.

### 9.3. anyRequest().denyAll() làm default an toàn

Cấu hình dùng denyAll cho các routes chưa khai báo. Trong hệ thống thật có thể thêm health, metrics, actuator hoặc public endpoints theo riêng một rule/chain; không tạo permitAll quá rộng.

### 9.4. CSRF cần được xử lý rõ trong test

Một app dùng browser cookie/session có thể cần CSRF protection, khiến POST bị 403 **trước** scope rule. Với một stateless API chỉ nhận Bearer Authorization và không phụ thuộc ambient cookies, CSRF policy có thể khác. Không tắt CSRF tùy tiện chỉ để test xanh; test phải diễn tả đúng mô hình threat.

### 9.5. Test security chain nào đang chạy

App có thể có nhiều SecurityFilterChains với @Order/securityMatcher; nếu request /orders/123/cancel match chain khác, có thể bỏ lỡ scope rule. Integration tests phải bao phủ external paths/methods quan trọng.

## 10. Unit test predicate: exact match và AND/OR

Scope predicate thuần túy phù hợp JUnit 5 không cần Spring context.

### 10.1. Java utility test

~~~java
package example.orders.security;

import java.util.Collection;
import java.util.Set;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class RequiredScopesTest {

    static boolean containsAllScopes(
            Collection<String> grantedScopes,
            Collection<String> requiredScopes) {
        return grantedScopes.containsAll(requiredScopes);
    }

    static boolean containsAnyScope(
            Collection<String> grantedScopes,
            Collection<String> requiredScopes) {
        return requiredScopes.stream()
            .anyMatch(grantedScopes::contains);
    }

    @Test
    void checksAndExactly() {
        Set<String> all = Set.of(
            "orders:read", "orders:export");
        Set<String> onlyRead = Set.of("orders:read");

        assertTrue(containsAllScopes(
            all, Set.of("orders:read", "orders:export")));
        assertFalse(containsAllScopes(
            onlyRead, Set.of("orders:read", "orders:export")));
    }

    @Test
    void checksOrExactly() {
        assertTrue(containsAnyScope(
            Set.of("orders:audit"),
            Set.of("orders:read", "orders:audit")));
        assertFalse(containsAnyScope(
            Set.of("profile:read"),
            Set.of("orders:read", "orders:audit")));
    }

    @Test
    void similarPrefixIsNotSameScope() {
        assertFalse(containsAllScopes(
            Set.of("orders:read-all"),
            Set.of("orders:read")));
    }
}
~~~

### 10.2. Lưu ý về empty required scopes

Nếu requiredScopes rỗng, Collection.containsAll(empty) trả true. Đây có thể là chủ ý khi một endpoint không cần OAuth scope nhưng vẫn yêu cầu authentication; nếu là endpoint nhạy cảm, một cấu hình required scopes rỗng có thể là bug. Dùng test config validation để reject rỗng khi policy phải có ít nhất một scope.

### 10.3. String normalization

Không trim/lowercase scope của user một cách mù quáng trước authorization; OAuth scope tokens có ý nghĩa theo AS–RS contract và có phân biệt ký tự/case. Nếu AS phát scope rỗng/space-separated, parsing chuẩn phải được kiểm với AS contract.

### 10.4. Unit predicate không chứng minh endpoint policy

Test trên chỉ kiểm hàm, không chứng minh HTTP matcher, Spring authorities, actual introspector hay AS metadata. Nó là một tầng trong bộ kiểm thử.

## 11. MockMvc opaqueToken(): test scope rule mà không cần AS

Spring Security Test hỗ trợ **SecurityMockMvcRequestPostProcessors.opaqueToken()** để chèn authenticated OAuth2 context vào request kiểm thử.

### 11.1. Read-only principal gọi GET

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

mvc.perform(get("/orders/123")
    .with(opaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
~~~

**Điều kiện:** Controller/domain fixtures cho phép đọc order 123. Nếu order không tồn tại hoặc caller không có quyền sở hữu, response có thể là 403/404 dù scope pass.

### 11.2. Read-only principal gọi POST cancel: expect 403

~~~java
mvc.perform(post("/orders/123/cancel")
        .with(csrf())
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isForbidden());
~~~

### 11.3. Principal có cancel scope: scope guard pass

~~~java
mvc.perform(post("/orders/123/cancel")
        .with(csrf())
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:cancel"))))
    .andExpect(status().is2xxSuccessful());
~~~

**Điều kiện:** test route thực thi được business action; chẳng hạn order ở trạng thái cancellable, đúng tenant/owner, không có validation errors.

### 11.4. Vì sao with(csrf())?

Nếu CSRF đang bật, request POST không có CSRF token có thể bị chặn 403 trước OAuth scope authorization. Khi mục tiêu test là **scope**, thêm CSRF test helper để không tạo false positive. Đồng thời viết test riêng chứng minh CSRF thật sự hoạt động ở app sử dụng cookies/session.

### 11.5. Không dùng opaqueToken() để chứng minh AS introspection

Helper trên **bỏ qua việc gửi raw Bearer token vào introspector**. Nó phù hợp kiểm **authorization filter/method rule với một principal đã có**, nhưng không chứng minh:

- Bearer token được trích đúng.
- OpaqueTokenIntrospector bean được gọi.
- Introspection active=false bị từ chối.
- AS JSON scope được parse đúng.
- Audience/exp/token class được kiểm.
- Cache verified metadata hoạt động đúng.
- AS TLS, caller credentials, timeout xử lý đúng.

## 12. Xây test principal và authorities có kiểm soát

Để test tránh nhầm scope, nên tạo helper riêng với explicit grants và attributes.

### 12.1. Tạo test principal

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Map;

import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core
    .DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core
    .OAuth2AuthenticatedPrincipal;

OAuth2AuthenticatedPrincipal principal =
    new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        Map.of(
            "sub", "user-42",
            "tenant_id", "alpha",
            "aud", List.of("orders-api"),
            "exp", Instant.parse("2030-01-01T00:10:00Z")
        ),
        List.of(
            new SimpleGrantedAuthority("SCOPE_orders:read")
        )
    );
~~~

### 12.2. Authority list phải chính xác

Khi dùng MockMvc opaqueToken().authorities(...), các authorities được truyền là **những quyền test đã cấp sẵn**; nó không kiểm Spring AS scope mapper. Test phải ghi rõ đây là test authorization, không phải AS contract.

### 12.3. Hạn chế default principal quá mạnh

Nếu fixture helper mặc định có orders:read/orders:write/orders:admin cho mọi test, một test quên định nghĩa scope có thể pass sai. Nên dùng **deny-by-default** và cấp đúng những scopes cần cho từng scenario.

### 12.4. Tenant/subject không phải scope

Một principal có SCOPE_orders:read và tenant alpha không được đọc mọi order Alpha hoặc Beta. Đưa domain test fixtures đủ để kiểm ownership và tenant filtering.

## 13. Parameterized tests: một ma trận thay vì nhiều trường hợp rời rạc

JUnit 5 @ParameterizedTest giúp kiểm nhiều tổ hợp scopes cho cùng endpoint.

### 13.1. Ví dụ MethodSource minh họa

~~~java
import java.util.List;
import java.util.stream.Stream;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority
    .SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CancelScopeMvcTest {

    @Autowired
    private MockMvc mvc;

    static Stream<Arguments> scopeCases() {
        return Stream.of(
            Arguments.of(
                List.of("orders:read"), false),
            Arguments.of(
                List.of("orders:cancel"), true),
            Arguments.of(
                List.of("orders:cancel-other"), false),
            Arguments.of(
                List.of("orders:read", "orders:cancel"), true),
            Arguments.of(
                List.of(), false)
        );
    }

    @ParameterizedTest
    @MethodSource("scopeCases")
    void cancelNeedsExactScope(
            List<String> scopes, boolean allowed) throws Exception {

        var authorities = scopes.stream()
            .map(scope -> new SimpleGrantedAuthority(
                "SCOPE_" + scope))
            .toArray(GrantedAuthority[]::new);

        var result = mvc.perform(
            post("/orders/123/cancel")
                .with(csrf())
                .with(opaqueToken().authorities(authorities)));

        if (allowed) {
            result.andExpect(status().is2xxSuccessful());
        } else {
            result.andExpect(status().isForbidden());
        }
    }
}
~~~

**Ghi chú:** Ví dụ có @SpringBootTest, @AutoConfigureMockMvc và @Autowired MockMvc; để chạy được còn cần ứng dụng/context có security config, controller cho route cancel và test order fixture với business policy cho phép cancel khi scope đúng. Test này dùng principal giả nên không kiểm remote introspection.

### 13.2. Vì sao không chỉ assert HTTP status?

Với allowed=true, kiểm thêm business operation thật có xảy ra theo fixture. Với allowed=false, kiểm repository/service **không bị gọi để mutate data**, không chỉ thấy 403 từ một filter bất kỳ.

### 13.3. Không làm quá rộng bảng case

Test names nên mô tả exact cause, ví dụ missingCancelScopeDenies. Các tổ hợp liên quan wrong audience hoặc revoked token nên nằm ở authentication test riêng để không nhầm nguyên nhân.

### 13.4. Test equivalence classes

- Không scope.
- Scope cần.
- Scope không liên quan.
- Scope prefix/suffix gần giống.
- Multiple scopes, có required.
- Multiple scopes, thiếu required.
- Scope với ký tự hoa/thường khác.
- Duplicated scope trong AS response.

## 14. Test AND/OR tại method security

Nếu dùng @PreAuthorize để kiểm hai scopes, test phải chạy qua proxy với method security được bật.

### 14.1. Method security example

~~~java
@Service
public class OrderExportService {

    @PreAuthorize(
        "hasAuthority('SCOPE_orders:read') and "
      + "hasAuthority('SCOPE_orders:export')"
    )
    public byte[] exportOrders(VerifiedActor actor) {
        // Domain checks and export logic.
        return new byte[0];
    }
}
~~~

**VerifiedActor** là application-defined type; cần import @Service và @PreAuthorize theo Spring version. Method-security checks có thể dựa authenticated principal, nhưng domain actor param cũng phải được tạo từ trusted context.

### 14.2. Test 4 tổ hợp

| Scope của principal | Kỳ vọng |
|---|---|
| Không có | Deny |
| orders:read | Deny |
| orders:export | Deny |
| orders:read + orders:export | Pass scope expression |

### 14.3. Những điều kiện dễ làm annotation không chạy

- Chưa bật **@EnableMethodSecurity**.
- Tự gọi method trong cùng bean (self-invocation trong proxy-based setup).
- Test new OrderExportService(...) thay vì bean do Spring quản lý.
- SecurityContext không chứa đúng Authentication.
- Method được gọi qua một đường không đi qua Spring proxy.

### 14.4. Test proxy thực

Trong integration test, gọi Spring-managed service thông qua bean, sử dụng @WithMockUser hoặc OAuth2 Authentication setup tùy chính xác logic cần kiểm. Không coi unit test gọi Java method trực tiếp là bằng chứng @PreAuthorize đã enforce.

### 14.5. Domain vẫn có lớp kiểm riêng

Ngay cả khi cả read và export scopes đủ, actor chỉ được xuất orders đúng tenant/quyền. Một 200 sau @PreAuthorize không chứng minh không lộ tenant khác.

## 15. 403 phải do thiếu scope, không do CSRF hoặc business state

Một test 403 có thể thành false positive nếu request thiếu CSRF token, object không tồn tại hoặc validation JSON fail trước khi scope check.

### 15.1. Đặt điều kiện nền hợp lệ

Để kiểm thiếu scope:

1. Token/Authentication valid.
2. Audience và exp hợp lệ.
3. HTTP method/URL/body đúng.
4. CSRF setup phù hợp.
5. Domain fixture cho phép operation nếu có đủ scope.
6. Chỉ thiếu **required authority**.

### 15.2. Kiểm cả side effects

Ví dụ với Mockito test mock một application service:

~~~java
mvc.perform(post("/orders/123/cancel")
        .with(csrf())
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isForbidden());

verifyNoInteractions(orderCancellationService);
~~~

Nếu controller gọi service trước khi security rule thực thi hoặc route matcher sai, assertion có thể phát hiện. Với domain denial khi service đã được gọi, kiểm **không có DB update** chứ không nhất thiết verifyNoInteractions.

### 15.3. Có thể kiểm challenge

Nếu Spring security handler được cấu hình cho Bearer token, thiếu scope ở authenticated Bearer request có thể dẫn đến WWW-Authenticate với error="insufficient_scope". Test header trên đúng Spring version; không assert mọi domain 403 đều có challenge này.

### 15.4. 400, 401 và 403 khác nhau

Một request thiếu Authorization header được chặn 401, không phải 403; token inactive 401; token active nhưng thiếu scope 403. Test riêng để không lệ thuộc vào một status chung.

## 16. Không dùng scope của user A cho token/user B

Một lỗi có thể xuất hiện khi application cache authorities theo **sub** hoặc **client_id** thay vì token + verification context.

~~~text
Token T1:
  sub=user-42, scope=orders:read orders:cancel

Token T2:
  sub=user-42, scope=orders:read

Bad cache key: sub=user-42
T2 may inherit cancel from T1.
~~~

### 16.1. Test hai tokens cùng subject, khác scopes

1. Fake AS trả T1 scope orders:read orders:cancel.
2. Fake AS trả T2 scope orders:read.
3. Request POST cancel với T1 có thể pass nếu domain cho phép.
4. Request POST cancel với T2 **phải bị 403**.
5. Không dùng cached scope của T1 cho T2.

### 16.2. Test shared Client đa tenant

Client saas-web có token T-Alpha và T-Beta, scopes trùng tên nhưng quyền tenant khác. Dù cả hai có orders:read, T-Alpha không đọc data Beta.

### 16.3. Test AS/caller/audience namespace

Một raw token string xuất hiện trong hai trusted AS namespaces khác nhau không được gộp cached metadata/authorities. Cache key cần issuer/AS, introspection caller, resource audience và policy version theo thiết kế.

### 16.4. Cache key không chứa raw token

Một cách an toàn theo khái niệm:

~~~text
fingerprint = HMAC-SHA256(cache_secret, raw_access_token)

cache_key = encode_unambiguously(
    trusted_issuer,
    rs_introspection_caller,
    resource_audience,
    mapping_policy_version,
    fingerprint
)
~~~

HMAC secret riêng, không log raw token/fingerprint vào metrics labels. **Cache đúng key không thay thế TTL/exp/revocation policy**.

## 17. Raw Bearer header: kiểm thử filter chain và introspector thực sự được gọi

Muốn chứng minh opaque access token được xác minh từ HTTP request, test phải **gửi Authorization header**, thay vì dùng helper chèn sẵn principal.

~~~http
GET /orders/123 HTTP/1.1
Authorization: Bearer TEST_ONLY_READ_TOKEN
~~~

Đường được kiểm:

~~~text
MockMvc HTTP request
  -> BearerTokenAuthenticationFilter
  -> configured OpaqueTokenIntrospector bean
  -> verified attributes + SCOPE_ authorities
  -> HTTP AuthorizationManager
  -> Controller/Domain policy
~~~

### 17.1. Một fake delegate đếm số calls

Trong Spring test context, có thể tạo một OpaqueTokenIntrospector chỉ dành cho tests:

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.security.oauth2.core
    .DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core
    .OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection
    .BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection
    .OpaqueTokenIntrospector;

final class TestOnlyIntrospector implements OpaqueTokenIntrospector {

    final AtomicInteger calls = new AtomicInteger();

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        calls.incrementAndGet();

        if ("TEST_ONLY_READ_TOKEN".equals(token)) {
            return principal("orders:read");
        }
        if ("TEST_ONLY_CANCEL_TOKEN".equals(token)) {
            return principal("orders:cancel");
        }

        throw new BadOpaqueTokenException("Test token inactive");
    }

    private static OAuth2AuthenticatedPrincipal principal(
            String scope) {
        return new DefaultOAuth2AuthenticatedPrincipal(
            "user-42",
            Map.of(
                "sub", "user-42",
                "aud", List.of("orders-api"),
                "exp", Instant.parse("2030-01-01T00:10:00Z"),
                "scope", scope
            ),
            List.of(
                new SimpleGrantedAuthority("SCOPE_" + scope)
            )
        );
    }
}
~~~

Ví dụ chủ ý dùng synthetic token strings và tạo principal trực tiếp. **Nó không chứng minh JSON introspection của AS được parse đúng**, nhưng cho phép kiểm filter wiring và truyền exact token value.

**Lưu ý hạn thời gian:** Nếu test chạy sau thời điểm exp giả định, test vẫn có thể pass nếu fake delegate không tự kiểm exp. Vì thế cần AS contract/strict policy test riêng với Clock được điều khiển; không dùng stub này làm implementation production.

### 17.2. Đưa fake delegate vào Spring test context

Chỉ export **một** test bean kiểu OpaqueTokenIntrospector, thay vì hai @Primary beans có thể gây ambiguity khi Spring chọn đúng introspector:

~~~java
@TestConfiguration
class OpaqueTestBeans {
    @Bean
    @Primary
    OpaqueTokenIntrospector testIntrospector() {
        return new TestOnlyIntrospector();
    }
}
~~~

Hoặc dùng @MockitoBean/@MockBean tùy version với Mockito stubbing và verify. Đây là **test configuration**; tuyệt đối không bật trong production.

### 17.3. Test request thật

~~~java
mvc.perform(get("/orders/123")
        .header(
            HttpHeaders.AUTHORIZATION,
            "Bearer TEST_ONLY_READ_TOKEN"))
    .andExpect(status().isOk());

mvc.perform(post("/orders/123/cancel")
        .with(csrf())
        .header(
            HttpHeaders.AUTHORIZATION,
            "Bearer TEST_ONLY_READ_TOKEN"))
    .andExpect(status().isForbidden());
~~~

Assert fake delegate đã nhận nguyên token string và số calls như dự kiến. Nếu route yêu cầu domain owner, test fixture phải bảo đảm GET đi đến controller mà không bị unrelated denial.

### 17.4. No Authorization header

~~~java
mvc.perform(get("/orders/123"))
    .andExpect(status().isUnauthorized());
~~~

Không được lấy principal từ request trước hoặc cache session tùy tiện.

### 17.5. Invalid token

~~~java
mvc.perform(get("/orders/123")
        .header(
            HttpHeaders.AUTHORIZATION,
            "Bearer TEST_ONLY_UNKNOWN_TOKEN"))
    .andExpect(status().isUnauthorized());
~~~

Với Bearer entry point phù hợp, có thể kiểm challenge error invalid_token. Không tạo principal fallback từ unknown token.

### 17.6. Ranh giới của bài test

Fake introspector trả Principal **đã có authorities**, không xác minh SpringOpaqueTokenIntrospector map scope string thành GrantedAuthorities. Phần đó phải được test bằng HTTP AS stub.

## 18. Spring test setup cần đủ và đúng dependency

Một bài kiểm thử Servlet Spring Security Resource Server thường cần các dependency test:

~~~xml
<dependencies>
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
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.security</groupId>
        <artifactId>spring-security-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Dùng Spring Boot dependency management/BOM để các phiên bản Spring Security và test integration tương thích. Không hardcode version khác với project nếu chưa kiểm.

### 18.1. Chọn @SpringBootTest hoặc @WebMvcTest

| Test style | Mục tiêu |
|---|---|
| @SpringBootTest + @AutoConfigureMockMvc | Kiểm nhiều components thật trong application context |
| @WebMvcTest | Slice cho MVC; phải import/provide security config và test beans đúng |
| Pure JUnit | Scope predicate/denial reason không cần Spring |
| WebTestClient | Reactive WebFlux pipeline hoặc servlet integration tùy setup |
| HTTP AS stub | Kiểm real Spring introspection client + wire protocol |

### 18.2. @Import test configuration

Một skeleton:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
@Import(OpaqueTestBeans.class)
class OrdersScopeHttpTest {

    @Autowired
    MockMvc mvc;

    @Autowired
    OpaqueTokenIntrospector introspector;

    // Test methods use raw Authorization: Bearer ...
}
~~~

Phần test bean cần được Spring chọn đúng. Nếu production có một @Bean cùng tên/loại mà Boot không cho override, cần dùng test profile/conditional configuration hoặc mock replacement theo quy tắc project. Không sửa production config chỉ để cho tests đi qua.

### 18.3. Bean wiring phải explicit khi có nhiều introspectors

Nếu có AS-A và AS-B, app có thể có nhiều OpaqueTokenIntrospector instances. SecurityFilterChain phải chọn đúng trusted AS theo known route/tenant/Client profile. Test wrong-route/wrong-issuer để phát hiện bean sai.

### 18.4. Không dùng test authentication bypass ngoài test

Một fake introspector luôn trả active principal là lỗ hổng nếu vô tình được dùng ở production. Hạn chế @TestConfiguration trong test sources, build/test profile validation và smoke tests cho production startup.

## 19. AS HTTP stub: kiểm scope mapping từ wire format

Raw Bearer header với fake delegate chưa chứng minh AS JSON schema. Một bước tiến là chạy **mock HTTP introspection endpoint** bằng WireMock, MockWebServer hoặc server test phù hợp, rồi cấu hình **SpringOpaqueTokenIntrospector** thật gọi endpoint đó.

### 19.1. Luồng được kiểm

~~~mermaid
sequenceDiagram
    autonumber
    participant T as MockMvc test
    participant F as Bearer filter
    participant S as SpringOpaqueTokenIntrospector
    participant A as Local mock AS /introspect
    participant Z as Scope AuthorizationManager
    T->>F: GET /orders/123 Bearer T
    F->>S: introspect(T)
    S->>A: POST token=T + authenticated RS caller
    A-->>S: active=true, scope="orders:read", aud, exp
    S-->>F: Verified principal authorities
    F->>Z: SCOPE_orders:read
    Z-->>T: Authorized / denied by policy
~~~

### 19.2. HTTP stub response đúng schema

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders:read orders:export",
  "sub": "user-42",
  "client_id": "orders-web",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Trong test cần chọn exp tương lai so với Clock test và độ dài TTL đúng contract.

### 19.3. Assertions cần có

- Spring gửi **POST** đến đúng introspection URI.
- Request dùng form-encoding và có exact opaque token.
- RS dùng credential đúng với AS stub, không lộ credential ra Client response.
- AS response active=true được parse theo contract.
- Scope string space-delimited được ánh xạ thành **SCOPE_orders:read** và **SCOPE_orders:export**.
- Không tự cấp ROLE_ADMIN hoặc scope không có trong response.
- Required scope ở HTTP/method policy pass hoặc deny chính xác.
- Khi AS active=false, không có authenticated principal.
- Wrong audience/expired/missing field bị chặn bởi **policy wrapper** nếu AS profile yêu cầu.

### 19.4. Không lấy active=true làm kết luận cuối

Default introspector có thể tập trung vào AS active flag và authority conversion; **audience/token class/exp acceptance policy** phải được RS enforce theo thiết kế. Nếu app cần strict metadata, test wrapper xử lý điều này; không giả định cứ dùng SpringOpaqueTokenIntrospector là tự reject mọi response sai audience.

### 19.5. AS caller credential test

Mock AS stub nhận Authorization Basic hoặc Client authentication method được cấu hình. Kiểm wrong credential dẫn đến integration failure; không copy AS HTTP 401/403 thành Client 401/403 thiếu scope một cách không có căn cứ.

### 19.6. TLS tests

Local HTTP stub có thể đủ cho JSON/scope contract, nhưng production cần HTTPS/TLS certificate/hostname trust. Dùng integration environment riêng có TLS/AS staging để kiểm trust material và caller credentials thật theo secret manager; không đưa production secrets vào CI fixtures.

## 20. Introspection response: các trường hợp scope string bất thường

RFC 7662 định nghĩa trường **scope** nếu xuất hiện là một String chứa các scope tokens cách nhau bằng spaces theo quy ước OAuth. Application có thể áp thêm profile restrictions.

### 20.1. Bộ giá trị cần kiểm

| Introspection metadata | Kỳ vọng test |
|---|---|
| scope="orders:read" | Một authority SCOPE_orders:read |
| scope="orders:read orders:write" | Hai authorities nếu mapper đúng |
| scope="" | Không có elevated scope |
| scope missing | Không tự cấp default scopes |
| scope="profile:read" | Không pass orders:read |
| scope="orders:read-all" | Không pass orders:read |
| scope="orders:Read" | Không pass orders:read nếu case-sensitive |
| scope="orders:read orders:read" | Không cấp thêm quyền |
| scope=["orders:read"] | Wrong JSON type theo profile RFC; xử lý chặt |
| scope=42 hoặc null | Không tạo SCOPE_ authorities giả |
| scope="orders:read,orders:write" | Không mặc nhiên coi comma là scope separator |
| scope="orders:read  orders:write" | Có thể normalize khoảng trắng theo parser contract; test đúng mapping |
| scope="orders:read\norders:write" | Malformed theo profile hoặc xử lý chặt; không injection vào logs |
| scope chứa token rất dài | Giới hạn response/metadata và không OOM |
| scope lạ chưa đăng ký | Không tự suy thành internal ROLE_ADMIN |

### 20.2. Không dựa vào vị trí scope

~~~text
"orders:read orders:cancel"
"orders:cancel orders:read"
~~~

Nếu contract coi scopes là một tập, cùng quyền tương đương. Không viết test lấy "scope đầu tiên" như toàn bộ quyền.

### 20.3. Không coi scopes rỗng là lỗi authentication mặc định

Một token active=true không scope có thể vẫn hợp lệ cho endpoint chỉ yêu cầu authenticated, tùy AS–RS contract. Nhưng endpoint yêu cầu orders:read **phải deny**. Nếu policy buộc mọi token có scope, thiếu scope có thể là profile-invalid; test phải ghi rõ lựa chọn.

### 20.4. Spring version và claim converters

Spring có thể chuyển một số attributes sang collection hoặc đối tượng tương ứng. Khi viết custom introspector/authority mapper, kiểm **kiểu dữ liệu thực sau conversion**, không giả định luôn có String raw JSON trong principal.

### 20.5. Không coi token_type_hint là proof

Một refresh token vô tình có scope giống access token vẫn không được chấp nhận ở Resource API. AS/RS token profile cần kiểm token class; test negative-token types nếu AS hỗ trợ phân biệt.

## 21. AS issuance và scope authorization: kiểm đầu phát hành

Resource Server không tự quyết AS đã cấp scopes hợp pháp hay chưa. Một bộ kiểm thử hệ thống nên kiểm **AS token issuance** cùng với **RS enforcement**.

### 21.1. Client Credentials token request

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Authorization: Basic <TEST_CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread
~~~

AS phải xác thực Client và áp allowlist/registration grants.

### 21.2. Một số test issuance

- Client chỉ được cấp orders:read, xin orders:cancel → AS từ chối hoặc chỉ cấp quyền được phép theo contract; RS không được nhận cancel.
- Client được cấp orders:read và orders:write, xin chỉ orders:read → token không tự có write nếu AS contract không cấp.
- Client không được grant client_credentials → AS từ chối.
- Client authentication sai → AS từ chối.
- Token được cấp đúng audience orders-api → RS chỉ chấp nhận tại orders-api.
- Token dành payments-api không có quyền tại orders-api.
- Confidential Client credentials không bị phản chiếu qua logs/response.

### 21.3. Authorization Code + PKCE

Với user-delegated token, còn cần test user consent/membership, redirect/state, PKCE và granted scopes thực tế. **PKCE không quyết định quyền orders:cancel**; AS authorization policy vẫn phải kiểm.

### 21.4. Không giả định requested scope = granted scope

Token response/metadata chính là nguồn granted state; Client có thể yêu cầu rộng hơn những gì AS cấp. RS chỉ kiểm grants do AS xác nhận.

### 21.5. AS policy drift

Khi cấu hình Client registration thay đổi, token mới có scopes khác token cũ. RS cache/authority mapping phải tôn trọng scopes thực theo từng token, không dùng registry của Client làm cache principal chung.

## 22. Scope vs audience: xây test để không bị false positive

Một test thiếu scope nhưng sai audience có thể bị reject từ authentication stage; nếu chỉ assert 401/403 chung, test không chứng minh scope guard.

### 22.1. Bộ tình huống tối thiểu

~~~text
A: active, aud=orders-api, scope=orders:read
   POST /orders/123/cancel
   -> scope denial 403.

B: active, aud=payments-api, scope=orders:cancel
   POST /orders/123/cancel
   -> token unusable for orders-api; not a successful authorization.

C: inactive, aud=orders-api, scope=orders:cancel
   POST /orders/123/cancel
   -> invalid-token branch.

D: active, aud=orders-api, scope=orders:cancel
   POST /orders/123/cancel
   -> scope pass; domain conditions still apply.
~~~

### 22.2. Không suy nguyên nhân từ status duy nhất

Trong B, một RS strict policy có thể reject as invalid_token 401; nếu code sai không check aud nhưng thiếu domain permission, vẫn có thể thấy 403. Vì vậy phải kiểm **trusted validation stage** và expected denial source.

### 22.3. Audience có thể được AS kiểm theo caller

Một AS có thể trả active=false cho RS không được phép biết hoặc dùng token; RS cũng có thể enforce aud từ metadata. Test phải phản ánh contract cụ thể, không mặc định một cách duy nhất.

### 22.4. Multiple audiences

Nếu token có aud=["orders-api","reports-api"], policy có thể cho một hoặc nhiều targets theo grant; test đúng RS target. Không lấy union of scopes áp vô hạn cho tất cả audiences nếu AS contract scope/resource binding chi tiết hơn.

## 23. Scope vs tenant/ownership: BOLA là một lỗi khác

Một token có orders:read vẫn có thể không được xem một order cụ thể.

~~~json
{
  "active": true,
  "sub": "user-42",
  "tenant_id": "alpha",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Client gọi GET /tenants/beta/orders/987.

### 23.1. Test phải tách ba values

- **Verified tenant**: alpha từ AS/RS trusted policy.
- **Requested tenant**: beta trong path, chỉ là mục tiêu.
- **Row tenant**: giá trị thực của Order 987 từ DB.

### 23.2. Domain query có tenant filter

~~~java
if (!verifiedTenant.equals(requestedTenant)) {
    throw new AccessDeniedException("Wrong tenant");
}

Order order = repository
    .findByIdAndTenantId(orderId, verifiedTenant)
    .orElseThrow(OrderNotFoundException::new);

authorizationPolicy.requireCanRead(actor, order);
~~~

Các types Order/Repository/actor/authorizationPolicy do ứng dụng định nghĩa. Test cả wrong tenant path, wrong tenant row và wrong owner.

### 23.3. Vì sao 403 thiếu scope là nhãn sai?

Khi token đã có orders:read, denial thực tế do object/tenant policy. API có thể trả 403 hoặc concealment 404; không nên gợi ý Client xin lại cùng scope rồi retry.

### 23.4. Không để scope tests vô tình bỏ qua domain

Positive scope test chỉ pass nếu fixture có object owner và tenant đúng. Một test HTTP trả 200 nhưng dùng mock repository luôn trả dữ liệu bất kỳ chưa chứng minh tenant isolation.

## 24. 403 insufficient_scope phải kiểm cả response và không có side effects

Phản hồi thường gặp:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope"
Cache-Control: no-store
Content-Length: 0
~~~

### 24.1. Scope suggestion là optional

Có thể thêm:

~~~http
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:cancel"
~~~

Không bắt buộc và có thể cần lược bỏ nếu gợi ý làm lộ mô hình permissions nhạy cảm.

### 24.2. Kiểm cả header và body

Nếu API dùng Problem Details, header/challenge/body phải nói nhất quán; không để HTTP 403 nhưng Bearer error="invalid_token" hoặc body status 401.

### 24.3. Có thể không có Bearer challenge ở domain denial

Một 403 vì không thuộc tenant hoặc không sở hữu object không nhất thiết là insufficient_scope. Nếu default BearerTokenAccessDeniedHandler mô tả một authenticated OAuth2 access denial là insufficient_scope, cân nhắc typed domain denial/custom mapping hoặc concealment 404 để tránh mô tả sai.

### 24.4. Không đủ khi chỉ assert HTTP 403

Đối với POST cancel, phải kiểm:

~~~text
Response = 403
AND no order state transition
AND no outbound payment or notification side effects
AND no audit event "cancel succeeded"
~~~

Authorization guard phải chạy **trước** khi thực hiện operation, không chỉ chặn response sau khi side effect đã xảy ra.

## 25. Dùng MockWebServer kiểm conversion scope từ JSON thật

Một mock HTTP introspection server có thể kiểm dây chuyền request/response gần thực tế hơn fake OpaqueTokenIntrospector.

### 25.1. Test kiến trúc

~~~text
MockMvc HTTP Bearer TEST_ACCESS_TOKEN
  -> Spring Security Bearer filter
  -> SpringOpaqueTokenIntrospector /introspect client
  -> MockWebServer trả JSON active/scope
  -> Spring creates principal + SCOPE_ authorities
  -> HTTP authorization decision
~~~

### 25.2. Test dependency

MockWebServer thường nằm trong dependency OkHttp MockWebServer tương ứng với Java/toolchain và version được project quản lý. Nếu dự án dùng WireMock hoặc một AS test container, có thể triển khai tương đương. Không thêm dependency vào production chỉ vì test.

### 25.3. JUnit minh họa mapping

~~~java
import java.io.IOException;
import java.util.Set;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority
    .SimpleGrantedAuthority;
import org.springframework.security.oauth2.core
    .OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection
    .OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection
    .SpringOpaqueTokenIntrospector;

import static org.junit.jupiter.api.Assertions.*;

class SpringOpaqueScopeMappingTest {

    private MockWebServer as;

    @BeforeEach
    void startAs() throws IOException {
        as = new MockWebServer();
        as.start();
    }

    @AfterEach
    void stopAs() throws IOException {
        as.shutdown();
    }

    @Test
    void mapsActiveResponseScopesToAuthorities()
            throws Exception {

        as.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                {
                  "active": true,
                  "sub": "test-user",
                  "client_id": "test-web",
                  "scope": "orders:read orders:export",
                  "aud": ["orders-api"],
                  "exp": 4102444800
                }
                """));

        OpaqueTokenIntrospector introspector =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(
                    as.url("/introspect").toString())
                .clientId("test-rs")
                .clientSecret("test-only-secret")
                .build();

        OAuth2AuthenticatedPrincipal principal =
            introspector.introspect("TEST_ONLY_OPAQUE_AT");

        assertTrue(principal.getAuthorities().contains(
            new SimpleGrantedAuthority("SCOPE_orders:read")));
        assertTrue(principal.getAuthorities().contains(
            new SimpleGrantedAuthority("SCOPE_orders:export")));

        assertFalse(principal.getAuthorities().contains(
            new SimpleGrantedAuthority("SCOPE_orders:cancel")));

        RecordedRequest request = as.takeRequest();
        assertEquals("POST", request.getMethod());
        assertEquals("/introspect", request.getPath());

        // Never log this body: it contains the test token.
        assertTrue(request.getBody().readUtf8()
            .contains("TEST_ONLY_OPAQUE_AT"));
    }
}
~~~

### 25.4. Lưu ý phiên bản và giới hạn

- Đây là test mẫu cho các Spring Security versions hỗ trợ SpringOpaqueTokenIntrospector builder với withIntrospectionUri; API thay đổi theo version/BOM.
- Java text blocks yêu cầu Java hỗ trợ syntax tương ứng.
- Để chạy được, dependency MockWebServer/OkHttp phải tương thích project.
- exp = 4102444800 (năm 2100) chỉ là dữ liệu giả để test scope mapping; test expiration nên dùng **Clock** riêng và policy strict, không phụ thuộc date cứng này.
- Test trên chứng minh **mapping** và HTTP call, chưa chứng minh RS kiểm audience, tenant, expiration hoặc token class. Cần wrapper/policy tests.
- Local HTTP trong test không chứng minh TLS server certificate validation production. Có suite HTTPS riêng.

### 25.5. Kiểm Client authentication

Ngoài method/path, kiểm header Authorization của AS HTTP request chứa credential **test-only** được gửi theo authentication method đã cấu hình. Không paste giá trị đã encode trong docs/traces hoặc log nguyên header.

### 25.6. Kiểm HTTP response khác

Enqueue active=false, malformed JSON, 401/403 caller auth và timeout. Assert không có principal được chấp nhận, phân loại đúng unavailable vs invalid. Không tự giả rằng tất cả ngoại lệ đều là BadOpaqueTokenException.

## 26. Scope bị rút hoặc token revoked: kiểm cache và freshness

Caching positive introspection result thường lưu principal với scopes được AS xác minh. Sau đó AS có thể revoke token hoặc thu hồi grant/scope.

### 26.1. Kịch bản scope thay đổi

~~~text
t=00s:
  AS introspection Token T:
     active=true, scope=orders:read orders:cancel
  RS caches positive result for 8 seconds.

t=03s:
  AS revokes Token T or changes permission policy.

t=04s:
  RS cache hit may still see orders:cancel.

t=08s:
  Cache hard TTL reached.

t=09s:
  RS must perform fresh introspection.
  If AS reports active=false or scope without cancel,
  POST cancel must be denied.
~~~

### 26.2. Kiểm đúng revocation lag budget

Thời gian cache positive hợp lệ phải bị chặn bởi:

~~~text
allowed_ttl = min(
    policy_positive_ttl,
    token_exp - now - safety_margin,
    revocation_lag_budget
)
~~~

Với công thức áp ở thời điểm điền cache và có xử lý TTL không âm. Test expected delay theo risk policy, không mặc định revoke được quan sát ngay khi có local positive cache.

### 26.3. Test scope downgrade sau TTL

1. Cho fake AS trả Token T với scope cancel.
2. Request cancel pass theo fixture.
3. Cho AS đổi trạng thái T thành chỉ read hoặc active=false.
4. Trước hard TTL: test theo contract về chấp nhận stale bounded entry.
5. Sau hard TTL: request cancel **phải bị từ chối**, không dùng cached authority cũ.
6. AS unavailable sau TTL không được gia hạn permissions.

### 26.4. Test no sliding expiration

Nếu mỗi cache hit tự reset TTL thêm 8 giây, hot token có thể giữ scope cũ vô hạn. Dùng fake ticker và liên tiếp request để chứng minh entry hết hạn theo hard deadline, không theo last access.

### 26.5. Scope mapping policy version

Khi application đổi mapping scope → domain permissions (ví dụ orders:write không còn cấp cancel), cache principal có authorities mapping cũ phải bị invalidate/version hoặc re-map mỗi request theo policy mới. Test rollout policy v1→v2 với cùng token.

### 26.6. Cache key phải phân biệt token

Không dùng sub/client_id làm key chung. Test hai tokens cùng user nhưng khác scopes; một token read-only không được mượn quyền từ token cancel.

### 26.7. HTTP response cache khác introspection cache

Một HTTP response 403 cho user A không được tái sử dụng cho user B vì shared cache key sai. Dùng Cache-Control và policy response caching riêng; introspection cache chỉ lưu verified token state.

## 27. Concurrent scope tests và cache stampede

Một hot service token có thể được gửi trong hàng trăm requests đồng thời, nhất là machine-to-machine. Khi cache entry hết hạn, nhiều RS threads có thể cùng gọi AS.

### 27.1. Mục tiêu khi kiểm concurrency

- Không tạo nhiều AS calls trùng cho cùng key nếu có single-flight.
- Không chia sẻ result giữa hai tokens khác scopes.
- Không cấp authority rộng hơn do race/mutable principal state.
- Followers chờ leader có bounded timeout.
- AS errors không tạo cached positive permission.
- Global/per-AS Bulkhead vẫn chặn lượng lớn unique-token misses.

### 27.2. CountDownLatch pattern

~~~java
AtomicInteger delegateCalls = new AtomicInteger();
CountDownLatch entered = new CountDownLatch(1);
CountDownLatch release = new CountDownLatch(1);

OpaqueTokenIntrospector delegate = token -> {
    delegateCalls.incrementAndGet();
    entered.countDown();
    try {
        if (!release.await(3, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                "Test AS timeout");
        }
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException(interrupted);
    }
    return readOnlyPrincipal();
};

// Run many threads against ONE shared caching introspector.
// Let them reach the cache concurrently.
// Release the leader after other callers start.
// Check whether AS delegate calls remain <=1 per same key.
~~~

Đoạn là **pattern dùng trong test**, không là một test độc lập đủ imports/setup; readOnlyPrincipal và shared cache instance do test fixture định nghĩa.

### 27.3. Kết quả cần kiểm

- Khi 20 requests cùng Token T trong một JVM và cache dùng atomic per-key loading, test có thể assert **delegateCalls == 1** trong một successful miss flight.
- Khi 20 tokens **khác nhau**, số loader có thể lớn hơn một; cần Bulkhead và rate limiter.
- Khi AS active=false hoặc ném exception, in-flight followers không được nhận success/default principal.
- Sau timeout, in-flight state phải được giải phóng.

### 27.4. Không gộp data của tenants

Khi same client_id nhưng hai tokens thuộc Alpha/Beta, nếu cache/subject key sai, một nhóm requests có thể lấy principal tenant Alpha cho Beta. Stress test phải khẳng định isolation cả **attributes lẫn authorities**.

### 27.5. Không tắt security để qua load test

Nếu AS quá chậm, tăng cache TTL vô hạn hay cho fallback ROLE_USER là sai. Điều chỉnh capacity, bounded caching, backpressure và AS HA, vẫn fail closed khi không còn verified evidence.

## 28. Kiểm thử AS unavailable: không nhầm thiếu scope

Một token có thể **đang thực sự hợp lệ** nhưng RS không xác minh được vì AS timeout. Nếu không có verified cache còn hạn, không thể tạo authenticated principal.

### 28.1. Sự khác biệt

| Tình huống | Ý nghĩa | Hướng xử lý |
|---|---|---|
| AS active=false | Token invalid | 401 invalid_token thường phù hợp |
| AS active=true, thiếu required scope | Token valid, scope insufficient | 403 insufficient_scope |
| AS HTTP 401/403 cho RS caller | RS introspection credential/permission lỗi | Integration failure, fail closed |
| AS HTTP 429/500 | Dependency lỗi/rate-limited | Fail closed, infrastructure handling |
| AS connect/read timeout | Không có authoritative response | Fail closed, không giả principal |
| Local Bulkhead full | Không có capacity introspect | Không tự coi token invalid hoặc valid |
| Verified cache positive còn hard TTL | Có thể dùng theo policy đã phê duyệt | Re-check expiration, audience/policy |

### 28.2. Anti-pattern bắt mọi exception rồi trả 403

~~~java
try {
    return delegate.introspect(token);
} catch (RuntimeException failure) {
    throw new AccessDeniedException("No scope");
}
~~~

Sai vì AS timeout bị đánh đồng với scope thiếu. Lỗi này khiến Client tưởng cần xin thêm scope và che alarm dependency outage.

### 28.3. Bypass nghiêm trọng hơn

~~~java
catch (Exception asError) {
    return lastVerifiedPrincipalForThisSubject();
}
~~~

Một token chưa verified có thể dùng principal của token khác nếu chỉ tra theo subject. Không bao giờ làm fallback như vậy.

### 28.4. Test HTTP mapping ở đúng boundary

Nếu API muốn HTTP 503 cho authentication unavailable, phải thiết kế mapping trong Spring Security authentication path/entry point/filter phù hợp; không mặc định @ControllerAdvice xử lý exception từ Bearer filter. Test raw Authorization header với AS timeout và assert **không có side effect**.

### 28.5. Retry policy

Không retry invalid token hoặc missing scope. Với AS 429/5xx, retries cần total deadline, giới hạn attempts và backoff; nếu đã có circuit breaker/bulkhead, kiểm không tạo retry storm. Lỗi 403 scope không phải cơ sở để Client tự refresh token vô hạn.

## 29. DPoP và mTLS: scope test chưa đủ cho sender constraint

Một opaque access token có thể là **sender-constrained** theo RFC 9449 (DPoP) hoặc RFC 8705 (mTLS certificate-bound token).

### 29.1. DPoP-bound token

~~~http
GET /orders/123 HTTP/1.1
Authorization: DPoP <BOUND_OPAQUE_ACCESS_TOKEN>
DPoP: <SIGNED_PROOF_JWT>
~~~

AS introspection có thể có:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "cnf": {
    "jkt": "<JWK_THUMBPRINT>"
  }
}
~~~

Ngay cả với đủ orders:read, RS vẫn cần kiểm signature/public JWK, htm, htu, iat, jti, ath, nonce/replay và cnf.jkt binding theo profile.

### 29.2. Negative tests

- Đúng scope nhưng thiếu DPoP proof → reject.
- Proof signature invalid → reject.
- Key thumbprint không khớp cnf.jkt → reject.
- Proof htm/htu không khớp request → reject.
- Proof ath không khớp access token → reject.
- Proof jti replay → reject.
- Proof expired/outside freshness window → reject.

**Không coi sender proof failure là OAuth insufficient_scope**, vì scope của token có thể đủ.

### 29.3. mTLS-bound token

Token có metadata cnf.x5t#S256 cần kiểm certificate hash so với client TLS certificate của request. Test token có đúng scope nhưng sai certificate bị reject.

### 29.4. Cache hit không bỏ qua proof

Verified introspection cache có thể tái dùng token metadata trong TTL, nhưng phải kiểm **sender proof hiện tại**. Nếu test chỉ gọi opaqueToken() tạo principal giả, nó chưa chứng minh DPoP/mTLS middleware.

### 29.5. Không giả định Spring opaque Bearer defaults là DPoP implementation

DPoP dùng scheme và proof riêng; cần cấu hình/extension cụ thể và tests của component thực, không mặc định .oauth2ResourceServer().opaqueToken() đã làm đầy đủ RFC 9449.

## 30. Kiểm thử cấp quyền theo Client và token class

Scope cũng liên hệ với **OAuth Client registration** và **grant type**.

### 30.1. Client Credentials

Một service Client có thể được cấp scopes orders:read, nhưng không nhất thiết orders:cancel. Test AS từ chối hoặc giới hạn request xin scope ngoài allowlist.

### 30.2. Delegated user token

Token thuộc Authorization Code + PKCE flow có quyền thực tế tùy user consent, membership và Client registration. Test cùng Client nhưng hai users có grants khác nhau; không chia sẻ scope theo client_id.

### 30.3. Refresh token không phải access token

Một refresh token có thể liên quan grants/scopes, nhưng không được dùng gọi protected Resource API. Test dùng refresh token tại RS phải bị từ chối theo AS–RS token class contract.

### 30.4. ID token không là API access token

Trong OIDC, ID token xác minh thông tin authentication cho Client, không thay bearer access token cho Resource API. Đừng để RS chấp nhận ID token chỉ vì có một claim chứa scopes tương tự.

### 30.5. Scope downgraded theo user/Client policy

Một user rời nhóm quản trị hoặc Client bị giảm allowed scopes có thể vẫn sở hữu **tokens đã phát hành** tới khi revoke/exp. Test token mới theo policy mới, token cũ theo explicit revocation/freshness policy.

## 31. Kiểm thử request variations: path, method, encoding và lỗi cấu hình

Một policy GET được bảo vệ tốt nhưng các methods khác không được match có thể tạo bypass scope.

### 31.1. HTTP method matrix

| Path | GET | POST | PATCH | DELETE |
|---|---|---|---|---|
| /orders | read/list scope | write scope | Deny hoặc explicit policy | Deny |
| /orders/123 | read scope | Deny/explicit | write scope | delete scope |
| /orders/123/cancel | Deny nếu không hỗ trợ | cancel scope | Deny | Deny |
| /orders/export | export/read scopes | Deny | Deny | Deny |

Bảng là policy minh họa; API thực có thể khác. Mỗi ô phải có test allowed và denied theo contract.

### 31.2. Route precedence

GET /orders/export có thể match /orders/**. Đặt matcher đặc biệt đúng thứ tự và test token chỉ orders:read không được xuất dữ liệu khi endpoint cần thêm orders:export.

### 31.3. URL normalization

Test các biến thể encoded slash, trailing slash, doubled slash, case và path variables theo proxy/Tomcat/Spring matcher đang dùng; không giả định mọi biến thể đều được framework chuẩn hóa giống nhau.

### 31.4. API Gateway rewrite

Nếu Gateway rewrite /api/v1/orders thành /orders, test qua external route hoặc integration setup có cùng rewrite behavior; đừng chỉ test localhost route khác thực tế.

### 31.5. Actuator, internal endpoints và alternative actions

Các routes admin/export/batch thường nhạy cảm; test rằng chúng không rơi vào anyRequest().authenticated() hoặc permitAll quá rộng.

### 31.6. Exception route

Một controller action có thể có fallback/internal path không gọi method annotated @PreAuthorize. Test external entrypoint đến business operation, bao gồm asynchronous/background triggers theo threat model.

## 32. Negative testing dựa trên mutation và property-based thinking

Ngoài bộ fixtures cố định, có thể thiết kế **mutation tests** để chứng minh bộ tests bắt được bug nếu implementation vô tình yếu đi.

### 32.1. Những mutation có ý nghĩa

- Thay hasAuthority bằng authenticated.
- Thay exact equality bằng startsWith.
- Thay AND bằng OR.
- Bỏ audience check.
- Bỏ required scope của endpoint export.
- Gỡ @EnableMethodSecurity.
- Bỏ tenant filter khỏi repository.
- Cache principal theo sub thay raw-token HMAC.
- Cho active=false tạo authenticated principal.
- Bỏ hard expiration check.
- Biến AS timeout thành fallback principal.
- Bỏ sender proof khi cached token active.

Nếu một mutation nguy hiểm không làm bất kỳ test nào fail, coverage chưa đủ.

### 32.2. Property đơn điệu ở tầng scope predicate

Với một policy AND của một danh sách required scopes, thêm một **scope không liên quan** không được làm permission từ deny thành allow, trừ khi scope thêm vào chính là required scope.

~~~text
required = ["orders:read", "orders:export"]
granted = ["orders:read"]
denied

granted + ["profile:read"]
still denied
~~~

### 32.3. Test unknown scopes

Sinh ngẫu nhiên tên scope không nằm allowlist. Unknown scopes không được tự cấp internal roles. Với property-based tests, kiểm cả strings gần giống required scopes để bắt prefix matching.

### 32.4. Test order invariance và duplicates

Nếu scope contract xem grants là tập hợp, đảo thứ tự scope tokens hoặc lặp scope không thay permission decision. Nhưng malformed scope strings vẫn phải được xử lý theo profile, không biến thành scopes mới.

### 32.5. Không chỉ nhìn coverage %

Line coverage cao không đảm bảo endpoint authorization đúng. Test phải bao phủ **các đường bị cấm** và mutation fail có ý nghĩa, nhất là khi triển khai access control.

## 33. Case study 1: Bài test báo 403 nhưng nguyên nhân thật là CSRF

### 33.1. Bối cảnh

Một developer muốn kiểm tra user chỉ có scope orders:read không thể hủy order:

~~~java
mvc.perform(post("/orders/123/cancel")
    .with(opaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isForbidden());
~~~

Test xanh vì 403.

### 33.2. Vấn đề

Ứng dụng bật CSRF protection trong Spring MVC. POST request không có CSRF token có thể bị **CsrfFilter từ chối trước scope rule**. Test chỉ thấy status 403 nên không biết scope authorization hoạt động hay không.

### 33.3. Khắc phục

Khi mục tiêu test scope, thêm CSRF test token hợp lệ để request đến đúng authorization layer:

~~~java
mvc.perform(post("/orders/123/cancel")
    .with(csrf())
    .with(opaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isForbidden());
~~~

Sau đó test đối chiếu:

~~~text
Token scope orders:read + valid CSRF
    -> cancel DENY.

Token scope orders:cancel + valid CSRF
    -> cancel scope check ALLOW; domain may still deny.

Token scope orders:cancel + missing CSRF
    -> deny by CSRF if application uses CSRF protection.
~~~

### 33.4. Kiểm thêm side effect

Mock/spy business service để bảo đảm request read-only không gọi cancel. Đối với principal có cancel scope, fixture order phải cancellable để thực sự quan sát đường allowed.

### 33.5. Không tắt CSRF một cách máy móc

Với stateless Bearer API không sử dụng ambient cookie authentication, CSRF policy có thể khác. Nhưng quyết định disable CSRF phải dựa trên threat model và browser transport, không phải chỉ để test pass.

### 33.6. Bài học

**Một mã 403 đúng chưa chứng minh rule scope được thực thi**. Cần kiểm đúng denial source và tạo điều kiện nền hợp lệ cho test.

## 34. Case study 2: MockMvc opaqueToken() xanh, production thiếu authorities

### 34.1. Bối cảnh

Trong unit test, developer viết:

~~~java
mvc.perform(get("/orders/123")
    .with(opaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
~~~

Nhưng production sử dụng AS introspection response có scope dưới dạng custom field không tương thích mapper mà ứng dụng kỳ vọng; resulting principal không có SCOPE_orders:read.

### 34.2. Vì sao test vẫn xanh?

MockMvc opaqueToken helper **đã cấp SCOPE_orders:read từ trong test**, không chạy HTTP Bearer filter và không gọi AS introspection. Nó chỉ chứng minh rằng nếu principal có authority phù hợp, HTTP policy có thể pass.

### 34.3. Triệu chứng production

~~~text
AS issued Token T with granted read permission.
RS introspection client receives response.
Principal authorities end up empty or mis-mapped.
GET /orders/123 receives 403.
~~~

Đây có thể là **scope mapping/configuration bug**, không phải thiếu quyền thật ở AS.

### 34.4. Sửa bộ kiểm thử

Thêm AS HTTP stub có response:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 4102444800
}
~~~

Gọi SpringOpaqueTokenIntrospector thật và assert SCOPE_orders:read được tạo. Tiếp đó gửi raw Authorization Bearer T qua SecurityFilterChain và assert đúng response.

### 34.5. Kiểm negative mapping

- AS scope="orders:read" không được tạo SCOPE_orders:cancel.
- AS scope="" không được tạo ROLE_USER mặc định nếu policy không cho.
- AS scope sai kiểu phải xử lý theo strict AS–RS profile.
- AS active=false không được tạo principal.
- AS aud sai phải bị RS policy chặn dù scope string đúng.

### 34.6. Bài học

**Kiểm thử authorization với principal giả và kiểm thử contract introspection là hai nhiệm vụ khác nhau**. Cần cả hai để tránh production regressions.

## 35. Case study 3: Scope bị rút nhưng cache vẫn cho phép hủy order

### 35.1. Bối cảnh

RS cache verified introspection principal 15 giây. AS ban đầu trả:

~~~json
{
  "active": true,
  "scope": "orders:read orders:cancel",
  "aud": ["orders-api"],
  "exp": 4102444800
}
~~~

Sau 5 giây, AS thu hồi cancel grant hoặc revoke token theo policy.

### 35.2. Phản ứng có thể xảy ra

Nếu RS vẫn còn **positive cache entry** và risk budget cho phép 15 giây revoke lag, scope cancel đã cache có thể tiếp tục được dùng trong khoảng ngắn. Đây là trade-off đã định nghĩa, không nên bị che trong tests.

### 35.3. Một lỗi bảo mật rõ ràng

Nếu developer triển khai sliding TTL và mỗi cache hit làm tăng hạn thêm 15 giây, một hot token có thể giữ quyền cancel **vô hạn** sau khi AS thu hồi.

### 35.4. Thiết kế test

~~~text
t0:
  AS grants cancel; verified cached principal created.
  POST cancel may pass.

t5:
  AS removes cancel/revokes T.
  Test what policy permits within hard TTL.

t15:
  Hard TTL passed; invalidate/reload required.
  AS now returns scope=orders:read or active=false.

t16:
  POST cancel MUST DENY.
  No business side effects.
~~~

### 35.5. Dùng fake time

Caffeine TTL có thể dùng monotonic ticker, token exp dùng Clock, vì vậy test fixtures cần điều khiển cả hai nếu implementation cho phép. Không dùng Thread.sleep dài khiến CI flaky.

### 35.6. Nếu AS đang outage sau hard TTL

Không được gia hạn cached scopes hoặc tạo fallback principal. Một số requests có thể bị từ chối vì validation unavailable; test phải phân biệt điều đó với insufficient_scope.

### 35.7. Bài học

**Scope test phải kiểm tính đúng theo thời gian**. Cache có thể giúp availability, nhưng không cho phép giữ quyền đã thu hồi vượt hard freshness/security budget.

## 36. Ma trận kiểm thử scope đầy đủ

| Test case | Kết quả mong đợi |
|---|---|
| GET read, active valid token có orders:read | Pass HTTP scope, domain policy quyết định tiếp |
| GET read, token chỉ orders:write | 403 scope denial nếu write không bao hàm read |
| GET read, token chỉ profile:read | 403 insufficient_scope |
| POST cancel, token có orders:cancel | Pass scope; domain vẫn kiểm |
| POST cancel, token chỉ orders:read | 403 insufficient_scope |
| POST cancel, token có orders:cancel-other | 403, không prefix match |
| POST cancel, token có orders:Cancel | 403 theo case-sensitive contract |
| POST cancel, token có ROLE_ADMIN nhưng không cancel scope | 403 trừ policy mapping tường minh |
| POST cancel, token có SCOPE_orders:* | Không tự wildcard-match |
| POST cancel, token không scope | Deny |
| POST cancel, token có read + cancel | Pass scope |
| Export cần read AND export, token chỉ read | Deny |
| Export cần read AND export, token chỉ export | Deny |
| Export cần read AND export, token có cả hai | Pass scope |
| Endpoint cho phép read OR audit, token chỉ audit | Pass scope |
| Endpoint cho phép read OR audit, token profile:read | Deny |
| Token scope lặp | Không nâng quyền |
| Scope order khác nhưng same set | Same permission decision |
| AS scope string rỗng | Không tự cấp authority |
| AS không trả scope metadata | No required scope, hoặc profile-invalid theo policy |
| AS scope JSON array sai contract | Strict fail-closed/typed mapping |
| AS scope number/null | Không tạo SCOPE_ ngẫu nhiên |
| AS scope chứa comma separator | Không mặc định tách như space delimiter |
| Scope rất dài / nhiều items | Bounded parsing, no OOM |
| Scope unknown | Không tự ánh xạ ROLE_ADMIN |
| Token active=false dù có scope cancel | 401 invalid_token |
| Token revoked | 401 sau khi freshness budget/invalidation có hiệu lực |
| Token expired tại now >= exp | Reject; không được pass vì scope |
| Token wrong audience dù đủ scope | Reject as token unusable for resource |
| Refresh token chứa scope cancel | Không chấp nhận tại Resource API |
| ID token chứa scope claim | Không dùng như access token |
| Token không có Authorization header | 401 Bearer challenge |
| Bearer credential malformed | invalid_request handling theo RFC 6750 |
| AS HTTP 401 vì RS caller secret sai | Integration failure, không Client 403 |
| AS HTTP 403 vì RS caller bị cấm | Không coi end-user thiếu scope |
| AS HTTP 429/500 | Dependency unavailable, no principal |
| AS TLS failure | Không nhận metadata giả |
| AS timeout | Fail closed, không 403 scope giả |
| AS returns active=true nhưng aud sai | RS policy reject |
| Token đúng scope nhưng tenant sai | Deny domain 403/404 |
| Token đúng tenant nhưng order thuộc tenant khác | Tenant-filtered lookup deny |
| Token đúng scope/tenant nhưng owner sai | Domain deny |
| Token đúng scope nhưng business state không cho cancel | Operation denied/conflict theo contract |
| @PreAuthorize chưa bật | Integration tests phát hiện authorization bypass |
| Method self-invocation bỏ qua proxy | Integration/security test phát hiện |
| GET /orders/export bị /orders/** che matcher | Test phát hiện thiếu orders:export |
| PATCH/DELETE không có rule | Default deny / explicit policy |
| POST thiếu CSRF trong app CSRF-on | Biết rõ denial source, không coi scope test |
| POST có valid CSRF và thiếu scope | Scope guard deny |
| MockMvc opaqueToken() helper | Chỉ chứng minh logic authorization với principal giả |
| Raw Authorization header | Đi qua Bearer filter và test introspector |
| HTTP AS stub active read | SCOPE_orders:read được tạo từ wire response |
| HTTP AS stub scope read, not cancel | Không tạo SCOPE_orders:cancel |
| Same Client, two tokens different scopes | Không chia sẻ principal sai |
| Same user, two tokens different scopes | Không cache theo sub |
| Two tenants same scope name | Không chia sẻ tenant authorization |
| Same client ID in different AS namespaces | Không gộp issuer context |
| Token scope canceled grant, cache còn TTL | Theo revocation lag budget |
| Token scope canceled grant, cache quá hard TTL | Deny sau fresh validation |
| AS outage, cache quá hard TTL | Fail closed |
| Cache hit sender-constrained token | Vẫn kiểm DPoP/mTLS proof |
| DPoP proof sai/jti replay | Reject sender proof |
| mTLS certificate không match cnf | Reject |
| Concurrency same hot token | Một loader per key nếu single-flight |
| Many different fake tokens | Bulkhead/rate limiter giới hạn AS |
| 403 insufficient_scope | No controller/business state mutation |
| Domain 403/404 | Không tiết lộ object của user/tenant khác |
| 403 body/challenge mâu thuẫn | Test fail |
| Client auto-refresh vô hạn trên 403 | Test retry-loop phát hiện |
| Logs có raw token/Client secret | Test security fail |
| Spring Security chain chọn sai introspector | Test raw-header phát hiện |
| Gateway path rewrite khác localhost | E2E routing test phát hiện |
| CSRF/CORS/WAF 403 | Không nhầm lỗi scope trong telemetry |

### 36.1. Phân nhóm suites theo mục tiêu

~~~text
Unit:
  Exact-match, AND/OR, absent/malformed scopes,
  own vs other scope, role mapping and domain policy.

Spring MVC:
  MockMvc scope authorities, csrf() when applicable,
  method security, 401/403/404 error mapping.

Authentication pipeline:
  Real Bearer Authorization header, custom introspector bean,
  unknown token and AS active=false.

AS contract:
  HTTP POST introspection, granted scope parsing,
  client auth, audience/expiration/token class,
  malformed responses and timeout.

Resilience + security:
  Cache TTL/revocation, concurrent same-token requests,
  multi-AS/tenant isolation, DPoP/mTLS, AS outage.
~~~

### 36.2. Điều kiện quan trọng cho test 403

Trong thiếu-scope test, tạo **token đúng mọi điều kiện khác** (active, exp, aud, tenant, body/CSRF, object fixture). Như vậy test fail nếu thiếu scope guard, thay vì luôn được 403 vì một nguyên nhân khác.

### 36.3. Kiểm không có side effect

Với endpoint thay đổi dữ liệu, test denied request không gọi repository save, không ghi DB, không gửi message/event/payment, và không trả data nhạy cảm. Security status alone không đủ.

## 37. Checklist xây bộ kiểm thử scope có chất lượng

### 37.1. Scope contract và AS issuance

- [ ] Có bảng required scopes cho từng HTTP method/route.
- [ ] AS Client registration/allowed scopes có contract rõ.
- [ ] Phân biệt requested scopes và granted scopes.
- [ ] Test Client xin scope ngoài allowlist bị từ chối/giới hạn.
- [ ] Test Client Credentials và user-delegated profiles riêng.
- [ ] Scope trong RFC 7662 response được kiểm đúng JSON type.
- [ ] Unknown/duplicate/empty scope được xử lý rõ.
- [ ] Không tự cấp ROLE_ADMIN từ scope string lạ.
- [ ] Access token class được kiểm; refresh/ID token không dùng tại RS.

### 37.2. Authentication và Resource Server

- [ ] OpaqueTokenIntrospector được cấu hình với trusted AS.
- [ ] RS introspection caller credential/TLS được kiểm.
- [ ] active=false không tạo principal.
- [ ] Audience/exp được kiểm theo AS–RS contract.
- [ ] Token expired/revoked đi nhánh invalid token, không thiếu scope.
- [ ] Wrong audience không được authorize.
- [ ] AS 401/403 caller error không bị relay sai sang Client.
- [ ] AS outage không tạo fallback authenticated principal.
- [ ] Verified cache TTL không vượt exp/revocation budget.
- [ ] Cached scopes không tồn tại vô hạn theo sliding TTL.

### 37.3. HTTP và method scope policies

- [ ] Dùng exact SCOPE_ matching, không prefix/substring.
- [ ] AND/OR được test bằng đủ combinations.
- [ ] Roles/permissions tách khỏi OAuth scopes có policy mapping.
- [ ] GET/POST/PUT/PATCH/DELETE paths được kiểm đầy đủ.
- [ ] Route matcher ordering rõ; export/admin không bị rule tổng quát che.
- [ ] Có deny-by-default cho routes chưa khai báo.
- [ ] Method security được bật nếu dùng @PreAuthorize.
- [ ] Tests gọi proxy Spring-managed thay new service trực tiếp.
- [ ] Tenant/object authorization được kiểm sau scope.
- [ ] Denied write không gây business side effects.

### 37.4. MockMvc và AS integration

- [ ] Có unit tests cho exact match, missing và near-match scopes.
- [ ] MockMvc opaqueToken helper chỉ dùng cho authorization layer.
- [ ] Test POST có csrf() khi app bật CSRF và mục tiêu là scope.
- [ ] Có test riêng cho CSRF denial khi phù hợp threat model.
- [ ] Có raw Authorization header tests qua filter chain.
- [ ] Có AS HTTP stub kiểm space-delimited scope conversion.
- [ ] SpringOpaqueTokenIntrospector/mapper đúng version/BOM.
- [ ] Test positive và negative 401 vs 403 vs 404 semantics.
- [ ] Test duplicate/no scopes/wrong JSON types.
- [ ] Multi SecurityFilterChains không chọn sai bean hoặc route.
- [ ] API Gateway/CORS/WAF errors có test đúng layer.

### 37.5. Cache, resilience và observability

- [ ] Test two tokens same subject but different scopes.
- [ ] Test shared Client across tenants không bleed authorities.
- [ ] Test cache key token fingerprint + trust context.
- [ ] Test policy mapping version changes/invalidation.
- [ ] Test revocation lag trong và sau hard TTL.
- [ ] Test AS timeout/5xx và no fallback principal.
- [ ] Test concurrent same-token introspection nếu có single-flight.
- [ ] Test unique-token flooding và Bulkhead.
- [ ] Test DPoP/mTLS proof trên cache hit nếu profile áp dụng.
- [ ] No raw tokens/secrets trong test logs, metrics và exception body.
- [ ] CI chạy security regression suite khi đổi scopes/routes.
- [ ] Có runbook xử lý 403 spike và quyền không đúng.

## 38. Bài tập và câu hỏi tự kiểm tra

### 38.1. Câu hỏi kiến thức

1. Scope trong OAuth 2.0 là gì, khác role và object permission thế nào?
2. Một opaque access token được Resource Server xác minh scope qua cơ chế nào?
3. RFC 7662 có bắt buộc mọi introspection response có scope không?
4. Requested scope tại token endpoint có đồng nghĩa granted scope không?
5. Spring Security thường chuyển scope orders:read thành authority gì?
6. Vì sao dùng startsWith cho scopes có thể gây privilege escalation?
7. Nếu endpoint cần read AND export, hasAnyAuthority có phù hợp không?
8. Scope orders:cancel-other có khớp orders:cancel không?
9. Token active=true nhưng thiếu scope cancel nên thường trả status gì?
10. Token active=false nhưng chứa scope cancel nên trả status gì?
11. AS timeout có phải insufficient_scope không?
12. AS introspection HTTP 403 cho RS caller nghĩa là gì?
13. Vì sao một test status 403 có thể pass sai khi CSRF bật?
14. MockMvc opaqueToken() có gọi real AS không?
15. Raw Authorization header test kiểm được điều gì khác?
16. AS HTTP stub giúp kiểm scope conversion như thế nào?
17. Vì sao default Spring introspector chưa chắc enforce custom audience policy?
18. Khi AS scope missing hoặc wrong JSON type, cần test gì?
19. Scope đúng có cho phép đọc data tenant khác không?
20. Vì sao cần kiểm domain side effects sau denied request?
21. Cache theo sub/client_id khiến scope test có rủi ro gì?
22. Scope downgrade và revoke ảnh hưởng cached principal ra sao?
23. Vì sao hard TTL quan trọng hơn sliding expiration?
24. DPoP proof sai nhưng scope đủ thì kết quả thế nào?
25. Test route precedence có thể phát hiện bug gì?
26. @PreAuthorize self-invocation có ảnh hưởng gì?
27. Property-based tests có thể phát hiện lỗi prefix matching thế nào?
28. Vì sao 100% line coverage không chứng minh scope authorization an toàn?
29. Client có nên auto-refresh token vô hạn khi bị 403 không?
30. Test nào chứng minh AS caller credentials được bảo vệ?
31. Cache hit có được bỏ qua sender proof validation không?
32. Các loại token nào không nên được dùng ở Resource API?
33. Tại sao expected error reason quan trọng hơn chỉ status code?
34. Nếu AS đang trả active=true với old scope sau policy change, cần sửa ở layer nào?
35. Khi nào một AS HTTP stub test vẫn chưa đủ để kết luận production secure?

### 38.2. Bài tập 1 — ma trận AND/OR

Một endpoint GET /orders/export cần cả orders:read và orders:export. Một endpoint GET /orders/audit chấp nhận orders:audit **hoặc** orders:read.

Viết ít nhất 8 test cases với scopes rỗng, chỉ read, chỉ export, chỉ audit, cả read+export, cả audit+export, unknown scope và near-match. Với mỗi case xác định **HTTP scope check pass/deny**, không tự suy domain authorization đã pass.

### 38.3. Bài tập 2 — tìm test false positive

~~~java
mvc.perform(post("/orders/123/cancel")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isForbidden());
~~~

Giả sử CSRF đang bật. Hãy chứng minh test có thể pass do CSRF thay vì scope, sửa test bằng CSRF setup phù hợp, thêm một positive control có SCOPE_orders:cancel và kiểm business service không chạy ở negative case.

### 38.4. Bài tập 3 — raw-header test với AS stub

Thiết kế mock AS cho các tokens:

~~~text
T1 active=true, scope=orders:read, aud=orders-api.
T2 active=true, scope=orders:cancel, aud=orders-api.
T3 active=false.
T4 active=true, scope=orders:cancel, aud=payments-api.
T5 AS timeout.
~~~

Gửi raw Authorization headers qua Spring SecurityFilterChain. Khẳng định T1 POST cancel 403 scope, T2 POST cancel pass scope và domain check, T3 401 invalid_token, T4 không thể dùng ở orders-api, T5 fail closed không tạo principal.

### 38.5. Bài tập 4 — test scope revocation

AS ban đầu cho Token T scope cancel; RS cache 6 giây. AS thu hồi cancel lúc t=2s.

Hãy xây timeline, tách expected behavior trước hard TTL (theo policy) và sau hard TTL (phải fresh verify), test không sliding expiration và không fallback principal nếu AS unavailable.

### 38.6. Bài tập 5 — kiểm endpoint đa tenant

Một token user-42 thuộc tenant alpha có orders:read; Order 987 thuộc beta. Viết MockMvc/Repository tests chứng minh GET /tenants/beta/orders/987 trả 403 hoặc 404 theo concealment policy, không rò data và không được biến thành lỗi thiếu scope giả.

**Ghi nhớ:** **Kiểm thử scope cho opaque token phải kiểm hai điều khác nhau: AS đã cấp đúng quyền gì và RS đã thực thi quyền đó đúng ở đâu.** Unit tests xác nhận exact match, AND/OR; MockMvc opaqueToken() kiểm HTTP/method authorization với principal giả; raw Authorization header và AS HTTP stub xác nhận filter/introspection và mapping SCOPE_ authorities. Token **active=true** có thể vẫn bị **403 insufficient_scope**, trong khi token inactive/expired/revoked thường thuộc **401 invalid_token** và AS outage là **validation unavailable**. Đúng scope vẫn chưa đủ nếu audience, tenant, ownership hoặc sender proof sai. Bộ tests tốt bao phủ negative paths, caching/revocation theo thời gian, no-side-effects và route/method security, không chỉ assert status code.

## Tài liệu và tiêu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth scopes, access tokens, Client registrations và grants.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active, scope metadata và caller authorization.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer scheme, invalid_token và insufficient_scope.
- [RFC 6750 §3.1 — Error Codes](https://www.rfc-editor.org/rfc/rfc6750#section-3.1): 400/401/403 token error semantics.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoke token và revoke grants.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): target resource và audience restriction.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): proof of possession, replay và sender constraint.
- [RFC 8705 — OAuth 2.0 Mutual-TLS and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): client auth/mTLS token binding.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): security best practices.
- [Spring Security — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection and authority mapping.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): contract introspect(String).
- [Spring Security — SpringOpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html): implementation of remote introspection.
- [Spring Security — MockMvc OAuth2 Tests](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): opaqueToken() test helper.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): @PreAuthorize và @EnableMethodSecurity.
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/): unit/parameterized tests.
- [OkHttp MockWebServer](https://square.github.io/okhttp/): mock HTTP test infrastructure; API phụ thuộc version.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): Broken Object Level Authorization (BOLA) và access control.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny by default, least privilege và object authorization.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/): security testing approaches.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): không log credentials.

**Lưu ý phiên bản và phạm vi:** Các ví dụ Java/Spring Security/JUnit/OkHttp mô tả cách kiểm thử cho stack hiện đại, không khẳng định tất cả constructor, builder và test annotations giống nhau giữa mọi Spring Boot/Spring Security versions. Cần đối chiếu project BOM/Javadoc, wiring thật của Resource Server, AS-specific introspection schema, HTTP error contract và domain permission policy. Bài Knowledge này được viết ở **STEP 4**; Content QA/refactor chuyên môn thuộc STEP 6, không thực hiện trong phạm vi Worker.
