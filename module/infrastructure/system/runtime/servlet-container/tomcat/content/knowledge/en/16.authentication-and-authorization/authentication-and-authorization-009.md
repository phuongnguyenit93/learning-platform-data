# SingleSignOn Valve trong phạm vi triển khai phù hợp

Khi một tổ chức có nhiều ứng dụng web Java chạy dưới cùng một Apache Tomcat virtual Host, người dùng có thể phải đăng nhập lại mỗi khi chuyển từ ứng dụng này sang ứng dụng khác. **SingleSignOn Valve** của Tomcat hỗ trợ tái sử dụng kết quả **xác thực do Servlet container quản lý** giữa các web application trong phạm vi phù hợp, giúp người dùng truy cập những vùng được bảo vệ mà không liên tục nhập lại thông tin đăng nhập.

Điểm quan trọng nhất: đây là **cơ chế SSO ở tầng Tomcat Host**, không phải một hệ thống nhận dạng tập trung hỗ trợ mặc nhiên mọi tên miền, mọi server hay mọi framework. Nó không thay thế Realm, không thay thế phân quyền của từng ứng dụng, không tự động chia sẻ `HttpSession`, và không tương đương một Identity Provider dùng OpenID Connect (OIDC) hoặc SAML.

Bài học tập trung vào phạm vi áp dụng, luồng xác thực, cấu hình Valve, Realm và web application, cookie, logout, reverse proxy, cluster và cách kiểm chứng hành vi thật trước khi triển khai production.

## 1. Bài toán và giới hạn cơ bản

Giả sử có hai ứng dụng được triển khai dưới cùng virtual Host:

```text
https://apps.example.test/hr/       -> hr.war
https://apps.example.test/reports/  -> reports.war
```

Cả hai dùng **container-managed authentication** và cùng hệ thống Realm phù hợp. Người dùng đăng nhập để xem `/hr/private/home`, rồi chuyển sang `/reports/private/dashboard`. Nếu SingleSignOn Valve hoạt động đúng, Tomcat có thể nhận biết người dùng đã xác thực trước đó và không yêu cầu họ nhập lại mật khẩu khi truy cập tài nguyên được bảo vệ của ứng dụng thứ hai.

Những điều **không được** suy ra từ ví dụ:

- `hr.war` và `reports.war` không tự động có cùng các session attribute.
- Người dùng được phép xem dữ liệu HR chưa chắc có quyền xem báo cáo tài chính; từng ứng dụng vẫn áp dụng security constraints và role checks riêng.
- Hai ứng dụng ở `hr.example.test` và `reports.example.test` không mặc nhiên dùng chung SSO cache của cùng một Valve, ngay cả khi cookie có thể chia sẻ theo domain.
- Hai Tomcat instance độc lập phía sau load balancer không tự đồng bộ trạng thái SSO chỉ vì deploy cùng WAR và dùng cùng tên Host.
- Một ứng dụng tự lưu `session.setAttribute("user", ...)` không tự biến thành container-managed authentication được SSO Valve nhận diện.

### 1.1. Phạm vi phù hợp

| Tình huống | SingleSignOn Valve mặc định có phù hợp không? | Lý do |
|---|---|---|
| Nhiều WAR dưới các context path của **cùng Tomcat Host** | **Có thể phù hợp** | Valve tại Host chia sẻ kết quả container authentication trong phạm vi Host |
| Các WAR dùng cùng Realm và Servlet security constraints | **Là điều kiện triển khai quan trọng** | Identity và role lookup cần nhất quán, ứng dụng phải tham gia cơ chế auth của container |
| Mỗi ứng dụng có `HttpSession` riêng | **Vẫn phù hợp** | SSO không đòi hỏi các session attribute phải giống nhau |
| Nhiều virtual Host trên cùng Tomcat | **Không tự động** | Mỗi Host có scope Valve/cache riêng |
| Nhiều Tomcat node sau load balancer | **Cần thiết kế bổ sung** | Phải xét state replication/cluster SSO, cookie, routing và failover |
| Ứng dụng Spring Security tự xử lý login/bearer token | **Không tự động** | Authentication không nhất thiết được đăng ký qua Tomcat Authenticator |
| Microservices, nhiều tên miền, nhiều ngôn ngữ | **Thường không phải lựa chọn tổng quát** | Nên xem xét OIDC/OAuth 2.0 hoặc SAML qua Identity Provider |

Quyết định dùng SSO Valve cần bắt đầu từ kiến trúc deployment và cơ chế auth hiện tại, chứ không chỉ từ yêu cầu “đăng nhập một lần”.

## 2. Valve, Realm, Authenticator và HttpSession làm việc cùng nhau

Để hiểu SSO của Tomcat, cần phân biệt bốn thành phần:

| Thành phần | Vai trò | Điều nó không làm |
|---|---|---|
| **Realm** | Xác thực danh tính, cung cấp Principal và role của người dùng | Không tự quản lý SSO giữa mọi Host hoặc mọi ứng dụng |
| **Authenticator** của webapp | Thực hiện quy trình BASIC, DIGEST, FORM, CLIENT-CERT hoặc phương thức container hỗ trợ | Không tự cấp quyền ngoài security constraints của ứng dụng |
| **SingleSignOn Valve** ở Host | Liên kết/tái sử dụng kết quả xác thực container giữa các Context thuộc Host | Không phải hệ thống quản lý user, IdP hoặc shared session store |
| **HttpSession** của từng Context | Lưu trạng thái phiên trong ứng dụng đó | Không mặc nhiên được chia sẻ với webapp khác |

Trong Tomcat, Valve nằm trong pipeline của container. `SingleSignOn` thường được cấu hình dưới `<Host>` để các Context thuộc Host này đều đi qua cơ chế nhận diện SSO. Khi có xác thực thành công, container có thể liên kết danh tính với một SSO identifier và cookie tại browser. Lần truy cập tiếp theo tới một ứng dụng khác, Authenticator của ứng dụng có thể tái sử dụng danh tính đã biết theo quy tắc của Tomcat và Realm.

```mermaid
flowchart TD
    C[Browser] --> H[Tomcat Host: apps.example.test]
    H --> V[SingleSignOn Valve]
    V --> A[Context /hr: Authenticator + security constraints]
    V --> B[Context /reports: Authenticator + security constraints]
    A --> R[Realm dùng chung / nhất quán]
    B --> R
    A --> SA[HttpSession riêng của /hr]
    B --> SB[HttpSession riêng của /reports]
    V --> SSO[Trạng thái SSO tại Host]
```

Sơ đồ trên cố ý tách `HttpSession` của hai webapp. Valve cho phép dùng chung thông tin **authentication**; mỗi Context vẫn giữ vòng đời session, quyền và dữ liệu ứng dụng riêng.

## 3. Luồng đăng nhập và truy cập ứng dụng thứ hai

Một ví dụ dùng container FORM authentication:

```mermaid
sequenceDiagram
    participant B as Browser
    participant H as Host SingleSignOn Valve
    participant A as /hr Authenticator
    participant R as Realm
    participant C as /reports Authenticator
    B->>A: GET /hr/private/home (chưa login)
    A-->>B: Login form của /hr
    B->>A: POST j_security_check
    A->>R: Xác thực tài khoản
    R-->>A: Principal và roles
    A->>H: Đăng ký danh tính trong SSO
    H-->>B: SSO cookie + session cookie theo ứng dụng
    B->>C: GET /reports/private/dashboard (kèm cookie hợp lệ)
    C->>H: Tra cứu thông tin SSO
    H-->>C: Danh tính container đã biết
    C->>C: Kiểm tra roles/constraints của /reports
    C-->>B: 200 nếu được phép; 403 nếu thiếu quyền
```

Đây là luồng khái niệm. Thứ tự trao đổi nội bộ có thể thay đổi tùy Authenticator và phiên bản Tomcat. Những điểm cốt lõi là:

1. Ứng dụng A định nghĩa tài nguyên được bảo vệ; khi client chưa xác thực, Authenticator khởi động quy trình đăng nhập.
2. Realm kiểm tra tài khoản/chứng thực và xác định Principal cùng role.
3. SingleSignOn Valve liên kết kết quả xác thực với trạng thái SSO của Host.
4. Browser gửi cookie thích hợp khi gọi ứng dụng B dưới cùng phạm vi.
5. Ứng dụng B cần có cấu hình container-managed authentication phù hợp để khai thác SSO; sau khi có Principal, B vẫn kiểm tra role và constraints của chính nó.

Nếu Realm nhận diện người dùng nhưng không cấp role mà B yêu cầu, B có thể trả `403 Forbidden` dù người dùng **không phải đăng nhập lại**. Đây là phân biệt đúng giữa *authentication* (bạn là ai) và *authorization* (bạn được làm gì).

## 4. Cấu hình SingleSignOn Valve ở mức Host

Ví dụ một đoạn `conf/server.xml` minh họa Engine chứa Realm dùng chung và Host có SSO Valve:

```xml
<Engine name="Catalina" defaultHost="apps.example.test">
    <Realm className="org.apache.catalina.realm.LockOutRealm">
        <Realm className="org.apache.catalina.realm.UserDatabaseRealm"
               resourceName="UserDatabase" />
    </Realm>

    <Host name="apps.example.test"
          appBase="webapps"
          unpackWARs="true">
        <Valve className="org.apache.catalina.authenticator.SingleSignOn" />
    </Host>
</Engine>
```

**Đây là đoạn minh họa cấu trúc, không phải file `server.xml` hoàn chỉnh.** Cấu hình `UserDatabaseRealm` trong ví dụ phụ thuộc một global JNDI resource `UserDatabase` được khai báo đúng. Nó phù hợp để giải thích hoặc thử nghiệm có kiểm soát; production nên chọn Realm và kho định danh có chính sách password hashing, lifecycle, giám sát và quản trị đáp ứng yêu cầu tổ chức. Không đưa mật khẩu rõ hay tài khoản production vào file minh họa.

