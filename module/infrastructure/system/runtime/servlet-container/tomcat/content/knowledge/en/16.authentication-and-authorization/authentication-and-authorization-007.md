# JNDIRealm và tích hợp hệ thống danh tính

## 1. Mục tiêu bài học

Apache Tomcat có thể dùng tài khoản và nhóm trong hệ thống danh tính doanh nghiệp để xác thực người dùng ứng dụng Java web. Thay vì quản lý mật khẩu riêng trong từng WAR, Tomcat có thể kết nối LDAP directory hoặc Microsoft Active Directory (AD), xác minh thông tin đăng nhập và biến tư cách thành viên nhóm thành các role cho cơ chế phân quyền do container quản lý.

Bài học tập trung vào JNDIRealm, một triển khai của giao diện org.apache.catalina.Realm trong Tomcat. Đây là thành phần tích hợp LDAP qua Java Naming and Directory Interface (JNDI), không phải cơ chế đăng nhập một lần (SSO) hoàn chỉnh và cũng không đồng nghĩa với một JNDI DataSource.

Sau bài học, người học có thể:

- Phân biệt Realm, Authenticator, Principal, role và security constraint của Servlet.
- Mô tả luồng Tomcat xác thực tên người dùng/mật khẩu qua LDAP bind và truy vấn nhóm.
- Đọc và xây dựng cấu hình JNDIRealm cho OpenLDAP hoặc AD với userPattern hay userSearch.
- Ánh xạ nhóm LDAP sang role và dùng request.isUserInRole, getUserPrincipal hoặc web.xml để kiểm tra quyền.
- Chọn phạm vi Realm ở Engine, Host hay Context và xử lý trường hợp nhiều ứng dụng dùng chung directory.
- Bảo vệ kết nối Tomcat–LDAP bằng LDAPS/StartTLS, truststore, service account và quản lý secret.
- Nhận biết giới hạn của JNDIRealm đối với SSO, OIDC, SAML, MFA và thu hồi quyền tức thời.
- Chẩn đoán sai DN, bind thất bại, search filter không khớp, role rỗng, chứng chỉ TLS lỗi và LDAP timeout.
- Thiết kế rollout, khả dụng cao, kiểm thử và giám sát trong môi trường production.

Các ví dụ minh họa dùng Tomcat 10.1, Java 17 và Jakarta Servlet API 6.0. Không sử dụng password thật, DN doanh nghiệp thật hoặc thông tin cá nhân thật trong tài liệu. Các tên miền example.internal là giả định.

## 2. Năm khái niệm cần tách biệt

