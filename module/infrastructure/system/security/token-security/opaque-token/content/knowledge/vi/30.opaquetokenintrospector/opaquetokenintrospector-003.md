# SpringOpaqueTokenIntrospector: xác minh opaque access token trong Spring Security

## Mục tiêu học tập

Sau bài **“SpringOpaqueTokenIntrospector”** thuộc chương **OpaqueTokenIntrospector**, bạn có thể:

- Giải thích vai trò của `SpringOpaqueTokenIntrospector` và interface `OpaqueTokenIntrospector` trong **OAuth 2.0 Resource Server** của Spring Security.
- Mô tả request/response của **RFC 7662 Token Introspection** và đường xử lý **BearerTokenAuthenticationFilter → authentication provider → introspector → authorization**.
- Phân biệt trách nhiệm của **SpringOpaqueTokenIntrospector**, **NimbusOpaqueTokenIntrospector**, **JwtDecoder**, Authorization Server (AS) và Resource Server (RS).
- Cấu hình endpoint `introspection-uri`, caller credentials và `SecurityFilterChain` cho Spring Boot, tránh nhầm với `issuer-uri`, JWKS hay token endpoint.
- Hiểu cách kết quả `active`, `scope`, `aud`, `exp`, `iss`, `client_id`, `sub` có thể ảnh hưởng đến `OAuth2AuthenticatedPrincipal` và authority `SCOPE_`.
- Tự xây một **decorator** kiểm tra audience và metadata bắt buộc trước khi trả principal; không mặc định `active:true` đồng nghĩa có quyền vào mọi API.
- Bảo vệ RS introspection credential, URL AS đáng tin, TLS và dữ liệu token khỏi logs/traces.
- Phân biệt token inactive/sai audience với **AS timeout/401 caller/5xx/schema lỗi**; triển khai **fail closed** và chính sách error handling có thể kiểm thử.
- Cân nhắc timeout, retry, rate limit, caching, revocation lag, chính sách multi-tenant/multi-issuer, JWT/mTLS/DPoP.
- Kiểm thử **đúng lớp introspector** bằng delegate stub, **đúng HTTP integration** bằng AS stub, và phân biệt với Spring Security Test `opaqueToken()` chỉ kiểm tra policy.

> **Lưu ý phiên bản:** Tên lớp `SpringOpaqueTokenIntrospector`, cách dựng instance và các builder/HTTP-client hooks **phụ thuộc phiên bản Spring Security**. Một số dòng Spring Security cũ chủ yếu giới thiệu `NimbusOpaqueTokenIntrospector`, trong khi các dòng mới hơn có implementation dựa vào hạ tầng HTTP của Spring. Bài nêu API mẫu để học thiết kế; **kiểm tra Javadoc và dependency thực tế** trước khi chép mã vào production. Không suy rằng mọi Spring Boot 3.x/Spring Security 6.x đều cung cấp cùng class, constructor hay builder. Các URI/token/secret dưới đây đều là **giá trị giả lập**.

## 1. Đặt SpringOpaqueTokenIntrospector vào đúng vị trí

Trong OAuth 2.0, **Resource Server** là API nhận access token để bảo vệ tài nguyên. **Authorization Server** quyết định token được cấp cho Client nào, trạng thái active/revoked, thời hạn, scope, audience và các ràng buộc khác.

Một **opaque access token** có thể là chuỗi ngẫu nhiên khó đoán:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer <OPAQUE_ACCESS_TOKEN_GIA_LAP>
~~~

Bản thân chuỗi opaque **không cung cấp cho RS một bộ claim tự chứa đáng tin** để tự decode rồi quyết định quyền. RS thường gửi token tới AS theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662) để nhận trạng thái và metadata.

Trong Spring Security, interface **`OpaqueTokenIntrospector`** đại diện cho công việc: **nhận token string, xác minh thông qua nguồn tin cậy, trả principal đã được xác minh hoặc báo lỗi**. `SpringOpaqueTokenIntrospector` là một implementation phục vụ luồng gọi introspection.

### 1.1. Ranh giới trách nhiệm

| Thành phần | Trách nhiệm | Không nên giao nhầm |
|---|---|---|
| **Client** | Xin token và gửi tới API theo Bearer usage. | Không tự tuyên bố token active bằng HTTP header riêng. |
| **AS** | Phát token, lưu trạng thái, trả introspection metadata, revoke. | Không kiểm soát trực tiếp từng object của domain nếu không có hợp đồng. |
| **SpringOpaqueTokenIntrospector** | Gọi AS endpoint theo cấu hình và diễn giải introspection response qua contract của library. | Không biết toàn bộ chính sách nghiệp vụ của từng endpoint. |
| **OpaqueTokenAuthenticationProvider** | Dùng introspector để hoàn thiện authentication cho request. | Không được bỏ qua lỗi token hoặc AS. |
| **SecurityFilterChain / AuthorizationFilter** | Kiểm tra request/authority theo route. | Không thay object-level authorization. |
| **Domain service** | Kiểm tra user, client/workload, tenant, object và trạng thái nghiệp vụ. | Không dùng raw Bearer string làm quyền dữ liệu. |

**Điểm mấu chốt:** `SpringOpaqueTokenIntrospector` trả lời câu hỏi *token có được AS xác nhận theo hợp đồng hay không?*; ứng dụng vẫn phải xác định *token đó có dành cho API này và có đủ quyền cho thao tác đang gọi không?*

### 1.2. Sơ đồ luồng

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Spring Security Resource Server
    participant I as SpringOpaqueTokenIntrospector
    participant AS as Authorization Server
    participant DB as Token State Store
    participant S as Order Service

    C->>RS: GET /api/orders/123 + Bearer opaque token
    RS->>I: introspect(rawToken)
    I->>AS: POST /introspect + token + RS credentials
    AS->>DB: Lookup token, expiry, revocation, grant
    DB-->>AS: State và metadata
    AS-->>I: active, scope, aud, exp... theo caller
    I-->>RS: OAuth2AuthenticatedPrincipal hoặc exception
    RS->>RS: Validate audience, scope, sender constraint nếu có
    RS->>S: Kiểm tra object/tenant và nghiệp vụ
    S-->>RS: Data được phép
    RS-->>C: 200 hoặc lỗi có kiểm soát
~~~

Để chính xác hơn, phép kiểm tra audience có thể được thực hiện **bên trong decorator bao ngoài introspector** trước khi principal đến authentication provider. Các bước không bắt buộc nằm trong đúng lớp được minh họa, nhưng **không được bỏ qua**.

## 2. Introspection trong RFC 7662: AS trả gì?

RFC 7662 xác định protocol để một thành phần được phép hỏi AS về trạng thái token.

### 2.1. Request điển hình

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_CALLER_CREDENTIAL_GIA_LAP>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<OPAQUE_ACCESS_TOKEN_GIA_LAP>&token_type_hint=access_token
~~~

- `token` là tham số **bắt buộc** của introspection request.
- `token_type_hint` là gợi ý **tùy chọn**, không thay yêu cầu AS xác minh loại token.
- AS phải xác thực/ủy quyền **introspection caller** theo hợp đồng. Basic là một phương thức thường gặp; không phải phương thức duy nhất.
- `introspection-uri` là endpoint thật được AS cung cấp; RFC **không bắt buộc path** `/oauth2/introspect`.
- Không đưa token vào query URL hoặc ghi request form/header vào debug/tracing.

### 2.2. Response active

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read orders:cancel",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893492600,
  "iat": 1893492000,
  "token_type": "Bearer"
}
~~~

Các số Unix timestamp chỉ để minh họa, không dùng làm thời gian thật cho một test chạy sau này.

- **`active`** là trường **bắt buộc kiểu Boolean**.
- **`scope`** theo RFC 7662 là một chuỗi gồm các scope phân cách bằng dấu cách khi được trả.
- **`aud`** là audience (chuỗi hoặc danh sách tùy profile/serializer hợp lệ).
- **`exp`**, **`iat`**, **`nbf`** nếu có là dữ liệu thời gian theo hợp đồng.
- **`sub`** có thể biểu diễn người dùng/chủ thể; **`client_id`** định danh OAuth Client.
- Một số trường là **tùy chọn**, và AS có thể giới hạn metadata cho từng introspection caller.

**Response active không chứng minh audience của một API cụ thể** nếu RS không kiểm tra metadata tương ứng hoặc không có ràng buộc AS–RS đáng tin tương đương.

### 2.3. Response inactive

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

AS có thể trả `active:false` khi token không tồn tại, hết hạn, bị thu hồi hoặc caller không được phép biết về token đó. **HTTP 200 nghĩa HTTP introspection request thành công, không nghĩa token active.**

### 2.4. Phân biệt ba trạng thái từ góc nhìn RS

| Trạng thái RS | Bằng chứng | Hành động |
|---|---|---|
| **ACTIVE theo AS** | Response hợp lệ, `active === true`. | Xét tiếp audience, scope, thời gian, sender binding, object authorization. |
| **INACTIVE theo AS** | Response hợp lệ, `active === false`. | Từ chối token, thường 401 invalid_token. |
| **UNVERIFIABLE** | Timeout, 401 caller, 429/5xx, TLS failure, malformed JSON/sai schema. | Không tự suy active/inactive; dùng cache hợp lệ nếu policy cho phép, còn lại fail closed. |

**Đừng coi mọi exception của introspector là bằng chứng token bị AS thu hồi.** Có những exception phản ánh **lỗi phụ thuộc/hạ tầng**, cần monitoring và HTTP handling khác.

## 3. Phân biệt interface và implementations trong Spring Security

### 3.1. `OpaqueTokenIntrospector`

Một cách hiểu khái niệm của contract:

~~~java
// PSEUDOCODE CONTRACT, không khai báo thay interface trong framework
interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
~~~

Một implementation sẽ:

1. Nhận raw token được Spring Security trích từ Bearer request.
2. Xác minh token bằng AS hoặc cơ chế tin cậy tương đương.
3. Khi token hợp lệ, xây `OAuth2AuthenticatedPrincipal` với attributes và granted authorities.
4. Nếu token invalid hoặc AS không xác minh được, **không trả principal cho phép**.

Điểm mạnh của interface là ứng dụng có thể **decorate** implementation mặc định để thực thi audience, issuer/profile và mapping authority theo hợp đồng.

### 3.2. `SpringOpaqueTokenIntrospector`

Lớp này là một implementation **phục vụ gọi introspection bằng cơ chế HTTP do Spring quản lý** ở các phiên bản cung cấp nó. Trong thiết kế, nó có nhiệm vụ cơ bản:

- Tạo request HTTP đến URI cấu hình.
- Xác thực RS caller theo phương thức được hỗ trợ.
- Gửi token theo RFC 7662.
- Xử lý response và trạng thái `active`.
- Xây principal/attributes/authorities, hoặc báo lỗi cho authentication provider.

Tên API dùng để tạo object, chọn HTTP client và xử lý error **cần đối chiếu Spring Security version**. Không suy rằng class luôn tồn tại, rằng mọi builder hỗ trợ tất cả auth methods, hoặc rằng nó tự có cache phù hợp production.

### 3.3. `NimbusOpaqueTokenIntrospector`

Spring Security còn có implementation mang tên **`NimbusOpaqueTokenIntrospector`**, thường xuất hiện trong các tài liệu/ví dụ của những dòng phiên bản khác nhau. Nó cũng phục vụ RFC 7662 qua interface chung.

