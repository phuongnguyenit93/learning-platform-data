# Tích hợp OAuth2 hoặc OIDC trong môi trường kiểm thử phù hợp

> **Chương:** Xác thực và phân quyền  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Định hướng:** Học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

Một API có thể vượt qua hàng trăm bài `@WithMockUser` và vẫn bị lỗi khi triển khai: token do Identity Provider phát hành không khớp `issuer`, khóa JWKS đổi nhưng resource server dùng cache cũ, JWT hợp lệ của ứng dụng **A** lại được API **B** chấp nhận, hoặc người dùng tenant này đọc được đơn hàng của tenant khác. Những lỗi đó xảy ra **tại điểm nối** giữa giao thức OAuth2/OIDC, lớp bảo mật Spring, hệ thống cấp danh tính và dữ liệu nghiệp vụ; một mock security context không đủ chứng minh.

Ngược lại, không nên khởi động Keycloak/Identity Provider thật cho mọi kiểm thử validation của controller. Có nhiều mức kiểm thử phù hợp, từ mock principal cho quyết định phân quyền cục bộ, tới JWT thật được ký bởi khóa thử nghiệm và JWKS phục vụ qua HTTP, rồi OIDC Authorization Code/PKCE với Identity Provider chạy trong Testcontainers. Bài này hướng dẫn chọn **mức tích hợp nhỏ nhất vẫn giữ các ranh giới có rủi ro**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **OAuth 2.0 ủy quyền truy cập** với **OpenID Connect (OIDC) xác thực danh tính**, access token và ID token.
2. Vẽ đường đi của `Authorization Code + PKCE`, `Client Credentials`, resource server JWT và opaque token introspection.
3. Chọn `@WithMockUser`, `SecurityMockMvcRequestPostProcessors.jwt()`, JWKS HTTP stub, IdP sandbox/Keycloak Testcontainers hoặc provider staging phù hợp với mục tiêu test.
4. Cấu hình Spring Security Resource Server để kiểm tra chữ ký, thuật toán, issuer, audience, expiry, scope và claim tenancy; kiểm chứng **401 khác 403**.
5. Viết JUnit 5 + `@SpringBootTest(RANDOM_PORT)` sử dụng JWT **được ký thật**, một JWKS endpoint do test điều khiển, và PostgreSQL Testcontainers để kiểm tra phân quyền theo tenant.
6. Kiểm thử JWKS key rotation, cache, IdP outage, timeout, token bị làm giả, claim thiếu, key ID không hợp lệ và hạn chế replay đúng phạm vi.
7. Kiểm tra OAuth2 Login/OIDC discovery, redirect URI, `state`, `nonce`, PKCE, cookies/session và token exchange qua browser/server thật.
8. Thiết kế kiểm thử CI ổn định, không dùng secrets production, không tắt TLS/CSRF vô điều kiện, và có ma trận bằng chứng rõ ràng.

## 1. Bài toán xuyên suốt: Orders API có người dùng và tenant

Giả sử nền tảng Orders cung cấp:

- `GET /api/orders/{id}`: người dùng có scope `orders.read` chỉ được đọc đơn thuộc tenant của mình.
- `POST /api/orders`: yêu cầu scope `orders.write`; service kiểm tra tồn kho, ghi order + outbox vào PostgreSQL; một worker có thể publish Kafka sau commit.
- `GET /api/me`: trả về danh tính và scopes từ access token **đã được resource server xác minh**.
- Một giao diện web dùng OIDC login để đưa người dùng đến IdP; giao diện nhận session/cookie riêng, còn Orders API bảo vệ bằng Bearer access token.

```mermaid
flowchart LR
    U["Browser / mobile / service client"] -->|"Authorization Code + PKCE / client credentials"| IDP["Identity Provider / Authorization Server"]
    IDP -->|"ID token (OIDC) + access token"| U
    U -->|"Authorization: Bearer access_token"| API["Spring Security filter chain"]
    API -->|"Verify signature, iss, aud, exp, scopes"| JWK["JWKS endpoint / key cache"]
    API --> C["OrderController"]
    C --> S["OrderService + tenant policy"]
    S --> DB[("PostgreSQL")]
    S -.-> OUT["Outbox / Kafka"]
```

**Quy tắc quan trọng:** Resource Server **không nên dùng ID token của OIDC làm Bearer access token** chỉ vì hai loại đều có thể là JWT. ID token được phát hành để **client xác minh phiên đăng nhập**; access token được phát hành để **API kiểm tra quyền truy cập**. Các mục tiêu, audience, claims và validation rules khác nhau.

### Các câu hỏi cần kiểm chứng riêng

| Câu hỏi | Điều phải chạy thật | Điều có thể được thay |
|---|---|---|
| Controller map body và status đúng khi có principal? | Spring MVC, controller | Principal/mock service |
| Filter có từ chối chữ ký JWT giả? | Bearer filter, JwtDecoder, JWS verification | IdP bằng JWKS server test |
| Token được cấp cho API khác có bị từ chối? | Audience validator thật | Provider được stub keys |
| Token có scope hợp lệ nhưng tenant khác thì sao? | Filter, policy service, PostgreSQL thật | IdP dùng test token ký hợp lệ |
| OIDC login có đúng `state`, `nonce` và PKCE? | Browser/session/cookie + OAuth2 client + IdP protocol | IdP test/sandbox thay provider production |
| Client Credentials có lấy token thật không? | Client registration, token endpoint HTTP, OAuth2 client manager | Authorization Server có kiểm soát |
| JWKS rotation hoặc IdP outage có làm API fail-open? | Resource server decoder + HTTP JWKS/client cache | IdP được fault-inject |
| User có tạo order nhưng Kafka không có event? | HTTP/service/PostgreSQL/outbox | Kafka cần test riêng nếu chưa chạy |

## 2. OAuth2 và OIDC không phải cùng một giao thức

**OAuth 2.0** tập trung vào cấp và sử dụng quyền truy cập: một authorization server phát hành access token để một client gọi protected resource. **OIDC** xây trên OAuth2, bổ sung lớp nhận diện người dùng như `id_token`, `openid` scope, UserInfo, discovery và những quy tắc về `nonce`, claims, xác thực client.

| Khái niệm | Vai trò và ý nghĩa | Điều test cần quan sát |
|---|---|---|
| **Resource owner / end user** | Chủ thể cho phép truy cập hoặc đăng nhập | Chính sách login/consent nếu thuộc scenario |
| **OAuth2 client** | Ứng dụng yêu cầu access token | Client ID, authentication, scopes, redirect URI, PKCE |
| **Authorization Server / IdP** | Phát hành token, vận hành authorize/token/JWKS | Issuer, token endpoint, key rotation, grant policy |
| **Resource Server** | API nhận Bearer token và quyết định truy cập | Chữ ký/introspection, claims, scope, business ownership |
| **Access token** | Quyền truy cập resource, dạng JWT hoặc opaque | Signature/introspection, audience, issuer, expiry, scope |
| **ID token (OIDC)** | Thông tin xác thực phiên người dùng dành cho client | Issuer, client audience, nonce/exp và OIDC validation |
| **Refresh token** | Cho phép client xin access token mới theo policy | Storage an toàn, rotation/revocation, grant restrictions |
| **JWKS** | Danh sách public keys để kiểm tra chữ ký JWS | `kid`, thuật toán/khóa, cache, rotation/outage |
| **Scope** | Quyền được cấp cho client/token | Mapping sang authority, không tự thay thế tenant ownership |
| **Role/permission** | Chính sách ứng dụng, có thể nằm ở IdP hoặc DB | Mapping đúng, giới hạn tenant/đối tượng |

Đừng giả định mọi access token là JWT. Nhiều IdP phát hành **opaque access token** cần introspection; resource server không thể kiểm tra chữ ký JWT của một chuỗi token không có cấu trúc JWS.

### Token đúng chữ ký chưa đủ để được phép đọc dữ liệu

Một JWT hợp lệ có thể chứa:

```json
{
  "iss": "https://login.example.test/realms/orders",
  "sub": "alice",
  "aud": ["orders-api"],
  "scope": "orders.read",
  "tenant_id": "tenant-a",
  "iat": 1760000000,
  "exp": 1760000300
}
```

Ví dụ claims mang tính minh họa; timestamp chỉ là số giả định, không dùng làm fixture có hiệu lực ở ngày test thực tế. Những điều cần kiểm tra **độc lập**: chữ ký/`alg`/`kid`, issuer, audience, expiry/`nbf`, quyền `orders.read`, và **đơn hàng được yêu cầu có thuộc `tenant-a` hay không**. Token hợp lệ **không** mặc định cho phép đọc mọi order ID.

## 3. Những luồng OAuth2/OIDC cần mô phỏng đúng

### Authorization Code + PKCE cho người dùng tương tác

```mermaid
sequenceDiagram
    participant B as Browser / public client
    participant C as OAuth2 client / app
    participant IDP as Authorization Server / OIDC
    B->>C: Bắt đầu đăng nhập
    C->>C: Sinh state, nonce (OIDC), code_verifier, code_challenge
    C-->>B: Redirect authorize URL + state + PKCE challenge
    B->>IDP: User login + consent (tùy cấu hình)
    IDP-->>B: Redirect về redirect_uri với code và state
    B->>C: Callback?code=...&state=...
    C->>C: Kiểm tra state từ phiên ban đầu
    C->>IDP: POST /token với code, verifier, client auth nếu cần
    IDP-->>C: Access token, ID token nếu OIDC, có thể refresh token
    C->>C: Validate ID token issuer/audience/nonce/exp
    C-->>B: Tạo phiên ứng dụng / trả kết quả login
```

`state` liên kết callback với login transaction, giúp chống CSRF/login injection. `nonce` dùng để ràng buộc ID token vào authentication request khi OIDC yêu cầu. **PKCE** ràng buộc authorization code với `code_verifier` bí mật theo phiên: server kiểm tra `S256(code_verifier)` trùng challenge đã gửi. Không coi “client có secret” là lý do tự bỏ `state`/PKCE khi luồng yêu cầu chúng.

### Client Credentials cho machine-to-machine

```text
service A --POST /token grant_type=client_credentials--> IdP
service A <-- access_token (scope=inventory.read) ----- IdP
service A --GET /inventory Authorization: Bearer token--> service B
service B --verify token or introspect--> permit/deny
```

Không có end-user login/ID token mặc định trong Client Credentials. Token có thể đại diện **client identity** chứ không phải user, nên authorization không được ngầm giả định `sub` là email hay tên người dùng.

### Refresh token

Refresh token là credential nhạy cảm do client giữ theo policy. Test có thể cần xem refresh grant, token rotation, revoked refresh token và concurrency khi nhiều requests cùng thấy access token hết hạn. Không lưu refresh token vào fixtures/logs Git. Resource Server thông thường **không trực tiếp dùng refresh token** để truy cập protected endpoint.

### Luồng không nên đưa vào bộ test hiện đại như mặc định

`Implicit grant` và `Resource Owner Password Credentials` không phải lựa chọn mặc định cho client mới; tránh thiết kế các tests bắt buộc những luồng cũ chỉ vì dễ xin token. Chọn luồng hợp đồng/kiến trúc thực sự triển khai và đặt policy bảo mật rõ ràng.

## 4. Mức độ tích hợp: chọn đúng test double

| Mức | Công cụ | Điều đã kiểm chứng | Chưa được kiểm chứng |
|---|---|---|---|
| **L0: authorization unit** | Gọi policy function với identity/scopes giả | Policy logic/decision table | Spring filter, JWT, IdP, database |
| **L1: MVC security slice** | `@WebMvcTest` + `@WithMockUser`/`jwt()` | Mapping, CSRF/security rules có mặt trong slice, controller | Crypto JWT/JWKS thật, HTTPS IdP |
| **L2: Spring resource-server integration** | `@SpringBootTest` + JWT thật ký bởi test RSA key + JWKS HTTP stub | Bearer filter, JWS signature, issuer/audience, scope mapping | OIDC login/token issuance thực |
| **L3: API + persistence** | `RANDOM_PORT` + L2 + PostgreSQL Testcontainers | HTTP socket, SecurityFilterChain, tenant ownership, committed DB effects | Kafka/IdP live nếu không chạy |
| **L4: OAuth2/OIDC flow** | Keycloak Testcontainers hoặc protocol-compliant IdP test | Discovery, authorize/callback, token exchange, session, PKCE/nonce theo flow | Production IdP federation/HA |
| **L5: provider sandbox/contract** | IdP staging/sandbox với tài khoản/realm test | Định dạng token/cấu hình kết nối tương thích IdP do bên ngoài vận hành | SLA, outages của IdP production |

