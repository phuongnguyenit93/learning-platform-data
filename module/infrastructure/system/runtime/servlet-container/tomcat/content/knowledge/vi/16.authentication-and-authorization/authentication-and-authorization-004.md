# Role, principal và kiểm tra quyền ở mức Servlet

Ứng dụng web Java chạy trên Apache Tomcat cần phân biệt hai câu hỏi: **người gửi request là ai?** và **người đó được phép thực hiện hành động gì?** Servlet API biểu diễn danh tính đã được container xác thực thông qua `Principal`, đồng thời cung cấp phương thức `isUserInRole()` để hỏi người dùng hiện tại có thuộc một vai trò hay không. Tomcat kết hợp các API này với **Realm**, cơ chế xác thực, cấu hình `web.xml` hoặc annotation và các ràng buộc bảo mật trước khi chuyển request tới Servlet.

Chủ đề này là nền tảng của bảo mật web ứng dụng trên Tomcat: từ cấu hình quyền truy cập URL, vai trò và người dùng, tới kiểm tra quyền trong code nghiệp vụ, bảo vệ session, chẩn đoán lỗi 401/403 và kiểm thử trước khi triển khai production. Cần hiểu rõ ranh giới: Tomcat hỗ trợ cơ chế xác thực/phân quyền theo Servlet specification, nhưng không tự thay thế toàn bộ hệ thống quản trị danh tính hoặc chính sách quyền chi tiết của ứng dụng.

Các ví dụ Java trong bài sử dụng namespace **`jakarta.servlet`** phù hợp với Tomcat 10.1 / Servlet 6.0. Nếu dự án triển khai trên Tomcat 9, cần dùng namespace **`javax.servlet`** và dependency tương thích; không trộn hai namespace trong cùng một WAR.

## 1. Authentication và authorization khác nhau thế nào?

**Authentication (xác thực)** kiểm chứng danh tính người dùng hoặc client. Ví dụ: kiểm tra tài khoản và mật khẩu qua một Realm, xác thực client certificate hoặc sử dụng hệ thống xác thực được ứng dụng tích hợp.

**Authorization (phân quyền)** quyết định danh tính đã được xác thực có được truy cập một tài nguyên hoặc thực hiện một hành động không. Ví dụ: người dùng thuộc vai trò `REPORT_VIEWER` được xem báo cáo, còn `REPORT_ADMIN` mới được quản lý báo cáo.

Hai bước thường đi theo thứ tự:

```mermaid
flowchart TD
    REQUEST["HTTP request đến Tomcat"]
    RESOURCE["Ánh xạ URL và security constraint"]
    AUTHN{"Đã xác thực phù hợp chưa?"}
    CHALLENGE["Yêu cầu xác thực hoặc từ chối"]
    AUTHZ{"Có role được yêu cầu?"}
    DENY["Từ chối truy cập"]
    SERVLET["Gọi Servlet / Filter / ứng dụng"]
    BUSINESS{"Quyền đối với dữ liệu cụ thể?"}
    OK["Thực thi hành động"]
    FORBIDDEN["Trả 403 hoặc lỗi quyền phù hợp"]
    REQUEST --> RESOURCE --> AUTHN
    AUTHN -->|"Không"| CHALLENGE
    AUTHN -->|"Có"| AUTHZ
    AUTHZ -->|"Không"| DENY
    AUTHZ -->|"Có"| SERVLET --> BUSINESS
    BUSINESS -->|"Có"| OK
    BUSINESS -->|"Không"| FORBIDDEN
```

Một người dùng **đã đăng nhập** vẫn có thể bị từ chối vì không có vai trò thích hợp. Ngược lại, chỉ có cookie phiên chưa chứng minh request đã được xác thực thành công.

## 2. Các khái niệm: principal, role, Realm và HttpSession

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Principal** | Danh tính được container gắn vào request sau xác thực | Username hoặc identity đại diện tài khoản |
| **Role** | Nhãn nhóm quyền mà cơ chế container có thể kiểm tra | `REPORT_VIEWER`, `REPORT_ADMIN` |
| **Realm** | Thành phần Tomcat xác minh credentials và xác định các role của principal | UserDatabaseRealm, DataSourceRealm, LDAP/JNDI Realm |
| **Security constraint** | Quy tắc declarative giới hạn URL và phương thức HTTP theo role và yêu cầu giao thức | Chỉ admin truy cập `/admin/*` |
| **HttpSession** | Trạng thái phiên phía server thuộc một web application | Dữ liệu giỏ hàng hoặc trạng thái đăng nhập |
| **Permission nghiệp vụ** | Quyền đối với hành động/tài nguyên chi tiết, thường do ứng dụng quyết định | Chỉ chủ sở hữu được xem một đơn hàng |

Một `Principal` trong Java được mô tả bởi interface `java.security.Principal`, với phương thức `getName()`. Khi Tomcat xác thực request theo cơ chế container, ứng dụng có thể lấy principal bằng `request.getUserPrincipal()`.

**Role không phải Principal.** Principal đại diện danh tính; role là tập quyền được áp dụng cho danh tính đó. Và HttpSession không đồng nghĩa Principal: một session có thể tồn tại trước khi người dùng đăng nhập hoặc sau khi trạng thái xác thực đã thay đổi.

### Role chỉ là nhãn hay permission?

Một role như `REPORT_VIEWER` thường được cấu hình để biểu diễn một nhóm quyền. Servlet container có thể dùng role để kiểm tra quyền truy cập URL hoặc trả kết quả cho `isUserInRole()`. Nhưng role không tự mang danh sách permission nghiệp vụ chi tiết. Các quy tắc như “người dùng chỉ sửa báo cáo của phòng ban mình” phải được mô hình hóa thêm.

