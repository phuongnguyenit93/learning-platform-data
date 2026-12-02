# Triển khai qua API quản trị và bảo vệ thông tin đăng nhập

Apache Tomcat có **Manager web application** cung cấp giao diện quản trị và **Text API** để liệt kê, triển khai (deploy), tải lại (reload), dừng, khởi động hoặc gỡ một ứng dụng Java web từ xa. Với CI/CD, Text API cho phép pipeline đưa WAR đã được kiểm thử lên một Tomcat instance mà không cần thao tác thủ công trong trình duyệt. Tuy nhiên, quyền triển khai cũng là quyền thay đổi mã Java đang chạy trên máy chủ: ai kiểm soát tài khoản triển khai hoặc endpoint quản trị có thể thay thế ứng dụng, làm gián đoạn dịch vụ và có thể đưa mã độc vào runtime.

Vì vậy, **bảo vệ Manager API là một phần của server hardening**, không chỉ là cấu hình username/password. Cần kết hợp phân quyền tối thiểu, mạng quản trị riêng, HTTPS và xác minh chứng thư, quản lý secret, kiểm tra artifact, kiểm soát quy trình phát hành, quan sát/ghi nhận thay đổi và quyền rollback. Bài học đặt trong phạm vi vận hành Tomcat như Servlet container: Manager là công cụ triển khai của Tomcat, còn các Servlet, Filter, Session và tài nguyên ứng dụng chịu tác động khi Context được triển khai hoặc dừng.

## 1. Manager API là gì, và khác gì API của ứng dụng?

Một ứng dụng `orders.war` có thể cung cấp REST endpoint `/orders/api/...` cho nghiệp vụ. Endpoint `/manager/text/...` không thuộc WAR đó: nó thuộc **Tomcat Manager**, một ứng dụng quản trị riêng được phân phối cùng một số bản Tomcat và phải được triển khai/cấu hình nếu muốn dùng.

| Thành phần | Ai sử dụng? | Công việc chính |
|---|---|---|
| Ứng dụng WAR, ví dụ `/orders` | End user, service client | Xử lý nghiệp vụ qua Servlet/JAX-RS/Spring và các API ứng dụng |
| Tomcat Manager HTML | Quản trị viên được phép | Quan sát, deploy, start/stop qua browser |
| Tomcat Manager Text API | Công cụ vận hành, CI/CD | Deploy/undeploy/reload/list qua HTTP |
| Tomcat Manager JMX proxy | Công cụ quản trị có quyền riêng | Truy cập thao tác JMX thông qua Manager |
| JMX trực tiếp của JVM | Công cụ giám sát/quản trị | Quan sát MBean, có thể có thao tác quản lý tùy cấu hình |
| Host Manager | Quản trị virtual host | Chức năng và role khác Manager thông thường |

Tính năng Manager phụ thuộc vào ứng dụng Manager có được cài đặt và đang chạy hay không. Không nên giả định mọi image/bản Tomcat đã bật sẵn; nếu không cần quản trị từ xa, **loại bỏ hoặc vô hiệu hóa Manager** là cách giảm bề mặt tấn công hiệu quả.

## 2. Luồng deploy an toàn: ai nói chuyện với ai?

```mermaid
flowchart LR
    D[Developer / Merge] --> C[CI build + test]
    C --> A[Artifact repository / SHA-256]
    A --> J[CD runner: deploy identity]
    S[Secret manager] -->|Cấp secret ngắn hạn / đúng quyền| J
    J -->|HTTPS + authentication| E[Management gateway / VPN]
    E -->|Kênh tin cậy| M[Tomcat Manager Text API]
    M --> W[Context /orders và WAR]
    W --> H[Readiness + smoke tests]
```

Các điểm kiểm soát cần có:

1. Developer không cần biết mật khẩu Manager production.
2. Build artifact có version, checksum, nguồn commit và kết quả kiểm thử.
3. CD runner dùng một **danh tính máy** riêng, không dùng tài khoản cá nhân của người quản trị.
4. Secret chỉ được cấp cho job cần deploy, không được in vào log và không được đưa vào artifact.
5. Manager chỉ nhận từ mạng quản trị hoặc runner đã được phép.
6. Pipeline không đánh dấu thành công chỉ vì HTTP request gửi đi được; phải kiểm tra **phản hồi Manager và tình trạng ứng dụng thực tế**.

Điểm TLS có thể ở Tomcat hoặc reverse proxy, nhưng **toàn bộ đường chứa thông tin xác thực** phải nằm trong ranh giới tin cậy được bảo vệ. HTTPS public trong khi backend HTTP đi qua mạng không được kiểm soát vẫn là rủi ro.

## 3. Bốn role chính của Tomcat Manager

Tomcat Manager phân chia quyền theo role; các tên sau thuộc Manager app, không phải role nghiệp vụ bên trong `orders.war`.

| Role | Chức năng chính | Đối tượng phù hợp |
|---|---|---|
| `manager-gui` | Giao diện HTML quản trị | Quản trị viên thực sự cần dùng GUI |
| `manager-script` | Text API cho script/automation | CI/CD deployment bot |
| `manager-jmx` | JMX proxy interface của Manager | Công cụ cần truy cập interface này, phải kiểm soát chặt |
| `manager-status` | Chức năng trạng thái/giám sát theo quyền Manager hỗ trợ | Danh tính quan sát, nếu cần |

