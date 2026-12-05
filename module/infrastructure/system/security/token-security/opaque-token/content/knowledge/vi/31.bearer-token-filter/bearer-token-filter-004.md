# Resolver tùy biến trong Bearer token filter của Spring Security

Trong một API Spring Boot bảo vệ bằng **OAuth 2.0 opaque access token**, request thường mang theo:

```http
GET /api/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_SAMPLE_ACCESS_TOKEN
```

Spring Security cần **tìm đúng chuỗi access token trong HTTP request** trước khi biết phải xác minh chuỗi đó ở đâu. Phần chịu trách nhiệm này là **`BearerTokenResolver`**, được sử dụng trong luồng xử lý **`BearerTokenAuthenticationFilter`**. Sau khi token được trích xuất, cơ chế **Resource Server opaque token** mới chuyển token tới **`OpaqueTokenIntrospector`** để hỏi Authorization Server (AS) qua **RFC 7662 Token Introspection**.

Bài **“Resolver tùy biến”**, thuộc chương **Bearer token filter** trong mô-đun **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, hướng dẫn thay đổi hoặc mở rộng **cách lấy token từ request HTTP** mà vẫn giữ nguyên nguyên tắc an toàn của OAuth 2.0 Bearer Token Usage (**RFC 6750**). Bài kết nối chủ đề này với kiểm tra scope, audience, expiration, revocation, caching, fail closed, gateway/proxy và sender-constrained tokens.

**Môi trường ví dụ:** Spring Boot 3.x, Spring Security 6.x, Java 17+, Servlet/Spring MVC. Tên API có thể thay đổi giữa các phiên bản; những đoạn minh họa có ghi *pseudocode* không phải implementation hoàn chỉnh. Với WebFlux, cần API reactive tương ứng, không dùng servlet resolver trực tiếp.

> **Quy tắc quan trọng:** `BearerTokenResolver` **chỉ xác định credential nào đang được trình**. Nó **không kiểm tra** token còn `active`, có đúng `aud` hoặc `scope`, đã bị revoke hay được cấp cho tenant nào. Một resolver tùy biến an toàn phải giữ **trust boundary** giữa HTTP request chưa tin cậy và **token authentication** do Spring Security thực hiện ở bước kế tiếp.

## 1. Vì sao cần phân biệt resolver, filter và introspector?

Một ứng dụng có thể vừa có **Bearer token extraction**, vừa có **Opaque Token Introspection**, vừa có **authorization policy**. Đây là ba trách nhiệm khác nhau.

| Thành phần | Nhận đầu vào | Trách nhiệm chính | Không có trách nhiệm mặc định |
| --- | --- | --- | --- |
| **`BearerTokenResolver`** | `HttpServletRequest` | Tìm đúng raw Bearer token trong request | Xác minh chữ ký, `active`, `scope`, `aud` |
| **`BearerTokenAuthenticationFilter`** | HTTP request, resolver và authentication manager | Bắt đầu quá trình Bearer authentication | Định nghĩa toàn bộ domain authorization |
| **`OpaqueTokenIntrospector`** | Raw token string | Hỏi AS/trusted delegate để lấy principal metadata | Biết order nào thuộc user/tenant nào |
| **`SecurityFilterChain`** | HTTP route/method | Điều phối filter, xác thực và rule truy cập | Tự suy mọi scope/business permission |
| **`AuthorizationFilter`/method security** | `Authentication`/authorities | Kiểm tra URL/method policy | Tự kiểm tra toàn bộ quyền object nếu chưa cấu hình |
| **Domain authorization service** | Principal, resource, action, tenant | Kiểm tra owner/tenant/ACL | Thay thế token authentication |

Nếu bạn viết custom resolver trả chuỗi `opq_123`, Spring Security **chưa biết** `opq_123` hợp lệ hay không. Nó chỉ biết đây là một **ứng viên credential** cần xác minh.

### 1.1. Luồng Spring Security Servlet

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client / BFF
    participant F as BearerTokenAuthenticationFilter
    participant R as BearerTokenResolver
    participant M as AuthenticationManager
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant API as Orders Service

    C->>F: Authorization: Bearer T
    F->>R: resolve(request)
    R-->>F: T / null / authentication error
    alt token missing
        F->>F: Continue filter chain without Bearer Authentication
    else candidate token T
        F->>M: BearerTokenAuthenticationToken(T)
        M->>I: introspect(T)
        I->>AS: HTTPS POST /introspect
        AS-->>I: active, aud, scope, exp, cnf...
        I-->>M: Verified principal / error
        M-->>F: Authentication
        F->>F: Establish SecurityContext
    end
    F->>API: Continue authorization path
    API->>API: Scope + tenant + object policy
    API-->>C: Response hoặc 401/403
```

Trong trường hợp **không có token**, resolver thường trả `null`. Filter tiếp tục chain; **protected route** sẽ bị security policy chặn nếu không có một dạng authentication hợp lệ khác. Vì vậy `null` **không tự có nghĩa request được phép**.

### 1.2. Resolver không phải OAuth client

`BearerTokenResolver` không tự xin token ở AS; nó cũng không quản lý `refresh_token` hay `client_secret` của client. Trong kiến trúc opaque token, RS sẽ **introspect** token được trích xuất bằng **credential riêng của RS**, thường `client-id` và `client-secret` cho introspection.

```text
Client -> RS:
  Authorization: Bearer <access token T>

RS -> AS:
  Authorization: Basic <RS introspection caller credentials>
  token=<access token T>
```

Đừng cho resolver lấy Basic credential của RS hoặc lấy `refresh_token` của browser rồi coi đó là access token.

## 2. RFC 6750: token được trình ở đâu?

**RFC 6750 — OAuth 2.0 Bearer Token Usage** mô tả ba cách truyền Bearer access token. Chúng **không tương đương nhau về mức độ an toàn**.

| Cách truyền | Ví dụ | Đánh giá |
| --- | --- | --- |
| **HTTP Authorization header** | `Authorization: Bearer T` | **Ưu tiên** |
| **Form-encoded body** | `access_token=T` trong body POST theo điều kiện RFC | Chỉ dùng khi có lý do/contract, rủi ro logging và compatibility |
| **URI query parameter** | `?access_token=T` | **Không khuyến nghị** vì rò rỉ vào logs, URL history, referrer và analytics |

### 2.1. Authorization header — cách chuẩn

```http
GET /api/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_EXAMPLE_TOKEN
```

Spring Security Resource Server thường dùng `DefaultBearerTokenResolver` để xử lý cách này.

### 2.2. Form-encoded body — chỉ khi đáp ứng điều kiện

```http
POST /api/legacy-operation HTTP/1.1
Host: api.orders.example
Content-Type: application/x-www-form-urlencoded

access_token=opq_EXAMPLE_TOKEN&action=preview
```

RFC 6750 giới hạn sử dụng body method với các điều kiện như form-encoded body, HTTP method phù hợp và không truyền token qua nhiều vị trí trong một request.

**Không biến mọi JSON body, multipart upload hoặc GET body thành nơi được phép chứa access token** chỉ vì muốn “tương thích”. Token trong body cũng có thể bị log bởi framework/APM, và không phải HTTP client nào cũng xử lý cách này thống nhất.

### 2.3. URI query parameter — nên tránh

```http
GET /api/orders/ord-123?access_token=opq_SECRET HTTP/1.1
Host: api.orders.example
```

Token có thể xuất hiện trong:

- Browser history và bookmark.
- CDN/gateway/reverse proxy access logs.
- APM và error tracker.
- HTTP request tracing và metric labels.
- Screenshot, copied URL hoặc ticket.
- Referrer và các đường chuyển tiếp URL tùy ngữ cảnh.

**Không bật query-token support chỉ để làm một frontend viết sai hoạt động**. Nên sửa client sử dụng `Authorization: Bearer`.

### 2.4. Một request không được trình nhiều phương thức token

RFC 6750 quy định client **không sử dụng nhiều phương thức truyền access token trong cùng một request**.

Ví dụ cần bị từ chối:

```http
POST /api/orders HTTP/1.1
Authorization: Bearer opq_TOKEN_A
Content-Type: application/x-www-form-urlencoded

