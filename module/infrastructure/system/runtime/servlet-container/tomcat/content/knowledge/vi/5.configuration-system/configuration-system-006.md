# tomcat-users.xml và phạm vi sử dụng

`tomcat-users.xml` là file XML có thể dùng làm nguồn khai báo user và role cho cơ chế xác thực của Apache Tomcat. Trong cấu hình mặc định phổ biến, Tomcat công bố file này dưới dạng `UserDatabase` resource, sau đó `UserDatabaseRealm` đọc resource để xác thực danh tính và kiểm tra role. Các ứng dụng như Manager và Host Manager sử dụng role để giới hạn chức năng quản trị.

File này chỉ có tác dụng khi cấu hình Realm và resource tương ứng tham chiếu đến nó. Việc tạo một user trong `tomcat-users.xml` không tự động cấp quyền cho mọi ứng dụng, cũng không biến file thành kho tài khoản nghiệp vụ của ứng dụng Java. Phạm vi áp dụng phụ thuộc vị trí gắn Realm trong cấu trúc Tomcat và các security constraint của web application.

## 1. `tomcat-users.xml` dùng để làm gì?

Tomcat cần xác định hai thông tin khi một người dùng truy cập tài nguyên được bảo vệ:

- **Authentication (xác thực):** người dùng là ai và thông tin xác thực có hợp lệ không?
- **Authorization (phân quyền):** người dùng có role cần thiết để truy cập tài nguyên hoặc thực hiện thao tác đó không?

`tomcat-users.xml` có thể chứa các khai báo `<user>` và `<role>`. Realm sử dụng UserDatabase để tìm user, xác thực credential và trả về các role của user. Thành phần bảo mật của ứng dụng hoặc ứng dụng quản trị sau đó đối chiếu role với chính sách truy cập.

Các trường hợp sử dụng thường gặp:

- Tạo tài khoản có quyền truy cập Tomcat Web Application Manager.
- Tạo tài khoản cho Host Manager để quản lý virtual host.
- Cấp role cho một ứng dụng Java web dùng container-managed security.
- Dùng một nguồn user/role đơn giản trong môi trường phát triển hoặc một instance Tomcat có quy mô nhỏ.

Đây là cơ chế user database dạng file, phù hợp với cấu hình đơn giản. Với hệ thống nhiều máy chủ, cần quản lý tập trung, vòng đời tài khoản, MFA, audit hoặc đồng bộ danh tính, nên cân nhắc LDAP, JDBC Realm, JAAS, SSO hoặc hệ thống IAM phù hợp.

## 2. Vị trí file và mối liên hệ với `CATALINA_BASE`

Trong cấu hình Tomcat thông dụng, file nằm tại:

```text
$CATALINA_BASE/conf/tomcat-users.xml
```

Ví dụ với một instance:

```text
/srv/tomcat/orders/
├── conf/
│   ├── server.xml
│   ├── context.xml
│   └── tomcat-users.xml
├── logs/
├── webapps/
└── ...
```

Đường dẫn mặc định thường được khai báo trong `GlobalNamingResources` với `pathname="conf/tomcat-users.xml"`. Đường dẫn tương đối này được phân giải theo `CATALINA_BASE`. Vì thế, nếu nhiều instance dùng chung `CATALINA_HOME` nhưng có `CATALINA_BASE` riêng, mỗi instance có thể có file user database riêng.

Không nên mặc định file nằm trong `CATALINA_HOME/conf`. Khi kiểm tra một instance đang chạy, hãy xác định đúng `CATALINA_BASE` và xem `pathname` trong cấu hình `UserDatabase` resource.

## 3. Cấu trúc XML: user và role

Một file đơn giản có thể khai báo role trước rồi khai báo user:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<tomcat-users xmlns="http://tomcat.apache.org/xml"
              xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
              xsi:schemaLocation="http://tomcat.apache.org/xml tomcat-users.xsd"
              version="1.0">

    <role rolename="manager-gui" />
    <role rolename="manager-status" />
    <role rolename="APP_SUPPORT" />

    <user username="ops-gui"
          password="CHANGE_ME_USE_A_SECURE_CREDENTIAL"
          roles="manager-gui,manager-status" />

    <user username="support-reader"
          password="CHANGE_ME_USE_A_SECURE_CREDENTIAL"
          roles="APP_SUPPORT" />