**Quyết định cốt lõi:** Khi mục tiêu là **controller phản hồi `403` nếu thiếu scope**, một principal mock là hợp lý. Khi mục tiêu là **JWT có sai chữ ký bị từ chối**, phải gửi token thật qua `Authorization` và dùng decoder thật. Khi mục tiêu là **authorization code/PKCE**, một JWKS stub **không đủ**, vì nó chưa vận hành authorize/token endpoints và session.

### Tên test không tự tạo bằng chứng

`OrdersSecurityIntegrationTest` dùng `@MockitoBean JwtDecoder` luôn trả `Jwt` hợp lệ chỉ chứng minh filter và policy trên output mock; nó **không chứng minh** signature verification hoặc issuer/audience validation. Tương tự, một test gọi `controller.getOrder(userId)` trực tiếp sẽ bỏ qua `SecurityFilterChain`; phải dùng `MockMvc` hoặc HTTP thực tùy boundary.

## 5. HTTP status và lỗi xác thực cần phân biệt

| Input | Thường là kết quả | Vì sao |
|---|---|---|
| Không có access token vào protected endpoint | `401 Unauthorized` | Chưa xác thực |
| Bearer token sai signature, hết hạn, sai issuer/audience | `401` | Token không hợp lệ |
| Token hợp lệ nhưng thiếu scope/authority | `403 Forbidden` | Đã xác thực nhưng không đủ quyền |
| Token hợp lệ và scope đủ nhưng order thuộc tenant khác | `403` hoặc `404` theo policy | Quyền truy cập object/tenant bị từ chối |
| OIDC callback thiếu `state` hoặc sai `nonce` | Login thất bại; lỗi/redirect theo OAuth2 client | Không được tạo phiên đăng nhập hợp lệ |
| IdP JWKS không reachable khi decoder cần khóa | Xác thực thất bại hoặc lỗi dịch vụ có kiểm soát | Không được fail-open và tin token chưa xác minh |

HTTP `401` có thể có `WWW-Authenticate: Bearer ...` theo chuẩn và Spring Security config; `403` có thể trả `insufficient_scope` khi thích hợp. Không bắt test phải có chính xác một message body trừ khi API contract quy định. Quan trọng hơn: **không có protected side effect** khi access token không hợp lệ hoặc quyền không đủ.

### 404 để không lộ sự tồn tại của object

Nếu tenant A yêu cầu ID của đơn hàng tenant B, API có thể chọn `404 Not Found` để không tiết lộ object tồn tại. Đó là policy hợp lệ khi được định nghĩa rõ; test cần bảo đảm truy vấn/authorization **không trả body hoặc metadata của B**. Không đánh giá 404 là “bảo mật sai” chỉ vì cũng có thể dùng 403.

## 6. Thiết kế JWT validation: chữ ký là một điều kiện, không phải toàn bộ

Một Spring Resource Server dùng JWT cần kiểm tra:

| Nhóm | Ví dụ | Rủi ro nếu bỏ qua |
|---|---|---|
| Chữ ký/algorithms | RS256 hoặc ES256 được policy cho phép; `kid` chọn key hợp lệ | Chấp nhận JWT giả, thuật toán không được phép |
| Trust origin | `iss` đúng IdP/realm | Token từ tổ chức/realm khác được chấp nhận |
| Intended recipient | `aud` chứa `orders-api` | Access token dành cho API khác dùng sai mục đích |
| Thời gian | `exp`, `nbf`, `iat` theo quy định | Token hết hạn/chưa hiệu lực vẫn vào hệ thống |
| Scope/authority | `orders.read`, `orders.write` | Truy cập endpoint không đủ quyền |
| Subject/client | `sub`, `client_id` hoặc `azp` theo grant | Gán nhầm machine token thành user |
| Tenant/owner | `tenant_id` được xác thực + mapping DB | Truy cập chéo tenant/IDOR |
| Token type/profile | Access token so với ID token, `typ` khi dùng profile quy định | Token substitution |
| Revocation | Opaque introspection hoặc cơ chế riêng với JWT self-contained | Token bị thu hồi vẫn có thể hợp lệ đến `exp` |

### Không tự tin tưởng claim do request body cung cấp

Nếu JWT đã kiểm chứng `tenant_id=tenant-a` nhưng client gửi JSON `{"tenantId":"tenant-b"}`, service không được lấy body làm quyền tenant. Kiểm tra tenant ownership phải xuất phát từ **principal đã xác thực** và các policy/DB ACL thực sự, không chỉ lọc response sau khi đã đọc dữ liệu của tenant khác.

### Clock skew

JWT decoder có thể cho phép lệch đồng hồ nhỏ khi kiểm tra `exp`/`nbf`. Test expiry phải dùng thời điểm rõ ràng **vượt quá** tolerance hoặc cấu hình test clock/validator theo contract. Một token chỉ hết hạn 1 giây có thể được chấp nhận hợp lệ nếu skew allowance là 60 giây; không nên coi đó là lỗi decoder.

## 7. Spring Security Resource Server: bật đúng Bearer filter và bảo vệ endpoint

Với Orders API dùng **JWT Bearer access token** và không dùng cookie session làm phương tiện xác thực, cấu hình minh họa:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
class ApiSecurityConfiguration {
    @Bean
    SecurityFilterChain apiFilterChain(HttpSecurity http)
            throws Exception {
        http
            .sessionManagement(s ->
                s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/health").permitAll()
                .requestMatchers(
                    HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(
                    HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()));
        return http.build();
    }
}
```

**Giới hạn cần nêu rõ:** tắt CSRF trong ví dụ chỉ hợp lý với **stateless API** dùng Bearer token trong `Authorization` header, không dựa vào cookie do browser tự gửi. Nếu cùng ứng dụng có `oauth2Login`, form login hoặc cookie-based authentication, tắt CSRF toàn cục có thể gây lỗi bảo mật. Hãy phân vùng `SecurityFilterChain`/`securityMatcher` và áp dụng CSRF đúng cho các endpoints dựa trên session/cookie; kiểm tra bằng HTTP tests.

Spring Security mặc định thường map các `scope`/`scp` claims của JWT sang authorities có tiền tố `SCOPE_` theo cấu hình resource-server JWT converter. Khi provider dùng claim đặc thù như `realm_access.roles`, phải cấu hình `JwtAuthenticationConverter` có chủ đích; **không giả định một claim roles tự biến thành `ROLE_ADMIN`**. Client Credentials tokens cũng có thể không mang user roles.

### Điều gì xảy ra nếu thiếu bearer token?

`GET /api/orders/{id}` không có `Authorization` phải bị chặn **trước khi** gọi business service. Với mutation, kiểm tra **không có row/outbox** khi token không hợp lệ; HTTP `401` một mình không đủ chứng minh mọi đường thực thi bên trong đã được bảo vệ đúng.

### `@PreAuthorize` là lớp bổ sung, không phải thay thế truy vấn dữ liệu theo tenant

`@PreAuthorize("hasAuthority('SCOPE_orders.read')")` có thể bảo vệ service method, nhưng **object ownership** còn phải được ràng buộc vào query/authorization policy. Nếu service đọc `SELECT * FROM orders WHERE id=?` rồi trả data cho mọi người có scope `orders.read`, vẫn còn lỗi **Broken Object Level Authorization (BOLA/IDOR)**.

## 8. JwtDecoder: kiểm tra cả issuer, signature và audience

Spring Resource Server có thể tự cấu hình decoder từ `issuer-uri` và/hoặc `jwk-set-uri`. Với bài học minh họa, khai báo một `JwtDecoder` rõ ràng để cho thấy **audience validation không được bỏ qua**:

```java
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
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;

@Configuration
class JwtValidationConfiguration {

    @Bean
    JwtDecoder jwtDecoder(
            @Value("${security.jwt.issuer}") String issuer,
            @Value("${security.jwt.jwk-set-uri}") String jwksUri) {

        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri(jwksUri)
            .jwsAlgorithm(SignatureAlgorithm.RS256)
            .build();

        OAuth2TokenValidator<Jwt> expectedAudience = jwt ->
            jwt.getAudience().contains("orders-api")
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token",
                        "Wrong access-token audience",
                        null));

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                JwtValidators.createDefaultWithIssuer(issuer),
                expectedAudience));
        return decoder;
    }
}
```

**Điểm đáng chú ý:**

- `jwsAlgorithm(RS256)` giới hạn thuật toán mà decoder dự kiến chấp nhận trong ví dụ; **không** tự tin tưởng giá trị `alg` do token tự khai báo.
- `withJwkSetUri(...)` lấy **public keys** qua JWKS endpoint, dùng `kid` và logic decoder để chọn khóa xác minh. Private signing key **không nằm trong resource server**.
- `JwtValidators.createDefaultWithIssuer(issuer)` kết hợp issuer với các kiểm tra thời gian mặc định do Spring Security cung cấp; validator audience được thêm riêng.
- Properties `security.jwt.issuer` và `security.jwt.jwk-set-uri` là **custom properties do ví dụ định nghĩa**, không phải tên mặc định của Spring Boot. Trong ứng dụng thật có thể dùng Boot resource-server properties và audience validator/auto-configuration tương ứng theo version, nhưng tránh khai báo hai decoders mâu thuẫn.
- Nếu hệ thống hỗ trợ nhiều issuers/realms, không nên thêm các giá trị vào một allowlist tùy tiện; cấu hình resolver/trust policy cho từng issuer và kiểm tra khóa, audience, tenancy đúng theo ranh giới đó.

### Tránh discovery bị phụ thuộc IdP khi khởi động

Cấu hình chỉ có `issuer-uri` trong một số setup có thể khiến Spring thực hiện **OIDC/OAuth2 metadata discovery** để tìm JWKS endpoint khi dựng decoder hoặc trong lần request đầu theo version. Một outage IdP có thể khiến startup hoặc request đầu fail. Khi biết chính xác JWKS URI và issuer, có thể cấu hình chúng rõ ràng để giảm phụ thuộc discovery ở startup; điều đó **không** loại bỏ nhu cầu tải/refresh keys từ JWKS.

Trong production, JWKS và discovery nên truy cập qua HTTPS với trust policy đúng. Trong integration test, một HTTP JWKS server **chỉ bind loopback** có thể phù hợp để kiểm tra chữ ký/claims mà không cần thêm TLS vào cùng test; TLS/redirect/SSRF của kết nối đến IdP nên có test riêng.

## 9. Test data cho JWT: keypair riêng và token có hạn dùng tính theo hiện tại

Một bộ test **cryptographic verification** cần:

1. Keypair RSA thử nghiệm, **private key chỉ ở test signer**.
2. JWKS chỉ chứa public key (không có `d`, `p`, `q` hoặc những tham số private khác).
3. Signed JWT với `kid` trùng public key trong JWKS.
4. Token sai chữ ký, sai issuer, sai audience, hết hạn, không có scope và tenant khác.
5. Endpoint bảo vệ thực sự chạy Bearer filter và decoder, không dùng mock `JwtDecoder`.

### Tạo RSA/JWKS và token thử nghiệm bằng Nimbus

Đây là **fixture code** sử dụng Nimbus JOSE + JWT, thường có cùng hệ sinh thái Spring Security JWT nhưng phải kiểm tra dependency test thực tế:

```java
import com.nimbusds.jose.JOSEException;
import com.nimbusds.jose.JOSEObjectType;
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.crypto.RSASSASigner;
import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;

import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.interfaces.RSAPublicKey;
import java.time.Instant;
import java.util.Date;

final class JwtTestIssuer {
    private JwtTestIssuer() {}

    static KeyPair newRsaKeys() {
        try {
            var gen = KeyPairGenerator.getInstance("RSA");
            gen.initialize(2048);
            return gen.generateKeyPair();
        } catch (Exception e) {
            throw new IllegalStateException("Cannot create test RSA key", e);
        }
    }

    static String jwksJson(KeyPair pair, String kid) {
        RSAKey publicJwk = new RSAKey.Builder(
                (RSAPublicKey) pair.getPublic())
            .keyID(kid)
            .algorithm(JWSAlgorithm.RS256)
            .build();
        return new JWKSet(publicJwk).toString();
    }

