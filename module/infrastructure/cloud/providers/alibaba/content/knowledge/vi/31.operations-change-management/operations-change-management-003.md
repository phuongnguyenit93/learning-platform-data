# Lập lịch bảo trì và đánh giá ảnh hưởng thay đổi

## 1. Bối cảnh và mục tiêu học tập

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học thiết kế và vận hành ứng dụng trên Alibaba Cloud qua các thành phần tài khoản/RAM, VPC, ECS, OSS, RDS, container, serverless, mạng, sự kiện và giám sát. Hạ tầng có thể hoạt động ổn định hôm nay nhưng cần thay đổi ngày mai: nâng phiên bản RDS, cập nhật node ACK, vá hệ điều hành ECS, đổi Security Group, điều chỉnh ALB, sửa cấu hình OSS hoặc triển khai một phiên bản Spring Boot mới.

Một thay đổi có thể thành công về mặt API nhưng thất bại về mặt dịch vụ. Ví dụ: RDS switchover hoàn tất song connection pool của ứng dụng không kết nối lại; node ACK đã được thay thế nhưng Pod không còn đủ năng lực xử lý; Security Group mới được áp dụng nhưng chặn đường kết nối từ application đến database. Vì vậy **lập lịch bảo trì** phải gắn với **đánh giá ảnh hưởng thay đổi (change impact assessment)**, có bằng chứng trước/sau và phương án ứng phó.

Sau bài học, người học có thể:

- Phân biệt **bảo trì do Alibaba Cloud thực hiện**, **thay đổi do nhóm vận hành chủ động thực hiện** và **thay đổi khẩn cấp**.
- Xác định phạm vi ảnh hưởng theo account, region, zone, service, workload, đường dữ liệu và luồng nghiệp vụ.
- Đánh giá mức rủi ro bằng khả năng xảy ra, tác động, mức tự tin của bằng chứng và khả năng phục hồi; diễn giải các chỉ số SLO/SLI, RTO/RPO.
- Chọn maintenance window có căn cứ theo tải thực, lịch kinh doanh, múi giờ, lịch sự kiện của cloud và xung đột thay đổi.
- Lập **change record**, checklist **go/no-go**, runbook, ngưỡng dừng, rollback/forward-fix, thông báo và hậu kiểm.
- Ứng dụng thông tin từ ECS system events, RDS maintenance, ACK node pool, CloudMonitor Event Center, ActionTrail, ROS change set và OOS.
- Chuyển một thay đổi cụ thể thành kế hoạch được phê duyệt, đo được kết quả và lưu được bằng chứng.

Đây là hướng dẫn thực hành về quản lý thay đổi, không phải cam kết rằng mọi thao tác có thể đạt **zero downtime**. Phạm vi tính năng và tác động phụ thuộc sản phẩm, edition, region, phiên bản và cấu hình thực tế.

## 2. Phân loại thay đổi trước khi chọn giờ

### 2.1. Planned change, cloud maintenance và emergency change

| Nhóm | Ai khởi tạo? | Ví dụ Alibaba Cloud | Cách điều phối |
| --- | --- | --- | --- |
| **Standard change** | Nhóm vận hành theo mẫu đã kiểm chứng | Tăng số replica stateless trong giới hạn đã định | Có runbook chuẩn, tự động kiểm tra điều kiện và ghi log |
| **Normal / planned change** | Nhóm ứng dụng, SRE, DBA hoặc platform | Nâng phiên bản ACK, sửa RAM policy, tăng cấu hình RDS, đổi routing | Đánh giá ảnh hưởng, lập lịch, phê duyệt và theo dõi riêng |
| **Provider scheduled maintenance** | Alibaba Cloud | ECS system maintenance, RDS host migration/minor version upgrade | Đọc thông báo, đánh giá tác động thực tế, chọn giờ chuyển nếu dịch vụ cho phép |
| **Emergency change** | Nhóm ứng phó hoặc nhà cung cấp trước rủi ro khẩn | Khóa AccessKey bị lộ, chặn đường truy cập nguy hiểm, khắc phục lỗ hổng cấp bách | Thẩm quyền và truyền thông khẩn; ghi log và đánh giá sau thay đổi |

Không coi mọi thông báo "scheduled" đều cho phép trì hoãn tùy ý. Ví dụ RDS phân loại một số sự kiện thành **S0 (urgent)** và **S1 (scheduled)**; thời hạn thông báo và khả năng đổi thời điểm switchover khác nhau. Nếu có rủi ro cấp bách, phải phối hợp theo mốc bắt buộc và phương án giảm tác động thay vì tự giả định có thể chờ đến kỳ bảo trì tiếp theo.

### 2.2. Một thay đổi nhỏ ở cloud có thể là thay đổi lớn với ứng dụng

Ví dụ giảm bớt một rule Security Group có vẻ ít ảnh hưởng vì chỉ thay vài dòng cấu hình. Nhưng nếu rule đó đang cho phép ACK Pod/ECS truy cập RDS, tác động thực tế là **đứt luồng thanh toán**. Ngược lại, tăng disk storage đúng cách có thể gần như không ảnh hưởng đến ứng dụng trong cấu hình cụ thể.

Đánh giá dựa trên **luồng nghiệp vụ và phụ thuộc**, không dựa trên số lệnh CLI/API. Một thay đổi có thể đi qua control plane rất nhanh nhưng dữ liệu hoặc dịch vụ cần thời gian hội tụ, khởi động lại, đồng bộ hoặc warm-up lâu hơn.

## 3. Xây dựng bản đồ ảnh hưởng (blast radius)

### 3.1. Bắt đầu từ phạm vi định danh và tài nguyên

Mỗi change record cần tối thiểu:

| Trường | Nội dung cần ghi | Ví dụ |
| --- | --- | --- |
| Change ID | ID duy nhất gắn với ticket, commit và runbook | `CHG-2026-1205-RDS` |
| Người đề xuất / owner | Đội phụ trách và người chịu trách nhiệm kết quả | Platform + DBA |
| Account/region | ID account thật và region cụ thể | Account lab/prod được duyệt, `ap-southeast-1` |
| Resource IDs | Danh sách chính xác, có owner và tag | RDS instance ID, ACK cluster ID, ALB ID |
| Phạm vi business | Luồng nào bị tác động | Đăng nhập, checkout, nhận sự kiện, tải hóa đơn |
| Phụ thuộc | Những thành phần gọi đến và được gọi bởi resource | API → RDS; ACK → ALB; worker → OSS |
| Cách thay đổi | Console, ROS, Terraform, CLI, OOS, pipeline | ROS change set được review |
| Mốc thực thi | Giờ địa phương + offset + UTC | `2026-12-05 00:30 ICT (+07)` / `2026-12-04T17:30:00Z` |
| Baseline | SLI trước khi thay đổi, version/config hiện tại | p95 latency, error rate, connection pool, replica |
| Khôi phục | Rollback/forward-fix, dữ liệu cần backup, điều kiện dừng | Revert cấu hình, khôi phục image, failover |

Đối với môi trường nhiều account, role có quyền đọc đúng tài nguyên chưa chắc có quyền xem toàn bộ phụ thuộc. Đánh dấu rõ phần **chưa có bằng chứng**, vì bản đồ thiếu thông tin có thể làm điểm rủi ro thấp một cách giả tạo.

