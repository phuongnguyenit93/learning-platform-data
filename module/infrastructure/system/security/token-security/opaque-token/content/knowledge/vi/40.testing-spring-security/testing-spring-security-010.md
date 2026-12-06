# Test integration end-to-end cho Spring Security với opaque access token

**Chương:** Testing Spring Security  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Khi một hệ thống dùng **OAuth 2.0 opaque access token**, việc gọi được `OpaqueTokenIntrospector.introspect(...)` hoặc mock một `Authentication` chưa chứng minh API thật đã an toàn. Request từ Client phải đi qua **HTTP entry point**, **Spring Security filter chain**, **Bearer authentication**, **HTTP introspection tới Authorization Server (AS)**, **validation của Resource Server (RS)**, **scope/audience/tenant**, và **kiểm quyền trên tài nguyên** trước khi Controller hoặc nghiệp vụ thực thi.

Vì vậy, **integration end-to-end test** trong chương này có mục tiêu kiểm tra một *vertical slice* đủ sát production: **gửi HTTP request thật vào Spring Boot đang chạy trên random port → Spring Security xử lý Bearer → gọi một AS test thật qua HTTP → nhận `active:true/false` và metadata → áp dụng HTTP/method/object authorization → phản hồi HTTP và xác minh side effects**.

> **Phạm vi thuật ngữ:** Test với Spring Boot application thật nhưng **AS giả lập bằng WireMock** là **HTTP integration/contract-level E2E trong phạm vi ứng dụng**, không phải E2E toàn bộ hệ sinh thái IAM production. E2E thật qua reverse proxy, mạng, TLS/mTLS, AS staging, Redis, database và Client cần một suite khác có môi trường kiểm soát. Phải nói rõ độ phủ của mỗi suite thay vì gọi mọi `@SpringBootTest` là “full E2E”.

Ví dụ theo **Spring Boot 3.x, Java 17+, Spring Security 6.x Servlet Resource Server**. Các package/builder có thể khác theo BOM, đặc biệt khi chuyển Spring Boot 4/Spring Security 7. Tất cả URI, token và secret trong bài là dữ liệu giả; mã chỉ dùng cho môi trường học/test và phải được điều chỉnh theo phiên bản thật.

**Mục tiêu bảo mật cốt lõi:** Không có bằng chứng `active:true` đáng tin thì **không cấp quyền**. Ngay cả `active:true` cũng **chưa đủ** khi token sai `aud`, thiếu `scope`, hết hạn, thuộc tenant khác, hoặc người dùng không sở hữu tài nguyên. Mọi kiểm thử phải xét **AS đã nhận request gì** và **nghiệp vụ đã thực thi hay chưa**, không chỉ xem HTTP status.

## 1. Phân biệt unit test, slice test, integration test và E2E

| Cấp kiểm thử | Phạm vi | Có HTTP introspection thật không? | Trả lời được câu hỏi gì? |
|---|---|---|---|
| **Unit test decorator** | `AudienceCheckingIntrospector` hoặc `TenantPolicy` với fake principal. | Không. | Logic so audience/tenant và nhánh deny có đúng không? |
| **MockMvc với `opaqueToken()`** | Spring MVC/filter authorization dùng authentication fixture. | **Thường không**; helper chèn token giả đã xác thực. | Route đòi authority nào? Controller có kiểm object ownership không? |
| **MockMvc với Bearer header và HTTP fake AS** | Filter/Provider/Introspector gọi WireMock, qua Servlet pipeline in-process. | Có. | Authentication pipeline/AS HTTP contract có đúng không? |
| **Spring Boot random-port + HTTP fake AS** | HTTP stack thực của ứng dụng, filter, controller, AS stub ngoài process HTTP. | Có. | Request từ HTTP client đến app rồi qua introspection và nghiệp vụ xử lý thế nào? |
| **Staging E2E** | Gateway, TLS, AS staging, RS, cache/database thật hoặc sandboxed. | Có. | Routing, trust boundary, deployment config, cert/secret/latency và revoke consistency có khớp môi trường thật không? |

**Tại sao dùng nhiều tầng?** Unit test nhanh và tái lập; integration test bắt lỗi wiring/config; staging E2E bắt lỗi tương tác deployment. Một suite không thay thế tất cả.

### Sai lầm phổ biến

```java
// This inserts a pre-authenticated token fixture.
mockMvc.perform(get("/api/orders/42")
    .with(opaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read"))));
```

Test trên **không chứng minh** Spring Security đã gọi `POST /introspect` với RS credential đúng, đã kiểm `active:false`, hoặc đã từ chối token revoked. Nó là **authorization test có fake authentication**, rất có ích nhưng không phải HTTP introspection E2E.

## 2. Kiến trúc test mục tiêu

```mermaid
sequenceDiagram
    autonumber
    participant T as JUnit HTTP Client
    participant RS as Spring Boot Orders API
    participant F as BearerTokenAuthenticationFilter
    participant I as OpaqueTokenIntrospector
    participant AS as WireMock Authorization Server
    participant P as OrderPolicy / Repository
    T->>RS: GET /api/orders/42 + Bearer A
    RS->>F: SecurityFilterChain
    F->>I: introspect(A)
    I->>AS: POST /introspect + RS Basic credentials
    AS-->>I: HTTP 200 active=true, aud=orders, scope=orders:read
    I-->>F: Verified OAuth2AuthenticatedPrincipal
    F->>P: authorize scope + tenant + owner
    P-->>F: allowed / denied
    F-->>T: HTTP 200 / 401 / 403 / 404
```

**WireMock là AS giả** nên không phát access token thật; test điều khiển phản hồi bằng fixture. Luồng Client→RS là HTTP thật ở local port, còn RS→AS cũng là HTTP đến local WireMock port. Test cần assert endpoint, HTTP method, form body, header authentication và số outbound calls để không chỉ tin một stub trả kết quả bất kỳ.

### Trust boundaries cần kiểm

- **Client → RS:** Bearer token qua `Authorization` header, không URL query.
- **RS → AS:** HTTPS trong production, RS authentication riêng; local HTTP chỉ ở test isolated.
- **AS metadata → Spring principal:** chỉ từ response đã xác minh `active:true`; validate kiểu dữ liệu.
- **Principal → API authorization:** audience/scope/tenant/owner, tránh confused deputy và BOLA/IDOR.
- **RS → data store:** tenant predicate hoặc ownership guard trong service/repository.
- **Gateway → RS:** ở staging kiểm forwarded headers, routing, trusted identity và không có đường bypass.

## 3. Những acceptance criteria cần đặt trước khi viết test

Một vertical slice tối thiểu nên chứng minh:

1. Không gửi token ⇒ **401 Bearer challenge**, không gọi AS vô ích.
2. Token `active:true` đúng audience/scope/tenant/owner ⇒ **200** và đúng response.
3. Token `active:false` ⇒ **401 Bearer `invalid_token`**, không tạo principal.
4. Token active nhưng thiếu `orders:read` ⇒ **403**, không tự coi invalid token.
5. Token active nhưng sai audience/issuer ⇒ **từ chối** dù AS trả `active:true`.
6. Token active nhưng sai tenant/owner ⇒ **403 hoặc 404 theo policy**, không rò bản ghi.
7. AS HTTP 401/403 do **RS introspection credential sai** ⇒ fail closed; không đánh đồng user token expired.
8. AS timeout/503/malformed JSON ⇒ **không cấp quyền**; classification/hậu quả cache đúng.
9. Token hết hạn/đã revoke ⇒ không được sống lại qua positive cache quá TTL.
10. POST thay đổi trạng thái bị deny ⇒ **không có database update, outbox event hoặc downstream command**.
11. RS gửi raw token đúng **AS endpoint đã cấu hình**, không follow redirects sang host tùy ý.
12. Log/metrics/response không lộ raw bearer token, client secret hoặc PII nhạy cảm.

### Định nghĩa `401`, `403`, `503` trong test

| Tình huống | Kết quả OAuth/HTTP thường phù hợp | Điều không được suy |
|---|---|---|
| Thiếu Bearer. | 401 `WWW-Authenticate: Bearer`. | Không gọi là expired. |
| AS `active:false`. | 401 `error="invalid_token"` theo RFC 6750. | Không khẳng định nguyên nhân chắc là hết hạn. |
| Active nhưng thiếu scope. | 403 `insufficient_scope` khi phù hợp. | Không cần refresh token vô hạn. |
| Active sai tenant/owner. | 403 hoặc 404 theo object privacy policy. | Không cho truy cập vì “đã authenticated”. |
| AS HTTP 401 do RS secret sai. | Fail closed; dependency/config error. | **Không** phải Client token `invalid_token` chắc chắn. |
| AS 503/timeout. | Fail closed; có thể map 503 qua custom handler. | Spring Security không mặc nhiên luôn trả 503. |

## 4. Công nghệ và tổ chức test suite

Ví dụ công nghệ:

| Công cụ | Mục đích |
|---|---|
| **JUnit Jupiter** | Test lifecycle/assertions, parameterized tests khi cần. |
| **Spring Boot Test** | Khởi động ApplicationContext và HTTP server trên random port. |
| **Spring Security Test** | MockMvc/opaqueToken fixtures cho authorization-only tests. |
| **TestRestTemplate** hoặc HTTP client phù hợp | Gửi HTTP thật đến Spring Boot test server. |
| **WireMock 3.x** | Giả AS introspection với HTTP status, JSON, Basic auth, delays và scenarios. |
| **Testcontainers** (tùy chọn) | CSDL/Redis thật để test persistence/cache integration. |
| **Awaitility / fake Clock** (tùy chọn) | Test eventual consistency hoặc deadline; ưu tiên fake clock cho unit TTL. |
| **Staging gateway/AS test realm** | Chứng minh TLS, routing, certificate, revoke và secret rotation end-to-end. |

### Dependencies tham khảo

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
    testImplementation("org.wiremock:wiremock:3.9.2") // pinned illustrative version
}
```

**Version WireMock chỉ minh họa**, không khẳng định là mới nhất. Align với BOM, JDK và dependency policies của dự án. Không chạy Gradle trong STEP viết tài liệu; các ví dụ cần được biên dịch/kiểm thử tại pipeline của ứng dụng thật.

### Test boundaries rõ ràng

```text
src/main/java/...:
    SecurityConfiguration
    AudienceTenantIntrospector
    OrderController
    OrderPolicy
    OrderRepository

src/test/java/...:
    OpaqueTokenEndToEndIT
    AudienceTenantIntrospectorTest
    OrderAuthorizationMvcTest

Test AS:
    WireMockServer dynamic port, test-only Basic credential
```

Sơ đồ là **gợi ý tổ chức**, không phải yêu cầu tạo các file này trong STEP 4. Mỗi Java `public` top-level class của ví dụ nên có source file riêng khi triển khai.

## 5. Mô hình dữ liệu Orders dùng làm mục tiêu test

Thay vì test một Controller trả `"hello"` cho mọi token active, chọn một tài nguyên có ranh giới authorization:

| Đơn hàng | Tenant | Owner subject | Amount |
|---|---|---|---:|
| `42` | `acme` | `user-17` | 125.000 VND |
| `43` | `acme` | `user-20` | 350.000 VND |
| `44` | `globex` | `user-17` | 210.000 VND |

Token user-17 thuộc Acme có thể đọc `42` nhưng **không đọc 43** của người khác hoặc **44** của tenant khác, dù cùng `sub=user-17`. Trường `aud` của token phải là `api://orders`, `scope` phải có `orders:read`, và issuer/tenant phải khớp contract.

### Test fixture không chứa PII thật

```json
{
  "active": true,
  "sub": "user-17",
  "iss": "https://login.example.test/realms/acme",
  "tenant_id": "acme",
  "aud": ["api://orders"],
  "scope": "orders:read",
  "exp": 4102444800
}
```

