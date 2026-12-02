# Rollback migration và ngừng hạ tầng cũ có kiểm soát

Di chuyển hệ thống lên Alibaba Cloud không kết thúc ở thời điểm bật DNS hoặc khi một tác vụ migration báo **Completed**. Sau khi người dùng bắt đầu ghi dữ liệu vào hệ thống mới, việc quay lại môi trường cũ có thể gây **mất đơn hàng, ghi trùng giao dịch, sai lệch tồn kho hoặc chia đôi nguồn dữ liệu**. Ở chiều ngược lại, nếu tiếp tục giữ hạ tầng cũ quá lâu, doanh nghiệp vẫn phải trả chi phí, duy trì tài khoản và vá bảo mật cho hai môi trường, đồng thời tăng nguy cơ định tuyến nhầm.

Bài thuộc chương **Di chuyển hệ thống lên Alibaba Cloud** của module `CLOUD_PROVIDERS_ALIBABA`. Người học sử dụng các kiến thức về tài khoản và RAM, VPC, ECS, OSS, ApsaraDB RDS, ACK, tích hợp sự kiện, quan sát vận hành và tối ưu chi phí để thiết kế một quy trình **cutover có thể đánh giá, rollback có điều kiện và decommission hạ tầng cũ theo từng cửa kiểm soát**.

**Phân biệt ba khái niệm:**

- **Cutover:** chuyển ứng dụng, người dùng hoặc nguồn ghi chính sang hệ thống Alibaba Cloud đích.
- **Rollback:** khôi phục trạng thái phục vụ ở hệ thống trước thay đổi. Rollback có thể chỉ đổi phiên bản ứng dụng hoặc định tuyến; với database có ghi mới, **rollback còn là bài toán nhất quán dữ liệu**.
- **Decommission:** ngừng sử dụng, thu hồi quyền, lưu giữ bằng chứng và sau đó mới giải phóng hạ tầng nguồn không còn cần thiết, theo quy trình phê duyệt và retention.

> **Nguyên tắc trung tâm:** giữ một nguồn ghi dữ liệu có thẩm quyền tại một thời điểm, xác minh đường rollback *trước* khi đổi lưu lượng và không tháo hạ tầng cũ khi chưa có bằng chứng hệ thống mới ổn định, backup/restore đã thử và người chịu trách nhiệm chấp thuận.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt rollback **ứng dụng/traffic** với rollback **database, object storage và side effects**.
2. Xác định mốc **reversibility**, RPO/RTO, point of no return, rollback window, tiêu chí go/no-go và cơ chế khóa ghi một phía.
3. Xây dựng quy trình cutover từ nguồn sang ECS/ACK, RDS, OSS và ALB trên Alibaba Cloud với monitoring và điểm kiểm tra dữ liệu.
4. Sử dụng đúng cơ chế **Server Migration Center (SMC)** và **Data Transmission Service (DTS)**; hiểu vai trò của incremental migration và reverse migration/synchronization.
5. Thiết kế thay đổi DNS/GTM/ALB, session, jobs và tích hợp bên ngoài để giảm ảnh hưởng và tránh split-brain.
6. Soạn runbook rollback khi cutover thất bại ở các thời điểm khác nhau, kể cả khi dữ liệu đã được ghi vào đích.
7. Lập kế hoạch decommission hạ tầng cũ theo từng phase: giám sát, cô lập, thu hồi quyền, lưu trữ, hủy/giải phóng và kiểm tra chi phí.
8. Diễn tập phục hồi, chứng minh tính đúng đắn dữ liệu và thực hiện sign-off có audit.

## 1. Kịch bản di chuyển: từ hệ thống cũ lên Alibaba Cloud

Giả sử một nền tảng bán hàng vận hành tại trung tâm dữ liệu cũ với:

- Máy ảo Linux chạy `gateway`, `order-service` và `payment-service` (Spring Boot).
- Cơ sở dữ liệu MySQL tự quản lý, object storage/file server và một queue phục vụ đơn hàng.
- DNS công khai, load balancer cũ, TLS certificates, scheduled jobs và webhook từ đối tác.
- Các dependency nội bộ như SMTP, Identity Provider, hệ thống hóa đơn và ERP.

Hệ thống đích trên Alibaba Cloud:

- `ALB` nhận traffic; `ACK` hoặc `ECS` chạy ứng dụng.
- `ApsaraDB RDS for MySQL` chứa dữ liệu giao dịch; `OSS` chứa file/ảnh/hóa đơn.
- `DTS` chuyển schema/full/incremental data khi loại nguồn và engine được hỗ trợ.
- `SMC` tạo ECS image hoặc migrate server khi cần giữ OS/application runtime.
- `CloudMonitor`, `ARMS`, `SLS`, `ActionTrail` theo dõi resource, request, traces, log và hành động quản trị.
- `Cloud Backup`/snapshots, RAM/KMS/VPC và backup riêng bảo vệ khả năng phục hồi.

~~~mermaid
flowchart LR
  U[Client / Web / Mobile] --> D[DNS hoặc GTM]
  D --> OLD[LB cũ và ứng dụng cũ]
  D --> NEW[Alibaba Cloud ALB / ACK / ECS]
  OLD --> ODB[(MySQL nguồn)]
  OLD --> OF[(File / object cũ)]
  NEW --> NDB[(ApsaraDB RDS)]
  NEW --> NF[(OSS)]
  ODB -->|DTS forward incremental| NDB
  NDB -. DTS reverse khi được cấu hình .-> ODB
  OF -->|Copy / delta sync| NF
  SMC[SMC image migration] -. di chuyển VM .-> NEW
  OBS[CloudMonitor / ARMS / SLS] -. SLI .-> NEW
  OBS -. quan sát .-> OLD
~~~

Sơ đồ có hai hướng DTS để **giải thích lựa chọn**, **không có nghĩa nên bật đồng thời hai luồng hai chiều vô điều kiện**. Nguồn ghi chính phải được kiểm soát; chỉ triển khai reverse stream đúng thời điểm/theo phương án DTS hỗ trợ và đã thử. Nếu hai bên cùng ghi không được điều phối, CDC không tự giải quyết xung đột ứng dụng.

### 1.1. Quyền sở hữu và trách nhiệm

| Vai trò | Nhiệm vụ trước cutover | Nhiệm vụ khi rollback / decommission |
|---|---|---|
| **Incident Commander / Migration lead** | Xác nhận go/no-go, maintenance window và điểm rollback. | Quyết định dừng, rollback/roll-forward, lịch cập nhật và sign-off. |
| **Application owner** | Chốt release, health checks, idempotency, client configs. | Kiểm chứng API, workflow người dùng và side effects sau đổi hướng. |
| **DBA / Data owner** | DTS task, schema mapping, CDC lag, backup, write freeze. | Quyết định single writer, reverse sync, đối soát dữ liệu và tính toàn vẹn. |
| **Network/DNS owner** | VPC, VPN/Express Connect, ALB, DNS/GTM, firewall. | Chuyển traffic có giám sát, chống split traffic và dọn tuyến cũ. |
| **Security/IAM** | Roles, secrets, encryption, TLS và audit. | Thu hồi quyền nguồn, kiểm chứng không có credential còn sử dụng. |
| **Operations/SRE** | ARMS/SLS dashboards, alerting, rollback rehearsals. | Giám sát sau cutover, runbook và bảo toàn bằng chứng. |
| **FinOps/Asset owner** | Baseline chi phí cũ và dự toán hạ tầng mới. | Xác minh tài nguyên cũ thực sự ngừng tính phí, hợp đồng được kết thúc đúng hạn. |
| **Business/Product owner** | Chấp nhận downtime, RPO/RTO, test nghiệp vụ. | Chấp thuận rủi ro mất dữ liệu nếu có và xác nhận đóng migration. |

Một người có thể giữ nhiều vai trò ở hệ thống nhỏ, nhưng **người có quyền xóa database/backup không nên tự quyết định mất dữ liệu chấp nhận được**. Quyết định rollback sau khi có ghi mới là quyết định nghiệp vụ lẫn kỹ thuật.

## 2. Bản đồ khả năng rollback: tài nguyên nào có thể quay lại?

### 2.1. Phân loại dữ liệu và side effects

| Thành phần | Trước có ghi ở đích | Sau có ghi ở đích | Điều kiện rollback |
|---|---|---|---|
| **Ứng dụng stateless ECS/ACK** | Có thể chuyển lại image/config/release cũ. | Có thể rollback code/route, nhưng phải tương thích schema và dữ liệu đã sinh. | Release cũ còn chạy được, secrets/cert và API contracts phù hợp. |
| **RDS/MySQL** | Nguồn cũ còn dữ liệu chủ, backup và CDC forward đủ. | Dữ liệu mới có thể chỉ ở đích. | Reverse incremental hợp lệ hoặc quy trình replay/đối soát được phê duyệt. |
| **OSS/file** | File nguồn được giữ, delta copy đã kiểm chứng. | File upload/delete/metadata mới có thể chỉ ở OSS. | Đồng bộ ngược có kiểm soát, manifest/checksum, versioning hoặc mapping rõ. |
| **Queue/event** | Chưa có event mới hoặc consumer cũ đang là chủ. | Có message đã xử lý một phần ở đích, có thể gửi lại khi rollback. | Event ID/idempotency, DLQ/replay plan, checkpoint/offset và owner. |
| **Thanh toán/đối tác** | Hệ thống cũ tiếp tục quản lý side effects. | Có giao dịch bên ngoài đã hoàn tất, **không thể “undo” bằng DNS**. | Reconciliation với provider, không charge lại; compensation nghiệp vụ nếu cần. |
| **DNS/ALB routing** | Trỏ lại old endpoint khi old còn healthy. | Một phần client vẫn cache endpoint mới, có session/tokens ở cả hai nơi. | Drain/TTL/connection management; không mặc định cutover đồng thời toàn mạng. |
| **Schema migration** | Schema cũ chưa bị thay đổi không tương thích. | Schema ở đích có thể không chạy được với version cũ. | Expand/contract migration, schema-compatibility test hoặc kế hoạch DB restore được duyệt. |
| **External callbacks/jobs** | Đường webhook/job cũ còn hoạt động. | Callback đã đăng ký ở môi trường mới hoặc đã xử lý ở đó. | Routing, credential, webhook ownership, dedup/replay và kiểm soát lịch. |

**Không được lấy việc giữ VM cũ làm bằng chứng đủ để rollback.** Có thể rollback ứng dụng nhưng không rollback được trạng thái thanh toán, dữ liệu hay webhook. Ngược lại, với lỗi không ảnh hưởng tính đúng đắn dữ liệu (ví dụ ALB health check sai), sửa tại đích và **roll-forward** thường an toàn hơn việc chuyển toàn bộ hệ thống trở lại.

### 2.2. RPO, RTO và rollback window

