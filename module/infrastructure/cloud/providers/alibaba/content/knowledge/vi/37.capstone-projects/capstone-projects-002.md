# Triển khai Spring Boot trên ECS với ALB và RDS

## 1. Giới thiệu dự án thực hành tổng hợp

Trong mô-đun **CLOUD_PROVIDERS_ALIBABA**, người học đã đi qua tài khoản và RAM, Virtual Private Cloud (VPC), Elastic Compute Service (ECS), cơ sở dữ liệu quản lý, cân bằng tải, bảo mật, triển khai Java, quan sát và kiểm soát chi phí. Dự án thuộc chương **Dự án thực hành tổng hợp** này yêu cầu kết nối các năng lực ấy thành **một dịch vụ Spring Boot chạy được, kiểm chứng được và có thể bàn giao** trên Alibaba Cloud.

**Bài toán:** triển khai `orders-api`, một HTTP API tạo và xem đơn hàng tối giản:

- **Hai ECS Linux** ở **hai availability zone** trong cùng region/VPC, mỗi máy chạy cùng một Spring Boot JAR qua `systemd`.
- **Application Load Balancer (ALB)** internet-facing nhận HTTPS tại cổng 443; chuyển tiếp qua mạng VPC tới các ECS backend tại cổng 8080.
- **ApsaraDB RDS for MySQL** lưu bảng `orders` và khóa idempotency; không mở public database endpoint.
- **Security Groups, RDS IP whitelist và RAM** giới hạn quyền, nguồn truy cập và luồng dữ liệu.
- **CloudMonitor/ARMS/SLS** (tùy khả năng môi trường) cung cấp logs, metrics, cảnh báo và bằng chứng chạy ổn.
- Có **quy trình triển khai từng máy, kiểm tra healthy targets, thử lỗi một ECS, rollback và cleanup**.

Đích đến không chỉ là ảnh chụp “ECS Running”. Hệ thống phải chứng minh một request HTTPS từ client đi qua ALB, được xử lý bởi **một trong hai ECS** và ghi/đọc đúng dữ liệu trên **RDS private**. Khi một ECS bị rút khỏi server group hoặc dừng để bảo trì, ECS còn lại vẫn phục vụ trong giới hạn SLO thử nghiệm.

### 1.1. Kết quả học tập

Khi hoàn thành, bạn có thể:

1. Thiết kế **VPC/vSwitch đa zone, ALB internet-facing, ECS private và RDS private** kèm luồng mạng.
2. Cấp **RAM roles, Security Groups, whitelist và database account** theo nguyên tắc ít đặc quyền.
3. Viết API Spring Boot với **JDBC, validation, idempotency key và health endpoint**.
4. Đóng gói **JAR có phiên bản/checksum**, chuyển artifact an toàn tới ECS và quản lý bằng `systemd`.
5. Tạo **ALB server group, HTTP health check, HTTPS listener và DNS/certificate**.
6. Kiểm chứng kết nối ECS→RDS, ALB→ECS, máy A/B nhận traffic và retry không tạo đơn trùng.
7. Thực hiện **rolling deployment, fault injection, rollback, quan sát, kiểm soát chi phí và dọn lab**.
8. Nộp **architecture diagram, source, manifests/scripts, test evidence, cost estimate, runbook và report**.

### 1.2. Phạm vi và giới hạn

Đây là **capstone về ECS/ALB/RDS**, không phải bài triển khai ACK, Kubernetes, container orchestrator hay serverless. Nguồn dữ liệu giao dịch duy nhất trong bài là RDS MySQL; có thể mở rộng OSS, ApsaraMQ, CI/CD, Terraform/ROS sau khi đường đi cơ bản đã đạt.

**Các ví dụ sử dụng số liệu giả định**, region `ap-southeast-1`, CIDR `10.20.0.0/16`, các tên như `orders.example.invalid` và giá minh họa. Không có tài nguyên cloud thật nào được tạo tự động bởi nội dung bài. Lệnh thay đổi infrastructure/database/chạy thử chỉ thực hiện trong **tài khoản lab được cấp quyền**; trên production cần change review, backup, approval và kế hoạch rollback.

## 2. Yêu cầu đầu ra và tiêu chí thành công

### 2.1. Chức năng nghiệp vụ

API có hai chức năng bắt buộc:

| API | Hành vi | Điều kiện kiểm chứng |
| --- | --- | --- |
| `POST /api/orders` | Nhận `customerRef` và `amountCents`, sử dụng header `Idempotency-Key`, ghi RDS | Gọi lại cùng key và payload vẫn trả **cùng order ID**, không tạo bản ghi thứ hai. |
| `GET /api/orders/{id}` | Tra cứu một đơn đã ghi ở RDS | Sau khi tạo qua ECS A, vẫn đọc được qua ECS B. |

Endpoint `GET /actuator/health/readiness` dành cho ALB health check; `GET /actuator/health/liveness` giúp kiểm tra trạng thái process. API demo **không xử lý thanh toán thật**, không lưu PII và **chưa có authentication/authorization người dùng cuối**. Vì vậy chỉ dùng **test accounts và dữ liệu giả**; khi công bố rộng rãi, phải thêm authentication, tenant isolation, rate limiting/WAF và threat model trước khi cho phép nhận đơn thật.

### 2.2. Phi chức năng

| Yêu cầu | Mục tiêu lab minh họa | Cách đo |
| --- | --- | --- |
| Availability | Hai ECS healthy trong hai AZ khi bình thường | ALB server group + instance/zone map. |
| Mất một máy | Vẫn đọc/tạo đơn qua ECS còn lại, có thể có một số request lỗi trong lúc chuyển tiếp | Rút một backend/stop có kiểm soát, đo error/time window. |
| Latency | p95 `GET /api/orders/{id}` dưới 300 ms tại tải thử nghiệm đã xác định | Load test từ một nguồn cố định; so với baseline. |
| Correctness | Một đơn cho một idempotency key+payload | SQL count và response ID trong concurrent/retry tests. |
| Database security | RDS chỉ có internal endpoint; không mở `0.0.0.0/0` | RDS network + whitelist + access review. |
| Exposure | Client chỉ vào HTTPS ALB:443; không mở 8080 public | SG review, thử từ Internet và VPC. |
| Rollback | Thay được bản JAR trên từng máy trở lại phiên bản đã biết | Triển khai v2 có lỗi có chủ đích rồi quay về v1. |
| Observability | Có app logs, ALB health, RDS metrics và alert thử nghiệm | Dashboard/log links + cảnh báo test. |
| Cost | Có dự toán trước, số phát sinh và cleanup | Bill/Cost Analysis và inventory sau lab. |

**p95 300 ms là mục tiêu học tập**, không phải SLA Alibaba Cloud. Muốn so sánh phải nêu request volume, concurrency, payload, client location, thời gian đo và quy tắc loại trừ lỗi.

### 2.3. Bộ hồ sơ nộp

- Sơ đồ kiến trúc ghi **VPC, region, zones, vSwitches, SG và đường đi traffic**.
- Source Spring Boot, cấu hình build, migration SQL có phiên bản và unit/integration tests.
- Inventory tài nguyên, quyền RAM, SG/whitelist **đã che thông tin nhạy cảm**, routing plan.
- Hướng dẫn build → transfer artifact → start service → register ALB → verify.
- Test results: chức năng, idempotency, hai backend, mất một backend, rollback, database backup/restore.
- Dashboard/alert, chi phí và báo cáo **Go/No-Go**, rủi ro mở, kế hoạch cleanup.

## 3. Kiến trúc mục tiêu và ranh giới tin cậy

```mermaid
flowchart TB
    U["Người dùng thử nghiệm<br/>HTTPS orders.example.invalid"] --> D["DNS record<br/>ALB public DNS"]
    D --> A["Internet-facing ALB<br/>HTTPS listener :443<br/>TLS certificate + SG-ALB"]

    subgraph VPC["VPC 10.20.0.0/16 — ap-southeast-1"]
      subgraph ZA["Zone A"]
        FA["ALB vSwitch A<br/>10.20.0.0/24"]
        EA["App vSwitch A<br/>ECS A 10.20.10.10:8080"]
      end
      subgraph ZB["Zone B"]
        FB["ALB vSwitch B<br/>10.20.1.0/24"]
        EB["App vSwitch B<br/>ECS B 10.20.11.10:8080"]
      end
      RD["RDS MySQL HA<br/>internal endpoint :3306<br/>Private access only"]
      MG["Bastion / VPN / Workbench<br/>Cloud Assistant"]
      EA -->|"JDBC TLS / DB account"| RD
      EB -->|"JDBC TLS / DB account"| RD
      MG -. "Admin channel only" .-> EA
      MG -. "Admin channel only" .-> EB
    end
    A -->|"Server group, backend :8080"| EA
    A -->|"Server group, backend :8080"| EB
    A -. "Health check /readiness" .-> EA
    A -. "Health check /readiness" .-> EB
    EA -. "Metrics / logs" .-> O["CloudMonitor / ARMS / SLS"]
    EB -. "Metrics / logs" .-> O
    RD -. "Database metrics" .-> O
```

**Không đồng nhất public ALB với public ECS.** Alibaba Cloud ALB internet-facing nhận lưu lượng qua public EIP/DNS ở tầng ALB và chuyển tới **private IP backend ECS**. Các ECS backend **không cần public IPv4**. ALB đa AZ yêu cầu vSwitch phù hợp và có chi phí EIP, LCUs/data transfer theo edition/billing. Xem [ALB instance creation](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-alb-instances).

### 3.1. Tài nguyên và quy hoạch CIDR

| Thành phần | Ví dụ trong lab | Lưu ý |
| --- | --- | --- |
| Region | `ap-southeast-1` | Chọn nơi có ALB/RDS/ECS SKU phù hợp; zone A/B là ký hiệu logic, không phải tên AZ thật. |
| VPC | `10.20.0.0/16` | Tránh CIDR chồng VPN/on-prem nếu kết nối hybrid. |
| ALB vSwitch A/B | `10.20.0.0/24`, `10.20.1.0/24` | Mỗi vSwitch ở một zone; còn đủ IP cho ALB scale. |
| ECS app vSwitch A/B | `10.20.10.0/24`, `10.20.11.0/24` | Hai ECS với private IP `10.20.10.10` và `10.20.11.10` *minh họa*. |
| ECS instance | 2 × Linux x86_64, 2 vCPU/4 GiB hoặc type sau capacity test | Mỗi AZ một máy, system disk ESSD, time sync, Java 17+. |
| ALB | Internet-facing, ít nhất 2 zones, server group ECS:8080 | DNS public và HTTPS cert; backend health active. |
| RDS | MySQL 8.0, HA/multi-zone khi edition/region cho phép | Same account/region/VPC, private endpoint/whitelist. |
| SG-ALB | Ingress client HTTPS 443 | Admin không đi qua ALB. |
| SG-ECS-App | Ingress backend 8080 từ ALB path; 22 từ admin path | Không mở 22/8080 ra Internet. |
| RDS whitelist | Hai private ECS IP `/32` hoặc RDS SG association phù hợp | Tránh cả VPC CIDR nếu không cần. |
| Admin access | VPN/bastion/Workbench/Session Manager | Lab có quyền tối thiểu và audit; không cần public SSH. |
| Outbound | NAT/SNAT riêng khi ECS cần tải packages trực tiếp | Có phí; có thể thay bằng golden image và artifact nội bộ. |

**ALB theo tài liệu 2026** cần ít nhất hai zones nếu region hỗ trợ đa AZ; mỗi vSwitch ALB phải có dải IP đủ rộng để ALB mở rộng. Với Internet-facing ALB, các EIP theo zones cũng có charge, không giả định chỉ một EIP hoặc miễn phí. Xem [ALB instance prerequisites](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-alb-instances).

### 3.2. Chọn RDS HA và hiểu giới hạn

RDS **High-availability Edition** có primary/standby theo topology sản phẩm. Điều này giảm rủi ro một DB host nhưng không biến hai máy ứng dụng thành một hệ **multi-region**. RDS vẫn có thể có **brief connection interruption** khi maintenance/failover; ứng dụng phải sử dụng **internal endpoint**, connection pool và retry có kiểm soát cho thao tác idempotent. RPO/RTO cần được xác định và **thử restore**, không suy từ tên "HA".

Nếu budget lab hạn chế, có thể dùng **RDS Basic Edition** để minh họa đường kết nối; **đánh dấu rõ không đạt tiêu chí HA DB**, không tuyên bố kiến trúc production-ready. Các chi phí/khoản hạn chế còn lại phải được ghi trong báo cáo.

### 3.3. Mô hình trách nhiệm

| Owner | Trách nhiệm |
| --- | --- |
| Dev/API | Source, schema, validation, API correctness, latency, logs, error handling. |
| Platform/SRE | VPC/ALB/ECS, deployment, health, rollback, alarms, on-call. |
| DBA/data | RDS accounts/whitelist, backup/restore, SQL/index, recovery objectives. |
| Security | RAM/SG, TLS, secret handling, audit, findings, least privilege. |
| FinOps | Budgets, tags, cost estimate, resource cleanup và realized spend. |
| Business reviewer | Xác nhận use case, dữ liệu giả và tiêu chí thành công. |

Trong lab một người có thể đóng nhiều vai, nhưng mỗi quyết định vẫn cần **bằng chứng** để người khác thực hiện và đánh giá.

## 4. Tiền kiểm: tài khoản, vùng, hạn mức và chi phí

### 4.1. Checklist trước khi mở tài nguyên

1. Có tài khoản/subaccount Alibaba Cloud được phép sử dụng ECS, VPC, ALB, RDS, RAM, KMS (nếu dùng), CloudMonitor, SLS; bật MFA và tránh dùng **root AccessKey**.
2. Đã chọn region hỗ trợ **ALB ít nhất 2 AZ, ECS instance types còn stock, RDS MySQL** đúng edition.
3. Kiểm tra **quota ECS, EIP, ALB, elastic IP, disk, security group** và số vSwitch; giới hạn tài khoản mới có thể thấp.
4. Xác định **DNS domain được kiểm soát** và TLS certificate hợp lệ cho HTTPS; không dùng `example.invalid` trong triển khai thật.
5. Xác định kênh quản trị an toàn: VPN, bastion, ECS Workbench/Session Manager hoặc Cloud Assistant. Nếu ECS không có public IP, không hứa sẽ `scp` trực tiếp từ laptop ngoài Internet.
6. Có budget và người chịu trách nhiệm thanh toán; hiểu **ECS compute/system disk, RDS/backup, ALB/EIP, network/NAT, log storage** đều có thể phát sinh phí.
7. Chuẩn bị bộ dữ liệu giả và tài khoản demo; **không sử dụng PII, tài khoản thanh toán hay credentials production**.
8. Có kế hoạch xóa tài nguyên sau lab, đặc biệt EIP, ALB, RDS test, backup snapshots và NAT Gateway.