access_token=opq_TOKEN_B&action=create
```

Nếu server tùy ý chọn token A hoặc B, các gateway/proxy/backend có thể **hiểu khác nhau** về danh tính và quyền. Một resolver tùy biến không được cố “thông minh” chọn token đặc quyền cao hơn, token cuối cùng hoặc token có vẻ hợp lệ.

## 3. `DefaultBearerTokenResolver` làm gì?

Trong Spring Security Servlet, hai API quan trọng là:

- `org.springframework.security.oauth2.server.resource.web.BearerTokenResolver`.
- `org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver`.

Giao diện mang ý nghĩa:

```java
public interface BearerTokenResolver {
    String resolve(jakarta.servlet.http.HttpServletRequest request);
}
```

Kết quả:

| Kết quả `resolve(request)` | Ý nghĩa |
| --- | --- |
| **`String token`** | Có một access-token candidate để đưa vào authentication manager |
| **`null`** | Không tìm thấy Bearer token ở kênh đã cấu hình |
| **`OAuth2AuthenticationException`** | Request có lỗi Bearer credentials/cú pháp hoặc xung đột cần từ chối |

**Resolver không trả `Authentication`, `OAuth2AuthenticatedPrincipal` hoặc danh sách scopes.** Những đối tượng đó thuộc giai đoạn xác minh sau.

### 3.1. Mặc định an toàn

Trong cấu hình thông dụng, `DefaultBearerTokenResolver` tìm token trong **`Authorization: Bearer ...`**. Hỗ trợ **form body** và **URI query parameter** phải được bật riêng nếu ứng dụng thật sự cần.

Một ứng dụng chỉ dùng chuẩn header **không cần tạo custom resolver**. Việc tùy biến không làm hệ thống an toàn hơn nếu không có yêu cầu cụ thể.

### 3.2. Các phương thức cấu hình

| API thường dùng | Tác dụng | Lưu ý |
| --- | --- | --- |
| `setAllowFormEncodedBodyParameter(boolean)` | Cho phép/không cho phép body form `access_token` | Mặc định thường `false`; chỉ mở theo RFC/policy |
| `setAllowUriQueryParameter(boolean)` | Cho phép/không cho phép `?access_token=...` | Mặc định thường `false`; nên giữ tắt |
| `setBearerTokenHeaderName(String)` | Thay header được đọc thay cho `Authorization` | Chỉ an toàn với nguồn/header có trust boundary rõ |

Đối chiếu từng API với **phiên bản Spring Security của dự án** trước khi đưa vào production.

### 3.3. Giữ header-only một cách tường minh

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

@Bean
BearerTokenResolver headerOnlyBearerTokenResolver() {
    DefaultBearerTokenResolver resolver =
            new DefaultBearerTokenResolver();

    resolver.setAllowFormEncodedBodyParameter(false);
    resolver.setAllowUriQueryParameter(false);

    return resolver;
}
```

Đây là ví dụ bean cần đặt vào một `@Configuration` của ứng dụng. Với chính sách header-only, **cấu hình mặc định thông thường cũng đã đủ**. Viết cấu hình tường minh có ích khi team muốn bảo đảm chính sách không thay đổi âm thầm khi chuyển từ legacy migration.

## 4. Cấu hình Resource Server opaque token cơ bản

Ứng dụng Spring MVC/Spring Boot có dependency Maven:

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

Và `application.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}
```

**`client-secret` ở đây là credential RS → AS để gọi introspection**, không phải Bearer token của client trong `Authorization`.

### 4.1. SecurityFilterChain mặc định dùng Bearer filter

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
public class OrdersSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            // Chỉ minh họa API Bearer stateless.
            // BFF/cookie-based app phải đánh giá CSRF riêng.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(withDefaults())
            );

        return http.build();
    }
}
```

Cấu hình này bật **opaque-token Resource Server**, không phải JWT signature verification.

**Lưu ý:** Đoạn code chưa triển khai toàn bộ **audience validation** và **object/tenant authorization**. Các bước đó vẫn bắt buộc theo hợp đồng API.

## 5. Khi nào thật sự cần resolver tùy biến?

Không nên tùy biến chỉ vì framework cho phép. Các yêu cầu hợp lý gồm:

1. **Reject nhiều `Authorization` headers** ngay tại bước lấy token để tránh ambiguity từ proxy/container.
2. **Giai đoạn chuyển đổi gateway**: nhận token từ một header nội bộ, nhưng chỉ khi request được gateway **đã xác thực** chuyển vào.
3. **Chính sách token source theo endpoint**: chỉ chấp nhận một nguồn credential xác định và từ chối nguồn khác.
4. **Thống nhất cách xử lý lỗi token extraction** với API contract, không trả quá nhiều chi tiết nhạy cảm.
5. **Giới hạn/kiểm tra định dạng đầu vào** trước khi gây tải introspection, nếu làm đúng và không phá RFC.
6. **Tích hợp legacy client được kiểm soát** trong một thời hạn chuyển đổi, không mở toàn bộ hệ thống cho query tokens.

### 5.1. Yêu cầu bảo mật trước khi viết custom resolver

| Câu hỏi | Quyết định cần ghi |
| --- | --- |
| Token đến từ header nào? | Header chuẩn hoặc internal-only header cụ thể |
| Ai có thể đặt header đó? | Client Internet hay gateway đã xác thực? |
| Có nhận form/query không? | Mặc định không |
| Có thể có hai token trong cùng request không? | **Không**; reject ambiguity |
| Khi token bị sai cú pháp? | Authentication error, không lấy token ở nguồn khác để “cứu” |
| Khi không có token? | `null`, protected route vẫn được authorization rule bảo vệ |
| Khi gateway không thể xác thực nguồn? | Không dùng internal header |
| Khi AS introspection lỗi? | Resolver không tự làm fallback `active:true` |
| Có log token không? | **Không** |
| Có DPoP/mTLS không? | Phải xác minh proof ở tầng phù hợp, không dựa vào resolver đơn thuần |

### 5.2. Invariant quan trọng

```text
resolver output = zero or one candidate token

never:
  two conflicting token sources
  token chosen by "highest scope"
  token promoted to authenticated principal without verification
  token extracted from untrusted identity header
  credential silently downgraded when a validation step fails
```

Nếu custom resolver chỉ nhằm bỏ qua token invalid hoặc AS outage, đó **không phải use case hợp lý**.

## 6. Ví dụ 1 — Resolver từ chối nhiều Authorization headers

Trong thực tế, reverse proxy, servlet container và HTTP libraries có thể xử lý duplicate headers khác nhau. Một chính sách rõ ràng có thể từ chối request gửi **nhiều trường `Authorization`**, thay vì chọn một trường không nhất quán.

### 6.1. Java implementation

```java
package example.security;

import java.util.Enumeration;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

/**
 * Chỉ nhận Bearer token từ Authorization header.
 * Từ chối duplicate Authorization headers trước khi parse.
 */
public final class StrictHeaderBearerTokenResolver
        implements BearerTokenResolver {

    private final DefaultBearerTokenResolver delegate =
            new DefaultBearerTokenResolver();

    public StrictHeaderBearerTokenResolver() {
        delegate.setAllowFormEncodedBodyParameter(false);
        delegate.setAllowUriQueryParameter(false);
    }

    @Override
    public String resolve(HttpServletRequest request) {
        if (headerCount(request, HttpHeaders.AUTHORIZATION) > 1) {
            throw invalidRequest(
                "Multiple Authorization headers are not allowed"
            );
        }

        return delegate.resolve(request);
    }

    private static int headerCount(
            HttpServletRequest request,
            String headerName
    ) {
        Enumeration<String> headers = request.getHeaders(headerName);
        int count = 0;

        while (headers != null && headers.hasMoreElements()) {
            headers.nextElement();
            count++;
        }

        return count;
    }

    private static OAuth2AuthenticationException invalidRequest(
            String description
    ) {
        return new OAuth2AuthenticationException(
            new OAuth2Error(
                "invalid_request",
                description,
                "https://datatracker.ietf.org/doc/html/rfc6750#section-3.1"
            )
        );
    }
}
```

**Điểm mạnh:**

- Để `DefaultBearerTokenResolver` xử lý cú pháp Bearer chuẩn thay vì tự viết regex.
- Không nhận token từ form/query.
- Trả lỗi authentication khi có nhiều `Authorization` headers.
- Không log raw token.
- Không tạo `Authentication`; chỉ trả về raw token để filter/introspector xử lý.

**Giới hạn:** Một số proxy/container có thể **gộp nhiều header thành một chuỗi** trước khi Servlet nhìn thấy. Trường hợp đó, check `headerCount` chỉ thấy một header. **Gateway/ingress vẫn phải chặn hoặc canonicalize duplicate credentials**, và cần test đường mạng thực tế, không chỉ `MockMvc`.

### 6.2. Không tự parse Bearer bằng `split(" ")`

Phản ví dụ:

```java
// Không dùng:
String token = request.getHeader("Authorization").split(" ")[1];
```

Rủi ro:

- Null/empty header gây lỗi runtime.
- Không kiểm tra authentication scheme.
- Không giới hạn token hợp lệ.
- Nhiều whitespace/cú pháp không nhất quán.
- Duplicate headers không được xử lý.
- Một token trong header Basic có thể bị lấy nhầm.
- Một token bị lỗi có thể đi thẳng tới AS introspection không cần thiết.

Ưu tiên sử dụng `DefaultBearerTokenResolver` làm delegate khi chỉ cần tăng strictness.

## 7. Gắn resolver tùy biến vào `HttpSecurity`

Ví dụ bean và `SecurityFilterChain` dùng custom resolver:

```java
package example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.web.SecurityFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
public class StrictBearerSecurityConfiguration {

    @Bean
    BearerTokenResolver bearerTokenResolver() {
        return new StrictHeaderBearerTokenResolver();
    }

