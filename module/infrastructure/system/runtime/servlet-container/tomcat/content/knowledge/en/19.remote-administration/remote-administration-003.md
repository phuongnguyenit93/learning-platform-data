# Vai trò quản trị, tài khoản và giới hạn nguồn truy cập

Apache Tomcat là **servlet container** cho các ứng dụng Java web, nhưng một Tomcat instance còn có thể cung cấp giao diện **quản trị từ xa**. Khi cài và bật ứng dụng **Manager** hoặc **Host Manager**, người vận hành có thể xem trạng thái, triển khai hoặc dừng WAR, kiểm tra thông tin JVM và quản lý virtual host. Những khả năng này rất hữu ích cho vận hành, song cũng tạo thành một bề mặt tấn công có quyền cao: tài khoản quản trị bị lộ có thể dẫn tới thay đổi ứng dụng đang chạy, lộ thông tin hệ thống hoặc chiếm quyền trong phạm vi process Tomcat.

Bài này thuộc chương **Quản trị từ xa** của module `RUNTIME_SERVLET_CONTAINER_TOMCAT`: tìm hiểu kiến trúc và vận hành Apache Tomcat, từ Connector, lifecycle và triển khai WAR tới TLS, logging, giám sát, hiệu năng và xử lý sự cố production. Chủ đề trọng tâm là **phân quyền theo role của Manager/Host Manager, quản lý tài khoản, giới hạn nguồn truy cập và thiết kế đường quản trị tin cậy**.

**Nguyên tắc cốt lõi:** chỉ những người và hệ thống đã được cấp quyền cụ thể mới được truy cập giao diện quản trị, qua đường mạng được kiểm soát, với tài khoản có quyền tối thiểu, TLS hợp lệ và dấu vết kiểm toán. **Không công khai Manager/Host Manager trên Internet rồi chỉ dựa vào mật khẩu.**

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt ứng dụng Manager, Host Manager và giao diện quản trị nền tảng khác.
2. Giải thích các role `manager-gui`, `manager-script`, `manager-jmx`, `manager-status`, `admin-gui` và `admin-script`.
3. Thiết kế account cho người vận hành, pipeline deploy và monitoring theo nguyên tắc **least privilege**.
4. Phân biệt cơ chế authentication của Realm với mạng truy cập và phân quyền role.
5. Cấu hình nguồn truy cập theo IP/CIDR bằng `RemoteCIDRValve` hoặc `RemoteAddrValve` trong đúng Context.
6. Giải thích rủi ro khi Tomcat chạy sau reverse proxy và địa chỉ client có thể bị diễn giải lại.
7. Đề xuất đường quản trị qua VPN/bastion/SSH tunnel hoặc mạng nội bộ, có TLS và logging phù hợp.
8. Kiểm thử các tình huống cho phép và từ chối mà không làm gián đoạn production.
9. Xử lý sự cố 401/403, sai role, sai địa chỉ IP, TLS, access log và credentials.

## 2. Quản trị từ xa của Tomcat là gì?

Quản trị từ xa ở đây là truy cập các endpoint quản lý Tomcat từ một trình duyệt, công cụ HTTP, pipeline hoặc mạng khác với máy chủ. Có nhiều phương tiện:

| Thành phần | Công dụng | Bề mặt rủi ro |
|---|---|---|
| **Manager web application** | Xem status, deploy/undeploy/start/stop/reload ứng dụng; text API và JMX proxy theo role | Quyền tác động trực tiếp đến WAR/Context và runtime |
| **Host Manager web application** | Quản lý virtual host trong Engine theo role | Thay đổi khả năng phục vụ ứng dụng theo Host |
| **JMX/RMI hay monitoring agent** | Truy xuất/điều khiển MBeans và metric, tùy endpoint | Có thể rất mạnh; không phải URL của Manager |
| **SSH/RDP/terminal trên server** | Quản trị file, service và tiến trình hệ điều hành | Quyền OS; cần IAM, network policy và audit riêng |
| **CI/CD deployment API** | Gọi text Manager API hoặc nền tảng deploy ngoài Tomcat | Service account có thể triển khai mã lên container |

Bài tập trung vào **HTTP management web applications** có sẵn trong một số Tomcat distributions. Các ứng dụng này thường có context path:

~~~text
/manager
/host-manager
~~~

Chúng không phải phần bắt buộc của Servlet specification và không nhất thiết được cài trong mọi image hoặc distribution. Nếu không cần remote administration, **không cài hoặc gỡ/không deploy** các webapp quản trị theo quy trình tổ chức là biện pháp giảm bề mặt tấn công mạnh hơn việc chỉ ẩn link trên trang chủ.

### 2.1. Quản trị ứng dụng khác quản trị hệ điều hành

Một tài khoản có `manager-script` không mặc nhiên là tài khoản Windows/Linux có quyền quản trị server. Ngược lại, nếu người dùng deploy được WAR chứa mã tùy ý thì mã đó có thể chạy với quyền của **process Tomcat**. Vì thế, quyền deploy là quyền nhạy cảm và cần bảo vệ tương đương một khả năng triển khai code vào môi trường chạy.

Hạn chế quyền OS của user chạy Tomcat, quyền đọc secrets/keystore, kết nối mạng outbound và quyền ghi file giúp giảm thiệt hại nếu kênh quản trị bị lạm dụng. Cơ chế role của Tomcat **không thay thế** hardening của hệ điều hành và container platform.

### 2.2. Các lớp phòng vệ cùng lúc

~~~mermaid
flowchart TD
    U[Administrator or CI/CD] --> ID[Identity and approval]
    ID --> N[VPN / private network / bastion]
    N --> F[Firewall + management listener policy]
    F --> TLS[HTTPS with certificate validation]
    TLS --> V[Context remote address restriction]
    V --> R[Tomcat Realm authentication]
    R --> P[Manager / Host Manager role check]
    P --> A[Authorized management action]
    A --> LOG[Audit logs + change records]
~~~

Sơ đồ mô tả các lớp kiểm soát khuyến nghị. Tùy kiến trúc, một vài lớp có thể nằm ở VPN gateway hoặc reverse proxy, nhưng điều đó phải được chứng minh bằng trust boundary và cấu hình thực tế. **Không lớp nào nên bị bỏ qua chỉ vì một lớp khác có vẻ đang hoạt động.**

## 3. Những interface của Manager và role tương ứng

Tomcat Manager có nhiều interface phục vụ đối tượng khác nhau. **Role quyết định interface nào được phép dùng**, không chỉ quyết định “có thể đăng nhập Manager hay không”.

| Role | Quyền / interface điển hình | Nên cấp cho |
|---|---|---|
| `manager-gui` | HTML Manager interface và status pages có thể truy cập từ GUI | Người vận hành dùng trình duyệt theo quy trình |
| `manager-script` | Text-based Manager API, deploy/undeploy và các action script | Service account CI/CD được phê duyệt |
| `manager-jmx` | JMX proxy của Manager qua HTTP | Công cụ quản trị JMX chuyên dụng; quyền rất nhạy cảm |
| `manager-status` | Trang/status API hiển thị tình trạng server trong phạm vi được hỗ trợ | Tài khoản monitoring chỉ cần quan sát |

Không hiểu `manager-status` là quyền “được xem mọi thứ” hoặc `manager-jmx` là “chỉ được xem metric”. JMX proxy có thể cho phép thao tác vượt quá chỉ đọc tùy MBean và operation được gọi. `manager-script` có khả năng thay đổi deployment, nên cũng phải được coi là quyền cao.

### 3.1. Đường dẫn tiêu biểu

| Interface | URL ví dụ (nếu ứng dụng được cài ở path mặc định) | Role |
|---|---|---|
| HTML Manager | `/manager/html` | `manager-gui` |
| Text Manager | `/manager/text/list` | `manager-script` |
| JMX proxy | `/manager/jmxproxy/` và query tương ứng | `manager-jmx` |
| Server status | `/manager/status` hoặc `/manager/status/all` theo interface | `manager-status` hoặc role tương ứng có quyền status |

