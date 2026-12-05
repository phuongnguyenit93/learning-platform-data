# Resolver mặc định trong Bearer token filter của Spring Security

**Chương:** Bearer token filter  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Khi OAuth 2.0 Client gọi một API được bảo vệ, nó thường gửi access token qua HTTP header **`Authorization: Bearer <access_token>`**. Trước khi Resource Server (RS) có thể kiểm token còn `active`, đúng audience, scope, thời hạn hoặc trạng thái thu hồi, ứng dụng phải **lấy đúng chuỗi token từ request**. Trong **Spring Security Servlet Resource Server**, công việc này do giao diện **`BearerTokenResolver`** thực hiện, với triển khai mặc định là **`DefaultBearerTokenResolver`**.

Tên **“Resolver mặc định”** trong chương *Bearer token filter* đề cập đến **`org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver`**: đối tượng phân tích request để tìm **một Bearer token** ở vị trí HTTP được phép. Nó **không phải** thư viện kiểm chữ ký JWT, không gọi introspection và không quyết định scope. Sau khi resolver trả chuỗi token, **`BearerTokenAuthenticationFilter`** đưa credential vào authentication pipeline; với opaque token, **`OpaqueTokenAuthenticationProvider`** và **`OpaqueTokenIntrospector`** mới kiểm trạng thái thông qua AS theo **RFC 7662**.

**Kết luận cần ghi nhớ ngay:** `DefaultBearerTokenResolver` **mặc định chỉ tìm trong `Authorization` header**; không đọc `access_token` ở query string hoặc form body trừ khi được bật bằng cấu hình. Chấp nhận thêm nguồn token không chỉ là thay cách parse, mà còn làm thay đổi **bề mặt lộ credential, rủi ro xung đột tham số và test bảo mật**.

> **Phạm vi kỹ thuật:** Spring Security **Servlet 6.5+ / 7.x** (dùng `jakarta.servlet.http.HttpServletRequest`). Interface/resolver đã có từ Spring Security **5.1**; các bản 5.x cũ dùng `javax.servlet`. Một số API filter-level thay đổi ở 7.x, nhưng Resource Server DSL và `DefaultBearerTokenResolver` vẫn là điểm cấu hình quen thuộc. **WebFlux** dùng `ServerBearerTokenAuthenticationConverter` cho `ServerWebExchange`, không dùng Servlet resolver này.

## 1. Resolver nằm ở đâu trong đường đi của request?

Giả sử Client nhận opaque token `opa_EXAMPLE_RANDOM_TOKEN`, rồi gọi:

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_EXAMPLE_RANDOM_TOKEN
Accept: application/json
```

Đường đi khái quát:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as BearerTokenAuthenticationFilter
    participant R as DefaultBearerTokenResolver
    participant M as AuthenticationManager
    participant P as OpaqueTokenAuthenticationProvider
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant A as Authorization / API
    C->>F: Authorization: Bearer A
    F->>R: resolve(HttpServletRequest)
    R-->>F: "A" (raw access token)
    F->>M: authenticate(BearerTokenAuthenticationToken(A))
    M->>P: authenticate(...)
    P->>I: introspect(A)
    I->>AS: POST /introspect, token=A
    AS-->>I: active, scope, aud, exp...
    I-->>P: Principal nếu hợp lệ
    P-->>M: BearerTokenAuthentication
    M-->>F: Authentication thành công
    F->>A: Authentication đặt vào SecurityContext
    A->>A: Kiểm scope, audience và quyền đối tượng
    A-->>C: Response nếu được phép
```

Từng tầng có trách nhiệm riêng:

| Tầng | Câu hỏi nó trả lời | Không giải quyết |
|---|---|---|
| **`DefaultBearerTokenResolver`** | “Request này chứa một Bearer token ở **nguồn được phép** không?” | Token có thật, active, hết hạn hay bị revoke? |
| **`BearerTokenAuthenticationFilter`** | “Có token để yêu cầu `AuthenticationManager` xác thực không?” | Scope, audience, nghiệp vụ của từng endpoint. |
| **`AuthenticationManager`** | “Provider nào xử lý authentication request này?” | Định dạng request HTTP nguồn gốc, nếu token đã được trích. |
| **`OpaqueTokenAuthenticationProvider`** | “Introspector có chấp nhận opaque token và tạo principal hợp lệ không?” | Phân quyền chi tiết của đơn hàng/thanh toán. |
| **`OpaqueTokenIntrospector`** | “AS có công nhận token active và trả metadata nào?” | Người đang trình bearer token có phải Client hợp lệ ban đầu không? |
| **Authorization layer** | “Principal/token có đủ quyền với route và object cụ thể không?” | Tự lấy token từ header nếu filter chưa chạy. |

**Không dùng resolver để tự đánh dấu một request là “authenticated”**. Nó có thể trả về chuỗi bất kỳ khớp cú pháp Bearer; kết luận hợp lệ chỉ có sau authentication provider/introspector và các kiểm tra khác.

## 2. `BearerTokenResolver` và hợp đồng `resolve`

Trong Spring Security Servlet, interface đơn giản:

```java
package org.springframework.security.oauth2.server.resource.web;

// Chữ ký rút gọn để giải thích API.
public interface BearerTokenResolver {
    String resolve(jakarta.servlet.http.HttpServletRequest request);
}
```

Ở các bản có nullability annotations, phương thức được chú thích để thể hiện **có thể trả `null`**.

| Kết quả `resolve(request)` | Ý nghĩa | Hành vi tiếp theo |
|---|---|---|
| **`String` không rỗng** | Resolver tìm được token có cú pháp phù hợp tại một nguồn được phép. | Filter tạo `BearerTokenAuthenticationToken` và xác thực qua manager/provider. |
| **`null`** | Không tìm thấy Bearer token ở nguồn được cấu hình. | Filter cho request đi tiếp; các rule authorization có thể yêu cầu xác thực hoặc cho phép `permitAll`. |
| **`OAuth2AuthenticationException`** | Request mang token theo cách **không hợp lệ hoặc xung đột**. | Filter xử lý lỗi/challenge; không tự động đổi sang principal guest đã xác thực. |

**`null` khác với token invalid.** Ví dụ `Authorization: Basic ...` không phải Bearer token: resolver mặc định thường trả `null` và để các cơ chế khác/authorization xử lý. Trong khi `Authorization: Bearer invalid??` có thể **ném lỗi cú pháp** ngay từ resolver, trước khi có introspection.

### Import chính xác

```java
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;
```

`DefaultBearerTokenResolver` là class `final`. Để thay logic trích token, hãy **cấu hình setters hoặc triển khai `BearerTokenResolver` riêng có kiểm thử**, thay vì kế thừa class để ghi đè.

## 3. Cấu hình mặc định: chỉ đọc `Authorization` header

`DefaultBearerTokenResolver` có ba thiết lập đáng nhớ:

| Cấu hình | Giá trị mặc định | Tác động |
|---|---|---|
| **`bearerTokenHeaderName`** | `Authorization` | Header mà resolver đọc. |
| **`allowFormEncodedBodyParameter`** | **`false`** | Không coi form parameter `access_token` là nguồn token. |
| **`allowUriQueryParameter`** | **`false`** | Không coi `?access_token=...` là nguồn token. |

