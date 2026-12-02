# Kết hợp hoặc tách bảo mật container với Spring Security

Apache Tomcat và Spring Security đều có khả năng tham gia xác thực và phân quyền một ứng dụng Java web, nhưng chúng **không phải hai lớp thay thế nhau hoàn toàn**. Tomcat triển khai cơ chế bảo mật do Jakarta Servlet quy định, với `security-constraint`, `login-config`, `Realm` và các Authenticator của container. Spring Security triển khai phần lớn cơ chế của mình trong chuỗi Servlet Filter bên trong web application, với `SecurityFilterChain`, `Authentication`, `SecurityContext` và `AuthorizationManager`.

Khi vận hành Tomcat, một cấu hình sai giữa hai lớp có thể tạo ra những triệu chứng khó hiểu: trình duyệt bị hỏi mật khẩu hai lần; Tomcat trả 401 trước khi filter Spring chạy; người dùng được Tomcat xác thực nhưng Spring vẫn coi là anonymous; tài khoản có vai trò `admin` trong Realm nhưng lại không có authority `ROLE_ADMIN`; hoặc một URL được mở ở web.xml dù ứng dụng tưởng rằng Spring Security bảo vệ nó.

Bài học này giải thích cách chọn **một chủ sở hữu rõ ràng cho xác thực**, khi nào nên dùng bảo mật do container quản lý, khi nào nên giao cho Spring Security, và cách phối hợp có kiểm soát theo mô hình pre-authentication nếu hệ thống đã có Realm/SSO phía container. Các ví dụ hướng đến Tomcat 11, Jakarta Servlet 6.1 và các phiên bản Spring Security hiện đại dùng `SecurityFilterChain`. Với nhánh Tomcat hoặc Spring Security khác, cần kiểm tra tương thích Java/Servlet và API cấu hình trước khi áp dụng.

## 1. Tách xác thực, phân quyền và bảo vệ request

Ba câu hỏi thường bị gộp vào một:

1. **Authentication — xác thực:** Ai đang gửi request? Danh tính được chứng minh bằng mật khẩu, phiên SSO, chứng chỉ mTLS hoặc token nào?
2. **Authorization — phân quyền:** Danh tính đó được phép thực hiện hành động nào đối với tài nguyên cụ thể?
3. **Request security — bảo vệ request:** Có bắt buộc HTTPS, cần CSRF token, header bảo mật, quản lý session fixation và xử lý lỗi 401/403 hay không?

Tomcat và Spring Security có phạm vi như sau:

| Năng lực | Tomcat / Jakarta Servlet | Spring Security |
|---|---|---|
| Xác thực dựa trên container | `Realm` và Authenticator theo `login-config` | Có thể dùng danh tính container theo pre-authentication |
| Chính sách URL | `security-constraint` trong `web.xml` hoặc annotations Servlet | `authorizeHttpRequests` trong `SecurityFilterChain` |
| Danh tính hiện tại | `request.getUserPrincipal()`, `getRemoteUser()` | `SecurityContextHolder` và `Authentication` |
| Vai trò | `request.isUserInRole()` với role của Realm | `GrantedAuthority`, `hasRole`, `hasAuthority` |
| Authentication flow | BASIC, FORM, CLIENT-CERT, DIGEST và cơ chế container hỗ trợ | Form login, HTTP Basic, OAuth2/OIDC, bearer token, pre-authentication... |
| Phân quyền tầng service | Không phải mô hình chính của Servlet constraints | `@PreAuthorize` và authorization ở method/service |
| CSRF/session fixation | Servlet API và một số khả năng/tính năng container | Các cơ chế protection tích hợp cho luồng browser |
| Phạm vi cấu hình | Container/Host/Context và deployment descriptor | Cấu hình Spring của từng ứng dụng |

Đây là so sánh về trách nhiệm, không phải khẳng định Tomcat chỉ có một cách bảo vệ hay Spring Security luôn bắt buộc phải dùng. Với ứng dụng đơn giản, Servlet security có thể đủ. Với ứng dụng có API token, nhiều nguồn danh tính, quyền nghiệp vụ động hoặc method security, Spring Security thường phù hợp hơn.

## 2. Thứ tự bảo mật trong đường đi của request

Trong một WAR chạy trên Tomcat, request trước hết đi qua Connector và các thành phần Catalina để xác định Host, Context và Servlet mapping. Nếu `web.xml` có security constraint yêu cầu container authentication, Tomcat có thể thực thi chính sách này qua Authenticator/Realm **trước khi** request được chuyển tới Servlet Filter của ứng dụng.

Khi request vào ứng dụng có Spring Security, Servlet Filter container đăng ký sẽ dẫn request tới `DelegatingFilterProxy`, rồi `FilterChainProxy` chọn một `SecurityFilterChain` phù hợp. Một chuỗi Spring có thể kiểm tra authentication, CSRF, session và authorization trước khi vào Controller/Servlet.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant T as Tomcat Connector
    participant C as Catalina & Authenticator
    participant R as Tomcat Realm
    participant F as Servlet FilterChain
    participant S as Spring Security
    participant A as App Servlet/Controller

    U->>T: HTTPS request
    T->>C: Chọn Host, Context, URL
    opt Có container security-constraint
        C->>R: Xác thực và kiểm tra role
        R-->>C: Principal và quyền hoặc bị từ chối
    end
    alt Container cho phép request
        C->>F: Tiếp tục vào ứng dụng
        F->>S: DelegatingFilterProxy / FilterChainProxy
        S->>S: Authentication, CSRF, authorization
        alt Spring cho phép
            S->>A: Thực thi Controller/Servlet
            A-->>U: HTTP response
        else Spring từ chối
            S-->>U: 401, 403 hoặc redirect login
        end
    else Container từ chối
        C-->>U: 401, 403 hoặc redirect login
    end
~~~

Sơ đồ là logic khái quát, không thể hiện mọi Valve, wrapper, dispatcher type hoặc xử lý async/error. Điểm cốt lõi: **một request bị chặn ở Tomcat không thể được Spring Security “cho qua” sau đó**, vì ứng dụng chưa có cơ hội xử lý.

Ngược lại, khi Tomcat cho phép request tới Servlet nhưng Spring chặn, `web.xml` không tự sửa được quyết định Spring. Khi cả hai lớp cùng bảo vệ một URL, request phải thỏa **cả hai** chính sách. Điều này có thể hữu ích như defense in depth, nhưng sẽ gây khó kiểm soát nếu không có hợp đồng danh tính và vai trò chung.

## 3. Container-managed security: Realm và security-constraint

**Container-managed security (CMS)** dùng các cơ chế của Servlet specification để khai báo tài nguyên được bảo vệ. Trong Tomcat, `Realm` là thành phần tra cứu người dùng, thông tin xác thực và roles. Realm có thể gắn ở cấp `Engine`, `Host` hoặc `Context`; Realm ở cấp cha được kế thừa nếu cấp con không cấu hình thay thế.

