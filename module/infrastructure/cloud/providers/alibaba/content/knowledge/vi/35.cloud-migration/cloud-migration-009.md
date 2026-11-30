# Kiểm thử hiệu năng, bảo mật và chi phí sau migration lên Alibaba Cloud

## 1. Mục tiêu bài học và tình huống thực tế

Trong mô-đun **CLOUD_PROVIDERS_ALIBABA**, người học tìm hiểu cách xây dựng và vận hành hệ thống trên Alibaba Cloud từ tài khoản, RAM, VPC, ECS, OSS, cơ sở dữ liệu đến container, serverless, tích hợp sự kiện, giám sát và quản lý chi phí. Chương **Di chuyển hệ thống lên Alibaba Cloud** không kết thúc khi máy ảo khởi động hoặc ứng dụng trả HTTP 200. Sau khi chuyển đổi, hệ thống phải được **nghiệm thu bằng số đo** để biết liệu mục tiêu kinh doanh, độ tin cậy, bảo mật và kinh tế có thực sự đạt được hay không.

Đề bài trực tiếp của bài là **Kiểm thử hiệu năng, bảo mật và chi phí sau migration**. Ba phép kiểm phải cùng dùng **một phạm vi ứng dụng, một thời kỳ quan sát và một tập giả định có thể đối chiếu**. Một deployment chạy nhanh hơn nhưng để lộ RDS ra Internet, hoặc giảm chi phí compute nhưng khiến API 5xx tăng, không phải một cuộc migration thành công.

**Tình huống xuyên suốt:** hệ thống bán hàng `learning-shop` đã di chuyển từ môi trường cũ sang Alibaba Cloud:

- `order-service` Spring Boot chạy trên ECS Auto Scaling hoặc ACK, phía sau Application Load Balancer (ALB).
- ApsaraDB RDS for MySQL lưu đơn hàng, trạng thái thanh toán và transactional outbox.
- OSS lưu hóa đơn, ảnh sản phẩm; có thể dùng CDN để phân phối nội dung.
- RAM/STS và KMS kiểm soát danh tính, API access và mã hóa.
- CloudMonitor, ARMS Application Monitoring, Simple Log Service (SLS) cung cấp quan sát.
- Expenses and Costs cung cấp bảng giá, hóa đơn, Cost Analysis, ngân sách và cost allocation.

### 1.1. Kết quả người học cần đạt

Sau bài học, người học có thể:

1. Xác định **đường cơ sở trước migration** và điều kiện nghiệm thu sau migration, không so sánh hai tập số liệu không tương đương.
2. Thiết kế **smoke, load, stress, spike, soak, failover** và kiểm thử tính đúng đắn dữ liệu; lựa chọn tải theo RPS hoặc concurrent virtual users.
3. Dùng **Performance Testing Service (PTS)** cùng **ARMS, CloudMonitor, RDS diagnostics và SLS** để đo p95/p99, throughput, error rate và xác định điểm nghẽn.
4. Xây dựng ma trận kiểm thử bảo mật trên **RAM, VPC/security groups, ALB/WAF, ECS/ACK, RDS, OSS, KMS, backup** và quyền thực thi của pipeline.
5. Kết hợp **Security Center, Cloud Config, ActionTrail** với thử nghiệm ứng dụng có phạm vi, không suy ra “không có cảnh báo = an toàn”.
6. Phân tích **chi phí trước/sau** có chuẩn hóa theo traffic, số đơn hàng thành công, region và các khoản phí mạng, logs, database, backup, DR.
7. Thiết lập **go/no-go gate**, canary, cảnh báo, rollback và bản báo cáo chứng minh migration thành công hoặc còn rủi ro.

### 1.2. Định nghĩa “xong migration”

Ba cấp độ cần phân biệt:

| Cấp độ | Bằng chứng | Chưa chứng minh |
| --- | --- | --- |
| **Resource ready** | ECS/ACK/RDS/OSS tồn tại, health check cơ bản pass | Hiệu năng giờ cao điểm, quyền tối thiểu, phí |
| **Application functional** | API cơ bản, đơn hàng mẫu và truy xuất hóa đơn hoạt động | Tải peak, lỗi bảo mật, tính nhất quán sau failover |
| **Production accepted** | SLO/performance gates, security review, cost baseline, backup/DR drills và owner ký nhận | Không có nghĩa hệ thống sẽ không bao giờ gặp sự cố |

**Nguyên tắc:** hoạt động nghiệm thu phải ghi được **ai kiểm tra, lúc nào, trên môi trường nào, theo bản release/migration nào, số đo và bằng chứng ra sao**.

## 2. Khung nghiệm thu ba trụ cột

```mermaid
flowchart TD
  Migration["Migration/cutover lên Alibaba Cloud"] --> Freeze["Chốt revision, account/region, baseline và scope"]
  Freeze --> Perf["Performance: PTS + ARMS + CloudMonitor + RDS"]
  Freeze --> Sec["Security: RAM + VPC/WAF + Security Center + Cloud Config"]
  Freeze --> Cost["Cost: Billing Details + Cost Analysis + tags + forecasts"]
  Perf --> Gate{"Acceptance board: mọi gate đạt?"}
  Sec --> Gate
  Cost --> Gate
  Gate -->|"Đạt"| Accept["Go-live accepted + hypercare + ownership"]
  Gate -->|"Lỗi chặn"| Contain["Pause cutover / rollback có kiểm soát / fix forward"]
  Gate -->|"Rủi ro chấp thuận có thời hạn"| Waiver["Waiver có owner, hạn khắc phục, compensating controls"]
  Waiver --> Accept
```

Một **acceptance contract** tốt cần gồm những phần sau.

| Nhóm | Bằng chứng bắt buộc | Ví dụ tiêu chí *giả định* |
| --- | --- | --- |
| Hiệu năng | Throughput, p95/p99, error rate, saturation dưới tải đại diện | Đạt ≥ 200 successful RPS, p95 API đặt hàng ≤ 350 ms, lỗi ứng dụng ≤ 0,5% |
| Khả dụng/khôi phục | Multi-AZ health, backup/restore, RTO/RPO nếu trong scope | Restore test và failover staging thành công |
| Bảo mật | Inventory, IAM, network exposure, encryption, vuln scan, audit | Không còn phát hiện Critical/High **chưa có xử lý/waiver được phê duyệt** |
| Dữ liệu | Row counts/checkpoints, giao dịch nghiệp vụ, object accessibility | Không mất đơn đã được xác nhận; idempotency hoạt động |
| Chi phí | Fully loaded forecast và actual bill, cost per business transaction | Chi phí/đơn thành công không cao hơn giới hạn đã duyệt |
| Vận hành | Dashboards, alerts, on-call, runbook, rollback plan | Owner xác nhận có thể tái hiện và khôi phục |
| Tuân thủ | Residency, retention, logging và controls theo chính sách | Không vi phạm ràng buộc pháp lý đã xác định |

**Các ngưỡng trong bảng là số học tập, không phải SLA do Alibaba Cloud cam kết.** Chọn ngưỡng từ dữ liệu trước migration, SLO đã công bố và mức độ quan trọng của nghiệp vụ. Không nên “điều chỉnh ngưỡng cho pass” sau khi đã biết kết quả.

## 3. Xây đường cơ sở (baseline) có thể so sánh

### 3.1. Baseline trước migration gồm những gì?

Nếu chưa có số đo trước cutover, việc kết luận “nhanh hơn” hay “rẻ hơn” gần như chỉ là cảm giác. Chụp baseline từ môi trường cũ ở **cùng phiên bản ứng dụng hoặc ghi rõ khác biệt**, trong khoảng đại diện đủ dài cho ngày thường, sale peak, batch và deployment.

| Nhóm | Trường nên giữ | Nguồn ví dụ |
| --- | --- | --- |
| Traffic | Requests/s, transactions/s, mix các API, region người dùng | Gateway, ALB cũ, access logs |
| Latency | p50, p95, p99, average, timeout, queue time | APM, distributed tracing |
| Errors | HTTP 4xx/5xx, business failure, retry, timeout | Logs, API monitoring |
| Resource | CPU, RSS/heap, GC, I/O, network, connection count | Host metrics/JVM |
| Database | QPS/TPS, slow SQL, deadlocks, CPU/IOPS, disk, replica lag | DB monitoring |
| Data | Số rows theo bảng, checksum theo range, object count, schema version | SQL, storage inventory |
| Security | Mạng public exposure, tài khoản/quyền, TLS, patch, backup status | CMDB, scanners |
| Cost | Compute, storage, network, DB, logs, license, ops | Invoice/TCO |
| Business | Successful orders, payment success rate, revenue events | Business analytics |

Trước/sau có thể khác về **user geography, data volume, payload size, promotion/campaign, cache warm state và version code**. Báo cáo phải ghi các khác biệt, không trộn tất cả thành một số duy nhất.

### 3.2. Cách so sánh công bằng

Đặt cùng:

1. **Business mix**: tỷ lệ xem catalog, tìm sản phẩm, tạo đơn, thanh toán như lúc production peak.
2. **Dữ liệu**: số rows RDS, index, phân bố khóa, kích thước OSS objects, cache working set gần tương đương.
3. **Mốc tải**: ví dụ đều đo ở 100/150/200 RPS, hoặc ở cùng users concurrency.
4. **Phạm vi đo**: client→DNS/ALB→application→RDS/OSS; nếu môi trường cũ đo từ client mà mới đo nội bộ pod, kết quả không so trực tiếp.
5. **Độ ấm hệ thống**: báo cáo riêng cold start/warm cache, JDBC connection pools và autoscaler steady state.
6. **Time window**: cùng thời lượng, ngày trong tuần hoặc có điều chỉnh theo seasonality.
7. **Chính sách lỗi**: phân biệt “HTTP 200” với giao dịch nghiệp vụ thực sự thành công.

