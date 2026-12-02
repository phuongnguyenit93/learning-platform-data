# Database admin console

## Mục tiêu bài học

Sau bài này, bạn có thể nhận diện các giao diện và đường truy cập dùng để quản trị database; phân biệt control plane với data plane; đánh giá rủi ro từ console công khai, tài khoản đặc quyền, query editor, export, backup và thao tác thay đổi schema; đồng thời thiết kế quyền truy cập theo nhiệm vụ, phân đoạn mạng, xác thực mạnh và phiên quản trị có kiểm soát. Bạn cũng sẽ biết cách bảo vệ console do cloud provider quản lý, ghi audit, theo dõi hành vi bất thường, quản lý break-glass và kiểm thử trong phạm vi được phê duyệt.

## 1. Database admin console là gì?

**Database admin console** là giao diện hoặc công cụ cho phép người vận hành, DBA, developer hoặc automation quan sát và quản trị hệ quản trị cơ sở dữ liệu. Console có thể là ứng dụng web, giao diện cloud provider, desktop client, CLI, plugin IDE hoặc API quản trị.

Các chức năng thường có:

- Xem database, schema, table, index, view và metadata.
- Chạy truy vấn SQL hoặc command quản trị.
- Tạo, sửa, xóa database object và user/role.
- Cấu hình replication, backup, restore và maintenance.
- Theo dõi connection, query, lock, transaction và hiệu năng.
- Export/import dữ liệu hoặc tải snapshot.
- Thay đổi parameter, network access, encryption và audit settings.
- Quản lý cluster, failover, read replica và nâng cấp phiên bản.

Ví dụ có thể gồm web console của dịch vụ database, công cụ như pgAdmin hoặc Adminer, database IDE/client, shell quản trị, giao diện của cloud provider và API điều khiển cluster. Một công cụ không được gọi là “console” vẫn thuộc bề mặt quản trị nếu nó có thể thực hiện thao tác đặc quyền.

Database admin console là bề mặt tấn công có tác động cao vì nó thường kết hợp quyền truy cập dữ liệu, thay đổi cấu trúc, quản lý danh tính và điều khiển vận hành. Nếu console bị lộ hoặc tài khoản quản trị bị chiếm, attacker có thể đọc/xuất dữ liệu, sửa hoặc xóa dữ liệu, tạo principal mới, thay đổi audit, tắt backup hoặc làm gián đoạn dịch vụ.

## 2. Control plane và data plane

Khi kiểm kê database console, cần phân biệt hai lớp:

- **Data plane:** nơi client và ứng dụng gửi truy vấn, đọc/ghi dữ liệu qua database protocol.
- **Control plane:** nơi quản trị viên tạo cluster, thay đổi cấu hình, quản lý network, backup, identity, version và lifecycle của database service.

Một dịch vụ managed database có thể cung cấp control plane qua cloud console/API và data plane qua endpoint database. Hai lớp có thể dùng danh tính, mạng, audit và quyền khác nhau.

```mermaid
flowchart TD
    O[Operator / DBA] --> ID[SSO, MFA, privileged identity]
    ID --> CP[Cloud or database control plane]
    CP --> CFG[Cluster, network, backup, identity settings]
    D[Application / analyst] --> DP[Database data plane endpoint]
    DP --> DB[(Database engine)]
    CFG --> DB
    CP --> AUDIT[Control-plane audit]
    DP --> QUERY[Query and database audit]
    QUERY --> SIEM[Central monitoring]
    AUDIT --> SIEM
```

Không nên coi việc database endpoint không public là đủ để bảo vệ database. Cloud control plane có thể vẫn cho phép thay đổi firewall, tạo snapshot hoặc cấp credential; ngược lại, một user có quyền SQL rộng không nhất thiết có quyền thay đổi cấu hình cloud. Cần đánh giá cả hai đường.

### 2.1. Bề mặt quản trị thường bị bỏ sót

- Console web cài trong mạng nội bộ nhưng có thể truy cập qua VPN hoặc identity proxy.
- Desktop client kết nối trực tiếp từ laptop DBA.
- CLI và automation dùng credential lưu trong pipeline hoặc workstation.
- API của cloud provider hoặc database service.
- Bastion, jump host, session manager và port-forward.
- Monitoring, query analyzer hoặc backup console có quyền đọc metadata/dữ liệu.
- Công cụ migration, schema deployment và data export.
- Plugin hoặc extension có thể thực thi query hay truy cập credential.