Các Realm thường gặp gồm:

- `UserDatabaseRealm`: danh tính từ tài nguyên UserDatabase, thường dựa trên `conf/tomcat-users.xml`.
- `DataSourceRealm`: tra cứu thông tin người dùng/role qua JDBC DataSource.
- `JNDIRealm`: tích hợp thư mục LDAP.
- `CombinedRealm`: thử lần lượt nhiều Realm.
- `LockOutRealm`: kết hợp Realm và hạn chế brute-force bằng khóa tạm theo điều kiện.
- Các custom Realm phục vụ mô hình danh tính riêng của tổ chức.

Tomcat 11 vẫn mô tả `JAASRealm`, nhưng tài liệu hiện hành đánh dấu nó đã **deprecated** và dự kiến loại bỏ ở Tomcat 12. Vì vậy, không nên chọn JAASRealm làm thiết kế mới dài hạn mà không có kế hoạch migration.

### Khai báo bảo vệ URL trong WEB-INF/web.xml

Giả sử muốn chỉ người có vai trò `OPS` truy cập mọi HTTP method dưới `/ops/*`:

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Ops area</web-resource-name>
        <url-pattern>/ops/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>OPS</role-name>
    </auth-constraint>
    <user-data-constraint>
        <transport-guarantee>CONFIDENTIAL</transport-guarantee>
    </user-data-constraint>
</security-constraint>

<login-config>
    <auth-method>BASIC</auth-method>
    <realm-name>Operations</realm-name>
</login-config>

<security-role>
    <role-name>OPS</role-name>
</security-role>
~~~

Đặt các phần tử trong `<web-app>` theo schema Jakarta Servlet phù hợp, ví dụ Servlet 6.1 cho Tomcat 11. Không giới hạn chỉ `GET` bằng `<http-method>GET</http-method>` nếu còn cần bảo vệ POST, PUT, DELETE. Thiếu coverage HTTP method là lỗi phân quyền nghiêm trọng.

Các thành phần có chức năng riêng:

- `web-resource-collection` xác định URL pattern và các method nếu khai báo.
- `auth-constraint` xác định role được truy cập. Không có `auth-constraint` khác với một `auth-constraint` rỗng (có thể mang nghĩa cấm truy cập).
- `user-data-constraint` kiểm soát yêu cầu transport, như `CONFIDENTIAL`.
- `login-config` chọn cách xác thực; trong ví dụ là HTTP Basic.
- `security-role` khai báo tên role ứng dụng sử dụng.

HTTP Basic gửi thông tin xác thực theo cơ chế HTTP header, **không mã hóa mật khẩu chỉ nhờ Base64**. Phải dùng HTTPS khi truy cập qua mạng không tin cậy, kể cả khi có proxy ở phía trước.

### Cấu hình Realm ở cấp Tomcat

Ví dụ phần tử Realm đặt trong `server.xml` dưới Host hoặc Engine (cần có tài nguyên `UserDatabase` đã cấu hình):

~~~xml
<Realm className="org.apache.catalina.realm.LockOutRealm">
    <Realm className="org.apache.catalina.realm.UserDatabaseRealm"
           resourceName="UserDatabase" />
</Realm>
~~~

Đây là cấu hình minh họa, **không phải giải pháp user store production mặc định**. Không đặt mật khẩu thật trong tài liệu hay Git; dùng chính sách mật khẩu, credential hashing và nguồn user được quản trị phù hợp. Nếu cần LDAP hoặc DataSourceRealm, cấu hình connection và credential qua kênh bí mật của môi trường.

Với một Host chứa nhiều WAR, Realm ở cấp Host/Engine có thể ảnh hưởng nhiều ứng dụng. Mặt khác, `web.xml` của một WAR không tự động tạo nguồn danh tính tương ứng. Tài liệu Realm và deployment phải được kiểm tra cùng nhau.

### Quyền qua Servlet API

Khi chính Tomcat xác thực, ứng dụng có thể dùng:

~~~java
java.security.Principal user = request.getUserPrincipal();
boolean ops = request.isUserInRole("OPS");

if (user == null || !ops) {
    response.sendError(HttpServletResponse.SC_FORBIDDEN);
    return;
}
~~~

Chỉ minh họa API; không dùng kiểm tra thủ công này để thay toàn bộ security-constraint trên những endpoint khác. Nên để chính sách có một nguồn rõ ràng và kiểm thử mọi URL/method.

## 4. Spring Security: bảo mật được cấu hình trong ứng dụng

Ở mô hình Spring Security làm chủ, Tomcat vẫn phải bảo vệ hạ tầng (Connector, TLS, session cookie, manager/host-manager, network), nhưng **không khai báo container login-config hoặc security-constraint chồng lên cùng các route mà Spring quản lý**, trừ khi có chủ đích rõ ràng.

Spring Security dùng chuỗi:

~~~text
Servlet Filter registration
    -> DelegatingFilterProxy ("springSecurityFilterChain")
        -> FilterChainProxy
            -> SecurityFilterChain đầu tiên khớp request
                -> Authentication filters
                -> SecurityContext
                -> CSRF/session/header/authorization filters
                    -> Servlet, DispatcherServlet, Controller
~~~

`DelegatingFilterProxy` nối vòng đời Servlet container với Spring Bean; `FilterChainProxy` thực thi các Spring Security filter. Một ứng dụng có thể định nghĩa nhiều `SecurityFilterChain` để bảo vệ API và giao diện browser khác nhau; **chỉ chain đầu tiên khớp** được dùng cho request.

### Ví dụ Spring Security cho ứng dụng web

