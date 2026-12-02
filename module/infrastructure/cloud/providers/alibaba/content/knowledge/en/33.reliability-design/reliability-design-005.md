# Thiết kế DR cho lớp mạng, ứng dụng và dữ liệu trên Alibaba Cloud

## 1. Mục tiêu và tình huống

Trong mô-đun **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng, vận hành và bảo vệ ứng dụng trên Alibaba Cloud, từ tài khoản, RAM, VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless, tích hợp sự kiện, giám sát và kiểm soát chi phí. Ở chương **Thiết kế độ tin cậy**, trọng tâm là khả năng tiếp tục phục vụ khi một thành phần, một Availability Zone (AZ) hoặc toàn bộ region bị gián đoạn.

Bài **Thiết kế DR cho lớp mạng, ứng dụng và dữ liệu** hướng dẫn thiết kế **Disaster Recovery (DR)** theo hướng đầu cuối: người dùng phải tìm được điểm vào còn hoạt động, ứng dụng ở vùng dự phòng phải sẵn sàng, và dữ liệu vùng đó phải **đủ mới, nhất quán, có quyền giải mã, và được phép nhận ghi**. Chỉ có một bản sao dữ liệu hoặc một cluster dự phòng chưa đủ tạo thành hệ thống DR.

Sau bài học, người học có thể:

1. Phân biệt **High Availability (HA)**, **Disaster Recovery (DR)**, backup, multi-zone và multi-region.
2. Xác định **failure domain**, RPO, RTO, mức độ dịch vụ tối thiểu và chính sách failover/failback.
3. Thiết kế DR cho **mạng** bằng Global Traffic Manager (GTM) 3.0, ALB, VPC, CEN/VPC Peering, WAF, DNS và health check.
4. Thiết kế DR cho **ứng dụng** Java Spring Boot chạy trên ECS/Auto Scaling hoặc ACK/GitOps; xử lý session, secret, container image và external dependencies.
5. Thiết kế DR cho **dữ liệu** với RDS MySQL Multi-zone HA, DTS cross-region synchronization, RDS cross-region backup, OSS CRR/versioning, backup/PITR và khả năng chống lỗi logic.
6. Lập runbook **failover và failback** có fencing, chọn nguồn sự thật, dữ liệu kiểm chứng, giới hạn tự động hóa và nghiệm thu.
7. Xây dựng bài kiểm thử DR thực tế có số đo RPO/RTO, guardrail, cảnh báo và đánh giá chi phí.

### 1.1. Tình huống xuyên suốt

Hệ thống cửa hàng trực tuyến có:

- API `https://api.shop.example` và ứng dụng **Spring Boot order-service** phục vụ tạo, tra cứu đơn hàng.
- Ứng dụng chạy trên **ACK** hoặc **ECS Auto Scaling** phía sau **Application Load Balancer (ALB)**.
- Đơn hàng, thanh toán, idempotency keys và transactional outbox ở **ApsaraDB RDS MySQL**.
- Hóa đơn/tệp ở **Object Storage Service (OSS)**.
- Tích hợp bên ngoài: email, cổng thanh toán, event/queue và hệ thống xác thực.

Mặc định production chạy ở **Region A**, **Region B** làm vùng dự phòng. Một sự cố có thể khiến Region A không còn nhận traffic. Đội vận hành phải chuyển người dùng sang Region B mà không tạo đơn hàng trùng, không khiến hai vùng cùng ghi vào database khác nhau, không thất lạc liên kết từ đơn hàng tới hóa đơn OSS, và có thể quay lại Region A sau khi ổn định.

**Phạm vi:** kiến trúc tham chiếu và quy trình học tập. Các tên region, CIDR, thời gian, số lượng replica và tài nguyên trong ví dụ đều là giả định; phải kiểm tra mức hỗ trợ dịch vụ, region, quota và gói dịch vụ trước khi triển khai thật.

## 2. Nền tảng DR: khác gì so với HA?

**High Availability (HA)** nhằm giảm gián đoạn khi một node/instance/zone lỗi, thường ưu tiên tự động phục hồi trong cùng vùng địa lý. **Disaster Recovery (DR)** là khả năng đưa nghiệp vụ trở lại hoạt động sau sự cố lớn: mất zone hoặc region, lỗi mạng diện rộng, sai thao tác dữ liệu, thậm chí một số dạng xâm nhập/phá hoại.

**Backup** giúp chọn lại dữ liệu ở thời điểm trước sự cố; **replication** duy trì bản sao cập nhật tương đối gần thời gian thực, thường dùng để giảm thời gian failover. Replication bất đồng bộ không tự bảo vệ trước xóa nhầm hoặc ransomware vì dữ liệu hỏng có thể đã được sao chép. Snapshot là recovery point tại một thời điểm, không tự chạy ứng dụng ở site dự phòng.

| Tình huống | Multi-AZ HA | Cross-region DR | Backup/PITR |
| --- | --- | --- | --- |
| Một pod/ECS lỗi | Thường xử lý tốt nếu có redundancy | Không cần chuyển region | Không phải tuyến chính |
| Một AZ mất | Có thể xử lý nếu app và data phân bố đa AZ | Tuyến dự phòng nếu HA không đáp ứng | Giúp phục hồi state khi cần |
| Cả region mất | Không giải quyết được nếu mọi thành phần ở đó | **Tuyến chính** | Cung cấp recovery point vùng khác |
| SQL/ứng dụng xóa sai dữ liệu | Lỗi logic có thể lan sang standby | Replica cross-region cũng có thể nhận lỗi | **Cần** chọn recovery point trước sự cố |
| Credential cloud bị chiếm | Không đủ | Có thể cùng bị chiếm nếu dùng chung quyền | Cần bảo vệ backup, IAM/KMS, retention bất biến |
| WAN giữa A và B bị đứt | HA nội vùng vẫn có thể phục vụ | Rủi ro lag, phân hoạch mạng, split-brain | Giữ recovery points đã tạo |

### 2.1. Failure domains

Một **failure domain** là phạm vi có thể cùng hỏng do một nguyên nhân: process, VM, rack, AZ, region, account, mạng kết nối, DNS, CI/CD hoặc khóa KMS. Đừng coi các bản sao đặt ở hai Availability Zones là đủ độc lập trước mất toàn region.

```text
Cấp 1: Process/Pod       -> restart, readiness, graceful shutdown
Cấp 2: ECS/Host/Node     -> redundancy, Auto Scaling, node pools
Cấp 3: Availability Zone -> multi-AZ ALB, app replicas, RDS HA
Cấp 4: Region            -> multi-region application + cross-region data
Cấp 5: Account/Identity  -> separated privileges, backup isolation, key governance
Cấp 6: Logical corruption-> versioning, retained backups, PITR, reconciliation
```

Một kiến trúc cross-region có thể vẫn có **single point of failure** khi cả hai region phụ thuộc một CI registry, một Secrets Manager/KMS key duy nhất không dùng được ở Region B, một database endpoint cũ, một API xác thực chỉ ở Region A, hoặc DNS không có health checking.

## 3. RPO, RTO, SLO và ngân sách phục hồi

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa chấp nhận mất tính theo thời gian. Ví dụ RPO mục tiêu **≤ 5 phút** cho đơn hàng có nghĩa site DR phải khôi phục trạng thái đủ gần thời điểm sự cố; đó **không** phải cam kết mặc định của DTS.
- **RTO (Recovery Time Objective):** thời gian tối đa chấp nhận từ khi gián đoạn đến khi nghiệp vụ hoạt động ở mức đã định. Ví dụ RTO **≤ 60 phút** phải bao gồm phát hiện, quyết định, chuyển data writer, khởi động ứng dụng, DNS/traffic và hậu kiểm.
- **SLO (Service Level Objective):** mục tiêu độ sẵn sàng/độ trễ/lỗi trong vận hành bình thường và sau DR; DR có thể cung cấp **degraded mode** đã chấp thuận, không nhất thiết bật mọi tính năng.
- **Recovery point thực tế:** đo từ giao dịch cuối đã **commit ở nguồn nhưng được xác minh tại đích** và thời gian xảy ra lỗi, không lấy “replication enabled” làm bằng chứng.
- **Recovery time thực tế:** đo từ thời điểm ảnh hưởng tới lúc nghiệp vụ đáp ứng tiêu chí đã thống nhất, không chỉ từ lúc operator nhấn nút failover.

Ví dụ ngân sách RTO **minh họa**, không phải SLA Alibaba Cloud:

| Giai đoạn | Ngân sách |
| --- | ---: |
| Phát hiện và xác định sự cố | 10 phút |
| Phê duyệt/khóa nguồn ghi, xác minh dữ liệu | 10 phút |
| Chuyển DB writer và cấu hình dependency | 15 phút |
| Bật app/ALB/GTM ở B và điều phối traffic | 10 phút |
| Kiểm thử nghiệp vụ, quan sát và xác nhận | 15 phút |
| **Tổng mục tiêu** | **60 phút** |

Nếu DNS resolver giữ bản ghi cũ lâu hơn TTL, replication lag lớn, hoặc phải restore DB nhiều terabyte, RTO thực tế có thể vượt ngân sách. Phải đo bằng diễn tập chứ không tuyên bố tự động đạt.

### 3.1. Xác định mức ưu tiên dịch vụ