**Chỉ cấp `manager-script` cho bot triển khai** nếu bot chỉ cần Text API. Không cấp `manager-gui`, `manager-jmx` hoặc role Host Manager chỉ vì muốn deploy WAR.

Tomcat cảnh báo không nên kết hợp `manager-gui` với `manager-script` hoặc `manager-jmx` cho cùng một tài khoản: giao diện HTML có các biện pháp phòng chống CSRF phù hợp với browser, còn Text/JMX interface được thiết kế cho client tự động và có tính chất khác. Hãy tạo **các tài khoản riêng** theo chức năng.

Không dùng role `manager-script` làm role trong `<security-constraint>` của một WAR nghiệp vụ. Cơ chế xác thực/authorization của Tomcat Manager và của ứng dụng là hai phạm vi độc lập, dù cùng sử dụng một Realm trong một số cấu hình.

## 4. Nguồn tài khoản và Realm

Tomcat có thể lấy danh tính/role từ `tomcat-users.xml` thông qua UserDatabaseRealm hoặc dùng Realm khác như JDBC/JNDI/directory service phù hợp với hệ thống. Ví dụ cấu trúc tối thiểu để **minh họa** ý tưởng phân role:

```xml
<tomcat-users>
    <role rolename="manager-script"/>
    <user username="deploy-robot"
          password="REPLACE_WITH_NONPRODUCTION_PLACEHOLDER"
          roles="manager-script"/>
</tomcat-users>
```

**Không dùng giá trị placeholder trên trong môi trường thật**; cũng không copy cấu hình này để lưu một password production plaintext trong Git. Phần mềm phải có chính sách credential storage và phân quyền tệp tương ứng với Realm/CredentialHandler đang sử dụng.

Lưu ý quan trọng:

- Với `tomcat-users.xml` thông thường, trường `password` có thể là giá trị đọc được bằng mắt theo cấu hình mặc định; **Tomcat không tự bảo đảm mọi file đều dùng password hash**.
- Nếu dùng password digest, phải cấu hình `CredentialHandler`/Realm tương ứng và bảo đảm thuật toán, encoding, vòng đời rotation phù hợp; không chỉ tự hash chuỗi rồi đặt vào file.
- Với backend danh tính được quản lý tập trung, cần hiểu rõ cách bind role, khóa hoặc thu hồi account và giới hạn đăng nhập.
- File cấu hình chứa credential phải được giới hạn quyền đọc; tài khoản hệ thống chạy Tomcat có thể cần đọc cấu hình nhưng user không tin cậy thì không.

Ưu tiên danh tính triển khai có thể thu hồi/rotate độc lập với tài khoản quản trị viên con người. Không dùng chung một password giữa staging và production hoặc giữa nhiều Tomcat instance nếu không có lý do quản trị được đánh giá.

## 5. HTTP Basic Authentication không phải mã hóa

Nhiều cấu hình Tomcat Manager sử dụng **HTTP Basic Authentication**. Browser/client gửi một header có dạng khái niệm:

```http
Authorization: Basic <base64-encoded-username-and-password>
```

Base64 chỉ là encoding; bất kỳ ai đọc được header đều có thể giải mã credential. Vì vậy **Basic Auth bắt buộc đi qua TLS phù hợp**. Client phải xác minh certificate của server (hostname, CA trust, chain) để không gửi credential tới một endpoint bị giả mạo.

Không sử dụng:

- HTTP công khai để gọi Manager.
- `curl -k`/`--insecure` trong production.
- Password trong query parameter, URL hoặc artifact name.
- Credential trong request body hoặc application log dưới tên field khác.
- URL chứa userinfo như `https://user:password@host/...`.

Nếu TLS kết thúc ở reverse proxy, proxy phải kiểm soát việc chuyển tiếp `Authorization` tới đúng backend và bảo vệ đoạn proxy–Tomcat theo threat model: loopback/mạng bị giới hạn hoặc re-encryption có xác minh chứng thư. Không cho browser client gửi credential qua đường bypass proxy.

## 6. Bảo vệ endpoint Manager bằng mạng quản trị

Quyền username/password mạnh là cần thiết nhưng **không đủ** nếu endpoint có thể được quét và thử đăng nhập từ Internet. Thông thường nên:

- Chỉ mở Manager trên mạng nội bộ quản trị, VPN, bastion hoặc private service.
- Dùng firewall, security group hoặc Kubernetes NetworkPolicy giới hạn nguồn IP/identity được phép.
- Nếu dùng gateway, tách vhost hoặc đường quản trị khỏi public route của ứng dụng nghiệp vụ.
- Bảo vệ cả `/manager/html`, `/manager/text` và các endpoint Manager khác, không chỉ chặn một URL.
- Không mở cổng HTTP Tomcat backend ra Internet.
- Áp xác thực và audit tại cả lớp truy cập mạng lẫn Manager khi phù hợp.
- Với môi trường không cần deploy từ xa, không triển khai Manager app.

Đừng chỉ dùng robots.txt, đổi path Manager hoặc ẩn link trong HTML như biện pháp bảo mật. Endpoint thực vẫn có thể được truy cập trực tiếp nếu mạng và role cho phép.

## 7. `RemoteAddrValve` và whitelist cho Manager

Tomcat hỗ trợ `RemoteAddrValve` để giới hạn IP truy cập một Context. Ví dụ **minh họa** mạng quản trị chỉ có loopback và một CI runner tại `10.20.0.10`:

```xml
<Context privileged="true">
    <Valve className="org.apache.catalina.valves.RemoteAddrValve"
           allow="127\.0\.0\.1|10\.20\.0\.10" />
</Context>
```

