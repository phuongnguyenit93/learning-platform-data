# BearerTokenAuthenticationFilter trong Spring Security: xử lý opaque access token từ HTTP request đến SecurityContext

> **Chương:** Spring Security  
> **Bài học:** BearerTokenAuthenticationFilter  
> **Ngữ cảnh:** Dịch vụ OAuth 2.0 dùng opaque access token; Authorization Server (AS) lưu trạng thái token, Resource Server (RS) xác minh thông qua RFC 7662 introspection.  
> **Mục tiêu:** Nắm chính xác vị trí và trách nhiệm của `BearerTokenAuthenticationFilter`, hiểu luồng extraction → authentication → introspection → `SecurityContext` → authorization; cấu hình Spring Security Servlet an toàn; phân biệt JWT/opaque token, xử lý lỗi, tùy biến resolver/converter, kiểm scope/audience, bảo vệ caching và viết integration tests.

## 1. BearerTokenAuthenticationFilter là gì?

`BearerTokenAuthenticationFilter` là filter của **Spring Security Servlet stack** dùng để xác thực HTTP request có **OAuth 2.0 Bearer access token**. Class nằm ở package:

```java
org.springframework.security.oauth2.server.resource.web.authentication
    .BearerTokenAuthenticationFilter
```

Nó kế thừa `org.springframework.web.filter.OncePerRequestFilter`, tích hợp vào Spring Security `SecurityFilterChain` và thường được cấu hình qua:

```java
http.oauth2ResourceServer(oauth2 ->
    oauth2.opaqueToken(Customizer.withDefaults())
);
```

Khi request có header:

```http
GET /api/orders/123 HTTP/1.1
Host: orders.example.com
Authorization: Bearer <opaque-access-token>
```

filter lấy Bearer token, chuyển thành một `Authentication` **chưa xác thực**, giao cho `AuthenticationManager` và, khi thành công, đặt `Authentication` **đã xác thực** vào `SecurityContext` cho phần còn lại của request.

**Bản thân filter không tự gọi endpoint introspection hay giải mã JWT.** Những việc đó thuộc lớp `AuthenticationProvider` được `AuthenticationManager` chọn theo cấu hình resource server.

## 2. Ba lớp trách nhiệm: extraction, authentication, authorization

Dễ nhầm một lớp xử lý hết tất cả, nhưng Spring Security tách rõ:

| Trách nhiệm | Thành phần | Câu hỏi |
| --- | --- | --- |
| **Extraction** | `BearerTokenAuthenticationFilter` và `BearerTokenResolver`/`AuthenticationConverter` | Request có mang Bearer token không? Token lấy từ đâu? |
| **Authentication** | `AuthenticationManager` và `OpaqueTokenAuthenticationProvider` hoặc `JwtAuthenticationProvider` | Token có hợp lệ và có thể tạo principal/authorities không? |
| **Authorization** | `AuthorizationFilter`, `AuthorizationManager`, method security, business service | Principal này có được gọi endpoint/thao tác/tài nguyên cụ thể không? |

Ví dụ một token đang active nhưng chỉ có `orders:read`:

- **Authentication:** token hợp lệ, principal được xác thực.
- **Authorization:** `GET /api/orders/123` có thể qua scope check; `POST /api/orders` cần `orders:write` thì bị chặn.
- **Business authorization:** ngay cả `GET` có scope đúng, đơn hàng 123 có thể thuộc người khác; API vẫn phải từ chối theo owner/tenant/ACL.

**Filter không thay thế authorization ở endpoint hoặc database.** Một request qua `BearerTokenAuthenticationFilter` không đồng nghĩa được phép đọc mọi tài nguyên.

## 3. Bối cảnh OAuth 2.0 opaque access token

Opaque access token là một chuỗi credential thường không tự chứa các claims mà RS có thể đọc trực tiếp. AS có thể lưu:

```text
opaque token T (client giữ) 
    |
    +--> AS token state:
         token_hash / token_ref
         active/revoked
         issuer, client_id, grant_id
         sub, scope, audience
         nbf, exp
         optional sender binding
```

RS nhận T, gọi introspection endpoint của AS và nhận metadata như:

```json
{
  "active": true,
  "sub": "orders-user-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893492900
}
```

Trong Spring Security, **`OpaqueTokenIntrospector` làm nhiệm vụ introspect**. `OpaqueTokenAuthenticationProvider` dùng kết quả để tạo `Authentication` được chấp nhận bởi `AuthenticationManager`.

`BearerTokenAuthenticationFilter` đứng **trước** bước này: nó chỉ chuyển request thành yêu cầu xác thực. Vì thế cùng một filter có thể được dùng cho JWT hoặc opaque token; khác nhau là provider phía sau.

## 4. Sơ đồ đường đi của một HTTP request

```mermaid
flowchart TD
    REQ[HTTP GET /api/orders/123] --> PROXY[Trusted ingress / reverse proxy]
    PROXY --> SFC[FilterChainProxy - matching SecurityFilterChain]
    SFC --> BTF[BearerTokenAuthenticationFilter]
    BTF --> RES[BearerTokenResolver / AuthenticationConverter]
    RES -->|Không tìm thấy token| NEXT[Tiếp tục chain chưa được Bearer-authenticate]
    RES -->|Malformed token| ERR[BearerTokenAuthenticationEntryPoint]
    RES -->|Tìm thấy opaque T| BTAT[BearerTokenAuthenticationToken]
    BTAT --> AM[AuthenticationManager]
    AM --> OTP[OpaqueTokenAuthenticationProvider]
    OTP --> INT[OpaqueTokenIntrospector]
    INT --> AS[Authorization Server RFC 7662]
    AS -->|active=false / lỗi| ERR
    AS -->|active=true + metadata| OTP
    OTP -->|BearerTokenAuthentication| BTF
    BTF --> CTX[SecurityContextHolder]
    CTX --> AUTHZ[AuthorizationFilter / method security]
    NEXT --> AUTHZ
    AUTHZ -->|Thiếu quyền| DENIED[401/403 tùy ngữ cảnh]
    AUTHZ -->|Đủ quyền| CONTROLLER[Controller -> business ACL]
```

Sơ đồ nhấn mạnh hai tầng độc lập:

- **Xác thực token** xác định principal và granted authorities.
- **Ủy quyền request** kiểm endpoint, scope và quyền đối tượng cụ thể.

Nếu không có bearer token, filter thông thường **không tự trả 401 ngay**; nó tiếp tục chain. Một endpoint yêu cầu `authenticated()` sẽ bị từ chối bởi các thành phần authorization/exception handling phía sau.

## 5. Các class cần nhớ và quan hệ với nhau

| Class/interface | Package rút gọn | Vai trò |
| --- | --- | --- |
| `BearerTokenAuthenticationFilter` | `...resource.web.authentication` | Servlet filter khởi động Bearer authentication |
| `BearerTokenResolver` | `...resource.web` | Interface lấy chuỗi token từ `HttpServletRequest` |
| `DefaultBearerTokenResolver` | `...resource.web` | Resolver mặc định, ưu tiên Bearer trong Authorization header |
| `BearerTokenAuthenticationConverter` | `...resource.web.authentication` | Spring Security 7: chuyển request thành `Authentication` |
| `BearerTokenAuthenticationToken` | `...resource.authentication` | Request token authentication chưa xác thực |
| `AuthenticationManager` | `...security.authentication` | Điều phối authentication providers |
| `OpaqueTokenAuthenticationProvider` | `...resource.authentication` | Xác thực bằng opaque token introspection |
| `OpaqueTokenIntrospector` | `...resource.introspection` | Hợp đồng introspect token |
| `SpringOpaqueTokenIntrospector` | `...resource.introspection` | Triển khai HTTP introspection mặc định hiện đại |
| `BearerTokenAuthentication` | `...resource.authentication` | Authentication thành công cho opaque resource server |
| `OAuth2AuthenticatedPrincipal` | `...oauth2.core` | Principal và attributes/authorities từ AS |
| `BearerTokenAuthenticationEntryPoint` | `...resource.web` | Chuyển authentication failure thành HTTP Bearer challenge |
| `BearerTokenAccessDeniedHandler` | `...resource.web.access` | Xử lý thiếu quyền, hỗ trợ `insufficient_scope` |
| `SecurityContextHolder` | `...security.core.context` | Chứa trạng thái Authentication của request hiện tại |

