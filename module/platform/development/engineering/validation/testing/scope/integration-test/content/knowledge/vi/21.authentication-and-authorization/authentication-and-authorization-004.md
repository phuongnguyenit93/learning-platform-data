# JWT signature, issuer, audience và thời hạn token

## 1. Vì sao JWT “đọc được” vẫn có thể không đáng tin?

Một Spring Boot API nhận header `Authorization: Bearer <token>` rồi lấy `sub` để truy vấn đơn hàng. Developer có thể viết một bài test giải mã phần payload bằng Base64URL, đọc `sub="alice"` và kết luận đã xác thực Alice. Kết luận đó **sai**: bất kỳ ai cũng có thể tạo một chuỗi JSON chứa `"sub":"alice"`. Phần payload JWT thường **không được mã hóa**, và việc đọc được JSON **không chứng minh người phát hành hay tính toàn vẹn**.

Một bài integration test xác thực đúng phải kiểm tra ít nhất:

- **Signature:** chữ ký thực sự được tạo bởi khóa hợp lệ tương ứng issuer và thuật toán mà resource server tin cậy.
- **Issuer (`iss`):** token đến từ **đúng nhà phát hành** được cấu hình, không phải một issuer khác sử dụng cùng kiểu token.
- **Audience (`aud`):** token được phát hành **cho đúng API/resource server này**, không chỉ là token hợp lệ dành cho một ứng dụng khác.
- **Thời gian (`exp`, `nbf`, khi cần `iat`):** token chưa hết hạn, đã tới thời điểm được phép sử dụng và đáp ứng chính sách clock skew/tuổi token.
- **Authorization:** ngay cả token xác thực hợp lệ vẫn có thể không có scope/role hoặc không có quyền đối với bản ghi cụ thể.

Bài **“JWT signature, issuer, audience và thời hạn token”** thuộc chương **Xác thực và phân quyền** trong mô-đun **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Phạm vi mô-đun tập trung vào kiểm thử tích hợp tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để có bộ test ổn định trong CI.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt decode, verify chữ ký, validate claims, authenticate và authorize.
2. Giải thích vì sao chỉ kiểm tra chữ ký nhưng bỏ qua `iss`, `aud` hoặc thời hạn token là chưa an toàn.
3. Cấu hình Spring Security OAuth2 Resource Server xác minh RSA-signed JWT bằng JWKS, giới hạn thuật toán và kiểm tra các claims bắt buộc.
4. Dùng `MockMvc`/`jwt()` để test quy tắc phân quyền, nhưng không ngộ nhận đó là test mật mã.
5. Dùng JUnit tạo JWT **ký RS256 thật**, cấp public JWK qua HTTP stub, rồi gọi API thật để kiểm tra `200`/`401`/`403`.
6. Thiết kế các case chữ ký hỏng, key không hợp lệ, issuer/audience sai, token hết hạn, `nbf` tương lai, claim thiếu và clock skew.
7. Phân tích key rotation, JWKS cache, multi-tenant issuer, logout/revocation và rủi ro token bị đánh cắp.
8. Cô lập test data, keys và container để suite hoạt động độc lập trong CI, không phụ thuộc identity provider sản phẩm.

## 2. Chuỗi tin cậy: token không tự xác nhận chính nó

Trong OAuth2 Resource Server, API thường nhận access token được ký bởi một Authorization Server/Identity Provider (IdP). Resource server phải tin cậy **issuer và bộ khóa công khai được quản trị** qua cấu hình, không tin vào bất kỳ khóa hay URL nào do attacker nhét vào token.

~~~mermaid
sequenceDiagram
    participant C as API client
    participant IDP as Authorization Server
    participant API as Spring Resource Server
    participant JWKS as Trusted JWKS endpoint
    participant DB as PostgreSQL
    C->>IDP: Xin access token theo OAuth2 flow hợp lệ
    IDP-->>C: Access token JWT được ký
    C->>API: Authorization: Bearer JWT
    API->>JWKS: Lấy public keys từ endpoint được cấu hình
    JWKS-->>API: JWK Set (có thể được cache)
    API->>API: Verify signature + alg/kid
    API->>API: Validate iss, aud, exp, nbf, policy
    API->>API: Xây Authentication và kiểm tra scope/role
    API->>DB: Truy vấn trong phạm vi user/tenant được phép
    DB-->>API: Dữ liệu thuộc phạm vi
    API-->>C: 200 hoặc 401/403 theo nguyên nhân
~~~

Đừng nhầm ba vai trò:

| Thành phần | Trách nhiệm | Không được suy diễn |
| --- | --- | --- |
| Authorization Server / IdP | Xác thực người dùng/client, phát hành token và ký | Một token do issuer ký **không** có mọi quyền |
| Resource Server / API | Verify token và thực thi quyền truy cập endpoint/dữ liệu | Token đọc được **không** có nghĩa hợp lệ |
| Client | Gửi bearer token được cấp cho API | Token cấp cho client UI không tự dùng được ở mọi API |

**Access token** là một bằng chứng ủy quyền cho resource server theo scope/audience thích hợp. **ID token** thuộc OpenID Connect và chủ yếu để client xác nhận sự kiện đăng nhập. Nếu API chấp nhận ID token chỉ vì JWT có chữ ký hợp lệ, nó có thể tạo **token confusion**: token có audience của client frontend bị dùng như access token dành cho API.

Một số provider dùng **opaque access tokens** thay vì JWT. Với opaque token, resource server thường phải gọi introspection endpoint; không cố chia nó thành ba phần Base64URL rồi áp JWS validation. Bài này tập trung vào **signed JWT access token**.

## 3. JWT compact format và giới hạn của Base64URL

Một signed JWT dạng compact JWS thường có ba đoạn ngăn bởi dấu chấm:

~~~text
BASE64URL(protected header)
.
BASE64URL(claims payload)
.
BASE64URL(signature)
~~~

Ví dụ **payload minh họa**, không phải token có chữ ký thật:

~~~json
{
  "iss": "https://issuer.example.test/realms/orders",
  "sub": "user-123",
  "aud": ["orders-api"],
  "exp": 1790000000,
  "nbf": 1789996400,
  "iat": 1789996400,
  "scope": "orders.read",
  "tenant_id": "tenant-a"
}
~~~

Protected header minh họa:

~~~json
{
  "typ": "JWT",
  "alg": "RS256",
  "kid": "rsa-key-2026-a"
}
~~~

Các phần có ý nghĩa:

- `alg`: thuật toán ký được khai báo trong header; verifier phải **chỉ chấp nhận các thuật toán được cấu hình trước**.
- `kid`: gợi ý để tìm khóa trong bộ JWK đã được tin cậy; nó **không** tự chứng minh khóa đúng.
- `iss`: định danh issuer, thường là URI chính xác được cấu hình.
- `sub`: subject identity trong phạm vi issuer; không tự đồng nghĩa quyền tenant.
- `aud`: resource mà token hướng đến; có thể là một chuỗi hoặc danh sách theo quy tắc JWT.
- `exp`, `nbf`, `iat`: NumericDate theo đơn vị **giây từ Unix epoch**, không phải milliseconds.
- `scope`: quyền do issuer cấp, cần được ánh xạ theo resource server contract.
- `tenant_id`: claim ứng dụng minh họa; có thể cần xác minh riêng nguồn gốc, consistency và quyền.

**JWT không mặc nhiên được mã hóa.** Đừng đặt password, refresh token, secret, dữ liệu y tế hoặc PII không cần thiết vào payload chỉ vì nó “đã được ký”. Chữ ký giúp kiểm tra tính toàn vẹn và nguồn khóa, không bảo đảm nội dung bí mật. Nếu hệ thống cần bảo mật nội dung, phải thiết kế mã hóa kênh TLS và có thể sử dụng JWE theo tiêu chuẩn/kiến trúc phù hợp.

### Không tự quyết định tin cậy bằng split và parse JSON

Phản ví dụ:

~~~java
// PHẢN VÍ DỤ: không dùng làm authentication!
String[] segments = bearerToken.split("\\.");
String json = new String(
    java.util.Base64.getUrlDecoder().decode(segments[1]),
    java.nio.charset.StandardCharsets.UTF_8
);
// Parse json rồi lấy "sub" không kiểm tra signature/issuer/audience.
~~~

Đoạn này chỉ đọc dữ liệu do client gửi. Một adversary có thể thay claim `sub`/`scope`/`tenant_id`, encode lại payload và gửi header bất kỳ. Nếu API dùng payload đó làm Authentication, nó đã bỏ qua cơ chế JWT security.

## 4. Signature: kiểm tra chữ ký không đồng nghĩa chỉ có đủ ba đoạn

### 4.1. JWS và cặp khóa

Với RS256 (RSA signature + SHA-256):

1. Authorization Server giữ **private key**.
2. Nó ký header/payload sau khi Base64URL encode.
3. API lấy **public key đáng tin** qua JWKS đã cấu hình.
4. API xác minh chữ ký, từ chối nếu payload/header/signature bị sửa hoặc dùng key khác.

~~~mermaid
flowchart LR
    ISS["Issuer giữ private key"] --> SIGN["Ký RS256"]
    SIGN --> TOKEN["JWT header.payload.signature"]
    TOKEN --> API["Resource Server"]
    CFG["Cấu hình issuer + trusted JWKS URL"] --> JWKS["JWK public keys"]
    JWKS --> API
    API --> CHECK{"Chữ ký khớp? alg được phép? kid hợp lệ?"}
    CHECK -->|"Có"| CLAIM["Validate iss / aud / exp / nbf"]
    CHECK -->|"Không"| R401["401 Unauthorized"]
~~~

**HS256** sử dụng một shared secret, không phải public/private RSA key. Nếu cấu hình API dùng RS256, đừng chấp nhận token HS256 bằng cách diễn giải một public key như secret HMAC. Những lỗi “algorithm confusion” trong JWT xuất phát từ thiết kế verifier tin thuật toán do token tự chọn mà không có allowlist hoặc key binding thích hợp.

### 4.2. Các kiểm tra tối thiểu

- Chỉ cho phép thuật toán thực sự được phê duyệt (ví dụ chỉ `RS256`).
- Key được chọn từ **trusted JWKS**, có key type, key use, algorithm và `kid` phù hợp.
- Phần chữ ký đã được xác minh trên **chính** dữ liệu header/payload nhận được.
- Không cho phép `alg=none` hoặc thay sang `HS256` ngoài policy.
- Không lấy `jku`/`x5u` tùy ý từ header rồi gọi tới host bất kỳ để lấy khóa (rủi ro SSRF và key substitution).
- Nếu public keys được rotate, có giai đoạn chấp nhận old/new keys phù hợp, không quên yêu cầu issuer/audience.