### 3.2. Vẽ các ranh giới và luồng quan trọng

Giả sử hệ thống thương mại điện tử Spring Boot chạy trên ACK; ALB nhận HTTP/HTTPS; RDS lưu đơn hàng; OSS chứa hóa đơn; worker nhận sự kiện:

~~~mermaid
flowchart LR
  U["Người mua / đối tác"]
  ALB["ALB / WAF"]
  API["ACK<br/>Spring Boot API"]
  RDS[("RDS MySQL<br/>đơn hàng")]
  OSS[("OSS<br/>hóa đơn")]
  EV["Event / Queue"]
  WORK["ACK worker / Function Compute"]
  OBS["CloudMonitor + SLS"]
  U -->|"HTTPS"| ALB
  ALB -->|"route"| API
  API -->|"SQL / pool kết nối"| RDS
  API -->|"Object API"| OSS
  API -->|"phát sự kiện"| EV
  EV --> WORK
  WORK -->|"xử lý / ghi"| RDS
  API -.->|"metric, log, trace"| OBS
  WORK -.->|"metric, log"| OBS
  RDS -.->|"sự kiện bảo trì"| OBS
~~~

Một đợt **RDS switchover** có thể tác động API và worker cùng lúc; một đợt **ACK node rotation** có thể ảnh hưởng API, worker và đường ingress tùy cách bố trí Pod. Cần ghi cả phụ thuộc phía client và phía server, số replica, phân bố theo zone, cơ chế retry và khả năng tự khôi phục.

### 3.3. Ma trận ảnh hưởng theo nhóm tài nguyên

| Thành phần thay đổi | Sự cố có thể xảy ra | Phụ thuộc phải kiểm tra | Biện pháp giảm tác động |
| --- | --- | --- | --- |
| **RDS** maintenance/switchover | Mất kết nối tạm, transaction bị retry, pool giữ connection cũ | API/worker, transaction, replication lag, DMS/DTS, backup | Reconnect, timeout, exponential backoff, idempotency, đo lỗi và lag |
| **ECS** reboot/migration/OS patch | Instance restart, mất phiên, host state thay đổi | ALB backend, ASG, disk, IP, workload stateful | Nhiều instance/zone, load balancer drain, backup và kiểm tra system events |
| **ACK** upgrade/node pool | Pod eviction, thiếu capacity, PV/HostPath mất dữ liệu khi thay disk | Replica/PDB, node pool, cluster autoscaler, CNI/CSI/Ingress | Replica phân tán, surge capacity, drain rehearsal, kiểm tra addon tương thích |
| **ALB/CLB** listener/backend/routing | 5xx, timeout, sai target, giảm capacity | DNS, certificate, health check, Service/Ingress | Canary backend/rule, health check, giữ cấu hình cũ để rollback |
| **VPC/SG/route/NAT** | Mất đường vào/ra, lỗi TCP, không truy cập API quản trị | ECS, ACK, RDS, OSS endpoint, Internet egress, CEN | So bảng luồng, kiểm tra port/source, test từ đúng subnet, phương án truy cập khẩn |
| **OSS** policy, lifecycle, replication | 403, mất quyền upload/download, tác động dữ liệu cũ | RAM, app signer, URL ký, event trigger, retention | Test Get/Put theo role, xác minh bucket/version, tách rollout policy |
| **RAM/KMS/Secret** | AccessDenied, không giải mã được, mất credential | Role trust, token TTL, workload identity, backup mã hóa | Thử allow/deny, giữ đường khôi phục quyền được kiểm soát, audit thay đổi |
| **EventBridge/Queue/Function Compute** | Trễ xử lý, mất/nhân đôi sự kiện nếu consumer xử lý sai | Trigger, retry, DLQ, thứ tự, idempotency | Đo lag, DLQ, xử lý lặp và replay có kiểm soát |
| **ROS/Terraform** template/state | Resource replacement, xóa nhầm, drift, lỗi quyền | Stack dependencies, provider, state, tag, quota | Review plan/change set, kiểm tra replacement/delete, backup và state lock |

Đánh dấu **tài nguyên dùng chung** và **failure domain**: cùng một ALB, NAT, RDS hay zone có thể phục vụ nhiều ứng dụng. Một tác vụ trên shared resource phải được đánh giá theo tất cả consumer, kể cả consumer không thuộc ticket ban đầu.

## 4. Đánh giá rủi ro và ảnh hưởng theo bằng chứng

### 4.1. Chọn chỉ số business và kỹ thuật

| Nhóm chỉ số | Cần biết trước thay đổi | Dấu hiệu thất bại |
| --- | --- | --- |
| Availability SLI | Tỷ lệ request thành công của đường quan trọng | Giảm tỷ lệ thành công hoặc lỗi 5xx tăng |
| Latency SLI | p50, p95, p99 theo endpoint | p95/p99 vượt ngưỡng |
| Throughput | Requests/second, đơn hàng/phút, độ sâu queue | Thông lượng giảm, backlog tăng |
| RDS | Active connections, failed connections, replication lag, slow queries | Pool bão hòa, retry storm, failover chưa ổn định |
| ACK/ECS | Ready replicas, Pod restarts, node pressure, CPU/memory, zone | Không đủ Ready Pod, workload restart liên tục |
| Network | ALB healthy targets, connection failures, NAT/EIP, DNS | Healthy target về 0, TCP timeout tăng |
| Dữ liệu | Backup timestamp, khả năng restore, sai lệch record | Mất/nhân đôi giao dịch, sai trạng thái đơn |
| Business | Thanh toán thành công, đơn hàng tạo, sự kiện hoàn tất | Doanh thu/đơn hàng bị ngắt |

**SLI** là số đo vận hành; **SLO** là mục tiêu chất lượng cam kết nội bộ. Ví dụ SLO `99,9%` availability trong một tháng 30 ngày tương đương khoảng **43,2 phút** không sẵn sàng nếu tính theo thời gian. Đó là ví dụ đơn giản về error budget, không tự động là ngưỡng được phép gián đoạn cho mọi lần bảo trì. Nếu tổ chức đo theo tỷ lệ request, còn cần quy đổi theo số lượng và đặc điểm request thật.

**RTO** là thời gian mục tiêu phục hồi dịch vụ; **RPO** là mức mất dữ liệu theo thời gian có thể chấp nhận. Một rollback cấu hình nhanh vẫn chưa giải quyết được tình huống schema migration phá hủy dữ liệu hoặc queue bị xử lý hai lần.

### 4.2. Mẫu chấm điểm có thể giải thích

Có thể chấm **khả năng xảy ra (L)** và **mức tác động (I)** từ 1–5, `Risk = L × I`. Thang này để so sánh tương đối trong cùng tổ chức; không phải xác suất toán học chính xác.

