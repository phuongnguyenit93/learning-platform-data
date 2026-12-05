# Anonymous request trong Bearer token filter của Spring Security

Khi triển khai **OAuth 2.0 Resource Server (RS)** bằng Spring Boot và Spring Security, phần lớn ví dụ đều bắt đầu từ một request có header `Authorization: Bearer <access-token>`. Nhưng trong thực tế, API cũng nhận rất nhiều request **không có access token**: trang thông tin công khai, health check, tài liệu sản phẩm, một endpoint catalog hoặc request từ client chưa đăng nhập. **BearerTokenAuthenticationFilter xử lý những request này ra sao, và tại sao một số request được xem là anonymous nhưng một số khác trả HTTP 401?**

Đây là nội dung bài **“Anonymous request”** thuộc chương **“Bearer token filter”** của mô-đun `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Mô-đun nghiên cứu **opaque access token trong OAuth 2.0**, phân biệt với JWT, cách Resource Server gọi **RFC 7662 introspection** và thực thi scope, audience, expiration, revocation, caching và khả năng chịu lỗi. Trong phạm vi bài này, trọng tâm là **ranh giới giữa không gửi token, gửi token lỗi và đã xác thực bằng Bearer**, cách Spring Security đặt `AnonymousAuthenticationToken` vào `SecurityContext`, ý nghĩa của `permitAll()`, `anonymous()`, `authenticated()` và các kiểm thử tránh biến endpoint công khai thành lỗ hổng.

> **Thông điệp cốt lõi:** **“Không có Bearer credential” khác hoàn toàn “Bearer credential không hợp lệ”.** Không có token có thể được xử lý dưới anonymous policy; token sai/hết hạn/bị thu hồi không được dùng để giả anonymous nhằm bỏ qua xác thực. `permitAll()` cho phép một đường dẫn không yêu cầu authorization, nhưng **không có nghĩa bỏ qua toàn bộ authentication filters** của chain.

**Phạm vi phiên bản:** Ví dụ Java dùng **Spring Boot 3.x / Spring Security 6.x** trên Servlet/Spring MVC; những điểm khác biệt với **Spring Security 7.x** được nêu ở cuối bài. WebFlux có filter chain/reactive context riêng, không sao chép nguyên API Servlet. Ví dụ URI và token đều là dữ liệu giả.

## 1. Anonymous request là gì?

Trong ngữ cảnh một API bảo vệ bằng OAuth2 Bearer token, **anonymous request** thường là request không mang credential nào được cơ chế authentication hiện hành nhận dạng là xác thực hợp lệ.

Ví dụ:

```http
GET /public/catalog HTTP/1.1
Host: api.example.test
Accept: application/json
```

Không có `Authorization` header, vì vậy Bearer token filter **không có access token để introspect**. Nếu Spring Security sử dụng anonymous authentication mặc định, một filter khác — **`AnonymousAuthenticationFilter`** — có thể đặt đối tượng **`AnonymousAuthenticationToken`** vào `SecurityContext` khi chưa có `Authentication`.

**Anonymous không có nghĩa AS đã xác minh một “anonymous access token”.** Nó chỉ là danh tính kỹ thuật do Spring Security dùng để áp dụng chính sách đối với người chưa đăng nhập. Không có giao thức OAuth nào yêu cầu phát hành token anonymous để truy cập nội dung public.

### 1.1. So sánh bốn trạng thái

| Request | Bearer filter xử lý | Authentication trong context | Policy hợp lý |
|---|---|---|---|
| Không có Bearer token | Không thực hiện Bearer authentication | Có thể là anonymous sau `AnonymousAuthenticationFilter` | Public route có thể `permitAll()`; route private trả challenge |
| Bearer token hợp lệ | Gửi token qua AuthenticationManager/AS | Authenticated Bearer principal | Kiểm tra scope, audience, object/tenant |
| Bearer token không hợp lệ | Authentication thất bại | **Không** tự chuyển sang anonymous để cấp quyền | Trả lỗi xác thực, thường 401 |
| Bearer token hợp lệ nhưng thiếu scope | Authentication có thể thành công | Authenticated principal thiếu authority | Authorization từ chối, thường 403 |

**Một request không mang credential không mặc nhiên bị từ chối:** điều đó tùy route authorization. **Một request mang credential sai cũng không mặc nhiên là anonymous request hợp lệ.**

## 2. Những filter nào tham gia?

Trong một Servlet Resource Server dùng Bearer opaque token, các thành phần liên quan:

| Thành phần | Vai trò |
|---|---|
| **`BearerTokenAuthenticationFilter`** | Trích Bearer credential từ HTTP request và thử xác thực **nếu có** |
| **`BearerTokenResolver`** | Quyết định token đến từ đâu (mặc định `Authorization` header) |
| **`BearerTokenAuthenticationToken`** | Authentication request **chưa được xác minh** |
| **`AuthenticationManager`/`OpaqueTokenAuthenticationProvider`** | Xác thực credential thông qua configured introspector |
| **`OpaqueTokenIntrospector`** | Xác minh opaque token với AS/introspection; trả `OAuth2AuthenticatedPrincipal` khi được chấp nhận |
| **`AnonymousAuthenticationFilter`** | Đặt anonymous authentication **nếu context chưa có Authentication** |
| **`AnonymousAuthenticationToken`** | Authentication kiểu anonymous với principal/authority kỹ thuật |
| **`AuthorizationFilter`** | Thực thi `permitAll()`, `authenticated()`, `hasAuthority()`... |
| **`ExceptionTranslationFilter`** | Xử lý access denied/authentication exception và kích hoạt entry point/handler thích hợp |
| **`AuthenticationTrustResolver`** | Phân biệt anonymous, remember-me và các trạng thái auth trong policy |

**Đừng hiểu BearerTokenAuthenticationFilter và AnonymousAuthenticationFilter là hai cách xác thực OAuth ngang hàng.** Cái đầu xử lý Bearer credential; cái sau gán một danh tính **không phải user đã chứng thực** để hỗ trợ access rules.

## 3. Luồng request không có Bearer token

```mermaid
sequenceDiagram
    autonumber
    participant C as Client chưa đăng nhập
    participant B as BearerTokenAuthenticationFilter
    participant N as AnonymousAuthenticationFilter
    participant Z as AuthorizationFilter
    participant R as Controller
    C->>B: GET /public/catalog, không có Authorization
    B->>B: Resolver không tìm thấy Bearer token
    Note over B: Không gọi opaque introspection
    B->>N: Tiếp tục filter chain
    N->>N: SecurityContext chưa có Authentication
    N->>N: Đặt AnonymousAuthenticationToken
    N->>Z: Anonymous context
    Z->>Z: Route được cấu hình permitAll()
    Z->>R: Cho phép request đi tiếp
    R-->>C: HTTP 200 public response
```

Điều kiện để luồng trên đạt **200**: route public tồn tại, được matcher đúng, không có filter khác từ chối (rate limit, CORS/CSRF theo ngữ cảnh, controller error, gateway policy...), và controller xử lý thành công. **Bearer filter bỏ qua việc xác thực Bearer không đồng nghĩa tất cả filter khác đều bỏ qua.**

### 3.1. Lúc nào gọi AS introspection?

Với cách cấu hình opaque token thông thường, **request không có Bearer token sẽ không gọi `OpaqueTokenIntrospector.introspect(...)`**. Không có credential để gửi vào RFC 7662.

```text
GET /public/catalog  (không Authorization)
  -> BearerTokenResolver.resolve(request) = null
  -> Không tạo BearerTokenAuthenticationToken
  -> Không gọi AS /introspect
  -> AnonymousAuthenticationFilter có thể gán anonymous identity
  -> Authorization dựa trên route
```

Đây là đặc tính quan trọng để tránh tạo quá tải AS khi khách chưa đăng nhập duyệt tài nguyên public. Nếu log cho thấy **cứ request anonymous lại có HTTP call đến introspection**, hãy kiểm tra custom filter, resolver, global middleware hoặc gateway: có thể đang gọi AS không cần thiết.

## 4. Luồng không có token nhưng truy cập endpoint private

Cùng request không có `Authorization`, nhưng client gọi:

```http
GET /api/orders/123 HTTP/1.1
Host: api.example.test
```

Với policy `hasAuthority("SCOPE_orders:read")` hoặc `authenticated()`:

```mermaid
flowchart TD
    A[GET /api/orders/123] --> B{Bearer credential có mặt?}
    B -->|Không| C[Bearer filter đi tiếp]
    C --> D[AnonymousAuthenticationFilter]
    D --> E[AnonymousAuthenticationToken]
    E --> F{Route requires authenticated/scope?}
    F -->|Có| G[Access denied]
    G --> H[ExceptionTranslationFilter]
    H --> I[TrustResolver nhận biết anonymous]
    I --> J[AuthenticationEntryPoint / Bearer challenge]
    J --> K[HTTP 401 cho protected API]
    F -->|Không, public route| L[Tiếp tục handler]
```

**Điểm tinh tế:** `AnonymousAuthenticationToken` có thể có `isAuthenticated() == true` như một giá trị kỹ thuật, nhưng **Spring Security không coi anonymous là một người dùng đã xác thực thật cho rule `authenticated()`**. Framework dùng `AuthenticationTrustResolver` để nhận biết anonymous và xử lý `401`/challenge thay vì cấp quyền private route.

### 4.1. Vì sao không trả 403?

Khi một anonymous principal không đủ quyền truy cập private endpoint, `ExceptionTranslationFilter` nhận ra caller **chưa xác thực** theo trust resolver và kích hoạt `AuthenticationEntryPoint`. Trong một Bearer Resource Server, kết quả thường là **401 Unauthorized** với `WWW-Authenticate` header thích hợp để client biết phải cung cấp credential.

Khi một **Bearer token hợp lệ** đã xác thực caller nhưng thiếu scope, kết quả thường là **403 Forbidden** (với `insufficient_scope` khi profile phù hợp). **401 và 403 phản ánh hai tình huống khác nhau**, không chỉ là “có hay không có data” trong controller.

## 5. Luồng Bearer credential sai: không được anonymous fallback

Giả sử một client gửi AT đã revoke:

```http
GET /public/catalog HTTP/1.1
Host: api.example.test
Authorization: Bearer FAKE_REVOKED_ACCESS_TOKEN
```

Ngay cả khi endpoint `/public/catalog` có `permitAll()`, **BearerTokenAuthenticationFilter thường được chạy trước authorization rule**. Nếu filter phát hiện Bearer token và introspector xác định token không hợp lệ, authentication **thất bại và filter sẽ kích hoạt failure handling**, thay vì bỏ qua lỗi để request trở thành anonymous rồi đến `permitAll()`.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant F as BearerTokenAuthenticationFilter
    participant P as OpaqueTokenAuthenticationProvider
    participant A as Authorization Server
    participant Z as AuthorizationFilter
    C->>F: GET /public/catalog + Bearer AT_REVOKED
    F->>P: authenticate(BearerTokenAuthenticationToken)
    P->>A: POST /introspect token=AT_REVOKED
    A-->>P: HTTP 200 active=false
    P-->>F: Authentication failure
    F-->>C: HTTP 401 / WWW-Authenticate
    Note over Z: AuthorizationFilter permitAll không tới lượt chạy
```

