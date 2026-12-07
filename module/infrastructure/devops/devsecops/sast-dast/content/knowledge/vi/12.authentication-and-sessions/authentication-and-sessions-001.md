# Cấu hình đăng nhập bằng biểu mẫu và bước xác minh đăng nhập thành công

Một trang `/login` hiển thị đúng, người dùng nhập tài khoản/mật khẩu rồi trình duyệt được chuyển tới `/dashboard`. Ta đã chứng minh người dùng đăng nhập thành công chưa? **Chưa đủ.** Chuyển hướng có thể do controller trả về thông thường, trình duyệt có thể mất cookie, phiên có thể chưa được gắn với danh tính, hoặc kiểm thử DAST đang nhìn một trang đăng nhập giả dạng response thành công. Muốn xác minh chính xác, phải kiểm tra **request xác thực, quyết định xác thực, session và một tài nguyên chỉ được truy cập sau khi xác thực**.

Bài học thuộc chương **Đăng nhập và phiên** của module **DEVSECOPS_SAST_DAST**. Người học sẽ cấu hình *form-based authentication* trong Spring Security (Servlet/Spring MVC), phân biệt **login page** với **login processing endpoint**, xác minh session bằng test dương/âm, xây quy trình đăng nhập có thể dùng cho OWASP ZAP khi chạy DAST, và tận dụng Semgrep/CodeQL để rà soát cấu hình hoặc đoạn mã có khả năng làm sai kết quả kiểm thử.

> **Giới hạn:** Các ví dụ dùng ứng dụng staging/lab, tài khoản giả và dữ liệu không nhạy cảm. Không chạy thử mật khẩu hàng loạt, không sử dụng tài khoản khách hàng thật và không lưu credential/cookie/token dưới dạng văn bản trong log hay artifact CI. Cú pháp Spring Security bên dưới minh họa kiểu Servlet với `SecurityFilterChain` hiện đại; cần đối chiếu phiên bản Spring Boot/Spring Security của dự án trước khi áp dụng.

## 1. Kết quả mong đợi sau bài học

Sau khi thực hành, người học có thể:

1. Giải thích trình tự **GET trang login → POST thông tin đăng nhập → authentication → session → request bảo vệ → logout**.
2. Cấu hình URL giao diện đăng nhập, endpoint xử lý credential, tên field và đường thành công/thất bại trong Spring Security.
3. Nhận diện vai trò của CSRF token, session cookie, session fixation protection, timeout và logout.
4. Phân biệt kết quả HTTP `302`/`200` với bằng chứng rằng **server thực sự xác thực đúng người dùng**.
5. Thiết kế phép kiểm thử login **dương** (credential hợp lệ) và **âm** (sai mật khẩu, thiếu CSRF, chưa đăng nhập, hết phiên, sai quyền).
6. Thiết lập trình quét DAST theo đúng form, session và **logged-in/logged-out indicator**, tránh scan vô tình ở trạng thái anonymous.
7. Phối hợp SAST/DAST, giải thích false positive, false negative, scan coverage gap và tạo quality gate CI/CD có cơ sở.

## 2. Kiến trúc của form login trong Spring Security

**Form login** nhận credential thông qua một HTML form, thường bằng `POST`; Spring Security xử lý yêu cầu qua filter, xác minh danh tính bằng hệ thống authentication phù hợp, rồi duy trì ngữ cảnh xác thực cho những request tiếp theo.

```mermaid
sequenceDiagram
    participant B as Trình duyệt / Test client
    participant S as Spring Security filters
    participant P as Authentication provider
    participant H as Handler ứng dụng

    B->>S: GET /login
    S->>H: GET trang login (public)
    H-->>B: HTML form + CSRF token
    B->>S: POST /login (username, password, CSRF)
    S->>P: Authenticate credentials
    alt Credential hợp lệ
        P-->>S: Authenticated principal
        S-->>B: Redirect /dashboard + trạng thái session theo cấu hình
        B->>S: GET /dashboard (session cookie)
        S->>H: Cho phép request được xác thực
        H-->>B: Trang chỉ người đã đăng nhập mới được xem
    else Credential sai
        P-->>S: Authentication failure
        S-->>B: Redirect /login?error (không xác thực)
    end
```

**Phân biệt các khái niệm:**

| Khái niệm | Vai trò | Nhầm lẫn thường gặp |
|---|---|---|
| **Login page URL** | URL GET để trình bày HTML form, ví dụ `/login` | Tưởng GET `/login` đã xác thực user |
| **Login processing URL** | URL POST được authentication filter nhận để xử lý credential | Tự tạo controller POST thay thế filter rồi bỏ sót cơ chế an toàn |
| **Username/password parameter** | Tên field mà filter lấy từ form | Form gửi `email` nhưng filter tìm `username`; login thất bại |
| **Authentication provider** | Xác minh credential và tạo danh tính/authorities | Nhận HTTP 302 rồi nghĩ provider đã xác thực |
| **SecurityContext** | Ngữ cảnh lưu `Authentication` cho request hiện tại, có cơ chế duy trì qua phiên khi phù hợp | Nhầm `Authentication` của một test mock với token/session thực |
| **Session cookie** | Cách client tham chiếu HTTP session trên server, thường có `JSESSIONID` | Chỉ thấy cookie là đủ chứng minh đăng nhập |
| **Success/failure handler** | Quyết định response sau khi xác thực thành công/thất bại | Coi mọi redirect là thành công |
| **Protected resource** | Endpoint cần authentication/authorization, dùng để kiểm chứng phiên | Chỉ test trang public và kết luận đã đăng nhập |

Ở cấu hình Spring Security thông dụng, `UsernamePasswordAuthenticationFilter` xử lý form login tại endpoint được khai báo. `AuthenticationManager`/provider xác minh credential theo bean/config hiện có. Những đường và filter cụ thể còn tùy phiên bản, nhiều `SecurityFilterChain`, profile và cấu hình bảo mật khác của ứng dụng.

### 2.1. Authentication khác authorization

**Authentication** trả lời **“người gọi là ai?”**. **Authorization** trả lời **“người đó được làm gì trên tài nguyên nào?”**.

Ví dụ user `qa-viewer` đăng nhập thành công nhưng vẫn phải bị từ chối `GET /admin/reports` nếu không có quyền admin. Nếu ứng dụng trả `403` cho admin endpoint, có thể là bằng chứng **xác thực thành công nhưng thiếu quyền**, chứ không nhất thiết là login thất bại. Vì thế bước xác minh login nên dùng một endpoint yêu cầu **đăng nhập nhưng không đòi quyền đặc biệt**, sau đó mới kiểm tra phân quyền riêng.

## 3. Ví dụ cấu hình Spring Security cho form login

Ví dụ một ứng dụng Spring Boot/Spring MVC có trang login tự thiết kế, trang dashboard bảo vệ và endpoint `/app/whoami` dành cho việc xác minh phiên.

### 3.1. Cấu hình filter chain

```java
@Configuration
@EnableWebSecurity
class SecurityConfiguration {

    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    "/login", "/css/**", "/js/**", "/images/**",
                    "/health/public"
                ).permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated()
            )
            .formLogin(form -> form
                .loginPage("/login")
                .loginProcessingUrl("/login")
                .usernameParameter("username")
                .passwordParameter("password")
                .defaultSuccessUrl("/dashboard", true)
                .failureUrl("/login?error")
                .permitAll()
            )
            .logout(logout -> logout
                .logoutUrl("/logout")
                .logoutSuccessUrl("/login?logout")
                .invalidateHttpSession(true)
                .deleteCookies("JSESSIONID")
            );
        return http.build();
    }

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }
}
```

Cần hiểu **ý nghĩa**, không chỉ chép code:

- `/login` là đường trang login **và** URL xử lý POST do cấu hình này chọn; **GET `/login`** vẫn cần một handler/view để tạo form.
- `usernameParameter`/`passwordParameter` phải trùng `name` của ô nhập trong HTML; tên field không quyết định việc hiển thị label.
- `defaultSuccessUrl("/dashboard", true)` dùng trang đích cố định sau xác thực thành công theo cấu hình mẫu. Nếu dùng `false` hoặc không ép URL, saved-request behavior có thể chuyển hướng tới URL mà user định truy cập trước khi login. Khi kiểm thử, **không mặc định mọi thành công đều tới một đường cố định**.
- `failureUrl("/login?error")` là đường khi **authentication thất bại**, không đồng nghĩa mọi lỗi CSRF, thiếu route hoặc lỗi máy chủ đều đi qua handler đó.
- CSRF protection **không bị tắt** trong ví dụ. Với form login dựa trên cookie/session, đây là kiểm soát quan trọng.
- `PasswordEncoder` cần được sử dụng cùng cơ chế lưu/kiểm tra mật khẩu phù hợp. Khai báo bean không bảo đảm tài khoản thật đã được lưu bằng BCrypt; phải xác minh nơi tạo người dùng và cấu hình provider.
- `logoutUrl("/logout")` với CSRF protection mặc định thường dùng **POST có CSRF token**; không nên cho rằng GET `/logout` chắc chắn đã hủy session.
- Cấu hình mẫu dùng một `SecurityFilterChain` không giới hạn bằng `securityMatcher` nên có thể bao phủ request còn lại; nhiều chain dùng `@Order` cần phân tích độc lập.

**Không đưa mã ví dụ vào production như cấu hình hoàn chỉnh.** Ứng dụng cần thêm account lifecycle, rate limit/throttling phù hợp, MFA khi cần, chính sách lưu session, transport security, monitoring và các điều kiện bảo vệ dựa trên threat model.

### 3.2. Controller GET trang login và endpoint whoami

```java
@Controller
class WebPageController {

    @GetMapping("/login")
    String login() {
        return "login";
    }

    @GetMapping("/dashboard")
    String dashboard() {
        return "dashboard";
    }
}

@RestController
class SessionProofController {

    @GetMapping("/app/whoami")
    Map<String, Object> whoami(Principal principal) {
        return Map.of(
            "authenticated", true,
            "username", principal.getName()
        );
    }
}
```

`/app/whoami` **không** nằm trong các URL `permitAll` ở ví dụ `webSecurity`, nên request cần một phiên đã được xác thực. Chỉ với giả định chain này đang áp dụng đúng và endpoint được triển khai, trả body `authenticated:true` cùng username là tín hiệu hữu ích cho test. **Không đặt endpoint xác minh danh tính vào public whitelist**; nếu API chấp nhận username do client gửi và chỉ phản chiếu lại, nó không chứng minh login.

Trong ứng dụng thật, trả thông tin tối thiểu (ví dụ tên tài khoản test và vài thuộc tính không nhạy cảm), không trả token, hash mật khẩu, session ID hoặc thông tin phân quyền không cần thiết.

### 3.3. Trang login Thymeleaf

Giả sử ứng dụng dùng Thymeleaf/Spring MVC với template `templates/login.html`:

```html
<!DOCTYPE html>
<html xmlns:th="http://www.thymeleaf.org" lang="vi">
<head>
  <meta charset="UTF-8">
  <title>Đăng nhập</title>
</head>
<body>
  <h1>Đăng nhập</h1>

  <p th:if="${param.error}">Đăng nhập không thành công.</p>
  <p th:if="${param.logout}">Bạn đã đăng xuất.</p>

  <form th:action="@{/login}" method="post">
    <label for="username">Tên đăng nhập</label>
    <input id="username" name="username" autocomplete="username" required>

    <label for="password">Mật khẩu</label>
    <input id="password" name="password" type="password"
           autocomplete="current-password" required>

    <input type="hidden"
           th:name="${_csrf.parameterName}"
           th:value="${_csrf.token}">
    <button type="submit">Đăng nhập</button>
  </form>
</body>
</html>
```

Giải thích:

1. `th:action="@{/login}"` tạo URL gửi form; field `name="username"` và `name="password"` khớp cấu hình filter.
2. `_csrf.parameterName`/`_csrf.token` dùng CSRF token do Spring Security cung cấp trong request attribute ở môi trường có CSRF protection. Thymeleaf/Spring integration cũng có thể tự chèn CSRF field cho form trong một số cấu hình; kiểm tra HTML render thật để tránh thiếu token hoặc đưa field trùng không cần thiết.
3. Không in credential vào template, log, URL/query string hoặc thông báo lỗi.
4. `param.error` chỉ là dấu hiệu URL có tham số `error`; **không phải phép kiểm tra server đã ghi nhận thất bại ở lần POST trước** nếu người dùng tự truy cập URL đó.
5. Sử dụng HTTPS thực sự cho login và protected routes. Input `type="password"` chỉ che ký tự trong UI; **không mã hóa credential khi truyền mạng**.

Trình quét DAST hoặc trình duyệt phải **lấy GET `/login` trước** để nhận CSRF token và cookie session theo cơ chế ứng dụng; rồi mới POST credential đúng field. Nếu nhập POST trực tiếp không CSRF token trong môi trường yêu cầu token, test sẽ thất bại **trước khi kiểm tra username/password**.

### 3.4. Tài khoản test và password encoder

Trong lab, có thể cấu hình `UserDetailsService` in-memory với mật khẩu được encode bởi `PasswordEncoder`. Đối với hệ thống thật, xác thực có thể qua database, LDAP, IdP hoặc cơ chế khác. Một test login có ý nghĩa phải chứng minh:

- Account test thực sự tồn tại và trạng thái account enabled/unlocked.
- Password trong store được tạo theo encoder phù hợp.
- Authentication provider đúng được gọi.
- Role/authority test khớp chính sách.
- Account chỉ có quyền vừa đủ cho scope kiểm thử.

**Không** hardcode mật khẩu của môi trường thật vào `SecurityConfiguration`, test source, workflow YAML hay cấu hình scanner được commit vào Git. CI nên nhận credential test từ secret manager, bảo đảm log được redact và rotate sau khi sử dụng theo quy trình.

## 4. Từng bước xác minh đăng nhập thành công

Một lần login test đáng tin phải có **nhiều bước nối tiếp** thay vì chỉ assert mã status.

### 4.1. Bảng trạng thái cần quan sát

| Bước | Request | Kỳ vọng chính | Không được suy ra |
|---|---|---|---|
| S1 | `GET /login` | Trả form đúng, có action và CSRF khi cần | Đã đăng nhập |
| S2 | `POST /login` credential hợp lệ + CSRF | Filter xử lý authentication và trả thành công theo cấu hình | `302` tự chứng minh auth thành công |
| S3 | Lưu cookie/session do server cấp | Client duy trì session qua redirect/request | Có `JSESSIONID` là chắc chắn auth hợp lệ |
| S4 | `GET /app/whoami` cùng cookie | Nhận user test đúng và trạng thái authenticated | User có quyền admin hoặc tenant khác |
| S5 | `GET /dashboard` cùng cookie | Truy cập resource protected | Một endpoint protected bảo đảm tất cả endpoints an toàn |
| S6 | `POST /logout` với CSRF hợp lệ | Session/authentication kết thúc theo cấu hình | Chỉ thấy redirect là session đã bị thu hồi |
| S7 | `GET /app/whoami` sau logout với cookie cũ | Không còn truy cập như user đã xác thực | Mọi token khác của user đã bị thu hồi |

Các giả định như URL, HTTP status, cookie và behavior redirect **phải lấy từ cấu hình app đang chạy**, không tự áp từ một ứng dụng sang ứng dụng khác.

### 4.2. Phân biệt HTTP redirect và authentication success

Tùy ứng dụng, `POST /login` thành công có thể trả `302 Location: /dashboard`; thất bại có thể trả `302 Location: /login?error`. Tuy nhiên:

- Middleware/SSO có thể luôn redirect dù authentication chưa hoàn thành.
- Browser/test client tự follow redirect có thể chỉ ghi status cuối `200` của trang login thất bại.
- Proxy có thể redirect HTTP sang HTTPS trước khi request tới filter.
- Ứng dụng có thể dùng success handler tùy chỉnh trả JSON/`204`; không phải login nào cũng redirect.
- Controller tự viết có thể trả `302` nhưng không thiết lập `SecurityContext`.

