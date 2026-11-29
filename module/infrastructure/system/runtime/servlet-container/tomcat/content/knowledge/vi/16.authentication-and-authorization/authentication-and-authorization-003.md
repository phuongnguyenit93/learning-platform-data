# Realm và nguồn danh tính người dùng

Trong Apache Tomcat, một HTTP request có thể được phép truy cập tài nguyên công khai, hoặc phải chứng minh danh tính và quyền hạn trước khi vào Servlet/JSP. Thành phần kết nối **thông tin đăng nhập** với **người dùng và role** trong mô hình bảo mật do container quản lý được gọi là **Realm**. Realm cho phép Tomcat sử dụng nhiều nguồn danh tính khác nhau: file người dùng cục bộ, cơ sở dữ liệu quan hệ, LDAP/Active Directory hoặc hệ thống tích hợp qua Java Authentication and Authorization Service.

Hiểu đúng Realm đặc biệt quan trọng khi cấu hình `BASIC`, `FORM`, `CLIENT-CERT`, `SPNEGO`, khi bảo vệ Tomcat Manager/Host Manager, hay khi ứng dụng sử dụng `request.getUserPrincipal()` và `request.isUserInRole()`. Tuy nhiên, Realm **không tự biến mọi API thành API được bảo vệ**, không thay thế kiểm tra quyền trên từng đối tượng dữ liệu và không phải một identity provider hoàn chỉnh.

Bài học này giới thiệu kiến trúc, nguồn danh tính, phạm vi cấu hình, các ví dụ thực hành và lưu ý production của Tomcat 11.0.x. Những ví dụ dùng danh tính giả và secret placeholder; không chèn mật khẩu thật vào file cấu hình, lệnh shell hoặc tài liệu.

## 1. Phân biệt Authentication, Authorization và Realm

### 1.1. Authentication là xác thực danh tính

**Authentication (xác thực)** trả lời câu hỏi: *người gửi request là ai và đã chứng minh điều đó như thế nào?*

Ví dụ, một client gửi tên người dùng và password qua HTTP Basic Authentication; Tomcat kiểm tra cặp credential trong Realm. Nếu đúng, container tạo hoặc xác định một `Principal` đại diện cho người dùng.

Các cách xác thực có thể khác nhau:

- HTTP BASIC sử dụng credential đi cùng request theo chuẩn HTTP.
- FORM dùng trang đăng nhập và form do ứng dụng cung cấp.
- CLIENT-CERT dùng danh tính liên quan tới certificate của client trong TLS.
- SPNEGO dùng cơ chế xác thực dựa trên Kerberos/GSS.
- Ứng dụng tự tích hợp OIDC/OAuth2/JWT thường thực hiện xác thực ở framework hoặc gateway, **không tự động đi qua Realm chỉ vì Tomcat đang chạy**.

Bản thân Realm là phần cung cấp/kiểm tra danh tính và role theo giao diện Catalina; còn **Authenticator** của Tomcat điều phối cách client cung cấp bằng chứng xác thực.

### 1.2. Authorization là kiểm tra quyền

**Authorization (phân quyền)** trả lời: *người đã xác thực được phép làm gì?*

Ví dụ:

- `alice` có role `orders-reader`: được xem danh sách đơn hàng.
- `bob` có role `orders-admin`: được truy cập tính năng quản trị.
- Người dùng có role `orders-reader` vẫn không đương nhiên được xem đơn hàng của người dùng khác.

Tomcat có thể kiểm tra role qua `<security-constraint>` hoặc `request.isUserInRole()`. Đó là **phân quyền theo role**. Quyền sở hữu bản ghi, tenant, số tiền giao dịch và các điều kiện kinh doanh phải được ứng dụng kiểm tra riêng.

### 1.3. Realm không đồng nghĩa với nơi chứa user

Tomcat mô tả Realm như một *read-only facade* dùng để xác thực người dùng và xác định role từ nguồn dữ liệu bên dưới. Realm có thể truy vấn dữ liệu từ file XML, JNDI DataSource hoặc LDAP. Nó không nhất thiết trực tiếp lưu toàn bộ tài khoản trong bộ nhớ của nó và không phải hệ thống quản trị tài khoản.

Ví dụ:

| Khái niệm | Trách nhiệm |
|---|---|
| Client/Browser | Gửi request và bằng chứng đăng nhập |
| Authenticator | Áp dụng cơ chế BASIC, FORM, CLIENT-CERT, SPNEGO... |
| Realm | Kiểm tra credential hoặc danh tính và tìm role theo nguồn được cấu hình |
| Identity store | Lưu/tra cứu tài khoản và role, ví dụ LDAP hoặc database |
| Principal | Đại diện người dùng đã xác thực trong container |
| Security Constraint | Quy định URL/method/role được phép truy cập |
| Servlet/Business Service | Kiểm tra quyền truy cập dữ liệu hoặc thao tác nghiệp vụ cụ thể |

### 1.4. Luồng xác thực và phân quyền của một request

```mermaid
sequenceDiagram
    participant C as Browser / Client
    participant T as Tomcat Authenticator
    participant R as Catalina Realm
    participant I as Identity source
    participant A as Servlet / Business service

    C->>T: GET /orders/admin
    T->>T: Đọc security constraint / login-config
    alt Chưa xác thực
        T-->>C: Challenge BASIC hoặc chuyển tới FORM login
        C->>T: Gửi credential theo auth method
        T->>R: authenticate(...)
        R->>I: Tra user, credential, roles
        I-->>R: Kết quả từ identity store
        R-->>T: Principal + roles, hoặc thất bại
    end
    T->>T: Kiểm tra role theo constraint
    alt Không đủ quyền
        T-->>C: Từ chối truy cập
    else Có quyền container-level
        T->>A: Dispatch request + Principal
        A->>A: Kiểm tra quyền nghiệp vụ/object ownership
        A-->>C: Response nếu hợp lệ
    end
```

Sơ đồ giản lược việc xác thực. Hành vi HTTP status, redirect, session và cache identity tùy BASIC/FORM/CLIENT-CERT/SPNEGO cũng như phiên bản và thiết kế ứng dụng.

## 2. Realm ở đâu trong cây container của Tomcat?

### 2.1. Engine, Host và Context

Realm có thể gắn vào một trong ba lớp Catalina:

- **Engine:** làm nguồn xác thực mặc định cho các Host và ứng dụng bên dưới.
- **Host:** làm nguồn mặc định cho các Context của virtual host đó.
- **Context:** chỉ áp dụng cho một web application.

Realm đặt ở lớp con **ghi đè Realm được thừa kế** từ lớp cha cho phạm vi của nó. Một Engine/Host/Context chỉ chứa tối đa một Realm trực tiếp; những Realm như `CombinedRealm` hoặc `LockOutRealm` có thể chứa các Realm con.

```mermaid
flowchart TD
    E[Engine: Realm chung] --> H1[Host example.test]
    E --> H2[Host admin.example.test: Realm riêng]
    H1 --> C1[Context /orders: dùng Realm của Engine]
    H1 --> C2[Context /billing: Realm riêng]
    H2 --> C3[Context /manager: dùng Realm của Host]
```

Cách đặt Realm quyết định ứng dụng nào sử dụng cùng một nguồn username/password/role. Nó không tự tạo Single Sign-On hay chia sẻ `HttpSession` giữa các ứng dụng.

### 2.2. Ví dụ cú pháp trong `server.xml`

```xml
<Engine name="Catalina" defaultHost="localhost">
    <Realm className="org.apache.catalina.realm.LockOutRealm">
        <Realm className="org.apache.catalina.realm.UserDatabaseRealm"
               resourceName="UserDatabase" />
    </Realm>

    <Host name="localhost" appBase="webapps">
        <!-- Các Context không khai báo Realm riêng sẽ thừa kế. -->
    </Host>
</Engine>
```

Đây là ví dụ một phần của `server.xml`, giả định `UserDatabase` được khai báo trong `GlobalNamingResources`. Nó tương tự cách Tomcat mặc định sử dụng `LockOutRealm` bao ngoài `UserDatabaseRealm`, nhưng cấu hình thực tế có thể khác.

### 2.3. Realm riêng cho một ứng dụng

Ví dụ Context descriptor `$CATALINA_BASE/conf/Catalina/localhost/orders.xml`:

```xml
<Context>
    <Realm className="org.apache.catalina.realm.UserDatabaseRealm"
           resourceName="UserDatabase" />
</Context>
```

Khi có Realm riêng, `/orders` sử dụng cấu hình đó thay cho Realm kế thừa. Trong ví dụ, Realm riêng vẫn trỏ tới cùng một global UserDatabase, nhưng có thể chọn nguồn khác hoặc chính sách khác.

**Lưu ý:** đừng vô tình đặt hai Realm ngang hàng trực tiếp dưới cùng một Context/Host/Engine. Nếu cần kiểm tra nhiều nguồn theo thứ tự, dùng `CombinedRealm` hoặc `LockOutRealm` với các Realm lồng nhau.

### 2.4. Nếu không cấu hình Realm?