Một công cụ chỉ được dùng “thỉnh thoảng” vẫn cần được kiểm kê. Công cụ cũ có thể còn credential, listener hoặc quyền truy cập mà không có owner.

## 3. Lập bản đồ database admin console surface

Inventory cần bao gồm console, người dùng, đường mạng, quyền và database mà console có thể điều khiển.

| Trường | Nội dung cần ghi nhận |
|---|---|
| Console ID | Định danh ổn định của giao diện/công cụ |
| Console type | Web, cloud control plane, desktop client, CLI, API hoặc IDE plugin |
| Database/service | Engine, cluster, instance, account và môi trường |
| Endpoint | URL quản trị, hostname, IP, port hoặc API endpoint |
| Exposure | Public, private, VPN, bastion, identity proxy hoặc local-only |
| Identity provider | SSO, IAM, database auth, client certificate hoặc local account |
| Privilege model | Read-only, operator, DBA, security admin, superuser hoặc automation role |
| Network path | Source device, VPN, bastion, proxy, subnet và firewall |
| Data access | Schema/table, tenant, classification và export permission |
| Secret/key access | Credential, KMS key, backup key hoặc secret reference |
| Audit source | Console audit, cloud audit, database audit và session recording |
| Owner | Team vận hành và business/data owner |
| Lifecycle | Version, patch, support status, last review và decommission plan |

Nguồn khám phá có thể gồm cloud resource inventory, CMDB, DNS, firewall rule, VPN/bastion inventory, endpoint management, SSO application catalog, database connection log, pipeline configuration và repository. Đối chiếu danh sách console với các tài khoản và endpoint database thực tế để phát hiện công cụ không còn owner.

## 4. Exposure và network access

Database admin console không nên được công khai rộng nếu không có yêu cầu nghiệp vụ đã đánh giá. Một giao diện quản trị public có thể trở thành mục tiêu dò quét, brute force, credential stuffing và khai thác lỗ hổng của web application hoặc dependency.

Các mô hình truy cập thường gặp:

- **Private-only:** console chỉ có thể truy cập từ mạng quản trị hoặc endpoint private.
- **VPN:** quản trị viên cần kết nối vào mạng được xác thực trước khi truy cập.
- **Bastion/jump host:** console hoặc database chỉ nhận kết nối từ một điểm trung gian được kiểm soát.
- **Zero-trust access proxy:** truy cập theo danh tính, thiết bị, posture và policy.
- **Public endpoint có kiểm soát:** chỉ dùng khi thật sự cần, với identity mạnh, allowlist, WAF/proxy và giám sát phù hợp.

Kiểm tra cả IPv4 và IPv6, DNS record, public IP, load balancer, firewall, security group, network ACL và route. Tên miền có chữ `internal` hoặc việc console nằm trong VPC không tự chứng minh rằng nó không thể truy cập từ Internet hoặc từ mạng đối tác.

### 4.1. Phân đoạn mạng

Đặt console trong management subnet hoặc mạng quản trị riêng. Chỉ cho phép nguồn quản trị đã xác định truy cập cổng cần thiết. Tách đường đến console khỏi đường ứng dụng thông thường và hạn chế khả năng console kết nối sang các database không thuộc nhiệm vụ.

Database endpoint nên giới hạn nguồn theo application subnet, bastion hoặc workload identity phù hợp. Tránh mở port database cho toàn bộ VPC chỉ vì DBA cần truy cập; tạo đường quản trị riêng, có audit và thời hạn.

### 4.2. Bastion và session manager

Bastion giúp tập trung điểm truy cập nhưng trở thành tài sản đặc quyền cần bảo vệ. Cần harden host, cập nhật hệ điều hành, MFA, quyền tối thiểu, session logging và giới hạn outbound. Không lưu private key hoặc database password lâu dài trên jump host.

Session manager hoặc browser-based access có thể giảm nhu cầu mở inbound SSH/RDP, nhưng cần kiểm tra principal nào có quyền mở session, session có thể port-forward đến database nào và log có đủ để truy vết không.

## 5. Authentication và danh tính quản trị

Console cần xác định rõ danh tính người dùng hoặc workload trước khi cấp quyền. Ưu tiên SSO với identity provider của tổ chức và MFA chống phishing cho tài khoản có quyền cao.

Các kiểm soát:

- Bắt buộc MFA cho DBA, cloud administrator và người có quyền export/backup.
- Ưu tiên phishing-resistant authentication khi nền tảng hỗ trợ.
- Tắt hoặc giới hạn local account/password mặc định và tài khoản dùng chung.
- Dùng federated identity hoặc short-lived credential thay cho access key dài hạn.
- Gắn tài khoản với cá nhân hoặc service identity có owner rõ ràng.
- Tự động thu hồi quyền khi nhân sự chuyển vai trò hoặc rời tổ chức.
- Kiểm tra session lifetime, idle timeout và re-authentication cho thao tác nhạy cảm.
- Không dùng tài khoản superuser cho truy vấn đọc thông thường.

### 5.1. Break-glass identity

Break-glass là danh tính khẩn cấp dùng khi hệ thống SSO hoặc quy trình thường không hoạt động. Tài khoản này cần được bảo vệ đặc biệt: credential được lưu trong vault phù hợp, quyền truy cập được giới hạn, có phê duyệt hoặc lý do khẩn cấp, phát cảnh báo khi sử dụng và review sau sự kiện.

Không để break-glass trở thành tài khoản quản trị hằng ngày. Sau khi sử dụng, cần xác minh thao tác, rotate credential nếu policy yêu cầu và kiểm tra quyền đã được trả về trạng thái chuẩn.

### 5.2. Tài khoản dịch vụ và automation

Pipeline migration, backup agent, monitoring và operator có thể dùng service account. Mỗi principal cần scope riêng theo database, schema và nhiệm vụ. Không chia sẻ một credential superuser giữa pipeline, ứng dụng, DBA và monitoring.

Credential nên được lấy từ secret manager hoặc workload identity, có thời hạn phù hợp, rotation và audit. Không nhúng password vào script, Docker image, command line, notebook hoặc file cấu hình trong repository.

## 6. Authorization và phân tách nhiệm vụ

Xác thực cho biết ai đang truy cập; authorization xác định họ có thể làm gì. Console thường cung cấp nhiều quyền khác nhau và cần ánh xạ theo nhiệm vụ thực tế.

| Vai trò | Quyền điển hình | Giới hạn nên áp dụng |
|---|---|---|
| Read-only analyst | Xem dữ liệu được phép và chạy truy vấn đọc | Chỉ schema/view cần thiết; giới hạn export |
| Developer | Xem log hoặc dữ liệu thử nghiệm; deploy schema theo quy trình | Không có production superuser mặc định |
| Operator | Restart, failover, maintenance và theo dõi trạng thái | Không mặc nhiên đọc toàn bộ dữ liệu nghiệp vụ |
| DBA | Quản lý schema, index, user/role và hiệu năng | Quyền theo môi trường, có session audit |
| Security auditor | Xem audit, policy và cấu hình bảo mật | Không có quyền sửa dữ liệu hoặc tắt audit |
| Backup operator | Tạo/khôi phục backup theo phê duyệt | Tách quyền đọc backup khỏi quyền sử dụng key |
| Cloud administrator | Quản lý resource và control plane | Không tự động được cấp quyền SQL trên mọi database |

Áp dụng least privilege và separation of duties. Ví dụ, người yêu cầu restore production không nhất thiết là người phê duyệt và thực hiện restore. Người có quyền sửa audit policy không nên có thể xóa toàn bộ bằng chứng mà không có kiểm soát độc lập.

### 6.1. Quyền ở cloud control plane và database engine

Một người có quyền tạo snapshot hoặc sửa network rule trong cloud có thể tác động đến dữ liệu mà không cần đăng nhập SQL. Một database superuser có thể đọc dữ liệu và tạo role nhưng không nhất thiết có quyền thay đổi IAM của cloud account. Hai tập quyền phải được inventory và review riêng.

Đánh giá quyền trên cả:

- Cloud account/subscription/project và resource group.
- Database cluster/instance và parameter group.
- Database user, role, schema, table, view và stored procedure.
- KMS key, secret store, backup vault và snapshot.
- Network security group, private endpoint và DNS.
- Audit configuration, log sink và monitoring destination.

## 7. Query editor và thao tác SQL đặc quyền

Query editor trong console có thể cho phép đọc, sửa, xóa dữ liệu hoặc thay đổi cấu trúc. Quyền thực thi cần tương xứng với nhiệm vụ và môi trường.

Các rủi ro:

- Truy vấn đọc quá rộng hoặc bỏ qua filter theo tenant.
- Lệnh thay đổi/xóa dữ liệu chạy nhầm production.
- Query tốn tài nguyên gây lock, CPU, memory hoặc I/O exhaustion.
- Tạo user/role mới hoặc cấp quyền vượt nhu cầu.
- Thay đổi audit, replication, trigger hoặc stored procedure.
- Chạy script từ nguồn không đáng tin.
- Dùng console để xuất dữ liệu ra máy cá nhân hoặc dịch vụ ngoài.

