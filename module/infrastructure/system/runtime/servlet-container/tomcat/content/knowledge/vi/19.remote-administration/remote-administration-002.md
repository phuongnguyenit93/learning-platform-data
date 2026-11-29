# Host Manager và quản lý máy chủ ảo

Một tiến trình Apache Tomcat có thể phục vụ nhiều website hoặc ứng dụng Java dưới những **tên miền (virtual host)** khác nhau mà không cần mỗi tên miền có một JVM riêng. Trong kiến trúc Tomcat, thành phần `Engine` định tuyến request đến một `Host` dựa trên tên host, còn `Context` xác định web application trong host đó. **Host Manager** là ứng dụng quản trị đi kèm một số bản phân phối Tomcat, cho phép người vận hành xem, tạo, khởi động, dừng và loại bỏ các virtual host theo quyền được cấp.

Khả năng quản lý từ xa rất mạnh: một thao tác thêm host có thể thay đổi thư mục triển khai ứng dụng, còn thao tác dừng hoặc xóa host có thể làm gián đoạn nhiều web application. Vì vậy, học Host Manager phải đi cùng bảo vệ giao diện quản trị, kiểm soát tài khoản, hiểu cách chọn host qua HTTP Host header, phân biệt TLS/SNI, quyền filesystem và quy trình thay đổi cấu hình bền vững.

Bài này sử dụng thuật ngữ và ví dụ của Tomcat 9/10/10.1/11 ở mức khái niệm chung. **Tham số Host Manager, mặc định Host và API có thể thay đổi theo nhánh Tomcat**; khi vận hành thực tế cần đối chiếu tài liệu Host Manager và `server.xml` của bản đang chạy. Các tên miền `*.example.test` là tên miền minh họa, không phải hệ thống production.

## 1. Mục tiêu và phạm vi học

Sau bài học, bạn có thể:

- Giải thích phân cấp `Service → Engine → Host → Context` của Tomcat.
- Phân biệt **virtual host** với **context path**, cổng Connector và một Tomcat instance độc lập.
- Hiểu cách DNS, HTTP Host header, `defaultHost` và `Alias` quyết định host được chọn.
- Biết Host Manager HTML và Text API làm gì, yêu cầu role nào và rủi ro bảo mật.
- Tạo cấu hình Host minh họa, bố trí appBase và deploy WAR vào host thích hợp.
- Phân biệt thay đổi cấu hình tạm trong runtime với cấu hình được lưu bền vững.
- Kiểm chứng routing bằng `curl`, quan sát log và xử lý các lỗi 401/403/404/500.
- Xây dựng quy trình quản trị có giới hạn mạng, MFA/VPN hoặc bastion, kiểm toán và rollback.

**Không nên coi Host Manager là một ứng dụng phải mở công khai cho Internet.** Nhu cầu quản trị từ xa không đồng nghĩa cho phép bất kỳ máy khách nào kết nối trực tiếp đến endpoint quản lý host.

## 2. Kiến trúc Service, Engine, Host và Context

Tomcat tổ chức chức năng phục vụ web theo các thành phần logic:

| Thành phần | Trách nhiệm chính | Ví dụ |
|---|---|---|
| `Server` | Thành phần cao nhất quản lý vòng đời instance | Một tiến trình Tomcat |
| `Service` | Liên kết Connector và một Engine | Service `Catalina` |
| `Connector` | Nhận TCP/TLS, phân tích HTTP, chuyển request vào container | 8080 hoặc 8443 |
| `Engine` | Chọn Host theo tên host của request | Engine `Catalina` |
| `Host` | Đại diện virtual host, quản lý tập Context của hostname đó | `shop.example.test` |
| `Context` | Đại diện một web application cụ thể và context path | `/orders`, `/` |

Mô hình đơn giản:

```mermaid
flowchart TB
    C["HTTP client"]
    CONN["Connector :8080 / :8443"]
    E["Engine Catalina"]
    H1["Host shop.example.test"]
    H2["Host api.example.test"]
    D["defaultHost localhost"]
    A1["Context / (ROOT.war)"]
    A2["Context /orders"]
    A3["Context /v1"]
    C --> CONN --> E
    E --> H1
    E --> H2
    E --> D
    H1 --> A1
    H1 --> A2
    H2 --> A3
```

Các host bên trong cùng Engine thường dùng chung Connector của Service. **Thêm Host không tự mở cổng TCP mới**, không tự tạo JVM mới và cũng không tự tạo DNS record. Host là đơn vị routing và triển khai ứng dụng trong Tomcat, không phải ranh giới cô lập hệ điều hành.

## 3. Virtual host khác gì context path?

Hai URL sau không chỉ khác context path:

```text
http://shop.example.test:8080/orders
http://api.example.test:8080/orders
```

Chúng có hostname khác nhau nên có thể được Engine chuyển tới **hai Host khác nhau**. Mỗi Host lại có thể có ứng dụng được ánh xạ tới `/orders`, độc lập về deployment và lifecycle.

Trong khi đó:

```text
http://shop.example.test:8080/
http://shop.example.test:8080/orders
```

có cùng hostname; Engine chọn cùng Host rồi Host lựa chọn Context gốc (`/`) hoặc Context `/orders`.

| Tình huống | Thay đổi ở lớp nào? |
|---|---|
| Khác hostname nhưng cùng port | Có thể chọn Host khác |
| Cùng hostname, khác context path | Chọn Context khác trong một Host |
| Khác port | Có thể vào Connector khác; chưa chắc là Host khác |
| Thêm `Alias` cho Host | Nhiều hostname trỏ về một Host |
| Thêm `Host` | Tạo tập virtual host mới |
| Thêm `orders.war` vào appBase | Có thể tạo Context `/orders` trong Host được deploy |

Một virtual host có thể chứa nhiều webapp. Ngược lại, cùng một WAR có thể được triển khai trên nhiều Host, nhưng đó thường là các Context khác nhau với cấu hình, session và vòng đời riêng.

## 4. Tomcat chọn Host theo HTTP Host header

Khi request HTTP/1.1 đi vào Connector, Tomcat sử dụng tên máy chủ từ request để lựa chọn virtual host trong Engine. Ví dụ:

```http
GET /orders HTTP/1.1
Host: shop.example.test:8080
```

Trình tự khái quát:

1. Connector nhận request và xác định tên host từ thông tin giao thức.
2. Engine tìm Host có `name` hoặc `Alias` phù hợp.
3. Nếu không tìm được Host tương ứng, Engine có thể chuyển request tới Host được khai báo làm `defaultHost`.
4. Trong Host đã chọn, mapper tìm Context theo request path.
5. Context chuyển request qua pipeline, Filter, Servlet, authentication và authorization phù hợp.

