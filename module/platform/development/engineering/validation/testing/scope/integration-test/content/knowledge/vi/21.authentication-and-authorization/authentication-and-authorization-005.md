# Phân biệt user giả lập với token được xác minh qua bộ lọc thật

## 1. Vì sao hai bài kiểm thử đều xanh nhưng mức độ bảo đảm khác nhau?

Trong chương **Xác thực và phân quyền** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, chúng ta thiết kế kiểm thử tích hợp để xác minh sự tương tác thật giữa API, service, database, messaging và các phụ thuộc bên ngoài. JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu giúp tạo bộ test ổn định trong CI. Ở lớp bảo mật, một sai lầm nghiêm trọng là **đồng nhất một người dùng được gắn sẵn vào SecurityContext với một token thực sự được kiểm tra bởi cơ chế xác thực của ứng dụng**.

Giả sử endpoint xem đơn hàng yêu cầu quyền `orders:read`:

```http
GET /api/orders/ORD-42 HTTP/1.1
Authorization: Bearer <JWT>
Accept: application/json
```

Hai kiểm thử sau có thể cùng nhận HTTP `200`:

```java
// Kiểm tra controller/authorization với identity giả lập:
@WithMockUser(username = "alice", authorities = "SCOPE_orders:read")
@Test
void testUsingMockPrincipal() throws Exception {
    mvc.perform(get("/api/orders/ORD-42"))
            .andExpect(status().isOk());
}
```

```java
// Kiểm tra đường Bearer token thật:
@Test
void testUsingSignedBearerToken() throws Exception {
    String token = signJwtForAlice("orders:read");

    mvc.perform(get("/api/orders/ORD-42")
                    .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
            .andExpect(status().isOk());
}
```

Đoạn đầu đặt sẵn một `Authentication` trong security context của test. Nó **không** chứng minh chữ ký JWT, thời hạn, issuer, audience hoặc thuật toán mã hóa của token được kiểm tra. Đoạn thứ hai **có thể** kiểm chứng việc đó, nhưng chỉ khi `MockMvc` đã đăng ký Spring Security filter chain thật, `JwtDecoder` là implementation xác minh thật và test token đi qua `Authorization` header.

**Mục tiêu học tập:** sau bài này, bạn có thể:

1. Phân biệt `authentication` (xác định danh tính) với `authorization` (quyết định quyền truy cập).
2. Phân biệt `@WithMockUser`, `user()`, `jwt()` với một JWT được ký và gửi qua HTTP header.
3. Giải thích hành trình `Authorization: Bearer ...` qua `SecurityFilterChain`, `BearerTokenAuthenticationFilter`, `JwtAuthenticationProvider` và `JwtDecoder` trong Spring MVC Resource Server.
4. Dùng JUnit 5 + Spring TestContext + MockMvc kiểm tra token hợp lệ, token sai, hết hạn, sai issuer/audience và thiếu scope.
5. Không nhầm HTTP `401 Unauthorized` với `403 Forbidden`; hiểu khác biệt `ROLE_` và `SCOPE_`.
6. Chọn mức kiểm thử phù hợp cho JWT, session, OAuth2/OIDC, HTTPS, JWKS, database và đối tác Identity Provider (IdP).
7. Thiết kế fixture/keys/clock/filter configuration an toàn, ổn định và dễ chẩn đoán trong CI.

> **Nguyên tắc:** `@WithMockUser`/`jwt()` là công cụ tuyệt vời để kiểm thử logic **sau khi đã có danh tính**. Muốn chứng minh một bearer token được chấp nhận hoặc bị từ chối đúng, phải gửi **token dạng chuỗi** qua header và để **bộ lọc cùng decoder/validator thật** xử lý.

## 2. Khái niệm nền: Authentication khác Authorization

**Authentication – xác thực:** “Ai đang gọi? Bằng chứng nhận dạng có hợp lệ không?” Với JWT Bearer, hệ thống thường kiểm tra:

- Header có token theo định dạng được chấp nhận.
- Token có cấu trúc JWS hợp lệ và chữ ký phù hợp public key/tín nhiệm.
- Thuật toán `alg` nằm trong nhóm cho phép, không chấp nhận lựa chọn thuật toán không an toàn.
- Token chưa hết hạn (`exp`), chưa dùng trước thời điểm `nbf`, cùng các quy tắc thời gian áp dụng.
- `iss` (issuer) thuộc nhà phát hành được tin cậy; `aud` (audience) chứa ứng dụng/API đích theo policy.
- Các claim khác như tenant, client ID, token type nếu security policy yêu cầu.

**Authorization – phân quyền:** “Danh tính đã được xác thực được phép làm gì?” Sau khi xác thực, Spring Security dựa trên `GrantedAuthority`/scope/role và có thể thêm quy tắc sở hữu tài nguyên ở tầng service:

- Có `SCOPE_orders:read` để gọi GET hay không?
- Có `SCOPE_orders:write` để gọi POST hay không?
- User Alice có được xem đơn hàng thuộc khách Bob không?
- API có ràng buộc tenant ID, dữ liệu của nhóm, trạng thái hay chính sách nghiệp vụ khác không?

| Tình huống | Authentication | Authorization | Kết quả thường thấy với REST Bearer API |
| --- | --- | --- | --- |
| Không có token ở endpoint được bảo vệ | Chưa có danh tính | Chưa xét quyền cụ thể | HTTP `401`, challenge Bearer. |
| Token sai chữ ký | Thất bại | Chưa được phép xét như user đã tin cậy | HTTP `401`. |
| Token hết hạn | Thất bại | Không được cấp quyền từ token hết hạn | HTTP `401`. |
| JWT hợp lệ nhưng thiếu `orders:read` | Thành công | Thất bại | HTTP `403`. |
| JWT hợp lệ, scope đúng, đơn hàng thuộc user khác | Thành công | Thất bại ở quy tắc sở hữu | `403` hoặc `404` theo contract chống lộ thông tin. |
| JWT hợp lệ, scope và ownership đúng | Thành công | Thành công | HTTP `200`/`201` theo endpoint. |

Đây là kết quả **thường dùng** của Spring Security Resource Server kiểu stateless, không phải bất biến của mọi ứng dụng. API dùng session, form login, proxy hoặc custom `AuthenticationEntryPoint`/`AccessDeniedHandler` có thể redirect hoặc trả body/status khác. Test cần bám **security contract thực tế**, không đoán theo annotation.

### 2.1. Một identity giả lập không phải credential

`SecurityContextHolder` có thể chứa một `Authentication` đã được đánh dấu authenticated. Spring Security sử dụng nó như danh tính của request hiện tại. Nếu test đưa một `Authentication` vào context mà không qua credential, phần bảo mật **sau xác thực** vẫn có thể được thực thi, nhưng cơ chế:

```text
Bearer token bytes
  -> validate signature
  -> validate issuer/audience/time
  -> map claims to authorities
  -> authenticated principal
```

đã bị bỏ qua. Sự khác nhau này quyết định bài test đang bảo vệ **chính sách quyền** hay **chấp nhận token**.

## 3. Hai đường chạy của MockMvc

```mermaid
flowchart TB
    subgraph FAKE["A. Test identity giả lập"]
      TEST["JUnit @WithMockUser / user() / jwt()"]
      TEST --> CTX["Tạo Authentication trực tiếp cho request"]
    end
    subgraph REAL["B. Test Bearer token qua filter"]
      CLIENT["MockMvc gửi Authorization: Bearer <JWS>"]
      CLIENT --> CHAIN["Spring Security FilterChainProxy"]
      CHAIN --> EXTRACT["BearerTokenAuthenticationFilter"]
      EXTRACT --> PROVIDER["JwtAuthenticationProvider"]
      PROVIDER --> DECODER["JwtDecoder thật: signature + validators"]
      DECODER --> MAP["JwtAuthenticationConverter: claims -> authorities"]
    end
    CTX --> AUTHZ["AuthorizationFilter / method security"]
    MAP --> AUTHZ
    AUTHZ --> CTRL["Controller + service / repository"]
```

Trong đường A, filter chain có thể vẫn được cài cho request, nhưng **bản thân việc xác minh bearer token không diễn ra** chỉ vì test đã tạo sẵn `Authentication`. Trong đường B, JWT được chuyển vào request header, lọc/giải mã/xác minh và chuyển thành principal trước khi áp chính sách truy cập.

### 3.1. MockMvc không mở HTTP socket nhưng vẫn có thể chạy filter thật

`@SpringBootTest(webEnvironment = MOCK) + @AutoConfigureMockMvc` có thể tạo full Spring application context và cho MockMvc chạy servlet filters/DispatcherServlet trong tiến trình test. Không cần embedded Tomcat lắng nghe một cổng mạng thật để kiểm tra `BearerTokenAuthenticationFilter`.

Tuy nhiên, một test MockMvc với JWT thật **chưa chứng minh** cấu hình HTTPS/TLS, reverse proxy, HTTP parser/connector hay việc liên lạc với Identity Provider ngoài mạng. Những yêu cầu đó cần test real HTTP hoặc contract/sandbox riêng.

### 3.2. Điều kiện tối thiểu để gọi là “token được xác minh thật”

Cần đồng thời thỏa:

1. Request đi qua `SecurityFilterChain` được cấu hình cho đúng endpoint.
2. Filter JWT/Bearer thực sự đọc `Authorization` header (không phải test post-processor tạo sẵn context).
3. `JwtDecoder` thật kiểm tra signature bằng public key/JWK theo thuật toán được cấu hình; không phải Mockito decoder trả về `Jwt` bất kỳ.
4. Token validators áp dụng issuer, audience, expiration/not-before và những claim bắt buộc của API.
5. Authorities được chuyển từ token claim bằng converter thực.
6. Test có **trường hợp thất bại** đủ phân biệt: sai chữ ký, hết hạn, sai issuer/audience phải bị từ chối và token hợp lệ nhưng thiếu scope trả forbidden.

Nếu một test chỉ tạo ra token ký RSA rồi **không gửi nó qua filter**, việc đã tạo chữ ký không mang lại bằng chứng xác thực. Ngược lại, nếu gửi header nhưng `JwtDecoder` bị mock để trả `Jwt` cố định, filter có thể chạy nhưng **chưa kiểm tra mã hóa và claim validation thật**.

## 4. `@WithMockUser`: tạo Principal tin cậy trong test

`spring-security-test` cung cấp `@WithMockUser`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.security.test.context.support.WithMockUser;