Tên package ở bảng đã được rút gọn để dễ đọc; khi lập trình Java cần import đầy đủ theo API và phiên bản đang dùng.

**Đặc biệt:** `BearerTokenAuthenticationToken` là **đầu vào chưa xác thực**, còn `BearerTokenAuthentication` là **kết quả xác thực** điển hình của opaque-token provider. Không nhầm hai kiểu vì tên rất giống nhau.

## 6. Tại sao filter kế thừa OncePerRequestFilter?

`OncePerRequestFilter` giúp filter thực thi theo vòng xử lý request/dispatch theo cơ chế đánh dấu của Spring Web. Điều này tránh một số trường hợp lọc lặp không mong muốn trong cùng dispatch.

Tuy nhiên, **“once per request” không có nghĩa AS chỉ nhận introspection một lần trong toàn bộ đời sống token**. Hai HTTP requests độc lập có thể cùng dùng T và đều đi qua filter.

Ngoài ra cần lưu ý:

- Servlet async/error dispatch có các quy tắc riêng.
- Nhiều `SecurityFilterChain` có thể được khai báo nhưng một request được định tuyến vào chain phù hợp theo thứ tự matcher.
- Nếu developer vô tình đăng ký **hai filter giống nhau** qua Servlet container và Spring Security, hành vi có thể khó dự đoán.
- Filter không tự cache introspection cho request khác; caching là quyết định riêng của introspector/RS.

Không nên suy rằng `OncePerRequestFilter` giải quyết replay protection của bearer token. Một attacker có token bị đánh cắp vẫn có thể gửi **HTTP request mới** với cùng Bearer T.

## 7. Cấu hình tối thiểu Spring Boot với opaque token

Với ứng dụng Servlet dùng Spring Boot, dependency thuận tiện là starter Resource Server:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
```

Hoặc Gradle:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
}
```

**Không gắn version của Spring Security tùy tiện** nếu đang dùng BOM/dependency management của Spring Boot; cần khớp Java, Spring Boot và Spring Security theo bộ phiên bản được hỗ trợ.

Cấu hình ví dụ trong `application.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth/introspect
          client-id: orders-resource-server
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}
```

`OAUTH_INTROSPECTION_CLIENT_SECRET` phải được cấp bằng cơ chế môi trường/secret manager an toàn; **không commit secret thật vào source**.

Spring Boot có thể tự tạo `OpaqueTokenIntrospector` dựa trên properties nếu chưa có bean custom. Nhưng **không được trông chờ auto-config bảo vệ endpoint đúng yêu cầu nghiệp vụ**: cần kiểm `SecurityFilterChain` và authorization rules của ứng dụng.

## 8. SecurityFilterChain cấu hình rõ ràng

Ví dụ Java Servlet API dựa trên DSL của Spring Security hiện đại:

```java
package com.example.orders.security;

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
public class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            );

        return http.build();
    }
}
```

Điều kiện để ví dụ hoạt động:

- Có Spring Boot/Resource Server dependencies đúng phiên bản.
- Có introspection URI, client ID/secret hoặc bean `OpaqueTokenIntrospector` tương ứng.
- AS trả `active=true` và `scope` phù hợp khi token hợp lệ.
- RS được cấp quyền gọi endpoint introspection.
- **Các đường ngoài `/api/**` cần một `SecurityFilterChain` khác** nếu hệ thống phục vụ web pages, health endpoints hoặc actuator.

### Tại sao dùng `SessionCreationPolicy.STATELESS`?

API dùng bearer access token thường muốn xác thực mỗi HTTP request độc lập, không phụ thuộc vào session login browser. `STATELESS` giúp định hướng Spring Security không dùng `HttpSession` để lấy `SecurityContext` cho API.

Không biến `STATELESS` thành “cache không bao giờ được phép tồn tại”: introspection cache có thể có với TTL rõ, còn session state của end-user không nên được dùng như nguồn bearer authentication cho request khác.

## 9. Spring Security tạo filter ở đâu?

Khi cấu hình:

```java
http.oauth2ResourceServer(oauth2 ->
    oauth2.opaqueToken(Customizer.withDefaults())
);
```

DSL tạo/tích hợp các thành phần resource-server authentication vào `SecurityFilterChain` phù hợp, bao gồm filter Bearer và provider introspection.

**Không cần viết:**

```java
http.addFilterBefore(
    new BearerTokenAuthenticationFilter(authenticationManager),
    SomeOtherFilter.class
);
```

chỉ để kích hoạt opaque token. Đăng ký filter thủ công khi DSL đã thêm filter có thể dẫn đến cấu hình trùng, bypass/custom entrypoint sai hoặc khó xác định thứ tự. Chỉ làm thủ công khi thực sự có lý do kiến trúc và đã kiểm filter order/test đầy đủ.

Spring Security `FilterChainProxy` chọn chain theo `RequestMatcher`. Chỉ khai báo `SecurityFilterChain` có matcher `/api/**` không có nghĩa các route khác được bảo vệ tự động.

## 10. Luồng chi tiết bên trong BearerTokenAuthenticationFilter

Mô hình hóa thuật toán filter:

```text
1. Nhận HttpServletRequest/HttpServletResponse/FilterChain.
2. Dùng converter/resolver để lấy Bearer token.
3. Nếu không có token:
     chain.doFilter(request, response)
     return
4. Nếu token malformed/transport không hợp lệ:
     xử lý lỗi theo BearerTokenAuthenticationEntryPoint
     return
5. Tạo Authentication request (thường BearerTokenAuthenticationToken).
6. Lấy AuthenticationManager phù hợp và authenticate(...).
7. Nếu thành công:
     SecurityContext context = createEmptyContext()
     context.setAuthentication(authenticationResult)
     SecurityContextHolderStrategy.setContext(context)
     (lưu context nếu cấu hình SecurityContextRepository thích hợp)
     chain.doFilter(request, response)
8. Nếu authentication thất bại:
     clear security context
     gọi AuthenticationFailureHandler/EntryPoint phù hợp.
```

Đây là **pseudocode khái niệm**, không sao chép source code chính xác cho mọi patch version; internals thay đổi theo phiên bản.

Điểm quan trọng:

- Filter có thể dùng `AuthenticationManager` cố định hoặc `AuthenticationManagerResolver<HttpServletRequest>` cho multi-tenant/multi-issuer.
- Kết quả thành công là `Authentication` có principal/authorities, không phải chỉ boolean.
- `SecurityContextHolder` nên được sử dụng theo request, không giữ raw token vào biến static/global.
- Mặc định filter **không tự lưu SecurityContext lâu dài** vào một repository; việc lưu phải có chủ ý theo API/Javadoc tương ứng.

## 11. DefaultBearerTokenResolver lấy token từ đâu?

`DefaultBearerTokenResolver` được dùng mặc định cho Bearer token extraction theo RFC 6750.

Ví dụ hợp lệ:

```http
Authorization: Bearer abcd1234opaque
```

Mặc định:

| Vị trí | Hành vi mặc định | Nhận xét |
| --- | --- | --- |
| `Authorization: Bearer T` | Được hỗ trợ | Đường chuẩn nên dùng |
| `Authorization: Basic ...` | Không phải Bearer token | Filter này không xác thực Basic |
| `?access_token=T` trong query | **Tắt** | Tránh token lộ qua URL, log/referrer |
| `access_token=T` trong form body | **Tắt** | Chỉ bật khi có yêu cầu tương thích và đánh giá rủi ro |
| Header tùy biến `Proxy-Authorization` | Chỉ khi cấu hình | Không tự tin header từ client Internet |

Các API có thể tùy biến:

```java
DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
resolver.setAllowUriQueryParameter(false);
resolver.setAllowFormEncodedBodyParameter(false);
// Giữ Authorization header mặc định.
```

Không nên bật query token để “cho client cũ chạy”: OAuth bearer token trong URI dễ rò qua access logs, browser history, proxy caches và referrer. Nếu buộc hỗ trợ ngoại lệ, cần phạm vi/expiry hẹp, kiểm transport ambiguity và kế hoạch loại bỏ.

### Multiple token sources

Nếu một request chứa token ở nhiều vị trí (ví dụ header và query), resolver phải áp quy tắc tránh ambiguity theo RFC 6750. Không chọn token nào “thuận tiện” để bỏ qua cảnh báo cấu trúc request bất thường.