### 4.3. Test phải làm token bị sửa thật sự

Một test mạnh lấy JWT ký thật, thay `scope` hoặc `sub` trong **payload nhưng giữ nguyên signature**, rồi gửi request: kết quả phải là `401`. Nếu test chỉ tạo JWT giả bằng `jwt()` trong Spring Security test support, không có chữ ký nào được xác minh (phần 11).

Tương tự, một JWT được ký bằng private key **không tương ứng với public key trong trusted JWKS** phải bị từ chối dù nó có đúng `iss`, `aud` và `exp`. Nếu API chấp nhận token chỉ vì các claims đúng, chứng tỏ đường decode đang bỏ qua cryptographic verification hoặc dùng decoder giả.

## 5. Issuer (`iss`): token thuộc đúng nhà phát hành nào?

`iss` định danh entity đã phát hành token. Resource server nên cấu hình một hoặc một tập issuer tin cậy; với hệ thống single-issuer, thường so khớp **chính xác** với URL/identifier đã cấu hình.

Ví dụ:

~~~text
Issuer mong đợi:
  https://login.example.test/realms/orders

Có vẻ giống nhưng không được tự coi là tương đương:
  https://login.example.test/realms/admin
  https://login.example.test/realms/orders/
  https://evil.example.test/realms/orders
~~~

Một token được ký hợp lệ bởi *issuer khác* vẫn không được API này tin cậy. Nhiều hệ thống IdP có nhiều realm, tenant hoặc environment với bộ khóa khác nhau; việc cấu hình “chỉ cần ký bằng một key trong server chung” mà không kiểm tra issuer chính xác có thể mở rộng trust sai.

### Issuer và JWKS URL không đồng nhất

- `issuer-uri` thường dùng để discovery metadata / xác định issuer mong đợi, tùy Spring Security configuration.
- `jwk-set-uri` chỉ ra endpoint public keys được cấu hình hoặc được discovery.
- **Có JWKS đúng không tự bảo đảm iss đúng.** Khi cấu hình chỉ `jwk-set-uri` và tự tạo `JwtDecoder`, cần gắn issuer validator.
- Một URI có path/realm khác có thể sử dụng endpoint keys tương tự nhưng represent trust domain khác.

### Multi-issuer không phải “tắt issuer validator”

Một API nhận token từ nhiều issuers phải xác minh **issuer đã được phép, key source tương ứng issuer, aud cho API và authority mapping** cho từng issuer. Không chọn bất kỳ `jku` header nào làm JWKS URI. Spring Security có các cơ chế như `JwtIssuerAuthenticationManagerResolver` cho mô hình nhiều issuer; nhưng danh sách trusted issuers và đặc tính per-tenant phải được cấu hình rõ, được kiểm thử. Đừng “giải quyết” bằng việc bỏ validation `iss`.

## 6. Audience (`aud`): token được phát cho API nào?

Một client có thể có access token hợp lệ để gọi `payments-api`, nhưng lại gửi nó sang `orders-api`. Nếu `orders-api` chỉ kiểm tra chữ ký và issuer, token từ đúng IdP có thể bị tái sử dụng sai resource.

~~~text
Resource Server mong đợi: aud chứa "orders-api"

Token A: aud=["orders-api"]               → có thể chấp nhận
Token B: aud=["orders-api","reports-api"] → có thể chấp nhận theo policy
Token C: aud=["payments-api"]             → phải từ chối
Token D: không có aud                     → phải từ chối nếu policy bắt buộc
~~~

Một audience có thể được serialize dạng chuỗi hoặc mảng JSON; thư viện JWT chuẩn sẽ chuẩn hóa thành danh sách. Khi API chấp nhận nhiều audience theo policy, test phải mô tả tập được phép. Không được xem “audience chứa tên client frontend” là đủ nếu resource server thực tế là một API khác.

### Câu hỏi cần xác định với IdP

1. `aud` được phát là API identifier, resource URI hay application client ID?
2. Có tách access token với ID token không?
3. Một token có nhiều audiences được cho phép trong những luồng nào?
4. Token có bị giới hạn theo tenant/environment không?
5. Nếu một endpoint proxy nhiều upstream APIs, resource authorization kiểm tra audience ở mỗi ranh giới thế nào?

**Audience là điều kiện cần, không phải quyền truy cập cụ thể.** Token `aud=orders-api` chưa được phép sửa order trừ khi scope/role và ownership logic đồng ý.

## 7. Thời hạn token: exp, nbf, iat và clock skew

JWT NumericDate đại diện mốc thời gian bằng **giây Unix epoch**. Các claim thông dụng:

| Claim | Ý nghĩa | Cần kiểm tra gì? |
| --- | --- | --- |
| `exp` | Thời điểm **không còn** được chấp nhận sau khi hết hạn | Token quá hạn phải bị từ chối, có thể áp skew nhỏ theo policy |
| `nbf` | Token **không được dùng trước** thời điểm này | Token chưa đến thời điểm hợp lệ phải bị từ chối |
| `iat` | Thời điểm token được phát hành | Có thể dùng cho maximum age hoặc phát hiện issued-at quá xa tương lai theo policy |
| `auth_time` | Thời điểm người dùng xác thực, dùng trong một số flow OIDC | Không đồng nhất với `iat` và không mặc định là access-token expiry |
| `jti` | ID riêng của token | Hỗ trợ audit/dedup/revocation nếu hệ thống duy trì state tương ứng |

### 7.1. Ví dụ thời gian

Giả sử đồng hồ resource server là `12:00:00 UTC`:

~~~text
Token 1: exp=12:10:00, nbf=11:59:00 → hợp lệ về thời gian
Token 2: exp=11:50:00               → hết hạn, reject
Token 3: nbf=12:10:00, exp=12:20:00 → chưa có hiệu lực, reject
Token 4: không có exp               → reject nếu API bắt buộc exp
Token 5: iat=ngày mai               → reject nếu áp policy iat không thể ở tương lai
~~~

Các trường hợp khác như clock skew và max lifetime đòi chính sách riêng. Một validator của thư viện có thể kiểm tra `exp`/`nbf` khi chúng xuất hiện nhưng **không mặc nhiên bắt buộc mọi claim phải có**. Nếu contract của API yêu cầu `exp`, cần test token thiếu `exp` và validator bắt buộc nó.

### 7.2. Clock skew: không dùng biên vài millisecond để kiểm thử expiry

Đồng hồ issuer, API, CI runner và container có thể lệch nhẹ. Resource server thường cho phép **clock tolerance/leeway** (ví dụ vài chục giây) để tránh từ chối token hợp lệ vì đồng hồ lệch nhỏ.

Ví dụ Spring Security thường dùng `JwtTimestampValidator` với một mức skew mặc định tùy phiên bản/cấu hình. Nếu một test ký token `exp = now - 1 second` rồi assert `401`, test có thể sai vì leeway. Hãy:

- Chọn expired token **quá hạn rõ ràng** so với mức skew, ví dụ 10 phút.
- Chọn `nbf` **xa trong tương lai**, ví dụ 10 phút.
- Với các test biên thực sự, inject clock cố định vào validator hoặc test harness (API phải hỗ trợ), không dựa vào timing ngẫu nhiên.
- Kiểm tra config skew của ứng dụng: skew quá lớn làm token đã hết hạn sống thêm ngoài nhu cầu.
- Dùng `Instant`/`Clock`, convert sang `Date`/NumericDate có chủ đích; không nhầm milliseconds với seconds.

### 7.3. Kiểm tra thời hạn không phải cơ chế revoke

Token chưa hết hạn và chữ ký hợp lệ **vẫn có thể đã bị vô hiệu về nghiệp vụ**: user bị khóa, role bị thu hồi, tenant access bị gỡ hoặc người dùng logout. Signed JWT thường mang thông tin đã được cấp tại thời điểm phát hành; resource server tự verify có thể không biết thay đổi quyền tức thì.

Các lựa chọn khi cần thu hồi sớm: short-lived access token, revoke list theo `jti`, introspection/opaque token, kiểm tra state người dùng/tenant tại DB, version session hoặc policy khác. Chọn phương án phải cân bằng security SLA, hiệu năng và khả năng hoạt động khi IdP không sẵn sàng.

## 8. Xác thực thành công vẫn có thể bị từ chối phân quyền

Có ít nhất ba loại thất bại cần tách:

| Tình huống | Trạng thái HTTP thường kỳ vọng | Nguyên nhân |
| --- | --- | --- |
| Không có token cho endpoint bảo vệ | `401 Unauthorized` | Chưa authenticate |
| Signature sai, iss/aud sai, exp/nbf không đạt | `401 Unauthorized` | Token không hợp lệ |
| JWT hợp lệ nhưng thiếu `orders.read` | `403 Forbidden` | Authentication có nhưng thiếu authority |
| JWT hợp lệ, scope đúng nhưng truy cập order của tenant khác | `403` hoặc `404` theo security contract | Resource-level authorization/ownership |
| JWT hợp lệ, scope đúng, tenant đúng | `200 OK` | Đã authenticate và authorize |

### Scope là claim theo hợp đồng, không phải phép thuật

Spring Security Resource Server với JWT thường ánh xạ claim `scope` hoặc `scp` thành authorities có prefix `SCOPE_`. Ví dụ:

~~~json
{
  "scope": "orders.read orders.write"
}
~~~

Có thể được chuyển thành `SCOPE_orders.read` và `SCOPE_orders.write`. Tuy nhiên, tùy IdP và configuration, roles có thể nằm trong `roles` hoặc `realm_access.roles`. Khi đó phải cấu hình `JwtAuthenticationConverter` theo contract, **không giả định tự động mọi role đều được ánh xạ**.

Một JWT có `scope=orders.read` không đương nhiên cho phép đọc **mọi** order. Controller/service/repository phải lọc theo tenant/user ownership; chỉ dựa vào scope endpoint dễ gây lỗi IDOR/BOLA (Broken Object Level Authorization).

### 401 khác 403 và test phải xác nhận đúng

Nếu token sai audience mà API trả `403`, có thể do test đã bypass authentication và đi thẳng đến authorization; cần xem kỹ đường thực thi. Trong integration test với decoder thật, **invalid token** thường dẫn đến `401` kèm `WWW-Authenticate: Bearer` theo Resource Server policy, còn token hợp lệ thiếu scope thường dẫn đến `403`. Response body/error format có thể được customization, không suy đoán một JSON cố định.