Đoạn này minh họa cách giới hạn tại Context của Manager; **không nên thay thế mù quáng toàn bộ Context descriptor thực có sẵn của Manager**, vì bản Tomcat cụ thể có thể có Loader, resource hoặc Valve khác. Hãy chèn/chỉnh đúng phần Valve theo quy trình cấu hình được duyệt và kiểm thử khả năng khóa truy cập.

Các giới hạn đáng nhớ:

1. Nếu Tomcat nằm sau proxy, `getRemoteAddr()` có thể chỉ là địa chỉ của proxy. Cho phép proxy mà không chặn public route có thể vô tình cho phép **mọi client qua proxy** truy cập Manager.
2. Nếu sử dụng `RemoteIpValve` để chuyển IP client từ forwarded headers, danh sách proxy tin cậy và thứ tự xử lý Valve phải được kiểm chứng; không tin header do client tự gửi.
3. Danh sách `allow` phải khớp địa chỉ IPv4/IPv6 thực sự của runner/proxy; regex sai có thể khóa chính người vận hành hoặc mở rộng không mong muốn.
4. `RemoteAddrValve` là defense-in-depth; firewall/network isolation vẫn nên là lớp bảo vệ độc lập.

Không cấu hình wildcard cho toàn bộ mạng nội bộ chỉ để “dễ deploy” nếu nhiều workload không tin cậy cùng nằm trong mạng đó.

## 8. Vì sao API quản trị dễ bị lạm dụng nếu dùng từ browser?

Tomcat Manager HTML và Text API có các mô hình tương tác khác nhau. Một số lệnh Text API thay đổi trạng thái hệ thống được gọi bằng HTTP GET, ví dụ stop/reload/undeploy tùy command. Vì thế, Text API **không được xem là một trang browser an toàn cho người dùng đã login**.

Giảm rủi ro:

- Cấp `manager-script` cho client tự động, không dùng cùng identity với tài khoản `manager-gui`.
- Không đăng nhập API bằng browser cá nhân rồi duyệt các trang không tin cậy với cùng session/credential.
- Bảo vệ endpoint bằng network allowlist và xác thực, không phụ thuộc tính “khó đoán” của URL.
- Không đưa URL thao tác quản trị vào email, ticket hoặc dashboard công khai.
- Nếu cần con người phê duyệt deploy, cho họ phê duyệt trong hệ thống CI/CD, không nhất thiết cấp quyền Manager trực tiếp.

Đây là quản lý một control plane có quyền thực thi mã trên server, không phải một REST API nghiệp vụ thông thường.

## 9. Những lệnh chính của Manager Text API

Ví dụ base URL:

```text
https://tomcat-admin.example.internal/manager/text
```

Các lệnh thường gặp:

| Endpoint | Method phổ biến | Mục đích |
|---|---|---|
| `/list` | GET | Liệt kê Context đã triển khai và trạng thái |
| `/deploy?path=/orders` | PUT khi upload file WAR | Deploy artifact từ client vào Tomcat |
| `/deploy?path=/orders&update=true` | PUT khi upload WAR | Thay/cập nhật deployment đã có |
| `/deploy?path=/orders&war=file:/...` | GET | Yêu cầu Tomcat deploy WAR nằm trên filesystem **phía server** |
| `/reload?path=/orders` | GET | Khởi tạo lại Context đang triển khai |
| `/stop?path=/orders` | GET | Dừng Context |
| `/start?path=/orders` | GET | Khởi động lại Context đã stop |
| `/undeploy?path=/orders` | GET | Gỡ deployment; có thể ảnh hưởng artifact tùy cách deploy |

Method/parameter và chi tiết hỗ trợ phải đối chiếu **Tomcat Manager documentation của bản đang chạy**, đặc biệt nếu dùng versioned/parallel deployment hoặc Context descriptor.

**Deploy**, **reload** và **redeploy** không giống nhau: reload khởi động lại cùng Context; upload/deploy update có thể thay WAR, tạo classloader mới và làm mất trạng thái trong RAM. Đừng gọi `reload` khi bạn thực sự muốn triển khai artifact mới mà không xác minh nguồn code được nạp.

## 10. Quan sát danh sách ứng dụng trước khi deploy

Lệnh GET `/list` giúp xác định Context đang chạy, nhưng cũng cần kiểm tra đúng instance, Host và URL:

```bash
curl --fail --silent --show-error \
  --netrc-file /run/secrets/tomcat-manager.netrc \
  "https://tomcat-admin.example.internal/manager/text/list"
```

Response thường có tiền tố `OK -` khi thành công, theo sau bởi các dòng trạng thái Context. Một dòng có thể chứa path, trạng thái, session count và display name. Không dựa vào đúng một định dạng output làm nguồn duy nhất cho kiểm tra nếu deployment gồm versioned contexts hoặc các Tomcat version khác nhau.

Đặc biệt, hệ thống nhiều node yêu cầu gọi `/list` vào **đúng node** vừa deploy; gọi một hostname có load balancing ngẫu nhiên có thể trả trạng thái của node khác và tạo kết luận sai. Cổng quản trị nên có địa chỉ hoặc route rõ cho từng target.

## 11. Cấp credential cho `curl` mà không in password vào command

Một cách phù hợp cho máy CI/CD Linux là cung cấp **netrc file qua secret manager** với quyền truy cập chặt chẽ:

```text
machine tomcat-admin.example.internal
  login deploy-robot
  password <secret-provided-at-runtime>
```

File chỉ là ví dụ về cấu trúc; đừng tạo file chứa literal `<secret-provided-at-runtime>` để triển khai thật. Pipeline nên mount/inject file từ secret store rồi giới hạn quyền, ví dụ `0600` cho user chạy job.

```bash
# Kiểm tra quyền truy cập, không in nội dung secret ra stdout.
stat -c '%a %U %n' /run/secrets/tomcat-manager.netrc

# Dùng file đã được hệ thống CI cấp, không truyền password trên CLI.
curl --fail --silent --show-error \
  --netrc-file /run/secrets/tomcat-manager.netrc \
  "https://tomcat-admin.example.internal/manager/text/list"
```

Lưu ý:

- `--netrc-file` đặt đường dẫn trong process args, **không đặt secret value**; file vẫn cần được bảo vệ khỏi người dùng khác trên host.
- Đừng bật `set -x`, `curl --verbose` hoặc dump toàn bộ request headers trong job chứa credential.
- `curl --user "name:password"` thuận tiện trong lab nhưng giá trị có thể bị lộ qua log, process inspection hoặc công cụ CI; tránh cách này ở production.
- Không truyền password qua environment variable không được bảo vệ nếu runner xuất tất cả biến vào log/debug dump.
- Sau job, gỡ secret khỏi workspace và token/cấu hình tạm theo chính sách của hệ thống.

Password tồn tại trong bộ nhớ của process khi sử dụng là điều khó tránh; mục tiêu là giảm exposure qua nơi lưu lâu dài, log, argv, artifact và người truy cập trái phép.

## 12. Upload WAR vào Context mới

Ví dụ giả định:

- Artifact ở runner: `build/libs/orders.war`.
- Target Context: `/orders`.
- Manager endpoint chỉ truy cập được từ runner trong mạng quản trị.
- Secret file đã được inject từ CI/CD.

Lệnh deploy bằng HTTP PUT:

```bash
curl --fail --silent --show-error \
  --netrc-file /run/secrets/tomcat-manager.netrc \
  --upload-file build/libs/orders.war \
  "https://tomcat-admin.example.internal/manager/text/deploy?path=/orders"
```

`curl --upload-file` thường chọn PUT; **không nhầm** với `--data-binary @file`, vốn thường tạo POST theo cách dùng `curl` tiêu chuẩn và có thể không khớp endpoint.

Khi deploy thành công, Tomcat Manager thông báo `OK - ...`. Nếu Context đã tồn tại mà không bật update theo quy tắc hỗ trợ, Manager có thể trả `FAIL - ...`. Hãy kiểm tra response và quyết định có cần cập nhật, thay vì tự động thêm `update=true` cho mọi lần gọi.

Không cho tên Context hoặc URL được nối trực tiếp từ input thiếu kiểm soát của pull request: bot production không nên cho phép deploy tùy ý tới `/manager`, `/host-manager` hoặc các ứng dụng bảo mật quan trọng.

## 13. Cập nhật WAR đang triển khai: `update=true`

Ví dụ có chủ đích thay bản `/orders` hiện tại:

```bash
curl --fail --silent --show-error \
  --netrc-file /run/secrets/tomcat-manager.netrc \
  --upload-file build/libs/orders.war \
  "https://tomcat-admin.example.internal/manager/text/deploy?path=/orders&update=true"
```

Tham số `update=true` cho phép cơ chế deploy cập nhật một deployment phù hợp. Đây là thao tác có thể ảnh hưởng người dùng đang phục vụ:

- Context cũ có thể bị gỡ hoặc khởi động lại khi artifact mới được triển khai.
- Servlet, Filter, Listener, Webapp ClassLoader và resource được tạo lại theo lifecycle.
- `HttpSession` trong bộ nhớ **không được bảo đảm** giữ nguyên nếu Session Manager/persistence không hỗ trợ.
- Các request dài, WebSocket, async task và background job có thể bị gián đoạn.
- Nếu WAR mới không startup được, bạn cần rollback artifact/cấu hình bằng quy trình đã chuẩn bị.

Không nên làm update trên một Tomcat instance duy nhất đang nhận toàn bộ traffic nếu SLA yêu cầu không downtime. Thường nên drain traffic, deploy theo node, kiểm tra readiness rồi trả node vào pool.

## 14. Deploy từ file ở phía server khác upload từ CI

Một cách khác yêu cầu Manager đọc WAR đã hiện diện trên filesystem **của host chạy Tomcat**:

```bash
curl --fail --silent --show-error \
  --netrc-file /run/secrets/tomcat-manager.netrc \
  "https://tomcat-admin.example.internal/manager/text/deploy?path=/orders&war=file:/srv/releases/orders.war"
```

Phân biệt rõ:

- Với `--upload-file`, WAR nằm tại máy **client/runner**; content được upload qua HTTP PUT.
- Với `war=file:/...`, đường dẫn trỏ tới tệp phía **Tomcat server**; Manager phải đọc được file theo quyền của tiến trình Tomcat.
- Tham số file/URL và cách Tomcat quản lý nguồn artifact có yêu cầu an toàn/điều kiện riêng tùy deployment method.

Không coi tham số `war` là một đường dẫn có thể trỏ tùy ý tới máy runner từ xa. Nếu WAR nằm ngoài `appBase` hoặc dùng Context descriptor, phải xác định chính xác `docBase`, quyền file và chính sách undeploy/cleanup trước khi vận hành.