### 3.3. Baseline report mẫu

```yaml
# Mẫu nội bộ phục vụ nghiệm thu; KHÔNG phải định dạng cấu hình Alibaba Cloud.
migration_id: MIG-2026-ALIBABA-009
system: learning-shop
baseline:
  environment: legacy-production
  app_revision: order-service-v1
  window_utc: 2026-11-01T00:00:00Z/2026-11-08T00:00:00Z
target:
  account: "prod-account-placeholder"
  region: "selected-region-id"
  app_revision: order-service-v1
  topology: "ALB + ACK/ECS + RDS MySQL + OSS"
load_model:
  mode: RPS
  successful_rps_target: 200
  duration_minutes: 60
  business_mix:
    browse: 60
    search: 25
    cart: 10
    create_order: 5
gates:
  order_api_p95_ms: 350
  app_error_rate_pct: 0.5
  data_loss: "No confirmed order may disappear"
  unapproved_critical_security_findings: 0
owners:
  performance: "SRE team"
  security: "Security team"
  data: "DBA team"
  finance: "FinOps team"
```

Tên ngày, version, SLO và owner trong YAML là **dữ liệu giả lập** để minh họa sự minh bạch. Những trường này cần được ký duyệt trước test, không để script tự sửa ngưỡng khi kết quả xấu.

## 4. Ma trận kiểm thử sau cutover

Không phải phép thử nào cũng nên chạy trên production. Phân tách môi trường:

| Loại kiểm thử | Nên chạy ở đâu? | Mục tiêu | Rủi ro cần kiểm |
| --- | --- | --- | --- |
| Smoke & synthetic business test | Production với dữ liệu thử hợp lệ, giới hạn | Xác nhận luồng chính hoạt động | Tạo đơn/charge giả và event side effects |
| Performance baseline | Staging tương đương production; production có approval | So tốc độ từng API | Test không đại diện nếu dữ liệu nhỏ |
| Load test | Dedicated/perf environment; prod khi đã được duyệt | Đạt tải mục tiêu ổn định | Tắc DB, hàng đợi, WAF/rate-limit |
| Stress/capacity limit | Staging cô lập | Tìm điểm bão hòa và cơ chế hồi phục | Làm đứt dịch vụ nếu trên prod |
| Spike test | Staging hoặc production có guardrails | Khả năng hấp thụ burst | Scale chậm, cold start, connection storm |
| Soak/endurance | Staging/perf window dài | Memory leak, GC, connection leak | Tốn chi phí và log trong nhiều giờ |
| Failover/chaos | Staging/DR drill có kế hoạch | Phục hồi sau lỗi AZ/instance/dependency | Split-brain hoặc mất dữ liệu nếu thao tác production |
| Security scanning/DAST | Staging có quyền, prod scan an toàn giới hạn | Tìm misconfig và lỗ hổng | Intrusive scan, false positive, ghi log/traffic lớn |
| Restore/data consistency | Restore vào tài nguyên cô lập | Chứng minh dữ liệu và RTO/RPO | Ghi đè database production nếu thao tác sai |
| Cost review | Actual billing + forecast sau migration | Unit economics, bill anomalies | Dữ liệu hóa đơn có độ trễ |

Từng test cần **test owner, start/end time, allowed target IDs, data-safety policy, stop conditions, expected load và rollback**. Không cho phép một performance test ngẫu nhiên nhắm vào website thật ngoài scope.

## 5. Kiểm thử hiệu năng: lựa chọn loại tải phù hợp

### 5.1. Ba thành phần cần đo cùng lúc

**Application-level:** request throughput, p95/p99 latency, application errors, thread pool/GC và queue backlog.

**Platform-level:** ECS/ACK/SAE/FC instances, CPU/memory, network, ALB target health, scaling time, RDS CPU/IOPS/slow SQL, OSS latency.

**Business-level:** số đơn đã lưu đúng, payment idempotency, thời gian hoàn thành checkout, lỗi trả kết quả sai nhưng HTTP 200.

Một test đạt 200 RPS với 0 lỗi HTTP nhưng **bỏ qua bước ghi DB hoặc xử lý bất đồng bộ** không chứng minh checkout production đạt mục tiêu.

### 5.2. Những loại tải cần phân biệt

| Test | Biểu diễn tải | Cần xem |
| --- | --- | --- |
| **Baseline** | Một API riêng ở tải thấp và vừa | Chi phí mỗi request, latency theo endpoint |
| **Mixed load** | Mô hình nghiệp vụ nhiều API theo tỷ lệ thật | Capacity ứng dụng dưới workload tương tự thực |
| **Stress** | Tăng tải vượt capacity | Điểm gãy, backpressure, bảo vệ DB, graceful errors |
| **Spike** | Tăng nhanh từ baseline lên peak | Autoscaler reaction, cold start, queueing |
| **Soak** | Tải ổn định nhiều giờ | Heap/GC, memory leak, connection leak, disk/log growth |
| **Failover** | Giết pod, rút ECS/ALB target, mô phỏng AZ fail | Error budget và khả năng hồi phục |
| **Data-heavy** | Bảng/OSS gần production size, key distribution realistic | Slow SQL, N+1 queries, throughput theo kích thước payload |

Nên chạy **từ ít rủi ro tới nhiều rủi ro** và chặn nếu hệ thống đã vượt error budget. Tài liệu PTS 3.0 khuyến nghị mixed transaction load/stability ở tỷ lệ nghiệp vụ thực, đồng thời yêu cầu xác định ngưỡng trước khi bắt đầu.

## 6. Dùng Performance Testing Service (PTS)

### 6.1. RPS mode và VU/concurrency mode

Theo hướng dẫn PTS 3.0 (cập nhật 03/2026):

- **RPS mode** là mô hình **open workload**: công cụ cố phát request theo tốc độ dự kiến bất kể response time. Phù hợp API Internet mà số người dùng đến không tự giảm khi hệ thống chậm.
- **VU mode** là mô hình **closed workload**: cố định số người dùng ảo; mỗi người thường chờ response/think time trước bước tiếp theo. Nếu hệ thống chậm, lượng request phát ra có thể **tự giảm**, vô tình che vấn đề tải quá mức.
- PTS có session chaining, parameterized data và ramp-up; phải đảm bảo các luồng test hợp lệ với business funnel.

Ví dụ giả định traffic peak tổng **200 RPS**:

| API | Tỷ lệ | RPS test | Bất biến nghiệp vụ |
| --- | ---: | ---: | --- |
| `GET /products` | 60% | 120 | Kết quả đúng SKU, không trả cache stale ngoài policy |
| `GET /search` | 25% | 50 | Query kết quả đúng/đủ, không 500 |
| `POST /cart` | 10% | 20 | Cart update đúng, không ghi trùng ngoài yêu cầu |
| `POST /orders` | 5% | 10 | Có đơn/idempotency key duy nhất, RDS commit |
| **Tổng** | **100%** | **200** | Test đúng tỷ lệ luồng |

Bài này dùng các API/tỷ lệ **tự đặt**, không phải PTS preset. Khi kiểm thử **session checkout nhiều bước**, không thể tùy ý phát `POST /orders` mà thiếu auth/cart hợp lệ; dùng PTS business sessions, token/session variables và test data phù hợp.

### 6.2. Quy trình tạo PTS scenario

1. Xác định endpoint của **môi trường được phép** và boundary: ALB/CNAME domain, WAF policies, rate-limit và loại dữ liệu.
2. Tạo PTS scenario với các API/business sessions, auth test accounts, input parameterization và correlation IDs.
3. Chọn **RPS mode** nếu cần mô phỏng arrival rate cố định; **VU mode** nếu mô phỏng một số người dùng có hành vi tuần tự.
4. Đặt ramp-up ví dụ 50 → 100 → 150 → 200 RPS, mỗi mức có warm-up và measurement window.
5. Đặt **stop conditions**: lỗi/timeout cao, CPU/IOPS vượt an toàn, RDS connections cạn, queue tăng không phục hồi.
6. Chạy thử **một user / một flow** để xác minh script và test data; nếu API thực sự gửi email/hóa đơn, chặn side effects sang hệ thống thật.
7. Chạy test chính, lưu PTS report ID, start/end UTC, version, output p95/p99/TPS, error details và server metrics.
8. So sánh với cùng load ở baseline; phân tích bottlenecks trước khi tăng giới hạn.

**An toàn:** PTS là công cụ tạo lưu lượng có thể gây gián đoạn. Chỉ chạy trên hạ tầng bạn sở hữu hoặc có quyền kiểm thử, theo cửa sổ được phê duyệt; ưu tiên môi trường staging và dữ liệu giả.

### 6.3. Ví dụ test plan (không phải PTS YAML import)

```yaml
# Đây là mô tả kế hoạch cho người kiểm thử, không phải cấu hình PTS.
plan: post-migration-checkout
environment: staging
mode: RPS
stages:
  - {name: warmup, target_rps: 50, duration_min: 10}
  - {name: baseline, target_rps: 100, duration_min: 15}
  - {name: normal_peak, target_rps: 200, duration_min: 30}
  - {name: cooldown, target_rps: 50, duration_min: 5}
stop_conditions:
  app_5xx_pct: 2
  db_free_connections_min: 20
  disk_free_pct_min: 15
  unexpected_real_payment: true
record:
  - p95_latency_by_api
  - p99_latency_by_api
  - successful_business_transactions
  - ALB_target_health
  - RDS_CPU_IOPS_and_lock_wait
  - JVM_heap_GC_and_connection_pool
```

