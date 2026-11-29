# Kiểm toán thao tác quản trị và ứng phó tài khoản bị lộ

Apache Tomcat có thể được quản trị từ xa qua ứng dụng Manager, Host Manager, giao diện JMX, công cụ CI/CD, kênh SSH hoặc các cổng quản trị do tổ chức triển khai. Những kênh này rất hữu ích khi cần xem trạng thái JVM, deploy WAR, reload ứng dụng hoặc thao tác với virtual host. Nhưng quyền quản trị cũng là một bề mặt tấn công lớn: kẻ có được mật khẩu `manager-script`, quyền `admin-script` hoặc thông tin kết nối JMX có thể làm gián đoạn dịch vụ, triển khai mã không được phê duyệt hoặc thay đổi cấu hình ảnh hưởng nhiều ứng dụng.

Hai câu hỏi phải được trả lời riêng: **Ai đã thực hiện hành động gì, vào lúc nào, trên instance và artifact nào?** và **Điều gì phải làm ngay khi nghi ngờ thông tin xác thực của người quản trị đã bị lộ?** Access log chỉ ghi request HTTP và kết quả ở một mức độ nhất định; một bản ghi `200` hoặc `401` không tự chứng minh hành động kinh doanh hay thay đổi hệ thống đã thành công. Một quy trình kiểm toán đáng tin cậy cần tương quan request, danh tính, thay đổi cấu hình, sự kiện từ kho mã/CI, log ở lớp OS/IdP và kết quả sau triển khai. Khi xảy ra sự cố, phải vừa ngăn quyền bị lạm dụng tiếp tục, vừa bảo toàn bằng chứng để biết phạm vi ảnh hưởng.

Bài học đặt trong chương **Quản trị từ xa** của module Apache Tomcat, tập trung vào Tomcat 11 và các nguyên tắc vận hành production: phân vai, giới hạn bề mặt quản trị, thu thập audit evidence, phát hiện dấu hiệu compromise, thu hồi quyền, xoay secret, điều tra, phục hồi và kiểm thử runbook. Các ví dụ dùng hostname và tài khoản giả định; không sử dụng chúng làm thông tin đăng nhập thật.

## 1. Những kênh quản trị cần được kiểm kê

Trước khi thiết kế log và ứng phó, phải xác định **mọi con đường có thể tác động đến trạng thái Tomcat**, không chỉ URL `/manager/html`.

| Kênh | Hành động điển hình | Dấu vết cần có | Rủi ro |
|---|---|---|---|
| Manager HTML: `/manager/html` | Xem ứng dụng, deploy/undeploy/reload/start/stop | Proxy/access log, sự kiện deploy, bản phát hành, tài khoản | Có thể thay mã ứng dụng |
| Manager text: `/manager/text/*` | Tự động deploy, reload, xem session/serverinfo | HTTP method/path/status, CI job, artifact hash, role | Phù hợp automation, rất nhạy cảm |
| Manager JMX proxy: `/manager/jmxproxy/*` | Truy cập MBean qua HTTP | Access log, audit gateway, MBean operation | Quyền thao tác nội bộ rất rộng |
| Host Manager HTML/text: `/host-manager/*` | Thêm/xóa/start/stop virtual host; persist | Proxy log, thay đổi Host, cấu hình đã lưu | Có thể ảnh hưởng nhiều Context |
| JMX/RMI remote | Đọc/ghi MBean, gọi operation | Network/JMX gateway, OS/JVM logs, audited change | Quyền mạnh, log xác thực thất bại có thể thiếu |
| CI/CD, Ant/Maven/Gradle deploy tool | Đưa WAR vào Manager hoặc appBase | Pipeline run, approver, checksum, deployment result | Secret máy móc dễ bị lộ trong CI |
| SSH/RDP, service manager | Sửa `server.xml`, restart Tomcat, đổi keystore | Bastion/PAM, OS audit, git/config management | Có thể bypass các URL quản trị |
| Config/secret store, container orchestrator | Sửa image, mount, secret hoặc environment | Audit control plane, secret access log, rollout events | Thay hệ thống không cần vào Manager |

Phải làm rõ **quản trị của Tomcat** khác với admin trong chính ứng dụng nghiệp vụ. Một tài khoản có `ROLE_ADMIN` của Spring Security trong WAR không tự có vai trò `manager-script` của Tomcat và ngược lại. Không dùng chung credential và không gộp hai miền phân quyền này nếu không có yêu cầu được phê duyệt.

### Phạm vi ảnh hưởng của một credential bị lộ

- `manager-status`: thiên về quan sát Server Status nhưng vẫn có thể lộ thông tin vận hành.
- `manager-gui`: truy cập giao diện HTML Manager để thực hiện thao tác quản trị.
- `manager-script`: truy cập text interface cho automation và Server Status.
- `manager-jmx`: truy cập JMX proxy qua Manager và Server Status; cần coi là quyền đặc biệt nhạy cảm.
- `admin-gui`/`admin-script`: quản trị virtual host qua Host Manager.
- JMX remote readwrite, SSH service account, credential CI có quyền deploy: không thuộc cùng hệ role của Manager nhưng có tác động tương đương hoặc lớn hơn.

**Blast radius** phụ thuộc quyền thật, vị trí Realm, Host/Context, quyền filesystem và network. Một tài khoản chỉ được đọc trạng thái khác với tài khoản deploy được WAR; nhưng ngay cả quyền quan sát vẫn có thể để lộ thông số JVM và cấu hình giúp kẻ tấn công mở rộng xâm nhập.

## 2. Quyền quản trị của Manager và Host Manager

Theo tài liệu Manager App của Tomcat 11, bốn vai trò Manager là:

| Role | Phạm vi |
|---|---|
| `manager-gui` | Giao diện HTML Manager |
| `manager-status` | Trang Server Status |
| `manager-script` | Text API dành cho công cụ và Server Status |
| `manager-jmx` | JMX Proxy Servlet và Server Status |

Host Manager dùng:

| Role | Phạm vi |
|---|---|
| `admin-gui` | Giao diện HTML Host Manager |
| `admin-script` | Text API Host Manager |

Không cấp cả bộ role “để tiện vận hành”. Tách tài khoản cá nhân chỉ dùng UI, tài khoản service dùng script, tài khoản giám sát cần quyền status và tài khoản break-glass có quy trình cấp quyền tạm thời.

### Khác biệt CSRF cực kỳ quan trọng

Manager HTML có biện pháp bảo vệ CSRF, nhưng Tomcat nhấn mạnh **text interface và JMX proxy không được bảo vệ CSRF theo cùng cách**. Vì vậy:

- Không cấp đồng thời `manager-gui` với `manager-script`/`manager-jmx` cho cùng một user nếu không có lý do và biện pháp riêng.
- Tài khoản automation không được dùng thường xuyên trong trình duyệt người vận hành.
- Sau khi dùng tài khoản có `manager-script` hoặc `manager-jmx` để truy cập từ trình duyệt, cần đóng mọi cửa sổ trình duyệt theo khuyến cáo Tomcat; tốt hơn là tránh kiểu truy cập đó hoàn toàn.
- Không coi HTTP GET là “chỉ đọc”: một số Manager text commands có thể thực hiện thao tác đổi trạng thái qua request.

Host Manager cũng là giao diện nhạy cảm. Không cấp `admin-script` cho automation deploy WAR thông thường chỉ vì nó cần gọi `/manager/text`.

### Nguồn thông tin xác thực

