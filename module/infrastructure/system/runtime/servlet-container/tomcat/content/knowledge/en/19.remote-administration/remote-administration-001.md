# Manager và các thao tác quản lý ứng dụng

Trong Apache Tomcat, **Manager web application** là công cụ quản trị các ứng dụng web đang triển khai trên một Host. Người vận hành có thể dùng giao diện trình duyệt để kiểm tra trạng thái hoặc dùng HTTP API để triển khai WAR, liệt kê ứng dụng, start, stop, reload, undeploy và xem một số thông tin chẩn đoán. Manager rất hữu ích cho quy trình release, nhưng nếu bị lộ quyền truy cập, nó cũng có thể trở thành cửa ngõ triển khai mã tùy ý vào container.

Để sử dụng an toàn, cần hiểu đồng thời **phạm vi quyền của Manager**, **hậu quả từng thao tác** và **cách bảo vệ điểm cuối quản trị**. Ví dụ, lệnh `stop` chỉ dừng Context đang chạy; `undeploy` còn có thể xóa WAR và các thư mục ứng dụng trong `appBase`. Lệnh `reload` khởi động lại web application, nhưng không đồng nghĩa restart toàn bộ JVM Tomcat hay chắc chắn đọc lại một WAR được triển khai trực tiếp từ archive.

Bài học áp dụng cho công tác vận hành Apache Tomcat như servlet container trong ứng dụng web Java, đặc biệt khi triển khai, giám sát, xử lý sự cố và tự động hóa release cho môi trường production.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt Manager web application với `Manager` quản lý `HttpSession` và Host Manager.
- Truy cập đúng các giao diện `/manager/html`, `/manager/text`, `/manager/status` và `/manager/jmxproxy`.
- Giải thích bốn role `manager-gui`, `manager-script`, `manager-jmx`, `manager-status` và vấn đề CSRF.
- Giới hạn truy cập Manager bằng HTTPS, VPN/private network, `RemoteCIDRValve` và quyền tài khoản tối thiểu.
- Thực hiện an toàn các thao tác list, deploy, reload, start, stop và undeploy; biết trường hợp cần restart Tomcat.
- Hiểu tham số `path`, `version`, `update`, `war` và cơ chế parallel deployment.
- Theo dõi số session và các chức năng chẩn đoán TLS, thread, JVM; nhận ra thao tác có rủi ro.
- Thiết kế pipeline deploy WAR có xác minh, health check, rollback và audit.
- Chẩn đoán lỗi 401/403/404, `FAIL`, xung đột Context, sự cố WAR/classloader và lỗi kết nối quản trị.

## 1. Manager web application nằm ở đâu?

Một bản cài Tomcat thông thường có ứng dụng Manager dưới Context path `/manager`, nếu bản phân phối không loại bỏ ứng dụng này. Manager chạy **bên trong chính Tomcat**, sử dụng quyền quản lý Host/Context được container cấp để thực hiện thao tác. Đây không phải một REST API nghiệp vụ của WAR do bạn phát triển.

```text
Administrator / CI runner
          |
          | HTTPS qua private network, VPN hoặc bastion
          v
Reverse proxy / Firewall / Access control
          |
          v
Tomcat HTTP(S) Connector
          |
          v
Host: app.internal.example.test
          |
          +-- Context /manager
          |      |
          |      +-- HTML, text, status, JMX proxy
          |      +-- Manager servlet -> quản trị Context
          |
          +-- Context /catalog      (WAR ứng dụng)
          +-- Context /reports      (WAR ứng dụng)
          +-- Context /admin-api    (WAR ứng dụng)
```

Manager được gắn với **Host chứa nó**. Nếu Tomcat chạy nhiều virtual Host, một Manager ở Host A không mặc nhiên quản lý ứng dụng trên Host B. Việc cài Manager cho Host bổ sung phải được cấu hình riêng và chỉ thực hiện khi cần.

### 1.1. Ba khái niệm rất dễ nhầm

| Tên | Chức năng | Ví dụ |
|---|---|---|
| **Manager web application** | Quản trị triển khai và trạng thái các web application | `/manager/html`, `/manager/text/list` |
| **Catalina Session Manager** | Quản lý `HttpSession` của từng Context | `StandardManager`, `PersistentManager`, `DeltaManager` |
| **Host Manager web application** | Quản lý virtual Host của Tomcat | `/host-manager/html`, role `admin-gui` |

Không dùng role `manager-script` để thay thế role của Host Manager. Manager cũng không phải công cụ quản trị hệ điều hành, không phải cửa sổ shell của máy chủ và không trực tiếp thay thế việc restart JVM khi thay cấu hình cấp Server/Service/Connector.

## 2. Bốn giao diện của ứng dụng Manager

Tomcat chia Manager theo giao diện và nhu cầu sử dụng:

| Đường dẫn mặc định | Mục đích | Người dùng phù hợp |
|---|---|---|
| `/manager/html` | Giao diện HTML để xem và thao tác ứng dụng | Người vận hành có quyền GUI |
| `/manager/text/*` | HTTP text API, phản hồi đơn giản cho script | CI/CD hoặc automation được cấp quyền deploy |
| `/manager/status`, `/manager/status/all` | Thông tin JVM, bộ nhớ, Connector và thread | Giám sát hoặc người vận hành chỉ đọc |
| `/manager/jmxproxy/*` | Proxy tới JMX/MBean có thể đọc **và thay đổi** nội bộ | Quản trị viên rất tin cậy, môi trường được cô lập |

Ví dụ URL khi chạy nội bộ ở cổng 8443:

```text
https://localhost:8443/manager/html
https://localhost:8443/manager/text/list
https://localhost:8443/manager/status
https://localhost:8443/manager/jmxproxy/
```

Đường dẫn có thể khác nếu ứng dụng Manager được triển khai dưới Context khác; không giả định Manager luôn có sẵn trong một Tomcat nhúng (embedded) hoặc bản phân phối đã harden. Có những môi trường production chủ động **không triển khai** Manager và chỉ deploy WAR qua pipeline/công cụ hạ tầng riêng.

### 2.1. Manager không giống một API CRUD thông thường

