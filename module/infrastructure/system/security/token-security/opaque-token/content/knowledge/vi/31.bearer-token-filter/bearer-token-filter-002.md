# BearerTokenResolver trong Spring Security: lấy Bearer access token đúng cách trước khi introspection

## 1. Bối cảnh: ai đọc token từ một HTTP request?

Giả sử `orders-api` là **Resource Server (RS)** viết bằng **Spring Boot và Spring Security**, còn **Authorization Server (AS)** cấp một **opaque access token** cho Client. Request:

```http
GET /api/orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer otk_example_8N9x
Accept: application/json
```

Spring Security cần tách phần **giá trị access token** từ HTTP request rồi mới xác minh token đó có hợp lệ không. Thành phần chuyên làm công việc **trích xuất Bearer token** trong Servlet stack là **`BearerTokenResolver`**. Một triển khai phổ biến là **`DefaultBearerTokenResolver`**.

Những điều khác nhau phải được giữ tách biệt:

- **Resolver:** Tìm Bearer credential trong request, phát hiện một số cách trình token không hợp lệ.
- **Bearer authentication filter:** Đưa token vừa tìm được vào luồng xác thực của Spring.
- **Opaque token introspector:** Hỏi AS xem token đang `active` hay không và lấy metadata cần thiết.
- **Authentication/authorization:** Xây dựng principal/authorities và quyết định request có quyền đi tiếp hay không.

**Resolver không biết token bị revoke chưa, có scope nào hoặc dành cho audience nào.** Một chuỗi có cú pháp Bearer hợp lệ **chưa phải** access token đáng tin.

Trong chương **Bearer token filter**, bài **“BearerTokenResolver”** thuộc module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Nội dung hướng dẫn cách chọn vị trí nhận token, kiểm soát HTTP header và proxy, cấu hình Spring Security cho opaque token, xử lý lỗi, giới hạn các nguồn credential, đồng thời liên hệ tới **introspection, issuer, audience, scope, expiration, revocation, cache và khả năng chịu lỗi**.

> **Nguyên tắc:** Chỉ lấy credential từ **nguồn đã được cấu hình và tin cậy**, không suy danh tính/quyền bằng cách parse chuỗi token, và không mở rộng cách nhận Bearer token nếu không có nhu cầu thật cùng biện pháp chống rò rỉ.

## 2. Vị trí của BearerTokenResolver trong luồng Servlet

```mermaid
flowchart TD
    C[OAuth Client] -->|HTTP request + Bearer credential| S[Spring Servlet SecurityFilterChain]
    S --> F[BearerTokenAuthenticationFilter]
    F --> R[BearerTokenResolver]
    R -->|Token string hoặc null / lỗi| F
    F --> M[AuthenticationManager]
    M --> P[OpaqueTokenAuthenticationProvider]
    P --> I[OpaqueTokenIntrospector]
    I -->|Authenticated RFC 7662 introspection| A[Authorization Server]
    A -->|active + metadata| I
    P --> T[BearerTokenAuthentication]
    T --> X[SecurityContext]
    X --> Z[Scope / route / object authorization]
    Z --> B[Controller / service]
```

Trong Spring Security **6.x Servlet** (và các phiên bản có tích hợp tương đương), luồng thường diễn ra như sau:

1. `FilterChainProxy` chọn `SecurityFilterChain` phù hợp.
2. `BearerTokenAuthenticationFilter` sử dụng `BearerTokenResolver` đọc credential.
3. Nếu tìm thấy token, filter tạo **`BearerTokenAuthenticationToken`** và gọi `AuthenticationManager`.
4. Với opaque resource server, **`OpaqueTokenAuthenticationProvider`** dùng `OpaqueTokenIntrospector` để xác minh qua AS.
5. Nếu thành công, Spring tạo `Authentication` đã xác thực, thường là **`BearerTokenAuthentication`**, chứa principal/authorities và đưa vào `SecurityContext`.
6. Tầng **route/method authorization** và chính sách nghiệp vụ quyết định có được truy cập tài nguyên không.

Spring Security có thể tùy biến filter chain, authentication manager và error handling. **Thứ tự cụ thể của toàn bộ filter không phải một danh sách bất biến** cho mọi ứng dụng và phiên bản.

## 3. Hợp đồng của interface BearerTokenResolver

Trong Servlet Resource Server, interface có hình thức khái quát:

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;

public interface BearerTokenResolver {
    String resolve(HttpServletRequest request)
        throws OAuth2AuthenticationException;
}
```

Đoạn trên nhằm diễn giải **hợp đồng API**: import thực tế của interface nằm trong package `org.springframework.security.oauth2.server.resource.web`. Không cần tự định nghĩa lại interface khi viết ứng dụng Spring Security.

| Kết quả `resolve(request)` | Ý nghĩa đối với filter |
| --- | --- |
| Trả **chuỗi token** | Có credential để gửi vào bước xác thực kế tiếp |
| Trả **`null`** | Không tìm thấy Bearer credential theo nguồn/cú pháp được resolver nhận diện |
| Ném **`OAuth2AuthenticationException`** | Request trình credential sai quy tắc, mâu thuẫn hoặc vi phạm policy resolver |

**Không trả `""` hoặc một principal giả để thay cho token vắng mặt.** `null` là tín hiệu không có token được trích xuất; request có được đi tiếp hay không còn do các filter và rule authorization khác quyết định.

**Không đặt network call introspection trong resolver** nếu không có lý do kiến trúc đặc biệt: đó là trách nhiệm của authentication provider/introspector. Đưa lookup vào resolver dễ tạo **hai lần xác minh, exception mapping khó kiểm soát hoặc bỏ qua pipeline Spring**.

## 4. DefaultBearerTokenResolver: hành vi mặc định an toàn nhất để bắt đầu

`DefaultBearerTokenResolver` là triển khai chuẩn của Spring Security cho **Servlet**:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

@Bean
BearerTokenResolver bearerTokenResolver() {
    return new DefaultBearerTokenResolver();
}
```

Hành vi quan trọng của resolver mặc định trong Spring Security 6.x:

- Đọc access token từ **`Authorization` header theo Bearer scheme**.
- **Không cho phép mặc định** token được trình qua form field `access_token` trong HTTP request body.
- **Không cho phép mặc định** token được trình qua URI query parameter `access_token`.
- Nếu request trình token không đúng cú pháp hoặc dùng nhiều phương thức được chấp nhận đồng thời, resolver có thể ném lỗi OAuth Bearer tương ứng.
- **Không introspect** và **không xác thực JWT signature**. Resolver chỉ lấy credential.

Ví dụ được chấp nhận về mặt vị trí trình token:

```http
Authorization: Bearer otk_example_8N9x
```

Ví dụ resolver mặc định **không coi là cách trình Bearer token tương đương**:

```http
GET /api/orders/42?access_token=otk_example_8N9x HTTP/1.1
Host: orders-api.example.test
```

Trường hợp query ở trên thường khiến resolver **không lấy token từ query**; nếu request cần xác thực, authorization sẽ từ chối vì không có Bearer credential hợp lệ từ nguồn đã cấu hình. Những trường hợp malformed hoặc mâu thuẫn có thể tạo lỗi từ resolver; **không dựa vào một HTTP status cố định nếu chưa test cấu hình đang chạy**.

## 5. RFC 6750: các phương thức truyền Bearer token

**RFC 6750** mô tả sử dụng OAuth 2.0 Bearer token trong HTTP, trong đó có:

| Phương thức | Hình thức | Khuyến nghị cho RS Spring |
| --- | --- | --- |
| **Authorization header** | `Authorization: Bearer <token>` | **Ưu tiên mặc định** qua TLS |
| **Form-encoded body** | `access_token=<token>` trong HTTP form POST phù hợp | Chỉ bật nếu có lý do compatibility và đáp ứng đầy đủ điều kiện |
| **URI query** | `?access_token=<token>` | **Tránh** vì log, history, Referer và leak |

**Không trình một token bằng nhiều phương thức cùng lúc.** RFC 6750 yêu cầu Client **không dùng nhiều hơn một phương thức để truyền token trong cùng request**. Nếu một gateway nhận cả Bearer header lẫn query token và chọn “cái hợp lệ”, nó tạo khả năng **credential confusion** và có thể phá audit.

RFC 6750 mô tả khả năng truyền bằng form/query trong điều kiện cụ thể; **điều đó không có nghĩa mọi Spring RS buộc phải chấp nhận cả ba cách**. Cấu hình header-only là lựa chọn giảm bề mặt rò và dễ kiểm soát hơn.

## 6. Cú pháp Bearer header: tên scheme khác giá trị token

Theo Bearer token syntax ở RFC 6750, phần credential được định dạng như:

```text
Authorization: Bearer <b64token>

b64token:
  ký tự được cho phép theo RFC 6750:
  chữ cái, chữ số, "-", ".", "_", "~", "+", "/"
  và dấu "=" ở cuối theo cú pháp.
```

**Điểm phân biệt:**