Biện pháp:

- Tách read-only role khỏi role ghi và role quản trị schema.
- Yêu cầu phê duyệt cho thao tác destructive hoặc thay đổi production quan trọng.
- Dùng change window và migration có version cho thay đổi schema.
- Áp dụng statement timeout, query limit, resource group hoặc workload management phù hợp.
- Dùng transaction khi thích hợp và có kế hoạch rollback đã kiểm tra.
- Ẩn hoặc mask dữ liệu nhạy cảm với người không cần xem.
- Ghi query audit theo policy, đồng thời tránh log literal chứa secret hoặc dữ liệu nhạy cảm nguyên dạng.

Không dựa vào giao diện console để bảo đảm an toàn cho query. Quyền phải được thực thi ở database engine và được review độc lập.

### 7.1. Production guardrails

Đối với thao tác production, có thể yêu cầu xác nhận môi trường, hiển thị cluster/account rõ ràng, phê duyệt hai người cho lệnh nguy hiểm và giới hạn quyền theo thời gian. Guardrail ở giao diện giúp giảm lỗi thao tác nhưng không thay thế authorization ở backend.

Tránh để developer có thể chuyển sang production chỉ bằng cách đổi connection string nếu quy trình yêu cầu kiểm soát riêng. Credential và network path production cần được cấp theo vai trò và phê duyệt.

## 8. Export, import và truy cập dữ liệu hàng loạt

Export là một trong các chức năng có tác động lớn nhất của admin console. Một tài khoản có quyền đọc có thể trích xuất dữ liệu lớn mà không cần thay đổi database.

Kiểm soát:

- Giới hạn ai được export và loại dữ liệu nào được export.
- Áp dụng row/column-level policy, view hoặc masking phù hợp.
- Giới hạn kích thước, số dòng, thời gian và tần suất export.
- Ghi audit người yêu cầu, phạm vi dữ liệu, mục đích, nơi lưu và thời điểm.
- Dùng vùng staging mã hóa, quyền truy cập ngắn hạn và TTL cho file export.
- Không gửi file qua email hoặc kênh chia sẻ không được phê duyệt.
- Quản lý URL tải xuống, token và quyền truy cập theo người nhận.
- Có quy trình xóa/retention phù hợp cho file trung gian, cache và bản tải về.

Import cũng có rủi ro: dữ liệu có thể ghi đè bảng, tạo object hoặc kích hoạt parser lỗi. Kiểm tra nguồn, schema, định dạng, kích thước và quyền trước khi import; ưu tiên staging và transaction/rollback theo khả năng engine.

## 9. Backup, snapshot và restore console

Console thường cho phép tạo, sao chép, tải hoặc khôi phục backup. Backup có thể chứa toàn bộ dữ liệu và thường có mức nhạy cảm tương đương database production.

Hãy kiểm tra:

- Ai có thể tạo, liệt kê, copy, export hoặc xóa backup/snapshot?
- Backup được mã hóa bằng key nào và ai có quyền dùng key?
- Snapshot có thể được chia sẻ sang account/project khác không?
- Có public access hoặc cross-region copy ngoài policy không?
- Retention, legal hold và lifecycle policy có được áp dụng không?
- Restore có yêu cầu phê duyệt, target isolation và kiểm tra dữ liệu không?
- Backup log có thể bị sửa hoặc xóa bởi cùng principal thực hiện backup không?
- Bản backup có được kiểm tra khả năng phục hồi định kỳ không?

### 9.1. Restore là thao tác nhạy cảm

Restore có thể ghi đè dữ liệu hiện tại, tạo database mới chứa dữ liệu cũ hoặc khôi phục credential/role đã bị thu hồi. Cần xác định source backup, timestamp, target, owner, ảnh hưởng đến replication và quyền truy cập sau restore.

Thử restore trong môi trường cô lập trước khi dùng production. Sau restore, kiểm tra role, network, secret, encryption, audit, retention và dữ liệu nhạy cảm. Không tự động đưa một bản restore ra mạng public chỉ vì source database trước đó có endpoint công khai.

## 10. Session quản trị và thiết bị truy cập

Phiên console có thể duy trì quyền đặc quyền trong thời gian dài. Nếu laptop, browser session hoặc token bị chiếm, attacker có thể thao tác như người quản trị.

Biện pháp:

- Dùng thiết bị quản trị được quản lý và có endpoint protection.
- Yêu cầu MFA và device posture phù hợp.
- Giới hạn session lifetime, idle timeout và số phiên đồng thời.
- Yêu cầu re-authentication cho export, role change, key operation và restore.
- Không lưu password hoặc token trong browser profile không được bảo vệ.
- Tắt session khi rời nhiệm vụ và thu hồi token khi nghi ngờ compromise.
- Dùng privileged access workstation hoặc môi trường quản trị riêng khi cần.
- Ghi nhận session start/end, principal, source device và hành động nhạy cảm.

Nếu console dùng cookie, kiểm tra Secure, HttpOnly, SameSite và CSRF protection theo kiến trúc. Với API token, giới hạn scope, audience, expiry và khả năng revoke. Không để một token của console có thể gọi mọi API quản trị chỉ vì UI cần một vài chức năng.

## 11. Bảo vệ chính ứng dụng admin console

Web admin console cũng là một ứng dụng web thông thường, có thể có lỗi xác thực, authorization, XSS, CSRF, SSRF, upload hoặc dependency. Vì console có quyền lớn, một lỗi nhỏ có thể tạo tác động lớn.

Các điểm cần review:

- SSO callback, session management và logout.
- Authorization server-side cho từng chức năng và từng database resource.
- CSRF protection cho thao tác thay đổi trạng thái.
- Output encoding và DOM safety cho query result, error message và object metadata.
- Input validation cho connection profile, hostname, port, import file và query parameter.
- SSRF risk nếu console có chức năng test connection hoặc import từ URL.
- Secret storage và credential masking.
- Dependency, plugin, extension và browser integration.
- Security headers, CSP, TLS và cache policy.
- Error handling, debug endpoint và audit integrity.

Không tin việc nút hoặc menu bị ẩn trên UI là kiểm soát authorization. Backend API phải kiểm tra quyền độc lập cho mỗi thao tác. Người dùng có thể gọi API trực tiếp hoặc sửa request.

### 11.1. Connection profile và secret

Console thường lưu connection profile gồm hostname, port, database name, username và đôi khi password. Credential cần được lưu trong secret manager hoặc secure credential store của nền tảng, có mã hóa và quyền truy cập hạn chế.

Không lưu password trong plaintext local storage, file cấu hình chia sẻ, URL hoặc log. Mask credential khi hiển thị và không trả lại secret đầy đủ sau khi lưu. Nếu console hỗ trợ import/export profile, cần kiểm tra file export có chứa credential hay token không.

### 11.2. Plugin và extension

Plugin có thể mở rộng query, schema browsing, export hoặc cloud integration. Chỉ cho phép extension từ nguồn tin cậy, kiểm tra quyền cần thiết, version và quy trình cập nhật. Không cài plugin tùy tiện trên máy quản trị có quyền production.

## 12. Database admin console trong cloud-managed service

Cloud provider có thể cung cấp console để quản lý database cluster, parameter group, backup, network và identity. Giao diện web thường dựa trên IAM của cloud account, trong khi database engine dùng database role riêng.

Kiểm tra:

- Ai có quyền xem, tạo, sửa, xóa hoặc restore database resource?
- Ai có quyền tạo snapshot hoặc chia sẻ snapshot?
- Ai có thể thay security group, subnet group, public accessibility hoặc private endpoint?
- Ai có thể lấy secret, rotate credential hoặc thay KMS key policy?
- Cloud audit log có ghi lại thao tác console/API không?
- Control plane có MFA, conditional access và permission boundary không?
- Cross-account role và support access được giới hạn thế nào?
- Service-linked role có quyền đúng mục đích không?

Không giả định database private thì cloud control plane không thể tạo đường public. Principal có quyền sửa network hoặc endpoint setting có thể làm thay đổi exposure mà không cần quyền SQL. Cần theo dõi cả control-plane audit và database audit.

## 13. Logging, audit và giám sát hành vi quản trị

Audit cần đủ để trả lời ai đã truy cập console, từ đâu, vào database nào, thực hiện thao tác gì và kết quả ra sao.

Các sự kiện nên ghi nhận:

- Login, MFA result, session creation/termination và failed login.
- Thay đổi role, grant/revoke, user creation và credential rotation.
- Query đặc quyền, DDL, DML nhạy cảm và bulk export theo policy.
- Tạo/xóa database, cluster, replica và parameter change.
- Backup, snapshot, restore, copy và share.
- Thay network, public accessibility, firewall, endpoint và TLS setting.
- Thay audit configuration, log destination và retention.
- Truy cập secret, KMS key hoặc certificate liên quan.
- Break-glass use và privileged session elevation.

