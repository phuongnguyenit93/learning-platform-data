# Liên kết cảnh báo với bảng theo dõi và hướng dẫn xử lý

Một cảnh báo chỉ thực sự hữu ích khi người nhận biết vấn đề đang ảnh hưởng điều gì, mở được dữ liệu cần thiết để xác minh và có hướng xử lý an toàn. Thông báo như “CPU high” hoặc “queue lag” mà không có service owner, dashboard đúng phạm vi và runbook phù hợp thường khiến người trực mất thời gian tìm kiếm. Trong lúc đó, tác động đến người dùng có thể tiếp tục tăng.

Liên kết cảnh báo với dashboard và runbook tạo thành một đường đi từ phát hiện đến hành động: alert cho biết điều kiện nào cần chú ý; dashboard cho thấy phạm vi, xu hướng và bằng chứng; runbook hướng dẫn cách điều tra, quyết định và xác minh phục hồi. Ba thành phần cần dùng chung định danh service, operation, dependency, severity và ngữ cảnh môi trường để người trực chuyển từ thông báo sang xử lý mà không phải đoán.

Trong phạm vi **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, mối liên kết này là một phần của việc chuẩn bị cảnh báo, runbook, ownership và ứng phó sự cố trước production. Module đánh giá quyền sở hữu, SLI/SLO, năng lực hệ thống, cảnh báo và khả năng bàn giao vận hành; vì vậy mỗi alert quan trọng cần có người nhận, dashboard truy vấn được, hướng dẫn xử lý và tiêu chí đóng rõ ràng. Operational Readiness Review (ORR) cần xác nhận đường đi này đã được kiểm thử bởi người trực.

## 1. Mô hình alert → dashboard → runbook

Ba thành phần giải quyết ba câu hỏi khác nhau:

| Thành phần | Câu hỏi chính | Nội dung cần có |
|---|---|---|
| Alert | Điều gì đang xảy ra và vì sao cần chú ý? | Tên, severity, service/scope, observed value, threshold, thời gian, owner và liên kết |
| Dashboard | Tình hình hiện tại, phạm vi và xu hướng ra sao? | SLI, metric liên quan, phân đoạn, dependency, event và drill-down |
| Runbook | Người trực cần làm gì tiếp theo? | Xác minh, điều tra, hành động an toàn, escalation, rollback/mitigation và xác minh phục hồi |

```mermaid
flowchart TD
    A[Telemetry and SLI] --> B[Alert rule evaluates condition]
    B --> C[Alert notification]
    C --> D[Owner acknowledges]
    D --> E[Open linked dashboard]
    E --> F[Confirm scope and impact]
    F --> G[Follow linked runbook]
    G --> H[Mitigate or escalate]
    H --> I[Verify SLI and recovery]
    I --> J[Resolve and record evidence]
```

Liên kết không chỉ là gắn hai URL vào phần mô tả alert. Alert cần truyền đúng context để dashboard mở đúng service, environment, time range và dimension. Runbook cần chỉ rõ dashboard hoặc query tương ứng, điều kiện chuyển bước và hành động phù hợp với severity.

### 1.1. Một alert quan trọng cần những trường nào?

Một alert có thể dùng các trường sau:

| Trường | Mục đích |
|---|---|
| `alert_name` / `alert_id` | Định danh ổn định để tìm rule và lịch sử |
| `service` | Dịch vụ chịu trách nhiệm |
| `operation` / `dependency` | Luồng hoặc thành phần bị ảnh hưởng |
| `environment` / `region` | Phạm vi xảy ra vấn đề |
| `severity` | Mức độ và cách phản ứng |
| `summary` | Mô tả ngắn điều kiện đang xảy ra |
| `description` | Giá trị quan sát, ngưỡng, cửa sổ và tác động có thể có |
| `owner` / `team` | Nhóm chịu trách nhiệm tiếp nhận |
| `dashboard_url` | Dashboard đã chọn filter và time range phù hợp |
| `runbook_url` | Hướng dẫn xử lý đúng loại alert |
| `source_query` | Query hoặc rule version để kiểm tra điều kiện |
| `started_at` | Thời điểm bắt đầu firing |
| `fingerprint` / `group_key` | Nhận diện và gom các alert cùng nguyên nhân |
| `release_id` / `config_revision` | Context thay đổi gần thời điểm phát sinh, nếu có |

Không phải hệ thống alert nào cũng hỗ trợ đúng các tên trường trên. Có thể ánh xạ sang label, annotation hoặc payload tương ứng. Điều quan trọng là schema được chuẩn hóa và các trường thiết yếu luôn có giá trị.

## 2. Thiết kế alert để người nhận hiểu được vấn đề

### 2.1. Tên alert mô tả triệu chứng và đối tượng

Tên alert nên cụ thể, ổn định và dễ tìm trong catalog. Ví dụ:

- `OrderApiHighErrorRate`
- `PaymentProviderLatencyHigh`
- `DatabasePoolAcquireTimeout`
- `NotificationQueueOldestMessageTooOld`
- `OrderReconciliationMismatchDetected`

Tránh tên chung như `Warning1`, `SystemProblem` hoặc `HighMetric`. Tên alert không nên chứa giá trị động như ID request hoặc timestamp vì sẽ tạo nhiều alert name khác nhau.

### 2.2. Summary và description

`summary` nên trả lời ngắn gọn: thành phần nào đang gặp vấn đề và dấu hiệu chính là gì. `description` cung cấp đủ thông tin để xác minh:

- Metric hoặc điều kiện đang firing.
- Giá trị hiện tại, threshold, đơn vị và evaluation window.
- Service, operation, environment, region hoặc dependency.
- Tác động có thể có đến SLI/SLO hoặc workflow.
- Liên kết dashboard và runbook.

Không ghi một kết luận nguyên nhân khi alert chỉ đo được triệu chứng. Ví dụ, `DatabasePoolAcquireTimeout` cho biết ứng dụng không lấy được connection đúng hạn; nó chưa chứng minh database thiếu capacity. Runbook sẽ giúp phân biệt pool quá nhỏ, query giữ connection lâu, DB bão hòa hoặc connection leak.

### 2.3. Severity phải gắn với hành động

Một quy ước tham khảo:

| Severity | Ý nghĩa | Phản ứng |
|---|---|---|
| Critical / P1 | Tác động nghiêm trọng, luồng quan trọng không hoạt động, correctness/security có nguy cơ | Đánh thức on-call, acknowledge nhanh, kích hoạt incident process |
| High / P2 | Suy giảm lớn hoặc nguy cơ vi phạm SLO trong thời gian ngắn | On-call điều tra và mitigation theo thời hạn quy định |
| Medium / P3 | Suy giảm có phạm vi giới hạn, còn workaround hoặc headroom | Xử lý trong giờ trực hoặc hàng đợi vận hành theo policy |
| Low / Info | Tín hiệu cần theo dõi, không cần phản ứng khẩn cấp | Dashboard, ticket hoặc tổng hợp định kỳ |

Tên severity và thời hạn phản ứng phải theo chính sách của tổ chức. Không đặt Critical cho mọi cảnh báo chỉ để chắc chắn có người nhìn thấy; điều đó tạo alert fatigue và làm giảm độ tin cậy của mức ưu tiên.

### 2.4. Alert symptom và alert cause

Symptom alert phản ánh tác động, ví dụ tỷ lệ checkout thành công giảm. Cause alert phản ánh thành phần có thể gây ra, ví dụ DB lock wait tăng hoặc provider timeout. Nên ưu tiên symptom alert để đánh giá mức ảnh hưởng, sau đó dùng cause alert để chẩn đoán.

Khi nhiều cause alert cùng xuất hiện do một incident, grouping và dependency context giúp người trực tránh xử lý từng thông báo như các sự cố độc lập. Không suppress symptom alert chỉ vì một cause alert đã firing; symptom vẫn thể hiện tác động đến người dùng.

## 3. Liên kết dashboard có ngữ cảnh

Một dashboard link tốt mở đúng dữ liệu cần thiết ngay khi người trực nhấp vào alert. Nếu dashboard chỉ mở trang tổng quan không có filter, người trực vẫn phải tự chọn service, region và khoảng thời gian.

### 3.1. Dashboard cần trả lời những gì?

Dashboard liên kết với alert nên giúp xác minh:

1. Điều kiện alert còn đang xảy ra không?
2. Nó bắt đầu từ lúc nào và đang tăng hay giảm?
3. Có bao nhiêu request, user, tenant hoặc workflow bị ảnh hưởng?
4. Vấn đề chỉ ở canary/phiên bản mới hay cả stable cohort?
5. SLI/SLO hoặc deadline nghiệp vụ có bị đe dọa không?
6. Dependency, pool, queue hoặc resource nào có tín hiệu liên quan?
7. Có release, config change, failover hoặc event nào trùng thời điểm không?

### 3.2. Bố cục dashboard điều tra

Một bố cục có thể sắp xếp theo thứ tự:

| Vị trí | Nội dung | Mục đích |
|---|---|---|
| Đầu trang | Service, environment, region, alert state, owner | Xác nhận đúng phạm vi |
| Hàng đầu | SLI success/error, latency, completion/freshness | Đánh giá tác động người dùng |
| Hàng tiếp | Traffic, throughput, queue age, saturation | Xem mức tải và năng lực |
| Dependency | DB, broker, provider, network, identity | Khoanh vùng phụ thuộc |
| Runtime | CPU, memory, GC, thread, connection pool | Tìm dấu hiệu tài nguyên |
| Timeline | Deploy, config, failover, incident events | Đối chiếu thay đổi |
| Drill-down | Log, trace, query và runbook link | Điều tra chi tiết |