| Điểm | Khả năng xảy ra | Tác động |
| --- | --- | --- |
| 1 | Hiếm, đã diễn tập và nhiều lớp giảm rủi ro hiệu quả | Không ảnh hưởng luồng quan trọng |
| 2 | Ít khả năng, phạm vi nhỏ | Một phần chức năng ảnh hưởng ngắn |
| 3 | Có kịch bản khả thi | Gián đoạn đáng kể, nhiều người dùng hoặc backlog cần xử lý |
| 4 | Dễ xảy ra khi thay đổi/rollback chưa kiểm chứng | Chức năng quan trọng hoặc nhiều dịch vụ bị ảnh hưởng |
| 5 | Có đường lỗi trực tiếp hoặc chưa hiểu phụ thuộc | Ngừng luồng kinh doanh cốt lõi, mất dữ liệu hoặc khôi phục lâu |

Quy ước minh họa: **1–4 thấp**, **5–8 trung bình**, **9–14 cao**, **15–25 rất cao**. Phải ghi thêm **độ tin cậy của bằng chứng** (`High/Medium/Low`) và các điều kiện làm thay đổi điểm. Rủi ro thiếu dữ liệu đo nên được yêu cầu review, không tự cho mức thấp.

| ID | Thay đổi | L × I | Mức | Yếu tố cần kiểm chứng trước khi hạ điểm |
| --- | --- | --- | --- | --- |
| C01 | RDS MySQL switchover trên DB đơn hàng | 3 × 5 = **15** | Rất cao | Reconnect của API/worker, transaction retry, failover rehearsal |
| C02 | Nâng ACK node pool đang phục vụ API một replica | 4 × 4 = **16** | Rất cao | Tăng replica, PDB, capacity ở node còn lại, health check |
| C03 | Đổi SG ingress cho API test riêng | 2 × 2 = **4** | Thấp | SG không dùng chung, có quyền rollback, test connectivity |
| C04 | Chỉnh route table của VPC dùng chung | 3 × 5 = **15** | Rất cao | Bảng flow thực, consumer ngoài scope, đường truy cập khẩn |
| C05 | Điều chỉnh OSS lifecycle policy | 3 × 5 = **15** | Rất cao | Object version, retention, phạm vi prefix, tác động dữ liệu lâu dài |

Sau khi có giảm rủi ro, ghi **residual risk** và điều kiện chấp nhận. Chẳng hạn tăng API từ 1 lên 3 replica qua nhiều node rồi diễn tập drain có thể giảm khả năng mất service khi bảo trì ACK, nhưng không biến một node pool thiếu năng lực thành môi trường an toàn tuyệt đối.

### 4.3. Thời gian bảo trì không phải toàn bộ thời gian tác động

Một thay đổi có ít nhất bốn khoảng thời gian cần đo:

1. **Preparation:** backup, snapshot, xác minh quyền và trạng thái hệ thống.
2. **Execution:** chạy thay đổi, chờ trạng thái control plane.
3. **Recovery/convergence:** connection pool hồi phục, Pod đạt Ready, cache ấm, consumer bắt kịp queue.
4. **Observation:** xác minh SLI/SLO và nghiệp vụ ổn định sau thay đổi.

Ví dụ thao tác switch chỉ mất vài chục giây nhưng API có retry storm và queue backlog trong 20 phút; tác động phải tính cả **thời gian người dùng thấy lỗi và thời gian phục hồi**, không chỉ báo cáo "operation complete".

## 5. Lập maintenance window phù hợp

### 5.1. Chọn dựa trên dữ liệu và xung đột

Không mặc định **ban đêm luôn ít tải**. Hệ thống có thể phục vụ người dùng nhiều múi giờ, có batch cuối ngày, payroll, báo cáo, đối soát hoặc import dữ liệu vào giờ thấp điểm. Dựa trên số liệu ít nhất vài chu kỳ làm việc, ghi các ràng buộc:

- Thống kê lưu lượng, giao dịch, độ sâu queue và thời điểm có traffic tăng đột biến.
- **Business freeze**: ngày mở bán, cao điểm thanh toán, chốt kế toán, chạy chiến dịch, ngày nghỉ/giờ nhân sự trực.
- Lịch bảo trì đã đăng ký của RDS/ACK/ECS và thông báo mới từ Alibaba Cloud.
- Cửa sổ backup/snapshot, job ETL, migration, cron task, đồng bộ dữ liệu và thời hạn chứng chỉ/token.
- Sự sẵn sàng của owner, DBA, network engineer, SRE, người phê duyệt và người liên lạc.
- Các thay đổi đang thực hiện trên dependency chung, tránh **hai thay đổi rủi ro cao cùng lúc**.

### 5.2. Ghi múi giờ rõ ràng

Trong lịch, ticket, runbook và OOS, ghi **múi giờ IANA**, offset và UTC. Không chỉ ghi "bảo trì lúc 01:00", vì console và người trực có thể ở khác múi giờ.

| Mốc minh họa | Giờ Việt Nam (Asia/Ho_Chi_Minh, UTC+07) | UTC |
| --- | --- | --- |
| Bắt đầu window | `05/12/2026 00:30` | `2026-12-04T17:30:00Z` |
| Kết thúc window | `05/12/2026 02:00` | `2026-12-04T19:00:00Z` |
| Kiểm tra hậu thay đổi | `05/12/2026 02:30` | `2026-12-04T19:30:00Z` |

Đây là **lịch giả định** để minh họa cách quy đổi, không phải lịch do Alibaba Cloud chỉ định. Các region không đồng nghĩa múi giờ, và không phải tất cả console đều hiển thị giờ theo cùng quy tắc.

Đặc biệt với **ApsaraDB RDS for MySQL**, tài liệu cho biết có thể chỉnh **Maintenance Window** trên console hoặc API `ModifyDBInstanceMaintainTime`. Thời gian hiển thị trong console theo **múi giờ máy đang đăng nhập**, và trước bảo trì hệ thống có thể gửi email cho contact của account. Phải xác minh lại offset khi chuyển từ console sang lịch chia sẻ.

### 5.3. Các cửa sổ cần phân biệt

| Khái niệm | Ý nghĩa | Điều phải xác nhận |
| --- | --- | --- |
| **Provider maintenance window** | Thời điểm dịch vụ cloud chủ động thực hiện công việc đủ điều kiện | Điều kiện, SLA, ngoại lệ và việc có thể bị thực hiện khẩn ngoài window |
| **Scheduled switchover time** | Thời điểm dự kiến bắt đầu một thao tác chuyển đổi | Có diễn ra ngay hay trong maintenance window tiếp theo; cần đọc thông báo |
| **Change window nội bộ** | Khoảng thời gian đội vận hành cho phép thực hiện và quan sát | Approval, nguồn lực trực, bắt đầu/kết thúc, ngưỡng dừng |
| **Freeze window** | Khoảng cấm thay đổi thông thường | Ngoại lệ emergency, thẩm quyền cho phép |
| **Observation window** | Khoảng theo dõi hậu thay đổi | Cần đủ thời gian cho retry/queue/cache, không đóng ticket sớm |

Không giả định việc thay đổi maintenance window của RDS sẽ thay đổi lịch **mọi sự kiện đang chờ**. Một số sự kiện có mốc switchover cụ thể và giới hạn đổi lịch; phải tra cứu trong console/sự kiện và đọc điều kiện sản phẩm.

## 6. Xử lý bảo trì và thông báo từ Alibaba Cloud

