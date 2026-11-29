# UserDatabaseRealm, JDBCRealm và DataSourceRealm

Khi ứng dụng Java web sử dụng **container-managed security**, Apache Tomcat có thể đảm nhiệm bước kiểm tra danh tính và vai trò của người dùng trước khi servlet được gọi. Tomcat dùng một thành phần gọi là **Realm** để tra cứu thông tin người dùng, kiểm tra credential và cung cấp tập role phục vụ phân quyền. Ba cách tổ chức nguồn dữ liệu thường được nhắc tới là **UserDatabaseRealm**, **JDBCRealm** và **DataSourceRealm**.

Điểm quan trọng về tương thích: **JDBCRealm là lựa chọn cũ, đã deprecated trên Tomcat 9 và bị loại bỏ từ Tomcat 10**. Với Tomcat 10.1/11, nếu lưu người dùng trong cơ sở dữ liệu quan hệ, hãy dùng `DataSourceRealm` hoặc một giải pháp xác thực phù hợp khác. `UserDatabaseRealm` vẫn hữu ích cho môi trường nhỏ, nội bộ hoặc thử nghiệm, nhưng không phải thiết kế tối ưu cho hệ thống có số lượng tài khoản lớn.

Bài này tập trung vào cách ba Realm kết nối nguồn dữ liệu với cơ chế xác thực/phân quyền của Tomcat, kèm ví dụ cấu hình, lưu mật khẩu, JNDI, giới hạn phiên bản và quy trình vận hành an toàn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích trách nhiệm của `Realm`, `Authenticator`, `Principal` và các role trong Catalina.
- Biết phạm vi áp dụng Realm ở Engine, Host và Context và cách cấu hình `web.xml` để dùng container-managed security.
- Khai báo `UserDatabaseRealm` với global JNDI `UserDatabase` và `tomcat-users.xml`.
- Nhận biết `JDBCRealm` legacy, hạn chế single connection và cách chuyển sang `DataSourceRealm`.
- Cấu hình `DataSourceRealm` từ JNDI DataSource với bảng users/user_roles và connection pool.
- Hiểu `CredentialHandler`, password hashing, thời điểm thay đổi role có hiệu lực và cơ chế lockout.
- Kiểm tra sự cố 401/403, JNDI lookup, driver, SQL, role mapping và connection pool.
- Chọn Realm phù hợp với Tomcat 9, 10.1/11 và yêu cầu bảo mật production.

## 1. Realm đứng ở đâu trong quá trình xác thực?

Tomcat có thể xử lý request theo cơ chế bảo mật khai báo bởi ứng dụng: `web.xml` xác định URL/method cần bảo vệ và role được phép truy cập; Authenticator quyết định cách yêu cầu người dùng chứng minh danh tính (BASIC, FORM, CLIENT-CERT hoặc cơ chế được hỗ trợ). **Realm** cung cấp nguồn xác minh credential và lấy các role gắn với danh tính.

```text
Client yêu cầu /catalog/admin
           |
           v
HTTP Connector / Coyote
           |
           v
Engine -> Host -> Context
           |
           v
Security constraints + Authenticator (Tomcat)
           |
           | Chưa xác thực: challenge / login flow
           v
Realm.authenticate(credentials)
           |
           +---- thất bại -> không có Principal -> từ chối/challenge
           |
           +---- thành công -> Principal + roles
                                     |
                                     v
                         Kiểm tra security-constraint
                                     |
                     +---------------+---------------+
                     |                               |
                  Không đủ role                  Được phép
                     |                               |
                    403                     Filter chain -> Servlet
```

Sơ đồ là mô hình khái niệm: thứ tự xử lý cụ thể còn phụ thuộc loại authentication, Valve, phiên đăng nhập hiện tại và phiên bản Tomcat. **Realm không trực tiếp xử lý URL của ứng dụng**, không là servlet filter và không thay thế logic nghiệp vụ. Cơ chế phân quyền ở cấp Servlet chỉ bảo vệ các URL/method và role đã khai báo; kiểm tra quyền với từng đối tượng cụ thể (ví dụ đơn hàng có thuộc đúng người dùng không) vẫn cần thực hiện ở tầng ứng dụng.

### 1.1. Authentication khác authorization

| Khái niệm | Câu hỏi | Thành phần điển hình |
|---|---|---|
| Authentication | Người gửi request là ai? Credential có hợp lệ? | Authenticator + Realm/CredentialHandler |
| Principal | Danh tính container đã chấp nhận | `java.security.Principal` qua Servlet API |
| Role-based authorization | Người dùng có role cần thiết để truy cập URL/method này? | `security-constraint`, Realm, Authenticator |
| Resource-level authorization | Người dùng có được sửa *đơn hàng 42* hay không? | Service/business policy của ứng dụng |

Một Principal đã xác thực không có nghĩa có toàn quyền. Ngược lại, một người dùng tồn tại trong database chưa chắc đã đăng nhập thành công nếu credential không khớp thuật toán hashing hoặc tài khoản đã bị khóa bởi lớp bảo vệ khác.

### 1.2. Phạm vi cấu hình Realm trong Catalina

Realm được gắn vào một trong các container: `Engine`, `Host` hoặc `Context`. Realm ở cấp cao được các container con kế thừa nếu không cấu hình Realm riêng. Mỗi Engine/Host/Context thông thường chỉ có một Realm trực tiếp, nhưng `CombinedRealm` hoặc `LockOutRealm` có thể chứa Realm con.

```text
Server
└── Service
    └── Engine [Realm A]
        ├── Host: example.test
        │   ├── Context: /catalog  -> kế thừa Realm A
        │   └── Context: /admin    -> Realm B (ghi đè)
        └── Host: internal.test     -> kế thừa Realm A
```

Nếu hệ thống có tài khoản quản trị Tomcat và tài khoản nghiệp vụ, không nên dùng chung một tập tài khoản/role chỉ vì hai ứng dụng cùng thuộc một Host. Cân nhắc Realm theo Context hoặc tách instance/nguồn identity khi cần cô lập quyền truy cập.

## 2. So sánh ba implementation