    @Bean
    SecurityFilterChain apiFilterChain(
            HttpSecurity http,
            BearerTokenResolver resolver
    ) throws Exception {
        http
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(sm ->
                sm.sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .bearerTokenResolver(resolver)
                .opaqueToken(withDefaults())
            );

        return http.build();
    }
}
```

**Ví dụ này là một lựa chọn thay thế cho `SecurityFilterChain` ở phần 4**, không phải yêu cầu đăng ký hai chain có matcher trùng nhau. Chọn một cấu hình nhất quán.

### 7.1. Vì sao cấu hình resolver ở `oauth2ResourceServer`?

`BearerTokenResolver` liên quan việc trích xuất token ở **Resource Server authentication flow**. Khi cấu hình qua:

```java
.oauth2ResourceServer(oauth2 ->
    oauth2
        .bearerTokenResolver(resolver)
        .opaqueToken(withDefaults())
)
```

Spring Security sử dụng resolver đó trong Bearer filter cho chain tương ứng. `OpaqueTokenIntrospector` vẫn làm việc độc lập sau khi token được trích xuất.

### 7.2. Bean custom không nhất thiết được dùng bởi mọi chain

Một ứng dụng có nhiều `SecurityFilterChain`:

- API chain dùng opaque token.
- Browser session chain dùng form login.
- Admin chain dùng mTLS hoặc policy đặc biệt.

Nếu resolver được gắn vào **API chain**, nó không có nghĩa tự động áp dụng cho mọi chain khác. Cần kiểm tra matcher/`@Order` và những đường đi có thể bypass. Đừng tưởng bean resolver tồn tại là tất cả các endpoint đều đã được bảo vệ.

### 7.3. Việc tự tạo bean không thay thế `AuthenticationManager`

Một custom resolver trả `String token` không khiến Spring Security có `OAuth2AuthenticatedPrincipal`. Bạn vẫn phải bật `opaqueToken(...)` và cấu hình **AS introspection** hợp lệ, hoặc dùng cơ chế JWT nếu API của bạn thực sự chấp nhận JWT.

## 8. Ví dụ 2 — Header nội bộ khi đi qua gateway tin cậy

Một số kiến trúc có **API gateway** nhận `Authorization` từ client, rồi chuyển credential đến backend qua header khác, ví dụ `X-Internal-Authorization`. Đây là **trust boundary nhạy cảm**: nếu backend có thể bị gọi trực tiếp, attacker có thể tự thêm header đó.

### 8.1. Luồng đúng về mặt kiến trúc

```mermaid
flowchart LR
    B["Client / Internet"] -->|"Authorization: Bearer T"| G["Gateway"]
    G -->|"Authenticated and authorized<br/>internal channel"| R["Spring Resource Server"]
    G -.->|"X-Internal-Authorization: Bearer T"| R
    X["Direct attacker"] -.->|"Forged X-Internal-Authorization"| R
    R -->|"Introspection T"| A["Authorization Server"]
```

**Điều kiện phải đúng trước khi tin header nội bộ:**

1. Gateway **xóa hoặc ghi đè** header nội bộ do client gửi từ Internet.
2. Gateway→backend có **service authentication/integrity**, ví dụ mTLS phù hợp.
3. Backend không có đường public/direct bypass không được bảo vệ.
4. Một middleware phía server **đã xác thực gateway identity** trước khi resolver chạy.
5. Resolver **không suy gateway tin cậy** chỉ dựa vào `X-Forwarded-For` hoặc `request.getRemoteAddr()` khi proxy chain chưa được kiểm soát.
6. Khi cả `Authorization` và internal header có token, request bị **reject**, không chọn tùy ý.
7. Token từ internal header vẫn phải được **introspection và audience/scope/domain validation** bình thường.

### 8.2. Vì sao chỉ đổi header name là nguy hiểm?

Ví dụ được Spring Security hỗ trợ về mặt kỹ thuật:

```java
DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
resolver.setBearerTokenHeaderName("X-Internal-Authorization");
```

Nếu backend nhận header này từ bất kỳ HTTP caller nào, một attacker có thể **giả header qua đường bypass**. Việc đổi tên header **không** tạo ra authentication cho gateway.

**Cần trust contract ngoài resolver**: mTLS/mesh identity, network policy, header sanitization và một verified flag được tạo bên trong server sau khi kiểm tra nguồn.

### 8.3. Custom resolver mẫu cho giai đoạn migration

Ví dụ dưới đây nhận token từ `Authorization` **hoặc** header nội bộ, nhưng chỉ nhận internal header khi một thành phần server-side đã xác thực gateway và đánh dấu request attribute `verifiedGatewayIdentity`.

```java
package example.security;

import java.util.Enumeration;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

/**
 * Chỉ dành cho gateway migration có trust boundary được enforce.
 */
public final class TrustedGatewayBearerTokenResolver
        implements BearerTokenResolver {

    private static final String INTERNAL_HEADER =
            "X-Internal-Authorization";
    private static final String VERIFIED_GATEWAY_ATTRIBUTE =
            "verifiedGatewayIdentity";

    private final DefaultBearerTokenResolver standard =
            new DefaultBearerTokenResolver();

    private final DefaultBearerTokenResolver internal =
            new DefaultBearerTokenResolver();

    public TrustedGatewayBearerTokenResolver() {
        standard.setAllowFormEncodedBodyParameter(false);
        standard.setAllowUriQueryParameter(false);

        internal.setBearerTokenHeaderName(INTERNAL_HEADER);
        internal.setAllowFormEncodedBodyParameter(false);
        internal.setAllowUriQueryParameter(false);
    }

    @Override
    public String resolve(HttpServletRequest request) {
        int standardHeaders =
                countHeaders(request, HttpHeaders.AUTHORIZATION);
        int internalHeaders =
                countHeaders(request, INTERNAL_HEADER);

        if (standardHeaders > 1 || internalHeaders > 1) {
            throw invalidRequest("Duplicate credential headers");
        }

        if (internalHeaders > 0 && !Boolean.TRUE.equals(
                request.getAttribute(VERIFIED_GATEWAY_ATTRIBUTE))) {
            throw invalidRequest("Untrusted internal credential header");
        }

        String fromStandard = standard.resolve(request);
        String fromInternal = internal.resolve(request);

        if (fromStandard != null && fromInternal != null) {
            throw invalidRequest("Multiple bearer token sources");
        }

        return fromStandard != null ? fromStandard : fromInternal;
    }

    private static int countHeaders(
            HttpServletRequest request, String name
    ) {
        Enumeration<String> headers = request.getHeaders(name);
        int count = 0;
        while (headers != null && headers.hasMoreElements()) {
            headers.nextElement();
            count++;
        }
        return count;
    }

    private static OAuth2AuthenticationException invalidRequest(
            String description
    ) {
        return new OAuth2AuthenticationException(
            new OAuth2Error(
                "invalid_request",
                description,
                "https://datatracker.ietf.org/doc/html/rfc6750#section-3.1"
            )
        );
    }
}
```

**Quan trọng:** Đoạn code **không tự xác thực gateway** và không tự tạo request attribute. Nếu không có một filter/middleware **đã được kiểm thử** xác thực gateway qua mTLS/service identity, chạy **trước** `BearerTokenAuthenticationFilter` và chỉ sau đó mới set `verifiedGatewayIdentity=true`, header nội bộ phải bị từ chối.

Không tạo flag từ một header client:

```java
// PHẢN VÍ DỤ: client Internet có thể tự khai header.
request.setAttribute(
    "verifiedGatewayIdentity",
    "true".equals(request.getHeader("X-Gateway-Verified"))
);
```

Việc này **không xác thực gateway**. Chỉ server-side attestation có nguồn tin cậy mới tạo được trạng thái đó.

### 8.4. Đường chuẩn và đường nội bộ không nên cùng tồn tại vô thời hạn

Custom resolver cho migration tạo thêm attack surface. Cần đặt:

- Owner và deadline chuyển đổi.
- Danh sách routes/clients được phép dùng internal header.
- Metric đếm nguồn token **mà không log giá trị token**.
- Test direct-backend spoofing và duplicate sources.
- Quy trình gỡ header nội bộ sau migration.
- Không duy trì hai cách truyền nếu không còn cần.

### 8.5. Header nội bộ không phải verified identity

Nếu gateway chuyển **raw token**, backend vẫn phải **introspect/validate** token theo mô hình Resource Server. Nếu gateway chuyển **verified principal context** thay token, đó là kiến trúc khác: phải xác thực tính toàn vẹn/nguồn của context và định nghĩa rõ policy enforcement. **Không dùng một header tùy biến làm bằng chứng danh tính chỉ vì tên nó bắt đầu bằng `X-Verified-`**.

## 9. Trường hợp không nên dùng custom Bearer token resolver

Một số mục tiêu thường bị đặt sai lớp.

### 9.1. Không dùng resolver để xác minh `scope`

Sai:

```text
if token.startsWith("admin_"):
    return authenticationWithAdminRole()
```

Opaque token không có contract chứa role trong prefix. Token phải qua AS introspection và policy. Resolver chỉ trả string; mọi claim hoặc authority được nâng từ request mà không verify đều có nguy cơ **privilege escalation**.

### 9.2. Không dùng resolver để chọn Authorization Server từ token

Sai:

```text
issuerUrl = request.header("X-Issuer")
token = resolver.resolve(request)
POST issuerUrl + "/introspect" token=token
```

Nếu issuer URL do client điều khiển, RS có thể **gửi raw Bearer token và credential introspection tới AS giả**. Chọn endpoint/issuer qua trusted registry, route configuration hoặc cơ chế multi-tenant đã được xác thực.

### 9.3. Không dùng resolver để refresh token

`refresh_token` dùng tại token endpoint theo OAuth flow. Resource Server không nên tự lấy RT từ cookie/query để đổi token khi request thiếu Bearer access token. Làm như vậy trộn trách nhiệm client và RS, dễ gây rò credential và confused deputy.

### 9.4. Không dùng resolver để sửa AS outage

Sai:

```text
if AS is down:
    resolver returns "trusted-local-token"
    bypass introspection
