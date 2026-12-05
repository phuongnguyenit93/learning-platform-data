# Không kiểm tra audience: lỗi phân quyền nghiêm trọng với opaque access token

Một opaque access token có thể đang hoạt động, chưa hết hạn và được Authorization Server (AS) xác nhận là hợp lệ, nhưng vẫn **không được phép dùng tại Resource Server (RS) hiện tại**. Nếu Orders API chỉ kiểm tra kết quả introspection có active=true mà không xác minh token được cấp cho Orders API, một token dành cho Billing, Inventory hoặc service khác có thể bị chấp nhận nhầm.

Đây là anti-pattern **không kiểm tra audience**. Nó tạo ra rủi ro confused deputy và cross-resource token substitution: credential được cấp cho một resource server bị mang sang resource server khác, nơi có thể có dữ liệu và quyền khác. Trong hệ thống nhiều service, lỗi này thường bị che bởi việc mọi service dùng chung AS, cùng introspection endpoint hoặc cùng client authentication.

Bài **“Không kiểm tra audience”** thuộc chương **Anti-pattern token** của mô-đun **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Bài giải thích audience là gì, vì sao active=true không tự thay thế resource binding, cách đọc metadata introspection, thiết kế audience allowlist, xử lý multi-audience/missing audience, cấu hình Spring Security, kiểm soát gateway và downstream services, cache/revocation, migration, kiểm thử và runbook khắc phục.

**Nguyên tắc cốt lõi:** một token chỉ được dùng tại resource server mà AS đã ràng buộc token đó tới, theo contract đáng tin cậy giữa AS và RS. RS phải xác minh audience/resource sau introspection hoặc dựa trên cơ chế resource-specific tương đương đã được AS contract xác định và kiểm thử. Không có bằng chứng resource binding thì không được suy đoán rằng token dành cho mình.

## 1. Audience là gì?

### 1.1. Audience xác định bên nhận token

Trong access token, audience biểu thị resource server hoặc nhóm resource servers mà token được cấp để sử dụng.

~~~text
Orders API:
  https://api.example.com/orders

Billing API:
  https://api.example.com/billing

Inventory API:
  https://api.example.com/inventory
~~~

Nếu token chỉ dành cho Orders API, Billing API không nên chấp nhận token đó chỉ vì AS nói token đang active.

Audience trả lời: **“Credential này được phát hành cho resource nào?”**

Scope trả lời: **“Credential này được cấp những quyền nào trong resource đó?”**

Hai câu hỏi khác nhau và cần được kiểm tra riêng.

### 1.2. Ví dụ token cùng scope nhưng khác audience

Giả sử hai introspection responses:

~~~json
{
  "active": true,
  "scope": "read",
  "aud": "https://api.example.com/orders"
}
~~~

~~~json
{
  "active": true,
  "scope": "read",
  "aud": "https://api.example.com/billing"
}
~~~

Cả hai có scope tên read, nhưng token thứ nhất dành cho Orders và token thứ hai dành cho Billing. Nếu Billing API chấp nhận token Orders chỉ vì active=true và có read, resource isolation đã bị phá vỡ.

Scope names cũng nên được thiết kế theo resource context, ví dụ orders.read và billing.read, nhưng scope naming không thay thế audience validation.

### 1.3. Audience không phải identity

Audience không trả lời ai là người dùng. Những metadata fields thường có vai trò khác nhau:

| Metadata | Ý nghĩa | Không được nhầm thành |
| --- | --- | --- |
| sub | Subject/principal theo AS contract | Resource recipient |
| client_id | OAuth client đã yêu cầu/có liên quan token | Audience |
| iss | Authorization Server/issuer | Audience |
| aud | Intended resource recipient(s) | Role hoặc scope |
| scope | OAuth grants được cấp | Audience |
| azp | Authorized party trong profile có dùng | Audience |
| exp | Thời điểm hết hạn | Audience |
| jti | Token identifier nếu có | Raw bearer token |

Một client có thể xin token cho Orders, Billing hoặc nhiều resource theo policy. client_id không chứng minh token được cấp cho API nào.

### 1.4. Audience và tenant là hai chiều khác nhau

Audience thường xác định **resource server/API**. Tenant xác định **phạm vi dữ liệu hoặc tổ chức** bên trong resource đó.

Ví dụ token dành cho Orders API vẫn có thể chỉ thuộc tenant Alpha. Orders API cần kiểm tra cả audience lẫn tenant/object ACL. Không dùng audience=orders-api để thay tenant isolation.

## 2. RFC 7662 và giới hạn của active

### 2.1. Introspection trả trạng thái token

RFC 7662 định nghĩa Token Introspection. Resource Server gửi một token đến protected introspection endpoint và nhận JSON metadata. Trường active là Boolean cho biết AS xem token có đang active hay không.

Request minh họa:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <SYNTHETIC_RS_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_SYNTHETIC_TOKEN&token_type_hint=access_token
~~~

Response có thể gồm:

~~~json
{
  "active": true,
  "sub": "synthetic-user-42",
  "client_id": "orders-web",
  "scope": "orders.read",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example",
  "exp": 1893456000
}
~~~

Đây là ví dụ minh họa; RFC 7662 cho phép nhiều metadata fields là optional. AS implementation và AS–RS contract quyết định claims nào được trả về và semantics cụ thể.

### 2.2. active=true không tự chứng minh đúng audience

active xác nhận trạng thái token theo quyết định của AS. AS có thể triển khai resource-aware introspection và chỉ trả active=true khi token hợp lệ với RS caller. Tuy nhiên, không được tự giả định mọi AS đều làm điều đó hoặc mọi deployment đều ràng buộc active với audience của từng RS.

Cần xác nhận một trong hai mô hình:

1. **Explicit audience metadata:** introspection response trả aud/resource và RS kiểm tra giá trị expected.
2. **Resource-specific introspection contract:** AS xác thực caller/resource context và bảo đảm active chỉ true khi token được cấp cho resource đó; contract, configuration và negative tests chứng minh điều này.

Nếu không có aud và cũng không có resource-specific guarantee được xác nhận, RS không có bằng chứng rằng token dành cho mình.

### 2.3. RFC 7662 không bắt buộc mọi response có aud

Trường aud trong introspection response là metadata tùy chọn. Một RS không thể kết luận rằng mọi AS sẽ luôn trả aud.

Nếu API cần audience validation, AS–RS contract phải bảo đảm metadata/resource binding có thể kiểm chứng. Khi trường aud bị thiếu mà policy yêu cầu nó, RS phải từ chối/fail closed hoặc dùng cơ chế resource-specific khác đã được thiết kế và kiểm thử. Không mặc định missing audience là wildcard.

### 2.4. Không nhầm HTTP 200 với token active

Các response khác nhau:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": true, "aud": "https://api.example.com/billing"}
~~~

Cả hai đều là HTTP 200. Response thứ nhất nói token inactive. Response thứ hai nói token active theo AS, nhưng Orders API vẫn phải từ chối nếu expected audience là Orders.

HTTP status của introspection, active state và resource authorization là ba lớp khác nhau.

## 3. Anti-pattern: chỉ kiểm tra active=true

### 3.1. Code sai

~~~java
// Pseudocode only: the application must also validate audience/resource binding.
OAuth2AuthenticatedPrincipal principal = introspector.introspect(token);