| Tiêu chí | UserDatabaseRealm | JDBCRealm (legacy) | DataSourceRealm |
|---|---|---|---|
| Lớp | `org.apache.catalina.realm.UserDatabaseRealm` | `org.apache.catalina.realm.JDBCRealm` | `org.apache.catalina.realm.DataSourceRealm` |
| Nguồn identity | JNDI UserDatabase; thường XML | JDBC driver + kết nối trực tiếp | JNDI JDBC DataSource |
| Phạm vi phiên bản | Có trên Tomcat 9/10/11 | **Tomcat 9 và cũ hơn; removed từ 10** | Có trên Tomcat 9/10/11 |
| Dữ liệu ban đầu | Thường nạp user/role từ `tomcat-users.xml` | Tra user/role qua SQL | Tra user/role qua SQL |
| Concurrency DB | Không dùng DB nếu backend XML | Một connection, xác thực phải đồng bộ | Pool có thể xử lý nhiều xác thực đồng thời |
| Cập nhật tài khoản | Qua UserDatabase API/JMX, nguồn XML hoặc backend phù hợp | Qua hệ thống quản trị DB | Qua hệ thống quản trị DB |
| Quy mô phù hợp | Nhỏ, thay đổi ít | Chỉ bảo trì hệ thống cũ | Hợp lý hơn cho nguồn identity quan hệ |
| Rủi ro chính | File credentials, quyền ghi/JMX, quy mô | Bottleneck, deprecated/removed | Pool, JNDI scope, DB availability, secret handling |

**Chọn nhanh:** môi trường nhỏ hoặc quản trị nội bộ đơn giản có thể dùng UserDatabaseRealm; một ứng dụng legacy còn Tomcat 9 có thể gặp JDBCRealm nhưng nên lập kế hoạch chuyển; hệ thống cần tài khoản/role trong RDBMS thường chọn DataSourceRealm. Nếu nghiệp vụ cần MFA, federation, OIDC/SSO hoặc chính sách tài khoản phức tạp, Realm dạng bảng users/roles cơ bản có thể không đủ; cân nhắc hệ thống identity chuyên dụng.

## 3. Cấu hình `web.xml` để Tomcat thực sự dùng Realm

Chỉ khai báo `<Realm>` trong `server.xml` **không tự động yêu cầu đăng nhập cho mọi endpoint**. Ứng dụng phải khai báo vùng bảo vệ và phương thức xác thực, hoặc có cơ chế bảo mật container khác phù hợp.

Ví dụ trong `WEB-INF/web.xml`, bảo vệ các URL `/admin/*` cho role `catalog-admin`:

```xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Catalog admin pages</web-resource-name>
        <url-pattern>/admin/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>catalog-admin</role-name>
    </auth-constraint>
    <user-data-constraint>
        <transport-guarantee>CONFIDENTIAL</transport-guarantee>
    </user-data-constraint>
</security-constraint>

<login-config>
    <auth-method>BASIC</auth-method>
    <realm-name>Catalog Training</realm-name>
</login-config>

<security-role>
    <role-name>catalog-admin</role-name>
</security-role>
```

Đoạn là **fragment** để đặt trong một `<web-app>` hợp lệ, với thứ tự các phần tử theo đúng schema ứng dụng. Ở đây **không khai báo `<http-method>`**, nên constraint bảo vệ mọi HTTP method cho URL `/admin/*`. Nếu chỉ liệt kê GET/POST, các method khác có thể nằm ngoài constraint và tạo lỗ hổng method-specific; hãy kiểm tra cả HEAD, PUT, DELETE và các method mở rộng theo contract của ứng dụng.

`BASIC` chỉ dùng qua HTTPS đã xác minh; credential BASIC là giá trị có thể giải mã từ header, không được bảo vệ bởi encoding Base64. `CONFIDENTIAL` yêu cầu đường truyền an toàn nhưng Connector và reverse proxy vẫn phải được cấu hình HTTPS/scheme/redirect chính xác; chỉ khai báo trong `web.xml` không tự cung cấp TLS certificate.

### 3.1. Java Servlet nhìn thấy gì sau xác thực?

```java
package com.example.catalog.web;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.security.Principal;

@WebServlet("/admin/whoami")
public final class WhoAmIServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws ServletException, IOException {
        Principal principal = request.getUserPrincipal();
        if (principal == null) {
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
            return;
        }

        boolean isAdmin = request.isUserInRole("catalog-admin");
        response.setHeader("Cache-Control", "no-store");
        response.setContentType("text/plain");
        response.setCharacterEncoding("UTF-8");
        response.getWriter().write(
                "authenticated=" + principal.getName()
                + ", catalog-admin=" + isAdmin);
    }
}
```

Đây là ví dụ hiển thị danh tính trong môi trường lab; không cung cấp endpoint liệt kê thông tin cá nhân hoặc role cho client không đáng tin cậy. Với endpoint đã được security constraint bảo vệ, Tomcat thường chặn request chưa xác thực hoặc thiếu role **trước** khi vào Servlet, nhưng kiểm tra `getUserPrincipal()` vẫn giúp minh họa API.

**Phân biệt response:** 401 thường dùng khi chưa xác thực hoặc credential sai và có challenge; 403 khi đã xác thực nhưng không có quyền. Với FORM authentication, người dùng có thể được redirect tới trang login trước khi nhận response cuối; đừng áp dụng máy móc cùng status cho mọi authenticator.

## 4. UserDatabaseRealm: xác thực qua JNDI UserDatabase

`UserDatabaseRealm` không đọc trực tiếp một danh sách user từ thuộc tính Realm. Nó tra tới một resource triển khai interface `org.apache.catalina.UserDatabase` thông qua JNDI. Backend phổ biến của resource này là XML `$CATALINA_BASE/conf/tomcat-users.xml`.

```text
Container-managed authentication
             |
             v
UserDatabaseRealm
             |
             | resourceName="UserDatabase"
             v
Global JNDI: UserDatabase
             |
             v
MemoryUserDatabaseFactory
             |
             v
$CATALINA_BASE/conf/tomcat-users.xml
```

### 4.1. Khai báo global UserDatabase resource

Trong `$CATALINA_BASE/conf/server.xml`, dưới `Server`:

```xml
<GlobalNamingResources>
    <Resource
        name="UserDatabase"
        auth="Container"
        type="org.apache.catalina.UserDatabase"
        description="Catalog lab user database"
        factory="org.apache.catalina.users.MemoryUserDatabaseFactory"
        pathname="conf/tomcat-users.xml"
        readonly="true" />
</GlobalNamingResources>
```

`pathname` tương đối tính từ `CATALINA_BASE`. `readonly="true"` giúp tránh vô tình ghi đè file qua UserDatabase API, nhưng **không** thay cho quyền file OS. Resource này tồn tại trong global JNDI namespace; web application không mặc nhiên đọc được nó nếu chưa được cấp `ResourceLink`. Realm cấu hình ở Engine/Host có thể tham chiếu resource global trực tiếp.

### 4.2. Realm tham chiếu resource

Ví dụ trong `server.xml`, đặt trong `Engine`:

```xml
<Realm className="org.apache.catalina.realm.UserDatabaseRealm"
       resourceName="UserDatabase">
    <CredentialHandler
        className="org.apache.catalina.realm.SecretKeyCredentialHandler"
        algorithm="PBKDF2WithHmacSHA256"
        iterations="120000"
        saltLength="16"
        keyLength="256" />
</Realm>
```

`CredentialHandler` phía dưới là cấu hình **minh họa** để xác minh credential lưu bằng PBKDF2; iterations và các chi phí cần benchmark với chính phiên bản Java/Tomcat đang chạy. Mọi credential trong file user phải được tạo bằng **đúng thuật toán và định dạng** mà handler này có thể xác minh. Đừng thay handler trên một Realm đang phục vụ người dùng mà chưa chuẩn bị migration hash và kế hoạch rollback.

### 4.3. Cấu trúc file tomcat-users.xml

```xml
<?xml version="1.0" encoding="UTF-8"?>
<tomcat-users>
    <role rolename="catalog-viewer"/>
    <role rolename="catalog-admin"/>

    <user username="lab-reader"
          password="REPLACE_WITH_GENERATED_PBKDF2_HASH"
          roles="catalog-viewer"/>

    <user username="lab-admin"
          password="REPLACE_WITH_GENERATED_PBKDF2_HASH"
          roles="catalog-viewer,catalog-admin"/>
</tomcat-users>
```

Các chuỗi `REPLACE_WITH_GENERATED_PBKDF2_HASH` **không phải hash hợp lệ** và **không phải mật khẩu có thể đăng nhập**. Trước khi chạy lab, tạo hash bằng công cụ tương thích với `CredentialHandler`; không đưa mật khẩu thật hoặc hash thật vào repository. Tài khoản quản trị Tomcat Manager như `manager-gui` nên tách khỏi role ứng dụng như `catalog-admin`, và chỉ cấp quyền quản trị cho người thật sự cần.

### 4.4. Cập nhật người dùng và role có hiệu lực ra sao?

UserDatabaseRealm thường nạp nội dung XML vào resource khi Tomcat khởi động. Dữ liệu trong resource có thể được sửa qua API/JMX và, tùy cấu hình `watchSource` hoặc cách vận hành, file có thể được theo dõi để reload khi thay đổi. **Không nên hứa mọi chỉnh sửa file thủ công có hiệu lực tức thì:** xác minh behavior của `MemoryUserDatabaseFactory`, `watchSource`, quyền ghi và phiên bản Tomcat.

Với UserDatabaseRealm, Principal mặc định có thể giữ liên hệ với UserDatabase để role thay đổi được phản ánh trong quá trình kiểm tra quyền; thuộc tính `useStaticPrincipal="true"` chuyển sang Principal tĩnh hơn, thuận tiện cho một số trường hợp serialization nhưng thay đổi cách role update tác động tới phiên đã đăng nhập.

UserDatabaseRealm phù hợp cấu hình nhỏ, tương đối tĩnh; không phù hợp để tự động mở rộng thành kho hàng triệu tài khoản, xử lý password reset quy mô lớn hay hệ thống quản lý quyền tinh vi.

## 5. JDBCRealm: hiểu đúng cấu hình legacy và giới hạn

`JDBCRealm` từng cho phép Tomcat mở kết nối JDBC trực tiếp và truy vấn user/role. Tuy nhiên:

- Tomcat 9 đánh dấu JDBCRealm **deprecated**.
- Tài liệu Tomcat 9 nêu rõ JDBCRealm bị loại bỏ từ **Tomcat 10**.
- JDBCRealm giữ **một kết nối DB** và đồng bộ các lần xác thực để tránh dùng connection đó đồng thời; tải xác thực cao có thể gây nghẽn.
- **Không dùng** `org.apache.catalina.realm.JDBCRealm` làm cấu hình mới trên Tomcat 10.1 hoặc 11.

### 5.1. Nhận diện file cấu hình cũ

Đây là **ví dụ legacy dành cho việc đọc/migration trên Tomcat 9**, không phải mẫu được khuyên triển khai:

```xml
<!-- LEGACY ONLY: Tomcat 9, không dùng trong Tomcat 10/11 -->
<Realm className="org.apache.catalina.realm.JDBCRealm"
       driverName="org.postgresql.Driver"
       connectionURL="jdbc:postgresql://db.internal.example:5432/identity"
       connectionName="realm_reader"
       connectionPassword="REPLACE_WITH_MANAGED_SECRET"
       userTable="users"
       userNameCol="user_name"
       userCredCol="password_hash"
       userRoleTable="user_roles"
       roleNameCol="role_name" />
```

Nội dung này giúp nhận diện các thuộc tính cần chuyển đi: `driverName`, `connectionURL`, `connectionName` và `connectionPassword` sẽ thuộc DataSource mới; các thuộc tính ánh xạ bảng/cột sẽ giữ ở DataSourceRealm. Tránh lưu mật khẩu DB dạng rõ trong `server.xml` và tuyệt đối không commit secret vào source control.

### 5.2. Vì sao single connection là vấn đề?

Giả sử quá trình xác thực truy vấn DB mất 30 ms và chỉ một lần tra cứu được phép dùng connection tại một thời điểm. Độ trễ trong queue có thể tăng mạnh khi nhiều request đồng thời cần xác thực, ngay cả khi Connector có hàng trăm worker thread. Tăng `maxThreads` **không** loại bỏ điểm nghẽn trong JDBCRealm.