## 15. Parallel deployment và tham số `version`

Tomcat hỗ trợ nhiều phiên bản của cùng context path dưới tên WAR có `##version`, ví dụ:

```text
shop##20261128-01.war
shop##20261128-02.war
```

Tùy phiên bản Manager, có thể dùng tham số `version` để deploy/undeploy đúng một version. Ví dụ upload artifact của version mới:

```bash
curl --fail --silent --show-error \
  --netrc-file /run/secrets/tomcat-manager.netrc \
  --upload-file build/libs/shop.war \
  "https://tomcat-admin.example.internal/manager/text/deploy?path=/shop&version=20261128-02"
```

Khi parallel deployment được cấu hình đúng, request có session ID hợp lệ thường tiếp tục vào Context version chứa session đó, còn request mới vào version mới nhất. Đây **không** phải tính năng di chuyển session tự động giữa các version hoặc giữa hai node.

Trước khi xóa version cũ, theo dõi active sessions, long-running requests, background jobs và khả năng rollback. Khi dùng Manager, hãy chắc chắn endpoint và parameter chỉ tác động đúng version, tránh xóa toàn bộ ứng dụng do nhầm path.

## 16. Start, stop, reload và undeploy: quyền quản trị nguy hiểm

Các lệnh trạng thái có thể được gọi qua Text API:

```bash
# Xem danh sách.
curl --fail --silent --show-error \
  --netrc-file /run/secrets/tomcat-manager.netrc \
  "https://tomcat-admin.example.internal/manager/text/list"

# Reload Context đã có.
curl --fail --silent --show-error \
  --netrc-file /run/secrets/tomcat-manager.netrc \
  "https://tomcat-admin.example.internal/manager/text/reload?path=/orders"
```

Không đưa ví dụ `undeploy` vào một cron job tự động nếu không có kiểm tra target và rollback: undeploy có thể xóa Context và artifact được Manager quản lý. `stop` thường giữ deployment để có thể `start` lại, trong khi `undeploy` gỡ Context khỏi Host. `reload` khởi tạo lại cùng ứng dụng đã deploy, không tự đảm bảo nâng cấp WAR.

Với `manager-script`, bot có thể thực hiện **nhiều thao tác thay đổi trạng thái** ngoài deploy. Nếu yêu cầu chỉ cho phép bot deploy một Context cụ thể, Manager role tiêu chuẩn chưa chắc đủ mịn để giới hạn theo path; cần thêm một **deployment controller/gateway** hoặc policy ở CI/CD để enforce allowlist Context, artifact và thao tác.

## 17. Phân tích phản hồi `OK`/`FAIL` và HTTP status

Text API của Tomcat Manager thường trả về body bắt đầu bằng:

```text
OK - <message>
```

hoặc:

```text
FAIL - <reason>
```

HTTP status hữu ích nhưng **không nên xem `curl` exit code bằng 0 là đủ**. Một endpoint ứng dụng có thể trả HTTP 200 với thông báo thất bại trong body; với Manager Text API, luôn kiểm tra prefix `OK -`/`FAIL -` và kiểm tra trạng thái runtime sau thao tác.

Ví dụ shell logic phòng vệ:

```bash
set -euo pipefail

MANAGER="https://tomcat-admin.example.internal/manager/text"
NETRC="/run/secrets/tomcat-manager.netrc"
WAR="build/libs/orders.war"

result="$(curl --fail --silent --show-error \
  --netrc-file "$NETRC" \
  --upload-file "$WAR" \
  "$MANAGER/deploy?path=/orders&update=true")"

case "$result" in
  "OK - "*) printf 'Manager accepted deploy\n' ;;
  "FAIL - "*) printf 'Manager reported failure\n' >&2; exit 1 ;;
  *) printf 'Unexpected Manager response\n' >&2; exit 1 ;;
esac

# Bước tiếp theo: kiểm tra đúng node, build ID và health endpoint.
```

Đây là ví dụ cơ chế kiểm tra, **chưa phải pipeline production đầy đủ**. Đối với output nhiều dòng, phải kiểm tra dòng đầu theo cách parser phù hợp; không đưa toàn bộ body thất bại ra log nếu nó có thể chứa path hoặc thông tin vận hành nhạy cảm. Gọi lại `/list` và health endpoint để xác nhận Context đã khởi động thành công.

## 18. Kiểm tra artifact trước khi gửi qua API

Manager có thể nhận WAR mà CI/CD cung cấp, nhưng nó **không thay thế quy trình kiểm thử và phê duyệt nguồn artifact**. Trước khi deploy, pipeline nên xác minh:

1. Artifact được build từ commit/tag đã được duyệt.
2. Unit/integration/security tests đã đạt mức yêu cầu.
3. WAR có version/build ID và checksum cố định.
4. Không chứa file `.env`, credential, private key hoặc debug endpoint không được phép.
5. Dependency tương thích Java, Servlet API (`javax`/`jakarta`) và Tomcat target.
6. Cấu hình JNDI, datasource, session, TLS, runtime permission đã sẵn sàng.
7. Không có migration database hoặc message format phá vỡ version cũ trong giai đoạn rolling.
8. Artifact đã được quét theo policy và có thể truy nguyên về nguồn build.

Ví dụ kiểm tra hash trên CI runner:

```bash
sha256sum build/libs/orders.war
```