Text API của Tomcat có những lệnh dùng HTTP **GET** nhưng lại làm thay đổi trạng thái, chẳng hạn `/start`, `/stop`, `/reload` và `/undeploy`. Đây là đặc điểm giao diện quản trị của Tomcat, **không phải lời khuyên thiết kế REST**. Không để crawler, trình duyệt, proxy cache hoặc một trang không tin cậy tự do gọi những URL đó.

Vì text và JMX proxy **không có mức chống CSRF như giao diện HTML**, chỉ cho tài khoản automation dùng các endpoint này từ môi trường quản trị được kiểm soát.

## 3. Phân quyền truy cập Manager

Một bản cài mặc định thường **không cấp role manager-xxx cho tài khoản nào** trong `$CATALINA_BASE/conf/tomcat-users.xml`. Dù URL Manager tồn tại, người dùng vẫn phải được xác thực và có role phù hợp.

| Role | Quyền cho phép | Khuyến nghị |
|---|---|---|
| `manager-gui` | Giao diện HTML và trang status | Dùng cho người vận hành trực tiếp |
| `manager-status` | Chỉ trang thông tin status | Dùng cho nhu cầu đọc/giám sát, nếu thật sự cần |
| `manager-script` | Text API và trang status | Dành riêng cho CI runner/service account |
| `manager-jmx` | JMX proxy và status | Quyền rất mạnh, hạn chế tối đa |

**Không gộp `manager-gui` với `manager-script` hoặc `manager-jmx` trên cùng một tài khoản.** Tài liệu Tomcat khuyến cáo tách các role này vì giao diện HTML có biện pháp bảo vệ CSRF trong khi text/JMX không thể được bảo vệ theo cách tương đương. Nếu người dùng đăng nhập vào text/JMX bằng trình duyệt, session/credential của trình duyệt có thể tạo rủi ro khi truy cập trang khác.

### 3.1. Ví dụ tài khoản riêng cho lab

Ví dụ trong `$CATALINA_BASE/conf/tomcat-users.xml` khi Realm đang dùng UserDatabase/MemoryUserDatabase:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<tomcat-users>
    <role rolename="manager-gui" />
    <role rolename="manager-script" />
    <role rolename="manager-status" />

    <user username="lab-operator"
          password="REPLACE_WITH_VALID_HASH"
          roles="manager-gui" />

    <user username="lab-deployer"
          password="REPLACE_WITH_VALID_HASH"
          roles="manager-script" />

    <user username="lab-observer"
          password="REPLACE_WITH_VALID_HASH"
          roles="manager-status" />
</tomcat-users>
```

Các chuỗi `REPLACE_WITH_VALID_HASH` **không phải credential dùng được**. Hash phải được tạo và xác minh theo `CredentialHandler` mà Realm thực tế sử dụng. Đừng thay đổi thuật toán/hash của Realm mà không có kế hoạch migration. Trong production nên dùng tài khoản danh định hoặc service account riêng, secret manager và cơ chế rotation/thu hồi theo chính sách.

Nếu Tomcat dùng `DataSourceRealm` hoặc `JNDIRealm`, user/role nằm trong DB/LDAP chứ không nhất thiết ở `tomcat-users.xml`. Vẫn phải cấp đúng role `manager-xxx` và xác minh Realm mà Context `/manager` thực sự sử dụng.

### 3.2. 401 khác 403

- **401 Unauthorized**: chưa cung cấp credential hoặc credential không hợp lệ; Manager thường dùng HTTP BASIC challenge.
- **403 Forbidden**: danh tính đã xác thực nhưng không có role đúng, hoặc truy cập bị chặn bởi Valve/điều kiện bảo mật.
- **404 Not Found**: có thể không có ứng dụng Manager, sai Host/Context path, hoặc ứng dụng đích đã dừng.

Không cố “sửa” 403 bằng cách cấp toàn bộ role cho một user. Kiểm tra log và từng lớp kiểm soát IP, Realm, role, Connector/proxy trước khi đổi quyền.

## 4. Khóa truy cập ở lớp mạng trước khi mở Manager

Một quản trị API cho phép deploy WAR có khả năng dẫn tới thực thi code trong JVM Tomcat. Vì vậy, **không expose `/manager` trực tiếp ra Internet công cộng**. Cách bố trí thực tế nên là private interface, VPN, bastion hoặc management reverse proxy đã được xác thực, cộng thêm firewall/allowlist và TLS.

```text
Internet
   |
   +--> Public load balancer --> /catalog (ứng dụng công khai)
   |
   X   /manager  (không public route)

Admin VPN / CI subnet
   |
   +--> Management proxy --> TLS --> /manager
                         (IP allowlist + authentication)
```

Không dùng đường dẫn URL khó đoán để thay thế kiểm soát truy cập. Reverse proxy/WAF có thể tăng một lớp phòng vệ, nhưng role của Tomcat và IP allowlist vẫn cần được duy trì.

### 4.1. Giới hạn địa chỉ bằng RemoteCIDRValve

Đối với Context của Manager, tài liệu Tomcat minh họa:

```xml
<Context privileged="true">
    <Valve className="org.apache.catalina.valves.RemoteCIDRValve"
           allow="127.0.0.0/8,::1/128" />