- Tên **authentication scheme** `Bearer` không được dùng để suy token có case-insensitive hay không; **giá trị access token thường phải được đối xử như chuỗi opaque có phân biệt chữ hoa/thường**.
- **Không trim, lowercase, split hoặc Base64-decode** raw token rồi gửi một giá trị khác đến AS.
- Khoảng trắng, dấu phẩy, ký tự xuống dòng hoặc giá trị header bị ghép có thể tạo credential malformed.
- Header `Authorization: Basic ...` **không phải Bearer credential**; có thể được xử lý bởi cơ chế authentication khác nếu cấu hình.
- Header `DPoP` của sender-constrained token **không được tự coi là Bearer**; nó thuộc profile có proof khác.

`DefaultBearerTokenResolver` kiểm một cú pháp theo Spring implementation. Nếu hệ thống có yêu cầu tương thích bất thường, hãy kiểm định với **đúng version Spring**, không âm thầm sửa chuỗi trong Controller để “tự hỗ trợ”.

## 7. Ví dụ request và kết quả trích xuất

| Request | Resolver header-only thường làm gì? | Ý nghĩa bảo mật |
| --- | --- | --- |
| `Authorization: Bearer otk_A1` | Trả `otk_A1` | **Chưa phải token hợp lệ**, cần introspection |
| Không có `Authorization` | Trả `null` | Protected route vẫn cần authentication |
| `Authorization: Basic abc...` | Không trích Bearer | Không chuyển Basic thành Bearer |
| `Authorization: DPoP token...` | Không trích Bearer theo resolver mặc định | DPoP cần profile verifier riêng |
| `GET /api?access_token=otk_A1` | Không đọc query mặc định | Tránh credential qua URL |
| POST form có `access_token=otk_A1` | Không đọc form mặc định | Giảm đường rò request body |
| `Authorization: Bearer` không có token | Sai/thiếu credential theo parser | Không cấp quyền |
| `Authorization: Bearer A1 B2` | Malformed | Không chọn một phần chuỗi làm token |
| `Authorization: Bearer A1` và query `access_token=B2` | Query không được nhận theo default | Khi bật nhiều nguồn phải từ chối xung đột |
| Header nhiều dòng hoặc duplicate | Phụ thuộc Servlet/proxy normalization và Spring implementation | Test nhằm chặn ambiguity/header smuggling |

**Không khẳng định resolver luôn phát hiện mọi biến thể duplicate header ở mọi Servlet container và reverse proxy.** Hạ tầng phía trước có thể chuẩn hóa/gộp headers trước khi Java nhìn thấy. Cần có **policy canonicalization tại edge**, kiểm thử từng hop và từ chối các trường hợp không rõ ràng.

## 8. Từ `resolve()` đến `BearerTokenAuthenticationToken`

Một lỗi nhầm phổ biến là nghĩ `BearerTokenResolver` “đăng nhập” user. Thực tế:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant F as BearerTokenAuthenticationFilter
    participant R as BearerTokenResolver
    participant M as AuthenticationManager
    participant P as OpaqueTokenAuthenticationProvider
    participant A as Authorization Server
    C->>F: GET /api/orders/42, Authorization Bearer T1
    F->>R: resolve(request)
    R-->>F: T1 (raw credential)
    F->>M: BearerTokenAuthenticationToken(T1)
    M->>P: authenticate(request token)
    P->>A: Introspection T1 bằng credential của RS
    A-->>P: active + metadata theo caller policy
    P-->>M: Principal và GrantedAuthorities
    M-->>F: Authenticated result
    Note over F: Authentication được đặt vào SecurityContext
```

Resolver không:

- Cấp access token hoặc refresh token.
- Kiểm chữ ký JWT.
- Gọi `/introspect` hoặc `/revoke`.
- Phân biệt issuer/audience/scope từ một opaque token string.
- Tạo `sub` từ HTTP header hoặc suy quyền cho request.
- Kiểm quyền với đơn hàng, tenant hoặc object.

Tách trách nhiệm giúp **test độc lập parser HTTP**, **test introspection response** và **test business authorization** mà không trộn các lỗi.

## 9. Cấu hình Spring Boot Resource Server với opaque token

Ví dụ môi trường **Spring Boot 3.x / Spring Security 6.x Servlet MVC**:

```kotlin
// build.gradle.kts
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

```yaml
# application.yml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-api
          client-secret: ${RS_INTROSPECTION_CLIENT_SECRET}
```

- `client-id` và `client-secret` ở đây là **credential của RS đối với AS introspection endpoint**, không phải access token của Client.
- Secret thật phải được cấp qua **secret manager/runtime injection**, không commit vào YAML.
- `introspection-uri` phải là **AS endpoint được cấu hình tin cậy**, qua TLS; không lấy từ request của Client.
- Những thông số trên giúp Spring kết nối **introspection**, nhưng **không tự bảo đảm mọi rule issuer/audience/tenant hoặc sender-binding của ứng dụng đã được kiểm**.

`BearerTokenResolver` chỉ xác định **token nằm đâu trong HTTP request tới RS**; Spring Boot properties vừa nêu xác định **RS hỏi AS ở đâu và bằng credential nào**. Đây là hai trust boundary độc lập.

## 10. Cấu hình SecurityFilterChain theo Bearer header mặc định

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ApiSecurityConfiguration {

  @Bean
  BearerTokenResolver bearerTokenResolver() {
    DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
    resolver.setAllowFormEncodedBodyParameter(false);
    resolver.setAllowUriQueryParameter(false);
    return resolver;
  }

  @Bean
  SecurityFilterChain apiSecurity(
      HttpSecurity http,
      BearerTokenResolver bearerTokenResolver) throws Exception {
    return http
        .securityMatcher("/api/**")
        // Chỉ phù hợp với API stateless thực sự dùng bearer header,
        // không sao chép vào ứng dụng browser dựa vào session cookie.
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .bearerTokenResolver(bearerTokenResolver)
            .opaqueToken(Customizer.withDefaults()))
        .build();
  }
}
```

**Vì sao cấu hình tường minh hai cờ `false`?** Đó cũng là hành vi mặc định được dùng phổ biến, nhưng khai báo rõ có ích khi review **policy nhận credential**. Nếu một thư viện khác hoặc đoạn code cũ đã bật query/form parameter, đoạn cấu hình này thể hiện ý định **header-only**.

**Giới hạn của ví dụ:**

- `securityMatcher("/api/**")` chỉ bảo vệ các route khớp chain này. Cần một **fallback chain hoặc policy deny-by-default** cho các route khác.
- Không có sẵn **issuer/audience validation tùy hợp đồng**, object authorization hay DPoP/mTLS verifier.
- `csrf().disable()` là quyết định phụ thuộc **API chỉ nhận bearer header**; không dùng bừa cho BFF/session cookie.
- `SCOPE_orders.read` đến từ **GrantedAuthority sau authentication**, không phải do resolver cấp.
- Các tên DSL có thể thay đổi theo version Spring; đối chiếu API thực chạy.

## 11. Spring mapping scope: resolver không cấp GrantedAuthority

AS introspection có thể trả:

```json
{
  "active": true,
  "scope": "orders.read orders.write",
  "sub": "orders-sub-24",
  "iss": "https://auth.example.test",
  "aud": ["https://orders-api.example.test"],
  "exp": 1893456000
}
```

Spring opaque-token support thường ánh xạ các scopes thành authorities như:

```text
SCOPE_orders.read
SCOPE_orders.write
```

Sau đó `hasAuthority("SCOPE_orders.read")` cho phép route đọc nếu authentication hợp lệ. **Resolver không biết nội dung `scope` và không sinh authorities**.

Nên phân biệt:

- **Requested scope**: Client xin từ AS.
- **Granted scope**: AS thực sự cấp theo grant.
- **Required scope**: RS đòi cho endpoint cụ thể.

Scope là danh sách token phân tách bằng dấu cách theo OAuth, **phân biệt chữ hoa/thường và không có hierarchy tự động**. `orders.readall` không phải `orders.read`; token `orders.read` không tự được `orders.write`.

Cuối cùng, **route scope vẫn không thay quyền theo đối tượng**: `orders.read` không mặc định cho phép xem đơn hàng của mọi người hoặc mọi tenant.

## 12. Vì sao kiểm issuer, audience, expiry ở bước sau resolver?

Trước introspection, RS chỉ có một chuỗi **opaque**:

```text
raw token = otk_example_8N9x
```

Resolver không thể đáng tin đọc:

```text
issuer      = ?
audience    = ?
scope       = ?
subject     = ?
expiration  = ?
revoked     = ?
```

Các thông tin đó phải đến từ **AS đã được xác thực và tin cậy**, rồi được RS kiểm theo hợp đồng:

| Metadata | Ý nghĩa | Nếu thiếu/sai theo policy RS |
| --- | --- | --- |
| `active` | Token đang có hiệu lực trong ngữ cảnh introspection | Không tạo principal nếu không true |
| `iss` | Issuer được RS chấp nhận | Từ chối nếu hợp đồng đòi mà thiếu/sai |
| `aud` | Token dành cho `orders-api` | Từ chối token của resource khác |
| `scope` | Quyền thực sự được cấp | Không cấp quyền nếu thiếu `orders.read` |
| `exp` | Thời điểm token hết hiệu lực | Không cho token hết hạn; giới hạn cache theo lifetime |
| `sub`/`client_id` | Subject/Client identity | Không trộn user với Client hoặc issuer |
| `cnf` nếu áp dụng | Sender-binding metadata | Không bỏ qua proof DPoP/mTLS bắt buộc |

Theo **RFC 7662**, `active` là field bắt buộc của response thành công, các field còn lại là **tùy chọn theo chuẩn** nhưng có thể bắt buộc bởi **hợp đồng AS–RS**. Vì vậy RS cần đảm bảo **đủ bằng chứng theo policy**, không gán các trường vắng mặt giá trị mặc định “cho phép”.

## 13. Header-only là biện pháp giảm bề mặt rò Bearer token

Bearer token là **credential ai giữ được có thể sử dụng**, trừ khi có sender-binding hoặc kiểm soát bổ sung. Đưa token vào nhiều vị trí khác nhau làm tăng nguy cơ:

| Nơi token xuất hiện | Bề mặt rò điển hình |
| --- | --- |
| `Authorization` header | Reverse proxy/APM debug log nếu không redact |
| URI query `access_token` | Access log, browser history, analytics, Referer |
| Form body `access_token` | Request body logging, error report, tracing |
| Cookie | Browser gửi tự động, CSRF/session/cookie scope và logging |
| Custom header | Gateway/client mâu thuẫn, spoofing và log collector |
| URL path | Route logging, cache key, history, share link |

**Header-only không tự bảo đảm an toàn.** Gateway vẫn cần **xóa token khỏi access logs, traces, error responses và support tickets**. Client cần lưu token an toàn và sử dụng HTTPS.

Đừng viết middleware “tìm token ở bất cứ đâu”: ví dụ thử `Authorization`, rồi query, rồi cookie, rồi một header nội bộ; điều này làm **nguồn credential không rõ ràng** và mở đường bypass khi những nguồn có mức tin cậy khác nhau.

## 14. Tại sao Spring không bật token qua form body theo mặc định?

`access_token` trong **form-encoded body** là phương thức RFC 6750 có điều kiện. Spring cho phép bật một lựa chọn tương ứng:

```java
DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
resolver.setAllowFormEncodedBodyParameter(true);
resolver.setAllowUriQueryParameter(false);
```

Ví dụ chỉ để hiểu cơ chế:

```http
POST /api/legacy-operation HTTP/1.1
Host: orders-api.example.test
Content-Type: application/x-www-form-urlencoded