Một connection đơn cũng nhạy cảm với lỗi mạng/DB, có thể cần reconnect và khiến các authentication request chờ. `DataSourceRealm` sử dụng DataSource/pool nên có thể chia tải truy vấn qua nhiều connection và cấu hình timeout, validation, giới hạn pool phù hợp.

## 6. DataSourceRealm: nguồn user/role qua JNDI JDBC DataSource

`DataSourceRealm` nhận tên JNDI `DataSource` đã được quản lý bởi Tomcat. Nó không quản lý user nghiệp vụ và không thay đổi schema DB; nó dùng những bảng/cột được cấu hình để xác minh credential và lấy role.

```text
Authenticator
      |
      v
DataSourceRealm
      |
      | dataSourceName="jdbc/RealmDB"
      v
JNDI DataSource
      |
      v
Connection Pool
      |
      +---- JDBC connection A ---> identity database
      +---- JDBC connection B ---> users / user_roles
      +---- JDBC connection C ---> lookup credentials/roles
```

### 6.1. Thiết kế schema tối thiểu

Ví dụ schema khái niệm (điều chỉnh cú pháp theo PostgreSQL/MySQL/DB thực tế):

```sql
CREATE TABLE users (
    user_name VARCHAR(128) PRIMARY KEY,
    password_hash VARCHAR(512) NOT NULL
);

CREATE TABLE user_roles (
    user_name VARCHAR(128) NOT NULL,
    role_name VARCHAR(128) NOT NULL,
    PRIMARY KEY (user_name, role_name),
    FOREIGN KEY (user_name) REFERENCES users(user_name)
);
```

`password_hash` phải chứa credential đã được hash/salt với thuật toán tương thích `CredentialHandler`, không lưu plain text. Index theo `user_name` giúp truy vấn tìm user/role hiệu quả. Ví dụ này chưa bao gồm trạng thái tài khoản, nhóm, tenant hoặc thời gian khóa; nếu ứng dụng yêu cầu các chính sách đó, phải thiết kế cơ chế bổ sung. Đừng kỳ vọng DataSourceRealm tự hiểu cột `disabled`, `expires_at` hoặc role phân cấp khi không có cấu hình/plugin tương ứng.

### 6.2. Khai báo JDBC DataSource

Với Realm ở cấp Engine/Host, nên dùng DataSource global được quản trị ở cấp Tomcat. Ví dụ **một phần** `server.xml`:

```xml
<GlobalNamingResources>
    <Resource name="jdbc/RealmDB"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal.example:5432/identity"
              username="realm_reader"
              password="INJECT_FROM_SECRET_STORE"
              maxTotal="20"
              maxIdle="5"
              minIdle="2"
              maxWaitMillis="10000"
              validationQuery="SELECT 1"
              testOnBorrow="true" />
</GlobalNamingResources>
```

Đây là **ví dụ minh họa**, không copy trực tiếp vào production: phải có driver PostgreSQL phù hợp, kiểm tra pool factory của bản Tomcat đang dùng, TLS/DB CA validation, cấu hình secret và giới hạn của database. Tên type là `javax.sql.DataSource` vì đây là **API JDBC của JDK**, không phải namespace Servlet `javax.servlet`; nó vẫn đúng khi ứng dụng dùng `jakarta.servlet` trên Tomcat 10/11.

Nếu thư viện driver cần được pool cấp Tomcat nạp, đặt JDBC driver vào classpath có thể truy cập bởi Common loader như `$CATALINA_BASE/lib`, không mặc định chỉ đóng gói trong WAR. Tài khoản `realm_reader` chỉ cần quyền `SELECT` trên các bảng user/role. Ứng dụng quản trị riêng chịu trách nhiệm tạo/xóa tài khoản và cấp quyền; DataSourceRealm không tự cập nhật chúng.

### 6.3. Cấu hình Realm tham chiếu DataSource

Đặt Realm trong `Engine` hoặc `Host` phù hợp:

```xml
<Realm className="org.apache.catalina.realm.DataSourceRealm"
       dataSourceName="jdbc/RealmDB"
       localDataSource="false"
       userTable="users"
       userNameCol="user_name"
       userCredCol="password_hash"
       userRoleTable="user_roles"
       roleNameCol="role_name">
    <CredentialHandler
        className="org.apache.catalina.realm.SecretKeyCredentialHandler"
        algorithm="PBKDF2WithHmacSHA256"
        iterations="120000"
        saltLength="16"
        keyLength="256" />
</Realm>
```

`dataSourceName` phải trùng JNDI name của global resource. `localDataSource="false"` là lựa chọn cho global DataSource và cũng là giá trị mặc định. Realm chỉ tra đúng những cột được cấu hình; nếu schema database đổi tên, phải đồng thời cập nhật cấu hình Realm và migration DB.

### 6.4. DataSource đặt ở Context: `localDataSource=true`

Nếu Realm thuộc riêng một `Context`, có thể khai báo `Resource` trong Context và đặt `localDataSource="true"`. Ví dụ dưới đây là **một Context độc lập** khác với ví dụ global ở trên:

```xml
<Context>
    <Resource name="jdbc/LocalRealmDB"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal.example:5432/identity"
              username="realm_reader"
              password="INJECT_FROM_SECRET_STORE"
              maxTotal="10" />

    <Realm className="org.apache.catalina.realm.DataSourceRealm"
           localDataSource="true"
           dataSourceName="jdbc/LocalRealmDB"
           userTable="users"
           userNameCol="user_name"
           userCredCol="password_hash"
           userRoleTable="user_roles"
           roleNameCol="role_name">
        <CredentialHandler
            className="org.apache.catalina.realm.SecretKeyCredentialHandler"
            algorithm="PBKDF2WithHmacSHA256"
            iterations="120000"
            saltLength="16"
            keyLength="256" />
    </Realm>
</Context>
```

`CredentialHandler` trong Realm phải khớp dữ liệu PBKDF2 đã lưu trong DB; các con số vẫn chỉ minh họa cho lab. Một Realm thuộc Engine/Host không nên trỏ tới JNDI resource chỉ tồn tại trong namespace của một Context con; parent không tự nhìn thấy local resource đó.

### 6.5. Lưu ý về tra cứu dữ liệu và thay đổi role

