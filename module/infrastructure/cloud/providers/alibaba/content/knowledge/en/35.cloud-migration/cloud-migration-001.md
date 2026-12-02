# Khảo sát ứng dụng, dependency và hạ tầng hiện tại

> **Chương:** Di chuyển hệ thống lên Alibaba Cloud  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Bối cảnh:** Tìm hiểu cách xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản/RAM, VPC, ECS, OSS, RDS đến container, serverless và tích hợp sự kiện; bảo đảm an toàn, mở rộng, giám sát và kiểm soát chi phí.

## 1. Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt **khảo sát (discovery)**, **đánh giá (assessment)** và **lập kế hoạch di chuyển (migration planning)**; tránh bắt đầu bằng lựa chọn loại ECS khi chưa hiểu ứng dụng.
2. Tạo **danh mục ứng dụng và tài sản hạ tầng** bao gồm owner, mục đích, vòng đời, SLA, cấu hình kỹ thuật, chi phí và dữ liệu đang nắm giữ.
3. Vẽ và kiểm chứng **bản đồ dependency** giữa client, DNS, load balancer, ứng dụng, database, cache, file, message queue, API bên ngoài, IAM và hệ thống giám sát.
4. Thu thập **đường truyền, băng thông, latency, peak load, dung lượng, IOPS và tốc độ tăng trưởng** từ dữ liệu sử dụng thực thay vì suy đoán bằng cấu hình máy chủ.
5. Đánh giá **OS/JDK/framework/driver, giấy phép, bảo mật, data residency, backup/DR, RPO/RTO** và các điểm không tương thích trước khi chọn dịch vụ đích.
6. Biết vai trò và giới hạn của **Alibaba Cloud Migration Hub (CMH)**, **Server Migration Center (SMC)**, **Data Transmission Service (DTS)** và các phương án kết nối hybrid.
7. Ước lượng sơ bộ **độ khó di chuyển, downtime, chi phí, băng thông và thứ tự các migration waves**, nêu rõ giả định chưa được xác minh.
8. Lập bộ hồ sơ đầu ra đủ rõ để người khác thiết kế phương án rehost, replatform, refactor hoặc giữ nguyên workload.

**Tình huống xuyên suốt:** Một doanh nghiệp thương mại điện tử đang vận hành ứng dụng bán hàng tại trung tâm dữ liệu riêng. Backend Spring Boot chạy trên máy ảo Linux, truy cập MySQL, Redis, NFS; phía ngoài có reverse proxy, DNS và chứng chỉ TLS. Đồng thời hệ thống dùng cổng thanh toán, dịch vụ SMS và job báo cáo. Doanh nghiệp muốn chuyển phần lớn workload sang Alibaba Cloud ECS/ACK, RDS, OSS/NAS và các dịch vụ quản lý. **Trước khi di chuyển, nhóm phải biết chính xác đang có những gì, phụ thuộc vào ai, dữ liệu nằm ở đâu và điều gì sẽ hỏng khi một thành phần đổi IP hoặc ngừng hoạt động.**

## 2. Vì sao khảo sát quyết định thành bại của cloud migration?

Một dự án cloud migration không đơn thuần là sao chép máy ảo. Tài nguyên đích có thể hoạt động tốt về mặt CPU/RAM nhưng ứng dụng vẫn lỗi vì:

- Máy đã chuyển sang VPC mới nhưng kết nối đến cơ sở dữ liệu tại chỗ bị chặn bởi firewall hoặc DNS.
- Hệ thống order gọi API thanh toán theo **IP allowlist** cũ; sau cutover NAT/EIP mới khiến callback thất bại.
- Ứng dụng có thư mục upload nằm trên **NFS mount** mà nhóm tưởng chỉ chứa cache tạm.
- Một cron job ban đêm cập nhật tồn kho trực tiếp vào database; chỉ khảo sát traffic giờ hành chính không phát hiện.
- Tham số **timezone, locale, character set, MySQL version, driver JDBC hoặc TLS** khác môi trường cũ.
- Chỉ đo CPU trung bình thấp rồi chọn ECS quá nhỏ, bỏ qua p99 latency vào giờ khuyến mại.
- Hạ tầng có bản backup nhưng chưa thử restore; migration yêu cầu rollback mà không thể khôi phục dữ liệu về trước khi đổi.
- Một API bên ngoài có quota hoặc giấy phép gắn MAC address/server hostname, không thể chuyển nguyên trạng.

**Nguyên tắc:** Thu thập bằng chứng trước khi đặt giả định. Một danh sách máy chủ không tự tạo thành **bản đồ ứng dụng**; một biểu đồ CPU cũng không tự chứng minh **sizing** hoặc mục tiêu RTO.

### 2.1. Discovery, assessment và planning khác nhau

| Hoạt động | Câu hỏi | Đầu ra |
| --- | --- | --- |
| **Discovery** | Có những hệ thống/tài nguyên nào, cấu hình ra sao, kết nối với nhau thế nào? | Asset inventory, application catalogue, dependency map, data flow |
| **Assessment** | Cái gì tương thích, rủi ro, mục tiêu nghiệp vụ và chi phí thế nào? | Readiness score, gap list, BIA/RPO/RTO, sơ bộ TCO |
| **Planning** | Di chuyển theo phương án nào, thứ tự nào và khi nào? | Migration waves, landing-zone requirements, runbook, cutover/rollback |
| **Execution** | Sao chép server/dữ liệu, cấu hình dịch vụ đích và thử nghiệm? | SMC/DTS tasks, infrastructure, test results |
| **Validation** | Chạy đúng nghiệp vụ và có thể hỗ trợ/khôi phục sau chuyển không? | Smoke/E2E, hiệu năng, dữ liệu đối soát, monitoring, acceptance |

Bài này tập trung **ba hoạt động đầu**, đặc biệt discovery. Không triển khai ngay production chỉ vì một công cụ tự động đã liệt kê đủ số máy.

## 3. Định nghĩa phạm vi khảo sát và người chịu trách nhiệm

Trước khi chạy script/agent, cần có một **discovery charter** ghi rõ:

- **In-scope:** hệ thống nào, môi trường prod/staging/dev, data center, account/cloud, địa điểm, khoảng thời gian khảo sát.
- **Out-of-scope:** hệ thống không liên quan, máy cá nhân, mạng nhạy cảm hoặc các nguồn chưa có quyền.
- **Business sponsor:** người chịu trách nhiệm mục tiêu, ngân sách và quyết định chấp nhận rủi ro.
- **Application owner:** xác nhận luồng nghiệp vụ, lịch cao điểm, phụ thuộc và yêu cầu chất lượng.
- **Infrastructure/network owner:** cho phép thu thập cấu hình host, mạng, firewall, DNS và flow logs.
- **Database/data owner:** chịu trách nhiệm schema, dữ liệu, phân loại, PITR, RPO và yêu cầu vị trí lưu.
- **Security/legal/compliance:** phê duyệt công cụ thu thập, nơi lưu inventory và dữ liệu cá nhân.
- **Migration architect/PM:** chuẩn hóa inventory, nhận diện gap, ưu tiên và quản lý issue.
- **Change approver:** phê duyệt mọi thao tác ngoài read-only, đặc biệt agent, scan và test tác động.

### 3.1. Đầu vào tối thiểu của một đợt khảo sát

| Nguồn | Dữ liệu cần lấy | Giới hạn |
| --- | --- | --- |
| CMDB / asset register | Host, IP, owner, ứng dụng | Có thể cũ, trùng hoặc thiếu |
| Hypervisor / cloud inventory | VM, CPU, disk, network, image | Không tự cho biết nghiệp vụ |
| Monitoring / APM | CPU, RAM, QPS, DB latency, errors | Phụ thuộc thời gian lưu và instrumentation |
| Load balancer / reverse proxy | Virtual host, backend pool, TLS, health checks | Thiếu call đến dịch vụ nội bộ |
| Firewall / flow logs | Source/destination, protocol, byte count | Không thấy ý nghĩa nghiệp vụ hoặc dữ liệu mã hóa |
| DNS / PKI | Zone, TTL, certificates, ownership | Record có thể còn nhưng không còn sử dụng |
| Database / storage | Engine, size, tables, IOPS, backup | Không được xuất dữ liệu nhạy cảm tùy ý |
| CI/CD / config repository | Runtime, image, secret references | Secrets cần quản lý riêng |
| Phỏng vấn team | Job đêm, SLA, khớp nối thủ công, nhà cung cấp | Cần bằng chứng đối chiếu |

**Nên khảo sát qua ít nhất một chu kỳ nghiệp vụ đầy đủ.** Nếu doanh nghiệp có trả lương cuối tháng, flash sale theo tuần hoặc batch quý, quan sát vài giờ sẽ bỏ sót dependency theo thời gian.

## 4. Sản phẩm đầu ra: không chỉ là file danh sách máy

Một bộ hồ sơ khảo sát đủ dùng tối thiểu có:

1. **Application catalogue**: ứng dụng, business owner, chức năng, criticality, runtime, vòng đời.
2. **Infrastructure inventory**: physical/VM/container, OS, CPU/RAM, storage, network, địa điểm.
3. **Dependency graph**: thành phần nào gọi tới thành phần nào, protocol/port, direction, tính chất đồng bộ.
4. **Data inventory/flow**: dataset, owner, phân loại, nơi lưu và bản sao, retention.
5. **Performance baseline**: peak, trung bình, p95/p99, storage throughput/IOPS, tăng trưởng.
6. **Security/compliance baseline**: danh tính, network, TLS, KMS/secret, audit, điều kiện vị trí dữ liệu.
7. **Availability/recovery requirements**: SLA/SLO, RPO/RTO, blackout window và kế hoạch rollback.
8. **Readiness/risks log**: blocker, giả định, confidence, chủ xử lý và thời hạn.
9. **Migration grouping/wave proposal**: nhóm phụ thuộc phải chuyển cùng, thứ tự thử nghiệm và điểm cutover.
10. **Cost/sizing assumptions**: số đo nguồn, dịch vụ đích dự kiến, phí chuyển dữ liệu, vận hành kép.