Vai trò có thể nằm trong UserDatabaseRealm/MemoryUserDatabase tại `conf/tomcat-users.xml`, JDBC DataSourceRealm hoặc LDAP/JNDIRealm. Vì vậy, việc đổi mật khẩu phải thực hiện **tại nguồn danh tính hiệu lực**. Sửa file `tomcat-users.xml` sẽ vô ích nếu Manager đang xác thực bằng một Realm khác; thay đổi nguồn user có thể cần reload/restart hoặc được Realm nhận động tùy implementation và cấu hình.

Tomcat không cấp `manager-gui` cho user trong Realm mặc định một cách tự động. Nếu ứng dụng Manager/Host Manager không cần thiết, giảm bề mặt bằng cách không triển khai hoặc ngừng cho truy cập qua proxy/network; không giữ tài khoản quản trị được cấp quyền nhưng không dùng.

## 3. Ranh giới mạng trước khi nói đến logging

Một URL quản trị được log đầy đủ **không có nghĩa nó an toàn khi công khai Internet**. Biện pháp phòng ngừa cần ưu tiên:

1. Chỉ cho truy cập qua VPN, bastion, private network hoặc mạng quản trị tương đương.
2. Áp allowlist nguồn bằng firewall/security group hoặc tại lớp proxy; có thể bổ sung `RemoteCIDRValve` trong Context.
3. Dùng HTTPS/TLS cho kênh HTTP; không cho credential BASIC đi qua kết nối plaintext.
4. Dùng nguồn identity tin cậy, mật khẩu mạnh, secret manager và MFA ở access gateway/IdP nếu kiến trúc hỗ trợ.
5. Không cho truy cập trực tiếp vào Connector từ Internet để bypass các policy của reverse proxy.
6. Tách role/credential cho người và máy; ưu tiên token/secret ngắn hạn hoặc identity workload ở lớp orchestration nếu được hỗ trợ.
7. Loại bỏ những ứng dụng/kênh quản trị không sử dụng; review định kỳ mọi entry point.

Ví dụ hạn chế Manager chỉ cho loopback tại Context descriptor của chính Manager:

~~~xml
<Context privileged="true">
    <Valve className="org.apache.catalina.valves.RemoteCIDRValve"
           allow="127.0.0.0/8,::1/128" />
</Context>
~~~

Đây là ví dụ tham khảo của tài liệu Tomcat. Không dùng nguyên xi nếu truy cập hợp lệ đi từ reverse proxy trên một địa chỉ nội bộ khác; cần xác định chính xác peer IP, topology và cấu hình `RemoteIpValve`. `RemoteCIDRValve` là lớp bổ sung, không thay firewall. Cần kiểm tra IPv4/IPv6 và trường hợp client bị proxy chuyển đổi địa chỉ.

Khi có `RemoteIpValve`, proxy đáng tin phải **xóa và thiết lập lại** các header như `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host`. Nếu app tùy tiện tin header client gửi, một kẻ tấn công có thể giả địa chỉ nguồn hoặc ảnh hưởng redirect/login. Trong các deployment cần ràng buộc theo peer TCP, `RemoteCIDRValve` có lựa chọn `usePeerAddress` để kiểm tra địa chỉ kết nối trực tiếp.

## 4. Thế nào là một sự kiện audit đủ dùng?

Một dòng access log nói “client X gọi `/manager/text/deploy` và server trả 200” chưa đủ để trả lời người đó có deploy đúng artifact hay không. Audit record lý tưởng gồm:

| Trường | Ví dụ | Mục đích |
|---|---|---|
| `timestamp_utc` | `2026-11-28T06:10:15.123Z` | Tương quan nhiều node; đồng bộ NTP |
| `actor_id` | `svc-release-prod` | Danh tính thực, không chỉ IP |
| `auth_source` | `realm-ldap`, `idp`, `ci-oidc` | Biết ai đã xác thực |
| `source_ip` / `proxy_peer` | IP do lớp tin cậy xác nhận | Phân tích nguồn truy cập |
| `request_id` / `change_id` | `change-20261128-042` | Nối proxy, gateway, CI, Tomcat |
| `node_id` / `host` | `tomcat-prod-03` | Instance bị tác động |
| `channel` | `manager-text`, `jmx-rmi` | Bề mặt quản trị |
| `action` | `deploy`, `undeploy`, `reload`, `host-persist` | Hành động có ý nghĩa |
| `target` | `/shop`, `localhost` hoặc MBean object name | Phạm vi tác động |
| `artifact_version` / `sha256` | Version + SHA-256 WAR | Xác minh nội dung triển khai |
| `decision` / `result` | `allowed`, `denied`, `failed`, `verified` | Phân biệt ý định và kết quả |
| `approval_ref` | ID phiếu thay đổi | Có đúng quy trình không |

Đây là **schema kiểm toán do tổ chức đề xuất**, không phải một định dạng Tomcat tự sinh đầy đủ. Cần thu thập/chuẩn hóa từ nhiều nguồn và phải đánh dấu trường nào được xác nhận trực tiếp, trường nào chỉ suy ra qua tương quan.

Ví dụ bản ghi ở deployment gateway hoặc CI:

~~~json
{
  "timestamp_utc": "2026-11-28T06:10:15.123Z",
  "actor_id": "svc-release-prod",
  "channel": "manager-text",
  "action": "deploy",
  "target": "/shop",
  "node_id": "tomcat-prod-03",
  "artifact_version": "shop-2026.11.28",
  "artifact_sha256": "<approved-sha256>",
  "change_id": "change-20261128-042",
  "decision": "allowed",
  "result": "verified"
}
~~~

**Không ghi** mật khẩu, bearer token, cookie `JSESSIONID`, nội dung `Authorization`, private key, JMX credentials hoặc giá trị secret vào audit record. IP, username và các thông tin định danh khác vẫn có thể là dữ liệu cá nhân; cần policy truy cập/retention phù hợp.

### Danh tính người và danh tính pipeline

Nếu tất cả admin dùng một tài khoản `tomcat-admin`, log không thể phân biệt ai đã thao tác. Nếu mọi deploy đi qua một `svc-release-prod`, cần liên kết các sự kiện bằng `pipeline_run`, `initiator`, `approver` và `change_id` để quy trách nhiệm.

Không nhét username vào query parameter chỉ để đưa nó vào log, vì client có thể giả và query có thể bị sao chép vào nhiều hệ thống. Danh tính phải đến từ một authentication source tin cậy hoặc từ CI/IdP audit được ký hoặc bảo vệ phù hợp.

## 5. Bốn lớp log cần tương quan

~~~mermaid
flowchart LR
    A["Người quản trị hoặc CI"] --> B["SSO / VPN / Proxy"]
    B --> C["Tomcat Manager/Host Manager"]
    C --> D["WAR / Context / MBean"]
    A -.-> E["IdP + CI audit"]
    B -.-> F["Proxy access/security logs"]
    C -.-> G["Tomcat AccessLogValve + JULI"]
    D -.-> H["Deploy logs + checksums + OS audit"]
    E --> I["Centralized audit & SIEM"]
    F --> I
    G --> I
    H --> I
~~~

**Lớp 1 — Identity và access gateway:** đăng nhập SSO, MFA, VPN, bastion, quyền bị thay đổi, khóa tài khoản, địa chỉ nguồn đáng tin. Đây thường là nơi xác định con người cụ thể sau một service credential.

**Lớp 2 — Proxy và network:** method, path, response status, source peer, request ID, TLS metadata và deny events. Proxy phải nhận biết route `/manager/*`, `/host-manager/*` và JMX endpoint nếu có gateway HTTP.