**Quy tắc:** kiểm tra response login *và* gửi request mới với cùng session tới **protected endpoint** để xác nhận danh tính, không dừng ở `Location` header.

### 4.3. Client cần giữ cookie qua các request

Với xác thực form session-based, server thường liên kết một phiên với session cookie (thường là `JSESSIONID`). Khi client không giữ cookie, request sau có thể quay về login.

Ví dụ sử dụng `curl` trên môi trường test để minh họa cookie jar:

```bash
# Khởi tạo phiên test và lấy HTML form (chứa CSRF token nếu được bật).
curl --silent --show-error \
  --cookie-jar /tmp/qa-session.cookies \
  "https://staging.example.test/login" \
  --output /tmp/qa-login.html

# Bước POST login cần điền đúng CSRF token, username/password
# và dùng lại cookie jar. Không in mật khẩu ra shell history hoặc log.
# Sau login, giữ cookie để gọi /app/whoami và kiểm tra danh tính.
```

Đây là **quy trình minh họa**, cố ý không tự trích token từ HTML để tránh nhầm cơ chế CSRF. Với CI cần dùng client/test framework có hỗ trợ form/CSRF thật, secret manager và lưu cookie jar trong vị trí cô lập, không xuất ra artifact. Không dùng `curl -v` hay echo biến chứa credential khi đang thu thập bằng chứng.

### 4.4. Xác minh danh tính chứ không chỉ “không bị 401”

Một test có thể gọi `GET /app/whoami` với cookie đã cấp và so sánh:

```json
{
  "authenticated": true,
  "username": "qa-viewer-alpha"
}
```

Khi chưa login, endpoint này **không được trả JSON xác nhận user đó**. Tùy Spring Security và cấu hình form login, request anonymous có thể bị `302` sang `/login` thay vì `401`. Nếu tool follow redirect rồi thấy `200`, phải kiểm tra URL cuối và **body đúng nội dung whoami**, không chỉ status.

Đặt `logged-in indicator` vào nội dung **chỉ tồn tại ở trạng thái đã xác thực**, ví dụ giá trị `username` chính xác từ principal server ở protected endpoint; không dùng chuỗi “Welcome” chung của cả trang login công khai.

## 5. Kiểm thử âm: thất bại phải thật sự thất bại

Chỉ kiểm tra đăng nhập thành công dễ tạo kết luận giả: một hệ thống bỏ qua password hoặc test mock bypass filter vẫn có thể cho kết quả xanh. Cần **ít nhất một ca đối chứng thất bại**.

### 5.1. Ma trận login/session

| Case | Hành động | Kỳ vọng | Rủi ro nếu bỏ kiểm tra |
|---|---|---|---|
| AUTH-01 | GET trang login | Form action/field đúng; CSRF token khi cần | DAST không thể gửi đúng request |
| AUTH-02 | Login credential hợp lệ | Authenticated principal đúng, protected request được phép | Nhầm redirect với login |
| AUTH-03 | Sai password | Không tạo phiên authenticated của user; protected request bị từ chối | Scanner tưởng luôn thành công |
| AUTH-04 | User không tồn tại | Không có authentication thành công; thông điệp không lộ thông tin quá mức | Lộ thông tin account hoặc tạo false positive |
| AUTH-05 | POST thiếu/sai CSRF token (khi CSRF áp dụng) | Bị từ chối theo CSRF policy | Test dùng sai cơ chế và cho rằng password sai |
| AUTH-06 | Anonymous gọi protected URL | Không nhận dữ liệu bảo vệ | Endpoint thực ra public |
| AUTH-07 | Viewer vào admin URL | Bị từ chối dù login đã thành công | Nhầm authentication với authorization |
| AUTH-08 | Logout bằng cơ chế hợp lệ | Cookie/phiên cũ không còn chứng minh logged-in | Session chưa được vô hiệu hóa |
| AUTH-09 | Hết session timeout | Không còn truy cập protected resource | Scanner tiếp tục với phiên hết hạn |
| AUTH-10 | Hai user dùng cookie jar khác nhau | Danh tính không lẫn nhau | Test trộn session/tenant |
| AUTH-11 | Login lại sau logout | Phiên mới hoạt động đúng | Hỏng state lifecycle |
| AUTH-12 | Mở URL login khi đã đăng nhập | Hành vi theo policy, không làm mất quyền sai | Test đưa ra giả định redirect cứng |

Khi đánh giá bảo vệ login, cũng cần xem throttling/brute-force protection và MFA **trong môi trường test được phê duyệt**, nhưng không thử nhiều mật khẩu hoặc vượt rate limit. Nếu có MFA, scanner nên dùng cơ chế test identity được phê duyệt/luồng có thể tự động hóa, không vô hiệu hóa MFA production chỉ để scan.

### 5.2. Sai mật khẩu khác sai CSRF

Hai request đều có thể thất bại nhưng ở các tầng khác nhau:

```text
Sai mật khẩu:
  CSRF hợp lệ → UsernamePasswordAuthenticationFilter xử lý
              → AuthenticationProvider từ chối
              → failure handler/response

Sai hoặc thiếu CSRF:
  Request bị từ chối ở CSRF protection
              → thường không tới bước kiểm tra mật khẩu
```

Nếu báo cáo chỉ có dòng “POST login bị 403”, không thể kết luận password sai hay form login không hoạt động. Cần xác định response, filter, config và request body/CSRF (đã redact). **Đừng sửa lỗi cấu hình test bằng cách tắt CSRF của toàn ứng dụng.**

## 6. Spring Security Test: kiểm tra đúng filter và session

Với Spring MVC, `MockMvc` cùng Spring Security Test cho phép kiểm thử flow mà không cần triển khai một máy chủ HTTP công khai. Để có ý nghĩa, test phải chạy **Spring Security filter chain** và dùng cấu hình authentication test phù hợp.

### 6.1. Test POST form login thật

Ví dụ cấu hình như mục 3 có đường thành công cố định `/dashboard`:

```java
@SpringBootTest
@AutoConfigureMockMvc
class FormLoginIntegrationTest {

    @Autowired MockMvc mvc;

    @Test
    void validCredentialsCanReachProtectedWhoami() throws Exception {
        MvcResult login = mvc.perform(
                post("/login")
                    .param("username", "qa-viewer-alpha")
                    .param("password", "example-test-secret")
                    .with(csrf())
            )
            .andExpect(status().is3xxRedirection())
            .andExpect(redirectedUrl("/dashboard"))
            .andReturn();

        MockHttpSession session =
            (MockHttpSession) login.getRequest().getSession(false);

        assertNotNull(session);

        mvc.perform(get("/app/whoami").session(session))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.username").value("qa-viewer-alpha"))
            .andExpect(jsonPath("$.authenticated").value(true));
    }

    @Test
    void invalidPasswordMustNotAuthenticate() throws Exception {
        MvcResult failed = mvc.perform(
                post("/login")
                    .param("username", "qa-viewer-alpha")
                    .param("password", "incorrect-test-secret")
                    .with(csrf())
            )
            .andExpect(status().is3xxRedirection())
            .andExpect(redirectedUrl("/login?error"))
            .andReturn();

        MockHttpSession session =
            (MockHttpSession) failed.getRequest().getSession(false);

        if (session != null) {
            mvc.perform(get("/app/whoami").session(session))
                .andExpect(status().is3xxRedirection());
        }
    }
}
```

Đoạn trên **minh họa cấu trúc kiểm thử**, các import/dependency và fixture người dùng cần được cấu hình trong dự án. Trong thực tế:

- Tên user và password trong ví dụ là **giá trị giả của fixture**; với CI dùng test account được tạo riêng và secret test theo chính sách.
- `.with(csrf())` tạo token phù hợp cho MockMvc, giúp thực sự kiểm thử authentication thay vì bị CSRF từ chối.
- `@AutoConfigureMockMvc` với Spring Boot/Spring Security Test chuẩn phải bảo đảm filter chain được áp dụng. Nếu team tạo `MockMvc` thủ công, cần tích hợp Spring Security đúng.
- Kết quả `302`/`/dashboard` phụ thuộc `defaultSuccessUrl`. Nếu app dùng saved request hoặc success handler khác, điều chỉnh expected và **vẫn giữ bước protected request**.
- Trên một số cấu hình stateless hoặc provider khác, request login có thể không tạo `HttpSession`. Khi đó cần test theo cơ chế phiên/token thực tế thay vì ép ép kiểu session.
- Với tài khoản sai, cũng phải đảm bảo **không xuất hiện authenticated principal**, kể cả khi không có session để gửi tiếp.