access_token=otk_example_A1&operation=status
```

**Không nên bật chỉ để hỗ trợ một Client có thể gửi Authorization header.** Theo RFC 6750, form transport có các điều kiện về **HTTP method, content type và body encoding**; không được coi mọi body JSON/multipart đều là cách trình Bearer token hợp lệ.

Đặc biệt:

- Form body không dùng cho **GET**, và phải tuân theo các điều kiện RFC/form handling.
- Token không được trình **đồng thời** ở header và body.
- Reverse proxy/HTTP middleware có thể đọc/log body, nên phải có redaction.
- Một API upload file, webhook hay BFF có thể có semantics body khác; không mở parser token toàn hệ thống chỉ để phục vụ một route legacy.
- Nếu phải duy trì compatibility, giới hạn **thời gian, Client, endpoint, TLS và test**.

Việc bật form không làm token đáng tin hơn: **sau extraction, introspection và authorization vẫn bắt buộc**.

## 15. Tại sao không nên bật token qua URI query?

Spring cho phép cấu hình:

```java
// Chỉ minh họa API có tồn tại, KHÔNG KHUYẾN NGHỊ cho production.
DefaultBearerTokenResolver unsafeResolver = new DefaultBearerTokenResolver();
unsafeResolver.setAllowUriQueryParameter(true);
```

Nếu một Client gửi:

```http
GET /api/orders/42?access_token=otk_example_A1 HTTP/1.1
Host: orders-api.example.test
```

thì token có thể lộ ra:

1. Reverse proxy, CDN và access log có lưu **full URL**.
2. Browser history hoặc bookmark.
3. Analytics và error tracking nhận URL.
4. `Referer` trong một số luồng điều hướng/tải tài nguyên.
5. Link được copy, screenshot, chat hoặc ticket hỗ trợ.
6. Cache key/URL replay và telemetry trên các tầng trung gian.

RFC 6750 **không khuyến nghị** dùng URI query parameter; chỉ xem xét ở những trường hợp hạn chế khi phương thức tốt hơn không khả dụng. Với API Spring hiện đại, **ưu tiên Authorization header** thay vì bật query fallback.

Nếu hệ thống cũ đã dùng query token, cần có kế hoạch **chuyển Client, loại bỏ log URL thô và thu hồi token đã lộ khi cần**, không chỉ “bật một flag” ở resolver.

## 16. Truyền token bằng nhiều nguồn cùng lúc là ambiguity

Giả sử request:

```http
POST /api/orders HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer T_header
Content-Type: application/x-www-form-urlencoded

access_token=T_body&action=read
```

Nếu RS bật cả form parameter và header, hai credential **T_header** và **T_body** tạo một tình huống mâu thuẫn. Kết quả an toàn là **từ chối request vì nhiều phương thức trình token**, không lấy “cái nào introspection active” hoặc “cái đầu tiên”.

Những anti-pattern khác:

- Gateway chọn `Authorization` nhưng ứng dụng chọn `access_token` query.
- Service mesh ưu tiên custom header còn Servlet container ưu tiên original header.
- Một filter của framework parse Bearer, filter khác parse cookie/session và kết hợp danh tính sai.
- Client gửi hai `Authorization` fields khác nhau, proxy gộp thành chuỗi mà parser mỗi hop hiểu khác.

**Định nghĩa đúng một nguồn credential có thẩm quyền cho mỗi security profile**. Nếu có nhiều hình thức authentication trên cùng endpoint, phải có **policy về precedence và conflict** đã thẩm định, không im lặng chọn kết quả có quyền cao nhất.

## 17. Custom header: khi nào phải thay tên header?

Spring cho phép thay header mà `DefaultBearerTokenResolver` đọc, ví dụ một hệ thống có reverse proxy **đã được tin cậy, kiểm soát trọn vẹn** chuyển credential vào một header nội bộ:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

@Bean
BearerTokenResolver gatewayBearerTokenResolver() {
    DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
    resolver.setBearerTokenHeaderName("X-Gateway-Authorization");
    resolver.setAllowFormEncodedBodyParameter(false);
    resolver.setAllowUriQueryParameter(false);
    return resolver;
}
```

Resolver vẫn xử lý Bearer credential ở **header được chọn**, không biến nó thành quyền mới. **Code này nguy hiểm nếu triển khai mà chưa bảo vệ boundary của gateway**.

Chỉ sử dụng nếu:

- Client bên ngoài **không thể truy cập trực tiếp RS** bỏ qua gateway.
- Gateway **xóa mọi `X-Gateway-Authorization` do Client gửi** và **tự ghi lại** từ nguồn đã kiểm soát.
- Gateway→RS dùng **TLS/mTLS hoặc kênh có xác thực và bảo vệ integrity**.
- Proxy/RS log **redact cả `Authorization` lẫn header custom**.
- Tài liệu chỉ rõ RS sẽ **không fallback** sang `Authorization`, query hay cookie nếu header trusted vắng mặt.
- Test thực tế xác nhận header spoofing, duplicate/conflict và bypass gateway bị chặn.

**Không đổi header chỉ vì frontend gặp CORS preflight**. CORS được xử lý bằng cấu hình origin/method/allowed headers phù hợp, **không phải lý do chuyển credential sang một nguồn thiếu trust**.

## 18. Trusted gateway contract: tránh header spoofing và auth bypass

```mermaid
flowchart LR
    U[Untrusted internet Client] --> G[Trusted API Gateway]
    G -->|Remove client-supplied internal header| K[Rewrite internal credential header]
    K -->|Authenticated network channel| R[Spring RS]
    U -. Direct connection must be denied .-> R
    R -->|BearerTokenResolver reads trusted header| F[Bearer authentication filter]
    F --> A[AS introspection]
```

**Mối đe dọa:** nếu một attacker tự gửi:

```http
X-Gateway-Authorization: Bearer stolen_or_attacker_token
```

và RS trực tiếp tin header đó, attacker có thể **đi vòng quy trình chuyển tiếp** của gateway. Nếu gateway cũng chuyển nguyên header Client gửi mà không ghi đè, custom header chỉ là **một Bearer header thứ hai**.

Các biện pháp bổ sung:

1. Ở edge: **strip/overwrite**, không append.
2. Trên mạng: **chặn direct-to-RS** và hạn chế nguồn gọi nội bộ.
3. Trong gateway: giữ semantics một credential/request, từ chối duplicate/ambiguous fields.
4. Trong RS: chỉ đọc header đã được ký kết, không bật fallback insecure.
5. Tại audit: lưu request ID, policy outcome; **không log giá trị token/header**.

