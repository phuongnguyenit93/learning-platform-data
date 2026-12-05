# Cấu hình bằng bean trong Spring Boot: Resource Server sử dụng opaque access token

**Cấu hình bằng bean** là cách định nghĩa hạ tầng bảo mật Spring Boot thông qua `@Configuration`, `@Bean` và dependency injection thay vì chỉ dựa vào các thuộc tính trong `application.yml`. Đối với **OAuth 2.0 Resource Server** dùng **opaque access token**, cấu hình bằng bean cho phép kiểm soát trực tiếp **`SecurityFilterChain`**, **`OpaqueTokenIntrospector`**, policy kiểm tra issuer/audience/tenant, mapping scope thành `GrantedAuthority`, HTTP client gọi introspection, xử lý lỗi và các biện pháp chống lạm dụng.

Bài thuộc chương **Spring Boot configuration**, đề mục **“Cấu hình bằng bean”** trong module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Trọng tâm là hệ thống **OAuth 2.0 opaque access token**: Resource Server (RS) xác minh trạng thái của token tại Authorization Server (AS) qua **RFC 7662**, phân biệt với JWT, thực thi scope, audience, expiration, revocation, caching và khả năng chịu lỗi.

> **Bất biến quan trọng:** **Không được tạo authenticated principal hoặc cấp `GrantedAuthority` chỉ từ chuỗi token chưa được xác minh.** Bean tùy biến phải gọi AS đáng tin cậy hoặc một hệ thống xác minh tương đương đã được thiết kế rõ. Khi thiếu bằng chứng token còn hiệu lực, **fail closed**; không chuyển lỗi AS thành `active:true` hoặc `permitAll()`.

**Phạm vi kỹ thuật:** Ví dụ chính dùng **Spring Boot + Spring Security servlet stack hiện đại**. Spring Security 6.5+ hỗ trợ builder `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)`; một implementation sử dụng `RestClient` có tên `RestClientOpaqueTokenIntrospector` xuất hiện từ Spring Security 7.1. Các API có thể khác theo version; phải xác nhận release/BOM thực tế trước khi đưa vào production. Những mẫu mã chỉ minh họa được ghi rõ nơi cần thêm imports, domain implementation hoặc test fixtures.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **Boot auto-configuration**, **properties**, **bean definition** và **DSL override**.
2. Khai báo `SecurityFilterChain` cho API có rule theo method/scope.
3. Khai báo `OpaqueTokenIntrospector` dùng AS introspection và client credential riêng của RS.
4. Giải thích **bean precedence**, `@Qualifier`, `@Primary` và trường hợp có nhiều filter chains.
5. Tạo wrapper introspector **kiểm tra issuer/audience/expiration** theo contract.
6. Chỉ thêm roles/authorities từ metadata đáng tin và allowlist.
7. Cấu hình TLS, timeout, retries, limits và phân loại lỗi AS.
8. Hiểu tác động của cache tới revocation và authority freshness.
9. Kiểm thử cả authorization rules lẫn đường Bearer → introspector bean thực.
10. Tránh các lỗi cấu hình tạo **privilege escalation**, **token leak** và **fail-open**.

## 2. Vị trí các bean trong một yêu cầu API

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client / BFF
    participant F as Spring Security Filter Chain
    participant I as OpaqueTokenIntrospector Bean
    participant A as Authorization Server
    participant Z as AuthorizationManager
    participant D as Orders Service / ACL
    C->>F: GET /api/orders/42 + Bearer opaque-T
    F->>I: introspect(opaque-T)
    I->>A: POST /introspect, auth của Resource Server
    A-->>I: active:true, scope, aud, iss, exp, ...
    I->>I: Validate thêm issuer/audience/tenant
    I-->>F: OAuth2AuthenticatedPrincipal + authorities
    F->>Z: Có SCOPE_orders:read?
    Z-->>F: Allow coarse-grained / Deny
    F->>D: Check owner/tenant/ACL cho Order 42
    D-->>C: Dữ liệu được phép / 403 / 404
```

Ba lớp **không được nhập làm một**:

| Lớp | Thành phần thường gặp | Nhiệm vụ | Không làm thay |
|---|---|---|---|
| **Authentication** | `OpaqueTokenIntrospector`, Resource Server authentication provider | Xác minh token và tạo principal | Không quyết định user có quyền trên Order 42 |
| **HTTP/method authorization** | `SecurityFilterChain`, `AuthorizationManager`, `@PreAuthorize` | Yêu cầu authority/scope | Không xác minh ownership mọi record |
| **Domain authorization** | `OrderAccessPolicy`, repository, tenant boundary | Kiểm tra quyền nghiệp vụ với bản ghi | Không thay xác minh token tại AS |

**Client → RS** mang raw Bearer token. **RS → AS** có thể chứa cùng token trong `token=...` nhưng phải dùng **credential riêng của RS** để introspect; đây là hai loại credential khác nhau.

## 3. Bean configuration khác `application.yml` như thế nào?

Cấu hình properties đơn giản:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-rs
          client-secret: ${AS_INTROSPECTION_CLIENT_SECRET}
```

Spring Boot, nếu dependencies và điều kiện auto-config phù hợp, có thể tự thiết lập Resource Server để xác minh opaque Bearer token bằng introspection. Bean cung cấp một lớp customization rõ ràng hơn.

| Yêu cầu | Properties thường đủ? | Bean thường cần? |
|---|---|---|
| Endpoint/credential introspection chuẩn | Có | Không bắt buộc |
| GET read scope, POST write scope | Chưa đủ | `SecurityFilterChain` |
| Kiểm tra issuer/audience riêng theo resource | Không mặc định mọi claim | Introspector wrapper hoặc policy |
| Map extension `app_role` thành quyền | Không | Custom mapper/introspector |
| HTTP timeout/TLS/cert/transport đặc thù | Tùy version | Custom HTTP client/introspector |
| Nhiều route groups với policy khác nhau | Khó | Nhiều `SecurityFilterChain` |
| Nhiều AS/issuer theo trust domain | Không bằng một URL đơn | Explicit beans/routing policy |
| Token revocation SLO có caching | Không mặc định đầy đủ | Cache/invalidation có kiểm soát |
| Domain ACL/ownership | Không | Domain service/authorization bean |
| Auth failures và dependency failures tách biệt | Tùy default | Custom error handling |

**Không tạo custom bean khi không cần.** Bean tùy biến thay đường mặc định của framework; một implementation sai có thể vô tình bỏ qua xác thực.

## 4. Opaque token và JWT không dùng cùng một bean xác minh

| Khía cạnh | Opaque/introspection | JWT offline |
|---|---|---|
| DSL | `oauth2ResourceServer(...opaqueToken(...))` | `oauth2ResourceServer(...jwt(...))` |
| Bean xác minh | `OpaqueTokenIntrospector` | `JwtDecoder` |
| Nguồn thông tin token | AS response qua RFC 7662 | JWT payload sau verify chữ ký/claims |
| Revocation sớm | AS có thể trả `active:false`; cache tạo lag | Cần state/denylist/introspection bổ sung |
| Runtime dependency | Thường phải gọi AS | Có thể offline khi key/trust có sẵn |
| Authority mapping | `scope` → `SCOPE_...` | JWT claims/scope qua converter |

Chọn **`opaqueToken`** có nghĩa framework sẽ **introspect bearer string** theo cấu hình, ngay cả nếu chuỗi trông giống JWT. Không dùng `JwtDecoder` của một filter chain khác để suy luận token opaque đã được xác minh.

**Chính sách đúng issuer, audience, scope và quyền nghiệp vụ vẫn bắt buộc ở cả hai mô hình.**

## 5. Dependencies và điều kiện tiên quyết

Một ứng dụng MVC dùng Maven/Boot dependency management:

```xml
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
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
```

Không trộn Spring Security release độc lập với BOM nếu chưa đánh giá compatibility. Với **WebFlux**, dùng reactive dependencies/beans tương ứng; không đặt blocking `OpaqueTokenIntrospector` trên Reactor event loop.

Trước khi cấu hình, cần:

- AS có endpoint introspection RFC 7662 và TLS server identity đáng tin.
- RS được cấp `client-id`/`client-secret` hoặc credential khác theo AS contract.
- AS biết scope và audience dành cho API này.
- Token store có expiration/revocation semantics rõ.
- Secret không nằm trong repository hay log.
- Có môi trường staging AS/mock AS để test cả token active/inactive.

## 6. Bean thứ nhất: `SecurityFilterChain`

Đây là một cấu hình Servlet mẫu tương đối đầy đủ cho routes Orders:

```java
package com.example.orders.security;

import static org.springframework.http.HttpMethod.GET;
import static org.springframework.http.HttpMethod.POST;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
public class OrdersSecurityConfig {

    @Bean
    SecurityFilterChain ordersSecurityFilterChain(HttpSecurity http)
            throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults())
            );

        return http.build();
    }
}
```

**Giải thích:**

- `@Configuration(proxyBeanMethods=false)` công bố definitions không yêu cầu Spring proxy các lời gọi bean factory methods.
- `@Bean` đưa `SecurityFilterChain` vào application context.
- `GET` cần `SCOPE_orders:read`, `POST` cần `SCOPE_orders:write`.
- `anyRequest().denyAll()` là default cho routes không được nêu trong chuỗi rule.
- `opaqueToken` chọn introspection, không phải JWT.
- Một token active nhưng scope `billing:read` **không có quyền** GET Orders.
- Business handler vẫn cần kiểm tra tenant và owner Order 42.

