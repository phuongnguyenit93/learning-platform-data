# Session, cookie, CSRF và cách ứng dụng xử lý request

## 1. Vì sao đây là bài kiểm thử tích hợp, không chỉ là cấu hình bảo mật?

Hãy xét một ứng dụng Spring Boot có trang đăng nhập, giỏ hàng và API đặt hàng. Trình duyệt gửi thông tin đăng nhập; server tạo phiên, trả cookie định danh; các request tiếp theo tự mang cookie đó; Spring Security xác định người dùng, kiểm tra quyền và với request thay đổi trạng thái, kiểm tra CSRF token trước khi gọi controller. Sau khi service ghi PostgreSQL, response mới được trả về.

Một bộ test chỉ gọi trực tiếp `OrderController.create()` với `Principal` giả không thể chứng minh chuỗi đó đã hoạt động. Ngược lại, test chỉ nhìn thấy HTTP 200 sau đăng nhập cũng chưa chứng minh rằng request không có CSRF token bị chặn, session được đổi ID để phòng session fixation, hoặc user A không thể sửa đơn của user B.

Trong chương **Xác thực và phân quyền** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, ta học thiết kế kiểm thử tích hợp xác minh tương tác thật giữa **API, service, database, messaging và dependency bên ngoài**, sử dụng **JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu**. Với session, cookie và CSRF, ranh giới cần kiểm chứng trải dài từ **HTTP headers và browser behavior** tới **Spring Security filter chain, session store, controller, transaction và audit fields**.

Một quy trình kiểm thử có giá trị nên chứng minh được:

1. Request không có phiên đăng nhập bị xử lý đúng chính sách authentication.
2. Người dùng đã đăng nhập được xác định từ **session hợp lệ**, không phải từ một header `userId` tự khai.
3. Thao tác thay đổi trạng thái cần có CSRF token phù hợp khi ứng dụng dùng cookie-based authentication.
4. Token thiếu, sai, cũ hoặc thuộc session khác bị từ chối; controller không chạy và dữ liệu không bị ghi.
5. Sau đăng nhập thành công, session fixation protection và cookie policy hoạt động theo cấu hình.
6. Logout hoặc session hết hạn khiến request sau đó không còn được coi là đã xác thực.
7. Quyền theo role và **quyền sở hữu đối tượng** được kiểm tra độc lập với CSRF.
8. Kết quả cuối ở PostgreSQL/audit/outbox tương ứng với người dùng và request thực.

**Nguyên tắc chính:** trạng thái **authenticated**, **authorized** và **CSRF-valid** là ba điều kiện khác nhau. Một điều kiện đúng không thay thế hai điều kiện còn lại.

## 2. Bản đồ đường đi của một request có cookie

Ví dụ một trình duyệt đã đăng nhập gọi `POST /api/orders`:

```mermaid
flowchart TD
    B["Browser\nPOST /api/orders\nCookie + CSRF header"] --> C["Embedded HTTP server\nTomcat/Jetty"]
    C --> F["Spring SecurityFilterChain"]
    F --> S["Đọc session ID từ cookie\nHttpSession/Spring Session"]
    S --> A["Khôi phục SecurityContext\nAuthentication / Principal"]
    A --> X{"CSRF token hợp lệ\ncho unsafe request?"}
    X -->|"Không"| D["HTTP 403\nKhông gọi controller"]
    X -->|"Có"| Z{"Đã đăng nhập và\ncó quyền?"}
    Z -->|"Không"| E["Redirect login / 401 / 403\ntùy entry point và policy"]
    Z -->|"Có"| K["Controller → Service"]
    K --> P[("PostgreSQL\norders + audit")]
    P --> R["Commit → HTTP response"]
```

Sơ đồ là **mô hình khái niệm**: thứ tự chi tiết của các filters, exception handling, security context persistence và authorization phụ thuộc Spring Security version/configuration. Trong Spring Security, CSRF filter có thể chặn unsafe request **trước** khi ứng dụng phân loại lỗi unauthorized; do đó một `POST` vừa chưa đăng nhập vừa thiếu CSRF đôi khi nhận `403` thay vì `401` hay redirect. Test phải dựng đúng từng tiền điều kiện khi muốn kết luận về nguyên nhân.

### Bảng các boundary

| Ranh giới | Thành phần thực | Assertion cần có |
|---|---|---|
| Browser/client → HTTP | Cookie header, path/domain, Secure/SameSite | Cookie được lưu/gửi theo policy, không giả định mọi client có cookie jar |
| HTTP → session store | `JSESSIONID` hoặc `SESSION`, `HttpSession`/Spring Session | Session đã tạo, còn hạn, không bị đánh tráo |
| Session → SecurityContext | Spring Security filter chain | Principal, roles, trạng thái authenticated |
| Request → CSRF validation | `CsrfFilter`, token repository, request handler | Unsafe request đúng token đi tiếp; thiếu/sai token bị chặn |
| Authentication → authorization | URL/method security + ownership rules | User chỉ thao tác tài nguyên được phép |
| Controller → persistence | Service/transaction/PostgreSQL | Ghi đúng row/actor sau commit; negative request không tạo side effect |
| Logout/expiry → session | Invalidation, cookie clearing/session TTL | Không thể dùng lại phiên đã bị vô hiệu hóa |

Không coi một assertion về HTTP status là bằng chứng đầy đủ cho mọi boundary trên. Chọn scope theo mục tiêu test.

## 3. Session là trạng thái phía server, cookie thường chỉ giữ định danh

### 3.1. `HttpSession` đại diện cho điều gì?

Trong ứng dụng Spring MVC Servlet truyền thống:

- Session ID là định danh khó đoán được server/container tạo.
- Trình duyệt thường lưu ID qua cookie `JSESSIONID`; với **Spring Session** dùng Redis/JDBC, tên cookie có thể là `SESSION` hoặc được cấu hình khác.
- Giá trị cookie thường là **opaque session identifier**, không chứa trực tiếp toàn bộ user profile hay quyền đã giải mã.
- Trên server, session lưu attributes; Spring Security có thể lưu `SecurityContext` chứa `Authentication` theo repository/cấu hình của nó.
- Mỗi request mang cookie, server tra cứu state còn hợp lệ rồi lấy ra danh tính/quyền; một cookie bị sửa hoặc ID không tồn tại không được coi là authenticated.

**Không nhầm session cookie với JWT.** Một JWT bearer token có thể tự chứa claims và được xác minh bằng chữ ký, không nhất thiết cần server-side `HttpSession`. Ngược lại cookie chứa session ID cần tra cứu trạng thái server. Một cookie cũng có thể chứa token khác; **cookie là cơ chế vận chuyển/lưu trong browser**, không định nghĩa loại authentication.

### 3.2. Những trường hợp session tồn tại mà chưa đăng nhập

Một request `GET /api/csrf` hoặc mở login page có thể tạo session để lưu CSRF token, nhưng người dùng vẫn **anonymous**. Vì vậy:

```text
JSESSIONID cookie có mặt   !=   authenticated user
HttpSession tồn tại        !=   có role USER
CSRF token hợp lệ          !=   được phép sửa order của người khác
HTTP 200 từ GET /csrf      !=   login thành công
```

Kiểm tra authentication phải đi qua Spring Security/policy, không chỉ xem `HttpSession != null`.

### 3.3. Vòng đời session

```mermaid
stateDiagram-v2
    [*] --> Anonymous
    Anonymous --> HasSession: Tạo session cho CSRF/website
    HasSession --> Authenticated: Form login thành công
    Authenticated --> Authenticated: Request còn hiệu lực
    Authenticated --> Invalidated: Logout
    Authenticated --> Expired: Idle timeout/server invalidation
    Authenticated --> Replaced: Session rotation/fixation strategy
    Invalidated --> [*]
    Expired --> [*]
    Replaced --> Authenticated: Session mới hợp lệ
```

Trong thực tế, session ID thường **được đổi khi login** để chống session fixation, nhưng cách thay đổi ID, migrate attributes hay tạo session mới phụ thuộc cấu hình và servlet container. Test nên biết chiến lược đã chọn, không khẳng định mọi hệ thống bắt buộc có đúng cùng chuỗi cookie.

## 4. Cookie: các thuộc tính bảo vệ và những lỗi dễ bỏ sót

Một response có thể trả:

```http
HTTP/1.1 200 OK
Set-Cookie: JSESSIONID=<opaque>; Path=/; HttpOnly; Secure; SameSite=Lax
```