</Context>
```

Chèn `Valve` này vào **Context descriptor Manager đang được dùng thực tế** (có thể nằm trong `META-INF/context.xml` của ứng dụng hoặc `$CATALINA_BASE/conf/Catalina/localhost/manager.xml` tùy cách đóng gói). Không thay thế cả descriptor có sẵn nếu nó còn cấu hình chống CSRF/cookie/session hoặc thuộc tính cần thiết khác.

Ví dụ chỉ cho phép loopback. Trong hạ tầng quản trị từ xa, hãy duy trì mạng riêng hoặc proxy tin cậy thay vì sửa allowlist thành `0.0.0.0/0`. Khi proxy đứng trước Tomcat, cần biết IP thực tế mà `RemoteCIDRValve` thấy là IP proxy hay IP client; nếu dùng `RemoteIpValve`/`X-Forwarded-For` thì chỉ tin header do proxy đã xác thực phát sinh. Đánh giá cấu hình thực tế trước khi nới allowlist.

### 4.2. HTTPS và HTTP BASIC

Manager text API dùng BASIC authentication. BASIC truyền credential ở dạng có thể giải mã từ header; chỉ dựa vào Base64 không bảo vệ mật khẩu. Dùng **HTTPS với xác minh certificate** từ client tới endpoint quản trị và mã hóa/mạng tin cậy trên mọi hop chứa header credential.

Không dùng `curl -k`, tắt certificate verification hoặc truyền tên/mật khẩu trong URL ở production. Không log `Authorization` header, cookie quản trị, secret hoặc toàn bộ response JMX chứa thông tin nhạy cảm.

### 4.3. Cần xóa Manager khỏi production không?

Nếu đội vận hành **không cần quản trị bằng Manager**, không triển khai web application Manager vào instance đó là cách giảm bề mặt tấn công. Nếu pipeline cần dùng Manager, chỉ cài trên Host/instance quản trị phù hợp và giới hạn quyền. Quyết định theo operational requirements, không phải dựa trên việc Tomcat có kèm ứng dụng Manager sẵn.

## 5. Giao diện HTML: quản trị thủ công

Mở địa chỉ nội bộ đã được phép, ví dụ:

```text
https://admin.internal.example.test/manager/html
```

Sau khi xác thực bằng tài khoản `manager-gui`, giao diện thường hiển thị các ứng dụng trong Host cùng trạng thái đang chạy, số session và các thao tác quản trị:

- Xem `Context path`, trạng thái chạy/dừng và session count.
- Chọn `Start`, `Stop`, `Reload` cho ứng dụng phù hợp.
- Deploy WAR từ máy quản trị hoặc từ nguồn đã được chuẩn bị theo chế độ mà Manager hỗ trợ.
- Undeploy ứng dụng; có thể xóa artifact trong `appBase`.
- Xem thông tin server/status và một số chức năng chẩn đoán.

Trước khi bấm thao tác tác động trạng thái, xác nhận **Host**, **Context path**, **phiên bản ứng dụng** và môi trường (lab/staging/production). Một lần click nhầm `Undeploy` khác xa `Stop`: nó có thể xóa WAR và thư mục triển khai.

Giao diện HTML có biện pháp CSRF chuyên dụng, nhưng không nên coi đây là quyền truy cập an toàn nếu tài khoản bị chia sẻ, máy trạm bị xâm nhập hoặc đường truyền không được bảo vệ.

## 6. Text API: giao diện cho script và CI/CD

Text API dùng các URL dưới `/manager/text`. Các thao tác thông thường trả nội dung văn bản bắt đầu bằng `OK -` khi thành công hoặc `FAIL -` khi lỗi:

```text
OK - Listed applications for virtual host localhost
/catalog:running:12:catalog
/reports:stopped:0:reports
/:running:4:ROOT
```

Hoặc:

```text
FAIL - Application already exists at path /catalog
```

**Tự động hóa phải kiểm tra cả HTTP status và nội dung kết quả**, không chỉ đánh giá `curl` exit code bằng 0. Nhiều lỗi thuộc nghiệp vụ Manager được mô tả bằng dòng `FAIL -` trong phần body. Tránh parse output bằng giả định mọi phiên bản đều có cùng định dạng chi tiết; dựa trên prefix thành công/thất bại và kiểm thử bản Tomcat đích.

### 6.1. Các tham số chung

| Tham số | Ý nghĩa | Lưu ý |
|---|---|---|
| `path` | Context path có dấu `/` ở đầu | ROOT application dùng `path=/` |
| `version` | Phiên bản cho parallel deployment | Kết hợp `path` và `version` xác định duy nhất Context có version |
| `war` | WAR hoặc thư mục triển khai trên filesystem của Tomcat, tùy biến thể deploy | Một đường dẫn `file:` là **đường dẫn trên server**, không phải client |
| `config` | URL descriptor Context XML dùng cho một số kiểu deploy | Quyền mạnh; cần kiểm soát nguồn XML |
| `update=true` | Thay thế ứng dụng đang có thông qua undeploy/deploy | Có thể gây downtime/mất session; không phải rollback tự động |
| `tag` | Nhãn cho artifact được deploy qua chức năng có hỗ trợ tag | Phục vụ deploy lại từ bản WAR Manager đã lưu, phụ thuộc nơi lưu |

Không truyền Context path tự do từ input người dùng không tin cậy vào pipeline deploy. Validate allowlist path/Host/version; tránh để automation thao tác nhầm `/`, `/manager` hoặc ứng dụng khác.

### 6.2. Cách xác thực từ dòng lệnh

Trong lab với cổng TLS hợp lệ:

```bash
# curl sẽ hỏi mật khẩu nếu chỉ truyền username và có terminal.
curl --basic --user lab-deployer \
  "https://localhost:8443/manager/text/list"
```

Trong CI/CD không tương tác, lấy secret từ vault/secret manager qua cơ chế runner đã hỗ trợ, hoặc dùng file `.netrc` tạm có permission phù hợp do pipeline tạo. **Không** đưa mật khẩu vào shell history, URL, source code, log build hoặc các biến được in ra bởi `set -x`.

Các ví dụ có thao tác thay đổi trạng thái trong bài này **chỉ để học hoặc chạy trong môi trường được phê duyệt**; chúng không được thực thi khi soạn bài.

## 7. Những lệnh đọc thông tin trước khi triển khai

Điều kiện đầu tiên của một release là biết đích deploy hiện ở trạng thái nào.

### 7.1. Liệt kê Context

```bash
curl --basic --user lab-deployer \
  "https://localhost:8443/manager/text/list"
```

Ví dụ response:

```text
OK - Listed applications for virtual host localhost
/catalog:running:12:catalog
/reports:stopped:0:reports
/manager:running:1:manager
/:running:0:ROOT
```

Mỗi dòng gồm Context path, trạng thái `running`/`stopped`, số active sessions và tên hiển thị của ứng dụng; định dạng/version cụ thể có thể thay đổi ở parallel deployment.

### 7.2. Server info và status

```bash
# Text API: version Tomcat, JVM và hệ điều hành.
curl --basic --user lab-deployer \
  "https://localhost:8443/manager/text/serverinfo"