### 4.1. Ghi chất lượng thông tin

Đừng chỉ ghi “port 3306 đang dùng”. Mỗi phát hiện nên có:

| Trường | Ví dụ |
| --- | --- |
| `fact_id` | `DEP-022` |
| `finding` | `shop-api → mysql-prod TCP/3306` |
| `evidence_source` | `APM trace + flow logs` |
| `observed_window` | `7 ngày, có giờ cao điểm cuối tuần` |
| `confidence` | `high / medium / low` |
| `verified_by` | `app-owner + DBA` |
| `last_verified` | `2026-11-29` |
| `action` | `Cần xác nhận DNS và quyền VPC trước cutover` |

**Không biết** không có nghĩa **không tồn tại**. Những dependency không nhìn thấy phải được ghi thành **unknown / unverified** và trở thành điều kiện kiểm tra trước migration.

## 5. Khảo sát danh mục ứng dụng (application catalogue)

Application là đơn vị nghiệp vụ và vận hành; **một application có thể chạy trên nhiều server**, ngược lại **một server có thể lưu nhiều application**.

### 5.1. Trường dữ liệu cần thu thập

| Nhóm | Câu hỏi quan trọng |
| --- | --- |
| Nhận diện | App ID, tên, môi trường, mô tả, domain/URL, owner, đội vận hành |
| Giá trị nghiệp vụ | Chức năng gì? Gián đoạn ảnh hưởng doanh thu, người dùng hay tuân thủ? |
| Kiến trúc | Monolith/microservices, sync/async, stateful/stateless, batch/realtime |
| Runtime | Java/JDK/Spring Boot, Tomcat/Nginx, Docker/Kubernetes, .NET/Python |
| Mã nguồn | Có repository, build script, CI/CD và artifact tái tạo được không? |
| Chạy nền | Cron, scheduler, Windows Task Scheduler, queue consumer, daemon |
| Lưu trữ | Database, file, cache, object, shared drive, local disk |
| Network | Domain, ingress, egress, đối tác/API, DNS, firewall, TLS |
| Bảo mật | SSO/LDAP/AD, user/role, secrets, certificates, compliance |
| Khả dụng | SLO/SLA, critical path, backup, RPO/RTO và thời gian bảo trì |
| Chuyển đổi | License, EOL, unsupported modules, dependency ngoại vi |
| Readiness | Mức sẵn sàng, blocker và quyết định sơ bộ |

**Không được suy rằng service có log/metrics thì service đó đã có owner hoặc mã nguồn được quản lý.** Các ứng dụng “shadow IT” hoặc script chạy trên một VM thường là rủi ro migration cao.

### 5.2. Catalogue ví dụ

| App ID | Vai trò | Runtime | Criticality | Data owner | Đề xuất nhóm khảo sát |
| --- | --- | --- | --- | --- | --- |
| `SHOP-WEB` | Giao diện khách hàng | Nginx + web assets | High | E-commerce | Frontend |
| `SHOP-API` | Đặt hàng/checkout | Spring Boot JDK 17 | Critical | Commerce | Transaction core |
| `PAY-ADAPTER` | Tích hợp thanh toán | Java worker | Critical | Finance | External integration |
| `STOCK-JOB` | Đồng bộ tồn kho | Cron + Python | High | Warehouse | Batch |
| `REPORTING` | Báo cáo kinh doanh | SQL + ETL | Medium | Analytics | Data/BI |
| `NOTIFY` | Email/SMS | Worker + queue | Medium | Customer ops | Async integration |

**Các giá trị chỉ để học**, không phản ánh một hệ thống đang tồn tại. Ưu tiên đánh giá **critical business journey** như đặt hàng thành công hơn là xếp loại chỉ theo tên ứng dụng.

## 6. Khảo sát máy chủ, hệ điều hành và runtime

Đối với mỗi host/VM, ghi:

- **ID và vị trí:** asset tag, hostname, địa chỉ IP, data center, rack/cluster/VMware host, cloud account/region.
- **OS/kernel/architecture:** Linux distro và version, Windows build, x86_64/aarch64, secure boot, BIOS/UEFI.
- **Capacity:** vCPU, RAM, GPU nếu có, NUMA, memory pressure và swap.
- **Disk:** system/data disks, filesystem, mount points, LVM/RAID, encryption, shared/NFS volumes.
- **Network:** NIC/VLAN, subnet/CIDR, default route, static routes, interface bonding, public/private IP.
- **Software:** JDK, Nginx, Java service, middleware, backup agent, monitoring, EDR, cron.
- **Vận hành:** reboot dependency, startup order, service account, SSH/RDP, patch window.
- **Compatibility:** EOL OS, legacy driver, hardcoded device path, privileged container, machine-bound license.

### 6.1. Vì sao cấu hình hiện tại không đủ để chọn ECS?

Máy nguồn 16 vCPU/64 GiB có thể chỉ dùng 5% CPU nhiều ngày nhưng vẫn cần RAM lớn cho cache hoặc bùng tải 10 phút; ngược lại 4 vCPU có thể CPU 95% do một tiến trình thừa. **Sizing** cần số đo p95/p99, CPU steal, RSS, disk IO, queue length, connection pool và tăng trưởng.

| Tình trạng nguồn | Rủi ro chuyển đổi |
| --- | --- |
| OS/JDK hết support | Không có bản vá; có thể cần nâng OS trước/sau migration |
| CPU x86 nhưng đích ARM | Binary native/JNI và dependency không tương thích |
| App dùng IP/hostname hardcode | Đổi VPC/route làm hỏng kết nối |
| Root filesystem chứa upload | Mất dữ liệu nếu chỉ đóng gói container image |
| Database nằm cùng server app | Phải tách transaction/backup/IO và di chuyển dữ liệu riêng |
| NFS với POSIX locking đặc thù | Cần kiểm tra NAS/protocol và semantics |
| USB dongle/license bound to MAC | Có thể không hỗ trợ chuyển nguyên trạng |
| Kernel module hoặc appliance chuyên dụng | Có thể phải giữ tại chỗ hoặc thay giải pháp |

### 6.2. Tự hỏi trước khi rehost

- Máy nguồn có loại OS/kernels được SMC và ECS hỗ trợ không?
- Có dữ liệu hoặc thiết bị **không được snapshot/copy** theo quy định?
- Source server phải liên lạc qua network nào với SMC và instance tạm?
- Dung lượng system/data disks có phù hợp với đích và quota không?
- Sau khi di chuyển, có cần tái đăng ký license, agent, hostname hoặc TLS cert?
- Nếu server đang chạy DB, có nên dùng **DTS để di chuyển riêng dữ liệu** và chuẩn hóa dịch vụ đích thay vì chỉ copy toàn máy?

## 7. Khảo sát dependency: từ sơ đồ suy đoán đến đồ thị có bằng chứng

Dependency là **một quan hệ có hướng giữa hai thành phần**, có thể là kết nối runtime, cấu hình khởi động, dữ liệu hoặc tác vụ vận hành.

### 7.1. Các loại dependency cần phân biệt

| Loại | Ví dụ | Hậu quả nếu bỏ sót |
| --- | --- | --- |
| **Runtime synchronous** | Shop API → MySQL qua TCP/3306 | Checkout timeout khi DB unreachable |
| **Runtime asynchronous** | Shop API → MQ → email worker | Đơn được tạo nhưng không gửi thông báo |
| **Startup dependency** | App đọc Vault/Config/LDAP lúc boot | Pod/VM không khởi động dù DB sẵn |
| **Data dependency** | RDS row tham chiếu ảnh trên NFS | Record có nhưng file mất |
| **External dependency** | Gateway thanh toán / SMS / shipping | IP allowlist hoặc callback thất bại |
| **Identity/security** | AD/LDAP, SSO, certificate authority | User không đăng nhập được |
| **Scheduling** | Cron đồng bộ kho lúc 02:00 | Dữ liệu kho sai vào sáng hôm sau |
| **Operational** | Monitoring, backup, log collector | Ứng dụng chạy nhưng không quan sát/khôi phục được |
| **Administrative** | Licensing server, DNS/DHCP/NTP | Lỗi chỉ xảy ra sau reboot/gia hạn |
| **Shared infrastructure** | Shared NAS, Redis, proxy, firewall | Chuyển một ứng dụng ảnh hưởng nhiều đội |

### 7.2. Đồ thị giả định của ứng dụng shop

~~~mermaid
flowchart LR
    U["Khách hàng"] --> DNS["DNS/CDN/TLS"]
    DNS --> LB["Reverse proxy / Load balancer"]
    LB --> WEB["Shop Web"]
    WEB --> API["Shop API - Spring Boot"]
    API --> DB["MySQL orders"]
    API --> CACHE["Redis cache"]
    API --> FILE["NFS uploads"]
    API --> PAY["Cổng thanh toán bên ngoài"]
    PAY -. "Webhook/callback" .-> API
    API --> MQ["Queue"]
    MQ --> NOTIFY["Notification worker"]
    STOCK["Nightly stock job"] --> DB
    API --> AUTH["SSO / identity provider"]
    API --> LOG["APM / log aggregator"]
    FILE --> BACKUP["Backup service"]
    DB --> BACKUP
~~~

**Sơ đồ là giả định để học.** Mỗi đường phải được **phát hiện và kiểm chứng** bởi cấu hình/APM/flow logs và owner. Ví dụ luồng webhook **từ bên ngoài vào** không xuất hiện nếu chỉ đo outbound connections trên server API.

