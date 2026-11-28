# Managed database

Managed database là dịch vụ cơ sở dữ liệu do cloud provider vận hành một phần hoặc phần lớn hạ tầng nền tảng, bao gồm provisioning, patching, backup, replication, failover hoặc giám sát tùy sản phẩm. Tổ chức vẫn chịu trách nhiệm thiết kế quyền truy cập, phân loại dữ liệu, network exposure, cấu hình database, encryption, credential, backup policy và cách ứng dụng sử dụng dịch vụ.

Trong quản lý cloud attack surface, managed database là tài sản dữ liệu có thể được truy cập qua control plane của cloud, data plane của database engine, public/private network endpoint, identity provider, backup/export service và các công cụ vận hành. Một database không có public IP vẫn có thể bị truy cập từ workload có network path và credential phù hợp; một database đã bật encryption at rest vẫn có thể bị lộ qua tài khoản quá quyền, query export, snapshot chia sẻ sai hoặc backup không được bảo vệ.

Mục tiêu là kiểm kê database instance/cluster, endpoint, database/schema, identity, network path, encryption key, backup, replica, audit và owner. Cần hiểu ranh giới trách nhiệm giữa provider và khách hàng, hạn chế truy cập theo least privilege, bảo vệ control plane lẫn data plane, kiểm soát vòng đời dữ liệu và kiểm thử khả năng phát hiện/khôi phục. Inventory cần liên kết database với ứng dụng, môi trường, data classification, owner, network zone, IAM policy, engine/version, key, backup và bằng chứng xác minh.

## 1. Managed database là gì?

Managed database là dịch vụ database trong đó provider cung cấp lớp vận hành hạ tầng và một số tác vụ quản trị. Người dùng tạo instance, cluster hoặc database service thông qua console, API, CLI hoặc Infrastructure as Code (IaC), rồi kết nối bằng endpoint và credential được cấp.

Các dạng dịch vụ phổ biến:

- **Managed relational database:** dịch vụ tương thích SQL như PostgreSQL, MySQL, SQL Server hoặc engine quan hệ do provider quản lý.
- **Managed distributed/NoSQL database:** document, key-value, wide-column hoặc graph database.
- **Managed data warehouse:** nền tảng truy vấn phân tích và lưu trữ dữ liệu lớn.
- **Managed cache/data store:** Redis-compatible hoặc dịch vụ key-value phục vụ ứng dụng.
- **Serverless database:** tự động điều chỉnh năng lực hoặc tính phí theo mức sử dụng.
- **Managed database cluster:** nhiều node, replica hoặc availability zone với failover được provider điều phối.

Mỗi loại có mô hình mạng, authentication, backup, audit và quyền quản trị khác nhau. Không nên áp dụng một baseline duy nhất mà không xét engine, kiến trúc và chức năng thực tế.

## 2. Shared responsibility: provider quản lý gì, tổ chức quản lý gì?

Managed không có nghĩa là provider chịu toàn bộ trách nhiệm bảo mật. Provider thường chịu trách nhiệm cho hạ tầng vật lý, host, một phần hệ điều hành, control plane và cơ chế vận hành dịch vụ. Khách hàng chịu trách nhiệm với dữ liệu, danh tính, quyền truy cập, network configuration, cấu hình database và cách tích hợp ứng dụng, tùy theo sản phẩm.

| Lớp | Provider thường quản lý | Tổ chức cần quản lý |
|---|---|---|
| Hạ tầng vật lý | Datacenter, máy chủ, storage nền tảng | Chọn region, residency và yêu cầu compliance |
| Host/hypervisor | Bảo trì và bảo vệ lớp nền | Hiểu phạm vi dịch vụ và cấu hình tenant |
| Database engine | Một phần patch/maintenance theo dịch vụ | Chọn version, extension, parameter và lịch maintenance |
| Network | Fabric và endpoint service | Public/private exposure, firewall, subnet, private endpoint, egress |
| Identity | Tích hợp IAM hoặc cơ chế auth do dịch vụ cung cấp | Principal, role, credential, MFA và quyền tối thiểu |
| Data | Cơ chế storage và tính năng mã hóa | Phân loại, quyền đọc/ghi, retention, masking và deletion |
| Backup | Công cụ backup/snapshot theo sản phẩm | Retention, scope, encryption, isolation, restore test |
| Logging | Nền tảng log/metrics | Bật audit, chọn nội dung, quyền truy cập, retention và alert |
| Availability | Hạ tầng HA/failover tùy dịch vụ | Thiết kế RTO/RPO, kiểm thử failover và ứng dụng chịu lỗi |
| Control plane | API và console của dịch vụ | IAM policy, approval, audit và drift management |

Ma trận trách nhiệm chính xác phải dựa trên tài liệu của sản phẩm và gói dịch vụ đang dùng. Một số dịch vụ managed cho phép kiểm soát engine sâu; một số khác chỉ cung cấp API dữ liệu và abstraction cao hơn.

## 3. Managed database nằm ở đâu trong cloud attack surface?

Database có nhiều điểm truy cập hơn một endpoint SQL. Các thành phần cần kiểm kê gồm:

| Thành phần | Vai trò | Rủi ro cần xem xét |
|---|---|---|
| Control plane API/console | Tạo, xóa, đổi cấu hình và quyền database | IAM compromise, destructive change, public exposure |
| Database endpoint | Nhận kết nối từ ứng dụng và operator | Public access, weak authentication, TLS misconfiguration |
| Private endpoint/network interface | Kết nối từ VPC/VNet hoặc mạng riêng | Route, DNS, peering và policy quá rộng |
| Database engine | Xử lý query, transaction, extension và role | SQL injection, privilege escalation, vulnerable engine |
| IAM/database identity | Xác thực workload và con người | Credential leakage, role overprivilege |
| Secret store | Lưu password, certificate và key reference | Secret exposure, rotation gap |
| KMS/key service | Quản lý encryption key | Key policy quá rộng, key deletion hoặc disable |
| Backup/snapshot | Khôi phục và sao chép dữ liệu | Public/share exposure, retention và restore gap |
| Read replica/CDC | Phân phối dữ liệu và change stream | Data copy, lag, quyền truy cập rộng |
| Export/import pipeline | Di chuyển hoặc trích xuất dữ liệu | Exfiltration, temporary file, bucket permission |
| Monitoring/audit | Ghi nhận hoạt động và trạng thái | Logging gap, sensitive data in logs |
| Admin tool/bastion | Truy cập vận hành | Shared account, unmanaged workstation, network bypass |