Không cần nhồi tất cả metric lên một màn hình. Dashboard phải ưu tiên tín hiệu giúp quyết định; diagnostic panel có thể nằm ở dashboard chi tiết khác nếu có đường dẫn rõ.

### 3.3. Truyền filter từ alert sang dashboard

Các dimension thường hữu ích:

- `service` và `operation`.
- `environment` và `region`.
- `service_version` hoặc `release_id`.
- `dependency` hoặc `consumer_group`.
- `severity` và `alert_name`.
- `tenant_tier` hoặc workload class nếu cardinality và privacy cho phép.

Link có thể truyền query parameter để dashboard chọn filter. Cần dùng route/operation template thay vì raw URL có ID, và không đưa user ID, token, email hoặc dữ liệu nhạy cảm vào URL. Nếu dashboard không hỗ trợ một filter, runbook cần chỉ rõ cách chọn thủ công.

### 3.4. Chọn time range hợp lý

Dashboard nên mở với khoảng thời gian bao phủ:

- Một khoảng trước `started_at` để thấy baseline gần thời điểm lỗi.
- Toàn bộ cửa sổ evaluation của alert.
- Một khoảng sau thời điểm firing để thấy diễn biến mới nhất.

Nếu hệ thống hỗ trợ relative time range, có thể mở từ một khoảng trước thời điểm alert đến hiện tại. Với incident đã kéo dài hoặc alert được gửi lại sau thời gian dài, cần tránh time range quá ngắn làm mất bối cảnh. Dashboard nên dùng timezone thống nhất hoặc hiển thị rõ timezone.

### 3.5. Kiểm tra quyền truy cập

Người nhận alert phải có quyền xem dashboard cần thiết. Nếu dashboard bị chặn bởi RBAC, link vẫn tồn tại nhưng không giúp điều tra. ORR cần xác minh quyền của on-call, backup on-call và các nhóm escalation trong môi trường production.

Không nhúng credential hoặc token vào dashboard URL để vượt qua đăng nhập. Dùng cơ chế SSO/RBAC của nền tảng và quy trình cấp quyền có audit.

## 4. Liên kết runbook theo đúng loại alert

Runbook là hướng dẫn vận hành cho một tình huống cụ thể. Nó cần giúp người trực xác minh vấn đề, hiểu rủi ro, thực hiện hành động an toàn và xác nhận kết quả.

### 4.1. Runbook không chỉ là danh sách lệnh

Một runbook chỉ có các lệnh như `kubectl restart` hoặc `kill process` có thể khiến người trực thực hiện hành động gây mất dữ liệu hoặc tăng tác động. Trước mỗi hành động cần có điều kiện, quyền, tác động và cách xác minh.

### 4.2. Cấu trúc runbook khuyến nghị

| Phần | Nội dung |
|---|---|
| Purpose | Alert này phát hiện điều gì và tại sao quan trọng |
| Owner/escalation | Service owner, dependency owner, on-call và incident commander |
| Severity/impact | Phạm vi tác động và mức ưu tiên |
| Preconditions | Quyền, công cụ, môi trường và điều kiện trước khi thao tác |
| Confirm | Cách xác minh alert còn đúng và tránh false positive |
| Diagnose | Dashboard, query, log, trace và thứ tự kiểm tra |
| Mitigate | Hành động an toàn, giới hạn và approval cần thiết |
| Escalate | Khi nào chuyển owner hoặc kích hoạt incident |
| Verify recovery | SLI, metric và hành vi cần đạt sau mitigation |
| Close | Điều kiện đóng alert/incident và ghi nhận evidence |
| References | Kiến trúc, dependency map, change process và tài liệu liên quan |

Runbook cần có version, owner, ngày review và link ổn định. Nếu một lệnh phụ thuộc tên namespace, cluster hoặc cloud account, ghi rõ cách xác nhận context trước khi chạy.

### 4.3. Mỗi bước phải có kết quả mong đợi

Thay vì viết “kiểm tra database”, hãy nêu cụ thể:

- Mở dashboard DB connection pool theo service và region bị alert.
- So sánh active, idle, pending và acquisition timeout.
- Kiểm tra query latency, lock wait và active sessions ở database.
- Nếu pending tăng nhưng DB còn headroom, xem connection leak hoặc pool config.
- Nếu DB CPU/lock đã bão hòa, không tăng pool; giảm tải theo hướng dẫn và escalation DBA.
- Xác nhận API p95/p99 và error rate phục hồi trước khi đóng alert.

Điều kiện và kết quả rõ ràng giúp người trực mới có thể làm theo mà không phải suy diễn ý định của tác giả.

## 5. Gắn alert, dashboard và runbook bằng định danh ổn định

Liên kết cần bền vững qua các lần deploy, đổi dashboard hoặc đổi công cụ alert.