### 6.1. RDS: switchover cần ứng dụng tự hồi phục

Với **ApsaraDB RDS for MySQL**, maintenance có thể thực hiện **một hoặc hai lần primary/secondary switchover** tùy tác vụ. Trong trạng thái `Maintaining Instance`, truy cập và query dữ liệu có thể vẫn tiếp tục, nhưng nhiều tác vụ quản trị như nâng/hạ cấu hình hoặc restart tạm thời không khả dụng. **Không nên diễn giải "query operations không bị ảnh hưởng" thành bảo đảm không có gián đoạn kết nối**: switchover có thể làm kết nối cũ bị ngắt.

Những điểm cần chuẩn bị:

- API, worker, batch job sử dụng **retry có backoff và jitter**, timeout hợp lý và connection validation; tránh retry dồn dập.
- Các nghiệp vụ có ghi dữ liệu phải có **idempotency key/transaction semantics** để tránh ghi lặp sau lỗi không xác định kết quả.
- Kiểm tra **read replica, replication lag**, tác vụ DMS/DTS, transaction dài và lock.
- Khi thay đổi cấu hình RDS, xem rõ **Execute Immediately** so với **Switch Within Maintenance Window**. Tùy tác vụ, instance có thể ở trạng thái updating/upgrade đến lúc switch; không xếp lịch thay đổi quản trị khác chồng lên.
- Xem **Scheduled Events** của instance. RDS có thể thông báo sự kiện host migration, minor version upgrade, phiên bản bảo mật; mức khẩn cấp quyết định khả năng dời lịch.

Ví dụ runbook kiểm tra kết nối Spring Boot:

~~~text
BEFORE:
  Lưu baseline request success, p95, RDS active connections, timeout/5xx.
  Kiểm tra pool connection có validation và maxLifetime phù hợp.
  Diễn tập lỗi kết nối / restart DB trên staging có cấu hình tương đương.

DURING:
  Theo dõi DB switchover event và tỷ lệ lỗi của API/worker.
  Nếu retry bất thường làm quá tải, chuyển traffic hoặc tạm dừng consumer
  theo kế hoạch đã được phê duyệt.

AFTER:
  Kiểm tra transaction mẫu, đơn hàng không bị nhân đôi/mất.
  Connection pool trở về bình thường và queue backlog giảm.
  Xác minh trạng thái RDS, replication lag và tính toàn vẹn dữ liệu.
~~~

Không dùng lệnh thử switchover trực tiếp lên production chỉ để học. Các hành vi phải được diễn tập trên môi trường đã được cấp phép.

### 6.2. ECS: system events và maintenance reboot

Alibaba Cloud ECS phát sinh **system events** như `SystemMaintenance.Reboot`, instance migration, disk fault và sự kiện vòng đời. Chúng có trạng thái và thời điểm dự kiến; có thể xem trong ECS console hoặc API khi dịch vụ hỗ trợ. Những event liên quan được đồng bộ đến CloudMonitor để theo dõi/cảnh báo.

Trước khi phản hồi event:

1. Ghi **event ID/type/status, instance ID, region và deadline** từ thông báo.
2. Kiểm tra ECS có phục vụ luồng nào và có **load balancer/Auto Scaling** hay không.
3. Kiểm tra việc restart có mất phiên, thay local state, ảnh hưởng disk/ENI/IP hoặc job đang chạy.
4. Xác minh có instance dự phòng, health check và cách đưa instance trở lại pool.
5. Với event cho phép phản hồi/chọn thời điểm, đánh giá deadline và chọn theo quy trình; không mặc định có quyền hoãn vô hạn.
6. Ghi thực thi, sự kiện đã chuyển trạng thái, log restart và SLI của dịch vụ.

Một ECS đơn lẻ chạy cron/worker có thể không có traffic web nhưng vẫn rất quan trọng nếu đang xử lý dữ liệu; cần kiểm tra **job và checkpoint** trước reboot.

### 6.3. ACK: kiểm soát gián đoạn Pod khi upgrade

ACK có maintenance window cho một số tác vụ tự động của managed node pool; tính năng và giới hạn phụ thuộc cluster/edition. Khi nâng cluster hoặc thay OS image bằng cách thay disk node, quá trình có thể **drain node, evict Pod** và áp dụng **PodDisruptionBudget (PDB)**. Theo hướng dẫn ACK hiện hành, thời gian mặc định cho drain node trong quy trình nâng liên quan là **30 phút**; nếu Pod không thể di chuyển trong giới hạn, quy trình có thể dừng để bảo vệ dịch vụ.

Kiểm tra tối thiểu:

- Kubernetes API version, addon CNI/CSI/Ingress, image/runtime và compatibility matrix của phiên bản đích.
- **Nhiều replica phân bố trên các node/zone**, PDB phù hợp và capacity còn trống cho Pod di chuyển.
- Readiness/liveness/startup probes, grace period, preStop và cách ứng dụng đóng kết nối.
- PVC/PV, storage class reclaim, Pod dùng **HostPath** trên system disk vì có thể mất dữ liệu khi thay disk.
- HPA/cluster autoscaler và ảnh hưởng tới cân bằng tải; kiểm tra service dùng `externalTrafficPolicy: Local` khi node bị thay.
- Sự phối hợp giữa app deploy và node upgrade; tránh đồng thời thay DB và cluster khi cùng phục vụ một luồng.

Ví dụ PDB minh họa cho API đã có **tối thiểu ba replica** chạy trên nhiều node:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: shop-api-pdb
  namespace: shop
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: shop-api
~~~

PDB này giới hạn số Pod bị gián đoạn **tự nguyện** cùng lúc theo selector. Nó **không** bảo vệ trước mọi sự cố node bất ngờ và **không tạo thêm capacity**. Nếu Pod chỉ có một replica hoặc không thể scheduling Pod mới, PDB có thể khiến quá trình drain chờ/hết hạn. Luôn kiểm tra số `disruptionsAllowed` và Pod Ready thật trước upgrade.

### 6.4. CloudMonitor Event Center và kênh thông báo

CloudMonitor có **system events** và cơ chế subscription/notification cho các sự kiện cloud. Trong tài liệu CloudMonitor 2.0, Event Center tập hợp sự kiện từ nhiều sản phẩm và cho phép tạo rule/subscription để gửi thông báo. Thiết kế thông báo theo:

- Dịch vụ, loại event, severity/status, resource ID và account.
- Người trực on-call, DBA, platform và owner ứng dụng.
- Nội dung chuẩn: **điều gì sẽ xảy ra, khi nào, resource nào, tác động dự kiến, link change ticket và người phụ trách**.
- Đường dự phòng nếu email bị bỏ lỡ; định kỳ kiểm tra contact và quyền nhận cảnh báo.

Đối với thay đổi chủ động qua console/API/CLI, **ActionTrail** ghi management events được hỗ trợ; mặc định cho phép tra cứu các sự kiện quản trị gần đây trong **90 ngày**, và cần tạo trail phân phối tới SLS/OSS để lưu lâu hơn. **ActionTrail không thay thế log kết quả nghiệp vụ** từ Spring Boot hay chứng cứ người duyệt thay đổi trong quy trình nội bộ.

