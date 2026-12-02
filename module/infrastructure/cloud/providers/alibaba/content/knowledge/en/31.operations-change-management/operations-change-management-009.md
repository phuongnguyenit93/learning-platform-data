# Bàn giao vận hành và tiêu chí sẵn sàng hỗ trợ sản xuất

## 1. Bối cảnh: triển khai thành công chưa đồng nghĩa vận hành sẵn sàng

Trong mô-đun **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng ứng dụng trên Alibaba Cloud từ tài khoản và RAM, VPC, ECS, OSS, cơ sở dữ liệu, ACK, container, serverless đến tích hợp sự kiện. Kiến trúc có thể mở rộng, an toàn, giám sát được và kiểm soát chi phí là mục tiêu xuyên suốt. Ở chương **Vận hành và quản lý thay đổi**, một hệ thống chỉ được coi là sẵn sàng cho sản xuất (*production ready*) nếu **đội tiếp nhận có thể duy trì và khôi phục dịch vụ trong giới hạn được cam kết**, kể cả khi người viết hệ thống không có mặt.

Tình huống xuyên suốt: nhóm phát triển vừa hoàn tất `orders-api` bằng Java/Spring Boot, build image lên **Alibaba Cloud Container Registry (ACR)** và triển khai ba replica trên **Container Service for Kubernetes (ACK)**. API nhận traffic qua **Application Load Balancer (ALB)**, sử dụng **ApsaraDB RDS/PolarDB**, lưu chứng từ ở **Object Storage Service (OSS)** và gửi sự kiện tới **ApsaraMQ**. Kiểm thử chức năng và `kubectl rollout status` đều báo thành công. Tuy nhiên:

- Không ai biết kênh trực khi p99 latency vượt ngưỡng lúc nửa đêm.
- Alert đến email của một developer đã chuyển nhóm; chưa có escalation.
- Có backup database hằng ngày nhưng chưa từng **thử restore**.
- Workflow deployment có thể rollback image nhưng migration schema không tương thích với bản cũ.
- Runbook chỉ viết “kiểm tra logs”, không nêu log group, dashboard, quyền truy cập hoặc cách giảm ảnh hưởng.
- Tài khoản cloud và gateway vẫn có rủi ro hết quota, vượt budget hoặc hết hạn chứng chỉ mà không có người chịu trách nhiệm.

Đó là một **lỗ hổng bàn giao vận hành**. Nó khác với lỗi code đơn thuần. Bài này cung cấp cách đánh giá **operational readiness**, xây bộ tài liệu và thực hành bàn giao, tổ chức hỗ trợ sản xuất, lập tiêu chí **Go/No-Go** và kiểm chứng bằng diễn tập.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt **readiness review**, **bàn giao vận hành**, **go-live**, **hypercare** và **steady-state support**.
2. Lập **service catalog** theo owner, vùng, tài nguyên, luồng dữ liệu, phụ thuộc, runbook và mức độ quan trọng.
3. Định nghĩa **SLI/SLO, error budget**, ngưỡng cảnh báo, lịch trực, RACI và escalation được kiểm tra.
4. Thiết kế dashboard, logs, metrics, traces, alerts và xử lý **No data** trên Alibaba Cloud.
5. Chứng minh pipeline triển khai có quyền tối thiểu, thay đổi có phê duyệt, **rollback được kiểm chứng**.
6. Đánh giá backup, restore, RPO/RTO, khu vực lỗi, disaster recovery, bảo mật, quota và chi phí.
7. Xây một **runbook có lệnh kiểm chứng an toàn**, mẫu incident/change record, checklist nghiệm thu và kế hoạch hypercare.
8. Thực hiện diễn tập production-like, phân biệt **giấy tờ đầy đủ** với **năng lực ứng cứu đã chứng minh**.

Các dịch vụ, edition, chức năng console và SLA cloud có thể thay đổi theo **region, tài khoản, phiên bản và thời điểm**; những số phút, ngưỡng và hạn bàn giao dưới đây là **mẫu học tập để hiệu chỉnh**, không phải cam kết của Alibaba Cloud hoặc của tổ chức.

## 2. Các mốc bàn giao: ai nhận trách nhiệm, vào thời điểm nào?

| Mốc | Ý nghĩa | Đầu ra bắt buộc |
| --- | --- | --- |
| **Design/operability review** | Kiểm tra kiến trúc có thể quan sát, cô lập lỗi, khôi phục, phân quyền và kiểm soát chi phí không | ADR, threat model, runbook draft, dependency map, SLO ban đầu. |
| **Pre-production readiness review** | Đánh giá bằng chứng trước khi mở traffic thật | Readiness checklist, test results, DR drill evidence, on-call test, go/no-go risks. |
| **Go-live / cutover** | Chuyển lưu lượng hoặc kích hoạt chức năng cho người dùng thật | Change ticket, người phê duyệt, cửa sổ thay đổi, baseline, rollback trigger, người trực. |
| **Hypercare** | Giai đoạn giám sát tăng cường sau release lớn, có team dev phối hợp trực tiếp | Dashboard theo dõi, nhật ký lỗi, hotfix route, quyết định kết thúc hypercare. |
| **Steady-state support** | Đội vận hành nhận điều phối sự cố/lịch trực và thay đổi thường nhật | Owner rõ ràng, runbook được diễn tập, alert đã test, backlog công việc mở có ngày hạn. |
| **Decommission** | Hệ thống ngừng phục vụ, dọn quyền/tài nguyên an toàn | Data retention, xóa secret/role, archive audit, kế hoạch dừng billing. |

**Bàn giao không đồng nghĩa “developer không còn trách nhiệm”.** Có thể có mô hình SRE/DevOps cùng sở hữu: platform giữ hạ tầng chung, service team chịu mã nghiệp vụ và on-call theo thỏa thuận. Phải làm rõ **điều gì được chuyển giao**, người nhận đã thử thao tác nào, và cách quay lại người xây dựng khi runbook chưa đủ.

### 2.1. Hai loại chấp thuận phải tách biệt

- **Chấp thuận release:** tính năng có đáp ứng yêu cầu nghiệp vụ, tests và kiểm soát thay đổi để mở traffic?
- **Chấp thuận hỗ trợ sản xuất:** ai chịu pager, có dữ liệu để phát hiện và khôi phục trong SLO, hệ thống dữ liệu có thể restore và quyền truy cập đã cấp đúng?

Một bản build có đủ test và scan image nhưng thiếu on-call hoặc kế hoạch restore **vẫn có thể bị No-Go**. Ngược lại, đội vận hành đã trực đầy đủ nhưng chức năng chưa được nghiệp vụ nghiệm thu cũng chưa đủ điều kiện phát hành.

## 3. Phạm vi hệ thống và bản đồ phụ thuộc

Điểm khởi đầu của bàn giao là xác định ranh giới dịch vụ. Với `orders-api`, một yêu cầu tạo đơn có thể đi qua:

```mermaid
flowchart LR
    C["Web/mobile client"] --> A["ALB / WAF"]
    A --> I["Ingress / Service trên ACK"]
    I --> P["Spring Boot orders-api<br/>3 Pod"]
    P --> R["RDS / PolarDB<br/>transactions"]
    P --> O["OSS<br/>invoice artifacts"]
    P --> M["ApsaraMQ / MQ"]
    M --> W["Async worker<br/>fulfillment"]
    P -. "Metrics + traces" .-> AR["ARMS / Managed Prometheus"]
    P -. "Logs" .-> SL["SLS"]
    R -. "DB diagnostics" .-> DB["DAS / RDS metrics"]
    A -. "Edge logs" .-> SL
    AR --> ON["On-call / incident"]
    SL --> ON
```

**Bản đồ phụ thuộc phải ghi cả upstream và downstream.** Nếu ApsaraMQ nhận message nhưng consumer ngừng xử lý, API có thể vẫn trả `202` rất nhanh trong khi đơn hàng chưa được hoàn tất. Nếu RDS hoặc OSS lỗi, đội trực cần biết nên trả lỗi, tạm dừng ghi hay chuyển sang queue, và có được phép dùng dữ liệu cũ không.

### 3.1. Bảng phụ thuộc và failure mode

| Thành phần | Vai trò | Failure mode cần bàn giao | Câu hỏi khi ứng cứu |
| --- | --- | --- | --- |
| ALB/WAF | Tiếp nhận HTTP và routing | 5xx edge, TLS expiration, unhealthy targets | Client bị ảnh hưởng toàn bộ hay chỉ một listener/zone? |
| ACK nodes/Pods | Chạy ứng dụng | OOMKilled, CrashLoopBackOff, HPA sai, node pressure | Số Pod Ready, image digest, requests/limits và events? |
| ACR | Cung cấp image đã duyệt | Không pull được image hoặc registry token hết hạn | Pod mới có `ImagePullBackOff` không? Digest/tag nào? |
| RDS/PolarDB | Nguồn dữ liệu giao dịch | Connection exhaustion, slow SQL, locks, failover | RPO/RTO mục tiêu, backup/PITR, số kết nối, phiên bản schema? |
| OSS | Lưu file | AccessDenied, sai endpoint, quota, object mất | Dữ liệu có versioning/retention? Bản ghi DB tham chiếu object nào? |
| ApsaraMQ | Giao tiếp bất đồng bộ | Backlog, retry, DLQ, duplicate | Idempotency/dedupe, age of oldest message, replay có an toàn? |
| RAM/KMS Secrets Manager | Cấp quyền/secret | AccessDenied, secret rotation và cache cũ | App có dùng identity đúng không, còn hạn credential không? |
| CloudMonitor/ARMS/SLS | Khả năng quan sát | Missing targets/logs, alert route hỏng | Monitoring bị mù hay dịch vụ thật đang lỗi? |

