# Khai báo bảo mật bằng quy tắc và vai trò thực thi của chuỗi bộ lọc

Trong **Declarative Programming (lập trình khai báo)**, ta mô tả điều kiện truy cập mong muốn, còn framework quyết định cách đánh giá điều kiện đó trong lúc request đi qua ứng dụng. Spring Security hỗ trợ cách tiếp cận này bằng cấu hình các quy tắc như “tài nguyên công khai”, “người dùng đã đăng nhập”, “chỉ ADMIN được truy cập” hoặc “chỉ người có quyền invoice:read mới xem hóa đơn”.

Các quy tắc HTTP được khai báo bằng DSL của `HttpSecurity`. Khi request đến, Spring Security đưa request qua một chuỗi filter. Các filter xử lý bảo mật như nạp SecurityContext, xác thực thông tin đăng nhập, xử lý CSRF, chuyển đổi lỗi bảo mật và cuối cùng đánh giá quyền truy cập. `AuthorizationFilter` dùng các quy tắc đã khai báo để quyết định request có được đi tiếp hay không.

Ví dụ, ứng dụng có thể mô tả chính sách:

- Trang đăng nhập và tài nguyên tĩnh được truy cập công khai.
- Người dùng đã đăng nhập được xem hồ sơ của mình.
- Người có vai trò ANALYST hoặc ADMIN được xem báo cáo.
- Chỉ ADMIN được quản trị hệ thống.
- Những request còn lại bị từ chối.

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Servlet container]
    B --> C[DelegatingFilterProxy]
    C --> D[FilterChainProxy]
    D --> E[Chọn SecurityFilterChain đầu tiên khớp]
    E --> F[Các security filters]
    F --> G[Xác thực và SecurityContext]
    G --> H[ExceptionTranslationFilter]
    H --> I[AuthorizationFilter]
    I -->|Được phép| J[DispatcherServlet / Controller]
    I -->|Phát sinh lỗi bảo mật| H
    H --> K[AuthenticationEntryPoint hoặc AccessDeniedHandler]
~~~

Điểm cần hiểu là **quy tắc khai báo** và **cơ chế thực thi** là hai phần phối hợp với nhau. Cấu hình cho biết ai được làm gì; filter chain đưa request qua các bước bảo mật và áp dụng chính sách đó ở đúng thời điểm.

## 1. Spring Security nằm ở đâu trong luồng request?

Phạm vi bài này là Servlet stack. Nếu ứng dụng dùng Spring WebFlux, mô hình tương ứng là SecurityWebFilterChain, WebFilter và cấu hình qua ServerHttpSecurity; không dùng bean SecurityFilterChain của Servlet stack cho reactive application.

Trong ứng dụng Spring MVC chạy trên Servlet stack, Spring Security tích hợp vào servlet filter chain. Servlet container gọi `DelegatingFilterProxy`, proxy này chuyển tiếp tới bean Spring có tên `springSecurityFilterChain`. Bean đó thường là `FilterChainProxy`.

`FilterChainProxy` quản lý một hoặc nhiều `SecurityFilterChain`. Mỗi chain gồm:

- Một `RequestMatcher` quyết định request nào thuộc chain.
- Danh sách filter bảo mật cần chạy cho request đó.

Một luồng điển hình:

1. Client gửi HTTP request đến servlet container.
2. Servlet container gọi `DelegatingFilterProxy`.
3. Proxy chuyển request vào `FilterChainProxy`.
4. `FilterChainProxy` tìm `SecurityFilterChain` đầu tiên có matcher phù hợp.
5. Các filter trong chain được chạy theo thứ tự framework đã sắp xếp.
6. Filter xác thực có thể tạo `Authentication` và đặt nó vào `SecurityContext`.
7. `AuthorizationFilter` đánh giá quy tắc truy cập cho request.
8. Nếu được phép, request tiếp tục đến `DispatcherServlet` và controller; nếu không, Spring Security xử lý lỗi bảo mật.

### Vai trò của các thành phần

| Thành phần | Vai trò |
|---|---|
| `DelegatingFilterProxy` | Cầu nối từ servlet container sang filter bean trong Spring ApplicationContext |
| `FilterChainProxy` | Điều phối các security filter chain và chọn chain phù hợp |
| `SecurityFilterChain` | Mô tả matcher và các filter áp dụng cho một nhóm request |
| `SecurityContextHolder` | Cung cấp SecurityContext hiện tại cho code đang xử lý |
| `Authentication` | Đại diện danh tính đã xác thực hoặc thông tin xác thực đang được xử lý, kèm authorities |
| `AuthorizationFilter` | Đánh giá quyền truy cập HTTP theo quy tắc đã cấu hình |
| `AuthorizationManager` | Đưa ra quyết định cho phép hoặc từ chối theo ngữ cảnh được cung cấp |

`FilterChainProxy` còn áp dụng các cơ chế hạ tầng như HTTP firewall và dọn SecurityContext sau request. Vì thế, không nên tự tạo một filter chain song song rồi cho rằng nó có cùng hành vi bảo mật như chain do Spring Security quản lý.

## 2. SecurityFilterChain: chọn bộ filter cho request

Ứng dụng hiện đại thường khai báo một hoặc nhiều bean `SecurityFilterChain`. Cấu hình bằng bean giúp chính sách rõ ràng, dễ kiểm thử và không phụ thuộc vào adapter cấu hình cũ.

