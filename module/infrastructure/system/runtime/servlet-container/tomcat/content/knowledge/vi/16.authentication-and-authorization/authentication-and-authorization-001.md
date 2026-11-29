# Container-managed security và bảo mật do ứng dụng quản lý

Khi một client truy cập web application Java chạy trên **Apache Tomcat**, hệ thống phải trả lời hai câu hỏi khác nhau: **người gửi yêu cầu là ai?** và **người đó có được thực hiện hành động cụ thể không?** Câu thứ nhất là *authentication* (xác thực); câu thứ hai là *authorization* (phân quyền/kiểm soát quyền truy cập). Nếu không tách bạch hai bước này, một hệ thống có thể đăng nhập đúng nhưng vẫn để người dùng xem đơn hàng của người khác, hoặc chặn nhầm toàn bộ API sau khi tích hợp proxy.

Tomcat hỗ trợ **container-managed security**: Servlet container quản lý một phần cơ chế đăng nhập, xác định `Principal`, ánh xạ role và thực thi những ràng buộc được khai báo trong deployment descriptor hoặc annotation. Một lựa chọn khác là **application-managed security**: ứng dụng hoặc framework (ví dụ Spring Security) kiểm soát authentication, session/token, quyền ở endpoint và quyền trên từng tài nguyên nghiệp vụ.

Trong module `RUNTIME_SERVLET_CONTAINER_TOMCAT`, thuộc chương **Xác thực và phân quyền**, bài này tập trung vào ranh giới trách nhiệm giữa Tomcat, ứng dụng Java, reverse proxy và hệ thống định danh; các cơ chế cấu hình tiêu biểu; những lỗi thường gặp; và cách chọn chiến lược có thể vận hành an toàn trong production.

## 1. Bốn lớp trong yêu cầu có bảo mật

Với một request tới `GET /orders/42`, một thiết kế đầy đủ thường kiểm tra:

1. **Transport security:** dữ liệu và thông tin xác thực có đi qua HTTPS đúng cách không?
2. **Authentication:** ai là người dùng hoặc service đang gửi request? Chứng cứ là mật khẩu, session, chứng chỉ hay token nào?
3. **Authorization:** principal đã xác thực có quyền truy cập endpoint và **đơn hàng số 42** không?
4. **Audit/observability:** hệ thống có ghi lại quyết định, lỗi và request ID mà không làm lộ credential không?

~~~mermaid
flowchart TD
    C[Client] --> TLS[HTTPS / trusted reverse proxy]
    TLS --> T[Tomcat Connector]
    T --> A{Authentication established?}
    A -->|No| CH[Login challenge / redirect / 401]
    A -->|Yes| E{Endpoint policy permits?}
    E -->|No| F[403 Forbidden]
    E -->|Yes| D{Resource/business rule permits?}
    D -->|No| F
    D -->|Yes| S[Servlet / service handles request]
    S --> R[Response with safe audit fields]
~~~

Mô hình trên chỉ là luồng logic. Nếu dùng Spring Security, phần xác thực và policy thường nằm trong filter chain của ứng dụng; nếu dùng container-managed, Tomcat Authenticator/Realm và security constraints tham gia sớm hơn. Cả hai đều cần kiểm tra quyền tại tầng nghiệp vụ khi endpoint truy cập dữ liệu cụ thể.

### 1.1. Authentication khác authorization

| Khái niệm | Câu hỏi | Dữ liệu đầu vào | Ví dụ |
|---|---|---|---|
| Authentication | Ai đang yêu cầu? | Credential, session, token, certificate | Người dùng được xác thực là `alice` |
| Authorization | Được phép làm gì? | Principal, roles/scopes, resource, chính sách | `alice` được đọc đơn hàng thuộc tenant của mình |
| Accounting/audit | Đã có hành động nào? | Principal, endpoint, kết quả, correlation ID | Ghi nhận hành động xem đơn hàng, không ghi mật khẩu |
| Transport protection | Kênh truyền có được bảo vệ? | TLS, certificate, cấu hình proxy | Cookie/session không truyền trên kết nối không mã hóa |

Một user có role `ADMIN` chưa chắc được xem tài nguyên của tenant khác. Ngược lại, một hệ thống có API key hợp lệ chưa chắc API key ấy được phép ghi dữ liệu. **Đã xác thực không đồng nghĩa được quyền truy cập mọi tài nguyên.**

## 2. Hai mô hình quản lý security

### 2.1. Container-managed security

Ứng dụng khai báo URL cần bảo vệ, role nào có quyền và cơ chế đăng nhập; Tomcat thực thi chính sách qua Servlet container.

Các thành phần chính:

- `WEB-INF/web.xml`: `security-constraint`, `login-config`, `security-role`, tùy chọn `security-role-ref`.
- `@ServletSecurity`, `@HttpConstraint`, `@HttpMethodConstraint`: annotation security cho servlet theo phiên bản Servlet/Jakarta Servlet phù hợp.
- Tomcat `Realm`: xác thực identity và lấy role từ user database, LDAP, JDBC hoặc nguồn khác.
- Authenticator: cơ chế HTTP BASIC, FORM, CLIENT-CERT hoặc các cơ chế được hỗ trợ.
- Servlet API: `HttpServletRequest.getUserPrincipal()`, `getRemoteUser()`, `isUserInRole()`, `authenticate()`, `login()`, `logout()`.

Ưu điểm: chính sách URL/role đơn giản, tích hợp trực tiếp với Servlet API, thuận tiện cho WAR truyền thống được vận hành trong Tomcat tập trung.

Giới hạn: các quyền theo object, tenant, owner, workflow hoặc policy động thường vượt phạm vi security constraint khai báo. Việc tích hợp OIDC/OAuth2, MFA, SSO hiện đại và token-based APIs thường dễ tổ chức hơn ở framework chuyên dụng hoặc identity gateway.

### 2.2. Application-managed security

Ứng dụng hoặc framework xác thực request và áp dụng policy:

- Filter/interceptor xử lý session cookie, Bearer token hoặc API key.
- Login/logout flows do ứng dụng và identity provider phối hợp.
- User store hoặc token validation được cấu hình trong ứng dụng.
- Endpoint-level permissions và business-level checks.
- Policy theo tenant, resource ownership, scope, action, context.

Ví dụ: Spring Security có `SecurityFilterChain`, authentication providers, session policy, CSRF protections, method authorization và khả năng tích hợp OAuth2/OIDC resource server. Những khả năng này là của **framework và cấu hình ứng dụng**, không phải do Tomcat tự thực hiện.

Ưu điểm: phù hợp chính sách phức tạp và tích hợp IAM hiện đại. Đổi lại, đội phát triển phải cấu hình, kiểm thử và cập nhật security stack đúng cách.

### 2.3. Bảng so sánh

| Tiêu chí | Container-managed | Application-managed |
|---|---|---|
| Thành phần ra quyết định truy cập URL | Tomcat/Servlet security constraints | Filter chain, middleware hoặc framework |
| Nguồn identity/role | Tomcat Realm | Authentication provider, IdP, user service |
| Đăng nhập | BASIC, FORM, CLIENT-CERT và cơ chế container hỗ trợ | Form, session, OAuth2/OIDC, JWT, API key... tùy thiết kế |
| Cấu hình chính | `web.xml`/annotation, Realm, Context/Host/Engine | Code và cấu hình framework |
| Kiểm soát từng object/tenant | Vẫn cần nghiệp vụ | Thường tích hợp trực tiếp với business layer |
| Tính portable | Declarative Servlet API khá portable; Realm riêng Tomcat thì không | Phụ thuộc framework và thư viện |
| Cách vận hành | Realm, TLS, Container logs + application | Security filter, IdP, token/JWK, ứng dụng và container |

**Không mặc định phải kết hợp cả hai để “an toàn hơn”.** Hai lớp xác thực độc lập có thể tạo hai principal không đồng bộ, challenge lặp và logout không nhất quán. Nên xác định **một cơ chế authentication có thẩm quyền** cho từng loại request, rồi phân chia trách nhiệm authorization có chủ đích.

## 3. Container-managed security hoạt động ra sao?

Với URL được bảo vệ bởi security constraint, quá trình thường gồm:

1. Request đến Tomcat Connector và được ánh xạ tới web application.
2. Container xác định security constraints nào áp dụng cho URL và HTTP method.
3. Nếu cần identity mà request chưa được xác thực, Authenticator khởi động phương thức đăng nhập/challenge đã cấu hình.
4. Realm xác minh credential và cung cấp thông tin principal/role theo implementation.
5. Tomcat đối chiếu role trong `auth-constraint` với role của principal.
6. Khi được phép, request vào Filter/Servlet; ứng dụng vẫn kiểm tra quyền cụ thể theo dữ liệu.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat Authenticator
    participant R as Realm
    participant S as Servlet
    C->>T: Request protected URL
    T->>T: Match security-constraint
    alt Not authenticated
        T-->>C: BASIC challenge / FORM login flow
        C->>T: Submit credentials
        T->>R: Authenticate and resolve roles
        R-->>T: Principal and roles / failure
    end
    T->>T: Check required role
    alt Role denied
        T-->>C: Access denied (typically 403)
    else Allowed
        T->>S: Request with security identity
        S->>S: Verify resource-specific permission
        S-->>C: Business response
    end