`4102444800` là mốc năm 2100, chỉ dùng làm **fixture “future expiration”**, không phải lifetime được khuyến nghị cho access token. Test production nên tạo thời gian tương đối bằng injected `Clock`, tránh hardcode expiry xa khi kiểm các chính sách thời hạn.

## 6. Ví dụ Spring Security configuration cho Orders API

Để E2E kiểm được bảo mật, security configuration cần thật sự sử dụng introspection, không fake principal theo mặc định.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class OrdersSecurityConfiguration {

    @Bean
    SecurityFilterChain ordersSecurity(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .sessionManagement(s -> s.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque -> {}));

        return http.build();
    }
}
```

`opaqueToken(opaque -> {})` dùng opaque Resource Server với bean/properties tương ứng. Trong một app nhiều filter chains, cần **catch-all deny chain** hoặc policy cho routes khác; riêng ví dụ này không khai báo route admin/public. Không copy cấu hình tắt CSRF tùy tiện sang ứng dụng browser có cookies/session.

### Một lớp kiểm audience/issuer/tenant riêng

Spring Security biết cách gọi AS nhưng **đừng mặc định mọi thuộc tính ứng dụng như expected audience/tenant đều được tự enforce**. Cần một validator/decorator hoặc AS contract kiểm quyền RS rất rõ. Test phải làm token active sai `aud` bị từ chối.

## 7. Tạo `OpaqueTokenIntrospector` có validation context

Một ví dụ bean theo Spring Security có builder `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` (kiểm Javadoc của version thực tế):

```java
import java.time.Clock;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class IntrospectionConfiguration {

    @Bean
    Clock securityClock() {
        return Clock.systemUTC();
    }

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret,
            Clock securityClock) {

        OpaqueTokenIntrospector remote =
            SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                .clientId(clientId)
                .clientSecret(clientSecret)
                .build();

        return new AudienceTenantIntrospector(
            remote,
            "https://login.example.test/realms/acme",
            "acme",
            "api://orders",
            securityClock);
    }
}
```

Trong production, expected issuer/tenant/audience nên đến từ **trusted configuration** và được validate khi startup, không hardcode Client input. Ví dụ chỉ dùng Acme để tập trung vào một E2E slice; multi-tenant phải có per-tenant AS routing và manager/introspector tương ứng.

### Dấu hiệu cấu hình test sai

- Có `@MockBean OpaqueTokenIntrospector` trong “E2E” nhưng test vẫn tuyên bố kiểm HTTP AS.
- Bean custom không được Spring Security chain sử dụng vì chain khác/`@Qualifier` sai.
- Override URI trong test properties nhưng custom bean đã dùng URI hardcoded.
- WireMock trả `active:true` nhưng ứng dụng không hề gửi request vì cache mock hoặc fallback permit-all.
- Scope được đặt trực tiếp vào `SecurityContextHolder` bằng test setup, bypass authentication.

## 8. Decorator xác minh issuer, tenant, audience và expiration

Ví dụ xử lý response metadata sau khi remote introspector đã xác nhận `active:true`. `iss`/`aud`/`tenant_id`/`exp` là profile bắt buộc **của ứng dụng mẫu**, không phải mọi field đều bắt buộc trong RFC 7662.

```java
import java.net.URI;
import java.net.URL;
import java.time.Clock;
import java.time.Instant;
import java.util.Collection;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceTenantIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedIssuer;
    private final String expectedTenant;
    private final String expectedAudience;
    private final Clock clock;

    public AudienceTenantIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedIssuer,
            String expectedTenant,
            String expectedAudience,
            Clock clock) {
        this.delegate = Objects.requireNonNull(delegate);
        this.expectedIssuer = Objects.requireNonNull(expectedIssuer);
        this.expectedTenant = Objects.requireNonNull(expectedTenant);
        this.expectedAudience = Objects.requireNonNull(expectedAudience);
        this.clock = Objects.requireNonNull(clock);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(rawToken);

        Object rawIssuer = principal.getAttribute("iss");
        String issuer = rawIssuer instanceof URI uri
                ? uri.toString()
                : rawIssuer instanceof URL url
                    ? url.toExternalForm()
                    : rawIssuer instanceof String s ? s : null;

        Object tenant = principal.getAttribute("tenant_id");
        Object audience = principal.getAttribute("aud");
        Object expires = principal.getAttribute("exp");

        boolean audienceMatch =
                expectedAudience.equals(audience)
                || (audience instanceof Collection<?> values
                    && values.contains(expectedAudience));
        boolean contextMatch =
                expectedIssuer.equals(issuer)
                && expectedTenant.equals(tenant)
                && audienceMatch;

        Instant expiry = asInstant(expires);
        boolean notExpired = expiry != null
                && Instant.now(clock).isBefore(expiry);

        if (!contextMatch || !notExpired) {
            throw new BadOpaqueTokenException(
                "Access token is not valid for this resource");
        }
        return principal;
    }

    private static Instant asInstant(Object raw) {
        if (raw instanceof Instant instant) {
            return instant;
        }
        if (raw instanceof Number epochSeconds) {
            return Instant.ofEpochSecond(epochSeconds.longValue());
        }
        return null;
    }
}
```

**Giới hạn:** `Number.longValue()` giả định upstream đã kiểm kiểu/giới hạn dữ liệu; một protocol parser production cần kiểm strict integers và chống giá trị overflow. Nếu principal attributes do `SpringOpaqueTokenIntrospector` chuẩn hóa `iss` thành `URL` thay `URI`/String, cần bổ sung adapter được test cho đúng version; **không bỏ issuer check để sửa lỗi test**. Không chấp nhận `exp` thiếu khi profile yêu cầu, không so audience bằng substring.

### Không biến policy failure thành AS `active:false`

Decorator ném `BadOpaqueTokenException` cho sai aud/tenant/expiry, nhưng điều đó **không chứng minh AS đã trả `active:false`**. Nếu negative caching được dùng, **chỉ cache strict AS inactive response** theo policy, không cache mọi exception của decorator là inactive trên mọi RS.

## 9. Xây dựng OrderRepository fixture và domain policy

Để test kiểm quyền thật, cần một service mà **đúng Bearer scope nhưng sai chủ sở hữu** vẫn bị từ chối. Ví dụ repository in-memory sau chỉ dùng cho bài học, không phải database implementation production:

```java
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Repository;

record OrderDto(UUID id, String tenantId,
                String ownerSubject, long amountCents) {}

@Repository
class OrderRepository {

    static final UUID ACME_ORDER_42 =
        UUID.fromString("00000000-0000-0000-0000-000000000042");
    static final UUID ACME_ORDER_43 =
        UUID.fromString("00000000-0000-0000-0000-000000000043");
    static final UUID GLOBEX_ORDER_44 =
        UUID.fromString("00000000-0000-0000-0000-000000000044");

    private final Map<UUID, OrderDto> rows = Map.of(
        ACME_ORDER_42,
            new OrderDto(ACME_ORDER_42, "acme", "user-17", 125_000),
        ACME_ORDER_43,
            new OrderDto(ACME_ORDER_43, "acme", "user-20", 350_000),
        GLOBEX_ORDER_44,
            new OrderDto(GLOBEX_ORDER_44, "globex", "user-17", 210_000)
    );

    Optional<OrderDto> findById(UUID id) {
        return Optional.ofNullable(rows.get(id));
    }

    boolean existsOwnedBy(UUID id, String tenant, String subject) {
        return findById(id).filter(row ->
            row.tenantId().equals(tenant)
                && row.ownerSubject().equals(subject)).isPresent();
    }
}
```

**Không lấy `tenantId`/`ownerSubject` từ HTTP body hay `X-User` header** để cấp quyền. Chúng phải đến từ principal được AS xác minh. Ở production, predicate nên nằm trong **SQL query với tenant/ownership cùng lúc** hoặc row-level security đúng quy định, không dựa vào một lần lookup độc lập rồi update khác transaction.

### Method policy

```java
import java.util.UUID;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.stereotype.Component;

@Component("orderPolicy")
class OrderPolicy {
    private final OrderRepository repository;

    OrderPolicy(OrderRepository repository) {
        this.repository = repository;
    }

    public boolean canRead(Authentication authentication, UUID id) {
        if (authentication == null || !authentication.isAuthenticated()) {
            return false;
        }
        if (!(authentication.getPrincipal()
                instanceof OAuth2AuthenticatedPrincipal principal)) {
            return false;
        }
        Object tenant = principal.getAttribute("tenant_id");
        Object subject = principal.getAttribute("sub");
        if (!(tenant instanceof String tenantId)
                || !(subject instanceof String subjectId)) {
            return false;
        }
        return repository.existsOwnedBy(id, tenantId, subjectId);
    }
}
```

**Mẫu được tạo để test BOLA/IDOR**: có `orders:read` không đồng nghĩa được đọc toàn bộ orders. Sau khi tích hợp, test `OrderPolicy` phải chứng minh subject Acme đọc được 42 nhưng không được đọc 43/44.

## 10. Service và Controller chịu trách nhiệm sau Spring authentication

```java
import java.util.UUID;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.parameters.P;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;

@Service
class OrderQueryService {
    private final OrderRepository repository;

    OrderQueryService(OrderRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders:read') and " +
        "@orderPolicy.canRead(authentication, #id)")
    public OrderDto getOrder(@P("id") UUID id) {
        return repository.findById(id)
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND));
    }
}
```

```java
import java.util.UUID;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderQueryService service;

    OrderController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    OrderDto get(@PathVariable UUID id) {
        return service.getOrder(id);
    }
}
```

**Giải thích:** HTTP rule đòi `SCOPE_orders:read`; method `@PreAuthorize` đòi thêm ownership/tenant. `@EnableMethodSecurity` phải bật và service được gọi qua Spring proxy, không self-invocation. Response 403 cho sai owner là một phương án; một API chú trọng privacy có thể dùng 404 để ẩn sự tồn tại bản ghi, nhưng cần thiết kế riêng policy/error handler và test.

### E2E cần kiểm thứ tự thực thi

```text
Untrusted HTTP request
    -> auth filter checks Bearer
    -> introspection active/aud/tenant/exp
    -> scope-based HTTP authorization
    -> method-level object policy
    -> repository read
    -> serialized response
```

**Không chạy repository write/event trước khi authentication hoàn tất.** Với GET, không nên có mutation side effect; các test phương thức ghi sẽ cần spy/database assertions.

## 11. Cấu hình kiểm thử dùng port ngẫu nhiên

Một test cho HTTP stack thực nên chạy:

```java
@SpringBootTest(webEnvironment =
    SpringBootTest.WebEnvironment.RANDOM_PORT)
```

So với `webEnvironment=MOCK`, cách này mở **embedded HTTP server** thực của Spring Boot; TestRestTemplate gửi request qua TCP loopback. Đây là một bước gần production hơn MockMvc, dù vẫn có AS giả và datastore fixture.

### Hai random ports

```text
Application under test:
    http://127.0.0.1:<random-application-port>

WireMock fake AS:
    http://127.0.0.1:<random-introspection-port>/introspect
```

Không hardcode port 8080/9090 gây collision với các workers/CI jobs khác. Không dùng `http://...` trong production introspection; HTTPS và certificate verification phải được staging/E2E suite riêng kiểm.

## 12. Setup WireMock làm AS bằng `@DynamicPropertySource`

Ví dụ một lớp test đầy đủ về cấu hình HTTP endpoint, và các helper cho test cases kế tiếp:

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;

import com.github.tomakehurst.wiremock.WireMockServer;
import java.nio.charset.StandardCharsets;
import java.util.Base64;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@SpringBootTest(webEnvironment =
    SpringBootTest.WebEnvironment.RANDOM_PORT)
