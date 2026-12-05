# WebTestClient với bearer token: kiểm thử Spring Security cho OAuth 2.0 opaque access token

> **Chương:** Testing Spring Security  
> **Bài học:** WebTestClient với bearer token  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu:** Biết dùng **WebTestClient** để kiểm thử API bảo vệ bằng **Spring Security WebFlux Resource Server** và **OAuth 2.0 opaque access token**; phân biệt test gắn sẵn Authentication qua **mockOpaqueToken()** với test trình **Authorization: Bearer** đi qua **SecurityWebFilterChain → ReactiveOpaqueTokenIntrospector → Authorization Server**. Xây dựng test positive/negative cho HTTP status, Bearer challenge, scope, audience, expiration, tenant, ownership, revocation, caching, lỗi AS và không có business side effects. Nhận biết ranh giới giữa in-process WebTestClient, HTTP live-server test, Spring MVC/MockMvc và sender-bound DPoP/mTLS.

## 1. Tại sao kiểm thử bearer token bằng WebTestClient?

Một API có thể chạy đúng về mặt business nhưng **mở nhầm endpoint**, **gán sai authority** hoặc **chấp nhận opaque token chưa xác minh**. Ngược lại, một token hợp lệ có thể bị từ chối khi AS introspection scope metadata không được ánh xạ đúng.

Ví dụ:

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
Accept: application/json
~~~

Trong hệ thống OAuth 2.0 dùng opaque token, Resource Server (RS) thường không giải mã token để kiểm chữ ký JWT cục bộ; nó hỏi Authorization Server (AS) qua **OAuth 2.0 Token Introspection (RFC 7662)**. AS có thể trả:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "client_id": "orders-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

RS còn phải kiểm token dành cho **orders-api**, chưa hết hạn, có **orders:read**, có quyền trong tenant và trên Order 123.

**WebTestClient** giúp gửi HTTP request và kiểm response ở các ranh giới ấy. Nhưng phải chọn **đúng cách sử dụng**: test principal giả lập, test filter trong JVM hay test qua HTTP cổng thật.

### 1.1. Các câu hỏi trọng tâm

- WebTestClient khác MockMvc như thế nào?
- mockOpaqueToken() giúp kiểm gì, và bỏ qua bước nào?
- Làm sao gửi **raw Bearer token** để kích hoạt ReactiveOpaqueTokenIntrospector?
- Vì sao test 403 có thể xanh nhưng lỗi là CSRF, không phải thiếu scope?
- Làm sao kiểm **401 invalid_token** và **403 insufficient_scope** chính xác?
- AS active=true có đủ cho phép gọi orders-api không?
- Khi AS timeout, có thể giả principal để tăng availability không?
- Cache/revocation và các concurrent requests làm test bỏ sót lỗi gì?
- Khi nào WebTestClient chạy ngoài JVM và security mutators không còn tác dụng?
- Làm sao bảo đảm denied request không gây side effect?

### 1.2. Bộ kiểm thử cần xây

~~~text
Scope/domain policy unit tests
   + WebTestClient mockOpaqueToken tests
   + Raw Authorization header + fake reactive introspector
   + Real HTTP introspection client + mock AS
   + HTTP live-server/gateway and AS staging contracts
   + Cache, revocation, AS outage and concurrency tests
   + Negative authorization/side-effect regression tests
~~~

Mỗi tầng chứng minh **một khía cạnh khác nhau**.

## 2. Chọn đúng Spring stack: WebFlux, Servlet và WebTestClient

| Stack | Web security object | Introspector | Test tool thường dùng |
|---|---|---|---|
| **Reactive WebFlux** | **SecurityWebFilterChain**, **ServerHttpSecurity** | **ReactiveOpaqueTokenIntrospector** | **WebTestClient** |
| **Servlet Spring MVC** | **SecurityFilterChain**, **HttpSecurity** | **OpaqueTokenIntrospector** | **MockMvc**; có thể dùng MockMvcWebTestClient bridge |

Bài này tập trung **Spring Security WebFlux**. API Servlet không thể bê nguyên sang reactive.

### 2.1. WebFlux và blocking I/O

Reactive pipeline không có nghĩa mọi thư viện đều non-blocking. Dùng một blocking HTTP client hoặc Servlet introspector sai lớp trong WebFlux có thể block event-loop và gây latency/throughput bugs. Phải kiểm client HTTP và timeouts phù hợp runtime.

### 2.2. Các chế độ WebTestClient

- **bindToController(...)**: dựng controller tests, không mặc định chạy production security filters.
- **bindToApplicationContext(...).apply(springSecurity())**: gắn in-process WebFlux context cùng test security.
- **@SpringBootTest + @AutoConfigureWebTestClient**: Boot cung cấp WebTestClient theo context và web environment.
- **bindToServer().baseUrl(...)**: gọi HTTP network tới server đang chạy.

### 2.3. mockOpaqueToken() là test-only in-process mutator

SecurityMockServerConfigurers.mockOpaqueToken() tạo OAuth2-authenticated test context khi chạy trên test exchange phù hợp. Nó **không là token issuer**, **không gọi AS**, và không biến một Bearer token giả ngoài Internet thành token hợp lệ.

### 2.4. Test qua HTTP network

Với bindToServer() hoặc RANDOM_PORT, một Java object Authentication không thể được gửi qua HTTP bằng mockOpaqueToken(). Server phải xử lý **Authorization: Bearer** và tự xác minh credentials. Dùng test tokens được AS staging/mock AS chấp nhận.

### 2.5. Dự án Servlet muốn dùng WebTestClient

Spring Test có MockMvcWebTestClient bridge, nhưng test setup khác WebFlux. Trong Servlet stack, MockMvc với SecurityMockMvcRequestPostProcessors.opaqueToken() thường trực tiếp hơn. Không dùng SecurityMockServerConfigurers cho một HttpSecurity application rồi cho rằng security path tương đương.

## 3. Bearer opaque token đi qua WebFlux SecurityWebFilterChain

~~~mermaid
sequenceDiagram
    autonumber
    participant C as WebTestClient/Client
    participant S as SecurityWebFilterChain
    participant I as ReactiveOpaqueTokenIntrospector
    participant A as Authorization Server
    participant Z as Authorization
    participant D as Domain Service

    C->>S: Authorization: Bearer T
    S->>I: introspect(T)
    I->>A: HTTPS POST /introspect
    A-->>I: active, scope, aud, exp
    I-->>S: Mono<OAuth2AuthenticatedPrincipal>
    S->>Z: Authentication + SCOPE_ authorities
    alt Missing scope
        Z-->>C: 403 insufficient_scope
    else Scope present
        Z->>D: Verify tenant, owner, business policy
        alt Object access denied
            D-->>C: 403 or 404 concealment
        else Allowed
            D-->>C: Business response
        end
    end
~~~

Sơ đồ mô tả kiến trúc điển hình; exception handling và headers phụ thuộc Spring Security version/customization.

### 3.1. Ba chức năng độc lập

1. **Token extraction:** đọc Authorization header.
2. **Authentication:** introspection với trusted AS và chuyển metadata thành principal.
3. **Authorization:** kiểm HTTP/method scopes, tenant, owner và business policy.

### 3.2. Scope không thay object authorization

Một token orders:read không đương nhiên cho phép đọc order của tenant khác hoặc của người dùng không có quyền. WebTestClient phải có cả **thiếu scope** và **có scope nhưng owner/tenant deny** tests.

### 3.3. JWT test helper khác opaque token helper

mockJwt() tạo principal giả theo JWT tests, không chứng minh đường OpaqueTokenIntrospector. Với opaque token dùng **mockOpaqueToken()** cho authorization tests và **raw Bearer header** cho authentication tests.

## 4. Xây policy rõ để có test oracle

| Operation | Request | OAuth scope | Domain requirement |
|---|---|---|---|
| Đọc order | GET /api/orders/{id} | orders:read | Tenant + ownership |
| Tạo order | POST /api/orders | orders:write | Tenant được phép tạo |
| Hủy order | POST /api/orders/{id}/cancel | orders:cancel | Owner/delegate; order cancellable |
| Export | GET /api/orders/export | orders:read **AND** orders:export | Export permission |
| Public health | GET /health/public | Không cần token | Chỉ public information |
| Khác | Any | Default deny | Không tự cấp quyền |

Đây là policy minh họa. Scopes là custom API grants, không phải scope names do OAuth chuẩn hóa.

### 4.1. Điều kiện pass

~~~text
Verified active access token
AND right issuer/resource audience
AND not expired, correct token class
AND required scopes
AND tenant/membership/ownership grants
AND business state permits operation
=> execute request
~~~

### 4.2. Không mặc định scope hierarchy

orders:write không tự bao gồm orders:read, orders:cancel hoặc orders:export. Nếu business thực sự muốn hierarchy, phải có policy mapping đáng tin và tests riêng.

### 4.3. Route precedence

GET /api/orders/export có thể match /api/orders/**. Test phải chứng minh read-only token không được export khi policy đòi cả read lẫn export.

### 4.4. Test cùng path nhiều methods

GET, POST, PATCH, DELETE là các thao tác khác. Chỉ có GET tests không chứng minh policy cho DELETE hay POST.

## 5. Dependencies cho Spring Security WebFlux tests

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-webflux</artifactId>
    </dependency>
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

Dùng dependency management/BOM tương thích; không chèn version tùy tiện.

### 5.1. Các static imports quan trọng

~~~java
import org.springframework.test.web.reactive.server.WebTestClient;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockOpaqueToken;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
~~~

Các API/phương thức có thể thay đổi theo Spring Security version; cần đối chiếu Javadoc/BOM thực tế.

### 5.2. Test annotation

- **@WebFluxTest:** test slice; có thể cần @Import security configuration và test beans.
- **@SpringBootTest(webEnvironment = MOCK)** + **@AutoConfigureWebTestClient:** in-process application context.
- **@SpringBootTest(webEnvironment = RANDOM_PORT):** embedded server, HTTP thật.
- **@TestConfiguration:** cung cấp test-specific beans khi cần.

### 5.3. Không sử dụng fake introspector trong production

Test bean cố định trả authenticated principal chỉ được dùng trong test context. Production phải sử dụng trusted AS-introspection configuration.

## 6. SecurityWebFilterChain cho WebFlux Resource Server

~~~java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.authorization.AuthorizationDecision;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class OrdersReactiveSecurity {

    private static boolean hasAuthority(
            Authentication authentication, String required) {
        return authentication.getAuthorities().stream()
            .anyMatch(a -> required.equals(a.getAuthority()));
    }

    @Bean
    SecurityWebFilterChain ordersApi(
            ServerHttpSecurity http,
            ReactiveOpaqueTokenIntrospector introspector) {

        return http
            .authorizeExchange(exchange -> exchange
                .pathMatchers(HttpMethod.GET, "/health/public")
                    .permitAll()
                .pathMatchers(HttpMethod.GET, "/api/orders/export")
                    .access((authentication, context) ->
                        authentication.map(actor -> new AuthorizationDecision(
                            hasAuthority(actor, "SCOPE_orders:read")
                                && hasAuthority(actor, "SCOPE_orders:export"))))
                .pathMatchers(HttpMethod.POST, "/api/orders/*/cancel")
                    .hasAuthority("SCOPE_orders:cancel")
                .pathMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders:write")
                .pathMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyExchange().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque -> opaque.introspector(introspector)))
            .build();
    }
}
~~~

**Chú ý:** Rule export dùng Reactive AuthorizationManager lambda để kiểm **AND** hai authorities SCOPE_orders:read và SCOPE_orders:export. Đây là một cách tường minh; có thể thay bằng component reusable phù hợp Spring version và kiểm thử đầy đủ. Các đoạn Java theo Spring Security hiện đại; cần đối chiếu version/BOM.

### 6.1. CSRF là quyết định theo threat model

Nếu API là stateless Bearer-only không dùng ambient browser cookies, CSRF policy có thể được điều chỉnh sau review. Nếu dựa cookie/session, CSRF protection có thể thiết yếu. **Không tắt CSRF chỉ để cho POST test xanh.**