- **RPO:** mức dữ liệu có thể chấp nhận mất khi khôi phục. Với thanh toán/đơn hàng, kỳ vọng thường rất thấp; phải lấy mục tiêu từ chủ nghiệp vụ thay vì tự gán giá trị.
- **RTO:** thời gian tối đa để khôi phục dịch vụ; bao gồm thời gian xác định lỗi, ra quyết định, chuyển traffic, xử lý dữ liệu và kiểm tra.
- **Rollback window:** khoảng thời gian hệ thống cũ còn được giữ ở trạng thái *có thể nhận traffic và ghi dữ liệu hợp lệ*; **không tương đương retention backup**.
- **Point of no return:** thời điểm hoặc sự kiện mà rollback như thiết kế ban đầu không còn hợp lệ — ví dụ thay schema không tương thích, hết binlog cho reverse CDC, xóa source DB, rotate key làm source không đọc được dữ liệu, hoặc bắt đầu ghi ở đích mà không có đường chuyển dữ liệu ngược.

Mốc rollback được đánh giá lại theo thời gian. Ví dụ giữ hạ tầng cũ 14 ngày **không đảm bảo** rollback ngày thứ 10 nếu reverse DTS đã dừng từ ngày thứ hai.

### 2.3. Mô hình trạng thái của migration

~~~mermaid
stateDiagram-v2
  [*] --> PREPARED
  PREPARED --> REHEARSED: Kiểm thử restore + cutover/rollback
  REHEARSED --> FROZEN: Chặn thay đổi, chuẩn bị write freeze
  FROZEN --> CUTTING_OVER: Stop writes nguồn, chờ CDC
  CUTTING_OVER --> PROBATION: Chuyển traffic; đích là single writer
  CUTTING_OVER --> ROLLED_BACK: Không có ghi mới, đổi về nguồn
  PROBATION --> ROLLED_BACK: Dừng writes đích + reconcile ngược
  PROBATION --> ACCEPTED: Đạt SLO/đối soát trong observation window
  ACCEPTED --> QUARANTINED: Vô hiệu traffic và ghi nguồn
  QUARANTINED --> DECOMMISSIONED: Đủ approvals, backup, retention, proof
  ROLLED_BACK --> PREPARED: Sửa nguyên nhân và lên lịch lại
  DECOMMISSIONED --> [*]
~~~

Trạng thái trên là **workflow quản trị đề xuất**, không phải state machine sẵn có của DTS/SMC. Trong production, lưu bằng change ticket và trạng thái có owner, không dựa vào một file local dễ mất khi CI runner restart.

## 3. Quyết định go/no-go trước cutover

Một phiên migration phải có tiêu chí **định lượng** và quyền phê duyệt. Không bật traffic chỉ vì phần trăm tiến độ copy đã đạt 100%.

### 3.1. Ma trận kiểm tra tối thiểu

| Hạng mục | Bằng chứng trước khi GO | Nếu không đạt |
|---|---|---|
| **Inventory & dependencies** | Danh sách domain, backend, DB, OSS, queue, certificate, secrets, scheduled jobs, IP allowlist và callback. | NO-GO: bổ sung và xác minh kết nối. |
| **Tính nhất quán data** | Full load hoàn tất, incremental DTS ổn định và đã thử so sánh counts/key samples/checksums theo phạm vi; không có bảng bỏ sót. | NO-GO: đối soát và sửa mapping/CDC. |
| **Write freeze** | Có phương án dừng writes từ web, batch, cron, queue consumers, admin/API và connectors. | NO-GO nếu không thể xác nhận single writer. |
| **Rollback dữ liệu** | Reverse CDC/task hoặc phương án backup/replay đã diễn tập với engine/schema thực; lưu trước trạng thái source. | NO-GO cho giao dịch quan trọng. |
| **Hạ tầng đích** | ECS/ACK ready, RDS đủ connection/capacity, OSS policies, ALB healthy, VPC/DNS/SSL hoạt động. | NO-GO, sửa đích trong staging. |
| **Capacity & quota** | Đủ CPU/RAM, limits RDS/API, scaling policies, budget khi peak, kết nối về đối tác. | NO-GO hoặc giảm scope. |
| **Monitoring** | SLI/SLO, synthetic checks, dashboards ARMS/CloudMonitor/SLS, alert receivers và no-data alert. | NO-GO nếu không nhìn được tác động. |
| **Runbook** | Cutover, rollback, freeze và decommission runbooks có owner, access và lệnh đã thử trong lab. | NO-GO nếu thiếu quy trình an toàn. |
| **Backup & security** | Backup source/target, restore test, RAM least privilege, ActionTrail, KMS/key access, incident escalation. | NO-GO khi không bảo vệ được dữ liệu. |
| **Business** | Chấp thuận maintenance window, thông điệp khách hàng, dữ liệu có thể mất theo RPO và phương án xử lý đơn treo. | NO-GO nếu chưa phê duyệt rủi ro. |

### 3.2. Mẫu phiếu GO/NO-GO

~~~yaml
# Schema QUẢN TRỊ minh họa; không phải API config Alibaba Cloud.
migration:
  change_id: "CHG-LAB-2026-01129"
  service: "shop-platform"
  source: "on-premises-vm-and-mysql"
  destination: "alibaba-cloud-ack-rds-oss"
  target_region: "ap-southeast-1"
  cutover_window_utc: "2026-12-05T01:00:00Z/2026-12-05T03:00:00Z"
  business_owner: "shop-product-owner"
  migration_lead: "platform-sre"
  db_owner: "database-team"
  objectives:
    rpo_minutes: 0
    rto_minutes: 60
    max_error_rate_percent: 1.0
  prerequisites:
    source_backup_restored_in_lab: true
    reverse_cdc_tested: true
    source_write_freeze_tested: true
    target_smoke_test_passed: true
    monitoring_and_alert_routing_passed: true
    rollback_owner_available: true
  decision: "GO" # Do con người có thẩm quyền xác nhận
  rollback_deadline_utc: "2026-12-05T02:30:00Z"
  evidence: ["<approved-dashboard>", "<test-report>", "<change-record>"]
~~~

Các giá trị chỉ để minh họa. `rpo_minutes: 0` là **mục tiêu của nghiệp vụ**, không phải cam kết zero data loss tự động; phải chứng minh bằng cơ chế write freeze và đồng bộ/đối soát. Nếu chưa có reverse CDC an toàn thì không ghi `reverse_cdc_tested: true`.

### 3.3. Chọn canary, blue/green hay cutover toàn bộ?

- **Canary read-only:** chuyển một tỷ lệ nhỏ traffic **chỉ đọc** vào đích để kiểm tra đường request mà không phát sinh source-of-truth mới.
- **Blue/green với shared DB:** có thể chuyển dần traffic giữa ứng dụng cũ/mới cùng dùng **một DB được quản trị thống nhất**, nếu API, schema, network và data access cho phép. Rollback application đơn giản hơn nhưng rủi ro shared DB cần review.
- **Hai DB với CDC:** việc phân traffic **ghi** song song sang hai hệ thống có DB độc lập là thiết kế khó; không xem “10% canary write” là vô hại nếu không có một primary DB duy nhất hoặc cơ chế quản lý multi-writer được phê duyệt.
- **Cutover theo domain/tenant:** có thể phù hợp nếu dữ liệu được phân vùng rõ, mỗi tenant có owner và đường dữ liệu độc lập, cùng cơ chế chống nhận cùng write ở hai bên.
- **Big-bang:** đôi khi buộc phải dùng do DB không thể tách người ghi; cần maintenance window và rollback có thử nghiệm, không coi là phương án mặc định tốt nhất.

**Nguyên tắc:** nếu không chứng minh được mỗi đơn hàng chỉ có một nơi ghi có thẩm quyền, đừng chọn traffic split cho endpoint ghi có side effect.

## 4. Cutover và rollback dữ liệu với DTS

### 4.1. DTS là luồng chuyển dữ liệu, không phải máy thời gian

Alibaba Cloud **Data Transmission Service (DTS)** hỗ trợ nhiều mô hình database migration/synchronization, gồm schema, full data và incremental data theo loại nguồn/đích được công bố. Với MySQL nguồn và ApsaraDB RDS for MySQL đích, quy trình thường là:

1. Di chuyển schema tương thích và dữ liệu ban đầu.
2. Đồng bộ thay đổi gia tăng từ binlog/CDC trong khi ứng dụng còn chạy ở nguồn.
3. Đóng băng writes nguồn và đợi tất cả thay đổi cuối được áp vào đích.
4. Chuyển ứng dụng sang ghi đích.
5. Nếu cần rollback **sau khi đích đã có writes mới**, phải có đường **reverse** từ đích về nguồn hoặc đối soát/replay được phê duyệt.

Không giả định **DTS task đã có** tự tạo luồng reverse. **Data migration**, **data synchronization** và **two-way synchronization** là tính năng/quy trình khác nhau; không tự bật hai luồng song song khi chưa kiểm tra loại instance, schema, key conflicts và phiên bản engine. Tài liệu DTS cảnh báo ghi ngoài DTS vào **destination database trong lúc migration đang chạy** có thể gây overwrite/đụng độ dữ liệu. Luồng writes phải được tổ chức rõ ràng.

### 4.2. Cutover dựa theo hướng dẫn chính thức

Tài liệu Alibaba Cloud `DTS – Switch workloads` (cập nhật tháng 10/2026) mô tả thứ tự chuẩn, có thể áp dụng cho trường hợp phù hợp:

~~~mermaid
sequenceDiagram
    participant A as App cũ
    participant S as DB nguồn
    participant F as DTS forward
    participant T as RDS đích
    participant R as DTS reverse
    participant N as App mới
    Note over A,T: Trước cutover: SOURCE là writer duy nhất
    A->>S: Transaction production
    S-->>F: Binlog / CDC
    F->>T: Apply changes
    Note over A,S: Bật maintenance, stop writes, drain transaction
    Note over F,T: Đợi latency = 0 ổn định / validate
    Note over F: Pause forward migration theo thủ tục
    Note over R,T: Tạo reverse incremental từ TARGET về SOURCE
    T-->>R: New target changes sau cutover
    R->>S: Apply reverse changes
    Note over N,T: Chuyển app sang TARGET, TARGET là writer duy nhất
    N->>T: Transaction mới
    Note over S,T: Old app chưa được ghi; đích đã có ghi mới
~~~

**Checklist triển khai từng bước:**

1. **Trước maintenance:** xác nhận DTS ở trạng thái incremental migration; kiểm tra delay, error events, danh sách database/tables và schema mapping. Với tài liệu cutover, mốc tham chiếu ban đầu là latency dưới 5 giây, nhưng **chỉ vậy chưa đủ để mở writes ở đích**.
2. **Dừng writes nguồn:** chặn API tạo/sửa dữ liệu, background jobs, scheduled imports, admin tools, queue consumers, webhook/ETL và direct DB writers. Maintenance page ở frontend **không chặn được** một service nội bộ còn ghi.
3. **Kiểm tra phiên DB:** với MySQL có thể xem `SHOW FULL PROCESSLIST` hoặc `SHOW PROCESSLIST` bằng account được ủy quyền, kiểm tra session/transaction theo chính sách. Đây là bằng chứng phụ, cần phối hợp ở tầng ứng dụng và DB quyền ghi.
4. **Đợi DTS catch up:** hướng dẫn mới yêu cầu latency về `0 milliseconds`, chờ thêm **1–3 phút** để chắc rằng trạng thái không phải một lần hiển thị 0 thoáng qua; đánh giá thêm nhật ký lỗi, row counts và checksum/differential validation.
5. **Pause original migration:** sau khi dữ liệu đích đã nhất quán, tạm dừng task theo **giao diện và trạng thái DTS** được hỗ trợ. Tài liệu cảnh báo **không tự resume task đã pause**, vì có thể gây data inconsistency khi đích bắt đầu nhận writes.
6. **Cấu hình reverse migration:** khi ứng dụng vẫn dừng, chuẩn bị database account/network và tạo **task mới đi từ RDS đích về DB nguồn**, chọn **chỉ incremental data migration** theo hướng dẫn cho phương án rollback này; kiểm tra status `Running`, quyền và lag. Source database có thể cần cho phép writes từ DTS reverse, **không đồng nghĩa** bật lại writers của ứng dụng cũ.
7. **Chuyển hướng ứng dụng:** cập nhật connection endpoint/config/secrets để app mới ghi **duy nhất RDS đích**. Resume traffic/jobbing theo trình tự, theo dõi DB error, consumer lag và giao dịch thật.
8. **Giữ reverse task** trong rollback window, xác minh hàng đợi replication không tăng vô hạn và dữ liệu nguồn vẫn ở trạng thái có thể nhận traffic nếu phải quay lại.
9. **Sau observation và sign-off:** mới dừng/release DTS task không dùng, revoke DB account quyền cao và dọn các kết nối/role tạm.