class OpaqueTokenEndToEndIT {

    private static final WireMockServer AS =
        new WireMockServer(options().dynamicPort());

    static {
        AS.start();
    }

    private static final String RS_CLIENT_ID = "orders-rs-test";
    private static final String RS_CLIENT_SECRET = "test-secret-only";

    @Autowired
    TestRestTemplate http;

    @DynamicPropertySource
    static void configureAs(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> AS.baseUrl() + "/introspect");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> RS_CLIENT_ID);
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> RS_CLIENT_SECRET);
    }

    @BeforeEach
    void resetAs() {
        AS.resetAll();
    }

    @AfterAll
    static void shutdownAs() {
        AS.stop();
    }

    private String basicHeader() {
        String credentials = RS_CLIENT_ID + ":" + RS_CLIENT_SECRET;
        return "Basic " + Base64.getEncoder().encodeToString(
            credentials.getBytes(StandardCharsets.UTF_8));
    }

    private void stubToken(String testToken, String jsonResponse) {
        AS.stubFor(post(urlEqualTo("/introspect"))
            .withHeader("Authorization", equalTo(basicHeader()))
            .withHeader("Content-Type",
                containing("application/x-www-form-urlencoded"))
            .withRequestBody(containing("token=" + testToken))
            .willReturn(okJson(jsonResponse)));
    }
}
```

**Chú ý:** lớp trên là **test fixture skeleton**; các phương thức `@Test` ở mục sau được chèn vào **cùng lớp**, không chạy như file Java tách rời. `@AfterAll`/`@BeforeEach` giúp tránh WireMock state từ test trước. Với parallel JUnit classes, nên có WireMock instance/test context cách ly để không đụng shared static server/scenarios. Spring test context caching cũng cần lifecycle hợp lý.

### Vì sao cần kiểm Basic header?

Basic header `orders-rs-test:test-secret-only` là **credential của RS để introspect**. `client_id` mà AS trả trong JSON introspection (nếu có) thường là **OAuth Client nhận token ban đầu**, khác RS identity này. Nếu credential RS bị gửi sai AS/tenant, đó là lỗi bảo mật dù test HTTP status cuối cùng là 401.

### Token fixture phải là chuỗi giả

```text
OPAQUE_ACTIVE_ACME_42
OPAQUE_INACTIVE_EXPIRED
OPAQUE_ACTIVE_NO_SCOPE
OPAQUE_ACTIVE_WRONG_AUD
```

Chỉ dùng literal an toàn cho form encoding; với token production có ký tự đặc biệt, adapter HTTP phải **URL-encode form values** đúng chuẩn, không ghép `"token="+rawToken` theo cách không escape. Test nên bổ sung token chứa `+`, `/`, `=` hoặc non-ASCII theo profile AS nếu được phép.

## 13. HTTP client helper để gửi Bearer token

Trong lớp test ở mục 12, thêm:

```java
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.ResponseEntity;

private ResponseEntity<String> readOrder(
        String accessToken, String orderUuid) {
    HttpHeaders headers = new HttpHeaders();
    if (accessToken != null) {
        headers.setBearerAuth(accessToken);
    }

    return http.exchange(
        "/api/orders/" + orderUuid,
        HttpMethod.GET,
        new HttpEntity<Void>(headers),
        String.class);
}
```

`TestRestTemplate` trên `RANDOM_PORT` gửi request tới ứng dụng đang chạy. Không gọi trực tiếp `OrderController`, không đặt `SecurityContextHolder` trong test và không sử dụng `opaqueToken()` fixture ở E2E path.

### Helper kiểm đúng AS call

```java
private void verifyIntrospectedOnce(String testToken) {
    AS.verify(1, postRequestedFor(urlEqualTo("/introspect"))
        .withHeader("Authorization", equalTo(basicHeader()))
        .withRequestBody(containing("token=" + testToken)));
}
```

**Tách verify call count khỏi status**: một request trả 401 có thể đã gọi sai AS hay gọi nhiều lần không cần thiết. Với E2E HTTP fake AS, **assert AS interaction** là bằng chứng quan trọng rằng Spring Security authentication đã thật sự chạy.

## 14. E2E happy path: active token đúng scope và đúng owner

Thêm test trong `OpaqueTokenEndToEndIT`:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;

@Test
void validTokenCanReadItsOwnOrder() {
    stubToken("OPAQUE_ACTIVE_ACME_42", """
        {
          "active": true,
          "iss": "https://login.example.test/realms/acme",
          "tenant_id": "acme",
          "sub": "user-17",
          "aud": ["api://orders"],
          "scope": "orders:read",
          "exp": 4102444800
        }
        """);

    var response = readOrder(
        "OPAQUE_ACTIVE_ACME_42",
        "00000000-0000-0000-0000-000000000042");

    assertEquals(HttpStatus.OK, response.getStatusCode());
    assertNotNull(response.getBody());
    assertTrue(response.getBody().contains("acme"));
    assertTrue(response.getBody().contains("125000"));

    verifyIntrospectedOnce("OPAQUE_ACTIVE_ACME_42");
}
```

Test này chứng minh **từ HTTP entry đến dữ liệu** trên một fixture. Trong production nên parse response JSON có schema/fields rõ thay vì chỉ dùng `contains(...)`; ví dụ giản lược để tập trung vào chain, còn tests serializer nên xác nhận không có các field nhạy cảm bị lộ.

### Những điều vẫn cần test riêng

- Scope `orders:read` có thực sự thành authority `SCOPE_orders:read` qua adapter.
- `exp` kiểu/clock validator có khớp Spring version.
- Header AS client authentication là Basic đúng theo hợp đồng.
- Request body form token đúng sau URL encoding.
- Không log cả raw token/secret.
- Nếu dùng audience- or tenant-scoped AS metadata, không cho Client tự khai tenant thay metadata AS.

## 15. E2E 401: không có access token

```java
@Test
void missingBearerTokenIsRejectedBeforeIntrospection() {
    var response = readOrder(
        null,
        "00000000-0000-0000-0000-000000000042");

    assertEquals(HttpStatus.UNAUTHORIZED, response.getStatusCode());
    assertTrue(response.getHeaders().containsKey("WWW-Authenticate"));
    AS.verify(0, postRequestedFor(urlEqualTo("/introspect")));
}
```

**Không có token thì không cần POST tới AS.** Không phải mọi 401 đều có `error="invalid_token"`: RFC 6750 phân biệt trường hợp **không có authentication information** với **credential đã được cung cấp nhưng invalid**. Challenge có thể chỉ là `WWW-Authenticate: Bearer realm="..."`.

### Không dùng `?access_token=...` để “sửa” test

Bearer qua URL query/path dễ rò trong logs/browser history/referrer và có rủi ro credentials duplication. Test E2E nên gửi Bearer qua `Authorization` header; có thể thêm negative test kiểm API **không chấp nhận query token** nếu ứng dụng cấu hình chỉ cho header.

## 16. E2E 401 `invalid_token`: AS trả `active:false`

```java
@Test
void inactiveTokenProducesBearerInvalidTokenChallenge() {
    stubToken("OPAQUE_INACTIVE_EXPIRED", """
        {"active":false}
        """);

    var response = readOrder(
        "OPAQUE_INACTIVE_EXPIRED",
        "00000000-0000-0000-0000-000000000042");

    assertEquals(HttpStatus.UNAUTHORIZED, response.getStatusCode());

    String challenge = response.getHeaders()
        .getFirst("WWW-Authenticate");
    assertNotNull(challenge);
    assertTrue(challenge.startsWith("Bearer"));
    assertTrue(challenge.contains("error=\"invalid_token\""));

    verifyIntrospectedOnce("OPAQUE_INACTIVE_EXPIRED");
}
```

**Lưu ý chuỗi Java:** phép assert so header chứa dấu nháy kép; trong Java source dùng ký hiệu escape `\"` bên trong string literal. Khi copy vào project, kiểm compiler/test assertions theo Java source chứ không dựa vào rendering Markdown.

**Về ý nghĩa:** test chứng minh **AS nói inactive ⇒ RS trả Bearer invalid token**. Nó **không chứng minh token thực sự expired**, vì `active:false` có thể là revoked, unknown, wrong AS hoặc caller không được phép biết token. Dùng error semantics trung thực.

## 17. E2E 403: active nhưng thiếu scope

```java
@Test
void activeTokenWithoutOrdersScopeIsForbidden() {
    stubToken("OPAQUE_ACTIVE_NO_SCOPE", """
        {
          "active": true,
          "iss": "https://login.example.test/realms/acme",
          "tenant_id": "acme",
          "sub": "user-17",
          "aud": ["api://orders"],
          "scope": "profile:read",
          "exp": 4102444800
        }
        """);

    var response = readOrder(
        "OPAQUE_ACTIVE_NO_SCOPE",
        "00000000-0000-0000-0000-000000000042");

    assertEquals(HttpStatus.FORBIDDEN, response.getStatusCode());
    verifyIntrospectedOnce("OPAQUE_ACTIVE_NO_SCOPE");
}
```

Ở đây token **đã authenticated** và context đạt, nhưng không có `SCOPE_orders:read`. Kỳ vọng 403; với `BearerTokenAccessDeniedHandler`, `WWW-Authenticate` có thể chứa `insufficient_scope` theo Spring version/auth state. **Không tự refresh token hoặc retry introspection** để tìm scope lớn hơn.

## 18. E2E sai audience: `active:true` không đủ

Một AS có thể công nhận token dành cho API Payments:

```java
@Test
void activePaymentsTokenCannotAccessOrders() {
    stubToken("OPAQUE_ACTIVE_WRONG_AUD", """
        {
          "active": true,
          "iss": "https://login.example.test/realms/acme",
          "tenant_id": "acme",
          "sub": "user-17",
          "aud": ["api://payments"],
          "scope": "orders:read",
          "exp": 4102444800
        }
        """);

    var response = readOrder(
        "OPAQUE_ACTIVE_WRONG_AUD",
        "00000000-0000-0000-0000-000000000042");

    assertEquals(HttpStatus.UNAUTHORIZED, response.getStatusCode());
    verifyIntrospectedOnce("OPAQUE_ACTIVE_WRONG_AUD");
}
```

**Vì sao đây là 401 thay vì 403 trong mẫu?** `AudienceTenantIntrospector` coi token có audience không đúng là **credential không hợp lệ cho Resource Server này** và ném `BadOpaqueTokenException`; chưa tạo authentication thành công. Một framework/policy có thể diễn đạt lỗi khác nhưng **không được cấp quyền**.

### Các biến thể phải thử

| `aud` do AS trả | Expected audience | Kỳ vọng |
|---|---|---|
| `"api://orders"` | `api://orders` | Khớp. |
| `["api://orders"]` | `api://orders` | Khớp. |
| `["api://payments"]` | `api://orders` | Từ chối. |
| `"api://orders-admin"` | `api://orders` | Từ chối, không dùng `startsWith`. |
| Không có field `aud` | Bắt buộc audience | Từ chối. |
| `["api://orders","api://reports"]` | `api://orders` | Chỉ chấp nhận nếu AS và local policy cho phép multi-audience. |

**Không dùng `X-Audience` từ request làm expected value** và không chọn audience từ scope thay vì kiểm `aud` độc lập.

## 19. E2E sai issuer hoặc tenant

### Đúng issuer nhưng sai tenant