### 7.3. Mô tả mỗi cạnh dependency

~~~yaml
# Mẫu inventory nội bộ, không phải API Alibaba Cloud.
dependency_id: DEP-SHOP-API-DB-01
source: SHOP-API
destination: ORDERS-MYSQL
direction: outbound
kind: synchronous
protocol: TCP
destination_port: 3306
name_resolution: "db-orders.internal.example"
auth_method: "DB service account + TLS"
frequency: "Every checkout request"
critical_path: true
availability_requirement: "DB failure blocks new orders"
observed_from:
  - "APM trace"
  - "service configuration review"
  - "firewall session log"
confidence: high
owner: "database-platform"
migration_action: "Validate VPC route, DNS and RDS credentials"
~~~

Đây chỉ là **template dữ liệu kiểm kê**. Không chép password, connection string đầy đủ có secret hoặc access token vào YAML.

### 7.4. Không được nhầm dependency “đang kết nối” với “bắt buộc”

- Một endpoint được gọi ít lần có thể **cực kỳ quan trọng**, ví dụ hoàn tiền cuối ngày.
- Một kết nối TCP mở lâu có thể chỉ dùng **health check** hoặc dữ liệu thử.
- Một dependency có thể thay bằng **queue/batch**; nhưng phải có phân tích nghiệp vụ trước khi quyết định tách.
- Không thấy kết nối trong 24 giờ **không có nghĩa được xóa**, vì scheduler có thể chạy hàng tuần/tháng.

## 8. Thu thập dependency từ nhiều nguồn và gắn confidence

### 8.1. Bốn lớp quan sát

1. **Documentation/owner interview:** tài liệu sơ đồ, hợp đồng API, job schedule.
2. **Configuration inspection:** application.yml, JDBC URL đã che secret, DNS, service discovery, Nginx upstream, Env/ConfigMap, cron.
3. **Runtime telemetry:** APM distributed traces, service mesh metrics, database sessions, queue lag, log correlation IDs.
4. **Network evidence:** flow logs, firewall rules/hits, LB access logs, DNS query logs và bảng kết nối.

**Ghép các nguồn:** Flow logs cho biết `10.0.1.10 → 10.0.2.30:3306`, nhưng không cho biết đây là đơn hàng hay báo cáo; APM cho biết service/operation nhưng có thể thiếu tác vụ không được instrument. Owner phỏng vấn giúp bổ sung lịch và ràng buộc chính sách.

### 8.2. Gắn trọng số bằng chứng

| Confidence | Tiêu chí gợi ý | Hành động |
| --- | --- | --- |
| **High** | Đã thấy traffic và được owner xác minh hoặc có runbook test | Đưa vào dependency map chính |
| **Medium** | Có config hoặc thấy traffic nhưng chưa xác minh mục đích | Cần test/owner review |
| **Low** | Chỉ ghi trong tài liệu cũ hoặc suy đoán | Không xóa; mở issue cần xác minh |
| **Unknown** | Thiếu telemetry hoặc thiếu quyền quan sát | Ghi rõ blocker/phạm vi mù |

**Không tự động hóa quyết định tắt hệ thống từ confidence thấp.** Khảo sát giúp giảm bất định chứ không loại bỏ hoàn toàn sự cố.

### 8.3. Phát hiện phụ thuộc theo thời gian

Một ứng dụng có thể:

- Truy vấn Redis hầu như liên tục.
- Tạo báo cáo PDF 01:00 hằng ngày.
- Đồng bộ nhân sự từ AD vào cuối tuần.
- Kết nối hệ thống thuế/đối soát một lần cuối tháng.
- Truy cập kho lưu trữ lạnh chỉ khi có incident.

Vì vậy đo ít nhất **chu kỳ lưu lượng và batch quan trọng**; nếu không đủ thời gian, đánh dấu **chưa quan sát được** và bổ sung bằng cấu hình/phỏng vấn.

## 9. Khảo sát mạng, DNS và đường kết nối hybrid

Một kiến trúc di chuyển có thể chạy **đồng thời ở data center cũ và Alibaba Cloud** trong một giai đoạn. Đây là lúc network dependency thường gây lỗi.

### 9.1. Danh mục mạng cần có

| Hạng mục | Thuộc tính cần ghi |
| --- | --- |
| VLAN/subnet | CIDR, gateway, VLAN ID, segment/zone |
| IP và route | Private/public IP, NAT, default/static routes, overlapping CIDR |
| Firewall | Source/destination/protocol/port, allow/deny, owner, last hit |
| Load balancer | VIP, upstream, session affinity, health endpoint, timeouts |
| DNS | Zone, CNAME/A/AAAA/SRV, split-horizon, TTL, delegation |
| TLS/PKI | Cert issuer, expiry, SNI, trust store, mTLS, client cert |
| Egress | Public IP, proxy, partner allowlist, NAT policy |
| Ingress | Domain, WAF/CDN, webhook/callback, inbound source |
| Hybrid connectivity | VPN, Express Connect, redundancy, encryption, bandwidth |
| Monitoring | NetFlow/VPC flow logs, firewall logs, DNS query logs |

### 9.2. CIDR overlap là blocker thật

Nếu on-prem có `10.10.0.0/16` và Alibaba VPC cũng sử dụng `10.10.0.0/16`, định tuyến hai bên có thể mơ hồ. **Không tạo VPC theo CIDR mặc định khi chưa khảo sát mạng nguồn và future peering/route.**

Alibaba Cloud cho phép kết nối data center vào VPC bằng **VPN Gateway (IPsec)** hoặc **Express Connect**; với nhiều VPC có thể cân nhắc CEN/Transit Router. Việc chọn kết nối phụ thuộc quy mô, mã hóa, latency, băng thông, dự phòng, region và phí. Trước khi thiết kế, kiểm tra **non-overlapping CIDR và đường đi hai chiều**.

~~~mermaid
flowchart LR
    DC["Data Center 10.10.0.0/16"] --> ROUTER["Firewall / VPN hoặc Express Connect"]
    ROUTER --> VPC["Alibaba VPC 10.30.0.0/16"]
    VPC --> APP["ECS/ACK target"]
    APP --> DB["RDS private endpoint"]
    DC -. "DTS/SMC migration traffic theo đường được phê duyệt" .-> VPC
~~~

**Không giả định VPN miễn phí hoặc luôn nhanh hơn Internet công cộng.** Phải đo băng thông/RTT/loss và tính phí hai đầu; với đường chuyên dụng cần kiểm tra thời gian cung cấp, hợp đồng carrier và dự phòng.

### 9.3. DNS cutover và IP allowlist

- Ghi mọi hostname/public endpoint của ứng dụng và dịch vụ bên ngoài.
- Kiểm tra TTL hiện hành, cache ở client/ISP, DNS split-horizon và certificate.
- Lập danh sách đối tác chỉ cho phép **egress IP nguồn**; cần đăng ký IP NAT/EIP đích trước khi chuyển.
- Kiểm tra webhook/callback từ cổng thanh toán tới domain ứng dụng.
- Không giảm TTL quá muộn rồi kỳ vọng **mọi resolver** lập tức dùng bản mới.
- Khi rollback, kiểm tra DNS/session còn trỏ vào hệ thống mới và vấn đề ghi dữ liệu kép.

**Mốc cutover** không chỉ là đổi A record: đó là sự phối hợp **traffic, data writer, secret, firewall, DB state và monitoring**.

## 10. Khảo sát cơ sở dữ liệu và lưu trữ trước khi chọn RDS/OSS/NAS

### 10.1. Database inventory

| Nhóm | Nội dung |
| --- | --- |
| Engine & version | MySQL/PostgreSQL/SQL Server/Oracle, minor version, EOL |
| Charset/collation | UTF8/utf8mb4, case sensitivity, sorting |
| Schema objects | Tables/views/triggers/stored procedures/functions/events |
| Constraints | PK/FK, unique/index, partition, generated columns |
| Capacity | Data + indexes + logs, size theo bảng, tốc độ tăng |
| Workload | QPS/TPS, slow queries, connections, IOPS/latency, peak |
| HA/DR | Primary-replica, backup schedule, PITR, RPO/RTO |
| Integration | ETL, CDC, binlog readers, BI, batch jobs, read replica |
| Security | DB users/roles, TLS, encryption, data classification |
| Migration readiness | Supported source/target, schema incompatibility, downtime budget |

**Dữ liệu DB không chỉ là bảng.** Nếu hệ thống dùng trigger/event để cập nhật số liệu, di chuyển schema và records nhưng bỏ trigger có thể tạo lỗi logic. Cần xác định users/privileges, scheduler, replication configuration, timezone và transaction isolation.

### 10.2. Lựa chọn dịch vụ đích ban đầu

| Nguồn | Lựa chọn Alibaba Cloud cần đánh giá | Câu hỏi chốt |
| --- | --- | --- |
| MySQL/PostgreSQL trên VM | ApsaraDB RDS hoặc PolarDB phù hợp | Engine/version/extension/SQL compatibility |
| Redis tự quản | Tair (Redis OSS-compatible) | Data structures, persistence, eviction, replication |
| NFS shared files | File Storage NAS | POSIX/NFS semantics, locks, ACL, throughput |
| Object/media files | OSS | ACL, metadata, lifecycle, consistency và access pattern |
| Local block disk | ECS cloud disks/ESSD | IOPS, throughput, snapshots, volume attachment |
| Search index | Managed search/Elasticsearch theo khả năng | Version, plugins, index rebuild, query compatibility |
| Logs | Simple Log Service (SLS) | PII/secret masking, retention, ingestion |
| Queue | Simple Message Queue hoặc MQ phù hợp | Delivery semantics, idempotency, retry/dead-letter |

