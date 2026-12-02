# Runbook vận hành theo cảnh báo và loại sự cố

Khi hệ thống chạy trên Alibaba Cloud, một lỗi người dùng nhìn thấy có thể bắt nguồn từ nhiều lớp: Application Load Balancer (ALB) không còn backend lành mạnh, pod Spring Boot trên Container Service for Kubernetes (ACK) bị `CrashLoopBackOff`, ECS hết dung lượng đĩa, ApsaraDB RDS quá tải, chính sách RAM/OSS bị thay đổi hoặc pipeline giám sát không còn gửi dữ liệu. Các cảnh báo có thể xuất hiện đồng thời, lặp lại và mang mức độ nghiêm trọng khác nhau. Đội trực vận hành cần một **runbook** để biết *bước nào phải làm ngay, phải kiểm tra ở đâu, khi nào được thay đổi production và điều kiện nào xác nhận đã khôi phục*.

Trong module `CLOUD_PROVIDERS_ALIBABA`, chương **Vận hành và quản lý thay đổi**, bài này xây dựng một bộ runbook cho các ứng dụng Java/Spring Boot triển khai trên ECS/ACK, sử dụng VPC, ALB, OSS, RDS, hàng đợi và các dịch vụ quan sát của Alibaba Cloud. Runbook phải đảm bảo an toàn, độ sẵn sàng, khả năng mở rộng, truy vết sự cố và kiểm soát chi phí.

**Runbook** là hướng dẫn thao tác có thể thực thi và kiểm tra bằng bằng chứng. **Alert** là tín hiệu từ hệ thống giám sát; **incident** là sự kiện thực sự hoặc có khả năng ảnh hưởng đáng kể đến người dùng, dữ liệu, an toàn hoặc mục tiêu dịch vụ. Một alert có thể chưa phải incident; nhiều alert có thể quy về một incident duy nhất.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Thiết kế runbook theo **mức độ ảnh hưởng và loại sự cố**, liên kết với CloudMonitor, ARMS, SLS và các dịch vụ nghiệp vụ.
2. Phân loại SEV và xử lý alert dựa trên **tín hiệu người dùng, mức ảnh hưởng, thời gian kéo dài và độ tin cậy của dữ liệu**.
3. Tổ chức ca trực, xác minh cảnh báo, giảm thiểu an toàn, ghi timeline, điều phối leo thang và giao tiếp khi có incident.
4. Thực thi runbook cho ALB/HTTP, ACK, ECS, RDS, OSS/RAM, hạ tầng mạng, Security Center, backlog message, pipeline telemetry và chi phí.
5. Định nghĩa **rollback, điều kiện dừng, hậu kiểm, change freeze** và báo cáo sau sự cố, tránh hành động tự động gây thiệt hại.

## 1. Hệ thống mẫu và các đường quan sát

Giả sử hệ thống bán hàng `shop-platform` có các dịch vụ `gateway`, `order-service` và `payment-service` trên ACK. Job nhập liệu chạy trên ECS; dữ liệu đơn hàng lưu ở ApsaraDB RDS for MySQL; OSS lưu artifact và hóa đơn; một số tác vụ xử lý qua ApsaraMQ for RocketMQ. Người dùng đi từ DNS đến ALB và các backend. Observability trải qua CloudMonitor, Application Real-Time Monitoring Service (ARMS), Simple Log Service (SLS) và Security Center.

~~~mermaid
flowchart LR
  U[Người dùng] --> A[ALB]
  A --> B[ACK: gateway / Spring Boot]
  B --> C[order-service]
  C --> R[(RDS MySQL)]
  C --> O[(OSS)]
  C --> M[[RocketMQ]]
  M --> W[ECS / Worker]
  CM[CloudMonitor] -. Metrics + Events .-> A
  CM -. Metrics .-> W
  T[ARMS] -. APM / Trace .-> B
  T -. Latency / Error .-> C
  S[SLS] -. Logs .-> C
  S -. Logs .-> W
  SEC[Security Center] -. Security Alerts .-> W
  CM --> N[Alert routing / on-call]
  T --> N
  S --> N
  SEC --> N
~~~

Không nên định nghĩa mức nghiêm trọng chỉ dựa trên CPU hoặc số lượng log lỗi. Ví dụ, CPU ECS 95% có thể bình thường khi một job batch dự kiến hoàn thành đúng thời gian; còn error rate nhỏ nhưng ảnh hưởng toàn bộ thanh toán có thể là SEV1. Khi cảnh báo đến, luôn đối chiếu với **SLI/SLO và luồng người dùng quan trọng**.

### 1.1. Nguồn tín hiệu phù hợp

| Nguồn | Loại tín hiệu | Câu hỏi đầu tiên |
|---|---|---|
| **CloudMonitor** | CPU, bộ nhớ/đĩa nếu đã cài agent cần thiết, network, resource metrics, system events, API quota hoặc cảnh báo tài nguyên. | Resource nào và region nào? Có ảnh hưởng request hoặc node khác không? |
| **ARMS Application Monitoring / Prometheus** | Throughput, error rate, p95/p99 latency, traces, dependency/SQL, JVM, application alerts. | Luồng người dùng nào đang thất bại? Có thay đổi deploy hay dependency chậm? |
| **SLS** | Access/application logs, error patterns, alert rules và incident/notification policy. | Bằng chứng lỗi thực tế? Có request ID/trace ID không? |
| **ACK** | Pod state, failed scheduling, restart/OOM, node readiness, deployment, events. | Lỗi tại pod, node, image, cấu hình hay phụ thuộc ngoài cụm? |
| **ALB** | Backend health, HTTP 5xx, request count, connection, latency. | Lỗi từ ALB hay response của backend? |
| **RDS** | CPU, connections, storage, slow SQL, lock/deadlock, replication/availability. | Tăng tải thật, truy vấn xấu, kết nối rò rỉ hay sự kiện dịch vụ? |
| **OSS/RAM** | 403, permission policy, bucket ACL, key/STS failure, API access. | Cần quyền nào, ai bị ảnh hưởng, thay đổi quyền vừa xảy ra? |
| **Security Center / ActionTrail** | Threat alerts, AccessKey leak, API/RAM changes, suspicious login. | Có nguy cơ bảo mật/dữ liệu? Có cần cô lập ngay không? |
| **Billing/Quota Center** | Chi phí, tài nguyên mới, quota exhaustion. | Có tăng chi phí do sự cố hay automation bị lặp không? |

Các màn hình và tên tính năng có thể khác giữa **CloudMonitor 1.0 và 2.0**, hoặc theo quyền/region. Cấu hình alarm thực tế phải bám theo loại metric và dịch vụ được bật. Ví dụ CloudMonitor 2.0 có **Alert Center**, rule annotations và tùy chọn gắn liên kết `runbook_url`; CloudMonitor 1.0 có đường đi và tính năng liên hệ riêng.

## 2. Chuẩn hóa alert trước khi viết runbook

### 2.1. Một alert có đủ thông tin để hành động

Một thông báo như “CPU > 80%” quá chung. Thay vào đó, mỗi alert nên chứa:

| Trường | Ví dụ | Lợi ích |
|---|---|---|
| `alert_name` | `shop-order-api-error-rate` | Nêu đúng vấn đề. |
| `severity` | `critical` | Chọn luồng phản ứng. |
| `service` / `team` | `order-service` / `platform` | Đúng người chịu trách nhiệm. |
| `environment` | `production` | Phân biệt với lab/staging. |
| `account` / `region` | `<account-ref>` / `ap-southeast-1` | Tránh xử lý nhầm account/region. |
| `resource_id` | `<resource-id>` | Chỉ đúng tài nguyên bị ảnh hưởng. |
| `condition` / `window` | `error_rate > 5% trong 5 phút` | Biết logic kích hoạt. |
| `observed_value` | `7.2%; 1,250 requests` | Có dữ liệu để đánh giá false positive. |
| `runbook_url` | `https://runbooks.example.test/order-5xx` | Người trực biết bước kế tiếp. |
| `dashboard_url` | `<internal-link>` | Xem dữ liệu liên quan nhanh. |
| `incident_key` | `prod/shop/order/5xx` | Dedupe và gom cảnh báo cùng nguyên nhân. |
| `first_seen` / `last_seen` | Timestamps UTC | Lập timeline. |

Những giá trị trên **chỉ là mẫu**, không phải field cố định mà mọi Alibaba Cloud API tự sinh. Đội vận hành map từ CloudMonitor, ARMS, SLS và bộ quản lý incident thực tế. Khi xây dựng webhook, kiểm tra cả xác thực nguồn và cơ chế lọc dữ liệu nhạy cảm trong payload.