```java
@Test
void sameIssuerButWrongTenantIsRejected() {
    stubToken("OPAQUE_WRONG_TENANT", """
        {
          "active": true,
          "iss": "https://login.example.test/realms/acme",
          "tenant_id": "globex",
          "sub": "user-17",
          "aud": ["api://orders"],
          "scope": "orders:read",
          "exp": 4102444800
        }
        """);

    var response = readOrder(
        "OPAQUE_WRONG_TENANT",
        "00000000-0000-0000-0000-000000000042");

    assertEquals(HttpStatus.UNAUTHORIZED, response.getStatusCode());
    verifyIntrospectedOnce("OPAQUE_WRONG_TENANT");
}
```

### Sai issuer dù tenant giống

```java
@Test
void tokenFromWrongIssuerIsRejected() {
    stubToken("OPAQUE_WRONG_ISSUER", """
        {
          "active": true,
          "iss": "https://login.example.test/realms/globex",
          "tenant_id": "acme",
          "sub": "user-17",
          "aud": ["api://orders"],
          "scope": "orders:read",
          "exp": 4102444800
        }
        """);

    var response = readOrder(
        "OPAQUE_WRONG_ISSUER",
        "00000000-0000-0000-0000-000000000042");

    assertEquals(HttpStatus.UNAUTHORIZED, response.getStatusCode());
    verifyIntrospectedOnce("OPAQUE_WRONG_ISSUER");
}
```

**Ranh giới bảo mật:** AS metadata chỉ đáng tin khi response đến từ AS đã được cấu hình/trust. Một token từ AS khác không được chấp nhận chỉ vì `sub`/`aud`/`scope` trông tương tự. Nếu ứng dụng có nhiều issuer, test phải xác nhận token **không bị gửi sang mọi AS để tìm nơi trả `active:true`**.

### Field `iss` của RFC 7662 là optional

Trong **RFC 7662**, `iss` không bắt buộc với mọi AS. **Ứng dụng ví dụ** định nghĩa profile bắt buộc `iss`, `tenant_id`, `aud` và `exp`, do đó test response thiếu các field này phải fail closed. Một deployment khác có thể dùng **provenance contract từ endpoint AS đã xác thực** nếu không trả `iss`, nhưng phải chứng minh bằng contract test thay vì tự điền issuer từ request.

## 20. E2E object-level authorization: cùng scope nhưng khác owner

User-17 thuộc Acme có `orders:read` nhưng không được đọc order 43 của user-20:

```java
@Test
void activeTokenCannotReadAnotherUsersOrder() {
    stubToken("OPAQUE_ACTIVE_OWNERSHIP", """
        {
          "active": true,
          "iss": "https://login.example.test/realms/acme",
          "tenant_id": "acme",
          "sub": "user-17",
          "aud": ["api://orders"],
          "scope": "orders:read",
          "exp": 4102444800
        }
        """);

    var response = readOrder(
        "OPAQUE_ACTIVE_OWNERSHIP",
        "00000000-0000-0000-0000-000000000043");

    assertEquals(HttpStatus.FORBIDDEN, response.getStatusCode());
    verifyIntrospectedOnce("OPAQUE_ACTIVE_OWNERSHIP");
}
```

**Đây là authorization failure, không phải token invalid.** Introspection thành công, HTTP scope rule đạt, nhưng `@orderPolicy.canRead(...)` từ chối vì `ownerSubject` sai. Không được cho một admin-like `scope` chung tự động vượt tenant/object policy nếu không có đặc tả quyền riêng được duyệt.

### Cross-tenant với cùng `sub`

Token Acme `sub=user-17` không được đọc order Globex 44 dù ownerSubject cũng là `user-17`. `OrderPolicy` so **cả tenantId và subject**, do đó test:

```java
var crossTenantResponse = readOrder(
    "OPAQUE_ACTIVE_OWNERSHIP",
    "00000000-0000-0000-0000-000000000044");

assertEquals(HttpStatus.FORBIDDEN,
    crossTenantResponse.getStatusCode());
```

Trong test suite có cache, nếu reuse cùng token giữa nhiều requests, cần tính số AS calls theo policy; không mặc nhiên `verifyIntrospectedOnce` sau hai requests trừ khi cache/single-flight đảm bảo.

## 21. E2E đã hết hạn: kiểm epoch seconds và injected Clock

Token có thể đã được AS công nhận `active:true` nhưng `exp` ở quá khứ; Resource Server không nên dùng principal rõ ràng đã hết hạn theo profile.

```java
@Test
void activeResponseWithPastExpirationIsRejected() {
    stubToken("OPAQUE_PAST_EXP", """
        {
          "active": true,
          "iss": "https://login.example.test/realms/acme",
          "tenant_id": "acme",
          "sub": "user-17",
          "aud": ["api://orders"],
          "scope": "orders:read",
          "exp": 946684800
        }
        """);

    var response = readOrder(
        "OPAQUE_PAST_EXP",
        "00000000-0000-0000-0000-000000000042");

    assertEquals(HttpStatus.UNAUTHORIZED, response.getStatusCode());
    verifyIntrospectedOnce("OPAQUE_PAST_EXP");
}
```

`946684800` là mốc năm 2000 UTC, đã qua. Nhưng **test boundary chính xác** `now = exp` không nên dùng system clock động; hãy inject `Clock.fixed(...)` vào validator/test configuration.

### Bảng clock boundary

| `exp` | Clock ở RS | Kỳ vọng theo policy không leeway |
|---|---|---|
| `2030-01-01T00:00:00Z` | `2029-12-31T23:59:59Z` | Có thể còn hạn, nhưng vẫn cần `active:true` và policy khác. |
| `2030-01-01T00:00:00Z` | `2030-01-01T00:00:00Z` | Hết hạn tại boundary. |
| `2030-01-01T00:00:00Z` | `2030-01-01T00:00:01Z` | Hết hạn. |

AS có thể áp clock-skew policy khác; E2E phải xác định **hợp đồng AS–RS**, không tự kéo dài token vài phút vì test bị flake.

## 22. E2E hợp đồng JSON: Boolean `active` bắt buộc

RFC 7662 quy định `active` là Boolean. Một response thiếu field này hoặc dùng string thay Boolean không nên tạo authenticated principal:

```json
{"active":"true"}
```

```json
{"scope":"orders:read","aud":["api://orders"]}
```

```json
{"active":null}
```

### Parameterized test idea

```java
@ParameterizedTest
@ValueSource(strings = {
    "{\"active\":\"true\"}",
    "{\"scope\":\"orders:read\"}",
    "{\"active\":null}"
})
void invalidIntrospectionSchemaNeverAuthenticates(String body) {
    // Requires JUnit params imports:
    // org.junit.jupiter.params.ParameterizedTest
    // org.junit.jupiter.params.provider.ValueSource
    AS.stubFor(post(urlEqualTo("/introspect"))
        .withRequestBody(containing("token=OPAQUE_BAD_SCHEMA"))
        .willReturn(okJson(body)));

    var result = readOrder(
        "OPAQUE_BAD_SCHEMA",
        "00000000-0000-0000-0000-000000000042");

    assertFalse(result.getStatusCode().is2xxSuccessful());
    // Must also assert no protected read/write side effects.
}
```

**Ranh giới:** một số libraries có thể parse/normalize schema theo cách riêng. Nếu strict type validation là yêu cầu security profile, cần test **HTTP adapter thật** hoặc thêm wrapper/validator để bắt string/`null`. Đừng chỉ test `assertFalse(2xx)` rồi bỏ qua một 500 không được phân loại; hãy bổ sung assertions về **exception category, logs và dependency error response contract**.

## 23. E2E Authorization Server từ chối credential của Resource Server

Một AS có thể trả **HTTP 401** vì RS introspection client ID/secret sai:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
Content-Type: application/json

{"error":"invalid_client"}
```

Test AS stub độc lập với token:

```java
@Test
void asRejectingResourceServerCredentialFailsClosed() {
    AS.stubFor(post(urlEqualTo("/introspect"))
        .willReturn(aResponse().withStatus(401)
            .withHeader("WWW-Authenticate",
                "Basic realm=\"introspection\"")));

    var result = readOrder(
        "OPAQUE_ANY",
        "00000000-0000-0000-0000-000000000042");

    assertFalse(result.getStatusCode().is2xxSuccessful());
    AS.verify(1, postRequestedFor(urlEqualTo("/introspect")));
}
```

**Không nhầm:** AS HTTP 401 là authentication failure của **RS đối với AS**, không phải bằng chứng Client token expired. API có thể dùng một **custom dependency-error mapping** (ví dụ 503) để Client không refresh vô ích; Spring Security không tự động bảo đảm một status 503 trong mọi cấu hình.

### Hai kiểm tra không được bỏ

1. Test adapter **không gọi lại** AS HTTP 401 nhiều lần bằng cùng secret trong retry policy.
2. Test log/error response **không lộ RS secret, raw token hoặc internal AS URI**; không forward `WWW-Authenticate: Basic` của AS như một challenge dành cho OAuth Client gọi Orders.

## 24. E2E AS timeout, 5xx hoặc malformed response

Các failure cần test riêng:

```java
@Test
void asUnavailableDoesNotAllowProtectedOperation() {
    AS.stubFor(post(urlEqualTo("/introspect"))
        .willReturn(aResponse().withStatus(503)
            .withHeader("Content-Type", "application/json")
            .withBody("{\"error\":\"temporarily_unavailable\"}")));

    var result = readOrder(
        "OPAQUE_AS_UNAVAILABLE",
        "00000000-0000-0000-0000-000000000042");

    assertFalse(result.getStatusCode().is2xxSuccessful());
    // Add assertions for dependency classification, timeout budget,
    // zero business side effects and zero invalid-token cache inserts.
}
```

### Test timeout bằng delayed fake AS

```java
AS.stubFor(post(urlEqualTo("/introspect"))
    .willReturn(okJson("{\"active\":true}")
        .withFixedDelay(1_500)));
```

Khi HTTP client timeout đặt 300ms và tổng auth budget 800ms, request **không nên bị giữ đến 1.500ms**. **Chỉ với WireMock delay không chứng minh total deadline**; cần cấu hình timeout trên HTTP adapter Spring sử dụng, cộng guard/cancellation thực, rồi đo elapsed với dung sai CI.

### Không biến 503 thành `active:false`

```text
AS 503 or timeout
    -> no trusted token state available
    -> do NOT create OAuth2AuthenticatedPrincipal
    -> do NOT write "inactive" marker into cache
    -> fail closed with dependency classification