Đây là **ví dụ minh họa** trên HTTPS. Với local test HTTP không TLS, cookie `Secure` thường không được browser gửi lại qua `http://`. Vì vậy kiểm thử cookie qua `RANDOM_PORT` không TLS phải phân biệt **bằng chứng session round-trip local** với **bằng chứng cookie policy production qua HTTPS**.

| Thuộc tính | Vai trò | Lưu ý kiểm thử |
|---|---|---|
| `HttpOnly` | JS không đọc được cookie bằng `document.cookie` | Không ngăn browser tự gửi cookie trong request; không thay thế CSRF |
| `Secure` | Cookie chỉ được gửi trên kết nối an toàn theo browser policy | Local HTTP test có thể không phản ánh HTTPS deployment |
| `SameSite=Lax` | Hạn chế một số request cross-site; cho phép một số top-level navigations an toàn | Không thay CSRF token; phụ thuộc bối cảnh site/browser |
| `SameSite=Strict` | Giới hạn cross-site mạnh hơn | Có thể ảnh hưởng login/redirect flows hợp lệ |
| `SameSite=None` | Cho phép cross-site context theo policy | Browser hiện đại thường yêu cầu `Secure` đi kèm |
| `Path` | Phạm vi URL mà browser gửi cookie | Path không phải cơ chế phân quyền |
| `Domain` | Phạm vi host/subdomain | Cookie host-only thường an toàn hơn khi không cần chia sẻ |
| `Max-Age`/`Expires` | Thời hạn cookie ở client | Không đồng nhất với TTL session store ở server |
| `__Host-` prefix | Yêu cầu cookie Secure, Path=/, không Domain ở browser hỗ trợ | Chỉ hữu ích khi server/proxy triển khai đúng |
| `__Secure-` prefix | Yêu cầu cookie Secure | Không chứng minh quyền user nếu thiếu server validation |

### 4.1. Cấu hình minh họa Spring Boot

```yaml
server:
  servlet:
    session:
      timeout: 15m
      cookie:
        http-only: true
        secure: true
        same-site: lax
```

Cấu hình hướng tới môi trường HTTPS; dự án có TLS termination ở reverse proxy phải xử lý forwarded headers/trust boundary đúng. Không bật cấu hình `secure: false` trong production chỉ vì local HTTP test không gửi cookie.

### 4.2. Cookie jar là trạng thái của HTTP client

`MockMvc` không phải browser và không tự chứng minh cookie policy theo user agent. Với `TestRestTemplate`/`RestTemplate`/`java.net.http.HttpClient`, phải xác minh client có cookie store hay tự trích `Set-Cookie` và gửi `Cookie` theo đúng scope. Hai request do cùng một test tạo ra **không tự động** dùng cùng session nếu HTTP client không lưu cookies.

### 4.3. Session timeout và cookie expiry là hai đồng hồ

Client có thể còn cookie nhưng server session đã hết TTL; khi đó server phải coi request là anonymous/reject theo policy. Ngược lại, server session chưa hết nhưng browser đã xóa cookie thì browser không còn định danh để nối phiên cũ. Integration test cần nêu rõ đang kiểm tra đồng hồ nào, tránh suy luận từ một cookie còn tồn tại.

## 5. Xác thực và phân quyền: các filter thực sự được gọi khi nào?

Spring Security Servlet sử dụng `SecurityFilterChain` và một chuỗi filters để xử lý authentication, authorization, CSRF, session, headers và exception handling. Ví dụ form login:

```text
POST /login (username,password,_csrf)
    |
    +-- CSRF validation
    +-- UsernamePasswordAuthenticationFilter / login processing
    +-- AuthenticationManager + UserDetailsService/PasswordEncoder
    +-- Session fixation protection / SecurityContext save
    +-- Redirect success hoặc failure response

POST /api/orders (Cookie: session, X-CSRF-TOKEN: token)
    |
    +-- Load SecurityContext từ session
    +-- CSRF validation
    +-- URL/Method authorization
    +-- Controller/Service/Repository
```

Thứ tự mô tả ở mức logic; không coi đó là danh sách chính xác mọi filter và thứ tự trên mọi Spring Security version.

### 5.1. Các trạng thái cần tách

- **Anonymous:** có thể có session/CSRF token, nhưng chưa authenticated.
- **Authenticated:** danh tính đã được security mechanism chấp nhận.
- **Authorized:** có role/scope và quyền truy cập đúng resource.
- **CSRF-valid:** unsafe request có token hợp lệ và tương ứng token repository/session.
- **Committed:** mutation đã hoàn tất transaction/DB commit.

Một test trả HTTP 403 sau `POST` thiếu token không chứng minh user thiếu quyền. Muốn test authorization, trước tiên phải tạo phiên authenticated **và** CSRF-valid, sau đó cố truy cập resource không thuộc quyền.

### 5.2. Login HTML khác API entry point

Một form-login website có thể redirect anonymous user tới `/login` (HTTP 302) thay vì trả JSON 401. Một REST API riêng có thể cấu hình `AuthenticationEntryPoint` trả 401. Với authenticated nhưng thiếu quyền, response thường 403. Không hard-code “mọi unauthenticated request phải 401” nếu app dùng form login.

### 5.3. Method security không tự bật

Annotation như `@PreAuthorize("hasRole('ADMIN')")` chỉ có tác dụng khi cấu hình method security phù hợp, ví dụ `@EnableMethodSecurity` với Spring Security hỗ trợ. URL rule `hasRole('USER')` và domain ownership `order.ownerId == currentUser` là hai tầng khác nhau. Một role USER không có nghĩa được đọc/sửa mọi order của mọi user.

## 6. CSRF là gì và tại sao cookie-based login cần quan tâm?

**Cross-Site Request Forgery (CSRF)** là tình huống website độc hại khiến browser của nạn nhân gửi request tới ứng dụng mà nạn nhân đang đăng nhập, tận dụng việc browser **tự đính kèm cookie xác thực** cho đích hợp lệ. Nếu server chỉ kiểm tra session cookie mà không có phòng vệ đủ, request nguy hiểm có thể được chấp nhận dù người dùng không chủ động thực hiện.

Ví dụ ý tưởng:

```text
Nạn nhân đã login example-bank.test
Browser giữ session cookie cho example-bank.test
Trang độc hại dụ browser gửi POST tới example-bank.test/transfer
Browser có thể đính kèm session cookie theo cookie policy
Server phải kiểm tra thêm tín hiệu rằng request là hợp lệ,
không thể chỉ dựa vào cookie để chấp nhận chuyển tiền
```

CSRF token là một cơ chế chống lại việc **request cross-site thiếu token hợp lệ**. Nó thường gắn với phiên/ngữ cảnh xác thực và phải được đưa vào request bằng kênh mà trang độc hại không thể dễ dàng đọc được vì Same-Origin Policy.

### 6.1. Safe vs unsafe methods

Mặc định, Spring Security Servlet CSRF protection thường bỏ qua các HTTP methods được xem là safe (`GET`, `HEAD`, `OPTIONS`, `TRACE` theo matcher mặc định) và yêu cầu token cho các phương thức unsafe như `POST`, `PUT`, `PATCH`, `DELETE`.

Vì vậy:

- **GET phải không có side effect nghiệp vụ quan trọng.** Nếu GET xóa dữ liệu, không có nghĩa CSRF filter sẽ tự bảo vệ hành vi nguy hiểm đó.
- Không lấy HTTP method làm toàn bộ định nghĩa quyền: GET vẫn cần authentication/authorization nếu đọc tài nguyên riêng tư.
- Endpoint login/logout có semantics CSRF riêng, không tùy tiện bỏ qua chỉ vì “chưa đăng nhập”.

### 6.2. Khi dùng bearer authentication

Với API hoàn toàn stateless, client gửi token trong `Authorization: Bearer ...` một cách chủ động (browser không tự gửi header đó chỉ vì website độc hại yêu cầu), CSRF risk có thể khác với cookie-based session. Có thể thiết kế bỏ CSRF cho đúng phần API nếu mô hình xác thực không có ambient credentials, nhưng phải phân tích thực tế: bearer token **nằm trong cookie và được browser tự gửi** vẫn có thể bị CSRF.

**Không đưa ra kết luận:** “REST luôn không cần CSRF” hoặc “có JWT là miễn CSRF”. Phải xem browser gửi credential bằng cơ chế nào.

## 7. CSRF token được tạo, lưu và kiểm tra thế nào?

Một cấu hình Spring Security Servlet thường sử dụng `CsrfTokenRepository`:

| Cơ chế | Token ở đâu? | Trường hợp dùng | Cảnh báo |
|---|---|---|---|
| `HttpSessionCsrfTokenRepository` | Token gắn với `HttpSession` | Form login/session-based application | Cần browser/client giữ session cookie |
| `CookieCsrfTokenRepository` | Token ở cookie (thường `XSRF-TOKEN`) | SPA đọc cookie token và gửi header | Cần cấu hình request handler đúng version; không nhầm cookie token với auth cookie |
| Custom repository | Redis/other store/token policy riêng | System đặc biệt | Phải chứng minh concurrency, expiry, scope, rotation |

Spring Security có thể dùng **deferred token loading**: token chỉ thật sự được tạo/đọc khi cần. Vì vậy một `GET` bất kỳ không đảm bảo luôn trả `Set-Cookie` hay có token. Nếu test cần lấy token, phải có endpoint/form render **truy cập token thực sự**.

### 7.1. CSRF token được gửi như thế nào?

Ví dụ form:

```html
<form action="/api/orders" method="post">
  <input type="hidden" name="_csrf" value="<masked-token>">
  <button type="submit">Create</button>
</form>
```

Ví dụ Ajax/JSON:

```http
POST /api/orders HTTP/1.1
Cookie: JSESSIONID=<session-id>
X-CSRF-TOKEN: <token-from-current-session>
Content-Type: application/json

{"requestId":"it-123","sku":"SKU-42"}
```

Tên parameter/header thực tế lấy từ `CsrfToken.getParameterName()` và `getHeaderName()` hoặc policy được cấu hình; không hard-code header mặc định của một repository vào mọi ứng dụng.

### 7.2. Masked token và BREACH trong Spring Security 6

Trong nhiều cấu hình Spring Security 6 Servlet, `XorCsrfTokenRequestAttributeHandler` xử lý request attribute và **mask CSRF token** khi xuất ra form để giảm nguy cơ BREACH side-channel; còn `CsrfTokenRequestAttributeHandler` không thực hiện cùng kiểu XOR masking. Vì vậy:

- Giá trị token trong form/request attribute có thể khác chuỗi token thô được lưu.
- Hai lần render có thể có chuỗi masked khác nhau dù cùng logical token.
- Đừng assert “token text phải giữ nguyên qua mọi GET” nếu ứng dụng dùng masking.
- Với SPA đọc raw cookie `XSRF-TOKEN` rồi gửi header, cần chọn/cấu hình `CsrfTokenRequestHandler` tương thích với **raw cookie token vs masked request attribute** trong Spring Security version cụ thể; chỉ bật `CookieCsrfTokenRepository.withHttpOnlyFalse()` không phải luôn đã hoàn thành toàn bộ SPA setup.
- Đừng tắt CSRF hoặc ép mọi token thành literal cố định chỉ để test dễ xanh.

### 7.3. CSRF token không phải access-control token

Một CSRF token hợp lệ không tự cấp quyền cho user. Ví dụ browser A có token của phiên A nhưng dùng session A để sửa order của B: server vẫn phải chặn do **ownership/authorization**. Test cần phủ cả hai hướng.

## 8. Ma trận request kết quả: hiểu thứ tự kiểm tra

Giả sử ứng dụng dùng **form login + HttpSession + CSRF mặc định** và `POST /api/orders` yêu cầu role USER:

| Session/auth | CSRF token | Resource permission | Kết quả có thể mong đợi |
|---|---|---|---|
| Không có session | Không có | — | **403** có thể xảy ra ở CsrfFilter trước entry point |
| Session anonymous đã lấy token | Hợp lệ | — | Redirect login **302** theo form-login entry point |
| Session authenticated user | Thiếu | Có | **403**, controller không chạy |
| Session authenticated user | Sai/thuộc session khác | Có | **403**, controller không chạy |
| Session authenticated user | Đúng | Có | Controller chạy; kết quả nghiệp vụ 2xx/4xx |
| Session authenticated user | Đúng | Không | **403**, không ghi tài nguyên trái quyền |
| Session đã invalidated | Token cũ | — | Bị chặn; status phụ thuộc chính sách CSRF/entry point |
| Bearer stateless API tách riêng | Theo policy API | Theo scopes | Không tự suy từ form-login rules |

Muốn đo đúng behavior authentication, hãy gửi **CSRF hợp lệ nhưng chưa login**. Muốn đo đúng behavior CSRF, hãy tạo phiên đã đăng nhập và bỏ token. Muốn đo đúng authorization, hãy vừa authenticated vừa CSRF-valid rồi thử truy cập tài nguyên không được phép.

### Không chỉ kiểm tra HTTP status

Với một unsafe request bị chặn, hãy assert:

- Không có row `orders` hoặc `audit` mới.
- Không có outbox event hoặc message Kafka bất hợp lệ.
- Controller/service không chạy ở test scope phù hợp (spy/log/probe nếu cần).
- Session/security context không bị biến thành authenticated sau login thất bại.
- Response/redirect không làm lộ credential/token.

## 9. Ví dụ cấu hình Spring Boot Servlet Security có thể kiểm thử

Để thực hành nhất quán, giả định ứng dụng **Spring Boot 3.x, Spring Security 6.x, Spring MVC/Servlet**. Ví dụ này sử dụng user test `alice` trong memory **chỉ để giảng giải**; production cần nguồn danh tính/PasswordEncoder an toàn và policy phù hợp.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
public class ExampleSecurityConfiguration {

    @Bean
    SecurityFilterChain security(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    HttpMethod.GET, "/api/csrf"
                ).permitAll()
                .requestMatchers(
                    HttpMethod.POST, "/api/orders"
                ).hasRole("USER")
                .anyRequest().permitAll()
            )
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .sessionManagement(sessions -> sessions
                .sessionFixation(fixation -> fixation
                    .changeSessionId()
                )
            );

        return http.build();
    }

    @Bean
    UserDetailsService usersForExample() {
        return new InMemoryUserDetailsManager(
            User.withUsername("alice")
                .password("{noop}secret")
                .roles("USER")
                .build(),
            User.withUsername("bob")
                .password("{noop}secret")
                .roles("USER")
                .build()
        );
    }
}
```

**Lưu ý rất quan trọng:**

- `{noop}secret` **chỉ là password test**. Không dùng mật khẩu plaintext hoặc `NoOpPasswordEncoder` cho production.
- Đây là một `SecurityFilterChain` minh họa. Trong ứng dụng có nhiều filter chains, order/matcher quyết định chain nào xử lý endpoint; test phải xác minh **effective chain**.
- `formLogin` có thể trả redirect khi chưa authenticated; API JSON có thể cần entry point trả 401 riêng nếu contract yêu cầu.
- CSRF vẫn được bật. Không thêm `csrf.disable()` để “sửa” test 403.
- Session fixation strategy `changeSessionId` cần môi trường Servlet hỗ trợ và được test theo policy.
- `anyRequest().permitAll()` chỉ để ví dụ nhỏ dễ hiểu. Ứng dụng production cần URL authorization đầy đủ, bao gồm quyền đọc dữ liệu.
- Nếu cần authorization dựa trên owner, service/controller phải kiểm tra thêm, không chỉ dựa vào role USER.

### 9.1. Endpoint lấy CSRF token theo Spring Security request attribute

```java
import java.security.Principal;
import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ExampleOrderController {

    @GetMapping("/api/csrf")
    Map<String, String> csrf(
            @RequestAttribute("_csrf") CsrfToken csrfToken) {
        return Map.of(
            "token", csrfToken.getToken(),
            "headerName", csrfToken.getHeaderName()
        );
    }

    @PostMapping("/api/orders")
    ResponseEntity<Map<String, String>> create(
            Principal principal,
            @RequestBody CreateOrderRequest request) {

        // Chỉ minh họa đường security, chưa có database.
        return ResponseEntity.status(HttpStatus.CREATED)
            .body(Map.of(
                "requestId", request.requestId(),
                "owner", principal.getName(),
                "status", "created"
            ));
    }

    record CreateOrderRequest(String requestId) {}
}
```

Trên Spring Security 6, token request attribute có thể là phiên bản đã mask; gửi lại đúng giá trị token trả qua endpoint và **cùng cookie jar** là điều test phải thực hiện. GET `/api/csrf` có thể tạo session/token dù user chưa đăng nhập; phải cấm CORS không mong muốn cho endpoint này và xác định chính sách cache/headers phù hợp. Ví dụ này **không phải** cấu hình login đa tenant hay API production hoàn chỉnh.

## 10. Kiểm thử lọc request bằng MockMvc + Spring Security Test

`MockMvc` đưa request vào Servlet infrastructure **trong cùng JVM**, không mở cổng TCP. Với `@SpringBootTest` hoặc `@WebMvcTest` và filter chain được bật, nó có thể kiểm tra security rules, form login, CSRF và controller mapping nhanh hơn HTTP live tests.

Ví dụ JUnit:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestBuilders.formLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OrderMockMvcSecurityIT {

    @Autowired MockMvc mvc;

    @Test
    void loginThenCreateOrder_withCsrf_succeeds() throws Exception {
        var loginResult = mvc.perform(
                formLogin()
                    .user("alice")
                    .password("secret")
            )
            .andExpect(status().is3xxRedirection())
            .andReturn();

        MockHttpSession session =
            (MockHttpSession) loginResult
                .getRequest().getSession(false);

        mvc.perform(post("/api/orders")
                .session(session)
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"requestId":"it-mvc-001"}
                    """))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.owner").value("alice"))
            .andExpect(
                jsonPath("$.requestId").value("it-mvc-001")
            );
    }

    @Test
    void missingCsrf_neverReachesController() throws Exception {
        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"requestId":"it-mvc-002"}
                    """))
            .andExpect(status().isForbidden());
    }
}
```