## 9. Spring Security Resource Server: cấu hình verify RS256 và claims

Ví dụ sử dụng Spring Security 6.2+/Spring Boot 3.2+ theo hướng resource server dùng JWT. Một cấu hình thực tế có thể thay đổi theo phiên bản và cách quản lý beans; đoạn dưới minh họa **một** security filter chain cho `/api/**` và decoder được cấu hình rõ.

### 9.1. Dependencies và properties khái niệm

Ứng dụng cần các dependency phù hợp:

~~~text
spring-boot-starter-security
spring-boot-starter-oauth2-resource-server
spring-boot-starter-web
spring-boot-starter-jdbc
spring-boot-starter-test
spring-security-test

test: JUnit Jupiter, AssertJ, Testcontainers PostgreSQL/JUnit,
      WireMock, Nimbus JOSE/JWT (thường có transitively trong
      OAuth2 Resource Server stack, nhưng dependency cần rõ).
~~~

Properties ứng dụng:

~~~properties
security.jwt.issuer=https://issuer.example.test/realms/orders
security.jwt.audience=orders-api
security.jwt.jwk-set-uri=https://issuer.example.test/realms/orders/protocol/openid-connect/certs
~~~

Ba property `security.jwt.*` **do ứng dụng định nghĩa**, không phải property tự động bắt buộc của Spring Boot. Boot cũng cung cấp các property chuẩn `spring.security.oauth2.resourceserver.jwt.issuer-uri` và `jwk-set-uri`; khi tự định nghĩa bean `JwtDecoder`, phải chủ động gắn validators tương đương thay vì cho rằng auto-configuration vẫn tự thêm chúng.

### 9.2. Cấu hình SecurityFilterChain và JwtDecoder

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class JwtApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    HttpMethod.GET, "/api/orders"
                ).hasAuthority("SCOPE_orders.read")
                .requestMatchers(
                    HttpMethod.POST, "/api/orders"
                ).hasAuthority("SCOPE_orders.write")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(
                resource -> resource.jwt(Customizer.withDefaults())
            )
            .sessionManagement(session ->
                session.sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS
                )
            )
            // Chỉ cân nhắc disable CSRF nếu API stateless
            // thực sự chỉ nhận bearer header, không cookie auth.
            .csrf(AbstractHttpConfigurer::disable)
            .build();
    }

    @Bean
    JwtDecoder jwtDecoder(
            @Value("${security.jwt.jwk-set-uri}") String jwksUrl,
            @Value("${security.jwt.issuer}") String issuer,
            @Value("${security.jwt.audience}") String audience) {

        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri(jwksUrl)
            .jwsAlgorithm(SignatureAlgorithm.RS256)
            .build();

        OAuth2TokenValidator<Jwt> requiredClaims = jwt -> {
            boolean audienceValid = jwt.getAudience() != null
                && jwt.getAudience().contains(audience);
            boolean expires = jwt.getExpiresAt() != null;
            boolean hasSubject = jwt.getSubject() != null
                && !jwt.getSubject().isBlank();
            String tenant = jwt.getClaimAsString("tenant_id");
            boolean hasTenant = tenant != null
                && !tenant.isBlank();

            if (audienceValid && expires && hasSubject && hasTenant) {
                return OAuth2TokenValidatorResult.success();
            }

            OAuth2Error error = new OAuth2Error(
                "invalid_token",
                "JWT is missing or violates required claims",
                null
            );
            return OAuth2TokenValidatorResult.failure(error);
        };

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                JwtValidators.createDefaultWithIssuer(issuer),
                requiredClaims
            )
        );

        return decoder;
    }
}
~~~

### 9.3. Những bảo đảm và giả định chính xác

- `NimbusJwtDecoder` xác minh chữ ký bằng public key lấy từ `jwksUrl` đáng tin và giới hạn **RS256**.
- `JwtValidators.createDefaultWithIssuer(issuer)` thêm validation tiêu chuẩn của Spring (bao gồm issuer và thời gian theo bộ validator/version tương ứng).
- `requiredClaims` bổ sung audience, subject, tenant và `exp` là **bắt buộc** của API ví dụ; đây là policy ứng dụng, không phải điều mà mọi JWT đều bắt buộc phải có.
- `@Value("${...}")` nhận URL và identifiers từ môi trường/secret config, không từ JWT header.
- `oauth2ResourceServer().jwt(...)` sử dụng decoder thật cho request bearer token, khác với `jwt()` test request post-processor.
- `GET /api/orders` yêu cầu `SCOPE_orders.read`; `POST` yêu cầu `SCOPE_orders.write`. Các URL khác và method chưa match cần được đánh giá trong filter chain/authorization policy tổng thể, không để vô tình lọt qua chain khác yếu hơn.
- CSRF chỉ nên tắt khi threat model thực sự là API stateless dùng bearer header, không dùng cookie-based browser authentication. Nếu trình duyệt gửi cookie, cần đánh giá CSRF lại.
- `tenant_id` được coi là trusted claim **sau khi JWT đã verify** và có thể còn cần kiểm tra quyền tenant hiện hành trong DB nếu yêu cầu revoke tức thì.

Đừng tự mở JWK URL tùy ý từ header token. `kid` chỉ dùng để chọn một key đã nằm trong **trusted JWKS**; không phải chỉ dẫn cho resource server đi tìm key ở một hostname do attacker đề xuất.

## 10. Đường dữ liệu thật: token hợp lệ vẫn phải giới hạn tenant

Sau khi Spring Security xác thực token, controller có thể nhận `Jwt` từ principal và truy vấn PostgreSQL trong đúng tenant. Ví dụ tối giản:

~~~sql
CREATE TABLE orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id VARCHAR(100) NOT NULL,
    reference VARCHAR(100) NOT NULL UNIQUE,
    total_minor BIGINT NOT NULL CHECK (total_minor >= 0)
);

CREATE INDEX idx_orders_tenant_id
    ON orders(tenant_id, id);
~~~

~~~java
import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record OrderSummary(String reference, long totalMinor) {}

@RestController
@RequestMapping("/api/orders")
class OrdersController {

    private final JdbcTemplate jdbc;

    OrdersController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @GetMapping
    List<OrderSummary> list(@AuthenticationPrincipal Jwt jwt) {
        String tenant = jwt.getClaimAsString("tenant_id");

        return jdbc.query(
            """
            SELECT reference, total_minor
            FROM orders
            WHERE tenant_id = ?
            ORDER BY id
            """,
            (rs, rowNum) -> new OrderSummary(
                rs.getString("reference"),
                rs.getLong("total_minor")
            ),
            tenant
        );
    }
}
~~~

Đoạn mã minh họa **đọc danh sách**, không có endpoint ghi hay logic xác minh quyền tenant hiện hành ngoài validated claim. Với dịch vụ thật, có thể cần kiểm tra user membership trong tenant, data residency hoặc row-level security nếu tổ chức yêu cầu.

### Vì sao `tenant_id` không nên lấy trực tiếp từ query param?

Nếu client gửi `GET /api/orders?tenant=other-tenant` mà controller dùng query param làm điều kiện DB, attacker có thể đọc dữ liệu của người khác dù token có scope `orders.read`. Cách an toàn hơn trong mô hình này là lấy tenant từ claims đã được verify (hoặc server-side membership được kiểm chứng) và không cho client tùy ý mở rộng phạm vi.

Integration test cần tạo **hai tenant** có đơn hàng tương tự, rồi assert user A chỉ thấy đơn A khi token hợp lệ, không thấy đơn B. Đó là **authorization test cấp dữ liệu**, bổ sung cho token signature/issuer/audience checks.

## 11. MockMvc `jwt()` hữu ích, nhưng không phải test chữ ký JWT

Spring Security Test có request post-processor `jwt()` để đưa một `JwtAuthenticationToken` vào security context của request mock. Nó rất hữu ích khi muốn test access rules như `SCOPE_orders.read`, nhưng phải gọi đúng tên của phép thử: **authorization slice**, không phải cryptographic integration.

Ví dụ kiểm tra rule của `JwtApiSecurityConfig` ở phần 9 bằng một controller probe:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ScopeProbeController {
    @GetMapping("/api/orders")
    String list() {
        return "scope-ok";
    }
}

@WebMvcTest(controllers = ScopeProbeController.class)
@Import(JwtApiSecurityConfig.class)
@TestPropertySource(properties = {
    "security.jwt.issuer=https://issuer.example.test/realms/orders",
    "security.jwt.audience=orders-api",
    "security.jwt.jwk-set-uri=http://127.0.0.1:9/not-called"
})
class JwtScopeSliceTest {

    @Autowired MockMvc mvc;

    // @MockitoBean cần Spring Framework 6.2+.
    // Decoder mock đảm bảo test không gọi JWKS thật.
    @MockitoBean JwtDecoder decoder;

    @Test
    void readScopeAllowsGet() throws Exception {
        mvc.perform(get("/api/orders")
            .with(jwt()
                .jwt(token -> token
                    .claim("tenant_id", "tenant-a")
                    .claim("aud", java.util.List.of("orders-api")))
                .authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read")
                )
            )
        ).andExpect(status().isOk());
    }

    @Test
    void validAuthWithoutReadScopeGets403() throws Exception {
        mvc.perform(get("/api/orders")
            .with(jwt()
                .authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.write")
                )
            )
        ).andExpect(status().isForbidden());
    }

    @Test
    void missingBearerGets401() throws Exception {
        mvc.perform(get("/api/orders"))
            .andExpect(status().isUnauthorized());
    }
}
~~~

### Kết luận đúng từ ba test

| Test | Đã chứng minh | Chưa chứng minh |
| --- | --- | --- |
| `jwt()` + `SCOPE_orders.read` → 200 | HTTP access rule cho authority read | Token thực có chữ ký hợp lệ |
| `jwt()` + chỉ write scope → 403 | Quy tắc phân quyền endpoint | Issuer/audience đúng |
| Không có Authentication → 401 | Endpoint yêu cầu xác thực | JWKS key hợp lệ |

`jwt()` tạo Authentication phục vụ test, **không thực hiện HTTP Bearer → NimbusJwtDecoder → RSA signature validation**. Một test có `jwt().jwt(jwt -> jwt.claim("iss","evil"))` vẫn có thể vào controller nếu có authority hợp lệ: đó không chứng minh API chấp nhận issuer xấu ở production, mà chứng minh test đã bypass decoder.