Giá trị stop conditions là **minh họa cần hiệu chỉnh**. Điều kiện về RDS connections/disk cần tính theo engine, instance class, workload và người quản trị phê duyệt, không lấy mặc định cho mọi ứng dụng.

### 6.4. Tính concurrency và cảnh báo về mô hình tải

Từ Little's Law, ở trạng thái tương đối ổn định:

```text
Average concurrency ≈ Arrival rate (requests/s) × Mean response time (s)

Ví dụ:
  200 requests/s × 0.2 s/request = 40 in-flight requests
```

**40 in-flight không có nghĩa 40 vCPU hoặc 40 pods.** Một request có thể chủ yếu chờ RDS/OSS; số thread, virtual thread, connection pool và CPU time/request phải đo riêng. Khi response time tăng, ở RPS mode PTS có thể tạo thêm VUs để giữ tốc độ, dẫn tới tải dồn, nên thiết lập ngưỡng dừng.

### 6.5. Kết quả PTS cần xem gì?

Không kết luận chỉ bằng một con số average latency. Lưu:

- Requested RPS và **achieved RPS**, successful RPS, business TPS.
- p50/p95/p99 response time **từng API**, latency end-to-end user journey.
- HTTP 4xx/5xx, timeouts, validation/business errors, retry rate.
- CPU, memory, GC, RDS QPS/slow queries, ALB backend errors.
- Autoscale latency, maximum replicas/nodes và thời gian scale-in.
- Top error samples đã che thông tin nhạy cảm.
- Dấu vết môi trường: region, instance class, JVM version, schema/index, app image digest.

Nếu tool gửi 200 RPS nhưng backend chỉ xử lý thành công 150 RPS, phải báo **thành công 150 RPS** và loại lỗi, không gọi kết quả “đạt 200 RPS”.

## 7. Quan sát hiệu năng bằng ARMS, CloudMonitor, SLS và RDS

### 7.1. Chức năng từng lớp

| Công cụ | Thông tin chính | Dùng để tìm |
| --- | --- | --- |
| **ARMS Application Monitoring** | Request count, latency p90/p99, error count, traces, slow transactions, JVM/GC | Chậm ở controller, HTTP client, SQL hay dependency |
| **CloudMonitor** | CPU, memory/IO, network, load balancer, RDS và hạ tầng | Bão hòa ở ECS/ALB/DB/storage |
| **SLS** | Structured logs, access logs, exceptions, query/report | Lỗi theo releaseId/traceId, 4xx/5xx, audit |
| **PTS report** | Throughput/latency/error từ phía load generator | Có phát được tải và hoàn thành giao dịch không |
| **RDS diagnostics / slow SQL** | Query latency, locks, CPU/IOPS, connections | Index thiếu, lock contention, pool starvation |
| **ACK metrics (nếu có)** | Pod restarts, OOM, HPA/node scaling, allocatable | Pod healthy, quota, scheduler/auto-scaler |
| **Business dashboard** | Orders completed, payment success, invoice availability | HTTP 200 nhưng không có kết quả nghiệp vụ |

Theo tài liệu ARMS cập nhật 08/2026, Application Overview hiển thị request count, error count, average/p90/p99 latency và instance-level insight khi agent/probe được tích hợp. **Phải cài ARMS agent hoặc OpenTelemetry integration phù hợp trước khi chờ có traces**; không có dữ liệu chưa chắc nghĩa là app không có lỗi.

### 7.2. Spring Boot instrumentation có kiểm soát

Để kiểm tra Kubernetes readiness/liveness, có thể dùng Spring Boot Actuator:

```yaml
# application.yml minh họa; bảo vệ /actuator bằng network/RBAC.
management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info
spring:
  datasource:
    url: ${SHOP_DB_JDBC_URL}
    username: ${SHOP_DB_USER}
    password: ${SHOP_DB_PASSWORD}
  lifecycle:
    timeout-per-shutdown-phase: 30s
server:
  shutdown: graceful
```

**Không public** `/actuator/env`, `/actuator/configprops`, `/actuator/heapdump` hoặc debug endpoints để phục vụ phép đo. Actuator readiness pass không thay thế synthetic checkout; nó chứng minh một phần trạng thái ứng dụng, không chứng minh transaction đã commit và hóa đơn xuất đúng.

Với ARMS Java Agent/SDK, giữ **trace ID** chạy qua HTTP→JDBC→OSS/queue, sample có giới hạn để tránh tăng chi phí telemetry và tải hệ thống. Nếu không có phân quyền xem traces hoặc dữ liệu chứa PII, cần mask/redact phù hợp.

### 7.3. Chẩn đoán sau migration theo đường đi request

```mermaid
flowchart LR
  PTS["PTS / Synthetic traffic"] --> ALB["ALB / WAF"]
  ALB --> APP["Spring Boot / ACK/ECS"]
  APP --> RDS[("RDS MySQL")]
  APP --> OSS[("OSS objects")]
  APP --> MQ["Event/queue"]
  APP -. "traces" .-> ARMS["ARMS"]
  ALB -. "metrics" .-> CMS["CloudMonitor"]
  RDS -. "SQL/IOPS/locks" .-> CMS
  APP -. "logs" .-> SLS["SLS"]
```

Ví dụ p95 tăng từ 180 ms lên 420 ms sau migration. Kiểm tra theo thứ tự:

1. PTS generator có gửi cùng mix, RPS và địa lý chưa?
2. ALB có tăng 502/504 hay backend connection errors không?
3. ARMS traces cho thấy tăng thời gian `orderService.create()` hay **JDBC spans**?
4. RDS CPU/IOPS hoặc slow SQL/lock waits tăng không? Có thiếu index do migration schema?
5. App có CPU throttle, GC pause, thiếu RDS connections hoặc JVM memory limit sai không?
6. Network RTT từ app đến RDS có tăng vì **khác region/VPC** hoặc đi qua NAT công khai không?
7. Có retry/backoff tạo vòng lặp làm mỗi request thực tế gọi DB nhiều lần không?

Không “mua thêm ECS” trước khi biết điểm nghẽn. Nếu bottleneck là RDS locks, tăng số pods có thể làm tình hình tệ hơn.

## 8. Hiệu năng lớp compute, container và autoscaling

### 8.1. ECS / Auto Scaling

Kiểm tra instance family, vCPU/memory, CPU credits của các loại burstable (nếu dùng), disk throughput/IOPS, ENI bandwidth và placement qua AZ. Nếu app mới có ít CPU hơn môi trường cũ, phải kiểm soát sự thay đổi đó khi so benchmark.

Chạy:

- **Steady test** để biết throughput mỗi ECS instance.
- **Scale-out test** để đo số phút từ alarm/metric vượt ngưỡng đến backend mới healthy.
- **Instance failure test** để xác minh ALB loại unhealthy target, requests retry an toàn.
- **Scale-in test** để chứng minh graceful shutdown và session/connection draining.

Auto Scaling **không đảm bảo cấp instance ngay** nếu account quota hoặc capacity AZ bị giới hạn; giữ headroom cho peak và một AZ mất khả dụng.

### 8.2. ACK / container workloads

Đối với Java trên ACK:

- So `requests`/`limits` với CPU/memory thực và JVM heap/native memory.
- Quan sát `OOMKilled`, container restart count, CPU throttling, pod eviction và node memory pressure.
- Xem HPA target metric, node autoscaler timing, image pull latency và PodDisruptionBudget.
- Trải replicas qua AZ bằng topology spread/anti-affinity theo capacity thật.
- Đảm bảo ALB backend/Ingress readiness phù hợp, không gửi traffic đến pod mới khi còn warm-up.
- Kiểm tra scheduling và namespace ResourceQuota, đặc biệt sau migration nhiều services vào cùng cluster.

Lưu ý: HPA tăng pods **không tự đồng nghĩa** tăng số worker nodes nếu node pool hết chỗ; cũng không chứng minh RDS đủ connection capacity.

### 8.3. SAE, FC hoặc serverless container

Nếu ứng dụng được replatform:

- **SAE**: đo số app instances, startup time, min/max scaling, RDS connection count và PaaS ingress.
- **Function Compute**: đo cold starts, active/idle duration, concurrency, retries, OSS/EventBridge triggers và giới hạn runtime.
- **ECI/ACS**: đo pod creation/pending/image pull time, số pods billable, disk/CPU/memory actual provisioned.
- Đặt tiêu chí **cost–performance**, ví dụ cost per successful 1.000 orders dưới ngưỡng khi p95 đã đạt; không chỉ chọn rẻ nhất khi latency hỏng.

Các sản phẩm có mô hình tính phí khác nhau; không dùng cùng một đơn giá vCPU-hour để kết luận mọi nền tảng.

## 9. Kiểm thử RDS, dữ liệu, OSS và network sau migration

### 9.1. Đúng dữ liệu trước rồi mới benchmark

Đối với migration DB bằng DTS hoặc phương pháp khác:

1. Xác định **thời điểm cutover** và checkpoint/watermark cuối của đồng bộ.
2. So các bảng trọng yếu bằng row counts, totals/checksum theo range, schema version/index và khóa chính.
3. So business invariants như `paid_orders ≤ placed_orders`, tiền thanh toán khớp trạng thái, outbox không mất event.
4. Kiểm tra identity/sequence, timezone/collation/charset, `AUTO_INCREMENT`, triggers, stored procedures và privileges.
5. Kiểm tra app không còn viết vào nguồn cũ sau cutover; tránh **split-brain**.
6. Kiểm tra retries/idempotency khi request mất kết nối ở ranh giới migration.

**Ví dụ SQL chỉ đọc trong môi trường lab**, các bảng/fields là giả định:

```sql
-- Giả định schema shopdb và bảng orders có trường id, status, total_amount.
SELECT COUNT(*) AS order_count
FROM shopdb.orders;

SELECT status,
       COUNT(*) AS count_by_status,
       SUM(total_amount) AS amount_by_status
FROM shopdb.orders
GROUP BY status;

-- Xem index metadata, tránh quét hàng triệu dòng khi không cần.
SELECT INDEX_NAME, COLUMN_NAME, SEQ_IN_INDEX
FROM information_schema.STATISTICS
WHERE TABLE_SCHEMA = 'shopdb'
  AND TABLE_NAME = 'orders'
ORDER BY INDEX_NAME, SEQ_IN_INDEX;
```

Các phép `COUNT(*)`/`GROUP BY` trên bảng lớn vẫn có thể gây tải I/O; chạy ngoài giờ hoặc theo primary-key partitions và so dữ liệu **ở cùng mốc logic**. Đừng so source lúc 10:00 với destination lúc 10:05 đang nhận ghi rồi kết luận “lệch dữ liệu”.

### 9.2. Đo DB dưới tải thật

Theo dõi:

- RDS CPU, memory, storage IOPS/latency, free disk và network.
- Connection utilization: `max_connections`, pool active/idle/wait, refused connections.
- Slow SQL/Top SQL, missing indexes, execution plans, full table scan.
- Lock wait, deadlocks, long-running transactions, binlog/replica lag.
- Backup window và khả năng PITR sau cutover.
- RDS Multi-zone failover/reconnect khi có yêu cầu HA trong scope.

Một lý do phổ biến của performance regression: ứng dụng đã chuyển sang ECS/ACK ở region B nhưng vẫn truy vấn **database ở region A**, làm tăng RTT theo mỗi SQL. Sửa network topology hoặc data placement trước khi chỉ tăng CPU.

### 9.3. OSS và dữ liệu phi cấu trúc

Sau chuyển tệp từ file system cũ sang OSS:

- Đối chiếu số objects, size, checksum/hash (theo khả năng API và multipart), metadata, content type, encoding và quyền đọc.
- Kiểm thử **403 vs 404**, expired signed URL, CORS, bucket policy, server-side encryption và download range.
- Đo latency GET/PUT/HEAD, hiệu năng với small/large objects, multipart upload và throughput.
- Nếu dùng CDN, so cache-hit/cache-miss, latency địa lý và hiệu quả TTL.
- Kiểm tra object lớp Archive/Cold Archive/Deep Cold Archive có thể cần restore trước khi truy xuất; đừng tính chúng như Standard latency.
- Nếu dùng OSS CRR, kiểm tra replication lag và delete propagation; bản sao mới nhất **không thay backup lịch sử**.

### 9.4. Network path và bảo vệ ingress

Đo tối thiểu các đường:

```text
Client/HCMC ----TLS----> ALB/region target ----> Spring Boot ----> RDS
                                             └----> OSS
Spring Boot ----private endpoint----> SLS/ARMS/other cloud APIs
Container image pull ----> ACR / registry endpoint
Outbound third party ----> NAT/EIP/CDT
```

Với mỗi đường đo DNS lookup, TLS handshake, round-trip time, TCP connection reuse, transfer rate, packet loss và timeout. Nếu một service dùng private endpoint, đảm bảo VPC route/security groups chính xác, không lộ database/OSS sang Internet chỉ để “sửa lỗi kết nối”.

## 10. Khung kiểm thử bảo mật sau migration

### 10.1. Vì sao bảo mật cần test lại?

Migration thường thay đổi:

- Mô hình identity: từ service account hoặc user local thành **RAM users, roles, STS**.
- Network boundary: VPC, vSwitch, SG, NAT, ALB, EIP, WAF.
- Data security: từ encryption cũ thành OSS SSE/RDS TDE/ECS encrypted disks và **KMS key policies**.
- Execution: ECS, containers, SAE, FC, CI/CD roles.
- Observability: logs, ActionTrail, security audit và retention.
- Backup/DR: vùng lưu, principal có quyền xóa hoặc khôi phục.

Một cấu hình hợp lệ trước migration có thể thiếu an toàn sau khi lên cloud. Ví dụ database cũ chỉ có private LAN nhưng RDS mới được bật public endpoint; endpoint làm ứng dụng “kết nối được” không chứng minh nó an toàn.

### 10.2. Threat model và kiểm thử theo lớp

| Lớp | Tình huống đe dọa | Kiểm thử/đối chứng |
| --- | --- | --- |
| Identity & control plane | Admin token bị lộ, RAM permission rộng | Least privilege, MFA/STS, ActionTrail, break-glass |
| Internet ingress | WAF rule thiếu, SQLi/XSS, open admin endpoint | WAF coverage, TLS, API authorization, DAST có giới hạn |
| VPC networking | RDS/Redis/SSH public, SG `0.0.0.0/0` | Inventory EIP/public exposure, SG/route/NACL review |
| Host/containers | Lỗ hổng image/OS, privileged pod, root container | Security Center, image scan, Pod Security |
| Data | OSS public ACL, thiếu encryption, DB grants rộng | Bucket/RDS policy, KMS permissions, DB account audit |
| Secrets | Password trong Git/log/ENV public | Secret scanning, rotation, runtime access controls |
| Supply chain | CI role có quyền prod tràn lan, image không pin | Signed/digest images, build provenance, approval |
| Backup | Principal app có thể xóa cả backup và KMS key | Restore drill, immutability/retention, separation of duties |
| Audit | Thiếu data-event logging, SLS retention ngắn | ActionTrail trail/OSS data events, alerts và restore logs |

## 11. RAM, STS, network boundary và least privilege

### 11.1. IAM review có chứng cứ

Kiểm tra:

1. **Root/primary account** không được dùng làm credentials của ứng dụng, runner hoặc developer.
2. RAM users cho người thật áp MFA và quyền theo role; workload dùng RAM role/STS khi khả năng sản phẩm cho phép.
3. Tách **dev/staging/prod** bằng account/resource group/role và policy boundaries phù hợp.
4. ECS instance roles, ACK service accounts/RRSA và function execution roles được cấp đúng API permissions.
5. RDS application user chỉ có DML cần thiết; **migration runner/DBA role** mới có DDL.
6. Terraform/ROS/GitOps pipeline role không tự có AdministratorAccess production nếu không cần.
7. RAM policy không chứa wildcard `Action:*` và `Resource:*` nếu có thể hạ quyền theo API/resource scope.
8. Cơ chế break-glass có phê duyệt, lưu audit và thu hồi quyền sau sự cố.

**Kiểm thử âm (negative testing)** rất quan trọng: thử bằng role staging gọi API mutate resource production hoặc thử đọc OSS bucket ngoài scope; kết quả mong đợi là **AccessDenied**. Không thực hiện API delete thật để thử xem có quyền hay không; dùng policy simulation hoặc safe dry run khi hỗ trợ.

### 11.2. VPC/SG/ALB/WAF kiểm tra gì?

**Network acceptance matrix** mẫu:

| Nguồn | Đích | Cổng | Phải cho phép? |
| --- | --- | --- | --- |
| Internet | ALB public HTTPS | 443 | Có, theo domain/WAF policy |
| Internet | ECS SSH 22 | 22 | Không công khai; dùng Bastion/VPN/Cloud Assistant |
| Internet | RDS MySQL | 3306 | Không |
| ALB backend | Spring Boot pods/ECS | App port | Có, chỉ source/target cần thiết |
| Spring Boot | RDS private endpoint | 3306/TLS | Có, đúng VPC/allowlist |
| Spring Boot | OSS API | HTTPS 443 | Có, qua endpoint phù hợp |
| CI/CD runner | Prod DB DDL | 3306 | Chỉ migrator role và cửa sổ phê duyệt |
| Public | Actuator debug/heapdump | App admin path | Không |
| ACK workload | Kubernetes API | Control port | Theo cluster RBAC và network policy |

Không khẳng định mọi tình huống dùng cùng cổng/endpoint; ví dụ private DNS, service mesh và TLS backend có thể thay đổi. Review toàn bộ network và IAM **trên đúng account/region production**, không chỉ staging.

**WAF**: xác nhận protected hostname/ALB backend và rule set ở region mới, đặt mode monitoring/defense theo chiến lược, kiểm tra false positives bằng traffic nghiệp vụ hợp lệ và kiểm tra detection của request thử được phê duyệt. Không đổi từ monitor sang block toàn production mà chưa kiểm tra rule impact.

### 11.3. DAST có điều kiện

Có thể dùng OWASP ZAP/Burp hoặc DAST scanner **trong phạm vi staging/được ủy quyền**, rate-limited và không chứa dữ liệu khách hàng thật. Tập trung:

- Broken object level authorization (BOLA): user A không thể lấy order của user B.
- Authentication/session handling, password reset và token expiry.
- XSS, SQL injection, path traversal và SSRF theo mức độ an toàn đã định.
- Security headers, TLS protocol/cert chain và redirects.
- File upload/download restrictions, content type, signed URL expiry.
- Rate limits và brute-force protection không làm chặn người dùng hợp lệ.

**Không tự động chạy destructive fuzzing, password spraying hoặc DoS trên production.** Security test phải có kế hoạch, owner, backup/rollback và cơ chế dừng.

## 12. Mã hóa, dữ liệu và khả năng khôi phục

### 12.1. Encryption controls