Một database có thể được truy cập từ ứng dụng, job, analytics, BI tool, data pipeline, support console, bastion và dịch vụ backup. Inventory cần ghi nhận các consumer thực tế thay vì chỉ liệt kê endpoint.

## 4. Data plane và control plane

Hai mặt phẳng cần được bảo vệ riêng:

- **Control plane:** API/console để tạo database, đổi cấu hình, gắn network, thay key, tạo snapshot, khôi phục hoặc xóa resource.
- **Data plane:** kết nối và query thực tế đến database, bao gồm SQL/NoSQL protocol, API data access, transaction, export và replication.

Một principal chỉ có quyền xem dữ liệu có thể không cần quyền thay đổi instance; ngược lại, người có quyền quản lý instance không nhất thiết cần đọc toàn bộ dữ liệu nghiệp vụ. Tách quyền này giúp giảm tác động khi một tài khoản bị compromise.

```mermaid
flowchart TD
    O[Operator / CI-CD Identity] --> C[Cloud Control Plane]
    C --> R[Managed DB Resource and Configuration]
    A[Application Workload Identity] --> N[Private Network / Endpoint]
    N --> D[(Database Data Plane)]
    D --> B[Backup / Snapshot / Replica]
    K[KMS / Key Policy] --> D
    L[Audit / Monitoring] <-- D
    L <-- C
```

Không dùng quyền control plane rộng để giải quyết nhu cầu query dữ liệu thông thường. Cũng không dựa vào quyền SQL trong database để thay thế IAM bảo vệ việc tạo snapshot, export hoặc đổi network exposure.

## 5. Asset inventory và phân loại dữ liệu

Mỗi database cần có định danh, owner và mục đích nghiệp vụ. Tên instance hoặc tag đơn lẻ không đủ để đánh giá mức rủi ro.

Inventory tối thiểu nên trả lời:

- Database phục vụ ứng dụng, sản phẩm hoặc quy trình nào?
- Có môi trường production, staging, development hay sandbox?
- Engine, version, edition và topology là gì?
- Dữ liệu nào được lưu: định danh, tài chính, dữ liệu nhạy cảm, bí mật thương mại hay dữ liệu công khai?
- Ai là business owner, technical owner và data owner?
- Ai có quyền quản trị instance và ai có quyền query?
- Workload nào kết nối, từ network zone nào?
- Có public endpoint, private endpoint, peering hoặc cross-region path không?
- Backup, snapshot, replica và export được lưu ở đâu?
- Encryption key và retention policy nào được áp dụng?
- Có yêu cầu residency, retention hoặc deletion nào không?

Phân loại dữ liệu giúp xác định baseline. Production chứa dữ liệu nhạy cảm thường cần network isolation, access review, encryption, audit và restore test nghiêm ngặt hơn một sandbox chứa dữ liệu giả lập.

## 6. Network exposure và private connectivity

Managed database có thể cung cấp public endpoint, private endpoint hoặc cả hai. Endpoint public không nhất thiết đồng nghĩa mọi người đều kết nối được; firewall/security group vẫn có thể giới hạn nguồn. Tuy nhiên, public exposure mở rộng đường tiếp cận và tăng phụ thuộc vào cấu hình chính xác.

Ưu tiên:

- Dùng private connectivity cho workload nội bộ khi dịch vụ hỗ trợ.
- Tắt public network access nếu không có yêu cầu đã được phê duyệt.
- Nếu cần public endpoint, giới hạn source IP/range cụ thể; tránh allow-all.
- Chỉ mở port/protocol cần thiết.
- Giới hạn subnet, route table, security group, firewall và network ACL.
- Kiểm tra cả IPv4 lẫn IPv6.
- Xác minh private DNS trỏ đến endpoint đúng và không bị override ngoài ý muốn.
- Rà soát VPC/VNet peering, transit gateway, VPN và on-prem connectivity.
- Hạn chế đường truy cập từ development, build agent và môi trường không tin cậy đến production.
- Định kỳ xác minh backend/database không có đường truy cập thay thế ngoài policy.

Private endpoint giảm phơi lộ Internet nhưng không tự tạo authorization. Bất kỳ workload nào có network path vẫn cần identity, authentication và database permission phù hợp.

## 7. Firewall, security group và subnet design

Network policy nên cho phép đúng nguồn và đúng port. Không mở database port cho toàn bộ VPC/VNet chỉ vì các workload cùng nằm trong cloud account.

Rà soát:

- Security group/firewall chỉ nhận từ workload hoặc proxy cụ thể.
- Không dùng CIDR rộng nếu có thể tham chiếu security group, service identity hoặc subnet chuyên dụng.
- Database subnet nằm trong vùng mạng phù hợp, không gắn public route không cần thiết.
- Route table không tạo đường vòng từ mạng người dùng hoặc workload không tin cậy.
- Bastion/admin access tách biệt với application traffic.
- Network policy được review khi thêm service hoặc thay topology.
- Có rule cho IPv6 tương đương với IPv4 nếu được bật.
- Logging/flow logs đủ để phát hiện nguồn kết nối lạ.
- Egress từ database hoặc proxy bị giới hạn theo nhu cầu; không để database host tùy ý truy cập Internet nếu dịch vụ cho phép kiểm soát.

Tránh rule cho phép toàn bộ port hoặc mọi nguồn nội bộ. Nếu nhiều ứng dụng cùng dùng database, hãy xem xét proxy/connection broker hoặc network segment riêng để phân biệt consumer.

## 8. DNS, endpoint và kết nối qua proxy