Theo Tomcat 11 Realm Configuration Reference, khi không có Realm trên Engine, Tomcat tạo `NullRealm` cho Engine. `NullRealm` không xác thực thành công username/password; không có nghĩa là mọi URL tự động bị chặn.

URL **không có security constraint** vẫn có thể public theo cấu hình ứng dụng. Đừng kỳ vọng việc bỏ Realm là một firewall bảo vệ tất cả endpoint. Mỗi ứng dụng cần xác định rõ URL nào đòi authentication/authorization.

## 3. Realm có những nguồn danh tính nào?

### 3.1. Bảng so sánh các Realm chuẩn

| Realm | Nguồn danh tính | Trường hợp sử dụng |
|---|---|---|
| `UserDatabaseRealm` | `UserDatabase` JNDI resource, thường backed bởi `conf/tomcat-users.xml` | Tomcat Manager, quy mô nhỏ hoặc danh tính tĩnh |
| `MemoryRealm` | File XML đọc vào bộ nhớ lúc khởi động | Demo/test, môi trường nhỏ; không khuyến nghị production |
| `DataSourceRealm` | Bảng user/role của database qua JNDI `DataSource` | Tài khoản ứng dụng lưu trong relational DB |
| `JNDIRealm` | LDAP/Active Directory qua JNDI directory API | Tài khoản tập trung của tổ chức |
| `JAASRealm` | JAAS LoginModule | Tích hợp legacy, cần kiểm tra phiên bản và kế hoạch migration |
| `CombinedRealm` | Nhiều Realm con | Hỗ trợ nhiều nguồn xác thực theo thứ tự |
| `LockOutRealm` | Nhiều Realm con và bộ nhớ theo dõi login thất bại | Bổ sung giới hạn đăng nhập thất bại |
| `NullRealm` | Không xác thực thành công | Giá trị mặc định khi không cấu hình Realm |
| `AuthenticatedUserRealm` | Tin danh tính đã được Authenticator phù hợp xác minh | Các trường hợp đặc thù CLIENT-CERT/SPNEGO; phải cấu hình rất cẩn thận |

Các Realm không giống nhau về cập nhật dữ liệu live, connection pooling, hiệu năng và cách cache principal. Chọn theo nơi tổ chức quản lý identity thực tế, không chọn chỉ vì tên lớp quen thuộc.

### 3.2. Khi nào Realm là lựa chọn phù hợp?

Realm thích hợp nếu ứng dụng sử dụng **container-managed security**, tức khai báo `<login-config>` và security constraints hoặc dùng các Servlet API của container với identity do Tomcat quản lý.

Nếu ứng dụng dùng framework tự quản lý đăng nhập, ví dụ Spring Security với OIDC hoặc JWT bearer, framework có thể kiểm tra danh tính/role độc lập với Tomcat Realm. Khi đó cần xác định rõ hệ thống nào tạo security context và liệu `getUserPrincipal()` có được tích hợp hay không.

Không cấu hình đồng thời hai cơ chế xác thực mâu thuẫn mà không xác định bên nào là nguồn sự thật.

## 4. UserDatabaseRealm và `tomcat-users.xml`

### 4.1. UserDatabaseRealm hoạt động như thế nào?

`UserDatabaseRealm` lấy tài khoản và role từ một `UserDatabase` resource. Trong cài đặt Tomcat phổ biến, resource được backed bởi `$CATALINA_BASE/conf/tomcat-users.xml`.

Ví dụ khai báo global resource trong `server.xml`:

```xml
<GlobalNamingResources>
    <Resource name="UserDatabase"
              auth="Container"
              type="org.apache.catalina.UserDatabase"
              description="User database for demonstration"
              factory="org.apache.catalina.users.MemoryUserDatabaseFactory"
              pathname="conf/tomcat-users.xml" />
</GlobalNamingResources>
```

Sau đó khai báo Realm (ví dụ dưới Engine):

```xml
<Realm className="org.apache.catalina.realm.UserDatabaseRealm"
       resourceName="UserDatabase" />
```

Tên `resourceName` phải trùng tên `UserDatabase` resource mà Realm cần tra cứu.

### 4.2. File `tomcat-users.xml` chứa những gì?

Ví dụ định dạng XML:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<tomcat-users>
    <role rolename="orders-reader"/>
    <role rolename="orders-admin"/>

    <user username="lab-reader"
          password="REPLACE_WITH_SUPPORTED_STORED_HASH"
          roles="orders-reader"/>

    <user username="lab-admin"
          password="REPLACE_WITH_SUPPORTED_STORED_HASH"
          roles="orders-reader,orders-admin"/>
</tomcat-users>
```

Đây là **template minh họa**, chưa thể dùng login cho tới khi tạo stored password phù hợp với `CredentialHandler` đang cấu hình. Không thay placeholder bằng một password dễ đoán, không dùng account demo trên production.

Không đồng nghĩa tài khoản có role `orders-admin` sẽ có quyền Tomcat Manager. Manager có role riêng như `manager-gui` và `manager-script`, cần cấp tách biệt và hạn chế kết nối quản trị.

### 4.3. Thay đổi file và thay đổi UserDatabase đang chạy

Một chi tiết thường bị nhầm:

- Khi UserDatabase đọc file lúc startup, việc **chỉnh tay file XML trên disk** không được tự động áp dụng như một hot reload danh tính.
- `UserDatabase` có thể được chỉnh sửa bằng API/JMX phù hợp; các thay đổi này được phản ánh trong resource đang chạy và có thể được lưu lại.
- Với `UserDatabaseRealm` mặc định, `Principal` có thể liên kết với dữ liệu UserDatabase để việc kiểm tra role phản ánh cập nhật trong resource; thuộc tính `useStaticPrincipal` thay đổi hành vi đó.

Những đặc tính này khác `MemoryRealm`. Vì vậy, khi thu hồi quyền hoặc đổi password, phải kiểm tra người dùng đã đăng nhập có cần logout, reauthentication hoặc invalidate session hay không.

### 4.4. Khi nào nên dùng?

Phù hợp cho:

- Account quản trị Tomcat số lượng nhỏ, được bảo vệ bằng network policy.
- Lab, demo và môi trường thử nghiệm.
- Hệ thống nhỏ với tài khoản thay đổi ít và không cần IAM tập trung.

Không nên dùng làm identity backend lớn cho hàng nghìn người dùng hoặc ứng dụng enterprise cần quản trị người dùng động, quy trình kiểm toán/chính sách mật khẩu tập trung và high availability.

## 5. MemoryRealm: dễ học nhưng hạn chế production

### 5.1. Cách cấu hình

`MemoryRealm` nạp người dùng và role từ file XML vào bộ nhớ lúc Tomcat khởi động. Ví dụ:

```xml
<Realm className="org.apache.catalina.realm.MemoryRealm"
       pathname="conf/tomcat-users.xml" />
```

Nếu không ghi `pathname`, Tomcat dùng file mặc định theo cấu hình lớp Realm. Khi file thay đổi trên disk, MemoryRealm **không tự đọc lại**; cần restart Tomcat để áp dụng.

### 5.2. Vì sao không nên dùng trong production?

- Dữ liệu tài khoản thường nằm trong file cấu hình, dễ lộ khi copy/backup.
- Thay đổi trực tiếp file không có hiệu lực tức thời.
- Không có workflow quản lý danh tính doanh nghiệp như approval, MFA, lifecycle nhân sự.
- Khó đồng bộ giữa nhiều Tomcat node; dễ xuất hiện khác biệt quyền giữa các instance.
- Nếu cấu hình CredentialHandler yếu hoặc không có, stored password có thể không được bảo vệ đúng cách.

Tài liệu bảo mật Apache Tomcat nêu MemoryRealm không dành cho production. Ngay cả với lab, nên đặt file ngoài public webroot, giới hạn quyền đọc và dùng password hash phù hợp.

## 6. DataSourceRealm: nguồn danh tính ở relational database

### 6.1. Mô hình bảng dữ liệu

`DataSourceRealm` xác thực người dùng và lấy role từ database thông qua JNDI DataSource. Cần ít nhất:

- Bảng user có username và stored credential.
- Bảng user-role lưu quan hệ username/role; mỗi user có thể có nhiều role.

Ví dụ schema đơn giản cho PostgreSQL:

```sql
CREATE TABLE auth_users (
    user_name VARCHAR(128) PRIMARY KEY,
    password_hash VARCHAR(512) NOT NULL
);