### Đọc đúng bằng chứng của MockMvc

- `formLogin()` và `csrf()` từ `spring-security-test` là **test helpers** tạo request phù hợp trong MockMvc. Chúng không bắt buộc trình duyệt thật đã lấy/giữ token đúng cách.
- Có thể dùng `@WithMockUser` hoặc `with(user("alice"))` để test authorization nhanh, nhưng các helper này **không kiểm tra login credential, Set-Cookie và session fixation**.
- `@AutoConfigureMockMvc(addFilters = false)` có thể bỏ security filters; nếu mục tiêu là security integration, đừng tắt filters để test xanh.
- Một test chỉ có `@WebMvcTest` và mocked service không chứng minh transaction/PostgreSQL/audit.
- `MockHttpSession` giúp thử server-side session trong JVM, nhưng không áp dụng browser cookie Domain/Path/Secure/SameSite như một user agent thực.

### Hai nhóm test nên giữ song song

1. **MockMvc security/authorization tests:** phủ nhiều nhánh permission/error nhanh, tập trung filter/controller.
2. **Live HTTP session/cookie/CSRF tests:** browser-like cookie jar, login redirect, cookie rotation và token round-trip qua socket.

Không bắt mọi happy-path business test phải login bằng network nếu test scope chỉ là repository; cũng không dùng toàn bộ `@WithMockUser` để thay bằng chứng của một flow session thực.

## 11. Kiểm thử qua HTTP server thật: CookieManager + CSRF + form login

Đây là mẫu quan trọng để thấy khác biệt giữa “request có giả lập principal” và **request đi qua HTTP/Servlet session thật**.

Test dùng `java.net.http.HttpClient` cùng một `CookieManager`, không tự đoán cookie name. `HttpClient.Redirect.NEVER` giúp quan sát redirect login, thay vì tự follow rồi nhầm 200 của login page với API success.

```java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class LiveSessionCsrfIT {

    @LocalServerPort int port;
    @Autowired ObjectMapper mapper;

    private HttpClient browserLikeClient;
    private URI base;

    @BeforeEach
    void newBrowserSession() {
        CookieManager cookies =
            new CookieManager(null, CookiePolicy.ACCEPT_ALL);

        browserLikeClient = HttpClient.newBuilder()
            .cookieHandler(cookies)
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(5))
            .build();

        base = URI.create("http://localhost:" + port);
    }

    @Test
    void loggedInSession_requiresCsrfOnStateChangingRequest()
            throws Exception {

        String initialToken = getCsrfToken();

        String loginForm =
            "username=alice&password=secret&_csrf="
            + URLEncoder.encode(
                initialToken, StandardCharsets.UTF_8
            );

        HttpResponse<String> login =
            browserLikeClient.send(
                HttpRequest.newBuilder(base.resolve("/login"))
                    .header(
                        "Content-Type",
                        "application/x-www-form-urlencoded"
                    )
                    .POST(HttpRequest.BodyPublishers
                        .ofString(loginForm))
                    .build(),
                HttpResponse.BodyHandlers.ofString()
            );

        // Form-login success trong cấu hình ví dụ redirect.
        assertThat(login.statusCode()).isBetween(300, 399);

        // CSRF token có thể được rotate sau authentication.
        String currentToken = getCsrfToken();
        String payload = """
            {"requestId":"%s"}
            """.formatted(UUID.randomUUID());

        HttpResponse<String> missingCsrf =
            postOrder(payload, null);

        assertThat(missingCsrf.statusCode())
            .isEqualTo(403);

        HttpResponse<String> valid =
            postOrder(payload, currentToken);

        assertThat(valid.statusCode()).isEqualTo(201);

        JsonNode body = mapper.readTree(valid.body());
        assertThat(body.path("owner").asText())
            .isEqualTo("alice");
        assertThat(body.path("requestId").asText())
            .isNotBlank();
    }

    private String getCsrfToken() throws Exception {
        HttpResponse<String> response =
            browserLikeClient.send(
                HttpRequest.newBuilder(
                    base.resolve("/api/csrf")
                ).GET().build(),
                HttpResponse.BodyHandlers.ofString()
            );

        assertThat(response.statusCode()).isEqualTo(200);
        return mapper.readTree(response.body())
            .path("token").asText();
    }

    private HttpResponse<String> postOrder(
            String payload, String token) throws Exception {
        HttpRequest.Builder request =
            HttpRequest.newBuilder(base.resolve("/api/orders"))
                .header(
                    "Content-Type", "application/json"
                );

        if (token != null) {
            request.header("X-CSRF-TOKEN", token);
        }

        return browserLikeClient.send(
            request.POST(
                HttpRequest.BodyPublishers.ofString(payload)
            ).build(),
            HttpResponse.BodyHandlers.ofString()
        );
    }
}
```

### Điều kiện để ví dụ hoạt động đúng

- App có configuration/user/controller từ mục 9.
- Java runtime có `java.net.http.HttpClient`, Spring Boot có Servlet embedded server, và Jackson phù hợp.
- Client giữ **cùng cookie store** trong cả GET CSRF → POST login → GET CSRF → POST order.
- GET token trước login có thể tạo session; sau login Spring Security có thể clear/rotate CSRF token, nên **lấy lại token**.
- Header name ở ví dụ là `X-CSRF-TOKEN` tương ứng mặc định của `HttpSessionCsrfTokenRepository`; ứng dụng custom cần đọc `headerName` trả về từ endpoint thay vì hard-code.
- Demo controller chưa dùng DB, nên `201` ở đây chỉ chứng minh **security flow + controller**, không chứng minh persistence.
- Trên production HTTPS, cookie `Secure`, proxy, SameSite và browser behaviors cần suite phù hợp; Java HttpClient cookie policy **không tương đương mọi chi tiết browser**.

### Tại sao cần kiểm tra cả request thiếu token *sau* login?

Nếu gửi POST không có token **trước khi login**, response 403 có thể là CSRF failure, nhưng không chứng minh ứng dụng bảo vệ mutation khỏi một người dùng đã xác thực. Test trên đăng nhập trước, lấy token mới, rồi thử missing-token và valid-token trên cùng session để phân biệt rõ.

## 12. Session fixation: đổi ID mà không mất đăng nhập

**Session fixation** là kiểu tấn công trong đó kẻ xấu tìm cách khiến nạn nhân đăng nhập với một session identifier đã được biết trước. Một cơ chế phòng vệ phổ biến là **thay session ID khi authentication thành công**.

Trong Spring Security Servlet, `sessionFixation().changeSessionId()` dùng cơ chế đổi ID của Servlet container có hỗ trợ. Test nên quan sát:

1. GET `/api/csrf` trước login tạo anonymous session theo cấu hình.
2. Ghi lại session identifier được client nhận (ví dụ cookie `JSESSIONID`).
3. POST login với token và credentials hợp lệ.
4. Quan sát cookie/session ID sau login, theo session-fixation strategy của app.
5. Dùng session mới gọi API bảo vệ; request thành công với CSRF token hiện hành.
6. Cố dùng ID cũ trên client mới; không được xác thực như session mới.

**Không assert** rằng session ID luôn thay theo cùng một thuật toán hoặc cookie luôn tên `JSESSIONID`: Spring Session/custom cookie serializer có thể khác. Nếu framework dùng `newSession`, `migrateSession` hay custom authentication strategy, cần điều chỉnh expected theo contract. Một session ID mới **không** có nghĩa CSRF token phải luôn có cùng giá trị; security authentication có thể khiến token cũ bị xóa và sinh lại.

