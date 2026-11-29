# Quản lý quyền truy cập trong pipeline CI/CD

Một pipeline CI/CD triển khai ứng dụng web Java lên Apache Tomcat cần có khả năng đưa artifact mới lên máy chủ, kiểm tra trạng thái ứng dụng và đôi khi rollback. Để làm được điều đó, pipeline có thể sử dụng **Tomcat Manager Text API**, một tài khoản triển khai qua SSH hoặc một deployment agent nội bộ. Những cơ chế này đều là **quyền quản trị nhạy cảm**: một actor có thể deploy WAR không được kiểm soát có thể chạy code Java bên trong tiến trình Tomcat, với quyền của tài khoản hệ điều hành chạy Tomcat.

Quản lý quyền truy cập trong pipeline không đơn giản là lưu username/password vào biến CI. Cần kiểm soát **ai được kích hoạt job**, **code nào được phép chạy trước khi secret được cấp**, **artifact nào được phê duyệt**, **tài khoản quản trị có thể làm gì**, **đường mạng nào được mở**, và **cách audit, thu hồi, rollback** khi có sự cố.

Bài học thuộc chương **Quản trị từ xa** của module vận hành Apache Tomcat. Nội dung tập trung vào CI/CD cho ứng dụng WAR: phân loại quyền Tomcat Manager và Host Manager, mô hình least privilege, cách hạn chế mạng và bảo vệ secret, thiết kế quy trình phát hành, ví dụ gọi Manager Text API, kiểm tra kết quả, quản trị thay đổi và thực hành kiểm thử.

> **Nguyên tắc chính:** Quyền deploy lên Tomcat là quyền có khả năng thực thi mã. Chỉ cấp cho pipeline phát hành đã được tin cậy, trong thời gian/phạm vi thật sự cần; tách biệt với job chạy code từ pull request không tin cậy. Không đặt Manager API trên Internet công khai chỉ vì pipeline cần deploy từ xa.

## 1. Bề mặt quản trị Tomcat trong một pipeline

Có nhiều cách điều khiển Tomcat từ xa, nhưng quyền và rủi ro khác nhau.

| Cơ chế | Công việc thường dùng | Quyền có thể phát sinh | Lưu ý |
|---|---|---|---|
| **Manager Text API** | Deploy/redeploy WAR, start/stop/reload Context, xem trạng thái | Có thể chạy WAR tùy ý trong JVM Tomcat | Cần `manager-script`; quyền rất nhạy cảm |
| Manager HTML | Thao tác qua trình duyệt | Deploy và điều khiển ứng dụng | `manager-gui`, dành cho người dùng tương tác |
| Manager JMX Proxy | Truy cập MBean qua HTTP | Can thiệp sâu vào server, có tính chất gần root-like trong Tomcat | `manager-jmx`; không cấp cho deploy job thông thường |
| Host Manager | Tạo/xóa/start/stop virtual host | Tác động phạm vi Host | `admin-script`/`admin-gui`; không cần cho deploy WAR thông thường |
| JMX/RMI từ xa | Monitoring hoặc thao tác MBean | Có thể rất rộng tùy MBean | Tách monitoring và admin; bảo vệ TLS/auth/network |
| SSH/SFTP hoặc deploy agent | Copy artifact, kích hoạt rollout | Phụ thuộc lệnh và file permission của account | Dùng account/forced command/agent giới hạn |
| Filesystem `webapps` | Đặt WAR để Host auto-deploy | Ảnh hưởng Context trên Host | Chỉ cho deploy automation có quyền ghi đúng nơi cần |

**AJP không phải giao diện quản trị CI/CD**. AJP phục vụ tích hợp reverse proxy/Servlet container; không mở AJP ra ngoài chỉ vì muốn deploy tự động.

### 1.1. Mô hình quyền truy cập

~~~mermaid
flowchart TD
    A["Developer / Pull request"] --> B["CI: lint, test, build"]
    B --> C["Artifact bất biến + digest"]
    C --> D["Artifact repository tin cậy"]
    D --> E{"Protected release + approval?"}
    E -->|Không| F["Không cấp credential production"]
    E -->|Có| G["Trusted deploy job"]
    G --> H["Secret broker / CI secret store"]
    G --> I["Mạng quản trị riêng"]
    H --> I
    I --> J["Tomcat Manager API hoặc deploy agent"]
    J --> K["Tomcat Context"]
    K --> L["Readiness / smoke test / quan sát"]
    L --> M["Promote tiếp hoặc rollback"]
~~~

Điểm quan trọng là build có thể xử lý code từ nhiều nguồn, nhưng **job giữ quyền deploy production** phải nằm sau ranh giới tin cậy độc lập, không thực thi script tùy ý từ pull request không được phê duyệt.

## 2. Vì sao quyền deploy WAR là quyền đặc biệt cao?

WAR chứa Servlet, Filter, Listener, thư viện và code khởi tạo. Khi một WAR được triển khai, Tomcat có thể load class và chạy logic khởi tạo từ artifact đó.

Nếu attacker lấy được credential có quyền deploy WAR, họ có thể tìm cách:

- Triển khai một ứng dụng chứa code không được phê duyệt.
- Đọc file mà user chạy Tomcat có quyền đọc, bao gồm cấu hình hoặc secret của các Context khác nếu quyền OS không được tách.
- Gọi dịch vụ nội bộ qua network permission của server.
- Sửa, dừng hoặc thay thế web application khác trên cùng Host nếu interface cho phép.
- Can thiệp vào log, request/response hoặc session ở phạm vi quyền thực thi đang có.

Đó là lý do role `manager-script` không phải một quyền “ghi đúng một file WAR” theo mặc định. Nếu cần chỉ cho pipeline A deploy `/orders` nhưng không được thay `/billing`, phải dùng biện pháp kiểm soát ngoài RBAC mặc định của Manager, ví dụ deployment broker kiểm tra allowlist, tách Host/instance, hoặc một agent chỉ nhận artifact được phê duyệt cho đúng ứng dụng.

### 2.1. Mức ảnh hưởng phụ thuộc tài khoản OS và kiến trúc

Nếu Tomcat chạy bằng root hoặc có quyền đọc secret của nhiều hệ thống, credential deploy bị lộ có thể gây thiệt hại lớn hơn. Cần kết hợp:

- Tomcat chạy bằng service account quyền tối thiểu.
- Không để service account sửa `$CATALINA_HOME`, cấu hình bảo mật hoặc secret store.
- Tách ứng dụng có mức độ tin cậy khác nhau sang instance/container riêng.
- Giới hạn egress network, mount secret và quyền truy cập filesystem.
- Không để một pipeline service account dùng chung mọi môi trường.

## 3. Các role của Tomcat Manager và Host Manager