Về bố trí:

- `<Valve className="org.apache.catalina.authenticator.SingleSignOn" />` được đặt trong `<Host>` chứa những Context muốn tham gia SSO.
- Realm dùng chung có thể được cấu hình ở Engine hoặc cấp container phù hợp để các Context nhìn thấy nhất quán. Không để một Context âm thầm dùng Realm khác với định danh/role khác mà vẫn mong SSO đồng nhất.
- Không tạo hai Valve độc lập ở hai Host rồi giả định chúng có cùng cache.
- Sửa đúng `server.xml` của **Tomcat instance đang chạy**, thường dưới `$CATALINA_BASE/conf/server.xml` khi tách `CATALINA_BASE` khỏi bản cài.
- Sau khi đổi Valve/Realm, áp dụng quy trình restart hoặc triển khai được phiên bản Tomcat hỗ trợ; bảo đảm không làm gián đoạn tất cả backend cùng lúc.

Các thuộc tính của SingleSignOn Valve (chẳng hạn khả năng đặt cookie domain hoặc chính sách reauthentication) phải được đối chiếu với tài liệu của **đúng phiên bản Tomcat**. Không tự sao chép thuộc tính từ một phiên bản khác hay coi mọi giá trị mặc định là bất biến.

### 4.1. Vì sao không đặt SingleSignOn Valve trong từng Context?

Mục tiêu của Valve này là phối hợp nhiều Context cùng một virtual Host. Nếu mỗi webapp có một bản SSO cache độc lập ở cấp Context, chúng sẽ không chia sẻ được trạng thái xác thực theo thiết kế mong muốn. Cấu hình Host-level giúp một Valve quan sát các request thuộc những Context trong cùng Host.

### 4.2. Realm dùng chung là điều kiện quan trọng

Giả sử `/hr` kiểm tra tài khoản từ một UserDatabase còn `/reports` dùng LDAP khác với tên Principal/role không tương thích. SSO chỉ biết một danh tính đã được xác thực không bảo đảm ứng dụng khác hiểu danh tính đó theo cùng chính sách. Có thể phát sinh authorization sai hoặc quyền hiển thị không như mong đợi.

Tổ chức nên xác định:

- Nguồn danh tính nào là chính (Realm của Engine/Host hoặc cấu hình nhất quán có kiểm soát).
- Tên Principal và role được ánh xạ thế nào giữa các webapp.
- Tài khoản bị vô hiệu hóa hoặc đổi role có được cập nhật trong những phiên đã đăng nhập không.
- Ứng dụng nào yêu cầu reauthentication/MFA hoặc xác thực mạnh hơn trước thao tác nhạy cảm.

SSO Valve không tự triển khai chính sách cấp lại quyền theo thời gian thực; nếu cần thu hồi tức thì hoặc step-up authentication, phải thiết kế ở tầng bảo mật tương ứng.

## 5. Cấu hình container-managed authentication trong mỗi WAR

Chỉ thêm Valve vào Host chưa đủ. Các ứng dụng phải thực sự sử dụng cơ chế xác thực do container quản lý. Ví dụ trong `WEB-INF/web.xml` của `/hr`:

```xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>HR private pages</web-resource-name>
        <url-pattern>/private/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>employee</role-name>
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

<security-role>
    <role-name>employee</role-name>
</security-role>
```

Đối với `/reports`, có thể dùng cấu hình tương tự nhưng với role khác, ví dụ `report_viewer`. SSO giúp truyền nhận identity đã xác thực; **mỗi WAR tiếp tục quyết định quyền truy cập** dựa trên constraints của nó và roles từ Realm.

Đối với FORM authentication theo Servlet container, trang login có thể gửi thông tin tới `j_security_check`:

```jsp
<form method="post"
      action="${pageContext.request.contextPath}/j_security_check">
    <label for="user">Tên đăng nhập</label>
    <input id="user" name="j_username" autocomplete="username" required>

    <label for="pass">Mật khẩu</label>
    <input id="pass" name="j_password" type="password"
           autocomplete="current-password" required>

    <button type="submit">Đăng nhập</button>
</form>
```

Đây là ví dụ về tên field và endpoint của FORM authentication, không phải một trang login production hoàn chỉnh. Giao diện thật phải dùng HTTPS, bảo vệ khỏi XSS, áp dụng giới hạn thử mật khẩu, xử lý lỗi không lộ thông tin tài khoản, và kiểm soát các hành vi CSRF theo kiến trúc auth. Nên bắt đầu từ URL được bảo vệ để container có thể lưu request gốc và khôi phục điều hướng sau đăng nhập.

### 5.1. BASIC, FORM và các cơ chế khác

SingleSignOn Valve được thiết kế để phối hợp với các Authenticator của Tomcat và các hình thức xác thực container hỗ trợ, bao gồm những cơ chế như BASIC, DIGEST, FORM và CLIENT-CERT theo khả năng của phiên bản đang chạy.