**Snippet không cấu hình đầy đủ health, actuator, CORS, CSRF hoặc session strategy**. Với API dùng browser cookie, không tắt CSRF chỉ vì đang dùng Spring Security Resource Server. Với pure bearer-only stateless API có thể có chính sách khác; cần threat model riêng.

## 7. Bean thứ hai: `OpaqueTokenIntrospector`

Interface cốt lõi Spring Security:

```java
public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

Đây chỉ là **chữ ký minh họa**: interface thật đã được cung cấp bởi Spring; đừng tự khai báo lại.

Một implementation chuẩn qua builder:

```java
package com.example.orders.security;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration(proxyBeanMethods = false)
public class IntrospectionBeans {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
        String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
        String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
        String clientSecret
    ) {
        return SpringOpaqueTokenIntrospector
            .withIntrospectionUri(uri)
            .clientId(clientId)
            .clientSecret(clientSecret)
            .build();
    }
}
```

**Đọc chính xác:**

- Bean **lấy URI và RS credentials từ config tin cậy**.
- Mỗi lần cần xác minh, introspector gửi token tới AS theo transport/protocol được Spring thực hiện.
- Khi token không active hoặc protocol/transport có lỗi, không có `OAuth2AuthenticatedPrincipal` hợp lệ.
- `clientId` và `clientSecret` là **credential của Resource Server để gọi AS**, không phải token do client mang tới Orders API.
- Đừng log bean config, `clientSecret`, `token` hoặc HTTP request/response của introspection.
- Nếu URI/credential thiếu, ưu tiên startup fail fast; không tự dùng default secret, không trỏ sang endpoint HTTP không an toàn.

**Version:** `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` có từ Spring Security 6.5. Nếu dùng bản cũ hơn, tra API phù hợp thay vì copy builder mới rồi bỏ kiểm tra token.

## 8. Wire bean bằng method-parameter injection

Spring Security cho phép chỉ định introspector tường minh trong chain:

```java
@Configuration(proxyBeanMethods = false)
class ExplicitOpaqueSecurity {

    @Bean
    SecurityFilterChain api(
        HttpSecurity http,
        OpaqueTokenIntrospector introspector
    ) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque ->
                    opaque.introspector(introspector)
                )
            )
            .build();
    }
}
```

Các imports được lược vì đã giới thiệu ở mục 6–7. **Chỉ sử dụng một biến thể `SecurityFilterChain` trong ví dụ ứng dụng**, không đăng ký cả mục 6 và mục 8 cho cùng routes mà không kiểm soát ordering.

### Vì sao injection quan trọng?

Trong `@Configuration(proxyBeanMethods=false)`, gọi trực tiếp method gắn `@Bean` như một Java method **không đảm bảo lấy đúng singleton do Spring container quản lý**:

```java
// TRÁNH:
SecurityFilterChain api(HttpSecurity http) {
    var introspector = opaqueTokenIntrospector(); // plain method call
    // ...
}
```

Dùng **method parameter injection** hoặc constructor injection. Việc này cũng giúp test xác nhận bean được wire và tránh tạo hai HTTP clients riêng không có kế hoạch.

## 9. Spring Boot auto-configuration và điều kiện “back off”

Spring Security mô tả Spring Boot thường auto-configure hai thành phần cho Resource Server opaque token nếu conditions phù hợp:

1. Một `SecurityFilterChain` mặc định dùng opaque token authentication.
2. Một `OpaqueTokenIntrospector` dựa trên cấu hình `opaquetoken`.

Khi ứng dụng chủ động cung cấp bean cùng vai trò, Boot có thể **back off** tương ứng.

```mermaid
flowchart TD
    P["YAML / environment properties"] --> A["Boot auto-configuration"]
    C{"Custom SecurityFilterChain bean?"} -- "Không" --> D["Default chain do Boot tạo"]
    C -- "Có" --> E["Dùng chain của ứng dụng theo match/order"]
    I{"Custom OpaqueTokenIntrospector bean?"} -- "Không" --> J["Default introspector từ properties khi phù hợp"]
    I -- "Có" --> K["Dùng introspector của ứng dụng khi được chọn"]
    E --> R["Resource Server Bearer pipeline"]
    D --> R
    J --> R
    K --> R
```

**Sơ đồ là mô hình khái niệm**, không thay tài liệu điều kiện auto-config thực tế của từng Spring Boot release; classpath, servlet/reactive và một số configuration conditions có thể khác.

**Hệ quả:** Tạo custom `SecurityFilterChain` nhưng quên `oauth2ResourceServer(...opaqueToken...)` có thể làm app không còn xác thực Bearer theo mong đợi. Tạo custom introspector nhưng bỏ delegate AS có thể **cho phép bất kỳ token nào**.

## 10. Quy tắc ưu tiên: properties, bean và DSL

| Cách khai | Ý nghĩa |
|---|---|
| Chỉ `application.yml` | Boot có thể tạo chain/introspector mặc định |
| `@Bean SecurityFilterChain` | App kiểm soát HTTP rule; default chain có thể được thay thế |
| `@Bean OpaqueTokenIntrospector` | App thay implementation introspector mặc định khi context dùng bean ấy |
| DSL `opaqueToken(opaque -> opaque.introspector(X))` | Chỉ định **X** cho chain trực tiếp |
| DSL `introspectionUri` / credentials | Ghi đè tham số của chain khi API hỗ trợ |
| Hai introspector beans cùng type | Cần lựa chọn có chủ đích với `@Qualifier`/`@Primary` hoặc DSL |
| Hai filter chains | Cần `@Order`/`securityMatcher` và bảo vệ fallback |

### Ví dụ gây nhầm lẫn

YAML khai URI ở AS-A nhưng DSL dùng `.introspector(asBIntrospector)`. **Không giả định AS-A vẫn được gọi** chỉ vì properties tồn tại. DSL explicit có thể thay lựa chọn bean của Boot.

**Không hardcode hai URI khác nhau rồi “chờ framework tự chọn”.** Đưa nguồn tin cậy vào config rõ và viết integration test xác nhận request thực đi đúng endpoint.

## 11. Một cấu hình bean có nhiều introspectors

Khi hệ thống có AS riêng cho Orders và Billing, có thể cần hai bean, mỗi bean giữ **trust anchor riêng**.

```java
@Configuration(proxyBeanMethods = false)
class MultipleIntrospectionSources {

    @Bean("ordersIntrospector")
    OpaqueTokenIntrospector orders(
        OrdersIntrospectionSettings cfg
    ) {
        return SpringOpaqueTokenIntrospector
            .withIntrospectionUri(cfg.uri())
            .clientId(cfg.clientId())
            .clientSecret(cfg.clientSecret())
            .build();
    }

    @Bean("billingIntrospector")
    OpaqueTokenIntrospector billing(
        BillingIntrospectionSettings cfg
    ) {
        return SpringOpaqueTokenIntrospector
            .withIntrospectionUri(cfg.uri())
            .clientId(cfg.clientId())
            .clientSecret(cfg.clientSecret())
            .build();
    }
}
```

`OrdersIntrospectionSettings`/`BillingIntrospectionSettings` là **classes giả định**, cần được định nghĩa trong ứng dụng và bind từ nguồn config/secret an toàn.

Sử dụng qualifier:

```java
@Bean
SecurityFilterChain ordersApi(
    HttpSecurity http,
    @Qualifier("ordersIntrospector")
    OpaqueTokenIntrospector introspector
) throws Exception {
    return http
        .securityMatcher("/api/orders/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().hasAuthority("SCOPE_orders:read")
        )
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(opaque ->
                opaque.introspector(introspector)
            )
        )
        .build();
}
```

**Không dùng một introspector của AS khác chỉ vì hai AS có cùng `client_id` hoặc scope string**. Opaque token không tự cung cấp issuer đáng tin chỉ từ chuỗi, và thử introspect token tuần tự qua mọi AS có thể rò token và tăng tải.

## 12. Nhiều `SecurityFilterChain`: `securityMatcher` và `@Order`

Một service có nhiều groups of routes cần tránh “lỗ hổng ngoài matcher”:

```java
@Configuration(proxyBeanMethods = false)
class MultipleChains {