CREATE TABLE auth_user_roles (
    user_name VARCHAR(128) NOT NULL
        REFERENCES auth_users(user_name),
    role_name VARCHAR(128) NOT NULL,
    PRIMARY KEY (user_name, role_name)
);
```

Cột `password_hash` phải chứa giá trị được tạo theo thuật toán, salt, iterations và format mà `CredentialHandler` hiểu. Không lưu password rõ.

Trong hệ thống thật, user database còn có thể chứa trạng thái khóa, ngày hết hạn và metadata, nhưng `DataSourceRealm` chuẩn chỉ xác thực theo các trường được cấu hình; không được giả định nó tự hiểu mọi business policy từ những cột khác. Nếu cần logic riêng, cân nhắc tích hợp auth riêng hoặc custom Realm.

### 6.2. Ví dụ DataSource và Realm trong một Context

Đây là cấu hình XML minh họa của một Context dành riêng cho ứng dụng. Với Realm cục bộ, cần đặt `localDataSource="true"`:

```xml
<Context>
    <Resource
        name="jdbc/IdentityDB"
        auth="Container"
        type="javax.sql.DataSource"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/identity"
        username="identity_reader"
        password="${IDENTITY_DB_PASSWORD}"
        maxTotal="20" />

    <Realm className="org.apache.catalina.realm.DataSourceRealm"
           localDataSource="true"
           dataSourceName="jdbc/IdentityDB"
           userTable="auth_users"
           userNameCol="user_name"
           userCredCol="password_hash"
           userRoleTable="auth_user_roles"
           roleNameCol="role_name">
        <CredentialHandler
            className="org.apache.catalina.realm.SecretKeyCredentialHandler"
            algorithm="PBKDF2WithHmacSHA256"
            iterations="210000"
            saltLength="16"
            keyLength="256" />
    </Realm>
</Context>
```

Các giá trị là ví dụ có chủ đích, không phải profile được Apache khuyến nghị cho mọi máy. Hãy benchmark chi phí hash, tuân thủ chính sách bảo mật và kiểm tra các thuộc tính/thuật toán trên JDK/phiên bản Tomcat đang chạy. Credential từ database cần được tạo đúng định dạng `salt$iterationCount$encodedCredential` của handler đã cấu hình.

**Quan trọng về cấu hình:**

- `javax.sql.DataSource` thuộc Java SE nên vẫn là `javax.sql.DataSource` ở Tomcat 10/11; đừng đổi thành `jakarta.sql.DataSource`.
- `IDENTITY_DB_PASSWORD` là tên placeholder, không phải password. Nếu dùng environment variable, phải cấu hình property source phù hợp; Tomcat không mặc định thay thế mọi biến môi trường.
- JDBC driver cần nằm ở classpath có thể thấy bởi resource factory/DataSource; kiểm tra cách chia sẻ driver với Tomcat.
- Account `identity_reader` chỉ cần quyền SELECT vào bảng danh tính/role.
- Bảng user/role ở đây là **nguồn identity**, không phải database dùng cho nghiệp vụ đơn hàng.
- Ví dụ này giả định resource factory phù hợp với cú pháp pool `maxTotal` của cấu hình Tomcat đang sử dụng.

### 6.3. Global DataSource khác Local DataSource

Nếu Realm đặt ở Engine/Host và DataSource khai báo trong `GlobalNamingResources`, cấu hình Realm cần tra nguồn global (`localDataSource=false`, mặc định). Với Realm bên trong Context muốn dùng resource cục bộ của chính Context, đặt `localDataSource=true`.

Đừng sao chép `dataSourceName="jdbc/IdentityDB"` rồi đổi vị trí Realm từ Context lên Engine mà không thay cấu hình DataSource; Realm có thể không tìm thấy nguồn hoặc chọn nguồn không đúng.

### 6.4. Runtime behavior và cache

Theo tài liệu Tomcat:

- Khi cần xác thực ban đầu, Realm truy vấn database để tra người dùng/role.
- Cập nhật password/role trong database có thể ảnh hưởng lần xác thực tiếp theo.
- Nhưng thông tin `Principal` và roles đã được xác thực có thể được cache trong quá trình đăng nhập; người đã login bằng FORM có thể tiếp tục giữ vai trò cũ cho tới lúc tái xác thực/session hết hạn.

Vì vậy, chức năng “thu hồi quyền ngay lập tức” phải xử lý cả active session, không chỉ UPDATE trong bảng role.

### 6.5. Hiệu năng và lỗi dependency

Vì đăng nhập dùng database:

- Connection pool có thể cạn nếu nhiều login đồng thời.
- SQL lookup có thể chậm nếu thiếu index ở username/role.
- Database downtime ảnh hưởng xác thực người dùng mới.
- Timeout của connection pool, JDBC driver và query cần được cấu hình và quan sát.
- Thời gian tính password hash mạnh tiêu tốn CPU, cần capacity planning và bảo vệ chống brute force.

Không tăng pool/thời gian chờ vô hạn để che lỗi. Dùng metric, rate limit và cảnh báo authentication latency.

### 6.6. Lưu ý về JDBCRealm đời cũ

Một số bài viết cũ hướng dẫn `org.apache.catalina.realm.JDBCRealm` dùng một JDBC connection để truy vấn. Các tài liệu Tomcat hiện đại nhấn mạnh `DataSourceRealm` hỗ trợ pooling và xác thực đồng thời tốt hơn. Đừng lấy cấu hình JDBCRealm từ tutorial của nhánh Tomcat cũ áp nguyên vào Tomcat 11; kiểm tra lớp có còn được hỗ trợ ở version đích và ưu tiên DataSourceRealm.

## 7. JNDIRealm: LDAP và Active Directory

### 7.1. Hai nghĩa khác nhau của chữ JNDI

Trong Tomcat, dễ nhầm:

1. **JNDI DataSource:** resource JDBC được Tomcat/ứng dụng tìm qua JNDI, dùng trong `DataSourceRealm`.
2. **JNDIRealm:** Realm dùng JNDI **directory provider** để tìm tài khoản/role trong LDAP/Active Directory.

Hai cơ chế này đều dùng công nghệ JNDI của Java SE, nhưng nguồn dữ liệu và cách xác thực khác nhau.

### 7.2. Hai bước: tìm user rồi xác thực

LDAP tổ chức user/group theo các Directory Entry, DN và attribute. JNDIRealm có thể tìm user theo:

- `userPattern`: suy ra DN từ username, ví dụ `uid={0},ou=people,dc=example,dc=internal`.
- `userBase`, `userSearch`, `userSubtree`: tìm entry bằng filter khi DN không có pattern cố định.

Sau khi tìm user, JNDIRealm thường xác thực bằng **bind** tới LDAP với DN của người dùng và password đã cung cấp. Với bind mode, LDAP server kiểm tra password; Tomcat không cần đọc raw stored password của người dùng từ LDAP.

### 7.3. Ví dụ JNDIRealm với LDAPS

```xml
<Realm className="org.apache.catalina.realm.JNDIRealm"
       connectionURL="ldaps://directory.internal:636"
       connectionTimeout="5000"
       readTimeout="5000"
       userPattern="uid={0},ou=people,dc=example,dc=internal"
       roleBase="ou=groups,dc=example,dc=internal"
       roleSearch="(uniqueMember={0})"
       roleName="cn" />
```

Ví dụ giả định directory cho phép tra cứu group tương ứng và user có DN theo pattern cố định. `roleSearch` dùng `{0}` cho user DN theo cú pháp JNDIRealm; `roleName="cn"` đọc role từ attribute của group.

Với môi trường yêu cầu tài khoản tra cứu:

```xml
<Realm className="org.apache.catalina.realm.JNDIRealm"
       connectionURL="ldaps://directory.internal:636"
       connectionName="uid=tomcat-reader,ou=services,dc=example,dc=internal"
       connectionPassword="${LDAP_BIND_PASSWORD}"
       userBase="ou=people,dc=example,dc=internal"
       userSubtree="true"
       userSearch="(uid={0})"
       roleBase="ou=groups,dc=example,dc=internal"
       roleSearch="(uniqueMember={0})"
       roleName="cn"
       connectionTimeout="5000"
       readTimeout="5000" />
```

Chỉ dùng placeholder. Nếu cấp password từ secret manager/environment, phải bảo đảm Tomcat đọc đúng property source. Tài khoản bind chỉ cần quyền tìm kiếm những entry/attribute thiết yếu.

### 7.4. LDAP bind và password comparison

JNDIRealm có hai cách chính:

| Cách | Hoạt động | Lưu ý |
|---|---|---|
| **Bind mode** | Tomcat thử LDAP bind bằng DN/password user | Thường được ưu tiên; không cần quyền đọc password hash của user |
| **Comparison mode** | Realm đọc `userPassword` hoặc thuộc tính tương ứng rồi so sánh | Đòi quyền đọc hash/credential, có thể không được directory cho phép, phải xử lý thuật toán/format |

Không cấu hình `userPassword` chỉ vì có sẵn thuộc tính trong directory. Bind mode thường giảm phạm vi quyền của account tìm kiếm và đẩy việc kiểm tra password về directory server.

### 7.5. Role mapping từ LDAP group

LDAP group không tự biến thành Tomcat role có tên giống nhau trong mọi tổ chức. Cần khai báo logic mapping:

- `roleBase`: vị trí group entries.
- `roleSearch`: filter xác định group nào thuộc user.
- `roleName`: thuộc tính chứa tên role.
- `userRoleName`: nếu role nằm trực tiếp trên user entry.
- `roleNested`: xử lý role/group lồng nhau nếu directory và policy hỗ trợ.

Ví dụ `cn=orders-admin,ou=groups,...` có thể map thành role `orders-admin`, nhưng chỉ khi cấu hình Realm tìm được group, attribute và value đúng.

Một số directory dùng group DN thay vì role name đơn giản; khi đó application `isUserInRole("orders-admin")` sẽ không tự thành true trừ khi mapping trả đúng chuỗi role. Tên role, chữ hoa/chữ thường và cách biểu diễn group cần được chuẩn hóa/kiểm thử.

### 7.6. LDAP phải bảo vệ đường truyền và timeout

Các biện pháp production:

- Dùng `ldaps://` hoặc StartTLS (`useStartTls=true`) theo thiết kế được hỗ trợ; không truyền password qua kết nối LDAP plaintext.
- Kiểm tra CA, certificate chain và hostname của LDAP server.
- Không tắt kiểm tra TLS chỉ để kết nối thành công.
- Đặt `connectionTimeout`/`readTimeout` và giới hạn search phù hợp.
- Giới hạn bind account vào quyền đọc cần thiết, quản lý secret qua secret manager.
- Cân nhắc HA/failover, DNS và connection pool theo tài liệu phiên bản.
- Theo dõi latency, timeout, referral, lỗi group search và account lockout.
- Không ghi password người dùng hoặc bind account vào log.