### 4.2. Điểm kiểm soát

| Gate | Điều kiện đạt | Khi không đạt |
| --- | --- | --- |
| G0 — Authorization | Tài khoản lab/region/budget được cho phép | Không tạo resources; báo blocker đúng owner. |
| G1 — Network | VPC/vSwitch/SG/RDS internal routing rõ và riêng | Sửa CIDR/topology trước khi cài Java. |
| G2 — Data | RDS kết nối private, database account riêng, table tồn tại | Không đưa app vào ALB khi DB còn lỗi. |
| G3 — Compute | Cả hai ECS chạy đúng JAR và local health đạt | Không đăng ký backend lỗi vào server group. |
| G4 — Edge | HTTPS ALB thành công, health targets healthy | Kiểm tra listener/SG/health/source IP. |
| G5 — Reliability | Failover test, idempotency, rollback và logs đạt | Ghi No-Go hoặc giới hạn lab, không tuyên bố HA. |
| G6 — Cost/cleanup | Có cost review, tài nguyên test dọn sau nghiệm thu | Chưa đóng bài. |

## 5. Triển khai VPC/vSwitch và nguyên tắc phân tầng mạng

### 5.1. Tạo VPC và bốn vSwitch minh họa

Trong **VPC Console → VPCs → Create VPC**:

1. Chọn region đã được phê duyệt.
2. Đặt VPC CIDR `10.20.0.0/16` nếu không chồng lấn mạng hiện hữu.
3. Tạo hai **ALB vSwitches** ở hai zones và hai **app vSwitches** tương ứng; dùng các CIDR trong bảng mục 3.1.
4. Kiểm tra route table mặc định trong VPC và thiết kế egress. Một VPC không tự cung cấp đường Internet outbound cho private ECS chỉ vì có ALB public.
5. Gắn tags `project=orders-capstone`, `env=lab`, `owner=...` và `expiresAt=...` theo chính sách.

Nếu cần cài package trực tiếp trong máy private, lựa chọn **NAT Gateway + SNAT** cho egress có kiểm soát (có phí) hoặc chuẩn bị golden image và artifact thông qua kênh nội bộ đã được phép. **SNAT không mở inbound SSH**. Đường inbound quản trị nên là VPN/Workbench/Session Manager, không phải NAT DNAT công khai chỉ để chạy lab.

### 5.2. Network flow cần nghiệm thu

| Luồng | Source | Destination | Port | Tác vụ |
| --- | --- | --- | --- | --- |
| User → ALB | Client Internet được phép | ALB public DNS/EIP | TCP 443 | API HTTPS. |
| ALB → ECS | ALB local/backend source IP hợp lệ | ECS A/B private IP | TCP 8080 | Forward + health. |
| Admin → ECS | Bastion/VPN/management service | ECS private IP | TCP 22 hoặc kênh quản trị được hỗ trợ | Triển khai/debug. |
| ECS → RDS | ECS A/B private IP | RDS internal endpoint | TCP 3306 | JDBC TLS. |
| ECS → logging/secrets | ECS role + VPC/public endpoint được phép | SLS/ARMS/KMS endpoint | HTTPS/agent ports theo sản phẩm | Logs/telemetry/secret retrieval. |
| ECS → packages | Nếu cài qua Internet | Repositories | HTTPS 443 | NAT/SNAT **chỉ khi cần**. |

**Không có luồng “Internet → ECS:8080” hoặc “Internet → RDS:3306”.** Nếu test cho thấy các cổng này reachable trực tiếp, cần sửa Security Group/endpoint exposure trước khi hoàn thành G1.

## 6. Bảo mật tầng mạng: Security Groups, ALB và RDS whitelist

### 6.1. Security Groups có phạm vi rõ ràng

| SG | Inbound được phép | Outbound cần xét |
| --- | --- | --- |
| `SG-ALB` | TCP 443 từ đối tượng client. Với dịch vụ public có thể là Internet, nhưng phải bổ sung WAF/auth/rate limits trước khi dùng dữ liệu thật. | Backend TCP 8080 và các luồng cần thiết theo cơ chế SG/ALB edition. |
| `SG-ECS-App` | TCP 8080 **chỉ từ IP/CIDR nguồn thực của ALB**, TCP 22 chỉ từ bastion/VPN nếu dùng SSH. | RDS TCP 3306, monitoring/secrets, DNS/egress theo policy. |
| `SG-Admin` (nếu có bastion) | SSH từ dải IP quản trị cụ thể | SSH private tới ECS hoặc kênh management được phê duyệt. |

Một chi tiết quan trọng trong tài liệu ALB năm 2026: **ALB phiên bản nâng cấp** dùng **Local IP trong CIDR của ALB vSwitch** để giao tiếp backend và health check; **ALB chưa nâng cấp** có thể dùng nguồn `100.64.0.0/10`. Kiểm tra **Local IP/source thực** tại ALB console trước khi viết allow rules, không đoán nguồn là EIP public của ALB. Nếu backend bị chặn bởi iptables/SG, health sẽ fail dù ứng dụng listen. [ALB health check troubleshooting](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/how-do-i-troubleshoot-health-check-errors).

Đừng sử dụng `0.0.0.0/0` cho SSH/8080 chỉ để làm health pass. Security Group là **stateful**, còn vSwitch Network ACL (nếu bật) là **stateless**, vì vậy cần kiểm tra **cả chiều đi và ephemeral return ports** tại ACL.

### 6.2. RDS: private endpoint và whitelist

Tạo RDS for MySQL trong **cùng Alibaba Cloud account, region và VPC** với ECS để dùng internal endpoint. Tài liệu RDS October 2026 yêu cầu kiểm tra **instance running, database/account đã tạo và whitelist chứa private ECS IP**. [RDS internal connection](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-a-client-or-cli-to-connect-to-an-apsaradb-rds-for-mysql-instance).

Thao tác:

1. Trong RDS Console, ghi **internal endpoint và port** (thông thường 3306, nhưng phải đọc giá trị thực); không cần request public endpoint.
2. Tạo whitelist group chỉ cho phép `10.20.10.10/32` và `10.20.11.10/32` tương ứng IP **thực** của ECS A/B, hoặc liên kết đúng **ECS security group** vào RDS nếu phiên bản/engine hỗ trợ. Không bắt buộc bật cả hai cơ chế.
3. Nếu RDS đang dùng enhanced whitelist mode, chọn đúng **VPC-type group** cho kết nối private; cấu hình nhầm Classic có thể làm fail.
4. Tránh `0.0.0.0/0`: nó vô hiệu hóa ý nghĩa lọc nguồn. Nếu ECS IP bị thay đổi theo lifecycle, cập nhật whitelist theo automation và approvals, hoặc dùng SG association phù hợp.
5. Kiểm tra **từ từng ECS** bằng TCP test và query với tài khoản được phép. Tại RDS Console có thể dùng Data Management (DMS) để setup schema mà không yêu cầu public endpoint.

Một đặc điểm cần nhớ: **RDS whitelist và RDS SG association đều có thể hoạt động**, mỗi cơ chế mở thêm tập ECS được phép; đừng gắn SG quá rộng rồi nghĩ whitelist /32 vẫn giới hạn. [RDS IP whitelist](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-an-ip-address-whitelist-for-an-apsaradb-rds-for-mysql-instance), [RDS SG association](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/set-security-group).

### 6.3. RAM và bảo vệ credentials

- Cấp quyền tạo/sửa VPC/ALB/ECS/RDS theo **role riêng** và phạm vi tối thiểu; không dùng RAM root AccessKey.
- ECS có thể dùng **instance RAM role/STS** để truy cập OSS artifact hoặc KMS Secrets Manager theo resource scope, thay cho credentials tĩnh trong JAR.
- RDS **database username/password khác RAM credentials**; ứng dụng kết nối MySQL bằng tài khoản SQL riêng ít quyền.
- **Tách tài khoản migration/schema** khỏi tài khoản chạy API. Không cấp DDL/`ALL PRIVILEGES` cho `orders_app` chỉ vì lab thiếu quy trình.
- Khi chạy thực, lấy password từ **KMS Secrets Manager** hoặc cơ chế secret injection đã được phê duyệt; không commit vào Git, image, IaC variable plain text, logs hay shell history.
- Có **ActionTrail**, audit thay SG/whitelist/secret/RAM, MFA và review định kỳ.

## 7. Cấp phát ECS và RDS theo thứ tự giảm lỗi

### 7.1. Hai ECS Linux

Trong **ECS Console → Instances → Create Instance**:

1. Chọn region/VPC đã tạo; ECS A ở app vSwitch Zone A, ECS B ở app vSwitch Zone B.
2. Chọn Alibaba Cloud Linux/Ubuntu LTS tương thích Java 17+, OS 64-bit, size theo tải lab và có stock trong cả hai zones.
3. **Không cấp public IPv4** cho hai ECS trong thiết kế mục tiêu; quản trị qua private VPN/bastion/Workbench/Cloud Assistant.
4. Gắn `SG-ECS-App`; sử dụng **RAM instance role** khi cần đọc artifact/secrets và tránh RAM AccessKey tĩnh.
5. Gắn disk đủ cho OS, JVM, temporary files, log buffering; đặt OS hostname rõ như `orders-ecs-a`, `orders-ecs-b`.
6. Bật CloudMonitor, time synchronization, patch baseline; ghi lại private IP thật và mapping AZ.
7. Xác nhận login qua **đường quản trị được phép**, không bắt đầu bằng cách mở SSH inbound Internet.

Nếu cần cài Java từ package repo, bảo đảm có egress qua **NAT/SNAT được phê duyệt** hoặc sử dụng image đã chuẩn bị Java. Máy không có outbound access sẽ không tải dependency/package được; **ALB không phải NAT Gateway**.

### 7.2. Tạo RDS MySQL và database

Trong **RDS Console → Create Instance**:

1. Chọn MySQL 8.0, region và VPC khớp ECS; chọn HA Edition nếu rubric yêu cầu HA database.
2. Chọn instance size/disk theo ngân sách và load test, bật **backup** và encryption theo edition/chính sách.
3. Giữ DB ở private network; không yêu cầu public endpoint.
4. Tạo database `orders` với `utf8mb4`, quyền owner/migrator phù hợp.
5. Tạo `orders_app` chỉ có quyền **SELECT, INSERT, UPDATE, DELETE** trên bảng/schemas cần thiết.
6. Thiết lập whitelist/SG association cho hai private ECS IP, ghi internal endpoint.
7. Dùng DMS hoặc kênh DBA được phê duyệt để chạy SQL schema ở mục 9, sau đó thử query từ ECS.

Lưu ý một database **HA Edition** vẫn có chi phí và giới hạn khác Basic; phải có báo cáo lựa chọn, thay vì chỉ ghi “RDS đã bật HA nên mọi lỗi đều tự phục hồi”.

## 8. Thiết kế ứng dụng Spring Boot và API contract

### 8.1. Cấu trúc source đề xuất

```text
orders-api/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/com/example/orders/
│   │   │   ├── OrdersApplication.java
│   │   │   └── OrdersController.java
│   │   └── resources/
│   │       └── application.yml
│   └── test/java/com/example/orders/
│       └── OrdersControllerTest.java  # Tự bổ sung test
└── docs/
    ├── architecture.md
    ├── runbook.md
    └── evidence.md
```

Đây là **cấu trúc minh họa**, không phải yêu cầu Worker tạo những file này trong repository bài học. Trong lab thực, học viên tự triển khai các file source tại workspace dự án riêng. **Java 17** là mức tối thiểu hợp lý với Spring Boot 3.x; chọn bản Spring Boot 3.x đang được tổ chức hỗ trợ, không chép bản vá mới nhất một cách mù quáng khi công cụ và driver chưa tương thích.

### 8.2. Maven build file