Log nên được gửi đến hệ thống tập trung có quyền truy cập tách biệt. Principal có quyền quản trị database không nên có thể xóa mọi log chứng minh hành động của chính họ. Bảo vệ integrity, retention và access policy của audit store.

### 13.1. Query audit và dữ liệu nhạy cảm

Query log có thể chứa literal, email, token, dữ liệu cá nhân hoặc nội dung nghiệp vụ. Cần chọn mức audit phù hợp, mask hoặc redact dữ liệu nhạy cảm và giới hạn người có quyền xem. Với điều tra, ưu tiên query fingerprint, object, principal, thời gian và metadata cần thiết thay vì lưu toàn bộ payload nếu không có cơ sở.

### 13.2. Phát hiện bất thường

Các tín hiệu cần xem xét:

- Login từ thiết bị, vị trí mạng hoặc thời gian khác baseline.
- Nhiều lần thất bại đăng nhập hoặc MFA bất thường.
- DBA sử dụng superuser cho thao tác không thường lệ.
- Export lớn hoặc truy cập hàng loạt schema không thuộc nhiệm vụ.
- Tạo role, grant quyền hoặc tắt audit ngoài change window.
- Tạo snapshot hoặc chia sẻ backup sang account khác.
- Thay đổi public accessibility hoặc security group.
- Truy cập console sau khi user đã rời tổ chức hoặc đổi vai trò.
- Break-glass account được dùng mà không có incident/ticket.

Một tín hiệu riêng lẻ không chứng minh compromise. Kết hợp identity, device, network, query audit, cloud audit và change record để xác minh.

## 14. Quản lý thay đổi và drift

Console cho phép thao tác nhanh nhưng thay đổi trực tiếp có thể không được ghi vào source of truth. Cần quản lý cấu hình database, quyền, network và audit bằng IaC hoặc change process có version.

Các thay đổi nên được review:

- Public/private exposure và network rule.
- Database parameter, TLS, encryption và audit settings.
- Role, user, grant, authentication mode và password policy.
- Backup retention, snapshot sharing và restore configuration.
- Database engine version, extension và plugin.
- Console access policy, SSO integration và session control.
- Log destination, retention và alert rule.

Đối chiếu trạng thái thực tế với baseline. Phân loại drift là thay đổi đã phê duyệt, emergency change, thao tác thủ công chưa ghi nhận hoặc dấu hiệu xâm nhập. Ngoại lệ cần owner, lý do và thời hạn. Không tự động hoàn nguyên thay đổi nhạy cảm khi chưa hiểu tác động đến dịch vụ và dữ liệu.

## 15. Quy trình truy cập đặc quyền an toàn

Một quy trình quản trị có thể gồm:

1. Người vận hành xác định nhiệm vụ, database, môi trường và quyền cần thiết.
2. Hệ thống xác minh danh tính qua SSO/MFA và thiết bị được phép.
3. Privileged access workflow cấp role hoặc session tạm thời theo nhiệm vụ.
4. Network path chỉ cho phép nguồn quản trị qua VPN, bastion hoặc access proxy.
5. Console kết nối bằng credential ngắn hạn hoặc database identity riêng.
6. Thao tác nhạy cảm yêu cầu xác nhận/phê duyệt bổ sung theo policy.
7. Query, control-plane change và session metadata được audit.
8. Khi kết thúc, quyền tạm thời và session được thu hồi.
9. Audit được review và ngoại lệ được đóng.

Quyền tạm thời nên có thời hạn tự hết hiệu lực. Nếu phải duy trì quyền lâu dài vì vận hành, cần định kỳ review owner, mục đích và phạm vi.

## 16. Kiểm thử database admin console có kiểm soát

Kiểm thử cần có scope rõ ràng: console, URL/API, database, cloud account, môi trường, role thử nghiệm, network path và loại thao tác được phép. Không chạy query phá hủy, export dữ liệu thật hoặc thử thay đổi quyền production nếu chưa có phê duyệt cụ thể.

Quy trình tham khảo:

1. **Xác nhận scope:** liệt kê console, database/cluster, account, region, namespace và owner.
2. **Inventory exposure:** kiểm tra DNS, listener, public/private address, VPN, bastion và firewall.
3. **Review identity:** xác minh SSO, MFA, local account, service account và session lifecycle.
4. **Review authorization:** so sánh role thực tế với nhiệm vụ; kiểm tra separation of duties và quyền export/backup.
5. **Review network:** xác minh console chỉ truy cập từ nguồn quản trị; database chỉ nhận nguồn cần thiết.
6. **Review session:** kiểm tra timeout, re-authentication, device control và revoke behavior.
7. **Review query controls:** xác minh read-only role, query timeout, export limit và production guardrail bằng test data.
8. **Review backup/restore:** kiểm tra permission, encryption, sharing và phê duyệt bằng backup thử nghiệm.
9. **Review web application:** kiểm tra authorization server-side, CSRF, output encoding, secret masking và dependency.
10. **Review audit:** thực hiện thao tác thử nghiệm vô hại và xác minh log được ghi ở hệ thống độc lập.
11. **Review cloud control plane:** kiểm tra IAM, network, KMS, snapshot và audit configuration.
12. **Retest:** xác minh quyền, network, log và trạng thái sau khắc phục.

Ưu tiên đọc cấu hình, role metadata, policy export và test account. Dùng database staging với dữ liệu giả cho query/export/restore test. Không cần đọc dữ liệu nhạy cảm hoặc chạy lệnh destructive để chứng minh quyền quá rộng; có thể xác minh bằng grant, policy và test fixture.

## 17. Ghi nhận phát hiện và ưu tiên xử lý

Một finding nên nêu console, endpoint, exposure, identity, role, database/resource, thao tác có thể thực hiện, dữ liệu bị ảnh hưởng, bằng chứng và owner. Che token, password, connection string và dữ liệu cá nhân trong báo cáo.

| Phát hiện | Tác động có thể có | Hướng khắc phục |
|---|---|---|
| Admin console public không có kiểm soát đủ mạnh | Dò quét, brute force và khai thác console | Private access, identity proxy, MFA và allowlist |
| Dùng chung superuser cho DBA và automation | Khó truy vết, blast radius lớn | Principal riêng và least privilege |
| Không có MFA cho privileged user | Credential compromise dễ dẫn đến quản trị trái phép | SSO/MFA chống phishing và conditional access |
| Read-only analyst có quyền export toàn database | Rò rỉ dữ liệu hàng loạt | Giới hạn schema/row/column và export policy |
| Console có thể sửa audit policy | Che giấu hoạt động quản trị | Tách quyền audit và lưu log độc lập |
| Snapshot có thể chia sẻ public/cross-account | Rò rỉ toàn bộ database | Block public sharing, approval và audit |
| Credential lưu trong connection profile plaintext | Lộ quyền database qua workstation/file | Secret store, masking và rotation |
| Cloud IAM cho phép thay public endpoint | Database bị phơi lộ dù data plane trước đó private | Least privilege và change alert |
| Restore production không cần phê duyệt | Ghi đè hoặc hồi sinh dữ liệu/credential cũ | Workflow phê duyệt, staging và post-restore review |
| Audit không tập trung hoặc có thể bị xóa | Khó điều tra và thiếu bằng chứng | Immutable/independent log store và retention |

Ưu tiên theo quyền có thể thực hiện, mức nhạy cảm dữ liệu, exposure, khả năng thay đổi network/audit và số database chịu ảnh hưởng. Một console có quyền quản trị nhiều cluster có blast radius lớn hơn công cụ giới hạn một schema.

## 18. Ví dụ: quản trị database production

Một tổ chức có managed PostgreSQL cho ứng dụng SaaS. DBA dùng cloud console để quản lý cluster và một SQL client qua bastion để thực hiện query. Developer dùng role read-only trên staging; pipeline migration dùng service identity riêng để triển khai schema.

Thiết kế được kiểm soát như sau:

- Cloud console chỉ truy cập qua SSO/MFA và thiết bị quản trị được quản lý.
- Quyền sửa network, snapshot và KMS được tách khỏi quyền query SQL.
- Database endpoint không public; chỉ application subnet và bastion được phép kết nối.
- DBA dùng privileged role tạm thời và session có audit.
- Developer không có quyền production mặc định; truy cập production cần phê duyệt riêng.
- Pipeline dùng credential ngắn hạn, quyền migration giới hạn và không dùng superuser.
- Export dữ liệu production cần approval, vùng lưu mã hóa và TTL.
- Backup được mã hóa, không public share và restore được thử nghiệm trong môi trường cô lập.
- Cloud audit và database audit được gửi đến hệ thống tập trung mà DBA không thể xóa.

