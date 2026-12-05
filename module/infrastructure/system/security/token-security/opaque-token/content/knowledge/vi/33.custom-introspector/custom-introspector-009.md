# Bọc introspector chuẩn trong Spring Security: Decorator an toàn cho opaque access token

> **Chương:** Custom introspector  
> **Chủ đề:** Bọc introspector chuẩn  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu:** Hiểu vì sao và cách **bọc (decorate) OpaqueTokenIntrospector chuẩn** thay vì tự viết lại toàn bộ giao thức OAuth 2.0 introspection. Thực hành lớp wrapper gọi delegate đáng tin để xác minh token trước, sau đó áp các chính sách **audience, expiration, token class, client/tenant và authority mapping**; xử lý lỗi đúng, cache có giới hạn, logging an toàn, kiểm thử Java/Spring Boot và bảo đảm hành vi **fail closed**. Phân biệt trách nhiệm **Authorization Server, Resource Server, Spring Security principal** và lớp ủy quyền tài nguyên trong hệ thống dùng opaque access token.

## 1. “Bọc introspector chuẩn” nghĩa là gì?

**Bọc introspector chuẩn** là dùng một đối tượng triển khai **OpaqueTokenIntrospector** đã biết cách xác minh token qua Authorization Server (AS), sau đó xây một **decorator** cũng triển khai interface này để thực thi những chính sách ứng dụng còn thiếu.

Luồng ý tưởng:

~~~text
Raw opaque access token
    |
    v
CustomPolicyOpaqueTokenIntrospector     <-- wrapper/decorator
    |
    +--> delegate.introspect(rawToken)  <-- introspector chuẩn
            |
            +--> HTTPS AS introspection
            +--> active/response validation
            +--> principal + verified authorities
    |
    +--> Check required audience and expiration
    +--> Validate custom token metadata/contract
    +--> Optionally map additional authorities safely
    |
    v
OAuth2AuthenticatedPrincipal
    |
    v
BearerTokenAuthentication + SecurityContext
    |
    v
HTTP / method / domain authorization
~~~

**Bản chất:** wrapper **không thay thế** việc gọi AS, không tự kết luận token hợp lệ chỉ vì token dài hoặc có cấu trúc nhất định. Nó **ủy quyền bước xác minh nền tảng** cho delegate rồi mới kiểm thêm các yêu cầu của Resource Server (RS).

### 1.1. Vấn đề thực tế

Một orders-api muốn chấp nhận opaque access token khi:

- AS xác nhận **active=true**.
- Token là **access token** dùng cho API.
- Audience chứa **orders-api**.
- Token chưa qua thời hạn **exp** theo hợp đồng.
- Với GET /orders, token có scope **orders:read**.
- Subject/client/tenant có quyền đối với **order cụ thể**.

Introspector chuẩn thực hiện giao tiếp introspection và ánh xạ principal; **audience, token class, tenant và domain policy bổ sung** thường cần thiết kế kiểm tra riêng tùy hợp đồng AS–RS.

### 1.2. “Bọc” khác “viết lại”

| Cách làm | Nội dung | Đánh đổi |
|---|---|---|
| Dùng introspector chuẩn | HTTP introspection và principal mặc định | Ít code; cần xem AS bảo đảm thêm policy nào |
| **Bọc introspector chuẩn** | Delegate validation + kiểm policy thêm | Tái sử dụng framework; cần kiểm thứ tự và exceptions |
| Viết lại hoàn toàn | Tự xây HTTP client, parsing, errors và principal | Mức bảo trì/tấn công cao; chỉ làm khi thực sự bắt buộc |
| Stub introspector trả principal bất kỳ | Không xác minh AS | **Không an toàn trong production** |

### 1.3. Mẫu thiết kế Decorator

Decorator và delegate cùng có kiểu:

~~~java
OpaqueTokenIntrospector
~~~

Vì vậy, Spring Security chỉ cần biết có một **OpaqueTokenIntrospector bean**; bên trong bean đó có thể là decorator dùng delegate chuẩn. Điều này giữ cho framework không phải hiểu quy tắc nghiệp vụ của RS.

## 2. Tại sao opaque token cần introspection?

**Opaque access token** có thể chỉ là chuỗi ngẫu nhiên không mang claims để RS tự đọc.

~~~text
Authorization: Bearer v8fY3qPwQ_6kx2jS...
~~~

Không suy rằng token phải có ba đoạn JWT hoặc payload Base64. Muốn xác minh trạng thái, RS thường phải hỏi **AS introspection endpoint** theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662).

### 2.1. Request từ Client tới RS

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

### 2.2. Request từ RS tới AS

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <INTROSPECTION_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

**Hai credential khác nhau:**

- Access token do **OAuth Client** trình ở Resource API.
- Credential của **RS** dùng để xác thực với AS introspection endpoint.

Phải bảo vệ cả hai qua TLS, secrets management và logging controls.

### 2.3. Response của AS

~~~json
{
  "active": true,
  "sub": "user-42",
  "client_id": "orders-frontend",
  "scope": "orders:read orders:write",
  "aud": ["orders-api"],
  "iss": "https://auth.example.vn",
  "exp": 1893489300
}
~~~

Lưu ý mốc **exp** chỉ minh họa. Trong unit tests với Clock giả cần chọn thời gian tương ứng; không mặc định mốc cố định luôn ở tương lai.

### 2.4. Response active=false

~~~json
{"active": false}
~~~

Delegate đúng phải xem đây là token không được AS xác nhận active; wrapper **không được tạo principal thay thế**.

### 2.5. JWT khác gì?

JWT Resource Server thường xác minh chữ ký/issuer/audience/claims bằng **JwtDecoder**. Opaque Resource Server thường dùng **OpaqueTokenIntrospector**. Một JWT có thể được introspect nếu hợp đồng chọn cách đó, nhưng **custom opaque decorator không tự phải parse JWT**.

## 3. Vị trí decorator trong Spring Security authentication pipeline

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as BearerTokenAuthenticationFilter
    participant P as Authentication Provider
    participant W as Custom Policy Introspector
    participant D as Standard Introspector
    participant A as Authorization Server
    participant S as SecurityContext
    participant R as Orders API

    C->>F: Authorization: Bearer opaque-token
    F->>P: BearerTokenAuthenticationToken
    P->>W: introspect(rawToken)
    W->>D: delegate.introspect(rawToken)
    D->>A: HTTPS POST /introspect + RS auth
    A-->>D: active, sub, scope, aud, exp
    D-->>W: OAuth2AuthenticatedPrincipal
    W->>W: Validate aud/exp/policy
    W-->>P: Verified-and-policy-compliant principal
    P-->>F: BearerTokenAuthentication
    F->>S: Set authentication
    F->>R: Continue request
    R->>R: Check scopes, tenant, object ownership
    R-->>C: Response
~~~

Sơ đồ mô tả trách nhiệm; class provider/filter và converters có thể khác chi tiết giữa các phiên bản Spring Security.

### 3.1. Bốn ranh giới bảo mật

1. **Transport boundary:** Client gửi Bearer token qua HTTPS; RS đọc header.
2. **Token verification boundary:** Delegate hỏi AS, xử lý active và trả principal tin cậy.
3. **RS policy boundary:** Decorator kiểm aud, exp, token class, claim schemas hoặc mapping bắt buộc.
4. **Authorization boundary:** Controller/method/domain kiểm scope và quyền trên tài nguyên.

Không ép tất cả thành một chuỗi kiểm “token hợp lệ” duy nhất vì sẽ khó nhận diện lỗi và điểm kiểm soát.

### 3.2. Wrapper có thể làm gì?

- Từ chối token có audience không phải RS.
- Yêu cầu exp hợp lệ, kiểm clock.
- Đòi metadata/grant/issuer được AS bảo đảm theo contract.
- Chuẩn hóa và map attributes đã được xác minh.
- Thêm authorities theo **allowlist** và trusted policy.
- Đo latency, ghi safe outcome metrics.
- Bọc cache đúng chính sách, giữ thông tin đã kiểm tra.

### 3.3. Wrapper không tự giải quyết mọi việc

- Không phát hành hoặc revoke token thay AS.
- Không tự cho Client quyền mới ngoài token/authorization policy.
- Không quyết định ownership của mọi object nếu thiếu dữ liệu nghiệp vụ.
- Không tự chứng minh mTLS Client certificate hay DPoP proof.
- Không bảo đảm revocation tức thời khi có positive introspection cache.

## 4. Hợp đồng của OpaqueTokenIntrospector

Interface trong Spring Security:

~~~java
package org.springframework.security.oauth2.server.resource.introspection;

// Chữ ký rút gọn minh họa:
public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
~~~

Một implementation đáng tin chỉ trả **OAuth2AuthenticatedPrincipal** khi token đã vượt validation tương ứng. Nếu không, nó thông báo thất bại bằng exception phù hợp.

### 4.1. OpaqueTokenIntrospector khác principal

- **OpaqueTokenIntrospector:** xác minh token; có method **introspect(String)**.
- **OAuth2AuthenticatedPrincipal:** kết quả đã ánh xạ; có **getName()**, **getAttributes()**, **getAuthorities()**.
- **BearerTokenAuthentication:** Authentication của Spring dùng principal/authorities trong SecurityContext.

Không gọi getName() hoặc getAttributes() như một cách “introspect lại”.

### 4.2. Tại sao wrapper cũng triển khai interface?

~~~java
final class AuditedIntrospector implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;

    AuditedIntrospector(OpaqueTokenIntrospector delegate) {
        this.delegate = delegate;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal result = delegate.introspect(token);
        // Additional trusted checks; no raw token logging.
        return result;
    }
}
~~~

Bài sau sẽ thay lớp khung bằng implementation đầy đủ hơn.

### 4.3. Đừng tạo DefaultOAuth2AuthenticatedPrincipal trước

Anti-pattern:

~~~java
@Override
public OAuth2AuthenticatedPrincipal introspect(String token) {
    return new DefaultOAuth2AuthenticatedPrincipal(
        "anonymous-but-authenticated",
        Map.of("sub", "anyone"),
        List.of(new SimpleGrantedAuthority("ROLE_USER"))
    );
}
~~~

Nếu đăng ký bean đó ở production, **bất kỳ token string nào** cũng có thể được Spring coi là đã xác thực. Đây là **authentication bypass**, không phải custom mapping hợp lệ.

### 4.4. Thứ tự an toàn

~~~text
delegate.introspect(rawToken)
   -> nếu lỗi: propagate, không tạo principal
   -> nếu thành công: kiểm policy RS
   -> nếu policy fail: throw
   -> nếu pass: return principal (hoặc bản sao mapped)
~~~

Không đảo thứ tự thành “đặt authorities rồi chờ delegate kiểm sau”.