Tài liệu cũ hơn đôi khi sử dụng trạng thái `Undelayed` và thao tác `Pause`/`Stop` với tên khác nhau. **Phải xác minh theo phiên bản DTS instance/console đang chạy**. `Stop` có thể chuyển task sang `Completed` không thể resume, khác với **Pause** dùng trong quy trình giữ rollback. Không click Stop/Terminate chỉ vì một job đã đạt mốc 100% nếu runbook chưa phê duyệt.

### 4.3. Đúng một writer: hàng rào chống split-brain

Việc ứng dụng cũ không còn nhận request từ DNS chưa chứng minh DB nguồn không còn writes. Cần kiểm kê và khóa các đường ghi:

| Đường ghi | Kiểm soát đề xuất |
|---|---|
| API công khai | Maintenance mode/feature flag; chặn POST/PUT/PATCH/DELETE ngoài các loại ghi có semantics đặc biệt; đừng vô tình chặn health endpoint. |
| API nội bộ | Tạm dừng workers và service-to-service writes tới nguồn; cập nhật allowlist mạng/role khi thích hợp. |
| Queue consumer | Pause consumers/checkpoint offset, chặn replay trong lúc đổi nguồn. |
| Cron/batch/ETL | Disable lịch theo change ID, ghi trạng thái và mốc cuối thành công. |
| Admin tools/BI | Chặn batch import và thao tác sửa dữ liệu trực tiếp; tách account read-only. |
| Webhook và đối tác | Có queue/relay hoặc trả response tạm theo hợp đồng, tránh drop hoặc gửi trùng callback. |
| DTS và CDC | Kiểm tra hướng apply, status và người có quyền dừng/resume. |
| External payment | Chỉ cho phép một component chủ trì side effect, dùng idempotency và query trạng thái. |

**Tại một thời điểm chỉ có một database chính được ứng dụng ghi.** Trong giai đoạn reverse, source DB có thể nhận **writes từ DTS reverse** mà không nhận writes từ ứng dụng cũ. Nếu legacy app bí mật tiếp tục ghi nguồn, sẽ có hai nguồn sự thật, phát sinh primary key conflict, overwrite hoặc dữ liệu thiếu. Khi phát hiện split-brain, **dừng các writers ngay và chuyển DBA điều tra** thay vì tin rằng đồng bộ hai chiều sẽ tự hợp nhất.

### 4.4. Rollback khi đích đã có giao dịch mới

Giả sử migration đã chuyển traffic lúc 01:00, lỗi ứng dụng xuất hiện lúc 01:20, và trong 20 phút RDS đích có 3.000 đơn hàng mới. Chỉ đổi DNS về server cũ có thể khiến 3.000 đơn đó **biến mất khỏi góc nhìn của người dùng**, dù dữ liệu vẫn tồn tại ở RDS đích.

**Quy trình an toàn:**

1. IC tuyên bố tạm dừng nhận writes ở **đích** (feature flag, queue/batch pause, giới hạn endpoint, drain transaction). Không cho app cũ nhận writes trước.
2. DBA xác minh **reverse task** vẫn khỏe, binlog/CDC đủ, cấu trúc bảng tương thích, không có source writers ngoài DTS.
3. Đợi reverse replication lag đạt mục tiêu (tốt nhất 0 ổn định theo khả năng đo), đối chiếu **watermark giao dịch**, batch IDs, số bản ghi mới và các bảng critical. Không chỉ kiểm tra một màn hình “Running”.
4. Với nghiệp vụ tài chính, lấy danh sách payment transaction IDs/side effects bên thứ ba từ hệ thống có thẩm quyền. Đảm bảo rollback không tái charge, gửi lại hóa đơn hoặc phát email trùng.
5. Ghi **điểm cutback**, traffic switch plan và expected outcome; DBA/Data owner chấp thuận không có divergence vượt RPO.
6. Chuyển app về **DB nguồn** (chạy app version tương thích), đổi route/DNS/ALB; chỉ khi traffic và kết nối mới ổn mới mở writes nguồn.
7. Theo dõi cả client đang cache endpoint mới; giữ ứng dụng đích ở trạng thái read-only hoặc maintenance, **không** để nó nhận writes.
8. Kiểm tra user journey, order counts/IDs, checksums mẫu, latency, error rate, RPO thực tế và kiểm soát queue/event sau rollback.

Nếu reverse task **chưa bắt kịp, không được cấu hình hoặc không hỗ trợ** trong tình huống này, đánh giá **roll-forward** (sửa tại đích) hoặc **restore/replay có kiểm soát** theo dữ liệu nguồn. Mọi rollback làm mất dữ liệu mới phải có **quyết định rõ ràng của business owner**, báo phạm vi mất mát và nghĩa vụ thông báo nếu áp dụng.

### 4.5. Schema, khóa ngoại, sequence và dữ liệu phi DB

Reverse CDC không giải quyết mọi xung đột:

- **Schema không tương thích:** đích đã có cột/kiểu dữ liệu mới, trigger hoặc stored procedure khác nguồn; reverse task có thể không xử lý được bản ghi mới.
- **Primary key/unique constraints:** hai writers hoặc dữ liệu cũ có thể gây collision.
- **AUTO_INCREMENT, sequence, timestamp:** các key sinh khác nguồn có thể làm lộ lỗi khi đổi qua lại.
- **Foreign keys/transaction ordering:** thay đổi theo nhiều bảng hoặc schema mapping có thể làm trạng thái ứng dụng không thể chạy trên version cũ.
- **Data type/collation/charset:** mapping giữa engine/version khác nhau có thể mất precision hoặc thay semantics so sánh; thử dữ liệu Unicode/decimal/timezone.
- **Side effects ngoài DB:** payment capture, email/SMS gửi đi, blob OSS, cache, search index và queue messages **không tự rollback** cùng MySQL.

Nếu chưa có **expand-contract schema migration** hoặc khả năng giữ version tương thích hai phía, không nên hứa rollback ứng dụng bằng cách đổi connection string. Cần thiết kế migration theo nhiều phase và kiểm thử backward compatibility.

### 4.6. Truy vấn chẩn đoán read-only và đối soát

Ví dụ MySQL, phải chạy trên **database được phép**; câu lệnh chỉ là minh họa, không tự suy luận trạng thái CDC từ một query đơn lẻ:

~~~sql
-- Xem session đang thực thi; cần quyền thích hợp.
SHOW FULL PROCESSLIST;

-- Đối chiếu số bản ghi trên bảng đã được phê duyệt,
-- sau khi đảm bảo snapshot/transaction boundary nhất quán.
SELECT COUNT(*) AS order_count FROM orders;

-- Kiểm tra watermark nghiệp vụ ở dữ liệu test,
-- không lấy MAX(updated_at) làm bằng chứng duy nhất về completeness.
SELECT MAX(updated_at) AS max_order_update FROM orders;
~~~

Số lượng bản ghi bằng nhau **không chứng minh dữ liệu giống nhau**: có thể một bên mất 10 đơn và có thêm 10 đơn khác. Thực hiện kiểm tra theo **primary keys, hashes/checksum theo lô, tổng tiền, trạng thái, reference IDs, consistency của foreign keys và đối soát với payment provider**. Với dữ liệu lớn, sampling phải dựa trên phân tầng critical, kết hợp phương án so sánh toàn bộ khi RPO yêu cầu. Không ghi PII/secrets vào incident ticket khi chia sẻ diff.

## 5. SMC: rollback máy chủ khác rollback cơ sở dữ liệu

**Server Migration Center (SMC)** dùng cho việc chuyển OS/server từ vật lý, VM hoặc cloud khác sang ECS image/instance. Theo tài liệu SMC (2026), luồng thường là full migration trước, sau đó chạy incremental ở khoảng thời gian cấu hình để tạo custom image mới hoặc cập nhật migration target.

### 5.1. Checklist khi đổi server từ nguồn cũ sang ECS

1. **Giữ source server nguyên trạng** trong rollback window; chưa release IP, license hoặc system disks.
2. Chạy full migration và tạo ECS image/instance test để xác minh OS boot, services, JVM flags, certificate store, environment variables, cron/agent và security controls.
3. Nếu dùng incremental migration, lên lịch đồng bộ định kỳ; mỗi lần đồng bộ tạo điểm ảnh phù hợp. Dữ liệu sinh trong khi incremental đang chạy có thể cần **lần đồng bộ kế tiếp**.
4. Trước final cutover, dừng **writers và services trên source server**, chạy **lần incremental cuối** đúng cách; đợi SMC `Completed` và kiểm tra toàn vẹn filesystem/app.
5. Tạo ECS đích từ image cuối, kiểm tra VPC/VSwitch/Security Group, địa chỉ IP, route, ALB health, TLS, external connectivity và startup behavior.
6. Chuyển traffic khi app mới đã Ready, đồng thời theo dõi data plane có DB/queue riêng; SMC **không phải** reverse replication cho RDS.
7. Khi rollback, đưa traffic về source server đã giữ, nhưng phải giải quyết những dữ liệu và side effects **được sinh ở ECS mới** theo từng hệ thống.

**Giới hạn quan trọng:** SMC incremental migration **không tự đồng bộ ngược** trạng thái mới trên ECS về server nguồn. Mỗi lần incremental từ nguồn tạo image mới; khi hoàn tất incremental job, tác vụ đã được final và không tự tiếp tục. Tài liệu cũng hướng dẫn xác minh image bằng tạo instance và, khi hỗ trợ, dùng OOS template `ACS-SMC-CreateAndVerifyInstance` để xác minh khả năng khởi động. `Migration Completed` không có nghĩa mọi service business đều healthy.

### 5.2. IP, DNS và identity thay đổi sau migration