**Không dùng `@WithMockUser` làm bằng chứng JWT token validation.** `@WithMockUser` đưa user giả vào security context; nó hữu ích cho method authorization nhưng không có access-token parsing, signature, issuer hay JWK verification.

### Khi nào `@WebMvcTest` dễ gây hiểu nhầm?

Web slice thường không nạp toàn bộ security configuration của application theo cách bạn mong đợi. Ví dụ phải `@Import` filter chain cần kiểm tra, bảo đảm các filters được đăng ký và mock đúng bean ngoài scope. Nếu test dùng security chain giả khác với production, nó chỉ kiểm chứng chain giả. Một số nghiệp vụ như tenant scoping trong repository còn cần bài integration test với DB thật, không thể kết luận từ controller probe.

## 12. Thiết kế integration test với JWT ký thật và trusted JWKS stub

Bài test xác thực quan trọng cần đi qua **chính filter chain và decoder của application**, không dùng `jwt()`. Ta có thể tạo **cặp RSA key tạm cho test**, ký JWT bằng private key thử nghiệm và cung cấp **public JWK** từ một HTTP stub ở port động. Spring Resource Server tải public key từ **đúng endpoint test được cấu hình**, sau đó kiểm tra chữ ký/claims bằng cơ chế production.

Thành phần giữ thật:

- `SpringBootTest(RANDOM_PORT)`, HTTP inbound server, security filters, `NimbusJwtDecoder`.
- RSA signature thật (Nimbus JOSE/JWT) và JWK Set JSON.
- PostgreSQL thật qua Testcontainers, service/repository/JdbcTemplate thật.
- Tenant scoping trong truy vấn ứng dụng và response JSON.

Thành phần thay thế có kiểm soát:

- **JWKS HTTP endpoint** bằng WireMock (thay issuer key discovery, không thay JwtDecoder).
- Dữ liệu user/tenant/order giả nhưng **có quyền sở hữu theo test**.
- Private key sinh mới trong test, không phải signing key của issuer production.

~~~mermaid
flowchart LR
    J["JUnit/TestRestTemplate"] -->|"Bearer JWT RS256 ký thật"| API["Spring Boot RANDOM_PORT"]
    API --> F["Spring Security filter chain"]
    F --> DEC["NimbusJwtDecoder thật"]
    DEC --> W["WireMock JWKS public key"]
    F -->|"Pass"| CTL["OrdersController thật"]
    CTL --> PG[("PostgreSQL Testcontainers")]
    PG --> CTL
    CTL --> J
~~~

Đối với JWT integration test, **không cần gọi sandbox Identity Provider thật** ở mỗi PR. Public JWKS stub kiểm tra validator và RSA verify một cách deterministic. Một test identity-provider sandbox riêng có thể xác minh IdP thật phát hành access token có claim/scope đúng, nhưng nó là bài kiểm tra external contract khác và cần account, secrets, quota riêng (phần 20).

### 12.1. Phân tách fixture: khóa thử nghiệm khác dữ liệu DB

| Fixture | Tạo từ đâu | Vòng đời |
| --- | --- | --- |
| RSA private/public test key | Java `KeyPairGenerator` | Một class test hoặc một test suite được cô lập |
| JWK Set JSON | Public key test + `kid` cố định | HTTP stub phục vụ test decoder |
| JWT ký RS256 | Nimbus `SignedJWT` | Mỗi case, claims theo điều kiện |
| Issuer/audience expected | Test configuration đã chốt | Ổn định trong class |
| Tenant A và tenant B | UUID riêng per method | PostgreSQL fixtures đã commit |
| Order references | UUID riêng, gắn đúng tenant | Cleanup sau method |
| Error tokens | Đổi iss/aud/exp/nbf hoặc sửa payload sau ký | Không dùng để gọi provider thật |

Kết quả mong đợi phải được viết **từ hợp đồng**, không dùng chính output của decoder làm oracle. Ví dụ case issuer sai phải `401` dù signature verify được, vì trust claim khác với trust key.

## 13. JUnit: HTTP thật + PostgreSQL Testcontainers + RSA/JWKS thật

Đây là lớp test minh họa tập trung vào đường xác thực. Để chạy được, ứng dụng phải có `JwtApiSecurityConfig`/`OrdersController` từ phần 9–10 và migration tạo bảng `orders`. Dùng Flyway/Liquibase thật nếu bài học cũng có mục tiêu xác minh schema; không chạy `hibernate.ddl-auto=create` rồi kết luận product migrations đã được kiểm chứng.

### 13.1. Setup RSA key, WireMock JWKS và PostgreSQL

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.assertj.core.api.Assertions.assertThat;

import com.github.tomakehurst.wiremock.WireMockServer;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.JOSEObjectType;
import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.KeyUse;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.crypto.RSASSASigner;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;
import java.time.Instant;
import java.util.Base64;
import java.util.Date;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class JwtRealVerificationIT {

    private static final String ISSUER =
        "https://issuer.example.test/realms/orders";
    private static final String AUDIENCE = "orders-api";
    private static final String KID = "integration-rsa-1";

    private static final KeyPair SIGNING_KEY = newRsaKeyPair();
    private static final WireMockServer jwks =
        new WireMockServer(options().dynamicPort());
    private static final ObjectMapper JSON = new ObjectMapper();

    // HTTP stub chỉ công bố public key, không sở hữu decoder.
    static {
        jwks.start();

        RSAKey publicJwk = new RSAKey.Builder(
                (RSAPublicKey) SIGNING_KEY.getPublic()
            )
            .keyID(KID)
            .algorithm(JWSAlgorithm.RS256)
            .keyUse(KeyUse.SIGNATURE)
            .build();

        jwks.stubFor(get(urlEqualTo("/.well-known/jwks.json"))
            .willReturn(
                okJson(new JWKSet(publicJwk).toString())
            )
        );
    }

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void trustedConfig(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);

        registry.add("security.jwt.issuer",
            () -> ISSUER);
        registry.add("security.jwt.audience",
            () -> AUDIENCE);
        registry.add("security.jwt.jwk-set-uri",
            () -> jwks.baseUrl() + "/.well-known/jwks.json");
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    private String tenantA;
    private String tenantB;
    private String refA;
    private String refB;

    private static KeyPair newRsaKeyPair() {
        try {
            KeyPairGenerator generator =
                KeyPairGenerator.getInstance("RSA");
            generator.initialize(2048);
            return generator.generateKeyPair();
        } catch (Exception error) {
            throw new IllegalStateException(
                "Cannot initialize test RSA key", error
            );
        }
    }

    @BeforeEach
    void seedCommittedTenantOrders() {
        tenantA = "it-tenant-a-" + UUID.randomUUID();
        tenantB = "it-tenant-b-" + UUID.randomUUID();
        refA = "it-order-a-" + UUID.randomUUID();
        refB = "it-order-b-" + UUID.randomUUID();

        // Với JDBC auto-commit mặc định, HTTP server thread
        // nhìn thấy dữ liệu này khi request đến.
        jdbc.update(
            """
            INSERT INTO orders(tenant_id, reference, total_minor)
            VALUES (?, ?, ?)
            """,
            tenantA, refA, 10000L
        );
        jdbc.update(
            """
            INSERT INTO orders(tenant_id, reference, total_minor)
            VALUES (?, ?, ?)
            """,
            tenantB, refB, 20000L
        );
    }

    @AfterEach
    void cleanupOwnedRows() {
        if (tenantA != null && tenantB != null) {
            jdbc.update(
                "DELETE FROM orders WHERE tenant_id IN (?, ?)",
                tenantA, tenantB
            );
        }
    }

    @AfterAll
    static void stopJwksEndpoint() {
        jwks.stop();
    }

    private String issueToken(
            KeyPair signer,
            String issuer,
            String audience,
            Instant expiration,
            Instant notBefore,
            String scope,
            String tenantId) throws Exception {

        JWTClaimsSet claims = new JWTClaimsSet.Builder()
            .issuer(issuer)
            .subject("user-integration")
            .audience(audience)
            .issueTime(new Date())
            .notBeforeTime(Date.from(notBefore))
            .expirationTime(Date.from(expiration))
            .jwtID("it-jti-" + UUID.randomUUID())
            .claim("scope", scope)
            .claim("tenant_id", tenantId)
            .build();

        SignedJWT jwt = new SignedJWT(
            new JWSHeader.Builder(JWSAlgorithm.RS256)
                .keyID(KID)
                .type(JOSEObjectType.JWT)
                .build(),
            claims
        );

        jwt.sign(new RSASSASigner(
            (RSAPrivateKey) signer.getPrivate()
        ));
        return jwt.serialize();
    }

    private String validToken(String scope) throws Exception {
        Instant now = Instant.now();

        return issueToken(
            SIGNING_KEY, ISSUER, AUDIENCE,
            now.plusSeconds(600),
            now.minusSeconds(30),
            scope, tenantA
        );
    }

    private ResponseEntity<String> getOrders(String token) {
        HttpHeaders headers = new HttpHeaders();
        if (token != null) {
            headers.setBearerAuth(token);
        }

        return http.exchange(
            "/api/orders",
            HttpMethod.GET,
            new HttpEntity<Void>(headers),
            String.class
        );
    }

    @Test
    void validSignedJwtMayReadOnlyOwnTenant() throws Exception {
        ResponseEntity<String> response =
            getOrders(validToken("orders.read"));

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.OK);
        assertThat(response.getBody())
            .contains(refA)
            .doesNotContain(refB);
    }

    @Test
    void absentBearerIs401() {
        assertThat(getOrders(null).getStatusCode())
            .isEqualTo(HttpStatus.UNAUTHORIZED);
    }

    @Test
    void missingScopeIs403Not401() throws Exception {
        assertThat(getOrders(validToken("orders.write"))
            .getStatusCode()
        ).isEqualTo(HttpStatus.FORBIDDEN);
    }

    @Test
    void wrongIssuerAndWrongAudienceAre401() throws Exception {
        Instant now = Instant.now();

        String wrongIssuer = issueToken(
            SIGNING_KEY,
            "https://issuer.example.test/realms/other",
            AUDIENCE,
            now.plusSeconds(600), now.minusSeconds(30),
            "orders.read", tenantA
        );

        String wrongAudience = issueToken(
            SIGNING_KEY, ISSUER, "payments-api",
            now.plusSeconds(600), now.minusSeconds(30),
            "orders.read", tenantA
        );

        assertThat(getOrders(wrongIssuer).getStatusCode())
            .isEqualTo(HttpStatus.UNAUTHORIZED);
        assertThat(getOrders(wrongAudience).getStatusCode())
            .isEqualTo(HttpStatus.UNAUTHORIZED);
    }

    @Test
    void expiredAndNotYetValidTokensAre401() throws Exception {
        Instant now = Instant.now();

        String expired = issueToken(
            SIGNING_KEY, ISSUER, AUDIENCE,
            now.minusSeconds(600), now.minusSeconds(3600),
            "orders.read", tenantA
        );

        String notYetValid = issueToken(
            SIGNING_KEY, ISSUER, AUDIENCE,
            now.plusSeconds(3600), now.plusSeconds(600),
            "orders.read", tenantA
        );

        assertThat(getOrders(expired).getStatusCode())
            .isEqualTo(HttpStatus.UNAUTHORIZED);
        assertThat(getOrders(notYetValid).getStatusCode())
            .isEqualTo(HttpStatus.UNAUTHORIZED);
    }

    @Test
    void differentSigningKeyWithSameKidIs401()
            throws Exception {
        String forged = issueToken(
            newRsaKeyPair(), ISSUER, AUDIENCE,
            Instant.now().plusSeconds(600),
            Instant.now().minusSeconds(30),
            "orders.read", tenantA
        );

        assertThat(getOrders(forged).getStatusCode())
            .isEqualTo(HttpStatus.UNAUTHORIZED);
    }

    @Test
    void editingPayloadWithoutResigningIs401()
            throws Exception {

        String valid = validToken("orders.read");
        String[] parts = valid.split("\\.");

        Map<String, Object> claims = JSON.readValue(
            Base64.getUrlDecoder().decode(parts[1]),
            new TypeReference<Map<String, Object>>() {}
        );

        // Giữ nguyên signature nhưng đổi tenant.
        claims.put("tenant_id", tenantB);
        parts[1] = Base64.getUrlEncoder().withoutPadding()
            .encodeToString(JSON.writeValueAsBytes(claims));

        String tampered = String.join(".", parts);

        assertThat(getOrders(tampered).getStatusCode())
            .isEqualTo(HttpStatus.UNAUTHORIZED);
    }
}
~~~