Đây là lựa chọn thiên về an toàn, phù hợp với **RFC 6750 `2.1** (Authorization Request Header Field). RFC 6750 có mô tả những phương pháp truyền token khác, nhưng truyền trong URI query có rủi ro cao và **không được khuyến nghị**. Spring Security cố ý yêu cầu opt-in nếu muốn hỗ trợ.

### Khởi tạo bằng constructor

```java
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();

// Mặc định:
// - Đọc Authorization: Bearer <token>
// - Không lấy access_token từ form-urlencoded body
// - Không lấy access_token từ URI query parameter
```

### Ba request minh họa

**Hợp lệ ở nguồn mặc định:**

```http
GET /orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_EXAMPLE
```

**Mặc định không lấy token trong query:**

```http
GET /orders?access_token=opa_EXAMPLE HTTP/1.1
Host: orders.example.test
```

**Mặc định không lấy token trong form body:**

```http
POST /orders HTTP/1.1
Host: orders.example.test
Content-Type: application/x-www-form-urlencoded

access_token=opa_EXAMPLE&action=create
```

Ở hai ví dụ sau, nếu **không có header Bearer**, resolver mặc định trả **`null`**; endpoint được bảo vệ sẽ bị từ chối khi các rule yêu cầu authentication. **Không nên để Controller tự lấy token từ query/body để “chữa” lỗi 401**, vì như vậy bypass chính sách nguồn credential của filter.

## 4. Header Bearer theo RFC 6750: cú pháp và giới hạn

Theo RFC 6750, mẫu điển hình:

```http
Authorization: Bearer opa_RANDOM_ACCESS_TOKEN
```

Token là chuỗi credential, không phải JSON hoặc JWT bắt buộc. `DefaultBearerTokenResolver` kiểm **scheme Bearer** không phân biệt hoa/thường và kiểm phần token theo cú pháp được triển khai:

```text
Ví dụ hợp lý:
Authorization: Bearer abcDEF0123._~-+/
Authorization: bearer opa_random-123
Authorization: BEARER eyJhbGciOi...  (JWT nếu API dùng JWT)

Không phải Bearer:
Authorization: Basic dXNlcjpwYXNz

Cú pháp Bearer không hợp lệ:
Authorization: Bearer
Authorization: Bearer abc def
Authorization: Bearer abc?def
```

Tài liệu và source hiện hành cho thấy pattern khái niệm của resolver:

```regex
^Bearer (?<token>[A-Za-z0-9\-._~+/]+=*)$
```

**Lưu ý tương thích:** RFC 6750 cho phép **một hoặc nhiều dấu cách** (`1*SP`) sau Bearer, nhưng một số bản Spring Security hiện hành dùng regex có **đúng một dấu cách**. Khi Client gửi `Authorization: Bearer  token` (hai dấu cách), parser có thể từ chối `invalid_token` dù RFC cho phép cú pháp rộng hơn. Đây là **khác biệt implementation cần test theo phiên bản**, không phải lý do tự tạo parser nới lỏng trước khi đánh giá HTTP security và upgrade path.

### Không tự giải mã token ở resolver

Cả `abcDEF0123` và một chuỗi dạng JWT có thể được resolver lấy thành `String`. Việc lựa chọn **JWT decoder** hay **opaque introspector** được cấu hình ở authentication pipeline, **không dựa vào regex của resolver để nhận biết token type**.

## 5. Thuật toán giải quyết token trong `DefaultBearerTokenResolver`

Mô tả **theo hành vi triển khai Spring Security hiện hành**, không phải bản sao source:

```text
function resolve(request):
    headerToken = parseBearerFromConfiguredHeader(request)

    queryToken = null
    if allowUriQueryParameter AND request.method == GET:
        queryToken = read_access_token_query_parameter(request)

    bodyToken = null
    if allowFormEncodedBodyParameter
       AND contentType_is_application_x_www_form_urlencoded
       AND request.method != GET
       AND no_ambiguous_access_token_reference_in_query:
        bodyToken = read_access_token_body_parameter(request)

    token = choose_at_most_one(headerToken, queryToken, bodyToken)
    if multiple_sources_with_tokens:
        throw OAuth2AuthenticationException(invalid_request)
    if token_empty:
        throw OAuth2AuthenticationException(invalid_request)
    return token_or_null
```

Điểm then chốt: khi bật nguồn form/query, **resolver không nên “ưu tiên header nếu có, bỏ qua giá trị còn lại”** một cách âm thầm. Trong các trường hợp nguồn được bật và phát hiện **nhiều Bearer token**, implementation sẽ báo lỗi **`invalid_request`**.

Đặc biệt, **mặc định nguồn query/body đang tắt**, nên request có `Authorization: Bearer A` kèm `?access_token=B` vẫn có thể lấy A như bình thường; **điều đó không biến query thành nơi chứa token an toàn** vì URL chứa B có thể đã bị log. Muốn cấm mọi occurrence của `access_token` trong URL ngay cả khi resolver không sử dụng, cần thêm **request validation ở gateway/WAF/ứng dụng**.

### Vì sao không triển khai “tìm bất kỳ token ở bất kỳ nơi nào”?

- Token trong URL có thể lọt vào **access logs, browser history, bookmark, `Referer` hoặc analytics**.
- Token trong body có thể bị **request logging**, middleware form parsing hoặc body recording thu thập.
- Nhiều nguồn token gây **ambiguity**, dễ bị khai thác khi proxy, gateway và backend parse khác nhau.
- Cấu hình “hỗ trợ tất cả” làm tăng bề mặt bảo mật mà không mang lại giá trị cho phần lớn API hiện đại.

## 6. `null`, malformed Bearer và nguồn token không được hỗ trợ

Một bảng phân biệt những tình huống phổ biến:

| Request | Resolver mặc định | Giải thích |
|---|---|---|
| Không có `Authorization` | `null` | Không tìm thấy Bearer token. |
| `Authorization: Basic abc` | `null` | Không phải scheme Bearer; không có ý định parse như bearer. |
| `Authorization: Bearer goodTOKEN` | `"goodTOKEN"` | Có token có cú pháp được chấp nhận; **chưa xác minh active**. |
| `Authorization: bearer goodTOKEN` | `"goodTOKEN"` | Scheme case-insensitive. |
| `Authorization: Bearer` | Lỗi cú pháp token | Có scheme Bearer nhưng không có token đúng grammar. |
| `Authorization: Bearer bad?token` | Lỗi cú pháp token | Ký tự `?` không hợp lệ ở vị trí này. |
| Chỉ `?access_token=goodTOKEN` | `null` | Query disabled by default. |
| Chỉ POST form `access_token=goodTOKEN` | `null` | Form disabled by default. |
| Header Bearer A + query B, query disabled | `A` | Nguồn query không được xét; **URL chứa B vẫn có rủi ro lộ**. |
| Header Bearer A + query B, query enabled | Lỗi `invalid_request` | Hai nguồn credential được nhận diện. |
| Header Bearer A + form B, form enabled | Lỗi `invalid_request` | Hai nguồn token được nhận diện nếu request phù hợp điều kiện form. |

**Các dòng “lỗi” trên có thể thành HTTP status khác nhau tùy filter/entry point và chính sách ứng dụng**. Không được suy ra một chuỗi thiếu/malformed luôn dẫn tới cùng HTTP status ở mọi cấu hình. Test nên assert **loại lỗi từ resolver** và **HTTP behavior từ filter chain** riêng.

### Không có token thì filter làm gì?

Nếu resolver trả `null`, `BearerTokenAuthenticationFilter` thường **cho request đi tiếp trong filter chain mà không tạo Bearer authentication**. Sau đó:

- `permitAll()` có thể cho phép health check/public endpoint.
- `authenticated()` có thể yêu cầu một authentication mechanism khác hoặc trả 401.
- Một request đang có **session/cookie authentication** có thể được xử lý theo cấu hình khác; không tuyên bố mọi request không có Bearer token đều mặc định bị 401.

**Resolver quyết định “có Bearer credential để thử xác thực”, không quyết định cuối cùng “endpoint có được phép”.**

## 7. Cấu hình `SecurityFilterChain` không sửa resolver mặc định

Với Spring Boot Servlet Resource Server nhận **opaque access token**, cấu hình cơ bản:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
}
```