### Negative case quan trọng

Một test cố dùng token lấy ở anonymous session A nhưng gửi với authenticated session B phải bị reject theo thiết kế session-backed CSRF. Để kiểm tra, tạo **hai HTTP clients với hai CookieManagers riêng**, không trộn cookie jars, và dùng raw token từ A trên B. Nếu cả hai client tự chia sẻ cookie store, test âm tính không còn ý nghĩa.

## 13. Login failure, logout và session invalidation

### 13.1. Đăng nhập sai

Với form login, `POST /login` thiếu/sai mật khẩu có thể redirect về `/login?error`. Assertion nên bao gồm:

- Không có authenticated security context.
- Không cấp phiên có quyền USER chỉ vì `JSESSIONID` đã được tạo.
- Sau login thất bại, POST protected API với CSRF hợp lệ vẫn bị entry point/authorization chặn.
- Không ghi audit “login success” khi authentication thất bại.

Không chỉ assert status 302: thành công và thất bại đều có thể redirect, cần xem `Location`, session state hoặc follow-up protected request.

### 13.2. Logout là unsafe request

Trong Spring Security có CSRF enabled, logout thường được xử lý bằng `POST /logout` với CSRF token hợp lệ. Việc gọi GET `/logout` có thể hiển thị trang xác nhận chứ không thực hiện logout, tùy version/config.

Ví dụ luồng:

```text
GET /api/csrf -> có token cho authenticated session
POST /logout + token + session cookie
-> server invalidates session / clears security context
-> response redirect/204 theo policy
POST /api/orders với cookie/token cũ
-> không được xem là authenticated
```

Nếu app cấu hình logout xóa cookie, test cũng có thể kiểm tra `Set-Cookie` với expiry/Max-Age theo policy; nhưng **đặt cookie hết hạn ở browser không thay việc vô hiệu hóa session ở server**. Một client ác ý có thể tiếp tục gửi cookie cũ; server vẫn phải từ chối.

### 13.3. Timeout không nên đo bằng sleep dài

Với session timeout 15 phút, không nên để JUnit `Thread.sleep(900000)` trong CI. Có thể:

- Kiểm thử logic idle expiration ở session store với TTL/test clock thích hợp.
- Dùng timeout ngắn cho profile test hoặc mock session clock nếu implementation hỗ trợ.
- Assert hành vi follow-up request khi server session đã bị xóa/invalidated trực tiếp trong fixture.
- Giữ một end-to-end expiry test nhỏ trong pipeline phù hợp nếu yêu cầu vận hành.

Việc server invalidate session do admin hoặc hết hạn không nhất thiết xóa cookie phía browser ngay, nên test phải xác minh authentication theo request mới.

## 14. CSRF và authorization: hai bộ negative tests độc lập

Giả sử user A sở hữu order `ord-A`, user B sở hữu `ord-B`.

### Bộ CSRF

```text
Given: user A đã login, cookie session A hợp lệ
When: POST /api/orders không gửi CSRF token
Then: HTTP 403, không có order mới

Given: user A đã login, cookie session A hợp lệ
When: POST /api/orders với token random hoặc token của B
Then: HTTP 403, không có order mới

Given: user A đã login, cookie session A hợp lệ
When: POST /api/orders với đúng token của session A
Then: qua CSRF filter, service mới được chạy
```

### Bộ authorization

```text
Given: user B đã login, CSRF token của B hợp lệ
When: PATCH /api/orders/ord-A
Then: HTTP 403 (hoặc 404 che tồn tại theo contract)
And: ord-A không đổi, updated_by vẫn là A/actor trước đó

Given: user B đã login, CSRF token của B hợp lệ
When: PATCH /api/orders/ord-B
Then: business update theo hợp đồng
And: updated_by = B, created_by không đổi
```

**Lưu ý:** user B có thể cùng role `USER` với A. `hasRole("USER")` không bảo vệ ownership. Kiểm tra domain principal/tenant trong service/repository query hoặc method security theo thiết kế, sau đó assert database qua source thật.

### Phân biệt 403 và 404 vì quyền truy cập

Một số API trả 404 cho tài nguyên không thuộc user để không làm lộ sự tồn tại. Đó có thể là contract đúng. Test không ép mọi trường hợp thiếu quyền phải 403; yêu cầu bất biến quan trọng là **không có disclosure hoặc mutation trái quyền**.

## 15. Test sessions song song, nhiều tab và cross-user isolation

Trong browser thật, nhiều tab **cùng origin/profile** thường chia sẻ cookie jar, do đó có thể cùng session. Hai browser profiles hoặc hai HTTP clients riêng có thể đại diện cho hai sessions độc lập.

### Các scenario quan trọng

| Scenario | Cần xác minh | Lỗi có thể lộ |
|---|---|---|
| Hai tabs cùng session | Session có thể cùng principal; CSRF token được xử lý đúng | Test tưởng là hai users độc lập nhưng thực ra chung cookie |
| Client A và B khác CookieManager | Không trộn user identity, roles, CSRF tokens | Rò cookie store giữa tests |
| Login user B trên cùng browser | Session/CSRF rotation theo policy | SecurityContext cũ còn hiệu lực |
| Logout tab A | Tab B cùng cookie jar không tiếp tục authenticated nếu server session invalidated | Logout chỉ xóa client cookie |
| Concurrent POST hợp lệ | CSRF check không làm mất cập nhật nghiệp vụ, transaction an toàn | Race trên session/store hoặc entity |
| Session fixation attempt | ID cũ không thành authenticated mới | Session ID bị reuse không an toàn |
| Tenant A/B | CSRF đúng vẫn không được truy cập chéo tenant | AuthZ chỉ kiểm tra role |

### CSRF token rotation và concurrent requests

Nếu ứng dụng rotate token sau login/logout hoặc một hành động cụ thể, nhiều request đang bay có thể mang token cũ. Đây là chính sách cần test theo contract. Không “fix” bằng cách vô hiệu hóa CSRF cho tất cả request khi frontend xử lý token refresh sai. Thiết kế retry/token refresh cần tránh tự phát lại một thao tác không idempotent khi kết quả cũ chưa rõ.

## 16. Spring Session và persistence của session bên ngoài JVM

Trong ứng dụng một node, `HttpSession` có thể nằm trong memory servlet container. Khi scale nhiều nodes hoặc cần session sống qua restart, có thể dùng **Spring Session** với Redis hoặc JDBC.

### Kiến trúc

```mermaid
flowchart LR
    C["Browser\nSESSION cookie"] --> L["Load balancer"]
    L --> A["App node A"]
    L --> B["App node B"]
    A --> S[("Redis/JDBC\nSpring Session")]
    B --> S
    A --> D[("PostgreSQL\nBusiness data")]
    B --> D
```

Một integration test chỉ chạy một Spring Boot instance với memory session **không chứng minh** node B có thể phục hồi session do node A tạo. Nếu session store là thành phần thuộc phạm vi kiểm thử, cần xác minh:

- Cấu hình store thực và session serialization tương thích.
- Lưu/tải `SecurityContext` khi request được xử lý ở các instances tương ứng.
- Timeout/TTL/invalidation đồng bộ giữa clients/nodes.
- Session cookie name/serializer/path/secure flags đúng cấu hình.
- Logout từ node A khiến node B không chấp nhận session đã invalidated.
- Không dùng shared global test session keys giữa test methods/jobs.

### Dùng Testcontainers cho store khi cần