**Lưu ý:** Test thường cần đủ import (JUnit, MockMvc, `csrf()`, `jsonPath()`, `MockHttpSession`...). Đừng sao chép riêng các method này rồi giả định đã có dependency, bean và database fixture.

### 6.2. Test `@WithMockUser` không phải test đăng nhập thật

`@WithMockUser(username="qa-viewer-alpha")` hoặc `with(user(...))` giúp đặt security context giả trong test authorization. Nó **không tự gửi form, không xác minh mật khẩu, không chứng minh AuthenticationProvider đã hoạt động và không xác minh cookie/session**.

Dùng phân tách:

| Công cụ test | Mục đích đúng |
|---|---|
| `@WithMockUser` | Unit/MockMvc test authorization dưới danh tính giả |
| `post("/login").with(csrf())` với credential | Kiểm thử form authentication theo chain/provider trong test context |
| MockMvc duy trì `MockHttpSession` | Kiểm thử việc request tiếp theo nhận danh tính qua session |
| HTTP client/cookie jar trên staging | Kiểm thử cookie, transport, proxy và session end-to-end |
| ZAP có user/context | DAST trên endpoint được crawl trong trạng thái authenticated |

Một nhóm có thể có hàng trăm test `@WithMockUser` xanh nhưng trang login thật hỏng do CSRF field, field name không khớp hoặc loginProcessingUrl sai. Vì vậy, nên có **ít nhất một phép thử form end-to-end**.

### 6.3. Test logout và thời hạn session

```java
@Test
void logoutRevokesCurrentSession() throws Exception {
    MvcResult login = mvc.perform(post("/login")
            .param("username", "qa-viewer-alpha")
            .param("password", "example-test-secret")
            .with(csrf()))
        .andExpect(status().is3xxRedirection())
        .andReturn();

    MockHttpSession session =
        (MockHttpSession) login.getRequest().getSession(false);
    assertNotNull(session);

    mvc.perform(post("/logout")
            .session(session)
            .with(csrf()))
        .andExpect(status().is3xxRedirection());

    mvc.perform(get("/app/whoami").session(session))
        .andExpect(status().is3xxRedirection());
}
```

**Đây là hướng kiểm thử, không phải bảo đảm đoạn test luôn chạy đúng nguyên xi với mọi setup.** Sau logout, session có thể đã bị invalidated và MockMvc khi tái sử dụng object session cũ có thể phát sinh exception hoặc phải gửi request mới bằng cookie/ID cũ. Trong dự án thật, chọn cách assert phù hợp với MockMvc/config: xác minh session bị invalidated, SecurityContext đã bị clear, rồi dùng HTTP client hoặc request mới chứng minh cookie/phiên cũ không còn truy cập tài nguyên bảo vệ. **Không coi “logout trả 302” là đủ.**

Đối với session timeout, dùng test clock/container session management hoặc môi trường test có timeout ngắn để kiểm tra. Không dùng `sleep` lâu trong pipeline chỉ để đợi timeout production mặc định.

## 7. Cookie và session: những thuộc tính cần kiểm tra

Form login dựa trên session có hai khía cạnh: **server-side authentication state** và **client-side session identifier**. Nếu bảo vệ session yếu, việc login thành công có thể đi kèm rủi ro chiếm phiên.

| Kiểm soát | Ý nghĩa | Cách kiểm chứng |
|---|---|---|
| **HTTPS** | Bảo vệ credential và session trên đường truyền | Request login/session chỉ qua HTTPS hợp lệ |
| **Secure cookie flag** | Cookie chỉ gửi qua kết nối bảo mật | Xem `Set-Cookie` trên môi trường HTTPS |
| **HttpOnly** | Hạn chế JavaScript đọc cookie | Kiểm tra cookie flag; không thay thế phòng XSS |
| **SameSite** | Hạn chế một số bối cảnh cross-site cookie | Xem policy phù hợp với SSO/flow; không thay thế CSRF |
| **Session fixation protection** | Tránh giữ nguyên session identifier có thể bị cố định trước authentication | So session trước/sau login trong môi trường test; xét behavior rotation |
| **Session timeout** | Giới hạn thời gian phiên không hoạt động | Test hết phiên không còn quyền |
| **Logout invalidation** | Kết thúc phiên server và dọn dữ liệu liên quan theo policy | Thử cookie cũ sau logout |
| **Session isolation** | Các client/tenant không vô tình chia sẻ session | Tách cookie jar của user A/B |

Trong Spring Boot có các tùy chọn cấu hình cookie/session tùy bản dùng. Ví dụ minh họa:

```properties
server.servlet.session.timeout=30m
server.servlet.session.cookie.http-only=true
server.servlet.session.cookie.secure=true
server.servlet.session.cookie.same-site=lax
```

Các thuộc tính cần được đối chiếu với Spring Boot/Servlet container hiện tại và kiến trúc HTTPS termination/proxy; đặt `Secure` đúng chỉ là một phần, cần chắc chắn client thực sự đi qua HTTPS. Chính sách `SameSite` cũng phải xét luồng đăng nhập liên miền và SSO. Không tự chuyển mọi ứng dụng sang `SameSite=Strict` nếu sẽ phá vỡ flow hợp lệ mà không có biện pháp tương đương.

### 7.1. Session fixation protection

**Session fixation** là việc kẻ tấn công cố khiến nạn nhân dùng một session identifier đã biết trước login, rồi lợi dụng identifier đó sau khi nạn nhân xác thực. Spring Security có hỗ trợ bảo vệ session fixation trong cấu hình session-based; cách bảo vệ cụ thể phụ thuộc Servlet container/phiên bản và chính sách.

Khi kiểm thử trên staging:

1. Lấy session trước login bằng GET `/login` (nếu ứng dụng tạo session).
2. Đăng nhập bằng credential hợp lệ.
3. Kiểm tra session identifier có được thay mới/đổi tương ứng theo cơ chế bảo vệ đã chọn.
4. Xác minh session sau login được server nhận và phiên trước không bị dùng lại trái chính sách.
5. Không in session IDs thô vào báo cáo chia sẻ; chỉ lưu dạng so sánh hoặc fingerprint không đảo ngược theo quy định.

Không phải mọi response login đều có `Set-Cookie` mới nếu cookie/session đã tồn tại theo cấu hình khác; cần đọc cơ chế Spring Security và bằng chứng runtime trước khi phân loại lỗi.

### 7.2. “Remember me” khác session login thông thường

Nếu bật remember-me, ứng dụng có thể tự xác thực lại sau khi HTTP session hết hạn nhờ một cookie hoặc token khác. Vì thế test “đợi session timeout rồi vẫn truy cập được” **chưa chắc là lỗ hổng** nếu chức năng remember-me được bật có chủ đích. Phải kiểm tra chính sách token remember-me, tính bảo mật cookie, revoke khi logout/password change và phạm vi cần re-authentication.

Trong ví dụ bài học, **không bật remember-me**, giúp phân tích riêng session login. Khi áp dụng cho dự án thật, ghi rõ các cơ chế tái xác thực tự động.

## 8. Các sai cấu hình phổ biến khiến login hoặc scanner thất bại

### 8.1. Trang login bị bảo vệ, tạo vòng lặp redirect

Ví dụ sai về ý tưởng:

```java
http
    .authorizeHttpRequests(auth -> auth
        .anyRequest().authenticated()
    )
    .formLogin(form -> form
        .loginPage("/login")
    );
```

Nếu đường `GET /login` không được permit phù hợp, user chưa đăng nhập có thể bị chuyển hướng liên tiếp tới chính trang login. Trong cấu hình thực tế, `formLogin().permitAll()` hoặc rule cụ thể cho `/login` giúp giải quyết. Cần kiểm tra **chuỗi redirect** thay vì chỉ status cuối.