### 2.2. Mẫu rule an toàn: thời gian + tác động + khối lượng mẫu

Cảnh báo chỉ dựa trên một tỷ lệ thường gây nhiễu: trong khoảng 1 phút chỉ có một request mà request đó lỗi thì tỷ lệ lỗi bằng 100%. Cần đồng thời dùng error rate, **số request đủ lớn**, cửa sổ quan sát và điều kiện vượt ngưỡng nhiều điểm dữ liệu.

Ví dụ rule nghiệp vụ đề xuất (không phải default chính thức):

- `order-service`: HTTP 5xx ≥ 5% **và** ≥ 100 request / 5 phút, lặp lại 2 cửa sổ; SEV đánh giá thêm theo phạm vi thực tế.
- Thanh toán `payment-service`: ít nhất 20 giao dịch quan trọng lỗi / 5 phút hoặc synthetic checkout fail liên tiếp; báo gấp kể cả khi tổng QPS thấp.
- ALB: `healthy_backends = 0` với listener production có traffic; kiểm tra thật trước khi kết luận outage.
- RDS: connection utilization ≥ 85% kéo dài ≥ 10 phút **và** SQL latency tăng.
- Đĩa: dung lượng còn < 15% hoặc tốc độ tăng cho thấy sẽ hết trong khoảng dự đoán; phân biệt phân vùng hệ thống và data volume.
- Không có dữ liệu telemetry: không nhận heartbeat/metric kỳ vọng trong một khoảng thời gian, nhưng phải xác định service có theo lịch hay đang idle.

Các ngưỡng **cần hiệu chỉnh theo SLO, baseline, traffic mùa vụ và mức độ rủi ro**, không sao chép trực tiếp sang production.

### 2.3. Chống alert storm

**SLS alert management** hỗ trợ deduplication, merging, silencing và routing trước khi gửi notification. CloudMonitor cũng có alert rule/notification policy, contact group, lịch và escalation; việc dùng tính năng cụ thể tùy phiên bản console. <https://www.alibabacloud.com/help/en/sls/alert-management/>

Nguyên tắc thiết kế:

1. **Dedupe cùng tài nguyên:** lặp một cảnh báo cho cùng resource, metric, region trong một cửa sổ nên cập nhật incident đang mở thay vì tạo nhiều ticket.
2. **Correlate lỗi chung:** 50 pod báo kết nối RDS timeout có thể là một sự cố database; liên kết các symptom nhưng giữ bằng chứng theo từng service.
3. **Silence theo bảo trì:** chỉ tắt có thời hạn và scope cụ thể; phải tự hết hạn và có owner. Không silence mọi cảnh báo bảo mật hoặc lỗi giao dịch trong suốt cửa sổ deploy.
4. **Escalation:** nếu chưa được acknowledge trong thời gian mục tiêu, chuyển tới ca dự phòng hoặc incident commander. Luôn có fallback recipient.
5. **No-data:** mất dữ liệu giám sát cần một alert riêng; không được tự hiểu “không còn alert” là hệ thống phục hồi.
6. **Rate/channel budget:** xác nhận SMS, email, webhook, IM hoặc kênh thực tế còn hoạt động, quota thông báo không cạn, người trực nhận và ack được.

## 3. Severity, phân vai và thời gian phản ứng

### 3.1. Ma trận SEV tham khảo

Bảng sau là **chính sách ví dụ của đội vận hành**, không phải cấp độ do Alibaba Cloud áp dụng mặc định.

| SEV | Điều kiện ưu tiên | Ví dụ | Đích phản hồi minh họa |
|---|---|---|---|
| **SEV1 – Critical** | Dịch vụ kinh doanh cốt lõi ngừng diện rộng, mất dữ liệu/vi phạm bảo mật nghiêm trọng đang diễn ra, không có đường giảm thiểu. | Checkout không thanh toán được ở nhiều AZ; lộ AccessKey đặc quyền có lệnh API bất thường. | Ack ≤ 5 phút, kích hoạt incident commander ngay, cập nhật stakeholder mỗi 15 phút. |
| **SEV2 – High** | Gián đoạn đáng kể cho một nhóm người dùng/region; có nguy cơ nhanh chóng trở thành SEV1. | Một AZ mất backend, RDS connection exhaustion làm đơn hàng lỗi liên tục. | Ack ≤ 10 phút, cập nhật mỗi 30 phút. |
| **SEV3 – Medium** | Suy giảm cục bộ hoặc nguy cơ tương lai có workaround; vẫn trong error budget. | Một worker không sẵn sàng nhưng có dự phòng; đĩa còn 15% và giảm chậm. | Trong giờ trực theo cam kết, lên kế hoạch thay đổi an toàn. |
| **SEV4 – Low / Info** | Thông báo và cải thiện vận hành, chưa ảnh hưởng người dùng. | Một lần CPU spike đã tự hồi phục, rule thử nghiệm. | Triage theo hàng đợi và vòng review thường kỳ. |

**Quy tắc:** chọn severity dựa trên **ảnh hưởng hiện tại và dự báo gần**, không theo nhãn kỹ thuật của alarm. Cùng một sự cố có thể nâng/giảm severity khi có bằng chứng. Khi không chắc về nguy cơ mất dữ liệu hoặc chiếm quyền, ưu tiên tuyến security/incident commander kiểm tra sớm.

### 3.2. Vai trò trong một incident

| Vai trò | Trách nhiệm |
|---|---|
| **Primary on-call / Incident commander (IC)** | Nhận và ack, xác định SEV, đặt mục tiêu khôi phục, phân công, ghi quyết định và điều phối. Với SEV1, IC thường là một người riêng. |
| **Technical lead / Responder** | Kiểm tra metrics/logs/traces, hình thành giả thuyết, đề xuất và thực thi mitigations được duyệt. |
| **Communications lead** | Cập nhật nội bộ/khách hàng theo lịch, không công bố nguyên nhân chưa được chứng minh. |
| **Service owner / DBA / Security** | Phê duyệt thay đổi rủi ro, điều tra chuyên sâu theo phạm vi sở hữu. |
| **Scribe** | Ghi timeline UTC, command/query, artifact, ai thao tác, trước/sau và kết quả. |

Một người có thể kiêm vai trò ở incident nhỏ. Với SEV1, nên phân công để kỹ sư xử lý không phải liên tục viết status và giải thích trên nhiều kênh.

### 3.3. Luồng điều phối 0–15 phút đầu

~~~mermaid
flowchart TD
  A[Alert đến] --> B[Acknowledge và tạo/ghép incident]
  B --> C[Chọn service, account, region, SEV]
  C --> D{Ảnh hưởng người dùng / an toàn?}
  D -->|Có| E[Gọi thêm responder và IC]
  D -->|Chưa rõ| F[Đối chiếu SLI + synthetic + logs]
  E --> G[Chọn runbook theo symptom]
  F --> G
  G --> H[Xác định phạm vi và thay đổi gần đây]
  H --> I{Mitigation an toàn, có hậu điều kiện?}
  I -->|Có| J[Thực hiện có kiểm soát, ghi lại]
  I -->|Không| K[Escalate, giữ nguyên chứng cứ]
  J --> L[Đo lại SLI và đánh giá rollback]
  K --> L
  L --> M{Hết lỗi và ổn định?}
  M -->|Chưa| H
  M -->|Có| N[Monitoring tăng cường + đóng sau xác minh]
~~~

**Checklist nhanh khi nhận cảnh báo:**

1. **Ack** trên kênh chính thức; kiểm tra người trực đã thực sự được notification. Không để hai người cùng thay resource mà không biết nhau.
2. **Đối chiếu tín hiệu** bằng ít nhất hai nguồn độc lập khi có thể: synthetic monitor, ALB/ARMS metrics, SLS logs, trải nghiệm người dùng hoặc đối tác.
3. Ghi **thời điểm, account, region, service, lỗi, nhóm người dùng bị ảnh hưởng, deployment gần nhất**, tình trạng quota/network và metrics trước khi thay đổi.
4. **Chọn SEV/IC**, mở kênh incident, phân công 1 người ra quyết định triển khai mitigation; cảnh báo bảo mật hoặc dữ liệu được chuyển chuyên trách.
5. Chọn phương án **ít xâm lấn nhất có thể khôi phục**: tạm dừng rollout, rollback deployment vừa đổi, giảm traffic đến phiên bản lỗi, scale đúng workload sau khi đã xác nhận nút thắt.
6. Kiểm tra tác động sau thao tác: **error rate, p95 latency, request rate, ALB backend health và thao tác synthetic**; không chỉ thấy command trả về thành công rồi đóng ticket.
7. Nếu không cải thiện trong thời gian đặt trước hoặc cần hành động phá hủy, **escalate** với dữ liệu và quyết định rõ ràng.