### 13.2. Vì sao ví dụ cần cả HTTP stub JWKS và PostgreSQL thật?

- **JWKS stub:** chỉ cấp **public RSA key**, không tự trả Authentication và không tự giải mã JWT. Signature verification vẫn thuộc `NimbusJwtDecoder` thật.
- **Token helper:** dùng Nimbus để tạo JWS RS256 với private key test. Không chia sẻ private key production, không lấy secrets từ một account IdP thật.
- **HTTP inbound:** `TestRestTemplate` gửi header bearer qua server port thật, filter chain chạy thực.
- **Claims:** các case bad issuer, bad audience, expired, future nbf đều có chữ ký hợp lệ nhưng phải bị `401` vì từng validator.
- **Bad signature:** token ký bằng private key khác nhưng cùng `kid`, hoặc payload bị sửa sau khi ký, phải bị `401`.
- **403:** token có signature và claims hợp lệ nhưng thiếu authority phù hợp.
- **Tenant scoping:** DB chứa order của cả A và B, token A chỉ nhận order A, giúp phát hiện authorization bug ở data boundary.
- **Lifecycle:** mỗi JUnit method có tenant/reference riêng, `@AfterEach` xóa đúng rows; không có `TRUNCATE` toàn bảng.
- **Context cache:** `@DirtiesContext(AFTER_CLASS)` tránh tái dùng context trỏ tới JWKS stub/container đã dừng trong suite. Có chi phí; dự án dùng resources cấp JVM có thể thiết kế khác.

### 13.3. Các giới hạn và điều kiện thực thi

Đây là ví dụ **ghép nhiều lớp**. Nó cần các class `JwtApiSecurityConfig`, `OrdersController`, migration bảng `orders`, Spring Security Resource Server, Jackson, Nimbus, WireMock và Testcontainers trong cùng dự án; import/package/classpath phải phù hợp. Nếu ứng dụng có thêm Spring Security filters, CSRF/cookie auth, global exception mapping hoặc test profile riêng, assertions cần điều chỉnh theo contract.

Code khởi tạo WireMock trong static initializer để JWKS URL sẵn trước khi Spring xây `JwtDecoder`. Class-scoped PostgreSQL container do Testcontainers extension quản lý; DB phải chạy migration trước `@BeforeEach`. Nếu infrastructure của dự án tự thay thế DataSource bằng embedded DB, cần `@AutoConfigureTestDatabase(replace = NONE)` ở slice thích hợp hoặc cấu hình integration tương ứng.

Bài test này **không xác minh nhà cung cấp IdP thật phát hành access token** và không kiểm tra private key rotation ở hệ ngoài. Đó là contract riêng. Nó cũng không tự kiểm chứng mọi OAuth2 login/refresh flow; mục tiêu là Resource Server **xác thực token đã nhận**.

### 13.4. Không phải mọi test cần một JWT từ IdP sandbox

Nếu mỗi JUnit method phải xin token thật từ IdP test account qua Internet, suite có thể fail vì rate limit, credential expiry, sandbox outage hoặc clock mismatch không liên quan đến code ứng dụng. Với bài kiểm tra signature/claim validation của resource server, public JWKS stub và private RSA key test cung cấp đường cryptographic thật, deterministic hơn. Chạy IdP sandbox smoke riêng để kiểm chứng chính sách phát hành token, claim mapping, discovery metadata và key rotation theo phạm vi nhà cung cấp.

## 14. Ma trận lỗi âm tính: lỗi nào phải 401, lỗi nào phải 403?

Trường hợp lỗi phải được dựng **độc lập**, tránh một token đồng thời sai signature, issuer và exp rồi kết luận cả ba validator đều chạy.

| Case | Signature | Claims/authority | Kỳ vọng | Ý nghĩa |
| --- | --- | --- | --- | --- |
| Token hợp lệ, scope read | Đúng | iss/aud/time đúng; read scope | `200` | Đường thành công |
| Không có Bearer header | Không có | Không có | `401` | Endpoint bảo vệ |
| Chỉ có header/payload Base64URL | Không hợp lệ | Claims có thể đúng | `401` | Decode không phải verify |
| Sửa payload sau khi ký | Sai | Có thể thành scope admin | `401` | Integrity |
| Ký bằng private key khác | Sai | Issuer/aud đúng | `401` | Trust vào public key |
| Header `alg=none` | Không có chữ ký | Claims đúng | `401` | Không chấp nhận unsigned |
| Header dùng `HS256` khi chỉ cho RS256 | Sai thuật toán | Claims đúng | `401` | Algorithm allowlist |
| `kid` không có trong trusted JWKS | Không xác minh được | Claims đúng | `401` | Chỉ tin trusted keys |
| Signature đúng, `iss` sai | Đúng | Issuer khác | `401` | Không chấp nhận token issuer khác |
| Signature đúng, `aud` sai | Đúng | payments-api | `401` | Chống token sử dụng sai resource |
| Signature đúng, thiếu `aud` | Đúng | Không có đối tượng nhận | `401` theo policy | Bắt buộc audience |
| Signature đúng, thiếu `exp` | Đúng | Không có expiry | `401` theo policy | Bắt buộc thời hạn |
| `exp` quá hạn 10 phút | Đúng | expired | `401` | Timestamp validator |
| `nbf` sau hiện tại 10 phút | Đúng | not yet valid | `401` | Not-before validator |
| Signature/claims đúng, thiếu read scope | Đúng | Chỉ write scope | `403` | Authentication khác authorization |
| Signature/claims/scope đúng, tenant B | Đúng | Muốn truy cập order A | `403/404` theo policy | Object-level access |
| Token đã bị revoke trong DB | Có thể vẫn đúng | jti/session bị từ chối | `401/403` theo policy | Revocation không có sẵn trong signature |

### Quan trọng khi tổ chức test

- Token sai issuer phải **ký bằng cùng test key** và có aud/exp/scope đúng, để cô lập validator issuer.
- Token sai audience phải có signature, issuer và time đúng, để cô lập validator audience.
- Expired token phải hết hạn vượt skew (ví dụ 10 phút), tránh flakiness ở biên 1 giây.
- Negative test của `alg` cần thực sự tạo token theo thuật toán sai trong một case riêng; không chỉ thay string trong header rồi ký theo thuật toán khác một cách mâu thuẫn.
- Test thiếu `exp` yêu cầu helper có khả năng **không thêm claim exp**, rồi kiểm chứng custom policy tại resource server.
- Token valid thiếu scope phải được **authenticate thành công** nhưng bị access denied, nên `403`; nếu token cũng sai signature, nhận `401` sẽ không chứng minh authorization.
- Lỗi tenant access cần endpoint cụ thể: controller `GET /api/orders/{id}` nên trả `403` hoặc `404` theo quyết định chống enumeration; test phải theo contract này, không suy đoán từ endpoint danh sách.

## 15. Kiểm tra clock skew và thời gian không gây flaky CI

### 15.1. Validator cần Clock có thể kiểm soát

Để thử đúng giới hạn hết hạn, Java `Clock.fixed(...)` giúp đặt một thời điểm bất biến. Spring `JwtTimestampValidator` cho phép cấu hình skew và trong các phiên bản phù hợp hỗ trợ inject `Clock`/đồng hồ theo API tương ứng. Dù test ở tầng validator hay API, cần phân biệt:

- **Unit validator test:** gọi trực tiếp validator với `Jwt` object và clock cố định; không cần RSA/HTTP.
- **Full HTTP test:** thực sự ký token rồi dùng decoder; có thể test expired rõ ràng và nbf tương lai rõ ràng bằng giờ hệ thống.
- **Clock-skew boundary test:** chỉ làm khi có cách truyền clock vào validator/resource server thật. Không cố race thời gian thực bằng sleep vài milliseconds.

### 15.2. Ví dụ kiểm tra leeway ở tầng validator

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtTimestampValidator;

class JwtClockSkewPolicyTest {

    @Test
    void tokenSlightlyExpiredMayPassConfiguredSkew() {
        Instant now = Instant.parse("2026-12-12T10:00:00Z");

        JwtTimestampValidator validator =
            new JwtTimestampValidator(Duration.ofSeconds(30));
        validator.setClock(Clock.fixed(now, ZoneOffset.UTC));

        Jwt jwt = Jwt.withTokenValue("unit-test-only")
            .header("alg", "RS256")
            .subject("user-1")
            .issuedAt(now.minusSeconds(600))
            .expiresAt(now.minusSeconds(10))
            .claim("aud", java.util.List.of("orders-api"))
            .build();

        assertThat(validator.validate(jwt).hasErrors())
            .isFalse();
    }

