# Token thiếu trong Bearer token filter: xử lý request không có credential ở Spring Security

**“Token thiếu”** (*missing Bearer token*) là tình huống một HTTP request đi đến **Resource Server** nhưng **không mang access token theo cách mà Bearer token filter được cấu hình để nhận**. Trong Spring Security servlet, **`BearerTokenAuthenticationFilter`** trích xuất token từ request (thường qua `DefaultBearerTokenResolver`). Nếu không có token, filter **tiếp tục filter chain** mà **không tạo Bearer authentication từ request ấy**; việc request được phép đi tiếp hay bị trả **401** do **các filter, `SecurityFilterChain` và authorization policy phía sau** quyết định.

Điểm này rất quan trọng với **opaque access token trong OAuth 2.0**. Token chỉ có thể được gửi đến **Authorization Server (AS)** qua endpoint **introspection RFC 7662** nếu Resource Server (RS) thực sự nhận được một giá trị token để kiểm tra. Khi token **thiếu**, không có token nào để introspect; **không thể** kết luận “token hết hạn” hay “đã bị thu hồi”. Khi token **có nhưng không hợp lệ**, RS phải kiểm tra đúng nguồn tin cậy, scope, audience, thời hạn, revocation và domain ACL trước khi cấp quyền.

Bài **“Token thiếu”**, thuộc chương **Bearer token filter** của module **`SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`**, hướng dẫn luồng filter, Bearer challenge theo RFC 6750, cấu hình Spring Boot, mã trạng thái, trường hợp public endpoint/CORS/proxy, ranh giới bảo mật, khả năng chịu lỗi, kiểm thử và xử lý sự cố thực tế.

> **Quy tắc cốt lõi:** **Không có Bearer token không đồng nghĩa token không hợp lệ.** Với endpoint yêu cầu Bearer authentication, request thiếu token thường dẫn tới **401 Unauthorized và `WWW-Authenticate: Bearer`** sau khi authorization layer từ chối; **không cần gọi introspection**. Với endpoint `permitAll()`, request có thể được xử lý công khai. **Đừng tự tạo anonymous principal có quyền nghiệp vụ hoặc cấp `SCOPE_...` khi token không tồn tại.**

## 1. Mục tiêu của bài học

Sau bài, người học có thể:

1. Giải thích chính xác `BearerTokenAuthenticationFilter` làm gì khi `BearerTokenResolver` không tìm thấy token.
2. Phân biệt **missing**, **malformed**, **invalid**, **expired**, **revoked**, **insufficient scope** và **AS unavailable**.
3. Hiểu vì sao một request không có token có thể nhận **200** ở route public, **401** ở route protected hoặc kết quả khác ở ứng dụng dùng nhiều authentication mechanisms.
4. Sử dụng `SecurityFilterChain` để yêu cầu Bearer authentication theo đường dẫn/HTTP method.
5. Hiểu `AnonymousAuthenticationFilter`, `ExceptionTranslationFilter`, `AuthenticationEntryPoint` và authorization rule liên quan.
6. Áp dụng đúng `WWW-Authenticate` và tránh tự gắn `invalid_token` khi chưa có token.
7. Phát hiện trường hợp reverse proxy/gateway/client làm mất `Authorization` header.
8. Chặn custom resolver/filter vô tình coi thiếu token là quyền được cấp.
9. Viết unit/integration tests chứng minh **không gọi introspection**, **không có side effect** khi thiếu token.
10. Tách xử lý token thiếu khỏi caching, revocation, expiry, audience, scope và AS outage.

## 2. Bối cảnh: Bearer token được gửi như thế nào?

Một request có token:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.com
Authorization: Bearer <opaque-access-token>
Accept: application/json
```

Một request thiếu token:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.com
Accept: application/json
```

Dấu `<opaque-access-token>` là placeholder, không phải credential thật. Opaque access token thường là chuỗi không tự mô tả; RS hỏi AS qua introspection nếu request mang token.

**RFC 6750** quy định cách sử dụng Bearer token và phản hồi khi protected resource thiếu credential. **RFC 7662** quy định cách AS trả trạng thái token khi RS thực sự có token để introspect. Cả hai **không** yêu cầu gửi một “chuỗi token rỗng” tới AS để đoán nguyên nhân.

### Hai lớp khác nhau

| Lớp | Câu hỏi |
|---|---|
| Token extraction ở RS | Request có credential Bearer theo transport được cấu hình không? |
| Token introspection ở AS | Giá trị token nhận được còn active và hợp lệ theo context không? |

**Thiếu token là vấn đề ở bước extraction/authentication đầu vào**, không phải kết quả introspection `active:false`.

## 3. Trường hợp nào được coi là “token thiếu”?

Trong cấu hình mặc định của Resource Server servlet, Spring thường đọc `Authorization` header. Một số tình huống:

| Request | Điều mà resolver thường quan sát | Phân loại cần chú ý |
|---|---|---|
| Không có `Authorization` | Không có Bearer header | **Missing** |
| `Authorization: Basic ...` | Không phải Bearer ở resolver mặc định | **Không có Bearer**; cơ chế Basic khác có thể xử lý |
| Token chỉ ở query `?access_token=...` | Query transport tắt mặc định | **Không có Bearer đối với resolver mặc định** |
| Token chỉ ở `access_token` form body | Form transport tắt mặc định | **Không có Bearer đối với resolver mặc định** |
| `Authorization: Bearer xyz` | Có token candidate | Đi vào xác minh; kết quả chưa biết |
| `Authorization: Bearer` hoặc `Bearer ` rỗng | Có ý định dùng Bearer nhưng cú pháp sai | **Malformed/invalid request**, không gộp với header vắng |
| `Authorization: Bearer xyz` và body cũng chứa token | Có nhiều nguồn credential | Có thể `invalid_request`/reject theo resolver/profile |
| Header `Authorization` bị gateway xóa | RS không nhìn thấy Bearer | **Missing ở RS**, dù client tin đã gửi |

**Quan trọng:** Phân loại “missing” ở RS là quan sát từ **HTTP request thực tế sau gateway/proxy**, không phải ý định của client. Cấu hình custom `BearerTokenResolver` có thể thay transport; cần xét **đúng resolver và Spring Security version** đang chạy.

## 4. `BearerTokenAuthenticationFilter` nằm ở đâu?

Ở Servlet stack:

```mermaid
flowchart TD
    C["Client HTTP request"] --> P["DelegatingFilterProxy / FilterChainProxy"]
    P --> F["SecurityFilterChain đã match"]
    F --> R{"BearerTokenAuthenticationFilter: có Bearer token?"}
    R -- "Có" --> A["AuthenticationManager / OpaqueTokenAuthenticationProvider"]
    A --> I["AS introspection: active + metadata"]
    I --> V{"Validation thành công?"}
    V -- "Không" --> E1["Authentication failure / Bearer entry point"]
    V -- "Có" --> CONT["SecurityContext có Bearer Authentication"]
    R -- "Không" --> CONT2["Filter tiếp tục, không tạo Bearer Authentication"]
    CONT --> Z["AuthorizationFilter và các filter còn lại"]
    CONT2 --> Z
    Z --> Q{"Route có đòi xác thực và quyền?"}
    Q -- "Có, chưa đạt" --> E2["ExceptionTranslationFilter → AuthenticationEntryPoint / Deny"]
    Q -- "Đạt hoặc permitAll" --> H["Controller/handler"]
```

**Sơ đồ trình bày luồng ý nghĩa, không phải source code chính xác của mọi phiên bản Spring Security.** Những filter khác như `SecurityContextHolderFilter`, `AnonymousAuthenticationFilter`, CORS, CSRF, exception translation và các cơ chế authentication bổ sung có thể tham gia.

### Vai trò từng lớp

| Thành phần | Chức năng |
|---|---|
| `FilterChainProxy` | Chọn `SecurityFilterChain` đầu tiên khớp request |
| `BearerTokenAuthenticationFilter` | Tìm Bearer token; nếu có thì yêu cầu authentication |
| `BearerTokenResolver` | Quyết định token đến từ header, form hay query theo cấu hình |
| `AuthenticationManager` | Gọi provider phù hợp để xác thực |
| `OpaqueTokenAuthenticationProvider` | Dùng `OpaqueTokenIntrospector` cho opaque token |
| `OpaqueTokenIntrospector` | Gọi AS để xác minh token, cung cấp principal và scope metadata |
| `AnonymousAuthenticationFilter` | Có thể đặt anonymous authentication khi chưa có authentication |
| `AuthorizationFilter` | Áp các quy tắc truy cập đã cấu hình |
| `ExceptionTranslationFilter` | Chuyển một số lỗi authn/authz sang entry point hoặc access denied |
| `BearerTokenAuthenticationEntryPoint` | Trả Bearer challenge khi phải xác thực |
| `BearerTokenAccessDeniedHandler` | Trình bày lỗi thiếu quyền cho caller đã được xác thực |