## 5. Lớp introspector chuẩn và cách khởi tạo

Với Spring Security hiện đại, implementation hỗ trợ HTTP introspection là:

~~~java
org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector
~~~

Một ví dụ builder ở những phiên bản hỗ trợ:

~~~java
OpaqueTokenIntrospector delegate =
    SpringOpaqueTokenIntrospector
        .withIntrospectionUri("https://auth.example.vn/oauth2/introspect")
        .clientId("orders-rs")
        .clientSecret(loadFromTrustedSecretSource())
        .build();
~~~

**loadFromTrustedSecretSource()** là phương thức ứng dụng cần triển khai; không phải Spring API. Không để Client secret thật trong source hoặc ví dụ.

### 5.1. Lưu ý version

Builder **withIntrospectionUri(...).clientId(...).clientSecret(...).build()** có ở một số dòng Spring Security mới, bao gồm nhánh 6.5+. Dòng cũ có thể dùng constructor, RestOperations hoặc implementation khác. Đọc **Javadoc đúng dependency version**, không copy mù quáng từ hướng dẫn cho 6.x/7.x.

### 5.2. Lợi ích dùng implementation chuẩn

Implementation đã cung cấp giao thức HTTP introspection, xử lý response/claims và ánh xạ principal/authorities theo Spring. Sử dụng lớp chuẩn giúp giảm nguy cơ tự viết sai Basic authentication, form encoding, token JSON parsing và lỗi response.

Tuy nhiên, bạn vẫn phải kiểm **timeout, TLS trust, credential rotation, AS permission và RS policy** theo môi trường thực.

### 5.3. Cách gọi AS phải có bảo mật

- HTTPS và certificate/hostname verification.
- Caller credential RS có least privilege.
- Introspection URI cố định theo trusted config.
- Không log Authorization header hoặc raw form token.
- AS có quyền từ chối caller hỏi metadata của token không thuộc resource được phân quyền.
- Request timeouts và giới hạn concurrency.

### 5.4. Thay đổi HTTP client

Một số phiên bản hỗ trợ cấu hình RestOperations/RestClient và custom timeouts qua builders. Không khẳng định một method signature tồn tại ở mọi Spring Security 6.x/7.x. Nếu muốn tùy biến HTTP, kiểm API phiên bản đang dùng và test response/error conversion.

## 6. Một decorator tối thiểu và đúng trách nhiệm

Ví dụ wrapper chỉ áp policy sau khi gọi delegate:

~~~java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class SubjectRequiredIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;

    public SubjectRequiredIntrospector(
            OpaqueTokenIntrospector delegate) {
        this.delegate = delegate;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal verified =
            delegate.introspect(token);

        Object sub = verified.getAttribute("sub");
        if (!(sub instanceof String value) || value.isBlank()) {
            throw new BadOpaqueTokenException(
                "Required user subject is missing"
            );
        }

        return verified;
    }
}
~~~

Cần import **BadOpaqueTokenException** từ package introspection. Đoạn code minh họa RS chỉ nhận user tokens với **sub bắt buộc**. Nếu API cho machine-to-machine client_credentials, **không áp chính sách user-only** cho mọi token.

### 6.1. Vì sao không thay trực tiếp delegate?

Nếu chỉ cần yêu cầu sub tồn tại, việc viết một full HTTP introspector riêng có thể quá tốn kém và dễ sai. Decorator cô lập policy nhỏ, dễ unit-test.

### 6.2. Vì sao không dùng client_id thay sub?

client_id nhận diện OAuth Client, không luôn là người dùng cuối. Cơ chế user-only cần hợp đồng AS cụ thể về subject/grant và delegated identity.

### 6.3. Vì sao không ghi token khi thiếu sub?

Vì token bị từ chối tại orders-api vẫn có thể là credential hợp lệ của một API khác; log nó tạo rủi ro replay.

## 7. Chính sách bổ sung nên đặt ở đâu?

| Chính sách | Decorator phù hợp? | Ghi chú |
|---|---|---|
| Kiểm đúng audience | Có, khi AS/RS contract yêu cầu | Nên check trước khi trả principal |
| Kiểm exp theo required metadata | Có | Dùng Clock được inject |
| Bắt buộc metadata issuer/client profile | Có | Chỉ khi nguồn là AS trusted |
| Ánh xạ custom authorities | Có | Source + allowlist rõ |
| Đo outcome/timing an toàn | Có | Không log token |
| Cache verified introspection | Có thể | TTL, revocation và placement quan trọng |
| Chặn sender DPoP proof replay | Không chỉ decorator | Cần per-request proof validation |
| Đọc HTTP Authorization header | Không | Filter/BearerTokenResolver |
| Phân quyền GET/POST theo scope | Thường HTTP/method security | Không nhét mọi route vào introspector |
| Kiểm ownership của order 123 | Thường domain layer | Phụ thuộc dữ liệu |
| Cấp access token | Không | AS |
| Thu hồi token | Không | AS/RFC 7009 |

### 7.1. Đừng đẩy business object authorization vào introspection cache

Token có SCOPE_orders:read không chắc được xem order 123. Nếu cache principal theo token, nó không gắn với order hiện tại. Không tạo ROLE_ORDER_OWNER_ALL từ subject chỉ vì token còn active.

### 7.2. Chống cấu hình chính sách phân tán

Nếu audience được kiểm cả ở AS, decorator và Gateway, cần một **hợp đồng thống nhất**; không để mỗi nơi dùng tên resource khác nhau gây false reject hoặc bypass.

### 7.3. Chọn một nơi kiểm policy bắt buộc

Đối với token access vào orders-api, **kiểm audience** thường nên nằm ở trust boundary trước khi tạo authenticated principal; HTTP method authorization tiếp tục kiểm scope; domain kiểm order ownership.

## 8. Audience: active=true chưa chứng minh token thuộc Resource Server

Giả sử AS trả:

~~~json
{
  "active": true,
  "aud": ["payments-api"],
  "sub": "user-42",
  "scope": "payments:read",
  "exp": 1893489300
}
~~~

Nếu orders-api chỉ dựa **active=true**, token có thể được sử dụng sai audience. Decorator cần yêu cầu **audience chứa orders-api** hoặc AS phải bảo đảm chỉ trả active=true cho caller thuộc đúng resource theo contract.

### 8.1. String và collection

AS có thể truyền aud dạng JSON string hoặc array theo profile/mapper. Sau khi map thành Java, giá trị có thể là:

~~~java
"orders-api"
List.of("orders-api", "other-api")
~~~

Không cast mù quáng thành String.

### 8.2. Missing aud

RFC 7662 không bắt buộc AS luôn trả aud. Nếu orders-api yêu cầu metadata này, hãy thống nhất contract với AS và **reject khi thiếu** thay vì tự gán audience mặc định.

### 8.3. Không dùng raw X-Audience header

Một header do Client tự gửi không thay đổi audience token đã được AS cấp. Không viết policy:

~~~java
if ("orders-api".equals(request.getHeader("X-Token-Audience"))) {
    // accept
}
~~~

### 8.4. Multi-audience token

Một token có aud gồm orders-api và payments-api có thể gây bề mặt replay rộng hơn. Khi có thể, Client xin token giới hạn resource theo [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707); RS vẫn enforce audience theo policy.

## 9. Expiration: có thể là Instant hoặc Unix epoch seconds

Một introspection response có:

~~~json
{
  "active": true,
  "exp": 1893489300
}
~~~

AS có thể đã kiểm thời hạn khi trả active, nhưng RS cần biết expiration để **áp policy** hoặc tính **cache TTL**.

### 9.1. Java claim type không cố định

**exp** có thể là **Instant** sau claim conversion trong Spring hoặc **Number** nếu dùng mapper khác. Không viết:

~~~java
Long expiry = verified.getAttribute("exp");
~~~

rồi coi đây là hợp đồng trên mọi version/implementation.

### 9.2. Điều kiện biên

~~~text
now < exp   -> chưa hết hạn
now = exp   -> hết hạn
now > exp   -> hết hạn
~~~

Theo chính sách có leeway, phải xác định rõ dung sai; không để clock skew vô hạn hoặc kéo dài token thiếu exp.

### 9.3. Exp là optional theo RFC, required theo policy

Nếu AS không trả exp nhưng AS–RS contract bảo đảm active có kiểm exp, ứng dụng có thể có chiến lược khác. Nhưng nếu decorator **bắt buộc exp**, thiếu field phải reject, không tự tạo expiration 24 giờ.

### 9.4. Không nhầm Unix seconds với milliseconds

Một số adapter trả epoch milliseconds; RFC 7662 dùng Number of seconds from epoch cho exp. Nếu dữ liệu kiểu sai, phải chuẩn hóa theo contract, không đoán bằng độ dài số.

## 10. Token type, issuer và scope: không tạo quyền vì những metadata mơ hồ

### 10.1. Token class

Resource Server chỉ nên nhận **access token** đúng profile. **token_type_hint=access_token** trong request RFC 7662 là gợi ý cho AS, không phải bằng chứng credential là access token.

Token refresh, authorization code hoặc ID token không được dùng thay access token ở protected API.

### 10.2. Issuer trust

Issuer có thể được xác định từ trusted configuration/AS connection; đừng dùng một trường iss không được kiểm chứng do Client tự gửi để chọn endpoint introspection tùy ý.

### 10.3. Scope

SpringOpaqueTokenIntrospector thường ánh xạ:

~~~text
scope: orders:read orders:write
  -> SCOPE_orders:read
  -> SCOPE_orders:write
~~~

Đây là **GrantedAuthority** để Spring kiểm authorization. Decorator có thể giữ các authorities gốc, thêm quyền tường minh từ verified metadata; không tự cấp ROLE_ADMIN từ scope name chứa “admin”.

### 10.4. Domain policy vẫn cần

Một token có SCOPE_orders:read có thể đọc order thuộc tenant-a nhưng không thuộc tenant-b. Scope không bao gồm thông tin ownership của mọi object.

## 11. Thiết kế decorator có thể kiểm thử

Các thuộc tính nên có:

- **Single delegate call:** introspect đúng một lần cho mỗi lần quyết định không có cache; không gọi AS hai lần vô ích.
- **No raw token mutation:** chuyển nguyên token đã trích; không trim/lowercase/split để đoán.
- **Fail closed:** delegate lỗi → không có principal mới.
- **Deterministic policy:** inject Clock, audience cố định; không lấy từ untrusted request.
- **Explicit schema:** kiểm kiểu aud, exp và required claims.
- **Principal consistency:** giữ name, attributes, authorities có kiểm soát.
- **Avoid privilege escalation:** quyền mới theo allowlist, không gán dựa trên input tùy ý.
- **Safe observability:** ghi outcome/error category, latency; không log token.
- **Version-aware APIs:** constructors/builders có thể khác Spring Security 5/6/7.
- **Separation of concerns:** audience/token validity tại trust boundary, domain ownership ở service.