```mermaid
flowchart TD
    REQ["HTTP request tới Connector"]
    NAME["Đọc host name của request"]
    MATCH{"Có Host name/Alias khớp?"}
    HOST["Chọn Host tương ứng"]
    DEFAULT["Chọn Engine defaultHost"]
    CONTEXT["Tìm Context theo URI path"]
    SERVLET["Xử lý ứng dụng"]
    REQ --> NAME --> MATCH
    MATCH -->|"Có"| HOST --> CONTEXT
    MATCH -->|"Không"| DEFAULT --> CONTEXT
    CONTEXT --> SERVLET
```

**Host header là dữ liệu do client gửi** và có thể bị giả mạo. Do đó, Host mapping không thay thế authentication/authorization. Ứng dụng cũng không nên tự xây dựng password-reset URL, redirect tuyệt đối hoặc liên kết nhạy cảm từ Host header chưa được xác thực/chuẩn hóa; điều đó có thể gây **Host header injection**.

## 5. defaultHost và Alias: hai cơ chế khác nhau

`defaultHost` là thuộc tính của Engine, chỉ tên Host mặc định khi request không khớp virtual host được cấu hình. Nó không phải một cơ chế chặn hostname lạ.

`Alias` là tên thay thế được gắn vào **một Host cụ thể**. Các alias sẽ chuyển request tới cùng Host đó.

Ví dụ:

```xml
<Engine name="Catalina" defaultHost="localhost">
    <Host name="localhost" appBase="webapps"
          unpackWARs="true" autoDeploy="true" />

    <Host name="shop.example.test"
          appBase="webapps-shop"
          unpackWARs="true"
          autoDeploy="false"
          deployOnStartup="true">
        <Alias>www.shop.example.test</Alias>
    </Host>
</Engine>
```

Theo ví dụ:

- `shop.example.test` và `www.shop.example.test` đến cùng Host.
- `unknown.example.test` có thể rơi vào Host `localhost` vì Engine dùng `defaultHost="localhost"`.
- `Alias` không tự tạo DNS record hoặc certificate TLS hợp lệ cho tên alias.
- Cần bảo đảm Host mặc định không vô tình chứa ứng dụng quản trị hay chức năng nhạy cảm.

Nếu muốn từ chối hostname không được hỗ trợ, cần cấu hình reverse proxy/gateway, Host/alias mapping và chính sách ứng dụng phù hợp thay vì chỉ dựa vào defaultHost.

## 6. Thuộc tính quan trọng của Host trong server.xml

Các thuộc tính Host thường được vận hành viên xem xét:

| Thuộc tính | Tác dụng | Lưu ý |
|---|---|---|
| `name` | Hostname chính | Phải phù hợp tên request, thường dùng FQDN |
| `appBase` | Thư mục cơ sở để deploy ứng dụng | Có thể tương đối với `CATALINA_BASE` hoặc tuyệt đối |
| `autoDeploy` | Kiểm soát khả năng kiểm tra/hot-deploy khi server đang chạy | Tắt khi muốn kiểm soát thay đổi bằng pipeline |
| `deployOnStartup` | Cho phép deploy ứng dụng lúc Host khởi động | Khác với autoDeploy runtime |
| `unpackWARs` | Kiểm soát giải nén WAR khi deploy | Ảnh hưởng quyền ghi và hành vi tài nguyên |
| `deployXML` | Kiểm soát việc sử dụng context descriptor có trong ứng dụng theo cấu hình | Cần cân nhắc với WAR không tin cậy |
| `xmlBase` | Vị trí context descriptor của Host | Mặc định theo cấu trúc config của Engine/Host |
| `createDirs` | Liên quan việc tạo thư mục deployment cần thiết | Phụ thuộc quyền filesystem |
| `Alias` | Định nghĩa một hoặc nhiều hostname phụ | Cần DNS/TLS đồng bộ |

Không dùng một giá trị mặc định được nhớ từ bản Tomcat khác để quyết định an toàn. Kiểm tra đúng phiên bản nhánh, cấu hình global `conf/context.xml`, ứng dụng và mức độ tin cậy của WAR.

**Lưu ý về quyền:** `unpackWARs="true"` cùng deployment động có thể đòi hỏi Tomcat được ghi thư mục appBase. Mô hình immutable đặt WAR/Context dưới quyền deployer thường nên phân tách bước giải nén/deploy và không cấp quyền ghi toàn bộ code cho tài khoản chạy Tomcat.

## 7. DNS, virtual host và HTTP Host header liên hệ ra sao?

DNS giúp client xác định IP cần kết nối nhưng **DNS không phải cấu hình Host của Tomcat**. Một DNS record `shop.example.test → 192.0.2.10` chỉ giúp client tới đúng địa chỉ mạng. Tomcat vẫn phải có Host name/alias phù hợp để định tuyến request.

Quy trình:

```mermaid
flowchart LR
    DNS["DNS: shop.example.test → IP"]
    CLIENT["HTTP client"]
    CONN["Connector TCP :8080"]
    ENGINE["Engine: map host"]
    HOST["Host shop.example.test"]
    CONTEXT["Context /orders"]
    DNS --> CLIENT --> CONN --> ENGINE --> HOST --> CONTEXT
```

Điều cần phân biệt:

- **DNS A/AAAA/CNAME** quyết định cách client đến một IP hoặc tên khác.
- **HTTP Host header** cho biết logical hostname mà client muốn truy cập.
- **Tomcat Host name/Alias** quyết định logical virtual host trong Engine.
- **TLS SNI** là tên do TLS client gửi trong handshake để chọn certificate/TLS configuration trước khi HTTP request được giải mã.

Ví dụ một DNS record đã thay nhưng Tomcat vẫn trả nội dung từ Host mặc định: cần kiểm tra Host header, alias, Host mapper và proxy thay vì chỉ tiếp tục sửa DNS.

## 8. Virtual host không tự đồng nghĩa TLS virtual host

Khi Connector nhận HTTPS trực tiếp, TLS handshake diễn ra **trước** khi Tomcat xử lý HTTP Host header. Vì vậy, chọn server certificate dựa trên TLS SNI/`SSLHostConfig` là bước riêng với lựa chọn `Host`.