**Hậu quả vận hành thường gặp:** Một SPA/API client tự động thêm Authorization header vào **mọi request**, kể cả health/public endpoints. Khi AT hết hạn, nó có thể thấy `401` ngay ở nội dung vốn không cần đăng nhập. Điều này **không chứng minh `permitAll()` sai**; nó phản ánh việc client **chủ động trình bày một credential không hợp lệ**.

### 5.1. Có nên bỏ qua Bearer lỗi trên public route?

**Không nên làm mặc định.** Chọn cách xử lý theo yêu cầu nghiệp vụ:

1. Với tài nguyên thuần public, **client có thể không gửi Authorization header**.
2. Nếu public route phải độc lập với mọi credential được client gửi, cân nhắc **security chain riêng chỉ match public paths**, có chính sách filter riêng và đánh giá threat model.
3. Nếu một route cung cấp “nội dung public cộng thêm dữ liệu cá nhân khi có token”, cần thiết kế **optional authentication có chủ đích**; không âm thầm nuốt mọi lỗi token rồi trả dữ liệu như user anonymous.

Không gỡ `BearerTokenAuthenticationFilter` khỏi mọi endpoint để “sửa 401”, bởi việc đó có thể làm private API mất cơ chế authentication.

### 5.2. AS timeout không phải anonymous

Một AT có mặt nhưng RS không liên lạc được AS **không phải request không có token**. Nếu không có cache còn hiệu lực theo policy, RS phải **fail closed**; tùy cấu hình error handling có thể trả **503 Service Unavailable**, không tự cấp `AnonymousAuthenticationToken` để vượt qua private rule. Không coi network timeout là `active:false` đã được AS xác minh.

## 6. `AnonymousAuthenticationToken` có gì bên trong?

Khi anonymous support mặc định được bật, `AnonymousAuthenticationFilter` có thể gán:

```text
Authentication type = AnonymousAuthenticationToken
principal           = anonymousUser
authorities         = ROLE_ANONYMOUS
authenticated flag  = true (theo cấu trúc token)
```

**Các giá trị trên là mặc định phổ biến trong Spring Security**, có thể tùy chỉnh. `anonymousUser` không phải một user đã đăng ký trong identity store. `ROLE_ANONYMOUS` không phải `scope` do Authorization Server cấp. Không gán user ID/tenant/scope nghiệp vụ cho anonymous caller chỉ để có principal khác null.

### 6.1. `isAuthenticated()` có thể đánh lừa kiểm tra thủ công

Antipattern:

```java
Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();

if (authentication != null && authentication.isAuthenticated()) {
    // SAI nếu coi anonymous == authenticated user.
    performSensitiveAction();
}
```

Nếu `authentication` là `AnonymousAuthenticationToken`, điều kiện ở trên **có thể đúng**. Thay vào đó:

- Với route, ưu tiên **Spring Security `authenticated()` hoặc `hasAuthority(...)`**.
- Trong Java service thực sự cần kiểm tra trạng thái: dùng **`AuthenticationTrustResolver`** hoặc quy tắc identity được framework hỗ trợ.
- Không quyết định quyền thao tác nhạy cảm chỉ bằng `isAuthenticated()`.

### 6.2. `AuthenticationTrustResolver`

`AuthenticationTrustResolver` cung cấp cách phân biệt anonymous, remember-me và authenticated principal:

```java
import org.springframework.security.authentication.AuthenticationTrustResolver;
import org.springframework.security.authentication.AuthenticationTrustResolverImpl;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

AuthenticationTrustResolver trustResolver =
    new AuthenticationTrustResolverImpl();

Authentication current =
    SecurityContextHolder.getContext().getAuthentication();

boolean actualAuthentication =
    trustResolver.isAuthenticated(current);

boolean anonymous =
    trustResolver.isAnonymous(current);
```

**Đây là đoạn mẫu dùng bên trong một method, không phải source file độc lập.** Đối với API có scope, chỉ biết “không anonymous” vẫn **chưa đủ**: phải kiểm tra authority, audience và quyền object/tenant.

### 6.3. Đừng dựa vào literal string `anonymousUser`

Các so sánh như:

```java
if ("anonymousUser".equals(authentication.getName())) {
    // Không đáng tin như một authentication policy chung.
}
```

không nên là cách phân loại security: tên principal có thể được cấu hình lại, và một user đã xác thực cũng có thể có nickname trùng. Sử dụng **trust resolver hoặc kiểu Authentication** cùng policy phù hợp.

## 7. Phân biệt `permitAll()`, `anonymous()` và `authenticated()`

Đây là chỗ người học thường nhầm nhất:

| Rule Spring Security | Cho ai qua? | Use case |
|---|---|---|
| **`permitAll()`** | Không yêu cầu authorization tại rule đó; anonymous và authenticated đều có thể qua nếu các filter trước không từ chối | Public catalog, trang trợ giúp, tài liệu public |
| **`anonymous()`** | Chỉ caller được framework nhận diện là **anonymous** | Trang đăng nhập chỉ dành cho khách chưa đăng nhập |
| **`authenticated()`** | Caller đã xác thực theo trust resolver (anonymous không đạt) | API yêu cầu đăng nhập |
| **`fullyAuthenticated()`** | Authentication không phải anonymous hay remember-me trong mô hình framework | Hành động yêu cầu phiên đầy đủ nếu app dùng remember-me |
| **`hasAuthority("SCOPE_orders:read")`** | Authenticated principal có authority tương ứng | API cần scope đọc |
| **`denyAll()`** | Không ai được phép ở rule đó | Fail closed cho route chưa khai báo |

### 7.1. `permitAll()` khác `anonymous()`

```text
GET /public/catalog:
  no token              -> permitAll => cho qua
  valid Bearer token    -> permitAll => cũng cho qua (sau authentication thành công)

GET /only-guests:
  no token              -> anonymous => cho qua
  valid Bearer token    -> anonymous => từ chối (caller không phải anonymous)
```

Một public landing page thường **nên dùng `permitAll()`**, không dùng `anonymous()` nếu người đã đăng nhập vẫn được phép xem.

### 7.2. `authenticated()` không chỉ là non-null

Spring Security dùng `AuthenticationTrustResolver` và authorization managers phù hợp để hiểu anonymous không đạt `authenticated()`. Không thay `authenticated()` bằng một expression/custom filter chỉ kiểm tra `SecurityContextHolder.getContext().getAuthentication() != null`.

### 7.3. `hasAuthority("ROLE_ANONYMOUS")` không phải biểu diễn public tối ưu

Một rule như `hasAuthority("ROLE_ANONYMOUS")` có thể chỉ cho anonymous, không cho người đã xác thực. Đối với route được phép công khai cho mọi người, `permitAll()` rõ nghĩa hơn. Không cấp `SCOPE_orders:read` cho `ROLE_ANONYMOUS` để “mọi người có thể đọc”, vì nó khiến phạm vi OAuth mất ý nghĩa và khó kiểm toán.

## 8. Spring Boot cấu hình cơ bản: public và private routes

Ví dụ Spring Boot 3.x / Spring Security 6.x cho một REST API **chỉ xác thực bằng Bearer header**, không sử dụng cookie/session browser làm credential:

### 8.1. Dependency

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
}
```

### 8.2. Cấu hình introspection

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: ${OAUTH_RS_CLIENT_ID}
          client-secret: ${OAUTH_RS_CLIENT_SECRET}
```

RS credential ở `client-id/client-secret` là **credential gọi introspection**, không phải access token/refresh token của người dùng. Không đưa secret thật vào Git/console; sử dụng secret manager hoặc runtime injection.

### 8.3. `SecurityFilterChain` minh bạch

```java
package com.example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            // CHỈ áp dụng nếu toàn API thuần Bearer, không cookie auth.
            .csrf(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/public/catalog")
                    .permitAll()
                .requestMatchers(HttpMethod.GET, "/public/health")
                    .permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
```

**Lưu ý bảo mật:**

- `/public/catalog` public với `permitAll()`, nhưng **Bearer token lỗi vẫn có thể bị filter từ chối** nếu client cố gửi.
- `/api/orders/**` cần scope sau khi introspection xác minh token; anonymous không được cấp `SCOPE_...`.
- `anyRequest().denyAll()` buộc route mới phải được review/chấp thuận.
- `csrf.disable()` **không áp dụng mù quáng** cho BFF/cookie session hoặc ứng dụng web có credential tự gửi bởi browser. CSRF và CORS là hai lớp khác Bearer authentication.
- `STATELESS` không đồng nghĩa không có `SecurityContext` cho request đang xử lý.
- Dù token có scope, RS vẫn cần audience và quyền tenant/object ở lớp tương ứng.

### 8.4. Thêm endpoint chỉ dành cho anonymous

Nếu thực sự cần một route dành riêng cho khách chưa đăng nhập:

```java
.requestMatchers(HttpMethod.GET, "/public/only-guests")
    .anonymous()
```

Đặt rule trước `.anyRequest().denyAll()`. Khi user đã có Bearer token hợp lệ và truy cập `/public/only-guests`, `anonymous()` **không cho qua**; đó là khác biệt có chủ ý với `permitAll()`.

## 9. Ma trận hành vi với cấu hình ví dụ

