# Các phương thức xác thực theo cấu hình ứng dụng

Trong Apache Tomcat, **xác thực (authentication)** trả lời câu hỏi *người gửi request là ai?*, còn **phân quyền (authorization)** trả lời *danh tính đó được làm gì?*. Với ứng dụng Servlet, một cách tiêu chuẩn để yêu cầu container xác thực là khai báo **security-constraint** và **login-config** trong **WEB-INF/web.xml**, đồng thời cấu hình **Realm** để Tomcat xác minh thông tin đăng nhập và tra cứu vai trò (role).

Tomcat hỗ trợ các phương thức xác thực theo Servlet specification như **BASIC**, **FORM**, **DIGEST** và **CLIENT-CERT**. Một số cơ chế khác, ví dụ **SPNEGO/Kerberos**, là khả năng tích hợp chuyên biệt cần cấu hình bổ sung. Việc chọn phương thức phụ thuộc vào loại client, cách truyền thông tin xác thực, yêu cầu trải nghiệm người dùng và kiến trúc hạ tầng TLS, proxy, SSO.

Bài thuộc chương **Xác thực và phân quyền** của module vận hành Tomcat. Mục tiêu là đọc được cấu hình bảo vệ URL, so sánh các phương thức, hiểu luồng xử lý, biết mối liên hệ giữa login-config, Realm và role, đồng thời có checklist triển khai và điều tra lỗi bảo mật ở production.

## 1. Phân biệt xác thực, phân quyền và quản lý phiên

Ba việc này liên quan nhưng không giống nhau:

| Khái niệm | Câu hỏi | Cơ chế điển hình |
|---|---|---|
| Authentication | Request thuộc về người dùng nào? | BASIC, FORM, DIGEST, CLIENT-CERT |
| Authorization | Người dùng có quyền truy cập URL hoặc thao tác này không? | security-constraint, security-role, isUserInRole |
| Session management | Sau khi đăng nhập, làm sao liên kết các request? | HttpSession, JSESSIONID, session timeout |
| Transport security | Dữ liệu trên đường truyền có được bảo vệ? | HTTPS/TLS, proxy và user-data-constraint |

Một request có thể được xác thực thành công nhưng bị từ chối vì không có role cần thiết: thông thường là HTTP **403 Forbidden**. Một request chưa có danh tính nhưng cần xác thực thường được đưa qua luồng challenge/login theo phương thức đang dùng.

Ví dụ:

~~~text
GET /orders/admin/report

A: chưa đăng nhập
   -> cần thực hiện authentication

B: đăng nhập với role customer
   -> đã xác thực nhưng không đủ role admin

C: đăng nhập với role admin
   -> được container cho đi tiếp, rồi ứng dụng xử lý nghiệp vụ
~~~

Không nên xem việc đăng nhập thành công là đủ để được phép gọi mọi API. Bảo vệ nghiệp vụ vẫn phải dựa trên những quyền cụ thể.

## 2. Tomcat xử lý request được bảo vệ như thế nào?

Một luồng đơn giản:

~~~mermaid
flowchart TD
    R["Request HTTP tới URL"]
    C{"URL và HTTP method có security-constraint?"}
    T{"Có yêu cầu CONFIDENTIAL?"}
    TLS["Bảo đảm kết nối HTTPS hoặc xử lý chuyển hướng phù hợp"]
    A{"Đã xác thực?"}
    Login["Thực hiện BASIC / FORM / DIGEST / CLIENT-CERT"]
    Role{"Danh tính đủ role?"}
    Deny["403 Forbidden"]
    Servlet["Servlet / Filter / Controller xử lý"]
    Public["Tiếp tục theo các quy tắc khác"]

    R --> C
    C -->|"Không"| Public
    C -->|"Có"| T
    T -->|"Có"| TLS
    T -->|"Không"| A
    TLS --> A
    A -->|"Chưa"| Login
    Login --> A
    A -->|"Có"| Role
    Role -->|"Không"| Deny
    Role -->|"Có"| Servlet
~~~

Sơ đồ khái niệm; phản hồi thực tế có thể là 401, 302, 403 hoặc lỗi TLS tùy cơ chế. Các constraint có thể kết hợp hoặc chồng lấp; thứ tự đánh giá tuân theo Servlet specification.

Trong Tomcat, các Authenticator Valve và Realm tham gia quá trình xác thực; container áp dụng ràng buộc trước khi chuyển request tới code ứng dụng.

Điểm quan trọng: **login-config quyết định cách xác thực, còn security-constraint quyết định URL nào cần bảo vệ và role nào được truy cập**. Chỉ khai báo login-config mà không có constraint tương ứng không tự động khóa toàn bộ ứng dụng.

## 3. Ba khối cấu hình quan trọng trong web.xml