Ví dụ Java configuration khi Spring Security được khởi tạo đúng trong Spring ApplicationContext:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class SecurityConfiguration {
    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/assets/**", "/login").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults());

        return http.build();
    }
}
~~~

Đây là ví dụ cấu hình policy; không tự chứa cấu hình `UserDetailsService`, `AuthenticationProvider` hoặc nơi lưu user. Dự án thực tế phải cung cấp phương thức xác thực phù hợp (database, LDAP, OIDC...). Với Spring Boot, cơ chế đăng ký filter thường do auto-configuration thực hiện. Với WAR Spring Framework không dùng Boot, cần đăng ký Spring Security filter đúng một lần, chẳng hạn qua `AbstractSecurityWebApplicationInitializer` hoặc cấu hình Servlet được hỗ trợ.

Các ý quan trọng:

- `requestMatchers` xét URL theo mô hình matcher của phiên bản Spring Security đang dùng; phải hiểu ảnh hưởng servlet path và request dispatcher.
- `permitAll` cho phép truy cập URL nhưng vẫn giữ các Spring security filters khác để áp dụng headers và protection phù hợp; thường an toàn hơn bỏ qua filter hoàn toàn.
- `hasRole("ADMIN")` theo convention Spring mặc định đối chiếu authority `ROLE_ADMIN`.
- `@EnableMethodSecurity` cho phép policy ở service layer, không chỉ URL.
- `anyRequest().authenticated()` là quy tắc chốt; không nên để chain thiếu nhánh kiểm soát mặc định.

Không thêm ví dụ `<security-constraint>` yêu cầu BASIC trong `web.xml` rồi cho Spring form login cùng URL, vì user có thể bị Tomcat challenge trước khi thấy trang login do Spring tạo.

### Phân quyền ở method/service

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class ReportService {
    @PreAuthorize("hasAuthority('report:read')")
    public Report findForCurrentUser(String reportId) {
        // Còn phải kiểm tra quyền trên dữ liệu/report cụ thể.
        return loadAuthorizedReport(reportId);
    }
}
~~~

Ví dụ là skeleton; `Report`, `loadAuthorizedReport` phải do ứng dụng hiện thực. Method security hoạt động với Spring-managed bean và các invocation đi qua proxy/AOP thích hợp. Đừng coi `@PreAuthorize` như một phép kiểm tra chắc chắn trên mọi internal self-invocation hoặc trên đối tượng do `new` tạo không qua Spring.

## 5. Ba phương án kiến trúc

Thay vì “bật cả hai cho an toàn”, hãy chọn một trong các phương án rõ ràng:

| Phương án | Chủ sở hữu danh tính | Chủ sở hữu phân quyền chính | Khi nào phù hợp |
|---|---|---|---|
| A. Container-only | Tomcat Realm/Authenticator | `web.xml`, Servlet API và chính sách container | WAR truyền thống, BASIC/FORM/CLIENT-CERT, policy URI/role đơn giản |
| B. Spring Security-only | AuthenticationManager/provider hoặc OAuth2/OIDC/JWT trong Spring | Spring `SecurityFilterChain` và method security | Ứng dụng Spring hiện đại, API và quyền nghiệp vụ phức tạp |
| C. Container auth + Spring pre-auth | Tomcat hoặc SSO tích hợp container | Spring kiểm tra authority nghiệp vụ sau khi nhận Principal đã xác thực | Đã có Realm, SSO/mTLS ở lớp container cần tái sử dụng |

Cũng có thể tách các ứng dụng thành WAR/Context riêng: ví dụ `/internal-tools` dùng container BASIC với Realm, còn `/shop` dùng Spring Security. Khi đó chính sách ít giao nhau hơn. Nhưng cần cấu hình chính xác Host/Context, không mặc định Realm được chia sẻ đồng nghĩa session và Spring SecurityContext được chia sẻ.

### Tiêu chí ra quyết định

Nên cân nhắc:

- Hệ thống hiện tại có phụ thuộc Tomcat Realm hoặc external SSO không?
- Có cần OAuth2 login, OIDC, bearer JWT hoặc nhiều API clients không?
- Có cần quyền dựa trên owner/tenant, resource cụ thể hay chỉ role tĩnh?
- Có cần tách identity lifecycle khỏi deployment của WAR?
- Ai vận hành password policy, MFA, certificate, session và audit?
- Có chấp nhận triển khai custom bridge giữa Tomcat Principal và Spring Authentication không?
- Rủi ro downtime và migration hiện tại có chấp nhận được không?

Phương án ít thành phần hơn thường dễ vận hành nếu đáp ứng đầy đủ chính sách. Defense in depth có giá trị khi hai lớp có **trách nhiệm khác nhau và được kiểm thử**, không phải khi hai lớp cùng hiển thị hai form login.

## 6. Kết hợp container authentication với Spring pre-authentication

Đây là kịch bản kết hợp có mục đích:

1. Tomcat xác thực người dùng qua Realm, chẳng hạn LDAP-backed Realm hoặc CLIENT-CERT.
2. Tomcat gắn thông tin đã xác thực vào request, cho phép Servlet gọi `getUserPrincipal()` và `isUserInRole()`.
3. Spring Security sử dụng **pre-authentication filter** để chuyển Principal đã được container xác nhận thành `Authentication` trong `SecurityContext`.
4. Spring nạp quyền nghiệp vụ riêng (nếu cần) và quyết định cho phép URL/service method.

~~~mermaid
flowchart TD
    A["Request với session/certificate/credential"] --> B["Tomcat Authenticator + Realm"]
    B -->|"Không xác thực"| X["401/403 hoặc redirect login"]
    B -->|"Đã xác thực"| C["Request.getUserPrincipal()"]
    C --> D["Spring J2eePreAuthenticatedProcessingFilter"]
    D --> E["PreAuthenticatedAuthenticationProvider"]
    E --> F["UserDetailsService hoặc map container roles"]
    F --> G["Spring SecurityContext"]
    G --> H["authorizeHttpRequests / @PreAuthorize"]
    H -->|"Cho phép"| I["Controller/Service"]
    H -->|"Từ chối"| J["403 hoặc response theo entry point"]
~~~

Spring Security cung cấp `J2eePreAuthenticatedProcessingFilter` để lấy danh tính từ Servlet request. Bộ `PreAuthenticatedAuthenticationProvider` có thể dùng `AuthenticationUserDetailsService` để nạp quyền; nếu muốn map container roles, có `J2eeBasedPreAuthenticatedWebAuthenticationDetailsSource` cùng `Attributes2GrantedAuthoritiesMapper`.

**Đây không phải tự động bật khi thêm Spring Security dependency.** Phải đăng ký filter và provider đúng thứ tự, quy định trust boundary, kiểm thử role mapping và phiên làm việc. Đọc API/guide tương ứng phiên bản Spring Security trước khi triển khai bridge thực tế.

### Điều kiện bắt buộc của một bridge tin cậy

- Spring chỉ tin `getUserPrincipal()` đã được Tomcat xác thực, không lấy username từ query parameter hoặc header client tự gửi.
- Nếu lấy role từ container, danh sách mappable roles và mapping sang `GrantedAuthority` phải được định nghĩa tường minh.
- Nếu lấy role từ database ứng dụng, xác định chính sách cập nhật/thu hồi quyền và cache.
- Trường hợp Principal null hoặc provider không tìm thấy user phải **fail closed**: không biến thành user có quyền mặc định.
- Một thay đổi Principal ở Tomcat hoặc sau re-authentication phải có chiến lược cập nhật Spring SecurityContext, không giữ danh tính cũ vô thời hạn.
- Nếu muốn Spring dùng session, phải kiểm soát cả vòng đời HttpSession của container và nơi lưu SecurityContext.

Không tạo một `Authentication` đã được đánh dấu authenticated chỉ vì có request header `X-User`. Kẻ tấn công có thể giả mạo header nếu proxy không loại bỏ và ghi lại header đó trên mọi đường vào. Pre-authentication chỉ an toàn khi **lớp trước thật sự xác thực** và backend không có đường bypass.

## 7. Bản đồ Principal, role và authority

Tomcat Realm và Spring Security dùng các khái niệm tương ứng nhưng khác hình thức biểu diễn:

| Tomcat / Servlet | Spring Security | Lưu ý |
|---|---|---|
| `java.security.Principal` | `org.springframework.security.core.Authentication` | `Authentication` cũng là một Principal, nhưng không đồng nghĩa dữ liệu nguồn của Realm |
| `getUserPrincipal()` | `SecurityContextHolder.getContext().getAuthentication()` | Nếu Spring request wrapper đang áp dụng, phương thức Servlet có thể phản ánh Spring Authentication |
| `isUserInRole("OPS")` | `hasRole("OPS")` | Spring mặc định tìm authority `ROLE_OPS`; phải map đúng |
| Container role `OPS` | GrantedAuthority `ROLE_OPS` | Tên không tự khớp nếu không có bước mapping |
| Realm credential/principal cache | Spring SecurityContext/session repository | Hai vòng đời khác nhau; không mặc định đồng bộ |

Spring Security tích hợp với Servlet API bằng request wrapper; trong một request đã đi qua Spring Security, `getUserPrincipal()` và `isUserInRole()` có thể phản ánh `Authentication` và authorities của Spring. Điều đó **không chứng minh Tomcat Realm đã thay đổi role** hoặc rằng Servlet container và Spring dùng chung một nơi lưu quyền.

Ví dụ bridge role:

~~~text
Tomcat role:        OPS
       ↓ trusted mapping
Spring authority:  ROLE_OPS
       ↓ hasRole("OPS")
Spring decision:   Granted
~~~

Nếu ứng dụng cần permission chi tiết hơn như `invoice:approve`, map chúng thành `GrantedAuthority` phù hợp với chính sách ứng dụng; không cố nhét mọi quyền theo từng hóa đơn vào global Realm role.

## 8. Khi nào nên tách thay vì kết hợp?

### Tách theo web application

Một Tomcat instance có thể chạy các Context khác nhau:

~~~text
Tomcat
├── /ops-console/   -> security-constraint + Tomcat Realm
└── /shop/          -> Spring Security filter chain
~~~

Ưu điểm:

- Mỗi WAR có một mô hình authentication rõ ràng.
- Mỗi ứng dụng có bộ endpoint, role và error handling riêng.
- Dễ di chuyển `/shop` sang Spring Security/OIDC mà ít đụng tới ứng dụng legacy.

Lưu ý: Realm Engine/Host có thể vẫn được cấu hình chung, nhưng `/shop` không nhất thiết sử dụng Realm chỉ vì nó tồn tại. Mặt khác, role quản trị `manager-gui` hoặc `admin-gui` dành cho Tomcat Manager/Host Manager **không nên tái sử dụng** làm quyền nghiệp vụ trong ứng dụng.

### Tách theo URL trong cùng WAR

Có thể để `/legacy/*` dùng container constraint, còn `/api/*` dùng Spring Security, nhưng cần cực kỳ thận trọng:

- URL patterns của container và các requestMatchers của Spring phải được kiểm kê trên **mọi HTTP method**.
- Mỗi policy phải có default-deny phù hợp với vùng trách nhiệm của nó.
- Không vô tình để một Filter/Controller dùng Principal từ cơ chế khác mà không kiểm tra.
- Những path chung như `/login`, `/logout`, `/error`, assets, health endpoint và async dispatch phải được xử lý có chủ đích.

Tách thành Context riêng thường đơn giản hơn tách hai hệ thống xác thực trong cùng WAR, nhất là khi có session và SSO.

## 9. Session và cơ chế đăng nhập không tự đồng bộ

Tomcat tạo và quản lý `HttpSession`/`JSESSIONID`. Spring Security có thể dùng HttpSession để lưu `SecurityContext` nhưng không thay thế việc phát session ID ở tầng Servlet container.

Khi Tomcat FORM authentication hoạt động, container có lifecycle riêng để ghi nhớ đăng nhập và saved request. Khi Spring form login hoạt động, Spring có authentication/session lifecycle riêng. Nếu bật cả hai mà không có bridge, request có thể:

- được Tomcat cho qua nhưng Spring thấy anonymous;
- được Spring xác thực nhưng constraint Tomcat vẫn đòi login;
- có hai login page, hai logout behavior hoặc cookie/redirect không nhất quán;
- bị đăng xuất khỏi một hệ thống nhưng vẫn còn authenticated ở hệ thống còn lại.

### Session fixation, logout và CSRF

Khi dùng Spring Security cho đăng nhập dựa trên cookie/session:

- Theo mặc định trong môi trường Servlet 3.1+, Spring Security bảo vệ session fixation bằng đổi session ID khi authentication thành công.
- CSRF protection được bật mặc định cho các unsafe browser requests. Form login và logout cần tích hợp CSRF token đúng cách.
- Với CSRF được bật mặc định, logout qua Spring Security thường yêu cầu POST thay vì GET.
- Cấu hình cookie `Secure`, `HttpOnly`, `SameSite` và timeout của Tomcat phải đồng bộ với mô hình HTTPS, reverse proxy và login flow.
- Đăng xuất phải loại bỏ đúng authentication state (Spring SecurityContext, session, cookie và cả SSO state ở upstream nếu có yêu cầu).

Không tắt CSRF toàn bộ chỉ vì gặp response 403 trên form POST. Hãy xác định request đã gửi token hay chưa, token có còn hợp lệ không và endpoint có thật sự là stateless API sử dụng bearer token không. Với API dùng bearer token qua `Authorization` header và không dựa trên cookie tự động gửi, nguy cơ CSRF khác với browser session; quyết định tắt CSRF phải dựa trên threat model.

### Stateless API

Với REST API nhận JWT/bearer token, Spring Security thường được cấu hình làm resource server và có thể dùng session policy `STATELESS`. Trường hợp này thường **không nên** đồng thời yêu cầu Tomcat FORM login hoặc dùng session-based Realm trên cùng API.

`STATELESS` của Spring chỉ ảnh hưởng cách Spring Security quản lý phiên cho authentication. Nó không tự vô hiệu hóa khả năng ứng dụng hoặc Servlet/JSP khác tạo HttpSession, cũng không đảm bảo Tomcat Connector/Realm bỏ qua mọi session state.

## 10. Authentication, authorization và error response thuộc lớp nào?

Trong thiết kế kết hợp, cần xác định **lớp nào có trách nhiệm tạo response lỗi**:

| Lỗi | Lớp có thể tạo ra | Biểu hiện với client |
|---|---|---|
| Container BASIC chưa có credential | Tomcat Authenticator | 401 cùng `WWW-Authenticate` |
| Container FORM chưa đăng nhập | Tomcat Authenticator | Redirect tới login page container-managed |
| Có Principal nhưng thiếu role của `security-constraint` | Tomcat Authenticator/Realm | 403 |
| Spring cần đăng nhập | `AuthenticationEntryPoint` | 401 (API) hoặc redirect login (browser) |
| Spring Authentication đã có nhưng thiếu quyền | `AccessDeniedHandler` | Thường là 403 |
| CSRF token thiếu hoặc sai | Spring CSRF filter | Thường là 403 |
| Proxy không kết nối được Tomcat | Reverse proxy/load balancer | Có thể 502/503/504 |

Nếu Tomcat đã chặn request, Spring filter sẽ không có cơ hội chạy. Vì thế, đừng chỉ bật logging `org.springframework.security` rồi kết luận request không đến máy chủ. Hãy xem cả access log và container log.

Nếu error page của `web.xml` hoặc handler Spring MVC được dùng, cũng phải kiểm tra dispatcher type `ERROR`; một error dispatch có thể gặp chính sách Spring `authorizeHttpRequests` và bị từ chối thêm lần nữa. Cấu hình error handling phải tránh vòng lặp 401/403/redirect.

## 11. Đăng ký filter đúng một lần trên Tomcat

Spring Security chỉ bảo vệ được request nếu `FilterChainProxy` thực sự nằm trong Servlet filter chain của web application. Một nguyên nhân gây cảm giác “đã cấu hình security nhưng endpoint vẫn public” là filter chưa được đăng ký hoặc registration chỉ áp dụng cho một số URL/dispatcher.

### WAR Spring Framework không dùng Boot

Cấu hình Java thường dùng `AbstractSecurityWebApplicationInitializer` để đăng ký `DelegatingFilterProxy`. Một ứng dụng cũ dùng `web.xml` có thể khai báo (fragment trong `<web-app>`):

~~~xml
<filter>
    <filter-name>springSecurityFilterChain</filter-name>
    <filter-class>
        org.springframework.web.filter.DelegatingFilterProxy
    </filter-class>
</filter>

<filter-mapping>
    <filter-name>springSecurityFilterChain</filter-name>
    <url-pattern>/*</url-pattern>
    <dispatcher>REQUEST</dispatcher>
    <dispatcher>ASYNC</dispatcher>
    <dispatcher>ERROR</dispatcher>
</filter-mapping>
~~~

`DelegatingFilterProxy` tìm Spring Bean cùng tên, thường là `springSecurityFilterChain`, chứ không phải tự sinh authentication provider. Tùy kiến trúc ứng dụng, phải khởi tạo Spring root context và Spring Security configuration trước khi xử lý request.

Đây là **một lựa chọn đăng ký**. Không vừa thêm đoạn `web.xml`, vừa dùng `AbstractSecurityWebApplicationInitializer`, vừa để Spring Boot tự đăng ký filter. Đăng ký trùng có thể dẫn tới authentication lặp, CSRF check hai lần, logout không như mong đợi hoặc state bị xử lý sai.

Với Spring Boot WAR trên external Tomcat, cơ chế khởi tạo qua `SpringBootServletInitializer` và auto-configuration thường xử lý registration, nhưng vẫn cần kiểm tra bản build và các tùy chỉnh `FilterRegistrationBean`. Với Spring Boot executable JAR chạy embedded Tomcat, không sử dụng `web.xml` giống WAR truyền thống.

### Thứ tự và kiểu dispatch

Filter mapping và thứ tự Servlet filters có thể ảnh hưởng:

- Một Filter logging trước Spring thấy request chưa được Spring wrap.
- Một Filter phía sau Spring có thể thấy `getUserPrincipal()` của Spring Security.
- Luồng `ASYNC` hoặc `ERROR` cần dispatcher mapping phù hợp và cấu hình Spring kiểm soát authorization cho lần dispatch đó.
- `FORWARD`/`INCLUDE` cũng cần xem xét nếu ứng dụng dùng điều hướng nội bộ, nhưng không nên bật bừa tất cả dispatcher types rồi khiến error/forward đi vào chu kỳ redirect.

Thay đổi thứ tự Filter chỉ khi có lý do cụ thể và kiểm thử. Spring Security có thứ tự **nội bộ giữa các security filters**; việc tự chèn filter dùng `addFilterBefore`/`addFilterAfter` cần tuân theo vị trí của authentication, CSRF, authorization và exception translation.

## 12. Nhiều SecurityFilterChain: phân vùng URL nhưng không tạo lỗ hổng

Một ứng dụng có cả API và web UI có thể dùng hai chain với authentication khác nhau:

- `/api/**`: bearer token, không dùng form login.
- Những URL web còn lại: cookie session và form login.

Ví dụ định hướng cho Spring Security hiện đại:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class TwoChainsConfiguration {
    @Bean
    @Order(1)
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated()
            )
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults())
            );
        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain browser(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/assets/**").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults());
        return http.build();
    }
}
~~~

Ví dụ chưa đủ để chạy production: resource server cần cấu hình issuer/JWK verification và tiêu chí xác thực JWT; ứng dụng web cần nguồn user, CSRF integration và xử lý lỗi phù hợp. Với API không dựa trên cookie, cần xác định chính sách CSRF có cơ sở thay vì sao chép `csrf.disable()` tùy tiện.

**Quy tắc chọn chain:** `securityMatcher` chọn **chain** tham gia, còn `requestMatchers` bên trong chain chọn **authorization rule**. Chỉ **chain đầu tiên** khớp một request được chạy. Nếu chỉ khai báo `/api/**` mà bỏ quên fallback chain, những URL khác có thể không được Spring Security bảo vệ.

Đừng cho rằng một request không khớp chain sẽ bị mặc định chặn. Nó có thể đi thẳng tới ứng dụng nếu không có policy khác. Hãy có một catch-all chain với default-deny hoặc default-authenticated theo yêu cầu.

## 13. HTTPS, reverse proxy và ranh giới tin cậy

Trong production, request thường đi qua load balancer hoặc Apache HTTP Server/Nginx trước khi tới Tomcat. Authentication và authorization đúng trong code vẫn có thể gặp sự cố nếu Tomcat nhận sai thông tin scheme, host hoặc địa chỉ client.

~~~text
Client --HTTPS--> Reverse proxy --HTTP/AJP hoặc HTTPS nội bộ--> Tomcat
                              |
                              +-- Forwarded / X-Forwarded-* metadata
~~~

Những rủi ro phổ biến:

- Redirect login tạo URL `http://` dù client truy cập HTTPS, làm mất secure-cookie flow hoặc gây redirect loop.
- Cookie path/domain không khớp context path làm browser không gửi `JSESSIONID`.
- Client giả mạo `X-Forwarded-User` hay `X-Forwarded-Proto` và ứng dụng tin header không được proxy bảo vệ.
- Một đường truy cập trực tiếp tới Tomcat bỏ qua WAF, SSO hoặc IP ACL ở reverse proxy.
- Policy bảo vệ URL ở proxy khác với policy ở Tomcat vì URL rewrite, encoded slash hoặc normalization.

### RemoteIpValve và Forwarded header

Tomcat có `RemoteIpValve` để diễn giải thông tin client IP/protocol từ một số header proxy khi được cấu hình. Việc tin header chỉ an toàn nếu:

1. Backend chỉ nhận kết nối từ những proxy được phép.
2. Proxy loại bỏ hoặc ghi đè header do client tự cung cấp.
3. `internalProxies`/`trustedProxies` và tên header được cấu hình đúng topology.
4. Có kiểm thử đường truy cập trực tiếp, IPv6, nhiều hop và header trùng lặp.

Không đặt `X-Forwarded-User` thành danh tính đã được xác thực chỉ vì nó có mặt. Đó là dữ liệu do client có thể tạo, trừ khi toàn bộ đường đi và cơ chế tạo header được xác thực.

### TLS và transport-guarantee

Nếu dùng container security với `<transport-guarantee>CONFIDENTIAL</transport-guarantee>`, hãy đảm bảo Tomcat nhận chính xác scheme/proxy metadata và Connector có thông tin redirect phù hợp. Thử nghiệm login qua hostname công khai, không chỉ truy cập `localhost:8080`.

Với Spring Security, cần kiểm tra `requiresChannel`/HTTPS policy nếu ứng dụng tự áp dụng, forwarded header handling và secure cookie. Tuyệt đối không hạ HTTP sau login chỉ để khắc phục lỗi cookie; tiếp tục bảo vệ session cookie bằng HTTPS.

## 14. Phiên bản và khả năng tương thích

Tomcat 9, 10.1 và 11 khác nhau ở Servlet API và namespace. Spring Security phải tương thích với Spring Framework, Java baseline và container tương ứng.

| Runtime | Servlet API / namespace | Lưu ý khi dùng Spring Security |
|---|---|---|
| Tomcat 9.0.x | Servlet 4.0, `javax.servlet` | Ứng dụng và Spring stack cũ thuộc namespace `javax`; cần có kế hoạch nâng cấp |
| Tomcat 10.1.x | Jakarta Servlet 6.0, `jakarta.servlet` | Dùng Spring/Spring Security hỗ trợ Jakarta; không dùng Servlet filter `javax.servlet.Filter` |
| Tomcat 11.0.x | Jakarta Servlet 6.1, `jakarta.servlet` | Dùng dependency tương thích Servlet 6.1, Java 17+ và Spring stack được thử nghiệm với Tomcat 11 |

Không nhét cả `javax.servlet-api` và `jakarta.servlet-api` vào `WEB-INF/lib` để xử lý lỗi namespace. Tomcat cung cấp Servlet API phù hợp; khi deploy WAR ngoài, dependency Servlet API thường được đánh dấu `provided`.

Spring Security 6/7 hướng đến mô hình `SecurityFilterChain` thay cho `WebSecurityConfigurerAdapter` đã bị loại ở thế hệ mới. Khi đọc hướng dẫn cũ có `antMatchers` hoặc `authorizeRequests`, hãy kiểm tra hướng dẫn migration và API của đúng phiên bản. Một code sample biên dịch trên Spring Security 5 không tự động thích hợp với Spring Security 7.

### Những điểm cần kiểm tra khi nâng cấp

- Spring Framework và Spring Security được nâng cùng một tập dependency tương thích.
- `DelegatingFilterProxy`/`FilterChainProxy` trong WAR dùng đúng namespace Jakarta.
- `web.xml`, annotations và Servlet mapping tuân thủ version/spec.
- Các thư viện Realm, JDBC driver, LDAP, taglib/JSP có classloader phù hợp.
- Authentication provider, password encoder và credential store tuân theo chính sách hiện tại.
- SSO/OIDC redirect URI, callback, logout và cookie giữ đúng hostname public.
- Login, logout, session fixation, timeout và CSRF được regression test.
- Có kiểm thử negative cho role mapping, method security và URL không khai báo.

## 15. Chiến lược migration từ Tomcat Realm sang Spring Security

Một hệ thống legacy đang dùng `web.xml` và Realm không nên bỏ toàn bộ constraint rồi hy vọng Spring Security mới đã bảo vệ mọi endpoint.

### Giai đoạn 1 — Kiểm kê chính sách hiện tại

Thu thập:

- Danh sách `security-constraint` theo URL pattern và HTTP method.
- Authentication method trong `login-config`.
- Scope Realm: Engine, Host hay Context, loại Realm, nguồn danh tính và role.
- Những nơi ứng dụng gọi `getUserPrincipal()` hoặc `isUserInRole()`.
- Saved request, login/logout URL, session timeout và cookie policy.
- Các quyền nghiệp vụ đang được kiểm tra thủ công trong Servlet, JSP hoặc service.

Lập ma trận URL × method × role × expected status. Đây là chuẩn đối chiếu để đảm bảo hệ thống mới **không mở thêm quyền**.

### Giai đoạn 2 — Chọn mô hình đích

Nếu muốn Spring làm chủ:

1. Định nghĩa một nguồn identity đáng tin cậy (database, LDAP, OIDC, JWT resource server).
2. Ánh xạ role cũ sang authorities Spring, kiểm soát prefix `ROLE_`.
3. Cấu hình catch-all `SecurityFilterChain`, các rule theo URL và method security.
4. Thiết lập CSRF/session/logout/entry point phù hợp.
5. Chạy test security độc lập trước khi loại container constraints.
6. Trong một release có kiểm soát, loại bỏ **các login-config/constraint chồng lấn** và xác minh policy đích thật sự bắt request.

Nếu muốn giữ Realm làm chủ xác thực:

1. Giữ security-constraint và Authenticator đang hoạt động.
2. Thêm Spring pre-authentication bridge có kiểm soát, không bật form login thứ hai trên cùng route.
3. Ánh xạ identity/roles từ Tomcat sang authorities Spring.
4. Áp dụng Spring method security cho quyền nghiệp vụ, kết hợp deny-by-default khi danh tính không hợp lệ.
5. Kiểm thử session renewal, logout và thay đổi role; bảo đảm Spring không giữ principal cũ.

### Giai đoạn 3 — Chạy thử và triển khai từng node

- Build WAR đã kiểm tra dependency và container target.
- Deploy lên staging cùng topology proxy/Realm/IdP giống production.
- Chạy test positive/negative; so sánh với ma trận chính sách.
- Kiểm tra log của Tomcat và Spring để biết lớp nào quyết định.
- Drain request tại load balancer, triển khai từng node và kiểm tra session.
- Chuẩn bị rollback configuration và artifact nếu authentication flow bị lỗi.

Không triển khai hai hệ thống authentication hoàn toàn độc lập trên cùng URL trong nhiều tuần rồi coi đó là trạng thái ổn định. Nó dễ phát sinh lệch role, login/logout và incident khó chẩn đoán.

## 16. Kiểm thử đúng cả hai lớp bảo mật

Test unit hoặc Spring MockMvc có thể kiểm tra policy Spring, nhưng **không đầy đủ** để chứng minh một `security-constraint`, Realm hay Authenticator của external Tomcat đang hoạt động. Cần bổ sung integration test deploy WAR trên nhánh Tomcat mục tiêu.

Một test matrix tối thiểu:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Anonymous gọi URL cần đăng nhập | 401 hoặc redirect login theo cơ chế |
| Anonymous gọi URL được phép public | 200 hoặc status nghiệp vụ hợp lệ |
| User xác thực nhưng thiếu role | 403 |
| User có đúng role | Cho phép, không bị filter thứ hai chặn |
| POST/PUT/DELETE không có quyền | Từ chối như GET, không lọt policy |
| Browser POST thiếu CSRF token | 403 với cơ chế session-based Spring |
| Browser POST có CSRF token hợp lệ | Được xử lý nếu đủ quyền |
| Logout rồi truy cập URL bảo vệ | Cần đăng nhập lại hoặc token không còn hiệu lực |
| Session hết hạn | Không giữ Spring SecurityContext/Realm Principal không hợp lệ |
| Role bị thu hồi tại nguồn | Có hiệu lực theo chính sách refresh/re-authentication đã thiết kế |
| Request tới API JWT với token sai | 401, không fallback sang form login |
| Proxy gửi header giả mạo | Header không được tin làm authentication |
| Client vào thẳng backend ngoài proxy | Bị chặn bởi network và policy backend |
| Path có encoding, dấu `/`, suffix hoặc mixed case | Không tạo bypass trong URL matcher |
| Error/async dispatch | Không dẫn tới redirect loop hoặc lộ tài nguyên bảo vệ |

### Thử với curl qua hostname công khai

Ví dụ khi dùng Tomcat BASIC:

~~~bash
# Chưa có credential: kỳ vọng 401 khi /ops/status được bảo vệ.
curl -i https://example.com/ops/status

# Kiểm tra tương tác với một user thử nghiệm.
# -u operator yêu cầu curl nhập mật khẩu, tránh đặt mật khẩu trong lệnh.
curl -i -u operator https://example.com/ops/status
~~~

Với Spring Security form login, phản hồi anonymous thường là redirect (302) tới `/login`; với API bearer token thường là 401. Test phải ghi rõ mode kỳ vọng, không áp đặt mọi endpoint đều trả 401.

Nên tự động hóa:

- Test xác thực theo role/authority.
- Test multi-tenant và quyền trên tài nguyên cụ thể.
- Test URL mapping, HTTP method và error dispatch.
- Test tích hợp Realm/SSO/LDAP hoặc IdP staging.
- Kiểm thử session fixation, login/logout và CSRF token.
- Test proxy trust boundaries, forwarded headers và TLS.

### Một số lỗi test thường bỏ sót

`hasRole("ADMIN")` không giống kiểm tra quyền trên từng bản ghi đơn hàng. Một user có role ADMIN có thể được vào endpoint, nhưng có thể không được phép truy cập dữ liệu của tenant khác theo chính sách nghiệp vụ.

Ngoài URL protection, dùng method/security service và kiểm tra quyền trên object trước khi trả dữ liệu. Không giao toàn bộ quyết định authorization cho template hiển thị/ẩn nút bấm.

## 17. Logging, audit và xử lý sự cố

Trong hệ thống có hai lớp security, log phải trả lời được:

1. Request đã đến Tomcat hay chỉ dừng ở reverse proxy?
2. Container constraint có khớp URL/method và chặn trước filter không?
3. Tomcat Realm có xác thực thành công và gắn Principal không?
4. Spring Security FilterChainProxy chọn chain nào?
5. Spring đã có `Authentication` nào, authority gì và quyết định ở đâu?
6. Response 401/403 là do Tomcat, Spring, CSRF hay ứng dụng tạo?

Nên dùng request/correlation ID từ proxy đến access log Tomcat và application log, nhưng không log password, session ID đầy đủ, Authorization bearer token, private key hoặc giá trị CSRF token.

### Bảng troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Browser hiện Basic prompt trước Spring login | Có BASIC container constraint trên cùng URL | Kiểm tra `web.xml`/`login-config`; chọn một authentication owner |
| Spring luôn thấy anonymous dù Tomcat đã login | Không cấu hình pre-auth bridge hoặc Spring context không nhận Principal | Kiểm tra `getUserPrincipal()` ở ranh giới Tomcat, pre-auth filter/provider |
| Spring login thành công nhưng Tomcat trả 401 | Container constraint chặn trước Spring, hai cơ chế không chia sẻ login | Loại policy chồng lấn hoặc thiết kế bridge |
| Tomcat role OPS nhưng Spring `hasRole("OPS")` từ chối | Chưa map sang `ROLE_OPS` | Kiểm tra GrantedAuthority mapping |
| `request.isUserInRole()` trả kết quả khác dự kiến | Spring Servlet API wrapper phản ánh authorities Spring | Xác định lớp đang kiểm soát và wrapper nào đang chạy |
| Endpoint không được Spring bảo vệ | Filter chưa đăng ký, sai dispatcher, chain không khớp | Xem `DelegatingFilterProxy` registration và `securityMatcher` |
| 403 trên POST từ browser | CSRF token thiếu/hết hạn hoặc thiếu authority | Đọc log CSRF/authorization, không tắt bảo vệ ngay |
| 302 vòng lặp giữa `/login` và URL gốc | Login page không permitAll, container/Spring redirect chồng nhau | Kiểm tra cả hai policy và matcher login/error |
| Logout nhưng còn login | Chỉ xóa Spring context hoặc chỉ logout Realm/SSO | Thiết kế logout toàn bộ state cần thiết |
| Role thay đổi không có hiệu lực | Realm/Spring cache principal, session cũ hoặc token còn hạn | Xác định refresh/revocation và TTL |
| API JWT nhận HTML login page | Browser chain bắt request API trước chain bearer | Sửa `@Order`/`securityMatcher` |
| Cùng URL khác status giữa test và production | Proxy rewrite, realm scope, Filter mapping hoặc session khác | Test trên external Tomcat qua public hostname |
| Spring `@PreAuthorize` không chạy | Bean không do Spring quản lý hoặc self-invocation | Kiểm tra `@EnableMethodSecurity` và AOP proxy |
| Response lộ stack trace hoặc server version | Error handler/Valve trả report chi tiết | Cấu hình error page, ErrorReportValve và log nội bộ |
| Xác thực qua header bị spoof | App tin `X-Forwarded-User` từ nguồn không tin cậy | Chặn backend bypass, strip/set header tại proxy, xác thực nguồn |

### Mức logging

Trong môi trường thử nghiệm, Spring Security có log DEBUG giúp thấy filter chain, matcher và authorization decision. Tomcat có log của Realm/Authenticator/Catalina. Chỉ bật mức chi tiết tạm thời trong production khi đã đánh giá dữ liệu nhạy cảm và chi phí log; không bật TRACE đại trà trên toàn bộ traffic.

Để xác nhận vị trí lỗi, đặt cùng correlation ID vào access log và application log. Nếu chỉ thấy 401 ở reverse proxy, chưa chắc request đã vào Tomcat. Nếu access log Tomcat có 401 nhưng không có log FilterChainProxy, nghi ngờ constraint/Authenticator trước ứng dụng.

## 18. Bảo mật bổ sung cần duy trì dù chọn mô hình nào

- **HTTPS end-to-end phù hợp topology:** bảo vệ credential, session cookie và token; kiểm tra backend không bị truy cập bypass.
- **Least privilege:** chỉ cấp role/authority cần thiết; không dùng role của Tomcat Manager làm role người dùng nghiệp vụ.
- **Default-deny cho vùng nhạy cảm:** mọi URL/method, bao gồm fallback route, API, websocket handshake và resource admin.
- **Password handling:** dùng password hashing hiện đại và lifecycle credential phù hợp nguồn danh tính; không lưu mật khẩu rõ trong repository.
- **MFA/SSO:** nếu tổ chức yêu cầu, phải đặt tại layer identity đã được chọn và kiểm thử context chuyển tiếp.
- **CSRF và CORS khác nhau:** CORS không thay thế CSRF; cấu hình cả hai theo loại client.
- **Session security:** đổi session ID lúc login, timeout/logout đúng, cookie an toàn, tránh lộ session ID trong URL/log.
- **Error hygiene:** không trả stack trace, thông tin Realm, secret, token hoặc SQL tới client.
- **Defense in depth ở proxy:** ACL/WAF có ích nhưng không thay thế phân quyền trong Tomcat/Spring.
- **Audit:** ghi sự kiện login thành công/thất bại và thay đổi quyền có correlation ID, giới hạn dữ liệu nhạy cảm.
- **Patch management:** cập nhật Tomcat, Spring Security, LDAP/OIDC client, servlet libraries và kiểm thử regression.

Nếu Tomcat dùng một Realm shared ở Engine/Host, việc cấp quyền cho một ứng dụng có thể ảnh hưởng những ứng dụng khác trong phạm vi Realm ấy. Đánh giá phạm vi thừa kế Realm trước khi thêm user/role và xem xét tách Context/Host/instance khi ranh giới an ninh khác nhau.

## 19. Checklist lựa chọn và triển khai

- [ ] Đã chọn một authentication owner rõ ràng cho mỗi URL/client flow.
- [ ] Biết chính xác Tomcat Realm được đặt tại Engine, Host hay Context.
- [ ] Đã kiểm kê mọi `security-constraint`, `login-config` và HTTP method được bảo vệ.
- [ ] Nếu Spring Security-only, không còn container login chồng lên cùng route.
- [ ] Nếu dùng container pre-auth, Spring bridge chỉ tin `getUserPrincipal()` được container xác thực.
- [ ] Có mapping role `OPS`/`ADMIN` sang authorities Spring phù hợp, không đoán prefix.
- [ ] `DelegatingFilterProxy`/`FilterChainProxy` được đăng ký đúng **một lần**.
- [ ] Mọi `SecurityFilterChain` có matcher/priority rõ ràng và có fallback bảo vệ URL.
- [ ] Đã xác nhận method security thực sự áp dụng lên Spring-managed services.
- [ ] Đã phân định login/logout, session fixation, SecurityContext persistence và thời gian hết hạn.
- [ ] Đã kiểm thử CSRF cho browser state-changing requests và API token requests.
- [ ] Đã cấu hình reverse proxy header trust, network ACL và TLS đúng.
- [ ] Đã xác minh `getUserPrincipal()`/`isUserInRole()` có nghĩa nào trong từng flow.
- [ ] Đã thử request anonymous, thiếu role, đủ role, mọi HTTP method và URL pattern.
- [ ] Đã kiểm thử URL/encoding, ERROR/ASYNC dispatch, 401/403 và login redirect.
- [ ] Đã kiểm tra Spring dependency phù hợp với Jakarta Servlet và nhánh Tomcat.
- [ ] Đã xác nhận log/audit đủ để biết Tomcat hay Spring đưa ra quyết định từ chối.
- [ ] Đã có runbook xử lý sự cố login, timeout, role stale và backend SSO failure.
- [ ] Đã có rollback nếu migration làm thay đổi policy hoặc mất session người dùng.

## Kết luận

Tomcat và Spring Security đều có khả năng bảo vệ Java web application, nhưng chúng hoạt động ở **hai vị trí khác nhau trong request pipeline**. Bảo mật do Tomcat quản lý dùng Realm, Authenticator, `security-constraint` và `login-config`; Spring Security dùng Servlet filter chain, `Authentication`/`SecurityContext`, request matcher và method security. Nếu cấu hình chồng lấn mà không xác định chủ sở hữu, request có thể bị thách thức xác thực hai lần, role lệch và quyền bị bỏ sót.

Ba lựa chọn rõ ràng là: **container-only** cho ứng dụng truyền thống có policy đơn giản; **Spring Security-only** cho ứng dụng có nhiều cơ chế login, API và quyền nghiệp vụ; hoặc **container authentication + Spring pre-authentication** khi cần tái sử dụng danh tính đã được Realm/SSO xác thực. Trường hợp kết hợp chỉ an toàn khi tin cậy đúng nguồn Principal, map authorities tường minh, kiểm tra session/CSRF/logout và test chính sách cả ở Tomcat lẫn Spring. Bảo vệ proxy, TLS, cookie, logging và quyền ở tầng dữ liệu vẫn bắt buộc trong mọi phương án.

## Tài liệu tham khảo

- [Apache Tomcat 11 — Realm Configuration How-To](https://tomcat.apache.org/tomcat-11.0-doc/realm-howto.html)
- [Apache Tomcat 11 — The Realm Component](https://tomcat.apache.org/tomcat-11.0-doc/config/realm.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat 11 — The Context Container](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html)
- [Spring Security — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security — Pre-Authentication Scenarios](https://docs.spring.io/spring-security/reference/servlet/authentication/preauth.html)
- [Spring Security — Authorize HttpServletRequests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Security — Servlet API Integration](https://docs.spring.io/spring-security/reference/servlet/integrations/servlet-api.html)
- [Spring Security — Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
- [Spring Security — CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Jakarta Servlet 6.1 — Specification](https://jakarta.ee/specifications/servlet/6.1/)