Tomcat Manager 10.1 phân biệt các role sau:

| Role | Cho phép | Có nên cấp cho CI deploy? |
|---|---|---|
| `manager-status` | Xem trang trạng thái máy chủ | Chỉ cho tác vụ trạng thái thật sự cần; thường monitoring dùng đường riêng |
| `manager-gui` | Giao diện HTML tương tác | **Không**, dành cho operator dùng browser |
| `manager-script` | Giao diện text dành cho script, gồm các lệnh quản lý ứng dụng | **Có**, nếu chọn Manager Text API; phải hạn chế mạng/secret nghiêm ngặt |
| `manager-jmx` | JMX proxy và server status | **Không** cho WAR deploy; quyền đặc biệt rộng |

Host Manager dùng role khác:

- `admin-gui`: quản trị virtual host qua HTML.
- `admin-script`: quản trị virtual host qua text API.

Pipeline chỉ deploy WAR lên một Host đã tồn tại **không cần** `admin-script` hoặc `admin-gui`. Một account có đủ mọi `manager-*` và `admin-*` role là cấu hình quá rộng.

### 3.1. Không ghép role GUI và script/JMX cho cùng account

Tomcat Manager HTML có cơ chế bảo vệ CSRF, nhưng Text API và JMX proxy không có cùng cách bảo vệ. Tài liệu Tomcat khuyến nghị **không kết hợp `manager-gui` với `manager-script` hoặc `manager-jmx` trên cùng account**.

Dùng danh tính riêng:

- `ops-ui-prod`: operator dùng GUI qua mạng quản trị.
- `ci-deploy-prod`: tài khoản máy dành riêng cho Text API.
- Monitoring: phương án read-only thích hợp, không lấy credential deploy để gọi `/manager/text/list` định kỳ nếu có cơ chế monitoring ít quyền hơn.

### 3.2. Tách “xem trạng thái” và “thay đổi trạng thái”

Đọc health endpoint của ứng dụng không yêu cầu role `manager-script`. Nếu hệ thống chỉ cần xác minh `/health/ready` trả kết quả đúng, cấp credential quản trị Tomcat là không cần thiết.

Mỗi API trong pipeline nên được đối chiếu với permission thực tế, thay vì dùng một tài khoản quản trị cho mọi bước.

## 4. Ma trận danh tính và quyền theo môi trường

Một mô hình phân tách tối thiểu:

| Chủ thể | Được làm | Không được làm |
|---|---|---|
| Developer trên feature branch | Commit code, chạy test và đọc log không nhạy cảm | Deploy production, đọc production secret |
| CI build job | Build, test, scan, tạo artifact và manifest | Đăng nhập Manager production |
| Release coordinator | Phê duyệt release theo chính sách | Tự lấy secret khỏi secret manager nếu không có vai trò vận hành |
| CI staging deploy identity | Deploy vào staging, chạy smoke test | Deploy production, sửa host config |
| CI production deploy identity | Chỉ thực hiện workflow rollout đã duyệt | Deploy ứng dụng ngoài scope policy, dùng GUI/JMX hoặc sửa Host |
| Tomcat service account | Chạy application, đọc resource được cấp | Quản trị OS hoặc đọc secret không liên quan |
| Emergency operator | Thực hiện break-glass có audit | Dùng quyền khẩn cấp cho công việc hằng ngày |
| Monitoring agent | Đọc metric/trạng thái cần thiết | Undeploy, restart, sửa Context |

**Đây là mục tiêu quyền thực tế**, không phải tất cả đều được Tomcat Manager role mặc định hỗ trợ. Manager `manager-script` có quyền rộng trong Host; muốn hạn chế chỉ một Context thì cần kiến trúc bổ sung và kiểm tra độc lập.

### 4.1. Không chia sẻ credential giữa môi trường

Không dùng cùng username/password hoặc token để deploy dev, staging và production. Nếu staging bị xâm nhập, credential staging không được mở quyền production.

Tách cả:

- CI environment và secret namespace.
- Runner/network segment.
- Artifact promotion policy.
- Tomcat account/Realm hoặc deployment agent identity.
- Audit log và approval history.

## 5. Ranh giới tin cậy: Pull request khác release

Một rủi ro CI/CD điển hình: job kiểm thử pull request được cấp quyền đọc secret production. Attacker không cần có quyền sửa workflow chính nếu họ khiến job chạy code/dependency/script không tin cậy trước khi secret được cấp.

### 5.1. Build job không nên có deployment secret

Trên nhánh không tin cậy:

- Có thể compile, chạy unit test, static analysis và scan.
- Chỉ dùng secret test với quyền tối thiểu hoặc không secret.
- Không mount key/token production.
- Không gắn network route tới Manager production.
- Không cho job tự sửa cấu hình CI bảo mật của nhánh protected.
- Với contributor từ fork, áp dụng chính sách cô lập thích hợp của hệ thống CI.

Không coi việc dùng biến “masked” là đủ: script độc hại vẫn có thể truyền secret ra endpoint khác hoặc biến đổi đầu ra để qua bộ che log.

### 5.2. Release job chỉ chạy nội dung đã được tin cậy

Một job deploy production nên:

1. Chạy từ ref/tag/commit được bảo vệ và thỏa điều kiện release.
2. Được phê duyệt theo chính sách môi trường.
3. Dùng workflow định nghĩa ở nguồn có quyền kiểm soát, không chạy shell script do artifact không tin cậy mang theo.
4. Tải artifact từ kho được phép, xác thực version/digest/signature.
5. Chỉ sau bước validation mới lấy secret triển khai.
6. Chỉ truy cập đúng endpoint quản trị đã allowlist.
7. Ghi audit và thu hồi credential ngay khi job kết thúc nếu dùng lease ngắn hạn.

Tránh mô hình build lại WAR ngay trong privileged deploy job từ source đang thay đổi. Nên **promote đúng artifact bất biến đã được test**.

## 6. Quản lý credential cho pipeline

Có ba nhóm credential chính:

- **Credential đối với CI platform:** quyền đọc repository, artifact, environment và trigger job.
- **Credential đối với Tomcat/deployment endpoint:** username/password cho Manager Text API, mTLS client cert hoặc identity của deploy agent.
- **Credential nằm trong runtime application:** password JDBC, key ký token, secret OAuth; không nên được pipeline công khai hoặc thay đổi tùy tiện khi deploy WAR.

Các nhóm này phải được bảo vệ và cấp quyền khác nhau.

### 6.1. Secret storage

Ưu tiên secret manager hoặc secret store có quản lý truy cập:

- Secret được mã hóa ở nơi lưu.
- Chỉ job/environment được phê duyệt mới đọc được.
- Có audit ai/điều kiện nào đã lấy secret.
- Secret không in ra console, log, test report, artifact hoặc debug trace.
- Runner không giữ secret sau khi job kết thúc.
- Có cơ chế rotation và revoke khi cần.
- Nếu khả dụng, dùng identity federation/OIDC của CI để lấy credential thời hạn ngắn từ broker, tránh lưu một khóa cloud cố định lâu dài.

Tomcat Manager Text API thường xác thực bằng username/password thông qua Realm. Việc CI có thể dùng OIDC để lấy secret từ vault **không có nghĩa Tomcat Manager mặc định hiểu OIDC**. Khi vẫn dùng Basic authentication, cần quản lý password tại broker hoặc xây cổng quản trị trung gian được bảo vệ.

### 6.2. Credential ngắn hạn và giới hạn thời gian

Với Manager built-in, password Realm có thể tồn tại lâu dài; cần giảm rủi ro bằng rotation, mạng riêng, account riêng theo environment, hạn chế thời gian mở kết nối, approval và log cảnh báo.

Nếu dùng deployment broker nhận identity ngắn hạn, broker có thể giữ/đọc secret phía sau rồi chỉ cho phép hành động deploy theo policy. Broker phải thực sự kiểm tra:

- Job identity và environment.
- Artifact digest đã được ký/phê duyệt.
- Context path được cấp quyền.
- Lệnh được phép.
- Thời hạn và số lần sử dụng.
- Kết quả/response của Tomcat.

Không coi broker là an toàn chỉ vì đổi tên API; broker có thể trở thành điểm tập trung quyền lớn nếu không có authorization, audit và bảo vệ riêng.

### 6.3. Tránh credential trong process arguments

Không khuyến nghị:

~~~bash
# KHÔNG ÁP DỤNG trong CI: password có thể lộ trong process list/log.
curl -u "deploy-user:REAL_PASSWORD" \
  "https://tomcat-mgmt.example.internal/manager/text/list"
~~~

Nhiều runner sẽ hiển thị command trong debug trace; password có thể bị đưa vào process command line hoặc shell history. Thay bằng secret file được CI cấp với quyền truy cập chặt, hoặc secret broker/credential helper hỗ trợ truyền credential an toàn.

## 7. Cấu hình account chuyên dụng cho Manager Text API

Nếu Tomcat sử dụng UserDatabaseRealm với `tomcat-users.xml`, có thể tạo một user chỉ có role `manager-script`.

**Fragment minh họa trong file user database, không phải credential thật:**

~~~xml
<role rolename="manager-script"/>
<user username="ci-deploy-staging"
      password="VERIFIER_GENERATED_FOR_THE_CONFIGURED_REALM"
      roles="manager-script"/>
~~~

Các điểm cần xác minh:

1. Username riêng cho automation, không dùng account cá nhân.
2. Chỉ có `manager-script`; không ghép `manager-gui`, `manager-jmx` hay `admin-script`.
3. Nếu muốn lưu verifier PBKDF2/bcrypt, Realm phải có `CredentialHandler` tương ứng và format password khớp. **Chỉ đặt một chuỗi hash vào password field không tự bật hash verification.**
4. File user database và backup chỉ đọc bởi tài khoản phù hợp.
5. Không commit file chứa credential thật vào Git hoặc lưu trong WAR.
6. Tài khoản deploy production khác hoàn toàn staging.

Trong các tổ chức lớn, Realm có thể được quản lý qua LDAP/JDBC/IdP hoặc credential management system. Áp dụng chính sách tương đương; không nhất thiết sử dụng `tomcat-users.xml`.

### 7.1. Một user-manager role không hạn chế theo app

Role `manager-script` cho phép dùng API text của Manager trên Host. Tài khoản này không có quyền “chỉ deploy `/orders`” được định nghĩa sẵn bởi Manager.

Nếu nhiều nhóm chia sẻ một Host:

- Tách Host/instance cho nhóm ứng dụng nhạy cảm.
- Dùng deployment gateway/agent áp dụng allowlist chính xác cho Context, artifact và hành động.
- Tách quyền filesystem và secret của từng ứng dụng.
- Tránh dùng chung Runner và Manager credential giữa nhiều đội nếu không có phân quyền hạ tầng bổ sung.

## 8. Hạn chế mạng cho Tomcat Manager

Một mật khẩu mạnh vẫn không đủ nếu Manager API mở ra Internet.

Các biện pháp nên xếp lớp:

1. Không định tuyến `/manager` và `/host-manager` qua reverse proxy public.
2. Chỉ cho phép từ VPN, mạng quản trị hoặc runner egress được cấp quyền.
3. Dùng firewall/security group/network policy ở tầng hạ tầng.
4. Áp dụng Valve giới hạn địa chỉ tại Context Manager.
5. Dùng HTTPS và kiểm tra chứng chỉ; có thể thêm mTLS ở ingress nội bộ nếu kiến trúc hỗ trợ.
6. Bật authentication/authorization phù hợp tại Manager.
7. Theo dõi truy cập từ địa chỉ ngoài allowlist.

### 8.1. RemoteCIDRValve trên Tomcat 10.1

Tomcat hỗ trợ `RemoteCIDRValve` kiểm tra địa chỉ IP với CIDR. Ví dụ **fragment** của Manager Context descriptor:

~~~xml
<Context>
    <Valve className="org.apache.catalina.valves.RemoteCIDRValve"
           allow="10.24.8.0/24,127.0.0.1,::1"
           usePeerAddress="true" />
</Context>
~~~

Các địa chỉ là ví dụ, phải thay bằng subnet runner/gateway tin cậy. `usePeerAddress=true` so sánh TCP peer thực tế, hữu ích khi không muốn quyết định allowlist dựa vào `X-Forwarded-For` do header có thể bị giả nếu hạ tầng cấu hình sai.

**Nếu Tomcat nằm sau reverse proxy**, peer mà Tomcat nhìn thấy có thể chính là proxy, không phải runner. Khi đó:

- Firewall/ingress ở phía proxy phải lọc runner hoặc identity.
- Chỉ tin forwarded headers từ proxy được kiểm soát.
- Kiểm tra `RemoteIpValve` nếu có và thứ tự Valve phù hợp.
- Không mở whitelist toàn bộ proxy rồi coi đó là hạn chế quyền người dùng cuối.
- Kiểm thử cả IPv4, IPv6 và đường vào trực tiếp đến Connector.

### 8.2. Vì sao chọn RemoteCIDRValve?

`RemoteAddrValve` hỗ trợ regex nhưng trong tài liệu Tomcat 10.1 hiện hành được đánh dấu deprecated và dự kiến loại bỏ trong Tomcat 12. `RemoteCIDRValve` phù hợp hơn cho danh sách subnet/IP.