Ví dụ `pom.xml` sử dụng **Spring Boot 3.5.8** làm phiên bản minh họa. Trước khi tạo project thật, đối chiếu version có sẵn và policy bảo mật tại [Spring Initializr](https://start.spring.io/) hoặc BOM của tổ chức; đây không phải khẳng định 3.5.8 là bản mới nhất tháng 11/2026.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.5.8</version>
        <relativePath/>
    </parent>
    <groupId>com.example</groupId>
    <artifactId>orders-api</artifactId>
    <version>0.0.1-SNAPSHOT</version>
    <properties>
        <java.version>17</java.version>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-jdbc</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-validation</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-actuator</artifactId>
        </dependency>
        <dependency>
            <groupId>com.mysql</groupId>
            <artifactId>mysql-connector-j</artifactId>
            <scope>runtime</scope>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
```

**Maven dependency versions** của Spring JDBC, Tomcat, validation và MySQL Connector/J được BOM quản lý; không khai báo tùy tiện nhiều versions làm mất đồng bộ. Sau khi chọn version cuối, chạy SCA/vulnerability scanning và lưu BOM/build checksum để có khả năng tái tạo.

### 8.3. Class khởi động

```java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrdersApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
```

### 8.4. Controller với JDBC và idempotency

Mục tiêu là code **ít phụ thuộc** nhưng chứng minh được database shared giữa hai ECS. Controller tạo order bằng **một câu INSERT nguyên tử với unique key**, sau đó đọc lại cùng idempotency key. Nếu key đã dùng cho payload khác, trả `409 Conflict`. Với dữ liệu nhiều tenant, phải gắn **tenant ID được xác thực** vào unique key và authorization kiểm tra quyền đọc; demo dưới đây giả định **một tenant thử nghiệm**.

```java
package com.example.orders;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;
import jakarta.validation.constraints.Size;
import org.springframework.dao.EmptyResultDataAccessException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/orders")
public class OrdersController {
    private final JdbcTemplate jdbc;

    public OrdersController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public record CreateOrderRequest(
            @NotBlank @Size(max = 128) String customerRef,
            @Positive long amountCents) { }

    public record OrderView(
            long id,
            String customerRef,
            long amountCents,
            String status) { }

    @PostMapping
    public ResponseEntity<OrderView> create(
            @RequestHeader("Idempotency-Key") String key,
            @Valid @RequestBody CreateOrderRequest request) {

        if (!key.matches("[A-Za-z0-9_-]{8,80}")) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Invalid idempotency key");
        }

        // The UNIQUE constraint in RDS prevents concurrent duplicates.
        // An existing key does not create a second order.
        jdbc.update("""
                INSERT INTO orders
                    (idempotency_key, customer_ref, amount_cents, status)
                VALUES (?, ?, ?, 'CREATED')
                ON DUPLICATE KEY UPDATE id = id
                """, key, request.customerRef(), request.amountCents());

        OrderView stored = findByKey(key);
        if (!stored.customerRef().equals(request.customerRef())
                || stored.amountCents() != request.amountCents()) {
            throw new ResponseStatusException(
                    HttpStatus.CONFLICT, "Idempotency key reused with another payload");
        }

        // For simplicity the demo returns 200 for both first and repeat calls.
        return ResponseEntity.ok(stored);
    }

    @GetMapping("/{id}")
    public OrderView get(@PathVariable long id) {
        try {
            return jdbc.queryForObject("""
                    SELECT id, customer_ref, amount_cents, status
                    FROM orders WHERE id = ?
                    """,
                    (rs, rowNum) -> new OrderView(
                            rs.getLong("id"),
                            rs.getString("customer_ref"),
                            rs.getLong("amount_cents"),
                            rs.getString("status")),
                    id);
        } catch (EmptyResultDataAccessException ex) {
            throw new ResponseStatusException(
                    HttpStatus.NOT_FOUND, "Order not found");
        }
    }

    private OrderView findByKey(String key) {
        return jdbc.queryForObject("""
                SELECT id, customer_ref, amount_cents, status
                FROM orders WHERE idempotency_key = ?
                """,
                (rs, rowNum) -> new OrderView(
                        rs.getLong("id"),
                        rs.getString("customer_ref"),
                        rs.getLong("amount_cents"),
                        rs.getString("status")),
                key);
    }
}
```

**Vì sao code trên dùng một SQL INSERT thay vì `synchronized`?** Mỗi ECS có một JVM riêng. Khóa Java trong ECS A không ngăn ECS B tạo đơn trùng. **UNIQUE constraint** ở RDS bảo vệ invariant khi hai request đồng thời vào hai máy. `ON DUPLICATE KEY UPDATE id=id` là kỹ thuật demo MySQL để bỏ qua insert trùng key mà không tạo bản ghi mới; vẫn có lock/DB permissions và chi phí write. Việc so payload giúp tránh việc dùng lại key sai. API production cần thêm TTL/retention cho idempotency records, authenticated tenant key và transaction/outbox nếu có nhiều bước/side effects.

**Giới hạn của ví dụ:** không có customer auth, rate limit, PII protection hoặc payment integration. `customerRef` là ID giả, không lưu tên/số điện thoại khách hàng. Nếu cho người dùng Internet công khai gọi `GET /api/orders/{id}` mà không có auth, đây sẽ là **lỗi truy cập dữ liệu**; trong lab phải giới hạn truy cập đến nhóm được phép và dùng dữ liệu giả. Phần mở rộng yêu cầu triển khai Spring Security và kiểm tra quyền chủ sở hữu.

## 9. Tạo database schema, tài khoản và hợp đồng dữ liệu

### 9.1. Migration SQL tối thiểu

Dùng **DMS hoặc một migration job được phê duyệt** với tài khoản **schema-migrator**, không dùng runtime account. Ví dụ MySQL 8.0, database `orders` đã tạo:

```sql
CREATE TABLE IF NOT EXISTS orders (
    id               BIGINT NOT NULL AUTO_INCREMENT,
    idempotency_key  VARCHAR(80) NOT NULL,
    customer_ref     VARCHAR(128) NOT NULL,
    amount_cents     BIGINT NOT NULL,
    status           VARCHAR(24) NOT NULL DEFAULT 'CREATED',
    created_at       TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (id),
    CONSTRAINT uq_orders_idempotency UNIQUE (idempotency_key),
    KEY idx_orders_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

**Nên** đặt schema vào migration file được review (Flyway `V1__create_orders.sql` hoặc Liquibase) và chạy một lần trong stage migration trước khi deploy, có owner/backup/rollback; `CREATE TABLE IF NOT EXISTS` chỉ giúp bootstrap, không thay schema versioning. Nếu dùng nhiều ECS và auto-run migrations ở mỗi startup, phải kiểm tra cơ chế locking/version compatibility, tránh hai phiên bản ứng dụng tranh nhau DDL.

### 9.2. Runtime DB user chỉ có quyền cần thiết

Tạo `orders_app` trong RDS Console theo chính sách account DB. Các quyền SQL cần thiết cho API:

| Privilege | Dùng làm gì? | Có nên cấp runtime? |
| --- | --- | --- |
| `SELECT` | Đọc order theo ID/idempotency key | Có |
| `INSERT` | Tạo order | Có |
| `UPDATE` | Phục vụ `ON DUPLICATE KEY UPDATE` và cập nhật trạng thái | Có |
| `DELETE` | Không dùng trong demo | **Không**, trừ khi nghiệp vụ yêu cầu và có audit |
| `CREATE/ALTER/DROP/GRANT` | Schema migration/admin | **Không** |
| RDS full admin | Quản trị instance/backup/users | **Không** |

Nếu dùng SQL `ON DUPLICATE KEY UPDATE`, database user cần các privileges tương ứng; kiểm chứng với DB account thật. **Không** chứa raw passwords trong SQL migration log, sample code, command line arguments hoặc tài liệu nộp. Credentials nên được cung cấp qua secret manager tại runtime.

### 9.3. Kiểm tra dữ liệu trước khi chạy ứng dụng

Với DMS hoặc connection từ một ECS thử nghiệm được cấp quyền:

```sql
USE orders;
SHOW TABLES;
SHOW CREATE TABLE orders;

-- Sau khi API tạo đơn trong lab:
SELECT id, idempotency_key, customer_ref, amount_cents, status
FROM orders
ORDER BY id DESC
LIMIT 10;

-- Một key không được tồn tại hơn một row:
SELECT idempotency_key, COUNT(*) AS total
FROM orders
GROUP BY idempotency_key
HAVING COUNT(*) > 1;
```

Truy vấn cuối phải trả **không có row**, và uniqueness của index là bằng chứng mạnh hơn một script test tuần tự. Với DB lớn, truy vấn group-by toàn bảng không phù hợp production; dùng query theo key, unique constraint và monitoring.

## 10. Cấu hình Spring Boot chạy an toàn trên ECS

### 10.1. `src/main/resources/application.yml`

```yaml
server:
  address: 0.0.0.0
  port: 8080
  shutdown: graceful

spring:
  application:
    name: orders-api
  lifecycle:
    timeout-per-shutdown-phase: 25s
  datasource:
    url: ${SPRING_DATASOURCE_URL}
    username: ${SPRING_DATASOURCE_USERNAME}
    password: ${SPRING_DATASOURCE_PASSWORD}
    hikari:
      maximum-pool-size: 8
      minimum-idle: 2
      connection-timeout: 3000
      validation-timeout: 1000

management:
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
  endpoints:
    web:
      exposure:
        include: health,info
```

**Các biến môi trường được inject ở lúc chạy**, không commit mật khẩu vào source. `server.address: 0.0.0.0` làm Spring Boot nhận TCP trên mọi interface IPv4 trong guest OS; **SG + host firewall** phải hạn chế port 8080 tới ALB, vì đây **không phải** cơ chế bảo mật riêng.

Đối với JDBC MySQL Connector/J 8+, dùng URL dạng:

```text
jdbc:mysql://<rds-internal-endpoint>:3306/orders?sslMode=VERIFY_IDENTITY&connectionTimeZone=UTC
```

Chỉ dùng `sslMode=VERIFY_IDENTITY` khi đã kiểm tra **CA truststore và hostname** của certificate RDS; nếu TLS handshake báo lỗi, sửa truststore/certificate/endpoint theo hướng dẫn nhà cung cấp, **không chuyển thành `useSSL=false` hay `trustServerCertificate=true`** để lờ lỗi trên production.

### 10.2. Health endpoint và giới hạn

- `/actuator/health/liveness`: process có đang sống đủ để tiếp tục không. **Đừng buộc toàn bộ ECS restart** chỉ vì RDS hỏng tạm thời.
- `/actuator/health/readiness`: readiness state để load balancer biết khi nào nên bắt đầu gửi traffic sau startup. Trong Spring Boot, probe readiness **không tự kiểm chứng DB ở mọi cấu hình**.
- `/actuator/health`: aggregate có thể bao gồm database health check và trả `503` khi DB không hoạt động. Cần phân biệt với **HTTP service alive**.

Trong **capstone**, health check ALB có thể dùng `/actuator/health/readiness` để xác nhận app đã khởi động và có listener. Song song, cấu hình **alert riêng cho RDS và business API**, không dùng một readiness probe duy nhất làm bằng chứng database/đơn hàng luôn đúng. Nếu tổ chức muốn readiness phụ thuộc RDS, phải thiết kế để tránh **toàn bộ targets unhealthy** khi DB outage; theo tài liệu ALB, trường hợp tất cả backend fail health check có **fail-open behavior** và ALB vẫn có thể phân phối requests. [ALB health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check).

### 10.3. Connection pool phải tính theo số ECS

Hai ECS mỗi máy `maximum-pool-size=8` có thể mở **16 DB connections** từ API, chưa tính DBA/DMS, migration và các service khác. Nếu tăng từ 2 lên 10 ECS, trần có thể lên 80. Đừng tăng Hikari pool khi API chậm do query locks; theo dõi RDS active connections, slow SQL, wait/IOPS và ALB p99. Mỗi replica nên kết nối **internal endpoint theo DNS**, không pin RDS IP vì IP có thể đổi trong maintenance/failover.

## 11. Build, test và xác minh artifact

### 11.1. Build tại CI hoặc máy phát triển được tin cậy

```bash
# Chạy ở root source project, Java 17+ / Maven phù hợp:
java -version
mvn -version

# Build có kiểm thử, không dùng skipTests cho đường phát hành.
# Maven verify bao gồm package lifecycle và Spring Boot repackaging:
mvn clean verify

# Ghi SHA-256 vào release manifest, không dựa vào tên file mutable:
sha256sum target/orders-api-0.0.1-SNAPSHOT.jar
```

Đối với CI nghiêm túc, dùng **Maven Wrapper đã kiểm chứng**, pin JDK/plugin dependency, chạy SCA/secret scan, lưu SBOM và artifact checksum; không đưa Maven build tool hoặc source code chưa kiểm duyệt lên từng ECS production để compile tự do. Lab có thể dùng build local, nhưng sản xuất nên có pipeline build **một lần**, deploy **cùng binary** tới hai backend.

### 11.2. Unit/integration tests cần có

| Tên test | Điều kiện |
| --- | --- |
| Request validation | `amountCents <= 0` hoặc thiếu `customerRef` bị trả 400. |
| New order | Gửi key hợp lệ, tạo và đọc lại order. |
| Retry idempotency | Hai request cùng key/payload cùng ID, DB row count = 1. |
| Key conflict | Cùng key, payload khác trả 409, không thay dữ liệu. |
| Concurrency | 10–20 requests cùng key đến hai replicas vẫn tạo một order. |
| DB unavailable | App trả lỗi có kiểm soát; logs không in password hoặc raw JDBC secrets. |
| HTTP health | Readiness chuyển đúng khi startup/shutdown; ALB không gửi quá sớm. |
| Artifact parity | SHA-256 của JAR trên ECS A và B bằng nhau cho cùng release. |

Unit tests có thể dùng mock `JdbcTemplate` để kiểm tra validation; **integration tests phải dùng MySQL semantics thật** (ví dụ MySQL test container trong CI hoặc RDS test) vì H2 khác MySQL ở `ON DUPLICATE KEY UPDATE`, locking và index behavior. Không chạy load test ghi dữ liệu vào RDS production.

### 11.3. Release manifest đơn giản

```yaml
release:
  service: orders-api
  version: "0.0.1"
  gitCommit: "<approved-commit-sha>"
  artifactName: orders-api-0.0.1-SNAPSHOT.jar
  sha256: "<actual-sha256-from-build>"
  javaVersion: "17"
  dbSchemaVersion: "V1"
  deploymentTarget: "ECS-A-and-ECS-B"
  approvedBy: "<release-role>"
```

Không ghi password, access token, secret names kèm nội dung nhạy cảm hay account root keys vào release manifest. Đối với sản xuất, chữ ký artifact (Sigstore/attestation), supply-chain provenance và artifact repository có kiểm soát là phần mở rộng cần thiết.

## 12. Chuẩn bị Linux ECS và cài runtime Java

### 12.1. Kết nối theo đường quản trị hợp lệ

Mặc định cả hai ECS **không có public IP**. Đăng nhập bằng một trong các phương án được phê duyệt:

- **Workbench/Session Manager/Cloud Assistant** khi ECS, RAM role và agent đáp ứng yêu cầu.
- **VPN hoặc bastion** trong VPC, SSH tới **private IP**. Bastion có SG riêng, authentication/MFA và audit.
- **Không** gắn EIP mở port TCP 22 tới Internet chỉ để `scp` JAR cho nhanh.

**Cloud Assistant** có thể chạy lệnh OS trên ECS Running mà không cần đăng nhập SSH, nhưng cần Cloud Assistant Agent hoạt động, quyền RAM và các giới hạn của công cụ; không phải nơi gửi secret bằng cách paste trực tiếp vào command logs. Xem [Send remote commands](https://www.alibabacloud.com/help/en/ecs/user-guide/send-remote-commands).

### 12.2. Cài Java và user chạy dịch vụ

Trên **mỗi ECS** (qua kênh admin đã được phép):

```bash
# Ví dụ Alibaba Cloud Linux / distro dùng dnf; với Ubuntu dùng apt
# và gói OpenJDK tương ứng. Cần network tới package repo hoặc image chuẩn.
sudo dnf install -y java-17-openjdk-headless
java -version

# User hệ thống không có shell đăng nhập:
sudo useradd --system --home-dir /opt/orders-api --shell /sbin/nologin orders

# Tách các thư mục release, config và runtime:
sudo install -d -o orders -g orders -m 0750 /opt/orders-api/releases
sudo install -d -o orders -g orders -m 0750 /var/lib/orders-api
sudo install -d -o root -g root -m 0750 /etc/orders-api
```

Nếu user `orders` đã tồn tại, không chạy `useradd` thêm lần nữa. Trên Ubuntu/Debian, `/usr/sbin/nologin` có thể là đường đúng; điều chỉnh theo OS image. **Không chạy Java service bằng root**. Nếu hệ thống dùng image hardened hoặc Java runtime khác, xác minh `java -version` và đường `/usr/bin/java` trước khi tạo unit file.

### 12.3. Nơi đặt runtime database credentials

Để học về `systemd EnvironmentFile`, một bài lab cô lập có thể cung cấp password qua file root-owned `0600`:

```bash
# File chỉ root đọc; thực hiện trên mỗi ECS test:
sudo install -m 0600 -o root -g root /dev/null \
  /etc/orders-api/orders-api.env

# Chỉnh bằng editor được phê duyệt, không echo password trong shell history:
sudoedit /etc/orders-api/orders-api.env
```

Nội dung file theo **mẫu biến**, không được sao chép placeholder thành mật khẩu thật:

```dotenv
SPRING_DATASOURCE_URL=jdbc:mysql://<RDS_INTERNAL_HOST>:3306/orders?sslMode=VERIFY_IDENTITY&connectionTimeZone=UTC
SPRING_DATASOURCE_USERNAME=orders_app
SPRING_DATASOURCE_PASSWORD=<INJECT_FROM_APPROVED_SECRET_CHANNEL>
```

Với môi trường **sản xuất**, đặt **KMS Secrets Manager + ECS RAM instance role** làm nguồn dữ liệu bí mật và dùng cách inject/rotate an toàn đã được phê duyệt (agent/sidecar/client SDK/secure file). File env root-owned vẫn là **plaintext secret trên disk**, có nguy cơ bị đọc qua root, image snapshot hoặc backup; không coi đây là giải pháp bí mật hoàn chỉnh chỉ vì có `chmod 600`. Tránh in `/etc/orders-api/orders-api.env`, `systemctl show ... Environment` hoặc dump process environment vào log/ticket.

**Không đặt raw password trong `ExecStart` hoặc lệnh `java -Dspring.datasource.password=...`**: command line có thể lộ qua process list/monitoring. Nếu DB password được rotate, cần kế hoạch reload/new connection với Hikari và kiểm tra hoạt động sau rotation.

## 13. Chuyển cùng một artifact lên ECS A/B

### 13.1. Hai phương án triển khai

| Phương án | Phù hợp | Lưu ý |
| --- | --- | --- |
| **SFTP/SCP qua VPN/bastion** | Lab đơn giản, có private network đã cấp quyền | Xác minh SSH host key, quyền file, checksum; không copy từ Internet vào private IP trực tiếp nếu không có route. |
| **OSS private artifact bucket + instance RAM role** | CI/CD/production, nhiều máy, artifact immutable | Dùng RAM role chỉ `oss:GetObject` trên prefix/release; chữ ký/checksum, tải qua OSS internal endpoint nếu hỗ trợ. |
| **Image baking** | Fleet nhiều ECS, cần runtime chuẩn và rollback nhanh | Tạo golden image có Java/agent; tránh bake secrets vào image. |

Nếu chọn OSS, chỉ upload **JAR đã build/test/scan** vào private bucket và cho máy **đọc đúng object key/version** theo RAM instance role. Không chép AccessKey dài hạn vào máy. OSS request/storage và KMS có thể phát sinh phí riêng. Đây là tùy chọn mở rộng; lab có thể chọn SCP qua private VPN để tập trung vào ALB/RDS.

### 13.2. Ví dụ chuyển qua SSH/VPN

Từ một máy quản trị **đang có private connectivity đến hai ECS**:

```bash
# Thay user/hosts và đường JAR bằng giá trị của lab.
# Xác minh host key trong known_hosts, không tắt StrictHostKeyChecking.
scp -i ~/.ssh/orders-lab -o StrictHostKeyChecking=yes \
  target/orders-api-0.0.1-SNAPSHOT.jar \
  ops@10.20.10.10:/tmp/orders-api-0.0.1.jar

scp -i ~/.ssh/orders-lab -o StrictHostKeyChecking=yes \
  target/orders-api-0.0.1-SNAPSHOT.jar \
  ops@10.20.11.10:/tmp/orders-api-0.0.1.jar
```

Sau khi chép, trên mỗi ECS:

```bash
# Kiểm tra hash với release manifest trước khi cài:
sha256sum /tmp/orders-api-0.0.1.jar

# Chỉ khi checksum đúng:
sudo install -o orders -g orders -m 0640 \
  /tmp/orders-api-0.0.1.jar \
  /opt/orders-api/releases/orders-api-0.0.1.jar

# Symlink current => release immutable.
sudo ln -s /opt/orders-api/releases/orders-api-0.0.1.jar \
  /opt/orders-api/current.new
sudo mv -Tf /opt/orders-api/current.new /opt/orders-api/current.jar

# Xóa bản tạm nếu không còn sử dụng (đã verify hash):
rm -f /tmp/orders-api-0.0.1.jar
```

Các đường dẫn và user chỉ là **ví dụ**. `ln -s` sẽ báo lỗi nếu `current.new` còn từ lần trước; kiểm tra/dọn **đúng file tạm** theo runbook trước khi chạy, không xóa cả thư mục releases. Lệnh `mv -Tf` dùng GNU coreutils trên Linux, tạo việc đổi symlink **atomic ở filesystem** nếu cùng filesystem. Trên production, giữ tối thiểu vài phiên bản JAR gần đây và manifest để rollback, có retention/owner.

**Checksum parity:** cả ECS A/B phải có cùng SHA-256 cho một release. Nếu chúng báo khác hash dù cùng tên file, dừng triển khai, tìm nguyên nhân artifact transfer/CI và **không đưa vào ALB server group**.

## 14. Cấu hình systemd và khởi động dịch vụ

### 14.1. Unit file `/etc/systemd/system/orders-api.service`

```ini
[Unit]
Description=Orders Spring Boot API
Wants=network-online.target
After=network-online.target

[Service]
Type=simple
User=orders
Group=orders
WorkingDirectory=/opt/orders-api
EnvironmentFile=/etc/orders-api/orders-api.env
ExecStart=/usr/bin/java -XX:MaxRAMPercentage=65.0 -jar /opt/orders-api/current.jar
Restart=on-failure
RestartSec=5
TimeoutStopSec=40
SuccessExitStatus=143
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=full
UMask=0027

[Install]
WantedBy=multi-user.target
```

Sao chép nội dung file bằng phương thức quản lý cấu hình có kiểm soát. Nếu triển khai bằng Cloud Assistant, tránh paste cả env secrets vào command script. Khi dùng service account `orders`, chỉ root có thể đọc file `EnvironmentFile` trước khi systemd khởi động process dưới user đó. Dùng file permissions và kiểm tra secret exposure như mục 12.3.

**Một điểm triển khai thực tế:** `-XX:MaxRAMPercentage=65.0` chỉ khống chế JVM heap dựa trên memory mà JVM nhận diện, không bao gồm metaspace, direct buffers, thread stacks, native libraries và agent; với ECS nhỏ, phải thử `-Xmx`/GC và quan sát tổng RSS thực tế. `Restart=on-failure` có thể tạo restart loop nếu DB credentials sai; thêm **alerts và giới hạn restart** nếu cần, đừng cho rằng auto-restart tự sửa mọi lỗi.

### 14.2. Quản lý service

Trên **từng ECS**, sau khi đã có config/JAR:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now orders-api

# Đọc trạng thái và logs, không in DB credentials:
systemctl status orders-api --no-pager
journalctl -u orders-api -n 100 --no-pager
sudo ss -lntp 'sport = :8080'

# Liveness/readiness từ ngay ECS:
curl --fail-with-body --connect-timeout 3 --max-time 8 \
  http://127.0.0.1:8080/actuator/health/liveness
curl --fail-with-body --connect-timeout 3 --max-time 8 \
  http://127.0.0.1:8080/actuator/health/readiness
```

Nếu health check **localhost** pass, vẫn phải kiểm tra kết nối vào **privateIP:8080** từ bastion/ALB path. `server.address=127.0.0.1` có thể làm localhost health thành công nhưng ALB unreachable. Trên ECS chỉ dùng Linux firewall, đảm bảo đúng allow cho backend port từ ALB sources; không mở port 8080 cho mọi IP.

### 14.3. Xác minh ECS → RDS

Trên ECS test (có `mysql` client/công cụ TCP phù hợp):

```bash
# DNS endpoint thực phải lấy từ RDS Console:
getent hosts <RDS_INTERNAL_HOST>
nc -vz -w 3 <RDS_INTERNAL_HOST> 3306

# Nếu dùng MySQL client và CA/trust đã cấu hình, cần dùng TLS
# và tài khoản runtime theo kênh quản lý secrets; không đặt password
# dạng -pPASSWORD hoặc vào shell history.
mysql --host=<RDS_INTERNAL_HOST> --port=3306 \
  --user=orders_app --password --ssl-mode=VERIFY_IDENTITY \
  --database=orders
```

Nếu MySQL client phiên bản hệ điều hành không hỗ trợ `--ssl-mode` hoặc thiếu CA, dùng **driver/truststore được kiểm chứng** thay vì tắt SSL; không ép lệnh từ ví dụ chạy bằng mọi giá. TCP/3306 thành công **chưa đủ**: còn quyền DB, whitelist đúng loại, TLS/certificate và schema.

### 14.4. Khởi động lỗi: bảng xử lý nhanh

| Triệu chứng | Kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `ClassNotFoundException` hoặc `no main manifest` | Artifact có được build bằng Spring Boot plugin không, Java version? | Build lại JAR từ CI đã duyệt, hash kiểm tra. |
| `Communications link failure` tới RDS | VPC/region, endpoint, whitelist, private routes, SG và TCP/3306 | Sửa **lớp mạng đúng nguyên nhân**, không request RDS public endpoint. |
| `Access denied for user` | Username/password, DB account privileges, hostname/whitelist | Chỉnh quyền tối thiểu/rotation đúng luồng, không log password. |
| `SSLHandshakeException` | RDS TLS endpoint/certificate/truststore/hostname | Cài đúng CA/truststore; không disable cert verify. |
| `Table 'orders.orders' doesn't exist` | Migration có chạy chưa, đúng database chưa? | Chạy schema migration bằng migrator identity; không grant DDL cho app. |
| `Address already in use :8080` | `ss -lntp`/PID và service khác | Chọn port đúng hoặc stop process ngoài ý muốn sau review. |
| Local health OK, ALB target unhealthy | Port binding, SG ALB Local IP, NACL/host firewall, health path | Test privateIP:8080 từ nguồn ALB hợp lệ. |
| App khởi động nhưng 5xx khi POST | SQL/constraints, DB connection pool, exception logs | Xem RDS/DAS và app logs đã che secrets. |

## 15. Tạo ALB, server group và HTTPS listener

### 15.1. Internet-facing ALB

Trong **ALB Console → Instances → Create ALB**:

1. Chọn **region/VPC** đã tạo.
2. Chọn **Internet network type**, ít nhất **hai availability zones** được hỗ trợ, mỗi zone một ALB vSwitch có đủ IP.
3. Cấp/đính kèm EIPs theo yêu cầu ALB; hiểu phí EIP, load balancing, LCUs và data transfer.
4. Đặt tên/tags, bật logging/monitoring phù hợp và gắn **SG-ALB** khi sản phẩm/edition hỗ trợ.
5. Lưu **ALB DNS name** để tạo DNS CNAME/A-record theo hướng dẫn tên miền thực; không hardcode các IP có thể thay đổi.

Nếu chỉ cần thử private HTTP trước khi có TLS, dùng **internal ALB trong mạng lab đóng kín**; **không publish một internet-facing HTTP listener nhận đơn thật**. Capstone yêu cầu hoàn thiện bằng **HTTPS 443** với cert hợp lệ trước nghiệm thu.

### 15.2. Server group cho ECS

Trong **ALB Console → Server Groups → Create Server Group**:

1. Chọn **Server group type: Server** (không phải IP/FQDN/Function Compute) khi đăng ký ECS trực tiếp; ECS instances trong **cùng VPC**.
2. Thêm **ECS A private backend port 8080**, ECS B private backend port 8080, weight tương đương (ví dụ 100/100) trừ khi có lý do khác.
3. Chọn protocol HTTP backend trong lab; nếu yêu cầu end-to-end TLS, dùng HTTPS backend với certificate/trust policy tương thích.
4. Bật **health checks**, chọn HTTP path `/actuator/health/readiness`, port 8080, expected success HTTP 200 và interval/threshold theo lab.
5. Xác minh cả hai targets **Healthy** sau khi app đã khởi động, từ đúng nguồn ALB.

Theo [ALB Server Groups](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-a-server-group), Server group kiểu Server dùng ECS/ENI/ECI trong cùng VPC; loại server group không thể đổi tùy ý sau tạo. Không thêm ECS trước khi test local health; thiếu port hoặc sai group type làm troubleshooting dài hơn.

### 15.3. ALB health check không phải application authentication

Health check HTTP:

| Tham số | Giá trị lab | Cần xác minh |
| --- | --- | --- |
| Protocol | HTTP | ECS backend đang nghe HTTP 8080, không phải TLS backend. |
| Health port | 8080 | Cả hai ECS mở port nội bộ. |
| Path | `/actuator/health/readiness` | Trả 200 khi app ready, không yêu cầu login. |
| Success codes | 200 | Không dùng redirect 302 tới trang login làm “healthy”. |
| Interval/threshold | Ví dụ 5–10 giây, 2–3 lần | Cân bằng phát hiện nhanh và false failures. |
| Target weight | 100/100 | Weight 0 có thể làm target không tham gia health checks. |
| Source IP | Local IP/vSwitch CIDR của ALB mới; trường hợp legacy có `100.64.0.0/10` | Đúng theo ALB instance type/console, SG/iptables không chặn. |

**Cảnh báo quan trọng:** theo tài liệu [ALB Health Checks, cập nhật tháng 11/2026](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check), khi **tất cả backend unhealthy**, ALB có thể **fail open** và vẫn route đến các targets thay vì trả lỗi ngay. Vì vậy một tình huống tất cả ECS báo NotReady không được coi là an toàn; phải có alert, rollback và kiểm tra cả **RDS/business path**.

### 15.4. HTTPS listener và TLS certificate

Trong **Listeners → Add Listener**:

1. Chọn HTTPS **TCP 443**.
2. Gắn chứng chỉ TLS hợp lệ trong **Certificate Management Service** hoặc chứng chỉ import được phép, với tên miền `orders.example.invalid` được thay bằng domain thật.
3. Chọn security policy/TLS versions hiện hành, tắt ciphers/versions yếu theo baseline bảo mật.
4. Forward mặc định tới server group `orders-api-sg`; bảo đảm không forward nhầm server group staging.
5. Nếu cần redirect HTTP→HTTPS, đánh giá một HTTP listener chỉ **redirect** và xử lý HSTS/proxy headers theo chính sách.
6. Cấu hình DNS cho hostname của bạn tới ALB theo hướng dẫn ALB và kiểm tra certificate subject/SAN.

Phải hiểu **TLS termination boundary**: nếu HTTPS dừng ở ALB rồi forward HTTP nội bộ, traffic **ALB→ECS không được mã hóa**. Với hệ yêu cầu end-to-end encryption, cấu hình backend HTTPS hoặc kiến trúc phù hợp, không tuyên bố mã hóa toàn tuyến chỉ vì client thấy khóa HTTPS.

### 15.5. Test HTTPS và phân phối traffic

```bash
# Thay domain bằng tên thật đã có DNS + certificate TLS hợp lệ:
curl --fail-with-body --connect-timeout 5 --max-time 15 \
  https://orders.example.invalid/actuator/health/readiness

# Không sử dụng -k/--insecure để bỏ qua TLS verification.
# Chạy nhiều GET/POST hợp lệ, kiểm tra ALB access logs/server logs
# để biết hai backend đều nhận request.
```

**Không xác nhận load balancing chỉ bằng response JSON giống nhau**: cả hai ECS chạy cùng JAR nên có thể trả y hệt. Dùng **ALB access logs, ECS process logs với instance/host metadata hoặc CloudMonitor** để chứng minh request đã được phân phối sang cả A/B. Không đưa private node ID ra public API production chỉ để nhìn bằng mắt; nếu lab muốn dùng debug header, chỉ bật trong môi trường test và gỡ trước go-live.

## 16. Kiểm thử end-to-end: ALB → ECS A/B → RDS

### 16.1. Điều kiện trước kiểm thử

Chỉ thực hiện trên domain **lab thật được ủy quyền**, không chạy các ví dụ `example.invalid` như đích thực và không gửi dữ liệu/đơn hàng khách hàng thật. Người thực thi cần xác nhận:

1. Hai ECS `Running` và service `orders-api` active.
2. Cả hai ALB backend targets `Healthy`.
3. RDS MySQL đang `Running`, schema `orders` hiện hữu và account runtime có quyền tối thiểu.
4. TLS certificate cho domain hợp lệ; không có bypass verification.
5. Network flow được kiểm tra: chỉ ALB public 443, ECS private 8080, RDS private 3306.
6. Log/metrics pipeline đã bật và đồng bộ mốc thời gian UTC.

### 16.2. Tạo đơn qua HTTPS

```bash
# Chạy từ client đã được phê duyệt, thay domain cho lab thật:
curl --fail-with-body --show-error --silent \
  -X POST "https://orders.example.invalid/api/orders" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: lab-order-key-0001" \
  -d '{"customerRef":"lab-customer-001","amountCents":125000}'
```

Response mẫu (ID thật có thể khác):

```json
{
  "id": 101,
  "customerRef": "lab-customer-001",
  "amountCents": 125000,
  "status": "CREATED"
}
```

Đọc lại:

```bash
curl --fail-with-body --show-error \
  "https://orders.example.invalid/api/orders/101"
```

Không sao chép số `101` cố định nếu database cấp ID khác; lấy **id trong response thực**. Xác minh row `orders.id` tương ứng qua DMS với tài khoản đủ quyền đọc. **Không coi kết quả POST 200 là đủ** nếu server trả dữ liệu JSON giả mà không ghi RDS.

### 16.3. Thử idempotency và payload conflict

1. Gửi lại **đúng payload và cùng `Idempotency-Key`** ít nhất 5 lần; response ID phải **không đổi**.
2. Dùng lại key đó với `amountCents` khác:

```bash
curl --show-error --silent --output /dev/null \
  --write-out 'HTTP=%{http_code}\n' \
  -X POST "https://orders.example.invalid/api/orders" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: lab-order-key-0001" \
  -d '{"customerRef":"lab-customer-001","amountCents":999999}'
```

Kỳ vọng HTTP **409**. Trong RDS, row cũ phải giữ nguyên `amount_cents=125000`. Tiếp theo, dùng **một key hợp lệ mới** cho một order khác, phải tạo ID mới. Test thêm validation:

| Trường hợp | Kỳ vọng |
| --- | --- |
| `amountCents=0` hoặc số âm | HTTP 400. |
| `customerRef=""` | HTTP 400. |
| Header thiếu `Idempotency-Key` | HTTP 400 theo Spring MVC mặc định. |
| Key sai format/độ dài | HTTP 400. |
| Một key cùng payload gửi lại | HTTP 200 cùng order ID. |
| Một key khác payload | HTTP 409, không update row cũ. |
| GET không có ID | HTTP 404. |
| Database không sẵn sàng | 5xx có kiểm soát và alert, không leak SQL/password. |

### 16.4. Đồng thời từ hai ECS

Chạy bài test **concurrent** qua ALB với cùng một key, lưu responses và bằng chứng backend access logs. Có thể dùng k6/JMeter/vegeta hoặc một script HTTP client; công cụ cần giới hạn concurrency theo capacity lab. Phương pháp:

1. Gửi khoảng **20 POST đồng thời** cùng `Idempotency-Key: lab-concurrent-key-001`, payload bất biến.
2. Xác minh ALB đã chuyển calls tới cả A/B bằng access logs/metadata.
3. Mọi response thành công trả **cùng order ID**; một vài request có thể timeout nếu lab quá tải, khi retry vẫn không tạo order mới.
4. DMS query:

```sql
SELECT COUNT(*) AS order_count,
       MIN(id) AS min_id,
       MAX(id) AS max_id
FROM orders
WHERE idempotency_key = 'lab-concurrent-key-001';
```

Kỳ vọng `order_count=1` và `min_id=max_id`. Nếu nhiều order tạo với một key, unique index/schema hoặc API flow đã sai; **không chấp nhận triển khai** dù ALB targets đều Healthy.

### 16.5. Chứng minh cả hai backend đều tham gia

Một cách có kiểm soát để đo:

- Trước test, lấy **ALB server group** có A/B healthy và weights tương đương.
- Gửi nhiều requests GET/POST với **các keys khác nhau khi muốn tạo dữ liệu**.
- So ALB access logs/host metadata/traces theo **backend private IP/instance ID**; loại trừ health-check requests.
- Nếu logs chỉ ghi một backend, xem weight, session stickiness, health, routing và distribution algorithm trước khi kết luận cân bằng tải bị lỗi. Số request ít có thể phân bố ngẫu nhiên lệch.
- Nếu cần test từng máy, gọi **privateIP:8080** từ bastion/VPC và kiểm tra cùng order ID từ mỗi backend; điều đó chứng minh shared RDS nhưng **chưa** chứng minh ALB phân phối.

**Hai bằng chứng khác nhau cần có:** (1) cả hai backend đọc cùng dữ liệu, (2) ALB thực sự định tuyến đến cả hai backend trong thử nghiệm.

## 17. Mô phỏng một ECS mất khả dụng

Đây là game day kiểm thử **tầng ứng dụng**; không tự coi như đã thử HA của RDS hay thảm họa toàn region. Chỉ làm trên lab được phép, không tắt instance production.

### 17.1. Chuẩn bị

- Bảo đảm ECS B một mình đủ capacity tại tải đang chạy; hai backend healthy.
- Có change ticket, người quan sát và phương án mở lại backend nhanh.
- Ghi baseline p95/p99, HTTP 5xx, RDS connections, ALB healthy server count.
- Xác minh việc dừng ECS A sẽ không làm mất **bất kỳ file/dữ liệu** chỉ có trên disk của nó; cả hai đã dùng cùng RDS.

### 17.2. Kịch bản lỗi một backend

```mermaid
sequenceDiagram
    participant C as Test Client
    participant A as ALB
    participant E1 as ECS A
    participant E2 as ECS B
    participant DB as RDS
    C->>A: POST /api/orders
    A->>E1: Forward
    E1->>DB: INSERT order
    DB-->>E1: Commit
    E1-->>C: Return order ID
    Note over E1: ECS A removed from group or stops
    A->>E1: Health check fails
    A->>E2: New requests after detection
    C->>A: GET /api/orders/{id}
    A->>E2: Forward to ECS B
    E2->>DB: SELECT order by ID
    DB-->>E2: Same committed row
    E2-->>C: HTTP 200 and same order
```

Các bước:

1. Tạo order qua ALB, lưu ID và response.
2. **Rút ECS A khỏi server group/đặt weight không nhận traffic** theo khả năng ALB và thay đổi có kiểm soát; hoặc giả lập process chết trong môi trường test.
3. Quan sát ALB `Healthy/Unhealthy` state, các requests đang xử lý có thể bị ngắt trong vài giây; không hứa zero dropped requests.
4. Gửi **GET order đã tạo** và các POST mới qua ALB; xác nhận ECS B tiếp tục đọc/ghi RDS.
5. Kiểm tra idempotency khi client retry request trước lúc ECS A dừng. **Cùng key không được tạo bản ghi trùng**.
6. Khởi động lại ECS A hoặc đăng ký lại nó sau khi local health pass; chờ ALB health xác nhận Healthy, kiểm tra cả A/B.
7. Đối chiếu error budget, thời gian phát hiện/chuyển tiếp, RDS connection spikes và App logs.

**Không** kết luận “HA đủ” nếu chỉ thử xóa một backend khi load 1 QPS: cần chứng minh **capacity** của ECS còn lại chịu tải theo SLO. Với chỉ hai ECS, bảo trì một máy đặt toàn bộ load lên máy kia; hãy đo peak và cân nhắc thêm replica cho production có yêu cầu cao.

### 17.3. Kiểm tra việc ALB fail-open

Trong lab **chỉ khi được phê duyệt**, mô phỏng cả hai endpoints health thất bại để quan sát behavior theo edition/config. Theo tài liệu, ALB có thể **fail open** và vẫn gửi request về các backend khi **tất cả** unhealthy; đây là tình huống phải có alert **all targets unhealthy** và rollback. Không cố tình làm điều này trên production và **không dựa vào ALB health check làm circuit breaker nghiệp vụ**.

## 18. Rolling deployment, rollback và migration an toàn

### 18.1. Đừng cập nhật cùng lúc hai ECS

Sử dụng **release JAR immutable** và giữ một backend phục vụ trong suốt quá trình:

```mermaid
flowchart TD
    A["Build/test/sign artifact v2"] --> B["Review DB backward compatibility + change plan"]
    B --> C["Drain/remove ECS A from ALB traffic"]
    C --> D["Deploy current.jar -> v2 on ECS A"]
    D --> E{"Local health + DB smoke PASS?"}
    E -->|No| R["Restore v1 symlink, restart, investigate"]
    E -->|Yes| F["Add ECS A back, wait ALB Healthy"]
    F --> G{"Canary SLO + correctness PASS?"}
    G -->|No| R
    G -->|Yes| H["Drain ECS B; deploy same v2 digest"]
    H --> I["Verify B healthy + both hashes"]
    I --> J["Observe p95/5xx/DB + document change"]
```

Đối với **hai ECS**, nếu ECS B không đủ tải một mình thì rollout theo từng backend vẫn có downtime/degradation. Có thể **bổ sung một ECS thứ ba tạm thời** hoặc triển khai blue/green fleet khi SLO cao. ALB deregistration/connection draining là quá trình bất đồng bộ; chờ kết nối đang phục vụ hoàn tất theo timeout thay vì rút đột ngột khi có giao dịch dài.

### 18.2. Ví dụ đổi phiên bản qua symlink

Trên ECS đã rút khỏi traffic, giả định `orders-api-0.0.2.jar` đã được upload, xác minh hash và đặt vào `releases`:

```bash
# Trên ECS A hoặc B, đã có artifact v2 được verify:
sudo install -o orders -g orders -m 0640 \
  /tmp/orders-api-0.0.2.jar \
  /opt/orders-api/releases/orders-api-0.0.2.jar

sudo ln -s /opt/orders-api/releases/orders-api-0.0.2.jar \
  /opt/orders-api/current.new
sudo mv -Tf /opt/orders-api/current.new /opt/orders-api/current.jar
sudo systemctl restart orders-api

systemctl status orders-api --no-pager
curl --fail-with-body --connect-timeout 3 \
  http://127.0.0.1:8080/actuator/health/readiness
```

Để **rollback đúng artifact** đã biết tốt:

```bash
# Chỉ thực hiện khi v1 còn hiện hữu và migration compatible:
sudo ln -s /opt/orders-api/releases/orders-api-0.0.1.jar \
  /opt/orders-api/current.rollback
sudo mv -Tf /opt/orders-api/current.rollback /opt/orders-api/current.jar
sudo systemctl restart orders-api

# Sau rollback kiểm tra lại cả API/DB và ALB backend health.
```

Đây là thao tác **thay đổi trạng thái**, cần chạy sau approval/maintenance window chứ không phải lệnh kiểm tra vô hại. Nếu restart trong khi backend còn nhận traffic, requests có thể bị lỗi. Chỉ đổi symlink không thay đổi process đang chạy; cần restart có kiểm soát.

### 18.3. Schema migration và giới hạn rollback

- Migration nên theo **expand → migrate → contract**: thêm cột có default/nullable, chuyển code đọc/ghi tương thích, cleanup cột cũ sau nhiều release.
- **Không** drop cột khi v1 vẫn có thể chạy trong thời gian canary/rollback.
- Rollback JAR **không rollback database data đã commit** hay side effects. Nếu đã thanh toán/đẩy message, cần reconciliation/idempotency.
- Tách credential migration khỏi runtime account; backup DB/restore-point và SQL review trước khi đổi schema.
- Với Flyway/Liquibase, lưu migration version và đối chiếu giữa ECS A/B; tránh tự chạy DDL không có owner khi mọi JVM start.

**Go/No-Go release** phải xét **dữ liệu và compatibility**, không chỉ `curl /health`.

## 19. Quan sát hệ thống: đo đúng đường lỗi

### 19.1. Những tín hiệu tối thiểu

| Lớp | Công cụ Alibaba Cloud/phương thức | Metrics/logs cần ghi |
| --- | --- | --- |
| Client/ALB | ALB Monitoring/Access Logs, CloudMonitor, SLS khi bật | Request count, HTTP 4xx/5xx, backend health, target distribution, duration. |
| Spring Boot | Actuator, JVM metrics, ARMS Application Monitoring khi tích hợp | QPS, error ratio, p95/p99, request trace, JVM heap/GC, thread pools. |
| ECS A/B | CloudMonitor, systemd journal/Logtail | CPU/RAM/disk/network, service restart, OOM, GC, disk full, artifact version. |
| RDS MySQL | RDS metrics, Database Autonomy Service (DAS) khi có | CPU, memory, active connections, slow SQL, locks, disk IOPS, backups, failovers. |
| Security/control plane | ActionTrail, RAM, SG/RDS change logs theo coverage | Ai đổi SG/whitelist/instance/role, thời gian và change ID. |
| Business correctness | API/database checks và synthetic transactions | Tạo/đọc đơn thành công, duplicate prevention, 5xx với POST, DB/ALB consistency. |
| Cost | Expenses and Costs → Cost Analysis | ECS/RDS/ALB/EIP/NAT/disks/SLS spend, tags và budget variance. |

Một Spring Boot starter Actuator **không tự bật ARMS/SLS/Prometheus**; nếu muốn metrics/traces, cần tích hợp agent/exporter, policy, endpoint và retention riêng. Tránh khai báo “đã giám sát” chỉ vì `/actuator/health` trả 200.

### 19.2. Log format và quyền truy cập

Ví dụ một dòng **log giả, không chứa dữ liệu nhạy cảm**:

```json
{
  "time": "2026-11-29T08:20:10Z",
  "service": "orders-api",
  "release": "0.0.1",
  "ecsInstance": "orders-ecs-a",
  "method": "POST",
  "route": "/api/orders",
  "status": 200,
  "durationMs": 38,
  "traceId": "9a6473409a8f40cda6933821183f18f7"
}
```

**Không log** `SPRING_DATASOURCE_PASSWORD`, Authorization headers, session cookies, raw SQL bind parameters có PII hoặc presigned URLs. Trace IDs chỉ dùng để liên kết giữa logs/traces; không đưa làm metric label cardinality cao. SLS Logstore cần retention/permissions; logs của systemd nếu chỉ nằm trên ECS sẽ bị mất khi disk/instance hỏng, nên có phương án tập trung logs trước nghiệm thu.

### 19.3. Cảnh báo theo SLO

| Alert | Trigger minh họa | Phản ứng |
| --- | --- | --- |
| ALB healthy target count | Giảm từ 2 xuống 1 | Page/on-call hoặc ticket theo impact, kiểm tra backend/service. |
| All backends unhealthy | Bằng 0 trong nhiều probe cycles | SEV cao vì ALB có thể fail open, xét dừng rollout/rollback. |
| HTTP 5xx/error budget | >1% trong 5 phút với traffic đủ lớn | Xem release, ALB, app logs và RDS saturation. |
| API p99 latency | >800 ms kéo dài 5 phút | Kiểm tra RDS locks, Hikari pending, CPU/memory, ALB timing. |
| RDS connection saturation | Tiến sát giới hạn instance hoặc Hikari pending tăng | Giảm concurrency/backpressure, kiểm tra leak và pool sizes. |
| ECS resource pressure | CPU throttle/heap/RSS/disk > baseline | Sửa capacity/hotspots, không reboot mù quáng. |
| Missing logs/metrics | SLS/ARMS ingestion gián đoạn | Điều tra telemetry trước khi kết luận hệ thống khỏe. |
| Backup failure | Backup không thành công hoặc quá hạn | DBA xử lý, không ghi RPO/RTO là đạt nếu chưa restore drill. |
| Budget anomaly | Chi phí tăng ngoài dự báo | Xem ALB/EIP/NAT/RDS disks/SLS và resources chưa cleanup. |

Các ngưỡng là **ví dụ** và phải hiệu chỉnh theo SLO, volume/seasonality, edition và nhu cầu doanh nghiệp. Alert phải có **người nhận, lịch trực, escalation và runbook**, không chỉ một email không được đọc.

## 20. Bảo mật và review kiến trúc trước go-live

### 20.1. Threat model ngắn

| Rủi ro | Bề mặt | Kiểm soát |
| --- | --- | --- |
| Không xác thực API khách hàng | Public ALB/`GET /api/orders/{id}` | **Dữ liệu giả và giới hạn lab**; trước production thêm Spring Security/OIDC, tenant authorization, WAF/rate limits. |
| Lộ RDS password | systemd EnvironmentFile, backups, logs | KMS Secrets Manager/instance role, least privilege, rotation, không print secrets. |
| Truy cập DB từ ngoài | RDS public endpoint/whitelist mở rộng | Private endpoint và whitelist /32/SG được duyệt; không cấp public DB. |
| Truy cập ECS trực tiếp | Public EIP/SG TCP 8080/22 | ECS private, VPN/management channel, SG source hẹp. |
| Lộ nội dung HTTP backend | ALB→ECS HTTP 8080 | Private VPC + SG, **backend TLS** nếu compliance yêu cầu encryption end-to-end. |
| Dependency/library CVE | JAR/Maven/JDK | SCA/SBOM, patch policy, checksum/signature, rollback. |
| SQL injection | API query theo input | `JdbcTemplate` parameter binding, validation, account SQL ít quyền. |
| Duplicate orders | Retry/ALB failover giữa hai JVM | RDS UNIQUE idempotency key, payload check, concurrency tests. |
| DDoS/cost abuse | Internet-facing ALB và unauth POST | WAF/rate limits/quotas và budget alert; không làm đơn thật trong demo. |
| Một ECS hỏng, mất dữ liệu | Disk local hoặc DB chỉ có một host | Shared RDS, backups, HA edition theo yêu cầu, recovery drill. |

### 20.2. “Private ECS” không đồng nghĩa đã bảo mật hoàn toàn

RDS, secrets, OS patching và SSH access vẫn phải được bảo vệ. Cần:

- Tách admin, runtime và DB migration identities.
- Dùng key SSH, MFA, kênh nội bộ, logs và lockout policy; không mở `22/3389` trên toàn Internet.
- Xác minh ALB TLS cert, backend source SG và host firewall; tránh cấu hình `0.0.0.0/0:8080`.
- RDS backup/restore, encryption at rest, TLS JDBC, IP whitelist và tài khoản riêng.
- Cập nhật JDK/OS packages, ứng dụng có `Non-root` service user, dùng `systemd` hardening phù hợp.
- Không hardcode instance private IP trong source; dùng RDS internal DNS endpoint và deploy config external.
- Kiểm tra **billing permissions, audit, credentials rotation, incident contacts** trước khi có người dùng thật.

## 21. RDS backup, restore và phục hồi khi một thành phần lỗi

HA ở tầng ECS/ALB không tự cung cấp **khả năng khôi phục dữ liệu**. Nếu một developer xóa nhầm bảng hoặc schema migration sai, RDS HA primary/standby có thể **đồng bộ luôn thao tác xóa sai**. Vì vậy backup/PITR/restore drill là phần bắt buộc của capstone.

### 21.1. Định nghĩa RPO và RTO

- **RPO (Recovery Point Objective):** cửa sổ mất dữ liệu tối đa mà business chấp nhận; ví dụ 15 phút chỉ khi backup/log retention và replication thực tế hỗ trợ.
- **RTO (Recovery Time Objective):** thời gian tối đa để khôi phục **chức năng tạo và đọc đơn thành công**, không chỉ thời gian RDS mới có trạng thái Running.
- **RDS HA:** giảm downtime do host/node failure trong phạm vi cấu hình; **không** thay backup chống xóa nhầm, hỏng logic hoặc ransomware.

Mục tiêu lab **minh họa**: RPO ≤15 phút, RTO ≤60 phút. Đây **không phải SLA Alibaba Cloud** và không tự đạt chỉ vì bật automated backup; cần **đo thực tế**. Nếu edition/retention không đạt RPO mục tiêu, ghi rõ "Not demonstrated" hoặc "FAIL" thay vì giả định.

### 21.2. Diễn tập restore không tác động production

1. Trên RDS **test**, tạo 10 đơn giả và ghi timestamp, số row, checksum mẫu.
2. Kiểm tra RDS backup jobs, data/log backup và retention theo engine/edition.
3. Chọn restore point hợp lệ, **restore vào instance hoặc môi trường cô lập**, không ghi đè instance đang phục vụ.
4. Dùng một app test/bastion được cấp quyền kết nối database đã restore; đối chiếu count và một số orders.
5. Tạo/đọc một đơn giả bằng phiên bản app tương thích schema sau restore.
6. Đo từ lúc bắt đầu recovery tới khi **HTTPS/API/business query** thành công: đây là observed RTO. Đo dữ liệu mới nhất được phục hồi để tính observed RPO.
7. Ghi những bước thủ công, quyền thiếu, endpoint/DNS cutover, chi phí instance backup/restore, và dọn instance test sau khi phê duyệt.

**Không** đồng nhất "có backup" với "có thể restore". Khi RDS instance mới được tạo, có thể cần thay DB endpoint/whitelist/accounts/SG, rotation secrets, kiểm tra application connection pool và cutover trong change plan.

### 21.3. Failure matrix toàn hệ thống

| Lỗi | Ứng dụng cần làm | Bằng chứng |
| --- | --- | --- |
| ECS A process chết | ALB chuyển request mới sang ECS B sau health detection; retry POST có idempotency | Error timeline, cùng order ID. |
| ECS A mất một AZ | ECS B ở AZ khác vẫn phục vụ khi ALB/RDS paths còn hoạt động | Zone placement và failover test. |
| ALB listener/SG sai | Phát hiện từ synthetic HTTPS/ALB health, rollback config | Change ID và TCP/HTTP probes. |
| RDS connection timeout | JDBC/Hikari timeout/reconnect có giới hạn, API báo lỗi chứ không trả thành công giả | RDS metrics, logs, 5xx, recovery timing. |
| RDS failover | Client dùng DNS endpoint, pool tạo connection mới, idempotent retry khi cần | Trace, DB connection events, data integrity. |
| Xóa nhầm dữ liệu/schema | Restore/PITR vào instance test rồi cutover có kiểm soát | Measured RPO/RTO và transaction checks. |
| Secret bị lộ | Thu hẹp role/rotate DB password, audit và điều tra | Incident ticket và logs đã bảo vệ. |
| Tăng traffic bất thường | Rate limiting, capacity và autoscaling strategy hoặc scale ECS fleet có review | p99/5xx/DB connections, budget. |

## 22. Troubleshooting: chẩn đoán theo tầng

Một hệ thống **ALB có DNS nhưng không ra được đơn** có thể hỏng ở rất nhiều lớp. Không sửa theo phỏng đoán hoặc mở toàn bộ ports.

### 22.1. Bảng lỗi thường gặp

| Triệu chứng | Lớp nghi vấn | Chẩn đoán | Không nên làm |
| --- | --- | --- | --- |
| DNS không phân giải | DNS/CNAME/domain | `nslookup`/`dig`, record và ALB DNS | Gắn EIP vào ECS để bypass ALB. |
| HTTPS/TLS error | ALB cert/listener/SNI | `curl -v`, subject/SAN, chain, TLS policy | `curl -k` rồi tuyên bố đã sửa. |
| HTTPS 503/502 | ALB server group/health/backend | ALB target health, group port, OS `ss -lntp` | Mở port 8080 ra Internet. |
| Cả A/B unhealthy | Source IP ALB SG, health path/status, process | ALB Local IP/vSwitch, SG, host firewall, health logs | Dựa vào fail-open để coi service vẫn tốt. |
| Local health OK, privateIP health timeout | Listener bind, SG/host firewall/NACL | `ss -lntp`, bastion TCP probe | Restart RDS không liên quan. |
| DB connect timeout | RDS private network/whitelist/SG | `getent hosts`, TCP 3306 từ từng ECS, RDS console | Request public RDS endpoint làm workaround. |
| `Access denied for user` | Runtime DB account | Credentials/privileges, secret rotation logs | Dùng root DB credentials trong app. |
| DB TLS hostname mismatch | TLS truststore/cert/endpoint | Certificate chain, DNS endpoint, Connector/J config | Tắt certificate validation. |
| `orders` table missing | Migration/schema | DMS `SHOW TABLES` và DB name | Grant DDL cho `orders_app` vô hạn. |
| ID trùng hoặc two inserts | Idempotency/unique key | DB `SHOW CREATE TABLE`, duplicate concurrent tests | Chỉ dùng `synchronized` ở một ECS. |
| Một ECS liên tục restart | systemd/JVM/OS | `journalctl`, heap/GC, memory/disk, unit file | Vội đổi ALB weights trước khi xem lỗi. |
| App khỏe nhưng không đọc được order đã ghi | Không cùng DB/schema/environment | Compare endpoint/config qua secret refs, query database | Copy local SQLite/DB file giữa hai ECS. |
| Billing vượt dự báo | ALB EIPs/NAT/RDS backup/ECS disks/log storage | Cost Analysis/tags/instance inventory | Dừng RDS production ngay để giảm phí. |

### 22.2. Quy trình quyết định

```mermaid
flowchart TD
    A["Client HTTPS thất bại"] --> B{"DNS/TLS tới ALB OK?"}
    B -->|Không| C["DNS, ALB listener, certificate"]
    B -->|Có| D{"ALB targets healthy?"}
    D -->|Không| E["ALB source IP, backend SG, host firewall, path"]
    D -->|Có| F{"GET/POST API OK?"}
    F -->|Không| G["App logs, JDBC, RDS SG/whitelist/SQL"]
    F -->|Có| H{"Retry cùng key và đọc qua B đúng?"}
    H -->|Không| I["RDS UNIQUE key, shared state, schema, idempotency"]
    H -->|Có| J["Đi tiếp load/failover/rollback/cost gates"]
```

**Một phép thử không đủ kết luận:** `localhost:8080` trả 200 chỉ chứng minh JVM listener còn hoạt động tại loopback; TCP privateIP từ ALB vẫn có thể bị SG/host firewall chặn, và DB có thể hỏng trong khi readiness pass.

### 22.3. Ba công cụ hỗ trợ điều tra

- **ECS VNC/Workbench/Cloud Assistant:** tiếp cận OS khi SSH không hoạt động, theo quyền RAM và agent.
- **CloudMonitor/RDS/DAS/SLS/ARMS:** phân biệt hệ thống nghẽn CPU, DB pool, SQL, network hoặc app exception.
- **ALB health/access logs và NIS/Network Connectivity Diagnostics** (nếu được hỗ trợ): xác minh backend source/port và cấu hình route/SG; NIS dựa trên phân tích cấu hình, **không thay TCP data-plane test**.

### 22.4. Incident timeline mẫu

```text
INC-ORDERS-CAPSTONE-001  (LAB, UTC)
10:00 client POST timeout; ALB 5xx tăng
10:02 on-call acknowledges; scope = orders-api staging
10:04 ALB shows ECS A unhealthy, ECS B healthy
10:05 ECS A journalctl: Spring Boot app crash after bad config
10:07 Stop rollout; keep B serving; compare app config vs v1
10:10 Restore v1 on A; local readiness pass
10:12 ALB A healthy again; execute GET/POST with test data
10:15 Error rate back to baseline; close mitigation
10:40 Postmortem: missing config validation gate
```

Không ghi root cause trước khi đủ bằng chứng; các mốc trên là **giả lập**. Trong incident thực, cần incident commander, communication và escalation theo severity.

## 23. Chi phí, năng lực và cleanup

### 23.1. Những khoản phải dự toán

| Khoản | Điều tạo phí | Cơ hội tối ưu sau khi nghiệm thu |
| --- | --- | --- |
| **ECS A/B** | vCPU/RAM tính theo loại instance, thời gian chạy và billing method | Right-size từ metrics, release instance lab khi xong. |
| **System disks/ESSD/snapshots** | Dung lượng, disk tier, snapshots/retention | Dọn artifacts/snapshots test theo policy. |
| **ALB + EIPs** | Load balancer instance/LCU, public EIP/data transfer | Không để ALB idle sau khi kết thúc lab. |
| **RDS MySQL** | Instance compute, disk/backup, HA edition | Chọn SKU phù hợp test, nhưng đừng làm sai HA rubric. |
| **NAT Gateway/SNAT** (nếu dùng) | NAT instance, EIP, data transfer | Dùng golden image/OSS internal transfer nếu hợp kiến trúc. |
| **CloudMonitor/SLS/ARMS** | Logs/metrics/traces, retention và tính phí theo dịch vụ | Giảm log volume không cần thiết, vẫn bảo toàn audit. |
| **DNS/TLS/WAF** | Domain, certificate dịch vụ thương mại nếu áp dụng, WAF | Dùng sản phẩm/edition theo yêu cầu bảo mật và budget. |
| **Network/data transfer** | Internet egress, cross-zone/cross-region theo dịch vụ | Đánh giá path, cache, deployment/backup traffic. |

**Không đưa một bảng giá cố định** vì giá Alibaba Cloud thay đổi theo **region, edition, billing method, promotions, discounts và quotas**. Dùng **Pricing Calculator/console** của tài khoản, ghi currency và thời gian trích giá trong báo cáo.

### 23.2. Công thức dự toán

```text
Expected monthly cost =
  (ECS A + ECS B compute + system disks)
  + (ALB + EIPs + data transfer)
  + (RDS instance + storage + backups)
  + (NAT / observability / other service fees)
  - (eligible discounts / credits actually applied)

Cost per 1,000 successful orders =
  (total allocated monthly cost / successful orders in month) × 1,000
```

Nếu chỉ chạy capstone vài ngày, chuẩn hóa chi phí theo **giờ chạy thực** và so với monthly projection tách biệt. `Cost Analysis` có **độ trễ billing**; ngay sau khi dừng ECS hoặc xóa ALB, hóa đơn có thể chưa phản ánh. Đừng tuyên bố “lab không tốn tiền” chỉ vì tài khoản chưa hiển thị invoice ngay.

### 23.3. Cảnh báo budget và tags

Áp dụng các tag/resource groups như:

```yaml
project: orders-capstone
environment: lab
owner: team-learning
cost-center: training
expiresAt: "2026-12-06"
```

Đây là **metadata mẫu**, phải map vào cơ chế tag thực tế của từng resource. Trong **Expenses and Costs**, bật cost allocation tags nếu muốn phân bổ theo team/service. Thiết lập budget/alerts và người nhận trước khi tạo resources; cấp quyền billing **read-only** cho người học nếu tổ chức yêu cầu.

### 23.4. Cleanup theo đúng phụ thuộc

Sau khi thu thập bằng chứng và người chấm đã chấp thuận:

1. Xác nhận không còn client/test job thật, dừng sinh request.
2. Xuất **logs, cost report, release manifest** theo retention; tuyệt đối không xuất secrets vào hồ sơ nộp.
3. Gỡ listener/targets/server group theo thứ tự sản phẩm yêu cầu rồi **delete ALB**; xác minh EIPs tự cấp hoặc giữ lại không còn tạo phí.
4. Gỡ ECS/ENI/disks theo chính sách; **release ECS test** chứ không chỉ stop khi không còn cần, và kiểm tra disk/snapshot orphan.
5. Xóa/giữ **RDS test** theo chính sách dữ liệu; xóa snapshots/backups tự tạo nếu không cần retention.
6. Xóa NAT Gateway/EIP, VPN/bastion test, CloudMonitor custom alerts/SLS resources thử nghiệm khi không dùng.
7. Xóa các SG/vSwitch/VPC **chỉ khi không còn tài nguyên phụ thuộc**; không xóa VPC dùng chung.
8. Thu hồi runtime DB accounts, RAM policies/instance roles test và secret versions nếu nhiệm vụ hoàn tất.
9. Kiểm tra **Cost Analysis và instance inventory** sau độ trễ cập nhật để xác nhận không còn phí phát sinh bất ngờ.

**Không xóa tài nguyên production hoặc tài nguyên dùng chung.** Việc delete RDS/OSS/backup có thể không đảo ngược được. Nếu bài lab dùng môi trường chung, tag "owner/project" và danh sách tài nguyên được phê duyệt phải là nguồn xác nhận cleanup.

## 24. Kế hoạch thực hiện dự án theo các mốc kiểm chứng

Đây là khung tổ chức công việc, không phải yêu cầu phải hoàn thành theo số giờ cố định:

| Giai đoạn | Công việc | Definition of Done |
| --- | --- | --- |
| **P0 — Design** | Architecture diagram, CIDR/AZ plan, network trust boundaries, estimate | Review diagrams và budget PASS. |
| **P1 — Infra** | VPC/vSwitches, ECS A/B private, RDS internal, SG/whitelist | TCP paths chính xác, không open DB/8080 public. |
| **P2 — Data/app** | SQL schema, DB account, Spring Boot code, unit/integration tests | Source build, tests và SQL CRUD PASS. |
| **P3 — ECS runtime** | Java, systemd, JAR checksum, env/secret provisioning | Cả hai local readiness PASS, artifact hash trùng. |
| **P4 — Edge** | ALB server group, health check, HTTPS listener, DNS/cert | Cả hai targets Healthy, HTTPS POST/GET PASS. |
| **P5 — Reliability** | Concurrency, fail-one-ECS, rolling deployment, rollback, restore drill | Business correctness và SLO trong giới hạn. |
| **P6 — Operability** | Logs/metrics/alert, on-call/runbook, cost report | Người khác tái hiện được triage, bill owner rõ. |
| **P7 — Handover** | Demo, evidence, rubric, open risks và cleanup | Checklist có chữ ký đánh giá, không còn leak/chi phí test. |

### 24.1. Một người có thể triển khai, nhưng nên chấm theo vai

Trong một nhóm học 2–4 người, gợi ý phân nhiệm:

- **Cloud infrastructure:** VPC, ALB, ECS, SG, RDS private, cost.
- **Backend:** Spring Boot/JDBC, schema, validation, idempotency, tests.
- **SRE/QA:** systemd, logging, rollout/rollback, load/fault test, runbooks.
- **Security/Data reviewer:** TLS, RAM, secrets, DB privileges, backup/restore.

Nếu một học viên làm toàn bộ, vẫn cần bản **handover cho người khác** đủ chi tiết để vận hành. Không đánh giá chỉ bằng video thao tác một lần trên máy của người triển khai.

## 25. Rubric đánh giá dự án (100 điểm)

Điểm chỉ được cấp khi có **bằng chứng từ hệ thống** hoặc tài liệu có thể kiểm chứng; ảnh chụp bảng điều khiển đơn lẻ không đủ chứng minh hành vi đầu cuối.

| Nhóm đánh giá | Điểm tối đa | Tiêu chí |
| --- | ---: | --- |
| **Kiến trúc và mạng** | 20 | Sơ đồ chính xác (5), hai zones/vSwitch và ECS private (5), ALB public + RDS private (5), SG/whitelist/traffic matrix có lý giải (5). |
| **Ứng dụng và dữ liệu** | 20 | Spring Boot build/test chạy được (5), API/SQL đúng (5), idempotency và concurrent correctness (5), validation/schema-account/migration (5). |
| **Triển khai và ALB** | 20 | Hai ECS cùng artifact/checksum (5), `systemd` non-root và config ngoài JAR (5), ALB HTTPS+health checks (5), chứng minh A/B đều nhận traffic (5). |
| **Bảo mật** | 15 | TLS và không public 8080/3306 (5), quyền RAM/DB tối thiểu (5), secrets/logs/SSH được bảo vệ (5). |
| **Độ tin cậy** | 15 | Fail-one-ECS có business check (5), rolling deployment+rollback (5), backup/restore và RPO/RTO có bằng chứng (5). |
| **Vận hành, chi phí và bàn giao** | 10 | Logs/metrics/alerts/runbook (5), cost estimate, cleanup và báo cáo rõ ràng (5). |
| **Tổng** | **100** | |

### 25.1. Điều kiện loại trực tiếp hoặc giới hạn điểm

Bất kể tổng điểm cao, dự án **chưa đạt production readiness** nếu có một trong các vấn đề nghiêm trọng sau:

- RDS cho phép `0.0.0.0/0` hoặc có public endpoint không được phê duyệt; ECS 8080 hay SSH/RDP mở public không có lý do và guardrails.
- Hardcode DB password/AccessKey trong Git/JAR, public log, screenshots, CI artifacts.
- Chưa có HTTPS/certificate hợp lệ nhưng tuyên bố public service an toàn.
- API dùng dữ liệu thật nhưng thiếu authentication/authorization hoặc có lỗ hổng đọc đơn người khác.
- Không có ít nhất một bài kiểm tra **shared RDS state** từ hai backend.
- Chưa thử rollback hoặc backup/restore nhưng tự kết luận hệ thống đáp ứng SLA HA/DR.
- Không thể xác định ai sở hữu tài nguyên và cách dọn **các tài nguyên phát sinh phí**.

Nếu mục đích chỉ là **demo chức năng** (không phải production readiness), vẫn có thể chấm theo các mục đạt nhưng **phải ghi rõ giới hạn** và biện pháp bổ sung trước khi có dữ liệu người dùng thật.

### 25.2. Cách lưu minh chứng

| Mã | Bằng chứng | Định dạng gợi ý |
| --- | --- | --- |
| EV-01 | Architecture diagram, CIDR, RACI và trust boundaries | PNG/SVG + design.md. |
| EV-02 | ECS A/B instance IDs/zone/private IP, không có public IP | Inventory có che thông tin nhạy cảm. |
| EV-03 | SG/whitelist đúng scope và RDS internal endpoint | Network table + sanitized console screenshots. |
| EV-04 | Source, Maven test report, artifact SHA-256 | Git commit, build logs, release manifest. |
| EV-05 | `systemd` active, local/private health trên cả hai ECS | Lệnh kiểm tra và sanitized logs. |
| EV-06 | ALB HTTPS listener, cả hai targets Healthy | ALB console + TLS verification. |
| EV-07 | POST/GET qua HTTPS, idempotency và 409 conflict | HTTP transcripts **không có PII/secrets**. |
| EV-08 | Requests phân phối qua A/B, backend outage vẫn đọc cùng order | ALB access logs/metrics và SQL count. |
| EV-09 | Rolling update/rollback theo phiên bản/checksum | Change record và response SLO timeline. |
| EV-10 | RDS restore/backup drill với observed RPO/RTO | Drill report và dữ liệu giả. |
| EV-11 | Monitoring, alert test, triage runbook | Dashboard, alert receipt và incident record. |
| EV-12 | Dự toán trước, bill thực tế/cost report sau và cleanup | Cost Analysis sau data freshness. |

**Hạn chế lộ thông tin:** ảnh chụp dashboard có thể chứa account ID, internal endpoints, IP nhân sự, DB query text hoặc credentials. Chỉ chia sẻ trong lớp/workspace được phép và che các trường không cần thiết; **không chụp/đính kèm plaintext secret**.

## 26. Bài thực hành theo từng chặng

### Bài A — Từ sơ đồ tới mạng hoạt động

1. Vẽ sơ đồ mục 3 theo region/AZ thực được chọn; liệt kê VPC, vSwitch và CIDRs không chồng.
2. Tạo VPC/vSwitches và SG với traffic matrix; ghi nguồn ALB Local IP có trong console.
3. Tạo ECS A/B private và chứng minh **không có public IPv4**.
4. Tạo RDS MySQL private cùng VPC, xác minh không có public endpoint và whitelist chỉ có ECS private IP/SG scope.
5. Từ mỗi ECS dùng TCP test RDS/3306; từ Internet chứng minh không truy cập được ECS:8080/RDS:3306 (không quét IP không được phép).

**Nghiệm thu:** sơ đồ và thực tế khớp nhau; SG/RDS access được review, không có lối vào quản trị public vô ý.

### Bài B — API và database thực

1. Tạo source/pom/application.yml theo mục 8–10 và database schema qua migrator/DMS.
2. Chạy `mvn clean verify`; bổ sung unit/integration test validation, uniqueness và conflict.
3. Chạy service trên một ECS bằng database account runtime ít quyền; chứng minh POST tạo row ở RDS.
4. Thử 20 concurrent POST cùng idempotency key; SQL query phải thấy **một order**.
5. Thử key cũ với payload khác; HTTP 409 và row gốc không thay đổi.
6. Ghi nhận query logs/latency ở RDS/DAS nếu được quyền.

**Nghiệm thu:** mã chạy được trên Java 17+, DB state đúng, không dùng in-memory state làm source of truth.

### Bài C — Deployment giống nhau trên hai máy

1. Build một JAR, ghi SHA-256 và release manifest.
2. Đưa JAR tới ECS A/B qua VPN/bastion hoặc OSS private/instance RAM role.
3. Cài Java, tạo user non-root, systemd unit, cấu hình DB URL/username/secret theo đúng quyền.
4. Chạy health tại localhost và privateIP:8080 qua VPC; đo start/stop time, log.
5. So hash JAR và schema version hai máy; không để ECS B dùng binary cũ ngoài kế hoạch.
6. Thử reboot **một ECS test** và xác nhận `systemd enable` tự khởi động lại; không reboot cả hai cùng lúc.

**Nghiệm thu:** cả hai máy chạy cùng JAR/config contract, quá trình phục hồi sau restart được ghi.

### Bài D — ALB HTTPS và backend health

1. Tạo ALB Internet-facing hai zones, EIPs/DNS và SG phù hợp.
2. Đăng ký hai ECS backend trong Server group với port 8080; cấu hình health `/actuator/health/readiness`.
3. Sửa SG-ECS để chỉ nhận backend traffic từ ALB source IP/CIDRs đúng instance type.
4. Tạo HTTPS listener/certificate và DNS record domain lab.
5. Truy cập HTTPS từ máy client được phép, tạo và đọc đơn; kiểm chứng TLS hostname, 443 và cả A/B trong ALB logs.
6. Kiểm tra certificate fail/TLS mismatch trong staging giả lập (không làm yếu security) và viết runbook khôi phục.

**Nghiệm thu:** cả hai targets Healthy, HTTPS hợp lệ và không mở backend port public.

### Bài E — Load, idempotency và mất một backend

1. Thiết lập load test nhẹ có số request/concurrency và dữ liệu giả rõ ràng.
2. Lưu baseline p50/p95/p99, 5xx, RDS connections, CPU/RAM ECS, target healthy count.
3. Giảm traffic hoặc rút ECS A ra khỏi server group test, đo thời gian ALB phát hiện và availability của B.
4. Gửi retry cùng key trong sự cố, đối chiếu order count = 1.
5. Đưa ECS A trở lại, kiểm chứng cả hai backend và so p95/p99 trước/sau.
6. Đề xuất capacity headroom khi mất một ECS ở mức peak, hoặc nhu cầu bổ sung replica.

**Nghiệm thu:** một backend phục vụ được yêu cầu trong giới hạn đã công bố, không có đơn trùng/mất dữ liệu.

### Bài F — Release v2 và rollback

1. Tạo phiên bản v2 có thay đổi được test bằng unit/integration tests.
2. Ghi artifact hash/v2 release, giữ JAR v1 để rollback.
3. Drain ECS A, deploy v2, test local+ALB canary; nếu pass thì deploy ECS B.
4. Giả lập một lỗi config v2 **chỉ ở staging**, đặt rollback trigger theo 5xx/p99.
5. Khôi phục symlink v1 đúng quy trình, kiểm tra API và database schema compatibility.
6. Ghi change ticket, thời gian rollback, người phê duyệt và hành động cải tiến pipeline.

**Nghiệm thu:** rollback được chạy thật, không chỉ có mô tả “có thể rollback”.

### Bài G — Database restore và bàn giao

1. Ghi nhận RDS backup policy và cấu hình retention/HA/instance size.
2. Tạo 10 orders giả, ghi restore point/time/checksum.
3. Restore trên instance thử nghiệm cô lập và chạy SQL/API smoke test; đo RPO/RTO.
4. Tạo dashboard và một cảnh báo test (ALB unhealthy target hoặc DB connectivity).
5. Lập runbook xử lý 503/DB timeout, credential rotation và deployment rollback.
6. Tính cost per 1.000 requests/đơn thành công bằng số liệu giả/real bill đã được quyền; cập nhật cleanup checklist.

**Nghiệm thu:** có report/links và một người khác dựa vào đó thực hiện được một kiểm tra độc lập.

### Checklist nghiệm thu tổng hợp

- [ ] Có xác nhận account/region/budget, quota/instance types và hai availability zones.
- [ ] Architecture diagram mô tả đúng **client→ALB HTTPS→ECS A/B private→RDS private**.
- [ ] Security Groups, vSwitches, RDS whitelist giới hạn đúng source/port; không public 8080/3306.
- [ ] Hai ECS chạy cùng JAR đã test, SHA-256 khớp và `systemd` non-root, tự start khi reboot.
- [ ] DB schema đúng, runtime SQL privileges tối thiểu, database credentials được bảo vệ.
- [ ] HTTPS cert hợp lệ; cả hai ALB targets healthy và access logs chứng minh phân phối A/B.
- [ ] POST/GET hoạt động; retry cùng idempotency key không tạo duplicate, khác payload 409.
- [ ] Khi rút một ECS, ECS còn lại vẫn đọc/ghi RDS trong guardrail; đã đo error/latency.
- [ ] Có kế hoạch deployment từng backend và **rollback JAR thực nghiệm**.
- [ ] Có backup/restore RDS vào instance cô lập, đo RPO/RTO hoặc ghi rõ chưa đạt.
- [ ] Có logs/metrics/alerts, incident ownership, runbook và test alert route.
- [ ] Có báo cáo chi phí/budget và cleanup; không còn resource lab ngoài danh sách được giữ.
- [ ] Không có password/AccessKey/raw token hoặc PII trong repo, screenshots, logs hoặc release manifest.
- [ ] Có hồ sơ evidence theo mã EV-01 đến EV-12, giải thích các giới hạn chưa giải quyết.

## 27. Câu hỏi tự kiểm tra

1. Vì sao nên để hai ECS backend ở **hai availability zones** nhưng vẫn cần tính capacity khi mất một máy?
2. Public ALB khác public ECS ở đâu, và vì sao ECS backend có thể không cần public IPv4?
3. Vì sao RDS nên dùng internal endpoint cùng region/VPC với ECS thay vì request public DB endpoint?
4. ALB listener HTTPS:443 và ECS backend HTTP:8080 khác nhau về ranh giới mã hóa như thế nào?
5. RDS whitelist /32 cho hai ECS IP và whitelist toàn VPC CIDR có trade-off gì?
6. Vì sao ALB health checks có thể fail khi backend SG chặn **ALB Local IP** mà không phải EIP public?
7. Nếu mọi backend unhealthy, có thể chắc chắn ALB sẽ dừng gửi request không? Tại sao phải cảnh báo riêng?
8. Vì sao khi dùng hai ECS, chỉ dùng `synchronized` trong Java không đủ đảm bảo không tạo order trùng?
9. `ON DUPLICATE KEY UPDATE id=id` cùng UNIQUE index giải quyết điều gì, và tại sao phải từ chối reused key với payload khác?
10. Đọc một order tạo qua ECS A từ ECS B chứng minh điều gì? Nó có chứng minh load balancing tự động không?
11. Vì sao health `readiness` trả 200 chưa chắc RDS đã khỏe hoặc business API đã đúng?
12. Khi Spring Boot bind `127.0.0.1:8080`, tại sao local curl 200 nhưng ALB backend có thể unhealthy?
13. Vì sao dùng cùng SHA-256 trên cả ECS A/B tốt hơn dùng cùng filename JAR?
14. Dùng `systemd` dưới user root khác với service user không có quyền đăng nhập ra sao?
15. Vì sao file `EnvironmentFile` mode `0600` vẫn chưa phải giải pháp quản lý secret production hoàn chỉnh?
16. Vì sao không nên truyền password bằng tham số command line hoặc ghi vào `application.yml` trong Git?
17. RDS Basic Edition và HA Edition khác nhau thế nào về failure model? Có thể kết luận zero downtime không?
18. Vì sao phải tách DB migration identity và runtime account?
19. Khi RDS failover, điều gì xảy ra với JDBC connections và transaction đang chạy?
20. Rollback Java JAR có tự khôi phục schema/database row đã thay đổi không?
21. Làm thế nào để chứng minh một đợt deployment không làm mọi backend mất cùng lúc?
22. Thử lỗi một ECS ở 1 QPS có đủ chứng minh đạt SLO tại peak 200 QPS không?
23. Vì sao “có RDS backup” không đồng nghĩa RTO 60 phút được chứng minh?
24. Cần những nguồn log/metric nào để phân biệt ALB 503 do SG, ECS crash và RDS timeout?
25. Nếu báo cáo Cost Analysis chưa giảm ngay sau khi xóa lab resource, có thể kết luận cleanup thất bại ngay không?
26. Một API demo không có auth trả thông tin order theo ID, cần làm gì trước khi đưa vào production với dữ liệu thật?
27. Những tài nguyên nào có thể tiếp tục phát sinh phí **sau khi ECS đã Stopped**?
28. Người chấm có thể xác minh idempotency bằng SQL như thế nào?
29. Khi security review phát hiện RDS whitelist `0.0.0.0/0`, có nên bỏ qua để kịp hạn demo không?
30. Tại sao một capstone tốt phải có **runbook/cleanup/cost evidence** bên cạnh source code và screenshot ALB healthy?

## 28. Tài liệu tham khảo

Các tài liệu sau đến từ Alibaba Cloud, Spring và Kubernetes/Java ecosystem. Chỉ sử dụng chức năng theo **region, edition, version và chính sách tài khoản thực tế**; cập nhật có thể thay đổi kể từ tháng 11/2026.

1. [Alibaba Cloud ALB — Create and manage ALB instances](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-alb-instances) — tạo internet-facing ALB, zones/vSwitches, EIP và địa chỉ IP.
2. [Alibaba Cloud ALB — Create and manage server groups](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-a-server-group) — gắn ECS backend, port, weights và group type.
3. [Alibaba Cloud ALB — Configure health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check) — HTTP health check path, thresholds, source IP và fail-open.
4. [Alibaba Cloud ALB — Troubleshoot health check failures](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/how-do-i-troubleshoot-health-check-errors) — ALB Local IP/vSwitch CIDR so với legacy source.
5. [Alibaba Cloud ALB — Add ALB to Security Group](https://www.alibabacloud.com/help/en/slb/application-load-balancer/add-an-alb-instance-to-a-security-group) — lớp SG cho ALB.
6. [Alibaba Cloud RDS MySQL — Create RDS instance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/create-an-apsaradb-rds-for-mysql-instance-1) — chọn region/VPC, edition, AZ, storage và backup.
7. [Alibaba Cloud RDS MySQL — Connect by CLI/client](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-a-client-or-cli-to-connect-to-an-apsaradb-rds-for-mysql-instance) — internal endpoint, whitelist và user.
8. [Alibaba Cloud RDS MySQL — Internal/public endpoints](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/view-and-change-the-internal-and-public-endpoints-and-port-numbers-of-an-apsaradb-rds-for-mysql-instance) — endpoints/ports theo edition.
9. [Alibaba Cloud RDS MySQL — Configure IP whitelist](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-an-ip-address-whitelist-for-an-apsaradb-rds-for-mysql-instance) — IP allowlist và enhanced whitelist mode.
10. [Alibaba Cloud RDS MySQL — Associate ECS Security Groups](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/set-security-group) — kiểm soát access theo ECS SG.
11. [Alibaba Cloud RDS MySQL — Troubleshoot connection failures](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/troubleshoot-failures-in-connecting-to-an-apsaradb-rds-for-mysql-instance) — VPC/whitelist, lỗi account, timeout.
12. [Alibaba Cloud ECS — Connect to an ECS instance](https://www.alibabacloud.com/help/en/ecs/user-guide/connect-to-instance) — Workbench, SSH, VNC và private management.
13. [Alibaba Cloud ECS — Use Cloud Assistant](https://www.alibabacloud.com/help/en/ecs/user-guide/send-remote-commands) — chạy commands không tương tác, agent/instance prerequisites.
14. [Alibaba Cloud ECS — Security Group rules](https://www.alibabacloud.com/help/en/ecs/user-guide/security-group-rules) — stateful inbound/outbound, priority và source CIDRs.
15. [Alibaba Cloud VPC — VPC overview](https://www.alibabacloud.com/help/en/vpc/product-overview/what-is-vpc) — private networking, route tables và vSwitches.
16. [Alibaba Cloud VPC — Network ACL](https://www.alibabacloud.com/help/en/vpc/network-acl-overview) — stateless filters và return path.
17. [Alibaba Cloud NAT Gateway — Overview](https://www.alibabacloud.com/help/en/nat-gateway/product-overview/what-is-nat-gateway) — SNAT outbound cho private ECS.
18. [Alibaba Cloud RDS for MySQL — Backup and recovery](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/backup-and-restoration) — data backup, log backups/PITR và restore.
19. [Alibaba Cloud RDS for MySQL — Restore full data](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-full-data-of-an-apsaradb-rds-for-mysql-instance) — thử restore tại instance khác, recovery.
20. [Alibaba Cloud ARMS — Application Monitoring](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/application/) — tracing, JVM và ứng dụng.
21. [Alibaba Cloud SLS — Log Service overview](https://www.alibabacloud.com/help/en/sls/product-overview/what-is-log-service) — tập trung log, retention và alert.
22. [Alibaba Cloud CloudMonitor — Overview](https://www.alibabacloud.com/help/en/cms/product-overview/what-is-cloudmonitor) — metrics/alarms cho ECS/RDS/ALB.
23. [Alibaba Cloud Expenses and Costs — Cost Analysis](https://www.alibabacloud.com/help/en/user-center/cost-analysis/) — phân tích actual spend, cost allocation và data freshness.
24. [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) — application properties và môi trường.
25. [Spring Boot — Actuator health endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) — liveness/readiness, security và exposure.
26. [Spring Boot — Production-ready features](https://docs.spring.io/spring-boot/reference/actuator/index.html) — health/metrics và operations.
27. [Spring Framework — JDBC abstraction](https://docs.spring.io/spring-framework/reference/data-access/jdbc/core.html) — `JdbcTemplate`, parameter binding, transactions.
28. [MySQL 8.0 — INSERT ON DUPLICATE KEY UPDATE](https://dev.mysql.com/doc/refman/8.0/en/insert-on-duplicate.html) — atomic unique-key conflict behavior.
29. [systemd — systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html) — service lifecycle/restart/ExecStart.
30. [Alibaba Cloud RAM — RAM roles for ECS](https://www.alibabacloud.com/help/en/ram/user-guide/use-an-instance-ram-role-by-calling-api-operations) — temporary credentials và instance identity.