- IP công khai của máy đích có thể khác; các hệ thống hardcode IP, firewall allowlists và đối tác dùng callback cần được cập nhật hoặc có lớp ALB/DNS trung gian.
- Private IP có thể được chọn theo khả năng VPC/ENI nhưng không mặc định giữ nguyên từ mạng on-prem; **trùng dải IP** qua VPN/Express Connect có thể gây routing ambiguity.
- Machine hostname, instance ID, hardware-bound license, Windows activation, OS agent và certificate trust cần được kiểm tra.
- Không copy AccessKey/SSH private key/secret đã hết hạn từ source image rồi mặc định là an toàn; tạo least-privilege RAM roles trên ECS và rotation theo policy.
- Hệ thống cũ phải giữ read-only/maintenance sau cutover để không phát sinh **split writer** với ECS mới, nhất là khi app có local state hoặc cron.

### 5.3. Không vội xóa tài nguyên trung gian SMC

SMC có thể tạo intermediate pay-as-you-go instance hoặc `SMC_Temp_Disk` để thực hiện migration. Theo tài liệu, sau khi migration thành công tài nguyên trung gian thường được tự giải phóng; nếu migration **lỗi**, một số resource có thể tồn tại và tiếp tục tính phí.

Do đó, khi dọn chi phí hãy phân biệt:

- **Tài nguyên trung gian thực sự không còn được tác vụ dùng** và được owner duyệt.
- **ECS image/snapshot dùng để xác minh/rollback** cần giữ theo retention cho đến khi migration được nghiệm thu.
- **Server nguồn cũ** chưa được phép decommission nếu vẫn là đường rollback hoặc chứa dữ liệu/bản quyền/bằng chứng cần giữ.

Không chạy script “xóa mọi ECS có tên SMC” hoặc xóa snapshot bằng pattern khi chưa kiểm tra resource ID, task status, owner và dữ liệu.

## 6. Chuyển traffic an toàn: DNS, GTM, ALB, session và kết nối cũ

### 6.1. DNS không phải công tắc toàn mạng tức thời

Khi đổi bản ghi A/CNAME sang ALB/EIP mới, client vẫn có thể giữ IP cũ do:

- Recursive DNS resolver, hệ điều hành, browser hoặc thư viện đã cache bản ghi.
- TTL không được mọi resolver tôn trọng chính xác; có nơi cache lâu hơn.
- Các kết nối HTTP keep-alive/WebSocket, mobile app hoặc proxy chưa đóng.
- Hệ thống đối tác hardcode IP hoặc cache endpoint từ config cũ.
- DNS private zone hoặc service discovery nội bộ có cấu hình khác DNS public.

Vì vậy, **rollback DNS chỉ giúp các kết nối và truy vấn tên miền sau đó thay đổi dần**, không ngăn ngay request tới backend Alibaba Cloud. Hai môi trường phải có cách **không nhận đồng thời writes** trong giai đoạn chuyển tiếp.

Đối với Alibaba Cloud, **Global Traffic Manager (GTM)** hoạt động ở cấp DNS và có health check/failover. Nó không phải reverse proxy cho từng HTTP request như ALB. Tài liệu GTM nhấn mạnh **không cam kết thời gian chuyển đổi trên toàn Internet**, vì ISP/resolver cache khác nhau. Thiết kế rollback không được giả định “TTL 60 giây thì sau đúng 60 giây không còn ai đến hệ thống mới”.

### 6.2. Lớp route và nguyên tắc single writer

~~~mermaid
flowchart TD
  A[Cutover decision] --> B[Block new writes to old]
  B --> C[Drain active sessions and jobs]
  C --> D[Verify CDC / data watermark]
  D --> E[Activate new writer on Alibaba Cloud]
  E --> F[Update DNS/GTM/ALB routing]
  F --> G[Observe old/new ingress and transactions]
  G --> H{Critical SLI and data OK?}
  H -->|Yes| I[Continue observation window]
  H -->|No| J[Freeze writes on new]
  J --> K[Reverse sync / data reconcile]
  K --> L[Switch back to old writer]
~~~

Trong cutover:

1. Giảm TTL trước maintenance **theo chính sách và giới hạn của DNS provider**, nhưng **không đặt giả định propagation tức thời**.
2. Chuẩn bị old và new endpoints, certificate/cipher, hostname, callback allowlist, WAF/SG, health checks, private routes và load balancer capacity.
3. Với API ghi, xác định **single writer** ở application/DB layer; có thể để backend cũ trả 503/maintenance/read-only sau khi chuyển nguồn, thay vì phục vụ writes không kiểm soát.
4. Chuyển từng nhóm traffic nếu có bộ định tuyến thực sự hỗ trợ **weighted routing** và dữ liệu ghi dùng một nguồn thống nhất. Nếu không, dùng cutover maintenance toàn bộ thay vì tạo dữ liệu lệch.
5. Theo dõi ingress logs của **cả hai** môi trường ít nhất qua thời gian cache/kết nối dự kiến; đừng ngừng old LB ngay sau khi thay DNS.
6. Khi rollback, **đóng writes đích, đồng bộ ngược và đối soát** trước rồi mới cho old app ghi. GTM failover chỉ giải quyết route, không có thao tác DB transaction.

### 6.3. Session, cookies và token

- Nếu session lưu trong memory của old app, cutover có thể làm người dùng mất phiên. Chọn externalized session store hoặc yêu cầu login lại theo trải nghiệm đã phê duyệt.
- Verify cùng domain cookie attributes, JWT signing keys/rotation, CSRF, OAuth redirect URIs và TLS cert ở đích. Việc copy secret sang môi trường mới phải đúng bảo mật, không mở rộng quyền tùy tiện.
- Với sticky sessions và long-lived WebSockets, có chiến lược drain hoặc reconnect; sau rollback vẫn có thể có client nối vào ALB mới.
- External integrations (payment callback, webhook, SMTP, identity provider) có thể tiếp tục gọi endpoint đã đăng ký từ trước; cần điều phối đường gọi, dedup IDs và audit.

## 7. Rollback dữ liệu OSS, file và cache

Đưa file lên **Object Storage Service (OSS)** có thể sử dụng công cụ copy/migration và delta sync; tuy nhiên **đổi tên miền quay về file server cũ không chuyển các object mới** được upload tại OSS sau cutover.

### 7.1. Xác định semantics của object

| Loại dữ liệu | Sau cutover | Rollback cần làm gì? |
|---|---|---|
| Ảnh/tài liệu bất biến (append-only) | Object mới có thể chỉ tồn tại ở OSS. | Dùng manifest object keys/checksums để copy ngược hoặc cung cấp đường đọc tạm từ OSS. |
| File ghi đè cùng key | Nhiều version hoặc lần cập nhật gần nhất có thể chỉ ở OSS. | Chọn source of truth và version đúng, không overwrite bằng bản cũ. |
| Delete operations | File đã bị xóa tại đích nhưng nguồn cũ vẫn có. | Quy định tombstone/manifest deletion, phân biệt restore và rollback nghiệp vụ. |
| Object metadata | Content-Type, ACL, tags, encryption headers, storage class có thể khác. | So sánh metadata và quyền truy cập, không chỉ checksum bytes. |
| Multipart uploads đang dở | Có nhiều phần chưa hoàn tất hoặc object chưa visible đúng kỳ vọng. | Drain upload, kiểm tra completion/abort theo policy; không xóa nhầm object hợp lệ. |
| Signed URLs/ACL | URL cũ hoặc signed URL từ OSS còn tồn tại. | Kiểm soát thời hạn sử dụng, CORS, bucket policy, CDN cache và các đường truy cập. |

**Đề xuất:** trước cutover tạo **manifest** gồm object key (có che PII nếu cần), size, checksum/digest có thể xác minh, metadata cần thiết và last successful transfer. Sau cutover ghi nhận **new/modified/deleted objects** riêng. Khi rollback, đối soát những thay đổi đó trước khi cho old service nhận writes.

Đừng xem `ETag` là SHA-256 nội dung trong mọi trường hợp: multipart upload và chế độ encryption có thể khiến ý nghĩa ETag khác với digest đơn giản. Với dữ liệu cần tính toàn vẹn, tạo/kiểm tra checksum theo phương án được OSS và ứng dụng hỗ trợ.

### 7.2. Object storage không có transaction chung với RDS

Giả sử mỗi đơn hàng có một record trong RDS và một PDF hóa đơn trong OSS:

1. DB đích lưu `invoice_id=INV-001`.
2. OSS lưu `invoices/INV-001.pdf`.
3. Rollback RDS về nguồn cũ nhưng quên copy file.
4. API nguồn trả record hóa đơn nhưng người dùng nhận 404 khi tải file.

Đây là **cross-system inconsistency**. Vì không có giao dịch nguyên tử RDS↔OSS mặc định, cần:

- Một operation ID/business key ổn định cho cả record và object.
- Outbox/job log ghi nhận side effect đã thành công và object key/version.
- Các bước reconcile trước/ sau cutback; nếu không thể copy ngay, sử dụng một đọc-hai-nguồn (read fallback) có hạn định và bảo mật, có owner rõ.
- Kiểm thử checksum và quyền đọc bằng identity cũ/mới; không cấp `public-read` chỉ để vượt qua lỗi 403.

### 7.3. Cache và search index

Redis/cache có thể được xây lại từ source of truth nếu mất cache là chấp nhận được. Nhưng một số hệ thống lưu session, idempotency key, rate-limit state hoặc workflow token trong Redis; xóa hoặc flush toàn bộ cache để rollback có thể gây **duplicate payment**, logout hàng loạt hoặc mất trạng thái job.

Search index/analytics có thể tái tạo sau cutback từ DB, song phải ghi rõ thời gian phục hồi và khả năng mất tính cập nhật. Không dùng search index như nguồn xác nhận dữ liệu giao dịch chính.

## 8. Rollback event-driven workflows và tác động bên ngoài

Khi hệ thống dùng ApsaraMQ for RocketMQ, Kafka, EventBridge, Function Compute hoặc cron jobs, **tác vụ có thể tiếp tục xử lý ngay cả khi route HTTP đã được trả về nguồn cũ**.

### 8.1. Các lớp trạng thái khác nhau

- **Accepted:** API đã nhận request nhưng job chưa hoàn tất.
- **Committed:** DB transaction hoặc outbox đã ghi thành công.
- **Published:** event đã được gửi vào queue.
- **Consumed:** worker đã nhận message; chưa chắc side effect hoàn thành.
- **Completed externally:** bên thứ ba đã charge thẻ, gửi email, tạo vận đơn hoặc hóa đơn.
- **Acknowledged:** broker nhận ack; điều này phụ thuộc semantics của consumer.

Rollback phải biết trạng thái ở **từng lớp**. Một 504 không chứng minh DB chưa commit; một message đã ack không có nghĩa email chưa được gửi, và một payment đã capture không thể đảo bằng cách khôi phục MySQL cũ.

### 8.2. Quy tắc chuyển ownership của queue

1. Xác định nhóm consumer active, group IDs, subscription, offset/checkpoint và idempotency strategy.
2. Tạm dừng producers/consumers ở môi trường cũ trước cutover; kiểm tra backlog/queue TTL và DLQ.
3. Chọn nơi xử lý message chủ đạo sau cutover. Không để hai nhóm worker cũ/mới cùng xử lý event có thể gây side effect trùng khi chưa được thiết kế.
4. Mỗi business event phải có `event_id` hoặc idempotency key được lưu bền vững; consumer cần dedup trong phạm vi semantics thực tế.
5. Khi rollback, tạm dừng consumer ở đích, ghi checkpoint, đối soát events đã xử lý và chuyển quyền consumer về nguồn.
6. Replay chỉ những events còn thiếu, có kiểm soát tốc độ và loại side effect; tránh replay toàn bộ DLQ một cách mù quáng.