Checksum giúp phát hiện thay đổi artifact, nhưng nếu file hash lấy từ cùng nguồn không tin cậy thì **không tự bảo đảm nguồn cung ứng an toàn**. Có thể dùng chữ ký artifact/attestation nếu tổ chức có hạ tầng xác minh phù hợp.

## 19. Quy trình CI/CD chuẩn cho nhiều Tomcat instance

```mermaid
flowchart TD
    A[Build WAR] --> B[Test / Scan / Checksum]
    B --> C[Approve production deployment]
    C --> D[Get scoped Manager credential]
    D --> E[Drain Tomcat node A]
    E --> F[PUT WAR to Manager node A]
    F --> G{Manager OK và readiness/build ID đúng?}
    G -->|Không| X[Rollback / giữ node ngoài traffic]
    G -->|Có| H[Đưa node A trở lại pool]
    H --> I[Tiếp tục node B, C ...]
    I --> J[Observe + release secret]
```

Một pipeline an toàn có thể dùng các giai đoạn:

- **Prepare:** xác thực artifact, áp dụng policy branch/tag, xác nhận target environment.
- **Authorize:** phê duyệt production theo nguyên tắc dual control nếu yêu cầu.
- **Stage:** tạm tách node khỏi load balancer, chờ in-flight request drain.
- **Deploy:** gọi Manager text API của **đúng node** với artifact đã được chuẩn bị.
- **Verify:** kiểm tra cả body `OK -`, `/list`, health/readiness, build ID và một số smoke test.
- **Promote:** trả node về pool sau khi đạt điều kiện.
- **Observe:** theo dõi latency, error rate, session, CPU và dependency.
- **Rollback:** nếu vi phạm ngưỡng, triển khai artifact cũ hoặc chuyển traffic về pool cũ phù hợp.

Khi sử dụng hostname quản trị qua load balancer, phải bảo đảm request deploy đi vào node dự kiến. Tránh một URL Manager duy nhất dẫn tới một node ngẫu nhiên trong lúc pipeline đang rollout tuần tự.

## 20. Xử lý đồng thời và idempotency

Hai pipeline chạy song song vào cùng Context có thể gây ra một race condition: job A deploy build 21, job B deploy build 22, rồi job A lại reload và vô tình ghi đè version đang phục vụ. Text API không tự cung cấp transaction end-to-end cho cả quy trình CI/CD, database migration và load balancer.

Biện pháp:

- Dùng lock theo `environment + Tomcat cluster + context path` trong hệ thống CD.
- Dùng một định danh release bất biến cho mỗi WAR, không upload lại `latest.war` không có checksum.
- Đặt chính sách promotion theo thứ tự và từ chối bản build cũ ghi đè mới ngoài rollback được phê duyệt.
- Đọc trạng thái trước/sau thao tác, so sánh build ID thực, không chỉ dựa vào timestamp.
- Lưu deployment record và audit event tách khỏi log có credential.
- Trước khi retry sau timeout, **kiểm tra trạng thái hiện tại**: server có thể đã xử lý deploy thành công dù client mất response.

Không coi retry PUT/GET quản trị là hoàn toàn idempotent về ảnh hưởng tới session, request đang chạy hay artifact được cập nhật. Một retry mù có thể gây redeploy lần nữa và tạo downtime không cần thiết.

## 21. Quản lý vòng đời secret

Credential của Manager cần được đối xử như secret có quyền thực thi mã trong môi trường đích:

- **Tạo:** sử dụng password ngẫu nhiên đủ mạnh hoặc cơ chế xác thực tập trung tương thích với Realm, không dùng password mặc định/dễ đoán.
- **Lưu:** trong secret manager hoặc kho credential chuyên dụng của CI/CD; mã hóa khi lưu và giới hạn ai có thể lấy.
- **Cấp phát:** chỉ tới job/runner có quyền deploy target cụ thể.
- **Sử dụng:** không đặt secret trên command line/URL, không in vào debug log; xác minh TLS endpoint.
- **Hết hạn:** credential có TTL ngắn nếu hệ thống hỗ trợ; với password dài hạn, đặt lịch rotate.
- **Thu hồi:** vô hiệu hóa ngay identity khi runner bị xâm nhập hoặc credential lộ.
- **Kiểm toán:** ghi ai/job nào dùng credential, lúc nào, target và action; không ghi bản thân secret.
- **Dọn dẹp:** xóa file tạm, cấm lưu secret trong artifact, cache, Docker layer hoặc workspace được chia sẻ.

Tomcat Manager dùng các cơ chế HTTP auth/Realm do tổ chức cấu hình; **không phải mọi bản Manager đều tự hỗ trợ OAuth token hoặc password ngắn hạn**. Nếu cần danh tính workload ngắn hạn, có thể đặt một gateway kiểm soát tương thích và chỉ cho gateway giữ quyền Manager, thay vì tự giả định Tomcat đọc JWT của CI.

## 22. Rotation không gián đoạn và kế hoạch thu hồi

Để xoay password Manager trong một hệ thống có nhiều node:

1. Kiểm tra Realm đang dùng và cách thay credential có hiệu lực (ngay, qua reload, hay cần restart).
2. Tạo identity triển khai mới hoặc credential mới theo chính sách được hỗ trợ.
3. Cấp quyền tối thiểu và kiểm tra `/list`/deploy trên môi trường staging trước.
4. Cập nhật secret reference của pipeline mà không ghi giá trị secret vào source code.
5. Thử credential mới trên production bằng thao tác chỉ đọc phù hợp, theo đúng thời điểm cho phép.
6. Chuyển job triển khai sang credential mới.
7. Thu hồi credential cũ sau khi xác nhận không còn job hợp lệ phụ thuộc.
8. Kiểm tra audit và cập nhật runbook xử lý sự cố.

