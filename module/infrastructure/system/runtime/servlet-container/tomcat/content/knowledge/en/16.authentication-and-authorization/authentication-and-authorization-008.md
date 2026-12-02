# LockOutRealm và chính sách xử lý đăng nhập thất bại

## 1. Vấn đề cần giải quyết

Một endpoint đăng nhập trên ứng dụng Java web có thể bị thử mật khẩu liên tục, sử dụng một danh sách mật khẩu phổ biến hoặc dùng thông tin đăng nhập đã rò rỉ từ dịch vụ khác. Nếu không giới hạn, kẻ tấn công có thể gửi hàng nghìn lần xác thực đến Tomcat, gây nguy cơ dò tài khoản, tăng tải lên kho người dùng và làm khó công tác phát hiện sự cố.

Trong Apache Tomcat, **Realm** là thành phần hỗ trợ container xác thực danh tính và lấy các vai trò (role) của người dùng. **LockOutRealm** là một Realm đặc biệt có thể bọc các Realm thực hiện xác thực, theo dõi các lần xác thực thất bại theo tên người dùng và từ chối đăng nhập trong một khoảng thời gian khi vượt ngưỡng đã cấu hình.

Tuy nhiên, khóa tài khoản không phải là giải pháp phòng vệ tuyệt đối. Nếu áp dụng không phù hợp, chính sách này có thể bị lợi dụng để **khóa tài khoản hợp lệ**, khiến người dùng bị từ chối dịch vụ. Vì vậy, cần hiểu phạm vi tác dụng, cách cấu hình, thời gian mở khóa, hành vi khi chạy nhiều node và những lớp bảo vệ cần kết hợp.

Mục tiêu của bài:

- Phân biệt đăng nhập thất bại, xác thực, phân quyền và session.
- Hiểu vai trò của `LockOutRealm` trong cây Realm của Tomcat.
- Cấu hình các thuộc tính như `failureCount`, `lockOutTime` và `cacheSize` ở mức phù hợp.
- Biết cách kiểm thử khóa và mở khóa an toàn bằng tài khoản thử nghiệm.
- Xác định giới hạn với application-managed login, reverse proxy, nhiều node và lưu trữ tạm.
- Thiết kế chính sách xử lý lỗi đăng nhập cân bằng giữa bảo mật, tính sẵn sàng và khả năng quan sát.

## 2. Authentication, authorization và session không phải một

Các khái niệm dễ bị nhầm trong luồng đăng nhập:

| Khái niệm | Câu hỏi trả lời | Thành phần có thể liên quan |
|---|---|---|
| Authentication (xác thực) | Ai đang gửi yêu cầu? Thông tin đăng nhập có hợp lệ không? | Realm, Authenticator Valve, kho người dùng |
| Authorization (phân quyền) | Danh tính đã xác thực được làm gì? | Role, security constraint, `isUserInRole()` |
| Session management | Duy trì trạng thái giữa các request thế nào? | `HttpSession`, `JSESSIONID`, Session Manager |
| Login throttling / lockout | Một danh tính được thử đăng nhập bao nhiêu lần và tạm chặn ra sao? | LockOutRealm, gateway, hệ thống xác thực |
| Audit | Ai đã thử đăng nhập, từ đâu và kết quả thế nào? | Log bảo mật, SIEM, metric, alert |

Ví dụ người dùng `alice` gõ sai mật khẩu năm lần: LockOutRealm có thể từ chối lần thử tiếp theo theo chính sách cấu hình. Việc đó **không có nghĩa** mọi session đã đăng nhập từ trước của `alice` tự động bị hủy. Nếu muốn thu hồi session hoặc token sau một sự kiện an ninh, ứng dụng và hệ thống IAM phải có cơ chế riêng.

Một request trả `403 Forbidden` cũng không nhất thiết là đăng nhập thất bại. Nó có thể đã xác thực thành công nhưng thiếu quyền truy cập tài nguyên. LockOutRealm tập trung vào kết quả **authenticate**, không phải mọi lỗi HTTP 401, 403 hoặc 500 của ứng dụng.

## 3. Realm của Tomcat nằm ở đâu trong luồng HTTP?

Ở mô hình **container-managed authentication**, Tomcat xử lý yêu cầu bảo vệ tài nguyên dựa trên security constraint, phương thức xác thực và Realm được cấu hình.

Luồng đơn giản:

~~~text
Client gửi request đến URL được bảo vệ
                  |
                  v
Tomcat Connector / Catalina pipeline
                  |
                  v
Authenticator Valve (BASIC, FORM, DIGEST, ...)
                  |
                  v
LockOutRealm: kiểm tra trạng thái khóa
                  |
           Chưa bị khóa?
            /          \
          Không         Có
           |            |
           v            v
    Từ chối xác thực   Realm con:
                       kiểm tra thông tin đăng nhập
                              |
                       +------+------+
                       |             |
                    Thất bại      Thành công
                       |             |
                       v             v
                 Ghi nhận fail   Principal/roles
                       |             |
                       +-------> Authenticator
                                      |
                                      v
                              Kiểm tra quyền
                                      |
                                      v
                                  Servlet
~~~

Sơ đồ minh họa trách nhiệm logic, không khẳng định thứ tự gọi từng method nội bộ trong mọi bản Tomcat. Với `FORM`, container có thể chuyển hướng đến trang đăng nhập; với `BASIC`, client nhận challenge; mã phản hồi và cách hiển thị phụ thuộc phương thức xác thực.

**Realm không phải nơi lưu HttpSession.** Realm xác minh credentials và trả về một `Principal` hoặc kết quả xác thực thất bại. Session có thể được tạo ở bước tiếp theo để duy trì trạng thái đăng nhập; vòng đời session do các thành phần khác quản lý.

## 4. LockOutRealm là gì?