### 5.1. Dùng ID thay vì chỉ dựa vào tên hiển thị

Định nghĩa một alert ID ổn định trong catalog, ví dụ `DB-POOL-001`. Từ ID này có thể tra:

- Alert rule và query version.
- Dashboard panel hoặc dashboard investigation.
- Runbook tương ứng.
- Service owner và escalation route.
- Test case hoặc evidence ORR.

Tên hiển thị có thể được cải thiện theo thời gian; ID giúp liên kết không bị đứt khi đổi tên. Nếu thay đổi semantics của alert, cần version hoặc migration record để người trực không nhầm hướng dẫn cũ.

### 5.2. Một alert có thể cần nhiều dashboard

Một alert có thể liên quan dashboard tổng quan và dashboard chuyên sâu. Ví dụ `QueueOldestMessageAgeHigh` có thể link đến:

- Dashboard service để xem SLI completion.
- Dashboard broker/consumer để xem partition lag và processing rate.
- Dashboard dependency để xem DB/provider saturation.

Chọn một dashboard mặc định phù hợp nhất làm link chính, rồi đặt link phụ trong runbook. Không đưa một danh sách dài URL không giải thích thứ tự sử dụng.

### 5.3. Một runbook có thể phục vụ nhiều alert liên quan

Nhiều alert cùng thuộc một failure mode có thể dùng chung runbook, nhưng phải có phần phân nhánh theo triệu chứng. Ví dụ các alert `DBConnectionAcquireTimeout`, `DBPoolSaturation` và `DBConnectionCreationFailure` có thể dẫn đến runbook database connectivity, trong đó bước đầu tiên xác định lỗi pool, network, authentication hay database capacity.

## 6. Định tuyến alert đến đúng người

Liên kết dashboard và runbook không có giá trị nếu alert không đến được người chịu trách nhiệm.

### 6.1. Ownership metadata

Mỗi alert quan trọng cần xác định:

- Service owner.
- Primary on-call và backup/escalation group.
- Dependency owner nếu alert thuộc hệ thống ngoài team.
- Business/domain owner với correctness hoặc workflow alert.
- Kênh nhận alert và lịch trực có hiệu lực.
- Incident commander path với severity cao.

Không định tuyến chỉ theo tên cá nhân dễ thay đổi. Dùng team/service ownership hoặc lịch on-call có cơ chế cập nhật.

### 6.2. Routing theo severity và service

Ví dụ policy:

| Điều kiện | Nhóm nhận | Kỳ vọng |
|---|---|---|
| Critical trên production | Primary on-call, backup và incident channel theo policy | Acknowledge nhanh, incident process |
| High trên production | Service on-call | Điều tra và cập nhật trạng thái |
| Medium/Low | Team queue hoặc ticket | Xử lý theo giờ làm việc/SLA nội bộ |
| Dependency-owned alert | Dependency on-call, đồng thời thông báo service bị ảnh hưởng | Phối hợp hai owner |
| Data correctness alert | Service owner và domain/data owner | Bảo toàn evidence, kiểm tra dữ liệu trước khi sửa |

Routing cần tránh gửi thông tin nhạy cảm vào kênh có người không được phép xem. Thông báo có thể chứa secure link thay vì payload chi tiết.

### 6.3. Acknowledge, escalation và timeout

Quy định rõ:

- Thời gian tối đa để acknowledge theo severity.
- Khi nào chuyển sang backup on-call.
- Khi nào escalation tới service/dependency owner hoặc incident commander.
- Cách xử lý khi alert không được acknowledge.
- Ai cập nhật stakeholder và incident status.

Không coi việc gửi notification là đã bàn giao. Cần có acknowledgement hoặc cơ chế escalation xác nhận đã có người tiếp nhận.

## 7. Grouping, deduplication, inhibition và silence

Một incident có thể tạo hàng trăm alert liên quan. Quản lý notification giúp người trực nhìn được vấn đề chính mà không bỏ mất tín hiệu quan trọng.

### 7.1. Grouping và deduplication

Gom alert theo service, cluster, region, dependency hoặc incident fingerprint phù hợp. Dùng stable labels để tránh một alert mới cho mỗi pod hoặc mỗi request. Tuy nhiên, không gom các vấn đề có owner hoặc hành động khác nhau thành một thông báo không thể phân biệt.

### 7.2. Inhibition

Inhibition có thể tạm suppress alert thứ cấp khi alert nguyên nhân cấp cao hơn đang firing. Ví dụ, khi toàn bộ region mất kết nối, nhiều alert từng service có thể chỉ là hệ quả. Inhibition cần giữ lại symptom hoặc alert đại diện cho tác động người dùng và có cách xem các alert bị inhibit.

### 7.3. Silence/maintenance window