## 3. Luồng kiểm tra principal và role trong Tomcat

Khi một request tới endpoint được bảo vệ bằng container-managed security, quá trình có thể được hình dung:

```mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat Container
    participant R as Realm
    participant S as Servlet
    C->>T: GET /reports/private
    T->>T: Tìm security constraint
    T->>R: Kiểm tra danh tính / credentials
    R-->>T: Principal và role
    T->>T: Kiểm tra role yêu cầu
    alt Đủ role
        T->>S: Dispatch request
        S->>S: getUserPrincipal() / isUserInRole()
        S-->>C: 200 + nội dung được phép
    else Không đủ role
        T-->>C: Từ chối, thường 403
    end
```

Đây là mô hình khái quát, không phải mọi request đều tra cơ sở dữ liệu mỗi lần. Realm, authenticator và ứng dụng có thể có cơ chế cache hoặc lưu trạng thái xác thực; hành vi thực tế tùy loại Realm và phiên bản/configuration.

Nếu container không quản lý xác thực của ứng dụng mà một framework tự thực hiện, `getUserPrincipal()` và `isUserInRole()` có thể không mang cùng semantics như hệ thống role của framework. Cần xác định **ai là nguồn sự thật** về danh tính và quyền.

## 4. Role theo Servlet API được khai báo ở đâu?

Một role có thể được sử dụng trong ba lớp cấu hình:

1. **Realm / identity source:** xác định người dùng có các role nào.
2. **Deployment descriptor hoặc annotation:** khai báo role được ứng dụng sử dụng và ràng buộc truy cập.
3. **Servlet code:** hỏi trạng thái hiện tại bằng `isUserInRole()`.

Ví dụ thiết kế:

| Principal | Các role từ Realm | Cho xem báo cáo? | Cho quản trị? |
|---|---|---|---|
| `lan` | `REPORT_VIEWER` | Có | Không |
| `minh` | `REPORT_VIEWER, REPORT_ADMIN` | Có | Có |
| `guest` | Không được xác thực | Không | Không |
| `support` | `SUPPORT` | Không, nếu không được cấp thêm | Không |

Role name là một phần của hợp đồng giữa ứng dụng và Realm. Sai chữ hoa, chính tả hoặc quy tắc ánh xạ có thể khiến principal được xác thực nhưng vẫn bị từ chối.

Nên đặt tên role biểu diễn năng lực rõ ràng, chẳng hạn `INVOICE_READ` hoặc `INVOICE_APPROVE`, thay vì dùng một role `ADMIN` quá rộng cho mọi chức năng.

## 5. Cấu hình web.xml: bảo vệ URL bằng role

Ví dụ ứng dụng cung cấp endpoint đọc báo cáo ở `/reports/*` và endpoint quản trị ở `/admin/*`. Cấu hình `WEB-INF/web.xml` theo Jakarta Servlet 6.0:

```xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="
             https://jakarta.ee/xml/ns/jakartaee
             https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <security-role>
        <role-name>REPORT_VIEWER</role-name>
    </security-role>

    <security-role>
        <role-name>REPORT_ADMIN</role-name>
    </security-role>

    <security-constraint>
        <web-resource-collection>
            <web-resource-name>Reports</web-resource-name>
            <url-pattern>/reports/*</url-pattern>
        </web-resource-collection>
        <auth-constraint>
            <role-name>REPORT_VIEWER</role-name>
            <role-name>REPORT_ADMIN</role-name>
        </auth-constraint>
        <user-data-constraint>
            <transport-guarantee>CONFIDENTIAL</transport-guarantee>
        </user-data-constraint>
    </security-constraint>

    <security-constraint>
        <web-resource-collection>
            <web-resource-name>Administration</web-resource-name>
            <url-pattern>/admin/*</url-pattern>
        </web-resource-collection>
        <auth-constraint>
            <role-name>REPORT_ADMIN</role-name>
        </auth-constraint>
        <user-data-constraint>
            <transport-guarantee>CONFIDENTIAL</transport-guarantee>
        </user-data-constraint>
    </security-constraint>

    <login-config>
        <auth-method>BASIC</auth-method>
        <realm-name>Reports Application</realm-name>
    </login-config>

    <deny-uncovered-http-methods/>

</web-app>
```

Trong ví dụ:

- `security-role` khai báo tên các role thuộc hợp đồng của ứng dụng.
- `security-constraint` gắn quyền với URL pattern.
- `auth-constraint` giới hạn các role được chấp nhận.
- `user-data-constraint` yêu cầu bảo mật đường truyền.
- `login-config` chọn cơ chế xác thực container-managed BASIC để minh họa.
- `deny-uncovered-http-methods` làm rõ chính sách không cho phép phương thức HTTP không được security constraint bao phủ theo quy tắc Servlet specification.

**Không dùng HTTP Basic với thông tin đăng nhập nhạy cảm trên kết nối không mã hóa.** BASIC truyền credentials theo một dạng mã hóa biểu diễn, không phải encryption. Trong production, dùng HTTPS và ưu tiên cơ chế quản trị danh tính phù hợp với yêu cầu hệ thống.

Ví dụ này mô tả chính sách theo URL. Các API được cấu hình công khai khác có thể không chịu các constraint trên; cần xây dựng ma trận endpoint riêng cho toàn ứng dụng.

## 6. Ý nghĩa bảo mật của auth-constraint

Phải phân biệt ba tình huống thường bị nhầm:

| Cấu hình | Ý nghĩa khái quát |
|---|---|
| Có `auth-constraint` với role cụ thể | Chỉ principal có role được liệt kê mới được truy cập |
| `auth-constraint` rỗng | Không role nào được phép; chủ đích từ chối |
| Không có `auth-constraint` | Constraint này không tự đặt yêu cầu role; các constraint khác vẫn có thể áp dụng |

Vì thế, một khai báo `<auth-constraint/>` rỗng không đồng nghĩa “cho tất cả người dùng đã đăng nhập”. Nó có semantics hạn chế hơn nhiều và có thể khóa endpoint.

Cần thận trọng với ký hiệu role đặc biệt (chẳng hạn `*` hoặc `**`) vì chúng có semantics riêng theo specification. Đối với ứng dụng đang học hoặc cần chính sách rõ ràng, hãy liệt kê role cụ thể và kiểm tra kết quả bằng ma trận test.

## 7. Phương thức HTTP và vùng không được bảo vệ

Một URL có thể phục vụ nhiều method: GET, POST, PUT, DELETE, PATCH. Khi constraint giới hạn theo method hoặc omission, cần kiểm tra chính xác các method nào được bao phủ.

Ví dụ chính sách mong muốn:

| Endpoint | GET | POST | DELETE |
|---|---|---|---|
| `/reports/*` | REPORT_VIEWER hoặc REPORT_ADMIN | REPORT_ADMIN | Không cho phép |
| `/admin/*` | REPORT_ADMIN | REPORT_ADMIN | REPORT_ADMIN |
| `/health` | Public theo chủ đích | Không hỗ trợ | Không hỗ trợ |

Một endpoint không hỗ trợ method nên được giới hạn rõ ràng bằng Servlet handler, framework routing và chính sách bảo mật. Nếu chỉ bảo vệ GET còn POST/DELETE bị bỏ qua khỏi security constraints, ứng dụng có thể vô tình lộ hành động quản trị.

**Lưu ý:** Constraint theo URL, method và các constraint chồng lấn có quy tắc kết hợp do specification quy định. Không kết luận quyền chỉ bằng cách đọc một `security-constraint` tách rời. Hãy kiểm thử tất cả method và URL thực tế qua cùng reverse proxy và Tomcat như production.

## 8. Sử dụng annotation @ServletSecurity

Ngoài `web.xml`, Servlet specification cung cấp annotation để khai báo security constraint trên Servlet được container nhận diện.

Ví dụ bảo vệ Servlet theo role:

```java
import jakarta.servlet.annotation.HttpConstraint;
import jakarta.servlet.annotation.ServletSecurity;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

@WebServlet("/reports/view")
@ServletSecurity(
    @HttpConstraint(
        rolesAllowed = {"REPORT_VIEWER", "REPORT_ADMIN"},
        transportGuarantee =
            ServletSecurity.TransportGuarantee.CONFIDENTIAL
    )
)
public class ReportViewServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().println("Report available");
    }
}
```

Ví dụ khai báo constraint theo method:

```java
import jakarta.servlet.annotation.HttpConstraint;
import jakarta.servlet.annotation.HttpMethodConstraint;
import jakarta.servlet.annotation.ServletSecurity;

@ServletSecurity(
    value = @HttpConstraint(
        ServletSecurity.EmptyRoleSemantic.DENY
    ),
    httpMethodConstraints = {
        @HttpMethodConstraint(
            value = "GET",
            rolesAllowed = {"REPORT_VIEWER", "REPORT_ADMIN"}
        ),
        @HttpMethodConstraint(
            value = "POST",
            rolesAllowed = {"REPORT_ADMIN"}
        )
    }
)
```

Đoạn annotation thứ hai minh họa phần metadata gắn trên một Servlet, không phải class Java hoàn chỉnh. Với constraint mặc định DENY, các method không liệt kê sẽ bị từ chối bởi chính sách này.

Khi kết hợp annotation và deployment descriptor, cần kiểm tra quy tắc ưu tiên/override của Servlet specification và cách ứng dụng deploy. Không nên cấu hình hai nơi mâu thuẫn rồi giả định annotation luôn thắng.

## 9. @DeclareRoles và khai báo role không đồng nghĩa kiểm tra quyền

Ứng dụng có thể khai báo role bằng annotation `@DeclareRoles`:

```java
import jakarta.annotation.security.DeclareRoles;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

@DeclareRoles({"REPORT_VIEWER", "REPORT_ADMIN"})
@WebServlet("/reports")
public class ReportsServlet extends HttpServlet {
    // ...
}
```

Khai báo role giúp container biết các role tên gì, nhưng **không tự bảo vệ mọi endpoint**. Bảo vệ URL/method cần security constraints hoặc cơ chế authorization tương ứng.

Tương tự, một annotation `@RolesAllowed` trên method Java không mặc nhiên là security constraint của một Servlet thuần nếu không có framework/runtime tích hợp thực thi annotation đó. Với plain Servlet, hãy dùng `@ServletSecurity`, `web.xml` và kiểm tra quyền trong Servlet theo mục đích.

## 10. Lấy principal bằng getUserPrincipal() và getRemoteUser()

Sau khi container xác thực request, Servlet có thể lấy principal:

```java
import java.security.Principal;

Principal principal = request.getUserPrincipal();

if (principal == null) {
    // Request chưa có container-authenticated identity.
} else {
    String identityName = principal.getName();
}
```

Các phương thức liên quan:

| API | Vai trò |
|---|---|
| `request.getUserPrincipal()` | Trả Principal của request theo container, hoặc null nếu không có |
| `request.getRemoteUser()` | Trả tên user xác thực theo container, hoặc null |
| `request.getAuthType()` | Trả kiểu authentication của request, hoặc null nếu chưa được xác thực theo container |
| `request.isUserInRole(role)` | Kiểm tra người dùng hiện tại thuộc role đã chỉ định hay không |