| Chức năng | Mức ưu tiên | Có thể hoạt động trong DR hạn chế? |
| --- | --- | --- |
| Xem catalog/sản phẩm | Cao | Có thể dùng cache/OSS replica nếu dữ liệu không quá cũ |
| Đăng nhập/tra cứu đơn | Cao | Chỉ khi identity và DB nguồn đọc nhất quán, quyền hợp lệ |
| Tạo đơn / thanh toán | Rất cao nhưng rủi ro dữ liệu lớn | Chỉ bật khi **một data writer** đã sẵn sàng; nếu không, tạm **read-only** |
| Xuất hóa đơn | Trung bình | Có thể trì hoãn có audit, không tạo hóa đơn trùng |
| Email/notification | Thấp hơn | Hàng đợi và retry sau, giữ idempotency |
| Báo cáo/BI | Có thể giảm | Hoãn batch nặng để bảo toàn RDS DR capacity |

Không dùng cùng một RPO/RTO cho mọi dữ liệu; có thể bảo đảm **không tạo đơn hàng trùng** quan trọng hơn việc báo cáo thống kê cập nhật tức thì.

## 4. Chọn mô hình: multi-AZ, pilot light, warm standby hay active-active

### 4.1. Bốn mô hình phổ biến

| Mô hình | Region B có gì? | Ưu điểm | Đánh đổi |
| --- | --- | --- | --- |
| **Backup/restore (cold)** | IaC, backup, keys và quy trình dựng khi cần | Chi phí thấp hơn | RTO dài, phụ thuộc thời gian phục hồi tài nguyên |
| **Pilot light** | Các thành phần nền tảng thiết yếu, data backup/replica; app còn tối thiểu | Cân bằng chi phí và tốc độ khởi động | Cần scale-out, kiểm tra capacity và image availability |
| **Warm standby (active-passive)** | App và data ở B chạy với công suất hạn chế; A là writer chính | RTO thường tốt hơn, dễ kiểm soát một writer | Trả phí tài nguyên dự phòng, phải đồng bộ liên tục |
| **Hot standby / active-active** | Nhiều thành phần ở cả A và B sẵn sàng nhận traffic | RTO tiềm năng thấp | Chi phí cao, nhất quán dữ liệu và split-brain phức tạp |

**Đề xuất mặc định cho ví dụ giao dịch:** **active-passive warm standby**: A xử lý ghi bình thường, B giữ ứng dụng, artifact và dữ liệu gần mới nhất, nhưng **chỉ được bật ghi khi đã fencing A và xác nhận B là nguồn sự thật**. Không mô tả **active-active đa region có hai writable MySQL độc lập** là cấu hình đơn giản; điều này cần kiến trúc conflict resolution hoặc cơ sở dữ liệu phân tán có bảo đảm nhất quán phù hợp.

### 4.2. HA multi-AZ là nền trước khi đầu tư cross-region

Một region production thường có:

- **ALB internet-facing** với các zone/vSwitch theo edition và hỗ trợ.
- **ACK worker nodes** hoặc **ECS Auto Scaling** trải qua ít nhất hai AZ.
- **RDS MySQL High-availability/Multi-zone** theo edition, primary/secondary khác zone; ứng dụng tự reconnect khi primary/secondary switchover.
- Security groups, private subnets, NAT/egress và workload resources có cấu hình tương thích.

Multi-zone không làm mất mọi sự cố vì routing, shared region services và database logical error vẫn có thể ảnh hưởng toàn region.

## 5. Sơ đồ tham chiếu DR hai region

### 5.1. Kiến trúc tổng thể

```mermaid
flowchart TB
  User["Clients / Mobile / Partners"] --> DNS["Global Traffic Manager 3.0<br/>DNS health-based routing"]
  DNS -. "DNS answer: Region A" .-> ALBA["ALB + WAF in Region A"]
  DNS -. "DNS answer sau failover: Region B" .-> ALBB["ALB + WAF in Region B"]

  subgraph A["Region A — PRIMARY"]
    ALBA --> APPA["ACK/ECS order-service<br/>Multi-AZ"]
    APPA --> DB_A[("RDS MySQL primary + local HA")]
    APPA --> OSS_A[("OSS invoice bucket")]
    APPA --> EXT_A["Queue / identity / payment integration"]
  end

  subgraph B["Region B — WARM STANDBY"]
    ALBB --> APPB["ACK/ECS order-service<br/>Multi-AZ, DR mode"]
    APPB --> DB_B[("RDS MySQL DR destination")]
    APPB --> OSS_B[("OSS replicated bucket")]
    APPB --> EXT_B["DR-compatible dependencies"]
  end

  DB_A -->|"DTS async sync (nếu hỗ trợ)"| DB_B
  OSS_A -->|"OSS CRR async"| OSS_B
  DB_A -->|"Data+log backup → cross-region backup"| BK["Retained recovery points"]
  BK -. "Restore khi cần" .-> DB_B
  Images["Git + IaC / Container Registry replication"] -. "Same approved release" .-> APPA
  Images -. "Same approved release" .-> APPB
```

**Diễn giải chính xác:**

- **GTM 3.0 là dịch vụ DNS**, trả về endpoint phù hợp sau health checks và policy; **không proxy HTTP request**. Client kết nối trực tiếp tới ALB của region được phân giải.
- **ALB/WAF có deployment và cấu hình riêng theo region**; không giả định WAF ở Region A bảo vệ ALB Region B.
- **RDS Multi-zone** xử lý lỗi AZ **trong region**, còn RDS vùng DR (hoặc DTS task) phục vụ chiến lược **cross-region**.
- **OSS CRR** đồng bộ object bất đồng bộ; phải chọn rule xóa, versioning và quyền replication.
- **Cross-region backup** là tuyến khôi phục khi replica không dùng được hoặc bị lỗi logic; backup không phải một writer/reader đang trực tiếp phục vụ requests.
- **Region B** phải có đủ network, certificates, IAM, keys, registry images, secrets, DNS và outbound connectivity để hoạt động độc lập khi A mất.

Sơ đồ chỉ minh họa cách liên kết dịch vụ; không đại diện cho mọi khả năng tích hợp đồng bộ hoặc độ trễ đã được bảo đảm.

### 5.2. Luồng thời gian chuẩn

```text
Bình thường:
  DNS/GTM -> ALB-A -> APP-A -> RDS-A (writable)
                              -> OSS-A
                              -> events/third parties
  A -> DTS -> RDS-B (standby; chưa cho app ghi)
  A -> CRR -> OSS-B
  App-B được triển khai + kiểm thử, chưa nhận write traffic

Sự cố Region A:
  Detect -> Incident Commander -> FENCE WRITES A
  -> đối chiếu DTS/CRR lag, chọn authoritative state
  -> promote RDS-B / mở writer-B theo sản phẩm
  -> bật DR app readiness / kiểm tra độc lập
  -> GTM chuyển endpoint sang ALB-B
  -> smoke tests, canary traffic, xác minh business invariants
```

Trong một số mô hình, không thể tự động **fence** A khi mất liên lạc vì A có thể còn phục vụ một nhóm client. Vì vậy, hãy thiết kế policy khi gặp **network partition**: tránh hai writable primaries bằng quyền ghi ở application/gateway/database, phương án drain traffic và xác nhận điều kiện an toàn trước khi promote B. Nếu không thể xác nhận, ưu tiên tạm dừng write path đến khi có quyết định vận hành.

## 6. Lớp mạng: Global Traffic Manager, ALB và luồng Internet

### 6.1. GTM 3.0 so với ALB

| Thành phần | Vai trò trong DR | Điều không tự làm |
| --- | --- | --- |
| **GTM 3.0** | DNS-level routing theo health/priority/weight, primary/backup address pools | Không proxy HTTP, không giữ session, không promote RDS |
| **ALB** | Cân bằng tải HTTP(S) trong một region, health check backend, TLS listener | Không tự tạo ALB khác region hoặc đồng bộ dữ liệu |
| **WAF 3.0** | Bảo vệ HTTP(S) ingress phù hợp mô hình onboarding | Không tự bảo vệ endpoint dự phòng nếu chưa onboard |
| **Cloud DNS** | Quản lý domain/records; GTM trả endpoint theo chính sách | Thay đổi DNS không ép mọi client lập tức làm mới cache |
| **Cloud Enterprise Network / VPC peering** | Kết nối private giữa VPC/regions khi cần | Không tự cập nhật security groups/routes hoặc thay replication logic |

Theo tài liệu GTM 3.0 cập nhật 2026, dịch vụ có health check theo ICMP/TCP/HTTP(S), nhiều policy routing như sequential, weighted, proximity và round-robin. Với warm standby chỉ một DB writer, ưu tiên **primary-backup routing** thay vì chia 50/50 ghi ở hai vùng.

**Không coi GTM là gateway kiểm tra request.** Giữa user và ALB vẫn cần TLS, WAF, Anti-DDoS phù hợp, rate limits và application authorization. Khi dùng CDN/ESA cùng GTM, phải thiết kế rõ DNS chain/origin health; không tự vẽ chuỗi proxy nếu sản phẩm đang tích hợp cloud-native.

### 6.2. Quy trình cấu hình endpoint

1. Tạo **ALB-A** và **ALB-B**, đều có HTTPS listener/certificate đúng `api.shop.example`, backend server group và health check.
2. Xác minh từng region độc lập bằng domain test hoặc request có header Host phù hợp, không thay DNS production sớm.
3. Tạo GTM 3.0 **Access Domain**, **Address Pools** (Primary-A và Backup-B), **endpoints** và health-check templates theo console/region.
4. Chọn **sequential/primary-backup policy**, ưu tiên A. B phải có chiến lược **manual activation** hoặc health-gated availability cho API ghi: không để GTM tự gửi giao dịch tới B nếu RDS-B chưa được phép nhận ghi.
5. Gắn domain production theo quy trình GTM; kiểm tra CNAME/A record theo cấu hình được hỗ trợ.
6. Thử **manual switch** ở staging, quan sát DNS answers từ nhiều resolver, xác minh ALB-B có nhận traffic thật.
7. Lập chính sách **failback thủ công** cho stateful applications, ngay cả khi GTM có khả năng tự trả primary endpoint sau recovery.