Ví dụ hướng kiểm thử Redis:

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class RedisBackedSessionIT {

    @Container
    static final GenericContainer<?> redis =
        new GenericContainer<>("redis:7-alpine")
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void store(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", redis::getHost);
        registry.add(
            "spring.data.redis.port",
            () -> redis.getMappedPort(6379)
        );
    }

    // Khi ứng dụng đã tích hợp spring-session-data-redis:
    // login qua HTTP thật, gọi API từ cùng cookie jar,
    // invalidation và multi-instance behavior theo contract.
}
```

Đây là **khung**, cần dependencies Spring Session Redis, container readiness và cấu hình actual session repository tương ứng. Chỉ chạy Redis container **chưa chứng minh** app đang dùng Redis thay vì in-memory session. Test phải kiểm tra wiring, persist/TTL và có thể dùng một second application instance nếu mục tiêu là cross-node.

### Không áp dụng rollback JUnit để dọn session Redis

Redis session store và PostgreSQL business transaction thường là hai resource khác nhau; JUnit `@Transactional` trên JDBC không rollback keys Redis. Test phải cô lập session namespace/container và dùng client/session cleanup, không suy từ việc DB row đã rollback.

## 17. Xác thực liên quan persistence: test end-to-end với PostgreSQL

Giả sử ứng dụng bảo vệ `POST /api/orders` bằng session/CSRF và lưu order với `created_by`, đồng thời ghi outbox event trong cùng PostgreSQL transaction. Bộ test cần kiểm tra **security filter chặn request trước khi persistence**.

### Hành trình test

```mermaid
sequenceDiagram
    participant B as HTTP test client + cookie jar
    participant S as Spring Security
    participant O as OrderService
    participant P as PostgreSQL Testcontainers
    B->>S: GET /api/csrf
    S-->>B: CSRF token + session cookie
    B->>S: POST /login credentials + token
    S-->>B: Authenticated session / redirect
    B->>S: GET /api/csrf
    S-->>B: Current token
    B->>S: POST /api/orders (session cookie, no token)
    S-->>B: 403
    B->>P: SELECT count(requestId)
    P-->>B: 0
    B->>S: POST /api/orders (session cookie + token)
    S->>O: Authenticated principal
    O->>P: INSERT order + outbox (transaction)
    P-->>O: COMMIT
    O-->>B: 201 Created
    B->>P: SELECT owner/created_by/outbox
    P-->>B: Correct committed rows
```

### Cấu hình PostgreSQL Testcontainers

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderSecurityPersistenceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("authz_it");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    // @Autowired JdbcTemplate jdbc;
    // @LocalServerPort int port;
    // Browser-like HTTP client với CookieManager riêng.
    // Test:
    // 1. Login alice và lấy current CSRF token.
    // 2. POST invalid/missing CSRF: 403; COUNT orders=0.
    // 3. POST valid: 201; SELECT created_by='alice'.
    // 4. Login bob trong cookie jar riêng.
    // 5. PATCH order alice với CSRF của bob: forbidden/not found.
    // 6. Query: order không bị thay và audit vẫn đúng.
}
```

Đây là **khung tích hợp**, không phải Java class độc lập có thể compile nếu thiếu imports, controller/service/repository/migration và user fixtures. Phải xác định ai là source of truth của identity: ví dụ memory test users chỉ bảo vệ security flow, **chưa** kiểm chứng loading users từ PostgreSQL.

### Ba giới hạn kỹ thuật

1. Database container khởi động chưa có nghĩa Flyway/Liquibase đã migrate xong. Đợi application startup thành công, xác minh schema/constraints cần thiết.
2. `@Transactional` trên JUnit test không rollback row do HTTP server commit trong transaction khác. Dùng requestId riêng và cleanup theo khóa, hoặc database/schema disposable.
3. Nếu có Kafka/outbox relay, một request bị CSRF chặn không được tạo outbox/event. Với positive case, chỉ query outbox chưa chứng minh Kafka publish và consumer đã xử lý; cần test messaging riêng.

## 18. CSRF với SPA: cookie token, request header và CORS

SPA thường muốn lấy CSRF token rồi đưa vào `X-XSRF-TOKEN` hoặc header theo contract. Một lựa chọn là:

```java
CookieCsrfTokenRepository repository =
    CookieCsrfTokenRepository.withHttpOnlyFalse();

// Cần cấu hình csrfTokenRequestHandler tương thích
// với Spring Security version và cách SPA gửi raw token.
```

**Không được suy rằng** việc dùng `withHttpOnlyFalse()` tự hoàn tất bảo vệ SPA trên mọi Spring Security 6 configuration. Cần xác định rõ request handler nhận raw token từ header hay masked token từ form/request attribute, việc load token deferred và chiến lược refresh sau login/logout.

### Tại sao CSRF cookie có thể không HttpOnly?

Trong double-submit-cookie pattern cho SPA, JavaScript cần đọc cookie **CSRF token** để gửi nó trong một header riêng. Điều đó **không** có nghĩa auth session cookie `JSESSIONID` cũng nên để `HttpOnly=false`. Hai cookie có mục đích và rủi ro khác nhau:

- **Session cookie:** thường HttpOnly, Secure, SameSite theo yêu cầu.
- **CSRF cookie:** một số mô hình cần JS đọc, nhưng phải thiết kế token binding và request handler đúng.

### CSRF không thay thế CORS

CORS quyết định những cross-origin JavaScript requests nào browser cho phép đọc response hoặc sử dụng headers/methods nhất định; không phải CSRF defense tổng quát. Một cross-site form POST có thể được browser gửi mà không cần đọc response. Vì vậy:

- CORS `Access-Control-Allow-Origin` không thay CSRF token.
- CORS wildcard với credentials không phải policy hợp lệ/an toàn cho browser authenticated traffic.
- SameSite và Origin/Referer checks có thể bổ trợ nhưng không được dùng tùy tiện thay mọi lớp phòng vệ.
- Nếu GET `/api/csrf` bị public cross-origin đọc với credentials do CORS sai, đó là lỗ hổng cấu hình cần phát hiện.

### XSS ảnh hưởng CSRF như thế nào?

Nếu attacker đã chạy JavaScript tùy ý trong origin hợp lệ (XSS), họ có thể gửi request từ cùng origin, và CSRF token có thể bị lấy/đính kèm theo thiết kế ứng dụng. CSRF protection không chống được mọi hành vi từ XSS. Cần output encoding, CSP, dependency security, tránh DOM injection và các biện pháp khác phù hợp.

## 19. WebFlux có session/CSRF, nhưng không dùng Servlet API

Nếu module ứng dụng dùng **Spring WebFlux reactive**, các class Servlet phía trên không thể mang nguyên sang WebFlux:

| Servlet Spring MVC | Reactive Spring WebFlux |
|---|---|
| `HttpSession` | `WebSession` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `HttpSessionCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` |
| `CookieCsrfTokenRepository` (Servlet) | `CookieServerCsrfTokenRepository` |
| `MockMvc` | `WebTestClient` + spring-security-test |
| `@WithMockUser` với MVC security test | Reactive security context/mock support tương ứng |
| Servlet SecurityContext persistence | Reactive SecurityContext nằm trong Reactor Context và repository phù hợp |

Ví dụ cấu hình minh họa WebFlux:

```java
@Bean
SecurityWebFilterChain webFluxSecurity(ServerHttpSecurity http) {
    return http
        .authorizeExchange(exchanges -> exchanges
            .pathMatchers("/api/csrf").permitAll()
            .pathMatchers(HttpMethod.POST, "/api/orders")
                .authenticated()
            .anyExchange().permitAll()
        )
        .formLogin(Customizer.withDefaults())
        .csrf(Customizer.withDefaults())
        .build();
}
```

WebFlux có cơ chế CSRF và session reactive riêng. Không ép `HttpSession`/`MockHttpSession` vào reactive controller, không gọi `block()` trong event loop để lấy session. Với `WebTestClient`, phân biệt **bind-to-application-context (không TCP)** và **bind-to-server tới RANDOM_PORT (có TCP)**; mỗi cách đưa ra bằng chứng khác nhau. Test reactive transaction R2DBC cũng có scope khác với JDBC test-managed transaction của JUnit.

## 20. Những lỗi kiểm thử session/cookie/CSRF hay gặp

### Lỗi 1 — `@WithMockUser` rồi kết luận login cookie đúng

Annotation tạo security identity cho request test, không chứng minh password, session cookie hoặc fixation. **Sửa:** thêm một live HTTP login/cookie test.

### Lỗi 2 — `@AutoConfigureMockMvc(addFilters=false)` rồi gọi đó là security IT

Security filter chain không được thực thi. **Sửa:** bật filters; nếu filter là đối tượng muốn kiểm chứng, không bypass.

### Lỗi 3 — Tất cả POST chưa login đều được mong chờ 401

Request thiếu CSRF có thể bị chặn 403 trước authentication entry point. **Sửa:** xác định đang kiểm tra CSRF hay auth; để test auth, cung cấp token hợp lệ cho anonymous session.

### Lỗi 4 — TestRestTemplate/HTTP client không lưu cookie

GET token và POST login tạo hai sessions khác nhau. **Sửa:** dùng CookieManager/cookie jar hoặc chuyển Set-Cookie thành Cookie một cách an toàn, đúng host/path.

### Lỗi 5 — Lấy CSRF token trước login rồi dùng sau login

Spring Security có thể clear/rotate token sau authentication. **Sửa:** GET token hiện hành sau login và dùng cùng session.

### Lỗi 6 — Token từ user A lại dùng với session B