**Lớp 3 — Tomcat:** AccessLogValve, Catalina/JULI, log deploy, Realm/Authenticator khi được cấu hình phù hợp. Dòng access log có thể cho biết URI, status, remote user; nhưng mặc định không thể kết luận đầy đủ đối tượng bị thay đổi hoặc MBean operation.

**Lớp 4 — Deployment/host/JVM:** pipeline, source control, registry checksum, thay đổi `server.xml`/`tomcat-users.xml`/Context XML, file WAR mới, service restart, JMX gateway, OS audit và container orchestrator events.

Không chỉ thu log tại máy Tomcat rồi để chính tiến trình đó có quyền xóa tất cả. Gửi log gần thời gian thực tới collector/central storage có quyền tách biệt, retention, integrity control và cảnh báo mất nguồn log. Nếu host bị chiếm quyền, log cục bộ có thể bị sửa hoặc xóa.

## 6. AccessLogValve cho đường quản trị

Tomcat `AccessLogValve` ghi request theo cấu hình `pattern`. Một bản ghi hữu ích cho điều tra cần biết thời gian, IP, method, **đường dẫn không chứa query**, status, authenticated user và request ID đã được xác thực từ proxy.

Ví dụ một `Valve` ở cấp `Host` (fragment trong `server.xml`):

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="admin_access."
       suffix=".log"
       rotatable="true"
       pattern="%a %t %m %U %s %D %u %{X-Request-ID}i" />
~~~

Khi gắn Valve ở cấp Host, nó có thể log **mọi request** của Host, không chỉ Manager. Chọn đúng vị trí (Host/Context/Engine), filename riêng khi có nhiều access logger và capacity/retention phù hợp. Nếu đặt Valve trong Context riêng của Manager hoặc Host Manager, phạm vi log hẹp hơn nhưng có thể bỏ sót request bị chặn trước Context; nên kết hợp với access log tại proxy/Host.

Ý nghĩa token:

| Token | Nội dung |
|---|---|
| `%a` | Remote IP Tomcat nhìn thấy; có thể là proxy |
| `%t` | Thời điểm request theo Common Log Format |
| `%m` | HTTP method |
| `%U` | Request URL path, không gồm query string |
| `%s` | HTTP response status |
| `%D` | Thời gian xử lý tính bằng microseconds |
| `%u` | Remote username đã xác thực nếu có; không có thì `-` |
| `%{X-Request-ID}i` | Giá trị request header `X-Request-ID` nếu proxy cung cấp |

Nếu request đi qua reverse proxy, `%a` có thể là IP proxy hoặc địa chỉ client đã xử lý bởi `RemoteIpValve`; hãy kiểm tra `requestAttributesEnabled` và thứ tự Valve/proxy phù hợp. Header `X-Request-ID` cũng có thể do client tự tạo nếu proxy không ghi đè: **không mặc nhiên coi request ID hay IP trong header là bằng chứng danh tính**.

### Vì sao tránh log query string của Manager?

`%r` là request line đầy đủ và `%q` là query string. Một số Manager text commands truyền `path`, `war`, `config` hoặc tham số khác trong query. Ghi nguyên query có thể vô tình đưa đường dẫn nhạy cảm, identifier hoặc token của ứng dụng/proxy vào log.

Vì vậy:

- Ưu tiên `%m` + `%U` trong access log chung.
- Tạo audit record **có chọn lọc và allowlist field** tại CI/deployment gateway để ghi target context/artifact/version.
- Không thu `Authorization`, Cookie, body hoặc toàn bộ header.
- Nếu cần query cho điều tra, xác định từng tham số an toàn và redact bí mật từ **trước khi lưu**, không dựa vào việc xóa thủ công sau.

Lưu ý: `%u` không luôn có giá trị khi authentication ở proxy/IdP chứ không phải Tomcat Realm. Trong trường hợp đó, liên kết với IdP/gateway log đáng tin, không ghi header `X-User` do client tùy ý gửi.

## 7. Phân biệt “request đã vào” và “thao tác đã thành công”

Không được suy luận rằng mọi HTTP 200 tại `/manager/text/deploy` đều đồng nghĩa một WAR đã deploy thành công. Manager text API sử dụng response body có thông điệp `OK` hoặc `FAIL` tùy command. Một hệ thống kiểm toán đáng tin cần xác minh **trạng thái hậu điều kiện**:

- CI xác nhận Manager trả kết quả và parser xử lý đúng thông điệp.
- So sánh Context path/version trong danh sách ứng dụng với kế hoạch triển khai.
- Đối chiếu SHA-256 của WAR phát hành với artifact ở vị trí deploy.
- Kiểm tra application health, logs và release ID mà ứng dụng cung cấp.
- Đối chiếu thời gian, node, approver và ticket change.

Các hành động quan trọng cần có audit riêng:

| Hành động | Bằng chứng sau thao tác |
|---|---|
| Deploy/Update WAR | Artifact hash/version, Context path, health và log |
| Undeploy | Context không còn; ai phê duyệt và backup còn không |
| Reload/Start/Stop | Trạng thái Context, lỗi khởi động, tác động session |
| Expire sessions | Phạm vi session, lý do và quyết định được phê duyệt |
| Add/Remove/Start/Stop Host | Danh sách Host, cấu hình và tính sẵn sàng |
| Host Manager `persist` | Diff `server.xml`/Host config và bản snapshot |
| JMX set/invoke | ObjectName, operation/attribute, trước/sau và log gateway |
| Thay user/role hoặc secret | Nguồn Realm/IdP, revision, actor và hiệu lực |
| Restart JVM/service | Host process ID, startup arguments, config checksum |

Không nhầm **audit của ý định (command issued)** với **audit của kết quả (state observed)**. Đôi khi lệnh trả lỗi nhưng một phần tác động đã xảy ra; đôi khi lệnh thành công nhưng sau đó Context tự restart hoặc bị orchestration thay đổi.

## 8. Kiểm toán JMX/RMI và Host Manager

Tomcat có thể expose nội dung JVM qua JMX. Tài liệu bảo mật chính thức cảnh báo JMX remote thường có phạm vi kiểm soát rộng, quyền giữa readonly/readwrite không quá chi tiết và **nhiều JRE JMX agent không log đầy đủ các lần xác thực thất bại hoặc tự khóa tài khoản**. Vì vậy, không thể chỉ nhìn Catalina access log để kết luận JMX không bị tấn công.

Biện pháp nên áp dụng:

- Không bật JMX remote khi không cần; monitoring nội bộ cùng UID có thể dùng local connection.
- Với remote JMX, bind trên mạng nội bộ, firewall allowlist, TLS, authentication và credential riêng.
- Kiểm soát RMI registry/connector ports theo topology (cổng JMX không nhất thiết chỉ có một nếu không cấu hình RMI port).
- Không bật các lựa chọn `jmxremote.authenticate=false` hoặc `jmxremote.ssl=false` trên đường mạng production không tin cậy; tài liệu Tomcat có ví dụ tối giản để minh họa, không phải hardening production.
- Đặt file password/access của JMX chỉ cho service user được đọc; tách monitor readonly với operator readwrite.
- Ghi log ở gateway/bastion/network và OS/JVM nơi có thể; cân nhắc JMX proxy có audit nhưng nhớ đó cũng là bề mặt quyền cao.

Host Manager có vai trò `admin-gui`/`admin-script` và các lệnh quản lý virtual host như list/add/remove/start/stop/persist. Những thao tác `persist` có thể ghi trạng thái Host vào cấu hình để tồn tại sau restart. Nếu tài khoản `admin-script` bị lộ, việc chỉ tìm file WAR mới là chưa đủ: phải kiểm tra cả các Host được thêm/xóa và cấu hình được ghi lại.