**`BearerTokenAuthenticationFilter` không phải nơi luôn quyết định endpoint có public hay protected.** Nó thường xử lý **sự hiện diện và xác minh token**.

## 5. Đường đi chuẩn: token thực sự không tồn tại

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant B as BearerTokenAuthenticationFilter
    participant R as BearerTokenResolver
    participant X as AnonymousAuthenticationFilter
    participant Z as AuthorizationFilter
    participant E as ExceptionTranslationFilter / EntryPoint
    participant A as AS introspection
    C->>B: GET /api/orders/42 (không Authorization)
    B->>R: resolve(request)
    R-->>B: null (không token)
    B->>X: doFilter tiếp tục
    X->>X: Có thể đặt AnonymousAuthenticationToken
    X->>Z: Áp rule /api/orders/**
    Z-->>E: Không có authenticated principal đủ quyền
    E-->>C: 401 + WWW-Authenticate: Bearer
    Note over B,A: Không có introspection call vì không có token
```

### Điều kiện của sơ đồ

- Endpoint yêu cầu Bearer authentication hoặc một authentication hợp lệ khác.
- Chưa có authentication tin cậy nào từ session/form/Basic/mTLS.
- Spring Security chain phù hợp đã được chọn và có Bearer entry point.
- CORS/preflight hay một filter đứng trước không trả response trước.

**Nếu thiếu một trong các điều kiện trên, kết quả có thể khác.** Ví dụ route `permitAll()` có thể cho request đi tới handler. Nếu app hỗ trợ session authentication và đã có session hợp lệ, thiếu Bearer token chưa chắc khiến request bị từ chối.

### Bất biến an toàn

- Không tạo `BearerTokenAuthenticationToken` với token `null` hoặc `""` rồi introspect.
- Không giả `active:true` khi không có input.
- Không tự thêm `GrantedAuthority("SCOPE_orders:read")`.
- Không gọi AS introspection chỉ để tìm nguyên nhân token vắng.
- Không chạy business side effects trước authorization.
- Không xuất thông tin PII/token trong response lỗi.

## 6. Ba trạng thái không được đánh đồng

**Trường hợp A: token thiếu**

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.com
```

Có thể dẫn tới:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
```

**Trường hợp B: token có nhưng AS xác nhận không active**

```http
GET /api/orders/42 HTTP/1.1
Authorization: Bearer <invalid-opaque-token>
```

Có thể dẫn tới:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
```

**Trường hợp C: token valid nhưng không có scope yêu cầu**

```http
GET /api/orders/42 HTTP/1.1
Authorization: Bearer <valid-token-without-read-scope>
```

Có thể dẫn tới:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope"
```

Đây là các ví dụ mô tả phản hồi **theo mô hình OAuth Bearer**; headers, error detail và HTTP status cụ thể còn tùy handlers/policy/framework version.

### Tại sao phân biệt?

| Sự kiện | Có token để gửi AS không? | Có thể kết luận gì? |
|---|---|---|
| **Missing** | Không | Không có credential Bearer ở transport đã chọn |
| **Malformed** | Có ý định Bearer nhưng không parse đúng | Request không hợp lệ; chưa chắc có token để introspect |
| **Invalid/inactive** | Có | AS/validator kết luận token không hợp lệ trong context |
| **Insufficient scope** | Có | Caller được xác thực nhưng thiếu authority cho thao tác |
| **Introspection timeout** | Có | Trạng thái token **unknown**, không suy expired/revoked |

**Không dùng `error="invalid_token"` cho missing chỉ vì cả hai có thể có HTTP 401.**

## 7. RFC 6750: `WWW-Authenticate` khi không có token

Với protected resource thiếu credential, **RFC 6750 mục 3** yêu cầu phản hồi Bearer challenge qua `WWW-Authenticate`. Ví dụ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
```

- `Bearer` là scheme.
- `realm` giúp client hiểu vùng bảo vệ; dùng giá trị do server quản lý.
- Không nhất thiết phải thêm `error`.
- Nếu không có thông tin xác thực, RFC 6750 khuyên **không kèm error code hoặc error description** không cần thiết.
- Không trả “token expired” khi chưa nhận được token.

### Với request đã thử gửi token nhưng thất bại

```http
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
```

Với request đã xác thực nhưng scope thiếu:

```http
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope"
```

**Không phản chiếu raw token, issuer secrets, thông tin introspection đầy đủ hoặc chi tiết nội bộ trong `error_description`**. Một thông báo như `"Token <raw> is missing"` vừa sai ngữ nghĩa vừa gây rò credential.

## 8. `AnonymousAuthenticationFilter`: có object không có nghĩa đã đăng nhập

Sau khi Bearer filter bỏ qua một request không có token, Spring có thể đặt một **`AnonymousAuthenticationToken`** trong `SecurityContext`. Điều này giúp phần mềm có một principal đại diện khách vãng lai và hỗ trợ rule `anonymous()`.

### Điểm dễ nhầm

```java
Authentication a =
    SecurityContextHolder.getContext().getAuthentication();

if (a != null) {
    // KHÔNG được kết luận caller là user đã đăng nhập.
}
```

Ngay cả `AnonymousAuthenticationToken.isAuthenticated()` có thể có giá trị truthy theo semantics của object; việc kiểm tra **anonymous vs authenticated** cần dùng **Spring Security trust resolver và authorization rules** thay vì xem object khác `null` là hợp lệ.

### Cách đúng

Ở HTTP config:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/public/**").permitAll()
    .requestMatchers("/api/**").authenticated()
    .anyRequest().denyAll()
)
```

`authenticated()` ở đây áp semantics framework, **không tự coi anonymous principal là user thật**.

**Đừng tạo custom handler:**

```java
// KHÔNG AN TOÀN:
if (SecurityContextHolder.getContext().getAuthentication() != null) {
    return allOrders(); // anonymous token cũng có thể khác null!
}
```

## 9. `ExceptionTranslationFilter` và nguyên nhân 401 xuất hiện

Khi request không có token:

1. Bearer filter không tạo Bearer authentication, tiếp tục chain.
2. `AnonymousAuthenticationFilter` có thể đặt anonymous context.
3. `AuthorizationFilter` kiểm tra request có đáp ứng `authenticated()`/`hasAuthority(...)` không.
4. Với anonymous/unauthenticated caller, authorization thất bại.
5. `ExceptionTranslationFilter` sử dụng trust resolver/context để gọi **`AuthenticationEntryPoint`** cho việc bắt đầu authentication, thường dẫn tới **401** trong Bearer-only API.

**Đây là nguyên nhân 401 thường xuất hiện “sau filter”**, thay vì `BearerTokenAuthenticationFilter` tự trả response mỗi khi resolver thấy `null`.

### Trường hợp `AccessDeniedHandler`

Nếu caller **đã xác thực hợp lệ** nhưng **thiếu authority**, access-denied path thường dẫn tới **403**. Việc chỉ nhìn HTTP status 403 rồi suy “token thiếu” là sai.

### Không tự chặn 401 ở controller

Nếu controller nhận request chưa xác thực và tự trả 401 bằng code nghiệp vụ, nhiều khả năng **route/filter configuration chưa bảo vệ đúng**; cần xác minh `SecurityFilterChain` trước khi đưa validation sang controller.

## 10. Cấu hình Spring Boot Resource Server với opaque introspection

Ví dụ properties:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-rs
          client-secret: ${RS_INTROSPECTION_CLIENT_SECRET}
```

Spring Boot có thể tự cấu hình Resource Server nếu dependency/classpath phù hợp. Nhưng properties chỉ nói **RS hỏi AS ở đâu và bằng credential nào**, không định nghĩa đầy đủ quyền cho mỗi endpoint.

### Bean `SecurityFilterChain` mẫu

```java
import static org.springframework.http.HttpMethod.GET;
import static org.springframework.http.HttpMethod.POST;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
public class OrdersSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(GET, "/public/catalog/**").permitAll()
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

**Đọc kỹ:**

- `GET /api/orders/42` không token → không thỏa authority → thường **401**.
- `GET /public/catalog/items` không token → `permitAll()` → có thể **200** nếu handler hợp lệ.
- Token active nhưng chỉ có `orders:write` vào GET Orders → thường **403** vì thiếu `SCOPE_orders:read`.
- Một token active có đúng scope **vẫn phải check audience, issuer và quyền trên Order 42** theo policy; snippet chỉ xử lý HTTP scope.
- Các HTTP methods khác như PUT/PATCH/DELETE chưa được cấp quyền và rơi vào `denyAll()`.
- Không có `permitAll()` cho toàn bộ `/api/**`.

**Cảnh báo:** Đây là một chain minh họa, không có đầy đủ CORS/CSRF/actuator/session policies. Nếu app nhận browser cookies/CSRF-sensitive actions, không được tắt CSRF chỉ vì tên gọi Resource Server.

## 11. `permitAll()` không đồng nghĩa “bỏ mọi security filters”

`permitAll()` nói rằng **authorization layer cho phép truy cập không cần authentication** đối với route đó. Nó không nhất thiết làm Bearer filter biến mất.

### Hai tình huống

**Public route không có token:**

```http
GET /public/catalog/items HTTP/1.1
Host: orders.example.com
```

→ Resolver không có Bearer; filter tiếp tục; authorization `permitAll()`; handler có thể trả 200.

**Public route có token Bearer không hợp lệ:**

```http
GET /public/catalog/items HTTP/1.1
Host: orders.example.com
Authorization: Bearer <bad-token>
```

→ Bearer filter có thể **thử xác thực token**, rồi trả lỗi authentication **trước khi** authorization `permitAll()` được xét. Vì vậy không nên hứa “permitAll luôn 200 bất kể header”.

### Khi cần public endpoint hoàn toàn độc lập

Có thể thiết kế **SecurityFilterChain riêng** có security policy cho routes công khai, nhưng phải đánh giá **CORS, CSRF, session, headers, monitoring và fallback**; không dùng `web.ignoring()` tùy tiện để giải quyết lỗi token thiếu.

## 12. `authenticated()` khác `hasAuthority("SCOPE_...")`

```java
.anyRequest().authenticated()
```

Chỉ yêu cầu **có authentication hợp lệ**. Nếu hệ thống có nhiều loại token/grant hoặc có những endpoints cần quyền khác nhau, như Orders read/write, thì chưa đủ.

```java
.requestMatchers(GET, "/api/orders/**")
    .hasAuthority("SCOPE_orders:read")
.requestMatchers(POST, "/api/orders/**")
    .hasAuthority("SCOPE_orders:write")
```

Đây là **coarse-grained authorization**. Khi token thiếu, cả hai loại rule thường dẫn đến 401 nếu chưa có authentication khác. Khi có token hợp lệ, rule phân quyền scope có thể chặn với 403.

### Vấn đề multi-authentication

Nếu cùng chain bật `httpBasic`, form login hoặc session authentication, `authenticated()` có thể được đáp ứng **mà không có Bearer token**, ví dụ một session đã đăng nhập. Muốn API **chỉ chấp nhận Bearer**, cần thiết kế chain riêng đúng security scheme và test loại authentication được phép, không mặc nhiên suy từ `authenticated()`.

## 13. Không gửi `""` tới introspection khi token thiếu

Với request:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.com
```

**Không có token string hợp lệ**, vì vậy thông thường **không có POST `/introspect`**.

### Anti-pattern

```java
String token = request.getHeader("Authorization");
if (token == null) {
    token = "";
}
OAuth2AuthenticatedPrincipal principal = introspector.introspect(token);
```

Hậu quả:

- Gây network calls vô ích và tăng tải AS.
- Có thể tạo token-oracle/DoS path từ những request không có token.
- Đánh đồng thiếu với `active:false`.
- Che lỗi gateway/client mất header.
- Dễ sinh lỗi nếu custom introspector giả định chuỗi rỗng là token test/anonymous.
- Có thể bị lạm dụng bằng cách flood request không Authorization để kích hoạt introspection.

**Hãy để Spring `BearerTokenResolver`/filter xử lý extraction**, và để authorization rules từ chối protected endpoint nếu thiếu authentication.

## 14. Không đoán `expired` hoặc `revoked` khi chưa có token

Báo lỗi sai kiểu:

```json
{"error":"token_expired","message":"Your access token has expired"}
```

khi request **không gửi token** có thể làm client:

- Gọi refresh token flow dù chỉ bị mất header ở proxy.
- Logout vô cớ.
- Retry đăng nhập không cần thiết.
- Che một regression của API gateway.
- Gửi nhiều request đến AS khiến áp lực tăng.

**Đúng hơn** là mô tả yêu cầu xác thực một cách trung tính:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Type: application/json

{"error":"unauthorized","message":"Bearer credentials required"}
```

Đây là response body **tùy biến minh họa**, không phải body bắt buộc của RFC 6750 hay Spring Security mặc định. HTTP challenge là tín hiệu chuẩn quan trọng.

### Khi nào ghi "expired"?

Chỉ khi có bằng chứng đáng tin cậy từ AS/validation và chính sách công bố lỗi cho caller cho phép tiết lộ nguyên nhân. `active:false` theo RFC 7662 **không tự phân biệt expired/revoked/nonexistent**.

## 15. `DefaultBearerTokenResolver` và nguồn token mặc định

Spring Security cung cấp `DefaultBearerTokenResolver` (Servlet). API quan trọng:

```java
DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();

// Các lựa chọn sau TẮT theo mặc định.
resolver.setAllowFormEncodedBodyParameter(false);
resolver.setAllowUriQueryParameter(false);

// Header mặc định là Authorization.
```

**Nguồn chuẩn:** `Authorization: Bearer ...`.

**Nguồn bị tắt mặc định:** `access_token` ở query hoặc form-urlencoded body. RFC 6750 liệt kê các phương án truyền, nhưng token ở URL query **không được khuyến nghị** vì có thể vào logs, browser history, Referer và cache.

### Vì sao chỉ ở query có thể bị coi là missing?

```http
GET /api/orders/42?access_token=<sensitive-token> HTTP/1.1
Host: orders.example.com
```

Vì resolver mặc định không bật URI query transport, `resolve(request)` không tìm thấy Bearer theo cách nó được cấu hình. Protected route sẽ bị từ chối như chưa có credential phù hợp.

**Đừng bật query transport chỉ để “sửa 401”** nếu ứng dụng có thể gửi Authorization header. Sửa client/gateway theo transport chuẩn trước.

## 16. Cấu hình custom Bearer resolver: rủi ro và ví dụ

Spring Security hỗ trợ thay Bearer token resolution, ví dụ cho một header từ **trusted proxy** trong kiến trúc đặc biệt:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;

@Bean
BearerTokenResolver bearerTokenResolver() {
    DefaultBearerTokenResolver resolver =
        new DefaultBearerTokenResolver();
    resolver.setBearerTokenHeaderName(HttpHeaders.PROXY_AUTHORIZATION);
    return resolver;
}
```

Cần wire resolver vào Resource Server DSL theo đúng version/configuration nếu không auto-wiring như mong muốn:

```java
http.oauth2ResourceServer(oauth2 ->
    oauth2.bearerTokenResolver(bearerTokenResolver)
         .opaqueToken(Customizer.withDefaults())
);
```

**Ví dụ wiring giả định biến `bearerTokenResolver` đã được inject**; production nên inject bean qua `@Bean SecurityFilterChain` method parameters, không gọi bừa một factory method.

### Trust boundary

Chỉ dùng custom header nếu:

- Gateway **xóa header untrusted từ Internet** trước khi set giá trị đã qua kiểm soát.
- Kênh gateway→RS được xác thực/ bảo vệ, không ai khác tự gửi header.
- Hợp đồng nêu rõ ai được phép đưa token vào header.
- Không mở đồng thời nhiều transport thiếu kiểm soát gây ambiguity.
- Header không bị log hoặc chuyển tiếp sai service.

**Không làm:** `request.getHeader("X-User-Token")` rồi cấp `ROLE_ADMIN` dựa trên sự hiện diện của header. **Header chưa được xác minh không phải bằng chứng người gửi đã xác thực.**

## 17. Token “thiếu” do gateway hoặc reverse proxy

Client có thể gửi đúng:

```http
Authorization: Bearer <opaque-token>
```

nhưng khi request tới RS, header không còn do:

- Proxy/ingress xóa `Authorization` theo default hoặc security policy.
- CDN/Gateway thiết lập sai rule forward headers.
- API gateway tiêu thụ bearer token để authenticate nhưng **không forward token** tới downstream cần introspection.
- Ingress chuyển token thành header khác mà RS resolver chưa cấu hình.
- Route rewrite đi tới một service/port khác.
- Sidecar/mesh policy lọc headers.
- Client gửi qua redirect đến origin khác và HTTP library không forward Authorization.
- Browser CORS preflight hoặc frontend auth interceptor không gắn token vào request thực.

### Cách chẩn đoán mà không làm rò token

Đo **presence**, không log giá trị:

```json
{
  "event": "http.auth_header.observed",
  "service": "orders-rs",
  "route": "/api/orders/{id}",
  "authorization_header_present": false,
  "request_id": "req-80e1"
}
```

Tại gateway, có thể so request ID và một boolean `bearer_present` đã được định nghĩa/normalize an toàn. **Không ghi raw Authorization headers hoặc toàn bộ URL** vào APM/ticket.

**Nếu gateway đã xác thực và cấp identity assertions**, RS cần một **trust contract khác** để tiếp nhận assertion; không mặc nhiên bỏ tất cả xác thực chỉ vì gateway nói “đã check”.

## 18. Client-side: tại sao request thiếu token dù đã đăng nhập?

Một frontend có thể lưu phiên đăng nhập thành công nhưng không gắn access token đúng lúc:

1. Access token được cấp nhưng HTTP interceptor chưa được đăng ký.
2. Request chạy trước khi SDK hoàn tất token acquisition.
3. Token lưu trong module/state khác (race condition).
4. CORS request cross-origin không được client cấu hình Authorization header.
5. BFF giữ token server-side; browser **không có quyền cầm token**, phải gọi BFF đúng origin.
6. Một HTTP client mới được tạo không chia sẻ auth interceptor.
7. Redirect làm mất Authorization khi host/origin thay đổi.
8. Outbound HTTP client của service A→service B không propagate token (hoặc không xin token dành cho B).

### Ví dụ client gửi đúng header

```javascript
async function readOrder(orderId, accessToken) {
  if (typeof accessToken !== "string" || accessToken.length === 0) {
    throw new Error("Access token is unavailable for this call");
  }

  return fetch("/api/orders/" + encodeURIComponent(orderId), {
    method: "GET",
    headers: {
      Authorization: "Bearer " + accessToken,
      Accept: "application/json"
    }
  });
}
```

Mã này **chỉ minh họa transport**, chưa có token acquisition, refresh, security storage và error handling; không log `accessToken` và không đưa token vào URL query.

**Nếu sử dụng BFF:** Browser có thể gửi session cookie đến BFF, rồi BFF dùng access token phía server gọi RS. **Không buộc browser xuất raw token** chỉ để làm RS hết 401 nếu kiến trúc chủ đích không đưa token ra browser.

## 19. Public route, optional authentication và “thiếu token”

Có API công khai nhưng trả dữ liệu cá nhân hóa nếu có token:

- `GET /catalog`: guest xem catalogue.
- `GET /catalog` có token active: có thể xem giá/ưu đãi theo tài khoản.
- `GET /catalog` có token không hợp lệ: có thể nhận 401 ngay tại Bearer filter.

**Không nên đoán rằng cấu hình `permitAll()` làm authentication optional theo mọi nghĩa**. Nếu app cần “invalid bearer không chặn guest fallback”, đây là **policy đặc biệt rủi ro**; phải xác định rõ threat model, tránh lấy một token bị revoke hoặc giả làm identity vẫn nhận data cá nhân hóa.

### Khuyến nghị

- Tách public và protected APIs rõ ràng.
- Nếu cần personalized response, có endpoint riêng yêu cầu authenticated token.
- Không dùng fallback `if auth failed then anonymous with elevated partial access`.
- Giữ xử lý nhất quán khi **missing** và **invalid** theo public endpoint policy.
- Không tạo principal từ header đã parse nhưng token failed introspection.

## 20. HTTP methods, route matching và thứ tự rule

Cấu hình sai matcher có thể tạo đường không yêu cầu token:

```java
// RỦI RO: rule rộng permitAll đứng trước rule bảo vệ.
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/**").permitAll()
    .requestMatchers("/api/admin/**").authenticated()
);
```

Trong nhiều cấu hình, matcher đầu tiên phù hợp thắng; admin route có thể bị cho phép nếu đã match `/api/**`.

### Cấu hình có chủ đích

```java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers(GET, "/public/**").permitAll()
    .requestMatchers(GET, "/api/orders/**")
        .hasAuthority("SCOPE_orders:read")
    .requestMatchers(POST, "/api/orders/**")
        .hasAuthority("SCOPE_orders:write")
    .anyRequest().denyAll()
);
```

**Test đủ HTTP methods**. Nếu chỉ bảo vệ GET/POST mà PUT/PATCH/DELETE không có rule và fallback lỏng, client thiếu token vẫn có thể truy cập route nhạy cảm.

## 21. Nhiều `SecurityFilterChain` và route nằm ngoài mọi chain

`FilterChainProxy` chọn **SecurityFilterChain đầu tiên khớp**. Nếu chỉ có một chain `securityMatcher("/api/v1/**")`, request tới `/api/v2/orders` có thể **không được chain đó bảo vệ**.

```java
@Bean
@Order(1)
SecurityFilterChain api(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/v1/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults())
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
```

Imports `@Order` được lược bỏ. **Fallback deny chain** giúp chặn những paths ngoài cấu hình chủ đích. Nếu không có chain nào khớp, Spring Security filters có thể không được áp lên request — không nên xem “Bearer filter thấy token thiếu” là nguyên nhân nếu filter **chưa từng chạy**.

**Kiểm tra chain selection** trước khi chẩn đoán missing token. Response 200 của route lạ có thể là lỗ hổng matcher, không phải feature “anonymous access”.

## 22. 401 không phải 403: ý nghĩa vận hành

| HTTP | Tình huống điển hình | Có thể “token thiếu”? | Phản ứng hợp lý |
|---|---|---|---|
| **200** | Public endpoint, không cần token | Có | Không coi là lỗi nếu route public chủ đích |
| **401** | Thiếu/không có credential phù hợp | **Có** | Gửi Bearer challenge, kiểm tra client/header |
| **401** | Bearer token inactive hoặc invalid | Không | Kiểm tra AS/token lifecycle |
| **400** | Malformed Bearer request/transport conflict | Có ý định gửi nhưng sai | Sửa cú pháp/transport |
| **403** | Authenticated nhưng scope/domain permission thiếu | Thường không trong Bearer-only API | Kiểm tra `SCOPE_` và ACL |
| **404** | Domain policy muốn tránh enumeration | Có thể ở một số design | Giữ policy nhất quán |
| **429** | Rate limit trước/sau auth | Có thể | Điều chỉnh traffic; không bypass auth |
| **503** | AS introspection outage hoặc dependency error | Thường khi đã có token | Fail closed; kiểm tra availability |

**Không hardcode mọi lỗi auth thành 401 hoặc mọi lỗi của RS thành “token expired”.** Cần phân loại theo nơi phát sinh và bằng chứng hiện có.

## 23. CORS preflight thiếu Authorization không phải lỗi token hết hạn

Browser gửi **CORS preflight** trước request chính:

```http
OPTIONS /api/orders/42 HTTP/1.1
Origin: https://shop.example.com
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
```

Preflight thường **không mang Bearer token**; nó hỏi server có cho phép request sau này dùng header Authorization không.

### Điểm quan trọng

- Preflight không phải request nghiệp vụ đã authenticated.
- CORS cần được xử lý **đúng thứ tự**, trước những security checks coi OPTIONS là yêu cầu Bearer auth.
- Không cần introspect token để trả preflight.
- Phải giới hạn allowed origins, methods và headers theo policy.
- Không **mở toàn bộ OPTIONS** hoặc mọi origin rồi hy vọng CORS tự bảo vệ business endpoints.
- Request GET thực sau preflight vẫn cần Bearer token và scope.
- CORS allow **không đồng nghĩa** cấp authentication/authorization.

### Spring Security cấu hình CORS minh họa

```java
http.cors(Customizer.withDefaults());

http.authorizeHttpRequests(auth -> auth
    .requestMatchers(GET, "/api/orders/**")
        .hasAuthority("SCOPE_orders:read")
    .anyRequest().denyAll()
);
```

Cần một `CorsConfigurationSource` hoặc cấu hình CORS được Spring tích hợp tương ứng; không copy snippet mà bỏ allowed origins/headers.

**Triệu chứng:** Browser báo CORS error ngay trước 401, trong khi curl chạy được. Hãy kiểm tra preflight và client Authorization request thực, **không đổ cho opaque token expiration**.

## 24. Không tùy tiện tắt CSRF khi kiểm tra token thiếu

Với **stateless API nhận Bearer token trong header**, các yêu cầu CSRF có thể khác hệ thống dùng session cookie. Nhưng khi cùng ứng dụng hỗ trợ browser session/BFF cookies, CSRF vẫn có thể là rủi ro.

| Kiến trúc | Điều cần xem xét |
|---|---|
| Machine-to-machine API, Bearer-only | Header bearer không tự được browser gửi theo cookie; đánh giá CSRF theo threat model |
| Web app session cookie | Browser tự gửi cookie; cần CSRF protection cho mutation routes |
| BFF giữ opaque token server-side | Browser authenticate với BFF qua cookie; CSRF tại BFF vẫn cần bảo vệ |
| Gateway thay bearer bằng session | Kiểm tra cách credential được tự động đính kèm |
| Mixed mode Basic + Bearer + cookies | Phải xác định method authentication được chấp nhận từng chain |

**Không tắt `csrf()` chỉ vì muốn tránh 403 khi thử POST thiếu token**. Một 403 có thể do CSRF filter chặn trước auth, không phải `BearerTokenAuthenticationFilter` đã xác định token thiếu. Cần test filter ordering và request method thật.

## 25. `WWW-Authenticate`, client refresh và vòng lặp retry

Client có thể nhận 401 và lập tức gọi refresh token endpoint, nhưng **401 không phải luôn token expired**.

### Phân loại phía client

- 401 **không có token được gửi**: kiểm tra auth interceptor/token acquisition, **đừng refresh vô hạn**.
- 401 `invalid_token` với token đã gửi: có thể xem policy refresh/reauth phù hợp; không suy chỉ expired.
- 403 `insufficient_scope`: xin scope hợp lệ theo grant/consent mới nếu được phép, **không retry cùng token vô hạn**.
- 503 AS outage: retry API có backoff/budget theo policy, **không tự xóa session**.
- 429 rate limit: tôn trọng retry-after nếu được công bố.
- 401 từ BFF session layer: có thể khác 401 từ downstream RS; cần phân biệt caller path.

**Không tự động gửi refresh token tới Resource Server** để thay access token thiếu; refresh token chỉ dùng ở AS/token endpoint và phải được bảo vệ.

## 26. Introspection caching không giúp khi chưa hề có token

Một cache introspection có key theo token fingerprint và metadata xác thực. Khi token **thiếu**, không có key token đúng để truy vấn.

### Anti-pattern

```text
if no Authorization header:
    use last successfully validated token from previous request
```

Đây là lỗi **credential mix-up / confused deputy** nghiêm trọng: người dùng mới có thể nhận quyền từ request trước, nhất là trong thread-local context, connection pooling hoặc shared state.

### Nguyên tắc

1. Mỗi request cần authentication đúng request/caller.
2. Không tái sử dụng Bearer authentication cũ làm fallback mặc định.
3. Nếu cho phép session, phải **thiết kế session authentication riêng**, không lấy “last token” ngẫu nhiên.
4. Cache introspection chỉ dùng khi có **giá trị token và context** phù hợp.
5. Không cho cache key `null`/`""` ánh xạ thành principal/authorities.
6. Không dùng positive cache quá `exp` và không bỏ qua revocation SLO.
7. Bất kỳ sender-constrained token cũng cần proof ở **request hiện tại**.
8. Đảm bảo `SecurityContext` không rò qua requests/threads.

**Token thiếu ≠ cache miss của một token có mặt.** Không thống kê chung hai sự kiện nếu muốn phân tích AS load chính xác.

## 27. Anonymous, mTLS và những cách xác thực khác

Một request không có Bearer **vẫn có thể** được xác thực hợp lệ bằng một cơ chế khác **nếu API chủ đích cấu hình cho phép**:

- Session authentication từ cookie.
- HTTP Basic authentication.
- mTLS client authentication ở gateway/filter.
- Pre-authenticated identity từ proxy tin cậy có contract và verification.
- Form login trong ứng dụng web.
- Service-to-service trusted identity qua cơ chế ngoài OAuth Bearer.

### Vì vậy cần hỏi chính xác

**“Token thiếu” nghĩa là thiếu Bearer token, hay thiếu mọi authentication credential?**

Một mixed-mode app có thể trả 200 cho request không Bearer nhưng có session hợp lệ. Đừng kết luận “filter bỏ qua request không có token” là lỗi bảo mật khi session mode **thực sự được cho phép**.

**Ngược lại**, nếu Orders API contract yêu cầu chỉ Bearer, phải **tách chain và không bật unintended alternative authentication**. Kết quả 200 không Bearer qua Basic/session khi policy không cho là security bug.

## 28. Tracing và logging khi Bearer token không có

Chẩn đoán lỗi phải giúp phân biệt “client không gửi” với “AS inactive” mà **không lộ credential**.

### Event gợi ý

```json
{
  "event": "api.authentication.missing",
  "request_id": "req-b47e",
  "service": "orders-api",
  "route": "/api/orders/{id}",
  "method": "GET",
  "auth_scheme": "none",
  "bearer_present": false,
  "http_status": 401
}
```

**Không nên log:**

- `Authorization: Bearer <token>`, `Authorization: Basic <secret>`.
- Raw query `?access_token=...`.
- Introspection body `token=...`.
- `Cookie`/`Set-Cookie` session identifiers.
- Full request/response objects hay SDK errors có credentials.
- User ID/email/claims chưa được xác minh chỉ để giải thích missing.

### Không dùng token làm metric label

```text
api_auth_missing_total{service="orders-api",route="/api/orders/{id}"} 42
api_auth_invalid_total{service="orders-api"} 7
api_auth_introspection_unavailable_total{service="orders-api"} 3
```

Dùng **route template**, không phải URL có query hoặc user ID. **Missing requests thường không có subject xác thực**, nên không nên gắn một danh tính tưởng tượng cho chúng.

## 29. Phân biệt missing token với lỗi gắn header do proxy

**Tình huống:** Customer báo login thành công nhưng Orders RS trả 401. AS monitoring không thấy introspection traffic tăng tương ứng.

### Suy luận có căn cứ

1. Client có gửi Bearer header thực không?
2. Header có tới gateway không?
3. Gateway có forward Authorization tới RS không?
4. RS có chọn đúng `SecurityFilterChain` không?
5. Resolver có tìm đúng header/transport không?
6. Request có bị CORS/CSRF/filter khác chặn trước không?
7. Có alternative authentication làm kết quả khác không?
8. Nếu token tồn tại, **AS introspection mới là bước kế tiếp**.

Nếu **không có AS introspection call**, đó **chỉ là dấu hiệu** rằng token không tới provider; có thể là missing, malformed header bị resolver chặn, cache hit hoặc khác chain — **không phải bằng chứng tuyệt đối** rằng client không gửi token.

### Debug không tiết lộ token

```text
client:  outgoing Authorization present?  true
gateway: inbound Bearer present?        true
gateway: outbound Bearer present?       false
RS:      inbound Bearer present?        false
RS:      resolver outcome?              missing
```

Sự khác biệt ở gateway forward step giải thích 401. Sửa gateway policy/header forwarding, **không tắt authentication ở RS**.


## 30. Kiểm thử MockMvc: thiếu token phải 401 và không gọi AS

Một bài test đúng cho đề mục này không chỉ assert status; cần bảo đảm **không tạo authentication**, **không gọi introspection** và **không chạy domain handler**.

Ví dụ Spring Boot MVC dùng `@SpringBootTest`, `@AutoConfigureMockMvc` và `@MockitoBean` (Spring Test mới; với phiên bản cũ dùng mock bean/test configuration tương thích):

```java
import static org.mockito.Mockito.verifyNoInteractions;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class MissingBearerTokenTests {

    @Autowired MockMvc mockMvc;
    @MockitoBean OpaqueTokenIntrospector introspector;

    @Test
    void missingTokenDoesNotCallIntrospection() throws Exception {
        mockMvc.perform(get("/api/orders/42"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE,
                org.hamcrest.Matchers.containsString("Bearer")
            ));

        verifyNoInteractions(introspector);
    }
}
```

**Giả định bắt buộc:** Route `GET /api/orders/42` là protected trong chain có `opaqueToken`, không có một cơ chế authentication hợp lệ khác, và test context thực sự dùng mock introspector này. Nếu app có session hoặc Basic auth trên route, expected 401 có thể không đúng. Khi cần test delegate HTTP thực, dùng **AS stub và raw Bearer header**, không chỉ bean mock.

### Kiểm tra không side effect

```java
// Pseudocode: spy domain service được cấu hình trong test.
@Test
void requestWithoutBearerNeverReadsOrder() throws Exception {
    mockMvc.perform(get("/api/orders/42"))
        .andExpect(status().isUnauthorized());

    verify(orderService, never()).readOrder(anyString());
    verifyNoInteractions(introspector);
}
```

`orderService` là collaborator giả định. Với endpoint ghi, assert **không có transaction commit, event/message hay external call** trước khi auth đạt. HTTP 401 ở response không chứng minh business side effect chưa từng xảy ra.

## 31. Test route công khai và Bearer token không hợp lệ

Một route public theo `permitAll()` có thể không yêu cầu token:

```java
@Test
void publicRouteWithNoTokenWorks() throws Exception {
    mockMvc.perform(get("/public/ping"))
        .andExpect(status().isOk());

    verifyNoInteractions(introspector);
}
```

Cần có controller `GET /public/ping` thực sự tồn tại. **Không dùng `permitAll()` làm bằng chứng Bearer filter bỏ qua mọi request.** Một request public **có Bearer token invalid** vẫn có thể bị filter từ chối trước khi `AuthorizationFilter` chạm rule `permitAll()`.

### Test cần tách hai trường hợp

```text
GET /public/ping, no Authorization         -> public response
GET /public/ping, Authorization: Bearer BAD -> có thể auth failure
```

Nếu sản phẩm thực sự muốn public endpoint **bỏ qua mọi token**, phải thiết kế chain riêng và test tác động tới headers/CORS/CSRF/session; không “swallow” authentication failure rồi giữ identity của token sai.

## 32. Test missing, malformed, invalid và insufficient scope

| Ca | Input | Invariant |
|---|---|---|
| **Missing** | Không có `Authorization` | 401 trên protected Bearer-only; **AS không được gọi** |
| **Empty Bearer** | `Authorization: Bearer ` | Malformed/4xx theo parser, **không cấp quyền** |
| **Wrong scheme** | `Authorization: Basic ...` | Resolver Bearer không nhận; cơ chế khác chỉ nếu được bật |
| **Invalid** | `Authorization: Bearer invalid-T` | AS/provider xác minh và từ chối token |
| **Insufficient scope** | Token active, thiếu `orders:read` | 403 trên GET Orders |
| **Wrong audience** | Token active, đúng scope nhưng `aud=billing` | Từ chối trong resource policy |
| **AS timeout** | Có token, AS chưa xác minh | Unknown; fail closed, có thể 503 |
| **Query only** | `?access_token=T` không header | Mặc định resolver không dùng query |
| **Form only** | `access_token` form body không header | Mặc định resolver không dùng form |

### Ví dụ test 403 bằng Spring Security Test

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;

@Test
void validAuthenticationWithoutReadScopeIsForbidden()
        throws Exception {
    mockMvc.perform(get("/api/orders/42")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_billing:read")
        )))
        .andExpect(status().isForbidden());
}
```

`opaqueToken()` **mô phỏng authentication/authorities** để test authorization; không gọi AS và không kiểm tra custom introspector. Để test pipeline thật: gửi `Authorization: Bearer test-T` và AS stub trả `active:true/false`, issuer/audience tương ứng.

### 401 challenge khi thiếu token

```java
@Test
void missingTokenDoesNotClaimTokenExpired() throws Exception {
    String challenge = mockMvc.perform(get("/api/orders/42"))
        .andExpect(status().isUnauthorized())
        .andReturn().getResponse().getHeader("WWW-Authenticate");

    assertThat(challenge).contains("Bearer");
    assertThat(challenge).doesNotContain("invalid_token");
    assertThat(challenge).doesNotContain("insufficient_scope");
}
```

`assertThat` là AssertJ; snippet cần import và fixture. Nội dung challenge phụ thuộc handler/config, nhưng **không tự bịa token expired khi không có token**.

## 33. Test filter chain và SecurityContext không rò

Một bug tinh vi là reuse `SecurityContext` từ request trước, hoặc một service singleton giữ `lastAuthentication`.

```text
Request A: Authorization: Bearer valid-A
    -> principal of tenant-a, result 200

Request B: no Authorization
    -> must NOT inherit A
    -> 401 for protected Bearer-only route
```

### Điều cần assert

- B không truy cập được Order của A.
- B không có `SCOPE_orders:read` từ request A.
- B không làm phát sinh introspection với token A.
- B không dùng cache key `null`/`""` để lấy principal được verify trước.
- Một request B có session hợp lệ theo thiết kế **được kiểm riêng**, không lẫn vào bài test Bearer-only.

**Không lưu `Authentication` trong một mutable field dùng chung**, và không dùng `SecurityContextHolder` như một nơi lưu trạng thái user qua requests.

### Nhiều `SecurityFilterChain`

Với chain cho `/api/v1/**` và fallback deny cho đường khác:

- `/api/v1/orders` không token → 401 theo Bearer policy.
- `/api/v2/orders` không token → bị deny theo fallback; status có thể tùy entry point.
- Không có chain nào match mà route nhạy cảm trả 200 → **security coverage failure**.
- `@Order` và `securityMatcher` phải được test cả URL rewrite/path normalization.

## 34. CORS preflight và CSRF: test không nhầm với thiếu Bearer

Preflight request mẫu:

```http
OPTIONS /api/orders/42 HTTP/1.1
Origin: https://shop.example.com
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
```

Preflight thường không mang Bearer. Test phải bảo đảm CORS được xử lý theo **origin/method/header allowlist** ở đúng thứ tự, không gọi introspection. Request **GET thật** sau preflight vẫn cần token.

**Không dùng broad `OPTIONS /** permitAll hoặc tắt CORS validation** chỉ để tránh 401 preflight. CORS policy cần cấu hình riêng và test origin không được phép.

Với **session/BFF cookie** và unsafe HTTP methods, 403 có thể do CSRF trước khi authorization logic chạm request; **không tự tắt CSRF để “sửa token thiếu”**. Một pure Bearer-only stateless API có threat model khác, nhưng vẫn cần test cookie/implicit credentials được cho phép hay không.

## 35. WebFlux: cùng vấn đề, khác thành phần

Spring WebFlux dùng **`SecurityWebFilterChain`**, `ServerHttpSecurity` và **`ServerBearerTokenAuthenticationConverter`**, không sử dụng trực tiếp Servlet `BearerTokenAuthenticationFilter`.

| Khía cạnh | Servlet | Reactive WebFlux |
|---|---|---|
| Bearer extraction | `DefaultBearerTokenResolver` / converter theo version | `ServerBearerTokenAuthenticationConverter` |
| Security chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| HTTP security builder | `HttpSecurity` | `ServerHttpSecurity` |
| Opaque validation | `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| Rule DSL | `authorizeHttpRequests` | `authorizeExchange` |
| Context | Servlet security context | Reactor security context |

```java
@Bean
SecurityWebFilterChain webfluxApi(ServerHttpSecurity http) {
    return http
        .authorizeExchange(auth -> auth
            .pathMatchers("/public/**").permitAll()
            .pathMatchers("/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .anyExchange().denyAll()
        )
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults())
        )
        .build();
}
```

Đây là **cấu hình riêng cho WebFlux**, cần imports/dependencies reactive tương ứng. Không chạy blocking introspection client trên event loop hoặc lấy principal từ thread-local Servlet trong reactive pipeline.

## 36. Threat model: các lỗi có thể khai thác từ token thiếu

| Đe dọa | Kịch bản | Phòng vệ |
|---|---|---|
| Auth bypass | Custom filter cấp `ROLE_ADMIN` nếu token null | Không tạo authority nếu chưa xác thực |
| Rule bypass | `permitAll("/api/**")` đứng trước rule admin | Matcher cụ thể + deny fallback + tests |
| Chain gap | Không chain nào match protected URL | Catch-all security chain |
| Anonymous confusion | `Authentication != null` được coi là user | Trust resolver/framework authorization |
| Context leakage | Request B không token giữ principal A | Request-scoped security context, integration tests |
| Header stripping | Gateway làm mất Authorization | Trusted forwarding, presence-only trace |
| Trusted header spoofing | Attacker gửi `X-User=admin` | Gateway strip untrusted + verify assertion |
| DoS | Mỗi request missing gọi introspection("") | Không gọi AS khi no token; rate limits |
| Credential leak | Ghi full headers để debug missing | Structured logging, redaction |
| Incorrect error oracle | Missing bị báo expired/revoked | Chỉ phản ánh bằng chứng có thật |
| Auth scheme confusion | Basic/session được chấp nhận trên Bearer-only route | Tách filter chains và test |
| CSRF regression | Tắt CSRF để POST missing không bị 403 | CSRF threat model riêng |

### Pseudocode policy tổng hợp

```text
request -> selected trusted SecurityFilterChain
bearer = configured BearerTokenResolver.resolve(request)

if bearer == ABSENT:
    DO NOT call introspection
    DO NOT construct Bearer Authentication
    continue to authorization policy
else:
    authenticate using trusted AS
    validate token state and resource context

if protected route remains unauthenticated:
    issue Bearer challenge (401)
else if authenticated but lacks scope/domain permission:
    deny (usually 403)
else:
    run domain handler within tenant/ACL constraints
```

Đây là **mô hình luồng**, không phải signature của một Spring Security class. Filter có thể có các cơ chế/cấu hình khác, vì vậy test actual chain là bắt buộc.

## 37. Case study: Gateway làm mất Authorization header

Sau khi chuyển traffic sang API gateway mới, ứng dụng trả 401 nhưng AS introspection dashboard **không thấy** calls tương ứng.

```text
Browser HTTP request:       Authorization present = true
Gateway ingress:            Authorization present = true
Gateway upstream:           Authorization present = false
Resource Server:            Authorization present = false
BearerTokenResolver result:  missing
AS introspection calls:     zero
```

**Nguyên nhân giả định:** Gateway không forward Authorization tới upstream RS.

### Xử lý

1. Dùng request ID và boolean header presence ở client/gateway/RS, **không in token**.
2. Xác minh gateway policy, route rewrite và filters.
3. Xác minh endpoint/chain của RS và resolver đang đọc header nào.
4. Sửa forwarding/trust contract, không tắt security tại RS.
5. Dùng synthetic token test lại đường client → gateway → RS → AS.
6. Bảo đảm token có issuer/audience đúng, scope đúng, ACL và revocation policy.
7. Thêm regression test: **không token vẫn 401**, valid token phù hợp được phép, foreign audience bị deny.

**Không có AS call không chứng minh chắc chắn header mất**: có thể do introspection cache hit, malformed header bị chặn sớm, request chưa vào Bearer chain hoặc một filter khác xử lý trước.


## 38. Ma trận kiểm thử 72 tình huống “Token thiếu”

Các trường hợp dưới đây là **test plan**, không phải tuyên bố tất cả Spring Security versions đều trả cùng HTTP status khi có thêm authentication schemes/filters. Với test âm, kiểm tra cả **không đọc dữ liệu, không ghi side effects và không gắn quyền**.

| # | Tình huống | Kỳ vọng |
|---:|---|---|
| 1 | GET protected không `Authorization` | 401 + Bearer challenge |
| 2 | GET protected không `Authorization` | Không gọi introspector |
| 3 | GET protected không `Authorization` | Không chạy domain handler |
| 4 | GET public không `Authorization` | Permit theo route policy |
| 5 | GET public không `Authorization` | Không gọi introspection `""` |
| 6 | Có header `Authorization: Basic ...`, Basic không bật | Không coi là Bearer; protected route deny |
| 7 | Header `Authorization: Bearer` không token | Malformed/4xx, không authenticated |
| 8 | Header `Authorization: Bearer ` chỉ whitespace | Parser từ chối, không cấp quyền |
| 9 | Header `authorization` chữ thường | Header name được xử lý case-insensitive |
| 10 | Header `AUTHORIZATION` chữ hoa | Header name được xử lý case-insensitive |
| 11 | Bearer candidate có token không tồn tại | AS inactive → 401 theo policy |
| 12 | Query `?access_token=T` không header | Default resolver không dùng query |
| 13 | Form-urlencoded `access_token=T` không header | Default resolver không dùng form |
| 14 | Header Bearer và body form token cùng lúc | Không dùng transport nhập nhằng |
| 15 | Hai `Authorization` headers với credentials khác nhau | Parser/proxy policy reject/normalize an toàn |
| 16 | Custom header chứa token nhưng resolver default | Token không được resolver đọc |
| 17 | Trusted proxy custom header + resolver được cấu hình | Introspection diễn ra khi có token hợp lệ |
| 18 | Header `X-Role=ADMIN` từ Internet | Không tạo authority |
| 19 | Header `X-User` không được chứng thực | Không mạo danh user |
| 20 | Gateway bỏ Authorization | RS thấy missing, trả 401 |
| 21 | Gateway thay scheme Bearer bằng Basic ngoài contract | Không coi là Bearer |
| 22 | Redirect cross-origin không forward Authorization | RS thấy missing, không fail-open |
| 23 | App dùng cookie/BFF session đúng thiết kế | Không yêu cầu browser cầm OAuth token |
| 24 | BFF quên gắn token khi gọi downstream RS | RS từ chối; BFF phân loại lỗi |
| 25 | Service A gọi B không gắn downstream token | B từ chối; không gửi refresh token |
| 26 | CORS preflight OPTIONS hợp lệ không token | CORS được xử lý đúng policy |
| 27 | CORS preflight origin không allow | Không cấp CORS allowance |
| 28 | GET thực sau preflight không Bearer | 401 |
| 29 | POST cookie-backed thiếu CSRF token | CSRF bảo vệ đúng chính sách |
| 30 | CSRF filter trả 403 khi không bearer | Monitoring phân loại không thành thiếu scope |
| 31 | Public route có Bearer invalid | Test auth filter trước permitAll |
| 32 | Public route không có credential | Response public hợp lệ |
| 33 | Basic enabled trên Bearer-only route ngoài ý muốn | Test phát hiện authentication scheme bypass |
| 34 | Session enabled ngoài ý muốn | Test phát hiện Bearer-only policy gap |
| 35 | Mixed-mode route chủ đích nhận session | Chỉ allow đúng identity/policy |
| 36 | Route `authenticated()` với anonymous context | Không coi anonymous như user |
| 37 | Custom code `Authentication != null` | Test phát hiện anonymous confusion |
| 38 | Custom code tin `isAuthenticated()` đơn thuần | Security test phát hiện |
| 39 | `permitAll("/api/**")` trước route nhạy cảm | Test fail nếu bypass |
| 40 | `denyAll()` làm fallback default | Unknown route bị từ chối |
| 41 | Chain chỉ match `/api/v1/**` | `/api/v2/**` không được uncovered |
| 42 | Multiple chains sai `@Order` | Test phát hiện route đi sai chain |
| 43 | Không có fallback chain | Test route coverage fail |
| 44 | Token có scope `orders:read`, sai audience | Domain/resource policy reject |
| 45 | Token scope `orders:write` vào GET read | 403 khi authenticated |
| 46 | Token scope `orders:read` vào POST write | 403 khi authenticated |
| 47 | Token đúng scope, order thuộc tenant khác | Business ACL deny |
| 48 | Token bị revoke, AS trả inactive | 401 theo validation/caching policy |
| 49 | Token expired, không còn active | Deny |
| 50 | AS timeout khi client **không có token** | Không gọi AS; không phụ thuộc AS để trả missing 401 |
| 51 | AS timeout khi client **có token** | Unknown; fail closed |
| 52 | AS 200 với `active:false` | Không tạo Authentication |
| 53 | AS 200 với `active:"true"` string | Schema reject |
| 54 | AS response có đúng `SCOPE_orders:read` | Không tự bỏ audience/ACL |
| 55 | Cache đang lưu token request A, request B missing | Không dùng A cho B |
| 56 | Cache key null/empty | Không trả principal valid |
| 57 | Hai requests liên tiếp A valid → B missing | B không thừa hưởng SecurityContext A |
| 58 | Missing token vào custom introspector wrapper | Wrapper không được gọi nếu filter không có token |
| 59 | Missing token flood 10k requests | AS không nhận 10k introspection calls |
| 60 | Malformed Bearer flood | Bounded parser/runtime/logging |
| 61 | Query-only bearer candidate xuất hiện trong access log | Logs không chứa raw credential |
| 62 | 401 missing với `error=invalid_token` tùy tiện | Test conformance fail |
| 63 | 401 missing với `error=insufficient_scope` | Test conformance fail |
| 64 | 401 missing không có `WWW-Authenticate` | RFC 6750 conformance test fail |
| 65 | 401 error body in raw token/header | Security test fail |
| 66 | APM capture raw `Authorization` trong failure | Redaction test fail |
| 67 | Metrics label dùng token/request raw URL | Test fail |
| 68 | `@WithMockUser` test pass nhưng real no-token request | Raw HTTP test vẫn phải từ chối |
| 69 | MockMvc `opaqueToken()` test pass, real filter không được wire | Integration test phát hiện |
| 70 | WebFlux app dùng Servlet filter nhầm | Architecture test fail |
| 71 | Nâng Spring Security version đổi resolver/converter | Missing semantics vẫn được test |
| 72 | Production bật fake `allowAllIntrospector` | Startup/security regression test chặn |

### Ma trận expected tối thiểu trước release

```text
No Bearer on protected GET:
  status=401; Bearer challenge; AS calls=0; domain calls=0

No Bearer on public GET:
  status=public response; AS calls=0

Invalid opaque Bearer:
  AS validation attempted (unless verified cache exists)
  no business side effect
  denied result

Active opaque Bearer, missing scope:
  authentication succeeds
  authorization denies (typically 403)

Active opaque Bearer, correct scope but wrong audience:
  resource policy denies

AS unavailable with Bearer present:
  no unverified principal
  fail closed

AS unavailable with Bearer absent:
  no introspection needed
  missing credential response according to route policy
```

**Khi môi trường có nhiều security schemes**, test phải cấu hình riêng Bearer-only paths để không nhầm một session/Basic caller đã authenticated với “không ai đăng nhập”.

## 39. Case study: public và protected endpoints trong một ứng dụng

Giả sử API có các routes:

```text
GET  /public/health       public
GET  /public/catalog      public
GET  /api/orders/{id}     orders:read
POST /api/orders          orders:write
GET  /api/admin/audit     audit:read + staff policy
```

### Quyết định theo request

| Request | Expected |
|---|---|
| `GET /public/health`, không Bearer | Public response |
| `GET /api/orders/42`, không Bearer | 401 và không introspection |
| `GET /api/orders/42`, token active + read scope | Qua scope check, còn ACL |
| `GET /api/orders/42`, token active + write-only scope | 403 |
| `POST /api/orders`, không Bearer | 401, không tạo order |
| `GET /api/admin/audit`, không Bearer | 401 |
| `GET /api/admin/audit`, Orders token | Deny do audience/scope/policy |

**Thiết kế an toàn:**

- Chỉ `permitAll` đúng hai public routes.
- Orders routes require `SCOPE_...` authorities.
- Audit route dùng audience/scope/role/tenant/purpose riêng.
- Default `denyAll()` cho unknown routes.
- Domain ACL cho Order 42.
- Không tự nhảy từ thiếu token sang token revoked/expired.
- Test missing token trên mọi method, không chỉ GET.

Một request `GET /public/health` có token invalid cũng cần được test: Bearer filter có thể từ chối nó dù route được `permitAll`.

## 40. Checklist triển khai khi Bearer token thiếu

### Filter và extraction

- [ ] Xác định Servlet hay WebFlux stack và đúng filter/converter.
- [ ] Hiểu mặc định Bearer token đến từ `Authorization` header.
- [ ] Query/form token transport vẫn tắt nếu không có yêu cầu đặc biệt.
- [ ] Resolver phân biệt **missing** với **malformed**.
- [ ] Không tự tạo token rỗng, không gọi introspection khi không có token.
- [ ] Không lấy authority/identity từ untrusted custom headers.
- [ ] Không log raw `Authorization`/query token/cookies.
- [ ] Không có fake `allow-all` authentication trong production.

### Endpoint và exception handling

- [ ] Protected routes có authentication/authority requirement.
- [ ] Public routes được chỉ rõ, không broad `permitAll` vô tình.
- [ ] Rule order, `securityMatcher`, `@Order` và fallback chains được kiểm thử.
- [ ] Missing Bearer ở Bearer-only protected API cho 401 + challenge.
- [ ] Không đặt `invalid_token`/`expired` trong missing response khi chưa có bằng chứng.
- [ ] Valid token thiếu scope cho 403/`insufficient_scope` khi phù hợp.
- [ ] Token có scope đúng vẫn kiểm issuer/audience/tenant/ACL.
- [ ] Anonymous context không bị xem là user thật.
- [ ] Mixed authentication chỉ bật trên routes được phép.

### CORS/CSRF/gateway/client

- [ ] CORS preflight được xử lý trước auth đúng policy, không introspection.
- [ ] Request thực sau preflight vẫn cần Bearer.
- [ ] Cookie/BFF session endpoints giữ CSRF controls phù hợp.
- [ ] Client gắn token ở header, không truyền qua query tùy tiện.
- [ ] Gateway không loại Authorization ngoài chủ đích; có kiểm tra trusted forwarding.
- [ ] Reverse proxy/CDN redirect và custom header contract được kiểm thử.
- [ ] Troubleshooting chỉ ghi presence/outcome, không ghi credential.

### Test và vận hành

- [ ] MockMvc test no-header → 401; verify introspector call count = 0.
- [ ] No-header → không gọi service handler/không side effects.
- [ ] Public no-header và public invalid-header được test riêng.
- [ ] Bearer malformed, invalid, revoked, wrong audience, missing scope được phân biệt.
- [ ] AS timeout/503 chỉ gắn với request có token và unknown validation.
- [ ] Hai requests liên tiếp valid → missing không rò `SecurityContext`.
- [ ] Có test multiple chains/fallback và tất cả HTTP methods.
- [ ] Có test WebFlux nếu dùng reactive stack.
- [ ] Alert theo category `missing`, `inactive`, `insufficient_scope`, `dependency_unavailable`.
- [ ] Không dùng token/fingerprint trong metrics labels.

## 41. 20 câu hỏi tự kiểm tra

**1. `BearerTokenAuthenticationFilter` có luôn tự trả 401 khi thiếu `Authorization` không?**

Không. Nếu resolver không tìm thấy token, filter thường **tiếp tục chain**; authorization policy và entry point của protected endpoint mới khiến request bị 401.

**2. Nếu không có token, có nên gọi `introspect("")` để lấy `active:false` không?**

Không. Không có token để AS kiểm tra; network call đó vô ích, tăng tải và làm sai phân loại.

**3. Vì sao missing khác revoked?**

Missing là credential không tới RS theo transport đã cấu hình; revoked là token đã được AS biết và bị vô hiệu theo trạng thái/policy.

**4. 401 thiếu token cần `WWW-Authenticate` không?**

Với protected Bearer resource, RFC 6750 yêu cầu challenge; ví dụ `WWW-Authenticate: Bearer realm="orders"`.

**5. Có cần thêm `invalid_token` vào 401 missing không?**

Không. RFC 6750 khuyên tránh error code/description nếu request không mang credential; không suy token invalid/expired khi không có token.

**6. Vì sao `Authentication != null` không chứng minh đã đăng nhập?**

Vì `AnonymousAuthenticationFilter` có thể đặt `AnonymousAuthenticationToken`. Dùng trust resolver/framework rules thay vì tự suy.

**7. Endpoint `permitAll()` có thể trả 200 khi thiếu token không?**

Có, nếu handler hợp lệ và không bị filter khác chặn.

**8. Endpoint `permitAll()` có bỏ qua token invalid được gửi kèm không?**

Không mặc định. Bearer filter có thể xác thực và từ chối token invalid trước authorization.

**9. Vì sao `403` không phải kết quả Bearer-only điển hình của missing?**

Vì 403 thường là caller đã xác thực nhưng thiếu authority/domain permission; missing thường kích hoạt entry point với 401. CSRF/CORS/other filters có thể tạo ngoại lệ.

**10. Spring mặc định lấy access token từ `?access_token=...` không?**

Không. `DefaultBearerTokenResolver` mặc định dùng Authorization header; query/form disabled.

**11. Token thiếu do gateway có nên sửa bằng `permitAll()` không?**

Không. Sửa header forwarding/trust contract, không tạo auth bypass.

**12. Preflight CORS OPTIONS có Bearer token không?**

Thường không. CORS phải được xử lý đúng và request chính vẫn cần xác thực.

**13. Client đã login có nghĩa mọi request đều mang Bearer token không?**

Không. Interceptor, BFF, redirect, gateway, race conditions hoặc HTTP client riêng có thể khiến RS không nhận token.

**14. Nếu AS đang down mà request thiếu token, RS nên gọi AS để báo 503 không?**

Không. Missing credential không cần AS. Protected Bearer-only route có thể trả 401 ngay theo authorization policy.

**15. Nếu AS down nhưng có token thì có thể xem token expired không?**

Không. Token state là **unknown**; fail closed, không cấp quyền chưa xác minh.

**16. Mục tiêu chính của test missing token là gì ngoài 401?**

**Không gọi introspector, không tạo authentication/authority, không chạy domain handler và không rò thông tin nhạy cảm.**

**17. Vì sao test valid request ngay trước missing request quan trọng?**

Để phát hiện request B vô tình dùng `SecurityContext`/principal của request A hoặc caching sai.

**18. Khi có mTLS/session/Basic hợp lệ, thiếu Bearer có bắt buộc 401 không?**

Không nếu policy chủ đích cho phép authentication mechanism thay thế. Bearer-only routes cần chain riêng và test rõ.

**19. Vì sao không có introspection call chưa chắc chứng minh token không được gửi?**

Có thể do cache hit, malformed header, request không vào Bearer chain hoặc filter/gateway khác đã xử lý.

**20. Token có `SCOPE_orders:read` và đúng audience thì có thể đọc Order của tenant khác không?**

Không. Business ACL/tenant ownership vẫn phải kiểm tra.

## Ghi nhớ

**Token thiếu là tình trạng Resource Server không tìm được Bearer credential theo resolver đã cấu hình; nó không chứng minh token expired, revoked hay inactive.** Trong **Spring Security Servlet**, `BearerTokenAuthenticationFilter` thường **tiếp tục filter chain** khi token vắng, và một **Bearer-only protected endpoint** thường tạo **401 Unauthorized kèm `WWW-Authenticate: Bearer`** qua authorization/entry point. Endpoint `permitAll()` có thể cho phép request không token; mixed-auth application có thể nhận Basic/session/mTLS theo policy riêng.

**Không gọi introspection với token rỗng, không tạo principal/authorities từ request chưa xác thực, không dùng authentication/cache của request trước và không tắt bảo vệ để sửa lỗi client/gateway mất header.** Phân biệt missing/malformed/invalid/insufficient_scope/unknown, bảo vệ CORS/CSRF và filter-chain coverage, giữ scope/audience/expiry/revocation/ACL cho trường hợp token có mặt. Bài test không token phải xác minh **không AS call + không business side effect** ngoài HTTP status.

### Tài liệu tham khảo

- [Spring Security — `BearerTokenAuthenticationFilter` API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/authentication/BearerTokenAuthenticationFilter.html).
- [Spring Security — `DefaultBearerTokenResolver` API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/DefaultBearerTokenResolver.html).
- [Spring Security — OAuth 2.0 Bearer Tokens (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html).
- [Spring Security — Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html).
- [Spring Security — Anonymous Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/anonymous.html).
- [Spring Security — Servlet Architecture / FilterChainProxy](https://docs.spring.io/spring-security/reference/servlet/architecture.html).
- [Spring Security — HTTP Authorization Rules](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html).
- [Spring Security — CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html).
- [Spring Security — Testing OAuth 2.0](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html).
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750).
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662).
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009).
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700).

**Version note:** Spring Security 7 bổ sung Bearer authentication converter APIs và deprecate một số setter cũ. Cần kiểm tra Spring Boot BOM, security chain thực tế và Javadocs của version dự án. Các snippets MockMvc/JavaScript/WebFlux/domain trong bài là các ví dụ có assumptions đã nêu; không thay production integration/security tests.