`org.apache.catalina.realm.LockOutRealm` thuộc cơ chế Realm của Tomcat và mở rộng khả năng kết hợp Realm của `CombinedRealm`. Nó có thể chứa một hoặc nhiều Realm con, chẳng hạn `UserDatabaseRealm`, `DataSourceRealm`, `JDBCRealm` hoặc Realm tích hợp với hệ thống danh tính được hỗ trợ.

LockOutRealm có các nhiệm vụ chính:

1. Quan sát các lần xác thực không thành công theo tên người dùng mà client cung cấp.
2. Dùng một bộ nhớ đệm giới hạn để lưu trạng thái thử đăng nhập của các username gần đây.
3. Khi số lần thất bại đạt ngưỡng, tạm coi username đó bị khóa theo thời gian cấu hình.
4. Từ chối xác thực tiếp theo cho username đang bị khóa theo quy tắc của implementation.
5. Cho phép thử xác thực trở lại sau khi hết khoảng thời gian khóa hoặc khi một thao tác quản trị hợp lệ mở khóa.

Điểm quan trọng là LockOutRealm làm việc ở **ranh giới xác thực do Tomcat Realm quản lý**. Nếu một ứng dụng tự tạo endpoint `/api/login` rồi gọi trực tiếp database để so mật khẩu hoặc xác minh JWT trong service mà không đi qua Realm, LockOutRealm **không tự động biết những lần đăng nhập thất bại đó**.

Một hệ thống dùng Spring Security, OIDC, SAML, OAuth 2.0 hoặc một Identity Provider bên ngoài cần đặt chính sách lockout ở nơi thực hiện xác thực thật sự, hoặc tích hợp rõ ràng với cơ chế đó. Không nên cài LockOutRealm rồi mặc nhiên cho rằng mọi endpoint đăng nhập đã được bảo vệ.

## 5. Phạm vi áp dụng theo Engine, Host và Context

Tomcat có thể cấu hình Realm ở nhiều cấp trong cây Catalina:

~~~text
Server
  └── Service
       └── Engine
            ├── Realm (có thể dùng chung cho các Host/Context thừa kế)
            └── Host
                 ├── Realm (tùy chọn, có thể override)
                 └── Context /shop
                      └── Realm (tùy chọn, riêng application)
~~~

Một Realm ở cấp Engine có thể phục vụ các Context thừa kế cấu hình đó. Nếu Context có Realm riêng, nó có thể dùng cơ chế xác thực khác. Trước khi thay đổi chính sách, phải xác định **Realm thực sự áp dụng cho URL đang được bảo vệ**.

Không nhầm scope theo cấu hình với scope theo user database. Hai web application cùng kế thừa một Realm không có nghĩa dữ liệu session được chia sẻ. Ngược lại, một tài khoản có cùng tên tồn tại trong nhiều Context có thể chịu các chính sách login khác nhau nếu chúng dùng các Realm riêng biệt.

Việc đặt LockOutRealm ở cấp rộng có thể ảnh hưởng nhiều ứng dụng; hãy cân nhắc ảnh hưởng đến client kỹ thuật, admin console, automation và user khi thay đổi ngưỡng.

## 6. Cấu hình LockOutRealm với UserDatabaseRealm

Ví dụ trong `conf/server.xml`, một Realm ở cấp Engine có thể được cấu hình:

~~~xml
<Engine name="Catalina" defaultHost="localhost">
    <Realm className="org.apache.catalina.realm.LockOutRealm"
           failureCount="5"
           lockOutTime="300"
           cacheSize="1000"
           cacheRemovalWarningTime="3600">

        <Realm className="org.apache.catalina.realm.UserDatabaseRealm"
               resourceName="UserDatabase" />
    </Realm>

    <Host name="localhost" appBase="webapps"
          unpackWARs="true" autoDeploy="false" />
</Engine>
~~~

Trong cấu hình này:

- Realm ngoài cùng là LockOutRealm.
- Realm con `UserDatabaseRealm` thực hiện xác thực theo UserDatabase đã cấu hình trong Tomcat.
- LockOutRealm thêm chính sách đếm thất bại và khóa tạm thời lên kết quả xác thực.
- `failureCount="5"` và `lockOutTime="300"` minh họa ngưỡng năm lần thất bại và khóa trong 300 giây theo semantics của thuộc tính.
- `cacheSize` và `cacheRemovalWarningTime` liên quan đến bộ nhớ đệm theo dõi username và cảnh báo khi bản ghi phải bị loại bỏ.

Các giá trị trên chỉ là **bộ tham số minh họa cho phòng thử nghiệm**, không phải khuyến nghị áp dụng đồng loạt hay tuyên bố về giá trị mặc định của mọi phiên bản. Hãy đối chiếu thuộc tính với tài liệu Tomcat đang chạy, đo lưu lượng đăng nhập thực và đánh giá nguy cơ lockout DoS.

Cấu hình Realm nằm trong đúng Engine/Host/Context được sử dụng, không phải một XML tự do có thể copy vào bất kỳ vị trí nào. Sau khi thay đổi server.xml, thường cần restart instance theo quy trình quản lý; không dựa vào việc sửa file xong là cấu hình đang chạy lập tức thay đổi.

## 7. Giải thích failureCount

`failureCount` xác định số lần xác thực thất bại trước khi username bị khóa theo chính sách LockOutRealm.

Ví dụ `failureCount="5"`:

~~~text
Username: demo_user

Lần 1: mật khẩu sai -> thất bại
Lần 2: mật khẩu sai -> thất bại
Lần 3: mật khẩu sai -> thất bại
Lần 4: mật khẩu sai -> thất bại
Lần 5: mật khẩu sai -> đạt ngưỡng khóa
Lần 6: mật khẩu đúng nhưng vẫn trong thời gian khóa -> bị từ chối
Hết thời gian khóa -> thử lại theo quy tắc Realm
~~~