Ứng dụng thường kết nối database bằng DNS endpoint do provider cấp. Endpoint có thể trỏ đến node khác sau failover hoặc maintenance. Cần dùng DNS name chính thức và thư viện client hỗ trợ reconnect, TLS verification và timeout.

Các điểm cần kiểm tra:

- Connection string dùng hostname được provider công bố, không pin IP tĩnh dễ hỏng failover.
- DNS resolution từ workload đi qua resolver được tin cậy.
- Không để endpoint private bị resolve thành public endpoint ngoài ý muốn.
- TLS client xác minh hostname/certificate, không tắt kiểm tra vì lỗi môi trường.
- Connection pool có giới hạn và đóng kết nối đúng cách.
- Proxy hoặc database gateway có authentication, TLS và audit phù hợp.
- DNS change hoặc endpoint replacement được theo dõi khi incident.
- Không đưa connection string chứa password vào log hoặc error telemetry.

Một số kiến trúc dùng managed proxy để pooling, IAM authentication hoặc failover. Proxy trở thành một tài sản riêng cần inventory: endpoint, identity, certificate, network path, connection limit và quyền đến database.

## 9. Identity và IAM cho control plane

Control plane thường hỗ trợ IAM user, role, service principal, workload identity hoặc federation. Quản trị database cần phân quyền theo chức năng và scope resource.

Nguyên tắc:

- Dùng federation và MFA cho operator thay vì user/key dài hạn khi có thể.
- Dùng workload identity hoặc service account riêng cho từng ứng dụng/job.
- Tách quyền read-only, database operator, backup operator, security auditor và destructive admin.
- Không cấp quyền tạo public endpoint, export, snapshot share hoặc xóa database cho mọi developer.
- Giới hạn role theo project/account, region, environment và resource tag khi dịch vụ hỗ trợ.
- Dùng temporary credentials và session ngắn hạn.
- Review quyền của service-linked role và automation principal.
- Ghi audit cho grant/revoke role và thay đổi policy.
- Tách quyền phê duyệt với quyền thực thi thao tác rủi ro cao.

IAM control plane và database role là hai lớp khác nhau. Một ứng dụng có thể có IAM permission để kết nối nhưng vẫn cần database role giới hạn schema, table, operation hoặc row-level policy.

## 10. Database authentication và authorization

Database authentication xác định principal nào đang kết nối; authorization quyết định principal được làm gì sau khi kết nối. Không dùng một tài khoản superuser chung cho ứng dụng, migration, reporting và vận hành.

Thiết kế role:

- Mỗi workload có identity riêng, không chia sẻ password giữa các service.
- Ứng dụng runtime chỉ có quyền cần thiết trên schema/table/function.
- Migration role tách khỏi runtime role và chỉ được dùng trong deployment workflow.
- Read-only analytics role không có quyền ghi hoặc DDL.
- Backup/restore operator tách khỏi application identity.
- Human operator dùng named identity, MFA và audit.
- Dùng row-level security hoặc tenant filter khi phù hợp, nhưng vẫn kiểm tra logic ứng dụng và quyền database.
- Thu hồi role/user không còn owner hoặc workload.
- Không dùng tài khoản built-in quản trị làm credential thường trực cho ứng dụng.

Nếu dịch vụ hỗ trợ IAM database authentication, certificate authentication hoặc short-lived token, đánh giá khả năng sử dụng để giảm password tĩnh. Cần xác minh cơ chế refresh, connection pooling và thời hạn token tương thích với ứng dụng.

## 11. Secret và connection string

Database credential thường xuất hiện trong connection string, environment variable, CI/CD secret, application config, notebook, log hoặc file local. Một credential có quyền rộng có thể mở đường truy cập dữ liệu trực tiếp.

Biện pháp:

- Lưu password, certificate và token trong secret manager hoặc hệ thống quản lý credential được phê duyệt.
- Không commit credential vào source control hoặc image/container layer.
- Không ghi connection string đầy đủ vào log, trace, crash dump hoặc error message.
- Tách secret theo ứng dụng, môi trường và mục đích.
- Giới hạn ai được đọc secret; workload chỉ đọc secret cần thiết.
- Dùng credential ngắn hạn hoặc IAM auth khi phù hợp.
- Có quy trình rotation và xử lý connection pool sau rotation.
- Thu hồi credential ngay khi workload/nhân viên rời hệ thống hoặc có dấu hiệu compromise.
- Quét repository và build artifact để tìm secret exposure.

Rotation cần phối hợp với ứng dụng để tránh outage. Một quy trình an toàn có thể tạo credential mới, cập nhật workload, xác minh kết nối, rồi thu hồi credential cũ. Không giữ song song hai credential lâu hơn khoảng chuyển đổi được phê duyệt.

## 12. Encryption at rest và KMS

Encryption at rest bảo vệ dữ liệu lưu trên storage, snapshot hoặc backup trước một số dạng truy cập vật lý/ngoài luồng. Nó không ngăn principal đã được database cho phép đọc dữ liệu, và không thay thế authorization.

Rà soát:

- Database storage có encryption at rest theo baseline không?
- Backup, snapshot, replica, export và log có được mã hóa tương ứng không?
- Dùng provider-managed key hay customer-managed key?
- Key policy giới hạn ai có thể encrypt/decrypt, disable, rotate hoặc schedule deletion?
- Database service role có quyền dùng key đúng scope không?
- Key và database có nằm cùng region/account theo yêu cầu residency không?
- Có cảnh báo key disable, deletion schedule hoặc access bất thường không?
- Có kế hoạch phục hồi khi key bị mất, revoke hoặc không khả dụng không?

Customer-managed key tăng quyền kiểm soát nhưng cũng tạo trách nhiệm vận hành. Nếu key bị disable hoặc xóa, database và backup có thể không truy cập/khôi phục được. Cần bảo vệ key policy, deletion protection, approval và break-glass process.

## 13. Encryption in transit và certificate validation