| Request | Bearer token | Route policy | Kết quả chính |
|---|---|---|---|
| `GET /public/catalog` | Không có | `permitAll` | Public controller có thể chạy, thường 200 |
| `GET /public/catalog` | Active token đúng AS | `permitAll` | Authentication xử lý trước, controller có thể chạy |
| `GET /public/catalog` | Inactive/revoked token | `permitAll` | Có thể trả **401 trước authorization** |
| `GET /public/catalog` | Malformed Bearer header | `permitAll` | Có thể trả lỗi Bearer parser trước controller |
| `GET /api/orders/123` | Không có | `SCOPE_orders:read` | **401** / Bearer challenge |
| `GET /api/orders/123` | AT active đúng scope/audience | `SCOPE_orders:read` | Qua scope; còn object/tenant policy |
| `GET /api/orders/123` | AT active thiếu scope | `SCOPE_orders:read` | Thường **403** |
| `POST /api/orders` | Không có | `SCOPE_orders:write` | Thường **401** |
| `POST /api/orders` | AT read-only | `SCOPE_orders:write` | Thường **403** |
| `GET /public/only-guests` | Không có | `anonymous` | Có thể chạy |
| `GET /public/only-guests` | AT active | `anonymous` | Từ chối, thường 403 |
| `GET /not-configured` | Không có | `denyAll` | Không được phép |
| `GET /not-configured` | AT active | `denyAll` | Không được phép |

**Các HTTP status là kết quả điển hình**, còn response cuối có thể chịu ảnh hưởng entry point/custom error handler, matcher, security chain, controller và gateway. Test bằng chính phiên bản Spring đang chạy; không suy tất cả case `denyAll` luôn có cùng status.

## 10. Không có header, header Basic và header Bearer sai khác nhau

`DefaultBearerTokenResolver` mặc định tìm **Bearer token trong `Authorization` header**. Nhưng “không tìm thấy Bearer token” có thể có nhiều nguyên nhân:

| Header trên request | Bearer resolver mặc định xử lý | Điều cần nhớ |
|---|---|---|
| Không có `Authorization` | Không tìm thấy Bearer credential | Bearer filter cho đi tiếp |
| `Authorization: Bearer AT1` | Trích AT1 | Thử authentication qua AS |
| `Authorization: Bearer <malformed>` | Có thể báo lỗi định dạng Bearer | Không tự trở thành anonymous |
| `Authorization: Basic abc...` | Không phải Bearer | Bearer filter thường không xác thực; **filter Basic khác có thể xử lý** |
| `Authorization: DPoP AT1` | Không phải Bearer theo default resolver | DPoP cần profile/filter riêng |
| `Authorization: Bearer` | Có tiền tố Bearer nhưng thiếu token | Có thể bị xem là Bearer malformed |
| `access_token=AT1` trong query | Bị bỏ qua theo cấu hình mặc định | Không nên bật query transport |
| `access_token=AT1` trong form body | Bị bỏ qua theo cấu hình mặc định | Không nên dùng làm đường credential tùy tiện |

**Không diễn dịch bảng như một cam kết rằng Basic hay DPoP request luôn anonymous**: một ứng dụng có thể bật thêm `httpBasic()`, form login, DPoP integration hoặc gateway authentication, khi đó các filter khác có thể xác thực/từ chối request trước anonymous filter.

### 10.1. Vấn đề Authorization header lặp

HTTP request có nhiều `Authorization` headers hoặc các proxy gộp chúng có thể tạo parsing khác nhau giữa các lớp. Để tránh credential confusion:

- Cấu hình gateway/backend **từ chối header nhập nhằng** thay vì đoán credential đầu tiên.
- Chỉ nhận một vị trí truyền bearer theo contract.
- Không triển khai parser tùy tiện bằng `startsWith("Bearer ")` rồi chia chuỗi thiếu validation.
- Test các dạng header lặp, khác chữ hoa/thường, whitespace, overlong, invalid characters.

**Không khẳng định `DefaultBearerTokenResolver` tự từ chối mọi kiểu duplicate HTTP Authorization header trên mọi container**; phải kiểm tra cách servlet container và proxy hiển thị headers cho resolver.

## 11. Tại sao token trong query string không làm caller thành authenticated?

Spring Security `DefaultBearerTokenResolver` hỗ trợ cấu hình:

```java
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();

resolver.setAllowUriQueryParameter(false);     // Default.
resolver.setAllowFormEncodedBodyParameter(false); // Default.
```

Với các mặc định đó:

```http
GET /api/orders/123?access_token=AT1 HTTP/1.1
Host: api.example.test
```

Bearer filter **không sử dụng token query để authenticate**, nên với route cần `SCOPE_orders:read`, request vẫn thường bị challenge **401**. Trên public route, nó có thể đi tiếp dưới danh tính anonymous. **Nhưng raw token đã lọt vào URL**, có thể bị ghi lại bởi proxy, browser history, referrer và telemetry — đây vẫn là **sự cố thiết kế**, không phải đường an toàn.

### 11.1. Vì sao không bật form/query token chỉ để sửa lỗi client?

RFC 6750 mô tả một số phương thức truyền token, nhưng khuyến nghị không dùng URI query vì rủi ro lộ. Với Spring Resource Server:

- **Ưu tiên `Authorization: Bearer ...` qua TLS**.
- Không bật `setAllowUriQueryParameter(true)` khi không có hợp đồng/kiểm soát rất đặc thù.
- Không tự đọc `access_token` từ `request.getParameter` trong controller để tạo Authentication.
- Không đưa access token vào URL khi redirect hoặc chuyển tiếp service.

**Một request bị coi là anonymous không có nghĩa request đó không mang dữ liệu bí mật**. URL có token dù bị filter bỏ qua vẫn phải được bảo vệ và làm sạch khỏi logs.

## 12. Quan sát anonymous Authentication trong controller

Một chi tiết khó thấy: **Spring MVC argument resolution** cho `Principal`/`Authentication` thường dùng `HttpServletRequest#getPrincipal()`. Đối với anonymous authentication, Servlet API có thể trả **`null`** ngay cả khi `SecurityContextHolder` có `AnonymousAuthenticationToken`.

### 12.1. Cách quan sát đúng: `@CurrentSecurityContext`

```java
package com.example.orders.api;

import java.util.Map;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.annotation.CurrentSecurityContext;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CatalogController {

    @GetMapping("/public/catalog")
    public Map<String, String> catalog(
            @CurrentSecurityContext SecurityContext context) {

        Authentication authentication =
            context == null ? null : context.getAuthentication();

        boolean anonymous =
            authentication == null
                || authentication instanceof AnonymousAuthenticationToken;

        return Map.of(
            "catalog", "public",
            "viewerType", anonymous ? "guest" : "authenticated");
    }
}
```

Ví dụ này **không trả claims hoặc raw token** cho client, chỉ trả một nhãn ở mức công khai. Nếu hệ thống có nhiều loại Authentication (remember-me, DPoP, session, service identity), nên dùng `AuthenticationTrustResolver` thay vì coi mọi subtype khác `AnonymousAuthenticationToken` đều là user đã login đủ quyền.

**Chú ý:** `@CurrentSecurityContext` đọc trực tiếp SecurityContext. Đây là cách đáng tin hơn để **quan sát anonymous token** trong Spring MVC so với tham số method `Authentication authentication` được MVC resolve qua Servlet principal.

### 12.2. Mẫu dễ gây hiểu sai

```java
@GetMapping("/public/debug")
public String debug(Authentication authentication) {
    // Trong Spring MVC, anonymous request có thể nhận null ở đây,
    // mặc dù SecurityContextHolder đang giữ AnonymousAuthenticationToken.
    return authentication == null ? "no principal" : authentication.getName();
}
```

Không suy rằng **`null` tại controller nghĩa `AnonymousAuthenticationFilter` không chạy**. Nó có thể là khác biệt giữa MVC argument resolver và context của Spring Security.

### 12.3. `@AuthenticationPrincipal` ở route public

`@AuthenticationPrincipal` có thể trả principal object kiểu `String` của anonymous token, còn khi Bearer token hợp lệ, principal có thể là `OAuth2AuthenticatedPrincipal`. Vì vậy một method chỉ nhận:

```java
@AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal
```

không nhất thiết nhận được principal kiểu OAuth trên anonymous request; có thể là `null` hoặc hành vi phụ thuộc cách resolve type. **Không gọi `principal.getAttribute("sub")` khi chưa kiểm tra null/type**. Public controllers nên thiết kế rõ branch anonymous, hoặc tách public và authenticated routes.

## 13. Anonymous Authentication có thể bị tắt

Spring Security hỗ trợ vô hiệu anonymous filter:

```java
http.anonymous(anonymous -> anonymous.disable());
```

Khi tắt:

- `SecurityContext` có thể **không có Authentication** trên request không credential.
- `permitAll()` vẫn là rule cho phép public access theo authorization policy.
- Các controller/loggers **không được mặc định Authentication luôn non-null**.
- `anonymous()` không còn cùng ý nghĩa/hành vi mong đợi do không có anonymous identity tự động.
- Cách entry point/trạng thái lỗi ở protected route cần test theo cấu hình cụ thể.

**Không cần tắt anonymous filter để bảo vệ một API private.** Dùng `authenticated()`/`hasAuthority(...)` vốn đã từ chối anonymous. Việc tắt nó chỉ nên là quyết định kiến trúc có lý do rõ, vì có thể phá các helper/callback/audit vốn dựa trên anonymous identity.

### 13.1. Tùy chỉnh anonymous identity

`AnonymousConfigurer` hỗ trợ tùy chỉnh principal, authorities và key. Ví dụ cho một legacy web app:

```java
http.anonymous(anonymous -> anonymous
    .principal("guest")
    .authorities("ROLE_GUEST")
);
```

**Đừng dùng khả năng tùy chỉnh này để gán `SCOPE_orders:read` cho anonymous**: nó sẽ phá ý nghĩa OAuth scope và có thể làm protected route chấp nhận request không có token.

Nếu cần API thực sự public, **`permitAll()` là chính sách đơn giản hơn**. Nếu cần quyền riêng cho guest, giữ authority guest ở **một miền quyền tách biệt với OAuth scope**, định nghĩa rõ hành động nào cho phép và test không vượt tenant/object policy.

### 13.2. `AnonymousAuthenticationProvider` có tác dụng gì?

Spring Security có `AnonymousAuthenticationProvider` hỗ trợ xử lý kiểu `AnonymousAuthenticationToken` trong authentication manager khi cần. **Đây không phải AS OAuth2 và cũng không gọi introspection**. Key nội bộ của anonymous provider/filter không phải credential bảo mật người dùng; không dùng nó để thiết kế cơ chế login hoặc chứng thực service.

## 14. Mở public endpoint bằng chain riêng

Một số ứng dụng yêu cầu `/public/**` luôn phục vụ nội dung giống nhau **ngay cả khi client vô tình gửi Bearer token hết hạn**. Với một security chain chung có OAuth2 Resource Server, Bearer filter có thể từ chối trước `permitAll()`. Một phương án có chủ đích là **tách SecurityFilterChain theo đường dẫn**.