## 7. Lập change record và go/no-go

### 7.1. Mẫu change record có thể sử dụng

~~~yaml
# Mẫu tài liệu quản lý thay đổi, KHÔNG phải YAML triển khai lên Alibaba Cloud.
changeId: CHG-2026-1205-RDS
service: order-api
environment: production
accountId: "ACCOUNT_ID_DA_XAC_MINH"
region: ap-southeast-1
resources:
  - "RDS_INSTANCE_ID"
changeType: planned
owner: "DBA + application SRE"
reviewers:
  - "Business owner"
  - "Platform owner"
  - "Security nếu ảnh hưởng quyền/dữ liệu"
schedule:
  timezone: Asia/Ho_Chi_Minh
  startLocal: "2026-12-05T00:30:00+07:00"
  endLocal: "2026-12-05T02:00:00+07:00"
  startUtc: "2026-12-04T17:30:00Z"
  endUtc: "2026-12-04T19:00:00Z"
scope:
  operations:
    - "Chuyển thời điểm switchover theo sự kiện RDS được phép đổi lịch"
  affectedFlows:
    - "API tạo đơn hàng"
    - "Worker xử lý sự kiện đơn hàng"
controls:
  backupVerified: false
  rollbackRehearsed: false
  crossServiceConflictsChecked: false
  metricsBaselineCaptured: false
  ownersAvailable: false
approval:
  status: PENDING
  approver: null
successCriteria:
  - "API thành công trong ngưỡng SLO"
  - "Không ghi lặp đơn hàng"
  - "Connection pool và queue ổn định"
rollback:
  procedure: "Link runbook riêng đã diễn tập"
  latestSafeDecisionTime: "Mốc do owner duyệt"
~~~

Tất cả các giá trị `false` là **chưa hoàn thành**. Mẫu không có hiệu lực phê duyệt và không tự gửi lệnh lên cloud. Trong triển khai thật, cần lưu immutable/change history, ticket, commit, plan ID, người phê duyệt và bằng chứng rollback.

### 7.2. Checklist go/no-go trước cửa sổ

| Điều kiện | Go khi | No-go hoặc cần escalated approval khi |
| --- | --- | --- |
| **Identity và scope** | Account/region/resource ID/role xác minh bằng STS/API | ID sai, role quá quyền, có resource dùng chung chưa được duyệt |
| **Change plan** | Diff/ROS change set/Terraform plan đã review | Có resource replacement/delete bất ngờ hoặc drift chưa hiểu |
| **Backup và dữ liệu** | Backup/restore hoặc đường bảo vệ dữ liệu đã kiểm chứng phù hợp | Không rõ RPO, backup lỗi, rollback không phục hồi được dữ liệu |
| **Capacity** | Replica, AZ, node pool, DB connection và queue có dư địa | Đã gần quota, PDB không cho drain, thiếu backend healthy |
| **Observability** | Metric/log/alert/dashboard đang hoạt động | Mất log, không đo được success/error hoặc thiếu người trực |
| **Lịch** | Không xung đột freeze, provider event hoặc migration khác | Chồng lịch DB/ACK/ALB cùng dependency |
| **Con người** | Approver, executor, observer, communicator sẵn sàng | Không có người quyết định khi vượt ngưỡng |
| **Rollback** | Có lệnh, điều kiện và giới hạn thời gian đã diễn tập | Chỉ có "sẽ rollback khi lỗi" nhưng không biết cách |

Người **đề xuất** và người **phê duyệt** nên được tách trong thay đổi rủi ro cao; tổ chức có thể dùng phân cấp phê duyệt theo mức ảnh hưởng. Một thay đổi `No-go` cần ghi lý do và tạo lịch mới; không tự thay đổi thời gian hay phạm vi để lách quy trình.

## 8. Lịch thực hiện từng mốc, người phụ trách và kênh liên lạc

### 8.1. Timeline mẫu

Giả sử window được duyệt từ **00:30–02:00 ngày 05/12/2026 tại Việt Nam**:

| Mốc tương đối | Hoạt động | Phụ trách | Bằng chứng |
| --- | --- | --- | --- |
| T−7 ngày | Tạo change record, đánh giá luồng, ảnh hưởng, xung đột | Change owner + platform | DFD, ma trận rủi ro |
| T−3 ngày | Diễn tập staging, kiểm tra backup/restore, kế hoạch rollback | DBA + SRE | Kết quả test, baseline dự kiến |
| T−1 ngày | Xác minh event provider, kiểm tra freeze và gửi thông báo | Change manager | Lịch UTC, thông báo người liên quan |
| T−30 phút | Kiểm tra STS, resource IDs, dashboards, alarms, health và go/no-go | Executor + observer | Checklist có timestamp |
| T=00:30 ICT | Bắt đầu runbook đã duyệt, ghi event/log | Executor | Operation/request ID |
| T+10–30 phút | Đo business SLIs, connection, Pod health, queue lag | Observer | Dashboard và quyết định tiếp tục/dừng |
| Trước 02:00 ICT | Hoàn thành hoặc kích hoạt đường phục hồi trong mốc an toàn | Incident lead | Trạng thái, rủi ro còn lại |
| Sau window | Kiểm tra nghiệp vụ và ổn định, gửi kết quả | SRE + business owner | Post-change verification |
| T+1 ngày | Rà soát chi phí/alert/drift và đóng change | Owner | Change record cuối |

Mốc ở bảng là **mốc minh họa**, không quy định bắt buộc cho mọi sản phẩm. Với thay đổi có bản chất không thể rollback tức thì (ví dụ migration dữ liệu), phải tính giới hạn **last safe rollback point** từ bước thiết kế, không đợi sát hết window mới đánh giá.

### 8.2. RACI và đường báo động

| Vai trò | Trách nhiệm |
| --- | --- |
| Change owner | Chịu trách nhiệm mục tiêu, phạm vi, kết quả và kế hoạch |
| Executor | Thao tác trên cloud bằng role được cấp đúng quyền |
| Observer/SRE | Theo dõi SLI/alert, ghi bằng chứng và chủ động yêu cầu dừng |
| DBA/Network/App specialist | Đánh giá phụ thuộc chuyên môn, khôi phục khi phát sinh lỗi |
| Approver | Chấp thuận phạm vi/giờ/rủi ro, xử lý ngoại lệ |
| Communication owner | Thông báo trước, trong, sau thay đổi cho người dùng/đơn vị liên quan |
| Incident commander | Điều phối nếu phải chuyển từ change sang sự cố |

Trong một nhóm nhỏ có thể kiêm vai trò, nhưng vẫn phải rõ **ai được quyền nói "dừng"** và ai quyết định chuyển sang rollback/forward-fix. Không để một script tự động ghi trạng thái `SUCCESS` trước khi các kiểm chứng hoàn tất.

### 8.3. Mẫu nội dung thông báo

~~~text
Tiêu đề: Thông báo bảo trì có kế hoạch - Order API / RDS
Change ID: CHG-2026-1205-RDS
Thời gian: 00:30-02:00 ngày 05/12/2026 (Asia/Ho_Chi_Minh, UTC+07)
             = 17:30-19:00 ngày 04/12/2026 UTC