Đây **không phải bản ánh xạ one-to-one mặc định**: một số phần mềm độc quyền/extension có thể yêu cầu chạy trên ECS hoặc giữ tại chỗ. Khảo sát hỗ trợ quyết định, không áp đặt ngay giải pháp.

### 10.3. SMC khác DTS

- **Server Migration Center (SMC)** chủ yếu di chuyển **server/OS và disk**, cho nguồn vật lý, VM hoặc cloud khác. Đích có thể là ECS instance hoặc custom ECS image theo kịch bản.
- **Data Transmission Service (DTS)** dùng cho **cơ sở dữ liệu**, hỗ trợ các cặp nguồn/đích được công bố; có thể chọn schema/full/incremental migration và verification phù hợp.
- Một VM chứa MySQL có thể cần **SMC cho OS/app** và **DTS cho database** nếu muốn chuyển sang RDS managed.
- **SMC migration thành công không chứng minh database transaction, scheduler hoặc tích hợp đã tương thích** với kiến trúc đích.
- **DTS không tự chuyển mọi database account/privilege, stored object hoặc data type** trong mọi cấu hình; cần đọc tài liệu chính xác cặp engine/version.

### 10.4. Data consistency là acceptance criterion

Dự án nên định nghĩa:

- Số lượng record/tập dữ liệu được di chuyển, exceptions, schema differences.
- Full/incremental sync lag, vị trí binlog/LSN nếu phù hợp.
- Checksum hoặc data verification theo nguồn, không chỉ so row count.
- Transaction không bị **dual-write**, thiếu event hoặc xử lý lặp sau cutover.
- Dữ liệu OSS/NAS đi kèm reference trong DB phải tồn tại và đúng version.
- Điểm dừng ghi cũ, xác định writer authority tại từng giai đoạn.

Tài liệu DTS có **full/schema/incremental verification** theo khả năng và **điều kiện**; chẳng hạn một số kiểm tra yêu cầu khóa chính/unique key. **Không khẳng định “DTS verification PASS” là bằng chứng duy nhất về nhất quán ứng dụng.**

## 11. Dữ liệu nhạy cảm, bảo mật và yêu cầu tuân thủ

### 11.1. Phân loại theo giá trị và tác động

| Dữ liệu | Mức gợi ý theo chính sách doanh nghiệp | Quyết định cần có |
| --- | --- | --- |
| Catalogue công khai | Public | Cơ chế public-read có kiểm soát, integrity |
| Tài liệu vận hành | Internal | Owner và quyền đọc |
| Họ tên/email/địa chỉ khách | Confidential | Residency, retention, masking, encryption |
| Token thanh toán, private key | Restricted | KMS/Secrets Manager, rotation, không xuất dữ liệu thô |
| Backup RDS | Theo mức dữ liệu nguồn | Encryption, restore role, vị trí và retention |
| Log ứng dụng | Có thể chứa PII/token | Redaction, access logging, retention |

Mức là **mẫu nội bộ**, phải tuân theo luật/hợp đồng/ngành của tổ chức. Đừng suy ra “khách ở Việt Nam thì mọi dữ liệu bắt buộc ở region X” chỉ từ địa điểm người dùng; phải đánh giá pháp lý thực tế và luồng chuyển dữ liệu.

### 11.2. Các kiểm soát phải khảo sát

- Hệ thống đăng nhập: LDAP/AD/SSO, MFA, service account, quyền DB.
- Mã hóa **in transit** và **at rest**; ai giữ khóa KMS/HSM?
- Firewalls, network segmentation, IDS/WAF, bastion/jump server.
- TLS certificates, client authentication, JWT signing keys, secrets trong CI.
- Audit logs, thay đổi quyền, truy cập dữ liệu và khả năng truy vết.
- Backup immutable/retention và khả năng decrypt trong DR.
- Dữ liệu được sao chép sang staging, BI, đối tác SaaS, cloud khác hoặc region khác.

**Không đặt credential thật, thông tin cá nhân hoặc private key vào file khảo sát.** Thay bằng **secret reference**, inventory ID và nơi owner được cấp quyền truy cập an toàn.

### 11.3. Công cụ discovery là hoạt động nhạy cảm

Một số công cụ CMH/SMC hoặc agent thu thập **hostname, IP, process, cổng, cấu hình database và dữ liệu tài sản**. Dù chỉ “đọc”, hoạt động vẫn có thể tạo traffic, yêu cầu đặc quyền hoặc xuất báo cáo chứa thông tin nhạy cảm.

Quy trình sử dụng an toàn:

1. Owner phê duyệt **tập máy/tài khoản/region và thời gian** quét.
2. Ưu tiên **read-only identity**, phạm vi tối thiểu và credential tạm thời khi hỗ trợ.
3. Không lưu plaintext password trong script/repository hoặc hồ sơ khảo sát nếu có phương án an toàn hơn.
4. Nếu **công cụ bắt buộc file chứa credential**, chỉ dùng máy quản trị kiểm soát chặt, ACL hẹp, giới hạn thời gian, xóa an toàn sau dùng và không upload file credential.
5. Đánh giá **đường xuất dữ liệu của scanner**, địa điểm lưu report và quy trình security review trước khi upload lên CMH.
6. Với Windows WMI/DCOM hoặc Linux SSH, không mở port toàn mạng chỉ để thu thập một lần.
7. Không chạy quét cổng/chủ động inject lỗi trên production ngoài phạm vi đã ủy quyền.

## 12. Baseline hiệu năng: đo những gì và đo trong bao lâu?

### 12.1. Nhóm số liệu cốt lõi

| Thành phần | Chỉ số |
| --- | --- |
| Compute | CPU usage p50/p95/peak, steal, run queue, memory RSS/swap |
| Storage | GB used/allocated, growth, read/write IOPS, throughput, await latency |
| Network | In/out Mbps, TCP connections, packet loss, retransmit, RTT |
| Application | Requests/sec, error %, p50/p95/p99 latency, concurrent sessions |
| Database | QPS/TPS, active connections, slow SQL, lock waits, replication lag |
| Cache/queue | Hit ratio, eviction, backlog, oldest message age, retry |
| Batch | Lịch chạy, duration, dữ liệu xử lý, deadlocks, business deadline |
| Availability | Error budget, incidents, maintenance windows, recovery drill |

**Không dựa hoàn toàn vào CPU/RAM trung bình để sizing.** Phải quan sát **peak theo chu kỳ**; nếu không có data, lập giả định có đánh dấu rủi ro và thiết kế load test hợp pháp.

### 12.2. Cửa sổ đo và phân tầng

- **7–14 ngày** có thể cho góc nhìn ban đầu với hệ thống hoạt động đều; không đủ khi có workload theo tháng/quý.
- Giữ một giai đoạn **flash sale / cuối tháng / batch lớn** nếu nghiệp vụ có.
- Phân tích theo endpoint quan trọng: browse, checkout, payment callback, export report.
- Ghi rõ **timezone, sampling, data gaps** và thời điểm deploy gây thay đổi tải.
- Có baseline của **source** và sau đó đo lại **target** trên cùng workload để so sánh.
- Các chỉ số thô có thể không phản ánh đúng do noisy neighbor/VM sizing; xem thêm capacity reservation và burst behavior.

### 12.3. Công thức sizing ban đầu, không phải cam kết

~~~text
Observed peak workload
    = measured peak QPS/TPS/IOPS over representative window

Target capacity
    ≈ observed peak / target utilization
       × forecast growth factor

Network transfer time (ideal)
    = data bytes × 8 / effective throughput (bits per second)
~~~

**Ví dụ minh họa:** 2 TiB dữ liệu (khoảng 2,20 × 10^12 bytes) trên đường **hiệu dụng 200 Mbit/s** cần khoảng **24,4 giờ truyền liên tục** chỉ theo phép tính lý tưởng. Thực tế còn TCP overhead, encryption, throttling, files nhỏ, nguồn disk IO, thay đổi dữ liệu khi copy và retransmission. Nếu có **incremental migration**, phải tính thêm thời gian bắt kịp change rate.

**Không dùng băng thông danh nghĩa của VPN/Express Connect làm throughput chắc chắn.** Đo trong điều kiện thực và chừa biên cho dịch vụ đang chạy.

## 13. BIA: business impact và các giới hạn cutover

### 13.1. Đặt RPO/RTO từ nghiệp vụ

- **RPO (Recovery Point Objective):** khoảng mất dữ liệu tối đa chấp nhận.
- **RTO (Recovery Time Objective):** thời gian tối đa chấp nhận để khôi phục chức năng.
- **Downtime window:** khoảng có thể ngừng ghi hoặc ngừng phục vụ **để thực hiện cutover đã lên kế hoạch**, không đồng nghĩa RTO.
- **Maximum Tolerable Downtime (MTD):** thời gian gián đoạn tối đa nghiệp vụ chịu được theo khung BIA; cần phân biệt với các chỉ tiêu dịch vụ.
- **Consistency boundary:** tập dữ liệu phải giữ tương thích ở cùng thời điểm logic khi chuyển.

| Hành trình | Ảnh hưởng nếu lỗi | Yêu cầu giả định |
| --- | --- | --- |
| Browse catalogue | Doanh thu gián tiếp | Có thể degrade cache ngắn |
| Checkout | Không đặt được đơn | Downtime rất ngắn, không tạo trùng |
| Payment callback | Lệch trạng thái thanh toán | Không mất event, có reconciliation |
| Stock batch | Sai tồn kho ngày hôm sau | Phải hoàn tất trước giờ mở bán |
| Reporting | Báo cáo trễ | Có thể batch sau cutover |
| Admin dashboard | Thao tác vận hành bị chậm | Phục hồi theo thứ tự ưu tiên |

Các yêu cầu trên là ví dụ; phải được owner ký xác nhận. Một hệ thống đa tầng cần biết **khâu nào chặn business** và **khâu nào có thể chạy sau**.