### 14.1. Ví dụ ba filter chains không chồng lấn

```java
package com.example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class MultiChainSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain publicChain(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/public/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().permitAll());

        // Có chủ đích KHÔNG bật oauth2ResourceServer ở publicChain.
        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()));
        return http.build();
    }

    @Bean
    @Order(3)
    SecurityFilterChain fallbackChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .anyRequest().denyAll());
        return http.build();
    }
}
```

**Đây là ví dụ chiến lược route matching**; chỉ dùng thay **một-chain** ở mục 8, không khai báo cả hai security configurations vào cùng một application context. Các chain vẫn cần điều chỉnh **CSRF/session/CORS/header policies** theo method và threat model; riêng public chain không có OAuth2 Bearer filter nên **không hỗ trợ personalized response từ Bearer token**.

### 14.2. Tại sao cần fallback chain?

Khi dùng `securityMatcher("/public/**")` và `securityMatcher("/api/**")`, request khác hai nhóm có thể **không khớp chain nào**, dẫn đến nguy cơ endpoint ngoài phạm vi không được Spring Security bảo vệ. Fallback `anyRequest().denyAll()` giúp **fail closed** cho routes chưa được phê duyệt.

### 14.3. Không nên dùng `web.ignoring()` cho mọi public endpoint

`permitAll()` **giữ request trong Spring Security filter chain**, giúp các cơ chế như security headers, context integration hoặc các filter khác tiếp tục có hiệu lực theo cấu hình. `web.ignoring()` có thể khiến đường dẫn **bỏ qua toàn bộ security chain**: không chỉ bỏ Bearer filter mà còn bỏ nhiều kiểm soát khác. Đối với public API, **ưu tiên `permitAll()` hoặc chain riêng có giới hạn**, không bỏ qua security filters một cách rộng.

### 14.4. Không dùng public chain để truy cập dữ liệu cá nhân

Nếu `GET /public/catalog` được thiết kế thêm giá/giảm giá cá nhân hóa khi user có token, việc **không cấu hình Bearer filter ở public chain** sẽ không xác minh token đó. Không được tự đọc `Authorization` trong controller rồi parse principal để phục vụ personalized data. Thiết kế hai endpoint/chain rõ ràng hoặc cơ chế optional auth có kiểm thử và không fail-open.

## 15. Xử lý WWW-Authenticate và 401/403 theo RFC 6750

RFC 6750 quy định cách Resource Server truyền Bearer authentication challenge. Một số response minh họa:

### 15.1. Request thiếu token tới private resource

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
```

Không nên tự thêm `error="invalid_token"` chỉ vì **client không gửi token**. “Missing credential” không đồng nhất “credential bị AS từ chối”. Spring có thể đặt realm theo cấu hình; ví dụ không phải yêu cầu mọi ứng dụng phải có realm này.

### 15.2. Bearer token không hợp lệ

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Client đã gửi một token không được chấp nhận. **Không đặt nguyên token vào `error_description` hoặc response JSON**, kể cả khi nó sai định dạng. Nếu AS xác định token inactive, không tiết lộ user/tenant hay lý do thu hồi cho caller không có quyền.

### 15.3. Token đã xác thực nhưng thiếu quyền

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
Cache-Control: no-store
```

Đây là ví dụ khi route cần `orders:write` và token chỉ có `orders:read`. `scope` trong challenge phải là giá trị **đúng policy và không tiết lộ metadata nhạy cảm không cần**. HTTP status/challenge thực tế phụ thuộc Spring entry point/access denied handler và custom policy.

### 15.4. AS introspection lỗi

```text
RS -> AS introspection:
  HTTP 200 {"active": false}   -> Credential không được công nhận
  HTTP 401                     -> RS caller auth với AS có thể bị lỗi
  HTTP 429 / 5xx / timeout     -> AS không cung cấp trạng thái token mới
```

**Đừng trả `invalid_token` cho tất cả lỗi AS**. Nếu chính credential của RS bị sai hoặc AS unavailable, đây là vấn đề tích hợp/hạ tầng; khi không có cache verified còn hạn, RS phải **fail closed** và nên có error contract như `503` nếu phù hợp, nhưng cần custom security-layer exception handling/test — **đừng giả định Spring mặc định luôn chọn status 503**.

## 16. Vai trò của `ExceptionTranslationFilter`

**`ExceptionTranslationFilter`** là cầu nối giữa exceptions trong security flow và HTTP responses:

| Tình huống | Phân loại | Hướng xử lý |
|---|---|---|
| Anonymous truy cập `authenticated()` | Không có user authenticated | `AuthenticationEntryPoint`, thường 401 |
| Bearer authenticated thiếu scope | `AccessDeniedException` | `AccessDeniedHandler`, thường 403 |
| Bearer credential sai ngay tại bearer filter | Authentication failure ở authentication mechanism | Bearer filter/failure handler gọi entry point, thường 401 |
| AS HTTP error | Dependency failure | Không cho qua; status tùy handler/contract |
| Controller ném exception nghiệp vụ | Không nhất thiết authentication issue | Public error mapping riêng, không log raw token |

Spring sử dụng `AuthenticationTrustResolver` để quyết định khi một access denied trên anonymous phải chuyển sang **entry point (challenge)** thay vì xử lý như một người đã xác thực bị thiếu quyền. Đây là lý do `isAuthenticated()` của anonymous token không khiến `ExceptionTranslationFilter` nhầm anonymous thành authenticated principal theo semantics của framework.

### 16.1. `@ControllerAdvice` chưa chắc xử lý được authentication failure

Bearer filter nằm **trước controller**. Khi token malformed/inactive, lỗi có thể đã được xử lý ở Spring Security filter chain, nên một `@RestControllerAdvice` không nhất thiết nhận nó. Nếu API muốn một JSON error envelope nhất quán:

- Cấu hình `AuthenticationEntryPoint` và `AccessDeniedHandler` thích hợp với Resource Server.
- Giữ `WWW-Authenticate` và semantics RFC 6750 khi profile yêu cầu.
- Test cả response body/status/headers trên đường filter, không chỉ trên controller.
- Không phản chiếu raw `Authorization`, exception HTTP client `config` hoặc introspection body.

### 16.2. Không nên chuyển mọi lỗi sang 200

Một số client integration cố “giữ UI hoạt động” bằng cách bắt mọi `401` rồi gọi lại endpoint không token. Nếu endpoint private, cách đó không giải quyết thiếu quyền và có thể tạo retry storm. Nếu endpoint public, đúng hơn là **không gửi token ngay từ đầu** hoặc thiết kế chain rõ ràng. Không biến lỗi auth thành HTTP 200 với `{"success":false}` nếu điều đó làm cache/proxy/client hiểu sai trạng thái bảo mật.

## 17. Kiểm thử anonymous request bằng MockMvc

Để xác nhận filter chain hoạt động, nên có hai nhóm test khác nhau:

1. **Authentication/authorization test:** public/private routes, anonymous/valid Bearer/invalid Bearer, 401/403.
2. **Introspection integration test:** AS thực sự được gọi khi có token, không được gọi khi thiếu token.

`spring-security-test` có hai helper hữu ích:

- `anonymous()`: đưa một `AnonymousAuthenticationToken` test vào `SecurityContext`.
- `opaqueToken()`: giả lập principal đã được xác thực bằng opaque token.

**Cả hai helper tạo test authentication ở mức Spring Security và không tự chứng minh một HTTP call introspection đã diễn ra.** Để kiểm tra **Bearer filter quyết định có gọi introspector hay không**, nên gửi một HTTP request MockMvc thực tế **không gắn helper/token** và quan sát custom introspector/stub.

### 17.1. Dependency test

```groovy
dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

### 17.2. Test `permitAll()` và `authenticated()`

Giả sử ứng dụng có security config ở mục 8, và controller `GET /public/catalog` trả 200; `GET /api/orders/123` cần `SCOPE_orders:read`:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.anonymous;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class PublicAndPrivateRoutesTest {

    @Autowired MockMvc mvc;

    @Test
    void publicCatalogAllowsAnonymous() throws Exception {
        mvc.perform(get("/public/catalog").with(anonymous()))
            .andExpect(status().isOk());
    }

    @Test
    void privateOrdersRejectAnonymous() throws Exception {
        mvc.perform(get("/api/orders/123").with(anonymous()))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void readScopeCanAccessReadRoute() throws Exception {
        mvc.perform(get("/api/orders/123").with(opaqueToken()
                .authorities(new SimpleGrantedAuthority("SCOPE_orders:read"))))
            .andExpect(status().isOk());
    }
}
```

**Giới hạn:** Đây là mẫu test cho ứng dụng có controller/fixture, business permissions và property cần thiết. `anonymous()`/`opaqueToken()` không thay actual HTTP Bearer processing; `opaqueToken()` cho request một Authentication giả lập, không gọi AS. Cần tích hợp đúng các test dependencies và filter chain của ứng dụng thực tế.

### 17.3. Phương án rõ hơn: không dùng helper để test “không header”

```java
@Test
void noAuthorizationHeaderStillAllowsPublic() throws Exception {
    mvc.perform(get("/public/catalog"))
        .andExpect(status().isOk());
}

@Test
void noAuthorizationHeaderChallengesPrivate() throws Exception {
    mvc.perform(get("/api/orders/123"))
        .andExpect(status().isUnauthorized());
}
```

Đây là cách **thật hơn** để kiểm tra việc request không có Bearer credential. Tuy nhiên chỉ nhìn status vẫn chưa chứng minh không introspect; cần thêm spy/stub counter hoặc HTTP mock server như các phần sau.

## 18. Test không có Bearer token thì introspector không được gọi

Một cách kiểm tra trực tiếp hơn là cấu hình **`OpaqueTokenIntrospector` test bean có bộ đếm** và gửi request qua `MockMvc` thực sự. Đây là ví dụ sử dụng **fake token**, không dùng credential production.

### 18.1. Kiểm thử với introspector stub có bộ đếm

