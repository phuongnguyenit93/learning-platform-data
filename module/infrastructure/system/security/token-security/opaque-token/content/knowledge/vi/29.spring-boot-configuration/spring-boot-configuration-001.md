# Bật opaque token resource server trong Spring Boot: cấu hình introspection, phân quyền và kiểm chứng

Trong OAuth 2.0, **Resource Server (RS)** là dịch vụ bảo vệ API tài nguyên. Client gửi **access token** đến RS; RS quyết định request có được chấp nhận hay không. Nếu access token là **opaque token**, chuỗi token không có định dạng claims mà ứng dụng có thể tự đọc để quyết định `scope`, `aud`, `exp` hoặc trạng thái thu hồi. Thay vì tự giải mã token như JWT, RS có thể gọi **Authorization Server (AS)** qua **token introspection** theo RFC 7662.

Với **Spring Boot + Spring Security**, để **bật opaque token resource server**, chúng ta thường chỉ cần: **(1) thêm dependency OAuth2 Resource Server, (2) cấu hình introspection URI và credential dành riêng cho RS, (3) bật `oauth2ResourceServer(...opaqueToken(...))` khi tự định nghĩa `SecurityFilterChain`**. Sau đó Spring Security nhận `Authorization: Bearer ...`, gửi token đến introspection endpoint và, nếu AS xác nhận token đang hoạt động, tạo principal cùng các authorities cho tầng phân quyền.

Tuy nhiên, **bật introspection chưa phải cấu hình an toàn hoàn chỉnh**. Một RS thực tế còn phải bảo vệ audience, scope, tenant/object authorization, client credential, kết nối TLS, token expiration, cache, thu hồi và hành vi khi AS gặp lỗi. Bài học này thuộc chương **Spring Boot configuration** và đề bài **“Bật opaque token resource server”** trong mô-đun `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`: hiểu opaque access token OAuth 2.0, so sánh JWT và xác minh qua introspection, đồng thời thiết kế quản lý scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi.

> **Phạm vi phiên bản:** Phần cấu hình chính áp dụng cho Spring Boot 3.x/Spring Security 6.x theo cấu trúc quen thuộc; các mục liên quan đến API builder nêu rõ yêu cầu **Spring Security 6.5+** và điểm cần đối chiếu với **Spring Security 7.x/Spring Boot 4.x**. Luôn chọn starter/API phù hợp với **BOM và phiên bản thực tế** của dự án, không trộn ngẫu nhiên các đoạn mã thuộc phiên bản khác nhau. Phần lớn ví dụ đặt trên **Servlet/Spring MVC**; WebFlux có API reactive riêng.

## 1. Sơ đồ: Spring Boot Resource Server làm những gì?

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Spring Boot Resource Server
    participant S as Spring Security Filter Chain
    participant A as Authorization Server
    participant T as Opaque Token Store
    C->>R: GET /api/orders/123 + Authorization: Bearer AT1
    R->>S: Chuyển request qua security filters
    S->>A: POST /introspect, token=AT1 + RS credentials
    A->>T: Tra cứu trạng thái token/grant/client
    T-->>A: Active, expiration, audience, scope
    A-->>S: RFC 7662: active=true và metadata
    S->>S: Tạo Authentication / SCOPE_ authorities
    S->>S: Kiểm tra quyền endpoint và policy bổ sung
    S->>R: Principal và SecurityContext hợp lệ
    R->>R: Kiểm tra quyền tenant/object nếu cần
    R-->>C: HTTP 200, nếu tất cả điều kiện đạt
```

Đây là luồng khi introspection thành công. Khi AS trả `active:false`, token không được chấp nhận. Khi AS timeout/5xx, không được tự biến lỗi hạ tầng thành `active:true`. Khi token active nhưng không có scope yêu cầu, Spring Security phải **từ chối** theo authorization policy.

### 1.1. Vai trò của từng thành phần

| Thành phần | Trách nhiệm |
|---|---|
| **OAuth Client** | Có access token hợp lệ theo grant và gửi request đến đúng API |
| **Authorization Server** | Cấp token, lưu trạng thái, xét expiration, revocation và trả introspection |
| **Spring Boot Resource Server** | Bảo vệ route, nhận bearer token, xác minh qua AS, ra quyết định truy cập |
| **`BearerTokenAuthenticationFilter`** | Đọc bearer token request theo Spring Security Resource Server flow |
| **`OpaqueTokenIntrospector`** | Gọi/diễn giải introspection và trả `OAuth2AuthenticatedPrincipal` khi token được xác nhận |
| **`SecurityFilterChain`** | Quy định route nào public, route nào yêu cầu authentication/scope |
| **Service/business layer** | Kiểm tra chủ thể có quyền với object, đơn hàng, tenant cụ thể |
| **Token/introspection store/cache** | Quản lý hoặc cache trạng thái theo giới hạn an ninh, không tự kéo dài token |

**RS không phải Authorization Server**. Cấu hình `opaquetoken` chỉ giúp **xác minh token được gửi tới API**, không tạo `/oauth2/token`, `/oauth2/authorize` hoặc `/oauth2/introspect` trên Spring Boot RS. Những endpoint đó thuộc AS (hoặc một thành phần AS được triển khai riêng).

## 2. Điều kiện tiên quyết

Trước khi bật RS, cần có:

1. **Ứng dụng Spring Boot Web/MVC** đang phục vụ REST API.
2. **Authorization Server đã hoạt động** và cung cấp introspection endpoint phù hợp RFC 7662.
3. **Credential riêng cho Resource Server** được AS cấp để xác thực khi introspection (ví dụ `client_id` và `client_secret`; cách xác thực chính xác phụ thuộc AS).
4. **Access token mẫu do chính AS cấp**, có scope/audience phục vụ kiểm thử.
5. **TLS trust và networking** từ RS đến AS; không dùng HTTP plaintext trên mạng không tin cậy.
6. **Chính sách phân quyền cụ thể**: route nào cần `orders:read`, route nào cần `orders:write`, audience nào được phép, quyền object/tenant do ai kiểm tra.

**Không dùng mật khẩu người dùng để làm introspection credential.** `client-id/client-secret` của RS dùng **xác thực RS với AS**, khác với access token của người dùng và khác với client credential của ứng dụng frontend.

### 2.1. Quy ước của ví dụ

| Giá trị ví dụ | Ý nghĩa |
|---|---|
| `https://auth.example.test/oauth2/introspect` | Introspection endpoint phía AS |
| `orders-api` | Audience được phép ở Orders RS |
| `orders-rs` | Client ID riêng của RS dùng gọi introspection |
| `orders:read` | Scope được phép đọc đơn hàng |
| `orders:write` | Scope được phép thay đổi đơn hàng |
| `AT-opaque-example` | Chuỗi bearer access token **giả** |
| `/api/orders/{id}` | API được bảo vệ |

Mọi credential/hostname dưới `example.test` đều là **placeholder**; không sao chép vào production.

## 3. Bước 1: thêm dependency OAuth 2.0 Resource Server

Đối với dự án **Spring Boot 3.x** quản lý dependency bằng Spring Boot BOM, thêm starter:

### 3.1. Maven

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
</dependencies>
```

### 3.2. Gradle (Groovy DSL)

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

Không cần thêm JWT decoder để **dùng introspection cho opaque Bearer AT**. Nếu dự án đồng thời có JWT support, hãy xác định **một chiến lược token validation rõ ràng** cho từng filter chain, tránh dựa vào hình dạng chuỗi token để tự đoán loại token.

**Lưu ý Spring Boot 4:** một số starter được tổ chức lại theo dòng phát hành; tên dependency và BOM phải đối chiếu tài liệu Spring Boot 4 ứng với dự án. **Không copy nguyên `pom.xml` Boot 3.x sang Boot 4.x** rồi tự nâng version Spring Security thủ công. Các thuộc tính opaque-token ở phần sau vẫn là điểm cấu hình cốt lõi của Spring Boot OAuth2 Resource Server theo tài liệu hiện hành.

### 3.3. Vai trò dependency

| Thành phần | Vì sao cần |
|---|---|
| Spring Web/MVC | REST controller, HTTP routing trong ứng dụng Servlet |
| Spring Security Resource Server | Bearer token extraction, authentication flow, opaque introspection |
| Spring Security configuration | `SecurityFilterChain`, `authorizeHttpRequests` và cơ chế trả 401/403 |
| Spring Security Test | Giả lập authenticated opaque principal và kiểm thử authorization |
| Spring Boot Actuator (tùy chọn) | Health/metrics, cần security policy riêng cho endpoints |

**WebFlux** dùng `SecurityWebFilterChain` và `ReactiveOpaqueTokenIntrospector`, không bê nguyên Servlet `HttpSecurity`/`SecurityFilterChain` sang reactive stack.

## 4. Bước 2: khai báo `application.yml`

Ba thuộc tính quan trọng:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: ${OAUTH2_RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH2_RS_INTROSPECTION_CLIENT_SECRET}
```