```mermaid
sequenceDiagram
    participant B as Browser
    participant T as HTTPS Connector
    participant E as Engine
    participant H as Host
    B->>T: TLS ClientHello, SNI=shop.example.test
    T-->>B: Certificate cho tên phù hợp
    B->>B: Kiểm tra CA, SAN, thời hạn
    B->>T: GET /orders, Host: shop.example.test
    T->>E: HTTP request sau TLS handshake
    E->>H: Map hostname và Context
    H-->>B: HTTP response qua TLS
```

Thêm Host bằng Host Manager **không tự**:

- Cấp certificate mới cho hostname.
- Cấu hình SNI hay `SSLHostConfig` của Connector.
- Thêm trust anchor vào client.
- Đảm bảo tên alias có trong Subject Alternative Name (SAN).
- Cấu hình backend HTTPS nếu proxy đứng trước Tomcat.

Nếu TLS kết thúc ở reverse proxy, certificate mà trình duyệt thấy thuộc proxy; việc thêm Host trong Tomcat chỉ ảnh hưởng định tuyến phía sau proxy nếu Host header được chuyển tiếp phù hợp.

## 9. Host Manager là gì?

Host Manager là **web application quản trị virtual host** của Tomcat. Nó khác với ứng dụng **Manager** dùng để quản lý các web application/Context trong một Host.

Các endpoint thường gặp nếu ứng dụng được cài đặt:

- `/host-manager/html`: giao diện quản trị Host bằng HTML.
- `/host-manager/text/`: giao diện lệnh dạng text dành cho automation.
- `/manager/html` và `/manager/text/`: quản lý web applications/Context, **không phải** Host Manager.

Host Manager có thể cung cấp các thao tác như:

| Thao tác | Ý nghĩa |
|---|---|
| **List** | Xem danh sách virtual host đã biết |
| **Add** | Thêm virtual host mới và thuộc tính liên quan |
| **Start** | Khởi động Host đang ở trạng thái dừng |
| **Stop** | Dừng Host, ảnh hưởng các ứng dụng trong Host đó |
| **Remove** | Loại Host khỏi container runtime |
| **Persist** | Cố lưu thay đổi cấu hình Host vào cấu hình Tomcat theo khả năng hỗ trợ |

**Host Manager không phải panel quản trị hệ điều hành**: nó không thay cho quản lý DNS, firewall, JDK, service account, proxy, PKI hay CI/CD.

Ứng dụng Host Manager có thể không được cài trong image/container tối giản. Truy cập `/host-manager/html` báo 404 không nhất thiết là lỗi Tomcat: có thể đơn giản là ứng dụng không được phân phối/deploy.

## 10. Các role của Host Manager: admin-gui và admin-script

Host Manager phân biệt hai loại quyền quản trị chính:

| Role | Mục đích | Nguy cơ khi bị lạm dụng |
|---|---|---|
| `admin-gui` | Sử dụng giao diện HTML | Người dùng có thể thao tác Host qua browser |
| `admin-script` | Sử dụng Text API/automation | Script hoặc API client có thể tự động thay đổi Host |

Các role này **khác** `manager-gui` và `manager-script` của ứng dụng Manager.

Cần áp dụng least privilege:

- Không cấp cả `admin-gui` và `admin-script` cho cùng một tài khoản nếu không cần; dùng tài khoản riêng cho người vận hành và automation.
- Không dùng `admin-script` cho tài khoản dùng duyệt web thường ngày: giảm nguy cơ CSRF hoặc credential exposure ảnh hưởng automation endpoint.
- Không cấp `manager-script` chỉ vì người dùng cần xem Host.
- Có quy trình duyệt, rotate/revoke credentials và audit cho account quản trị.
- Không dùng credential ứng dụng nghiệp vụ hoặc tài khoản mặc định cho Host Manager.

Ví dụ user/role minh họa trong Tomcat UserDatabase (không phải credential production):

```xml
<tomcat-users>
    <role rolename="admin-gui" />
    <role rolename="admin-script" />
    <user username="host-operator"
          password="REPLACE_USING_APPROVED_CREDENTIAL_PROCESS"
          roles="admin-gui" />
    <user username="host-automation"
          password="REPLACE_USING_APPROVED_CREDENTIAL_PROCESS"
          roles="admin-script" />
</tomcat-users>
```

Ví dụ không phải cấu hình hoàn chỉnh của Realm; role chỉ có hiệu lực khi Realm của Tomcat thực sự tham chiếu đúng nguồn user/role. Không dùng password mẫu hoặc lưu mật khẩu plaintext trong repository. Cần tuân thủ chính sách credential hashing, secret management và authentication thực tế của môi trường.

## 11. Mặc định bảo vệ Host Manager: hạn chế IP nguồn

Nhiều bản phân phối Tomcat cấu hình ứng dụng Host Manager chỉ cho phép truy cập từ loopback qua một Valve trong Context, nhằm tránh phơi bày giao diện quản trị ra mạng.

Ví dụ dạng Context minh họa:

```xml
<Context privileged="true">
    <Valve className="org.apache.catalina.valves.RemoteAddrValve"
           allow="127\.\d+\.\d+\.\d+|::1|0:0:0:0:0:0:0:1" />
</Context>
```

Các biểu thức chính xác và vị trí cấu hình phụ thuộc bản Tomcat. Một policy `RemoteAddrValve` dựa trên địa chỉ nguồn mà Tomcat thấy; nếu Tomcat ở sau reverse proxy, địa chỉ đó có thể là proxy chứ không phải người dùng thực.

**Không đơn giản xóa Valve để truy cập từ xa.** Phương án quản trị an toàn hơn thường là dùng bastion, SSH tunnel, VPN hoặc kênh quản trị có hạn chế mạng mạnh, rồi giữ giới hạn nguồn cùng HTTPS/authorization phù hợp.

Ví dụ SSH tunnel từ máy quản trị đã được xác thực tới một host bastion/Tomcat cho phép SSH, khi Tomcat chỉ lắng nghe loopback bên máy đích:

```bash
ssh -L 18080:127.0.0.1:8080 ops@example-bastion.test
```

Sau khi tunnel được thiết lập và được phép, trình duyệt trên máy quản trị truy cập `http://127.0.0.1:18080/host-manager/html`. Tùy topology, `127.0.0.1:8080` phía bên kia tunnel là loopback **của host SSH endpoint**, không tự động là loopback của một Tomcat node nằm ở host khác. Cần cấu hình đích tunnel theo topology thực và không mở local forwarding cho mạng không tin cậy.

Nếu proxy chuyển tiếp header `X-Forwarded-For`, không được tin header do client tự gửi làm căn cứ mở whitelist. Chỉ cấu hình `RemoteIpValve` với proxy tin cậy và chính sách chặn spoofing, nếu thật sự cần dùng địa chỉ client từ proxy.