```

Resolver không được tạo token giả nhằm để authentication pass. Khi AS không thể xác minh và không có cache hợp lệ, **fail closed**.

### 9.5. Không dùng resolver để chấp nhận JWT, opaque và session bằng một đường mơ hồ

JWT verification, opaque introspection và cookie session authentication là các cơ chế khác nhau. Một app cần nhiều cơ chế phải cấu hình **security chains, authentication managers/trust profiles** tương ứng; không dựa vào tên header hoặc độ dài token để tự đoán.

## 10. Từ chối duplicate credentials và canonicalization

Duplicate credentials có thể xuất hiện ở nhiều dạng.

### 10.1. Hai Authorization headers

```http
GET /api/orders HTTP/1.1
Authorization: Bearer opq_A
Authorization: Bearer opq_B
```

Tùy proxy/container, backend có thể thấy hai header values hoặc một giá trị gộp. Phải có chính sách ở **ingress** và **resolver** để không cho hệ thống khác nhau chọn token khác nhau.

### 10.2. Một header chứa hai giá trị

```http
GET /api/orders HTTP/1.1
Authorization: Bearer opq_A, Bearer opq_B
```

Đây không phải một Bearer token hợp lệ theo cách dùng chuẩn. Đừng lấy phần trước hoặc sau dấu phẩy rồi cố xác thực.

### 10.3. Token trong header và query

```http
GET /api/orders?access_token=opq_B HTTP/1.1
Authorization: Bearer opq_A
```

Trong chế độ header-only, `DefaultBearerTokenResolver` thường **không dùng query token** nếu option query bị tắt. Nhưng hệ thống vẫn nên có **edge policy** từ chối hoặc scrub query credential vì token nằm trong URL có nguy cơ rò rỉ, dù backend không sử dụng nó.

Nếu bật hỗ trợ query/form cho migration, custom resolver hoặc framework phải **reject trường hợp đồng thời nhiều phương thức**, không âm thầm chọn token.

### 10.4. Credential conflict với Basic, cookies và API key

Một request có thể chứa:

```http
Authorization: Basic <basic-credentials>
Cookie: session=...
X-Api-Key: ...
```

`BearerTokenResolver` không tự quyết định cách phối hợp mọi authentication mechanism. Nếu API chỉ cho phép Bearer, route/filter chain nên enforce đúng scheme. Nếu app có session và Bearer song song, cần kiến trúc rõ **principal precedence, CSRF và authorization consistency**.

**Đừng để một request dùng cookie user A nhưng Bearer user B rồi hệ thống chọn principal theo thứ tự filter khó dự đoán**.

## 11. Vì sao token trong Cookie không tương đương Bearer header?

Đôi khi người phát triển muốn custom resolver đọc:

```http
Cookie: access_token=opq_T
```

Lý do phổ biến là browser tự gửi cookie. Nhưng **browser tự đính cookie vào request** dẫn tới threat model **CSRF**, khác với token được JavaScript hoặc OAuth client cố ý đưa vào Authorization header.

### 11.1. Một custom cookie resolver phải xử lý nhiều vấn đề

- Cookie `Secure`, `HttpOnly`, `SameSite` phù hợp bối cảnh.
- CSRF protection cho state-changing requests.
- Session fixation và invalidation.
- Token leakage khi Cookie bị log hoặc gửi nhiều domain/path.
- Quy tắc khi cả Authorization header và cookie cùng có token.
- CORS không phải authentication và không phải CSRF protection đầy đủ.
- Token refresh/logout và AS revocation state.
- Browser XSS vẫn có thể gọi API bằng cookie session dù JS không đọc trực tiếp giá trị.

### 11.2. BFF thường là lựa chọn phù hợp hơn

Trong **Backend for Frontend (BFF)**:

```text
Browser:
  HttpOnly session cookie

BFF:
  Session store -> OAuth access/refresh tokens

BFF -> Resource Server:
  Authorization: Bearer opaque access token
```

Ở mô hình đó, **session cookie authentication thuộc BFF**, còn Resource Server vẫn dùng Bearer header chuẩn. Không cần biến `BearerTokenResolver` thành session-cookie parser chỉ để phục vụ browser.

## 12. `DefaultBearerTokenResolver` và body/query toggles

Spring Security cung cấp các option để hỗ trợ client legacy.

### 12.1. Bật form-encoded body có chủ đích

```java
DefaultBearerTokenResolver resolver =
        new DefaultBearerTokenResolver();

resolver.setAllowFormEncodedBodyParameter(true);
resolver.setAllowUriQueryParameter(false);
```

Chỉ dùng khi một client/endpoint **thực sự cần** và security review đã đồng ý:

- HTTP method/content type phù hợp.
- Token không xuất hiện đồng thời trong header/query.
- Không ghi request body chứa token vào log.
- Không có multipart/JSON body được hiểu nhầm.
- CSRF và browser credential behavior được đánh giá.
- Có kế hoạch migration trở lại Authorization header.
- Đã test framework/container xử lý body parsing và request form dữ liệu đúng.

**Không coi đây là cấu hình khuyến nghị mặc định**.

### 12.2. Bật URI query parameter — một anti-pattern cần nhận diện

Về mặt API:

```java
// KHÔNG KHUYẾN NGHỊ cho production mới.
resolver.setAllowUriQueryParameter(true);
```

Thao tác này tăng rủi ro token leakage. Nếu một hệ thống legacy bị buộc phải tương thích trong giai đoạn ngắn, phải có giới hạn route/client, logs redaction, cache-control phù hợp, migration deadline và đánh giá an ninh. **Không mở query token cho toàn bộ API**.

### 12.3. Body/query là transport, không phải token validation

Ngay cả khi resolver lấy được `access_token=...` từ form body, Spring Security vẫn phải introspect token opaque qua AS và kiểm tra policy. Đừng dùng tính hợp lệ của vị trí token để suy kết luận token active.

## 13. Error handling: resolver trả `null` hay ném exception?

Đây là một trong những quyết định quan trọng nhất khi viết resolver.

| Tình huống | Cách xử lý hợp lý | Hậu quả |
| --- | --- | --- |
| Không có Bearer credential ở kênh được phép | Trả `null` | Filter tiếp tục; protected route có thể trả 401 |
| Có Bearer scheme với token sai cú pháp | Ném authentication exception | Request bị chặn thay vì coi như không có credential |
| Hai Authorization headers | Ném `invalid_request` | Không còn lựa chọn token mơ hồ |
| Cả standard và internal header có token | Ném `invalid_request` | Chống credential confusion |
| Internal header từ caller chưa xác thực | Ném authentication exception | Chặn gateway spoofing |
| Token hợp lệ về cú pháp nhưng AS trả inactive | Resolver trả token; introspector từ chối | Giữ phân tách trách nhiệm |
| AS timeout | Resolver không xử lý; tầng introspection fail closed | Không tạo principal giả |

### 13.1. Không ẩn Bearer token sai cú pháp bằng cách trả null

Ví dụ sai:

```java
// PHẢN VÍ DỤ:
try {
    return delegate.resolve(request);
} catch (Exception ex) {
    return null; // Ẩn lỗi Bearer và có thể rơi sang cơ chế khác.
}
```

Nếu request cố trình credential nhưng malformed, việc biến nó thành “không có token” có thể khiến **session/cookie authentication khác** được dùng thay, làm ứng dụng chọn principal không dự đoán được.

Giữ lỗi authentication khi token source được trình sai hoặc gây ambiguity; không “fall back” sang credential khác mà chưa có contract rõ ràng.

### 13.2. OAuth Bearer errors theo RFC 6750

Các mã lỗi thường gặp:

- `invalid_request`: request token malformed hoặc truyền nhiều phương thức trái quy định.
- `invalid_token`: token expired, revoked, malformed theo validation hoặc không hợp lệ.
- `insufficient_scope`: authenticated token không đủ scope cần thiết.

Ví dụ:

```http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="orders-api", error="invalid_request"
```

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
```

**HTTP status thực tế phụ thuộc error handling/filter chain và profile**, đừng hardcode giả định rằng mọi `OAuth2AuthenticationException` tự động trả đúng 400/401/403 mà không có integration tests.

## 14. Resolver và `OpaqueTokenIntrospector` xử lý khác nhau