### 8.2. Form gửi sai URL hoặc tên field

```html
<!-- Sai nếu Spring Security đợi POST /login và field username -->
<form action="/authenticate" method="post">
  <input name="email">
  <input name="password" type="password">
</form>
```

Nếu filter đang nghe `POST /login` và tìm `username`/`password`, request trên có thể đi sang controller khác, trả `404` hoặc bị auth policy chặn. Cách sửa là đồng bộ:

- `loginProcessingUrl(...)` với form `action`.
- `usernameParameter(...)` với input `name`.
- `passwordParameter(...)` với input `name`.
- HTTP method, content type và CSRF token.

Không tự suy rằng tên field “email” sai; nó **hợp lệ nếu bộ lọc được cấu hình `usernameParameter("email")`**.

### 8.3. Login endpoint nằm ngoài `SecurityFilterChain`

Trong ứng dụng nhiều chain:

```java
@Bean
@Order(1)
SecurityFilterChain apiOnly(HttpSecurity http) throws Exception {
    http.securityMatcher("/api/**")
        .formLogin(form -> form.loginPage("/login"))
        .authorizeHttpRequests(auth -> auth.anyRequest().authenticated());
    return http.build();
}
```

Đoạn trên là ví dụ **cần xem xét**: chain chỉ khớp `/api/**` trong khi login page/processing URL mặc định `/login` nằm ngoài phạm vi. Nếu không có chain phù hợp khác cung cấp chức năng login, request `/login` không đi qua filter xác thực mong đợi. Phải lập bảng **mỗi route → chain đầu tiên khớp → filter thực sự chạy**, đặc biệt với `@Order` và các login URL do filter cung cấp.

### 8.4. Người dùng đăng nhập được nhưng không thể truy cập endpoint để xác minh

Nguyên nhân thường gặp:

- `/app/whoami` yêu cầu role cao hơn user test.
- CSRF chỉ liên quan HTTP method không an toàn, còn endpoint GET bị redirect do thiếu session.
- Client không gửi cookie do domain/path/SameSite/Secure hoặc dùng HTTP thay vì HTTPS.
- Proxy đổi path/context gây matcher lệch.
- Session đã hết hạn hoặc cookie jar của user khác ghi đè.
- Test sử dụng cookie từ environment/build khác.
- JWT/bearer flow được triển khai thay cho session login ở API riêng.

Kết luận đúng có thể là `AUTH_FLOW_BROKEN` hoặc `INCONCLUSIVE`, không phải mặc định “password sai”.

### 8.5. Lỗi an toàn khác dù login hoạt động

| Dấu hiệu | Vì sao cần rà soát |
|---|---|
| `csrf(csrf -> csrf.disable())` trên web session | Có thể mở bề mặt CSRF khi trình duyệt tự gửi cookie |
| `NoOpPasswordEncoder` hoặc lưu mật khẩu plaintext | Không bảo vệ mật khẩu lưu trữ |
| Custom login controller tự so sánh password và set session thiếu kiểm soát | Dễ bỏ qua cơ chế hashing, fixation protection, failure handling |
| Redirect đến URL lấy trực tiếp từ request | Có thể dẫn tới open redirect nếu không xác minh |
| Thông điệp lỗi tiết lộ account tồn tại/không tồn tại | Có thể hỗ trợ user enumeration |
| Session cookie thiếu `Secure`/`HttpOnly` theo threat model | Tăng nguy cơ lộ/đọc session ID |
| Không kiểm tra role/tenant sau login | Lỗi authorization dù authentication thành công |
| Credential hoặc session ID được log ở DEBUG | Rò rỉ bí mật qua log/CI |
| Bỏ qua lockout/rate limit phù hợp | Tăng khả năng brute force/credential stuffing |

**Không biến mọi dấu hiệu thành lỗ hổng xác nhận nếu thiếu ngữ cảnh.** Ví dụ `csrf().disable()` trên API chỉ nhận bearer token không dùng cookie có threat model khác với HTML form session-based; rule SAST nên đặt thành **review candidate** và xác minh.

## 9. Thiết lập form-based authentication cho OWASP ZAP

ZAP cần **đăng nhập được và biết khi nào đã mất phiên** để các request DAST diễn ra với đúng quyền. Scanner tìm ít alert vì bị đưa về trang login là lỗi kiểm thử rất thường gặp.

### 9.1. Các thành phần cần cấu hình

1. **Context:** giới hạn URL/host/path của ứng dụng test; loại endpoint ngoài phạm vi.
2. **Authentication method:** cấu hình form-based (hoặc script/browser-based nếu luồng yêu cầu JavaScript/MFA/SSO).
3. **Login request URL:** endpoint POST thực tế, ví dụ `https://staging.example.test/login`.
4. **Request body/field:** đúng `username`, `password` và những trường cần thiết khác.
5. **Users:** tài khoản test riêng cho role/tenant; credential từ secret store, không đưa password vào báo cáo.
6. **Session management:** cơ chế cookie/session phù hợp với ứng dụng.
7. **Verification URL:** endpoint protected ổn định như `/app/whoami`, không yêu cầu quyền admin đặc biệt.
8. **Logged-in indicator:** dấu hiệu do server phát ra **chỉ khi đang xác thực thành công**.
9. **Logged-out indicator:** dấu hiệu từ trang login/response khi chưa có phiên; tránh chuỗi chung.
10. **CSRF handling:** bảo đảm lấy token mới từ login page và gửi kèm khi cần; tùy phiên bản ZAP/add-on, form-based built-in có thể cần bổ sung script hoặc browser flow để xử lý CSRF động.

Cú pháp và tên menu trong ZAP thay đổi theo phiên bản; các bước trên là **định hướng cấu hình**, không phải một YAML cấu hình ZAP có thể nạp nguyên xi.

### 9.2. Chọn logged-in/logged-out indicators có phân biệt

Ví dụ `GET /app/whoami` trả:

```json
{
  "authenticated": true,
  "username": "qa-viewer-alpha"
}
```

Trong test, **logged-in indicator** có thể dựa vào chuỗi ổn định gắn với danh tính `qa-viewer-alpha` trong **protected response**. **Logged-out indicator** nên dựa vào response login riêng hoặc nội dung xác minh chưa có session. Cả hai cần được kiểm tra bằng request thật với cookie hợp lệ và cookie hết hạn.

Những indicator kém chất lượng:

- Từ `"Login"` xuất hiện cả trên header điều hướng của trang đã đăng nhập.
- Status cuối `200` sau khi client follow redirect về trang login.
- Chuỗi `"Welcome"` là text chung trong layout.
- Cookie `JSESSIONID` có mặt ngay trước khi user nhập credential.
- Response của endpoint `/health` luôn trả `200` cho anonymous.

**Quy tắc:** một indicator phải đủ phân biệt hai trạng thái trên cùng endpoint và identity dự kiến. Nếu detector không phân biệt được, job DAST cần báo **AUTH_NOT_VERIFIED**, không đánh PASS.

### 9.3. Kiểm tra session trước và trong lúc scan

Một phép smoke test cho ZAP:

```text
A. Chưa đăng nhập:
   GET /app/whoami → login redirect / unauthorized
   Không có qa-viewer-alpha trong protected body.

B. Đăng nhập:
   GET /login → lấy form + CSRF.
   POST /login → authentication success theo app.
   GET /app/whoami (same cookies) → username qa-viewer-alpha.

C. Kiểm tra quyền:
   GET /admin/reports (qa-viewer-alpha) → bị từ chối.
   GET /dashboard → cho phép.

D. Mất phiên / logout:
   GET /app/whoami (sau logout/session timeout) → logged out.
   Scanner phải nhận diện và re-authenticate qua cơ chế test nếu được cấu hình.
```

Nếu C bị chặn ở trang admin, **đừng nghĩ scanner chưa đăng nhập**, bởi user thường bị từ chối admin là hành vi hợp lệ. Xác minh login bằng B trước khi đánh giá quyền ở C.

### 9.4. Anti-CSRF và đăng nhập trong DAST