| Khía cạnh | SpringOpaqueTokenIntrospector | NimbusOpaqueTokenIntrospector |
|---|---|---|
| Mục tiêu | Xác minh opaque token qua introspection. | Cũng xác minh opaque token qua introspection. |
| Abstraction | `OpaqueTokenIntrospector`. | `OpaqueTokenIntrospector`. |
| Tích hợp HTTP | Phụ thuộc dòng phiên bản; hướng tới HTTP client/hạ tầng Spring trong các implementation mới hơn. | Có API/HTTP stack khác tùy phiên bản. |
| Thực thi AS contract | Phải có endpoint và caller authentication phù hợp. | Tương tự. |
| Audience/scope nghiệp vụ | **Không được giả định** đã đủ policy riêng của ứng dụng. | Tương tự. |
| Cache, failover, sender binding | Phải xác minh/cấu hình theo phiên bản & profile. | Tương tự. |
| Nên chọn lớp nào? | Khi dependency hiện tại hỗ trợ, HTTP extensibility phù hợp. | Khi version/hợp đồng yêu cầu implementation này. |

**Không chọn chỉ vì tên `Spring` nghe “chính thức hơn”**. Hãy chọn theo support matrix thực tế, security patches, HTTP timeout/TLS, tests và tài liệu đúng bản. Trong các mục có ví dụ class cụ thể, thông tin API mang tính **version-aware**, cần kiểm chứng ở project.

### 3.4. Khác `JwtDecoder`

JWT Resource Server có thể xác minh chữ ký/issuer/claims cục bộ. Opaque token introspection thường cần AS **online** trên cache miss. Hai hướng đều phải kiểm tra audience/scope và quyền dữ liệu.

**Đừng nhìn hình dạng token để đoán mode.** Một opaque token có thể chứa dấu chấm; một JWT string có thể được AS chọn introspect theo hợp đồng. Cấu hình của RS và token contract quyết định validator.

## 4. Bắt đầu dự án Spring Boot

Một ứng dụng **Servlet / Spring MVC** có thể dùng dependency Maven:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
~~~

Kiểm thử:

~~~xml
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
~~~

**Dùng Spring Boot BOM/parent để quản lý dependency version**. Không ghép một Spring Security JAR mới có `SpringOpaqueTokenIntrospector` vào tổ hợp dependency cũ không tương thích chỉ để làm ví dụ compile.

### 4.1. Cấu hình properties cơ bản

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs
          client-secret: ${OAUTH_RS_INTROSPECTION_SECRET}

security:
  expected-audience: orders-api
~~~

Ba giá trị chính:

| Property | Chức năng | Sai lầm cần tránh |
|---|---|---|
| `introspection-uri` | Endpoint AS xác minh token. | Dùng issuer root, token endpoint hoặc URL do Client cung cấp. |
| `client-id` | Định danh **RS introspection caller**. | Nhầm với client_id của shopping-web. |
| `client-secret` | Credential riêng của RS khi AS dùng secret-based auth. | Hardcode trong Git/log hoặc gửi sang AS không tin cậy. |
| `security.expected-audience` | **Custom property** của ứng dụng, không phải chuẩn Boot. | Tưởng Spring tự enforce audience chỉ vì field tồn tại. |

**`security.expected-audience` không tự kích hoạt validation**; cần code ở decorator hoặc authorization policy tương đương. Đó là ví dụ thuộc tính tự định nghĩa, không phải auto-configuration mặc định.

### 4.2. URI introspection không phải issuer URI

~~~text
Issuer:              https://auth.example.test
Authorization:       https://auth.example.test/oauth2/authorize
Token endpoint:      https://auth.example.test/oauth2/token
Introspection:       https://auth.example.test/oauth2/introspect
Revocation:          https://auth.example.test/oauth2/revoke
JWKS endpoint:       https://auth.example.test/oauth2/jwks
~~~