### 8.3. Payment và các giao dịch không thể “undo”

Ví dụ order đã được tạo tại RDS đích và charge ở payment provider. Sau rollback, old DB chưa có order nhưng provider đã ghi charge. Nếu ứng dụng cũ retry charge, khách hàng bị trừ tiền hai lần.

**Đường xử lý đúng:**
- Query payment provider bằng **stable idempotency key/transaction ID** để biết trạng thái cuối.
- Import hoặc reconcile order và payment record ở DB phục hồi, bảo đảm ID không collision.
- Nếu buộc phải hoàn tiền, thực hiện **business compensation** có approval/audit; không gọi là DB rollback.
- Không tự giả định quyền replay các giao dịch nhạy cảm; Security và Business/Data owner tham gia phê duyệt.

## 9. Runbook rollback theo mốc thời gian

### 9.1. T0: thất bại trước khi traffic chuyển sang đích

**Tình huống:** SMC image không boot, DTS replication lag lớn, ALB health check fail hoặc app chưa kết nối được RDS; người dùng vẫn đang dùng hệ thống cũ.

1. **NO-GO:** không đổi DNS/ALB.
2. Giữ source writer và queue consumers cũ hoạt động.
3. Lưu bằng chứng task IDs, error codes, logs, source/target timestamps.
4. Sửa lỗi ở đích trong lab hoặc staging, chạy lại backup/migration delta khi hợp lệ.
5. Không cần “rollback dữ liệu đích” nếu đích chưa được phép nhận business writes; dọn tài nguyên thử nghiệm theo quy trình, bảo vệ các backup cần thiết.
6. Lên lại maintenance window và báo stakeholder.

**Success:** source service không bị ảnh hưởng, no duplicate writes, monitoring và backup đều khỏe.

### 9.2. T1: đã khóa writes nguồn nhưng chưa mở writes đích

**Tình huống:** business ở maintenance, final DTS/SMC chưa hoàn tất hoặc target smoke test fail; chưa có user writes trên RDS đích.

1. IC tuyên bố **abort cutover**.
2. Xác minh mọi writers tới nguồn vẫn đang bị chặn trong thời gian đối soát.
3. Nếu chưa có ghi mới tại đích, khôi phục source writer/service theo trạng thái đã biết tốt; không resume DTS task đã pause khi việc này trái quy trình đã áp dụng.
4. Trả traffic về source và mở writes đúng một phía; kiểm tra synthetic/order/payment.
5. Ghi độ dài downtime và dữ liệu test đã ghi ở đích, bảo đảm không có test record ảnh hưởng production.
6. Xử lý DTS/SMC task state sau khi xác nhận service nguồn ổn định.

**Success:** source là writer duy nhất, dữ liệu không bị bỏ qua và RPO đạt mục tiêu.

### 9.3. T2: traffic mới đã ghi vào RDS/OSS đích

**Tình huống:** user requests đã hoàn tất ở Alibaba Cloud, rồi p99 latency hoặc payment error vượt ngưỡng.

1. Kích hoạt incident/rollback gate; **freeze writers ở đích trước**.
2. Dừng queue consumers/cron phát sinh nghiệp vụ mới, chờ in-flight transactions hoàn tất có kiểm soát.
3. DBA xác minh reverse CDC lag, conflict và điểm commit; Data owner đối soát DB, OSS, queue và các side effects bên thứ ba.
4. Nếu reverse an toàn: chờ lag ổn định, xác nhận rows/keysets/tổng tiền và các sự kiện chưa xử lý; chỉ sau đó chuyển old service về write mode.
5. Chuyển traffic về source, giữ target ở maintenance/read-only để những client còn cache IP mới **không ghi lại RDS đích**.
6. Đo synthetic, 5xx, p95/p99, database write rates, event consumer lag và payment reconciliation.
7. Nếu reverse không hoàn tất trong RTO: IC cân nhắc **roll-forward** bằng giảm tải/sửa issue tại đích hoặc **degraded mode**; không âm thầm bỏ dữ liệu.

**Success:** user-visible service phục hồi, không chênh đơn hàng, không double charge, logs và monitoring phản ánh đúng writer.

### 9.4. T3: đã nghiệm thu di chuyển nhưng chưa decommission source

Nếu phát hiện vấn đề muộn trong observation window, **không hứa rollback nhanh như T1**. Kiểm tra reverse CDC còn chạy không, source schema có theo kịp không, đã rotate credentials hay chuyển callback chưa, backup points và RPO. Sau một thời gian, ưu tiên **fix forward** có kiểm soát nếu rollback mất dữ liệu hoặc tốn hơn việc sửa tại đích.

### 9.5. T4: source đã decommission

Lúc này hạ tầng cũ không còn là đường rollback hoạt động. Khi đích lỗi, sử dụng **Disaster Recovery/backup restore/runbook của Alibaba Cloud**, không gọi “rollback migration về source” nếu source đã xóa hoặc không thể khôi phục. Muốn quay về vị trí cũ cần dự án migrate ngược/rebuild với RTO mới và risk assessment.

### 9.6. Bảng quyết định rollback hay roll-forward

| Điều kiện | Rollback hợp lý khi | Roll-forward hợp lý khi |
|---|---|---|
| Lỗi chỉ ở cấu hình/app | Version cũ tương thích dữ liệu và backout nhanh. | Có fix nhỏ đã thử; dữ liệu vẫn đúng. |
| DTS reverse khỏe | Lag 0/within approved RPO, test reconciliation đạt. | Việc đổi traffic phức tạp hoặc mục tiêu vẫn có thể khắc phục tại đích. |
| Đích có giao dịch tài chính | Đã đối soát ID/side effects, không mất dữ liệu. | Không có đường hoàn nguyên an toàn mà sửa lỗi tại đích ít rủi ro hơn. |
| Nguồn cũ không còn cập nhật security | Vẫn isolated và đủ điều kiện phục vụ ngắn hạn theo approval. | Nguồn cũ quá rủi ro hoặc không đáp ứng compliance. |
| Sắp hết RTO | Rollback đã diễn tập và có đủ bằng chứng để hoàn tất. | Roll-forward/degraded mode có đường phục hồi nhanh hơn, ít mất dữ liệu hơn. |
| Nguồn đã decommission | Không phải lựa chọn. | Restore DR/roll-forward với hệ thống đích hoặc dự phòng. |

Không phải mọi incident đều có câu trả lời duy nhất. Hãy báo **RPO thực tế, mất dữ liệu dự kiến, thời gian phục hồi và rủi ro bảo mật** cho người có quyền quyết định.

## 10. Ngừng hạ tầng cũ: từ quan sát đến giải phóng có kiểm soát

**Decommission không phải một lệnh `delete`.** Một máy chủ cũ có thể đồng thời là DNS target dự phòng, license server, nơi lưu log audit, đích backup, client DB của đối tác và kênh điều khiển migration. Xóa máy khi chưa kiểm kê các vai trò đó có thể gây sự cố muộn hơn nhiều ngày.

### 10.1. Bốn giai đoạn decommission

~~~mermaid
flowchart TD
  A[Cutover accepted] --> B[1. Observation / probation]
  B --> C{SLO và data reconciliation đạt?}
  C -->|Không| B
  C -->|Có| D[2. Quarantine: chặn writes và inbound cũ]
  D --> E{Không còn dependency và restore/DR OK?}
  E -->|Không| F[Giữ cô lập, sửa dependency]
  F --> E
  E -->|Có| G[3. Archive / revoke / contract cleanup]
  G --> H{Owner + Security + Data approval?}
  H -->|Không| G
  H -->|Có| I[4. Release / dispose / verify]
  I --> J[Kiểm tra billing, audit và inventory]
~~~

**Phase 1 — Observation window:**
- Hệ thống mới là writer và nơi phục vụ chính; source app **không** nhận writes.
- Theo dõi cả old/new traffic, logs, queue callbacks, cron, DTS reverse task, dữ liệu, độ trễ và chi phí.
- Bảo tồn OS image, DB backup/recovery points, source credentials cần cho restore an toàn và network path theo runbook.
- Mỗi ngày rà vấn đề phát sinh muộn: báo cáo tháng, batch payroll, email invoices, dashboard, đối tác chỉ gọi một lần/tuần.
- Mốc kết thúc dựa trên **critical business cycles** và độ tin cậy đã đo, không dựa duy nhất “chạy được một ngày”.

**Phase 2 — Quarantine / isolation:**
- Vô hiệu hóa **ứng dụng cũ ở lớp write**, chặn traffic bên ngoài không còn hợp lệ và rà rule DNS/ALB/VPN.
- Giữ đường quản trị và backup/restore tối thiểu, cách ly theo network và RAM. Không chặn tất cả network rồi làm mất khả năng đọc/kiểm tra dữ liệu đã lưu.
- Theo dõi access attempts vào endpoints cũ để tìm client bị bỏ sót; log IP/user-agent hoặc business identifier theo quy định dữ liệu.
- Tắt scheduled tasks và queue consumers cũ, chứng minh không còn callback/write; kiểm tra các job chỉ chạy cuối tuần/cuối tháng.
- Cấu hình cảnh báo nếu có cố gắng ghi vào DB nguồn từ identity không phải kênh migration được duyệt.

**Phase 3 — Archive và revoke:**
- Chốt retention, snapshot/backup hợp lệ và **thử restore** trong môi trường cách ly. Lưu manifest, checksum và ownership.
- Xuất tài liệu cấu hình cần cho audit: IaC revisions, topology, firewall/DNS mappings, asset IDs, licenses, runbooks, incident timeline, DTS migration evidence.
- Thu hồi API keys, IAM/RAM roles tạm, VPN credentials, SSH keys, backup job accounts và webhook/callback routes **sau khi** đường khôi phục mới đã được kiểm chứng.
- Chuyển hoặc đóng hợp đồng/support/licensing/telecom sau khi kiểm tra phụ thuộc. Không ngừng subscription hoặc thay KMS key nếu dữ liệu archive vẫn cần giải mã.
- Xác định yêu cầu xóa dữ liệu vật lý/log theo hợp đồng và quy định; có phương án chứng nhận hủy dữ liệu khi cần.

**Phase 4 — Release và verify:**
- Owner ký duyệt danh sách resource có thể giải phóng; tạo change có thời gian, phương án dừng và owner chịu trách nhiệm.
- Xóa theo thứ tự phụ thuộc, **không** batch delete với wildcard. Chỉ xóa tài nguyên có ID đã xác minh và không còn retention/backup lock.
- Với VM hoặc storage cũ, thực hiện wipe/secure disposal theo chuẩn và khả năng nền tảng/hợp đồng; với cloud service, dùng API lifecycle chính thức và bằng chứng giải phóng.
- Xóa DNS records, firewall/SG/VPN/peering, certificates, secrets, IAM grants và monitoring rules **sau khi** chứng minh không còn route hợp lệ.
- Kiểm tra billing, tài nguyên còn sót và dashboard inventory sau khi hoàn thành; ghi bằng chứng xóa/thu hồi và close change.

### 10.2. Ma trận điều kiện cho từng loại tài sản