Một số form có hidden token được cập nhật mỗi lần GET login và liên kết với session. Khi scanner dùng cùng một body POST tĩnh chứa token cũ, authentication có thể thất bại do CSRF. Cách xử lý an toàn:

- Bật hỗ trợ xử lý anti-CSRF token theo phiên bản ZAP nếu đáp ứng flow.
- Với token động hoặc JavaScript login, dùng authentication script hoặc browser-based authentication **được phê duyệt**.
- Test bằng GET form → lấy token tương ứng → POST bằng cookie cùng phiên.
- Theo dõi status/redirect và endpoint xác minh danh tính.
- Không tắt CSRF trên ứng dụng thật chỉ vì ZAP form login chưa cấu hình đúng.

Đặc biệt nếu ứng dụng dùng SSO, MFA, captcha hoặc luồng phức tạp, xác thực bằng form mặc định có thể không áp dụng; phải dùng mô hình login tương ứng hoặc test account/scenario được tổ chức cho phép.

### 9.5. Một người dùng cho mỗi ngữ cảnh quyền

Không dùng một cookie jar chung cho mọi role/tenant; cookie của admin có thể khiến scanner quét với quyền quá cao và bỏ qua lỗi phân quyền của user thường. Nên tạo test identity độc lập:

| Identity | Role/tenant | Phạm vi test |
|---|---|---|
| `qa-viewer-alpha` | VIEWER / Alpha | Trang chung, dữ liệu Alpha, từ chối admin |
| `qa-editor-alpha` | EDITOR / Alpha | Chỉnh sửa đối tượng Alpha được phép |
| `qa-viewer-beta` | VIEWER / Beta | Chứng minh không đọc dữ liệu Alpha |
| `qa-admin-test` | Admin theo policy test | Các route cần quyền quản trị |
| Anonymous | Chưa đăng nhập | Chặn truy cập protected endpoints |

Mỗi identity cần **credential riêng và session management riêng**; khi test tenant, seed dữ liệu mẫu có owner/tenant rõ ràng. Các bài kiểm tra BOLA/IDOR thường cần **API/integration test chuyên biệt**, không chỉ dựa vào ZAP crawler.

## 10. Phân tích login qua góc nhìn SAST và DAST

SAST quan sát code và config; DAST quan sát hành vi HTTP của bản deploy cụ thể.

| Câu hỏi | Semgrep/CodeQL hoặc code review | ZAP/MockMvc/API test |
|---|---|---|
| Form xử lý tại URL nào? | Tìm `loginProcessingUrl`, `formLogin`, route, security chain | Gửi request đúng URL/method, quan sát filter/response |
| CSRF có bị tắt không? | Tìm cấu hình `csrf().disable()` và chain áp dụng | Kiểm tra POST có/không token theo session |
| Mật khẩu được xử lý an toàn? | Rà PasswordEncoder/provider/store; kiểm tra plaintext/NoOp | Test đúng/sai mật khẩu, không kiểm được hashing chỉ từ HTTP |
| Success handler có open redirect? | Tìm redirect lấy từ input không kiểm soát | Kiểm tra redirect hợp lệ trên staging, trong scope |
| Login thành công thật không? | Suy flow provider/session, không tự biết trạng thái runtime | Gọi protected whoami bằng cùng session |
| Cookie/session policy có áp dụng? | Tìm server/cookie config, logout handler | Xem Set-Cookie, HTTPS, timeout/logout |
| Viewer có vào được admin? | Xem `requestMatchers`/`hasRole` và method security | Test nhiều identity/role và đường nghiệp vụ |
| Scanner đang anonymous? | Không thể kết luận chỉ từ source | Logged-in indicator và authenticated smoke test |
| Endpoint bị bỏ khỏi scan? | Kiểm tra source root/rules, ZAP không liên quan | Xem URL/method đã crawl, auth state, skipped reasons |

**Không có finding SAST** không đồng nghĩa hệ thống login đúng; **ZAP baseline 0 alerts** không chứng minh login/authorization đã được kiểm tra. Cần đo riêng **scan scope**, **authentication coverage** và **security findings**.

### 10.1. Ví dụ Semgrep rule để rà soát việc tắt CSRF

```yaml
rules:
  - id: spring-review-csrf-disabled
    languages: [java]
    severity: WARNING
    message: "Rà soát việc tắt CSRF trên chain có form/session login"
    pattern: $HTTP.csrf($CSRF -> $CSRF.disable())
```

Đây là **rule minh họa** cần kiểm tra cú pháp và kết quả trên phiên bản Semgrep/ngôn ngữ Java thực tế. Rule tìm pattern cấu hình để **review**, không chứng minh mọi nơi tắt CSRF đều dễ khai thác. Cần xác định chain áp dụng cho browser session, HTTP method và loại credential. Việc false positive cần được ghi bằng bằng chứng, không loại toàn bộ rule.

Các rule/CodeQL query khác có thể tìm:

- `NoOpPasswordEncoder` hoặc so sánh credential không qua cơ chế authentication chuẩn.
- `permitAll` quá rộng quanh login/admin routes.
- Success handler redirect theo URL do client điều khiển.
- Credential/token/session bị ghi log.
- Cấu hình session cookie hoặc logout thiếu các kiểm soát dự kiến.
- Hàm kiểm tra mật khẩu tự viết có logic sai.

Tùy tool, rule cú pháp có thể **không nối được các overload, bean, middleware hoặc framework config**. Điều quan trọng là dùng kết quả như **điểm bắt đầu điều tra**, rồi xác minh runtime.

### 10.2. False positive thường gặp khi đánh giá form login

**SAST báo “missing authentication” ở controller GET `/login`:** Đây là public page có chủ đích; việc cho GET login không cần đăng nhập là hợp lý. Điều cần bảo vệ là POST credential/CSRF, đường protected, rate limit và session.

**SAST báo “CSRF disabled” ở stateless API bearer chain:** Có thể là cấu hình đúng theo threat model nếu chain không nhận cookie/credential tự gửi; cần xem request matcher và cơ chế xác thực, không đóng chỉ dựa tên “API”.

**DAST báo login thành công vì `302`:** Nếu redirect tới `/login?error` hoặc không giữ cookie, đây là sai lầm của kiểm tra success, không phải chứng minh form login.

**DAST báo login thất bại do `403`:** Nếu thiếu CSRF token, đây là lỗi setup test; không kết luận mật khẩu sai.

**DAST báo user không được phép xem admin:** Nếu user test là viewer, đó là hành vi **đúng**, không phải login failure. Dùng endpoint chỉ yêu cầu authenticated để kiểm chứng trạng thái đầu tiên.

### 10.3. False negative và coverage gap

- `@WithMockUser` làm các authorization test xanh nhưng form login thật bị hỏng.
- ZAP chỉ quét trang login công khai vì session expired, nên không thấy lỗi ở protected endpoints.
- CodeQL/Semgrep bỏ qua `SecurityConfiguration` hoặc custom authentication handler trong submodule.
- Scanner không phân tích được Bean/proxy hoặc source của authentication provider.
- Test chỉ dùng một admin account nên không phát hiện broken object-level authorization cho viewer/tenant.

Khi có nguyên nhân thiếu quét/thiếu auth, ghi **coverage gap** trước; sau khi bổ sung scope, mới đánh giá false negative theo đúng nghĩa scanner đã chạy quy tắc mà bỏ sót vấn đề thật.

## 11. Các ca điều tra cụ thể

### Ca A — GET login đúng, POST luôn quay lại login

**Quan sát:** Trang `/login` trả `200`; POST credential hợp lệ lại hiển thị form.

**Các khả năng:** CSRF token thiếu hoặc sai, field name khác cấu hình, credential fixture sai, account disabled, authentication provider không được gắn, loginProcessingUrl không khớp hoặc browser không lưu cookie.

**Cách xác minh:** chốt route/chain, quan sát redirect chain không lộ credential; xác minh GET form/token, POST với cùng session, failure handler và log an toàn phía test. Không kết luận “mật khẩu sai” khi chưa biết request có tới provider hay không.