Trên Tomcat 11, tài liệu Realm Configuration Reference có default connection/read timeout của JNDIRealm là 5.000 ms; khi chạy thực tế vẫn cần kiểm tra configuration và JVM network behavior.

### 7.7. Thay đổi LDAP role có phản ánh ngay không?

Khi người dùng mới xác thực, Realm lấy thông tin role hiện tại từ LDAP. Nhưng principal/role đã được cache trong phiên đăng nhập của người dùng có thể không tự đổi ngay sau khi admin sửa group membership.

Để bảo đảm thu hồi quyền, cần có chiến lược invalidate session, forced reauthentication hoặc kiểm tra chính sách theo request ở hệ thống cho phép. Không xem việc xóa user khỏi LDAP là đủ để mọi session đang mở mất quyền ngay tức khắc.

## 8. CredentialHandler và việc bảo vệ stored password

### 8.1. CredentialHandler làm gì?

`CredentialHandler` là thành phần lồng trong Realm, dùng để so sánh credential người dùng vừa nhập với stored credential trong nguồn danh tính. Một số handler có thể tạo stored credential khi thêm user/đổi password.

Ví dụ:

```xml
<Realm className="org.apache.catalina.realm.UserDatabaseRealm"
       resourceName="UserDatabase">
    <CredentialHandler
        className="org.apache.catalina.realm.SecretKeyCredentialHandler"
        algorithm="PBKDF2WithHmacSHA256"
        iterations="210000"
        saltLength="16"
        keyLength="256" />
</Realm>
```

Nếu không khai báo `CredentialHandler`, Tomcat dùng handler mặc định dựa trên `MessageDigestCredentialHandler`; khi không có thuật toán, stored password có thể được hiểu là plaintext. Vì vậy, nên cấu hình tường minh credential policy theo yêu cầu bảo mật.

### 8.2. Hash password khác mã hóa password

Password của người dùng nên lưu dưới dạng **one-way salted password hash** có chi phí tính toán phù hợp, thay vì mã hóa đối xứng có thể giải mã hoặc hash nhanh không có salt.

- Không lưu `alice:password123` dạng plaintext.
- Không dùng MD5/SHA-1 một vòng làm password storage mới.
- Dùng thuật toán password hashing/KDF được tổ chức phê duyệt; ví dụ Tomcat `SecretKeyCredentialHandler` hỗ trợ các thuật toán từ `SecretKeyFactory` của JDK như PBKDF2.
- Tạo salt ngẫu nhiên riêng cho mỗi credential.
- Chọn iterations/cost theo benchmark, threat model và phiên bản JDK; tăng dần theo chính sách.
- Phân biệt stored password hash với API key, password database và secret của ứng dụng.

`CredentialHandler` **không** có chức năng mã hóa password DataSource, LDAP bind password hoặc keystore password. Những secret cần sử dụng để kết nối dịch vụ phải được bảo vệ bằng secret store, quyền runtime và cơ chế rotation khác.

### 8.3. Format stored credential phải khớp handler

`SecretKeyCredentialHandler` của Tomcat sử dụng dạng lưu trữ giống:

```text
hexSalt$iterationCount$hexEncodedCredential
```

Cấu hình thuật toán, key length và giá trị stored credential phải tương thích. Nếu một nguồn đã có password hash bằng thuật toán khác, đổi XML handler mà không migrate stored credential sẽ khiến người dùng không đăng nhập được.

Không tự tạo hash bằng một đoạn code tùy ý rồi kỳ vọng Tomcat hiểu nếu chưa kiểm chứng format. Hãy dùng tooling do Tomcat cung cấp hoặc công cụ đã xác minh hợp đồng hash.

### 8.4. Công cụ `digest.sh` / `digest.bat`

Tomcat có tiện ích sinh stored credential ở `$CATALINA_HOME/bin/digest.sh` hoặc `digest.bat`. Các tham số liên quan có thể gồm:

- `-h`: lớp CredentialHandler.
- `-a`: thuật toán.
- `-i`: số iterations.
- `-s`: độ dài salt.
- `-k`: độ dài key.
- `-f`: đường dẫn file chứa credential cần xử lý.

Ví dụ **chỉ minh họa tham số** cho môi trường lab offline:

```bash
"$CATALINA_HOME/bin/digest.sh" \
  -h org.apache.catalina.realm.SecretKeyCredentialHandler \
  -a PBKDF2WithHmacSHA256 \
  -i 210000 -s 16 -k 256 \
  -f /secure-lab/input-passwords.txt
```

File `/secure-lab/input-passwords.txt` là nơi chứa credential gốc: phải có quyền đọc tối thiểu, nằm trên môi trường an toàn, không commit, không đưa vào log, xóa an toàn theo quy trình sau sử dụng. Tiện ích có thể in credential input cùng hash, nên **không ghi stdout vào CI log hoặc support ticket**.

Không đưa password thật vào command line vì có thể lộ qua process inspection hoặc history. Chỉ chạy khi đã hiểu chính xác output format và giới hạn thông tin mà công cụ in ra.

### 8.5. NestedCredentialHandler và migration password

Khi tổ chức đang chuyển stored password từ thuật toán cũ sang thuật toán mới, Tomcat có `NestedCredentialHandler` cho phép kiểm tra lần lượt qua nhiều handler. Điều này chỉ nên dùng như giai đoạn chuyển tiếp có kiểm soát, không phải lý do duy trì hash yếu vô thời hạn.

Để thực sự nâng cấp hash, ứng dụng/identity provider phải có cơ chế **rehash sau khi người dùng xác thực thành công** và cập nhật stored credential ở nguồn danh tính. Realm chỉ đọc user database thường không tự cập nhật hash. Đặt thời hạn loại bỏ handler cũ và kiểm tra log, metric và khả năng rollback.

### 8.6. HTTP DIGEST authentication khác password digest storage

HTTP DIGEST Authentication là **cơ chế trao đổi credential qua HTTP**, trong khi password digest/hash là **định dạng lưu mật khẩu**. Hai khái niệm không tương đương.

DIGEST có các yêu cầu lịch sử về format credential và thuật toán, có thể xung đột với lưu password theo PBKDF2 hiện đại. Không chọn DIGEST chỉ vì muốn “mật khẩu trên mạng an toàn hơn”. Với ứng dụng mới, dùng HTTPS và cơ chế hiện đại; đọc kỹ tài liệu Tomcat và chính sách bảo mật nếu phải duy trì DIGEST legacy.

## 9. CombinedRealm và LockOutRealm

### 9.1. CombinedRealm khi có nhiều nguồn danh tính

`CombinedRealm` thử xác thực với các Realm con **theo thứ tự khai báo**. Xác thực thành công ở bất kỳ Realm con nào là đủ.

Ví dụ có hai nguồn:

```xml
<Realm className="org.apache.catalina.realm.CombinedRealm">
    <Realm className="org.apache.catalina.realm.UserDatabaseRealm"
           resourceName="UserDatabase" />

    <Realm className="org.apache.catalina.realm.DataSourceRealm"
           dataSourceName="jdbc/IdentityDB"
           userTable="auth_users"
           userNameCol="user_name"
           userCredCol="password_hash"
           userRoleTable="auth_user_roles"
           roleNameCol="role_name">
        <CredentialHandler
            className="org.apache.catalina.realm.SecretKeyCredentialHandler"
            algorithm="PBKDF2WithHmacSHA256" />
    </Realm>
</Realm>
```

Ví dụ này giả định global JNDI DataSource tồn tại, tên resource đúng và stored credential tương thích với handler. Nếu database hash được tạo bằng thông số riêng, cần cấu hình/generate hash tương ứng.

**Rủi ro:** nếu username `alice` tồn tại trong hai nguồn với password/role khác nhau, thứ tự Realm có thể quyết định danh tính và role được trả về. Không thiết kế nhiều nguồn có username trùng nhau một cách vô ý; cần policy rõ về trùng tên, admin account và nguồn identity authoritative.