    @Test
    void tokenTooOldFailsEvenWithSkew() {
        Instant now = Instant.parse("2026-12-12T10:00:00Z");

        JwtTimestampValidator validator =
            new JwtTimestampValidator(Duration.ofSeconds(30));
        validator.setClock(Clock.fixed(now, ZoneOffset.UTC));

        Jwt jwt = Jwt.withTokenValue("unit-test-only")
            .header("alg", "RS256")
            .subject("user-1")
            .issuedAt(now.minusSeconds(900))
            .expiresAt(now.minusSeconds(60))
            .build();

        assertThat(validator.validate(jwt).hasErrors())
            .isTrue();
    }
}
~~~

**Đây không phải test signature.** `Jwt.withTokenValue` tạo đối tượng Jwt trong bộ nhớ, không ký token. Nó chỉ kiểm tra quy tắc thời gian của `JwtTimestampValidator` trên một clock cố định. Nếu Spring Security version của ứng dụng không có `setClock` ở API này, dùng cơ chế clock injection tương ứng của phiên bản hoặc test validator wrapper do ứng dụng định nghĩa; không bắt buộc copy nguyên một snippet API không phù hợp.

### 15.3. Không nới skew để làm test xanh

Để tránh lỗi CI ở thời hạn gần đúng, có người tăng clock skew từ 30 giây lên 30 phút. Điều đó có thể kéo dài khả năng chấp nhận token hết hạn, đi ngược chính sách security. Thay vào đó, đồng bộ clock hạ tầng, viết test bằng fixed clock, dùng giá trị exp/nbf cách xa biên và chọn skew nhỏ theo SLA/IdP policy.

## 16. JWKS, kid, rotation và cache: verifier tin khóa nào?

JWKS (JSON Web Key Set) công bố tập public keys phục vụ verify. Trong kiến trúc RSA:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "rsa-2026-a",
      "use": "sig",
      "alg": "RS256",
      "n": "<public-modulus-base64url>",
      "e": "AQAB"
    }
  ]
}
~~~

Đây là **cấu trúc minh họa**, `n` không phải một modulus thật. Không đặt private key components (`d`, `p`, `q`...) vào JWKS public endpoint.

### 16.1. Rotation không đơn giản là thay một key ngay lập tức

Một kế hoạch hợp lý:

~~~text
T0: JWKS chứa old public key (kid=old).
T1: Provider công bố new public key (kid=new) song song old.
T2: Issuer bắt đầu ký token mới bằng new private key.
T3: Old tokens còn hiệu lực vẫn cần old public key để verify.
T4: Sau thời hạn max token lifetime + skew + cache policy,
    provider mới rút old key theo quy trình vận hành.
~~~

Nếu provider xóa old key quá sớm, token vừa phát trước rotation có thể bị `401` hàng loạt. Nếu resource server giữ JWKS cache quá lâu và không refresh được key new, token mới cũng có thể bị từ chối. Mỗi thư viện decoder có policy cache/refetch khác nhau; **đừng viết test giả định mọi unknown `kid` đều buộc refresh tức thì**.

### 16.2. Các case key rotation cần kiểm tra

| Case | JWKS state | JWT | Kỳ vọng |
| --- | --- | --- | --- |
| Token old, old key còn | old/new | kid old, old signature | Được chấp nhận nếu chưa hết hạn |
| Token new, new key có | old/new | kid new, new signature | Được chấp nhận sau JWKS refresh |
| New token chưa có public key | chỉ old | kid new | 401 cho tới khi có key hợp lệ |
| Old key đã bị rút | chỉ new | kid old | 401 nếu không còn được tin |
| Same `kid` nhưng key khác | key bị thay sai | Signature không khớp | 401 |
| Token HS256 trong hệ RS256 | RSA JWKS | Header HS256 | 401 |
| JWKS endpoint outage | Cached key có thể còn | Old valid token | Kết quả tùy cache policy đã cấu hình |
| JWKS URL bị đổi theo header của token | Trusted URL không đổi | jku bất kỳ | Không gọi URL attacker |

### 16.3. Test JWKS rotation không nên phụ thuộc cache ẩn

Một cách test có thể tạo **JwtDecoder mới** với mock JWKS endpoint được cấu hình theo từng case, hoặc tổ chức context/decoder lifecycle rõ. Nếu thay WireMock response của JWKS giữa hai request nhưng decoder vẫn cache bộ key cũ, test có thể thấy kết quả phụ thuộc thời gian và cache. Giải pháp:

- Chia case theo decoder instance/context có vòng đời riêng.
- Hoặc kiểm soát cấu hình cache TTL/refresh và timing chính xác.
- Dùng separate key IDs, không thay material dưới cùng `kid` một cách mơ hồ.
- Nếu test nhằm phát hiện behavior khi JWKS outage, xác định trước cache nóng hay lạnh.
- Dùng metrics/log metadata an toàn cho key rotation, không log JWT đầy đủ hay private key.

## 17. Kiểm thử khi JWKS/IdP unavailable

Resource server có thể cần public keys khi nhận một `kid` mới. Nếu JWKS không truy cập được, các hành vi thường gặp:

1. Decoder đã cache key phù hợp, token cũ có thể vẫn xác minh được trong giới hạn cache policy.
2. Decoder chưa có key, request có thể fail authentication, dẫn tới `401` hoặc cơ chế lỗi dependency tùy entry point/exception mapping.
3. Nhiều request cùng cache miss có thể làm dồn tải tới JWKS endpoint.
4. IdP không khả dụng để phát token mới nhưng các access tokens đang hợp lệ **không nhất thiết** phải ngừng hoạt động nếu resource server đã có key.

### Đặt bài test đúng ranh giới

- **JWKS stub test:** giả lập 503, delay, malformed JWK Set, unsupported key type, `kid` không tìm thấy.
- **HTTP resource server test:** kiểm tra hệ thống không biến lỗi key fetch thành việc “cho qua xác thực”.
- **Performance/reliability:** kiểm tra timeout và cache behavior khi JWKS down, không để thread chờ vô hạn.
- **Sandbox IdP test:** kiểm chứng discovery metadata/keys thật khi được cấp quyền, không cố gây outage cho IdP.

Không nên từ chối toàn bộ API ở tầng ứng dụng bằng cách trả token claims decode-only khi JWKS lỗi. **Fail closed** đối với authentication: nếu không xác minh được chữ ký của một token mới thì không chấp nhận token đó để lấy dữ liệu. Đồng thời, có thể đưa ra response/metric lỗi phụ thuộc ngoài giúp vận hành chẩn đoán mà không tiết lộ secret.

### Không tạo network request tới arbitrary jku

Nếu decoder tự lấy `jku` từ header token hoặc cho phép issuer/audience bất kỳ trong dynamic URL mà không có allowlist, attacker có thể khiến API truy cập internal metadata endpoint hoặc một fake JWKS của chính họ. Trusted key source phải do server cấu hình/allowlist, không lấy trực tiếp từ giá trị không tin cậy trong JWT.

## 18. Token confusion, multi-tenant và các claim tùy biến

JWT đúng chữ ký vẫn có thể bị dùng **sai ngữ cảnh**. Test signature chỉ chứng minh dữ liệu được ký bởi một private key tương ứng trusted public key; mọi quyết định quyền phải nằm ở ranh giới resource server và ứng dụng.

### 18.1. ID token không phải access token của API

Giả sử client web nhận ID token sau login, trong đó `aud=frontend-client-id`. Nếu API `orders-api` không kiểm tra audience và token type, token này có thể bị dùng như access token dù nó được cấp cho client để biết người dùng đã đăng nhập. Đây là **cross-JWT confusion**. Cách phòng tránh:

- Resource server dùng expected audience và issuer riêng cho access token.
- Với provider hỗ trợ `typ`/`token_use`/`azp` hoặc profile token cụ thể, kiểm tra theo tài liệu của provider nếu đó là yêu cầu.
- Không suy luận token type chỉ dựa vào payload có `email` hoặc `sub`.
- Không nhận token từ issuer khác vì chúng có cùng cấu trúc JSON.
- Tránh sử dụng OAuth2 ID token làm bearer access token trong API backend.

**Một token có chữ ký đúng vẫn phải bị `401` nếu phát hành cho một audience khác.**

### 18.2. Multi-tenant trust có hai tầng

**Tầng 1: xác thực issuer/token.** Token của tenant/realm đúng được verify bằng trusted key source và issuer được phép.

**Tầng 2: quyền đối với tenant/business resource.** Claim `tenant_id=tenant-a` có thể được resource server đọc, nhưng user còn phải được phép thực hiện action cần thiết trong tenant đó. Nếu quyền membership có thể bị thu hồi trước khi JWT hết hạn, có thể cần thêm kiểm tra state tại DB hoặc service phân quyền.

~~~text
Token A:
  iss=https://issuer-a.example.test
  aud=orders-api
  sub=user-123
  tenant_id=tenant-a
  scope=orders.read

Request:
  GET /api/orders?tenant=tenant-b

Điều không được làm:
  chấp nhận tenant=b chỉ vì user có scope orders.read.

Điều cần thực hiện:
  áp policy xác thực issuer/tenant và giới hạn dữ liệu
  theo tenant thực sự đã được phép, không theo query tùy ý.
~~~

Trong multi-issuer, không được nối `iss` tùy ý thành URL JWKS. Nếu API cần chấp nhận nhiều issuers, từng issuer phải nằm trong **allowlist** và gắn với issuer-specific decoder, key source, audience và claim mapping được kiểm chứng.

### 18.3. Thay đổi quyền trước khi token hết hạn

Một user có token `orders.write`, sau đó bị thu hồi quyền ở phút thứ ba, nhưng token `exp` còn mười phút. Tùy thiết kế:

- Resource server tự verify chữ ký/claim đã ký có thể vẫn thấy scope cũ tới khi hết hạn.
- Nếu cần revoke ngay, dùng session/version/revocation state, introspection hoặc policy check online.
- `jti` trong token không tự động tạo danh sách từ chối; phải xây state và kiểm tra thật.
- Token rotation hoặc refresh token revocation không tự làm access token JWT đã phát hành mất hiệu lực nếu resource server không có cơ chế bổ sung.
- Cache quyền của user/tenant cũng cần TTL/invalidation, tương tự cache dữ liệu khác.

**Không hứa “logout làm mọi JWT hết hiệu lực tức thì” chỉ bằng cách xóa token khỏi browser.** Test security phải mô tả sự bảo đảm thực tế.