Kết nối từ ứng dụng, operator, proxy hoặc replication channel đến database cần được bảo vệ theo threat model. Nếu chỉ mã hóa client-to-proxy mà proxy-to-database plaintext, dữ liệu vẫn có thể bị quan sát trên đoạn đường sau.

Biện pháp:

- Bật TLS cho kết nối client/database theo baseline.
- Dùng CA bundle được tin cậy và xác minh certificate/hostname.
- Không dùng chế độ bỏ qua certificate validation trong production.
- Bảo vệ certificate private key và quy trình rotation.
- Dùng mTLS nếu dịch vụ và kiến trúc yêu cầu xác thực hai chiều.
- Xác minh TLS cho replication, proxy, backup/export và admin connection.
- Giới hạn protocol/cipher theo khả năng dịch vụ và chuẩn tổ chức.
- Theo dõi certificate expiry và lỗi handshake.

Không xem việc database nằm trong private subnet là lý do đủ để bỏ TLS. Network segmentation và encryption in transit giải quyết các lớp rủi ro khác nhau.

## 14. Database engine, patching và maintenance

Provider có thể quản lý OS và một phần patching, nhưng tổ chức vẫn cần chọn engine version, cấu hình maintenance window, kiểm tra extension và theo dõi end-of-life.

Rà soát:

- Engine/version còn được hỗ trợ và nhận security update không?
- Minor/major version upgrade được lên lịch và kiểm thử thế nào?
- Có maintenance window, failover hoặc downtime expectation không?
- Extension, plugin, stored procedure hoặc feature nào được bật?
- Extension có quyền filesystem/network hoặc native code không?
- Parameter group/configuration có bật tính năng không cần thiết không?
- Có bản vá khẩn cấp hoặc advisory ảnh hưởng đến engine đang chạy không?
- Snapshot/backup trước thay đổi có khả năng restore được không?
- Có môi trường staging để kiểm tra compatibility và performance không?

Không bật extension chỉ để thử nghiệm trong production. Mỗi extension cần owner, lý do, version, quyền và quy trình cập nhật. Nếu provider không cho phép kiểm soát một bản vá cụ thể, ghi nhận giới hạn dịch vụ và biện pháp giảm thiểu.

## 15. Database configuration và secure baseline

Các tham số database có thể ảnh hưởng đến authentication, network, logging, encryption, execution và exposure.

Những mục nên rà soát theo engine:

- Default/admin account và password policy.
- Remote access, listener address và allowed client source.
- TLS requirement và certificate configuration.
- Audit/general/connection log và mức chi tiết.
- Dangerous extension, external function hoặc server-side file access.
- Database/schema/table privilege và ownership.
- Public schema hoặc default role permissions.
- Default database, temporary object và search path.
- Query timeout, connection limit và resource governance.
- Parameter cho replication, logical decoding và export.
- Backup, retention, snapshot và deletion protection.

Baseline cần được điều chỉnh theo sản phẩm, version và yêu cầu nghiệp vụ. Không sao chép tham số từ engine này sang engine khác; xác minh tên, ý nghĩa và default bằng tài liệu đúng phiên bản.

## 16. SQL injection và query attack surface

Managed database vẫn có thể bị truy cập qua lỗi trong ứng dụng. SQL injection xảy ra khi dữ liệu không tin cậy được ghép vào câu query thay vì truyền như parameter. Tác động phụ thuộc quyền của database identity và logic ứng dụng.

Biện pháp:

- Dùng prepared statement/parameterized query.
- Không nối chuỗi input vào SQL, filter, sort expression hoặc stored procedure command.
- Với identifier không thể parameterize như tên cột/bảng, dùng allowlist mapping.
- Tách runtime role khỏi DDL/admin role.
- Giới hạn quyền trên schema và object cần thiết.
- Kiểm tra authorization ở application layer và database layer khi phù hợp.
- Không trả raw SQL error, schema detail hoặc connection string cho client.
- Theo dõi query bất thường, bulk export và quyền truy cập tăng đột biến.

Stored procedure không tự động an toàn nếu bên trong ghép dynamic SQL. ORM cũng không bảo đảm mọi query đều được parameterize; rà soát raw query, migration script và reporting tool.

## 17. Multi-tenancy và phân tách dữ liệu

Managed database có thể dùng mô hình một database/schema cho nhiều tenant, database riêng cho từng tenant hoặc kết hợp. Lựa chọn ảnh hưởng đến mức cô lập, chi phí, vận hành và khả năng khôi phục.

Rà soát:

- Tenant được phân tách ở database, schema, table hay row level?
- Mọi query có áp dụng tenant context đúng không?
- Tenant ID có thể bị client thay đổi mà không được kiểm tra không?
- Connection pool có tái sử dụng session context sai giữa tenant không?
- Read replica, analytics và export có giữ phân tách tenant không?
- Backup/restore có thể khôi phục một tenant mà không ảnh hưởng tenant khác không?
- Operator/support có quyền cross-tenant được phê duyệt và audit không?
- Test suite có kiểm tra truy cập chéo tenant ở cả read và write không?

Row-level security có thể tăng bảo vệ nhưng cần xác minh policy áp dụng cho mọi role, view, function và connection context. Không giả định một điều kiện lọc trong ứng dụng đủ bảo vệ mọi đường truy cập trực tiếp.

## 18. Backup, snapshot và point-in-time recovery

Backup là một bản sao dữ liệu có giá trị cao. Snapshot có thể chứa toàn bộ dữ liệu và cấu trúc database; nếu quyền chia sẻ hoặc storage policy sai, dữ liệu có thể bị lộ ngoài phạm vi database chính.

Kiểm soát:

- Bật backup theo RPO/RTO và retention policy.
- Mã hóa backup bằng key phù hợp và giới hạn key usage.
- Giới hạn quyền tạo, đọc, copy, share, export và xóa snapshot.
- Tắt public snapshot/share nếu không có nhu cầu được phê duyệt.
- Tách quyền backup operator khỏi quyền query dữ liệu.
- Dùng account/project hoặc vault riêng để cô lập bản sao quan trọng nếu dịch vụ hỗ trợ.
- Bảo vệ backup khỏi xóa nhầm hoặc ransomware bằng immutability/retention lock khi phù hợp.
- Kiểm tra backup có bao gồm dữ liệu, log hoặc object liên quan cần thiết không.
- Thử restore định kỳ và xác minh dữ liệu sau phục hồi.
- Theo dõi backup failure, retention drift và snapshot chia sẻ ngoài tổ chức.