@Test
@WithMockUser(
        username = "alice",
        authorities = {"SCOPE_orders:read"}
)
void aliceCanReadOrdersWhenIdentityAlreadyTrusted()
        throws Exception {
    mvc.perform(get("/api/orders/ORD-42"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.subject").value("alice"));
}
```

Annotation này được Spring Security Test dùng để cài `SecurityContext` cho test. Trong mô hình mặc định, đó là authentication giả lập, **không có JWT cần verify**. Hữu ích khi muốn kiểm tra controller/use case dưới danh tính Alice mà không cần liên tục ký token.

Nó **không kiểm chứng**:

- Header `Authorization` được parse đúng.
- Token bị sửa chữ ký sẽ bị từ chối.
- Expiration, issuer, audience được kiểm tra.
- `scope`/`scp` của token được map thành authorities đúng.
- JWKS endpoint/key rotation và HTTPS IdP hoạt động.

### 4.1. `roles` và `authorities` không giống nhau

`@WithMockUser(roles = "ADMIN")` thông thường tạo authority `ROLE_ADMIN`. Trong khi đó, OAuth2 Resource Server với JWT scope có thể tạo `SCOPE_orders:read`. Hai biểu diễn **không tự động tương đương**.

```java
@WithMockUser(roles = "ADMIN")
// authorities thường chứa ROLE_ADMIN

@WithMockUser(authorities = "SCOPE_orders:read")
// authorities đúng literal SCOPE_orders:read
```

Nếu endpoint dùng `hasAuthority("SCOPE_orders:read")`, mock user chỉ có `ROLE_ADMIN` có thể nhận `403` dù là “admin” theo tên. Cần kiểm tra policy thật và cách converter map token, không thêm role/scope tùy tiện để test chuyển xanh.

### 4.2. Khi nào `@WithMockUser` là lựa chọn đúng?

- Kiểm tra endpoint chỉ cho phép user đã đăng nhập, chặn anonymous.
- Kiểm tra controller trả dữ liệu khác nhau theo authenticated user name.
- Kiểm tra quy tắc phân quyền ở service/method security khi identity đã được tin cậy.
- Thử ownership/tenant isolation trên service/repository thật bằng nhiều principal giả lập, nếu phạm vi test chỉ là **authorization**, không phải xác minh credential.

Nó giúp test nhanh, ít biến động, dễ đọc. Không cần biến **mọi** test API thành phép ký JWT; chỉ cần đặt đúng tên và kết luận cho phần mà test đã chứng minh.

## 5. `user()` và `jwt()`: test request post-processor vẫn là giả lập

Ngoài annotation, Spring Security Test cho MockMvc các post-processor:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;

mvc.perform(get("/api/orders/ORD-42")
        .with(user("alice").authorities(
                new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());

mvc.perform(get("/api/orders/ORD-42")
        .with(jwt()
            .jwt(builder -> builder
                    .subject("alice")
                    .claim("scope", "orders:read"))
            .authorities(
                    new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
```

Đoạn code giả định `SimpleGrantedAuthority` được import từ Spring Security core và MockMvc đã tích hợp Spring Security Test thích hợp. `user()` dựng principal giống `UserDetails`; `jwt()` dựng đối tượng `Jwt`/`JwtAuthenticationToken` thử nghiệm cho request.

**Cần đặc biệt chú ý tên `jwt()`:** nó không có nghĩa test đã gửi một compact JWS token qua `Authorization` và xác minh chữ ký. Nó giúp tạo **JWT-shaped authentication** trong test, có thể đặt claims/scopes/authorities, nhưng không bắt `JwtDecoder` phải parse hay verify một token thật.

### 5.1. Điều gì có thể bị che khi dùng `jwt()`?

Ví dụ:

```java
.with(jwt()
    .jwt(builder -> builder.claim("scope", "orders:read"))
    .authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read")))
```

Test đã **chỉ định authority trực tiếp**, nên dù production `JwtAuthenticationConverter` map sai `scope` thành `ROLE_orders:read`, test vẫn có thể xanh. Nó cũng không phát hiện token sai issuer hoặc hết hạn nếu không có decoder thật.

Khi mục tiêu là “controller có bảo vệ bằng `SCOPE_orders:read` không?”, post-processor hợp lý. Khi mục tiêu là “token từ IdP được ứng dụng xác thực và giải quyền đúng không?”, phải dùng request Bearer header với decoder và converter thực.

### 5.2. `@WithSecurityContext` cũng không mặc định xác minh credential

Custom `@WithSecurityContext` có thể tạo một `Authentication` gần với production hơn, chẳng hạn chứa tenant ID và custom principal. Nó có ích để kiểm thử phân quyền theo context. Nhưng trừ khi chính test gửi credential qua authentication mechanism thật, việc tự tạo `Authentication` vẫn bỏ qua chữ ký, password verification hoặc OAuth2 token introspection.

## 6. Header thật nhưng decoder mock: một cấp trung gian thường bị hiểu nhầm

Một kiểm thử có thể gửi:

```java
mvc.perform(get("/api/orders/ORD-42")
                .header(HttpHeaders.AUTHORIZATION,
                        "Bearer synthetic-token"))
        .andExpect(status().isOk());
```

và trong context:

```java
@MockitoBean JwtDecoder jwtDecoder;

// Stubbing decoder trả về Jwt có sub/scope mong muốn.
```

Nếu stubbing khớp, test có thể chứng minh `BearerTokenAuthenticationFilter` lấy được token từ header và gọi provider/decoder; đồng thời có thể xác minh exception mapping/authorization sau decode. Nhưng **bởi decoder bị mock**, test không chứng minh chữ ký, `exp`, `iss`, `aud` được kiểm tra đúng.

Đây là một cấp test hợp lệ khi bạn chủ ý cô lập cryptographic verification; tên test nên thể hiện rõ `Bearer filter routing with stub decoder`, không gọi là `JWT signature validation IT`.

| Cách tạo danh tính | Filter đọc Bearer header? | Decoder thật? | Chữ ký/claims validation thật? | Mục tiêu hợp lý |
| --- | --- | --- | --- | --- |
| `@WithMockUser` | Không cần | Không cần | Không | Authorization/controller với user giả lập. |
| `user()` | Không cần | Không cần | Không | Per-request principal/role. |
| `jwt()` request post-processor | Không cần | Không cần | Không | JWT claims/authorities ở tầng sau auth, khi được giả lập có chủ đích. |
| Bearer header + mock `JwtDecoder` | Có thể có | **Không** | Không | Extraction, provider wiring, error mapping ở mức stub. |
| Bearer header + real `JwtDecoder` + local test keys | **Có** | **Có** | **Có** với keys/validators test | Filter/crypto/claims/authority mapping của ứng dụng. |
| Bearer header + HTTP JWKS server thật tại localhost | **Có** | **Có** | **Có**, thêm JWK retrieval | Key resolution/`kid`, algorithm và cache behavior theo test. |
| End-to-end qua IdP sandbox | Có | Có | Có với provider thực | Discovery/JWKS/network/provider interoperability tại thời điểm test. |

Một token có hình thức `aaa.bbb.ccc` không đương nhiên có chữ ký hợp lệ. Lấy bearer header làm bằng chứng cryptography mà không quan sát decoder/negative test là suy luận thiếu.

## 7. Mô hình Spring Security Resource Server qua filter thật

Trong Spring MVC Servlet stack, đường xử lý điển hình:

```mermaid
sequenceDiagram
    participant C as MockMvc / HTTP client
    participant F as SecurityFilterChain
    participant B as BearerTokenAuthenticationFilter
    participant P as JwtAuthenticationProvider
    participant D as JwtDecoder
    participant A as AuthorizationFilter
    participant H as Handler / Service
    C->>F: GET + Authorization: Bearer <JWT>
    F->>B: FilterChainProxy áp dụng chain tương ứng
    B->>P: BearerTokenAuthenticationToken
    P->>D: decode(raw token)
    D->>D: Verify JWS signature + time/iss/aud validators
    D-->>P: Validated Jwt hoặc lỗi
    P-->>B: JwtAuthenticationToken + GrantedAuthorities
    B->>A: SecurityContext có authentication
    A->>A: Check hasAuthority("SCOPE_orders:read")
    A->>H: Request được phép
    H-->>C: HTTP 200 + JSON
```

Một vài chi tiết quan trọng:

- `FilterChainProxy` chọn `SecurityFilterChain` phù hợp request. Nếu endpoint nằm ngoài mọi chain hoặc một chain khác match trước, các giả định phía dưới có thể không áp dụng.
- `BearerTokenAuthenticationFilter` lấy token từ request theo resolver được cấu hình.
- `JwtAuthenticationProvider` dùng `JwtDecoder` để giải mã và xác minh.
- `JwtAuthenticationConverter` mặc định có thể chuyển scope claim thành `SCOPE_...` authorities; custom claim/role mapping cần cấu hình riêng.
- Thất bại authentication đi qua entry point/exception handling của Spring Security; thiếu quyền sau authentication đi qua access denied handling.
- `AuthorizationFilter` thường áp dụng policy ở mức request; nếu bật method security, thêm kiểm tra `@PreAuthorize`/service ở tầng sâu hơn.

Test nên phân biệt **“filter chain đã chạy”** với **“mọi rule bảo mật production đã được nạp đúng”**. Full context MockMvc có khả năng cung cấp bằng chứng mạnh hơn MVC slice, nhưng profile/test configuration vẫn có thể thay đổi filter order, decoder hoặc request matcher.

### 7.1. Cấu hình SecurityFilterChain minh họa

Ví dụ cho REST API dùng **Bearer token trong Authorization header** và không dựa trên cookie session:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http)
            throws Exception {

        return http
                .csrf(AbstractHttpConfigurer::disable)
                .sessionManagement(s -> s.sessionCreationPolicy(
                        SessionCreationPolicy.STATELESS))
                .authorizeHttpRequests(a -> a
                        .requestMatchers(
                                HttpMethod.GET, "/api/orders/**")
                        .hasAuthority("SCOPE_orders:read")
                        .requestMatchers(
                                HttpMethod.POST, "/api/orders/**")
                        .hasAuthority("SCOPE_orders:write")
                        .anyRequest().denyAll())
                .oauth2ResourceServer(o ->
                        o.jwt(Customizer.withDefaults()))
                .build();
    }
}
```

Trong ví dụ này, `csrf` bị tắt **chỉ cho kịch bản stateless Bearer API không tự dùng cookie đăng nhập**. Nếu ứng dụng có cookie/session/browser flows hoặc các nguồn credential tự gửi theo cơ chế browser, **không tắt CSRF theo quán tính**; cần đánh giá chính sách CSRF thực và test nó. `anyRequest().denyAll()` khóa những route ngoài các GET/POST được khai báo, tránh vô tình mở endpoint khi route mới xuất hiện.

Với nhiều `SecurityFilterChain`, thứ tự `@Order` và `securityMatcher` quyết định chain áp dụng. Không được chỉ nhìn một bean rồi suy mọi request đều đi qua nó.

### 7.2. Endpoint chỉ để quan sát identity đã xác thực

```java
import java.util.Map;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderEndpoint {

    @GetMapping("/{orderId}")
    Map<String, String> getOrder(
            @PathVariable String orderId,
            Authentication authentication) {

        return Map.of(
                "orderId", orderId,
                "subject", authentication.getName());
    }
}
```

Endpoint cố ý đơn giản: trả subject để test quan sát principal. Trong ứng dụng thật, **không nên tùy tiện trả mọi claim nhạy cảm** ra response. Endpoint cũng chưa kiểm tra quyền sở hữu order; điều đó sẽ được đưa vào integration test riêng ở các mục sau.

### 7.3. Dependency cần thiết

Để chạy ví dụ Spring Boot Servlet JWT Resource Server, dự án cần các thành phần tương thích phiên bản:

- Spring MVC/web starter và Spring Boot Test/JUnit Jupiter.
- Spring Security, `spring-security-oauth2-resource-server` và `spring-security-oauth2-jose` (hoặc starter/module tương đương) để xử lý JWT/JWS.
- `spring-security-test` cho `@WithMockUser`, `jwt()` và request post-processors.
- Nimbus JOSE/JWT được cung cấp qua dependency quản lý của Spring Security để ký JWT test bằng RSA.
- Jackson nếu test/endpoint xử lý JSON.

Không dựa vào một phiên bản library được ghi nhớ khi codebase có phiên bản khác; chọn imports và test annotations theo Spring Boot/Spring Security thực tế. Các ví dụ ở đây dùng cấu trúc API Spring Security 6.x và JUnit Jupiter.

## 8. Tạo JWT test thật bằng khóa RSA chỉ dùng trong kiểm thử

Để kiểm chứng chữ ký mà không phụ thuộc Identity Provider thật, test có thể tự sinh một cặp khóa RSA tại runtime:

- **Private key test** dùng ký JWS bằng `NimbusJwtEncoder`.
- **Public key test** cung cấp cho `NimbusJwtDecoder` để verify chữ ký.
- Không commit khóa bí mật production, không copy token production vào fixture.
- Đặt một `kid` cố định cho key của fixture nếu cần thử key selection; với decoder trực tiếp dùng một RSA public key, bài test chưa kiểm chứng JWKS/key rotation.

Một JWT compact có ba phần mã hóa Base64URL, ngăn bởi dấu chấm:

```text
base64url(header).base64url(payload).base64url(signature)
```

**JWT có chữ ký JWS không phải dữ liệu được mã hóa bí mật.** Claims trong payload thường có thể đọc bằng cách Base64URL decode, vì vậy không đưa mật khẩu, secret hoặc PII không cần thiết vào JWT. Test JWT đúng nghĩa phải xác minh chữ ký và các validators thay vì chỉ decode payload thành JSON.

### 8.1. Tạo test-only key pair và JwtEncoder

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.NoSuchAlgorithmException;
import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;

import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.jwk.source.ImmutableJWKSet;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.NimbusJwtEncoder;

@TestConfiguration(proxyBeanMethods = false)
class LocalJwtTestConfig {

    static final String ISSUER = "https://issuer.example.test";
    static final String AUDIENCE = "orders-api";
    static final String KID = "local-it-rsa-key-1";

    private static final KeyPair KEYS = makeKeyPair();

    private static KeyPair makeKeyPair() {
        try {
            KeyPairGenerator generator =
                    KeyPairGenerator.getInstance("RSA");
            generator.initialize(2048);
            return generator.generateKeyPair();
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    @Bean
    JwtEncoder jwtEncoder() {
        RSAKey jwk = new RSAKey.Builder(
                (RSAPublicKey) KEYS.getPublic())
                .privateKey((RSAPrivateKey) KEYS.getPrivate())
                .keyID(KID)
                .build();

        return new NimbusJwtEncoder(
                new ImmutableJWKSet<>(new JWKSet(jwk))
        );
    }

    // JwtDecoder thật được bổ sung ở mục sau.
}
```