### 6.3. Health check không được chỉ nhìn 200 OK

`/actuator/health/liveness` trả 200 chỉ chứng minh process đang sống. Trong DR, traffic checkout cần biết **database nào là writer hợp lệ**, thông tin TLS, authentication và queue dependencies. Thiết kế tối thiểu:

| Loại health check | Được kiểm tra | Cách dùng |
| --- | --- | --- |
| **Liveness** | Tiến trình có hoạt động không | Kubelet/host restart; không gọi quá nhiều dependency |
| **Readiness** | Có thể nhận request bình thường trong region không | ALB/Service routing; kiểm tra các dependency thiết yếu |
| **DR write-ready** | Region đang được cấp writer token/lease, database writable và đạt consistency gates | Không chuyển **write traffic** khi chưa đạt |
| **Synthetic business transaction** | Đăng nhập, tạo đơn giả có idempotency, đọc lại và cleanup | Hậu kiểm failover và đo user-facing RTO |

Health check có thể bị **false positive** (trả 200 khi DB lỗi) hoặc **false negative** (tạm lỗi phụ thuộc nhưng region vẫn cứu được). Tránh đưa endpoint health xuống 500 chỉ vì một dịch vụ phụ như email chậm, nếu ứng dụng có thể xử lý degrade an toàn. Đồng thời không gọi DB query nặng từ probe vài giây một lần.

**Đặc biệt:** khi B là warm standby chưa được phép ghi, health endpoint của B có thể vẫn **readable** nhưng **not writable**. Chính sách GTM phải kết hợp tín hiệu readiness với quy trình điều phối data writer; nếu chỉ check HTTP 200 ở B, DNS có thể tự chuyển request ghi sang DB read-only.

### 6.4. DNS TTL không phải thời gian failover được bảo đảm

Tổng thời gian người dùng chuyển vùng phụ thuộc:

- Thời gian phát hiện lỗi từ GTM health check (interval, threshold).
- Thời gian thay policy/endpoint availability.
- DNS TTL, cache resolver/ISP/client và long-lived connections.
- Thời gian ALB-B/API-B thực sự sẵn sàng và database đã được promote.
- Cơ chế retry/reconnect của ứng dụng di động/SDK đối tác.

GTM FAQ năm 2026 mô tả thời gian detection và phát bản ghi, nhưng cũng nêu **không thể cam kết thời gian DNS có hiệu lực trên toàn Internet** vì cache của ISP. Chọn TTL ngắn **không thể buộc mọi thiết bị lập tức bỏ IP cũ**.

### 6.5. TLS, WAF, source IP và DNS

- Cấp/đồng bộ chứng chỉ TLS cho cả ALB-A/B và duy trì gia hạn ở region dự phòng.
- Thiết lập WAF 3.0 cho **cả hai endpoint** theo mô hình cloud-native ALB hoặc CNAME đã chọn; không trộn mô hình khi chưa kiểm tra hành vi.
- Duy trì cùng security policies, rate limits, allowlists cho webhook, forward headers/proxy trust và access logging.
- Đảm bảo DNS zone, account và IAM kiểm soát thay đổi; thao tác đổi DNS nên có review/audit/rollback plan.
- Đối tác có IP allowlist cố định phải biết endpoint/IP dự phòng hoặc dùng private integration phù hợp; nếu không traffic vẫn có thể bị chặn dù GTM đã đổi.

## 7. Lớp mạng riêng: VPC, CEN/Peering, route và egress

### 7.1. Hai region không tự có private connectivity

VPC mặc định độc lập, kể cả cùng Alibaba Cloud account. Nếu cần APP-B gọi dịch vụ private ở A trong giai đoạn chuyển tiếp, hãy chọn:

- **VPC Peering Connection**: phù hợp kết nối ít VPC, có cross-region support theo điều kiện; phải cấu hình routes hai chiều và bandwidth.
- **Cloud Enterprise Network (CEN)**: phù hợp mạng doanh nghiệp nhiều VPC/regions; Transit Router theo region kết nối qua inter-region connection, route tables, bandwidth và QoS phù hợp.
- **VPN/Express Connect**: khi phải nối đến on-premises/IDC hoặc mạng riêng khác.

Với cross-region VPC peering và các thiết kế routed network, **CIDR nguồn/đích không được trùng**; ví dụ:

```text
Region A VPC-A: 10.20.0.0/16
  AZ-A1 app:   10.20.10.0/24
  AZ-A2 app:   10.20.11.0/24
  DB access:   private endpoint theo RDS

Region B VPC-B: 10.30.0.0/16
  AZ-B1 app:   10.30.10.0/24
  AZ-B2 app:   10.30.11.0/24
  DB access:   private endpoint RDS-B
```

Đây là **CIDR minh họa**, cần kiểm tra không xung đột với VPC công ty, IDC và các mạng đối tác.

### 7.2. Không biến đường mạng cross-region thành điểm lỗi sống còn

Một lỗi kiến trúc: triển khai APP-B ở B, nhưng B **đọc RDS-A qua CEN trong mỗi request**. Khi Region A chết, APP-B vẫn lỗi dù ALB-B còn sống. Warm standby đúng phải có **dữ liệu và các dependency thiết yếu tại B** hoặc degraded mode chấp nhận được.

Kiểm tra:

1. APP-B truy cập RDS-B private endpoint thật; có certificate/CA và DB credentials phù hợp.
2. OSS-B, ACR/container image và Secrets Manager/KMS có key và quyền để B hoạt động khi không gọi A.
3. NAT Gateway, egress firewall, service endpoint và allowlist cho payment provider được thiết kế ở B.
4. Các mạng liên VPC chỉ dùng cho replication/management theo nhu cầu; không làm runtime checkout phụ thuộc network A→B.
5. Security group, Network ACL, routes, PrivateZone/internal DNS và observability endpoint không chỉ được tạo ở A.

### 7.3. Ma trận mạng tối thiểu

| Nguồn | Đích | Giao thức | Chính sách |
| --- | --- | --- | --- |
| Internet | GTM-resolved ALB-A/B | HTTPS 443 | Chỉ endpoints hợp lệ |
| ALB theo region | APP tương ứng | HTTP/TLS backend port | Allow qua security group có health checks |
| APP-A | RDS-A | MySQL TLS 3306 | Allow đúng nguồn workload |
| APP-B | RDS-B | MySQL TLS 3306 | Allow sau kiểm tra DR role |
| DTS service | Database source/destination | Theo DTS endpoint & engine | Cấp quyền mạng tối thiểu, theo console |
| OSS replication role | Bucket A→B | OSS API | Cấp quyền theo bucket và key |
| APP-B | RDS-A | Không nên là dependency sống còn | Không để mọi request ở B phụ thuộc A |
| Administrator | Ops/cluster APIs | VPN/Bastion/role scoped | Không công khai SSH/Kubernetes API |
| APP/worker | Payment provider | HTTPS 443 | Allowlist/egress theo hợp đồng |
| Bất kỳ mạng Internet | RDS/Redis/actuator management | DB/admin ports | Deny |

Ma trận chỉ là **chính sách logic**; quy tắc cụ thể phải đặt ở SG, vSwitch NACL, Cloud Firewall, NAT Firewall, endpoint policies và account/region phù hợp. Không sao chép IP health checker chưa được xác nhận vào production security group.

## 8. Lớp ứng dụng trên ECS và ACK: đa AZ, đa region

### 8.1. ECS và Auto Scaling

Với ứng dụng Spring Boot chạy trên ECS:

- Tạo **launch template** hoặc image chuẩn với version bất biến, runtime, Cloud Assistant, logging/monitoring, bảo mật và bootstrap.
- Dùng **ECS Auto Scaling** với vSwitches từ nhiều AZ; kiểm tra policy **Distribution Balancing**, vì policy mặc định **Priority** ưu tiên AZ có thứ tự cao hơn và không bảo đảm phân bố đều.
- Gắn Auto Scaling group vào backend server group của ALB phù hợp; test scale-out khi một AZ không sẵn capacity.
- Đặt session/cache ở shared service hoặc dùng stateless token theo security model, không giữ checkout state chỉ trên local disk.
- Có chính sách retry, timeout và connection pool khi RDS Multi-zone primary switchover.
- Region B có image/launch template, vSwitch, quota và instance capacity; ECS ở A không tự di chuyển cross-region khi xảy ra disaster.

**Tránh dùng Spot Instances làm toàn bộ công suất DR quan trọng** nếu không có fallback on-demand/dedicated capacity phù hợp; khi cả vùng sự cố, nhu cầu tăng có thể làm zone B hết tài nguyên.

### 8.2. ACK và ACK One GitOps

Với Kubernetes:

- Triển khai **ít nhất hai worker AZs** trong một regional ACK cluster theo điều kiện region/cluster.
- Dùng `topologySpreadConstraints`, `PodDisruptionBudget`, readiness/liveness probes và Resource requests/limits.
- Tạo **ACK cluster riêng ở Region B**; đừng tưởng một regional cluster sẽ tự phục hồi toàn region ở nơi khác.
- Dùng **ACK One GitOps / Argo CD** để deploy manifests đã review tới nhiều clusters, quản lý image digest, namespace, service account và configuration cho A/B.
- Cấu hình HPA, Cluster Autoscaler, node pool và quota ở B phù hợp **demand sau failover**, không chỉ demand trong lúc standby.
- Tách data-plane failover khỏi GitOps controller: controller ở A unavailable không được ngăn B đang chạy tiếp tục phục vụ. Có kế hoạch restore/redeploy controller và Git credentials ở B.