Silence chỉ nên dùng có lý do, scope, owner và thời hạn. Ghi ticket/change reference và thời điểm tự hết hạn. Không silence alert correctness, security hoặc data loss một cách tùy tiện. Sau maintenance, xác minh alert đã hoạt động lại.

## 8. Ví dụ cấu hình alert có dashboard và runbook link

Ví dụ dưới đây dùng cú pháp Prometheus alerting rule để minh họa label/annotation. Tên metric, label, dashboard URL và runbook URL là giả định; cần thay bằng hệ thống thực tế.

```yaml
groups:
  - name: order-api-alerts
    rules:
      - alert: OrderApiHighErrorRate
        expr: |
          sum by (environment, region) (
            rate(http_server_requests_total{
              service="order-api",
              status=~"5.."
            }[5m])
          )
          /
          clamp_min(
            sum by (environment, region) (
              rate(http_server_requests_total{
                service="order-api"
              }[5m])
            ),
            0.001
          ) > 0.02
        for: 5m
        labels:
          severity: high
          service: order-api
          alert_id: ORD-API-001
          team: order-platform
        annotations:
          summary: "Order API error rate is above the release guardrail"
          description: >-
            5xx rate is above 2% for 5 minutes in
            {{ $labels.environment }} / {{ $labels.region }}.
            Confirm user impact and compare with the stable cohort.
          dashboard_url: "https://observability.example.invalid/d/order-api?var-region={{ $labels.region }}"
          runbook_url: "https://runbooks.example.invalid/order-api/high-error-rate"
```

Ví dụ chỉ minh họa cách gắn context. Trong triển khai thật, cần kiểm tra metric labels, biểu thức PromQL, xử lý mẫu thấp, `clamp_min`, routing và URL encoding. Đảm bảo alert rule được kiểm thử bằng dữ liệu hoặc test rule phù hợp trước production.

### 8.1. Ví dụ payload alert đã chuẩn hóa

```json
{
  "alert_id": "ORD-API-001",
  "alert_name": "OrderApiHighErrorRate",
  "status": "firing",
  "severity": "high",
  "service": "order-api",
  "environment": "production",
  "region": "region-a",
  "observed_value": "2.8%",
  "threshold": "2.0% for 5m",
  "started_at": "[UTC timestamp]",
  "owner": "order-platform-oncall",
  "dashboard_url": "[scoped dashboard link]",
  "runbook_url": "[specific runbook link]",
  "release_id": "[release identifier]"
}
```

Không đưa raw request, user ID, token hoặc dữ liệu nghiệp vụ nhạy cảm vào notification. Payload cần đủ để định tuyến và mở đúng tài liệu; chi tiết được truy cập qua hệ thống có RBAC.

## 9. Ví dụ runbook: database connection pool cạn

### 9.1. Mục đích và tác động

Alert `DB-POOL-001` phát hiện ứng dụng chờ lấy connection hoặc acquire timeout tăng. Nếu kéo dài, request có thể timeout, thread bị giữ và SLI availability/latency suy giảm.

### 9.2. Xác minh

1. Mở dashboard được link từ alert, chọn đúng service, region và time range.
2. Kiểm tra active, idle, total và pending connection cùng acquisition latency.
3. Đối chiếu API p95/p99, error rate và request rate.
4. Kiểm tra database active sessions, CPU, I/O, lock wait và query latency.
5. Xác định connection được giữ lâu, transaction dài hoặc batch/worker dùng chung pool.
6. Kiểm tra deployment/config change gần thời điểm bắt đầu alert.

### 9.3. Hành động

- Nếu DB bão hòa hoặc lock wait cao, không tăng pool. Giảm tải batch/consumer theo quyền được duyệt và escalation DBA.
- Nếu có connection leak, giữ lại thread/connection evidence theo quy trình, xác định release hoặc code path liên quan và cân nhắc mitigation đã kiểm thử.
- Nếu pool quá nhỏ trong khi DB còn headroom, chỉ thay đổi theo capacity budget và change process.
- Nếu chỉ một replica lỗi, kiểm tra config/endpoint của replica đó trước khi restart.
- Không restart toàn bộ instance đồng thời nếu có nguy cơ tạo connection storm.

### 9.4. Xác minh phục hồi

Alert chỉ được đóng khi pending/acquire timeout giảm về mức bình thường, API SLI phục hồi, database còn headroom và không có backlog hoặc lỗi thứ cấp tăng. Ghi hành động, config revision và thời điểm xác minh vào incident record.

## 10. Ví dụ runbook: queue oldest message age vượt deadline

Alert `QUEUE-AGE-002` phát hiện message cũ nhất đã chờ lâu hơn deadline nghiệp vụ.

Dashboard cần hiển thị arrival rate, processing rate, queue depth, oldest message age, consumer concurrency, retry, DLQ, partition lag và dependency latency.

Trình tự xử lý:

1. Xác định consumer group, partition, tenant/workload class và message age.
2. So sánh arrival rate với completion/processing rate để biết backlog có đang tăng không.
3. Kiểm tra consumer health, deployment version, retry và poison message.
4. Kiểm tra downstream DB/provider có đủ capacity không.
5. Nếu downstream còn headroom, tăng concurrency theo giới hạn đã kiểm thử.
6. Nếu downstream bão hòa, giảm producer hoặc giữ giới hạn consumer; không tăng worker mù quáng.
7. Phân loại DLQ và message hết hạn trước khi replay.
8. Xác minh oldest age giảm, completion SLI đạt lại deadline và DLQ không tăng bất thường.

Không đóng alert chỉ vì queue depth giảm trong khi message cũ nhất vẫn quá hạn hoặc workflow quan trọng chưa hoàn tất.

## 11. Runbook phải an toàn và cập nhật

### 11.1. Phân biệt bước đọc và bước thay đổi

Đánh dấu rõ thao tác chỉ đọc và thao tác có side effect. Các bước như xem dashboard, query metric hoặc lấy log thường là read-only; các bước restart, scale, replay, sửa dữ liệu, thay firewall hoặc rollback cần quyền và approval tương ứng.

Trước mỗi thao tác thay đổi, nêu:

- Điều kiện được phép thực hiện.
- Phạm vi tác động.
- Quyền cần có và người phê duyệt nếu cần.
- Kết quả mong đợi.
- Cách dừng/hoàn nguyên.
- Cách xác minh sau thao tác.

### 11.2. Version và ownership

Mỗi runbook cần có owner, reviewer, version, ngày review gần nhất và ngày review tiếp theo. Liên kết từ alert nên trỏ đến URL ổn định hoặc redirect được quản lý; tránh link đến trang cá nhân hoặc file cục bộ không chia sẻ được với on-call.

Khi thay đổi alert semantics, threshold, dashboard query hoặc hành động runbook, review các thành phần liên quan cùng nhau. Một alert có thể vẫn firing đúng nhưng runbook cũ đã chỉ cách thao tác không còn an toàn.

### 11.3. Link phải được kiểm tra tự động hoặc định kỳ

Có thể kiểm tra:

- URL dashboard và runbook trả về trang hợp lệ.
- Người dùng thuộc nhóm on-call có quyền truy cập.
- Dashboard mở đúng filter/time range.
- Runbook chứa alert ID hoặc alert name tương ứng.
- Owner/escalation group còn tồn tại.
- Link không chứa token hoặc secret.
- Alert không dùng runbook đã bị archive.

Link HTTP 200 chưa đủ chứng minh người trực có thể sử dụng; cần kiểm tra quyền và nội dung thực tế.

## 12. Vòng đời alert và quy trình tiếp nhận

Một alert thường đi qua các trạng thái:

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Firing: condition holds
    Pending --> Resolved: condition clears
    Firing --> Acknowledged: on-call accepts
    Acknowledged --> Investigating
    Investigating --> Mitigating
    Mitigating --> Verifying
    Verifying --> Resolved: recovery criteria pass
    Verifying --> Investigating: issue remains
    Firing --> Escalated: no acknowledgement or impact grows
    Acknowledged --> Escalated: owner/authority needed
    Escalated --> Investigating
    Resolved --> [*]