CombinedRealm không tự đảm bảo MFA, không tự tổng hợp toàn bộ role từ các nguồn và không phải load balancer cho authentication service. Thực chất nó là cấu hình xác thực theo chuỗi Realm con.

### 9.2. LockOutRealm cho login thất bại

`LockOutRealm` mở rộng CombinedRealm để ghi nhận số lần xác thực thất bại của username và áp dụng lockout theo thuộc tính cấu hình. Realm lưu cả username không tồn tại trong bộ đếm thất bại, với giới hạn để tránh cache tăng vô hạn.

Ví dụ:

```xml
<Realm className="org.apache.catalina.realm.LockOutRealm">
    <Realm className="org.apache.catalina.realm.DataSourceRealm"
           dataSourceName="jdbc/IdentityDB"
           userTable="auth_users"
           userNameCol="user_name"
           userCredCol="password_hash"
           userRoleTable="auth_user_roles"
           roleNameCol="role_name">
        <CredentialHandler
            className="org.apache.catalina.realm.SecretKeyCredentialHandler"
            algorithm="PBKDF2WithHmacSHA256" />
    </Realm>
</Realm>
```

Thời gian lockout, số lần thất bại và cache cần kiểm tra trong Realm Configuration Reference đúng phiên bản.

### 9.3. LockOutRealm không đủ chống credential stuffing

LockOutRealm chạy trong JVM và không đương nhiên đồng bộ bộ đếm giữa nhiều Tomcat node. Kẻ tấn công có thể phân tán request qua nhiều IP/instance. Ngược lại, kẻ xấu có thể cố ý nhập sai để khóa tài khoản nạn nhân (account lockout DoS).

Với hệ thống production, cần thêm:

- Rate limiting tại edge/gateway và theo danh tính/cấu hình rủi ro.
- MFA, đặc biệt cho tài khoản đặc quyền.
- Theo dõi brute force, password spraying và credential stuffing.
- Quy trình unlock an toàn, không làm lộ user enumeration.
- Mật khẩu đủ mạnh và cơ chế bảo vệ credential at rest.
- Chính sách khác nhau cho account người dùng cuối và account quản trị.

Không đặt tài khoản bootstrap/khôi phục trong một CombinedRealm fallback yếu rồi cho phép public internet thử password không giới hạn.

## 10. JAASRealm, NullRealm và AuthenticatedUserRealm

### 10.1. JAASRealm cho tích hợp legacy

`JAASRealm` dùng JAAS LoginModule và Principal của Java SE để tích hợp nguồn xác thực. Việc cấu hình đòi LoginModule, ứng dụng JAAS và cách ánh xạ user Principal/role Principal.

Tài liệu Tomcat 11.0.29 đã đánh dấu `JAASRealm` là **deprecated** và dự kiến loại bỏ ở Tomcat 12. Không chọn nó mặc định cho ứng dụng mới nếu một Realm chuẩn hoặc giải pháp identity hiện đại đáp ứng nhu cầu. Với ứng dụng legacy, cần có kế hoạch chuyển đổi trước khi nâng cấp major version.

### 10.2. NullRealm từ chối username/password

`NullRealm` không xác thực thành công username/password. Nó được dùng khi Engine không có Realm cấu hình.

Không hiểu nhầm “không có Realm thì không cần login”: nếu ứng dụng có security constraints, người dùng có thể không đăng nhập được. Ngược lại, endpoint không được bảo vệ vẫn có thể truy cập công khai. Cần kiểm tra cả security constraint và Realm configuration.

### 10.3. AuthenticatedUserRealm chỉ dùng với Authenticator phù hợp

`AuthenticatedUserRealm` được thiết kế cho Authenticator đã **tự xác minh danh tính**, chẳng hạn một số cấu hình `SSLAuthenticator` hoặc `SpnegoAuthenticator`. Realm đó có thể tạo Principal từ username mà không xác minh password thêm lần nữa.

Vì vậy **không được dùng nó với BASIC/FORM hoặc cơ chế chỉ chuyển username mà không chứng minh credential**. Đây là rủi ro xác thực nghiêm trọng: nếu Authenticator không thực sự xác minh người dùng, ai cũng có thể tự xưng một username hợp lệ.

## 11. Kết nối Realm với container-managed security trong WAR

### 11.1. Realm chỉ được sử dụng khi ứng dụng yêu cầu container authentication

Nếu WAR không khai báo security constraints/login config và không gọi API liên quan, việc đặt Realm trên Engine không tự động buộc mọi request đi qua login. Cần xác định tài nguyên nào được bảo vệ.

Ví dụ trong `WEB-INF/web.xml` (đoạn con của descriptor Servlet hợp lệ):

```xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Orders administration</web-resource-name>
        <url-pattern>/admin/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>orders-admin</role-name>
    </auth-constraint>
    <user-data-constraint>
        <transport-guarantee>CONFIDENTIAL</transport-guarantee>
    </user-data-constraint>
</security-constraint>

<login-config>
    <auth-method>BASIC</auth-method>
    <realm-name>Orders administration</realm-name>
</login-config>

<security-role>
    <role-name>orders-admin</role-name>
</security-role>
```

Đoạn trên không phải toàn bộ `web.xml`; nó cần được đặt dưới `<web-app>` đúng Servlet spec và version ứng dụng. Kiểm tra transport guarantee phù hợp nếu TLS kết thúc ở reverse proxy: request phía Tomcat cần được diễn giải đúng scheme/secure status theo cấu hình proxy.

### 11.2. BASIC, FORM, CLIENT-CERT, DIGEST, SPNEGO

| Phương thức | Cơ chế | Ghi chú |
|---|---|---|
| BASIC | Browser/client gửi HTTP Authorization header | Chỉ sử dụng qua HTTPS; phù hợp API/admin lab có kiểm soát |
| FORM | Container xử lý login qua trang form do ứng dụng cung cấp | Phù hợp ứng dụng web session-based truyền thống |
| CLIENT-CERT | Client certificate trong TLS được xác minh | Cần PKI và mapping identity, bảo vệ private key |
| DIGEST | HTTP Digest Authentication | Legacy, giới hạn thuật toán/credential; không ưu tiên thiết kế mới |
| SPNEGO | Kerberos/GSS/SPNEGO trong hệ thống phù hợp | Cần cấu hình identity/AD/Kerberos, clock và service principal |

Tên Realm trong `<realm-name>` của BASIC là tên vùng bảo vệ được hiển thị/trao đổi trong HTTP challenge, không phải tên class `JNDIRealm` hay `DataSourceRealm` và không quyết định tự động nguồn identity.

### 11.3. Ví dụ FORM Authentication

```xml
<login-config>
    <auth-method>FORM</auth-method>
    <realm-name>Orders site</realm-name>
    <form-login-config>
        <form-login-page>/login.jsp</form-login-page>
        <form-error-page>/login-error.jsp</form-error-page>
    </form-login-config>
</login-config>
```

Form login container-managed truyền thống dùng field `j_username` và `j_password`, gửi tới `j_security_check`:

```html
<form method="post" action="j_security_check">
    <label>User <input name="j_username" autocomplete="username"></label>
    <label>Password
        <input type="password" name="j_password"
               autocomplete="current-password">
    </label>
    <button type="submit">Sign in</button>
</form>
```

Đây là ví dụ mang tính nền tảng. Trong production cần bảo vệ CSRF/session fixation, login page qua HTTPS, cookie `Secure`/`HttpOnly`/`SameSite` theo chính sách, security headers, UX phù hợp, brute-force protection và session management.

Không hiểu nhầm password user được gửi qua HTTPS là được phép lưu plaintext trong tomcat-users.xml. Bảo vệ in transit và at rest là hai việc khác nhau.

### 11.4. Servlet nhận được gì sau khi xác thực?

Ví dụ Servlet dùng Jakarta Servlet API (Tomcat 10/11):

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.security.Principal;

@WebServlet("/whoami")
public class WhoAmIServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {

        Principal user = request.getUserPrincipal();

        if (user == null) {
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
            return;
        }

        boolean canRead = request.isUserInRole("orders-reader");
        boolean canAdmin = request.isUserInRole("orders-admin");

        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().println(
                "authenticated=" + (user != null)
                + ", canRead=" + canRead
                + ", canAdmin=" + canAdmin);
    }
}
```

Trong môi trường thực tế, endpoint chẩn đoán cần được bảo vệ hoặc không expose công khai. Đừng ghi đầy đủ username/email hoặc security attribute của user vào log không cần thiết.

Trên Tomcat 9, Servlet API import là `javax.servlet.*`; với Tomcat 10+/11 là `jakarta.servlet.*`. Các API Java SE như `java.security.Principal` và `javax.sql.DataSource` vẫn giữ tên package của Java.

### 11.5. `isUserInRole()` và quyền trên đối tượng

Ví dụ:

```java
if (!request.isUserInRole("orders-reader")) {
    response.sendError(HttpServletResponse.SC_FORBIDDEN);
    return;
}