Đây là kịch bản kiểm thử khái niệm. Ngưỡng xử lý, thứ tự cập nhật cache và việc kiểm tra lockout cụ thể cần xác minh trên phiên bản Tomcat triển khai.

Ngưỡng quá thấp làm tăng số lần tài khoản hợp lệ bị khóa do người dùng nhập sai hoặc do một cuộc tấn công nhắm vào username của nạn nhân. Ngưỡng quá cao làm giảm tác dụng hạn chế thử mật khẩu. Chọn giá trị dựa trên yêu cầu rủi ro, mô hình người dùng, hệ thống cảnh báo và các biện pháp bổ sung như MFA hoặc giới hạn tốc độ ở gateway.

Không dùng `failureCount` như giải pháp thay thế cho kiểm tra mật khẩu mạnh, rate limit, CredentialHandler an toàn hoặc phát hiện credential stuffing.

## 8. Giải thích lockOutTime

`lockOutTime` thể hiện thời lượng khóa tạm thời, tính theo **giây**. Ví dụ:

~~~xml
<Realm className="org.apache.catalina.realm.LockOutRealm"
       failureCount="5"
       lockOutTime="300">
    <Realm className="org.apache.catalina.realm.UserDatabaseRealm"
           resourceName="UserDatabase" />
</Realm>
~~~

Với ví dụ trên, username sau khi bị khóa sẽ cần chờ một khoảng theo chính sách trước khi có thể được xác thực thành công trở lại, trừ khi được mở khóa bởi công cụ quản trị phù hợp.

Cần phân biệt:

- **Lockout duration:** thời gian tên người dùng bị từ chối xác thực theo LockOutRealm.
- **Session timeout:** thời gian HttpSession hết hạn do không hoạt động.
- **Credential/token expiry:** hiệu lực của password reset token, JWT, access token hoặc các thông tin xác thực khác.
- **Rate limit window:** khoảng thời gian mà API gateway/WAF đếm số request trên IP hoặc định danh.

Các thời hạn này giải quyết vấn đề khác nhau. Tăng `lockOutTime` không làm session đã đăng nhập hết hạn nhanh hơn và không hủy token đang hợp lệ.

Một hệ thống production nên có cơ chế hỗ trợ người dùng khi bị khóa, nhưng không cung cấp thông tin quá chi tiết khiến kẻ tấn công xác định username hợp lệ và thời gian thử tiếp theo dễ dàng.

## 9. cacheSize và bộ nhớ đệm thất bại

LockOutRealm cần nhớ lịch sử xác thực thất bại. Bộ nhớ đệm lưu thông tin theo username không phải cơ sở dữ liệu lịch sử vô hạn.

`cacheSize` đặt giới hạn số entry được giữ; nếu số username bị thử rất lớn, entry cũ có thể bị loại bỏ theo chính sách cache. Ví dụ một chiến dịch gửi yêu cầu cho nhiều tên giả hoặc tên ngẫu nhiên có thể gây **cache churn**: trạng thái của một username khác bị đẩy khỏi cache, làm giảm hiệu quả của cơ chế đếm thất bại.

`cacheRemovalWarningTime` điều khiển chính sách log cảnh báo khi cache phải loại entry, theo tuổi bản ghi hoặc điều kiện của phiên bản. Mục đích là cung cấp tín hiệu rằng bộ nhớ đệm có thể không đủ cho tải thực tế. Không xem warning này là một số liệu chính xác về số attacker hoặc một bộ đếm rate-limit toàn hệ thống.

Những điểm vận hành:

- Nếu `cacheSize` quá nhỏ so với số username nhận request, kết quả lockout có thể không ổn định vì entry bị eviction.
- Nếu `cacheSize` quá lớn, bộ nhớ và chi phí theo dõi cũng tăng.
- Không chỉ tăng cacheSize vô hạn để chống tấn công; cần chặn lưu lượng bất thường gần rìa mạng.
- Dùng metric/login audit phù hợp để phát hiện số lượng username bị thử khác nhau tăng đột ngột.
- Kiểm tra cảnh báo cache eviction trong log Tomcat theo version và môi trường.

Một cache đếm failed login ở JVM không phải nguồn dữ liệu bền vững cho audit. Sự kiện an ninh cần được tổng hợp vào hệ thống log/giám sát phù hợp với chính sách lưu trữ.

## 10. Realm con mới là nơi xác minh credentials

LockOutRealm không tự thay thế database người dùng hoặc thuật toán kiểm tra password. Nó bọc các Realm con và dựa vào chúng để quyết định credentials có hợp lệ.

Các lựa chọn có thể gặp:

| Realm con | Nguồn danh tính | Lưu ý |
|---|---|---|
| `UserDatabaseRealm` | UserDatabase đã cấu hình, thường dùng trong ví dụ/quản trị | Phù hợp môi trường nhỏ hoặc lab; không tự coi là IAM production |
| `JDBCRealm` | Database thông qua JDBC | Cần kiểm tra pool, hiệu năng và cấu hình credential |
| `DataSourceRealm` | DataSource JNDI | Phù hợp khi quản lý datasource và pool do container cung cấp |
| `JNDIRealm` | Directory/LDAP theo cấu hình | Cần timeout, TLS, account policy và thống nhất với chính sách ở directory |
| Realm tùy biến | Nguồn danh tính được tích hợp rõ ràng | Cần kiểm tra contract authenticate và xử lý lỗi |

Ví dụ cấu trúc với DataSourceRealm, minh họa **không có credentials thực**:

~~~xml
<Realm className="org.apache.catalina.realm.LockOutRealm"
       failureCount="5"
       lockOutTime="300">

    <Realm className="org.apache.catalina.realm.DataSourceRealm"
           dataSourceName="jdbc/Users"
           userTable="users"
           userNameCol="username"
           userCredCol="password_hash"
           userRoleTable="user_roles"
           roleNameCol="role_name" />
</Realm>
~~~