```

Tên trạng thái có thể khác theo nền tảng. Cần phân biệt trạng thái rule (`pending`, `firing`, `resolved`) với trạng thái incident (`acknowledged`, `investigating`, `mitigating`, `closed`). Alert resolved không tự động có nghĩa incident đã được xử lý và mọi action item đã hoàn tất.

### 12.1. Acknowledge và ownership transfer

Người acknowledge nhận trách nhiệm theo dõi hoặc chuyển giao có xác nhận. Khi chuyển cho team khác, ghi rõ lý do, evidence đã thu thập, hành động đã thực hiện và người nhận. Không chỉ forward notification mà không có handoff context.

### 12.2. Điều kiện đóng

Đóng alert/incident khi:

- Điều kiện firing đã hết theo cửa sổ đánh giá phù hợp.
- SLI/SLO và hành vi nghiệp vụ đã phục hồi.
- Không còn backlog hoặc lỗi tồn đọng vượt deadline.
- Mitigation không tạo ra tác động phụ.
- Evidence và timeline được ghi nhận.
- Owner xác nhận action item còn lại có người chịu trách nhiệm.

Với alert định kỳ hoặc cảnh báo trend, có thể đóng notification khi điều kiện clear nhưng vẫn tạo task theo dõi. Cần tách trạng thái kỹ thuật và trạng thái công việc.

## 13. Grouping và dependency context trong incident

Khi một dependency hỏng, nhiều service có thể phát alert đồng thời. Một dashboard incident nên hiển thị service map hoặc dependency graph, cùng timeline các symptom/cause alert.

Ví dụ, payment provider timeout có thể gây:

- Checkout success rate giảm.
- Payment request latency tăng.
- Circuit breaker mở.
- Retry queue tăng.
- Worker backlog tăng.

Người trực cần thấy đây có thể là một failure domain chung. Tuy nhiên, alert correctness hoặc duplicate payment vẫn phải được giữ lại vì nó yêu cầu hành động riêng, kể cả khi provider outage là nguyên nhân gốc.

## 14. Đo chất lượng của liên kết alert-dashboard-runbook

Không chỉ đếm số alert đã có URL. Đo xem đường đi có giúp người trực phản ứng nhanh và đúng không.

Các chỉ số có thể theo dõi:

- Tỷ lệ alert Critical/High có owner, dashboard và runbook hợp lệ.
- Tỷ lệ link mở đúng service/environment/filter.
- Tỷ lệ on-call có quyền truy cập.
- Thời gian từ notification đến dashboard mở và acknowledgement.
- Thời gian từ acknowledgement đến xác định phạm vi.
- Tỷ lệ runbook được dùng và hoàn tất theo diễn tập.
- Số alert không có hành động rõ hoặc không có owner.
- Tỷ lệ false positive, duplicate notification và alert fatigue.
- Số link hỏng hoặc runbook quá hạn review.

Không tối ưu chỉ số thời gian mở link một cách máy móc. Mục tiêu là giảm thời gian hiểu tác động và đưa ra hành động an toàn, không phải ép người trực bỏ qua bước xác minh.

## 15. Kiểm thử liên kết trước production

Kiểm thử từ góc nhìn của người nhận alert, không chỉ từ tài khoản admin đã tạo dashboard.

Các bước kiểm tra:

1. Kích hoạt alert thử nghiệm hoặc dùng test rule trong môi trường phù hợp.
2. Xác nhận notification đến đúng team, severity và lịch trực.
3. Mở dashboard link bằng quyền của on-call.
4. Kiểm tra service, environment, region, version và time range được chọn đúng.
5. Xác minh panel hiển thị dữ liệu cùng query/source với alert.
6. Mở runbook và xác nhận alert ID, triệu chứng, owner và hướng xử lý khớp.
7. Thực hiện tabletop hoặc game day với người trực không phải tác giả runbook.
8. Kiểm tra acknowledgement, escalation và handoff.
9. Xác minh tiêu chí recovery và cách đóng alert.
10. Ghi lỗi link, quyền thiếu, bước mơ hồ và action owner.

Với thao tác có rủi ro, chỉ diễn tập trong môi trường hoặc phạm vi được phê duyệt. Không cố tình làm sập dependency production chỉ để thử notification.

## 16. Ví dụ catalog liên kết alert

Một catalog giúp quản lý mối quan hệ giữa rule, dashboard, runbook và owner.

```yaml
alert_catalog:
  - id: DB-POOL-001
    name: DatabasePoolAcquireTimeout
    service: order-api
    severity: high
    owner: order-platform-oncall
    condition: "DB connection acquire timeout exceeds approved threshold"
    dashboard:
      url: "[database pool dashboard]"
      default_scope:
        environment: production
        service: order-api
        region: from_alert_labels
    runbook:
      url: "[database pool runbook]"
      version: "[reviewed version]"
    escalation:
      primary: order-platform-oncall
      secondary: database-oncall
    recovery:
      signals:
        - db_pool_pending_returns_to_baseline
        - api_sli_recovers
      close_owner: service-oncall

  - id: QUEUE-AGE-002
    name: NotificationOldestMessageAgeHigh
    service: notification-worker
    severity: high
    owner: messaging-oncall
    condition: "Oldest message age exceeds business deadline"
    dashboard:
      url: "[consumer backlog dashboard]"
      default_scope:
        environment: production
        consumer_group: from_alert_labels
    runbook:
      url: "[queue recovery runbook]"
      version: "[reviewed version]"
    escalation:
      primary: messaging-oncall
      secondary: notification-service-owner
    recovery:
      signals:
        - oldest_message_age_within_target
        - completion_sli_recovers
      close_owner: messaging-oncall