if (Boolean.TRUE.equals(principal.getAttribute("active"))) {
    return authenticate(principal);
}
throw invalidToken();
~~~

Đoạn code trên bỏ qua resource binding. Nó có thể chấp nhận token dành cho một API khác.

Một biến thể còn nguy hiểm hơn:

~~~java
if (introspectionHttpResponse.statusCode().is2xxSuccessful()) {
    allowRequest();
}
~~~

HTTP 2xx chỉ là kết quả HTTP call. RS vẫn phải parse response, yêu cầu active là Boolean true và validate các điều kiện token/policy.

### 3.2. Vì sao lỗi dễ bị bỏ sót?

- Dev/test chỉ dùng một AS và một API, mọi token đều có cùng audience.
- Mọi service dùng chung client registration hoặc shared introspection credentials.
- Gateway đã xác thực token nhưng downstream RS giả định gateway luôn kiểm tra audience.
- Test fixtures chỉ có một giá trị aud.
- Spring Security tạo principal và scope authorities, khiến team tưởng mọi claims đã được validate.
- Dashboard chỉ đếm active/inactive mà không phân loại audience mismatch.
- Cache key không chứa resource identity nên metadata của API này bị dùng ở API khác.
- Migration từ JWT sang opaque giữ nguyên authority mapper nhưng quên thêm audience validator.

### 3.3. Hậu quả

- Token của Billing được dùng tại Orders.
- Token của môi trường staging bị chấp nhận tại production nếu issuer/trust config không tách rõ.
- Gateway token được dùng trực tiếp tại downstream service ngoài intended audience.
- Service có quyền rộng trở thành confused deputy cho token cấp hẹp hơn.
- Cache entry active của resource A bị reuse tại resource B.
- Scope trùng tên như read hoặc admin gây cross-service privilege confusion.
- Incident khó điều tra vì AS logs vẫn cho thấy token active.

## 4. Threat model: confused deputy và cross-resource substitution

### 4.1. Confused deputy

Một client lấy token dành cho Billing API, rồi gửi token đó tới Orders API. Orders API tin AS active=true và thực hiện thao tác bằng authority mapping của chính Orders API.

Nếu token metadata không bị ràng buộc resource, Orders có thể trở thành deputy thực hiện quyền mà client không được cấp cho Orders.

### 4.2. Cross-resource token substitution

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant B as Billing API
    participant O as Orders API

    C->>AS: Request token for Billing resource
    AS-->>C: Opaque token T, audience=Billing
    C->>O: Authorization: Bearer T
    O->>AS: Introspect T
    AS-->>O: active=true, aud=Billing
    Note over O: Expected audience is Orders
    O-->>C: Reject token for this resource
~~~

Nếu Orders bỏ bước cuối và chỉ kiểm tra active, request có thể được cho phép sai.

### 4.3. Shared Authorization Server không có nghĩa shared audience

Một AS có thể phát hành token cho hàng chục APIs. Việc tất cả APIs tin cùng issuer chỉ chứng minh nguồn phát hành nằm trong trust domain. Nó không làm mọi token có thể dùng ở mọi API.

### 4.4. Shared client ID không có nghĩa shared resource grant

Một client registration có thể được phép xin nhiều resource-specific tokens. client_id chỉ định client, không chứng minh từng token có intended recipient nào.

### 4.5. Gateway token không mặc nhiên là downstream token

Nếu gateway nhận token dành cho gateway, không tự forward token đó đến Orders, Billing và Inventory. Downstream service cần token có audience phù hợp, thường được cấp qua token exchange/delegation hoặc một kiến trúc delegation được phê duyệt.

## 5. Audience, scope, issuer, client và tenant

### 5.1. Phân biệt năm kiểm tra

| Kiểm tra | Mục đích | Ví dụ |
| --- | --- | --- |
| Issuer | Tin đúng AS | as-primary |
| Audience | Token dành cho RS này | orders-api |
| Scope | Token có coarse-grained grant | orders.read |
| Tenant | Principal thuộc tenant nào | tenant-alpha |
| Object ACL | Principal có quyền với object cụ thể | order-17 |

Các điều kiện này bổ sung cho nhau. Không thay một điều kiện bằng điều kiện khác.

### 5.2. Scope không sửa được audience mismatch

Token Billing có scope billing.read và audience Billing. Orders API không được chấp nhận nó chỉ vì route yêu cầu một scope tên read, hoặc vì mapper tạo authority chung READ.

Thiết kế scope names có namespace theo resource giúp giảm nhầm lẫn, nhưng RS vẫn cần audience/resource check.

### 5.3. Issuer không thay audience

Issuer xác định AS đã phát hành token. Một issuer có thể phát token cho nhiều resource servers. Token có đúng issuer nhưng sai audience vẫn phải bị từ chối.

### 5.4. client_id không thay audience

Client có thể là orders-web nhưng token được cấp cho Billing theo flow khác, hoặc một client backend xin token cho nhiều services. Không dùng client_id làm audience fallback.

### 5.5. Tenant không thay audience

Audience Orders không cho biết token có thể truy cập tenant Alpha hay Beta. Sau audience check, RS phải xác định tenant từ verified principal/context và kiểm tra object access.

### 5.6. ID token không phải access token

OIDC ID token được phát hành để client nhận thông tin authentication của user theo OIDC contract. Không dùng ID token làm Bearer access token tới API chỉ vì nó có aud trùng client ID hoặc có chữ ký hợp lệ. RS cần access token được phát hành cho resource của nó.

## 6. Audience trong introspection response

### 6.1. Kiểu dữ liệu có thể gặp

RFC 7662 định nghĩa aud là optional audience metadata; giá trị có thể là một string hoặc array of strings theo response contract.

Một audience:

~~~json
{
  "active": true,
  "aud": "https://api.example.com/orders"
}
~~~

Nhiều audiences:

~~~json
{
  "active": true,
  "aud": [
    "https://api.example.com/orders",
    "https://api.example.com/exports"
  ]
}
~~~

RS cần xử lý đúng kiểu dữ liệu theo contract. Không cast mù sang String hoặc lấy phần tử đầu tiên.

### 6.2. String không phải array

Nếu parser chỉ hỗ trợ String, một AS chuyển từ một audience sang array có thể khiến validator lỗi hoặc bỏ qua. Ngược lại, nếu code ép mọi object thành string, array có thể trở thành biểu diễn văn bản không thể so sánh chính xác.

### 6.3. Reject malformed values

Các trường hợp cần fail closed khi audience bắt buộc:

- Missing/null.
- Empty string.
- Empty array.
- Array chứa phần tử không phải string.
- Object/number/Boolean.
- Value không thuộc allowlist.
- Response schema không đúng contract.

Không tự biến malformed value thành empty allowlist hoặc wildcard.

### 6.4. Audience metadata là data từ trusted AS

Chỉ tin response từ AS endpoint đã được cấu hình và xác thực TLS/caller authentication. Không tin field aud do client gửi trong request, header, query parameter hoặc body.

### 6.5. Không dereference audience URI

Audience URI thường là identifier. Không gọi HTTP GET đến giá trị aud để “xác minh API tồn tại”; điều đó có thể tạo SSRF hoặc network side effect. So sánh với resource identifier đã cấu hình.