**Không đặt `admin-script` hay `manager-jmx` trong một credential có thể dùng chung nhiều môi trường.** Việc dùng chung secret dev/staging/prod làm một sự cố nhỏ thành đường xâm nhập sang production.

## 9. Dấu hiệu tài khoản quản trị có thể bị lộ

Không có một log event nào tự chứng minh đầy đủ “credential đã bị đánh cắp”. Cần kết hợp nhiều dấu hiệu, xếp mức độ tin cậy và tránh kết luận vội khi chưa đối chiếu change window.

### Nhóm A — Dấu hiệu ở lớp identity

- Nhiều lần xác thực thất bại bất thường đối với một tài khoản quản trị.
- Đăng nhập thành công từ IP/ASN/vùng địa lý hoặc thiết bị chưa từng được phê duyệt.
- Đăng nhập ngoài thời gian trực ca, hoặc từ hai địa điểm không phù hợp về thời gian.
- Tài khoản service CI xuất hiện trên trình duyệt người dùng, trong VPN login cá nhân hoặc dùng ngoài pipeline.
- Tài khoản đã hết hạn/đã thu hồi nhưng vẫn có hoạt động.
- Có thay đổi MFA, password recovery, role grant hoặc đăng ký thiết bị mới ngoài quy trình.
- Xuất hiện secret trong repository, log pipeline, ticket, chat hoặc artifact build.

Lưu ý: VPN, NAT, proxy và mobile network có thể làm IP thay đổi bình thường. Đừng khóa tài khoản chỉ vì một IP mới mà không xét lịch sử, MFA, session và nguồn tin cậy. Ngược lại, login từ IP “quen” không chứng minh an toàn khi máy admin hoặc VPN credential đã bị chiếm.

### Nhóm B — Dấu hiệu ở Tomcat và application deployment

- `/manager/text/deploy`, `/undeploy`, `/reload`, `/stop` hoặc `/host-manager/text/*` bị gọi ngoài release window.
- Có WAR, JSP, JAR, Context XML hoặc Host mới không khớp release manifest.
- File `tomcat-users.xml` hoặc cấu hình Realm thay đổi không qua config management.
- Quyền `manager-script`, `manager-jmx` hoặc `admin-script` được thêm vào tài khoản lạ.
- `server.xml` xuất hiện Connector/Realm/Valve thay đổi, hoặc Host Manager thực hiện `persist` ngoài quy trình.
- Container restart bất thường; xuất hiện JVM flags hoặc JMX listener không có trong baseline.
- Access log cho thấy thử nhiều endpoint quản trị, chuyển từ 401/403 sang 200 hoặc response 302; phải xem ngữ cảnh để biết đó có phải thành công thực sự không.
- Log tập trung mất dữ liệu hoặc audit forwarding dừng đúng lúc xuất hiện thay đổi deployment.

### Nhóm C — Dấu hiệu ở CI/CD, OS và JMX

- Pipeline deploy chạy không có commit/approval hợp lệ, hoặc job đã chạy với phiên bản secret cũ sau ngày revoke.
- Artifact hash ở node khác hash được CI phát hành; có deploy ngoài pipeline.
- File trong `webapps` hoặc `conf` bị ghi bởi process ngoài deployer đã phê duyệt.
- SSH/RDP session dùng service account hoặc tài khoản break-glass bất thường.
- Network cho thấy kết nối mới vào JMX/RMI hoặc Manager từ nguồn không thuộc allowlist.
- Có MBean operation/write, restart hoặc thay config mà change ticket không ghi nhận.

Với JMX remote, thiếu log login failed **không đồng nghĩa** không bị thử đăng nhập. Tomcat cảnh báo cơ chế access control/logging của JMX phụ thuộc JRE và thường có hạn chế; cần bù bằng log firewall/bastion và policy mạng.

## 10. Tạo cảnh báo có khả năng hành động

Một cảnh báo tốt cần đủ dữ liệu để người trực ca trả lời: tài khoản nào, đã vào kênh nào, hành động gì, trên môi trường nào, có change ticket hợp lệ không và phải ngăn ở đâu.

| Tên cảnh báo | Điều kiện gợi ý | Ưu tiên tương đối | Bước xác minh |
|---|---|---|---|
| Unexpected Manager write | Deploy/undeploy/reload ngoài window | Cao | Đối chiếu CI run, ticket, WAR SHA-256 |
| New privileged role | Grant `manager-jmx`/`admin-script` mới | Cao | IdP/Realm audit, approver, rollout |
| New JMX listener | Port/bind JMX mở ngoài baseline | Cao | JVM options, network, config diff |
| Suspicious successful admin login | Đăng nhập từ nguồn chưa duyệt | Cao nếu có thêm dấu hiệu | MFA, source IP, session/activity |
| Repeated auth failure | Nhiều 401 trong cửa sổ ngắn | Trung bình/Cao tùy ngữ cảnh | Error/auth log và lockout policy |
| Artifact drift | WAR checksum khác bản phát hành | Cao | Kiểm tra node, manifest, deploy log |
| Host configuration drift | Host/Realm/Connector thay đổi ngoài change | Cao | Diff cấu hình và audit Host Manager |
| Audit feed loss | Một node không gửi log trong thời gian dài | Cao với kênh admin | Health collector, disk, log rotation |
| Break-glass account use | Tài khoản khẩn cấp được kích hoạt | Cao | Incident/change record và người phê duyệt |

Các ngưỡng như “n lần trong m phút” phải được hiệu chỉnh theo traffic thật, không sử dụng một giá trị cứng cho mọi môi trường. Dữ liệu Manager và proxy không đủ để đánh giá login attempt nếu proxy/IdP thực hiện xác thực bên ngoài; alert phải đọc đúng tầng có thông tin.

### Chống mất log và giả mạo dữ liệu audit

- Đồng bộ NTP cho proxy, Tomcat, CI, IdP và collector; lưu UTC và timezone khi cần.
- Đẩy log sang nơi tách quyền khỏi tài khoản chạy Tomcat.
- Cấu hình retention phù hợp pháp lý/ứng dụng; kho điều tra chỉ cho nhóm có thẩm quyền truy cập.
- Theo dõi lag, missing intervals, source restart và rotation errors.
- Kiểm tra integrity bằng checksum/chữ ký hoặc cơ chế immutable retention của hệ thống lưu trữ.
- Giữ version của parser/normalization vì format thay đổi có thể làm rule SIEM bỏ sót sự kiện.

Log bị chính tiến trình ứng dụng ghi đè có thể mất giá trị chứng cứ. Một hệ thống kiểm toán tốt kết hợp **log độc lập**, bằng chứng ở CI/IdP và trạng thái artifact trên disk.

## 11. Mô hình ứng phó sự cố: phát hiện → cô lập → phục hồi

Khi nghi ngờ một tài khoản quản trị bị lộ, **mục tiêu trước tiên là dừng khả năng lạm dụng tiếp theo mà không phá hủy bằng chứng**. Phải có người chịu trách nhiệm điều phối incident, người duyệt thay đổi production và kênh liên lạc ngoài hệ thống có thể đã bị ảnh hưởng.