Nếu thiết kế Realm không hỗ trợ hai credential cùng hiệu lực cho một account, có thể dùng **hai tài khoản robot tách biệt** trong giai đoạn chuyển đổi thay vì đổi password của account duy nhất giữa một job đang chạy.

Không dùng việc chia sẻ một password giữa mọi node như một lý do để bỏ qua rotation. Mỗi cluster hoặc môi trường nên có ranh giới secret và thu hồi rõ ràng.

## 23. HTTPS, proxy và vùng tin cậy của `Authorization`

Một topology quản trị có thể là:

```text
CI runner --HTTPS--> Management proxy --HTTPS backend--> Tomcat Manager
```

Hoặc, khi proxy và Tomcat cùng host:

```text
CI runner --HTTPS--> Nginx (loopback HTTP) --> Tomcat Manager
```

Trong cả hai trường hợp, cần biết **điểm TLS kết thúc**, chỗ `Authorization` có thể được đọc, chính sách log và vùng mạng backend. Nếu Nginx truyền `Authorization` tới Tomcat, không bật access log ghi full headers hoặc request dump có credential.

Chứng thư server phải được CI runner xác minh. Proxy phải chặn public traffic tới Manager và không để Host/route tùy ý chuyển sang control plane. Nếu dùng client certificate/mTLS ở gateway, identity đó **không tự tương đương Manager role** trừ khi có cơ chế mapping/authorization được triển khai và kiểm chứng.

Không tin `X-Forwarded-User` hoặc header tương tự như danh tính quản trị chỉ vì proxy có thể thêm nó; cần hợp đồng trust và làm sạch header giả từ client.

## 24. Audit, monitoring và cảnh báo

Không có audit log nào là đủ nếu chỉ ghi “Manager deploy returned 200”. Thông tin nên ghi:

| Nhóm | Ví dụ dữ liệu phù hợp |
|---|---|
| Identity | CI job ID, service account, người phê duyệt |
| Artifact | Tên WAR, build ID, commit, checksum |
| Target | Cluster, Tomcat instance, Host, Context path |
| Action | Deploy/update/reload/stop/undeploy và version |
| Time | Start time, finish time, elapsed time |
| Result | HTTP status, prefix OK/FAIL, readiness, build check |
| Operational health | Error rate, p95 latency, session impact |
| Security | Authentication failure, access denied, source network, suspicious management requests |

Không đưa password, `Authorization`, `JSESSIONID` hay private key vào log. Chỉ lưu đủ dữ liệu để truy vết sự thay đổi mà không biến observability system thành kho credential.

Cảnh báo đáng có: nhiều lần 401/403 tới `/manager/*`, truy cập Manager từ nguồn ngoài allowlist, lệnh undeploy/stop ngoài cửa sổ triển khai, deploy thất bại liên tục và sai lệch build ID giữa các node.

## 25. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cần kiểm tra |
|---|---|---|
| HTTP 401 Unauthorized | Thiếu hoặc sai Basic credentials, Realm không xác thực được | Identity, secret reference, Realm, TLS |
| HTTP 403 Forbidden | Auth thành công nhưng không có role phù hợp hoặc bị Valve/network policy chặn | `manager-script`, RemoteAddrValve, policy gateway |
| HTTP 404 tới `/manager/text/list` | Manager không được deploy, context path khác, proxy route sai | Manager app, Host và route |
| Manager trả `FAIL - ...` | Sai path, artifact lỗi, Context đã có, không đủ quyền file hoặc deploy thất bại | Response, Tomcat Catalina/Host log |
| `curl` exit code 0 nhưng pipeline vẫn sai | Chỉ kiểm tra HTTP mà không parse body hoặc readiness | `OK/FAIL`, health/build ID |
| WAR upload thành công nhưng app không hoạt động | Lỗi startup Servlet/Filter/Listener, JNDI, classloader, config | Tomcat log và health endpoint |
| SSL certificate verify error | Certificate/CA/SAN sai, proxy giả mạo hoặc thiếu trust | Public cert, hostname, trust store |
| Deploy tới nhầm instance | Manager hostname đi qua LB không cố định | Node ID, Manager target và log deploy |
| Mất session sau update | Context redeploy và Session Manager không giữ state | Session persistence, rollout/drain |
| Manager truy cập được ngoài VPN | Proxy/backend bị expose hoặc IP allowlist sai | Firewall, RemoteAddrValve, ingress |
| Bot có nhiều quyền không cần thiết | Gộp role `manager-gui`/`manager-script`/`manager-jmx` | Quy tắc least privilege |
| Secret xuất hiện trong log CI | Debug/xtrace hoặc lệnh chứa password | Mask log, netrc file, secret injection |
| Retry deploy làm bản mới bị thay lại | Thiếu concurrency lock và check build ID | Pipeline locking, release state |

**Không** khắc phục lỗi 401/403 bằng cách cấp tất cả role hoặc mở allowlist ra toàn Internet. Cần xác định chính xác nguyên nhân tại lớp network, authentication, authorization hay filesystem.

## 26. Bài thực hành staging: deploy và kiểm chứng an toàn

Mục tiêu: làm một vòng deploy quản trị có thể lặp lại, có xác thực/kiểm tra và không làm lộ credential.