`application.yml` cho introspection:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH_INTROSPECTION_URI}
          client-id: ${OAUTH_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}
```

Và chuỗi bảo mật:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersSecurityConfig {

    @Bean
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()));

        return http.build();
    }
}
```

**Không cần tự viết resolver bean cho cấu hình tiêu chuẩn.** Chế độ mặc định sử dụng `Authorization: Bearer` và không mở nguồn query/form. AS introspection URI, `client-id` và `client-secret` là cấu hình **RS→AS**, không liên quan tới nơi Client đặt Bearer token trong request.

### Không bỏ qua CSRF tùy tiện

Đây là API stateless dùng Bearer header trong ví dụ. Nếu ứng dụng còn dùng cookie tự động gắn/session để xác thực, phải đánh giá **CSRF** theo các cơ chế đó, không mặc định mọi API OAuth đều có thể tắt CSRF mà không cần threat model.

### Scope chưa đủ là authorization

`hasAuthority("SCOPE_orders:read")` chỉ kiểm scope; `GET /orders/42` còn cần **ownership/tenant/ACL** để biết user có quyền với đơn hàng 42 không. Resolver không liên quan trực tiếp tới kiểm này.

## 8. Tùy chỉnh header bằng `setBearerTokenHeaderName`

Trong một số hệ thống legacy hoặc gateway, token được đưa qua một HTTP header khác, chẳng hạn `Proxy-Authorization`. Spring cho phép cấu hình tên header:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

@Bean
BearerTokenResolver bearerTokenResolver() {
    DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
    resolver.setBearerTokenHeaderName(HttpHeaders.PROXY_AUTHORIZATION);
    return resolver;
}
```

**Đây là fragment bean**, giả định có `@Bean` import `org.springframework.context.annotation.Bean`. `Proxy-Authorization` chứa **scheme Bearer** theo cú pháp mà `DefaultBearerTokenResolver` mong đợi, ví dụ:

```http
GET /orders HTTP/1.1
Host: orders.internal.example.test
Proxy-Authorization: Bearer opa_EXAMPLE
```

Sau khi đổi header, **`Authorization` không còn là nguồn được resolver này kiểm** (trừ khi có logic riêng). Vì vậy, thay đổi phải đi kèm **contract giữa Client/proxy/backend** và migration tests.

### Ranh giới tin cậy

Nếu API công khai trực tiếp chấp nhận `Proxy-Authorization` hoặc header custom do người dùng gửi, header đó **không tự đáng tin hơn `Authorization`**. Proxy/Gateway cần:

1. Bảo vệ ingress bằng TLS; strip credential/header do bên ngoài không được phép điều khiển.
2. Chỉ chèn header nội bộ khi đã xác thực nguồn và có route policy.
3. Chặn gọi trực tiếp backend hoặc bắt backend tự xác thực theo cơ chế phù hợp.
4. Không ghi raw header vào log/trace, dù header tên “nội bộ”.

**Không nên đổi header chỉ để tránh hệ thống logging nhìn thấy `Authorization`**, nếu request logging vẫn ghi mọi custom header. Cách đúng là redaction/secret handling có kiểm soát.

## 9. Cấu hình resolver rõ ràng qua OAuth2 Resource Server DSL

Với Spring Security Servlet DSL, có thể truyền `BearerTokenResolver` trực tiếp:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpHeaders;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain resourceServerChain(HttpSecurity http) throws Exception {
    DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
    resolver.setBearerTokenHeaderName(HttpHeaders.AUTHORIZATION);

    http.authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2
            .bearerTokenResolver(resolver)
            .opaqueToken(Customizer.withDefaults()));

    return http.build();
}
```

Ví dụ chủ ý cấu hình **cùng giá trị mặc định** để chỉ ra extension point. Trong production, nếu không cần thay, hãy **bỏ đoạn tạo resolver** để giảm cấu hình dư thừa. Những ví dụ `SecurityFilterChain` trong bài là **các phương án độc lập**, không phải chỉ dẫn tạo nhiều chain match `anyRequest` trong cùng ứng dụng.

### Cấu hình bằng bean hay truyền trong DSL?

| Cách làm | Ưu điểm | Kiểm cần có |
|---|---|---|
| Dùng mặc định, không khai báo resolver | Ít cấu hình nhất, phù hợp đa số APIs. | Test header Bearer và query/body bị từ chối theo policy. |
| Khai báo bean `BearerTokenResolver` | Có thể tái dùng và inject để test. | Xác nhận Spring Security chain đang dùng đúng bean. |
| Truyền resolver qua `.bearerTokenResolver(...)` | Thể hiện explicit resolver của chain. | Không dùng nhiều chain trùng matcher, không quên opaque/JWT configuration. |
| Custom `BearerTokenResolver` implementation | Xử lý giao thức nguồn credential đặc biệt. | Phải test trùng token, HTTP header ambiguity và lỗi cú pháp. |

**Với nhiều security chains**, phải chỉ định đúng request matcher/order; một resolver an toàn ở chain A không bảo vệ các request bị chain B xử lý hoặc route bị bypass.

## 10. Bật đọc `access_token` trong form body: khi nào và vì sao nên hạn chế?

Spring Security có setter:

```java
DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
resolver.setAllowFormEncodedBodyParameter(true);
```

Khi bật, resolver có thể lấy `access_token` từ **`application/x-www-form-urlencoded` request body** ở method không phải GET, theo các điều kiện implementation. Ví dụ:

```http
POST /orders HTTP/1.1
Host: orders.example.test
Content-Type: application/x-www-form-urlencoded

access_token=opa_EXAMPLE&product_id=42
```

**Đây là đường truyền legacy/opt-in, không phải lựa chọn nên khuyến nghị cho API mới.** RFC 6750 đặt điều kiện cụ thể cho form-encoded body, bao gồm method phù hợp, content type và giới hạn cách sử dụng; thực tế phải bảo đảm gateway/proxy/application không parse `access_token` từ một nguồn khác hoặc log body ngoài ý muốn.

### Các điều kiện cần test