Việc gateway chèn header chỉ bảo vệ **đường truyền credential**; **RS vẫn phải xác minh token qua AS** và kiểm scope/audience/quyền, trừ khi kiến trúc thay đổi trust boundary và chịu một security review riêng.

## 19. Khi nào cần tự triển khai BearerTokenResolver?

Số đông ứng dụng nên dùng **`DefaultBearerTokenResolver`**. Tự viết `BearerTokenResolver` chỉ nên làm khi có **yêu cầu rõ ràng chưa được cấu hình chuẩn đáp ứng**, ví dụ:

- Giới hạn **độ dài tối đa** của credential trước khi thực hiện network introspection.
- Thêm **policy từ chối** một trường hợp multi-header đã được edge normalize.
- Tích hợp một **trusted proxy contract** không thể chỉ giải quyết bằng `setBearerTokenHeaderName(...)`.
- Hỗ trợ một profile migration có kiểm soát cùng lịch loại bỏ cách truyền cũ.

Một custom resolver không nên:

- Parse chuỗi opaque thành `sub`/`scope` bằng regex.
- Dùng `Base64.getDecoder()` để quyết định ai được truy cập.
- Tự gọi `/introspect` rồi trả `"active"` hay tạo principal.
- Đọc cookie/query/header “cái nào có trước” mà không định nghĩa conflict.
- Trả token dự phòng cố định khi input thiếu.
- Log raw token để debug.

Ở production, custom resolver cần **unit test với request malformed/duplicate, integration test qua proxy thực và security review** vì sai sót ở đây ảnh hưởng mọi route được bảo vệ.

## 20. Ví dụ custom resolver: giới hạn độ dài trước introspection

Một custom resolver có thể **ủy quyền extraction cho `DefaultBearerTokenResolver`**, sau đó áp dụng policy độ dài. Không viết lại parser RFC 6750:

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpStatus;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.server.resource.BearerTokenError;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

public final class LengthLimitedBearerTokenResolver implements BearerTokenResolver {
  private final BearerTokenResolver delegate = new DefaultBearerTokenResolver();
  private final int maxLength;

  public LengthLimitedBearerTokenResolver(int maxLength) {
    if (maxLength <= 0) {
      throw new IllegalArgumentException("maxLength must be positive");
    }
    this.maxLength = maxLength;
  }

  @Override
  public String resolve(HttpServletRequest request)
      throws OAuth2AuthenticationException {
    String token = delegate.resolve(request);
    if (token == null) {
      return null;
    }
    if (token.length() > maxLength) {
      throw new OAuth2AuthenticationException(
          new BearerTokenError(
              "invalid_request",
              HttpStatus.BAD_REQUEST,
              "Bearer token exceeds the accepted length",
              null));
    }
    return token;
  }
}
```

Đăng ký **thay cho resolver mặc định**:

```java
@Bean
BearerTokenResolver bearerTokenResolver() {
    // Chỉ là giới hạn ví dụ; cần dựa trên token format của AS.
    return new LengthLimitedBearerTokenResolver(4096);
}
```

**Giới hạn:** 4096 chỉ là **giá trị minh họa**, không phải hạn mức RFC. Một số token format hoặc gateway có thể dùng giá trị dài hơn; chặn quá ngắn sẽ loại Client hợp lệ. Custom resolver không tự thay thế giới hạn header/body ở **web server và reverse proxy**, cũng không làm introspection đúng policy.

Spring Security có các exception/error classes theo phiên bản; cần đối chiếu import/constructor với **Spring Security version thực tế** và test HTTP error mapping. Error message **không chứa token**, tránh leak credential.

## 21. Resolver lỗi khác token validation lỗi ở đâu?

Giả sử ba request có cùng endpoint `GET /api/orders/42`:

| Request | Thành phần phát hiện | Nguyên nhân |
| --- | --- | --- |
| `Authorization: Bearer A B` | Resolver/parser | Header Bearer không có cú pháp được chấp nhận |
| `Authorization: Bearer T_revoked` | Introspector/provider | Token được trích xuất, nhưng AS trả `active:false` |
| `Authorization: Bearer T_active`, thiếu `orders.read` | Authorization | Token có thể active nhưng không có required authority |

Hai loại đầu đều không tạo authenticated principal hợp lệ, nhưng nguyên nhân khác nhau; loại thứ ba **có thể đã xác thực thành công** trước khi bị từ chối quyền.

Theo **RFC 6750**, error types thường gặp:

- **`invalid_request`**: request truyền credential sai cú pháp, nhiều cách trình token hoặc yêu cầu không hợp lệ.
- **`invalid_token`**: token đã hết hạn, revoked, malformed theo nghĩa token invalid hoặc không thể chấp nhận.
- **`insufficient_scope`**: token không đủ scope cần thiết cho tài nguyên.

Không suy mã HTTP chỉ từ tên exception ở một class; **Spring filter, entry point, access denied handler, custom adapter và version** cùng quyết định response. Cần test cả **body, status và `WWW-Authenticate`**.

## 22. HTTP status: 400, 401, 403 và lỗi introspection

| Trường hợp | Quyết định | HTTP/profile thường gặp |
| --- | --- | --- |
| Không có credential cho protected route | Chưa xác thực | **401** và Bearer challenge |
| Hai nguồn Bearer không hợp lệ cùng một request | Malformed request | **400 `invalid_request`** khi profile/mapping phù hợp |
| Header Bearer sai cú pháp | Không có credential hợp lệ | **400/401** tùy loại lỗi cụ thể và Spring mapping |
| Token đã revoke/expired | Invalid token | **401 `invalid_token`** |
| Token sai issuer/audience theo RS contract | Không đạt xác minh | **401 `invalid_token`** khi phù hợp |
| Token active nhưng thiếu scope | Authenticated nhưng thiếu quyền | **403 `insufficient_scope`** khi phù hợp |
| Token đúng scope nhưng sai owner/tenant | Không có quyền nghiệp vụ | **403** hoặc **404** theo contract |
| AS introspection timeout/5xx | Không thể xác minh | **Không cho phép**; **503** hoặc lỗi hạ tầng riêng sau khi cấu hình |

Ví dụ Bearer challenge khi token không hợp lệ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Ví dụ scope thiếu:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
Cache-Control: no-store
```

**Không công bố** token, secret, email, `sub`, raw introspection response hoặc nội dung policy nội bộ trong error details. Các `WWW-Authenticate` attributes cần tuân RFC/profile và cân bằng thông tin Client thật sự cần.

### Khi AS lỗi, không được giả thành `active:true`

Timeout, TLS lỗi, HTTP 5xx hoặc RS introspection credential sai **không có nghĩa** token user bị xác nhận invalid. Nhưng vì RS **không xác minh được**, request vẫn **phải bị từ chối**. Nếu cần phân biệt `503` với `401`, phải cấu hình **exception translation/error handling** theo phiên bản Spring; không giả định `DefaultBearerTokenResolver` hay `BearerTokenAuthenticationFilter` tự tách đầy đủ tất cả lỗi mạng.

## 23. `permitAll()` và Bearer token malformed: một tương tác cần test

Ví dụ muốn `GET /api/status` công khai:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/status").permitAll()
    .requestMatchers("/api/orders/**").hasAuthority("SCOPE_orders.read")
    .anyRequest().denyAll())