### 13.2. Phát hiện điểm “không rollback được”

Ví dụ chuyển RDS sang DB mới với **schema/data transformation**; sau cutover DB đích bắt đầu nhận đơn. Đưa DNS trở về source cũ mà không đồng bộ ngược sẽ làm **mất giao dịch đã phát sinh ở đích**.

Trước khi lập phương án migration, cần biết:

1. Ai là **writer duy nhất** tại từng giai đoạn?
2. Cutover có quãng **read-only / quiesce writes** hay không?
3. Nếu rollback, dữ liệu đã ghi tại đích được xử lý thế nào?
4. Có idempotency/reconciliation cho order, payment, inventory?
5. Event/queue/webhook trong thời gian hybrid được buffer và replay thế nào?

**Rollback máy chủ không đồng nghĩa rollback dữ liệu.** Đây phải là điều kiện đánh giá từ giai đoạn khảo sát.

## 14. Các công cụ Alibaba Cloud hỗ trợ khảo sát và đánh giá

### 14.1. Cloud Migration Hub (CMH)

**Cloud Migration Hub** hỗ trợ **resource survey, migration plans và theo dõi tiến trình migration**. Tài liệu Resource survey tháng 06/2026 mô tả:

- **Khảo sát Alibaba Cloud** theo region/AZ/resource types, có sử dụng dịch vụ CloudConfig bên dưới.
- **Khảo sát cloud khác** bằng quyền đọc và phương pháp được hỗ trợ.
- **Khảo sát IDC offline** bằng công cụ Linux/Windows, hoặc **manual import template**.
- **Xuất/nhập kết quả** để tạo resource list và phục vụ phân tích.
- **Merge duplicate resources** khi cùng một server có nhiều địa chỉ/IP/identifier.

**Không giả định CMH tự phát hiện đủ toàn bộ business dependency.** Công cụ cung cấp bằng chứng tài nguyên; quan hệ ứng dụng, khởi động và lịch batch vẫn cần APM, logs, network và phỏng vấn.

**Lưu ý cập nhật sản phẩm:** Tính năng **TCO Analysis cũ** của CMH **đã bị ngừng và gỡ entry point từ ngày 09/04/2026** theo tài liệu chính thức. Vì vậy **không dạy thao tác mở menu TCO Analysis như tính năng đang có**. Việc lập bảng chi phí so sánh vẫn cần thực hiện bằng hóa đơn, usage, pricing calculator và phương pháp FinOps hiện hành; nếu có một Assessment Solution khác cần xác minh khả năng hiện hành riêng, không đồng nhất với tính năng đã ngừng.

### 14.2. Server Migration Center (SMC)

SMC hỗ trợ **migrate physical servers, on-prem VM và máy chủ từ cloud khác** sang Alibaba Cloud ECS theo kịch bản. Nguồn được nhập từ console/command line/client, sau đó tạo migration task.

Khảo sát liên quan SMC phải xác minh:

- Nguồn OS/architecture/disk có trong phạm vi hỗ trợ.
- Quyền RAM/SMC, khả năng dùng snapshot và quota ECS.
- Dung lượng system/data disks, tăng trưởng, throughput và downtime.
- Đường Internet/VPC tới migration service và intermediate/destination instance.
- Khả năng chạy **migration drill** và kết quả precheck.
- Những cấu hình sau migrate cần sửa: IP, hostname, MAC-bound license, service dependencies, app health.

**SMC có thể thực hiện full rồi incremental data migration**, nhưng không nên kết luận “không downtime nghiệp vụ trong mọi trường hợp”. Cutover, DNS, database writer và khởi động dịch vụ vẫn cần runbook/test.

Theo tài liệu SMC, dịch vụ SMC **không tính phí riêng**, nhưng ECS/snapshot/disk và tài nguyên tạm phục vụ migration có thể phát sinh phí.

### 14.3. Data Transmission Service (DTS)

DTS phục vụ **schema, full và incremental data migration/synchronization** cho các cặp database hỗ trợ. Khảo sát trước khi dùng:

1. Engine/source version và destination engine/edition.
2. Bảng, khóa chính, schema objects, triggers/events, privileges, timezone.
3. Điều kiện lấy change log/binlog và thời gian giữ log.
4. Network connectivity, whitelists/CIDR của DTS, TLS.
5. Dung lượng, tốc độ ghi mới và khả năng bắt kịp trước cutover.
6. Data verification mode phù hợp, lỗi schema mapping và cách xử lý xung đột.
7. Khả năng dừng writer nguồn và chuyển app endpoint đúng thời điểm.

Không được coi migration task **green** là kết quả cuối cùng nếu app/query/foreign key/business invariant chưa được kiểm chứng.

### 14.4. Kết nối hybrid VPC

Công cụ có thể dùng: **VPC**, **VPN Gateway (IPsec)**, **Express Connect**, **Cloud Enterprise Network/Transit Router** tùy topology. Một đường hybrid có thể phục vụ cả migration data và traffic ứng dụng tạm thời.

**Không mở inbound port rộng cho toàn Internet** để tiện công cụ. Một số phương pháp SMC có yêu cầu port cụ thể tới intermediate instance; chỉ mở từ nguồn đã cho phép và theo **phương thức, vùng, phiên bản hướng dẫn**. Sau migration phải đóng các rule tạm.

## 15. Thu thập kỹ thuật bằng lệnh read-only trên môi trường được ủy quyền

Các ví dụ dưới đây chỉ dành cho **host/test scope đã được owner đồng ý**. Một số lệnh có thể tiết lộ IP, mount, hostname hoặc account; **lọc/ẩn dữ liệu trước khi đưa vào inventory hoặc chia sẻ ra ngoài**. Không chạy từ tài khoản admin trên hệ thống lạ.

### 15.1. Linux: cấu hình và tài nguyên

~~~bash
# Chỉ đọc: lưu vào hồ sơ khảo sát đã kiểm soát quyền.
hostname
uname -a
cat /etc/os-release
lscpu
free -h
uptime

# Dung lượng và loại filesystem; không xóa/sửa disk.
df -hT
lsblk -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINT

# Địa chỉ/route và listen ports (không chủ động quét mạng).
ip -brief addr
ip route
ss -lnt
~~~

**Lưu ý:** Output `ip/ss` có thể chứa thông tin hạ tầng nội bộ; không commit nguyên vào repository public. `df` không cho biết IO latency, `free` không đo peak, `ss -lnt` chỉ cho biết cổng lắng nghe **tại thời điểm chạy**.

### 15.2. Linux: service và lịch chạy

~~~bash
# Danh sách service đang hoạt động, không sửa cấu hình.
systemctl list-units --type=service --state=running --no-pager

# Kiểm tra user crontab hiện tại (nếu được phép).
crontab -l

# Đọc thống kê mount/memory; không đọc file cấu hình có secret.
mount
vmstat 1 3
~~~

Trên Windows có thể kiểm tra qua **Task Manager, Resource Monitor, Services, Task Scheduler, PerfMon và WMI** dưới quyền được duyệt. Các công cụ quét WMI hoặc agents có thể yêu cầu quyền admin, DCOM hoặc firewall; chỉ chạy theo thủ tục change/security được phê duyệt.

### 15.3. SQL: metadata thay vì dữ liệu khách

Ví dụ với MySQL test hoặc tài khoản đọc metadata:

~~~sql
-- Kiểm tra phiên bản và thông số ảnh hưởng migration.
SELECT VERSION();
SHOW VARIABLES LIKE 'character_set_server';
SHOW VARIABLES LIKE 'collation_server';
SHOW VARIABLES LIKE 'time_zone';

-- Ước lượng dung lượng bảng; không SELECT dữ liệu cá nhân.
SELECT table_schema,
       table_name,
       engine,
       table_rows,
       data_length,
       index_length
FROM information_schema.tables
WHERE table_schema = 'shop'
ORDER BY (data_length + index_length) DESC;
~~~

`table_rows` của một số engine có thể là **ước lượng** chứ không phải row count chính xác. Query metadata vẫn có thể tạo tải nhẹ và yêu cầu quyền; cần kiểm thử/điều phối khi chạy trên database production lớn.

### 15.4. Không xuất bí mật trong bước discovery

Tránh các lệnh như `env` toàn bộ process, `cat application-prod.yml` nếu file có password, `ps -ef` khi CLI args chứa token, dump tất cả table rows, hay export key store. Nếu buộc phải kiểm tra config, lọc theo **tên tham số không nhạy cảm** và dùng secret references thay giá trị.

**Không chạy script quét diện rộng hoặc quét port chủ động** nếu chưa có phạm vi, quyền và kiểm soát ảnh hưởng rõ ràng.

## 16. Chuẩn hóa inventory thành graph và xử lý trùng tài nguyên

### 16.1. Vấn đề identifier

Cùng một VM có thể được ghi theo:

- Hostname `shop-api-01`.
- Private IP `10.10.1.21`.
- Public/NAT IP khác.
- VMware VM UUID.
- Cloud instance ID hoặc MAC address.
- Tên trong CMDB, log/APM và sơ đồ cũ.

Nếu chỉ dùng IP làm khóa chính, server đổi IP sẽ thành tài nguyên mới, còn các tài nguyên sau NAT có thể bị gộp nhầm.

**Giải pháp:** giữ **canonical asset ID** do tổ chức quản lý, đồng thời lưu aliases và nguồn bằng chứng. CMH có tính năng **Merge resources** khi khảo sát tạo duplicate do IP/identifier khác; chỉ merge sau khi xác minh đây là một tài nguyên.

### 16.2. Mẫu dữ liệu node/edge