Các URL trên là ví dụ về **interface**, không phải danh sách mọi endpoint/action. Tomcat có thể áp dụng quy tắc role kết hợp trên một số đường dẫn; cần đối chiếu tài liệu đúng version để xác định capability chính xác. Context path có thể được đổi theo deployment. Trước khi dùng API thực, kiểm tra endpoint và privilege requirement của bản đang chạy.

### 3.2. Vì sao phải tách manager-gui khỏi manager-script?

Tomcat Manager HTML interface có cơ chế giảm rủi ro **CSRF** cho thao tác thay đổi trạng thái. Ngược lại, **text API và JMX proxy thường không có bảo vệ CSRF kiểu HTML** vì chúng được thiết kế cho script/client máy. Nếu **cùng một tài khoản trình duyệt** được cấp `manager-gui` lẫn `manager-script` hoặc `manager-jmx`, một yêu cầu độc hại có thể cố khai thác giao diện không được bảo vệ CSRF tương ứng khi trình duyệt đang có HTTP authentication/session.

Vì vậy, tài liệu Tomcat khuyến nghị **không cấp `manager-script` hoặc `manager-jmx` cho user có `manager-gui`**. Tách tài khoản là một **ranh giới an toàn quan trọng**, không chỉ là phép chia role để dễ kiểm toán.

Ví dụ tổ chức:

~~~text
human-ops-gui     -> manager-gui
ci-deployer       -> manager-script
metric-observer   -> manager-status
controlled-jmx    -> manager-jmx (chỉ khi có nhu cầu rõ)
~~~

Không đưa `manager-gui,manager-script,manager-jmx` vào cùng một account “admin tổng hợp” cho tiện.

## 4. Host Manager: admin-gui và admin-script

**Host Manager** khác Manager:

- Manager quản trị các web applications/Context trong phạm vi được cấu hình.
- Host Manager quản trị **virtual hosts** (Host) trong Engine và có thể thay đổi topology phục vụ request.

Hai role thường gặp:

| Role | Interface | Rủi ro cần xét |
|---|---|---|
| `admin-gui` | HTML Host Manager | Người dùng có thể quản lý Host trong phạm vi được cho phép |
| `admin-script` | Text Host Manager API | Automation có thể thêm/xóa/thay đổi Host; tác động lớn |

URL ví dụ:

~~~text
/host-manager/html
/host-manager/text/list
~~~

Cũng nên **tách account dùng GUI và account dùng script**, tránh tạo cầu nối CSRF và khó audit. Trong phần lớn CI/CD triển khai WAR, **không cần** role Host Manager: pipeline chỉ cần quyền `manager-script` ở đúng phạm vi Tomcat/Host đã được quy hoạch. Không cấp `admin-script` chỉ vì pipeline đang gặp lỗi deploy ứng dụng.

Việc có quyền Host Manager cũng không đồng nghĩa container sẽ thay đổi được DNS record, firewall, certificate bên ngoài hay các route reverse proxy. Host là một thành phần trong cấu trúc Tomcat; mạng và hệ thống định tuyến bên ngoài vẫn phải được quản trị riêng.

## 5. Nguồn xác thực: Realm và UserDatabase

Manager và Host Manager thường dựa vào hệ thống **Tomcat Realm** để xác minh tài khoản và lấy role. Bản cài mặc định có thể dùng `UserDatabaseRealm` hoặc cấu hình Realm khác theo Engine/Host/Context.

| Thành phần | Vai trò |
|---|---|
| `tomcat-users.xml` | User, role và mapping theo cấu hình user database tương ứng |
| `UserDatabase` resource | Cung cấp kho tài khoản cho UserDatabaseRealm |
| `UserDatabaseRealm` | Xác thực user và trả về role thông qua resource user database |
| `JNDIRealm` / `DataSourceRealm` / Realm khác | Có thể tích hợp identity store ngoài Tomcat theo chính sách |
| `CredentialHandler` | Kiểm tra credential bằng thuật toán/định dạng được cấu hình |
| Manager application security constraints | Dùng role để quyết định user được gọi interface nào |

**Quan trọng:** việc khai user trong `tomcat-users.xml` chỉ có hiệu lực nếu Realm đang áp dụng thực sự đọc kho user đó. Nếu ứng dụng chạy trong Context/Host có Realm khác, file XML này có thể không phải nguồn xác thực cho request.

### 5.1. Mẫu tomcat-users.xml chỉ cho môi trường lab

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<tomcat-users>
    <role rolename="manager-gui" />
    <role rolename="manager-script" />
    <role rolename="manager-status" />

    <user username="lab-operator"
          password="REPLACE_IN_ISOLATED_LAB"
          roles="manager-gui" />

    <user username="lab-deployer"
          password="REPLACE_IN_ISOLATED_LAB"
          roles="manager-script" />

    <user username="lab-monitor"
          password="REPLACE_IN_ISOLATED_LAB"
          roles="manager-status" />
</tomcat-users>
~~~

**Đây không phải cấu hình production.** Mật khẩu minh họa là placeholder; không tạo các account này trên hệ thống đang phục vụ thật. Với Realm/credential handler tương ứng, mật khẩu nên lưu theo dạng băm được hỗ trợ và đáp ứng policy của tổ chức; cấu hình cần có quyền file, rotation, audit và cơ chế thu hồi. Những account quản trị mạnh không nên dùng chung mật khẩu hoặc tái sử dụng tài khoản cá nhân.

### 5.2. Roles không phải user groups tùy ý

Tên `manager-script`, `manager-gui`, `manager-jmx`, `manager-status`, `admin-gui`, `admin-script` là những role mà management webapps nhận biết. Role nghiệp vụ như `ORDER_ADMIN` của ứng dụng orders **không tự cho phép** truy cập Manager. Cần ngăn việc đồng bộ nhóm IAM hoặc mapping role thiếu kiểm soát vô tình cấp quyền quản trị Tomcat cho các tài khoản nghiệp vụ.

### 5.3. Đặt Realm ở Engine, Host hay Context

Realm ở cấp cao có thể được các thành phần con sử dụng theo quy tắc kế thừa khi không cấu hình Realm riêng. Có thể tách nguồn xác thực quản trị khỏi ứng dụng nghiệp vụ bằng Realm hoặc topology phù hợp.

- **Engine-level Realm:** nhiều Host/Context có thể cùng dùng; thay đổi có phạm vi ảnh hưởng rộng.
- **Host-level Realm:** giới hạn theo Host trong cấu trúc Tomcat.
- **Context-level Realm:** giúp một ứng dụng dùng Realm riêng khi được cấu hình.

Không giả định mọi tài khoản trong một Realm đều được dùng ở mọi ứng dụng: deployment descriptor của từng webapp vẫn quyết định role/constraint. Tuy nhiên, **nhầm phạm vi Realm** có thể khiến quyền quản trị rộng hơn dự kiến.

### 5.4. Không coi tomcat-users.xml là secret manager

File cấu hình tài khoản là một phần của cấu hình vận hành Tomcat. Không lưu mật khẩu plaintext trên repository hay đưa file đó vào WAR hoặc artifact công khai. Các môi trường có IAM/LDAP/credential store thường cần quản trị account lifecycle, MFA ở lớp truy cập và chính sách mật khẩu/rotation độc lập với deployment.

Nên duy trì bản ghi: ai yêu cầu account, ai phê duyệt, những role nào, nguồn IP/mạng nào, ngày hiệu lực và cách thu hồi.

## 6. Thiết kế account theo quyền tối thiểu

Một phương án phân tách dễ vận hành:

| Đối tượng | Account | Role cần thiết | Kênh truy cập | Phạm vi |
|---|---|---|---|---|
| Operator kiểm tra GUI | Tài khoản người dùng riêng | `manager-gui` | VPN + HTTPS + MFA ở gateway | Tomcat instance được phân công |
| Pipeline triển khai ứng dụng | Service account riêng | `manager-script` | Private CI runner + HTTPS/mTLS | Endpoint deploy được kiểm soát |
| Monitoring chỉ đọc | Tài khoản quan sát | `manager-status` nếu cần | Monitoring subnet; tốt hơn là metrics chuyên dụng khi phù hợp | Status, không deploy |
| JMX administration | Account chuyên trách | `manager-jmx` chỉ khi thật cần | Kênh quản trị riêng, logging chi tiết | MBeans được phê duyệt |
| Virtual host operator | Human account riêng | `admin-gui` | Bastion/VPN + HTTPS | Host Manager theo quyền |
| Host automation | Service account riêng | `admin-script` chỉ khi cần quản lý Host | CI/IaC runner giới hạn mạng | Host-management API |

