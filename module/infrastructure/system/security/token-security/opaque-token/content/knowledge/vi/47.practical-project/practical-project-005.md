# Cấu hình Resource Server sử dụng opaque access token

Bài thực hành này xây dựng một **Spring Boot Resource Server** nhận Bearer opaque access token, gọi Authorization Server (AS) qua introspection, kiểm tra audience, ánh xạ scope thành authorities và bảo vệ API theo quyền tối thiểu. Kết quả là một cấu hình có thể dùng làm nền cho service thật, kèm test xác minh cả authentication lẫn authorization.

Một Resource Server không cần giải mã opaque token. Nó cần biết AS nào đáng tin, introspection endpoint nào được phép gọi, cách xác thực chính nó với AS, resource/audience nào token phải hướng tới, scope nào được yêu cầu cho từng endpoint và phải xử lý thế nào khi AS không trả được kết quả đáng tin cậy.

Bài **“Cấu hình resource server”** thuộc chương **Dự án thực hành** của mô-đun **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Phạm vi gồm kiến trúc request, AS introspection contract, cấu trúc project, dependency/configuration, SecurityFilterChain, audience validation, scope mapping, controller, test strategy, deployment, observability và troubleshooting.

## 1. Mục tiêu và kiến trúc

### 1.1. Kết quả cần đạt

Sau bài thực hành, một API Orders cần:

- Nhận access token qua Authorization: Bearer.
- Từ chối request thiếu token.
- Gửi token tới đúng introspection endpoint qua TLS.
- Authenticate Resource Server với AS bằng credential riêng.
- Chỉ chấp nhận token có active là Boolean true.
- Xác minh token dành cho Orders API qua audience metadata hoặc resource-specific introspection contract đã được xác nhận.
- Ánh xạ scope thành authorities như SCOPE_orders.read.
- Phân quyền theo HTTP method/route.
- Giữ kiểm tra tenant, ownership và business rules ở domain layer.
- Fail closed khi không thể xác minh token.
- Có test phân biệt mock authentication với real introspection integration.

### 1.2. Thành phần

| Thành phần | Trách nhiệm |
| --- | --- |
| OAuth client | Xin access token từ AS và gửi token tới API |
| Authorization Server | Phát hành, quản lý, revoke token và cung cấp introspection |
| Orders Resource Server | Introspect token, xác minh audience/scope và bảo vệ endpoint |
| Orders domain service | Kiểm tra tenant, ownership và business policy |
| Secret manager | Cung cấp AS client credential cho RS |
| Metrics/logging | Theo dõi introspection, authentication và authorization |

### 1.3. Luồng request

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    participant DB as Orders Domain

    C->>RS: GET /api/orders (Bearer opaque token)
    RS->>AS: POST /introspect (token + RS authentication)
    AS-->>RS: active, aud, scope, sub, exp
    Note over RS: Validate active, audience and expiry contract
    RS->>RS: Map scope to SCOPE_orders.read
    RS->>RS: Authorize route
    RS->>DB: Check tenant and object permissions
    DB-->>RS: Authorized result
    RS-->>C: 200 response
~~~

Nếu introspection trả active=false, audience sai hoặc metadata bắt buộc bị thiếu/sai schema, request bị từ chối trước khi controller chạy. Nếu token hợp lệ cho Orders nhưng thiếu orders.read, đây là authorization failure và thường trả 403.

### 1.4. Phân biệt hai lớp credential

Có hai loại credential trong luồng:

- **Access token của client:** được gửi tới Orders API.
- **Introspection client credential của RS:** được gửi tới AS để RS được phép gọi protected introspection endpoint.

Không dùng access token của end user làm client secret của RS. Không đưa introspection client secret vào ứng dụng browser/mobile.

## 2. Chốt contract với Authorization Server

Trước khi cấu hình Spring, thống nhất contract giữa AS và RS. Spring không thể tự suy đoán metadata hoặc semantics riêng của tổ chức.

### 2.1. Introspection request

RFC 7662 định nghĩa request form-encoded với tham số token. Ví dụ schematic:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.internal
Authorization: Basic <RESOURCE_SERVER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=synthetic_opaque_access_token&token_type_hint=access_token
~~~

AS phải bảo vệ endpoint này và chỉ cho phép caller được cấp quyền introspect. Kết nối phải dùng TLS và certificate validation bình thường.

### 2.2. Introspection response mẫu

~~~json
{
  "active": true,
  "sub": "user-42",
  "client_id": "orders-web",
  "scope": "orders.read orders.write",
  "aud": "https://api.example.internal/orders",
  "iss": "https://auth.example.internal",
  "exp": 1893456000
}
~~~

Đây là response minh họa. Trong RFC 7662, nhiều metadata fields như sub, client_id, scope, aud, iss và exp là optional. AS–RS contract phải nói rõ field nào luôn có, kiểu dữ liệu, semantics, issuer/resource binding và behavior khi thiếu field.

### 2.3. Contract tối thiểu cần xác nhận