### Ca B — Login trả `302` nhưng request protected thành anonymous

**Quan sát:** POST tới `/dashboard` hoặc login POST báo redirect, nhưng `/app/whoami` quay lại `/login`.

**Khả năng:** status 302 chỉ là HTTP→HTTPS, redirect login thất bại, cookie mất vì domain/path/SameSite/Secure, sai backend/session store hoặc success handler không thực sự lưu authentication.

**Cách xác minh:** so sánh `Location`, session cookie flags, cookie jar giữa request, build/profile và endpoint whoami. Nếu nhiều backend, xem session affinity/session store theo kiến trúc.

### Ca C — MockMvc PASS, ZAP không đăng nhập được

**Quan sát:** `post("/login").with(csrf())` xanh trong test, nhưng ZAP nhận 403 cho login.

**Khả năng:** ZAP không lấy CSRF token động, gửi sai content type/field name, login URL bị rewrite, token test không đúng, WAF/test account khác, hoặc ZAP không giữ session giữa GET và POST.

**Cách xác minh:** so từng bước request với flow browser hợp lệ, không lộ credential; xem CSRF/session theo cùng cookie và response redirect; dùng script/browser-based auth khi cần.

### Ca D — ZAP “đăng nhập thành công” nhưng chỉ thấy login page

**Quan sát:** ZAP theo redirect đến trang HTML trả 200, dùng `status==200` làm logged-in indicator.

**Lỗi đo lường:** mọi request anonymous tới protected endpoint đều có thể redirect tới login HTML 200 sau khi follow redirect. Chuyển sang chỉ báo trong `/app/whoami` và thực hiện negative control với cookie không hợp lệ.

### Ca E — Form login tốt nhưng người dùng xem dữ liệu tenant khác

**Quan sát:** user Alpha đăng nhập hợp lệ rồi đọc đơn tenant Beta bằng cách thay ID.

**Kết luận:** lỗi có khả năng nằm ở **object authorization**, không phải việc xác thực mật khẩu. Cần kiểm tra Spring Security/route, service policy, repository filter và test nhiều tenant. Chỉ có `authenticated()` không bảo đảm kiểm soát quyền trên từng resource.

### Ca F — Logout chuyển trang nhưng cookie cũ vẫn truy cập được

**Quan sát:** POST logout trả `302` nhưng client cũ có thể dùng session để xem trang bảo vệ.

**Cách kiểm tra:** test có thực sự đi qua logout filter và có CSRF hợp lệ không; session có bị invalidated không; cookie/client có remember-me token hay cơ chế SSO tự đăng nhập lại không; đó là same identity hay session mới. Không kết luận ngay “logout bị lỗi” nếu remember-me/SSO có chủ đích, nhưng vẫn phải bảo đảm chính sách thu hồi phiên/tái xác thực đúng.

## 12. Đưa kiểm chứng login vào CI/CD

Một pipeline tốt có **tách bạch thành công của job**, **đăng nhập được**, **đang giữ đúng phiên** và **kiểm tra bảo mật có ý nghĩa**.

```mermaid
flowchart TD
    A["PR/commit + cấu hình Spring Security"] --> B["Semgrep / CodeQL\nrà soát form, session, CSRF"]
    A --> C["Build + deploy staging cô lập"]
    C --> D["Seed QA users, role/tenant,\nsecret test"]
    D --> E["Smoke GET /login\nfield names + CSRF"]
    E --> F["POST login hợp lệ\nlưu cookie/session"]
    F --> G{"GET /app/whoami\nđúng principal?"}
    G -->|"Không"| H["AUTH_NOT_VERIFIED\nblock DAST coverage"]
    G -->|"Có"| I["Test sai password, logout,\nadmin denied, tenant denied"]
    I --> J["ZAP authenticated scan\ncontext + indicators"]
    B --> K["Triage findings\nvà coverage"]
    J --> K
    K --> L["Quality gate\nreview + regression"]
```

### 12.1. Các trạng thái nên phân biệt

| Trạng thái | Ý nghĩa | Có thể cho là đã kiểm tra login? |
|---|---|---|
| `SCAN_JOB_SUCCESS` | Công cụ/step kết thúc theo config | Không |
| `LOGIN_FORM_REACHABLE` | GET login trả form/CSRF đúng | Chưa |
| `AUTHENTICATION_VERIFIED` | Credential hợp lệ và request protected xác nhận principal | Có, trong đúng build/scope |
| `AUTH_NEGATIVE_TESTS_PASS` | Sai credential/CSRF/anonymous bị từ chối, không có bypass | Có thêm bằng chứng |
| `DAST_AUTH_COVERAGE_VERIFIED` | Scanner duy trì phiên, vào được endpoints protected đã chỉ định | Có cơ sở cho scan đó |
| `INCONCLUSIVE` | Thiếu token, sai phiên, timeout, redirect chưa rõ | Không |
| `NOT_RUN` | Job bị skip hoặc chưa vào được ứng dụng | Không |

Đặc biệt, **không biến `AUTHENTICATION_VERIFIED` thành `AUTHORIZATION_VERIFIED`**: login thành công không đồng nghĩa đúng quyền trên tất cả route/tenant. Kiểm tra phân quyền cần thêm ma trận và test riêng.

### 12.2. Đề xuất phân tầng chạy

| Mốc | Test nên thực hiện | Điều kiện chặn |
|---|---|---|
| Mỗi PR | Semgrep/CodeQL config/rules + MockMvc login dương/âm | Form flow/CSRF/filter test thất bại; SAST scope thiếu |
| Build integration | Spring context, provider, password encoder, session lifecycle | Provider/encoder/config không khớp |
| Deploy preview/staging | Login end-to-end với cookie/HTTPS, endpoint whoami | Sai danh tính, phiên không được lưu |
| DAST trước release | ZAP context/user và logged-in verification; test protected routes | Scanner anonymous hoặc không giữ session |
| Theo lịch | Logout, session timeout, tenant/role isolation, SSO/MFA flow nếu có | Rủi ro đã xác minh theo chính sách |

Không cần tự động gửi hàng trăm lần đăng nhập thất bại. Đặt giới hạn request, dùng số lượng ca âm vừa đủ và tài khoản thử nghiệm không bị ảnh hưởng bởi lockout production.

### 12.3. Mẫu báo cáo test login

```yaml
service: web-portal
buildId: portal-build-427
environment: staging
authType: spring-security-form-login
login:
  pageUrl: /login
  processingUrl: /login
  formMethod: POST
  usernameField: username
  passwordField: password
  csrfRequired: true
testIdentity:
  alias: qa-viewer-alpha
  role: VIEWER
  tenant: Alpha
verification:
  protectedUrl: /app/whoami
  expectedPrincipal: qa-viewer-alpha
  loginSucceeded: true
  protectedRequestSucceeded: true
negativeTests:
  wrongPasswordRejected: true
  anonymousProtectedRequestRejected: true
  logoutRevokedSession: true
scanner:
  name: ZAP
  authenticatedSessionVerified: true
  protectedEndpointsReached: 18
  skippedEndpoints: 2
result: "PASS_WITH_RECORDED_COVERAGE"
evidence: "secure-ci-artifacts/login-check-redacted.json"
```

**Chỉ là dữ liệu minh họa**, không phải kết quả CI đã thực thi. Trong thực tế phải lưu kết quả đọc từ job, có timestamp, phạm vi endpoint, lỗi scanner và lý do skip. Không ghi raw password, cookie, session ID, CSRF token hoặc tên tài khoản thật vào artifact chia sẻ.

### 12.4. Điều kiện dừng và khôi phục

- Nếu login smoke test thất bại: **không tiếp tục scan authenticated như thể login đã thành công**; ghi `AUTH_NOT_VERIFIED` và báo nguyên nhân.
- Nếu account bị khóa hoặc MFA không có test mechanism được phép: dừng ca tương ứng, ghi trạng thái chưa chạy; không bypass biện pháp production.
- Nếu session hết hạn giữa scan: kiểm tra ZAP có thể re-authenticate an toàn; nếu không, đánh dấu những endpoint sau đó là chưa được xác minh.
- Nếu có dấu hiệu test gây side effect không được phê duyệt: dừng active scan, rollback fixture và báo owner.
- Nếu ZAP trả 0 findings nhưng scan chỉ vào `/login`: **fail coverage gate**, không kết luận ứng dụng an toàn.