- **OSS:** xác nhận bucket/object private, bucket policies, encryption SSE-OSS/SSE-KMS theo chính sách, HTTPS-only, versioning/lifecycle và audit truy cập khi cần.
- **RDS:** xác nhận private endpoint/allowlist, TLS ở client, TDE/disk encryption nếu hỗ trợ/được yêu cầu, DB audit và backup/log backup.
- **ECS/ESSD:** kiểm tra encrypted disks/snapshots, RAM role và KMS key policy.
- **KMS:** key còn Enabled, key lifecycle và người có quyền ScheduleDeletion, backup/DR site có thể giải mã theo chính sách.
- **Secrets:** mật khẩu RDS/OSS access keys không hardcode trong config image; có rotation/revocation và least privilege.
- **Data residency:** xác nhận region lưu dữ liệu, backup/cross-region replication phù hợp pháp lý.

Một checkbox “Encryption enabled” chưa đủ: **restore backup mã hóa** phải có quyền decrypt và key còn hoạt động. Tài sản lưu tại OSS Standard/IA/Archive có cơ chế truy cập/khôi phục khác nhau.

### 12.2. Backup/PITR restore test

Sau migration phải thử ít nhất:

1. RDS data/log backup và PITR thuộc recovery window, nếu engine/edition hỗ trợ.
2. Restore vào **instance mới cô lập**, kiểm tra schema, row count, ứng dụng đọc được dữ liệu.
3. Khôi phục object OSS từ version/backup trước lỗi xóa, kiểm tra checksum và ACL.
4. ECS snapshot → disk mới hoặc instance clone test; kiểm tra dữ liệu guest filesystem.
5. IAM/secret/KMS và VPC network để chạy app với data restored.
6. Ghi RPO/RTO đo thực tế và các bước cần thiết để reconcile giao dịch mới.

Replica hay OSS CRR **không thay backup lịch sử**: lỗi `DROP TABLE`, ghi dữ liệu sai hoặc xóa object có thể lan sang replica/đích.

## 13. Security Center, Cloud Config, ActionTrail và audit

### 13.1. Security Center

**Security Center** có vulnerability management, baseline risk checks và khả năng quét host/container tùy **edition, license và CSPM quota**. Tài liệu cập nhật 09–10/2026 lưu ý phạm vi baseline check khác nhau giữa editions.

Sau migration:

- Inventory các ECS/servers đang được agent/quản lý; đừng kết luận host không có lỗ hổng khi nó **chưa được onboard**.
- Chạy vulnerability scan có phạm vi được phép; phân loại Critical/High theo **khả năng khai thác và exposure**.
- Kiểm tra baseline về OS accounts, weak passwords, SSH, firewall, database/middleware.
- Đối với container, kiểm tra image/base OS, privileged/root, capabilities, mount secrets và pod configs theo công cụ được cấp.
- Lập remediation ticket với owner, deadline, compensating controls và re-scan evidence.

Không auto-fix mọi cảnh báo trên production: một số security hardening có thể phá đường kết nối hoặc ứng dụng legacy; phải thử staging và có rollback.

### 13.2. Cloud Config

**Cloud Config** theo dõi cấu hình tài nguyên được hỗ trợ, đánh giá tuân thủ với rule templates, custom rules hoặc compliance packages. Ví dụ controls:

- Security groups không mở RDS/SSH public.
- OSS bucket private/encrypted/HTTPS-only theo policy.
- ECS disks mã hóa và backup/snapshot policy phù hợp.
- RDS không mở internet tràn lan và có backup/TLS theo yêu cầu.
- RAM policies không quá rộng, resource có tagging/ownership.

Theo tài liệu 06/2026, Cloud Config có độ trễ phát hiện thay đổi theo chu kỳ; thay đổi ngắn có thể không được ghi đầy đủ, nên không dùng nó làm **cơ chế duy nhất để phát hiện mọi cuộc tấn công**. Kết quả **Compliant** cũng không chứng minh code ứng dụng không có SQL injection.

### 13.3. ActionTrail và dữ liệu audit

Theo tài liệu ActionTrail cập nhật 06/2026:

- Management events (ví dụ tạo/sửa/xóa ECS, SG, RDS, RAM) mặc định có lịch sử tra cứu **90 ngày**.
- **Data events** như truy cập OSS object **không được thu thập mặc định**; muốn audit theo loại data event, phải cấu hình trail và đích SLS/OSS phù hợp.
- Nếu cần retention dài hơn, cấu hình event delivery tới SLS/OSS, phân quyền và lifecycle riêng.

Kiểm tra xem audit thực sự ghi được:

1. Ai đã sửa SG/WAF policy sau migration?
2. Ai sửa RAM role của ứng dụng?
3. Ai tạo/xóa snapshot/backup?
4. Ai đọc/xóa object nhạy cảm, nếu loại data event đã được bật?
5. Có phát cảnh báo khi KMS key bị disable/scheduled deletion?

**Audit event retention và billing** phải là một phần kế hoạch bảo mật và chi phí. Không log plaintext customer PII hoặc secrets để “dễ điều tra”.

## 14. Thử nghiệm bảo mật ứng dụng và chuỗi cung ứng

### 14.1. Các kiểm thử Spring Boot API bắt buộc

| Phép kiểm | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| Authorization | User A gọi `GET /orders/{id-of-B}` | 403/404 phù hợp, không lộ dữ liệu |
| Session/token | Token hết hạn, token sửa payload | Bị từ chối, audit không lộ token |
| Input validation | Số lượng âm, tên quá dài, JSON malformed | 4xx có kiểm soát, không 500 |
| Idempotency | `POST /orders` lặp cùng key | Một order hợp lệ, không double charge |
| Error handling | DB timeout/OSS 503 | Retry có giới hạn, không lộ stacktrace/secrets |
| Rate limiting | Burst ngoài quota hợp lệ | 429/chính sách phù hợp, không collapse DB |
| TLS | Hết hạn cert, HTTP redirect, weak protocols | HTTPS theo policy, cert chain hợp lệ |
| Actuator | Truy cập `/actuator/env` từ Internet | Bị chặn |
| File object | Signed URL expiry, CORS, authorization | Không đọc invoice khác owner |
| Outbound | SSRF thử bằng URL nội bộ nhạy cảm | Egress/URL validation chặn theo thiết kế |

Những kết quả 403/404/429 là **kỳ vọng theo contract**; không đánh đồng 4xx cố ý với lỗi ứng dụng trong báo cáo load test. Ghi riêng **error_rate_system** và **business_rejection_rate**.

### 14.2. Container/IaC/GitOps

Khi chuyển sang ACK:

- Scan dependencies và container images trong CI; pin base image/digest, quản lý SBOM khi phù hợp.
- Kiểm tra image registry authentication, pull permissions theo namespace.
- Không dùng privileged pods, hostNetwork/hostPath hay root user nếu không cần.
- Kiểm tra Kubernetes RBAC, service accounts, NetworkPolicy, ingress, Secrets và admission policy.
- Review manifests/Terraform/ROS trước khi áp; Cloud Config dùng cho kiểm tra drift tài nguyên.
- Chặn promote nếu image có lỗ hổng nghiêm trọng chưa được xử lý/waiver.
- Chỉ cho CI/CD role sản xuất có quyền tối thiểu, yêu cầu approval với network/security policy change.

Một production deployment “thành công” nhưng image chưa qua scanning hoặc CI runner giữ key admin dài hạn không đạt security gate.

### 14.3. Thiết kế phát hiện false positives

Cloud security tools có thể báo một cổng mở đúng theo nghiệp vụ hoặc flag một package chưa thực sự reachable. Quy trình triage:

1. Xác minh asset và scope, không bỏ qua vì “chắc false positive”.
2. Kiểm tra impact, exposure, exploitability và business need.
3. Ghi evidence/exception owner, hạn hết hạn, compensating control và ngày recheck.
4. Cập nhật rule/policy theo chuẩn, không chỉ xóa cảnh báo.
5. Re-scan để chứng minh thay đổi hoặc chấp thuận rủi ro có kiểm soát.

## 15. Ước lượng và đo **chi phí thực** sau migration

### 15.1. Tách ba góc nhìn

- **Compute-only:** ECS/ACK nodes, SAE instances, FC invocations/CU, ECI/ACS pod seconds.
- **Fully loaded cloud bill:** compute + ALB/NAT/EIP/CDT + RDS + OSS + NAS/disks/backups + ACR + SLS/ARMS + KMS/WAF + DR region.
- **Total Cost of Ownership (TCO):** fully loaded bill + vận hành, licenses, support, on-call, migration amortization, vận hành bảo mật và DR drills.

Không so **compute-only cloud** với **total data-center TCO** khi không ghi rõ phạm vi. Và cũng không so một tháng sau migration có đợt sale với tháng trước migration bình thường rồi kết luận chắc chắn cấu hình cloud đắt hơn.

### 15.2. Chi phí chuẩn hóa theo kết quả nghiệp vụ

Một phép so sánh minh họa:

| Chỉ số | Legacy (trước) | Alibaba Cloud (sau) |
| --- | ---: | ---: |
| Fully loaded operational cost/tháng | USD 600 | USD 750 |
| Đơn hàng thành công/tháng | 100.000 | 150.000 |
| Chi phí/đơn thành công | **USD 0,0060** | **USD 0,0050** |
| Tổng phí tuyệt đối | Baseline | **Tăng 25%** |
| Chi phí/đơn | Baseline | **Giảm 16,7%** |

Cách tính:

```text
Unit cost trước = $600 / 100,000 = $0.0060 / successful order
Unit cost sau   = $750 / 150,000 = $0.0050 / successful order

Raw cost delta  = ($750 - $600) / $600 = +25%
Unit cost delta = ($0.0050 - $0.0060) / $0.0060 ≈ -16.7%
```

**Các số đều là giả định.** Tổng phí tăng không nhất thiết là thất bại nếu số đơn tăng nhanh hơn; nhưng cũng cần xét **gross margin/order, SLO và tỷ lệ lỗi**, không chỉ giá mỗi đơn.