Session-backed CSRF phải coi token khác session là invalid. **Sửa:** dùng hai cookie jars độc lập trong negative test.

### Lỗi 7 — Coi cookie tồn tại là đã đăng nhập

Anonymous request vẫn có thể tạo session và cookie. **Sửa:** dùng protected endpoint hoặc security context assertion.

### Lỗi 8 — Bỏ CSRF để sửa HTTP 403 trong test

Đó có thể là bằng chứng filter hoạt động đúng. **Sửa:** test helper `csrf()` ở MockMvc, hoặc token/cookie round-trip thật ở HTTP live.

### Lỗi 9 — Coi role USER đủ để sửa order của người khác

URL role khác object-level ownership. **Sửa:** test cross-user/cross-tenant negative và DB unchanged.

### Lỗi 10 — Dùng cookie Secure trên local HTTP rồi cho rằng server lỗi

Browser và HTTP client có policy Secure khác nhau. **Sửa:** phân biệt local server test với HTTPS cookie policy test.

### Lỗi 11 — Cấu hình cookie `SameSite=None` nhưng bỏ Secure

Browser hiện đại có thể từ chối cookie. **Sửa:** kiểm tra HTTPS/cookie attributes trên môi trường phù hợp.

### Lỗi 12 — CSRF token JSON endpoint được CORS mở quá rộng

Cross-origin page có thể đọc token nếu cấu hình sai. **Sửa:** kiểm tra CORS credentials, allowed origins và cache policy.

### Lỗi 13 — Chỉ kiểm tra HTTP 403 mà không xem DB

Một controller/service có thể bị gọi ngoài đường bảo vệ hoặc filter mapping sai. **Sửa:** assert không có row/outbox/audit side effect.

### Lỗi 14 — Dùng chung user/session giữa tests chạy song song

Logout, session rotate hoặc delete làm test khác thất bại ngẫu nhiên. **Sửa:** mỗi test có CookieManager riêng, user/tenant/test ID riêng và session store namespace sạch.

### Lỗi 15 — Tưởng PostgreSQL rollback dọn Redis session

Session store ngoài DB không tham gia transaction JDBC. **Sửa:** cleanup session keys/TTL/container theo lifecycle đúng.

## 21. Bảng chẩn đoán khi một security integration test fail

| Dấu hiệu | Giả thuyết ưu tiên | Bằng chứng nên lấy |
|---|---|---|
| POST luôn 403, GET thành công | CSRF token thiếu, sai header, session khác | Request headers, cookie jar, CSRF repository/handler |
| POST login redirect `/login?error` | User/password/encoder sai | Login response Location, authentication event, test user fixture |
| Login 302 thành công nhưng API vẫn anonymous | Cookie không được gửi, security context không persist | Set-Cookie/Cookie headers, session store, SecurityContextRepository |
| Test pass MockMvc nhưng fail HTTP live | Mock session bypass browser cookie semantics, proxy/port/cookie policy | Live request/response, cookie manager, server profile |
| Session ID không đổi sau login | Fixation config/strategy khác | Before/after cookies, servlet session strategy |
| Session đổi nhưng token cũ fail | CSRF rotation đúng | GET fresh token sau auth |
| Logout xong vẫn gọi API được | Session chưa invalidate, token khác còn tồn tại, API route exempt | Server session state, logout handler, URL matcher |
| User B sửa được order A | Thiếu ownership filter/method security | Principal, owner DB, authorization decision |
| CORS error trên browser nhưng cURL pass | Cross-origin/credentialed policy không phù hợp | Preflight OPTIONS, response CORS headers, SameSite |
| Cookie không quay lại khi HTTPS proxy | Secure/Domain/Path/forwarded scheme | Set-Cookie, effective public host/proxy config |
| Suite fail do Redis session cũ | Session store leakage/TTL chưa reset | Redis namespace, test IDs, active sessions |
| HTTP 201 nhưng audit user sai | Principal không được truyền đến persistence/async | Authentication principal, audit source, DB row |
| Build xanh nhưng security IT không chạy | Test discovery/tag/task bị skip | JUnit XML testcase count, Gradle/Maven config |

**Trình tự chẩn đoán:** trước hết xác minh request thật đã đi vào đúng filter chain; sau đó xem cookie/session state, CSRF token source, authentication, authorization, controller và DB outcome. Đừng tăng timeout hoặc tắt bảo mật chỉ để làm mất triệu chứng.

## 22. Test isolation, fixture và CI cho session-based security

### 22.1. Mỗi test có một browser context

- Tạo `CookieManager` mới mỗi method.
- Không chia sẻ cookie jar hoặc `MockHttpSession` giữa users/parallel tests.
- Dùng user IDs cố định có phạm vi test hoặc dữ liệu đăng nhập trong DB schema riêng.
- Mỗi order/requestId duy nhất; không query `SELECT COUNT(*)` toàn bảng nếu job khác có thể ghi.
- Với session store Redis/JDBC, dùng container/schema/namespace test riêng và cleanup có chủ đích.
- Không lưu session IDs, auth cookies hay CSRF tokens nguyên văn trong CI artifacts.

### 22.2. Nhìn đúng transaction boundary

- Fixture user/order phải **commit** trước khi HTTP server thread cần đọc.
- `@Transactional` trên JUnit không rollback row do HTTP server commit.
- HTTP 403 phải dẫn tới **không có DB mutation** trong phạm vi use case.
- Một update được phép phải có `created_by`/`updated_by` đúng principal hoặc application actor theo audit policy.
- Nếu service phát outbox/Kafka, test negative cần kiểm tra không phát event; positive test không kết luận broker delivery chỉ từ DB commit.

### 22.3. Chuẩn bị test data nhạy cảm an toàn

- Test passwords là synthetic và có encoder/test-only policy; không dùng credentials production.
- Không in `Cookie`, `Set-Cookie`, CSRF token, bearer token hoặc body chứa PII vào logs.
- Có thể log test principal ID đã ẩn danh, response status, requestId, session-count/TTL metrics và error category.
- Với password hashing thực, dùng password encoder được ứng dụng hỗ trợ; tránh để unit demo `{noop}` lọt vào production profiles.

### 22.4. Chạy trên CI đúng bài

- JUnit/Gradle/Maven thật sự discovery security tests, không chỉ báo build success.
- Nếu required test bị skip hoặc chưa chạy, không ghi nhận security boundary đã được kiểm chứng.
- Tách small MockMvc suite (nhiều permission/CSRF cases) và HTTP live/session/store suite (ít nhưng kiểm chứng cookie transport thật).
- Giữ phiên bản Spring Boot/Security/Testcontainers đã pin theo dự án, tránh test phụ thuộc implementation details có thể đổi giữa versions.
- Khi dùng Redis/PostgreSQL Testcontainers, Docker/engine readiness và migration phải được phân biệt với lỗi security/product.

## 23. Bài thực hành: thiết kế năm ca kiểm thử đúng ranh giới

**Bối cảnh:** ứng dụng quản lý đơn hàng có form login và API `POST /api/orders`, `PATCH /api/orders/{id}`, `POST /logout`. User Alice/Bob có role USER. PostgreSQL lưu `orders(owner_id, request_id, status, updated_by)`, session theo cookie và CSRF enabled.

### Ca A — Session login thật qua HTTP

**Given:** client A có CookieManager mới.

**When:** GET token, POST login với credentials Alice và CSRF, sau đó GET token hiện hành.

**Then:** protected request bằng cookie mới và token mới được xử lý như Alice; không được tự khai `userId=alice` để giả định login. Ghi lại status/redirect, cookie name/attributes đã làm sạch và principal trong server outcome.

### Ca B — CSRF thiếu/sai

**Given:** Alice đã đăng nhập; order fixture chưa tồn tại.

**When:** POST create order lần 1 không token, lần 2 token rác, lần 3 token Bob nhưng cookie Alice.

**Then:** tất cả bị chặn 403 theo CSRF policy; PostgreSQL không có order/outbox row; user Alice vẫn authenticated khi gửi request khác có token đúng.

### Ca C — CSRF hợp lệ nhưng quyền sai

**Given:** Bob authenticated và có CSRF của chính Bob.

**When:** PATCH order do Alice sở hữu.

**Then:** API trả 403 hoặc 404 theo contract; không thay đổi order/audit của Alice. Chứng minh CSRF token hợp lệ **không cấp quyền sở hữu tài nguyên**.

### Ca D — Session fixation + logout

**Given:** anonymous GET đã tạo session A.

**When:** đăng nhập thành công, lấy session B theo strategy và logout với current token.