| Trường hợp | Hành vi cần quan sát |
|---|---|
| POST với `Content-Type: application/x-www-form-urlencoded`, không có header, có một `access_token`. | Khi form enabled và request đúng điều kiện, resolver có thể trả token form. |
| GET với `access_token` query, chỉ bật form body. | **Không** được coi query là form body. |
| POST JSON `{"access_token":"A"}`. | Resolver mặc định **không** tự parse JSON thành bearer token. |
| POST form + header Bearer khác token. | Khi cả hai được nhận diện, resolver báo `invalid_request` vì nhiều nguồn. |
| Form chứa nhiều `access_token`. | Không được âm thầm chọn một trong nhiều token có thể xung đột. |
| Query có chuỗi `access_token` cùng form body. | Cần test theo implementation/version; không dùng query làm cách override body. |

**Bảo mật:** mặc dù token trong form body không xuất hiện trực tiếp trên URL, **request body logs/APM, reverse proxies hoặc server middleware** vẫn có thể ghi lại. Chỉ bật nếu một Client bắt buộc dùng hình thức đó và đã có controls phù hợp; ưu tiên chuyển Client sang `Authorization` header.

## 11. Bật đọc token trong URI query: vì sao không khuyến nghị?

API setter:

```java
DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
resolver.setAllowUriQueryParameter(true);
```

Khi bật, resolver có thể lấy `access_token` từ **URI query parameter** của HTTP GET theo cách implementation hiện hành. Ví dụ:

```http
GET /orders?access_token=opa_EXAMPLE HTTP/1.1
Host: orders.example.test
```

**Không dùng cấu hình này như mặc định an toàn cho production**. Raw token nằm trong URL nên có thể xuất hiện ở:

- Browser history, bookmark, clipboard, screenshot và đường link chia sẻ.
- Reverse proxy, CDN, WAF và server access log.
- HTTP `Referer` trong các điều kiện chính sách nhất định.
- Web analytics, error reporting, APM, session replay hoặc link preview.
- Các tầng cache dùng URL làm key hoặc telemetry.

**HTTPS không ngăn bên kết thúc TLS ghi URL vào log**. `Cache-Control: no-store` không tự xóa browser history. `Referrer-Policy: no-referrer` giảm một kênh lộ nhưng không bảo vệ URL đã được copy/log.

### Đọc query không tương đương `Authorization` header

| Đặc điểm | Authorization header | Query parameter |
|---|---|---|
| Có trong URL browser/share? | Không do URL semantics. | **Có**. |
| Có thể bị proxy log? | Có nếu logging header thiếu redaction. | Có, thường qua request-target. |
| Hỗ trợ mặc định bởi Spring resolver? | **Có**. | **Không**. |
| Có thể truyền sai origin qua link? | Phụ thuộc HTTP Client/header forwarding. | Dễ bị vô tình chia sẻ cùng URL. |
| Khuyến nghị cho API hiện đại? | **Ưu tiên**. | **Tránh**, trừ ngoại lệ rủi ro được chấp thuận. |

Nếu một Client đang dùng URL chứa token, giải pháp dài hạn là **đổi luồng Client sang header**, không chỉ bật `setAllowUriQueryParameter(true)`.

## 12. Nhiều token trong một request: ambiguity và `invalid_request`

RFC 6750 yêu cầu Client **không sử dụng nhiều phương pháp truyền Bearer token cùng một request**. Khi mở thêm nguồn, đây là lớp lỗi quan trọng phải chủ động test.

### Header và query cùng tồn tại

```http
GET /orders?access_token=TOKEN_B HTTP/1.1
Host: orders.example.test
Authorization: Bearer TOKEN_A
```

**Mặc định:** query không được dùng; resolver có thể trả `TOKEN_A`.  
**Khi query enabled:** cả `TOKEN_A` và `TOKEN_B` được nhận diện → lỗi `invalid_request` do nhiều nguồn.

### Header và form cùng tồn tại

```http
POST /orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer TOKEN_A
Content-Type: application/x-www-form-urlencoded

access_token=TOKEN_B
```

Khi form enabled và thỏa điều kiện của resolver, sự có mặt của cả hai nguồn sẽ làm request bị từ chối. Ngay cả khi `TOKEN_A == TOKEN_B`, **trình bày lặp credential bằng nhiều phương pháp** vẫn là vấn đề ambiguity; không nên hợp nhất rồi cho qua.

### Duplicate headers và request smuggling

Một proxy có thể cho phép nhiều dòng `Authorization` hoặc hợp nhất header khác cách backend. Tùy Servlet container, `request.getHeader("Authorization")` có thể trả **một** giá trị trong số các giá trị nhận được. **Không được khẳng định resolver mặc định luôn phát hiện mọi duplicate Authorization header từ mọi proxy/container.**

Để giảm rủi ro **HTTP parser disagreement / credential ambiguity**:

1. Chuẩn hóa HTTP tại edge, giới hạn **một header Authorization** hoặc từ chối các request mơ hồ.
2. Đồng nhất chính sách parse và redirect/rewrite giữa CDN, API Gateway và backend.
3. Không tin header identity/credential do Internet tự khai nếu gateway tạo header nội bộ.
4. Test duplicate headers, comma-joined values, whitespace và `access_token` trùng lặp **tại đường HTTP thực**, không chỉ unit test Servlet mock.

**Không tự tạo logic “ưu tiên token đầu tiên”** ở custom resolver nếu nhiều nguồn cùng hợp lệ mà không có policy rõ ràng; đó là chỗ dễ phát sinh bypass khi downstream và upstream không thống nhất.

## 13. Khi cần custom header chứa token trần

`DefaultBearerTokenResolver#setBearerTokenHeaderName` đổi **tên header**, nhưng vẫn mong giá trị theo cú pháp **`Bearer <token>`**. Nếu một hệ thống nội bộ dùng header có **giá trị là raw token không kèm scheme**, có thể cân nhắc **`HeaderBearerTokenResolver`** theo API hỗ trợ hoặc tự tạo `BearerTokenResolver` có kiểm thử.

Ví dụ dùng header chuyên biệt:

```http
GET /orders HTTP/1.1
Host: orders.internal.example.test
X-Internal-Access-Token: opa_EXAMPLE
```

**Không nên áp dụng cấu hình này cho request công khai nếu không có lý do thật.** Header không phải chứng cứ danh tính. Một caller Internet có thể tự gửi `X-Internal-Access-Token` hoặc `X-Verified-User` nếu gateway không strip. Nếu là private header do reverse proxy phát, backend phải có **service identity/mTLS, header sanitation và chặn direct ingress**.

### Custom resolver minh họa: kiểm nguồn tin cậy trước

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;

// Ví dụ khái niệm. Chỉ dùng ở backend KHÔNG nhận request Internet trực tiếp,
// và header được ghi lại bởi gateway đã được xác thực. Đừng copy vào public API.
public final class TrustedGatewayTokenResolver implements BearerTokenResolver {
    private final BearerTokenResolver fallback;

    public TrustedGatewayTokenResolver(BearerTokenResolver fallback) {
        this.fallback = fallback;
    }