#### Manifest ví dụ: trải pod trong các zone của một cluster

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: shop
spec:
  replicas: 4
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: order-service
      containers:
        - name: order-service
          # Thay image và digest bằng artifact thật từ ACR phù hợp region.
          image: registry.example.invalid/shop/order-service:REPLACE_ME
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            initialDelaySeconds: 5
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            initialDelaySeconds: 30
            periodSeconds: 15
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: order-service-pdb
  namespace: shop
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: order-service
```

**Đoạn YAML là minh họa kiến trúc**, không thể deploy nguyên trạng vì image placeholder và các thành phần chưa được cấp. `topologySpreadConstraints` chỉ phát huy khi nodes có zone labels, đủ node capacity, replica count và quota. `PodDisruptionBudget` chủ yếu giới hạn **voluntary evictions**, **không cam kết sống sót** khi mất hẳn AZ/region; chỉ có nhiều pod cũng không đảm bảo RDS/OSS sống theo.

### 8.3. Container Registry và artifact replication

Nếu pods B kéo image từ **Container Registry (ACR)** chỉ có ở A, DR có thể dừng ngay lúc scale-out. Alibaba Cloud ACR có **cross-region instance image replication** theo edition/region và điều kiện áp dụng.

- Duy trì bản image **cùng digest** ở registry có thể truy cập trong Region B, không chỉ tag giống tên.
- Kiểm tra image pull secret, chứng chỉ, namespace, registry VPC endpoint và quyền pull tại B.
- Sync SBOM, signed image metadata và policies nếu pipeline có supply-chain controls.
- Bật cảnh báo khi một release được promote ở A nhưng image tương ứng **chưa** đến B.
- Với ECS JAR, tương tự phải mirror artifact hoặc cung cấp image/launch template có khả năng khởi tạo tại B.

### 8.4. Cấu hình Spring Boot theo từng region

Ví dụ **hình thức cấu hình** (không chứa credentials):

```yaml
# application-dr.yml (minh họa; endpoint và credentials inject qua deploy)
spring:
  datasource:
    url: ${ORDER_DB_JDBC_URL}
    username: ${ORDER_DB_USER}
    password: ${ORDER_DB_PASSWORD}
  lifecycle:
    timeout-per-shutdown-phase: 30s

server:
  shutdown: graceful

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info
```

Những biến này phải lấy từ secret/config management của **region đích**, không commit password vào Git. Khi failover, không chỉ đổi `ORDER_DB_JDBC_URL`: còn cần xác minh DB writable, CA certificate, connection pool reconnect, schema migration version, feature flags, service discovery và webhook callbacks.

Một region B độc lập nên sử dụng **bản cấu hình được version hóa và kiểm thử**, không phụ thuộc operator chỉnh thủ công file trên ECS-A.

### 8.5. State trong ứng dụng và hàng đợi sự kiện

Rủi ro thường bị bỏ qua:

- **HTTP sessions:** lưu trên node A sẽ mất khi chuyển vùng; ưu tiên stateless sessions hoặc session store có chiến lược DR.
- **Cache/Redis/Tair:** không mặc định cache là authoritative state; khi B lên có thể warm cache lại, nhưng phải tránh cache stale che dữ liệu mới.
- **Queued jobs:** các task gửi mail, trừ tồn kho, thanh toán, retry webhooks có thể phát lại sau failover; dùng idempotency keys và dedup.
- **Cron jobs:** nếu cả APP-A và APP-B chạy cùng scheduled billing task, có thể tạo đơn/charge trùng; dùng leader election/lease/fencing hoặc bật cron chỉ ở writer region.
- **Function Compute/serverless:** function, triggers, event subscriptions, permissions và DLQ có cấu hình theo region; cần deploy đồng bộ ở B và kiểm thử source events.
- **Webhook callback:** payment/identity providers có thể bị allowlist domain/IP; region B phải được đăng ký hoặc cung cấp một domain ổn định theo hợp đồng.

## 9. Lớp dữ liệu: thiết kế RDS MySQL cho HA và DR

### 9.1. RDS Multi-zone HA phục vụ lỗi trong region

ApsaraDB RDS for MySQL có các edition hỗ trợ primary/secondary qua nhiều AZ. Khi primary bị lỗi, RDS có thể tự chuyển sang secondary theo cơ chế của edition. Ứng dụng vẫn phải **retry/reconnect** vì những kết nối cũ có thể bị đóng khi switchover.

Đừng đồng nhất:

- **RDS HA standby:** chủ yếu để failover, không mặc định là read replica để ứng dụng tự truy vấn.
- **RDS read-only instance:** phục vụ scale read, có lag và yêu cầu routing riêng; không tự là DB writer DR.
- **Cross-region DTS destination:** một DB ở region khác được đồng bộ dữ liệu và phải **promote/redirect thủ công theo quy trình**.
- **Cross-region backup:** các backup files ở region khác; cần **restore** để có database sử dụng được, không có sẵn một writer chỉ bằng bật policy.

### 9.2. Dùng DTS đồng bộ cross-region

**Data Transmission Service (DTS)** hỗ trợ đồng bộ dữ liệu giữa nguồn và đích theo links/engines được hỗ trợ. Với RDS MySQL region A và một RDS MySQL region B:

1. Tạo RDS-B và mạng kết nối DTS theo region/engine compatibility.
2. Dùng DTS thực hiện **full data synchronization** phù hợp, sau đó **incremental synchronization** từ source A sang destination B.
3. Kiểm tra database names, account privileges, character set/collation, unique keys, binlog format/retention, DDL support và khả năng đồng bộ các đối tượng theo DTS documentation.
4. Giám sát **replication delay, task health, unresolved errors** và watermark; không lấy trạng thái task `Running` làm bằng chứng không mất dữ liệu.
5. Bảo đảm DB-B **không nhận ghi từ app bình thường** trong giai đoạn active-passive, tránh xung đột dữ liệu khi DTS đang ghi vào B.
6. Khi failover, dừng/fence writes A, đánh giá last synced position, thực hiện promotion/cutover theo kế hoạch DTS/RDS và cập nhật application endpoint sang B.
7. Khi A trở lại, không mặc nhiên bật lại DTS A→B; quyết định hướng mới từ B→A sau khi chuẩn bị resync và xử lý mọi diverged transactions.

Sản phẩm có thể hỗ trợ cấu hình khác nhau giữa RDS→RDS, self-managed→RDS, RDS→self-managed. Phải xem **supported database/task type, region, network path và privileges** tại thời điểm cấu hình.

### 9.3. RPO với DTS async không có giá trị cố định

Ví dụ:

```text
14:02:00  order-100 đã COMMIT tại RDS-A
14:02:03  order-100 có mặt tại RDS-B
14:02:10  order-101 COMMIT tại RDS-A
14:02:11  Region A mất hoàn toàn
14:02:11  watermark cuối đã kiểm tra tại B = order-100

