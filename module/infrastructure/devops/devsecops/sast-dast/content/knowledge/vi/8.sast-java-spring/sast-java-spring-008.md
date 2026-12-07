# Rà soát cấu hình Spring Security và phạm vi áp dụng bộ lọc

Một ứng dụng Java/Spring có thể khai báo `SecurityFilterChain`, yêu cầu đăng nhập và thậm chí có rule `hasRole("ADMIN")` nhưng **vẫn để hở một endpoint quan trọng**. Lỗi không nhất thiết nằm ở một dòng `permitAll()`: request có thể không khớp bất kỳ chuỗi lọc nào, bị chuỗi lọc ưu tiên cao hơn bắt trước, đi qua cấu hình khác theo profile, hoặc chỉ được kiểm tra “đã đăng nhập” mà không xác minh quyền trên đối tượng.

Trong module **DEVSECOPS_SAST_DAST**, bài học thuộc chương **SAST Java và Spring** này hướng dẫn cách **rà soát cấu hình Spring Security và phạm vi áp dụng bộ lọc** trên ứng dụng Servlet: tìm các điểm bảo vệ trong mã, xác định request nào được xử lý bởi filter chain nào, phân biệt phát hiện SAST với bằng chứng khi chạy, thực hành kiểm thử có nhiều danh tính và đưa kiểm tra hồi quy vào CI/CD bằng Semgrep, CodeQL, Spring Security Test và công cụ DAST như OWASP ZAP.

> **Phạm vi phiên bản:** Các ví dụ dựa trên mô hình cấu hình `SecurityFilterChain`/`HttpSecurity` của Spring Security hiện đại (như các dòng 6.x–7.x), **dành cho ứng dụng Servlet/Spring MVC**, không phải WebFlux `SecurityWebFilterChain`. API và matcher có thể thay đổi giữa các phiên bản; khi áp dụng phải đối chiếu Spring Boot/Spring Security đang dùng và kiểm chứng hành vi thực tế.

## 1. Spring Security chặn request ở đâu?

Với ứng dụng Servlet, request qua các filter của Servlet container. Spring Security thường tích hợp qua `DelegatingFilterProxy` tới `FilterChainProxy`, sau đó chọn một `SecurityFilterChain` phù hợp.

```mermaid
flowchart TD
    A["HTTP request\nBrowser / API client"] --> B["Servlet container\nfilter chain"]
    B --> C["DelegatingFilterProxy\nspringSecurityFilterChain"]
    C --> D["FilterChainProxy\nso khớp các SecurityFilterChain"]
    D --> E{"Có chain khớp?"}
    E -->|"Có"| F["Chọn chain đầu tiên khớp\nchạy các security filters của chain"]
    E -->|"Không"| G["Request không được\nSpring Security bảo vệ"]
    F --> H["Authentication / authorization / các filter khác"]
    H --> I["Controller → Service → Repository"]
    G --> I
```

Các điểm cần đọc đúng:

1. **`FilterChainProxy` chọn chuỗi lọc đầu tiên khớp request** theo thứ tự đã cấu hình. Nó không cộng dồn các security filter từ mọi chain cùng khớp.
2. Mỗi `SecurityFilterChain` có một matcher ở **cấp chuỗi lọc**, kèm một tập filter riêng.
3. Trong chain đã chọn, các bộ lọc phục vụ những việc khác nhau: nhận dạng/xác thực, CSRF, CORS, xử lý exception, authorization, session và các kiểm soát được bật.
4. Nếu **không chain nào khớp**, request **không được Spring Security bảo vệ**. Điều này không chứng minh endpoint không có bất kỳ cơ chế bảo vệ nào khác, nhưng là một khoảng trống cần kiểm tra nghiêm túc.
5. `permitAll()` khác với **bỏ qua Spring Security hoàn toàn**: một request công khai được `permitAll()` trong chain vẫn thuộc chain và có thể đi qua các filter áp dụng; request bị `ignoring()` hoặc không khớp chain có ranh giới khác.

**Hệ quả với SAST:** tìm thấy một `@Bean SecurityFilterChain` chỉ chứng minh có cấu hình trong source. Để đánh giá bảo vệ một endpoint, phải xác định **chain nào thực sự được chọn** sau khi tính `@Order`, `securityMatcher`, profile, route và điều kiện runtime.

### 1.1. Những thành phần không nên đánh đồng

| Thành phần | Vai trò | Lỗi suy luận thường thấy |
|---|---|---|
| `DelegatingFilterProxy` | Kết nối filter container với bean Spring Security | Có bean SecurityConfig là chắc chắn mọi request đã đi qua proxy |
| `FilterChainProxy` | So khớp và chọn một `SecurityFilterChain` | Request khớp nhiều chain sẽ đi qua tất cả chain |
| `SecurityFilterChain` | Tập filter áp dụng cho nhóm request khớp matcher của chain | Một rule trong chain luôn có hiệu lực trên mọi URL |
| `securityMatcher(...)` | Giới hạn **request nào được chain này nhận** | Tưởng nó chỉ là một rule phân quyền giống `requestMatchers` |
| `requestMatchers(...)` trong `authorizeHttpRequests` | Chọn yêu cầu phân quyền **trong chain đã được chọn** | Có thể bảo vệ URL nằm ngoài `securityMatcher` của chain |
| `anyRequest()` | Bắt các request còn lại **trong cùng chain** | Bắt mọi request của ứng dụng dù chain bị giới hạn |
| `@PreAuthorize` / method security | Kiểm tra quyền ở ranh giới method nếu được bật và interception hoạt động | Annotation tồn tại thì luôn được thực thi ở mọi lời gọi |

## 2. Phân biệt `securityMatcher` và `requestMatchers`

Đây là nguồn sai lệch quan trọng nhất trong các cấu hình nhiều filter chain.

- **`http.securityMatcher("/api/**")`:** nói rằng **chuỗi lọc này** chỉ nhận request khớp `/api/**`.
- **`authorizeHttpRequests(auth -> auth.requestMatchers("/api/admin/**").hasRole("ADMIN"))`:** đặt chính sách quyền cho những request tương ứng **nếu request đã vào đúng chain**.
- **`auth.anyRequest().authenticated()`:** áp dụng cho các request còn lại **bên trong chain**, không tự “cứu” URL ở ngoài phạm vi chain.

Ví dụ:

```java
@Configuration
@EnableWebSecurity
class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated()
            )
            .httpBasic(Customizer.withDefaults());
        return http.build();
    }
}
```

Giả định cấu hình trên là **chain duy nhất** đang tồn tại:

| Request | Khớp chain `/api/**`? | Authorization trong chain | Nhận xét |
|---|---|---|---|
| `GET /api/orders` | Có | `authenticated()` | Cần xác thực, chưa đủ kiểm soát quyền trên từng đơn |
| `GET /api/admin/reports` | Có | `hasRole("ADMIN")` | Vai trò admin được kiểm tra |
| `GET /actuator/health` | Không | Không áp dụng | Không được chain này bảo vệ |
| `GET /internal/export` | Không | Không áp dụng | Có thể bị bỏ ngoài phạm vi Spring Security |
| `POST /api/admin/users` | Có | `hasRole("ADMIN")` | Cần kiểm tra thêm CSRF nếu dùng session/cookie và các điều kiện khác |

**Bảng mang tính minh họa:** ứng dụng thực tế có thể có thêm filter chain do cấu hình khác, Spring Boot auto-configuration, actuator trên port riêng, proxy/gateway hoặc bảo vệ ở tầng method. Luôn kiểm tra **tập bean và route thực sự trong bản triển khai**, không kết luận chỉ từ một file.

### 2.1. Kết quả của `anyRequest()` phụ thuộc phạm vi chain

Nếu thêm:

```java
.authorizeHttpRequests(auth -> auth
    .anyRequest().denyAll()
)
```

trong một chain chỉ có `securityMatcher("/api/**")` thì `denyAll()` **không chặn `/internal/export`**, vì URL đó không hề được chain chọn. Sai lầm phổ biến là đọc dòng `anyRequest().denyAll()` và tin mọi endpoint đã bị chặn mặc định.

### 2.2. Một route public vẫn nên thuộc filter chain có chủ đích

Đường `/api/public/info` có thể được phép truy cập ẩn danh, nhưng **cho phép** không đồng nghĩa **bỏ khỏi filter chain**. Một cách thiết kế là cấu hình `permitAll()` cho đường public trong chain đúng, kèm các filter/headers cần thiết theo chính sách.

Khi review, hãy hỏi: “Đường này công khai **có chủ đích** hay công khai **vì không chain nào khớp**?”

## 3. Nhiều `SecurityFilterChain`, `@Order` và nguyên tắc first-match

Hệ thống thường tách API token, giao diện web dùng session, actuator và đường quản trị. Khi có nhiều chain, thứ tự quyết định chain nào được chọn trước.

```java
@Configuration
@EnableWebSecurity
class ExampleSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/public/**").permitAll()
                .requestMatchers("/api/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth -> oauth.jwt(Customizer.withDefaults()));
        return http.build();
    }

    // Chain cuối không giới hạn securityMatcher: bắt request còn lại.
    // Ví dụ này chủ ý "deny by default" đối với đường ngoài API.
    @Bean
    @Order(2)
    SecurityFilterChain fallbackChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .anyRequest().denyAll()
        );
        return http.build();
    }
}
```

**Đây là mẫu để hiểu việc chọn chain, không phải cấu hình production hoàn chỉnh.** Ứng dụng có UI/login, actuator, CORS, CSRF, OAuth2 callback, logout hoặc tài nguyên tĩnh phải có chính sách phù hợp cho từng đường. Chỉ chép cấu hình này có thể làm hỏng chức năng hợp lệ; cần kiểm tra với version/framework và kiến trúc ứng dụng.

Bảng mô phỏng:

| Request | Chain đầu tiên khớp | Quy tắc áp dụng | Kỳ vọng theo cấu hình mẫu |
|---|---|---|---|
| `GET /api/public/info` | `apiChain` | `permitAll` | Cho phép ẩn danh nếu handler tồn tại |
| `GET /api/orders` | `apiChain` | `authenticated` | Yêu cầu xác thực |
| `GET /api/admin/reports` | `apiChain` | `hasRole("ADMIN")` | Chỉ chủ thể có quyền tương ứng |
| `GET /internal/export` | `fallbackChain` | `denyAll` | Từ chối ở request layer |
| `GET /actuator/health` | `fallbackChain` | `denyAll` | Bị chặn trừ khi có quy tắc/chain hợp lệ riêng |

### 3.1. Chain ưu tiên cao có thể “nuốt” đường của chain cụ thể

Cấu hình dễ sai:

```java
@Bean
@Order(1)
SecurityFilterChain general(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().permitAll()
        );
    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain admin(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/admin/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().hasRole("ADMIN")
        );
    return http.build();
}
```

Vì chain `/**` ở `@Order(1)` **khớp trước**, request `/admin/reports` không đi tiếp tới chain admin. Rule admin ở `@Order(2)` có thể **không bao giờ được dùng** đối với request được chain tổng quát bắt trước.

Cách sửa ở cấp nguyên tắc là:

- Đặt chain hẹp/cụ thể ở ưu tiên cao, chain rộng/catch-all ở cuối.
- Không dùng cấu hình công khai quá rộng khi chính sách ứng dụng có endpoint cần bảo vệ.
- Kiểm thử từng route quan trọng bằng các danh tính khác nhau để chứng minh chain và rule được áp dụng đúng.

### 3.2. Thứ tự rule **bên trong chain** cũng quan trọng