    @Override
    public String resolve(HttpServletRequest request) {
        // Đừng tin chỉ một header "X-Gateway-Verified: true" từ caller.
        // Gateway trust phải được xác minh bằng kênh nội bộ/mTLS
        // và security boundary trước khi vào đây.
        return fallback.resolve(request);
    }
}
```

Ví dụ này **cố ý không triển khai** cơ chế chấp nhận raw custom token, vì chỉ kiểm header `X-Trusted-*` tự khai sẽ tạo lỗ hổng. Muốn làm custom resolver thật cần xác thực nguồn ở tầng kết nối trước, chuẩn hóa header và kiểm trường hợp nhiều nguồn; trong đa số API không cần làm.

## 14. Spring Security 7.x: thêm tầng `BearerTokenAuthenticationConverter`

Ở Spring Security Servlet hiện đại, `BearerTokenAuthenticationFilter` cần biến request thành `BearerTokenAuthenticationToken` trước khi gọi `AuthenticationManager`.

Hai lớp dễ nhầm:

| Lớp | Nhiệm vụ |
|---|---|
| **`DefaultBearerTokenResolver`** | Lấy **chuỗi token** từ một `HttpServletRequest`. |
| **`BearerTokenAuthenticationConverter`** (Servlet web authentication) | Dùng resolver để chuyển HTTP request thành một **`Authentication` request** trước khi gửi manager. |
| **`OpaqueTokenAuthenticationConverter`** (introspection) | Sau khi opaque token được xác minh, chuyển token + principal thành **Authentication kết quả**. |

Trong **Spring Security 7.x**, việc **gọi trực tiếp** `BearerTokenAuthenticationFilter#setBearerTokenResolver` hoặc `setAuthenticationDetailsSource` được đánh dấu **deprecated** để chuyển sang cấu hình `BearerTokenAuthenticationConverter`. **Resource Server DSL xử lý phần lớn trường hợp**; không cần tự lắp filter.

### Khi phải cấu hình filter thủ công

Theo hướng migration 7.x, có thể dùng:

```java
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.authentication.BearerTokenAuthenticationConverter;
import org.springframework.security.oauth2.server.resource.web.authentication.BearerTokenAuthenticationFilter;

public final class FilterWiringExample {
    // AuthenticationManager do Spring Security/app cung cấp và quản lý.
    static BearerTokenAuthenticationFilter createFilter(
            AuthenticationManager manager) {
        DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
        BearerTokenAuthenticationConverter converter =
                new BearerTokenAuthenticationConverter();
        converter.setBearerTokenResolver(resolver);

        return new BearerTokenAuthenticationFilter(manager, converter);
    }
}
```

Đây là **ví dụ lắp filter thủ công cho Spring Security 7.x**; `AuthenticationManager` vẫn phải được cung cấp từ cấu hình ứng dụng đáng tin. Không nên tự lắp filter cho một Spring Boot app thông thường. Nếu dùng DSL, cấu hình `oauth2ResourceServer(...bearerTokenResolver(...))` để framework quản lý migration theo version.

### Servlet và WebFlux không dùng chung resolver

`DefaultBearerTokenResolver` nhận `jakarta.servlet.http.HttpServletRequest`. Reactive WebFlux dùng `ServerBearerTokenAuthenticationConverter` nhận `ServerWebExchange`. Đừng truyền Servlet resolver vào reactive security chain rồi kỳ vọng có thể đọc token từ một `Mono<Authentication>` mà không tương thích API.

## 15. Resolver không phải introspector, không phải decoder

Một ứng dụng có thể chạy **opaque token**:

```text
HTTP Authorization header
  -> DefaultBearerTokenResolver
  -> BearerTokenAuthenticationToken
  -> OpaqueTokenAuthenticationProvider
  -> OpaqueTokenIntrospector / AS
  -> BearerTokenAuthentication
```

Hoặc **JWT access token**:

```text
HTTP Authorization header
  -> DefaultBearerTokenResolver
  -> BearerTokenAuthenticationToken
  -> JwtAuthenticationProvider
  -> JwtDecoder / key material + claim validation
  -> JwtAuthenticationToken
```

**Cùng một resolver**, nhưng **authentication provider khác**. Resolver không dựa vào dấu chấm `.` trong token để tự chọn JWT hay opaque, và cũng không biết JWT có signature/claims đúng hay không.

### Luồng opaque phải kiểm gì sau resolver?

AS introspection có thể trả:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["api://orders"],
  "sub": "user-demo-123",
  "exp": 2000000600
}
```

RS vẫn cần:

1. AS/issuer/tenant đáng tin; request tới introspection endpoint HTTPS với RS credential riêng.
2. `active` đúng Boolean `true`; không coi HTTP 200 là active.
3. `aud` **exact-match** audience của RS đích.
4. `scope` đáp ứng route/action; `SCOPE_orders:read` không tương đương quyền trên mọi order.
5. Token chưa hết hạn, chưa bị thu hồi, theo AS state và cache policy.
6. Subject/tenant có quyền với object cụ thể.
7. Sender binding DPoP/mTLS nếu token được ràng buộc khóa.

**Giữ nguyên source của token** không làm các bước xác minh này tự động đúng. Cấu hình header và authorization đều cần integration test.

## 16. HTTP lỗi từ resolver, filter và AS: phân biệt rõ

| Điểm phát hiện | Vấn đề | Hướng xử lý |
|---|---|---|
| Resolver | Header Bearer sai cú pháp. | Throw OAuth2AuthenticationException, challenge/error theo filter. |
| Resolver | Hai phương pháp truyền token cùng tồn tại khi được bật. | `invalid_request`, thường HTTP 400 theo RFC 6750 semantics và entry point. |
| Filter/authorization | Không có token, endpoint yêu cầu xác thực. | Thường 401 với Bearer challenge. |
| Provider/introspector | Token unknown/expired/revoked, `active:false`. | 401 `invalid_token` theo cấu hình. |
| Authorization | Token hợp lệ nhưng thiếu scope. | Thường 403 `insufficient_scope`. |
| Domain authorization | Thiếu ownership/tenant permission. | 403 hoặc 404 theo policy chống information disclosure. |
| AS introspection dependency | Timeout, TLS lỗi, AS trả 5xx. | **Fail closed**; có thể dùng 503 nếu được cấu hình đúng, không tự cho qua. |

Ví dụ challenge:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Ví dụ lỗi nhiều nguồn token:

```http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer error="invalid_request"
```

Hai response chỉ **minh họa** kết quả theo RFC/entry point; `realm`/`error_description`, HTTP status và cách wrap exception phải được kiểm với **Spring Security version và security chain thật**.

### Không log raw token trong exception

Khi Bearer header malformed hoặc token không được chấp nhận, tránh exception message dạng:

```text
Invalid token "opa_REAL_TOKEN_SECRET" for user linh.nguyen
```

Thay bằng outcome phân loại như `bearer_header_malformed`, `multiple_token_sources`, `invalid_token` và request ID riêng. **Không đưa raw bearer token hoặc username/email vào log/error body**.

## 17. Unit test `DefaultBearerTokenResolver` với Spring Mock Servlet

Với `spring-security-test`/Spring Test theo phiên bản tương thích, có thể dùng `MockHttpServletRequest` để kiểm hành vi resolver không cần chạy AS.

### Test mặc định chỉ đọc header

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

class DefaultBearerTokenResolverTest {
    private final DefaultBearerTokenResolver resolver =
            new DefaultBearerTokenResolver();

    @Test
    void readsAuthorizationBearerHeader() {
        MockHttpServletRequest request =
                new MockHttpServletRequest("GET", "/orders");
        request.addHeader("Authorization", "Bearer opa_DEMO_TOKEN");

        assertEquals("opa_DEMO_TOKEN", resolver.resolve(request));
    }

    @Test
    void ignoresUnconfiguredQueryParameter() {
        MockHttpServletRequest request =
                new MockHttpServletRequest("GET", "/orders");
        request.setQueryString("access_token=opa_DEMO_QUERY");
        request.setParameter("access_token", "opa_DEMO_QUERY");

        assertNull(resolver.resolve(request));
    }

    @Test
    void ignoresBasicCredentials() {
        MockHttpServletRequest request =
                new MockHttpServletRequest("GET", "/orders");
        request.addHeader("Authorization", "Basic ZGVtbzpwYXNz");

        assertNull(resolver.resolve(request));
    }
}
```