```

Nếu exception từ Spring introspection bị map về HTTP 401, hệ thống vẫn cần vận hành phân biệt đây là **AS failure** chứ không phải Client hết hạn; muốn contract HTTP 503 riêng, thực hiện tại Spring Security filter-level exception handling và viết integration test.

## 25. E2E token revocation: active chuyển thành inactive

Không nên chỉ tạo một test `active:false` độc lập; nên có **test vòng đời**:

```mermaid
sequenceDiagram
    autonumber
    participant C as JUnit HTTP Client
    participant RS as Spring Orders API
    participant AS as WireMock AS
    C->>RS: GET /orders/42 with token A
    RS->>AS: introspect A
    AS-->>RS: active=true
    RS-->>C: 200
    Note over AS: Change stub/state: A revoked
    C->>RS: GET /orders/42 with token A
    RS->>AS: introspect A
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
```

### Khi ứng dụng không cache introspection

Trong test app **không có cache**, request thứ hai cần gọi AS lại; sau khi stub đổi từ active sang inactive, phải bị từ chối.

### Khi ứng dụng có positive cache

Lần request thứ hai có thể dùng verified cache entry **còn hạn theo chính sách**. Khi kiểm revoke SLA:

1. Ghi lại thời gian introspection gần nhất.
2. Chuyển fake AS từ active sang inactive.
3. Tiến `Clock`/ticker hoặc gửi invalidation event theo cơ chế thật.
4. Xác minh token bị từ chối **không muộn hơn freshness budget** được duyệt.
5. Không dùng `Thread.sleep(30_000)` trong unit test TTL; dùng fake ticker. HTTP staging E2E có thể đo propagation với tolerance thực.

**Không tự tuyên bố revocation có hiệu lực tức thời** nếu caching/replica lag thực tế còn cửa sổ chấp nhận.

## 26. E2E cache phải kiểm AS call count, freshness và `no-store`

Nếu ứng dụng có wrapper cache kết quả introspection, một test nên assert:

| Case | Requests Client | Calls tới AS | Kết quả |
|---|---:|---:|---|
| Không cache. | 2 với cùng token active. | Thường 2. | Hai lần đều policy validation. |
| Positive cache TTL còn hạn và AS cho phép. | 2 với cùng token. | Có thể 1. | Entry còn hạn; vẫn kiểm object/DPoP proof mỗi request. |
| Positive cache hết TTL. | 2 tách qua expiration. | 2. | Introspect lại. |
| AS `Cache-Control: no-store`. | 2. | 2 nếu policy tuân thủ no-store. | Không lưu derived principal. |
| AS `active:false`; negative caching tắt. | 2. | 2. | Hai lần deny, không biến thành active. |
| AS HTTP 503. | 1. | Theo bounded retry policy. | Không cache negative marker giả. |
| Cache chưa hết TTL nhưng `exp` đã qua. | Bất kỳ. | Không cấp quyền. | `exp` là giới hạn tuyệt đối theo profile. |

### Cache key còn là vấn đề bảo mật

Cache dùng chung cho nhiều issuer/RS/tenants không được chỉ key bằng raw token rồi bỏ qua context. Test phải tạo **cùng token fixture** ở hai AS/tenant và chứng minh không nhầm kết quả. HMAC/keyed lookup giúp giảm nguy cơ raw token lộ qua Redis keys/metrics, nhưng **không thay namespace/authorization isolation**.

### Kiểm race khi revoke

```text
Attempt 1 (old): AS active=true, response delayed
Attempt 2 (new): AS active=false, response returns first

Wrong cache behavior:
    write INACTIVE
    then old delayed ACTIVE overwrites
    -> revoked token resurrected in cache
```

Nếu ứng dụng thực hiện concurrent retries, cache writes hoặc invalidation, cần version/freshness monotonicity rule và test race. Một đơn vị `active` đơn lẻ không thể giải quyết ordering; thiết kế dựa trên AS decision time/revision khi có contract đáng tin, hoặc không share cache trong tình huống không an toàn.

## 27. Không lạm dụng `@WithMockUser` hay `opaqueToken()` trong E2E

Spring Security Test cung cấp nhiều helper:

```java
// Authorization-only examples:
mockMvc.perform(get("/api/orders/42")
    .with(opaqueToken()
        .attributes(a -> {
            a.put("sub", "user-17");
            a.put("tenant_id", "acme");
            a.put("aud", java.util.List.of("api://orders"));
        })
        .authorities(new SimpleGrantedAuthority("SCOPE_orders:read"))));
```

Những fixture này rất tốt để test Controller, method security, quyền object với tốc độ nhanh. Tuy nhiên:

- Không có AS HTTP call để test TLS/credential/body.
- Không kiểm `active:false` hoặc revoked-token propagation thực.
- Không kiểm Spring opaque introspector bean có được inject đúng chain.
- Không kiểm hệ thống xử lý AS timeout/invalid JSON.
- Không kiểm reverse proxy/Gateway forwarding.

**Dùng song song** với real-Bearer-header HTTP integration tests, không thay thế. Một dự án có 500 MockMvc authorization tests vẫn có thể bị lỗi production vì client secret introspection sai hoặc AS URI sai.

## 28. Test HTTP ghi dữ liệu: không có side effect khi authentication fail

Các test GET dễ qua nhưng chưa đủ để phát hiện lỗi nguy hiểm: Controller/service đã **ghi DB hoặc gửi lệnh thanh toán trước khi quyền được kiểm**.

Ví dụ API thật:

```http
POST /api/payments/00000000-0000-0000-0000-000000000042/refund HTTP/1.1
Authorization: Bearer OPAQUE_REFUND_TOKEN
Idempotency-Key: order-42-refund-001
Content-Type: application/json

{"reason":"duplicate_charge"}
```

Muốn test, application fixture phải khai báo **Payments filter chain có audience `api://payments`**, scope `payments:refund` và domain policy riêng. Không được dùng `OrdersSecurityConfiguration` chỉ cho GET ở mục 6 để tuyên bố đã test refund: route này bị `denyAll` trước khi đến Controller.

### Assertions cho invalid token

```text
Arrange:
    AS stub returns {"active":false}
    payment ledger is empty
    payment gateway command spy has zero calls
    outbox table has zero pending refund events

Act:
    HTTP POST /api/payments/{id}/refund
    Authorization: Bearer OPAQUE_INACTIVE

Assert:
    401 Bearer invalid_token (or documented security error)
    AS introspection called once (unless policy has explicit retry)
    ledger row count remains zero
    gateway command spy invoked zero times
    outbox row count remains zero
```

### Assertions cho token active nhưng thiếu scope

```text
AS: active=true, aud=payments, scope=payments:read
HTTP: POST /payments/{id}/refund

Expected:
    HTTP 403 insufficient_scope when appropriate
    zero side effects
    no retry with another token
```

### Vì sao phải kiểm SQL và outbox, không chỉ mock gateway?

Một ứng dụng có thể ghi bản ghi refund/outbox **trước** khi gửi request tới provider ngoài. Test `verifyNoInteractions(paymentGateway)` vẫn có thể pass trong khi database đã bị sửa. Với Testcontainers PostgreSQL hoặc database sandbox, kiểm **số bản ghi, status và transaction rollback**; nếu có asynchronous outbox consumer, test eventual delivery và idempotency riêng.

## 29. Test idempotency và retry của HTTP Client

Khi Client nhận `401 invalid_token`, nó có thể refresh token rồi retry một request **phù hợp**. Nhưng với `POST` có side effects, cần phân biệt:

- **Lỗi authentication ở trước nghiệp vụ:** thường không nên có side effect.
- **Timeout ở Gateway/Client sau khi nghiệp vụ đã bắt đầu:** Client có thể không biết thao tác thành công hay chưa.
- **Retry sau refresh token:** access token mới không đảm bảo thao tác ghi nên được gửi lại tự động nếu thiếu idempotency contract.

### Test với idempotency key

```text
Given:
    Payment is authorized.
    First POST with Idempotency-Key K is processed,
    but HTTP response gets lost.

When:
    Client retries POST with SAME key K and same authorized actor.

Then:
    single refund ledger record
    single payment gateway instruction
    identical/canonical result returned according to API contract
    token/tenant/owner authorization still rechecked
```

**Không được coi idempotency key là bằng chứng authentication**. Cùng key nhưng token khác tenant hoặc actor không được phép cũng phải bị từ chối. Retry không được bypass Spring Security hay tenant-bound authorization.

## 30. Gateway/reverse proxy: kiểm thử trust boundary bằng E2E staging

Đường thực tế có thể là:

```mermaid
flowchart LR
    C["Browser/BFF Client"] -->|"HTTPS + Bearer"| G["Gateway"]
    G -->|"trusted route/mTLS"| RS["Spring Orders RS"]
    RS -->|"mTLS/HTTPS + RS credential"| AS["Authorization Server"]
    RS --> DB[("Orders DB")]
```

Local WireMock test ở mục 12 **không kiểm**:

- Gateway có strip/downgrade `Authorization` header không.
- `X-Forwarded-Host`/`X-Forwarded-Prefix` có bị Internet spoof và được backend tin không.
- AS hostname/certificate trust và NetworkPolicy có đúng không.
- Hệ thống terminate TLS ở hop nào; mTLS client certificate đến backend ra sao.
- Gateway retry POST/GET có nhân số introspection attempts không.
- CORS có expose `WWW-Authenticate` đúng origin khi browser cần không.
- Backend có nhận request trực tiếp, bypass Gateway không.

### Staging E2E negative test

```http
GET /api/orders/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer OPAQUE_ACTIVE_ACME
X-Verified-User: admin
X-Verified-Tenant: globex
```

**Kỳ vọng:** Gateway **xóa hoặc ghi đè** untrusted identity assertion headers, backend chỉ dùng principal/tenant đã được xác minh. Không cho test vượt quyền nhờ header do Client đặt.

### Không truy cập AS bằng token trong URL

Introspection phải dùng form POST theo RFC 7662, không đưa Bearer token vào URL query hoặc path để “dễ debug”. E2E log sanitizer cần chứng minh **URL access logs và metrics labels không chứa credential**.

## 31. Multi-tenant/multi-AS: không introspect token ở mọi issuer

Trong SaaS, một RS có thể có AS theo tenant:

```text
Acme route:
    /t/acme/orders/**
    -> AS Acme
    -> RS credential acme-orders-rs

Globex route:
    /t/globex/orders/**
    -> AS Globex
    -> RS credential globex-orders-rs
```

Opaque token **không bắt buộc có issuer đọc được**, nên chọn AS từ **trusted tenant/resource context**, không lấy URL trực tiếp từ `X-Issuer` hay thử mọi endpoints.

### Kiểm thử với hai WireMock AS servers

1. Stub AS Acme trả `active:true` cho token A, AS Globex trả `active:false` cho A.
2. Gửi token A vào Acme route; assert **chỉ Acme AS** nhận introspection.
3. Gửi A vào Globex route; assert AS Globex xử lý/token bị deny; không có fallback ngược sang Acme AS.
4. Cài một **trap AS** trả `active:true` cho mọi token; assert **zero outbound requests** tới trap host.
5. Kiểm `client-id`/`client-secret` của RS/tenant đúng trên từng AS.
6. Một AS trả HTTP 401 do secret sai: không thử AS khác và không cho request qua.
7. Cache/single-flight namespace theo `issuer, RS identity, tenant, audience, policy version` để không dùng kết quả AS A ở B.

### Rủi ro cần test ở tầng egress

Một API trả HTTP 401 **không đủ** chứng minh an toàn: token có thể đã được gửi nhầm sang AS của attacker rồi sau đó RS mới trả 401. Kiểm **WireMock request journal, outbound host allowlist, TLS và network egress**.

## 32. Sender-constrained token: DPoP/mTLS cần suite riêng

AS `active:true` không đảm bảo quyền khi token được ràng buộc với client key/certificate.

### DPoP (RFC 9449)

Với DPoP, test phải kiểm:

- HTTP request có `Authorization: DPoP ...` và signed `DPoP` proof khi profile yêu cầu.
- Chữ ký proof, public key thumbprint khớp `cnf.jkt` trong introspection metadata.
- `htm`/`htu` gắn đúng HTTP method/URL và đã canonicalize theo trust boundary.
- `ath` gắn với access token nhận được.
- `iat`/`jti`/nonce và replay cache ngăn dùng lại proof.
- Token active nhưng proof thiếu/sai ⇒ request bị từ chối.
- Cache introspection hit **không bỏ qua** proof validation từng request.

**Không mặc định Spring opaque-token configuration tự xác minh DPoP đầy đủ** nếu chưa tích hợp bộ lọc/protocol handler phù hợp và test. DPoP AS/client/RS implementation là phần mở rộng cần được kiểm theo RFC 9449/stack thực tế.

### mTLS-bound tokens (RFC 8705)

Test phải có client TLS certificate thực trên hop **OAuth Client→RS**, so thumbprint với `cnf["x5t#S256"]` và deny khi mismatch. **mTLS trên RS→AS introspection là kênh khác**: nó xác thực RS với AS, không chứng minh Client sở hữu khóa token-bound.

### Test spoof header chứng chỉ