# Status endpoint: thông tin server, connector, memory và thread.
# Tài khoản chỉ có manager-status có thể dùng chức năng này.
curl --basic --user lab-observer \
  "https://localhost:8443/manager/status?JSON=true"
```

`/manager/status` còn có dạng HTML, XML hoặc JSON tùy tham số/phiên bản. Endpoint hiển thị dữ liệu vận hành có thể nhạy cảm; chỉ cung cấp cho mạng/công cụ giám sát đã được cấp quyền. Không mở status công khai chỉ vì nó không trực tiếp deploy WAR.

### 7.3. Liệt kê Global JNDI Resources

```text
/manager/text/resources
/manager/text/resources?type=javax.sql.DataSource
```

Lệnh liệt kê resource JNDI cấp global phù hợp với kiểu được yêu cầu. Nó hữu ích khi kiểm tra DataSource/Realm nhưng **không** thay thế kiểm tra datasource được ứng dụng nhìn thấy qua `ResourceLink`. Cũng không nên hiển thị danh sách resource nội bộ cho mọi account giám sát.

## 8. Deploy WAR từ máy quản trị bằng HTTP PUT

Đây là tính năng quan trọng nhất của Manager text API. Client gửi bytes của WAR qua **HTTP PUT**, Manager cài artifact vào `appBase` của Host và khởi động Context.

Ví dụ với WAR đã được build và kiểm tra:

```bash
# CHỈ LAB/STAGING. Không chạy nếu context /catalog đã có
# và chưa có phương án xử lý hiện trạng.
curl --basic --user lab-deployer \
  --upload-file ./catalog.war \
  "https://localhost:8443/manager/text/deploy?path=/catalog"
```

`curl --upload-file` mặc định dùng HTTP PUT. Nếu deploy thành công, body thường có dạng:

```text
OK - Deployed application at context path /catalog
```

Nếu `/catalog` đã tồn tại, deploy không có `update=true` thường trả `FAIL`. Không tự động undeploy ứng dụng cũ ngay lập tức để vượt lỗi. Trước khi thay thế bản đang chạy, phải quyết định cách giữ session, chuẩn bị rollback, theo dõi request và thời gian downtime chấp nhận được.

### 8.1. Phân biệt local path và remote upload

| Cách | Request | WAR nằm ở đâu? |
|---|---|---|
| Remote upload | HTTP `PUT /manager/text/deploy?path=/catalog` với WAR bytes | Trên **máy chạy curl** rồi tải lên Tomcat |
| Server-local deploy | HTTP `GET /manager/text/deploy?war=file:/.../catalog.war` | Trên **filesystem của máy chạy Tomcat** |
| Deploy theo Context XML | HTTP GET với `config=file:/.../context.xml` | Descriptor nằm trên máy Tomcat |
| Deploy từ `appBase` | HTTP GET với `war` tương đối hoặc tên WAR được hỗ trợ | Artifact đã ở Host appBase |

Các biến thể GET trên có thể **thay đổi cấu hình/triển khai**, không phải truy vấn chỉ đọc. Đặc biệt, cho phép deploy từ file URL bên ngoài `appBase` có thể tăng quyền truy cập filesystem của tài khoản Tomcat. Thuộc tính Host `deployXML` và cấu hình nguồn triển khai cần được đánh giá bảo mật.

### 8.2. Những việc cần kiểm tra trước PUT

1. WAR có checksum/nguồn build được xác minh, không lấy artifact không rõ nguồn.
2. WAR phù hợp Tomcat/JDK: Tomcat 9 dùng `javax.servlet`, Tomcat 10+ dùng `jakarta.servlet`.
3. Context path đúng và chưa có bản đang chạy ngoài dự tính.
4. Các dependency trong `WEB-INF/lib`/`WEB-INF/classes` và `WEB-INF/web.xml` đúng chuẩn.
5. Secret, JNDI, database schema và environment configuration đã sẵn sàng.
6. Có bản artifact cũ, release tag, change record và quy trình rollback.
7. CI runner có quyền `manager-script` nhưng không có `manager-jmx` hoặc `manager-gui`.

## 9. Thay thế ứng dụng với update=true

`update=true` cho phép deploy mới thay thế Context đang tồn tại:

```bash
# CÓ THỂ GÂY DOWNTIME VÀ LÀM MẤT SESSION.
# Chỉ chạy khi đã được phê duyệt trong môi trường đúng.
curl --basic --user lab-deployer \
  --upload-file ./catalog-v2.war \
  "https://localhost:8443/manager/text/deploy?path=/catalog&update=true"
```

Theo Manager How-To, khi chọn `update=true`, ứng dụng cũ có thể được **undeploy trước** khi cài bản mới. Vì vậy:

- Không coi đây là rolling update không gián đoạn.
- Session trong RAM của phiên cũ có thể mất; còn persistent/distributed session phải được kiểm thử về serialization và compatibility.
- Artifact cũ có thể bị xóa khỏi `appBase`; bản dự phòng phải nằm ngoài đường dẫn bị thao tác.
- Nếu deploy mới thất bại, bạn có thể phải chủ động triển khai lại bản trước.
- Không đặt file uploads hoặc dữ liệu lâu dài của người dùng trong thư mục sẽ bị undeploy.

Với hệ thống yêu cầu liên tục, ưu tiên release có canary/blue-green, load balancer và nhiều instance, hoặc cân nhắc parallel deployment của Tomcat trong phạm vi nó thực sự hỗ trợ.

## 10. Parallel deployment: nhiều phiên bản cùng Context path

Tomcat hỗ trợ **parallel deployment**: nhiều phiên bản của cùng Context path được triển khai song song. Quy ước tên WAR gồm hai dấu thăng `##`:

```text
catalog##20261128-01.war
catalog##20261128-02.war
```

Ví dụ text API:

```bash
# Deploy một phiên bản cụ thể của /catalog
curl --basic --user lab-deployer \
  --upload-file ./catalog-v2.war \
  "https://localhost:8443/manager/text/deploy?path=/catalog&version=20261128-02"
```

Khi `path=/catalog` và `version=20261128-02`, tên Context kết hợp tương ứng là `catalog##20261128-02` theo quy tắc đặt tên của Tomcat. Ở triển khai theo hướng chuẩn, request mới có thể được chọn vào bản mới hơn, trong khi request còn mang session ID của bản cũ có thể tiếp tục ở version cũ cho đến khi session đó kết thúc.