```

Đây là cấu trúc minh họa, không phải schema bắt buộc của một nền tảng. Catalog thực tế cần kiểm tra URL, owner, version và quyền truy cập. Tránh lưu thông tin bí mật hoặc danh sách cá nhân thay đổi thường xuyên trong catalog.

## 17. Checklist ORR

Reviewer cần xác nhận:

1. Alert quan trọng có ID/name ổn định, summary, description, severity và scope rõ.
2. Mỗi alert có owner/team và escalation route còn hiệu lực.
3. Dashboard link mở đúng service, environment, region, cohort và time range.
4. Dashboard hiển thị SLI/SLO, phạm vi tác động và diagnostic signals phù hợp.
5. Người trực có quyền xem dashboard và các log/trace liên quan.
6. Runbook đúng loại alert, có version, owner và review date.
7. Runbook có bước confirm, diagnose, mitigate, escalate và verify recovery.
8. Các hành động có side effect nêu rõ precondition, quyền, approval và rollback.
9. Alert grouping/inhibition không che mất symptom hoặc correctness/security signal.
10. Silence có owner, lý do, scope và expiry.
11. Acknowledge, escalation, handoff và incident closure được định nghĩa.
12. Link và quyền truy cập đã được kiểm thử bằng tài khoản on-call.
13. Alert-dashboard-runbook đã được diễn tập end-to-end.
14. Có chỉ số hoặc quy trình định kỳ kiểm tra link hỏng, owner cũ và runbook lỗi thời.

Các thiếu sót có thể chặn phát hành gồm: alert Critical/High không có owner; dashboard không thể mở bởi on-call; runbook thiếu hành động an toàn hoặc tiêu chí phục hồi; alert không có đường escalation; hoặc tín hiệu quan trọng bị suppress không có kiểm soát. Ngoại lệ cần người chấp nhận rủi ro đúng thẩm quyền, biện pháp giảm thiểu và thời hạn.

## 18. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Alert chỉ có tên metric | Người nhận không hiểu tác động | Summary/description nêu service, scope, value và threshold |
| Link dashboard về trang tổng quan | Người trực phải tự tìm filter | Truyền service, environment, region và time range an toàn |
| Dashboard không có SLI | Không biết người dùng có bị ảnh hưởng | Đặt symptom SLI ở đầu, diagnostic ở dưới |
| Runbook chỉ có lệnh | Thao tác sai hoặc gây side effect | Thêm precondition, expected result, approval và rollback |
| Alert không có owner | Không ai nhận trách nhiệm | Routing theo service/team ownership và lịch on-call |
| Nhiều alert cùng incident gửi riêng lẻ | Notification flood và alert fatigue | Grouping, deduplication và inhibition có kiểm soát |
| Silence không có expiry | Mất tín hiệu sau maintenance | Owner, reason, ticket và thời hạn tự hết |
| Link hợp lệ nhưng thiếu quyền | On-call không thể điều tra | Test RBAC bằng tài khoản on-call |
| Runbook không cập nhật theo alert | Hướng dẫn cũ và hành động nguy hiểm | Versioning và review cùng alert rule |
| Đóng alert khi rule clear | Incident hoặc backlog vẫn còn | Tách alert state khỏi incident state và verify recovery |

## 19. Duy trì liên kết theo vòng đời dịch vụ

Liên kết cần được xem là một phần của thay đổi hệ thống:

- Khi thêm alert mới, yêu cầu dashboard, runbook, owner và test link trước khi merge.
- Khi đổi metric/query, kiểm tra dashboard và runbook còn dùng đúng semantics.
- Khi đổi service owner hoặc lịch trực, cập nhật routing và escalation.
- Khi đổi dashboard, giữ URL ổn định hoặc cập nhật catalog và alert annotations.
- Khi thay đổi hành động runbook, review quyền, risk và rollback.
- Khi deprecate alert, archive catalog entry và chuyển hướng link nếu cần.
- Định kỳ diễn tập alert quan trọng và review runbook sau incident.

Có thể tự động kiểm tra catalog trong CI hoặc scheduled job: trường bắt buộc không rỗng, URL đúng định dạng, alert ID duy nhất, owner tồn tại, runbook version hợp lệ và link có thể truy cập trong môi trường kiểm thử. Kiểm tra HTTP status không thay thế kiểm thử quyền và nội dung.

## 20. Tiêu chí hoàn thành

Mối liên kết alert-dashboard-runbook sẵn sàng cho ORR khi:

1. Alert mô tả rõ điều kiện, phạm vi, severity và tác động cần xác minh.
2. Alert ID và metadata được chuẩn hóa, có service/team owner.
3. Dashboard link mở đúng filter và time range, hiển thị SLI cùng diagnostic signals.
4. Runbook tương ứng có các bước confirm, diagnose, mitigate, escalate và verify.
5. Hành động có side effect được đánh dấu và có precondition/approval/rollback.
6. Routing, acknowledgement, escalation và handoff đã được kiểm tra.
7. Grouping/inhibition/silence không làm mất tín hiệu quan trọng.
8. On-call có quyền truy cập dashboard, log, trace và runbook.
9. End-to-end test chứng minh alert đến đúng người và các link hoạt động.
10. Có owner và lịch duy trì catalog, dashboard, alert rule và runbook.

Khi alert dẫn đến dashboard đúng ngữ cảnh và runbook có thể thực thi, người trực có thể nhanh chóng xác định tác động, điều tra theo bằng chứng và chọn hành động an toàn. Đây là một phần quan trọng của khả năng phát hiện, ứng phó và bàn giao vận hành đáng tin cậy trước khi dịch vụ đi vào production.