| Khái niệm | Nhiệm vụ | Ví dụ |
|---|---|---|
| Authenticator | Xử lý cơ chế login ở HTTP/Servlet, lấy credential từ client và gọi Realm | BASIC, FORM, CLIENT-CERT |
| Realm | Xác thực danh tính và cung cấp tập role để Tomcat quyết định quyền | JNDIRealm, DataSourceRealm |
| JNDI | API Java để truy cập dịch vụ đặt tên/thư mục và tài nguyên | LDAP directory qua JNDI provider |
| Directory / IdP | Nguồn quản lý người dùng, nhóm, credential và chính sách tài khoản | OpenLDAP, Microsoft AD |
| Security constraint | Quy tắc bảo vệ URL/HTTP method trong web.xml | Chỉ APP_ADMIN được vào /admin/* |

JNDIRealm là một cách triển khai Realm; nó không tự cung cấp trang đăng nhập, không tự thiết lập HTTPS cho client và không tự xác định mọi rule phân quyền của ứng dụng. Authenticator cùng security constraint và các API Servlet là phần còn lại của cơ chế bảo mật do container quản lý.

Một sự nhầm lẫn phổ biến là dùng từ JNDIRealm như thể đó là JNDI resource tên java:comp/env. JNDIRealm dùng JNDI API kết nối LDAP. Trong khi đó, các tài nguyên JNDI kiểu jdbc/MyDataSource thường được Tomcat công bố cho ứng dụng thông qua Context/GlobalNamingResources. Hai cơ chế có tên giống nhau nhưng mục đích, cách nạp và mô hình phân quyền khác nhau.

## 3. Luồng xác thực và phân quyền

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant T as Tomcat Authenticator
    participant R as JNDIRealm
    participant L as LDAP / AD
    participant A as Servlet / JSP
    B->>T: GET /portal/admin
    T-->>B: Yêu cầu đăng nhập (BASIC hoặc FORM)
    B->>T: Username + password qua HTTPS
    T->>R: authenticate(username, password)
    R->>L: Tìm DN user (nếu dùng userSearch)
    L-->>R: DN / thuộc tính user
    R->>L: Bind bằng DN user và password
    L-->>R: Thành công hoặc thất bại
    opt Bind thành công
        R->>L: Tìm nhóm / vai trò
        L-->>R: Các role tương ứng
    end
    R-->>T: Principal và tập role, hoặc lỗi xác thực
    T->>T: Đối chiếu security constraint
    alt Đủ role
        T->>A: Chuyển request đã xác thực
        A-->>B: HTTP 200
    else Không đủ role
        T-->>B: HTTP 403
    end
~~~

Trong mô hình container-managed security:

1. Request đến tài nguyên được bảo vệ bởi security-constraint.
2. Authenticator lấy credential theo login-config và gọi Realm.
3. JNDIRealm định vị user entry; có thể tạo DN từ userPattern hoặc tìm bằng userSearch.
4. Theo chế độ mặc định, JNDIRealm kiểm tra credential bằng LDAP bind với DN của người dùng và password vừa nhập.
5. Nếu bind thành công, JNDIRealm truy xuất role từ group entry hoặc từ thuộc tính của user.
6. Tomcat tạo/nhận biết Principal và kiểm tra role trên request.
7. Servlet truy cập được request.getUserPrincipal() và request.isUserInRole(...), nếu request đã được container xác thực.

LDAP bind và group search là hai bước logic độc lập. Một người dùng có thể xác thực thành công nhưng nhận HTTP 403 vì JNDIRealm không tìm thấy nhóm mà security-constraint yêu cầu.

### 3.1. Authentication khác authorization

- Authentication: người dùng là ai, credential có hợp lệ không?
- Authorization: Principal đã xác thực có được phép thực hiện hành động/đọc tài nguyên cụ thể không?

Ví dụ đăng nhập thành công bằng tài khoản alice nhưng chỉ có role APP_VIEWER; nếu URL /admin/* yêu cầu APP_ADMIN, Tomcat phải từ chối quyền dù password đúng.

Không coi mọi tài khoản trong AD là quản trị viên ứng dụng. Cần quy tắc nhóm-to-role rõ ràng, mặc định từ chối (deny by default) và kiểm tra quyền ở nghiệp vụ đối với tài nguyên nhạy cảm.

## 4. Mô hình dữ liệu LDAP cơ bản

LDAP tổ chức bản ghi thành cây Directory Information Tree. Mỗi entry có distinguished name (DN), các objectClass và thuộc tính khác.

Ví dụ OpenLDAP giả định:

~~~text
dc=example,dc=internal
├── ou=people
│   ├── uid=alice
│   └── uid=bob
└── ou=groups
    ├── cn=APP_VIEWER
    └── cn=APP_ADMIN
~~~

Một user entry:

~~~ldif
dn: uid=alice,ou=people,dc=example,dc=internal
objectClass: inetOrgPerson
uid: alice
cn: Alice Example
sn: Example
mail: alice@example.internal
~~~

Một group entry:

~~~ldif
dn: cn=APP_ADMIN,ou=groups,dc=example,dc=internal
objectClass: groupOfUniqueNames
cn: APP_ADMIN
uniqueMember: uid=alice,ou=people,dc=example,dc=internal
~~~

Giải thích:

- uid là tên đăng nhập trong ví dụ.
- DN xác định vị trí duy nhất của entry trong directory.
- cn trên group chứa tên role mà Tomcat có thể lấy.
- uniqueMember trên group chứa DN của các user thuộc nhóm.
- LDAP directory có nhiều schema khác nhau: AD thường dùng sAMAccountName, userPrincipalName, member hoặc memberOf; OpenLDAP có thể dùng uid, uniqueMember hoặc memberUid.

Không sao chép nguyên userSearch/roleSearch của một directory sang directory khác trước khi xem schema và dữ liệu thực tế. Một filter đúng cú pháp nhưng sai thuộc tính có thể trả tập rỗng, gây lỗi phân quyền khó nhận biết.

### 4.1. Phân biệt LDAP DN và tên đăng nhập

Tên nhập trong form có thể là alice hoặc alice@example.internal. DN thực có thể là uid=alice,ou=people,dc=example,dc=internal. Cả hai không nhất thiết giống nhau.

- userPattern thích hợp khi DN được xây dựng theo quy tắc cố định từ username.
- userSearch thích hợp khi username không nằm trực tiếp trong DN, khi user ở nhiều OU hoặc khi ứng dụng cho đăng nhập bằng email/UPN.

Không dùng username làm LDAP DN nếu hệ thống directory không có cấu trúc đó; chọn search filter dựa trên một thuộc tính có thể định danh duy nhất user.

## 5. JNDIRealm ở đâu trong cấu hình Tomcat?

Realm là thành phần của Catalina container. Trong cấu hình Tomcat, có thể đặt Realm dưới Engine, Host hoặc Context:

| Vị trí | Phạm vi | Khi nên dùng |
|---|---|---|
| Engine | Mặc định cho các Host và Context con, trừ nơi bị override | Chính sách danh tính chung cho cả instance |
| Host | Mặc định cho các Context trong virtual Host đó, trừ nơi bị override | Các ứng dụng cùng hostname/tenant dùng directory chung |
| Context | Chỉ web application tương ứng | Ứng dụng có base DN, nhóm và chính sách riêng |

Ví dụ Realm cấp Host trong CATALINA_BASE/conf/server.xml:

~~~xml
<Engine name="Catalina" defaultHost="localhost">
    <Host name="localhost" appBase="webapps">
        <Realm className="org.apache.catalina.realm.JNDIRealm"
               connectionURL="ldaps://ldap.example.internal:636"
               userPattern="uid={0},ou=people,dc=example,dc=internal"
               roleBase="ou=groups,dc=example,dc=internal"
               roleName="cn"
               roleSearch="(uniqueMember={0})"
               roleSubtree="true" />
    </Host>
</Engine>
~~~

Đây là đoạn minh họa nhúng trong cấu trúc server.xml, không phải toàn bộ server.xml thay thế cấu hình đang chạy. Với service account/directory không cho anonymous search, cần bổ sung các thiết lập bind tìm kiếm thích hợp. LDAPS yêu cầu JVM tin cậy certificate chain của directory server và kiểm tra hostname thành công.

Nếu muốn gắn Realm riêng cho một ứng dụng, một Context descriptor ngoài WAR có thể đặt tại:

~~~text
CATALINA_BASE/conf/Catalina/localhost/portal.xml
~~~

Nội dung:

~~~xml
<Context>
    <Realm className="org.apache.catalina.realm.JNDIRealm"
           connectionURL="ldaps://ldap.example.internal:636"
           userPattern="uid={0},ou=people,dc=example,dc=internal"
           roleBase="ou=groups,dc=example,dc=internal"
           roleName="cn"
           roleSearch="(uniqueMember={0})" />
</Context>
~~~

Tên descriptor portal.xml tương ứng với Context /portal theo cơ chế tự triển khai thông thường. Realm đặt ở Context ghi đè Realm được thừa kế từ Host/Engine cho web application đó.

### 5.1. Một container có tối đa một Realm trực tiếp

Mỗi Engine, Host hoặc Context chỉ chứa một Realm trực tiếp. Có thể dùng CombinedRealm hoặc LockOutRealm để bọc nhiều Realm con khi thực sự cần. Không chèn hai Realm độc lập cùng cấp rồi giả định Tomcat sẽ tự chọn theo username.

Nếu JNDIRealm được đặt ở Engine cho toàn bộ instance, một thay đổi về bind account hoặc LDAP server có thể ảnh hưởng đồng thời nhiều WAR. Chọn phạm vi nhỏ nhất phù hợp yêu cầu, kiểm tra cả các ứng dụng quản trị được bảo vệ bởi Realm thừa kế.

## 6. Hai cách tìm user: userPattern và userSearch

### 6.1. Cách 1: DN có thể suy ra bằng userPattern

Nếu mọi user có DN cùng mẫu:

~~~text
uid=alice,ou=people,dc=example,dc=internal
uid=bob,ou=people,dc=example,dc=internal
~~~

thì cấu hình:

~~~xml
<Realm className="org.apache.catalina.realm.JNDIRealm"
       connectionURL="ldaps://ldap.example.internal:636"
       userPattern="uid={0},ou=people,dc=example,dc=internal"
       roleBase="ou=groups,dc=example,dc=internal"
       roleSearch="(uniqueMember={0})"
       roleName="cn" />
~~~

Khi người dùng nhập alice, JNDIRealm thay {0} trong userPattern để tạo DN tương ứng. Nếu directory cho phép bind theo DN đó, Realm có thể xác thực mà không cần tìm kiếm user trước.

Hạn chế: nếu người dùng nằm trong nhiều OU khác nhau hoặc DN không chứa username ổn định, mẫu này không còn phù hợp.

### 6.2. Cách 2: tìm entry theo userSearch

Với cấu trúc user phức tạp hoặc hỗ trợ đăng nhập bằng email:

~~~xml
<Realm className="org.apache.catalina.realm.JNDIRealm"
       connectionURL="ldaps://ldap.example.internal:636"
       userBase="ou=people,dc=example,dc=internal"
       userSearch="(mail={0})"
       userSubtree="true"
       roleBase="ou=groups,dc=example,dc=internal"
       roleSearch="(uniqueMember={0})"
       roleSubtree="true"
       roleName="cn" />
~~~

Giải thích:

| Thuộc tính | Vai trò |
|---|---|
| userBase | DN làm gốc tìm user |
| userSearch | LDAP filter, {0} là username do client cung cấp |
| userSubtree | true để tìm trong toàn bộ cây con thay vì chỉ một cấp |
| userPattern | Mẫu DN trực tiếp, thường chọn thay cho userSearch |
| connectionName | DN hoặc tên tài khoản dùng để bind phục vụ search |
| connectionPassword | Secret của tài khoản search/bind, nếu directory yêu cầu |

Nếu dùng userSearch, cần bảo đảm kết quả tìm kiếm xác định được user entry duy nhất. Search filter quá rộng không chỉ làm chậm LDAP mà còn tạo nguy cơ chọn nhầm người dùng hoặc làm logic login khó dự đoán.

### 6.3. LDAP filter và XML escaping

Ví dụ filter kết hợp objectClass và uid:

~~~xml
userSearch="(&amp;(objectClass=person)(uid={0}))"
~~~

Dấu & trong LDAP filter phải được mã hóa thành &amp; khi đặt trong XML attribute. Nếu không, server.xml có thể không parse được và Tomcat có thể từ chối khởi động.

Không tạo LDAP filter tùy ý bằng cách nối chuỗi request bên trong ứng dụng. Dùng các placeholder và cơ chế tìm kiếm của Realm, xác minh cách phiên bản Tomcat xử lý escaping, đồng thời kiểm tra input username theo chính sách tài khoản. Với custom LDAP integration, dùng bộ escape filter value theo RFC 4515.

## 7. Xác thực bằng LDAP bind và so sánh mật khẩu

JNDIRealm có hai cơ chế chính:

### 7.1. Bind mode: lựa chọn ưu tiên

Nếu không cấu hình userPassword, JNDIRealm mặc định xác thực người dùng bằng cách bind tới LDAP với DN user và password đã nhập. LDAP server kiểm tra credential và trả thành công/thất bại.

~~~mermaid
flowchart TD
    A[Username + password] --> B[Định vị DN user]
    B --> C[LDAP bind bằng user DN và password]
    C --> D{Bind thành công?}
    D -->|Không| E[Từ chối xác thực]
    D -->|Có| F[Tìm group và roles]
    F --> G[Principal + role set]
~~~

Trong bind mode, Tomcat không cần đọc hash mật khẩu từ LDAP directory. Directory có thể giữ password dưới dạng hash hoặc dùng cơ chế lưu nội bộ; JNDIRealm chỉ nhận kết quả bind. Đây thường là mô hình an toàn và tương thích hơn việc cấp quyền đọc userPassword cho một service account.

Lưu ý password vẫn đi từ browser đến Tomcat qua cơ chế đăng nhập HTTP và từ Tomcat đến LDAP qua kết nối directory. Cả hai đoạn truyền phải được bảo vệ bằng TLS; LDAPS/StartTLS không thay thế HTTPS phía browser.

### 7.2. Comparison mode: chỉ khi có lý do cụ thể

Nếu cấu hình userPassword, JNDIRealm lấy một thuộc tính password từ user entry và so sánh credential ở phía Realm. Cách này có các bất lợi:

- LDAP service account phải có quyền đọc thuộc tính password, điều nhiều directory không cho phép.
- Ứng dụng/Realm phải hiểu định dạng hash và thuật toán tương ứng.
- Tăng bề mặt tiếp xúc với dữ liệu mật khẩu.

Không đặt userPassword trong cấu hình bind thông thường. Không chuyển sang comparison mode chỉ để “khắc phục invalid credentials” mà chưa kiểm tra DN, password, quyền search và chính sách LDAP.

## 8. Lấy role từ LDAP groups

Tomcat authorization dùng tên role dạng chuỗi. JNDIRealm có thể chuyển thông tin nhóm ở directory thành những role này.

Giả sử:

~~~ldif
dn: cn=APP_ADMIN,ou=groups,dc=example,dc=internal
objectClass: groupOfUniqueNames
cn: APP_ADMIN
uniqueMember: uid=alice,ou=people,dc=example,dc=internal
~~~

Cấu hình:

~~~xml
roleBase="ou=groups,dc=example,dc=internal"
roleSearch="(uniqueMember={0})"
roleName="cn"
roleSubtree="true"
~~~

Ở đây:

- roleBase là điểm bắt đầu tìm group.
- roleSearch tìm group chứa thành viên đang xác thực.
- {0} trong roleSearch là DN của user.
- roleName chỉ thuộc tính được đọc làm tên role, ví dụ APP_ADMIN.
- roleSubtree quyết định tìm trên toàn bộ cây con hay chỉ một cấp.

Nếu user thuộc hai nhóm APP_VIEWER và APP_ADMIN, Tomcat có thể gán cả hai tên role cho Principal sau khi truy vấn.

### 8.1. Các placeholder trong roleSearch

| Placeholder | Giá trị được thay |
|---|---|
| {0} | Distinguished name (DN) của user |
| {1} | Tên đăng nhập của user |
| {2} | Giá trị thuộc tính user do userRoleAttribute chỉ định |

Ví dụ directory theo RFC 2307 dùng posixGroup với memberUid chứa username, không chứa DN:

~~~xml
<Realm className="org.apache.catalina.realm.JNDIRealm"
       connectionURL="ldaps://ldap.example.internal:636"
       userBase="ou=people,dc=example,dc=internal"
       userSearch="(uid={0})"
       userSubtree="true"
       roleBase="ou=groups,dc=example,dc=internal"
       roleSearch="(memberUid={1})"
       roleName="cn"
       roleSubtree="true" />
~~~

Nếu directory dùng một thuộc tính khác để tìm membership, userRoleAttribute cho phép lấy giá trị thuộc tính đó làm {2}. Khi cấu hình roleNested=true, cách thay placeholder cho các vòng tìm nhóm lồng nhau khác với tìm group trực tiếp; cần đối chiếu schema thực tế và tài liệu của đúng bản Tomcat.

### 8.2. Role trực tiếp trên user entry

Một số directory lưu vai trò ở một thuộc tính đa giá trị trong user entry. Có thể dùng userRoleName để lấy role mà không cần role search hoặc kết hợp với role search.

Ví dụ:

~~~xml
userRoleName="applicationRoles"
~~~

Khi đó user entry phải thực sự có applicationRoles với các giá trị phù hợp, chẳng hạn APP_VIEWER. Đừng mặc định memberOf trong Active Directory luôn chứa đúng tên role dạng cn mà ứng dụng yêu cầu; giá trị memberOf thường là DN của group và cần xem xét cách ánh xạ trước khi dùng.

### 8.3. Nested groups

Nếu nhóm APP_ADMIN là thành viên của nhóm APP_OPERATORS, user có thể được hưởng vai trò gián tiếp theo chính sách tổ chức. JNDIRealm hỗ trợ roleNested=true để tìm các group lồng nhau theo logic recursive search.

~~~xml
roleNested="true"
~~~

Đổi lại, nested search có thể tạo thêm nhiều truy vấn, tăng thời gian login và rủi ro truy vấn vòng/độ sâu lớn nếu directory tổ chức phức tạp. Hãy:

1. Xác định group schema thực tế và chiều sâu cần hỗ trợ.
2. Đo số lượng truy vấn và độ trễ khi người dùng thuộc nhiều nhóm.
3. Kiểm tra kết quả role khi nhóm thay đổi hoặc được lồng nhiều cấp.
4. Đặt timeout phù hợp và theo dõi tải LDAP.

Không bật nested group cho toàn bộ hệ thống nếu nghiệp vụ chỉ cần group trực tiếp.

## 9. Kết hợp JNDIRealm với security-constraint và BASIC authentication

Chỉ khai báo Realm chưa đủ để bảo vệ URL. Web application cần dùng container-managed security trong WEB-INF/web.xml hoặc API tương đương. Ví dụ với ứng dụng portal.war và role APP_ADMIN:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee
                             https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <security-constraint>
        <web-resource-collection>
            <web-resource-name>Admin endpoints</web-resource-name>
            <url-pattern>/admin/*</url-pattern>
        </web-resource-collection>
        <auth-constraint>
            <role-name>APP_ADMIN</role-name>
        </auth-constraint>
        <user-data-constraint>
            <transport-guarantee>CONFIDENTIAL</transport-guarantee>
        </user-data-constraint>
    </security-constraint>

    <login-config>
        <auth-method>BASIC</auth-method>
        <realm-name>Corporate Directory</realm-name>
    </login-config>

    <security-role>
        <role-name>APP_ADMIN</role-name>
    </security-role>
</web-app>
~~~

Khi client truy cập /portal/admin/report:

- Chưa có credential phù hợp: Tomcat có thể trả 401 với WWW-Authenticate: Basic realm="Corporate Directory".
- Có username/password hợp lệ nhưng user không mang role APP_ADMIN: Tomcat trả 403.
- Credential hợp lệ và user có role APP_ADMIN: request được chuyển đến Servlet/JSP tương ứng.

HTTP Basic chỉ mã hóa username:password bằng Base64, không mã hóa bí mật. Vì vậy BASIC authentication bắt buộc phải được bảo vệ bằng HTTPS từ browser đến điểm kết thúc TLS.

transport-guarantee CONFIDENTIAL mô tả yêu cầu transport security của Servlet. Khi Tomcat đứng sau reverse proxy TLS, phải cấu hình chính xác forwarded scheme, cổng redirect và bảo đảm không cho phép client Internet vào thẳng backend HTTP. Không coi đoạn XML này là đủ để tự bảo vệ toàn bộ đường mạng.

### 9.1. Phân biệt realm-name trong BASIC và JNDIRealm

realm-name trong login-config là nhãn vùng xác thực trình bày cho client HTTP Basic; nó không phải địa chỉ LDAP, tên LDAP Realm class hay DN của service account. JNDIRealm được cấu hình ở Tomcat Context/Host/Engine, còn login-config ở WAR quy định cách lấy credential từ client.

Không điền hostname LDAP vào realm-name với hy vọng Tomcat tự kết nối LDAP. Thiếu JNDIRealm hoặc Realm phù hợp ở Catalina thì BASIC vẫn được kích hoạt nhưng dữ liệu xác thực có thể không xuất phát từ directory mong muốn.

### 9.2. Dùng Principal và role trong Servlet

Sau khi request được container xác thực, ứng dụng có thể đọc:

~~~java
package com.example.portal;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.security.Principal;

@WebServlet("/admin/whoami")
public class WhoAmIServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {
        Principal principal = request.getUserPrincipal();

        response.setContentType("application/json;charset=UTF-8");
        response.setHeader("Cache-Control", "no-store");
        response.getWriter().write(
                "{\"authenticated\":" + (principal != null)
                + ",\"isAdmin\":" + request.isUserInRole("APP_ADMIN")
                + "}");
    }
}
~~~

Đây là ví dụ học tập chỉ hiển thị cờ boolean và được bảo vệ bằng web.xml ở trên; không phản chiếu username hoặc DN chưa được escape vào JSON bằng nối chuỗi. Trong ứng dụng thực, dùng JSON serializer để tránh lỗi encoding/escaping. Không công bố role nội bộ hoặc thông tin tổ chức cho người dùng không được phép.

request.isUserInRole trả kết quả dựa trên Principal/roles đã được Realm và các quy tắc role reference của Servlet gán. Nếu kết quả false trong khi account chắc chắn nằm trong AD group, kiểm tra tên role thực tế mà JNDIRealm trả về chứ không chỉ kiểm tra password login.

### 9.3. Kiểm soát theo method và theo nghiệp vụ

Security constraint có thể bảo vệ một URL pattern hoặc nhóm HTTP method. Tuy nhiên, kiểm tra role ở cấp URL không giải quyết hết vấn đề quyền theo đối tượng:

- Người dùng APP_VIEWER có thể được xem danh sách đơn hàng nhưng chỉ xem đơn hàng thuộc tenant của mình.
- APP_ADMIN ở một phòng ban không nhất thiết được sửa dữ liệu của phòng ban khác.
- Một endpoint có thể yêu cầu phân quyền theo owner, trạng thái workflow hoặc phạm vi dữ liệu.

Vì vậy, ngoài role của Tomcat, service layer phải kiểm tra quyền theo tài nguyên và ngữ cảnh nghiệp vụ. Không biến một LDAP group quá rộng thành quyền quản trị mọi chức năng.

## 10. FORM authentication với JNDIRealm

Với ứng dụng web cần trang đăng nhập thay vì hộp thoại Basic của browser, có thể dùng FORM authentication do container quản lý.

Ví dụ web.xml:

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Internal portal</web-resource-name>
        <url-pattern>/internal/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>APP_EMPLOYEE</role-name>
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
    <role-name>APP_EMPLOYEE</role-name>
</security-role>
~~~

Trang login.jsp có form theo quy ước Servlet:

~~~jsp
<%@ page contentType="text/html;charset=UTF-8" pageEncoding="UTF-8" %>
<!doctype html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <title>Đăng nhập cổng nội bộ</title>
</head>
<body>
    <form method="post" action="j_security_check">
        <label for="username">Tài khoản</label>
        <input id="username" name="j_username" autocomplete="username" required>

        <label for="password">Mật khẩu</label>
        <input id="password" name="j_password" type="password"
               autocomplete="current-password" required>

        <button type="submit">Đăng nhập</button>
    </form>
</body>
</html>
~~~

Các tên j_username, j_password và action j_security_check thuộc quy ước FORM authentication của Servlet. Không tự viết Servlet nhận POST /j_security_check nếu mục tiêu là dùng Authenticator chuẩn của container. Đường dẫn form cần được sinh theo context path và vị trí thực tế của trang đăng nhập để tránh gửi nhầm sang Context khác.

Khi người dùng truy cập tài nguyên bảo vệ, Tomcat có thể lưu request ban đầu, chuyển người dùng đến login page, xác thực bằng Realm và tiếp tục xử lý request sau login. Phải kiểm tra session cookie, HTTPS, timeout và chống session fixation. Việc đăng nhập bằng LDAP không tự làm toàn bộ form miễn nhiễm CSRF hay XSS.

### 10.1. Chọn BASIC hay FORM

| Khía cạnh | BASIC | FORM |
|---|---|---|
| Giao diện | Trình duyệt/client hiển thị HTTP Basic challenge | Trang đăng nhập thuộc ứng dụng |
| Credential | Authorization header mỗi lần cần thiết | Form j_security_check; container quản lý trạng thái xác thực |
| Trải nghiệm logout | Có thể khó xóa credential browser cache | Có thể tích hợp session logout theo ứng dụng |
| Yêu cầu HTTPS | Bắt buộc trong thực tế | Bắt buộc trong thực tế |
| Tích hợp JNDIRealm | Có | Có |

Chọn phương thức dựa trên loại client và UX. Dù chọn phương thức nào, Realm vẫn quyết định xác thực/roles, và role checks của Servlet vẫn có hiệu lực.

## 11. Tích hợp Microsoft Active Directory

AD là LDAP-compatible directory nhưng cách đặt user/group và tên đăng nhập có thể khác OpenLDAP. Hai trường hợp thường gặp:

- Người dùng đăng nhập bằng sAMAccountName, ví dụ alice.
- Người dùng đăng nhập bằng userPrincipalName (UPN), ví dụ alice@corp.example.internal.

Ví dụ cấu hình định vị user theo sAMAccountName, group theo member:

~~~xml
<Realm className="org.apache.catalina.realm.JNDIRealm"
       connectionURL="ldaps://ad.corp.example.internal:636"
       connectionName="CN=svc-tomcat,OU=Service Accounts,DC=corp,DC=example,DC=internal"
       connectionPassword="REPLACE_WITH_SECRET_AT_DEPLOYMENT"
       userBase="DC=corp,DC=example,DC=internal"
       userSearch="(sAMAccountName={0})"
       userSubtree="true"
       roleBase="OU=App Groups,DC=corp,DC=example,DC=internal"
       roleSearch="(member={0})"
       roleName="cn"
       roleSubtree="true"
       connectionTimeout="5000"
       readTimeout="5000" />
~~~

Đây là cấu hình minh họa cấu trúc; REPLACE_WITH_SECRET_AT_DEPLOYMENT không phải mật khẩu có thể sử dụng. Trong production, cấp secret theo cơ chế cấu hình được quản lý, hạn chế quyền đọc file/biến chứa credential và tránh đưa password vào source control.

Cần xác minh:

1. DN service account đúng và được phép bind.
2. Tài khoản được phép tìm người dùng ở userBase và đọc các thuộc tính cần thiết.
3. roleBase thực sự chứa group của ứng dụng.
4. Thuộc tính member của group chứa DN user, không phải một format khác.
5. Tên role cn trả về chính xác như APP_ADMIN, APP_EMPLOYEE ở web.xml.
6. Có cần nested group không.
7. LDAPS certificate chain tin cậy và hostname trùng certificate.

Nếu AD groups nằm ngoài OU=App Groups, roleBase quá hẹp sẽ không tìm thấy nhóm. Không mở toàn bộ directory không giới hạn chỉ để khắc phục lỗi này; tìm OU phù hợp hoặc xây group dành riêng cho ứng dụng.

### 11.1. AD memberOf và nested groups

Thuộc tính memberOf trên user thường chứa DN của group, không phải tên role đã chuẩn hóa. Nó có thể không phản ánh đầy đủ mọi cách tổ chức nested group hoặc primary group theo cách một ứng dụng mong đợi.

JNDIRealm roleSearch với member={0} và roleNested=true có thể tìm nhóm trực tiếp rồi nhóm cha theo thuật toán của Realm. Tuy nhiên cần thử trên AD thực tế, kiểm tra hiệu năng, quyền service account và những khác biệt của schema; không giả định một thuộc tính memberOf là đủ cho mọi trường hợp.

### 11.2. Chuyển group directory thành role ứng dụng

Nếu group AD có tên CN=CN-IT-Operators,OU=Groups,..., không bắt buộc tên đó phù hợp trực tiếp với role trong ứng dụng.

Có hai hướng phổ biến:

- Đặt các group dành cho ứng dụng với cn chuẩn như APP_ADMIN, APP_SUPPORT; JNDIRealm có thể đọc cn thành role.
- Nếu cần biến đổi phức tạp từ nhiều group thành quyền nghiệp vụ, dùng một lớp mapping/authorization có chủ đích ở ứng dụng hoặc một giải pháp IAM/IdP thích hợp.

Đừng cho rằng JNDIRealm mặc định có một ngôn ngữ rule để ánh xạ mọi tên nhóm AD thành role tùy ý. Nó chủ yếu lấy tên role từ các thuộc tính của directory theo cấu hình Realm.

## 12. Kết nối LDAP phải được bảo mật

Có hai đoạn TLS độc lập cần quan tâm:

~~~mermaid
flowchart LR
    U[User browser] -->|HTTPS| P[Reverse proxy / Tomcat]
    P -->|HTTPS hoặc HTTP tin cậy| T[Tomcat web application]
    T -->|LDAPS hoặc LDAP + StartTLS| L[LDAP / AD]
~~~

HTTPS bảo vệ credential và session cookie từ browser tới ứng dụng. LDAPS/StartTLS bảo vệ LDAP bind password, dữ liệu nhóm và kết quả truy vấn giữa Tomcat với directory. Bảo mật một đoạn không tự bảo vệ đoạn còn lại.

### 12.1. LDAPS

Thông thường:

~~~xml
connectionURL="ldaps://ldap.example.internal:636"
~~~

LDAPS dùng TLS ngay khi thiết lập kết nối tới directory. Java TLS stack phải tin cậy CA đã ký certificate LDAP server. Certificate phải còn hạn, đúng hostname và không dùng cấu hình TLS lỗi thời.

Không bỏ qua hostname verification hay trust manager kiểm tra certificate chỉ để làm kết nối “chạy được”. Lỗi chứng chỉ cần được giải quyết bằng CA/truststore và certificate hợp lệ.

### 12.2. StartTLS

Một lựa chọn khác là tạo LDAP connection rồi nâng cấp lên TLS:

~~~xml
<Realm className="org.apache.catalina.realm.JNDIRealm"
       connectionURL="ldap://ldap.example.internal:389"
       useStartTls="true"
       userPattern="uid={0},ou=people,dc=example,dc=internal"
       roleBase="ou=groups,dc=example,dc=internal"
       roleSearch="(uniqueMember={0})"
       roleName="cn" />
~~~

useStartTls=true yêu cầu LDAP server và đường mạng hỗ trợ StartTLS. Không nhầm LDAP trên cổng 389 có StartTLS với LDAP plaintext. Đừng cho phép fallback về plaintext nếu server từ chối TLS mà vẫn tiếp tục gửi credential.

Tránh cấu hình kết hợp ldaps:// và useStartTls=true theo thói quen; hãy chọn một phương thức bảo mật, kiểm tra bằng client LDAP và log của hệ thống tương ứng.

### 12.3. Truststore cho JVM chạy Tomcat

Nếu LDAP server dùng CA nội bộ, JDK có thể chưa tin cậy CA đó. Quản trị viên có thể triển khai một truststore PKCS12 chứa certificate CA phù hợp và cấu hình JSSE để JVM nhận biết.

Ví dụ các system properties thường được Java sử dụng:

~~~text
-Djavax.net.ssl.trustStore=/path/to/ldap-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
~~~

Nếu truststore có password, cần cấp password qua cơ chế bí mật được quản lý, không ghi trong Git hoặc ví dụ công khai. Cấu hình JVM-wide truststore có thể ảnh hưởng các kết nối TLS khác của cùng tiến trình, nên cần kiểm thử các client HTTP/JDBC/TLS đang chạy chung.

Những thông báo như PKIX path building failed, SSLHandshakeException, hostname mismatch hoặc certificate expired thường chỉ đến vấn đề truststore/certificate, không phải sai userSearch hay roleSearch.

### 12.4. Không đưa secret thật vào server.xml trong source repository

Thuộc tính connectionPassword nếu cần để search phải chứa credential runtime của một service account có quyền đọc tối thiểu. Khuyến nghị:

- Tạo tài khoản riêng phục vụ Tomcat, không dùng tài khoản quản trị domain.
- Giới hạn quyền đọc user/group và phạm vi OU cần truy vấn.
- Không cấp quyền ghi/sửa user, password hoặc group nếu nghiệp vụ không cần.
- Cấp secret qua hệ thống quản lý bí mật và quy trình deploy có kiểm soát.
- Khống chế quyền đọc cấu hình trên máy Tomcat, backup và log.
- Xoay vòng credential định kỳ và kiểm thử chuyển đổi không gián đoạn.

Tomcat hỗ trợ cơ chế thay thế property cho cấu hình XML tùy vào nguồn property được thiết lập. Nếu dùng placeholder:

~~~xml
connectionPassword="${ldap.bind.password}"
~~~

phải cấu hình nguồn thuộc tính ldap.bind.password thực sự trước khi Tomcat parse server.xml. Đây không phải cú pháp tự động truy cập một secret manager bất kỳ. Tránh đưa secret vào command line hay log nếu hệ thống có thể đọc argv/process environment từ các tài khoản không phù hợp. Thông số cấp phát secret cụ thể phải tuân theo mô hình vận hành và bản Tomcat của tổ chức.

## 13. Phân biệt JNDIRealm với hệ thống SSO và identity provider

Trong doanh nghiệp, cụm từ hệ thống danh tính có thể chỉ directory, identity provider (IdP), identity governance hoặc dịch vụ SSO. JNDIRealm chỉ giải quyết một phần trong bức tranh này.

| Nhu cầu | JNDIRealm có phù hợp trực tiếp? | Hướng triển khai |
|---|---|---|
| Xác thực username/password trong LDAP/AD | Có | LDAP bind và user DN/search |
| Đọc nhóm LDAP làm Servlet role | Có | roleSearch, roleName, userRoleName |
| Dùng BASIC/FORM container-managed security | Có | web.xml + Authenticator + Realm |
| Đăng nhập qua browser SSO với OIDC | Không phải chức năng sẵn có của JNDIRealm | OIDC client trong framework hoặc identity-aware gateway |
| Đăng nhập qua SAML 2.0 với enterprise IdP | Không phải chức năng sẵn có của JNDIRealm | SAML service provider/component được hỗ trợ |
| MFA challenge bằng TOTP/WebAuthn/push | Không do JNDIRealm tự tổ chức | IdP/MFA service và flow xác thực tương ứng |
| Provision/deprovision account, SCIM | Không | IAM/identity governance service |
| Authorization theo đối tượng, tenant và dữ liệu | Không đầy đủ | Service/application policy layer |
| OAuth2 access token/JWT verification | Không | Security framework/API gateway và kiểm tra token |

### 13.1. Directory khác với browser SSO

JNDIRealm thường nhận username/password từ FORM hoặc BASIC và xác minh chúng với LDAP. User có thể phải nhập mật khẩu riêng ở mỗi ứng dụng được bảo vệ bằng FORM dù các ứng dụng cùng dùng một directory.

Browser SSO theo OIDC hoặc SAML thường hoạt động bằng cách redirect đến IdP, xác thực với IdP rồi nhận token/assertion có kiểm tra chữ ký, issuer, audience, thời hạn và state/nonce phù hợp. Đó là một giao thức và threat model khác; không thể thay OIDC bằng việc trỏ JNDIRealm vào một URL IdP thông thường.

Nếu tổ chức đã có IdP chuẩn, hãy đánh giá việc dùng OIDC/SAML thay cho ứng dụng trực tiếp xử lý mật khẩu LDAP. Điều này thuận lợi cho MFA, login policy tập trung, giảm việc ứng dụng tiếp nhận password và hỗ trợ luồng SSO nhất quán.

### 13.2. Tomcat SingleSignOn Valve không phải OIDC provider

Tomcat có SingleSignOn Valve cho một số trường hợp chia sẻ trạng thái container authentication giữa các Context của cùng Host. Nó không tự biến LDAP directory thành một OIDC/SAML identity provider, cũng không tạo federated SSO xuyên domain hay thiết bị.

Không đặt SingleSignOn Valve rồi giả định doanh nghiệp đã có SSO đa ứng dụng theo chuẩn hiện đại. Khi tích hợp hệ thống danh tính tập trung, cần xác định rõ giao thức liên kết danh tính, quản lý phiên, logout, thu hồi quyền và trust boundary.

### 13.3. Không lấy identity từ header tùy ý

Trong mô hình identity-aware proxy, gateway có thể gửi header chứa username/roles đến ứng dụng. Nếu backend tin header do bất kỳ client Internet nào gửi, kẻ tấn công có thể giả mạo danh tính.

Phải bảo đảm:

- Backend chỉ nhận lưu lượng từ gateway tin cậy.
- Gateway xóa các header danh tính do client tự đặt và gắn header đã xác thực.
- Có cơ chế xác nhận kết nối/identity giữa gateway và backend theo threat model.
- Ứng dụng không nhầm các header forwarding với Principal đã được Realm xác thực.

Không trộn role trong LDAP với role header từ proxy mà không có quy tắc kiểm chứng và ưu tiên rõ ràng.

## 14. Thay đổi nhóm và phiên đăng nhập đang hoạt động

Một rủi ro vận hành quan trọng là nhầm giữa dữ liệu LDAP đã thay đổi và quyền của phiên đã đăng nhập vào Tomcat.

Theo Realm Configuration How-To của Tomcat, thông tin Principal và roles có thể được cache cho thời gian của một lần đăng nhập. Với FORM authentication, dữ liệu xác thực có thể tồn tại đến khi session hết hạn hoặc được invalidate; với BASIC, thông tin xác thực của trình duyệt và container có thể được tái sử dụng theo cơ chế tương ứng.

Ví dụ:

1. Alice có APP_ADMIN khi đăng nhập lúc 09:00.
2. Quản trị viên directory gỡ Alice khỏi APP_ADMIN lúc 09:05.
3. Session FORM đang hoạt động trong Tomcat có thể còn Principal/role cũ.
4. Request tiếp theo của Alice có thể chưa phản ánh ngay thay đổi nhóm nếu không có cơ chế kiểm tra lại.

Vì vậy, yêu cầu thu hồi quyền trong vài giây không thể chỉ dựa vào việc sửa LDAP group. Cần quy trình:

- Invalidate phiên của người dùng khi thu hồi quyền, nếu hệ thống hỗ trợ.
- Giảm thời gian session cho tài nguyên nhạy cảm.
- Bắt buộc reauthentication hoặc kiểm tra quyền từ nguồn chính sách sống đối với thao tác rủi ro cao.
- Đưa sự kiện khóa tài khoản/thu hồi quyền từ IAM tới các ứng dụng nếu yêu cầu nghiệp vụ.
- Giám sát các phiên còn hoạt động sau khi user bị vô hiệu hóa.

Không nhầm LDAP bind thành công của request trước với sự bảo đảm account vẫn được phép sử dụng ở thời điểm hiện tại.

## 15. Tính sẵn sàng, timeout và LDAP connection pool

Đường đăng nhập phụ thuộc vào hệ thống LDAP/AD. Nếu directory chậm hoặc unreachable, login có thể treo, timeout hoặc thất bại. Một API không cần authentication cũng có thể bị ảnh hưởng nếu toàn bộ web application/container dùng đồng bộ nhiều tác vụ LDAP trên cùng worker threads.

Tomcat 10.1 có các cấu hình đáng chú ý:

| Thuộc tính | Công dụng | Giá trị mặc định được tài liệu Tomcat 10.1 nêu |
|---|---|---|
| connectionURL | URL LDAP chính | Phải cấu hình |
| alternateURL | URL LDAP thay thế khi không kết nối socket được URL chính | Không có |
| connectionTimeout | Giới hạn thời gian thiết lập kết nối LDAP | 5.000 ms |
| readTimeout | Giới hạn thời gian đọc từ LDAP connection | 5.000 ms |
| connectionPoolSize | Kích thước tối đa pool kết nối directory do Realm dùng | 1 |
| userSubtree | Cho phép tìm user trong toàn bộ subtree | false |
| roleSubtree | Cho phép tìm role trong toàn bộ subtree | false |
| roleNested | Cho phép tìm nhóm lồng nhau | false |

Các mặc định có thể khác ở nhánh Tomcat khác hoặc thay đổi khi nâng phiên bản; cần đối chiếu tài liệu đúng bản vá khi vận hành.

Ví dụ cấu hình với hai endpoint LDAP và timeout:

~~~xml
<Realm className="org.apache.catalina.realm.JNDIRealm"
       connectionURL="ldaps://ldap-a.example.internal:636"
       alternateURL="ldaps://ldap-b.example.internal:636"
       connectionTimeout="3000"
       readTimeout="5000"
       connectionPoolSize="8"
       userBase="ou=people,dc=example,dc=internal"
       userSearch="(uid={0})"
       userSubtree="true"
       roleBase="ou=groups,dc=example,dc=internal"
       roleSearch="(uniqueMember={0})"
       roleName="cn"
       roleSubtree="true" />
~~~

Các giá trị timeout và poolSize là ví dụ, không phải thông số tối ưu mặc định cho mọi hệ thống. Tăng pool có thể giúp login song song nhưng cũng làm tăng số kết nối tới directory. Cần đo latency, throughput và giới hạn LDAP server.

### 15.1. alternateURL không phải failover tổng quát

Tomcat có thể thử alternateURL khi không thể thiết lập socket connection tới connectionURL. Không suy ra nó sẽ tự chuyển directory khi mọi loại lỗi xảy ra, chẳng hạn invalid credentials, sai Base DN, directory trả kết quả tìm kiếm không đầy đủ hoặc permission denied.

Nếu LDAP được tổ chức thành cụm, sử dụng một endpoint HA/virtual service có cơ chế failover được kiểm soát hoặc cấu hình alternateURL phù hợp. Hai endpoint phải cùng chính sách directory/schema/replication để user và role không cho kết quả khác nhau.

### 15.2. Cẩn trọng với fail-open

Nếu LDAP timeout, không được cấp quyền tạm cho mọi request hoặc tự biến lỗi kết nối thành đăng nhập thành công. Authentication/authorization của tài nguyên nhạy cảm phải fail closed. Tuy nhiên fail closed không nhất thiết có nghĩa trả 401 (mật khẩu sai); hệ thống có thể cần phản hồi 503 hoặc lỗi dịch vụ theo thiết kế để phân biệt directory unavailable.

Thiết kế cơ chế break-glass cho quản trị cần quản lý độc lập, có audit và thời hạn; không dùng một tài khoản mặc định mở không giới hạn trong web.xml hoặc server.xml.

### 15.3. Giám sát vận hành

Quan sát ít nhất:

- Tỷ lệ đăng nhập thành công/thất bại theo thời gian.
- Độ trễ login và LDAP bind/search.
- Timeout, TLS handshake error và các lỗi connection reset.
- Số lần role search không trả role như kỳ vọng.
- LDAP pool usage, số connection và số request chờ.
- Thay đổi cấu hình Realm hoặc truststore.
- Số tài khoản bị khóa theo chính sách directory và ứng dụng.

Metric và log không được chứa password, full session ID, access token hoặc DN nhạy cảm nếu không có yêu cầu bảo mật và quyền truy cập tương ứng. Không log thông tin credential chỉ để phân biệt các lỗi xác thực thường gặp.

## 16. Chống brute force và dò tài khoản

JNDIRealm tự nó không phải hệ thống chống brute force hoàn chỉnh. Ngoài chính sách khóa tài khoản của LDAP/AD, Tomcat có LockOutRealm hỗ trợ đếm đăng nhập thất bại và khóa tạm theo cấu hình.

Cấu trúc khái quát:

~~~xml
<Realm className="org.apache.catalina.realm.LockOutRealm"
       failureCount="5"
       lockOutTime="300">
    <Realm className="org.apache.catalina.realm.JNDIRealm"
           connectionURL="ldaps://ldap.example.internal:636"
           userPattern="uid={0},ou=people,dc=example,dc=internal"
           roleBase="ou=groups,dc=example,dc=internal"
           roleSearch="(uniqueMember={0})"
           roleName="cn" />
</Realm>
~~~

Ví dụ minh họa cách bọc Realm, không phải chính sách rate limiting hoàn chỉnh. LockOutRealm có thể ảnh hưởng người dùng hợp lệ nếu kẻ tấn công cố tình thử sai tài khoản của họ. Các tổ chức cần phối hợp với chính sách AD account lockout, per-IP throttling ở proxy/WAF và giám sát để tránh tạo điều kiện denial of service.

Không thông báo khác nhau một cách quá chi tiết giữa username không tồn tại và password sai trên giao diện login. Mặt khác, log vận hành ở phạm vi được bảo vệ nên đủ để phân biệt lỗi credential, lỗi LDAP service và lỗi group mapping.

## 17. Kiểm thử tích hợp theo lớp

Để tránh nhầm lỗi ở nhiều tầng, nên kiểm tra lần lượt từ mạng/LDAP tới Tomcat và HTTP.

### 17.1. Xác minh DNS, cổng và certificate

Trước khi cấu hình Realm, xác định hostname LDAP resolve đúng và cổng LDAPS/StartTLS có thể truy cập từ máy Tomcat theo chính sách firewall.

Ví dụ kiểm tra certificate của LDAPS trong môi trường được phép:

~~~sh
openssl s_client \
  -connect ldap.example.internal:636 \
  -servername ldap.example.internal \
  -showcerts
~~~

Lệnh hiển thị chain và thông tin handshake, nhưng kết quả thành công của openssl s_client không tự chứng minh Java truststore đã tin cậy CA. Cần kiểm tra thêm từ JVM đang chạy Tomcat. Với LDAP StartTLS, dùng công cụ hỗ trợ LDAP StartTLS thay vì chỉ coi cổng TCP 389 mở là đủ.

### 17.2. Xác minh bind và user search bằng công cụ LDAP

Trên máy kiểm thử được phép có OpenLDAP command-line tools:

~~~sh
ldapwhoami -x \
  -H ldaps://ldap.example.internal:636 \
  -D "uid=alice,ou=people,dc=example,dc=internal" \
  -W
~~~

Tùy chọn -W yêu cầu nhập password tương tác, không nhúng password vào command line có thể bị ghi lịch sử shell. Với service account chuyên dùng kiểm thử:

~~~sh
ldapsearch -x \
  -H ldaps://ldap.example.internal:636 \
  -D "uid=svc-reader,ou=service,dc=example,dc=internal" \
  -W \
  -b "ou=people,dc=example,dc=internal" \
  -s sub \
  "(uid=alice)" dn uid
~~~

Khi test roleSearch:

~~~sh
ldapsearch -x \
  -H ldaps://ldap.example.internal:636 \
  -D "uid=svc-reader,ou=service,dc=example,dc=internal" \
  -W \
  -b "ou=groups,dc=example,dc=internal" \
  -s sub \
  "(uniqueMember=uid=alice,ou=people,dc=example,dc=internal)" cn
~~~

Các công cụ là ví dụ; LDAP server có thể cần bind DN khác, cấu hình CA riêng hoặc cú pháp schema khác. Chỉ dùng tài khoản test, không trích xuất toàn bộ directory hoặc password attributes. Nếu LDAP trả được user nhưng group search rỗng, kiểm tra membership attribute và roleBase trước khi thay đổi logic xác thực.

### 17.3. Xác minh HTTP BASIC

Với URL /portal/admin/whoami được bảo vệ:

~~~sh
curl -i https://portal.example.internal/portal/admin/whoami
~~~

Nếu không có credential, kết quả mong đợi thường là HTTP 401 và WWW-Authenticate. Sau đó kiểm tra bằng account test:

~~~sh
curl -i --user alice \
  https://portal.example.internal/portal/admin/whoami
~~~

curl có thể hỏi password tương tác. Không viết password trực tiếp sau dấu hai chấm trong lệnh dùng tại terminal chung, script log hoặc CI build output.

Kiểm tra ít nhất:

| Tài khoản | Mật khẩu | Nhóm directory | Kết quả mong đợi |
|---|---|---|---|
| Chưa đăng nhập | Không có | Không xác định | 401 (BASIC challenge) |
| Alice | Hợp lệ | APP_ADMIN | 200 trên endpoint admin |
| Bob | Hợp lệ | Chỉ APP_VIEWER | 403 trên endpoint admin |
| Alice | Sai | Không quan trọng | Từ chối xác thực |
| Account bị disable | Dù password trước đây đúng | Không quan trọng | Không cấp quyền |

Đây là bảng tiêu chí, không đại diện cho tài khoản thực. Nếu Alice hợp lệ nhưng role rỗng, phân biệt rõ lỗi tìm group với lỗi xác thực.

### 17.4. Xác minh FORM login

Với FORM authentication, dùng browser DevTools để theo dõi:

1. Request đầu tiên tới URL được bảo vệ và redirect tới login page.
2. Form POST tới j_security_check.
3. Response và chuyển hướng về request đã lưu.
4. Session cookie có Secure, HttpOnly và SameSite phù hợp.
5. Request tiếp theo có Principal/role đúng.
6. Logout và hết hạn session có hủy quyền truy cập hay không.

Không kiểm thử form login bằng cách chỉ gọi thẳng j_security_check mà bỏ qua luồng request được bảo vệ; cơ chế saved-request có thể phụ thuộc session đã được tạo trong quá trình challenge.

## 18. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân có thể có | Cách kiểm tra |
|---|---|---|
| Tomcat không khởi động sau khi thêm Realm | XML lỗi cú pháp, thừa dấu &, sai vị trí Realm hoặc className | Đọc Catalina startup log, xác minh XML và cấu trúc Engine/Host/Context |
| Tất cả login bị từ chối | Sai connectionURL, bind DN, truststore, userPattern hoặc userSearch | Kiểm tra network/TLS rồi LDAP search/bind độc lập |
| Lỗi javax.naming.AuthenticationException | Bind credential không hợp lệ hoặc account bị chặn theo chính sách directory | Xác minh loại bind: service account hay user bind |
| Lỗi CommunicationException | Không kết nối được LDAP, DNS/TCP timeout hoặc TLS handshake | Kiểm tra DNS, cổng, timeout, firewall, certificate |
| PKIX path building failed | JVM không tin certificate chain LDAP | Kiểm tra truststore và CA, không tắt verification |
| InvalidNameException | DN có ký tự đặc biệt hoặc mẫu DN sai | Kiểm tra userPattern, DN escaping và schema |
| Login đúng nhưng 403 | RoleSearch không tìm được group hoặc roleName không khớp web.xml | Kiểm tra LDAP group entry, roleBase và tên role |
| Chỉ một số user đăng nhập được | User ở OU khác, userSubtree false hoặc username mapping khác | Kiểm tra subtree/base/search filter và tính duy nhất |
| Group lồng nhau không được nhận | roleNested false hoặc schema/roleSearch không phù hợp | Kiểm tra cấu trúc groups và nested membership |
| Sau gỡ nhóm, user vẫn có quyền | Principal/role được cache trong phiên đang hoạt động | Invalidate session hoặc áp dụng revalidation có chủ đích |
| Login chậm khi nhiều user đồng thời | Connection pool nhỏ, role search rộng, nested groups, LDAP chậm | Đo latency, connectionPoolSize, scope và LDAP index |
| Chỉ lỗi trên production | Khác CA, DNS, firewall, bind permission hoặc directory base DN | So sánh các điểm cấu hình không tiết lộ secret |
| BASIC nhận 401 dù user có trong AD | Credential được nhập sai hoặc authentication mode/Realm không đúng | Đối chiếu WWW-Authenticate, realm binding và LDAP bind |
| FORM login vòng lặp | Session cookie không giữ, proxy scheme sai hoặc saved-request thất bại | Kiểm tra browser network, SameSite/Secure/Path và reverse proxy |
| Một ứng dụng vào được, app khác không | Realm đặt ở Context riêng hoặc Host/Engine bị override | Kiểm tra scope Realm và web.xml tương ứng |
| AD đổi mật khẩu nhưng login vẫn dùng thông tin cũ | Credential/session đã được cache hoặc không tạo login mới | Kiểm tra session lifecycle, invalidate và login flow |
| Tài khoản bị khóa hàng loạt | Brute force, lockout policy chồng chéo hoặc lạm dụng LockOutRealm | Kiểm tra audit, rate limits, source traffic và AD policy |

Khi xử lý sự cố, ghi rõ:

- Phiên bản Tomcat và Java runtime.
- Realm className, vị trí Engine/Host/Context và security constraint liên quan.
- LDAP endpoint, TLS mode, truststore và timeout (không ghi password).
- User DN mẫu, base DN, filter user/role và schema directory.
- Trạng thái tài khoản kiểm thử cùng role mong đợi.
- HTTP status 401/403/500 và log tương ứng.
- Session hiện tại, thời điểm thay đổi quyền và cách hệ thống invalidate phiên.

Tránh đưa password hoặc full LDAP credential vào log debug. Nếu cần bật trace JNDI/TLS trong staging, phải giới hạn thời gian, quyền đọc log và kiểm tra dữ liệu có thể bị ghi trước khi bật.

## 19. Checklist triển khai production

1. Xác định hệ thống danh tính: LDAP/AD directory hay IdP OIDC/SAML; không chọn JNDIRealm theo tên gọi chung chung.
2. Chọn Realm scope đúng Engine/Host/Context và kiểm tra ứng dụng nào sẽ thừa hưởng Realm.
3. Xác định cơ chế Authenticator (BASIC/FORM) cùng yêu cầu HTTPS cho client.
4. Dùng LDAPS hoặc StartTLS cho kết nối từ Tomcat đến directory.
5. Cấu hình truststore/CA, hostname verification và thời hạn certificate.
6. Tạo service account có quyền tối thiểu; quản lý connectionPassword ngoài source control.
7. Chọn userPattern khi DN ổn định; chọn userSearch khi user nằm nhiều OU hoặc đăng nhập bằng mail/UPN.
8. Kiểm tra LDAP filter và escaping XML; đảm bảo userSearch xác định duy nhất user.
9. Chọn group schema và mapping đúng roleName/roleSearch, kiểm thử role trực tiếp và role lồng nhau nếu cần.
10. Kiểm tra case/format của role trả về trùng security-role và role-name trong web.xml.
11. Đặt security-constraint cho URL được bảo vệ và quyền theo nghiệp vụ ở service layer.
12. Bảo vệ FORM/BASIC bằng HTTPS, cookie session phù hợp và chống session fixation.
13. Đo LDAP latency, cấu hình timeout/pool và kế hoạch khi LDAP unavailable.
14. Có dự phòng directory và thử failover trong môi trường staging.
15. Bảo vệ chống brute force, user enumeration và CSRF theo cơ chế login đang dùng.
16. Xác định SLA thu hồi quyền và cách hủy phiên sau khi khóa account/gỡ group.
17. Kiểm thử 401, 403, 200, sai password, tài khoản bị khóa, nhóm rỗng và nested groups.
18. Giám sát lỗi LDAP/TLS, latency login và số lần từ chối quyền mà không lộ credential.
19. Có kế hoạch rollback Realm configuration/truststore và khôi phục đường đăng nhập.
20. Không dùng JNDIRealm thay thế federated SSO nếu tổ chức yêu cầu OIDC, SAML hoặc MFA tập trung.

## 20. Kết luận

JNDIRealm giúp Tomcat tích hợp trực tiếp với LDAP hoặc Active Directory cho container-managed authentication và authorization. Nó xác định user qua userPattern hoặc userSearch, kiểm tra password bằng LDAP bind mặc định, rồi tìm group và ánh xạ thành role thông qua roleSearch, roleName hoặc thuộc tính role của user.

Để cơ chế này hoạt động, ứng dụng còn cần login-config và security-constraint phù hợp. Một tài khoản xác thực thành công chưa có nghĩa được phép truy cập mọi endpoint; quyền cần được quyết định bởi các role lấy từ directory và chính sách nghiệp vụ ở application layer.

Trong production, cần bảo vệ cả HTTPS phía client lẫn LDAPS/StartTLS phía directory, quản lý secret với quyền tối thiểu, tránh phụ thuộc vào nested group quá tốn kém và hiểu rõ caching của Principal/role trong phiên hiện tại. JNDIRealm không tự mang lại OIDC/SAML SSO, MFA hoặc thu hồi quyền tức thời; những yêu cầu đó cần giải pháp IAM/IdP và quản lý phiên bổ sung.

## 21. Tài liệu tham khảo

- Apache Tomcat 10.1 - Realm Configuration How-To: https://tomcat.apache.org/tomcat-10.1-doc/realm-howto.html
- Apache Tomcat 10.1 - Realm Component: https://tomcat.apache.org/tomcat-10.1-doc/config/realm.html
- Apache Tomcat 10.1 - JNDIRealm API: https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/realm/JNDIRealm.html
- Apache Tomcat 10.1 - SSL/TLS Configuration How-To: https://tomcat.apache.org/tomcat-10.1-doc/ssl-howto.html
- Apache Tomcat 10.1 - The Context Container: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Apache Tomcat 10.1 - Manager Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/manager.html
- Apache Tomcat 10.1 - Remote IP Valve: https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html
- Jakarta Servlet 6.0 Specification: https://jakarta.ee/specifications/servlet/6.0/
- RFC 4511 - Lightweight Directory Access Protocol: https://www.rfc-editor.org/rfc/rfc4511
- RFC 4515 - LDAP String Representation of Search Filters: https://www.rfc-editor.org/rfc/rfc4515
- OWASP Authentication Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html
- OWASP Session Management Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html