**Đây không phải giải pháp tự động bảo đảm zero-downtime**:

- Server phải có đủ bộ nhớ/CPU để chạy song song nhiều classloader và session manager.
- Hai phiên bản có thể tương tác cùng DB; migration schema phải tương thích trước/sau.
- Không đảm bảo mọi request đang chờ/connection đều được chuyển tiếp liền mạch.
- Phải quan sát số session ở từng version và chỉ gỡ bản cũ sau khi có quyết định drain/expire.
- Cần quy ước rollback: chuyển traffic/phiên mới, kiểm thử lại rồi dọn phiên bản không còn cần.

Khi dùng parallel deployment, nhiều thao tác Manager cần cả `path` **và** `version` để chọn đúng version; chỉ truyền path có thể mơ hồ hoặc tác động sai bản. Luôn xác nhận kết quả `/manager/text/list` trước khi stop/undeploy.

## 11. So sánh reload, start, stop và undeploy

Đây là phần quan trọng nhất để tránh xóa nhầm artifact.

| Thao tác | Đường dẫn text API | Hệ quả | Mức rủi ro |
|---|---|---|---|
| `list` | `/list` | Đọc trạng thái các Context | Thấp, nhưng có thể lộ metadata |
| `reload` | `/reload?path=/catalog` | Dừng và khởi tạo lại webapp/Context để đọc class/config phù hợp | Trung bình–cao; có gián đoạn |
| `stop` | `/stop?path=/catalog` | Dừng Context, **giữ artifact đã deploy** | Cao; người dùng nhận lỗi 404 khi app dừng |
| `start` | `/start?path=/catalog` | Chạy lại Context đã dừng | Trung bình; startup có thể thất bại |
| `undeploy` | `/undeploy?path=/catalog` | Gỡ Context **và có thể xóa WAR, directory, Context XML** trong appBase/xmlBase | **Rất cao, phá hủy artifact** |
| `deploy update` | `/deploy?path=/catalog&update=true` | Gỡ bản cũ rồi cài bản mới theo quy tắc Manager | Rất cao nếu không có rollback |

### 11.1. Reload là gì?

```bash
# LAB: yêu cầu Context /catalog reload.
curl --basic --user lab-deployer \
  "https://localhost:8443/manager/text/reload?path=/catalog"
```

`reload` thường hữu ích khi ứng dụng đã deploy ở dạng **thư mục giải nén** và bạn thay file trong `WEB-INF/classes` hoặc `WEB-INF/lib`. Tomcat sẽ stop/start vòng đời webapp, tạo classloader mới phù hợp và chạy lại các callback lifecycle. Thread/pool do app tạo phải dọn đúng trong `contextDestroyed` và hook tương đương.

**Cảnh báo:** Manager How-To nói rằng reload để lấy thay đổi class/`web.xml` **không được hỗ trợ khi webapp được deploy trực tiếp từ WAR mà không giải nén**. Trong trường hợp đó cần deploy lại WAR hoặc dùng `update` thích hợp. Reload cũng không tự đọc lại `server.xml` hay làm mới class đã nạp bởi Common loader của Tomcat.

### 11.2. Stop/start có làm mất session không?

`stop` khiến ứng dụng không còn nhận request; Manager How-To mô tả client có thể nhận **404** khi Context đang stopped. Khi start lại, session có được phục hồi không còn tùy `StandardManager`/`PersistentManager`, cấu hình persistence, khả năng serialize và vòng đời thực tế. Không mặc định stop/start bảo toàn session.

Ví dụ:

```bash
# Chỉ thực hiện trong khung bảo trì đã duyệt.
curl --basic --user lab-deployer \
  "https://localhost:8443/manager/text/stop?path=/catalog"

# Sau khi kiểm tra điều kiện phục vụ trở lại.
curl --basic --user lab-deployer \
  "https://localhost:8443/manager/text/start?path=/catalog"
```

### 11.3. Undeploy nguy hiểm hơn stop

```bash
# DESTRUCTIVE: minh họa, KHÔNG tự chạy trên máy thật.
curl --basic --user lab-deployer \
  "https://localhost:8443/manager/text/undeploy?path=/catalog"
```

Theo tài liệu Tomcat, `undeploy` có thể xóa các artifact nằm trong Host `appBase`, gồm WAR, thư mục giải nén và descriptor XML tương ứng trong `xmlBase`. Nếu thư mục webapp chứa dữ liệu được viết trực tiếp bởi ứng dụng, dữ liệu đó có thể mất. **Không** dùng `undeploy` chỉ để ngăn truy cập tạm thời; dùng `stop` nếu mục tiêu chỉ là cho ứng dụng ngừng phục vụ.

Với Context lấy `docBase` bên ngoài `appBase`, quy tắc xóa có khác; vẫn phải xác định deployment model cụ thể trước khi thực hiện. Hãy giữ backup không nằm trong vùng Manager có thể xóa.

## 12. Quản lý phiên làm việc qua Manager

Manager có thể xem số session và thống kê timeout của một ứng dụng:

```bash
curl --basic --user lab-deployer \
  "https://localhost:8443/manager/text/sessions?path=/catalog"
```

Nội dung thường báo default session inactive interval và phân bố session theo khoảng idle. Điều này giúp quyết định thời điểm dọn version cũ trong parallel deployment hoặc đánh giá ảnh hưởng khi stop/reload.

### 12.1. Expire session theo thời gian idle

```text
/manager/text/expire?path=/catalog&idle=30
```

Tham số `idle=30` nghĩa là expire những session không hoạt động lâu hơn 30 phút theo semantics Manager. **`idle=0` có thể expire tất cả session** của Context, khiến người dùng bị logout hoặc mất state. Đây là thao tác thay đổi trạng thái cần được phê duyệt.

Theo Manager How-To, `/sessions` và `/expire` dùng chung chức năng thống kê/expire; khác biệt quan trọng là **sự hiện diện của tham số `idle`**. Đừng thêm `idle=0` chỉ để xem thống kê. Việc expire không thay thế việc logout/token revocation của hệ thống identity khác.

### 12.2. Không đồng nhất session với người dùng online