## 12. Phân biệt authentication và network authorization

Bảo vệ Host Manager cần nhiều lớp:

```mermaid
flowchart TD
    ADMIN["Operator/Automation"]
    NET{"Có thuộc mạng/VPN/bastion được phép?"}
    TLS{"Kênh HTTPS hoặc tunnel an toàn?"}
    VALVE{"Có qua IP restriction Valve?"}
    AUTH{"Realm xác thực được danh tính?"}
    ROLE{"Có admin-gui hoặc admin-script phù hợp?"}
    ACTION["Thao tác Host Manager"]
    DENY["Từ chối/ghi nhận audit"]
    ADMIN --> NET
    NET -->|"Không"| DENY
    NET -->|"Có"| TLS
    TLS -->|"Không"| DENY
    TLS -->|"Có"| VALVE
    VALVE -->|"Không"| DENY
    VALVE -->|"Có"| AUTH
    AUTH -->|"Không"| DENY
    AUTH -->|"Có"| ROLE
    ROLE -->|"Không"| DENY
    ROLE -->|"Có"| ACTION
```

**Role không thay thế firewall; firewall không thay thế role.** Một operator ở VPN vẫn cần đúng role và một script có credential hợp lệ vẫn không nên được chạy từ bất kỳ địa chỉ Internet nào.

Nếu cần audit nghiêm ngặt, kết hợp log Host Manager, reverse proxy/bastion access log, hệ thống change request và logging ứng dụng, nhưng tuyệt đối không ghi mật khẩu hay Authorization header nguyên văn.

## 13. Sử dụng giao diện HTML Host Manager

Nếu ứng dụng được cài và tài khoản có `admin-gui`, giao diện HTML cho phép xem danh sách host và thực hiện các thao tác được hỗ trợ.

Quy trình an toàn trên **môi trường staging**:

1. Đảm bảo kết nối tới Host Manager qua kênh quản trị đã bảo vệ, như SSH tunnel hoặc VPN.
2. Truy cập `/host-manager/html` trên endpoint quản trị.
3. Xác thực bằng user có role `admin-gui`.
4. Xem danh sách host, name, aliases, appBase và trạng thái.
5. Đối chiếu cấu hình hiện tại với cấu hình dự kiến trong change request.
6. Thử thêm một virtual host mới chỉ trong môi trường kiểm thử.
7. Kiểm tra routing và deployment của host mới.
8. Nếu dùng thao tác Persist, kiểm tra file cấu hình đã được cập nhật đúng và backup trước đó.
9. Dọn host thử nghiệm theo quy trình và xác nhận host không còn được định tuyến.

Không thao tác Stop/Remove trên host đang nhận lưu lượng production mà không có maintenance/canary/rollback plan. Một Host có thể chứa nhiều Context nên phạm vi tác động lớn hơn chỉ một WAR.

Giao diện HTML có thể có cơ chế chống CSRF và session management tùy bản Tomcat. Dù vậy, không mở quản trị trên cùng phiên browser thông thường để truy cập website không tin cậy nếu có thể tách profile/operator workstation.

## 14. Text API: xem danh sách host

Text API phù hợp cho automation có kiểm soát. Những lệnh phổ biến thuộc không gian `/host-manager/text/`. Bắt đầu bằng tác vụ **chỉ đọc**:

```bash
# Chạy qua kênh quản trị nội bộ/tunnel đã bảo vệ.
# curl sẽ yêu cầu nhập mật khẩu, tránh đưa password vào history.
curl --fail-with-body --basic --user host-automation \
  http://127.0.0.1:18080/host-manager/text/list
```

`--fail-with-body` có trong các phiên bản curl mới; với curl cũ có thể dùng `-i` và tự kiểm tra HTTP status. Lệnh giả định tunnel tới Host Manager ở `127.0.0.1:18080` đã được thiết lập. Endpoint management này không nên truy cập qua HTTP qua mạng không tin cậy.

Đầu ra thường là text thể hiện tình trạng thành công/lỗi, tiếp theo danh sách host và thuộc tính/trạng thái theo format của phiên bản Tomcat. **Automation không nên parse dựa vào ví dụ output chưa kiểm chứng**. Hãy đọc response thật của bản Tomcat mục tiêu và kiểm tra status cùng thông điệp kết quả.

Khi Script account không có `admin-script`, có thể gặp HTTP 403 dù username/password hợp lệ.

## 15. Text API: thêm virtual host có kiểm soát

Host Manager thường hỗ trợ một thao tác `add` để thêm Host động. Ví dụ **mang tính hướng dẫn trong staging**, không tự chạy trên production:

```bash
curl --basic --user host-automation \
  --get \
  --data-urlencode 'name=preview.example.test' \
  --data-urlencode 'appBase=/srv/tomcat-preview/webapps' \
  --data-urlencode 'aliases=www.preview.example.test' \
  --data-urlencode 'autoDeploy=off' \
  --data-urlencode 'deployOnStartup=on' \
  --data-urlencode 'unpackWARs=off' \
  http://127.0.0.1:18080/host-manager/text/add
```

Các tham số chính:

| Tham số | Ý nghĩa |
|---|---|
| `name` | Tên virtual host chính |
| `appBase` | Thư mục deployment của Host |
| `aliases` | Danh sách tên thay thế, định dạng phân tách theo API phiên bản |
| `autoDeploy` | Kiểm soát deploy trong lúc runtime |
| `deployOnStartup` | Kiểm soát deploy khi Host khởi động |
| `deployXML` | Kiểm soát deploy context XML theo chính sách |
| `unpackWARs` | Kiểm soát việc bung WAR |
| `manager` | Tùy API/phiên bản, liên quan việc tạo/triển khai Manager cho host mới |

Các tham số và giá trị `on/off` ở trên là mẫu thường gặp trong Host Manager Text API; phải đối chiếu cách diễn giải, giá trị mặc định và biến thể cú pháp của **phiên bản đang chạy**. Một số phiên bản có thêm tham số hoặc không hỗ trợ tùy chọn như ví dụ. Không coi response HTTP 200 đơn thuần là bằng chứng thành công: Text API có thể trả thông báo trạng thái nghiệp vụ trong response body.

**Điểm rủi ro:** thao tác `add` có thể yêu cầu Tomcat tạo appBase hoặc ghi file theo cấu hình. Nếu service account không có quyền cần thiết, thất bại là điều bình thường của mô hình immutable. Trong production, cấu hình Host bằng artifact được quản lý và deploy qua pipeline có thể phù hợp hơn việc cấp quyền ghi rộng cho Host Manager.