| Field/behavior | Cần thống nhất |
| --- | --- |
| active | Bắt buộc, Boolean; inactive token không tạo principal |
| sub | Có bắt buộc không; namespace và tính ổn định |
| client_id | Có trả cho user/delegated/client credentials không |
| scope | String phân tách bằng space hay representation khác |
| aud | String hay array; expected resource identifier; multi-audience policy |
| exp | Có trả không; Unix timestamp seconds hay contract khác |
| iss | Có trả không; issuer alias/trust configuration |
| Sender binding | Metadata DPoP/mTLS nếu dùng |
| Error behavior | Caller unauthorized, rate limit, timeout, malformed response |
| Revocation | Khi revoke, introspection active=false trong thời hạn nào |
| Availability | SLA, rate limit, timeout và capacity |

### 2.4. active=true chưa đủ để cho phép request

RS cần kiểm tra resource binding. Nếu response có aud, so sánh exact với audience đã cấu hình cho service. Nếu AS không trả aud, chỉ chấp nhận khi có **resource-specific introspection contract** chứng minh AS xác thực caller/resource context và không trả active=true cho token của resource khác. Không mặc định mọi AS có behavior này.

### 2.5. Token inactive khác AS unavailable

- active=false: AS đã trả một quyết định hợp lệ rằng token inactive.
- Timeout, DNS, TLS, 429, 5xx: RS không có token decision đáng tin cậy.
- AS caller 401/403: lỗi cấu hình hoặc quyền của chính Resource Server.
- Malformed JSON/thiếu active: protocol/contract failure.

Không cache timeout thành active=false, không tạo principal từ response thiếu active và không fail open khi AS lỗi.

## 3. Tạo project Spring Boot

### 3.1. Baseline kỹ thuật

Ví dụ hướng tới:

- Java 17 trở lên.
- Spring Boot 3.x.
- Spring Security 6.x.
- Servlet stack với Spring MVC.
- Maven.
- Một AS test environment có introspection endpoint.

Đối chiếu API cụ thể với minor version đang dùng. Một số lớp introspector có thể thay đổi hoặc được thay thế giữa các phiên bản Spring Security.

### 3.2. Cấu trúc thư mục

~~~text
orders-resource-server/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/com/example/orders/
│   │   │   ├── OrdersApplication.java
│   │   │   ├── security/
│   │   │   │   ├── ResourceServerSecurity.java
│   │   │   │   ├── IntrospectionConfiguration.java
│   │   │   │   └── AudienceCheckingOpaqueTokenIntrospector.java
│   │   │   ├── api/
│   │   │   │   └── OrderController.java
│   │   │   └── domain/
│   │   │       └── OrderAuthorizationService.java
│   │   └── resources/
│   │       └── application.yml
│   └── test/
│       └── java/com/example/orders/
│           ├── ResourceServerAuthorizationTest.java
│           └── AudienceIntrospectorTest.java
└── README.md
~~~

Tên package chỉ là ví dụ. Tách security adapter khỏi domain logic để test và thay đổi AS integration dễ hơn.

### 3.3. Maven dependencies

~~~xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>${SPRING_BOOT_VERSION}</version>
    <relativePath/>
</parent>

<properties>
    <java.version>17</java.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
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

Dùng Spring Boot dependency management để đồng bộ Spring Security artifacts. Không pin một version Spring Security khác biệt tùy tiện với Boot BOM.

## 4. Cấu hình application.yml

### 4.1. Externalize introspection settings

~~~yaml
server:
  port: 8080

spring:
  application:
    name: orders-resource-server
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH_INTROSPECTION_URI}
          client-id: ${OAUTH_RS_CLIENT_ID}
          client-secret: ${OAUTH_RS_CLIENT_SECRET}

security:
  oauth2:
    resource:
      expected-audience: ${ORDERS_EXPECTED_AUDIENCE}
      allow-additional-audiences: false
~~~

Các placeholder phải được cung cấp trong runtime environment hoặc secret manager. Không ghi credential thật vào file YAML, Docker image, Git hoặc sample logs.

### 4.2. Ví dụ local environment

~~~text
OAUTH_INTROSPECTION_URI=https://auth.test.example/oauth2/introspect
OAUTH_RS_CLIENT_ID=orders-resource-server
OAUTH_RS_CLIENT_SECRET=<injected-test-secret>
ORDERS_EXPECTED_AUDIENCE=https://api.test.example/orders
~~~

Các giá trị trên là cấu hình giả định. Dùng endpoint và credentials do AS owner cấp cho environment tương ứng.

### 4.3. Không để client quyết định expected audience

ORDERS_EXPECTED_AUDIENCE là cấu hình tin cậy của deployment. Không lấy expected audience từ:

- Host header.
- X-Forwarded-Host hoặc Forwarded mà không có trusted-proxy design.
- Query parameter.
- Request body.
- Client-supplied tenant header.
- Giá trị aud do client gửi riêng ngoài introspection response.

Nếu attacker có thể chọn expected audience, validator không còn ràng buộc token vào resource cố định.

### 4.4. Tách environment

Dùng resource identifier phù hợp với environment:

~~~text
Development: https://api.dev.example/orders
Staging:     https://api.staging.example/orders
Production:  https://api.example/orders
~~~

Không dùng chung audience chỉ để tiện test. AS issuer, client registration, resource grants và secrets cũng cần environment policy tương ứng.

## 5. Cấu hình SecurityFilterChain

### 5.1. Bản cấu hình cơ bản

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class ResourceServerSecurity {

    @Bean
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        return http
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
~~~

Cấu hình này dùng introspector do Spring Boot tạo từ các spring.security.oauth2.resourceserver.opaquetoken properties. Nó minh họa route authorization theo scope.

Đây là baseline để kiểm tra đường đi authentication/authorization. Nếu hệ thống yêu cầu audience validation trong ứng dụng, hãy dùng custom introspector/decorator ở phần tiếp theo và gắn nó vào DSL.

### 5.2. Cấu hình có audience-checking introspector

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class ResourceServerSecurity {

    @Bean
    SecurityFilterChain api(
            HttpSecurity http,
            OpaqueTokenIntrospector audienceCheckedIntrospector)
            throws Exception {

        return http
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(authorize -> authorize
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

Trong cấu hình này, bean audienceCheckedIntrospector sẽ được tạo ở phần 6. Khi custom introspector được gắn vào DSL, nó chịu trách nhiệm gọi AS và validate audience.

### 5.3. Stateless session

API Bearer-token thường dùng SessionCreationPolicy.STATELESS để Spring Security không tạo HTTP session lưu authentication giữa các request. Mỗi request phải mang credential hợp lệ.

Stateless không có nghĩa không cần CSRF assessment. Chỉ disable CSRF khi API thực sự nhận Bearer token qua Authorization header và browser không tự gửi credential kiểu cookie cho flow đó. Nếu dùng cookie/BFF/session authentication, đánh giá CSRF riêng.

### 5.4. CORS là cấu hình riêng

CORS quyết định browser origin nào được phép gọi API; nó không xác minh access token. CORS không thay authentication, audience validation hoặc authorization.

### 5.5. Không mở toàn bộ routes

anyRequest().denyAll() giúp endpoint mới không vô tình public khi developer quên thêm rule. Public health/readiness endpoints nên được cấu hình rõ theo network/management-port policy.

## 6. Kiểm tra audience trong OpaqueTokenIntrospector

### 6.1. Vì sao cần decorator?

Opaque token không có payload JWT để RS tự đọc. AS trả metadata qua introspection. Decorator cho phép giữ behavior introspection của Spring và thêm resource-specific validation trước khi principal được tạo cho request.

### 6.2. Code audience decorator

~~~java
package com.example.orders.security;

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

        if (expectedAudience == null || expectedAudience.isBlank()
                || !this.allowedAudiences.contains(expectedAudience)) {
            throw new IllegalArgumentException(
                "Expected audience must be present in the configured allowlist"
            );
        }
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal =
            this.delegate.introspect(token);

        Set<String> audiences =
            parseAudiences(principal.getAttribute("aud"));

        boolean containsExpected =
            audiences.contains(this.expectedAudience);

        boolean allValuesApproved =
            this.allowedAudiences.containsAll(audiences);

        boolean accepted = containsExpected
            && allValuesApproved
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

    private Set<String> parseAudiences(Object rawAudience) {
        if (rawAudience instanceof String value) {
            if (value.isBlank()) {
                return Set.of();
            }
            return Set.of(value);
        }

        if (rawAudience instanceof Collection<?> values) {
            if (values.isEmpty()) {
                return Set.of();
            }

            Set<String> result = new HashSet<>();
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

Code này áp dụng exact string equality, hỗ trợ aud dạng String hoặc collection of strings và từ chối missing/malformed values. Multi-audience chỉ được chấp nhận khi bật cấu hình rõ ràng và tất cả recipients nằm trong allowlist.

Đây là code mẫu hướng tới Spring Security 6.x và Java 17. Hãy compile với version thực tế; nếu AS trả schema khác, viết adapter theo contract. Không cast tùy tiện hoặc fallback sang client_id, iss hay scope.

### 6.3. Tạo introspector bean

Với Spring Security version có SpringOpaqueTokenIntrospector builder API:

~~~java
package com.example.orders.security;

import java.util.Set;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class IntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector audienceCheckedIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String introspectionUri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret,
            @Value("${security.oauth2.resource.expected-audience}")
            String expectedAudience) {

        OpaqueTokenIntrospector delegate =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(introspectionUri)
                .clientId(clientId)
                .clientSecret(clientSecret)
                .build();

        return new AudienceCheckingOpaqueTokenIntrospector(
            delegate,
            expectedAudience,
            Set.of(expectedAudience),
            false
        );
    }
}
~~~

Đây là cách tạo delegate trực tiếp để tránh vòng lặp dependency khi ứng dụng định nghĩa custom OpaqueTokenIntrospector bean. SpringOpaqueTokenIntrospector API phụ thuộc Spring Security minor version; nếu version đang dùng chưa có builder này, dùng implementation introspector được version đó hỗ trợ, nhưng giữ cùng contract và decorator.

Trong ví dụ, Set.of(expectedAudience) cùng allowAdditionalAudiences=false chỉ chấp nhận đúng một audience. Nếu hệ thống cần nhiều recipients, khai báo allowlist explicit từ trusted configuration và review blast radius trước khi bật.

### 6.4. Audience không thay scope

Sau khi audience pass, Spring cần tiếp tục kiểm tra scope. Token dành cho Orders nhưng chỉ có orders.read không được gọi POST endpoint yêu cầu orders.write.

### 6.5. Audience không thay tenant/object ACL

Token đúng audience và scope vẫn có thể không được xem một order cụ thể. Domain service phải kiểm tra tenant, ownership, sharing rules và business state từ nguồn dữ liệu tin cậy.

## 7. Scope và GrantedAuthority

### 7.1. Mapping mặc định

Spring Security Resource Server thường ánh xạ scope từ introspection metadata thành authorities với prefix SCOPE_.

Ví dụ AS trả:

~~~json
{
  "active": true,
  "scope": "orders.read orders.write",
  "aud": "https://api.example/orders"
}
~~~

Principal có thể được cấp:

~~~text
SCOPE_orders.read
SCOPE_orders.write
~~~

Các scope là coarse-grained grants. Chúng không tự cấp quyền với mọi object hoặc tenant.

### 7.2. Route authorization

| HTTP method | Route | Required authority |
| --- | --- | --- |
| GET | /api/orders/** | SCOPE_orders.read |
| POST | /api/orders/** | SCOPE_orders.write |
| DELETE | /api/orders/** | SCOPE_orders.delete |
| GET | /actuator/health | Public/management policy riêng |

Nếu chỉ có read scope, POST request phải bị từ chối.

### 7.3. Không map scope thành role rộng

Không tạo ROLE_ADMIN chỉ vì token có scope orders.write. Nếu business cần role hierarchy, đặt mapping/policy explicit và có test riêng. Tránh custom converter cấp quyền khi scope thiếu hoặc malformed.

### 7.4. Method security

Có thể thêm rule ở service boundary:

~~~java
@Service
public class OrderQueryService {

    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    public OrderSummary getOrder(String orderId) {
        // Load and authorize the specific order.
        return loadAuthorizedOrder(orderId);
    }
}
~~~

Method security bổ sung defense-in-depth; nó không thay route rules hoặc object-level authorization.

## 8. Controller và domain authorization

### 8.1. Controller mẫu

~~~java
package com.example.orders.api;

import java.util.Map;

import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    @GetMapping("/me")
    public Map<String, String> currentPrincipal(
            @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {

        return Map.of("subject", principal.getName());
    }
}
~~~

Dùng OAuth2AuthenticatedPrincipal để đọc principal từ opaque introspection. Không ép principal thành Jwt vì token này không phải JWT.

### 8.2. Object-level authorization

Một service thực tế cần kiểm tra object:

~~~java
@Service
public class OrderAuthorizationService {

    public Order loadAuthorizedOrder(
            String orderId,
            String trustedTenantId,
            String subject) {

        Order order = loadOrder(orderId);

        if (!order.tenantId().equals(trustedTenantId)) {
            throw new AccessDeniedException("Order is outside the caller tenant");
        }

        if (!canRead(subject, order)) {
            throw new AccessDeniedException("Caller cannot read this order");
        }

        return order;
    }
}
~~~

Đây là pseudocode domain; trustedTenantId phải đến từ identity/tenant context đáng tin, không lấy trực tiếp từ header do client tùy ý đặt.

### 8.3. Không để controller tự quyết định tenant

Audience xác định resource; scope xác định coarse-grained grant; tenant và object ACL quyết định dữ liệu cụ thể. Mỗi lớp có source of truth và test riêng.

## 9. Error handling

### 9.1. Expected HTTP behavior

| Tình huống | Kết quả điển hình | Ý nghĩa |
| --- | --- | --- |
| Không có Bearer token trên protected route | 401 | Chưa authenticated |
| Token inactive/expired | 401 invalid_token | Credential không hợp lệ |
| Audience sai hoặc thiếu khi bắt buộc | 401 invalid_token | Token không dành cho RS |
| Token đúng nhưng thiếu scope | 403 | Authenticated nhưng thiếu quyền |
| Tenant/object ACL deny | 403 hoặc 404 theo disclosure policy | Domain authorization deny |
| AS timeout/5xx | Fail closed; API status theo integration contract | Không có trusted decision |
| RS introspection credential sai | Integration/config incident | Lỗi giữa RS và AS |

Spring Security mặc định xử lý authentication failures qua authentication entry point; một số lỗi introspection có thể được ánh xạ thành 401. Nếu API contract yêu cầu phân biệt dependency outage bằng 503, cần custom exception translation/entry point và kiểm thử cẩn thận. Dù status nào được trả, không tạo Authentication khi introspection không thành công.

### 9.2. Không tiết lộ chi tiết introspection cho client

Không trả AS endpoint, client ID/secret, raw response hoặc exception stack cho caller. Log internal reason code như AS_TIMEOUT, AS_CALLER_UNAUTHORIZED, TOKEN_INACTIVE, WRONG_AUDIENCE, INSUFFICIENT_SCOPE.

### 9.3. Fail closed

Nếu AS không reachable và không có cached positive result còn fresh theo policy, RS không cho request đi tiếp. Không decode opaque token như JWT, không tự tạo principal và không fallback sang allow-all.

## 10. Cache introspection có kiểm soát

### 10.1. Bắt đầu không cache trong bài lab

Đầu tiên chạy direct introspection để xác minh contract và correctness. Chỉ thêm cache khi có yêu cầu latency/capacity đã đo được.

### 10.2. Cache key

Nếu thêm cache, key cần gắn với issuer/resource context và token fingerprint:

~~~text
issuer_alias
+ resource_server_alias
+ HMAC(cache_secret, raw_token)
~~~

Không dùng raw bearer token làm key nếu Redis/log/debug tooling có thể expose key.

### 10.3. Cache value

Lưu metadata cần để áp dụng lại policy:

- active state.
- audience/resource binding.
- scopes.
- expiry.
- subject/client references nếu cần.
- sender-binding metadata nếu áp dụng.
- fetched time và absolute cache expiry.
- revocation generation/version nếu có.

Không cache một Boolean active=true rồi bỏ audience và expiry.

### 10.4. TTL

Positive cache TTL phải bị giới hạn bởi policy và remaining expiry:

\[
TTL_{positive} =
\max(0,\min(TTL_{policy}, exp-now-\Delta_{clock}))
\]

Nếu AS không trả exp, cần contract có bounded lifetime/cache cap hoặc không positive-cache. Cache hit không gia hạn absolute expiry.

### 10.5. Revocation race

Deny marker mới phải thắng in-flight introspection response cũ. Dùng generation/fencing hoặc conditional write nếu kiến trúc có race này. Khi cache/deny channel unavailable, xử lý theo fail-closed policy đã phê duyệt.

## 11. Cấu hình timeout và connection behavior

### 11.1. Có timeout cho introspection

Đặt connect timeout, response/read timeout và overall request budget phù hợp với API latency SLO. Không để mỗi inbound request giữ thread vô hạn khi AS treo.

### 11.2. Connection pool

Dùng HTTP client connection pooling phù hợp; giới hạn max connections và pending acquisition. Monitor pool saturation và AS latency.

### 11.3. Retry

Không retry mọi lỗi một cách mù quáng. Introspection là POST nhưng về mặt semantics là query trạng thái; nếu retry, giới hạn attempts, chỉ retry transient failures theo policy, có deadline và jitter. Không retry invalid token hoặc AS caller 401/403.

### 11.4. Circuit breaker/bulkhead

Có thể dùng resilience layer nếu đã xác định failure policy. Circuit open không biến token thành valid. Shadow/telemetry calls nên tách khỏi critical authentication path.

### 11.5. AS rate limit

Theo dõi 429, điều chỉnh concurrency/cache và phối hợp quota với AS owner. Không tăng retry rate để vượt rate limit.

## 12. Bảo vệ introspection client credential

### 12.1. Credential riêng cho từng Resource Server

Tạo client registration riêng cho Orders RS, với quyền tối thiểu chỉ gọi introspection endpoint cần thiết. Không chia sẻ một admin client credential cho mọi microservice.

### 12.2. Lưu secret

- Dùng secret manager hoặc platform workload identity.
- Không commit secret vào Git.
- Không bake secret vào container image.
- Không log HTTP Authorization header.
- Không đưa secret vào command-line arguments nếu process list/audit có thể lộ.
- Rotate theo policy và diễn tập rotation.
- Có owner và alert khi credential sắp hết hạn nếu credential có expiry.

### 12.3. Client authentication method

Ví dụ dùng HTTP Basic chỉ khi AS contract và security policy yêu cầu. Với hệ thống phù hợp, cân nhắc private_key_jwt hoặc mTLS theo khả năng AS và threat model. Không tự chọn auth method không được AS hỗ trợ.

### 12.4. TLS

Validate certificate chain và hostname. Không tắt certificate validation để chữa lỗi truststore. Nếu dùng internal CA, cài trust chain đúng và có rotation plan.

## 13. Kiểm thử Resource Server

### 13.1. Dependencies test

~~~xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

### 13.2. Test route authorization bằng mock opaque token

~~~java
@Test
void readScopeCanAccessOrders() throws Exception {
    mockMvc.perform(get("/api/orders/me")
            .with(opaqueToken()
                .attributes(attributes -> {
                    attributes.put("sub", "user-42");
                    attributes.put(
                        "aud",
                        "https://api.example/orders"
                    );
                })
                .authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read")
                )))
        .andExpect(status().isOk());
}
~~~

opaqueToken() trong Spring Security Test tạo authentication giả cho test filter/authorization. Nó **không gọi AS**, không kiểm tra HTTP introspection, không chứng minh client authentication, timeout, audience decorator hoặc cache behavior.

### 13.3. Test thiếu scope

~~~java
@Test
void missingWriteScopeIsForbidden() throws Exception {
    mockMvc.perform(post("/api/orders")
            .with(opaqueToken()
                .authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read")
                )))
        .andExpect(status().isForbidden());
}
~~~

### 13.4. Test audience decorator

Có thể unit-test decorator bằng delegate giả trả DefaultOAuth2AuthenticatedPrincipal:

~~~java
@Test
void rejectsTokenForAnotherAudience() {
    OAuth2AuthenticatedPrincipal principal =
        new DefaultOAuth2AuthenticatedPrincipal(
            "user-42",
            Map.of("aud", "https://api.example/billing"),
            List.of()
        );

    OpaqueTokenIntrospector delegate = token -> principal;

    OpaqueTokenIntrospector checked =
        new AudienceCheckingOpaqueTokenIntrospector(
            delegate,
            "https://api.example/orders",
            Set.of("https://api.example/orders"),
            false
        );

    assertThrows(
        OAuth2AuthenticationException.class,
        () -> checked.introspect("synthetic-token")
    );
}
~~~

Unit test này chứng minh audience logic, nhưng không chứng minh AS response thật có đúng schema. Cần thêm contract/integration test.

### 13.5. Test introspection HTTP thực tế

Dùng AS test environment hoặc HTTP mock server để xác minh:

- Request POST form-encoded có token.
- RS caller authentication đúng.
- active=false bị reject.
- active=true và audience đúng đi tiếp.
- active=true và audience sai bị reject.
- Missing/malformed active hoặc aud bị reject theo contract.
- AS 401/403, 429, 5xx và timeout không tạo principal.
- Expired/revoked token bị AS trả inactive.
- TLS certificate validation hoạt động.

### 13.6. Test qua toàn bộ filter chain

| Case | Expected |
| --- | --- |
| Không có token | 401 |
| Opaque token inactive | 401 |
| Token đúng audience, đúng scope | 200 |
| Token sai audience | 401 |
| Token thiếu scope | 403 |
| Token đúng scope nhưng tenant sai | Domain deny |
| AS timeout | Fail closed |
| Unknown route | Deny |
| Cache hit còn fresh | Theo metadata đã xác minh |
| Cache entry hết hạn | Introspect lại hoặc fail closed |

## 14. Chạy ứng dụng local

### 14.1. Chuẩn bị

Cần có:

- JDK theo project baseline.
- Maven wrapper hoặc Maven.
- AS test endpoint.
- RS test client ID/secret.
- Token synthetic cho Orders và token synthetic cho resource khác.
- Expected audience của Orders.

Không dùng production credentials hoặc token của người dùng thật trong bài lab.

### 14.2. Build

~~~bash
./mvnw clean verify
~~~

Trên Windows:

~~~powershell
.\mvnw.cmd clean verify
~~~

### 14.3. Run

~~~bash
./mvnw spring-boot:run
~~~

Trên Windows:

~~~powershell
.\mvnw.cmd spring-boot:run
~~~

Ứng dụng cần nhận các environment variables đã cấu hình. Nếu thiếu biến bắt buộc, fail startup hoặc fail configuration validation; không thay bằng secret rỗng.

### 14.4. Gửi request với token synthetic

~~~bash
curl -i \
  -H "Authorization: Bearer <ORDERS_OPAQUE_TOKEN>" \
  http://localhost:8080/api/orders/me
~~~

Token chỉ là placeholder. Không paste token thật vào shell history, ticket hoặc shared terminal logs.

### 14.5. Negative request

~~~bash
curl -i \
  -H "Authorization: Bearer <BILLING_OPAQUE_TOKEN>" \
  http://localhost:8080/api/orders/me
~~~

Token Billing phải bị Orders RS từ chối dù AS trả active=true, nếu audience policy xác định token đó không dành cho Orders.

## 15. Observability

### 15.1. Metrics đề xuất

| Metric | Mục đích |
| --- | --- |
| oauth_introspection_requests_total | Số lần gọi introspection |
| oauth_introspection_duration_seconds | Latency AS |
| oauth_introspection_errors_total | Lỗi network/protocol/caller |
| oauth_introspection_active_total | Active/inactive decisions |
| oauth_audience_mismatch_total | Wrong audience |
| oauth_missing_audience_total | Missing audience |
| oauth_insufficient_scope_total | Thiếu scope |
| oauth_authentication_failures_total | Authentication failures |
| oauth_authorization_denials_total | Authorization denials |
| oauth_introspection_cache_hits_total | Cache hits nếu có cache |
| oauth_revocation_propagation_seconds | Revoke tới stable deny |

Đây là metrics do ứng dụng/platform instrument, không phải tất cả đều có sẵn mặc định trong Spring Security.

### 15.2. Labels

Dùng bounded labels như service alias, issuer alias, route template, result, environment và client class. Không dùng raw token, token hash, subject, email, full audience URI tùy ý hoặc exception message làm metric labels.

### 15.3. Log event

Có thể log:

~~~json
{
  "event": "oauth_resource_server_authentication",
  "resource_alias": "orders-api",
  "issuer_alias": "as-primary",
  "result": "DENIED",
  "reason_code": "WRONG_AUDIENCE",
  "route": "/api/orders/{id}",
  "trace_id": "synthetic-trace-42"
}
~~~

Không log Authorization header, raw token, introspection response đầy đủ, client secret hoặc refresh token.

### 15.4. Alert

- AS introspection p95/p99 vượt SLO.
- AS 429/5xx/timeout tăng.
- RS client authentication thất bại.
- Wrong-audience synthetic probe được chấp nhận.
- Missing audience tăng sau AS deployment.
- Cache age vượt revocation budget.
- Revocation propagation vượt security objective.
- 401/403 tăng bất thường sau rollout.

Phân biệt dependency errors với invalid-token events để tránh refresh storm từ client.

## 16. Troubleshooting

### 16.1. Mọi request đều trả 401

Kiểm tra:

1. Authorization header có dạng Bearer đúng không.
2. Introspection URI đúng environment không.
3. RS client ID/secret có được inject đúng không.
4. AS có cho RS client gọi introspection không.
5. TLS truststore/hostname validation có đúng không.
6. AS trả active Boolean true hay false.
7. Token có hết hạn/revoke không.
8. Audience decorator có expected audience khớp contract không.
9. Clock offset có bất thường không.

Không tắt audience validator chỉ vì tất cả request bị 401. Kiểm tra actual introspection metadata và resource identifier trước.

### 16.2. Request đúng audience nhưng trả 403

Kiểm tra:

- AS scope format có đúng contract không.
- Scope string có chứa orders.read không.
- Authority converter có prefix SCOPE_ đúng không.
- Route matcher và HTTP method có đúng không.
- Có method security rule bổ sung không.
- Tenant/object ACL có deny không.

### 16.3. Introspection endpoint trả 401/403

Đây thường là lỗi của RS caller authentication/authorization, không nhất thiết token end-user sai. Kiểm tra client credential, authentication method, AS client registration, introspection permission và secret rotation.

### 16.4. AS timeout hoặc 503

Kiểm tra DNS/TLS, AS health, connection pool, timeout budget, rate limit và network path. Không fallback sang unverified token. Nếu có cache, chỉ dùng entry còn fresh theo policy; không kéo dài TTL khi AS outage.

### 16.5. Scope không xuất hiện

Kiểm tra AS có cấp scope đó không, introspection có trả scope không, scope string có delimiter đúng không và custom converter có ghi đè authorities mặc định không. Không tạo quyền mặc định khi scope thiếu.

### 16.6. Audience bị missing

Kiểm tra AS contract, token resource request/issuance policy và response schema. Nếu audience là điều kiện bắt buộc, không cho qua bằng cách dùng client_id hoặc bỏ validator. Làm rõ resource-specific introspection guarantee với AS owner nếu deployment không trả aud.

## 17. Deployment và hardening

### 17.1. Secret injection

Cấp introspection credential bằng secret manager/Kubernetes Secret có encryption/access controls hoặc workload identity. Hạn chế quyền đọc secret theo service account. Không đặt secret trong image layer.

### 17.2. Network policy

Chỉ cho RS gọi AS endpoint cần thiết. Không expose introspection endpoint ra public internet nếu kiến trúc không yêu cầu. Giới hạn egress và audit caller.

### 17.3. TLS và certificate rotation

Validate TLS peer. Nếu dùng private CA hoặc mTLS, quản lý truststore/client certificate rotation, overlap window và alert trước expiry.

### 17.4. Resource-specific client registration

Mỗi RS nên có client registration riêng hoặc một trust design có lý do rõ ràng. Giới hạn introspection privileges và theo dõi client usage.

### 17.5. Configuration validation

Fail startup khi thiếu introspection URI, client ID, secret hoặc expected audience. Reject URI không thuộc approved AS endpoint list. Không log giá trị secret khi validation fail.

### 17.6. Management endpoints

Tách management port/network nếu cần. Chỉ expose health/readiness/metrics đã được review; không expose environment, configprops, heapdump hoặc sensitive actuator endpoints công khai.

## 18. Bài thực hành hoàn chỉnh

Thực hiện theo trình tự:

1. Tạo Spring Boot project với Web, OAuth2 Resource Server, Actuator và test dependencies.
2. Chốt Java/Spring versions và AS introspection contract.
3. Cấp RS client registration riêng ở AS test environment.
4. Tạo opaque token synthetic có audience Orders và scope orders.read.
5. Tạo token synthetic có audience Billing.
6. Externalize introspection URI, RS client credentials và expected audience.
7. Cấu hình SecurityFilterChain stateless, deny-by-default.
8. Cấu hình OpaqueTokenIntrospector delegate và audience decorator.
9. Kiểm tra scope mapping thành SCOPE_orders.read.
10. Tạo /api/orders/me dùng OAuth2AuthenticatedPrincipal.
11. Tạo route write yêu cầu SCOPE_orders.write.
12. Thêm domain tenant/object ACL.
13. Test correct audience + correct scope.
14. Test wrong audience, missing token, inactive token và insufficient scope.
15. Test AS caller 401/403, 429, 5xx, timeout và malformed response.
16. Test opaqueToken() mock riêng với real introspection HTTP contract.
17. Thêm metrics/log redaction.
18. Chạy load test introspection và đánh giá cache trước khi bật cache.
19. Diễn tập revoke synthetic token và xác minh stable deny.
20. Deploy staging, chạy synthetic probes và review security evidence trước canary.

## 19. Checklist production

### AS contract

- [ ] Introspection endpoint dùng TLS.
- [ ] RS client authentication method đã thống nhất.
- [ ] RS client chỉ có quyền cần thiết.
- [ ] active là Boolean và contract rõ.
- [ ] Scope format và mapping được xác nhận.
- [ ] Audience metadata/resource-specific guarantee được xác nhận.
- [ ] Expiry/revocation semantics được xác nhận.
- [ ] AS error/rate-limit/availability behavior có tài liệu.
- [ ] Có synthetic test tokens cho positive/negative cases.

### Resource Server

- [ ] Opaque token support được cấu hình.
- [ ] Expected audience đến từ trusted config.
- [ ] Audience validation chạy trước controller.
- [ ] Missing/malformed/wrong audience bị reject khi required.
- [ ] Multi-audience policy explicit.
- [ ] Scope mapping và route authorization đúng.
- [ ] anyRequest().denyAll() hoặc equivalent reviewed.
- [ ] Tenant/object ACL ở domain layer.
- [ ] Stateless session phù hợp API architecture.
- [ ] CSRF/CORS được đánh giá theo credential transport.
- [ ] AS timeout/malformed response không tạo principal.
- [ ] Không fallback sang JWT decoding hoặc fail-open.

### Secrets và operations

- [ ] Introspection secret không nằm trong Git/image/log.
- [ ] Secret rotation được diễn tập.
- [ ] TLS certificate validation được bật.
- [ ] Network egress tới AS được giới hạn.
- [ ] Timeout/pool/concurrency có giới hạn.
- [ ] Retry/backoff không gây storm.
- [ ] Cache TTL bị giới hạn bởi exp/revocation objective nếu có cache.
- [ ] Deny marker thắng stale positive.
- [ ] Metrics/log labels không chứa token/PII.
- [ ] Alerts và runbook được cập nhật.

### Testing và release

- [ ] Unit tests cho audience/scope mapping pass.
- [ ] Filter-chain tests cho 401/403/200 pass.
- [ ] Real introspection HTTP contract tests pass.
- [ ] AS caller credential failure được phân biệt.
- [ ] AS timeout/5xx fail closed.
- [ ] Wrong-audience synthetic token bị reject.
- [ ] Revocation propagation được đo.
- [ ] Load test AS/introspection pass.
- [ ] Staging probes pass.
- [ ] Rollback plan giữ authentication và audience validation.

## 20. Kết luận

Một Resource Server dùng opaque access token cần một pipeline rõ ràng: nhận Bearer token, introspect tại AS đáng tin, xác minh active, audience/resource, expiry và sender binding theo contract, ánh xạ scope thành authorities, rồi kiểm tra route và domain permissions. Mỗi bước trả lời một câu hỏi bảo mật khác nhau; không thể thay audience bằng scope, thay object ACL bằng role hoặc thay AS availability bằng một mặc định allow.

Spring Security cung cấp nền tảng introspection và authorization, nhưng ứng dụng vẫn phải cấu hình resource identity, scope policy, tenant/object rules, secret handling, timeouts, error semantics và tests. Dùng mock opaque authentication để test authorization nhanh, nhưng phải có integration/contract tests thật để chứng minh RS gọi đúng AS và xử lý metadata đúng. Chỉ triển khai production khi negative tests, revocation behavior, observability và rollback đều được xác minh.

### Tài liệu tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** OAuth roles, grants, access tokens and scopes.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Authorization header and Bearer error semantics.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token revocation endpoint and lifecycle.
- **RFC 7662 — OAuth 2.0 Token Introspection:** introspection request, active state and optional metadata.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource-specific token requests.
- **RFC 8693 — OAuth 2.0 Token Exchange:** delegated/downstream tokens.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth deployment hardening.
- **Spring Security Reference — OAuth 2.0 Resource Server Opaque Tokens:** introspection, principal and authorities.
- **Spring Security Reference — Authorization:** request and method authorization.
- **Spring Security Test Reference — MockMvc and opaqueToken():** test support and mock-authentication boundary.
- **Spring Boot Reference — OAuth2 Resource Server Configuration:** externalized introspection properties.
- **OWASP API Security Top 10:** broken authentication and object-level authorization.
- **OWASP Authorization Cheat Sheet:** deny-by-default and least privilege.
- **OWASP Secrets Management Cheat Sheet:** protecting AS client credentials.
- **OWASP Logging Cheat Sheet:** preventing credential exposure in logs.