Dữ liệu order-101 có thể chưa được đồng bộ.
Mất dữ liệu thực tế không được suy đơn giản từ trạng thái "DTS Running".
```

Để đo được, có thể phát **heartbeat/watermark record** vào DB-A qua luồng ghi hợp lệ rồi đọc ở DB-B với timestamp/sequence. Đo thời gian trễ và luôn kiểm tra kết quả thực tế ở thời điểm failover. Hệ thống có thể chấp nhận giảm tính năng xuống **read-only** đến khi reconcile nếu đơn chưa đồng bộ có giá trị lớn.

### 9.4. RDS cross-region backup và PITR là tuyến khác

RDS MySQL hỗ trợ **cross-region backup** theo region/edition và các điều kiện cụ thể. Tài liệu Alibaba Cloud cập nhật 16/09/2026 mô tả:

- **Không bật mặc định**; phải chọn vùng đích và retention.
- Các backup ở đích được **sao chép từ backup policy mặc định**, không tạo lịch full backup riêng.
- Cross-region log backup có lựa chọn riêng; log có thể chỉ bắt đầu copy từ lúc bật tính năng.
- Với instance cloud disk, có giới hạn **restore về instance mới tại vùng đích**.
- Tùy engine/storage type/TDE, khả năng restore và đích được phép có giới hạn đặc thù.

Backup có thể dùng khôi phục vào điểm trước khi xóa bảng hoặc để dựng DB-B khi không có DTS, nhưng **thời gian restore** có thể dài và cần đối chiếu backup+log chain. Không gọi cross-region backup là replication trực tuyến hay writer sẵn sàng.

**Lớp chống lỗi logic:** ngay cả khi DTS kịp đồng bộ, lỗi `DELETE FROM orders` do người có quyền chạy trên A thường được đồng bộ sang B. Muốn lấy lại dữ liệu trước DELETE phải có **data+log backups/PITR với retention phù hợp**, sau đó restore vào instance cô lập và đối chiếu giao dịch xảy ra sau điểm khôi phục.

### 9.5. Khi nào cần database active-active?

Chỉ xét khi nghiệp vụ đòi truy cập ghi từ nhiều vùng cùng lúc và đã thiết kế **cơ chế nhất quán, conflict resolution, idempotency, identity generation, distributed transactions hoặc consensus** phù hợp. RDS MySQL tiêu chuẩn với hai instances độc lập và DTS một chiều **không tự biến thành multi-primary**. Nếu cùng ghi, có thể xung đột primary key, bỏ sót sự kiện, sai tổng tiền hay double charging.

**Mặc định cho đơn hàng:** single-writer active-passive, quyết định writer qua điều phối có quyền và fencing; nếu không chắc điều kiện an toàn, ưu tiên **read-only/degraded mode** thay vì cho hai vùng cùng tạo giao dịch.

## 10. OSS CRR, versioning và backup độc lập

### 10.1. OSS CRR bảo vệ đường truy cập object ở region khác

**OSS Cross-Region Replication (CRR)** sao chép object creation, updates và deletions theo policy **bất đồng bộ** từ bucket A sang bucket B; hỗ trợ cùng account hoặc cross-account theo điều kiện. Cấu hình cần:

- Bucket nguồn và đích đúng region, có **RAM role** cho replication.
- Quyết định **replicate historical data** hay chỉ object mới.
- Lựa chọn **copy deletion** khi source không bật versioning.
- Nếu có versioning: quyết định **delete marker** và **permanent version deletion** có được replicate hay không.
- Kiểm tra storage class, encryption key tại đích và khả năng sao chép SSE-KMS theo cấu hình thực tế.
- Giám sát replication status/progress và lag; không giả định gần thời gian thực nghĩa luôn đồng bộ trong vài giây.

### 10.2. Cẩn thận với xóa và ghi sai

| Tình huống | Nếu CRR replicate deletion | Nếu tắt replicate deletion |
| --- | --- | --- |
| Xóa nhầm object ở A | Có thể xóa/ẩn object ở B | B có thể còn bản sao |
| Ghi đè object bằng dữ liệu sai | **Có thể đồng bộ dữ liệu sai** | Dữ liệu sai vẫn có thể đồng bộ vì đây là update |
| Ransomware ghi ciphertext ở A | B có thể cũng nhận ciphertext | Tắt delete **không ngăn** overwrite |
| Xóa vĩnh viễn version lịch sử | Nếu bật permanent deletion replication, B cũng mất version | B có thể giữ version đích |
| Mất region A | Đích còn dữ liệu đã sao chép kịp | Cần biết watermark và objects chưa tới |

Vì thế với hóa đơn/đối soát, dùng **OSS Versioning** và **backup có retention độc lập** nếu cần chọn một thời điểm sạch. CRR là tuyến DR truy cập nhanh, **không tự thay thế backup/PITR**.

### 10.3. Khả năng truy cập hóa đơn sau failover

Nếu RDS-B có hàng `invoice_id=123` nhưng object `invoices/123.pdf` chưa kịp replicate, API-B có thể trả 404. Thiết kế cần một trong các cách:

- Lưu trạng thái `invoice_status=PENDING/READY` trong DB, chỉ trả file khi object ở B đã khả dụng.
- Có hàng đợi retry và worker **idempotent** để tái tạo hóa đơn từ dữ liệu giao dịch đã khôi phục, nếu được phép.
- Khi business critical, xác minh watermark/replication completion trước khi bật dịch vụ đọc tệp từ B.
- Phân biệt **404 thực sự** với **replication lag** để user không nhìn thấy hóa đơn “biến mất vĩnh viễn”.

Đừng chuyển mọi request từ B về bucket A lúc disaster vì như thế site B vẫn phụ thuộc vào region bị lỗi.

### 10.4. KMS và backup ở cả hai vùng

- OSS object dùng SSE-KMS cần chính sách key/region tương ứng; backup ciphertext không có key có thể không khôi phục được.
- RDS backup/disk/TDE và ECS encrypted snapshots phụ thuộc các key theo từng dịch vụ.
- Với DR chống account compromise, cân nhắc separation of duties, cross-account copy/backup và immutable retention theo khả năng hỗ trợ.
- Kiểm tra **restore** không chỉ replication status; bản backup cần đọc được bằng principal DR và phải chứa đúng dữ liệu.

## 11. Nhất quán giữa database, object storage và events

Một hệ thống phân tán có thể đồng bộ từng sản phẩm thành công nhưng **trạng thái liên dịch vụ không nhất quán**. Ví dụ DB-B đã nhận event xác nhận hóa đơn, OSS-B chưa nhận file; một payment webhook ở A đã xử lý nhưng event notification chưa đến B.

### 11.1. Mô hình transaction outbox

Tại RDS-A, cùng một transaction tạo đơn và bản ghi outbox:

```sql
BEGIN;
INSERT INTO orders(id, customer_id, status)
VALUES (:order_id, :customer_id, 'PENDING');

INSERT INTO outbox(event_id, aggregate_id, event_type, payload)
VALUES (:event_id, :order_id, 'OrderCreated', :payload_json);
COMMIT;
```

Một worker đọc outbox gửi event tới queue và đánh dấu đã dispatch theo cơ chế an toàn. Khi failover:

- Nếu RDS-B **đã nhận commit**, cả order và outbox event có thể cùng tồn tại.
- Worker B có thể gửi lại event đã gửi ở A nhưng chưa kịp đánh dấu; consumer phải **idempotent** theo `event_id`.
- Nếu commit chưa đến B, order có thể mất theo giới hạn RPO; cần đối chiếu với gateway/payment provider trước khi trả lời user rằng đơn không tồn tại.
- External payment charge có thể thành công dù DB commit ở A chưa đến B. Không được tự gửi charge lần hai chỉ vì B không thấy order.

**Saga/compensation** phù hợp quy trình gồm payment, inventory, invoice và notification. Hệ thống phải lưu **idempotency key**, trạng thái nghiệp vụ và có công cụ reconcile sau DR.

### 11.2. Một writer và fencing

**Fencing** có nghĩa **ngăn writer cũ tiếp tục ghi** sau khi writer mới được chọn. Chỉ đổi DNS không đủ vì:

- Client cũ có IP ALB-A trong cache hoặc giữ TCP connection cũ.
- Batch job/crons còn ở A có thể tiếp tục ghi.
- DTS hoặc app A chưa bị vô hiệu hóa, có thể ghi dữ liệu xung đột khi nguồn hồi phục.
- Một network partition có thể khiến operator B tưởng A chết trong khi A vẫn phục vụ một phần người dùng.

Các công cụ thiết kế: pause traffic write route, disable old app writer credentials/network access, scale old writer workers xuống, bật DB-B writer theo runbook, quản lý lease/epoch/fencing token khi kiến trúc cho phép. **Không dựa chỉ vào một biến môi trường `PRIMARY_REGION=B`** nếu hai nơi có thể giữ biến cũ và cùng ghi.

### 11.3. Định nghĩa nguồn sự thật và dữ liệu có thể mất

Trong một lần failover cần ghi:

| Tài sản | Tín hiệu phải kiểm |
| --- | --- |
| RDS | DTS task status, last synchronized position, schema version, missing transactions |
| OSS | CRR progress và objects/version cuối đã replicate |
| Queue/event | Last consumed offset/ack, DLQ, duplicate window |
| Payment | External transaction IDs, idempotency key và trạng thái gateway |
| Config/secrets | Revision/rotation đồng bộ và khóa KMS tại B |
| App | Image digest, feature flags, DB role, acceptance tests |

Không đưa tất cả con số “latest timestamp” thành một RPO duy nhất nếu các nguồn có tốc độ đồng bộ khác nhau. Đặt **consistency budget**: xác định loại giao dịch nào phải chờ hoặc reconcile trước khi bật ghi.

## 12. Runbook failover Region A → Region B

### 12.1. Tiền điều kiện từ trước thảm họa

Một runbook chỉ hoạt động khi đã chuẩn bị:

1. VPC-B, vSwitches, SG, DNS, ALB-B, WAF-B, certificate và network egress.
2. ECS/ACK-B hoặc manifest/launch template cùng release, artifact/image accessible.
3. RDS-B có dữ liệu và sync policy/backup phù hợp, database user/secret được cấp quyền.
4. OSS-B CRR/versioning/backup, KMS keys và quyền đọc/ghi tương ứng.
5. Chính sách GTM primary/backup, endpoint health, quy trình manual override/failback.
6. Observability (ARMS/CloudMonitor/SLS/ActionTrail) ở B không phụ thuộc A.
7. Quy tắc fencing và danh sách các writer: API, cron, worker, event functions, admin scripts.
8. Nhân sự on-call, incident commander, approver, danh sách liên hệ, kênh ngoài region A.
9. Bảng RPO/RTO được owner nghiệp vụ phê duyệt, giải pháp read-only tạm thời.
10. Diễn tập trước với dữ liệu giả, để biết bước nào cần quyền nào.

### 12.2. Trình tự xử lý có điểm kiểm soát

```mermaid
flowchart TD
  Detect["GTM/ARMS/CloudMonitor alert"] --> Declare{"Sự cố đủ điều kiện DR?"}
  Declare -->|Chưa| Triage["Triage / giữ HA nội vùng"]
  Declare -->|Có| Freeze["Incident commander: đóng băng thay đổi"]
  Freeze --> Fence["FENCE old writers ở A / chặn đường ghi"]
  Fence --> Data["Xác minh DTS/CRR/backup & last known good"]
  Data --> Risk{"Data freshness + consistency trong budget?"}
  Risk -->|Không| Degraded["Read-only / recovery + reconciliation"]
  Risk -->|Có| Promote["Promote RDS-B / cấp quyền write-B"]
  Degraded --> Promote
  Promote --> AppReady["Bật order-service B / dependency checks"]
  AppReady --> Health{"Write-ready + synthetic checkout pass?"}
  Health -->|Không| Hold["Giữ traffic, sửa lỗi, không cho dual-write"]
  Health -->|Có| Switch["GTM route → ALB-B"]
  Switch --> Observe["Theo dõi traffic / errors / data / RTO"]
  Observe --> Accept["Declare DR service restored"]