**Đây là cú pháp `opaquetoken` của Spring Boot**, viết liền trong cấu hình: không dùng `opaque-token`, không khai báo `jwt.issuer-uri` thay thế cho mục tiêu introspection.

### 4.1. Ý nghĩa từng thuộc tính

| Thuộc tính | Vai trò | Nếu sai có thể gặp |
|---|---|---|
| `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri` | Địa chỉ AS RS gọi để xác minh AT | 404/connection error, gọi nhầm endpoint, timeout |
| `...opaquetoken.client-id` | Tên client/caller RS đã đăng ký với AS | AS trả 401/`invalid_client` cho RS |
| `...opaquetoken.client-secret` | Credential xác thực RS với introspection endpoint | AS từ chối hoặc credential bị lộ nếu ghi log |

**Không đặt `client-secret` thật trực tiếp vào Git**. Dùng secret manager, volume secret hoặc environment injection phù hợp hạ tầng; hạn quyền đọc secret của tiến trình và không để secret xuất hiện trong crash report, actuator `/env` hoặc debug logs.

### 4.2. Có thể dùng `application.properties` tương đương

```properties
spring.security.oauth2.resourceserver.opaquetoken.introspection-uri=https://auth.example.test/oauth2/introspect
spring.security.oauth2.resourceserver.opaquetoken.client-id=${OAUTH2_RS_INTROSPECTION_CLIENT_ID}
spring.security.oauth2.resourceserver.opaquetoken.client-secret=${OAUTH2_RS_INTROSPECTION_CLIENT_SECRET}
```

Ở môi trường local, cung cấp biến môi trường giả dành cho AS test; trong staging/production, cấp credential đã được AS authorize đúng quyền introspection.

### 4.3. Không tự dùng `issuer-uri` của JWT để thay introspection

| Spring Boot mode | Thuộc tính chính | Cơ chế xác minh thường dùng |
|---|---|---|
| **Opaque introspection** | `resourceserver.opaquetoken.introspection-uri` | RS gọi AS qua RFC 7662 |
| **JWT validation** | `resourceserver.jwt.issuer-uri` hoặc `jwk-set-uri` | RS xác minh chữ ký/claims của JWT |

Một JWT string **cũng có thể được đưa qua introspection** nếu hệ thống cố ý cấu hình opaque validation; Spring Security opaque flow **không đòi chuỗi phải trông giống opaque**. Quyết định phương thức tin cậy nằm ở cấu hình AS–RS, không dựa vào số dấu chấm trong token.

## 5. Bước 3: bật `SecurityFilterChain`

Nếu ứng dụng chưa tự khai báo security chain, Spring Boot có thể auto-configure Resource Server khi dependency/properties phù hợp. Tuy nhiên, ứng dụng thực tế nên **quy định route và scope rõ ràng**.

Ví dụ cho Servlet API dùng **Spring Security 6.x** với cấu trúc filter-chain DSL tương ứng:

```java
package com.example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
public class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            // Chỉ phù hợp với REST API thuần bearer, không xác thực bằng cookie.
            .csrf(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/actuator/health")
                    .permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            );
        return http.build();
    }
}
```

**Ý nghĩa của các dòng quan trọng:**

1. `SecurityFilterChain` thay thế chính sách mặc định, nên phải **tự định nghĩa toàn bộ endpoint cần bảo vệ**.
2. `sessionCreationPolicy(STATELESS)` phù hợp REST API chỉ dùng Bearer, tránh dựa vào HTTP session để xác thực request.
3. `csrf(disable)` **chỉ đúng nếu API thực sự không dựa vào cookie/browser ambient credentials**. Với web app/BFF có session cookie, phải đánh giá và bảo vệ CSRF; không tắt theo thói quen.
4. `permitAll` chỉ dành cho health endpoint được phê duyệt. Nếu không có Actuator hoặc không muốn public health, đổi route/policy cho phù hợp.
5. `hasAuthority("SCOPE_orders:read")` kiểm tra authority do introspection metadata scope được Spring chuyển đổi.
6. `anyRequest().denyAll()` **fail closed** đối với route không được khai báo; nên review khi thêm endpoint mới.
7. `opaqueToken(Customizer.withDefaults())` bật nhánh opaque token, sử dụng introspector theo Boot configuration hoặc bean được chỉ định.

**Điểm dễ sai:** Thêm `SecurityFilterChain` tùy chỉnh chỉ gọi `authorizeHttpRequests` mà **quên `oauth2ResourceServer(...opaqueToken(...))`**, khiến Bearer token không được xử lý theo đường introspection mong muốn.

### 5.1. Trường hợp chỉ cần bật mọi route phải xác thực

Ví dụ tối thiểu, **không khuyến nghị thay chính sách scope đầy đủ**:

```java
@Bean
SecurityFilterChain simpleChain(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults()));
    return http.build();
}
```

Đây là cấu hình **authentication-only**. Nó không đảm bảo token có đúng audience, scope hay quyền trên object. Khi dạy học, có thể dùng để xác minh tích hợp introspection trước, sau đó bắt buộc bổ sung policy như mục 5.

### 5.2. Vì sao không thêm `@EnableWebSecurity` vào mọi dự án cho bằng được?

`@EnableWebSecurity` giúp minh họa cấu hình Servlet rõ ràng, nhưng Spring Boot đã có auto-configuration Security. Quan trọng là **filter chain có hiệu lực và matcher đúng**, không phải số annotation. Với nhiều chain, cần hiểu `@Order`, `securityMatcher` và cách request chọn chain; nếu có một chain quá rộng đặt trước, nó có thể làm chain khác không được áp dụng.

## 6. Bước 4: gửi request có `Authorization: Bearer`

Client lấy AT từ AS theo OAuth grant phù hợp (Authorization Code + PKCE, client credentials, ...). Sau đó gọi RS:

```http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer AT-opaque-example
Accept: application/json
```

Spring Security xử lý bearer credential từ request; nó không cần biết `AT-opaque-example` có cấu trúc JWT hay không. **Không truyền RT vào `Authorization` để gọi RS**; RT được gửi đến token endpoint của AS theo refresh grant.

### 6.1. Introspection request từ RS sang AS

Một lời gọi điển hình:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <rs-introspection-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=AT-opaque-example&token_type_hint=access_token
```

**Đừng log request này nguyên văn.** Nó có cả Bearer AT cần kiểm tra trong form body và credential RS với AS trong header. Trong thực tế, profile AS có thể có cơ chế xác thực introspection khác Basic; phải theo hợp đồng đã đăng ký và cơ chế Spring introspector được chọn.

### 6.2. Introspection response mẫu

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1796461200,
  "exp": 1796461800
}
```

Trong RFC 7662, **`active` là trường bắt buộc**, còn `client_id`, `scope`, `sub`, `aud`, `iat` và `exp` là metadata tùy chọn theo chuẩn. Nhưng **nếu Orders API cần audience/scope để phân quyền**, hợp đồng AS–RS phải yêu cầu/đảm bảo các field đó và RS phải **từ chối khi thiếu**.

### 6.3. Spring tạo Authentication và authorities

Khi introspection được chấp nhận, Spring Security thường đưa vào `SecurityContext` một `BearerTokenAuthentication` chứa `OAuth2AuthenticatedPrincipal`. Metadata scope:

```json
{
  "active": true,
  "scope": "orders:read orders:write"
}
```

được map sang:

```text
SCOPE_orders:read
SCOPE_orders:write
```

**Đừng kiểm tra `hasRole("orders:read")` theo mặc định**, vì role prefix `ROLE_` khác với scope authority prefix `SCOPE_`. Nếu AS trả scope khác định dạng hoặc custom authorities, cần converter tương thích và test rõ ràng.