Chú ý: `MockHttpServletRequest` là **mock**, không mô phỏng đầy đủ mọi hành vi parser HTTP thực. Các bài test này chỉ xác nhận resolver trả token hay `null` trong bối cảnh mock.

### Test header malformed

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

class MalformedBearerHeaderTest {
    @Test
    void rejectsMalformedHeader() {
        var resolver = new DefaultBearerTokenResolver();
        var request = new MockHttpServletRequest("GET", "/orders");
        request.addHeader("Authorization", "Bearer invalid?token");

        assertThrows(OAuth2AuthenticationException.class,
                () -> resolver.resolve(request));
    }
}
```

**Test class cụ thể hoặc `BearerTokenError` có thể thay đổi chi tiết theo version.** Test hành vi API theo hợp đồng và kiểm phần HTTP `WWW-Authenticate` ở integration test; không dựa hoàn toàn vào tên một private helper.

## 18. Unit test form/query opt-in và xung đột token

### Query enabled

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

class QueryTokenResolverTest {
    @Test
    void readsQueryOnlyWhenEnabled() {
        var resolver = new DefaultBearerTokenResolver();
        resolver.setAllowUriQueryParameter(true);

        var request = new MockHttpServletRequest("GET", "/orders");
        request.setQueryString("access_token=opa_TEST_QUERY");
        request.setParameter("access_token", "opa_TEST_QUERY");

        assertEquals("opa_TEST_QUERY", resolver.resolve(request));
    }
}
```

**Chỉ viết test này khi một hệ thống legacy cần chứng minh hành vi của opt-in.** Nó **không phải khuyến nghị bật query token** cho production.

### Form body enabled

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

class FormTokenResolverTest {
    @Test
    void readsFormTokenWhenExplicitlyAllowed() {
        var resolver = new DefaultBearerTokenResolver();
        resolver.setAllowFormEncodedBodyParameter(true);

        var request = new MockHttpServletRequest("POST", "/orders");
        request.setContentType("application/x-www-form-urlencoded");
        request.setParameter("access_token", "opa_TEST_FORM");

        assertEquals("opa_TEST_FORM", resolver.resolve(request));
    }
}
```

### Hai nguồn token phải bị từ chối

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

class ConflictingBearerTokenTest {
    @Test
    void rejectsHeaderAndQuery() {
        var resolver = new DefaultBearerTokenResolver();
        resolver.setAllowUriQueryParameter(true);

        var request = new MockHttpServletRequest("GET", "/orders");
        request.addHeader("Authorization", "Bearer TOKEN_A");
        request.setQueryString("access_token=TOKEN_B");
        request.setParameter("access_token", "TOKEN_B");

        OAuth2AuthenticationException ex = assertThrows(
                OAuth2AuthenticationException.class,
                () -> resolver.resolve(request));
        assertEquals("invalid_request", ex.getError().getErrorCode());
    }
}
```

**Bài test xung đột nguồn chỉ có ý nghĩa khi nguồn thứ hai được bật.** Mặc định query/form disabled, nên phải có **policy riêng ở edge** nếu muốn từ chối mọi URL chứa `access_token` dù resolver chỉ sử dụng Bearer header.

## 19. Integration tests: filter và AuthenticationManager

**Unit test resolver chưa đủ** để kết luận API thực sự an toàn. Một integration test với `MockMvc` và security filter chain cần kiểm:

- Khi không có token, route protected trả **401** theo cấu hình.
- Khi có Bearer token cú pháp đúng, filter tạo `BearerTokenAuthenticationToken` và authentication provider được gọi.
- Với opaque token, `OpaqueTokenIntrospector` thực sự được sử dụng và AS/test introspector phân loại `active:true/false`.
- Scope chính xác tạo `SCOPE_...` authority và `403` với scope thiếu.
- Token đúng scope nhưng sai audience/tenant/object vẫn bị từ chối bởi các policy tương ứng.
- Header malformed, nhiều nguồn được bật, duplicate headers và query/body parameter pollution có phản hồi được kiểm soát.
- AS timeout/revocation/cache stale không tạo authenticated principal giả.