MFA thường được thực thi ở VPN/SSO/proxy hoặc IdP; **không mặc định** Tomcat Manager BASIC authentication tự có MFA. Nếu policy yêu cầu MFA cho người vận hành, phải có một lớp thực thi MFA thực sự hoặc cơ chế xác thực tích hợp đã kiểm chứng.

### 6.1. Service account không phải người dùng thông thường

Service account cần:

- Một owner/team chịu trách nhiệm, không có user chia sẻ danh tính.
- Chỉ role tối thiểu phục vụ tác vụ đã được phê duyệt.
- Credential lưu trong CI secret store, không hardcode script, không đưa qua URL.
- Rotation và revoke có thử nghiệm.
- Giới hạn nguồn truy cập theo runner/network và TTL nếu hạ tầng hỗ trợ.
- Audit phân biệt pipeline, ứng dụng, môi trường và release ID.

Nếu một script chỉ cần status, không cấp `manager-script`. Nếu pipeline cần deploy một ứng dụng trong một Host, không cấp `admin-script`.

### 6.2. Chia môi trường

Không dùng cùng account/credential giữa dev, staging và production. Một credential bị lộ ở môi trường test không được trở thành quyền deploy production. Mỗi môi trường nên có network boundary, Realm/credential store và cấp quyền khác nhau theo mức rủi ro.

### 6.3. Phê duyệt quyền và quyền “khẩn cấp”

Tài khoản break-glass có thể cần để ứng phó sự cố nhưng nên:

- Được bảo vệ bằng secret vault và quy trình phê duyệt hai người khi phù hợp.
- Có log truy cập, thời hạn sử dụng và rotate sau sự kiện.
- Không được dùng cho hoạt động deploy thường ngày.
- Có runbook thu hồi, xác minh người chịu trách nhiệm và post-incident review.

Không tạo “superuser vĩnh viễn” không kiểm toán được chỉ để tránh rắc rối với role.

## 7. Giới hạn nguồn truy cập bằng IP và CIDR

Phân quyền role trả lời **“người dùng được phép làm gì?”**; giới hạn địa chỉ nguồn trả lời **“request từ kết nối/mạng nào có thể đi đến giao diện quản trị?”**. Một người có đúng tài khoản nhưng kết nối từ mạng Internet công khai không nên được phép truy cập Manager nếu policy chỉ cho phép VPN hoặc subnet quản trị.

Tomcat hỗ trợ các Valve kiểm soát địa chỉ request:

- `org.apache.catalina.valves.RemoteCIDRValve`: danh sách địa chỉ/subnet theo CIDR.
- `org.apache.catalina.valves.RemoteAddrValve`: biểu thức chính quy khớp địa chỉ được nhìn thấy từ request.

Chúng có thể được cấu hình ở cấp Context để chỉ giới hạn Manager hoặc Host Manager, thay vì áp dụng nhầm tới mọi WAR.

### 7.1. Ví dụ RemoteCIDRValve cho Manager

Giả sử môi trường lab có các nguồn được cho phép:

- Loopback IPv4: `127.0.0.0/8`.
- Loopback IPv6: `::1/128`.
- Một management workstation được mô tả bằng IP ví dụ: `198.51.100.10/32`.

Trong **Context descriptor của ứng dụng Manager**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Context>
    <Valve className="org.apache.catalina.valves.RemoteCIDRValve"
           allow="127.0.0.0/8,::1/128,198.51.100.10/32" />
</Context>
~~~

`198.51.100.10` thuộc dải địa chỉ ví dụ dành cho tài liệu, **không phải địa chỉ vận hành thật**. Thay bằng địa chỉ/VPN egress CIDR đã được phê duyệt. Các mạng không có trong allowlist sẽ bị từ chối theo cơ chế Valve; quyền role/Realm vẫn cần được kiểm tra đối với request từ mạng được phép.

Đặt Valve ở Context riêng của Manager, chẳng hạn descriptor do tổ chức quản lý ở:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/manager.xml
~~~

Đường dẫn trên là dạng mặc định Engine `Catalina`/Host `localhost`; Host hoặc tên Engine thực tế có thể khác. External Context descriptor phải được xây theo quy tắc deploy của Tomcat; cần xác minh `docBase`/appBase và tránh vô tình tạo hai deployment của cùng Manager. Không copy bừa descriptor từ ví dụ vào một server đã có external descriptor với Resource/Valve khác: phải **hợp nhất** các policy một cách có kiểm soát.

### 7.2. Giới hạn Host Manager riêng

Host Manager là một Context khác. Nếu nó được cài, áp dụng giới hạn riêng cho Host Manager:

~~~xml
<Context>
    <Valve className="org.apache.catalina.valves.RemoteCIDRValve"
           allow="127.0.0.0/8,::1/128,198.51.100.20/32" />
</Context>
~~~

Descriptor thường có đường dẫn tương ứng:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/host-manager.xml
~~~

Account và nguồn được phép của Host Manager nên hẹp hơn hoặc tương đương quyền cao của nó. **Cho phép IP Manager không có nghĩa đã bảo vệ Host Manager**; kiểm tra riêng cả hai Context và mọi endpoint quản trị khác đã được triển khai.

### 7.3. RemoteAddrValve bằng regular expression

Nếu chính sách cần khớp địa chỉ theo pattern thay vì CIDR:

~~~xml
<Context>
    <Valve className="org.apache.catalina.valves.RemoteAddrValve"
           allow="127\.\d+\.\d+\.\d+|::1" />
</Context>
~~~

Đây chỉ là ví dụ ưu tiên loopback. Với subnet IPv4/IPv6 thông thường, `RemoteCIDRValve` thường dễ hiểu và ít lỗi hơn regex. Cần kiểm tra cách Java regex, địa chỉ IPv4-mapped IPv6 và format địa chỉ thực tế được Tomcat nhìn thấy.

**Không đặt regex allow quá rộng** như `.*`, không tin cách so khớp chuỗi một prefix IP không có boundary, và không giả định source IP luôn là địa chỉ workstation khi có NAT/proxy ở giữa.

### 7.4. Đặt Valve ở cấp nào?

| Vị trí | Phạm vi ảnh hưởng | Khi nào cân nhắc |
|---|---|---|
| Context Manager | `/manager` | Giới hạn riêng webapp Manager |
| Context Host Manager | `/host-manager` | Giới hạn riêng Host Manager |
| Host | Mọi Context dưới Host | Khi Host hoàn toàn dành cho quản trị |
| Engine | Nhiều Host | Chỉ khi policy thực sự áp dụng toàn Engine |

Nếu áp một deny-by-default Valve ở Host chung chứa cả API công khai và Manager, bạn có thể chặn nhầm người dùng ứng dụng nghiệp vụ. **Chính sách cần áp dụng đúng scope** thay vì giả định một cấu hình “càng cao càng an toàn”.

### 7.5. Chặn ở lớp mạng trước khi tới Valve

Valve chỉ chạy sau khi request đã tới Tomcat; nó không thay thế firewall/security group/ingress policy. Phòng vệ mạnh hơn gồm:

1. Không công bố port quản trị ra public Internet.
2. Chỉ cho phép subnet VPN/bastion/CI runner đã được duyệt.
3. Dùng reverse proxy có authentication/MFA hoặc mTLS nếu phù hợp.
4. Cuối cùng, để Context Valve kiểm tra nguồn mà Tomcat nhìn thấy.

Các lớp này có thể tồn tại đồng thời mà không cần mở thêm một cổng quản trị public.

## 8. Reverse proxy làm thay đổi “địa chỉ nguồn” ra sao?

Đây là nguyên nhân phổ biến khiến rule IP allowlist có vẻ không hoạt động:

~~~mermaid
flowchart LR
    W[Admin workstation 198.51.100.10]
    W --> VPN[VPN / trusted proxy 10.0.0.5]
    VPN --> TC[Tomcat Manager]
    TC --> V[RemoteCIDRValve]
~~~

Nếu proxy thiết lập TCP connection tới Tomcat, địa chỉ peer mà Tomcat nhìn thấy ban đầu thường là **IP của proxy**, không phải IP workstation. Do đó:

- Nếu chỉ allow `198.51.100.10/32` mà không có cơ chế xác thực nguồn forwarded đúng cách, request qua proxy có thể bị chặn.
- Nếu allow toàn bộ `10.0.0.0/8` để “sửa lỗi”, mọi nguồn khác đi qua hạ tầng cùng mạng có thể được phép vào lớp IP, tùy topology.
- Nếu tin vô điều kiện `X-Forwarded-For` từ client, attacker có thể thử giả mạo IP nguồn.

### 8.1. RemoteIpValve và forwarded headers

Tomcat có `RemoteIpValve` để xử lý một số forwarded headers từ **proxy đáng tin cậy**. Nó có thể thay đổi địa chỉ remote được trình bày cho các thành phần phía sau, tùy vị trí Valve và cấu hình.

Ví dụ minh họa ở cấp Host trong **môi trường chỉ có một proxy tin cậy**:

~~~xml
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       remoteIpHeader="x-forwarded-for"
       protocolHeader="x-forwarded-proto"
       internalProxies="10\.0\.0\.5" />
~~~

Các địa chỉ/regex là ví dụ. Thực tế phải xác định đầy đủ danh sách proxy nội bộ, proxy trusted, hop chain, cách proxy ghi đè hoặc loại bỏ header do client cung cấp và thứ tự thực thi Valve.

**Nguyên tắc:** chỉ coi địa chỉ nguồn đã được diễn giải từ forwarded headers là đáng tin khi **Tomcat chỉ nhận request từ proxy tin cậy**, proxy kiểm soát header và lớp mạng chặn client nối trực tiếp backend. Nếu không, allowlist based on forged headers có thể bị bypass.

### 8.2. Thứ tự Valve và lớp tin cậy

`RemoteCIDRValve` xét địa chỉ mà request biểu diễn **tại thời điểm nó được thực thi**. Nếu `RemoteIpValve` đã diễn giải client IP và được áp dụng trước ở pipeline phù hợp, nó có thể thay đổi địa chỉ dùng cho phép so CIDR. Nếu chưa, check IP có thể nhìn thấy proxy peer.

Không giả định mọi đặt Valve ở Engine/Host/Context sẽ cho cùng kết quả. Kiểm tra thứ tự xử lý của cấu hình thực tế và quan sát `request.getRemoteAddr()` trong môi trường staging. Cấu hình có thể khác khi app chạy sau nhiều proxy hoặc service mesh.

### 8.3. Mẫu threat model tối thiểu

| Đường vào | Biện pháp nên có |
|---|---|
| Laptop quản trị qua VPN | VPN/SSO có MFA, chỉ allow subnet quản trị, HTTPS tới endpoint |
| CI runner trong private network | Service account `manager-script`, egress IP cố định, TLS/mTLS, audit |
| Reverse proxy quản trị | Chỉ proxy được nối backend; proxy sanitize forwarded identity/IP headers |
| Public Internet tới Connector | Không route `/manager` hoặc `/host-manager`; tốt hơn không triển khai webapps này |
| SSH tunnel loopback | Chặn external listener, account SSH có kiểm soát và allow loopback tại Context |

Chỉ chặn URL `/manager` trên proxy **không đủ** nếu client còn đường TCP trực tiếp tới Tomcat backend và webapp vẫn được deploy. Phải kiểm thử bypass path và firewall.

## 9. Thiết kế đường quản trị qua VPN, bastion hoặc SSH tunnel

### 9.1. Mô hình khuyến nghị

~~~mermaid
flowchart TD
    O[Human operator]
    O --> MFA[SSO / VPN with MFA]
    MFA --> B[Bastion or management gateway]
    B --> F[Private firewall]
    F --> T[Tomcat Manager on private interface]
    C[Approved CI runner] --> F
    T --> R[Realm + Manager role]
    R --> L[Audit + release records]
~~~

Sử dụng **management plane riêng** giúp tách endpoint quản trị khỏi dữ liệu ứng dụng công khai. Không nên phục vụ cùng endpoint quản trị như một đường dẫn thuận tiện trên public domain của ứng dụng.

### 9.2. SSH local port forwarding (lab)

Với quyền SSH hợp lệ và Tomcat chỉ cho phép truy cập từ loopback trên host:

~~~bash
ssh -N -L 18443:127.0.0.1:8443 ops@bastion.example.test
~~~

Lệnh mở local tunnel từ port `18443` của workstation tới `127.0.0.1:8443` **trên máy kết thúc SSH**. Nó chỉ đúng nếu Tomcat hoặc proxy đích chạy trên máy `bastion.example.test`; nếu bastion là máy nhảy riêng, phải thay destination bằng private hostname/IP backend mà bastion có thể truy cập.

Truy cập qua tunnel đến một HTTPS endpoint có thể gặp lỗi certificate hostname nếu certificate được cấp cho management hostname nhưng URL dùng `localhost`. **Không vô hiệu hóa certificate validation trong production**. Có thể cấu hình cách truy cập giữ đúng hostname/SNI hoặc truststore và tunnel phù hợp để xác thực server thực sự.

Port forward giới hạn đường mạng nhưng **không thay thế** Realm role/password. SSH credential phải được bảo vệ và account quyền port-forward được audit.

### 9.3. Chú ý về Connector bind address

Tomcat Connector có thuộc tính `address` để bind socket tới interface cụ thể, ví dụ loopback trong môi trường test:

~~~xml
<Connector address="127.0.0.1"
           port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true">
    <!-- SSLHostConfig / Certificate phải được cấu hình đầy đủ. -->
</Connector>
~~~

Đây là **mẫu rút gọn**, không đủ để tạo HTTPS listener vì chưa có certificate. Quan trọng hơn: **Connector được chia sẻ bởi các Context trong Engine/Host**, nên thêm một Connector bind loopback không đảm bảo Manager không còn truy cập được qua **một Connector public khác** của cùng Engine. Cần bảo vệ Context, Host, proxy và firewall; nếu muốn cách ly mạnh, có thể dùng **Tomcat instance riêng cho management plane** hoặc không triển khai Manager trong instance public.

### 9.4. TLS và mTLS

Đường quản trị thường dùng HTTP Basic authentication hoặc session browser. Không truyền credential qua HTTP cleartext. Dùng HTTPS với certificate hợp lệ, hostname/SNI đúng và TLS hiện đại. Khi dùng mTLS ở proxy/gateway hoặc Tomcat, xác minh cả client certificate và policy ánh xạ account; không nhầm “client có cert” với “được phép deploy”.

Nếu TLS terminate ở proxy, bảo vệ chặng proxy→Tomcat theo threat model, và không dựa vào header `X-Forwarded-Proto` như bằng chứng xác thực danh tính.

## 10. Kiểm thử role, account và allowlist theo từng lớp

Cần test ít nhất bốn loại kết quả:

1. **Client ngoài mạng cho phép** không truy cập được Management endpoint (firewall) hoặc bị Valve từ chối.
2. **Client từ mạng cho phép, không có credential** nhận challenge hoặc không được xem nội dung được bảo vệ.
3. **Client có credential hợp lệ nhưng thiếu role** không được sử dụng interface.
4. **Client từ mạng được phép, credential và role phù hợp** chỉ dùng được đúng interface theo policy.

Một ma trận thử nghiệm:

| Nguồn | Tài khoản | Endpoint | Kết quả mong đợi |
|---|---|---|---|
| Public Internet | Không có | `/manager/html` | Không tới được endpoint hoặc bị deny |
| VPN được duyệt | Không có | `/manager/html` | Bị yêu cầu xác thực |
| VPN được duyệt | `lab-operator` / `manager-gui` | `/manager/html` | Có thể vào GUI |
| VPN được duyệt | `lab-operator` / `manager-gui` | `/manager/text/list` | Không được quyền text API |
| CI subnet được duyệt | `lab-deployer` / `manager-script` | `/manager/text/list` | Được liệt kê ứng dụng |
| CI subnet được duyệt | `lab-deployer` / `manager-script` | `/host-manager/text/list` | Không có quyền Host Manager |
| Monitoring subnet | `lab-monitor` / `manager-status` | Status endpoint | Được xem thông tin được phép |
| Monitoring subnet | `lab-monitor` / `manager-status` | Text deploy endpoint | Bị từ chối |
| Nguồn không trong CIDR | Account quản trị hợp lệ | Bất kỳ Manager endpoint | Bị chặn bởi network/Valve |

`lab-*` là tài khoản ví dụ, không phải account thật. HTTP status cụ thể có thể là `401`, `403` hoặc fail ở network layer tùy điểm chặn. Khi giao diện HTML dùng redirect/login flow, phải xét cả Location và WWW-Authenticate; không dùng duy nhất “có HTTP 200 hay không” để xác nhận quyền.

### 10.1. Dùng curl kiểm thử read-only endpoint

Kiểm tra Text Manager API với tài khoản `manager-script` trong lab:

~~~bash
curl --show-error --silent --user lab-deployer \
  "https://tomcat-admin.example.test/manager/text/list"
~~~

Khi chỉ truyền username cho `--user`, curl có thể hỏi password tương tác; không đặt password sau dấu `:` trong lệnh lưu ở shell history. Tùy công cụ tự động, credential cần được lấy từ secret store và truyền qua cơ chế an toàn đã kiểm tra. Đừng bật verbose tracing làm lộ Authorization header trong CI logs.

Khi thành công, text API thường trả nội dung kiểu:

~~~text
OK - Listed applications for virtual host [localhost]
/:running:0:ROOT
/orders:running:12:orders
~~~

Các dòng chỉ **minh họa**, format và session count phụ thuộc phiên bản và trạng thái Tomcat. Không tự động parse output text bằng giả định bất biến nếu công cụ deploy phải hỗ trợ nhiều phiên bản Tomcat.

### 10.2. Kiểm thử quyền GUI không bằng script credential

Với người vận hành `manager-gui`, đăng nhập qua trình duyệt hoặc một flow test riêng. **Không dùng cùng account của CI/CD** để kiểm tra GUI, vì nó phá nguyên tắc tách `manager-gui` và `manager-script`.

Nếu dùng browser, hãy xác nhận Manager HTML đã áp dụng CSRF protection cho các action thay đổi trạng thái; không lấy một GET/POST tùy ý rồi coi đó là mô phỏng đầy đủ workflow người dùng.

### 10.3. Tránh chạy thử thao tác phá hủy

Để kiểm tra role, ưu tiên các endpoint status/list trong môi trường lab. Không gọi các action như deploy, undeploy, stop, delete hoặc đổi Host trực tiếp trên production chỉ để chứng minh account có quyền. Với test cần viết, dùng Tomcat instance cô lập và application giả.

## 11. Những giới hạn quan trọng của role Manager

Một thiết kế quản trị tốt không chỉ biết những role có sẵn, mà còn biết **chúng không giới hạn được điều gì**.

### 11.1. manager-script không phải quyền deploy một WAR cụ thể

`manager-script` cấp khả năng dùng Text Manager API theo chính sách của ứng dụng Manager. Nó **không mặc định** biểu diễn permission kiểu:

~~~text
CI account A chỉ được deploy /orders
CI account B chỉ được deploy /reports
~~~

Nếu hai WAR thuộc cùng một Host và cùng một Manager có khả năng quản trị các Context đó, role `manager-script` có thể tạo phạm vi rộng hơn chỉ một ứng dụng. Đừng tuyên bố “pipeline chỉ có quyền deploy /orders” khi chưa có một thành phần thực sự áp dụng giới hạn path/operation.

Khi cần cô lập theo ứng dụng, có thể:

- Chạy các workload nhạy cảm trên Tomcat instances/Hosts được tách rõ, với Manager endpoint riêng.
- Dùng deployment controller/platform có authorization policy theo ứng dụng và audit, không để pipeline trực tiếp gọi mọi Manager action.
- Giới hạn CI runner, credential và approval theo môi trường.
- Kiểm thử đường đi trực tiếp tới Manager bị khóa khi một gateway là lớp áp dụng per-app policy.

Một proxy chặn một số URL action không tự bảo đảm toàn bộ Text/JMX/HTML capability đã được giảm quyền; policy phải bao phủ đầy đủ HTTP methods, query parameters và các endpoint tương đương.

### 11.2. manager-jmx không phải tài khoản giám sát chỉ đọc

JMX proxy có thể cho phép gọi operation hoặc thay đổi attribute tùy MBean. Vì thế, **không cấp `manager-jmx` chỉ vì muốn đọc heap/threads** nếu một API metrics hoặc `manager-status` đã đáp ứng. Với JMX quản trị thực sự, tách network, tài khoản, kiểm toán và danh sách operation được phê duyệt.

### 11.3. manager-status vẫn cần hạn chế

Status interface có thể tiết lộ phiên bản server, thông tin cấu hình, session/application statistics hoặc những metadata vận hành khác tùy Tomcat release. Những thông tin này hữu ích cho operator và attacker. Không công khai status page chỉ vì “không deploy được WAR”.

Nếu cần health check public, ứng dụng có thể cung cấp một endpoint health tối thiểu, không yêu cầu công khai Manager. Endpoint health nên chỉ trả trạng thái cần thiết; dữ liệu metrics nhạy cảm đặt sau authentication/network policy.

### 11.4. Quyền Host Manager có thể lan rộng

Tạo/xóa Host và thay cấu hình virtual host có thể ảnh hưởng nhiều ứng dụng; xét quyền `admin-script` là quyền thay đổi hạ tầng, không phải tiện ích bổ sung cho pipeline WAR thông thường. Giới hạn thật ở mức Engine/Host/instance phải được xác nhận bằng kiến trúc Tomcat đã triển khai.

## 12. Hardening Manager và Host Manager

### 12.1. Tắt hoặc không triển khai giao diện không cần thiết

Đặt câu hỏi: “Nếu không có Manager trong production, pipeline có cách deploy khác không?” Nhiều tổ chức sử dụng orchestration, immutable image hoặc rolling replacement và **không cần Manager webapp** trên production.

Nếu không dùng:

1. Không deploy Manager/Host Manager từ distribution vào runtime image được phát hành.
2. Giảm endpoint quản trị được route bởi ingress và reverse proxy.
3. Xác minh không còn context `/manager`, `/host-manager` phục vụ request.
4. Giữ công cụ quản trị/monitoring cần thiết ở kênh khác có policy riêng.

Nếu đã dùng:

1. Chỉ bật những management apps/interface cần thiết.
2. Giới hạn truy cập ở network, proxy, Context Valve và Realm.
3. Không giữ tài khoản mặc định/demo hoặc mật khẩu dễ đoán.
4. Tách account GUI/script/JMX/Host Manager.
5. Duy trì bản vá Tomcat và dependency, giám sát đăng nhập thất bại.

Không chỉ đổi context path từ `/manager` thành `/secret-manager` rồi coi đó là bảo vệ. Đổi URL chỉ giảm tính dễ đoán, không phải access control.

### 12.2. Đúng version và patch level

Manager/Host Manager là ứng dụng thuộc hệ sinh thái Tomcat. Khi phát hiện lỗ hổng liên quan HTTP handling, deployment hoặc authentication, cần đối chiếu security advisories và nâng bản được hỗ trợ.

Không được giả định dùng Manager của một nhánh Tomcat khác có thể “vá riêng giao diện” mà không ảnh hưởng runtime. Dùng distribution và version được nhà cung cấp hỗ trợ; kiểm thử staging trước khi nâng production.

### 12.3. Quyền file và keystore

Tài khoản OS chạy Tomcat chỉ cần quyền tối thiểu với:

- `conf/` và file credential/user database.
- TLS private keys/keystore.
- Logs, temp, work, appBase và directory deploy.
- Các thư mục secret hoặc JNDI resources.