~~~

Lưu ý: phản hồi với user chưa đăng nhập không phải luôn là HTTP 401. BASIC có thể trả `401 WWW-Authenticate`; FORM thường dùng redirect/forward tới login page. Với CLIENT-CERT, thất bại có thể xảy ra ngay ở tầng TLS. Cần theo dõi flow của cơ chế thực tế thay vì ép mọi lỗi đăng nhập về một HTTP status.

## 4. Cấu hình security-constraint, security-role và BASIC

Ví dụ một WAR dùng Jakarta Servlet 6.0, bảo vệ các URL quản trị bằng role `ADMIN`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <security-role>
        <role-name>ADMIN</role-name>
    </security-role>

    <security-constraint>
        <web-resource-collection>
            <web-resource-name>Admin endpoints</web-resource-name>
            <url-pattern>/admin/*</url-pattern>
        </web-resource-collection>
        <auth-constraint>
            <role-name>ADMIN</role-name>
        </auth-constraint>
        <user-data-constraint>
            <transport-guarantee>CONFIDENTIAL</transport-guarantee>
        </user-data-constraint>
    </security-constraint>

    <login-config>
        <auth-method>BASIC</auth-method>
        <realm-name>Orders Administration</realm-name>
    </login-config>
</web-app>
~~~

Giải thích:

- `url-pattern` chọn tài nguyên web cần bảo vệ, tương đối với Context path (không thêm `/orders` nếu WAR đã deploy ở `/orders`).
- `auth-constraint` quy định role được phép, ở đây là `ADMIN`.
- `security-role` khai báo role được ứng dụng sử dụng; user/role thực tế do Realm cung cấp.
- `user-data-constraint` yêu cầu transport phù hợp. `CONFIDENTIAL` đòi kênh bảo mật theo cơ chế Servlet/container.
- `login-config` chọn HTTP authentication mechanism; BASIC gửi challenge qua `WWW-Authenticate` khi cần.

Lệnh kiểm tra bằng curl trong môi trường test có TLS:

~~~bash
curl -i https://app.example.test/orders/admin/status
~~~

Với BASIC, client chưa cung cấp credential có thể nhận:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="Orders Administration"
~~~

Sau đó client thử lại với credential hợp lệ:

~~~bash
curl --user admin https://app.example.test/orders/admin/status
~~~

`curl --user admin` có thể yêu cầu nhập password tương tác; không nên đặt mật khẩu thẳng trong command line vì có thể lộ qua history/process listings. HTTP Basic chỉ mã hóa Base64, **không mã hóa bí mật**; bắt buộc bảo vệ bằng HTTPS. Với các API mới, BASIC thường không phải lựa chọn ưu tiên khi đã có OIDC/token hoặc mTLS phù hợp.

### 4.1. Ràng buộc theo HTTP method

Một `web-resource-collection` không chỉ giới hạn theo URL mà còn có thể quy định HTTP method hoặc method omission. Ví dụ một endpoint cho phép đọc công khai nhưng yêu cầu role để ghi cần chính sách phân biệt rõ.

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Write reports</web-resource-name>
        <url-pattern>/reports/*</url-pattern>
        <http-method>POST</http-method>
        <http-method>PUT</http-method>
        <http-method>DELETE</http-method>
    </web-resource-collection>
    <auth-constraint>
        <role-name>EDITOR</role-name>
    </auth-constraint>
</security-constraint>
~~~

Điều này **chỉ** bảo vệ những method liệt kê. GET/HEAD/OPTIONS/PATCH và method khác có thể không chịu cùng constraint nếu không có ràng buộc bổ sung. Chỉ dùng giới hạn method khi đã định nghĩa đầy đủ chính sách cho mọi method được hỗ trợ; nếu cần mặc định từ chối, bảo vệ toàn bộ pattern và chỉ mở quyền theo thiết kế.

Các rule có thể được tổng hợp theo Servlet specification khi nhiều constraint cùng áp dụng. Không dựa vào “rule khai báo trước sẽ thắng” như kiểu firewall đơn giản; phải kiểm thử URL-method matrix thực tế trên Tomcat đích.

### 4.2. auth-constraint rỗng và không có auth-constraint

Phân biệt:

~~~xml
<!-- Có auth-constraint nhưng không khai role:
     từ chối truy cập theo quy tắc Servlet. -->
<auth-constraint />
~~~

với một `security-constraint` **không có** `auth-constraint`: cấu hình đó không tự yêu cầu user thuộc role. Trường hợp thứ hai vẫn có thể yêu cầu transport (HTTPS) nhưng không đồng nghĩa endpoint đã được bảo vệ bằng authentication.

Không dùng cấu hình thiếu `auth-constraint` rồi cho rằng mọi route đã cần đăng nhập. Với chính sách “mọi user đã xác thực”, cần dùng cách biểu diễn được Servlet specification/phiên bản container hỗ trợ (ví dụ role đặc biệt nếu phù hợp), và kiểm tra trường hợp role được khai báo trùng tên đặc biệt.

### 4.3. Role naming và Principal

Role names như `ADMIN`, `EDITOR`, `SUPPORT` chỉ là tên do ứng dụng và Realm thống nhất. Tomcat không tự hiểu role `ADMIN` đồng nghĩa mọi quyền nghiệp vụ. Một tài khoản cần được xác thực và được Realm trả về đúng role string.

Role nên có phạm vi và nghĩa rõ: `REPORT_READER` khác `BILLING_APPROVER`. Đừng tạo một role “superuser” rồi dùng nó cho mọi tích hợp nếu có thể phân tách quyền.

## 5. Tomcat Realm: nguồn identity và role

**Realm** là thành phần của Tomcat dùng để hỗ trợ authentication và role lookup. Realm có thể được gắn ở cấp Engine, Host hoặc Context tùy cấu hình và nhu cầu chia sẻ identity giữa ứng dụng.

~~~mermaid
flowchart LR
    C[Client credentials] --> AU[Tomcat Authenticator]
    AU --> RE[Realm]
    RE --> DB[(Identity store)]
    DB --> RE
    RE --> P[Principal and role information]
    P --> SC[Security constraint evaluation]
    SC --> SV[Servlet request]
~~~

Một số implementation điển hình:

| Realm | Dữ liệu và mục đích | Cân nhắc |
|---|---|---|
| `UserDatabaseRealm` / `MemoryRealm` | Danh sách user/role trong Tomcat user database | Thuận tiện demo, quản trị nhỏ; không phải IAM hiện đại cho quy mô lớn |
| `DataSourceRealm` | Đọc user/role từ database qua DataSource | Cần SQL schema đúng, pool, quyền DB tối thiểu và credential hashing |
| `JDBCRealm` | Cơ chế JDBC truyền thống | Cân nhắc DataSource/pool và khuyến cáo của nhánh Tomcat |
| `JNDIRealm` | Identity/role qua directory service như LDAP | Bảo vệ LDAP bằng TLS, mapping group, timeout và khả năng sẵn sàng |
| `JAASRealm` | Tích hợp JAAS | Cần hiểu JAAS LoginModule, lifecycle và security context |
| `CombinedRealm` | Kết hợp nhiều Realms | Cần thiết kế precedence, failure semantics và vận hành nhiều backend |
| `LockOutRealm` | Bao bọc Realm để hạn chế brute-force theo cơ chế container | Không thay thế rate limiting và chống credential stuffing ở gateway/IdP |

Tên implementation và thuộc tính cụ thể phụ thuộc phiên bản Tomcat. Hãy kiểm tra tài liệu Realm tương ứng trước khi triển khai.

### 5.1. Ví dụ dùng user database cho phòng lab

Tomcat có thể quản lý user và role trong `conf/tomcat-users.xml`. Ví dụ **chỉ dành cho môi trường test cô lập**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<tomcat-users>
    <role rolename="ADMIN" />
    <user username="demo-admin"
          password="lab-only-change-me"
          roles="ADMIN" />
</tomcat-users>
~~~

File này chỉ thể hiện relationship giữa user và role, không phải hướng dẫn lưu mật khẩu plaintext trong production. Với UserDatabaseRealm thường phải bảo đảm Realm và UserDatabase resource được cấu hình phù hợp trong Tomcat. Nên sử dụng identity store quản trị tập trung, password hashing tương thích Realm/credential handler, TLS, phân quyền file và cơ chế khóa tài khoản theo chính sách tổ chức.

Tài khoản bảo vệ **Tomcat Manager/Host Manager** có các role quản trị riêng (ví dụ `manager-gui`, `manager-script`); không trộn quyền vận hành container với role nghiệp vụ `ADMIN` của ứng dụng. Không cho phép tài khoản demo tiếp cận production.

### 5.2. Realm không tự cung cấp kiểm tra quyền theo object

Realm có thể xác định Alice sở hữu role `REPORT_READER`. Nhưng nó thường không biết đơn hàng số 42 thuộc tenant nào, hay báo cáo này có bị khóa bởi workflow hay không. Ngay cả khi URL được container cho phép, service phải kiểm tra quan hệ chủ sở hữu/tenant hoặc policy tương ứng trên dữ liệu.

### 5.3. Đặt Realm ở cấp nào?

- **Context-level:** mỗi WAR có thể có chính sách hoặc kho user riêng; giảm phạm vi ảnh hưởng khi có nhiều ứng dụng khác nhau.
- **Host-level:** nhiều Context dưới một Host có thể dùng cấu hình identity chung nếu phù hợp.
- **Engine-level:** ảnh hưởng phạm vi rộng hơn; cần quản lý thay đổi nghiêm ngặt.

Đặt Realm lên cấp cao không đồng nghĩa các webapp tự động dùng chung session/login. Session thường gắn với từng Context, và SSO giữa ứng dụng cần cơ chế chủ động, ví dụ IdP hoặc hỗ trợ SSO cụ thể đã cấu hình.

## 6. FORM authentication của Servlet container

Với ứng dụng có giao diện trình duyệt, container-managed `FORM` cho phép Tomcat xử lý một luồng đăng nhập dùng form, Realm và session.

### 6.1. Khai báo login-config

Trong `WEB-INF/web.xml`:

~~~xml
<security-role>
    <role-name>REPORT_READER</role-name>
</security-role>

<security-constraint>
    <web-resource-collection>
        <web-resource-name>Reports area</web-resource-name>
        <url-pattern>/reports/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>REPORT_READER</role-name>
    </auth-constraint>
    <user-data-constraint>
        <transport-guarantee>CONFIDENTIAL</transport-guarantee>
    </user-data-constraint>
</security-constraint>

<login-config>
    <auth-method>FORM</auth-method>
    <form-login-config>
        <form-login-page>/login.jsp</form-login-page>
        <form-error-page>/login-error.jsp</form-error-page>
    </form-login-config>
</login-config>
~~~

Trang login và trang lỗi phải có thể được container phục vụ cho người dùng chưa xác thực và không nằm trong nhánh bảo vệ dẫn tới lặp redirect/challenge. Với thiết kế thực tế, bố trí chúng ở nơi riêng và kiểm tra luồng từ request chưa có session, session hết hạn và login thất bại.

### 6.2. Form có tên tham số đặc biệt

Ví dụ `login.jsp`:

~~~jsp
<%@ page contentType="text/html; charset=UTF-8" pageEncoding="UTF-8" %>
<!DOCTYPE html>
<html lang="vi">
<head><meta charset="UTF-8"><title>Đăng nhập</title></head>
<body>
    <form method="post"
          action="${pageContext.request.contextPath}/j_security_check">
        <label for="username">Tài khoản</label>
        <input id="username" name="j_username"
               type="text" autocomplete="username" required>
        <label for="password">Mật khẩu</label>
        <input id="password" name="j_password"
               type="password" autocomplete="current-password" required>
        <button type="submit">Đăng nhập</button>
    </form>
</body>
</html>
~~~

Trong container-managed FORM, `j_security_check` và tên tham số `j_username`/`j_password` là hợp đồng với Authenticator. **Không phải tự viết một Servlet xử lý `j_security_check`** khi đã chọn cơ chế FORM tiêu chuẩn. Phần xác minh mật khẩu thuộc Realm.

Mã trên chỉ minh họa phần FORM tối thiểu; trang production cần CSP, chống clickjacking, thông báo lỗi không tiết lộ sự tồn tại của tài khoản, rate limiting và chính sách bảo vệ login flow. Với HTML/JSP, luôn escape dữ liệu động theo ngữ cảnh và tránh đưa password vào log.

### 6.3. Saved request và session

Container FORM authentication có thể lưu thông tin request ban đầu, đưa người dùng tới trang login, rồi tiếp tục tới tài nguyên được bảo vệ sau khi xác thực thành công. Vì quá trình này có thể phụ thuộc session và request body, cần kiểm tra:

- Người dùng mở trang được bảo vệ trong nhiều tab.
- Session hết hạn khi form login đang mở.
- Request ban đầu là POST có body lớn hoặc streaming.
- Load balancer chuyển request sang node khác.
- Redirect quay lại đúng HTTPS URL sau reverse proxy.

Đừng mặc định FORM authentication phù hợp mọi REST API. Với API client kỳ vọng JSON, một login page HTML hoặc redirect `302` thường không phải hợp đồng phù hợp; cần chọn mechanism cho API riêng.

## 7. BASIC, DIGEST và CLIENT-CERT

### 7.1. HTTP BASIC

Với BASIC, client gửi credential trong `Authorization: Basic ...` và container kiểm tra qua Realm. Header dùng Base64 nên dễ khôi phục username/password nếu không có TLS.

Sử dụng BASIC cho endpoint quản trị nội bộ hoặc tooling chỉ khi có lý do rõ ràng, TLS bắt buộc, credential được bảo vệ và có rate limiting. Không lưu password trong URL, log, tracing hoặc command line.

### 7.2. HTTP DIGEST

DIGEST là cơ chế authentication HTTP lịch sử có mô hình challenge/response, tránh gửi trực tiếp password như BASIC. Tuy nhiên, các thuật toán/cấu hình DIGEST truyền thống có hạn chế về khả năng tương thích và bảo mật; không nên xem DIGEST là phương án thay thế HTTPS. Kiểm tra Tomcat/JDK và cơ chế hash được hỗ trợ trước khi sử dụng. Với ứng dụng mới, thường ưu tiên TLS cùng cơ chế IAM hiện đại thay vì xây dựng login dựa vào DIGEST.

### 7.3. CLIENT-CERT

CLIENT-CERT dựa trên chứng chỉ của client trong TLS để xác định identity. Tomcat phải có TLS Connector cấu hình xác minh client certificate, CA/truststore phù hợp và Realm có khả năng ánh xạ certificate thành principal/role.

~~~mermaid
flowchart LR
    C[Client with certificate] --> TLS[TLS handshake]
    TLS --> V[Trust validation]
    V --> M[Map certificate to identity]
    M --> R[Realm roles]
    R --> S[Protected Servlet]
~~~

Những yếu tố cần thiết:

- Xác minh chain và trust anchor; có kế hoạch revoke/rotation.
- Phân biệt chứng chỉ client với chứng chỉ máy chủ.
- Quy tắc mapping certificate subject/SAN sang user hoặc service identity.
- Kiểm tra expiration, revocation policy và cấp quyền đúng phạm vi.
- Nếu TLS kết thúc ở reverse proxy, không coi một header chứa tên certificate do client tự gửi là bằng chứng mTLS.

Khi proxy xác minh mTLS và chuyển identity cho backend, phải thiết lập trust boundary: backend chỉ nhận traffic từ proxy đáng tin cậy, proxy loại bỏ header định danh do client tự cung cấp, và ứng dụng xác thực nguồn dữ liệu thay vì tin mọi `X-Client-Cert` hoặc `X-User`.

## 8. Servlet API giúp ứng dụng biết user và role

Khi container xác thực request, `HttpServletRequest` có các phương thức tiêu biểu:

| Phương thức | Ý nghĩa |
|---|---|
| `getUserPrincipal()` | Principal của user hiện được container xác thực hoặc null nếu chưa xác thực |
| `getRemoteUser()` | Tên user đã xác thực theo container hoặc null |
| `getAuthType()` | Authentication mechanism được container ghi nhận |
| `isUserInRole(String role)` | Kiểm tra user thuộc role logic được ứng dụng tham chiếu |
| `authenticate(HttpServletResponse)` | Đề nghị container xác thực request theo mechanism hiện tại |
| `login(username, password)` | Chương trình yêu cầu container đăng nhập theo cơ chế được hỗ trợ |
| `logout()` | Thông báo container xóa ngữ cảnh xác thực của request theo contract Servlet |

### 8.1. Ví dụ đọc identity sau container authentication

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.security.Principal;

@WebServlet("/me")
public class MeServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        Principal principal = request.getUserPrincipal();
        if (principal == null) {
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
            return;
        }

        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().println("Authenticated");
        response.getWriter().println(
                "May read reports: " +
                request.isUserInRole("REPORT_READER"));
    }
}
~~~

Đây là ví dụ đọc role cho mục đích học tập. Ứng dụng thực tế **không nên** trả toàn bộ identity/role, stack trace hoặc metadata bảo mật nhạy cảm cho người dùng chỉ để debug. Để chặn endpoint khi không có role, dùng declarative constraints hoặc một authorization check tường minh.

### 8.2. security-role-ref và role logic

Servlet có thể dùng `security-role-ref` để ánh xạ role được code gọi tới role thực của ứng dụng:

~~~xml
<servlet>
    <servlet-name>reportServlet</servlet-name>
    <servlet-class>com.example.ReportServlet</servlet-class>
    <security-role-ref>
        <role-name>reader</role-name>
        <role-link>REPORT_READER</role-link>
    </security-role-ref>
</servlet>
~~~

Trong Servlet này, `request.isUserInRole("reader")` được ánh xạ tới role `REPORT_READER` theo descriptor. Điều này hỗ trợ tái sử dụng Servlet với tên role logic khác nhau, nhưng phải kiểm tra mapping và khai báo role thực tế.

### 8.3. authenticate(), login() và logout()

`request.authenticate(response)` yêu cầu container thực hiện authentication nếu cần; có thể kích hoạt challenge hoặc login flow. Không gọi nó từ một response đã commit rồi kỳ vọng browser được chuyển tới login form một cách bình thường.

`request.login(username, password)` không phải API đăng nhập vạn năng cho JWT/OIDC. Nó tương tác với container authentication/Realm theo Servlet contract và có thể thất bại khi cơ chế hiện tại không hỗ trợ hoặc request đã ở trạng thái không hợp lệ.

`request.logout()` xử lý authentication theo container; **không nhất thiết xóa mọi application session, token hoặc cookie**. Khi thiết kế logout với session, cần quyết định hủy session, xóa các cookie do ứng dụng quản lý, thu hồi refresh token nếu có và đồng bộ hành vi với identity provider. Đừng chỉ gọi `logout()` rồi mặc định mọi token bên ngoài cũng đã bị revoke.

## 9. Dùng annotation thay cho XML

Servlet specification có các annotation mô tả constraint đối với Servlet:

~~~java
import jakarta.servlet.annotation.HttpConstraint;
import jakarta.servlet.annotation.HttpMethodConstraint;
import jakarta.servlet.annotation.ServletSecurity;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

@WebServlet("/reports/*")
@ServletSecurity(
    value = @HttpConstraint(
        rolesAllowed = {"REPORT_READER"}),
    httpMethodConstraints = {
        @HttpMethodConstraint(
            value = "POST",
            rolesAllowed = {"REPORT_EDITOR"})
    }
)
public class ReportServlet extends HttpServlet {
    // doGet, doPost...
}
~~~

Ý nghĩa: constraint mặc định áp dụng role `REPORT_READER`; POST có chính sách role `REPORT_EDITOR` theo annotation. Phải đọc cách constraint mặc định và method-specific được tổng hợp trong Servlet specification. Nếu cần yêu cầu HTTPS, có thể sử dụng `transportGuarantee` trong annotation hoặc khai báo `user-data-constraint` tương ứng.

**Chú ý:** Annotation `@ServletSecurity` này khác `@RolesAllowed` của các hệ thống method authorization khác. Tomcat thuần không tự thực thi mọi annotation security của Spring, CDI, EJB hoặc JAX-RS cho arbitrary service method chỉ vì thư viện annotation nằm trong classpath.

### 9.1. Annotation không bảo vệ mọi Filter và resource nghiệp vụ

Annotation gắn với Servlet registration và URL mapping có quy tắc tương ứng. Nếu một Filter xử lý request trước Servlet, hoặc ứng dụng dispatch/forward tới một resource khác, phải kiểm tra chính sách được áp dụng ở đúng đường vào.

Descriptor có thể override hoặc phối hợp với annotation theo quy tắc Servlet. Hãy tránh khai báo hai bộ chính sách mâu thuẫn ở XML và annotation rồi đoán kết quả; nên có bộ test security matrix bằng HTTP thực tế.

## 10. Application-managed security: phân chia các tầng

Một kiến trúc phổ biến dùng framework security:

~~~mermaid
flowchart TD
    REQ[HTTP Request] --> FLT[Security filter chain]
    FLT --> IDENT[Authentication provider / token validation]
    IDENT --> ENDPOINT[Endpoint policy]
    ENDPOINT --> CTRL[Controller / Servlet]
    CTRL --> SVC[Business authorization]
    SVC --> DB[(Database)]
    SVC --> AUD[Audit decision]
~~~

Chính sách ở filter chain thường trả lời "request này đã xác thực chưa?" và "role/scope nào được phép gọi route?". Service layer xác nhận "principal này được sửa đúng bản ghi này không?".

Ví dụ nghiệp vụ:

~~~java
public final class OrderService {
    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    public Order getForTenant(long orderId, String tenantId) {
        Order order = repository.findByIdAndTenantId(orderId, tenantId)
                .orElseThrow(() ->
                        new ResourceNotFoundException("Order not found"));
        return order;
    }
}
~~~

Đây là đoạn minh họa logic, không phải class đầy đủ có thể biên dịch nếu thiếu `OrderRepository`/`Order`/exception. Phần quan trọng là truy vấn/kiểm tra ràng buộc tenant tại tầng dữ liệu; không chỉ dùng role `USER` để cấp quyền đọc tất cả order.

Nếu tenant ID có thể đến từ header do client tự đặt, phải xác định tenant có thực sự thuộc principal đã được xác thực. Không dùng `X-Tenant-Id` như nguồn tin cậy nếu không có ràng buộc hoặc cơ chế xác thực/authorization đi kèm.

### 10.1. Principal của framework có thể khác Principal của container

Khi ứng dụng dùng Spring Security hoặc một filter tùy biến, identity có thể được lưu trong framework security context. `request.getUserPrincipal()` có thể được framework wrap/integrate hoặc không, tùy cấu hình. Không suy luận Tomcat Realm đã xác thực token chỉ vì Controller thấy framework Authentication.

Ngược lại, container-managed BASIC/FORM không tự tạo `SecurityContextHolder` của Spring Security theo mọi cấu hình. Nếu phải tích hợp cả hai, cần xác định một nguồn principal chính, cách chuyển context và thử nghiệm cả login, logout, error, async, forward.

### 10.2. Đừng tự viết crypto/security framework khi không cần

Ứng dụng có thể dùng Filter để bảo vệ route, nhưng xây từ đầu cơ chế hash password, token signing, session fixation protection, CSRF, cookie policy và key rotation là công việc rủi ro. Nên dùng thư viện/framework được duy trì và IdP thích hợp, cùng cấu hình bảo mật được kiểm thử.

Một Filter tự đọc `Authorization` rồi so sánh chuỗi token với giá trị trong file cấu hình không phải thiết kế đủ để vận hành production. Cần quản lý secret, thời hạn, rotation, revocation hoặc scope policy, logging an toàn và kiểm soát brute force/replay.

## 11. Ví dụ Spring Security bảo vệ URL và role

Ví dụ cho ứng dụng Spring Boot tương thích Spring Security hiện đại:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class WebSecurityConfiguration {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**", "/login").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .requestMatchers("/reports/**").authenticated()
                .anyRequest().denyAll())
            .formLogin(form -> form.permitAll())
            .logout(logout -> logout.permitAll());

        return http.build();
    }
}
~~~

Đây là cấu hình minh họa **quy tắc URL**, chưa có user store, password encoder, session management và trang login sản phẩm. Cần dependency Spring Security và authentication provider phù hợp. Cách viết API lambda và method signature phải đối chiếu phiên bản Spring Security thực tế.

`hasRole("ADMIN")` trong Spring Security theo convention phổ biến yêu cầu authority `ROLE_ADMIN`; điều này **không đương nhiên tương đương** tên role `ADMIN` của Tomcat Realm. `hasAuthority("ADMIN")` là cách kiểm tra chuỗi authority chính xác, khi chính sách cố tình dùng tên đó. Phải chuẩn hóa mapping giữa nhóm IdP, role của container và authority trong framework.

Điểm cần học từ ví dụ:

- Route public được mở có chủ đích; các route khác `denyAll()` khi chưa có rule.
- `/admin/**` yêu cầu role tương ứng.
- `/reports/**` yêu cầu authenticated user, nhưng service vẫn phải kiểm tra quyền report cụ thể.
- Login/logout do framework xử lý; không đồng thời khai báo FORM container riêng cho cùng flow nếu không có thiết kế tích hợp.

### 11.1. Spring Security filter không thay thế container TLS

Framework có thể buộc request HTTPS theo cấu hình của nó, nhưng TLS handshake, certificate chain, reverse proxy và trust boundary vẫn do Tomcat/hạ tầng vận hành. Cần hiểu cả phần ứng dụng và Connector/proxy.

### 11.2. Không tắt CSRF chỉ vì ví dụ dùng REST

Ứng dụng dùng session cookie trong browser thường cần CSRF protection cho thao tác thay đổi trạng thái. Chỉ cân nhắc vô hiệu hóa CSRF ở API stateless khi xác thực thực sự không dựa trên credential được browser tự động gắn và đã phân tích rủi ro CSRF của toàn bộ endpoint. Với ứng dụng vừa phục vụ browser vừa phục vụ machine-to-machine, tách security filter chains/policies theo luồng nếu framework hỗ trợ.

## 12. Session-based authentication và các rủi ro

Với FORM login hoặc framework dựa trên session, server liên hệ request hiện tại với một session. Trình duyệt thường mang session identifier qua cookie `JSESSIONID` hoặc cookie khác do framework cung cấp.

### 12.1. Cookie không phải bản thân identity

Session cookie thường chỉ là một khóa tham chiếu tới trạng thái session trên server. Nó vẫn là **bearer secret**: ai sở hữu khóa hợp lệ có thể chiếm quyền phiên nếu không có biện pháp bổ sung. Vì vậy:

- Bật `Secure` khi chỉ phục vụ HTTPS.
- Bật `HttpOnly` để giảm khả năng JavaScript truy cập cookie (không thay thế phòng chống XSS).
- Cân nhắc `SameSite` phù hợp với flow login, CSRF và cross-site use cases.
- Giới hạn `Path`/`Domain` đúng phạm vi, tránh chia sẻ rộng ngoài nhu cầu.
- Rotate/change session ID sau khi xác thực hoặc thay đổi mức đặc quyền.
- Timeout session và vô hiệu session phù hợp với mức rủi ro.
- Không log cookie hoặc session identifier.

Tomcat và framework hỗ trợ nhiều thuộc tính cookie và cơ chế đổi session ID, nhưng cách cấu hình chi tiết khác theo phiên bản. Kiểm tra `CookieProcessor`, session configuration và security framework trước khi copy một snippet bất kỳ.

### 12.2. Session fixation

Session fixation xảy ra khi attacker khiến nạn nhân dùng session ID attacker đã biết, rồi ứng dụng giữ nguyên ID đó sau đăng nhập. Biện pháp điển hình là **đổi session ID sau authentication thành công**, ví dụ bằng `HttpServletRequest.changeSessionId()` trong flow do ứng dụng quản lý và khi đang có session hợp lệ.

Không gọi `changeSessionId()` liên tục trên mọi request: làm thế gây overhead và ảnh hưởng concurrent request. Container-managed authenticator và framework thường có biện pháp session fixation riêng; hãy xác minh cấu hình thực tế thay vì tự áp dụng chồng chéo.

### 12.3. Logout và session invalidation

Một flow logout dựa trên session có thể bao gồm:

1. Gọi cơ chế logout của đúng authentication layer.
2. Hủy `HttpSession` nếu phù hợp và xóa security context.
3. Xóa cookie ứng dụng với cùng Path/Domain/SameSite khi cần.
4. Thu hồi hoặc đánh dấu refresh token hết hiệu lực nếu có.
5. Điều hướng tới trang phù hợp mà không tiết lộ dữ liệu nội bộ.

`session.invalidate()` chỉ tác động session ở Context; không tự đăng xuất khỏi IdP trung tâm hoặc vô hiệu hóa access token đã phát hành ngoài ứng dụng.

### 12.4. Multi-node Tomcat

Với nhiều node sau load balancer, session-based authentication cần kế hoạch cho sticky session, replication hoặc external session store. Nếu request đăng nhập trên node A rồi request tiếp theo đến node B không có state tương ứng, người dùng có thể bị yêu cầu đăng nhập lại.

Không nhầm đồng bộ session với đồng bộ Realm user/role: hai vấn đề khác nhau. Tập trung hóa danh tính không tự động đồng bộ session của mọi WAR.

## 13. Token-based authentication: JWT, opaque token và OAuth2/OIDC

Ứng dụng API thường sử dụng `Authorization: Bearer <token>`. Token có thể là JWT tự chứa claims hoặc opaque token cần introspection. Những token này **không tự được xác minh bởi Tomcat Realm mặc định chỉ vì có header Authorization**. Việc xác minh thuộc ứng dụng/framework, gateway hoặc thành phần tích hợp chuyên dụng.

### 13.1. Kiểm tra JWT đúng cách

Nếu framework làm resource server, cần cấu hình các kiểm tra thích hợp:

- Chữ ký bằng thuật toán được cho phép; không tin thuật toán từ token một cách vô điều kiện.
- Key/JWK lấy từ issuer tin cậy và kế hoạch rotation.
- `iss` (issuer) và `aud` (audience) đúng service đích.
- `exp`, `nbf`, thời gian và clock skew phù hợp.
- Scope/role từ claim đã được xác minh và có mapping policy rõ ràng.
- Giới hạn token type, token lifetime, yêu cầu `jti`/replay policy khi nghiệp vụ cần.
- Không hiển thị token trong log, URL hoặc thông báo lỗi.

Đừng đọc Base64 payload JWT rồi coi mọi claim là thật. **Decode không phải verify**. Cũng không nên dùng JWT do một IdP phát hành cho service khác chỉ vì signature hợp lệ; phải kiểm tra audience và issuer.

### 13.2. Opaque token

Với opaque token, ứng dụng thường cần gọi introspection endpoint hoặc cơ chế xác minh từ authorization server. Phải thiết kế timeout, cache ngắn có kiểm soát, khả năng revoke và phản ứng khi IdP không sẵn sàng. Nếu không thể xác minh token, cần **fail closed** cho endpoint bảo vệ, không tự động biến thành anonymous success.

### 13.3. OAuth2 và OIDC không đồng nghĩa

OAuth2 chủ yếu là framework ủy quyền truy cập; OpenID Connect bổ sung identity layer và ID token. Một ID token dùng để xác định login của client **không mặc định** là access token hợp lệ để gọi mọi API. Resource server phải nhận đúng token dành cho nó và xác minh theo hợp đồng với IdP.

Tránh tự viết flow OAuth2/OIDC; dùng thư viện đã hỗ trợ PKCE, state/nonce, redirect URI validation, discovery, JWK rotation và logout/session policy phù hợp. Với web application, cookie/session ở BFF có thể thích hợp hơn việc giữ long-lived tokens trong trình duyệt.

## 14. Authorization theo URL không thay thế authorization theo đối tượng

Giả sử `GET /orders/42` yêu cầu role `ORDER_READER`. Container hoặc framework có thể xác định user thuộc role đó, nhưng vẫn chưa trả lời **đơn hàng 42 thuộc người dùng hoặc tenant nào**.

Đây là trường hợp thường dẫn tới lỗi *Broken Object Level Authorization* (BOLA/IDOR). Người dùng A đổi ID từ 42 sang 43 và vô tình xem được đơn hàng của B nếu ứng dụng chỉ kiểm tra role ở URL.

~~~mermaid
flowchart TD
    A[Authenticated principal] --> B{Has ORDER_READER role?}
    B -->|No| D[Deny]
    B -->|Yes| C{Order belongs to authorized tenant/owner?}
    C -->|No| D
    C -->|Yes| E[Read order and return permitted fields]
~~~

Chính sách thường phải tính cả:

- **Subject:** principal, tenant, nhóm, trạng thái tài khoản, delegation.
- **Action:** read, create, update, delete, approve, export.
- **Resource:** loại đối tượng, owner, tenant, classification, trạng thái.
- **Environment:** thời gian, kênh truy cập, network trust, MFA assurance nếu hệ thống yêu cầu.

Không chỉ dựa vào role để xác định quyền ở cấp hàng dữ liệu. Khi thao tác viết, đưa điều kiện owner/tenant vào query hoặc transaction nếu cần chống race:

~~~sql
UPDATE orders
SET note = ?
WHERE id = ?
  AND tenant_id = ?
  AND status = 'DRAFT';
~~~

Kiểm tra số dòng cập nhật. Nếu bằng 0, có thể resource không tồn tại, không thuộc tenant hoặc không còn trạng thái hợp lệ; quyết định response phải theo chính sách bảo mật và UX. Với nghiệp vụ quan trọng, dùng transaction, locking hoặc optimistic versioning để bảo vệ quyền và dữ liệu trước các cập nhật đồng thời.

### 14.1. 404 hay 403 khi object không thuộc user?

`403 Forbidden` diễn tả principal không được phép; `404 Not Found` có thể được dùng để tránh lộ sự tồn tại của object trong API đa tenant. Cách chọn phụ thuộc hợp đồng API và mô hình threat. Dù trả status nào, backend vẫn phải **không trả dữ liệu của người khác** và không để response time/error body tiết lộ quá nhiều thông tin.

### 14.2. Authorization trong service layer

Nên đưa policy quan trọng vào service/use case, không chỉ Controller. Nếu cùng nghiệp vụ được gọi qua HTTP, scheduled job, messaging hoặc internal API, một rule chỉ nằm ở web filter có thể bị bỏ qua. Thiết kế một policy service hoặc use case boundary có input principal đã được xác thực rõ ràng.

## 15. HTTPS, reverse proxy và security transport boundary

Trong production, request có thể đi qua:

~~~text
Browser --HTTPS--> Load balancer / reverse proxy --HTTP or HTTPS--> Tomcat
~~~

Ở mô hình TLS termination tại proxy, Tomcat có thể nhận HTTP từ proxy dù browser dùng HTTPS. Nếu cấu hình `CONFIDENTIAL` nhưng Tomcat không nhận biết request bên ngoài vốn là HTTPS, nó có thể redirect không cần thiết, tạo vòng lặp hoặc tạo URL sai scheme.

### 15.1. Quyền tin các forwarded headers

Các header như `X-Forwarded-For`, `X-Forwarded-Proto` hoặc chuẩn `Forwarded` là **dữ liệu do một hop khác gửi**. Chúng chỉ đáng tin khi:

1. Tomcat backend không cho client công khai kết nối trực tiếp bỏ qua proxy.
2. Proxy loại bỏ hoặc ghi đè các forwarded headers từ client chưa tin cậy.
3. Tomcat chỉ tin những proxy/IP được quản trị cho việc áp dụng header.
4. Lớp network giữa proxy và backend được bảo vệ phù hợp với threat model.

Tomcat có `RemoteIpValve` hỗ trợ diễn giải một số header từ trusted proxy. Ví dụ minh họa:

~~~xml
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       remoteIpHeader="x-forwarded-for"
       protocolHeader="x-forwarded-proto"
       protocolHeaderHttpsValue="https"
       internalProxies="10\.0\.0\.15" />
~~~

Địa chỉ proxy là ví dụ, cần thay bằng tập IP thực tế và bảo đảm regex đúng. Đừng copy một regex quá rộng rồi tin mọi `X-Forwarded-Proto: https` do người dùng tự gửi. Các cấu hình Connector như `proxyName`, `proxyPort`, `scheme`, `secure` cũng có mục đích khác; chọn đúng cơ chế theo topology thay vì bật tất cả.

### 15.2. HSTS, certificate và truststore

- Với public HTTPS, quản lý certificate và private key an toàn; tự động renew và kiểm tra ngày hết hạn.
- Cân nhắc HTTP Strict Transport Security (HSTS) sau khi **toàn bộ domain/subdomain liên quan** thực sự hỗ trợ HTTPS; áp dụng sai có thể khóa người dùng vào endpoint lỗi.
- Với mTLS, truststore và certificate mapping phải được quản lý, kiểm tra revocation/rotation.
- Kiểm tra các link và redirect sau login luôn dùng scheme/host hợp lệ.
- Không log Authorization header, cookie, session ID hoặc client certificate đầy đủ.

`transport-guarantee=CONFIDENTIAL` có thể hỗ trợ yêu cầu kết nối bảo mật theo Servlet container, nhưng nó không tự cấu hình một TLS Connector, certificate hợp lệ và trust boundary giữa các hop. Container security phải đi cùng vận hành TLS.

## 16. CSRF, XSS, CORS và các biện pháp liên quan

### 16.1. CSRF với cookie-based authentication

Nếu browser tự gửi session cookie trong request, một site khác có thể cố khiến browser thực hiện request thay đổi trạng thái. Các biện pháp thường là:

- CSRF token gắn với session/request và được server xác minh.
- SameSite cookie phù hợp, không dùng làm biện pháp duy nhất trong mọi flow.
- Kiểm tra Origin/Referer ở những điểm thích hợp.
- Không sử dụng GET cho thao tác thay đổi dữ liệu.
- Giới hạn content type và CORS theo use case.

Không giả định container-managed FORM tự mang đến CSRF protection hoàn chỉnh cho **toàn bộ thao tác nghiệp vụ**. Nếu ứng dụng có form cập nhật dữ liệu, phải kiểm tra cơ chế CSRF của framework hoặc thiết kế phòng vệ thích hợp.

### 16.2. XSS có thể phá bảo mật session

HttpOnly làm JavaScript không đọc được cookie trong nhiều trình duyệt, nhưng một lỗ hổng XSS vẫn có thể thực hiện các hành động với session hiện tại hoặc đọc dữ liệu hiển thị trên cùng origin. Cần output encoding theo ngữ cảnh, tránh HTML/JS injection, áp dụng CSP phù hợp và giới hạn dữ liệu nhạy cảm trong DOM.

### 16.3. CORS không phải cơ chế authentication

CORS là chính sách trình duyệt cho các request cross-origin. Cấu hình `Access-Control-Allow-Origin` không chứng minh người dùng đã đăng nhập hoặc có quyền truy cập object. Một HTTP client không phải browser có thể gọi API mà không bị ràng buộc bởi CORS.

Không trả `Access-Control-Allow-Origin: *` kèm credential cho API có cookie, và không coi CORS allowlist là thay thế kiểm tra session/token. Khi dùng proxy hoặc Filter xử lý OPTIONS preflight, đảm bảo route policies không vô tình để OPTIONS quyết định quyền của các method khác.

### 16.4. Security headers và thông tin lỗi

Các header như `Content-Security-Policy`, `X-Content-Type-Options`, `Referrer-Policy`, `Strict-Transport-Security` và `Cache-Control` cho response nhạy cảm có vai trò bổ trợ. Giá trị cụ thể phải phù hợp ứng dụng và proxy; không áp dụng chính sách CSP quá rộng hoặc chặn tài nguyên hợp lệ mà không kiểm thử.

Tránh trả stack trace, tên bảng database, đường dẫn `CATALINA_BASE`, cấu hình Realm và danh sách role nội bộ trong response lỗi. Lỗi cho client nên ngắn gọn; log nội bộ mang request ID để đội vận hành điều tra.

## 17. Filter mapping, async dispatch và đường đi không mong đợi

Với application-managed security bằng `Filter`, chính sách phải bao phủ đúng loại dispatch: `REQUEST`, `FORWARD`, `INCLUDE`, `ASYNC` và `ERROR` khi phù hợp. Ví dụ:

~~~xml
<filter-mapping>
    <filter-name>securityFilter</filter-name>
    <url-pattern>/*</url-pattern>
    <dispatcher>REQUEST</dispatcher>
    <dispatcher>ASYNC</dispatcher>
    <dispatcher>ERROR</dispatcher>
</filter-mapping>
~~~

Đây là excerpt minh họa, giả sử Filter đã được khai báo ở nơi khác và có `async-supported` phù hợp. Không chọn dispatcher types bằng cách sao chép cứng: một Filter có thể cần áp dụng ở REQUEST, trong khi chạy lại ở ASYNC/ERROR có thể tạo double-authentication hoặc lỗi state. Ngược lại, nếu ứng dụng chỉ bảo vệ request ban đầu rồi dispatch sang endpoint nội bộ không kiểm tra quyền, có thể xuất hiện đường vào ngoài dự kiến.

Quy tắc an toàn:

- Lập bản đồ mọi route, dispatch và Filter registration (kể cả annotation/registration động).
- Test cách xử lý FORWARD/INCLUDE của các trang JSP trong `WEB-INF`.
- Với async, không giả định ThreadLocal security context tự được truyền sang thread mới.
- Dùng helper/context propagation được framework hỗ trợ và cleanup trong `finally`.
- Đặt business authorization ở service để không lệ thuộc hoàn toàn vào đường đi HTTP.

Servlet security constraints áp dụng theo quy tắc của container cho URL/method, nhưng code phụ trợ và tác vụ nền không tự được bảo vệ chỉ vì Servlet của endpoint đã có annotation.

## 18. Response khi chưa xác thực và khi bị từ chối

| Tình huống | HTTP response thường phù hợp | Ghi chú |
|---|---|---|
| API không có access token hoặc token không hợp lệ | `401 Unauthorized` | Có thể kèm `WWW-Authenticate` theo chuẩn của auth scheme |
| User đã xác thực nhưng thiếu quyền | `403 Forbidden` | Không tiết lộ chính sách nội bộ quá chi tiết |
| Resource không thuộc tenant, cần che sự tồn tại | `404 Not Found` có thể phù hợp | Vẫn cần kiểm tra quyền thực sự ở DB/service |
| Container FORM cần login | Redirect/forward tới login page | Không buộc luồng HTML này thành JSON 401 |
| HTTP BASIC chưa có credential | `401` và challenge | Bảo vệ transport bằng HTTPS |
| mTLS certificate không hợp lệ | Lỗi handshake hoặc phản hồi ở TLS/proxy layer | Có thể không có HTTP response ứng dụng |
| User bị khóa hoặc IdP tạm lỗi | Tùy kiến trúc, có thể lỗi auth/service unavailable | Không fail-open cho endpoint bảo vệ |

Đừng nhầm lỗi xác thực với lỗi CORS (browser có thể báo network/CORS error dù backend trả 401 hoặc 403). Quan sát cả response headers, log proxy và backend. Không retry tự động login bằng mật khẩu liên tục khi tài khoản bị khóa.

## 19. Chọn chiến lược phù hợp

| Use case | Lựa chọn thường hợp lý | Lý do |
|---|---|---|
| WAR nội bộ trên Tomcat tập trung, role đơn giản | Container-managed Realm + constraints | Dễ tích hợp Servlet API và vận hành tập trung |
| Giao diện web có IdP/OIDC và MFA | Application-managed framework hoặc identity gateway | Hỗ trợ luồng đăng nhập hiện đại và session policy |
| REST API cho mobile/microservice dùng access token | Resource-server framework/token validation | Không cần HTML FORM và có scope/audience |
| Service-to-service yêu cầu mTLS | TLS mTLS ở hạ tầng + identity/policy ứng dụng | Xác thực workload và kiểm soát quyền từng API |
| Nhiều tenant với quyền theo object | Business authorization layer bất kể auth mechanism | URL role không đủ xác định ownership |
| Legacy ứng dụng đang dùng FORM/BASIC Tomcat | Có thể giữ tạm và nâng cấp có lộ trình | Tránh viết lại IAM trong một lần deploy chưa kiểm soát |

Tiêu chí chọn:

1. Ai sở hữu danh tính và quyền: Tomcat admin, IAM team hay development team?
2. Có cần OAuth2/OIDC, SSO, MFA, certificate-based identity không?
3. Có API client và browser sử dụng chung origin không?
4. Có quyền theo resource/tenant hoặc quyền thay đổi thường xuyên không?
5. Có nhiều Tomcat node, nhiều WAR hay nhiều service không?
6. Audit, logout, khóa tài khoản, key rotation và incident response do ai quản lý?

Không chuyển sang application-managed chỉ vì “mới hơn” nếu một mô hình Tomcat Realm đơn giản đã đáp ứng đầy đủ policy. Ngược lại, không ép JWT/OIDC vào một Realm tùy biến chỉ để giữ mọi cấu hình trong `server.xml` khi framework bảo mật chuyên dụng sẽ rõ ràng hơn.

## 20. Kiểm thử security policy theo ma trận

Tài liệu cấu hình không đủ để chứng minh một endpoint đã an toàn. Cần kiểm thử **principal × URL × method × resource owner × session/token state**.

Ví dụ chính sách:

| Request | Anonymous | REPORT_READER | REPORT_EDITOR | ADMIN |
|---|---|---|---|---|
| GET `/public/info` | Allow | Allow | Allow | Allow |
| GET `/reports/summary` | Deny | Allow | Allow nếu được cấp quyền đọc | Theo chính sách |
| POST `/reports/summary` | Deny | Deny | Allow | Theo chính sách |
| GET `/admin/audit` | Deny | Deny | Deny | Allow |
| GET `/orders/42` cùng tenant | Deny | Theo quyền order | Theo quyền order | Theo quyền object |
| GET `/orders/42` khác tenant | Deny | Deny | Deny mặc định | Chỉ allow nếu policy đa tenant cho phép |

Giá trị trong bảng chỉ minh họa. Đừng suy luận rằng `ADMIN` đương nhiên được phép mọi request; role inheritance và superuser policy phải được định nghĩa rõ. Với mỗi dòng, cần kiểm tra status, response body không rò thông tin và log quyết định phù hợp.

### 20.1. Những trường hợp ít được thử nhưng dễ sai

- Không gửi cookie/token.
- Gửi token hết hạn, sai issuer, sai audience hoặc signature sai.
- Tài khoản đã bị khóa nhưng session cũ còn hiệu lực.
- User bị thu hồi role giữa hai request.
- Request dùng HEAD, OPTIONS, PATCH hoặc method lạ bên cạnh GET/POST.
- URL có encoding khác thường, dấu chấm, dấu gạch chéo dư hoặc rewrite ở proxy.
- Endpoint không được mapping đúng với Servlet nhưng vẫn phục vụ static resource.
- Forward tới JSP trong `WEB-INF` hoặc dispatch qua ERROR/ASYNC.
- Login rồi rotate session; logout rồi thử dùng cookie/token cũ.
- Hai tenant có object ID dễ đoán gần nhau.
- Proxy mất kết nối hoặc IdP không khả dụng giữa request.

### 20.2. deny-uncovered-http-methods

Với Servlet specification hỗ trợ, một deployment descriptor có thể khai báo:

~~~xml
<deny-uncovered-http-methods />
~~~

Mục đích là từ chối những HTTP method chưa được constraint phù hợp bao phủ trên URL liên quan, tránh để method khác trở thành đường vào không được bảo vệ khi chỉ liệt kê GET/POST. Nó **không thay thế** việc thiết kế chính sách rõ cho toàn bộ URL hoặc kiểm thử method matrix.

Trước khi bật, kiểm thử OPTIONS/preflight, HEAD và các method thực sự cần cho API, tránh gây lỗi tích hợp không mong muốn. Không chỉ trông cậy vào filter trong ứng dụng khi container/proxy còn có thể diễn giải URL/method khác nhau.

### 20.3. Thử BASIC qua HTTPS

Với ứng dụng ở `/orders` và endpoint `/admin/status`:

~~~bash
# Chưa đăng nhập: kiểm tra challenge/status.
curl -i https://app.example.test/orders/admin/status

# Đăng nhập bằng BASIC: curl sẽ hỏi password tương tác.
curl -i --user demo-admin https://app.example.test/orders/admin/status
~~~

Không đưa password/token vào câu lệnh được ghi trong shell history hoặc CI log. Kết quả phụ thuộc Realm và role đã cấu hình, nên phải có ít nhất hai user test: một có role và một không có role. Không dùng tài khoản vận hành Tomcat Manager để kiểm thử quyền nghiệp vụ.

### 20.4. Thử trực tiếp backend và qua proxy

Nếu một URL được bảo vệ qua reverse proxy, kiểm tra cả:

1. URL public qua HTTPS có status/redirect đúng không.
2. Backend có bị public truy cập trực tiếp bỏ qua proxy không.
3. Proxy có xóa identity header do client gửi không.
4. Backend có nhận đúng scheme/host không sau khi bật `RemoteIpValve` hoặc cơ chế tương đương.
5. Trang login, callback OIDC và cookie domain/path có hoạt động trên domain public không.

Nếu backend nhận HTTP từ proxy nhưng ứng dụng tin mọi `X-Forwarded-Proto` và `X-User`, một client có đường vào backend trực tiếp có thể bypass trust boundary. Cần bảo vệ network và xử lý header nhất quán.

## 21. Logging, monitoring và kiểm toán security

Một hệ thống production cần quan sát authentication failure, authorization denial và lỗi của identity backend mà không ghi lộ credential.

### 21.1. Những trường nên ghi

- Timestamp và request/correlation ID.
- Context path, endpoint pattern đã chuẩn hóa, HTTP method.
- Kết quả `AUTH_SUCCESS`, `AUTH_FAILURE`, `ACCESS_DENIED`, `TOKEN_INVALID`, `SESSION_EXPIRED`.
- Identity key đã được chuẩn hóa hoặc pseudonymized khi phù hợp chính sách bảo vệ dữ liệu.
- Nguồn xác thực (Tomcat Realm, IdP, framework), nhưng không ghi secret.
- Chính sách/role/scope liên quan ở mức cần thiết để audit.
- Lý do ở dạng **mã lỗi nội bộ**, không lộ dữ liệu chứng thực cho client.
- Latency của Realm, LDAP/DB, JWK retrieval hoặc introspection.

Ví dụ log cấu trúc **minh họa**:

~~~text
timestamp=2026-11-28T10:00:00Z
request_id=8f23d2c1
context=/orders
route=/admin/status
method=GET
principal=account:internal-471
decision=ACCESS_DENIED
reason=ROLE_MISSING
auth_source=tomcat-realm
~~~

Không ghi: password, Authorization header, Bearer token, `JSESSIONID`, refresh token, private key, nguyên client certificate hoặc toàn bộ request body đăng nhập.

### 21.2. Các metric nên theo dõi

| Metric | Ý nghĩa vận hành |
|---|---|
| Login success/failure rate | Phát hiện lỗi cấu hình và brute-force/credential stuffing |
| 401/403 theo endpoint, không chỉ tổng số | Phân biệt route bị chặn đúng với regression |
| Realm/IdP latency và availability | Phát hiện nghẽn khi xác thực phụ thuộc LDAP/DB/network |
| Session count/expiry và logout rate | Phát hiện bất thường session |
| Token validation failures theo reason | Sai audience, key rotation, hết hạn, signature |
| 302 redirect loop và 400/500 ở callback | Lỗi scheme, cookie, login flow |
| Tomcat connector active threads/requests | Liên hệ sự cố security với khả năng xử lý của container |
| Rate-limit denials | Phát hiện abuse, cấu hình giới hạn quá khắt khe |

Alert chỉ dựa trên tỷ lệ 401 có thể báo sai vì client hợp lệ có thể đang thử truy cập trước login. Dùng baseline, endpoint quan trọng và thay đổi đột ngột để phân loại.

### 21.3. Auditing sau thay đổi role

Khi thu hồi quyền admin hoặc khóa tài khoản, cần xác định hiệu lực ở:

- Realm cache hoặc user database của Tomcat.
- Security context và session đã xác thực.
- JWT còn hiệu lực (có thể sống tới expiration).
- Cache quyền ở application service.
- Quyền ngoài ứng dụng như database grants hoặc object storage.

Một thay đổi trong database role không đảm bảo mọi session/token hiện có bị hủy ngay. Với hệ thống nhạy cảm cần thiết kế cơ chế revocation, session invalidation, token TTL ngắn hoặc policy lookup động.

## 22. Troubleshooting theo triệu chứng

| Triệu chứng | Khả năng thường gặp | Kiểm tra trọng tâm |
|---|---|---|
| BASIC luôn trả 401 | User không tồn tại, password/credential handler sai, Realm không được dùng | Realm scope, identity store, user status, header challenge |
| Đã login nhưng vẫn 403 | Role name trong constraint không khớp Realm hoặc role mapping sai | `security-role`, `isUserInRole()`, Realm role lookup |
| FORM login lặp vô tận | Login page bị bảo vệ, cookie session mất, proxy scheme sai | URL mapping, Cookie Path/Secure, redirects, `RemoteIpValve` |
| Một node login được, node khác mất session | Không sticky/replicate session, config khác nhau | Load balancer, session store, node version |
| Browser login được nhưng API client nhận HTML | API đang dùng FORM redirect thay vì token/401 contract | Login-config, filter chain, Accept/response |
| Token signature hợp lệ nhưng API vẫn 401 | Sai issuer, audience, expiration, key/clock skew | Token validation config, JWK cache và IdP |
| User thấy object của tenant khác | Chỉ check role ở URL, thiếu object-level authorization | Tenant ownership trong query/service |
| Mọi request sau proxy bị redirect sang HTTPS | Backend không biết TLS terminated upstream | Trusted proxy headers, Connector scheme/secure |
| CLIENT-CERT không đăng nhập được | TLS client auth chưa cấu hình, certificate không trust hoặc mapping thất bại | Handshake, truststore, Realm certificate mapping |
| CORS error trong browser nhưng curl nhận 401/403 | Preflight/header policy và auth flow khác nhau | OPTIONS, Origin, response headers, proxy |
| Logout rồi vẫn gọi API thành công | Token còn hạn hoặc session chưa hủy toàn bộ | Cookie, session store, IdP logout, refresh token |
| CSRF 403 chỉ trên POST | Thiếu CSRF token hoặc cookie/Origin không phù hợp | CSRF filter, SameSite, session state |
| Tăng latency sau khi bật Realm | Realm/LDAP/DB lookup chậm hoặc pool cạn | Thread dump, Realm timeout, connection pool |
| Spring `hasRole("ADMIN")` luôn từ chối | Authority là `ADMIN` thay vì `ROLE_ADMIN` | Mapping authority, principal claims |

### 22.1. Runbook điều tra

1. **Phân loại tầng lỗi:** TLS handshake, authentication, endpoint authorization, business authorization hay application exception.
2. **Ghi request tối thiểu:** timestamp, request ID, method, path, status, request origin, node; redact credential.
3. **Đối chiếu auth layer:** ứng dụng đang dùng Tomcat Realm, Spring Security, gateway identity hay tổ hợp có chủ đích?
4. **Xem policy hiệu lực:** web.xml, Servlet annotation, filter chain, URL mapping, security-role và dispatcher types.
5. **Xem identity/role mapping:** principal được xác thực chưa, role strings/authorities có đúng không, session/token còn hiệu lực không?
6. **Kiểm tra proxy/TLS:** trusted forwarded headers, callback URL, Secure/SameSite cookie, TLS client cert.
7. **Kiểm tra quyền object:** tenant, owner, row-level rules, workflow status và quyền ở service.
8. **Đối chiếu các node:** Tomcat version, Realm config, WAR checksum, secret/session store, identity provider availability.
9. **Sửa ở môi trường test:** thêm regression test cho case lỗi, triển khai đúng quy trình.
10. **Theo dõi sau thay đổi:** 401/403, login success, latency, rate-limit và audit events.

Không mở truy cập production bằng cách comment toàn bộ filter hoặc đổi `anyRequest().permitAll()` chỉ để xác định nguyên nhân. Nếu cần debug, dùng telemetry có giới hạn hoặc một môi trường staging với dữ liệu giả, giữ nguyên denial policy.

## 23. Bài thực hành

### Bài 1: Container-managed BASIC

Tạo một WAR đơn giản có `/admin/status` và `/public/info`. Cấu hình `web.xml` bảo vệ `/admin/*` bằng role `ADMIN`, khai báo BASIC và test Realm với user giả.

Kiểm tra bốn trường hợp: anonymous, user đúng password nhưng thiếu role, user có role, và tài khoản sai password. Xác định sự khác nhau giữa HTTP 401 và 403; không để test credential lọt vào source code production.

### Bài 2: FORM login

Tạo trang login/form-error và route `/reports/*`. Quan sát saved request, session cookie và redirect sau khi đăng nhập. Thử session hết hạn hoặc dùng một browser tab khác. Giải thích vì sao FORM không phải lựa chọn mặc định tốt cho REST API trả JSON.

### Bài 3: So sánh principal giữa container và framework

Trong staging, cấu hình một ứng dụng dùng Realm/Servlet constraint và một ứng dụng khác dùng Spring Security. Đọc Principal/role ở đúng API tương ứng, so sánh `isUserInRole` với Spring authority mapping và ghi nhận trường hợp chúng không đồng nhất.

### Bài 4: Ngăn object-level authorization bypass

Tạo hai tenant A/B, mỗi tenant có đơn hàng riêng. Cho cả hai user role `ORDER_READER`; sau đó thử truy cập order của tenant còn lại. Yêu cầu: API không trả dữ liệu trái quyền, kể cả khi người gọi đổi ID; logic được kiểm tra trong repository/service.

### Bài 5: TLS termination qua proxy

Mô phỏng client HTTPS tới proxy và proxy HTTP tới Tomcat trong môi trường lab. Kiểm tra `request.isSecure()`, login redirect, cookie Secure, và `CONFIDENTIAL` constraint. Thêm cấu hình trusted proxy phù hợp rồi xác minh redirect không lặp. Đảm bảo client trực tiếp không thể giả mạo forwarded headers ở backend.

### Bài 6: Multi-node login và logout

Triển khai hai Tomcat node hoặc hai application instances phía sau test load balancer. Quan sát login khi request qua A/B, đổi session ID, thu hồi role và logout. Ghi rõ cơ chế sticky/replication/session store và thời gian mà thay đổi quyền có hiệu lực trên từng node.

## 24. Checklist triển khai production

- Xác định **ai sở hữu authentication** cho từng nhóm request: Tomcat Realm, framework hay gateway.
- Không khai báo hai login mechanisms chồng chéo trên cùng URL nếu chưa có thiết kế tích hợp.
- Kiểm thử đầy đủ security constraints, role, HTTP method và URL patterns.
- Với Realm, lưu credential hash an toàn và bảo vệ identity backend.
- Không dùng user/role của Tomcat Manager làm role nghiệp vụ.
- Bắt buộc HTTPS, quản lý certificate/trust và proxy boundary.
- Không tin forwarded identity/protocol headers từ client không được xác thực.
- Dùng `Secure`, `HttpOnly`, `SameSite` và session lifecycle phù hợp với login flow.
- Đổi session ID sau login/nâng quyền, quản lý timeout và logout đúng lớp.
- Bảo vệ CSRF khi browser dùng cookie; phòng XSS và kiểm soát CORS riêng.
- Kiểm tra scope/audience/issuer/signature/lifetime của mọi token.
- Đặt policy theo owner/tenant và action ở service/database, không chỉ URL role.
- Từ chối truy cập khi IdP/token validation không thể xác minh theo chính sách.
- Hạn chế thông tin trong HTTP error, không log password/token/session ID.
- Có rate limiting, chống brute force, giám sát 401/403 và audit.
- Kiểm tra method ít dùng, dispatch, async context và trạng thái sau redeploy.
- Có regression tests cho quyền ở endpoint và từng object nghiệp vụ.
- Kiểm tra đồng nhất WAR, Realm, secret, session/token configuration trên các node.
- Có kế hoạch incident response cho lộ cookie, token, mật khẩu hoặc private key.

## 25. Ghi nhớ

**Container-managed security** dựa vào Servlet security constraints, login-config, Tomcat Authenticator và Realm để xác thực user và kiểm tra role đối với URL/method. Ứng dụng có thể truy vấn kết quả qua `getUserPrincipal()` và `isUserInRole()`, nhưng không nên coi role check là đủ để bảo vệ dữ liệu nghiệp vụ.

**Application-managed security** dùng Filter/framework và identity provider để xử lý session, token, OIDC/OAuth2 và các policy phức tạp. Cần phân biệt principal của framework với principal container, tránh tạo hai flow login/logout cạnh tranh nhau và bảo đảm mỗi endpoint có chủ sở hữu chính sách rõ ràng.

Dù chọn mô hình nào, các quy tắc không đổi: **TLS và trusted proxy**, **credential/session/token protection**, **deny by default**, **authorization theo object/tenant ở tầng nghiệp vụ**, **logging không lộ bí mật**, và **kiểm thử cả trường hợp bị từ chối**. Một hệ thống an toàn không chỉ đăng nhập được, mà còn luôn chặn được người đã đăng nhập khi họ cố truy cập ngoài quyền.

## Tài liệu nên đối chiếu theo phiên bản

- Apache Tomcat – **Realm Configuration HOW-TO**: nguồn user/role, Realm implementations và credential handlers.
- Apache Tomcat – **Security Considerations**: bảo vệ Tomcat, Manager, cấu hình mặc định và vận hành.
- Apache Tomcat – **Authenticator Valve** và **Remote IP Valve**: thông số liên quan đến login và reverse proxy.
- Jakarta Servlet Specification – **Security**, deployment descriptor, `@ServletSecurity`, `HttpServletRequest` và session management.
- Spring Security Reference – **Servlet Authentication**, Authorization, CSRF, OAuth2 Resource Server và Session Management, nếu chọn framework.

Các class/import và XML trong bài dùng thế hệ Jakarta Servlet cho mục đích minh họa. Với Tomcat 9/Servlet 4 và ứng dụng dùng `javax.servlet.*`, phải đổi đúng API/descriptor theo runtime. Khi triển khai thật, kiểm tra compatibility giữa JDK, Tomcat, framework, Authenticator/Realm và các phiên bản dependency; không áp dụng một default hoặc cấu hình chi tiết của nhánh Tomcat khác mà chưa đối chiếu.