</tomcat-users>
```

Đây là ví dụ cấu trúc để học, không phải credential có thể dùng trong production. Hãy thay bằng credential được quản lý an toàn, hạn chế quyền đọc file và cấu hình cơ chế credential phù hợp. Không commit mật khẩu thật vào Git hoặc chia sẻ file này qua kênh không an toàn.

Các phần tử chính:

| Phần tử / thuộc tính | Ý nghĩa |
|---|---|
| `<tomcat-users>` | Phần tử gốc của file user database |
| `<role rolename="..." />` | Khai báo một role có tên xác định |
| `<user>` | Khai báo một tài khoản |
| `username` | Tên đăng nhập |
| `password` | Credential được lưu theo định dạng mà Realm/CredentialHandler cấu hình hỗ trợ |
| `roles` | Danh sách role gán cho user, phân tách bằng dấu phẩy |

Role là chuỗi định danh. Tomcat không tự suy luận rằng `admin`, `operator` hay `readOnly` mang một quyền cố định nào. Quyền thực tế được quyết định bởi ứng dụng hoặc thành phần quản trị yêu cầu role nào trong security constraint của nó.

## 4. Tomcat đọc file qua `UserDatabase` và `UserDatabaseRealm` như thế nào?

Trong cấu hình phổ biến, có hai bước liên kết:

1. `GlobalNamingResources` tạo một resource tên `UserDatabase`, dùng `MemoryUserDatabaseFactory` để đọc dữ liệu XML.
2. `UserDatabaseRealm` tham chiếu resource đó qua thuộc tính `resourceName` và sử dụng user/role trong database khi xác thực.

Ví dụ cấu hình rút gọn trong `conf/server.xml`:

```xml
<Server port="8005" shutdown="SHUTDOWN">

    <GlobalNamingResources>
        <Resource name="UserDatabase"
                  auth="Container"
                  type="org.apache.catalina.UserDatabase"
                  description="User database for Tomcat"
                  factory="org.apache.catalina.users.MemoryUserDatabaseFactory"
                  pathname="conf/tomcat-users.xml" />
    </GlobalNamingResources>

    <Service name="Catalina">
        <Engine name="Catalina" defaultHost="localhost">
            <Realm className="org.apache.catalina.realm.LockOutRealm">
                <Realm className="org.apache.catalina.realm.UserDatabaseRealm"
                       resourceName="UserDatabase" />
            </Realm>

            <Host name="localhost" appBase="webapps">
            </Host>
        </Engine>
    </Service>