// Vẫn cần kiểm tra đơn hàng thuộc tenant/user được phép.
Order order = orderService.findById(orderId);
if (order == null || !orderAccess.canRead(userId, order)) {
    response.sendError(HttpServletResponse.SC_NOT_FOUND);
    return;
}
```

Đây là ví dụ rút gọn; `orderAccess`, `userId` và `orderService` thuộc ứng dụng. Không dùng việc có role `orders-reader` làm bằng chứng người dùng có thể đọc **mọi** đơn hàng.

### 11.6. `security-role-ref` và alias role

Servlet có thể khai báo `<security-role-ref>` để ánh xạ một tên role nội bộ của Servlet sang role mà ứng dụng khai báo. Khi có role alias, `request.isUserInRole("name")` phải được giải thích theo mapping của Servlet.

Vì vậy, khi kiểm tra vì sao `isUserInRole("admin")` trả false dù Realm có role khác, hãy xem cả `<security-role>`, `<security-role-ref>` và role được Realm trả về.

## 12. Authentication caching, session và thu hồi quyền

### 12.1. Login thành công có thể tạo một principal đã cache

Khi xác thực thành công, Tomcat gắn identity/role cho request hoặc phiên đăng nhập theo Authenticator. Với FORM, thông tin này thường tồn tại cùng session. Với BASIC, cách xác thực/caching có đặc điểm khác vì client thường tiếp tục gửi header.

Không giả định mỗi lần request Tomcat đều gọi LDAP hoặc database để kiểm tra lại password và role. Tài liệu Realm Configuration How-To nêu rằng principal/role từ DataSourceRealm và JNDIRealm thường được giữ trong suốt thời gian người dùng đã đăng nhập.

### 12.2. Vì sao thay đổi role đôi khi không có tác dụng ngay?

Kịch bản:

1. User đăng nhập lúc 09:00, Realm trả `orders-admin`.
2. Lúc 09:10 admin xóa role `orders-admin` khỏi LDAP/database.
3. User tiếp tục dùng FORM session đã đăng nhập.
4. Ứng dụng có thể vẫn thấy role cũ cho tới khi user reauthenticate/session hết hạn, tùy Realm và kiểu principal.

Không dựa vào việc cập nhật bảng role để vô hiệu hóa ngay mọi session. Với tác vụ nhạy cảm, cân nhắc quyền được kiểm tra theo request ở service nghiệp vụ hoặc invalidate các session liên quan.

### 12.3. Logout và invalidate session

Servlet API cung cấp `request.logout()` để logout khỏi xác thực do container quản lý. Ứng dụng có thể cũng cần invalidate HttpSession nếu yêu cầu xóa state đã gắn với phiên:

```java
try {
    request.logout();
} finally {
    HttpSession session = request.getSession(false);
    if (session != null) {
        session.invalidate();
    }
}
```

Tùy auth method và trình duyệt, logout không nhất thiết xóa credential Basic đã được browser cache hoặc phiên đăng nhập của identity provider bên ngoài. Nếu dùng OIDC/SSO, cần thiết kế logout cục bộ và logout IdP riêng theo protocol.

### 12.4. SSO không tự sinh ra khi dùng cùng Realm

Hai web application dưới cùng Host có thể trỏ tới cùng một Realm nhưng vẫn có phiên đăng nhập độc lập. Tomcat có SingleSignOn Valve cho các trường hợp muốn chia sẻ trạng thái xác thực theo Host, nhưng phải được cấu hình riêng và đánh giá rủi ro.

Realm chung là **cùng nguồn danh tính**, không mặc nhiên là **cùng session**, **cùng cookie SSO** hoặc tự động logout đồng bộ.

### 12.5. Session replication không giải quyết mọi việc

Trong cluster, principal và session có thể được replicate/serialize theo cấu hình. Một số loại principal có hành vi dynamic vs static khác nhau khi serialize, ví dụ `UserDatabaseRealm` và `useStaticPrincipal`. Khi triển khai HA, kiểm tra:

- Loại principal có serialize được không.
- Role thay đổi ở nguồn có được phản ánh sau failover không.
- Session fixation/ID rotation và cookie security.
- Thời gian tồn tại session khi user bị khóa/disable.
- Liệu cluster node có cùng Realm configuration và trust store hay không.

## 13. Bảo vệ Tomcat Manager và tài khoản quản trị

### 13.1. Manager/Host Manager cũng dùng Realm và role

Ứng dụng quản trị Tomcat Manager có các role đặc thù, ví dụ:

- `manager-gui`: giao diện HTML của Manager.
- `manager-script`: Text API dùng cho automation.
- `manager-jmx`: JMX proxy của Manager.
- `manager-status`: quyền trạng thái theo cấu hình Manager.
- `admin-gui` và `admin-script`: Host Manager.

Các role này **không phải** role nghiệp vụ của ứng dụng `orders`. Không cấp chúng cho user cuối, và không gộp account automation với account sử dụng giao diện quản trị nếu không có yêu cầu rõ ràng.

### 13.2. Không tạo mật khẩu demo nguy hiểm

File `tomcat-users.xml` thường không cấp sẵn role Manager cho ai. Đừng thêm:

```xml
<!-- KHÔNG ĐƯỢC SỬ DỤNG CHO PRODUCTION -->
<user username="admin" password="admin" roles="manager-gui"/>
```

Ví dụ chỉ để nhận diện anti-pattern. Trong môi trường thật, dùng username riêng, stored password hash mạnh, role tối thiểu, MFA hoặc kiểm soát mạng bảo vệ truy cập, credential rotation và audit.

### 13.3. Phân tách vùng quản trị

- Không expose `/manager` và `/host-manager` ra Internet nếu không cần.
- Giới hạn bằng firewall, IP allowlist và truy cập qua mạng quản trị.
- Dùng HTTPS hoặc TLS có kiểm soát ở proxy.
- Không gửi password qua tham số URL hoặc log.
- Dùng service account riêng cho pipeline deploy, quyền đủ dùng.
- Không trao tài khoản `manager-script` cho ứng dụng nghiệp vụ.
- Kiểm tra default apps và vai trò sau mỗi lần nâng cấp Tomcat.

## 14. Realm và identity provider hiện đại

### 14.1. Realm có thay thế OAuth2/OIDC không?

Không. OIDC/OAuth2 giải quyết các vấn đề ở phạm vi identity provider, authorization server, token, consent, federation hoặc delegated access. Realm của Tomcat chủ yếu là giao diện cho container-managed authentication và role lookup.

Nếu ứng dụng sử dụng OIDC:

1. Browser được chuyển tới IdP.
2. IdP thực hiện xác thực (có thể có MFA).
3. Ứng dụng/framework xác minh token/authorization code theo protocol.
4. Framework tạo security context cho ứng dụng.
5. Business service kiểm tra scope, role và quyền đối tượng.

Các bước đó **không tự xảy ra** chỉ vì có `JNDIRealm` hay `UserDatabaseRealm`. Cần cấu hình framework/plugin hỗ trợ OIDC hoặc gateway identity đúng cách.

### 14.2. Tin header từ reverse proxy có an toàn không?

Một số hệ thống proxy xác thực upstream rồi chuyển username qua header `X-Authenticated-User`. Nếu backend công khai hoặc client có thể tự gửi header cùng tên, kẻ tấn công có thể giả mạo danh tính.

Nếu dùng cơ chế trusted-header authentication:

- Chỉ nhận kết nối từ proxy đáng tin.
- Proxy phải xóa/ghi đè mọi header danh tính do client gửi.
- Bảo vệ kênh proxy–Tomcat bằng network policy/mTLS nếu cần.
- Dùng Authenticator/framework đã được thiết kế cho mô hình này.
- Không tự động coi header là `Principal` có quyền admin.

### 14.3. Chọn nguồn sự thật cho danh tính

Một ứng dụng có thể đồng thời chứa:

- Tài khoản người dùng được quản lý trong IdP.
- Role/grant trong LDAP group.
- Quyền nghiệp vụ trong database ứng dụng.
- UserDatabase cho Tomcat Manager.

Cần quyết định rõ nguồn nào có quyền thay đổi gì. Ví dụ LDAP group có thể map thành role `orders-admin`, nhưng quyền phê duyệt giao dịch trên một tenant vẫn do database/service của ứng dụng xác định.

## 15. Hiệu năng và tính sẵn sàng của nguồn danh tính

### 15.1. Nút nghẽn ở giai đoạn login

Một request có thể chờ các thao tác:

```text
Client login
   │
   ▼
Tomcat Authenticator
   │
   ▼
Realm.authenticate()
   ├─ Lookup user trong database/LDAP
   ├─ Password validation/bind
   ├─ Query role/group
   └─ Tạo Principal
   │
   ▼