```

**Bước 0 — Tuyên bố sự cố và phân công.** Phân biệt lỗi một AZ (khả năng HA xử lý) với lỗi region thật. Nếu lỗi do deploy hoặc dữ liệu logic sai, **replica B có thể mang cùng lỗi**, không chuyển vùng mù.

**Bước 1 — Đóng băng release và bảo vệ dữ liệu.** Ngừng DDL/backfill, CICD auto-promote và jobs gây side effects. Ghi thời điểm T0 (UTC), tình trạng health, API error budget, dữ liệu đang có.

**Bước 2 — Fencing writers ở A.** Cố gắng chặn traffic writes hoặc thu hồi writer capability theo biện pháp đã chuẩn bị. Nếu A không thể liên lạc để xác nhận, phải có chính sách **split-brain prevention** và người phê duyệt chấp nhận nguy cơ. Không cho cả A/B cùng ghi RDS riêng biệt.

**Bước 3 — Kiểm tra dữ liệu B.** DTS watermark, RDS schema, OSS CRR state, queues/events, keys và backup. Ghi estimated/observed data-loss window và external payment reconciliation plan.

**Bước 4 — Chuyển DB writer.** Thực hiện bước promotion/cutover theo DTS/RDS sản phẩm và cấu hình đã thử ở staging. Chạy SQL read/write với **dữ liệu thử** vào RDS-B, xác minh nguồn kết nối qua private endpoint và MySQL TLS, kiểm tra failed connections.

**Bước 5 — Mở application-B.** Bật worker có idempotency, kiểm tra cron/leader, readiness, registry image digest, feature flags, secrets; chạy synthetic transaction có thể cleanup. Chỉ mở nghiệp vụ nếu data và dependencies đạt ngưỡng.

**Bước 6 — Chuyển traffic.** Dùng chính sách GTM/manual switchover đã được cấu hình. Theo dõi DNS answers tại nhiều recursive resolvers, ALB-B traffic, WAF security, 4xx/5xx và connection retries. Có thể ramp theo trọng số nếu deployment và data-consistency model cho phép; với single-writer, không chia traffic ghi sang B trước khi A bị fence.

**Bước 7 — Hậu kiểm.** Đối chiếu đơn hàng, payment status, inventory, hóa đơn, outbox, queue lag và traffic thực tế. Ghi thời điểm service đạt SLO/degraded SLO để tính RTO; RPO tính theo commit/synchronized watermark.

**Bước 8 — Giao tiếp và lưu bằng chứng.** Cập nhật incident timeline, execution IDs, change ticket, DNS changes và vấn đề dữ liệu cần reconcile. Không tuyên bố “0 data loss” khi chưa kiểm chứng.

### 12.3. Checklist go/no-go trước khi mở traffic ghi

| Điều kiện | Đạt khi |
| --- | --- |
| Có một writer | Primary A bị fence hoặc đã có bảo đảm cơ chế một-writer |
| RDS-B sẵn sàng | Writable theo policy, schema đúng, query/synthetic transaction pass |
| Data loss có chấp thuận | RPO quan sát và những giao dịch chưa sync đã được xử lý/ghi nhận |
| OSS-B | Những object cần cho luồng tối thiểu có hoặc có degraded flow đúng |
| App-B | Đúng image digest, config, secrets, health checks và công suất cần thiết |
| External systems | Payment/identity/webhook/queue integration ở B hoạt động, không double-process |
| ALB/WAF/TLS | 443 hợp lệ, cert đúng, rule WAF và allowlist được kiểm tra |
| GTM | Endpoint B ready, A sẽ được rút khỏi DNS theo đúng cách |
| Monitoring | Có đội quan sát business errors, replication, latency và security |
| Approval | Incident commander và owner dữ liệu phê duyệt theo severity |

Nếu không đạt tính nhất quán data, **không bật API tạo đơn hàng**. Thay vào đó cung cấp read-only hoặc maintenance response theo UX đã thiết kế.

## 13. Runbook failback Region B → Region A

**Failback khó hơn failover** vì sau một thời gian phục vụ, B đã tạo dữ liệu mới. Cấm coi việc Region A sáng đèn trở lại là lý do lập tức GTM tự chuyển về A và bật writer-A.

Trình tự an toàn:

1. **Giữ Region B là authoritative writer** cho đến khi quyết định chuyển lại.
2. Khôi phục hạ tầng A, kiểm tra bảo mật, lỗi gốc, key/secret, version app và dependencies.
3. **Đồng bộ dữ liệu từ B về A** bằng DTS/restore/reconciliation theo **hướng mới**. Không giả định DTS A→B cũ tự đảo hướng hoặc xử lý các diverged writes.
4. Kiểm tra RDS-A đã gần nhất quán với B, bao gồm schema và giao dịch sau failover; kiểm tra OSS-B→A/đồng bộ object, events/queue, invoices và external payment IDs.
5. Đặt **maintenance/cutover window**; dừng writer-B hoặc fencing bằng cơ chế được thỏa thuận; chờ đồng bộ cuối.
6. Promote A thành writer **sau** khi B không còn nhận ghi. Bật synthetic business test A.
7. Chuyển GTM traffic có kiểm soát, đo hiệu quả DNS/cache; tránh chạy song song hai writers do DNS còn traffic cũ.
8. Bật lại sync A→B theo hướng mới sau khi kiểm tra, và đưa B về trạng thái warm standby.
9. Ghi lại RPO/RTO, nguyên nhân sự cố, thay đổi trong IAM/route/DNS và cập nhật playbook.

**Cảnh báo:** nếu trong lúc lỗi mạng cả A và B đã cùng ghi, phải phân tích conflict với thông tin transaction id, business idempotency key và external side effects. **Không chạy script "merge cả hai bảng orders"** khi chưa có quy tắc nhất quán và thẩm quyền. Có thể cần đóng write path, điều tra và repair từng đối tượng.

## 14. Giám sát và SLO: đo được thì mới quản lý được

### 14.1. Tín hiệu theo lớp

| Lớp | Công cụ/tín hiệu Alibaba Cloud | Câu hỏi cần trả lời |
| --- | --- | --- |
| DNS/entry | GTM health status, DNS logs, synthetic probe đa vùng | Người dùng còn tới đúng endpoint không? |
| ALB/WAF | ALB backend health, request/5xx, WAF logs | Điểm vào vùng B có khỏe, bảo vệ đúng không? |
| APP ECS/ACK | ARMS traces, CloudMonitor CPU/memory, pod health, HPA | App nhận request và phục vụ đúng chưa? |
| RDS | RDS CPU/IOPS, connections, error/slow SQL, DTS delay | DB-B có mới, không lag và có thể ghi không? |
| OSS | CRR progress, replication notifications, bucket access logs | Object cần thiết đã tới B chưa? |
| Event/queue | Consumer lag, DLQ, retries/duplicates, outbox age | Side effects đã phát đúng và không trùng chưa? |
| IAM/KMS | ActionTrail, RAM policy drift, decrypt failures | Region B có đủ quyền, key vẫn hoạt động không? |
| DR operations | Runbook execution, alert acknowledgment, test restore logs | Quy trình có người chịu trách nhiệm và hoàn tất thật không? |

### 14.2. Cảnh báo phải dựa trên hành động

- **GTM-A unhealthy** vượt thời gian phát hiện hoặc nhiều vùng probe đồng thời lỗi.
- **RDS DTS task lỗi/lag** vượt ngân sách RPO, kể cả khi APP-A vẫn healthy.
- **OSS CRR replication backlog** tăng; bucket đích không nhận objects theo lag budget.
- **ALB-B có 0 healthy targets** trong khi đây là warm standby bắt buộc.
- **Image release A nhưng ACR-B chưa có digest tương ứng**.
- **RDS-B key/role hết quyền** hoặc certificate/dr secret sắp hết hạn.
- **Backup/PITR recovery point** cuối quá cũ, failed backup/restore drill.
- **Kubernetes scheduled/batch jobs ở cả A và B cùng xử lý** một nghiệp vụ.
- **GTM auto-failback** khiến traffic viết trở về A khi B vẫn là writer.

Định nghĩa alert owner, severity, escalation, false-positive controls và cooldown; nếu mọi alert đều kích hoạt auto-failover, hệ thống có thể **flap liên tục** giữa regions khi một dependency chập chờn.

## 15. Tự động hóa có giới hạn: điều gì nên và không nên tự động?

Có thể dùng **CloudOps Orchestration Service (OOS)**, ACK One GitOps, EventBridge, CloudMonitor alarms và pipelines để tự động các bước **an toàn và có thể đảo**.

**Nên tự động:**

- Kiểm tra readiness và synthetic transaction trên Region B theo lịch.
- Xác minh IaC drift, image digest, health/metrics, DNS/probe results.
- Thu thập DTS/CRR status, KMS key status, backup recency và alerts.
- Tạo incident/OpsItem với bằng chứng, gửi thông báo người trực.
- Scale standby app theo mức đã kiểm tra, kiểm tra deployment version và capacity.
- Chạy DR smoke tests **không tạo giao dịch tài chính thật**.

**Nên có approval/manual gate** trong mô hình single-writer:

- Tuyên bố primary A bị mất thật khi telemetry không đầy đủ.
- Chọn authoritative data writer, quyết định chấp nhận data loss RPO.
- Promote RDS-B và revoke write capability A.
- Thay routing DNS production khi APP-B chưa đạt business readiness.
- Failback trong khi B có dữ liệu mới, hoặc restore database ảnh hưởng giao dịch.

Sự cố chia tách mạng là nguy hiểm vì hai vùng có thể đều tưởng vùng kia chết. **Không tự động enable writes ở B chỉ từ một alarm timeout tới A**. Muốn full-automatic cross-region writable failover cần giải pháp cơ sở dữ liệu và giao thức fencing/consensus được thiết kế cho mục tiêu này.

## 16. Bảo mật, compliance và cost của kiến trúc DR

### 16.1. Đồng bộ bảo mật theo vùng

- **RAM/STS roles** riêng theo ứng dụng và môi trường; giảm quyền mutate DNS/GTM và DB promotion.
- **KMS** keys theo region và lifecycle governance; không xóa/disable key đang dùng cho encrypted OSS objects, RDS backup hay ECS disk snapshot.
- **Secret rotation** phải có ở B; không lưu secrets chỉ trên file ECS-A hoặc CI runner chỉ truy cập A.
- **WAF/ALB Security Policies**, TLS certificates, private access, SG, egress filtering phải kiểm tra ở B.
- **Audit/ActionTrail/SLS** ghi được thay đổi OOS, DTS, GTM, RAM, RDS và bucket; bảo vệ retention và quyền xóa.
- **Data residency**: cross-region replication/backup có thể chuyển dữ liệu người dùng sang quốc gia/vùng pháp lý khác; cần xác minh cam kết và quy định áp dụng.
- **Cross-account DR** có thể giảm blast radius trước account compromise nhưng tăng phức tạp cross-account IAM/OSS/RAM, KMS permissions và billing.

**Kiểm tra “DR an toàn”** gồm cả khả năng bảo vệ và phục hồi: endpoint B mở `/admin` công khai chỉ vì quá gấp để failover là một sự cố bảo mật mới.

### 16.2. Chi phí và trade-offs

| Thành phần | Chi phí chính | Rủi ro nếu tối ưu quá mức |
| --- | --- | --- |
| GTM 3.0 | Instance/health checks/traffic management theo edition/gói | Không có health-based routing hoặc RTO DNS dài |
| ALB/WAF/Anti-DDoS ở B | LCU/băng thông/WAF rules/requests theo edition | Endpoint B không đủ công suất hoặc thiếu bảo vệ |
| ECS/ACK B | Compute standby, EIP/NAT, node pools, cluster control | Không scale nổi sau khi mọi traffic chuyển qua B |
| RDS-B + DTS | RDS storage/compute, DTS task, cross-region data flow | Lag tăng, không có writer gần mới nhất |
| RDS cross-region backup | Backup storage, copy/restore, transfer | Không có PITR ngoài region hoặc không restore kịp |
| OSS CRR/versioning | Storage ở B, API requests, replication traffic, RTC nếu có | Object chưa tới B hoặc lịch sử bị xóa |
| ACR image replication | Registry storage, cross-region sync/network | App-B không kéo được image khi cần |
| CEN/Peering/VPN | Cross-region bandwidth/processing, network egress | Replication bị nghẽn hoặc không có mạng quản trị |
| Audit/metrics/drills | SLS, ARMS, CloudMonitor, synthetic tests | Không phát hiện DR mục nát cho tới khi thật sự bị lỗi |

**Không tự gán số tiền cố định:** bảng giá thay đổi theo region, traffic, edition, billing model. Khi lập dự toán, tính tối thiểu ba trạng thái: bình thường (A+B warm), failover (B chạy full capacity) và failback (A/B đều có thêm tạm thời cho resync/kiểm thử).

### 16.3. Cold vs warm vs hot khi quyết định ngân sách

Có thể dùng hai câu hỏi:

1. **Bao lâu chịu được outage?** Nếu nhiều giờ/ngày, cold restore có thể phù hợp với workload phi giao dịch. Nếu checkout cần phục vụ nhanh, warm/hot standby đáng cân nhắc.
2. **Bao nhiêu dữ liệu chấp nhận mất?** RPO rất thấp đòi replication và kiểm soát consistency. Nhưng replication đơn thuần **không bảo vệ lỗi logic**; vẫn cần backup.

Với doanh nghiệp nhỏ, một region multi-AZ HA tốt + backup/PITR cross-region được thử thường đem lại giá trị hơn kiến trúc active-active hai vùng phức tạp nhưng thiếu IAM, monitor và runbook.

## 17. Bài thực hành: thiết kế DR cho nền tảng đơn hàng

### 17.1. Đề bài

Thiết kế DR cho một cửa hàng chạy trên Alibaba Cloud với các thông số **giả định**:

- **Region A**: APP Spring Boot trên ACK (4 replicas, trải 2 AZ), ALB HTTPS, RDS MySQL HA, OSS bucket `shop-invoices-a`.
- **Region B**: có thể xây ACK/ECS warm standby, ALB, RDS MySQL và OSS `shop-invoices-b`, DNS/GTM cho domain `api.shop.example`.
- RPO mục tiêu cho đơn hàng: **≤ 5 phút**; RTO mục tiêu cho API tạo đơn: **≤ 60 phút**.
- Lỗi logic/xóa nhầm cần phục hồi bản dữ liệu **trước sự cố**, độc lập với độ trễ replication.
- Không được gây **double charge** hoặc **double order** khi failover.
- Được dùng dữ liệu mẫu, không làm failover production thật.

### 17.2. Phần A — Sơ đồ và failure domains

Vẽ hai sơ đồ:

1. **Bình thường:** GTM → ALB-A → APP-A → RDS-A/OSS-A, với DTS và CRR sang B; backup/PITR có retention.
2. **DR mode:** GTM → ALB-B → APP-B → RDS-B/OSS-B, cron/worker B bật hợp lệ; A bị fence khỏi ghi.

Gắn nhãn các thành phần **regional**: VPC, SG, routes, ALB, WAF, keys, credentials, image registry, data sync, external callbacks. Ghi ít nhất ba single points of failure có thể còn tồn tại.

### 17.3. Phần B — Lập bảng RPO/RTO

| Luồng | RPO mục tiêu | RTO mục tiêu | Bằng chứng đo |
| --- | --- | --- | --- |
| Create order | ≤ 5 phút | ≤ 60 phút | Commit watermark có tại RDS-B; API transaction test |
| Read invoice | Do owner quyết định | Do owner quyết định | CRR object availability/GET + checksum |
| Send notification | Có thể xử lý lại với dedup | Có thể chậm | Outbox/queue last ack, idempotent delivery |
| Read catalog | Có thể dùng cache hợp lệ | Ngắn hơn create order | CDN/cache freshness + API |
| Restore một đơn bị xóa | Recovery point trước lỗi | Theo runbook nghiệp vụ | PITR into isolated instance + reconcile |

Mục tiêu ở cột hai/ba chỉ là đề bài; người học phải tính **kết quả thực đo** từ timestamps và bằng chứng thay vì chép lại mục tiêu.

### 17.4. Phần C — Kịch bản mạng

1. Lập GTM address pools A/B, chính sách primary-backup và health-check types.
2. Trình bày vì sao GTM **không proxy** traffic và vì sao TTL không bảo đảm chuyển đồng loạt.
3. Thiết kế ALB/WAF/TLS ở B và ma trận SG/route/VPC.
4. Mô phỏng ALB-A unhealthy trong staging hoặc thay endpoint test; quan sát DNS answers và xác nhận ALB-B nhận request.
5. Kiểm tra **không có yêu cầu runtime** từ APP-B quay về RDS-A hoặc bucket A.

### 17.5. Phần D — Kịch bản ứng dụng

1. Triển khai `order-service` v1 ở hai clusters/nền tảng test, cùng image digest và cấu hình DR riêng.
2. Đặt `topologySpreadConstraints`/health probes cho multi-AZ, xác minh replicas trên hai zones.
3. Kiểm tra ACR image có thể pull tại Region B khi A không truy cập được.
4. Kiểm tra DB credentials, KMS/secrets, service-to-service auth và allowlist của payment/webhook.
5. Thiết kế **read-only/degraded mode** cho trường hợp RDS-B chưa được promote.
6. Viết checklist cron/worker/queue để không phát sinh duplicate side effects.

### 17.6. Phần E — Kịch bản dữ liệu

1. Ghi RDS-A commit watermark hoặc tạo các orders giả có sequential IDs và timestamps.
2. Xác minh DTS task và những rows tương ứng đã có tại B; mô tả cửa sổ mất dữ liệu nếu A outage khi một order chưa sync.
3. Tạo object giả ở OSS-A, quan sát CRR tới B; thử **delete-marker** trên bucket test theo policy đã cấu hình và phục hồi từ version/backup.
4. Viết runbook promotion RDS-B và fencing A (chỉ **diễn tập hoặc thực hiện trên lab được cấp quyền**).
5. Thử một tình huống lỗi logic ở test DB và restore vào **instance riêng**, đối chiếu với data đã phát sinh sau mốc restore.
6. Liệt kê đối chiếu payment transaction IDs/outbox event IDs và invoice object keys để chống lặp/mất.

### 17.7. Phần F — Diễn tập và hậu kiểm

Lập timeline:

```text
T0:     Staging incident được công bố
T1:     Xác nhận lỗi region-A/ALB-A
T2:     Fence writers A
T3:     Chốt DB-B/OSS-B watermarks
T4:     Promote DB-B / bật write-capable APP-B
T5:     GTM chuyển endpoint, app B nhận user traffic
T6:     Synthetic order/GET invoice thành công, người duyệt chấp nhận
RTO đo thực tế: T6 - T0
RPO đo thực tế: T0 - timestamp commit cuối đã xác minh phục hồi,
                có giải thích đối với mỗi data source