Ví dụ này chưa cấu hình DataSource hoặc CredentialHandler đầy đủ. Để sử dụng production, cần khai báo JNDI Resource, thiết lập cách băm/kiểm tra mật khẩu an toàn, cấp quyền database tối thiểu và xác minh schema đúng với implementation Realm của phiên bản Tomcat.

Không lưu mật khẩu dạng rõ trong database chỉ để cấu hình Realm đơn giản. Dùng credential hashing được hỗ trợ và một quy trình di chuyển hash có kiểm thử, chú ý chống timing leak và xử lý tài khoản không tồn tại.

## 11. CombinedRealm và nhiều nguồn danh tính

Vì LockOutRealm kế thừa khả năng kết hợp Realm, nó có thể chứa nhiều Realm con được kiểm tra theo quy tắc của CombinedRealm. Ví dụ khái quát:

~~~xml
<Realm className="org.apache.catalina.realm.LockOutRealm"
       failureCount="5"
       lockOutTime="300">

    <Realm className="org.apache.catalina.realm.UserDatabaseRealm"
           resourceName="UserDatabase" />

    <Realm className="com.example.security.ExternalRealm" />
</Realm>
~~~

Đây chỉ minh họa cấu trúc; `com.example.security.ExternalRealm` không phải lớp Tomcat có sẵn. Ứng dụng phải cung cấp và kiểm tra Realm tùy biến nếu dùng.

Khi nhiều Realm có username trùng nhau, cần hiểu cách Realm tìm và trả về Principal, role và kết quả xác thực, tránh trường hợp người dùng không có ở hệ A nhưng được xác thực ở hệ B với quyền không mong muốn.

Kết hợp nhiều nguồn danh tính cũng làm tăng độ khó chẩn đoán: một backend timeout hoặc ngừng hoạt động không nên bị ghi nhận mù quáng như “người dùng nhập sai mật khẩu”. Hãy theo dõi sức khỏe backend và các loại lỗi riêng để không làm tăng false lockout khi có sự cố.

Ở production, thường nên có một hệ thống quản lý danh tính rõ ràng, hoặc kiến trúc federation có định nghĩa nhất quán thay vì chồng nhiều Realm tùy ý.

## 12. Điều kiện để LockOutRealm thực sự có tác dụng

Chỉ đặt Realm vào server.xml chưa bảo đảm endpoint đăng nhập đi qua nó. Cần xác định luồng xác thực thực tế:

**Trường hợp có thể được LockOutRealm áp dụng:** Tomcat container-managed security dùng `web.xml` security constraint và `BASIC`, `DIGEST`, `FORM` hoặc cơ chế phù hợp mà Authenticator gọi Realm.

**Trường hợp không tự động được áp dụng:** Controller `POST /login` tự kiểm tra mật khẩu qua JDBC hoặc framework; endpoint OAuth/OIDC chỉ xác minh access token; Spring Security tự dùng `AuthenticationManager` không ủy quyền sang Tomcat Realm.

Một đoạn code tự xác thực như sau **không được bảo vệ tự động** bởi LockOutRealm:

~~~java
@PostMapping("/api/login")
public ResponseEntity<?> login(@RequestBody LoginRequest input) {
    // Ứng dụng tự gọi một service để kiểm tra mật khẩu.
    // Nếu không đi qua Tomcat Realm, LockOutRealm không biết lần thử này.
    return authService.authenticate(input);
}
~~~

Đoạn ví dụ là Spring-style pseudocode chỉ để chỉ ra ranh giới tích hợp, không phải mẫu Spring đầy đủ. Với authentication do ứng dụng hoặc Identity Provider sở hữu, rate limiting, lockout, password hashing và MFA phải được thiết kế ở chính lớp đó.

Đừng đặt hai chính sách khóa tách biệt mà không thống nhất: Tomcat có thể khóa 5 phút trong khi IdP khóa 30 phút, khiến người dùng và đội hỗ trợ không hiểu điều kiện mở khóa.

## 13. Kích hoạt container-managed authentication để kiểm tra