### 11.1. Phương án đi từ đơn giản đến phức tạp

1. Nếu AS đã enforce mọi RS policy và scope mapping chuẩn đủ, dùng introspector chuẩn.
2. Nếu cần một check nhỏ, thêm decorator chỉ check đó.
3. Nếu cần mapping riêng, thêm một lớp mapping tường minh sau verification.
4. Nếu cần caching, thiết kế cache theo exp/revocation budget và policy version.
5. Nếu cần DPoP/mTLS, thêm sender-proof validation tại boundary thích hợp, không giả định wrapper giải quyết được.

### 11.2. Có thể bọc nhiều decorator

~~~text
SafeMetricsIntrospector(
  CacheIntrospector(
    AudienceAndExpiryIntrospector(
      StandardOpaqueTokenIntrospector
    )
  )
)
~~~

Đây là mô tả **cấu trúc**, không phải API Spring có sẵn. Thứ tự wrapper quan trọng: nếu cache nằm ngoài policy check và chứa principal đã qua policy cũ, thay đổi policy có thể không có hiệu lực tới khi cache invalidated. Ở các phần sau sẽ phân tích.

## 12. Mã Java hoàn chỉnh: bọc chuẩn rồi kiểm audience và exp

Ví dụ này xây **AudienceExpiryOpaqueTokenIntrospector**, triển khai interface giống delegate, có cấu hình **requiredAudience** và **Clock**. Nếu delegate đã xác minh token nhưng response không thỏa chính sách orders-api, wrapper từ chối trước khi Resource Server tạo Authentication tin cậy.

### 12.1. Lớp Java

~~~java
package example.orders.security;

import java.time.Clock;
import java.time.DateTimeException;
import java.time.Instant;
import java.util.Collection;
import java.util.Map;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceExpiryOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String requiredAudience;
    private final Clock clock;

    public AudienceExpiryOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate,
            String requiredAudience,
            Clock clock) {

        this.delegate = Objects.requireNonNull(delegate, "delegate");
        this.requiredAudience = Objects.requireNonNull(
                requiredAudience, "requiredAudience");
        this.clock = Objects.requireNonNull(clock, "clock");

        if (requiredAudience.isBlank()) {
            throw new IllegalArgumentException(
                    "requiredAudience must not be blank");
        }
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Step 1: authoritative token verification.
        // Neu token inactive hoac AS unavailable, delegate throw.
        OAuth2AuthenticatedPrincipal verified =
                delegate.introspect(token);

        // Step 2: read only verified metadata.
        Map<String, Object> attributes = verified.getAttributes();

        if (!hasAudience(attributes.get("aud"), requiredAudience)) {
            throw new BadOpaqueTokenException(
                    "Access token not intended for this resource");
        }

        Instant expiresAt = toInstant(attributes.get("exp"));
        if (expiresAt == null || !Instant.now(clock).isBefore(expiresAt)) {
            throw new BadOpaqueTokenException(
                    "Access token missing exp or no longer valid");
        }

        // Step 3: preserve original trusted principal and authorities.
        return verified;
    }

    private static boolean hasAudience(Object raw, String required) {
        if (raw instanceof String audience) {
            return required.equals(audience);
        }

        if (raw instanceof Collection<?> audiences) {
            return audiences.stream().anyMatch(required::equals);
        }

        return false;
    }

    private static Instant toInstant(Object raw) {
        if (raw instanceof Instant instant) {
            return instant;
        }
        try {
            if (raw instanceof Long seconds) {
                return Instant.ofEpochSecond(seconds);
            }
            if (raw instanceof Integer seconds) {
                return Instant.ofEpochSecond(seconds.longValue());
            }
        } catch (DateTimeException invalidValue) {
            // Fail closed on malformed/extreme timestamp.
            return null;
        }
        return null;
    }
}
~~~

### 12.2. Thứ tự có chủ đích

1. **delegate.introspect(token)**: AS/implementation chuẩn xác nhận token.
2. Lấy attributes từ **verified principal**, không phải thông tin Client tự gửi.
3. Kiểm audience.
4. Kiểm exp theo Clock.
5. Trả **chính principal đã được xác minh**; không tạo authorities hoặc identity mới.

Nếu delegate throw, phương thức dừng ngay. Không có đoạn code nào “cứu” token inactive bằng một principal dự phòng.

### 12.3. Phạm vi của ví dụ

Đây là policy **riêng cho RS có contract aud/exp bắt buộc**. RFC 7662 không yêu cầu AS luôn trả hai trường này. Với AS không cung cấp metadata tương ứng, phải thỏa thuận contract hoặc đổi chính sách validation; **không được gán aud hoặc exp giả để qua bước kiểm**.

### 12.4. Tại sao parse chỉ Instant/Long/Integer?

Đó là một lựa chọn **schema nghiêm ngặt** cho môi trường kiểm soát được. Một số AS/mapper có thể dùng loại số khác; production code cần đưa type normalization vào một lớp rõ ràng và thêm tests. Tránh tự gọi **toString()**, **Double.longValue()** hoặc suy đoán milliseconds vì có thể chấp nhận dữ liệu sai.

### 12.5. Không dùng sub làm audience

Audience là phạm vi Resource API; sub là subject. Kiểm sub tồn tại **không thể thay** kiểm aud. Một token user-42 dành cho payments-api không được dùng tại orders-api chỉ vì cùng subject.

### 12.6. Policy token class vẫn là trách nhiệm riêng

Ví dụ này giả định delegate/AS bảo đảm credential là **access token** phù hợp. Một refresh token không được biến thành access token bằng **token_type_hint=access_token**. Nếu AS có custom field **token_use**, chỉ kiểm nó khi có hợp đồng rõ về nguồn, kiểu và ý nghĩa.

### 12.7. Clock skew

Ví dụ từ chối tại **now >= exp**. Nếu cần leeway vì đồng hồ lệch, hãy chọn giá trị nhỏ và được phê duyệt theo token profile, áp thống nhất giữa AS và RS. Không tự thêm hàng giờ/ngày để che đồng hồ hệ thống sai.

## 13. Mở rộng wrapper: authority mapping có kiểm soát

Nhiều Resource API muốn đổi scope thành quyền domain. Spring introspector chuẩn thường tạo:

~~~text
scope: orders:read orders:write

GrantedAuthority:
  SCOPE_orders:read
  SCOPE_orders:write
~~~

Có thể bọc thêm một lớp mapping, nhưng **chỉ dựa trên authorities đã xác minh** và một bảng allowlist.

### 13.1. Mẫu ánh xạ tường minh

~~~text
SCOPE_orders:read   -> PERM_ORDER_VIEW
SCOPE_orders:write  -> PERM_ORDER_CREATE
SCOPE_orders:cancel -> PERM_ORDER_CANCEL
unknown scope       -> no custom permission
~~~

Đây là mapping **do app quyết định**, không phải hành vi mặc định của Spring Security.

### 13.2. Mã một lớp mapper riêng

~~~java
package example.orders.security;

import java.util.ArrayList;
import java.util.Collection;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersPermissionMappingIntrospector
        implements OpaqueTokenIntrospector {

    private static final Map<String, String> ALLOWLIST = Map.of(
        "SCOPE_orders:read", "PERM_ORDER_VIEW",
        "SCOPE_orders:write", "PERM_ORDER_CREATE",
        "SCOPE_orders:cancel", "PERM_ORDER_CANCEL"
    );

    private final OpaqueTokenIntrospector delegate;

    public OrdersPermissionMappingIntrospector(
            OpaqueTokenIntrospector delegate) {
        this.delegate = java.util.Objects.requireNonNull(delegate);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal verified = delegate.introspect(token);

        Collection<? extends GrantedAuthority> original =
                verified.getAuthorities();

        List<GrantedAuthority> result = new ArrayList<>(original);
        Set<String> existing = new HashSet<>();

        for (GrantedAuthority authority : original) {
            if (authority.getAuthority() != null) {
                existing.add(authority.getAuthority());
            }
        }

        for (GrantedAuthority authority : original) {
            String appPermission = ALLOWLIST.get(
                    authority.getAuthority());

            if (appPermission != null && existing.add(appPermission)) {
                result.add(new SimpleGrantedAuthority(appPermission));
            }
        }

        return new DefaultOAuth2AuthenticatedPrincipal(
                verified.getName(),
                verified.getAttributes(),
                List.copyOf(result));
    }
}
~~~

### 13.3. Áp mapping sau validation

Dùng cấu trúc:

~~~text
OrdersPermissionMappingIntrospector(
    AudienceExpiryOpaqueTokenIntrospector(
        SpringOpaqueTokenIntrospector
    )
)
~~~

Ở lần gọi introspect, wrapper ngoài cùng gọi wrapper policy; wrapper policy xác minh delegate và kiểm aud/exp; **chỉ sau đó** lớp mapper mới nhìn thấy principal được chấp nhận.

### 13.4. Giữ scopes gốc hay thay?

Ví dụ **giữ SCOPE_ authorities** và thêm PERM_ đã được duyệt. Nhờ vậy HTTP rules kiểm SCOPE_orders:read vẫn hoạt động.

Nếu thay toàn bộ authorities, cần migration plan và tests cho mọi endpoint/method đang kiểm SCOPE_. Không âm thầm thay đổi contract giữa các service.

### 13.5. Giới hạn bảo mật

Mapper đang **tin những GrantedAuthority delegate cung cấp**. Nếu delegate bị thay bằng fake implementation có ROLE_ADMIN do Client quyết định, wrapper không tự khắc phục được. Kiểm delegate provenance và Spring bean wiring là bắt buộc.

### 13.6. Không map role từ name/header

Sai:

~~~java
if (verified.getName().startsWith("admin")) {
    result.add(new SimpleGrantedAuthority("ROLE_ADMIN"));
}
~~~

Subject name không là nguồn role. Tương tự, HTTP **X-Role: ROLE_ADMIN** do Client gửi không có giá trị authorization.

## 14. Spring Boot wiring: đăng ký bean bọc introspector

Cách Spring nhận wrapper là một **OpaqueTokenIntrospector bean** hợp lệ.

### 14.1. Configuration với hai wrapper

~~~java
package example.orders.security;

import java.time.Clock;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class OpaqueIntrospectionConfiguration {

    @Bean
    Clock tokenValidationClock() {
        return Clock.systemUTC();
    }

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            IntrospectionSettings settings,
            Clock tokenValidationClock) {

        OpaqueTokenIntrospector standard =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(settings.uri())
                .clientId(settings.clientId())
                .clientSecret(settings.clientSecret())
                .build();

        OpaqueTokenIntrospector policy =
            new AudienceExpiryOpaqueTokenIntrospector(
                standard, "orders-api", tokenValidationClock);

        return new OrdersPermissionMappingIntrospector(policy);
    }
}
~~~