Thành phần: RDS production và luồng API/worker dùng RDS
Tác động dự kiến: kết nối DB có thể gián đoạn ngắn, ứng dụng sẽ retry
Điều kiện thực hiện: change được phê duyệt, health/backup/rollback đủ
Điểm liên hệ: on-call/incident channel của đơn vị vận hành
Thông báo tiếp theo: khi bắt đầu, khi hoàn tất hoặc nếu vượt ngưỡng ảnh hưởng
~~~

Truyền thông theo **mức ảnh hưởng thực**, không ghi "không gián đoạn" chỉ vì nhà cung cấp nói có HA. Nếu đã xảy ra outage vượt dự kiến, cập nhật kênh incident và mốc phục hồi mới dựa trên dữ liệu đo.

## 9. Runbook thực thi, rollback và kiểm tra hậu thay đổi

### 9.1. Trình tự bốn cổng kiểm soát

~~~mermaid
flowchart TD
  A["Change approved + window hợp lệ"]
  B["G1: Preflight identity / scope / backup / health"]
  C{"GO?"}
  D["G2: Triển khai theo batch / canary"]
  E{"SLI và nghiệp vụ trong ngưỡng?"}
  F["G3: Mở rộng rollout hoặc hoàn tất"]
  G["G4: Quan sát, xác minh, ghi audit"]
  H["NO-GO / Hoãn / Escalate"]
  I["Dừng thay đổi, rollback hoặc forward-fix<br/>theo quyết định incident lead"]
  A --> B --> C
  C -->|"Không"| H
  C -->|"Có"| D --> E
  E -->|"Không"| I
  E -->|"Có"| F --> G
~~~

**G1 — Preflight:** so đúng AccountId/Arn, RegionId, resource IDs, phiên bản và baseline. Chụp backup/snapshot phù hợp và xác minh có thể dùng backup khi cần. Kiểm tra quyền giảm thiểu rủi ro: role thao tác chỉ có quyền cần thiết, role đọc log tách khỏi role sửa/xóa khi có thể.

**G2 — Triển khai từng phần:** nếu thay đổi hỗ trợ, áp dụng canary một backend, một node pool hoặc một nhóm consumer trước. Ghi chính xác timestamp, config/version trước/sau, request ID và người chạy. Với resource có cấu hình bất biến hoặc không hỗ trợ canary, cần giải thích biện pháp thay thế.

**G3 — Quyết định tiếp tục:** so SLI và business event với baseline. Không chỉ chờ trạng thái API `Success`. Nếu vi phạm ngưỡng, dừng batch sau.

**G4 — Hậu kiểm:** health/ready replica, SQL thử nghiệp vụ, queue lag, DNS/routing, 5xx, chi phí phát sinh, config drift, audit và kết quả thông báo.

### 9.2. Rollback và forward-fix khác nhau

| Kiểu thay đổi | Rollback thường có thể làm gì? | Giới hạn cần kiểm tra |
| --- | --- | --- |
| Config ứng dụng | Re-deploy image/config trước qua pipeline đã duyệt | Schema/data migration không tương thích phiên bản cũ |
| ALB/SG/route | Khôi phục rule/route/lister/backend trước | Bất kỳ thay đổi ngoài scope xảy ra trong lúc thực thi |
| ACK node image/cluster upgrade | Có thể phải dùng node pool/image dự phòng, redeploy hoặc kế hoạch riêng | Kubernetes/control plane upgrade không phải lúc nào hỗ trợ downgrade |
| RDS switchover/upgrade | Có thể dùng HA và khôi phục cấu hình/backup theo điều kiện | Không thể giả định "switch back" hoàn nguyên mọi trạng thái hoặc dữ liệu |
| OSS lifecycle/KMS/RAM policy | Có thể revert policy nếu còn hiệu lực | Dữ liệu đã xóa, key bị mất hoặc secret bị lộ không thể khôi phục chỉ bằng revert |
| ROS/Terraform | Apply template/state mới hoặc rollback do công cụ hỗ trợ | Resource replacement, dữ liệu stateful, drift và backup |

**Forward-fix** là sửa lỗi bằng cấu hình hoặc phiên bản mới khi rollback không khả thi hoặc sẽ gây tác động lớn hơn. Đây là quyết định có rủi ro cần owner/incident lead phê duyệt, không phải lựa chọn mặc định khi không có runbook rollback.

### 9.3. Ngưỡng dừng cần lượng hóa

Ví dụ các **ngưỡng giả định phục vụ học tập**:

- HTTP 5xx vượt **2% trong 5 phút** với đủ lượng mẫu; hoặc endpoint checkout thất bại liên tiếp.
- Ready replicas của API thấp hơn **2** trong hơn **3 phút** khi SLO yêu cầu hai replica.
- RDS connection errors tăng kéo dài hơn **2 phút** hoặc connection pool đạt giới hạn đã xác lập.
- Queue lag vượt **10 phút** và tiếp tục tăng, trong khi consumer chưa phục hồi.
- Có giao dịch sai dữ liệu, ghi lặp hoặc rủi ro mất dữ liệu: **dừng và chuyển incident ngay**, không chờ đủ cửa sổ quan sát.

Các ngưỡng này không phải khuyến nghị mặc định của Alibaba Cloud. Phải hiệu chỉnh theo baseline, business SLO, số lượng request và độ trễ telemetry; ví dụ lưu lượng rất thấp thì tỷ lệ lỗi 2% có thể thiếu ý nghĩa thống kê.

## 10. Lập lịch và tự động hóa bằng OOS, ROS, CLI

### 10.1. OOS Scheduled O&M và TimerTrigger

**CloudOps Orchestration Service (OOS)** cung cấp Scheduled O&M để chạy template một lần hoặc lặp lại theo lịch. Tài liệu OOS mô tả action **`ACS::TimerTrigger`**, cho phép xác định lịch bằng `cron`, `at` hoặc `rate`. Với cron, thời gian mặc định tính theo **UTC**, hoặc đặt `TimeZone` khi cần.

Ví dụ **chỉ minh họa các thuộc tính của bước trigger**, chưa phải template chạy hoàn chỉnh:

~~~yaml
Tasks:
  - Name: maintenanceTimer
    Action: ACS::TimerTrigger
    Properties:
      Type: cron
      Expression: '0 30 17 ? * *'
      TimeZone: UTC
      StartDate: '2026-12-04T00:00:00Z'
      EndDate: '2026-12-06T00:00:00Z'
~~~

Mẫu minh họa cửa sổ kích hoạt quanh **17:30 UTC**. OOS định nghĩa cron theo cú pháp riêng; khi triển khai phải xem bảng tham số/cron theo phiên bản và xác minh preview lịch. **Đừng biến trigger thành lệnh restart/delete** chỉ vì đã đến giờ: template nên có bước kiểm tra trạng thái, scope, approval và điều kiện dừng. Catalog OOS có các action như `ACS::CheckFor`, `ACS::WaitFor`, `ACS::Approve` và `ACS::Notify` tùy template/khả năng được hỗ trợ.