Tránh viết “RDS có HA” như một bằng chứng đủ: cần biết **instance/edition**, vùng, kiểu HA, chế độ backup, giới hạn kết nối, cách failover và ứng dụng có retry/idempotency đúng hay không. **Managed service giảm công vận hành, không chuyển hết trách nhiệm dữ liệu và ứng dụng cho nhà cung cấp**.

### 3.2. Chốt failure domain và dữ liệu chủ đạo

Đối với mỗi dependency, ghi:

- Region và zone, VPC/vSwitch/security groups, đường đi public/private, hostname và TLS ownership.
- Ranh giới **availability zone** và **region**: một kiến trúc multi-zone vẫn có thể bị ảnh hưởng bởi sự cố cả region.
- Data owner, phân loại PII, nơi giữ dữ liệu, retention, encryption key/secret.
- Timeout/retry/circuit breaker/bulkhead; có thể fallback hay chỉ fail closed?
- RPO/RTO kỳ vọng **cho hệ thống đầu cuối**, không chỉ backup của một RDS instance.
- Người hỗ trợ và escalation: nội bộ hay Alibaba Cloud support ticket.

## 4. Service catalog: bản ghi bàn giao tối thiểu

Một service catalog nên tra được trong vòng vài phút, **không phụ thuộc trí nhớ của một cá nhân**:

| Thuộc tính | Ví dụ `orders-api` | Bằng chứng/đường dẫn cần có |
| --- | --- | --- |
| Tên và mức trọng yếu | `orders-api` / Critical Tier 1 | Trang service, tác động giao dịch, owner. |
| Business owner | Người phụ trách luồng đặt hàng | SLA/SLO đã được phê duyệt. |
| Engineering owner | Nhóm phát triển Orders | Source, ADR, schema/API contract. |
| Production owner | Nhóm Platform/SRE và trực ứng dụng | Pager schedule, escalation, runbook. |
| Environment | Prod/Staging, region và account | Account ID đã được bảo vệ, resource group/tags. |
| Workload | ACK cluster/namespace, image digest, replicas | Manifest GitOps, ACR repository, rollout record. |
| Entry points | ALB DNS, listener và routes | Runbook của ALB, TLS certificate owner. |
| Dependencies | RDS/PolarDB, OSS, ApsaraMQ, RAM/KMS | Dependency map và contact tương ứng. |
| Observability | ARMS dashboard, Prometheus, SLS, ALB logs | URLs theo scope, alert list, last tested. |
| Data protection | Backup job, restore drill, RPO/RTO | Report drill, backup location, retention. |
| Release/rollback | CI/CD pipeline và GitOps repo | Runbook, permissions, last successful rollback test. |
| Security | RAM roles, image scan, secret rotation, network policy | Access review, exceptions, owner. |
| Cost/capacity | Budget owner, quotas, autoscale limits | Cost dashboard, alert thresholds. |
| Lifecycle | Go-live date, next readiness review | Sign-off record và open risks. |

**Catalog không chứa credentials.** Chỉ đưa **secret name/reference**, role name hoặc link tới quy trình truy cập được phân quyền. Không đặt token, kubeconfig, AccessKey Secret, password hoặc dữ liệu khách hàng vào trang bàn giao.

### 4.1. Mẫu metadata trong Git

Một file minh họa (không cần thay đổi master/menu của tài liệu này):

```yaml
service: orders-api
tier: critical
businessOwner: commerce-ops
engineeringOwner: team-orders
productionOwner: sre-orders
environment: production
alibabaCloud:
  region: ap-southeast-1
  compute: ack
  namespace: orders
  dependencies: [alb, rds, oss, apsaramq]
deployment:
  sourceOfTruth: gitops
  rollbackRunbook: https://docs.example.invalid/runbooks/orders-rollback
observability:
  dashboard: https://grafana.example.invalid/d/orders
  logs: https://logs.example.invalid/orders
  tracing: https://trace.example.invalid/orders
support:
  schedule: orders-primary
  escalation: platform-secondary
  runbook: https://docs.example.invalid/runbooks/orders
recoveryObjectives:
  rpoMinutes: 15
  rtoMinutes: 60
reviewedAt: "2026-11-29"
```

Các domain `example.invalid`, team names và RPO/RTO đều **giả định**. Các giá trị RPO/RTO phải được phê duyệt và chứng minh qua diễn tập, không ghi mặc định cho đẹp. Cần tránh chứa thông tin tài khoản nhạy cảm trong Git public; dùng repository nội bộ và phân quyền review.

## 5. RACI, lịch trực và tuyến hỗ trợ

**RACI** giúp xác định ai thực hiện (*Responsible*), ai chịu trách nhiệm cuối cùng (*Accountable*), ai được tham vấn (*Consulted*) và ai cần được thông báo (*Informed*). Mỗi hoạt động nên có một **A rõ ràng**, không phải mọi team cùng nhận chữ A.

| Hoạt động | Dev/Service team | SRE/Platform | Security | DBA/Data | Business owner |
| --- | --- | --- | --- | --- | --- |
| Điều tra p99/5xx trong API | **R** | **A/R** | I | C | I |
| Sửa logic code, hotfix | **A/R** | C | C | C | I |
| Deployment/change window | **R** | **A/R** | C | C | I |
| Phục hồi RDS và tính đúng dữ liệu | C | R | C | **A/R** | I |
| IAM/secret incident | R | R | **A/R** | C | I |
| Chấp thuận RPO/RTO và tác động nghiệp vụ | C | R | C | C | **A** |
| Budget/quota và tối ưu cloud | C | **A/R** | C | C | I |
| Quyết định mở/đóng traffic cho release lớn | R | R | C | C | **A** |

Đây chỉ là **ma trận mẫu**: một tổ chức có thể để service owner chịu A cho sự cố API và SRE chịu A cho platform. Quan trọng là thỏa thuận được chấp nhận và thể hiện trong lịch trực, ticket, incident bridge, không suy từ chức danh.

### 5.1. Cấu hình on-call thực sự