Một **opaque token** thường được xác minh:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=opq_EXAMPLE_ACCESS_TOKEN&token_type_hint=access_token
```

AS có thể trả:

```json
{
  "active": true,
  "token_type": "Bearer",
  "sub": "user-42",
  "client_id": "dashboard-app",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

Resolver chỉ giao chuỗi `opq_EXAMPLE_ACCESS_TOKEN` cho luồng xác thực. **`OpaqueTokenIntrospector`** phụ trách lấy metadata đã được AS xác minh. Nhưng RS vẫn có thể cần custom validation theo AS–RS contract.

### 14.1. `active` là boolean, không phải HTTP 200

Theo RFC 7662:

```json
{
  "active": false
}
```

với **HTTP 200** nghĩa là token **không active**. Một custom resolver không được lấy status 200 từ request nội bộ rồi cấp quyền.

### 14.2. Audience và scope không do resolver quyết định

Token dành cho Billing:

```json
{
  "active": true,
  "aud": "https://api.billing.example",
  "scope": "orders.read"
}
```

Orders API phải từ chối do `aud` sai, kể cả khi scope trông giống. `BearerTokenResolver` không nên tự tìm substring `orders` trong chuỗi token để “chứng minh” audience.

### 14.3. Domain authorization sau token validation

Ngay cả token hợp lệ:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "sub": "user-42"
}
```

không cấp quyền đọc `ord-999` thuộc user-99/tenant khác. Service domain kiểm tra ownership, tenant/ACL và requested action.

### 14.4. JWT và opaque cùng dùng Bearer header được không?

Được ở cấp **vị trí credential**. Cả JWT Bearer token và opaque Bearer token có thể được trình qua `Authorization: Bearer`. Nhưng **validation strategy khác nhau**:

- Opaque: AS introspection/trusted state.
- JWT: chữ ký và claims theo issuer/audience/profile.

**Resolver không tự quyết định token là JWT đáng tin chỉ vì token có hai dấu chấm**. Nếu ứng dụng nhận nhiều token profiles, dùng authentication manager/trust configuration được thiết kế rõ, không tự đọc payload chưa verify.

## 15. Chống token leakage ngay tại resolver

Một custom resolver thường nằm ở vị trí sớm nhất mà HTTP request token xuất hiện trong Java code; nguy cơ logging vô tình rất cao.

### 15.1. Không làm

```java
// PHẢN VÍ DỤ:
String token = delegate.resolve(request);
log.info("Bearer token: {}", token);
return token;
```

Không log:

- Raw Bearer token.
- `Authorization` header.
- Token trong form/query/cookie.
- DPoP proof JWT nguyên vẹn.
- Raw introspection response nếu chứa PII/metadata nhạy cảm.
- Introspection client secret, Basic header.

### 15.2. Có thể log thông tin tối thiểu

```json
{
  "component": "BearerTokenResolver",
  "route": "/api/orders/{id}",
  "credentialSource": "AUTHORIZATION_HEADER",
  "result": "EXTRACTED",
  "requestId": "req-example",
  "tokenValue": "REDACTED"
}
```

Chỉ thêm route và request ID khi chính sách bảo mật cho phép. Không biến `credentialSource` thành cách để lộ việc một endpoint hỗ trợ legacy token source ra bên ngoài.

### 15.3. Fingerprint an toàn

Nếu cần tương quan token giữa RS và AS/incident logs:

```text
fingerprint = HMAC(secureInternalKey, rawToken)
```

Dùng fingerprint chỉ trong phạm vi truy cập hạn chế. **Không dùng raw token hash đơn giản như một secret thay thế**, và không dùng fingerprint làm credential có thể trình lại. Key HMAC phải được quản lý riêng; rotation và cross-service correlation phải theo contract.

## 16. Custom resolver không giải quyết việc AS bị lỗi

Khi token được extract, Spring Security opaque Resource Server cần xác minh nó qua introspection hoặc nguồn metadata được cache hợp lệ.

| Tình huống | Resolver xử lý | Introspection/policy xử lý |
| --- | --- | --- |
| Authorization thiếu | Trả `null` | Protected route yêu cầu authentication |
| Header Bearer malformed | Ném exception | Không cần gọi AS |
| Token opaque có cú pháp hợp lệ | Trả raw string | Gọi AS hoặc cache |
| AS trả `active:false` | Không can thiệp | Từ chối token |
| AS HTTP 401 caller authentication | Không can thiệp | Dependency/config error, không cấp quyền |
| AS timeout | Không can thiệp | Cache hợp lệ theo policy hoặc fail closed |
| Token thiếu scope | Không can thiệp | Authorization deny |
| Token sai audience | Không can thiệp | Token validation deny |
| Token bị revoke, cache stale | Không can thiệp | Cache invalidation/deny overlay |
| DPoP/mTLS proof sai | Không tự giải quyết | Sender constraint validator deny |

### 16.1. Vì sao fail closed?

Một sai lầm rất nguy hiểm:

```text
AS unavailable
  -> use custom resolver to return a trusted username
  -> skip token validation
  -> allow API request
```

Lỗi AS không phải bằng chứng token hợp lệ. **Không cho phép request khi không có bằng chứng xác thực đủ tin cậy**. Có thể trả `503` khi không thể xác minh vì dependency lỗi nếu ứng dụng có error mapping phù hợp; không tự coi mọi AS timeout là token revoked.

## 17. DPoP/mTLS và giới hạn của BearerTokenResolver

**OAuth DPoP** (RFC 9449) và **mTLS certificate-bound token** (RFC 8705) tạo thêm ràng buộc về người trình token.

### 17.1. DPoP không chỉ là tên header tùy biến

Request DPoP có thể có:

```http
GET /api/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: DPoP opq_DPOP_BOUND_TOKEN
DPoP: eyJ...SIGNED_PROOF...
```

`Authorization: DPoP` là **authentication scheme khác Bearer**, và request còn có DPoP proof JWT. Việc đổi `setBearerTokenHeaderName(...)` **không biến DefaultBearerTokenResolver thành DPoP validator**.

Để chấp nhận DPoP-bound token, RS phải kiểm tra:

1. Proof JWT có chữ ký hợp lệ bằng public JWK.
2. JWK thumbprint theo RFC 7638 khớp `cnf.jkt` của token metadata.
3. `htm` và `htu` đúng method/URL.
4. `ath` khớp access token.
5. `iat`/`jti`/nonce theo chính sách chống replay.
6. Token active, audience/scope/domain authorization đều hợp lệ.

Cần xem Spring Security/extension đúng version có hỗ trợ DPoP profile chưa, hoặc dùng filter/validator được kiểm thử riêng. **Không nhận DPoP-bound token như Bearer khi thiếu proof**.

### 17.2. mTLS certificate-bound token

AS introspection có thể trả:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_DER_CERTIFICATE"
  }
}
```

RS/gateway phải xác minh client TLS certificate, tính thumbprint SHA-256 của DER leaf certificate và so với `cnf["x5t#S256"]`.

Một custom resolver chỉ lấy chuỗi Bearer **không biết** client certificate có đúng hay không. Nếu TLS terminate ở gateway, verified cert context phải đi qua trust boundary đã xác thực; không tin `X-Client-Cert` từ Internet.

### 17.3. Introspection credential không phải DPoP/mTLS holder proof

Có hai kênh:

```text
Client -> RS:
  access token + holder proof/certificate if required

RS -> AS:
  introspection caller credential
```

Kể cả RS dùng mTLS để gọi introspection, điều đó **không chứng minh** holder của access token đã trình đúng certificate của nó.

## 18. Multi-tenant và multi-issuer: resolver không tự chọn AS

Một Resource Server có thể nhận token từ nhiều Authorization Servers. Opaque token không mang issuer có thể tự xác minh offline, nên không được để client gửi:

```http
GET /api/orders HTTP/1.1
Authorization: Bearer opq_T
X-Issuer-Uri: https://attacker.example
```

rồi custom resolver/introspector gửi T đến `X-Issuer-Uri`. Đây là đường **SSRF/token exfiltration**.

### 18.1. Trusted routing strategy

Đúng hướng:

- Issuer registry do security/platform quản trị.
- Route, tenant context đã được xác thực hoặc gateway trust contract đáng tin.
- Mỗi AS có introspection endpoint và caller credential riêng.
- Cache namespace theo issuer/resource/caller context.
- Không gửi raw token của issuer A cho một AS tùy ý do client chọn.
- Không tự merge subject IDs của hai issuers nếu chưa có identity mapping rõ.

`BearerTokenResolver` vẫn chỉ lấy token từ HTTP source; **AuthenticationManagerResolver hoặc policy layer** có thể được dùng trong một kiến trúc multi-tenant được thiết kế rõ để chọn chiến lược xác minh. Không nhét kết luận issuer vào `String token`.

### 18.2. Tenant ID trong path không phải quyền

```http
GET /api/tenants/tenant-b/orders HTTP/1.1
Authorization: Bearer opq_VALID_FOR_TENANT_A
```

Custom resolver không nên đọc tenant từ URL rồi ghép vào token/giả tạo scope. Domain policy phải kiểm tra principal có quyền ở tenant-b không.

## 19. Performance: token resolver và introspection có cost khác nhau

Một resolver tiêu chuẩn thường chỉ parse header, khá nhẹ. **Introspection** qua AS có network latency và có thể tốn tài nguyên.

### 19.1. Không làm resolver thành một network client thứ hai

Phản ví dụ:

```text
custom BearerTokenResolver:
    call AS to validate token
    return token

OpaqueTokenIntrospector:
    call AS again to validate same token
```

Cách đó tạo **hai introspection requests** trên một HTTP call và làm việc khó quản lý cache/error semantics hơn. Resolver nên giữ trách nhiệm extraction; introspector và authentication layer quản lý validation.

### 19.2. Token spraying

Attacker có thể gửi hàng nghìn chuỗi token ngẫu nhiên:

```text
Authorization: Bearer random-1
Authorization: Bearer random-2
Authorization: Bearer random-3
...
```

Nếu mọi chuỗi đều tới AS, hệ thống có nguy cơ **introspection storm**. Giải pháp:

- Giới hạn kích thước token/header ở ingress/servlet.
- Rate limit theo client/IP/route với policy phù hợp NAT.
- Authentication request concurrency cap/bulkhead.
- AS timeout và retry có giới hạn.
- Bounded cache/negative cache ngắn nếu hợp đồng cho phép.
- Điều tra 401 spike và QPS bất thường.
- Không log raw tokens để “theo dõi attacker”.

**Không tạo luật quá đơn giản như token phải bắt đầu bằng `opq_`** nếu AS không cam kết định dạng; opaque token có thể thay đổi và validation vẫn thuộc AS.

### 19.3. Không cache kết quả resolver như principal

`Resolver` có thể lấy `String token`, nhưng việc cache `Authentication` sau đó phải được thiết kế theo issuer/caller context, expiration và revocation. Không giữ một principal “đã xác thực” vô hạn chỉ vì header giống request trước.

## 20. Caching introspection, expiration và revoke