```

Với **request không có `Authorization`**, `/api/status` có thể đi tiếp vì authorization cho phép. Tuy nhiên, nếu Client gửi **`Authorization: Bearer ...` malformed** tới route này, **Bearer authentication filter** có thể xử lý token và phát lỗi **trước khi rule `permitAll()` được áp dụng**.

Đừng viết tài liệu “`permitAll()` nghĩa mọi header authentication đều bị bỏ qua”. Trong các ứng dụng có public endpoint, phải test rõ:

1. Không token → response public thành công.
2. Bearer token malformed → hành vi đã xác định, không lộ credential.
3. Token inactive → không vô tình cấp quyền do route công khai khi không mong muốn.
4. Nhiều `SecurityFilterChain` → request có đi vào đúng chain và filter hay không.

Nếu một endpoint phải **hoàn toàn bỏ qua xử lý Bearer** vì lý do giao thức, đó là vấn đề **security chain matching và thiết kế route**, không phải lý do cho resolver âm thầm bỏ qua header chỉ khi token không hợp lệ.

## 24. DPoP không chỉ là “Bearer ở header khác”

**DPoP — Demonstrating Proof-of-Possession (RFC 9449)** là cơ chế sender-constraining. Một DPoP access token có thể được trình theo profile:

```http
GET /api/orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: DPoP otk_dpop_bound_example
DPoP: <signed-proof-jwt>
```

Những yêu cầu chính của **Resource Server**:

- Xác minh proof JWT **được ký bởi khóa đúng** với binding của token, thường là `cnf.jkt`.
- Kiểm **`ath`** gắn proof với access token được trình.
- Kiểm method/URL **`htm`/`htu`** theo target URI được xác định đúng qua proxy.
- Kiểm `iat`, `jti` và **replay detection**; nonce nếu profile áp dụng.
- Bảo đảm token DPoP-bound **không được chấp nhận chỉ dưới Bearer scheme**.

**`DefaultBearerTokenResolver` không phải bộ kiểm DPoP**. Chỉ chuyển `Authorization: DPoP ...` thành `Authorization: Bearer ...` trong gateway có thể làm **mất proof-of-possession và tạo downgrade**, ngay cả khi chuỗi token trông giống opaque Bearer token.

Khi kiến trúc dùng DPoP, cần chọn **tích hợp/profile Spring phiên bản phù hợp hoặc một pipeline đã được thẩm định** để nhận đúng DPoP scheme, xác minh proof và binding. **Một resolver chỉ nhận chuỗi token chưa có ngữ cảnh đầy đủ để chứng minh sender-binding**.

## 25. mTLS-bound token: Bearer header có thể vẫn tồn tại

**mTLS certificate-bound access token (RFC 8705)** liên kết token với chứng chỉ TLS Client. Trong mô hình này request có thể vẫn dùng:

```http
GET /api/orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer otk_mtls_bound_example
```

nhưng **ngoài Bearer token**, RS hoặc gateway phải xác nhận **client certificate thực sự đã được xác thực ở TLS connection** và khớp binding metadata, thường là `cnf["x5t#S256"]`.

Vì thế:

- `BearerTokenResolver` chỉ lấy raw token.
- Introspection/metadata validation cho RS biết token bound với certificate nào.
- TLS/mTLS layer cung cấp **authenticated peer certificate**, không phải một string do Client tự khai.
- Sender-binding validator so certificate thumbprint đúng hợp đồng.
- Nếu proxy terminate TLS, phải có **trusted propagation contract**; không tin `X-Client-Cert` trực tiếp từ Internet.

**Đọc Bearer token đúng không đủ** để chấp nhận một mTLS-bound token. Nếu `cnf` bắt buộc nhưng không có peer certificate đáng tin, từ chối; không fallback thành bearer-only.

## 26. BearerTokenResolver không phân biệt opaque token với JWT

Resolver nhìn thấy:

```text
Authorization: Bearer <credential>
```

Nó không nên tự chọn trust policy dựa trên việc chuỗi có dấu chấm, có thể Base64-decode hay nhìn giống JWT. Những khác biệt thuộc **authentication provider/validator**:

| Tiêu chí | Opaque access token | JWT access token |
| --- | --- | --- |
| Resolver nhận token | Bearer header theo policy | Cũng là Bearer header theo policy |
| Xác minh | Thường `OpaqueTokenIntrospector` hỏi AS | `JwtDecoder` kiểm chữ ký và claims |
| Metadata | AS introspection response | Claims từ JWT đã xác thực |
| Expiration | AS state và `exp` theo contract | `exp` JWT và local validators |
| Revocation | AS trả `active:false`, còn cache lag | Cần state/denylist hoặc phương án bổ sung nếu revoke sớm |
| Scope/audience | RS kiểm introspection metadata | RS kiểm verified claims |
| Dữ liệu có thể đọc trực tiếp từ token | Không nếu opaque reference ngẫu nhiên | JWT JWS payload thường có thể đọc, chữ ký không mã hóa |

Để chuyển RS từ opaque introspection sang JWT validation cần **thay trust/validator contract và kiểm thử**, không chỉ cấu hình lại `BearerTokenResolver`.

Không biến `BearerTokenResolver` thành cơ chế “thử introspection; nếu lỗi thì decode JWT; nếu cả hai lỗi thì allow guest” — đó là một chuỗi **downgrade/fallback nguy hiểm** nếu không có profile và issuer trust được thiết kế rõ.

## 27. WebFlux không dùng Servlet BearerTokenResolver

Spring Security có **Servlet** và **Reactive WebFlux** pipelines khác nhau:

| Servlet MVC | Reactive WebFlux |
| --- | --- |
| `HttpServletRequest` | `ServerWebExchange` |
| `SecurityFilterChain` và `HttpSecurity` | `SecurityWebFilterChain` và `ServerHttpSecurity` |
| `BearerTokenResolver` | Reactive **`ServerAuthenticationConverter`** cho Bearer credential |
| `DefaultBearerTokenResolver` | Thường dùng **`ServerBearerTokenAuthenticationConverter`** |
| `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |

Ví dụ cấu hình Reactive ở mức minh họa:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Bean
SecurityWebFilterChain reactiveSecurity(ServerHttpSecurity http) {
  return http
      .authorizeExchange(auth -> auth
          .pathMatchers("/api/orders/**")
              .hasAuthority("SCOPE_orders.read")
          .anyExchange().denyAll())
      .oauth2ResourceServer(oauth2 -> oauth2
          .opaqueToken(Customizer.withDefaults()))
      .build();
}
```

Code trên có tính **định hướng**, không mô tả đầy đủ CSRF/cookie/trust/proxy/issuer/sender binding. Một Reactive application cần thiết kế **Bearer converter** phù hợp thay vì truyền một **Servlet `BearerTokenResolver`** vào WebFlux.

**Đừng dùng blocking introspection/network call trong reactive event loop** theo cách làm mất khả năng chịu tải. Bất kể stack nào, **nguồn token, validation, scope và quyền** vẫn phải được thực thi nhất quán.

## 28. Introspection cache không thuộc trách nhiệm resolver

Đối với opaque access token, mỗi request có thể khiến RS gọi introspection. Cache hợp lệ giúp giảm latency nhưng tạo **revocation staleness**. Thành phần thích hợp để cache **metadata đã xác minh** thường là decorator/tầng xung quanh introspector hoặc một dịch vụ validation riêng, **không phải resolver HTTP**.

```mermaid
flowchart TD
    H[HTTP request] --> R[BearerTokenResolver extracts T1]
    R --> C{Trusted introspection cache hit?}
    C -- No --> A[AS introspection]
    A --> V{Active and metadata policy valid?}
    V -- No --> D[Deny]
    V -- Yes --> K[Store bounded metadata snapshot]
    K --> X[Authenticated principal]
    C -- Yes --> X
    X --> P[Scope + object authorization]
```

Thiết kế cache cần:

1. **Key** theo token fingerprint/HMAC nội bộ, không đưa raw Bearer credential vào log/cache key công khai.
2. Tách **issuer, RS/caller identity, tenant/trust context** khi ảnh hưởng khả năng công bố metadata/quyết định.
3. TTL dương bị chặn bởi **`exp` nếu có**, ngân sách revoke staleness và policy.
4. Cache tối thiểu **các trường cần cho xác minh**; không dump email/PII nếu không cần.
5. **Không kéo dài stale cache khi AS timeout** rồi tự cấp quyền.
6. Có đường **invalidation/suspend issuer** nếu incident hoặc revoke cần chặn nhanh hơn TTL.

```text
positive_cache_ttl = min(
  configured_max_ttl,
  token_remaining_lifetime_if_known,
  revocation_staleness_budget,
  trust_policy_limit
)
```

**Resolver trả ra cùng một chuỗi token không có nghĩa mọi request dùng token đó có cùng authorization.** Quyền trên object, tenant, trạng thái token và sender proof (nếu áp dụng) có thể thay đổi giữa request; cache không được bỏ qua những kiểm tra request-specific.

## 29. Revocation: resolver có biết token đã bị thu hồi không?

**Không.** Resolver chỉ nhận chuỗi T1 từ HTTP header; nó có thể trả cùng T1 trước và sau khi AS revoke token.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as BearerTokenResolver
    participant I as OpaqueTokenIntrospector
    participant A as Authorization Server
    C->>R: Bearer T1 trước revoke
    R-->>I: Raw token T1
    I->>A: Introspect T1
    A-->>I: active=true
    A->>A: Token T1 bị revoke
    C->>R: Bearer T1 sau revoke
    R-->>I: Vẫn raw token T1
    I->>A: Introspect lại nếu cache miss/expired
    A-->>I: active=false
    Note over I: Authentication phải bị từ chối
```

Theo **RFC 7009**, Client có thể yêu cầu AS revoke token theo những chính sách áp dụng. Nhưng **việc revoke không đổi Bearer token string**; nó thay trạng thái mà AS/RS cần quan sát. RS cache có thể giữ `active:true` trong cửa sổ hợp lệ của TTL nếu không có invalidation.

**Không tạo một resolver riêng “kiểm token bị revoke chưa” bằng bảng denylist HTTP header** nếu kiến trúc không quy định trách nhiệm này; thay vào đó, thiết kế **token validation/revocation state** ở provider/introspector và đường propagation rõ.

## 30. Khi introspection outage, resolver không được có “fallback secret”

Một số anti-pattern xuất phát từ nỗi lo AS downtime:

```text
if introspection_timeout:
    accept_raw_token_from_resolver()

if introspection_is_5xx:
    use_last_positive_cache_forever()

if Authorization_header_missing:
    read_token_from_untrusted_cookie_or_query()

if token_is_malformed:
    create_guest_principal_with_admin_scope()
```