```

**Lưu ý:** công thức RPO trong timeline chỉ minh họa cách lấy chênh lệch thời gian. Khi T0 là thời điểm alert thay vì thời điểm mất khả năng ghi thật, cần xác định timestamp thất bại chính xác; dữ liệu có timestamp khác hoặc đồng hồ sai phải dùng source-of-truth logs/watermark.

### 17.8. Tiêu chí đánh giá

| Hạng mục | Đạt khi |
| --- | --- |
| Phân biệt HA/DR | Mô tả đúng multi-AZ vs multi-region và lỗi logic |
| Kiến trúc lớp mạng | GTM DNS-level, ALB/WAF cả A/B, health readiness đúng |
| Private network | VPC/CIDR/route/CEN/SG phù hợp, không phụ thuộc mạng A khi B phục vụ |
| Lớp ứng dụng | ECS/ACK multi-AZ, image replication, session/worker idempotency |
| Dữ liệu | RDS Multi-zone, DTS cross-region, OSS CRR, backup/PITR có vai trò riêng |
| An toàn ghi | Có fencing, một authoritative writer, xử lý split-brain |
| RPO/RTO | Có watermark, timestamps và đo thực tế; không dựa vào trạng thái enabled |
| Failback | Có đồng bộ B→A và cutover sau khi B đã ghi mới |
| Phục hồi lỗi logic | Có restore point lịch sử và reconcile thay vì chỉ dùng replica |
| Bảo mật | RAM/KMS, WAF/TLS/secret/cert ở B đầy đủ |
| Vận hành | Alert, incident owners, gates, checklist và evidence |
| Chi phí | So sánh cold/warm/hot và chi phí network/data/standby |

### 17.9. Câu hỏi tự kiểm tra

1. HA đa AZ khác DR đa region về failure domain ở đâu?
2. GTM 3.0 có proxy HTTP request không? DNS TTL tác động đến failover thế nào?
3. Vì sao chỉ có ALB-B và APP-B mà DB vẫn ở A là một DR design chưa hoàn chỉnh?
4. RDS Multi-zone standby và DTS cross-region destination khác nhau về failover và độ trễ?
5. DTS task ở trạng thái `Running` có đủ chứng minh RPO gần zero không?
6. Vì sao phải fence writer A trước khi promote B?
7. Điều gì xảy ra nếu một nhóm client vẫn giữ IP cũ sau khi GTM trả endpoint mới?
8. OSS CRR có thể sao chép lỗi xóa/overwrite như thế nào, và versioning/backup bổ sung ra sao?
9. Khi DB-B đã có invoice record nhưng OSS-B chưa có object, API cần xử lý thế nào?
10. Vì sao migration schema cùng ứng dụng A/B phải có version và compatibility gate?
11. Container image cùng tag ở A/B có chắc cùng nội dung không? Nên dùng gì để kiểm tra?
12. `PodDisruptionBudget` có bảo vệ khỏi mất toàn Availability Zone không?
13. Nếu app-B dùng cron tạo hóa đơn trong khi A chưa được fence, rủi ro gì?
14. Khi failback, vì sao không thể tự bật lại sync DTS A→B cũ?
15. Backup RDS cross-region khác DTS như thế nào về RTO và logical corruption?
16. RPO/RTO nào có thể đo từ DTS watermark, DNS test, application smoke tests?
17. Tại sao key KMS và TLS certificate phải tồn tại trước ở B?
18. Khi nào chọn read-only DR mode an toàn hơn mở writes ngay?
19. Những chi phí nào phát sinh khi chạy warm standby và chuyển traffic 100% sang B?
20. Một DR drill “DNS đã chuyển” có đủ chứng minh khôi phục nghiệp vụ không?

## 18. Sai lầm thường gặp và cách tránh

**Sai lầm 1 – “Multi-AZ đã là cross-region DR”.** Multi-AZ xử lý lỗi zone trong region; mất toàn region đòi thành phần và dữ liệu ở region khác.

**Sai lầm 2 – “GTM trả ALB-B tức là toàn hệ thống đã phục hồi”.** GTM chỉ điều khiển DNS. Nếu RDS-B chưa có writer và app-B không healthy, request vẫn lỗi hoặc gây sai lệch dữ liệu.

**Sai lầm 3 – “TTL 30 giây thì mọi người dùng failover trong 30 giây”.** Resolver/ISP/client caches và connection còn sống khiến thực tế có độ trễ khác.

**Sai lầm 4 – “DTS đồng bộ nghĩa là không bao giờ mất transaction”.** Cross-region sync bất đồng bộ có lag; phải đo và chấp nhận RPO thực tế.

**Sai lầm 5 – “Bật auto DNS failover trước, quyết định DB sau”.** Với checkout/write API, traffic vào B trước khi writer sẵn sàng có thể gây 5xx hoặc lộ lỗi business. Thiết kế health gate/approval theo data readiness.

**Sai lầm 6 – “Hai RDS MySQL có thể cùng nhận ghi rồi merge”.** Nếu không có distributed consistency/conflict resolution, sẽ phát sinh split-brain, duplicate orders/charge và diverged state.

**Sai lầm 7 – “CRR/DB replica thay thế backup”.** Lỗi xóa nhầm hoặc dữ liệu sai có thể lan theo replication; cần backup/PITR và retention độc lập.

**Sai lầm 8 – “ACK cluster B sẽ tự tải được image từ registry A”.** Region A outage có thể làm image pull/scale-out ở B thất bại; cần artifact replication và DR image digest check.

**Sai lầm 9 – “Có app-B là đủ”.** Secrets, KMS, TLS, identity, payment callbacks, queue, cron và API allowlists ở B cũng phải hoạt động.

**Sai lầm 10 – “Khi A hoạt động lại thì GTM tự chuyển về A là tốt”.** Sau khi B đã ghi dữ liệu, A không còn authoritative; failback phải resync và fencing có kiểm soát.

**Sai lầm 11 – “Readiness chỉ cần trả 200 từ process”.** Endpoint ghi cần phân biệt DB role/writer readiness, identity và dependencies thiết yếu.

**Sai lầm 12 – “Không cần diễn tập vì đã có backup/replica”.** Chỉ restore drill và end-to-end failover test mới xác minh network, permissions, dữ liệu, RTO/RPO và actual user flows.

## 19. Tài liệu tham khảo chính thức Alibaba Cloud

Các tính năng, editions, region support, giá, điều kiện cross-region và quy trình console thay đổi theo thời điểm. Trước khi triển khai production, hãy xác minh tài liệu theo đúng account/region/engine/edition:

1. [GTM 3.0 – What is Global Traffic Manager?](https://www.alibabacloud.com/help/en/dns/gtm3-product-introduction): DNS-level traffic routing, health checks và failover.
2. [GTM 3.0 – Primary/backup DR getting started](https://www.alibabacloud.com/help/en/dns/gtm3-domain-name-instance-configuration-process): address pools, primary/backup configuration.
3. [GTM 3.0 – FAQ](https://www.alibabacloud.com/help/en/dns/gtm3-faq): GTM vs SLB, TTL và network-wide propagation.
4. [GTM 3.0 – Endpoint configuration](https://www.alibabacloud.com/help/en/dns/gtm3-address-configuration): automatic/manual failover modes.
5. [VPC – Connect VPCs](https://www.alibabacloud.com/help/en/vpc/cross-vpc-interconnection-overview/): peering so với CEN.
6. [VPC – VPC peering connection](https://www.alibabacloud.com/help/en/vpc/vpc-peer-to-peer-connection): non-overlapping CIDRs và bidirectional routes.
7. [CEN – What is Cloud Enterprise Network?](https://www.alibabacloud.com/help/en/cen/product-overview/what-is-cen/): Transit Router, inter-region network.
8. [Auto Scaling – Create ECS scaling group](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/create-an-ecs-scaling-group): multi-AZ vSwitches, scaling policies.
9. [Auto Scaling – Scaling policies](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/scaling-policy): Distribution Balancing vs Priority.
10. [ACK One – GitOps overview](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/user-guide/gitops-overview): multi-cluster deployment và source of truth.
11. [ACK One – Multi-cluster zone DR](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/zone-disaster-recovery-based-on-multi-cluster-gateway): L7 failover, lưu ý chưa bao gồm data DR.
12. [ACR – Cross-region image replication](https://www.alibabacloud.com/help/en/acr/user-guide/replicate-images-between-instances-in-the-same-account): điều kiện edition/region cho image copy.
13. [RDS MySQL – Disaster recovery solutions](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/instance-disaster-recovery): Multi-zone HA so với DTS cross-region DR.
14. [RDS MySQL – Data security and geo DR best practices](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/best-practices-for-data-security): cross-region synchronization và backups.
15. [DTS – Cross-region data synchronization](https://www.alibabacloud.com/help/en/dts/user-guide/cross-region-data-synchronization-configuration-scheme): network conditions cho cross-region link.
16. [DTS – Supported databases and task types](https://www.alibabacloud.com/help/en/dts/product-overview/supported-databases/): engine/link compatibility.
17. [RDS MySQL – Cross-region backup](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-cross-region-backup-feature-of-an-apsaradb-rds-for-mysql-instance): tính năng và giới hạn restore theo storage/TDE/region.
18. [RDS MySQL – Restore data across regions](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-the-data-of-an-apsaradb-rds-for-mysql-instance-across-regions): restore vào instance đích.
19. [OSS – Cross-region replication overview](https://www.alibabacloud.com/help/en/oss/user-guide/cross-region-replication-overview/): async replication và latency.
20. [OSS – Same-account CRR configuration](https://www.alibabacloud.com/help/en/oss/user-guide/cross-region-replication-with-the-same-account): delete markers, historical data, IAM role.
21. [OSS – Cross-account CRR](https://www.alibabacloud.com/help/en/oss/user-guide/cross-account-cross-region-replication): quyền source/destination giữa accounts.
22. [Cloud Backup – What is Cloud Backup?](https://www.alibabacloud.com/help/en/cloud-backup/product-overview/what-is-hbr): backup policy, recovery points và vaults.

**Thông điệp kết thúc:** DR phải là một khả năng đã **thử nghiệm đầu cuối**. Một hệ thống đáng tin cậy cần điểm vào còn sống (**network**), mã ứng dụng cùng dependency đủ để phục vụ (**application**) và dữ liệu có nguồn sự thật nhất quán, backup/khả năng giải mã (**data**). Failover chỉ thực sự thành công khi người dùng hoàn thành thao tác nghiệp vụ an toàn và nhóm vận hành đo được RPO/RTO; failback chỉ an toàn khi đã đồng bộ dữ liệu và ngăn split-brain.