Không chạy Tomcat dưới quyền `root`/Administrator khi không cần. Không cấp quyền ghi tùy ý tới các đường dẫn có thể thực thi mã (JAR, WAR, shared library). Nếu account quản trị từ xa bị lộ, OS permissions sẽ giới hạn một phần phạm vi hậu quả.

### 12.4. Login brute force và MFA

Realm có thể hỗ trợ các cơ chế bảo vệ như `LockOutRealm` tùy cấu hình, nhưng cũng cần:

- Rate limiting ở gateway/proxy.
- MFA cho access path của human operator.
- Cảnh báo mật khẩu sai hàng loạt.
- Cơ chế revoke và reset credential.
- Đánh giá rủi ro lockout DoS: attacker có thể cố khóa account vận hành.

Tomcat Manager chỉ hỗ trợ những gì được cấu hình trên auth layer; **đừng coi giao diện HTML có password là đã đáp ứng MFA**.

### 12.5. Các lớp HTTP và session

Quản trị GUI có thể dùng HTTP authentication, cookies hoặc phiên tùy configuration. Hãy áp dụng:

- HTTPS end-to-end hoặc đoạn kết nối được bảo vệ hợp lý.
- Cookie `Secure`, `HttpOnly`, `SameSite` theo flow nếu có cookie quản trị.
- CSRF controls của GUI và tuyệt đối không trộn role script/JMX vào account browser.
- HSTS khi domain và subdomains đáp ứng chính sách HTTPS.
- Không cache response nhạy cảm tại shared proxy/browser theo cấu hình.
- Không ghi Authorization header, password, cookie hay token vào access log.

Nếu reverse proxy có SSO, phải xác minh Tomcat Manager **thực sự chấp nhận** principal đã xác thực qua cơ chế đáng tin; thêm một header `X-User` không tự tích hợp Realm. Lớp proxy authentication và Realm của Tomcat có thể vẫn độc lập nếu chưa có connector/Valve/authenticator phù hợp.

## 13. Logging, audit và observability

Một hành động thay đổi deployment từ Manager cần được liên kết với **ai**, **từ đâu**, **lúc nào**, **endpoint nào**, **kết quả gì** và **release nào**.

| Trường nên ghi | Ví dụ mang tính minh họa | Mục đích |
|---|---|---|
| Timestamp UTC | `2026-11-28T10:00:00Z` | Điều tra và so sánh hệ thống |
| Request ID / trace ID | `mgmt-a92d` | Liên kết proxy, Tomcat và CI |
| Principal / service account | `ci-deployer` | Quy trách nhiệm |
| Source IP đáng tin | `198.51.100.10` | Kiểm tra network policy |
| HTTP method + endpoint pattern | `GET /manager/text/list` | Phân loại read/action |
| Outcome | `SUCCESS`, `DENIED`, `AUTH_FAILURE` | Cảnh báo |
| Target app/Host | `/orders` | Xác định phạm vi ảnh hưởng |
| CI build/release identifier | `release-2026.11` | Truy vết artifact |

Không ghi các giá trị nhạy cảm như password, HTTP Authorization header, session ID hoặc private key. Cần giới hạn quyền đọc log, thời gian lưu trữ và cơ chế chuyển log tới hệ thống tập trung.

### 13.1. AccessLogValve

Tomcat có `AccessLogValve` để ghi request metadata. Ví dụ **minh họa** đặt trong một Host quản trị riêng:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="management_access"
       suffix=".log"
       pattern="%a %u %t &quot;%r&quot; %s %D" />
~~~

Pattern trên dùng `%a` (remote IP), `%u` (authenticated user nếu có), `%t` (timestamp), `%r` (request line), `%s` (status) và `%D` (duration) theo format Tomcat AccessLogValve. Phải đối chiếu syntax với version đang chạy.

**Lưu ý URL query:** `%r` có thể bao gồm request target và query string. Một số management action có thông tin nhạy cảm trong query (ví dụ path/config parameter). Đừng ghi request line đầy đủ nếu hệ thống có URL chứa secrets hoặc thông tin nhạy cảm; thiết kế log pattern và log redaction theo chính sách thực tế.

### 13.2. Có đủ log để xác nhận một deploy?

Access log có thể cho thấy một request gọi Text API trả HTTP 200, nhưng **không bảo đảm** deployment thành công ở mức ứng dụng. Text Manager API có thể trả một message body báo lỗi hoặc kết quả `FAIL` dù transport hoạt động. Hãy kết hợp:

1. Response body/status của action Manager.
2. Log deploy của Context/Host.
3. Version/checksum của artifact đã triển khai.
4. Health/readiness của ứng dụng.
5. Audit record từ CI/CD.

Không cho phép pipeline đánh dấu release “thành công” chỉ vì URL Manager trả HTTP status 200 nếu nội dung API cho biết thao tác thất bại.

### 13.3. Alert có ý nghĩa

Nên cảnh báo khi:

- Nhiều lần authentication failure từ một nguồn hoặc trên một account.
- Login thành công từ network chưa từng được phê duyệt.
- Account `manager-script` được dùng ngoài giờ/pipeline ngoài dự kiến.
- Gọi endpoint deploy/undeploy/stop không có change request.
- Vai trò hoặc danh sách user được chỉnh sửa.
- Bất ngờ xuất hiện Manager/Host Manager ở một instance không được phép có.
- Source IP allowlist hoặc cấu hình proxy tin cậy bị thay đổi.

Cần baseline để giảm false positive khi monitoring hợp lệ đang truy vấn status thường xuyên.

## 14. Quản lý vòng đời tài khoản và credentials

### 14.1. Cấp quyền

Một account mới cần có:

1. Người sở hữu và mục đích sử dụng rõ ràng.
2. Môi trường và instance được phép.
3. Role tối thiểu đã xét rủi ro (GUI/script/JMX/Host).
4. Nguồn IP/mạng và phương thức truy cập.
5. Kho credential, MFA/approval và ngày hết hạn hoặc kỳ review.
6. Test chỉ được gọi endpoint phù hợp, và không được gọi interface ngoài role.

### 14.2. Thu hồi quyền

Khi nhân sự rời đội, CI runner bị thay thế hoặc credential bị nghi lộ:

- Disable/remove account hoặc role ở identity store **đang được Realm dùng thực sự**.
- Rotate secret/credential và cập nhật CI secret store an toàn.
- Thu hồi quyền VPN/bastion/SSH, certificate/SSO sessions khi cần.
- Kiểm tra cache/Realm reload, HTTP authentication và session/connection đã tồn tại: **đừng giả định thay file user là lập tức hủy mọi phiên**.
- Kiểm tra lại một request bằng credential cũ phải thất bại.
- Audit deployment và Host changes trong khoảng nghi ngờ.

### 14.3. Chuyển sang hashed password

Nếu sử dụng Realm dựa trên mật khẩu, hãy cấu hình `CredentialHandler` và dạng mật khẩu lưu trữ được hỗ trợ để tránh plaintext. Thuật toán và parameter (cost, salt, iteration) phải hợp lý với policy/JDK và tải xác thực; không tự tạo hàm hash tùy ý.

Không sao chép hash có sẵn từ tài liệu sang môi trường thật. Tạo credential riêng, quản lý rotation và kiểm tra toàn bộ flow với Realm đang được bật.

### 14.4. Cấu hình account không được đồng nhất trên mọi node?

Nếu chạy nhiều Tomcat nodes trong một cụm, account/password/role khác nhau giữa các node có thể gây 401/403 ngẫu nhiên tùy load balancer. Quản lý cấu hình qua một nguồn chuẩn hoặc identity backend tập trung, nhưng giữ quyền theo môi trường/instance có chủ đích.

Điều này không có nghĩa phải dùng một password cho mọi node và mọi môi trường. Có thể dùng cùng IAM policy nhưng secret riêng và luồng rollout có xác minh.

## 15. Troubleshooting: 401, 403 và các lỗi truy cập

### 15.1. Hiểu mã HTTP trong bối cảnh quản trị