Trong hệ opaque token, AS có thể trả:

```json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "exp": 1893456000
}
```

RS có thể cache kết quả trong TTL ngắn để giảm số lần gọi AS. Nhưng **cache không thuộc BearerTokenResolver**, trừ khi bạn thiết kế một component chung rất cẩn thận (thường không khuyến nghị).

### 20.1. Cache key

```text
tokenFingerprint = HMAC(cacheSecret, rawAccessToken)

cacheKey = (
  configuredIssuer,
  introspectionCallerOrResourceContext,
  tokenFingerprint
)
```

Không dùng raw token trong metric labels hoặc cache logs. Không dùng token prefix làm key; hai token có thể chung prefix nhưng khác trạng thái/quyền.

### 20.2. TTL không vượt `exp`

```text
remainingSeconds = max(0, tokenExp - trustedNow - skewMargin)
positiveTtl = min(configuredMaxPositiveTtl, remainingSeconds)
```

`exp` trong introspection là optional theo RFC 7662. Nếu thiếu, TTL phải được giới hạn theo AS–RS contract. Không cache `active:true` vô hạn.

### 20.3. Revoke và stale allow

Một token có thể bị AS revoke trước `exp`. Nếu RS cache active 30 giây, token có thể tiếp tục được chấp nhận trong cửa sổ stale cho đến TTL hoặc invalidation.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client / Attacker
    participant R as Resource Server
    participant K as Introspection Cache
    participant A as Authorization Server
    C->>R: Bearer T
    R->>A: Introspect T
    A-->>R: active=true
    R->>K: Cache T, TTL 30s
    Note over A: Token T revoked
    C->>R: Replay T
    R->>K: Lookup T
    K-->>R: Stale active=true nếu chưa invalidated
    A-->>K: Trusted invalidation event nếu có
    K->>K: Deny overlay / evict
    C->>R: Replay T
    R-->>C: 401
```

**RFC 7009** mô tả revocation endpoint; AS trả HTTP 200 không chứng minh mọi RS đã bỏ cache. Cần **revoke-to-deny SLO** và kiểm thử đa region.

### 20.4. Deny mới thắng allow cũ

```text
T0: RS introspects T, response active=true đang trên mạng.
T1: AS revokes T.
T2: RS nhận deny event version=42.
T3: Response active=true từ T0 đến trễ.
Expected: RS vẫn deny T.
```

Deny marker/version được AS hoặc control plane tin cậy phát phải có ưu tiên; không cho cached allow cũ làm token “sống lại”.

## 21. Servlet và WebFlux: không nhầm resolver API

Các ví dụ trước là **Servlet/Spring MVC**.

| Stack | Cấu hình security | Điểm chuyển đổi Bearer credentials |
| --- | --- | --- |
| **Servlet/MVC** | `HttpSecurity` / `SecurityFilterChain` | `BearerTokenResolver` / `DefaultBearerTokenResolver` |
| **WebFlux/reactive** | `ServerHttpSecurity` / `SecurityWebFilterChain` | `ServerAuthenticationConverter`, thường với Bearer token converter tương ứng |

### 21.1. WebFlux có cơ chế riêng

Trong reactive stack, hãy xem **`ServerBearerTokenAuthenticationConverter`** hoặc API tương ứng của Spring Security version; đừng truyền thẳng một servlet `BearerTokenResolver` có tham số `HttpServletRequest` vào `ServerHttpSecurity`.

Ví dụ cấu hình reactive Resource Server:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
public class ReactiveOrdersSecurity {

    @Bean
    SecurityWebFilterChain apiChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/actuator/health").permitAll()
                .pathMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .anyExchange().authenticated()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(withDefaults())
            )
            .build();
    }
}
```

Nếu cần converter tùy biến, chọn đúng **`ServerAuthenticationConverter`** và hook của version đang dùng, cấu hình non-blocking khi phù hợp.

### 21.2. Chú ý CSRF trong reactive app

Ví dụ WebFlux chỉ minh họa opaque authentication, không định nghĩa chính sách CSRF. Nếu app dùng cookies/browser sessions, cần bảo vệ CSRF. Nếu thuần Bearer token, quyết định theo threat model chứ không tắt mọi bảo vệ mặc định một cách máy móc.

## 22. Kiểm thử custom resolver ở nhiều tầng

Kiểm thử cần phân biệt:

1. **Unit tests** trực tiếp `resolve(HttpServletRequest)`.
2. **Spring MVC integration tests** qua `SecurityFilterChain`.
3. **AS introspection contract tests** cho opaque-token validation.
4. **End-to-end ingress tests** qua gateway/proxy thực tế.

Một unit test chứng minh resolver trả `String` không tự chứng minh API route được bảo vệ. Một test `MockMvc` có mock principal không chứng minh HTTP Basic introspection có cấu hình đúng.

### 22.1. Unit test resolver với mock request

Ví dụ cấu trúc đơn giản:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;

class StrictHeaderBearerTokenResolverTest {

    private final StrictHeaderBearerTokenResolver resolver =
            new StrictHeaderBearerTokenResolver();

    @Test
    void readsBearerAuthorizationHeader() {
        MockHttpServletRequest request =
                new MockHttpServletRequest("GET", "/api/orders");
        request.addHeader("Authorization", "Bearer opq_TEST_123");

        assertThat(resolver.resolve(request))
                .isEqualTo("opq_TEST_123");
    }

    @Test
    void returnsNullWhenNoBearerToken() {
        MockHttpServletRequest request =
                new MockHttpServletRequest("GET", "/api/orders");

        assertThat(resolver.resolve(request)).isNull();
    }

    @Test
    void rejectsDuplicateAuthorizationHeaders() {
        MockHttpServletRequest request =
                new MockHttpServletRequest("GET", "/api/orders");
        request.addHeader("Authorization", "Bearer opq_A");
        request.addHeader("Authorization", "Bearer opq_B");

        assertThatThrownBy(() -> resolver.resolve(request))
                .isInstanceOf(OAuth2AuthenticationException.class);
    }
}
```

Cần thêm dependencies `spring-boot-starter-test`/`spring-security-test` tương thích với Spring Boot version. Lưu ý mock servlet có thể xử lý duplicate headers khác container thật; **kiểm thử proxy+server production-like vẫn bắt buộc**.

### 22.2. Test form/query không trở thành nguồn token

```java
@Test
void ignoresQueryAccessTokenWhenHeaderOnly() {
    MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/api/orders");
    request.setQueryString("access_token=opq_QUERY_TOKEN");
    request.addParameter("access_token", "opq_QUERY_TOKEN");

    assertThat(resolver.resolve(request)).isNull();
}
```

Điều này chỉ xác nhận **resolver không lấy token từ query**. Một chính sách bảo mật cao hơn vẫn có thể yêu cầu gateway/API **reject URL chứa access_token** để ngăn leakage, thay vì chỉ ignore.

### 22.3. Unit test internal gateway header

```text
Given:
  X-Internal-Authorization: Bearer opq_INTERNAL
  verifiedGatewayIdentity attribute absent
When:
  resolve(request)
Then:
  authentication error

Given:
  trusted gateway verification has populated
  request attribute verifiedGatewayIdentity=true
  no standard Authorization token
When:
  resolve(request)
Then:
  return opq_INTERNAL

Given:
  both standard and internal headers carry tokens
When:
  resolve(request)
Then:
  invalid_request, even with verified gateway identity