CIDR allowlist không thay thế credential: một runner bị xâm nhập vẫn có thể kết nối từ IP được phép.

### 8.3. Connector riêng cho quản trị

Nếu muốn chỉ mở Manager trên interface nội bộ, cần quy hoạch Host/Connector/routing thực tế. `Connector address="127.0.0.1"` chỉ có ý nghĩa khi một listener nội bộ riêng đáp ứng yêu cầu. **Không thêm tham số bind loopback lên Connector phục vụ cả ứng dụng public rồi kỳ vọng không ảnh hưởng lưu lượng khách hàng.**

## 9. Dùng HTTPS, mTLS và xác minh chứng chỉ

Manager Text API thường được gọi từ CI bằng HTTPS và Basic authentication. Basic authentication **không mã hóa password**, mà mã hóa Base64; TLS là lớp bảo vệ cần thiết trong truyền tải.

Checklist:

- Chỉ dùng URL `https://` tới endpoint quản trị khi truyền qua mạng.
- Kiểm tra chứng chỉ CA, hostname và hạn dùng.
- Không dùng `curl -k`/`--insecure` để bỏ qua xác minh TLS trong production.
- Đảm bảo proxy–Tomcat hoặc gateway–Tomcat có kênh truyền được kiểm soát.
- Giới hạn certificate/key của client nếu dùng mTLS.
- Rotation certificate không làm job treo hoặc âm thầm chuyển sang HTTP.
- Không log header Authorization.

Nếu Manager chỉ tiếp cận qua tunnel nội bộ được bảo vệ bằng SSH, đó là một thiết kế riêng phải được đánh giá end-to-end. Không coi mọi kết nối HTTP nội bộ đều an toàn mặc định.

## 10. Artifact trust: chỉ triển khai đúng WAR được phê duyệt

Nếu pipeline xác thực đúng tài khoản Manager nhưng upload nhầm hoặc upload WAR đã bị sửa, quyền truy cập vẫn bị lợi dụng.

Một release record nên chứa:

| Thành phần | Mục đích |
|---|---|
| Tên ứng dụng và Context path | Ngăn deploy nhầm ứng dụng |
| Version/release ID | Xác định thay đổi |
| Git commit/ref | Truy xuất source |
| Build ID và toolchain | Truy xuất cách tạo artifact |
| SHA-256 digest | Kiểm tra tính toàn vẹn file |
| SBOM và scan report | Theo dõi dependency/security |
| Chữ ký/attestation nếu có | Xác minh nguồn gốc build |
| Approval và người duyệt | Gắn trách nhiệm thay đổi |
| Target environment/cluster | Tránh dùng credential sai nơi |
| Artifact rollback | Khôi phục phiên bản trước |

### 10.1. Promote thay vì rebuild

Một luồng đáng tin cậy:

~~~mermaid
flowchart LR
    A["Commit được bảo vệ"] --> B["Build/test/scan"]
    B --> C["WAR + SHA-256 + provenance"]
    C --> D["Artifact repository"]
    D --> E["Deploy staging"]
    E --> F["Smoke/acceptance tests"]
    F --> G["Production approval"]
    G --> H["Promote chính WAR đã test"]
    H --> I["Production Manager/Agent"]
~~~

Đừng rebuild một WAR khác từ cùng branch ngay trong job production và giả định nội dung giống nhau. Hash, dependency và build environment có thể đã thay đổi.

### 10.2. Xác thực nguồn artifact

- Tải từ repository có phân quyền và checksum.
- Không cho artifact của pull request không được tin cậy tự được promote.
- Pin dependency và plugin build quan trọng theo chính sách.
- Không chạy script tùy ý được nhúng vào artifact trong privileged deploy job.
- Nếu có ký số, xác minh signature và identity của signer, không chỉ kiểm tra file có chữ ký.
- Reject artifact không có release record hoặc digest không khớp.

## 11. Ví dụ gọi Manager Text API có kiểm soát

Tomcat Manager Text API hỗ trợ deploy WAR bằng HTTP PUT. Endpoint minh họa:

~~~text
PUT https://tomcat-mgmt.example.internal/manager/text/deploy?path=/orders&update=true

Request body: dữ liệu WAR nhị phân được phê duyệt
Authentication: account có role manager-script
~~~

Đây là lệnh có khả năng thay thế Context hiện hữu; `update=true` có thể undeploy bản đang chạy trước khi deploy bản mới. Vì vậy cần maintenance/rolling deployment và rollback plan, không chạy tùy tiện trên node duy nhất đang phục vụ traffic.

### 11.1. Cấp credential qua file được quản lý

Với `curl`, `--netrc-file` có thể đọc username/password từ file do secret store/CI runner cấp tại runtime.

Ví dụ nội dung **chỉ là format minh họa, không chứa secret thật**:

~~~text
machine tomcat-mgmt.example.internal
login ci-deploy-prod
password REPLACE_WITH_SECRET_AT_RUNTIME
~~~

Không commit file `.netrc` vào repository, không in nó ra log, và không gói trong WAR. Runner cần cấp file tạm với permission tối thiểu (trên Linux thường 0600), dọn khi hoàn tất, tránh copy sang cache/artifact và bảo vệ đường truyền từ secret manager.

### 11.2. Ví dụ Bash cho deploy job tin cậy

Ví dụ chạy trên Linux runner cô lập, chỉ sau approval và chỉ cho artifact đã có digest kiểm chứng:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

# Biến được cấp từ release record / secret store của CI.
: "$WAR_FILE"
: "$TOMCAT_MANAGER_NETRC"
: "$EXPECTED_SHA256"

# WAR_FILE là artifact đã tải từ repository tin cậy.
actual_sha256="$(sha256sum "$WAR_FILE" | awk '{print $1}')"

if [ "$actual_sha256" != "$EXPECTED_SHA256" ]; then
    echo "Artifact digest mismatch; deployment blocked" >&2
    exit 1
fi

# Không bật set -x; không đưa password vào -u hoặc CLI argument.
response="$(curl \
    --silent --show-error --fail-with-body \
    --netrc-file "$TOMCAT_MANAGER_NETRC" \
    --upload-file "$WAR_FILE" \
    'https://tomcat-mgmt.example.internal/manager/text/deploy?path=/orders&update=true')" || {
    echo "Manager request failed; inspect protected logs" >&2
    exit 1
}

# Manager Text API trả response bắt đầu OK - hoặc FAIL -.
case "$response" in
    "OK - "*)
        echo "Manager accepted WAR deployment"
        ;;
    *)
        echo "Manager did not confirm deployment success" >&2
        exit 1
        ;;
esac

# Bắt buộc có health/readiness và smoke test sau bước này.
~~~