Khi có yêu cầu xác thực mới, Realm có thể truy vấn thông tin user/role hiện có trong DB. Tuy vậy, **Principal đã xác thực có thể được cache trong session/Authenticator** tùy phương thức login. Với `DataSourceRealm`, việc cập nhật password hoặc role trong DB **không nhất thiết thu hồi quyền của mọi phiên đã đăng nhập ngay lập tức**. Muốn thu hồi quyền tức thì cần cơ chế revoke session, reauthentication hoặc policy ở tầng ứng dụng/identity service.

DataSourceRealm phù hợp cấu trúc user/role đơn giản. Nó không phải ORM, không tự tạo schema, không tự quản lý password reset hoặc MFA, và không bảo đảm authorization cấp resource ngoài các constraint/role đã khai báo.

## 7. CredentialHandler: không lưu mật khẩu dạng rõ

`CredentialHandler` là thành phần Tomcat dùng để so sánh credential người dùng cung cấp với bản ghi lưu tại Realm. Nếu không khai báo handler, Tomcat sử dụng mặc định `MessageDigestCredentialHandler`; **không nên dựa vào mặc định để triển khai password policy**, vì việc không chỉ định thuật toán có thể dẫn đến kiểm tra plain text.

```text
User gửi password
         |
         v
Authenticator
         |
         v
Realm lấy stored credential
         |
         v
CredentialHandler.matches(raw, stored)
         |
         +---- true  -> Principal/roles
         +---- false -> xác thực thất bại
```

Tomcat hỗ trợ `SecretKeyCredentialHandler` dựa trên `SecretKeyFactory` của JDK, ví dụ PBKDF2. Stored credential theo dạng Tomcat mô tả:

```text
hexSalt$iterationCount$hexDerivedKey
```

Không dùng SHA-256 đơn thuần, MD5, SHA-1 hoặc plain text để lưu password mới. Khi tạo hash, cần salt ngẫu nhiên riêng từng mật khẩu, cost đủ lớn theo threat model hiện tại, quản lý thuật toán/phiên bản và kiểm thử tốc độ xác thực. PBKDF2 phù hợp khi dùng handler chuẩn của Tomcat; nếu hệ thống đã có identity service với Argon2id/bcrypt, nên giữ cơ chế hashing của identity service thay vì tùy tiện chuyển định dạng.

### 7.1. Tạo hash tương thích

Các script `$CATALINA_HOME/bin/digest.sh` hoặc `digest.bat` cung cấp tiện ích tạo credential theo một số thuật toán/handler của Tomcat. Cú pháp option có thể thay đổi theo phiên bản; dùng `-help` hoặc tài liệu đúng bản trước khi chạy và **không đặt mật khẩu production trực tiếp trong shell history/command line**. Có thể dùng công cụ provisioning riêng để tạo hash đúng định dạng và lưu bằng quy trình an toàn.

Đừng tự tạo một `password_hash` tùy ý bằng thư viện có cùng tên thuật toán rồi giả định tương thích với `CredentialHandler`: cần khớp encoding, salt, work factor, key length và cách biểu diễn dữ liệu. Hãy kiểm thử bằng một tài khoản lab trước khi đưa vào DB thật.

### 7.2. Dùng lại credential hash khi migrate

Khi chuyển từ JDBCRealm Tomcat 9 sang DataSourceRealm, đừng đổi password hash hàng loạt nếu chưa cần. Giữ `userCredCol`, chọn CredentialHandler có thể đọc định dạng hiện tại và tạo kế hoạch nâng hash sau lần xác thực thành công theo chính sách. Nếu hệ thống đang dùng plain text, cần kế hoạch migration có kiểm soát, không chỉ chuyển tên class Realm.

Không log mật khẩu, authorization header, session cookie, hash hay chuỗi kết nối chứa secret. Bảo vệ file `tomcat-users.xml`, `server.xml` và các nguồn secret theo nguyên tắc least privilege.

## 8. Quyền và mapping role: những nhầm lẫn phổ biến

Trong `web.xml`, tên `catalog-admin` là **logical role** mà ứng dụng yêu cầu. Realm phải trả role phù hợp với tên/ánh xạ do container áp dụng. Các lỗi thường gặp:

- Gõ `catalog_admin` trong DB nhưng `catalog-admin` trong `web.xml`.
- Gán role `manager-gui` cho mọi user vì muốn “dùng tài khoản Tomcat” trong ứng dụng.
- Có security constraint cho GET nhưng bỏ sót POST/DELETE.
- Dùng `<auth-constraint/>` rỗng rồi nghĩ rằng mọi người đã đăng nhập đều được phép; trong Servlet security, constraint rỗng có thể **cấm truy cập**.
- Nhầm `*` và `**` trong role constraint hoặc tự thay `allRolesMode` sang giá trị nới lỏng mà không hiểu tác động.
- Coi một role ở tầng container đủ để cho phép truy cập bản ghi thuộc tenant khác.

Nên giữ `allRolesMode="strict"` trừ khi có yêu cầu tương thích cụ thể và đã đánh giá. Nếu dùng `security-role-ref` để ánh xạ tên role logic của servlet, phải kiểm tra cách `isUserInRole` được giải quyết tương ứng.

## 9. LockOutRealm và giới hạn brute-force

Các Realm cơ bản không mặc nhiên có chính sách chống brute-force. Tomcat có `LockOutRealm`, một dạng Realm có thể chứa Realm khác để hạn chế thử sai liên tiếp.

Ví dụ minh họa:

```xml
<Realm className="org.apache.catalina.realm.LockOutRealm"
       failureCount="5"
       lockOutTime="300">
    <Realm className="org.apache.catalina.realm.UserDatabaseRealm"
           resourceName="UserDatabase" />
</Realm>
```

Mẫu trên minh họa cấu trúc lồng Realm, chưa kèm CredentialHandler phù hợp với user file có hash; hãy cấu hình handler như mục 4.2 trong Realm con khi sử dụng thực tế. `failureCount` và `lockOutTime` cần kiểm tra ý nghĩa/đơn vị theo phiên bản; ví dụ không phải ngưỡng production khuyến nghị.