| Biểu hiện | Diễn giải thường gặp | Bước kiểm tra đầu |
|---|---|---|
| TCP connection refused/time out | Firewall, route, listener/Connector không mở, VPN không tới | Host/IP/port, network policy, Connector bind |
| TLS handshake/certificate error | SNI, hostname, chain, certificate hết hạn, client TLS không tương thích | Certificate validation, TLS logs, đúng endpoint |
| `401 Unauthorized` và `WWW-Authenticate` | Chưa có credential hoặc authentication thất bại | Realm nào, account, password, auth scheme |
| `403 Forbidden` | Thiếu role hoặc bị Valve/network policy từ chối | Role mapping, source IP, RemoteCIDRValve logs |
| `404 Not Found` | Manager không được deploy, context path sai hoặc proxy không route | Danh sách deployed Context, proxy route |
| `405 Method Not Allowed` | Gọi nhầm HTTP method | Tài liệu API của đúng Tomcat version |
| HTTP 200 nhưng text body `FAIL` | Text Manager API báo thao tác lỗi ở mức ứng dụng | Nội dung response và log deploy |
| GUI hiện nhưng Text API bị 403 | Account chỉ có `manager-gui` | Tách account script theo thiết kế |
| Text API được nhưng GUI bị 403 | Account chỉ có `manager-script` | Dùng account riêng cho GUI |
| Qua VPN được, qua proxy không | IP nhìn thấy là proxy hoặc header trust chain sai | RemoteIpValve, RemoteCIDRValve và firewall |
| Chỉ một node từ chối | Realm, credential, Valve hoặc deployment khác node | So sánh config và log từng instance |

HTTP 403 **không chứng minh** đúng một lớp nào đã chặn request. Proxy, Tomcat Valve và security-constraint của Manager đều có thể tạo kết quả tương tự. Cần biết request có tới Tomcat không và response do thành phần nào tạo ra.

### 15.2. Từng bước kiểm tra an toàn

1. **Chọn đường hợp lệ:** đang dùng public IP, VPN, bastion hay CI runner? Không kiểm thử bypass bằng một đường ngoài policy.
2. **Xác nhận hostname/port/TLS:** certificate được xác minh, request tới đúng virtual Host.
3. **Kiểm tra firewall/proxy trước:** request có tới đúng Tomcat instance không?
4. **Xác định nguồn IP thực:** Tomcat thấy peer hay client IP sau RemoteIpValve?
5. **Kiểm tra Manager/Host Manager có được deploy:** tránh hiểu sai 404 thành password sai.
6. **Xác định Realm hiệu lực:** `UserDatabaseRealm` hay nguồn identity khác?
7. **Kiểm tra role và interface:** GUI, script, JMX hay Host Manager.
8. **Kiểm tra logs:** HTTP status, Tomcat Manager response body, Authenticator/Realm errors và proxy deny logs.
9. **Sửa từng lớp một trong staging:** không đổi password, role, VPN và allowlist cùng lúc.
10. **Regression test:** chứng minh người được phép truy cập đúng mức, người không được phép vẫn bị chặn.

Không “giải quyết 403” bằng cách cấp tất cả management roles. Điều đó có thể chuyển một lỗi configuration nhỏ thành quyền triển khai mã hoặc thao tác JMX quá rộng.

### 15.3. Ví dụ case: CI deploy nhận 403 sau chuyển sang reverse proxy

Bối cảnh:

~~~text
CI runner 10.44.1.9
       |
       v
Management proxy 10.44.0.5
       |
       v
Tomcat /manager
~~~

Trước đây CI gọi thẳng Tomcat và RemoteCIDRValve allow `10.44.1.9/32`. Sau chuyển proxy, Tomcat nhìn thấy `10.44.0.5` là peer, nên Valve không còn khớp.

Cách xử lý **không phải** tự động allow toàn bộ `10.0.0.0/8`. Thay vào đó:

- Xác nhận proxy là nguồn được quản trị và backend chỉ nhận traffic từ proxy.
- Chọn policy kiểm soát nguồn tại proxy và backend; nếu diễn giải client IP qua RemoteIpValve, cấu hình trusted proxies rõ ràng và test header spoofing.
- Giữ account `manager-script` chỉ cho CI.
- Kiểm tra lại request từ IP không được duyệt vẫn bị từ chối.

### 15.4. Ví dụ case: tài khoản GUI được thêm manager-script cho “tiện”

Một người vận hành có `manager-gui`, sau đó thêm `manager-script` để gọi Text API từ browser test. Dù thao tác thành công, sự kết hợp này tạo một bề mặt rủi ro vì text API không có CSRF protection kiểu HTML.

Cách sửa:

1. Gỡ `manager-script` khỏi tài khoản dùng browser.
2. Tạo service account `manager-script` cho client/automation có kiểm soát.
3. Giới hạn service account theo source network và lưu secret ngoài browser profile.
4. Kiểm thử GUI account bị từ chối ở text API và script account không vào GUI.
5. Review access logs trong khoảng account đã có quyền chồng chéo.

### 15.5. Ví dụ case: tài khoản manager-status bị dùng để xem thông tin nhạy cảm

Monitoring có role `manager-status` và status URL bị proxy route public. Dù không thể deploy WAR, thông tin status có thể hỗ trợ reconnaissance cho attacker. Cần hạn chế monitoring endpoint ở subnet riêng, không quảng bá public, cân nhắc xuất metrics qua agent có policy riêng và kiểm tra trường thông tin nào thực sự cần.

### 15.6. Ví dụ case: reset mật khẩu nhưng credential cũ vẫn có vẻ hoạt động

Nguyên nhân có thể:

- Chỉnh `tomcat-users.xml` nhưng Realm hiệu lực đọc LDAP/DataSource khác.
- UserDatabase không reload ngay hoặc có credential/session cache.
- Browser/curl đang sử dụng thông tin xác thực được cache.
- Request được gửi tới node chưa cập nhật cấu hình.
- Reverse proxy thực thi authentication độc lập với Tomcat.

Điều tra bằng cách xác định **chính xác Realm và node xử lý request**, không tăng quyền file hay restart toàn bộ cụm khi chưa biết nguồn sự thật.

## 16. Runbook khi nghi credential quản trị bị lộ

Tài khoản có `manager-script` hoặc `admin-script` bị lộ có thể là sự cố bảo mật nghiêm trọng. Quy trình phản ứng cần phối hợp IAM, security, operations và release engineering:

1. **Khoanh vùng:** xác định account, Realm, scope Host/instance và thời gian nghi lộ.
2. **Chặn truy cập:** thu hồi/disable account ở identity source hiệu lực, giới hạn network và giảm bề mặt management endpoint; bảo đảm có kênh khẩn cấp an toàn để vận hành.
3. **Rotate secrets:** đổi credential, certificate hoặc token liên quan; tránh ghi secret mới vào log/ticket.
4. **Xác định hành động đã thực hiện:** rà soát Text Manager/Host Manager/JMX requests, deployment history và system logs.
5. **Đối chiếu artifact:** kiểm tra checksum/version WAR và cấu hình Host/Context so với bản phát hành được phê duyệt.
6. **Kiểm tra dấu hiệu persistence:** webapps bất thường, account mới, JAR trong lib, Valve/Realm/Connector bị thay đổi và các background tasks lạ theo phạm vi điều tra.
7. **Khôi phục tin cậy:** redeploy từ artifact đã xác minh, cập nhật bản vá, khởi động lại instance khi cần và theo quy trình incident response.
8. **Giám sát:** tăng audit ở kênh quản trị, theo dõi hoạt động bất thường và xác minh credential cũ không còn dùng được.
9. **Postmortem:** sửa thiếu sót quyền tối thiểu, IP restriction, secret storage hoặc audit; đưa regression test vào quy trình.

Không chỉ đổi mật khẩu rồi đóng sự cố nếu credential đã có quyền deploy. Cần xác minh liệu ứng dụng hoặc cấu hình đang chạy đã bị thay đổi hay chưa.

## 17. Bài tập thực hành

Các bài dưới đây dành cho **lab Tomcat cô lập** với account giả, không dùng Manager/Host Manager production. Mục tiêu là hiểu hiệu lực của các lớp kiểm soát, không phải khai thác endpoint quản trị.