Backup thành công không đồng nghĩa restore thành công. Cần đo thời gian khôi phục, kiểm tra consistency, key availability, network/identity dependencies và quyền truy cập sau restore.

## 19. Replication, read replica và change data capture

Replica có thể tăng khả năng đọc, giảm tải primary hoặc phục vụ analytics/DR. Tuy nhiên, replica là một bản sao dữ liệu khác với endpoint chính và cần cùng mức kiểm soát về quyền, encryption, network và lifecycle.

Rà soát:

- Replica nằm ở region/account/network nào?
- Có cross-region hoặc cross-account replication không?
- Replication channel có TLS và identity riêng không?
- Read replica có thể nhận write hoặc promote thành primary theo ai?
- Có replication lag ảnh hưởng đến kiểm soát revoke hoặc consistency không?
- CDC/change stream có chứa dữ liệu nhạy cảm và ai có thể consume?
- Replica có cùng retention, audit và encryption policy không?
- Khi xóa database hoặc tenant, dữ liệu trên replica/stream được xử lý thế nào?
- Promotion/failover có cập nhật DNS, credentials và access policy không?

Không coi read replica là bản sao ít nhạy cảm hơn. Nó thường chứa cùng dữ liệu và có thể được truy vấn bởi công cụ analytics với phạm vi người dùng rộng hơn primary.

## 20. Import, export và data movement

Import/export có thể tạo đường đi dữ liệu ra khỏi database qua object storage, file transfer, data warehouse, notebook, ETL hoặc managed migration service.

Rủi ro:

- Export bucket/container có quyền public hoặc cross-account quá rộng.
- File dump chứa dữ liệu nhạy cảm được lưu lâu hơn dự kiến.
- Temporary credential hoặc signed URL bị lộ trong log.
- Data pipeline chạy bằng role có quyền đọc toàn bộ database.
- Import file không được xác minh, tạo dữ liệu sai hoặc kích hoạt SQL/command behavior.
- Snapshot copy sang region không đáp ứng residency.
- Tool migration lưu plaintext file trên disk hoặc workstation.

Kiểm soát:

- Phê duyệt mục đích, scope dữ liệu và đích đến trước export.
- Chỉ cấp quyền đọc các database/schema/table cần thiết.
- Mã hóa file, storage và kết nối.
- Dùng bucket private, policy theo role và thời hạn.
- Hạn chế thời gian tồn tại của file trung gian; cleanup sau job.
- Redact/tokenize dữ liệu khi chỉ cần test hoặc analytics.
- Ghi audit ai export, dữ liệu nào, đến đâu và lúc nào.
- Rà soát cross-region/cross-account policy.

## 21. Audit logging và monitoring

Managed database thường cung cấp nhiều loại log: connection/authentication, query/audit, engine error, slow query, administrative event và cloud control-plane audit. Không phải loại nào cũng bật mặc định hoặc có cùng retention.

Sự kiện cần quan sát:

- Authentication success/failure và principal.
- Role/grant/revoke, schema/table privilege change.
- DDL, extension install và parameter change.
- Query hoặc export bất thường theo account, volume, table hoặc thời gian.
- Snapshot create/copy/share/delete và restore.
- Public access, firewall, endpoint và network policy change.
- KMS key disable, policy change hoặc deletion schedule.
- Backup failure, restore event và replication lag.
- Control-plane API call và IAM role assumption.
- Database engine restart, failover, patch và version change.

Log nên được gửi đến nơi lưu tập trung có quyền truy cập riêng, retention phù hợp và khả năng chống sửa đổi. Tránh ghi raw query chứa dữ liệu nhạy cảm hoặc secret; dùng audit policy, parameter redaction và data masking khi dịch vụ hỗ trợ.

Alert nên dựa trên baseline và ngữ cảnh. Ví dụ, một lần export lớn từ principal ứng dụng vốn chỉ đọc một số bảng có thể đáng điều tra hơn một query lớn từ analytics role được phê duyệt.

## 22. High availability, failover và disaster recovery

Managed database có thể hỗ trợ multi-zone, automatic failover, replica promotion hoặc cross-region disaster recovery. Các tính năng này cần được cấu hình và kiểm thử, không chỉ bật theo mặc định.

Rà soát:

- RTO/RPO đã được business owner phê duyệt chưa?
- HA topology có bao phủ failure domain cần thiết không?
- Failover có đổi endpoint, DNS hoặc certificate behavior không?
- Ứng dụng có retry với backoff và xử lý transaction chưa hoàn tất không?
- Connection pool có loại bỏ connection cũ sau failover không?
- Backup/replica có đủ để khôi phục khi region hoặc account gặp sự cố không?
- Quy trình DR có phụ thuộc key, secret, IAM hoặc network ở cùng failure domain không?
- Có diễn tập failover/restore định kỳ và ghi lại thời gian thực tế không?
- Ai được phép promote replica hoặc thực hiện forced failover?

HA và backup giải quyết hai vấn đề khác nhau. Replication có thể sao chép cả thao tác xóa hoặc dữ liệu bị hỏng; backup/PITR cần thiết để phục hồi về trạng thái trước sự cố.

## 23. Connection pooling, proxy và serverless scaling

Serverless database hoặc ứng dụng autoscaling có thể tạo số lượng kết nối tăng đột biến. Connection pool/proxy giúp quản lý số kết nối, nhưng cũng trở thành thành phần có identity, endpoint và cấu hình riêng.

Rà soát:

- Max connections có phù hợp với giới hạn database và tải ứng dụng không?
- Pool có giới hạn theo service/tenant và đóng connection nhàn rỗi không?
- Transaction/session state có bị giữ lại qua lần tái sử dụng connection không?
- Session variable, role hoặc tenant context có được reset giữa các request không?
- Proxy có xác minh TLS và authentication với cả client lẫn database không?
- IAM token/password rotation có tương thích với connection pool không?
- Serverless scaling có tạo cost spike hoặc resource exhaustion không?
- Có rate limit và circuit breaker khi database quá tải không?

Đặc biệt kiểm tra connection reuse trong multi-tenant application. Nếu session context hoặc role không được reset, request tiếp theo có thể kế thừa trạng thái của tenant/principal trước.

## 24. Data exfiltration và egress control

Database có thể bị lạm dụng làm nguồn trích xuất dữ liệu qua query, export, replication, extension hoặc công cụ quản trị. Một số engine/managed service hỗ trợ chức năng gọi external endpoint hoặc truy cập object storage; cần kiểm soát theo nhu cầu.

Rà soát:

- Database có outbound network access không?
- Có extension, function hoặc integration cho phép gọi external service không?
- Export role có thể ghi ra bucket/account nào?
- Principal nào có thể tạo snapshot hoặc copy database?
- Query volume và bulk read có được giám sát không?
- Data warehouse, BI tool và notebook có quyền vượt nhu cầu không?
- Có thể exfiltrate qua logs, error messages hoặc query result cache không?
- Network egress và destination allowlist có áp dụng được không?

Không bật external integration chỉ để thuận tiện nếu không có owner và use case. Tách role cho export, giới hạn đích đến và ghi audit cho thao tác trích xuất dữ liệu quy mô lớn.

## 25. IaC, configuration drift và policy enforcement

Managed database thường được tạo và cập nhật qua Terraform, CloudFormation, Bicep, Pulumi, provider template hoặc API automation. Cấu hình thủ công có thể tạo drift giữa source of truth và runtime.

Biện pháp:

- Quản lý instance, network, IAM, encryption, backup, audit và parameter group bằng IaC khi phù hợp.
- Dùng policy-as-code để chặn public exposure, weak TLS, backup disabled hoặc thiếu encryption.
- Review thay đổi production và yêu cầu owner, mục đích, impact, rollback.
- Bảo vệ state file và pipeline credential; state có thể chứa secret hoặc resource metadata nhạy cảm.
- Phát hiện drift giữa desired state và runtime.
- Giới hạn console mutation và ghi nhận thay đổi khẩn cấp.
- Tự động gắn tag owner, environment, data classification và expiry.
- Kiểm tra orphan database, snapshot, replica và endpoint.
- Không dùng một module mặc định cho mọi loại database nếu policy khác nhau.

IaC không thay thế kiểm tra runtime. Một resource có thể được khai báo private nhưng bị thay đổi security group sau deploy; cần đối chiếu trạng thái thực tế và network path.

## 26. Thiết kế inventory cho managed database

Inventory cần mô tả database, endpoint và các bản sao dữ liệu. Có thể dùng một record chính cho instance/cluster rồi liên kết record con cho database/schema, replica, snapshot và consumer.

| Nhóm trường | Trường gợi ý | Mục đích |
|---|---|---|
| Định danh | DB ID, provider resource ID, cluster ID | Liên kết tài sản |
| Ownership | Business owner, technical owner, data owner | Giao trách nhiệm |
| Context | Application, environment, criticality, data classification | Đánh giá tác động |
| Engine | Product, edition, version, extension, maintenance window | Quản lý nền tảng |
| Network | Public/private, endpoint, port, subnet, firewall, private DNS | Đánh giá exposure |
| Consumers | Workload, BI, ETL, operator, proxy, source zone | Xác định đường truy cập |
| Identity | IAM principals, DB users, roles, auth method | Quản lý quyền |
| Secrets | Secret reference, rotation policy, certificate reference | Bảo vệ credential |
| Encryption | At-rest, in-transit, KMS key reference, key policy | Quản lý mã hóa |
| Data protection | Backup, PITR, retention, snapshot, replica, restore test | Quản lý phục hồi |
| Operations | Audit, monitoring, failover, patch status | Theo dõi vận hành |
| Control plane | Admin roles, IaC source, approval, drift status | Bảo vệ quản trị |
| Lifecycle | Active, deprecated, deletion date, exception | Quản lý vòng đời |
| Evidence | Config source, test date, observed_at, review date | Truy vết và độ mới |

Ví dụ bản ghi:

```yaml
database_id: orders-prod-primary
application: commerce-platform
environment: production
engine:
  family: relational
  product: managed-postgresql-compatible
  version: approved-supported-version
  maintenance_window: approved-window
data:
  classification: confidential
  residency: approved-region
network:
  exposure: private
  public_access: disabled
  port: 5432
  allowed_sources:
    - commerce-api-workload
    - approved-migration-runner
identity:
  application_role: orders_runtime
  migration_role: orders_migrator
  human_admin: federated_mfa
  shared_admin_credential: prohibited
encryption:
  at_rest: enabled
  in_transit: required
  key_reference: kms-orders-prod
backup:
  automated: enabled
  point_in_time_recovery: enabled
  retention_days: approved-policy
  restore_test_date: recorded-in-evidence
audit:
  authentication_events: enabled
  privilege_changes: enabled
  administrative_events: enabled
owner: commerce-data-platform
lifecycle_status: active
```

Các giá trị chỉ minh họa. Không lưu password, connection string, private key hoặc dữ liệu thực vào inventory; dùng reference đến secret manager, KMS và hệ thống IAM.

## 27. Kiểm thử managed database có phạm vi

Kiểm thử cần xác định account/project, database resource, endpoint, network source, principal, schema và loại thao tác được phép. Không thực hiện query phá hoại hoặc tải dữ liệu thật ngoài scope.

Kế hoạch nên ghi:

- Database ID, engine/version, environment và owner.
- Endpoint, port, network zone và source được phép.
- IAM principal và database role thử nghiệm.
- Database/schema/table trong phạm vi và dữ liệu giả lập.
- Kiểm tra control plane hay data plane; quyền thay đổi có được phép không.
- Giới hạn query rate, duration, row count và export size.
- Backup/restore test có môi trường đích riêng hay không.
- Các thao tác cấm, điều kiện dừng và người liên hệ.
- Log reference, config snapshot và cách xóa dữ liệu thử nghiệm.