Ví dụ endpoint quan sát trạng thái, chỉ đưa vào môi trường kiểm thử hoặc hạn chế quyền khi chạy thật:

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.security.Principal;

@WebServlet("/account/whoami")
public class WhoAmIServlet extends HttpServlet {

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        Principal principal = request.getUserPrincipal();
        response.setContentType("text/plain; charset=UTF-8");

        if (principal == null) {
            response.setStatus(HttpServletResponse.SC_UNAUTHORIZED);
            response.getWriter().println("Not authenticated");
            return;
        }

        response.getWriter().println(
            "User: " + principal.getName());

        response.getWriter().println(
            "Can view: " + request.isUserInRole("REPORT_VIEWER"));

        response.getWriter().println(
            "Can manage: " + request.isUserInRole("REPORT_ADMIN"));
    }
}
```

Đoạn ví dụ là logic bảo vệ **trong Servlet**; nếu URL không có security constraint, nó tự trả 401 mà không nhất thiết tạo HTTP authentication challenge. Nếu muốn container thực hiện challenge theo BASIC/FORM, phải cấu hình tài nguyên và authenticator thích hợp.

Không hiển thị tên principal hoặc danh sách role cho người không được phép. Endpoint chẩn đoán cần được bảo vệ hoặc loại bỏ khỏi bản phát hành production.

## 11. isUserInRole() kiểm tra điều gì?

`request.isUserInRole("REPORT_ADMIN")` hỏi container xem principal hiện tại có role được chỉ định theo cấu hình của Servlet hay không.

Ví dụ logic phân nhánh:

```java
if (!request.isUserInRole("REPORT_ADMIN")) {
    response.sendError(
        HttpServletResponse.SC_FORBIDDEN,
        "Insufficient role"
    );
    return;
}

// Chỉ xử lý thao tác quản trị sau kiểm tra quyền.
updateReportConfiguration();
```

Đây là kiểm tra **programmatic authorization**. Nó phù hợp khi code cần rẽ nhánh theo role, nhưng không nên là lớp phòng thủ duy nhất nếu resource có thể được bảo vệ declaratively theo URL/method.

Hai điểm quan trọng:

1. **Không có principal hợp lệ:** thường `isUserInRole` trả false; code cần xử lý sự khác nhau giữa “chưa xác thực” và “đã xác thực nhưng thiếu quyền”.
2. **Role mapping:** chuỗi truyền vào có thể được ánh xạ bằng `security-role-ref` đối với Servlet tương ứng. Vì vậy không phải lúc nào tên trong code cũng trùng nguyên văn tên role mà Realm lưu.

Trong hệ thống tích hợp với framework security riêng, việc đọc một cookie, JWT hoặc session attribute không bảo đảm container biết role đó. Nếu không có bridge, `isUserInRole` có thể trả false dù framework coi user là admin.

## 12. security-role-ref: ánh xạ tên role trong Servlet

Một Servlet có thể dùng tên vai trò cục bộ trong code, rồi ánh xạ nó đến role triển khai của ứng dụng thông qua `security-role-ref`.

Ví dụ Servlet gọi:

```java
boolean canApprove = request.isUserInRole("approver");
```

Trong `web.xml`:

```xml
<servlet>
    <servlet-name>approvalServlet</servlet-name>
    <servlet-class>com.example.ApprovalServlet</servlet-class>

    <security-role-ref>
        <role-name>approver</role-name>
        <role-link>REPORT_ADMIN</role-link>
    </security-role-ref>
</servlet>

<security-role>
    <role-name>REPORT_ADMIN</role-name>
</security-role>
```

`role-name` là tên mà code của Servlet dùng; `role-link` trỏ đến role được khai báo trong deployment. Cơ chế này cho phép thay đổi role triển khai mà không cần sửa mọi lần kiểm tra role trong source.

**Phạm vi role-ref là Servlet tương ứng**, không phải phép đổi tên global cho toàn bộ WAR. Khi debug một kết quả bất thường của `isUserInRole`, kiểm tra `servlet-name`, role-ref và role thực tế trong Realm.

## 13. Realm: nguồn thông tin xác thực và nhóm role

Trong container-managed security, **Realm** của Tomcat xác thực credentials và cung cấp thông tin vai trò mà container dùng để quyết định truy cập.

Một số triển khai Realm có thể gặp:

| Loại Realm | Mục tiêu điển hình |
|---|---|
| UserDatabaseRealm | Đọc user/role từ UserDatabase được Tomcat cấu hình |
| MemoryRealm | Dữ liệu user/role từ nguồn XML theo cấu hình; phù hợp ví dụ nhỏ |
| JDBCRealm hoặc DataSourceRealm | Xác thực từ database; cách kết nối và quản lý pool khác nhau |
| JNDIRealm | Tích hợp thư mục người dùng như LDAP |
| JAASRealm | Tích hợp cơ chế xác thực JAAS |
| CombinedRealm | Kết hợp nhiều Realm theo chính sách container |
| LockOutRealm | Bổ sung chính sách chống thử mật khẩu liên tục cho Realm lồng bên trong |

Danh sách là các loại triển khai, không phải cam kết mọi bản cấu hình Tomcat có sẵn đầy đủ thông tin người dùng hoặc kết nối đến LDAP/database. Cần kiểm tra tài liệu đúng phiên bản Tomcat đang chạy và vị trí Realm được đặt ở Engine/Host/Context.

### Ví dụ user/role tối thiểu cho local development

Trong một môi trường Tomcat thử nghiệm dùng UserDatabase, dữ liệu minh họa có thể có dạng:

```xml
<tomcat-users>
    <role rolename="REPORT_VIEWER"/>
    <role rolename="REPORT_ADMIN"/>

    <user username="demo-viewer"
          password="DEMO_PASSWORD_ONLY"
          roles="REPORT_VIEWER"/>

    <user username="demo-admin"
          password="DEMO_PASSWORD_ONLY"
          roles="REPORT_VIEWER,REPORT_ADMIN"/>