## 4. Mẫu runbook chuẩn có thể tái sử dụng

Mỗi runbook nên đủ cụ thể để người trực không trực tiếp phát triển service vẫn thao tác đúng.

~~~yaml
runbook:
  id: "RB-APP-5XX"
  title: "Tỷ lệ HTTP 5xx của order-service tăng"
  version: "1.2"
  owner_team: "platform"
  last_tested_at: "2026-11-01"
  applicable_to:
    service: "order-service"
    environment: "production"
    regions: ["<approved-region>"]
  trigger:
    alert_name: "shop-order-api-error-rate"
    condition: "5xx >= 5% and requests >= 100 per 5m"
  severity_guidance: "SEV1..SEV3 tùy ảnh hưởng thực"
  initial_checks:
    - "ARMS error rate, latency, throughput"
    - "ALB 5xx and unhealthy backend"
    - "SLS logs theo request_id/trace_id"
    - "Các lần deploy/config/database change gần đây"
  safe_actions:
    - "Dừng rollout lỗi sau khi xác nhận"
    - "Rollback deployment đã duyệt và có revision tốt"
  stop_conditions:
    - "Không rõ owner hoặc tài nguyên"
    - "Có nguy cơ mất dữ liệu khi rollback"
    - "Health không cải thiện theo cửa sổ đã xác định"
  verification:
    - "Synthetic order request thành công"
    - "Error rate và latency về ngưỡng SLO"
  escalation:
    primary: "platform-oncall"
    secondary: "application-owner"
  evidence:
    - "incident_id, resource_ids, timeline UTC"
    - "ARMS/SLS links, deploy revision, before/after metrics"
~~~

Đây là **schema minh họa để xây dựng runbook**, không phải tệp mà CloudMonitor, ARMS hay SLS tự động thực thi. Trong môi trường thật, liên kết `runbook_url` của cảnh báo nên trỏ tới phiên bản đang duyệt và có owner, revision, thời gian kiểm thử, tối thiểu quyền cần thiết và điều kiện dừng. Không chèn AccessKey Secret hoặc PII trong runbook hay incident record.

### 4.1. Mọi runbook phải phân biệt bốn loại thao tác

- **Read-only diagnosis:** xem dashboard, `kubectl get/describe/logs`, query resource và log, kiểm tra thay đổi gần đây.
- **Mitigation có thể đảo ngược:** dừng rollout, giảm phân luồng, rollback image/config đã biết tốt, scale có kiểm soát, tạm điều chỉnh feature flag.
- **Thao tác rủi ro cao:** restart toàn bộ fleet, thay RDS failover, đổi DNS, mở rộng RAM, thay firewall/Security Group, xóa pod/node/storage. Cần chủ thể phê duyệt và phương án quay lại.
- **Thao tác phá hủy hoặc pháp lý:** xóa resource chứa dữ liệu, xóa log/snapshot, reset khóa mã hóa, xóa tài khoản. Không tự chạy chỉ vì một alert vượt ngưỡng.

### 4.2. Quy tắc thay đổi production khi đang incident

- Tuyên bố **incident change freeze** cho những thay đổi không liên quan nếu có SEV1/SEV2.
- Chỉ một deployment/mitigation owner được quyết định cùng lúc; log command, version, thời gian.
- Mọi thay đổi có **hypothesis → expected effect → stop condition → rollback path**.
- Chọn một thao tác nhỏ có thể đo được, rồi chờ đủ cửa sổ quan sát; không đồng thời thay CPU limit, RDS pool size, ALB timeout và DNS rồi suy đoán nguyên nhân.
- Đối với dữ liệu, xác minh backup và tác động đến transaction trước rollback hoặc failover. Với vùng nhiều AZ, tránh biến một sự cố cục bộ thành lỗi toàn vùng bằng thao tác hàng loạt.
- Khi không có evidence để phân biệt các giả thuyết, ưu tiên read-only diagnosis và escalation; không tự ý “thử restart” production.

## 5. Runbook RB-APP-5XX: HTTP 5xx hoặc p95 latency tăng

**Trigger:** ALB/ARMS cảnh báo HTTP 5xx tăng, synthetic checkout thất bại hoặc p95 latency vượt SLO trong khoảng đánh giá. **Owner:** application on-call và platform. **Độ ưu tiên:** theo giao dịch bị ảnh hưởng, không chỉ tỷ lệ phần trăm.

**Kiểm chứng đầu tiên:**

1. Ghi thời điểm, domain, listener, backend group, service, region; đối chiếu với synthetic/API và traffic volume để loại bỏ alert do mẫu quá nhỏ.
2. Trong **ARMS**, xem error rate, RPS, latency và trace của request lỗi; tìm điểm chậm (controller, HTTP dependency, SQL, queue). Trong **SLS**, lọc theo trace ID hoặc request ID, chỉ lấy log đã loại secret.
3. Trong **ALB**, xem backend group healthy/unhealthy, số lượng backend, metric 4xx/5xx, access log và trường `upstream_status` nếu cấu hình log tương ứng.
4. Kiểm tra mốc deploy, cấu hình ALB/listener, image ACK, secret/cert, thay đổi RDS, WAF và network gần nhất.
5. Tách lỗi **ALB do không gọi được backend** và lỗi **backend tự trả 500**. Nếu upstream trả 500, điều tra ứng dụng; nếu upstream không nhận request, kiểm tra health, network và giới hạn ALB.

**Các giả thuyết và dấu hiệu:**

| Dấu hiệu | Khả năng | Bước tiếp |
|---|---|---|
| Chỉ version mới có 5xx | Lỗi deploy/config, schema mismatch, secret sai. | So sánh revision, trace, dependency; xem khả năng rollback tương thích dữ liệu. |
| Backend unhealthy sau thay health check | Path/port/Host header, protocol, probe bị security group từ chối. | So khớp check protocol, path, port, status kỳ vọng và backend thực tế. |
| ALB 502 trong khi check vẫn healthy | Backend quá tải hoặc đóng kết nối sớm. | Kiểm tra backend CPU/memory/connection pool, access logs và upstream latency. |
| ALB 503, upstream chưa nhận request | Không có backend khả dụng, giới hạn RPS hoặc network. | Kiểm tra ALB rate, metrics, listener và backend group. |
| p95 tăng đồng thời RDS slow query | DB/connection contention. | Chuyển RB-RDS-LATENCY; tránh tăng timeout che lỗi. |
| Chỉ một AZ bị ảnh hưởng | Node, subnet, health check hoặc zone impairment. | Xác minh capacity AZ còn lại trước khi thay phân luồng. |

**Mitigation có kiểm soát:**

- Nếu lỗi rõ ràng gắn với release, **dừng rollout** và rollback tới **revision đã kiểm thử**; kiểm tra migration database có tương thích ngược trước thao tác.
- Nếu một nhóm backend bị lỗi, cô lập/drain **chỉ nhóm đã xác minh lỗi**, giữ đủ capacity khỏe mạnh và kiểm tra session/graceful shutdown.
- Nếu nút thắt là capacity đã chứng minh, mở rộng số replica hoặc instance theo giới hạn quota/budget; không scale mù khi mỗi replica đều bị lỗi do schema/credential.
- Nếu dependency ngoài chậm, bật circuit breaker hoặc degraded mode **được thiết kế trước**; tránh retry bão làm tăng tải hệ thống xuống dòng.
- Với ALB health check, **không chỉnh 5xx thành mã “healthy” chỉ để làm alarm xanh**. Chỉ điều chỉnh sau khi hiểu hành vi endpoint và có evidence.
- Theo tài liệu ALB hiện hành, khi **toàn bộ backend cùng unhealthy**, có thể xảy ra cơ chế chuyển tiếp fail-open; vì vậy “tất cả unhealthy” là mức rất nghiêm trọng và **không mặc định traffic đã ngừng**. Kiểm tra metric và access log thực tế.

**Điều kiện dừng và escalation:** nếu không rõ release an toàn để rollback, traffic/metric không phản ánh sau 1–2 cửa sổ, chỉ còn một AZ, hoặc thao tác có khả năng gây mất dữ liệu, chuyển IC/owner phê duyệt thay vì thực hiện nhiều thay đổi thử nghiệm.

**Xác minh phục hồi:** synthetic checkout + request thật thành công ở tất cả AZ mục tiêu; 5xx, p95 và số backend healthy đạt ngưỡng SLO trong ít nhất hai cửa sổ quan sát; rate và volume không biến mất vì người dùng bỏ cuộc hoặc bị chặn. Đóng incident sau khi giám sát ổn định và có timeline.