| Tài sản cũ | Trước khi ngừng | Trước khi xóa vĩnh viễn |
|---|---|---|
| VM/physical server | Không còn request/session/cron; image hoặc backup được thử; service owner xác nhận. | Disk/state không còn nguồn duy nhất, license/hardware được thu hồi đúng quy trình. |
| Database nguồn | App cũ read-only, reverse CDC đã hoàn tất/được kết thúc có chủ đích, checksum/trạng thái nghiệp vụ được đối soát. | RDS/target backup+PITR đã diễn tập, audit retention đạt, legal hold kiểm tra, data owner ký. |
| File server/object source | Không còn upload/download cần thiết, manifest và delta copy được kiểm tra, signed URL/callback cũ đã hết hạn. | Archive đủ metadata/checksums, retention và yêu cầu xóa đã duyệt. |
| Old DNS/LB | Endpoint mới healthy; domain, certificate, clients/ISPs và IP allowlists đã được đổi. | Không còn truy vấn/traffic chính đáng theo cửa sổ đã đặt, emergency path đã thay thế. |
| Queue/broker | Producers/consumers đã chuyển, backlog/DLQ được xử lý, offsets/event IDs được lưu. | Không còn message cần replay hoặc điều tra, audit đã lưu. |
| VPN/Express Connect/CEN route | Không còn dependency mạng hoặc backup/replication còn chạy. | Target network path dự phòng, logging và security controls không phụ thuộc đường cũ. |
| IAM/Secrets | Không còn workload dùng credential cũ; đường break-glass mới hoạt động. | Credential/role được revoke, audit và key custody còn đủ cho archive. |
| Monitoring/log agents | Quan sát đích đầy đủ, log source cần thiết đã tập trung theo retention. | Incident evidence và compliance log không bị xóa trái phép. |
| Billing/contract/asset | Chi phí mới đã xác minh và owner nhận bàn giao. | Hợp đồng hết nghĩa vụ, không còn billed resource hoặc reserved commitment cần xử lý. |

### 10.3. Kiểm thử dependency còn sót bằng bằng chứng

Một service còn sống không nhất thiết có người dùng. Ngược lại, không có request 24 giờ **không chứng minh** nó có thể xóa — nó có thể chỉ chạy vào ngày cuối tháng.

Kết hợp:

- **Network flows/DNS logs:** client còn truy cập IP/domain/port nguồn không, từ VPC/on-prem/đối tác nào; kiểm tra mức bao phủ của nguồn log.
- **Application access logs và traces:** endpoint có traffic, batch/cron có job được bắt đầu; không log secret/PII thô.
- **Database users/sessions:** principal nào còn kết nối nguồn, có writes không, DTS role còn hoạt động không.
- **Queue metrics:** producer/consumer groups, oldest message age, DLQ counts, lag và job scheduling.
- **Certificate, callback và integrations:** webhook đối tác, SSO redirect, firewall allowlist, ERP, payment callback, email gateway.
- **CMDB/IaC và billing:** đối chiếu resource ID, tags và owner; phát hiện machines/disks/snapshots/network endpoints còn bị tính phí.
- **Backup and restore:** restore drill thành công, encryption keys và IAM paths đủ sử dụng khi nguồn biến mất.

**Quy tắc:** yêu cầu **hai hoặc nhiều nguồn xác minh độc lập** khi một tài sản quan trọng sắp bị xóa. Nếu dữ liệu giám sát bị thiếu, **hoãn decommission**, không coi “không thấy log” là “không có dependency”.

## 11. Decommission và quản lý state trong IaC

Trong hệ thống dùng Terraform/ROS/Ansible hoặc IaC nội bộ, dữ liệu source/target có thể được quản lý ở hai repository hoặc state. Rủi ro là pipeline còn chạy sau cutover sẽ **tạo lại hạ tầng cũ** hoặc hủy nhầm tài nguyên mới.

### 11.1. Nguyên tắc change và state

1. **Inventory state:** xác định mỗi tài nguyên nguồn/đích thuộc Terraform workspace/state, ROS stack, CK infrastructure hay quản trị thủ công nào.
2. **Tắt automation cũ theo source of truth:** disable legacy CI job, deployment schedules, autoscaling, health controllers và replication jobs khi đã đạt điều kiện, không xóa resource trước khi tắt controller.
3. **Plan trước destroy:** xuất plan/changelog từ IaC và đối chiếu danh sách resource IDs với CMDB và approval. Với database/storage, xem delete protection và retention policy.
4. **Khóa phiên apply:** tránh hai pipelines thay state hoặc một người sửa console trong lúc destroy. Với shared account, phân quyền theo environment/resource phù hợp.
5. **Không dùng `terraform state rm` như một thao tác xóa cloud:** lệnh đó chỉ có thể bỏ mapping khỏi state; nếu không có kế hoạch, resource sẽ bị **orphaned**, vẫn phát sinh phí và mất owner.
6. **Không dùng `terraform destroy` không lọc hoặc ROS stack delete** khi chưa xem thay đổi và deletion policies; có thể xóa cả network/shared services còn dùng bởi target.
7. **Đóng hạ tầng nguồn bằng change ticket có danh sách cho phép**, xem trước loại tài nguyên nào sẽ bị xóa và các phụ thuộc.
8. Sau khi dọn, chạy inventory/billing verification và đưa new platform vào governance/backup/security baseline.

### 11.2. Ví dụ inventory YAML

~~~yaml
# Manifest quản trị mẫu, KHÔNG phải lệnh xóa tự động.
decommission_manifest:
  migration_id: "MIG-2026-SHOP-01"
  stage: "quarantine"
  owner: "platform-sre"
  change_id: "CHG-LAB-2026-1201"
  source_resources:
    - logical_name: "legacy-app-server-01"
      type: "on-prem-vm"
      resource_ref: "<approved-resource-id>"
      last_valid_request_at: "<utc-timestamp>"
      source_writes_disabled: true
      backup_restore_test_passed: true
      dependency_review: "pending"
      disposal_approved: false
    - logical_name: "legacy-mysql"
      type: "database"
      source_writes_disabled: true
      reverse_cdc_required_until: "<approved-utc-date>"
      checksum_reconciliation: "pending"
      legal_retention_review: "pending"
      disposal_approved: false
  required_approvers:
    - "data-owner"
    - "security"
    - "platform"
    - "business-owner"
  postconditions:
    - "no-authorized-legacy-traffic"
    - "target-restore-test-passed"
    - "no-unexpected-billing"
    - "audit-records-retained"
~~~

Manifest cố tình có `pending` và `disposal_approved: false` để nhấn mạnh **không được chạy xóa** trước sign-off. Không dùng một cờ Boolean trong file do bất kỳ CI runner nào sửa được làm căn cứ duy nhất để xóa dữ liệu.

## 12. Security, quyền và dữ liệu sau migration

### 12.1. Thu hồi quyền mà không phá đường restore

- **RAM:** thay credential migration có quyền rộng bằng application RAM roles có quyền tối thiểu; tách quyền đọc DTS/SMC logs khỏi quyền thay đổi task/xóa recovery points.
- **KMS:** kiểm tra key/ciphertext ở nguồn và đích; đừng disable key cũ nếu archive/backup hoặc old database encrypted backups còn phụ thuộc key đó.
- **VPC/network:** đóng VPN/Express Connect/peering/NAT routes và SG rules chỉ khi không còn cross-environment replication, backup, monitoring hoặc DR.
- **DTS account:** theo tài liệu, migration DB account có quyền đọc/ghi; sau khi reverse window kết thúc, revoke quyền hoặc xóa identity theo khả năng dịch vụ, tránh giữ credential đặc quyền lâu dài.
- **SMC agents:** thu hồi quyền và xóa agent/credentials cũ sau khi không còn cần job/recovery; tránh để source server phơi ra Internet.
- **Secrets/certificates:** rotate credential đã chuyển từ môi trường cũ, cập nhật webhook signatures và certificate references; không copy private keys vô kiểm soát.
- **Audit:** lưu lại ActionTrail, change ticket, role/policy diffs và log phục vụ incident response theo retention tách biệt và quyền read-only khi cần.

### 12.2. Compliance và dữ liệu người dùng

Decommission liên quan xử lý dữ liệu; phải phân loại:

- **Dữ liệu phải giữ** vì nghĩa vụ tài chính, hợp đồng, điều tra, bảo hành hoặc legal hold.
- **Dữ liệu cần xóa** theo thời hạn lưu trữ hoặc yêu cầu hợp lệ của chủ thể dữ liệu.
- **Dữ liệu backup/immutable** có lifecycle riêng và có thể không xóa được ngay trước retention; phải thông báo ràng buộc khi chọn policy, không tự hứa xóa vĩnh viễn lập tức.
- **Dữ liệu bản sao** ở SLS, OSS, RDS backup, file export, SIEM và bên thứ ba — không chỉ nguồn chính.
- **Bằng chứng hủy dữ liệu:** tài sản nào, người phê duyệt, công cụ/phương pháp, timestamp, kết quả và nghĩa vụ hợp đồng.

Không tự xác định yêu cầu pháp lý cụ thể cho mọi địa phương. Đội pháp chế/data governance phải xác định quy định áp dụng và ký duyệt retention/disposal.

### 12.3. Giữ khả năng điều tra khi có incident muộn

Nếu sau 30 ngày phát hiện một tài khoản đã bị lạm dụng trước migration, doanh nghiệp vẫn cần timeline từ old system. Đừng xóa tất cả security logs chỉ vì migration đã đóng. Phải lưu source logs/snapshots và quyền đọc theo chính sách, có thể cô lập ở tài khoản backup/audit riêng. Đồng thời ngăn việc tái sử dụng secrets cũ từ image khi restore để phân tích.

## 13. Tài chính: đóng nguồn, không tạo chi phí kép

Trong thời gian migration, có thể cùng trả phí hạ tầng cũ và Alibaba Cloud. Sau khi nghiệm thu, một số tài nguyên cũ vẫn tồn tại nhưng không còn giá trị.

### 13.1. Mẫu tính cost of overlap

Giả sử một tháng (30 ngày) doanh nghiệp trả:

- Hạ tầng cũ: **3.000 USD/tháng**, bao gồm VM, mạng, DB, storage và hợp đồng vận hành.
- Alibaba Cloud đích: **2.400 USD/tháng** theo cấu hình đã duyệt.
- Chi phí phát sinh của DTS, SMC intermediate resources, đường mạng, replication, backups, dual monitoring: **300 USD/tháng** trong thời gian overlap.

Tổng chi phí overlap:

\[
C_{\mathrm{overlap}} = 3.000 + 2.400 + 300 = 5.700\ \mathrm{USD/tháng}
\]

Đây là **ví dụ giả lập**, không phải báo giá hoặc đơn giá Alibaba Cloud. Nếu cần giữ source thêm 14 ngày thay vì 30 ngày, **phần chi phí cũ theo thời gian** có thể tính tỷ lệ nếu hợp đồng cho phép; nhiều license, subscription và dedicated connectivity là **cam kết theo kỳ**, không giảm tuyến tính.

Giá trị decommission không chỉ là hóa đơn giảm; còn có giảm attack surface, giảm việc phải vá hệ thống cũ và giảm nguy cơ route nhầm. Tuy nhiên, không rút ngắn observation window chỉ vì muốn giảm chi phí nếu RPO/rollback chưa được bảo vệ.