**IntrospectionSettings** là kiểu ứng dụng cần định nghĩa, ví dụ:

~~~java
package example.orders.security;

// Application-defined record; not a Spring Security built-in type.
public record IntrospectionSettings(
    String uri,
    String clientId,
    String clientSecret
) {}
~~~

Production cần thiết lập Spring configuration-properties binding, secret manager và validation cho các trường này.

### 14.2. SecurityFilterChain

~~~java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(HttpMethod.GET, "/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()));

        return http.build();
    }
}
~~~

Spring Boot có thể dùng OpaqueTokenIntrospector bean tự định nghĩa khi Resource Server được cấu hình phù hợp. **Kiểm tra đường bean thực tế**; nếu cấu hình DSL chọn một introspector khác hoặc nhiều filter chains có matchers chồng lấn, policy decorator có thể không được áp cho route bạn mong muốn.

### 14.3. Không phải tạo ba beans trùng kiểu

Ví dụ tạo **standard**, **policy**, **mapped** làm các biến cục bộ; chỉ export **một OpaqueTokenIntrospector bean** cuối cùng. Điều này giảm nguy cơ Spring chọn nhầm bean vì có nhiều candidates.

### 14.4. Có thể explicit chọn introspector

Trong các phiên bản Spring có DSL phù hợp, có thể truyền bean theo cấu hình opaque token nếu muốn xác định rõ implementation. Kiểm API version và tránh tạo vòng phụ thuộc bean.

### 14.5. Không đặt mã bí mật trong docs/source

~~~yaml
# Giá trị minh họa, không phải credential thật.
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.vn/oauth2/introspect
          client-id: orders-rs
          client-secret: REPLACE_WITH_SECRET_REFERENCE
~~~

Nếu dùng custom bean, hãy chọn một nguồn config rõ ràng thay vì hai cơ chế cùng cấu hình khác endpoint/credential. Credential nên được nạp an toàn và xoay vòng theo policy.

### 14.6. CSRF/CORS và scope

Cấu hình trên minh họa opaque token và HTTP scope guards; production cần đánh giá **CSRF đối với cookies/session**, CORS đối với browser preflight, route methods còn lại và domain ownership. Không vô hiệu hóa mọi lớp bảo vệ chỉ để ví dụ chạy được.

## 15. Kiểm tra bean wiring và đường validation thực tế

Một custom introspector có code đúng nhưng **không được gọi** vẫn không bảo vệ hệ thống.

### 15.1. Những lỗi cấu hình thường gặp