Giải thích:

- `--upload-file` khiến curl dùng HTTP PUT, đúng loại request của remote WAR deploy.
- `--fail-with-body` yêu cầu curl tương đối mới; kiểm tra version của runner. Có thể dùng `--fail` nếu môi trường cũ, nhưng phải xử lý HTTP status và response body theo policy.
- `--netrc-file` tránh đặt password trực tiếp trong URL, shell history hoặc tham số `-u`.
- `sha256sum` đối chiếu artifact với release digest bất biến.
- `set -euo pipefail` giúp giảm lỗi shell thông thường, không thay security review.
- Không log response Manager thô nếu response có đường dẫn/tên ứng dụng nhạy cảm.
- Script **không chạy `undeploy` riêng** trước deploy; quyết định update/rollback phải thuộc rollout policy.

**Quan trọng:** Manager trả “OK” nghĩa là lệnh quản trị đã được chấp nhận và xử lý theo API, **không chứng minh tất cả chức năng nghiệp vụ hoạt động**. Cần smoke test, readiness, metric và kiểm tra log.

### 11.3. Không tự retry deploy một cách mù quáng

Nếu request timeout sau khi server đã nhận và triển khai WAR, client có thể không biết trạng thái cuối. Retry `update=true` ngay có thể gây thêm downtime hoặc undeploy/redeploy lần nữa.

Quy trình nên:

1. Xác định kết quả request nếu có.
2. Kiểm tra Context/release ID thực tế.
3. Đối chiếu checksum/version trên node.
4. Chỉ retry theo quy tắc idempotency/điều phối đã được thiết kế.
5. Có người chịu trách nhiệm khi trạng thái không rõ ràng.

## 12. Tách build job, verify job và deploy job

Không nên gộp mọi bước vào một job có production credential từ đầu đến cuối.

### 12.1. Mẫu phân tầng

| Job | Đầu vào | Secret được dùng | Quyền |
|---|---|---|---|
| Build | Trusted/PR source | Không hoặc chỉ secret test | Read source, write build artifact |
| Unit/integration test | Code và môi trường kiểm thử | Secret test | Không truy cập production |
| Scan & attest | Artifact bất biến | Identity để ký/ghi nhận theo policy | Không deploy |
| Staging deploy | Artifact được chấp nhận | Staging deploy credential | Chỉ staging |
| Production approval | Release record | Không cần Manager secret | Quyền phê duyệt, audit |
| Production deploy | WAR đã ký/verify, target env | Production deploy credential | Quản trị target được duyệt |
| Post-deploy verify | Release ID, health endpoint | Read-only nếu cần | Không sửa ứng dụng |
| Rollback | Artifact trước đã được xác minh | Scoped deployment credential | Đúng target theo runbook |

### 12.2. Mẫu pseudo pipeline

~~~yaml
# SƠ ĐỒ LOGIC - không phải YAML có thể chạy trực tiếp
jobs:
  build-and-test:
    source: approved-ref
    production-secrets: none
    output: immutable-war-and-sbom

  scan-and-sign:
    needs: build-and-test
    output: sha256-and-provenance

  deploy-staging:
    needs: scan-and-sign
    identity: staging-deployer
    network: private-staging
    checks: smoke-and-readiness

  approval:
    needs: deploy-staging
    policy: protected-environment-and-reviewers

  deploy-production:
    needs: approval
    identity: production-deployer
    input: same-approved-war
    network: private-management
    output: release-audit-record
~~~

Mỗi nền tảng CI có syntax và permission model khác nhau. Khi chuyển pseudo pipeline thành GitHub Actions, GitLab CI, Jenkins hoặc nền tảng khác, phải dùng security controls thực sự của nền tảng thay vì chỉ đặt tên job là “approval”.

## 13. Kiểm soát ai có quyền sửa pipeline

Người sửa được workflow deploy có thể tìm cách đổi target, in secret, bỏ scan hoặc tải artifact khác. Do đó, **quyền sửa CI configuration** cũng là một phần của quyền truy cập production.

Các biện pháp:

- Branch protection và code review cho workflow/pipeline config.
- Tách reviewer của thay đổi deployment/security policy.
- Hạn chế quyền của CI plugin, runner controller và webhook trigger.
- Pin third-party action/plugin theo policy; không tự động chạy mọi bản cập nhật không kiểm soát.
- Kiểm soát biến môi trường, runner tags, secret group và protected environments.
- Ghi log thay đổi cấu hình pipeline, role và secret policy.
- Khi cần, áp dụng separation of duties: người tạo thay đổi không tự phê duyệt production rollout.

### 13.1. Workflow injection

Một giá trị như commit message, branch name hoặc pull request title là input không tin cậy. Nếu ghép trực tiếp vào shell command của privileged job, có thể thành command injection.

Tránh:

~~~text
Shell script trong privileged job:
execute("deploy --message=" + untrusted_commit_title)
~~~

Thay bằng API truyền argument có cấu trúc, escaping đúng chuẩn và allowlist nếu giá trị được dùng để chọn target. Không đưa data từ PR vào lệnh shell chạy với Manager secret.

## 14. Runner security và network identity

### 14.1. Runner ephemeral

Ưu tiên runner cô lập, ngắn hạn cho job nhạy cảm:

- Tạo môi trường sạch từ image đã kiểm tra.
- Không chia sẻ workspace/cache giữa untrusted test và production deploy.
- Không lưu secret trong disk layer hoặc cache sau job.
- Giới hạn quyền host/docker socket của runner.
- Không gắn production network cho mọi job build.
- Ghi log runner identity, release ID và thời gian truy cập.
- Dùng OS account không có quyền root/Administrator nếu không bắt buộc.

Self-hosted runner bị xâm nhập có thể lấy credential khi job sau được chạy, ngay cả khi secret masking trên CI hoạt động hoàn hảo.

### 14.2. Egress allowlist

Deploy job nên chỉ cần:

- Artifact repository.
- Secret broker.
- Tomcat management endpoint/agent.
- Health/check endpoints.
- Audit/monitoring service theo chính sách.

Không mở egress đến Internet tùy ý nếu kiến trúc cho phép thu hẹp. Egress control giúp giảm khả năng gửi secret ra bên ngoài khi có code độc hại.

## 15. Tách biệt deploy, cấu hình server và quản lý virtual host

Một pipeline phát hành ứng dụng thông thường **không cần** sửa:

- `server.xml`, Connector, TLS keystore.
- `conf/tomcat-users.xml`.
- Realm/credential handler và security Valve.
- Virtual host hoặc đường mạng.
- Java runtime flags và truststore của server.
- Host Manager application.

Những thay đổi này thuộc **infrastructure/configuration pipeline** có approval, quyền và cơ chế rollback riêng.