## 12. Spring Security 7: BearerTokenAuthenticationConverter

Một thay đổi API đáng chú ý từ Spring Security 7 là `BearerTokenAuthenticationConverter`, package:

```java
org.springframework.security.oauth2.server.resource.web.authentication
    .BearerTokenAuthenticationConverter
```

Converter này nhận `HttpServletRequest` và trả về `Authentication`, thông thường `BearerTokenAuthenticationToken` khi request có bearer token.

Ví dụ **chỉ để hiểu API**, không yêu cầu tự đăng ký filter:

```java
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.authentication.BearerTokenAuthenticationConverter;
import org.springframework.security.oauth2.server.resource.web.authentication.BearerTokenAuthenticationFilter;

class ManualFilterExample {
    static BearerTokenAuthenticationFilter build(
            AuthenticationManager authenticationManager) {
        DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
        BearerTokenAuthenticationConverter converter =
            new BearerTokenAuthenticationConverter();
        converter.setBearerTokenResolver(resolver);

        return new BearerTokenAuthenticationFilter(authenticationManager, converter);
    }
}
```

Đây là ví dụ Java dùng constructor có converter **từ Spring Security 7**, không phải một bean Spring được khuyến nghị đăng ký thủ công. Trong ứng dụng thông thường, DSL resource server vẫn là lựa chọn ưu tiên.

### 6.x và 7.x khác nhau thế nào?

| Vấn đề | Spring Security 6.x | Spring Security 7.x |
| --- | --- | --- |
| Bật resource server | `oauth2ResourceServer(...opaqueToken(...))` | DSL tương tự, khuyến nghị dùng DSL |
| Resolver mặc định | `DefaultBearerTokenResolver` | Vẫn có |
| Tùy biến extraction ở filter | Có setter `setBearerTokenResolver` | Setter **deprecated**; ưu tiên `BearerTokenAuthenticationConverter` |
| Authentication details source | Có setter trên filter | Setter trên filter **deprecated**; đặt vào converter |
| Constructor có converter | Không phải API cốt lõi của 6.x | Có từ 7.0 |
| Phương án ổn định cho ứng dụng | Tùy biến qua DSL `bearerTokenResolver` | **Vẫn ưu tiên DSL** thay vì tự dựng filter |

**Không sao chép API constructor có converter của 7.x vào dự án đang chạy 6.x mà chưa đối chiếu Javadoc version.** Hướng dẫn này dùng kiến thức chính thức từ tài liệu Spring Security 7 và nên kiểm thực tế với phiên bản application đang dùng.

## 13. Tùy biến resolver qua DSL: lựa chọn nên ưu tiên