    static String sign(
            PrivateKey privateKey, String kid,
            String issuer, String audience, String subject,
            String tenant, String scope, Instant expiresAt)
            throws JOSEException {
        Instant now = Instant.now();
        JWTClaimsSet claims = new JWTClaimsSet.Builder()
            .issuer(issuer)
            .audience(audience)
            .subject(subject)
            .claim("tenant_id", tenant)
            .claim("scope", scope)
            .issueTime(Date.from(now))
            .expirationTime(Date.from(expiresAt))
            .build();

        SignedJWT token = new SignedJWT(
            new JWSHeader.Builder(JWSAlgorithm.RS256)
                .type(JOSEObjectType.JWT)
                .keyID(kid)
                .build(),
            claims);
        token.sign(new RSASSASigner(privateKey));
        return token.serialize();
    }
}
```

**Không hard-code một JWT sản xuất vào test resources.** Sinh keypair synthetic và token theo test run giúp giữ `exp` có hiệu lực trong tương lai gần, tránh leaked credentials và không phụ thuộc clock/date của người viết bài. Trong test tiêu cực cho `exp`, đặt expiry **đã qua rõ ràng** (ví dụ 10 phút trước), ngoài clock skew tolerance của decoder.

Khi test key rotation, giữ **hai keypairs có `kid` khác nhau**, phục vụ JWKS có cấu hình thay đổi và bảo đảm decoder thật lấy lại keys theo cache policy; không lấy một token chưa bao giờ được xác minh làm bằng chứng rotation.

## 10. Dịch vụ nghiệp vụ thực phải tự giới hạn truy cập tenant

Để không dừng ở `hasAuthority(...)`, dùng một API GET đọc đơn hàng với tenant ID lấy từ principal đã kiểm chứng.

```java
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record OrderView(UUID id, String status, long totalAmount) {}

@Service
class SecuredOrderQuery {
    private final JdbcTemplate jdbc;