Đây là một `@TestConfiguration` dành **riêng cho test**. Trong ứng dụng thực, Resource Server thông thường chỉ cần public keys/JWKS để xác minh token, không được giữ private key của Identity Provider. Ở test, việc có cả hai khóa giúp chủ động tạo token hợp lệ và sai mà không gọi IdP.

### 8.2. JwtDecoder thật với issuer/audience và thời gian

Bổ sung vào `LocalJwtTestConfig` ở trên:

```java
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Bean
JwtDecoder jwtDecoder() {
    NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withPublicKey(
                    (RSAPublicKey) KEYS.getPublic())
                    .build();

    OAuth2TokenValidator<Jwt> issuerAndTimestamp =
            JwtValidators.createDefaultWithIssuer(ISSUER);

    OAuth2TokenValidator<Jwt> audience = jwt -> {
        if (jwt.getAudience().contains(AUDIENCE)) {
            return OAuth2TokenValidatorResult.success();
        }
        return OAuth2TokenValidatorResult.failure(
                new OAuth2Error(
                        "invalid_token",
                        "Unexpected audience",
                        null));
    };

    decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                    issuerAndTimestamp, audience));
    return decoder;
}
```

**Điểm cần hiểu:**

1. `NimbusJwtDecoder.withPublicKey(...)` kiểm tra JWS signature bằng RSA public key và thuật toán được cấu hình/hỗ trợ. Test tạo token bằng private key tương ứng.
2. `JwtValidators.createDefaultWithIssuer(...)` kết hợp các validator mặc định liên quan tới timestamp với issuer validator theo API Spring Security. Tại các phiên bản, tolerance về clock skew và chi tiết mặc định có thể khác; bài test expiry nên cách mốc hiện tại đủ xa để ổn định.
3. Audience **không được giả định tự kiểm tra chỉ vì token có `aud`**. Ví dụ thêm một `OAuth2TokenValidator<Jwt>` để yêu cầu audience của API.
4. Nếu API bắt buộc thêm `exp`, `nbf`, tenant, `client_id` hoặc token type, hãy có validator riêng cho **sự hiện diện/giá trị của claim**, không chỉ dựa trên việc một validator “kiểm tra khi claim tồn tại”.
5. Lỗi từ decoder phải được chuyển thành authentication failure; một JWT sai chữ ký hoặc issuer không được tự động nâng cấp thành principal hợp lệ.

Chúng ta **không mock `JwtDecoder`** ở ví dụ này. Nếu decoder bị thay bằng Mockito, phần logic xác minh token không còn nằm trong phạm vi tích hợp.

### 8.3. Ký một compact JWS có đủ claims

Trong test class, dùng `JwtEncoder` và helper:

```java
import java.time.Instant;
import java.util.List;

import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.JwsHeader;
import org.springframework.security.oauth2.jwt.JwtClaimsSet;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtEncoderParameters;

private String signedJwt(
        String subject,
        String scope,
        String issuer,
        List<String> audience,
        Instant issuedAt,
        Instant expiresAt) {

    JwtClaimsSet claims = JwtClaimsSet.builder()
            .issuer(issuer)
            .subject(subject)
            .audience(audience)
            .issuedAt(issuedAt)
            .expiresAt(expiresAt)
            .claim("scope", scope)
            .build();

    JwsHeader header = JwsHeader
            .with(SignatureAlgorithm.RS256)
            .keyId(LocalJwtTestConfig.KID)
            .build();

    return jwtEncoder.encode(
            JwtEncoderParameters.from(header, claims)
    ).getTokenValue();
}
```

Helper này **không tạo user giả lập trong SecurityContext**. Nó chỉ tạo một string JWS có chữ ký để bài test gửi qua HTTP header. Đó là điểm khác với `@WithMockUser` và `jwt()` request post-processor.

Thông thường token hợp lệ có thời gian:

```java
Instant now = Instant.now();
String token = signedJwt(
        "alice",
        "orders:read",
        LocalJwtTestConfig.ISSUER,
        List.of(LocalJwtTestConfig.AUDIENCE),
        now.minusSeconds(60),
        now.plusSeconds(600)
);
```

Nên dùng khoảng sống đủ rộng cho happy-path test thay vì token hết hạn trong 1–2 giây; môi trường CI có thể bị scheduling delay. Với expired token, dùng mốc hết hạn **xa trong quá khứ**, không đặt đúng sát ranh giới clock skew.

## 9. JUnit 5: phân biệt user giả và Bearer token thật trong cùng một harness

Một test harness Spring Boot/MockMvc nên nạp chính xác cấu hình bảo mật ở mục 7 và decoder test ở mục 8. Ví dụ dùng một `TestApplication` tối thiểu để giảm các dependency không thuộc phạm vi:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.security.oauth2.jwt.JwtEncoder;

import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.*;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.MOCK,
        classes = JwtBearerSecurityIT.TestApplication.class
)
@AutoConfigureMockMvc(addFilters = true)
class JwtBearerSecurityIT {

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @Import({
            ApiSecurityConfig.class,
            OrderEndpoint.class,
            LocalJwtTestConfig.class
    })
    static class TestApplication {
    }

    @Autowired MockMvc mvc;
    @Autowired JwtEncoder jwtEncoder;

    // Hàm signedJwt(...) ở mục 8.3 và các @Test bên dưới.
}
```

Các snippet ở các mục 7–9 được ghép thành một project test: `ApiSecurityConfig`, `OrderEndpoint`, `LocalJwtTestConfig` có thể được đặt ở package test phù hợp; helper `signedJwt(...)` là method của `JwtBearerSecurityIT`. Dùng các imports còn lại cho từng test. Đây là **harness minh họa**; khi áp dụng vào ứng dụng thực, ưu tiên nạp cấu hình bảo mật production và chỉ thay **key material/issuer/JWKS endpoint** bằng fixture an toàn.

### 9.1. Test A: user giả lập có quyền — chỉ chứng minh phân quyền

```java
import org.springframework.security.test.context.support.WithMockUser;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.jsonPath;