Trong review, nhóm phát hiện một local database account cũ còn quyền superuser và một snapshot có chính sách chia sẻ rộng hơn baseline. Họ xác định owner, kiểm tra dependency, thu hồi account sau khi chuyển workload sang identity mới và giới hạn snapshot sharing. Sau đó nhóm kiểm tra log cho thấy thao tác revoke, quyền hiện hành và policy snapshot đã được cập nhật.

## 19. Những hiểu lầm thường gặp

- **“Database không public thì admin console an toàn.”** Console có thể truy cập qua VPN, cloud control plane, bastion hoặc một web endpoint riêng.
- **“SSO đồng nghĩa mọi thao tác đều được kiểm soát.”** Cần authorization chi tiết, session control và database grants.
- **“Read-only không có rủi ro.”** Quyền đọc và export có thể làm lộ toàn bộ dữ liệu.
- **“Ẩn nút Delete trên UI là đủ.”** Backend API và database role phải từ chối thao tác ngoài quyền.
- **“Cloud admin không thể đọc dữ liệu database.”** Quyền snapshot, key, network hoặc secret có thể tạo đường truy cập gián tiếp.
- **“Backup chỉ là bản sao vận hành.”** Backup thường chứa toàn bộ dữ liệu và cần bảo vệ tương đương hoặc cao hơn database.
- **“Query audit nên ghi mọi thứ nguyên dạng.”** Log có thể chứa dữ liệu cá nhân và secret; cần mask, phân quyền và retention.
- **“Bastion giải quyết toàn bộ rủi ro truy cập.”** Bastion cũng là tài sản đặc quyền và cần hardening, session audit, patching.
- **“Restore chỉ khôi phục dữ liệu.”** Restore có thể khôi phục role, credential, cấu hình hoặc dữ liệu cũ đã bị thu hồi.
- **“Console chỉ là công cụ DBA.”** Developer, pipeline, support, monitoring và cloud admin cũng có thể có đường quản trị.

## 20. Checklist database admin console review

- [ ] Đã kiểm kê web console, cloud console/API, desktop client, CLI, IDE plugin, bastion và automation chưa?
- [ ] Đã phân biệt control plane và data plane cùng các danh tính/quyền tương ứng chưa?
- [ ] Console có public exposure không cần thiết hoặc listener IPv4/IPv6 ngoài baseline không?
- [ ] Đường truy cập qua VPN, bastion, identity proxy và private endpoint có owner không?
- [ ] DBA/admin có SSO, MFA chống phishing và thiết bị quản trị phù hợp không?
- [ ] Local/shared account và credential dài hạn đã được loại bỏ hoặc giới hạn chưa?
- [ ] Role được tách theo nhiệm vụ; superuser không dùng cho hoạt động thường ngày chưa?
- [ ] Quyền cloud IAM, database grants, KMS, snapshot và network được review riêng chưa?
- [ ] Export/import có giới hạn dữ liệu, approval, encryption, TTL và audit không?
- [ ] Backup/snapshot không public share ngoài policy; restore có workflow và kiểm tra hậu khôi phục không?
- [ ] Session có timeout, re-authentication, revoke và privileged access workflow không?
- [ ] Connection profile và plugin không lưu/lộ secret không cần thiết chứ?
- [ ] Web console có server-side authorization, CSRF, output encoding và dependency review không?
- [ ] Query timeout, resource limit và production guardrail có phù hợp không?
- [ ] Audit bao gồm login, query, role, export, backup, restore và control-plane change không?
- [ ] Audit store độc lập, có retention và quyền truy cập tách biệt không?
- [ ] Break-glass có bảo vệ, cảnh báo và review sau sử dụng không?
- [ ] IaC/change process và drift detection bao phủ network, identity, backup và audit không?
- [ ] Kiểm thử dùng test account, staging database và dữ liệu giả trong phạm vi được phê duyệt chưa?
- [ ] Sau remediation đã retest identity, network, quyền, audit và backup behavior chưa?

## Kết luận

Database admin console là điểm kiểm soát đặc quyền đối với dữ liệu và hạ tầng database. Khi kiểm kê mọi công cụ và đường truy cập, tách control plane khỏi data plane, giới hạn exposure, áp dụng SSO/MFA và least privilege, kiểm soát query/export/backup/restore, bảo vệ session và credential, đồng thời ghi audit độc lập và theo dõi drift, đội ngũ có thể giảm nguy cơ truy cập trái phép, rò rỉ dữ liệu và thay đổi database ngoài quy trình.