~~~mermaid
flowchart TD
    A["Phát hiện leak hoặc hành động admin lạ"] --> B["Triage: xác minh tín hiệu và phạm vi"]
    B --> C{"Có quyền admin đáng tin cậy còn bị lạm dụng?"}
    C -->|"Có hoặc chưa loại trừ được"| D["Contain: khóa truy cập/thu hồi credential"]
    C -->|"Không rõ"| E["Bảo toàn logs, snapshot và tiếp tục điều tra"]
    D --> E
    E --> F["Xác định thay đổi WAR/Realm/Host/JMX/CI"]
    F --> G["Xoay secret và loại bỏ foothold"]
    G --> H["Khôi phục từ artifact/config sạch đã xác minh"]
    H --> I["Test, mở traffic theo từng node"]
    I --> J["Giám sát tái xâm nhập và hậu kiểm"]
~~~

Không nên tiếp tục deploy bằng chính credential nghi ngờ bị lộ chỉ để “xem còn hoạt động không”. Tất cả thao tác kiểm tra/cô lập phải dùng kênh tin cậy thay thế với quyền tối thiểu và được ghi lại.

### Giai đoạn 0 — Kích hoạt incident và giữ chứng cứ

1. Ghi nhận thời điểm, nguồn cảnh báo, tài khoản, môi trường, IP và mọi change đang diễn ra.
2. Thông báo đúng nhóm Incident Response, security, platform và owner ứng dụng qua kênh có thể tin cậy.
3. Đánh dấu pipeline/maintenance đang hoạt động để phân biệt deploy hợp lệ với hành động bất thường.
4. Sao lưu hoặc snapshot các audit log trung tâm, IdP events, CI job history, proxy logs, Catalina/JULI, config diff và WAR hash.
5. Ghi ai thu thập, lúc nào, nguồn nào và checksum bằng chứng; giới hạn quyền truy cập.
6. Không xóa log, không sửa file nghi ngờ, không gõ thêm lệnh làm thay đổi hiện trường khi chưa đánh giá.

Trong sự cố có tác động ngay, containment có thể phải đi trước việc sao chép đủ bằng chứng. Thứ tự thực tế do incident commander quyết định dựa trên rủi ro; không giữ một kênh deploy bị lộ chỉ vì đang muốn thu log đẹp hơn.

### Giai đoạn 1 — Containment nhanh, có khả năng hoàn tác

- Vô hiệu hóa tài khoản tại **nguồn identity hiệu lực** (Realm/IdP/LDAP/secret manager), không chỉ sửa tài khoản trong một file không được dùng.
- Thu hồi quyền `manager-script`, `manager-jmx`, `admin-script` và các credential khác cùng principal nếu bị ảnh hưởng.
- Hạn chế network access đến Manager/Host Manager/JMX bằng firewall/proxy/VPN khi cần, chỉ giữ đường quản trị cứu hộ đã được phê duyệt.
- Tạm dừng pipeline deploy tự động dùng secret nghi ngờ; ngăn job mới lấy credential cũ.
- Thu hồi token/session/SSH certificate/API credential có thể được sinh từ account đó; vô hiệu hóa session của gateway/IdP khi hỗ trợ.
- Nếu JMX hoặc CI có quyền thay cấu hình/runtime, kiểm tra thêm khả năng tạo user mới và credential persistence.

Không dùng một lệnh “kill all sessions” trên mọi ứng dụng như phản xạ mặc định: có thể làm mất giao dịch người dùng. Cần phân biệt session của Manager/IdP với session nghiệp vụ và cân nhắc mức độ khẩn cấp.

### Giai đoạn 2 — Xác định blast radius

Trả lời một cách có bằng chứng:

- Secret bị lộ từ lúc nào? Có thể bị đọc bởi ai hoặc hệ thống nào?
- Credential dùng được ở dev/staging/prod hay nhiều Tomcat instance?
- Nó có `manager-jmx`/`admin-script`, SSH hoặc CI privilege ngoài quyền deploy WAR không?
- Có deploy WAR chưa phê duyệt, đổi Context/Host, sửa Realm, Connector, Valve hoặc thêm tài khoản không?
- Có JMX MBean write/invoke, Host Manager `persist` hoặc thay file `conf` không?
- Có dấu hiệu truy xuất secret, dữ liệu người dùng, token hoặc lưu lượng ra ngoài không?
- Có file mới ở `webapps`, cron/service/task lạ, hoặc startup flag thay đổi không?
- Các node trong cluster có cùng artifact và policy không?

**Đừng chỉ điều tra nhật ký HTTP:** tài khoản JMX, RDP/SSH hoặc CI có thể thay đổi hệ thống mà không tạo request `/manager/text`.

## 12. Thu hồi credential và xoay secret đúng cách

Việc thay một mật khẩu duy nhất không đủ nếu kẻ tấn công đã có session, token, secret backup hoặc đã tạo một tài khoản thứ hai. Phải kiểm kê credential theo **nguồn phát hành và quyền truy cập**.

| Credential/nguồn | Hành động có kiểm soát | Điểm cần kiểm chứng |
|---|---|---|
| `tomcat-users.xml` qua UserDatabaseRealm/MemoryRealm | Xóa/quay vòng user/role theo cấu hình, áp thay đổi qua cơ chế được Realm hỗ trợ | Auth thật sự từ Realm này? Có cần reload/restart không? |
| LDAP/JNDIRealm/IdP | Disable tài khoản, đổi credential, thu hồi group/role, session và token | Cache và các node đã nhận thay đổi chưa? |
| CI service secret | Revoke secret cũ, cấp secret mới qua vault, cập nhật pipeline, scrub logs nếu cần | Pipeline cũ còn dùng secret không? Có nhánh dự phòng? |
| Manager BASIC credential | Đổi ở Realm, chặn đường truy cập, kết thúc các phiên browser liên quan | BASIC header/cached credential có bị gửi lại không? |
| JMX user/password | Revoke/rotate JMX credentials, cập nhật file access/password theo JVM agent | JMX connector có nạp lại thay đổi hoặc cần restart không? |
| OIDC/OAuth2 access token | Revoke/expire theo khả năng IdP, đổi signing key nếu **key** bị lộ, không mặc định khi chỉ một token rò rỉ | Token còn hiệu lực và phạm vi của nó? |
| SSH key/certificate | Xóa authorized key, revoke cert, thu hồi bastion/PAM sessions | Còn key khác cùng chủ sở hữu? |
| mTLS client certificate | Revoke hoặc thay certificate và cập nhật trust/revocation policy | Server có thực sự kiểm tra CRL/OCSP nếu yêu cầu? |
| Keystore/DB credential đã được admin đọc | Rotate downstream secrets theo mức độ khả năng bị truy cập | Audit secret store và tác động dịch vụ |

### Đừng giả định restart không cần hoặc luôn cần

Realm có khả năng reload khác nhau: `MemoryRealm` dùng dữ liệu tải lúc startup, còn UserDatabaseRealm hoặc LDAP có cách quản lý/tra cứu riêng. Tương tự, JMX password file, access file, TLS certificate và các cơ chế cache của IdP có vòng đời khác nhau.

Vì vậy, quy trình xoay secret phải có **bước xác minh hiệu lực** trên từng node, bao gồm:

1. Credential cũ không còn xác thực được (kiểm thử bằng phương pháp an toàn và được phê duyệt).
2. Credential mới chỉ có quyền cần thiết.
3. Các phiên/token cũ đã được thu hồi theo khả năng kỹ thuật, hoặc được cách ly trong thời gian còn hiệu lực.
4. Không có ứng dụng/job tiếp tục dùng secret cũ.
5. Secret mới không bị in trong CLI process list, shell history, proxy query, log hoặc ticket.

Không paste password vào `curl -u user:password` hoặc `ant -Dpassword=...` trong terminal được audit chung: command line có thể bị lưu vào history, process listing và log. Dùng secret injection từ vault hoặc phương thức an toàn của công cụ đã được tổ chức phê duyệt.