    @Bean
    @Order(1)
    SecurityFilterChain orders(
        HttpSecurity http,
        @Qualifier("ordersIntrospector")
        OpaqueTokenIntrospector introspector
    ) throws Exception {
        return http
            .securityMatcher("/api/orders/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque ->
                    opaque.introspector(introspector)
                )
            )
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain fallback(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().denyAll()
            )
            .build();
    }
}
```

Các imports của `GET`/`POST`/`@Order`/`@Qualifier` đã được lược bỏ. Đây là **biến thể thay thế** cho single-chain example, không phải đoạn cần khai báo thêm vào một app đang có chain trùng routes.

- **`securityMatcher`** xác định **request có vào chain này hay không**.
- **`requestMatchers`** chọn **authorization rule bên trong chain**.
- Spring Security chọn **chain đầu tiên khớp** theo thứ tự.
- **Fallback deny chain** ngăn routes ngoài `/api/orders/**` vô tình không được bảo vệ.
- Nếu muốn mở health endpoint, cấu hình đường mở nhỏ và tường minh; không dùng broad `permitAll`.

**Phải test** GET/POST, PATCH/DELETE, OPTIONS, actuator, path variations, routes không khớp chain và những endpoint có nhiều chain overlap.


## 13. `@ConfigurationProperties` và binding cấu hình có kiểu

Một dự án có nhiều thông số AS nên gom vào **typed configuration** thay vì rải nhiều `@Value`:

```yaml
acme:
  security:
    introspection:
      uri: https://auth.example.com/oauth2/introspect
      client-id: orders-rs
      client-secret: ${AS_INTROSPECTION_CLIENT_SECRET}
      expected-issuer: https://auth.example.com
      expected-audience: https://api.example.com/orders
      connect-timeout: 2s
      read-timeout: 3s
```

Khai báo một configuration record:

```java
import java.net.URI;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "acme.security.introspection")
public record IntrospectionSettings(
    URI uri,
    String clientId,
    String clientSecret,
    String expectedIssuer,
    String expectedAudience,
    Duration connectTimeout,
    Duration readTimeout
) {}
```

Đăng ký property binding:

```java
@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(IntrospectionSettings.class)
class OrdersBeanConfiguration {
    // Bean methods inject IntrospectionSettings qua tham số.
}
```

**Lợi ích:**

- Có **một nguồn cấu hình có kiểu**, dễ xác minh giữa môi trường.
- Dễ thêm validation bắt buộc cho URI/credentials/audience.
- Bean không phải hardcode URI hoặc đọc biến môi trường trực tiếp nhiều nơi.
- Có thể test properties của staging/prod khác nhau.
- Tên keys rõ và giữ thuộc tính về timeout/security.

**Đặc biệt:** `record.toString()` có thể tự in **`clientSecret`**. Không log `IntrospectionSettings`, raw configuration/environment hoặc full failure diagnostics chứa secret.

### Fail-fast validation

Cân nhắc Bean Validation hoặc validate bằng factory bean:

```text
REJECT STARTUP if:
  uri is absent or not an approved HTTPS URL
  OR clientId/clientSecret required by the AS contract are empty
  OR expectedIssuer/expectedAudience are missing
  OR readTimeout/connectTimeout not within approved bounds
```

Giới hạn cho phép và phương thức xác thực cần tùy cấu hình thực tế. Không thêm secret test mặc định vào production chỉ để context khởi động thành công.

## 14. Validation issuer và audience: không tự có khi chỉ map `scope`

AS có thể trả:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "sub": "user-123",
  "client_id": "orders-bff",
  "scope": "orders:read",
  "exp": 1924992000,
  "tenant_id": "tenant-a"
}
```

Spring Security map `scope=orders:read` thành authority `SCOPE_orders:read`. Nhưng **authority này không đủ chứng minh token được cấp cho Orders API**.

### Điều kiện tối thiểu

```text
valid_for_orders =
    authenticated_introspection_from_trusted_as
    AND active is strictly true
    AND expected issuer/trust context
    AND audience includes Orders API
    AND token within validity period
    AND sender proof valid when token bound
    AND appropriate scope
    AND tenant and domain ACL match
```

RFC 7662 chỉ yêu cầu `active` trong introspection response thành công; `iss`, `aud`, `exp` và extension `tenant_id` **không phải trường bắt buộc trong mọi response**. Vì vậy **AS và RS phải có hợp đồng metadata rõ ràng**:

| Metadata | Nếu RS cần mà AS không cung cấp | Không nên làm |
|---|---|---|
| `iss` | Dùng nguồn trust anchor AS đã cấu hình hoặc từ chối theo contract | Tin issuer do caller khai |
| `aud` | Từ chối nếu không có bằng chứng token dành cho RS | Mặc định mọi audience |
| `exp` | Áp policy lifetime/cache đặc biệt hoặc từ chối theo contract | Cache token vô hạn |
| `tenant_id` | Bổ sung nguồn tenant binding đáng tin hoặc từ chối | Tin `X-Tenant` từ Internet |
| `cnf` với token sender-constrained | Không cho phép trên route yêu cầu binding | Hạ xuống bearer thuần |
| `scope` | Không tạo quyền yêu cầu không có trong metadata | Tự cấp `SCOPE_orders:read` |

## 15. Wrapper `OpaqueTokenIntrospector`: AS trước, resource policy sau

Một cách tùy biến an toàn là **ủy quyền đến introspector chuẩn** rồi kiểm tra claims:

```java
import java.util.Collection;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class ResourceBoundIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedIssuer;
    private final String expectedAudience;

    public ResourceBoundIntrospector(
        OpaqueTokenIntrospector delegate,
        String expectedIssuer,
        String expectedAudience
    ) {
        this.delegate = delegate;
        this.expectedIssuer = expectedIssuer;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Delegate đã thực hiện authenticated introspection trước.
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);

        Object issuer = principal.getAttribute("iss");
        if (!(issuer instanceof String value)
                || !expectedIssuer.equals(value)) {
            throw new BadOpaqueTokenException("Issuer policy mismatch");
        }

        Object audience = principal.getAttribute("aud");
        if (!containsAudience(audience, expectedAudience)) {
            throw new BadOpaqueTokenException("Audience policy mismatch");
        }

        return principal;
    }

    private static boolean containsAudience(Object actual, String expected) {
        if (actual instanceof String value) {
            return expected.equals(value);
        }
        if (actual instanceof Collection<?> values) {
            return values.stream().anyMatch(expected::equals);
        }
        return false;
    }
}
```

**Điểm an toàn:** Khi delegate ném exception do token không active hoặc AS không xác minh được, wrapper **không trả principal**. Khi issuer/audience sai, wrapper ném `BadOpaqueTokenException` thay vì giữ authority đã map.

**Giới hạn của ví dụ:** Wrapper chưa tự enforce `exp`, `nbf`, tenant, sender constraint/`cnf` và ACL. Các checks này phải được thiết kế theo hợp đồng AS–RS và kiểm thử riêng. Nếu AS không công bố `iss` nhưng trust anchor đã được cố định bằng AS endpoint xác thực và API contract, có thể xây policy khác; không sửa check bằng `if (issuer == null) allow` tùy tiện.

### Tránh leak trong exception

Không đưa raw token, `client_secret`, `sub` hay nguyên introspection response vào message của `BadOpaqueTokenException`. Chỉ ghi error category và correlation ID trong audit riêng.

## 16. Compose bean một cách nhất quán

Đoạn này ghép `IntrospectionSettings` và `ResourceBoundIntrospector` từ các mục trên:

```java
@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(IntrospectionSettings.class)
public class OrdersResourceServerBeans {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
        IntrospectionSettings settings
    ) {
        OpaqueTokenIntrospector delegate =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(settings.uri().toString())
                .clientId(settings.clientId())
                .clientSecret(settings.clientSecret())
                .build();

        return new ResourceBoundIntrospector(
            delegate,
            settings.expectedIssuer(),
            settings.expectedAudience()
        );
    }

    @Bean
    SecurityFilterChain api(
        HttpSecurity http,
        OpaqueTokenIntrospector introspector
    ) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque ->
                    opaque.introspector(introspector)
                )
            );
        return http.build();
    }
}
```

Các imports đã xuất hiện ở ví dụ trước. **Đây là một cách wiring hoàn chỉnh về mặt cấu trúc**, nhưng cần bổ sung domain authorization, validation cho các claims khác, actuator/health policy và secure transport phù hợp ứng dụng. Không đăng ký hai bean cùng chức năng nếu không định nghĩa rõ precedence.

**Chuỗi xử lý mong muốn:**

```text
Bearer token T
  -> ResourceBoundIntrospector
    -> SpringOpaqueTokenIntrospector
      -> AS authenticated introspection
      -> active check, AS token metadata
    -> issuer/audience validation
  -> OAuth2AuthenticatedPrincipal + SCOPE_ authorities
  -> HTTP / method security
  -> tenant / ownership ACL
```

## 17. HTTP client bean và thời gian chờ introspection

Đường introspection là network dependency. Nếu AS chậm, một RS có thể cạn thread pool/connections trước khi ứng dụng kịp trả lỗi. Có thể giới hạn:

- **Connect timeout**: thời gian chờ tạo kết nối.
- **Read timeout**: thời gian chờ dữ liệu phản hồi.
- **Overall request budget**: tổng thời gian API có thể tiêu cho xác thực.
- **Concurrency cap / bulkhead**: số request cùng lúc gọi AS.
- **Retry budget**: số lần thử và tổng thời gian, có backoff/jitter khi phù hợp.
- **Circuit breaker**: ngăn quá tải dây chuyền, **không cho phép token khi AS lỗi**.

Ví dụ `2s` kết nối và `3s` chờ đọc chỉ là **mẫu**; cần đo AS p95/p99 và SLO thật.

### Biến thể Spring Security 7.1+ với `RestClient`

**`RestClientOpaqueTokenIntrospector`** xuất hiện từ **Spring Security 7.1** và dùng `RestClient`. Ví dụ này **thay thế** `opaqueTokenIntrospector` ở mục 16, không nên tạo đồng thời hai beans cùng type mà không chỉ định cách chọn:

```java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.security.oauth2.server.resource.introspection.RestClientOpaqueTokenIntrospector;
import org.springframework.web.client.RestClient;

@Bean
OpaqueTokenIntrospector introspectorWithTimeouts(
    IntrospectionSettings settings
) {
    var factory = new SimpleClientHttpRequestFactory();
    factory.setConnectTimeout(settings.connectTimeout());
    factory.setReadTimeout(settings.readTimeout());

    RestClient client = RestClient.builder()
        .requestFactory(factory)
        .defaultHeaders(headers ->
            headers.setBasicAuth(
                settings.clientId(),
                settings.clientSecret()
            )
        )
        .build();

    OpaqueTokenIntrospector delegate =
        new RestClientOpaqueTokenIntrospector(
            settings.uri().toString(), client
        );

    return new ResourceBoundIntrospector(
        delegate,
        settings.expectedIssuer(),
        settings.expectedAudience()
    );
}
```

**Version guard:** Class `RestClientOpaqueTokenIntrospector` không có trong Spring Security 6.x/7.0. Với các phiên bản trước, dùng `SpringOpaqueTokenIntrospector` và `RestOperations`/`RestTemplate` theo API của phiên bản; những constructor cũ có thể deprecated trên các bản mới.

### Không vô tình gửi credential đến host khác

HTTP client phải xác minh TLS server certificate và hostname. Không dùng “trust all”, không redirect chuyển `Authorization: Basic` và raw token tới host do caller/AS response không đáng tin tùy ý. Nếu AS dùng mTLS, quản lý client cert/truststore theo policy riêng.

## 18. Tài nguyên và retry budget khi AS chậm

Giả sử Orders API nhận:

```text
Incoming API requests:       10,000 requests/giây
Introspection cache miss:    30%
AS calls trước retry:        3,000 requests/giây

Nếu mỗi request retry thêm 2 lần (tổng 3 attempts):
    AS calls có thể tăng tới ~9,000 requests/giây
```

Đây là ví dụ tải minh họa, chưa kể stampede, client retries và traffic bất thường. Khi AS đã quá tải, retry không giới hạn thường làm tình hình xấu hơn.

### Nguyên tắc

1. Rate limit ở RS edge trước khi introspect token random hàng loạt.
2. Giới hạn concurrency; không cấp quyền khi circuit breaker mở.
3. Có retry hữu hạn với backoff khi **request thật sự còn ngân sách**.
4. Không retry `active:false`: đó là quyết định đã được xác minh.
5. Single-flight theo cùng token/context giúp giảm stampede nhưng không giải quyết scan token unique.
6. Không coi timeout/HTTP 5xx/429 là `active:false`.
7. Không log request body `token=...` trong retry/circuit breaker diagnostics.

**Availability không được mua bằng cách đánh đổi authentication correctness.**

## 19. Error handlers: 401, 403 và lỗi phụ thuộc

| Trường hợp | Bằng chứng | Kết quả thường phù hợp |
|---|---|---|
| Không có Bearer trên protected route | Chưa authenticated | 401 + Bearer challenge |
| Bearer malformed | Credential sai định dạng | 400/401 tùy contract |
| AS trả `active:false` | Token verified inactive | 401 `invalid_token` |
| Token active nhưng scope thiếu | Authenticated, authorization denied | 403 `insufficient_scope` |
| Token có scope nhưng sai audience | Token không dành cho RS | Deny, thường 401 theo policy |
| Token đủ scope nhưng sai owner/tenant | Không có quyền trên resource | 403 hoặc 404 theo policy |
| AS timeout/5xx khi cache miss | Unknown | Fail closed, có thể 503 |
| RS credential introspection không hợp lệ | Lỗi RS–AS | Không tự kết luận token expired |
| Introspection response sai schema | Không có dữ liệu tin cậy | Deny, phân loại protocol error |

Spring Security có những handler cho Bearer resource servers, ví dụ `BearerTokenAuthenticationEntryPoint` và `BearerTokenAccessDeniedHandler`. Có thể định nghĩa thành bean:

```java
@Bean
BearerTokenAuthenticationEntryPoint bearerEntryPoint() {
    return new BearerTokenAuthenticationEntryPoint();
}

@Bean
BearerTokenAccessDeniedHandler bearerDeniedHandler() {
    return new BearerTokenAccessDeniedHandler();
}
```

Sau đó **inject qua tham số method** vào chain và wire:

```java
http.exceptionHandling(ex -> ex
    .authenticationEntryPoint(bearerEntryPoint)
    .accessDeniedHandler(bearerDeniedHandler)
);
```

**Quan trọng:** Chỉ định nghĩa handler bean **không chắc sẽ thay handler cho mọi chain**; wiring phải rõ. Muốn trả **503 riêng cho AS timeout**, cần phân loại exception đáng tin ở dependency và đăng ký handler phù hợp phiên bản. **Không biến lỗi AS thành principal valid để ép HTTP 200**.

Tránh trả nguyên introspection response, expected scopes nhạy cảm, token hoặc client secret trong response lỗi.

## 20. Không tự sinh principal khi không có bằng chứng `active`

Introspection RFC 7662 có thể trả:

```json
{"active": true, "scope": "orders:read"}
```

hoặc:

```json
{"active": false}
```

**`active:false` không nhất thiết nghĩa token expired**; có thể là unknown, revoked hoặc caller không được phép introspect trong ngữ cảnh đó.

### Anti-pattern cực kỳ nguy hiểm

```java
// KHÔNG AN TOÀN:
@Bean
OpaqueTokenIntrospector allowAnyToken() {
    return token -> new DefaultOAuth2AuthenticatedPrincipal(
        "fake-subject",
        Map.of("sub", "fake-subject"),
        List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
    );
}
```

Hàm trên **cấp quyền với mọi chuỗi token**, kể cả token ngẫu nhiên chưa từng được AS phát hành. Đây là authentication bypass.

**Đúng:** Tạo bean gọi `delegate.introspect(token)` trước; nếu delegate ném exception, không có `Authentication` hợp lệ. Cache chỉ được giữ metadata **đã xác minh** trong TTL/contract phù hợp.

## 21. Bean authority mapping từ metadata tin cậy

Theo cấu hình opaque mặc định, một AS response:

```json
{
  "active": true,
  "scope": "orders:read orders:write"
}
```

thường tạo:

```text
SCOPE_orders:read
SCOPE_orders:write
```

Đừng dùng `hasRole("orders:read")` để kiểm tra scope: `hasRole` mặc định có nghĩa role prefix `ROLE_`, không phải `SCOPE_`.

### Thêm role ứng dụng bằng allowlist

Nếu AS thực sự có extension claim `app_role` đáng tin, có thể wrap:

```java
import java.util.LinkedHashSet;
import java.util.Set;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersRoleMapper implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;

    public OrdersRoleMapper(OpaqueTokenIntrospector delegate) {
        this.delegate = delegate;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
        Set<GrantedAuthority> authorities =
            new LinkedHashSet<>(principal.getAuthorities());

        if ("orders_auditor".equals(principal.getAttribute("app_role"))) {
            authorities.add(
                new SimpleGrantedAuthority("ROLE_ORDERS_AUDITOR"));
        }

        return new DefaultOAuth2AuthenticatedPrincipal(
            principal.getName(), principal.getAttributes(), authorities
        );
    }
}
```

**Không làm:**

```java
// KHÔNG AN TOÀN nếu không có contract/allowlist:
new SimpleGrantedAuthority("ROLE_" + principal.getAttribute("role"))
```

Vì `role=superadmin` trong metadata chưa được issuer/tenant-specific policy chấp thuận có thể biến thành quyền toàn cục. Nếu role theo tenant, nên kiểm tra **tenant-aware business policy** thay vì tạo `ROLE_ADMIN` áp toàn bộ hệ thống.

## 22. Authentication converter là extension point khác introspector

Spring Security có thể cho phép tùy biến **`OpaqueTokenAuthenticationConverter`**, chuyển cặp raw token và `OAuth2AuthenticatedPrincipal` **đã xác minh** thành một `Authentication` thích hợp.

| Extension point | Input | Output | Dùng khi |
|---|---|---|---|
| `OpaqueTokenIntrospector` | Token string | Authenticated principal/metadata | Gọi AS, validate, mapping attributes |
| `OpaqueTokenAuthenticationConverter` | Token + principal đã được xác minh | `Authentication` | Custom authentication representation |
| `AuthorizationManager` | Authentication + request/method context | Access decision | Scope/route/method authorization |
| `OrderAccessPolicy` | Principal + Order/tenant | Decision | Object-level ACL |

**Converter không được trả authentication thành công nếu introspection thất bại.** Khi mục tiêu chỉ là bổ sung vài authorities, wrapper introspector thường đơn giản hơn.

**Version caveat:** Vị trí DSL/bean wiring converter thay đổi theo Spring Security release. Kiểm tra API của version dự án và test để xác nhận converter thực sự được dùng; không tạo bean rồi giả định chắc chắn framework tự tìm thấy.

## 23. Sender-constrained token và `cnf`: không chỉ sửa một bean

AS có thể phát access token bound với **mTLS certificate** theo RFC 8705 hoặc **DPoP key** theo RFC 9449. Introspection có thể cung cấp:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "cnf": {
    "x5t#S256": "<base64url-sha256-der-client-certificate>"
  }
}
```

**Kiểm tra token** và **chứng minh sender possession** là hai việc:

1. Introspector gọi AS, nhận `active`, `cnf` và metadata.
2. RS xác minh proof ở **request hiện tại**:
   - mTLS: client certificate được TLS stack xác minh, so SHA-256 **DER của chứng chỉ** với `cnf.x5t#S256`.
   - DPoP: signature, `htm`/`htu`/`iat`/`jti`/nonce khi profile yêu cầu và `cnf.jkt`.
3. Nếu proof sai/missing, **không cho phép**, dù token active và scope đúng.

**`OpaqueTokenIntrospector#introspect(String token)` không có trực tiếp TLS peer certificate hoặc đầy đủ HTTP request context.** Cần gateway/filter/authorization integration phù hợp; **không chấp nhận `X-Client-Cert` tự khai** làm proof.

## 24. Cấu hình secrets, profiles và rotation

### Secret injection qua môi trường

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${AS_INTROSPECTION_URI}
          client-id: ${RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${RS_INTROSPECTION_CLIENT_SECRET}
```

Các biểu thức trên là **placeholders**; production dùng secret manager/platform secrets có quyền truy cập/rotation rõ.

### Cần phân biệt ba lifecycle

| Thao tác | Đối tượng | Không nên suy |
|---|---|---|
| Rotate RS introspection secret | Credential RS → AS | Không mặc định thu hồi mọi access token |
| Rotate TLS client certificate RS | Xác thực workload/channel RS → AS | Không tự thay access-token binding của client → RS |
| Revoke OAuth access token | Credential đang được client dùng | Có thể chưa được mọi RS thấy ngay nếu cached |
| Rotate AS endpoint/issuer | Trust anchor và metadata | Không chỉ đổi URL mà không validate security contract |

**Profiles:** `application-dev.yml`, staging/prod có thể dùng AS endpoint và credentials khác. Cần test **production không bao giờ bật fake allow-all introspector** qua profile hoặc condition ngẫu nhiên.

**Không ghi raw secret** vào startup logs, exception, config dumps, APM hay incident tickets. Khi lỗi, log `missing_secret`, `introspection_caller_auth_failed`, correlation ID thay vì secret.

## 25. Introspection caching và revocation window

Một cache dương có thể giảm AS traffic, nhưng tạo cửa sổ token đã revoke vẫn được RS xem là active:

```text
10:00:00  RS introspect T -> active:true; cache 30s
10:00:06  AS revoke T
10:00:15  RS có thể vẫn dùng cached metadata T
10:00:30  Cache hết TTL
10:00:31  RS introspect T -> active:false
```

**Introspector standard không đồng nghĩa có distributed cache/revocation solution**. Nếu thêm cache bean/wrapper, phải viết contract và test riêng.

### Chính sách cache an toàn

- Cache **chỉ metadata được AS xác minh**, không cache raw HTTP response từ nguồn không tin cậy.
- Positive TTL nhỏ theo threat model, **không vượt `exp`** tin cậy.
- Không dùng cache stale quá TTL chỉ vì AS timeout.
- Cache key gồm issuer, RS identity, tenant/audience, policy version **khi cần theo response contract**.
- Không dùng raw Bearer token làm Redis key hoặc log; cân nhắc HMAC fingerprint với key riêng.
- Cache giữ `scope`, `aud`, `exp`, `cnf` khi policy cần.
- Request mới với mTLS/DPoP bound token **vẫn xác minh proof**, dù cache hit.
- Đổi scope/role policy hoặc tenant membership phải invalidating theo chính sách.
- Theo dõi delay từ AS revoke tới **RS thực tế từ chối**.

### TTL mẫu

```text
positive_ttl = max(0, min(
    configured_max_ttl,
    trusted_exp - trusted_now - safety_margin
))
```

Nếu AS không trả `exp`, dùng TTL bảo thủ theo hợp đồng hoặc từ chối caching trong policy nhạy cảm. Đừng kéo dài lifetime tự suy đoán.

## 26. Khi AS không khả dụng: fail closed

Một service phải phân biệt ba trạng thái:

| Trạng thái | Bằng chứng | Hành động |
|---|---|---|
| **Verified valid** | `active:true`, metadata/trust policy đạt | Tiếp tục scope và domain ACL |
| **Verified invalid** | `active:false`, issuer/aud/exp sai | Deny |
| **Unknown** | AS timeout/HTTP 5xx/429, response sai, cache miss | **Deny/fail closed**, có thể 503 |

### Anti-pattern

```java
// KHÔNG AN TOÀN:
try {
    return delegate.introspect(token);
} catch (Exception e) {
    return principalWithReadScope(); // biến AS outage thành auth bypass
}
```

Hoặc sửa filter chain:

```java
// KHÔNG AN TOÀN:
.anyRequest().permitAll()
```

để “giải quyết lỗi 401”. Hậu quả là biến outage của AS thành cửa sổ kẻ tấn công có thể dùng token không hợp lệ.

**Resilience đúng:** timeout, bulkhead, retry budget, cache verified còn TTL, circuit breaker chỉ giảm tải, observability và AS capacity planning. Không có bằng chứng hợp lệ thì không cấp quyền.

### Cache có hiệu lực lúc AS lỗi

Có thể sử dụng cached result **đã xác minh và còn trong TTL**, nếu chính sách cho phép, nhưng không dùng sau `exp`, không bỏ qua sender proof, không tự gia hạn TTL theo số lần timeout.


## 27. Method security và domain authorization dưới bean configuration

HTTP authorization chặn theo route, nhưng domain logic có thể được gọi từ nhiều controllers, event listeners hoặc service khác. Spring Security hỗ trợ **method authorization** với `@EnableMethodSecurity` và `@PreAuthorize`.

```java
@Configuration(proxyBeanMethods = false)
@EnableMethodSecurity
class MethodSecurityConfiguration {}

@Service
class OrdersService {

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public OrderDto getOrder(String orderId) {
        // Gọi domain policy/check ownership trước khi trả dữ liệu.
        return loadOnlyOrderAuthorizedForCurrentPrincipal(orderId);
    }
}
```

`OrderDto` và `loadOnlyOrderAuthorizedForCurrentPrincipal` là **domain placeholders** cần được implement. `@PreAuthorize` tự nó chỉ kiểm tra scope, không mặc định biết user có quyền xem order ID này hay không.

### Object-level authorization qua policy bean

```java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:read') " +
    "and @orderPolicy.canRead(authentication, #orderId)"
)
public OrderDto getOrder(String orderId) {
    return orderRepository.getOrderVisibleForCurrentPrincipal(orderId);
}
```

`orderPolicy` là bean do ứng dụng định nghĩa, kiểm tra principal/tenant/ownership trong nguồn tin cậy. Đừng suy tenant từ `X-Tenant` do client gửi, trừ khi đã đối chiếu với principal policy. Đặc biệt với **client credentials grant**, `sub` có thể không đại diện người dùng; business policy cần hiểu `client_id` và workload identity.

### Lưu ý proxy/self-invocation

Method security dựa trên interception/proxy có thể bị bỏ qua khi gọi method bên trong cùng bean qua `this.method()`. Cần thiết kế bean boundaries, test method-level và kiểm soát quyền ở tầng dữ liệu khi cần.

## 28. Logging và metrics: debug được mà không leak token

Các custom beans dễ chứa đoạn:

```java
log.info("introspect token={}", token); // KHÔNG AN TOÀN
log.debug("introspection config={}", settings); // có clientSecret!
```

Token có thể còn hiệu lực; introspection settings có thể chứa credential của RS. Cả hai không được xuất vào logs/traces/APM.

### Audit event nên ghi

```json
{
  "event": "oauth.introspection.result",
  "resource_server": "orders-rs",
  "issuer_id": "auth-main",
  "outcome": "verified_inactive",
  "duration_ms": 23,
  "request_id": "req-e12d"
}
```

Nếu AS timeout, `outcome` nên là `dependency_unavailable`, **không** tự đặt `expired`. `active:false` không nhất thiết có nghĩa expired.

### Metrics có ích

| Metric | Tác dụng |
|---|---|
| `introspection_requests_total` | Đếm AS calls theo RS/caller |
| `introspection_latency_seconds` | Phát hiện p95/p99 tăng |
| `introspection_invalid_total` | Token verified inactive |
| `introspection_unknown_total` | Dependency/timeouts/protocol errors |
| `api_authorization_denied_total` | 403 thiếu scope/domain ACL |
| `introspection_cache_hit_ratio` | Hiểu cache giảm tải AS |
| `revocation_enforcement_delay` | Thời gian RS bắt đầu từ chối token revoked |
| `introspection_caller_auth_failure_total` | RS credential sai/hết hạn |
| `sender_constraint_failure_total` | mTLS/DPoP mismatch |

**Không dùng access token, refresh token, `Authorization` header, `client_secret` hoặc HMAC fingerprint full làm metric labels**: rò bí mật và cardinality cực cao.

## 29. Unit/MockMvc test với `opaqueToken()`

Spring Security Test hỗ trợ `SecurityMockMvcRequestPostProcessors.opaqueToken()`:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void readScopeCanPassHttpRule() throws Exception {
    mockMvc.perform(get("/api/orders/42")
        .with(opaqueToken()
            .authorities(
                new SimpleGrantedAuthority("SCOPE_orders:read")
            )
        )
    ).andExpect(status().isOk());
}

@Test
void billingScopeCannotReadOrders() throws Exception {
    mockMvc.perform(get("/api/orders/42")
        .with(opaqueToken()
            .authorities(
                new SimpleGrantedAuthority("SCOPE_billing:read")
            )
        )
    ).andExpect(status().isForbidden());
}
```

**Đoạn code giả định controller fixture và Domain ACL cho phép GET Order 42** với principal trong test; nếu không có fixture, expected 200 không phù hợp. Test này chủ yếu kiểm tra **HTTP authorization rules**, không gọi AS.

### Giới hạn

`opaqueToken()` **tạo một Authentication mô phỏng**, không chứng minh:

- Introspection URI đúng.
- `clientSecret` đúng và không leak.
- AS trả `active:true`.
- Wrapper kiểm tra issuer/audience chạy.
- TLS verification và dependency timeout hoạt động.
- Cache/revocation được cập nhật.
- Multi-bean configuration chọn đúng introspector.

Cần integration tests riêng cho **raw Bearer header → filter → introspector → AS stub**.

## 30. Kiểm thử bean wiring với raw Bearer header

Một integration test có thể dùng AS mock (ví dụ HTTP stub nội bộ) hoặc **test-specific `OpaqueTokenIntrospector`** injected vào chain, sau đó gửi request:

```http
GET /api/orders/42 HTTP/1.1
Authorization: Bearer opaque-test-token
```

Nếu dùng mock introspector, cần xác nhận phương thức `introspect("opaque-test-token")` thực sự được gọi.

### Pseudocode test

```java
// PSEUDOCODE: cần @SpringBootTest, @AutoConfigureMockMvc,
// mock/test configuration, controller fixture và imports thích hợp.

@Test
void apiUsesConfiguredIntrospectorBean() throws Exception {
    when(testIntrospector.introspect("opaque-test-token"))
        .thenReturn(principalWithScopeAndAudience(
            "orders:read", "https://api.example.com/orders"
        ));

    mockMvc.perform(get("/api/orders/42")
        .header("Authorization", "Bearer opaque-test-token"))
        .andExpect(status().isOk());

    verify(testIntrospector).introspect("opaque-test-token");
}
```

**Đây là khung test minh họa**, không phải phương thức có sẵn tên `principalWithScopeAndAudience`. Test-specific introspector phải được đăng ký sao cho không tạo hai beans cùng type thiếu qualifier; nếu dùng Spring Boot/Spring Test version mới, có thể có annotation mock bean khác so với version cũ.

### Test thật với AS stub

Để kiểm tra HTTP client và response parsing, AS stub phải trả:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": "https://api.example.com/orders",
  "scope": "orders:read",
  "exp": 1924992000
}
```

và các biến thể:

```json
{"active": false}
```

```json
{"active": "true", "scope": "orders:read"}
```

**Lưu ý `exp`:** Timestamp ví dụ phải nằm trong tương lai so với fake clock của test; không hardcode một thời điểm trong quá khứ rồi mong 200. Test cần clock và fixture nhất quán. Với malformed `active`, không được biến chuỗi `"true"` thành boolean true rồi cho phép.

## 31. Kiểm tra bean precedence bằng integration tests

Một số dự án dùng Spring Boot properties, một custom introspector và một `SecurityFilterChain` có DSL explicit, dẫn tới việc khó biết **bean nào thực sự được dùng**.

**Những assertions cần có:**

1. App khởi động đúng profile với **endpoint/credential AS mong đợi**.
2. `SecurityFilterChain` được đăng ký và match routes cần bảo vệ.
3. Bean `OpaqueTokenIntrospector` được chọn đúng nếu có nhiều implementations.
4. DSL `.introspector(X)` gọi **X**, không gọi nhầm Y.
5. Wrapper issuer/audience validation thực sự được chạy.
6. Khi AS inactive, Spring không tạo authenticated principal.
7. Khi AS timeout/malformed, Spring không cấp quyền; HTTP outcome được phân loại.
8. Khi có fallback chain, mọi routes đều nằm dưới một policy chủ đích.
9. Production profile không thể bật test `allowAnyToken` bean.
10. Condition/bean graph vẫn đạt kỳ vọng sau nâng Spring Boot/Spring Security.

**Một cách test hữu ích:** tạo hai mock AS với URI khác nhau trong staging, đặt token chỉ active ở AS được phép và kiểm tra service **không đi tới endpoint còn lại**. Đừng dùng token production.

### Actuator/bean diagnostics

Có thể dùng bean graph/auto-configuration condition report trong môi trường được bảo vệ, nhưng **không mở actuator bean/config endpoints công khai** chỉ để debug; các endpoint này có thể tiết lộ cấu trúc, property names và thông tin hạ tầng.

## 32. Ma trận 80 trường hợp kiểm thử cấu hình bean

Các trường hợp dưới đây là kế hoạch test gợi ý. Một số HTTP statuses/phạm vi phụ thuộc contract của ứng dụng; **luôn assert không có business side effect khi không đủ quyền**.

| # | Tình huống | Kết quả kỳ vọng |
|---:|---|---|
| 1 | Chỉ properties, không custom beans | Boot tạo Resource Server theo auto-config phù hợp |
| 2 | Custom `SecurityFilterChain` có `opaqueToken` | Đúng Bearer introspection |
| 3 | Custom chain quên `opaqueToken` | Test phát hiện Bearer authentication không hoạt động |
| 4 | Custom introspector bean gọi delegate | AS được gọi và metadata được xác minh |
| 5 | Custom introspector trả principal không gọi delegate | Security test fail |
| 6 | Properties AS-A, DSL explicit introspector AS-B | Test phát hiện đúng bean/URI được chọn |
| 7 | Hai introspectors không qualifier | Context fail rõ hoặc lựa chọn được định nghĩa |
| 8 | `@Qualifier("ordersIntrospector")` | Orders chain gọi AS Orders |
| 9 | `@Qualifier("billingIntrospector")` | Billing chain gọi AS Billing |
| 10 | Chain rộng đứng trước chain hẹp | Test phát hiện route sai policy |
| 11 | Một route không khớp chain nào | Không được bỏ qua bảo vệ |
| 12 | Fallback deny chain bị xóa | Test phát hiện route uncovered |
| 13 | `GET /api/orders/**` có `orders:read` | Qua coarse-grained rule |
| 14 | GET chỉ có `billing:read` | 403 khi token valid |
| 15 | POST chỉ có read scope | 403 |
| 16 | POST có write scope | Qua coarse-grained rule |
| 17 | PATCH/DELETE không có rule | Deny theo policy |
| 18 | `scope=admin` | Không tự có `ROLE_ADMIN` |
| 19 | Token có `active:false` | 401 và không business side effect |
| 20 | Token expired | Deny |
| 21 | Token revoked | Deny theo AS/cache SLO |
| 22 | AS response `active:"true"` | Không chấp nhận |
| 23 | AS response thiếu `active` | Không tạo principal hợp lệ |
| 24 | AS response malformed JSON | Fail closed |
| 25 | AS response quá lớn | Bounded response/deny |
| 26 | AS timeout và cache miss | Fail closed, có thể 503 |
| 27 | AS HTTP 503 | Fail closed |
| 28 | AS HTTP 429 | Backpressure, không cấp quyền |
| 29 | AS từ chối RS introspection credential | Không suy user token expired |
| 30 | HTTPS endpoint bị đổi sang HTTP | Policy test chặn |
| 31 | AS hostname cert không đáng tin | TLS verify từ chối |
| 32 | Redirect tới host attacker | Không gửi token/RS credential |
| 33 | Client secret thiếu ở startup | Fail fast, không fallback |
| 34 | Secret ghi vào config dump | Redaction test fail |
| 35 | Wrong `iss` trong introspection response | Wrapper deny |
| 36 | Missing `iss` theo contract | Deny hoặc trust-anchor policy rõ |
| 37 | Wrong `aud` | Wrapper deny |
| 38 | Missing `aud` theo contract | Deny |
| 39 | `aud` array bao gồm Orders API | Wrapper tiếp tục policy |
| 40 | `aud` array không bao gồm Orders API | Deny |
| 41 | `exp` quá hạn | Deny |
| 42 | `nbf` trong tương lai khi profile yêu cầu | Deny |
| 43 | Token đúng scope nhưng tenant sai | Domain ACL deny |
| 44 | User chưa sở hữu Order 42 | Domain ACL deny |
| 45 | Client credentials token không có user subject | Workload policy kiểm tra đúng |
| 46 | Request gửi `X-Role=ADMIN` | Không thêm ROLE_ADMIN |
| 47 | Request gửi `X-Scope=orders:write` | Không thêm scope |
| 48 | `app_role` là giá trị không allowlist | Không thêm authority mới |
| 49 | Extension claim sai type | Không tăng quyền |
| 50 | Role mapping từ issuer khác | Không dùng sai trust context |
| 51 | Servlet app dùng reactive introspector type | Test architecture/wiring fail |
| 52 | WebFlux app dùng blocking introspector | Test phát hiện sự không phù hợp |
| 53 | `@Configuration(proxyBeanMethods=false)` gọi bean factory trực tiếp | Test phát hiện instance không qua DI |
| 54 | HTTP client timeout config không được áp dụng | Integration test deadline fail |
| 55 | AS outage gây retry storm | Retry budget chặn |
| 56 | Cache miss storm cùng token | Single-flight/budget phù hợp |
| 57 | Invalid token flood nhiều keys | Rate/size limits ngăn DoS |
| 58 | Cache dương vượt `exp` | Không cấp quyền |
| 59 | Revoked token vẫn cached active | Đo enforcement lag theo SLO |
| 60 | Cache trộn metadata issuer A/B | Không dùng chéo |
| 61 | Cache trộn tenant A/B | Không dùng chéo |
| 62 | Cache dùng raw token key rồi log Redis key | Security test fail |
| 63 | AS outage rồi retry từ stale cache hết TTL | Không cấp quyền |
| 64 | mTLS-bound token dùng cert khác | Deny dù `active:true` |
| 65 | DPoP-bound token thiếu proof | Deny |
| 66 | HTTP header `X-Client-Cert` giả | Không xem là TLS proof |
| 67 | CSRF/cookie-based app bị tắt CSRF bừa | Security test fail |
| 68 | Health endpoint vô tình lộ actuator details | Policy test fail |
| 69 | `@PreAuthorize` không được bật | Test method security fail |
| 70 | Self-invocation bỏ qua method interceptor | Test phát hiện domain bypass |
| 71 | `opaqueToken()` test pass nhưng URI sai | Raw-header/AS-stub test bắt lỗi |
| 72 | Mock principal unit test pass nhưng delegate trả inactive | AS-stub test bắt lỗi |
| 73 | Upgrade version không còn API introspector cũ | Compile/integration test phát hiện |
| 74 | `RestClientOpaqueTokenIntrospector` trên Spring Security trước 7.1 | Không dùng class chưa có |
| 75 | Test factor authority không phải scope | Không nhầm `FACTOR_*` với `SCOPE_` |
| 76 | Logs/trace chứa `Authorization: Bearer` | Redaction test fail |
| 77 | Logs/trace chứa RS Basic secret | Redaction test fail |
| 78 | Token invalid vẫn có handler side effect | Security integration test fail |
| 79 | AS hồi phục sau outage | Xác minh trở lại và không dùng stale |
| 80 | Prod profile bật fake `allowAnyToken` bean | Startup/security test chặn |

**Đối với test âm quan trọng**, assert: HTTP response không lộ dữ liệu nhạy cảm, domain handler không commit side effect, không có raw token/secret trong logs và custom bean không tự tạo `Authentication` hợp lệ.

## 33. Test case Given–When–Then: có scope nhưng audience sai

```text
Given:
  RS Orders yêu cầu scope orders:read
  Expected audience là https://api.example.com/orders
  AS mock trả:
    active:true
    scope:orders:read
    aud:https://api.example.com/billing
    iss:https://auth.example.com

When:
  Client gửi Authorization: Bearer opaque-test
  Custom SecurityFilterChain gọi ResourceBoundIntrospector
  Delegate introspect qua AS mock

Then:
  ResourceBoundIntrospector từ chối audience mismatch
  Không tạo authentication được dùng để đọc Orders
  GET /api/orders/42 không trả order data
  Không có business handler side effect
  HTTP/logs không chứa raw token hoặc AS client secret
```

**Ý nghĩa:** `SCOPE_orders:read` chưa đủ nếu token dành cho resource khác. Bài test đồng thời xác minh **bean đang được wire**, không chỉ một method `hasAuthority` hoạt động.

## 34. Case study: chuyển từ properties-only sang bean configuration

### Giai đoạn A — Triển khai ban đầu

Một API chỉ có:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/introspect
          client-id: orders-rs
          client-secret: ${AS_INTROSPECTION_SECRET}
```

Cấu hình mặc định có thể chỉ yêu cầu **authenticated()**; ứng dụng chưa yêu cầu phân biệt scope giữa đọc và ghi.

### Giai đoạn B — Thêm `SecurityFilterChain`

- GET yêu cầu `SCOPE_orders:read`.
- POST yêu cầu `SCOPE_orders:write`.
- Unknown routes deny.
- Có method/domain ACL cho tenant và ownership.
- Test old clients bằng scope không phù hợp nhận 403, **không nới rule thành `authenticated()` để che vấn đề**.

### Giai đoạn C — Thêm `OpaqueTokenIntrospector` wrapper

- Delegate vẫn gọi AS.
- Validate issuer và audience.
- Không dùng `client_id` của caller làm audience.
- Kiểm thử raw Bearer header và mock AS trả active/inactive/wrong audience.

### Giai đoạn D — Hardening transport

- TLS/hostname verification.
- Secret injection và rotation.
- Timeout/backoff/concurrency.
- Monitoring không ghi raw token.
- Cache TTL nhỏ và revocation enforcement SLO theo threat model.

### Giai đoạn E — Rollout

- Staging tests trước production; không dùng real production tokens trong fixtures.
- Xác nhận `SecurityFilterChain` đúng matcher/order/bean.
- Theo dõi 401/403/unknown phân loại riêng.
- Có rollback **về policy an toàn gần nhất**, không rollback thành “allow all”.

## 35. Lỗi thường gặp khi cấu hình bằng bean

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Tạo `SecurityFilterChain` rồi quên `opaqueToken` | Bearer auth không hoạt động như mong đợi | Wiring rõ + tests |
| Tạo introspector trả principal tùy ý | Authentication bypass | Delegate AS |
| Dùng `JwtDecoder` nhầm đường opaque | Validation không đúng | Đúng `OpaqueTokenIntrospector` |
| Một `@Bean` gọi trực tiếp bean method khi proxies off | Instance không như DI | Method/constructor injection |
| Dùng `@Primary` nhưng DSL đã explicit X | Hiểu sai precedence | Test actual chain |
| Hai beans cùng type không qualifier | Ambiguity/startup issues | `@Qualifier`/explicit DSL |
| Nhiều chains thiếu fallback | Routes ngoài matcher không được bảo vệ | Catch-all deny |
| Broad `permitAll` đặt trước scope rule | Authorization bypass | Rule ordering/tests |
| `hasRole("orders:read")` cho scope | Không khớp `SCOPE_` | `hasAuthority("SCOPE_orders:read")` |
| Chỉ `authenticated()` | Thiếu scope authorization | HTTP/method rules |
| Không validate issuer/audience | Cross-resource token misuse | AS–RS contract + wrapper |
| Map mọi claim role thành `ROLE_ADMIN` | Privilege escalation | Allowlist + tenant context |
| Không check object ACL | Cross-tenant data leak | Domain policy |
| TLS trust-all | Lộ bearer + RS credential | Verify TLS/hostname |
| HTTP client không timeout | Cạn threads/pool | Bounded timeout/resources |
| Retry vô hạn | AS outage trầm trọng hơn | Retry budget/circuit breaker |
| Fail-open khi AS timeout | API cho phép token invalid | Fail closed |
| Cache dương quá `exp` | Expired token được dùng | TTL bound |
| Không xử lý revocation lag | Token revoked vẫn dùng | TTL/invalidation/SLO |
| Debug log raw request | Token/secret leak | Structured safe logs |
| Dùng MockMvc `opaqueToken()` làm bằng chứng AS | Không gọi network | Raw Bearer integration test |
| Copy API Spring Security 7.1 sang 6.x | Compile fail | Chọn đúng version |
| Trộn servlet và reactive beans | Wiring/event loop bugs | Stack tương ứng |

## 36. Servlet và WebFlux: bean nào tương ứng?

| Mục | Servlet stack | Reactive WebFlux |
|---|---|---|
| HTTP builder | `HttpSecurity` | `ServerHttpSecurity` |
| Chain bean | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Introspector bean | `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| Default implementation | `SpringOpaqueTokenIntrospector` | `SpringReactiveOpaqueTokenIntrospector` |
| Rule DSL | `authorizeHttpRequests` | `authorizeExchange` |
| Request context | Servlet/Spring Security context | Reactor context |
| Scope mapping | `SCOPE_...` | `SCOPE_...` |

### Reactive bean example

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringReactiveOpaqueTokenIntrospector;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration(proxyBeanMethods = false)
class ReactiveApiConfiguration {

    @Bean
    ReactiveOpaqueTokenIntrospector introspector(
        IntrospectionSettings settings
    ) {
        return SpringReactiveOpaqueTokenIntrospector
            .withIntrospectionUri(settings.uri().toString())
            .clientId(settings.clientId())
            .clientSecret(settings.clientSecret())
            .build();
    }

    @Bean
    SecurityWebFilterChain api(
        ServerHttpSecurity http,
        ReactiveOpaqueTokenIntrospector introspector
    ) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyExchange().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque ->
                    opaque.introspector(introspector)
                )
            )
            .build();
    }
}
```

**Đây là một biến thể THAY THẾ cho Servlet sample, không khai báo cùng trong một ứng dụng minh họa.** Reactive request processing không nên block trên HTTP client đồng bộ; dùng `ReactiveOpaqueTokenIntrospector`, context và integration test tương ứng.

## 37. Checklist triển khai Spring Boot bean configuration

### Khởi tạo

- [ ] Đã xác định servlet/WebFlux stack và Spring Boot/Spring Security versions.
- [ ] Dùng dependency BOM tương thích, không copy API của release khác.
- [ ] Có `SecurityFilterChain`/`SecurityWebFilterChain` đúng các routes cần bảo vệ.
- [ ] DSL dùng **`opaqueToken`** cho đường introspection.
- [ ] Bean `OpaqueTokenIntrospector` delegate AS thật, không fake allow-all.
- [ ] Biết precedence properties vs custom bean vs DSL explicit.
- [ ] Khi có nhiều beans/AS, sử dụng qualifier và trust context rõ.
- [ ] Khi có nhiều chains, test ordering và fallback deny.
- [ ] Dùng DI, không gọi trực tiếp factory method nếu không có bean proxy semantics phù hợp.
- [ ] Đã kiểm tra startup với production profile không có test stub.

### Bảo mật

- [ ] Endpoint introspection là HTTPS trusted URI, không lấy từ user request.
- [ ] RS introspection credentials từ nguồn secret an toàn, không ghi vào repo/logs.
- [ ] AS trả `active:true` đúng schema, inactive bị chặn.
- [ ] Issuer, audience, exp/nbf, tenant và binding policy được kiểm tra theo contract.
- [ ] `scope` → `SCOPE_...`; routes yêu cầu đúng `hasAuthority`.
- [ ] Custom roles mapping có allowlist và không áp toàn cục sai tenant.
- [ ] Domain authorization kiểm tra ownership/ACL.
- [ ] mTLS/DPoP sender-bound tokens được verify proof ở request hiện tại.
- [ ] Không để token/secret/PII lọt vào APM, logs, test reports.
- [ ] Không fail-open khi AS/IdP/network/protocol lỗi.

### Vận hành

- [ ] HTTP client có TLS verification, timeout/budget, bounded retry và concurrency.
- [ ] Có chỉ số AS availability/latency và invalid vs unknown.
- [ ] Cache introspection, nếu dùng, TTL hữu hạn không vượt `exp`.
- [ ] Cache key phân vùng đúng issuer/tenant/RS context, không lộ token.
- [ ] Có revocation propagation/enforcement SLO thực tế.
- [ ] RS credentials được rotate riêng với lifecycle access token.
- [ ] Custom error handling phân biệt 401/403/503 khi policy yêu cầu.
- [ ] Health/actuator endpoints có chính sách công khai/tin cậy riêng.
- [ ] Có incident runbook cho AS outage và credential compromise.

### Kiểm thử

- [ ] MockMvc `opaqueToken()` kiểm tra authority rules.
- [ ] Raw Bearer + mock AS/stub introspector kiểm tra bean wiring.
- [ ] Test AS active:false, wrong aud/iss/exp/tenant và ACL denial.
- [ ] Test timeout/429/5xx/malformed response, fail closed.
- [ ] Test no business side effect ở tất cả rejection paths.
- [ ] Test nhiều chains/beans/qualifiers và profile isolation.
- [ ] Test cache revocation lag/sender-binding proof nếu áp dụng.
- [ ] Test logs/trace không lộ token hoặc RS credentials.
- [ ] Test compile/integration khi nâng Spring Security/Spring Boot version.

## 38. Câu hỏi tự kiểm tra

**1. Hai bean trung tâm khi dùng opaque token trong Spring Boot là gì?**

`SecurityFilterChain` xác định HTTP security/authorization; `OpaqueTokenIntrospector` xác minh bearer token qua AS và cung cấp principal/attributes.

**2. Khi nào properties đủ và khi nào cần bean?**

Properties có thể đủ để chỉ URI/RS credentials và bật auto-config. Beans cần khi muốn custom routes, validator, mapping roles, HTTP timeout/TLS hoặc nhiều trust domains.

**3. Vì sao tạo `@Bean SecurityFilterChain` có thể làm thay đổi tính bảo mật?**

Nó có thể thay default chain của Boot; nếu quên `opaqueToken` hoặc thiếu rules/fallback, request có thể bị xử lý sai hoặc bỏ qua protection.

**4. `.introspector(X)` trong DSL có ưu tiên hơn bean `@Primary Y` không?**

Khi chain chỉ định X trực tiếp, chain dùng **X**. Phải test actual wiring thay vì đoán bean nào sẽ được sử dụng.

**5. `@Configuration(proxyBeanMethods=false)` ảnh hưởng gì khi gọi method gắn `@Bean` trực tiếp?**

Đó là Java method call, có thể tạo instance khác singleton trong Spring context. Dùng method/constructor injection để nhận bean container-managed.

**6. Tại sao tạo `OAuth2AuthenticatedPrincipal` với `SCOPE_orders:read` ngay khi AS timeout là nguy hiểm?**

Đó là **authentication bypass** vì không có bằng chứng token active; phải fail closed.

**7. `scope=orders:read` có authority nào theo mapping mặc định?**

`SCOPE_orders:read`. Dùng `hasAuthority("SCOPE_orders:read")`, không `hasRole("orders:read")`.

**8. Token scope Orders đúng nhưng audience Billing thì sao?**

Từ chối. Scope không làm token được chấp nhận tại resource không nằm trong audience.

**9. Bean introspector có đủ dữ liệu để xác minh mTLS-bound token không?**

Không nhất thiết. Nó nhận token string; mTLS cần client certificate/proof ở request hiện tại hoặc trusted gateway context. Cần thêm integration phù hợp.

**10. Khi AS timeout nhưng cache verified vẫn còn TTL thì sao?**

Có thể dùng cache theo chính sách, trong giới hạn `exp`, scope/aud/tenant và proof hiện tại. Không tự gia hạn TTL hoặc cấp quyền từ stale data.

**11. `opaqueToken()` trong MockMvc test gọi AS thật không?**

Không. Nó tạo authentication mô phỏng. Muốn test bean/introspection HTTP, gửi raw Bearer header và dùng mock AS hoặc test-specific introspector.

**12. Nếu có hai `OpaqueTokenIntrospector` beans, Spring sẽ luôn biết chọn đúng không?**

Không. Cần `@Qualifier`/`@Primary`/explicit DSL theo thiết kế và test. Một bean được chọn nhầm AS có thể gây trust confusion hoặc token leakage.

**13. Vì sao cần fallback chain trong nhiều `SecurityFilterChain`?**

Để các routes không khớp chain chuyên biệt vẫn bị áp một policy chủ đích, thường là deny, thay vì nằm ngoài bảo vệ.

**14. Những điều kiện nào phải kiểm tra ngoài `SCOPE_orders:read`?**

Issuer, audience, token validity, tenant, sender binding khi có, và business ACL/ownership của từng order.

**15. `RestClientOpaqueTokenIntrospector` có dùng được cho mọi Spring Security 6.x không?**

Không. Class này xuất hiện từ Spring Security 7.1. Dự án cũ dùng `SpringOpaqueTokenIntrospector`/`RestOperations` hoặc API tương thích phiên bản.

**16. Tại sao không log cả `IntrospectionSettings`?**

Vì record có thể chứa client secret; `toString()` có thể in toàn bộ fields.

**17. Vì sao cần phân biệt `active:false` và AS timeout?**

`active:false` là kết luận token không active theo AS; timeout là **unknown**, không được suy expired. Cả hai không cấp quyền nếu thiếu cache hợp lệ, nhưng vận hành/error handling khác nhau.

**18. Có bean `SecurityFilterChain` bảo vệ GET Orders, đã đủ chặn đọc order của tenant khác chưa?**

Chưa. HTTP rule là coarse-grained; domain ACL và tenant filter vẫn bắt buộc.

**19. Rotate RS introspection secret có tự revoke access token của mọi client không?**

Không mặc định. Đó là credential để RS hỏi AS; token lifecycle và revoke có cơ chế riêng.

**20. Sau Spring upgrade nên test những gì?**

Bean auto-config/precedence, imports/APIs, multiple chains, scope mapping, factor authorities, error handlers, HTTP client timeout, token/issuer/audience validation và security regressions.

## Ghi nhớ

**Cấu hình bằng bean** trong Spring Boot giúp kiểm soát rõ **`SecurityFilterChain` (HTTP rules)** và **`OpaqueTokenIntrospector` (xác minh opaque Bearer token với AS)**. Khi tự khai báo beans, Spring Boot có thể nhường chỗ cho config của ứng dụng; DSL explicit còn có thể chỉ định implementation thay cho bean mặc định. Vì vậy cần hiểu **bean selection, matchers và ordering**, không chỉ viết đúng Java syntax.

**Chỉ cấp authorities sau khi introspection với AS tin cậy thành công.** `active:true` không thay kiểm tra issuer, audience, expiration, tenant, mTLS/DPoP proof hoặc domain ACL. Scope được ánh xạ thành `SCOPE_...`, nhưng quyền trên tài nguyên cụ thể vẫn do domain policy quyết định. **AS outage không bao giờ là lý do cho phép token chưa xác minh**; timeout, retry budget, cache TTL và revocation SLO phải được thiết kế có giới hạn. Secret/token không được lộ trong logs hoặc config dumps.

### Tài liệu tham khảo

- [Spring Security — OAuth 2.0 Resource Server Opaque Token (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): custom beans, precedence, scope mapping, HTTP clients.
- [Spring Security — Resource Server Opaque Token (Reactive)](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): reactive equivalents.
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): `SecurityFilterChain`, `securityMatcher`, `requestMatchers`.
- [Spring Security — Testing OAuth 2.0](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()`.
- [Spring Security — `SpringOpaqueTokenIntrospector` Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html).
- [Spring Security — `RestClientOpaqueTokenIntrospector` Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/RestClientOpaqueTokenIntrospector.html): Spring Security 7.1+.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html).
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662).
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749).
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750).
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009).
- [RFC 8705 — OAuth 2.0 Mutual-TLS and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705).
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449).
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700).

**Ghi chú về phiên bản và ví dụ:** Các snippets trình bày cách compose Spring beans; các class domain, test harness và một số imports được lược bỏ có chủ đích. Cấu hình production phải dựa vào BOM/version thực tế và chạy integration/security tests. Đặc biệt, **`RestClientOpaqueTokenIntrospector` cần Spring Security 7.1+**, còn `SpringOpaqueTokenIntrospector` builder có từ 6.5+.