## 16. Start, stop, remove và persist: các hành động khác nhau

Những tác vụ quản trị có ý nghĩa rất khác nhau:

| Lệnh/ý niệm | Tác động chính | Cần chú ý |
|---|---|---|
| `list` | Quan sát danh sách Host | Thường chỉ đọc |
| `start` | Bắt đầu vòng đời Host đã tồn tại | Có thể khởi động Context và mở dịch vụ |
| `stop` | Dừng Host | Các ứng dụng trong Host có thể ngừng nhận request |
| `remove` | Loại Host khỏi runtime container | Ảnh hưởng mapping; không mặc định xóa toàn bộ dữ liệu trên đĩa |
| `persist` | Cố lưu cấu hình Host runtime vào file cấu hình được hỗ trợ | Có thể yêu cầu quyền ghi `server.xml` và khả năng persistence của Tomcat |

Ví dụ URL dạng khái niệm của Text API:

```text
/host-manager/text/start?name=preview.example.test
/host-manager/text/stop?name=preview.example.test
/host-manager/text/remove?name=preview.example.test
/host-manager/text/persist
```

Đây là endpoint **thay đổi trạng thái**. Không đặt chúng thành thẻ ảnh, link công khai, cron không kiểm soát hoặc health check. Không dùng `curl` để gửi các lệnh thay đổi host khi chưa có change request và môi trường thử nghiệm phù hợp.

**Stop không đồng nghĩa Remove**; **Remove không đồng nghĩa xóa appBase trên đĩa**; **Persist không đồng nghĩa rollout đồng bộ sang mọi Tomcat node**. Sau mỗi thao tác cần kiểm tra phản hồi, Host list, HTTP routing và log.

## 17. Runtime configuration và cấu hình bền vững

Thay đổi Host qua Host Manager có thể tồn tại trong **runtime memory của Tomcat**, trong khi cấu hình `server.xml` chưa thay đổi. Khi restart, Tomcat có thể xây dựng lại Host từ cấu hình bền vững và làm mất host được tạo động nếu chưa được persist.

```mermaid
flowchart TD
    ADD["Host Manager: add"]
    LIVE["Host được thêm trong runtime"]
    PERSIST{"Persist thành công?"}
    FILE["Cấu hình được ghi vào nguồn bền vững"]
    TEMP["Chỉ có trong runtime"]
    RESTART["Tomcat restart"]
    KEEP["Host được tạo lại từ cấu hình"]
    GONE["Host có thể biến mất"]
    ADD --> LIVE --> PERSIST
    PERSIST -->|"Có"| FILE --> RESTART --> KEEP
    PERSIST -->|"Không/chưa làm"| TEMP --> RESTART --> GONE
```

**Không nên cấp quyền ghi `server.xml` cho user chạy Tomcat chỉ để dễ Persist** nếu mô hình hardening yêu cầu Tomcat không được sửa cấu hình. Cách tiếp cận kiểm soát tốt hơn có thể là:

1. Host Manager được dùng thử thay đổi trên staging.
2. Cấu hình `Host` tương ứng được ghi trong repository hạ tầng.
3. CI/CD kiểm tra thay đổi và triển khai file cấu hình.
4. Tomcat được restart/rolling restart theo kế hoạch.
5. Routing, TLS, Context, access log được kiểm chứng.
6. Có bản cấu hình cũ cho rollback.

Một số phiên bản/thiết lập có thể từ chối Persist do hạn chế quyền hoặc khả năng lưu. Cần ghi rõ lỗi thay vì tự nới ACL cấu hình trên production.

## 18. Cấu hình Host tĩnh bằng server.xml

Với hệ thống cần tính lặp lại và kiểm toán, cấu hình Host tĩnh trong `server.xml` thường dễ quản lý qua IaC hơn.

Ví dụ **đoạn cấu hình**, không phải file `server.xml` hoàn chỉnh:

```xml
<Engine name="Catalina" defaultHost="localhost">

    <Host name="localhost"
          appBase="webapps"
          autoDeploy="false"
          deployOnStartup="true"
          unpackWARs="false" />

    <Host name="shop.example.test"
          appBase="/srv/tomcat-shop/webapps"
          autoDeploy="false"
          deployOnStartup="true"
          unpackWARs="false">
        <Alias>www.shop.example.test</Alias>
    </Host>

    <Host name="api.example.test"
          appBase="/srv/tomcat-api/webapps"
          autoDeploy="false"
          deployOnStartup="true"
          unpackWARs="false" />

</Engine>
```

Cần kiểm tra:

- `defaultHost` trỏ đúng Host đã khai báo.
- Các Host name/alias không vô tình trùng nhau.
- appBase tồn tại, đường dẫn đúng và permissions phù hợp với tài khoản chạy Tomcat.
- Các ứng dụng cần `getRealPath()` hoặc tài nguyên giải nén có tương thích với `unpackWARs=false` không.
- Chính sách deploy XML/Context, access logging và TLS đã được thiết kế rõ.
- Khi sửa cấu hình, có backup, kiểm tra XML và restart phù hợp.

Không cố đặt một `Host` ở ngoài `Engine` hoặc coi Host là một Connector. Phân cấp container trong Tomcat phải nhất quán.

## 19. appBase: nơi ứng dụng của Host được tìm thấy

`appBase` xác định thư mục mà Host dùng để deploy ứng dụng, không phải thư mục chứa DNS record hoặc private key TLS.

Ví dụ:

```text
/srv/tomcat-shop/webapps/
  ROOT.war
  orders.war

/srv/tomcat-api/webapps/
  ROOT.war
  v1.war
```

Trong Host `shop.example.test`:

- `ROOT.war` thường ánh xạ thành Context root `/`.
- `orders.war` thường ánh xạ thành `/orders`.

Trong Host `api.example.test`, file `v1.war` thường thành Context `/v1`. Cùng tên WAR ở hai appBase không phải cùng một Context object.

**Không đặt appBase của host này lồng một cách tùy tiện bên trong appBase của host khác.** Tomcat có thể quét/triển khai không đúng ý khi cây thư mục chồng nhau. Các thư mục deploy nên tách biệt, có owner và quyền rõ ràng.

## 20. Context descriptor theo từng virtual host

Tomcat có thể quản lý Context descriptor riêng theo Engine và Host, thường theo mẫu:

```text
CATALINA_BASE/conf/
  Catalina/
    shop.example.test/
      orders.xml
    api.example.test/
      v1.xml
```