```

**Lưu ý:** Một test tự đặt request attribute true **chỉ kiểm thử resolver logic**, không chứng minh gateway identity được xác minh. Phải có integration test riêng của middleware xác thực và chặn đường bypass.

### 22.4. Test Resource Server thật qua `MockMvc`

Một integration test nên dùng request:

```http
GET /api/orders/ord-123 HTTP/1.1
Authorization: Bearer opq_VALID_TEST_TOKEN
```

và một mock/delegate introspector để trả:

```json
{
  "active": true,
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read"
}
```

Sau đó kiểm tra:

- Resolver đúng token.
- Introspector được gọi **một lần**, không hai lần vì custom resolver tự introspect.
- Authorities `SCOPE_orders.read` được ánh xạ theo config.
- Audience đúng.
- Domain service chỉ trả object thuộc user/tenant.
- Sai token/active false/thieu scope → 401/403 phù hợp.

**Mock `Authentication`/`opaqueToken()` theo `spring-security-test` có thể bỏ qua resolver thật**. Vì vậy, nếu mục tiêu test chính là **token extraction**, phải đi qua HTTP header và filter chain với introspector mock; không chỉ dùng một request post-processor chèn sẵn authenticated principal.

### 22.5. Contract test với AS thật hoặc mock AS HTTP

```http
POST /oauth2/introspect HTTP/1.1
Host: auth-mock.test
Authorization: Basic <SYNTHETIC_RS_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=opq_SYNTHETIC_TEST_TOKEN
```

Đây là **Request RS→AS**, không phải inbound request của resolver. Test này chứng minh **`OpaqueTokenIntrospector` hoạt động đúng sau resolver**, không chứng minh resolver không chấp nhận query/header xung đột. Cần cả hai lớp test.

## 23. Ma trận kiểm thử resolver tùy biến

| ID | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| 01 | Không có `Authorization` trên protected route | Resolver `null`; route trả 401 nếu không có auth khác |
| 02 | `Authorization: Bearer opq_T` | Resolver trả `opq_T` |
| 03 | `Authorization: Basic ...` | Không coi là Bearer token |
| 04 | `Authorization: Bearer` thiếu token | Từ chối cú pháp theo policy |
| 05 | Bearer token có ký tự không hợp lệ | Không đưa token sai sang AS |
| 06 | Header chứa hai Bearer token ngăn dấu phẩy | Reject |
| 07 | Hai `Authorization` header values | Reject |
| 08 | Proxy gộp duplicate Authorization vào một chuỗi | Ingress/backend đều reject |
| 09 | `Authorization` có whitespace bất thường | Xử lý theo parser/contract, không `split(" ")` tùy tiện |
| 10 | Chỉ có query `?access_token=T`, header-only config | Resolver không dùng query |
| 11 | Chỉ có form body `access_token=T`, header-only config | Resolver không dùng body |
| 12 | Header token A + query token B, mode legacy bật | Reject multiple transport methods |
| 13 | Header token A + form token B, mode legacy bật | Reject multiple transport methods |
| 14 | Form body support chỉ bật cho POST form | Tôn trọng điều kiện RFC/profile |
| 15 | Token trong JSON body | Không tự thành Bearer token |
| 16 | Token trong multipart upload | Không tự thành Bearer token |
| 17 | Token nằm trong URL/CDN logs | Detection/redaction/ngăn query token |
| 18 | Internal header từ Internet không có gateway attestation | Reject |
| 19 | Internal header qua mTLS gateway đã verify | Có thể extract nếu trust contract đúng |
| 20 | Attacker gửi `X-Gateway-Verified: true` | Không tạo trusted server attribute từ header |
| 21 | Both standard và internal header có token | Reject |
| 22 | Hai internal headers cùng lúc | Reject |
| 23 | Internal header không đúng Bearer scheme | Không chấp nhận token |
| 24 | Gateway không strip header client tự gửi | Integration test phát hiện |
| 25 | Backend có direct public bypass | Network/auth test phát hiện |
| 26 | Chỉ đổi header bằng `setBearerTokenHeaderName`, không có gateway trust | Security review chặn |
| 27 | Resolver trả `null` khi malformed Bearer | Regression test phát hiện fail-soft |
| 28 | Resolver log raw Bearer token | Redaction check chặn |
| 29 | Resolver gọi AS trước rồi introspector gọi lần nữa | Test phát hiện double introspection |
| 30 | Resolver trả `Authentication` thay `String` | Architecture check phát hiện sai responsibility |
| 31 | `OpaqueTokenIntrospector` trả `active:false` | Token bị từ chối |
| 32 | AS trả HTTP 200 + `active:"true"` | Không coi là active |
| 33 | AS HTTP 401 do RS caller secret sai | Không cho truy cập |
| 34 | AS HTTP 403 caller không đủ quyền | Không cấp quyền |
| 35 | AS 5xx/timeout, cache hết hạn | Fail closed |
| 36 | Token active nhưng audience Billing gửi Orders | Reject |
| 37 | Token `orders.readall` thiếu `orders.read` | Scope exact match, reject |
| 38 | Token đúng scope nhưng object khác tenant | Domain policy reject |
| 39 | Token hết `exp`, cached active | Không chấp nhận |
| 40 | Revoke token khi cache active | Đo revoke-to-deny |
| 41 | Old introspection active đến sau new deny | New deny thắng |
| 42 | AS-A token được introspect sai AS-B do header giả | Không gửi token sang host không tin cậy |
| 43 | Cache issuer A được dùng cho B | Không dùng chéo metadata |
| 44 | Client cố điều khiển `introspection-uri` | Không chấp nhận SSRF |
| 45 | DPoP-bound access token thiếu proof | Không fallback Bearer |
| 46 | DPoP `cnf.jkt` khác proof public key | Reject |
| 47 | DPoP `jti` bị replay | Reject theo policy |
| 48 | mTLS-bound token cert khác `cnf.x5t#S256` | Reject |
| 49 | Gateway tự khai `X-Client-Cert` từ caller | Không tin |
| 50 | App có session cookie và Bearer user khác nhau | Policy xác định một principal, không mơ hồ |
| 51 | BFF cookie auth dùng custom Bearer cookie parser | Threat model CSRF được đánh giá |
| 52 | CSRF vô hiệu trên app cookie-based | Test phát hiện thiếu bảo vệ |
| 53 | Custom resolver không được gắn đúng chain | Integration test phát hiện |
| 54 | Admin/debug route ngoài SecurityFilterChain | Integration test phát hiện |
| 55 | Query token bị loại khỏi resolver nhưng vẫn trong gateway log | Logging check phát hiện |
| 56 | Token dài bất thường gây nhiều introspection calls | Header size/rate limit |
| 57 | Token spraying từ nhiều IP/clients | Concurrency/backpressure/AS rate limiting |
| 58 | `BearerTokenAuthenticationFilter` không gọi introspector với token hợp lệ | End-to-end test phát hiện |
| 59 | Mock `opaqueToken()` pass nhưng resolver bỏ qua | Test HTTP header thật bổ sung |
| 60 | AS mock nhận request không có Basic caller auth | Contract test phát hiện |
| 61 | AS mock nhận bearer token trong URL query | Contract test phát hiện |
| 62 | WebFlux app dùng servlet BearerTokenResolver | Architecture review phát hiện |
| 63 | Proxy canonicalize header khác giữa staging và prod | Gateway integration tests phát hiện |
| 64 | Custom error handler trả raw token trong response | Security test chặn |
| 65 | OAuth `invalid_request` nhưng ứng dụng trả 200 | Negative test phát hiện |
| 66 | OAuth `invalid_token` bị map thành `insufficient_scope` | Error classification test phát hiện |
| 67 | No token + optional endpoint | Chỉ public endpoint được phép theo route policy |
| 68 | No token + protected endpoint | 401 |
| 69 | Internal header được phép chỉ trong migration route | Ngoài route bị reject |
| 70 | Cấu hình legacy query support chưa có deadline | Security governance review |
| 71 | Caller secret của AS vô tình log bởi custom resolver | Logging check chặn |
| 72 | Opaque token khác dạng `opq_` nhưng AS active | Không reject do prefix giả định |
| 73 | Authorization header Bearer với token có dấu `+`/`/`/`=` hợp lệ | Parser theo RFC và contract |
| 74 | Cookie user A + Bearer user B | Không tự chọn principal không kiểm soát |
| 75 | Spring Security upgrade thay behavior parser | Contract regression tests phát hiện |
| 76 | AS outage nhưng custom resolver trả fallback admin | Fail-open test chặn |
| 77 | Token revocation event bị đảo thứ tự | Deny marker/version bảo toàn |
| 78 | Dữ liệu tenant bị thay đổi sau cached authentication | Domain authorization vẫn áp hiện hành |
| 79 | Authorization header bị truyền cho outbound AS như caller Basic | HTTP contract test phát hiện |
| 80 | Resolver không in raw credential cả trên exception path | Redaction test đạt |

**Không dùng token thật bị lộ để thử request lên API ngoài thẩm quyền.** Test nên dùng synthetic tokens, mocked AS và môi trường được cho phép; kiểm thử gateway/proxy phải đi qua đúng đường mạng dự định.

## 24. Thực hành theo tình huống

### Tình huống A — Một Spring API mới, chỉ nhận Bearer header

**Mục tiêu:** Giữ mặc định; không thêm attack surface legacy.

```yaml
# Ví dụ cấu hình token validation, không tự cần custom resolver
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}
```

Các bước:

1. Bật `oauth2ResourceServer(...opaqueToken...)`.
2. Chỉ dùng `Authorization: Bearer`.
3. Test thiếu token → protected route từ chối.
4. Test đúng token → AS introspection.
5. Test active=false, wrong audience, thiếu scope và wrong tenant.
6. Test logs không có credential.
7. Đo introspection latency và revocation SLO.

**Kết luận:** Không cần custom resolver nếu không có yêu cầu thay đổi extraction.

### Tình huống B — Chặn duplicate Authorization headers

**Mục tiêu:** Chuẩn hóa hành vi nhiều lớp proxy/container.

1. Tạo `StrictHeaderBearerTokenResolver`.
2. Gắn vào `oauth2ResourceServer(...bearerTokenResolver(...))`.
3. Test với `MockHttpServletRequest`.
4. Test gateway/proxy thật có duplicate headers.
5. Kiểm tra error response không lộ token.
6. Không đổi `OpaqueTokenIntrospector` nếu chỉ thay extraction.

### Tình huống C — Header nội bộ từ API gateway

**Mục tiêu:** Migration sang `X-Internal-Authorization` trong nội bộ.

1. Gateway strip/overwrite header do client tự gửi.
2. Backend chặn direct access và xác thực service identity.
3. Middleware đã xác thực gateway tạo request attribute nội bộ.
4. Custom resolver chỉ nhận internal header sau attestation.
5. Reject cả standard+internal cùng có token.
6. Token vẫn được introspect như bình thường.
7. Test bị giả header qua direct backend, Internet và đường proxy khác.
8. Đặt deadline gỡ custom header khi migration kết thúc.

**Nếu không thiết lập được những điều kiện trên, không triển khai custom header resolver.**

### Tình huống D — Legacy client gửi `access_token` trong form body

**Mục tiêu:** Hỗ trợ tạm thời, không mở toàn hệ thống.

1. Xác định đúng client/endpoint và deadline migration.
2. Kiểm tra RFC 6750 về HTTP method/content type.
3. Giới hạn route và bảo vệ body logs.
4. Không chấp nhận đồng thời header+form token.
5. Test parser với token có ký tự đặc biệt.
6. Theo dõi lưu lượng legacy không ghi raw token.
7. Chuyển client về `Authorization: Bearer` và tắt option legacy.