**Tất cả đều sai đối với protected API.** Những hành vi này biến một **network error** hoặc **parser error** thành đường cấp quyền.

Hướng phù hợp:

- Dùng **timeout có giới hạn, connection pool, bulkhead và bounded retry/backoff** ở HTTP client introspection.
- Chỉ sử dụng cached validation còn hiệu lực theo **TTL/trust policy**.
- Nếu thiếu bằng chứng token hợp lệ, **fail closed**.
- **Phân biệt telemetry** cho malformed Bearer request, token inactive, AS outage và thiếu scope.
- Client được thông báo lỗi theo **HTTP contract**, không lộ chi tiết AS secrets.

Một HTTP 503 cho AS outage có thể hữu ích, nhưng **không phải hành vi mặc định bắt buộc do resolver thực hiện**. Để phân biệt tình trạng đã hết hạn với lỗi infrastructure, phải cấu hình exception mapping ở authentication layer.

## 31. Log, tracing và privacy của token extraction

Một resolver custom là vị trí dễ xảy ra lỗi:

```java
// SAI: không log Bearer token ngay cả ở DEBUG.
// logger.debug("Incoming bearer token: {}", token);
```

Những nơi cần kiểm:

| Vị trí | Nguy cơ | Kiểm soát |
| --- | --- | --- |
| Reverse proxy / gateway | Log `Authorization` hoặc custom proxy header | Redact cả hai, audit config |
| Servlet request logging filter | In full headers, query, form body | Field allowlist, không capture credentials |
| Custom resolver | Log raw token khi parsing thất bại | Chỉ log reason code/request ID |
| HTTP introspection client | Log Basic credential và `token=...` form field | Redact request headers/body |
| APM / tracing | Auto-capture HTTP payload hoặc principal attrs | Tắt capture secret, giới hạn vendor |
| Support ticket / `curl` example | Paste token thật | Token giả và request ID |
| SIEM / metrics | Token fingerprint global vô hạn | HMAC per scope, IAM/retention, không metric labels |

Gợi ý một audit event **tối giản**:

```json
{
  "event_id": "evt-208a",
  "request_id": "req-88bd",
  "rs": "orders-api",
  "credential_source": "authorization_header",
  "authentication_result": "rejected",
  "reason": "malformed_bearer_header",
  "route_template": "/api/orders/{id}"
}
```

Không đưa token thô hoặc subject/email vào event chỉ để biết lỗi nằm ở resolver. **Opaque token ngẫu nhiên không phải dữ liệu “vô hại”**: nếu vẫn active và bearer-only, bản sao raw token có thể được dùng như credential.

## 32. Threat model: những lỗi bảo mật riêng của tầng Bearer token extraction

| Threat | Điều kiện tấn công | Hậu quả có thể có | Biện pháp |
| --- | --- | --- | --- |
| **Query token leakage** | RS bật `setAllowUriQueryParameter(true)` | Token vào log/browser history | Header-only, URL redaction, Client migration |
| **Header spoofing** | RS tin `X-Gateway-Authorization` từ Internet | Giả nguồn credential trusted proxy | Edge strip/overwrite, chặn direct RS access |
| **Duplicate header ambiguity** | Proxy và Servlet hiểu hai header khác nhau | Mismatch giữa gateway policy và RS | Normalize/reject ở edge, integration tests |
| **Multiple token transports** | Header và body/query cùng chứa credential | Token confusion, sai audit hoặc bypass | Reject ambiguous requests, một nguồn |
| **Token normalization** | Custom resolver lowercase/trim/split raw token | Sai credential, lẫn identity hoặc validation | Giữ nguyên token bytes/string theo parser |
| **Resource mismatch** | Active token nhưng RS không kiểm `aud` | Token API A dùng tại API B | Issuer/audience contract validation |
| **Unbounded token size** | Attacker gửi header cực dài | Tải parser/log/introspection | Header limits ở edge/server, policy length phù hợp |
| **Credential logged by instrumentation** | Debug/filter/APM tự capture headers | Token theft, privacy exposure | Redaction ở mọi hop, tracing allowlist |
| **Sender-binding downgrade** | DPoP/mTLS bound token bị xử lý như Bearer-only | Replay token sao chép | Verify `cnf` và proof, không fallback |
| **Auth fail-open** | AS timeout hoặc exception bị nuốt | Cho phép credential chưa xác minh | Fail closed, typed errors, bounded cache |
| **Chain mismatch** | `/admin` không khớp protected chain | Route bỏ qua filter/authorization | Matcher/ordering tests, protected fallback |
| **Cross-tenant identity mix-up** | RS trộn `sub` giữa issuer/tenant | Đọc sai dữ liệu người khác | Namespace identity, object-level authorization |

**STRIDE** có thể bổ sung cho mô hình trên: Spoofing (trusted header), Tampering (proxy rewriting), Information disclosure (query/log), Denial of Service (headers quá dài), Elevation of privilege (fail-open). Nhưng cần phân biệt **khả năng có thật của attacker trong hệ thống** với lỗi chỉ có thể xảy ra khi bật một cấu hình chưa từng dùng.

## 33. Unit test DefaultBearerTokenResolver

Ví dụ test **trực tiếp resolver, chưa cần Spring Context/AS** với Spring Mock Servlet request và JUnit:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

class BearerResolverUnitTest {

  private final DefaultBearerTokenResolver resolver =
      new DefaultBearerTokenResolver();

  @Test
  void acceptsAuthorizationBearerHeader() {
    MockHttpServletRequest request =
        new MockHttpServletRequest("GET", "/api/orders/42");
    request.addHeader(HttpHeaders.AUTHORIZATION, "Bearer otk_A1");

    assertEquals("otk_A1", resolver.resolve(request));
  }

  @Test
  void missingBearerHeaderReturnsNull() {
    MockHttpServletRequest request =
        new MockHttpServletRequest("GET", "/api/orders/42");

    assertNull(resolver.resolve(request));
  }

  @Test
  void queryTokenIsNotAcceptedByDefault() {
    MockHttpServletRequest request =
        new MockHttpServletRequest("GET", "/api/orders/42");
    request.setQueryString("access_token=otk_query");
    request.addParameter("access_token", "otk_query");

    assertNull(resolver.resolve(request));
  }

  @Test
  void malformedBearerHeaderIsRejected() {
    MockHttpServletRequest request =
        new MockHttpServletRequest("GET", "/api/orders/42");
    request.addHeader(HttpHeaders.AUTHORIZATION, "Bearer A1 B2");

    assertThrows(OAuth2AuthenticationException.class,
        () -> resolver.resolve(request));
  }

  @Test
  void headerAndEnabledFormBodyMustNotBeCombined() {
    DefaultBearerTokenResolver formEnabled = new DefaultBearerTokenResolver();
    formEnabled.setAllowFormEncodedBodyParameter(true);

    MockHttpServletRequest request =
        new MockHttpServletRequest("POST", "/api/orders");
    request.setContentType("application/x-www-form-urlencoded");
    request.addHeader(HttpHeaders.AUTHORIZATION, "Bearer otk_header");
    request.addParameter("access_token", "otk_body");

    assertThrows(OAuth2AuthenticationException.class,
        () -> formEnabled.resolve(request));
  }
}
```

**Test này nhằm kiểm hành vi API điển hình của Spring Security 6.x.** Các chi tiết parser có thể thay đổi theo version/Servlet stack, nên chạy lại khi nâng cấp Spring. Nó **không kiểm token có `active:true`**, không gọi AS và không kiểm `scope`.

Nếu thêm custom trusted header, hãy tạo test chứng minh chỉ header **được cấu hình** được dùng và token từ `Authorization` gốc **không tự trở thành fallback**.

## 34. Kiểm thử qua MockMvc: phải gửi HTTP header thật

Spring Security Test có helper `opaqueToken()` để tạo principal/authorities giả lập. Nó hữu ích để test **route authorization**, nhưng **có thể bỏ qua chính `BearerTokenResolver` và network introspection**.

Để kiểm resolver trong filter chain, test phải gửi header như request thật:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

class OrdersBearerIntegrationTest {
  @Autowired MockMvc mvc;

  @Test
  void protectedRouteWithoutBearerMustReject() throws Exception {
    mvc.perform(get("/api/orders/42"))
        .andExpect(status().isUnauthorized());
  }

  @Test
  void malformedBearerMustNotReachController() throws Exception {
    mvc.perform(get("/api/orders/42")
            .header(HttpHeaders.AUTHORIZATION, "Bearer A1 B2"))
        .andExpect(result -> {
          int code = result.getResponse().getStatus();
          // Xác định status chính xác theo entry point / filter config.
          if (code < 400 || code >= 500) {
            throw new AssertionError("Expected client-side rejection");
          }
        });
  }
}
```

**Đây là skeleton integration test**, cần `@SpringBootTest` hoặc `@WebMvcTest` phù hợp, `@AutoConfigureMockMvc`, security chain thực và test app setup; không phải file chạy độc lập. Test token **active** còn cần **fake/mock `OpaqueTokenIntrospector`** hoặc AS stub trong môi trường test, cùng business controller fixture.