    SecuredOrderQuery(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(readOnly = true)
    public Optional<OrderView> findForTenant(
            UUID orderId, String tenantId) {
        return jdbc.query(
            """
            SELECT id, status, total_amount
              FROM orders
             WHERE id = ? AND tenant_id = ?
            """,
            (rs, row) -> new OrderView(
                rs.getObject("id", UUID.class),
                rs.getString("status"),
                rs.getLong("total_amount")),
            orderId, tenantId
        ).stream().findFirst();
    }
}
```

Controller minh họa:

```java
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class SecuredOrderController {
    private final SecuredOrderQuery query;

    SecuredOrderController(SecuredOrderQuery query) {
        this.query = query;
    }

    @GetMapping("/{orderId}")
    ResponseEntity<OrderView> get(
            @PathVariable UUID orderId,
            @AuthenticationPrincipal Jwt jwt) {
        String tenantId = jwt.getClaimAsString("tenant_id");
        if (tenantId == null || tenantId.isBlank()) {
            return ResponseEntity.status(403).build();
        }
        return query.findForTenant(orderId, tenantId)
            .map(ResponseEntity::ok)
            .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
```

**Điều kiện:** `SecurityFilterChain` từ mục 7 phải được áp dụng cho `/api/orders/**`, token được giải mã/xác minh qua `JwtDecoder` thật, bảng `orders(id, tenant_id, status, total_amount)` phải được tạo bằng migration phù hợp.

Việc lọc `WHERE tenant_id=?` là một phép ràng buộc object-level trực tiếp trong DB query. Nếu kiến trúc có nhiều nguồn tenant, quyền cross-tenant của admin hoặc ownership phức tạp, business service cần một authorization policy chuyên biệt có thể kiểm thử độc lập và qua HTTP thật; không đơn giản copy claim `tenant_id` sang mọi query mà bỏ qua business constraints.

### Vì sao không lấy tenant từ path/body?

API `GET /api/tenants/tenant-b/orders/{id}` có thể chấp nhận tenant trong path **chỉ nếu** policy xác minh principal được phép truy cập tenant đó. Nếu code lấy path tenant làm điều kiện query mà không ràng buộc principal, người dùng tenant A chỉ cần sửa URL để đọc tenant B.

## 11. JWT/JWKS stub là gì, và nó không phải gì?

Một **JWKS stub qua HTTP** chỉ phục vụ public keys cho resource server decoder. Nó giúp kiểm tra access token JWS thật và cryptographic validation **không cần gọi IdP live**.

```mermaid
sequenceDiagram
    participant T as JUnit test
    participant S as Orders HTTP server
    participant D as JwtDecoder
    participant W as JWKS HTTP stub
    participant DB as PostgreSQL
    T->>T: Sinh RSA keypair + ký access token test
    T->>S: GET /api/orders/{id}, Bearer JWT
    S->>D: Decode + validate token
    D->>W: GET /jwks (lần đầu hoặc khi refresh)
    W-->>D: Public RSA JWK, kid=test-key-1
    D-->>S: Principal, iss/aud/scope/tenant validated
    S->>DB: Query order theo id và tenant_id
    DB-->>S: Dữ liệu nếu thuộc tenant
    S-->>T: 200 hoặc 404/403
```

**Nó chưa chứng minh:** OIDC login, `/authorize`, token exchange, user consent, refresh token, IdP session, SSO/logout, federation hay trust của TLS endpoint production. Muốn kiểm tra những phần ấy, dùng IdP test có đủ giao thức hoặc sandbox phù hợp.

## 12. JUnit 5 integration test: JWKS HTTP + Bearer JWT + PostgreSQL thật

Test dưới đây kết hợp ba ranh giới:

- **Inbound HTTP thật** qua Spring Boot `RANDOM_PORT`.
- **JWT signature/issuer/audience/scope thật** qua `SecurityFilterChain`, `NimbusJwtDecoder` và một JWKS stub trên cổng động.
- **DB authorization thật** qua `JdbcTemplate` và PostgreSQL Testcontainers: tenant A đọc order A nhưng không đọc được order B.

Nó không thay `JwtDecoder` bằng Mockito và không dùng `SecurityMockMvcRequestPostProcessors.jwt()`. Keypair chỉ dùng trong test; public key nằm trong response JWKS.

### Lớp integration test mẫu

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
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

import java.security.KeyPair;
import java.time.Instant;
import java.util.UUID;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(webEnvironment =
    SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrdersResourceServerIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("it")
            .withPassword("it");

    static final String KID = "rsa-test-1";
    static final KeyPair signingKeys = JwtTestIssuer.newRsaKeys();
    static final WireMockServer jwks =
        new WireMockServer(options().dynamicPort());

    static {
        jwks.start();
        jwks.stubFor(get(urlEqualTo("/jwks")).willReturn(
            okJson(JwtTestIssuer.jwksJson(signingKeys, KID))));
    }

    static String issuer() {
        return jwks.baseUrl() + "/realms/orders-it";
    }

    @DynamicPropertySource
    static void configureApp(DynamicPropertyRegistry p) {
        p.add("spring.datasource.url", postgres::getJdbcUrl);
        p.add("spring.datasource.username", postgres::getUsername);
        p.add("spring.datasource.password", postgres::getPassword);
        p.add("security.jwt.issuer", OrdersResourceServerIT::issuer);
        p.add("security.jwt.jwk-set-uri",
            () -> jwks.baseUrl() + "/jwks");
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    static String signedToken(
            String scope, String tenant, String audience,
            String issuer, Instant exp) throws Exception {
        return JwtTestIssuer.sign(
            signingKeys.getPrivate(), KID, issuer, audience,
            "alice", tenant, scope, exp);
    }

    ResponseEntity<JsonNode> getOrder(
            UUID orderId, String bearerToken) {
        HttpHeaders headers = new HttpHeaders();
        if (bearerToken != null) headers.setBearerAuth(bearerToken);
        return http.exchange(
            "/api/orders/{id}", HttpMethod.GET,
            new HttpEntity<>(headers), JsonNode.class, orderId);
    }

    @Test
    void verifiesSignatureScopeAndTenantOwnership() throws Exception {
        UUID ownedId = UUID.randomUUID();
        UUID otherId = UUID.randomUUID();

        // Given: Dữ liệu đã COMMIT ngoài test-managed TX.
        jdbc.update(
            "INSERT INTO orders(id, tenant_id, status, total_amount) " +
            "VALUES (?, ?, ?, ?)",
            ownedId, "tenant-a", "ACCEPTED", 250000);
        jdbc.update(
            "INSERT INTO orders(id, tenant_id, status, total_amount) " +
            "VALUES (?, ?, ?, ?)",
            otherId, "tenant-b", "ACCEPTED", 900000);

        String good = signedToken(
            "orders.read", "tenant-a", "orders-api",
            issuer(), Instant.now().plusSeconds(300));

        // Token hợp lệ, đúng scope và sở hữu order.
        ResponseEntity<JsonNode> allowed = getOrder(ownedId, good);
        assertThat(allowed.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(allowed.getBody()).isNotNull();
        assertThat(allowed.getBody().path("id").asText())
            .isEqualTo(ownedId.toString());
        assertThat(allowed.getBody().path("totalAmount").asLong())
            .isEqualTo(250000);

        // Cùng JWT hợp lệ nhưng order thuộc tenant khác.
        ResponseEntity<JsonNode> crossTenant = getOrder(otherId, good);
        assertThat(crossTenant.getStatusCode())
            .isEqualTo(HttpStatus.NOT_FOUND);
        // Contract có thể chọn 403 thay 404; ví dụ này dùng 404.

        // JWT hợp lệ nhưng chỉ có scope WRITE, không có READ.
        String noReadScope = signedToken(
            "orders.write", "tenant-a", "orders-api",
            issuer(), Instant.now().plusSeconds(300));
        assertThat(getOrder(ownedId, noReadScope).getStatusCode())
            .isEqualTo(HttpStatus.FORBIDDEN);

        // Không có token thì chưa xác thực.
        assertThat(getOrder(ownedId, null).getStatusCode())
            .isEqualTo(HttpStatus.UNAUTHORIZED);
    }

    @Test
    void rejectsWrongAudienceIssuerAndExpiredJwt() throws Exception {
        UUID anyId = UUID.randomUUID();
        Instant future = Instant.now().plusSeconds(300);

        String wrongAud = signedToken(
            "orders.read", "tenant-a", "different-api",
            issuer(), future);
        String wrongIssuer = signedToken(
            "orders.read", "tenant-a", "orders-api",
            "http://untrusted-issuer.invalid", future);
        String expired = signedToken(
            "orders.read", "tenant-a", "orders-api",
            issuer(), Instant.now().minusSeconds(600));

        assertThat(getOrder(anyId, wrongAud).getStatusCode())
            .isEqualTo(HttpStatus.UNAUTHORIZED);
        assertThat(getOrder(anyId, wrongIssuer).getStatusCode())
            .isEqualTo(HttpStatus.UNAUTHORIZED);
        assertThat(getOrder(anyId, expired).getStatusCode())
            .isEqualTo(HttpStatus.UNAUTHORIZED);
    }

    @AfterAll
    static void stopJwks() {
        jwks.stop();
    }
}
```

### Các điều kiện để ví dụ chạy được

Đây là **khung tích hợp minh họa**, chưa được compile hoặc chạy trên repository cụ thể. Cần Spring Boot Web/Security/OAuth2 Resource Server, Spring JDBC, PostgreSQL driver/migration, JUnit Jupiter, Testcontainers PostgreSQL, WireMock, Nimbus JOSE + JWT, Jackson và AssertJ.

- `ApiSecurityConfiguration`, `JwtValidationConfiguration`, `SecuredOrderController` và `SecuredOrderQuery` phải được Spring scan/load thật.
- Migration phải tạo `orders(id UUID PRIMARY KEY, tenant_id TEXT, status TEXT, total_amount BIGINT)` cùng các ràng buộc phù hợp. Nếu domain có FK sang customers/tenants, fixture phải seed các parent rows trước.
- `String issuer()` trỏ tới HTTP loopback của WireMock. **HTTP chỉ được dùng ở IdP test local**; trong production, issuer/JWKS phải dùng HTTPS và được bảo vệ bằng trust/TLS policy.
- `@DirtiesContext(AFTER_CLASS)` tránh Spring TestContext reuse một decoder/JWKS URL trỏ tới WireMock đã stop. Nếu chọn shared JWKS server lifecycle cho cả suite, phải điều chỉnh cách quản lý context tương ứng.
- Các IDs là UUID riêng giữa scenarios. Với suite chạy song song dùng cùng database, phải cleanup theo ownership hoặc container/schema riêng. Test không có `@Transactional` nên JDBC seed đã commit trước HTTP server thread đọc.
- Test phải giữ tất cả assertions trên response status, body, claims và tenant; nếu chỉ assert `200` thì thiếu bằng chứng object ownership.

### Bằng chứng thực sự tạo ra

| Thành phần | Trạng thái trong test | Bằng chứng |
|---|---|---|
| HTTP từ JUnit tới Orders API | **Thật** qua embedded server | `TestRestTemplate` và `RANDOM_PORT` |
| Spring Security Bearer filter | **Thật** | Thiếu token → 401, scope sai → 403 |
| JWT JWS signature | **Thật** bởi `NimbusJwtDecoder` | Public JWKS + RSA signed tokens |
| Issuer/audience/expiry | **Thật** theo custom validators | Những token có sai claim → 401 |
| Product/Orders business ownership | **Thật** | Tenant A đọc A, không đọc B |
| PostgreSQL | **Thật** trong Testcontainers | Query row sau fixture commit |
| Authorization Server cấp token | **Được thay** bằng test signer + JWKS stub | Không có token endpoint/consent/login thật |
| OIDC login/session/PKCE | **Không chạy** | Không được tuyên bố đã kiểm chứng |
| Kafka publisher/consumer | **Không chạy** | Không được tuyên bố event delivery |

**Lưu ý:** Các test từ chối `wrongAud`/`wrongIssuer`/`expired` dùng một `orderId` có thể không tồn tại. Điều này vẫn chứng minh filter trả 401 trước business lookup nếu security filter chain thực sự áp dụng; để tăng độ mạnh, chọn một order ID đã tồn tại hoặc thêm probe/repository spy chứng minh service không chạy với JWT sai.

## 13. Các test JWT âm tính không được bỏ qua

Những case quan trọng ngoài ví dụ trên:

| Test ID | Fault trong token | Expected |
|---|---|---|
| `JWT-01` | Không gửi `Authorization` | 401 |
| `JWT-02` | Bearer value malformed (không có 3 JWS parts) | 401 |
| `JWT-03` | Payload bị sửa sau ký | 401: signature không hợp lệ |
| `JWT-04` | Ký bằng private key khác nhưng cùng `kid` | 401: signature check fail |
| `JWT-05` | Header `alg=none` hoặc algorithm không được phép | 401 |
| `JWT-06` | `kid` chưa tồn tại trong JWKS | 401 (hoặc fail closed khi JWKS không tải được) |
| `JWT-07` | Issuer khác tenant realm được trust | 401 theo issuer policy |
| `JWT-08` | Audience chỉ dành cho API khác | 401 |
| `JWT-09` | `exp` quá hạn ngoài clock skew | 401 |
| `JWT-10` | `nbf` trong tương lai vượt skew | 401 |
| `JWT-11` | JWT đúng nhưng thiếu `orders.read` | 403 |
| `JWT-12` | Scope đúng, `tenant_id` không có | 403 theo ví dụ (hoặc policy riêng) |
| `JWT-13` | Scope đúng, order tenant khác | 404/403 theo object policy |
| `JWT-14` | JWT được phát hành cho khác loại token/profile | Không chấp nhận nếu profile không phù hợp |
| `JWT-15` | Duplicate/ambiguous claims hoặc unexpected key type | Fail closed theo parser/validation policy |

**Đừng “sửa” negative test bằng cách mock decoder ném exception.** Đó chỉ là kiểm thử exception mapping. Khi mục tiêu là cryptographic validation, phải **sinh token thật có sai sót cụ thể** và dùng decoder/JWKS thật để chứng minh điểm bị từ chối.

### Test sai chữ ký không nên bị che bởi lỗi issuer

Nếu ký token bằng key B nhưng đồng thời đặt issuer sai, token có thể bị từ chối vì issuer hoặc signature; test không xác định được nguyên nhân. Để kiểm tra chữ ký, **giữ `iss`/`aud`/`exp`/scope hợp lệ**, chỉ thay private signing key, dùng cùng `kid` hoặc JWKS key khác tùy scenario.

### Missing claim và malformed claim

`tenant_id=null`, claim không tồn tại và `tenant_id` có kiểu số là ba trường hợp khác nhau. Business controller/service phải xử lý fail-closed theo policy. `Jwt.getClaimAsString(...)` có thể chuyển/diễn giải các kiểu dữ liệu theo implementation; nếu claim bắt buộc kiểu string, có thể thêm validator riêng và test negative types.

## 14. `@WithMockUser` và `jwt()`: công cụ tốt, nhưng phạm vi hẹp

Trong Spring MVC slice, dùng `spring-security-test`:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;

@WebMvcTest(SecuredOrderController.class)
@Import(ApiSecurityConfiguration.class)
class OrderControllerSecuritySliceTest {
    @Autowired MockMvc mvc;
    @MockitoBean SecuredOrderQuery orderQuery;
    @MockitoBean JwtDecoder decoder; // Chỉ cho wiring; jwt() bỏ qua decoder.

    @Test
    void deniesWhenJwtHasNoReadScope() throws Exception {
        mvc.perform(get("/api/orders/" + UUID.randomUUID())
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.write"))))
            .andExpect(status().isForbidden());
    }
}
```

**Ý nghĩa đúng:** Request đi qua web security context/filter chain được nạp trong slice với một `JwtAuthenticationToken` do test tạo, và controller không được gọi khi authority thiếu. `@Import` nạp chain mà bài test muốn kiểm tra; mock decoder trong slice chỉ đáp ứng dependency bean nếu full `JwtValidationConfiguration` không được load, **không** được gọi để xác thực JWT của test. **Không chứng minh:** token ấy từng được ký, issuer/audience được kiểm tra, JWKS được tải hoặc decoder đã từ chối chữ ký sai. Khi mục tiêu là crypto, dùng HTTP/JWKS test ở mục 12, không mock decoder.

Một test dùng `@WithMockUser(username="alice", roles="ADMIN")` phù hợp khi muốn kiểm tra method authorization trên principal giả, nhưng token từ OAuth2/OIDC thực tế có thể không tạo `ROLE_ADMIN` mặc định. Muốn kiểm tra mapping claims/roles, dùng converter thật và JWT đã được decode, hoặc test converter riêng rồi có một ít full-path tests xác nhận wiring.

### Khi nào dùng `MockMvc` thay HTTP server thật?

`MockMvc` đồng bộ kiểm tra Spring MVC mapping/filter behavior **in-process**, không mở socket TCP, không kiểm tra TLS đến inbound API/proxy. Nếu mục tiêu là controller contract, tiết kiệm thời gian là hợp lý. Nếu mục tiêu là Bearer token qua web server thread và side effect DB commit, dùng `RANDOM_PORT`/real client theo scope.

## 15. OAuth2 Client Credentials: test cả việc lấy token và dùng token

Một service gọi Inventory thay mặt **chính service đó** có thể dùng grant `client_credentials`. Đây là **OAuth2 Client**, khác với Orders API ở vai trò Resource Server. Nếu test chỉ mock `InventoryClient` trả “available=true”, bạn chưa kiểm chứng token endpoint, client authentication, token reuse hoặc Bearer header.

### Cấu hình client registration minh họa

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          inventory-service:
            provider: inventory-idp
            client-id: orders-service
            client-secret: ${INVENTORY_CLIENT_SECRET}
            authorization-grant-type: client_credentials
            scope: inventory.read
        provider:
          inventory-idp:
            token-uri: https://auth.example.test/oauth2/token
```

Trong ví dụ YAML phía trên, `${INVENTORY_CLIENT_SECRET}` là biến môi trường giả định, **không** được hard-code secret thật vào Git. Lệnh test phải truyền một client secret synthetic đến một token endpoint thử nghiệm; nếu token endpoint qua HTTPS, TLS/trust phải đúng như đã cấu hình.

### Authorized Client Manager cho service-to-service

Ví dụ Spring Security OAuth2 Client imperative khi không có browser request:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.client.*;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;

@Configuration
class MachineTokenClientConfiguration {
    @Bean
    OAuth2AuthorizedClientManager serviceClientManager(
            ClientRegistrationRepository registrations,
            OAuth2AuthorizedClientService tokens) {

        var manager =
            new AuthorizedClientServiceOAuth2AuthorizedClientManager(
                registrations, tokens);
        manager.setAuthorizedClientProvider(
            OAuth2AuthorizedClientProviderBuilder.builder()
                .clientCredentials()
                .build());
        return manager;
    }
}
```

Khi service cần token:

```java
var request = OAuth2AuthorizeRequest
    .withClientRegistrationId("inventory-service")
    .principal("orders-service")
    .build();
OAuth2AuthorizedClient authorized =
    authorizedClientManager.authorize(request);
if (authorized == null) {
    throw new IllegalStateException(
        "No OAuth2 client credentials token");
}
String accessToken = authorized.getAccessToken().getTokenValue();
// Chỉ chuyển token vào HTTP Authorization header;
// không log token hay đưa vào cache key/metric labels.
```

Đây là các đoạn code minh họa, cần Spring Security OAuth2 Client dependency, imports và client/provider config thực. Manager có thể cache authorized client và tự lấy token mới trước/khi token hết hạn theo provider; muốn kiểm thử refresh/expiry phải dùng clock/TTL có kiểm soát, không chờ sleep tùy tiện.

### Bộ test nên chứng minh

| Kịch bản | Token endpoint stub có kiểm soát | HTTP Inventory server thật | Oracle |
|---|---|---|---|
| Client Credentials thành công | `POST /token`, client auth + `grant_type=client_credentials`, `scope` | Nhận `Authorization: Bearer ...` | Token được lấy từ endpoint và mang vào request |
| Client secret sai | `401 invalid_client` | Không nên được gọi | Không bỏ qua auth rồi gọi Inventory |
| Scope không được cấp | `invalid_scope` hoặc token thiếu scope | Từ chối theo policy | Không tự nâng quyền |
| Access token hết hạn | Token có `expires_in` ngắn | Có request lặp | Client xin token mới có giới hạn; không lặp vô hạn |
| Token endpoint chậm | Stall response | Không nên bị gọi nếu chưa có token | Bounded timeout và lỗi theo contract |
| Response token sai schema | Thiếu `access_token`/`token_type` | Không gọi | Parser từ chối có kiểm soát |
| Inventory trả `401` với token hiện tại | Resource Server từ chối | Có request đã được gửi | Retry/renew chỉ theo policy, không lặp vô hạn |

WireMock có thể phục vụ `POST /oauth2/token`, kiểm tra form body (URL-encoded), client authentication (HTTP Basic hoặc phương thức được provider cấu hình), rồi trả JSON:

```json
{
  "access_token": "a-synthetic-access-token-issued-for-this-test",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "inventory.read"
}
```

**Phạm vi:** JSON này thích hợp để kiểm tra **OAuth2 client manager/token parsing** nếu Inventory stub chấp nhận chuỗi synthetic; nó **không** chứng minh resource server Inventory xác thực token. Muốn kiểm tra *token acquisition → Bearer validation ở Inventory*, token endpoint nên cấp JWT **được ký thật** và Inventory Resource Server phải xác minh token bằng JWKS/claims phù hợp, hoặc IdP test thật phát hành token.

## 16. Opaque access token và introspection

Với opaque token, resource server không thể tự parse/kiểm tra JWS. Thay vào đó, nó gửi token tới **introspection endpoint** được authorization server bảo vệ để hỏi token có `active` không, scopes/identity/claims nào đã được cấp.

```mermaid
sequenceDiagram
    participant U as API client
    participant API as Orders Resource Server
    participant IDP as Introspection endpoint
    participant DB as PostgreSQL
    U->>API: Bearer opaque-token-xyz
    API->>IDP: POST /introspect (token + authenticated client)
    IDP-->>API: active=true, sub, scope, tenant_id
    API->>DB: Query object theo principal/tenant
    DB-->>API: Order row nếu thuộc tenant
    API-->>U: 200 hoặc 403/404
```

Spring Security có support opaque token introspection với các cấu hình phụ thuộc phiên bản:

```properties
spring.security.oauth2.resourceserver.opaquetoken.introspection-uri=https://login.example.test/oauth2/introspect
spring.security.oauth2.resourceserver.opaquetoken.client-id=orders-resource-server
spring.security.oauth2.resourceserver.opaquetoken.client-secret=${INTROSPECTION_SECRET}
```

**Chú ý:** đây là một lựa chọn **thay thế** cho JWT resource-server path trong các test chuyên introspection, không nên ngầm kết hợp cả JWT decoder và opaque token introspector mà không có chiến lược phân định token type. Client authentication tới introspection endpoint và TLS phải đúng provider contract.

### Introspection stub response mẫu

```json
{
  "active": true,
  "sub": "alice",
  "scope": "orders.read",
  "tenant_id": "tenant-a",
  "aud": ["orders-api"],
  "exp": 1893456000
}
```

Với token bị thu hồi:

```json
{"active": false}
```

**Không tự mặc định:** Một số introspection implementations dùng response claims khác nhau; nếu muốn enforce audience/issuer/tenant với opaque token, custom `OpaqueTokenIntrospector` hoặc authorization policy phải **validate các claims đó**. Không suy rằng Spring tự áp dụng mọi validator JWT tương đương cho introspection.

### Kịch bản kiểm thử cần có

- Token active và đúng scope/tenant → truy cập theo business policy.
- Token inactive → 401, không có protected side effect.
- Missing scope → 403 sau khi xác thực.
- Introspection trả `401/403` do client credentials sai → fail closed; không mặc định token active.
- IdP timeout/`5xx` → không cho phép token chưa được xác minh.
- Introspection response malformed → reject theo policy.
- Token được revoke giữa các requests: nếu có cache introspection result, test phải biết **revocation propagation delay** được chấp nhận, không tuyên bố thu hồi tức thời khi cache đang giữ active=true.

Với JWT self-contained, resource server có thể validate offline khi JWKS đã cache, nhưng token vẫn có thể hợp lệ cho tới `exp` ngay sau khi bị “revoke” ở IdP trừ khi có cơ chế revocation riêng. Opaque introspection thường cho khả năng kiểm tra trạng thái mới hơn, đổi lại API phụ thuộc mạnh hơn vào availability/latency của IdP.

## 17. OIDC discovery: không phải chỉ có một `/jwks`

Một OIDC Provider thường công bố metadata tại well-known configuration endpoint:

```text
https://idp.example.test/realms/orders/.well-known/openid-configuration
```

Response minh họa:

```json
{
  "issuer": "https://idp.example.test/realms/orders",
  "authorization_endpoint": "https://idp.example.test/realms/orders/protocol/openid-connect/auth",
  "token_endpoint": "https://idp.example.test/realms/orders/protocol/openid-connect/token",
  "userinfo_endpoint": "https://idp.example.test/realms/orders/protocol/openid-connect/userinfo",
  "jwks_uri": "https://idp.example.test/realms/orders/protocol/openid-connect/certs",
  "response_types_supported": ["code"],
  "id_token_signing_alg_values_supported": ["RS256"]
}
```

Metadata ở trên chỉ để giải thích cấu trúc; không giả định mọi IdP đều dùng đường dẫn như Keycloak. Với OAuth2 Authorization Server metadata, well-known discovery path và fields cũng có quy định riêng. Test phải dùng **issuer URL thực và metadata đúng provider**, không đoán theo một framework.

### Những kiểm tra không thể bỏ qua

1. `issuer` trong discovery phải khớp **issuer được cấu hình/trust**; không tự chấp nhận một issuer do server không tin cậy trả về.
2. `jwks_uri` và token/authorize endpoints phải được áp dụng qua TLS hợp lệ theo policy.
3. Supported grant/response types phải phù hợp flow được ứng dụng yêu cầu.
4. Client registration có đúng `redirect_uri` và authentication method.
5. Browser nhận đúng redirect URI, cookie/session và callback flow.
6. Phải kiểm tra `state`, `nonce`, PKCE và ID token claims; không chỉ assert trang “Logged in”.

Nếu endpoint discovery bị redirect tới hostname khác hoặc HTTPS downgrade, client phải tuân theo redirect/trust policy. Một HTTP JWKS stub local chỉ kiểm tra chữ ký JWT; nó **không** kiểm thử discovery URI/issuer mismatch của OIDC login.

## 18. OIDC Login: kiểm tra `state`, `nonce`, PKCE, redirect URI và session

Một integration test thực của `oauth2Login` cần kiểm tra **hành vi ứng dụng và IdP qua HTTP**, không chỉ mock principal sau khi login.

### Chuỗi kiểm thử gợi ý

1. Gửi GET tới route protected trên web app (chưa có session).
2. Quan sát redirect tới login entry point và `/oauth2/authorization/{registrationId}`.
3. Theo dõi HTTP 302 tới IdP `authorization_endpoint`; xác minh `client_id`, `response_type=code`, `scope=openid ...`, `redirect_uri` và `state`.
4. Nếu dùng PKCE: kiểm tra `code_challenge`/`code_challenge_method=S256`, và IdP từ chối đổi code khi `code_verifier` sai.
5. Hoàn thành login trong **IdP test** (user synthetic, tài khoản test riêng) và callback có `code`/`state` đúng.
6. Client gửi `POST /token`, IdP trả access token/ID token được ký, client verify ID token `iss`/`aud`/`exp`/`nonce` theo OIDC.
7. Browser có ứng dụng session theo policy; route protected trả dữ liệu đúng người dùng, không cho tenant khác.
8. Thử callback sai/thiếu `state`, replay code, ID token nonce sai, token endpoint bị timeout, redirect URI không đăng ký.

**Không dùng session cookie cố định chung** cho nhiều test cases hoặc test workers. Session và `state` phải được phát sinh và gắn với **một flow duy nhất**, nếu không tests có thể chập chờn hoặc bỏ sót login CSRF.

### Login test khác Resource Server test

| Thành phần | OIDC web login | JWT Resource Server |
|---|---|---|
| Điểm vào | Browser → redirect/callback/session | HTTP API → Bearer header |
| Token chính để xác thực | ID token do client validate | Access token do resource server validate |
| Trạng thái client | State/nonce/code verifier, session/cookies | Thường stateless cho bearer API |
| CSRF | Cần protection cho các thao tác session/cookie | Token API không dùng cookie có thể cấu hình khác |
| Test double phù hợp | IdP protocol thật hoặc test provider hỗ trợ authorize/token | Test signer + JWKS có thể đủ |
| Rủi ro trọng tâm | Login CSRF, code injection, nonce, redirect URI, cookie security | Signature, issuer/audience, scope, object authorization |

**`oauth2Login()` của Spring Security Test** là cách dựng principal đã login trong MVC test; nó không tự thực hiện Authorization Code exchange hoặc ID token validation. Phải ghi rõ khi dùng nó.

### `redirect_uri` sau reverse proxy

Ứng dụng có thể chạy sau ingress/proxy TLS: browser thấy `https://app.example.test` nhưng Spring server nội bộ ở `http://orders:8080`. Nếu cấu hình forwarded headers sai, client có thể sinh callback `http://orders:8080/login/oauth2/code/...` không khớp URI đã đăng ký với IdP. Test production-like qua ingress/proxy hoặc kiểm tra forwarded headers một cách an toàn; không tự cho phép wildcard redirect URI để chữa mismatch.

## 19. Keycloak hoặc IdP Testcontainers: khi nào cần chạy IdP gần thật?

Chọn IdP chạy trong Testcontainers khi câu hỏi bao gồm **authorize/login/token endpoint/discovery/JWKS/client role mapping**, hoặc khi cần kiểm tra realm/client registration configuration gần môi trường triển khai. Ví dụ:

```text
JUnit / browser test
    |
    +-- Spring Boot app @RANDOM_PORT
    |     +-- oauth2Login / OAuth2 Client / Resource Server
    |     +-- PostgreSQL Testcontainers (business DB)
    |
    +-- Keycloak test container
          +-- realm: orders-it
          +-- clients: orders-web, orders-service, inventory-api
          +-- synthetic users: alice-a, bob-b
          +-- roles/scopes/tenant mappers
          +-- OIDC discovery, authorize, token, JWKS, UserInfo
```

### Chuẩn bị IdP test deterministically

- Pin một image version của IdP theo compatibility matrix, không lấy `latest` không kiểm soát.
- Import realm/tenant/client/users/mappers **từ fixture synthetic đã review**, thay vì quản trị bằng thao tác thủ công sau khi container khởi động.
- Client IDs/secrets **dành riêng cho test**, không mang cấu hình production.
- Cấu hình hostname/public issuer phù hợp URL mà Spring/Browser thật sự truy cập. Nếu issuer bên trong container khác issuer bên ngoài mapped port, JWT `iss` mismatch là vấn đề cấu hình, không nên “sửa” bằng cách tắt issuer validation.
- Đặt readiness check để application chỉ thực hiện discovery/token exchange khi IdP đã sẵn sàng; dùng timeout hữu hạn, không sleep tùy tiện.
- Tách realm/container hoặc namespaces khi test song song có mutate users, sessions, keys hoặc client policies.

### Generic Testcontainers setup (không áp dụng trực tiếp nếu chưa có fixture)

```java
// Pseudocode minh họa: hình thức options/image phụ thuộc Keycloak version.
GenericContainer<?> idp =
    new GenericContainer<>(
        DockerImageName.parse("quay.io/keycloak/keycloak:<pinned-version>"))
        .withExposedPorts(8080)
        .withEnv("KC_BOOTSTRAP_ADMIN_USERNAME", "it-admin")
        .withEnv("KC_BOOTSTRAP_ADMIN_PASSWORD", "synthetic-test-password")
        .withCopyFileToContainer(
            MountableFile.forClasspathResource("idp/orders-it-realm.json"),
            "/opt/keycloak/data/import/orders-it-realm.json")
        .withCommand("start-dev", "--import-realm");
```

**Đây là pseudocode**, không thể chạy nguyên văn với `<pinned-version>`. Container/startup/realm import và hostname parameters thay đổi theo Keycloak release; người học phải tham chiếu version đã chọn và không dùng chế độ `start-dev`/insecure HTTP cho production. Trong test container, có thể cần cấu hình issuer/hostname để dùng mapped host port, thay vì giả định `http://localhost` hiển thị giống nhau từ host JVM và container.

**Bài này không tạo `orders-it-realm.json`**; đó là một **test fixture giả định** trong project của người học, cần được xây dựng từ acceptance criteria. Phân biệt test IdP tự quản lý và sandbox doanh nghiệp: sandbox có rate limits, external availability, dữ liệu/tài khoản riêng và cần pipeline chạy phù hợp.

## 20. JWKS key rotation: không chỉ đổi `kid` trong một file JSON

Một authorization server thường có thời điểm **khóa cũ và khóa mới cùng được công bố** trong JWKS để các resource servers kiểm tra tokens còn hạn khi chuyển khóa. Resource server có thể cache JWKS; khi thấy `kid` mới, decoder có thể tải lại keys tùy implementation/cache/HTTP policy.

```mermaid
sequenceDiagram
    participant T as JUnit
    participant RS as Resource server / JwtDecoder
    participant J as JWKS endpoint test
    T->>RS: JWT A (kid=old), signature A
    RS->>J: GET /jwks
    J-->>RS: public key A
    RS-->>T: 200 nếu scopes/claims hợp lệ
    T->>J: Cập nhật JWKS gồm A + B
    T->>RS: JWT B (kid=new), signature B
    RS->>J: Refresh JWKS theo cache/policy
    J-->>RS: public keys A + B
    RS-->>T: 200 sau khi decoder tin key B
    T->>J: Rút A sau compatibility window
    T->>RS: JWT A mới (trên connection/decoder phù hợp)
    Note over RS,J: Kết quả phụ thuộc cache TTL/rotation policy đã xác nhận
```

### Một bộ test rotation có ý nghĩa

1. Tạo keypairs A/B khác nhau, `kid=it-a` và `kid=it-b`; không tái sử dụng private key.
2. JWKS test ban đầu chỉ công bố public A; request ký A được chấp nhận.
3. Thêm public B vào JWKS (A+B), phát JWT B bằng private B.
4. Đảm bảo **decoder thực sự làm mới cache** theo policy được kiểm tra, bằng cách quan sát JWKS request hoặc dùng decoder/context mới ở test phù hợp. Không giả định cập nhật body stub đồng nghĩa client đã refresh ngay.
5. JWT A còn hạn tiếp tục được chấp nhận trong overlap window (nếu contract quy định).
6. Rút A khỏi JWKS, buộc/đợi cache hết hạn theo setup, sau đó xác minh JWT A bị từ chối và JWT B vẫn hợp lệ.
7. Nếu IdP JWKS unreachable khi có `kid` mới, resource server **không được tin token chưa xác minh**, dù có thể tiếp tục xác minh một số tokens bằng public keys đã cache theo policy.

### Ví dụ thay JWKS từ A sang A+B

```java
KeyPair a = JwtTestIssuer.newRsaKeys();
KeyPair b = JwtTestIssuer.newRsaKeys();

RSAKey publicA = new RSAKey.Builder(
        (RSAPublicKey) a.getPublic())
    .keyID("it-a").algorithm(JWSAlgorithm.RS256).build();
RSAKey publicB = new RSAKey.Builder(
        (RSAPublicKey) b.getPublic())
    .keyID("it-b").algorithm(JWSAlgorithm.RS256).build();

jwks.stubFor(get(urlEqualTo("/jwks")).willReturn(
    okJson(new JWKSet(java.util.List.of(
        publicA, publicB)).toString())));
```

Đây là snippet của scenario test, cần imports Nimbus/WireMock và một JWKS server thật. **Không được kết luận rotation PASS** chỉ từ lần gọi `stubFor(...)`; phải gửi token thật đã ký bởi B, assert status và đo decoder refresh. Trong suite, **không cập nhật JWKS global stub** trong khi test khác dùng cùng issuer, nếu không sẽ gây race; tạo server/decoder/context riêng theo class/scenario.

### Certificate TLS rotation khác JWKS key rotation

JWKS public keys dùng để **xác minh JWS của token**, trong khi TLS certificate bảo vệ HTTPS connection đến IdP. Hai hệ thống khóa có thể quay vòng độc lập. Test JWKS với WireMock HTTP loopback không chứng minh TLS certificate rotation hoặc client truststore reload. Với production, cần bài HTTPS/TLS riêng cho discovery/JWKS/token endpoint.

## 21. Khi Identity Provider không sẵn sàng

Không nên gộp mọi lỗi IdP thành “login fail”:

| Tình huống | Component đang cần IdP | Hành vi theo thiết kế cần kiểm tra |
|---|---|---|
| IdP `/authorize` down | Browser login mới | Login không hoàn tất; không tự tạo authenticated session |
| IdP `/token` down | Code exchange/client credentials/refresh | Timeout, retry bounded, lỗi phù hợp; không cấp credential giả |
| JWKS endpoint down, decoder có key phù hợp đã cache | JWT Resource Server | Có thể vẫn xác minh token đã ký bằng cached key theo TTL/policy |
| JWKS down, token có unknown `kid` | JWT Resource Server | Không thể xác minh → từ chối, không fail-open |
| Introspection down | Opaque token Resource Server | Không được giả định `active=true`; fail closed/controlled service error |
| UserInfo endpoint down | OIDC client khi app phụ thuộc UserInfo | Login fail/degrade đúng yêu cầu; không gán arbitrary claims |
| Provider trả malformed discovery/JWKS | OAuth2 client/decoder | Từ chối cấu hình/response không hợp lệ, có telemetry |
| IdP đổi issuer hoặc audiences | Toàn bộ token consumers | Không tự nới allowlist; xác nhận migration/contract |

### Cached JWT còn hợp lệ không có nghĩa IdP đã hoạt động lại

Một Resource Server có public JWK A trong cache có thể tiếp tục xác minh access tokens ký A mà không gọi IdP. Điều đó **có thể là đặc tính resilience hữu ích**. Nhưng bạn không được suy từ HTTP `200` rằng IdP mới vừa được liên hệ, rằng token chưa bị revoke ở IdP, hoặc rằng key B mới đã được chấp nhận.

### Nguyên tắc failure behavior

- **Không bao giờ** chuyển lỗi signature/introspection thành authenticated principal mặc định.
- Không tắt issuer/audience validation để vượt IdP outage.
- Nếu token endpoint không truy cập được, client phải dùng token còn hiệu lực theo policy hoặc trả lỗi; không tạo access token cục bộ giả.
- Timeout/retry/circuit breaker phải có giới hạn thời gian và không làm tràn connection/thread pool.
- Authorization failures và provider infrastructure failures cần log/metrics khác nhau; đừng để log chứa access/refresh token, authorization code hoặc client secret.

## 22. Authorization phải giữ đúng ngay cả khi JWT hợp lệ

**Authentication** xác nhận ai/ứng dụng nào đang gọi; **authorization** quyết định có được làm điều cụ thể với resource cụ thể không. Một bài test token hợp lệ nhưng không kiểm tra object-level access vẫn có thể bỏ sót lỗi nghiêm trọng.

### Ma trận chủ thể – tenant – action

| Principal | JWT scopes | Tenant trong token | Request | Kết quả cần test |
|---|---|---|---|---|
| Alice | `orders.read` | tenant A | Đọc order A | 200, đúng dữ liệu |
| Alice | `orders.read` | tenant A | Đọc order B | 404/403 theo policy, không lộ B |
| Alice | `orders.write` | tenant A | Đọc order A | 403, không đọc |
| Alice | `orders.read` | tenant A | POST tạo order | 403, không tạo DB/outbox |
| Alice | `orders.write` | tenant A | POST với JSON `tenantId=B` | Chỉ được tạo dưới tenant được cho phép hoặc từ chối |
| Service token | `inventory.read` | không có user tenant | Read Orders | Không tự coi là Alice hay admin |
| Admin có quyền đa tenant | Claim/role hợp lệ + policy | scope theo tổ chức | Truy cập tenant B | Chỉ nếu đã được cấp phép rõ, có audit |
| Anonymous | không có token | không có | Protected API | 401 |

### Assertion database cho HTTP mutation bị từ chối

Giả sử `POST /api/orders` phải có `SCOPE_orders.write`, token chỉ có `orders.read`:

```java
String requestId = "it-denied-" + UUID.randomUUID();
String readOnlyToken = JwtTestIssuer.sign(
    signingKeys.getPrivate(), KID,
    issuer(), "orders-api", "alice",
    "tenant-a", "orders.read",
    Instant.now().plusSeconds(300));

HttpHeaders h = new HttpHeaders();
h.setBearerAuth(readOnlyToken);
h.setContentType(MediaType.APPLICATION_JSON);

ResponseEntity<String> denied = http.exchange(
    "/api/orders", HttpMethod.POST,
    new HttpEntity<>(
        Map.of("requestId", requestId,
               "sku", "BOOK-001", "quantity", 1), h),
    String.class);

assertThat(denied.getStatusCode())
    .isEqualTo(HttpStatus.FORBIDDEN);

Long count = jdbc.queryForObject(
    "SELECT COUNT(*) FROM orders WHERE request_id = ?",
    Long.class, requestId);
assertThat(count).isZero();
```

Đây là một **snippet mở rộng** của HTTP/JWT test, yêu cầu `POST /api/orders` thực, migration có `request_id` và imports `Map`, `MediaType`. Ở ví dụ Spring Security mục 7, CSRF tắt **chỉ** cho stateless bearer API; với cookie/session endpoints, phải xử lý CSRF đúng và không dùng status 403 do CSRF thiếu làm “bằng chứng scope” giả.

### Phân biệt 403 thực sự do thiếu scope với 403 do CSRF

Một test thiếu CSRF trên web login/session flow có thể nhận 403 dù token/role đúng; nếu không kiểm tra nguyên nhân, test sẽ **xanh vì chặn sai lý do**. Trong kiểm thử authorization, đảm bảo security context, CSRF setup và request method phù hợp để chỉ **đúng điều kiện** làm phát sinh denial.

### Không dọn DB bằng rollback của test thread khi HTTP server đã commit

`TestRestTemplate` gọi `RANDOM_PORT` khiến application chạy ở server thread/transaction riêng. `@Transactional` trên JUnit test method **không rollback** những rows mà server đã commit. Dùng request ID, cleanup theo scenario hoặc PostgreSQL container/schema riêng. Với negative test, query DB **sau response** để xác minh không tồn tại side effect đã commit.

## 23. Redirect URI, SSRF, discovery URL và bảo vệ credentials

IdP integration có nhiều HTTP(S) endpoints: authorize, token, JWKS, UserInfo, introspection. Một số cấu hình có thể dẫn tới SSRF hoặc lộ secret nếu endpoint/redirect target bị lấy từ dữ liệu không tin cậy.

### Các lựa chọn an toàn cần kiểm tra

- Issuer/authorization server URL nằm trong **danh sách tin cậy do hệ thống cấu hình**, không lấy tùy ý từ Bearer token `iss` rồi tự động gọi mọi URL.
- JWKS URI được lấy theo metadata tin cậy và áp dụng TLS certificate/hostname verification; hạn chế redirect sang HTTP/plaintext hoặc origin không được phép.
- `redirect_uri` được đăng ký **chính xác** với IdP; không dùng wildcard callbacks chỉ để làm test pass.
- Authorization code và client secret chỉ gửi tới **token endpoint được tin cậy**; không log vào browser URL sau khi đổi code.
- Browser cookie `Secure`, `HttpOnly`, `SameSite` và session fixation protection phù hợp với OIDC redirect model.
- Nếu app phải gửi token tới API bên ngoài, không chuyển `Authorization`/cookies sang URL mới qua redirect mà chưa kiểm chứng origin.
- Tests không vô hiệu hóa hostname validation hoặc trust-all để dùng HTTPS IdP local; thay vào đó cấp certificate SAN/CA cho endpoint test.

### Test redirect host mismatch

Cho IdP sandbox trả authorization response với `redirect_uri` không thuộc danh sách client registration: IdP phải từ chối hoặc client không được chuyển code tới đó. Nếu app nằm sau reverse proxy, test đúng forwarded-header setup để URI public là HTTPS host đã đăng ký; không sửa bằng cách chấp nhận `http://localhost:*` trong production client registration.

### Test issuer spoofing

Một access token có payload `iss=https://evil.example.test` không được làm Resource Server tự tải JWKS từ issuer đó và tin public key của attacker. Với cấu hình một issuer, test wrong `iss` phải 401; với multi-issuer, chỉ định nghĩa **trusted issuer repository/resolver** và authorization boundary riêng.

## 24. Tính nhất quán giữa identity, database và messaging

Một request tạo đơn có token hợp lệ rồi ghi PostgreSQL có thể kích hoạt outbox/Kafka worker sau commit. **Các transaction và credentials không đồng nhất qua HTTP/messaging**:

```mermaid
sequenceDiagram
    participant U as Client (Bearer JWT)
    participant API as Orders API
    participant DB as PostgreSQL
    participant K as Kafka
    participant W as Consumer
    U->>API: POST /api/orders (token tenant-a, orders.write)
    API->>API: Verify JWT + authorize tenant
    API->>DB: BEGIN, insert order tenant-a + outbox
    DB-->>API: COMMIT
    API-->>U: 201 Created
    API->>K: Publisher phát OrderCreated
    K->>W: Consumer nhận event
    W->>DB: Update projection / notification
```

Những điều cần chứng minh **theo từng boundary**:

1. JWT không hợp lệ/thiếu scope → HTTP từ chối **trước DB mutation**.
2. JWT hợp lệ tenant A → service insert order **tenant A**, không lấy tenant bất kỳ từ request body.
3. Nếu DB insert thất bại trước commit → order/outbox không commit một phần.
4. Nếu outbox publisher đang tắt, HTTP → PostgreSQL test **không chứng minh Kafka đã nhận event**.
5. Kafka consumer không nên mặc nhiên tin dữ liệu tenant trong event do nguồn không được xác thực; event producer/consumer cần ACL, schema, topic authorization và tenancy policy riêng.
6. Consumer side effect phải được đợi theo `eventId`/`orderId` với timeout; HTTP 201 không đồng nghĩa consumer đã xử lý.

**Không gửi raw access token vào event/outbox** như một cách “truyền principal” tiện lợi. Token có thời hạn, là credential nhạy cảm và có audience khác; thiết kế event nên chỉ chứa subject/tenant/audit metadata tối thiểu đã được xác minh theo domain, được bảo vệ trên bus theo policy.

## 25. Ma trận kiểm thử OAuth2/OIDC theo ranh giới

Một bài kiểm thử bảo mật có thể trả 200/401/403 đúng nhưng vẫn **không chứng minh** đường phát hành token, signature hoặc business ownership. Bảng dưới tách từng mục tiêu để thiết kế coverage mà không khởi động IdP cho mọi phép thử:

| ID | Kịch bản | Điểm vào và dependencies thật | Test double được phép | Oracle chính |
|---|---|---|---|---|
| `AUTH-01` | Controller với principal hợp lệ | `@WebMvcTest` + Security MVC | `jwt()`/mock service | Mapping và response đúng |
| `AUTH-02` | Scope thiếu | Spring filter, authorization rules | Mock Jwt principal nếu chỉ kiểm tra rules | 403, service không chạy |
| `AUTH-03` | JWT giả chữ ký | Bearer filter + Nimbus decoder + JWKS | JWKS HTTP stub, RSA synthetic | 401, không side effect |
| `AUTH-04` | Wrong issuer/audience | Decoder/validators thật | JWKS stub | 401 trước business handler |
| `AUTH-05` | JWT expired/not-before | Decoder/time validation thật | Signed token với thời gian điều khiển | 401 ngoài skew allowance |
| `AUTH-06` | JWT hợp lệ, tenant khác | HTTP server, security + PostgreSQL thật | IdP signing test | 403/404, không lộ row |
| `AUTH-07` | Mutation thiếu scope | HTTP server, security/service/DB thật | IdP signer test | 403 + không có order/outbox |
| `AUTH-08` | JWKS rotation | Decoder cache + JWKS thật qua HTTP | Test JWKS endpoint A/B | Key mới được chấp nhận sau refresh, key cũ theo policy |
| `AUTH-09` | JWKS unavailable | Decoder + network fault | IdP/JWKS stub bị dừng | Không chấp nhận token chưa xác minh |
| `AUTH-10` | Opaque token active/inactive | Resource Server + introspection HTTP | Introspection stub | Permit/deny theo active/scope/policy |
| `AUTH-11` | Client Credentials | OAuth2 Client manager + token endpoint | OAuth2 token server stub | Request token đúng, Bearer chuyển tới API |
| `AUTH-12` | Auth code + PKCE | Browser/client + IdP authorize/token | Keycloak Testcontainers | `state`/PKCE/callback/ID token đúng |
| `AUTH-13` | OIDC nonce mismatch | OIDC client + IdP test | Token response controlled | Login bị từ chối, không tạo session |
| `AUTH-14` | Unregistered redirect URI | OIDC client + IdP test | Synthetic IdP realm/client | Không chuyển code tới URI ngoài allowlist |
| `AUTH-15` | Keycloak realm/scopes | App + Keycloak container thật | Không mock IdP ở bài này | Roles/scopes/claims được map đúng |
| `AUTH-16` | Provider staging contract | IdP sandbox do bên ngoài vận hành | Test account/realm, không mock | Discovery/token/client registration đúng provider |
| `AUTH-17` | Order authorization + outbox | API, business service, PostgreSQL | IdP signer JWKS test | DB mutation đúng tenant, no side effects khi deny |
| `AUTH-18` | Consumer authorization | Kafka + consumer + DB/ACL | Synthetic event/tokens theo kiến trúc | Không tin sai tenant/event producer |

### Đặt tên và đánh giá claim chính xác

`@WebMvcTest` + `jwt()` **không** xác minh chữ ký, issuer hay audience. `@SpringBootTest(RANDOM_PORT)` với `@MockitoBean JwtDecoder` **vẫn không** xác minh crypto. `@SpringBootTest` + JWT signer/JWKS thật + PostgreSQL có thể xác minh API authentication/authorization; nhưng **không** chứng minh người dùng đã đăng nhập qua OIDC hay IdP live hoạt động. Một test Keycloak đăng nhập thành công không tự chứng minh BOLA nếu chỉ truy cập một order thuộc chính tenant.

### Chọn oracle theo tầng

| Tầng | Ví dụ bằng chứng |
|---|---|
| Transport | HTTP status/header, redirect URL, token endpoint HTTPS, TLS certificate |
| OAuth2/OIDC protocol | `state`/`nonce`/`code_verifier`, grant, scopes, token endpoint error |
| JWT validation | Signature, `iss`, `aud`, `exp`, `nbf`, `alg`/`kid` |
| Spring Security | `SCOPE_...`/roles mapping, filter chain, CSRF/session policy |
| Object authorization | SQL tenant constraint và business decisions |
| Persistence | Committed rows/outbox hoặc **không có** rows khi deny |
| Messaging | Topic/ACL/consumer side effect theo event ID |

**Không dùng một assertion “status is 403” làm oracle duy nhất** cho mọi lỗi. Có thể là CSRF error, resource ownership policy, thiếu scope hoặc app error mapper. Test tốt giữ mọi điều kiện khác hợp lệ để một failure có nguyên nhân mục tiêu, đồng thời quan sát side effects.

## 26. Thiết kế fixture, cổng động và lifecycle cho CI

OAuth2/OIDC integration tests liên quan nhiều tài nguyên có vòng đời độc lập: test signer, JWKS stub, Keycloak, Spring context, PostgreSQL, session cookies và có thể Kafka. Những tài nguyên này phải được **cô lập và đồng bộ**.

### Bộ fixture tối thiểu

```text
Scenario: tenant-a can read own order
  issuer       = dynamic test issuer URI
  signing key  = RSA test key A (private only in test)
  kid          = rsa-test-A
  audience     = orders-api
  subject      = alice
  tenant_id    = tenant-a
  scope        = orders.read
  expiry       = now + 5 minutes
  order_id     = random UUID belonging to tenant-a
  expected     = 200, content equal DB row

Scenario: tenant-a denied on tenant-b
  same token validity and scope as above
  order_id     = random UUID belonging to tenant-b
  expected     = 404 or 403 per policy, no tenant-b data leak
```

### Test resources và secret handling

- Không commit access/refresh tokens thực, authorization codes, login cookies, passwords của user thật, signing private keys production.
- RSA keypair **test** có thể sinh trong `@BeforeAll` hoặc per-class static setup. Để debug rotation, log **kid/algorithm** và metadata cần thiết, không log private key/token.
- Realm import JSON và client credentials phải là **synthetic**, chỉ có quyền trong test environment. Tùy tổ chức, client secret test cũng có thể cần secret management thay vì commit plain text.
- Token expiry được dựng tương đối với thời điểm chạy; tránh committed JWT có `exp` cố định hết hạn sau vài tháng.
- Với OAuth2 login, `state`, `nonce`, `code_verifier`, session ID được tạo riêng từng flow; không lặp lại ở tests song song.
- JWT audience/tenant/subject/scope được khai báo rõ cho từng negative case, không xây “một token vạn năng” có mọi quyền.

### Các dạng xung đột và biện pháp

| Nguy cơ CI | Biện pháp |
|---|---|
| Hai IdP/JWKS servers dùng cùng port | Bind port `0`/dynamic mapping, dùng `baseUrl()` từ server |
| Spring app trong Docker kết nối `localhost` sai | Dùng container network alias/internal port đúng topology |
| JWT `iss` không khớp external host mapped port | Cấu hình issuer/public hostname nhất quán, không bỏ issuer validator |
| JWKS server stop nhưng Spring context cached | Lifecycle cùng context hoặc `@DirtiesContext` có chủ đích |
| Key rotation test thay JWKS chung với test khác | Server/decoder riêng theo scenario, không reset shared stub đồng thời |
| PostgreSQL rows từ HTTP test còn tồn tại | Request/order ID riêng, cleanup hoặc container/schema riêng |
| Cache/pool giữ JWKS cũ | Chờ cache policy rõ hoặc recreate decoder/context theo mục tiêu |
| Clock CI lệch | Synchronize clock, skew tolerance rõ, token exp cách xa biên |
| Session cookies chéo tests | Cookie store/browser context riêng |
| Keycloak chưa ready khi Spring discovery | Readiness check, startup ordering, timeout hữu hạn |
| 0 tests/skipped nhưng build xanh | Assert JUnit executed count trong CI report |
| Mất secret qua logs | Redact `Authorization`, `Cookie`, `code`, tokens và credential fields |

### TestContext/transaction không đồng nghĩa một vòng đời

`@SpringBootTest(RANDOM_PORT)` xử lý HTTP request trong server thread. `@Transactional` trên JUnit test method **không tự rollback DB changes do HTTP server commit**. Fixture cần commit trước request nếu controller/service đọc từ DB, và các row đã commit cần cleanup theo ownership. `@DirtiesContext` chỉ làm Spring context invalid; nó không xóa PostgreSQL rows, Keycloak users, Kafka messages hoặc IdP sessions.

### Đừng biến test SecurityFilterChain thành bài kiểm thử network hạ tầng ngoài scope

Với PR thay controller response, một web-slice test có principal đúng có thể đủ. Với PR thay `JwtDecoder`/issuer policy, cần test JWT/JWKS. Với PR thay OIDC login hoặc client registration, cần IdP protocol. Với PR thay tenant query, cần PostgreSQL integration. Phân lớp test giúp suite vừa nhanh vừa giữ đủ bằng chứng an ninh.

## 27. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Điểm kiểm tra |
|---|---|---|
| Token từ Keycloak có chữ ký đúng nhưng API trả 401 | `iss`, `aud` sai, token expired, `kid` không có, JWKS URL sai | Token metadata không chứa secret, decoder/validator cause chain |
| JWT hợp lệ nhưng 403 | Scope mapping thiếu `SCOPE_...`, role mapper khác, method security | Authorities sau convert; không log raw token |
| JWT scope đúng nhưng order tenant khác vẫn 200 | Query chỉ lọc theo ID, lấy tenant từ body | SQL tenant ownership, object authorization |
| Unknown `kid` fail khi IdP outage | Decoder không có public key phù hợp | JWKS cache/fetch error; phải fail closed |
| Test token expired đôi khi vẫn 200 | Clock skew cho phép chênh lệch | Exp vượt tolerance, clock source |
| JWT của API khác vẫn được chấp nhận | Audience validator thiếu | JwtDecoder config và `aud` test |
| Token không ký vẫn được chấp nhận trong test | `@MockitoBean JwtDecoder` hoặc `jwt()` | Đường đi thực qua decoder/JWS verification |
| OAuth2 login callback `invalid_state` | Cookie/session lost, wrong redirect URI, callback khác browser context | Session store và state lifecycle |
| OIDC `nonce` mismatch | ID token khác authentication request, session bị lẫn | Nonce generation/validation, session isolation |
| Client credentials trả `invalid_client` | Sai client secret hoặc authentication method | HTTP token request (đã redacted), registration |
| `invalid_redirect_uri` | Reverse proxy forwarded host/scheme/port sai | Redirect URI đã đăng ký vs URI ứng dụng tạo |
| Keycloak localhost issuer không khớp | Container internal/external hostname không đồng nhất | Realm issuer, exposed address, hostname settings |
| Introspection 5xx làm API trả 500 | IdP unavailable hoặc timeout | Fail-closed/error mapping, không nuốt lỗi thành active=true |
| OIDC login pass nhưng API Bearer không được chấp nhận | ID token được gửi nhầm làm access token | Token type, audience, resource server validation |
| `@WithMockUser` test pass nhưng production fail | Mock bỏ qua OAuth2 protocol/claims | Full-path JWT/JWKS hoặc IdP integration |
| HTTP 403 ở POST không do thiếu scope | CSRF, cookie-auth hoặc filter khác | CSRF config và error source |
| Test standalone pass, suite fail | Shared JWKS/realm/data/context race | Dynamic ports, unique IDs, class lifecycle |

### Quy trình chẩn đoán từ ngoài vào trong

1. Xác định chính xác endpoint, HTTP method, security chain nào match request.
2. Có `Authorization: Bearer` đúng định dạng hoặc login cookie/session theo flow không?
3. Resource Server dùng `JwtDecoder` thật hay Mockito? Access token JWT hay opaque?
4. Chữ ký/JWKS/`kid`/algorithm nào được dùng? Có lỗi transport khi tải keys không?
5. Issuer/audience/`exp`/`nbf` có hợp lệ và đúng expected claims không?
6. Scope/roles được converter map thành những authorities nào?
7. Principal/tenant/owner được business service dùng trong query/decision ra sao?
8. Có side effect DB đã commit trước khi lỗi được trả về không?
9. Nếu cần Kafka/consumer, sự kiện có được publish và xử lý thực hay chưa?

**Không chữa lỗi bằng cách tắt mọi filter hoặc trust validation.** Một bài test bảo mật chỉ có ý nghĩa khi cơ chế cần kiểm chứng vẫn được kích hoạt. Nếu cần rút hẹp scope, hãy dùng test double có chủ đích và ghi rõ phần mất bằng chứng.

## 28. Bài thực hành có hướng dẫn: một hệ thống OAuth2/OIDC nhiều ranh giới

**Bối cảnh:** Orders API là OAuth2 Resource Server. Web Frontend đăng nhập bằng OIDC Authorization Code + PKCE. Một Orders background worker lấy token Client Credentials để gọi Inventory API. PostgreSQL là nguồn dữ liệu đơn hàng, outbox phục vụ Kafka. IdP test có realm `orders-it`, access token chứa `iss`, `aud`, `scope`, `tenant_id`.

### Bài 1 — Chọn mức test thấp nhất nhưng đủ bằng chứng

Hãy phân loại:

1. Controller trả JSON gì khi principal có `orders.read`?
2. Resource Server có chấp nhận token bị sửa payload sau ký không?
3. Browser callback có từ chối `state` sai không?
4. Người dùng tenant A có đọc được order tenant B không?
5. Orders service có gửi đúng Basic client authentication tới token endpoint khi xin Client Credentials không?
6. JWKS rotation có làm token với `kid` mới được chấp nhận sau refresh không?
7. Kafka listener có xử lý event sau khi HTTP order được tạo không?

**Đáp án định hướng:**

- (1) `@WebMvcTest` + mock principal có thể đủ.
- (2) `@SpringBootTest`/real decoder + signed JWT/JWKS; không mock decoder.
- (3) IdP OAuth2/OIDC protocol test; mock principal không đủ.
- (4) API SecurityFilterChain + PostgreSQL thật và 2 tenant fixtures.
- (5) OAuth2 client manager thật + token HTTP server stub ghi nhận request.
- (6) JWKS real endpoint/cache + token ký A/B + validation.
- (7) HTTP → DB/outbox kết hợp Kafka Testcontainers/consumer thật, hoặc tách nhiều tests có oracle rõ.

### Bài 2 — Viết JWT negative test không bị che bởi sai claim khác

Cho issuer chính xác là `http://127.0.0.1:<dynamic-port>/realms/orders-it`, audience `orders-api`, scope `orders.read`, tenant `tenant-a`. Dùng RSA test keypair A với `kid=it-a`.

Yêu cầu:

1. Phát token hợp lệ ký bằng A; assert `GET /api/orders/{ownedId}` trả 200.
2. Giữ toàn bộ claims và `kid=it-a` nhưng ký bằng private key B; assert 401.
3. Giữ chữ ký A đúng nhưng đổi `aud=different-api`; assert 401.
4. Giữ chữ ký A đúng nhưng đổi `iss=other-realm`; assert 401.
5. Dùng token đã quá hạn **hơn clock skew**; assert 401.
6. Dùng scope `orders.write` thay `orders.read`; assert 403.

**Cần giải thích:** Vì sao mỗi negative case chỉ thay một nguyên nhân? Nếu cả chữ ký và issuer đều sai, bạn không biết decoder từ chối ở bước nào; coverage của từng validator sẽ không đáng tin.

### Bài 3 — Kiểm tra truy cập chéo tenant và không có side effect

Seed:

```text
order A: id=UUID-A, tenant_id=tenant-a, total=250000
order B: id=UUID-B, tenant_id=tenant-b, total=900000
alice token: scope=orders.read, tenant_id=tenant-a
```

Gửi HTTP thực:

- GET A với Alice → 200 và total đúng.
- GET B với Alice → 404 hoặc 403 theo policy, **không có dữ liệu B**.
- GET A không token → 401.
- POST /api/orders với read-only token → 403; query PostgreSQL theo request ID cho kết quả **zero order/outbox**.
- POST với token tenant A nhưng JSON chứa `tenantId=tenant-b` → không được ghi dữ liệu tenant B.

**Đáp án định hướng:** Object authorization phải xảy ra dựa trên principal/tenant đã kiểm chứng và policy nghiệp vụ. Một service query `SELECT * WHERE id=?` rồi filter response sau đó có thể làm lộ nội dung qua logs/caches hoặc mắc lỗi khi mapping. Ràng buộc ownership trong query/policy trước khi trả data là hướng có thể chứng minh bằng integration test.

### Bài 4 — OIDC code flow và PKCE

Với IdP test có browser login:

1. Quan sát redirect authorize có `response_type=code`, `client_id`, `redirect_uri` chính xác, `state` mới, `scope=openid` và code challenge S256 nếu flow dùng PKCE.
2. Đăng nhập bằng user synthetic và nhận code.
3. Thử đổi code với **wrong verifier**; token endpoint phải từ chối.
4. Thử callback **wrong state**; app không được tạo session mới.
5. Thử ID token sai `nonce` nhưng chữ ký/issuer đúng; app phải từ chối theo OIDC validation.
6. Hoàn thành happy path, assert session/cookie và protected page đúng principal.

**Đáp án định hướng:** `jwt()` hoặc `oauth2Login()` của Spring Security Test chỉ giả lập principal; nó không kiểm thử toàn bộ các bước này. Cần IdP protocol hoặc sandbox thực với stateful browser/session client.

### Bài 5 — Client Credentials và lỗi IdP

Một worker Orders gọi `POST /oauth2/token` rồi `GET /inventory`. Viết test có token endpoint stub và Inventory HTTP server:

- Success: verify `grant_type=client_credentials`, client authentication, scope; Inventory nhận Bearer token được cấp.
- Token endpoint `401 invalid_client`: Inventory không được gọi.
- Token endpoint chậm quá timeout: bounded failure, không retry vô hạn.
- Token hết hạn: chỉ xin mới đúng khi policy cần, không tạo token mới per request không cần thiết.
- Nếu Inventory resource server phải validate token, sử dụng JWT ký thực và JWKS thay vì chỉ so một string access token.

**Đáp án định hướng:** Không log client secret/token; token client credentials không mặc nhiên đại diện người dùng cuối, nên không gán các quyền quản trị cá nhân cho nó.

### Bài 6 — JWKS rotation và test cache

Kịch bản gồm A (old) và B (new):

1. JWKS chỉ A; JWT A hợp lệ.
2. JWKS A+B; JWT B được ký bằng B.
3. Xác nhận decoder đã refresh cache khi cần, hoặc tạo decoder riêng để kiểm tra trạng thái sau refresh.
4. Rút A; sau chính sách cache/revocation window, JWT A bị từ chối.
5. Cho JWKS down khi JWT có unknown `kid`; token ấy **không được chấp nhận**.

**Đáp án định hướng:** “Đã đổi stub body” không đồng nghĩa “decoder đã đọc body mới”. Phải kiểm tra số requests JWKS và kết quả signed tokens để có bằng chứng. Không dùng arbitrary sleep để chờ cache mà chưa biết TTL/refresh policy.

### Bài 7 — Opaque introspection fail-closed

Cho token `opaque-it-001`:

- Introspection trả `active=true` + scope `orders.read` + tenant A → GET A thành công.
- Introspection trả `active=false` → 401.
- Introspection trả `active=true` nhưng scope thiếu → 403.
- Introspection endpoint unreachable → ứng dụng từ chối truy cập theo error policy, không tự cấp `active=true`.
- Cấu hình cache introspection 60 giây: mô tả **revocation delay** và bài test nào xác minh quy tắc này.

**Đáp án định hướng:** Không coi opaque token là JWT. Error mapping có thể là 401 hoặc một controlled 5xx tùy failure class/config, nhưng **không** được cho phép truy cập khi token chưa được xác minh.

### Bài 8 — Đánh giá pull request thay đổi claims

Một IdP mới chuyển claim `scope` từ chuỗi `"orders.read orders.write"` sang mảng `["orders.read","orders.write"]` và đổi `aud` từ `orders-api` sang `frontend-web`.

Hãy viết review:

1. Converter Spring Security hiện có parse được dạng mới hay không?
2. Resource Server có chấp nhận audience mới mà không gây token substitution không?
3. Client/web ID token audience khác API access token audience ra sao?
4. Cần backward compatibility window cho tokens cũ không?
5. Các tests JWT, scope, tenant, OIDC login và HTTP full-path nào phải cập nhật?

**Đáp án định hướng:** Không “nới audience” cho API chỉ vì token mới khác; cần xác nhận IdP có phát hành **access token dành cho API** và mapper đúng. Một thay đổi claim format có thể yêu cầu converter riêng; test phải xác nhận permissions không tự tăng.

### Bài 9 — Báo cáo phạm vi đã kiểm chứng

Hoàn thiện mẫu:

```text
Requirement: REQ-ORDER-AUTH-01
Public entry: GET /api/orders/{id}
Provider model: JWT Resource Server with test RSA signer + JWKS HTTP stub
Real: Spring Boot server, Bearer filter, NimbusJwtDecoder,
      issuer/audience validators, order query, PostgreSQL Testcontainers
Replaced: Authorization Server token issuance with synthetic signer/JWKS
Excluded: OIDC login, refresh token, Kafka publisher/consumer, live IdP TLS
Cases: valid own-tenant 200; wrong-tenant 404; bad signature 401;
       wrong aud 401; missing scope 403
Oracle: HTTP status/body, no cross-tenant exposure, DB row ownership
CI isolation: dynamic ports, UUID fixture, test keypair, context lifecycle
Residual risk: IdP live compatibility; JWKS failover; distributed ACL
```

**Tiêu chí đạt:** người review nhìn vào test có thể xác định **đâu là credential thật, đâu là identity đã giả lập, dữ liệu nào đã được commit và phần bảo mật nào chưa được chứng minh**.

## 29. Checklist review tích hợp OAuth2/OIDC

- [ ] Đã phân biệt OAuth2 **access token** và OIDC **ID token**, không dùng thay thế tùy tiện.
- [ ] Đã chọn flow phù hợp: Authorization Code + PKCE, Client Credentials, refresh token hay opaque introspection.
- [ ] Ranh giới mục tiêu được định nghĩa: web slice, JWT/JWKS, OAuth2 client, OIDC login, PostgreSQL hay messaging.
- [ ] Test chỉ dùng `@WithMockUser`/`jwt()` được mô tả là mock principal, không tuyên bố kiểm tra chữ ký thật.
- [ ] Nếu cần kiểm tra chữ ký, token được **ký thật** và `JwtDecoder`/JWKS hoạt động thật.
- [ ] Test signer private key không được đưa vào JWKS hoặc log.
- [ ] JWT không hợp lệ bị từ chối: bad signature, unsupported algorithm, unknown `kid`, malformed token.
- [ ] Issuer/realm tin cậy được kiểm tra; không chấp nhận `iss` do attacker tự chọn để fetch JWKS tùy ý.
- [ ] Audience của access token đúng resource server; có test token dành cho API khác.
- [ ] `exp`/`nbf`/clock skew được kiểm tra bằng fixture không sát ngưỡng mơ hồ.
- [ ] Scope/authority/role mapping phù hợp với claim format thực của IdP.
- [ ] Token đúng chữ ký nhưng thiếu quyền trả 403; token invalid trả 401 theo policy.
- [ ] Tenant và object ownership được kiểm tra trong business service/DB, không lấy tenant có quyền từ request body.
- [ ] Cross-tenant denied cases không lộ data/body/metadata hoặc side effects.
- [ ] Negative mutation tests kiểm tra **không có committed rows/outbox** sau 401/403.
- [ ] Test OAuth2 client có token endpoint HTTP thật khi cần kiểm tra grant/client auth.
- [ ] Client Credentials token không bị coi là user ID token hay admin.
- [ ] OIDC login test bao gồm `state`, `nonce`, PKCE, callback URI, session/cookies và ID token validation khi scope yêu cầu.
- [ ] Không tắt CSRF toàn cục ở web app dùng cookie/session; stateless bearer API được cấu hình có chủ đích.
- [ ] OIDC discovery/issuer/JWKS URIs đúng host/port/TLS theo topology local/CI.
- [ ] Keycloak/IdP test có realm/clients/users synthetic và version pin/readiness rõ.
- [ ] JWKS rotation có test key A/B, cache refresh và token mới/cũ theo policy.
- [ ] JWKS/IdP outage không làm bypass chữ ký hoặc cấp principal mặc định.
- [ ] Opaque introspection active/inactive/error được kiểm tra, cache/revocation delay có policy.
- [ ] Access/refresh tokens, client secret, authorization codes, cookies không bị ghi vào Git hoặc artifacts CI.
- [ ] Port động, issuer URL, Testcontainers network aliases và Spring TestContext cache không xung đột.
- [ ] Test-managed transaction không bị nhầm với commit của HTTP server thread.
- [ ] Browser login sessions, `state`, `nonce` và JWT fixtures được cô lập giữa các test jobs.
- [ ] Các request bị từ chối không đi qua Kafka/consumer để tạo side effect trái phép.
- [ ] Test report xác nhận test methods **executed**, không phải skipped/0 tests.
- [ ] Báo cáo phân biệt rõ IdP test stub, IdP sandbox và provider production; không tuyên bố vượt phạm vi.

## 30. Tổng kết

**Tích hợp OAuth2 hoặc OIDC trong môi trường kiểm thử phù hợp** là chọn đúng điểm nối cần giữ thật. Với authorization rule đơn giản, Spring Security Test mock principal giúp kiểm tra nhanh. Khi mục tiêu là **chữ ký JWT, JWKS, issuer, audience, scope và tenant ownership**, cần Bearer filter/decoder thật, JWT được ký bằng key thử nghiệm, JWKS endpoint và business persistence thật. Khi mục tiêu là **Authorization Code + PKCE, OIDC login, state/nonce, token exchange, client registration và session**, cần IdP có giao thức đủ như Keycloak Testcontainers hoặc sandbox được quản lý; một JWKS stub đơn thuần không đủ.

Security tests không dừng ở HTTP status. Hãy kiểm tra **không có dữ liệu bị lộ** giữa tenants, **không có transaction/outbox commit** với token hoặc quyền không hợp lệ, và các giá trị `iss`/`aud`/`scope`/`tenant_id` được áp dụng đúng tới truy vấn PostgreSQL. Với messaging, kiểm tra publisher/consumer riêng; không đưa raw Bearer token đi theo event để “tái sử dụng” danh tính. Trong CI, dùng credentials và keys synthetic, cổng động, fixtures theo scenario, TLS/issuer nhất quán, timeouts có giới hạn và một ma trận bằng chứng rõ ràng.

**Câu hỏi tự đánh giá:** Một JWT có chữ ký đúng nhưng audience sai có vào được API không? Người có scope đọc có thấy đơn tenant khác không? Khi JWKS down nhưng token có `kid` chưa biết, ứng dụng có fail closed không? Một OIDC callback sai `state` hoặc ID token sai `nonce` có tạo session không? Nếu trả lời được bằng **test chạy qua đúng các ranh giới thực** chứ không chỉ bằng mock principal, bạn đã xây được nền tảng kiểm thử OAuth2/OIDC đáng tin cậy.