## 6. Runbook RB-ACK-POD: Pod Pending, CrashLoopBackOff, OOMKilled hoặc NotReady

**Trigger:** ACK báo pod không healthy, số replica ready giảm, deployment thất bại hoặc API error tăng cùng lúc. **Owner:** platform/cluster SRE và ứng dụng. **Mục tiêu:** xác minh lỗi là deployment, scheduling, image pull, memory hay node.

**Lệnh đọc trạng thái trong môi trường có `kubectl` và kubeconfig đã được phê duyệt:**

~~~bash
kubectl config current-context
kubectl -n <namespace> get deployment,replicaset,pod -o wide
kubectl -n <namespace> describe pod <pod-name>
kubectl -n <namespace> get events --sort-by=.metadata.creationTimestamp
kubectl -n <namespace> logs <pod-name> --all-containers=true --tail=100
kubectl -n <namespace> logs <pod-name> --previous --tail=100
kubectl get nodes -o wide
kubectl -n <namespace> describe deployment <deployment-name>
~~~

Thay placeholder bằng resource thật; trước khi chạy xác nhận **context/cluster/namespace**. `--previous` hữu ích khi container vừa crash. Các lệnh trên là chẩn đoán, nhưng log có thể chứa dữ liệu nhạy cảm; cất và chia sẻ theo chính sách.

| Trạng thái | Kiểm tra ưu tiên | Mitigation theo kết quả |
|---|---|---|
| **Pending / FailedScheduling** | Node capacity, taints/tolerations, nodeSelector, affinity, Pod requests, PVC, zone. | Bổ sung capacity/điều chỉnh scheduling **theo kế hoạch**; không xóa pod liên tục. |
| **ImagePullBackOff** | Registry endpoint, image tag/digest, `imagePullSecrets`, RAM role, egress và network. | Sửa cấu hình/credential hoặc rollback image đã được duyệt. |
| **CrashLoopBackOff** | Exit code, `--previous` logs, env/config/secret, startup probe, dependency, image mới. | Rollback release lỗi hoặc khắc phục cấu hình; tăng delay probe chỉ nếu app thực sự cần thời gian khởi tạo. |
| **OOMKilled** | `lastState.terminated.reason`, memory RSS/heap, GC, request/limit và memory node. | Xác định memory leak/heap/limit; điều chỉnh limit hoặc scale theo capacity, không tăng vô hạn. |
| **Running nhưng NotReady** | Readiness probe path/port/Host, dependency health, load balancer target. | Khôi phục endpoint readiness; xem xét lỗi downstream thay vì tắt probe vĩnh viễn. |
| **Node NotReady** | Node events, ECS host/system events, network/CNI, disk pressure. | Tạo capacity thay thế và drain có kiểm soát khi đủ replica/PodDisruptionBudget. |

**Ví dụ xác nhận memory:** kiểm tra `kubectl describe pod` và `kubectl top pod` (nếu metrics pipeline có sẵn). Nếu container chết vì OOM, tăng `resources.limits.memory` có thể là biện pháp tạm thời khi node còn đủ tài nguyên, nhưng vẫn cần xác định heap và memory leak. Nếu node đang thiếu memory, tăng limit mà không tăng capacity sẽ làm node/ứng dụng khác nguy hiểm hơn.

**Change control:**

- Đảm bảo có đủ replica và định nghĩa rollback target trước khi dùng `kubectl rollout undo` hoặc thay chart values; kiểm tra migration database tương thích.
- Không xóa toàn bộ pod, thay taint hoặc drain nhiều node đồng thời để “reset cluster”; với dịch vụ critical, kiểm tra PodDisruptionBudget và replica placement.
- Nếu mục tiêu là chạy lại app đã sửa config, ưu tiên một rollout do controller quản lý; giám sát `availableReplicas` và synthetic API khi rollout.

**Xác minh:** số replica `Ready` đạt desired, pod restart rate không tăng, service endpoints/ALB healthy, HTTP errors bình thường và RDS/queue không quá tải sau khi ứng dụng phục hồi.

## 7. Runbook RB-ECS-HOST: ECS không truy cập được, CPU/đĩa/mạng bất thường

**Trigger:** CloudMonitor phát system event, ECS CPU cao kéo dài, đĩa gần đầy, instance unreachable hoặc worker mất heartbeat. **Owner:** compute/platform on-call.

### 7.1. Xác định ảnh hưởng trước khi đụng host

1. Từ **ECS console**, kiểm tra `InstanceId`, zone, billing state, running/stopped, system events, CloudMonitor metrics và thao tác O&M theo lịch.
2. Xem ALB server group/ACK node nếu máy là backend hoặc node Kubernetes. Có bao nhiêu instance khỏe còn lại? Khách hàng có bị lỗi thật không?
3. So với mốc deployment/batch job, dung lượng, IOPS, network và log. Nếu host không SSH được, xem VPC route/security group và diagnostics của console trước khi kết luận OS treo.
4. Nếu còn khả năng kết nối qua kênh quản trị an toàn, lấy bằng chứng đọc-only. Không dump password, metadata token, process environment hoặc secret vào incident chat.

~~~bash
uptime
free -h
df -h
df -i
ps -eo pid,comm,%cpu,%mem --sort=-%cpu
ss -s
journalctl --since "15 minutes ago" --no-pager -n 100
~~~

Các lệnh này minh họa Linux ECS; phải chạy dưới quyền đủ dùng và tôn trọng thông tin nhạy cảm trong system logs. `df -i` phát hiện hết inode, vốn có thể làm ghi file thất bại dù `df -h` còn dung lượng.

### 7.2. Chọn mitigation theo loại

| Triệu chứng | Kiểm tra | Hành động được xem xét |
|---|---|---|
| CPU cao | Process, load average, run queue, CPU steal, deployment và batch schedule. | Giảm batch concurrency, scale nhóm worker theo policy, tối ưu bottleneck; reboot chỉ khi có evidence. |
| Disk đầy | Partition, inode, container images, logs, temporary files; xác định volume hệ thống/dữ liệu. | Chặn nguồn tăng vô hạn, rotate log theo chính sách, tăng disk theo quy trình; **không xóa data/backup tự ý**. |
| Mạng lỗi | EIP/ENI, SG, route table, NACL, VPC, ALB probe và DNS. | Khôi phục thay đổi SG/route vừa gây lỗi sau khi xác minh; không mở `0.0.0.0/0` tùy tiện. |
| Host unreachable | ECS instance state/system event, serial/VNC console (nếu hỗ trợ), OS boot log, cloud status. | Failover sang instance lành, scale-out nếu thiết kế hỗ trợ; reboot chỉ theo approval và đánh giá session/data. |
| Hết quota/capacity | Quota Center, instance type availability, billing/account status. | Chọn phương án đã duyệt hoặc yêu cầu điều chỉnh quota; không retry tạo máy vô hạn. |

**Điều kiện dừng:** có dấu hiệu máy bị xâm nhập, dữ liệu chưa sao lưu, thao tác liên quan filesystem production có thể phá hủy bằng chứng, hoặc toàn bộ service hiện phụ thuộc vào một host duy nhất. Khi đó chuyển chuyên trách Security/DBA/IC.

**Xác minh:** instance đạt trạng thái mục tiêu, heartbeat và node health phục hồi; ứng dụng phục vụ traffic thật với độ trễ, lỗi và capacity bình thường; không phát sinh instance rác hay chi phí ngoài kế hoạch.

## 8. Runbook RB-RDS-LATENCY: RDS chậm, quá nhiều kết nối hoặc lỗi giao dịch

**Trigger:** ứng dụng timeout SQL/`Too many connections`, error rate tăng đồng thời CloudMonitor báo RDS CPU/connection/storage bất thường; có thể kèm slow SQL. **Owner:** DBA và service owner; **tính chất:** rủi ro dữ liệu cao.

**Kiểm tra trước khi thay đổi:**

1. Xác nhận RDS instance ID, account/region, engine, primary/replica, multi-zone/failover status và xem có sự kiện bảo trì.
2. Đối chiếu ARMS dependency/SQL spans: thời gian chậm bắt đầu lúc nào, dịch vụ hoặc endpoint nào làm tăng QPS, error rate SQL, pool waiting?
3. Trong RDS console/CloudDBA (nếu được bật), xem CPU, active sessions, connection usage, slow SQL, lock waits, storage, replication và số lượng truy vấn theo thời gian.
4. Xem thay đổi mới nhất: index/schema migration, ứng dụng release, connection pool config, batch/import, retry policy hoặc traffic tăng.
5. Lấy bằng chứng query/sample đã **ẩn literal chứa PII/secrets**, tránh gửi đầy đủ SQL parameter ở kênh incident.

**Phân nhánh:**