## 19. Test bổ sung: thiếu claim, audience dạng mảng và giới hạn tuổi token

Trong ví dụ phần 9, `requiredClaims` yêu cầu `aud`, `exp`, `sub` và `tenant_id`. Một bộ integration test tốt nên có các trường hợp **đủ chữ ký** nhưng thiếu từng claim này.

### 19.1. Thiếu exp là một bài test khác expired

Để tạo JWT **không có `exp`** bằng Nimbus, không gọi `expirationTime(...)` trên `JWTClaimsSet.Builder`:

~~~java
JWTClaimsSet withoutExp = new JWTClaimsSet.Builder()
    .issuer(ISSUER)
    .subject("user-integration")
    .audience(AUDIENCE)
    .issueTime(new Date())
    .claim("scope", "orders.read")
    .claim("tenant_id", tenantA)
    .build();

SignedJWT jwt = new SignedJWT(
    new JWSHeader.Builder(JWSAlgorithm.RS256)
        .keyID(KID)
        .build(),
    withoutExp
);

jwt.sign(new RSASSASigner(
    (RSAPrivateKey) SIGNING_KEY.getPrivate()
));

assertThat(getOrders(jwt.serialize()).getStatusCode())
    .isEqualTo(HttpStatus.UNAUTHORIZED);
~~~

Đây là đoạn ví dụ đặt **bên trong** test class phần 13, sử dụng các constants/helpers đã khai báo. Nó chứng minh policy required-exp thật; token `exp` 10 phút trong quá khứ chỉ kiểm tra timestamp validator.

### 19.2. Audience có thể là danh sách

Một token được phép cho nhiều resources có thể chứa:

~~~json
{
  "aud": ["orders-api", "reports-api"]
}
~~~

Với policy “`aud` **chứa** `orders-api`” như phần 9, nó có thể được chấp nhận. Một token chỉ có `["reports-api"]` phải `401`. Nếu policy đòi **audience duy nhất** để hạn chế cross-resource token reuse, validator phải so chính xác tập audiences thay vì `contains`. Đây là lựa chọn kiến trúc, không có một quy tắc chung thích hợp cho tất cả hệ thống.

### 19.3. iat và maximum lifetime

Giả sử IdP bị cấu hình phát access token có `exp` sau 24 giờ dù API chỉ chấp nhận lifetime tối đa 15 phút. Signature, issuer và aud vẫn có thể đúng. Nếu API cần policy giới hạn vòng đời, thêm validator custom:

~~~java
OAuth2TokenValidator<Jwt> maxLifetime = token -> {
    Instant issuedAt = token.getIssuedAt();
    Instant expiresAt = token.getExpiresAt();

    boolean acceptable = issuedAt != null
        && expiresAt != null
        && !expiresAt.isBefore(issuedAt)
        && !expiresAt.isAfter(
            issuedAt.plus(java.time.Duration.ofMinutes(15))
        );

    if (acceptable) {
        return OAuth2TokenValidatorResult.success();
    }

    return OAuth2TokenValidatorResult.failure(
        new OAuth2Error(
            "invalid_token",
            "JWT lifetime exceeds policy",
            null
        )
    );
};
~~~

Đây là **policy tùy chọn**: nhiều IdPs có quy tắc lifetime khác nhau, và `iat` không nhất thiết là claim bắt buộc trong mọi access-token format. Chỉ áp khi issuer contract và nghiệp vụ yêu cầu. Nếu `iat` nằm trong tương lai quá xa, có thể cần validator riêng có clock/skew; max-lifetime đơn thuần không tự phát hiện điều đó.

## 20. Khi nào cần test với IdP sandbox hoặc Testcontainers Keycloak?

Bài phần 13 kiểm tra **resource server code thật** bằng RSA key và trusted JWKS stub. Nhưng nó không chứng minh Authorization Server bên ngoài thật sự phát hành access token có audience, scope, claim names, signing algorithms và endpoint metadata như ta giả định.

Có ba phạm vi rõ ràng:

| Mục tiêu | Tool/môi trường | Bằng chứng |
| --- | --- | --- |
| Quy tắc scope/role ở endpoint | `MockMvc` + `jwt()` | Authorization logic, không phải signature |
| Verify JWT, JWKS và claims | JWT ký thật + WireMock JWKS + Spring Resource Server | Decoder/filters xử lý token thật theo policy |
| IdP profile phát token thực | IdP test server/container hoặc sandbox được cấp phép | Real issuance/discovery/claim mapping của IdP cụ thể |

### 20.1. Keycloak/Testcontainers có giá trị khi cần IdP end-to-end

Một Keycloak container hoặc IdP test instance có thể giúp kiểm tra:

- OAuth2 client credentials/authorization flow theo phạm vi test.
- Realm/client/scope config và JWT claims thực tế.
- JWKS/discovery metadata và key rotation behavior do IdP tạo ra.
- Access token khác ID token thế nào đối với client/API.
- Mapping issuer, audience và scope từ test identity configuration.

Tuy nhiên, một Keycloak container khởi động mỗi JUnit method có thể rất nặng và không cần thiết để test một validator thời gian. Đặt IdP E2E trong integration suite riêng, quản lý test realm/client/secret an toàn và cleanup. Dùng JWKS stub cho các negative tests cryptographic và claim matrix để suite nhanh, xác định.

### 20.2. Sandbox bên ngoài phải là opt-in

Nếu tổ chức sử dụng IdP SaaS test tenant, cần:

- Trusted sandbox issuer/realm, test client ID và secret trong CI secrets.
- Host/issuer allowlist để không gửi credential sang môi trường khác.
- Test account ít quyền, token lifetime/role phù hợp và dữ liệu không nhạy cảm.
- Tần suất, quota và rate limits được provider chấp thuận.
- Không phát JWT/refresh token vào logs hay test reports.
- Không cố brute-force, gây outage hoặc tấn công sandbox.
- Trường hợp IdP lỗi có thể được phân loại là **external dependency outage**, không tự quy mọi lần CI đỏ là code regression.

Không lấy token production hoặc gọi production IdP tùy tiện chỉ để “kiểm thử thật hơn”. Đường production có yêu cầu quyền và giám sát riêng.

### 20.3. Không thay thế real JWT verification bằng mock IdP response

Một test stub trả JSON `{"access_token":"abc.def.ghi"}` không tự chứng minh Resource Server verify JWT. Test đó phù hợp ở client token acquisition boundary, còn API JWT authentication phải có token được ký thật hoặc một IdP thực như đúng phạm vi đã chọn.

## 21. Kết hợp PostgreSQL, Kafka và token trong integration test nghiệp vụ

Resource Server authorization là cổng đầu tiên. Sau đó application có thể ghi DB, outbox và gửi Kafka. Một bài integration test quan trọng cần xác minh **request bị từ chối không tạo tác dụng phụ**.

~~~mermaid
flowchart LR
    U["HTTP request + Bearer JWT"] --> S["Spring Security"]
    S -->|"401 invalid token"| X["Không vào business service"]
    S -->|"403 thiếu scope"| Y["Không tạo output"]
    S -->|"Authorized"| B["OrderApplicationService"]
    B --> TX["PostgreSQL transaction"]
    TX --> ORD[("orders")]
    TX --> OUT[("outbox_events")]
    OUT --> K["Kafka publisher"]
~~~

### 21.1. Ma trận security + side effect

| Request | HTTP | PostgreSQL | Kafka/outbox |
| --- | --- | --- | --- |
| Không có bearer | 401 | Không có order mới | Không có event mới |
| Token sai signature | 401 | Không có order mới | Không có event mới |
| Token đúng chữ ký nhưng sai aud | 401 | Không có order mới | Không có event mới |
| Token expired | 401 | Không có order mới | Không có event mới |
| Token valid, thiếu `orders.write` | 403 | Không có order mới | Không có event mới |
| Token valid, có write scope, sai tenant ownership | 403/404 theo policy | Không sửa row tenant khác | Không có event sai |
| Token valid, có write scope, đủ business conditions | 201/200 theo contract | Ghi đúng order của tenant | Outbox event đúng |
| Token valid nhưng lỗi constraint/gateway | Theo error contract | Transaction rollback đúng | Không có event commit sai |

Khi test HTTP `RANDOM_PORT`, server thread quản lý transaction riêng. `@Transactional` trên JUnit method **không rollback** dữ liệu server đã commit. Tạo fixture đã commit trước request, dùng request ID/tenant riêng và cleanup theo khóa owner. Nếu publisher nền chạy song song, phải chờ event/offset đúng hoặc tắt publisher **chỉ trong test không kiểm chứng Kafka** bằng flag có thật, tránh race.

### 21.2. Kafka message cần mang danh tính gì?

Không tự đưa raw bearer token vào Kafka event: token có thể hết hạn, chứa thông tin nhạy cảm và được phát cho một audience khác. Nếu downstream consumer cần truy nguyên actor, có thể lưu **subject ID/tenant/correlation** đã được verify và giới hạn trường phù hợp policy audit, hoặc dùng token exchange/delegation theo hợp đồng rõ khi thực sự cần upstream user authorization.

Không cho consumer Kafka coi `sub` trong event payload là một JWT đã verify; event có contract và trust boundary riêng. Nếu chính event được ký, đó là hệ thống chữ ký message khác, không mặc nhiên kế thừa chữ ký access token HTTP.

### 21.3. Không dùng MockMvc jwt() để chứng minh forbidden side effects của invalid signature

Một request gửi vào controller với `jwt()` đã có Authentication trước khi security filter decode token. Kết quả “không ghi DB khi claim issuer sai” có thể vô nghĩa nếu request bị từ chối vì thiếu scope hoặc controller không được gọi. Với **invalid signature/issuer/audience/exp**, dùng HTTP real-JWT setup như phần 13 để chứng minh security filter từ chối request trước khi business layer tạo side effect.

## 22. Những lỗi thường gặp và cách chẩn đoán