## 7. Một controller đọc principal đã xác thực

```java
package com.example.orders.api;

import java.util.Map;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class IdentityController {

    @GetMapping("/api/me")
    public Map<String, String> me(
            @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
        return Map.of("subject", principal.getName());
    }
}
```

**Lưu ý:** Filter chain mục 5 đang `denyAll` những route chưa khai báo; để chạy `/api/me`, cần thêm rule:

```java
.requestMatchers(HttpMethod.GET, "/api/me").authenticated()
```

trước `.anyRequest().denyAll()`. Controller chỉ minh họa cách đọc principal; `principal.getName()` thường dựa trên `sub` khi AS công bố. **Không trả toàn bộ `principal.getAttributes()` cho client**: introspection có thể chứa metadata nội bộ hoặc thông tin cá nhân không cần thiết.

### 7.1. Kiểm tra đối tượng/tenant ở tầng nghiệp vụ

Ngay cả khi `GET /api/orders/123` có `SCOPE_orders:read`, chưa thể cho phép đọc **bất kỳ** đơn hàng nào. Service cần kiểm tra subject/tenant của principal:

```text
canReadOrder(principal, orderId):
    require principal authenticated by trusted AS
    require SCOPE_orders:read
    load order with tenant and owner metadata
    require principal.tenant_id matches order.tenant_id
    require subject has object-level permission
    otherwise deny
```

Không dùng `scope` thay thế quyền sở hữu tài nguyên hoặc giới hạn tenant. **Authentication thành công khác authorization trên object**.

## 8. Cấu hình audience: phần không nên bỏ qua

**RFC 7662 introspection trả `active:true` không tự có nghĩa token dành cho Orders API**. Một AT có thể active đối với AS nhưng được cấp để gọi `payments-api`. Nếu RS chỉ kiểm tra `active` và một authority chung, token của service khác có thể bị dùng sai resource.

### 8.1. Vì sao chỉ bật `opaqueToken()` chưa đủ?

Spring Security cung cấp introspection và cơ chế scope/authority mapping; **resource-specific audience enforcement cần được xác định rõ bởi hợp đồng và cấu hình ứng dụng**. Đừng mặc định một starter biết audience của mọi API.

Ví dụ:

```json
{
  "active": true,
  "aud": "payments-api",
  "scope": "orders:read",
  "client_id": "payments-client",
  "exp": 1796461800
}
```

Token trên có scope `orders:read` nhưng `aud` sai. **Orders API phải từ chối** dù `active:true` và authority tương ứng tồn tại.

### 8.2. Bean `OpaqueTokenIntrospector` kiểm tra audience

Ví dụ cho **Spring Security 6.5+ hoặc 7.x** có builder `SpringOpaqueTokenIntrospector.withIntrospectionUri`. Mẫu này dùng cùng ba property Boot đã khai báo, delegate việc xác minh `active` cho Spring rồi **bổ sung audience guard**.

```java
package com.example.orders.security;

import java.util.Collection;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class IntrospectionConfig {

    @Bean
    OpaqueTokenIntrospector audienceCheckingIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret) {

        OpaqueTokenIntrospector delegate =
                SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                    .clientId(clientId)
                    .clientSecret(clientSecret)
                    .build();

        return token -> {
            var principal = delegate.introspect(token);
            Object aud = principal.getAttribute("aud");

            boolean audienceAllowed =
                    "orders-api".equals(aud)
                    || (aud instanceof Collection<?> values
                        && values.contains("orders-api"));

            if (!audienceAllowed) {
                // Không đưa raw token hoặc giá trị aud vào exception.
                throw new BadOpaqueTokenException("invalid_token");
            }
            return principal;
        };
    }
}
```

**Đây là ví dụ guard tối thiểu**, không phải thư viện chung cho mọi AS. Nếu AS trả `aud` dưới dạng khác, cần một **contract và parser có kiểm thử**; không bỏ qua kiểm tra chỉ vì field thiếu. Một RS với nhiều resource audiences có thể dùng allowlist gắn với **request route** hoặc từng security chain, thay vì một hằng cố định.

**Quan trọng về auto-configuration:** Khi định nghĩa một `OpaqueTokenIntrospector` bean, Spring Boot sẽ dùng bean đó thay vì introspector auto-configured mặc định. **Bean custom phải thực hiện delegate introspection thực sự**, không chỉ tạo principal từ giá trị token hoặc HTTP header chưa được xác minh. Nếu DSL chỉ định `.introspector(custom)`, nó cũng thay thế cấu hình introspector.

### 8.3. Vì sao không tự tin `client_id` là audience?

`client_id` xác định client được cấp token; `aud` xác định resource được phép nhận token. Một client có thể được cấp AT cho nhiều resource, và một resource có thể tiếp nhận token của nhiều client hợp lệ.

```text
client_id = orders-portal
aud       = payments-api
```

**Không thể suy ra `aud=orders-api` từ `client_id=orders-portal`**. Nếu AS không hỗ trợ audience trong introspection response, cần cơ chế tin cậy tương đương do AS xác định, như token resource binding theo profile/endpoint riêng; không dùng hostname do client tự khai làm bằng chứng.

## 9. Scope và method security

Spring Security thường ánh xạ scope của introspection sang authority có prefix `SCOPE_`. Có hai vị trí kiểm soát:

1. **Filter-chain authorization:** route/method cụ thể dùng `hasAuthority("SCOPE_...")`.
2. **Method-level authorization:** annotate phương thức nghiệp vụ quan trọng để tránh phụ thuộc vào URL matcher duy nhất.

### 9.1. Bật method security

```java
package com.example.orders.security;

import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfig {
}
```

Sau đó:

```java
import org.springframework.security.access.prepost.PreAuthorize;

public class OrderService {

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public void readOrder(String orderId) {
        // Luồng nghiệp vụ; vẫn phải kiểm tra owner/tenant của orderId.
    }
}
```

Đoạn class là **minh họa cách annotate**; khi dùng thật, service cần được Spring quản lý (`@Service` hoặc bean tương đương) và method-security proxy phải được áp dụng. Nếu phương thức được gọi trực tiếp nội bộ cùng instance (self-invocation), phải kiểm tra cơ chế proxy có thực thi annotation không.

### 9.2. Không coi scope là quyền đối tượng

| Đầu vào | Filter/method security | Service authorization |
|---|---|---|
| AT có `orders:read` | Qua bước scope đọc | Chỉ cho đọc đơn hàng đúng tenant/quyền |
| AT chỉ có `orders:read`, gọi POST | 403 do thiếu `orders:write` | Không thực hiện thao tác |
| AT có `orders:write`, nhưng subject bị khóa | Scope có thể đạt | Policy subject/client/grant phải chặn |
| AT đúng scope nhưng `aud` sai | **Từ chối trước** tầng nghiệp vụ | Không trả dữ liệu |
| AT đúng scope/audience nhưng owner khác | Authentication hợp lệ | 403 hoặc 404 theo anti-enumeration policy |

Spring Security không tự biết `orders/123` thuộc tenant nào. Service/controller phải dùng dữ liệu domain và authenticated subject đã xác minh.

## 10. Response RFC 7662: những field nào cần?

AS có thể trả metadata:

| Field | RFC 7662 | RS nên sử dụng |
|---|---|---|
| `active` | Bắt buộc trong response introspection | Token hợp lệ theo AS tại thời điểm kiểm tra |
| `scope` | Tùy chọn | Quyền ứng dụng, map `SCOPE_...`; nếu thiếu scope cần cho endpoint thì từ chối |
| `client_id` | Tùy chọn | Áp policy client khi cần, không thay audience |
| `username` | Tùy chọn | Không mặc định sử dụng làm principal nếu không cần |
| `token_type` | Tùy chọn | Token presentation/profile, kiểm tra khi hợp đồng yêu cầu |
| `exp` | Tùy chọn | Giới hạn expiration, đặc biệt khi cache dương |
| `iat` | Tùy chọn | Audit, token age policy nếu cần, không thay `exp` |
| `nbf` | Tùy chọn | Not-before nếu profile cung cấp và yêu cầu |
| `sub` | Tùy chọn | User/subject identity cho object-level access |
| `aud` | Tùy chọn | **Phải có hoặc có nguồn tương đương đáng tin nếu RS yêu cầu audience** |
| `iss` | Tùy chọn | Ngữ cảnh issuer nếu AS/RS contract yêu cầu |
| `cnf` | Profile-specific | DPoP/mTLS sender-bound token nếu được triển khai |