</Server>
```

Đây là ví dụ minh họa vị trí và quan hệ giữa các thành phần; hãy giữ các cấu hình Connector, Host, listener và thuộc tính khác phù hợp với instance thực tế khi áp dụng. Không thay toàn bộ `server.xml` production bằng đoạn rút gọn này.

Vai trò của từng thành phần:

- `GlobalNamingResources` khai báo tài nguyên ở phạm vi Server.
- `MemoryUserDatabaseFactory` tạo UserDatabase từ file XML được chỉ định.
- `UserDatabaseRealm` dùng UserDatabase để tìm user và role.
- `LockOutRealm` bao bọc Realm bên trong và có thể khóa tạm thời tài khoản sau nhiều lần xác thực thất bại theo cấu hình của nó.

Tên `UserDatabase` trong `resourceName` phải khớp với tên resource. Nếu resource bị đổi tên mà Realm vẫn tham chiếu tên cũ, Realm không thể khởi tạo đúng nguồn user database.

`UserDatabaseRealm` là một loại Realm. Realm là thành phần xác thực và cung cấp role principal cho container; nó không trực tiếp quyết định toàn bộ giao diện hoặc chức năng mà user được nhìn thấy. Phần ứng dụng vẫn cần khai báo chính sách bảo vệ tài nguyên.

## 5. Phạm vi áp dụng của Realm

Một điểm quan trọng là vị trí gắn Realm quyết định phạm vi ứng dụng sử dụng nó. Trong cấu trúc Tomcat, Realm có thể được cấu hình ở các cấp Container như Engine, Host hoặc Context.

| Vị trí gắn Realm | Phạm vi xác thực thường áp dụng |
|---|---|
| `Engine` | Các Host và Context bên dưới Engine, trừ nơi có cấu hình Realm riêng ghi đè |
| `Host` | Các Context bên dưới Host, trừ Context có Realm riêng |
| `Context` | Chỉ web application tương ứng |

Ví dụ, khi `UserDatabaseRealm` được gắn bên trong `Engine`, các ứng dụng trên những Host thuộc Engine có thể sử dụng cùng nguồn user database theo cơ chế kế thừa Realm. Nếu Realm chỉ gắn trong một Context, nó giới hạn ở ứng dụng đó.

Điều này giải thích vì sao một user có thể xác thực được ở nhiều ứng dụng nhưng chỉ được phép thực hiện một số chức năng nhất định. Realm cung cấp danh tính và role; từng ứng dụng quyết định role nào được chấp nhận cho URL hoặc thao tác của nó.

Một file `tomcat-users.xml` không tự động trở thành nguồn tài khoản cho toàn bộ JVM chỉ vì nó tồn tại trên đĩa. Phải có `UserDatabase` resource và Realm tham chiếu đúng file, đồng thời ứng dụng phải sử dụng container-managed security hoặc cơ chế tích hợp tương ứng.

## 6. Role dành cho Tomcat Manager

Tomcat Web Application Manager là ứng dụng quản trị các web application được triển khai trên một instance. Các role thường gặp:

| Role | Quyền chính |
|---|---|
| `manager-gui` | Truy cập giao diện HTML của Manager |
| `manager-script` | Sử dụng giao diện text/script của Manager |
| `manager-jmx` | Sử dụng giao diện JMX proxy của Manager |
| `manager-status` | Xem trang trạng thái của Manager |

Ví dụ tạo tài khoản chỉ dùng giao diện GUI:

```xml
<role rolename="manager-gui" />
<user username="tomcat-operator"
      password="REPLACE_WITH_SECURE_CREDENTIAL"
      roles="manager-gui" />
```

Tài khoản tự động hóa có thể cần `manager-script` để gọi endpoint text, nhưng nên dùng một tài khoản riêng:

```xml
<role rolename="manager-script" />
<user username="deployment-bot"
      password="REPLACE_WITH_SECRET_FROM_VAULT"
      roles="manager-script" />
```

Không gán `manager-gui` và `manager-script` cho cùng một user. Giao diện GUI có cơ chế bảo vệ CSRF; cấp thêm role script cho cùng danh tính có thể làm suy yếu ranh giới bảo vệ đó. Tách tài khoản GUI và tài khoản tự động hóa giúp giới hạn quyền và audit rõ ràng hơn.

`manager-status` phù hợp với tài khoản chỉ cần xem trạng thái. Không cấp `manager-script` hoặc `manager-jmx` nếu tác vụ không cần các giao diện đó. Quyền Manager rất nhạy cảm vì có thể triển khai, dừng, reload hoặc thao tác lên ứng dụng.

## 7. Role dành cho Host Manager

Host Manager là ứng dụng quản trị virtual host trong Tomcat. Các role phổ biến:

| Role | Quyền chính |
|---|---|
| `admin-gui` | Truy cập giao diện HTML của Host Manager |
| `admin-script` | Sử dụng giao diện text/script của Host Manager |

Ví dụ:

```xml
<role rolename="admin-gui" />
<user username="host-admin"
      password="REPLACE_WITH_SECURE_CREDENTIAL"
      roles="admin-gui" />