Nhưng nếu mỗi ứng dụng dùng một cách login tự viết—ví dụ chỉ ghi `userId` vào `HttpSession` rồi tự render menu—SSO Valve không tự biết kết quả xác thực đó. Tương tự, một `Bearer` token được framework kiểm tra trong Filter chưa chắc được đăng ký thành container Principal/SSO entry của Tomcat. Việc có `JSESSIONID` không phải bằng chứng người dùng đã đi qua container authentication.

Với ứng dụng Spring Security, Jakarta Security/JASPIC hoặc gateway auth, phải kiểm tra điểm tích hợp thực tế. Không nên thêm Valve rồi khẳng định SSO đã hoạt động nếu Authenticator container không tham gia flow.

## 6. SSO cookie khác cookie HttpSession như thế nào?

Tomcat thường dùng một cookie SSO có tên **`JSESSIONIDSSO`** khi SingleSignOn Valve hoạt động theo cơ chế cookie của nó. Trong khi đó, mỗi ứng dụng vẫn có cookie session **`JSESSIONID`** gắn với Context riêng (hoặc tên cookie được cấu hình thay đổi).

| Cookie hoặc trạng thái | Phạm vi và nhiệm vụ | Có chứa toàn bộ dữ liệu user không? |
|---|---|---|
| SSO identifier, thường là `JSESSIONIDSSO` | Giúp Host/Valve nhận diện trạng thái container authentication đã liên kết | Không phải kho session attribute của các WAR |
| `JSESSIONID` của `/hr` | Liên kết request với `HttpSession` của ứng dụng HR | Không; dữ liệu session lưu phía server/Manager theo cấu hình |
| `JSESSIONID` của `/reports` | Liên kết request với `HttpSession` của ứng dụng báo cáo | Không; là session riêng của Context báo cáo |

Browser có thể có nhiều cookie cùng tên `JSESSIONID` nhưng khác `Path`. Ví dụ cookie của `/hr` áp dụng cho đường dẫn HR, còn cookie của `/reports` áp dụng cho đường dẫn Reports. Cookie SSO có thể có path ở mức Host rộng hơn. **Không dựa vào tên cookie để suy luận chính xác Path, Secure, SameSite hay Domain**; hãy xem `Set-Cookie` thực tế và cấu hình Tomcat/Context đang dùng.

```text
Browser
  ├── SSO cookie             -> danh tính container tại Host
  ├── /hr JSESSIONID         -> phiên riêng của HR
  └── /reports JSESSIONID    -> phiên riêng của Reports
```

SSO không tự đồng bộ `cart`, `preferences`, `csrfToken` hoặc đối tượng Java trong `HttpSession` giữa hai WAR. Nếu một ứng dụng cần chia sẻ dữ liệu nghiệp vụ, hãy dùng API/DB/shared store được thiết kế rõ quyền, không sử dụng SSO cookie như một kênh dữ liệu.

### 6.1. `cookieDomain` không đồng nghĩa cross-host SSO

Một số phiên bản/kiểu cấu hình cho phép đặt domain cookie của SSO. Việc mở rộng Domain chỉ ảnh hưởng **browser gửi cookie đến những hostname nào**. Nó **không** tự làm các Host hoặc JVM khác nhau có chung SSO cache, cùng Realm, session liên kết hoặc trạng thái logout.

Ví dụ `hr.example.test` và `reports.example.test` thường được Tomcat xem là hai virtual Host khác nhau nếu cấu hình độc lập. Dù browser gửi một cookie có Domain rộng cho cả hai, Host thứ hai vẫn cần biết SSO identifier đó và chính sách xác thực tương ứng. Không mở rộng cookie domain chỉ để thử “cho SSO hoạt động”: phạm vi cookie càng rộng, các ứng dụng và subdomain có khả năng nhận credential càng nhiều.

## 7. Xác thực dùng chung không phải phân quyền dùng chung

Ở tầng Servlet, một ứng dụng có thể lấy thông tin danh tính đã được container xác thực:

```java
Principal principal = request.getUserPrincipal();
String username = principal == null ? null : principal.getName();

boolean canViewReports = request.isUserInRole("report_viewer");
```

`getUserPrincipal()` phản ánh identity mà container đưa vào request. `isUserInRole()` phụ thuộc Role/Realm mapping và cấu hình security. Hai ứng dụng có thể dùng cùng Principal nhưng có constraints khác nhau:

- `/hr` cho phép role `employee` xem danh bạ nhân sự.
- `/reports` chỉ cho role `report_viewer` xem báo cáo tổng hợp.
- `/admin` yêu cầu role `administrator` và chính sách xác thực tăng cường.

Đăng nhập một lần không cấp tự động cả ba role. Mọi endpoint nhạy cảm phải được bảo vệ bằng security constraints/authorization ở tầng thích hợp, kể cả khi người dùng đã có SSO cookie hợp lệ. Với từng endpoint, phải phân biệt `401`/redirect login khi chưa xác thực với `403 Forbidden` khi đã xác thực nhưng thiếu quyền.

### 7.1. Quyền thay đổi sau khi đăng nhập