### Bài 1: Ma trận role Manager

Tạo ba tài khoản với role riêng `manager-gui`, `manager-script`, `manager-status` trong user database lab. Với mỗi tài khoản, thử:

~~~text
GET /manager/html
GET /manager/text/list
GET /manager/status
~~~

Lập bảng response HTTP, response body và kết quả role check. Giải thích vì sao không nên cấp cả GUI và script cho một account. Đừng thực hiện deploy/undeploy trong bài đầu.

### Bài 2: Tách Host Manager

Trong lab có Host Manager, tạo account `admin-gui` và account `admin-script` **riêng**. Xác nhận tài khoản `manager-script` của Manager không tự được quyền dùng Host Manager API. Phân tích rủi ro nếu pipeline deploy WAR được cấp thêm quyền quản lý Host.

### Bài 3: Allowlist RemoteCIDRValve

Đặt `RemoteCIDRValve` chỉ trong Context Manager, cho phép loopback và một nguồn lab. Kiểm tra:

- Request từ nguồn được phép, không credential.
- Request từ nguồn được phép, credential đúng role.
- Request từ nguồn không được phép, kể cả credential đúng.
- Một WAR nghiệp vụ trên cùng Host có bị ảnh hưởng hay không.

Kết luận **scope** của Valve bằng kết quả thực tế. Không chỉnh Host/Engine nếu policy chỉ dành cho Context Manager.

### Bài 4: Proxy và IP nguồn

Đặt một reverse proxy lab trước Manager. Kiểm tra IP Tomcat ghi trong access log và so sánh với IP workstation. Sau đó thiết lập trusted proxy handling có kiểm soát, thử request có forwarded header giả **chỉ trong lab** để chứng minh proxy phải sanitize header và backend phải chặn đường vào trực tiếp.

### Bài 5: Tách account người và máy

Giả lập một release pipeline chỉ dùng endpoint `/manager/text/list` và một người vận hành dùng `/manager/html`. Mỗi phía có account, role, nguồn IP và secret lifecycle riêng. Mô tả cách thu hồi account pipeline mà không khóa người vận hành, và ngược lại.

### Bài 6: Diễn tập credential rotation

Trên lab, thay credential của tài khoản `manager-script`; xác minh credential cũ không còn được chấp nhận trên mọi node đã dự kiến. Ghi nhận thời gian hiệu lực và khác biệt nếu dùng Realm file so với identity store ngoài. Kiểm tra log không chứa password.

### Bài 7: Review một kiến trúc chưa an toàn

Cho topology:

~~~text
Internet -> public Tomcat:8080
                |-- /orders
                |-- /manager
                |-- /host-manager

Account ops-all:
    manager-gui, manager-script, manager-jmx,
    admin-gui, admin-script
~~~

Yêu cầu đề xuất kiến trúc cải tiến: có cần Manager public không, tách tài khoản ra sao, ngăn truy cập từ mạng không tin cậy bằng cách nào, và kiểm thử permission như thế nào. Đánh giá việc chỉ đổi context path hoặc tăng độ dài password có đủ không.

## 18. Checklist triển khai thực tế

- [ ] Quản trị từ xa có lý do nghiệp vụ rõ ràng; Manager/Host Manager không cần thì không deploy.
- [ ] Xác nhận chính xác các Context quản trị đang được deploy trên từng instance.
- [ ] Chỉ cho phép kết nối từ VPN/bastion/CI/monitoring network đã được duyệt.
- [ ] Firewall và proxy ngăn client public nối thẳng backend.
- [ ] Context Manager và Host Manager có allowlist IP/CIDR riêng khi cần.
- [ ] `RemoteCIDRValve`/`RemoteAddrValve` cấu hình ở đúng Context, không vô tình chặn toàn Host.
- [ ] Khi dùng proxy, xác minh `getRemoteAddr()`, RemoteIpValve và thứ tự Valve theo môi trường.
- [ ] Proxy loại bỏ/ghi đè untrusted forwarded headers; không tin IP từ header do client tạo.
- [ ] Dùng HTTPS hợp lệ, kiểm tra certificate, DNS/SNI và renewal.
- [ ] Không truyền credential qua HTTP; không tắt certificate verification trong production.
- [ ] Realm đang dùng được xác định đúng; kho tài khoản, CredentialHandler và secret storage bảo vệ.
- [ ] Tài khoản human GUI không có `manager-script`/`manager-jmx`.
- [ ] Host Manager GUI/script account được tách riêng.
- [ ] Account monitoring không có quyền deploy; account CI không có quyền Host Manager nếu không cần.
- [ ] Kiểm tra phạm vi `manager-script` thực tế; không tuyên bố per-app deploy permission nếu chưa enforce.
- [ ] Mỗi account có owner, thời hạn review, rotation/revoke runbook.
- [ ] MFA/SSO/VPN policy cho human administrator được thực thi ở lớp phù hợp.
- [ ] Logs ghi principal/source/method/endpoint/result có redaction; không log credentials.
- [ ] CI deploy xác minh cả kết quả API lẫn application health, checksum release.
- [ ] Test positive và negative paths: ngoài CIDR, sai mật khẩu, thiếu role, sai interface.
- [ ] Đánh giá quyền OS và cập nhật bản vá Tomcat/Manager.
- [ ] Có runbook nếu credential bị lộ hoặc xuất hiện WAR/Host lạ.

## 19. Ghi nhớ

**Quản trị từ xa Tomcat là một khả năng quyền cao, không chỉ là một trang web tiện ích.** Manager và Host Manager có interface khác nhau, với role khác nhau: `manager-gui` cho trình duyệt, `manager-script` cho Text API, `manager-jmx` cho JMX proxy, `manager-status` cho status; `admin-gui` và `admin-script` cho Host Manager. Vì rủi ro CSRF của các API dành cho script, **không gộp tài khoản GUI với script/JMX**.

**Role không thay thế giới hạn nguồn truy cập.** Giữ management endpoint trên mạng riêng hoặc qua VPN/bastion, dùng firewall/proxy và `RemoteCIDRValve`/`RemoteAddrValve` ở scope đúng. Khi có reverse proxy, Tomcat có thể nhìn thấy IP proxy thay vì IP người dùng: chỉ tin client IP từ forwarded headers khi trusted proxy chain và backend network đã được cấu hình đúng.

Với production, nguyên tắc là **ít tài khoản nhất, ít role nhất, ít nguồn IP nhất, ít endpoint quản trị nhất**, có TLS, log kiểm toán, rotation, kiểm thử quyền từ chối và quy trình phản ứng khi credential bị lộ. Nếu không cần web administration, **không deploy Manager/Host Manager** là lựa chọn nên ưu tiên.

## Tài liệu tham khảo

- [Apache Tomcat – Manager App HOW-TO](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html): role Manager, HTML/Text/JMX interfaces, tài khoản và lưu ý CSRF.
- [Apache Tomcat – Host Manager App HOW-TO](https://tomcat.apache.org/tomcat-11.0-doc/host-manager-howto.html): role `admin-gui`/`admin-script` và quản lý virtual hosts.
- [Apache Tomcat – Valve Component](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html): `RemoteAddrValve`, `RemoteCIDRValve`, `RemoteIpValve` và AccessLogValve.
- [Apache Tomcat – Realm Configuration HOW-TO](https://tomcat.apache.org/tomcat-11.0-doc/realm-howto.html): các Realm, nguồn identity/role và CredentialHandler.
- [Apache Tomcat – Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html): hardening Tomcat, ví dụ ứng dụng mặc định và những lưu ý vận hành.
- [Apache Tomcat – Context Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html): phạm vi Context descriptor, deployment và inheritance.

Các đường dẫn tham khảo dùng nhánh Tomcat 11. Khi vận hành Tomcat 9/10.1/11 hoặc một distribution đã tùy biến, cần đối chiếu **đúng tài liệu của phiên bản đang chạy**, cách Manager/Host Manager được deploy, Realm hiệu lực và các thuộc tính Valve/Connector thực tế. Những IP, hostname, account, password và URL trong bài đều là ví dụ cho môi trường học tập, không phải cấu hình có thể áp dụng nguyên trạng vào production.