Một người có thể có nhiều phiên trên nhiều thiết bị, một phiên có thể chưa xác thực, và cluster có thể tạo bản sao. Số active sessions là tín hiệu vận hành chứ không phải con số người dùng đang online chính xác.

## 13. Chẩn đoán bổ sung từ text API

Manager cung cấp một số endpoint chẩn đoán hữu ích:

| Endpoint | Mục đích | Cảnh báo |
|---|---|---|
| `/manager/text/serverinfo` | Version Tomcat/OS/JVM | Metadata hệ thống nhạy cảm |
| `/manager/text/resources` | Global JNDI resources | Không lộ thông tin cấu hình cho user thường |
| `/manager/text/threaddump` | Lấy thread dump | Output lớn, chứa tên class/stack nội bộ |
| `/manager/text/vminfo` | Thông tin VM | Có thể lộ environment/properties |
| `/manager/text/sslConnectorCiphers` | Cipher TLS cấu hình | Đối chiếu version và cipher policy |
| `/manager/text/sslConnectorCerts` | Certificate chain đang cấu hình | Hữu ích khi chuẩn bị rotate cert |
| `/manager/text/sslConnectorTrustedCerts` | Certificate dùng cho trust | Kiểm tra mTLS/trust chain |
| `/manager/text/sslReload` | Reload file TLS certificate/key | **Thay đổi trạng thái**, không parse lại `server.xml` |
| `/manager/text/findleaks` | Tìm dấu hiệu webapp classloader leak | **Kích hoạt full GC**, có thể ảnh hưởng latency |

Không để CI gọi `findleaks` theo lịch mặc định trong production; full GC có thể gây ngưng phục vụ tùy heap/JVM. Kết quả chỉ là dấu hiệu, cần xác minh bằng profiler/heap analysis và GC roots. Lệnh `sslReload` chỉ reload các TLS configuration files phù hợp sau khi chứng chỉ đã được cập nhật; không làm Tomcat đọc lại mọi thuộc tính trong `server.xml`.

### 13.1. Save configuration cũng là thao tác nhạy cảm

`/manager/text/save` có thể yêu cầu ghi lại cấu hình server hoặc Context nếu StoreConfig MBean/`StoreConfigLifecycleListener` đã được thiết lập. Nó **có thể sửa file cấu hình** và tạo backup theo cách Tomcat hỗ trợ. Không coi đây là nút “lưu tiến độ” vô hại. Trong hệ thống quản lý cấu hình bằng Git/IaC, hãy ưu tiên sửa nguồn chính thức, review rồi triển khai lại, tránh thay đổi cấu hình ngoài quy trình.

## 14. JMX Proxy: quyền truy cập rất mạnh

`/manager/jmxproxy` cung cấp giao diện HTTP tới MBean/JMX. Nó có thể đọc trạng thái, gọi operation và sửa thuộc tính nội bộ nếu MBean cho phép. Tài liệu Tomcat mô tả quyền này tương đương mức quản trị rất cao.

Không cấp `manager-jmx` cho account triển khai thông thường. Nếu cần monitoring qua JMX, cân nhắc phương án **read-only hoặc export metric có phạm vi rõ ràng**, bảo vệ network và secret, thay vì mở JMX proxy rộng rãi. Một MBean có thể thay đổi cấu hình, kích hoạt GC hoặc thao tác nội bộ ngoài phạm vi một Context.

Đặc biệt, Manager JMX proxy là **HTTP endpoint của webapp**, không phải cổng remote JMX/RMI của JVM. Mở JMX/RMI riêng là một chủ đề bảo mật khác, cần TLS/auth/firewall riêng.

## 15. Quy trình CI/CD sử dụng Manager text API an toàn

Một pipeline tốt không dừng ở việc nhận chữ `OK` từ deploy. Cần kiểm tra artifact, trạng thái Context và hành vi ứng dụng trước khi thông báo release thành công.

```text
Source -> Build -> Tests -> Security/SBOM -> WAR checksum
                                        |
                                        v
                               Approval/Change record
                                        |
                                        v
                           CI runner (private network)
                                        |
                             Manager text deploy
                                        |
                                        v
                                Verify /list + logs
                                        |
                                        v
                             Health checks + smoke tests
                              |                 |
                             PASS              FAIL
                              |                 |
                             v                  v
                          Promote          Rollback plan
```

### 15.1. Kiểm tra body và exit code

Ví dụ script Bash **minh họa** dùng file netrc bảo vệ bởi CI runner. File credentials phải được tạo từ secret manager, không commit:

```bash
#!/usr/bin/env bash
set -euo pipefail

manager_url="https://admin.internal.example.test/manager/text"
war="./catalog.war"
netrc="/secure/ci/manager.netrc" # Ví dụ file chỉ runner được đọc.

# Chỉ deploy khi Context /catalog chưa tồn tại; không dùng update ở đây.
response="$(
  curl --silent --show-error --fail-with-body \
    --netrc-file "$netrc" \
    --upload-file "$war" \
    "$manager_url/deploy?path=/catalog"
)"

case "$response" in
  "OK - "*) printf '%s\n' "$response" ;;
  *)
    printf 'Manager failed: %s\n' "$response" >&2
    exit 1
    ;;
esac

# Cần bước health/smoke test riêng trước khi công bố release PASS.
```

`--fail-with-body` yêu cầu phiên bản curl hỗ trợ tùy chọn này; nó giúp nhận biết HTTP error status nhưng không thay thế kiểm tra body `OK -`. Nếu có lỗi trong `$(...)` dưới `set -e`, shell cần dừng pipeline; pipeline thật còn phải xử lý secrets, retry idempotency và báo cáo lỗi theo chuẩn tổ chức.

Trước khi đưa script vào CI, thử trên staging và tránh log toàn bộ body nếu có thể chứa metadata nhạy cảm. Script trên không phải một giải pháp release đầy đủ: không có health probe, no-op detection, artifact promotion hoặc rollback thực thi.

### 15.2. Không retry deploy mù quáng

Nếu client timeout trong lúc PUT, phía Tomcat có thể đã cài xong WAR. Retry cùng `path` có thể nhận `FAIL` vì ứng dụng đã tồn tại. Trước khi retry:

1. Gọi `/manager/text/list`, xác định Context/path/version hiện có.
2. Kiểm tra log deploy và checksum/tên artifact phát hành.
3. Chạy smoke test xem bản nào đang phục vụ.
4. Chỉ deploy lại khi biết trạng thái đích rõ ràng.

Không tự thêm `update=true` vào retry vô điều kiện. Điều đó có thể phá hủy ứng dụng đang hoạt động tốt do một timeout phía client.

## 16. Rollback và dọn dẹp sau release

Rollback phải dựa trên artifact đã được lưu trong kho immutable, không dựa vào việc WAR cũ có thể còn trong `webapps`. Một chiến lược:

1. Gắn version/checksum cho mỗi WAR và ghi lịch sử release.
2. Lưu artifact cũ trong artifact repository nằm ngoài `appBase`.
3. Trước release, kiểm tra database migration có tương thích rollback không.
4. Nếu dùng parallel deployment, giữ bản cũ đến khi bản mới đạt health metrics và session draining phù hợp.
5. Nếu dùng update-in-place, chuẩn bị quy trình redeploy bản cũ đã kiểm thử và dự báo downtime.
6. Khi rollback, xác minh session, DB schema, security policy và classloader không giữ thread/resource leak.
7. Chỉ sau khi hoàn tất xác minh mới dọn WAR cũ và cập nhật change record.

Không dùng `/undeploy` làm thao tác “dọn cache”. Gỡ sai Context có thể xóa đúng WAR đang phục vụ hoặc ảnh hưởng toàn bộ user trong Context đó.

## 17. Phân biệt Manager với những cách triển khai khác

| Cách triển khai | Khi nào phù hợp | Giới hạn/cảnh báo |
|---|---|---|
| Tomcat Manager HTML | Quản trị thủ công, lab, thao tác có phê duyệt | Phụ thuộc tài khoản/browser, cần bảo vệ endpoint |
| Manager text API | CI/CD đơn giản, server có Manager được kiểm soát | Endpoint có quyền deploy, phải kiểm soát secret và network |
| Copy WAR vào Host `appBase` | Quy trình cấu hình/automation có filesystem access | `autoDeploy`/`deployOnStartup` và quy tắc tên Context ảnh hưởng thời điểm deploy |
| Context descriptor/XML | Triển khai với `docBase`/Resource/Context config được quản lý | Không nên để user không tin cậy tự chỉ định XML/file path |
| Blue-green nhiều Tomcat instances | Hệ thống cần hạn chế downtime/rủi ro | Cần load balancer, rollout, kiểm tra DB/schema |
| Embedded Tomcat trong ứng dụng | Ứng dụng đóng gói chạy như process riêng | Thường **không** có Manager webapp mặc định; deploy qua release của process |

Không so sánh Manager deploy WAR với restart JVM theo nghĩa một thao tác thay thế hoàn toàn thao tác kia. Thay đổi `server.xml`, Connector, Common classloader, native library hay JVM system properties thường cần restart đúng phạm vi server. Reload Context không cập nhật các thành phần sống ở tầng cha.

## 18. Các lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Khả năng xảy ra | Cách kiểm tra |
|---|---|---|
| `/manager/html` trả 404 | Manager chưa được cài, sai Host/Context path | Kiểm tra danh sách ứng dụng Host và đường dẫn triển khai |
| BASIC challenge lặp lại (401) | Sai password, Realm/credential hash không khớp | Kiểm tra Realm, auth logs và account, không in password |
| 403 khi gọi text API | Có `manager-gui` nhưng thiếu `manager-script` hoặc IP Valve chặn | Kiểm tra role, IP nguồn thực tế và manager Context |
| GUI từ chối thao tác vì CSRF token | Token HTML sai/hết hạn hoặc dùng sai session | Mở lại trang Manager để nhận token mới; giữ tài khoản GUI tách biệt text/JMX |
| Response `FAIL - Application already exists` | Context path đã được dùng | Gọi `list`; chọn version/update theo release plan |
| Deploy WAR thành công nhưng app không chạy | Servlet/Jakarta API sai, thiếu class, lỗi `web.xml`/listener | Đọc log Catalina/Host/Context và stack trace |
| Reload không nhận class mới | Ứng dụng triển khai trực tiếp từ WAR, hoặc class ở Common | Redeploy WAR hoặc restart container đúng phạm vi |
| App stopped trả 404 | Manager `stop` đã làm Context unavailable | Kiểm tra `list`, sau phê duyệt mới `start` |
| Start thất bại | DB/Resource unavailable, JNDI, class loading, config | Kiểm tra root cause của Context startup failure |
| Undeploy xóa dữ liệu | File nằm trong `appBase`/document root | Phục hồi backup và chuyển state lâu dài ra khỏi vùng deploy |
| PUT timeout | Mạng chập chờn hoặc backend deploy lâu | Kiểm tra `list`/logs trước khi retry, không update mù |
| Version không khớp | `path`/`version` sai với parallel deployment | Kiểm tra tên `##version` trong `list` |
| CI báo OK nhưng app lỗi | Không có health/smoke test, response không parse đúng | Kiểm tra prefix `OK` và test API sau deploy |
| Status trả dữ liệu lạ/khác | Host không đúng, phiên bản khác, quyền status | Kiểm tra host header, version và account |
| `findleaks` gây latency | Lệnh kích hoạt full GC | Không gọi khi tải cao; dùng profiling trên staging |

### 18.1. Luồng điều tra cụ thể khi deploy thất bại

1. Xác định đúng base URL, Host, Context path và Tomcat version.
2. Phân biệt lỗi HTTP `401/403/404` từ lỗi text `FAIL` của Manager.
3. Gọi `/manager/text/list` để biết Context có tồn tại và trạng thái nào.
4. Kiểm tra WAR có đúng file và checksum; biết server-side `file:` hay client-side PUT.
5. Đọc log Host/Catalina/Context ngay tại timestamp deploy.
6. Kiểm tra Servlet version tương thích, `WEB-INF/web.xml`, `WEB-INF/lib`, JNDI, DB và environment.
7. Nếu Context cũ đang tồn tại, quyết định rollback/parallel/update theo runbook, không xóa thủ công.
8. Khi app start, gọi health/smoke tests và quan sát error rate/latency/session.
9. Ghi lại root cause, thao tác khôi phục và bản artifact đã deploy.