Lockout cục bộ trên một Tomcat **không tự động là rate limit phân tán** giữa nhiều node. Cần kết hợp kiểm soát ở proxy/identity provider, giám sát brute-force, MFA theo yêu cầu và xử lý các chiến lược DoS khóa tài khoản. Không dùng fallback cho phép xác thực từ một Realm “dễ hơn” nếu có lỗi DB mà chưa xem xét rủi ro.

### 9.1. CombinedRealm và rủi ro fallback

`CombinedRealm` thử các Realm con theo thứ tự; Realm đầu xác thực thành công sẽ quyết định Principal và các role trả về. Nó hữu ích khi nhiều nguồn danh tính phải cùng tồn tại, nhưng không có nghĩa các role được cộng dồn từ mọi nguồn, cũng không bảo đảm fail-closed trong mọi cấu hình. Nếu một nguồn chứa tài khoản trùng tên với quyền khác nhau, thứ tự Realm có thể làm thay đổi quyền truy cập. Thiết kế namespace/tên tài khoản và chính sách fallback rõ ràng.

## 10. Điểm khác biệt về role update và cache Principal

Thời điểm thay đổi user/role có hiệu lực ảnh hưởng trực tiếp tới việc khóa tài khoản hoặc thu hồi quyền.

| Nguồn/Realm | Khi nguồn thay đổi | Với phiên đã xác thực |
|---|---|---|
| UserDatabaseRealm | Resource có thể được sửa qua API/JMX hoặc reload XML theo cấu hình | Mặc định có thể phản ánh role đang được cập nhật nếu Principal còn nối với UserDatabase; `useStaticPrincipal` thay đổi điều này |
| JDBCRealm (Tomcat 9) | Query DB cho lần xác thực tiếp theo | Principal/roles đã xác thực có thể được giữ đến khi login lại |
| DataSourceRealm | Query DB cho lần xác thực tiếp theo | Principal/roles đã xác thực có thể được giữ đến khi login lại |

Thực tế còn phụ thuộc BASIC/FORM authentication, session, SSO và plugin. Nếu quản trị viên thu hồi role “admin” lúc 10:00, đừng mặc định request 10:01 từ một session FORM cũ sẽ bị từ chối chỉ vì DB đã cập nhật. Cần kiểm thử revoke flow, invalidate session/SSO cache và quyền ở tầng service khi chính sách yêu cầu thu hồi tức thời.

## 11. Di chuyển JDBCRealm sang DataSourceRealm

Các bước an toàn cho một dịch vụ legacy chạy Tomcat 9:

1. **Chụp cấu hình đang dùng:** ghi lại Realm scope, driver, URL, user/role schema, CredentialHandler, password hash format và login config.
2. **Xác nhận version đích:** Tomcat 10.1/11 không còn JDBCRealm; đồng thời ứng dụng Java web cần migrate `javax.servlet` sang `jakarta.servlet` nếu đi từ Tomcat 9 lên 10+.
3. **Tạo JNDI DataSource:** cấu hình pool, JDBC driver ở loader đúng phạm vi, TLS tới DB, read-only database account và secret injection.
4. **Chuyển mapping:** giữ `userTable`, `userNameCol`, `userCredCol`, `userRoleTable` và `roleNameCol`, đổi Realm class sang `DataSourceRealm` cùng `dataSourceName`.
5. **Giữ cơ chế xác minh credential:** xác nhận hash/handler tương thích; không đặt default thành plain text.
6. **Kiểm tra role logic:** `security-constraint` và `isUserInRole` phải khớp role trong DB.
7. **Test chức năng:** login sai/đúng, 401/403, người có một/nhiều role, user bị vô hiệu hóa, đổi mật khẩu, đổi role, timeout và logout.
8. **Test tải:** nhiều request login đồng thời, DB chậm, pool hết connection, DB restart hoặc timeout.
9. **Deploy staging/canary:** đọc log, metric pool/JMX và error rate; luôn có rollback về artifact/cấu hình cũ theo release plan.

### 11.1. Bảng ánh xạ thuộc tính migration

| JDBCRealm cũ | Vị trí mới | Lưu ý |
|---|---|---|
| `driverName` | JNDI Resource `driverClassName` | Driver phải có trên classpath container phù hợp |
| `connectionURL` | JNDI Resource `url` | Thiết lập TLS và network policy |
| `connectionName` | JNDI Resource `username` | Chỉ cấp SELECT trên bảng cần thiết |
| `connectionPassword` | Secret cung cấp cho Resource | Không commit vào file quản lý phiên bản |
| `userTable` / `userNameCol` | `DataSourceRealm` | Giữ đúng tên bảng và cột |
| `userCredCol` | `DataSourceRealm` | Giữ hash format; kiểm tra CredentialHandler |
| `userRoleTable` / `roleNameCol` | `DataSourceRealm` | Kiểm tra join username/role |
| Single JDBC connection | Connection pool JNDI | Thiết lập maxTotal/timeout/validation theo tải |

Không kết luận đã migrate xong chỉ vì Tomcat start thành công. Realm có thể chỉ phát lỗi JNDI/SQL khi người dùng đầu tiên cố đăng nhập vào một URL được bảo vệ.

## 12. Kiểm thử bằng curl và Servlet API

Giả sử ứng dụng chạy qua HTTPS ở `https://catalog.example.test/catalog/admin/whoami` và Basic authentication được cấu hình cho lab.

```bash
# Chưa cung cấp credential: thường nhận 401 challenge.
curl -i https://catalog.example.test/catalog/admin/whoami

# curl hỏi mật khẩu qua terminal nếu chỉ nhập username.
curl -i --basic --user lab-admin \
  https://catalog.example.test/catalog/admin/whoami

# Tài khoản hợp lệ nhưng không có role cần thiết: kỳ vọng 403.
curl -i --basic --user lab-reader \
  https://catalog.example.test/catalog/admin/whoami
```

Chạy trên môi trường lab đã có cert tin cậy và tài khoản được tạo bằng hash hợp lệ. Không đưa `-u user:password` chứa mật khẩu thật vào script, process arguments hoặc lịch sử shell. Không tắt kiểm tra certificate để “sửa” lỗi realm; phân biệt lỗi TLS với 401/403.

Ma trận test gợi ý:

| Điều kiện | Kết quả cần kiểm tra |
|---|---|
| Không có credential | Challenge 401 hoặc login redirect theo auth method |
| Password sai | Không có Principal; không truy cập tài nguyên bảo vệ |
| Password đúng, thiếu `catalog-admin` | 403 |
| Password đúng và có `catalog-admin` | Servlet được gọi, 200 khi nghiệp vụ thành công |
| Đổi role trong DB | Hiệu lực trên login mới; kiểm tra cached session cũ |
| DB ngắt kết nối | Xử lý lỗi fail-closed và log an toàn, không lộ thông tin DB |
| Pool cạn | Theo dõi latency/timeout và recovery khi tải giảm |
| Context dùng Realm riêng | Không dùng nhầm user/role từ Realm cấp Engine |

## 13. Chẩn đoán 401, 403 và sự cố JNDI/DB

| Triệu chứng | Điểm nghi vấn | Cách kiểm tra |
|---|---|---|
| Login nào cũng bị 401 | User không tồn tại, CredentialHandler/hash mismatch | Kiểm tra Realm source, credential format và log lỗi |
| Login đúng nhưng 403 | Role trong DB/XML không khớp `web.xml`, method constraint | Kiểm tra role names, `security-role`, mapping URL/method |
| App không cần login dù đã khai báo Realm | Chưa có `security-constraint` hoặc URL/method ngoài phạm vi | Đọc đúng `WEB-INF/web.xml` và servlet mapping |
| Tomcat báo lỗi tìm `UserDatabase` | `resourceName` không khớp, thiếu GlobalNamingResources | Kiểm tra global resource và Realm scope |
| DataSourceRealm không tìm thấy JNDI DataSource | `dataSourceName` sai hoặc `localDataSource` không đúng | Phân biệt global JNDI với Context local JNDI |
| `ClassNotFoundException` driver | JDBC driver không nằm trong Common loader phù hợp | Kiểm tra JAR trong `CATALINA_BASE/lib` và startup classpath |
| Login chậm khi tăng tải Tomcat 9 | JDBCRealm single connection hoặc DB thiếu index | Đo thời gian auth; migrate DataSourceRealm/pool |
| Pool exhaustion | `maxTotal` nhỏ, connection leak, DB chậm | Xem pool active/idle/waiting và query latency |
| Tài khoản bị thu hồi vẫn còn truy cập | Principal/role đã cache trong session | Test relogin, invalidate session và auth policy |
| XML user file thay đổi không phản ánh | `readonly`/`watchSource`/lifecycle hoặc file path không đúng | Xem JNDI resource, log và mtime; không đoán hot reload |
| Hash thay đổi, mọi login thất bại | Algorithm/iterations/salt/keyLength không khớp | So sánh với handler dùng khi tạo hash |

### 13.1. Khi startup có vẻ bình thường nhưng login thất bại

Đọc log Catalina/Host/Context vào thời điểm **lần đăng nhập đầu tiên**, không chỉ log lúc process start. Một DataSource có thể được tạo thành công nhưng không mở/validate connection đến khi Realm cần lookup user. Nếu DB unreachable, realm phải thất bại theo hướng không xác thực được; tuyệt đối không tạo đường đi “cho phép vào khi DB lỗi”.

Để kiểm tra file cấu hình:

```bash
# Trong một môi trường có CATALINA_HOME/BASE xác định:
"$CATALINA_HOME/bin/catalina.sh" configtest
```

`configtest` giúp phát hiện một số lỗi cấu hình nhưng không thay thế test JNDI lookup, SQL query, login qua HTTPS và authorization thực tế.

### 13.2. Quan sát an toàn trong production

Theo dõi request rate và latency ở cổng login, số lần xác thực thành công/thất bại, số lần bị lockout, pool active/idle/waiting, DB errors và response 401/403. Tránh label metric chứa username hoặc session ID vì cardinality cao và nguy cơ lộ dữ liệu cá nhân.

Tăng logging tạm thời cho `org.apache.catalina.realm` hoặc resource pool theo đúng logging configuration khi cần điều tra, nhưng không log password, raw `Authorization` header hoặc JDBC connection string chứa mật khẩu. Sau điều tra, khôi phục logging level và kiểm tra retention.

## 14. Bảo mật và vận hành production

**Least privilege:** quyền DB của DataSourceRealm thường chỉ cần đọc bảng user và role. Không dùng DB owner/schema admin hay account dùng chung với app viết nghiệp vụ. Khi identity database có dữ liệu nhạy cảm khác, hạn chế quyền theo bảng/schema và network segmentation.

**Password hashing:** salt riêng từng credential, thuật toán có work factor (PBKDF2 khi dùng handler chuẩn), migration hash được thử nghiệm và không in secret ra log. Không dùng password hash như access token.

**Transport:** mọi luồng BASIC/FORM cần HTTPS và cookie/session flags phù hợp. DB connection cũng cần TLS được xác thực và rotation credential; không chỉ bảo vệ đoạn browser → proxy.

**Brute force:** thêm `LockOutRealm` hoặc kiểm soát tương đương, rate limit phân tán và monitoring. Chống credential stuffing cần phương án phù hợp danh tính và luồng sản phẩm; lockout cứng có thể bị lợi dụng để gây gián đoạn tài khoản.

**Authorization:** đừng chỉ dùng role ở cấp URL nếu hệ thống có owner/tenant hoặc phân quyền động. Servlet/service phải kiểm tra quyền trên từng resource và tránh IDOR.

**Lifecycles:** đổi Realm class hoặc global DataSource thường yêu cầu restart instance phù hợp. Thay đổi user DB có thể được phản ánh với login mới, nhưng quyền của phiên FORM hiện có có thể bị cache. Kiểm thử rollback và revoke session.

**File permissions:** giới hạn quyền đọc `server.xml`, `tomcat-users.xml`, credential store và log; chỉ tài khoản vận hành đáng tin mới được thay đổi. Không cho web application tự đọc GlobalNamingResources nếu không cần.

## 15. Lưu ý phiên bản Tomcat và Servlet/Jakarta