Các bước xác minh an toàn:

1. Đối chiếu inventory với cấu hình runtime, IaC và provider console/API.
2. Xác minh public/private exposure, firewall, subnet, DNS và IPv4/IPv6.
3. Kiểm tra TLS và certificate validation từ workload thử nghiệm.
4. Xác minh IAM role, database user và quyền thực tế bằng principal thử nghiệm.
5. Kiểm tra runtime role không có DDL/admin/export permission ngoài nhu cầu.
6. Xác minh secret được lấy từ secret manager và rotation hoạt động theo quy trình.
7. Kiểm tra encryption at rest, in transit, backup và replica policy.
8. Kiểm tra snapshot/share/export permission và cross-account exposure.
9. Xác minh audit event được ghi và chuyển đến nơi lưu tập trung.
10. Thực hiện restore test bằng bản backup thử nghiệm vào môi trường cô lập.
11. Kiểm tra connection pool/session reset và tenant isolation nếu có.
12. Sau khắc phục, lặp lại test và cập nhật inventory.

Không chạy benchmark/flood, xóa dữ liệu, thay key, disable encryption, promote replica hoặc restore đè production trong một bài kiểm thử thông thường. Dùng bản sao thử nghiệm, dữ liệu giả lập và change window được phê duyệt cho các thao tác có tác động.

## 28. Ứng phó khi managed database có dấu hiệu compromise

Khi phát hiện credential lộ, query bất thường, public exposure hoặc snapshot chia sẻ sai, cần phối hợp giữa cloud control plane, database engine, network, secret manager và ứng dụng.

Quy trình xử lý:

1. Xác định database ID, account/project, endpoint, engine, owner và dữ liệu liên quan.
2. Bảo toàn audit log, control-plane event, connection metadata và network flow.
3. Xác định principal, source network, thời gian, query/export và thao tác quản trị bất thường.
4. Thu hẹp network access hoặc tạm chặn principal bị nghi ngờ theo quy trình ứng phó.
5. Rotate/revoke credential, token, certificate hoặc IAM session liên quan.
6. Kiểm tra snapshot, backup, replica, export bucket và share permission.
7. Đánh giá dữ liệu có thể đã bị đọc, sửa, xóa hoặc sao chép.
8. Nếu cần, khôi phục từ backup/PITR đã xác minh vào môi trường sạch.
9. Xác minh key, identity, network và application connection trước khi mở lại dịch vụ.
10. Cập nhật inventory, finding, owner, detection rule và bài học vận hành.

Không xóa database hoặc snapshot ngay khi phát hiện bất thường nếu chúng có thể cần cho điều tra. Thực hiện containment và bảo toàn bằng chứng theo incident response plan; mọi hành động ảnh hưởng production cần được điều phối với owner và người có thẩm quyền.

## 29. Ưu tiên rủi ro và chỉ số quản lý

Ưu tiên dựa trên độ nhạy cảm dữ liệu, khả năng tiếp cận mạng, quyền principal, mức độ công khai của bản sao và khả năng phục hồi.

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Data sensitivity | Database chứa dữ liệu nào và tác động nếu bị lộ? |
| Exposure | Có public endpoint, broad CIDR hoặc private path quá rộng không? |
| Identity | Runtime/admin/export roles có quyền vượt nhu cầu không? |
| Credential | Secret có tĩnh, dùng chung hoặc không rotation không? |
| Encryption | TLS, at-rest encryption và key policy có phù hợp không? |
| Copies | Snapshot, replica, backup và export có cùng mức bảo vệ không? |
| Engine | Version, extension và configuration có được hỗ trợ không? |
| Monitoring | Có audit và alert cho query/export/admin change không? |
| Recovery | Backup có restore được trong RTO/RPO đã cam kết không? |
| Confidence | Network, role và restore behavior đã được xác minh runtime chưa? |

Các trường hợp thường cần ưu tiên cao:

- Production database có public access hoặc firewall allow-all.
- Ứng dụng dùng superuser/shared credential hoặc role có quyền export rộng.
- Backup/snapshot public, cross-account hoặc không mã hóa theo policy.
- Audit không ghi nhận admin, role change, snapshot share hoặc export.
- KMS key có policy quá rộng hoặc có thể bị disable/xóa không kiểm soát.
- Engine hết hỗ trợ, extension không rõ owner hoặc patch bị trì hoãn.
- Restore chưa từng được kiểm thử hoặc key/secret phụ thuộc cùng failure domain.
- Read replica/analytics copy chứa dữ liệu nhạy cảm nhưng có quyền rộng hơn primary.

Chỉ số có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ database có owner và data classification | Đo độ bao phủ inventory |
| Tỷ lệ production DB không public access | Đo giảm network exposure |
| Tỷ lệ runtime identity theo least privilege | Đo chất lượng quyền |
| Tỷ lệ secret/certificate được rotation theo policy | Đo quản lý credential |
| Tỷ lệ database và backup được mã hóa | Đo encryption coverage |
| Số snapshot/export share ngoài policy | Phát hiện data copy exposure |
| Tỷ lệ DB có audit logging theo baseline | Đo khả năng truy vết |
| Tỷ lệ backup có restore test đạt yêu cầu | Đo khả năng phục hồi |
| Số DB engine/version hết hỗ trợ | Theo dõi dependency lifecycle |
| Thời gian xử lý finding nghiêm trọng | Đo hiệu quả remediation |

Mỗi chỉ số cần định nghĩa phạm vi, mẫu số, nguồn dữ liệu và chu kỳ. Không chỉ đo trạng thái cấu hình trong IaC; cần xác minh runtime, quyền thực tế và kết quả restore.

## 30. Ví dụ thực hành: rà soát managed relational database cho ứng dụng đơn hàng