Một ví dụ cho Jakarta Servlet 6.0 trên Tomcat 10.1:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="
           https://jakarta.ee/xml/ns/jakartaee
           https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <security-constraint>
        <web-resource-collection>
            <web-resource-name>Admin area</web-resource-name>
            <url-pattern>/admin/*</url-pattern>
        </web-resource-collection>

        <auth-constraint>
            <role-name>admin</role-name>
        </auth-constraint>

        <user-data-constraint>
            <transport-guarantee>CONFIDENTIAL</transport-guarantee>
        </user-data-constraint>
    </security-constraint>

    <login-config>
        <auth-method>BASIC</auth-method>
        <realm-name>Orders Administration</realm-name>
    </login-config>

    <security-role>
        <role-name>admin</role-name>
    </security-role>
</web-app>
~~~

Các thành phần:

- **web-resource-collection:** URL pattern và, nếu khai báo, HTTP method cần bảo vệ.
- **auth-constraint:** role được phép. Không có danh sách role cần được xem xét rất cẩn thận vì ngữ nghĩa khác với không có auth-constraint.
- **user-data-constraint:** ràng buộc yêu cầu bảo mật đường truyền.
- **login-config:** chọn cơ chế authentication.
- **security-role:** khai báo role mà ứng dụng sử dụng.

### 3.1. URL pattern và HTTP method

Ví dụ:

~~~xml
<web-resource-collection>
    <web-resource-name>Billing API</web-resource-name>
    <url-pattern>/api/billing/*</url-pattern>
    <http-method>GET</http-method>
    <http-method>POST</http-method>
</web-resource-collection>
~~~

Constraint này liệt kê GET/POST; nếu endpoint còn xử lý PUT, DELETE, PATCH hoặc các method khác, cần kiểm tra chúng có được bảo vệ bằng constraint khác hay không.

Một lỗi thường gặp là chỉ bảo vệ GET/POST, để các HTTP method khác không bị ràng buộc theo dự kiến. Nếu mục tiêu bảo vệ mọi method, thường an toàn hơn là **không liệt kê http-method**, để collection áp dụng lên tất cả method.

Tomcat cũng có cơ chế phát hiện một số method không được constraint bảo vệ trong quá trình deploy, tùy cấu hình như **denyUncoveredHttpMethods**, nhưng không nên dựa vào cảnh báo để thay thế thiết kế đúng.

### 3.2. Role-name và auth-constraint

~~~xml
<auth-constraint>
    <role-name>admin</role-name>
    <role-name>operator</role-name>
</auth-constraint>
~~~

Người dùng có ít nhất một role được phép có thể vượt qua ràng buộc role tương ứng.

Phân biệt:

- **Có auth-constraint với role-name:** yêu cầu những role được khai báo.
- **Có auth-constraint nhưng không chứa role-name:** ràng buộc từ chối truy cập đối với resource tương ứng.
- **Không có auth-constraint:** không tự động yêu cầu role theo cơ chế đó; nếu cần bảo vệ phải khai báo rõ.

Dùng role-name cụ thể, thống nhất cách viết hoa/thường với Realm. Không dùng role rộng chỉ để tiện thử nghiệm rồi quên thu hẹp trước production.

### 3.3. CONFIDENTIAL không thay thế phân quyền

~~~xml
<user-data-constraint>
    <transport-guarantee>CONFIDENTIAL</transport-guarantee>
</user-data-constraint>
~~~

Ràng buộc này yêu cầu bảo mật đường truyền, thường là HTTPS. Nó không tạo danh tính và không cấp role.

Khi Tomcat đứng sau reverse proxy/TLS terminator, cấu hình Connector, scheme/secure, redirectPort và proxy forwarding phải phản ánh đúng luồng thực tế. Nếu Tomcat nhận request HTTP ở backend mà không nhận biết kết nối TLS từ proxy, có thể xuất hiện redirect loop hoặc xử lý sai transport guarantee.

## 4. BASIC authentication

**HTTP BASIC** là cơ chế đơn giản: client gửi username/password trong header **Authorization** theo chuẩn Basic, sau khi server trả challenge hoặc theo cách client chủ động gửi thông tin.

Ví dụ cấu hình:

~~~xml
<login-config>
    <auth-method>BASIC</auth-method>
    <realm-name>Orders Protected Area</realm-name>
</login-config>
~~~

Luồng:

~~~mermaid
sequenceDiagram
    participant U as Browser / API client
    participant T as Tomcat
    participant Realm as Configured Realm
    participant App as Protected servlet

    U->>T: GET /admin/report
    T-->>U: 401 + WWW-Authenticate: Basic realm=...
    U->>T: GET + Authorization: Basic ...
    T->>Realm: Kiểm tra username / password
    Realm-->>T: Principal + roles hoặc thất bại
    T->>T: Kiểm tra role admin
    T->>App: Chuyển request nếu được phép
    App-->>U: 200 OK
~~~

**Không nhầm Base64 với mã hóa.** Header Basic chứa dữ liệu có thể giải mã; phải dùng HTTPS. Không ghi giá trị Authorization vào access log, analytics, tracing hoặc log ứng dụng.

### 4.1. Điểm mạnh và hạn chế

Ưu điểm:

- Đơn giản, nhiều HTTP client có sẵn.
- Dễ sử dụng với API nội bộ đã được bảo vệ bằng TLS.
- Không cần trang login riêng.

Hạn chế:

- Browser có thể hiển thị hộp thoại đăng nhập do trình duyệt quản lý.
- Logout thuần Basic không có cơ chế chuẩn thuận tiện như session form login; client có thể tiếp tục giữ credentials.
- Client thường gửi lại credentials trên các request cần thiết.
- Nếu bị lộ header, username/password có nguy cơ bị sử dụng lại.

BASIC phù hợp với một số API/client được kiểm soát, nhưng đối với ứng dụng web có trải nghiệm đăng nhập riêng, FORM hoặc cơ chế identity provider chuyên dụng thường phù hợp hơn.

### 4.2. Ví dụ kiểm thử với curl

~~~bash
curl --fail-with-body --user demo:example-password \
     https://example.com/orders/admin/report
~~~

Chỉ dùng tài khoản thử nghiệm và môi trường được phép. Lưu ý command line credentials có thể xuất hiện trong shell history hoặc danh sách process; khi kiểm thử production nên dùng cơ chế quản lý secret an toàn hơn.

## 5. FORM authentication

**FORM authentication** dùng trang đăng nhập do ứng dụng cung cấp. Container vẫn thực hiện phần xác thực theo Servlet contract, còn ứng dụng chủ động thiết kế giao diện login và trang lỗi.

Cấu hình:

~~~xml
<login-config>
    <auth-method>FORM</auth-method>
    <form-login-config>
        <form-login-page>/WEB-INF/views/login.jsp</form-login-page>
        <form-error-page>/WEB-INF/views/login-error.jsp</form-error-page>
    </form-login-config>
</login-config>
~~~

Trong Tomcat, login page và error page cần tồn tại và truy cập được theo cơ chế forward của container. Không nên vô tình dùng security-constraint khiến trang đăng nhập không thể hiển thị hoặc tạo vòng lặp.

### 5.1. Các field và endpoint đặc biệt

Servlet FORM login sử dụng:

- **j_username**: tên người dùng.
- **j_password**: mật khẩu.
- **j_security_check**: endpoint xử lý form authentication của container.

Ví dụ JSP login page:

~~~jsp
<%@ page contentType="text/html; charset=UTF-8" %>
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<c:url value="/j_security_check" var="loginAction" />

<form method="post" action="${loginAction}">
    <label for="username">Username</label>
    <input id="username" name="j_username"
           autocomplete="username" required>

    <label for="password">Password</label>
    <input id="password" name="j_password"
           type="password" autocomplete="current-password" required>

    <button type="submit">Sign in</button>
</form>
~~~

**j_security_check** không phải một Servlet tự viết tùy ý. Container nhận request login theo cơ chế FORM. Dùng đường dẫn đã được tạo theo Context root của ứng dụng; không trỏ form đến một endpoint login tự tạo có tên khác mà vẫn kỳ vọng container FORM xử lý tự động.

Phần ví dụ sử dụng Jakarta Tags tương thích môi trường Jakarta. Nếu dự án không dùng JSTL/Tags, có thể dựng form action đúng Context path bằng cơ chế view khác; không quên dependency tag library.

### 5.2. Luồng bảo vệ URL của FORM

~~~mermaid
sequenceDiagram
    participant Browser
    participant Tomcat
    participant Realm
    participant App

    Browser->>Tomcat: GET /admin/dashboard
    Tomcat->>Tomcat: Lưu request cần bảo vệ
    Tomcat-->>Browser: Hiển thị login form
    Browser->>Tomcat: POST j_security_check (j_username, j_password)
    Tomcat->>Realm: Xác minh credentials
    Realm-->>Tomcat: Principal và roles
    Tomcat->>Tomcat: Thiết lập trạng thái xác thực
    Tomcat-->>Browser: Quay lại request được lưu
    Browser->>Tomcat: Tiếp tục GET /admin/dashboard
    Tomcat->>Tomcat: Kiểm tra role
    Tomcat->>App: Cho phép request
    App-->>Browser: Nội dung dashboard
~~~

Mô tả này là luồng điển hình khi một client truy cập URL được bảo vệ trước. Hành vi chính xác, lưu request và cơ chế redirect/forward có thể khác theo trạng thái session và cấu hình container.

### 5.3. Những lỗi FORM hay gặp

- Form gửi sai tên field, ví dụ username thay vì j_username.
- Sai action hoặc thiếu context path.
- Trang login không có trên WAR hoặc bị redirect loop.
- Trang lỗi trỏ sai vị trí.
- Session mất giữa lúc hiện form và lúc gửi credentials.
- Reverse proxy thay đổi scheme/path khiến cookie không được gửi lại.
- Realm không thấy user hoặc user không có role yêu cầu.
- CSRF protection ở tầng ứng dụng/framework không tương thích hoặc chưa được thiết kế.

FORM authentication xác minh credentials qua container, nhưng **không tự cung cấp toàn bộ cơ chế chống CSRF, quản lý logout, rate limiting hay MFA** cho mọi ứng dụng. Các yêu cầu này cần bổ sung bằng thiết kế và hạ tầng phù hợp.

## 6. DIGEST authentication

**HTTP DIGEST** tránh gửi trực tiếp mật khẩu qua header kiểu Basic bằng cách sử dụng cơ chế challenge/response dựa trên giá trị băm. Cấu hình dạng:

~~~xml
<login-config>
    <auth-method>DIGEST</auth-method>
    <realm-name>Orders Digest Area</realm-name>
</login-config>
~~~

Luồng khái niệm:

1. Client gọi URL được bảo vệ.
2. Server trả 401 cùng WWW-Authenticate: Digest, realm, nonce và thông số liên quan.
3. Client tính response theo thuật toán được hỗ trợ và gửi Authorization: Digest.
4. Tomcat/Realm kiểm tra response và role.
5. Nếu hợp lệ, request được tiếp tục xử lý.

DIGEST có những yêu cầu và giới hạn riêng:

- Client phải hỗ trợ scheme và thuật toán mà container sử dụng.
- Realm và credential storage phải tương thích với cơ chế xác minh digest.
- Thay đổi tên realm có thể ảnh hưởng giá trị được dùng để tính digest.
- Digest không thay thế HTTPS: TLS còn bảo vệ đường truyền, cookies, response, nội dung request và các yếu tố khác.
- Các triển khai/thuật toán DIGEST cũ có thể không đáp ứng chính sách bảo mật hiện đại.

Với hệ thống mới, thường nên ưu tiên HTTPS kết hợp một cơ chế authentication hiện hành được tổ chức hỗ trợ thay vì chọn DIGEST chỉ vì muốn tránh Basic. Nếu có hệ thống legacy sử dụng DIGEST, cần kiểm tra đúng phiên bản Tomcat, client và cách Realm lưu credential.

### 6.1. DIGEST không phải là "băm mật khẩu trong form"

DIGEST là giao thức HTTP authentication với nonce/challenge. Nó khác với việc ứng dụng nhận password từ FORM rồi dùng một thuật toán hashing trong database.

Cách lưu trữ mật khẩu với salt, work factor và các thuật toán phù hợp là vấn đề bảo vệ credential store; đừng đánh đồng nó với auth-method DIGEST.

## 7. CLIENT-CERT authentication và mTLS

**CLIENT-CERT** dựa trên chứng chỉ số của client được xác minh trong quá trình TLS handshake. Trường hợp thông dụng là **mutual TLS (mTLS)**: server trình chứng chỉ cho client, đồng thời client cũng phải trình chứng chỉ mà server tin cậy.

web.xml:

~~~xml
<login-config>
    <auth-method>CLIENT-CERT</auth-method>
</login-config>
~~~

Tuy nhiên, chỉ khai báo CLIENT-CERT trong web.xml **chưa đủ**. Connector/TLS endpoint cần được cấu hình để yêu cầu và xác minh client certificate; Realm hoặc cơ chế ánh xạ Principal phải chuyển danh tính chứng chỉ thành role phù hợp.

### 7.1. Ví dụ mô hình TLS

~~~mermaid
flowchart LR
    Client["Client có chứng chỉ"]
    TLS["TLS endpoint của Tomcat"]
    Cert["Xác minh chain / trust anchors"]
    Principal["Ánh xạ chứng chỉ thành Principal"]
    Roles["Realm và role mapping"]
    App["Servlet được bảo vệ"]

    Client --> TLS
    TLS --> Cert
    Cert --> Principal
    Principal --> Roles
    Roles --> App
~~~

Một ví dụ khái niệm cho Connector HTTPS trên Tomcat hiện đại:

~~~xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true">
    <SSLHostConfig certificateVerification="required"
                   truststoreFile="conf/client-truststore.p12"
                   truststorePassword="replace-with-secret">
        <Certificate certificateKeystoreFile="conf/server-keystore.p12"
                     certificateKeystorePassword="replace-with-secret"
                     type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

Tên thuộc tính TLS, store format/provider và cách cấu hình có thể khác tùy phiên bản Tomcat/JSSE/OpenSSL. Ví dụ để học cấu trúc; trong production cần quản lý bí mật từ secret manager hoặc cơ chế an toàn, không đưa mật khẩu thực vào source code hay artifact public.

**Lưu ý phạm vi:** thiết lập certificateVerification="required" trên SSLHostConfig của Connector có thể yêu cầu chứng chỉ client cho mọi kết nối TLS sử dụng cấu hình đó, không chỉ các URL có auth-method CLIENT-CERT. Nếu chỉ một phần ứng dụng cần mTLS, hãy thiết kế TLS endpoint/virtual host/proxy và routing phù hợp rồi kiểm thử đầy đủ; không nghĩ rằng security-constraint trong web.xml tự thu hẹp yêu cầu chứng chỉ ở tầng TLS.

### 7.2. Cần phân biệt chứng chỉ được tin và role được cấp

Chứng chỉ được CA tin cậy không tự động nghĩa là user có quyền admin. Bước xác minh chứng chỉ chứng minh client sở hữu private key tương ứng và certificate chain được tin; ứng dụng vẫn cần ánh xạ danh tính thành Principal và role.

Đừng đặt một truststore quá rộng rồi cấp quyền admin cho mọi certificate hợp lệ. Cần thiết kế quy tắc nhận diện subject/SAN và quyền theo từng nhóm client.

### 7.3. Khi TLS kết thúc tại reverse proxy

Nếu reverse proxy nhận và xác minh client certificate, Tomcat backend không trực tiếp thấy TLS handshake của client. Khi đó không thể giả định khai báo CLIENT-CERT tại Tomcat sẽ tự nhìn thấy chứng chỉ thật.

Một số triển khai chuyển thông tin chứng chỉ qua header hoặc các cơ chế integration được kiểm soát; điều này chỉ an toàn nếu:

- Backend chỉ nhận request từ proxy đáng tin cậy.
- Proxy xóa header do client bên ngoài tự gửi.
- Kết nối proxy-to-Tomcat được bảo vệ.
- Tomcat/framework được cấu hình đúng cơ chế tin cậy và ánh xạ danh tính.

Không dùng header tự đặt như X-Client-Cert làm bằng chứng danh tính nếu client có thể trực tiếp gửi nó đến Tomcat.

## 8. So sánh các phương thức

| Phương thức | Credential người dùng cung cấp | Trải nghiệm / client | Điểm cần lưu ý |
|---|---|---|---|
| BASIC | Username/password qua HTTP Authorization | API client, browser prompt | Phải dùng TLS; khó logout theo kiểu browser |
| FORM | Username/password qua form do ứng dụng cung cấp | Web browser, UI tùy biến | Session/cookie, CSRF, login page, logout |
| DIGEST | HTTP challenge/response dựa trên digest | Client hỗ trợ Digest | Tương thích thuật toán/Realm, không thay thế TLS |
| CLIENT-CERT | Chứng chỉ TLS và private key | Client doanh nghiệp, service-to-service | PKI, TLS endpoint, cert-to-role mapping |

Việc lựa chọn nên xem xét cả hạ tầng quản lý danh tính, mật khẩu, PKI, SSO, logging, audit và kế hoạch thu hồi quyền.

### 8.1. Ví dụ lựa chọn theo yêu cầu

- **Ứng dụng intranet có trang login riêng:** FORM có thể là lựa chọn container-managed truyền thống, nếu kết hợp HTTPS và bảo vệ session.
- **API đơn giản cho client có quản lý credentials:** BASIC trên HTTPS có thể phù hợp với phạm vi hẹp.
- **Tích hợp máy-máy có PKI:** CLIENT-CERT/mTLS có thể hữu ích, nếu certificate lifecycle và mapping rõ.
- **Hệ thống legacy cần HTTP DIGEST:** dùng khi có yêu cầu tương thích được kiểm chứng, không mặc nhiên xem là tốt hơn một mô hình TLS hiện đại.

## 9. Realm: nơi Tomcat xác minh danh tính và vai trò

**login-config không chứa danh sách tài khoản và không chỉ ra trực tiếp nơi lưu password.** Tomcat dùng Realm được cấu hình cho Engine, Host hoặc Context để xác minh thông tin xác thực và tra cứu role.

Một vài loại Realm phổ biến theo môi trường:

| Realm | Nguồn danh tính | Lưu ý |
|---|---|---|
| UserDatabaseRealm | User database do Tomcat quản lý | Phù hợp ví dụ và các cấu hình nhỏ; cần bảo vệ data source |
| JDBCRealm / DataSourceRealm | Cơ sở dữ liệu qua JDBC/DataSource | Cần thiết kế connection pool, schema và credential storage |
| JNDIRealm | LDAP/directory tương ứng | Phù hợp môi trường có directory |
| JAASRealm | JAAS login module theo cấu hình | Có thể tích hợp cơ chế xác thực sẵn có |
| CombinedRealm / LockOutRealm | Kết hợp hoặc bao bọc Realm | Giúp tổ chức thứ tự tra cứu và cơ chế khóa tạm theo chính sách |

Tính năng/thuộc tính chính xác của từng Realm phụ thuộc phiên bản Tomcat; không nên copy cấu hình giữa các bản mà không kiểm tra.

### 9.1. Ví dụ UserDatabaseRealm

Ví dụ rút gọn trong cấu hình Tomcat:

~~~xml
<Realm className="org.apache.catalina.realm.UserDatabaseRealm"
       resourceName="UserDatabase" />
~~~

Tên UserDatabase là JNDI resource do cấu hình Tomcat cung cấp. Khi dùng UserDatabaseRealm, role của người dùng đến từ UserDatabase, không tự động đến từ security-role trong web.xml.

Một dữ liệu người dùng minh họa:

~~~xml
<tomcat-users>
    <role rolename="admin" />
    <role rolename="staff" />
    <user username="sample" password="not-for-production"
          roles="staff" />
</tomcat-users>
~~~

Đoạn này chỉ minh họa quan hệ user-role. Không lưu mật khẩu thật dạng rõ trong file sản xuất; cần dùng credential handler/hashing và backend quản lý danh tính phù hợp.

### 9.2. realm-name trong BASIC/DIGEST không phải class Realm

~~~xml
<login-config>
    <auth-method>BASIC</auth-method>
    <realm-name>Orders Administration</realm-name>
</login-config>
~~~

**realm-name** trong web.xml thường là tên protection space được dùng trong giao thức/challenge. Nó **không** phải nơi chỉ định className của Tomcat Realm.

Muốn thay đổi nguồn users/roles, phải cấu hình đúng Tomcat Realm tại phạm vi Engine/Host/Context. Tránh đặt thông tin mật khẩu hoặc DB connection string vào realm-name.

### 9.3. Credential storage và chính sách mật khẩu

Đối với username/password:

- Không lưu plaintext nếu có thể tránh.
- Chọn thuật toán lưu mật khẩu thích hợp, có salt và work factor khi hệ thống cho phép.
- Tránh log password, authorization header, token hoặc secret.
- Có chính sách khóa/tạm chặn thử đăng nhập hàng loạt và giám sát.
- Phân quyền tài khoản DB/LDAP với quyền tối thiểu.
- Đảm bảo chế độ DIGEST, nếu sử dụng, tương thích với cách Realm xác minh credentials.

Không lựa chọn một thuật toán hash chỉ vì code ví dụ trên mạng đã dùng nó; hãy tuân theo chính sách bảo mật và tài liệu Realm/CredentialHandler của Tomcat mục tiêu.

## 10. Role và bảo vệ URL theo khai báo

Ví dụ bảo vệ ba khu vực:

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Admin pages</web-resource-name>
        <url-pattern>/admin/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>admin</role-name>
    </auth-constraint>
</security-constraint>

<security-constraint>
    <web-resource-collection>
        <web-resource-name>Staff pages</web-resource-name>
        <url-pattern>/staff/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>staff</role-name>
        <role-name>admin</role-name>
    </auth-constraint>
</security-constraint>

<security-role>
    <role-name>admin</role-name>
</security-role>
<security-role>
    <role-name>staff</role-name>
</security-role>
~~~

Bảng kỳ vọng:

| User roles | /admin/* | /staff/* |
|---|---|---|
| admin | Cho phép | Cho phép |
| staff | Từ chối | Cho phép |
| customer | Từ chối | Từ chối |
| Chưa xác thực | Yêu cầu xác thực | Yêu cầu xác thực |

Đây là cách hiểu với các cấu hình đã nêu và một Realm cấp role tương ứng. Khi nhiều security-constraint cùng áp dụng một URL, cần phân tích quy tắc kết hợp theo Servlet specification, không suy ra "khai báo cuối ghi đè khai báo đầu".

### 10.1. Phân quyền trong code

Servlet API cung cấp những phương thức như:

~~~java
Principal principal = request.getUserPrincipal();
String authType = request.getAuthType();

boolean isAdmin = request.isUserInRole("admin");

if (!isAdmin) {
    response.sendError(HttpServletResponse.SC_FORBIDDEN);
    return;
}
~~~

**getUserPrincipal** cho biết principal được container xác thực, **getAuthType** cho biết kiểu authentication theo container, và **isUserInRole** kiểm tra role theo cấu hình.

Trong application framework, role mapping có thể liên quan các annotation như **@ServletSecurity** hoặc các API framework. Không nên duy trì hai bộ luật bảo vệ URL mâu thuẫn nhau giữa container và application layer.

### 10.2. Resource public và resource protected

Một endpoint public không cần authentication vẫn có thể cần:

- HTTPS.
- Rate limiting.
- Input validation.
- CORS được cấu hình đúng.
- Chống lộ dữ liệu cá nhân.
- Kiểm soát CSRF nếu có tác vụ thay đổi trạng thái dựa trên cookie.

Bảo vệ một thư mục bằng web.xml không đồng nghĩa tất cả các đường dẫn khác mặc định an toàn.

## 11. API programmatic authentication

Ngoài web.xml, Servlet API cung cấp các phương thức cho ứng dụng tương tác với authentication:

~~~java
request.login(username, password);
request.logout();

Principal principal = request.getUserPrincipal();
boolean permitted = request.isUserInRole("staff");
~~~

**request.login** và **request.logout** tương tác với cơ chế container theo Servlet API. Chúng không biến một hệ thống login tự viết thành container authentication nếu ứng dụng bỏ qua các hợp đồng và trạng thái liên quan.

Các điểm cần chú ý:

- request.login có thể ném ServletException khi xác thực thất bại hoặc trạng thái request không cho phép.
- request.logout xóa trạng thái xác thực theo container, nhưng không nhất thiết kết thúc mọi phiên SSO hoặc xóa cookie của identity provider.
- Đối với form authentication, cần quan tâm tới session fixation và cơ chế thay đổi session ID sau khi xác thực.
- Không lưu password vào session hoặc log chỉ để tái đăng nhập ở request sau.

### 11.1. Thay đổi session ID sau login

Servlet API có:

~~~java
request.changeSessionId();
~~~

Phương thức này hữu ích khi thay đổi định danh session để giảm nguy cơ session fixation trong luồng đăng nhập phù hợp.

Tomcat container-managed FORM authentication thường có cơ chế bảo vệ session fixation theo cấu hình và phiên bản; không nên tự gọi changeSessionId một cách lặp lại thiếu kiểm soát. Khi triển khai custom login, cần thiết kế rõ thời điểm thay đổi session ID và kiểm tra các phiên liên quan.

### 11.2. Logout và vô hiệu hóa session

Nếu ứng dụng quản lý session riêng, logout có thể cần cả:

~~~java
request.logout();

HttpSession session = request.getSession(false);
if (session != null) {
    session.invalidate();
}
~~~

Đoạn code minh họa ý tưởng; ứng dụng thực tế cần xem mức độ sở hữu session và các thành phần SSO. Không nên xóa bừa state của các hệ thống khác khi dùng chung cơ chế đăng nhập.

## 12. SPNEGO và tích hợp xác thực doanh nghiệp

Tomcat có khả năng tích hợp xác thực **SPNEGO/Kerberos** trong các cấu hình phù hợp. Đây là cơ chế khác với bốn phương thức cơ bản thường gặp trong Servlet web.xml.

Một ứng dụng intranet có thể dùng:

~~~xml
<login-config>
    <auth-method>SPNEGO</auth-method>
</login-config>
~~~

Nhưng để hoạt động cần nhiều thành phần khác:

- Kerberos realm và SPN.
- Keytab và JAAS/Kerberos configuration.
- Trình duyệt/client được cấu hình hỗ trợ Negotiate.
- Tomcat Realm phù hợp để ánh xạ danh tính/role.
- Đồng bộ thời gian và DNS phù hợp.
- TLS, proxy và đường dẫn được kiểm tra.

**SPNEGO không tự hoạt động chỉ nhờ một dòng auth-method.** Cần tham chiếu tài liệu Tomcat đúng version và chính sách Kerberos của tổ chức. Nhiều hệ thống hiện đại cũng sử dụng OpenID Connect hoặc SAML qua một identity provider, nhưng những giao thức này không đồng nghĩa với các auth-method Servlet đơn giản.

Nếu tích hợp OAuth2/OIDC, bearer token hoặc JWT, thường cần framework bảo mật, Filter hoặc gateway xác minh token. Không nên giả định web.xml có auth-method chuẩn tên JWT hoặc OIDC rồi Tomcat tự xác minh token.

## 13. HTTPS, session cookie và các lớp bảo vệ bổ sung

### 13.1. Luôn bảo vệ credentials trên đường truyền

Đối với BASIC, FORM và DIGEST, nên dùng HTTPS. Với CLIENT-CERT, TLS là nền tảng của cơ chế.

Một cấu hình session cookie minh họa trong web.xml:

~~~xml
<session-config>
    <session-timeout>20</session-timeout>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
    </cookie-config>
</session-config>
~~~

- **HttpOnly:** giảm khả năng JavaScript đọc cookie trực tiếp.
- **Secure:** yêu cầu trình duyệt chỉ gửi cookie qua kênh bảo mật.
- **Session timeout:** giới hạn thời gian session không hoạt động theo chính sách.

Có thể cần thêm chính sách SameSite, cookie name/path và các cờ liên quan tùy phiên bản Tomcat và luồng SSO. Không nên tắt Secure chỉ vì ứng dụng nằm sau reverse proxy mà chưa cấu hình đúng HTTPS và forwarded headers.

### 13.2. Reverse proxy và transport guarantee

Khi HTTPS được kết thúc ở proxy:

~~~mermaid
flowchart LR
    Browser["Browser HTTPS"]
    Proxy["Trusted reverse proxy / TLS terminator"]
    Tomcat["Tomcat backend"]
    Realm["Authentication Realm"]

    Browser --> Proxy
    Proxy --> Tomcat
    Tomcat --> Realm
~~~

Tomcat cần nhận biết đúng scheme, secure state và địa chỉ client từ proxy được tin cậy. Các cấu hình có thể liên quan proxyName/proxyPort, RemoteIpValve và thông tin forwarded header.

**Không tin mọi X-Forwarded-* header từ client Internet**. Chỉ proxy đáng tin mới được phép định nghĩa các thông tin này; cần giới hạn kết nối trực tiếp đến Tomcat backend.

### 13.3. CSRF, brute force và audit

Container authentication không tự giải quyết mọi nguy cơ bảo mật:

- FORM login cần thiết kế chống thử mật khẩu hàng loạt và CSRF phù hợp kiến trúc.
- Các thao tác thay đổi trạng thái dựa trên session cookie cần CSRF protection.
- Các authentication failure cần ghi nhận không chứa password/token.
- Nên ghi audit theo user, URL hoặc action với dữ liệu tối thiểu cần thiết.
- Tài khoản quản trị cần MFA hoặc chính sách tăng cường nếu tổ chức yêu cầu.
- Các ứng dụng quản trị như Tomcat Manager cần giới hạn truy cập mạng và role riêng.

## 14. Triển khai cấu hình theo Tomcat 9 và Tomcat 10.1+

Các auth-method như BASIC, FORM, DIGEST, CLIENT-CERT có khái niệm tương tự, nhưng namespace trong code và descriptor thay đổi theo Servlet specification.

| Mục | Tomcat 9 | Tomcat 10.1+ |
|---|---|---|
| Servlet Java API | javax.servlet.* | jakarta.servlet.* |
| web.xml schema | Java EE / Servlet 4.0 | Jakarta EE / Servlet 6.0 hoặc phiên bản tương ứng |
| Auth methods thường dùng | BASIC, FORM, DIGEST, CLIENT-CERT | BASIC, FORM, DIGEST, CLIENT-CERT |
| HttpServletRequest | javax.servlet.http.HttpServletRequest | jakarta.servlet.http.HttpServletRequest |
| JSP/JSTL | Thế hệ javax | Thế hệ Jakarta tương thích |

Ví dụ descriptor cho Tomcat 9 sử dụng namespace Java EE tương ứng:

~~~xml
<web-app xmlns="http://xmlns.jcp.org/xml/ns/javaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="
           http://xmlns.jcp.org/xml/ns/javaee
           http://xmlns.jcp.org/xml/ns/javaee/web-app_4_0.xsd"
         version="4.0">
    <login-config>
        <auth-method>BASIC</auth-method>
        <realm-name>Legacy Orders</realm-name>
    </login-config>
</web-app>
~~~

Cần kiểm tra tính tương thích của toàn WAR (Servlet, Filter, Listener, Realm integration, JSP, taglib). Một ứng dụng dùng javax.servlet cũ không được chuyển đổi thành Jakarta chỉ bằng cách sửa XML schema.

## 15. Những lỗi thường gặp theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Điều cần kiểm tra |
|---|---|---|
| URL nhạy cảm vào được khi chưa login | Thiếu security-constraint hoặc thiếu HTTP method | URL pattern, http-method, denyUncoveredHttpMethods |
| BASIC luôn trả 401 | Sai credentials hoặc Realm không tìm thấy user | Realm, account, credential handler, log |
| Login thành công nhưng bị 403 | Role không khớp | web.xml role-name, Realm roles, isUserInRole |
| FORM login lặp lại | Session/cookie mất hoặc sai login page | JSESSIONID, Secure, SameSite, proxy scheme |
| FORM không xử lý credentials | Sai j_username/j_password/action | Form HTML, j_security_check và context path |
| Chỉ một số HTTP method bị bảo vệ | Constraint liệt kê thiếu method | HTTP method coverage |
| HTTPS redirect loop | Proxy/Connector không thống nhất secure scheme | RemoteIpValve, proxy settings, redirectPort |
| CLIENT-CERT handshake thất bại | Client cert/truststore/CA không hợp lệ | TLS endpoint, chain, truststore và logs |
| CLIENT-CERT hợp lệ nhưng 403 | Cert mapping thành Principal thiếu role | Realm, username extraction, role mapping |
| DIGEST không hoạt động | Client/algorithm/credential storage không tương thích | Digest configuration, realm, nonce |
| Logout xong vẫn thấy browser gửi BASIC | Browser giữ credentials | Chấp nhận giới hạn BASIC hoặc đổi cơ chế |
| SPNEGO challenge thất bại | Kerberos/SPN/JAAS/DNS/time sai | Kerberos configuration, keytab, browser |
| Xác thực đúng nhưng API vẫn rò dữ liệu | Code nghiệp vụ thiếu authorization | Ownership check và kiểm thử quyền trên từng object |
| Sau nâng cấp Tomcat bị ClassNotFound | javax/jakarta không tương thích | Servlet namespace và dependency |

### 15.1. Chẩn đoán 401 và 403

- **401 Unauthorized:** client chưa cung cấp hoặc chưa chứng minh được danh tính theo cơ chế authentication.
- **403 Forbidden:** request đã bị từ chối truy cập, thường do role, security constraint hoặc điều kiện bảo mật khác.

Không nên suy ra mọi 403 đều do Realm; có thể là Filter, framework, container, proxy hoặc chính ứng dụng trả 403. Cần xác định lớp tạo response bằng log và kiểm thử có kiểm soát.

### 15.2. Kiểm tra cấu hình thật đang được triển khai

Khi có nhiều môi trường, cần kiểm tra:

1. File WEB-INF/web.xml thật trong WAR cuối.
2. Các annotation hoặc web fragments có đóng góp security metadata không.
3. Realm có được cấu hình tại đúng Engine/Host/Context không.
4. Các role trong user store/LDAP/DB có tên chính xác không.
5. Container đang chạy với Java/Servlet API tương thích không.
6. Request có đi qua reverse proxy/gateway khác không.
7. Session và cookie có được gửi lại qua HTTPS không.

Đừng sửa source web.xml rồi giả định Tomcat đã tự reload cấu hình bảo mật; cần redeploy và kiểm tra artifact thực tế theo quy trình.

## 16. Kiểm thử bảo mật theo ma trận

Giả sử ứng dụng có:

- **/public/**: public.
- **/staff/**: staff hoặc admin.
- **/admin/**: chỉ admin.

Ma trận kiểm thử:

| Request | Anonymous | staff | admin |
|---|---|---|---|
| GET /public/help | Cho phép | Cho phép | Cho phép |
| GET /staff/orders | Challenge/login | Cho phép | Cho phép |
| POST /staff/orders | Challenge/login | Cho phép nếu được thiết kế | Cho phép |
| GET /admin/report | Challenge/login | 403 | Cho phép |
| DELETE /admin/user/10 | Challenge/login | 403 | Phải được kiểm tra theo nghiệp vụ |

Ngoài thử role, cần kiểm tra:

- Cùng tài khoản có role nhưng cố truy cập dữ liệu của người dùng khác.
- HTTP method ít dùng như PUT, PATCH, DELETE, OPTIONS.
- URL được encode hoặc biến thể context path.
- Form login thất bại và nhiều lần đăng nhập sai.
- Session timeout, logout và thay đổi session ID.
- Cookie Secure/HttpOnly/SameSite.
- Xử lý 401/403 qua reverse proxy.
- Cert hết hạn hoặc bị thu hồi theo chính sách PKI.
- Audit log có ghi sự kiện nhưng không lộ credentials.

Đặc biệt, **role-based access control không thay thế kiểm tra ownership của object nghiệp vụ**. Một nhân viên có role staff có thể được mở trang /staff/orders nhưng không nhất thiết được xem hoặc thay đổi mọi đơn hàng.

## 17. Tình huống thực hành: ứng dụng Orders

Giả sử cần triển khai:

- Giao diện /public/* cho mọi người.
- Giao diện /staff/* chỉ dành cho staff/admin.
- Giao diện /admin/* chỉ dành cho admin.
- Trang đăng nhập FORM của ứng dụng.
- HTTPS bắt buộc trên các URL protected.

### 17.1. Cấu hình bảo vệ đường dẫn

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Staff area</web-resource-name>
        <url-pattern>/staff/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>staff</role-name>
        <role-name>admin</role-name>
    </auth-constraint>
    <user-data-constraint>
        <transport-guarantee>CONFIDENTIAL</transport-guarantee>
    </user-data-constraint>
</security-constraint>

<security-constraint>
    <web-resource-collection>
        <web-resource-name>Admin area</web-resource-name>
        <url-pattern>/admin/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>admin</role-name>
    </auth-constraint>
    <user-data-constraint>
        <transport-guarantee>CONFIDENTIAL</transport-guarantee>
    </user-data-constraint>
</security-constraint>

<login-config>
    <auth-method>FORM</auth-method>
    <form-login-config>
        <form-login-page>/WEB-INF/views/login.jsp</form-login-page>
        <form-error-page>/WEB-INF/views/login-error.jsp</form-error-page>
    </form-login-config>
</login-config>

<security-role><role-name>staff</role-name></security-role>
<security-role><role-name>admin</role-name></security-role>
~~~

### 17.2. Kiểm tra Realm và role

Trong environment kiểm thử, cần có ít nhất:

- User A với role staff.
- User B với role admin.
- User C không có cả hai role.

Cần xác nhận Realm cấp đúng Principal/roles và Tomcat trả kết quả theo ma trận.

### 17.3. Điều kiện hoàn tất

- Anonymous truy cập /staff và /admin đều phải qua login.
- staff truy cập /staff thành công nhưng bị 403 tại /admin.
- admin truy cập cả hai thành công.
- HTTPS, session cookie và logout được kiểm thử.
- Các HTTP method có thể thay đổi dữ liệu không bị bỏ lọt.
- Các nghiệp vụ nhạy cảm kiểm tra quyền ở service/controller, không chỉ dựa trên URL.
- Không có mật khẩu hoặc Authorization header trong log.
- Có cách rollback cấu hình nếu deployment gây lỗi login hoặc redirect loop.

## 18. Checklist production

Trước khi bật bảo vệ URL:

- [ ] Xác định auth-method phù hợp với loại client và kiến trúc danh tính.
- [ ] web.xml có đúng security-constraint cho mọi URL nhạy cảm.
- [ ] Không bỏ lọt HTTP method có thể tạo hoặc thay đổi dữ liệu.
- [ ] Role name thống nhất giữa web.xml và Realm.
- [ ] Realm trỏ đúng dữ liệu user và có chính sách credential an toàn.
- [ ] Không có mật khẩu thực trong source hoặc log.
- [ ] BASIC/FORM/DIGEST dùng HTTPS.
- [ ] Nếu CLIENT-CERT, TLS truststore và cert-to-role mapping đúng.
- [ ] Nếu đứng sau proxy, đã kiểm soát forwarded headers và backend access.
- [ ] FORM action dùng j_security_check và field j_username/j_password chính xác.
- [ ] Session fixation, cookie Secure/HttpOnly và logout đã được kiểm thử.
- [ ] CSRF, brute-force/rate limiting và audit được thiết kế.
- [ ] Role-based constraints kết hợp với kiểm tra ownership nghiệp vụ.
- [ ] WAR tương thích với namespace javax hoặc jakarta của Tomcat.
- [ ] Có test cho anonymous, role thiếu quyền và role đủ quyền.
- [ ] Có quy trình deploy/rollback và theo dõi lỗi 401/403.

## 19. Kết luận

**Các phương thức xác thực theo cấu hình ứng dụng** trong Tomcat đặt ra một chuỗi trách nhiệm rõ ràng: **web.xml xác định resource cần bảo vệ và phương thức login; Realm xác minh danh tính và cung cấp role; Tomcat áp dụng security constraints; ứng dụng tiếp tục kiểm tra quyền nghiệp vụ cụ thể**.

Bốn phương thức quan trọng cần nhớ:

1. **BASIC:** đơn giản và phổ biến với HTTP client, nhưng phải bảo vệ bằng HTTPS và quản lý credentials cẩn thận.
2. **FORM:** phù hợp ứng dụng web có giao diện đăng nhập riêng; cần xử lý chính xác j_security_check, cookie, session và CSRF.
3. **DIGEST:** dựa trên HTTP challenge/response, đòi hỏi client và credential store tương thích; không thay thế TLS.
4. **CLIENT-CERT:** gắn xác thực với chứng chỉ TLS và PKI; phải cấu hình cả Connector, truststore và ánh xạ role.

Dù chọn cơ chế nào, **xác thực không đồng nghĩa với phân quyền**, và **phân quyền URL không thay thế kiểm tra quyền trên dữ liệu**. Triển khai production cần ma trận test cho mọi role, URL, HTTP method, proxy và trạng thái session để đảm bảo hệ thống bảo vệ đúng tài nguyên cần thiết.