Tên `Catalina` là Engine name trong ví dụ; tên thư mục tiếp theo là Host name. File descriptor theo Context giúp quản lý một ứng dụng cụ thể, ví dụ docBase, JNDI Resource hoặc session configuration theo ứng dụng.

Ví dụ một descriptor giản lược:

```xml
<Context docBase="/srv/releases/orders-2026-11.war"
         reloadable="false">
    <!-- Resource và cấu hình Context được quản lý tại đây. -->
</Context>
```

Trong mô hình này, tên file descriptor có ý nghĩa đối với context path theo quy tắc Tomcat. Không tự đặt `path` vào mọi Context descriptor bên ngoài rồi giả định Tomcat sẽ dùng như mong muốn. Cần tuân thủ quy tắc deployment naming của phiên bản Tomcat.

Để deploy có kiểm soát, nên phân biệt:

- **Host configuration:** logical hostname, appBase, autoDeploy, aliases.
- **Context configuration:** app cụ thể, docBase, JNDI, session/loader.
- **Application artifact:** WAR và dependency.
- **Proxy/DNS/TLS configuration:** tuyến truy cập từ phía người dùng.

## 21. Manager và Host Manager: tránh nhầm thao tác

Hai ứng dụng quản trị có quyền khác nhau:

| Tiêu chí | Tomcat Manager | Tomcat Host Manager |
|---|---|---|
| Đối tượng quản trị | Web application/Context | Virtual host/Host |
| Giao diện HTML thường gặp | `/manager/html` | `/host-manager/html` |
| Text API thường gặp | `/manager/text/` | `/host-manager/text/` |
| Role GUI | `manager-gui` | `admin-gui` |
| Role script | `manager-script` | `admin-script` |
| Thao tác điển hình | Deploy/undeploy/reload WAR | Add/remove/start/stop Host |

Thao tác `Manager deploy` vào một Host có thể không ảnh hưởng Host khác. Ngược lại, thao tác `Host Manager stop` có thể dừng tất cả ứng dụng trong Host đích.

Không cấp toàn bộ role Manager và Host Manager cho cùng một service account nếu không thực sự cần; tách theo chức năng và kiểm toán.

## 22. Reverse proxy và Host header forwarding

Production thường có Nginx, Apache httpd, ingress hoặc load balancer phía trước Tomcat:

```mermaid
flowchart LR
    C["Browser"]
    P["Reverse proxy :443"]
    T["Tomcat Connector :8080"]
    E["Engine"]
    S["Host shop.example.test"]
    A["Host api.example.test"]
    C -->|"HTTPS"| P
    P -->|"HTTP/HTTPS backend"| T --> E
    E --> S
    E --> A
```

Proxy cần chuyển **logical host** tới Tomcat theo chính sách routing. Nếu proxy luôn gửi Host là `127.0.0.1:8080`, Engine có thể chọn defaultHost thay vì Host mong muốn. Ngược lại, forwarding mọi giá trị Host từ Internet mà không kiểm tra có thể gây Host header injection hoặc làm lộ Host nội bộ.

Nguyên tắc:

1. Edge proxy chỉ chấp nhận hostname được phê duyệt.
2. Mỗi hostname được route tới backend phù hợp.
3. Proxy gửi Host header đã được validate/cố định theo route, nếu cần Tomcat tự chọn Host.
4. TLS certificate phía edge phù hợp với hostname public.
5. Backend network chỉ cho trusted proxy truy cập.
6. Các header Forwarded/X-Forwarded-* chỉ được tin từ proxy đã xác thực và chống spoofing.
7. Host Manager không được route công khai chỉ vì host nghiệp vụ chạy trên cùng Connector.

Nếu một API có nhiều Host logic nhưng reverse proxy route riêng từng backend, vẫn cần kiểm tra Host selection và defaultHost để không lẫn dữ liệu tenant.

## 23. Kiểm tra mapping bằng curl trước khi đổi DNS

Khi kiểm tra Host trên một Tomcat staging lắng nghe `127.0.0.1:8080`, có thể gửi Host header trực tiếp:

```bash
curl -i -H 'Host: shop.example.test' \
  http://127.0.0.1:8080/

curl -i -H 'Host: api.example.test' \
  http://127.0.0.1:8080/v1/
```

Phép thử này kiểm tra HTTP Host mapping trong Tomcat, **không kiểm tra DNS hoặc TLS hostname verification**.

Để kiểm tra HTTPS trực tiếp bằng cả hostname/SNI và IP mong muốn (với certificate và CA tin cậy đã được cấu hình), có thể dùng:

```bash
curl -i --resolve shop.example.test:8443:127.0.0.1 \
  https://shop.example.test:8443/

curl -i --resolve api.example.test:8443:127.0.0.1 \
  https://api.example.test:8443/
```

`--resolve` cho curl dùng IP được chỉ định mà vẫn giữ hostname URL để kiểm tra certificate/SNI theo cấu hình TLS; không dùng `-k` để bỏ xác minh chứng chỉ rồi kết luận HTTPS an toàn.

Các bài test cần đối chiếu response đặc trưng của Context và log; HTTP 200 chưa chứng minh client được route đúng Host nếu cả hai Host trả cùng nội dung. Dùng endpoint hoặc header chẩn đoán nội bộ không lộ dữ liệu nhạy cảm để phân biệt.

## 24. Xác minh host và Context thực tế trong log

Khi Host routing sai, kiểm tra nhiều lớp:

- Access log tại edge/proxy: hostname public, backend được chọn, status.
- Access log trong Tomcat: request host, URI, virtual host và Context nếu log pattern hỗ trợ.
- Catalina/Host deploy logs: Host đã start chưa, appBase có scan đúng không, WAR/Context được triển khai hay không.
- Host Manager Text API `list`: Host đã được đăng ký và trạng thái.
- Network: Connector bind, DNS, proxy route và firewall.
- TLS: SNI/certificate ở edge hoặc Connector tương ứng.

Một `AccessLogValve` có thể được đặt ở Engine, Host hoặc Context, với phạm vi ghi log khác nhau. Ví dụ cấu hình một Host có access log riêng:

```xml
<Host name="shop.example.test"
      appBase="webapps-shop"
      autoDeploy="false"
      deployOnStartup="true">

    <Valve
        className="org.apache.catalina.valves.AccessLogValve"
        directory="logs"
        prefix="shop_access"
        suffix=".log"
        pattern="%h %l %u %t &quot;%r&quot; %s %b" />

</Host>
```