```http
X-Client-Cert: attacker-supplied-certificate
```

Nếu backend tin header này từ Internet mà không có authenticated gateway assertion, đó là lỗi trust. Staging test phải gửi spoof header và chứng minh token-bound resource không được cấp quyền.

## 33. Database/Redis bằng Testcontainers: khi nào cần?

Local fixture `OrderRepository` in-memory phù hợp để test routing/auth flow, nhưng không chứng minh security isolation ở persistence layer.

### Thêm Testcontainers PostgreSQL khi cần

Kiểm:

1. Query thực luôn có **tenant predicate**; subject giống nhau ở hai tenants không cross-read.
2. UPDATE/DELETE có atomic conditions, không TOCTOU.
3. Transaction rollback khi `@PreAuthorize` từ chối trước mutation.
4. Async event/outbox không phát khi authentication/authorization fail.
5. Container cleanup, test data isolation và schema migration tương thích.

### Thêm Redis/Testcontainers khi có introspection cache

Kiểm:

1. Key có namespace/không lộ raw token; HMAC key được quản lý an toàn.
2. TTL positive không vượt `exp`/revoke SLA.
3. `Cache-Control: no-store` không bị cache bất chấp AS policy.
4. Cached `active:false` được phân biệt với AS HTTP 401/429/503.
5. Same token ở AS/tenant/RS khác nhau không cross-cache.
6. Redis down → fail closed hoặc introspect AS đúng budget; không dùng stale-positive vô hạn.
7. Scale nhiều RS nodes → revoke event/invalidation đúng propagation window.

**Không cần đưa Redis vào mọi test**. Dùng một suite contract/integration riêng cho caching và giữ E2E happy/deny path nhanh để chạy trong CI.

## 34. Expiration, nbf và thời gian trong E2E

Thời gian là nguồn test flakiness phổ biến:

```text
Access token exp: 2030-01-01T00:10:00Z
Client test starts: 2030-01-01T00:09:59.900Z
CI pauses: 500ms
Actual request reaches RS after exp
-> test sometimes 200, sometimes 401
```

### Ba nguyên tắc

1. Test hợp đồng/authorization thông thường dùng expiry **xa đủ để không flake**; không dùng token thật lifetime vài giây.
2. Test **exact boundary** dùng `Clock.fixed(...)` hoặc fake ticker, không `Thread.sleep()` rồi đoán.
3. Test **replication/revocation propagation** ở staging có elapsed-time tolerance và event tracing; không biến thành unit test deterministic giả.

### Ràng buộc `nbf`

`nbf` (*not before*) có thể được AS kiểm khi trả `active`. Nếu RS profile yêu cầu kiểm thêm metadata `nbf` ở local validator, test kiểu dữ liệu và boundary tương tự `exp`. Không dùng một phép so `exp` duy nhất để thay tất cả policy.

### Clock skew

NTP/host clock drift giữa AS/RS có thể tạo deny sai hoặc, nếu nới leeway tùy tiện, mở rộng quyền. Test drift theo hợp đồng **AS–RS**, không khuyến nghị mặc định chấp nhận token sau `exp` chỉ để giảm flaky tests.

## 35. Bảo mật dữ liệu test và logs

Test E2E thường bật DEBUG, HTTP logging và ghi WireMock request journal. Những công cụ này dễ vô tình lưu credential.

### Dữ liệu cần redaction

- `Authorization: Bearer <token>` ở Client→RS.
- `Authorization: Basic <RS client credentials>` ở RS→AS.
- `token=<opaque-token>` trong introspection POST form.
- Refresh token nếu suite chứa BFF/Client grant flow.
- `sub`, email, username, tenant membership và full principal attributes.
- `DPoP` proof/cert material nếu có khả năng liên kết/đánh cắp.

### Những assertions nên tự động hóa

```text
Given:
    Test token "OPAQUE_SECRET_TEST_SENTINEL"
    RS secret "RS_SECRET_TEST_SENTINEL"

When:
    E2E makes one valid and one rejected request

Then:
    No application log / trace / exported metrics
      contains either sentinel
    Error response does not contain either sentinel
    Test diagnostics redact WireMock request body before publishing artifacts
```

**Chỉ dùng sentinels giả**. WireMock request journal có thể cần raw test token để verify, nhưng test artifacts xuất ra CI không nên phát tán giá trị thật hoặc reuse production credentials. Có thể reset logs sau mỗi test và kiểm retention.

### Metrics đúng

```text
introspection_outcome_total{
  resource="orders",
  outcome="active|inactive|timeout|protocol_error"
}
resource_authorization_total{
  outcome="allowed|scope_denied|object_denied"
}
```

Không đưa `sub`/raw token/request ID (cardinality cao) vào metric labels. Khi AS trả `active:false`, metric nên là `inactive_unspecified` trừ khi có lý do đã được AS xác thực; đừng ghi tất cả thành expired.

## 36. Thiết kế pipeline CI cho integration và E2E tests

Không nên chạy toàn bộ staging IAM/TLS/chaos tests mỗi lần developer lưu file, nhưng các **security invariants** phải chạy đều trong CI.

| Suite | Trigger gợi ý | Nội dung | Fail criteria |
|---|---|---|---|
| **Unit security** | Mỗi PR. | Audience/tenant/issuer/clock validators; role mapping; ownership rules. | Accept sai context hoặc token hết hạn. |
| **MockMvc authorization** | Mỗi PR. | Routes/method-level scope/owner, 403/404 policy. | Authorization bypass. |
| **HTTP WireMock E2E slice** | Mỗi PR. | Boot random port; Bearer header; introspection Basic; 200/401/403; AS error. | Sai filter wiring, sai AS request hoặc fail-open. |
| **Database integration** | Mỗi PR khi data layer đổi; nightly toàn suite. | Tenant row predicate, outbox/transaction. | Cross-tenant read/write hoặc side effect trước auth. |
| **Cache integration** | Khi cache/policy đổi, nightly. | TTL, `exp`, revoke, `no-store`, Redis outage. | Revoked/expired token sống lại. |
| **Gateway/TLS staging E2E** | Trước deploy / release candidate. | HTTPS/mTLS, forwarded headers, issuer routing, AS credential rotation. | Sai trust boundary/egress. |
| **Chaos/load/recovery** | Nightly/weekly staging có quota. | AS 503/timeout, connection pools, retry storm, cache stampede. | Auth fail-open, SLO breach ngoài budget. |

### Tên test và chạy song song

`OpaqueTokenEndToEndIT` có thể phù hợp với convention `*IT` do Maven Failsafe hoặc Gradle test suite riêng chạy; **đặt tên file không tự động khiến mọi build system chạy nó**. Cần cấu hình test task/plugin thực tế. Tránh suite chạy song song cùng dùng **một WireMock static port/scenario** rồi `resetAll()` chồng nhau.

### Bộ dữ liệu CI

- **Token fixtures ngẫu nhiên nhưng ổn định** theo test, không dùng token thật.
- **AS credentials test riêng**, không reuse production secret.
- **Port random**, không hardcode gây collisions.
- **Isolated network**: fail nếu test vô tình gọi issuer production.
- **Timezone/Clock được kiểm soát** cho tests expiration.
- **Database transaction/reset** độc lập theo test.
- **Container cleanup** khi CI job bị hủy/timeout.
- **Log/artifacts redaction** trước khi upload build results.

### Kết quả kiểm thử phải đọc được

Mỗi failure nên in **safe test context**:

```text
test_case=AS_INACTIVE_RETURNS_401
resource=orders
expected_status=401
actual_status=503
as_requests_expected=1
as_requests_actual=1
as_outcome=inactive
trace_id=test-trace-7d1
```

Không in raw token, Basic authorization header hoặc toàn bộ principal metadata. Các trường trên là **log mẫu**, không phải cấu trúc bắt buộc Spring Boot.

## 37. Ma trận kiểm thử integration end-to-end cho Spring Security

Những trường hợp dưới đây phân loại theo tầng. Một số kiểm được trong **HTTP WireMock slice**, một số cần **Testcontainers** hoặc **staging E2E**. Không nên tuyên bố một test đã bao phủ mTLS/Gateway chỉ vì nó khởi động `SpringBootTest`.

### Nhóm A — Bearer HTTP, AS response và Spring authentication

| ID | Scenario | Phạm vi ưu tiên | Kỳ vọng |
|---|---|---|---|
| **S01** | GET thiếu Bearer token. | HTTP WireMock slice. | 401 Bearer challenge, 0 AS calls. |
| **S02** | Bearer active đúng scope/aud/tenant/owner. | HTTP WireMock slice. | 200, 1 AS call, đúng payload. |
| **S03** | Bearer `active:false`. | HTTP WireMock slice. | 401 invalid_token, 1 AS call, không principal. |
| **S04** | Bearer token có ký tự đặc biệt cần form URL encoding. | HTTP adapter. | AS nhận đúng decoded token value, không query leak. |
| **S05** | Header `Authorization` sai format. | HTTP WireMock slice. | Deny và không introspect token theo cách không an toàn. |
| **S06** | Client gửi hai cách truyền token cùng request. | HTTP/Gateway. | Không chấp nhận trái Bearer policy. |
| **S07** | AS HTTP 200 `active:true` đúng schema. | HTTP adapter. | Principal chỉ từ verified response. |
| **S08** | AS HTTP 200 `active:false`. | HTTP adapter. | Không retry false theo mặc định; không cấp quyền. |
| **S09** | AS HTTP 200 thiếu field `active`. | HTTP adapter. | Protocol error, không authenticated. |
| **S10** | AS trả `"active":"true"` dạng string. | HTTP adapter. | Không coi string là Boolean active. |
| **S11** | AS HTTP 200 body không phải JSON. | HTTP adapter. | Fail closed, classification rõ. |
| **S12** | AS trả `active:true` nhưng `scope` thiếu. | HTTP/authorization. | 403 khi route cần orders:read. |
| **S13** | AS trả scope string space-delimited. | HTTP/authorization. | Mapping `SCOPE_orders:read` đúng. |
| **S14** | AS `client_id` là OAuth Client khác RS credential. | HTTP adapter. | Không nhầm hai identities. |
| **S15** | AS trả metadata PII không cần thiết. | Contract/privacy. | Không trả/log PII qua API. |
| **S16** | AS HTTP 401 do RS secret sai. | HTTP WireMock slice. | Fail closed; không nói chắc Client expired. |
| **S17** | AS HTTP 403 do RS không đủ quyền introspection. | HTTP adapter. | Fail closed; không tự đổi secret qua RS khác. |
| **S18** | AS HTTP 429/503. | HTTP adapter. | Bounded policy, fail closed khi không có verified result. |
| **S19** | AS timeout/read reset. | HTTP adapter. | Deadline/cancellation; không principal. |
| **S20** | AS trả redirect tới host ngoài allowlist. | HTTP adapter. | Không gửi token/RS secret tới host lạ. |

### Nhóm B — Audience, issuer, scope, tenant và object authorization