| Dấu hiệu | Giả thuyết | Mitigation cần đánh giá |
|---|---|---|
| Connection count sát max, DB CPU bình thường | Pool leak, quá nhiều connection của nhiều pod, connection storm sau restart. | Chặn nguồn kết nối, giảm concurrency/batch, giới hạn pool theo capacity; không tăng max connections vô hạn. |
| CPU/IO cao, slow SQL tăng | Query plan thay đổi, thiếu index, bảng phình, traffic bất thường. | Khôi phục release/query vừa đổi, giới hạn job nặng, tối ưu index qua change review. |
| Nhiều lock waits/deadlocks | Transaction dài, khóa cạnh tranh, migration hoặc batch cập nhật. | Xác định session/transaction gây lock, liên hệ owner; `KILL` session chỉ khi hiểu rollback tác động. |
| Storage gần đầy | Log/binlog, dữ liệu tăng, backup temp. | Dự báo mức tăng, đánh giá mở rộng storage qua quy trình; không xóa binlog/snapshot một cách mù quáng. |
| Failover/replica lag | Sự kiện primary/secondary, network hoặc replica quá tải. | Xem trạng thái dịch vụ, RPO/RTO, read/write routing; không ép failover nhiều lần để thử. |

**Nguyên tắc ưu tiên:** giảm áp lực vào DB tại nguồn (tạm dừng job hàng loạt, giảm concurrency, hạn chế retry storm) trước khi thử các thay đổi DB khó đảo ngược. Không khởi động lại toàn bộ application replicas ngay nếu việc đó sẽ tạo thêm connection storm.

**Khi nào escalation bắt buộc:** có nguy cơ mất dữ liệu, replication không nhất quán, nghi ngờ corrupt, cần đổi primary/failover, resize có downtime hoặc cần truy cập SQL cấp cao. Với incident kéo dài, phải giữ biên bản mọi hành động của DBA.

**Xác minh:** giao dịch thật thành công, connection utilization dưới ngưỡng an toàn, slow SQL/lock wait trở về baseline, application error/latency phục hồi và không phát sinh lỗi write/consistency sau thay đổi.

## 9. Runbook RB-OSS-ACCESS: OSS trả 403 hoặc object không truy cập được

**Trigger:** người dùng tải hóa đơn/ảnh thất bại, SDK báo `AccessDenied` hoặc tỷ lệ lỗi OSS tăng. **Owner:** application + IAM/security, cần xác định dữ liệu có bí mật hay không.

1. Xác minh **bucket, region, endpoint, object key, method, identity** thực sự gọi API, request ID của lỗi và thời điểm. Cẩn thận: object key có thể chứa dữ liệu người dùng; ghi bằng mã đã che khi chia sẻ.
2. Phân biệt 403 do **RAM permission, bucket policy, ACL, STS session policy, VPC endpoint policy, chữ ký/expiry** với 404 do key sai hoặc object chưa xuất hiện. Không coi mọi 403 là sự cố OSS toàn khu vực.
3. Kiểm tra thay đổi RAM/bucket policy/ACL, key rotation, STS expiration, policy deny, application release và cấu hình CDN/OSS access.
4. Đối chiếu bản ghi **ActionTrail** cho thay đổi control plane và **OSS access logs** nếu đã bật để đánh giá data-plane.
5. Nếu có 5xx từ OSS, theo dõi service status/region, retry SDK có backoff và idempotency phù hợp; không retry vô hạn các thao tác ghi object.

**Mitigation an toàn:** nếu policy bị sửa ngoài ý muốn, khôi phục đúng policy đã duyệt và test bằng **identity production chính xác**; với STS, xem cả RAM role policy và session policy. Khi lỗi do quyền thiếu, không gắn `AdministratorAccess` hay chuyển bucket thành `public-read` chỉ để giải quyết. Nếu là URL ký tạm hết hạn, sửa quá trình cấp URL hợp lệ sau khi xác định nguyên nhân, không công khai bucket.

**Điều kiện dừng:** có nghi vấn bucket vừa bị mở công khai hoặc dữ liệu khách hàng bị truy cập trái phép; chuyển tuyến Security và hạn chế tiếp tục xuất dữ liệu. Nếu thay policy tác động hàng loạt tenant, cần phê duyệt và kiểm tra rollback.

**Xác minh:** luồng upload/download thử đúng nhóm identity/permission, không mở quyền cho người không được phép, error rate và access logs bình thường; ghi rõ policy hash/version trước–sau.

## 10. Runbook RB-MQ-BACKLOG: Hàng đợi tăng backlog, consumer chậm hoặc xử lý trùng

**Trigger:** ApsaraMQ for RocketMQ hoặc metric consumer lag/backlog tăng liên tục; order được chấp nhận nhưng bước fulfillment chậm, retry/dead-letter tăng. **Owner:** messaging/platform + service owner.

**Kiểm tra:**

1. Xác định topic, consumer group, region, message type, backlog và tuổi message cũ nhất. Kiểm tra producer ingress rate, consumer throughput và error rate ở cùng cửa sổ.
2. Đối chiếu log/trace consumer, dependency RDS/OSS/HTTP, thread pool, CPU/memory, kết nối và version vừa deploy.
3. Xem số lần retry, dead-letter queue (DLQ), poison messages, message ordering, quota và mức phân phối load giữa consumers.
4. Phân biệt **producer quá nhanh**, **consumer quá ít**, **consumer lỗi liên tục** và **hàng đợi lỗi**. Không tăng consumer vô điều kiện nếu bottleneck nằm ở RDS.
5. Với một message lỗi, tìm bằng message ID/trace ID đã được che phù hợp; không log đầy đủ payload chứa PII/secret.

**Mitigation:**

- Nếu version consumer vừa deploy gây exception, rollback version tương thích message schema và kiểm tra DLQ.
- Nếu consumer khỏe nhưng thiếu throughput, scale consumer trong giới hạn concurrency/partition/sharding và quota; theo dõi downstream để tránh chuyển backlog sang RDS.
- Nếu lỗi là poison message, cách ly đúng message hoặc chọn cơ chế DLQ/retry theo quy trình, giữ bằng chứng trước khi reprocess. Không xóa toàn bộ topic để giảm backlog.
- Nếu producer tạo dữ liệu quá nhanh, áp dụng rate limit/backpressure của nghiệp vụ có kiểm soát. Không tắt producer quan trọng nếu không có chính sách.
- Với xử lý lặp, dùng idempotency key hoặc inbox/dedup storage ở handler; **at-least-once delivery** có thể phát lại message sau timeout/ack thất bại.

**Điều kiện dừng:** không hiểu semantics của message, có khả năng ghi giao dịch tài chính trùng hoặc muốn replay DLQ hàng loạt chưa thử ở môi trường an toàn. Chuyển owner dữ liệu/IC.

**Xác minh:** độ tuổi backlog giảm bền vững, consumer success rate và thời gian xử lý về SLO, không phát sinh duplicate transactions, DLQ không tăng và nghiệp vụ cuối (ví dụ email/hóa đơn) hoàn thành.

## 11. Runbook RB-SEC-ACCESS: AccessKey bị lộ, quyền truy cập bất thường

**Trigger:** Security Center cảnh báo AccessKey leak, ActionTrail ghi hoạt động RAM bất thường, OSS policy công khai trái phép, ECS lạ xuất hiện hoặc ngân sách tăng không giải thích được. **Owner:** security incident response + IAM + platform. **Severity:** thường cao, tùy đặc quyền và bằng chứng khai thác.

**Trong phút đầu:**

1. Mở **security incident** riêng, hạn chế người có quyền xem bằng chứng; xác minh nguồn alert và identity từ **thiết bị quản trị tin cậy**.
2. Xác định loại credential: AccessKey ID + Secret, console password/MFA hay STS token tạm thời. Chỉ lộ AccessKey ID riêng lẻ chưa đủ ký API, nhưng vẫn cần tìm Secret hoặc token liên quan.
3. Từ RAM/Security Center/ActionTrail, ghi thời điểm, RAM principal, vùng, API bất thường, source IP, resource IDs và hành động đã thành công. Không đưa AccessKey Secret hoặc token thật vào ticket.
4. Nếu AK/SK bị lộ và có nguy cơ dùng trái phép, **vô hiệu hóa credential theo cơ chế được hỗ trợ** sớm nhất; phối hợp chủ sở hữu khi key đang dùng production. Nếu không thể khôi phục account console, làm theo quy trình Alibaba Cloud Support.
5. Rà soát persistence: RAM user/key/role/trust mới, security group, ECS, API call từ STS, policy OSS, job/runner và chi phí. **Thu hồi khóa ban đầu không hoàn tác các hành động đã thực hiện**.
6. Bảo toàn chứng cứ, xoay credential, rebuild workload bị xâm nhập từ image tin cậy và kiểm tra scope dữ liệu bị tác động.