## 7. Exact matching và allowlist

### 7.1. Dùng expected audience cố định theo RS

Ví dụ Orders API cấu hình resource identifier:

~~~text
EXPECTED_AUDIENCE=https://api.example.com/orders
~~~

RS so sánh với giá trị do deployment/configuration quản lý, không lấy từ Host header, Forwarded header, URL query hay client-supplied tenant.

### 7.2. Không dùng substring matching

Sai:

~~~java
audience.contains("orders")
~~~

Sai:

~~~java
audience.endsWith("example.com")
~~~

Sai:

~~~java
audience.startsWith("https://api.example.com")
~~~

Các cách này có thể chấp nhận giá trị gần giống, path không đúng, host lạ hoặc identifier do attacker kiểm soát.

Đúng: so sánh exact identifier theo contract đã thống nhất với AS. Nếu cần URI normalization, định nghĩa canonicalization ở cả issuer và resource server; không tự bỏ path, query, port, trailing slash hoặc thay case tùy tiện.

### 7.3. URI strings và canonicalization

Các giá trị sau có thể khác nhau theo contract:

~~~text
https://api.example.com/orders
https://api.example.com/orders/
https://api.example.com/orders-v2
https://api.example.com:8443/orders
~~~

Không tự coi chúng là tương đương. Hostname URI có quy tắc chuẩn hóa riêng, nhưng resource identifier còn có path/version semantics do AS và RS thống nhất. Hãy dùng một canonical identifier cố định, versioned, có owner.

### 7.4. Không dùng wildcard mặc định

Một allowlist như *.example.com có thể chấp nhận audience ngoài intended APIs hoặc environment. Chỉ dùng pattern nếu protocol/AS contract định nghĩa rõ, parser an toàn và security review chấp thuận. Default nên là explicit identifiers.

### 7.5. Multi-audience phải là quyết định kiến trúc

RFC cho phép nhiều audience. Điều đó không có nghĩa mọi RS phải chấp nhận mọi token multi-audience. Chọn một policy rõ:

- Single-resource token: aud phải đúng một expected identifier.
- Multi-resource token: expected audience phải hiện diện và danh sách được giới hạn bởi approved policy.
- Prohibited multi-audience: reject nếu có thêm recipient ngoài expected set.

Không tự chọn policy rộng nhất vì tiện cho clients.

## 8. RFC 8707 Resource Indicators

### 8.1. Resource parameter

RFC 8707 định nghĩa Resource Indicators for OAuth 2.0. Client có thể chỉ ra resource mà access token được yêu cầu cho, qua resource parameter trong authorization/token request theo flow được hỗ trợ.

Ví dụ minh họa:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=orders.read&
resource=https%3A%2F%2Fapi.example.com%2Forders
~~~

Đây là ví dụ schematic; flow, client authentication, parameter support và policy phụ thuộc AS. Không phải mọi AS đều hỗ trợ RFC 8707 chỉ vì nó hỗ trợ OAuth 2.0.

### 8.2. Resource request không thay RS validation

Client yêu cầu resource=Orders không tự chứng minh AS đã phát token đúng audience. AS phải enforce policy, và RS vẫn cần kiểm tra metadata/resource-specific introspection guarantee.

### 8.3. Không cho client tự chọn arbitrary resource

AS phải kiểm tra client có quyền yêu cầu resource đó hay không. Không để request resource parameter thành cơ chế SSRF, dynamic issuer routing hoặc quyền chọn bất kỳ internal API nào.

### 8.4. Token exchange cho downstream APIs

Khi service A cần gọi service B, token exchange theo RFC 8693 có thể tạo token mới với audience/resource và scopes phù hợp cho B. Đó là delegated token issuance, không phải đổi aud của token cũ ở client hoặc forward credential rộng.

### 8.5. Resource identifiers nên ổn định

Chọn identifier có owner, environment và versioning policy rõ. Không để dev/staging/prod dùng lẫn audience chỉ vì chung domain hoặc shared AS.

## 9. Spring Security Servlet: enforce audience sau introspection

### 9.1. Default opaque token support không tự hoàn tất mọi policy

Spring Security Resource Server hỗ trợ opaque token introspection và tạo authenticated principal/authorities. Default scope mapping thường tạo authorities có prefix SCOPE_. Nhưng application phải xác định và kiểm thử audience/resource policy của mình; không giả định mọi business-specific audience check tự được thực hiện chỉ vì bật opaqueToken().

### 9.2. Security filter chain

~~~java
@Configuration
@EnableMethodSecurity
public class OrdersResourceServerSecurity {

    @Bean
    SecurityFilterChain api(
            HttpSecurity http,
            OpaqueTokenIntrospector audienceCheckedIntrospector)
            throws Exception {

        return http
            .sessionManagement(sm ->
                sm.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque ->
                    opaque.introspector(audienceCheckedIntrospector)))
            .build();
    }
}
~~~

Đây là wiring sketch; bean audienceCheckedIntrospector phải là decorator quanh trusted AS introspector được cấu hình đúng. Không inject một bean OpaqueTokenIntrospector vào chính nó gây circular dependency. Đặt bean names/qualifiers rõ theo Spring version.

### 9.3. Audience-checking decorator

~~~java
import java.util.Collection;
import java.util.HashSet;
import java.util.Set;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2ErrorCodes;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceCheckingOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;
    private final Set<String> allowedAudiences;
    private final boolean allowAdditionalAudiences;

    public AudienceCheckingOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedAudience,
            Set<String> allowedAudiences,
            boolean allowAdditionalAudiences) {
        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
        this.allowedAudiences = Set.copyOf(allowedAudiences);
        this.allowAdditionalAudiences = allowAdditionalAudiences;
        if (!this.allowedAudiences.contains(expectedAudience)) {
            throw new IllegalArgumentException(
                "Expected audience must be in the configured allowlist"
            );
        }
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal =
            this.delegate.introspect(token);

        Object aud = principal.getAttribute("aud");
        Set<String> audiences = parseAudiences(aud);

        boolean containsExpected =
            audiences.contains(this.expectedAudience);

        boolean allAudiencesApproved =
            this.allowedAudiences.containsAll(audiences);
        boolean accepted = containsExpected
            && allAudiencesApproved
            && (this.allowAdditionalAudiences || audiences.size() == 1);

        if (!accepted) {
            throw new OAuth2AuthenticationException(
                new OAuth2Error(
                    OAuth2ErrorCodes.INVALID_TOKEN,
                    "Token is not intended for this resource server",
                    null
                )
            );
        }

        return principal;
    }

    private Set<String> parseAudiences(Object aud) {
        Set<String> result = new HashSet<>();

        if (aud instanceof String value) {
            if (!value.isBlank()) {
                result.add(value);
            }
            return result;
        }

        if (aud instanceof Collection<?> values) {
            for (Object value : values) {
                if (!(value instanceof String audience)
                        || audience.isBlank()) {
                    return Set.of();
                }
                result.add(audience);
            }
            return result;
        }

        return Set.of();
    }
}
~~~

Đoạn code minh họa Java/Spring Security hiện đại. Kiểm tra imports/constructor/API theo version dự án. Nếu AS contract trả aud dưới schema khác, viết adapter riêng và reject unknown types. Không tự chuyển client_id, iss hoặc scope thành audience.