HTTP response hoặc FORM session
```

Latency login có thể tăng vì connection pool cạn, LDAP bind timeout, query group nhiều cấp, password hash CPU-intensive hoặc nhiều người dùng thử đăng nhập đồng thời.

### 15.2. Theo dõi những gì?

- Số lần đăng nhập thành công/thất bại theo khoảng thời gian.
- Authentication latency p50/p95/p99.
- LDAP connect/read time, referral và connection pool.
- Database pool usage, query latency và timeouts.
- Tỷ lệ lockout và unlock.
- Số lần role lookup lỗi hoặc không tìm thấy group.
- Số người dùng bị từ chối do role, phân biệt với password sai.
- Tác động của restart/redeploy tới xác thực.
- Metric theo Tomcat node trong cluster.

Không ghi username/password đầy đủ vào metric label nếu làm tăng cardinality hoặc rò rỉ dữ liệu. Có thể dùng category/realm name và correlation ID phù hợp.

### 15.3. Timeout và fail closed

Nếu LDAP/database identity source không phản hồi:

- Không chuyển sang một Realm mặc định yếu một cách im lặng.
- Không cho qua kiểm tra quyền chỉ vì lookup lỗi.
- Dùng timeout có giới hạn để thread không mắc vô hạn.
- Trả lỗi phù hợp ở tầng auth/application; không lộ chi tiết connection string cho client.
- Theo dõi incident và có kế hoạch khôi phục nguồn danh tính.

Nếu cần emergency account, phải có policy riêng, audit, quyền tối thiểu, credential bảo vệ và tiêu chí sử dụng, không để nó trở thành đường tắt công khai.

## 16. Chẩn đoán lỗi Realm

### 16.1. Phân biệt các triệu chứng

| Triệu chứng | Khả năng nguyên nhân | Cần kiểm tra |
|---|---|---|
| BASIC luôn trả 401 | Realm không tìm user, hash sai, auth method sai | `login-config`, realm scope, credential format |
| User đăng nhập được nhưng vào admin bị 403 | Principal không có role hoặc role mapping sai | `security-role`, roleName/LDAP group, `isUserInRole` |
| FORM quay vòng về login | Form action/field sai, session/cookie/proxy issue | `j_security_check`, `j_username`, HTTPS và session |
| Login hoạt động ở một node nhưng lỗi node khác | Config/data khác nhau, session routing | Realm config, LDAP/DB reachability, sticky session |
| Đổi password file nhưng login cũ vẫn được | MemoryRealm/UserDatabase không reload file trực tiếp | Restart/quy trình UserDatabase update, session cache |
| Đã xóa role nhưng user vẫn là admin | Principal/role cache trong phiên đăng nhập | Force logout, invalidate session, policy per-request |
| LDAP tìm được user nhưng không có role | Search base/filter hoặc schema khác dự kiến | `roleBase`, `roleSearch`, `roleName`, `roleNested` |
| DBRealm báo không tìm thấy DataSource | Global/local lookup mismatch hoặc JNDI resource chưa tạo | `dataSourceName`, `localDataSource`, Resource |
| Login chậm khi tải cao | Pool, LDAP timeout, password hash CPU hoặc lockout | Timing, thread dump, pool metrics |
| Manager báo 403 | Account thiếu role `manager-*` hoặc IP restriction | Manager roles, RemoteAddrValve, auth config |
| Startup báo lỗi Realm class | Cấu hình nhầm class/vị trí, phiên bản không hỗ trợ | `className`, dependency, `server.xml` |
| Bật AuthenticatedUserRealm và BASIC login bất thường | Realm không phù hợp với Authenticator | Bỏ cấu hình nguy hiểm; dùng Realm có credential validation |

### 16.2. Kiểm tra cấu hình theo thứ tự

1. Xác định đúng `CATALINA_BASE` và Tomcat version thực tế.
2. Xác định Engine/Host/Context đang xử lý URL.
3. Kiểm tra Realm được gắn ở lớp nào và có bị ghi đè không.
4. Kiểm tra `web.xml`/annotation có bảo vệ URL, method và role yêu cầu không.
5. Xác định Authenticator BASIC/FORM/CERT/SPNEGO và phương thức trao credential.
6. Kiểm tra identity store: user tồn tại, trạng thái account, credential format.
7. Kiểm tra role mapping và `isUserInRole` trên request hợp lệ.
8. Kiểm tra session/principal cache và liệu user đã reauthenticate chưa.
9. Kiểm tra network/TLS/timeout tới database hoặc LDAP.
10. Kiểm tra log theo Context/Host/Engine và metric của nguồn identity.

Đừng bật debug log chứa password hay đưa secret vào ticket chỉ để xử lý Realm.

### 16.3. Test bằng account giả

Tạo hai account trong lab:

| Account | Roles | Kỳ vọng |
|---|---|---|
| `lab-reader` | `orders-reader` | Đọc tài nguyên dành cho reader, bị chặn admin |
| `lab-admin` | `orders-reader,orders-admin` | Truy cập admin sau đăng nhập hợp lệ |
| Anonymous | Không xác thực | Bị challenge/redirect với tài nguyên được bảo vệ |

Tránh dùng account production khi thử cấu hình lockout vì nhiều lần login sai có thể khóa tài khoản thật.

### 16.4. `curl` kiểm thử BASIC trên staging

Ví dụ URL nội bộ:

```bash
# Không truyền mật khẩu thật trực tiếp trong URL/command.
curl --fail-with-body --user lab-reader \
  --verbose "https://staging.example.test/orders/admin/health"