| ID | Scenario | Phạm vi ưu tiên | Kỳ vọng |
|---|---|---|---|
| **S21** | Active token aud Orders → Orders route. | HTTP slice. | Có thể 200 nếu policy khác đạt. |
| **S22** | Active token aud Payments → Orders route. | HTTP slice. | 401/deny, không cho Orders đọc. |
| **S23** | `aud=api://orders-admin`. | Unit + HTTP slice. | Không match substring với `api://orders`. |
| **S24** | `aud` bị thiếu khi profile bắt buộc. | HTTP slice. | Fail closed. |
| **S25** | `aud` là String hoặc List. | Unit + HTTP slice. | Xử lý đúng schema/contract. |
| **S26** | Active token issuer khác expected. | HTTP slice. | Deny, không token fishing. |
| **S27** | Issuer gần giống prefix với expected. | Unit. | Exact comparison, không startsWith. |
| **S28** | `iss` thiếu khi app profile bắt buộc. | HTTP slice. | Fail closed theo hợp đồng. |
| **S29** | Tenant Acme token đọc order Globex. | HTTP+DB. | Không rò dữ liệu xuyên tenant. |
| **S30** | Hai tenants có cùng `sub=user-17`. | HTTP+DB. | Actor identity namespaced, không cross-owner. |
| **S31** | Active token đủ scope nhưng order thuộc user khác. | HTTP slice. | 403/404 theo policy. |
| **S32** | Active token thiếu `orders:read`. | HTTP slice. | 403, không refresh/AS retry để tìm scope. |
| **S33** | `@PreAuthorize` không bật/self-invocation. | Spring integration. | Test phải bắt method-security bypass. |
| **S34** | Public/unknown route bị catch-all permitAll. | HTTP slice. | Test bắt route bị public ngoài ý muốn. |
| **S35** | Nhiều `SecurityFilterChain` match nhầm route. | Spring integration. | Đúng chain và `OpaqueTokenIntrospector` per RS. |
| **S36** | Token M2M không có end-user `sub`. | Domain policy. | Service principal rule hoặc deny user-owned endpoint. |
| **S37** | Wrong owner/tenant nhưng DB đã UPDATE. | HTTP+DB. | Fail test dù HTTP trả 403. |
| **S38** | User đúng quyền nhưng response lộ metadata PII. | Contract/privacy. | Schema response chỉ trả field được phép. |

### Nhóm C — Time, caching, revoke và concurrency

| ID | Scenario | Phạm vi ưu tiên | Kỳ vọng |
|---|---|---|---|
| **S39** | Token `exp` trong quá khứ nhưng AS trả active. | Unit + HTTP slice. | Reject theo app profile. |
| **S40** | `now=exp`. | Unit fake Clock. | Expired nếu policy không leeway. |
| **S41** | `exp` thiếu/sai kiểu. | HTTP adapter. | Không invent expiry; fail theo contract. |
| **S42** | `nbf` trong tương lai. | Unit/contract. | Không nhận token sớm theo AS/RS policy. |
| **S43** | Active rồi AS đổi inactive, không cache. | HTTP slice. | Request sau bị 401. |
| **S44** | Active rồi revoke trong positive-cache TTL. | Cache integration. | Revoke→deny không vượt freshness SLA. |
| **S45** | Cache hit sau `exp`. | Cache integration. | Không resurrect expired token. |
| **S46** | AS `no-store`. | Cache integration. | Không lưu response/derived metadata. |
| **S47** | Timeout được ghi negative cache. | Cache integration. | Test fail; dependency != inactive. |
| **S48** | Negative cache stale do issuance replica lag. | Cache integration. | TTL ngắn/zero theo contract; không false-deny dài. |
| **S49** | 100 đồng thời cùng token. | Concurrency. | Single-flight nếu bật, bounds trên AS calls. |
| **S50** | Cache key thiếu issuer/RS/audience/tenant. | Cache integration. | Bắt cache cross-trust contamination. |
| **S51** | Inactive mới bị old active response ghi đè. | Race test. | Không hồi sinh revoked token. |
| **S52** | AS circuit OPEN, cache expired. | Fault injection. | Fail closed. |
| **S53** | AS 503 tăng và HTTP retrier nhân attempts vô hạn. | Fault injection. | Bounded attempts/deadline, backpressure. |
| **S54** | AS 401 bị chuyển thành `invalid_token` và cache stale. | Error semantics. | Phân biệt AS caller auth/config failure. |

### Nhóm D — Gateway, sender proof, side effects và privacy

| ID | Scenario | Phạm vi ưu tiên | Kỳ vọng |
|---|---|---|---|
| **S55** | Gateway strip `Authorization` ngoài ý muốn. | Staging E2E. | 401/diagnostic, không fail open. |
| **S56** | Caller tự đặt `X-Verified-Tenant`. | Staging E2E. | Gateway strip/overwrite, backend không tin. |
| **S57** | Caller tự đặt `X-Client-Cert`. | Staging mTLS. | Không thành verified client certificate. |
| **S58** | Bearer active nhưng DPoP proof thiếu/sai. | DPoP suite. | Deny, không downgrade. |
| **S59** | mTLS-bound token dùng cert khác `cnf`. | mTLS suite. | Deny. |
| **S60** | Token có aud Gateway nhưng không có aud backend. | Staging/authorization. | Không suy mặc định hợp lệ downstream. |
| **S61** | Token Acme gửi nhầm AS Globex. | Multi-AS HTTP test. | Bắt wrong egress kể cả API cuối trả 401. |
| **S62** | POST refund invalid token. | HTTP+DB/outbox. | Zero ledger/event/gateway side effect. |
| **S63** | POST refund 403 nhưng đã tạo outbox event. | HTTP+DB/outbox. | Security test fail. |
| **S64** | Retry POST sau ambiguous timeout không idempotency. | Client/Gateway E2E. | Không tự double refund. |
| **S65** | Client nhận 401 Bearer invalid_token. | BFF/Client E2E. | Refresh có điều kiện, token mới, bounded retry. |
| **S66** | Client nhận 403 insufficient_scope. | Client E2E. | Không refresh/loop vô ích. |
| **S67** | 20 requests cùng refresh rotating token. | BFF concurrency. | Single-flight/atomic update per session. |
| **S68** | `WWW-Authenticate` bị Gateway strip. | Staging E2E. | Giữ challenge theo API contract. |
| **S69** | CORS không expose header khi browser cần. | Browser E2E. | Correct allowed origin/expose, không wildcard bừa. |
| **S70** | Logs/traces chứa raw token/RS secret. | Privacy test. | Redaction, không upload artifacts nhạy cảm. |
| **S71** | Client đưa access token trong query/history. | HTTP/privacy. | API từ chối hoặc contract cấm, không leak. |
| **S72** | Gateway timeout 504 rồi retry gây duplicate mutation. | Staging E2E. | Idempotency và chain deadline. |

### Bộ smoke bắt buộc để chặn release

Ưu tiên **S01–S03, S07–S10, S12–S13, S16, S18–S19, S22, S26, S29–S32, S39, S43, S45–S47, S55–S56, S61–S64 và S70**. Những test này tập trung vào **fail-open, cross-tenant/cross-audience, sai AS, cache stale, lộ credential và side effects trái quyền**.

Không có một “pass count” nào thay thế threat model. Chọn tests theo flows và risk của sản phẩm; ma trận là khung tham khảo có thể cập nhật khi topology/AS profile thay đổi.

## 38. Runbook khi E2E Spring Security test thất bại

Một test `active:true` mong HTTP 200 nhưng nhận 401/403/500 không nên được “sửa” ngay bằng `permitAll`. Hãy xác định **failure xảy ra ở tầng nào**:

```text
Client request sent with Bearer header?
    |
    +-- NO -> 401 before AS; test HTTP client/header setup.
    |
    +-- YES -> Did correct SecurityFilterChain match?
                    |
                    +-- NO -> matcher/order/wiring issue.
                    |
                    +-- YES -> Did WireMock see POST /introspect?
                                   |
                                   +-- NO -> wrong URI/bean/cache/filter bypass.
                                   |
                                   +-- YES -> Correct Basic credential/form?
                                                 |
                                                 +-- NO -> RS credentials/encoding.
                                                 |
                                                 +-- YES -> active/claims shape?
                                                              |
                                                              +-- INVALID -> AS schema/validator.
                                                              |
                                                              +-- VALID -> aud/scope/tenant/owner?
                                                                             |
                                                                             +-- DENIED -> policy.
                                                                             |
                                                                             +-- ALLOWED -> Controller/DB.
```

### Trường hợp 1: WireMock nhận 0 requests

Kiểm:

- Request có `Authorization: Bearer` không?
- Có `SecurityFilterChain` match URL thực không? `@Order` đúng không?
- `OpaqueTokenIntrospector` bean nào đang được inject?
- URI `@DynamicPropertySource` đã được bind trước khi Spring context tạo bean chưa?
- Test đang dùng `opaqueToken()`/`@WithMockUser` thay vì gửi Bearer thật?
- Có cache hit đúng policy nên không cần AS call không?
- Một auto-config khác đã thay custom introspector?

**Không thêm tùy tiện `SecurityContextHolder.setAuthentication(...)` để làm test 200**: thao tác đó bypass chính đường đang cần kiểm.

### Trường hợp 2: WireMock nhận request nhưng AS stub không match

Kiểm:

- Path/method `POST /introspect` có khác `/oauth2/introspect` không?
- Form body có được URL-encode đúng, token chứa special characters không?
- `Authorization: Basic` có đúng RS credentials test không?
- `Content-Type` có kèm charset nhưng stub match quá cứng không?
- AS fake trả JSON có `active` Boolean và `Content-Type: application/json` không?
- Stub bị `resetAll()` bởi test khác chạy song song không?
- Static WireMock server đã stop do test context caching/parallel lifecycle chưa?

Tránh in toàn bộ request journal vào CI output; nó có thể chứa fake sentinels và, trong môi trường sai cấu hình, có thể chứa secret thật. Chỉ in **redacted request path, method, header presence và body field names**.

### Trường hợp 3: AS active nhưng HTTP 401

Kiểm:

- `iss`, `tenant_id`, `aud`, `exp` đúng profile bắt buộc?
- Spring adapter chuẩn hóa `iss` thành `String`, `URI` hay `URL`?
- `exp` chuyển thành `Instant` hay `Number`, code có cast sai không?
- Test fixture `exp` đã ở quá khứ chưa?
- AS trả `active:true` nhưng một validator khác ném `BadOpaqueTokenException`?
- Có multi-tenant manager chọn nhầm AS/tenant profile không?

**Không tắt issuer/audience/tenant check để làm bài test xanh**. Sửa fixture/adapter theo metadata contract đã được duyệt.

### Trường hợp 4: AS active, đúng scope nhưng HTTP 403

Kiểm:

- Scope `orders:read` có được map thành `SCOPE_orders:read` đúng không?
- Có HTTP rule riêng bắt route với `ROLE_*` khác không?
- `@PreAuthorize` có bật và thực sự đọc đúng `#id`?
- `OrderPolicy` kiểm đúng `sub` và `tenant_id` không?
- Order fixture thuộc user/tenant nào?
- CSRF/session rule có ảnh hưởng HTTP method cụ thể không?
- Có response từ access denied handler trước Controller không?

Đối với object-denied, **403 có thể là kết quả đúng**, không phải lỗi authentication. E2E assertions phải căn cứ acceptance criteria, không ép mọi active token thành 200.

### Trường hợp 5: AS outage làm API trả 401 như token expired

Kiểm exception taxonomy giữa HTTP client/Introspector/AuthenticationProvider/EntryPoint. **AS HTTP 401** có thể là RS credential sai; **AS timeout/503** không chứng minh token inactive. Nếu API contract yêu cầu 503 cho dependency failure, viết custom filter-level handler và test; **không trả principal thành công** để tránh 401.

### Trường hợp 6: Test chạy local pass nhưng CI flaky

- Port cố định bị va chạm hoặc WireMock state shared.
- Test order phụ thuộc `@BeforeEach` reset không đúng/parallel execution.
- Token `exp` gần thời gian hiện tại.
- Network timeout không bounded; CI chậm hơn local.
- `Thread.sleep` thay cho fake clock hoặc condition synchronization.
- DB container chưa ready hoặc bị ảnh hưởng bởi test khác.
- Context cache dùng lại AS instance đã stop.
- CORS/Gateway staging routes thay đổi khi suite chạy.