### 15.1. Không cấp Host Manager cho job deploy WAR

`admin-script` có thể quản lý virtual host qua Host Manager Text API. Đây là quyền lớn hơn nhu cầu deploy một Context. Chỉ dùng khi workflow thực sự có chức năng quản lý Host và được phê duyệt riêng.

### 15.2. Đường triển khai có phạm vi một ứng dụng

Nếu yêu cầu compliance buộc job chỉ deploy `/orders`:

- Dùng một Host/instance chỉ chứa `orders` hoặc phạm vi tin cậy tương ứng.
- Hoặc một deployment broker đọc release policy, xác thực WAR digest, validate Context path và chỉ gọi Manager lệnh được phép.
- Hoặc deployment agent có forced command/allowlist và filesystem write permission vào đúng đích.
- Kiểm thử bằng cách cố gọi lệnh `/manager/text/undeploy?path=/other-app` bằng **cơ chế test có kiểm soát hoặc policy unit test**, không dùng production để thử phá app khác.

Nếu dùng Manager trực tiếp với `manager-script`, **không tuyên bố account đã bị giới hạn theo Context path** khi thực tế chưa có enforcement.

## 16. Deployment bằng SSH hoặc deploy agent: khi nào phù hợp?

Một số tổ chức không muốn bật Manager application. Khi đó có thể dùng:

- SSH/SFTP đến một staging directory riêng rồi kích hoạt deploy helper được hạn chế.
- Deployment agent chạy trong private network nhận signed artifact.
- IaC/orchestrator (container image rollout) nếu Tomcat được đóng gói trong container.

### 16.1. SSH key không phải quyền “an toàn mặc định”

Nếu CI có SSH key cho account có quyền root hoặc shell tùy ý, ảnh hưởng khi bị lộ có thể còn rộng hơn Manager.

Biện pháp:

- Dedicated `deploy` account.
- Không đăng nhập trực tiếp root.
- Forced command hoặc deploy helper kiểm tra artifact/target.
- Chroot/container/sandbox khi phù hợp.
- Chỉ write staging location và thao tác nguyên tử vào đúng appBase.
- SSH host key verification, không bỏ kiểm tra danh tính host.
- Key rotation/revocation, access log và network restriction.
- Không dùng chung SSH key giữa dev/staging/production.

### 16.2. Không copy một phần WAR vào appBase đang autoDeploy

Nếu `autoDeploy` theo dõi `webapps`, việc copy WAR trực tiếp khi upload chưa hoàn tất có thể gây deploy bản chưa đủ dữ liệu.

Dùng giao thức promote an toàn:

1. Upload vào staging directory không bị Host theo dõi.
2. Kiểm tra checksum, chữ ký và quyền file.
3. Chuyển vào nơi deploy bằng thao tác được thiết kế để tránh trạng thái WAR nửa chừng, khi filesystem cho phép atomic rename.
4. Xác minh Context start, health check và log.
5. Nếu rollback, khôi phục đúng artifact trước đã xác minh.

Không chỉnh sửa trực tiếp thư mục exploded deployment khi WAR là source of truth của release.

## 17. Bảo vệ lệnh quản trị có khả năng phá hoại

Các thao tác quản trị như `undeploy`, `stop` hoặc thay đổi virtual host cần đặc biệt thận trọng. Một pipeline bị cấu hình sai có thể khiến ứng dụng ngừng phục vụ dù không có attacker.

### 17.1. Bảng hành động

| Hành động | Rủi ro | Biện pháp |
|---|---|---|
| List/status | Lộ thông tin nội bộ | Read-only identity và mạng riêng |
| Deploy WAR mới | Chạy mã mới, sai version | Artifact approval, digest và smoke test |
| Deploy `update=true` | Thay bản đang chạy, có thể downtime | Rolling strategy và rollback |
| Reload Context | Gián đoạn session/in-flight request | Chỉ dùng đúng trường hợp, cân nhắc drain |
| Stop Context | Ngừng nhận request | Approval/runbook, tránh tự động ngoài scope |
| Undeploy | Gỡ Context và WAR tùy cách deploy | Quy trình rollback và backup artifact |
| Host Manager add/remove | Tác động virtual host | Quyền riêng, không cấp cho deploy job |
| JMX arbitrary management | Có thể thao tác server sâu | Không cấp `manager-jmx` nếu không bắt buộc |

### 17.2. Đừng phụ thuộc duy nhất vào tên môi trường

Một string `PRODUCTION` trong CI không chứng minh target URL là cluster production đúng. Kiểm tra hostname, certificate, inventory, project/cluster identifier và allowlist. Mọi lệnh deploy phải ghi target rõ trong release record.

## 18. Kiểm tra trước và sau deploy

### 18.1. Pre-deployment gate

Một rollout nên bị chặn nếu:

- Artifact SHA-256 hoặc signature không khớp.
- Branch/tag không được bảo vệ.
- Thiếu approval hợp lệ.
- Runner không thuộc nhóm trusted.
- Target environment/Context path ngoài allowlist.
- Secret chưa được cấp từ nguồn tin cậy.
- Chứng chỉ TLS hoặc xác thực Manager lỗi.
- Staging test hoặc vulnerability policy chưa đạt.
- Không có bản rollback đã biết hoạt động.
- Đang có incident/maintenance freeze theo policy.

### 18.2. Post-deployment gate

Sau Manager phản hồi thành công:

1. Kiểm tra Context có tồn tại và ở trạng thái mong đợi.
2. Gọi health/readiness endpoint thực tế của ứng dụng.
3. Chạy smoke test nghiệp vụ với dữ liệu test.
4. Kiểm tra application/Catalina log và metric 4xx/5xx, latency.
5. Xác minh version/release ID ứng dụng đang chạy.
6. Theo dõi session behavior, connection pool và các dependency.
7. Chỉ đưa node vào nhận traffic sau khi pass gate.
8. Nếu fail: dừng rollout và kích hoạt rollback theo runbook.

**Tomcat đang chạy không đồng nghĩa ứng dụng đã sẵn sàng**. Một WAR có thể deploy thành công nhưng API nghiệp vụ lỗi do JNDI, database hoặc migration.

## 19. Kiểm toán và giám sát truy cập CI/CD

Một audit record cho deployment nên gồm:

~~~text
timestamp_utc: 2026-11-28T14:00:00Z
pipeline_run_id: release-2048
identity: ci-deploy-prod
environment: production
application: orders
context_path: /orders
artifact_version: 2.4.0
artifact_sha256: <digest-redacted-for-example>
approval_id: change-1234
target_node: tomcat-prod-01
command_category: deploy
result: success
health_check: passed
~~~