Trước khi bật recurring schedule, cần trả lời: ai được đổi template? Role nào chạy? Khi có event khẩn hoặc freeze, cách tạm dừng thế nào? Nếu một run chưa hoàn tất mà lịch mới bắt đầu, hệ thống có chống chạy trùng không?

### 10.2. ROS change set và Terraform plan

Với thay đổi hạ tầng được quản lý qua **Resource Orchestration Service (ROS)**, **change set** cho phép xem resource nào được thêm, sửa, xóa hoặc thay thế trước khi áp dụng. Change set **chỉ có hiệu lực khi được execute**; nó không bảo đảm thay đổi sẽ thành công và không thay thế kiểm tra quota, permission hay ảnh hưởng nghiệp vụ. Terraform cũng cần review plan/state/provider/account/region và có khóa state trước apply.

Quy trình khuyến nghị:

1. Khóa version template/module và ghi commit/tag.
2. Tạo ROS change set hoặc Terraform plan từ đúng account/region/state.
3. Đối chiếu **resource replacement, delete và shared dependency** với danh sách được duyệt.
4. Chạy preflight và xác minh maintenance window.
5. Execute/apply bằng role đúng phạm vi, theo dõi event và health.
6. Lưu plan, operation ID, kết quả, drift sau deploy và link change ticket.

Không sử dụng CLI thay đổi trực tiếp một resource rồi bỏ qua state của IaC. Nếu phải sửa khẩn qua console/API, ghi lại và reconcile state/template theo quy trình sau sự cố.

### 10.3. Audit và điều phối sự kiện

**CloudMonitor** và event subscription giúp theo dõi sự kiện ECS/RDS/ACK và alert, còn **ActionTrail** lưu dấu vết cloud management API. **SLS** và hệ thống monitoring của ứng dụng lưu latency, 5xx, SQL errors, nghiệp vụ và trace ID. Nên liên kết tất cả bằng `changeId`, `resourceId`, `accountId` và khoảng thời gian có timezone.

Một dashboard thay đổi cần có **baseline trước**, vùng đánh dấu thời điểm bắt đầu/thay đổi/rollback và dữ liệu sau; nếu thiếu mốc annotation, rất khó phân biệt lỗi do change với lỗi xảy ra đồng thời từ nguyên nhân khác.

## 11. Ví dụ hoàn chỉnh: lịch switchover RDS và kiểm tra ACK

**Bối cảnh giả định:** API đơn hàng chạy 3 Pod ACK trên 3 node; RDS MySQL High Availability có lịch switchover bảo trì; worker nhận event và ghi dữ liệu vào RDS. RDS event có thể được chọn thời điểm trong giới hạn nhà cung cấp. Cùng tuần, nhóm platform cũng đề xuất nâng OS node pool ACK.

### 11.1. Đánh giá ảnh hưởng

| Hạng mục | Đánh giá | Quyết định |
| --- | --- | --- |
| RDS switchover | API/worker có thể mất kết nối và retry; đơn hàng có nguy cơ lặp nếu logic chưa idempotent | Kiểm tra reconnect, timeout, retry, transaction, kiểm thử staging |
| ACK node upgrade | Pod eviction, khả năng thiếu Ready Pod và pressure tài nguyên | Kiểm tra PDB/replica/node capacity; không nâng cùng đợt RDS |
| ALB/Ingress | Có thể là đường chung của API, theo dõi healthy target | Giữ health check dashboard và baseline |
| Backup | Dữ liệu giao dịch cần phục hồi, backup phải được xác minh | Owner DBA kiểm tra restore khả dụng trước go |
| Truyền thông | Có khả năng gián đoạn giao dịch ngắn | Gửi thông báo với giờ địa phương + UTC, impact và liên hệ |

### 11.2. Quyết định lịch

1. Chọn một đêm có số giao dịch thấp theo dữ liệu CloudMonitor/SLS, không xung đột batch và freeze.
2. Cập nhật **RDS maintenance window/scheduled event** theo khả năng dịch vụ và deadline, kiểm tra lại mốc thực sau khi lưu.
3. Đưa **ACK node upgrade** sang một window khác sau khi RDS đã ổn định và các chỉ số trở về baseline. Tách như vậy giúp giảm rủi ro cộng dồn và dễ xác định nguyên nhân.
4. Kiểm tra contacts CloudMonitor/RDS, người trực on-call và quyền điều hành.
5. Chỉ bắt đầu khi tất cả điều kiện go/no-go được đánh dấu hoàn tất.

### 11.3. Diễn tập và hậu kiểm

Trên môi trường staging có cấu hình tương đồng, diễn tập **mất kết nối DB ngắn**, theo dõi request, worker, giao dịch và thời gian reconnect. Có thể diễn tập drain node ACK **trong một bài kiểm thử riêng** để xác nhận PDB/replica, tránh gộp hai biến số. Sau switchover production, kiểm tra:

- API tạo đơn hàng/thanh toán theo kịch bản kiểm tra được phép; không tạo giao dịch thật ngoài quy trình.
- Không có duplicate order/event do retry.
- RDS instance trở lại trạng thái vận hành; connection pool/replication lag bình thường.
- ACK Pod Ready, ALB healthy targets ổn định, queue backlog quay về mức nền.
- Dashboard error rate, latency, business throughput đạt ngưỡng đã duyệt trong observation window.

Nếu không đạt, dừng change tiếp theo và thực thi runbook ứng phó thích hợp; chỉ đóng ticket khi có đủ bằng chứng về dịch vụ và dữ liệu.

## 12. Bài thực hành: lập kế hoạch bảo trì thay đổi cho ứng dụng Java

**Đề bài:** một nhóm vận hành ứng dụng Spring Boot trên Alibaba Cloud với ALB → ACK API → RDS MySQL, sử dụng OSS cho hóa đơn và một worker Function Compute/ACK xử lý sự kiện. Nhóm định **nâng cấp node pool ACK và cập nhật cấu hình RDS** trong cùng tuần. Bạn là người phụ trách xây dựng kế hoạch thay đổi và trình duyệt.

### Nhiệm vụ 1 — Lập scope và bản đồ phụ thuộc

Xác định account, region, VPC, ACK cluster/node pool, RDS instance, các Pod/replica, PVC, ALB, OSS, queue, các ứng dụng dùng chung. Vẽ DFD tương tự phần 3, đánh dấu đường có thể gián đoạn khi RDS switch và khi node bị drain.

### Nhiệm vụ 2 — Đánh giá rủi ro

Lập bảng ít nhất **sáu rủi ro** gồm resource, kịch bản, người dùng bị ảnh hưởng, L/I, bằng chứng, owner, biện pháp và residual risk. Đánh giá riêng: thiếu Pod capacity; PDB quá chặt; connection pool không tự reconnect; retry gây ghi lặp; backup chưa kiểm chứng; đường egress/ALB bị ảnh hưởng khi node thay.

### Nhiệm vụ 3 — Chọn maintenance windows

Đề xuất hai cửa sổ **tách biệt** dựa trên biểu đồ tải và lịch kinh doanh giả định. Mỗi window ghi:

- Ngày giờ địa phương **Asia/Ho_Chi_Minh** với `+07:00`.
- Mốc UTC tương ứng, khoảng preflight, execution, rollback và observation.
- Sự kiện/giới hạn từ provider, người trực và freeze conflicts.
- Lý do đủ capacity và khả năng phục hồi trong cửa sổ.