**`active:true` không đồng nghĩa đủ quyền.** Mục tiêu là kiểm tra “token có hiệu lực và được phép sử dụng **ở API này, cho thao tác này, với subject này**”.

### 10.1. Tài khoản bị vô hiệu và grant bị thu hồi

AS cần xác định `active` dựa trên token record **và trạng thái cấp quyền hiện hành** theo policy: `exp`, revoked state, grant/session/client disabled, security epoch, v.v. Nếu AS trả `active:true` cho token đã bị revoke do replica lag, Spring RS vẫn có thể dựa vào kết quả cũ. Đây là vấn đề consistency/contract của AS, không phải lỗi “Spring không decode được opaque token”.

## 11. Những cơ chế xác minh nào Spring thực sự thực hiện?

**Mặc định opaque mode** Spring Security:

1. Đọc Bearer token từ request theo bộ lọc.
2. Sử dụng `OpaqueTokenIntrospector` tương ứng.
3. Gửi token đến introspection endpoint với credential đã cấu hình.
4. Dựa trên response để xác định token đang hoạt động.
5. Tạo `Authentication` chứa principal và authorities đã map.
6. Thực thi URL/method authorization đã được khai báo.

**Không được tự suy hệ thống đã làm thêm**:

- Bắt buộc `aud=orders-api` nếu chưa cấu hình audience policy.
- Kiểm tra quyền tenant/object trong database nghiệp vụ.
- Gắn token với IP thiết bị.
- Buộc DPoP proof hay mTLS client certificate chỉ từ ba thuộc tính `opaquetoken`.
- Revoke toàn bộ token cùng grant khi client secret đổi.
- Cache kết quả introspection theo một SLO thu hồi đã định.
- Trả HTTP 503 chuẩn hóa khi AS timeout trong mọi version/cấu hình.

Đó là những chính sách cần chủ động thiết kế/test.

## 12. Tùy chỉnh introspector: nên làm khi nào?

Spring Boot default introspector thường đủ cho bài toán xác minh token cơ bản. Cần custom bean khi:

- **Audience validation** khác cấu hình mặc định.
- Bổ sung kiểm tra `tenant_id` hoặc claims bắt buộc theo contract.
- Chuẩn hóa scope/authorities đặc thù của AS.
- Điều chỉnh transport timeout/TLS/mTLS/proxy và error classification.
- Thêm caching **có ràng buộc revocation/expiration**.
- Phân biệt nhiều issuer/AS **đã được định nghĩa rõ và có trust isolation**.

Không tùy chỉnh introspector để “tự parse token”, “tin token nếu không thấy AS” hoặc “khôi phục JWT claims” theo cảm tính.

### 12.1. Bean và DSL có thứ tự ưu tiên

| Cách cấu hình | Hiệu lực |
|---|---|
| Chỉ khai báo `application.yml` + starter | Boot tạo introspector thích hợp khi không có bean khác |
| Thêm `SecurityFilterChain` với `opaqueToken(Customizer.withDefaults())` | Dùng nhánh opaque và introspector sẵn có |
| Tạo `@Bean OpaqueTokenIntrospector` | Thay auto-configured introspector theo chính sách bean |
| Trong DSL chỉ định `.introspector(custom)` | Chọn explicit introspector trong cấu hình nhánh opaque |
| Trong DSL chỉ định URI/credentials | Có thể override cấu hình thuộc tính tương ứng |

**Một dự án có nhiều beans `OpaqueTokenIntrospector` phải giải quyết rõ bean selection**; không để ambiguity khiến khởi động thất bại hoặc dùng nhầm AS.

### 12.2. Với Spring Security cũ hơn 6.5

`SpringOpaqueTokenIntrospector.withIntrospectionUri(...).clientId(...).clientSecret(...).build()` là builder được tài liệu API đánh dấu xuất hiện từ **6.5**. Nếu dự án ở **6.0–6.4**, không sao chép builder mới rồi nghĩ lỗi compile do Spring Boot thiếu configuration. Dùng **Boot auto-configuration bằng properties** (không cần builder), hoặc đối chiếu API introspector mà phiên bản đó hỗ trợ.

Khi dùng Spring Security 7, builder cũng có hướng dẫn **client ID/secret ở dạng chưa URL-encode**, để framework thực hiện xử lý encoding phù hợp. Không double-encode credential trước khi truyền vào builder.

## 13. Timeout, lỗi AS và fail-closed

### 13.1. Nếu AS phản hồi `active:false`

```json
{"active": false}
```

RS phải từ chối request. Nguyên nhân có thể là token không tồn tại, expired, revoked hoặc AS cố tình không công bố trạng thái cho caller; không cần tiết lộ chi tiết qua public error. Với Bearer flow, **401/`invalid_token` khi phù hợp** là kết quả mong đợi.

### 13.2. Nếu AS lỗi HTTP hoặc timeout

```text
Spring RS -> AS introspection:
  TCP connection timeout
  TLS validation error
  HTTP 401 do credential RS sai
  HTTP 429 rate limit
  HTTP 500/503 unavailable
  Malformed introspection response
```

Các trường hợp này **không giống `active:false` đã được xác minh**. Khi RS không có kết quả token tin cậy còn hạn, cần **fail closed**: không thực thi request nghiệp vụ. Về API contract, có thể muốn trả `503 Service Unavailable` khi dependency hỏng, thay vì đánh dấu user token invalid.

**Quan trọng:** Không mặc định mọi phiên bản Spring Security tự phân biệt 401/503 đúng như API contract mong muốn. Exception translation của authentication filter/provider cần được **test thực tế**; nếu cần phân loại 503, custom failure handling/entry point tại **security filter layer**, không chỉ `@ControllerAdvice` (exception có thể xảy ra trước controller).

### 13.3. Không dùng `catch (Exception) -> permitAll`

Antipattern:

```text
try:
    introspect(token)
catch:
    return Principal("trusted-user")  # NGUY HIỂM
```

Một error của AS **không chứng minh token đang active**. Nếu không có cache còn hạn theo chính sách được phê duyệt, RS phải từ chối và trả lỗi thích hợp. Không vô hiệu hóa filter chain hoặc chuyển `anyRequest().permitAll()` chỉ để giữ availability.

### 13.4. Connection/read timeout và retry budget

Spring Security documentation nêu các timeout mặc định của introspection client trong một số implementation; **không nên dựa vào mặc định** để đáp ứng latency SLO. Thiết kế:

- Đo `introspection_latency_p95/p99`.
- Chọn connection/read timeout theo ngân sách API và RTT thực tế.
- Retry với backoff có giới hạn chỉ khi an toàn và có đủ deadline.
- Chặn retry storm khi AS gặp outage; cân nhắc bulkhead/circuit breaker.
- Không log raw `Authorization`, token trong form body hoặc client secret khi lỗi.
- Phân biệt `invalid_token` với `AS_UNAVAILABLE` trong metrics.

Muốn điều chỉnh transport chính xác, đối chiếu API của `SpringOpaqueTokenIntrospector` / `RestClientOpaqueTokenIntrospector` và cấu hình REST client thuộc version đang dùng. Đây không phải việc giải quyết bằng cách tăng `expires_in` hoặc gia hạn token ở RS.

## 14. Caching introspection có an toàn không?

**Opaque resource server thông thường gọi AS introspection cho những request chưa có kết quả xác minh**, và Spring Security default configuration không nên được hiểu là đã có **distributed positive cache tuân thủ revocation SLO**. Nếu triển khai cache riêng, đó là **quyết định kiến trúc an ninh**:

| Vấn đề | Cần thiết kế |
|---|---|
| Cache key | Token fingerprint/HMAC + issuer/AS + resource/audience/policy context |
| Cache value | Chỉ metadata cần để xác minh, không lưu raw token trong key |
| Positive TTL | Không vượt token `exp`, giới hạn theo policy revoke |
| Negative caching | Rất thận trọng: AS/replica có thể lag sau issuance |
| Revocation | Event invalidation và TTL hữu hạn, đo revocation-to-denial |
| Multi-instance/region | Nhất quán/timing, bảo vệ khỏi stale `active:true` |
| Failover | Không dùng cache dương đã hết hạn khi AS unavailable |
| DPoP/mTLS | Cache metadata token **không thay** kiểm tra proof/cert request mới |