**Không “sửa” flakiness bằng retry toàn bộ integration test vô hạn**: có thể che race hoặc mất isolation. Phân loại root cause, cô lập fixtures và dùng deterministic time.

## 39. Những anti-pattern làm E2E security test giả an toàn

| Anti-pattern | Vấn đề | Cách sửa |
|---|---|---|
| `@WithMockUser` dùng làm toàn bộ “opaque E2E”. | Không đi qua HTTP introspection. | Dùng real Bearer header + WireMock AS + random-port app. |
| `opaqueToken()` MockMvc rồi assert AS credential. | Helper thường bypass AS. | Test filter/provider/HTTP adapter thật riêng. |
| Stub `OpaqueTokenIntrospector` luôn trả principal. | Token invalid/AS outage không được kiểm. | Thử active:false, AS HTTP errors và schema sai. |
| Spring filter chain test bị `permitAll` để giảm setup. | Không còn xác thực/authorization thực. | Giữ security config giống production. |
| Test chỉ assert 200 cho active token. | Bỏ qua quyền scope/audience/owner. | Thêm negative tests đúng policy. |
| AS `active:true` được coi là quyền truy cập mọi API. | Confused deputy, token audience bypass. | Exact aud/issuer/tenant + object ownership. |
| Một AS fake dùng cùng client secret cho mọi RS. | Không bắt wrong introspection identity. | Per-RS credential/allowlist test. |
| Introspection token truyền qua URL query. | Rò qua logs/history/referrer. | Form POST + Authorization header đúng chiều. |
| Stub không kiểm Basic header. | Test vẫn pass dù RS credentials sai. | WireMock request matching/verifying. |
| Test 401 cuối cùng nhưng không kiểm outbound AS host. | Token có thể đã bị gửi sang AS attacker. | Verify host/port/requests, network egress policy. |
| AS timeout được stub thành `{"active":false}`. | Che lỗi hạ tầng như token invalid. | Dùng real timeout/503 injection. |
| AS error khiến code trả principal mặc định. | **Fail-open authentication**. | Assert 0 business effects và no authenticated principal. |
| Negative cache mọi `BadOpaqueTokenException`. | Sai aud/timeout thành AS inactive, false denial. | Cache strict `active:false` theo AS contract. |
| Positive cache dùng `expireAfterAccess` không giới hạn. | Token có thể sống quá `exp`/revocation. | Absolute TTL/freshness, invalidation. |
| Hardcode `exp=now+1s` trong CI test phổ thông. | Test flaky khi host chậm. | Fake Clock/boundary suite riêng. |
| Dựa vào `Thread.sleep` để test revoke/cache. | Chậm/flaky, race không tái lập. | Fake ticker/controlled scenario. |
| E2E test HTTP GET rồi kết luận writes an toàn. | Không kiểm mutation side effects. | POST/UPDATE + DB/outbox assertions. |
| 403 trả sau khi business event đã phát. | Status đúng nhưng đã gây tác hại. | Assert zero side effects và auth-first ordering. |
| Chỉ mock payment gateway, không kiểm DB/outbox. | DB mutation có thể vẫn xảy ra. | DB/testcontainers assertions và outbox checks. |
| Một `SecurityFilterChain` đầu match mọi route. | Chain sau không chạy, wrong RS introspector. | `@Order`/`securityMatcher` E2E route matrix. |
| Để app thật gọi AS production trong CI. | Lộ secrets, tải không chủ đích. | Isolated AS fake/test realm + egress deny. |
| Tin `X-Verified-User` từ Client. | Identity spoofing. | Gateway sanitization/mTLS/trusted assertions. |
| mTLS RS→AS được coi là Client→RS proof. | Không kiểm sender-bound token. | Test hai TLS hops riêng. |
| DPoP proof không được kiểm khi cache hit. | Proof replay. | Per-request DPoP validation. |
| Token string/AS secret in CI logs. | Credential exposure. | Fake sentinels + redaction + artifact controls. |
| Gọi WireMock test là full IAM production E2E. | Sai phạm vi evidence. | Ghi rõ HTTP slice vs staging full E2E. |

## 40. Checklist triển khai và câu hỏi ôn tập

Trước khi chốt E2E suite cho Spring Security opaque token:

1. **Xác định test boundary**: HTTP app real server, AS WireMock, DB/Redis fixture hay staging full stack; không gộp tùy tiện.
2. **Gửi real `Authorization: Bearer`**, không chỉ tạo sẵn `SecurityContext` trong suite cần kiểm introspection.
3. **Khởi động Spring Boot trên random port** để test thực HTTP/filter routing.
4. **AS WireMock dynamic port** cấu hình bằng `@DynamicPropertySource` vào đúng bean/property.
5. **Xác minh `POST /introspect`** với form token, `Content-Type` và credential RS đúng; không gửi raw token trong URL.
6. **Kiểm 200 active** chỉ khi issuer/audience/tenant/scope/exp và object ownership đều đạt.
7. **Kiểm `active:false` → 401 Bearer invalid_token** và không tạo authenticated principal.
8. **Kiểm thiếu Bearer → 401** với 0 outbound calls tới AS.
9. **Kiểm thiếu scope → 403**, không biến thành invalid token hoặc refresh request vô hạn.
10. **Kiểm sai audience/issuer/tenant**, kể cả AS `active:true` và field metadata thiếu/sai kiểu.
11. **Kiểm object ownership/tenant** ở method/database; không chỉ HTTP route scope.
12. **Kiểm AS 401/403/429/503/timeout**, fail closed, phân biệt RS credential error với Client token inactive.
13. **Kiểm JSON `active` Boolean nghiêm ngặt**, không parse `"true"` string thành valid.
14. **Kiểm clock boundary** với injected `Clock` và profile metadata `exp/nbf`.
15. **Kiểm cache TTL/no-store/revocation**, không dùng stale active hoặc negative cache từ timeout.
16. **Kiểm concurrency/single-flight/retry** nếu ứng dụng bật; bounded attempts và deadlines.
17. **Kiểm multi-RS/multi-AS egress**: đúng issuer/client secret, 0 calls tới AS không được phép.
18. **Kiểm Gateway headers và TLS** ở staging, không coi WireMock HTTP loopback là bằng chứng mTLS production.
19. **Kiểm DPoP/mTLS sender proof** theo profile; introspection active không thay proof validation.
20. **Kiểm POST side effects**: zero DB/outbox/downstream commands khi auth/authorization fail.
21. **Kiểm Client/BFF refresh** tách với RS introspection; xử lý `invalid_grant`, refresh rotation và idempotency.
22. **Kiểm HTTP response body/challenge/privacy**, không log raw token, RS secret hay full PII.
23. **Chạy security-critical tests trong CI**, staging E2E trước release; version/port/clock/stub state độc lập để tránh flaky.
24. **Ghi nhận giới hạn chưa kiểm**: real AS production configuration, network egress, secret rotation, replica lag, auth SLO, browser CORS.

### Câu hỏi ôn tập

**1. Vì sao một test `mockMvc.perform(...with(opaqueToken()))` không đủ gọi là E2E introspection?**  
Vì helper thường dựng authentication đã xác minh mà **không gửi POST tới AS**. Nó test authorization của app tốt, nhưng không kiểm URI, RS credential, schema, timeout hay `active:false`.

**2. Test HTTP 200 của RS có chứng minh token đã được xác thực không?**  
Chưa đủ. Cần verify **WireMock thực sự nhận POST introspection đúng credential**, token đúng context, policy đúng và controller chỉ trả dữ liệu được phép.

**3. AS trả `{"active":false}`, Spring Resource Server nên xử lý thế nào?**  
Từ chối credential, thường **401 Bearer `invalid_token`**. Không suy chắc “token hết hạn” vì có thể revoked/unknown hoặc introspection caller không được phép xem.

**4. Token `active:true` có `aud=api://payments` được phép GET Orders không?**  
Không. `active:true` là điều kiện cần nhưng không đủ; Resource Server phải kiểm exact audience theo contract và từ chối nếu sai.

**5. Cùng `sub=user-17` ở Acme và Globex có quyền cùng một order không?**  
Không. Subject cần namespace issuer/tenant; quyền dữ liệu dựa trên **verified tenant + owner** và policy cụ thể, không chỉ `sub`.

**6. AS HTTP 401 trong introspection có chứng minh user access token invalid không?**  
Không. Nó có thể là **RS Basic credential sai**. E2E phải fail closed và phân loại config/dependency error, không trộn với `active:false`.

**7. Nếu WireMock không nhận request, lỗi nằm ở đâu?**  
Có thể Bearer header thiếu, filter chain không match, custom introspector không được inject, test dùng mock auth, URI bind sai hoặc cache hit. Không vội sửa stub bằng cách `permitAll`.

**8. Vì sao cần test database và outbox cho request 403?**  
Vì HTTP status có thể đúng nhưng nghiệp vụ đã ghi dữ liệu hoặc phát event trước authorization. Test phải chứng minh **không có side effects**.

**9. Làm thế nào test chính xác `now=exp`?**  
Dùng `Clock.fixed(...)`/fake ticker trong validator hoặc cache; không dựa vào system clock và `Thread.sleep` gần boundary.

**10. Test WireMock local có chứng minh Gateway mTLS an toàn không?**  
Không. Cần staging E2E với TLS/cert/trust boundaries và spoofed header tests. Local HTTP fake AS chỉ kiểm application HTTP integration.

**11. Token active nhưng DPoP proof sai có được cấp quyền không?**  
Không nếu sender-constrained profile yêu cầu. Token phải active **và** proof/key binding hợp lệ trên request hiện tại.

**12. Tại sao test phải verify AS outbound request count?**  
Vì token có thể bị gửi nhiều lần hoặc tới sai issuer dù response cuối cùng là 401. Test cần phát hiện token exfiltration, retry storms và wrong-AS routing.

**13. Nếu AS bị revoke token sau khi RS đã cache active thì sao?**  
Kết quả còn phụ thuộc cache freshness contract. Test phải đo **revoke→deny không vượt SLA**, không khẳng định tức thời khi vẫn có positive cache.

**14. Một bộ test E2E tốt cần những loại assertions nào?**  
Ít nhất: HTTP status và `WWW-Authenticate`, AS URI/request body/credential/call count, principal/authority/audience/tenant, dữ liệu trả về, cache/clock, và **không có side effects** khi deny.

**Ghi nhớ cốt lõi:** **Integration end-to-end test của Spring Security opaque token phải đi xuyên đường xác thực thật**, không chỉ gắn `Authentication` giả: **HTTP Bearer → filter chain → introspection HTTP tới AS → kiểm active/audience/issuer/tenant/exp → scope và object-level authorization → Controller/DB → HTTP response**. Kiểm thử phải chứng minh cả hai phía: request hợp lệ được phép **đúng phạm vi**, còn token inactive, sai audience, thiếu scope, sai owner hoặc AS lỗi **không bao giờ được cấp quyền**. Kết hợp HTTP WireMock slice, persistence/cache integration và staging E2E, đồng thời quan sát **AS calls, credentials, deadlines, cache và side effects**, sẽ phát hiện các lỗi mà unit tests thuần túy không thể nhìn thấy.

### Tài liệu tham khảo

- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)
- [Spring Security — OAuth 2.0 Resource Server Opaque Tokens (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Security — SecurityFilterChain Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security — MockMvc OAuth2 Test Support](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Security API — OpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html)
- [Spring Security API — SpringOpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html)
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
- [Spring Framework — DynamicPropertySource](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-dynamicpropertysource.html)
- [WireMock — Stubbing and Verifying](https://wiremock.org/docs/stubbing/)
- [WireMock — Simulating Faults](https://wiremock.org/docs/simulating-faults/)
- [Testcontainers — Java](https://java.testcontainers.org/)