~~~yaml
# Mẫu trao đổi giữa migration teams, không phải API CMH.
assets:
  - id: app-shop-api-prod
    kind: application
    name: shop-api
    owner: commerce
    environment: production
  - id: vm-idc-shop-01
    kind: virtual-machine
    host_aliases:
      - shop-api-01
    os: "Linux"
  - id: db-orders-prod
    kind: database
    engine: "MySQL"
dependencies:
  - from: app-shop-api-prod
    to: vm-idc-shop-01
    type: deployed-on
  - from: app-shop-api-prod
    to: db-orders-prod
    type: runtime-read-write
    protocol: "mysql/TCP"
    critical: true
    evidence:
      - "APM"
      - "DB connection config review"
    confidence: high
~~~

Tránh nhúng credential, full connection string chứa password hoặc customer identifiers vào graph. **Một dependency edge chưa có bằng chứng** phải ở trạng thái cần xác minh.

### 16.3. Ranh giới migration group

Nếu một nhóm component chia sẻ DB transaction, file locking hoặc cần release đồng thời, có thể phải đặt chung **migration wave**. Ngược lại, notification worker có thể chuyển trước nếu queue protocol, endpoint và data ownership vẫn được bảo đảm.

Không lấy số lượng VM nhỏ làm tiêu chí “dễ chuyển”: một VM duy nhất có job cron liên hệ với 12 hệ thống khác có thể khó hơn nhóm 20 stateless services.

## 17. Đánh giá mức sẵn sàng và các chiến lược di chuyển

Sau discovery, nhóm đánh giá các hướng thường gọi là **R-strategies**. Đây là khung lập kế hoạch chung, **không phải menu tự động của một công cụ Alibaba Cloud**.

| Chiến lược | Ý nghĩa | Khi nào cân nhắc |
| --- | --- | --- |
| **Rehost** | Chuyển tương đối nguyên trạng máy/workload | Cần tốc độ, tương thích VM/OS tốt |
| **Replatform** | Đổi nền tảng vận hành, ít đổi logic | MySQL VM → RDS; NFS → NAS nếu semantics phù hợp |
| **Refactor/Rearchitect** | Thay cấu trúc ứng dụng | Monolith khó scale, phụ thuộc local disk, muốn container/serverless |
| **Repurchase** | Chuyển sang sản phẩm SaaS khác | Ứng dụng cũ không phù hợp bảo trì |
| **Retain** | Giữ nguyên tạm thời/hybrid | Ràng buộc pháp lý, license, hardware hoặc chi phí |
| **Retire** | Ngừng hệ thống không còn giá trị | Đã xác nhận không còn user/dependency |
| **Relocate** | Di chuyển workload ở cấp nền tảng/VM/hypervisor khi mô hình hỗ trợ | Phụ thuộc công cụ và dịch vụ mục tiêu |

### 17.1. Ma trận readiness đơn giản

Chấm điểm **0–3** cho từng nhóm (0 = blocker, 1 = rủi ro lớn, 2 = giải quyết được, 3 = sẵn sàng):

| Trục | Kiểm tra |
| --- | --- |
| Technical compatibility | OS, runtime, architecture, middleware |
| Dependency visibility | Cạnh runtime/cron/external đã xác minh |
| Data readiness | Engine, size, consistency, full/incremental |
| Network readiness | CIDR, route, DNS, partner allowlist |
| Security/compliance | IAM, encryption, residency, licensing |
| Operational readiness | CI/CD, monitoring, backup, rollback drill |
| Business readiness | Owner, downtime, RPO/RTO, blackout window |

**Không tổng điểm máy móc để bỏ qua blocker pháp lý hoặc mất dữ liệu.** Ví dụ điểm 20/21 vẫn không thể cho go nếu **nguồn DB không có backup hoặc dữ liệu không được phép sang region đích**.

## 18. Ước lượng thời gian truyền dữ liệu và rủi ro downtime

### 18.1. Phân biệt full copy, incremental và cutover

| Giai đoạn | Điều xảy ra | Hạn chế cần đo |
| --- | --- | --- |
| Full copy | Chuyển dữ liệu lịch sử | Throughput, IOPS, file count, CPU nguồn |
| Incremental sync | Bắt kịp thay đổi mới | Change rate, log retention, replication lag |
| Quiesce/freeze writes | Dừng hoặc giới hạn writer nguồn | Downtime và tính nhất quán nghiệp vụ |
| Final sync | Bắt kịp phần dữ liệu còn lại | Lag thực đo, khả năng duy trì log |
| Cutover | Chuyển DNS/traffic/config/DB authority | TTL, sessions, external callbacks |
| Verification | Khẳng định dữ liệu và business path đúng | Synthetic tests, row/hash, payment reconciliation |
| Rollback/roll-forward | Quay lại nếu gặp lỗi | Trạng thái DB mới có write hay không |

### 18.2. Ví dụ sizing truyền dữ liệu

Giả sử MySQL có **1,2 TiB**, tốc độ thay đổi mới **2 MiB/s**, đường truyền hiệu dụng **150 Mbit/s**, dữ liệu đủ điều kiện incremental sync:

- Full copy lý tưởng sẽ mất nhiều giờ; không kết luận một giá trị thực nếu chưa đo IO nguồn và công cụ.
- Nếu change rate ổn định nhưng throughput thấp sau mã hóa/CPU bottleneck, **incremental lag có thể không giảm**.
- Thời gian cutover không chỉ là thời gian copy cuối: còn app drain, connection retry, DNS caches và business verification.
- Khi có sự cố source, cần biết **điểm backup/log** có thể phục hồi, không dựa vào replication task duy nhất.

**Không cam kết “zero downtime” khi chỉ nhìn chức năng online migration.** Tại mức nghiệp vụ, một khoảng dừng ghi để bảo toàn writer authority vẫn có thể cần thiết.

## 19. Lập migration waves dựa trên phụ thuộc và rủi ro

### 19.1. Nguyên tắc xếp nhóm

1. **Foundation**: tài khoản, RAM, VPC/CIDR, VPN/Express Connect, DNS, log/audit, backup và cơ chế vận hành.
2. **Pilot**: một ứng dụng ít phụ thuộc, có owner, phép đo và rollback rõ.
3. **Shared dependencies**: lựa chọn chiến lược cho identity, DNS, queue, shared DB/NAS; không tắt nguồn khi còn caller.
4. **Business core**: checkout/payment/inventory, cần wave có giám sát và BIA.
5. **Long tail**: reporting, batch, hệ thống phụ trợ hoặc ứng dụng cần refactor.
6. **Decommission**: tắt nguồn cũ sau khi đủ bằng chứng không còn traffic, retention/backup và kế hoạch hồi phục hợp lệ.

### 19.2. Wave table ví dụ

| Wave | Thành phần | Vì sao | Điểm cần kiểm chứng |
| --- | --- | --- | --- |
| 0 | Landing zone/hybrid network | Điều kiện tiên quyết | CIDR, IAM, DNS, audit, billing |
| 1 | Static catalogue/worker test | Rủi ro thấp | Monitoring, data flow, rollback |
| 2 | NFS attachments / NAS | Có dependency nhưng ít transaction | Permission, path, file consistency |
| 3 | MySQL → RDS với DTS | Data-critical | Schema/full/incremental, consistency |
| 4 | Shop API → ECS/ACK | Phụ thuộc DB/network đã chuẩn bị | Read/write, payment callback, p95 |
| 5 | Reporting/batch/old VM retirement | Giảm dual-run | Job complete, không còn caller, cleanup |

Bảng **không phải lịch bắt buộc**. Ví dụ hệ thống NFS có thể phải chuyển cùng backend thay vì đi trước nếu source/target không thể cùng sử dụng.

### 19.3. Go/No-Go trước mỗi wave

- Inventory đầy đủ với owner, dependency confidence chấp nhận.
- Network/TLS/identity/secret sẵn sàng.
- Backup và **restore drill** PASS trên scope cần thiết.
- Source/destination data sync, test và monitoring đạt gate.
- Cutover có **runbook, người thực hiện, thời gian, điều kiện rollback**.
- Có kế hoạch xử lý **business writes và event** trong giai đoạn chuyển.
- Không có blocker tuân thủ/chuyển dữ liệu.
- Budget, quota và capacity đã kiểm tra.

## 20. Ước lượng chi phí và rủi ro FinOps từ dữ liệu khảo sát

### 20.1. Những nguồn chi phí thường bỏ sót

| Loại | Ví dụ |
| --- | --- |
| Compute | ECS/ACK node, database managed compute, VM trung gian |
| Storage | Cloud disks, OSS, NAS, backup vault, snapshots, log retention |
| Network | VPN/Express Connect/circuit, NAT, EIP, egress, cross-region |
| Managed services | ALB/SLB, RDS, Tair, MQ, SLS, APM |
| Migration tooling | DTS instance, ECS/snapshot/disk tạm của SMC |
| Dual run | Hệ thống cũ và mới chạy song song trong nhiều tuần |
| Licensing | Windows/DB/third-party middleware, hỗ trợ vendor |
| Labor/operations | Kiểm thử, migration night, incident response, training |
| Business risk | Downtime, lỗi payment, mất dữ liệu, compliance penalties |
| Decommission | Xóa tài nguyên cũ, dữ liệu giữ bắt buộc, hợp đồng IDC |

### 20.2. TCO phải dựa trên giả định được ghi nhận

~~~text
Current monthly run cost
  = hardware/hosting + software licenses + network + storage
    + backup/DR + operations + expected incident cost

Estimated Alibaba Cloud monthly run cost
  = compute + storage + managed services + network/egress
    + monitoring/security + backups + operations

Migration project cost
  = tooling + temporary infrastructure + people + tests
    + dual-run cost + rollback contingency
~~~