</tomcat-users>
```

Đây **không phải cấu hình production**. Password minh họa không phải bí mật hợp lệ; không lưu mật khẩu thực dạng rõ trong source repository. Trong production nên sử dụng credential storage/identity provider có chính sách hash, rotation, lockout, audit và phân quyền tập trung. Vai trò của người dùng phải đến từ hệ thống danh tính được tin cậy, không lấy trực tiếp từ request parameter như `role=ADMIN`.

Lưu ý vai trò như `manager-gui` dùng cho Tomcat Manager không tự tương đương role nghiệp vụ `REPORT_ADMIN` của ứng dụng.

## 14. BASIC, FORM, CLIENT-CERT và các cơ chế xác thực

Tomcat có thể thực hiện container-managed authentication theo cơ chế cấu hình qua `login-config` và các thành phần container tương ứng.

| Cơ chế | Mô tả | Lưu ý |
|---|---|---|
| BASIC | Client gửi Authorization credentials | Bắt buộc dùng TLS cho thông tin nhạy cảm |
| FORM | Ứng dụng dùng login/error page theo quy tắc Servlet | Có session và luồng form login; bảo vệ CSRF/session fixation |
| CLIENT-CERT | Dùng chứng chỉ client trong TLS khi cấu hình đầy đủ | Cần PKI, truststore và mapping danh tính |
| DIGEST | HTTP Digest khi container hỗ trợ/cấu hình | Hạn chế và vấn đề tương thích; không chọn chỉ để tránh TLS |
| SPNEGO | Tích hợp một số môi trường Kerberos/SSO khi được cấu hình | Phụ thuộc Realm và hạ tầng danh tính |

Một ví dụ FORM login trong `web.xml`:

```xml
<login-config>
    <auth-method>FORM</auth-method>
    <form-login-config>
        <form-login-page>/login.jsp</form-login-page>
        <form-error-page>/login-error.jsp</form-error-page>
    </form-login-config>
</login-config>
```

Với FORM container-managed, form cần tuân thủ hợp đồng của Servlet container (thường submit đến `j_security_check` với `j_username` và `j_password` theo quy tắc container). Không giả định một form bất kỳ post đến `/login` sẽ tự được Realm xác thực nếu không triển khai luồng tương ứng.

Việc chọn BASIC hay FORM không thay thế phân quyền. Sau xác thực, Tomcat vẫn phải đánh giá security constraints và role.

## 15. Programmatic authentication: authenticate(), login() và logout()

Ngoài cấu hình declarative, `HttpServletRequest` có các phương thức hỗ trợ container-managed security:

- `request.authenticate(response)`: yêu cầu container xác thực request theo cơ chế cấu hình; có thể trả về true khi thành công hoặc thực hiện challenge và trả false.
- `request.login(username, password)`: yêu cầu container đăng nhập với credentials cung cấp, theo cơ chế Realm; có thể ném `ServletException` nếu không thể xác thực.
- `request.logout()`: yêu cầu container xóa trạng thái xác thực của request theo hợp đồng container.

Ví dụ khái niệm:

```java
if (!request.authenticate(response)) {
    // Container có thể đã gửi challenge hoặc xử lý response.
    return;
}

Principal principal = request.getUserPrincipal();
if (principal == null) {
    response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
    return;
}

// Tới đây request đã có container-authenticated principal.
```

Một ví dụ đăng xuất kết hợp session cleanup:

```java
try {
    request.logout();
} catch (ServletException ex) {
    throw new ServletException("Container logout failed", ex);
}

HttpSession session = request.getSession(false);
if (session != null) {
    session.invalidate();
}
```

Đây là **hai trách nhiệm liên quan nhưng không giống nhau**: `logout()` xử lý trạng thái xác thực do container quản lý, còn `invalidate()` hủy session server-side. Tùy hệ thống xác thực và SSO, còn có thể cần thu hồi token, kết thúc phiên ở IdP hoặc xóa cookie tương ứng. Không giả định logout trong ứng dụng sẽ tự thu hồi tất cả phiên/token ở mọi dịch vụ.

Không dùng `request.login()` như cách lưu mật khẩu vào HttpSession. Ưu tiên Identity Provider hoặc authentication framework được tổ chức phù hợp, và không ghi credentials vào log.

## 16. Session fixation và đổi ID sau khi xác thực

Một phiên có thể tồn tại trước khi user đăng nhập. Nếu giữ nguyên session ID khi nâng cấp trạng thái xác thực, ứng dụng có thể đối mặt với rủi ro **session fixation**.

Servlet API cung cấp:

```java
HttpSession session = request.getSession(true);