SSO có thể giữ kết quả xác thực/Principal trong một khoảng thời gian. Nếu quản trị viên thu hồi role hoặc vô hiệu hóa tài khoản, những session đã được tạo có thể chưa phản ánh ngay thay đổi theo thời điểm và cơ chế cache/revalidation.

Vì vậy, ứng dụng có yêu cầu thu hồi quyền tức thì nên có cơ chế kiểm tra trạng thái định danh tại điểm giao dịch nhạy cảm, rút ngắn thời gian tồn tại authentication state hoặc chủ động thu hồi những phiên liên quan. Các tùy chọn như reauthentication của Valve/Authenticator cần được đánh giá theo phiên bản, hiệu năng và yêu cầu an ninh; không coi việc cấu hình SSO là một hệ thống revocation thời gian thực.

## 8. Logout và vòng đời của các session liên kết

Logout thường phức tạp hơn login vì có ít nhất hai lớp trạng thái:

1. `HttpSession` của web application đang sử dụng.
2. Trạng thái SSO của Host và các session của những ứng dụng đã liên kết với identity đó.

Ví dụ một người dùng đăng nhập vào HR, sau đó truy cập Reports. Nếu ứng dụng HR chỉ xóa `session.setAttribute("loggedInUser", null)`, điều đó không chứng minh container SSO entry đã bị hủy. Browser vẫn có thể gửi cookie SSO và được xem là đã xác thực khi truy cập lại ứng dụng được bảo vệ.

Trong cơ chế SSO của Tomcat, việc hủy session có thể dẫn đến quá trình deregister và xử lý các session liên kết theo quy tắc của Valve/Authenticator. Tuy nhiên, **không nên lấy giả định “`invalidate()` của một app luôn tương đương global logout trong mọi cấu hình” làm yêu cầu bảo mật**. Hành vi thực tế còn phụ thuộc phiên bản, đường logout, cách Authenticator xử lý session, timeout, cluster và framework tích hợp.

Một quy trình logout phải được thiết kế và thử nghiệm rõ ràng:

- Kết thúc xác thực theo API/cơ chế container phù hợp, ví dụ `request.logout()` khi ứng dụng thực sự dùng container-managed authentication.
- Xử lý `HttpSession.invalidate()` theo vòng đời và dữ liệu của ứng dụng; tránh tự tạo session mới không cần thiết trong response logout.
- Kiểm tra SSO entry/cookie đã không còn cho phép tái xác thực âm thầm ở các ứng dụng còn lại theo chính sách yêu cầu.
- Bảo đảm các request đang chạy và tác vụ async không tiếp tục thực hiện hành động nhạy cảm chỉ vì đã đọc quyền trước logout.
- Với logout toàn hệ thống, xác nhận cả `/hr` lẫn `/reports` không còn vào được trang bảo vệ nếu chưa xác thực lại.

### 8.1. Session timeout khác logout chủ động

Một `HttpSession` hết hạn do không hoạt động có thể được xử lý khác với logout chủ động. Nếu SSO còn trạng thái hợp lệ, request mới có thể được tái xác thực ở ứng dụng mà không hiện form login tùy cơ chế và chính sách của Tomcat. Vì vậy, **session timeout của một WAR không tự bảo đảm người dùng bị đăng xuất khỏi toàn bộ Host**.

Nếu chính sách bảo mật yêu cầu thời hạn xác thực tuyệt đối, idle timeout toàn hệ thống hoặc reauthentication khi thao tác nhạy cảm, cần triển khai và kiểm thử riêng. Không chỉ dựa vào `<session-timeout>` trong `web.xml` của một ứng dụng.

## 9. HTTPS, reverse proxy và thuộc tính cookie

Trong production, các ứng dụng SSO thường chạy phía sau Nginx, Apache HTTP Server, HAProxy hoặc một load balancer. Nếu TLS kết thúc ở reverse proxy, Tomcat có thể nhận kết nối HTTP nội bộ. Cần cấu hình đúng scheme, host, port và trạng thái secure của request để redirect và cookie behavior không sai lệch.

Những điểm cần kiểm soát:

- Luồng đăng nhập và mọi trang bảo vệ chỉ đi qua HTTPS từ client; redirect từ HTTP sang HTTPS được thực hiện an toàn.
- SSO cookie và session cookie có `Secure`, `HttpOnly`, `SameSite` phù hợp với kiến trúc thực tế và cơ chế Tomcat/Context hỗ trợ.
- Cookie domain và path hẹp nhất có thể mà vẫn đáp ứng luồng SSO dự kiến; không nới rộng Domain tới toàn bộ subdomain khi không cần.
- Reverse proxy truyền đúng host/scheme với cơ chế đã được thiết lập tin cậy (ví dụ `RemoteIpValve`/Connector proxy attributes phù hợp).
- Chỉ tin các header `Forwarded`/`X-Forwarded-*` từ proxy được phép; không chấp nhận giá trị do client Internet tự giả mạo để quyết định `isSecure()`, redirect hoặc URL tuyệt đối.
- Không log `Cookie`, `Set-Cookie`, Authorization header, password form hoặc SSO identifier vào access log/tracing.