Đây là **khung ước lượng**, không phải bảng giá. Phải thu thập **usage thực theo thời gian**, chọn region/edition/billing model và xác minh giá hiện hành. Dừng dùng hướng dẫn menu **CMH TCO Analysis cũ đã ngừng từ 09/04/2026**; có thể tự làm bảng so sánh chi phí bằng hóa đơn nguồn, mapping Alibaba Cloud được kiểm chứng và công cụ pricing/billing hiện được cung cấp.

### 20.3. Cần số liệu gì để sizing trung thực?

- **Baseline p95 CPU/RAM** và peak đồng thời, không chỉ số lõi hiện tại.
- **Database capacity, IOPS/TPS, read/write split**, binlog và tốc độ tăng.
- **Traffic inbound/outbound**, đối tác API, transfer bytes mỗi ngày.
- **Dữ liệu backup/retention** và cross-region DR.
- **Tỉ lệ sử dụng 24/7 vs batch/spiky** để chọn billing option.
- **Security/compliance constraints** có thể buộc chọn region/edition đắt hơn.
- **Dual-run duration** và chi phí chuyển dữ liệu.

## 21. Bài thực hành: khảo sát trước khi di chuyển một shop lên Alibaba Cloud

**Mục tiêu:** Tạo một **discovery dossier** để trình bày trong buổi thiết kế migration. Không yêu cầu tạo tài nguyên có phí hoặc cài agent ngoài phạm vi. Có thể hoàn thành với dữ liệu giả định trong bài.

### Phần A — Application inventory

Giả sử hiện có:

- Một Nginx public reverse proxy.
- Hai Spring Boot app servers trên Linux VM.
- Một MySQL 8.x tự quản lý (1,2 TiB) và một Redis self-hosted.
- Một NFS server chứa ảnh chứng từ và file upload.
- Một cron job đồng bộ tồn kho hằng đêm.
- Một worker queue xử lý email/SMS.
- API thanh toán với callback về shop, có IP allowlist.
- Job báo cáo đọc nhiều vào cuối tháng.

Hãy tạo **asset IDs/owners** cho mỗi thành phần. Ghi runtime/OS, disk và network; đánh dấu **dữ liệu giả định** khác với số đo thật.

### Phần B — Dependency map

1. Vẽ đồ thị **source → destination** cho ít nhất 12 cạnh.
2. Với mỗi cạnh, ghi protocol/port, sync/async, critical path, owner và confidence.
3. Xác định ít nhất ba dependency **không thể thấy từ inbound firewall logs**, ví dụ cron, payment callback, license server.
4. Xác định một nguồn dữ liệu shared dùng bởi nhiều app; nêu điều kiện cần để di chuyển từng phần.
5. Đánh dấu các đường cần hoạt động **trong giai đoạn hybrid**.

### Phần C — Khảo sát read-only

Nếu có môi trường lab được ủy quyền:

1. Trên một VM test, dùng `uname -a`, `df -hT`, `lsblk`, `ss -lnt`; ghi chỉ số không nhạy cảm.
2. Xem monitoring baseline 7 ngày hoặc dữ liệu giả định.
3. Từ config đã che secret, ghi nhận RDS/Redis/NFS/SaaS endpoints; không in password.
4. Đối chiếu ứng dụng với những cổng thực đang nghe; note các job không hoạt động lúc khảo sát.
5. Thử CMH **manual import** hoặc xem workflow resource survey ở chế độ đọc; không chạy agent trên production.
6. Liệt kê các bằng chứng còn thiếu phải được owner xác minh.

### Phần D — Đề xuất target mapping

| Thành phần nguồn | Dịch vụ Alibaba Cloud cần đánh giá | Điều kiện/giả định |
| --- | --- | --- |
| Nginx reverse proxy | ALB/WAF/CDN hoặc giữ proxy trên ECS | TLS, routing, sticky session |
| Spring Boot VMs | ECS hoặc ACK | OS/JDK, stateless, local files |
| MySQL 8.x | ApsaraDB RDS MySQL/PolarDB | Schema, size, engine/edition, DTS readiness |
| Redis | Tair | Data type, memory, TTL, persistence |
| NFS | File Storage NAS hoặc OSS sau refactor | POSIX locks và access pattern |
| Queue/worker | SMQ/MQ theo semantics hoặc workload trên ECS/ACK | Idempotency, retry, DLQ |
| Cron inventory | ACK CronJob/ECS/managed scheduling | Thứ tự chạy, timezone, concurrency |
| Log/APM | SLS/ARMS/CloudMonitor | Retention, PII, baseline |

Không kết luận một phương án là đúng nếu chưa đánh giá **behavioral compatibility và chi phí**.

### Phần E — BIA và phương án thử nghiệm

Đặt giả định để phân tích:

| Hạng mục | Mục tiêu giả định |
| --- | --- |
| Checkout downtime | Không quá 15 phút khi cutover |
| RPO đơn hàng | Không quá 5 phút |
| Recovery sau lỗi cutover | 60 phút |
| Catalogue SLO | p95 dưới 300 ms |
| NFS files | Không mất object sau upload đã xác nhận |
| Payment | Không thu trùng, callback không mất |
| Data residency | Region chỉ chọn sau phê duyệt yêu cầu dữ liệu |

Hãy xác định **bằng chứng cần có** cho từng mục: backup/PITR, DTS lag, checksum, latency, API smoke test, payment dry-run, DNS/NAT allowlist và rollback.

### Phần F — Hồ sơ bàn giao

Đầu ra yêu cầu:

1. Application catalogue và infrastructure inventory.
2. Dependency graph có loại, hướng, confidence và evidence.
3. Bảng baseline và danh sách phần dữ liệu chưa đo.
4. Data inventory, bảo mật/residency constraints.
5. BIA với RPO/RTO và migration blackout windows.
6. Danh sách blockers, mitigations và owner.
7. Đề xuất migration waves có lý do.
8. Khung cost model, nguồn dữ liệu và giả định.
9. ADR sơ bộ về rehost/replatform/retain.

**Tiêu chí đạt:** Người học chỉ ra được ít nhất một **hidden dependency**, một **data-consistency blocker**, một **network blocker**, một **security/residency constraint** và một **rủi ro FinOps**, đồng thời không trộn lẫn phát hiện đã kiểm chứng với suy đoán.

## 22. Mẫu assessment report và risk register

### 22.1. Executive summary ví dụ

~~~markdown
# Migration Discovery Summary — Shop Platform

## Scope
- 6 ứng dụng, 9 VM, 1 MySQL, 1 Redis, 1 NFS, 2 hệ thống đối tác.
- Quan sát 14 ngày; batch cuối tháng chưa được đo (GAP-03).

## Key findings
- SHOP-API dùng MySQL qua JDBC và NFS qua mount cục bộ.
- Payment callback cần cập nhật IP allowlist và TLS.
- DB có 1,2 TiB dữ liệu; chưa có benchmark DTS throughput.
- Hệ thống cron tồn kho có owner nhưng chưa có tài liệu rollback.

## Decisions needed
- Chọn chiến lược NFS → NAS hay refactor sang OSS.
- Chọn region sau đánh giá yêu cầu vị trí dữ liệu.
- Quyết định MySQL → RDS theo compatibility và RPO/RTO.

## No-Go Conditions
- Không có restore drill PASS.
- Chưa xác nhận callback thanh toán từ địa chỉ đích.
- Chưa có số đo cao điểm và dữ liệu batch cuối tháng.
~~~

Đây là **báo cáo mẫu sử dụng dữ liệu giả định**, không đại diện khảo sát thật.

### 22.2. Risk register mẫu

| ID | Rủi ro | Mức | Bằng chứng | Chủ xử lý | Cách giảm |
| --- | --- | --- | --- | --- | --- |
| R-01 | CIDR nguồn trùng VPC dự kiến | High | IPAM + route dump | Network owner | Thiết kế CIDR mới trước provisioning |
| R-02 | MySQL dùng stored event chưa kiểm chứng | High | Schema metadata | DBA | Review DTS support và test |
| R-03 | Payment IP allowlist hardcode | Critical | Partner contract | Payment owner | Phê duyệt egress mới, test callback |
| R-04 | NFS chứa upload khách | High | Mount + owner | Storage owner | Thiết kế NAS/OSS và consistency |
| R-05 | OS source EOL | Medium/High | OS inventory | Platform | Nâng cấp/test trước migration |
| R-06 | Chưa đo flash sale load | Medium | Monitoring gap | SRE | Bổ sung load window/baseline |
| R-07 | Backup chưa restore drill | Critical | Backup policy only | SRE/DBA | Diễn tập restore test |
| R-08 | Chi phí dual-run chưa dự toán | Medium | Cost model gap | FinOps | Lập ngân sách theo tuần |

**Các mức rủi ro mang tính minh họa**; tổ chức phải dùng ma trận tác động/xác suất và risk owner thống nhất. Mỗi mục cần trạng thái và ngày giải quyết, không để “to be determined” mãi.