Một ví dụ `WEB-INF/web.xml` dùng BASIC authentication, bảo vệ URL `/private/*`:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee
                             https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <security-constraint>
        <web-resource-collection>
            <web-resource-name>Private operations</web-resource-name>
            <url-pattern>/private/*</url-pattern>
        </web-resource-collection>

        <auth-constraint>
            <role-name>operator</role-name>
        </auth-constraint>
    </security-constraint>

    <login-config>
        <auth-method>BASIC</auth-method>
        <realm-name>Operations Realm</realm-name>
    </login-config>

    <security-role>
        <role-name>operator</role-name>
    </security-role>
</web-app>
~~~

Điều kiện để thử nghiệm có ý nghĩa:

1. Realm con phải có tài khoản `demo_user` tồn tại với password được kiểm soát.
2. Tài khoản phải có role `operator` nếu cần kiểm tra truy cập thành công.
3. URL `/private/status` phải thực sự tồn tại trong ứng dụng và nằm trong security constraint.
4. WAR phải tương thích với Servlet/Jakarta Servlet version của Tomcat.
5. Kết nối nên dùng HTTPS trong môi trường thật. BASIC gửi credential có thể giải mã từ Base64 nếu kênh truyền không được TLS bảo vệ.

Ví dụ namespace Jakarta Servlet 6.0 phù hợp nhánh Tomcat hỗ trợ Servlet 6.0. Với Tomcat 9 dùng Servlet 4.0, schema và namespace descriptor tương ứng cần được đổi theo nền tảng.

## 14. Phân biệt HTTP 401, 403 và trạng thái khóa

Khi kiểm thử, không dựa riêng vào status code để kết luận tình trạng LockOutRealm.

| Kết quả | Ý nghĩa khả dĩ |
|---|---|
| `401 Unauthorized` | Chưa xác thực thành công, credentials sai, tài khoản đang bị khóa hoặc challenge cần tiếp tục |
| `403 Forbidden` | Có thể đã xác thực nhưng không có role cần thiết, hoặc bị cơ chế bảo vệ khác từ chối |
| Redirect đến trang login | Thường gặp với FORM authentication; có thể chỉ là bắt đầu/tiếp tục luồng login |
| `200 OK` sau request | Endpoint xử lý thành công, nhưng cần xác định đúng user, role và backend |
| `429 Too Many Requests` | Có thể do gateway/rate limiter; không phải mặc định nghĩa vụ của LockOutRealm |
| `500/503` | Sự cố server/backend/ứng dụng; không nên mặc định người dùng sai password |

LockOutRealm điều khiển khả năng xác thực, còn cách giao diện trình bày lỗi phụ thuộc Authenticator và ứng dụng.

Với FORM login, tránh thông báo kiểu “Tài khoản alice đang tồn tại nhưng bị khóa đúng 300 giây”. Thông điệp công khai nên phù hợp với chính sách không tiết lộ username hợp lệ. Nội bộ có thể ghi sự kiện lockout đã được chuẩn hóa để đội vận hành hỗ trợ chính xác.

## 15. Username, chuẩn hóa và nguy cơ enumeration

Bộ đếm theo username đặt ra các câu hỏi:

- `Alice` và `alice` có được xem là cùng một tài khoản không?
- Kho danh tính cho phép email có Unicode hoặc nhiều định dạng không?
- Chuỗi username rỗng, quá dài, chứa ký tự bất thường có được chấp nhận không?
- Realm và gateway có chuẩn hóa tên người dùng theo cùng quy tắc không?

Nếu backend coi tên tài khoản không phân biệt hoa thường nhưng lớp đếm thất bại lưu các chuỗi khác nhau, có thể xuất hiện cách thử sai vòng qua hạn mức. Ngược lại, chuẩn hóa quá mức có thể gộp nhầm những tài khoản mà backend coi là khác nhau.

Hãy xác định chính sách định danh ở tầng sở hữu user database, giới hạn độ dài input, từ chối dữ liệu không hợp lệ và thử các biến thể username trong môi trường kiểm thử.

Về enumeration, giao diện login không nên trả về kết quả có thời gian hay nội dung quá khác biệt cho “tài khoản không tồn tại”, “mật khẩu sai” và “bị khóa” đến mức dễ suy đoán. Đồng thời hệ thống hỗ trợ vẫn cần một kênh xác minh danh tính phù hợp để xử lý tài khoản bị khóa.

## 16. Account lockout DoS: nhược điểm lớn nhất

LockOutRealm giới hạn số lần thử sai theo tên người dùng. Một attacker **không cần biết mật khẩu đúng** để cố tình khiến username của người khác bị khóa: họ chỉ cần gửi đủ lần thử sai đến cơ chế login được bảo vệ.

Kịch bản:

~~~text
Attacker biết email đăng nhập của nhân viên trực ca
                |
                v
Gửi các lần xác thực sai cho username đó
                |
                v
LockOutRealm đạt failureCount
                |
                v
Nhân viên đăng nhập đúng trong thời gian khóa
                |
                v
Xác thực bị từ chối -> gián đoạn công việc
~~~

Vì vậy, quyết định dùng lockout phải cân bằng với **availability**:

- Không đặt ngưỡng khóa vĩnh viễn cho người dùng thông thường nếu không có cơ chế mở khóa an toàn.
- Cân nhắc thông báo hoặc quy trình support được xác thực.
- Kết hợp rate limit theo IP, mạng hoặc tín hiệu thiết bị tại gateway để giảm lưu lượng xấu trước khi chạm Realm.
- Khi dùng captcha/challenge hoặc MFA, phải đánh giá khả năng truy cập và trải nghiệm người dùng.
- Không công khai trạng thái lockout chi tiết giúp attacker xác nhận danh tính.
- Với tài khoản quản trị khẩn cấp, chuẩn bị quy trình break-glass có kiểm soát và audit riêng.

Không áp dụng chặn IP một cách máy móc nếu nhiều người dùng hợp lệ cùng NAT, VPN hoặc proxy. Một IP có thể đại diện cho hàng trăm nhân viên; chặn cả IP sau vài lần sai có thể gây sự cố lớn hơn.

## 17. Phối hợp throttling, MFA và bảo vệ rìa mạng

Một chính sách thực tế nên gồm nhiều lớp:

| Lớp | Mục tiêu | Ví dụ |
|---|---|---|
| Reverse proxy / WAF | Chặn burst, bot và pattern bất thường trước khi vào Tomcat | Rate limit theo IP/route, đánh giá tín hiệu mạng |
| Identity Provider / authentication service | Bảo vệ danh tính và quản lý credential | MFA, login anomaly, password reset, risk-based challenge |
| Tomcat LockOutRealm | Tạm từ chối các lần xác thực Realm thất bại liên tiếp | failureCount và lockOutTime |
| Ứng dụng | Kiểm tra quyền và session, hiển thị lỗi an toàn | Role checks, CSRF, session rotation |
| Observability / SIEM | Cảnh báo và điều tra | Failed-login spikes, lockouts, high cardinality usernames |

LockOutRealm có thể hữu ích như một lớp gần ứng dụng khi dùng container-managed authentication, nhưng không đủ để chống credential stuffing quy mô lớn. Nếu authentication thực tế do IdP sở hữu, lớp bảo vệ hiệu quả nhất thường phải nằm tại IdP và proxy, không chỉ trong Tomcat.

Một yêu cầu rất quan trọng là không tính lỗi hệ thống thành lỗi người dùng. Nếu LDAP/database down, trả kết quả và metric chỉ rõ sự cố hạ tầng; tránh tăng hàng loạt bộ đếm lockout vì backend không phản hồi.

## 18. Failover và giới hạn trong nhiều Tomcat node

Khi có nhiều Tomcat node sau load balancer:

~~~text
                Load balancer
                 /         \
                v           v
             Node A       Node B
          LockOutRealm  LockOutRealm
          failed count  failed count
                |           |
                +---?---?---+
                (không tự đồng bộ)
~~~

Bộ nhớ đệm theo dõi thất bại của LockOutRealm là trạng thái **local của Realm/JVM**. Nó không tự trở thành distributed counter khi hai node dùng chung user database. Do đó:

- Node A có thể đã khóa username trong khi Node B chưa thấy lịch sử tương ứng.
- Nếu load balancer phân phối lần thử qua nhiều node, ngưỡng hiệu quả trên toàn hệ thống có thể khác.
- Restart hoặc redeploy làm thay đổi vòng đời cache; không coi lockout local là trạng thái bền vững.
- Sticky session không tự giải quyết bài toán. Trước khi login thành công, client cũng có thể chưa có session affinity ổn định.

Nếu yêu cầu là một chính sách nhất quán trên nhiều node, hãy dùng cơ chế được thiết kế ở **authentication service/IdP hoặc distributed rate limiter**, với atomic updates, TTL, kiểm soát race conditions và failover rõ ràng.

Không tự chia sẻ object cache của LockOutRealm qua filesystem, NFS hay sao chép bộ nhớ giữa các node. Đây không phải API cluster state được Tomcat định nghĩa để đồng bộ theo cách đó.

## 19. Restart, redeploy và tính bền vững của lockout

Session persistence và LockOutRealm lockout state là hai cơ chế khác nhau:

- `HttpSession` có thể được lưu qua restart bằng Session Manager phù hợp.
- LockOutRealm dùng trạng thái theo dõi xác thực thất bại trong Realm; không tự có hợp đồng persistence như Session Manager.
- Khi tiến trình hoặc Realm được tạo lại, trạng thái các bộ đếm local có thể không còn.

Do đó, không dùng LockOutRealm như sổ ghi nhận vi phạm lâu dài hoặc điều kiện buộc khóa trên mọi node. Nếu một tài khoản cần khóa do gian lận hoặc vi phạm chính sách, trạng thái khóa có chủ đích nên được lưu tại hệ thống quản lý danh tính có kiểm soát, không chỉ dựa vào bộ đếm temporary failed login.

Cũng cần xét tác động của rolling deployment: một node cũ và node mới có thể có cache lockout khác nhau, kể cả khi cùng đọc một cơ sở dữ liệu người dùng.

## 20. Cảnh báo và ghi log: theo dõi điều gì?

Khi triển khai, nên thu thập các tín hiệu:

| Metric / event | Ý nghĩa | Sử dụng |
|---|---|---|
| Số lần authenticate thất bại | Cường độ thử credential | Phát hiện brute force, credential stuffing |
| Số username khác nhau bị thử | Cardinality danh tính | Phát hiện account spraying hoặc cache churn |
| Số username bị khóa | Ảnh hưởng của policy | Theo dõi lockout DoS và tải support |
| Lỗi backend IAM/LDAP/JDBC | Hạ tầng xác thực có ổn định không? | Tránh kết luận sai rằng user nhập mật khẩu sai |
| Cache eviction/warning | Cache không đủ chứa trạng thái | Kiểm tra cacheSize và traffic pattern |
| Số lần đăng nhập hợp lệ sau mở khóa | Khả năng phục hồi trải nghiệm | Phát hiện người dùng vẫn bị khóa không mong muốn |
| Thời gian phản hồi login p95/p99 | Chất lượng phục vụ | Phân biệt bottleneck xác thực và request latency |

Tomcat có thể ghi warning liên quan đến LockOutRealm trong Catalina logs, nhưng **không nên giả định nó cung cấp đầy đủ các metric như một sản phẩm IAM**. Nếu cần dashboard, có thể tích hợp thêm ở hệ thống authentication/proxy hoặc phân tích log đã được chuẩn hóa.

Log an ninh nên chứa timestamp, loại sự kiện, tên ứng dụng, node, nguồn request tin cậy, correlation ID và mã lý do. Không ghi mật khẩu, Basic Authorization header, cookie phiên, bearer token hoặc thông tin nhạy cảm.

Thông tin username, IP, user agent là dữ liệu có thể nhận dạng người dùng. Cần hạn chế quyền truy cập, thời gian lưu và che/mã hóa theo chính sách tổ chức.

## 21. Reverse proxy và địa chỉ IP thật

Trong triển khai production, Tomcat thường nằm sau Nginx, Apache HTTP Server, CDN hoặc load balancer. Nếu cần rate limit theo IP, phải biết IP mà request thực sự đến từ đâu.

Các header như `X-Forwarded-For` hoặc `Forwarded` do client có thể giả mạo nếu proxy không ghi đè/chuẩn hóa. Không tự lấy phần tử đầu tiên từ header đó rồi coi là IP xác thực. Chỉ tin các header từ proxy có địa chỉ được cấu hình tin cậy, kết hợp cơ chế như `RemoteIpValve` nếu phù hợp với phiên bản Tomcat.

LockOutRealm tự nó quản lý lockout theo username, **không phải thay thế một rate limiter theo IP**. Nếu bổ sung chặn IP ở gateway, hãy xử lý NAT, proxy chain và danh sách trusted proxy để không khóa nhầm nhiều người dùng.

Một cách kiểm chứng là so sánh log request ở edge, gateway và Tomcat với cùng correlation ID; xác định chuỗi IP nào được tin cậy và policy thực sự được áp dụng ở tầng nào.

## 22. Xử lý người dùng bị khóa

Cần quy trình hỗ trợ có kiểm soát:

1. Nhận yêu cầu hỗ trợ qua kênh được xác thực độc lập.
2. Kiểm tra username, thời điểm, số lần thất bại và lịch sử sự kiện.
3. Xác định nguyên nhân: người dùng nhập sai, credential bị lộ, bot attack, phần mềm dùng mật khẩu cũ hay backend lỗi.
4. Nếu cần, hướng dẫn người dùng chờ hết thời gian khóa hoặc xử lý mở khóa theo thao tác admin được hỗ trợ.
5. Đánh giá có cần reset password, thu hồi session, bật MFA hoặc kiểm tra tài khoản khác không.
6. Ghi nhận ai đã mở khóa, lý do và thời điểm.

Tomcat có API quản trị liên quan tới LockOutRealm như thao tác mở khóa username trong implementation của các phiên bản phù hợp. Cách gọi qua JMX/MBean và quyền truy cập phụ thuộc nhánh Tomcat, cấu hình JMX và quy trình quản trị. Không công khai một endpoint HTTP gọi trực tiếp `unlock()` mà không kiểm soát danh tính/role và audit.

**Mở khóa** khác **đặt lại mật khẩu** và khác **thu hồi session**. Không thực hiện tất cả một cách máy móc; cần quyết định dựa trên rủi ro thực tế. Một tài khoản bị tấn công liên tục có thể bị khóa lại ngay sau khi mở nếu không chặn nguồn tấn công.

## 23. Kịch bản thực hành kiểm thử trên staging

Chỉ kiểm thử với tài khoản và hạ tầng được phép; không thử brute-force trên hệ thống công cộng hoặc account production.

### Chuẩn bị

- Cài Tomcat nhánh tương thích với ứng dụng đang học.
- Tạo một user thử nghiệm `demo_user` và một password kiểm thử, gán role `operator`.
- Bật LockOutRealm ở đúng Realm dùng bởi ứng dụng.
- Dùng `failureCount="3"`, `lockOutTime="60"` **chỉ trên staging** để tiết kiệm thao tác thử nghiệm; phục hồi chính sách thật sau bài lab.
- Deploy một WAR có security constraint bảo vệ `/private/*`.
- Bảo đảm URL thử nghiệm đi qua Realm đã cấu hình, không phải Controller tự login.
- Kiểm tra log, thời gian hệ thống và đúng node đã nhận request.

### Kiểm tra hành vi bình thường

Trên localhost, sử dụng `curl` để gọi tài nguyên được bảo vệ:

~~~bash
curl -i --basic --user demo_user \
  http://127.0.0.1:8080/demo/private/status
~~~

Nếu chỉ cung cấp username cho tùy chọn `--user`, curl có thể yêu cầu nhập password tương tác. Không đặt mật khẩu thật vào command line, script, history hoặc log. BASIC chỉ an toàn với HTTPS; lệnh HTTP loopback ở trên chỉ phục vụ phòng thử nghiệm trên máy được kiểm soát.

Với tài khoản có role hợp lệ và password đúng, kết quả có thể là response thành công của endpoint. Nếu thiếu role, request có thể bị từ chối vì authorization ngay cả khi authentication đúng. Vì vậy, cần kiểm tra cả `Principal` và role khi lab.

### Kiểm tra lockout

1. Đảm bảo username không bị khóa từ trước và đang có response thành công với password đúng.
2. Nhập password sai ba lần theo policy lab, trong cùng instance.
3. Ngay sau đó nhập password đúng; xác nhận xác thực vẫn bị từ chối khi tên người dùng còn bị khóa.
4. Ghi thời điểm sự kiện khóa và các log tương ứng.
5. Sau khi hết `lockOutTime`, thử lại password đúng và kiểm tra khả năng login.
6. Thử một username khác để xác nhận policy không vô tình khóa toàn bộ hệ thống.
7. Restart instance trong lab để quan sát trạng thái local của cache.
8. Nếu có hai node, lặp lại theo từng node để thấy cache không tự chia sẻ.

Không chạy vòng lặp gửi hàng nghìn request để “chứng minh” lockout; kiểm thử bằng số lần tối thiểu với một user riêng là đủ. Những phép thử chịu tải hoặc red-team chỉ thực hiện theo quy trình an ninh có phê duyệt và giới hạn cụ thể.

### Kết quả cần ghi lại

| Kiểm tra | Kỳ vọng |
|---|---|
| Password đúng trước lockout | Authentication thành công, nếu user và role đã cấu hình đúng |
| Password sai dưới ngưỡng | Thất bại, bộ đếm được ghi theo username |
| Đủ ngưỡng failureCount | Username vào trạng thái khóa theo policy |
| Password đúng trong thời gian khóa | Không vượt qua lockout |
| Password đúng khi hết thời gian khóa | Có thể xác thực lại theo semantics Realm |
| User khác | Không tự động bị khóa chỉ vì user thứ nhất |
| Node khác | Cache thất bại không tự đồng bộ với node đã thử |
| App tự xác thực riêng | Không được LockOutRealm bảo vệ nếu request không đi qua Realm |

## 24. Bảng xử lý sự cố

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra |
|---|---|---|
| Sai mật khẩu liên tục nhưng không bị khóa | Endpoint login không đi qua Realm, Realm đặt sai cấp hoặc cấu hình chưa reload | Kiểm tra Authenticator, Realm inheritance và phiên bản đang chạy |
| User đăng nhập đúng vẫn bị từ chối sau nhiều lần sai | Đang trong lockOutTime | Kiểm tra log, chính sách và thời điểm |
| User bị khóa ngay dù mới thử một lần | Các lần sai trước vẫn còn trong cache hoặc client tự retry | Kiểm tra audit, browser, mobile app và automation |
| User khác bị ảnh hưởng | Username trùng, chuẩn hóa identity sai hoặc môi trường chia sẻ realm | Kiểm tra policy username và scope Realm |
| Khóa có tác dụng ở Node A nhưng Node B cho login | Cache local, không distributed | Áp dụng policy thống nhất tại IdP/rate limiter |
| Sau restart không còn khóa | Bộ đếm local gắn với JVM/Realm | Không xem LockOutRealm là persistence lâu dài |
| Cảnh báo cache eviction nhiều | cacheSize thấp hoặc attack quét nhiều username | Đo cardinality, áp dụng edge rate limit và sizing có kiểm soát |
| Đăng nhập thất bại hàng loạt khi DB/LDAP lỗi | Sự cố backend bị hiểu thành authentication failure | Kiểm tra health, timeout, logs và phân loại lỗi |
| Nhiều HTTP 403 dù password đúng | User được xác thực nhưng thiếu role | Đọc security constraint và role mapping |
| Log ghi sai IP người dùng | Không xử lý forwarded header từ trusted proxy đúng | Kiểm tra reverse proxy và RemoteIpValve |
| Tài khoản bị khóa liên tục sau khi mở | Bot tiếp tục tấn công hoặc client dùng mật khẩu cũ | Chặn nguồn, cập nhật credential của service và giám sát |
| Login thành công nhưng phiên mất sau request | Vấn đề Session Manager/cookie, không nhất thiết LockOutRealm | Kiểm tra JSESSIONID, Path/Domain, timeout và session persistence |

Khi điều tra, đi theo thứ tự: **client → reverse proxy → Authenticator → LockOutRealm → Realm con → Principal/roles → session → application**. Một login failure có thể có nhiều nguyên nhân ở các bước khác nhau. Không quy tất cả các lỗi 401/403 vào lockout.

## 25. Thiết kế chính sách cho người dùng và tài khoản máy

Một hệ thống có thể có nhiều nhóm đăng nhập:

- **Người dùng tương tác:** có thể nhập sai password, cần hỗ trợ, thông báo rõ ràng nhưng không lộ username hợp lệ.
- **Tài khoản quản trị:** cần kiểm soát chặt, MFA, break-glass và giám sát ưu tiên.
- **Service account:** không nên đăng nhập bằng mật khẩu tĩnh qua BASIC nếu có cơ chế token/certificate tốt hơn; retry lỗi cấu hình có thể tự gây lockout.
- **Tích hợp bên ngoài:** có thể sử dụng IdP, OAuth hoặc API key; LockOutRealm có thể không nằm trên đường xác thực.

Vì vậy, đừng áp một cấu hình ngưỡng duy nhất cho mọi loại danh tính nếu các luồng auth không giống nhau. Chính sách cần xác định:

1. Ai sở hữu credential verification?
2. Đếm thất bại ở đâu, trong thời gian bao lâu và theo khóa nào?
3. Khi bị khóa, ai được mở khóa và bằng kênh gì?
4. Làm thế nào tránh khóa nhầm do retry tự động?
5. Có yêu cầu MFA, password reset hay revocation không?
6. Có cần một chính sách nhất quán trên mọi node và mọi ứng dụng không?

Một chính sách có tài liệu, monitoring và quy trình support thường hữu ích hơn một `failureCount` thấp nhưng không ai biết vì sao người dùng bị khóa.

## 26. Checklist production

**Cấu hình và tích hợp**

- Xác nhận login thực sự đi qua Tomcat Realm; không nhầm với Spring Security hoặc IdP riêng.
- Đặt LockOutRealm ở đúng cấp Engine/Host/Context và bọc Realm con thích hợp.
- Kiểm tra `failureCount`, `lockOutTime`, `cacheSize` và cảnh báo cache theo version Tomcat.
- Kiểm tra username normalization và vai trò của các Realm con.
- Không cấu hình backend password theo dạng rõ; dùng CredentialHandler/password hashing an toàn.
- Test các security constraint, role và phương thức BASIC/FORM tương ứng.

**Bảo vệ an ninh và tính sẵn sàng**

- Giới hạn tốc độ đăng nhập ở proxy/IdP và bật MFA khi phù hợp.
- Tránh policy khiến attacker có thể khóa tài khoản quan trọng dễ dàng.
- Không phân biệt quá chi tiết username không tồn tại/sai password/bị khóa trong phản hồi công khai.
- Dùng HTTPS, cookie Secure/HttpOnly và CSRF protection khi có session.
- Không đặt mật khẩu hoặc token trong log, URL, command line và exception message.
- Có quy trình mở khóa được xác thực và audit.

**Vận hành**

- Theo dõi failed login, lockout, backend outage, eviction và login latency.
- Kiểm thử user thật và tài khoản máy trên staging với ngưỡng nhỏ.
- Kiểm tra kết quả khi restart/redeploy, khi chạy nhiều node hoặc khi proxy thay đổi.
- Xác nhận người dùng bị khóa không bị mất session ngoài ý muốn do các quy tắc khác.
- Định kỳ rà soát policy khi lưu lượng, kiến trúc và hành vi tấn công thay đổi.

## 27. Kết luận

`LockOutRealm` của Tomcat là một lớp bảo vệ hữu ích cho **container-managed authentication**: nó bao bọc Realm xác thực, đếm số lần đăng nhập thất bại theo username và khóa tạm thời khi đạt ngưỡng. Cấu hình những thuộc tính như `failureCount`, `lockOutTime` và `cacheSize` giúp vận hành một chính sách rõ ràng, nhưng không tự xử lý mọi nguy cơ credential stuffing, password spraying và distributed brute force.

Giới hạn thực tế cần nhớ là **cache khóa mang tính local**, không thay thế rate limit phân tán hoặc hệ thống IAM, và có thể bị lạm dụng để khóa tài khoản hợp lệ. Vì vậy, hãy phối hợp LockOutRealm với bảo vệ ở gateway/IdP, MFA, logging phù hợp, chính sách hỗ trợ mở khóa và kiểm thử trên đúng Tomcat/Realm đang chạy. Một hệ thống bảo mật tốt phải đồng thời chống truy cập trái phép và duy trì khả năng đăng nhập cho người dùng hợp lệ.