| Nhánh Tomcat | Servlet namespace | UserDatabaseRealm | JDBCRealm | DataSourceRealm |
|---|---|---|---|---|
| Tomcat 9 | `javax.servlet` | Có | Deprecated, dùng để bảo trì legacy | Có, hướng migration được khuyến nghị |
| Tomcat 10.0 | `jakarta.servlet` | Có | **Không có** | Có |
| Tomcat 10.1 | `jakarta.servlet` | Có | **Không có** | Có |
| Tomcat 11 | `jakarta.servlet` | Có | **Không có** | Có |

Đổi từ Tomcat 9 sang 10+ không chỉ là thay Realm class: WAR, framework và import `javax.servlet` thường phải được chuyển sang `jakarta.servlet`. Riêng type `javax.sql.DataSource` vẫn không đổi vì thuộc JDBC/JDK.

Các tên property, factory và tham số CredentialHandler cần kiểm tra trên tài liệu **đúng phiên bản Tomcat đang chạy**. Không sao chép `JDBCRealm` từ một bài hướng dẫn Tomcat 9 rồi áp dụng lên Tomcat 10.1/11.

## 16. Bài thực hành: từ UserDatabaseRealm sang DataSourceRealm

Thực hiện trong lab, không dùng tài khoản production:

1. Tạo một ứng dụng `catalog` với `/admin/whoami` và `security-constraint` yêu cầu role `catalog-admin`; cấu hình HTTPS tin cậy.
2. Khai báo `UserDatabase` global, `UserDatabaseRealm` và hai tài khoản lab có hash tương thích `CredentialHandler`.
3. Đăng nhập bằng tài khoản thiếu role (kiểm tra 403) và tài khoản có role (kiểm tra 200).
4. Thay đổi role của một tài khoản qua nguồn dữ liệu tương ứng, quan sát phiên đã đăng nhập so với lần login mới.
5. Chuẩn bị DB lab với bảng `users` và `user_roles`, mật khẩu hash và tài khoản `realm_reader` chỉ có quyền đọc.
6. Khai báo JNDI DataSource có pool, chọn `DataSourceRealm` đúng `dataSourceName` và ánh xạ cột.
7. Chạy các test 401/403/200, đồng thời test DB offline, pool timeout và login concurrency.
8. Ghi lại driver location, pool maxTotal, query latency, log lỗi (đã ẩn secret) và cách khôi phục.
9. Đọc cấu hình `JDBCRealm` legacy để làm bảng ánh xạ migration mà **không** chạy JDBCRealm trên Tomcat 10+.
10. Viết kết luận: nguồn danh tính nào dễ bảo trì, bottleneck ở đâu, chính sách thu hồi quyền và cách chọn Realm cho production.

## 17. Checklist triển khai

- [ ] Đã xác định Tomcat 9 hay 10/11; không dùng JDBCRealm trên Tomcat 10+.
- [ ] Realm nằm đúng Engine/Host/Context; không vô tình kế thừa Realm chứa tài khoản quản trị.
- [ ] `web.xml` xác định URL/method cần bảo vệ, role và auth-method phù hợp.
- [ ] Realm role names khớp security constraints; đã test 401/403/200.
- [ ] Với UserDatabaseRealm: GlobalNamingResources, `resourceName`, đường dẫn file, permissions và watch/reload behavior đúng.
- [ ] Với DataSourceRealm: JNDI scope, `localDataSource`, tên pool và driver đúng.
- [ ] JDBC connection TLS, credential injection và account chỉ có quyền SELECT.
- [ ] CredentialHandler xác minh đúng định dạng password hash; không lưu plain text.
- [ ] Có chống brute-force, rate limit và kế hoạch thu hồi session khi role/user thay đổi.
- [ ] Đã đo hiệu năng xác thực đồng thời, DB errors và pool exhaustion.
- [ ] Không log password, raw auth header, session cookie hoặc hash.
- [ ] Có tài liệu version, staging test, rollback và quy trình secret rotation.

## 18. Tổng kết

- `Realm` là cầu nối giữa cơ chế xác thực/phân quyền do Tomcat quản lý và nguồn user/role; security constraint ở `web.xml` mới quyết định tài nguyên nào cần bảo vệ.
- `UserDatabaseRealm` dùng JNDI UserDatabase, thường dựa trên XML `tomcat-users.xml`, phù hợp môi trường nhỏ hoặc tương đối tĩnh.
- `JDBCRealm` dùng một JDBC connection, đã deprecated ở Tomcat 9 và bị loại bỏ từ Tomcat 10; chỉ nên hiểu để bảo trì/migrate hệ thống cũ.
- `DataSourceRealm` dùng JNDI DataSource và pool, phù hợp hơn khi danh tính được lưu trong RDBMS.
- Cần chọn đúng `CredentialHandler`, bảo vệ secret, TLS, chống brute-force và phân quyền cấp resource ngoài role-based URL constraint.
- Cập nhật user/role trong nguồn dữ liệu không bảo đảm phiên đã xác thực bị thu hồi ngay; thiết kế rõ lifecycle/caching/reauthentication.

## Tài liệu tham khảo

- [Apache Tomcat 11 — Realm Component](https://tomcat.apache.org/tomcat-11.0-doc/config/realm.html)
- [Apache Tomcat 11 — Realm Configuration How-To](https://tomcat.apache.org/tomcat-11.0-doc/realm-howto.html)
- [Apache Tomcat 11 — CredentialHandler Component](https://tomcat.apache.org/tomcat-11.0-doc/config/credentialhandler.html)
- [Apache Tomcat 11 — JNDI Resources How-To](https://tomcat.apache.org/tomcat-11.0-doc/jndi-resources-howto.html)
- [Apache Tomcat 9 — Realm Component (JDBCRealm legacy)](https://tomcat.apache.org/tomcat-9.0-doc/config/realm.html)
- [Apache Tomcat 10.1 — Realm Configuration How-To](https://tomcat.apache.org/tomcat-10.1-doc/realm-howto.html)
- [Apache Tomcat 10.1 — Security Considerations](https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html)

Nắm được nguồn identity, Realm scope, CredentialHandler và cơ chế session/role caching giúp bạn nâng cấp Tomcat đúng phiên bản, tránh vô tình mất bảo vệ URL hoặc dùng một nguồn xác thực không còn được hỗ trợ, đồng thời chủ động chẩn đoán các sự cố authentication và authorization trong production.