### 13.2. Checklist cost inventory

| Thành phần | Kiểm tra sau migration |
|---|---|
| ECS/VM/host cũ | Số host thật sự shutdown/released, hợp đồng và license. |
| Cloud disks/snapshots/images | Ownership, retention, backup lock, storage classes và phí còn lại. |
| DTS/SMC | Task còn chạy, auto-renewal, intermediate resources sau job lỗi. |
| VPN/Express Connect/CEN | Đường mạng nào còn phục vụ backup/DR, hợp đồng và egress. |
| ALB/EIP/NAT/DNS | Endpoint không còn dùng, EIP reservation/billing, public DNS. |
| RDS và backup | Bản chính ở source có còn tính compute/storage, backup retention, PITR. |
| OSS/archives | Lifecycle, storage class, object versions, retrieval, replication và egress. |
| SLS/ARMS/CloudMonitor | Collection từ nguồn cũ, retention và cảnh báo đã stale. |
| External vendors | Payment webhook endpoints, observability SaaS, licenses, certificate renewals. |

Đối với Alibaba Cloud, dùng **Expenses and Costs**, resource tags, bills/usage details và nếu có Quota Center để rà tài nguyên thực tế. Khi source là data center/on-prem, cần cùng bộ phận tài chính đối chiếu **hợp đồng, điện, rack, thiết bị, bandwidth và termination notice**, không chỉ nhìn hóa đơn cloud.

## 14. Giao tiếp khi cutover, rollback và decommission

### 14.1. Mẫu status update trong cutover

~~~text
Migration: MIG-LAB-01 / order-service
Time (UTC): 2026-12-05 01:20
Phase: PROBATION (Alibaba Cloud active writer)
Traffic: 100% via new ALB, old ingress in maintenance/read-only
Data: DTS forward paused; reverse task Running; current lag 0–2 seconds
Health: checkout success 99.8%, p95 380 ms, 5xx 0.2%
Risks: Một đối tác còn callback vào URL cũ; đang điều tra
Next gate: Kiểm tra dữ liệu và đối tác lúc 01:40 UTC
Rollback condition: failed business journey / data divergence beyond RPO
IC / DBA: platform-oncall / db-oncall
~~~

Tất cả số liệu là giả lập. Khi có thông tin chưa biết, **ghi “chưa xác minh”** thay vì khẳng định lag=0 hoặc không có dữ liệu mất. Không đưa AccessKey Secret, địa chỉ khách hàng hoặc số thẻ vào update.

### 14.2. Truyền đạt đúng người và đúng thời điểm

- **Trước cutover:** thông báo maintenance, thời gian, tác động dự kiến, người trực và kênh hỗ trợ.
- **GO/NO-GO:** IC ghi quyết định và người chịu trách nhiệm, bằng chứng điều kiện data, backup, monitoring.
- **Trong cutover:** status theo nhịp cam kết, mô tả điều đã quan sát, những việc đã làm và cột mốc kiểm tra tiếp theo.
- **Rollback:** nêu rõ loại rollback (route/app/data), RPO dự kiến, khả năng phát sinh missing/duplicate transactions và phương án đối soát.
- **Sau nghiệm thu:** thông báo thời gian observation window và trạng thái source vẫn giữ read-only.
- **Trước decommission:** chủ tài sản, security, data/legal và finance xác nhận; nêu rõ hạ tầng sẽ không còn khả năng phục vụ rollback.
- **Sau decommission:** bàn giao kiến trúc mới, runbooks DR, records archive và tài sản đã giải phóng, lịch review sau một kỳ billing.

## 15. Bài thực hành: diễn tập cutover, rollback và decommission

**Bối cảnh lab:** một ứng dụng Spring Boot đặt hàng `shop-lab` hiện chạy trên VM/host MySQL nguồn giả lập. Đích ở Alibaba Cloud gồm ECS/ACK, RDS for MySQL, OSS và ALB. DTS đồng bộ incremental trong lab. Người học phải chứng minh rằng khi chuyển traffic rồi rollback, không làm mất dữ liệu hoặc tạo giao dịch trùng; sau đó mô phỏng dọn nguồn cũ.

**Phạm vi an toàn:** dùng **dữ liệu giả lập**, Alibaba Cloud lab account/region và budget cap được phê duyệt. Không chuyển DNS/route thật của production, không chạy destructive SQL, không xóa server/DB chứa dữ liệu có chủ sở hữu khác và không thử tác động vào payment provider thật.

### 15.1. Chuẩn bị dữ liệu và tiêu chí SLO

Tạo dữ liệu test có tính đối soát:

| Tập dữ liệu | Trước cutover | Sau cutover tạo thêm | Hậu điều kiện khi rollback |
|---|---:|---:|---|
| `orders` | 10.000 records | 200 records | Nguồn phục hồi có đủ 10.200 records đúng ID/giá trị hoặc có giải thích sai lệch được phê duyệt. |
| `order_items` | 24.000 records | 440 records | Không orphan foreign keys; số lượng và totals đúng. |
| `payment_events` | 0 giao dịch thực | 200 events giả | Mỗi `event_id` được xử lý đúng một lần về business effect. |
| `invoices` ở OSS | 500 objects | 20 objects | File nguồn sau rollback chứa 20 file mới hoặc app có đường đọc hợp lệ được phê duyệt; checksum đúng. |
| `queue` | 100 events chờ | 50 events mới | Không mất, không phát lại side effect; offsets/IDs được đối soát. |

Bảng này là dữ liệu bài tập minh họa, **không yêu cầu thật sự tạo tiền hoặc thanh toán**. Học viên phải lưu ID stable và hash theo tập, không chỉ dựa vào `COUNT(*)`.

### 15.2. Timeline diễn tập

| Mốc giả lập | Hoạt động | Gate |
|---|---|---|
| **T−7 ngày** | Inventory source/target, network, database, object manifests, traffic và owners. | Có dependency map và risk register. |
| **T−3 ngày** | Diễn tập restore, SMC image, DTS initial sync và reverse plan trong lab. | Restore và rehearsal PASS. |
| **T−1 ngày** | Freeze schema/deploy, xác nhận backup và tài liệu go/no-go. | GO được business/data/security/IC duyệt. |
| **T−30 phút** | Chạy synthetic target, kiểm tra ALB/ACK/RDS, chuẩn bị maintenance. | Dashboard/alerts hoạt động. |
| **T0** | Chặn toàn bộ writes nguồn, drain queue và transaction. | Source không còn active business writer. |
| **T+5 phút** | Đợi DTS forward về 0 ổn định, snapshot/manifest đối soát; pause theo runbook. | Data DBA xác nhận. |
| **T+10 phút** | Tạo/start reverse incremental task khi ứng dụng còn dừng; xác minh quyền, network, status. | Reverse path khả dụng. |
| **T+15 phút** | Chuyển route/connection, mở đích là single writer. | Synthetic/new orders thành công. |
| **T+25 phút** | Fault injection vào app đích, tăng HTTP 5xx giả lập. | IC quyết định rollback hay roll-forward. |
| **T+30 phút** | Đóng writes đích; wait reverse CDC; đối soát, chuyển lại traffic nguồn. | Không mất 200 orders hay 20 invoices. |
| **T+40 phút** | Xác minh rollback và điều chỉnh runbook. | Source user journey và payment dedup PASS. |
| **T+N ngày** | Mô phỏng observation & source quarantine. | Không còn dependency hợp lệ và recovery tests PASS. |
| **T+M ngày** | Review decommission manifest; chỉ giả lập destructive actions. | Sign-offs và cost verification đạt. |

Các mốc thời gian là để **tổ chức diễn tập**, không cam kết DTS/SMC có thể chạy trong vài phút với dữ liệu thật. Với data lớn, đo băng thông, CDC throughput và migration lag thực tế rồi điều chỉnh maintenance window.

### 15.3. Kiểm tra kết nối và dữ liệu không phá hủy

Ví dụ minh họa cho môi trường lab đã có CLI và quyền đọc phù hợp:

~~~bash
# Xác minh DNS có thể trả về endpoint khác nhau tại các resolver.
# Thay tên miền bằng domain lab đã được owner cấp.
nslookup app.example.test

# Kiểm tra endpoint qua HTTP, không gửi transaction thật.
curl --head --max-time 10 https://app.example.test/health

# Đối chiếu response code/latency từng môi trường theo URL nội bộ an toàn.
# Không log Authorization header hay bearer token từ khách hàng.
curl --silent --show-error --output /dev/null \
  --write-out 'status=%{http_code} total=%{time_total}\n' \
  --max-time 10 https://app.example.test/ready
~~~

Không dùng `curl -k` để bỏ kiểm tra TLS nhằm báo môi trường “healthy”; không chạy script chủ động đổi DNS hoặc xóa resource mà không có approval. Với DNS GTM, kiểm tra cả resolver khác nhau và actual ingress logs; `nslookup` một lần không chứng minh toàn bộ client đã chuyển hướng.

### 15.4. Ba sự cố phải diễn tập

**Case A — Chưa có writes đích:** DTS lag còn lớn và ALB vẫn 503 trước T+15. Học viên phải ra quyết định NO-GO, giữ nguồn là writer, không tạo reverse task thiếu điều kiện và giải thích vì sao chưa cần replay dữ liệu mới.

**Case B — Có writes đích:** sau cutover tạo 200 đơn hàng và 20 file, 5xx tăng mạnh. Học viên đóng writes đích, kiểm tra reverse CDC catch-up, copy delta OSS, đánh dấu message đã xử lý, rồi chuyển về old service. Bài đạt khi số lượng/IDs/tổng tiền/checksum đúng và không xử lý side effect hai lần.

**Case C — Muộn sau observation:** reverse CDC bị dừng quá sớm, nguồn thiếu schema mới; một job cuối tháng vẫn dùng old endpoint. Học viên phải nhận ra **rollback không an toàn**, xác định work-around/roll-forward, cập nhật dependency map và **không ký duyệt decommission**.

### 15.5. Mẫu báo cáo thực hành

~~~yaml
# Evidence record giả lập, không phải Cloud Migration API config.
migration_drill_result:
  migration_id: "MIG-LAB-SHOP-01"
  environment: "isolated-lab"
  data_sets: ["orders", "order_items", "invoices", "payment_events"]
  initial_source_records: 10000
  target_records_created_after_cutover: 200
  reverse_sync:
    configured: true
    final_lag_seconds: 0
    conflicts_found: 0
  data_checks:
    key_set_match: true
    financial_totals_match: true
    object_checksums_match: true
    duplicate_side_effects: 0
  recovery:
    last_recoverable_point: "<verified-utc-timestamp>"
    measured_rto_minutes: "<measured>"
    realized_rpo_minutes: "<measured>"
    old_system_is_single_writer: true
  decommission:
    source_in_quarantine: true
    backup_restore_test_passed: true
    dependencies_closed: false
    delete_approved: false
  sign_off:
    migration_lead: "<reviewer>"
    data_owner: "<reviewer>"
    security: "<reviewer>"
    business_owner: "<reviewer>"
~~~