```java
package com.example.orders.security;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class AnonymousIntrospectionCountTest {

    @Autowired MockMvc mvc;
    @Autowired AtomicInteger introspections;

    @BeforeEach
    void reset() {
        introspections.set(0);
    }

    @Test
    void anonymousPublicRequestDoesNotIntrospect() throws Exception {
        mvc.perform(get("/public/catalog"))
            .andExpect(status().isOk());
        assertEquals(0, introspections.get());
    }

    @Test
    void anonymousProtectedRequestDoesNotIntrospect() throws Exception {
        mvc.perform(get("/api/orders/123"))
            .andExpect(status().isUnauthorized());
        assertEquals(0, introspections.get());
    }

    @Test
    void invalidBearerOnPublicStillAttemptsAuthentication() throws Exception {
        mvc.perform(get("/public/catalog")
                .header("Authorization", "Bearer FAKE_INVALID_AT"))
            .andExpect(status().isUnauthorized());
        assertEquals(1, introspections.get());
    }

    @TestConfiguration
    static class StubIntrospection {

        @Bean
        AtomicInteger introspections() {
            return new AtomicInteger();
        }

        @Bean
        OpaqueTokenIntrospector testIntrospector(AtomicInteger calls) {
            return token -> {
                calls.incrementAndGet();
                if ("FAKE_VALID_AT".equals(token)) {
                    return new DefaultOAuth2AuthenticatedPrincipal(
                        "employee-123",
                        Map.of(
                            "sub", "employee-123",
                            "scope", List.of("orders:read"),
                            "aud", "orders-api"),
                        List.of(new SimpleGrantedAuthority("SCOPE_orders:read")));
                }
                throw new BadOpaqueTokenException("invalid_token");
            };
        }
    }
}
```

**Giả định cần thiết:**

- Test app đã có controller `GET /public/catalog`, `GET /api/orders/123` và security chain mục 8.
- Không khai báo một `OpaqueTokenIntrospector` bean thứ hai gây ambiguity.
- Tests không chạy song song với cùng `AtomicInteger`; nếu test parallel, tách context/stub hoặc dùng counter riêng theo request.
- Test bean **cố ý không gọi AS** và **chỉ được phép tồn tại trong test context**, không copy `return new DefaultOAuth2AuthenticatedPrincipal(...)` này vào production.

Kết quả có ý nghĩa:

```text
No Authorization + public route  -> 200, introspections=0
No Authorization + private route -> 401, introspections=0
Invalid Bearer + public route    -> 401, introspections=1
```

Thực nghiệm này chứng minh **logic chọn nhánh Bearer của security filter khi chạy qua MockMvc và test bean**. Nó chưa chứng minh được AS URI, Basic credential, TLS hay phản hồi RFC 7662 ngoài mạng.

### 18.2. Test public route với Bearer hợp lệ

```java
@Test
void validBearerOnPublicIsStillProcessedByBearerFilter() throws Exception {
    introspections.set(0);
    mvc.perform(get("/public/catalog")
            .header("Authorization", "Bearer FAKE_VALID_AT"))
        .andExpect(status().isOk());
    assertEquals(1, introspections.get());
}
```

Đoạn method này được thêm vào class test `AnonymousIntrospectionCountTest`. Mục tiêu là xác nhận `permitAll()` **không chặn thử xác thực Bearer khi client đã trình bày token**, không phải khuyến nghị public endpoint bắt buộc nhận token.

## 19. Kiểm thử thật với Authorization Server stub

Nếu cần kiểm tra cả RFC 7662, giữ Spring Security filter/provider/introspector thật và thay **AS endpoint bằng HTTP mock server** trong test environment:

```mermaid
sequenceDiagram
    participant T as Test Client
    participant F as Bearer filter
    participant I as Real Opaque Introspector
    participant A as HTTP AS Stub
    T->>F: GET /public/catalog (no Authorization)
    Note over F: Resolver returns null
    F-->>T: Public route 200
    Note over A: No HTTP introspection request
    T->>F: GET /api/orders/123 + Bearer FAKE_VALID_AT
    F->>I: introspect(FAKE_VALID_AT)
    I->>A: POST /introspect with RS test credentials
    A-->>I: active=true, scope, aud, exp
    I-->>F: Verified principal
    F-->>T: Authorized API response if policies pass
```

### 19.1. Các response HTTP stub nên chuẩn bị

**Active token:**

```json
{
  "active": true,
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1893456000
}
```

**Inactive token:**

```json
{"active": false}
```

**AS caller authentication lỗi:** HTTP 401 từ introspection endpoint, **không** suy Bearer token của user inactive.

**AS không khả dụng:** HTTP 5xx, timeout, TLS verification fail hoặc malformed JSON. Không tạo principal giả và không cho private controller chạy.

### 19.2. Những điều phải assert

- Request **không header** không gọi AS stub.
- Request có **Bearer hợp lệ** gọi `POST /introspect` một lần theo setup không có caching.
- RS dùng credential introspection riêng ở outbound call; không để client AT thay thế RS credential.
- `active:false` bị từ chối ngay cả trên public route nếu Bearer filter thuộc chain và token đã được gửi.
- `active:true` **không bỏ qua** scope/audience/tenant policy.
- Không có raw Bearer token/RT/client secret trong logs, traces, APM hoặc test report.
- Filter chain public riêng (nếu có) phải được kiểm tra riêng: request public có Bearer header không gọi AS nếu chain không bật Resource Server.

**Không mock toàn bộ `OpaqueTokenIntrospector` trong test được tuyên bố là HTTP introspection integration**, vì như vậy không kiểm tra endpoint URI, transport, HTTP status parser hay client credentials của RS.

## 20. Các tình huống vận hành thường gặp

### 20.1. Trang catalog public trả 401 sau khi user logout

Một SPA có interceptor:

```typescript
// Antipattern: luôn gắn token đã hết hạn vào mọi API call.
async function callApi(path: string, token: string | null) {
  return fetch(path, {
    headers: token ? { Authorization: "Bearer " + token } : {}
  });
}

await callApi("/public/catalog", staleAccessToken);
```

Sau logout/expiration, interceptor vẫn giữ AT cũ và đính vào `/public/catalog`. RS Bearer filter cố xác minh; AS trả `active:false`, request bị `401` **mặc dù route public**.

Khắc phục: cập nhật client/token manager để **không gửi Bearer header khi gọi tài nguyên thuần public**; nếu đã logout, xóa tham chiếu AT còn nằm trong memory. Với API cần optional personalization, thiết kế contract và chain riêng; không nuốt mọi lỗi token một cách âm thầm.

### 20.2. Endpoint chỉ dành khách nhưng user đã login bị 403

Route `/public/only-guests` có `anonymous()`; user đã có AT valid. Spring tạo Bearer Authentication nên caller **không anonymous** và rule từ chối. Nếu ý định thực sự là “người đăng nhập cũng xem được”, đổi rule thành `permitAll()`. Nếu chỉ muốn user chưa đăng nhập mới vào trang đăng ký, giữ `anonymous()` và cung cấp trải nghiệm UI phù hợp.

### 20.3. Service gửi `Basic` nhầm tới Bearer-only RS

Một internal client nhầm rằng credential dành cho `/introspect` phải gắn vào mọi API call:

```http
GET /api/orders/123 HTTP/1.1
Authorization: Basic <client-credentials>
```

Trong chain chỉ có Bearer authentication, request này **không phải Bearer AT hợp lệ** và thường kết thúc như một caller chưa xác thực ở protected route, với `401`. Nếu bật `httpBasic()` ở chain khác, behavior sẽ khác. **Không dùng RS introspection credential làm access token cho Orders API**.

### 20.4. Anonymous user bị nhận nhầm là authenticated

Một business service dùng:

```java
if (SecurityContextHolder.getContext().getAuthentication()
        .isAuthenticated()) {
    exportCustomerData();
}
```

Khi `AnonymousAuthenticationToken.isAuthenticated()` là true, service có thể mở quyền trái ý định. Sửa bằng **route/method authority checks** và object authorization; nếu kiểm tra thủ công là bắt buộc, dùng `AuthenticationTrustResolver` để phân biệt anonymous, không chỉ boolean.

### 20.5. Public health check bị AS outage ảnh hưởng

Một kube readiness probe gọi `GET /public/health` **không header**. Với chain chung và không có custom middleware gọi AS, Bearer filter bỏ qua introspection; AS outage không làm probe fail **do Bearer authentication**. Nhưng nếu probe bị ingress/service mesh tự động gắn Bearer token lỗi hoặc custom authentication filter không kiểm tra có token không, probe có thể nhận 401/503.

**Không coi `health=200` là bằng chứng introspection còn tốt**. Cần metric/synthetic check riêng cho bảo mật API bằng test credential có quyền tối thiểu.

## 21. Optional authentication: public content có cá nhân hóa

Một số hệ thống muốn endpoint `GET /catalog` phục vụ nội dung public cho khách và bổ sung các trường như wishlist hoặc price tier cho người dùng có AT hợp lệ. Thiết kế này **khác** route public hoàn toàn, vì nó có ba trạng thái:

1. **Không có credential** → trả nội dung public, không cần gọi AS.
2. **Bearer token hợp lệ** → xác minh qua AS và áp scope/audience/tenant trước khi trả phần cá nhân.
3. **Bearer token không hợp lệ** → báo lỗi xác thực; **không ngầm coi là anonymous** trừ khi một hợp đồng, chính sách và risk review riêng cho phép và xử lý rõ ràng.

### 21.1. Vì sao fallback khi token invalid có thể nguy hiểm?

Nếu ứng dụng tự viết:

```text
try:
    principal = introspect(bearer)
catch any_error:
    principal = anonymous
return catalog(principal)
```

thì nó đã gộp **expired/revoked**, **AS timeout**, **AS 401 client auth lỗi**, **TLS compromise** và các trường hợp malformed vào cùng “guest”. Một request gian lận có thể được coi là thành công, khiến client không nhận ra credential đã bị revoke, hoặc gây leak qua phân nhánh business logic.

**Không dùng `catch(Exception) -> anonymous()` như giải pháp chịu lỗi.** Thiết kế đúng cần phân loại lỗi, bảo vệ dữ liệu cá nhân, và quy định HTTP contract cho client.

### 21.2. Thiết kế API dễ kiểm soát hơn

Một lựa chọn minh bạch:

| Endpoint | Credential | Policy |
|---|---|---|
| `GET /public/catalog` | Không cần, không cá nhân hóa | `permitAll`, có thể thuộc public chain |
| `GET /api/my-catalog` | Bearer hợp lệ | `authenticated` và scope/audience/object policy |

Client chọn endpoint phù hợp, thay vì cố gửi token trên public route rồi mong filter chấp nhận mọi trạng thái.

Nếu business thật sự yêu cầu **một URL phục vụ cả hai ngữ cảnh**, hãy tài liệu hóa contract: client có/không gửi Bearer; nếu Bearer được gửi, phải xử lý token lỗi thế nào; nội dung nào có thể cache; những claims nào được tiết lộ. Test từng nhánh bằng HTTP thật, không chỉ branch điều kiện trong controller.

### 21.3. Response caching cho public vs personalized