// Chỉ thực hiện sau khi xác thực đã thành công.
String rotatedSessionId = request.changeSessionId();
```

`changeSessionId()` thay ID của session hiện có mà không buộc phải xóa toàn bộ attributes. Trong một số cấu hình FORM/container authenticator, container đã có cơ chế đổi session ID sau khi xác thực; cần kiểm tra hành vi cụ thể trước khi thêm thao tác thủ công.

Các biện pháp liên quan:

- Dùng HTTPS, cookie session `Secure` và `HttpOnly`.
- Cấu hình `SameSite` theo nhu cầu của ứng dụng, nhưng không coi nó là biện pháp CSRF duy nhất.
- Không gửi session ID qua URL hoặc log nếu không có lý do đặc biệt.
- Hạn chế idle timeout và có thể có absolute session lifetime do ứng dụng quản lý.
- Đăng xuất đúng cả cơ chế xác thực và session.

`getUserPrincipal()` và `isUserInRole()` cần được dùng theo container identity hiện hành, không dựa vào một session attribute `"isAdmin"` do ứng dụng cập nhật không được bảo vệ.

## 17. Phân quyền mức URL khác với quyền sở hữu dữ liệu

Một security constraint `/orders/*` cho role `ORDER_VIEWER` chỉ xác định user thuộc nhóm được phép truy cập nhóm endpoint. Nó **không tự xác nhận** user được xem đơn hàng số 123 của người khác.

Ví dụ một Servlet kiểm tra thêm resource ownership:

```java
protected void doGet(
        HttpServletRequest request,
        HttpServletResponse response) throws IOException {

    Principal principal = request.getUserPrincipal();
    if (principal == null) {
        response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
        return;
    }

    if (!request.isUserInRole("ORDER_VIEWER")) {
        response.sendError(HttpServletResponse.SC_FORBIDDEN);
        return;
    }

    long orderId;
    try {
        orderId = Long.parseLong(request.getParameter("id"));
    } catch (NumberFormatException ex) {
        response.sendError(HttpServletResponse.SC_BAD_REQUEST);
        return;
    }

    // orderService phải kiểm tra owner/tenant theo identity thật.
    Order order = orderService.findVisibleOrder(
        principal.getName(), orderId);

    if (order == null) {
        response.sendError(HttpServletResponse.SC_NOT_FOUND);
        return;
    }

    // Chỉ render đơn hàng sau khi đủ quyền và đúng phạm vi dữ liệu.
    renderOrder(response, order);
}
```

Các biểu tượng `orderService`, `Order` và `renderOrder` là thành phần nghiệp vụ minh họa, không phải API sẵn có của Tomcat. Trong triển khai thật, việc kiểm tra ownership/tenant phải được đặt ở service/repository đáng tin cậy, có thể bao gồm điều kiện truy vấn và transaction.

Khi code nhận ID tài nguyên do client cung cấp, phải ngăn **IDOR/BOLA** (truy cập đối tượng không được phép). Trả 404 thay cho 403 đôi khi là chính sách tránh lộ sự tồn tại tài nguyên; cần áp dụng nhất quán theo threat model, không dùng như cách thay quyền kiểm tra thực chất.

## 18. Filter và security constraints: dùng cái nào?

Servlet Filter thích hợp cho một số nhiệm vụ bảo mật:

- Correlation ID và audit metadata.
- Xác minh một loại token theo framework phù hợp.
- Áp dụng header/cookie policy.
- Chặn truy cập ở những luồng ứng dụng không dùng container-managed security.
- Thực thi kiểm tra bổ sung theo domain policy.

Nhưng khi đã dùng container-managed authentication, nên ưu tiên **declarative security** cho yêu cầu URL/role cơ bản, sau đó dùng code/Filter cho nghiệp vụ phức tạp.

Ví dụ Filter kiểm tra container principal, **không tự xác thực token**:

```java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.annotation.WebFilter;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

@WebFilter("/reports/exports/*")
public class ReportExportFilter implements Filter {

    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain)
            throws IOException, ServletException {

        HttpServletRequest http =
                (HttpServletRequest) request;
        HttpServletResponse out =
                (HttpServletResponse) response;

        if (http.getUserPrincipal() == null) {
            out.sendError(HttpServletResponse.SC_UNAUTHORIZED);
            return;
        }

        if (!http.isUserInRole("REPORT_ADMIN")) {
            out.sendError(HttpServletResponse.SC_FORBIDDEN);
            return;
        }

        chain.doFilter(request, response);
    }
}
```

Cần kiểm tra URL mappings, dispatcher types và mọi lối vào cùng hành động. Không chỉ bảo vệ giao diện HTML trong khi API ghi dữ liệu còn công khai. Nếu Filter không được gọi ở một loại dispatch hoặc một URL khác, phần bảo vệ đó có thể không hoạt động. Kiểm thử security constraint và Filter mapping cùng nhau.

## 19. Framework-managed identity: khi getUserPrincipal() không phản ánh vai trò ứng dụng

Nhiều ứng dụng sử dụng framework bảo mật hoặc gateway xác thực JWT/OIDC thay vì Realm của Tomcat. Khi đó:

- Framework có thể quản lý identity và authority trong context riêng.
- `request.getUserPrincipal()` có thể trả `null` hoặc một wrapper principal, tùy framework integration.
- `request.isUserInRole()` có thể phản ánh role được bridge sang Servlet API hoặc không.
- Role trong JWT claim không tự trở thành role của Tomcat Realm.

Không viết đồng thời hai chính sách quyền mâu thuẫn, chẳng hạn `web.xml` yêu cầu `REPORT_ADMIN` theo Realm nhưng framework chỉ biết claim `roles=["reports:write"]`. Cần có thiết kế mapping rõ ràng, hoặc chọn một lớp bảo mật làm nguồn quyết định.

**Đặc biệt:** không tin các header do client có thể tự gửi như `X-User`, `X-Role` hay `X-Forwarded-User` làm bằng chứng xác thực. Chỉ dùng thông tin danh tính do gateway đáng tin cậy chuyển tiếp khi có kênh bảo vệ, cơ chế loại bỏ header giả mạo, xác thực kết nối và hợp đồng tích hợp rõ ràng. `RemoteIpValve` dùng cho địa chỉ IP/protocol proxy không biến header tùy ý thành principal đáng tin cậy.

## 20. Trạng thái role thay đổi khi user đang đăng nhập

Một lỗi authorization phổ biến: người dùng bị thu hồi role trong identity source nhưng phiên đang hoạt động vẫn có quyền cũ trong một khoảng thời gian.

Nguyên nhân có thể gồm:

- Authenticator hoặc Realm cache principal/role.
- Session giữ trạng thái xác thực cũ.
- Application security context được tạo từ token với claims chưa hết hạn.
- Sự kiện thay đổi role chưa được truyền sang các node của cluster.
- Mỗi API áp dụng chính sách khác nhau hoặc cache kết quả kiểm tra.

Phương án vận hành:

1. Xác định thời gian tối đa cho phép quyền cũ còn hiệu lực.
2. Thiết kế chiến lược reauthentication, refresh token hoặc invalidation phiên phù hợp.
3. Với hành động nhạy cảm, cân nhắc kiểm tra permission cập nhật trong service nghiệp vụ.
4. Ghi audit khi thay role và khi truy cập bị từ chối.
5. Kiểm thử quyền thu hồi khi người dùng đang mở nhiều tab, có nhiều session và trên nhiều node.

Không giả định `isUserInRole()` luôn truy vấn database trong từng request. Hành vi refresh role phụ thuộc Realm, cache và kiến trúc xác thực được chọn.

## 21. HTTP status: 401, 403 và redirect của FORM

Các tình huống thường gặp:

| Trạng thái request | Hành vi điển hình |
|---|---|
| Chưa xác thực, truy cập tài nguyên yêu cầu BASIC | 401 với authentication challenge phù hợp |
| Chưa xác thực, truy cập tài nguyên dùng FORM | Redirect/forward đến login page theo cơ chế FORM |
| Đã xác thực nhưng không có role | Thường 403 Forbidden |
| Servlet tự kiểm tra `getUserPrincipal()==null` | Có thể tự trả 401 nhưng không tự phát challenge nếu không dùng container authentication flow |
| Có role URL nhưng không có quyền trên object | 403 hoặc 404 theo chính sách nghiệp vụ |
| Hệ thống backend/Realm lỗi | Có thể xuất hiện lỗi 5xx/timeout; không được mặc định cấp quyền khi không kiểm tra được |

Phân biệt **401 vì chưa xác thực** với **403 vì không đủ quyền** giúp client biết có cần đăng nhập lại hay không. Tuy nhiên, status quan sát được có thể do reverse proxy, application framework hoặc Tomcat tạo ra, và sẽ khác nhau tùy login mechanism.

Khi lỗi, không trả chi tiết danh sách role thật, thông tin nhóm người dùng hoặc stack trace cho client. Log nội bộ có thể lưu mã lỗi và correlation ID, nhưng không ghi password, session ID, access token hoặc cookie nguyên văn.

## 22. Kiểm thử bằng curl và ma trận role

Giả sử đã triển khai một web application tại `/report-app` với BASIC authentication chỉ trong môi trường staging có HTTPS. Có thể dùng curl:

```bash
# curl sẽ yêu cầu nhập mật khẩu cho tài khoản thử nghiệm.
curl -i --basic -u demo-viewer \
  https://staging.example.test/report-app/reports/list

# Tài khoản admin được cấp role phù hợp.
curl -i --basic -u demo-admin \
  https://staging.example.test/report-app/admin/config
```

Không đặt mật khẩu trực tiếp trong dòng lệnh lưu shell history. Trong môi trường staging tự quản lý, chứng chỉ HTTPS phải hợp lệ; tránh dùng cờ bỏ kiểm tra chứng chỉ như một giải pháp mặc định.

Ma trận kiểm thử:

| Tài khoản | GET `/reports/list` | GET `/admin/config` | POST `/admin/config` |
|---|---|---|---|
| Chưa xác thực | Yêu cầu authentication | Yêu cầu authentication | Yêu cầu authentication |
| Chỉ REPORT_VIEWER | Cho phép | 403 | 403 |
| REPORT_ADMIN | Cho phép | Cho phép | Cho phép |
| Role không liên quan | 403 | 403 | 403 |

Trong các ô trên, dấu `BASIC` có thể dẫn đến 401/challenge; FORM có thể redirect trang login. Đây là **kỳ vọng chính sách** của ví dụ ở phần 5, không phải dữ liệu đo được từ một server thật. Hãy xây dựng test tự động gọi cả URL chính xác, path con, các method và các trường hợp bị thiếu role.

Nên có thêm test kiểm tra:

- User chưa xác thực không được qua protected endpoint.
- User với role hợp lệ được truy cập đúng chức năng.
- User có nhiều role không vô tình bị thu hồi chức năng đã cấp.
- Role thay đổi hoặc bị thu hồi tác động đến session/token theo thiết kế.
- Security constraint vẫn được áp dụng sau redirect và qua reverse proxy.
- Method không hỗ trợ không trở thành đường đi vòng chính sách.
- Tài nguyên trong `/WEB-INF` không được client truy cập trực tiếp.
- Các endpoint API và UI cùng tuân thủ một mô hình quyền.

## 23. Chẩn đoán cấu hình role và principal

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `getUserPrincipal()` luôn null | Chưa có container auth, URL chưa bị constraint hoặc framework tự quản lý identity | Cấu hình login-config, Realm, URL và security framework |
| `isUserInRole()` luôn false | Thiếu role trong Realm, sai tên hoặc role-ref mapping | In role name đã khai báo; kiểm tra Principal/Realm |
| 401 dù credentials đúng | Realm không xác thực hoặc user/password không hợp lệ theo cơ chế cấu hình | Authenticator log và Realm settings |
| 403 sau khi đăng nhập thành công | User thiếu role hoặc security constraint chồng lấn | Ma trận URL/method/role và web.xml |
| Một URL không được bảo vệ | Sai url-pattern, constraint thiếu method hoặc mapping khác dự kiến | URL và method thực tế, Servlet mapping |
| Annotation không có hiệu lực | Descriptor override, metadata configuration hoặc Servlet không được container nhận diện theo annotation | Deployment descriptor và startup logs |
| Role-ref cho kết quả khác nhau giữa hai Servlet | Mapping có phạm vi theo Servlet | Servlet name và security-role-ref của từng Servlet |
| `request.logout()` nhưng SSO vẫn active | Phiên/token ở IdP hoặc gateway còn hiệu lực | Quy trình logout liên hệ nhiều lớp |
| Quyền thay đổi nhưng session vẫn giữ quyền cũ | Cache principal/role hoặc JWT claims còn hiệu lực | Chính sách refresh/revoke |
| Role có trong token nhưng `isUserInRole()` false | Framework/gateway chưa bridge role sang Servlet API | Mapping và nguồn identity thực tế |
| Lỗi chỉ xảy ra sau chuyển Tomcat 9→10 | Namespace `javax.servlet`/`jakarta.servlet` không khớp | WAR dependencies, imports và phiên bản Tomcat |

Các điểm quan sát hữu ích: Tomcat startup/authenticator logs, cấu hình Realm của đúng Engine/Host/Context, access logs có correlation ID, phương thức HTTP, URL mapping và vị trí policy được thực thi. Không bật debug log chứa credentials trên production.

## 24. Bài thực hành tích hợp

Một bài thực hành trên Tomcat thử nghiệm có thể gồm:

1. Chuẩn bị WAR chứa `/reports/list`, `/admin/config` và `/account/whoami`.
2. Khai báo `REPORT_VIEWER` và `REPORT_ADMIN` trong `web.xml`.
3. Cấu hình BASIC và Realm test với hai tài khoản riêng.
4. Dùng `@ServletSecurity` hoặc `web.xml` để chặn truy cập URL và so sánh kết quả.
5. Từ `/account/whoami`, quan sát `getUserPrincipal()`, `getRemoteUser()`, `getAuthType()` và `isUserInRole()`.
6. Thêm một `security-role-ref` ánh xạ tên `approver` đến `REPORT_ADMIN`.
7. Kiểm thử ẩn danh, viewer, admin, role không liên quan và method ngoài dự kiến.
8. Tạo endpoint có kiểm tra ownership để chứng minh role URL không đủ bảo vệ dữ liệu của người khác.
9. Thử logout/relogin và đổi session ID để xác minh vòng đời danh tính.
10. Khôi phục cấu hình thử nghiệm, không mang account demo hoặc logging nhạy cảm sang production.

Kết quả kỳ vọng: người học không chỉ thấy status 200/401/403 mà còn giải thích được **ai tạo Principal, role lấy từ đâu, policy nào từ chối request và kiểm tra nghiệp vụ nào cần chạy thêm**.

## 25. Checklist bảo mật production

- [ ] Xác định rõ nguồn identity: container Realm, framework, IdP hay gateway.
- [ ] Không trộn hai mô hình role mà không có mapping/bridge được thiết kế.
- [ ] Khai báo security constraints cho URL và method nhạy cảm; default deny khi phù hợp.
- [ ] Dùng `getUserPrincipal()` để xác định container principal, không xem session tồn tại là đã đăng nhập.
- [ ] Dùng `isUserInRole()` cho kiểm tra role trong phạm vi Servlet với role mapping đúng.
- [ ] Kiểm tra quyền đối với từng tài nguyên/tenant ở service nghiệp vụ.
- [ ] Không dùng role/client parameter, cookie tùy ý hoặc header tự gửi làm nguồn quyền.
- [ ] Áp dụng least privilege và đặt tên role rõ ràng.
- [ ] Bật HTTPS, Secure/HttpOnly cookie và chính sách session fixation phù hợp.
- [ ] Áp dụng CSRF/XSS defenses phù hợp, kể cả với các ứng dụng có xác thực container-managed.
- [ ] Quản lý credentials bằng nguồn bảo mật; không đưa tài khoản demo vào production.
- [ ] Có chính sách role revocation và cache/session/token refresh.
- [ ] Phân biệt lỗi 401, 403 và lỗi dịch vụ xác thực; không fail-open.
- [ ] Kiểm thử đầy đủ URL, HTTP method, role, ẩn danh và ownership.
- [ ] Chống spoofing ở reverse proxy/gateway; chỉ tin identity header từ nguồn xác thực.
- [ ] Ghi audit có correlation ID mà không làm lộ token, password hoặc session ID.
- [ ] Kiểm tra quyền cả trên API, background job và những lối vào không đi qua giao diện.
- [ ] Kiểm chứng Tomcat/Servlet namespace và cấu hình Realm trên đúng phiên bản triển khai.

**Principal trả lời “request này là ai”; role trả lời “danh tính đó thuộc nhóm quyền nào”; security constraint và `isUserInRole()` giúp Tomcat cùng Servlet thực thi chính sách ở tầng web.** Tuy nhiên, phân quyền an toàn đòi hỏi thêm việc kiểm tra ownership/tenant, kiểm soát trạng thái xác thực qua session hoặc token và kiểm thử tất cả đường truy cập. Khi những lớp này được thiết kế nhất quán, ứng dụng Java trên Tomcat có thể áp dụng nguyên tắc least privilege và tránh các lỗi 401/403 khó chẩn đoán trên production.