Nếu số đơn thành công giảm do lỗi sau migration, unit cost có thể tăng mạnh dù compute bill không đổi. Do đó kết hợp tài chính và dữ liệu nghiệp vụ.

### 15.3. Cost delta theo từng sản phẩm

| Nhóm phí | Trước migration | Sau migration (ví dụ nguồn phí) | Câu hỏi điều tra |
| --- | --- | --- | --- |
| Compute | VM bare metal/license hoặc cloud cũ | ECS node-hours, SAE, FC CU, ACK fees | Node count/sizing có hợp lý? |
| Database | DB license/server | RDS compute/storage/backup/read replicas | Replica nào thêm cho HA? |
| Storage | NAS/SAN/local disk | OSS storage/requests, ESSD/NAS snapshots | Có bản copy/version thừa? |
| Networking | MPLS/load balancer | ALB LCUs, EIP, NAT, CDT, inter-region transfer | Có hairpin/egress không cần thiết? |
| Observability | App log server/APM | SLS ingest/index/retention, ARMS traces | Log volume tăng do debug? |
| Security | Firewall, endpoint protection | WAF, Security Center, KMS, Cloud Config-related usage | Chính sách và edition đủ chưa? |
| DR/Backup | Offsite tape/storage | RDS backup, OSS replication, second region | RPO/RTO đã được thử chưa? |
| CI/CD | Build servers/tools | ACR, runners, GitOps controllers | Deploy/canary giữ tài nguyên quá lâu? |

**Không bỏ** phí trial/credit trước đây; phải ghi riêng discount, savings plans, subscription amortization và resource plan để tránh nhầm số tiền đã trả trước với mức tiêu thụ thực.

### 15.4. Từ forecast sang hóa đơn

Theo **Expenses and Costs – Cost Analysis** cập nhật 09/2026:

- Cost Analysis lấy dữ liệu từ bill đã chốt và có **độ trễ**; không phải realtime.
- Có thể lọc theo account, product, region, tag, billing item, instance và thời kỳ.
- Cost Analysis không bao gồm mọi khoản chưa được xuất hóa đơn trong kỳ; tổng chi phí hiện tại có thể thay đổi khi finalized.
- Các loại cost allocation/tags chỉ xuất hiện khi đã bật và dữ liệu bill mới được ghi nhận.
- Budget forecast là tham khảo; **Budget Management alert không phải hard spending cap**.

**Chu kỳ kiểm soát:**

1. **Trước cutover:** forecast TCO 30 ngày, assumptions và plan/discount.
2. **T+1/T+2:** kiểm tra bills hiện có, peak resource usage, khoản phí bất thường; chấp nhận dữ liệu có độ trễ.
3. **T+7:** so normalized cost per successful order, đối chiếu product/billing items.
4. **T+30:** kết luận sau ít nhất một chu kỳ đại diện, điều chỉnh theo seasonality và campaign.
5. **Cuối kỳ:** dùng finalized bill/export để reconciliation tài chính, ghi variance với forecast.

Không dừng production chỉ vì dashboard chưa cập nhật ngay sau một thay đổi — xác minh usage và quyền trước.

### 15.5. Cost allocation tags

Ví dụ taxonomy:

```text
project       = learning-shop
environment   = prod | staging | dev
service       = order-service | invoice-generator
team          = commerce | platform
cost-center   = cc-ops-01
migration-id  = MIG-2026-ALIBABA-009
owner         = commerce-sre
lifecycle     = persistent | temporary
```

Trong Expenses and Costs, **bật các tag keys làm cost allocation tags**; theo tài liệu 09/2026, dữ liệu bill phát hành **trước khi bật key** không được tái phân bổ hồi tố. Chi phí chung (ALB, NAT, shared ACK cluster, RDS) cần quy tắc phân bổ rõ, không chỉ gắn tag vào app pod rồi coi đã đủ TCO.

### 15.6. Dự toán theo thời gian và chuẩn hóa

```text
Estimated_monthly_cloud_cost =
  Σ_hour(node_count_h × price_per_node_hour)
+ Σ_hour(cluster/control_plane_charges_h)
+ Σ_hour(service_instance_resource_seconds_h × unit_price)
+ RDS + OSS + ALB + NAT + CDT
+ backups + observability + security + DR

Cost_per_successful_order =
  relevant_fully_loaded_operational_cost
  / count(orders successfully committed and confirmed)

Performance_per_cost =
  successful_transactions_per_second
  / total_incremental_compute_and_platform_cost_per_second
```

Ghi assumptions: region/zone, billing period, reserved/subscription rates, storage class, traffic mix, price changes, taxes và discount; không cộng hai lần egress của cùng lưu lượng.

## 16. Hóa đơn bất thường: chẩn đoán theo loại tài nguyên

### 16.1. Compute

- **ACK/ECS:** HPA giảm pods nhưng ECS nodes còn; tính node-hours tiếp tục.
- **SAE:** min instances giữ chạy suốt tháng, không phải mọi Java microservice đều scale-to-zero.
- **FC:** invocation retries, provisioned/minimum instances, cold/warm activity và log volume tăng.
- **ECI/ACS:** pod billable time, Pending/image pull, tài nguyên được provisioned/rounded chứ không phải CPU usage.
- **Blue/green/canary:** hai versions chạy cùng lúc lâu hơn dự kiến.
- **DR warm standby:** resource vùng B phát sinh phí dù không nhận khách hàng.

### 16.2. Network và storage

- NAT Gateway và CDT egress tăng do app gọi API Internet hay kéo image công khai.
- ALB/NLB LCU tăng vì connection/traffic pattern, không chỉ request count.
- RDS cross-region sync/backup copy và OSS CRR tạo storage và transfer charges.
- OSS versioning/lifecycle giữ nhiều versions, backup/snapshot retention chưa dọn.
- SLS ingest/retention/index và ARMS tracing sampling tăng quá mức.
- RDS class tăng do connection storms hoặc SQL regression sau cutover.

### 16.3. Mẫu RCA chi phí

```text
Event: Chi phí tăng từ forecast $600 -> actual $900 (giả định)
Thời điểm: 48 giờ sau migration
Billable item thay đổi lớn:
  + ACK ECS worker nodes: $150
  + NAT outbound traffic: $90
  + SLS ingest: $60

Nguyên nhân:
  - HPA đã giảm pods, Cluster Autoscaler chưa giảm 2 nodes do PDB
  - Image pull từ registry public qua NAT trong mỗi deployment
  - Debug logs vẫn bật sau soak test

Hành động:
  - Điều chỉnh PDB/autoscaler trong giới hạn HA; xác minh nodes được release
  - Dùng registry/private endpoint phù hợp
  - Đặt retention và logging level; giữ audit logs cần thiết
  - Quan sát 7 ngày, xác minh actual bill giảm chứ không chỉ resource count
```

Đây là ví dụ **suy luận**, không phải sự kiện/giá thật. Đừng đưa ra giải pháp giảm tài nguyên nếu nó khiến pod không còn khả năng chịu lỗi AZ.

## 17. Bộ go/no-go sau migration và quyền quyết định

### 17.1. Màu trạng thái và hành động

| Trạng thái | Điều kiện | Quyết định |
| --- | --- | --- |
| **Pass** | Tất cả blocking gates đạt, không còn rủi ro không chấp thuận | Hoàn tất cutover, chuyển sang hypercare |
| **Pass with waiver** | Có issue không chặn, owner/compensating control/deadline rõ | Chấp thuận có điều kiện và theo dõi |
| **Hold** | Kết quả chưa đủ, metric chưa ổn định, chưa có bill data | Không mở rộng traffic; thu thập thêm bằng chứng |
| **Fail** | Lỗi dữ liệu, vi phạm security critical, p95/error không đạt, backup không restore | Tạm dừng hoặc rollback/forward fix theo runbook |

Cần người có thẩm quyền ở **SRE/Application, Security, DBA/Data và FinOps** cùng ký nhận phần tương ứng. Một nhóm không được tự công bố thành công chỉ vì “hệ thống chạy trên cloud rồi”.

### 17.2. Ma trận trigger xử lý sự cố

| Điều kiện | Ví dụ giả định | Hành động an toàn |
| --- | --- | --- |
| API 5xx tăng mạnh | > 2% trong 5 phút dưới load thực | Tạm dừng traffic expansion, xem ARMS/ALB/RDS, rollback app tương thích |
| p95 tăng ngoài budget | > 350 ms ở 200 RPS (baseline đã chốt) | Điều tra DB/network/GC, không vội scale vô hạn |
| Data mismatch | Đơn đã confirmed nhưng không tồn tại trên RDS mới | **Block write path**, kiểm tra source/destination, reconcile |
| RDS public exposure | 3306 mở Internet không có phê duyệt | Contain ở SG/endpoint, xác minh không gián đoạn app |
| Critical vulnerability exploitable | Host/image/app bị phơi nhiễm thực | Chặn go-live hoặc risk acceptance theo thẩm quyền |
| Backup restore fail | KMS key/permission thiếu | Không ký nghiệm thu data recovery |
| Billing forecast vượt trần | Fully loaded cost/đơn vượt ngưỡng | RCA tài chính, không tắt production máy móc |
| Monitoring mất dữ liệu | ARMS/SLS không thấy traces/alarms | Hold nếu không thể chứng minh gate performance/security |

**Rollback không đồng nghĩa database auto-rollback.** Sau cutover có giao dịch mới vào RDS/OSS, việc đổi DNS về môi trường cũ có thể làm mất đơn hoặc tạo split-brain. Phải phân biệt **application rollback** với **data cutback**, có fencing writers và reconciliation.

### 17.3. Các bước rollback/cutback có kiểm soát