Nếu RDS sự kiện ở trạng thái urgent không thể dời, điều chỉnh kế hoạch ACK và kênh ứng phó thay vì cố bỏ qua deadline provider.

### Nhiệm vụ 4 — Viết go/no-go, runbook và rollback

Yêu cầu tối thiểu: bản kê resource ID, plan/phiên bản, xác minh STS, dashboard baseline, điều kiện SLI, diễn tập backup/restore, PDB/replica, checklist nhóm trực, ai được quyền dừng, trigger rollback và cách thông báo. Đưa ra cách xử lý khi change đã hoàn thành ở control plane nhưng SLI chưa hồi phục.

### Nhiệm vụ 5 — Thiết kế hậu kiểm

Đưa ra ít nhất **năm phép kiểm tra** với kết quả mong đợi và nguồn bằng chứng: API success, latency, RDS connections/lag, Ready Pod, queue backlog, ALB healthy target, nghiệp vụ không trùng, audit cloud operations. Xác định rõ **thời điểm đóng change** và trường hợp phải mở incident.

### Sản phẩm bàn giao mẫu

| Artifact | Nội dung tối thiểu |
| --- | --- |
| `change-record.md` | Mục tiêu, phạm vi, thời gian địa phương/UTC, owners, approvers |
| `impact-matrix.md` | Luồng business, phụ thuộc, L/I, biện pháp, residual risk |
| `maintenance-timeline.md` | Mốc preflight, execution, rollback deadline, observation |
| `runbook.md` | Lệnh/thao tác được duyệt, trạng thái dự kiến, stop conditions |
| `verification.md` | Baseline, SLI, kiểm tra trước/sau, người xác minh và timestamp |

Các tên file trong bảng là **đầu ra bài thực hành minh họa**, không phải yêu cầu tạo tệp mới trong module lúc viết bài học.

## 13. Câu hỏi tự kiểm tra và lỗi thường gặp

**Câu hỏi:**

1. Vì sao bảo trì được lên lịch ngoài giờ cao điểm vẫn có thể làm ngừng dịch vụ?
2. Khi RDS hiển thị `Maintaining Instance`, liệu mọi kết nối ứng dụng có luôn không gián đoạn? Cần chuẩn bị gì?
3. PDB đảm bảo điều gì khi ACK drain node và không đảm bảo điều gì nếu cluster thiếu capacity?
4. Vì sao cần đổi giờ trên thông báo thành cả `Asia/Ho_Chi_Minh` và UTC?
5. ROS change set giúp kiểm tra điều gì và không thể chứng minh điều gì về thành công của thay đổi?
6. Nếu API 5xx trở về 0 nhưng queue còn tồn hơn một giờ, change đã thành công chưa?
7. Khi một security patch khẩn không thể hoãn, change process phải thay đổi thế nào để vẫn bảo vệ dữ liệu và khả năng audit?
8. Vì sao rollback một cấu hình cloud khác rollback dữ liệu đã bị xóa hoặc schema đã migration?

**Những lỗi nên tránh:**

- Chọn maintenance window chỉ vì "nửa đêm" mà không đối chiếu tải thật và công việc batch.
- Chỉ ghi ngày giờ địa phương, quên timezone/UTC hoặc nhầm giờ hiển thị của console.
- Đánh giá trên số resource thay đổi thay vì các **luồng nghiệp vụ và phụ thuộc dùng chung**.
- Cho rằng maintenance window của provider đảm bảo zero downtime hoặc mọi event đều cho phép đổi lịch.
- Gộp nâng RDS, ACK, ALB trong một đợt khiến rủi ro cộng dồn và khó truy nguyên.
- Chỉ kiểm tra API trả success, không kiểm tra connection pool, Ready Pod, latency, event lag và dữ liệu.
- Đặt PDB nhưng không có replica/năng lực node để drain thành công.
- Viết "có thể rollback" mà thiếu kịch bản, giới hạn thời gian và dữ liệu cần phục hồi.
- Không có owner của quyết định go/no-go hoặc người theo dõi sự cố.
- Đóng ticket trước observation window, không lưu request ID/event/ActionTrail.
- Tự động hóa OOS theo giờ nhưng không xét approval, scope và việc chạy trùng.

## 14. Tài liệu tham khảo chính thức

Các tài liệu Alibaba Cloud dưới đây giúp kiểm tra hành vi theo từng dịch vụ, loại instance và phiên bản trước khi áp dụng cho production:

1. [ApsaraDB RDS for MySQL — Set a maintenance window](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/set-the-maintenance-window-of-an-apsaradb-rds-for-mysql-instance) — maintenance window, trạng thái bảo trì và kết nối lại.
2. [ApsaraDB RDS for MySQL — Manage scheduled events](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/manage-scheduled-events-2) — mức khẩn cấp và lịch switchover.
3. [ApsaraDB RDS for MySQL — Change instance specifications](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/change-the-specifications-of-an-apsaradb-rds-for-mysql-instance) — thời điểm switch và giới hạn thao tác.
4. [ECS — System events](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-of-ecs-system-events) — phân loại event và vòng đời.
5. [ECS — System event summary](https://www.alibabacloud.com/help/en/ecs/user-guide/summary) — `SystemMaintenance.Reboot` và event CloudMonitor.
6. [ACK — Upgrade clusters](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/upgrade-clusters/) — node drains, PDB và ảnh hưởng phiên bản.
7. [ACK — Upgrade node pools](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/node-pool-updates) — điều kiện, timeout và capacity.
8. [ACK — Managed node pool and automated O&M](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/create-a-node-pool) — bảo trì tự động và maintenance window.
9. [CloudMonitor — System events](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/user-guide/view-system-events-1).
10. [CloudMonitor 2.0 — Event Center subscriptions](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/subscribe-to-events-monitored-by-cloud-products-and-send-notifications).
11. [CloudOps Orchestration Service — Scheduled O&M](https://www.alibabacloud.com/help/en/oos/getting-started/perform-scheduled-o-and-m).
12. [OOS — ACS::TimerTrigger](https://www.alibabacloud.com/help/en/oos/user-guide/acs-timertrigger).
13. [ROS — Change sets](https://www.alibabacloud.com/help/en/ros/user-guide/change-set-management/).
14. [ROS — Execute a change set](https://www.alibabacloud.com/help/en/ros/user-guide/execute-a-change-set).
15. [ActionTrail — Query events quickly](https://www.alibabacloud.com/help/en/actiontrail/quick-query-events).
16. [ActionTrail — Product overview](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail).

**Kết quả mong đợi:** một thay đổi hạ tầng được lập lịch có trách nhiệm cần nối được **resource/identity → nghiệp vụ/phụ thuộc → rủi ro → maintenance window có múi giờ rõ ràng → go/no-go → runbook và phục hồi → giám sát/hậu kiểm → bằng chứng kiểm toán**. Lập lịch đúng làm giảm xác suất va chạm; đánh giá ảnh hưởng và khả năng phục hồi mới quyết định thay đổi có an toàn với ứng dụng hay không.