### Khóa tài khoản khác với khóa IP

Chặn một IP nghi vấn giúp giảm rủi ro tức thời nhưng kẻ tấn công có thể chuyển IP, dùng VPN bị chiếm hoặc gọi qua CI host. Phải revoke **credential/role** tại nguồn, khóa đường mạng không cần thiết và điều tra thiết bị/pipeline bị ảnh hưởng.

## 13. Kiểm tra persistence và thay đổi trái phép

Sau khi đã chặn quyền truy cập mới, cần tìm các cách kẻ tấn công có thể tiếp tục duy trì quyền:

- Tài khoản mới được cấp `manager-script`, `manager-jmx` hoặc `admin-script`.
- Thay đổi Realm, password/role source hoặc thêm Identity Provider integration.
- Context XML, Host config hoặc `server.xml` mới sau thao tác `persist`.
- Connector/JMX bind mới, port quản trị mở ra ngoài.
- WAR/JSP/JAR mới hoặc sửa đổi `WEB-INF/classes` và `WEB-INF/lib`.
- `META-INF/context.xml` trong WAR mới chứa thay đổi cấu hình ngoài ý muốn.
- JVM system properties/agent arguments mới, service unit/script startup bị sửa.
- CI job mới, biến secret/runner quyền cao hoặc deployment token phụ.
- Startup task/cron/scheduled task hoặc user OS mới trên host.

Không có một dấu hiệu nào đủ để chứng minh host sạch. Khi có khả năng triển khai mã trái phép hoặc thực thi lệnh trên host, **khôi phục từ image/artifact và cấu hình sạch đã xác minh** thường đáng tin cậy hơn việc chỉ xóa một file đáng ngờ.

### Xác minh artifact và cấu hình

Trên Linux, trong môi trường điều tra đã được cho phép:

~~~bash
# Kiểm tra hash một WAR đã được xác định hợp lệ để điều tra.
sha256sum /srv/tomcat/instance-a/webapps/shop.war

# Tìm hiểu quyền và thời gian sửa đổi của file cấu hình chính.
stat /srv/tomcat/instance-a/conf/server.xml

# Liệt kê Context artifacts (không chỉnh sửa).
find /srv/tomcat/instance-a/webapps -maxdepth 2 -type f \
    \( -name '*.war' -o -name '*.jsp' -o -name '*.jar' \) -print
~~~

Ví dụ PowerShell:

~~~powershell
Get-FileHash -LiteralPath 'C:\Tomcat\instance-a\webapps\shop.war' -Algorithm SHA256
Get-Item -LiteralPath 'C:\Tomcat\instance-a\conf\server.xml' |
    Select-Object FullName, Length, LastWriteTimeUtc
~~~

Đây là các lệnh **chỉ đọc**, cần chạy với quyền phù hợp và trên đúng path thực tế. File modification time có thể bị thay đổi; hash chỉ có ý nghĩa khi so sánh với **manifest/release record tin cậy**. Không lấy một bản WAR đang có trên host nghi bị chiếm làm nguồn chuẩn.

## 14. Khôi phục an toàn và đưa dịch vụ trở lại

Khôi phục cần loại bỏ foothold, trả lại mức bảo mật và tính sẵn sàng theo một thứ tự được kiểm soát.

1. **Xác lập nguồn sạch:** chọn image/JDK/Tomcat build, WAR, Context descriptor và `server.xml` từ repository được kiểm soát, có phiên bản/checksum/chữ ký theo quy định.
2. **Tách host nghi bị xâm nhập:** nếu cần forensic, giữ snapshot và chỉ đưa node sạch vào phục vụ, không “chữa” ngay trên host đó rồi coi là đáng tin cậy.
3. **Rotate identity/secret:** thay toàn bộ credential có khả năng bị đọc, bao gồm CI, Realm, JMX, TLS/SSH downstream nếu có bằng chứng liên quan.
4. **Khôi phục chính sách mạng:** Manager/Host Manager/JMX không public; allowlist và proxy trust header đúng.
5. **Khôi phục authorization:** role tối thiểu, tài khoản cá nhân tách khỏi tài khoản automation, account break-glass được kiểm soát.
6. **Triển khai artifact sạch:** thông qua pipeline và approver đã được xác nhận, đối chiếu SHA-256 và release ID.
7. **Kiểm tra hành vi:** service khởi động, WAR đúng, logs được đẩy đi, không còn user/Host/Connector lạ.
8. **Thử truy cập quản trị đúng và sai:** credential cũ không còn hiệu lực; credential mới có đúng role; truy cập ngoài allowlist bị chặn.
9. **Mở traffic theo từng node:** health check, JMX/GC/HTTP metrics, session, DB và audit log đều bình thường.
10. **Giám sát tăng cường:** theo dõi các chỉ báo đã xuất hiện trong incident và các nguồn log mới bất thường.

Rollback về một WAR cũ không đủ nếu attacker đã sửa `server.xml`, Realm/CI configuration hoặc Host Manager persisted config. Ngược lại, rollback cấu hình mà không kiểm tra database/secrets cũng không bảo đảm hệ thống sạch.

### Bảo toàn bằng chứng và hạn chế ảnh hưởng dữ liệu

Các audit events và heap/config snapshots có thể chứa thông tin định danh, secrets hoặc dữ liệu người dùng. Quản lý chain of custody, hashing, mã hóa, quyền truy cập, retention và xử lý pháp lý theo chính sách tổ chức. Không đẩy toàn bộ log/ticket công khai hoặc gửi password/heap dump qua kênh chat không được phê duyệt.

## 15. Hai tình huống thực hành ứng phó

### Tình huống A — Mật khẩu automation xuất hiện trong CI log

Một pipeline triển khai Tomcat vô tình in ra thông tin xác thực của `svc-release-prod`. Chưa có bằng chứng cho thấy tài khoản đã được dùng ngoài giờ nhưng log có thể đã được nhiều người hoặc hệ thống thu thập truy cập.

**Cách xử lý:**

1. Xác định phạm vi log artifact, quyền truy cập và khoảng thời gian secret đã hiển thị.
2. Thông báo nhóm vận hành và security, mở incident/change record.
3. Tạm dừng job đang sử dụng secret này và lập kế hoạch release bằng một credential thay thế có quyền tối thiểu.
4. Thu hồi credential cũ tại Realm/secret store thật sự dùng để xác thực Manager.
5. Cấp credential mới qua vault, giảm scope nếu trước đó dùng quyền quá rộng.
6. Kiểm tra proxy/IdP/Manager logs từ thời điểm secret có thể bị lộ đến khi thu hồi.
7. Đối chiếu mọi deploy/update/reload với pipeline runs và hash WAR đã phê duyệt.
8. Hạn chế bản sao log có secret, xử lý vòng đời và quyền đọc của bản đã lưu theo policy.
9. Kiểm thử job mới hoạt động và credential cũ không còn truy cập được.
10. Sửa pipeline để không in secret ra stdout, command line, build cache hoặc error message.

**Kết luận của tình huống:** Không thấy hoạt động lạ **chưa đủ chứng minh** không có truy cập trái phép, nhất là nếu log không đầy đủ. Tuy nhiên, không cần tự động xóa mọi ứng dụng chỉ vì một credential bị lộ nếu chưa có dấu hiệu triển khai mã trái phép; hãy quyết định phạm vi phục hồi dựa trên khả năng quyền và bằng chứng.

### Tình huống B — Có deploy ngoài lịch bằng manager-script