### Tình huống E — DPoP token gửi qua endpoint Bearer cũ

**Mục tiêu:** Không làm mất sender constraint.

1. Xác định token profile và authentication scheme.
2. Không coi `Authorization: DPoP ...` như Bearer chỉ vì muốn reuse resolver.
3. Verify DPoP proof, `cnf.jkt`, `ath`, `htm`/`htu`, `iat`/`jti`.
4. Không fallback Bearer nếu token bound yêu cầu proof.
5. Kiểm tra gateway URL reconstruction/proof nonce và anti-replay state.
6. Thử token string bị lộ nhưng holder key không bị lộ → reject.

## 25. Runbook xử lý sự cố custom resolver

### 25.1. “Token hợp lệ nhưng API trả 401”

Kiểm tra theo thứ tự:

1. Request thực gửi `Authorization` hay một header khác?
2. Custom resolver đã được gắn vào đúng `SecurityFilterChain`?
3. Có hai headers hoặc token sources mâu thuẫn không?
4. Token bị parser từ chối vì cú pháp gì?
5. Nếu resolver trả token, `OpaqueTokenIntrospector` có gọi AS không?
6. AS trả HTTP 200 `active:false` hay lỗi caller authentication HTTP 401?
7. Audience/issuer/token type/expiration có phù hợp không?
8. Cache/deny overlay có chặn không?
9. Gateway có strip/replace header trước khi backend nhận không?

**Không tự bật `permitAll` hoặc nhận token từ query** chỉ để tránh 401.

### 25.2. “POST bị 403, GET vẫn được”

Có thể là:

- GET yêu cầu `SCOPE_orders.read` nhưng POST yêu cầu `SCOPE_orders.write`.
- Domain policy không cho phép thao tác ghi.
- App dùng cookie/session và CSRF đang hoạt động.
- Method security annotation chặn.
- Token active nhưng token profile không có quyền ghi.

Thay resolver thường **không sửa được lỗi thiếu scope/CSRF/domain authorization**.

### 25.3. “Gateway nội bộ hoạt động, gọi backend trực tiếp vẫn được”

Nếu backend chấp nhận `X-Internal-Authorization` do caller ngoài cung cấp, đó là lỗ hổng trust boundary. Cần:

- Chặn đường bypass network.
- Xác thực gateway identity.
- Strip/overwrite inbound headers.
- Reject internal header chưa có attestation.
- Kiểm tra cả debug/admin routes.
- Đo test ingress/proxy thực tế, không chỉ unit test resolver.

### 25.4. “Token đã bị revoke vẫn dùng được”

Resolver chỉ lấy token, không sở hữu revoke state. Kiểm tra:

- AS thực sự đánh dấu token inactive?
- AS có hỗ trợ revoke AT hay chỉ RT/grant?
- RS cache `active:true` còn TTL?
- Revocation event tới mọi replica chưa?
- Có stale allow response ghi đè deny?
- Có gateway/backend bypass?
- Client có token khác cùng grant vẫn active?

Đo **revoke-to-deny** và chỉ đóng incident sau khi scope liên quan được xác minh.

### 25.5. “AS bị quá tải sau khi thay resolver”

Custom resolver có thể làm số request introspection tăng nếu bắt đầu nhận token ở body/query hoặc tạo retry sai. Kiểm tra:

- QPS token candidate trên mỗi route.
- Số token unique, size và invalid-input rate.
- AS HTTP status/latency.
- Resolver có gọi AS trực tiếp ngoài introspector không?
- Cache TTL/invalidation có đúng?
- Rate limit/concurrency/backpressure ở ingress.

Không sửa bằng **fail-open authentication**.

## 26. Checklist production cho Bearer token resolver tùy biến

1. **Biết rõ trách nhiệm:** resolver lấy raw token, không làm token authentication/authorization.
2. **Ưu tiên `Authorization: Bearer`**, không cần custom nếu không có yêu cầu.
3. **Chỉ dùng `BearerTokenResolver` trên Servlet stack** đúng phiên bản Spring Security.
4. **Giữ form/query support tắt mặc định** nếu không có legacy contract.
5. **Không truyền token trong URL**; có kiểm soát tránh token leakage.
6. **Không chấp nhận nhiều nguồn Bearer token** trong một request.
7. **Reject duplicate Authorization/internal headers** ở ingress và application khi cần.
8. **Không tự parse Bearer bằng `split`/regex thiếu đầy đủ**; dùng `DefaultBearerTokenResolver` làm delegate.
9. **Không log raw token, cookie, DPoP proof hoặc introspection credentials**.
10. **Khi thiếu token, protected route vẫn phải deny** theo `SecurityFilterChain`.
11. **Malformed bearer credential không được biến thành anonymous fallback lỏng lẻo**.
12. **Gắn custom resolver vào đúng security chain**; kiểm tra multiple chains/order.
13. **Custom internal header chỉ được tin từ gateway đã xác thực**, không theo tên header.
14. **Chặn direct backend bypass** bằng network/service authentication.
15. **Gateway strip header từ client** và canonicalize duplicate/conflicting credentials.
16. **Không dùng source header/URL để chọn AS endpoint**; chống SSRF/exfiltration.
17. **Đừng trộn Cookie session và Bearer principal** mà chưa định nghĩa trust/CSRF.
18. **Tách BFF session cookie khỏi Resource Server Bearer header** khi phù hợp.
19. **Opaque token vẫn cần RFC 7662 introspection** và caller authentication RS→AS.
20. **Check `active` boolean true**, không chỉ dựa HTTP 200 từ AS.
21. **Check audience và scope exact**, không substring/prefix.
22. **Domain owner/tenant/ACL authorization** vẫn cần sau token validation.
23. **Sender-constrained DPoP/mTLS phải verify proof**; resolver không đủ.
24. **Không tự đoán JWT/opaque bằng chuỗi** để bypass validation profile.
25. **Cache metadata hữu hạn**, không vượt `exp` và không làm stale allow thắng revoke.
26. **Fail closed khi AS mất kết nối**, không trả principal giả.
27. **Timeout/rate limit/connection pool** để tránh introspection storm.
28. **Unit tests cho `resolve`**: missing, malformed, duplicate, internal headers.
29. **Integration tests qua Spring filter chain**: 401/403, aud/scope/object.
30. **AS HTTP contract tests**: RFC 7662 request, caller auth, errors và revoked state.
31. **Gateway/proxy end-to-end tests**: direct bypass, canonicalization, forwarded headers.
32. **Kiểm tra WebFlux dùng converter reactive**, không import Servlet API.
33. **Theo dõi metrics extraction errors nhưng không lộ token**.
34. **Có kế hoạch gỡ compatibility code** sau migration.
35. **Review API theo phiên bản Spring Boot/Security thực tế** trước khi merge/deploy.

**Kết luận:** **Resolver tùy biến trong Bearer token filter** là công cụ thay đổi **cách Spring Security trích xuất access token từ HTTP request**, không phải một cách mới để xác minh token. Trong Resource Server dùng **opaque access token**, chuỗi đã trích xuất vẫn phải đi qua **`OpaqueTokenIntrospector`**, AS introspection (RFC 7662) và kiểm tra audience, scope, expiration, revocation, sender proof và domain authorization. Custom resolver có giá trị khi cần xử lý duplicate headers hoặc migration qua gateway đáng tin, nhưng nó cũng có thể tạo lỗ hổng nếu đọc token từ URL/cookie/header tự khai, chọn tùy ý giữa nhiều credentials hoặc bỏ qua lỗi. **Giữ một nguồn token rõ ràng, không làm lộ credential, bảo vệ trust boundary và kiểm thử đường HTTP thật** là cốt lõi của thiết kế an toàn.

### Tài liệu tham khảo

- **RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage:** `Authorization: Bearer`, form/query token transport, `invalid_request`/`invalid_token`/`insufficient_scope`.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** roles client/AS/RS, grant, scope và token lifecycle.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, metadata và nguồn trạng thái opaque access token.
- **RFC 7009 — OAuth 2.0 Token Revocation:** thu hồi token và liên hệ với RS cached state.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** token audience/resource binding.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS và sender-constrained tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** DPoP authorization scheme, proof và replay checks.
- **RFC 7638 — JSON Web Key (JWK) Thumbprint:** thumbprint dùng trong DPoP key binding.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** token security và khuyến nghị bảo vệ OAuth.
- **RFC 9110 — HTTP Semantics:** authentication fields và thông tin ngữ nghĩa HTTP.
- **Spring Security Reference — OAuth 2.0 Resource Server / Bearer Tokens:** Bearer token resolution và filter chain.
- **Spring Security API — `BearerTokenResolver` / `DefaultBearerTokenResolver`:** extension points của Servlet stack.
- **Spring Security Reference — OAuth 2.0 Resource Server / Opaque Token:** introspection và principal mapping.
- **Spring Security Reference — Reactive OAuth 2.0 Resource Server:** `ServerBearerTokenAuthenticationConverter` và WebFlux.
- **OWASP API Security Top 10:** Broken Object Level Authorization và API controls.
- **OWASP Logging Cheat Sheet:** tránh rò access token qua logs và traces.
- **OWASP Cross-Site Request Forgery Prevention Cheat Sheet:** khi dùng cookie/session trong browser.
- **OWASP Secrets Management Cheat Sheet:** bảo vệ introspection caller credentials.