@Test
@WithMockUser(
        username = "alice",
        authorities = "SCOPE_orders:read"
)
void mockedIdentityCanAccessController()
        throws Exception {

    mvc.perform(get("/api/orders/ORD-42"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.orderId").value("ORD-42"))
            .andExpect(jsonPath("$.subject").value("alice"));
}
```

Không có `Authorization: Bearer` trong request này. Test chứng minh rằng policy cho phép principal có `SCOPE_orders:read` truy cập endpoint; nó không chứng minh bộ lọc Bearer hoặc decoder hoạt động. Đây là **test hợp lệ** cho logic sau khi đã có danh tính.

### 9.2. Test B: JWT post-processor cũng không xác minh chữ ký

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;

@Test
void syntheticJwtAuthenticationPassesAuthorization()
        throws Exception {

    mvc.perform(get("/api/orders/ORD-42")
                    .with(jwt()
                            .jwt(builder -> builder
                                    .subject("alice")
                                    .claim("scope", "orders:read"))
                            .authorities(
                                    new SimpleGrantedAuthority(
                                            "SCOPE_orders:read"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.subject").value("alice"));
}
```

Ở đây đối tượng `JwtAuthenticationToken` thử nghiệm được tạo trực tiếp bởi post-processor. Dù Spring Security filter chain có chạy, không có compact JWS nào buộc `JwtDecoder` phải giải chữ ký. Thậm chí `authorities(...)` đã được cấp trực tiếp, nên phép thử cũng không chứng minh mapping `scope`/`scp` của converter production.

### 9.3. Test C: JWT ký thật qua Authorization header — positive path

```java
import java.time.Instant;
import java.util.List;

@Test
void validSignedBearerTokenPassesThroughRealFilter()
        throws Exception {

    Instant now = Instant.now();
    String token = signedJwt(
            "alice",
            "orders:read",
            LocalJwtTestConfig.ISSUER,
            List.of(LocalJwtTestConfig.AUDIENCE),
            now.minusSeconds(60),
            now.plusSeconds(600)
    );

    mvc.perform(get("/api/orders/ORD-42")
                    .header(
                            HttpHeaders.AUTHORIZATION,
                            "Bearer " + token))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.orderId").value("ORD-42"))
            .andExpect(jsonPath("$.subject").value("alice"));
}
```

Trong test C:

1. JUnit ký JWT với private key của fixture.
2. Request chỉ mang **chuỗi token** trong `Authorization`; không gắn user giả lập.
3. Spring Security filter chain trích token từ header.
4. `JwtDecoder` dùng public key thật để verify signature và chạy validators.
5. JwtAuthenticationProvider/converter tạo Authentication/authorities từ claims.
6. Authorization rule kiểm tra `SCOPE_orders:read`; controller trả subject.

**Điều đã chứng minh:** luồng JWT local-key signature/claims/authorization hoạt động trong Spring Security Servlet filter chain của test context. **Điều chưa chứng minh:** remote JWKS discovery, TLS/IdP thật, token refresh, web server network và business ownership/database.

## 10. Negative tests: không thể chỉ kiểm tra JWT hợp lệ

Một security test chỉ có happy path `200` rất yếu: endpoint có thể đã bị mở public, hoặc decoder được mock để trả authentication cho mọi string. Các negative cases dưới đây giúp phát hiện cấu hình chấp nhận token không hợp lệ.

### 10.1. Không gửi Bearer token → 401

```java
@Test
void missingTokenReturns401() throws Exception {
    mvc.perform(get("/api/orders/ORD-42"))
            .andExpect(status().isUnauthorized());
}
```

Với REST Bearer Resource Server mặc định, response thường có `WWW-Authenticate: Bearer`; nếu contract yêu cầu challenge, có thể assert header:

```java
import static org.hamcrest.Matchers.containsString;

mvc.perform(get("/api/orders/ORD-42"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE,
                containsString("Bearer")));
```

Nếu test thiếu token trả `200`, kiểm tra endpoint matcher, số lượng security chains, filter registration và `permitAll`/`anonymous` rule trước khi nghi ngờ JWT crypto.

### 10.2. Token hợp lệ nhưng thiếu scope → 403

```java
@Test
void validTokenWithWrongScopeReturns403()
        throws Exception {

    Instant now = Instant.now();
    String token = signedJwt(
            "alice",
            "orders:write", // Không có orders:read
            LocalJwtTestConfig.ISSUER,
            List.of(LocalJwtTestConfig.AUDIENCE),
            now.minusSeconds(60),
            now.plusSeconds(600)
    );

    mvc.perform(get("/api/orders/ORD-42")
                    .header(HttpHeaders.AUTHORIZATION,
                            "Bearer " + token))
            .andExpect(status().isForbidden());
}
```

Đây là bài test **authorization failure**: token đã được xác minh thành công, nhưng không có `SCOPE_orders:read`. Nếu nhận `401`, xem issuer/audience/key/expiry trước vì có thể token chưa qua được authentication; nếu nhận `200`, xem rule matcher hoặc converter đã cấp authority ngoài ý muốn.

### 10.3. Token sai issuer → 401

```java
@Test
void wrongIssuerReturns401() throws Exception {
    Instant now = Instant.now();
    String token = signedJwt(
            "alice",
            "orders:read",
            "https://other-issuer.example.test",
            List.of(LocalJwtTestConfig.AUDIENCE),
            now.minusSeconds(60),
            now.plusSeconds(600)
    );

    mvc.perform(get("/api/orders/ORD-42")
                    .header(HttpHeaders.AUTHORIZATION,
                            "Bearer " + token))
            .andExpect(status().isUnauthorized());
}
```

Chữ ký RSA **vẫn hợp lệ** vì cùng private key test. Nhờ vậy, phép thử tách bạch: dù token đã ký đúng, issuer không đúng policy vẫn phải bị từ chối.

### 10.4. Token sai audience → 401

```java
@Test
void wrongAudienceReturns401() throws Exception {
    Instant now = Instant.now();
    String token = signedJwt(
            "alice",
            "orders:read",
            LocalJwtTestConfig.ISSUER,
            List.of("other-api"),
            now.minusSeconds(60),
            now.plusSeconds(600)
    );

    mvc.perform(get("/api/orders/ORD-42")
                    .header(HttpHeaders.AUTHORIZATION,
                            "Bearer " + token))
            .andExpect(status().isUnauthorized());
}
```

Audience là điểm hay bị bỏ sót: một JWT ký hợp lệ do cùng issuer phát cho **API khác** không nhất thiết được API hiện tại chấp nhận. Test này bảo vệ custom audience validator ở mục 8.2. Nếu bỏ validator ấy, happy path vẫn xanh nhưng negative test sẽ phát hiện token sai audience được tin cậy.

### 10.5. Token hết hạn → 401

```java
@Test
void expiredTokenReturns401() throws Exception {
    Instant now = Instant.now();
    String token = signedJwt(
            "alice",
            "orders:read",
            LocalJwtTestConfig.ISSUER,
            List.of(LocalJwtTestConfig.AUDIENCE),
            now.minusSeconds(10_800),  // issued 3 giờ trước
            now.minusSeconds(7_200)    // expired 2 giờ trước
    );

    mvc.perform(get("/api/orders/ORD-42")
                    .header(HttpHeaders.AUTHORIZATION,
                            "Bearer " + token))
            .andExpect(status().isUnauthorized());
}
```

Expire cách thời điểm test **hai giờ**, tránh lỗi flaky do clock skew vài chục giây. Đối với contract yêu cầu xử lý đúng ngay sát biên `exp`/`nbf`, nên dùng clock có thể điều khiển/validator riêng, không phụ thuộc lịch chạy của CI.

### 10.6. Token bị thay đổi chữ ký → 401

Một cách tạo JWS có chữ ký sai **mà vẫn giữ cấu trúc ba phần hợp lệ** là ký đúng trước, sau đó đảo một bit trong signature bytes:

```java
import java.util.Base64;

private String corruptSignature(String signedJwt) {
    String[] parts = signedJwt.split("\\.");
    if (parts.length != 3) {
        throw new IllegalArgumentException("Expected compact JWS");
    }

    byte[] signature = Base64.getUrlDecoder()
            .decode(parts[2]);
    signature[0] ^= 0x01;

    String brokenSignature = Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(signature);

    return parts[0] + "." + parts[1] + "." + brokenSignature;
}

@Test
void invalidSignatureReturns401() throws Exception {
    Instant now = Instant.now();
    String valid = signedJwt(
            "alice",
            "orders:read",
            LocalJwtTestConfig.ISSUER,
            List.of(LocalJwtTestConfig.AUDIENCE),
            now.minusSeconds(60),
            now.plusSeconds(600)
    );
    String tampered = corruptSignature(valid);

    mvc.perform(get("/api/orders/ORD-42")
                    .header(HttpHeaders.AUTHORIZATION,
                            "Bearer " + tampered))
            .andExpect(status().isUnauthorized());
}
```

Đây là bằng chứng trực tiếp cho việc **token không có chữ ký hợp lệ bị từ chối**, không chỉ là kiểm tra issuer hoặc scope. Đừng thử “sửa payload rồi giữ nguyên chữ ký” bằng chuỗi replace có thể không match JSON serialization thực; đảo một bit trong signature bytes là cách tạo fixture sai signature có chủ đích.

### 10.7. Token tương lai, thiếu claim bắt buộc, thuật toán không hỗ trợ

Khi policy có những yêu cầu này, bổ sung:

- `nbf` trong tương lai (xa hơn clock skew cho phép) → `401`.
- Token không có `exp` nếu policy **bắt buộc** expiry → `401` theo validator custom.
- Token có `aud` không đúng định dạng/nhiều audience → kiểm tra quy tắc thực.
- Token chứa role/scope claim trong format khác production → xác nhận converter không cấp quyền sai.
- JWS ký bằng khóa khác, `alg` không thuộc allowlist hoặc `kid` không có key phù hợp → `401`.
- `iss` trùng text nhưng URL/tenant không được tin cậy → `401` theo validator cấu hình.

Một số validation chỉ chạy nếu bạn **cấu hình** (ví dụ audience required, token type, tenant); không thể chỉ dựa vào tên `JwtDecoder` để cho rằng tất cả claim nghiệp vụ tự được kiểm tra.

## 11. Đọc kết quả 401 và 403 như một tín hiệu chẩn đoán

```mermaid
flowchart TD
    A["HTTP request tới endpoint bảo vệ"] --> B{"Có Bearer token?"}
    B -->|Không| U["401: thiếu credentials"]
    B -->|Có| C{"Filter có đọc được token?"}
    C -->|Không| E["401 hoặc custom entry point"]
    C -->|Có| D{"Signature/exp/iss/aud hợp lệ?"}
    D -->|Không| F["401: invalid_token"]
    D -->|Có| G["Authentication được tạo"]
    G --> H{"Có authority yêu cầu?"}
    H -->|Không| I["403: access_denied"]
    H -->|Có| J{"Ownership/tenant rule đúng?"}
    J -->|Không| K["403 hoặc 404 theo API contract"]
    J -->|Có| L["Controller/service xử lý"]
```

| Quan sát | Kiểm tra trước | Không nên làm |
| --- | --- | --- |
| Không token trả 200 | Matcher, `permitAll`, `addFilters=false`, filter chain order | Đổ lỗi cho JWT signature. |
| Token sai chữ ký trả 200 | Decoder mock, post-processor `jwt()`, filter bị bỏ qua | Coi test là đã bảo vệ JWT. |
| Token hợp lệ trả 401 | Public/private key không khớp, issuer/aud/time, header format | Tắt issuer/audience validation để test xanh. |
| Token hợp lệ sai scope trả 401 | Có thể authentication fail trước authorization | Đổi expected thành 401 mà chưa điều tra. |
| Token hợp lệ sai scope trả 200 | Matcher quá rộng, `permitAll`, authority converter cấp sai | Thêm authority giả trong test. |
| Token hợp lệ đúng scope trả 403 | `ROLE_`/`SCOPE_` nhầm, method security, ownership rule, CSRF với POST | Tắt tất cả filters. |
| Request tới route khác không bảo vệ | Nhiều `SecurityFilterChain`, thứ tự, route exclusions | Suy một test /api/orders áp dụng cho mọi endpoint. |

**Không nên assert toàn bộ message `WWW-Authenticate` ở mọi phiên bản** nếu hợp đồng không yêu cầu chính xác từng ký tự; error description có thể bị thay đổi bởi Spring Security config. Với security-critical API, nên assert status, loại challenge và những field công khai bắt buộc, tránh làm lộ chi tiết nội bộ của token validation.

## 12. Scope/role mapping: positive + negative test phải đi cùng nhau

Spring Security JWT converter mặc định thường lấy scope từ `scope` hoặc `scp` và thêm prefix `SCOPE_`. Những hệ IdP khác có thể để permissions trong:

```json
{
  "sub": "alice",
  "scope": "orders:read orders:write",
  "realm_access": {
    "roles": ["order-admin"]
  }
}
```

Đừng giả định Spring Security tự chuyển `realm_access.roles` thành `ROLE_order-admin` hoặc tự map roles từ claim proprietary khác. Nếu production có custom `JwtAuthenticationConverter`, phải test:

1. Token hợp lệ chỉ có `scope=orders:read` → GET được phép.
2. Token hợp lệ chỉ có `scope=orders:write` → GET bị `403`.
3. Token hợp lệ chứa roles nhưng không có scope → kết quả theo policy, không tự được cấp đọc.
4. Token có `scope` với khoảng trắng/nhiều giá trị → converter xử lý đúng.
5. Token đã ký hợp lệ nhưng thiếu claim bắt buộc → bị authentication failure hoặc authorization failure đúng nơi.
6. Token có tenant claim không thuộc nhóm được cho phép → không thể đọc dữ liệu tenant khác.

### 12.1. Vì sao test `jwt().authorities(...)` không bảo vệ converter?

`jwt().authorities(...)` cấp authorities cho test theo lựa chọn của người viết, **không cần decoder và converter production**. Nó phù hợp để tách authorization rule ra khỏi claim mapping. Để bảo vệ mapping thực, gửi token được ký với claim đúng/sai qua Bearer header và để filter/provider/converter xử lý.

### 12.2. `hasRole` khác `hasAuthority`

`hasRole("ADMIN")` thường tìm authority `ROLE_ADMIN`; `hasAuthority("SCOPE_orders:read")` tìm literal scope authority. Một API có thể dùng cả role và scope theo chính sách, nhưng phải đặt quy ước rõ và kiểm tra cả token conversion lẫn service rules. Không viết `@WithMockUser(roles="ADMIN")` rồi mặc nhiên tin rằng JWT thật của IdP sẽ có `ROLE_ADMIN` nếu chưa có mapping.

## 13. Các cách khiến filter thật vô tình không chạy

### 13.1. `@AutoConfigureMockMvc(addFilters = false)`

Ví dụ:

```java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = false)
class ControllerOnlyTest {
    // ...
}
```

Tùy chọn trên khiến servlet filters không được thêm vào MockMvc bởi auto-configuration. Nó có thể phù hợp nếu chủ ý kiểm tra **chỉ controller** và có bộ test bảo mật khác, nhưng **không phù hợp** để tuyên bố Spring Security đã chặn token giả.

Không sửa một test đang nhận `401`/`403` thành `200` bằng cách tắt filter rồi coi đó là bugfix. Hãy xem nguyên nhân authentication/authorization thật. Với test security, dùng `@AutoConfigureMockMvc` mặc định hoặc explicit `addFilters = true`.

### 13.2. `MockMvcBuilders.standaloneSetup` không tự nạp security context đầy đủ

Ví dụ:

```java
MockMvc mvc = MockMvcBuilders
        .standaloneSetup(new OrderEndpoint())
        .build();
```

Test này có thể kiểm tra mapping/controller nhưng không mặc nhiên có toàn bộ `SecurityFilterChain` production. Nếu cần test security qua Spring MVC context:

```java
MockMvc mvc = MockMvcBuilders
        .webAppContextSetup(webApplicationContext)
        .apply(springSecurity())
        .build();
```

`springSecurity()` là helper từ Spring Security Test và cần context có đúng `FilterChainProxy`. Chỉ gọi phương thức cấu hình này không chứng minh decoder thật nếu bean `JwtDecoder` vẫn là mock hoặc chain matcher sai.

### 13.3. `@WebMvcTest` chỉ nạp một MVC slice

`@WebMvcTest(OrderEndpoint.class)` thích hợp cho web-layer test, nhưng có thể không nạp service/decoder/configuration production đầy đủ. Nếu dùng:

```java
@WebMvcTest(OrderEndpoint.class)
class OrderEndpointSliceTest {

    @Autowired MockMvc mvc;
    @MockitoBean JwtDecoder jwtDecoder;
}
```

test có thể kiểm tra contract MVC/security ở mức web slice, nhưng decoder bị mock nên **không có xác minh chữ ký thật**. `@MockitoBean` là API bean override mới ở Spring Framework 6.2+; các phiên bản Spring Boot cũ từng dùng `@MockBean`. Chọn annotation theo phiên bản thực tế, không đổi để theo một snippet mà chưa kiểm tra dependencies.

Không nên ép `@WebMvcTest` trở thành bản sao full context bằng hàng chục mock bean rồi gọi đó là end-to-end authentication. Tách rõ test MVC/authorization hẹp với full filter/JWT verification test.

### 13.4. Nhiều `SecurityFilterChain` và request matchers

Khi ứng dụng có:

```text
/public/**       -> chain A: permitAll
/api/admin/**    -> chain B: admin access
/api/**          -> chain C: JWT resource server
```

thứ tự chain, `securityMatcher` và `requestMatchers` có thể làm request đi vào chain không mong muốn. Một token sai chữ ký có thể không bị kiểm tra nếu path rơi vào chain công khai. Nên viết **ma trận route**: các endpoint phải bảo vệ đều từ chối anonymous/invalid token, không chỉ một GET đại diện.

Tương tự, khi một custom filter chỉ áp dụng cho một servlet path, hãy test đúng URL và method của production; đừng chọn endpoint nằm ngoài security matcher rồi kết luận decoder bỏ lọt token.

### 13.5. Đừng vô tình gắn mock identity lên negative test

Không đặt `@WithMockUser` ở **cấp class** nếu các test bên dưới cần chứng minh “thiếu Bearer phải bị 401”, trừ khi chủ động reset context/anonymize theo cơ chế test. Một principal đã được test cung cấp có thể khiến kết quả khác với request chưa xác thực.

Nguyên tắc để tránh test xanh giả:

- Mỗi negative test về token bắt đầu với **security context chưa được gắn mock user**.
- Gửi duy nhất Bearer header cần kiểm tra.
- Đảm bảo filter chain được cài.
- Kiểm tra status và, nếu cần, Bearer challenge.
- Không dùng `jwt()`/`user()` cùng request đó khi mục tiêu là token validation.

## 14. JWKS thật qua mock HTTP server: từ key cố định đến key resolution

Ví dụ decoder ở mục 8 sử dụng một RSA public key test được cấp trực tiếp. Nó kiểm tra cryptographic signature/claims nhưng **không kiểm tra quá trình tải JWKS** từ một URL, chọn key theo `kid`, cache hoặc rotation.

Trong production, JWT Resource Server thường nhận public keys qua **JSON Web Key Set (JWKS)**. Token JWT chứa `kid` trong JWS header, decoder dùng `kid` và thuật toán được tin cậy để chọn verification key.

```mermaid
flowchart LR
    C["Bearer token (kid=key-1)"] --> D["NimbusJwtDecoder"]
    D --> J["HTTP GET mock JWKS endpoint"]
    J --> K["JWK Set: RSA public keys"]
    K --> D
    D --> V["Verify signature + issuer/audience/exp"]
    V --> A["JwtAuthenticationToken"]
```

### 14.1. Tạo JWKS chỉ chứa public key

Với cùng RSA key material test:

```java
RSAKey jwkWithPrivateKey = new RSAKey.Builder(publicKey)
        .privateKey(privateKey)
        .keyID("local-it-rsa-key-1")
        .build();

String publicJwks = new JWKSet(
        jwkWithPrivateKey.toPublicJWK()
).toString();
```

**Chỉ đưa public JWK vào HTTP JWKS response.** Đừng vô tình serialize private JWK lên endpoint thử nghiệm; kiểm tra response thực không chứa `d`, `p`, `q` hay các thông số RSA private key.

### 14.2. Stub JWKS URL và dùng decoder thực fetch qua HTTP

Ví dụ riêng với MockWebServer:

```java
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .addHeader("Content-Type", "application/json")
        .setBody(publicJwks));

String jwkSetUri =
        server.url("/oauth2/jwks").toString();

NimbusJwtDecoder decoder = NimbusJwtDecoder
        .withJwkSetUri(jwkSetUri)
        .build();

decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(
                JwtValidators.createDefaultWithIssuer(
                        "https://issuer.example.test"),
                audienceValidator));

Jwt jwt = decoder.decode(validSignedJwt);
assertThat(jwt.getSubject()).isEqualTo("alice");

RecordedRequest jwksRequest =
        server.takeRequest(3, TimeUnit.SECONDS);
assertThat(jwksRequest).isNotNull();
assertThat(jwksRequest.getMethod()).isEqualTo("GET");
assertThat(jwksRequest.getRequestUrl().encodedPath())
        .isEqualTo("/oauth2/jwks");
```

Đoạn này là **minh họa riêng**, giả định đã chuẩn bị `server`, `publicJwks`, `audienceValidator`, `validSignedJwt` và các imports tương ứng. Một test end-to-end filter/JWKS có thể thay decoder bean test ở mục 8 bằng implementation này rồi gửi `Authorization` header qua MockMvc.

**Phạm vi được tăng thêm:** ngoài việc verify signature/claims, decoder thực đã fetch public keys từ HTTP JWKS endpoint giả lập. **Chưa chứng minh:** TLS của IdP production, OIDC discovery, sự sẵn sàng của provider thật, refresh token, hoặc key rotation trong điều kiện cache của deployment.

### 14.3. `issuer-uri` và `jwk-set-uri` không đồng nghĩa

Một Resource Server có thể:

- Dùng `issuer-uri` để thực hiện discovery qua metadata endpoint và xác lập chính sách issuer.
- Dùng `jwk-set-uri` trực tiếp để tải JWKS, không cần discovery ở startup.
- Kết hợp cấu hình và validators issuer/audience theo khả năng/phiên bản framework.

Nếu test dựng decoder bằng `withJwkSetUri`, nó **không tự chứng minh discovery từ `issuer-uri`**. Muốn kiểm tra discovery, cần stub/IdP cung cấp metadata hợp lệ và cấu hình app theo đường discovery thật. Token signed bằng test key không đòi một internet request tới IdP nếu public key đã được inject trực tiếp.

### 14.4. Key rotation và `kid`

Một JWKS có thể chứa nhiều RSA public keys với các `kid` khác nhau. Khi IdP thay key:

1. Token cũ được ký bởi key A còn hợp lệ đến khi hết hạn theo policy.
2. Token mới có `kid` B và dùng private key B.
3. JWKS công bố A/B trong khoảng chuyển tiếp nếu cần.
4. Resource Server phải refresh/cache keys theo hành vi thư viện và cấu hình.

Kiểm thử rotation cần quản lý decoder cache và thứ tự JWKS responses; đừng giả định một request JWT luôn kéo JWKS lần nữa. Một test unit có hai local public keys nhưng không fetch JWKS không bảo vệ network/cache refresh. Với rotation khó tái hiện, tách test cho `kid` unknown, decoder cache, refresh behavior và provider contract theo rủi ro.

## 15. Session login, Basic Auth và opaque token: nguyên tắc tương tự

Tiêu đề bài nói **user giả lập với token qua bộ lọc**, nhưng nguyên tắc “principal giả không chứng minh credential được verify” còn áp dụng cho những cơ chế khác.

| Cơ chế | Đường giả lập thuận tiện | Đường kiểm chứng credential thật hơn |
| --- | --- | --- |
| Session/form login | `@WithMockUser`, `user()` | Gửi form login thực, chạy authentication manager, kiểm tra cookie/session và CSRF theo policy. |
| HTTP Basic | `@WithMockUser` | Gửi `Authorization: Basic ...`, để BasicAuthenticationFilter và AuthenticationProvider/PasswordEncoder xử lý. |
| JWT Bearer | `jwt()` post-processor | Gửi compact JWS qua Bearer header, decoder/validators thật. |
| Opaque bearer token | `opaqueToken()` post-processor | Gửi token qua Bearer header, real `OpaqueTokenIntrospector`/HTTP introspection theo cấu hình. |
| OAuth2 login/OIDC | Mock OAuth2 login user/context | Redirect/authorization-code/token exchange và ID token validation qua IdP test/sandbox. |

### 15.1. Opaque token không được xác minh bằng JwtDecoder

Một opaque access token thường không có ba phần JWS để giải mã offline. Resource Server có thể gọi OAuth2 introspection endpoint để xác định token active, scopes và metadata. Nếu test dùng `opaqueToken()` để tạo một `BearerTokenAuthentication` giả lập, nó không chứng minh HTTP introspection thật đã xảy ra.

Khi cần kiểm chứng opaque token integration, dùng provider/introspection stub server HTTP, real introspector và các test:

- Token active, đúng scope → được chấp nhận.
- Token inactive/revoked → `401`.
- Introspection endpoint trả lỗi/network timeout → xử lý theo policy.
- Scope thiếu → `403`.
- Client authentication tới introspection endpoint đúng, không log secret.

Không đem kiểm thử JWT signature để thay cho opaque-token introspection: hai mô hình xác thực token là khác nhau.

### 15.2. `@WithMockUser` không kiểm tra mật khẩu

Với Basic hoặc form login, `@WithMockUser(username="alice")` không thử `PasswordEncoder`, user lookup, MFA, session fixation protection hoặc account lockout. Nó vẫn rất hữu ích để kiểm tra **các quyền sau login**, nhưng login/authentication flow phải có test riêng nếu thuộc phạm vi.

## 16. Spring WebFlux không dùng cùng Servlet filter chain

Trong WebFlux reactive stack, Spring Security sử dụng `SecurityWebFilterChain` và các web filters reactive, cùng `ReactiveJwtDecoder`; nó **không** dùng trực tiếp `BearerTokenAuthenticationFilter` của Servlet MVC.

Spring Security Test cung cấp:

```java
webTestClient
        .mutateWith(mockJwt()
                .jwt(jwt -> jwt.subject("alice")
                        .claim("scope", "orders:read")))
        .get()
        .uri("/api/orders/ORD-42")
        .exchange()
        .expectStatus().isOk();
```

`mockJwt()` là post-processor tạo authentication **giả lập** trong reactive test. Nó giúp kiểm tra authorization/handler, không verify compact JWS qua real `ReactiveJwtDecoder`.

Muốn kiểm tra token thật ở WebFlux:

- Cấu hình `SecurityWebFilterChain` và `ReactiveJwtDecoder` thật với public key/JWKS/validators test.
- Gửi `Authorization: Bearer <signed JWT>` bằng `WebTestClient` thay vì `mockJwt()`.
- Kiểm tra valid signature, issuer/audience/expiry và scope như các case `200`/`401`/`403`.
- Nếu cần HTTP socket thực, dùng `WebTestClient.bindToServer()` tới ứng dụng `RANDOM_PORT`; với mock-bound client phải xác định rõ phạm vi không có network.

Đừng copy một test `@AutoConfigureMockMvc` Servlet sang WebFlux rồi tuyên bố đã kiểm tra Reactive Security chain. Framework có auth conversion/lifecycle khác nhau; các test cần phù hợp stack thật của ứng dụng.

## 17. Bảo vệ quyền trên tài nguyên thực, không dừng ở scope

Một token hợp lệ với `orders:read` **không có nghĩa người dùng được xem mọi đơn hàng**.

Giả sử PostgreSQL lưu:

```text
Order ID  | Tenant | Owner
----------|--------|------
ORD-001   | T-A    | alice
ORD-002   | T-A    | bob
ORD-003   | T-B    | carol
```

Một JWT signed hợp lệ cho Alice:

```json
{
  "iss": "https://issuer.example.test",
  "sub": "alice",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "tenant": "T-A"
}
```

có thể vượt qua endpoint-level `hasAuthority("SCOPE_orders:read")`, nhưng service/repository còn phải kiểm tra quyền sở hữu/tenant. **Truy cập cùng scope không tương đương với có quyền với mọi ID.**

### 17.1. Ma trận test quyền trên dữ liệu

| Token | Resource | Kết quả kỳ vọng | Điều bảo vệ |
| --- | --- | --- | --- |
| Alice, tenant A, scope read | ORD-001 của Alice | HTTP `200` | Happy path. |
| Alice, tenant A, scope read | ORD-002 của Bob | `403`/`404` theo policy | Object-level authorization. |
| Alice, tenant A, scope read | ORD-003 của tenant B | `403`/`404` theo policy | Tenant isolation. |
| Alice, tenant A, không có scope read | ORD-001 | `403` | Endpoint-level scope. |
| Token sai chữ ký nhưng claim sub/tenant “đúng” | Bất kỳ order | `401` | Không tin claims chưa được verify. |
| Anonymous | Bất kỳ order bảo vệ | `401` | Không cho truy cập thiếu credentials. |

**Cần chú ý:** ví dụ controller `OrderEndpoint` ở mục 7 chỉ trả order ID và principal, không truy vấn DB hay kiểm tra ownership. Nó phù hợp để cô lập **filter + JWT validation**, nhưng **không phải implementation mẫu hoàn chỉnh để bảo vệ dữ liệu order production**. Khi làm bài thật, phải bổ sung service/repository kiểm tra quyền dựa trên principal đã xác thực và dữ liệu thật.

### 17.2. Integration test với PostgreSQL Testcontainers

Để chứng minh object-level access control:

1. Dùng `@SpringBootTest + @AutoConfigureMockMvc` với security chain và decoder thật.
2. Dùng PostgreSQL Testcontainers tạo schema/migration thực và fixture ba đơn hàng ở các tenant/owner khác nhau.
3. Ký JWT test cho Alice với tenant A, scope `orders:read`.
4. Gửi Bearer header tới API thật cho từng order.
5. Assert Alice đọc được ORD-001, **không đọc được ORD-002/ORD-003** (cùng contract 403 hay 404).
6. Đảm bảo response không vô tình chứa thông tin của Bob/tenant B và không có side effect không được phép.

Ví dụ truy vấn repository có scoping rõ:

```java
Optional<PurchaseOrder> findByIdAndTenantIdAndOwnerId(
        UUID id, String tenantId, String ownerId);
```

Đây là method Spring Data JPA minh họa, giả định entity có các property `tenantId`/`ownerId` phù hợp. Không nên chỉ dùng `repository.findById(id)` rồi trả order nếu scope đúng mà quên kiểm tra tenant/owner. Trong hệ thống có rule cho phép admin xem chéo owner, hãy mô hình hóa policy đó rõ và test cả quyền được phép lẫn không được phép.

### 17.3. Không dùng transaction test che kết quả

Với service ghi audit/outbox khi truy cập hoặc thay đổi order, lưu ý `@Transactional` trên test MockMvc có thể làm service tham gia test-managed transaction. Assertion query dữ liệu có thể đọc giá trị **chưa commit**, và rollback cuối test không chứng minh nghiệp vụ đã commit bền vững.

Khi mục tiêu là security filter JWT, không cần DB. Khi mục tiêu là unauthorized user **không được tạo tác dụng phụ**, phải quan sát database/broker đúng transaction boundary; dùng unique fixture IDs và tránh mock đi repository nếu ranh giới dữ liệu là điều cần chứng minh.

### 17.4. Method security và self-invocation

Nếu ứng dụng dùng `@EnableMethodSecurity`/`@PreAuthorize`, cần chạy service qua Spring proxy thật để security advice có cơ hội hoạt động. Việc tự `new Service()` hoặc self-invocation trong cùng class có thể bỏ qua proxy advice trong một số thiết kế.

Do đó, `@WithMockUser` trong unit test method trực tiếp chưa chắc bảo vệ policy của proxy production. Khi muốn chứng minh method security được áp dụng, hãy gọi bean Spring từ bên ngoài proxy, dùng principal/token phù hợp và có negative tests.

## 18. MockMvc filter thật vẫn khác test HTTP socket thật

Một test `@SpringBootTest(MOCK) + @AutoConfigureMockMvc` chạy Spring Security filter chain, nhưng không mở cổng HTTP real. Nếu cần kiểm chứng embedded server, cookie, HTTP parser, session, proxy header hoặc network/TLS behavior, hãy chạy:

```java
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class RealHttpJwtIT {

    @LocalServerPort int port;

    @Autowired TestRestTemplate http;

    @Test
    void bearerHeaderTravelsOverHttpSocket() {
        String token = signedTestToken();

        HttpHeaders headers = new HttpHeaders();
        headers.setBearerAuth(token);

        ResponseEntity<String> response = http.exchange(
                "http://localhost:" + port + "/api/orders/ORD-42",
                HttpMethod.GET,
                new HttpEntity<>(headers),
                String.class
        );

        assertThat(response.getStatusCode().value()).isEqualTo(200);
    }
}
```

Ví dụ giả định `signedTestToken()`, decoder/test keys và Spring Security configuration được cấp vào real HTTP test context, `TestRestTemplate` được cấu hình đúng theo Spring Boot version, đồng thời có imports cho `HttpHeaders`, `HttpMethod`, `HttpEntity`, `ResponseEntity` và `LocalServerPort`. `RANDOM_PORT` phát request qua socket tới embedded server cục bộ; **chưa kiểm chứng** HTTPS/TLS, ingress, load balancer hoặc live IdP.

Với security policy có phụ thuộc forwarded headers hoặc proxy authentication, cần test thêm ở environment mô phỏng proxy tương ứng. Không tự suy token local hợp lệ qua HTTP plaintext là bằng chứng an toàn kênh HTTPS production.

## 19. Fixture và độ ổn định CI cho token validation

### 19.1. Sinh khóa RSA ở test, không dùng private key production

Một bộ test tốt:

- Sinh RSA key pair test ở runtime hoặc quản lý test key không nhạy cảm theo chính sách dự án.
- Giữ cùng key pair cho encoder/decoder trong **cùng test context**; không tạo lại key ngẫu nhiên giữa lúc ký và decode.
- Dùng `kid`/issuer/audience cố định trong test, tránh phụ thuộc external JWKS server khi không cần.
- Không ghi compact JWT nguyên văn hoặc private key vào test log/artifact; token có thể chứa claims nhạy cảm dù được tạo để thử.
- Không cấu hình decoder bỏ qua signature verification để làm test xanh.

### 19.2. Giảm flaky ở thời gian `exp`/`nbf`

Không tạo JWT hết hạn sau 1 giây rồi hy vọng JUnit/CI chạy đủ nhanh. Sử dụng khoảng rộng:

| Case | Fixture gợi ý | Lý do |
| --- | --- | --- |
| Valid token | `iat` trước hiện tại 1 phút, `exp` sau 10 phút | Có biên an toàn cho CI. |
| Expired token | `iat` 3 giờ trước, `exp` 2 giờ trước | Không phụ thuộc clock skew vài chục giây. |
| Not-before future | `nbf` 2 giờ sau, `exp` 4 giờ sau | Tách lỗi chưa có hiệu lực khỏi expiry. |
| Wrong issuer | Vẫn ký đúng và không hết hạn | Xác nhận chỉ issuer validator từ chối. |
| Wrong audience | Vẫn ký đúng và không hết hạn | Xác nhận audience validator từ chối. |
| Wrong signature | Chỉ sửa signature bytes | Phân biệt crypto failure khỏi lỗi claims. |

Nếu cần kiểm tra biên chính xác một giây, dùng validator hỗ trợ `Clock` được inject hoặc clock source có thể điều khiển; tránh dựa vào thời gian máy CI, nhất là khi nhiều runner timezone/clock configuration khác nhau.

### 19.3. Không tái sử dụng principal giữa các test

Spring Security Test có test execution listeners quản lý security context theo lifecycle, nhưng việc tự đặt `SecurityContextHolder` rồi quên clear có thể làm contamination, đặc biệt với test chạy cùng thread. Không chia sẻ mutable `SecurityContext` hoặc test user toàn cục. Nếu tự thao tác context, dọn đúng ở `@AfterEach`/cơ chế framework; với negative JWT tests, không dùng class-level `@WithMockUser`.

### 19.4. Không cần Docker cho phép thử chữ ký đơn thuần

Kiểm tra local RSA JWT/issuer/audience/scope với MockMvc **không cần Testcontainers**. Khi thực sự kiểm chứng PostgreSQL ownership/tenant isolation, Kafka audit/outbox hoặc một Identity Provider container theo nhu cầu, mới khởi động dependency tương ứng và viết assertion **tại ranh giới đó**.

Không thêm broker hoặc DB vào mọi bài test 401 để “tăng độ tích hợp”; điều đó thường làm CI chậm và nhiều failure points hơn mà không giúp chứng minh decoder xác minh token.

### 19.5. Bảo vệ thông tin trong logs

Khi login/token test fail, chỉ log:

- Test name, route/method, expected/actual status.
- Error category: missing bearer, invalid signature, expired, wrong issuer/audience, missing authority.
- Spring Security configuration/profile được sử dụng (không chứa secret).
- JWT header `alg`/`kid` nếu là fixture vô hại và cần chẩn đoán; không lưu toàn bộ token.
- Correlation ID của request, không in claims chứa PII tùy tiện.

Nếu lưu request journal của mock IdP/JWKS, phải che tokens, credentials/client secret, session cookies và dữ liệu người dùng; đặt retention/artifact access phù hợp.

## 20. Chẩn đoán thất bại theo đúng lớp bảo mật

Một integration test security đỏ cần được phân loại đúng: **request matcher**, **filter chain**, **token decoder**, **claim validator**, **authority mapping** hay **resource authorization**?

| Triệu chứng | Nơi xem đầu tiên | Dấu hiệu và cách điều tra |
| --- | --- | --- |
| Anonymous được `200` | Endpoint có được bảo vệ không? | Kiểm tra `anyRequest`, `requestMatchers`, `securityMatcher`, `@Order` và `addFilters`. |
| `@WithMockUser` xanh nhưng Bearer JWT thật `401` | Decoder/signature/issuer/audience/time | Mock user đã bỏ qua credential validation; xem root cause và token fixture. |
| `jwt()` post-processor xanh nhưng Bearer JWT thật `403` | JwtAuthenticationConverter | Scope claim có được map thành `SCOPE_orders:read` không? Post-processor có cấp authority thủ công không? |
| Token sai chữ ký vẫn `200` | Decoder có thực không? | Kiểm tra `@MockitoBean JwtDecoder`, request post-processor, chain filter và negative test. |
| Token đúng chữ ký, sai issuer vẫn `200` | Issuer validator | `JwtValidators.createDefaultWithIssuer`/custom validator đã gắn vào decoder thực chưa? |
| Token đúng chữ ký, sai audience vẫn `200` | Audience validator | Không mặc định audience được kiểm tra; thêm validator nếu API yêu cầu. |
| Token hết hạn vẫn `200` | Time validator/clock | Expirations có được kiểm tra không? Token có `exp` đúng kiểu? Fixture có đang bị context giả lập bypass? |
| Token hợp lệ nhận `401` | Key ID, public key, token format, issuer, audience | Kiểm tra key pair cùng bộ, RS256, `kid`, timestamps, header Bearer; không tắt validator. |
| Token hợp lệ nhận `403` | Authorization rule | Có `SCOPE_`/`ROLE_` đúng không? Có method security, owner/tenant rule, CSRF? |
| JWT qua JWKS test không fetch key | Decoder có cache? Test mới có thật dùng jwk-set-uri? | Decoder với public key trực tiếp không fetch; JWKS cache có thể khiến số request khác. |
| JWT qua localhost pass, sandbox fail | IdP live config khác fixture | So issuer, audience, algorithm allowlist, JWKS rotation, claims và network/TLS. |
| Chỉ CI fail lúc hết hạn | Clock/skew hoặc token validity quá ngắn | Dùng expiry cách hiện tại đủ xa, ghi clock source/versions. |
| User Alice đọc được order Bob | Object-level authorization/DB query | Kiểm tra owner/tenant filter và dữ liệu đối chứng; scope đúng **chưa đủ**. |

### 20.1. Quy trình 7 bước khi JWT test nhận status lạ

1. **Kiểm tra request:** method/path/header `Authorization` có đúng không; có đang dùng `@WithMockUser` hay `jwt()` ở negative test không?
2. **Kiểm tra filter chain:** `@AutoConfigureMockMvc(addFilters = true)`, chain match endpoint, không có `permitAll` vô tình.
3. **Kiểm tra decoder bean:** real `NimbusJwtDecoder` hay Mockito? Decoder đã có public key/JWK URL thật của test chưa?
4. **Kiểm tra signature/algorithm:** key pair và `kid`, RS256, malformed compact JWS và chữ ký bị sửa.
5. **Kiểm tra validators:** `exp`, `nbf`, `iss`, `aud`, required claims và clock skew.
6. **Kiểm tra authority conversion:** `scope`/`scp`/custom claims có map thành đúng `GrantedAuthority`?
7. **Kiểm tra authorization tầng sâu:** method security, owner/tenant scope, transaction/data source và response policy.

Chỉ sau khi phân loại đúng mới sửa implementation hoặc kỳ vọng test. Không đổi `403` thành `200` bằng cách vô hiệu hóa CSRF/filter, và không đổi `401` thành `403` để test xanh nếu token chưa được xác minh.

### 20.2. Chỉ bật log bảo mật có kiểm soát

Khi điều tra có thể tăng log một số category Spring Security trong môi trường local/test:

```properties
logging.level.org.springframework.security=DEBUG
```

Không bật trace sâu hoặc in raw request headers trong CI dùng dữ liệu nhạy cảm nếu chưa có redaction. Log “token expired” hoặc “signature invalid” đủ để phân loại, không cần xuất toàn bộ bearer token. Với resource server, thông điệp lỗi từ security framework có thể cố ý không tiết lộ chi tiết cho client; lưu nguyên nhân ở test log **đã kiểm soát**, không mở rộng error body công khai chỉ để dễ debug.

## 21. Anti-pattern tạo cảm giác an toàn giả

1. **Dùng `@WithMockUser` rồi tuyên bố đã test JWT.** Không có token bytes hay signature verification.
2. **Dùng `jwt()` rồi hiểu là `JwtDecoder` đã chạy.** Post-processor đưa synthetic authentication vào context.
3. **Gửi Bearer header nhưng `@MockitoBean JwtDecoder` trả `Jwt` bất kỳ.** Chỉ kiểm tra một phần wiring, không phải crypto.
4. **Tắt filters bằng `addFilters=false`.** Token hỏng có thể không bị xử lý bởi đường auth thật.
5. **Chỉ test token hợp lệ 200.** Nếu endpoint vô tình `permitAll`, happy path vẫn xanh.
6. **Không test sai signature, expired, issuer và audience.** Không biết validator bị thiếu hoặc vô hiệu hóa.
7. **Tạo authority thủ công và cho rằng mapping scope đã đúng.** `jwt().authorities(...)` có thể che lỗi converter.
8. **Đồng nhất `ROLE_ADMIN` với `SCOPE_orders:read`.** Prefix và claim semantics khác nhau.
9. **Cho mọi user có `orders:read` được truy cập mọi order.** Bỏ sót owner/tenant isolation.
10. **Đặt `@WithMockUser` ở cấp class của negative token suite.** Test “không credential” không còn sạch.
11. **Dùng private key production trong JUnit/CI.** Không cần thiết và có nguy cơ lộ khóa quan trọng.
12. **Gắn token có thời hạn vài giây vào fixture rồi chạy trên CI chia sẻ tài nguyên.** Test flaky vì clock/scheduling.
13. **Bỏ qua JWKS/cache/rotation nhưng nói đã test toàn bộ IdP.** Decoder local public key chỉ có phạm vi hẹp.
14. **Dùng test của Servlet BearerTokenAuthenticationFilter cho WebFlux.** Hai security filter stacks khác nhau.
15. **Sử dụng HTTPS trong tên issuer rồi kết luận test đã dùng TLS thật.** Chuỗi `iss` là claim, không phải một kết nối mạng.
16. **Bật debug logging in bearer token/PII vào artifact CI.** Làm lộ dữ liệu bảo mật.
17. **Mock repository trong test được gọi là authorization/data-isolation integration.** Không có bằng chứng câu query scoping chạy trên DB thật.
18. **Đánh đồng `flush`/data hiện ra trong test transaction với commit thật.** Khi cần quan sát trạng thái DB sau transaction, phải kiểm tra ranh giới đúng.

## 22. Bài tập tình huống có định hướng lời giải

### Tình huống A — `@WithMockUser` xanh, token bị sửa vẫn được chấp nhận

Nhóm có:

```java
@WithMockUser(authorities = "SCOPE_orders:read")
@Test
void readsOrder() {
    // Expect 200
}
```

Trong production, hệ thống vô tình được cấu hình bỏ qua JWT signature nhưng unit test vẫn xanh.

**Câu hỏi:** bài test có sai không? Cần bổ sung gì?

**Định hướng:** test ban đầu vẫn đúng với mục tiêu “user có authority được phép xem order”. Tuy nhiên, nó không bảo vệ token validation. Bổ sung full filter test với Bearer JWT hợp lệ và test sai signature/expired/wrong issuer/audience đều nhận 401. Không xóa test mock user; **đổi tên và phân tầng bằng chứng** cho chính xác.

### Tình huống B — Token hợp lệ nhận 403 dù `@WithMockUser(roles="ADMIN")` pass

Spring Security rule:

```java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
.hasAuthority("SCOPE_orders:read")
```

Test mock user dùng:

```java
@WithMockUser(roles = "ADMIN")
```

**Câu hỏi:** `ROLE_ADMIN` có tương đương `SCOPE_orders:read` không?

**Định hướng:** không tự tương đương. Dùng `@WithMockUser(authorities="SCOPE_orders:read")` nếu muốn test scope rule; với JWT thật, kiểm tra converter từ `scope/orders:read`. Nếu business yêu cầu ADMIN luôn có quyền đọc, cần mô tả điều đó **trong chính sách** và test cả quyền admin không token giả.

### Tình huống C — JWT có chữ ký đúng nhưng dành cho API khác

JWT:

```json
{
  "iss": "https://issuer.example.test",
  "aud": ["billing-api"],
  "sub": "alice",
  "scope": "orders:read"
}
```

Đội ngũ cho rằng issuer/chữ ký đúng thì được phép xem orders.

**Định hướng:** audience xác định token được phát cho tài nguyên nào. API orders yêu cầu `aud` chứa `orders-api`; thêm validator và test token đúng chữ ký, đúng scope nhưng sai audience trả 401. Đừng trộn audience validation với role mapping.

### Tình huống D — Token hết hạn vẫn được test `jwt()` chấp nhận

Test tạo synthetic `Jwt` có `exp` quá khứ rồi dùng request post-processor `jwt()`, kết quả vẫn 200.

**Câu hỏi:** phải sửa test hay sửa JwtDecoder?

**Định hướng:** `jwt()` đã tạo authentication trực tiếp; không gọi decoder. Muốn chứng minh expiration validation, ký compact JWS với `exp` xa quá khứ, gửi `Authorization: Bearer ...` qua filter và assert 401. Duy trì `jwt()` cho những test chỉ cần mô phỏng principal.

### Tình huống E — Nhận 200 sau khi `@AutoConfigureMockMvc(addFilters=false)`

Ban đầu JWT sai chữ ký trả 401. Người sửa test đặt `addFilters=false`, sau đó thấy controller trả 200 trong một số case đã có mock security context.

**Định hướng:** không phải bugfix, mà đã bỏ đường bảo mật muốn kiểm tra. Bật filters và điều tra public key, token fixture, decoder/validators. Nếu cần controller-only test, tách class/nhóm riêng và không gọi nó là JWT verification integration test.

### Tình huống F — Real JwtDecoder pass nhưng JWKS key rotation fail

Unit/integration test dùng `NimbusJwtDecoder.withPublicKey(publicKeyA)`; production tải JWKS chứa key A/B, nhưng token mới `kid=B` bị từ chối.

**Định hướng:** local key decoder chưa kiểm chứng JWKS retrieval/cache/`kid`. Dựng local JWKS server trả public JWK A/B, cấu hình decoder bằng `withJwkSetUri` và test token B. Kiểm tra refresh cache behavior theo phiên bản framework; cuối cùng có provider contract/sandbox test nếu rotation có rủi ro cao.

### Tình huống G — Alice có scope read nhưng xem được order của Bob

JWT Alice ký thật hợp lệ, endpoint `hasAuthority("SCOPE_orders:read")`, service gọi `repository.findById(id)` mà không xét owner.

**Định hướng:** xác thực/scope-level authorization thành công **không đủ** cho object-level authorization. Dùng PostgreSQL Testcontainers với order của nhiều owner/tenant, test Bearer JWT Alice đọc order của Bob/tenant B phải 403 hoặc 404 theo policy. Sửa query/service bảo đảm scoping, không chỉ thêm role.

### Tình huống H — Test fail ngẫu nhiên chỉ trên CI

Token hợp lệ được phát với `exp=now+1s`; RSA key pair cũng được tạo lại ở hai chỗ riêng khiến một số suite ghép nhầm encoder và decoder.

**Định hướng:** quản lý test key pair thống nhất theo context, tạo JWT có expiry đủ xa, negative expired case dùng mốc xa trong quá khứ. Khi fail, phân biệt sai signature với expired qua exception category, không in nguyên JWT vào CI log.

### Tình huống I — JWT 401 bị hiểu nhầm là thiếu quyền

Một JWT có claim `scope=orders:read` nhưng `iss` sai. Developer sửa authorization rule để mở quyền thay vì sửa issuer.

**Định hướng:** `401` có nghĩa credential chưa được chấp nhận trong policy mẫu, nên chưa đến bước thiếu authority. Chỉ khi JWT được verify và `SCOPE_orders:read` không có thì mới thường nhận `403`. Thử từng điều kiện âm tính độc lập để biết đúng tầng.

### Bài thực hành tổng hợp: thiết kế một ma trận bằng chứng

Với API `GET /api/orders/{id}` và `POST /api/orders`:

1. **Mock identity tests:** dùng `@WithMockUser` để bảo vệ quyền GET/POST với authorities đúng/sai. Đặt tên test thể hiện đây là authorization với identity giả lập.
2. **JWT post-processor tests:** dùng `jwt()` để thử handler đọc claim `sub` và custom principal fields mà **không** yêu cầu chữ ký.
3. **Bearer JWT cryptographic tests:** sinh RSA test key pair, cấu hình real `NimbusJwtDecoder`; ký token đúng và gửi header. Assert valid GET 200, missing token 401, wrong scope 403, wrong issuer/audience/expired/tampered signature 401.
4. **JWT mapping tests:** dùng JWT claim `scope=orders:read` và custom scopes/roles, kiểm tra authority converter thật không gán quyền ngoài policy.
5. **JWKS tests:** dùng MockWebServer/WireMock trả public JWK; decoder thực đọc JWKS, xác minh token có `kid` và quan sát HTTP JWKS request.
6. **Data ownership tests:** dùng PostgreSQL Testcontainers với Alice/Bob/tenant A/B; token Alice không đọc được order của người khác, response không rò rỉ dữ liệu.
7. **Real HTTP smoke:** khi cần, chạy `RANDOM_PORT`, gửi Bearer header qua socket để bổ sung bằng chứng về server/transport.
8. **Security-negative gates:** xác nhận test authentication không dùng `addFilters=false`, không mock decoder, không có `@WithMockUser` cấp class che negative cases.

Với từng case, viết **Given – When – Then**, nêu rõ key/issuer/audience/clock, bean/filter thật hay giả, HTTP status kỳ vọng, tác dụng phụ DB/broker (nếu có), điều chưa được chứng minh và giới hạn thời gian test.

## 23. Checklist trước khi công bố kết quả JWT integration test

- [ ] Đã phân biệt **authentication** và **authorization** trong mục tiêu/đặt tên từng test.
- [ ] Test `@WithMockUser` chỉ được mô tả là kiểm thử **identity giả lập**, không chứng minh token verification.
- [ ] Test `jwt()` không được suy thành có real `JwtDecoder` hoặc JWS signature verification.
- [ ] Nếu gửi bearer qua header, có bảo đảm filter chain được áp dụng cho đúng endpoint và `addFilters=true`.
- [ ] `JwtDecoder` là implementation thật (không Mockito) trong các case cần chứng minh chữ ký/claims.
- [ ] Test token được ký bằng test private key, decoder nhận đúng test public key; không dùng secrets production.
- [ ] Đã assert valid signed token pass và missing token bị `401`.
- [ ] Đã assert token sai chữ ký, issuer, audience, expired bị `401` theo policy.
- [ ] Nếu policy bắt buộc `nbf`/`exp`/tenant/token type, validators và negative test tương ứng được bổ sung.
- [ ] Token hợp lệ nhưng thiếu scope/authority nhận `403`, không bị nhầm với authentication failure.
- [ ] Đã kiểm tra `SCOPE_`/`ROLE_` cùng converter từ claims thực, không chỉ authorities cấp trực tiếp trong `jwt()`.
- [ ] Không có class-level mock user che bài test thiếu token/invalid token.
- [ ] Security matcher/chain order bảo vệ tất cả các route thực sự cần auth; không vô tình `permitAll`.
- [ ] Nếu dùng CSRF/session/cookies, có test theo chính sách thực thay vì tắt CSRF vô điều kiện.
- [ ] Nếu kiểm tra JWKS, có test fetch/`kid`/cache/rotation trong phạm vi phù hợp; biết local public key test chưa chứng minh discovery.
- [ ] Nếu ứng dụng WebFlux, dùng reactive security chain và `ReactiveJwtDecoder` thật cho token verification, không nhầm Servlet filters.
- [ ] Nếu dùng opaque token, kiểm tra introspection thật theo phạm vi thay vì JWT decoder.
- [ ] Nếu bảo vệ dữ liệu, có test owner/tenant isolation với DB thật và dữ liệu đối chứng; scope đơn lẻ không đủ.
- [ ] Các transaction/fixture DB được cô lập, không nhầm dữ liệu chưa commit với committed state khi cần kiểm chứng.
- [ ] JWT fixtures có thời hạn đủ rộng, negative expired tokens ở xa biên clock skew; không gây flaky thời gian.
- [ ] CI không lưu raw JWT, private keys, access tokens, session cookies hoặc PII; logs đủ chẩn đoán có redaction.
- [ ] JUnit report cho biết thực sự chạy các test valid/invalid signature, expiry, issuer, audience, scope và route protection.
- [ ] Kết luận nêu rõ phạm vi: local test keys/MockMvc filter chain, JWKS stub, HTTP real server hoặc live IdP là **những mức bằng chứng khác nhau**.

## Kết luận

**User giả lập** và **token được xác minh thật** giải quyết hai mục tiêu kiểm thử khác nhau. `@WithMockUser`, `user()` và `jwt()` giúp chủ động đặt principal/authorities vào test để kiểm tra controller, authorization rule hoặc logic nghiệp vụ sau khi đã có danh tính; chúng **không** chứng minh một bearer token đã đi qua quá trình xác thực chữ ký và claims. Ngược lại, gửi JWT đã ký trong `Authorization: Bearer ...` với Spring Security filter chain, `JwtDecoder` và validators thật cho phép kiểm tra signature, `exp`, `iss`, `aud`, authority conversion và phân biệt `401` với `403`. Các negative tests là bằng chứng thiết yếu, không phải phần phụ của happy path. Khi cần thêm JWKS, live Identity Provider, HTTP transport, session, PostgreSQL tenant/ownership hoặc Kafka audit, hãy bổ sung đúng loại integration test tại ranh giới tương ứng. Một suite CI đáng tin không chỉ báo xanh; nó phải giải thích **danh tính được tạo như thế nào, thành phần nào thực sự xác minh credential và giới hạn của bằng chứng là gì**.