**Tuyệt đối tránh:** dùng chính credential đã bị lộ để điều tra, xóa máy nghi xâm nhập trước khi lưu bằng chứng cần thiết, công khai dữ liệu khách hàng trong kênh hỗ trợ, hoặc kết luận an toàn chỉ vì không còn alert.

**Điều kiện đóng:** credential bị lộ đã không còn dùng được, các đường truy cập phụ được điều tra, tài nguyên bất thường được xử lý, hệ thống chính phục hồi, phạm vi dữ liệu/chi phí đã được đánh giá; security owner phê duyệt. Nếu dữ liệu có thể bị lộ, tiến hành đánh giá thông báo phù hợp quy định và chính sách tổ chức.

## 12. Runbook RB-OBS-NODATA: Mất telemetry, alert quá nhiều hoặc alert sai

Không có metric/log/trace chưa chắc là dịch vụ đã ổn định. Có thể do CloudMonitor agent, ARMS Java agent, LoongCollector, network, quyền RAM hoặc pipeline SLS bị lỗi.

### 12.1. Khi không còn nhận telemetry

1. Đối chiếu synthetic/ALB health và người dùng thực để xác minh ứng dụng còn phục vụ request.
2. Kiểm tra cấu hình nguồn: process agent, application log output, container stdout, Collector status, Logtail/LoongCollector service, SLS Project/Logstore/endpoint và quota.
3. Xem error/queue/dropped metric của Collector; với SLS kiểm tra source path, parser, ingest processor, RAM permission và retention.
4. Xem gần đây có rollout/config change, token/STS hết hạn, VPC route/SG thay đổi hay không.
5. Mở incident **monitoring coverage gap** nếu không còn quan sát được hệ thống trọng yếu; gắn severity theo rủi ro giám sát và ảnh hưởng người dùng.

**Mitigation:** sửa agent/config/permission hoặc rollback thay đổi vừa gây mất dữ liệu theo quyền được duyệt. Không tắt cảnh báo “no data” vĩnh viễn. Nếu phải chuyển sang giám sát dự phòng, nêu rõ nguồn metric và giới hạn độ tin cậy.

**Xác minh:** các service/trạng thái mong đợi đều gửi dữ liệu mới; timestamp hiện tại chính xác, query SLS thấy log thử sạch, trace ARMS liên kết được, dashboard refresh và notification end-to-end hoạt động.

### 12.2. Khi cảnh báo lặp hoặc có false positive

1. Đọc **rule expression, cửa sổ và số mẫu thực tế**, không chỉ tỷ lệ lỗi. ARMS hướng dẫn kiểm tra alert event analysis và call count vì một request lỗi trên một request tổng có thể tạo error rate 100%.
2. Xác minh metric còn cập nhật, đúng label account/region/service và timezone.
3. Nếu sự cố gốc tạo nhiều symptom, dùng dedupe/merge theo incident key, nhưng giữ alert có khả năng báo lỗi mới ngoài phạm vi cũ.
4. Nếu cần silence trong bảo trì, ghi owner, phạm vi, thời hạn và lý do; mở lại sau thời gian chỉ định. Không ẩn cảnh báo bảo mật hoặc giao dịch quan trọng ngoài quyết định IC.
5. Điều chỉnh rule sau khi đã đánh giá SLO, baseline và tradeoff **false positive vs. false negative**, kiểm thử trên dữ liệu lịch sử hoặc lab.

**Xác minh:** gửi alert canary trong môi trường test, kiểm tra primary/secondary on-call nhận đúng kênh, escalation hoạt động khi không ack và alert resolved xuất hiện đúng; đảm bảo rule không bị loại bỏ chỉ vì gây phiền.

## 13. Runbook RB-COST-QUOTA: Chi phí hoặc quota vượt ngưỡng

**Trigger:** Expenses and Costs có chi phí ngày vượt baseline, bất thường về EIP/băng thông/SMS/ECS/RDS, Quota Center báo gần hết hạn mức hoặc automation IaC thất bại vì quota.

1. Xác định **account, region, service, resource ID, cost center**, thời gian bắt đầu tăng và sự kiện thay đổi gần đó. Phân biệt giá thực tế, ước tính và dữ liệu billing có độ trễ.
2. Đối chiếu tags/owner, deployment, autoscaling activity, ECS instance count, OSS storage/requests, network egress, logs retention và data transfer.
3. Kiểm tra ActionTrail và pipeline IaC: có vòng retry tạo trùng tài nguyên hoặc lệnh thất bại khiến job tiếp tục tạo resource mới không?
4. Đánh giá liệu tăng chi phí là nhu cầu hợp lệ, burst mùa vụ hay khai thác trái phép (đặc biệt khi kèm Security Center alert).
5. Nếu xác nhận resource dư và có owner, áp dụng **quy trình dừng/xóa an toàn** sau khi kiểm tra dữ liệu/snapshot và quyền chủ sở hữu; không tự xóa RDS hoặc storage chỉ vì cost spike.
6. Với quota, ưu tiên giảm request/thao tác thừa, giới hạn concurrency, sử dụng tài nguyên đã có và yêu cầu thay đổi hạn mức theo quy trình. Không retry vô hạn khi API báo quota exhaustion.

**Xác minh:** số lượng resource, usage trend và chi phí dự kiến trở về ngưỡng đã duyệt; backup/snapshot và service data còn an toàn; cảnh báo/limit hoạt động; ghi biên bản nếu nghi gian lận.

## 14. Runbook RB-REGION-DISRUPTION: Nhiều dịch vụ trong cùng region/AZ suy giảm

**Trigger:** đồng thời nhiều dịch vụ không liên quan lỗi ở một region/AZ, CloudMonitor system events, network reachability/synthetic và status service cho thấy ảnh hưởng diện rộng. **Owner:** IC/Platform architecture + service owners. **Severity:** thường SEV1/SEV2 nếu tác động khách hàng.

**Đừng suy diễn outage toàn vùng chỉ từ vài alert.** Trước khi failover:

- Kiểm tra tác động ở nhiều availability zones, nhiều ISP/network path, nhiều service; xác minh nguồn dữ liệu ở ít nhất hai điểm quan sát.
- Kiểm tra trạng thái Alibaba Cloud/service events công bố, mốc thay đổi nội bộ, lỗi DNS/ALB/VPC và quyền RAM/STS.
- Kiểm kê **khả năng phục hồi thực tế**: dịch vụ replica ở AZ khác có đủ capacity? RDS primary/standby và cơ chế failover có khả dụng? OSS data/cross-region replication có nhất quán? Traffic shifting có thể gây rủi ro ghi hai nơi không?
- Quyết định failover theo **RTO/RPO** đã thống nhất, không tự ép chuyển primary DB hay DNS khi chưa chứng minh dữ liệu đã sẵn sàng.
- Nếu thực hiện chuyển hướng, áp dụng playbook DR đã diễn tập, theo dõi error rate, latency, write consistency, duplicate events và chi phí vùng dự phòng.

**Điều kiện dừng:** risk split-brain, không rõ cơ chế replication, failover liên quan mất dữ liệu hoặc không đủ capacity AZ/region dự phòng. IC và owner dữ liệu phải quyết định theo chính sách.

**Xác minh:** synthetic từ nhiều khu vực thành công; traffic được định tuyến đúng, dependency khỏe, dữ liệu không bị ghi trùng/mất, SLO cải thiện bền vững; có kế hoạch failback riêng, không tự chuyển về ngay khi tín hiệu đầu tiên bình thường.

## 15. Escalation, giao tiếp và quản lý thay đổi trong lúc ứng cứu

### 15.1. Mẫu cập nhật trạng thái cho incident

Trong SEV1/SEV2, cập nhật đúng nhịp đã cam kết, kể cả khi chưa có nguyên nhân rõ ràng. Ví dụ thông báo nội bộ:

~~~text
Incident: INC-2026-1129-01
Severity: SEV2
Service / Region: order-service / <region>
Start (UTC): 2026-11-29 05:00
Current impact: Khoảng 12% requests tạo đơn lỗi 5xx trong 10 phút.
Observed evidence: ARMS 5xx + ALB logs; rollout bắt đầu 04:55 UTC.
Mitigation: Đã tạm dừng rollout, đang kiểm chứng revision trước.
Next decision: Nếu 5xx không giảm sau 2 cửa sổ 5 phút, escalate DBA.
Next update: 05:30 UTC
Incident commander: platform-oncall
~~~