Phải **cẩn trọng** với mock:

- Mock `OpaqueTokenIntrospector` có thể kiểm filter và resolver nhưng **không kiểm HTTP Basic/TLS/network introspection**.
- Post-processor `opaqueToken()` có thể bỏ qua **cả resolver lẫn introspector**.
- Mock HTTP AS introspection trả `active:false`/scope/audience/exp giúp kiểm **integration contract**; cần đánh giá validator đang dùng.
- Test cùng reverse proxy/gateway thật mới phát hiện được **header normalization/stripping** có thể xảy ra ở hop trước Servlet.

## 35. Test matrix: bắt lỗi ở đúng tầng

| Test case | Dữ liệu đầu vào | Tầng phải kiểm |
| --- | --- | --- |
| Bearer header hợp lệ về cú pháp | `Authorization: Bearer T1` | Resolver trả T1; chưa có quyền |
| Không có Bearer header | Request trống header | Resolver trả null; protected route từ chối |
| Header Basic | `Authorization: Basic ...` | Resolver không giả làm Bearer |
| Header malformed | `Bearer T1 T2` | Resolver/filter từ chối |
| Duplicate Authorization | Hai header/combined form | Edge + Servlet integration không mơ hồ |
| Header và form cùng chứa token | POST form khi form enabled | Resolver từ chối conflict |
| Query token | `?access_token=T1` | Resolver mặc định không dùng query |
| Custom header từ Internet | `X-Gateway-Authorization` | Gateway strip và RS chặn direct access |
| Client tự spoof trusted proxy header | Header giả | Gateway overwrite và trusted channel |
| Token có ký tự khác case | T1 và t1 | Không tự lowercase/normalize |
| Token rất dài | Vượt contract length | Edge/resolver từ chối có kiểm soát |
| Token opaque không thể parse | Random string | Resolver trích đúng, introspector xử lý |
| Token đã revoked | `active:false` | Provider không tạo Authentication |
| Sai issuer/audience | `active:true` nhưng metadata sai | Validator theo RS contract từ chối |
| Scope thiếu | `active:true`, thiếu `orders.read` | Authorization 403 khi phù hợp |
| Sai owner/tenant | Scope đúng, object của principal khác | Business policy từ chối |
| AS timeout/HTTP 5xx | Không có metadata mới | Fail closed, lỗi hạ tầng riêng |
| AS introspection credential sai | Endpoint từ chối RS caller | Không coi là token user inactive |
| Positive cache sau revoke | Snapshot cũ trong TTL | Enforce revocation staleness budget |
| DPoP-bound không có proof | Chỉ raw token | Sender verifier từ chối, không downgrade |
| mTLS-bound sai cert | Thumbprint không khớp `cnf` | Sender verifier từ chối |
| Public endpoint có malformed token | `permitAll()` + header sai | Kiểm hành vi filter trước route |
| Nhiều `SecurityFilterChain` | Route ngoài `/api/**` | Có fallback protection đúng |
| Log/APM | Header và query test token | Không ghi raw credential |

**Ưu tiên kiểm thử negative paths**, không chỉ một request thành công. Một API “chạy được” nhưng vẫn chấp nhận token sai nguồn hoặc sai audience chưa an toàn.

## 36. Nhiều SecurityFilterChain: resolver chạy ở chain nào?

Ví dụ hệ thống có:

```text
/api/**           -> opaque Resource Server, BearerTokenResolver
/internal/**      -> internal authentication policy
/actuator/health  -> public/limited health policy
other paths       -> deny by default
```

Trong Spring Security Servlet, **`FilterChainProxy` chọn chain khớp đầu tiên**. Nếu Bearer filter chỉ nằm ở `/api/**`, request `/internal/**` có thể **không đi qua resolver đó** — điều này đúng nếu internal policy được thiết kế riêng, nhưng rất nguy hiểm nếu người phát triển tưởng tất cả request đều được introspect.

Checklist chain:

1. Có `@Order` rõ ràng khi dùng nhiều chain và matcher chồng lấp.
2. `securityMatcher` của mỗi chain bao trùm các route dự kiến.
3. Chain còn lại có policy deny/protect, **không để route nhạy cảm rơi khỏi mọi chain**.
4. Mỗi chain dùng **đúng token profile**; không reuse một resolver cho query token trên mọi route chỉ vì một legacy endpoint.
5. Test route mới và route công khai cùng **header Bearer hợp lệ/sai** để kiểm interaction.

**Không viết một resolver trả `null` có điều kiện cho `/admin` rồi mặc định coi route đó đã được bảo vệ**. `null` chỉ có nghĩa resolver không đưa credential cho Bearer filter; authorization ở chain tương ứng mới quyết định cấp quyền.

## 37. Case study: di chuyển API cũ từ query token sang Bearer header

Một công ty có ứng dụng `legacy-mobile` từng gọi:

```http
GET /api/orders/42?access_token=old_token HTTP/1.1
Host: orders-api.example.test
```

Đội kỹ thuật muốn chuyển Spring Resource Server sang **opaque introspection**, nhưng sợ các Client cũ bị lỗi. Hai lựa chọn:

**Phương án không an toàn:**

```java
DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
resolver.setAllowUriQueryParameter(true);
// Không đặt ngày kết thúc, không kiểm CDN/proxy logs.
```

Ứng dụng chạy được nhưng **tiếp tục làm rò token qua URL** và khuyến khích Client mới phụ thuộc một phương thức không khuyến nghị.

**Phương án di chuyển có kiểm soát:**

1. **Đo số Client/route thực sự còn dùng query**, chỉ thu số liệu tổng hợp, không log raw query token.
2. **Cập nhật Client** gửi `Authorization: Bearer ...` qua HTTPS.
3. **Tách legacy compatibility path** nếu không thể chuyển toàn bộ ngay, giảm audience/scope/token TTL và giới hạn được quyền bật (nếu hợp đồng cho phép).
4. **Redact query** ở edge, gateway, CDN và analytics; xác định những token đã có nguy cơ rò.
5. Nếu cần tạm dùng form/query, **ghi ngoại lệ rủi ro và ngày loại bỏ**, kiểm duplicate sources.
6. **Không mở query cho toàn bộ RS** nếu có thể giới hạn trong service/chain riêng.
7. Thêm test bảo đảm **API mới từ chối query token**, đồng thời xác minh chức năng Client đã di chuyển.
8. Sau deadline, **tắt legacy resolver** và xem xét revoke những token đã bị phơi trong logs khi có bằng chứng/rủi ro.

### Sau migration vẫn cần introspection và quyền

Đổi từ URL query sang `Authorization` không tự xác minh token. RS vẫn phải hỏi AS `active`, kiểm `iss`/`aud`/`scope`/`exp`, bảo vệ cache/revocation và **object authorization**. Một token nằm đúng header nhưng dành cho `billing-api` vẫn không được quyền truy cập `orders-api`.

## 38. Checklist review production cho BearerTokenResolver

| Câu hỏi | Tiêu chí xác minh |
| --- | --- |
| Tài liệu có xác định đúng nguồn token không? | Authorization header là mặc định của protected API |
| Form/query có bị tắt? | `setAllowFormEncodedBodyParameter(false)` và `setAllowUriQueryParameter(false)` |
| Nếu có ngoại lệ legacy, có owner/deadline? | Risk acceptance và kế hoạch loại bỏ |
| Token có được giữ nguyên giá trị? | Không lowercase/split/decode tùy ý |
| Malformed/duplicate credential bị xử lý rõ? | Edge + resolver negative tests |
| Custom header có thật sự trusted? | Gateway strip/overwrite, network isolation |
| Không truy cập trực tiếp RS bỏ qua gateway? | Network/ingress policy test |
| Spring Security chain khớp đúng route? | Matcher/order/fallback tests |
| `permitAll()` với malformed header được kiểm? | Test hành vi filter |
| Token chỉ được parse, không tự cấp quyền ở resolver? | Code review và unit tests |
| Opaque token đi qua introspector chuẩn? | AS contract integration test |
| RS introspection credential có bảo vệ? | Secret manager, TLS, caller policy |
| `active:false` bị từ chối? | Negative integration test |
| `iss`/`aud`/`exp` theo contract được kiểm? | Validation tests |
| Scope map đúng thành `SCOPE_...`? | Route authorization tests |
| Đã có object/tenant authorization? | Cross-user/tenant negative tests |
| DPoP/mTLS nếu có không fallback Bearer? | Sender-binding tests |
| Cache metadata có TTL hữu hạn? | Exp/revocation/cache config evidence |
| AS outage có fail closed? | Fault injection |
| Token/log có bị redact mọi hop? | Gateway/APM/RS trace inspection |
| WebFlux có dùng converter phù hợp? | Không nhầm Servlet resolver |
| Upgrade Spring có test parser và headers? | Regression suite theo version |

**Một checklist PASS cần có test hoặc bằng chứng cấu hình thực**, không chỉ “đã thêm dependency Spring Security”.