- Một OpaqueTokenIntrospector khác được đăng ký sau bởi auto-config.
- Có **@Primary**, qualifier hoặc bean name chọn sai.
- Một SecurityFilterChain matching /orders/** không dùng opaque introspection.
- Đường public API bypass gateway/resource-server filter.
- Một environment dùng cấu hình JWT hoặc mock profile thay opaque pipeline.
- AOP/method security không được bật dù endpoint tin nó đã bảo vệ quyền.

### 15.2. Kỹ thuật xác minh không lộ credential

Có thể ghi event metrics **policy_wrapper_invoked** hoặc dùng test double verify invocation. **Không cần log raw token** để chứng minh wrapper được gọi.

### 15.3. Test configuration drift

Test một request có AS active=true nhưng **aud=payments-api** phải bị orders-api từ chối. Nếu nó qua được, có thể wrapper không được dùng hoặc policy không thực thi.

### 15.4. Không dùng production fallback

Một profile test khai báo bean:

~~~java
@Bean
OpaqueTokenIntrospector testOnlyIntrospector() {
    return token -> fakeAuthenticatedPrincipal();
}
~~~

chỉ được dùng trong test context được cô lập. Không triển khai cùng bean đó ở production khi AS không khả dụng.

## 16. Failure taxonomy: delegate exception và policy exception

Một decorator cần bảo toàn **ngữ nghĩa lỗi** để không nhầm invalid token với sự cố AS.

| Tình huống | Nơi phát hiện | Wrapper nên làm |
|---|---|---|
| Token không tồn tại | AS/delegate | Propagate invalid token |
| AS active=false | AS/delegate | Không trả principal |
| Token expired theo AS | AS/delegate | Không trả principal |
| Aud sai orders-api | Wrapper policy | Reject token theo RS policy |
| exp thiếu khi RS require | Wrapper policy | Reject |
| Scope thiếu route cần | HTTP/method authorization | 403 hoặc policy equivalent |
| Order không thuộc user | Domain authorization | Deny object |
| AS timeout/5xx | Delegate/HTTP layer | Propagate unavailable; fail closed |
| RS caller credential bị AS từ chối | Delegate/AS | Xử lý integration identity failure |
| TLS certificate/hostname lỗi | HTTP transport | Không dùng response |
| Metadata malformed | Delegate/mapper/policy | Không tạo trusted principal |
| DPoP/mTLS proof sai | Sender-proof validator | Reject; không downgrade |
| Cache positive entry đã hết TTL | Cache layer | Không trả principal cũ |

### 16.1. Không catch-all thành BadOpaqueTokenException

Sai:

~~~java
try {
    return delegate.introspect(token);
} catch (Exception e) {
    throw new BadOpaqueTokenException("Token invalid");
}
~~~

Điều này có thể biến **AS outage** thành “user token invalid”, khiến alerts, retry và UX sai. Cần giữ taxonomy của delegate; nếu muốn map lỗi riêng theo API contract, dùng một exception strategy được test, không nuốt nguyên nhân.

### 16.2. Tuyệt đối không fail open

Đặc biệt nguy hiểm:

~~~java
try {
    return delegate.introspect(token);
} catch (Exception e) {
    return new DefaultOAuth2AuthenticatedPrincipal(
        "fallback",
        Map.of("sub", "fallback"),
        List.of(new SimpleGrantedAuthority("ROLE_USER")));
}
~~~

Nếu AS bị lỗi hoặc token giả, attacker vẫn nhận một principal authenticated. Không dùng ở production.

### 16.3. 401, 403, 503 là ba loại tình huống

- **401 invalid_token:** credential bị AS/policy xác định không hợp lệ.
- **403 insufficient_scope:** token hợp lệ nhưng thiếu quyền cho thao tác.
- **5xx/503 theo thiết kế:** không thể xác minh token do hạ tầng không khả dụng.

**Không khẳng định Spring tự trả 503** cho mọi introspection exception. Cần cấu hình AuthenticationEntryPoint/exception mapping đúng Spring version và kiểm thử. Tuyệt đối không cho request đi qua nếu chưa xác minh.

### 16.4. Không echo raw token trong lỗi

Không đưa raw access token, Authorization header, RS Client secret hoặc toàn bộ introspection response vào exception message, HTTP error_description, metrics label hoặc log event.

## 17. Unit tests cho policy wrapper

Sử dụng **stub delegate chỉ trong test**. Mục tiêu là kiểm: delegate được gọi đúng, result đúng aud/exp được chấp nhận, dữ liệu sai bị từ chối và không có principal fallback.

### 17.1. Clock giả và helper test

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

import static org.junit.jupiter.api.Assertions.*;

class AudienceExpiryOpaqueTokenIntrospectorTest {

    private static final Clock CLOCK = Clock.fixed(
        Instant.parse("2030-01-01T00:00:00Z"), ZoneOffset.UTC);

    private static OAuth2AuthenticatedPrincipal principal(
            Object aud, Object exp) {

        Map<String, Object> attributes = new java.util.HashMap<>();
        attributes.put("sub", "user-42");
        if (aud != null) {
            attributes.put("aud", aud);
        }
        if (exp != null) {
            attributes.put("exp", exp);
        }

        return new DefaultOAuth2AuthenticatedPrincipal(
            "user-42",
            attributes,
            List.of(new SimpleGrantedAuthority("SCOPE_orders:read")));
    }

    private static AudienceExpiryOpaqueTokenIntrospector wrap(
            OpaqueTokenIntrospector delegate) {
        return new AudienceExpiryOpaqueTokenIntrospector(
            delegate, "orders-api", CLOCK);
    }

    @Test
    void acceptsValidAudienceAndExpiry() {
        OpaqueTokenIntrospector delegate = token ->
            principal(List.of("orders-api"),
                Instant.parse("2030-01-01T00:05:00Z"));

        OAuth2AuthenticatedPrincipal result =
            wrap(delegate).introspect("TEST_ONLY_TOKEN");

        assertEquals("user-42", result.getName());
        assertTrue(result.getAuthorities().stream()
            .anyMatch(a -> "SCOPE_orders:read".equals(a.getAuthority())));
    }

    @Test
    void rejectsOtherAudience() {
        OpaqueTokenIntrospector delegate = token ->
            principal(List.of("payments-api"),
                Instant.parse("2030-01-01T00:05:00Z"));

        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(delegate).introspect("TEST_ONLY_TOKEN"));
    }

    @Test
    void rejectsAtExpirationBoundary() {
        OpaqueTokenIntrospector delegate = token ->
            principal("orders-api",
                Instant.parse("2030-01-01T00:00:00Z"));

        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(delegate).introspect("TEST_ONLY_TOKEN"));
    }

    @Test
    void propagatesDelegateFailure() {
        OpaqueTokenIntrospector delegate = token -> {
            throw new BadOpaqueTokenException("inactive");
        };

        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(delegate).introspect("TEST_INVALID_TOKEN"));
    }
}
~~~

### 17.2. Vì sao unit tests không đủ?

Stub delegate có thể trả principal hợp lệ cho **mọi chuỗi token**; trong test này đó là chủ ý để tách policy. Unit test **không chứng minh** kết nối AS, caller authentication, TLS hoặc active=false behavior.

### 17.3. Test chỉ gọi delegate một lần

~~~java
java.util.concurrent.atomic.AtomicInteger calls =
    new java.util.concurrent.atomic.AtomicInteger();

OpaqueTokenIntrospector delegate = token -> {
    calls.incrementAndGet();
    return principal("orders-api",
        Instant.parse("2030-01-01T00:05:00Z"));
};

wrap(delegate).introspect("TEST_TOKEN");

assertEquals(1, calls.get());
~~~

Ví dụ nằm trong test class mục 17.1. Nếu decorator gọi delegate nhiều lần, latency và AS load có thể nhân lên; cần test đặc biệt với multiple decorators.

### 17.4. Test original principal preserved

Vì wrapper mục 12 chỉ validate, kết quả nên chính là **verified principal** do delegate trả. Test bằng **assertSame(original, result)** để phát hiện việc vô tình thay name, claims hoặc authorities.

### 17.5. Test missing/wrong claim types

~~~text
aud=null -> reject
aud=123 -> reject
aud=["payments-api"] -> reject
aud=["orders-api"] -> allow if exp valid
exp=null -> reject
exp="2030-01-01" -> reject under strict schema
exp=now -> reject
exp before now -> reject
exp Long unix-seconds in future -> allow
exp extreme/out-of-range -> reject
~~~

## 18. Unit tests cho authority mapper

Lớp **OrdersPermissionMappingIntrospector** mục 13 chỉ thêm permissions từ exact SCOPE_ authority.

### 18.1. Read không thành write

~~~java
OpaqueTokenIntrospector delegate = token ->
    new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        Map.of("sub", "user-42"),
        List.of(new SimpleGrantedAuthority("SCOPE_orders:read")));

OAuth2AuthenticatedPrincipal mapped =
    new OrdersPermissionMappingIntrospector(delegate)
        .introspect("TEST_TOKEN");

assertTrue(mapped.getAuthorities().stream()
    .anyMatch(a -> "PERM_ORDER_VIEW".equals(a.getAuthority())));

assertFalse(mapped.getAuthorities().stream()
    .anyMatch(a -> "PERM_ORDER_CREATE".equals(a.getAuthority())));
~~~

Đoạn này là mẫu trong JUnit test, cần imports phù hợp. Test không trực tiếp bao gồm aud/exp vì mapper được **bọc ngoài** policy wrapper trong composition production.

### 18.2. Unknown scope không tạo custom permission

~~~java
OpaqueTokenIntrospector delegate = token ->
    new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        Map.of("sub", "user-42"),
        List.of(new SimpleGrantedAuthority(
            "SCOPE_orders:super-admin")));

OAuth2AuthenticatedPrincipal mapped =
    new OrdersPermissionMappingIntrospector(delegate)
        .introspect("TEST_TOKEN");

assertFalse(mapped.getAuthorities().stream()
    .anyMatch(a -> a.getAuthority().startsWith("PERM_")));
~~~

**Lưu ý:** lớp mapper ví dụ vẫn giữ SCOPE_orders:super-admin gốc. Đừng dùng wildcard hoặc prefix matcher để cấp quyền không mong muốn; nếu ứng dụng cần từ chối unknown scopes hoàn toàn, bổ sung bước validation riêng.

### 18.3. Test duplicate prevention

Delegate có thể đã trả **PERM_ORDER_VIEW** do một trusted mapping layer khác; wrapper không nên tạo duplicate authority mới. Bộ kiểm **existing.add(...)** trong ví dụ mục 13 xử lý duplication theo authority string.

### 18.4. Test privilege escalation

Thêm các unit tests:

- Không map SCOPE_orders:read thành PERM_ORDER_CANCEL.
- Không cấp ROLE_ADMIN từ subject name.
- Không dùng HTTP X-Role/X-Scope để tạo authority.
- Không thêm quyền cho scope không nằm trong allowlist.
- Không thay original sub/client_id/issuer metadata khi copy principal.

## 19. MockMvc: có hai mục tiêu kiểm thử khác nhau

### 19.1. Test controller/authorization bằng opaqueToken()

~~~java
mvc.perform(get("/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
~~~

**Spring Security Test opaqueToken() helper** dùng để đưa một principal/authentication giả vào test context. Nó **không xác minh HTTP AS introspection** và cũng **không chứng minh decorator thực sự được Spring sử dụng**.

### 19.2. Test thiếu quyền

~~~java
mvc.perform(get("/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_profile:read"))))
    .andExpect(status().isForbidden());
~~~

Nếu trả 200 khi route đáng ra yêu cầu orders:read, cần kiểm SecurityFilterChain matcher và method security. Nếu domain fixtures không cho phép thao tác, 403 có thể xuất hiện vì ownership rule chứ không chỉ scope; test cần cô lập nguyên nhân.

### 19.3. Test đường filter thật

Gửi raw Authorization header:

~~~java
mvc.perform(get("/test/me")
        .header(HttpHeaders.AUTHORIZATION,
                "Bearer TEST_ONLY_OPAQUE_TOKEN"))
    .andExpect(status().isOk());
~~~

Trong test context, cài Spring Security filters thật và **mock OpaqueTokenIntrospector bean** trả verified-like principal cho synthetic token. Xác minh bean wrapper được gọi và token chuyển nguyên giá trị.

Đây là **filter integration test**, chưa kiểm AS HTTP; tầng AS integration cần riêng.

### 19.4. Khi cần test đúng code production

Có thể dùng TestConfiguration khởi tạo **AudienceExpiryOpaqueTokenIntrospector(delegateTest, audience, fixedClock)** thay vì mock thẳng wrapper. Nhờ đó kiểm được wrapper/bean composition trong filter chain, không chỉ code controller.

### 19.5. Không đưa test bean vào production

Một fake introspector trả ROLE_ADMIN vô điều kiện chỉ được tồn tại trong test profile. Không phụ thuộc vào “developer sẽ nhớ tắt mock” như một hàng rào bảo mật duy nhất; có config/test bảo đảm production application không khởi tạo bean này.

## 20. Integration tests với HTTP introspection endpoint

Sau unit tests và MockMvc, cần test **SpringOpaqueTokenIntrospector** gọi AS thật hoặc mock HTTP server có kiểm soát.

### 20.1. Test response active=true

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Trong test lâu dài, không dùng exp cố định nếu nó có thể nằm trong quá khứ so với ngày chạy; dùng test Clock hoặc tạo exp tương đối.

### 20.2. Test response active=false

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

Kỳ vọng: delegate từ chối, wrapper không tạo principal và Resource API không xử lý như authenticated.

### 20.3. Các trường hợp bắt buộc

1. AS trả active=true + aud/exp hợp lệ.
2. AS trả active=false.
3. AS trả 401/403 với **RS introspection caller credential** sai.
4. AS trả 500/timeout.
5. AS TLS trust/hostname lỗi.
6. AS response thiếu active hoặc malformed JSON.
7. AS response không có aud/exp khi RS require.
8. AS response aud=payments-api.
9. AS response exp đã qua.
10. Token bị revoke trước exp.
11. Token thuộc class khác access token theo contract.
12. Scope mappings chỉ cấp authorities tương ứng.
13. Positive cache có TTL đúng (nếu đã bật).
14. Sender constraint proof không bị bỏ qua (nếu token profile áp dụng).
15. Logs/traces không có raw access token hoặc RS Client secret.

### 20.4. AS stub phải có negative fixtures

Nếu stub luôn trả active=true, integration test không phát hiện đường inactive/revoked. Mỗi status/error branch cần fixture riêng và assert **không có authenticated principal**.

### 20.5. Phân loại lỗi tích hợp

Một 401 từ **AS introspection endpoint** cho RS caller sai là lỗi RS/AS integration credential, khác 401 **RS trả cho Client** vì end-user access token invalid. Instrument metrics riêng để tránh false token-expiration alerts.

## 21. Caching wrapper: điểm đặt cache rất quan trọng

Trong opaque token validation, introspection thường là một network call. Bọc thêm cache có thể tăng hiệu năng nhưng phải kiểm soát **revocation lag, expiration và policy changes**.

### 21.1. Ba cách sắp wrapper

**A. Cache kết quả đã kiểm RS policy:**

~~~text
Cache(
  AudienceExpiryPolicy(
    StandardIntrospector
  )
)
~~~

Cache giữ principal đã qua policy. Nhanh khi hit, nhưng policy thay đổi có thể khiến cached principal theo policy cũ vẫn được dùng cho tới invalidation. **Cache key hoặc namespace phải gắn policy version**, TTL ngắn và có eviction khi đổi rules.

**B. Cache kết quả AS chuẩn, recheck RS policy mỗi request:**

~~~text
AudienceExpiryPolicy(
  Cache(
    StandardIntrospector
  )
)
~~~

Lớp policy chạy lại trên cache hit và có thể áp audience/exp rules mới. Tuy nhiên, **AS active state vẫn có thể stale**, và cache cần tenant/issuer/caller scoping thích hợp.

**C. Cache sau authority mapping:**

~~~text
Cache(
  PermissionMapping(
    AudienceExpiryPolicy(
      StandardIntrospector
    )
  )
)
~~~

Cache có PERM_ authority từ policy cũ. Cần invalidation theo mapping version/role changes.

Không có một cách duy nhất cho mọi hệ thống; mục tiêu là **không kéo dài token life** hoặc áp policy đã lỗi thời vượt ngân sách chấp nhận được.

### 21.2. TTL không vượt exp

Một công thức minh họa:

~~~text
remaining = token_exp - now
ttl = max(0, min(max_positive_ttl, remaining - safety_margin))
~~~

Nếu AS không trả exp, không tự cho cache tồn tại vô hạn. TTL/refresh policy cần được AS và RS thống nhất.

### 21.3. Cache key phải bảo vệ credential

Không dùng:

~~~text
redis-key = "Bearer:" + rawAccessToken
~~~

Có thể dùng:

~~~text
HMAC-SHA256(cache_secret, raw_access_token)
 + trusted_issuer_id
 + resource_audience
 + introspection_caller_context
 + policy_version
~~~

Ghép bằng encoding không nhập nhằng. Không đưa raw token, token prefix hay HMAC key vào logs.

### 21.4. Thông tin cache phải gắn với đúng trust context

Nếu một token đã được introspect ở orders-api, không tự dùng verified metadata ở payments-api. AS có thể phân quyền introspection theo caller/resource; cache key phải phản ánh điều đó.

### 21.5. Cache active=true là ảnh chụp trạng thái

~~~text
t0  AS active=true, RS cache result.
t1  AS revoke token.
t2  Cache hit có thể vẫn cho phép trong TTL.
t3  TTL hết -> AS active=false -> reject.
~~~

Thời gian từ revoke tới reject là **revocation lag** cần đo và chấp thuận theo risk budget. Các API nhạy cảm có thể cần TTL rất ngắn hoặc cơ chế invalidation/recheck.

### 21.6. Không dùng stale cache để fail open

Nếu AS mất kết nối:

- Có **verified cache entry còn TTL theo policy**: sử dụng nếu được thiết kế chấp nhận.
- Entry hết TTL: không tự gia hạn.
- Không có entry: từ chối/không xác minh được; không tạo principal mới.
- AS timeout không tương đương token inactive; error classification cần giữ riêng.

### 21.7. Đừng cache theo sub

Hai tokens của cùng user có thể có scopes, audience và expiration khác nhau. Cache theo subject sẽ gây quyền của Token A lây sang Token B. Cache theo **token fingerprint và context**, không dùng subject như đại diện token.

## 22. Sender-constrained access token: DPoP và mTLS không chỉ là claim

Một wrapper đọc metadata **cnf** từ AS có thể biết token đã được gắn với khóa/chứng thư nào. Tuy nhiên, **đọc metadata trong principal không chứng minh Client hiện tại có private key**.

### 22.1. DPoP-bound opaque token

Một Client có thể trình:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: DPoP <DPOP_BOUND_ACCESS_TOKEN>
DPoP: <SIGNED_DPOP_PROOF_JWT>
~~~

Introspection response có thể có:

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

Theo [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449), resource endpoint cần một **DPoP validation component** để kiểm:

1. Chữ ký và thuật toán DPoP proof.
2. Public key/JWK thumbprint khớp **cnf.jkt** đã xác minh.
3. **htm** khớp HTTP method.
4. **htu** khớp URI phù hợp sau trusted proxy handling.
5. **ath** gắn proof với đúng raw access token.
6. **iat**, **jti**, nonce và replay policy.
7. Audience, expiration, scopes và domain authorization.

**Không khẳng định cấu hình .oauth2ResourceServer(...opaqueToken(...)) mặc định hỗ trợ toàn bộ DPoP**; đường Bearer opaque Resource Server cần các thành phần xử lý scheme/proof tương ứng.

### 22.2. mTLS-bound access token

AS có thể trả:

~~~json
{
  "active": true,
  "cnf": {
    "x5t#S256": "<CERTIFICATE_THUMBPRINT>"
  }
}
~~~

RS cần xác minh Client certificate được trình trên TLS connection đáng tin và so thumbprint. Chỉ đọc field cnf.x5t#S256 từ principal không đủ.

### 22.3. Không downgrade

Nếu token do AS cấp với sender constraint nhưng request thiếu/sai proof, không được xem nó như một Bearer access token bình thường để tiếp tục authentication. Một decorator kiểm aud/exp không thể thay điều kiện đó.

### 22.4. Cache và per-request proof

Cache introspection có thể ghi nhớ metadata token, nhưng **DPoP proof và replay jti** vẫn cần xác minh/ghi nhận cho từng request. Hai cache có mục đích và freshness riêng.

### 22.5. Gateway offloading

Nếu Gateway kiểm DPoP/mTLS thay backend, phải bảo đảm kênh Gateway–RS được xác thực, backend không có public bypass, untrusted identity headers bị strip/overwrite, và actor/scope/aud context được truyền với integrity phù hợp.

## 23. Observability wrapper: đo lỗi mà không log token

Decorator là nơi thuận tiện để đo latency và phân loại lỗi, nhưng cũng là nơi **dễ làm rò credential nhất** vì tham số introspect(String token) là raw secret.

### 23.1. Log sai

~~~java
@Override
public OAuth2AuthenticatedPrincipal introspect(String token) {
    log.info("About to introspect token={}", token);
    return delegate.introspect(token);
}
~~~

Không ghi token value, prefix/suffix, header Authorization hoặc request body chứa token vào debug/trace.

### 23.2. Safe structured event

~~~json
{
  "event": "opaque_introspection_validation",
  "service": "orders-api",
  "request_id": "req-22a1",
  "trusted_as_id": "primary-as",
  "policy_version": "orders-token-v3",
  "result": "wrong_audience",
  "duration_ms": 23,
  "cache_hit": false
}
~~~

Ví dụ chỉ dùng metadata được phép. Đừng thêm user ID/client_id nếu chưa có lý do privacy/audit chính đáng.

### 23.3. Đo những gì?

| Metric | Ý nghĩa |
|---|---|
| introspection_requests_total | Số lần delegate gọi AS |
| introspection_latency | Độ trễ đường xác minh |
| introspection_outcome | active/invalid/upstream error theo enum |
| audience_validation_failure | Số token sai aud |
| expiration_policy_failure | exp thiếu/hết hạn/invalid schema |
| authority_mapping_unknown_scope | Scope không có custom permission |
| cache_positive_hit_ratio | Hiệu quả positive cache |
| cache_stale_rejection_total | Cache entry bị từ chối vì exp/policy |
| as_timeout_total | Availability AS |
| authz_denied_scope_total | HTTP/method permission failures |

Giữ metric label cardinality thấp. Không dùng raw token, HMAC secret, full JWT proof, sub hoặc URL chứa token làm label.

### 23.4. Khi cần correlation giữa nhiều lỗi

Ưu tiên request ID/trace ID độc lập token. Nếu thực sự cần nhóm sự kiện theo một token trong sự cố, cân nhắc HMAC fingerprint do hệ thống nội bộ tạo, phân quyền truy cập, TTL và quy tắc xóa; không dùng raw token hoặc unsalted hash như ID công khai.

### 23.5. Có thể thêm decorator metrics?

Có, nhưng phải phân loại exception an toàn. Ví dụ pseudocode:

~~~java
@Override
public OAuth2AuthenticatedPrincipal introspect(String token) {
    long start = clock.monotonicNanos(); // PSEUDOCODE: abstraction app
    try {
        OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);
        metrics.increment("verified");
        return principal;
    } catch (BadOpaqueTokenException invalid) {
        metrics.increment("invalid_token");
        throw invalid;
    } catch (RuntimeException unavailableOrOther) {
        metrics.increment("upstream_or_internal_error");
        throw unavailableOrOther;
    } finally {
        metrics.recordLatency(clock.monotonicNanos() - start);
    }
}
~~~

**Đây là pseudocode**, không phải Clock API Java thật; Java **Clock** không có monotonicNanos(). Trong production có thể dùng **System.nanoTime()** cho đo duration và một metrics abstraction chuẩn. Không dùng log câu exception nếu message có thể chứa raw headers/body; sanitize nguồn.

### 23.6. Kiểm soát các nguồn log ngoại vi

- Spring HTTP client wire logs.
- Reverse proxy/WAF request capture.
- Distributed tracing URL/headers/baggage.
- APM automatic request body capture.
- Exception reporters với request snapshot.
- CI test logs, screenshots, HAR support bundles.
- Redis/cache observability và database slow query logs.

**Không log ở decorator không có nghĩa mọi hệ thống bên dưới đều không log token.**

## 24. Case study 1: orders-api cần kiểm audience

### 24.1. Bối cảnh

~~~text
AS: auth.example.vn
RS: orders-api
Token: opaque Bearer
Standard introspector: SpringOpaqueTokenIntrospector
Extra rule: aud includes orders-api
Required metadata: exp
Scope: orders:read / orders:write
Domain: tenant + ownership
~~~

### 24.2. Access token đúng resource

Client gửi Bearer AT; AS trả:

~~~json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Trong một bối cảnh mà **Clock.now < exp**, delegate tạo principal; decorator aud/exp pass; mapping có thể bổ sung PERM_ORDER_VIEW. GET /orders/123 còn phải kiểm order thuộc subject/tenant.

### 24.3. Token sai resource

AS có thể vẫn trả active=true cho token với:

~~~json
{
  "active": true,
  "scope": "payments:read",
  "aud": ["payments-api"],
  "exp": 1893489300
}
~~~

Decorator **từ chối**, không map thành quyền orders-api dù token active. Từ chối này nên có test integration; nếu request vẫn vào được controller, kiểm bean wiring.

### 24.4. Thiếu exp

Vì orders-api contract yêu cầu exp, wrapper từ chối. Không tự đặt exp +24h để “tương thích” AS response; sửa AS contract hoặc policy một cách chính thức.

### 24.5. Đủ scope nhưng sai order

Một token orders:read cho user-42 không thể đọc order của tenant-b nếu user không có quyền. Decorator không thay domain authorization.

### 24.6. Bài học

**Bọc introspector chuẩn** giúp bổ sung một chính sách quan trọng mà không tự viết lại HTTP introspection. Nhưng authorization trên resource vẫn nằm ở service/data boundary.

## 25. Case study 2: AS outage và fallback nguy hiểm

### 25.1. Tình huống

Orders-api đang chạy ổn định; AS introspection endpoint đột ngột timeout.

~~~text
Client -> Bearer token -> Policy wrapper
   -> Standard introspector -> AS timeout
~~~

### 25.2. Cách sửa sai

Một developer viết:

~~~java
catch (Exception e) {
    return new DefaultOAuth2AuthenticatedPrincipal(
        "offline-user",
        Map.of("sub", "offline-user"),
        List.of(new SimpleGrantedAuthority("SCOPE_orders:read")));
}
~~~

Khi AS mất kết nối, **token ngẫu nhiên của attacker** có thể trở thành authenticated principal. Đây là **fail-open authentication bypass**.

### 25.3. Hành vi an toàn

- Propagate unavailable exception; không trả principal giả.
- Nếu có verified cache entry còn TTL và theo policy cho phép, có thể dùng.
- Nếu cache hết TTL hoặc không có entry, fail closed.
- Phân loại metrics/alerts **AS timeout** khác **invalid token**.
- Không echo raw token trong error response.
- Khôi phục AS HA hoặc giảm tải bằng bounded cache/single-flight, không bỏ xác thực.

### 25.4. Không mặc định mọi lỗi là 401

AS không phản hồi không chứng minh access token inactive. HTTP error mapping có thể là 5xx/503 theo sản phẩm; Spring Security default exceptions có thể xử lý khác tùy phiên bản. Dù trả mã nào, request **không được phục vụ như đã authenticated** khi thiếu verified state.

### 25.5. Test bắt buộc

Một integration test AS timeout phải xác nhận **controller/domain operation không được gọi** và **không có trusted Authentication mới**. Có thể sử dụng fake clock/cache để test nhánh verified cache còn hạn.

## 26. Case study 3: thay policy mapping khi cache vẫn còn

### 26.1. Vấn đề

Version v1:

~~~text
SCOPE_orders:write -> PERM_ORDER_CREATE
SCOPE_orders:write -> PERM_ORDER_CANCEL
~~~

Sau security review, v2 bỏ quyền cancel:

~~~text
SCOPE_orders:write -> PERM_ORDER_CREATE
SCOPE_orders:cancel -> PERM_ORDER_CANCEL
~~~

Nếu RS cache principal đã map từ v1:

~~~text
Token T1 -> Cached authorities include PERM_ORDER_CANCEL
~~~

thì user có thể tiếp tục được hưởng quyền cancel cho tới khi cache bị invalidated, dù code mới đã áp mapping v2.

### 26.2. Cách phòng

- Namespace cache theo **mapping policy version**.
- Invalidate cached principals khi đổi policy.
- Không lưu authorities vĩnh viễn theo subject.
- Giới hạn TTL bằng exp và revocation budget.
- Có deployment test để chắc v1 cache không qua v2.
- Nếu cần, cache metadata AS đã verified rồi **re-map trên mỗi request** với v2.

### 26.3. Những quyền nhạy cảm

Đối với export dữ liệu lớn, impersonation hoặc xóa records, có thể cần permission service/revalidation mới ngay trước side effect, thay vì dựa hoàn toàn vào cache token. Quyết định phụ thuộc threat model và latency budget.

### 26.4. Bài học

Một decorator có thể đúng lúc viết code nhưng trở nên **sai do lifecycle của cache và policy**. Cần kiểm cả **tính mới của quyết định**, không chỉ logic map scope.

## 27. Case study 4: client_credentials bị coi là end-user

### 27.1. Introspection response

~~~json
{
  "active": true,
  "client_id": "warehouse-sync",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Token theo client_credentials có thể không mang end-user **sub**; hoặc sub đại diện workload theo AS profile.

### 27.2. Lỗi thiết kế

Một decorator user-only yêu cầu sub nhưng được áp chung cho mọi workload token; nó gây false reject. Ngược lại, một API cần user delegation lại chấp nhận token Client-only như user vì getName() luôn tồn tại.

### 27.3. Thiết kế phù hợp

- Xác định loại subject/grant được AS bảo đảm.
- Dùng separate security policy/endpoint/profile cho user token và workload token nếu cần.
- Không tự suy end-user từ client_id.
- Nếu API cần delegated user, yêu cầu trusted user-subject metadata.
- Không cấp ROLE_ADMIN cho workload chỉ vì client_id chứa chuỗi “internal”.

### 27.4. Bài học

Decorator kiểm “required subject” phải là **policy theo API**, không phải quy tắc OAuth 2.0 phổ quát.

## 28. Những anti-pattern khi bọc introspector chuẩn

| Anti-pattern | Rủi ro | Cách làm đúng |
|---|---|---|
| Không gọi delegate | Chấp nhận token giả | Delegate authoritative verification |
| Catch-all rồi return principal | Fail-open authentication | Propagate failures |
| Catch timeout rồi coi active=false | Sai phân loại lỗi | Preserve unavailable error |
| Gọi delegate hai lần mỗi request | Tăng latency/tải AS | One authoritative call |
| Tin token length/prefix | Token giả được nhận | AS status |
| Đọc unverified JWT payload | Claim spoofing | Verify trước khi dùng |
| Đọc X-Audience từ Client | Cross-resource reuse | Trusted aud claim/AS policy |
| Bỏ token class check | Refresh token confusion | AS–RS access token contract |
| Đọc role từ HTTP X-Role | Privilege escalation | Trusted role policy |
| Map SCOPE_orders:read thành admin | Overprivilege | Exact allowlist |
| Map scope bằng substring | Quyền sai do tên gần giống | Exact match |
| Missing exp thì +24h | Kéo dài token không có căn cứ | Strict contract/fail closed |
| Wrong aud vẫn return principal | Cross-resource replay | Audience check |
| Cache theo sub | Quyền của token khác bị dùng lại | Token fingerprint/context key |
| Cache không theo policy version | Old permissions sau deploy | Invalidate/version |
| Cache vượt token exp | Expired token còn dùng được | TTL bounded by exp |
| AS outage thì extend stale cache | Fail open qua cache | Bounded TTL, no blind extension |
| Log raw token để debug | Credential leakage | Safe event schema |
| Log toàn bộ principal attributes | Exposure of PII/claims | Allowlist diagnostics |
| Multiple beans chọn nhầm | Policy wrapper không chạy | Test actual Spring bean wiring |
| Nhiều FilterChains không review | Protected route bypass | Explicit matchers/tests |
| DPoP token chấp nhận như Bearer | Bypass sender binding | Proof validation/no downgrade |
| Chỉ test opaqueToken() mock | Không test wrapper/AS | Unit + HTTP integration |
| Dùng blocking introspector ở WebFlux | Nghẽn reactive event loop | Reactive counterpart |
| Dùng một wrapper cho mọi grant | Sai user/workload policy | Token profile separation |

### 28.1. “Custom” không nghĩa là tùy ý cấp quyền

Custom introspector có thể thêm metadata/policy đã được kiểm chứng, nhưng không được tự tạo một authorization system không có nguồn tin cậy.

### 28.2. Phân biệt authentication và authorization bug

Nếu custom introspector chấp nhận bất kỳ token nào, đó là **authentication bypass**. Nếu token hợp lệ nhưng orders:read được map thành ROLE_ADMIN, đó là **authorization privilege escalation**. Đều phải chặn; test đúng tầng.

## 29. Ma trận kiểm thử decorator và Resource Server

| Tình huống | Kỳ vọng |
|---|---|
| Delegate trả principal hợp lệ | Wrapper tiếp tục kiểm policy |
| Delegate throw invalid_token | Wrapper không trả principal |
| Delegate AS timeout | Fail closed, giữ phân loại lỗi |
| AS active=false | Không trusted principal |
| Token không tồn tại | Reject |
| Token expired ở AS | Reject |
| Token sai access-token class | AS/RS contract từ chối |
| token_type_hint=access_token nhưng là refresh token | Không bị đánh lừa |
| Aud đúng dạng String | Pass nếu exp hợp lệ |
| Aud đúng trong Collection | Pass nếu exp hợp lệ |
| Aud dạng Number | Reject |
| Aud thiếu | Reject khi required |
| Aud payments-api trên orders-api | Reject |
| exp Instant ở tương lai | Pass nếu các check khác pass |
| exp Long seconds ở tương lai | Pass theo mapper schema |
| exp Integer seconds ở tương lai | Pass nếu value hợp lệ |
| exp dạng String | Reject dưới policy nghiêm ngặt |
| exp thiếu | Reject khi required |
| exp=now | Reject |
| exp trước now | Reject |
| exp quá lớn gây DateTimeException | Reject |
| Wrapper gọi delegate nhiều lần | Test phát hiện |
| Wrapper thay principal name vô ý | Test phát hiện |
| Standard scope orders:read | Có SCOPE_orders:read |
| Mapper được duyệt scope read | Có PERM_ORDER_VIEW |
| Mapper scope read | Không có PERM_ORDER_CANCEL |
| Scope unknown | Không tạo PERM_ mới |
| Scope case khác | Không map sai |
| Existing PERM_ | Không duplicate |
| HTTP GET /orders | Requires orders:read |
| HTTP POST /orders | Requires orders:write |
| Token đúng scope nhưng order tenant khác | Deny domain |
| Token Client-only vào user-only endpoint | Reject theo profile |
| AS introspection caller 401/403 | Không coi end-user token expired |
| AS malformed JSON | Không tạo principal |
| TLS hostname/certificate lỗi | Không tin AS response |
| Raw token vào logs | Security test fail |
| Client secret vào logs | Security test fail |
| Cache vượt exp | Reject |
| AS revoke token giữa TTL | Stale window trong budget |
| Cache v1 authority khi policy v2 | Invalidate/version |
| Cache theo sub giữa hai tokens | Không tái sử dụng |
| Multi-AS cùng sub | Không đồng nhất identity |
| Multi-AS cùng scope name | Check issuer policy |
| DPoP thiếu proof | Reject, no Bearer fallback |
| DPoP jti replay | Reject per proof policy |
| mTLS-bound token sai cert | Reject |
| MockMvc opaqueToken() | Chỉ test principal/authz giả lập |
| MockMvc raw Authorization header | Filter/bean integration |
| HTTP AS stub active=false | Integration reject |
| HTTP AS stub timeout | No authenticated fallthrough |
| Production SecurityFilterChain dùng wrapper | Runtime/integration verify |
| WebFlux dùng blocking delegate | Config/test phát hiện |
| Gateway strip Authorization | Missing token, không cấp principal |

### 29.1. Ba tầng kiểm thử cần có

~~~text
UNIT:
  Decorator policy, claim schema,
  exception propagation, exact scope mapping,
  Clock boundaries, one-call delegate.

SPRING INTEGRATION:
  Bean wiring, real SecurityFilterChain,
  raw Authorization header, authorities,
  route/method/domain authorization.

AS / INFRA INTEGRATION:
  HTTP introspection active=false,
  caller auth, TLS, timeout, revocation,
  caching, Gateway, sender proof.
~~~

### 29.2. Các test không nên dùng production tokens

Dùng synthetic **TEST_ONLY** tokens hoặc token AS staging với quyền thấp; không lưu live secrets trong fixtures, CI logs, screenshots hoặc support tickets.

## 30. Quy trình debug khi wrapper “không chạy”

Nếu token sai aud vẫn vào API hoặc kiểm lỗi không như mong muốn:

1. Xác định request có đến đúng Resource Server không.
2. Xác định Bearer Authorization header còn nguyên sau Gateway.
3. Kiểm đúng **SecurityFilterChain** match route.
4. Kiểm bean OpaqueTokenIntrospector thực sự được sử dụng.
5. Kiểm wrapper outer/inner order trong bean composition.
6. Kiểm AS HTTP introspection có được gọi.
7. Kiểm expected audience trong configuration.
8. Kiểm schema thực của **aud**, **exp** sau Spring claim conversion.
9. Kiểm cache có trả principal cũ không.
10. Kiểm lỗi bị ExceptionHandler/EntryPoint map sai không.
11. Kiểm HTTP/method/domain rules nếu token valid nhưng request sai quyền.
12. Kiểm logging sanitizer để không phát tán credential trong lúc debug.

### 30.1. Quan sát qua test instrumentation

Không cần print token. Có thể dùng Mock verify rằng introspector được gọi, metrics counter hoặc test response sai aud để chứng minh policy thực thi.

### 30.2. Nhầm bean khi nhiều introspectors

Ví dụ trong test cấu hình có:

~~~text
opaqueTokenIntrospector = SpringOpaqueTokenIntrospector
policyWrappedIntrospector = AudienceExpiryOpaqueTokenIntrospector
~~~

Nếu Spring chọn bean chuẩn thay vì wrapper, audience policy bị bỏ qua. Tốt hơn export **một bean cuối cùng**, hoặc chọn explicit/qualifier và test context.

### 30.3. Nhầm public route

Một SecurityFilterChain có matcher chỉ bảo vệ /api/**, trong khi /orders/** được một chain khác permitAll, sẽ khiến introspector không được gọi. Kiểm chính xác requestMatcher priority/ordering.

### 30.4. Mối quan hệ với @PreAuthorize

Ngay cả khi wrapper chạy, @PreAuthorize chỉ có hiệu lực nếu method security được bật/cấu hình đúng. Không coi việc thiếu 403 là lỗi introspector nếu nguyên nhân nằm ở authorization setup.

## 31. Checklist thiết kế và triển khai an toàn

### 31.1. Delegate/AS verification

- [ ] Có introspector chuẩn đáng tin làm delegate.
- [ ] Delegate thực hiện authoritative validation/AS introspection.
- [ ] AS URI lấy từ trusted configuration, không từ request.
- [ ] Introspection dùng HTTPS và chứng thực endpoint.
- [ ] RS caller credential lưu an toàn, giới hạn quyền và có rotation.
- [ ] Token class phải là access token theo AS–RS contract.
- [ ] Không tạo principal khi AS active=false.
- [ ] Không catch exception để cấp principal fallback.
- [ ] AS timeout được phân loại khác invalid token.
- [ ] Có timeouts, concurrency limits và monitoring AS dependency.

### 31.2. Custom policy decorator

- [ ] Delegate được gọi trước khi đọc verified claims.
- [ ] Có single-call test cho delegate.
- [ ] Required audience được cấu hình cố định, verified.
- [ ] Kiểm aud String/Collection theo schema.
- [ ] Missing aud bị từ chối nếu policy yêu cầu.
- [ ] Expiration dùng Clock có thể kiểm thử.
- [ ] Missing/invalid exp không bị “cấp thêm thời gian”.
- [ ] Token subject/grant profile rõ cho user/client_credentials.
- [ ] Scope/role mapping dùng exact allowlist.
- [ ] Không dùng HTTP X-Role/X-Scope để cấp authority.
- [ ] Principal name/attributes/authorities được giữ nhất quán.
- [ ] Domain ownership/tenant checks vẫn được thực thi.
- [ ] DPoP/mTLS sender proof không bị bỏ qua.

### 31.3. Bean wiring và filter chain

- [ ] Chỉ export OpaqueTokenIntrospector bean cuối cùng khi phù hợp.
- [ ] Resource Server thực sự chọn custom wrapper.
- [ ] SecurityFilterChain bảo vệ đúng routes/methods.
- [ ] Không có cấu hình test-only bypass ở production.
- [ ] Test JWT vs opaque mode theo contract AS.
- [ ] CORS/CSRF được cấu hình theo browser/token transport thực.
- [ ] Servlet/WebFlux sử dụng introspector đúng kiểu.
- [ ] Test cả raw Authorization path và principal test helper.

### 31.4. Cache và vận hành

- [ ] Positive cache TTL không vượt token exp.
- [ ] Cache không được gia hạn mù khi AS outage.
- [ ] Cache key tránh raw token và có issuer/audience/policy context.
- [ ] Có revocation-lag budget rõ.
- [ ] Có invalidation khi mapping/roles thay đổi.
- [ ] Không cache authorities theo sub đơn thuần.
- [ ] Sender proof/replay validation áp từng request.
- [ ] Không log token/Client secret/full principal.
- [ ] Có kiểm thử AS invalid/timeout/TLS/revocation.
- [ ] Có alerts theo failure categories.
- [ ] Có kế hoạch rollout/rollback policy version.
- [ ] Đối chiếu Javadoc với BOM/dependency versions thực tế.

## 32. Bài tập thực hành

### Bài tập 1 — Thêm kiểm Client ID

Giả sử orders-api chỉ nhận opaque tokens của hai OAuth Clients có thẩm quyền. Viết policy decorator để:

1. Gọi delegate.
2. Đọc **client_id** từ verified attributes.
3. Kiểm exact allowlist theo AS–RS contract.
4. Kiểm aud/exp.
5. Không tự tạo ROLE_ADMIN từ client_id.
6. Test Client ID hợp lệ, sai, missing, type wrong và AS timeout.

**Gợi ý:** Client ID là một selector trong policy; danh sách Client được phép và scope vẫn phải xác minh. Không coi Client ID là user identity hay nguồn scope mới.

### Bài tập 2 — So sánh cache placement

Vẽ hai decorator chains:

~~~text
Cache(Policy(Standard))
Policy(Cache(Standard))
~~~

Trả lời: khi audience policy đổi giữa cache lifetime, cách nào tự recheck policy tại cache hit? Cách nào cần invalidate mọi cached final principals? Cả hai còn có revocation lag không?

**Kết luận mong đợi:** Cách thứ hai chạy policy lại nếu cache ở trong policy decorator. Cả hai vẫn có thể dùng AS active state stale cho tới cache TTL và phải quản lý context/invalidations.

### Bài tập 3 — Tìm security bug

~~~java
@Override
public OAuth2AuthenticatedPrincipal introspect(String token) {
    try {
        return delegate.introspect(token);
    } catch (Exception error) {
        return new DefaultOAuth2AuthenticatedPrincipal(
            "fallback-user",
            Map.of("sub", "fallback-user"),
            List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
        );
    }
}
~~~

Hỏi: attacker có thể khai thác như thế nào nếu AS outage? Có thể sửa bằng cách chỉ throw InvalidToken cho mọi exception không?

**Kết luận mong đợi:** Code **fail open** và chấp nhận token không xác minh. Phải propagate failures mà không tạo principal; đồng thời phân biệt token invalid với infrastructure unavailable để xử lý đúng.

### Bài tập 4 — Policy v2 và cache

Mapping v1 cấp PERM_ORDER_CANCEL từ orders:write, policy v2 chỉ cấp từ orders:cancel. Viết test bảo đảm cache v1 không làm token scope write còn có cancel permission sau rollout v2.

**Gợi ý:** Gắn version vào cache namespace, invalidate entries cũ và test behavior bằng fixed Clock.

### Bài tập 5 — Chủ thể máy và người dùng

Với Client-only token không có end-user sub, có nên áp **SubjectRequiredIntrospector** cho route batch sync không? Nếu API khác đòi delegated user thì sao?

**Kết luận mong đợi:** Phân tách token profile theo API; machine-to-machine có chính sách Client/workload, user-only có trusted subject/grant requirements. Không dùng một rule cho mọi token.

## 33. Câu hỏi tự kiểm tra

1. “Bọc introspector chuẩn” khác gì với viết lại HTTP introspection?
2. Interface nào cả wrapper và delegate đều triển khai?
3. Return type của introspect(String token) là gì?
4. Vì sao phải gọi delegate trước khi đọc verified attributes?
5. active=true có bảo đảm token dành mọi Resource Server không?
6. aud của token khác sub và client_id như thế nào?
7. RFC 7662 có bắt buộc AS luôn trả aud/exp không?
8. Missing aud/exp nên xử lý thế nào nếu RS policy require?
9. exp trong Spring có thể là Instant hay epoch seconds vì sao?
10. Vì sao cần inject Clock vào decorator?
11. Kiểm now=exp nên cho qua hay từ chối theo mẫu bài học?
12. token_type_hint có chứng minh credential là access token không?
13. SpringOpaqueTokenIntrospector cung cấp điều gì?
14. Lớp wrapper không nên làm những trách nhiệm nào?
15. Nếu muốn thêm PERM_ORDER_VIEW từ orders:read, nên map thế nào?
16. Map scope bằng startsWith/contains có nguy cơ gì?
17. Vì sao giữ original authorities có thể nguy hiểm khi delegate không đáng tin?
18. Có nên cấp ROLE_ADMIN dựa trên principal name không?
19. Khi tạo bean Spring, vì sao nên tránh nhiều candidate introspectors?
20. Nếu wrapper bean không chạy, cần kiểm những boundary nào?
21. AS timeout và active=false khác nhau ra sao?
22. Vì sao catch-all rồi trả DefaultOAuth2AuthenticatedPrincipal là bypass?
23. AS introspection caller credential khác access token thế nào?
24. MockMvc opaqueToken() có gọi AS hoặc decorator thật không?
25. Làm sao test raw Authorization header đi qua filter?
26. Test AS active=false, TLS error và caller 401/403 giúp phát hiện gì?
27. Cache(Policy(Standard)) khác Policy(Cache(Standard)) ra sao?
28. Vì sao positive cache không được vượt exp?
29. Khi AS revoke token, cached principal có tự thay đổi không?
30. Cache key theo sub thay token có nguy cơ gì?
31. Vì sao mapping policy version cần nằm trong cache/invalidation?
32. DPoP proof xác minh những thuộc tính nào ngoài active?
33. mTLS-bound token có được xác minh chỉ nhờ cnf.x5t#S256 không?
34. Vì sao các routes user-only và client_credentials cần policy khác?
35. Khi debug introspection, làm sao đo lỗi mà không log raw token?
36. Những kiểm thử nào thuộc unit, Spring integration và AS integration?

**Ghi nhớ:** Khi cần thêm chính sách cho **opaque access token**, cách an toàn trong Spring Security là **bọc OpaqueTokenIntrospector chuẩn bằng một decorator**. Hãy để delegate thực hiện xác minh AS/introspection thật, **propagate lỗi**, rồi kiểm audience, expiration và metadata bắt buộc trước khi trả **OAuth2AuthenticatedPrincipal**. Chỉ map authorities theo verified scope/claim và allowlist đáng tin; không tự cấp principal khi AS lỗi hoặc token sai. Cấu hình bean/filter chain phải dùng đúng wrapper; caching phải tôn trọng exp, revocation, issuer/audience/policy version; và sender-constrained tokens phải có per-request DPoP/mTLS proof validation. **Một wrapper đúng logic nhưng không được Spring gọi, hoặc bị cache stale vượt policy, vẫn không bảo vệ được API.**

## Tài liệu chính thức và tiêu chuẩn

- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): luồng introspection/authorities/principal.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): hợp đồng introspect(String token).
- [Spring Security — SpringOpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html): implementation và builder.
- [Spring Security — OAuth2AuthenticatedPrincipal API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/core/OAuth2AuthenticatedPrincipal.html): principal attributes/authorities.
- [Spring Security — DefaultOAuth2AuthenticatedPrincipal API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/core/DefaultOAuth2AuthenticatedPrincipal.html): constructor và methods.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): @PreAuthorize và authorization.
- [Spring Security — Testing OAuth 2.0](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): MockMvc opaqueToken().
- [Spring Security — Reactive Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): ReactiveOpaqueTokenIntrospector.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active/response metadata và caller authorization.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access token và Client/AS/RS roles.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): token presentation và challenges.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource restriction.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): downstream token exchange.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): key binding and replay proof.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): security best current practice.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): object-level authorization và access control.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): xử lý dữ liệu nhạy cảm trong logs.

**Lưu ý phiên bản:** Code minh họa theo các dòng Spring Security hiện đại; builder, constructors, test annotations và reactive APIs có thể thay đổi giữa 5.x, 6.x và 7.x. Phải kiểm Javadoc chính xác của dependency BOM trước khi triển khai; các đoạn đánh dấu pseudocode không phải Java API thật. Content QA chuyên sâu/chuẩn hóa toàn module thuộc STEP 6 và không phải phạm vi của bài viết STEP 4.