```

Nếu cần tự động hóa thao tác Host Manager, hãy tạo tài khoản riêng với `admin-script` và giới hạn nguồn gọi ở mạng quản trị hoặc hệ thống triển khai đáng tin cậy. Không gán đồng thời `admin-gui` và `admin-script` cho cùng tài khoản; giữ ranh giới GUI và script theo hướng dẫn bảo mật của Tomcat.

Các role Manager và Host Manager không thay thế nhau. `manager-gui` không tự cấp quyền quản lý Host Manager; `admin-gui` cũng không tự cấp quyền triển khai ứng dụng trong Manager.

## 8. Sử dụng role trong ứng dụng Java web

Ứng dụng Java web có thể khai báo các role của mình trong `WEB-INF/web.xml` và dùng container-managed security. Realm xác thực user, sau đó container so sánh role của user với yêu cầu trong security constraint.

Ví dụ bảo vệ URL `/admin/*` bằng role `APP_ADMIN`:

```xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Admin area</web-resource-name>
        <url-pattern>/admin/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>APP_ADMIN</role-name>
    </auth-constraint>
</security-constraint>

<login-config>
    <auth-method>BASIC</auth-method>
    <realm-name>Orders Application</realm-name>
</login-config>

<security-role>
    <role-name>APP_ADMIN</role-name>
</security-role>
```

User được khai báo role tương ứng trong `tomcat-users.xml`:

```xml
<role rolename="APP_ADMIN" />
<user username="orders-admin"
      password="REPLACE_WITH_SECURE_CREDENTIAL"
      roles="APP_ADMIN" />
```

Tên role phải khớp chính xác giữa user database và ứng dụng. Nếu ứng dụng yêu cầu `APP_ADMIN` nhưng user chỉ có `ADMIN`, xác thực có thể thành công nhưng authorization vẫn bị từ chối.

Ví dụ dùng BASIC để minh họa cấu hình. BASIC gửi credential trong header được mã hóa theo Base64, không phải mã hóa bảo mật. Chỉ sử dụng qua TLS và cân nhắc FORM hoặc cơ chế xác thực hiện đại theo yêu cầu ứng dụng. Nếu ứng dụng dùng Spring Security với user store riêng, `tomcat-users.xml` không tự động trở thành nguồn user của Spring Security; cần cấu hình tích hợp rõ ràng.

## 9. Credential và bảo vệ mật khẩu

Trong ví dụ XML đơn giản, thuộc tính `password` có thể chứa chuỗi rõ. Đây là rủi ro nếu file bị đọc trái phép, bị đưa vào repository hoặc bị sao lưu không bảo vệ. Cần bảo vệ cả file, thư mục cha, bản sao lưu và quy trình cấp quyền truy cập.

Tomcat Realm hỗ trợ `CredentialHandler` để xác minh credential theo cơ chế được cấu hình, chẳng hạn `MessageDigestCredentialHandler`. Nếu dùng dạng hash, giá trị lưu trong user database phải được tạo theo đúng thuật toán, salt, số vòng lặp và định dạng mà handler yêu cầu. Không thể chỉ bật handler rồi giữ nguyên mật khẩu rõ mà mong Tomcat tự suy ra cách chuyển đổi.

Ví dụ vị trí cấu hình handler trong Realm:

```xml
<Realm className="org.apache.catalina.realm.UserDatabaseRealm"
       resourceName="UserDatabase">
    <CredentialHandler
        className="org.apache.catalina.realm.MessageDigestCredentialHandler"
        algorithm="SHA-256" />
</Realm>
```

Đây là ví dụ cấu hình khái niệm; cần kiểm tra thuộc tính và công cụ tạo credential theo phiên bản Tomcat đang chạy. Một hash nhanh không có salt phù hợp vẫn có thể dễ bị dò ngoại tuyến nếu file bị lộ. Với môi trường production, chọn cơ chế băm mật khẩu có salt và chi phí tính toán phù hợp theo khả năng hỗ trợ của phiên bản, hoặc dùng hệ thống danh tính chuyên dụng.

Không dùng các chuỗi ví dụ như `CHANGE_ME` hoặc `REPLACE_WITH...` làm mật khẩu thật. Không truyền mật khẩu trên command line nếu có thể bị ghi vào process list hoặc audit log. Ưu tiên secret manager, quyền file tối thiểu và quy trình xoay vòng credential.

## 10. Quản lý file và cập nhật user/role

Khi cần thay đổi user hoặc role:

1. Xác định instance và `CATALINA_BASE` thực sự đang chạy.
2. Kiểm tra `UserDatabase` resource đang trỏ đến file nào.
3. Kiểm tra Realm nào đang tham chiếu resource và Realm được gắn ở Engine, Host hay Context.
4. Sao lưu file theo chính sách bảo mật, sau đó chỉnh XML hợp lệ và chỉ cấp role cần thiết.
5. Kiểm tra quyền đọc file của tài khoản chạy Tomcat và quyền ghi nếu cấu hình database cho phép lưu thay đổi.
6. Áp dụng thay đổi theo cơ chế reload/restart và phiên bản Tomcat đang sử dụng; đọc log để xác nhận UserDatabase/Realm đã nạp đúng.
7. Kiểm tra đăng nhập bằng tài khoản được cấp và xác nhận tài khoản không có role ngoài dự kiến.

Không nên giả định mọi chỉnh sửa `tomcat-users.xml` đều được áp dụng ngay lập tức. Hành vi nạp lại và lưu file phụ thuộc loại database, thuộc tính resource, Realm và phiên bản. Nếu không chắc, hãy dùng quy trình reload/restart có kiểm soát trong môi trường phù hợp và xác minh bằng log cùng một bài kiểm tra xác thực thực tế.

Nếu `UserDatabase` được cấu hình ở chế độ có thể ghi, một số thao tác quản trị có thể cập nhật database và lưu lại file. Nếu file hoặc resource được cấu hình chỉ đọc, thao tác sửa user qua giao diện quản trị có thể bị từ chối. Không cấp quyền ghi cho file chỉ để làm cho một thao tác hoạt động mà chưa đánh giá nguy cơ thay đổi tài khoản.

## 11. Phân biệt `tomcat-users.xml` với các nguồn danh tính khác

| Cơ chế | Nguồn danh tính | Phù hợp khi |
|---|---|---|
| `UserDatabaseRealm` | UserDatabase, thường lấy từ `tomcat-users.xml` | Instance đơn giản, số lượng user ít, cần cấu hình file |
| `MemoryRealm` | File XML user được nạp vào bộ nhớ theo cấu hình Realm | Nhu cầu xác thực file đơn giản, không cần UserDatabase resource có thể quản lý |
| `JDBCRealm` | Bảng user/role trong cơ sở dữ liệu quan hệ | Danh tính được quản lý trong database |
| `JNDIRealm` | Directory service như LDAP qua JNDI | Tích hợp danh tính tập trung |
| `JAASRealm` | Cơ chế login module của JAAS | Tổ chức đã có JAAS LoginModule |
| `CombinedRealm` | Kết hợp nhiều Realm | Cần nhiều nguồn xác thực hoặc chính sách dự phòng |

Các Realm có cách cấu hình và khả năng khác nhau. Chọn Realm theo nguồn danh tính và mô hình quản trị; không dùng `tomcat-users.xml` làm giải pháp thay thế LDAP hoặc IAM khi tổ chức cần quản lý tập trung, đồng bộ tài khoản và audit trên nhiều hệ thống.

## 12. Phạm vi và giới hạn khi chạy nhiều instance

Nếu có ba Tomcat instance dùng chung `CATALINA_HOME` nhưng mỗi instance có `CATALINA_BASE` riêng, mỗi instance có thể trỏ tới một `tomcat-users.xml` khác nhau. User `ops-gui` ở instance A không tự xuất hiện ở instance B nếu B dùng file database khác.

Điều này có một số hệ quả:

- Thêm hoặc thu hồi tài khoản phải được thực hiện trên từng nguồn database mà user sử dụng.
- Mật khẩu và role có thể lệch nhau giữa các instance nếu không có quy trình đồng bộ.
- Tài khoản quản trị trên một instance không mặc nhiên quản trị instance khác.
- Nếu cần một danh tính thống nhất trên nhiều instance, nên chuyển sang nguồn xác thực tập trung thay vì sao chép file thủ công không kiểm soát.

Ngay cả khi các instance cùng đọc một file trên filesystem dùng chung, cần đánh giá cơ chế cache, đồng thời ghi, khóa file, quyền truy cập và hành vi lưu database. Không dùng một file chia sẻ làm kho danh tính phân tán nếu chưa có thiết kế và hỗ trợ rõ ràng.

## 13. Lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Manager báo 403 sau khi đăng nhập | User thiếu role `manager-gui` hoặc đang truy cập sai giao diện | Kiểm tra role của user và role yêu cầu trong Manager |
| Manager trả 401 hoặc trình duyệt hỏi mật khẩu liên tục | Sai credential, Realm không nạp user database hoặc request không tới đúng instance | Kiểm tra log Realm, resourceName, pathname, username và instance đích |
| Host Manager báo 403 | Thiếu `admin-gui` hoặc `admin-script` tương ứng | Kiểm tra giao diện đang dùng và role được gán |
| User xác thực được nhưng ứng dụng vẫn trả 403 | Role không khớp security constraint hoặc ứng dụng yêu cầu role khác | So sánh role name trong `web.xml`, user database và cấu hình bảo mật |
| Thay đổi XML gây lỗi khởi động | XML sai cú pháp, sai namespace hoặc file không đọc được | Kiểm tra log parse, quyền file và cấu trúc XML |
| User mới không có hiệu lực | Đang sửa nhầm `CATALINA_BASE`, Realm dùng resource khác hoặc database chưa được nạp lại | Kiểm tra pathname, resourceName, Realm scope và log khởi động |
| Một instance có user nhưng instance khác không có | Mỗi instance dùng một UserDatabase khác nhau | Kiểm tra `CATALINA_BASE` và pathname của từng instance |
| Không cập nhật được user qua công cụ quản trị | UserDatabase chỉ đọc hoặc file không có quyền ghi | Kiểm tra thuộc tính resource, readonly và quyền của service account |

Khi điều tra, phân biệt lỗi xác thực với lỗi phân quyền. HTTP 401 thường liên quan đến danh tính hoặc credential chưa được chấp nhận; HTTP 403 thường cho biết request đã tới ứng dụng nhưng user không có quyền cần thiết hoặc bị một chính sách truy cập từ chối. Mã trạng thái không phải lúc nào cũng đủ để kết luận nguyên nhân; cần đọc log và kiểm tra cấu hình thực tế.

## 14. Nguyên tắc bảo mật khi dùng `tomcat-users.xml`

- Xóa hoặc vô hiệu hóa tài khoản mẫu và credential mặc định trước khi đưa instance vào môi trường dùng thật.
- Chỉ cấp role cụ thể cần thiết; không gán mọi role quản trị cho một tài khoản dùng chung.
- Tách tài khoản GUI, script và giám sát; không dùng chung một credential cho người vận hành và pipeline tự động.
- Giới hạn truy cập Manager và Host Manager bằng mạng quản trị, reverse proxy hoặc RemoteAddrValve/RemoteCIDRValve theo cấu hình phù hợp.
- Dùng HTTPS/TLS cho giao diện quản trị và mọi luồng truyền credential.
- Bảo vệ file XML và backup bằng quyền filesystem tối thiểu; không commit mật khẩu vào Git.
- Cấu hình credential handler và định dạng hash đúng theo phiên bản; kiểm thử xác thực trước khi triển khai rộng.
- Theo dõi log đăng nhập thất bại, khóa tài khoản và thao tác quản trị; xoay vòng credential khi có thay đổi nhân sự hoặc nghi ngờ lộ thông tin.
- Không xem `tomcat-users.xml` là kho tài khoản nghiệp vụ hoặc cơ chế SSO cho toàn tổ chức.

## 15. Tự kiểm tra kiến thức

1. File `tomcat-users.xml` có tồn tại thì Tomcat đã tự động sử dụng nó chưa? Cần những thành phần cấu hình nào để file trở thành nguồn xác thực?
2. `GlobalNamingResources`, `UserDatabase` resource và `UserDatabaseRealm` liên kết với nhau như thế nào?
3. Nếu Realm được gắn ở Engine, phạm vi sử dụng khác gì so với Realm được gắn tại một Context?
4. Vì sao tài khoản dùng `manager-gui` nên tách khỏi tài khoản dùng `manager-script`?
5. User đăng nhập thành công nhưng bị 403 khi vào `/admin/*`. Cần kiểm tra những role và security constraint nào?
6. Ba instance Tomcat có `CATALINA_BASE` riêng. Làm thế nào để biết chúng đang sử dụng cùng hay khác user database?
7. Vì sao lưu mật khẩu rõ trong file XML là rủi ro và cần điều kiện gì khi chuyển sang credential hash?

## 16. Kết luận

`tomcat-users.xml` cung cấp user và role cho UserDatabase được Realm sử dụng. `GlobalNamingResources` có thể công bố file qua resource `UserDatabase`; `UserDatabaseRealm` xác thực user và cung cấp role cho container. Vị trí gắn Realm tại Engine, Host hay Context quyết định phạm vi ứng dụng sử dụng nguồn danh tính. Manager và Host Manager yêu cầu các role quản trị riêng; ứng dụng Java web có thể khai báo role và security constraint riêng. Muốn vận hành an toàn, cần bảo vệ credential, giới hạn quyền, xác minh đúng instance và chuyển sang nguồn xác thực tập trung khi quy mô hoặc yêu cầu quản trị vượt quá khả năng của file XML.