Các đường dẫn chỉ minh họa. **RFC 7662 không áp đặt path**. Trong production, lấy từ AS contract hoặc metadata đáng tin (ví dụ [RFC 8414](https://www.rfc-editor.org/rfc/rfc8414) khi được AS cung cấp), không tự nối chuỗi.

### 4.3. Bảo mật secret RS

- Lấy secret từ **secret manager** hoặc runtime injection có quyền rõ ràng.
- Không commit secret thực vào `application.yml` hoặc CI artifacts.
- Không in giá trị secret ở startup logs, Actuator `/env`, exception hoặc tracing.
- Dùng TLS, hostname verification và endpoint allowlist.
- Xoay secret độc lập với access token và secret của OAuth Client.
- Khi AS trả HTTP 401 vì credential RS sai, sửa credential/deployment, không yêu cầu mọi user refresh token vô hạn.

### 4.4. Servlet và Reactive không dùng chung API

| Servlet / Spring MVC | Reactive / WebFlux |
|---|---|
| `HttpSecurity`, `SecurityFilterChain` | `ServerHttpSecurity`, `SecurityWebFilterChain` |
| `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| HTTP client blocking theo implementation | Reactor/async HTTP client theo implementation |
| `@RestController` + Servlet filter chain | WebFilter/Reactive context |

Bài tập code tiếp theo dùng **Servlet stack**. Nếu dự án là WebFlux, không sao chép class blocking introspector rồi block event loop; phải chọn API tương ứng.

## 5. Bật Resource Server opaque token trong SecurityFilterChain

Ví dụ Servlet DSL phổ biến:

~~~java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(csrf -> csrf.disable())  // Chỉ API không dựa credential cookie
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/*/cancel")
                    .hasAuthority("SCOPE_orders:cancel")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults()));

        return http.build();
    }
}
~~~

**Trong phiên bản Spring Security cụ thể**, đường xử lý sẽ lấy Bearer token từ request, gọi `OpaqueTokenIntrospector` được cấu hình và xây Authentication. Khi ứng dụng cung cấp bean introspector tùy chỉnh, có thể cần wiring tường minh tùy cấu hình/version.

### 5.1. Scope thành GrantedAuthority

Introspection response:

~~~json
{
  "active": true,
  "scope": "orders:read orders:cancel",
  "aud": ["orders-api"]
}
~~~

Trong cấu hình tiêu biểu, scope được ánh xạ thành:

~~~text
SCOPE_orders:read
SCOPE_orders:cancel
~~~

Chính vì vậy `hasAuthority("SCOPE_orders:read")` dùng **authority**, không dùng chuỗi scope gốc.

**SCOPE_ không tự bằng ROLE_**. `hasRole("ADMIN")` thường theo convention `ROLE_ADMIN`; nó không tự suy `orders:read` là admin.

### 5.2. Matcher và route là phần chính sách

- Đặt rule đặc thù trước rule rộng để không vô tình nới đường hủy đơn.
- Kiểm thử trailing slash, path encoding, method và route thực.
- Không mặc định một controller mới được bảo vệ đúng chỉ vì có introspection URI.
- Khi nhiều `SecurityFilterChain`, kiểm tra `securityMatcher`/`@Order` và fallback.
- CORS không thay token validation.
- Tắt CSRF chỉ hợp lý khi API không dựa vào credentials mà browser tự gửi; BFF/cookie-based app phải đánh giá riêng.

### 5.3. Trách nhiệm của service layer

Một user có `SCOPE_orders:read` vẫn **không được xem mọi đơn**:

~~~java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderQueryService service;

    OrderController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping("/{orderId}")
    OrderDto get(@PathVariable String orderId,
                 Authentication authentication) {
        return service.findVisibleTo(orderId, authentication);
    }
}
~~~

`OrderQueryService.findVisibleTo` phải tự kiểm tra subject, tenant và quyền object theo business policy. Các type/domain service trong ví dụ cần được định nghĩa trong dự án.

**Một principal do introspection trả về không có nghĩa toàn bộ dữ liệu bên dưới đều được phép trả cho principal đó**.

## 6. Tạo SpringOpaqueTokenIntrospector bằng code: lưu ý contract và phiên bản

Một số phiên bản Spring Security cung cấp builder/factory tiện dụng cho `SpringOpaqueTokenIntrospector`. Mẫu tư duy:

~~~java
// Ví dụ phiên bản có API builder tương ứng.
// Kiểm tra Spring Security Javadoc của dependency thực tế trước khi build.
OpaqueTokenIntrospector delegate =
    SpringOpaqueTokenIntrospector.withIntrospectionUri(introspectionUri)
        .clientId(rsClientId)
        .clientSecret(rsClientSecret)
        .build();
~~~

Đoạn code tập trung mô tả **cách tách URI/RS credential thành một delegate introspection**. Trong một số phiên bản, cách khởi tạo class, phương thức builder hoặc kiểu HTTP client có thể khác; **không xem đây là source tương thích vô điều kiện với mọi Boot 3.x**.

### 6.1. Khi cần customize HTTP client

Một ứng dụng production cần:

- Connect/read/request timeouts **hữu hạn**.
- Pool/connection concurrency giới hạn.
- TLS certificate-chain và hostname verification.
- Policy không tự follow **cross-host redirect** có credential.
- Egress allowlist tới AS tin cậy khi khả thi.
- Header/body redaction, không ghi raw token vào trace.
- Retry budget, circuit breaker và phân biệt AS outage với token inactive.

Vì API cấu hình `RestClient`/`RestOperations`/`WebClient` khác nhau theo Spring Security version, nên **đối chiếu HTTP hook cụ thể** trước khi tự triển khai. Không khẳng định builder nào cũng có `restClient(...)` hoặc tự có cache/retry.

### 6.2. Ví dụ cấu trúc cho custom HTTP client (mã giả)

~~~text
uri = readTrustedConfig("introspection-uri")
rsAuth = secretManager.get("orders-rs-introspection")
httpClient = createHttpClient(
    connectTimeout = bounded,
    responseTimeout = bounded,
    TLS = verifyHostnameAndChain,
    redirects = rejectUnexpectedCrossHost,
    maxConnections = bounded
)
introspector = createSpringOpaqueIntrospector(
    introspectionUri = uri,
    rsCredentials = rsAuth,
    httpClient = httpClient
)
~~~

**Đây là mã giả**, không phải cú pháp Java/Spring API chuẩn. Lớp wrapper sẽ được lắp với implementation phù hợp dependency thực tế. Tách thiết kế khỏi constructor giúp tránh hardcode tên API không tồn tại ở phiên bản đang dùng.

### 6.3. Khi nào chỉ cần properties?

Khi AS dùng introspection theo RFC 7662, caller authentication tương thích với auto-config và ứng dụng không cần tùy biến response/timeout/caching phức tạp, có thể **chỉ cấu hình properties + SecurityFilterChain**.

## 7. Decorator kiểm tra audience sau introspection

Đây là ví dụ quan trọng nhất khi mở rộng `SpringOpaqueTokenIntrospector`: **đúng endpoint, active=true nhưng sai Resource Server** vẫn phải bị từ chối.

### 7.1. Kịch bản tấn công

Giả sử có:

- **AS** cấp token cho nhiều tài nguyên: orders-api và payments-api.
- **RS** hiện tại là orders-api.
- Token P được AS trả introspection `active:true`, `aud=["payments-api"]`, `scope="orders:read"`.

Nếu RS chỉ áp dụng `hasAuthority("SCOPE_orders:read")` mà không kiểm tra audience, **Token P có thể vượt bộ lọc route tại orders-api**. Đây là một ví dụ **cross-resource token substitution**.

### 7.2. Mẫu Java decorator độc lập implementation

Một cách viết **giữ nguyên SpringOpaqueTokenIntrospector làm delegate** và đưa policy riêng vào lớp adapter:

~~~java
package example.orders.security;

import java.util.Collection;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceCheckingIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceCheckingIntrospector(OpaqueTokenIntrospector delegate,
                                        String expectedAudience) {
        if (delegate == null || expectedAudience == null
                || expectedAudience.isBlank()) {
            throw new IllegalArgumentException("Introspection policy is missing");
        }
        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
        Object audience = principal.getAttribute("aud");

        boolean matchingString = expectedAudience.equals(audience);
        boolean matchingCollection = audience instanceof Collection<?>
                && ((Collection<?>) audience).contains(expectedAudience);

        if (!matchingString && !matchingCollection) {
            throw new BadOpaqueTokenException("Token audience is not accepted");
        }
        return principal;
    }
}
~~~

**Giải thích từng bước:**

1. **delegate.introspect(token)** gọi AS/nguồn tin cậy. Nếu token inactive hoặc AS lỗi, exception được truyền tiếp: **không catch rồi trả principal**.
2. Chỉ khi delegate đã cung cấp principal, code mới đọc thuộc tính `aud`.
3. `expectedAudience` đến từ **cấu hình nội bộ RS**, không do Client gửi.
4. **String equality hoặc Collection membership chính xác** chặn các giá trị gần giống như `orders-api-staging` hoặc `orders-api-admin`.
5. Thiếu `aud` hoặc sai kiểu → **reject** theo contract yêu cầu audience.
6. Exception chứa lý do tổng quát, **không chứa raw token**, Client secret hoặc subject nhạy cảm.

**Lưu ý:** Việc AS trả `aud` dưới dạng String, List hay kiểu khác phụ thuộc claim normalization của thư viện/AS. Test với response thật và **reject kiểu dữ liệu ngoài hợp đồng**. Nếu app chỉ cho phép một audience, có thể chuẩn hóa danh sách thành kiểu `List<String>` rõ ràng trước khi check.

### 7.3. Gắn với SpringOpaqueTokenIntrospector

Mã cấu trúc ví dụ, áp dụng khi version hiện tại cung cấp builder như mô tả ở mục 6:

~~~java
// Đây là phương án lắp ghép theo version có SpringOpaqueTokenIntrospector
// và builder withIntrospectionUri; xem Javadoc version thực tế.
@Bean
OpaqueTokenIntrospector tokenIntrospector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
        String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
        String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
        String clientSecret,
        @Value("${security.expected-audience}")
        String audience) {

    OpaqueTokenIntrospector delegate =
        SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
            .clientId(clientId)
            .clientSecret(clientSecret)
            .build();

    return new AudienceCheckingIntrospector(delegate, audience);
}
~~~

Trong file Java thật cần imports cho Spring annotations/bean và class introspector, cùng việc kiểm tra builder tồn tại theo version. **Nếu bản Spring Security đang dùng chưa có `SpringOpaqueTokenIntrospector`**, có thể sử dụng implementation `OpaqueTokenIntrospector` khác mà framework hỗ trợ, ví dụ `NimbusOpaqueTokenIntrospector`, và **giữ nguyên decorator kiểm tra audience**.

### 7.4. Gắn tường minh vào SecurityFilterChain

~~~java
@Bean
SecurityFilterChain apiSecurity(
        HttpSecurity http,
        OpaqueTokenIntrospector tokenIntrospector) throws Exception {

    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(opaque ->
                opaque.introspector(tokenIntrospector)));

    return http.build();
}
~~~

Đây là **biến thể thay thế** cho bean `apiSecurity` ở mục 5, **không phải thêm một filter chain trùng route**. Khi đưa vào dự án thật, gộp stateless/CSRF/CORS/matcher như chính sách đã chọn. Nếu có nhiều beans kiểu `OpaqueTokenIntrospector`, chỉ định chính xác bean mong muốn để tránh Spring inject sai.

### 7.5. Nếu AS không trả audience?

RFC 7662 coi `aud` là tùy chọn. RS có ba hướng:

1. **Yêu cầu AS bổ sung `aud`** vào introspection response theo hợp đồng.
2. Dùng cơ chế ràng buộc RS/issuer/token namespace đáng tin **tương đương**, có policy rõ và kiểm thử.
3. Nếu không có bằng chứng audience hoặc cơ chế thay thế, **deny**.

**Tuyệt đối không:** `if (aud == null) return principal;`. Đây là lỗi **fail open đối với audience policy**.

### 7.6. Multi-audience: có quyền không đồng nghĩa nên cấp

Ví dụ `aud=["orders-api","inventory-api"]`: orders-api có thể chấp nhận ở bước audience, nhưng token bị lộ sẽ có **nhiều đích** có thể trình hơn. Scope, object policy, issuer và sender constraint vẫn phải được thực thi riêng tại từng RS. AS nên hạn chế cấp multi-audience khi không thật sự cần.

## 8. Kiểm tra issuer, thời hạn, token type và trust metadata

Audience là điều kiện cần, nhưng không phải toàn bộ policy. Khi custom introspector trả principal, cần xem các trường metadata **đúng hợp đồng AS và đúng dữ liệu đã được xác minh**, không lấy từ một HTTP header tự tạo.

### 8.1. Issuer

Một RS có thể tin một AS production duy nhất:

~~~text
Trusted AS:
    issuer = https://auth.example.test
    introspection URI = https://auth.example.test/oauth2/introspect
~~~

Nếu AS trả `iss` trong response, có thể kiểm tra **exact match** với issuer tin cậy. Tuy nhiên **RFC 7662 không bắt buộc `iss`**, nên chính sách kiểm tra phải dựa trên contract:

- Một AS duy nhất: introspection HTTPS endpoint cấu hình sẵn là một trust boundary, không tự động đồng nghĩa mọi token do AS đó trả đều dành cho API.
- Nhiều AS: chọn đúng AS theo registry/tenant context **được xác thực**, tránh token từ AS A được kiểm tra bằng quyền của AS B.
- Không xây introspection URI từ `iss` “đọc” trong opaque token string hoặc từ `X-Issuer` do Client khai.

### 8.2. Expiration và timestamp

Một response có:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893492600,
  "iat": 1893492000
}
~~~

**exp** là thời hạn hết hiệu lực theo Unix timestamp. AS chịu trách nhiệm trả trạng thái `active` chính xác; nếu sử dụng cache, RS cần bảo đảm không tiếp tục chấp nhận token sau exp.

~~~text
remainingSeconds = max(0, exp - trustedCurrentUnixSeconds)
cacheTtlSeconds = min(configuredMaxPositiveTtl, remainingSeconds)
~~~

Nếu AS không trả `exp`, không được cache `active:true` vô hạn; cần TTL hữu hạn theo hợp đồng. `iat` chỉ cho biết thời điểm phát hành và **không thay `exp` hoặc `active`**.

### 8.3. Token type và grant

Không dùng refresh token, authorization code hoặc token khác như access token chỉ vì AS introspection trả metadata nào đó. Hợp đồng AS–RS cần giới hạn loại token được endpoint nhận:

- AS phân biệt các token types và quyền caller.
- RS kiểm tra `token_type`/profile hoặc cơ chế ràng buộc khi AS yêu cầu.
- `token_type_hint` là tham số lookup **không phải chứng cứ** token đang là access token.
- Nếu AS trả thông tin loại token không đủ cho policy, **không tự nới quyền**.

### 8.4. Sender-constrained token

Nếu AS phát hành token ràng buộc **mTLS** hoặc **DPoP**, RS phải xác minh sender proof theo profile:

- mTLS: chứng chỉ Client được TLS stack xác minh và binding token với thumbprint tương ứng.
- DPoP: proof có chữ ký hợp lệ, khớp public key binding, `htm`, `htu`, `ath`, `iat`, `jti` replay detection/nonce khi cần.
- Không suy proof hợp lệ chỉ vì introspection response chứa `cnf`.
- Không downgrade sang Bearer thông thường khi proof thiếu/sai.

**SpringOpaqueTokenIntrospector chỉ là phần đọc metadata xác minh**; những yêu cầu proof validation ở RS/gateway phải được triển khai bằng tính năng/profile phù hợp. Không tự coi `cnf` trong response là bằng chứng Client đang giữ khóa.

## 9. Authority mapping: biến scope thành quyền Spring Security

Trong một cấu hình thông thường, scope từ AS:

~~~json
{
  "active": true,
  "scope": "orders:read orders:cancel",
  "aud": ["orders-api"]
}
~~~

có thể được chuyển thành:

~~~text
SCOPE_orders:read
SCOPE_orders:cancel
~~~

Đó là nguồn cho rule:

~~~java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
    .hasAuthority("SCOPE_orders:read")
~~~

### 9.1. Các lỗi ánh xạ thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Ghi `hasAuthority("orders:read")` trong khi authority là `SCOPE_orders:read`. | 403 dù token đúng. | Nhất quán prefix hoặc mapper. |
| Dùng `hasRole("orders:read")`. | Framework tìm role convention khác. | Sử dụng hasAuthority phù hợp. |
| Dùng `scope.contains("read")`. | Match sai payments:read hoặc orders:read:any. | Tách scope đúng theo RFC, so khớp chính xác. |
| Mặc định thiếu scope thì cấp quyền read. | Vượt quyền nếu AS giấu/thiếu metadata. | Không cấp authority thiếu bằng chứng. |
| Chuyển `client_id` trực tiếp thành ROLE_ADMIN. | Privilege escalation theo Client. | Ánh xạ có policy và allowlist rõ. |
| Coi `orders:write` luôn bao hàm `orders:read`. | Có thể mở quyền ngoài AS grant. | Chỉ triển khai hierarchy khi contract quy định. |

### 9.2. Custom mapper khi AS trả claim riêng

Một AS có thể cung cấp metadata vai trò nội bộ ngoài scope. **Không tự tin mọi custom claim đều đáng dùng làm authority**. Cần:

1. Xác nhận claim đến từ endpoint AS tin cậy.
2. Xác định kiểu dữ liệu/schema cố định.
3. Giới hạn danh sách role/authority được phép, không nhận chuỗi bất kỳ rồi thêm `ROLE_`.
4. Ánh xạ theo Client, issuer, audience, tenant và token type nếu cần.
5. Test missing/unknown/duplicate/malformed values.
6. Ghi audit của việc thay policy mapping; không log raw token.

### 9.3. Principal từ user-grant và client-credentials grant

| Ngữ cảnh | Chủ thể/identity | Quyền domain cần xem |
|---|---|---|
| User-delegated authorization code | Thường có user subject cùng OAuth Client. | Quyền user, consent, tenant và object. |
| Client credentials | Có thể là service/workload identity. | Service account, resource ownership, least privilege. |
| Token exchange | Subject/actor có thể khác nhau theo profile. | Delegation chain, downstream audience và policy. |

Không mặc định `authentication.getName()` luôn là user ID trong database, vì nó có thể được introspector dựng theo contract và grant. **Map subject/tenant một cách tường minh** trong domain layer.

## 10. Lỗi xác minh token và lỗi phụ thuộc phải được phân biệt

`OpaqueTokenIntrospector` có thể kết thúc bằng principal hoặc exception. Thay vì chỉ nhìn exception class, RS cần **xác định dữ liệu AS đã cung cấp bằng chứng gì**.

### 10.1. Phân loại trạng thái

| Tình huống | Bằng chứng | Kết quả thích hợp |
|---|---|---|
| Không có Bearer trên protected endpoint | Thiếu token. | **401** với Bearer challenge. |
| AS trả `active:false` hợp lệ | Token inactive. | **401 invalid_token**. |
| AS trả active=true nhưng audience sai. | Token không dành cho RS này. | Thường **401 invalid_token**. |
| Token active, audience đúng nhưng thiếu scope route. | Không đủ quyền. | **403 insufficient_scope**. |
| Token đủ scope, object khác tenant. | Không đủ quyền nghiệp vụ. | **403/404** theo policy. |
| AS trả HTTP 401 do RS caller credential sai. | RS không được AS xác thực. | **Unverifiable**; fail closed, có thể HTTP 503. |
| AS trả HTTP 429/500/503. | AS lỗi hoặc rate-limited. | Không mặc định inactive; fail closed nếu thiếu cache còn hạn. |
| DNS/TLS/timeout đến AS. | Không xác minh được nguồn. | Fail closed; xử lý lỗi phụ thuộc. |
| AS trả JSON không hợp đồng. | Không có dữ liệu xác minh tin cậy. | Fail closed, cảnh báo schema. |
| Có cache đã xác minh còn TTL/đúng ngữ cảnh. | Có evidence tạm thời theo policy. | Đánh giá lại audience/scope/exp/quyền, rồi mới cho qua. |

### 10.2. Lỗi HTTP 401 từ AS khác HTTP 401 từ RS

Giả sử RS `orders-rs` gửi credential đã rotate:

~~~text
RS -> AS:
    POST /oauth2/introspect
    Authorization: Basic <STALE_RS_CREDENTIAL>

AS -> RS:
    401 Unauthorized
~~~

Điều này không chứng minh token của user bị revoke. Nó chỉ chứng minh **RS caller không được chấp nhận**. Nếu RS trả 401 invalid_token tới mọi Client, Client có thể khởi động **refresh/relogin storm**, trong khi token cũ vẫn active.

**Đừng xây `catch (Exception e) { throw new BadOpaqueTokenException(...); }`** rồi xóa mọi phân biệt. Việc bảo đảm fail closed cần đi đôi với **xác định đúng nguyên nhân**.

### 10.3. HTTP error handling trong Spring Security là version-sensitive

Framework có entry point và handlers cho lỗi Bearer authentication/authorization. Khi introspection bị lỗi hạ tầng, một số implementation có thể chuyển exception sang nhánh authentication failure theo mặc định.

Nếu sản phẩm muốn **503 Service Unavailable** khi AS lỗi nhưng **401 invalid_token** khi token thực sự inactive:

1. Thiết kế **classifier** tách invalid-token vs unavailable.
2. Giữ phân loại xuyên qua HTTP client, introspector và authentication layer.
3. Tùy chỉnh entry point/filter/exception handling ở đúng vị trí của Spring Security **đúng version**.
4. Test AS HTTP 401/429/5xx, TLS error, malformed response, timeout.
5. Không mở endpoint khi lỗi.
6. Tránh tiết lộ nội bộ AS/RS credential qua response body.

**Không có một body 503 cố định do RFC 7662 quy định**. JSON dưới đây chỉ là quy ước API minh họa:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"error":"authorization_dependency_unavailable"}
~~~

Khi thiếu scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:cancel"
~~~

Khi token inactive:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
~~~

### 10.4. JSON schema và type validation

Các response này **không đáng tin** để cho phép:

~~~json
{"active": "true", "scope": "orders:read", "aud": ["orders-api"]}
~~~

~~~json
{"scope": "orders:read", "aud": ["orders-api"]}
~~~

~~~json
{"active": null, "scope": "orders:read"}
~~~

**Không ép kiểu `"true"` thành `true`, không mặc định active khi thiếu field.** Nếu thư viện hiện tại có hành vi parsing không khớp hợp đồng bảo mật, cần từ chối hoặc validate ở lớp bảo vệ phù hợp và test thực tế.

## 11. Đảm bảo endpoint AS và credential không bị lạm dụng

Vì introspector gửi raw token và credential RS tới AS, **cấu hình URL cũng là tài sản bảo mật**.

### 11.1. URI phải đến từ nguồn tin cậy

Không dùng:

~~~text
introspectionUri = request.headers["X-Introspection-URI"]
introspectionUri = request.query["as_url"]
introspectionUri = parseHostFromOpaqueToken(rawToken)
~~~

Một attacker có thể chỉ định endpoint HTTPS của họ để RS tự gửi raw Bearer token và credential introspection ra ngoài. Đây là nguy cơ **SSRF/credential exfiltration**.

Dùng fixed/configured URI hoặc trusted registry đã được phê duyệt. Với nhiều issuer/tenant, chỉ chọn từ allowlist sau khi xác minh tenant context, không dùng arbitrary URL của request.

### 11.2. TLS và redirect

- HTTPS, kiểm tra certificate chain/hostname và CA.
- Không bỏ TLS verification chỉ vì AS nằm trong mạng nội bộ.
- Chặn hoặc xử lý chặt cross-host redirects khi request có Basic credential và raw token.
- Giới hạn network egress từ RS đến AS/endpoint tin cậy khi khả thi.
- Không nhúng `user:password@host` hoặc token trong URI/query.
- Kiểm tra proxy/service mesh không ghi Basic/Bearer header và form token body.
- Không dùng fallback `http://` nếu TLS lỗi.

### 11.3. RS credential khác Client secret

| Bí mật | Sử dụng bởi | Nếu lộ |
|---|---|---|
| Access token Client | Client gọi RS. | Có thể replay Bearer tại đúng audience. |
| Refresh token Client | Client gọi AS token endpoint. | Có thể xin access token mới. |
| OAuth confidential Client secret | Client xác thực với AS để xin token. | Có thể giả danh Client để xin token theo quyền. |
| **RS introspection credential** | RS xác thực với AS introspection endpoint. | Có thể lạm dụng tra trạng thái token/metadata trong quyền caller. |
| mTLS/DPoP private key | Bên gửi chứng minh possession. | Có thể suy yếu token binding khi lộ key. |

**Đổi RS introspection secret không tự revoke access token của Client**. Nếu incident làm lộ nhiều loại credential cùng lúc, phải đánh giá/revoke/rotate theo **từng tài sản**.

### 11.4. Authorization của introspection caller

AS nên giới hạn `orders-rs` chỉ được introspect token/audience/metadata mà orders-api cần, thay vì cho tất cả RS đọc mọi subject/tenant trong hệ thống. Đồng thời:

- Rate limit introspection theo caller.
- Audit số lượng/loại truy vấn, lỗi caller.
- Không lộ raw token trong audit.
- Tách staging/prod và quyền tenant.
- Có quy trình rotate/revoke credential khi RS bị compromise.

## 12. Hiệu năng và timeout của SpringOpaqueTokenIntrospector

Opaque-token introspection biến AS thành **phụ thuộc trực tiếp** trên đường xử lý API khi cache miss. Nếu mỗi request cần một HTTP round-trip tới AS, latency và tải AS có thể tăng theo lưu lượng RS.

### 12.1. Mô hình latency

~~~text
T_total_request ≈
    T_gateway
  + T_extract_bearer
  + T_introspection_or_cache
  + T_route_authorization
  + T_object_authorization
  + T_business_and_database
~~~

Ví dụ một orders-api xử lý nghiệp vụ trung bình 8 ms nhưng AS introspection mất 35 ms trên cache miss: bước xác minh có thể chi phối tổng latency. Con số chỉ minh họa; cần đo p50/p95/p99 theo **region, RS instance, cache status và AS error class**.

### 12.2. Những timeouts cần cấu hình

| Timeout / giới hạn | Mục tiêu |
|---|---|
| **Connect timeout** | Không treo lâu khi AS/DNS/network không kết nối được. |
| **Read/response timeout** | Không chờ vô hạn response AS sau khi kết nối. |
| **Overall request deadline** | Không để introspection nuốt hết budget của request API. |
| **Connection-pool acquisition timeout** | Tránh queue vô hạn khi nhiều requests cùng cần AS. |
| **Max concurrent introspections** | Giới hạn số request đồng thời, bảo vệ threads/AS. |
| **Circuit-breaker open duration** | Ngừng tăng tải AS khi đang lỗi, nhưng không cấp quyền thiếu evidence. |

**Không giả định** SpringOpaqueTokenIntrospector dùng timeout đủ an toàn trong mọi version. Cần xác minh HTTP client thực sự được gắn với builder/constructor đang dùng, đồng thời test connect/read timeout.

### 12.3. Retry và overload

Một AS chậm hoặc trả 429/5xx có thể làm nhiều RS instance cùng retry, tạo **retry storm**. Phương án tốt:

- Retry **có giới hạn** và **backoff/jitter** cho lỗi được phân loại là tạm thời.
- Tôn trọng tổng **deadline** và tránh retry khi request gốc đã hết ngân sách.
- Không retry `active:false` như một lỗi mạng.
- Không chuyển hướng sang introspection URI khác do Client đề xuất.
- Cân nhắc **single-flight/coalescing** cho cùng token/ngữ cảnh khi nhiều request trùng nhau.
- Đo AS concurrency, 429/5xx, retry count và p99 latency.

### 12.4. Circuit breaker không được đổi thành fail open

~~~mermaid
flowchart TD
    A["Opaque access token được trình"] --> B{"Cache có metadata tin cậy còn hạn?"}
    B -->|"Có"| C["Kiểm tra issuer/audience/scope/exp hiện tại"]
    B -->|"Không"| D{"Circuit AS cho phép gọi?"}
    D -->|"Không"| X["Fail closed / dependency unavailable"]
    D -->|"Có"| E["SpringOpaqueTokenIntrospector gọi AS"]
    E --> F{"Kết quả AS tin cậy?"}
    F -->|"active=true"| C
    F -->|"active=false"| I["401 invalid_token"]
    F -->|"timeout/5xx/401 caller/schema lỗi"| X
    C --> G{"Route + object policy đạt?"}
    G -->|"Có"| H["Cho phép request"]
    G -->|"Không"| J["401/403/404 theo nguyên nhân"]
~~~

Code sai nghiêm trọng:

~~~java
// ANTIPATTERN: tuyệt đối không làm
try {
    return delegate.introspect(token);
} catch (Exception ignored) {
    return createFakePrincipalWithAllScopes();
}
~~~

Dù AS down, **không có bằng chứng thì không cấp quyền**. Với cache đã xác minh còn TTL, RS vẫn cần đánh giá policy và expiration tại thời điểm sử dụng.

## 13. Caching introspection và độ trễ thu hồi

### 13.1. Caching có đánh đổi

- **Không cache:** RS thường nhìn thấy token state mới hơn nhưng tăng AS dependency và latency.
- **Positive cache:** giảm AS load nhưng một token đã revoke có thể được chấp nhận tiếp đến hết TTL.
- **Negative cache:** giảm token guessing load nhưng có thể làm delay token vừa được cấp nếu AS replica lag hoặc sự kiện đồng bộ.
- **Distributed cache:** chia sẻ kết quả giữa instances nhưng tăng rủi ro cache key/context, stale data và quyền truy cập cache.

**Không tự giả định** SpringOpaqueTokenIntrospector luôn có caching tích hợp. Caching nên được kiểm tra từ implementation và thiết kế tường minh ở decorator/gateway nếu cần.

### 13.2. TTL dương phải bị chặn bởi `exp`

Nếu introspection trả `exp`:

~~~text
remainingLifetime = max(0, expUnixSeconds - nowUnixSeconds)
positiveCacheTTL = min(approvedMaxTTL, remainingLifetime)
~~~

Với `exp` không được AS trả, phải có TTL hữu hạn theo hợp đồng bảo mật và chấp nhận rủi ro revocation. Không để kết quả `active:true` sống vô hạn hoặc kéo dài sau expiry.

### 13.3. Cần phân biệt cache metadata và cache quyết định cho phép

**Metadata cache:** lưu response introspection `active`, `aud`, `scope`, `exp` trong khoảng hữu hạn.

**Authorization-decision cache:** lưu kết quả như “user-42 được đọc order-123” theo policy hiện tại. Loại thứ hai cần ràng buộc với:

- Subject/Client/workload identity.
- Action và object ID.
- Tenant boundary.
- Policy version.
- Object ownership/state version khi có.
- Expiration và revoke/entitlement changes.

Không dùng một quyết định `allow` cache từ policy cũ chỉ vì token vẫn active.

### 13.4. Cache key phải bảo vệ credential và ngữ cảnh

Một key khái niệm:

~~~text
namespace = (
    trustedIssuerId,
    resourceServerCallerIdentity,
    tenantContext,
    tokenTypePolicy,
    introspectionPolicyVersion
)

cacheKey = HMAC_SHA256(cacheSecret, encode(namespace, rawToken))
~~~

Không chứa raw token trong cache key/log/metrics có thể quan sát. `encode` cần **không mơ hồ**, hạn chế collision/cross-namespace reuse. HMAC secret cần được bảo vệ và quản trị rotation.

**Đặc biệt:** AS có thể trả metadata khác nhau theo introspection caller. Kết quả được cấp cho orders-rs không tự được áp dụng cho payments-rs. Một cache global theo token string **thiếu caller context** có thể phá ranh giới audience và dữ liệu.

### 13.5. Timeline thu hồi

Giả sử positive cache TTL 30 giây:

~~~text
10:00:00  orders-rs introspect Token A; AS active=true; RS cache 30s.
10:00:05  AS revoke Token A.
10:00:18  RS vẫn có thể xem metadata active cũ.
10:00:30  Cache hết hạn; RS hỏi AS; AS trả active=false.
~~~

Trong mô hình đơn giản, revocation lag do cache có thể gần **25 giây** kể từ khi AS revoke. SLO thực tế còn bị tác động bởi AS cache, DB replication, queue invalidation, nhiều region và in-flight requests.

**Cần đo end-to-end revocation propagation**, không chỉ lấy TTL rồi tuyên bố thu hồi tức thì.

### 13.6. Cached principal và expiration

Một decorator caching `OAuth2AuthenticatedPrincipal` phải lưu và đánh giá lại expiration/metadata. Một `principal` đã được tạo trong quá khứ **không tự chứng minh token tiếp tục active** sau khi TTL/exp đã hết. Nếu trả principal stale bất kể thời gian, toàn bộ mục đích introspection có thể bị vô hiệu.

## 14. Bảo vệ metadata và dữ liệu người dùng

Introspection response có thể chứa:

~~~json
{
  "active": true,
  "sub": "user-42",
  "client_id": "shopping-web",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "tenant_id": "tenant-a"
}
~~~

**AS có thể giới hạn metadata theo caller** để một RS chỉ thấy những gì cần thiết. Khi custom introspector nhận response, không tự in `principal.getAttributes()` vào log, exception hoặc span.

### 14.1. Vì sao custom attributes nhạy cảm?

- `sub` có thể là ID người dùng.
- `tenant_id` tiết lộ tổ chức/quan hệ người dùng.
- `client_id` và `scope` tiết lộ mô hình đăng ký và quyền.
- `aud` cho biết những API được phép nhận token.
- `exp`, `iat` có thể dùng tương quan hoạt động.
- Dữ liệu custom có thể chứa PII nếu AS triển khai sai.

**Không có `access_token` trong response không đồng nghĩa response vô hại để log.**

### 14.2. Logging và tracing an toàn

Mẫu span an toàn hơn:

~~~text
span.name = "POST /oauth2/introspect"
http.request.method = "POST"
http.route = "/oauth2/introspect"
http.response.status_code = 200
security.introspection.outcome = "active"
security.introspection.duration_bucket = "10-50ms"
security.resource = "orders-api"
~~~

Các field `security.*` là tên custom minh họa. Không ghi raw token, Authorization Basic, form body, full response, `principal` object hay request dump.

Các kênh dễ rò:

- Spring/HTTP client DEBUG logs.
- Custom `setAttribute("token", token)` trong tracing.
- Exception message chứa form `token=...`.
- Proxy/service mesh access logs.
- Retry diagnostics in request/response interceptor.
- APM exporter persistent queue/backup.

### 14.3. Security event tối thiểu

Thay vì raw token, có thể log:

~~~json
{
  "event": "oauth2_introspection_result",
  "rs": "orders-api",
  "outcome": "denied",
  "reason_class": "wrong_audience",
  "dependency": "authorization-server",
  "latency_bucket": "25-100ms",
  "policy_version": "v3"
}
~~~

Không dùng raw token làm metric label. Nếu cần correlate một token qua nhiều hệ thống, dùng ID nội bộ hoặc fingerprint có khóa, quyền hạn và retention rõ ràng.

## 15. Multi-issuer, multi-tenant và nhiều Resource Server

### 15.1. Multi-issuer là bài toán chọn nguồn tin cậy

Một RS có thể nhận token từ nhiều AS theo hợp đồng, nhưng **opaque token không nên được decode để lấy issuer**. Đừng để Client gửi `X-Introspection-URL` để RS hỏi theo URL đó.

Mô hình an toàn:

1. Các AS hợp lệ được đăng ký trước tại server.
2. Chọn AS theo tenant/route context đã **được xác thực**, không theo arbitrary URL.
3. Mỗi AS có introspection URI và credential caller riêng.
4. Mỗi combination issuer + RS + tenant có expected audience/policy riêng.
5. Cache không chia sẻ metadata trái quyền giữa caller/tenant.
6. Test token từ AS A gửi trong context AS B bị từ chối.
7. Có quy trình thêm/xóa AS và rollback config có audit.

### 15.2. Cùng issuer không có nghĩa cùng audience

Một AS có thể phát token cho:

~~~text
orders-api    : scope orders:read
payments-api  : scope payments:read / payments:refund
inventory-api : scope inventory:write
~~~

Token `active:true` cấp cho inventory-api vẫn **không** được orders-api chấp nhận. SpringOpaqueTokenIntrospector giúp truy vấn state; **decorator hoặc policy RS** giúp giới hạn audience.

### 15.3. Gateway và backend

Nếu API Gateway introspect thay backend, backend chỉ được tin identity/authorization context từ gateway khi:

- Gateway đã xác minh token, audience **đích backend thực**, scope/profile.
- Gateway–backend channel có xác thực/tính toàn vẹn.
- Header do Client tự gửi được strip để chống spoofing.
- Không có direct-backend bypass không được kiểm soát.
- Backend vẫn kiểm tra object/tenant authorization.

**Không dùng `X-Authenticated-User` do Internet Client gửi làm principal**. Spring Security RS ở backend có thể tự introspect hoặc tin một identity delegation đáng tin được thiết kế đúng; không có đường tắt “tin mọi header”.

### 15.4. Service-to-service và token exchange

Khi orders-api cần gọi payments-api, không forward nguyên token chỉ có audience orders-api. AS có thể cấp token riêng bằng grant hợp lệ hoặc token exchange [RFC 8693](https://www.rfc-editor.org/rfc/rfc8693), với đúng audience, scope và delegation policy.

## 16. SpringOpaqueTokenIntrospector có phải cơ chế chống replay không?

**Không tự nó.** Introspection cho phép RS kiểm tra token active/metadata; nó **không chứng minh Client đang giữ khóa** chỉ qua việc một Bearer token được trình.

### 16.1. Bearer replay tại đúng Resource Server

Nếu raw token bị lộ qua logs/traces hoặc thiết bị Client:

~~~text
Token O:
    active=true
    aud=orders-api
    scope=orders:read
    token_type=Bearer

Attacker gửi Token O tới chính orders-api:
    Token có thể được AS introspect active=true.
    Audience và scope có thể đều đúng.
    Request có thể thành công nếu không có sender constraint
    và object authorization cũng cho phép.
~~~

**Audience restriction** ngăn token O dùng sai tại payments-api; nó **không ngăn same-audience Bearer replay**.

### 16.2. Khi nào cần DPoP hoặc mTLS-bound token?

Trong threat model rủi ro cao, AS có thể cấp **sender-constrained token**:

- **mTLS-bound:** binding với certificate thumbprint [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705).
- **DPoP-bound:** binding với public key, Client gửi DPoP proof [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449).

Resource Server phải kiểm tra proof, `ath`, `htm`, `htu`, `jti`, timestamp/nonce khi profile áp dụng. Nếu hệ thống chỉ đổi token sang DPoP nhưng **SpringOpaqueTokenIntrospector trả principal mà RS không xác minh proof**, sender constraint chưa được thực thi.

### 16.3. Business replay khác token replay

Ngay cả request có token và sender proof hoàn toàn hợp lệ, một thao tác `POST /payments/refund` có thể bị gửi **hai lần** do retry hoặc người dùng nhấn lại.

Cần **idempotency key, transaction state và nghiệp vụ hoàn tiền một lần**, độc lập với token introspection. Đừng cho rằng API có OAuth thì tự ngăn thanh toán trùng.

## 17. Test đúng tầng: unit decorator, integration HTTP và policy MockMvc

Ba loại kiểm thử chứng minh **ba điều khác nhau**:

| Loại test | Chứng minh | Không tự chứng minh |
|---|---|---|
| **Unit test decorator** | Audience/metadata policy được áp dụng trên principal giả lập. | HTTP AS thật, TLS hoặc client authentication. |
| **Integration test AS stub** | SpringOpaqueTokenIntrospector gọi đúng endpoint/auth, parse response và lỗi HTTP. | AS production có state/consistency đúng ngoài contract. |
| **MockMvc `opaqueToken()`** | SecurityFilterChain route/scope/object authorization với Authentication test. | URI/AS network, caller credential hoặc custom introspection thật. |

### 17.1. Test unit decorator không cần network

Một test có thể dùng stub `OpaqueTokenIntrospector` trả `OAuth2AuthenticatedPrincipal` với `aud` đã kiểm soát:

~~~java
OpaqueTokenIntrospector delegate = token -> {
    Map<String, Object> claims = Map.of(
        "sub", "user-test",
        "aud", List.of("orders-api"),
        "scope", "orders:read"
    );
    return new DefaultOAuth2AuthenticatedPrincipal(
        claims,
        AuthorityUtils.createAuthorityList("SCOPE_orders:read"));
};

AudienceCheckingIntrospector policy =
    new AudienceCheckingIntrospector(delegate, "orders-api");

OAuth2AuthenticatedPrincipal principal =
    policy.introspect("NOT_A_REAL_ACCESS_TOKEN");
~~~

Cần imports tương ứng Spring Security version, `Map`/`List`, `DefaultOAuth2AuthenticatedPrincipal` và `AuthorityUtils`. `NOT_A_REAL_ACCESS_TOKEN` là placeholder, không phải token có quyền thật.

### 17.2. Ma trận unit audience

| `aud` trong principal giả | Expected audience | Kết quả |
|---|---|---|
| `"orders-api"` | `orders-api` | Qua audience. |
| `["orders-api"]` | `orders-api` | Qua audience. |
| `["orders-api","inventory-api"]` | `orders-api` | Qua audience nếu policy AS cho phép multi-audience. |
| `"payments-api"` | `orders-api` | Từ chối. |
| `"orders-api-staging"` | `orders-api` | Từ chối; không prefix match. |
| `null` | `orders-api` | Từ chối. |
| `123` | `orders-api` | Từ chối. |
| `["orders-api "]` | `orders-api` | Từ chối trừ khi contract canonicalization cho phép. |

**Qua audience không có nghĩa request được phép hoàn toàn**. Scope/subject/object policy còn phải được kiểm tra ở tầng phù hợp.

### 17.3. Integration test với AS stub

Dùng WireMock, MockWebServer hoặc local mock HTTP server trong môi trường test:

1. Cấu hình `introspection-uri` tới stub endpoint tin cậy.
2. Cấu hình RS credentials **giả** và xác minh HTTP authentication method.
3. Gửi Bearer request **qua Resource Server filter chain thật**.
4. Stub trả `active:true`, đúng audience/scope.
5. Verify request body có `token` (không in raw value).
6. Đổi stub trả `active:false`: RS từ chối.
7. Đổi aud sai: decorator từ chối.
8. Cho AS timeout/401 caller/5xx/malformed JSON: fail closed, phân loại lỗi.
9. Bảo đảm logs/traces không chứa token và credential.
10. Nếu cache bật, assert số lần HTTP introspection và revocation TTL.

### 17.4. Sơ đồ integration test

~~~mermaid
sequenceDiagram
    autonumber
    participant Test as Spring Boot Integration Test
    participant RS as Resource Server + Filters
    participant I as SpringOpaqueTokenIntrospector
    participant AS as Stub Authorization Server

    Test->>RS: GET /api/orders/123 + Bearer test_token_A
    RS->>I: introspect(test_token_A)
    I->>AS: POST /introspect + form token + RS auth
    AS-->>I: active=true, aud=orders-api, scope=orders:read
    I-->>RS: principal đã kiểm tra audience
    RS-->>Test: 200 nếu business fixture cho phép

    Test->>RS: GET /api/orders/123 + Bearer test_token_B
    RS->>I: introspect(test_token_B)
    I->>AS: POST /introspect
    AS-->>I: active=true, aud=payments-api
    I-->>RS: audience exception
    RS-->>Test: 401 invalid_token / deny

    Test->>RS: GET /api/orders/123 + Bearer test_token_C
    RS->>I: introspect(test_token_C)
    I->>AS: POST /introspect
    AS-->>I: active=false
    RS-->>Test: 401 invalid_token
~~~

Dữ liệu `exp` trong stub nên lấy theo **clock kiểm thử** hoặc thời điểm tương đối, không dùng một timestamp hardcoded đã qua làm test trở nên flaky.

### 17.5. MockMvc opaqueToken helper có phạm vi riêng

~~~java
mvc.perform(get("/api/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
~~~

Ví dụ chỉ thành công 200 nếu controller/service fixture cũng cho phép order-123; nếu domain policy từ chối, 403/404 có thể đúng. Quan trọng hơn, **test helper có thể bỏ qua introspection HTTP và audience decorator**. Đừng xem nó là bằng chứng SpringOpaqueTokenIntrospector đã gọi đúng AS.


## 18. Case study: hai Resource Server dùng chung Authorization Server

### 18.1. Bối cảnh

Một nền tảng có:

- AS `https://auth.example.test` cấp opaque access token.
- `orders-api` dùng Spring Security, expected audience `orders-api`.
- `payments-api` dùng Spring Security, expected audience `payments-api`.
- `orders-rs` và `payments-rs` có **credential introspection riêng**.
- Token O có `aud=["orders-api"]`, `scope="orders:read"`.
- Token P có `aud=["payments-api"]`, `scope="payments:read"`.

### 18.2. Luồng xác minh đúng

~~~text
shopping-web -> orders-api:
  Authorization: Bearer TokenO

SpringOpaqueTokenIntrospector -> AS:
  POST /introspect + TokenO + orders-rs credential

AS:
  active=true, aud=["orders-api"], scope="orders:read"

AudienceCheckingIntrospector:
  expected=orders-api -> PASS

SecurityFilterChain:
  SCOPE_orders:read -> PASS

OrderService:
  kiểm tra user/tenant có quyền trên order-123 -> PASS/DENY
~~~

Khi chuyển Token O tới payments-api, **đúng AS vẫn không đủ**. Audience của payments-api không nằm trong metadata, nên payments-api phải từ chối dù AS có trả active=true cho caller.

### 18.3. Bỏ audience check sẽ tạo cross-resource substitution

Nếu một token có `active:true`, `scope=orders:read` nhưng `aud=["payments-api"]`, một orders-api chỉ dựa vào `SCOPE_orders:read` có thể cho qua route. Đó là ví dụ **token substitution**: scope không chứng minh token được cấp cho đúng tài nguyên.

**Khắc phục:** Dùng decorator kiểm tra aud ở đúng RS, so khớp chính xác, không tự nhận `X-Audience` từ Client.

### 18.4. AS outage không được tạo principal giả

Code nguy hiểm:

~~~java
// ANTIPATTERN
try {
    return delegate.introspect(token);
} catch (Exception e) {
    return makeAdministrativePrincipal();
}
~~~

Cách này tạo lỗ hổng: **AS càng lỗi thì kiểm soát quyền càng yếu**. Không có bằng chứng còn hạn thì fail closed; nếu hệ thống dùng cache đã xác minh, phải tuân TTL/expiration/audience hiện hành.

### 18.5. Rò token qua tracing

Một custom span sai:

~~~text
logger.debug("introspection token={}, principal={}", rawToken, principal)
~~~

có thể làm lộ **Bearer token**, `sub`, scope, audience, tenant và dữ liệu quyền. Trong cùng request, HTTP client debug có thể ghi thêm Basic credential của `orders-rs`.

Sửa bằng **data minimization**: lưu outcome, latency, route template và reason class, không raw token/credential/introspection response.

### 18.6. Sau rotation RS secret

Nếu AS vô hiệu secret cũ mà một RS pod vẫn dùng credential cũ, AS có thể trả HTTP 401 cho introspection. Kết luận **RS caller authentication thất bại**, không phải toàn bộ token của user bị revoke. Cần fail closed, phân loại lỗi phụ thuộc, sửa secret version/rollout và hạn chế refresh storm từ Client.

## 19. Ma trận kiểm thử SpringOpaqueTokenIntrospector

| ID | Tình huống | Mong đợi |
|---|---|---|
| **T01** | URI là đúng introspection endpoint. | RS gửi POST với form `token` và credential caller được phê duyệt. |
| **T02** | URI là root của issuer/HTML login page. | Không parse thành principal hợp lệ. |
| **T03** | URI nhầm token endpoint hoặc JWKS URI. | Không chấp nhận response trái schema RFC 7662. |
| **T04** | URI lấy từ HTTP header Client. | Không dùng; chống SSRF/token exfiltration. |
| **T05** | HTTPS certificate sai hostname. | TLS fail; không fallback HTTP. |
| **T06** | AS trả redirect cross-host. | Không gửi token/RS secret tới host không tin cậy. |
| **T07** | AS trả 200 `active:true`. | Qua active, tiếp tục aud/scope/expiry. |
| **T08** | AS trả 200 `active:false`. | Không trả principal active; 401 invalid_token. |
| **T09** | AS trả `active:"true"` dạng string. | Reject schema; không ép kiểu. |
| **T10** | AS response thiếu `active`. | Reject schema. |
| **T11** | AS trả JSON sai cú pháp hoặc response HTML. | Không cấp quyền; báo dependency/schema. |
| **T12** | AS trả 401 do RS secret sai. | Fail closed, phân loại caller auth failure. |
| **T13** | AS trả 429/500/503. | Retry có budget nếu phù hợp, không fail open. |
| **T14** | AS timeout, cache không có/cũ. | Fail closed, không sinh principal giả. |
| **T15** | AS timeout, cache còn hạn và đúng context. | Vẫn kiểm tra aud/scope/exp/domain policy. |
| **T16** | Token có aud `orders-api`. | Qua bước audience của orders-api. |
| **T17** | Token có aud `payments-api`. | Orders-api từ chối wrong audience. |
| **T18** | Token thiếu aud nhưng policy bắt buộc. | Từ chối. |
| **T19** | Token có aud `orders-api-staging`. | Không prefix-match với `orders-api`. |
| **T20** | Token có `aud` integer/object ngoài contract. | Từ chối. |
| **T21** | Token có multi-audience gồm orders-api. | Qua aud khi AS/policy cho phép; vẫn check scope. |
| **T22** | Token đúng aud, scope `orders:read`. | Mapping authority theo contract. |
| **T23** | Token đúng aud, chỉ scope `payments:read`. | 403 insufficient_scope. |
| **T24** | Scope `orders:read:any` khi yêu cầu `orders:read`. | Không match bằng substring. |
| **T25** | Scope thiếu. | Không tự thêm quyền. |
| **T26** | Token đúng scope nhưng order thuộc tenant khác. | 403/404 theo domain policy. |
| **T27** | Token active nhưng exp đã qua. | Không chấp nhận theo policy thời gian. |
| **T28** | AS revoke token RS đang cache. | Chặn sau TTL/invalidation SLO. |
| **T29** | Cache `active:true` quá exp. | Không kéo dài hiệu lực token. |
| **T30** | Cache metadata của orders-rs được dùng ở payments-rs. | Ngăn cross-caller/cross-issuer confusion. |
| **T31** | Client credentials token không có user-sub. | Không tự cấp quyền user; kiểm tra workload. |
| **T32** | Token DPoP-bound không có proof. | RS từ chối, không downgrade. |
| **T33** | Token mTLS-bound chứng chỉ không khớp. | RS từ chối binding. |
| **T34** | Gateway nhận `X-User` giả. | Không tin identity header Client. |
| **T35** | Backend bị gọi trực tiếp bypass gateway. | Không bỏ qua policy RS. |
| **T36** | Tracing capture Bearer header. | Không lưu raw token. |
| **T37** | Debug capture introspection Basic/form. | Không lưu RS credential/token. |
| **T38** | Secret RS rotate, một node còn secret cũ. | Node fail closed; alert caller 401. |
| **T39** | Spring Boot property bị môi trường ghi đè sang AS staging. | Production không nhận token/credential nhầm issuer. |
| **T40** | MockMvc `opaqueToken()` pass nhưng URI sai. | Integration AS stub phát hiện sai URI. |
| **T41** | Custom bean introspector không được filter chain sử dụng. | Integration test phát hiện không gọi decorator/AS như dự kiến. |
| **T42** | HTTP client thiếu connect/read timeout. | Policy test thất bại; phải có timeout hữu hạn. |
| **T43** | Circuit breaker open, không cache còn hạn. | Từ chối, không permitAll. |
| **T44** | AS trả dữ liệu `iss` ngoài hợp đồng. | Từ chối theo issuer trust policy. |
| **T45** | Authorization callback/token exchange dùng nhầm API token tại RS. | Token type/policy bảo vệ, không cho token không phù hợp vào API. |
| **T46** | Error handler dịch AS outage thành invalid_token cho mọi user. | Phân loại lại dependency theo yêu cầu, không tạo login storm. |
| **T47** | Test refresh token reuse/incident khác scope API. | AS/RS không chấp nhận refresh token như API access token. |
| **T48** | App đổi sang WebFlux nhưng dùng introspector blocking trên event loop. | Kiến trúc test phát hiện; dùng Reactive stack tương ứng. |

### 19.1. Không chỉ assert HTTP status

Một integration test cần kiểm tra:

- AS stub **nhận POST ở đúng URI**.
- Request form có `token`, caller credentials đúng phương thức.
- Response active/inactive được phân biệt đúng.
- Audience decorator chạy thật, không chỉ mock Authentication.
- Scope mapping và domain authorization đúng.
- Timeout, TLS, redirect, AS caller errors được xử lý an toàn.
- Không xuất raw token/secret ra log/trace.
- Nếu có caching, số lần introspection và TTL/exp đúng dự kiến.

### 19.2. Tự kiểm tra API version trước khi build

Kiểm tra bằng Javadoc/changelog/version BOM của dự án:

1. `SpringOpaqueTokenIntrospector` có được cung cấp bởi version?
2. Builder/constructor signature và client-auth capabilities?
3. HTTP client customization dành cho timeout, TLS, redirect?
4. `OpaqueTokenIntrospector` bean nào được filter chain dùng?
5. Scope conversion/audience type được chuẩn hóa thế nào?
6. API Servlet/Reactive có bị trộn?
7. Có thay đổi mặc định khi nâng Spring Security major version?

**Ví dụ builder có lưu ý version không phải bằng chứng đã compile trên mọi dòng Spring.**

## 20. Runbook ứng phó lỗi introspection

| Triệu chứng | Khả năng nguyên nhân | Hành động |
|---|---|---|
| Mọi request bắt đầu 401/503 sau deploy | Introspection URI, RS secret, bean wiring hoặc TLS sai. | So config version, AS response, error class. |
| AS 401/403 trên introspection | RS caller chưa xác thực/có quyền. | Kiểm tra registration/secret; không refresh token Client hàng loạt. |
| AS 200 active:false cho token mới | AS khác issuer, replica lag, token/grant inactive. | Xác minh nguồn AS và token state, không permitAll. |
| Token của payments đi qua orders | Thiếu audience check hoặc cache context sai. | Enforce aud và test gateway/backend. |
| API 403 dù token đúng | Scope mapping/route policy/domain rights. | Xem authority `SCOPE_` và business permissions. |
| p99 latency tăng | AS chậm, cache miss, pool exhaustion. | Đo RTT, cấu hình timeout/pool/caching SLO. |
| Token revoked vẫn được nhận | Stale cache, AS replica lag, revoke propagation. | Đo toàn tuyến, invalidation/TTL. |
| Lộ token/RS credential ở trace | Debug headers/body, custom spans. | Chặn capture, revoke/rotate theo rủi ro, rà soát bản sao. |
| Một region lỗi sau rotation | Secret/config drift. | Canary, rolling deploy, thu hồi secret cũ. |
| DPoP/mTLS token được dùng không proof | Sender binding chưa thực thi. | Bổ sung proof validation, kiểm thử security. |

### 20.1. Quy trình xử lý 10 bước

1. Khoanh vùng môi trường/RS/region, thời điểm và deployment version.
2. Xác nhận **đúng introspection URI** từ registry đáng tin.
3. Kiểm tra TLS, DNS, proxy, redirect policy và egress.
4. Phân loại **active:false** khác **AS 401 caller/429/5xx/timeout**.
5. Kiểm tra **RS credential** và quyền AS cấp cho caller, không in secret.
6. Kiểm tra filter chain và bean introspector thực tế đang được inject.
7. Kiểm tra audience, scope, issuer, token type, exp và quyền object.
8. Kiểm tra cache/AS replica/revocation lag, không dùng stale data vô hạn.
9. Sửa cấu hình qua canary, test token giả hợp lệ và sai audience, giám sát rollout.
10. Hậu kiểm root cause, metric/alert, redaction và regression tests.

### 20.2. Nếu introspection URL bị đổi sang host không tin cậy

Đây có thể là **credential exfiltration**, không chỉ outage:

- Ngừng gửi raw token và RS credential đến host đó.
- Xác định cửa sổ cấu hình sai và những instances đã bị ảnh hưởng.
- Rotate/revoke RS credential nếu có dấu hiệu đã lộ.
- Đánh giá access tokens còn active đã được gửi để revoke theo rủi ro.
- Rà soát proxy/log/APM/queues/backups và hành vi API sử dụng token bất thường.
- Lưu evidence qua ID/correlation hạn quyền, không dán token vào ticket.
- Khôi phục URI và config với change control cùng regression tests.

## 21. Metrics, ownership và security SLO

| Metric | Ý nghĩa |
|---|---|
| Introspection request rate | Phát hiện spike/AS pressure. |
| Latency p50/p95/p99 | Biết tác động vào API path. |
| Active/inactive/unverifiable counts | Phân biệt trạng thái token và lỗi AS. |
| RS caller 401/403 | Theo dõi lỗi secret/policy caller. |
| AS 429/5xx/timeouts | Đo availability/rate limit. |
| Cache hit ratio/TTL distribution | Giám sát hiệu năng và freshness. |
| Wrong-audience rejection | Đo boundary cross-resource. |
| Scope/authorization deny | Theo dõi quyền và cấu hình route. |
| End-to-end revocation lag | Biết thời điểm RS ngừng nhận token bị thu hồi. |
| Sender proof failures | Phát hiện mTLS/DPoP binding lỗi. |

Tên metrics là gợi ý, không phải yêu cầu bắt buộc của Spring Security. **Không đặt raw token, Client secret, subject hoặc user email trong metric label**.

Các SLO cần cân bằng: availability của AS/RS, latency budget và **revocation propagation**, nhưng **không biến outage thành permitAll**. Team Identity sở hữu AS/credential, team API sở hữu audience/scope/object policy, SRE sở hữu reliability, Security Operations sở hữu audit/incident phối hợp.

## 22. Bài thực hành tích hợp từng bước

Mục tiêu của bài thực hành là thấy được **cả đường introspection qua HTTP và audience decorator**, tránh tình huống kiểm thử chỉ có mock principal.

### 22.1. Chuẩn bị

Thiết lập dự án Spring Boot servlet có:

- Dependency Spring Security OAuth2 Resource Server.
- Một API `GET /api/orders/{id}`.
- Config introspection URI trỏ local **AS stub**.
- `security.expected-audience=orders-api`.
- Một lớp `AudienceCheckingIntrospector` như mục 7.
- Resource Server `SecurityFilterChain` có rule `SCOPE_orders:read`.
- Business fixture đơn hàng giả của user-test; không dữ liệu thật.

**Đừng thử AS production với token giả hoặc Client secret thật**. AS stub dùng credential/test tokens riêng và có thể mock lỗi có kiểm soát.

### 22.2. Ba response của AS stub

**Token A đúng audience và scope:**

~~~json
{
  "active": true,
  "sub": "user-test",
  "client_id": "shopping-web-test",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893492600
}
~~~

**Token B active nhưng sai audience:**

~~~json
{
  "active": true,
  "sub": "user-test",
  "client_id": "shopping-web-test",
  "scope": "orders:read",
  "aud": ["payments-api"],
  "exp": 1893492600
}
~~~

**Token C inactive:**

~~~json
{"active": false}
~~~

**Quan trọng:** `exp` chỉ minh họa. Để test chạy lâu dài, sinh exp theo **Clock test** hoặc thời gian tương đối trong future, không dựa vào timestamp có ngày hết hạn cố định.

### 22.3. Kết quả mong đợi

~~~text
GET /api/orders/123 + Bearer test-token-A
    -> AS POST /introspect
    -> active=true, aud=orders-api, scope=orders:read
    -> audience decorator PASS
    -> SCOPE_orders:read PASS
    -> business fixture PASS
    -> 200

GET /api/orders/123 + Bearer test-token-B
    -> AS POST /introspect
    -> active=true, aud=payments-api
    -> audience decorator REJECT
    -> 401 invalid_token (theo handler thích hợp)

GET /api/orders/123 + Bearer test-token-C
    -> AS POST /introspect
    -> active=false
    -> Authentication không thành công
    -> 401 invalid_token
~~~

### 22.4. Test bảo mật phải làm thêm

1. AS stub trả 401 caller khi RS secret sai → RS fail closed, không cấp principal.
2. AS stub timeout → không treo vô hạn và không permitAll.
3. AS trả `{"active":"true"}` → reject schema.
4. AS trả active=true nhưng aud thiếu → reject theo contract.
5. AS trả aud đúng nhưng scope khác → 403.
6. Subject/tenant không sở hữu order → 403 hoặc 404.
7. Đổi expected audience thành `orders-api-staging` → token production không còn được nhận.
8. Bật HTTP debug có kiểm soát → kiểm tra logs/traces không chứa raw tokens/Basic credential.
9. Nếu cache có hiệu lực, kiểm tra TTL không vượt exp và kết quả revocation được phản ánh đúng SLO.
10. Nếu API bắt buộc DPoP/mTLS, token không có proof phải bị từ chối.

### 22.5. Bài tập mở rộng

Thiết kế một **custom mapping policy**:

- Chỉ đọc `scope` từ AS trusted principal.
- Chỉ cho phép danh sách scope thuộc catalog của orders-api.
- Không tự cấp `ROLE_ADMIN`.
- Từ chối mọi quyền vượt resource/issuer đã đăng ký.
- Ghi metric `security.introspection.outcome` với enum, không raw token.

Khi thực hiện, nên có test xác minh **không thể vượt quyền bằng cách Client gửi header `X-Scope` hoặc `X-Role`**.

## 23. Checklist triển khai và bảo vệ SpringOpaqueTokenIntrospector

### 23.1. Dependency và wiring

- [ ] Đã biết chính xác Spring Security version và class `SpringOpaqueTokenIntrospector` có sẵn hay không.
- [ ] Constructor/builder được kiểm tra theo Javadoc của version.
- [ ] Spring Boot dependency có phiên bản tương thích qua BOM/parent.
- [ ] Đã chọn đúng Servlet `OpaqueTokenIntrospector` hoặc Reactive tương ứng.
- [ ] SecurityFilterChain bật `oauth2ResourceServer(...opaqueToken(...))`.
- [ ] Bean introspector thực tế được chain sử dụng, không bị auto-config khác ghi đè.
- [ ] Không có SecurityFilterChain/matcher khiến API route được bypass.
- [ ] CSRF/CORS/session policy phù hợp mô hình Bearer-only hay hybrid cookie.

### 23.2. Endpoint và credential

- [ ] Introspection URI đúng endpoint RFC 7662, không phải issuer/token/JWKS/revoke URI.
- [ ] URI là HTTPS, hostname/certificate được xác minh.
- [ ] Endpoint đến từ cấu hình registry tin cậy; không dùng Client input.
- [ ] HTTP redirects đến host khác không được follow mang raw token/RS credential.
- [ ] Caller authentication method đúng AS registration.
- [ ] RS introspection secret/private key được bảo vệ bằng secret manager.
- [ ] Secret không nằm trong source, image, CI logs, Actuator, trace.
- [ ] Có rotation/revocation procedure cho RS credential.
- [ ] AS giới hạn metadata theo RS caller/audience khi có thể.
- [ ] Network egress, proxy và telemetry bảo vệ raw token/secret.

### 23.3. Token validation và quyền

- [ ] Response `active` được kiểm tra theo Boolean và schema.
- [ ] Missing/malformed metadata không làm token được cho qua.
- [ ] Audience chính xác với RS hiện tại, hoặc có bằng chứng binding tin cậy tương đương.
- [ ] Issuer/AS source được cấu hình tin cậy; không chấp nhận AS tùy tiện.
- [ ] Scope mapping thành `SCOPE_` đúng contract, không dùng substring.
- [ ] Route scope policy được test từng method/path.
- [ ] Time constraints, token type, revocation được xử lý theo AS contract.
- [ ] Sender proof DPoP/mTLS được xác minh nếu token/API yêu cầu.
- [ ] Service layer kiểm tra quyền subject/Client/tenant/object.
- [ ] Token của API khác không tự được nhận vì cùng AS.
- [ ] Multi-audience, multi-issuer, client credentials có policy rõ.

### 23.4. Reliability, cache, incident

- [ ] HTTP introspection có timeout hữu hạn và connection pooling phù hợp.
- [ ] Retry/backoff/circuit breaker có overall deadline và không fail open.
- [ ] AS 401 caller được phân biệt với `active:false`.
- [ ] Outage AS không biến thành `permitAll`.
- [ ] Cache (nếu có) giới hạn TTL, không vượt token exp.
- [ ] Cache key chứa đúng issuer/RS caller/tenant/policy context.
- [ ] Đã đo revocation propagation và security SLO.
- [ ] Metrics phân loại active/inactive/unverifiable, aud/scope deny.
- [ ] Logs/traces không có token, RS secret, full metadata.
- [ ] Có runbook AS outage, secret rotation và token/credential leakage.

### 23.5. Kiểm thử

- [ ] Unit test audience decorator với aud đúng/sai/thiếu/multi-aud/malformed.
- [ ] MockMvc policy test dùng `opaqueToken()` nhưng không xem đó là HTTP test.
- [ ] Integration test AS stub gọi HTTP thật với RS credential test.
- [ ] Test active:false, 401 caller, 429/5xx, TLS, timeout, malformed JSON.
- [ ] Test wrong audience ngay cả khi `scope` trùng tên endpoint.
- [ ] Test object/tenant access, không chỉ route scope.
- [ ] Test expiry/revocation/cache TTL và AS replica lag.
- [ ] Test trực tiếp backend, gateway, header spoofing.
- [ ] Test DPoP/mTLS nếu profile được triển khai.
- [ ] Regression tests khi nâng Spring Security/HTTP client version.

## 24. Những hiểu nhầm phổ biến

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “SpringOpaqueTokenIntrospector là Authorization Server.” | Nó là một implementation introspection ở **Resource Server**, không phát token. |
| “Opaque token giống JWT được mã hóa.” | Opaque là token handle/chuỗi không tự chứa claim để RS tự kiểm chứng cục bộ theo cách JWT. |
| “Chỉ cần SpringOpaqueTokenIntrospector là API an toàn.” | Còn phải kiểm tra audience, scope, expiry, sender binding và quyền object. |
| “HTTP 200 introspection nghĩa token active.” | Trường Boolean `active` có thể false. |
| “active=true dùng được mọi API tin AS đó.” | Mỗi RS phải chấp nhận đúng audience/resource. |
| “Spring mặc định luôn kiểm tra audience đúng application name.” | Không được giả định; định nghĩa và test policy riêng. |
| “Thiếu aud tức là không giới hạn audience.” | Thiếu chứng cứ phải từ chối hoặc dùng binding trusted tương đương. |
| “Scope orders:read chứng minh token dành cho orders-api.” | Scope và audience độc lập. |
| “SCOPE_orders:read tương đương ROLE_ADMIN.” | Authority conventions khác nhau. |
| “Một quyền đọc cho phép xem mọi object.” | Domain layer phải kiểm tra subject/tenant/ownership. |
| “Client ID là thông tin đủ để xác thực Client.” | Client ID là định danh; confidential client auth cần credential phù hợp. |
| “RS introspection secret là Client secret của người dùng.” | Thường là credential riêng của RS caller. |
| “JWT decoder có thể tự xác minh mọi opaque token.” | Opaque introspection và JWT local verification khác nhau. |
| “SpringOpaque và Nimbus có constructor giống nhau.” | API thay đổi theo version; dùng interface và kiểm tra Javadoc. |
| “Constructor/RestClient mặc định chắc có timeout an toàn.” | Phải xác minh và cấu hình/test HTTP client thực tế. |
| “AS 401 introspection nghĩa token Client đã revoke.” | Có thể credential RS sai, đó là dependency/caller failure. |
| “AS timeout thì tự coi token inactive.” | Đó là **unverifiable**, không phải kết luận RFC 7662. |
| “AS down thì trả principal tạm cho tiện.” | Đây là fail open, có thể tạo privilege escalation. |
| “Cache active được dùng mãi khi AS lỗi.” | TTL hữu hạn, không quá exp, đúng caller/context. |
| “Revoke ở DB nghĩa mọi RS chặn tức thì.” | Cache/replica/event/in-flight requests gây độ trễ. |
| “DPoP/mTLS chỉ cần introspection cnf là đủ.” | Còn phải xác minh **sender proof** trên request. |
| “Opaque token không cần chống lộ qua log.” | Raw Bearer token bị lộ vẫn có thể replay. |
| “MockMvc opaqueToken() đã test SpringOpaqueTokenIntrospector.” | Helper có thể tạo Authentication mà không gọi HTTP AS. |
| “CORS là đủ để bảo vệ API.” | CORS là browser policy, không thay Bearer validation. |
| “Nếu token active thì không cần idempotency.” | Token đúng vẫn có thể gửi lặp nghiệp vụ; cần transaction/idempotency. |
| “Thay secret RS sẽ tự thu hồi token Client.” | Token lifecycle và RS caller credential là hai hệ trạng thái khác nhau. |

## 25. Câu hỏi tự kiểm tra

1. `OpaqueTokenIntrospector` là interface làm gì? `SpringOpaqueTokenIntrospector` đứng ở đâu trong pipeline của RS?
2. Vai trò của AS và RS khác nhau thế nào khi xử lý opaque Bearer token?
3. Vì sao RS không được suy quyền chỉ từ hình dạng chuỗi opaque token?
4. Trong RFC 7662, request introspection có các field quan trọng nào?
5. `active:false` HTTP 200 khác HTTP 401 của AS introspection ở điểm nào?
6. Vì sao HTTP 200 chưa đủ chứng minh token active?
7. So sánh SpringOpaqueTokenIntrospector, NimbusOpaqueTokenIntrospector và JwtDecoder.
8. Vì sao cần kiểm tra API/constructor/builder theo Spring Security version?
9. Ba properties Boot nào thường cấu hình introspection URI, client ID và secret của RS?
10. Vì sao secret đó không phải Client secret của public SPA?
11. Vì sao `security.expected-audience` trong ví dụ không tự làm Spring kiểm tra audience?
12. Token active=true, aud=payments-api, scope=orders:read đến orders-api: RS phải làm gì?
13. Vì sao code decorator không được bỏ qua exception từ delegate?
14. Vì sao phải exact-match audience thay vì startsWith?
15. Nếu `aud` không được AS trả, những phương án kiểm chứng nào có thể dùng?
16. Phân biệt issuer AS, audience RS, scope endpoint, subject user/Client và quyền object.
17. Scope được chuyển thành `SCOPE_` authority thế nào? `ROLE_` khác gì?
18. Client credentials principal có thể khác user-delegated principal ở điểm nào?
19. Trong mô hình multi-issuer, có được chọn arbitrary introspection URL từ header của Client không?
20. Vì sao cross-host redirects có thể làm lộ RS secret và Bearer token?
21. Các timeout/giới hạn nào cần đặt cho HTTP client gọi AS?
22. Retry `active:false` có hợp lý không? Khi nào retry 5xx có thể phù hợp?
23. Khi circuit breaker mở và cache hết hạn, vì sao RS phải fail closed?
24. Positive cache cần giới hạn TTL bằng exp thế nào?
25. Nếu AS revoke sau 5 giây, RS positive cache TTL 30 giây, độ trễ nhận biết có thể còn bao lâu trong ví dụ giản lược?
26. Vì sao cache metadata cần phân tách theo introspection caller, issuer và tenant?
27. AS trả 401 vì RS secret sai: có nên yêu cầu mọi Client refresh access token không?
28. Token có `cnf.jkt` nhưng không có DPoP proof: RS cần làm gì?
29. Tại sao mTLS-bound token không tự chặn người dùng truy cập object sai tenant?
30. Khi token bị ghi vào trace, ngoài AT còn phải kiểm tra những credential nào?
31. MockMvc `opaqueToken()` chứng minh điều gì, và bỏ qua phần nào?
32. Hãy thiết kế AS stub integration test chứng minh SpringOpaqueTokenIntrospector gọi đúng URI/caller credentials.
33. Hãy tạo unit test cho decorator với audience dạng String, List, null và malformed type.
34. Khi token đúng aud/scope nhưng 403 ở service, những nguyên nhân nghiệp vụ nào nên kiểm tra?
35. Khi nâng major version Spring Security, những điểm tương thích nào cần xác minh trước rollout?

**Ghi nhớ:** `SpringOpaqueTokenIntrospector` là **implementation để Resource Server thực hiện RFC 7662 introspection cho opaque access token** theo capability của Spring Security version đang dùng. Nó giúp chuyển token được AS xác minh thành principal/authority để Spring Security xử lý request; **nó không thay toàn bộ authorization policy**. Ứng dụng phải kiểm tra **issuer/AS trust, audience, scope, expiration, revocation, sender binding và quyền subject/tenant/object**, đồng thời bảo vệ **introspection URI và RS credential**. Khi AS lỗi và không có evidence cache hợp lệ, **fail closed**; khi có cache phải đo TTL và revocation lag. Kiểm thử đúng **HTTP integration + audience decorator**, không dựa duy nhất vào MockMvc mock token.

## Tài liệu tham khảo

- [Spring Security Reference — OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security Reference — Opaque Token Resource Server, Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html#oauth2resourceserver-opaque-architecture)
- [Spring Security API Javadoc](https://docs.spring.io/spring-security/site/docs/current/api/)
- [Spring Security Reference — Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html)
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security Reference — Testing OAuth 2.0 Resource Servers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Boot Reference — Security/OAuth 2.0 Resource Server](https://docs.spring.io/spring-boot/reference/web/spring-security.html)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 mTLS and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