Vị trí ghi log phải writable bởi tài khoản chạy Tomcat, có rotation/retention phù hợp. Nếu đặt nhiều Valve, tránh log trùng ngoài ý muốn. Không log thông tin đăng nhập, session ID hoặc Authorization header.

## 25. Quyền filesystem và hardening khi tạo Host

Một Host có thể yêu cầu appBase riêng. Nếu tài khoản chạy Tomcat có quyền ghi quá rộng, một vụ xâm nhập WAR có thể thay WAR hoặc tạo tài nguyên triển khai mới.

Mô hình được khuyến nghị cho production kiểm soát bằng CI/CD:

| Đường dẫn | Chủ sở hữu lý tưởng | Quyền Tomcat |
|---|---|---|
| `CATALINA_HOME/bin`, `lib` | root/installer/deployer | Chỉ đọc/thực thi cần thiết |
| `CATALINA_BASE/conf`, `server.xml` | ops/deployer | Đọc, không ghi |
| appBase/WAR đã phê duyệt | CI/deployer | Đọc; không ghi nếu deployment immutable |
| `logs`, `work`, `temp` | Service account hoặc policy riêng | Ghi theo nhu cầu |
| TLS keystore/private key | PKI/ops | Đọc đúng file cần thiết |
| Host Manager app | Package/deployer | Không ghi artifact |
| File upload của ứng dụng | Phân vùng dữ liệu riêng | Ghi đúng vùng, không đặt trong appBase |

Nếu muốn Host Manager tự thêm appBase, tạo Manager cho host mới hoặc Persist cấu hình, thao tác có thể vướng mô hình read-only. Đây là **trade-off kiến trúc**: không tự nâng Tomcat lên root hoặc cấp quyền sửa `server.xml` chỉ để Host Manager tiện hơn.

Nếu cần admin động, hãy cung cấp một control plane có phân quyền, audit và workflow được phê duyệt, thay vì mở rộng quyền của web-facing JVM.

## 26. Nhiều node Tomcat: Host Manager không tự đồng bộ cluster

Trong một hệ thống có ba node Tomcat phía sau load balancer, Host Manager trên **node A** chỉ thao tác container của node A, trừ khi có hệ thống bên ngoài chủ động triển khai/cấu hình các node khác.

```mermaid
flowchart TB
    LB["Load balancer"]
    A["Tomcat node A<br/>Host shop"]
    B["Tomcat node B<br/>Host shop"]
    C["Tomcat node C<br/>Host shop"]
    CFG["GitOps / IaC / CI-CD"]
    LB --> A
    LB --> B
    LB --> C
    CFG -. "Đồng bộ config + WAR" .-> A
    CFG -. "Đồng bộ config + WAR" .-> B
    CFG -. "Đồng bộ config + WAR" .-> C
```

Nếu thêm một Host chỉ ở node A nhưng load balancer tiếp tục gửi request đến B/C, người dùng có thể gặp kết quả không nhất quán: Host mặc định, 404, certificate mismatch hoặc ứng dụng khác.

Các yếu tố cần triển khai đồng bộ:

- DNS và route ở edge/load balancer.
- Host name/alias và defaultHost của mỗi node.
- appBase/Context/WAR phiên bản tương ứng.
- TLS/SNI ở vị trí thực sự kết thúc HTTPS.
- Session strategy: sticky session, replication hoặc external session store nếu cần.
- Access logging và monitoring per host.
- Cấu hình proxy trust và firewall.

**Host Manager không phải một distributed control plane.** Với production cluster, ưu tiên pipeline áp dụng cấu hình từng node và có kiểm tra drift/rollback.

## 27. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra |
|---|---|---|
| `/host-manager/html` trả 404 | Host Manager chưa được cài/deploy, sai Context hoặc chưa start | Kiểm tra package/webapp và deploy logs |
| Trả 401 hoặc hiện cửa sổ đăng nhập | Chưa cung cấp credential hoặc Realm không xác thực | Realm/user credentials, authentication flow |
| Trả 403 | Thiếu `admin-gui`/`admin-script` hoặc bị IP restriction Valve chặn | Role và nguồn IP thực tế |
| Host có trong list nhưng request vào defaultHost | Host header sai, alias thiếu hoặc proxy không forward đúng | `curl -H 'Host: ...'`, proxy route, Engine config |
| Thêm Host báo lỗi appBase | Đường dẫn không tồn tại, không có quyền tạo/đọc/ghi hoặc tham số không phù hợp | Filesystem, ACL, Tomcat logs |
| Thêm Host runtime thành công, restart thì biến mất | Chưa Persist hoặc cấu hình bền vững khác runtime | `server.xml`, quy trình IaC |
| Stop Host khiến nhiều ứng dụng mất truy cập | Host chứa nhiều Context | Xem phạm vi Host trước khi Stop |
| Remove Host nhưng file vẫn tồn tại | Loại host runtime không đồng nghĩa xóa artifact/dữ liệu | AppBase, backup và quy trình cleanup riêng |
| HTTP vào đúng Host nhưng HTTPS lỗi certificate | TLS SNI/certificate riêng với HTTP Host mapping | TLS endpoint, SSLHostConfig, SAN |
| `curl --resolve` thành công, DNS vẫn sai | DNS record, TTL hoặc proxy chưa đổi | DNS authoritative/cache và edge route |
| 502 từ reverse proxy | Backend down, sai port, TLS hoặc timeout | Proxy logs và Connector status |
| Host Manager thao tác được trên node A nhưng không trên node B | Cấu hình hoặc role/manager không đồng nhất | IaC rollout, deploy và node inventory |
| Persist thất bại | Không có quyền sửa file hoặc Tomcat không hỗ trợ đường ghi mong muốn | Logs, `server.xml`, filesystem policy |
| Host thêm được nhưng app trả 404 | Không có Context đúng path, WAR không deploy hoặc docBase sai | appBase, deployOnStartup/autoDeploy, context logs |
| Alias chạy ở HTTP nhưng không qua HTTPS | DNS/proxy/certificate SAN/SNI thiếu cho alias | Cert chain, edge routing và SSLHostConfig |
| Đăng nhập GUI thành công nhưng Text API bị từ chối | Tài khoản chỉ có `admin-gui` | Phân biệt admin-gui và admin-script |

Phân biệt **mã HTTP do proxy trả** với **mã do Host Manager/Tomcat trả**. Luôn đối chiếu log ở đúng tầng; không sửa bảo mật để “hết 403” trước khi xác định request bị chặn do role hay policy mạng.

## 28. Quy trình thay đổi production có kiểm soát