## 23. Sai lầm phổ biến khi khảo sát

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ liệt kê VM từ hypervisor | Bỏ application owner và dependency | Ghép CMDB, config, APM, interviews |
| Chọn ECS size bằng số vCPU/RAM nguồn | Over/underprovision | Baseline peak, p95/p99, IO và growth |
| Xem sơ đồ mạng cũ là sự thật | Bỏ quên route/partner/callback | Kiểm chứng runtime flow/DNS/firewall |
| Đo đúng một ngày | Bỏ job tháng/peak sale | Quan sát chu kỳ nghiệp vụ hoặc ghi gap |
| Coi không thấy traffic là không cần | Xóa dependency hiếm dùng | Owner verify + config/job review |
| Dùng IP làm identity duy nhất | Trùng asset hoặc mất dấu khi đổi IP | Canonical ID + aliases |
| Tải toàn bộ config/database vào report | Lộ PII/credential | Redaction, secret refs, ACL |
| Cài agent/quét port trên prod không duyệt | Ảnh hưởng dịch vụ/bảo mật | Discovery charter và read-only plan |
| Coi SMC là công cụ migrate mọi loại DB | Thiếu schema/incremental logic | Đánh giá DTS hoặc backup DB đúng nguồn |
| Coi DTS hỗ trợ mọi DB object mặc định | Trigger/event/privileges bị bỏ | Compatibility matrix + verification |
| Coi CMH tự phát hiện 100% dependency | Bỏ công việc thủ công | Human owner + evidence confidence |
| Hướng dẫn CMH TCO Analysis cũ | Tính năng đã ngừng từ 09/04/2026 | Cost model hiện hành, billing/pricing |
| Bỏ qua CIDR overlap | Hybrid route không hoạt động | IPAM, route review trước tạo VPC |
| Bỏ qua data residency | Vùng lưu/copy không được phép | Pháp chế/data owner phê duyệt |
| Không thử backup/restore trước wave | Rollback không khả thi | Restore drill và runbook |
| Không chặn dual-write khi cutover | Đơn trùng/mất hoặc lệch dữ liệu | Writer authority và reconciliation |
| Không tính double-run và migration traffic | Vượt ngân sách | TCO dựa trên usage + duration |
| Migrating “một VM dễ” trước mà không xét ứng dụng | Lỗi ở shared NAS/SSO | Dependency-aware migration waves |
| Cho rằng zero downtime tool = zero business downtime | Sai cam kết SLA | Test cutover, DNS và app verification |
| Retire nguồn cũ ngay khi app xanh | Mất rollback/log và phụ thuộc ẩn | Theo dõi ổn định, owner ký xác nhận |

## 24. Câu hỏi tự kiểm tra

1. Discovery, assessment và migration planning khác nhau ở đầu vào/đầu ra thế nào?
2. Vì sao danh sách VM chưa đủ để vẽ dependency map?
3. Một cron job chỉ chạy ngày cuối tháng có thể bị bỏ sót trong khảo sát 7 ngày thế nào?
4. “Observed TCP connection” có chứng minh đó là dependency business-critical không?
5. Cần các trường nào để mô tả một dependency edge có thể hành động được?
6. Vì sao một VM vừa chạy Spring Boot vừa chứa NFS mount có thể khó rehost?
7. Những số liệu nào ngoài CPU/RAM cần dùng khi sizing ECS?
8. Vì sao chọn VPC CIDR trùng subnet tại chỗ gây vấn đề cho VPN/Express Connect?
9. Với payment callback, cần khảo sát inbound/outbound, DNS và allowlist ra sao?
10. SMC khác DTS ở loại tài nguyên, giai đoạn và dữ liệu nào?
11. DTS Full Data Migration thành công đã đủ chứng minh database đúng cho checkout chưa?
12. Tại sao database migration cần kiểm tra trigger, event, stored procedure và users?
13. Có thể tuyên bố zero downtime chỉ vì SMC có incremental migration không?
14. Khi source DB vẫn nhận ghi, làm sao dự báo nguy cơ incremental sync không bắt kịp?
15. Một app chạy tốt trong staging nhưng production lỗi do dữ liệu/cấu hình nào?
16. Vì sao “không thấy port kết nối” không đồng nghĩa có thể xóa server?
17. Những thông tin bí mật nào tuyệt đối không đưa vào survey report?
18. CMH Resource Survey có thay thế phỏng vấn owner và APM không?
19. Tính năng CMH TCO Analysis cũ còn được hướng dẫn thực hiện trên console 2026 không?
20. Vì sao phải có canonical asset ID nếu một server có nhiều IP?
21. Rollback ứng dụng sau cutover RDS có chắc rollback dữ liệu được không?
22. RPO khác downtime window và RTO thế nào?
23. Vì sao pháp lý dữ liệu và licensing có thể là No-Go dù điểm readiness cao?
24. Những thành phần phí nào cần có trong cost model ngoài ECS/RDS?
25. Một migration wave nên được nhóm theo server size hay dependency graph?

**Gợi ý trả lời:** (1) Có gì → phù hợp/rủi ro → kế hoạch thực hiện. (2) Không thấy ứng dụng/callers. (3) Cửa sổ quan sát chưa đủ. (4) Không; cần mục đích/owner. (5) Source/destination, protocol, criticality, evidence, confidence. (6) Local/shared state. (7) IOPS, latency, QPS, network, peak/growth. (8) Route overlap. (9) Outbound NAT IP, inbound callback, DNS/TLS. (10) Server/OS-disk so với database. (11) Chưa; cần schema, consistency, app tests. (12) Logic nghiệp vụ và quyền. (13) Chưa. (14) Đo change rate và throughput/lag. (15) Secret, DB schema, SSL, permissions. (16) Có batch/rare dependencies. (17) Password, AccessKey, PII, keys. (18) Không. (19) Không, ngừng 09/04/2026. (20) Tránh duplicate. (21) Không nếu DB đích đã ghi mới. (22) Giới hạn mất dữ liệu, thời gian gián đoạn planned, thời gian recovery. (23) Hard constraints. (24) Network, backup, dual run, migration tooling, license, ops. (25) Theo dependency và business criticality.

## 25. Tài liệu tham khảo chính thức

Các liên kết bên dưới thuộc **Alibaba Cloud Documentation Center** và được đối chiếu với nội dung năm **2026**. Kiểm tra quyền, tính năng, console path, edition, region và giá khi triển khai. Các kết luận trong bài là **hướng dẫn khảo sát/đánh giá**, không thay thế quyết định của data owner, security và kiến trúc sư dự án.

1. [Cloud Migration Hub — Resource survey](https://www.alibabacloud.com/help/en/cmh/cloud-migration-hub/resource-research-new) — khảo sát online/offline IDC, cloud khác, manual import và xuất kết quả.
2. [Cloud Migration Hub — Create a migration plan](https://www.alibabacloud.com/help/en/cmh/cloud-migration-hub/create-a-migration-plan) — tổ chức migration plan và scope.
3. [Cloud Migration Hub — Merge resources](https://www.alibabacloud.com/help/en/cmh/cloud-migration-hub/support/merge-resources) — xử lý asset duplicate do identifiers khác nhau.
4. [Cloud Migration Hub — Migration tools](https://www.alibabacloud.com/help/en/cmh/cloud-migration-hub/migration-tools) — CMH tích hợp SMC, DTS và công cụ khác.
5. [Cloud Migration Hub — TCO Analysis](https://www.alibabacloud.com/help/en/cmh/cloud-migration-hub/tco-analysis) — thông báo tính năng cũ ngừng từ 09/04/2026; không dùng các thao tác cũ.
6. [Server Migration Center — Server migration guide](https://www.alibabacloud.com/help/en/smc/user-guide/server-migration-guidelines) — workflow import migration source và migration/drill.
7. [Server Migration Center — Prepare for server migration](https://www.alibabacloud.com/help/en/smc/user-guide/preparing-for-server-migration) — RAM, snapshot, network và backup.
8. [Server Migration Center — What is SMC?](https://www.alibabacloud.com/help/en/smc/product-overview/what-is-smc) — migration source, intermediate instance, custom image.
9. [Server Migration Center — Migration template](https://www.alibabacloud.com/help/en/smc/user-guide/set-up-migration-templates) — prechecks, network và incremental migration options.
10. [Data Transmission Service — Migration scenarios](https://www.alibabacloud.com/help/en/dts/user-guide/overview-of-data-migration-scenarios) — engine/source/target được hỗ trợ.
11. [Data Transmission Service — Data migration guide](https://www.alibabacloud.com/help/en/dts/getting-started/manage-a-data-migration-task) — schema/full/incremental và switchover.
12. [Data Transmission Service — Configure data verification](https://www.alibabacloud.com/help/en/dts/user-guide/enable-data-verification) — schema/full/incremental verification và các hạn chế.
13. [Data Transmission Service — Configure migration task](https://www.alibabacloud.com/help/en/dts/getting-started/configure-a-data-migration-task-using-the-new-dts-console) — migration assessment/precheck và điều kiện kết nối.
14. [Virtual Private Cloud — Connect VPC to IDC/other cloud](https://www.alibabacloud.com/help/en/vpc/connect-vpc-to-local-idc-office-terminal-other-cloud) — VPN, Express Connect và hybrid.
15. [VPN Gateway — What is VPN Gateway?](https://www.alibabacloud.com/help/en/vpn/product-overview/what-is-vpn-gateway) — IPsec site-to-site và cấu trúc kết nối.
16. [DTS — Connect a data center to VPC via VPN](https://www.alibabacloud.com/help/en/dts/connect-a-data-center-to-a-vpc-using-ipsec-vpn) — non-overlapping CIDR, routes và DTS IP allowlist.
17. [CMH — Data center migration scenario](https://www.alibabacloud.com/help/en/cmh/cloud-migration-hub/getting-started/migrate-resources-from-a-data-center-to-alibaba-cloud) — khảo sát IDC, lập kế hoạch, SMC/DTS.
18. [SMC — FAQs and billing](https://www.alibabacloud.com/help/en/smc/support/faq) — điều kiện source import, migration network và phí tài nguyên trung gian.

---

**Ghi nhớ:** Khảo sát thành công không phải là “đếm đủ máy chủ” mà là **làm rõ tài sản, chủ sở hữu, dependency, dữ liệu, rủi ro, hiệu năng và ràng buộc vận hành**. Chỉ khi xác minh được **ai gọi ai, dữ liệu nằm đâu, hệ thống phải đáp ứng gì và cách khôi phục nếu chuyển thất bại**, nhóm mới có cơ sở chọn kiến trúc Alibaba Cloud và lập migration waves an toàn, đo được và kiểm soát chi phí.