```

`curl --user lab-reader` có thể nhắc nhập password từ terminal theo cách tool hỗ trợ; không ghi password vào history. Cần dùng TLS được xác minh, không dùng `-k` để bỏ qua certificate validation trên production.

Có thể thử endpoint dành cho reader và endpoint admin, quan sát khác biệt về 401/403/200. Khi debug qua proxy, kiểm tra nó có giữ/chuyển tiếp Authorization header đúng như thiết kế và không vô tình bỏ qua security constraint ở backend.

### 16.5. Diễn giải mã HTTP

- **401 Unauthorized:** thường nghĩa client chưa cung cấp hoặc credential chưa được chấp nhận theo auth method (nhất là BASIC).
- **403 Forbidden:** đã vào cơ chế kiểm tra quyền nhưng không thỏa yêu cầu (role, constraint hoặc policy).
- **302 Redirect:** có thể xuất hiện với FORM login khi container đưa user tới trang đăng nhập.
- **500/503 hoặc lỗi khác:** có thể xuất hiện khi identity store, XML configuration hoặc ứng dụng gặp lỗi; không phải mọi lỗi LDAP/DB đều được chuyển thành một status duy nhất.

Không kết luận “password sai” chỉ từ status 401 nếu hệ thống đang dùng nhiều tầng proxy/SSO. Cần xem log, Authenticator, Realm và nguồn identity.

## 17. Thực hành: xây dựng Realm cho ứng dụng `orders`

### 17.1. Mục tiêu bài lab

Ứng dụng có ba endpoint:

- `/orders/public`: ai cũng có thể gọi.
- `/orders/reports`: chỉ role `orders-reader`.
- `/orders/admin`: chỉ role `orders-admin`.

Trong lab đầu tiên dùng UserDatabaseRealm và password hash; sau đó thay bằng DataSourceRealm hoặc JNDIRealm để hiểu sự khác biệt về nguồn danh tính.

### 17.2. Bước 1 — Chọn phạm vi Realm

Nếu `orders` là ứng dụng độc lập, dùng Realm ở Context. Nếu muốn nhiều ứng dụng dùng cùng identity store, cân nhắc Host hoặc Engine.

Ghi rõ lý do, bởi một cấu hình Engine quá rộng có thể khiến ứng dụng không chủ đích cùng sử dụng một nguồn tài khoản quản trị.

### 17.3. Bước 2 — Tạo account và role lab

Tạo UserDatabase với `lab-reader`, `lab-admin` và hai role. Tạo stored credential bằng CredentialHandler được cấu hình tường minh trong môi trường an toàn. Giữ file ngoài webroot, ACL hạn chế, không commit mật khẩu/hash nhạy cảm vào repository công khai.

### 17.4. Bước 3 — Bảo vệ URL

Trong `web.xml`, tạo security constraints cho `/reports/*` và `/admin/*`; dùng `BASIC` chỉ trên staging qua HTTPS hoặc FORM nếu lab muốn quan sát session behavior.

Bảo đảm role name trong descriptor **khớp chính xác** role mà Realm trả về.

### 17.5. Bước 4 — Test positive và negative

1. Anonymous gọi `/public`: thành công.
2. Anonymous gọi `/admin`: nhận challenge/redirect.
3. Reader dùng credential đúng vào `/reports`: thành công.
4. Reader dùng credential đúng vào `/admin`: bị từ chối.
5. Admin vào `/admin`: thành công.
6. User nhập password sai: không đăng nhập được.
7. User có role `orders-reader` nhưng cố đọc đơn hàng khác: business service vẫn từ chối.

### 17.6. Bước 5 — Thay UserDatabase bằng DataSourceRealm

Tạo hai bảng user/role, load stored credential có format đúng với CredentialHandler và một tài khoản DB chỉ có quyền SELECT.

Tạo local JNDI DataSource và cấu hình `localDataSource=true` trong Context. Kiểm tra:

- Login hoạt động khi database sẵn sàng.
- Không dùng pool nghiệp vụ làm tài khoản database quản trị.
- Password/role đổi trong DB được nhận ở lần login mới.
- Session cũ có thể phải logout/re-auth mới phản ánh role.
- DB chậm/down không cho login “pass-through”.

### 17.7. Bước 6 — Thay DataSource bằng JNDIRealm

Dùng LDAP staging, thiết lập `userPattern` hoặc `userSearch`, `roleSearch`, TLS và timeout. Test:

- User tồn tại/không tồn tại.
- Password đúng/sai.
- Group trực tiếp/group lồng nhau nếu được hỗ trợ.
- Bind account thiếu quyền tra role.
- LDAP timeout hoặc kết nối lỗi.
- Group membership thay đổi trong khi user đang có session.

### 17.8. Bước 7 — Ghi nhận kết quả

Ghi log kiểm thử **không có password** với các trường:

```text
timestamp | realm_type | auth_method | endpoint | expected_status |
actual_status | principal_present | has_required_role | remarks
```

Khi có lỗi, xác định xảy ra ở authentication, role mapping, session caching hay object-level authorization. Không sửa đồng thời nhiều tầng nếu chưa biết nguyên nhân.

## 18. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Không khai báo security constraint rồi kỳ vọng Realm chặn mọi URL | API vẫn public | Cấu hình security constraint/filter/framework |
| Nghĩ username có role trong LDAP tự thành `isUserInRole=true` | Mapping sai, luôn 403 | Cấu hình `roleSearch`/`roleName` và test |
| Dùng MemoryRealm cho user doanh nghiệp | Tài khoản khó cập nhật, thiếu HA | Chuyển sang LDAP/DB/IdP |
| Edit `tomcat-users.xml` và đợi MemoryRealm tự reload | Không có thay đổi | Restart/quy trình update đúng |
| Đặt password plaintext trong XML | Lộ credential qua file/backup | CredentialHandler và secret management |
| Dùng `CredentialHandler` cho JDBC password | Hash không dùng để đăng nhập DB | Secret manager cho DataSource password |
| Dùng MD5 một vòng cho password mới | Dễ bị brute force offline | Password hashing/KDF phù hợp |
| Không có HTTPS cho BASIC/FORM | Credential dễ bị lộ qua mạng | TLS end-to-end/chặng phù hợp |
| Cho DBRealm dùng account có quyền DDL/ADMIN | Tăng tác động khi credential lộ | Account chỉ SELECT cần thiết |
| Đặt JNDIRealm `ldap://` plaintext | Password qua LDAP không an toàn | LDAPS/StartTLS và xác minh chứng thư |
| Tự xem Group DN là role string | Role mismatch | Map tên role rõ ràng |
| Bỏ qua principal/session cache khi thu hồi quyền | Quyền cũ còn trong session | Forced reauth/invalidate hoặc policy per-request |
| CombinedRealm có username trùng giữa nguồn | Xác thực hoặc role ngoài ý muốn | Tách namespace/authority, kiểm thử thứ tự |
| Chỉ dùng LockOutRealm chống brute force | Không chặn đủ nhiều node, dễ bị lockout DoS | Rate limit, MFA và monitoring |
| Dùng AuthenticatedUserRealm với BASIC | Có thể tin username chưa được xác minh | Chỉ dùng với Authenticator đã xác thực |
| Nghĩ Realm = OIDC/JWT verifier | Token không tự được kiểm tra | Dùng security framework/IdP integration |
| Cấp role `manager-script` cho user thường | Có thể deploy/undeploy ứng dụng | Least privilege và network isolation |
| Cho role `orders-reader` đọc mọi order | Insecure Direct Object Reference | Kiểm tra quyền trên đúng object |
| Không test login sau khi nâng cấp Tomcat | Realm class/attribute/handler thay đổi | Đọc migration guide và test staging |

## 19. Checklist triển khai Realm an toàn

### Thiết kế danh tính

- [ ] Đã xác định ứng dụng dùng container-managed security hay framework auth riêng.
- [ ] Nguồn danh tính authoritative được mô tả rõ.
- [ ] Realm nằm đúng Engine/Host/Context, không ghi đè nhầm.
- [ ] Username, Principal, group và role mapping được chuẩn hóa.
- [ ] Có chính sách tạo, khóa, thu hồi, đổi password và xóa user.
- [ ] Có thiết kế session invalidation/reauth khi quyền thay đổi.

### Cấu hình

- [ ] `<login-config>` dùng đúng BASIC/FORM/CLIENT-CERT/SPNEGO theo yêu cầu.
- [ ] `<security-constraint>` bảo vệ đúng URL/method, không chỉ trang HTML.
- [ ] Role trong `web.xml` khớp giá trị Realm trả về.
- [ ] CredentialHandler tương thích stored credential hiện tại.
- [ ] Password người dùng không lưu plaintext/hashing yếu.
- [ ] DataSource chỉ dùng account read-only vào auth tables.
- [ ] LDAP dùng LDAPS/StartTLS và certificate validation.
- [ ] Secret không nằm trong command line, image hay log.
- [ ] CombinedRealm/LockOutRealm được kiểm thử thứ tự và policy.

### Vận hành production

- [ ] Manager/Host Manager chỉ truy cập từ mạng quản trị.
- [ ] Account `manager-gui` và `manager-script` được cấp tách biệt theo policy.
- [ ] Có rate limit, lockout monitoring và MFA nếu hệ thống yêu cầu.
- [ ] Có timeout cho LDAP/DB, pool capacity phù hợp.
- [ ] Có audit login và quyền admin mà không log password.
- [ ] Có high availability cho identity backend theo SLO.
- [ ] Staging đã kiểm thử failover, đổi role, đổi password, session và logout.
- [ ] Các endpoint kiểm tra quyền đối với từng đối tượng nghiệp vụ.
- [ ] Đã đọc Realm/CredentialHandler docs của đúng Tomcat/JDK version.

## 20. Những điểm cần nhớ

- **Realm** nối Tomcat container-managed security với nguồn danh tính và role; **Authenticator** định nghĩa cơ chế lấy credential từ client.
- **Authentication** chứng minh danh tính, **authorization** quyết định người đó được thực hiện hành động nào.
- Realm có thể đặt ở Engine, Host hoặc Context; lớp con ghi đè cấu hình Realm kế thừa.
- `UserDatabaseRealm` dùng UserDatabase resource, thường backed bởi `tomcat-users.xml`; `MemoryRealm` đơn giản nhưng không thích hợp production.
- `DataSourceRealm` truy vấn account/role trong database qua JNDI DataSource; phân biệt global và local resource bằng `localDataSource`.
- `JNDIRealm` tra user/group qua LDAP; ưu tiên bind authentication, TLS và quyền tìm kiếm tối thiểu.
- `CredentialHandler` kiểm tra stored password hash; nó không mã hóa password DataSource, LDAP bind account hoặc keystore.
- `CombinedRealm` thử nhiều Realm theo thứ tự; `LockOutRealm` bổ sung giới hạn đăng nhập thất bại, nhưng không thay thế MFA/rate limiting.
- `JAASRealm` đã deprecated trong Tomcat 11.0.29 và dự kiến bỏ ở Tomcat 12; tránh chọn cho hệ thống mới.
- `AuthenticatedUserRealm` chỉ phù hợp khi Authenticator đã kiểm tra danh tính; dùng sai có thể gây bypass authentication.
- Realm không tự bảo vệ URL: vẫn cần `security-constraint`, role mapping và kiểm tra quyền nghiệp vụ cho từng object.
- Đổi password/role ở identity store không bảo đảm principal đã login được cập nhật ngay; phải quản lý cache/session/re-authentication.
- Dùng cùng Realm không đồng nghĩa cùng SSO session; OIDC/JWT và identity federation cần cơ chế tích hợp riêng.
- Hạn chế quyền Manager, quản lý secret, giám sát login và kiểm thử toàn bộ tình huống thành công/thất bại.

## Tài liệu tham chiếu

Nội dung dựa trên các nguồn chính thức của **Apache Tomcat 11.0.29 (09/11/2026)** và Jakarta Servlet; đối chiếu ngày **28/11/2026**. Khi vận hành Tomcat 9/10 hoặc bản patch khác, đối chiếu tài liệu đúng nhánh vì class, thuộc tính và thuật toán có thể thay đổi.

- [Apache Tomcat 11 — Realm Configuration How-To](https://tomcat.apache.org/tomcat-11.0-doc/realm-howto.html)
- [Apache Tomcat 11 — Realm Component Reference](https://tomcat.apache.org/tomcat-11.0-doc/config/realm.html)
- [Apache Tomcat 11 — CredentialHandler Component](https://tomcat.apache.org/tomcat-11.0-doc/config/credentialhandler.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat 11 — UserDatabase Resource](https://tomcat.apache.org/tomcat-11.0-doc/config/globalresources.html)
- [Apache Tomcat 11 — JNDI DataSource How-To](https://tomcat.apache.org/tomcat-11.0-doc/jndi-datasource-examples-howto.html)
- [Apache Tomcat 11 — Manager Application How-To](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html)
- [Apache Tomcat 11 — SSL/TLS Configuration How-To](https://tomcat.apache.org/tomcat-11.0-doc/ssl-howto.html)
- [Jakarta Servlet 6.1 Specification](https://jakarta.ee/specifications/servlet/6.1/)
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