Số liệu ở đây **hoàn toàn giả lập**. Thông báo cho khách hàng/đối tác nên dùng ngôn ngữ mô tả tác động và hướng xử lý, tránh công bố giả thuyết nguyên nhân chưa chứng minh. Không gửi thông tin nội bộ nhạy cảm như token, AccessKey, địa chỉ khách hàng hoặc query dữ liệu gốc.

### 15.2. Mốc quyết định và trách nhiệm

| Mốc | Việc cần có | Ai chịu trách nhiệm |
|---|---|---|
| **T0 – Alert** | Ack, gắn incident key, biết phạm vi ban đầu. | Primary on-call |
| **T0 + vài phút** | SEV, tác động khách hàng, nguồn evidence, triệu tập responder nếu cần. | Incident commander |
| **Sau triage** | Một giả thuyết ưu tiên, mitigation kèm rủi ro/rollback/điều kiện dừng. | Technical lead + owner |
| **Sau mỗi change** | Before/after metrics, trạng thái readiness, quyết định tiếp tục hoặc rollback. | Người triển khai + scribe |
| **Khi vượt thời gian mục tiêu** | Nâng cấp severity/escalation, điều chỉnh kế hoạch giao tiếp. | IC |
| **Khi service ổn định** | Verification theo SLO, theo dõi thời gian đủ dài, xác nhận phạm vi dữ liệu. | Service owner |
| **Sau incident** | Báo cáo, corrective actions, review runbook và alert rule. | IC + owner |

Các mốc không cố định theo sản phẩm Alibaba Cloud. Người học phải thay bằng SLA/OLAs của tổ chức, mức độ nghiêm trọng và lịch trực được phê duyệt.

### 15.3. Quy trình change và rollback trong incident

**Trước thay đổi:**

- Kiểm tra account/region, resource ID, môi trường, phiên bản hiện tại và owner có quyền.
- Ghi hypothesis (“phiên bản mới làm tăng 5xx”), expected result (“5xx giảm về baseline”), metric cần theo dõi, điểm dừng và phiên bản/quy trình rollback.
- Với bước ảnh hưởng dữ liệu hoặc security/network, có approval riêng và phương án backup/failback.

**Khi thay đổi:** dùng một pipeline/runbook định danh rõ để thao tác; tránh nhiều người cùng thao tác trên tài nguyên. Lưu request ID/log/anonymized command output. Có thể tạm dừng deploy khác để tránh nhiễu; không ngắt kết nối giám sát.

**Sau thay đổi:** đánh giá SLO với traffic đủ đại diện, kiểm tra dependency và AZ khác, xác nhận không phát sinh retry storm, chi phí bất thường hoặc permission rộng hơn. Nếu mục tiêu không đạt sau thời gian đã đặt, rollback nếu an toàn hoặc escalate ngay.

### 15.4. Handoff giữa hai ca trực

Một ca trực kết thúc giữa incident phải bàn giao **trạng thái hiện tại** thay vì chỉ chuyển một danh sách link. Biên bản handoff cần có: incident ID, SEV, root hypothesis và evidence, change đã làm, điều kiện đang chờ, hệ thống có nguy cơ, người đang quyết định, alert tạm silence và thời điểm tự hết hạn, hành động kế tiếp và rollback path.

Người nhận trực phải xác nhận đã đọc và sở hữu việc tiếp tục; không chuyển incident sang “đã giải quyết” chỉ vì thay ca.

## 16. Điều kiện đóng incident và cải tiến runbook

### 16.1. Kiểm chứng đã phục hồi, tránh đóng vì alert tự biến mất

Một incident chỉ nên chuyển sang `Resolved` khi đạt đủ tiêu chí:

1. **User journey:** request/synthetic của giao dịch quan trọng thành công với đủ dữ liệu mẫu, nhiều nhóm người dùng và AZ/region trong phạm vi cần thiết.
2. **Error budget và latency:** error rate, p95/p99, throughput và độ trễ dependency đạt ngưỡng SLO trong **cửa sổ quan sát đã định**. Traffic thấp bất thường có thể che lỗi.
3. **Hạ tầng:** số backend healthy, replica ready, RDS connections, disk/network, queue lag và metric liên quan ổn định; không còn các điều kiện gây tái phát.
4. **Dữ liệu và bảo mật:** không có dấu hiệu mất/sai lệch dữ liệu, key/policy bị lộ đã xử lý nếu liên quan; đánh giá còn rủi ro tồn lưu không.
5. **Giám sát:** metric/log/trace và các tuyến notification hoạt động trở lại; những rule đã silence được mở đúng thời điểm.
6. **Tài liệu:** ghi timeline, người thực hiện, thay đổi và kết quả trước/sau; nếu còn vấn đề chưa xử lý thì tạo follow-up có owner/deadline.

**Recovery** là hệ thống đã phục vụ người dùng bình thường. **Resolution** là incident được khép lại có xác minh. **Root cause identified** là một kết luận kỹ thuật riêng; không nên trì hoãn phục hồi chỉ để tìm nguyên nhân cuối cùng.

### 16.2. Postmortem không đổ lỗi

Sau SEV1/SEV2 hoặc near-miss đáng kể, lập báo cáo với cấu trúc:

| Mục | Thông tin cần có |
|---|---|
| Mô tả | Điều gì xảy ra, dịch vụ/region/AZ nào bị ảnh hưởng, phạm vi người dùng. |
| Timeline UTC | Tín hiệu đầu tiên, alert, ack, mitigation, recovery, resolution; nguồn timestamp. |
| Customer impact | Số giao dịch lỗi, thời gian gián đoạn, SLO/error budget; nêu giới hạn dữ liệu. |
| Trigger | Release, config, biến động tải, sự kiện cloud hoặc yếu tố khác có bằng chứng. |
| Contributing factors | Rủi ro kiến trúc, cảnh báo chậm/nhiễu, thiếu capacity, thiếu quyền/log, runbook lỗi. |
| What went well | Phát hiện đúng, thao tác phục hồi an toàn, điều phối/giao tiếp hiệu quả. |
| What to improve | Alert, quyền, kiểm thử, rollback, truyền đạt, tài liệu và đào tạo. |
| Action items | Việc làm cụ thể, người chịu trách nhiệm, hạn chót, cách xác minh. |
| Open questions | Vấn đề chưa có bằng chứng, dữ liệu bị thiếu và kế hoạch điều tra. |

Phân biệt **nguyên nhân trực tiếp** và **điều kiện hệ thống** khiến một lỗi nhỏ trở thành sự cố lớn. Ví dụ, “pod bị OOM” là hiện tượng; nguyên nhân có thể là memory leak sau release kết hợp thiếu capacity dự phòng và monitoring không có ngưỡng dự báo.

### 16.3. Chỉ số chất lượng của quy trình ứng cứu

Một runbook đáng tin phải được **diễn tập**, đo và cải tiến. Các metric cần theo dõi:

- **MTTA (mean time to acknowledge):** thời gian từ cảnh báo đến khi người có trách nhiệm xác nhận nhận xử lý.
- **MTTD (mean time to detect):** thời gian từ dấu hiệu sự cố đầu tiên được quy ước đến khi hệ thống phát hiện; không nhầm với thời gian từ alert đến ack.
- **MTTR / time to restore:** thời gian từ bắt đầu ảnh hưởng đến khi dịch vụ khôi phục theo định nghĩa nhất quán; nên báo cả phân vị thay vì chỉ trung bình.
- **Alert precision:** tỷ lệ alert cần hành động thật, loại alert nhiễu và alert lặp.
- **Coverage:** tỷ lệ service/SLI/critical path có alert và runbook; số alert không có owner/runbook.
- **Runbook usability:** số lần không thực hiện được vì thiếu quyền, link hỏng, command sai hoặc stop condition không rõ.
- **Escalation effectiveness:** tỷ lệ cảnh báo được ack đúng hạn, số lần vượt lịch trực và số ca thiếu fallback.
- **Change failure:** số mitigation làm tăng ảnh hưởng, số rollback có kết quả không như dự kiến.
- **Cost impact:** tài nguyên/băng thông tăng vì incident hoặc response; kiểm tra khả năng xóa resource lab và trả capacity về bình thường.

## 17. Thực hành: xây dựng và diễn tập một runbook theo cảnh báo

**Bối cảnh:** công ty có `shop-platform` chạy ALB → ACK `order-service` → RDS MySQL, xuất log vào SLS, theo dõi ARMS và CloudMonitor. Sau một rollout vào 10:00, 5xx tăng, pod restart và DB connections dao động. Bài tập dùng dữ liệu giả lập và tài nguyên lab; không cố ý làm gián đoạn production.

### 17.1. Dữ liệu diễn tập giả lập