### 9.4. Cấu hình allowAdditionalAudiences

- false: chỉ chấp nhận đúng một audience expected.
- true: chấp nhận nếu expected audience có trong danh sách và mọi audience khác cũng thuộc allowlist đã cấu hình.

Giá trị mặc định nên là strict. Chỉ bật multi-audience khi có use case, scope isolation, downstream model và security approval rõ ràng.

### 9.5. Audience mismatch và HTTP status

Wrong audience thường được xem là invalid token đối với resource server hiện tại, vì credential không dành cho resource đó. Spring Resource Server có thể map authentication failure thành 401 invalid_token. Insufficient scope là trường hợp token đã authenticated/audience hợp lệ nhưng thiếu grant, thường trả 403 insufficient_scope.

Không trả 403 insufficient_scope cho token sai audience để tránh làm lẫn authentication với authorization.

### 9.6. Audience validator phải chạy trước controller

Đặt validator trong introspector/authentication pipeline để request bị từ chối trước khi controller/service chạy. Không chỉ kiểm tra audience trong controller của một số routes, vì route mới hoặc alternate entry point có thể quên check.

## 10. Spring WebFlux: reactive audience validation

### 10.1. Nguyên tắc

Reactive Resource Server dùng ReactiveOpaqueTokenIntrospector. Audience check cần diễn ra trong reactive authentication pipeline, trước khi controller được gọi. Không dùng block() hoặc tự subscribe() fire-and-forget.

### 10.2. Decorator sketch