Một quy trình quản trị Host an toàn có thể triển khai như sau:

1. **Ghi nhận yêu cầu:** hostname/aliases, mục đích, chủ sở hữu, appBase, URL Context và thời hạn vận hành.
2. **Xác minh tên miền:** DNS ownership, certificate/SNI, route của proxy và nguy cơ trùng Host.
3. **Thiết kế quyền:** ai được dùng GUI/Text API; có cần Host Manager hay cấu hình qua CI/CD là đủ.
4. **Chuẩn bị artifact:** WAR, Context descriptor, JNDI Resource và file permissions.
5. **Thử trên staging:** Host mapping với `curl -H 'Host: ...'`, TLS với `--resolve`, smoke test nghiệp vụ.
6. **Chuẩn bị rollback:** bản `server.xml` cũ, artifact cũ, cấu hình proxy và DNS.
7. **Triển khai từng bước:** thay đổi cấu hình trên node có kiểm soát; tránh Stop/Remove host đang nhận tải mà không drain traffic.
8. **Kiểm chứng:** trạng thái Host, Context, TLS, access log, lỗi 4xx/5xx và health checks.
9. **Kiểm tra persistence:** restart/canary restart để đảm bảo Host thực sự tồn tại sau khởi động.
10. **Hoàn tất audit:** ghi thời điểm, actor, change ID, kết quả kiểm thử và cấu hình cuối.

Nếu hostname quản trị phải truy cập từ xa, dùng VPN/bastion/SSH tunnel, MFA (ở lớp điều khiển phù hợp), tài khoản tách biệt và giới hạn mạng. Đừng tự động biến Host Manager thành public route chỉ để giảm thao tác SSH.

## 29. Bài thực hành: tạo và xác minh virtual host trên staging

Bài thực hành tập trung vào **quan sát routing**, không cần mở quyền quản trị công khai.

### Chuẩn bị

- Một Tomcat staging có Host mặc định hoạt động.
- Hai tên thử nghiệm `shop.example.test` và `api.example.test`.
- Hai WAR đơn giản với endpoint trả dấu hiệu phân biệt, ví dụ `name=shop` và `name=api`.
- Người vận hành có quyền thay cấu hình của staging, không dùng credential production.
- Nếu Host Manager không cài, có thể cấu hình hai `Host` bằng `server.xml` thay vì cài một giao diện quản trị mới.

### Thực hiện

1. Xem `Engine name` và `defaultHost` của staging.
2. Tạo appBase riêng cho hai Host bằng pipeline/deployer.
3. Cấu hình hai Host với hai hostname khác nhau và `autoDeploy`/`deployOnStartup` theo kế hoạch.
4. Khởi động lại staging nếu dùng cấu hình tĩnh; nếu thử Host Manager, chỉ dùng qua loopback/tunnel và role phù hợp.
5. Deploy `ROOT.war` khác nhau vào từng appBase.
6. Gửi hai request `curl -H 'Host: ...'` đến cùng Connector 8080.
7. Gửi request với hostname không tồn tại để quan sát hành vi `defaultHost`.
8. Thêm Alias cho shop, thử lại với hostname alias.
9. Nếu có HTTPS, dùng `curl --resolve` để kiểm tra hostname/certificate/SNI riêng.
10. Kiểm tra danh sách Host qua giao diện được cấp phép, log deploy và access log.
11. Diễn tập restart để xác minh Host tồn tại từ cấu hình bền vững.
12. Xóa cấu hình thử nghiệm, xác nhận file/routing trở lại trạng thái ban đầu và ghi kết quả.

**Kết quả kỳ vọng:** cùng IP/port có thể phục vụ hai ứng dụng khác nhau do Host header chọn Host; Host Manager và cấu hình tĩnh có thể quản trị Host; thêm Host không tự cấp DNS hoặc certificate; và thay đổi chỉ trong runtime có thể mất sau restart nếu không persist.

## 30. Checklist Host Manager và virtual host cho production

- [ ] Phân biệt Connector, Engine, Host và Context; hiểu Host khác Context path.
- [ ] Engine có `defaultHost` hợp lệ, không để host mặc định vô tình lộ nội dung nhạy cảm.
- [ ] Mỗi hostname/alias đã được phê duyệt và DNS/proxy route nhất quán.
- [ ] Không dùng Host header như bằng chứng xác thực danh tính người dùng.
- [ ] Tách TLS SNI/SSLHostConfig khỏi HTTP virtual host mapping.
- [ ] Certificate SAN bao phủ hostname/alias mà client thực sự truy cập.
- [ ] Host Manager chỉ tồn tại khi có nhu cầu; không public trực tiếp qua Internet.
- [ ] Giữ IP restriction Valve và chỉ cho phép từ bastion/VPN/tunnel có kiểm soát.
- [ ] Tài khoản `admin-gui` và `admin-script` phân tách theo công việc.
- [ ] Không cấp role Manager/Host Manager rộng hơn nhu cầu.
- [ ] Có audit log/correlation và bảo vệ credential quản trị.
- [ ] appBase của các Host tách biệt, có owner/permission đúng và không chồng cây deploy.
- [ ] Quyết định rõ `autoDeploy`, `deployOnStartup`, `unpackWARs` và `deployXML`.
- [ ] Không cấp quyền ghi `server.xml` cho Tomcat một cách tùy tiện chỉ vì muốn Persist.
- [ ] Phân biệt Host Manager với Manager và tác động Stop/Remove đến nhiều Context.
- [ ] Xác minh cấu hình runtime và cấu hình bền vững sau restart.
- [ ] Cấu hình Host/Context/WAR/edge nhất quán trên mọi Tomcat node.
- [ ] Có staging test bằng Host header, `--resolve` và HTTP/TLS check.
- [ ] Có kế hoạch drain traffic, canary, rollback và thay đổi đã được phê duyệt.
- [ ] Chỉ giữ đúng các endpoint quản trị cần thiết trong bề mặt mạng tin cậy.

**Host là đơn vị virtual hosting của Tomcat; Host Manager là công cụ quản trị những đơn vị đó.** Hiểu cách Engine chọn Host từ hostname, cách Host chứa Context, cách cấu hình được persist, và cách DNS/TLS/proxy nằm ngoài Host Manager giúp quản trị nhiều website trên cùng Tomcat một cách rõ ràng. Khi kết hợp giới hạn mạng, role tối thiểu, file permissions và quy trình thay đổi có kiểm toán, quản trị từ xa vẫn có thể thực hiện mà không biến Host Manager thành điểm yếu của toàn bộ server.