SIEM phát hiện một request tới `/manager/text/deploy` từ nguồn quản trị không quen thuộc; cùng lúc một WAR trên node có hash khác bản CI đã phát hành. Đây là dấu hiệu mạnh hơn trường hợp A vì **đã xuất hiện thay đổi artifact chưa được phê duyệt**.

**Cách xử lý:**

1. Đánh dấu incident mức ưu tiên cao và bảo vệ đường điều phối khẩn cấp.
2. Thu hồi tài khoản hoặc giới hạn truy cập Manager/JMX để không có deploy tiếp theo.
3. Đưa node nghi vấn khỏi load balancer; nếu có yêu cầu forensic, giữ snapshot/log trước khi thay hiện trường theo mức độ cho phép.
4. So sánh hash WAR với manifest sạch từ CI registry, không với file mẫu ngay trên host nghi bị chiếm.
5. Kiểm tra log từ proxy/Manager/Catalina, Host Manager, JMX gateway và OS.
6. Tìm thay đổi phụ như Context XML, `tomcat-users.xml`, `server.xml`, new account, startup flag hoặc token mới.
7. Xác định có khả năng thực thi code và đọc downstream secrets; nếu có, ưu tiên rebuild node từ nguồn sạch.
8. Rotate tất cả credential có thể đã được đọc trong phạm vi này.
9. Chỉ mở traffic sau khi node sạch, policy đúng, audit forwarding hoạt động và test authentication/authorization pass.
10. Tiếp tục giám sát IOC và tổng hợp timeline sau sự cố.

**Bài học:** Khi một credential có quyền deploy bị lạm dụng và WAR có thể chạy mã tùy ý, blast radius có thể vượt khỏi Context đơn lẻ. Không chỉ xóa WAR lạ và đổi một password rồi coi host đã an toàn.

## 16. Thực hành thiết kế audit trên môi trường cô lập

Không cần tạo tài khoản bị lộ thật hoặc thử truy cập trái phép production để học. Có thể dùng một Tomcat staging, proxy và pipeline giả lập hoặc dữ liệu log synthetic, trong đó mọi credential/hostname đều phục vụ lab.

### Bước 1: Lập danh sách quản trị

Liệt kê trên sơ đồ môi trường thử nghiệm:

~~~text
Admin / CI / VPN
   |
Reverse proxy + request ID
   |