Nếu cần đưa resolver riêng, cấu hình DSL sẽ an toàn hơn thay filter trực tiếp:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class BearerResolverConfiguration {

    @Bean
    BearerTokenResolver bearerTokenResolver() {
        DefaultBearerTokenResolver resolver =
            new DefaultBearerTokenResolver();
        resolver.setAllowUriQueryParameter(false);
        resolver.setAllowFormEncodedBodyParameter(false);
        return resolver;
    }

    @Bean
    SecurityFilterChain api(HttpSecurity http,
                            BearerTokenResolver bearerTokenResolver)
            throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2
                .bearerTokenResolver(bearerTokenResolver)
                .opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
```

Đây là ví dụ một `SecurityFilterChain` dành cho API-only app. Nếu app có web UI/session login hoặc đường public riêng, cần thêm matcher/chains đúng.

Cấu hình thông qua DSL giữ `AuthenticationEntryPoint`, `AuthenticationManager` và filter order nhất quán hơn so với việc chèn một filter tự tạo không qua resource-server configurer.

## 14. AuthenticationManager xử lý BearerTokenAuthenticationToken ra sao?

Sau khi filter tạo authentication request, `AuthenticationManager` điều phối tới provider có thể xử lý kiểu đó.

```mermaid
sequenceDiagram
    autonumber
    participant F as BearerTokenAuthenticationFilter
    participant M as AuthenticationManager
    participant P as OpaqueTokenAuthenticationProvider
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    F->>M: authenticate(BearerTokenAuthenticationToken T)
    M->>P: supports type? -> authenticate(T)
    P->>I: introspect(T)
    I->>AS: POST /introspect(token=T), RS credential
    AS-->>I: active=true + metadata
    I-->>P: OAuth2AuthenticatedPrincipal
    P->>P: Authorities từ scope / converter
    P-->>M: BearerTokenAuthentication đã xác thực
    M-->>F: Authentication result
    F->>F: Set SecurityContext
```

Nếu AS trả `active:false` hoặc không thể xác minh token, provider không được tạo một `Authentication` thành công. Phần error handling xử lý lỗi theo loại và cấu hình.

`ProviderManager` là implementation phổ biến của `AuthenticationManager`; nhưng filter được lập trình dựa trên interface `AuthenticationManager`/resolver, không buộc hệ thống chỉ có một provider.

## 15. OpaqueTokenAuthenticationProvider và Introspector khác nhau thế nào?

`OpaqueTokenAuthenticationProvider` có trách nhiệm:

- Nhận `BearerTokenAuthenticationToken`.
- Gọi `OpaqueTokenIntrospector`.
- Chuyển principal/claims/scope thành authorities và `BearerTokenAuthentication`.
- Báo thất bại nếu token không được AS xác nhận hợp lệ.

`OpaqueTokenIntrospector` là abstraction:

```java
public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

`SpringOpaqueTokenIntrospector` là triển khai HTTP mặc định hiện đại; nó gọi AS, diễn giải introspection response và trả về principal hoặc lỗi thích hợp.

**Đừng cài logic gọi HTTP introspection ngay trong một custom Servlet filter**. Nếu cần thêm issuer/audience/tenant/sender binding, mở rộng wrapper `OpaqueTokenIntrospector` hoặc authentication conversion có kiểm soát; việc đó giữ nguyên kiến trúc filter chuẩn.

## 16. Ví dụ HTTP tới introspection endpoint RFC 7662

Giả sử Orders RS nhận opaque T. Introspector có thể gửi:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <orders-rs-introspection-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token-T>
```

AS có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "client_id": "storefront-web",
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893492900
}
```

Hoặc:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

**HTTP 200 từ introspection endpoint không đồng nghĩa token hợp lệ.** Trong RFC 7662, `active:false` có thể dùng cho token expired, revoked, unknown hoặc token không nằm trong phạm vi caller được phép xem.

AS credential của RS bị từ chối (ví dụ HTTP 401 từ introspection endpoint) khác với trường hợp **token người dùng inactive**. Cần phân loại và giám sát riêng, không trả nguyên nội dung secret của AS cho client.

## 17. Từ scope tới GrantedAuthority

Spring Security thường map mỗi scope được AS xác nhận thành một `GrantedAuthority` với tiền tố `SCOPE_`.

Ví dụ:

```json
{
  "active": true,
  "scope": "orders:read orders:write",
  "sub": "customer-42"
}
```

Authorities mặc định điển hình:

```text
SCOPE_orders:read
SCOPE_orders:write
```

Khi cấu hình:

```java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
    .hasAuthority("SCOPE_orders:read")
.requestMatchers(HttpMethod.POST, "/api/orders/**")
    .hasAuthority("SCOPE_orders:write")
```

Spring Security kiểm authorities ở authorization stage sau authentication, **không phải filter tự phân tích business permission**.

Đừng viết `hasRole("orders:read")` rồi mong nó bằng `SCOPE_orders:read`. `hasRole` và `hasAuthority` có conventions tiền tố khác nhau; áp đúng loại authority đã map.

## 18. Authentication object sau introspection thành công

Với opaque token, kết quả mặc định thường là `BearerTokenAuthentication`. Các thành phần liên quan:

- `Authentication#getPrincipal()`: `OAuth2AuthenticatedPrincipal` từ introspection.
- `Authentication#getAuthorities()`: ví dụ `SCOPE_orders:read`, cộng các authorities do version/provider bổ sung.
- `Authentication#getName()`: thường dựa vào `sub` nếu có, theo mapping mặc định.
- `BearerTokenAuthentication#getTokenAttributes()`: metadata token được AS xác nhận và convert.

Một controller có thể nhận principal:

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CurrentSubjectController {

    @GetMapping("/api/me")
    Object me(@AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
        // Không trả toàn bộ principal.getAttributes() ra public API.
        return java.util.Map.of("subject", principal.getName());
    }
}
```

Trong production, xác nhận `principal` không null và `sub` đúng hợp đồng; endpoint được bảo vệ bởi authentication trước khi gọi. Không lấy `sub` toàn cục làm quyền đọc tài nguyên của người khác nếu không kiểm owner/tenant/ACL.

**Không serialize toàn bộ `BearerTokenAuthentication` hoặc token attributes ra JSON response** để debug; có thể làm lộ claims ngoài phạm vi người dùng cần biết.

## 19. Method security và business authorization

HTTP rule kiểm scope ở mức route là lớp đầu:

```java
@EnableMethodSecurity
@Configuration
class MethodSecurityConfiguration {
}
```

Một service có thể yêu cầu:

```java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderDto getOrder(String orderId) {
    // Trong implementation thật cần kiểm owner/tenant/ACL.
    return orderRepository.findAuthorizedOrder(orderId);
}
```

Lưu ý: ví dụ `findAuthorizedOrder` là **tên method minh họa**. Method thực phải nhận identity/tenant đã được xác minh, parameterize query và tránh IDOR/BOLA.

Một pattern đúng là:

```text
Opaque token T -> introspection active=true
  -> SCOPE_orders:read
  -> request GET /api/orders/123
  -> tenant/subject từ principal đã xác thực
  -> DB query WHERE id=123 AND tenant_id=? AND owner_id=?
  -> trả 200 hoặc 404/403 theo privacy policy.
```

**Principal hợp lệ và scope đúng vẫn chưa đủ** để truy cập một bản ghi cụ thể.

## 20. Tại sao phải kiểm audience và issuer bổ sung?

Spring Security docs mô tả opaque token support căn bản là:

1. Introspect token.
2. Kiểm `active:true`.
3. Map scope thành authorities.

Nhưng AS có thể cấp token cho **nhiều Resource Server**. Nếu AS không kiểm token theo caller/resource và RS chỉ dựa `active:true`, token của Billing có nguy cơ được dùng ở Orders.

Yêu cầu triển khai:

- Kiểm **issuer** từ AS đã cấu hình và/hoặc metadata hợp đồng tin cậy.
- Kiểm **audience/resource** đúng Orders.
- Kiểm scope phù hợp endpoint.
- Kiểm `exp`/`nbf` nếu có/được yêu cầu; dựa vào AS `active` chỉ theo hợp đồng rõ.
- Kiểm **tenant** và chủ thể theo domain authorization.
- Kiểm `cnf` sender binding nếu token là DPoP/mTLS-bound.

**Không dựa vào mặc định của resource server để suy nó tự xác thực audience cho mọi nhà cung cấp AS.** Xây contract AS–RS hoặc custom introspector/authorization manager để xác minh.

## 21. Custom OpaqueTokenIntrospector kiểm audience

Spring Security cho phép cấu hình `OpaqueTokenIntrospector` riêng qua bean hoặc DSL.

Ví dụ wrapper có kiểm audience **theo allowlist**:

```java
package com.example.orders.security;

import java.util.Collection;
import java.util.Objects;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class IntrospectionConfiguration {

    private static final String EXPECTED_AUDIENCE =
        "https://api.example.com/orders";

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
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
            OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);

            Object aud = principal.getAttribute("aud");
            if (!hasAudience(aud, EXPECTED_AUDIENCE)) {
                throw new BadOpaqueTokenException("Unacceptable token audience");
            }

            return principal;
        };
    }

    private static boolean hasAudience(Object aud, String expected) {
        if (aud instanceof String) {
            return Objects.equals(aud, expected);
        }
        if (aud instanceof Collection<?> values) {
            return values.contains(expected);
        }
        return false;
    }
}
```

Ví dụ dùng syntax Java hiện đại (`instanceof` pattern variable). Cần môi trường Java tương thích với bộ Spring đã chọn; chưa có kết quả compile/test vì bài học không chạy build.

**Phạm vi wrapper:**

- Phải bảo đảm URI chỉ trỏ AS tin cậy, dùng TLS.
- `aud` cần hiện diện với kiểu dữ liệu đúng theo contract; nếu thiếu thì **fail closed**.
- `BadOpaqueTokenException` mô tả token không đạt quy tắc RS; đừng đưa dữ kiện nhạy cảm vào error message.
- Nếu AS có tenant-specific issuer/audience, cần kiểm tenant/issuer theo trust config thay vì chấp nhận một audience chung cho mọi tenant.
- Nếu client dùng JWT nhưng cấu hình `opaqueToken`, token vẫn qua introspection; định dạng token không làm mất nghĩa vụ audience check.

## 22. Tùy biến authorities không được tự cấp thêm quyền

Spring Security có thể cho custom `OpaqueTokenIntrospector` hoặc `OpaqueTokenAuthenticationConverter` để thay đổi mapping authorities.

Ví dụ AS trả scope:

```json
{
  "active": true,
  "scope": "orders:read orders:write",
  "client_id": "storefront-web"
}
```

RS có thể map thành:

```text
SCOPE_orders:read
SCOPE_orders:write
```

Nhưng **không được** coi mọi token `active:true` là `ROLE_ADMIN`, cũng không lấy role tùy ý từ header `X-User-Roles` do client gửi.

Nếu cần ánh xạ tên quyền theo hệ thống, hãy:

- Dựa trên metadata đã được AS xác thực.
- Dùng mapping allowlist và phiên bản policy.
- Không mở rộng quyền vượt grant/entitlement thực sự.
- Test cả scope thiếu, sai kiểu, string rỗng và quyền không biết.
- Giữ kiểm tenant/owner ở tầng business, không gộp vào phép map scope chung.

## 23. 401 và 403: khác nhau ở đâu?

Với Bearer resource server:

| Tình huống | Tầng phát hiện | HTTP kỳ vọng |
| --- | --- | --- |
| Không có Bearer token, endpoint cần auth | Authorization/exception handling | Thường `401` |
| Bearer token malformed hoặc transport không hợp lệ | Resolver/converter/filter | Thường `400 invalid_request` hoặc `401` tùy lỗi theo RFC 6750 |
| Token inactive/expired/revoked | Provider/introspector/filter failure handling | Thường `401 invalid_token` |
| Token active nhưng thiếu `orders:write` | AuthorizationManager/AccessDeniedHandler | Thường `403 insufficient_scope` khi phù hợp |
| Token active nhưng không phải owner | Business authorization | `403` hoặc `404` theo policy chống resource enumeration |
| Introspection endpoint credential của RS sai | RS ↔ AS integration | **Lỗi hạ tầng/caller**, không mặc nhiên là user token invalid |
| AS timeout hoặc network outage | Introspector | **Fail closed**, response cụ thể phụ thuộc error mapping |

Đừng khẳng định mọi lỗi introspection đều HTTP 401: nếu AS không khả dụng, đó không phải bằng chứng user token expired. Nên tách metric và xử lý lỗi hạ tầng có kiểm soát, không fail open.

## 24. BearerTokenAuthenticationEntryPoint và lỗi xác thực

`BearerTokenAuthenticationEntryPoint` hỗ trợ phản hồi `WWW-Authenticate` theo [RFC 6750 `3](https://www.rfc-editor.org/rfc/rfc6750.html#section-3).

Ví dụ token sai:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

Ví dụ request không có token (phụ thuộc chain/entrypoint config):

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
```

**Không trả raw token vào error description.** Nếu muốn gắn correlation ID, dùng header hoặc JSON body tối giản có mã lỗi không nhạy cảm. Lỗi do AS timeout cần log nội bộ có thể khác public error; tránh để client dò token/grant state qua response quá chi tiết.

Class này không tự thực hiện introspection; nó **định dạng phản hồi** khi authentication không thể tiếp tục.

## 25. BearerTokenAccessDeniedHandler và thiếu scope

`BearerTokenAccessDeniedHandler` được dùng khi request có Authentication phù hợp nhưng không có quyền thực hiện hành động.

Ví dụ:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope"
```

Đôi khi có thể có `scope` cho biết scope cần thiết theo RFC 6750, tùy cấu hình và trường hợp.

Phân biệt:

- **Invalid token:** client cần lấy token hợp lệ, không phải “thêm scope” vào chuỗi cũ.
- **Insufficient scope:** token có thể hợp lệ nhưng thiếu quyền cho operation.
- **Business ACL:** scope đủ nhưng tài nguyên không thuộc user/tenant, server từ chối.

`AccessDeniedHandler` không thay thế business policy, và cũng không phải bằng chứng rằng token đã được AS cấp phép truy cập mọi resource.

## 26. Một request không có Bearer token diễn ra thế nào?

Giả sử client gửi:

```http
GET /api/orders/123 HTTP/1.1
Host: orders.example.com
```

Filter không tìm thấy Bearer token, thường **để chain tiếp tục**. Sau đó:

- Nếu route `permitAll()`, request có thể được phép đi tiếp theo security policy.
- Nếu route `authenticated()`, authorization layer sẽ yêu cầu authentication và thường trả `401`.
- Nếu một loại authentication khác đã được thiết lập bởi filter khác trong cùng chain, kết quả phụ thuộc chain policy và ordering.

**Không viết custom filter mà cứ “thiếu Authorization thì gửi 401”** nếu ứng dụng có `permitAll`, CORS preflight, health endpoints hoặc nhiều authentication mechanisms. Việc quyết định route nào cần auth thuộc authorization config.

### Nếu `permitAll` nhưng gửi Bearer token sai thì sao?

Filter có thể vẫn **cố xác thực token xuất hiện trong request** trước khi authorization stage xét `permitAll`. Do đó một token sai trên public endpoint có thể gây authentication failure tùy chain. Nếu muốn public routes hoàn toàn không chạy Bearer resource-server filter, hãy tổ chức **SecurityFilterChain matcher** phù hợp, không chỉ giả định `permitAll` sẽ bỏ qua mọi filter.

## 27. SecurityContextHolder và request lifecycle

Sau authentication thành công, Spring Security dùng `SecurityContextHolder` để các phần phía sau nhìn thấy principal/authorities.

```text
Request R1:
  Bearer T1 -> Authentication(subject=A)
  SecurityContext của R1 -> A
  Controller xử lý -> kết thúc / context cleanup

Request R2:
  Bearer T2 -> Authentication(subject=B)
  SecurityContext của R2 -> B
```

Các nguyên tắc:

- Không tự giữ `Authentication` trong static field, singleton mutable variable hoặc thread-local do ứng dụng quản lý không đúng lifecycle.
- Servlet request thường chạy trên thread pool; framework thực hiện context lifecycle, ứng dụng không được leak principal từ request trước.
- Async work cần propagate security context có kiểm soát; không giả định `SecurityContextHolder` của request luôn có sẵn trong một thread/background worker.
- `SecurityContextRepository` dùng để lưu context chỉ khi được cấu hình và cần; Bearer resource server stateless thường **không lưu authentication trong HTTP session**.

Theo Javadoc hiện hành, `BearerTokenAuthenticationFilter` có `setSecurityContextRepository`, **mặc định không tự save context**. Cấu hình lưu context phải được review để không vô tình tạo sticky session hoặc lưu bearer auth qua request khác.

## 28. Lỗi phổ biến: đăng ký filter trùng

Một vấn đề thực tế:

```java
@Component
public class CustomBearerFilter extends OncePerRequestFilter {
    // Tự parse Authorization, tự gọi AS, tự set SecurityContext...
}
```

Sau đó vẫn dùng:

```java
http.oauth2ResourceServer(oauth2 ->
    oauth2.opaqueToken(Customizer.withDefaults()));
```

Hệ thống có **hai đường xác thực**, khó biết:

- Filter nào chạy trước?
- Authentication có bị ghi đè không?
- Lỗi 401 do filter nào trả?
- Context có bị clear sau một exception không?
- Token đã revoke có đi qua một đường cached cũ không?
- Có bypass audience/tenant ở một filter không?

**Khuyến nghị:** dùng resource-server DSL và custom đúng extension points (`BearerTokenResolver`, `OpaqueTokenIntrospector`, authorities converter, authorization manager). Chỉ tạo filter thủ công khi có yêu cầu thật sự chưa được Spring Security support và đã thiết kế/test đầy đủ.

## 29. Nhiều SecurityFilterChain: thứ tự matcher quan trọng

Một hệ thống có thể có web UI và REST API:

```text
Chain A (order ưu tiên cao):
  matcher = /api/**
  stateless
  bearer resource-server auth
  audience = Orders API

Chain B:
  matcher = /web/**
  session login
  CSRF protections phù hợp

Chain C:
  matcher = /health/**
  phù hợp yêu cầu health/internal probe
```

`FilterChainProxy` chọn chain đầu tiên match request theo thứ tự cấu hình. Nếu một chain quá rộng match trước chain API, filter bearer có thể không chạy như mong đợi. Ngược lại, nếu chain API bắt `/api/**` nhưng một endpoint `/internal/orders` nằm ngoài matcher, nó có thể thiếu bảo vệ.

Cần test:

- `/api/orders/**` vào đúng bearer chain.
- `/web/**` không bị session/token logic trộn lẫn.
- `/actuator/**` và health không vô tình public.
- HTTP method restrictions và URL normalization.
- Security context không leak giữa chains.

**Một `securityMatcher` chỉ định phạm vi chain, còn `requestMatchers` trong `authorizeHttpRequests` chỉ định authorization rules bên trong chain.** Hai loại matcher không đồng nghĩa.

## 30. CORS preflight và Authorization header

Browser SPA gọi API cross-origin có thể tạo:

```http
OPTIONS /api/orders HTTP/1.1
Host: orders.example.com
Origin: https://shop.example.com
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
```

Preflight **không gửi Bearer access token giống resource request thực tế**. Nếu API cấu hình tất cả `OPTIONS` đòi authenticated nhưng CORS chưa được xử lý đúng, browser sẽ thất bại trước khi gửi request chính.

Thiết kế:

- Dùng cấu hình CORS của Spring và gateway thích hợp, xử lý preflight đúng trust policy.
- Chỉ cho phép origins, methods, headers cần thiết.
- Không bật `Access-Control-Allow-Origin: *` kèm credentials sai chuẩn.
- Không xem CORS là authentication hoặc authorization của token.
- Request GET/POST thực tế vẫn bắt buộc Bearer token và authorization đúng.

Một browser error kiểu “CORS blocked” không đồng nghĩa `BearerTokenAuthenticationFilter` không tìm được token; browser có thể đã **không gửi request chính** tới RS.

## 31. Cache introspection: không phải chức năng của filter

`BearerTokenAuthenticationFilter` không chịu trách nhiệm quyết định thời gian lưu `active:true`. Với opaque token, RS có thể dùng một `OpaqueTokenIntrospector` wrapper có cache phù hợp nếu threat model cho phép.

Tuy nhiên caching tạo tradeoff:

| Mục tiêu | Lợi ích cache | Rủi ro |
| --- | --- | --- |
| Latency thấp | Tránh round trip AS cho mỗi request | Metadata cũ khi token bị revoke |
| Chịu tải | Giảm QPS introspection | Cache stampede khi miss đồng loạt |
| Khả dụng | Giảm phụ thuộc AS trong TTL | Có thể tiếp tục nhận token đã bị thu hồi |
| Quyền riêng tư | Giảm số request AS theo dõi | Metadata `sub`/scope được sao chép ở RS/cache |
| Multi-tenant | Cache theo context tiết kiệm lookup | Lẫn token projection/tenant nếu key sai |

Một key gợi ý:

```text
cache_key =
  HMAC(K_cache, raw_token)
  + "|" + trusted_issuer
  + "|" + resource_server_id
  + "|" + tenant_id
  + "|" + policy_version
```

**Không đưa raw token vào cache key/log.** Cache TTL phải bị giới hạn bởi `exp` nếu có, revocation SLA, maximum TTL và chính sách bảo mật; cần invalidation khi AS báo revoke/đổi policy.

Không được trả kết quả cached `active:true` của Orders RS cho Billing RS nếu hai RS có projection khác nhau.

## 32. Mất kết nối tới AS: fail closed đúng nghĩa

Kịch bản:

```text
10:00  Orders API nhận Bearer T.
10:00  Orders API gọi /introspect.
10:00  Network timeout, AS không trả lời.
```

**Không có bằng chứng token hợp lệ** ≠ **AS đã nói token inactive**.

RS cần:

1. Không tự tạo `BearerTokenAuthentication` thành công dựa trên raw token chưa kiểm.
2. Nếu có security cache đã được thiết kế, chỉ dùng khi entry còn hạn và contract cho phép.
3. Nếu không thể xác minh, **từ chối/không xử lý request được bảo vệ**.
4. Phân loại lỗi hạ tầng, alert, circuit breaker/rate limit có kiểm soát.
5. Không log raw token hoặc introspection client secret.
6. Không retry vô hạn khiến AS outage nặng hơn.
7. Không trả body lỗi chứa stack trace, token hoặc confidential AS URL/credential.

HTTP trả về có thể là `503` hoặc một lỗi bảo mật khác theo implementation và exception mapping; cần kiểm sản phẩm thật. **Không hứa cố định 401 cho mọi timeout** vì đó không phải token invalid do AS xác nhận.

**Không fail open** bằng cách “nếu AS outage thì authenticate bất cứ chuỗi Bearer nào”; đó là bypass authorization nghiêm trọng.

## 33. Token revocation và độ trễ quan sát

Opaque token thường có lợi thế là AS biết trạng thái revoke. Nhưng RS chỉ nhìn thấy khi introspect/cập nhật cache.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders Resource Server
    participant Cache as RS Introspection Cache
    participant AS as Authorization Server
    C->>RS: Bearer T
    RS->>Cache: Lookup T
    Cache-->>RS: active=true (TTL còn hạn)
    RS-->>C: Có thể trả response theo policy
    AS->>AS: Revoke T
    C->>RS: Bearer T sau revoke
    RS->>Cache: Lookup T
    Cache-->>RS: active=true (stale nếu chưa invalidated)
    Note over RS,AS: Revocation không xuất hiện tức thì khi cache còn TTL
    RS->>AS: Introspect T sau TTL/invalidation
    AS-->>RS: active=false
    RS-->>C: Không cho phép
```

Nếu sản phẩm đòi “logout/revoke phải có tác dụng gần tức thì”, cache TTL dài không phù hợp. Cần đo lường revocation propagation và xác định SLO rõ thay vì giả định vì dùng opaque token nên thu hồi lập tức.

## 34. DPoP/mTLS: giới hạn của filter Bearer mặc định

`BearerTokenAuthenticationFilter` giải quyết **Bearer token extraction và authentication request**. Nó không tự chứng minh possession của khóa riêng cho mọi token sender-constrained.

Nếu AS cấp:

- **DPoP-bound opaque token**: client cần `Authorization: DPoP <T>` và DPoP proof JWT; RS phải kiểm `jti`, `htm`, `htu`, `ath`, chữ ký và `cnf.jkt` theo RFC 9449.
- **mTLS certificate-bound opaque token**: RS cần kiểm certificate thumbprint `cnf.x5t#S256` dựa trên client certificate thật theo RFC 8705; dù request có thể dùng `Authorization: Bearer`, không được bỏ binding.

**Không xem một hệ thống có `BearerTokenAuthenticationFilter` và `active:true` là đã hỗ trợ DPoP/mTLS tự động.** Cần profile và implementation riêng thích hợp, kiểm chứng phiên bản Spring Security, gateway/TLS trust và mọi endpoint.

Trong mục tiêu học này, filter được giải thích cho **opaque Bearer access token**. Nếu triển khai sender constraint, cần mở rộng toàn bộ AS–client–RS một cách đồng bộ, không chỉ đổi header.

## 35. WebFlux không dùng Servlet BearerTokenAuthenticationFilter

Spring Security có hai kiến trúc:

| Hệ thống | Security chain | Opaque token introspection |
| --- | --- | --- |
| **Spring MVC/Servlet** | `SecurityFilterChain` / `HttpSecurity`; `BearerTokenAuthenticationFilter` | `OpaqueTokenIntrospector` |
| **Spring WebFlux/Reactive** | `SecurityWebFilterChain` / `ServerHttpSecurity`; reactive authentication web filter | `ReactiveOpaqueTokenIntrospector` |

Đừng copy class Servlet `BearerTokenAuthenticationFilter` vào ứng dụng WebFlux rồi mong nó hoạt động như WebFilter. Reactive stack dùng interfaces, lifecycle và context propagation khác; principal liên quan Reactor context.

Ví dụ DSL WebFlux:

```java
@Bean
SecurityWebFilterChain reactiveApi(ServerHttpSecurity http) {
    return http
        .authorizeExchange(exchanges -> exchanges
            .anyExchange().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults()))
        .build();
}
```

Ví dụ trên dùng `ServerHttpSecurity` và cần imports, dependencies/config phù hợp. Nó không phải chứng minh `BearerTokenAuthenticationFilter` được dùng trong reactive stack.

## 36. Kiểm thử tích hợp: đi qua filter thật thay vì mock Authentication

Một bài unit test controller với `@WithMockUser` hoặc `opaqueToken()` test support có thể giúp kiểm authorization, nhưng **không nhất thiết đi qua đường Bearer header → filter → introspector như production**.

Để kiểm `BearerTokenAuthenticationFilter`, gửi header Bearer thật tới `MockMvc`/test server và thay AS bằng fake `OpaqueTokenIntrospector` có kiểm soát.

Ví dụ integration-test skeleton:

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrdersAuthenticationIT {

    @Autowired
    MockMvc mvc;

    @TestConfiguration
    static class FakeAsConfig {

        @Bean
        @Primary
        OpaqueTokenIntrospector testIntrospector() {
            return token -> {
                if (!"test-active-orders-token".equals(token)) {
                    throw new BadOpaqueTokenException("Inactive token");
                }

                Map<String, Object> attributes = Map.of(
                    "sub", "test-user-42",
                    "scope", "orders:read",
                    "aud", List.of("https://api.example.com/orders")
                );

                return new DefaultOAuth2AuthenticatedPrincipal(
                    "test-user-42",
                    attributes,
                    List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
                );
            };
        }
    }

    @Test
    void rejectsInvalidBearerToken() throws Exception {
        mvc.perform(get("/api/orders/123")
                .header("Authorization", "Bearer invalid-token"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void rejectsMissingWriteScope() throws Exception {
        mvc.perform(post("/api/orders")
                .header("Authorization", "Bearer test-active-orders-token"))
            .andExpect(status().isForbidden());
    }
}
```

**Đây là skeleton minh họa**, cần import, controller mappings và test configuration cho dự án thực. Nếu `POST` dùng CSRF protection, kết quả còn phụ thuộc CSRF policy của chain; API stateless Bearer-only có thể quyết định CSRF rules riêng theo threat model.

Đừng trộn `@TestConfiguration` fake introspector vào production. Test phải thực sự assert fake bean được DSL dùng; nếu Boot auto-config có nhiều beans/chains, kiểm injection rõ ràng.

## 37. Một test có AS HTTP mock để kiểm contract RFC 7662

Fake introspector giúp test filter/provider, nhưng **không kiểm HTTP call tới AS**. Một mức integration sâu hơn dùng HTTP mock server ở test environment và cấu hình introspection URI trỏ vào mock.

Đầu vào:

```http
GET /api/orders/123 HTTP/1.1
Authorization: Bearer test-token-T
```

HTTP mock AS mong nhận:

```http
POST /oauth/introspect HTTP/1.1
Authorization: Basic <test-RS-credential>
Content-Type: application/x-www-form-urlencoded

token=test-token-T
```

Mock AS trả một trong ba nhóm:

```json
{"active":true,"sub":"test-user","scope":"orders:read","aud":["https://api.example.com/orders"]}
```

```json
{"active":false}
```

```text
Network timeout / HTTP 5xx / caller auth rejected.
```

Bài test cần xác minh:

- Spring gọi **POST body**, không đưa raw token vào URL.
- RS credential đúng, không lộ ra application response.
- `active:true` với scope/audience đúng cho phép qua authentication.
- `active:false` từ chối.
- Invalid AS caller credential và network timeout bị phân loại riêng, **không fail open**.
- Proxy/log/caches không giữ raw token.

HTTP mock phải được cài ở test-only profile; không bao giờ cấu hình production `introspection-uri` trỏ mock.

## 38. Ma trận kiểm thử BearerTokenAuthenticationFilter

| Trường hợp | Kỳ vọng |
| --- | --- |
| Không có `Authorization` và API cần auth | 401 qua authorization/entrypoint |
| Không có token trên `permitAll` endpoint đúng chain | Không bị filter tự chặn vì thiếu token |
| Bearer token hợp lệ, AS active true | Authentication thành công |
| `Authorization: Basic` tới Bearer-only API | Không được authenticate như Bearer |
| Bearer token sai định dạng | Resolver/entrypoint từ chối theo RFC 6750 |
| Token ở URL query (mặc định) | Không được sử dụng như Bearer credential |
| Token ở form body (mặc định) | Không được sử dụng như Bearer credential |
| Một request có nhiều token sources không hợp lệ | Không chấp nhận token mơ hồ |
| AS `active:false` | 401 invalid token theo handler |
| AS HTTP 200 nhưng `active:false` | Không coi HTTP 200 là valid token |
| AS credential introspection 401 | RS không fail open; ghi lỗi AS integration |
| AS timeout | RS không tạo principal authenticated không kiểm chứng |
| Token active nhưng scope thiếu | 403 insufficient_scope phù hợp |
| Token active đúng scope, sai audience | Từ chối bởi AS policy/custom introspector |
| Token active đúng scope/aud nhưng sai tenant | Từ chối business authorization |
| Token expired/revoked | Không cho truy cập sau khi trạng thái mới được thấy |
| Cached token active sau revocation | Đo độ trễ/sửa TTL/invalidation |
| Multiple AS issuers | AuthenticationManagerResolver/chính sách trust không nhầm issuer |
| Resolver bị custom mở query params | Regression cảnh báo kênh lộ token |
| `BearerTokenAuthenticationToken` chưa auth | Không xuất hiện như success principal khi provider từ chối |
| Principal result `BearerTokenAuthentication` | Authorities và attributes đúng |
| `SCOPE_orders:read` từ AS | `GET` được cấp theo HTTP rule |
| `SCOPE_orders:read` không đủ `orders:write` | `POST` bị từ chối |
| `sub` thiếu nhưng API owner check cần | Fail closed theo business policy |
| `cnf` cần nhưng thiếu với bound token | Không bỏ sender-binding check |
| DPoP request gửi vào Bearer-only config | Không tự coi là DPoP verified |
| mTLS-bound token thiếu cert | Không được phép khi policy yêu cầu binding |
| Hai SecurityFilterChain matchers trùng | Ưu tiên đúng chain, không bypass |
| `/health` hoặc `/actuator` | Chỉ public theo cấu hình rõ |
| CORS preflight OPTIONS | Không bị chặn sai do đòi token trước CORS |
| Filter đăng ký hai lần | Phát hiện duplication qua integration test |
| Log Authorization/opaque token | Không có raw credential |
| RS cache không phân vùng tenant | Test phát hiện cross-tenant metadata |
| Đổi Spring Security 6.x→7.x | Resolver/converter API tương thích |
| WebFlux app | Dùng reactive stack, không Servlet filter |
| Authentication context qua hai requests | Không leak principal A sang request B |
| High concurrency introspection | Load/timeout/connection pool không fail open |

Các test nên bao gồm request HTTP thực qua Spring filter chain, không chỉ mock `SecurityContextHolder` hoặc gọi trực tiếp controller method.

## 39. Observability và xử lý vận hành

Nên log sự kiện **đã được rút gọn**:

```json
{
  "event": "resource_server_authentication_result",
  "service": "orders-api",
  "route": "/api/orders/{id}",
  "result": "denied",
  "reason_category": "invalid_token",
  "introspection_duration_ms": 24,
  "correlation_id": "req-3d5b",
  "token_fingerprint": "hmac-short-controlled"
}
```

`token_fingerprint` chỉ được dùng nếu thật sự cần correlating, phải tạo bằng HMAC/key được bảo vệ, giới hạn quyền đọc/retention. Không log raw Bearer token, AS client secret, nguyên response introspection, `Authorization` header hoặc exception message chứa token.

Các chỉ số hữu ích:

- Số request không Bearer token trên API được bảo vệ.
- Tỷ lệ Bearer token malformed.
- Introspection success/active false/error/timeout.
- Latency p50/p95/p99 và connection pool usage của introspector.
- Scope/audience/tenant authorization failures.
- AS outage và fail-closed rate.
- Cache hit/miss và revocation stale window.
- Số request vào chain không mong đợi.
- Số filter invocations/duplicate filter registrations sau deploy.
- Authentication/authorization error rate theo service/client class (không label raw token).

**Không dùng log một phần credential dưới dạng prefix token** nếu chúng vẫn có thể hỗ trợ dò/đối chiếu. Ưu tiên correlation ID không bí mật, event code và HMAC fingerprint khi cần thiết.

## 40. Các sai lầm phổ biến

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Nghĩ filter tự introspect token | Trách nhiệm thuộc provider/introspector | Mô hình hóa đủ filter→manager→provider |
| Tự dựng filter Bearer dù DSL đã có | Dễ filter trùng và bypass | Dùng `oauth2ResourceServer` |
| Chỉ kiểm `active:true` mà quên audience | Token có thể dùng sai RS | Contract AS per-RS hoặc custom validator |
| Chỉ kiểm scope mà không kiểm owner | IDOR/BOLA | Business ACL/tenant check |
| Dùng `hasRole` cho `SCOPE_` | Khác tên authorities | `hasAuthority("SCOPE_...")` |
| Thấy HTTP 200 từ AS là chấp nhận | `active:false` cũng HTTP 200 | Kiểm JSON `active` đúng |
| AS outage thì cho qua | Bypass authentication | Fail closed với cache hợp lệ nếu policy cho phép |
| Coi AS 401 là user token revoked | Lỗi credential của RS | Tách service error khỏi token invalid |
| Cache active vô thời hạn | Revocation trễ, metadata cũ | TTL/invalidation |
| Cache theo raw token duy nhất | Cross-tenant/RS projection leak | Key theo issuer/RS/tenant/policy |
| Bật query token để client dễ dùng | URL leak bearer secret | Giữ header-only |
| Log `Authorization` khi debug | Lộ bearer token | Structured/redacted logs |
| Dùng `permitAll` tưởng filter không chạy | Filter thường chạy trước authorization rules | Tách chain nếu cần |
| Đăng ký Servlet filter ngoài Spring chain | Ordering/multiple execution | Quản lý qua SecurityFilterChain |
| Dùng `SecurityContext` như session vĩnh viễn | Stateless API cần auth từng request | `SessionCreationPolicy.STATELESS` |
| Nhầm Servlet filter với WebFlux filter | Reactive stack khác | `SecurityWebFilterChain` |
| Dùng Spring 7 converter constructor trên 6.x | API version mismatch | DSL và kiểm migration docs |
| Nghĩ DPoP/mTLS tự có vì Bearer filter | Sender binding cần proof/cert check | Tích hợp profile riêng |
| Expose mọi token attributes ở `/me` | Có thể lộ PII/tenant | Response DTO tối thiểu |
| Thử cả JWT/opaque provider theo chuỗi token tùy tiện | Có thể token confusion | Issuer/audience/trust routing explicit |

## 41. Checklist production

### Filter chain và extraction

- [ ] Có đúng một resource-server Bearer filter theo chain cần thiết.
- [ ] `SecurityFilterChain` matchers và thứ tự được kiểm thử cho tất cả routes.
- [ ] Dùng `oauth2ResourceServer().opaqueToken(...)` thay vì parse token thủ công.
- [ ] `DefaultBearerTokenResolver` giữ query/form token tắt trừ ngoại lệ được duyệt.
- [ ] Không log Bearer token ở proxy/Servlet/filter/exception logger.
- [ ] CORS preflight được xử lý trước các endpoint authentication cần thiết.
- [ ] Không dùng filter riêng để quyết định endpoint nào `permitAll`.

### Authentication và introspection

- [ ] AS introspection endpoint dùng HTTPS và RS credential riêng.
- [ ] RS kiểm `active`, issuer/audience/time theo hợp đồng.
- [ ] Authorities từ `scope` được mapping đúng `SCOPE_`.
- [ ] Thiếu metadata bắt buộc cho RS thì fail closed.
- [ ] Token sender-constrained có proof/cert validation theo chuẩn riêng.
- [ ] AS outage không khiến mọi Bearer token được authenticate.
- [ ] Client secret/certificate/introspection caller credential được quản lý an toàn.
- [ ] Timeout, retry, connection pool, circuit breaker và cache TTL có policy cụ thể.
- [ ] Caching phân vùng đúng issuer, resource, tenant và policy version.

### Authorization, operations và testing

- [ ] Authorization HTTP/method đủ quyền; business service kiểm owner/tenant/ACL.
- [ ] 401/403 được phân biệt, không trả secret trong `WWW-Authenticate`/error body.
- [ ] `SecurityContextHolder` không leak giữa requests hoặc async tasks.
- [ ] Không lưu bearer authentication trong session khi dùng API stateless.
- [ ] Tests đi qua Bearer header → filter → introspection/provider → authorization.
- [ ] Có negative tests: invalid/expired/revoked/audience mismatch/AS timeout.
- [ ] Có kiểm thử revoke propagation và cache freshness.
- [ ] Khi nâng cấp Spring Security 6→7, xem thay đổi `BearerTokenAuthenticationConverter`.
- [ ] Nếu chạy WebFlux, dùng reactive interfaces thay Servlet filter.
- [ ] Có metrics và audit privacy-preserving, không chứa raw token.

## 42. Câu hỏi tự kiểm tra

**1. `BearerTokenAuthenticationFilter` nằm ở Servlet stack hay WebFlux?**

Ở **Servlet stack**. WebFlux dùng `SecurityWebFilterChain`/reactive authentication components.

**2. Filter này có trực tiếp gọi HTTP introspection endpoint không?**

Không. Nó tạo authentication request; `OpaqueTokenAuthenticationProvider` và `OpaqueTokenIntrospector` phụ trách bước đó.

**3. Filter tạo kiểu Authentication nào để yêu cầu xác thực?**

Thường là `BearerTokenAuthenticationToken`, chưa xác thực.

**4. Khi opaque token được AS xác nhận, Authentication thành công là gì?**

Thường là `BearerTokenAuthentication`, có `OAuth2AuthenticatedPrincipal` và GrantedAuthorities.

**5. Với `scope="orders:read"`, authority mặc định là gì?**

`SCOPE_orders:read`.

**6. Vì sao `hasRole("orders:read")` không mặc nhiên khớp?**

`hasRole` có convention tên role riêng; cần `hasAuthority("SCOPE_orders:read")` theo mapping scope.

**7. Khi request không có Bearer token, filter có nhất thiết trả 401 ngay không?**

Không. Nó thường tiếp tục chain; authorization rule của endpoint có thể yêu cầu auth và trả 401.

**8. Token `active:true` nhưng audience Billing có được Orders dùng không?**

Không. Orders cần audience/resource check đúng trust contract.

**9. `active:true` và `orders:read` có đủ đọc đơn hàng của người khác không?**

Không. Cần owner/tenant/ACL.

**10. Mặc định `DefaultBearerTokenResolver` chấp nhận access token trong query string không?**

Không. Đây là lựa chọn tắt mặc định vì rủi ro token leakage.

**11. Khi AS trả HTTP 200 với `{"active":false}`, RS làm gì?**

Từ chối token. HTTP 200 chỉ là introspection request đã được xử lý, không chứng minh token active.

**12. Spring Security 7 khuyến nghị tùy biến resolver ở đâu?**

Qua resource-server DSL hoặc `BearerTokenAuthenticationConverter`, thay vì các setter deprecated trên filter.

**13. Filter thành công lưu SecurityContext mặc định vào HTTP session không?**

Không nên giả định. Javadoc cho biết filter mặc định không tự save context vào `SecurityContextRepository`; API stateless thường không dùng session để lưu bearer auth.

**14. Tại sao `permitAll` không chắc bỏ qua Bearer filter?**

Filter chạy trước authorization rules và có thể xác thực header đã xuất hiện. Muốn tách hoàn toàn, cấu hình `SecurityFilterChain` theo matcher.

**15. AS timeout có nghĩa token hết hạn không?**

Không. Đó là lỗi không xác minh được; RS phải fail closed thay vì suy active hoặc luôn báo token revoked.

**16. Có nên dùng `BearerTokenAuthenticationFilter` để làm DPoP verification mặc định không?**

Không mặc định. DPoP cần proof, `ath`, `jti`, key binding và các kiểm tra RFC 9449 riêng.

**17. Tại sao cache introspection chỉ theo raw token là rủi ro?**

Có thể lộ credential trong key và trả metadata sai RS/tenant; cần HMAC và partition theo trust context.

**18. Làm sao test filter thực sự lấy token từ HTTP header?**

Gửi `Authorization: Bearer T` qua `MockMvc`/test HTTP server và dùng fake/mock introspector; không chỉ mock `SecurityContext`.

**19. Có thể dùng cấu hình opaque token cho chuỗi token có hình thức JWT không?**

Có. `opaqueToken` là chiến lược **introspection**, không chỉ regex nhận dạng định dạng token.

**20. Khi nâng cấp lên Spring Security 7, vì sao phải xem lại custom Bearer filter?**

Vì setter resolver/details source trên filter đã deprecated theo hướng `BearerTokenAuthenticationConverter`; DSL vẫn là lựa chọn ưu tiên cho ứng dụng.

## 43. Tài liệu tham khảo

- [Spring Security — BearerTokenAuthenticationFilter Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/authentication/BearerTokenAuthenticationFilter.html): class, `OncePerRequestFilter`, constructors, entry point, failure handler, context repository.
- [Spring Security — BearerTokenAuthenticationConverter Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/authentication/BearerTokenAuthenticationConverter.html): request conversion, resolver/details source và API từ Spring Security 7.
- [Spring Security — Servlet OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/7.0/servlet/oauth2/resource-server/opaque-token.html): introspection, AS configuration, provider, authorities và custom introspector.
- [Spring Security — Servlet Bearer Tokens](https://docs.spring.io/spring-security/reference/7.0/servlet/oauth2/resource-server/bearer-tokens.html): Bearer extraction và `DefaultBearerTokenResolver`.
- [Spring Security — OAuth 2.0 Migrations](https://docs.spring.io/spring-security/reference/migration/servlet/oauth2.html): chuyển từ filter setters sang `BearerTokenAuthenticationConverter` trong Spring Security 7.
- [Spring Security — OpaqueTokenAuthenticationProvider API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/authentication/OpaqueTokenAuthenticationProvider.html): authentication provider dùng introspection.
- [Spring Security — DefaultBearerTokenResolver Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/DefaultBearerTokenResolver.html): query/form bearer token defaults.
- [Spring Security — BearerTokenAuthenticationEntryPoint Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/BearerTokenAuthenticationEntryPoint.html): HTTP 401 challenge và `WWW-Authenticate`.
- [Spring Security — BearerTokenAccessDeniedHandler Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/access/BearerTokenAccessDeniedHandler.html): HTTP 403/`insufficient_scope` handling.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer syntax, HTTP challenge và token handling.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active` và introspection caller authorization.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): client, AS, RS, grant, access token.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revocation và token lifecycle.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html): token replay, scope, audience và client defenses.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): proof-of-possession không nằm trong Bearer filter mặc định.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): mTLS sender constraints.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): triển khai bảo mật OAuth và scope/least privilege.

> **Ghi nhớ:** `BearerTokenAuthenticationFilter` là **cửa vào Bearer authentication của Spring Security Servlet**: lấy access token từ HTTP request, tạo `BearerTokenAuthenticationToken`, gọi `AuthenticationManager`, nhận kết quả provider đã xác thực và đặt `Authentication` vào `SecurityContext`. Với opaque access token, **`OpaqueTokenAuthenticationProvider` + `OpaqueTokenIntrospector` mới thực hiện RFC 7662 introspection**; token active không thay thế audience, scope, expiry, tenant/owner/ACL. Hãy **cấu hình bằng `oauth2ResourceServer().opaqueToken(...)`**, giữ header-only token extraction, quản lý `401/403`, timeout và cache an toàn, dùng `BearerTokenAuthenticationConverter` khi cần tùy biến sâu trên Spring Security 7, không dựng filter trùng và không nhầm filter Servlet với WebFlux hoặc DPoP/mTLS proof verification.