Đừng để cùng một CDN cache key dùng lẫn:

- Response public dành cho anonymous.
- Response chứa dữ liệu cá nhân dành cho authenticated subject.

**Response cá nhân hóa cần cache policy phù hợp**, thường không được chia sẻ công khai; `Vary: Authorization` có thể là một phần cấu hình nhưng không tự thay phân quyền và cache-control. Không để proxy lưu raw Bearer credential làm cache key/log khi không cần.

## 22. Anonymous request và opaque introspection cache

Introspection cache (nếu được triển khai) chỉ có ý nghĩa khi **có credential đã được xác minh**. Với anonymous request:

```text
BearerTokenResolver.resolve(request) == null
    -> không có token fingerprint để cache lookup
    -> không gọi OpaqueTokenIntrospector
    -> AnonymousAuthenticationFilter tạo guest context nếu bật
```

**Không cache một entry tên “anonymous token”** rồi trả nó cho mọi bearer request sai; đó là trộn lẫn tính hợp lệ token với absence-of-token.

### 22.1. Cache dương của Bearer token

Nếu RS cache introspection, cần:

```text
positive_cache_ttl =
    min(configured_ttl, max(0, exp - now))
```

Đây là giới hạn thực hành khi có `exp` đáng tin. Cache dương phải có TTL hữu hạn và không kéo dài token vượt expiration. Khi AS revoke, positive cache có thể tạm stale tới TTL hoặc khi invalidation được xử lý; vì thế **revocation-to-denial SLO** là một phần an ninh của Resource Server.

### 22.2. Không dùng cache quá hạn để “chuyển user về anonymous”

Nếu token của một người dùng ở trong positive cache đã hết TTL và AS hiện unavailable:

- **Không dùng cache quá hạn để tiếp tục authenticated.**
- **Không chuyển client sang anonymous để đi vào private API.**
- Trả lỗi phù hợp với dependency outage khi không có kết quả xác minh đáng tin.
- Nếu request muốn nội dung public thuần, client có thể chủ động thực hiện **một request mới không có credential** theo API contract.

### 22.3. Negative cache cần thận trọng

AS có thể vừa phát hành token nhưng một replica khác chưa đồng bộ. Nếu RS cache `active:false` quá lâu, token hợp lệ mới phát hành có thể bị từ chối dài hơn cần thiết. Negative caching phải có policy riêng, TTL thấp, chống abuse và không tiết lộ raw token trong key/value. Đừng hiểu `active:false` là bằng chứng token đã từng tồn tại.

## 23. Anonymous không đồng nghĩa bỏ kiểm soát an ninh khác

`permitAll()` chỉ là **authorization decision tại một rule**. Nó không tắt mọi biện pháp bảo vệ:

| Kiểm soát | Vẫn quan trọng cho public endpoint? | Vì sao |
|---|---|---|
| **TLS** | Có | Bảo vệ request/response và tránh sửa đổi nội dung trên đường truyền |
| **Rate limiting** | Có | Anonymous endpoints dễ bị lạm dụng tải |
| **Input validation** | Có | Chống injection, malformed payload, parser DoS |
| **CORS** | Có nếu browser cross-origin | Kiểm soát quyền đọc response từ JavaScript origin |
| **CSRF** | Phụ thuộc cookie/ambient credential | Không tắt chỉ vì endpoint public |
| **Security headers** | Có | Giảm clickjacking/mime sniffing v.v. theo ứng dụng |
| **Cache policy** | Có | Tránh trộn response private với public |
| **Data minimization** | Có | Không trả subject/token metadata trên public API |
| **Abuse detection** | Có | Spam/scraping, credential stuffing khi có form public |
| **Safe logging** | Có | Không log Authorization header nếu client vô tình gửi |

**Một endpoint public có thể vẫn yêu cầu captcha, quota, throttling hoặc business rule.** `permitAll()` không có nghĩa vô hạn request hoặc bất kỳ payload nào cũng hợp lệ.

### 23.1. `csrf.disable()` và browser cookies

Nếu ứng dụng chỉ sử dụng **Bearer header do client code chủ động gắn** cho REST API và không dùng cookie/session làm authentication, có thể áp một chính sách CSRF khác ứng dụng web server-side. Nhưng nếu cùng host vẫn cho phép cookie session, **browser có thể tự gửi credential**, tạo threat model CSRF khác.

Không bật/tắt CSRF bằng cách nhìn xem route có `permitAll()` hay không. Phải xem **cookie, HTTP method, session, API side effects và tính năng browser**.

### 23.2. CORS không xác thực Bearer token

Một preflight `OPTIONS` có thể không mang Bearer token và vẫn cần được xử lý bởi CORS integration theo policy; không nên buộc preflight phải introspect opaque AT. Nhưng **CORS không thay `Authorization`/scope kiểm tra ở actual request**. Đừng mở rộng CORS thành `*` với credentials chỉ để “sửa anonymous 401”.

### 23.3. Public write endpoint phải được bảo vệ thêm

`POST /public/feedback` có thể `permitAll()` theo quyết định nghiệp vụ, nhưng vẫn cần input validation, rate limit, anti-spam, request body limits và có thể CSRF protection khi có cookie. Không dùng `permitAll()` làm lý do bỏ qua mọi lớp chống abuse.

## 24. Anonymous với DPoP/mTLS hoặc nhiều cơ chế authentication

**OAuth token presentation không chỉ có Bearer header**. Với DPoP (RFC 9449), client có thể gửi:

```http
GET /api/orders/123 HTTP/1.1
Host: api.example.test
Authorization: DPoP <access-token>
DPoP: <signed-proof>
```

Bearer resolver mặc định **không phải DPoP verifier**. Nếu hệ thống muốn chấp nhận DPoP-bound token, cần đúng implementation/filter/profile kiểm tra signature, `cnf.jkt`, `htm`, `htu`, `iat`, `jti`, `ath`/nonce theo chính sách. Nếu thiếu DPoP integration, một request DPoP không nên được dùng để giả lập Bearer và tự nhận authenticated.

Với **mTLS certificate-bound AT**, HTTP Authorization có thể vẫn dùng Bearer, nhưng RS cần kiểm tra client certificate/`cnf` binding, không chỉ introspection `active:true`. **Không hạ cấp sender constraint thành bearer thuần** khi proof/cert bị thiếu.

### 24.1. Nhiều auth mechanisms làm thay đổi định nghĩa “anonymous”

Một web app có thể dùng `oauth2Login`, HTTP Basic, session cookie và Resource Server cùng lúc. Trong trường hợp đó:

- Không có Bearer token **không đồng nghĩa không có authentication khác**.
- Session cookie hợp lệ có thể đã tạo `Authentication` trước `AnonymousAuthenticationFilter`.
- `AnonymousAuthenticationFilter` chỉ đặt token nếu context chưa có Authentication.
- Route `anonymous()` dành cho caller mà framework xác định là anonymous, không phải “không có Authorization header” một cách đơn giản.

**Cách đánh giá đúng:** xem **tất cả filters và chain matching** của request, không chỉ `BearerTokenAuthenticationFilter`.

## 25. Quan sát và logging anonymous request an toàn

Để phân biệt lỗi nhưng không lộ credential, log các sự kiện kỹ thuật có cấu trúc:

```json
{
  "request_id": "req-123",
  "route_template": "/public/catalog",
  "auth_scheme_present": "none",
  "authn_result": "anonymous",
  "authorization_result": "allow",
  "http_status": 200
}
```

Khi token inactive:

```json
{
  "request_id": "req-124",
  "route_template": "/api/orders/:id",
  "auth_scheme_present": "Bearer",
  "authn_result": "denied",
  "reason_code": "INVALID_ACCESS_TOKEN",
  "http_status": 401
}
```

**Không log raw `Authorization`, opaque AT, RT, client secret hoặc introspection request/response nguyên vẹn.** Raw token có thể xuất hiện trong error object/`cause`, HTTP client config, APM và exception logs. Dùng **allowlist fields**, request ID và metrics thay vì serialize cả request/`SecurityContext`.

### 25.1. Các chỉ số nên theo dõi

| Metric | Mục đích |
|---|---|
| `requests_without_bearer_total` | Lưu lượng không gửi Bearer |
| `anonymous_authorization_allowed_total` | Public requests được phép |
| `anonymous_authorization_denied_total` | Anonymous truy cập protected routes |
| `bearer_authentication_success_total` | Bearer token được xác minh |
| `bearer_authentication_failure_total` | Bearer credential sai/inactive |
| `bearer_present_on_public_route_total` | Client gửi token không cần thiết |
| `introspection_requests_total` | Theo dõi AS load |
| `introspection_failure_by_reason` | Phân biệt inactive vs timeout vs caller credential lỗi |
| `protected_401_total` | Theo dõi challenge không credential |
| `scope_403_total` | Token active thiếu quyền |
| `as_dependency_error_total` | AS outage/latency/TLS issues |
| `revocation_to_denial_seconds` | Độ trễ thu hồi khi có caching |

### 25.2. Metrics cần phân loại đúng

Nếu request không có Bearer token và được public route cho qua, **không tính là bearer authentication success**. Nếu Bearer token sai, **không tăng anonymous-success** chỉ vì cuối pipeline có một nhánh fallback. Nếu AS timeout, **không tăng invalid-token theo nguyên nhân chắc chắn** khi chưa có bằng chứng từ AS.

### 25.3. Không dùng IP/User-Agent để biến anonymous thành user

Anonymous request có thể đến từ browser, bot, mobile, NAT/VPN và các client khác. IP/User-Agent không phải bằng chứng xác thực identity; chúng có thể hữu ích cho rate limiting/abuse detection nhưng không thay OAuth token. Áp retention/privacy policy cho telemetry và tránh dùng IP như `sub`.

## 26. Spring Security 7 và WebFlux: những khác biệt nên biết

### 26.1. Spring Security 7 và Bearer authentication converter

API `BearerTokenAuthenticationFilter` có thay đổi theo dòng phát hành: một số phiên bản mới hỗ trợ constructor với `AuthenticationConverter` và đánh dấu `setBearerTokenResolver(...)` là deprecated theo hướng dùng converter. Vì vậy:

- Trên **Spring Security 6.x**, nhiều ví dụ dùng `DefaultBearerTokenResolver` và DSL `bearerTokenResolver(...)`.
- Trên **Spring Security 7.x**, cần đối chiếu **đúng API version** khi custom token source/converter.
- **Không copy code thay filter/converter** từ docs 6.5 rồi giả định vẫn y nguyên trong bản 7.x.
- Không custom parser chỉ để cho phép anonymous; mặc định filter đã bỏ qua request không có Bearer.