Ví dụ hành vi lỗi thường gặp: browser đã truy cập `https://apps.example.test/hr/`, nhưng Tomcat nghĩ request có scheme HTTP và tạo redirect tới HTTP hoặc cookie thiếu thuộc tính mong muốn. Cần sửa trust boundary và proxy configuration thay vì tắt yêu cầu `CONFIDENTIAL` hay bỏ `Secure` trên cookie để “chạy được”.

### 9.1. Kiểm tra cookie mà không để lộ credential

Khi chẩn đoán bằng browser Developer Tools, xem response `Set-Cookie` sau login và request cookies khi truy cập ứng dụng B. Chỉ ghi nhận tên cookie, Path, Domain, Secure, HttpOnly, SameSite và trạng thái có/không; **che hoàn toàn giá trị cookie** trong ticket, ảnh chụp màn hình và log.

Một cookie SSO còn tồn tại trong browser nhưng không ánh xạ được tới entry trong Valve có thể dẫn đến yêu cầu đăng nhập lại. Ngược lại, cookie được gửi sai scope hoặc thiếu flag bảo mật có thể gây vấn đề phiên và tăng bề mặt tấn công.

## 10. Triển khai nhiều Tomcat instance và cluster

SingleSignOn Valve thông thường duy trì trạng thái của nó trong phạm vi Tomcat instance/Host. Nếu hai backend có cùng cấu hình nhưng chạy ở hai JVM độc lập, một SSO identifier được tạo ở node A không mặc nhiên được node B công nhận.

```mermaid
flowchart TD
    U[Browser với SSO cookie] --> LB[Load balancer]
    LB --> A[Tomcat node A: Host + SSO cache A]
    LB --> B[Tomcat node B: Host + SSO cache B]
    A -.->|Không có shared state mặc định| B
    A --> R[Realm / identity source]
    B --> R
```

Điều này có thể tạo lỗi “đã đăng nhập nhưng thỉnh thoảng bị hỏi lại” khi load balancer gửi các request tới node khác. Sticky session có thể giảm hiện tượng trong một số kiến trúc nhưng không thay thế shared SSO state, không bảo đảm failover và không giải quyết toàn bộ trường hợp phân phối nhiều Context.

Với Tomcat clustering, một số phiên bản cung cấp **ClusterSingleSignOn Valve** để phối hợp trạng thái SSO giữa các node, ví dụ class `org.apache.catalina.ha.authenticator.ClusterSingleSignOn`. Cần kiểm tra đúng tài liệu Tomcat đang dùng, cấu hình Cluster và cơ chế replication phù hợp; **thay tên Valve không đủ để tạo SSO cluster hoạt động**.

Các điểm phải kiểm thử:

1. Người dùng đăng nhập qua node A, sau đó request thuộc ứng dụng khác được chuyển sang node B.
2. Node A restart hoặc mất kết nối khi người dùng vẫn có SSO cookie.
3. Session của một Context hết hạn; các Context khác còn phiên và user có thể truy cập theo chính sách mong muốn.
4. Logout trên node B có loại bỏ authentication state liên quan ở node A không.
5. Replication network bị chậm hoặc phân vùng; hệ thống phản ứng thế nào khi không chắc trạng thái SSO còn hợp lệ.
6. Role/account bị thu hồi: các node có tiếp tục tin vào Principal đã cache không.

**SSO replication không đồng nghĩa `HttpSession` replication.** Nếu ứng dụng HR cần bảo toàn session state sau failover, vẫn phải thiết kế Manager/session persistence/replication hoặc store ngoài riêng. SSO chỉ giải quyết phần danh tính, không phục hồi tự động các object trong session của từng WAR.

## 11. Khi nào nên dùng OIDC/SAML thay cho Valve?

SingleSignOn Valve phù hợp nhất khi các ứng dụng nằm trong cùng phạm vi Tomcat Host và dùng container-managed authentication qua Realm được quản trị chung. Nếu yêu cầu rộng hơn, một Identity Provider (IdP) thường là lựa chọn tốt hơn.

| Nhu cầu | SingleSignOn Valve | OIDC/SAML với IdP |
|---|---|---|
| Hai WAR cùng Host/Realm, auth do Tomcat quản lý | Đơn giản, có thể phù hợp | Có thể dùng nhưng thường nhiều thành phần hơn |
| Ứng dụng khác domain hoặc khác nền tảng | Không giải quyết tổng quát | Thiết kế cho liên kết danh tính qua hệ thống |
| MFA, step-up authentication, account lifecycle tập trung | Cần tích hợp/chính sách bổ sung | Thường có cơ chế phù hợp tại IdP |
| API/mobile nhận access token | Không thay thế token-based auth | OIDC/OAuth 2.0 đáp ứng nhiều luồng sử dụng phù hợp |
| Ứng dụng do framework tự quản lý login | Không tự động tương thích | Thư viện/framework thường hỗ trợ chuẩn liên kết |
| Federated identity từ nhiều tổ chức | Không phải mục tiêu của Valve | Phù hợp hơn với giao thức federation |