### 6.2. Method security bổ sung cho AND

~~~java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:read') and "
  + "hasAuthority('SCOPE_orders:export')"
)
public Mono<ExportView> exportOrders() {
    // Also enforce per-tenant/per-object authorization.
}
~~~

Cần bật **@EnableReactiveMethodSecurity**, gọi qua Spring-managed proxy và có type ExportView do ứng dụng định nghĩa. Khi HTTP rule đã enforce AND, method-security rule bổ sung bảo vệ cùng business method trước các đường gọi khác, không thay thế tenant/ownership checks.

### 6.3. Default deny

Dùng anyExchange().denyAll() tránh vô tình cho phép new route chỉ vì user authenticated. Những endpoints public/internal phải khai báo explicit policy riêng.

## 7. mockOpaqueToken(): chèn OAuth2 test principal

Trong WebFlux security tests:

~~~java
webTestClient
    .mutateWith(mockOpaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read")))
    .get()
    .uri("/api/orders/123")
    .exchange()
    .expectStatus().isOk();
~~~

Test này giả định order fixture cho phép đọc và WebTestClient đã gắn Spring Security. Nó **không gọi AS**.

### 7.1. Test read-only không được cancel

~~~java
webTestClient
    .mutateWith(mockOpaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read")))
    .post()
    .uri("/api/orders/123/cancel")
    .exchange()
    .expectStatus().isForbidden();
~~~

Cần lưu ý CSRF: nếu CSRF bật, test này có thể bị 403 trước scope check. Ở phần sau ta sẽ đưa CSRF test token hoặc cấu hình stateless bearer theo đúng risk model.

### 7.2. Test có cancel scope

~~~java
webTestClient
    .mutateWith(mockOpaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:cancel")))
    .post()
    .uri("/api/orders/123/cancel")
    .exchange()
    .expectStatus().is2xxSuccessful();
~~~

Kết quả chỉ phù hợp khi order có thể cancel, body/CSRF và tenant/owner đều đúng.

### 7.3. mockOpaqueToken() không kiểm những gì?

- Bearer header parsing.
- AS active=true/false.
- AS HTTPS caller credentials.
- Scope JSON conversion thành SCOPE_ authorities.
- Audience, expiration, token class.
- Introspection cache/revocation.
- DPoP/mTLS sender proof.

Bởi thế mockOpaqueToken() phù hợp **authorization-with-fixture**, không phải full authentication test.

## 8. Gắn WebTestClient vào in-process Spring Security context

Không dùng Boot injected WebTestClient? Có thể build client:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

class OrdersWebFluxSecurityTest {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient
            .bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }
}
~~~

Đây là test skeleton: cần Spring test context annotations và controller/security bean fixtures phù hợp.

### 8.1. Vì sao apply(springSecurity())?

Nó gắn security filter/test configuration vào in-process WebFlux test setup. Nếu chỉ bindToController không có security filters, request không token có thể 200 dù production sẽ 401.

### 8.2. Kiểm negative control

~~~java
client.get()
    .uri("/api/orders/123")
    .exchange()
    .expectStatus().isUnauthorized();
~~~

Nếu endpoint được bảo vệ nhưng test trả 200, phải kiểm binding/chain/authentication, không đơn giản sửa expected status.

### 8.3. Client setup không thay server thật

MutateWith(mockOpaqueToken()) chỉ hoạt động trên test exchange trong process; HTTP network clients không gửi Java Authentication qua wire.

## 9. Spring Boot WebTestClient test setup

Với WebFlux application, có thể để Spring Boot inject WebTestClient vào integration test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockOpaqueToken;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureWebTestClient
class OrdersReactiveScopeTest {

    @Autowired
    WebTestClient client;

    @Test
    void readScopeCanReadOwnedOrder() {
        client.mutateWith(mockOpaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_orders:read")))
            .get()
            .uri("/api/orders/123")
            .exchange()
            .expectStatus().isOk();
    }
}
~~~

Ví dụ chỉ chạy đúng khi application có WebFlux, security chain, controller và test fixture cho phép actor đọc order 123. Với **@WebFluxTest**, phải bảo đảm import đúng SecurityWebFilterChain và các beans liên quan.

### 9.1. Fixtures tách biệt

Mỗi test phải có data/actor tường minh; tránh dùng principal mặc định sở hữu mọi quyền hoặc test database bất kỳ. Nếu chỉ kiểm HTTP policy, dùng test endpoint và service mock giới hạn; nếu kiểm domain, cần repository fixtures thật.

### 9.2. Security context phải thực sự được gắn

Nếu WebTestClient chỉ bindToController mà không attach security, tests có thể trả 200 khi không Bearer. Negative control GET protected endpoint không token → 401 giúp phát hiện thiếu filter chain.

### 9.3. Live server khác in-process

Với @SpringBootTest(RANDOM_PORT) và WebTestClient qua HTTP network, Java Authentication được mockOpaqueToken đưa vào **client test process**, không thể tự chuyển sang server. Phải gửi raw Authorization Bearer và có trusted test AS/stub.

## 10. Mock principal và raw Bearer header kiểm được gì?

| Khả năng | mockOpaqueToken() | Raw Bearer token |
|---|---|---|
| Kiểm HTTP authority rule | Có | Có |
| Chèn Principal giả trong in-process test | Có | Không |
| Kiểm Bearer header parsing | Không | Có |
| Kích hoạt ReactiveOpaqueTokenIntrospector | Không ở đường mock | Có với filter chain thật |
| Kiểm active=false và invalid token | Không | Có khi delegate/AS stub xử lý |
| Kiểm wire JSON scope mapping | Không | Chỉ khi dùng real introspection client + AS HTTP stub |
| Kiểm audience/expiration | Không tự kiểm | Nếu RS policy/delegate kiểm |
| Dùng trong HTTP live server test | Không inject security context qua wire | Có |
| Phát hiện sai bean introspector | Không | Có |
| Kiểm revocation/cache | Không | Có với fixture state/time phù hợp |

### 10.1. Chọn một test theo mục tiêu

- **Authorization unit/web test:** mockOpaqueToken() với authorities đúng yêu cầu.
- **Authentication wiring test:** raw Authorization header + fake ReactiveOpaqueTokenIntrospector.
- **AS contract test:** real reactive introspection client + mock HTTP AS, kiểm form payload/JSON/error.
- **Deployment test:** HTTP live server/staging qua actual Gateway/TLS.

### 10.2. Một lỗi thường thấy

Mock principal đã có SCOPE_orders:read nên GET test pass. Nhưng AS production trả scope ở format không tương thích mapper; principal thực thiếu authority. Chỉ raw-header + AS stub mới phát hiện.

### 10.3. Không suy từ mockOpaqueToken() rằng token có thể được AS cấp

Test helper không biết Client registration, user consent, requested audience, revocation hoặc token lifespan. Nó không chứng minh AS thực sự sẽ cấp grants đang giả lập.

## 11. 401 Unauthorized: test request không có token

Một protected route cần challenge đúng khi không có credential:

~~~java
client.get()
    .uri("/api/orders/123")
    .exchange()
    .expectStatus().isUnauthorized()
    .expectHeader().exists("WWW-Authenticate");
~~~

Trong OAuth Bearer, challenge điển hình:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
~~~

### 11.1. Missing credential khác invalid token

Không có token thường trả 401 Bearer challenge **không error code**; có Bearer token nhưng AS trả inactive/expired/revoked thường trả 401 với error="invalid_token", theo RFC 6750. Test riêng.

### 11.2. Public endpoints

Một GET /health/public được phép không token có thể trả 200, nhưng public response không được tiết lộ sensitive diagnostics. Public path test không thay negative control trên protected path.

### 11.3. Không rò session giữa requests

Gọi một request với mockOpaqueToken rồi request khác **không mutation**; protected path phải đòi authentication. Tránh globally mutated WebTestClient và singleton mutable security context.

### 11.4. No side effects

Unauthorized request không được gọi domain handler hoặc trả order data. Nếu business write diễn ra rồi response mới bị 401, đó vẫn là security bug.

## 12. 403 Forbidden: authenticated Bearer nhưng scope thiếu

Ví dụ Client có principal SCOPE_orders:read, muốn hủy order cần SCOPE_orders:cancel:

~~~java
client.mutateWith(mockOpaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read")))
    .post()
    .uri("/api/orders/123/cancel")
    .exchange()
    .expectStatus().isForbidden();
~~~

Nếu CSRF bật, kết quả 403 có thể do thiếu CSRF. Test cần positive control hoặc thêm CSRF test token như phần tiếp theo.

### 12.1. Positive control có scope hủy

~~~java
client.mutateWith(mockOpaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:cancel")))
    .post()
    .uri("/api/orders/123/cancel")
    .exchange()
    .expectStatus().is2xxSuccessful();
~~~

Muốn pass, cần order fixture cancellable, đúng tenant/owner và CSRF setup tương thích.

### 12.2. Bearer insufficient_scope

RFC 6750 khuyến nghị HTTP 403 khi token hợp lệ không đủ scope. Response có thể là:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope"
Cache-Control: no-store
~~~

Spring WebFlux Bearer access denied handler có thể tạo challenge tương ứng nếu xác thực Bearer principal và cấu hình phù hợp. Header cụ thể cần test trên Spring version thực tế.

### 12.3. Thiếu scope khác domain deny

Token có SCOPE_orders:read nhưng resource thuộc tenant khác có thể nhận 403 hoặc 404 concealment. Không gọi thiếu scope chỉ vì user không có quyền sở hữu object.

### 12.4. Đừng refresh token vô hạn do 403

Một token mới với cùng grant scopes thường vẫn thiếu quyền. Client cần authorized grant/consent/admin flow nếu có thể xin thêm scope, không sửa claim thủ công hoặc tạo refresh loop.

## 13. POST scope test và CSRF: tránh false positive

Khi CSRF đang bật, POST thiếu CSRF token có thể 403 ngay cả khi principal có mọi scopes. Đây không phải bằng chứng scope guard đúng.

### 13.1. Reactive csrf() test mutator

~~~java
client.mutateWith(mockOpaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read")))
    .mutateWith(csrf())
    .post()
    .uri("/api/orders/123/cancel")
    .exchange()
    .expectStatus().isForbidden();
~~~

csrf() ở đây được import từ SecurityMockServerConfigurers. Test client phải gắn Spring Security context và CSRF policy bật phù hợp.

### 13.2. Positive control có csrf()

~~~java
client.mutateWith(mockOpaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:cancel")))
    .mutateWith(csrf())
    .post()
    .uri("/api/orders/123/cancel")
    .exchange()
    .expectStatus().is2xxSuccessful();
~~~

Nếu cả read-only lẫn cancel-scope đều bị 403, cần kiểm xem có lỗi CSRF, domain ownership, request body hay route matcher không.

### 13.3. Test CSRF riêng

Giữ principal có đầy đủ scope nhưng bỏ csrf() để xác minh CSRF filter nếu application yêu cầu. Đừng vô hiệu hóa CSRF chỉ để test scope pass; quyết định disable phải dựa trên threat model (Bearer-only stateless API vs cookie/session).

### 13.4. CORS preflight không phải scope

Browser gửi OPTIONS preflight để xin phép gửi Authorization header. Nếu CORS/Gateway config sai, browser có thể hiển thị lỗi liên quan 401/403. Test CORS riêng, không coi đó là missing scope.

## 14. Scope exact match, AND/OR và multiple authorities

Spring Resource Server thường biểu diễn scopes đã được AS xác minh bằng **SCOPE_** authorities.

| Token authorities | Required | Scope decision |
|---|---|---|
| SCOPE_orders:read | SCOPE_orders:read | Allow |
| SCOPE_orders:read | SCOPE_orders:cancel | Deny |
| SCOPE_orders:cancel-other | SCOPE_orders:cancel | Deny |
| SCOPE_orders:Cancel | SCOPE_orders:cancel | Deny nếu exact |
| SCOPE_orders:* | SCOPE_orders:cancel | Deny nếu không có custom wildcard |
| ROLE_ADMIN | SCOPE_orders:cancel | Deny nếu không có explicit mapping |
| SCOPE_orders:cancel | SCOPE_orders:cancel | Allow |
| (empty) | SCOPE_orders:read | Deny |

### 14.1. Không dùng prefix matching

Sai:

~~~java
boolean allowed = authorities.stream()
    .anyMatch(a -> a.getAuthority().startsWith("SCOPE_orders:"));
~~~

Không nên cho orders:read pass một endpoint orders:cancel chỉ vì cùng prefix.

### 14.2. AND trên export

Contract export cần cả **orders:read và orders:export**:

~~~text
read only:       DENY
export only:     DENY
read + export:   ALLOW scope condition
none:            DENY
~~~

Cấu hình SecurityWebFilterChain ở mục 6 đã áp **AND** tại HTTP layer; test export-only phải bị từ chối. Nếu ai đó đổi rule thành chỉ yêu cầu SCOPE_orders:export, negative test sẽ phát hiện regression.

### 14.3. OR khi policy cho phép

Nếu GET audit cho phép orders:read hoặc orders:audit, test read-only và audit-only được quyền, unrelated profile:read bị deny. Không dùng OR khi contract cần AND.

### 14.4. Unknown authorities

ROLE_SUPERADMIN hoặc SCOPE_orders:read-all không tự khớp SCOPE_orders:read. Custom hierarchy/mapping cần allowlist và test riêng.

## 15. mockOpaqueToken() với principal attributes

Có thể tạo test principal mang metadata cho domain policy:

~~~java
client.mutateWith(mockOpaqueToken()
        .attributes(attrs -> {
            attrs.put("sub", "user-42");
            attrs.put("tenant_id", "alpha");
        })
        .authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read")))
    .get()
    .uri("/api/tenants/alpha/orders/123")
    .exchange()
    .expectStatus().isOk();
~~~

### 15.1. tenant_id là custom claim

RFC 7662 không bắt buộc tenant_id. Nếu application cần nó, AS–RS profile phải quy định rõ nguồn, kiểu dữ liệu và freshness, và RS fail closed khi metadata bắt buộc bị thiếu.

### 15.2. Wrong-tenant negative control

~~~java
client.mutateWith(mockOpaqueToken()
        .attributes(attrs -> attrs.put("tenant_id", "alpha"))
        .authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read")))
    .get()
    .uri("/api/tenants/beta/orders/987")
    .exchange()
    .expectStatus().isForbidden();
~~~

Nếu API chọn che sự tồn tại của object bằng 404, dùng isNotFound() theo contract thay vì isForbidden(). Cả hai đều **không được trả Beta record**.

### 15.3. Requested tenant chỉ là mục tiêu

Path/header X-Tenant-ID do Client tự khai không chứng minh quyền tenant. So verified tenant grant với requested tenant và database row tenant trong domain layer.

### 15.4. Kiểm object ownership

Ngay cả verified tenant Alpha, order Alpha có thể thuộc user khác. Scope orders:read không tự cấp quyền đọc mọi order; test owner/delegation và tenant-filtered DB queries.

## 16. Denied request không được có side effects

HTTP 403 đúng status chưa đủ nếu business logic đã mutate dữ liệu trước khi lỗi được phát sinh.

### 16.1. Verify không gọi cancellation service do scope filter

~~~java
client.mutateWith(mockOpaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read")))
    .mutateWith(csrf())
    .post()
    .uri("/api/orders/123/cancel")
    .exchange()
    .expectStatus().isForbidden();

// In a fixture with mock controller dependency:
verifyNoInteractions(cancellationService);
~~~

Nếu controller/service đã được gọi rồi domain từ chối, verifyNoInteractions có thể không phù hợp; hãy kiểm **không có DB write, không phát event và không gọi downstream**.

### 16.2. State-based assertion

Sau denied request, query lại order state bằng test repository; xác nhận NEW không trở thành CANCELLED, không có charge/refund/message được tạo.

### 16.3. Reactive pipeline

Trong WebFlux, domain side effects có thể nằm trong Mono/Flux stages. Kiểm rằng các publishers gây side effect không được subscribe/thực thi khi authentication/authorization thất bại.

### 16.4. Positive control

Một test cho token đủ scope, đúng tenant, đúng owner và object state hợp lệ phải đi tới operation thành công; nếu tất cả tests luôn 403 do CSRF/validation lỗi thì negative tests không có giá trị.

## 17. Test isolation: request này không mượn principal request khác

### 17.1. Với token rồi không token

~~~java
client.mutateWith(mockOpaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read")))
    .get()
    .uri("/api/orders/123")
    .exchange()
    .expectStatus().isOk();

client.get()
    .uri("/api/orders/123")
    .exchange()
    .expectStatus().isUnauthorized();
~~~

Giữ client gốc không bị thay global state. Khi dùng mutateWith, phân biệt request-scoped test mutation với việc tái sử dụng một mutated client object.

### 17.2. Không dùng static mutable Authentication

Dùng immutable per-test principals và attributes. Hai concurrent requests khác users/tenants không được lấy nhầm reactive SecurityContext.

### 17.3. Không dựa vào ThreadLocal

Reactive execution có thể đổi threads; Spring Security dùng Reactor Context cho principal. Một ThreadLocal tự quản không đúng lifecycle có thể gây context bleed. Kiểm concurrency khi application có custom context propagation.

## 18. Raw Authorization: Bearer kích hoạt ReactiveOpaqueTokenIntrospector

Để kiểm authentication thật ở Spring WebFlux filter chain, **không** dùng mockOpaqueToken() trên request ấy. Gửi raw Bearer header:

~~~java
client.get()
    .uri("/api/orders/123")
    .header(HttpHeaders.AUTHORIZATION, "Bearer TEST_ONLY_READ_TOKEN")
    .exchange()
    .expectStatus().isOk();
~~~

Test này sẽ chỉ pass khi SecurityWebFilterChain thực sự có reactive opaque-token authentication và introspector được cấu hình chấp nhận test token.

### 18.1. Đường test

~~~text
WebTestClient raw HTTP request
  -> WebFlux SecurityWebFilterChain
  -> Bearer token resolver / authentication converter
  -> ReactiveOpaqueTokenIntrospector.introspect(rawToken)
  -> verified OAuth2AuthenticatedPrincipal
  -> Spring Authentication + SCOPE_ authorities
  -> authorizeExchange/method security
  -> Controller and domain
~~~

### 18.2. Vì sao không gửi token giả là đủ?

Nếu dùng production AS và token string TEST_ONLY_READ_TOKEN, AS sẽ trả inactive; test nhận 401. Muốn kiểm filter wiring, có thể dùng fake introspector **chỉ trong test context** trả principal có metadata synthetic. Muốn kiểm HTTP introspection thật, dùng mock AS HTTP stub.

### 18.3. Test verify input token exact

Một fake introspector có thể ghi received token vào test-only AtomicReference. Assertion phải chứng minh nó nhận đúng chuỗi, không biến đổi case, không thêm "Bearer " prefix, không URL-decode tùy tiện.

### 18.4. Missing/invalid Bearer format

Ngoài request hợp lệ, test header missing, malformed, duplicate hoặc schemes không được hỗ trợ. Trường hợp lỗi nên bị từ chối trước khi truy cập domain; status/WWW-Authenticate theo RFC 6750 và Spring version.

### 18.5. Test raw token không tự chứng minh AS HTTPS

Fake introspector chỉ chứng minh framework gọi delegate. HTTP caller authentication, response schema và TLS vẫn thuộc AS HTTP contract tests.

## 19. Tạo fake reactive introspector có kiểm soát

Một fake ReactiveOpaqueTokenIntrospector có thể trả OAuth2AuthenticatedPrincipal cho đúng một tập synthetic tokens.

### 19.1. Implementation mẫu

~~~java
package example.orders.securitytest;

import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CopyOnWriteArrayList;

import reactor.core.publisher.Mono;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector;

public final class TestOnlyReactiveIntrospector
        implements ReactiveOpaqueTokenIntrospector {

    public final List<String> seenTokens = new CopyOnWriteArrayList<>();

    @Override
    public Mono<OAuth2AuthenticatedPrincipal> introspect(String token) {
        return Mono.defer(() -> {
            seenTokens.add(token);

            if ("TEST_ONLY_READ_TOKEN".equals(token)) {
                return Mono.just(principal("orders:read"));
            }
            if ("TEST_ONLY_CANCEL_TOKEN".equals(token)) {
                return Mono.just(principal("orders:cancel"));
            }
            return Mono.error(
                new BadOpaqueTokenException("Inactive test token"));
        });
    }

    private static OAuth2AuthenticatedPrincipal principal(String scope) {
        return new DefaultOAuth2AuthenticatedPrincipal(
            "user-42",
            Map.of(
                "sub", "user-42",
                "scope", scope,
                "aud", List.of("orders-api"),
                "exp", Instant.parse("2030-01-01T00:10:00Z")
            ),
            List.of(new SimpleGrantedAuthority("SCOPE_" + scope))
        );
    }
}
~~~

**Không sử dụng fake này trong production.** Nó tạo principal trực tiếp, không thực sự gọi AS, không tự kiểm exp/aud và cũng không chứng minh scope string được parse từ JSON.

### 19.2. Tại sao dùng Mono.defer?

Reactive introspection trả Publisher. Mono.defer bảo đảm test ghi seenTokens khi pipeline **được subscribe**, phù hợp reactive behavior. Không viết một fake luôn trả sẵn một shared mutable Principal được các requests thay đổi attributes.

### 19.3. Test configuration chỉ export một introspector

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector;

@TestConfiguration
class TestReactiveIntrospectionConfig {

    @Bean
    @Primary
    ReactiveOpaqueTokenIntrospector testIntrospector() {
        return new TestOnlyReactiveIntrospector();
    }
}
~~~

Phải import test config vào đúng Spring test context và bảo đảm SecurityWebFilterChain dùng bean ấy. Nếu production config chọn introspector bằng tên hoặc tạo instance trực tiếp, @Primary **không tự thay được** lựa chọn explicit. Test việc bean thật được gọi.

### 19.4. Một bean, tránh ambiguity

Không khai báo hai beans cùng implement ReactiveOpaqueTokenIntrospector rồi cùng @Primary. Với nhiều AS/issuers, phải dùng explicit routing/qualifier đúng trust domain; test không được âm thầm chọn AS sai.

### 19.5. Synthetic token không chứa secret thật

TEST_ONLY_READ_TOKEN là marker test, không phải bearer credential production. Không log raw token ngay cả khi sample dùng marker, vì code logging có thể được tái sử dụng với token thật.

## 20. Test filter wiring và scope bằng fake introspector

Giả sử WebTestClient được gắn SecurityWebFilterChain và fake test introspector.

### 20.1. GET read token

~~~java
client.get()
    .uri("/api/orders/123")
    .header(
        HttpHeaders.AUTHORIZATION,
        "Bearer TEST_ONLY_READ_TOKEN")
    .exchange()
    .expectStatus().isOk();
~~~

Sau đó assert fake.seenTokens chứa đúng TEST_ONLY_READ_TOKEN. Controller order fixture phải có quyền đọc cho user-42.

### 20.2. POST cancel với read-only token

~~~java
client.post()
    .uri("/api/orders/123/cancel")
    .header(
        HttpHeaders.AUTHORIZATION,
        "Bearer TEST_ONLY_READ_TOKEN")
    .exchange()
    .expectStatus().isForbidden();
~~~

Nếu CSRF bật, cần cấu hình đúng CSRF test token; không để 403 từ CSRF che nguyên nhân thiếu scope.

### 20.3. POST cancel với cancel token

~~~java
client.post()
    .uri("/api/orders/123/cancel")
    .header(
        HttpHeaders.AUTHORIZATION,
        "Bearer TEST_ONLY_CANCEL_TOKEN")
    .exchange()
    .expectStatus().is2xxSuccessful();
~~~

Test chỉ pass nếu domain/business fixtures và CSRF cho phép. Có thể dùng một test-only WebFlux stateless Resource API security config với CSRF disabled **nếu** đó là production policy tương ứng; không tắt để né lỗi test.

### 20.4. Invalid token 401

~~~java
client.get()
    .uri("/api/orders/123")
    .header(
        HttpHeaders.AUTHORIZATION,
        "Bearer TEST_ONLY_UNKNOWN")
    .exchange()
    .expectStatus().isUnauthorized();
~~~

Nên assert Bearer challenge theo RFC 6750 khi framework handler được cấu hình. Không có principal giả hoặc fallback.

### 20.5. Kiểm số lần introspect

Không có caching, mỗi request hợp lệ có thể gọi introspector; nếu có caching decorator, hit có thể tránh delegate. Viết assertions theo **contract test setup**, không mặc định một số calls cố định khi cache đang bật.

### 20.6. Kiểm filters được gọi đúng bean

Một cách có thể inject TestOnlyReactiveIntrospector qua test bean và quan sát seenTokens. Khi bean type là interface, có thể cast trong test nếu fixture đã biết implementation, nhưng không dùng unchecked cast trong production. Test có thể xác minh bằng Mockito spy/verify hoặc metric counter.

## 21. Không dùng fake introspector để tuyên bố đã test JSON từ AS

Fake trả OAuth2AuthenticatedPrincipal với SCOPE_orders:read **tự cấp trong Java test**. Nó có ích để kiểm:

- Bearer header extraction.
- Spring reactive authentication wiring.
- Routing tới đúng introspector.
- Authorization rules dựa trên authorities.
- Invalid token propagation.
- Không có cross-request principal bleed.

Nó **không kiểm**:

- AS trả HTTP status và body gì.
- Form-encoded token parameter/RS caller authentication.
- Conversion của trường scope từ introspection JSON.
- AS active=false thực.
- HTTPS/TLS validation.
- AS response malformed/timeout.
- Token exp/aud/token class theo profile nếu fake không enforce.
- Introspection caching freshness nếu không có cache decorator.

### 21.1. Tầng kế tiếp: mock HTTP AS

Dùng WireMock, MockWebServer hoặc HTTP AS stub tùy project. Trong test context, cấu hình **reactive introspection HTTP client thật** trỏ đến local stub.

### 21.2. Đừng thay cả test bằng MockMvc opaqueToken

MockMvc thuộc Servlet/MockMvc test stack; WebFlux sử dụng WebTestClient và reactive security mutators. Không trộn hai lớp rồi bỏ mất đường authentication thực.

## 22. HTTP AS stub: kiểm introspection request/response

Một test đầy đủ của opaque token cần kiểm đúng hợp đồng RFC 7662 giữa RS và AS.

### 22.1. AS HTTP response active=true

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders:read orders:export",
  "client_id": "orders-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "exp": 4102444800
}
~~~

Các giá trị synthetic chỉ phục vụ test; exp=4102444800 thuộc năm 2100 để tránh fixture hết hạn trong ví dụ, **không** là thời hạn token nên áp production. Tests expiration thực tế phải dùng controllable Clock.

### 22.2. Luồng HTTP test

~~~mermaid
sequenceDiagram
    autonumber
    participant T as WebTestClient
    participant F as Reactive Bearer security
    participant I as Spring reactive introspection client
    participant A as Mock HTTP AS
    participant Z as WebFlux authorization
    T->>F: Bearer TEST_ONLY_TOKEN
    F->>I: introspect(token)
    I->>A: POST /introspect + RS caller auth
    A-->>I: active=true, scope=read export
    I-->>F: Principal with granted authorities
    F->>Z: SCOPE_orders:read, SCOPE_orders:export
    Z-->>T: Protected route decision
~~~

### 22.3. HTTP protocol assertions

- Request được gửi đến **đúng trusted introspection URI**.
- Method là POST và body dùng application/x-www-form-urlencoded phù hợp.
- Trường token là exact opaque access token; token_type_hint nếu dùng chỉ là gợi ý.
- RS caller authentication có ở request AS theo phương thức cấu hình.
- AS body active=true được parse đúng.
- Scope string có spaces được convert thành authorities SCOPE_orders:read và SCOPE_orders:export.
- Không tạo SCOPE_orders:cancel nếu JSON không cấp.
- AS active=false không tạo authenticated principal.
- AS HTTP 401/403 vì RS caller authentication là integration failure, không biến thành user thiếu scope.

### 22.4. Spring reactive introspector version

Trong Spring Security hiện đại có implementation HTTP introspection reactive (ví dụ SpringReactiveOpaqueTokenIntrospector tùy version). Constructor/builder API có thể khác giữa Spring Security 5/6/7. Cấu hình URI/caller credentials qua Spring Boot properties hoặc version-matched builder theo BOM. **Không copy API name từ Servlet OpaqueTokenIntrospector để dùng cho WebFlux.**

### 22.5. Mẫu cấu hình Boot test properties

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: http://127.0.0.1:PORT/introspect
          client-id: test-rs
          client-secret: TEST_ONLY_SECRET
~~~

**PORT là placeholder**, test phải thay bằng actual assigned AS stub port (ví dụ dynamic properties); properties trên chỉ minh họa và không phải config để đưa production HTTP không TLS. AS staging/production cần HTTPS và secret manager.

### 22.6. MockWebServer dynamic port

Khi dùng MockWebServer, port thường được cấp động; có thể dùng Spring **@DynamicPropertySource** để set URI trước khi Boot xây context. Nếu khởi động mock server sau Spring context, introspector có thể đã trỏ sai endpoint. Viết lifecycle test đúng.

### 22.7. Không bỏ qua resource policy

AS active=true có thể đúng nhưng aud=payments-api, exp expired hoặc token class sai. Nếu Spring implementation chỉ kiểm active/convert scopes, RS phải có validation decorator cho aud/exp/token type theo AS–RS contract; test chính sách đó riêng.

## 23. AS active=false và error semantics trong WebTestClient

Một AS có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

Đây là response hợp lệ của introspection endpoint. Resource Server không được tạo principal từ token inactive.

### 23.1. 401 invalid_token

~~~java
client.get()
    .uri("/api/orders/123")
    .header(
        HttpHeaders.AUTHORIZATION,
        "Bearer TEST_ONLY_INACTIVE")
    .exchange()
    .expectStatus().isUnauthorized();
~~~

Với Bearer authentication entry point cấu hình đúng, response có thể chứa WWW-Authenticate Bearer error="invalid_token". Không gọi là 403 insufficient_scope.

### 23.2. 403 insufficient_scope

Một token đã xác minh đúng audience/exp nhưng chỉ scope=orders:read; POST cancel đòi orders:cancel và bị 403. RFC 6750 khuyến nghị status 403 cho lỗi insufficient_scope.

### 23.3. AS HTTP 401/403 không được relay nguyên

Nếu RS introspection caller credential sai, AS có thể trả 401 hoặc 403. Đó là lỗi ở **RS → AS**, không phải token Client invalid hoặc Client thiếu scope. Test fail closed và error taxonomy, không copy raw AS status/body ra external response tùy tiện.

### 23.4. Timeout và 5xx

Nếu AS unavailable, RS thiếu verified state. Không tạo principal mặc định hoặc trả 403 scope giả. HTTP 503 có thể được thiết kế tại đúng reactive authentication error boundary, nhưng **Spring không bảo đảm tự trả 503** cho mọi introspection exception.

### 23.5. Tránh catch-all

~~~java
try {
    return delegate.introspect(rawToken);
} catch (Exception error) {
    return Mono.just(defaultAdminPrincipal());
}
~~~

Đây là anti-pattern; trong reactive code, lỗi có thể được phát sau subscribe, do đó catch synchronous còn không bắt được lỗi thật. Thêm onErrorResume trả principal mặc định còn nguy hiểm hơn. **Fail closed** khi không có verified cache entry hợp lệ.

## 24. Scope parsing và claims conversion: test JSON types

RFC 7662 trả **scope là một chuỗi scope tokens ngăn cách bằng spaces** khi field này hiện diện. Không giả định mọi AS luôn trả field đó.

| AS metadata | Kỳ vọng |
|---|---|
| scope="orders:read" | SCOPE_orders:read |
| scope="orders:read orders:export" | Hai authorities tương ứng |
| scope="" | Không cấp quyền thao tác mặc định |
| scope missing | Không tự cấp all scopes |
| scope="orders:cancel-other" | Không pass orders:cancel |
| scope="orders:Read" | Không pass orders:read nếu exact |
| scope="orders:read orders:read" | Không tăng quyền do duplicate |
| scope=["orders:read"] | Wrong JSON type theo RFC profile; xử lý strict |
| scope=null hoặc number | Không tạo authority giả |
| scope="orders:read,orders:write" | Không mặc định comma là delimiter |
| scope chứa chuỗi cực dài | Bounded parse/memory |
| scope unknown | Không tự map thành ROLE_ADMIN |
| token có scope đúng nhưng aud sai | Không authorize |
| token có scope đúng nhưng expired | Không authorize |
| refresh token chứa scope | Không dùng như access token |

### 24.1. Test expected JSON conversion

Một HTTP AS stub nên trả active=true scope="orders:read orders:export" và test principal authorities trong Spring reactive introspection client, thay vì tự gắn SCOPE_ authorities bằng mockOpaqueToken.

### 24.2. Field thiếu không tự tương đương token invalid trong mọi profile

AS có thể phát token active mà không có scope; một endpoint chỉ cần authenticated có thể chấp nhận theo contract. Nhưng endpoint yêu cầu orders:read phải từ chối. Nếu AS–RS profile yêu cầu scope metadata, wrapper có thể coi thiếu field là validation error; test phải ghi rõ policy.

### 24.3. Audience và exp types

aud có thể là String hoặc collection theo parser/profile, exp thường là seconds-since-epoch trên wire và có thể được mapper đổi thành Instant. Custom validation phải test kiểu dữ liệu thực, missing/invalid types, expiration boundary now == exp.

### 24.4. Không tin token metadata tự khai

Client không được gửi X-Scope, X-Tenant-ID, X-Audience để override AS verified metadata. Test header spoofing không nâng scope/tenant.

## 25. Runtime exception và timeout: WebFlux reactive đặc thù

Một ReactiveOpaqueTokenIntrospector trả **Mono**, nên lỗi có thể phát trên subscription, không nhất thiết throw khi gọi phương thức introspect.

### 25.1. Fake AS timeout với Mono.error

~~~java
ReactiveOpaqueTokenIntrospector unavailable = token ->
    Mono.error(new IllegalStateException(
        "Test-only AS connection unavailable"));
~~~

Cần cấu hình handler thực theo error taxonomy; không coi đây là mô phỏng chính xác HTTP client timeout loại exception ở production. Integration test với HTTP stub delay/cancel mô phỏng sâu hơn.

### 25.2. Dùng StepVerifier cho unit test reactive

~~~java
StepVerifier.create(unavailable.introspect("TEST_TOKEN"))
    .expectError(IllegalStateException.class)
    .verify();
~~~

StepVerifier từ reactor-test; kiểm test dependency phù hợp. Test trên chỉ chứng minh fake publisher phát lỗi, không chứng minh WebFilterChain trả 503/401 nào.

### 25.3. onErrorResume phải có policy an toàn

Sai:

~~~java
return delegate.introspect(token)
    .onErrorResume(error -> Mono.just(lastKnownPrincipal()));
~~~

Nó có thể xác thực token chưa được kiểm hoặc mượn principal của token khác. Nếu dùng verified positive cache, chỉ chấp nhận cached entry còn hard TTL, đúng token/trust context/exp và theo revocation budget.

### 25.4. Avoid block() trên event loop

Không dùng blocking introspection call hoặc Mono.block() trong request-time reactive filter/domain handler. Trong tests, tránh bỏ qua blocking issue bằng fake quá nhanh; cần latency/concurrency tests.

### 25.5. Retry có giới hạn

AS 429/5xx/timeout có thể được retry theo policy với bounded total deadline, backoff và Bulkhead. Không retry active=false hoặc missing scope. Test không có retry storm gây suy sụp AS.

## 26. Kiểm thử cache introspection và revocation với WebTestClient

Một Resource Server có thể cache positive introspection result để giảm latency. Cache có thể giữ **scopes cũ** sau khi AS revoke token hoặc giảm quyền.

### 26.1. Tình huống thời gian

~~~text
t0:
  AS -> Token T:
    active=true, scope=orders:read orders:cancel.
  RS caches verified principal, TTL=8 seconds.

t3:
  AS revokes Token T or removes cancel grant.

t4:
  Cached entry may still hold SCOPE_orders:cancel.

t8:
  Hard TTL expires.

t9:
  RS requests fresh introspection:
    active=false or scope=orders:read.
  POST /api/orders/123/cancel must be denied.
~~~

Test cần ghi rõ **revocation-lag budget** được chấp nhận. Không coi cached result stale ngắn trong bounded TTL là lỗi nếu đó là security policy đã được phê duyệt; nhưng không được kéo dài vô hạn.

### 26.2. TTL phải chặn theo exp

~~~text
positive_cache_ttl = max(0, min(
    configured_max_ttl,
    exp - now - safety_margin,
    revocation_lag_budget
))
~~~

Cần test now == exp, exp trước now, exp rất gần, negative/zero TTL và stale cache entry sau expiration. Không được refresh TTL mỗi cache hit nếu security contract yêu cầu hard non-sliding deadline.

### 26.3. Test bằng fake time

Dùng **Clock.fixed/mutable test Clock** cho exp và fake monotonic ticker nếu cache implementation hỗ trợ, thay vì Thread.sleep dài. Reactive code có thể dùng virtual time qua StepVerifier nhưng chỉ khi toàn bộ scheduler/clock thực sự được điều khiển.

### 26.4. Mô hình test

1. AS stub trả T với cancel scope.
2. WebTestClient raw Bearer T, POST cancel pass khi domain cho phép.
3. AS stub thay đổi T thành active=false/không cancel.
4. Khi cached positive còn hard TTL, kiểm behavior theo risk contract.
5. Sau hard TTL, POST cancel phải fail; không có business mutation.
6. Khi AS timeout sau hard TTL, không tạo fallback principal.
7. AS khôi phục, expired/revoked token bị xử lý đúng.

### 26.5. Cache key phải phân biệt token

Không cache principal theo **sub**, **client_id** hoặc untrusted tenant header:

~~~text
T1: sub=user-42, scope=orders:read orders:cancel
T2: sub=user-42, scope=orders:read

Bad key: sub=user-42.
T2 could inherit cancel from T1.
~~~

Test T1 cancel scope pass, T2 cancel scope deny ngay cả khi T1 đã được cache trước đó.

### 26.6. Cache key và trust context

Một cách xây key khái niệm:

~~~text
tokenFingerprint = HMAC-SHA256(cacheSecret, rawToken)

key = encode_unambiguously(
    trustedAS,
    introspectionCaller,
    expectedResourceAudience,
    policyVersion,
    tokenFingerprint
)
~~~

Không đưa raw token/fingerprint vào metrics labels hoặc logs. Nếu AS result phụ thuộc tenant/caller context, phải cache partition theo **trusted** context hoặc không chia sẻ.

### 26.7. Cache-hit không bỏ qua domain policy

Cached scope read vẫn phải kiểm tenant, object ownership, business state và policy version hiện tại. Một principal cache không cho phép đọc object thuộc tenant khác.

## 27. Kiểm thử concurrent requests và cache stampede

Một hot opaque token có thể xuất hiện trong hàng trăm requests đồng thời. Khi entry expires, nhiều requests cache miss có thể gọi AS cùng lúc gây **cache stampede**.

### 27.1. Hai loại tải

~~~text
Same-key stampede:
  100 requests use Token T.
  All miss simultaneously.
  Without coalescing -> many duplicate introspection calls.

Unique-token flood:
  100 requests use 100 different fake tokens.
  Single-flight cannot combine different cache keys.
  Need Bulkhead/rate limits.
~~~

### 27.2. Test single-flight per key

Nếu application dùng Caffeine cache atomic loading hoặc single-flight, test:

- Tạo 20 concurrent WebTestClient requests cùng Token T.
- AS mock/blocking test delegate chờ một latch hoặc reactive gate trước khi trả result.
- Khi các requests cùng tới miss path, chỉ **một active delegate load** trên cùng key trong một cache instance.
- Sau khi leader complete, followers dùng cùng verified result.
- Tất cả responses theo đúng scope/tenant.
- Không rò authorities của token khác.

### 27.3. Reactive concurrent test không nên block event loop

Dùng Reactor sinks/test Publisher để điều khiển completion mà không chặn event-loop với CountDownLatch.await trực tiếp trong reactive filter. Nếu test dùng blocking latch, chạy nó trên dedicated test executor/scheduler đúng mục đích; không sao chép blocking waits vào production reactive path.

### 27.4. Không có single-flight cluster-wide tự động

Mỗi RS replica có local cache riêng; 10 replicas có thể cùng tạo 10 AS calls cho một hot token. WebTestClient in-process một replica không chứng minh cross-cluster coalescing. Kiểm AS quota/load trên nhiều replicas nếu có yêu cầu.

### 27.5. Test AS failure với followers

Một leader bị timeout/AS 5xx không được publish authenticated principal cho followers. In-flight key phải được giải phóng; retries bị giới hạn, không tạo retry storm sau failure.

### 27.6. Bulkhead cho unique-token flood

Khi attacker gửi nhiều random unique tokens, per-key single-flight không giúp. Test global/per-AS concurrency cap, queue duration, HTTP timeout và fail closed.

## 28. Audience, tenant và owner: scope test không đủ

Một token có **orders:read** nhưng audience không phải orders-api hoặc tenant grant không khớp request vẫn phải bị từ chối.

### 28.1. Audience kiểm ở authentication/profile layer

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["payments-api"],
  "exp": 4102444800
}
~~~

Token này không được dùng gọi orders-api chỉ vì scope string trùng tên. Nếu Spring default introspector không tự enforce audience, ứng dụng cần wrapper/validator theo AS–RS contract và tests.

### 28.2. Multi-tenant object authorization

~~~text
Verified token:
  sub=user-42
  tenant_id=alpha
  scope=orders:read

Request:
  GET /api/tenants/beta/orders/987

Row:
  order 987 tenant_id=beta

Expected:
  403 or concealed 404.
  Never return Beta data.
~~~

### 28.3. Domain query phải tenant-filtered

~~~java
if (!verifiedTenant.equals(requestedTenant)) {
    throw new AccessDeniedException("Wrong tenant");
}

return repository.findByIdAndTenantId(orderId, verifiedTenant)
    .switchIfEmpty(Mono.error(
        new OrderNotFoundException()));
~~~

Mã minh họa ở domain service. Các kiểu repository, verifiedTenant, OrderNotFoundException thuộc ứng dụng. Không trả thẳng findById(orderId) nếu đó là ID toàn cục và caller có thể đoán ID của tenant khác.

### 28.4. Không dùng URL/header làm bằng chứng

Client có thể tự gửi X-Tenant-ID: beta hoặc đường dẫn /beta; đó chỉ là requested target, không là verified grant. Domain policy phải so với token/AS verified tenant và quyền trên row thật.

### 28.5. Owner/membership riêng

User Alpha có scope read vẫn có thể không được xem order của user Alpha khác nếu policy hạn chế owner. Test actor được cấp delegated read và actor không được cấp; không coi cùng tenant là đủ.

### 28.6. Test dùng principal giả vs raw token

mockOpaqueToken có thể gắn tenant_id tùy ý; dùng nó để test domain logic, nhưng thêm AS contract test để chắc tenant_id thực đến từ AS/registry đáng tin và không do untrusted request header.

## 29. DPoP và mTLS: Bearer test không đủ cho sender-bound token

Một opaque access token có thể là **Bearer thuần** hoặc **sender-constrained**. Kiểm scope bằng mockOpaqueToken không tự chứng minh key possession.

### 29.1. Bearer token

~~~http
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

Bất kỳ ai có token đủ điều kiện và không có sender binding có thể dùng credential trong khoảng token hợp lệ (trừ những controls khác). Do đó TLS, token handling và short TTL rất quan trọng.

### 29.2. DPoP token

~~~http
Authorization: DPoP <BOUND_OPAQUE_ACCESS_TOKEN>
DPoP: <SIGNED_PROOF_JWT>
~~~

Nếu RS hỗ trợ RFC 9449, cần xác minh DPoP proof signature/public JWK, htm, htu, ath, iat, nonce/jti/replay và cnf.jkt token binding.

### 29.3. Negative tests cho proof

- Token có orders:read nhưng không có proof.
- Proof signature invalid.
- htm/htu khác HTTP method/target URI.
- ath không hash đúng access token.
- Proof key thumbprint không khớp cnf.jkt.
- jti replay hoặc proof quá cũ.
- Nonce requirement bị bỏ qua.
- Cache hit làm bypass proof validation.

### 29.4. mTLS-bound token

Nếu introspection metadata có cnf.x5t#S256, RS phải đối chiếu client certificate trên trusted TLS connection. WebTestClient in-process không mặc nhiên mô phỏng chứng thư TLS ngoài network; cần embedded-server/TLS integration test hoặc một verified-proxy-context simulation được review.

### 29.5. Không đồng nhất Client auth với sender binding

Client dùng private_key_jwt/mTLS ở **token endpoint** không tự khiến access token được sender-constrained tại RS. Test đúng token profile. Spring opaque Bearer defaults không tự triển khai đầy đủ DPoP.

## 30. WebTestClient bindToServer: kiểm qua HTTP thật

Khi cần kiểm port, routing, TLS hoặc Gateway, dùng network mode:

~~~java
WebTestClient httpClient = WebTestClient
    .bindToServer()
    .baseUrl("http://127.0.0.1:8080")
    .build();

httpClient.get()
    .uri("/api/orders/123")
    .header(
        HttpHeaders.AUTHORIZATION,
        "Bearer TEST_ONLY_READ_TOKEN")
    .exchange()
    .expectStatus().isOk();
~~~

Đây là ví dụ local HTTP test; production/staging protected endpoints cần HTTPS. Server phải thực sự chạy và có AS/test token tương ứng. Không giả định cổng 8080 tự tồn tại trong CI.

### 30.1. RANDOM_PORT trong Spring Boot

Với @SpringBootTest(webEnvironment=RANDOM_PORT), test có thể lấy actual assigned port bằng @LocalServerPort và cấu hình baseUrl động. Nếu Boot tự inject WebTestClient, xác nhận nó đã trỏ đến đúng embedded server.

### 30.2. mockOpaqueToken không vượt network

Không gọi mutateWith(mockOpaqueToken()) trên remote-mode client và cho rằng server có authenticated principal. Chỉ HTTP headers/cookies/body đi qua wire; muốn token pass phải có AS validation/test credential thật.

### 30.3. HTTP AS stub trong live-server test

Có thể chạy mock AS cùng test runtime; server config trỏ tới mock introspection URI bằng dynamic property. Khi gửi test Bearer token từ WebTestClient, server gọi AS HTTP stub như production.

### 30.4. TLS/hostname/Client auth

Local HTTP stub kiểm JSON/wiring, chưa chứng minh TLS trust, mTLS hoặc credential rotation. Có suite HTTPS với test certificates và secret handling để kiểm deployment boundary. Không dùng production private keys.

### 30.5. Gateway và path rewrites

Gateway có thể rewrite /api/v1/orders thành /api/orders. Test từ external URL để xác nhận đúng HTTP route scope check, CORS, auth headers và không có direct backend bypass.

### 30.6. No-store và privacy

Test protected error responses không chứa raw access token, AS caller secret, full introspection metadata hoặc cross-tenant data. Với responses nhạy cảm, xem chính sách Cache-Control/no-store phù hợp, tránh shared proxy cache nhầm dữ liệu.

## 31. Test HTTP error taxonomy với WebTestClient

| Scenario | Resource API result thường phù hợp |
|---|---|
| Protected request không Bearer token | 401, Bearer challenge |
| Bearer token fake/inactive | 401 invalid_token |
| Token expired/revoked | 401 invalid_token sau freshness policy |
| Token valid nhưng thiếu required scope | 403 insufficient_scope |
| Scope đúng nhưng wrong tenant/owner | 403 hoặc 404 concealment |
| Token wrong audience | Reject as unusable for RS; thường 401 theo invalid-token contract |
| Multiple/malformed credential presentation | RFC 6750 invalid_request semantics khi áp dụng |
| AS HTTP 401/403 do RS caller sai | Infrastructure/integration failure |
| AS timeout/5xx | No principal; fail closed, infrastructure-error mapping |
| AS 429 | Backpressure/dependency-rate-limit, not insufficient_scope |
| Ingress API rate limit | 429 thường gặp, not scope |
| WAF/Gateway deny | 403 có thể xảy ra trước Spring |
| CSRF failure | 403 do CSRF, không phải thiếu scope |
| DPoP/mTLS proof failure | Sender authentication/proof failure, không phải scope |
| Unsupported business state | 409 hoặc domain status theo contract, không tự là 403 |

### 31.1. Spring reactive exception mapping có thể khác giữa versions

Một exception từ introspector có thể đi qua reactive security handlers và trở thành response khác 503 nếu chưa custom mapping. Không assert framework mặc định mọi timeout đều trả 503; hãy triển khai/test đúng application contract ở security error boundary.

### 31.2. 401 và 403 không thay nhau

Test một token active với read scope gọi cancel → 403. Test active=false token có string scope cancel → 401. Nếu cả hai trả 403, có thể token validation, error handling hoặc test setup sai.

### 31.3. Đừng copy AS HTTP 403 cho Client

AS có thể từ chối RS introspection caller bằng HTTP 403 vì caller không được phép introspect. Đó là một request khác, principal khác. Không map thành end-user Bearer insufficient_scope.

### 31.4. HTTP 503 là một lựa chọn minh bạch khi AS unavailable

Nếu hệ thống muốn báo service temporarily unavailable, mapping cần có typed exception, status/body an toàn, optional Retry-After theo policy và no business side effects. Không bao giờ tạo fake principal để cải thiện uptime.

## 32. Reactive test time, cancellation, retries và backpressure

Đặc thù WebFlux có nhiều lỗi xuất hiện khi request đồng thời, bị hủy hoặc dependency chậm.

### 32.1. Cancellation của client

Nếu WebTestClient request bị cancel/time out, đừng để một shared introspection loader bị hủy khiến mọi request khác cùng token thất bại ngoài ý muốn. Khi dùng single-flight, quy định leader/follower cancellation rõ.

### 32.2. Timeout không làm token invalid

AS timeout là thiếu evidence, không là active=false authoritative. Một 401 invalid_token cho AS outage có thể khiến Client tự refresh/re-login vô ích; test error taxonomy riêng.

### 32.3. Bounded retries

Không retry active=false, wrong scope hoặc invalid request. Với AS 429/5xx/timeout, retries cần hạn tổng thời gian, attempts và backoff, kết hợp Bulkhead/rate limiting.

### 32.4. Backpressure và memory

Một nghìn requests chờ AS phản hồi không được tạo hàng nghìn queues không bounded. Test maximum concurrent introspection calls, follower count và latency p95/p99; không chỉ measure average latency.

### 32.5. No blocking on event loop

Không dùng Thread.sleep, blocking JDBC/HTTP hay Mono.block trong reactive security request path. Fake introspector trong unit test có thể rất nhanh và không phát hiện blocking bugs; thêm load/trace tests khi cần.

### 32.6. Virtual time có giới hạn

StepVerifier.withVirtualTime hữu ích cho Reactor timed operators nhưng không tự điều khiển token expiration Instant.now(), Caffeine Ticker hoặc external AS clock. Inject Clock/Ticker độc lập cho các components này.

## 33. Định danh lỗi theo source: observability phục vụ kiểm thử

Một HTTP 403 có thể đến từ security scope guard, domain, CSRF hoặc WAF. Để điều tra và test chính xác, dùng structured outcomes thay vì chỉ nhìn status.

### 33.1. Safe event mẫu

~~~json
{
  "event": "resource_access_decision",
  "service": "orders-api",
  "request_id": "req-a3b2",
  "route_template": "/api/orders/{id}/cancel",
  "http_status": 403,
  "deny_source": "http_authorization",
  "reason": "missing_required_scope",
  "policy_version": "orders-v5"
}
~~~

Không ghi raw token, RS introspection Client secret, AS JSON đầy đủ, DPoP proof hoặc unrestricted principal attributes.

### 33.2. Metrics đề xuất

| Metrics | Ý nghĩa |
|---|---|
| bearer_authentication_failure_total | Invalid token/malformed credential |
| bearer_insufficient_scope_total | Scope denial |
| domain_tenant_denied_total | Cross-tenant forbidden |
| introspection_as_latency_ms | AS roundtrip p50/p95/p99 |
| introspection_as_errors_total | Timeout/5xx/TLS/caller-auth failures |
| introspection_cache_hit_total | Verified cache usage |
| introspection_cache_miss_total | Cache misses |
| introspection_singleflight_join_total | Followers waiting on loader |
| introspection_bulkhead_rejected_total | Overload before verification |
| reactive_event_loop_block_time | Detection of blocking, implementation-dependent |
| security_filter_chain_mismatch_total | Diagnostic indicator when instrumented |

Các metric names là đề xuất thiết kế, không mặc định framework tạo sẵn.

### 33.3. Không dùng token làm label

Raw token, token fingerprint, subject ID, arbitrary tenant ID hoặc HTTP full path là labels có cardinality/privacy risk. Dùng trusted AS ID, route templates, enum outcome và policy version.

### 33.4. Trace AS caller vs Resource API caller

Một token invalid là khác với AS introspection caller credential fail; log/audit nên xác định lớp lỗi mà không lộ secrets. Correlation ID của RS là một ID không chứa token.

## 34. Case study 1: WebTestClient test xanh nhưng production nhận 401

### 34.1. Bối cảnh

Developer viết:

~~~java
client.mutateWith(mockOpaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read")))
    .get()
    .uri("/api/orders/123")
    .exchange()
    .expectStatus().isOk();
~~~

Test pass. Nhưng Client thật gửi:

~~~http
GET /api/orders/123 HTTP/1.1
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

API trả 401.

### 34.2. Các nguyên nhân có thể

- AS introspection URI sai.
- RS introspection caller secret hết hạn hoặc thiếu quyền.
- Spring Boot WebFlux chưa wiring đúng ReactiveOpaqueTokenIntrospector.
- Token inactive/revoked/expired hoặc AS không nhận token trong caller context.
- Audience/resource policy từ chối token.
- Reactive HTTP client có TLS/DNS/connect failure.
- AS JSON scope schema không giống mock principal đã giả lập.

### 34.3. Vì sao test cũ không phát hiện?

mockOpaqueToken tạo test Authentication trực tiếp. Nó **không đọc Bearer header**, không gửi introspection request, không kiểm Client credentials của RS, AS JSON, TLS hoặc token class.

### 34.4. Bộ test cần bổ sung

1. Chạy mock HTTP AS với active=true, scope=orders:read, aud=orders-api, exp hợp lệ.
2. Cấu hình real reactive introspection client trỏ AS stub.
3. Gửi raw Authorization: Bearer synthetic token qua WebTestClient.
4. Assert AS request method/body/caller auth.
5. Assert GET 200 theo domain fixture.
6. Stub active=false, assert 401.
7. Stub AS HTTP 401/403, timeout, malformed JSON và TLS fail; assert fail closed, không business side effects.
8. Kiểm lại trên staging HTTPS/Gateway nếu có.

### 34.5. Bài học

**mockOpaqueToken chứng minh policy với giả định đã có trusted principal; raw Bearer + real introspection test mới chứng minh authentication path.**

## 35. Case study 2: POST 403 thực tế do CSRF

### 35.1. Test ban đầu

~~~java
client.mutateWith(mockOpaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read")))
    .post()
    .uri("/api/orders/123/cancel")
    .exchange()
    .expectStatus().isForbidden();
~~~

Developer kết luận scope guard cancel hoạt động vì token chỉ có read scope.

### 35.2. Nguyên nhân thực

Ứng dụng bật CSRF. POST thiếu CSRF token bị WebFilter từ chối trước khi kiểm SCOPE_orders:cancel. Nếu route vô tình chỉ require authenticated, test vẫn xanh.

### 35.3. Sửa test

~~~java
client.mutateWith(mockOpaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read")))
    .mutateWith(csrf())
    .post()
    .uri("/api/orders/123/cancel")
    .exchange()
    .expectStatus().isForbidden();
~~~

Và positive control:

~~~java
client.mutateWith(mockOpaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:cancel")))
    .mutateWith(csrf())
    .post()
    .uri("/api/orders/123/cancel")
    .exchange()
    .expectStatus().is2xxSuccessful();
~~~

### 35.4. Assertion về side effects

Read-only request không được gọi business cancel, không update DB, không publish event. Positive request chỉ pass nếu order fixture có owner/tenant và state hợp lệ.

### 35.5. Không tạo production bypass cho tiện test

CSRF bật/tắt phải theo threat model; ứng dụng có cookie/session khác stateless Bearer API. Không sửa production security để né false-positive test.

### 35.6. Bài học

**HTTP 403 không chứng minh nguyên nhân là thiếu scope**. Khi test scope, kiểm CSRF setup, positive control, denial reason và side effects.

## 36. Case study 3: Scope đã bị thu hồi nhưng positive cache còn quyền

### 36.1. Bối cảnh

AS cấp Token T có orders:cancel; RS cache verified principal 10 giây. Sau 3 giây, AS revoke token hoặc bỏ quyền cancel.

~~~text
t0  AS introspection active=true, scope=orders:cancel.
t3  AS revokes Token T.
t4  RS local cache hit: may retain cancel within approved TTL.
t10 Hard TTL expires.
t11 Fresh AS introspection active=false.
~~~

### 36.2. Lỗi nghiêm trọng

Nếu cache dùng sliding expiration không có hard security TTL, hot token có thể giữ cancel scope lâu không giới hạn. Nếu AS timeout và code onErrorResume trả last principal không kiểm token/context/TTL, có thể gây authentication bypass.

### 36.3. Kiểm thử đúng

- Dùng fake Clock/Ticker, không Thread.sleep dài.
- T0 token cancel pass theo domain fixture.
- T3 AS revoke hoặc scope downgrade.
- T4 test theo revocation-lag budget đã phê duyệt.
- Sau hard TTL, raw Bearer test phải fresh verify và deny.
- Sau hard TTL khi AS outage, không dùng principal cũ.
- Test hai tokens cùng subject khác scopes không dùng chung cache entry.
- Test không có business side effect khi request bị deny.

### 36.4. Vì sao mockOpaqueToken không đủ?

Mock gắn authorities có sẵn, không chạy cache/delegate. Phải gửi raw Bearer token qua caching introspector thật với AS stub có thể đổi state.

### 36.5. Bài học

**WebTestClient cần test quyền theo thời gian, không chỉ quyết định allow/deny tức thời.**

## 37. Anti-patterns trong WebTestClient Bearer security tests

| Anti-pattern | Hậu quả | Cách khắc phục |
|---|---|---|
| mockOpaqueToken được coi như AS validation | Bỏ qua introspection | Raw Bearer + HTTP AS tests |
| bindToController không security chain | Protected route 200 giả | Bind application context + springSecurity |
| mockJwt được dùng thay opaque tests | Không kiểm đúng resource-server flow | mockOpaqueToken và real Bearer path |
| Chỉ test happy path 200 | Regression thiếu quyền lọt | Negative cases |
| Mock principal admin mọi scopes | Bỏ sót thiếu route policy | Least-privilege fixtures |
| POST thiếu CSRF nhận 403 | False positive | Test CSRF setup + positive control |
| Tắt CSRF trong test nhưng production bật | Lệch security profile | Giống production threat model |
| RANDOM_PORT + mockOpaqueToken giả server auth | Mock principal không qua network | Raw header |
| Fake introspector luôn active=true | Unknown token được phép | Explicit known-token allowlist |
| Fake principal có scopes tùy ý, kết luận JSON mapping đúng | Chưa kiểm conversion | Real HTTP AS client + stub |
| Dùng Servlet introspector cho reactive pipeline | Blocking/sai API | ReactiveOpaqueTokenIntrospector |
| Dùng HttpSecurity cho WebFlux | Sai stack | ServerHttpSecurity |
| Mono.block ở event loop | Latency/thread exhaustion | Nonblocking I/O |
| AS timeout -> fallback principal | Authentication bypass | Fail closed |
| AS HTTP 403 caller -> Client insufficient_scope | Sai trust boundary | Infrastructure error classification |
| active=true nhưng bỏ audience | Cross-resource token use | Validate aud |
| Scope orders:read tự đủ cancel | Privilege escalation | Exact scopes |
| Export-only pass export dù cần read AND export | Thiếu policy | AND tests/combined rules |
| GET export bị general matcher che | Rule quá rộng | Route precedence tests |
| anyExchange authenticated cho mọi route | New route không scope guard | denyAll + explicit rules |
| Reactive @PreAuthorize không bật | Method guard không chạy | EnableReactiveMethodSecurity |
| Domain query chỉ theo id | BOLA | Tenant-filtered query |
| Response 403 nhưng DB bị mutate | Authorization quá muộn | Side-effect tests |
| Cache theo sub hoặc client_id | Mượn authorities token khác | Per-token + trusted context |
| Sliding positive TTL vô hạn | Revoked scope sống lâu | Hard security TTL |
| AS unavailable bị cache như active=false | Lỗi taxonomy | Separate unavailable from inactive |
| DPoP token chỉ kiểm scope | Bỏ proof | Sender-proof tests |
| mTLS-bound token bỏ kiểm cert | Key binding bypass | Certificate/cnf verification |
| Gateway 403 xem là Spring scope | Debug sai layer | Request tracing |
| Log Bearer token trong test lỗi | Secret leak | Redact |
| Test config khác production | False assurance | Full context/live-server tests |
| Không có missing-token negative control | Có thể security chain không chạy | Protected 401 test |
| Global mutated WebTestClient leak principal | Test-order-dependent | Isolated fixtures |
| Chỉ assert HTTP status | Không biết deny source/AS calls | Verify delegate/events |
| AS stub local HTTP được coi production TLS proof | Trust chưa kiểm | HTTPS staging tests |

### 37.1. Năm câu hỏi review test

1. **WebTestClient mode:** In-process hay HTTP network?
2. **Principal source:** mockOpaqueToken, fake reactive introspector hay AS verified response?
3. **Security pipeline:** Có SecurityWebFilterChain, method/domain authorization thật không?
4. **Deny cause:** 401/403 do rule muốn test, hay CSRF/Gateway/fixtures?
5. **Effects:** Request bị từ chối có thực sự không đọc/ghi dữ liệu trái quyền?

## 38. Ma trận kiểm thử WebTestClient opaque Bearer token

| Trường hợp | Kết quả cần xác nhận |
|---|---|
| Protected GET không token | 401 + Bearer challenge |
| Public health GET không token | Được nếu public policy cho phép |
| Raw Bearer token unknown | Reject invalid token |
| AS trả active=false | Không có authenticated principal |
| AS trả active=true, read scope | Read scope pass |
| AS trả active=true, cancel scope | Cancel scope pass |
| Read-only token POST cancel | 403 insufficient_scope |
| Cancel token POST cancel | Pass scope, domain checks tiếp |
| Scope cancel-other | Không match cancel |
| Scope orders:Cancel | Không match cancel với exact policy |
| Scope orders:* | Không wildcard-match mặc định |
| ROLE_ADMIN không cancel scope | Deny theo route policy |
| Empty scope | Không cấp admin/default scopes |
| Scope JSON wrong type | Không tạo quyền tùy tiện |
| Scope missing | Deny required scope hoặc profile-invalid |
| Scope read export | Cả hai SCOPE_ được convert |
| Export chỉ read | Deny khi cần read AND export |
| Export chỉ export | Deny khi cần read AND export |
| Export read + export | Scope pass |
| Unknown scope | Không tự tạo role admin |
| Bearer malformed header | Reject theo RFC 6750 |
| Token wrong audience | Không usable tại RS |
| Token expired now >= exp | Reject |
| Token revoked | Reject sau freshness/invalidation budget |
| Refresh token tại RS | Không chấp nhận thay AT |
| ID token tại RS | Không chấp nhận thay AT |
| AS HTTP 401/403 caller error | Integration failure, không user scope denial |
| AS HTTP 429/500 | Fail closed |
| AS timeout | No principal, no side effect |
| AS TLS cert invalid | Reject untrusted AS |
| MockOpaqueToken test | Chỉ kiểm mocked authorization |
| Raw Authorization header test | Reactive introspector được gọi |
| HTTP AS stub test | Scope conversion từ wire JSON |
| bindToController thiếu security | Negative control phát hiện |
| bindToApplicationContext + springSecurity | Enforce filter chain |
| Live-server test | Raw Bearer qua network |
| mockOpaqueToken trên remote server | Không tạo server-side principal |
| CSRF-on POST thiếu csrf token | Phân biệt CSRF deny |
| CSRF-on POST có csrf valid, thiếu scope | Scope deny |
| CSRF-on POST có csrf valid, đủ scope | Positive control |
| Wrong tenant path | Deny 403/404 |
| Wrong tenant DB row | Tenant-filtered lookup denies |
| Wrong order owner | Domain denies |
| Denied POST | No DB mutation/events |
| Two same-sub tokens different scopes | Không mượn authority |
| Two tenants same Client | Không bleed tenant |
| Two AS same client ID | Namespace theo AS |
| Cached token after revoke | Freshness budget |
| Cache after hard TTL | Revalidation required |
| Cache stale extends after AS timeout | Fail closed |
| Concurrent same token | Single-flight per cache key nếu có |
| Many unique invalid tokens | Bulkhead/rate limit |
| Reactor principal context isolation | Không leak giữa requests |
| Request cancellation | Không gây unintended shared-loader failure |
| DPoP proof missing/invalid | Reject dù scope đủ |
| DPoP proof jti replay/ath wrong | Reject |
| mTLS-bound token cert mismatch | Reject |
| Multiple SecurityWebFilterChains | Đúng chain áp route |
| Gateway rewrite | External URL vẫn enforce scope |
| CORS preflight | Không nhầm Bearer failure |
| CSRF/WAF 403 | Không coi insufficient_scope |
| HTTP 403 body/challenge mismatch | Test fail |
| Logs contain raw token/secret | Security test fail |
| Production includes fake test introspector | Build/startup security test fail |

### 38.1. Các cấp kiểm thử khác nhau

~~~text
UNIT:
  Scope exact-match, AND/OR, domain tenant/owner.

WEBFLUX IN-PROCESS:
  WebTestClient mockOpaqueToken, real SecurityWebFilterChain,
  CSRF, 401/403/404 and no-side-effects.

AUTHENTICATION:
  WebTestClient raw Authorization header,
  fake ReactiveOpaqueTokenIntrospector and invalid token.

AS CONTRACT:
  Real reactive HTTP introspection, mock AS active/scope,
  caller auth, exp/aud/profile, HTTP errors.

RUNTIME SECURITY:
  HTTP live server/Gateway/TLS,
  cache/revocation, concurrency/outages,
  sender-constrained token checks.
~~~

### 38.2. Một phép kiểm regression

Thử vô tình bỏ hasAuthority cancel, bỏ required read ở export hoặc thay default denyAll bằng authenticated. Nếu bộ tests không fail ở một thay đổi nguy hiểm, coverage chưa đủ. Tránh mục tiêu line coverage đơn thuần; ưu tiên **authorization mutations và denied paths**.

## 39. Checklist triển khai bộ WebTestClient Bearer security tests

### 39.1. Test environment và Spring stack

- [ ] Dự án dùng WebFlux hay Servlet đã được xác định rõ.
- [ ] WebFlux dùng SecurityWebFilterChain/ServerHttpSecurity.
- [ ] Opaque-token WebFlux dùng ReactiveOpaqueTokenIntrospector.
- [ ] Dependencies spring-boot-starter-webflux/security/oauth2-resource-server/test/security-test tương thích BOM.
- [ ] In-process WebTestClient gắn đầy đủ Spring Security filters.
- [ ] Test protected route không token ra 401, không 200.
- [ ] HTTP live-server test không dùng fake Authentication mutation để bypass remote server.
- [ ] @WebFluxTest slice đã import security configuration cần thiết.
- [ ] @SpringBootTest được dùng cho full-context integration khi phù hợp.
- [ ] @TestConfiguration fake introspector chỉ chạy trong test sources/context.
- [ ] Production startup không dùng fake all-active introspector.
- [ ] Mỗi test có synthetic tokens và test data độc lập.

### 39.2. Principal mocking và HTTP authorization

- [ ] mockOpaqueToken được dùng để kiểm giả định authenticated principal.
- [ ] Mock principal có authorities thấp nhất cần thiết.
- [ ] GET read với SCOPE_orders:read được test.
- [ ] POST cancel với SCOPE_orders:read bị từ chối.
- [ ] POST cancel với SCOPE_orders:cancel có positive control.
- [ ] Export policy AND(read,export) có đủ 4 combinations.
- [ ] Scope exact match chặn near-match, wrong case, unknown scopes.
- [ ] Vai trò ROLE_ADMIN không tự thay SCOPE_ khi không có policy mapping.
- [ ] Không dùng startsWith/contains thay exact grants.
- [ ] Route specificity cho /api/orders/export được test.
- [ ] GET/POST/PATCH/DELETE paths có explicit method policy.
- [ ] Default fallback là deny hoặc least-privilege explicit policy.
- [ ] Nếu dùng method security, @EnableReactiveMethodSecurity và proxy path được test.
- [ ] Domain authorization kiểm tenant/owner/object ngoài scopes.
- [ ] Denied request không có DB update/events/downstream effects.

### 39.3. CSRF, CORS và response semantics

- [ ] Có phân tích CSRF threat model theo cookies/session hay Bearer-only API.
- [ ] POST test kiểm scope có valid csrf() khi CSRF bật.
- [ ] Có positive control chứng minh scope guard thật.
- [ ] Test CSRF denial riêng khi ứng dụng áp dụng.
- [ ] Browser/Gateway CORS preflight có tests riêng.
- [ ] 401 missing token có Bearer challenge hợp lệ.
- [ ] 401 invalid token không bị ghi thành insufficient_scope.
- [ ] 403 missing scope được kiểm status/challenge theo Bearer policy.
- [ ] 403/404 domain denial không lộ dữ liệu tenant khác.
- [ ] 429 và AS unavailable không bị coi là scope failure.
- [ ] HTTP error body không chứa raw token/secret/full principal.

### 39.4. Raw bearer và AS introspection

- [ ] Có raw Authorization: Bearer tests qua security chain thật.
- [ ] Spy/fake reactive introspector nhận exact token string.
- [ ] Invalid token khiến principal không được tạo.
- [ ] Có AS HTTP stub với reactive introspection client thật.
- [ ] AS request URI, method, form payload, caller authentication được kiểm.
- [ ] AS response active=true được parse đúng.
- [ ] Scope JSON string chuyển thành đúng SCOPE_ authorities.
- [ ] Scope missing/empty/wrong type không tự nâng quyền.
- [ ] Wrong audience/expired/refresh-token profile bị chặn.
- [ ] AS caller HTTP 401/403 được phân loại integration error.
- [ ] AS HTTP 5xx/429/timeout/TLS fail không tạo default principal.
- [ ] AS client id/secret production không vào source/test logs.
- [ ] HTTPS trust/certificate verification có staging/integration suite.

### 39.5. Cache, revocation và resilience

- [ ] Positive cache key theo raw token fingerprint + trusted AS/caller/resource context.
- [ ] Cache không theo sub hoặc shared client_id.
- [ ] Scope downgrade/revocation được test theo hard TTL.
- [ ] Token exp được kiểm cả cache hit và new verification.
- [ ] No sliding extension vượt security freshness budget.
- [ ] AS outage sau TTL dẫn đến fail closed.
- [ ] Cache invalidation/policy-version change có regression tests.
- [ ] Single-flight per-key được test dưới same-token concurrency nếu áp dụng.
- [ ] Unique-token flood được hạn chế bằng Bulkhead/rate limiter.
- [ ] Reactor Context/security principal không rò giữa requests.
- [ ] Reactive code không block event-loop bằng introspection HTTP/block().
- [ ] DPoP/mTLS token có sender-proof tests riêng nếu profile hỗ trợ.
- [ ] Metrics và logs phân biệt invalid token, insufficient scope, tenant deny và AS unavailable.
- [ ] Không log raw Authorization, Client secrets hoặc private-key material.

### 39.6. Release gates

- [ ] Unit predicate/domain tests chạy trên mỗi PR thay policy.
- [ ] WebFlux WebTestClient in-process tests chạy trên mỗi PR.
- [ ] Raw Bearer header + AS HTTP stub tests chạy trong CI.
- [ ] Negative cases không phụ thuộc test execution order.
- [ ] Có test route được giới thiệu mới không tự accessible.
- [ ] Có staging/E2E kiểm Gateway, TLS, AS credentials nếu thay infra.
- [ ] Có runbook cho 401/403 spike, AS outage và incident token leak.
- [ ] Version Javadoc/Boot BOM đã được kiểm khi áp dụng code mẫu.
- [ ] Nội dung test không dùng production tokens/secrets.

## 40. Câu hỏi tự kiểm tra và bài tập thực hành

### 40.1. Câu hỏi kiến thức

1. WebTestClient được dùng chủ yếu cho Spring WebFlux hay Servlet MockMvc?
2. SecurityWebFilterChain khác SecurityFilterChain thế nào?
3. ReactiveOpaqueTokenIntrospector khác OpaqueTokenIntrospector Servlet ở điểm nào?
4. mockOpaqueToken() có gửi request tới Authorization Server không?
5. Test nào chứng minh BearerToken extraction từ Authorization header?
6. Vì sao WebTestClient.bindToController() không mặc định chứng minh security?
7. Vai trò của apply(springSecurity()) khi bindToApplicationContext?
8. @SpringBootTest(MOCK) khác RANDOM_PORT ở ranh giới nào?
9. mockOpaqueToken có thể inject Authentication vào remote server qua HTTP không?
10. Opaque token introspection trả active=false nghĩa là gì?
11. RFC 7662 có bắt buộc mọi response có scope, aud, exp không?
12. Spring thường biểu diễn scope orders:read thành authority nào?
13. Vì sao active=true chưa đủ để đọc mọi order?
14. 401 invalid_token khác 403 insufficient_scope thế nào?
15. Khi token missing, có nên gửi Bearer error invalid_token không?
16. AS HTTP 403 cho RS caller có phải end-user thiếu scope không?
17. Khi AS timeout, có được tạo fallback principal không?
18. Vì sao POST scope test có thể 403 do CSRF?
19. Làm sao xây positive control cho read-only scope denial test?
20. Vì sao export-only phải bị từ chối khi export cần read AND export?
21. Scope orders:cancel-other có khớp orders:cancel không?
22. Mục đích của default denyAll trên các routes chưa khai báo?
23. Tại sao @EnableReactiveMethodSecurity quan trọng?
24. Vì sao domain query theo orderId không lọc tenant có thể gây BOLA?
25. AS HTTP stub kiểm được gì mà fake introspector không kiểm được?
26. Vì sao raw-header + fake introspector vẫn chưa chứng minh TLS security?
27. Cache principal theo sub có thể gây scope escalation thế nào?
28. Cache hit có được dùng sau token exp hay hard revocation TTL không?
29. Vì sao follower cancellation quan trọng cho single-flight reactive load?
30. Unique-token flood khác same-token cache stampede ra sao?
31. DPoP proof sai nhưng token có scope đủ thì có thể cho qua không?
32. mTLS Client auth tại AS có tự khiến token thành certificate-bound không?
33. Vì sao status 403 một mình không đủ chứng minh scope guard?
34. Làm sao phát hiện production SecurityWebFilterChain chọn sai introspector?
35. Khi nào nên test HTTP live-server thay vì in-process WebTestClient?
36. Làm sao hạn chế rò credentials trong CI, logs và exception bodies?
37. Vì sao 100% line coverage chưa bảo đảm authorization an toàn?
38. Một test security tốt cần kiểm side effects nào ngoài HTTP status?

### 40.2. Bài tập 1 — chọn đúng kiểu WebTestClient

Bạn cần kiểm bốn yêu cầu:

~~~text
A. Token có SCOPE_orders:read được phép gọi GET /api/orders/123.
B. Bearer raw token inactive trả 401.
C. Scope string trong AS JSON được convert thành SCOPE_ authorities.
D. HTTPS certificate và Gateway route production-like hoạt động.
~~~

Chọn giữa mockOpaqueToken(), raw Bearer + fake reactive introspector, raw Bearer + HTTP AS stub và live-server HTTPS test. Giải thích ranh giới mỗi lựa chọn; không dùng mockOpaqueToken làm bằng chứng cho B/C/D.

### 40.3. Bài tập 2 — sửa false positive CSRF

~~~java
client.mutateWith(mockOpaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read")))
    .post()
    .uri("/api/orders/123/cancel")
    .exchange()
    .expectStatus().isForbidden();
~~~

Giả định CSRF bật. Thêm csrf() test mutator và positive control cancel scope. Kiểm mutation không thực hiện trong denied case. Nếu cả hai bị 403, hãy tìm lỗi CSRF/route/body/domain thay vì kết luận missing scope guard đã pass.

### 40.4. Bài tập 3 — thiết kế fake ReactiveOpaqueTokenIntrospector

Tạo synthetic token fixtures:

~~~text
T_READ:
  active=true, scope=orders:read, aud=orders-api.

T_CANCEL:
  active=true, scope=orders:cancel, aud=orders-api.

T_INVALID:
  active=false.

T_OTHER_AUD:
  active=true, scope=orders:cancel, aud=payments-api.

T_AS_TIMEOUT:
  Reactive publisher returns dependency failure.
~~~

Gửi raw Bearer headers từ WebTestClient. Assert GET/POST decisions, invalid token 401, wrong audience policy, AS timeout fail closed. Đếm đúng tokens mà delegate nhận và không tạo principal từ T_AS_TIMEOUT.

### 40.5. Bài tập 4 — Mock AS response scope mapping

Cấu hình mock AS /introspect trả active=true và scope="orders:read orders:export"; chạy real reactive HTTP introspector. Kiểm RS gọi đúng URI, POST body, test RS caller credentials và principal có hai SCOPE_ authorities. Thử response scope là number/null/array và active=false; không tự tạo admin scopes.

### 40.6. Bài tập 5 — kiểm export policy AND

Policy GET /api/orders/export cần **orders:read và orders:export**. Viết bốn WebTestClient test cases:

~~~text
No scope       -> deny
Read only      -> deny
Export only    -> deny
Read + export  -> pass scope check, domain may still deny
~~~

Giải thích vì sao .hasAuthority("SCOPE_orders:export") ở HTTP layer **chưa đủ**. Sửa bằng explicit combined authorization hoặc reactive method security AND. Chạy negative tests chứng minh export-only đã bị chặn.

### 40.7. Bài tập 6 — kiểm tenant/owner BOLA

Mock principal user-42, tenant alpha, SCOPE_orders:read. Gọi GET /api/tenants/beta/orders/987, trong đó Order 987 thuộc Beta. Chọn policy trả 403 hoặc concealment 404, rồi test response không lộ Beta row. Đổi path thành Alpha nhưng DB row vẫn Beta: tenant-filtered query vẫn phải deny.

### 40.8. Bài tập 7 — scope revocation theo thời gian

AS phát T với cancel scope; RS cache 7 giây. T bị revoke ở giây 2. Dùng fake Clock/Ticker kiểm:

1. Positive cache fill tại giây 0.
2. Request trong khoảng TTL theo policy.
3. Hết hard TTL, AS trả inactive.
4. Cancel bị từ chối; không side effect.
5. AS unavailable sau TTL không được kéo dài principal.
6. Một token T2 cùng subject nhưng chỉ scope read không được mượn cancel của T.

### 40.9. Bài tập 8 — điều tra production 403

Bạn thấy 403 tăng sau một deployment. Hãy xác minh lần lượt:

- Gateway/WAF/CSRF có chặn trước WebFlux security không?
- AS token metadata có scopes giống trước không?
- HTTP AuthorizationManager rule nào đang match?
- @EnableReactiveMethodSecurity có đang hoạt động không?
- Tenant/object ownership có đổi policy không?
- Introspection cache có stale authorities/old mapping version không?
- Có nhiều SecurityWebFilterChains chọn sai chain không?
- Client có đang gửi token sai audience không?

Kết luận dựa trên **request ID, denial source, synthetic test token và policy version**, không paste production access tokens vào ticket.

**Ghi nhớ:** **WebTestClient với bearer token** không chỉ là gửi Authorization header và assert 200/401/403. Trong Spring Security WebFlux, **mockOpaqueToken()** giúp kiểm authorization với principal giả nhưng **bỏ qua AS introspection**; raw **Authorization: Bearer** qua SecurityWebFilterChain kích hoạt **ReactiveOpaqueTokenIntrospector**; mock HTTP AS xác minh conversion scope và protocol, còn live HTTP tests kiểm thêm network/Gateway/TLS. Phải phân biệt **401 invalid_token** với **403 insufficient_scope**, chống 403 false positive do CSRF, kiểm audience/tenant/ownership, revocation/cache freshness, không có side effects và fail closed khi AS unavailable. Không dùng test helper như authentication implementation trong production.

## Tài liệu tham khảo chính thức

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Client, Resource Server, access token và scope.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active, scope, aud, exp, caller authorization.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer scheme, invalid_token và insufficient_scope.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation và propagation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): target resource/audience restrictions.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender proof, nonce/replay và binding.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound access tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security guidance.
- [Spring Security — Reactive OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): WebFlux Resource Server introspection.
- [Spring Security — Reactive Test Support](https://docs.spring.io/spring-security/reference/reactive/test/index.html): WebTestClient and SecurityMockServerConfigurers.
- [Spring Security — Testing OAuth 2.0 (Reactive)](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html): mockOpaqueToken/mockJwt and reactive web security tests.
- [Spring Security — ReactiveOpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/ReactiveOpaqueTokenIntrospector.html): reactive introspection contract.
- [Spring Security — Reactive Method Security](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html): @EnableReactiveMethodSecurity, @PreAuthorize.
- [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): bindToController, bindToApplicationContext and bindToServer modes.
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): @SpringBootTest and test web environments.
- [Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): StepVerifier and virtual time.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): BOLA and authorization risks.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny-by-default, least privilege and object checks.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): safe authentication/security logging.

**Lưu ý phiên bản và phạm vi:** Các ví dụ Java/WebTestClient mô tả cách kiểm thử trên Spring Boot/Spring Security hiện đại. Tên reactive test configurer, builders, auto-configuration và exception mapping có thể thay đổi giữa các phiên bản/BOM. Trước khi áp dụng, kiểm Javadoc/version thực, AS-specific introspection contract, controller fixture và domain authorization. Đây là **bài Knowledge được viết ở STEP 4**, chưa thực hiện vòng Content QA/refactor chuyên môn STEP 6.