**Nguyên tắc bất biến:** absent credential không thể tạo Bearer Authentication; valid credential được xác minh; invalid credential không tự fallback thành anonymous.

### 26.2. WebFlux dùng reactive context

Trong Spring WebFlux:

| Servlet/MVC | WebFlux |
|---|---|
| `HttpSecurity`, `SecurityFilterChain` | `ServerHttpSecurity`, `SecurityWebFilterChain` |
| `BearerTokenAuthenticationFilter` | Authentication WebFilter/reactive bearer conversion |
| `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| `SecurityContextHolder` theo thread context | `ReactiveSecurityContextHolder` / Reactor context |
| `authorizeHttpRequests` | `authorizeExchange` |

Ví dụ reactive chain:

```java
@Bean
SecurityWebFilterChain webFilterChain(ServerHttpSecurity http) {
    return http
        .authorizeExchange(auth -> auth
            .pathMatchers("/public/**").permitAll()
            .pathMatchers("/api/**").authenticated()
            .anyExchange().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()))
        .build();
}
```

**Đây là một phần cấu hình, chưa phải class đầy đủ** (cần imports, `@Configuration`, reactive starter và AS properties). Trong WebFlux, không đọc `SecurityContextHolder` của Servlet như cách lấy user chính; dùng Reactor security context. Anonymous/authenticated semantics vẫn phải được kiểm thử trên **reactive filter chain** thực tế.

## 27. Runbook xử lý các lỗi liên quan anonymous request

### 27.1. Public endpoint bất ngờ trả 401

1. Xác minh **đúng route/method** và `SecurityFilterChain` đã match.
2. Kiểm tra **có Authorization header thực tế không** bằng tín hiệu an toàn (presence/scheme, không log token).
3. Nếu có Bearer, xác minh token active/expired/revoked từ AS qua test có kiểm soát.
4. Nếu không có Bearer, kiểm tra matcher `permitAll`, các filter khác, gateway và public controller.
5. Nếu mục đích là public thuần, sửa client bỏ Bearer header hoặc thiết kế public chain riêng đã review.
6. Không sửa bằng `anyRequest().permitAll()` hoặc swallow mọi authentication exception.

### 27.2. Private endpoint bất ngờ cho anonymous đi qua

1. Kiểm tra route `permitAll`/**matcher order** hoặc fallback chain bị thiếu.
2. Kiểm tra có `web.ignoring`/`securityMatcher` khiến request không đi qua chain bảo vệ.
3. Kiểm tra custom authorization có dùng `authentication != null` hoặc `isAuthenticated()` trên `AnonymousAuthenticationToken` không.
4. Kiểm tra có ai thêm `SCOPE_...` vào anonymous authorities không.
5. Chạy negative test **không Authorization** đến từng protected route và object.
6. Kiểm tra gateway/forwarded paths để tránh route canonicalization bypass.

### 27.3. API gây tải lớn lên Authorization Server

1. Phân tách traffic **không token** với traffic **có Bearer**.
2. Đo `OpaqueTokenIntrospector` invocations ở mỗi nhánh.
3. Kiểm tra client có gắn Bearer token lên public/health endpoints không cần thiết.
4. Kiểm tra custom filter có gọi AS ngay cả khi `resolve()==null` không.
5. Áp rate limit, timeout và bounded concurrency cho introspection; không fail-open.
6. Nếu thêm cache, đặt TTL không vượt `exp` và có revocation-to-denial policy.

### 27.4. 401/403 bị đổi loại sau cập nhật Spring

1. Kiểm tra dependency/BOM Boot/Spring Security đang dùng.
2. Kiểm tra `AuthenticationEntryPoint`, `AccessDeniedHandler`, Bearer resolver/converter.
3. Kiểm tra controller advice không chịu trách nhiệm ở filter-layer error.
4. Kiểm tra trust resolver hiểu `AnonymousAuthenticationToken` đúng.
5. Chạy regression tests cho missing Bearer, invalid Bearer, active missing scope, AS outage.

## 28. Ma trận kiểm thử bảo mật anonymous và Bearer filter

Mục tiêu kiểm thử không chỉ là “public 200”, mà phải chứng minh **không có Bearer thì không introspect**, **Bearer không hợp lệ không được hạ thành guest**, **anonymous không đi qua private route**, và **Bearer hợp lệ vẫn cần scope/audience/tenant authorization**.

| Test case | Đầu vào | Kỳ vọng |
|---|---|---|
| Public không header | `GET /public/catalog` | 200 khi controller thành công; **0 introspection calls** |
| Private không header | `GET /api/orders/123` | 401/challenge; **0 introspection calls** |
| Public có Bearer hợp lệ | `GET /public/catalog` + AT active | Authentication được thử trước `permitAll`; nếu cùng chain và không cache thì introspection |
| Public có Bearer revoked | `GET /public/catalog` + AT revoked | 401 khi cùng chain có Bearer filter; không anonymous fallback |
| Public có Bearer malformed | `Authorization: Bearer` hoặc sai định dạng | Từ chối phù hợp; không nuốt exception rồi coi guest |
| Public có `Basic` | Không cấu hình Basic authentication | Bearer filter không xử lý; policy/filter khác quyết định |
| Public có `DPoP` | Chưa có DPoP integration | Không tự coi là Bearer authenticated |
| Private Bearer inactive | AS `active:false` | 401; controller không chạy |
| Private Bearer active đủ scope | `active:true` + `orders:read` | Đi tiếp đến object/tenant check |
| Private Bearer active thiếu scope | `active:true` + `orders:write` gọi read-only route | 403 nếu thiếu `orders:read` |
| Scope substring | `orders:read-all` thay `orders:read` | Không match |
| Audience sai | `aud=payments-api` vào Orders | Từ chối theo audience policy |
| Client ID đúng nhưng audience sai | `client_id=orders-portal`, `aud=payments-api` | Từ chối, không suy aud từ client ID |
| Anonymous `isAuthenticated()` | `AnonymousAuthenticationToken` | Test chỉ ra true có thể xảy ra; `authenticated()` vẫn phải từ chối |
| Anonymous trust resolver | `isAnonymous(auth)` | `true` với anonymous |
| `anonymous()` endpoint không header | `GET /public/only-guests` | Có thể cho qua |
| `anonymous()` endpoint với active AT | Caller đã xác thực | Từ chối theo anonymous-only policy |
| `permitAll()` endpoint với active AT | Caller đã xác thực | Cho qua nếu không có filter/policy khác từ chối |
| `ROLE_ANONYMOUS` | Anonymous default authorities | Không được có `SCOPE_orders:read` |
| Custom anonymous identity | `principal="guest"` | Rule nhận dạng dựa trust resolver, không phụ thuộc literal name |
| Disable anonymous filter | Không credential | `SecurityContext` có thể rỗng; public policy vẫn cho phép |
| Controller `Authentication` param | Anonymous request | Có thể nhận null qua MVC servlet principal |
| Controller `@CurrentSecurityContext` | Anonymous request | Quan sát được anonymous token nếu filter bật |
| Controller `@AuthenticationPrincipal` OAuth type | Anonymous request | Không được dereference khi chưa kiểm tra type/null |
| Authorization header lặp | 2 giá trị/trình bày mơ hồ | Gateway/backend xử lý an toàn theo contract |
| Access token query | `GET /api?access_token=...` | Default resolver không dùng; phải ngăn token leakage qua URL |
| Access token form | `application/x-www-form-urlencoded` token | Default resolver không dùng |
| Public chain riêng | `/public/**` không bật Resource Server | Không introspect ngay cả khi header Bearer được gửi |
| Private chain | `/api/**` bật Resource Server | Token phải được xác minh |
| Fallback chain | Route ngoài public/api | Deny theo policy, không bypass filter chain |
| `web.ignoring` rộng | `/api/**` bị bỏ khỏi security chain | Security review phải phát hiện nguy cơ bypass |
| AS introspection HTTP 401 | RS credential sai | Không tuyên bố Bearer AT inactive |
| AS timeout/5xx | Không có cache verified còn hạn | Fail closed; status service error theo contract |
| AS `active:false` | Trạng thái token bị từ chối | Không tạo Authentication authenticated |
| AS `active:true`, sai `scope` | Authority không đủ | 403 sau auth |
| Invalid token + method public | `POST /public/feedback` + malformed Bearer | Không swallow filter error |
| Browser CORS preflight | `OPTIONS` không credential | CORS policy xử lý đúng; không yêu cầu opaque introspection |
| CSRF với session cookie | Cookie-based request thay Bearer-only | CSRF policy được thực thi, không bị disable vô ý |
| Rate limiting public | Nhiều anonymous requests | Có quota/anti-abuse, không overload AS |
| Logging public + token lỗi | Client vô tình gửi AT | Không log raw AT/Authorization |
| Logging anonymous | No token | Không gắn subject user giả hoặc nhạy cảm vào telemetry |
| Cache positive gần `exp` | AT còn 3 giây, TTL cấu hình 20s | Không cho cache vượt thời hạn token |
| Revoke trong cache TTL | AS đổi active sang false | Đo revocation-to-denial theo SLO |
| DPoP token thiếu proof | Token sender-bound | Không fallback Bearer thuần |
| mTLS token sai cert | Introspection active | Không bỏ qua cert binding |
| Async context | Controller tạo job sau public request | Không giữ context guest/secret ngoài vòng đời cần thiết |
| Spring Security upgrade | 6.x → 7.x | Resolver/converter/filter behavior và tests được review |

### 28.1. Tiêu chí thành công có thể kiểm chứng

```text
Anonymous public request:
  filterChainMatched = correct
  bearerTokenPresent = false
  introspectionCalls = 0
  authorizationDecision = permit
  publicResponseContainsPersonalData = false

Anonymous protected request:
  bearerTokenPresent = false
  introspectionCalls = 0
  authorizationDecision = challenge
  protectedControllerCalled = false

Invalid Bearer request:
  bearerTokenPresent = true
  authenticationDecision = deny
  anonymousFallback = false
  protectedControllerCalled = false

Valid Bearer request:
  bearerTokenPresent = true
  authenticationDecision = allow after verified introspection
  authorizationDecision = based on scope/aud/object policy
```

Đây là **test contract minh họa**, không phải format log RFC. Mọi giá trị có thể được ghi bằng event code và test assertions **không chứa raw Bearer token**.

## 29. Những hiểu lầm cần tránh

**“Anonymous request là token OAuth không có user.”** Sai. Anonymous ở Spring Security thường là request chưa được cơ chế authentication xác minh, không phải một loại access token do AS phát hành.

**“Không có Bearer token thì Bearer filter luôn trả 401.”** Sai. Filter thường không thử authentication, để authorization quyết định public/private route.

**“Không có Bearer token thì AS vẫn phải introspect giá trị rỗng.”** Sai. Không có credential để hỏi, không nên gọi AS.

**“`permitAll()` bỏ qua mọi filter.”** Sai. Nó bỏ yêu cầu authorization tại rule; Bearer authentication filter vẫn có thể chạy trước đó.

**“`permitAll()` nghĩa token sai vẫn được vào public route.”** Không mặc nhiên. Nếu client gửi Bearer sai trong chain có Resource Server filter, authentication có thể bị từ chối trước `permitAll`.

**“Token đã revoke thì có thể coi là guest.”** Không nên. Đó là credential bị AS từ chối, không phải absence-of-token.

**“AS timeout nghĩa user anonymous.”** Sai. Đây là lỗi không thể xác minh token đã được trình bày; không được fail-open.

**“`AnonymousAuthenticationToken.isAuthenticated()` là false.”** Không mặc nhiên. Cờ này thường true; trust resolver mới phân biệt anonymous.

**“`SecurityContextHolder.getContext().getAuthentication()!=null` chứng minh user đã login.”** Sai. Nó có thể là `AnonymousAuthenticationToken`.

**“`anonymous()` và `permitAll()` giống nhau.”** Sai. `anonymous()` thường loại authenticated callers, `permitAll()` không yêu cầu authorization.

**“`ROLE_ANONYMOUS` tương đương `SCOPE_public`.”** Sai. Role kỹ thuật Spring khác quyền OAuth do AS cấp.

**“`authenticated()` cũng cho anonymous qua vì `isAuthenticated=true`.”** Sai. Spring authorization dùng `AuthenticationTrustResolver` để nhận diện anonymous.

**“Lấy `Authentication authentication` ở MVC controller luôn thấy anonymous token.”** Không đúng. MVC có thể dùng servlet principal, trả null cho anonymous; muốn quan sát dùng `@CurrentSecurityContext`.

**“Tắt anonymous filter sẽ làm mọi API an toàn hơn.”** Không mặc nhiên. Private route đã được bảo vệ bằng authority/authenticated; tắt filter có thể phá logic audit/helper.

**“Với `Authorization: Basic`, Bearer filter sẽ introspect credential Basic.”** Không trong default Bearer mode. Basic nếu được hỗ trợ sẽ do filter riêng xử lý.

**“AT trong URL query mà Spring không chấp nhận thì không có rủi ro.”** Sai. URL có thể bị log/cache/referrer phát tán credential.

**“Muốn bỏ 401 trên public endpoint thì gọi `anyRequest().permitAll()`.”** Nguy hiểm. Điều đó có thể mở cả private API.

**“`web.ignoring("/public/**")` tương đương `permitAll`.”** Không. `web.ignoring` có thể bỏ qua toàn security filter chain, mất các kiểm soát chung.

**“Public chain riêng không cần fallback security.”** Sai. Route ngoài mọi matcher có nguy cơ không được bảo vệ nếu không có catch-all chain.

**“`401` và `403` là hai mã có thể dùng thay nhau.”** Sai. 401 thường là challenge authentication; 403 cho caller đã xác thực nhưng không đủ quyền (có ngoại lệ theo contract).

**“Một `@ControllerAdvice` luôn xử lý được lỗi Bearer token.”** Không chắc. Lỗi có thể kết thúc ngay ở filter layer trước controller.

**“CORS là OAuth authentication.”** Sai. CORS là chính sách browser cross-origin, không xác minh token.

**“Không có Bearer token nghĩa không có bất kỳ Authentication nào.”** Sai khi ứng dụng bật session, HTTP Basic hoặc auth mechanism khác.

**“MockMvc `opaqueToken()` chứng minh AS đã trả `active:true`.”** Sai. Helper tạo test Authentication, không gọi AS thật.

**“Một test public 200 đủ để xác nhận anonymous filter không gọi introspection.”** Không đủ; cần spy/counter hoặc mock AS quan sát network.

**“DPoP Authorization được Bearer resolver mặc định xác minh.”** Sai. Sender-constrained token cần đúng integration/proof validation.

**“Resource Server chỉ cần `active:true`, không cần audience/scope/object check.”** Sai. Token có hiệu lực chưa chắc được phép ở resource/method/tenant này.

## 30. Checklist khi thiết kế anonymous request

1. **Xác định policy public/private cho từng route và HTTP method**, không mở toàn API vì muốn hỗ trợ khách.
2. **Hiểu đúng Bearer filter:** không token → không Bearer authentication; token present → phải xác minh.
3. **Giữ riêng case missing credential và invalid credential** trong API contract/telemetry.
4. **Sử dụng `permitAll()` cho public route dành cho cả guest và authenticated caller**.
5. **Chỉ dùng `anonymous()` khi thật sự muốn giới hạn anonymous-only**.
6. **Dùng `authenticated()`/scope authorization cho protected routes**, không chỉ kiểm tra Authentication non-null.
7. **Không dùng `isAuthenticated()` làm kiểm tra thủ công duy nhất**, vì anonymous token có thể trả true.
8. **Sử dụng `AuthenticationTrustResolver` khi cần phân biệt trạng thái ở Java service**.
9. **Không cấp `SCOPE_...` cho anonymous authorities** để bypass token validation.
10. **Không introspect token rỗng** hoặc gọi AS trên mọi public request không credential.
11. **Không silent fallback invalid Bearer → guest** trừ khi có contract/risk review cực kỳ rõ, và không bao giờ cho qua protected data.
12. **Đảm bảo `OpaqueTokenIntrospector` chỉ trả principal sau xác minh đáng tin**, không tạo principal giả khi timeout.
13. **Cấu hình đúng AS introspection URI, RS credentials và TLS**, giữ secret khỏi logs.
14. **Audience/scope/expiration/grant state được kiểm tra theo contract**, không chỉ `active:true`.
15. **Object/tenant authorization độc lập với authentication status**.
16. **Không dùng token query/form transport khi không cần**; tránh token leakage qua URL.
17. **Kiểm soát duplicate/malformed Authorization headers** trên gateway và container.
18. **Khi nhiều SecurityFilterChain, dùng `securityMatcher`/`@Order` rõ ràng và fallback deny-all**.
19. **Không dùng `web.ignoring()` rộng** để chữa lỗi public Bearer; ưu tiên chain/permitAll có filter cần thiết.
20. **Nếu public endpoint không cần token, sửa client bỏ Authorization** thay vì sửa RS cho phép token sai.
21. **Nếu endpoint vừa public vừa personalized, tách hợp đồng/routing và cache policy**, tránh trộn dữ liệu người dùng.
22. **Giữ CORS/CSRF/security headers đúng threat model**, không suy từ `permitAll`.
23. **Áp rate limiting và chống abuse cho anonymous traffic**, dù không introspect.
24. **Không log `Authorization` hoặc introspection request body**, kiểm tra cả APM/error handlers.
25. **Test thiếu header tới public/private** và đo số introspection calls bằng spy/stub.
26. **Test Bearer inactive trên public route** để khẳng định không fallback thành anonymous.
27. **Test Bearer active thiếu scope, sai audience và không có quyền object**, tránh “authentication = toàn quyền”.
28. **Test HTTP AS stub** để chứng minh thực tế có/không gọi RFC 7662 introspection.
29. **Kiểm tra status/`WWW-Authenticate`** ở filter layer: 401 vs 403 và error handling outage.
30. **Kiểm tra WebFlux/Spring Security 7 riêng** nếu dự án sử dụng reactive stack hoặc API resolver/converter mới.

## 31. Kết luận

**Anonymous request trong Spring Security Resource Server** là một nhánh xử lý **không có Bearer credential được xác minh**, không phải một opaque token đặc biệt. `BearerTokenAuthenticationFilter` chỉ cố xác thực khi tìm thấy Bearer token; khi không có token, filter đi tiếp và `AnonymousAuthenticationFilter` có thể gán `AnonymousAuthenticationToken` để `AuthorizationFilter` đánh giá route. **`permitAll()`** có thể cho anonymous caller truy cập công khai; **`authenticated()`/`hasAuthority(...)`** ngăn anonymous chạm private API nhờ semantics của `AuthenticationTrustResolver`.

Phân biệt **không có token**, **token đã bị từ chối** và **token active nhưng thiếu quyền** là trụ cột của thiết kế: không gửi token → có thể anonymous; gửi token sai → authentication error, không tự hạ thành guest; token hợp lệ → vẫn cần **scope, audience, tenant và quyền object**. Với opaque AT, chỉ request có Bearer token cần xác minh mới nên kích hoạt **RFC 7662 introspection**; khi AS gặp lỗi, không được chấp nhận token hay chuyển tiếp vào private data theo kiểu fail-open. Dùng security chains rõ ràng, log an toàn và kiểm thử MockMvc + AS stub để bảo đảm từng nhánh được thực thi đúng trước khi đưa vào production.

**Tài liệu tham khảo chính thức:**

- [Spring Security 6.5 — Anonymous Authentication](https://docs.spring.io/spring-security/reference/6.5/servlet/authentication/anonymous.html).
- [Spring Security 7.0 — Anonymous Authentication](https://docs.spring.io/spring-security/reference/7.0/servlet/authentication/anonymous.html).
- [Spring Security 6.5 — Authorize HttpServletRequests](https://docs.spring.io/spring-security/reference/6.5/servlet/authorization/authorize-http-requests.html).
- [Spring Security 6.5 — OAuth 2.0 Resource Server Bearer Tokens](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/bearer-tokens.html).
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html).
- [Spring Security 6.5 — DefaultBearerTokenResolver API](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/oauth2/server/resource/web/DefaultBearerTokenResolver.html).
- [Spring Security — Authentication Architecture](https://docs.spring.io/spring-security/reference/6.5/servlet/authentication/architecture.html).
- [Spring Security — MockMvc Security Test API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/web/servlet/request/SecurityMockMvcRequestPostProcessors.html).
- **RFC 6750** (The OAuth 2.0 Authorization Framework: Bearer Token Usage); **RFC 7662** (OAuth 2.0 Token Introspection); **RFC 6749** (OAuth 2.0 Authorization Framework); **RFC 7009** (Token Revocation); **RFC 9449** (DPoP); **RFC 9700** (OAuth 2.0 Security Best Current Practice).