| Giờ UTC | Tín hiệu | Ý nghĩa cần xác minh |
|---|---|---|
| 10:00 | CI đánh dấu deployment revision `v1.8.4` hoàn tất. | Có thể là thay đổi liên quan, nhưng chưa kết luận nguyên nhân. |
| 10:03 | ARMS báo 5xx = 7% / 5 phút, 800 request. | Đủ mẫu để đánh giá tác động; kiểm tra payment/checkout. |
| 10:04 | ALB backend healthy từ 8 xuống 5. | Có thể một nhóm pod không ready hoặc probe lỗi. |
| 10:05 | ACK báo 3 pod `CrashLoopBackOff`. | Cần xem `--previous` logs và cấu hình release. |
| 10:06 | RDS connections tăng từ 400 lên 720, DB CPU 58%. | Chưa rõ nguyên nhân hay hệ quả retry/connections. |
| 10:08 | On-call ack, mở `INC-LAB-42`, đặt SEV2 tạm thời. | Phân vai và chọn giả thuyết ưu tiên. |
| 10:12 | Log ứng dụng cho thấy exception sau startup do biến môi trường thiếu. | Giả thuyết revision/config lỗi mạnh hơn. |
| 10:15 | Rollout được dừng; đề xuất rollback revision. | Cần xác minh migration/schema và hậu kiểm. |
| 10:23 | Synthetic checkout thành công, 5xx còn 0.3%, backend 8/8. | Có tín hiệu phục hồi; phải tiếp tục quan sát. |

### 17.2. Yêu cầu học viên

1. Viết rule **ARMS/CloudMonitor 2.0 hoặc SLS** cho 5xx, kèm tối thiểu traffic volume, window, severity hint, labels `team/service/env/region`, `runbook_url` và notification on-call.
2. Tạo incident với timeline, tác động dự kiến và giải thích **vì sao SEV2 phù hợp** với dữ kiện hiện có; nêu điều kiện nâng lên SEV1 hoặc hạ xuống SEV3.
3. Chạy quy trình chẩn đoán **chỉ đọc** dựa trên dashboard/log lab: ALB health, ACK pod/events/previous logs, ARMS error rate và RDS metrics. Nêu ít nhất hai giả thuyết khác nhau và bằng chứng phân biệt.
4. Chọn mitigation an toàn: dừng rollout và rollback release gần nhất đã biết tốt (trong lab); ghi điều kiện trước khi thực hiện, risk về schema migration và kế hoạch hoàn tác.
5. Theo dõi hai cửa sổ metric sau thay đổi; xác minh flow tạo đơn thật, pod ready, ALB healthy, RDS connections và traffic volume.
6. Viết một **status update 5 dòng** gửi stakeholder: ảnh hưởng, đã biết gì, đang làm gì, mốc cập nhật kế tiếp và người phụ trách.
7. Cố ý mô phỏng việc **SLS mất log nhưng ứng dụng vẫn chạy**, đề xuất alert no-data và quy trình giám sát dự phòng.
8. Tổng kết postmortem: hành động giảm MTTA, thêm preflight check biến môi trường và test rollback trước release.

### 17.3. Tiêu chí đánh giá

- **Triage có cơ sở:** không vội kết luận DB lỗi chỉ vì connections tăng; dùng timeline và multiple signals để xác định causal chain.
- **Alert dùng được:** có owner, mức ảnh hưởng, điều kiện có sample volume, runbook link và escalation rõ.
- **Mitigation có thể kiểm soát:** mô tả hậu điều kiện, stop condition và rollback; không dùng lệnh phá hủy để thử.
- **Đo được phục hồi:** so sánh trước/sau bằng SLO, traffic và synthetic; không chỉ dựa vào việc alert tự tắt.
- **Bảo mật:** không để credential, dữ liệu thanh toán hoặc thông tin khách hàng trong log, ticket hay minh họa.
- **Cải tiến được:** postmortem có action owner, hạn chót và tiêu chí hoàn thành.

## 18. Checklist triển khai runbook vào production

- [ ] Danh sách dịch vụ, account, region, SLI/SLO, critical journey và owner được cập nhật.
- [ ] Alert rule có tên rõ, mức cảnh báo, thời gian đánh giá, yêu cầu đủ mẫu, labels, `runbook_url` và dashboard link.
- [ ] Có policy dedupe/merge/silence, notification, on-call fallback và escalation được kiểm thử.
- [ ] Runbook có version, người bảo trì, ngày diễn tập gần nhất và đủ quyền tối thiểu để tra cứu.
- [ ] Có bước xác minh alert và impact trước mọi thay đổi sản xuất.
- [ ] Có nhánh riêng cho ALB/HTTP, ACK, ECS, RDS, OSS/RAM, messaging, security, no-data và cost/quota.
- [ ] Từng thao tác thay đổi nêu hypothesis, expected result, stop condition, approval và rollback path.
- [ ] Các thay đổi dữ liệu, quyền truy cập, network, failover hoặc delete có phân quyền phê duyệt thích hợp.
- [ ] Có timeline, incident key, thông báo stakeholder và biên bản bàn giao ca trực.
- [ ] Recovery được kiểm chứng bằng synthetic, SLO, traffic đủ đại diện và log/trace/metrics.
- [ ] Alert đã silence được khôi phục; giám sát chính và dự phòng hoạt động.
- [ ] Sau SEV lớn có postmortem và action items đo được, kèm diễn tập lại runbook đã sửa.

## Tài liệu tham khảo chính thức

Các tài liệu dưới đây giúp tra cứu giao diện, tín hiệu và hành vi của các dịch vụ Alibaba Cloud khi áp dụng. Nên kiểm tra phiên bản, region và quyền truy cập phù hợp trước khi thao tác trên tài nguyên thật.

1. [Alibaba Cloud CloudMonitor 2.0 – Alert rules](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/alert-rules-cms-2-0): rule conditions, levels, labels, annotations và liên kết runbook (cập nhật 20/09/2026).
2. [Alibaba Cloud CloudMonitor 1.0 – Create an alert rule](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/user-guide/create-an-alert-rule): resource rule, effective period, mute period và contact group (cập nhật 18/08/2026).
3. [Alibaba Cloud CloudMonitor 2.0 – Notification policy](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/cms-2-0-notification-policy): routing, lịch trực và thông báo theo thời gian.
4. [Alibaba Cloud SLS – Alert management](https://www.alibabacloud.com/help/en/sls/alert-management/): deduplication, merging, silencing và incident handling (cập nhật 02/06/2026).
5. [Alibaba Cloud SLS – Notification policy](https://www.alibabacloud.com/help/en/sls/notification-management/): alert policy, action policy, on-call và notification channels (cập nhật 10/06/2026).
6. [Alibaba Cloud ARMS – Alert event analysis](https://www.alibabacloud.com/help/en/arms/alarm-operation-center/alarm-event-analysis): phân tích false positive, cửa sổ metric và request volume.
7. [Alibaba Cloud ACK – Pod troubleshooting](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/support/pod-troubleshooting): `Pending`, `CrashLoopBackOff`, image pull, probes và `OOMKilled` (cập nhật 15/10/2026).
8. [Alibaba Cloud ACK – Alert management](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/alert-management): sự kiện và metric ứng dụng Kubernetes.
9. [Alibaba Cloud ALB – Troubleshoot health check errors](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/how-do-i-troubleshoot-health-check-errors): backend health check, port/path/network, CPU và trạng thái dịch vụ (cập nhật 23/09/2026).
10. [Alibaba Cloud ALB – Configure and manage health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check): các ngưỡng healthy/unhealthy và hành vi fail-open được công bố.
11. [Alibaba Cloud ALB – Common error status codes](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/alb-exception-status-code-description): phân biệt 502/503 và `upstream_status`.
12. [Alibaba Cloud ECS – Monitor and troubleshoot ECS instances](https://www.alibabacloud.com/help/en/ecs/user-guide/identify-and-troubleshoot-instance-issues): diagnostics, resource metrics và system events (cập nhật 16/07/2026).
13. [Alibaba Cloud OSS – HTTP 403 error codes](https://www.alibabacloud.com/help/en/oss/user-guide/http-403-error-code): `AccessDenied`, bucket policy, RAM/STS và endpoint (cập nhật 07/05/2026).
14. [Alibaba Cloud RAM – Troubleshoot access denied](https://www.alibabacloud.com/help/en/ram/support/how-to-troubleshoot-an-access-denied-error): policy types, explicit/implicit deny và permission diagnosis (cập nhật 13/10/2026).
15. [Alibaba Cloud OSS – Authorization through RAM policy](https://www.alibabacloud.com/help/en/oss/user-guide/ram-policy/): permission scopes và tác động của deny policies.