Đây là dữ liệu minh họa. Không ghi password, `Authorization`, cookie `JSESSIONID`, private key hoặc secret vào record.

### 19.1. Cần giám sát gì?

- Đăng nhập Manager thành công/thất bại từ IP lạ.
- Role/account mới được cấp trong Realm.
- Job deploy chạy ngoài thời gian hoặc không có approval.
- `manager-script` credential được dùng từ runner không mong đợi.
- Lệnh `undeploy`, `stop`, Host Manager/JMX bất thường.
- Deploy artifact không có signature hoặc digest đã phê duyệt.
- Nhiều deployment liên tiếp không đúng release plan.
- Thay đổi `webapps` hoặc `conf` ngoài CI.
- Bất thường trong TLS, firewall, RemoteCIDRValve hoặc forwarded headers.
- CI runner bị đổi image, plugin, permission hoặc self-hosted runner registration.

### 19.2. Phối hợp các nguồn log

Log Manager, access log, pipeline audit, secret manager audit, artifact repository và OS log có thể nằm ở nhiều hệ thống. Dùng correlation ID/release ID để đối chiếu.

Cấu hình retention và quyền đọc phù hợp; log được tập trung không được chứa raw credential. Masking của CI không bảo vệ các log ở Tomcat hoặc reverse proxy nếu họ tự ghi header nhạy cảm.

## 20. Rotation, thu hồi và break-glass

### 20.1. Credential rotation

Với password Manager:

1. Tạo credential mới trong nguồn identity/Realm được quản lý.
2. Cập nhật secret store của CI theo phiên bản.
3. Kiểm tra kết nối và job staging/controlled production.
4. Thu hồi credential cũ.
5. Xác minh credential cũ không còn hoạt động.
6. Kiểm tra không có job khác phụ thuộc account cũ.
7. Ghi audit.

Với mTLS cert, SSH key hoặc token broker, áp dụng nguyên tắc tương đương nhưng dùng cơ chế rotation riêng.

### 20.2. Khi nghi ngờ lộ secret deploy

Không chỉ “xóa dòng log”:

1. Tạm ngừng privileged deploy job.
2. Thu hồi hoặc disable credential.
3. Hạn chế network route đến Manager.
4. Kiểm tra access logs, pipeline runs, release artifact và thay đổi Context.
5. Xác minh có WAR không được phép hoặc thay đổi filesystem/config hay không.
6. Rotate các secret runtime có nguy cơ bị đọc bởi code được deploy trái phép.
7. Redeploy từ artifact đáng tin cậy trên môi trường sạch nếu cần.
8. Khôi phục đường phát hành với credential mới và approval.
9. Lưu bằng chứng, timeline và bổ sung regression control.

### 20.3. Break-glass

Break-glass account phục vụ sự cố phải tách khỏi tài khoản CI hằng ngày, có owner, MFA hoặc vault approval nếu hỗ trợ, thời hạn sử dụng ngắn, ghi log và review sau mỗi lần dùng.

Không đưa credential break-glass vào environment variables của mọi job build.

## 21. Tình huống thực tế: pipeline bị lợi dụng

Giả sử CI lưu secret `TOMCAT_MANAGER_PASSWORD` ở cấp repository và mọi pull request đều có thể truy cập. Một contributor sửa test script để in credential dạng biến đổi hoặc gọi HTTP đến một endpoint ngoài. Khi pipeline chạy, credential bị lộ; attacker dùng role `manager-script` deploy WAR lạ.

Đường tấn công:

~~~mermaid
flowchart TD
    A["Pull request chưa tin cậy"] --> B["Job có secret production"]
    B --> C["Code tùy ý đọc secret"]
    C --> D["Credential manager-script bị lộ"]
    D --> E["Kết nối Manager qua mạng"]
    E --> F["Deploy WAR độc hại"]
    F --> G["Code chạy với quyền Tomcat service account"]
~~~

Biện pháp ngắt chuỗi:

| Điểm | Cách chặn |
|---|---|
| PR → CI | Không cấp production secret cho job PR |
| CI → deploy secret | Chỉ cấp cho protected release job sau approval |
| Credential → Manager | Private network, RemoteCIDRValve, TLS, separate account |
| Manager → arbitrary WAR | Deployment broker/agent kiểm tra Context và signed artifact; hoặc cô lập instance |
| WAR → OS | Tomcat service account ít quyền, secret và filesystem tách biệt |
| Hoạt động → detection | Audit, cảnh báo artifact/command bất thường |

Nếu Manager vẫn cho phép tài khoản deploy tự do upload WAR, các kiểm soát ở CI là rất quan trọng nhưng không tự tạo quyền giới hạn theo Context ở Tomcat.

## 22. Bài lab: mô phỏng pipeline deploy WAR an toàn

Mục tiêu là xây một workflow thử nghiệm từ build đến deploy trên Tomcat 10.1, kiểm tra phân quyền và xác minh artifact. **Chỉ thực hiện trên lab/staging do bạn quản lý.**

### Bước 1. Chuẩn bị

- Một Tomcat 10.1, JDK được hỗ trợ.
- Webapp `orders-demo.war` chỉ chứa chức năng test.
- Manager Text API được cài và chỉ cho phép truy cập từ lab runner.
- Tài khoản `ci-deploy-lab` chỉ có role `manager-script`.
- HTTPS endpoint/tunnel quản trị an toàn và runner thử nghiệm.
- Secret file runtime dùng cho curl `--netrc-file`.
- Một account khác chỉ có `manager-status` để kiểm tra quyền âm tính.

### Bước 2. Tạo identity

Cấu hình `tomcat-users.xml`/Realm theo contract môi trường. Bảo đảm password được lưu đúng dạng verifier nếu dùng `CredentialHandler`. Không dùng password thật trong repository.

### Bước 3. Kiểm tra network allowlist

Đặt `RemoteCIDRValve` cho Manager Context chỉ cho runner lab và loopback. Thử từ một máy không trong allowlist để xác minh bị từ chối. Đảm bảo test không vô tình chặn operator khỏi đường quản trị hợp lệ.

### Bước 4. Build và xác thực artifact

Sinh SHA-256 của `orders-demo.war`, lưu trong release manifest thử nghiệm, đối chiếu với file runner tải về. Nếu đổi một byte trong WAR, deploy job phải fail trước khi gọi Manager.

### Bước 5. Chạy deploy theo role

Gọi API `PUT /manager/text/deploy?path=/orders-demo&update=true` bằng account `manager-script` trên lab.

Kiểm tra:

- Response của Manager bắt đầu bằng `OK -` khi thành công.
- Context xuất hiện, readiness endpoint hoạt động.
- Artifact version chính xác.
- Secret không xuất hiện trong console, log hoặc CI artifact.