1. Ghi incident timestamp, last good point, migration revision và dữ liệu đã nhận từ người dùng.
2. Dừng promotion/CI/CD/GitOps auto-sync tiếp tục đẩy thay đổi.
3. Nếu lỗi chỉ thuộc app và schema tương thích, rollback image/manifests bằng canary.
4. Nếu cần chuyển traffic về hệ cũ, **fence writers trên hệ mới** và chọn authoritative data; không chạy đồng thời hai writable databases.
5. Đồng bộ/reconcile giao dịch mới, events và OSS object changes theo runbook đã kiểm thử.
6. Kiểm tra API 5xx, successful orders, payment idempotency và dữ liệu hóa đơn.
7. Ghi RTO/RPO thực, cost impact và bài học; quay lại go/no-go sau khi fix.

## 18. Hypercare 72 giờ, 7 ngày và 30 ngày

Một lần test load/snapshot tại T0 chưa đủ chứng minh hệ thống ổn trong chu kỳ hoạt động. **Hypercare** là giai đoạn giám sát tăng cường có trách nhiệm rõ:

| Mốc gợi ý | Nội dung trọng tâm | Kết quả |
| --- | --- | --- |
| **T0–2 giờ** | Smoke, error spikes, DB connections, IAM/network gates | Cutover an toàn |
| **T0–24 giờ** | Traffic peak thực, logs/traces, batch đầu tiên, backups | Không còn lỗi ẩn ngay sau cutover |
| **T+72 giờ** | Pattern theo ngày, autoscaling, queue backlog, DAST/baseline remediation | Các vấn đề chính có owner |
| **T+7 ngày** | So sánh normalized performance/cost, security re-scan, restore drill | Chấp thuận ban đầu có căn cứ |
| **T+30 ngày** | Một chu kỳ bill/traffic, unit cost, DR/SLO review | Báo cáo sau migration tổng kết |

Thời hạn là **gợi ý học tập**; hệ thống có monthly batch hoặc peak theo quý phải theo dõi dài hơn. Giao on-call trực, on-call escalation và kinh phí cho logs/traces trong giai đoạn hypercare.

### 18.1. Dashboard mẫu

```text
Migration SLO Dashboard
  Traffic:
    RPS total, successful orders, payment success, geo latency
  Performance:
    p50/p95/p99 per endpoint, 4xx/5xx, timeouts, trace errors
  Platform:
    ECS/ACK/SAE/FC utilization, scaling time, ALB healthy targets
  Data:
    RDS CPU/IOPS/lag, locks, connection saturation, backup age
  Security:
    Security Center critical/high findings, Cloud Config compliance,
    ActionTrail alerts, WAF blocks vs false positives
  FinOps:
    actual vs budget, forecast monthly, cost per successful order,
    NAT/CDT, OSS, RDS, SLS/ARMS breakdown
  Recovery:
    last restore test result, RTO/RPO measured, on-call owner
```

Có dashboard nhưng không ai chịu trách nhiệm và không có ngưỡng/hành động thì giá trị vận hành rất thấp. Mỗi biểu đồ phải có **owner và cảnh báo hoặc chu kỳ review**.

## 19. Bài thực hành tổng hợp: nghiệm thu learning-shop

### 19.1. Chuẩn bị lab

Dùng **tài nguyên staging/test thuộc quyền quản lý**, không dùng thông tin khách hàng thật:

- `order-service` Spring Boot phiên bản đã migrate chạy trên 2 ECS instances hoặc 2–4 pods ACK, phía sau ALB.
- RDS MySQL staging có dữ liệu đơn hàng giả, schema và indexes tương đương workload.
- OSS bucket private có file hóa đơn giả.
- ARMS agent/probe hoặc OpenTelemetry instrumentation, CloudMonitor metrics, SLS logs hoạt động.
- PTS được phép tạo load vào endpoint staging; Security Center/Cloud Config/ActionTrail sẵn sàng theo edition.
- Chi phí giả lập hoặc billing account được phép xem (không cần phát sinh tiền để tính bài toán).

### 19.2. Bài A – Baseline và smoke test

1. Ghi revision, image digest, account/region và tài nguyên hiện tại.
2. Lập baseline cũ: throughput, p95/p99, error rate, CPU/RDS và business transactions.
3. Tạo một đơn hàng giả bằng API, đọc lại, kiểm tra row RDS, xác minh file OSS test.
4. Kiểm thử token của hai tài khoản khác nhau; user A không đọc order của B.
5. Chốt acceptance gates trong báo cáo mẫu, đánh dấu giả định rõ ràng.

**Bằng chứng:** test IDs, timestamps UTC, API status/body đã che PII, số đơn thực sự commit.

### 19.3. Bài B – PTS performance test

1. Tạo test plan tải theo RPS từ mục 6, cho `order-service` và APIs hỗ trợ.
2. Warm-up, đo 50/100/150/200 RPS; nếu xuất hiện lỗi/đạt stop condition thì **ngừng**.
3. Ghi PTS report, achieved vs requested RPS, p95/p99, failed calls.
4. Đối chiếu ARMS traces, JVM heap/GC, CloudMonitor ALB/ECS, RDS metrics.
5. Chỉ rõ bottleneck đầu tiên và đề xuất **một** thay đổi có thể đo (index, pool, node sizing).
6. Lặp lại test **cùng plan** để chứng minh cải thiện hoặc rollback thay đổi nếu xấu.

**Bằng chứng:** trước/sau ở cùng RPS, cùng dữ liệu, cùng request mix và log không chứa secrets.

### 19.4. Bài C – Security review

1. Kiểm tra SG/ALB: RDS 3306 không mở Internet, app backend chỉ nhận request từ nguồn được phép.
2. Thử truy cập `/actuator/env` từ nguồn không được ủy quyền; phải bị chặn.
3. Thử truy cập order của user khác bằng một tài khoản test; API không trả dữ liệu.
4. Kiểm tra OSS bucket privacy, HTTPS, encryption policy và signed URL expiry.
5. Security Center: ghi số vulnerabilities/baseline risks theo edition, owner và remediation.
6. Cloud Config: bật phù hợp các rules về SG/RDS/OSS, ghi kết quả và giới hạn detection.
7. ActionTrail: xác nhận management events và cấu hình data events khi scope yêu cầu.
8. Thử restore backup vào môi trường cô lập và xác minh key/permission.
9. Tổng hợp Critical/High đã xử lý, còn mở và waiver có hạn.

**Bằng chứng:** ảnh/exports của console hoặc event IDs có timestamp, loại finding, resource ID, owner và remediation evidence (không công khai secrets).

### 19.5. Bài D – Chi phí

Giả định đầy đủ bảng:

| Hạng mục | Chi phí tháng ước tính USD | Cách lấy |
| --- | ---: | --- |
| ECS/ACK compute + management | 220 | Node hours/cluster |
| RDS compute/storage | 170 | Instance/storage |
| ALB/NAT/CDT | 80 | LCU/data transfer |
| OSS/storage/requests | 30 | Class/requests |
| SLS/ARMS/monitoring | 50 | Ingest/traces |
| Backup/security/DR allocation | 50 | Retention/standby |
| **Tổng giả định** | **600** | Fully loaded minh họa |

Đây là **giả định USD không gắn với giá hiện hành**, để học tính toán. Giả sử có **100.000 đơn hàng thành công**:

```text
Fully loaded cost/order = $600 / 100,000 = $0.006
Forecast nếu volume tăng lên 150,000 đơn
và tổng phí tăng thành $750:
  Cost/order = $750 / 150,000 = $0.005
  Unit cost delta = -16.7%
```

Yêu cầu học viên thực hiện:

1. Phân bổ phí shared ALB/RDS/NAT cho `order-service` và `invoice-generator` theo quy tắc công khai.
2. So compute-only và fully loaded.
3. Tạo base/peak/DR scenarios có số instances khác nhau; ước lượng incremental costs.
4. Đặt Cost Allocation Tags, budget và cảnh báo nếu có tài khoản lab được phép.
5. Sau khi có Bill Details, ghi estimate-to-actual variance và lý do; **không khẳng định Cost Analysis realtime**.

### 19.6. Bài E – Go/no-go và postmortem giả lập

Giả sử kết quả (dữ liệu học tập):

| Gate | Kỳ vọng | Kết quả mô phỏng | Trạng thái |
| --- | --- | --- | --- |
| API successful RPS | ≥ 200 | 205 | Pass |
| `POST /orders` p95 | ≤ 350 ms | 415 ms | **Fail** |
| Error rate | ≤ 0,5% | 0,3% | Pass |
| RDS exposure | Không public | Chỉ private endpoint | Pass |
| Critical security findings | 0 chưa xử lý/waiver | 1 finding Critical chưa phân loại | **Fail/Hold** |
| Backup restore | Pass | Chưa chạy | **Hold** |
| Cost/order | ≤ USD 0,006 (minh họa) | USD 0,005 | Pass |

**Quyết định đúng:** **không kết luận migration đã hoàn tất** chỉ vì cost/order tốt và tổng RPS đạt. Cần sửa latency p95, triage finding và thực hiện restore test; sau đó chạy nghiệm thu lại. Nếu có nguy cơ dữ liệu/khả năng khai thác đang phơi nhiễm, áp containment và phương án rollback/forward fix theo thẩm quyền.

### 19.7. Tiêu chí chấm bài