### 14.1. Công thức TTL bảo thủ

```text
positive_cache_ttl_seconds =
    min(configured_positive_ttl_seconds,
        max(0, exp_epoch_seconds - now_epoch_seconds))
```

Ví dụ token còn 4 giây đến `exp`, cache policy 15 giây: **không cache active thêm 15 giây**. Chỉ dùng tối đa phần còn lại và cần xét clock skew/metadata bắt buộc. Nếu introspection response không có `exp`, cache policy phải có quy tắc rất chặt hoặc từ chối những trường hợp không đủ bằng chứng thời hạn theo API contract.

### 14.2. Revocation-to-denial

```mermaid
sequenceDiagram
    participant R as Resource Server
    participant C as Introspection Cache
    participant A as Authorization Server
    Note over R: AT1 trước đó active=true
    R->>C: positive cache hit
    A->>A: revoke AT1
    Note over C: cache positive có thể còn TTL
    R->>C: request mới với AT1
    C-->>R: stale active=true nếu chưa invalidate
    R->>A: introspection sau TTL / invalidation
    A-->>R: active=false
    Note over R: Từ chối AT1, đo revocation-to-denial
```

**AS đã revoke không đảm bảo RS chặn tức thì nếu có cache dương**. Đặt và đo SLO thu hồi theo đường request thực tế. Không tuyên bố “opaque token revoke tức thời” mà bỏ qua TTL/replication.

## 15. Phân biệt token, grant và client credential

| Loại | Ai giữ? | Dùng ở đâu? |
|---|---|---|
| **Access token** | OAuth client | Gọi RS qua `Authorization: Bearer ...` hoặc token-bound profile |
| **Refresh token** | Client/token manager được phép | Gọi AS token endpoint để xin AT mới |
| **Introspection client ID/secret** | Resource Server | RS xác thực với AS introspection endpoint |
| **Client credentials của client_credentials grant** | Confidential OAuth client | Gọi AS token endpoint để xin AT |
| **RS service identity** | RS/gateway/mTLS mesh | Xác thực RS/hop nội bộ theo architecture |

**Dùng chung một secret cho frontend client, backend client và RS introspection** làm tăng blast radius khi một thành phần bị lộ. AS nên cấp RS credential có quyền tối thiểu **chỉ được introspect những loại token/resource cần thiết**, có lifecycle rotation riêng.

### 15.1. Bảo vệ secret và TLS

- Luôn dùng **HTTPS với chứng thư AS được xác minh** trong môi trường đáng tin.
- Không đặt introspection endpoint URL có chứa token/secret trong query string.
- Không log raw form `token=...` hoặc `Authorization: Basic ...`.
- Bảo vệ env var/Kubernetes Secret/secret manager bằng quyền cần thiết; secret có thể lộ qua process dump hoặc cấu hình Actuator nếu quản trị sai.
- Có quy trình rotate RS introspection credential **không làm mất quyền introspection trên mọi node cùng lúc**.
- Đảm bảo outbound network từ RS chỉ được gọi đúng AS endpoint; không lấy `introspection-uri` từ request HTTP user.
- Khi AS yêu cầu mTLS/private_key_jwt thay Basic, cần connector/introspector transport phù hợp, không giả định ba properties mặc định tự hỗ trợ mọi hình thức xác thực.

## 16. Token binding: DPoP/mTLS không tự bật bởi `opaquetoken`

**Ba thuộc tính `opaquetoken` chỉ cấu hình introspection**. Với token sender-constrained, RS còn phải xác minh quyền sở hữu khóa hoặc certificate:

| Token profile | Giá trị thường thấy | Bước thêm cần thiết |
|---|---|---|
| Bearer opaque | `Authorization: Bearer AT` | Introspection + aud/scope/exp/object policy |
| DPoP-bound opaque (RFC 9449) | `Authorization: DPoP AT` + `DPoP` proof | Signature/JWK, `cnf.jkt`, `htm`/`htu`/`iat`/`jti`/`ath`/nonce theo profile |
| mTLS-bound opaque (RFC 8705) | Có thể vẫn `Authorization: Bearer AT` | Client TLS cert, `cnf["x5t#S256"]` và channel trust |

**Không tự coi Spring Security opaque starter mặc định đã enforce DPoP/mTLS token binding**. Tùy version/kiến trúc, cần hỗ trợ framework cụ thể hoặc xác minh ở gateway/RS qua integration được thiết kế kỹ. Không downgrade DPoP-bound token thành bearer thuần vì parser chưa hỗ trợ proof.

### 16.1. Kiểm soát ở gateway

Nếu TLS terminate tại gateway, backend không trực tiếp thấy client certificate. Không tin một header như `X-Client-Cert` do Internet client tự đặt; chỉ tin thông tin đã được gateway xác minh, chuyển qua kênh nội bộ có xác thực, và chặn bypass gateway. Với DPoP, `htu` phải khớp URI external theo canonicalization đáng tin, không dựa vào host header do client giả mạo.

## 17. Bật opaque token Resource Server trên WebFlux khác gì?

Các property `spring.security.oauth2.resourceserver.opaquetoken.*` tương tự về mục đích trên Servlet và reactive stack, nhưng code **khác kiểu**:

| Servlet / Spring MVC | Reactive / Spring WebFlux |
|---|---|
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `HttpSecurity` | `ServerHttpSecurity` |
| `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| `BearerTokenAuthenticationFilter` theo Servlet pipeline | Reactive authentication WebFilter pipeline |
| `@EnableWebSecurity` | `@EnableWebFluxSecurity` |

Ví dụ cấu hình Reactive minh họa:

```java
package com.example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
public class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/api/**").authenticated()
                .anyExchange().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            )
            .build();
    }
}
```

**Code này chỉ chứng minh cách bật authentication ở WebFlux**, chưa áp scope/audience. Nếu dự án là Spring MVC, không thêm `ServerHttpSecurity` rồi mong hai security stack tự hoạt động cùng nhau. Khi viết reactive custom introspector, phải dùng `ReactiveOpaqueTokenIntrospector` và mô hình bất đồng bộ đúng, không chặn event-loop bằng I/O đồng bộ.

## 18. Kiểm thử nhanh bằng cURL

Sau khi bật ứng dụng với AS test đã đăng ký introspection credential, chạy:

### 18.1. Không có access token

```bash
curl -i https://orders.example.test/api/orders/123
```

Kỳ vọng: **401 Unauthorized** khi route được bảo vệ, trừ khi cấu hình matchers khác đi. Response có thể có `WWW-Authenticate: Bearer` theo RFC 6750.

### 18.2. Có access token hợp lệ

```bash
curl -i \
  -H 'Authorization: Bearer <VALID_OPAQUE_AT_FOR_ORDERS_API>' \
  https://orders.example.test/api/orders/123
```

Kỳ vọng: chỉ được phép khi token **active**, đúng audience/scope, đối tượng nghiệp vụ và route được phép. Chú ý một token test hợp lệ phải do **AS test thật** cấp hoặc được thiết lập qua stub được kiểm soát; placeholder trên không phải token có thể dùng.

### 18.3. Token không hợp lệ hoặc đã revoke

```bash
curl -i \
  -H 'Authorization: Bearer <INVALID_OR_REVOKED_TEST_AT>' \
  https://orders.example.test/api/orders/123
```

Kỳ vọng: không thể vào controller, thường trả **401** khi introspection xác nhận inactive.

### 18.4. Token active nhưng thiếu scope

```bash
curl -i \
  -H 'Authorization: Bearer <ACTIVE_READ_ONLY_TEST_AT>' \
  -X POST https://orders.example.test/api/orders
```

Kỳ vọng: **403 Forbidden** nếu endpoint cần `SCOPE_orders:write` và token chỉ có `orders:read`. Nếu endpoint POST còn yêu cầu body, test harness nên chuẩn bị body hợp lệ để không nhầm lỗi validation 400 với lỗi authorization.

### 18.5. Không đưa token thật vào tài liệu chia sẻ

- Không đính nguyên `curl -v`/HAR chứa header Authorization vào ticket, log hoặc chat.
- Không đặt token trong URL query; chỉ dùng Bearer header khi profile cho phép.
- Nếu cần bằng chứng test, dùng **fake/canary credential**, mã request ID và expected HTTP status.
- Không dùng token production để trình diễn sự cố an ninh.

## 19. Kiểm thử authorization bằng `spring-security-test`

Spring Security Test cung cấp request post-processor `opaqueToken()` để **giả lập authenticated opaque principal** trong test MVC. Đây là cách nhanh để kiểm tra route/authority, nhưng **không thực hiện HTTP introspection thực**: nó bỏ qua đoạn gọi AS.

### 19.1. Ví dụ test rule scope trên MockMvc

```java
package com.example.orders.api;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(properties = {
    "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri=https://as.example.test/introspect",
    "spring.security.oauth2.resourceserver.opaquetoken.client-id=test-rs",
    "spring.security.oauth2.resourceserver.opaquetoken.client-secret=fake-only-for-tests"
})
@AutoConfigureMockMvc
class OrdersSecurityTest {

    @Autowired
    private MockMvc mvc;

    @Test
    void requestWithoutTokenIsUnauthorized() throws Exception {
        mvc.perform(get("/api/orders/123"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void missingWriteScopeIsForbidden() throws Exception {
        mvc.perform(post("/api/orders")
                .with(opaqueToken().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders:read"))))
            .andExpect(status().isForbidden());
    }
}
```

**Giải thích ranh giới test:**

- Đã giả lập authenticated token để kiểm tra route authorization; **không chứng minh AS thực sự trả `active:true`**.
- Test giả định đã có controller/mapping tương ứng và security configuration ở mục 5.
- Nếu code dùng `@EnableMethodSecurity`, thêm test service/controller riêng cho các annotation.
- `@SpringBootTest` sẽ load toàn context; dependency và auto-configuration có thể khác giữa Boot 3/4, cần điều chỉnh test import theo phiên bản.

### 19.2. Những gì MockMvc `opaqueToken()` chưa kiểm thử

| Điều | `opaqueToken()` mock có chứng minh không? |
|---|---|
| Route `GET` cần `SCOPE_orders:read` | **Có**, khi dùng mock authorities phù hợp |
| Route `POST` thiếu `SCOPE_orders:write` phải 403 | **Có**, khi controller/rule đúng |
| AS introspection URL/credential đúng | **Không** |
| AS trả `active:false` được Spring từ chối | **Không** |
| Mất kết nối tới AS được fail closed | **Không** |
| Audience custom introspector thực sự chạy với AS response | **Không**, nếu mock bypass authentication |
| RS cache đúng expiration/revocation SLO | **Không** |
| Proof DPoP/mTLS được kiểm tra | **Không** |

Vì vậy phải có thêm **integration test qua đường HTTP thật**, không chỉ test authorities giả.

## 20. Integration test với AS stub

Một HTTP mock server (ví dụ WireMock hoặc MockWebServer trong môi trường test) có thể đóng vai introspection endpoint. Cấu hình `application-test.yml` trỏ tới **endpoint loopback/test network**, tuyệt đối không dùng production credentials.

### 20.1. Stub response active

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": "orders-api",
  "client_id": "orders-portal",
  "sub": "employee-123",
  "exp": 1893456000
}
```

Kịch bản: client gửi AT test, stub nhận **POST form `token=...`** với Basic credentials dành cho test, Spring introspector chấp nhận và route GET có thể trả thành công nếu domain policy cũng đạt.

### 20.2. Stub response inactive

```json
{"active": false}
```

Kịch bản: cùng request phải bị từ chối ở authentication layer. Test không để controller xử lý.

### 20.3. Stub response sai audience

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": "payments-api",
  "exp": 1893456000
}
```

Kỳ vọng: **audience-checking introspector** mục 8 từ chối. Đây là test quan trọng để không tạo lỗ hổng token substitution, vì `active:true` và scope đúng chưa đủ.

### 20.4. Stub outage/timeout

Trả 500/503/429, làm chậm response vượt timeout, hoặc trả JSON sai schema. Kỳ vọng:

- Request **không được vào controller** nếu không có kết quả token tin cậy còn hạn.
- Không log raw AT/RS client secret từ HTTP error object.
- Metrics phân biệt AS outage với token inactive.
- HTTP status trả client theo **hợp đồng error handling đã cấu hình/test**, không giả định Spring mặc định luôn dùng 503.

### 20.5. Kiểm thử đường dây thực

```mermaid
flowchart LR
    T[Integration Test] --> H[Spring Security HTTP Filter]
    H --> I[OpaqueTokenIntrospector]
    I --> M[Mock Introspection Server]
    M --> I
    I --> G[Audience and Scope Guards]
    G --> C[Controller / Service]
    T --> O[Assert HTTP status, no token leakage]
```

Không mock `OpaqueTokenIntrospector` trong integration test dành cho introspection; nếu mock từ đầu, không thể bắt được lỗi cấu hình `client-id`/`client-secret`/URI hoặc parser response.

## 21. Debug và khắc phục lỗi theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| API trả 401 dù có token | AT inactive/expired/revoked, sai AS, header sai | Xác minh token ở AS test, đúng `Authorization`, request ID |
| 401 khi gọi introspection | Credential của **RS với AS** sai hoặc thiếu quyền | `client-id`/`client-secret`, client auth policy của AS |
| 403 khi dùng AT active | Thiếu `SCOPE_...` hoặc quyền domain | Scope từ AS, authority mapping, matcher/method security |
| 404 do API chưa tồn tại | Route/controller không được khai báo | Không nhầm với lỗi token |
| Mọi API vào được không cần AT | Filter chain không bảo vệ route, `permitAll` hoặc matcher sai | Dump security chain bằng diagnostics an toàn, kiểm tra order |
| `opaqueToken()` không hoạt động | Thiếu starter, nhầm config JWT, custom chain bỏ nhánh opaque | Dependency tree, active properties, filter chain |
| Startup fail vì thiếu credential | Env var không được inject | Secret manager/env mapping, property names chính xác |
| SSL handshake error | Chứng thư/TLS trust/hostname sai | Truststore, CA, SAN/hostname, mTLS requirements |
| AS latency cao khiến request chậm | Mỗi request cần introspection hoặc AS quá tải | Timeout budget, AS p99, cache được duyệt |
| Invalid token sau khi AS vừa cấp | Replica lag, sai issuer, AS store chưa đồng bộ | Read-after-write, token state consistency |
| Token dành Payments vẫn dùng ở Orders | RS chưa kiểm tra `aud` | Thêm audience guard và test negative |
| AT đúng scope nhưng đọc được tenant khác | Thiếu object-level authorization | Kiểm tra service owner/tenant ACL |
| Exception chứa raw token | Logger ghi request/HTTP config | Redact theo allowlist, test APM/tracing |
| Sai 401/503 khi AS timeout | Error translation thiếu phân loại | Test security filter exception handling |
| `SCOPE_orders:read` không có | AS trả `scope` không đúng contract hoặc custom converter sai | Kiểm tra response shape và mapper |
| Thay AS credential làm mọi RS lỗi | Không có overlap/canary hoặc rollout lệch | Quản lý rotation/secret versions |
| Revoke AT nhưng RS còn cho phép | Positive cache hoặc replica lag | Đo revocation-to-denial, invalidation/TTL |

### 21.1. Phân biệt 401 do user token và 401 từ AS

```text
Client -> RS -> AS introspection
               AS HTTP 200 {"active":false} -> Token bị từ chối.
               AS HTTP 401                -> Caller RS chưa được xác thực.
               AS HTTP 503                -> Introspection service lỗi.
```

Không ghi log “User token invalid” chỉ vì AS trả **HTTP 401 cho introspection caller**. Điều này gây logout storm và che giấu sự cố client-secret rotation.

### 21.2. Kiểm tra health đúng phạm vi

`/actuator/health` trả 200 **không chứng minh** một request bearer thật sẽ introspect được. Có thể cần thêm một synthetic probe bằng test credential và endpoint được bảo vệ trong môi trường kiểm soát. Tránh đưa Bearer token/Basic credential vào health response, actuator `/env`, `/configprops` hoặc logs.

## 22. Cấu hình nâng cao và production-readiness

### 22.1. Multiple AS / issuer

Nếu một RS nhận token từ nhiều AS, **không nhận issuer do client khai rồi gọi introspection URI tương ứng**. Điều đó có thể tạo SSRF hoặc tin AS không được ủy quyền. Cần một **trust registry allowlisted** với issuer/resource policy rõ, credential phân biệt và không có cross-issuer token confusion.

### 22.2. Rate limiting và backpressure

Một request bearer không hợp lệ cũng có thể kích hoạt introspection call. Nếu attacker gửi lượng lớn token giả, AS và RS có thể bị ép tải. Áp:

- Rate limit/abuse controls tại gateway và RS.
- Timeout, bounded concurrency và connection pooling cho HTTP client.
- Circuit breaker theo dependency, không chuyển sang allow-all.
- Negative cache có giới hạn **rất thận trọng** khi AS issuance có replication lag.
- AS-side quota và log code không chứa raw token.

### 22.3. CORS, CSRF và cookies

**CORS không xác thực Bearer token**; nó là chính sách truy cập qua browser. Nếu API cho phép browser gọi trực tiếp, chỉ cấu hình allowed origins, methods và headers theo nhu cầu. Không hiểu `Access-Control-Allow-Origin: *` là giải pháp OAuth.

**CSRF:** REST API stateless xác thực **chỉ bằng bearer token tự gắn trong header** có threat model khác BFF sử dụng cookie. `csrf.disable()` chỉ là lựa chọn **sau khi xác minh** không có luồng cookie/browser ambient credentials cần CSRF protection.

### 22.4. Môi trường và secret injection

| Environment | Kỳ vọng |
|---|---|
| Local | AS stub/IdP test, credential giả, không dùng token production |
| CI | Inject secret test ngắn hạn, không echo env, test redaction |
| Staging | TLS/AS endpoint gần production, load/revocation test |
| Production | Secret manager, audit access, credential rotation, no debug headers |

Không đưa `OAUTH2_RS_INTROSPECTION_CLIENT_SECRET` vào Docker image hoặc file `application.yml` commit. Cấu hình runtime phải có kiểm tra secret thực sự được cấp và không hiện ở actuator/logging endpoints.

## 23. Ví dụ kiến trúc Orders API

Orders API được triển khai với:

- **Spring Boot Resource Server:** nhận opaque AT.
- **Authorization Server:** cấp AT và cung cấp RFC 7662 introspection.
- **OAuth client:** Orders Portal lấy AT theo Authorization Code + PKCE, hoặc backend worker lấy AT theo `client_credentials` phù hợp.
- **Orders DB:** chứa đơn hàng gắn tenant/owner; không chứa raw access token để ra quyết định authorization.
- **Gateway:** TLS termination, rate limit, không log `Authorization`.

### 23.1. Một request đọc đơn hàng

```text
1. Client gửi GET /api/orders/123 với Bearer AT1.
2. Spring Security nhận AT1 và gọi AS /introspect.
3. AS xác nhận active=true, aud=orders-api, scope=orders:read.
4. Custom audience guard xác nhận aud đúng Orders.
5. Filter-chain rule xác nhận SCOPE_orders:read.
6. OrderService kiểm tra subject/tenant có quyền đọc #123.
7. API trả nội dung được phép, không trả token/introspection metadata raw.
```

### 23.2. Một request ghi đơn hàng

Client gửi AT1 chỉ có `orders:read` tới POST `/api/orders`. Dù introspection `active:true` và audience đúng, filter chain từ chối vì thiếu `SCOPE_orders:write`, thường trả **403**. Không cần gọi database để “thử xem user có quyền ghi hay không”.

### 23.3. Thu hồi token sau sự cố

AS đánh dấu AT1 revoked; introspection mới trả `active:false`. Nếu RS không cache, request tiếp theo sẽ gọi AS và bị từ chối. Nếu triển khai positive cache, có **cửa sổ TTL** cần được kiểm soát/đo. Không cố làm “token hết hạn ngay” bằng cách thay `expires_in` ở client; RS dựa trên AS/expiration policy thực.

### 23.4. Khi AS bị outage

Nếu RS không có metadata tin cậy còn hạn, nó không được tự cho qua AT1. Cấu hình exception handling cần trả lỗi dịch vụ phù hợp; APM/logs chỉ ghi `request_id`, `AS_UNAVAILABLE`, latency và code, không log AT1/secret introspection.

## 24. Ma trận kiểm thử hoàn chỉnh

| Ca kiểm thử | Điều kiện đầu vào | Kỳ vọng |
|---|---|---|
| Không có Authorization | GET endpoint bảo vệ | 401 |
| Bearer token giả | AS trả `active:false` | 401, không chạy controller |
| AT active | Đúng aud/scope/tenant | API cho phép theo policy |
| `scope=orders:read` | GET route đọc | Được xét tiếp ở service |
| `scope=orders:read` | POST route ghi | 403 |
| Scope không có prefix | AS trả `orders:read` | Spring map `SCOPE_orders:read` khi contract phù hợp |
| Chỉ có `ROLE_orders:read` | Matcher dùng `SCOPE_orders:read` | Không tự coi tương đương |
| Sai audience | `aud=payments-api` ở Orders | Bị custom introspector từ chối |
| `aud` vắng | API bắt buộc aud | Từ chối |
| `aud` dạng array | Có/không chứa `orders-api` | Đúng policy membership |
| `client_id` đúng, `aud` sai | Client thuộc hệ nhưng resource sai | Từ chối |
| AT hết hạn | AS trả inactive | Từ chối |
| AT revoked | AS trả inactive | Từ chối |
| AS trả `active=true` sai contract | Thiếu metadata bắt buộc khác | Custom policy từ chối |
| Token nằm ở query | `?access_token=...` | Không hỗ trợ/không ghi log raw token |
| Dùng refresh token gọi RS | RT không phải AT hợp lệ | Từ chối |
| Header Authorization lặp | HTTP request nhập nhằng | Parser/filter từ chối an toàn |
| AS introspection credential sai | AS 401 caller auth | Không cho qua, báo lỗi tích hợp |
| AS rate limit | HTTP 429 | Không bypass filter, retry budget có giới hạn |
| AS timeout | Không có cache còn hạn | Fail closed |
| AS lỗi TLS | Cert/CA sai | Fail closed, sửa trust config |
| AS malformed JSON | Không có `active` boolean hợp lệ | Không chấp nhận |
| Token test chỉ có format JWT | RS đang ở opaque mode | Theo introspection contract, không tự decode |
| RS cache còn 5s, `exp` còn 2s | Có caching custom | Không dùng positive quá `exp` |
| AT revoked trong TTL cache | AS state thay đổi | Đo revocation-to-denial, invalidation |
| Multi-AS registry | Client gửi issuer/URL không nằm allowlist | Không cho tạo introspection endpoint tùy ý |
| Lộ client secret | RS credential compromise | Rotate/disable, đánh giá quyền caller |
| DPoP-bound AT nhưng không proof | RS policy DPoP required | Không hạ cấp sang Bearer |
| mTLS-bound AT với cert sai | `cnf` mismatch | Từ chối |
| Object-level denial | Cùng scope nhưng tenant khác | 403/404 theo policy |
| Actuator endpoint public | Chỉ health path được phép | Các actuator nhạy cảm bị chặn |
| CSRF + cookie auth | Mixed session/BFF app | Không tắt CSRF tùy tiện |
| APM request dump | Introspection/token request | Không log bearer/RT/secret |
| Security chain ordering | Có nhiều filter chains | Route dùng đúng chain |
| Boot profile mismatch | `application-test.yml` vs production | Đúng AS URI/credential theo environment |
| Bean override | Có custom `OpaqueTokenIntrospector` | Không bypass AS; có audience guard |
| MockMvc `opaqueToken()` | Bypass network introspection | Chỉ xác nhận authorization/matcher |
| End-to-end stub | RS gọi AS test qua HTTP | Thấy đúng form/body/credential và response handling |

## 25. Những nhầm lẫn phổ biến

**“Chỉ cần cài `spring-boot-starter-security` là tự introspect token.”** Không đủ. Cần OAuth2 Resource Server support và opaque configuration.

**“Spring Boot RS chính là server cấp token.”** Sai. RS xác minh; AS cấp/thu hồi và quản lý token.

**“Opaque token là JWT đã mã hóa.”** Không nhất thiết. Opaque thường là token reference/secret, metadata ở AS.

**“Opaque token luôn có format cố định nên có thể parse `exp` tại RS.”** Sai. RS hỏi AS hoặc dùng contract phù hợp.

**“`jwt.issuer-uri` và `opaquetoken.introspection-uri` thay nhau được.”** Không. Đó là hai chiến lược validation khác nhau.

**“Có `active:true` thì route nào cũng được phép.”** Sai. RS còn cần audience, scope, object/tenant permission.

**“Spring tự kiểm tra `aud` đúng API nếu khai báo client ID.”** Không mặc nhiên. Phải khai báo audience policy, thường qua custom introspector hoặc authorization component.

**“`SCOPE_orders:read` và `ROLE_orders:read` giống nhau.”** Sai. Prefix và semantics khác nhau.

**“Thêm `SecurityFilterChain` thì Boot vẫn tự áp mọi rule cũ.”** Không nên giả định. Custom filter chain thay security policy mặc định và cần rà soát matcher.

**“Không dùng `@EnableWebSecurity` là luôn không an toàn.”** Không đúng. Điều quan trọng là bean/filter chain có hiệu lực trong Spring Boot thực tế.

**“Bật `opaqueToken()` thì RS tự xác minh DPoP/mTLS.”** Không mặc nhiên. Cần integration sender constraint riêng.

**“HTTP 401 từ introspection có nghĩa AT của user bị revoke.”** Sai. Thường là credential RS với AS không hợp lệ; `200 active:false` mới là response token inactive chuẩn.

**“AS timeout thì cho user qua để không gián đoạn.”** Sai. Không có token validity đáng tin thì phải fail closed.

**“Một `@ControllerAdvice` sẽ xử lý mọi authentication exception.”** Không chắc. Lỗi authentication có thể xảy ra trong security filter chain **trước controller**.

**“Opaque introspection có cache an toàn mặc định với mọi revoke SLO.”** Không. Cần chủ động thiết kế caching và invalidation nếu thêm.

**“Token bị revoke ở AS luôn bị mọi RS từ chối tức thời.”** Không khi có positive cache, replica lag hoặc request đã qua checkpoint.

**“MockMvc `opaqueToken()` chứng minh cấu hình introspection URI đúng.”** Sai. Nó mock authentication, không gọi AS.

**“RS client-secret có thể commit vào `application.yml` vì chỉ backend đọc.”** Không an toàn. Repo, log và runtime diagnostics có thể làm secret bị lộ.

**“OAuth2 resource server chặn hoàn toàn CSRF và XSS.”** Không. OAuth Bearer API authentication không thay các kiểm soát web và session.

**“Tắt CSRF là bắt buộc với mọi REST API.”** Không. Xem mô hình cookie, browser và CSRF threat trước khi tắt.

## 26. Checklist từ cấu hình đến production

1. Xác nhận dự án dùng **Spring Boot/Spring Security phiên bản nào**, Servlet hay WebFlux.
2. Thêm đúng **Resource Server starter** theo BOM; không trộn Spring Security jars/version thủ công.
3. AS có RFC 7662 introspection endpoint được bảo vệ bằng TLS.
4. Cấp **credential riêng cho RS** với quyền introspection tối thiểu.
5. Cấu hình `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri` đúng.
6. Inject `client-id` và `client-secret` qua secret management, không commit/echo.
7. Có `SecurityFilterChain` thực sự bật `oauth2ResourceServer(...opaqueToken(...))` nếu tự cấu hình.
8. Bảo vệ route theo `SCOPE_` hoặc policy chặt hơn; `denyAll` khi matcher chưa được phê duyệt.
9. Định nghĩa route public/health **ít nhất có thể**, bảo vệ Actuator endpoints.
10. Chỉ `csrf.disable()` nếu chắc chắn đây là bearer-only stateless API, không có cookie-based auth.
11. Xác minh `active` và metadata cần thiết theo RFC 7662; không tự suy từ hình dạng token.
12. **Bắt buộc audience check** cho API cần audience; từ chối `aud` thiếu/sai.
13. Duy trì **object/tenant authorization** ở service layer.
14. Kiểm thử `GET` read vs `POST` write, missing/invalid token và đúng authority prefix.
15. Không coi AS introspection HTTP 401 là `active:false` của bearer AT.
16. Đặt timeout/retry budget hợp lý; **fail closed** khi AS không xác minh được.
17. Phân biệt token invalid 401, thiếu quyền 403, AS outage theo API error contract.
18. Nếu cache introspection, positive TTL **không vượt `exp`**, có revoke invalidation/SLO.
19. Không log `Authorization`, introspection form body, HTTP client exception config hoặc raw token.
20. Giới hạn quyền/retention của logging, tracing, APM và secret-containing diagnostics.
21. Đánh giá DPoP/mTLS riêng nếu hệ thống dùng sender-constrained token; **không downgrade**.
22. Với nhiều filter chains/AS issuers, kiểm tra route matching và trusted issuer registry.
23. Chạy **MockMvc authorization tests** và **HTTP integration tests** với mock AS.
24. Kiểm thử revoke, client disabled, token expired, AS rate limit/timeout và multi-region consistency.
25. Có runbook rotate RS introspection credential/cert và khôi phục khi AS outage.
26. Đo `introspection_latency`, 401/403 theo reason code, AS error rate, cache hit và revocation-to-denial latency.
27. Không tuyên bố hoàn tất chỉ vì app khởi động; **phải chứng minh request thật bị chặn/cho phép đúng**.

## 27. Tóm tắt cấu hình tối thiểu

Một dự án Spring Boot 3.x đã có AS introspection endpoint có thể bắt đầu từ ba thành phần:

**Dependency:**

```groovy
implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
```

**Application configuration:**

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: ${OAUTH2_RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH2_RS_INTROSPECTION_CLIENT_SECRET}
```

**Security chain:**

```java
@Bean
SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(auth -> auth.anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
```

Sau khi xác nhận tích hợp tối thiểu, chuyển sang cấu hình production với **scope matcher, audience guard, object-level authorization, secure secrets, timeout, error handling và các bài test bảo mật**. **Ba thành phần này chỉ bật opaque Resource Server, chưa thay thế toàn bộ threat model**.

## 28. Kết luận

Để **bật opaque token Resource Server trong Spring Boot**, cài OAuth2 Resource Server support, cấu hình `spring.security.oauth2.resourceserver.opaquetoken` với **introspection URI + credential của RS**, và bật `oauth2ResourceServer(...opaqueToken(...))` khi có `SecurityFilterChain` tùy chỉnh. Spring Security sẽ xử lý Bearer token, gọi AS theo **RFC 7662**, tạo `Authentication` và chuyển `scope` thành `SCOPE_` authorities để thực thi authorization.

Điểm quyết định độ an toàn không nằm ở một dòng cấu hình mà ở **chuỗi điều kiện**: token do AS đáng tin xác nhận đang active, đúng **audience**, đủ **scope**, chưa hết hạn/bị revoke, có **sender proof** nếu token bound, và subject được phép thao tác trên object/tenant cụ thể. Khi AS không khả dụng, RS phải **fail closed**; nếu thêm cache, cần giới hạn bởi `exp` và mục tiêu thu hồi. Kết hợp **secret management, test tích hợp thật, logging không chứa token và đo revocation-to-denial**, ứng dụng Spring Boot mới vận hành như một Resource Server an toàn thay vì chỉ “nhận được header Bearer”.

**Tài liệu tham khảo chính thức:** [Spring Security — OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html); [Spring Security — Servlet OAuth2 Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/); [Spring Boot — OAuth2 Security configuration](https://docs.spring.io/spring-boot/reference/security/oauth2.html); [Spring Security — Reactive Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html); [Spring Security 6.5 — OAuth2 migration to 7](https://docs.spring.io/spring-security/reference/6.5/migration-7/oauth2.html). **RFC 6749** (OAuth 2.0 Framework); **RFC 6750** (Bearer Token Usage); **RFC 7009** (Token Revocation); **RFC 7662** (Token Introspection); **RFC 8705** (mTLS); **RFC 9449** (DPoP); **RFC 9700** (OAuth 2.0 Security BCP).