Các giá trị `true/0` chỉ minh họa trạng thái kỳ vọng. Bài làm phải cung cấp **bằng chứng thực tế** tương ứng; nếu reverse CDC failed hoặc có data mismatch thì đặt status `FAILED` và không cho nguồn mở writes.

### 15.6. Tiêu chí chấm

- **Single writer rõ ràng:** không có thời điểm nào cả old/new business apps cùng ghi vào hai DB độc lập.
- **Data correct:** đủ 200 đơn hàng mới, không trùng payment event và file OSS delta đúng checksum sau rollback.
- **Go/no-go chính xác:** không chuyển traffic khi chưa có backup, monitoring hoặc reverse/rollback path.
- **DTS/SMC đúng tính năng:** phân biệt file/OS image migration với database CDC và reverse data flow.
- **Định tuyến an toàn:** xử lý DNS cache, long-lived connections, old endpoint và active sessions.
- **Tính linh hoạt:** khi rollback không thể giữ RPO/RTO, biết chuyển sang roll-forward/degraded mode và escalation.
- **Decommission gate:** không giải phóng resource khi còn job, log, API callback, license, backup hoặc legal hold.
- **Kiểm chứng vận hành:** có actual timestamps, request IDs, runbooks, alert history, cost estimate và sign-offs.

## 16. Những sai lầm phổ biến

**“Đổi DNS về IP cũ là rollback hoàn tất.”** Không đúng khi RDS đích có records mới, OSS có files mới hoặc payment đã capture. Rollback traffic khác rollback trạng thái.

**“DTS đang chạy thì cứ cho ứng dụng ghi cả hai database.”** Ghi đồng thời có thể tạo conflict/overwrite theo semantics của migration/sync. Cần một primary writer và chế độ reverse được hỗ trợ, cùng đối soát.

**“DTS delay = 0 một lần nghĩa là hoàn tất.”** Delay có thể dao động, một bảng có thể bị bỏ sót hoặc data conflict. Phải dừng writes, chờ trạng thái ổn định, xem errors và đối soát dữ liệu trọng yếu.

**“Pause và Stop DTS giống nhau.”** Với một số migration workflow, Stop kết thúc task và không resume, trong khi Pause được dùng trong cutover. Làm sai có thể phá đường rollback đã định.

**“SMC đã copy xong VM nên database tự rollback được.”** SMC không cung cấp đồng bộ ngược các giao dịch phát sinh tại RDS/OSS đích về nguồn. Chọn công cụ theo dữ liệu.

**“TTL nhỏ bảo đảm mọi client chuyển sau đúng TTL.”** DNS cache, kết nối đang mở và ISP behavior khiến traffic chuyển dần; GTM không giải quyết data consistency.

**“Blue/green cho 10% POST là an toàn.”** Nếu hai nhóm ghi vào hai primary DB riêng mà không có một nguồn ghi có thẩm quyền, có thể phát sinh split-brain.

**“Có backup là restore lúc nào cũng được.”** Backup có thể sai mốc, thiếu khóa KMS, không có quyền hoặc ứng dụng cũ không tương thích schema mới; phải diễn tập đúng dữ liệu và tài khoản.

**“Source không có traffic trong 24 giờ thì có thể xóa.”** Batch cuối tháng, partner callbacks, license server và đường DR có thể chưa được dùng tới; chọn observation window theo business cycles.

**“Decommission là tiết kiệm ngay.”** Network contracts, subscriptions, snapshots, backups, monitoring và data transfer có thể tiếp tục phát sinh phí; cần đối chiếu bill và hợp đồng thực tế.

**“Xóa state Terraform là xóa server.”** State removal chỉ ảnh hưởng mapping; cloud/on-prem resource có thể vẫn chạy mà không có owner. Quản lý destroy và inventory riêng.

**“Đã nghiệm thu migration thì xóa log cũ.”** Có thể làm mất bằng chứng điều tra, kiểm toán và yêu cầu lưu trữ; phải có retention và legal review.

## 17. Checklist trước khi kết thúc dự án migration

### Trước GO

- [ ] Có inventory source/target gồm account, region, network, ECS/ACK, DB, OSS, queue, DNS, webhook, cron và dependencies.
- [ ] Có RPO/RTO, maintenance window, trách nhiệm, kênh escalation và change ticket được phê duyệt.
- [ ] Có backup/restore test, rollback rehearsal và kết quả source/target data validation.
- [ ] DTS/SMC tasks và phiên bản engine có hỗ trợ đúng luồng migration/restore; kiểm tra trạng thái, lag, mapping, quota và errors.
- [ ] Có phương án **dừng writes của tất cả producers**, không chỉ frontend.
- [ ] Có nguồn ghi chính được xác định rõ ở mỗi phase, có ranh giới chống split-brain.
- [ ] Có reverse CDC hoặc phương án data replay/reconcile **đã kiểm thử** cho writes sau cutover.
- [ ] Đã kiểm tra ALB/DNS/GTM, health checks, TLS, callbacks, sessions, IP allowlists và network paths.
- [ ] Có CloudMonitor/ARMS/SLS, synthetic probes, error/latency SLO, reconciliation metric và no-data alerts.
- [ ] Có approval GO/NO-GO, stop conditions, rollback deadline và notification plan.

### Trong cutover/rollback

- [ ] Writes nguồn được freeze và transaction in-flight được drain; xác minh các background writers cũng dừng.
- [ ] DTS lag ổn định đủ thấp, đã đối soát dữ liệu và xử lý errors trước khi pause theo quy trình.
- [ ] Reverse path được xác minh trước khi đích nhận writes khi rollback phải là một yêu cầu.
- [ ] Target application có readiness và synthetic tests PASS, không phát sinh duplicate side effects.
- [ ] Tất cả request route, queue consumers, callbacks và sessions có owner tại một thời điểm.
- [ ] Khi rollback, **dừng writes đích trước**, reverse/reconcile về nguồn trước khi mở writes cũ.
- [ ] Rollback decision có RPO/RTO thực tế, phương án đền bù nghiệp vụ nếu cần và sign-off data owner.
- [ ] Incidents được ghi timeline UTC và có bằng chứng trước/sau bằng request ID/trace ID đã làm sạch.

### Trước decommission

- [ ] Observation window đã bao phủ các chu kỳ kinh doanh quan trọng và không có lỗi cần rollback.
- [ ] Source đã bị cách ly nhưng còn truy cập quản trị/backup cần thiết theo chính sách.
- [ ] Không còn writes, session, job, webhook, DNS, queue, client hoặc dependency hợp lệ dùng source.
- [ ] Dữ liệu được đối soát, các file OSS delta/checksum và sự kiện async đã được xử lý.
- [ ] Target có backup, restore drill, DR plan, security monitoring, incident runbook độc lập source.
- [ ] Không còn DTS reverse/SMC job cần source; tất cả tasks được đóng có chủ đích, không làm mất evidence.
- [ ] Retention, legal hold, archive encryption/KMS keys và quyền truy xuất audit đã được phê duyệt.
- [ ] Có IaC plan/resource ID allowlist, approval của owner/security/data/finance và quy trình hủy dữ liệu.
- [ ] Sau release kiểm tra billing/contracts, IAM, VPN/DNS/SG, resource inventory và tài nguyên còn sót.
- [ ] Đã công bố rằng **rollback về hạ tầng cũ không còn là phương án phục hồi**; chuyển vận hành sang DR của Alibaba Cloud.

## 18. Tài liệu tham khảo

Các liên kết dưới đây là tài liệu Alibaba Cloud hoặc tài liệu kỹ thuật trực tiếp hữu ích cho phương án cutover, rollback và ngừng source. Trước khi thực hiện trên production, kiểm tra lại ngày cập nhật, region, engine/version, hành vi DTS/SMC và quyền áp dụng.

1. [Alibaba Cloud DTS — Switch workloads](https://www.alibabacloud.com/help/en/dts/use-cases/switch-workloads-to-the-destination-database) (cập nhật 12/10/2026): stop source writes, pause original migration, tạo reverse incremental migration và rollback theo ngữ cảnh.
2. [Alibaba Cloud DTS — Workload switchover procedure](https://www.alibabacloud.com/help/en/dts/user-guide/switch-workloads-to-the-destination-database-1) (cập nhật 20/06/2026): cutover và reverse migration, kiểm tra session và trạng thái incremental.
3. [Alibaba Cloud DTS — Stop a data migration task](https://www.alibabacloud.com/help/en/dts/user-guide/stop-a-data-migration-task) (cập nhật 22/09/2026): khác biệt Stop/Completed và cảnh báo không dừng giữa full migration.
4. [Alibaba Cloud DTS — Data migration guide](https://www.alibabacloud.com/help/en/dts/getting-started/manage-a-data-migration-task): schema/full/incremental migration, switchover và các loại task.
5. [Alibaba Cloud DTS — Data migration issues](https://www.alibabacloud.com/help/en/dts/support/data-migration-issues) (cập nhật 15/10/2026): đặc tính source/destination, overwrite khi destination bị ghi ngoài DTS và các giới hạn.
6. [Alibaba Cloud SMC — Server migration guide](https://www.alibabacloud.com/help/en/smc/user-guide/server-migration-guidelines) (cập nhật 28/10/2026): quy trình chuyển VM/server, yêu cầu và giới hạn.
7. [Alibaba Cloud SMC — Incremental server migration](https://www.alibabacloud.com/help/en/smc/use-cases/migrate-incremental-data-from-a-source-server) (cập nhật 20/09/2026): final incremental migration, image, xác minh và dọn tài nguyên trung gian.
8. [Alibaba Cloud SMC — Migrate servers in batches](https://www.alibabacloud.com/help/en/smc/user-guide/workgroup-migration): workgroups, stop services và finalize incremental data.
9. [Alibaba Cloud DNS — GTM health checks and access policies](https://www.alibabacloud.com/help/en/gtm/tutorial-overview): DNS-based failover, probe và routing.
10. [Alibaba Cloud DNS — FAQ for Global Traffic Manager](https://www.alibabacloud.com/help/en/dns/frequently-asked-questions-faq): khác biệt GTM với SLB và độ trễ truyền đổi DNS.
11. [Alibaba Cloud DNS — Implement failover in authoritative DNS](https://www.alibabacloud.com/help/en/dns/pubz-how-to-implement-failover-in-cloud-dns): quy tắc DNS failover và TTL.
12. [Alibaba Cloud Resource Management — Resource Directory overview](https://www.alibabacloud.com/help/en/resource-management/product-overview/what-is-resource-directory): quản trị tài khoản và quyền của hệ thống cũ/mới.
13. [Alibaba Cloud ActionTrail — Product overview](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail): audit thay đổi quản lý trong giai đoạn migration.
14. [Alibaba Cloud Cloud Backup — Product overview](https://www.alibabacloud.com/help/en/cloud-backup/product-overview/what-is-cloud-backup): backup, restore, retention và bảo vệ dữ liệu.
15. [Alibaba Cloud ALB — Overview](https://www.alibabacloud.com/help/en/slb/application-load-balancer/product-overview/what-is-alb): ALB routing, backend health và kiến trúc ứng dụng.
16. [Alibaba Cloud Expenses and Costs — Overview](https://www.alibabacloud.com/help/en/user-center/product-overview/what-is-expenses-and-costs): quản lý billing, chi phí overlap và tài sản còn sót.