| Năng lực | Bằng chứng đạt |
| --- | --- |
| Baseline | Cùng traffic mix và tải; có version/schema/data volume |
| PTS | Chọn đúng RPS/VU, có load plan, achieved TPS và stop conditions |
| Telemetry | Đối chiếu ít nhất PTS + ARMS + một hạ tầng metric |
| RDS/OSS | Có kiểm tra dữ liệu, latency, quyền và backup |
| Security | RAM/SG/OSS/KMS, scan, Cloud Config và ActionTrail được phân biệt |
| Cost | Có fully loaded forecast, actual-vs-estimate, unit economics |
| Governance | Owner, evidence, waiver và escalation |
| Rollback | Nhận thức application rollback khác database cutback |
| Kết luận | Có go/no-go dựa trên ngưỡng trước test, không suy đoán |
| An toàn | Không stress/scan tài nguyên ngoài phạm vi được phép |

### 19.8. Câu hỏi tự kiểm tra

1. Vì sao HTTP 200 và ECS `Running` không chứng minh migration thành công?
2. Có thể so p95 của môi trường cũ đo tại client với p95 môi trường mới đo trong pod không?
3. Trong PTS, RPS mode và VU mode khác nhau về cách phản ứng khi response time tăng?
4. Vì sao achieved RPS và successful business TPS phải báo riêng?
5. Bài stress test nên chạy ở đâu và cần những stop conditions nào?
6. Với Spring Boot, vì sao tăng pods có thể khiến lỗi RDS connection tăng?
7. Phân biệt CloudMonitor CPU metric và ARMS JDBC span trong truy tìm p95 regression.
8. Vì sao Cloud Config Compliant không chứng minh không có SQL injection?
9. ActionTrail có thu thập OSS data events mặc định không?
10. Khi Security Center không báo vulnerability, cần kiểm điều kiện onboarding/license nào?
11. Vì sao một OSS object `403` có thể là lỗi bucket policy, KMS key hoặc signed URL, không nhất thiết thiếu object?
12. Khi restore RDS PITR về thời điểm cũ, làm sao tránh mất những đơn hợp lệ được tạo sau đó?
13. Có thể dùng `cost/order` để chứng minh hiệu quả dù tổng bill tăng không? Cần điều kiện gì?
14. Vì sao không so compute-only ở một nền tảng với fully loaded ở nền tảng khác?
15. Cost Allocation Tags bật sau khi đã phát hành bill có phân bổ lại hóa đơn cũ không?
16. Budget alert có thay thế hard cost quota không?
17. Việc giảm HPA replicas có làm chi phí ECS nodes ngay lập tức giảm không?
18. Khi nào cần rollback application và khi nào cần data reconciliation/cutback?
19. Một finding Critical chưa được triage có thể cho Go-live không và ai có quyền quyết định?
20. Vì sao cần theo dõi ít nhất một chu kỳ chi phí thực và traffic peak sau migration?

## 20. Những sai lầm thường gặp

**Sai lầm 1 – Chạy app trả 200 là ký nghiệm thu.** Bỏ qua traffic peak, security boundary, tính toàn vẹn dữ liệu và chi phí.

**Sai lầm 2 – Đo tải mới bằng plan khác traffic cũ.** Mix API, cache, dữ liệu và địa lý khác làm so sánh vô nghĩa.

**Sai lầm 3 – Dùng VU cố định cho traffic Internet không kiểm soát.** Backend chậm có thể làm RPS phát ra giảm, che vấn đề; dùng RPS model khi phù hợp.

**Sai lầm 4 – Chỉ xem average latency.** p95/p99, timeout và business failures mới cho thấy trải nghiệm xấu của nhóm người dùng.

**Sai lầm 5 – Gửi stress test lên production không có phê duyệt.** Có thể gây downtime thật, tăng chi phí và side effects. Luôn scope, guardrail và stop.

**Sai lầm 6 – Đổ lỗi cho ECS CPU khi p95 SQL tăng.** Dùng traces + DB metrics để xác định nguyên nhân trước khi scale.

**Sai lầm 7 – Dùng RDS công khai để sửa nhanh connection error.** Lỗ hổng mạng không chấp nhận được; sửa VPC, SG, endpoint và role.

**Sai lầm 8 – Security Center/Cloud Config không cảnh báo nghĩa là an toàn.** Chúng cần scope, license/agent/rules phù hợp và không thay app security testing.

**Sai lầm 9 – Cho rằng ActionTrail tự lưu mọi data-plane event.** Data events không được bật mặc định; cần cấu hình riêng nếu phải audit OSS reads/writes.

**Sai lầm 10 – Bật encryption rồi xóa KMS key.** Không có key/permission giải mã thì backup/dữ liệu mã hóa có thể không sử dụng được.

**Sai lầm 11 – Coi replica là backup.** Lỗi logic/xóa nhầm có thể lan sang đích, cần PITR/retention độc lập.

**Sai lầm 12 – So tổng bill hai tháng không cùng số đơn.** Dùng normalized cost per successful outcome, traffic/seasonality và cùng phạm vi phí.

**Sai lầm 13 – Chỉ cộng tiền ECS/FC, bỏ NAT/CDT/RDS/SLS/backup.** Mô hình fully loaded phải đủ các dịch vụ phụ.

**Sai lầm 14 – Xem Budget Management là hard spending cap.** Billing và alert có độ trễ, phải kết hợp ownership, policy và quota hợp lý.

**Sai lầm 15 – Hạ requests/limits quá thấp để tiết kiệm.** OOM/CPU throttling làm SLO và tỉ lệ đơn thành công giảm; unit cost có thể tăng.

**Sai lầm 16 – Đổi DNS về hệ cũ mà không reconcile dữ liệu.** Có thể tạo hai nguồn ghi và làm mất giao dịch sau cutover.

**Sai lầm 17 – Waiver không có owner/hạn.** Một ngoại lệ bảo mật hoặc SLO kéo dài vô hạn làm biến dạng acceptance contract.

**Sai lầm 18 – Không có hypercare.** Memory leak, batch mỗi đêm, bill mới và security drift thường chỉ lộ sau nhiều ngày.

## 21. Tài liệu tham khảo chính thức Alibaba Cloud

Trước khi áp dụng, xác minh phiên bản sản phẩm, edition, region, hướng dẫn console và chính sách giá mới nhất. Các liên kết sau dùng để kiểm tra tính năng tại thời điểm triển khai:

1. [PTS 3.0 – Technical guide for performance testing](https://www.alibabacloud.com/help/en/pts/performance-test-pts-3-0/product-overview/technical-guide-for-performance-testing) – môi trường test, mô hình RPS/VU, mixed business sessions và metrics.
2. [PTS – RPS and virtual user load modes](https://www.alibabacloud.com/help/en/pts/performance-test-pts-3-0/user-guide/pressure-model) – open/closed load và cách chọn target.
3. [PTS – Product overview](https://www.alibabacloud.com/help/en/pts/performance-test-pts-3-0/product-overview/pts-3-0-overview) – khả năng stress test, reports và JMeter.
4. [ARMS Application Monitoring – Application Overview](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/new-application-overview) – request count, errors, latency, instance metrics.
5. [ARMS – Application topology and analysis](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/application-overview) – slow SQL, GC, app events và dependencies.
6. [Security Center – Baseline check overview](https://www.alibabacloud.com/help/en/security-center/user-guide/baseline-check/) – OS, database, middleware và edition restrictions.
7. [Security Center – Manage vulnerabilities](https://www.alibabacloud.com/help/en/security-center/user-guide/view-and-handle-vulnerabilities) – vulnerability triage và remediation.
8. [Security Center – Security check](https://www.alibabacloud.com/help/en/security-center/use-the-security-check-feature) – host scan và yêu cầu edition.
9. [Cloud Config – What is Cloud Config](https://www.alibabacloud.com/help/en/cloud-config/latest/what-is-cloud-config) – configuration change, compliance và remediation.
10. [Cloud Config – Rule definition and triggers](https://www.alibabacloud.com/help/en/cloud-config/latest/rule-definition-and-implementation) – rules và limitations.
11. [Cloud Config – Compliance packages](https://www.alibabacloud.com/help/en/cloud-config/latest/compliance-packages-overview) – network/data security templates.
12. [ActionTrail – What is ActionTrail](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail) – 90-day management events, data events/trails.
13. [Expenses and Costs – Cost Analysis](https://www.alibabacloud.com/help/en/user-center/cost-analysis/) – data lag, cost dimensions và forecast.
14. [Expenses and Costs – Cost Allocation Tags](https://www.alibabacloud.com/help/en/user-center/cost-label) – cách enable và thời điểm bill được phân bổ.
15. [Expenses and Costs – Budget Management](https://www.alibabacloud.com/help/en/user-center/how-to-manage-a-budget) – alert actual/forecast, estimate-to-actual.
16. [Expenses and Costs – Cost Details](https://www.alibabacloud.com/help/en/user-center/cost-breakdown) – amortized charges, subscription và thời điểm dữ liệu được finalized.
17. [Expenses and Costs – Financial units/cost centers](https://www.alibabacloud.com/help/en/user-center/cost-center-1) – phân bổ shared costs cho đội/dự án.
18. [Resource Management – Use tags to allocate costs](https://www.alibabacloud.com/help/en/resource-management/tag/use-cases/use-tags-to-allocate-costs) – tagging và owner mapping.
19. [Spring Boot – Actuator endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) – probes và bảo vệ endpoints.
20. [Spring Boot – Kubernetes probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes) – liveness/readiness khi chạy container.

**Thông điệp kết thúc:** **migration được nghiệm thu bằng bằng chứng, không bằng cảm giác**. Một hệ thống tốt sau khi chuyển lên Alibaba Cloud phải phục vụ đúng nghiệp vụ ở tải dự kiến, không mở rộng bề mặt tấn công vượt chính sách, có khả năng khôi phục và có chi phí minh bạch theo kết quả kinh doanh. Hãy thiết kế performance, security và cost gates cùng lúc; nếu một gate chặn chưa đạt, không đánh đổi nó bằng hai gate còn lại.