Không nên xây dựng một IdP tùy biến bằng cách chia sẻ cookie Tomcat tới nhiều tên miền. Cookie, CORS và reverse proxy là các cơ chế truyền request; chúng không thay thế protocol validation, token signature, issuer/audience, nonce/state, logout và trust model của một hệ thống federation.

## 12. Quy trình thử nghiệm tích hợp SSO

Trước khi bật trong production, triển khai thử hai WAR với security constraints rõ ràng ở cùng Host, ví dụ `/hr` và `/reports`. Dùng browser sạch/incognito, ghi lại build ID của hai WAR và hostname đang truy cập.

### 12.1. Kịch bản đăng nhập thành công

1. Mở `https://apps.example.test/hr/private/home` khi chưa có cookie.
2. Xác nhận container đưa tới trang FORM login của HR.
3. Đăng nhập bằng tài khoản test có role `employee` và `report_viewer`.
4. Xác nhận HR truy cập được, và kiểm tra browser có session cookie cùng cookie SSO theo cấu hình.
5. Mở `https://apps.example.test/reports/private/dashboard` trong cùng browser profile.
6. Xác nhận không cần điền lại password và Reports kiểm tra được identity/role thích hợp.
7. Kiểm tra browser ở chế độ incognito khác vẫn bị yêu cầu đăng nhập; tránh nhầm session được chia sẻ qua browser profile.

### 12.2. Kịch bản phân quyền

Đăng nhập tài khoản chỉ có role `employee`, không có `report_viewer`. HR vẫn được truy cập nhưng Reports phải chặn tài nguyên cần `report_viewer`. **Nếu cả hai đều cho phép truy cập bất chấp roles, đó là lỗ hổng authorization, không phải thành công của SSO.**

### 12.3. Kịch bản logout và hết hạn

- Logout tại HR rồi truy cập lại cả HR và Reports; đối chiếu chính sách global logout dự kiến.
- Để session HR timeout nhưng session Reports chưa timeout, quan sát hành vi reauthentication của Tomcat.
- Đăng nhập lại và kiểm tra session ID thay đổi phù hợp, không giữ phiên cũ ngoài ý muốn.
- Thử login và logout trong hai tab gần như cùng thời điểm; đảm bảo request cũ không tiếp tục ghi dữ liệu nhạy cảm sau logout nếu nghiệp vụ yêu cầu hủy quyền.

### 12.4. Kịch bản sai Host, sai Realm và failover

- Đưa ứng dụng B sang một virtual Host khác trong môi trường thử nghiệm; xác nhận không kỳ vọng SSO tự động qua Valve của Host A.
- Tạm dùng Realm không nhất quán ở B và xác định lỗi authentication/authorization, sau đó khôi phục cấu hình đúng.
- Với cluster, đăng nhập tại A rồi chuyển route tới B, restart A và thực hiện logout khi đang ở B.
- Kiểm tra khi TLS termination hoặc reverse proxy thay đổi hostname/path; đảm bảo cookie không biến mất hoặc bị gửi tới nơi ngoài dự kiến.

## 13. Cách chẩn đoán khi SSO không hoạt động

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Đã login ở HR nhưng Reports vẫn yêu cầu password | Hai ứng dụng khác Host, B không dùng container authentication, SSO cookie không được gửi hoặc trạng thái không có ở Valve | Xem virtual Host, Context security constraints, cookie Path/Domain và request trace đã che giá trị cookie |
| Cookie `JSESSIONID` có nhưng không có trải nghiệm SSO | Chỉ có session ứng dụng, không có container-managed login/SSO registration | Kiểm tra FORM/BASIC Authenticator, Realm và SSO Valve ở Host |
| Đăng nhập được nhưng sang Reports nhận `403` | Realm không cấp role Reports yêu cầu hoặc role mapping không khớp | So sánh `security-constraint`, Principal và `isUserInRole` ở môi trường kiểm thử |
| Chỉ một số backend yêu cầu login lại | SSO cache không chia sẻ giữa các Tomcat node | Kiểm tra backend ID, sticky routing, ClusterSingleSignOn và trạng thái replication |
| Đăng xuất ở HR nhưng Reports vẫn vào được | Logout chỉ xóa attribute/session của HR hoặc SSO state chưa bị vô hiệu theo thiết kế | Kiểm tra `request.logout()`, invalidate, session linkage và test sau logout |
| Sau đổi role, người dùng vẫn giữ quyền cũ | Principal/SSO/session đã cache role | Kiểm tra chiến lược revalidation, revocation và authorization ở giao dịch nhạy cảm |
| HTTPS redirect loop hoặc cookie không được giữ | Tomcat nhận sai scheme/secure khi ở sau proxy | Xem trusted proxy, connector attributes, secure cookie và `CONFIDENTIAL` |
| Một số subdomain hoạt động, số khác lỗi | Cookie Domain/Path và virtual Host/cache khác nhau | Kiểm tra scope Host, không chỉ dựa vào cookieDomain |
| SSO hoạt động tại dev nhưng hỏng production | Khác Realm, proxy, Host, version Tomcat, cấu hình clustering | So sánh deployment/configuration đã lưu và smoke test từng backend |