## 39. Những hiểu lầm thường gặp

1. **“`BearerTokenResolver` xác thực token.”** Sai: nó chỉ trích xuất credential.
2. **“Token có chữ `Bearer` trong header nghĩa là `active:true`.”** Sai: phải xác minh qua AS/JWT validator phù hợp.
3. **“Opaque token phải Base64-decode để lấy `sub`.”** Sai: opaque reference không phải user profile.
4. **“`DefaultBearerTokenResolver` mặc định đọc query `access_token`.”** Sai theo cấu hình mặc định thông dụng.
5. **“RFC 6750 có mô tả query nên mọi RS phải bật query.”** Sai: không phải nghĩa vụ, query còn không được khuyến nghị.
6. **“Form body `access_token` có thể gửi ở mọi HTTP method và content type.”** Sai: có điều kiện RFC.
7. **“Nếu header và form có hai token thì chọn token active.”** Sai: multi-transport ambiguity phải bị từ chối.
8. **“Token string không phân biệt chữ hoa/thường vì `Bearer` là scheme.”** Sai: token value phải giữ nguyên.
9. **“Đổi header custom giúp bảo mật hơn mặc định.”** Không nếu caller có thể giả header hoặc gateway không kiểm.
10. **“Gateway tự sanitize tất cả duplicate headers.”** Không nên giả định, cần kiểm implementation.
11. **“`setBearerTokenHeaderName` xác minh chữ ký của gateway.”** Không: nó chỉ chọn tên header.
12. **“Spring `opaqueToken()` tự bảo đảm issuer/audience đúng mọi API.”** Không: cần AS–RS contract/validation.
13. **“`active:true` đủ để xem bất kỳ đơn hàng nào.”** Không: còn scope và object rights.
14. **“Bearer resolver trả `null` nghĩa request được phép như guest.”** Không: rule authorization quyết định.
15. **“`permitAll()` bỏ qua Bearer filter ngay cả khi header malformed.”** Không mặc định; phải test.
16. **“Introspection timeout nghĩa token revoked.”** Không: đó có thể là lỗi AS/network nhưng vẫn phải fail closed.
17. **“Cứ cache positive vô hạn thì AS outage không ảnh hưởng.”** Sai: kéo dài rủi ro revocation/stale trust.
18. **“`BearerTokenResolver` biết ngay token vừa bị revoke.”** Không: trạng thái do AS/validation cung cấp.
19. **“`Authorization: DPoP` chỉ cần rewrite thành Bearer.”** Sai: có thể tạo downgrade proof-of-possession.
20. **“mTLS-bound token có Bearer header thì không cần xem certificate.”** Sai: phải kiểm binding.
21. **“Resolver Servlet dùng trực tiếp trong WebFlux.”** Không: khác request/converter stack.
22. **“JWT và opaque cần hai loại Bearer parser khác nhau để xác minh.”** Không nhất thiết: khác ở validation.
23. **“CORS đủ để chặn attacker gọi API có Bearer token.”** Không: CORS không thay OAuth authorization.
24. **“Log opaque token không lộ email nên an toàn.”** Sai: raw bearer token là credential.
25. **“Dùng `opaqueToken()` post-processor chứng minh resolver chạy đúng.”** Không: helper có thể bypass resolver.
26. **“Đã thay header thì không cần test reverse proxy.”** Sai: boundary ở proxy là trọng tâm.

## 40. Câu hỏi tự kiểm tra và bài tập

### Câu hỏi lý thuyết

1. `BearerTokenResolver` nhận tham số và trả về kiểu giá trị gì? Khi nào trả `null`?
2. Vì sao resolver không thể tin cậy đọc `sub`, `scope` hoặc `aud` từ opaque token string?
3. Những vai trò khác nhau của `BearerTokenAuthenticationFilter`, `AuthenticationManager` và `OpaqueTokenIntrospector` là gì?
4. Theo RFC 6750, có những cách trình Bearer token nào? Spring mặc định ưu tiên cách nào?
5. Vì sao token nằm ở URI query có thể lộ qua history/log/Referer?
6. Trong trường hợp nào một hệ thống được phép cân nhắc form-encoded body, và cần những ràng buộc gì?
7. Điều gì phải xảy ra nếu một request chứa token trong cả header và form khi hai nguồn được cho phép?
8. Vì sao không được lowercase hay Base64-decode tùy ý raw access token?
9. `setBearerTokenHeaderName(...)` giải quyết điều gì và không giải quyết điều gì?
10. Một trusted gateway cần làm gì trước khi chuyển credential sang custom header cho RS?
11. Khi request có header malformed tới `permitAll()` route, vì sao vẫn có thể xảy ra lỗi authentication?
12. `active:true` của RFC 7662 có đủ để route `orders.read` truy cập đơn hàng khác tenant không?
13. Khi nào phải phân biệt HTTP `400 invalid_request`, `401 invalid_token` và `403 insufficient_scope`?
14. Vì sao AS timeout không được khiến RS tạo `Authentication` có quyền mặc định?
15. Resolver có kiểm được token đã revoke hoặc hết hạn không? Thành phần nào làm việc đó?
16. Cache introspection cần tách issuer/RS/tenant và giới hạn TTL theo những gì?
17. Vì sao không được coi Bearer scheme như DPoP proof verifier?
18. mTLS-bound token vẫn có Bearer header; cần điều kiện nào bổ sung trước khi cấp quyền?
19. WebFlux dùng cơ chế nào thay cho Servlet `BearerTokenResolver`?
20. Một request unit test resolver khác MockMvc `opaqueToken()` post-processor ở điểm nào?
21. Làm thế nào kiểm duplicate-header ambiguity giữa gateway, Servlet container và Spring?
22. Vì sao phải test `securityMatcher` và thứ tự nhiều `SecurityFilterChain`?
23. Nếu API bị sao chép raw bearer token qua APM, ba bước giảm rủi ro đầu tiên là gì?
24. Nếu chuyển từ opaque introspection sang JWT validation, công việc nào **không thuộc** resolver?

### Bài tập thực hành

Thiết kế **Spring Boot orders-api** theo hợp đồng:

- Dùng **opaque access token** từ AS `auth.example.test`, token đến RS chỉ qua `Authorization: Bearer ...`.
- Không cho token qua query/form, không dùng cookie bearer fallback.
- `GET /api/orders/{id}` yêu cầu `SCOPE_orders.read`, issuer/audience và quyền sở hữu đơn hàng.
- AS có thể revoke token; RS giới hạn positive introspection cache bằng policy.
- Hệ thống chạy sau gateway, có khả năng logging và tracing, nhưng **không log credential**.
- Có thể nâng cấp sang DPoP/mTLS trong tương lai mà không chấp nhận sender-bound token như bearer-only.

Hãy chuẩn bị:

1. Một **`BearerTokenResolver`** cấu hình header-only với `SecurityFilterChain` phù hợp.
2. Sơ đồ từ **HTTP request đến introspection rồi authorization**.
3. Unit test request **có Bearer**, **không có**, **malformed**, **query token**, **duplicate credentials**.
4. MockMvc/integration tests **đi qua filter thật**, không chỉ fake Authentication.
5. Contract test AS trả `active:true`/`false`, sai audience, thiếu scope, expired token và timeout.
6. Kiểm thử **object-level authorization** và tenant isolation.
7. Gateway test cho **duplicate headers, untrusted custom header và redaction**.
8. Quy trình **revocation propagation và fail-closed** với TTL đã phê duyệt.
9. Bản đánh giá threat model nếu bật form/query hoặc chuyển sang DPoP/mTLS.

**Tiêu chí đạt:** Resolver trích đúng credential từ một nguồn được phê duyệt, các trường hợp mâu thuẫn/malformed bị từ chối, token **chưa xác minh không tạo principal có quyền**, Spring RS kiểm đủ **`active`, issuer, audience, scope, thời hạn và quyền trên đối tượng**, các tầng proxy không làm lộ token, và AS outage/revocation **không tạo bypass**.

**Ghi nhớ:** **`BearerTokenResolver`** trong **Spring Security Servlet** là **cửa đọc Bearer credential từ HTTP request**, không phải thành phần xác thực access token hoặc phân quyền. **`DefaultBearerTokenResolver`** mặc định dùng **`Authorization: Bearer <token>`**, không bật query/form transport. Hãy ưu tiên **header-only qua TLS**, từ chối request malformed/multi-source, bảo vệ mọi header tại gateway/log/APM và chỉ dùng **custom trusted header** khi có cơ chế strip/overwrite + network trust thật. Sau resolver, **`BearerTokenAuthenticationFilter` → `AuthenticationManager`/`OpaqueTokenAuthenticationProvider` → `OpaqueTokenIntrospector`** xác minh **opaque token qua AS RFC 7662**; RS phải tiếp tục kiểm **issuer, audience, scope, expiration, revocation, sender-binding khi áp dụng và object authorization**. **Không fallback query/cookie/stale cache khi AS lỗi, không chuyển DPoP/mTLS-bound token thành bearer-only, và không nhầm unit test resolver với test introspection end-to-end.**