Ví dụ cơ bản:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfig {

    @Bean
    SecurityFilterChain applicationSecurity(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/login", "/assets/**", "/health")
                    .permitAll()
                .requestMatchers("/admin/**")
                    .hasRole("ADMIN")
                .requestMatchers(HttpMethod.GET, "/reports/**")
                    .hasAnyRole("ANALYST", "ADMIN")
                .requestMatchers(HttpMethod.POST, "/reports/**")
                    .hasRole("ADMIN")
                .requestMatchers("/profile/**")
                    .authenticated()
                .anyRequest()
                    .denyAll()
            )
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
~~~

Đoạn cấu hình mô tả quyền theo URL và HTTP method. Framework tạo các filter cần thiết để thực thi chính sách, ví dụ filter xử lý form login, lưu SecurityContext và filter phân quyền request. Ví dụ giả định ứng dụng đã cấu hình nguồn người dùng và password encoder phù hợp.

### `securityMatcher` và `requestMatchers` khác nhau

Hai API có tên gần giống nhau nhưng có phạm vi khác nhau:

- `securityMatcher(...)` xác định **request nào thuộc SecurityFilterChain này**.
- `requestMatchers(...)` bên trong `authorizeHttpRequests` xác định **quy tắc authorization nào áp dụng cho request đã vào chain**.

Ví dụ:

~~~java
http
    .securityMatcher("/api/**")
    .authorizeHttpRequests(authorize -> authorize
        .requestMatchers(HttpMethod.GET, "/api/public/**").permitAll()
        .requestMatchers("/api/admin/**").hasRole("ADMIN")
        .anyRequest().authenticated()
    );
~~~

Chain này chỉ được chọn cho request khớp `/api/**`. Khi đã vào chain, các matcher trong `authorizeHttpRequests` tiếp tục quyết định quyền của request.

Nếu không có `SecurityFilterChain` nào khớp request, `FilterChainProxy` không áp dụng một chain bảo mật khác thay thế. Vì vậy, khi dùng nhiều chain, cần có một chain dự phòng bao phủ các request còn lại, trừ khi việc bỏ qua Spring Security cho một vùng đã được chủ đích thiết kế và đánh giá.

## 3. Quy tắc authorization được đánh giá theo thứ tự

Trong một chain, các quy tắc `requestMatchers` được kiểm tra theo thứ tự khai báo. Quy tắc đầu tiên khớp request sẽ được dùng. Các quy tắc sau không tiếp tục được xét cho request đó.

Ví dụ:

~~~java
.authorizeHttpRequests(authorize -> authorize
    .requestMatchers(HttpMethod.POST, "/reports/**")
        .hasRole("ADMIN")
    .requestMatchers("/reports/**")
        .hasAnyRole("ANALYST", "ADMIN")
    .anyRequest().denyAll()
)
~~~

POST được kiểm tra trước và chỉ ADMIN được tạo báo cáo; rule rộng hơn sau đó cho phép ANALYST hoặc ADMIN truy cập các request báo cáo còn lại. Nếu đặt `/reports/**` với quyền rộng lên trước, request POST của ANALYST có thể khớp rule đó và không bao giờ đến rule POST chặt hơn.

`anyRequest()` thường nên nằm cuối để thể hiện chính sách cho mọi request chưa được xử lý. `denyAll()` tạo mặc định từ chối; `authenticated()` tạo mặc định yêu cầu đăng nhập. Chọn default nào phụ thuộc thiết kế ứng dụng, nhưng cần có chủ đích rõ ràng.

### Một số quyết định truy cập thường dùng

| Cấu hình | Ý nghĩa |
|---|---|
| `permitAll()` | Cho phép request mà không yêu cầu người dùng đã đăng nhập |
| `denyAll()` | Từ chối request |
| `authenticated()` | Yêu cầu danh tính đã xác thực |
| `hasRole("ADMIN")` | Yêu cầu role ADMIN theo quy ước role prefix |
| `hasAnyRole("ADMIN", "AUDITOR")` | Yêu cầu ít nhất một trong các role |
| `hasAuthority("invoice:read")` | Yêu cầu authority có tên chính xác |
| `hasAnyAuthority("invoice:read", "invoice:export")` | Yêu cầu một trong các authority chính xác |

`permitAll()` chỉ thay đổi quyết định authorization. Request vẫn có thể đi qua các filter khác như security headers, CORS, CSRF hoặc filter ghi nhận request. Nó không có nghĩa bỏ qua toàn bộ Spring Security.

## 4. Role và authority: phân biệt tên vai trò với quyền cụ thể

Trong Spring Security, danh tính đang được xử lý được biểu diễn bằng `Authentication`. Khi xác thực thành công, đối tượng này thường chứa principal và tập `GrantedAuthority`. Authorization manager kiểm tra các authority đó để quyết định có cho phép thao tác hay không.

**Authority** là quyền có tên cụ thể, ví dụ:

- `invoice:read`
- `invoice:approve`
- `report:export`
- `ROLE_ADMIN`

**Role** là một quy ước đặt tên authority để mô tả vai trò rộng hơn, thường đại diện cho một nhóm quyền. Trong cấu hình mặc định, `hasRole("ADMIN")` kiểm tra authority `ROLE_ADMIN`. Prefix mặc định là `ROLE_`.

Prefix này là quy ước mặc định, có thể được tùy chỉnh trong cấu hình Spring Security. Khi ứng dụng thay đổi role prefix, cần bảo đảm cách tạo GrantedAuthority và các helper hasRole dùng cùng một quy ước.

| Cách khai báo | Authority được kiểm tra |
|---|---|
| `hasRole("ADMIN")` | `ROLE_ADMIN` |
| `hasAnyRole("ADMIN", "AUDITOR")` | `ROLE_ADMIN` hoặc `ROLE_AUDITOR` |
| `hasAuthority("invoice:read")` | `invoice:read` |
| `hasAuthority("ROLE_ADMIN")` | `ROLE_ADMIN` |

Khi dùng `hasRole`, truyền tên role không có prefix. `hasRole("ROLE_ADMIN")` thường là sai vì helper tự thêm prefix role. Nếu muốn kiểm tra chuỗi authority chính xác, dùng `hasAuthority("ROLE_ADMIN")`.

### Gán role và authority cho người dùng

Với builder của Spring Security:

~~~java
UserDetails analyst = User.withUsername("mai")
    .password(passwordEncoder.encode("example-password"))
    .roles("ANALYST")
    .build();

UserDetails billingUser = User.withUsername("linh")
    .password(passwordEncoder.encode("example-password"))
    .authorities("invoice:read", "invoice:approve")
    .build();
~~~

`roles("ANALYST")` tạo authority `ROLE_ANALYST`. `authorities(...)` nhận các authority nguyên dạng và không tự thêm prefix. Mật khẩu trong ví dụ chỉ minh họa; ứng dụng thực tế cần lấy credential từ nguồn được quản lý an toàn và dùng password encoder thích hợp.

### Khi nào nên dùng role, khi nào dùng authority?

- Dùng role cho nhóm người dùng hoặc trách nhiệm rộng như ADMIN, SUPPORT, ANALYST.
- Dùng authority cho quyền thao tác cụ thể như invoice:read hoặc invoice:approve.
- Có thể gán nhiều authority cho một role ở tầng quản lý danh tính.
- Không nên dùng một role quá rộng để đại diện cho mọi quyền trong ứng dụng lớn.

Một role có thể bao gồm nhiều authority. Ví dụ ADMIN có thể được cấp invoice:read, invoice:approve và report:export. Cách ánh xạ này nên được quản lý tập trung trong nguồn danh tính hoặc policy layer, tránh rải logic gán quyền ở nhiều controller.

### Role hierarchy

Nếu nghiệp vụ có phân cấp vai trò, Spring Security hỗ trợ RoleHierarchy để diễn đạt quan hệ bao hàm. Ví dụ, ADMIN bao gồm quyền của EDITOR, EDITOR bao gồm quyền của VIEWER. Khi cấu hình hierarchy đúng với authorization manager đang dùng, người có role cao hơn có thể thỏa các kiểm tra role thấp hơn.

Hierarchy chỉ nên mô tả quan hệ quyền có chủ đích. Không nên tạo chu trình hoặc kế thừa quyền quá rộng, vì điều đó làm khó giải thích vì sao một người được phép truy cập tài nguyên.

## 5. Authentication và Authorization là hai bước khác nhau

**Authentication (xác thực)** trả lời câu hỏi “request đang đại diện cho ai?”. **Authorization (phân quyền)** trả lời câu hỏi “danh tính đó có được phép thực hiện hành động này không?”.

| Giai đoạn | Ví dụ | Kết quả |
|---|---|---|
| Authentication | Kiểm tra username/password, bearer token hoặc session | Tạo Authentication đã xác thực |
| Authority mapping | Nạp role và quyền từ nguồn danh tính | Authentication có GrantedAuthority |
| Authorization | Đánh giá hasRole/hasAuthority/permitAll | Cho phép hoặc từ chối request |

Một người dùng có thể đăng nhập thành công nhưng vẫn không được vào /admin. Ngược lại, một URL permitAll() có thể cho phép request không có người dùng đăng nhập.

### SecurityContextHolder

Sau khi xác thực thành công, filter xác thực đặt Authentication vào SecurityContext, rồi context được truy cập qua SecurityContextHolder. Code nghiệp vụ hoặc method security có thể đọc danh tính hiện tại qua cơ chế này.

~~~java
Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();

String username = authentication.getName();
Collection<? extends GrantedAuthority> authorities =
    authentication.getAuthorities();
~~~

Trong cấu hình servlet thông thường, Spring Security quản lý vòng đời context cho request và dọn context sau khi xử lý để tránh rò rỉ danh tính giữa các request. Khi làm việc bất đồng bộ hoặc chuyển thread, cần dùng cơ chế tích hợp để truyền SecurityContext đúng cách; không nên tự giữ Authentication trong biến static hoặc ThreadLocal riêng.

### Các filter xác thực thường gặp

Tùy cơ chế đăng nhập, chain có thể chứa những filter khác nhau:

- Form login sử dụng filter xử lý thông tin đăng nhập gửi từ form.
- HTTP Basic sử dụng filter đọc header Authorization dạng Basic.
- Resource Server dùng filter xử lý bearer token, chẳng hạn JWT.
- Xác thực bằng session dựa vào SecurityContext được lưu và khôi phục theo chính sách session.

Không phải ứng dụng nào cũng có tất cả các filter này. Việc bật formLogin, httpBasic hay oauth2ResourceServer sẽ ảnh hưởng những filter nào được cấu hình trong chain.

## 6. Nhiều SecurityFilterChain và thứ tự chọn chain

Ứng dụng có thể tách chính sách cho API và giao diện web. Ví dụ, API dùng bearer token, còn web dùng session và form login. Khi đó có thể khai báo nhiều bean SecurityFilterChain với thứ tự rõ ràng:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Bean
@Order(1)
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/**")
        // Chỉ bỏ qua CSRF nếu API chỉ nhận bearer token qua Authorization header,
        // không dùng cookie/session làm credential tự động gửi bởi browser.
        .csrf(csrf -> csrf.ignoringRequestMatchers("/api/**"))
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
        )
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers(HttpMethod.GET, "/api/public/**").permitAll()
            .requestMatchers("/api/admin/**").hasRole("ADMIN")
            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(resourceServer ->
            resourceServer.jwt(Customizer.withDefaults())
        )
        .build();
}

@Bean
@Order(2)
SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers("/assets/**", "/login").permitAll()
            .requestMatchers("/admin/**").hasRole("ADMIN")
            .anyRequest().authenticated()
        )
        .formLogin(Customizer.withDefaults())
        .build();
}
~~~

Trong ví dụ:

- Chain API có thứ tự ưu tiên cao hơn và chỉ khớp /api/**.
- Chain web là chain dự phòng cho các request còn lại.
- API dùng cơ chế resource server để xác thực bearer token; việc kiểm tra chữ ký, issuer, audience và mapping authority phải được cấu hình phù hợp với hệ thống phát hành token.
- Giao diện web dùng form login và cơ chế session mặc định.

Đây là hai mô hình xác thực khác nhau. Không nên cho rằng chỉ cần đặt SessionCreationPolicy.STATELESS là ứng dụng đã tự xác thực JWT; cần cấu hình resource server hoặc bộ xác thực token phù hợp.

Trong ví dụ, CSRF được bỏ qua cho /api/** với giả định API chỉ nhận bearer token qua Authorization header và không dùng cookie/session làm credential. Nếu API dùng cookie hoặc session, cần giữ CSRF protection và thiết kế cách client gửi token CSRF tương ứng. Không sao chép cấu hình bỏ qua CSRF nếu giả định về credential không đúng với hệ thống của bạn.

### Chỉ một chain được chọn cho một request

`FilterChainProxy` duyệt các chain theo thứ tự và chọn chain đầu tiên khớp. Nó không chạy lần lượt mọi chain có matcher khớp request. Vì vậy:

1. Đặt chain hẹp/chuyên biệt trước chain rộng.
2. Đặt `@Order` rõ ràng khi có nhiều chain.
3. Có chain dự phòng nếu mọi request còn lại cũng cần bảo vệ.
4. Kiểm tra request thực tế có khớp chain mong muốn hay không, đặc biệt khi ứng dụng có context path, servlet path hoặc reverse proxy.

Nếu chain đầu tiên dùng matcher quá rộng, chain chuyên biệt phía sau sẽ không bao giờ được chọn cho các request đã bị chain đầu bắt.

### Ví dụ lỗi do matcher quá rộng

Giả sử chain đầu có `securityMatcher("/**")`, chain thứ hai có `securityMatcher("/api/**")`. Chain đầu sẽ nhận mọi request trước; chain API không được chọn. Cách sửa là thu hẹp matcher chain đầu hoặc đổi thứ tự và thiết kế fallback hợp lý.

## 7. Filter chain thực thi authorization như thế nào?

Spring Security sắp xếp filter theo các vị trí được framework định nghĩa. Ứng dụng không nên suy ra thứ tự chỉ từ thứ tự gọi các DSL method trong cấu hình.

Một số filter và trách nhiệm thường gặp:

| Filter hoặc nhóm filter | Trách nhiệm |
|---|---|
| Security context filter | Nạp hoặc khởi tạo SecurityContext cho request |
| Header writer filter | Thêm các HTTP security headers |
| CORS filter/processing | Xử lý chính sách cross-origin khi được cấu hình |
| CSRF filter | Kiểm tra CSRF token cho request cần bảo vệ |
| Authentication filters | Xác thực form, Basic, bearer token hoặc cơ chế khác |
| Anonymous authentication filter | Cung cấp Authentication ẩn danh khi chưa có danh tính |
| Exception translation filter | Chuyển exception bảo mật thành phản hồi phù hợp |
| Authorization filter | Đánh giá quyền truy cập HTTP |

Đây là danh sách khái niệm; filter thực tế và thứ tự cụ thể thay đổi theo phiên bản, tính năng và cấu hình. Một ứng dụng bật form login sẽ có các filter khác ứng dụng chỉ dùng resource server.

### AuthorizationFilter và AuthorizationManager

Trong cấu hình HTTP hiện đại, `AuthorizationFilter` gọi một `AuthorizationManager` để quyết định quyền truy cập. Với DSL `authorizeHttpRequests`, Spring xây dựng các manager từ matcher và quy tắc như `permitAll`, `hasRole`, `hasAuthority` hoặc `authenticated`.

Về khái niệm, quá trình diễn ra như sau:

1. Matcher xác định quy tắc đầu tiên áp dụng cho request.
2. Manager nhận thông tin request và Authentication hiện tại.
3. Manager trả quyết định grant hoặc deny.
4. Nếu deny, exception bảo mật được đưa lên filter xử lý.

Việc authorization chạy trong filter chain có nghĩa controller không cần tự kiểm tra role ở đầu mọi method. Tuy vậy, các quy tắc theo tài nguyên cụ thể như “chủ sở hữu hóa đơn mới được xem hóa đơn đó” có thể cần thêm kiểm tra ở service hoặc method security.

### AuthenticationEntryPoint và AccessDeniedHandler

Hai thành phần này xử lý hai tình huống khác nhau:

- **AuthenticationEntryPoint:** được dùng khi request cần xác thực nhưng không có danh tính hợp lệ; ví dụ chuyển hướng đến trang login hoặc trả HTTP 401 theo cơ chế đã cấu hình.
- **AccessDeniedHandler:** xử lý trường hợp đã có danh tính nhưng không đủ quyền; thường trả HTTP 403.

Ứng dụng REST thường tùy chỉnh cách trả lỗi thành JSON nhất quán. Cần tránh đưa chi tiết nội bộ, stack trace hoặc thông tin nhạy cảm vào phản hồi.

### Thứ tự filter và exception translation

Trong cấu hình servlet phổ biến, `ExceptionTranslationFilter` nằm trước `AuthorizationFilter` để bắt các exception bảo mật phát sinh ở phía sau và chuyển chúng thành entry point hoặc access denied response. Vì filter có thể được thêm, bỏ hoặc sắp xếp theo tính năng, hãy dựa vào cấu hình thực tế khi debug thay vì ghi nhớ một danh sách cố định cho mọi ứng dụng.

## 8. Thêm filter tùy chỉnh đúng vị trí

Một số ứng dụng cần filter riêng, ví dụ ghi nhận correlation ID, kiểm tra một header nội bộ hoặc tích hợp cơ chế xác thực đặc thù. Spring Security cung cấp các phương thức như `addFilterBefore`, `addFilterAfter` và `addFilterAt` để đặt filter trong security chain tương đối với một filter đã biết.

Ví dụ về filter chỉ ghi nhận một header:

~~~java
public class ClientContextFilter extends OncePerRequestFilter {

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain)
            throws ServletException, IOException {

        String clientId = request.getHeader("X-Client-Id");
        if (clientId != null && !clientId.isBlank()) {
            request.setAttribute("clientId", clientId);
        }

        filterChain.doFilter(request, response);
    }
}
~~~

Đăng ký trong chain:

~~~java
http.addFilterBefore(
    new ClientContextFilter(),
    AuthorizationFilter.class
);
~~~

Ví dụ này minh họa vị trí tương đối; filter thật cần có import, dependency và xử lý lỗi phù hợp. Nếu filter xác thực, phải chọn vị trí sau/before đúng với các filter xác thực liên quan, đồng thời tạo Authentication và SecurityContext theo contract của Spring Security. Không nên tự thêm filter xác thực chỉ để đọc header nếu resource server hoặc cơ chế authentication có sẵn đã đáp ứng yêu cầu.

### Tránh đăng ký cùng filter hai lần

Một filter có thể vô tình được đăng ký vừa như servlet container filter vừa như filter trong `SecurityFilterChain`. Khi đó nó có thể chạy hai lần trong một request, tạo log trùng, thay đổi response lặp hoặc xác thực không nhất quán.

Nếu filter là Spring bean được servlet container tự đăng ký, cần kiểm soát registration bằng cấu hình phù hợp, chẳng hạn `FilterRegistrationBean` đặt `enabled=false` khi filter chỉ nên chạy trong security chain. Cách cụ thể phụ thuộc cách ứng dụng khai báo bean.

### Khi nào không nên tự viết filter?

- Khi `authorizeHttpRequests` đã diễn đạt được quy tắc URL/role.
- Khi Spring Security đã có authentication filter cho cơ chế đang dùng.
- Khi logic chỉ thuộc một nghiệp vụ cụ thể; khi đó service hoặc method security thường dễ kiểm soát hơn.
- Khi filter cần truy vấn nhiều dữ liệu nghiệp vụ để quyết định quyền; cân nhắc AuthorizationManager hoặc service policy để giữ ranh giới rõ ràng.

Filter chạy trên nhiều request và thường nằm trước controller. Đặt logic nghiệp vụ nặng hoặc side effect vào filter sẽ làm luồng xử lý khó dự đoán và khó kiểm thử.

## 9. Bảo vệ method bằng Method Security

Quy tắc URL bảo vệ điểm vào HTTP. Nhưng một service có thể được gọi từ nhiều nơi: controller, scheduler, message listener hoặc một service khác. Nếu chỉ bảo vệ URL, lời gọi nội bộ không đi qua endpoint đó có thể không được kiểm tra cùng chính sách.

Spring Security cung cấp method security để khai báo điều kiện truy cập ngay trên method:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class InvoiceService {

    @PreAuthorize("hasAuthority('invoice:approve')")
    public void approveInvoice(Long invoiceId) {
        // Thực hiện quy trình nghiệp vụ sau khi được phép.
    }

    @PreAuthorize("hasRole('ADMIN')")
    public void reversePayment(Long paymentId) {
        // Thao tác nhạy cảm chỉ dành cho ADMIN.
    }
}
~~~

Bật method security bằng cấu hình:

~~~java
@Configuration
@EnableMethodSecurity
public class MethodSecurityConfig {
}
~~~

`@PreAuthorize` dùng biểu thức để quyết định trước khi method được thực thi. Có thể kiểm tra role, authority, tham số hoặc bean policy đã được đưa vào context. Ví dụ:

~~~java
@PreAuthorize("#ownerId == authentication.name or hasRole('ADMIN')")
public AccountDetails viewAccount(String ownerId) {
    // ...
}
~~~

Biểu thức trên minh họa quy tắc chủ sở hữu hoặc ADMIN. Trong hệ thống thật, cần xác định danh tính và owner ID cùng kiểu dữ liệu một cách nhất quán; với policy phức tạp, nên chuyển logic sang bean authorization chuyên trách để dễ kiểm thử.

Để Spring đọc được tên tham số như `ownerId`, ứng dụng nên biên dịch với metadata tên tham số (ví dụ tùy chọn `-parameters`) hoặc dùng cơ chế tham chiếu tham số được hỗ trợ như `#p0`. Nếu tên tham số không được giữ lại, biểu thức có thể không phân giải được như mong đợi.

### URL security và method security bổ sung nhau

| Lớp bảo vệ | Câu hỏi phù hợp |
|---|---|
| HTTP request authorization | Người có role nào được gọi endpoint này? |
| Method security | Ai được gọi thao tác service này? |
| Domain/service policy | Người gọi có quyền trên tài nguyên cụ thể và trạng thái hiện tại không? |
| Database constraint | Dữ liệu cuối cùng có giữ được invariant bền vững không? |

Một endpoint /invoices/{id} có thể chỉ yêu cầu người dùng đã đăng nhập ở lớp URL. Method service tiếp tục kiểm tra người dùng có quyền xem invoice cụ thể hay không. Cách chia này giúp không phải mã hóa mọi quy tắc theo tài nguyên vào matcher URL.

### @PostAuthorize và giới hạn của kiểm tra sau

`@PostAuthorize` đánh giá biểu thức sau khi method trả kết quả. Nó có thể hữu ích khi quyết định phụ thuộc object trả về, ví dụ kiểm tra owner ID của đối tượng vừa đọc. Tuy nhiên, method đã chạy trước khi kiểm tra; không dùng nó để bảo vệ side effect như chuyển tiền, cập nhật hoặc xóa dữ liệu.

### Self-invocation và proxy

Method security dựa trên cơ chế interceptor/proxy trong cấu hình Spring thông thường. Nếu một method trong bean gọi trực tiếp method khác của chính instance đó (this.otherMethod()), lời gọi nội bộ có thể không đi qua proxy và annotation bảo vệ ở method được gọi không được kích hoạt.

Để tránh lỗ hổng này:

- Gọi method được bảo vệ qua Spring bean/proxy phù hợp.
- Tách thao tác có policy riêng sang service khác khi hợp lý.
- Không giả định annotation có hiệu lực chỉ vì nó xuất hiện trên method.
- Viết integration test gọi qua đúng đường đi thực tế.

## 10. CSRF, CORS và session: các filter liên quan đến chính sách truy cập

Authorization không phải filter duy nhất trong chain. Một request được `permitAll()` vẫn có thể bị từ chối bởi CSRF filter hoặc các kiểm tra khác. Cần hiểu các cơ chế này riêng biệt.

### CSRF

Cross-Site Request Forgery khai thác việc trình duyệt tự động gửi credential, chẳng hạn cookie session, khi người dùng truy cập một trang độc hại. Spring Security bật CSRF protection cho các cấu hình web thông thường và kiểm tra token đối với các request cần bảo vệ.

Một số điểm cần nhớ:

- `permitAll()` không tắt CSRF.
- Form POST dùng session cookie vẫn cần CSRF token theo cấu hình.
- Một API dùng bearer token trong Authorization header do client chủ động gắn có mô hình rủi ro khác cookie tự động gửi.
- Không tắt CSRF chỉ vì endpoint được gọi là REST hoặc JSON.

Nếu ứng dụng có xác thực bằng cookie/session, giữ CSRF protection và đưa token đến client theo cách được hỗ trợ. Nếu thiết kế API stateless dùng bearer token, đánh giá credential có được trình duyệt tự động gửi hay không trước khi thay đổi CSRF policy.

### CORS

Cross-Origin Resource Sharing quyết định browser origin nào được phép gọi tài nguyên từ origin khác, với method và header nào. CORS không phải cơ chế authentication hay authorization. Một origin được phép qua CORS vẫn phải vượt qua Spring Security authorization.

CORS cần được xử lý trước các bước authentication/authorization có thể từ chối request, vì preflight OPTIONS thường không mang cookie hoặc credential của request thực. Khi bật CORS integration của Spring Security, framework sắp xếp xử lý CORS phù hợp trong chain.

Ví dụ cấu hình CORS cho một API:

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration configuration = new CorsConfiguration();
    configuration.setAllowedOrigins(List.of("https://app.example.com"));
    configuration.setAllowedMethods(
        List.of("GET", "POST", "PUT", "DELETE")
    );
    configuration.setAllowedHeaders(
        List.of("Authorization", "Content-Type")
    );

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", configuration);
    return source;
}
~~~

Kích hoạt CORS integration trong chain:

~~~java
http.cors(Customizer.withDefaults());
~~~

Chỉ cho phép các origin, method và header thực sự cần thiết. Nếu dùng credentials/cookie, phải thiết kế allowCredentials và danh sách origin cụ thể; không thể kết hợp credentialed CORS với wildcard origin theo cách tùy tiện.

Preflight OPTIONS cần được xử lý đúng bởi CORS configuration. Không nên mở mọi OPTIONS bằng `permitAll()` như một cách thay thế cho cấu hình CORS.

### Session và stateless

Với ứng dụng web dùng session, Spring Security có thể lưu SecurityContext giữa các request theo chính sách session. Với API bearer token, nhiều hệ thống chọn `SessionCreationPolicy.STATELESS` để không dựa vào session HTTP cho SecurityContext.

Stateless không tự tạo ra authentication. Ứng dụng vẫn cần filter hoặc resource server xác thực token, kiểm tra tính hợp lệ và ánh xạ authority. Cũng cần xem xét CSRF theo cách credential được gửi, chứ không chỉ dựa vào tên session policy.

## 11. Kiểm thử quy tắc và filter chain

Một cấu hình bảo mật cần được kiểm thử như một hợp đồng. Không chỉ kiểm tra rằng người dùng hợp lệ được phép truy cập; cần kiểm tra cả người dùng không đủ quyền, request ẩn danh, method HTTP khác nhau và request không khớp matcher chuyên biệt.

Spring Security Test cung cấp hỗ trợ cho MockMvc, `@WithMockUser`, `user()`, `jwt()` và `csrf()`. Ví dụ:

~~~java
@Test
void adminCanOpenAdminPage() throws Exception {
    mockMvc.perform(get("/admin")
            .with(user("mai").roles("ADMIN")))
        .andExpect(status().isOk());
}

@Test
void analystCannotOpenAdminPage() throws Exception {
    mockMvc.perform(get("/admin")
            .with(user("mai").roles("ANALYST")))
        .andExpect(status().isForbidden());
}

@Test
void analystCanReadReportsButCannotCreateThem() throws Exception {
    mockMvc.perform(get("/reports")
            .with(user("mai").roles("ANALYST")))
        .andExpect(status().isOk());

    mockMvc.perform(post("/reports")
            .with(user("mai").roles("ANALYST"))
            .with(csrf()))
        .andExpect(status().isForbidden());
}

@Test
void adminCanCreateReportsWithCsrfToken() throws Exception {
    mockMvc.perform(post("/reports")
            .with(user("mai").roles("ADMIN"))
            .with(csrf()))
        .andExpect(status().isOk());
}
~~~

Đây là ví dụ minh họa; cần import static và cấu hình MockMvc phù hợp với ứng dụng. `roles("ADMIN")` tự tạo authority `ROLE_ADMIN`, trong khi `authorities("invoice:approve")` gắn authority nguyên dạng.

### Ma trận test nên có

| Request | Danh tính | Kết quả mong đợi |
|---|---|---|
| GET /assets/app.css | Anonymous | Cho phép |
| GET /profile | Anonymous | Yêu cầu xác thực |
| GET /reports | ANALYST | Cho phép |
| POST /reports | ANALYST | Từ chối |
| POST /reports | ADMIN | Cho phép nếu CSRF hợp lệ |
| GET /admin | ANALYST | Từ chối |
| GET /admin | ADMIN | Cho phép |
| Request không có rule cụ thể | Bất kỳ | Theo anyRequest đã cấu hình |

Nếu ứng dụng bật CSRF, test POST/PUT/PATCH/DELETE qua MockMvc thường cần `.with(csrf())` để mô phỏng token hợp lệ. Một test không có CSRF token có thể nhận 403 trước khi authorization rule được đánh giá; khi đọc kết quả cần biết filter nào đã từ chối request.

### Test nhiều SecurityFilterChain

Với nhiều chain, cần xác nhận:

- Request /api/** đi vào chain API.
- Request web đi vào chain web dự phòng.
- Chain hẹp được chọn trước chain rộng.
- Request không khớp chain nào không vô tình đi qua vùng thiếu bảo vệ.
- Cấu hình authentication của từng chain đúng với cơ chế credential của nó.

Mock user giúp kiểm tra authorization nhưng không kiểm tra đầy đủ quá trình xác thực token thật. Với resource server, nên có integration test cho JWT hợp lệ, chữ ký sai, issuer/audience không hợp lệ, token hết hạn và mapping claim thành authority.

### Test method security

Gọi service bean qua Spring context để xác nhận method interceptor thực sự hoạt động:

- Người có invoice:approve gọi được method approve.
- Người chỉ có invoice:read bị từ chối.
- Anonymous bị từ chối.
- Lời gọi nội bộ/self-invocation được đánh giá đúng theo kiến trúc thực tế.

Unit test gọi trực tiếp một object tự tạo bằng new sẽ không đi qua Spring proxy, nên không chứng minh method security đã được bật.

## 12. Quan sát và gỡ lỗi

Khi request nhận 401 hoặc 403 ngoài dự kiến, cần xác định request đã vào chain nào và filter nào đưa ra quyết định.

Có thể bật log chi tiết tạm thời:

~~~yaml
logging:
  level:
    org.springframework.security: DEBUG
~~~

Trong môi trường phát triển, log có thể giúp thấy chain được chọn, filter được chạy và quyết định authorization. Chỉ bật TRACE khi thật sự cần; tránh để log nhạy cảm tồn tại ở production và không ghi token, mật khẩu hoặc dữ liệu cá nhân vào log.

Một quy trình kiểm tra thực tế:

1. Xác nhận URL, HTTP method, context path và servlet path của request.
2. Xác nhận chain nào được chọn bởi FilterChainProxy.
3. Kiểm tra request có khớp rule đầu tiên nào trong authorizeHttpRequests.
4. Kiểm tra Authentication hiện tại có phải anonymous không.
5. Xem danh sách GrantedAuthority và role prefix.
6. Xác định 401/403 đến từ authentication, authorization hay CSRF.
7. Nếu URL đã được phép nhưng service từ chối, kiểm tra method security và domain policy.

### Phân biệt 401 và 403

- **401 Unauthorized:** request cần xác thực nhưng chưa có danh tính hợp lệ hoặc credential không được chấp nhận. Với HTTP authentication, phản hồi thường đi kèm cơ chế challenge phù hợp.
- **403 Forbidden:** danh tính đã được xác thực nhưng không đủ quyền, hoặc một filter khác như CSRF từ chối request.

Tên trạng thái HTTP đôi khi gây nhầm lẫn: 401 nói về thiếu/xác thực không thành công; 403 nói về quyền hoặc chính sách từ chối. Tuy nhiên, 403 không luôn chứng minh AuthorizationFilter là nơi từ chối; hãy kiểm tra log và filter path.

### Những câu hỏi khi một rule không chạy

- Chain có matcher quá rộng ở phía trước không?
- securityMatcher có khớp path mà ứng dụng thực sự nhận không?
- requestMatchers rộng hơn có đứng trước rule cụ thể không?
- Rule có kiểm tra đúng HTTP method không?
- Role được cấp là ROLE_ADMIN hay chỉ ADMIN?
- Ứng dụng đã bật method security chưa?
- Request bị CSRF filter từ chối trước khi đến authorization không?

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| securityMatcher và requestMatchers giống nhau | Một cái chọn chain; cái kia chọn rule authorization bên trong chain |
| Mọi SecurityFilterChain khớp đều chạy | FilterChainProxy chọn chain đầu tiên khớp |
| Không có chain khớp thì chain kế tiếp tự làm fallback | Không có fallback tự động; cần khai báo chain dự phòng nếu cần |
| Rule cuối được ưu tiên hơn rule đầu | Rule đầu tiên khớp được dùng |
| hasRole("ADMIN") kiểm tra authority ADMIN | Mặc định kiểm tra ROLE_ADMIN |
| hasAuthority("ADMIN") tương đương hasRole("ADMIN") | Authority là so sánh chính xác; role helper thêm prefix |
| Authentication thành công nghĩa là được truy cập mọi URL | Authentication xác nhận danh tính; authorization quyết định quyền |
| permitAll() bỏ qua mọi security filter | Nó chỉ cho phép ở bước authorization; CSRF và filter khác vẫn chạy |
| REST API luôn có thể tắt CSRF | Phải đánh giá credential được trình duyệt tự động gửi hay không |
| CORS là cơ chế phân quyền | CORS là chính sách browser cross-origin; authorization vẫn phải chạy |
| Stateless tự xác thực JWT | Cần resource server hoặc cơ chế xác thực token thực sự |
| URL security bảo vệ mọi lời gọi service | Lời gọi nội bộ cần method security hoặc domain policy phù hợp |
| Annotation method security luôn chạy khi method được gọi | Self-invocation có thể bỏ qua proxy/interceptor |
| 403 luôn do thiếu role | CSRF hoặc filter khác cũng có thể trả 403 |

## 14. Tổ chức chính sách bảo mật để dễ bảo trì

Một cấu hình tốt nên cho người đọc biết ngay:

- Những loại request nào thuộc mỗi chain.
- Cơ chế authentication của từng chain.
- Những route nào công khai.
- Role/authority nào được phép cho từng nhóm thao tác.
- Quy tắc mặc định cho request chưa được mô tả.
- Method hoặc service nào có kiểm tra quyền bổ sung.

Một số nguyên tắc thiết kế:

1. **Deny by default khi phù hợp:** dùng anyRequest().denyAll() nếu ứng dụng có thể liệt kê đầy đủ endpoint; nếu cần authenticated(), vẫn phải mô tả rõ những vùng công khai và vùng đặc quyền.
2. **Quy tắc cụ thể trước:** tránh rule rộng che khuất rule hẹp.
3. **Chain chuyên biệt trước chain tổng quát:** tránh matcher /** bắt mọi request quá sớm.
4. **Dùng authority theo năng lực:** quyền invoice:read dễ mở rộng hơn một role ADMIN duy nhất.
5. **Giữ policy ở một nơi có thể kiểm tra:** tránh rải kiểm tra role thủ công trong controller.
6. **Bảo vệ tài nguyên ở service/domain:** khi quyền phụ thuộc owner, tenant hoặc trạng thái bản ghi.
7. **Kiểm thử cả trường hợp bị từ chối:** test positive-only không phát hiện được rule quá rộng.
8. **Tách cấu hình theo ranh giới tin cậy:** API, browser UI, actuator và tài nguyên nội bộ có thể cần chain/chính sách khác nhau.

### Quy tắc URL và quyền theo tài nguyên

Matcher URL phù hợp cho quyết định tổng quát như “mọi request /admin/** cần ADMIN”. Nhưng nó không đủ cho điều kiện như:

- Người dùng chỉ được xem invoice thuộc tenant của mình.
- Chỉ người tạo tài liệu được sửa khi tài liệu còn ở trạng thái DRAFT.
- Quản lý khu vực chỉ được duyệt đơn thuộc vùng được phân công.

Các quy tắc này cần dữ liệu của tài nguyên và trạng thái nghiệp vụ. Có thể dùng method security với policy bean, hoặc kiểm tra trong application/domain service. Dù chọn cách nào, thao tác ghi vẫn cần bảo vệ invariant trong transaction để tránh race condition.

## 15. Bảo mật khai báo trong bức tranh lập trình khai báo

Spring Security là một ví dụ về declarative programming trong framework ứng dụng. Người phát triển mô tả quan hệ giữa request, danh tính và quyền; framework chọn matcher, filter và authorization manager để thực thi.

| Mô hình | Nội dung khai báo | Engine/thành phần thực thi |
|---|---|---|
| Spring Security URL rules | Path, HTTP method, role/authority và quyết định truy cập | FilterChainProxy, SecurityFilterChain, AuthorizationFilter |
| Method Security | Điều kiện truy cập method | Spring AOP/interceptor và authorization manager |
| SQL access/data constraints | Điều kiện dữ liệu và quyền ở database | Database engine |
| Logic/rule engine | Facts, quan hệ và quy tắc suy luận | Rule engine |
| Imperative security check | Từng câu lệnh kiểm tra và nhánh xử lý | Code do ứng dụng điều khiển |

Khai báo giúp chính sách tập trung và dễ xem xét, nhưng không loại bỏ trách nhiệm hiểu runtime. Cần biết chain nào được chọn, filter nào xác thực, manager nào quyết định và dữ liệu authority đến từ đâu. Một rule viết đúng cú pháp nhưng nằm trong chain không bao giờ được chọn thì không bảo vệ request như người viết mong đợi.

## 16. Câu hỏi tự kiểm tra

Một ứng dụng quản lý hóa đơn có các yêu cầu:

- /login và /assets/** công khai.
- Người đã đăng nhập được xem trang cá nhân.
- ANALYST được đọc báo cáo nhưng không được tạo báo cáo.
- ADMIN được quản trị người dùng.
- API /api/** dùng bearer JWT, giao diện web dùng session.
- Người dùng chỉ được xem hóa đơn thuộc tenant của mình.

Hãy thiết kế:

- Các SecurityFilterChain và thứ tự của chúng.
- Sự khác nhau giữa securityMatcher và requestMatchers.
- Các rule hasRole, hasAuthority, authenticated, permitAll và denyAll.
- Cách ánh xạ claim trong JWT thành GrantedAuthority.
- Cách bảo vệ quyền xem hóa đơn theo tenant ở service hoặc method security.
- Cách giữ CSRF cho web session và cấu hình CORS cho API.
- Bộ test cho anonymous, ANALYST, ADMIN, request sai method, JWT không hợp lệ và người dùng truy cập sai tenant.

Sau đó giải thích:

- Vì sao hasRole("ADMIN") khác hasAuthority("ADMIN")?
- Nếu chain đầu dùng matcher /**, chain API phía sau có được chọn không?
- Vì sao permitAll() vẫn có thể dẫn đến 403?
- Vì sao không nên tắt CSRF chỉ vì API nhận JSON?
- Khi nào nên dùng URL authorization, khi nào cần method security hoặc domain policy?
- Nếu một filter tùy chỉnh chạy hai lần, cần kiểm tra những nơi đăng ký nào?

Khi hiểu được quy tắc authorization và đường đi của request qua filter chain, ta có thể đọc cấu hình Spring Security như một chính sách khai báo có thể kiểm thử. Filter chain chịu trách nhiệm đưa request qua xác thực và các bước bảo mật; authorization manager đánh giá quyền; controller và service chỉ được thực thi khi các lớp bảo vệ tương ứng cho phép.