Khi chẩn đoán, có thể dùng log của container authentication/Realm/Valve ở mức phù hợp trong môi trường được phép, cùng access log có request ID và backend ID. Không in tài khoản/mật khẩu, SSO ID hoặc session ID. Nếu cần bật debug logging, giới hạn phạm vi và thời gian; sau khi xử lý phải khôi phục mức log an toàn.

## 14. Giám sát, thay đổi cấu hình và rollback

Với SingleSignOn Valve, cần theo dõi cả trải nghiệm đăng nhập và tác động tới hệ thống:

- Tỷ lệ đăng nhập thành công/thất bại, thời gian Realm xác thực và tỷ lệ retry.
- Số lượt truy cập ứng dụng B phải login lại sau khi đã login ứng dụng A (được đo bằng sự kiện đã ẩn danh phù hợp).
- Tỷ lệ `401`/`403`/redirect login theo Context, Host và backend.
- Logout thành công theo chính sách đã định, gồm kiểm thử ở các ứng dụng liên kết.
- Tình trạng lỗi cache/replication nếu triển khai cluster SSO.
- Khả năng thu hồi quyền khi account bị khóa, khi đổi role và khi user yêu cầu logout.

Quy trình thay đổi production nên gồm:

1. Lưu phiên bản cấu hình `server.xml`, Realm, security constraints và đường định tuyến trước khi sửa.
2. Tái hiện trong môi trường tương đương, kiểm tra login → chuyển Context → authorization → logout → re-login.
3. Triển khai từng node, bảo đảm các node còn lại giữ capacity; nếu phải restart, drain request phù hợp.
4. Smoke test bằng browser có cookie sạch và tài khoản test đủ/quá ít quyền.
5. Theo dõi tăng đột biến login redirect, `403` và lỗi phiên sau rollout.
6. Khi lỗi, khôi phục cấu hình được biết là ổn định, đánh giá trạng thái cookie/session hiện có và yêu cầu re-login nếu cần thiết.

Không ép tất cả người dùng giữ nguyên session sau một thay đổi auth lớn nếu chính sách bảo mật đòi hỏi thu hồi; ngược lại, cũng không tùy tiện xóa toàn bộ session chỉ để che một lỗi cookie domain chưa được điều tra.

## 15. Checklist trước khi chấp nhận thiết kế

- [ ] Các webapp thực sự thuộc **cùng Tomcat virtual Host**; đã xác nhận hostname, alias và Context path.
- [ ] SingleSignOn Valve được cấu hình ở Host phù hợp, không giả định một Valve ở Context sẽ chia sẻ authentication với Context khác.
- [ ] Các ứng dụng sử dụng container-managed authentication tương thích và có security constraints rõ ràng.
- [ ] Realm/Principal/role mapping nhất quán giữa các Context; role checks vẫn tách biệt theo ứng dụng.
- [ ] Đã phân biệt SSO cookie với `JSESSIONID` của từng ứng dụng; không nhầm SSO với session attribute sharing.
- [ ] Cookie áp dụng Secure/HttpOnly/SameSite/Path/Domain đúng chính sách và chỉ truyền qua HTTPS.
- [ ] Reverse proxy truyền host/scheme đáng tin cậy, không tin `X-Forwarded-*` do client tùy ý cung cấp.
- [ ] Với nhiều node, đã kiểm tra shared SSO state, sticky routing, failover, replication và logout.
- [ ] Global logout, session timeout, role revocation và client disconnect được định nghĩa và kiểm thử, không chỉ giả định.
- [ ] Không dựa vào SSO Valve để giải quyết nhu cầu IdP, OIDC/SAML, MFA hay cross-domain identity mà nó không đảm nhiệm.
- [ ] Đã có log/metrics không lộ cookie hoặc credential, test browser sạch và kế hoạch rollback cấu hình.

## Kết luận

`org.apache.catalina.authenticator.SingleSignOn` giúp các web application được bảo vệ bằng **xác thực do Tomcat container quản lý** tái sử dụng danh tính trong phạm vi một **virtual Host** phù hợp. Để hoạt động an toàn, cần đặt Valve đúng Host, dùng Realm nhất quán, khai báo security constraints cho từng WAR và bảo vệ cookie/HTTPS. SSO chỉ chia sẻ trạng thái authentication theo cơ chế của Tomcat; nó không tự chia sẻ `HttpSession`, không trao quyền cho mọi ứng dụng và không giải quyết sẵn cross-host, cross-node hay federation. Hãy lựa chọn SSO Valve cho kiến trúc thật sự phù hợp, và luôn xác minh cả **login, phân quyền, logout, timeout, failover và thu hồi quyền** trước khi vận hành production.