Một ứng dụng đơn hàng chạy trên cloud sử dụng managed relational database. API workload kết nối đến database qua private endpoint; nhóm analytics đọc dữ liệu từ read replica; backup được lưu theo lịch. Trong quá trình inventory, nhóm phát hiện ứng dụng và migration job dùng chung một database account có quyền owner, firewall cho phép toàn bộ subnet ứng dụng và snapshot được copy sang một project khác mà không có owner rõ ràng.

| Quan sát | Rủi ro | Hướng xử lý |
|---|---|---|
| Runtime và migration dùng chung owner role | Compromise ứng dụng có thể thay schema hoặc dữ liệu rộng | Tách runtime role và migration role |
| Firewall cho cả subnet ứng dụng | Workload không liên quan có thể thử kết nối | Chỉ cho phép workload identity/network source cụ thể |
| Snapshot copy không owner | Dữ liệu có thể tồn tại ngoài phạm vi kiểm soát | Gắn owner, policy, encryption và retention |
| Read replica thiếu audit tương đương | Truy vấn analytics khó truy vết | Bật audit theo baseline và giới hạn consumer |
| Restore chưa được diễn tập | RTO/RPO chưa được xác minh | Thực hiện restore test trong môi trường cô lập |

Nhóm tạo role riêng cho runtime, migration và analytics; giới hạn network source; đưa snapshot copy vào quy trình phê duyệt; áp dụng key policy và retention; bật audit event; rồi diễn tập restore bằng dữ liệu thử nghiệm. Kiểm thử xác nhận runtime không có DDL/export permission, analytics chỉ đọc dataset được duyệt và snapshot không thể được chia sẻ ra ngoài policy. Inventory được cập nhật với endpoint, consumer, role, key, backup, replica và owner.

Ví dụ cho thấy private endpoint và managed backup không đủ nếu role quá rộng, network rule chung hoặc bản sao dữ liệu không có owner. Cần quản lý database như một tài sản dữ liệu cùng toàn bộ đường truy cập và bản sao của nó.

## 31. Sai lầm thường gặp

- **Cho rằng managed đồng nghĩa provider chịu toàn bộ bảo mật:** bỏ qua cấu hình, identity và dữ liệu thuộc trách nhiệm khách hàng.
- **Chỉ kiểm tra database endpoint:** bỏ sót control plane, backup, snapshot, replica và export.
- **Coi private endpoint là authorization:** workload có network path vẫn cần xác thực và quyền.
- **Dùng superuser cho ứng dụng:** tăng tác động khi application credential bị lộ.
- **Dùng chung credential giữa runtime và migration:** khó giới hạn và truy vết thao tác.
- **Mã hóa primary nhưng quên backup/export:** bản sao dữ liệu có thể yếu hơn nguồn.
- **Tin encryption at rest ngăn mọi data theft:** principal hợp lệ vẫn có thể query hoặc export.
- **Không xác minh certificate:** TLS có thể được mã hóa nhưng không xác thực đúng endpoint.
- **Cho phép public snapshot hoặc share rộng:** tạo đường truy cập ngoài database chính.
- **Bật replica mà không kiểm kê consumer:** mở rộng số bản sao và đường truy cập dữ liệu.
- **Không kiểm thử restore:** backup có thể không dùng được khi cần.
- **Tin IaC mà không kiểm tra runtime:** drift có thể mở public access hoặc đổi role.
- **Không kiểm soát extension và external integration:** database có thể có quyền ngoài dự kiến.
- **Không audit export và role changes:** bỏ sót dấu hiệu exfiltration hoặc privilege escalation.
- **Không reset connection state:** connection pool có thể giữ tenant/session context giữa request.

## 32. Checklist quản lý managed database

- [ ] Đã kiểm kê database, cluster, endpoint, engine/version, owner và data classification.
- [ ] Đã xác định shared responsibility theo đúng dịch vụ và sản phẩm.
- [ ] Control plane và data plane có identity/policy riêng.
- [ ] Public access tắt nếu không cần; firewall chỉ cho phép nguồn và port cụ thể.
- [ ] Private endpoint, DNS, peering, route và IPv4/IPv6 được rà soát.
- [ ] Runtime, migration, analytics, backup và admin identity được tách riêng.
- [ ] Database role tuân theo least privilege; không dùng shared superuser.
- [ ] Secret được lưu trong secret manager, giới hạn truy cập và rotation.
- [ ] TLS được yêu cầu và client xác minh certificate/hostname.
- [ ] Encryption at rest áp dụng cho database, snapshot, backup và replica theo policy.
- [ ] KMS key policy, rotation, disable và deletion được kiểm soát.
- [ ] Engine/version được hỗ trợ; extension và parameter có owner.
- [ ] SQL query dùng parameterization và raw dynamic SQL được rà soát.
- [ ] Multi-tenant isolation được kiểm tra cả ứng dụng lẫn database policy.
- [ ] Backup/PITR có retention, encryption, isolation và restore test.
- [ ] Replica/CDC có network, identity, audit và lifecycle policy.
- [ ] Import/export có scope, destination allowlist, encryption và audit.
- [ ] Audit log bao phủ authentication, privilege, query/export và control-plane changes.
- [ ] HA/failover/DR được diễn tập theo RTO/RPO.
- [ ] Connection pool/proxy reset session state và giới hạn connection.
- [ ] IaC, policy-as-code, drift detection và approval bao phủ cấu hình quan trọng.
- [ ] Kiểm thử có scope, dữ liệu giả lập, giới hạn query và điều kiện dừng.
- [ ] Incident response bao gồm credential, key, snapshot, replica và export.
- [ ] Inventory có evidence, review date, exception và lifecycle status.

Managed database là tài sản cloud chứa dữ liệu và có nhiều đường truy cập qua network, identity, control plane, backup, replica và export. Khi tổ chức quản lý rõ shared responsibility, giới hạn endpoint và role, bảo vệ secret/key, giám sát data movement và kiểm thử restore, attack surface của database sẽ được kiểm soát xuyên suốt từ cấu hình dịch vụ đến dữ liệu và các bản sao.