### Ví dụ kiểm filter với fake introspector

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrdersFilterIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void noBearerTokenOnProtectedRouteIsUnauthorized() throws Exception {
        mvc.perform(get("/orders/42"))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void queryOnlyDoesNotAuthenticateByDefault() throws Exception {
        mvc.perform(get("/orders/42")
                .queryParam("access_token", "opa_TEST_QUERY"))
                .andExpect(status().isUnauthorized());
    }
}
```

**Đây là ví dụ tích hợp cần một Spring Boot test application có security chain bảo vệ `/orders/**`**. Nếu test context có session authentication, custom chain, path matcher khác hoặc `permitAll`, kết quả có thể khác. Test phải kiểm và khóa cấu hình ngữ cảnh, không mặc nhiên đúng trong mọi ứng dụng.

### Đừng ghi canary token thật

Dùng token fixture không có quyền thật và **không log** header `Authorization`, request body hoặc URI chứa token. Với tests cần mô phỏng rò token ở URL, dùng **canary giả** trong môi trường được kiểm soát rồi assert logging redaction.

## 20. Ma trận kiểm thử acceptance đầy đủ

| ID | Dạng request / cấu hình | Kỳ vọng |
|---|---|---|
| **R01** | Header `Authorization: Bearer A`, default. | Resolver trả A, authentication pipeline tiếp tục. |
| **R02** | Header `Authorization: bearer A`. | Scheme không phân biệt chữ hoa/thường. |
| **R03** | Không có header Bearer. | Resolver trả `null`. |
| **R04** | Header `Authorization: Basic X`. | Resolver không xem như Bearer token. |
| **R05** | Header `Authorization: Bearer` không có token. | Lỗi Bearer malformed, không authentication thành công. |
| **R06** | Header Bearer chứa ký tự `?` không phù hợp grammar. | Resolver từ chối. |
| **R07** | Nhiều whitespace sau Bearer. | Test theo version/grammar; không giả định mọi implementation đều giống RFC. |
| **R08** | Chỉ query `?access_token=A`, default. | Không lấy token từ query. |
| **R09** | Chỉ form `access_token=A`, default. | Không lấy token từ body. |
| **R10** | GET query `access_token=A`, query enabled. | Lấy A nếu hợp lệ; cấu hình legacy có lý do/kiểm soát. |
| **R11** | POST form-urlencoded token A, form enabled. | Lấy A nếu đáp ứng điều kiện. |
| **R12** | POST JSON body chứa `access_token`. | Không tự parse JSON làm nguồn Bearer. |
| **R13** | Header A + query B khi query enabled. | `invalid_request` do nhiều nguồn. |
| **R14** | Header A + form B khi form enabled. | `invalid_request` do nhiều nguồn. |
| **R15** | Hai `access_token` query parameters khi query enabled. | Không chọn ngẫu nhiên một token, request bị từ chối. |
| **R16** | Duplicate Authorization headers ở edge. | Policy của gateway/container rõ, không có credential ambiguity. |
| **R17** | Dùng custom `Proxy-Authorization` với scheme Bearer. | Resolver chỉ đọc header đã cấu hình. |
| **R18** | Custom header từ Internet giả nguồn gateway. | Không được tin nếu thiếu authenticated trust boundary. |
| **R19** | Token A được trích, introspection `active:false`. | Protected API từ chối; resolver không tự cho qua. |
| **R20** | Token A active nhưng `aud` sai. | RS từ chối theo policy. |
| **R21** | Token A active nhưng thiếu scope. | Authorization từ chối, không thực hiện side effect. |
| **R22** | Token A đúng scope nhưng order thuộc user khác. | Object authorization từ chối. |
| **R23** | AS timeout, không có cache hợp lệ. | Fail closed, không trả dữ liệu. |
| **R24** | Token A revoked nhưng cache còn active. | Độ trễ từ chối nằm trong SLA đã phê duyệt. |
| **R25** | DPoP-bound token thiếu proof. | Route yêu cầu sender binding không cho qua dạng Bearer. |
| **R26** | Log/APM chứa raw `Authorization`. | Phát hiện lộ và redaction; không để token trong telemetry thông thường. |

### Test theo phiên bản thực chạy

Khi nâng Spring Security 6.5 → 7.x, kiểm:

1. Source của `DefaultBearerTokenResolver` có thay parsing pattern/HTTP grammar không?
2. `BearerTokenAuthenticationFilter` sử dụng converter/resolver nào và các setter nào đã deprecated?
3. `WWW-Authenticate` và HTTP 400/401/403 có thay đổi khi malformed/multiple/invalid token?
4. Những chain nào nhận request và resolver nào được lắp vào chúng?
5. Có thay đổi về Servlet container, header normalization hoặc API Gateway gây parser disagreement không?

Không dùng một unit test mock để tuyên bố đã bao phủ hoàn toàn **HTTP request smuggling, double headers và real proxy behavior**; các kịch bản đó cần integration tests ở ingress thực.

## 21. Bảo mật credential khi resolver hoạt động

Mặc dù resolver chỉ làm nhiệm vụ trích xuất, nó đang chạm vào **raw access token**, tức là dữ liệu cực kỳ nhạy cảm.

### Đường lộ phổ biến

| Nguồn | Rủi ro | Biện pháp |
|---|---|---|
| HTTP request logging/filter debug | In nguyên `Authorization`. | Redact header trước log, tách request ID. |
| Gateway/proxy access log | Token trong `?access_token`/path. | Không truyền token qua URL; chặn/redact URL nhạy cảm. |
| Error handler | Log raw token trong exception. | Không đưa token vào message/client response. |
| APM/distributed tracing | Thu headers/body/URI. | Allowlists và secret scrubbing. |
| Custom resolver | Ghi token debug hoặc copy vào request attribute. | Không log/forward token tùy tiện; giữ raw credential trong phạm vi tối thiểu. |
| Browser redirect | Gắn token vào `Location`/link. | Dùng Authorization header; không đưa token vào URL. |
| Token propagation xuống service khác | Chuyển Bearer token tới audience không phù hợp. | Kiểm audience, dùng token exchange hoặc service credential theo policy. |

### Không nhầm `Cache-Control` với history

`Cache-Control: no-store` kiểm HTTP response caching theo semantics; nó **không xóa browser history**, URL đã gửi hoặc log. `Referrer-Policy` giảm một kênh lộ URL nhưng **không bù lại việc bật query token**.

### Token bị lộ vẫn có thể hợp lệ

Một **opaque bearer token** bị lộ có thể được RS introspect và thấy `active:true`. Resolver không biết người đang trình token là Client ban đầu. Giảm rủi ro bằng **thời hạn hợp lý, scope/audience hẹp, revocation, bảo vệ secret và sender-constrained access tokens** nếu threat model cần.

## 22. DPoP, mTLS và giới hạn của “Bearer resolver”

`DefaultBearerTokenResolver` được thiết kế để nhận **Bearer scheme**. Nó không phải một DPoP proof verifier hoặc mTLS certificate verifier.

### DPoP-bound access token

Với **RFC 9449**, token có thể được ràng buộc với `cnf.jkt` và Client gửi:

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Authorization: DPoP opa_DPOP_BOUND_TOKEN
DPoP: SIGNED_HEADER.SIGNED_PAYLOAD.SIGNED_SIGNATURE
```

**Không giả định `DefaultBearerTokenResolver` tự đọc scheme `DPoP` hoặc tự kiểm DPoP JWT proof.** Một DPoP-aware pipeline cần xác minh chữ ký, `htm`/`htu`/`iat`/`ath`/`jti` và sender-key binding theo profile, cùng chống replay.

### mTLS-bound access token

Với **RFC 8705**, RS phải xác minh chứng chỉ Client TLS và so thumbprint với metadata binding, ví dụ `cnf["x5t#S256"]`. Resolver Bearer có thể lấy chuỗi token, **nhưng việc kiểm mTLS binding là bước khác**; không tin một header `X-Client-Cert` do Internet tự khai.

**Nếu route bắt buộc sender-constrained token, không fallback sang Bearer thuần** khi thiếu proof/chứng chỉ. Bật một resolver khác không đồng nghĩa RS đã hoàn tất token-binding validation.

## 23. Những anti-pattern cần tránh

| Anti-pattern | Hậu quả | Cách sửa |
|---|---|---|
| Viết `request.getParameter("access_token")` trong Controller để “hỗ trợ token”. | Bỏ chính sách nguồn credential của filter, dễ lộ URL. | Dùng Bearer header và resolver theo security chain. |
| Mặc định bật query token cho mọi API. | Browser history, logs, `Referer` và link share lộ credential. | Giữ `setAllowUriQueryParameter(false)`. |
| Mặc định bật form token dù Client đã dùng header. | Tăng bề mặt logging và credential ambiguity. | Giữ form disabled trừ ngoại lệ cần thiết. |
| Ghép token từ header và query rồi chọn “ưu tiên header”. | Parser discrepancy, có thể bypass khi upstream chọn khác. | Từ chối nhiều nguồn được công nhận. |
| Tin duplicate Authorization headers luôn bị resolver chặn. | Proxy/container có thể chọn một giá trị. | Chuẩn hóa/từ chối ambiguous headers ở ingress. |
| Dùng `setBearerTokenHeaderName` như bằng chứng header nội bộ tin cậy. | Caller giả header để vượt gateway. | mTLS/service identity và strip/overwrite headers. |
| Tự coi resolver trả String là token active. | Cho token bất kỳ vào API. | Xác thực qua provider/introspector/decoder. |
| Kiểm JWT/opaque bằng regex của resolver. | Nhầm cú pháp và tính hợp lệ. | Chọn đúng provider + AS/JWK validation. |
| Dùng `Basic` header mà mong resolver nhận làm Bearer. | Không được trích token theo mặc định. | Đúng `Authorization: Bearer`. |
| Bắt `OAuth2AuthenticationException` rồi trả principal success. | Fail open. | Không cấp quyền cho lỗi parse/authentication. |
| Chỉ kiểm `active:true`, không kiểm `aud`/scope/tenant. | Token của API khác được dùng sai nơi. | Authorization theo RS/route/object. |
| Ghi `request.getHeader("Authorization")` vào debug log. | Raw token bị lưu lâu dài. | Redaction/allowlist log fields. |
| Dùng Servlet `DefaultBearerTokenResolver` trong WebFlux. | Sai API/reactive pipeline. | `ServerBearerTokenAuthenticationConverter`. |
| Thêm nhiều `SecurityFilterChain` trùng matcher không rõ order. | Có route đi qua chain không mong muốn. | Test matcher/order và bảo vệ mọi route. |
| Tin status 400/401 bất kể config. | Tests dễ sai, clients xử lý lỗi nhầm. | Verify HTTP entry point và `WWW-Authenticate` end-to-end. |
| Chỉ kiểm MockServlet mà bỏ proxy/gateway. | Không phát hiện header normalization, smuggling, ambiguity. | HTTP integration tests tại ingress thật. |

## 24. Checklist đưa Resolver mặc định vào production

1. **Xác định đúng class:** Servlet `DefaultBearerTokenResolver` triển khai `BearerTokenResolver`; từ Spring Security 5.1, hiện diện ở Resource Server filter pipeline.
2. **Giữ nguồn mặc định:** `Authorization: Bearer`; form-urlencoded và query `access_token` **disabled** trừ khi có nhu cầu đã được đánh giá.
3. **Phân biệt `String`, `null` và exception** từ `resolve`; resolver không xác minh token active.
4. **Cấu hình đúng Resource Server DSL**, không tự đọc token rồi set `SecurityContext` trong Controller.
5. **Có kiểm thử grammar/header malformed**, scheme case-insensitivity, whitespace và behavior theo version.
6. **Nếu opt-in form/query**, kiểm giới hạn HTTP method/content type, duplicate tokens và logic xung đột nhiều nguồn.
7. **Nếu dùng custom header**, chứng minh nguồn đáng tin, strip/overwrite header bên ngoài và bảo vệ gateway→backend.
8. **Bảo vệ HTTP parsing ingress**, không để proxy/backend hiểu khác nhau về `Authorization` và parameter pollution.
9. **Với opaque token**, provider/introspector phải kiểm AS `active`, audience, scope, expiry, revocation; cache TTL và fail-closed theo SLO.
10. **Kiểm object-level authorization và tenant** bên cạnh token scope; không dùng `SCOPE_orders:read` như giấy phép đọc mọi đơn hàng.
11. **Không log raw token** ở URL, headers, body, error messages hay telemetry; dùng request ID thay credential làm correlation ID.
12. **Kiểm sender binding riêng** nếu token DPoP/mTLS-bound; Bearer resolver không tự là PoP validator.
13. **Kiểm 401/400/403/503** theo behavior thực tế khi token thiếu, malformed, có nhiều nguồn, inactive hoặc AS outage.
14. **Chạy unit và HTTP integration tests** trên phiên bản Spring Security/Servlet container/gateway thật, không chỉ dựa vào giả định RFC.

### Câu hỏi tự kiểm tra

**1. `DefaultBearerTokenResolver` mặc định lấy token từ đâu?**  
Từ header `Authorization` theo scheme `Bearer`; không lấy `access_token` từ query hoặc form body nếu chưa opt-in.

**2. `resolve` trả `"opa_123"` có nghĩa token đang active?**  
Không. Đó chỉ là chuỗi credential có cú pháp được nhận; Resource Server phải xác minh bằng provider/opaque introspector và kiểm authorization.

**3. Nếu không có `Authorization` và endpoint `permitAll` thì sao?**  
Resolver có thể trả `null`, filter cho request đi tiếp và rule `permitAll` cho phép endpoint công khai. Không có token không tự động là lỗi ở mọi route.

**4. Nếu bật query token và request có cả header Bearer A lẫn `?access_token=B`?**  
Resolver hiện hành nhận diện nhiều nguồn và báo `invalid_request`, không nên tự chọn A/B làm mặc định.

**5. Vì sao query parameter không an toàn dù dùng HTTPS?**  
URL có thể vào browser history, CDN/proxy logs, bookmark, analytics, referrer hoặc clipboard. HTTPS bảo vệ đường truyền, không xóa credential đã hiện trong URL.

**6. `setBearerTokenHeaderName("X-Token")` có tự bảo vệ backend khỏi spoof header?**  
Không. Nó chỉ thay tên header được đọc; cần trust boundary ở gateway, authentication/mTLS nội bộ và header sanitation.

**7. Resolver có kiểm được DPoP proof hoặc certificate-bound token không?**  
Không. Nó lấy Bearer token; DPoP/mTLS yêu cầu logic xác minh sender binding theo profile khác.

**8. Spring Security 7.x có thay đổi gì ở filter-level customization?**  
Một số setter trực tiếp trên `BearerTokenAuthenticationFilter` được deprecated để ưu tiên `BearerTokenAuthenticationConverter`. Trong ứng dụng thường vẫn nên dùng Resource Server DSL thay vì tự lắp filter.

**Ghi nhớ cốt lõi:** **Resolver mặc định là lớp trích xuất Bearer credential, không phải lớp xác minh token**. `DefaultBearerTokenResolver` chỉ đọc **`Authorization: Bearer` theo mặc định**, trả raw `String` hoặc `null`/exception tùy request; Spring Security filter, authentication provider và opaque introspector mới xử lý trạng thái token. Thiết kế an toàn cần **không mở đường query/form tùy tiện, chống nhiều nguồn/header ambiguity, giữ raw token khỏi log**, rồi kiểm đúng **active, audience, scope, thời hạn, thu hồi và quyền nghiệp vụ** ở tầng tiếp theo.

### Tài liệu tiêu chuẩn và API chính thức

- [Spring Security — OAuth2 Resource Server Bearer Tokens (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html)
- [Spring Security API — DefaultBearerTokenResolver](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/DefaultBearerTokenResolver.html)
- [Spring Security API — BearerTokenResolver](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/BearerTokenResolver.html)
- [Spring Security API — BearerTokenAuthenticationFilter](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/authentication/BearerTokenAuthenticationFilter.html)
- [Spring Security API — BearerTokenAuthenticationConverter](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/authentication/BearerTokenAuthenticationConverter.html)
- [Spring Security — Servlet OAuth2 Migration](https://docs.spring.io/spring-security/reference/migration/servlet/oauth2.html)
- [Spring Security — OAuth2 Resource Server Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8705 — OAuth 2.0 Mutual-TLS and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