Ngay cả khi chain được chọn đúng, thứ tự các authorization matcher cũng có thể tạo quyền quá rộng:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/**").permitAll()
    .requestMatchers("/api/admin/**").hasRole("ADMIN")
    .anyRequest().authenticated()
)
```

Trong bố trí này, `/api/admin/**` đã khớp quy tắc `/api/**` trước; rule admin phía sau không bảo vệ được nhóm URL ấy theo mong đợi. Thay vào đó đặt rule **cụ thể hơn trước**, rồi rule chung ở cuối.

**Tóm tắt có hai mức thứ tự độc lập:**

1. **Thứ tự các `SecurityFilterChain`:** chain đầu tiên khớp được chọn.
2. **Thứ tự `requestMatchers` trong chain:** quy tắc authorization đầu tiên phù hợp xác định quyết định phân quyền theo cách cấu hình phổ biến với `authorizeHttpRequests`.

## 4. Rà soát đường đi nào thực sự được bảo vệ

Một cách kiểm tra hữu ích là lập **bảng từ route thực tế tới chain được chọn và yêu cầu quyền**.

### 4.1. Xác định toàn bộ entrypoint

Nguồn route có thể gồm:

- `@RestController`, `@Controller`, `@RequestMapping`, `@GetMapping`, `@PostMapping`.
- `RouterFunction`, functional endpoint và handler do framework/generator tạo.
- Actuator/management endpoints, đường login/logout/OAuth2 callback do filter cung cấp.
- Servlet khác, filter tùy chỉnh, resource handler, WebSocket handshake nếu có.
- Đường proxy/ingress rewrite URL hoặc thay đổi context path/servlet path.

Ví dụ `@RequestMapping("/api/orders")` ở controller kết hợp `@GetMapping("/{id}")` tạo route theo cách ánh xạ của Spring MVC. Khi review SAST, cần đối chiếu route runtime với matcher trong cấu hình; **không tìm riêng một string `"/api/orders/{id}"` rồi kết luận tất cả trường hợp đã được bảo vệ**.

### 4.2. Tạo ma trận phạm vi

| Route và method | Nguồn ánh xạ | Chain mong đợi | Quy tắc quyền mong đợi | Cần xác minh thêm |
|---|---|---|---|---|
| `GET /api/public/info` | Controller public | API | `permitAll` | Không lộ dữ liệu nhạy cảm |
| `GET /api/orders/{id}` | OrdersController | API | Đăng nhập + quyền trên đơn | Owner/tenant authorization |
| `POST /api/orders` | OrdersController | API | Role tạo đơn | CSRF nếu dùng cookie, validation |
| `DELETE /api/orders/{id}` | OrdersController | API | Admin hoặc quyền xóa phù hợp | Dữ liệu có đổi khi bị từ chối không |
| `GET /api/admin/reports` | AdminController | API | `ROLE_ADMIN` hoặc authority tương ứng | JWT authority mapping |
| `GET /internal/export` | InternalController | Fallback hoặc chain riêng | Từ chối public; service auth nếu cần | Kết nối nội bộ không tự đồng nghĩa có quyền |
| `GET /actuator/health` | Management endpoint | Theo kiến trúc thực | Public tối thiểu hoặc policy quản trị | Management port/base path khác |

**Một request có thể đồng thời khác ở path, method, header, dispatcher type hoặc context.** Ví dụ chỉ bảo vệ `POST /api/admin/**` nhưng quên `GET /api/admin/**` có thể làm lộ báo cáo. Cần ghi method cụ thể trong ma trận, không chỉ ghi URL.

### 4.3. Matcher có ngữ nghĩa phụ thuộc môi trường

- `requestMatchers(String...)` có thể chọn kiểu matcher theo cấu hình Spring MVC/Servlet và phiên bản Spring Security.
- Khác biệt giữa `/api/**` và `/api/admin/**`, trailing slash, path parameter, URL encoding, context path hoặc rewrite proxy có thể ảnh hưởng kết quả.
- Spring Security sử dụng thành phần như `HttpFirewall` để chuẩn hóa và kiểm tra một số request không hợp lệ; không nên tự mô phỏng hành vi bằng phép so sánh string đơn giản.
- Một số đường được triển khai ở management port hoặc servlet khác có thể có pipeline bảo vệ riêng.

Vì thế, **SAST đọc matcher giúp tìm khả năng sai**, còn integration test/runtime tracing cần xác nhận matcher nào được áp dụng cho URL/method thực tế.

## 5. Các kiểu cấu hình dễ tạo lỗ hổng

### 5.1. Chỉ khai báo một chain cho đường admin

```java
@Bean
SecurityFilterChain adminOnly(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/admin/**")
        .authorizeHttpRequests(auth -> auth.anyRequest().hasRole("ADMIN"));
    return http.build();
}
```

Nếu không có chain fallback bảo vệ các route khác, `/api/orders` có thể **không đi qua Spring Security**. Chỉ thấy `hasRole("ADMIN")` chưa đủ để đánh giá toàn ứng dụng.

### 5.2. `permitAll` quá rộng

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/**").permitAll()
    .anyRequest().authenticated()
)
```

Đây là tín hiệu cần triage. Nếu API chứa dữ liệu riêng, rule có thể khiến mọi API công khai. Nhưng **không phải mọi `permitAll` đều là lỗi**: endpoint đăng ký, health check hoặc thông tin công khai có thể cố ý cho phép, với giới hạn rõ.

### 5.3. `web.ignoring()` không giống `permitAll()`

Ví dụ cấu hình kiểu Servlet:

```java
@Bean
WebSecurityCustomizer webSecurityCustomizer() {
    return web -> web.ignoring().requestMatchers("/assets/**");
}
```

Cơ chế ignore ở cấp web security có thể làm request **bỏ qua Spring Security filter chain**. Đối với tài nguyên tĩnh thật sự công khai, đó có thể là quyết định có chủ đích, nhưng **không nên ignore** `/api/**` hay endpoint nhận dữ liệu nhạy cảm chỉ để loại cảnh báo hoặc tránh lỗi xác thực.

Đối với đường public mà vẫn muốn các filter liên quan và security headers hoạt động, `permitAll` trong chain là lựa chọn nên cân nhắc hơn, theo tài liệu Spring Security về authorization.

### 5.4. `authenticated()` không thay thế kiểm tra quyền nghiệp vụ

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/orders/**").authenticated()
)
```

Rule này chỉ kiểm tra người gọi đã xác thực. Nó **không xác minh** đơn hàng `ord-b-201` có thuộc tenant của user Alpha hay không. Các lỗi BOLA/IDOR phải được chặn bởi **authorization ở cấp đối tượng** trong service/repository, method security hoặc policy layer được thiết kế phù hợp.

### 5.5. `hasRole` và `hasAuthority` có ngữ nghĩa khác nhau

Ví dụ phổ biến, `hasRole("ADMIN")` kiểm tra authority tương ứng với quy ước tiền tố vai trò như `ROLE_ADMIN`; `hasAuthority("SCOPE_reports.read")` kiểm tra tên authority cụ thể. Điều này phụ thuộc mapping và quy ước quyền của ứng dụng.

Nếu JWT chỉ mang `scope=reports.read` mà API dùng `hasRole("ADMIN")`, phải xác định converter ánh xạ authorities thế nào. Một rule SAST thấy `hasRole` chưa đủ khẳng định quyền được cấp đúng. Ngược lại, chỉ giải mã payload JWT rồi tin claim role mà không xác minh chữ ký/issuer/audience sẽ là thiết kế không an toàn.

## 6. Bộ lọc tự viết: khi nào chạy và khi nào bị bỏ qua?

Custom filter là nơi dễ có **khoảng trống bảo vệ** vì người viết kiểm soát vị trí, điều kiện bỏ qua và đăng ký bean.

Các API thường gặp:

- `http.addFilterBefore(filter, SomeFilter.class)`.
- `http.addFilterAfter(filter, SomeFilter.class)`.
- `http.addFilterAt(filter, SomeFilter.class)`.
- `OncePerRequestFilter#doFilterInternal` và `shouldNotFilter`.
- `FilterRegistrationBean` của Spring Boot.

### 6.1. Xác định thứ tự custom filter

Một custom filter xác định tenant từ request rồi kiểm tra membership có thể cần chạy **sau khi danh tính đã được xác thực**, và **trước khi thao tác cần quyết định quyền**. Không có một vị trí mặc định cho mọi filter: phụ thuộc trách nhiệm của filter (authentication, logging, tenant context, authorization).

Ví dụ minh họa registration:

```java
@Bean
SecurityFilterChain apiChain(HttpSecurity http, TenantContextFilter tenantFilter)
        throws Exception {

    http
        .securityMatcher("/api/**")
        .addFilterAfter(tenantFilter, AnonymousAuthenticationFilter.class)
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated()
        );

    return http.build();
}
```

**Đoạn này chỉ minh họa API đặt vị trí**; không phải bảo đảm một bộ lọc kiểm tra quyền sẽ được thực thi đúng. Cần review rằng filter đọc danh tính từ nguồn đã xác thực, đối chiếu tenant với resource, không tin trực tiếp giá trị header do client gửi và không vô tình bỏ qua route.

### 6.2. Filter bean có thể bị chạy hai lần

Nếu một custom `Filter` vừa là Spring bean (như `@Component`), vừa được chèn vào `SecurityFilterChain` bằng `addFilterBefore/After`, Spring Boot có thể **tự đăng ký bean đó ở Servlet container** và Spring Security lại gọi nó trong chain. Điều này có nguy cơ gây **hai lần thực thi hoặc sai thứ tự**.

Nếu cần custom filter là bean để dependency injection, một cách thường dùng là **ngăn container tự đăng ký** filter đó, rồi chỉ đưa nó vào Spring Security chain. Ví dụ:

```java
@Bean
FilterRegistrationBean<TenantContextFilter> tenantFilterRegistration(
        TenantContextFilter filter) {
    FilterRegistrationBean<TenantContextFilter> registration =
        new FilterRegistrationBean<>(filter);
    registration.setEnabled(false);
    return registration;
}
```

Lệnh `setEnabled(false)` ở đây ngăn **đăng ký trực tiếp với container**, không vô hiệu hóa filter nếu nó vẫn được Spring Security chain chèn vào đúng cách. Kiểm tra lại trên runtime vì cấu hình filter/dispatcher và bản Spring Boot có thể ảnh hưởng kết quả.

### 6.3. `shouldNotFilter` phải được review như policy

```java
@Override
protected boolean shouldNotFilter(HttpServletRequest request) {
    return request.getRequestURI().startsWith("/api/public/");
}
```

Ví dụ chỉ dùng để minh họa điều kiện bỏ qua. Khi rà soát:

1. `/api/public/**` có thật sự là đường chỉ chứa dữ liệu công khai không?
2. `getRequestURI()` có chứa context path, tiền tố proxy hoặc giá trị khác `getServletPath()` không?
3. Có trường hợp `/api/public/private-export` cũng bị bỏ qua ngoài dự kiến không?
4. Nếu filter chỉ tạo tenant context, endpoint bị bỏ qua có còn chạm dữ liệu riêng không?
5. Có test cho các URL rất gần ranh giới, method khác và cấu hình deploy khác không?

Không nên bỏ qua filter bằng cách so khớp tiền tố rộng chỉ dựa vào tên đường dẫn. Ngoài ra, với `OncePerRequestFilter`, cần hiểu ngữ nghĩa dispatcher `ASYNC` và `ERROR` cùng cấu hình container; **“Once per request” không có nghĩa filter bất kể dispatcher nào cũng chạy chính xác một lần trong mọi tình huống**.

### 6.4. JWT filter tự viết không tự tạo hệ thống xác thực an toàn

Một đoạn code chỉ đọc header `Authorization: Bearer ...` rồi đưa principal vào `SecurityContext` chưa đủ chứng minh bảo mật. Cần xác minh token được kiểm tra chữ ký, issuer, audience, thời hạn, thuật toán được phép và cơ chế ánh xạ quyền. Với OAuth2 resource server, ưu tiên cơ chế đã được framework hỗ trợ và cấu hình đúng thay vì tự xây parser/validator không cần thiết.

## 7. Method security và ranh giới bảo vệ ngoài URL

Một số quyết định phân quyền được đặt ở service method thay vì chỉ ở filter chain. Ví dụ:

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration { }

@Service
class OrderService {

    @PreAuthorize("@orderAuth.canRead(authentication, #orderId)")
    public OrderDto getOrder(String orderId) {
        return loadOrderForAuthorizedCaller(orderId);
    }
}
```

`@EnableMethodSecurity` kích hoạt cơ chế authorization ở method với cấu hình phù hợp. Biểu thức `@orderAuth.canRead(...)` là **policy do ứng dụng phải triển khai đúng**, ví dụ kiểm tra user có quyền trong tenant/chủ sở hữu của đơn được yêu cầu. Với tham chiếu tên parameter như `#orderId`, cần cấu hình build/metadata tên tham số phù hợp cho phiên bản Java và Spring Security dùng.

### 7.1. Những điều cần xác minh

| Câu hỏi | Rủi ro nếu bỏ qua |
|---|---|
| Method security đã được bật bằng cấu hình đúng chưa? | Annotation hiện trên source nhưng không có interceptor kiểm tra |
| Lời gọi đi qua proxy/AOP được Spring quản lý không? | Tự gọi method trong cùng bean có thể không qua interception tương ứng |
| Policy kiểm tra **đối tượng thật** và chủ sở hữu/tenant không? | User đăng nhập đọc được dữ liệu của user/tenant khác |
| Có endpoint khác gọi repository trực tiếp không? | Bypass service method được bảo vệ |
| Annotation áp dụng với lớp/method được gọi thật không? | Tưởng có bảo vệ nhưng implementation/dispatch khác |
| Role/authority trong Authentication đến từ đâu? | Dùng claim client điều khiển hoặc mapping quyền sai |

**Điểm khó cho SAST:** một analyzer chỉ đọc controller có thể báo thiếu kiểm tra quyền mặc dù service đã có `@PreAuthorize` hợp lệ; đó là **ứng viên false positive**, không phải kết luận. Nhưng nếu chỉ thấy annotation rồi đóng alert mà không kiểm tra `@EnableMethodSecurity` hoặc proxy/self-invocation, lại có nguy cơ **false negative**.

### 7.2. “Bộ lọc có chặn” không thay thế object-level authorization

Giả sử `GET /api/orders/{id}` yêu cầu `authenticated()` trong filter chain. A và B đều đăng nhập hợp lệ. Nếu service chỉ làm:

```java
return repository.findById(id).orElseThrow();
```

thì **chưa thấy** phép kiểm tra đơn thuộc A hay B. Tùy repository và policy khác, đây có thể là BOLA/IDOR. Cần xác minh quyền ngay ở điểm truy cập đối tượng, ví dụ query có tenant/owner filter theo danh tính đã xác thực hoặc policy engine được dùng nhất quán. **Không coi ID ngẫu nhiên/UUID là biện pháp phân quyền.**

## 8. CSRF, CORS, login, exception và dispatcher: tránh kết luận quá đơn giản

Rà soát phạm vi filter chain không chỉ xem authentication/authorization. Các cơ chế khác có chính sách riêng:

### 8.1. `csrf().disable()` cần diễn giải theo kiểu ứng dụng

CSRF là rủi ro khi trình duyệt có thể tự gửi thông tin xác thực (điển hình session cookie) kèm request ngoài ý muốn. Trong Spring Security, bảo vệ CSRF thường được bật mặc định theo cấu hình thích hợp; **tắt CSRF trên toàn ứng dụng session/cookie chỉ vì client gặp HTTP 403 là một thay đổi có rủi ro**.

Ngược lại, API chỉ nhận bearer token trong header `Authorization`, không dựa vào credential tự động của trình duyệt và không dùng cookie auth, có thể có mô hình rủi ro CSRF khác. Đánh giá dựa trên cách xác thực thực tế và các endpoint, không mặc định “REST = có thể tắt CSRF”.

Một rule SAST bắt gặp `csrf(csrf -> csrf.disable())` nên tạo **cảnh báo cần review**, không tự khẳng định mọi trường hợp đều có lỗ hổng.

### 8.2. CORS preflight phải được xử lý phù hợp

Request preflight `OPTIONS` thường không gửi cookie xác thực. Nếu đường CORS bị từ chối sớm vì cơ chế xác thực được áp dụng trước phần xử lý CORS, trình duyệt có thể không gọi được API dù người dùng hợp lệ.

Điểm cần xem: Spring Security/ứng dụng đã có `CorsConfigurationSource` hoặc cơ chế tương đương chưa; chính sách origin, method, header có đúng phạm vi không; preflight và request thật có được xử lý nhất quán không. CORS là cơ chế phía trình duyệt, **không thay thế phân quyền ở server**; backend không được tin rằng “browser sẽ chặn cross-origin” là đủ để giữ dữ liệu.

### 8.3. Endpoint do filter cung cấp cũng chịu phạm vi chain

Một số chức năng như form login, OAuth2 login callback hay logout có thể được cung cấp bởi các filter trong `SecurityFilterChain`. Nếu chain chỉ khớp `/secured/**` nhưng endpoint xử lý login lại là `/login` nằm ngoài phạm vi, hành vi login có thể không tồn tại như dự kiến. Khi viết chain hẹp, kiểm tra **cả endpoint nghiệp vụ lẫn endpoint do filter tự cung cấp**.

### 8.4. `DispatcherType` và lỗi không mong muốn

Request ban đầu có thể tạo dispatch tiếp theo kiểu `FORWARD`, `ERROR` hoặc `ASYNC` tùy ứng dụng. Một policy quá rộng `permitAll` cho các dispatcher có thể là chủ đích để render lỗi, nhưng cũng phải xác minh không tạo đường vòng tới tài nguyên cần bảo vệ. Với filter tùy chỉnh, kiểm tra dispatcher mappings thực tế và việc filter bỏ qua `ASYNC`/`ERROR`.

**Không tự phát triển giả thuyết bypass chỉ từ tên một dispatcher:** phải có route, policy, request và bằng chứng phù hợp. Tương tự, response HTTP 401/403 do CSRF, CORS hay thiếu quyền cần phân biệt trước khi ghi finding.

## 9. Phương pháp SAST rà soát cấu hình Spring Security

SAST rất hữu ích để tìm **nơi khai báo chính sách** và **mẫu cấu hình dễ sai**, nhưng việc kết luận đường nào thực sự được bảo vệ cần kết hợp cấu hình runtime và test.

### 9.1. Xây bản đồ mã cần đọc

1. Liệt kê mọi bean `SecurityFilterChain`, `WebSecurityCustomizer`, filter bean, `FilterRegistrationBean` và security configuration.
2. Tìm `@Order`, `securityMatcher`, `requestMatchers`, `anyRequest`, `permitAll`, `denyAll`, `hasRole`, `hasAuthority`, `authenticated`.
3. Xem `@Profile`, `@ConditionalOn...`, property và các bean theo environment.
4. Tìm các đường đăng ký filter, `addFilterBefore/After/At`, `shouldNotFilter`, dispatcher type và CORS/CSRF.
5. Tìm `@EnableMethodSecurity`, `@PreAuthorize`, `@PostAuthorize`, custom permission evaluator, controller/service/repository liên quan.
6. Đối chiếu route của `@RequestMapping`, functional handler, generated controller, actuator và endpoint do filter tạo.
7. Xác định code/scanner đã bao phủ **tất cả source, cấu hình và generated route cần thiết** hay chưa.

### 9.2. Ví dụ rule Semgrep để đánh dấu cấu hình cần xem

Rule minh họa theo Java:

```yaml
rules:
  - id: spring-review-anyrequest-permitall
    languages: [java]
    severity: WARNING
    message: "Rà soát anyRequest().permitAll(): chain này có nhạy cảm không?"
    pattern: $AUTH.anyRequest().permitAll()
```

Rule này có tính chất **pattern audit**: phát hiện một cách viết `anyRequest().permitAll()` cần review, **không chứng minh** ứng dụng đang công khai toàn bộ endpoint và cũng **không khẳng định** mọi biến thể API đều được match. Phải đọc enclosing `SecurityFilterChain`, matcher, rule thứ tự và policy thực. Một chain public-only có `permitAll` có thể hợp lệ; một chain ưu tiên cao khớp `/**` trước admin chain có thể tạo rủi ro nghiêm trọng.

Một rule phụ có thể tìm các chỗ dùng `web.ignoring().requestMatchers(...)` để xem xét đường bị loại khỏi Spring Security. Nhưng nếu công cụ không hiểu cấu hình bằng lambda/method reference, chỉ dựa vào pattern sẽ bỏ sót. Cần chạy bộ test rule trên mã Java đại diện, kiểm chứng false positive/negative và phiên bản Semgrep đang dùng.

### 9.3. CodeQL và phân tích cấu trúc liên hàm

CodeQL có thể dùng để viết query theo Java AST, lời gọi hàm, annotation và dữ liệu chương trình. Với Spring Security, các câu hỏi phân tích nâng cao gồm:

- Có `SecurityFilterChain` nào giới hạn `securityMatcher` mà thiếu chain fallback không?
- Có chain ưu tiên cao rộng hơn chain quản trị không?
- Có rule `permitAll` đứng trước rule yêu cầu quyền hẹp hơn trong cùng chain không?
- Có filter tùy chỉnh lấy tenant từ request mà không xác minh membership không?
- Có endpoint dữ liệu quan trọng chỉ dùng `authenticated()` mà không thấy kiểm tra quyền đối tượng trong call graph không?

Đây là **ý tưởng truy vấn/review**, không khẳng định CodeQL có sẵn query mặc định giải được tất cả. Việc dựng chính xác matcher, profile, bean wiring, dynamic dispatch và policy nghiệp vụ có thể khó; dùng query để **ưu tiên kiểm tra** và ghi rõ giới hạn mô hình.

### 9.4. Những kết luận SAST không đủ cơ sở

| Dấu hiệu trong mã | Không thể tự kết luận | Cần bổ sung |
|---|---|---|
| Có `@Bean SecurityFilterChain` | Mọi endpoint được Spring Security bảo vệ | Bản đồ chain/route và runtime profile |
| Có `hasRole("ADMIN")` | Admin endpoint đã bị khóa đúng | Matcher/ordering và authority mapping |
| Có `permitAll` | Chắc chắn tồn tại lỗ hổng | Xác định route public có chủ đích, chain và dữ liệu |
| Có `@PreAuthorize` | Mọi lời gọi đều bị chặn nếu không đủ quyền | Method security enabled, proxy interception và policy |
| Có `csrf().disable()` | Chắc chắn có CSRF exploitable | Mô hình cookie/session/bearer, endpoint và threat model |
| Có filter JWT tự viết | Token đã được xác thực/ủy quyền đúng | Cách validate token, thứ tự filter, scope, mapping |
| Không tìm thấy `securityMatcher` | Đang thiếu bảo vệ | Default matcher, auto config, filter chains thực tế |
| Không có finding | Spring Security đã đúng mọi route | Kiểm chứng scope scanner, test route/role và runtime |

## 10. Kiểm thử runtime để xác minh phạm vi filter chain

SAST mô tả **cấu hình có thể được biên dịch/chạy**. Muốn xác minh policy trên một bản build, cần **test theo route, HTTP method và danh tính**. Các lớp kiểm thử bổ trợ nhau:

- **Unit test:** policy hoặc service authorization thuần Java, dễ cô lập input và expected.
- **Spring Security Test / MockMvc:** gửi request vào chain của ứng dụng trong test context, dùng user/JWT giả lập được cấu hình đúng.
- **Integration test:** dùng Spring context, database test, IdP/test token phù hợp, cấu hình/profile gần staging.
- **DAST (OWASP ZAP/API test):** gọi bản ứng dụng staging đang chạy, quan sát phản hồi thật dưới các vai trò/tài nguyên được ủy quyền.

### 10.1. Ma trận positive và negative

Giả sử API có `/api/public/info`, `/api/orders/{id}` và `/api/admin/reports`:

| Case | Route | Danh tính | Kỳ vọng | Điều chứng minh |
|---|---|---|---|---|
| SEC-01 | `GET /api/public/info` | Anonymous | Được phép | Public route đúng policy |
| SEC-02 | `GET /api/orders/ord-a-101` | Anonymous | Bị chặn | Endpoint không bỏ qua auth |
| SEC-03 | `GET /api/orders/ord-a-101` | User Alpha có quyền | Được phép | Ca đối chứng hợp lệ |
| SEC-04 | `GET /api/orders/ord-b-201` | User Alpha không có quyền Beta | Bị chặn, không lộ dữ liệu Beta | Authorization cấp đối tượng/tenant |
| SEC-05 | `GET /api/admin/reports` | User thường | Bị chặn | Role/authority admin thực thi |
| SEC-06 | `GET /api/admin/reports` | Admin hợp lệ | Được phép theo policy | Không chặn nhầm user được cấp quyền |
| SEC-07 | `GET /internal/export` | Anonymous | Bị chặn | Fallback/chain riêng hoạt động |
| SEC-08 | `POST /api/orders` | Session user thiếu CSRF token | Bị chặn nếu CSRF áp dụng | CSRF được thực thi đúng mô hình |
| SEC-09 | CORS preflight `OPTIONS /api/orders` | Browser origin được phép | Xử lý theo CORS policy | Preflight không bị chặn nhầm |
| SEC-10 | `DELETE /api/orders/ord-a-101` | Viewer Alpha | Bị chặn và không có side effect | Phân quyền đúng trên HTTP method |

**Ghi chú:** HTTP 401/403/404 có thể khác tùy entrypoint, access-denied handler và chính sách tránh lộ tài nguyên. Tiêu chí lõi là **request trái quyền không nhận dữ liệu và không gây thay đổi trái phép**. Test cũng phải chứng minh chức năng hợp lệ hoạt động; nếu mọi request đều trả 401 vì token hết hạn thì bộ test không đủ bằng chứng.

### 10.2. Ví dụ Spring Security Test với MockMvc

Đoạn minh họa test một API dùng JWT resource server, sau khi đã cung cấp đúng dependency Spring Security Test. Những import và fixture thực tế được lược bớt:

```java
@SpringBootTest
@AutoConfigureMockMvc
class RouteAuthorizationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymousCannotAccessOrders() throws Exception {
        mvc.perform(get("/api/orders/ord-a-101"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void ordinaryUserCannotAccessAdmin() throws Exception {
        mvc.perform(get("/api/admin/reports")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read")
                )))
            .andExpect(status().isForbidden());
    }
}
```

Đây là ví dụ **phụ thuộc cấu hình ứng dụng**: `401`/`403` chỉ là kết quả kỳ vọng khi chain/entrypoint được thiết kế như thế và endpoint đã tồn tại. `jwt()` của Spring Security Test giúp tạo authentication **mô phỏng** theo quyền khai báo, **không tự kiểm tra chữ ký JWT thật, issuer/audience hay hoạt động của IdP**. Bổ sung integration/DAST với token thực từ IdP test nếu cần chứng minh luồng xác thực end-to-end.

Để kiểm tra BOLA, seed đơn thuộc hai tenant, tạo hai user có quyền khác nhau và gọi endpoint bằng **danh tính thực sự của từng tenant**. Một test sử dụng `jwt()` với role admin tùy ý không đủ chứng minh cách ly khách hàng.

### 10.3. Lưu ý test với CSRF

Khi ứng dụng sử dụng session/cookie và CSRF protection, các request thay đổi trạng thái hợp lệ trong MockMvc thường cần cung cấp CSRF token bằng tiện ích Spring Security Test, ví dụ `with(csrf())`. Phép kiểm âm phải thiếu hoặc có token sai để xác minh chính sách; **không sửa test bằng cách tắt CSRF toàn hệ thống**.

Với API thuần bearer token, cần xác định có cookie/credential tự động hay không rồi cấu hình test phù hợp. Trộn mô hình xác thực khác nhau có thể gây false positive trong test.

### 10.4. Tracing filter chain khi chạy

Khi môi trường test có quyền, có thể bật logging chẩn đoán Spring Security ở mức thích hợp trong thời gian ngắn (ví dụ cấu hình logger `org.springframework.security` ở `DEBUG` hoặc `TRACE` tùy nhu cầu/phiên bản) để quan sát filter chain nào được chọn và các quyết định bảo mật.

Không bật debug nhạy cảm vô thời hạn trên production; log có thể chứa chi tiết request/danh tính. Che token/cookie, giới hạn retention và đảm bảo môi trường dùng dữ liệu giả. Chẩn đoán runtime nên đối chiếu **cùng build, profile, URL và HTTP method** với mã đang review.

## 11. Bài toán khó: khi SAST và DAST có vẻ trái ngược nhau

### Tình huống A — SAST thấy `hasRole("ADMIN")` nhưng người thường đọc được báo cáo

**Có thể do:** chain chứa rule admin không được chọn, `@Order` bị chain rộng bắt trước, `permitAll` đứng trước rule admin, hoặc admin route thực tế khác mẫu matcher.

**Cách điều tra:** lưu request/response của user thường và admin trên staging; xác nhận endpoint, URL, method, build; lập bảng chain first-match; kiểm tra `hasRole` mapping và any fallback; sửa rồi chạy cả static check và API regression.

### Tình huống B — SAST báo thiếu authorization trong controller nhưng test runtime từ chối đúng

**Có thể do:** filter chain hoặc method security ở service kiểm soát request mà SAST không mô hình hóa được. **Chưa đủ để đóng cảnh báo** chỉ vì nhận 403 ở một ca: kiểm tra user đúng role, dữ liệu không thay đổi, route khác/HTTP method khác không bypass, quyền theo object được thực thi.

Kết luận có thể là `FALSE_POSITIVE` với bằng chứng đầy đủ, hoặc `INCONCLUSIVE` nếu scanner/test chưa bao phủ.

### Tình huống C — API trả 403 cho tất cả POST sau thay đổi bảo mật

**Có thể do:** CSRF protection, CORS, session hết hạn hoặc role chứ chưa chắc là lỗi “admin guard”. Kiểm tra mã status, thông điệp, flow và loại credential. Với session browser, thử đúng CSRF token; với API token, xem threat model trước khi quyết định cấu hình.

### Tình huống D — Security chain trong code đúng nhưng staging không áp dụng

**Có thể do:** `@Profile`, `@ConditionalOnProperty`, bean khác được kích hoạt, servlet/management path riêng, route của reverse proxy không giống local path, hoặc bản deploy không cùng commit. Phải đối chiếu **cấu hình thực tế và đường mạng** trước khi đánh giá.

### Tình huống E — Custom filter không thấy chạy ở endpoint cần bảo vệ

**Có thể do:** request không chọn chain chứa filter, `shouldNotFilter` trả true, filter đăng ký ở một dispatcher khác, hoặc filter bean bị chạy ngoài chain với thứ tự không đúng. Xem cấu hình container và chain; kiểm tra logging/test để xác nhận điểm nào bị bỏ qua.

## 12. Đưa rà soát Spring Security vào CI/CD

Một pipeline kết hợp phân tích nguồn và hành vi cần có các bước:

```mermaid
flowchart TD
    A["Pull request / commit"] --> B["SAST Semgrep/CodeQL\nSecurityConfig, filters, controllers"]
    A --> C["Kiểm tra build/profiles\nbean & route inventory"]
    B --> D["Triage cấu hình nghi ngờ"]
    C --> E["Integration tests\nchain, role, method, object"]
    D --> E
    E --> F["Deploy staging cô lập"]
    F --> G["DAST/API test nhiều user\nZAP + kịch bản BOLA/IDOR"]
    G --> H["Đối chiếu ma trận route-chain-role"]
    H --> I["Quality gate + evidence\nsửa và kiểm tra lại"]
```

### 12.1. Đầu ra nên lưu

| Nhóm bằng chứng | Nội dung |
|---|---|
| **Source** | Commit, Spring Boot/Security version, module, file config, source và generated routes |
| **Chain inventory** | Danh sách `SecurityFilterChain`, `@Order`, `securityMatcher`, filter riêng và fallback |
| **Authorization matrix** | Route + method + identity/role + tenant/object + expected result |
| **SAST** | Rule/query ID, file/dòng, lý do cảnh báo, triage và phiên bản công cụ |
| **Runtime** | Build/profile, request/response đã redact, trace liên quan chain, dữ liệu trước/sau |
| **Coverage** | Những route/role/dispatcher chưa kiểm tra và lý do |
| **Resolution** | Owner, bản sửa, kết quả chạy lại và ngoại lệ có thời hạn nếu cần |

### 12.2. Quality gate có ý nghĩa

Có thể yêu cầu:

1. Các chain có phạm vi rõ; không có đường nhạy cảm bị bỏ ngoài tất cả chain khi chính sách yêu cầu Spring Security bảo vệ.
2. Không có rule `permitAll` quá rộng hoặc `ignoring` nhạy cảm **chưa được triage**.
3. Có test âm và dương cho admin, user thường, anonymous và ít nhất hai tenant đối với API có dữ liệu khách hàng.
4. Phân biệt 401/403 do authentication, authorization, CSRF và CORS theo ngữ cảnh.
5. Test kiểm tra **side effect** của lệnh sửa/xóa, không chỉ status.
6. SAST thực sự quét mã config, custom filters, controller/service và dependency liên quan; mọi lỗi scan/extraction được báo rõ.
7. Cảnh báo nghiêm trọng mới đã được xác minh hoặc được xử lý theo chính sách trước release.

**Không coi job xanh hoặc “0 findings” là bảo đảm mọi route đã được bảo vệ.** Tương tự, ZAP baseline không tự kiểm tra đủ logic phân quyền; những ca nhiều danh tính/tài nguyên phải do team thiết kế.

## 13. Bài tập thực hành

### Bài 1 — Hai chain bị đảo thứ tự

Cho:

```java
@Bean
@Order(1)
SecurityFilterChain publicChain(HttpSecurity http) throws Exception {
    http.securityMatcher("/**")
        .authorizeHttpRequests(a -> a.anyRequest().permitAll());
    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain adminChain(HttpSecurity http) throws Exception {
    http.securityMatcher("/admin/**")
        .authorizeHttpRequests(a -> a.anyRequest().hasRole("ADMIN"));
    return http.build();
}
```

**Câu hỏi:** `GET /admin/users` đi vào chain nào? Rule admin có được áp dụng không?

**Đáp án định hướng:** Chain `publicChain` tại `@Order(1)` khớp `/**` trước và được chọn, nên chain admin phía sau không được lựa chọn cho request này. Đặt chain admin ưu tiên cao và có fallback an toàn; chạy test anonymous/user/admin để xác minh.

### Bài 2 — `anyRequest().denyAll()` có bảo vệ toàn ứng dụng?

```java
@Bean
SecurityFilterChain api(HttpSecurity http) throws Exception {
    http.securityMatcher("/api/**")
        .authorizeHttpRequests(a -> a.anyRequest().denyAll());
    return http.build();
}
```

**Câu hỏi:** Có thể nói `/internal/export` đã bị Spring Security chặn không?

**Đáp án định hướng:** Không thể chỉ từ cấu hình này. `anyRequest` chỉ áp dụng trong chain `/api/**`. Nếu không có chain khác khớp `/internal/export`, đường đó không được Spring Security bảo vệ. Kiểm tra toàn bộ chain và runtime, bổ sung fallback hoặc chain cụ thể theo chính sách.

### Bài 3 — Phân biệt authentication với BOLA

Một endpoint `GET /api/orders/{id}` được cấu hình `authenticated()`. User Alpha đọc được đơn Alpha và cũng đọc được đơn Beta.

**Câu hỏi:** Đã có bộ lọc xác thực thì vì sao vẫn lỗi?

**Đáp án định hướng:** Authentication xác minh danh tính; `authenticated()` không xác minh owner/tenant của đơn. Phải kiểm tra quyền trên đối tượng ở service/repository hoặc policy layer và test hai user/tenant với fixture rõ ràng.

### Bài 4 — Có thể đóng alert `csrf().disable()` không?

Ứng dụng có API dùng bearer token và giao diện web dùng session cookie. SAST báo `csrf().disable()` trong một chain `/api/**`.

**Yêu cầu:** Xác định chain bao phủ những route nào, loại credential dùng trên từng route, API có cookie hay credential tự động không, đường UI có chain riêng không. Chỉ sau đó mới phân loại cảnh báo phù hợp; không lấy “đây là REST” làm bằng chứng đủ để tắt CSRF.

### Bài 5 — Thiết kế ma trận test

Hãy tạo bảng có ít nhất tám ca cho `/api/public/info`, `/api/admin/reports`, `/api/orders/{id}` và `/internal/export`; dùng anonymous, viewer, admin và user của tenant khác. Với mỗi ca ghi:

```text
Case ID | HTTP method + path | Identity | Tenant + resource
Expected chain | Expected authorization | Actual status/body
Side effect check | Build/profile | Evidence
```

Thêm một ca CORS preflight và một ca POST dùng session thiếu CSRF token nếu ứng dụng dùng loại xác thực đó. Phải chạy cả positive và negative; chỉ kết luận theo route/method/identity đã kiểm chứng.

### Bài 6 — Tìm nguồn false positive

Semgrep báo controller thiếu `hasRole`, nhưng service có `@PreAuthorize` và ứng dụng bật `@EnableMethodSecurity`.

**Câu hỏi:** Cần những bằng chứng nào để kết luận false positive?

**Gợi ý:** Method được gọi qua proxy Spring được quản lý, annotation có hiệu lực trên implementation thực, policy kiểm tra đúng đối tượng và role, không có đường bypass, test phân quyền với hai mức quyền và dữ liệu xác thực. Nếu chưa chứng minh đủ, đánh dấu `INCONCLUSIVE`.

## 14. Checklist khi rà soát Spring Security

- [ ] Đã chốt phiên bản Spring Boot/Spring Security, loại ứng dụng Servlet hay WebFlux, commit/build và profile.
- [ ] Đã tìm **mọi** bean `SecurityFilterChain`, `WebSecurityCustomizer` và các custom filter trong phạm vi source.
- [ ] Đã ghi `@Order` và `securityMatcher` của từng chain, xác nhận chain nào khớp trước.
- [ ] Có fallback hoặc thiết kế tương đương để không bỏ rơi đường nhạy cảm ngoài phạm vi bảo vệ dự kiến.
- [ ] Đã phân biệt `securityMatcher` với `requestMatchers` và phạm vi `anyRequest` của từng chain.
- [ ] Đã xem thứ tự các authorization rules, nhất là `permitAll` trước rule có quyền cao.
- [ ] Đã phân biệt `ignoring()` với `permitAll()`; có lý do rõ cho các đường không đi qua Spring Security.
- [ ] Đã đối chiếu route + HTTP method, context path, management endpoints và proxy rewrite.
- [ ] Đã xem vai trò/authority, nguồn xác thực token, JWT validation và mapping quyền.
- [ ] Đã xác minh method security được bật, proxy/interceptor hoạt động và không có đường gọi bypass.
- [ ] Đã xác minh kiểm soát quyền ở cấp đối tượng/tenant ngoài `authenticated()`.
- [ ] Đã kiểm tra custom filter registration, thứ tự chạy, `shouldNotFilter` và dispatcher mapping.
- [ ] Đã xem rủi ro filter chạy hai lần do vừa đăng ký container vừa thêm vào Spring Security.
- [ ] Đã đánh giá CSRF theo loại credential, CORS preflight và các endpoint do security filter cung cấp.
- [ ] Đã dùng SAST để khoanh vùng cấu hình nguy hiểm nhưng **không tự kết luận** lỗ hổng từ một pattern.
- [ ] Có Spring Security Test/MockMvc và DAST/API test với anonymous, user, admin, nhiều tenant khi cần.
- [ ] Test xác minh cả response và side effect, có ca dương để phát hiện trường hợp mọi request đều bị từ chối.
- [ ] Đã lưu cấu hình, ma trận route-chain-role, kết quả scan, test và triage theo đúng build.
- [ ] Đã phân loại false positive, true positive, inconclusive và coverage gap; không xem `0 alert` là an toàn tuyệt đối.

**Kết luận:** Trong Spring Security, việc có filter không quan trọng bằng **filter chain nào được chọn cho request cụ thể, quy tắc quyền nào có hiệu lực trong chain đó và kiểm soát nghiệp vụ có được thực hiện đúng không**. Rà soát hiệu quả cần xem `FilterChainProxy`, `securityMatcher`, `requestMatchers`, `@Order`, custom filters và method authorization **cùng một bản đồ route–role–resource**. SAST như Semgrep/CodeQL giúp tìm cấu hình đáng nghi; Spring Security Test và DAST/API test trên staging cung cấp bằng chứng runtime. Kết hợp cả hai với kiểm tra phạm vi và hồi quy CI/CD mới giúp giảm bỏ sót lỗ hổng lẫn cảnh báo sai.

## Tài liệu tham khảo chính thức

- [Spring Security – Java Configuration và nhiều SecurityFilterChain](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html).
- [Spring Security – Servlet Architecture, FilterChainProxy và custom filters](https://docs.spring.io/spring-security/reference/servlet/architecture.html).
- [Spring Security – Authorize HttpServletRequests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html).
- [Spring Security – Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html).
- [Spring Security – CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html) và [CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html).
- [Spring Security – Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html).
- [Semgrep Documentation](https://semgrep.dev/docs/) và [CodeQL Documentation](https://codeql.github.com/docs/).
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html), [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) và [ZAP Documentation](https://www.zaproxy.org/docs/).