| Dấu hiệu | Nguyên nhân hay gặp | Cách kiểm tra |
| --- | --- | --- |
| Token sửa payload vẫn được API chấp nhận | Decode-only hoặc mock decoder trong integration test | Bật real decoder, test tampered JWT |
| Token đúng chữ ký của realm khác vẫn pass | Thiếu issuer validation | Pin `iss`, kiểm tra sai realm |
| Access token của API B gọi được API A | Thiếu `aud` validator | Bắt buộc API-specific audience |
| ID token client dùng được như access token | Token confusion | Xác minh aud và token profile |
| Token hết hạn 1 giây vẫn pass | Clock skew cho phép | Test quá hạn rõ, xác định skew policy |
| Token thiếu `exp` vẫn pass | Validator chỉ kiểm tra khi exp hiện diện | Required-exp validator |
| `nbf` tương lai vẫn pass | Timestamp validator vắng hoặc mock | Real signed token với nbf +10 phút |
| Token `scope` đúng nhưng API trả 403 | Authority mapping khác claim source | Inspect converter config và `SCOPE_` |
| Token hợp lệ nhưng tenant B thấy data A | Chỉ check scope, bỏ qua ownership | Filter SQL theo tenant đã verify |
| Không có token mà vẫn vào endpoint | SecurityFilterChain match sai / permitAll | Test HTTP 401 và URL mappings |
| JWK mới sau rotation bị 401 | Decoder cache chưa refresh hoặc kid mismatch | Test keys/decoder lifecycle riêng |
| JWK endpoint outage gây lỗi hàng loạt | Không có cache/timeout phù hợp | Test cache warm/cold và fail-closed |
| JWT HS256 được nhận trong API RS256 | Algorithm confusion | Config alg allowlist, negative test |
| App gọi URL lấy key từ token header | Trust sai/JWK injection/SSRF | Chỉ dùng JWKS server-configured |
| JWT test với `jwt()` luôn 200 dù iss sai | Request post-processor bypass decoder | Real signed token test |
| CI suite pass một mình, fail khi ghép | Test key/JWKS/container lifecycle, dữ liệu chia sẻ | Unique resources và `@DirtiesContext` phù hợp |
| HTTP test đọc DB fixture không thấy | Fixture chưa commit ở JUnit transaction | Commit trước server request |
| Security tests đột nhiên đỏ do IdP sandbox | Ngoại hệ downtime/quota/secret | Phân loại local vs external suite |
| JWT xuất hiện trong CI log | Debug log raw Authorization | Redact/mask, chỉ log metadata |
| User bị revoke quyền nhưng token vẫn hoạt động | Không có revocation policy | Short TTL/introspection/session version |

### Một quy trình điều tra theo tầng

1. Kiểm tra request có thực sự đi qua Spring Security filter chain hay test đang dùng `jwt()`/`@WithMockUser`.
2. Kiểm tra decoder được chọn, JWKS URL đến từ cấu hình tin cậy và signing algorithm allowlist.
3. Với token có chữ ký thật, xác định fail ở signature, issuer, audience hay timestamp. Không cần log nguyên bearer token.
4. Nếu token đã authenticate nhưng bị `403`, kiểm tra scopes/authorities và resource ownership.
5. Nếu user A đọc được data tenant B, xem query/DB authorization; signature pass không giải quyết lỗi đó.
6. Nếu chỉ fail khi chạy suite, xem context cache, WireMock key server, container lifecycle và fixture dùng chung.
7. Nếu chỉ fail với sandbox IdP, xem issuer/keys/claim mapping/clock skew và quota thay vì sửa unit tests để che lỗi.

## 23. Bài tập: bảo vệ Orders API đa tenant

Một hệ thống có:

- `GET /api/orders`: cần `orders.read`, chỉ trả order của tenant đã cấp quyền.
- `POST /api/orders`: cần `orders.write`, tạo order/outbox trong PostgreSQL.
- JWT từ issuer `https://login.example.test/realms/orders`, audience `orders-api`, ký RS256, có `sub`, `tenant_id`, `scope`, `exp`.
- API đọc keys từ endpoint JWKS được cấu hình.
- Outbox publisher đưa event `OrderCreated` lên Kafka.
- Có hai tenants `A` và `B`, hai users; một user vừa bị thu hồi quyền ghi.

### Yêu cầu

1. Vì sao API không được chỉ Base64URL decode token và lấy `tenant_id`?
2. Token của realm khác nhưng `sub`/`scope` giống hệt có được chấp nhận không? Giải thích vai trò issuer.
3. Một token hợp lệ `aud=["payments-api"]` có được đọc Orders API không?
4. Viết policy `exp`/`nbf` với clock skew 30 giây; thiết kế một token expired xa và một token not-yet-valid xa để test không flaky.
5. Cấu hình `NimbusJwtDecoder` chỉ tin RS256 và validate issuer, audience, expiry bắt buộc.
6. Viết một `MockMvc jwt()` case `orders.read` → 200 và không có read scope → 403; nêu giới hạn.
7. Dùng RSA test key + JWKS WireMock để kiểm tra tampered signature và wrong key → 401.
8. Dùng PostgreSQL Testcontainers tạo row tenant A/B, rồi xác minh token tenant A không đọc/ghi row của B.
9. Với POST có token invalid hoặc thiếu scope, assert không có committed order hoặc outbox event.
10. Thiết kế test key rotation old/new `kid` với decoder cache lifecycle rõ.
11. Nếu user mất quyền ghi khi JWT còn hiệu lực, giải thích policy revoke phù hợp.
12. Phân loại ca nào chạy mỗi PR, ca nào cần IdP sandbox hoặc reliability suite.

### Gợi ý đáp án

| Câu hỏi | Hướng xử lý |
| --- | --- |
| Decode-only | Không có signature verification, attacker có thể sửa claims |
| Wrong issuer | Từ chối dù key/JSON khác phần nào vẫn có vẻ hợp lệ |
| Wrong audience | 401 vì token không được phát cho Orders API |
| Exp/nbf | Dùng validator thật, test lệch ±10 phút, policy skew nhỏ |
| Decoder | Trusted JWKS URL, allowlist RS256, issuer + aud + required exp |
| MockMvc | Test authority rules, không xác minh chữ ký thật |
| Real JWT | Nimbus SignedJWT ký RSA, public JWK trên stub, HTTP bearer thật |
| Tenant | Query filter theo tenant đã verify, test two-tenant fixture |
| Side effects | 401/403 không commit order/outbox hoặc phát Kafka event |
| Rotation | Old/new JWK overlap, tách decoder cache theo test |
| Revocation | Introspection/revoke list/session version/short access lifetime tùy SLA |
| CI | Local deterministic mỗi PR; sandbox IdP có quyền và tần suất riêng |

### Bài tập phân tích sai lệch test

Đồng nghiệp viết:

~~~java
@Test
void rejectsWrongIssuer() throws Exception {
    mvc.perform(get("/api/orders")
        .with(jwt().jwt(token ->
            token.claim("iss", "https://evil.example.test")
        ))
    ).andExpect(status().isUnauthorized());
}
~~~

Vì sao test này không bảo đảm kiểm tra issuer? `jwt()` **không gọi JwtDecoder**; request đã được gắn Authentication nhân tạo. Nếu request bị `401` do một security filter khác hoặc do cấu hình test sai, điều đó vẫn không chứng minh issuer validator đã chạy. Cách đúng để kiểm tra issuer là tạo JWT ký thật, có signature/time/audience đúng nhưng `iss` sai, gửi header Bearer qua resource server thật rồi assert `401`.

## 24. Checklist review JWT integration tests trước khi chạy CI

- [ ] Phân biệt decode JWT, signature verification, claim validation và authorization.
- [ ] Resource server chỉ chấp nhận thuật toán JWS được phê duyệt; không cho `alg=none`.
- [ ] Public keys được lấy từ JWKS source được cấu hình tin cậy, không theo arbitrary token header URL.
- [ ] Có test JWT được ký bằng đúng private key test và accept path thành công.
- [ ] Có test payload bị sửa sau khi ký → 401.
- [ ] Có test private key khác hoặc `kid` không hợp lệ → 401.
- [ ] Có test algorithm không được hỗ trợ → 401 nếu thuộc policy.
- [ ] Có test issuer sai dù signature đúng → 401.
- [ ] Có test audience sai hoặc vắng dù signature đúng → 401 theo policy.
- [ ] Có test expired token và future-`nbf`, cách xa clock skew.
- [ ] Nếu `exp` bắt buộc, có test token thiếu exp, không chỉ exp quá hạn.
- [ ] `iat`/maximum lifetime được kiểm tra riêng nếu contract yêu cầu.
- [ ] Clock skew nhỏ, có chủ đích, và boundary tests dùng clock cố định.
- [ ] Access token và ID token không bị chấp nhận thay thế cho nhau do thiếu audience/profile.
- [ ] Token hợp lệ thiếu scope nhận 403, không đánh đồng với invalid token 401.
- [ ] Scope/role authorities được ánh xạ theo issuer contract thật.
- [ ] Authorization của tenant/row không chỉ dựa vào quyền endpoint.
- [ ] Có test tenant A không thấy dữ liệu tenant B trên PostgreSQL thật.
- [ ] Invalid token hoặc thiếu quyền không gây commit DB/outbox/Kafka side effect.
- [ ] Không dùng `jwt()`/`@WithMockUser` để tuyên bố đã xác minh RSA signature.
- [ ] Integration test dùng `NimbusJwtDecoder` thật và public JWKS stub có port động.
- [ ] Private test key không nằm trong repository như production credential hoặc secret dùng chung.
- [ ] JWKS rotation, key cache và outage có bài kiểm tra theo phạm vi hệ thống.
- [ ] Không dùng `@Transactional` của JUnit HTTP test để giả định rollback server transaction.
- [ ] Fixtures và keys có ownership rõ, không ảnh hưởng test khác khi CI chạy song song.
- [ ] Spring TestContext và container/stub lifecycle không giữ endpoint đã dừng.
- [ ] Không log JWT/bearer token, private key, ID token hay dữ liệu nhạy cảm trong CI.
- [ ] IdP sandbox tests được cấp quyền/opt-in và không làm mọi PR phụ thuộc vào uptime bên ngoài.
- [ ] Từng test ghi rõ đã chứng minh rule nào và còn ranh giới nào chưa kiểm tra.

**Nguyên tắc cốt lõi:** JWT chỉ đáng tin khi resource server **xác minh chữ ký với trusted key**, **kiểm tra issuer và audience**, **áp chính sách thời gian**, sau đó **thực thi scope và quyền dữ liệu**. Test `jwt()` của Spring Security hữu ích cho authorization nhưng không phải bằng chứng mật mã. Để kiểm tra đường xác thực thực sự, hãy gửi **JWT ký RSA thật** qua HTTP đến Spring Boot Resource Server sử dụng `NimbusJwtDecoder` thật và JWKS stub đáng tin, rồi kiểm tra PostgreSQL/side effects sau khi request được chấp nhận hoặc bị từ chối. Bằng chứng nhiều tầng như vậy giúp phát hiện token confusion, issuer/audience drift, expired-token bugs và lỗi phân quyền trước khi chúng trở thành sự cố production.