~~~java
public final class AudienceCheckingReactiveIntrospector
        implements ReactiveOpaqueTokenIntrospector {

    private final ReactiveOpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceCheckingReactiveIntrospector(
            ReactiveOpaqueTokenIntrospector delegate,
            String expectedAudience) {
        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public Mono<OAuth2AuthenticatedPrincipal> introspect(String token) {
        return this.delegate.introspect(token)
            .map(principal -> {
                Object aud = principal.getAttribute("aud");
                if (!AudiencePolicy.containsExact(aud, this.expectedAudience)) {
                    throw new OAuth2AuthenticationException(
                        new OAuth2Error(OAuth2ErrorCodes.INVALID_TOKEN)
                    );
                }
                return principal;
            });
    }
}
~~~

AudiencePolicy là helper do ứng dụng định nghĩa: xử lý String/Collection<String>, reject missing/malformed values, yêu cầu expected audience xuất hiện và giới hạn mọi audience bổ sung trong allowlist. Đoạn code là sketch, cần imports và API tương ứng Spring Security version.

### 10.3. Cancellation và timeout

Nếu introspection timeout hoặc publisher lỗi, không phát principal. Audience validation không được skip trong timeout fallback. Không dùng Mono.empty() làm authenticated result.

### 10.4. Reactive tests

Dùng StepVerifier cho logic audience parser và reactive errors; dùng mock HTTP server/AS test double để kiểm tra actual introspection, transport timeout và body schema. StepVerifier không thay network integration tests.

## 11. Gateway và downstream Resource Servers

### 11.1. Gateway validation không thay downstream validation

Gateway có thể xác thực token khi vào edge. Nhưng nếu downstream service là resource server độc lập, nó cần biết token có được cấp cho chính downstream đó không.

Hai mô hình phổ biến:

1. Gateway là resource server duy nhất và downstream chỉ nhận workload identity/credential nội bộ theo trust model riêng.
2. Gateway chuyển tiếp user delegation bằng token có audience phù hợp cho từng downstream RS.

Không trộn hai mô hình mà không định nghĩa trust boundary.

### 11.2. Không forward token của gateway sang mọi service

Token audience=edge-gateway không tự trở thành token audience=orders-api. Nếu Orders API chấp nhận nó, gateway token có thể trở thành credential cross-service.

### 11.3. Token exchange

Nếu downstream cần identity/delegation của user, gateway/service có thể dùng token exchange hoặc AS-specific delegation flow để lấy token mới với resource/audience của downstream. Token mới phải có scopes giới hạn và actor/delegation context được xác minh.

### 11.4. Service-to-service identity

Một service có thể dùng client credentials để lấy token cho resource cụ thể. Không dùng một broad token với audience=* hoặc shared admin audience cho mọi downstream services.

### 11.5. Gateway và RS policy drift

Nếu gateway kiểm tra audience nhưng một RS khác bỏ qua, attacker có thể gọi RS trực tiếp qua alternate ingress. Mỗi RS cần enforcement hoặc có documented architecture chứng minh request chỉ có thể đến qua trusted gateway và downstream identity được xác thực độc lập.

## 12. Multi-tenant và multi-environment

### 12.1. Audience thường định danh API, không định danh tenant

Một token có audience=orders-api có thể có quyền trong tenant Alpha hoặc Beta. RS cần validate tenant membership/claim theo AS contract và object ACL sau audience check.

### 12.2. Không lấy tenant từ audience bằng string parsing

Không suy tenant từ URI path/hostname của audience trừ khi đó là explicit, versioned contract. Dùng trusted tenant registry/claim/identity context và validate độc lập.

### 12.3. Dev/staging/prod

Tách resource identifiers giữa environments nếu trust boundary yêu cầu:

~~~text
https://dev-api.example.com/orders
https://staging-api.example.com/orders
https://api.example.com/orders
~~~

Không cho staging token vào production chỉ vì chung issuer. Issuer trust, audience, client grants và environment policy cần được kiểm tra.

### 12.4. Region và API version

Nếu cùng API có nhiều regions/versions, xác định resource identifier policy: một global audience hay per-region/per-version audience. Không tự nới allowlist thành wildcard để xử lý rollout. Cần documented compatibility window.

### 12.5. Tenant-aware cache

Cache introspection phải tách issuer/resource context và không để audience/tenant result của một RS được dùng cho RS khác. Tenant authorization có thể cần policy freshness riêng ngoài token metadata cache.

## 13. Cache anti-pattern: bỏ audience khỏi cache key

### 13.1. Ví dụ lỗi

Giả sử cache key chỉ là HMAC(token). Orders RS introspect token và lưu metadata active=true. Billing RS dùng cùng key và nhận lại metadata mà không chạy audience check riêng.

Dù cache entry có aud=Orders, nếu Billing không kiểm tra lại audience, token bị chấp nhận sai.

### 13.2. Cache key nên chứa trusted context

Một thiết kế gợi ý:

~~~text
cache key =
  trusted issuer alias
  + resource server alias / expected audience
  + caller authentication profile
  + HMAC(cache-key-secret, raw-token)
~~~

Không dùng raw token trực tiếp làm key nếu cache/metrics/debug tools có thể lộ key. HMAC key phải được bảo vệ và rotation có kế hoạch.

### 13.3. Cache value phải giữ metadata audience đã xác minh

~~~text
verified metadata:
  active
  audience set
  scopes
  issuer/resource context
  subject/client reference
  exp
  sender-binding metadata
  fetched_at
  absolute_expires_at
  policy version
~~~

Mỗi cache hit vẫn phải bảo đảm resource context khớp với expected audience của RS. Không chỉ cache một Boolean active.

### 13.4. TTL và expiration

Positive TTL không vượt exp khi exp có trong contract:

\[
TTL_{positive}=\max(0,\min(TTL_{max},exp-now-skew)).
\]

Nếu exp thiếu trong metadata, cần AS–RS contract với bounded TTL hoặc không positive-cache. Không refresh absolute TTL trên mỗi hit.

### 13.5. Negative cache theo resource context

Token active cho Billing nhưng sai audience với Orders không có nghĩa token inactive toàn hệ thống. Nếu cache denial theo resource, key phải chứa expected audience/resource alias và reason code. Không ghi global inactive marker chỉ vì một RS không phải recipient.

### 13.6. Revocation vẫn thắng cache positive

Audience validation không thay revocation. Deny marker/generation mới hơn phải thắng in-flight active response cũ. Khi cache/event channel không đáng tin, fail closed theo policy.

## 14. Error semantics và fail-closed

### 14.1. Phân loại

| Kết quả | Ý nghĩa | Xử lý |
| --- | --- | --- |
| AS active false | Token inactive | 401 invalid_token |
| AS active true, aud đúng | Tiếp tục kiểm tra expiry/scope/tenant | Continue |
| AS active true, aud sai | Token không dành cho RS | 401 invalid_token theo contract |
| aud thiếu khi bắt buộc | Không chứng minh resource binding | Fail closed |
| aud malformed | Protocol/metadata error | Fail closed |
| Thiếu scope | Token valid cho resource nhưng quyền không đủ | 403 insufficient_scope |
| AS caller 401/403 | RS integration/caller auth lỗi | Dependency/config incident |
| AS 429/5xx/timeout | Không có trusted token decision mới | Fail closed; bounded retry theo policy |
| Cache timeout | Không có fresh proof/deny state | Revalidate hoặc fail closed |

### 14.2. Không map mọi lỗi thành 401

Nếu AS caller secret sai, trả 401 cho client cuối có thể gây refresh storm. Internal telemetry phải phân biệt caller-auth failure và token invalid. API response có thể là 503 theo contract khi dependency unavailable.

### 14.3. Không fail open khi audience field missing

Sai:

~~~java
if (aud == null) {
    return principal;
}
~~~

Đúng: nếu policy yêu cầu audience và metadata không có giá trị hợp lệ, reject token hoặc yêu cầu AS cung cấp resource-specific guarantee được kiểm thử.

### 14.4. Không fallback sang client_id

Sai:

~~~text
if aud missing:
    expectedAudience = client_id
~~~

client_id nhận diện OAuth client, không chứng minh token intended cho resource server.

## 15. Token issuance anti-patterns liên quan audience

### 15.1. Phát token audience quá rộng

Một token dành cho tất cả internal APIs làm tăng blast radius khi bị lộ và khiến resource isolation khó chứng minh.

Thiết kế tốt hơn: resource-specific tokens, least-privilege scopes và thời hạn phù hợp.

### 15.2. Client yêu cầu arbitrary resource

AS không nên chấp nhận resource parameter tùy ý chỉ vì client gửi. AS phải authorize client/requested resource và cấp token theo policy.

### 15.3. Shared audience giữa environments

Staging và production dùng chung audience có thể khiến token test được chấp nhận trong production nếu các trust conditions khác cũng cho phép. Tách environment resources/clients/keys/policies theo risk model.

### 15.4. Token exchange giữ audience cũ

Khi đổi actor hoặc gọi downstream, không tái sử dụng token audience cũ và chỉ thay header. Token exchange/delegation phải cấp credential mới với intended audience và scopes.

### 15.5. Over-scoped multi-audience token

Nếu nhiều recipients được đưa vào cùng token, mọi recipient có thể nhận cùng token grants tùy AS semantics. Tránh cấp broad scopes cho multi-audience token. Cần đánh giá từng resource, least privilege và holder binding.

## 16. Security testing: chứng minh audience isolation

### 16.1. Test matrix cơ bản

| Token state | Audience | RS | Expected |
| --- | --- | --- | --- |
| Active | Orders | Orders | Pass audience |
| Active | Billing | Orders | Reject |
| Active | Orders | Billing | Reject |
| Inactive | Orders | Orders | Reject |
| Active | Missing | Orders | Reject nếu contract yêu cầu |
| Active | Orders + Billing | Orders | Theo explicit multi-aud policy |
| Active | Wrong environment | Production Orders | Reject |
| Active | Correct audience, missing scope | Orders | 403 insufficient_scope |
| Active | Correct audience/scope, wrong tenant | Orders | Domain deny |
| AS unavailable | Unknown | Orders | Fail closed |

### 16.2. Unit tests cho audience matcher

Test exact equality, string/array representation, duplicate entries, empty values, malformed arrays, case differences, trailing slash, port, unexpected URI, multiple audiences allowed/disallowed. Không test substring matcher như thể đó là valid behavior.

### 16.3. Integration tests qua filter chain

Gửi synthetic Bearer token qua actual SecurityFilterChain/WebFlux security chain, mock AS introspection HTTP response và kiểm tra:

- Controller không được gọi khi aud sai.
- Correct audience đi tiếp tới scope gate.
- Correct audience nhưng insufficient scope trả 403.
- AS timeout không tạo Authentication.
- Malformed/missing aud bị reject.
- Multi-audience policy hoạt động đúng.
- Cache hit từ Orders không được reuse cho Billing.
- Gateway bypass/direct RS access vẫn được bảo vệ.

### 16.4. Test AS contract

Kiểm tra AS trả aud string hay array, khi thiếu aud, khi token resource mismatch, khi caller không được phép introspect, khi multi-resource request và khi token exchange. Không chỉ test mock response tự tạo; có contract tests với AS test environment.

### 16.5. Property/fuzz tests

Fuzz parser với null, numbers, booleans, nested arrays, oversized arrays, Unicode confusables, whitespace và malformed URI-like identifiers. Matcher không được crash thành allow hoặc normalize hai identifiers khác nhau thành cùng một resource nếu contract không quy định.

## 17. Observability cho audience mismatch

### 17.1. Metrics

Tên metrics minh họa:

| Metric | Mục đích |
| --- | --- |
| oauth_audience_validation_total | Số lần validate |
| oauth_audience_mismatch_total | Mismatch theo resource alias |
| oauth_audience_missing_total | Thiếu aud |
| oauth_audience_malformed_total | Metadata sai schema |
| oauth_audience_multi_value_total | Multi-audience decisions |
| oauth_introspection_active_total | Active/inactive decisions |
| oauth_introspection_dependency_unknown_total | AS/network unknown |
| oauth_cache_audience_context_miss_total | Cache context mismatch |
| oauth_cross_resource_reject_total | Synthetic/observed cross-resource reject |

### 17.2. Labels bounded

Dùng issuer_alias, resource_alias, environment, result, route_template. Không dùng raw audience URL từ response làm label nếu giá trị không được kiểm soát; dùng configured alias. Không dùng token, subject, client secret hoặc request body.

### 17.3. PromQL

Audience mismatch rate:

~~~promql
sum by (resource_alias) (
  rate(oauth_audience_mismatch_total[5m])
)
~~~

Missing audience rate:

~~~promql
sum by (resource_alias) (
  rate(oauth_audience_missing_total[5m])
)
~~~

Dependency failures phải được xem riêng, không gộp vào audience mismatch.

### 17.4. Logs

Có thể log event reason WRONG_AUDIENCE, configured resource alias, issuer alias, policy version và trace ID. Không log raw token hoặc full introspection body. Nếu cần inspect exact aud, dùng protected audit path với retention/access controls.

### 17.5. Alerting

- High/Critical: audience mismatch đột ngột trên route nhạy cảm.
- Critical: synthetic wrong-audience token được ALLOW.
- High: missing audience tăng sau AS rollout.
- High: multi-audience tăng ngoài approved client/resource profile.
- Medium: cache context mismatch hoặc policy version drift.
- Operational: AS dependency unknown tăng; không gọi đây là audience mismatch.

## 18. Migration từ JWT sang opaque: không quên audience

### 18.1. JWT path có thể đã validate aud

Một JWT Resource Server có thể đã có audience validator tùy cấu hình/application. Khi chuyển sang opaque introspection, local signature verification biến mất nhưng **audience policy vẫn phải được giữ**.

### 18.2. Kiểm kê legacy behavior

Ghi rõ legacy issuer allowlist, audience values, multi-audience acceptance rules, missing aud behavior, URI canonicalization, scope/role mapping, tenant/object ACL, error/status semantics và cache/revocation behavior.

Không chỉ copy role converter và bỏ validator vì opaque token không có JWT payload để decode.

### 18.3. AS contract parity

Yêu cầu AS introspection trả audience metadata hoặc bảo đảm resource-specific active semantics rõ ràng. Nếu target response không có aud trong khi legacy path bắt buộc aud, đây là contract gap cần giải quyết trước cutover.

### 18.4. Shadow mode

Chạy legacy audience decision và target audience decision trên cùng canonical resource context. Shadow chỉ quan sát; không cấp quyền và không ảnh hưởng live response.

### 18.5. Canary

Bắt đầu với low-risk route và synthetic probes. Trước privileged routes, xác minh zero unexplained cross-resource allow, missing-audience handling, multi-audience policy, cache isolation và rollback.

### 18.6. Rollback

Rollback về legacy validator chỉ khi token format và validator tương ứng. Không đưa opaque token vào JWT decoder, không bỏ audience check và không cho mọi token qua khi AS unavailable.

## 19. Runbook: phát hiện token sai audience được chấp nhận

### 19.1. Kích hoạt incident

Xem là security incident nếu synthetic wrong-audience token hoặc evidence được xác nhận đã truy cập resource không intended. Dừng canary/rollout của RS liên quan.

### 19.2. Khoanh vùng

1. Xác định RS/resource alias, routes, regions và deployment version.
2. Xác định token issuance/resource flow bằng AS audit reference được bảo vệ.
3. Kiểm tra introspection response contract và actual audience validation path.
4. Kiểm tra cache key/value có resource context hay không.
5. Kiểm tra gateway/direct access và downstream services.
6. Kiểm tra authorities mapper có dùng scope/client_id thay aud không.
7. Kiểm tra multi-audience policy và allowlist.
8. Kiểm tra AS caller/resource-specific introspection guarantees.
9. Giữ evidence đã redacted, không copy raw token.

### 19.3. Mitigation

- Enforce exact expected audience trong trusted authentication pipeline.
- Reject missing/malformed audience khi contract yêu cầu.
- Disable unsafe cache reuse/cross-resource sharing.
- Giới hạn hoặc dừng multi-audience issuance nếu cần.
- Tách resource identifiers/environment policies.
- Nếu metadata chưa đủ, phối hợp AS owner bổ sung contract/resource-specific guarantee.
- Fail closed cho affected resource path đến khi có bằng chứng.
- Không tự đổi mọi token thành inactive ở AS nếu lỗi chỉ là resource mismatch; phân biệt resource-specific deny với global revocation.

### 19.4. Recovery

- Wrong-audience synthetic tokens bị reject.
- Correct-audience tokens vẫn pass audience stage.
- Insufficient scope vẫn 403.
- AS outage vẫn fail closed.
- Cache không chia sẻ audience context.
- Direct RS access được bảo vệ.
- Revocation deny-wins vẫn hoạt động.
- Canary/rollout chỉ resume sau security owner review.

## 20. Những anti-pattern audience cần tránh

1. Chỉ kiểm tra active=true.
2. Coi HTTP 200 là token hợp lệ.
3. Bỏ qua aud vì RFC 7662 đánh dấu optional.
4. Nếu aud thiếu thì mặc định allow.
5. Nếu aud thiếu thì dùng client_id thay thế.
6. Dùng scope làm bằng chứng resource recipient.
7. Dùng iss làm audience.
8. Dùng substring/prefix/suffix matching.
9. Tự bỏ path/trailing slash/port khi so URI.
10. Chấp nhận wildcard audience mặc định.
11. Chỉ kiểm tra audience ở gateway, RS có thể truy cập trực tiếp.
12. Forward gateway token đến mọi downstream service.
13. Dùng cùng audience cho dev/staging/prod mà không có threat model.
14. Cache key chỉ chứa token fingerprint.
15. Cache active Boolean mà bỏ metadata audience.
16. Share cache entry Orders sang Billing.
17. Single-flight theo sub/client_id thay vì token + resource context.
18. Union scopes/authorities từ nhiều tokens.
19. Tin tenant header để chọn audience.
20. Cho client tự chọn arbitrary resource URI.
21. Không test array audiences.
22. Chỉ parse phần tử đầu tiên của aud.
23. Accept malformed audience type.
24. Map wrong audience thành insufficient_scope.
25. Map AS caller 401 thành user invalid_token mà không telemetry.
26. Dùng ID token làm access token.
27. Chỉ test helper mock principal mà không test introspection HTTP.
28. Bỏ audience validator khi migrate JWT sang opaque.
29. Dùng token audience cũ sau token exchange.
30. Không alert khi wrong-audience synthetic probe được ALLOW.

## 21. Ma trận kiểm thử — 100 trường hợp

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 001 | Active token audience Orders tại Orders RS | Pass audience |
| 002 | Active token audience Billing tại Orders RS | Reject |
| 003 | Active token audience Orders tại Billing RS | Reject |
| 004 | Active token audience Inventory tại Orders RS | Reject |
| 005 | Inactive token audience Orders | Reject invalid token |
| 006 | Active true nhưng aud missing và contract bắt buộc | Fail closed |
| 007 | Active true, aud null | Fail closed |
| 008 | Active true, aud empty string | Fail closed |
| 009 | Active true, aud empty array | Fail closed |
| 010 | active field missing | Reject protocol response |
| 011 | active là string true | Reject schema |
| 012 | HTTP 200 active false | Invalid token |
| 013 | HTTP 200 active true wrong aud | Invalid for this RS |
| 014 | AS HTTP 401 caller credential | Integration failure |
| 015 | AS HTTP 403 caller authorization | Integration failure |
| 016 | AS timeout | Dependency unknown, fail closed |
| 017 | AS HTTP 429 | Bounded retry/fail closed |
| 018 | AS HTTP 503 | Dependency unknown |
| 019 | Malformed introspection JSON | Fail closed |
| 020 | Partial response body | Fail closed |
| 021 | aud là exact string | Match |
| 022 | aud là array có expected | Theo multi-audience policy |
| 023 | aud array không có expected | Reject |
| 024 | aud array chứa number | Reject malformed |
| 025 | aud array chứa null | Reject malformed |
| 026 | aud là object | Reject malformed |
| 027 | aud là Boolean | Reject malformed |
| 028 | aud có duplicate values | Normalize set theo contract, không crash |
| 029 | aud có whitespace thừa | Không tự trim nếu contract không cho phép |
| 030 | aud khác case | Exact contract comparison |
| 031 | aud có trailing slash khác | Reject nếu identifier khác |
| 032 | aud có port khác | Reject |
| 033 | aud path orders-v2 | Không match orders |
| 034 | aud URI có query component | Theo exact resource contract |
| 035 | aud dùng host giả gần giống | Reject |
| 036 | aud substring chứa chữ orders | Không match |
| 037 | aud prefix đúng nhưng path sai | Reject |
| 038 | aud suffix example.com nhưng host khác | Reject |
| 039 | aud wildcard | Reject nếu wildcard không được phê duyệt |
| 040 | Expected audience lấy từ trusted config | Accept config path |
| 041 | Expected audience lấy từ Host header | Test phát hiện unsafe source |
| 042 | Expected audience lấy từ X-Forwarded-Host | Không tin trực tiếp |
| 043 | Expected audience lấy từ query parameter | Reject design |
| 044 | client_id trùng tên Orders | Không thay aud |
| 045 | iss đúng nhưng aud sai | Reject |
| 046 | scope đúng nhưng aud sai | Reject |
| 047 | aud đúng nhưng scope thiếu | 403 insufficient_scope |
| 048 | aud đúng và scope đúng nhưng tenant sai | Domain deny |
| 049 | aud đúng và scope đúng, object ACL sai | Domain deny |
| 050 | aud đúng nhưng token expired | Reject |
| 051 | aud đúng, token revoked | Deny |
| 052 | Token cho gateway gửi tới Orders | Reject nếu aud không gồm Orders |
| 053 | Token cho Orders gửi tới gateway | Theo gateway resource policy |
| 054 | Token cho Billing gửi tới Inventory | Reject |
| 055 | Multi-audience Orders+Billing, strict single-aud policy | Reject |
| 056 | Multi-audience Orders+Billing, explicit allow policy | Accept only if policy permits |
| 057 | Multi-audience contains expected but extra unapproved recipient | Reject under strict recipient policy |
| 058 | Multi-audience list empty after parsing | Reject |
| 059 | AS returns aud as string then array after upgrade | Both handled by contract |
| 060 | AS stops returning aud unexpectedly | Alert/fail closed |
| 061 | Resource-specific introspection active semantics documented | Contract tests pass |
| 062 | Resource-specific endpoint returns active true for foreign token | Security test fails |
| 063 | Introspection caller not authorized for resource | Caller denial, no principal |
| 064 | Token request uses approved RFC8707 resource | AS issuance policy applies |
| 065 | Client requests arbitrary unapproved resource | AS rejects request |
| 066 | resource parameter is malformed | AS/client contract rejects |
| 067 | Token exchange creates downstream audience | Downstream validates new token |
| 068 | Forward old gateway token without exchange | Reject at downstream |
| 069 | ID token presented to API | Reject as wrong token kind/audience |
| 070 | Same AS issues tokens for multiple APIs | Each RS enforces own resource |
| 071 | Same client_id has Orders and Billing grants | Audience separates tokens |
| 072 | Staging token presented to production | Reject environment audience |
| 073 | Production token presented to staging | Follow explicit environment policy |
| 074 | API v1 token presented to v2 | Reject unless explicit compatibility |
| 075 | Region-specific audience changes | Apply configured region policy |
| 076 | Tenant ID embedded in aud URI | Do not infer tenant without contract |
| 077 | Tenant Alpha token accesses Beta object | Deny ACL |
| 078 | Cache key omits resource alias | Security test catches cross-resource reuse |
| 079 | Cache key includes issuer and expected aud | Context isolated |
| 080 | Cache value stores only active Boolean | Design test fails |
| 081 | Cache value stores verified aud and exp | Revalidate context |
| 082 | Orders cache entry read by Billing | Cache miss/context mismatch |
| 083 | Cache hit skips audience validation | Security regression |
| 084 | Cache TTL exceeds exp | Security regression |
| 085 | Missing exp gets infinite positive TTL | Security regression |
| 086 | Cache hit slides absolute TTL | Security regression |
| 087 | Revocation deny marker exists | Deny before positive cache |
| 088 | Late active response after revoke | Deny-wins fencing |
| 089 | AS timeout cached as inactive | Error classification regression |
| 090 | Wrong-audience denial cached globally inactive | Cache scope regression |
| 091 | Wrong-audience token cached as valid for other RS | Isolation regression |
| 092 | Gateway validates aud, direct RS bypasses gateway | RS remains protected |
| 093 | Downstream service assumes gateway checked aud | Architecture test fails |
| 094 | Spring Security filter chain uses audience decorator | Integration pass |
| 095 | Spring controller reached on wrong audience | Test must fail |
| 096 | WebFlux reactive decorator receives wrong aud | Mono error, no principal |
| 097 | WebFlux introspection timeout | No default allow |
| 098 | DPoP proof valid but audience wrong | Reject |
| 099 | mTLS certificate matches but audience wrong | Reject |
| 100 | Synthetic cross-resource end-to-end drill | Wrong audience never ALLOW |

## 22. Bài thực hành: triển khai audience validation

1. Chọn Orders API trong staging. Ghi expected resource identifier, trusted issuer alias, introspection endpoint và owner.
2. Xác nhận AS trả aud string/array hay có resource-specific introspection guarantee. Ghi behavior khi token dành cho resource khác, aud missing và multi-audience.
3. Tạo synthetic token fixtures cho Orders, Billing, Inventory, wrong environment, missing audience, multi-audience, expired và inactive.
4. Gửi introspection test bằng AS test environment và RS caller credential test. Xác nhận HTTP status, active Boolean, aud shape, scope, exp và caller permissions.
5. Implement strict matcher. So sánh exact configured identifier. Reject null/malformed values. Chọn policy single-audience hoặc explicit multi-audience; không substring match.
6. Bọc trusted OpaqueTokenIntrospector bằng audience decorator. Đặt decorator trong filter chain trước controller. Giữ scope mapping và route authorization riêng.
7. Nếu service reactive, dùng ReactiveOpaqueTokenIntrospector decorator; kiểm tra cancellation/error propagation và không block event loop.
8. Gửi wrong-audience token qua gateway và gọi trực tiếp RS trong staging. Cả hai paths phải enforce đúng trust boundary.
9. Introspect token cho Orders, sau đó thử cùng token ở Billing. Không được reuse metadata thành successful authorization ở Billing. Kiểm tra cache key có resource context.
10. Revoke synthetic token và kiểm tra deny marker thắng positive cache/late response. Audience pass không được bypass revocation.
11. Test status semantics: wrong audience → invalid token; correct audience thiếu scope → insufficient scope; AS caller credential failure → dependency/config incident; AS timeout → fail closed.
12. Thêm bounded metrics theo resource alias và result. Không log raw aud nếu values không được kiểm soát, không log token.
13. Nếu migration đang diễn ra, chạy audience comparison read-only, sau đó canary một resource/route được approve. Shadow không được authorize request.
14. Mô phỏng AS thiếu aud, wrong audience và timeout. Rollback theo feature flag nhưng giữ validator legacy tương ứng; không bỏ audience checks.
15. Lưu config/resource alias, contract version, synthetic test results, metrics và approval. Không lưu raw credentials.

## 23. Runbook: phát hiện token sai audience được chấp nhận

### 23.1. Triệu chứng

- 401 invalid_token tăng sau AS rollout.
- oauth_audience_mismatch_total tăng.
- Missing/malformed aud tăng.
- Một RS chấp nhận token của resource khác.
- Cache hit bất thường khi nhiều APIs dùng chung token.
- Client refresh/retry loops sau audience mismatch.

### 23.2. Triage

1. Xác định resource alias, issuer alias, region, deployment và thời điểm bắt đầu.
2. Phân biệt active:false với active:true/wrong audience.
3. Kiểm tra AS introspection response schema/version.
4. Kiểm tra expected audience config có bị đổi không.
5. Kiểm tra URI canonicalization, trailing slash, port và API version.
6. Kiểm tra resource parameter/issuance policy.
7. Kiểm tra cache key/value context và multi-audience settings.
8. Kiểm tra gateway và direct RS paths.
9. Kiểm tra Spring custom introspector/authority mapper.
10. Kiểm tra staging/prod config drift.
11. Dùng synthetic valid/wrong-audience probes.
12. Giữ fail closed nếu resource binding chưa rõ.

### 23.3. Mitigation

- Dừng rollout có mismatch critical.
- Khôi phục expected audience từ trusted config đã phê duyệt.
- Reject missing/malformed/wrong audience.
- Disable unsafe cache reuse/cross-resource sharing.
- Giới hạn hoặc dừng multi-audience issuance nếu cần.
- Tách resource identifiers/environment policies.
- Nếu metadata chưa đủ, phối hợp AS owner bổ sung contract/resource-specific guarantee.
- Fail closed cho affected resource path đến khi có bằng chứng.
- Không tự đổi mọi token thành inactive ở AS nếu lỗi chỉ là resource mismatch; phân biệt resource-specific deny với global revocation.

### 23.4. Recovery

- Wrong-audience synthetic tokens bị reject.
- Correct-audience tokens vẫn pass audience stage.
- Insufficient scope vẫn 403.
- AS outage vẫn fail closed.
- Cache không chia sẻ audience context.
- Direct RS access được bảo vệ.
- Revocation deny-wins vẫn hoạt động.
- Canary/rollout chỉ resume sau security owner review.

## 24. Checklist production

### AS contract và issuance

- [ ] AS–RS contract định nghĩa audience/resource semantics.
- [ ] Biết aud có thể là string hay array.
- [ ] Biết behavior khi aud missing.
- [ ] Resource-specific active semantics có tài liệu nếu được dùng thay aud.
- [ ] AS caller được authenticate và authorize.
- [ ] Resource indicator/target resource được AS kiểm soát.
- [ ] Client không thể xin arbitrary resource.
- [ ] Token grants least privilege.
- [ ] Multi-audience có approval và explicit policy.
- [ ] Dev/staging/prod resource identifiers được tách theo trust model.

### Resource Server validation

- [ ] RS có expected audience từ trusted config.
- [ ] active phải là Boolean true.
- [ ] Audience exact-match được kiểm tra trước controller.
- [ ] Missing/null/malformed aud bị reject khi required.
- [ ] Multi-audience policy rõ ràng.
- [ ] Không dùng substring/prefix/suffix matching.
- [ ] Không dùng client_id/iss/scope thay aud.
- [ ] Issuer trust được validate riêng.
- [ ] Expiry/token kind được validate riêng.
- [ ] Scope và domain ACL được validate riêng.
- [ ] Tenant/object authorization được thực hiện.
- [ ] DPoP/mTLS không bị coi là thay thế audience.

### Gateway, downstream và cache

- [ ] Gateway và direct RS paths đều có trust boundary rõ.
- [ ] Gateway token không được forward tùy tiện.
- [ ] Downstream token có audience phù hợp hoặc workload identity riêng.
- [ ] Token exchange/delegation được dùng khi cần.
- [ ] Cache key chứa issuer/resource context và token HMAC.
- [ ] Cache value giữ verified audience/expiry.
- [ ] Cache hit vẫn kiểm tra expected audience.
- [ ] TTL không vượt exp.
- [ ] Deny marker/revocation thắng stale positive.
- [ ] Wrong-audience negative decision không biến thành global inactive.

### Testing, telemetry và response

- [ ] Có synthetic token cho từng resource.
- [ ] Có wrong-audience cross-resource tests.
- [ ] Có missing/malformed/multi-audience tests.
- [ ] Có Spring Servlet/WebFlux integration tests.
- [ ] Có gateway bypass/direct RS tests.
- [ ] Có cache isolation và revocation race tests.
- [ ] Có metrics mismatch/missing/malformed.
- [ ] Labels bounded, không raw token/PII.
- [ ] Alert khi synthetic wrong-audience token được ALLOW.
- [ ] Runbook/owner/rollback đã rõ.
- [ ] Incident evidence không chứa credentials.

## 25. Kết luận

**Không kiểm tra audience** là anti-pattern nghiêm trọng vì nó khiến Resource Server có thể chấp nhận một opaque access token được cấp cho resource server khác. Introspection thành công và active=true chỉ là một phần của trust decision; RS phải chứng minh token được intended cho chính resource của mình thông qua audience metadata hoặc resource-specific AS contract đã được xác nhận.

Audience cần được kiểm tra độc lập với issuer, scope, tenant, expiry, sender binding và object ACL. Dùng expected audience từ trusted configuration, exact matching, xử lý string/array/missing/malformed values theo contract, kiểm soát multi-audience, cô lập cache theo resource và bảo vệ cả gateway lẫn direct downstream paths.

Khi audience không thể xác minh, **fail closed**. Không thay audience bằng client_id, scope hoặc issuer; không dùng wildcard/substrings; không forward gateway token sang mọi service; không để cache active Boolean vượt qua resource boundary. Chỉ coi migration hoàn tất khi synthetic wrong-audience tokens bị từ chối ở mọi RS path và correct-audience controls vẫn hoạt động.

### Tài liệu tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** OAuth roles, grants, clients and access tokens.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer token use and error semantics.
- **RFC 7662 — OAuth 2.0 Token Introspection:** active state and optional aud/token metadata.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource parameter and resource targeting.
- **RFC 8693 — OAuth 2.0 Token Exchange:** delegated/downstream token issuance.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token/grant revocation.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** sender-constrained access tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof-of-possession and replay mitigation.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth deployment security.
- **Spring Security Reference — OAuth 2.0 Resource Server Opaque Tokens:** OpaqueTokenIntrospector and principal mapping.
- **Spring Security Reference — Reactive OAuth 2.0 Resource Server:** ReactiveOpaqueTokenIntrospector.
- **Spring Security Reference — Authorization:** request authorization and method security.
- **OWASP API Security Top 10:** broken object-level authorization and broken authentication.
- **OWASP Authorization Cheat Sheet:** least privilege and deny-by-default.
- **OWASP Logging Cheat Sheet:** protect access tokens and secrets in telemetry.
- **OWASP Secrets Management Cheat Sheet:** protect introspection caller credentials.