**Then:** session cũ A không trở thành authenticated; session B được invalidate sau logout; dùng lại cookie cũ không được thao tác nghiệp vụ. Không nhầm `Set-Cookie` biến mất với server invalidation.

### Ca E — Session store nhiều node

**Given:** Spring Session Redis/JDBC thật, hai application instances dùng cùng configured store.

**When:** login qua instance 1, gửi subsequent request qua instance 2 bằng cùng cookie, logout qua instance 2.

**Then:** instance 1 cũng không chấp nhận phiên đã bị invalidated. Nếu chỉ có một instance, ghi rõ rằng test mới chứng minh session persistence trong một node, chưa chứng minh cross-node consistency.

### Phiếu bằng chứng cho nhóm

| Boundary | Input/fixture | Expected và cách quan sát |
|---|---|---|
| HTTP transport | Set-Cookie và Cookie qua client jar | Cookie scope và session reuse đúng |
| Spring Security | Login, CSRF, URL/method auth | Authenticated principal, 403/redirect đúng |
| CSRF repository | Token từ session/cookie | Thiếu/sai/cross-session bị chặn |
| Authorization | Alice/Bob + ownership | Bob không sửa order Alice |
| PostgreSQL | Fixture đã commit | No mutation trên 403, audit actor đúng trên success |
| Session store | Redis/JDBC nếu có | TTL/invalidation và cross-node đúng |
| CI | JUnit report, test profile và run ID | Security IT thực sự chạy, không skipped |

**Tiêu chí hoàn thành:** có ít nhất một test **HTTP live** giữ cookie jar và thực hiện GET CSRF → POST login → GET CSRF mới → POST protected API; thêm negative case 403 và kiểm tra persistence nếu DB thuộc mục tiêu. MockMvc test có thể bổ sung độ phủ nhưng không thay flow cookie thật.

## 24. Checklist review trước khi merge

- [ ] Đã phân biệt session, cookie, CSRF token, authentication và authorization?
- [ ] Tên test nêu rõ MockMvc in-process hay HTTP server thật?
- [ ] Với form login, đã kiểm tra redirect/entry point đúng thay vì mặc định mọi lỗi là 401?
- [ ] Security filters thực sự bật trong test; không dùng `addFilters=false` để che lỗi?
- [ ] Nếu dùng `@WithMockUser`, đã ghi rõ login/cookie không thuộc bằng chứng?
- [ ] Live HTTP client có CookieManager/cookie jar riêng cho từng user/test?
- [ ] GET token tạo/đọc CSRF thực và POST gửi cùng session cookie?
- [ ] Có lấy token mới sau login/logout khi token rotation được cấu hình?
- [ ] Token thiếu, sai và cross-session bị từ chối mà không tạo DB side effect?
- [ ] Authentication thành công không tự đồng nghĩa authorization theo resource owner?
- [ ] Có test user A/B, role/scope và ownership negative?
- [ ] Session fixation được kiểm tra theo strategy thực tế của app?
- [ ] Logout/expiration invalidate server session, không chỉ xóa cookie client?
- [ ] Cookie HttpOnly/Secure/SameSite/Path/Domain phù hợp và có HTTPS test khi cần?
- [ ] CORS, SameSite, CSRF và XSS được hiểu là những lớp khác nhau?
- [ ] Với SPA, CookieCsrfTokenRepository/request handler tương thích Spring Security version?
- [ ] Nếu dùng Spring Session, store thật Redis/JDBC được test đúng và không rò state?
- [ ] Nếu dùng WebFlux, đã dùng WebSession/SecurityWebFilterChain chứ không áp Servlet API?
- [ ] HTTP session security test có PostgreSQL fixture đã commit và cleanup rõ?
- [ ] Không dùng transaction rollback của JUnit để kết luận HTTP server đã rollback?
- [ ] Audit/outbox/Kafka không bị tạo cho request unauthorized/CSRF invalid?
- [ ] Test chạy độc lập, theo suite và CI không bị skip hoặc trộn cookie giữa jobs?
- [ ] CI logs đã che session cookie, token, password và dữ liệu nhạy cảm?

## 25. Câu hỏi tự kiểm tra

**1. Một `JSESSIONID` cookie có chứng minh user đã login không?** Không. Anonymous request lấy CSRF token cũng có thể tạo session và cookie.

**2. Session cookie có phải tự chứa roles và profile?** Thường không. Session ID là khóa tra cứu state phía server; chính sách auth quyết định thông tin được lưu ở đâu.

**3. Vì sao browser tự gửi session cookie tạo CSRF risk?** Vì cross-site request có thể tận dụng ambient credentials của người dùng dù người dùng không chủ động yêu cầu thao tác đó.

**4. `GET` cần CSRF token mặc định không?** Thường không theo matcher mặc định của Spring Security; GET phải giữ safe semantics và vẫn có thể yêu cầu authentication/authorization.

**5. POST chưa login nhưng thiếu CSRF có nhất thiết trả 401 không?** Không. CsrfFilter có thể trả 403 trước khi đến authentication entry point.

**6. `@WithMockUser` có kiểm tra password/login cookie không?** Không. Nó chỉ đưa security identity vào test context/request.

**7. `MockMvc.with(csrf())` có chứng minh frontend lấy token từ cookie/session đúng không?** Không. Nó là test helper tạo token hợp lệ trong mock request; cần live HTTP round-trip để kiểm tra client flow.

**8. Vì sao nên GET CSRF token mới sau login thành công?** Vì Spring Security có thể invalidate/rotate token cũ khi authentication thay đổi.

**9. Session fixation protection giải quyết gì?** Ngăn một session identifier có sẵn bị tái sử dụng như authenticated session sau khi nạn nhân login.

**10. Logout chỉ xóa cookie ở browser đã đủ không?** Không. Server session cần invalidation/thu hồi theo contract, vì client độc hại vẫn có thể gửi cookie cũ.

**11. Cookie `HttpOnly` có tự ngăn CSRF không?** Không. Nó hạn chế JavaScript đọc cookie, nhưng browser vẫn tự gửi cookie khi request phù hợp.

**12. `SameSite=Lax` có thay tất cả CSRF defenses không?** Không. Nó là một lớp hạn chế cross-site requests, không thay thế mọi chính sách token/Origin và không bảo vệ khỏi mọi bối cảnh.

**13. JWT token được gửi qua cookie có tự miễn CSRF không?** Không. Nếu browser tự đính kèm cookie, risk vẫn cần được xem xét.

**14. Vì sao Spring Security 6 có masked CSRF tokens?** Một số request handlers mask token để giảm nguy cơ side-channel BREACH; raw cookie token và masked attribute phải được cấu hình nhất quán khi dùng SPA.

**15. CSRF token hợp lệ có cho Bob sửa order Alice không?** Không. Authorization/ownership là điều kiện độc lập với CSRF.

**16. `HttpSession` và `WebSession` có thay thế trực tiếp được không?** Không. Chúng thuộc Servlet MVC và reactive WebFlux stacks khác nhau.

**17. Chạy Redis container có tự chứng minh app sử dụng Spring Session Redis không?** Không. Phải xác minh effective wiring, lưu/tải session, TTL và invalidation.

**18. Vì sao `@Transactional` trên JUnit không rollback row do live HTTP API commit?** Vì server xử lý request ở thread và transaction khác; cần fixture/cleanup sau commit.

**19. Một security test nhận HTTP 403 đã đủ bằng chứng không có order tạo ra chưa?** Chưa nếu mục tiêu là persistence; cần query DB/outbox/Kafka outcome tương ứng.

**20. Nguyên tắc quan trọng nhất của bài là gì?** Assert từng ranh giới thật — cookie, session store, CSRF filter, principal, quyền và DB commit — thay vì suy luận toàn bộ bảo mật từ một status code.

**Kết luận:** Session, cookie và CSRF liên kết browser với Spring Security filter chain nhưng đảm nhiệm những trách nhiệm **khác nhau**. Cookie thường mang session ID; session lưu trạng thái xác thực; CSRF token ngăn các unsafe requests lợi dụng cookie tự gửi; còn authorization quyết định user có được thao tác tài nguyên hay không. Một integration test đáng tin phải kiểm tra cả luồng đăng nhập/đổi session/lấy token/submit/logout, tách MockMvc khỏi HTTP live, bao phủ negative cases và quan sát PostgreSQL/Redis/Kafka khi thuộc phạm vi. Với JUnit, Spring TestContext, Testcontainers và fixture cô lập, các kiểm thử sẽ tạo được bằng chứng kỹ thuật đúng và lặp lại ổn định trên CI.