Tomcat node
   +-- /manager/html        [manager-gui]
   +-- /manager/text/*      [manager-script]
   +-- /manager/jmxproxy/*  [manager-jmx]
   +-- /host-manager/*      [admin-gui/admin-script]
   |
JMX/RMI (nếu lab bật riêng)
   |
WAR, Context, Host, configuration
~~~

Đánh dấu luồng nào có thể chạy từ Internet, luồng nào chỉ loopback/VPN và luồng nào không cần được bật. Một sơ đồ không thể hiện JMX remote hoặc CI secret store là thiếu bề mặt quản trị.

### Bước 2: Đặt chính sách audit ở proxy/Host

Chọn policy:

- Không ghi query nguyên vẹn, Authorization, Cookie và request body.
- Ghi timestamp, actor từ auth source tin cậy, source peer, request ID, method, URL path, status và node.
- CI bổ sung release ID, artifact hash, approver và result.
- Tomcat log bổ sung lỗi deploy và trạng thái Context nếu có.
- Gửi log ra collector tách quyền.

Kiểm tra việc collector nhận sự kiện khi Manager bị chặn bằng allowlist; nếu request không vào Tomcat, chỉ proxy/firewall log có thể nhìn thấy.

### Bước 3: Sinh sự kiện synthetic để kiểm tra correlation

Dùng ba bản ghi không chứa credential:

~~~json
[
  {
    "timestamp_utc": "2026-11-28T06:10:15Z",
    "source": "ci",
    "actor": "svc-release-prod",
    "event": "deploy_requested",
    "request_id": "req-lab-001",
    "target": "/shop",
    "artifact_sha256": "<known-lab-hash>"
  },
  {
    "timestamp_utc": "2026-11-28T06:10:16Z",
    "source": "tomcat-access",
    "user": "svc-release-prod",
    "method": "PUT",
    "path": "/manager/text/deploy",
    "status": 200,
    "request_id": "req-lab-001"
  },
  {
    "timestamp_utc": "2026-11-28T06:10:25Z",
    "source": "release-verifier",
    "event": "deployment_verified",
    "request_id": "req-lab-001",
    "target": "/shop",
    "result": "healthy"
  }
]
~~~

Đây là **dữ liệu tổng hợp phục vụ thiết kế**, không phải log Tomcat nguyên bản. `tomcat-access` trong ví dụ giả định Realm của Tomcat nhận ra user; nếu xác thực nằm ở proxy, trường `user` trong log Tomcat có thể rỗng. Hãy định nghĩa correlation theo request ID và danh tính đáng tin, không chỉ dựa vào chuỗi username tự khai.

### Bước 4: Tạo tình huống giả lập ngoài release window

Thêm một synthetic event `deploy_requested` nhưng không có `approval_ref`, đến từ nguồn không thuộc allowlist. SIEM nên tạo cảnh báo để người trực ca:

1. Tìm audit event CI/IdP có liên quan.
2. Xem trace request trên proxy và Tomcat.
3. Tìm `deployment_verified` có khớp hash/target hay không.
4. Quyết định mức độ nghi ngờ và kiểm tra với change manager.
5. Nếu không giải thích được, đề xuất containment đúng principal và kênh.

Không gửi lệnh deploy/undeploy tới production chỉ để tạo event. Nếu cần test end-to-end thật, sử dụng một Context staging vô hại, artifact đã kiểm thử, tài khoản lab và cửa sổ đã phê duyệt.

### Bước 5: Tập dượt thu hồi quyền

Trong lab, dùng một tài khoản test với đúng `manager-status` hoặc `manager-script` rồi:

- Kiểm chứng quyền hiện tại bằng một thao tác **chỉ đọc** được phép, chẳng hạn lấy thông tin status phù hợp.
- Thu hồi tài khoản ở Realm có hiệu lực.
- Áp dụng reload/restart nếu loại Realm cần và xác minh cấu hình mới đã được nạp.
- Kiểm tra tài khoản cũ không còn truy cập được.
- Kiểm tra tài khoản vận hành khác vẫn làm việc theo role tối thiểu.
- Đảm bảo cả login thất bại và thay đổi quyền được ghi ở những hệ thống có khả năng quan sát.

Không sử dụng account production, không dùng lệnh thay WAR thật và không hiển thị mật khẩu trong shell history hay log lab.

## 17. Những lỗi thiết kế và sai lầm vận hành thường gặp

| Triệu chứng hoặc lựa chọn | Vì sao rủi ro | Cách cải thiện |
|---|---|---|
| Cùng một tài khoản có tất cả `manager-*` | Blast radius lớn, tăng rủi ro CSRF với script/JMX | Tách UI, script, status, JMX |
| Một secret dùng chung mọi môi trường | Lộ ở dev có thể vào prod | Secret riêng từng môi trường/role |
| Chỉ dùng AccessLogValve làm audit | Thiếu target/version/approval và MBean state | Bổ sung CI, IdP, proxy, OS/config diff |
| Log nguyên `Authorization` hoặc `%q` | Bí mật có thể phát tán rộng hơn | Field allowlist và redact trước khi lưu |
| Chỉ kiểm tra HTTP 200 | Manager text command có thể trả body FAIL; không thấy state | Kiểm tra response và hậu điều kiện |
| Mọi lệnh chạy bằng `tomcat-admin` | Không quy trách nhiệm theo con người | Personal identity và CI initiator/approver |
| JMX bind ra Internet vì “có mật khẩu” | Quyền rộng, JRE audit/lockout có hạn chế | Private network, TLS, auth, firewall |
| Đổi mật khẩu nhưng giữ session/token | Quyền cũ có thể tiếp tục sống | Thu hồi session/token theo nguồn |
| Xóa WAR lạ ngay khi phát hiện | Có thể mất chứng cứ mà vẫn còn foothold | Snapshot/log rồi rebuild sạch khi cần |
| Chặn một IP rồi tuyên bố an toàn | Credential có thể dùng từ nguồn khác | Revoke principal, kiểm soát network/CI |
| Mọi admin dùng browser cho `manager-script` | Interface không có cùng CSRF protection HTML | Dùng automation riêng, account riêng |
| Chỉ giám sát `/manager/*` | Bỏ sót Host Manager, JMX và SSH/config change | Inventory đầy đủ các kênh |
| Thay file `tomcat-users.xml` nhưng không có hiệu lực | Realm thực tế ở LDAP hoặc chưa reload | Xác nhận Realm, kiểm thử revocation |
| Rollback WAR mà không kiểm tra Realm/Host | Persistence qua user/config/CI còn tồn tại | Rebuild từ baseline và rotate secrets |
| Access log trống đúng lúc sự cố | Collector/rotation bị ngắt hoặc attacker xóa | Health audit feed, remote storage |

### LockOutRealm không giải quyết mọi credential leak

Tomcat cung cấp `LockOutRealm` để tạm khóa account khi xác thực thất bại liên tiếp. Trong cấu hình mặc định được tài liệu mô tả, `failureCount` là 5 và `lockOutTime` là 300 giây. Các giá trị này chỉ có ý nghĩa nếu instance thật sự sử dụng `LockOutRealm` và policy của tổ chức tương ứng.

Lockout giúp giảm một số brute-force attempts, nhưng:

- Không ngăn kẻ tấn công đã có credential hợp lệ đăng nhập thành công.
- Có thể bị lạm dụng để khóa account hợp lệ (denial of service).
- Không thay MFA, network isolation hoặc revoke secret.
- Không bảo đảm JMX remote có cơ chế lockout tương tự.

Khi phân tích 401/403, phải biết đang dùng Realm nào và có `LockOutRealm` hay không. Không giả định mọi instance Tomcat đều tự khóa tài khoản sau 5 lần sai.

## 18. Checklist production

### Trước khi có sự cố

- [ ] Kiểm kê Manager, Host Manager, JMX, CI, SSH/RDP, IdP/Realm và orchestration.
- [ ] Loại bỏ ứng dụng/cổng quản trị không dùng; hạn chế bằng VPN/private network và firewall.
- [ ] Không dùng account chung cho người và máy; dùng role nhỏ nhất có thể.
- [ ] Không gộp `manager-gui` với `manager-script`/`manager-jmx` nếu không có cơ chế kiểm soát riêng.
- [ ] `admin-script` và JMX readwrite chỉ cấp cho nhóm/tác vụ cần thiết.
- [ ] HTTPS, proxy trust headers và Source IP allowlist được cấu hình/kiểm thử.
- [ ] Đã thiết kế audit event có actor, action, target, request ID, node, result, release hash và approval.
- [ ] Log không lưu password, session cookie, token, private key hoặc query không được lọc.
- [ ] Log từ IdP/proxy/Tomcat/CI/JMX gateway/OS được chuyển về kho độc lập.
- [ ] Thời gian được đồng bộ, có retention/integrity và phát hiện log source bị mất.
- [ ] Có rule phát hiện deploy/role/Host/JMX bất thường và artifact drift.
- [ ] Mỗi WAR/config release có manifest/checksum được lưu ngoài Tomcat host.
- [ ] Có account break-glass được bảo vệ bằng MFA/PAM và audit sử dụng.
- [ ] Đã biết Realm nào có hiệu lực và cách thu hồi credential trên từng node.
- [ ] Đã tập dượt incident response và xác nhận có kênh liên lạc thay thế.

### Khi nghi ngờ tài khoản bị lộ

- [ ] Ghi nhận incident ID, nguồn, thời gian, danh tính và môi trường.
- [ ] Triệu tập owner security/platform, thống nhất người điều phối.
- [ ] Thu hồi credential/role tại nguồn danh tính thực tế, không chỉ chặn IP.
- [ ] Giới hạn Manager/Host Manager/JMX, tạm dừng pipeline dùng secret nghi vấn.
- [ ] Thu hồi session/token/certificate liên quan theo khả năng hệ thống.
- [ ] Bảo toàn log, audit, config snapshot, WAR hash và chain of custody.
- [ ] Kiểm tra mọi kênh có thể bypass Manager và các thay đổi persistence.
- [ ] Xoay downstream secrets có khả năng bị đọc.
- [ ] Xác nhận credential cũ hết hiệu lực trên mọi node, service account mới không quá quyền.
- [ ] Rebuild/redeploy từ artifact sạch khi có khả năng code/config bị can thiệp.
- [ ] Kiểm thử health, quyền, audit và alert trước khi mở lại traffic.
- [ ] Theo dõi IOC, đánh giá tác động dữ liệu và lập báo cáo hậu kiểm.

## Kết luận

Kiểm toán quản trị Tomcat không dừng lại ở việc bật access log. Cần biết **ai được xác thực tại đâu**, **lệnh quản trị đi qua kênh nào**, **artifact/Context/Host/MBean nào bị tác động**, **kết quả thực tế** và **có phê duyệt hay không**. Manager, Host Manager, JMX, CI/CD, proxy và quyền hệ điều hành đều là thành phần của cùng một bề mặt quản trị. Đặc biệt, Manager script/JMX proxy cần quyền và cách sử dụng khác Manager HTML; JMX remote phải được xem là kênh rất nhạy cảm.

Khi tài khoản bị nghi lộ, một phản ứng tốt vừa **ngăn lạm dụng tiếp tục**, vừa **giữ chứng cứ**, rồi thu hồi credential/session, xác định blast radius, kiểm tra persistence và khôi phục từ nguồn đáng tin cậy. Đổi một mật khẩu, xóa một WAR hoặc chặn một IP đơn lẻ không bảo đảm sự cố đã chấm dứt. Hệ thống bền vững cần least privilege, audit tập trung, kiểm chứng hash release, diễn tập runbook và xác nhận hậu điều kiện trước khi đưa dịch vụ trở lại.

## Tài liệu tham khảo

- [Apache Tomcat 11 — Manager App How-To](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html)
- [Apache Tomcat 11 — Host Manager App: Text Interface](https://tomcat.apache.org/tomcat-11.0-doc/host-manager-howto.html)
- [Apache Tomcat 11 — Host Manager App: HTML Interface](https://tomcat.apache.org/tomcat-11.0-doc/html-host-manager-howto.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat 11 — Realm Configuration How-To](https://tomcat.apache.org/tomcat-11.0-doc/realm-howto.html)
- [Apache Tomcat 11 — Realm Component: LockOutRealm](https://tomcat.apache.org/tomcat-11.0-doc/config/realm.html)
- [Apache Tomcat 11 — Valve Component: AccessLogValve, RemoteCIDRValve và RemoteIpValve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)
- [Apache Tomcat 11 — Monitoring and Managing Tomcat: JMX](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Apache Tomcat 11 — Logging](https://tomcat.apache.org/tomcat-11.0-doc/logging.html)
- [Apache Tomcat 11 — Host Container](https://tomcat.apache.org/tomcat-11.0-doc/config/host.html)