1. Tạo Tomcat staging cô lập, Manager chỉ mở qua VPN hoặc loopback; không dùng tài khoản production.
2. Tạo `deploy-robot` với **`manager-script` duy nhất**, gán credential riêng của staging.
3. Cấu hình allowlist chỉ cho runner/laptop lab được truy cập; kiểm thử từ một nguồn khác phải bị từ chối.
4. Lưu secret vào một file netrc được CI mount với quyền đọc đúng account; không commit file.
5. Gọi `/manager/text/list` và xác minh phải có `OK -`.
6. Build WAR ví dụ chứa endpoint `/health` và build ID.
7. Upload WAR qua PUT `/deploy?path=/sample`; kiểm tra body của Manager.
8. Gọi lại `/list` và health endpoint; xác minh build ID.
9. Tạo WAR phiên bản mới, dùng `update=true` có chủ đích; quan sát lifecycle log và tác động session.
10. Thử kết nối không có credential, credential sai và account chỉ có `manager-status` để xác nhận deploy không được cấp.
11. Ghi audit record: action, timestamp, target, artifact checksum, job ID và result **không kèm password**.
12. Xóa file secret tạm, gỡ app lab và thu hồi credential staging theo runbook.

Không thử undeploy/redeploy ứng dụng không thuộc quyền sở hữu, không gửi credential lab tới host public và không chụp ảnh màn hình có `Authorization` header/session token.

## 27. Checklist production trước khi bật Manager API

- Manager thật sự cần thiết; nếu không, loại khỏi Tomcat runtime.
- Endpoint quản trị không public Internet, nằm sau VPN/private network/gateway.
- HTTPS bật và client xác minh chứng thư; backend hop bảo vệ phù hợp.
- Tài khoản CI/CD riêng, không chia sẻ với người dùng cá nhân hoặc giữa môi trường.
- Bot chỉ có role `manager-script`; GUI/JMX/Host Manager dùng identity khác nếu cần.
- Realm/CredentialHandler lưu credential theo chính sách, không mặc định plaintext file an toàn.
- Password/secret trong secret manager, netrc file tạm hoặc cơ chế injection tương đương có quyền hạn chế.
- Không có secret trong URL, command args, Docker layer, log, artifact hoặc debug trace.
- `RemoteAddrValve`/gateway/NetworkPolicy giới hạn đúng nguồn; proxy trust được kiểm chứng.
- Đường deploy bị giới hạn tới Context/artifact được cho phép bằng policy/pipeline.
- Artifact có checksum, build ID, kiểm thử, quét phụ thuộc và nguồn phát hành rõ ràng.
- Pipeline parse `OK -`/`FAIL -` và xác minh health/build ID sau deploy.
- Có lock tránh hai job cập nhật cùng Context; retry có kiểm tra trạng thái.
- Có phương án drain traffic, rollback và bảo vệ session khi redeploy.
- Log/audit đủ identity, thời gian, version, node và action, không lộ token.
- Có rotation/revocation và cảnh báo truy cập Manager bất thường.
- Đã kiểm thử 401/403, node đích, URL sai, artifact lỗi và startup failure trên staging.

## 28. Câu hỏi tự kiểm tra

1. Tomcat Manager Text API khác REST endpoint của ứng dụng WAR ở điểm nào?
2. Vì sao một bot deploy có thể nguy hiểm dù chỉ được dùng với một đường URL quản trị?
3. Phân biệt `manager-script`, `manager-gui` và `manager-jmx`.
4. Vì sao không nên dùng cùng account cho GUI và Text API?
5. HTTP Basic Authentication có mã hóa password không? Vai trò của TLS là gì?
6. Tại sao gọi `curl --user "user:password"` trong CI có thể gây rò rỉ thông tin?
7. `--netrc-file` giảm bề mặt lộ secret theo cách nào? File vẫn cần bảo vệ ra sao?
8. `RemoteAddrValve` có thể gây hiểu nhầm gì khi Tomcat đứng sau reverse proxy?
9. Khác biệt giữa upload WAR qua PUT với `war=file:/...` là gì?
10. `update=true` có thể tác động đến Servlet lifecycle, classloader và session ra sao?
11. Tại sao chỉ kiểm tra HTTP 200 hoặc exit code 0 chưa đủ để công bố deploy thành công?
12. Khi nào cần dùng `version` của Manager trong parallel deployment?
13. Nếu request deploy timeout, vì sao không nên retry ngay mà không kiểm tra build ID?
14. Một quy trình deploy nhiều node nên có những bước drain, verify và rollback nào?
15. Khi nghi lộ credential Manager production, bạn cần thu hồi và điều tra những gì?

## 29. Kết luận

Tomcat Manager Text API là công cụ hữu ích để triển khai và quản lý ứng dụng Java web qua HTTP, đặc biệt trong pipeline CI/CD. Nhưng quyền `manager-script` có thể thay đổi WAR và vòng đời Context nên phải được coi là **quyền quản trị nhạy cảm**. Một thiết kế an toàn cần phân quyền tối thiểu, tách account GUI/API, bảo vệ Manager trong mạng riêng, xác minh TLS, cấp credential từ secret manager, giới hạn target triển khai, kiểm chứng `OK/FAIL` cùng health/build ID và ghi audit mà không để lộ thông tin đăng nhập. Khi kết hợp kiểm soát artifact, rollout nhiều node, rollback và rotation, API quản trị giúp tự động hóa vận hành Tomcat **mà không đánh đổi ranh giới bảo mật của môi trường production**.