### Bước 6. Thử âm tính

Trong môi trường lab:

- Account `manager-status` không được deploy WAR.
- Request từ IP ngoài allowlist bị chặn.
- Artifact checksum sai bị từ chối trước khi gửi.
- Job không có approval không lấy được deployment credential.
- Job build chạy PR giả lập không nhìn thấy secret production.
- Chứng chỉ TLS không hợp lệ khiến client fail thay vì dùng `--insecure`.
- Credential bị thu hồi không còn dùng được.

Không kiểm thử `undeploy` ứng dụng khác trong production. Với broker có per-context policy, có thể kiểm tra authorization bằng test giả lập hoặc lab có app giả.

### Bước 7. Thử rollback

Deploy bản thử nghiệm mới, mô phỏng smoke test thất bại rồi dùng artifact cũ có digest đã lưu để khôi phục theo runbook. Xác nhận rollback không tự phục hồi database migration hoặc session state nếu đã thay đổi; các phần đó cần kế hoạch riêng.

### Bước 8. Lập bảng kết quả

| Bài kiểm tra | Kỳ vọng | Kết quả ghi nhận |
|---|---|---|
| Protected release approval | Chặn job chưa được duyệt | PASS/FAIL |
| Artifact digest | File bị sửa bị reject | PASS/FAIL |
| Secret isolation | Build/PR job không lấy được secret | PASS/FAIL |
| `manager-script` account | Deploy đúng WAR trong lab | PASS/FAIL |
| `manager-status` account | Không deploy được | PASS/FAIL |
| RemoteCIDRValve | Chặn nguồn không tin cậy | PASS/FAIL |
| TLS verification | Không chấp nhận cert sai | PASS/FAIL |
| Manager response | Kiểm tra `OK -`/`FAIL -` | PASS/FAIL |
| Health/readiness | Xác minh sau deploy | PASS/FAIL |
| Rollback | Khôi phục đúng WAR cũ | PASS/FAIL |
| Audit | Có identity, release, target, kết quả | PASS/FAIL |

## 23. Checklist production

### Danh tính và quyền

- [ ] Build job không có quyền deploy production.
- [ ] Production deploy chạy từ protected release và qua approval.
- [ ] Không dùng chung credential giữa dev, staging và production.
- [ ] Tài khoản CI chỉ có role `manager-script` nếu sử dụng Text API.
- [ ] Không ghép `manager-gui` với `manager-script`/`manager-jmx` trên cùng account.
- [ ] Không cấp `admin-script`/`admin-gui` nếu không quản lý virtual host.
- [ ] Không tuyên bố per-Context least privilege khi Manager role chưa hỗ trợ; có biện pháp bù nếu cần.
- [ ] Người sửa workflow và người duyệt rollout được kiểm soát riêng.

### Secret, runner và mạng

- [ ] Secret nằm trong vault/CI secret store, không trong Git/WAR/log.
- [ ] Không truyền password trong command line hoặc URL.
- [ ] Runner privileged được cô lập và dọn secret sau job.
- [ ] Manager chỉ tiếp cận qua mạng quản trị; không public.
- [ ] RemoteCIDRValve/firewall có allowlist đúng với runner/proxy thực tế.
- [ ] HTTPS và xác minh certificate luôn bật; không dùng `curl -k`.
- [ ] Có rotation, revoke và runbook credential compromise.
- [ ] OS account chạy Tomcat có quyền tối thiểu.

### Release và kiểm tra

- [ ] Artifact bất biến có digest và nguồn gốc.
- [ ] Chính artifact đã test được promote đến production.
- [ ] Context path và target Host được kiểm tra bằng policy.
- [ ] Manager response được parse, không chỉ nhìn HTTP 200.
- [ ] Có readiness/smoke test và quan sát sau deploy.
- [ ] Có kế hoạch rolling deployment và rollback.
- [ ] Lệnh stop/undeploy/JMX/Host Manager không nằm trong deploy job nếu không cần.
- [ ] Có audit identity, artifact, approval, target, thời gian và kết quả.
- [ ] Không log credential hoặc session trong pipeline/Tomcat/proxy.

## 24. Kết quả cần đạt sau bài học

Sau bài này, người học cần có thể:

1. Giải thích vì sao quyền deploy WAR tương đương một quyền thực thi mã trong Tomcat.
2. Phân biệt `manager-status`, `manager-gui`, `manager-script`, `manager-jmx` và các role Host Manager.
3. Thiết kế quyền theo môi trường và tách build/test khỏi privileged release.
4. Quản lý CI secret bằng broker hoặc secret store, tránh credential trong command line.
5. Giới hạn Manager bằng private network, HTTPS và `RemoteCIDRValve`.
6. Xác định giới hạn RBAC mặc định của Manager và các phương án per-Context enforcement.
7. Xây quy trình deploy WAR có digest, approval, artifact promotion và smoke test.
8. Đọc response Manager Text API và tránh retry không idempotent.
9. Thiết lập audit, rotation, break-glass và response khi credential bị lộ.
10. Kiểm thử âm tính cho quyền, mạng, artifact và rollback trước khi triển khai thật.

Một pipeline quản trị Tomcat an toàn là pipeline có **định danh rõ ràng, quyền tối thiểu theo phạm vi thực tế, artifact được xác minh, secret được cấp đúng thời điểm, mạng quản trị bị cô lập và mọi thay đổi có thể audit/rollback**. Việc job deploy thành công chưa đủ; cần chứng minh rằng job không thể bị kích hoạt hoặc sử dụng sai ngoài chính sách.

## Tài liệu tham khảo

- [Apache Tomcat 10.1 — Manager App How-To](https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html): các role `manager-*`, Manager Text API và remote WAR deployment.
- [Apache Tomcat 10.1 — Host Manager How-To](https://tomcat.apache.org/tomcat-10.1-doc/host-manager-howto.html): các role `admin-*` và quản trị virtual host.
- [Apache Tomcat 10.1 — Valve Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html): `RemoteCIDRValve`, `RemoteAddrValve` và `RemoteIpValve`.
- [Apache Tomcat 10.1 — Security Considerations](https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html): hardening runtime, ứng dụng quản trị và quyền truy cập.
- [Apache Tomcat 10.1 — Host Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/host.html): `appBase`, `autoDeploy` và chiến lược deploy.
- [OWASP CI/CD Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/CI_CD_Security_Cheat_Sheet.html): least privilege, pipeline trust, secrets và runner security.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): lưu, cấp phát, rotation và thu hồi secret.
- [NIST Secure Software Development Framework (SSDF)](https://csrc.nist.gov/Projects/ssdf): nguồn gốc artifact, kiểm soát build/release và quản trị phát hành.