## 13. Bài tập thực hành

### Bài 1 — Phân biệt GET và POST login

Một cấu hình:

```java
.formLogin(form -> form
    .loginPage("/signin")
    .loginProcessingUrl("/authenticate")
    .usernameParameter("email")
    .passwordParameter("passcode")
    .permitAll()
)
```

**Câu hỏi:** Form cần `action`, `method` và tên input nào? GET `/signin` có tự được Spring Security tạo ra không?

**Gợi ý:** GET `/signin` cần handler/view tương ứng khi dùng custom login page. POST cần tới `/authenticate` và mang field `email`/`passcode` (kèm CSRF nếu áp dụng). Không dùng mặc định `/login`/`username`/`password` khi đã cấu hình tên khác.

### Bài 2 — 302 có chứng minh thành công?

Test gửi POST `/login` và nhận:

```text
HTTP/1.1 302 Found
Location: /login?error
Set-Cookie: JSESSIONID=...; HttpOnly
```

**Câu hỏi:** Có thể kết luận login thành công không?

**Gợi ý:** Không. `Location` dẫn về lỗi; cookie có thể được tạo cho phiên chứa CSRF hoặc session anonymous. Cần kiểm tra protected endpoint với cookie và xác minh principal.

### Bài 3 — ZAP không vào được route bảo vệ

ZAP gửi `GET /app/whoami` nhưng nhận `200` với HTML `<form action="/login">...` do đã follow redirect.

**Câu hỏi:** Nếu logged-in indicator chỉ là `200` thì báo cáo sẽ sai gì? Làm thế nào sửa?

**Gợi ý:** Scanner có thể báo **logged in giả** trong khi thực tế đang anonymous. Chọn indicator từ response protected thật, test positive/negative với cookie hợp lệ và không hợp lệ, kiểm tra ZAP session/CSRF/auth config.

### Bài 4 — Test MockMvc “login” nhưng không gửi password

Team dùng:

```java
@Test
@WithMockUser(username = "qa-viewer-alpha")
void dashboardReturns200() throws Exception {
    mvc.perform(get("/dashboard"))
        .andExpect(status().isOk());
}
```

**Câu hỏi:** Test này chứng minh điều gì và còn thiếu gì?

**Gợi ý:** Nó có thể xác minh request với mock principal được phép xem dashboard. **Không** kiểm thử `POST /login`, password encoder, CSRF, session persistence và error handling. Cần bổ sung test form login thật và protected follow-up request.

### Bài 5 — Đăng nhập thành công nhưng không đúng quyền

User Alpha login thành công, `GET /app/whoami` trả username đúng; sau đó `GET /api/orders/order-beta-201` trả dữ liệu tenant Beta.

**Câu hỏi:** Đây là lỗi login hay authorization? Cần test nào?

**Gợi ý:** Login đã được xác minh, nhưng tài nguyên của Beta bị lộ trái quyền là ứng viên BOLA/IDOR. Cần ma trận owner/tenant, seed dữ liệu giả, test với Alpha/Beta và kiểm tra service/repository authorization. Không kết luận login an toàn nghĩa là hệ thống an toàn.

### Bài 6 — CSRF và cookie

Test POST login không gửi CSRF token và bị `403`; cùng credential chạy trên browser có CSRF token lại đăng nhập được.

**Câu hỏi:** Có nên tắt CSRF để ZAP scan không? Bước sửa đúng là gì?

**Gợi ý:** Không tắt CSRF của web session chỉ vì tool thiếu token. Cấu hình authentication flow để GET login lấy token mới, giữ cookie và POST với token; hoặc dùng script/browser-based auth có kiểm soát.

### Bài 7 — Thiết kế quality gate

Hãy định nghĩa ba phép kiểm độc lập: `valid-login`, `invalid-login` và `protected-resource-after-login`. Bổ sung `logout-revocation`, `viewer-denied-admin` và `ZAP-authenticated-coverage`. Với mỗi phép kiểm, ghi expected response, expected principal/side effect, bằng chứng, điều kiện pass/fail/inconclusive và cách dọn dữ liệu.

## 14. Checklist trước khi đánh dấu đăng nhập đã được kiểm chứng

- [ ] Chốt Spring Boot/Spring Security version, Servlet hay WebFlux, build/commit và profile.
- [ ] Xác định đúng GET login page và POST login processing URL.
- [ ] Form action/method, field username/password và content type khớp bộ lọc.
- [ ] Login page public có chủ đích, không xảy ra vòng lặp redirect.
- [ ] Có CSRF token đúng phiên cho form session-based khi policy yêu cầu.
- [ ] Password được kiểm tra bởi provider và encoder phù hợp; không lưu/log plaintext.
- [ ] Có test login thành công **và** sai password/unknown user.
- [ ] Xác minh principal bằng request mới tới **protected endpoint** dùng cùng session.
- [ ] Không dùng HTTP `302`, `200` hoặc cookie tồn tại làm bằng chứng đơn lẻ về thành công.
- [ ] Phân biệt login success với quyền admin/owner/tenant authorization.
- [ ] Cookie/session áp dụng HTTPS, Secure/HttpOnly/SameSite theo threat model.
- [ ] Có kiểm chứng session fixation protection và logout/timeout theo cấu hình.
- [ ] Không trộn cookie jar/secret giữa các test identities và tenants.
- [ ] Test `@WithMockUser` không bị coi thay thế test POST form login/provider.
- [ ] ZAP có context đúng, authentication method đúng, user riêng và session management phù hợp.
- [ ] Logged-in indicator phân biệt được với logged-out/login page, đã chạy cả positive/negative control.
- [ ] ZAP xử lý anti-CSRF hoặc browser/script flow phù hợp mà không tắt bảo vệ ứng dụng.
- [ ] Scanner thực sự truy cập các protected endpoints được yêu cầu; có báo cáo skipped/coverage.
- [ ] Semgrep/CodeQL quét security config, custom handlers và source cần thiết.
- [ ] CI/CD phân biệt `SCAN_JOB_SUCCESS` với `AUTHENTICATION_VERIFIED` và `DAST_AUTH_COVERAGE_VERIFIED`.
- [ ] Test và log không lộ credential, cookie, session ID, CSRF token hoặc dữ liệu nhạy cảm.
- [ ] Các ca `INCONCLUSIVE`/`NOT_RUN` được ghi riêng; không tự chuyển thành PASS.

**Kết luận:** Cấu hình form login đúng chưa đủ để xác nhận đăng nhập thành công. Phải hiểu **route GET/POST, bộ lọc xác thực, provider, CSRF, cookie/session, success/failure handler** và quan sát được một **request mới tới protected resource** dưới đúng principal. Bước xác minh này đặc biệt quan trọng trong DAST: một scanner như ZAP có thể chạy xanh nhưng thực ra chỉ quét trang login anonymous. Kết hợp kiểm thử form login dương/âm, session lifecycle, SAST rà soát cấu hình và DAST authenticated coverage trong CI/CD giúp phát hiện lỗi thật, giảm cảnh báo sai và tránh tự đánh giá an toàn trên phạm vi không được kiểm tra.

## Tài liệu tham khảo

- [Spring Security Reference — Form Login](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/form.html) — cấu hình login page/processing URL và xử lý form.
- [Spring Security Reference — Servlet Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html) — authentication filters, providers và context.
- [Spring Security Reference — CSRF Protection](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html) — CSRF token và request unsafe methods.
- [Spring Security Reference — Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html) — session persistence, session fixation và timeout.
- [Spring Security Reference — Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html) — MockMvc, authentication và authorization tests.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) và [CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — contexts, form-based authentication, users, sessions, authentication verification và automation.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — kiểm thử authentication/session, thiết kế ca kiểm có bằng chứng.
- [Semgrep Documentation](https://semgrep.dev/docs/) và [CodeQL Documentation](https://codeql.github.com/docs/) — rà soát static code/config và xác minh kết quả.