Alibaba Cloud **ARMS Alert Management** hỗ trợ **on-call schedule**, **notification policy** và **escalation policy**. Lịch trực có thể chọn người nhận hiện tại; notification policy lọc alert theo labels/severity và gửi điện thoại/SMS/email/DingTalk hoặc kênh khác được hỗ trợ; escalation policy đưa cảnh báo chưa xử lý đến người/tuyến kế tiếp. Xem [ARMS Schedule Management](https://www.alibabacloud.com/help/en/arms/alarm-operation-center/create-scheduling-policies).

Gói bàn giao bắt buộc xác nhận:

1. Người trực chính, trực dự phòng và quản lý escalation; giờ làm/ngoài giờ, timezone, người thay thế khi nghỉ.
2. Mỗi cảnh báo P1 có **đúng owner**, đúng kênh nhận và **đã thử gửi thật** đến người trực, không chỉ test nút “Send”.
3. Sau một khoảng **chưa acknowledge** theo chính sách, cảnh báo được nâng tuyến; kiểm tra lịch, số điện thoại/email và quyền nhận.
4. Silence bảo trì có phạm vi/thời hạn; không silence toàn hệ thống vô hạn. Theo [ARMS Notification Policies](https://www.alibabacloud.com/help/en/arms/alarm-operation-center/create-and-manage-notification-policies), **silence policy được xét ưu tiên trước notification policy**.
5. Alert có service, environment, severity, dấu hiệu, dashboard link và **runbook URL**; không gửi nội dung log/PII không cần thiết qua kênh thông báo.
6. Có chương trình chuyển giao ca: unresolved incidents, open changes, capacity risks, người được gọi khi cần.

Một lịch trực chỉ tồn tại trong bảng Excel nhưng chưa kiểm tra số liên lạc và quyền ARMS **không đạt readiness**.

### 5.2. Mức độ sự cố và mục tiêu phản hồi

| Severity nội bộ | Ví dụ | Mục tiêu phản hồi minh họa | Tuyến xử lý |
| --- | --- | --- | --- |
| **SEV-1** | API đặt hàng không thể xử lý, mất dữ liệu hoặc nghi compromise | Acknowledge ≤5 phút | Incident commander + primary/secondary + business owner. |
| **SEV-2** | 5xx/p99 vượt SLO phần lớn traffic, database mất hiệu năng | Acknowledge ≤15 phút | Primary on-call + service engineer + DBA khi cần. |
| **SEV-3** | Một khu vực chức năng lỗi có workaround | Theo giờ trực/ticket | Service team, ưu tiên theo impact. |
| **SEV-4** | Cải tiến/hardening hoặc cảnh báo không ảnh hưởng người dùng | Theo backlog | Owner nhóm. |

Những ngưỡng này là **ví dụ của đội học tập**, không phải SLA Alibaba Cloud. Đặc biệt, **thời gian acknowledge** khác **thời gian xử lý/khôi phục**; không gọi việc nhấn “ack” là sự cố đã kết thúc.

## 6. SLO, SLI và error budget trước go-live

**Service Level Indicator (SLI)** là phép đo mức độ tốt của dịch vụ theo quan điểm người dùng. **Service Level Objective (SLO)** là mục tiêu có thể đo. **Error budget** là phần được phép không đạt trước khi tiêu hết mục tiêu của kỳ đo. SLO phải do business và engineering thỏa thuận, không lấy trực tiếp KPI CPU từ dashboard làm đại diện trải nghiệm người dùng.

### 6.1. Ví dụ contract dịch vụ

Đối với `POST /api/orders` (giao dịch đặt hàng):

- **Availability SLI:** tỷ lệ request hợp lệ được xử lý thành công theo quy tắc nghiệp vụ; phân biệt lỗi client 4xx mong đợi và 5xx.
- **Latency SLI:** tỷ lệ **request thành công** có end-to-end duration ≤800 ms.
- **SLO minh họa:** ít nhất 99,9% yêu cầu hợp lệ thành công và trong 800 ms trong cửa sổ 30 ngày.
- **Completeness SLI** với MQ: tỷ lệ đơn hàng accepted được downstream xử lý hoàn tất trước deadline nghiệp vụ, không chỉ tỷ lệ HTTP `202`.
- **Freshness SLI** nếu có read model bất đồng bộ: độ trễ đồng bộ dữ liệu đến truy vấn khách hàng.

**Không cộng p95 các dependency** để ra p95 đầu cuối và không lấy trung bình p99 các Pod làm p99 của toàn service; dùng histogram phù hợp hoặc hệ phân phối có số mẫu. Nếu hệ thống chỉ có 10 request/giờ, 99,9% theo ngày gần như không có ý nghĩa kiểm định, cần thống kê đủ mẫu và chọn cửa sổ/kỹ thuật SLO phù hợp.

### 6.2. Tính error budget

Giả sử có **1.000.000 request hợp lệ trong 30 ngày**, SLO success 99,9% thì budget theo request là:

```text
Allowed bad requests ≈ 1,000,000 × (1 - 0.999) = 1,000
Observed bad requests = 650
Remaining budget ≈ 350 bad requests
```

Đây là budget **theo số request**; không được tự đổi thành 43,2 phút downtime nếu request phân bổ không đều. Với SLO latency riêng, cần tính budget của những request vượt 800 ms theo đúng **denominator** đã định nghĩa; một request có thể vi phạm nhiều SLI cùng lúc.

### 6.3. Những alert tối thiểu cần đạt

| SLI/đối tượng | Alert thực sự hữu ích | Cần đối chiếu |
| --- | --- | --- |
| Availability/error budget | Error budget burn rate cao ở cửa sổ nhanh và chậm | Request rate, 5xx, status và loại trừ lỗi client hợp lệ. |
| Latency | p95/p99 HTTP tăng kéo dài, nhất là ở route trọng yếu | ALB `request_time`, ARMS traces, DB client time và traffic. |
| ACK availability | Ready replicas thấp hơn min, Pod CrashLoop/OOMKilled | Kube-state metrics, Pod events, rollout status. |
| DB | RDS CPU/connection saturation, slow SQL/lock wait hoặc backup failure | ApsaraDB/DAS, HikariCP metrics và backup job status. |
| Message processing | Queue depth/age, retries/DLQ tăng | ApsaraMQ console/metrics, consumer logs, idempotency. |
| Storage/data | OSS 4xx/5xx, disk/capacity/certificate/quota gần hạn | CloudMonitor, access logs, cost/quota dashboard. |
| Observability | Scrape target mất, SLS ingestion gián đoạn, trace sampling hỏng | Target discovery, log volume, alert pipeline health. |

**Các loại lỗi có severity và route khác nhau**; một alert có tính kỹ thuật nhưng không gây tác động người dùng ngay có thể gửi ticket thay vì đánh thức người trực. Tránh alert fatigue bằng grouping, deduplication, notification policy và theo dõi tỷ lệ false alert.

## 7. Khả năng quan sát: người mới nhận ca phải truy vết được trong vài phút

Ở Alibaba Cloud, một bộ quan sát thường gồm:

| Lớp | Công cụ | Dấu hiệu / yêu cầu |
| --- | --- | --- |
| Application request/trace | **ARMS Application Monitoring / Trace Explorer** | Route, p95/p99, error count, slow trace, downstream spans, service/version tags. |
| App/JVM và container | **Managed Service for Prometheus + Grafana** | QPS, histogram latency, GC pauses, heap, Hikari pending, Pod Ready, CPU throttle. |
| Cloud resources | **CloudMonitor** | ECS/ALB/RDS/OSS metrics, quota/capacity events, availability. |
| Logs | **SLS** (và ALB/Ingress logs khi bật) | Correlation trace ID, exception class, timestamp UTC, request status, không log secrets. |
| DB diagnostics | RDS/PolarDB monitoring, DAS/slow SQL | Active sessions, locks, slow queries, buffer/connection pressure. |
| Event/change | ACK events, release log, **ActionTrail**, GitOps history | Rollout time, role action, configuration change, restart/scale. |
| Operations cases | **CloudOps Orchestration Service (OOS) Operation Center** | Theo dõi OpsItems và automation theo quyền, liên kết với issue owner. |

OOS có **Operation Center** để quản lý OpsItems theo trạng thái và nguồn tài nguyên; OOS templates có thể tự động hóa thao tác lặp lại, nhưng cần quyền/approval và thử nghiệm trước. Việc có OOS không thay thế runbook ứng cứu hoặc change review. Xem [OOS Operation Center](https://www.alibabacloud.com/help/en/oos/user-guide/operation-and-maintenance-center/) và [tổng quan OOS](https://www.alibabacloud.com/help/en/oos/product-overview/introduction-to-oos).

### 7.1. Dashboard tối thiểu cho API Java

Đặt panel chính trong một trang `orders-api / production`:

1. **SLO bar:** request rate, error rate, p95 và p99 latency, số request bị ảnh hưởng.
2. **Rollout state:** image digest, release version, desired/ready replicas, HPA scaling và deploy annotations.
3. **Saturation:** CPU cores/quota throttling, container memory/OOM, GC pause, worker thread và Hikari active/pending/max.
4. **Dependencies:** DB SQL/lock/connection, OSS errors, ApsaraMQ backlog/age.
5. **Edge:** ALB health/target 5xx, upstream response time và request time.
6. **Observability health:** metrics scrape `up`/series count, SLS log ingestion, alert delivery status.

Một panel CPU dưới 50% **không chứng minh API không nghẽn**: request có thể chờ RDS/connection pool, external API hoặc MQ. Đặt **service experience** ở đầu dashboard, sau đó mới drill-down các resource metrics.

### 7.2. PromQL minh họa

Với Spring Boot Actuator/Micrometer Prometheus classic histogram, metric thực có thể mang dạng `http_server_requests_seconds_*`. Cần kiểm tra exporter, labels và histogram buckets trước khi dùng câu sau; ARMS/OpenTelemetry có thể dùng tên khác.

```promql
# Request/giây, giả định có nhãn application=orders-api:
sum(rate(http_server_requests_seconds_count{
  application="orders-api"
}[5m]))

# Tỷ lệ 5xx (%):
100 *
sum(rate(http_server_requests_seconds_count{
  application="orders-api",status=~"5.."
}[5m]))
/
clamp_min(sum(rate(http_server_requests_seconds_count{
  application="orders-api"
}[5m])), 1e-9)

# p95 giây, tổng hợp từ histogram qua nhiều Pod:
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      application="orders-api",uri="/api/orders"
    }[5m])
  )
)
```

Định nghĩa ratio ở trên là **HTTP 5xx**; nếu API trả HTTP `200` dù nghiệp vụ thất bại, cần một business SLI riêng. Với traffic thưa, p95 5 phút có thể dao động lớn; xem `_count` và log/trace đối chứng.

### 7.3. Correlation và kiểm tra giám sát

Chuẩn hóa log fields:

```json
{
  "timestamp": "2026-11-29T08:00:00Z",
  "service": "orders-api",
  "environment": "production",
  "route": "/api/orders",
  "traceId": "78fc2c9ddedc46d583bc65e214a20111",
  "severity": "ERROR",
  "errorType": "DbConnectionTimeout",
  "durationMs": 1400,
  "pod": "orders-api-example-7d54"
}
```

Chỉ là dữ liệu giả. Không đưa token, header Authorization, password, request body có PII hoặc full SQL parameters vào SLS/trace. **Trace ID** dùng để tra trong logs/tracing, không đặt làm Prometheus label (cardinality rất cao).

Readiness đòi một bài test **có chủ đích**: gửi request test có trace ID, nhìn thấy trên ALB/ARMS/SLS (nếu instrumentation/sampling cho phép), và tạo một alert test để xác minh người trực nhận đúng. Nếu metrics **No data**, phải kiểm tra pipeline/target discovery trước khi kết luận dịch vụ khỏe.

## 8. Bàn giao quy trình deployment, thay đổi và rollback

Một production release phải có **source of truth**, người phê duyệt, changelog, quy trình canary, tiêu chí quan sát và rollback. Với ACK có thể dùng GitOps/Argo CD hoặc CI/CD có kiểm soát; hai cách đều phải ghi lại **image digest** và state đã phê duyệt.

### 8.1. Mô hình triển khai có kiểm soát

```mermaid
flowchart TD
    A["PR + code review + CI tests"] --> B["Build OCI image + SBOM + scan"]
    B --> C["Push ACR, record immutable digest"]
    C --> D["Create change ticket + deployment plan"]
    D --> E{"Preflight gates PASS?"}
    E -->|No| N["No-Go + record blockers"]
    E -->|Yes| F["Approval + backup checkpoint"]
    F --> G["Canary / small traffic cohort"]
    G --> H{"SLO + business checks PASS?"}
    H -->|No| R["Rollback / contain + incident log"]
    H -->|Yes| I["Progressive rollout"]
    I --> J["Post-deploy validation + hypercare"]
```

### 8.2. Change record mẫu

| Trường | Nội dung |
| --- | --- |
| Change ID/owner | `CHG-2026-1129-ORDERS`, người điều phối và người thực thi |
| Scope | `orders-api`, ACK namespace `orders`, region và đường tác động |
| Diff | Git commit, image digest, manifest diff, DB migration ID |
| Why | Business reason, CVE patch, hiệu năng hoặc tính năng |
| Risk | Dependency, blast radius, data compatibility, migration lock |
| Preconditions | SLO baseline, backups đã kiểm tra, đủ replica/DB connection, on-call ready |
| Rollout | Canary 5% → 25% → 100% theo khoảng giám sát và approval đã thỏa thuận |
| Stop conditions | 5xx, p99, DB errors, backlog hoặc business invariant vi phạm |
| Rollback | Digest trước, manifest commit, cách xử lý schema/data sau migration |
| Verification | Dashboard/trace/SLS links, kiểm tra đặt đơn giả, số Pod Ready |
| Communication | Stakeholder/CSKH, bridge, start/end timestamps UTC |
| Decision | Người duyệt, chấp nhận rủi ro còn lại, post-deploy sign-off |

**Tỷ lệ canary là ví dụ**, không mặc định ALB/Ingress luôn hỗ trợ chuyển traffic chính xác theo %. Nếu hệ thống chỉ hỗ trợ rolling update theo replica, dùng điều kiện phù hợp và đo thực. **Rollback image không rollback database data**; phải có backward-compatible migration, feature flag hoặc phương án data repair/restore.

### 8.3. Các lệnh đọc trạng thái an toàn trên ACK

```bash
# Chỉ dùng khi đã có kubeconfig đọc đúng cluster/namespace và quyền cần thiết.
kubectl -n orders get deploy orders-api -o wide
kubectl -n orders rollout status deployment/orders-api --timeout=5m
kubectl -n orders get pods -l app=orders-api -o wide
kubectl -n orders describe deploy orders-api
kubectl -n orders get events --sort-by=.lastTimestamp

# Xác minh image digest thực tế tại container runtime:
kubectl -n orders get pods -l app=orders-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.status.containerStatuses[*].imageID}{"\n"}{end}'
```

Các lệnh trên mang tính **chẩn đoán**. Với GitOps, không tự `kubectl rollout undo` vào production khi Argo CD có thể lập tức reconcile trở lại; thực hiện rollback tại **Git source of truth** hoặc theo break-glass change được duyệt. Nếu image digest cũ bị CVE khai thác, không rollback mù quáng về artifact không còn an toàn; cần hotfix hoặc mitigation được security chấp nhận.

### 8.4. Runbook rollback tối thiểu

1. Dừng rollout/traffic shift theo công cụ triển khai; thông báo incident commander nếu impact đang tăng.
2. Xác nhận lỗi là **release-induced** bằng telemetry trước/sau, trừ các nguyên nhân DB/provider đang sự cố.
3. Xem schema compatibility, backlog, writes đã thực hiện và external side effects: có thể rollback mà không mất dữ liệu không?
4. Chọn **digest/manifest đã duyệt** hoặc vô hiệu feature flag; không truy xuất tag `latest` mutable.
5. Thực thi theo cơ chế đúng (GitOps revert/rolling rollout), theo dõi Pod readiness/ALB target health.
6. Kiểm tra business workflows: tạo đơn, đọc đơn, publish MQ, object OSS; kiểm tra 5xx/p99 và dữ liệu không trùng.
7. Ghi dấu thời gian, người thực thi, phạm vi tác động và kết quả; tạo follow-up để sửa nguyên nhân gốc.

**Rollback plan chưa được thực hành** chỉ là giả thuyết; ít nhất cần diễn tập trên staging/prod-like với phiên bản DB schema và đường đi thực tế.

## 9. Backup, restore và disaster recovery: phải chứng minh bằng một lần phục hồi

**Recovery Point Objective (RPO)** là mức mất dữ liệu tối đa được chấp nhận, tính theo khoảng thời gian từ dữ liệu cuối cùng được bảo vệ đến lúc sự cố. **Recovery Time Objective (RTO)** là thời gian tối đa để khôi phục **năng lực phục vụ** đến mức đã định nghĩa. Hai mục tiêu có thể khác nhau cho một dịch vụ: bản ghi đặt hàng yêu cầu RPO rất ngắn, nhưng file báo cáo tái tạo được có thể chấp nhận lâu hơn.

**Backup completed không đồng nghĩa restore succeeded.** Một bản sao lưu bị lỗi key, thiếu binlog, hết hạn retention hoặc chưa bao gồm các phụ thuộc có thể không giúp khôi phục hệ thống.

### 9.1. Ma trận bảo vệ dữ liệu

| Dữ liệu/tài nguyên | Phương án bảo vệ | Cần diễn tập điều gì? |
| --- | --- | --- |
| RDS/PolarDB transaction records | Automated full/log backups, PITR theo edition và policy | Restore vào instance **mới/test**, kiểm tra quyền, schema, dữ liệu và thời gian hoàn tất. |
| OSS hóa đơn/chứng từ | Bucket versioning, retention/lifecycle, replication khi có yêu cầu | Restore phiên bản object trước, đối chiếu metadata và tham chiếu DB. |
| ACK manifests/CRDs | GitOps repo + ACK Backup Center cho resource/PVC cần thiết | Tạo resource/app ở namespace/cluster thử nghiệm, sửa endpoints/identities an toàn. |
| PVC/disk/stateful workload | Snapshot/Cloud Backup theo storage type | PVC mount được, app startup, consistency và dữ liệu sau restore đúng. |
| MQ events | Durable storage, retries, DLQ, offset/ack policy | Replay không tạo duplicate nghiệp vụ và không mất order. |
| Config, secret references, KMS | IaC + Secrets Manager, key recovery policies | Re-provision config/roles, app đọc đúng credential, không export plaintext. |
| ACR artifact | Tag/digest immutable, replication/retention, signed image | Pull được image đã duyệt ở địa điểm khôi phục. |

### 9.2. Đặc điểm cần xác minh trên Alibaba Cloud

**ACK Backup Center** hỗ trợ backup/restore Kubernetes application resources và volumes với công nghệ phù hợp loại storage. Khi restore, ACK có các hạn chế và điều kiện về cluster/Kubernetes version, CSI và resources tồn tại; hướng dẫn hiện hành lưu ý **restore không ghi đè tài nguyên trùng tên đã tồn tại**. Vì vậy trước khi kích hoạt DR, cần biết namespace đích, conflicts và storage/network endpoints. [Tài liệu ACK: Back up and restore applications](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/back-up-and-restore-applications-in-an-ack-cluster).

**ApsaraDB RDS for MySQL** hỗ trợ các lựa chọn restore dữ liệu đã sao lưu. Đối với PITR, cần **data backup và log backup/PITR** có thời gian giữ phù hợp. Quy trình restore full data thường tạo **RDS instance mới**, không tự ghi đè data đang chạy; sau khi phục hồi phải tính phương án đồng bộ dữ liệu, kết nối ứng dụng và cutover. [Tài liệu RDS: Restore full data](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-full-data-of-an-apsaradb-rds-for-mysql-instance).

**OSS versioning** giữ phiên bản object cũ khi bị overwrite/delete, nhưng **mặc định có thể chưa bật**. Versioning làm tăng lưu trữ/billing; lifecycle policy có thể xóa các phiên bản cũ vĩnh viễn. Kiểm tra cả quyền restore, object version ID, encryption key và retention. [Tài liệu OSS: Versioning](https://www.alibabacloud.com/help/en/oss/user-guide/overview-78/).

**Không tuyên bố RPO/RTO chỉ từ tính năng cloud**: chưa có DR drill thì đó là mục tiêu chưa được chứng minh. Cần đo từ thời điểm kích hoạt incident đến khi người dùng thực hiện được một luồng nghiệp vụ thành công với dữ liệu đúng.

### 9.3. Mẫu bài kiểm tra restore

1. Chọn một **restore point** trên dữ liệu giả hoặc bộ dữ liệu đã ẩn danh, ghi timestamp UTC và số lượng bản ghi/hash kiểm tra.
2. Restore RDS vào instance **test mới**, không dùng dữ liệu thật/không ghi đè production.
3. Restore/triển khai workload ACK test từ manifests và PVC backup; xác minh image digest, registry pull, secrets/RAM role và network paths.
4. Khôi phục một object OSS có version ID cũ và bảo đảm liên kết DB ↔ OSS hợp lệ.
5. Gửi một request tạo/đọc đơn thử; kiểm tra queue/message processing, tính nhất quán và không tạo duplicate.
6. Đo **time to recover** và **data loss window** thực; đối chiếu RTO/RPO đã duyệt.
7. Ghi các bước thủ công, quyền thiếu, data reconciliation, chi phí phát sinh và hành động khắc phục.

Ví dụ biên bản:

```text
Drill ID: DR-ORDERS-2026-11
Source: staging / sanitized data
Start (UTC): 2026-11-29 03:00
Target RPO / RTO: 15 min / 60 min (illustrative)
Restore point: UTC timestamp + backup ID
Restored RDS: isolated test instance
Restored app: ACK namespace dr-test
Integrity checks: record count, sample checksum, OSS links
User-journey checks: create/read order, async complete
Measured RPO / RTO: ... / ...
Failure modes / blockers: ...
Evidence location and approvers: ...
```

Không lưu password, connection strings chứa secrets hoặc dữ liệu khách hàng vào bản ghi drill. Phải **dọn instance test** sau khi hoàn thành vì restore có thể phát sinh phí instance/storage.

## 10. Bảo mật và kiểm soát truy cập trước bàn giao

Mục tiêu không phải “cấp quyền admin để hỗ trợ cho nhanh” mà là **đủ quyền cho tác vụ đã định nghĩa**, có đường break-glass riêng khi xảy ra incident.

| Kiểm soát | Bằng chứng cần có | Red flag |
| --- | --- | --- |
| RAM role/STS | Danh sách roles, resource-scoped permissions, access review | CI dùng permanent AccessKey của root/account chủ. |
| KMS Secrets Manager | Secret name/owner, rotate policy, thử refresh | Password trong Git/ConfigMap plaintext hoặc image layer. |
| ACK RBAC/ServiceAccount | Quyền theo namespace, `kubectl auth can-i` | Mọi developer/runner đều `cluster-admin`. |
| ACR image security | Scan result gắn digest, SBOM/signing theo policy | Deploy bằng `latest` không biết digest, chưa scan. |
| Network isolation | VPC, private endpoint, security groups, ingress/egress rules | RDS port mở public không có nhu cầu. |
| TLS/certificates | Domain owner, expiry monitoring, renewal/rollback procedure | Certificate sẽ hết hạn mà không có alert/owner. |
| Logs/data privacy | Mask tokens/PII, SLS retention, restricted access | Log nguyên Authorization header hoặc request chứa thông tin cá nhân. |
| Audit/change history | ActionTrail, Git commit, deployment audit, approval trail | Không xác định được ai sửa policy hoặc đổi image. |
| Vulnerability response | Patch SLA, exception expiry, owner | Critical CVE có đường khai thác nhưng chưa triage. |

**Break-glass** là tài khoản/quyền được kích hoạt theo incident nghiêm trọng, phải có approval hoặc kiểm soát phù hợp, logging, giới hạn thời gian, rotation/revoke sau sử dụng và review hậu sự cố. Quyền break-glass không nên được gắn vào pipeline thường ngày hoặc ghi mật khẩu trong tài liệu bàn giao.

### 10.1. Kiểm tra đường truy cập của người trực

Trong điều kiện bình thường, người trực cần đọc được dashboards, logs, events, deployment state, database diagnostics và ticket. Khi thực thi thao tác ảnh hưởng sản xuất như restart Pod, đổi ALB listener hoặc kích hoạt restore, cần role tạm/cơ chế phê duyệt rõ.

Một bài test có ích: để người trực mới **truy cập và điều tra bằng tài khoản của chính họ**, không mượn tài khoản developer. Nếu không nhìn thấy logs do IAM/RBAC hoặc console region sai thì readiness **chưa đạt**, ngay cả khi tài liệu có đường link đúng.

## 11. Incident response: quy trình xử lý khi người dùng bị ảnh hưởng

Người vận hành cần quy trình xử lý có thể lặp lại:

```mermaid
flowchart TD
    A["Alert hoặc user report"] --> B["Triage: impact, time, route, region"]
    B --> C{"Mức độ SEV?"}
    C -->|SEV-1/2| D["Declare incident + commander + bridge"]
    C -->|SEV-3/4| E["Assign owner, ticket và SLA"]
    D --> F["Stabilize / mitigate blast radius"]
    F --> G["Investigate metrics + traces + logs"]
    G --> H{"Mitigation có hiệu quả?"}
    H -->|No| I["Escalate to owner/DBA/provider"]
    I --> G
    H -->|Yes| J["Verify user journey + data integrity"]
    J --> K["Communicate recovery"]
    K --> L["Postmortem + action items"]
```

### 11.1. Các vai trò tối thiểu khi xử lý SEV-1

- **Incident commander (IC):** sở hữu quá trình, severity, ưu tiên và quyết định điều phối; không cần là người sửa code.
- **Technical lead:** khoanh vùng, chọn mitigation, phân công thao tác an toàn.
- **Communications lead:** cập nhật business, CSKH, stakeholder và thông tin khách hàng khi cần.
- **Scribe/timeline owner:** ghi mốc UTC, hypotheses, actions, approvals và kết quả.
- **Service/DB/platform/security SMEs:** tham gia đúng lớp có dấu hiệu, không kéo toàn bộ team vào cầu thoại.

Với team nhỏ, một người có thể kiêm nhiệm nhiều vai trò nhưng **không được bỏ trống trách nhiệm**. Cần ghi rõ cách chuyển lãnh đạo khi IC hết ca hoặc bị gián đoạn.

### 11.2. Quy trình bảy bước trong một incident

1. **Acknowledge:** xác nhận người trực nhận sự kiện, tránh 5 người làm trùng thao tác.
2. **Scope:** ai bị ảnh hưởng, route nào, khu vực nào, từ lúc nào, 5xx/p99/business failures và tổng traffic.
3. **Stabilize:** giảm traffic hoặc tắt feature flag có kiểm soát, dừng rollout xấu, ngăn retry storm. Không ưu tiên tìm root cause khi hệ thống vẫn đang mất dữ liệu.
4. **Investigate:** đối chiếu ALB, ACK, ARMS, SLS, RDS/PolarDB, OSS và ApsaraMQ. Nêu **giả thuyết có thể bác bỏ** bằng metric và trace.
5. **Escalate:** gọi đúng database owner/platform/security hoặc tạo ticket Alibaba Cloud kèm region/resource ID/error time và bằng chứng đã che dữ liệu.
6. **Validate:** kiểm tra luồng nghiệp vụ thật sau mitigation, tính đúng dữ liệu, queue backlog và error budget; không đóng incident chỉ vì CPU giảm.
7. **Learn:** viết postmortem không đổ lỗi, action item có owner/deadline, cập nhật runbook và alert theo nguyên nhân.

### 11.3. Mẫu thông báo sự cố

```text
[SEV-2] orders-api production, 2026-11-29 10:15 UTC
Impact: ~12% requests POST /api/orders return 5xx.
Start: 10:08 UTC. Regions: ap-southeast-1.
Incident commander: <role/contact> (do not publish personal phone publicly).
Current mitigation: pause release; investigate RDS connection saturation.
Next update: 10:30 UTC.
Evidence: dashboard, trace and logs (restricted URLs).
No credential or customer personal data in this notice.
```

Không ghi “đã khắc phục” trước khi xác nhận transaction success và dữ liệu. Nếu không biết nguyên nhân, nói rõ **đang điều tra**, không đoán chắc “do RDS/Alibaba Cloud”.

### 11.4. Chuẩn hóa runbook bằng OOS

**CloudOps Orchestration Service (OOS)** có thể biến các thao tác lặp lại thành **templates** và quản lý OpsItems theo trạng thái. Ví dụ kiểm tra ECS/ACK inventory, thu thập diagnostics được phép, hoặc chạy quy trình có bước phê duyệt. Những thao tác nguy hiểm (restart hàng loạt, delete, restore, mở network) cần guardrail, approval và dry-run/canary; không tự động restart ECS chỉ vì CPU vượt 85% nếu điều đó làm mất giao dịch hoặc phá vỡ quorum.

OOS không thay thế change ticket. Template phải ghi **ai chạy, lúc nào, với quyền gì, input/output và cách rollback**. Nếu chưa đủ bằng chứng an toàn, giữ bước xác nhận bằng người thay vì tự chạy remediation trên mọi tài nguyên.

## 12. Capacity, hiệu năng, quota và FinOps

Một hệ thống “chạy ổn” ở traffic thử nghiệm nhưng **chưa được load test** cho peak traffic không đáp ứng tiêu chí vận hành production.

### 12.1. Capacity model tối thiểu

Đo một workload với dataset/diện tích phụ thuộc thực:

| Tài nguyên | Baseline | Ngưỡng cảnh báo và hành động |
| --- | --- | --- |
| HTTP throughput | QPS và peak burst, tỉ lệ request/route | Khi error budget burn cao hoặc queue tăng, giảm tải/scale có kiểm soát. |
| ACK CPU/memory | Requests/limits, p95 CPU, GC, throttling | Khi Pod gần quota, xác minh CPU-bound hay dependency wait trước khi scale. |
| HPA/cluster | Min/max replicas, scale-out latency, node allocatable | Kiểm tra quota ECS/instance/GPU inventory, thời gian Pod Ready. |
| RDS/PolarDB | Connections, TPS, slow SQL, lock waits, storage | Giới hạn tổng `Pod × Hikari maximumPoolSize` theo DB capacity. |
| OSS | Object size/count, request rate, egress cost | Xem retry, versioning/lifecycle, traffic từ vùng khác. |
| MQ | Producer/consumer rate, backlog age, DLQ | Idempotency và backpressure trước khi thêm consumers. |
| ALB/TLS | Healthy targets, 4xx/5xx, network bytes, cert expiry | Kiểm tra backend readiness và giới hạn listener. |
| Observability | Series count, scrape interval, SLS retention | Đừng làm bùng nổ metric cardinality/log volume khi tăng traffic. |

### 12.2. Little's Law và hàng đợi

Ở trạng thái gần ổn định, **concurrency trung bình ≈ throughput trung bình × latency trung bình**. Ví dụ một API nhận 200 request/giây với latency trung bình 0,25 giây thì có khoảng 50 request đồng thời trong hệ thống. Đây là quan hệ **giá trị trung bình**, không áp với p99. Nếu dependency bão hòa, tăng Pod Java có thể làm nhiều request hơn chờ ở RDS, khiến latency xấu hơn.

### 12.3. Mẫu giới hạn autoscaling

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders-api
  namespace: orders
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-api
  minReplicas: 3
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
```

Đây là **mẫu minh họa**, yêu cầu containers có CPU requests và metrics pipeline hoạt động. CPU scaling không kiểm soát đầy đủ DB/queue saturation: cần theo dõi connection pool, max sessions, queue age và p99. Không bật HPA khi chưa có **quota/node capacity** và chiến lược duy trì readiness trong zone failure.

### 12.4. Chứng minh kiểm soát chi phí

Trước bàn giao, cần có:

- Tag/resource group theo service, environment, owner và cost center; chi phí ALB/ACK/ECS/RDS/OSS/ARMS/SLS có người chịu trách nhiệm.
- Budget và cảnh báo tăng chi phí bất thường; biết cách xem hóa đơn theo region, service, nhãn khi được hỗ trợ.
- Cảnh báo **quota, disk, retention, subscription renewal** nếu có; cấp quyền view billing đúng người.
- Chính sách xử lý **orphan resources** (test RDS restore, snapshots, OSS versions, idle ECS, image digests) an toàn, không tự xóa tài nguyên đang phục vụ audit/DR.
- Review hàng tháng về hiệu quả: mức sử dụng theo peak/baseline, chi phí/1.000 requests và lỗi vượt SLO.

Các khoản **backup/restore và game day** có thể phát sinh phí RDS instance mới, OSS storage, egress và công cụ monitoring; phải dự toán riêng thay vì giả định “dịch vụ backup miễn phí”.

## 13. Operational readiness gate: Go / Conditional Go / No-Go

Một bộ tiêu chí có giá trị khi có **bằng chứng kiểm chứng được, owner và hạn khắc phục**. Bảng dưới chia ba mức:

- **P0 / Hard gate:** thiếu điều kiện sẽ không được mở production traffic, trừ khi có quy trình exception khẩn cấp được cấp có thẩm quyền phê duyệt và kiểm soát rủi ro cụ thể.
- **P1 / Required:** phải đạt trước khi kết thúc hypercare; chỉ Conditional Go nếu business/security/platform cùng chấp nhận rủi ro, có workaround và deadline.
- **P2 / Improvement:** có thể hoàn thiện theo kế hoạch sau launch, nhưng vẫn phải có owner và ngày review.

| Nhóm kiểm tra | Tiêu chí nghiệm thu | Mức ví dụ | Bằng chứng |
| --- | --- | --- | --- |
| **Ownership** | Có engineering owner, business owner, production owner và người trực dự phòng | P0 | Service catalog + on-call roster đã test |
| **Business acceptance** | User journey, API contract, data integrity và sign-off nghiệp vụ | P0 | Test report/UAT |
| **Monitoring** | Có dashboard SLI, logs, trace, cảnh báo service-down/5xx và alert test thật | P0 | Dashboard link + alert delivery evidence |
| **Incident handling** | SEV classification, escalation và runbook xử lý sự cố chính | P0 | Game day record + contact test |
| **Deployment safety** | Artifact/digest được scan, change plan, canary, rollback từng thử | P0 | Pipeline evidence + rollout/rollback drill |
| **Data protection** | Backup đủ phạm vi, restore drill thành công trong RPO/RTO đã phê duyệt | P0 | Backup/restore report |
| **Security** | RAM/RBAC ít quyền, secret management, TLS, không còn critical finding mở chưa xử lý | P0 | Access review + scan report |
| **Dependency readiness** | RDS/MQ/OSS failure mode, timeouts, retry/backpressure/idempotency rõ | P0 | Fault injection results/runbooks |
| **Capacity** | Load test peak, replica/quota headroom, autoscaling tested | P1 | Load test, HPA/DB capacity report |
| **Runbook quality** | Người trực mới chạy được diagnostic path bằng quyền của họ | P1 | Shadow/on-call drill evidence |
| **Change management** | Lịch change, phê duyệt, release notes, freeze và communication | P1 | Change ticket + approval log |
| **Cost ownership** | Budget owner, quota/renewal alerts, resource tags | P1 | Cost dashboard |
| **Hypercare** | Lịch hỗ trợ tăng cường, điều kiện thoát, chuyển giao backlog | P1 | Handover plan |
| **Documentation** | ADR, dependency graph, API/schema, dashboard, runbooks liên kết | P1 | Document repository review |
| **Continuous improvements** | Recording rules, automation OOS, chaos drills định kỳ | P2 | Backlog và owner |

### 13.1. Quy tắc ra quyết định

```mermaid
flowchart TD
    A["Readiness review"] --> B{"Có hard gate P0 FAIL?"}
    B -->|Yes| N["NO-GO / escalate formal exception"]
    B -->|No| C{"Có P1 FAIL?"}
    C -->|No| G["GO: approve with evidence"]
    C -->|Yes| D{"Risk accepted + mitigation<br/>owner + deadline + extra monitoring?"}
    D -->|No| N
    D -->|Yes| E["CONDITIONAL GO + hypercare"]
    E --> F["Review open risks on deadline"]
```

**Không biến Conditional Go thành No-Go bị né tránh:** ngoại lệ chỉ hợp lệ khi xác định rõ impact, thời hạn và người có thẩm quyền phê duyệt; một P0 như không có người ứng cứu hoặc không thể restore dữ liệu quan trọng không nên được bỏ qua chỉ vì deadline kinh doanh.

### 13.2. Dấu hiệu chứng minh readiness thay vì checklist trên giấy

- Người **không tham gia phát triển** chẩn đoán được sự cố bằng quyền được cấp và runbook.
- Gửi một alert test, primary nhận và acknowledge; khi không xử lý thì secondary/escalation nhận theo quy tắc.
- Deploy canary có người theo dõi, stop/rollback đúng trigger và xác nhận dữ liệu không hỏng.
- Restore thử vào môi trường cô lập, đo thời gian và mất dữ liệu **bằng số liệu**.
- Business owner xác nhận luồng giao dịch khôi phục và không bị duplicate/queue sai.
- Một OpsItem/change ticket có owner, trạng thái, time stamps, phê duyệt và lịch theo dõi.

## 14. Quy trình bàn giao theo giai đoạn

### 14.1. Chuẩn bị trước buổi bàn giao

Service team hoàn thiện service catalog, dependency map, dashboards, SLO, runbooks, change/rollback, backup/restore, cost/ownership và security evidence. SRE/platform kiểm tra quyền truy cập thật; business owner xác nhận mức độ ảnh hưởng và RPO/RTO. Không đặt buổi “training” thành hoạt động thay cho kiểm thử.

### 14.2. Walkthrough và shadowing

Một trình tự minh họa:

| Mốc | Hoạt động | Ai chịu trách nhiệm |
| --- | --- | --- |
| T−14 ngày | Freeze cấu trúc runbook, đo SLO baseline, lập danh sách P0/P1 | Service lead |
| T−10 ngày | Review architecture, IAM/RBAC, database/queue dependencies | Service + SRE + Security |
| T−7 ngày | Restore drill và rollback canary trên staging | SRE + DBA + Dev |
| T−5 ngày | On-call/alert routing test, shadow incident exercise | Production owner |
| T−3 ngày | Review các findings P0/P1, quota/budget, support tickets | Go-live committee |
| T−1 ngày | Chốt change window, baseline, contacts và decision log | Incident/change coordinator |
| T0 | Go-live theo approval, theo dõi SLO và nghiệp vụ | Release commander |
| T+1 đến T+7 | Hypercare, theo dõi incidents, thu thập regression | Service + SRE |
| T+7 | Exit hypercare nếu tiêu chí đạt, chuyển sang support thường nhật | Production owner + Business owner |

Các mốc thời gian là **ví dụ**, không phải quy định chung. Với hệ thống critical hoặc migration dữ liệu phức tạp có thể cần diễn tập dài hơn; với thay đổi nhỏ có thể áp quy trình rút gọn có kiểm soát.

### 14.3. Hypercare: hỗ trợ tăng cường có điểm kết thúc

Trong hypercare:

- Có kênh làm việc và trực dev/SRE chung; cập nhật incident từng ngày hoặc theo mức độ tác động.
- Theo dõi p95/p99, 5xx, MQ backlog, DB connection/locks, crash loops, cost spikes và feedback nghiệp vụ.
- Ghi nhận **tất cả vấn đề còn mở** bằng ticket, owner, severity, workaround, due date.
- Review đầu ra thực: số đơn hợp lệ, trạng thái thanh toán/fulfillment, tính nhất quán với OSS artifacts.
- Giảm dần quyền can thiệp của người không trực, chuyển ownership sang các nhóm đã nhận.

**Tiêu chí thoát hypercare** là kết quả đo và sự đồng thuận rõ ràng, ví dụ: không còn P0/P1 chưa mitigated, SLO đạt trong cửa sổ quan sát đã thỏa thuận, runbooks/alerts được cập nhật, on-call duy trì được mà không cần người triển khai trực tiếp; không đơn giản dựa vào “đã qua bảy ngày”.

## 15. Bộ mẫu hồ sơ bàn giao thực tế

### 15.1. Mẫu phiếu chấp thuận hỗ trợ sản xuất

```yaml
handover:
  service: orders-api
  environment: production
  reviewedAtUTC: "2026-11-29T10:00:00Z"
  decision: CONDITIONAL_GO # GO | CONDITIONAL_GO | NO_GO
  owners:
    business: commerce-ops
    engineering: team-orders
    production: sre-orders
    security: cloud-security
  evidence:
    serviceCatalog: "internal://catalog/orders-api"
    sloDashboard: "internal://grafana/orders"
    alertTest: "INC-TEST-001"
    backupRestoreDrill: "DR-TEST-004"
    rollbackTest: "CHG-TEST-014"
    accessReview: "SEC-REV-006"
    loadTest: "PERF-TEST-003"
  openRisks:
    - id: "OPS-024"
      severity: P1
      description: "Increase MQ backlog alert coverage"
      mitigation: "Manual queue dashboard review twice daily"
      owner: "sre-orders"
      dueUTC: "2026-12-05T00:00:00Z"
  signoff:
    releaseApprover: "<role>"
    supportApprover: "<role>"
    businessApprover: "<role>"
```

**Đây là hồ sơ giả định**. Giá trị `internal://` chỉ là placeholder, không phải URI được hệ thống xử lý. Không lưu token, RDS credentials, kubeconfig hoặc dữ liệu khách hàng trong bản ghi chấp thuận. Cần có chữ ký/approval và lịch sử thay đổi thật trong hệ thống quản lý ticket/phê duyệt.

### 15.2. Mẫu runbook hoàn chỉnh cho một triệu chứng

```markdown
# Runbook: orders-api 5xx tăng sau deployment

Owner: SRE Orders (primary), Team Orders (SME)
Severity: SEV-2; raise to SEV-1 if >50% of valid requests fail
Trigger: 5xx error ratio >2% for 10 minutes with traffic floor
Dashboards: <internal Grafana/ARMS link>
Logs/Traces: <restricted SLS/ARMS link>

## Safety
Do not delete RDS data, disable alarms globally, or print credentials.
If a rollback might reverse a database migration, escalate to DBA first.

## First five minutes
1. Acknowledge incident, record UTC time / impacted region.
2. Confirm request rate + error rate + p99 by route and version.
3. Check rollout/Pod Ready/ALB target health; identify recent change.
4. Check DB pool pending, RDS diagnostics, MQ backlog.
5. Notify incident commander if business impact is confirmed.

## Mitigation
If release-induced and schema compatible, revert approved GitOps
commit to previous signed image digest; monitor error rate and business flow.
Otherwise stop rollout / disable flag / escalate with evidence.

## Verify
Test create/read order and downstream processing with safe data.
Confirm p95/p99 and 5xx returned to agreed baseline.
Check no duplicate orders or stuck queue messages.

## Escalation
If unresolved after 15 minutes, page secondary/platform + DBA;
call vendor support with masked diagnostics when relevant.

## Close
Link incident, timeline, mitigation, postmortem and runbook revision.
```

**Tài liệu runbook cần tránh lệnh phá hủy không có guardrail.** Có thể kèm `kubectl get`, truy vấn read-only hoặc thao tác OOS đã được phê duyệt. Lệnh thay đổi traffic, scale xuống 0, restore hoặc xóa dữ liệu phải có precondition/approval, rollback và audit.

### 15.3. Mẫu bảng bằng chứng và quyết định

| ID | Tiêu chí | Trạng thái | Bằng chứng | Owner | Ngày đến hạn |
| --- | --- | --- | --- | --- | --- |
| RDY-01 | On-call alert delivery và escalation PASS | PASS | `INC-TEST-001` | SRE Orders | — |
| RDY-02 | RDS restore trong RTO/RPO | PASS | `DR-TEST-004` | DBA | — |
| RDY-03 | ACK rollback + schema compatibility | PASS | `CHG-TEST-014` | Team Orders | — |
| RDY-04 | MQ backlog alert và playbook | OPEN/P1 | `OPS-024` | SRE Orders | 2026-12-05 |
| RDY-05 | Critical CVE/secret scan | PASS | `SEC-REV-006` | Security | — |

Trong hệ thống thật, trạng thái phải được **liên kết tới artifact và bài kiểm tra có thể kiểm chứng**, không chỉ chữ PASS do người tạo checklist tự đánh dấu.

## 16. Bài thực hành và diễn tập

Các bài thực hành chỉ chạy trên **ACK/RDS/OSS/ApsaraMQ thử nghiệm** có quyền hợp lệ. Không tạo lỗi cố ý trên production, không lộ dữ liệu thật, không tự kích hoạt restore/cắt traffic hoặc thay IAM thực mà chưa có phê duyệt. Kiểm tra phí tài nguyên phát sinh và dọn môi trường lab sau khi hoàn tất.

### Bài A — Viết service catalog và RACI

1. Vẽ đường đi request từ ALB tới Java API, RDS/PolarDB, OSS và ApsaraMQ; đánh dấu region/zone/VPC.
2. Điền bảng catalog (owner, tier, dependencies, SLO, runbooks, links, image digest, data protection).
3. Lập RACI cho incident SEV-1, normal release, DB restore, security incident và quota/budget.
4. Cho một người **không tham gia làm bài** tìm đúng dashboard/logs và chủ sở hữu trong vòng 5 phút; ghi lại thiếu sót.
5. Đảm bảo tài liệu không chứa credentials hoặc dữ liệu khách hàng.

### Bài B — Kiểm chứng alert/on-call

1. Trên môi trường test, cấu hình ARMS/Prometheus alert phù hợp với service demo và on-call schedule giả lập.
2. Tạo một điều kiện test (ví dụ endpoint trả 5xx có kiểm soát) và đo **MTTD** (time to detect), **MTTA** (time to acknowledge).
3. Cố ý để primary không acknowledge trong bài diễn tập; xác minh alert escalation đến secondary theo policy.
4. Tắt điều kiện lỗi, kiểm tra recovery notification và kết thúc incident đúng cách.
5. Nếu cố tình tắt monitoring, xác minh có cảnh báo **mất target/no data**, không cho rằng dashboard trống nghĩa dịch vụ khỏe.

### Bài C — Diễn tập deploy và rollback

1. Build hai image an toàn, tag theo commit và ghi digest trên ACR; tạo manifest staging và service API có business smoke test.
2. Deploy canary version B với đường lỗi có thể bật bằng test config, đo error rate/p99 và business success.
3. Khi vượt rollback trigger, thực thi rollback **qua nguồn GitOps** hoặc quy trình release đã duyệt; kiểm tra Pod imageID và data schema compatibility.
4. Ghi thời gian dừng rollout, thời gian khôi phục SLI và các trường hợp message đã gửi/DB đã commit không được “undo” bằng image.
5. Đánh giá liệu người trực mới có thể xử lý theo runbook mà không cần developer hướng dẫn riêng hay không.

### Bài D — Backup và restore có đo RPO/RTO

1. Tạo vài đơn hàng và object OSS giả có timestamp/checksum, sao lưu RDS/PVC theo môi trường test.
2. Restore RDS vào **instance cô lập** từ backup phù hợp, restore ACK manifests/PVC vào namespace test.
3. Nếu OSS versioning bật, khôi phục một object từ previous version và đo khả năng đọc lại.
4. Kiểm tra order record, attachment, MQ processing, data consistency; đo actual RPO/RTO.
5. Xác định các bước thủ công, quyền thiếu, DB schema/version mismatch hoặc chi phí phát sinh. Không ghi PASS khi chưa xác minh nghiệp vụ.

### Bài E — Game day sự cố ngoài giờ

1. Giả lập lúc 02:00 UTC người dùng báo **đặt hàng treo** dù API HTTP trả `202`. Tạo queue backlog trong môi trường test.
2. Cho người trực kiểm tra API p99, MQ queue age/DLQ, consumer errors, DB locks và recent release.
3. Yêu cầu IC phân loại severity theo tác động **nghiệp vụ**, không chỉ HTTP success.
4. Đề xuất mitigation: tạm giảm nhận đơn, tăng consumer có kiểm soát, pause retry storm, dead-letter/manual reconciliation; không replay bừa gây duplicate.
5. Ghi incident timeline, update stakeholder, các action items và chỉnh sửa runbook dựa trên lỗi diễn tập.

### Tiêu chí nghiệm thu bài thực hành

- [ ] Có service catalog và bản đồ failure domains, đầy đủ owner/RACI/escalation.
- [ ] Có SLO và dashboard với request rate, error, latency, Pod, DB và MQ; người trực tra cứu được.
- [ ] Alert test được nhận bởi đúng người và escalated khi quá hạn; có bằng chứng.
- [ ] Rollback được thực hiện trên staging/prod-like theo đúng source of truth, không làm hỏng dữ liệu/schema.
- [ ] Có restore test với RPO/RTO **đo được** và xác nhận nghiệp vụ sau restore.
- [ ] Có runbook an toàn, rõ quyền, thao tác đầu tiên, lệnh đọc, escalation và tiêu chí đóng.
- [ ] Có review RAM/RBAC/secrets/image digest, capacity/quotas và budget owner.
- [ ] Có quyết định GO/NO-GO hoặc CONDITIONAL GO với risks/owners/approval, không bỏ qua P0 tùy tiện.
- [ ] Người tiếp nhận độc lập thực hiện được ít nhất một scenario mà không được nhắc riêng.
- [ ] Tài nguyên và credentials test được dọn/thu hồi; audit và postmortem có link.

## 17. Câu hỏi tự kiểm tra

1. Vì sao `kubectl rollout status` thành công không đủ chứng minh hệ thống production ready?
2. Bàn giao vận hành và business release acceptance khác nhau thế nào? Ai nên approve từng phần?
3. Một developer nghỉ phép nhưng mọi alert chỉ gửi email người đó: bảng RACI đầy đủ có giải quyết lỗi này chưa?
4. Khi API trả `202` thành công nhưng hàng nghìn đơn chưa xử lý, SLI nào cần có ngoài HTTP availability?
5. SLO 99,9% trên một triệu request cho phép bao nhiêu request xấu? Vì sao không tự đổi số này thành thời gian downtime?
6. Nếu p99 tăng, CPU chỉ 40%, bạn nên xem thêm những bảng điều khiển nào trên ACK/ARMS/RDS?
7. Vì sao P0 “không có bài test restore” không nên trở thành Conditional Go không thời hạn?
8. RTO khác RPO ở đâu? Một backup daily có bảo đảm RPO 15 phút không?
9. ACK Backup Center có thể restore Kubernetes manifests, nhưng vì sao cần kiểm tra RDS/OSS/MQ và network endpoints riêng?
10. Trong GitOps, vì sao dùng `kubectl rollout undo` thủ công có thể không phải rollback bền vững?
11. Tại sao schema migration và event side effects làm rollback khó hơn việc đổi image digest?
12. Nếu alert `up=0` không xuất hiện vì target biến mất khỏi discovery, cần kiểm tra thêm gì?
13. Vì sao không nên cấp `cluster-admin` cho mọi người trực dù có tình huống ứng cứu khẩn cấp?
14. Những thông tin nào cần có trong bản thông báo SEV-1, và vì sao không nên đưa raw logs chứa PII?
15. Hypercare kết thúc sau bảy ngày có đủ chưa? Hãy nêu các tiêu chí dựa trên dữ liệu.
16. Hãy phân biệt runbook hành động an toàn với script tự động restart mọi ECS khi CPU vượt ngưỡng.
17. Một đợt DR restore mất 90 phút trong khi RTO là 60 phút: bạn ghi “PASS” hay “FAIL”, và những việc cần làm gì?
18. Một cảnh báo 5xx đã gửi đến on-call nhưng không có notification recovery: nhóm vận hành phải kiểm tra đâu?
19. Tại sao RDS restore thành công vẫn chưa chứng minh hệ thống đặt hàng đã phục hồi hoàn toàn?
20. Một service có owner, dashboards và backup, nhưng không có người được cấp quyền đọc SLS/ARMS trong ca đêm: readiness bị thiếu ở hạng mục nào?

## 18. Tài liệu tham khảo

Tham khảo các nguồn chính thức theo **edition, region, phiên bản SDK/ACK và thời điểm triển khai**:

1. [Alibaba Cloud ARMS — Application monitoring](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/application/) — application health, trace, JVM, slow SQL và diagnostics.
2. [Alibaba Cloud ARMS — Schedule Management](https://www.alibabacloud.com/help/en/arms/alarm-operation-center/create-scheduling-policies) — on-call schedule và route tới người trực.
3. [Alibaba Cloud ARMS — Notification policies](https://www.alibabacloud.com/help/en/arms/alarm-operation-center/create-and-manage-notification-policies) — matching, silence, grouping và escalation.
4. [Alibaba Cloud SLS — Alert OpsCenter](https://www.alibabacloud.com/help/en/sls/overview-of-alert-opscenter) — incident management và alert routing.
5. [Alibaba Cloud OOS — What is OOS?](https://www.alibabacloud.com/help/en/oos/product-overview/introduction-to-oos) — Operations as Code và tasks/templates.
6. [Alibaba Cloud OOS — Operation Center](https://www.alibabacloud.com/help/en/oos/user-guide/operation-and-maintenance-center/) — OpsItems, triage và trạng thái công việc.
7. [Alibaba Cloud OOS — Monitoring and alerting](https://www.alibabacloud.com/help/en/oos/user-guide/application-management-monitoring-alarm-best-practices) — CloudMonitor application groups và alert.
8. [Alibaba Cloud ACK — Application troubleshooting FAQ](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-applications) — debug Pods/Deployments, events và logs.
9. [Alibaba Cloud ACK — Application backup and restore](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/back-up-and-restore-applications-in-an-ack-cluster) — điều kiện và giới hạn khôi phục.
10. [Alibaba Cloud ACK — Backup Center overview](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/user-guide/backup-center-overview) — YAML/PVC/volume backups, migration và DR.
11. [Alibaba Cloud ACK — Backup Center FAQ](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/user-guide/faq-about-the-backup-center) — restore restrictions và network/SLB.
12. [Alibaba Cloud RDS for MySQL — Restore full data](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-full-data-of-an-apsaradb-rds-for-mysql-instance) — data/log backups và PITR.
13. [Alibaba Cloud OSS — Versioning overview](https://www.alibabacloud.com/help/en/oss/user-guide/overview-78/) — bảo vệ object versions và billing.
14. [Alibaba Cloud OSS — Lifecycle for object versions](https://www.alibabacloud.com/help/en/oss/user-guide/configure-lifecycle-rules-to-manage-object-versions) — retention và permanently deleted versions.
15. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — rolling updates, rollout history và readiness.
16. [Google SRE — Service Level Objectives](https://sre.google/workbook/implementing-slos/) — SLI/SLO, error budget và alerting.
17. [Google SRE — Incident response](https://sre.google/workbook/incident-response/) — incident roles, triage, communication và postmortem.