## 19. Bài thực hành trên Tomcat lab

**Chuẩn bị:** một instance Tomcat lab riêng, Manager được triển khai, TLS certificate tin cậy trong lab, tài khoản `manager-gui` và `manager-script` tách biệt, Manager chỉ truy cập từ localhost/VPN. Chuẩn bị một WAR `catalog.war` nhỏ có endpoint `/health`, không chứa dữ liệu thật.

Các bước:

1. Xác nhận `/manager/html` hoạt động và `RemoteCIDRValve` chỉ cho phép địa chỉ lab.
2. Truy cập `/manager/text/list` bằng account script; kiểm tra không lẫn account GUI.
3. Deploy WAR bằng PUT ở `path=/catalog`; lưu body phản hồi.
4. Gọi `/catalog/health` và `/manager/text/list` để xác nhận Context `running`.
5. Xem `/manager/text/sessions?path=/catalog` và ghi số session ban đầu.
6. Trên lab có backup, thử `stop` rồi `start`; ghi trạng thái, HTTP response và log vòng đời.
7. Chỉnh một class ở phiên bản unpacked, thử `reload` và so sánh với trường hợp WAR không unpack.
8. Deploy song song bản `catalog##v2.war` bằng `path` và `version`; quan sát các version trong `list`.
9. Khi không còn session cần giữ và đã backup, thử `undeploy` đúng một version test; kiểm tra artifact nào bị xóa.
10. Trong lần test cố tình deploy trùng `path`, quan sát phản hồi `FAIL` và thực hành xử lý không dùng `update=true` ngay.
11. Ghi biên bản release/rollback và xóa account, WAR, file secret lab sau khi hoàn tất.

Kết quả cần thu được là bảng phân biệt ý nghĩa `deploy`, `reload`, `stop`, `start` và `undeploy`, cùng bằng chứng từ text response, log và health checks. Bài thực hành không đòi hỏi mở Manager ra mạng Internet.

## 20. Checklist vận hành an toàn

- [ ] Manager chỉ nằm trên management network/VPN/bastion; không công khai ra Internet.
- [ ] Endpoint quản trị dùng HTTPS, client xác minh certificate, mọi hop tới Tomcat được bảo vệ.
- [ ] `RemoteCIDRValve` hoặc lớp network allowlist chỉ cấp IP cần thiết.
- [ ] `manager-gui`, `manager-script`, `manager-status`, `manager-jmx` được phân quyền tối thiểu và tách account.
- [ ] Không kết hợp `manager-gui` với `manager-script`/`manager-jmx` trên một tài khoản.
- [ ] Secrets nằm trong secret manager/CI credential store; không log header BASIC hay mật khẩu.
- [ ] Đã xác minh đúng virtual Host, Context path và `version` trước thao tác.
- [ ] `update=true` và `undeploy` chỉ dùng khi có kế hoạch rollback/backup và phê duyệt.
- [ ] Ứng dụng không ghi dữ liệu dài hạn vào WAR/webapps directory có thể bị xóa.
- [ ] Parallel deployment có kiểm tra session draining và tương thích DB schema.
- [ ] Pipeline xác minh cả HTTP status, prefix `OK/FAIL` và health/smoke test.
- [ ] Không retry deploy mù quáng sau timeout.
- [ ] Không dùng `findleaks`/full GC trên production theo lịch không kiểm soát.
- [ ] Theo dõi cert TLS, log deploy, JMX/status access và error rate.
- [ ] Có runbook rollback, audit trail, artifact checksum và tách quyền reviewer/deployer.
- [ ] Không nhầm Manager Context với Host Manager, session Manager hoặc thao tác restart JVM.

## 21. Những điểm cần nhớ

- Tomcat Manager là một **ứng dụng web có đặc quyền quản trị Context**, không phải chức năng miễn phí an toàn để lộ Internet.
- `/manager/html` phù hợp thao tác người dùng; `/manager/text` dành cho automation; `/manager/status` để quan sát; `/manager/jmxproxy` rất mạnh và phải hạn chế.
- Bốn role `manager-gui`, `manager-status`, `manager-script` và `manager-jmx` có mục đích khác nhau; không gom role GUI với text/JMX.
- `deploy` bằng HTTP PUT có thể tải WAR từ client; biến thể file URL chạy trên filesystem máy Tomcat.
- `reload` khởi động lại webapp; `stop` giữ artifact nhưng ngừng phục vụ; `undeploy` có thể xóa WAR/thư mục/Context descriptor.
- `update=true` có thể gỡ bản cũ trước khi cài bản mới, vì vậy không bảo đảm zero-downtime.
- Parallel deployment cần chỉ rõ `path + version`, giám sát session và kiểm tra compatibility.
- `findleaks` kích hoạt GC; `sslReload` không parse lại `server.xml`; Manager không thay thế restart JVM.
- Kết quả vận hành phải được xác nhận bằng log, health checks, trạng thái Context và bản artifact, không chỉ bằng dòng `OK`.

## Tài liệu tham khảo

- [Apache Tomcat 11 — Manager App How-To](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html)
- [Apache Tomcat 10.1 — Manager App How-To](https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html)
- [Apache Tomcat 9 — Manager App How-To](https://tomcat.apache.org/tomcat-9.0-doc/manager-howto.html)
- [Apache Tomcat 11 — Deployer How-To](https://tomcat.apache.org/tomcat-11.0-doc/deployer-howto.html)
- [Apache Tomcat 11 — Virtual Hosting and Context Configuration](https://tomcat.apache.org/tomcat-11.0-doc/virtual-hosting-howto.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat 11 — RemoteCIDRValve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)

Quản trị từ xa hiệu quả không chỉ là biết đường dẫn lệnh Manager. Khi hiểu **role, phạm vi Host/Context, hậu quả của từng thao tác, trạng thái session, kiểm tra artifact và lớp bảo vệ mạng**, bạn có thể tự động hóa triển khai và xử lý sự cố Tomcat mà không vô tình làm mất ứng dụng hoặc mở một bề mặt tấn công có đặc quyền cao.
