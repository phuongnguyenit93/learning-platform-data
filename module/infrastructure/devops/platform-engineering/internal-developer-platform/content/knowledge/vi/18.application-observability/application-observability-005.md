# Liên kết cảnh báo và hướng dẫn xử lý sự cố theo ngữ cảnh

Một lập trình viên tạo dịch vụ `billing-api` bằng golden path của **Internal Developer Platform (IDP)**. Khi hệ thống production bị chậm, điện thoại của người trực nhận thông báo: **“High latency — critical”**. Thông báo không ghi dịch vụ, môi trường, nhóm chịu trách nhiệm, khoảng thời gian, phiên bản vừa triển khai hoặc cách mở đúng logs/traces. Người trực phải hỏi đồng nghiệp, lần lượt mở nhiều dashboard rồi mới biết chậm ở `POST /invoices/{invoiceId}/pay` và phụ thuộc PostgreSQL.

Một cảnh báo như vậy có thể **phát hiện đúng triệu chứng nhưng thất bại ở bước chuyển thông tin thành hành động**. Trái lại, một cảnh báo hữu ích nói rõ điều gì đang xảy ra, ảnh hưởng đến ai, mức độ cần phản ứng, vì sao được gửi cho người nhận này, nơi xem bằng chứng và bước chẩn đoán an toàn đầu tiên. Nó đi kèm **runbook (hướng dẫn xử lý sự cố)** phù hợp với chính service, môi trường, loại lỗi và quyền của người đang trực.

Trong module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, IDP là **sản phẩm nội bộ** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua **lộ trình chuẩn (golden paths)**; service catalog quản lý danh tính và chủ sở hữu, template chuẩn hóa cấu hình quan sát, self-service API bảo vệ hành động và platform vận hành các dịch vụ dùng chung. Trong chương **Quan sát ứng dụng**, yêu cầu đặt ra là: **từ một tín hiệu bất thường, đưa đúng ngữ cảnh và hướng xử lý đáng tin đến đúng người, qua đúng kênh, với guardrail phù hợp**.

Bài học trình bày hợp đồng dữ liệu cho alert, quan hệ với catalog và on-call, chọn ngưỡng theo SLO, route/dedup, deep links an toàn, thiết kế runbook có quyết định và kiểm chứng, tích hợp workflow tự phục vụ, kiểm thử end-to-end và đo trải nghiệm người phát triển. Các API, YAML, metrics, URL và dữ liệu minh họa **không phải cấu hình production có thể chép dùng nguyên xi**; phải đối chiếu công cụ, phiên bản và chính sách thực tế của tổ chức.

## 1. Cảnh báo tốt trả lời “ai cần làm gì tiếp theo?”

**Telemetry** cho biết hệ thống đang hoạt động thế nào; **alert rule** phát hiện một điều kiện cần quan tâm; **notification** mang thông tin tới người nhận; **runbook** giúp họ ra quyết định và thực hiện bước an toàn; **incident workflow** ghi việc phối hợp đến khi tác động được khắc phục.

| Khái niệm | Vai trò | Ví dụ cho `billing-api` |
|---|---|---|
| **Metric/log/trace** | Bằng chứng kỹ thuật hoặc nghiệp vụ | Tỷ lệ request lỗi, trace database timeout |
| **Alert rule** | Xác định điều kiện cần phản ứng | Error budget burn vượt ngưỡng đã công bố |
| **Alert instance** | Một lần rule áp dụng lên đối tượng cụ thể | `HighErrorBudgetBurn` trên `billing-api/production` |
| **Alert group** | Gom các instance liên quan để giảm nhiễu | Gom nhiều pod lỗi vào một nhóm service |
| **Notification** | Đưa context qua kênh vận hành | Tin nhắn on-call có mức độ, tác động, dashboard |
| **Runbook** | Các bước xác minh, chẩn đoán, ứng phó và escalation | Kiểm tra dependency, traffic, release và an toàn rollback |
| **Incident** | Vòng đời phối hợp khắc phục ảnh hưởng | `INC-1042` có owner, timeline, trạng thái |
| **Post-incident review** | Học từ sự cố, cải tiến hệ thống | Sửa alert, instrument thêm queue age, cải thiện runbook |

Không phải mọi cảnh báo cần tạo incident và đánh thức on-call. Một thông báo về CPU tăng trong staging có thể chỉ cần vào backlog; lỗi thanh toán production ảnh hưởng người dùng trong nhiều phút có thể cần phản ứng ngay.

### 1.1. Từ phát hiện đến xử lý có kiểm chứng

~~~mermaid
flowchart LR
    A["Telemetry: SLI, logs, traces, resource health"] --> B["Alert evaluation"]
    B --> C["Enrich service, env, owner, runbook"]
    C --> D["Group / deduplicate / prioritize"]
    D --> E["Notify current on-call"]
    E --> F["Triage using context + runbook"]
    F --> G["Mitigate via authorized action"]
    G --> H["Verify user-facing recovery"]
    H --> I["Resolve + capture learning"]
~~~

Câu hỏi cuối cùng của chuỗi không phải “đã tắt alert chưa?”, mà là **ảnh hưởng người dùng đã được xử lý và những bằng chứng nào xác nhận điều đó?** Alert tự phục hồi vì metric biến mất có thể là mất telemetry, không phải dịch vụ khỏe.

## 2. Bốn nguyên tắc của cảnh báo có ngữ cảnh

1. **Có thể hành động (*actionable*):** người nhận hiểu triệu chứng, tác động, độ ưu tiên và bước đầu tiên hợp lý.
2. **Đúng chủ sở hữu:** alert dùng danh tính service và môi trường được xác minh để tìm owner/on-call hiện hành; không dựa vào một chuỗi tên team tùy ý trong telemetry.
3. **Bằng chứng có thể truy cập:** dashboard, log, trace, deployment và runbook liên kết đúng time range, service và quyền người xem.
4. **An toàn theo thiết kế:** việc mở alert không cấp thêm quyền; mọi thao tác sửa chữa vẫn phải kiểm tra IAM, policy, trạng thái và hậu điều kiện tại server.

| Cảnh báo thiếu ngữ cảnh | Cảnh báo có ngữ cảnh |
|---|---|
| “CPU > 90%” | “HTTP latency SLO burn cao ở production, CPU throttling tăng tại workload X; kiểm tra pool và recent deploy” |
| “Something failed” | “Tỷ lệ job `FAILED` tăng trên action `database.provision`, ảnh hưởng 12 yêu cầu đang chờ kết quả” |
| “Critical” không có lý do | “SEV-2: Tỷ lệ request thanh toán lỗi vượt ngưỡng trong hai cửa sổ; runbook `billing-payment-errors`” |
| Link trang chủ monitoring | Deep link theo service, environment, khoảng thời gian và route |
| Gửi tới nhóm chat chung | Gửi tới on-call hợp lệ và đường escalation dự phòng |
| Ghi “Run restart now” | Hướng dẫn kiểm tra trước/sau; thao tác khắc phục qua workflow có quyền và kiểm toán |

**Ngữ cảnh không đồng nghĩa nhồi mọi log và trace vào tin nhắn.** Notification nên ngắn, mang **metadata được phép chia sẻ** và link tới giao diện yêu cầu xác thực để xem chi tiết.

## 3. Dùng service catalog làm trung tâm liên kết

Một alert có thể được phát từ HTTP service, Kubernetes, database, Collector hoặc một synthetic probe ngoài cluster. Để định tuyến đúng, IDP cần ánh xạ chúng tới một đối tượng trong service catalog.

### 3.1. Bộ định danh nên ổn định

| Trường logic | Ví dụ | Nguồn thẩm quyền | Dùng để |
|---|---|---|---|
| `catalogEntityId` | `svc_billing_01` | Service catalog | Nối dữ liệu và owner bền vững |
| `service.name` | `billing-api` | Template/deployment đã xác minh | Tìm kiếm và nhận diện |
| `service.namespace` | `payments` | Catalog/deployment | Phân biệt tên trùng |
| `deployment.environment.name` | `production` | Deployment target | Phân loại mức ảnh hưởng |
| `component` | `http-api` hoặc `invoice-worker` | Workload registry | Chọn loại runbook |
| `tenantId` | `org-retail-01` | Trusted admission/identity | Cô lập quyền và dữ liệu |
| `clusterId` | `cluster-east-1` | Orchestrator | Drill-down tài nguyên |
| `ownerTeamId` | `team-payments` | Catalog hiện hành | Định tuyến và escalation |
| `onCallPolicyRef` | `oncall://payments-primary` | Catalog/on-call service | Xác định người trực hiện tại |
| `runbookRef` | `docs://billing/latency` | Catalog/alert registry | Hướng xử lý theo loại lỗi |

`catalogEntityId`, `tenantId`, `ownerTeamId` và `component` có thể là **thuộc tính custom nội bộ**; không được gọi chúng là OpenTelemetry semantic conventions chuẩn. Trường chủ sở hữu trong telemetry nếu do ứng dụng tự gửi **không thể dùng làm bằng chứng cấp quyền hoặc cơ sở chọn tenant**.

### 3.2. Địa chỉ để liên hệ khác với danh tính sở hữu

Một service có thể có product owner, budget owner, data owner và **operational owner**. Alert sự cố production phải đến nhóm chịu trách nhiệm vận hành/on-call, không tự động gửi cho mọi người từng phê duyệt chi phí.

Ví dụ một bước tự phục vụ tạo database được Platform Team thực thi bằng worker; database khi bàn giao thuộc `team-payments`. Sự cố cấp phát đang chạy có thể thuộc **Platform provisioning on-call**, còn sự cố query chậm trên database đã vận hành có thể thuộc **service/database operations owner**, tùy RACI công bố trong catalog.

### 3.3. Xử lý owner thay đổi

Khi `billing-api` chuyển từ `team-payments` sang `team-revenue`:

- Giữ `catalogEntityId` ổn định để không mất lịch sử metrics/traces.
- Định tuyến **alert mới** bằng owner/on-call hiện hành.
- Giữ lịch sử ownership nếu cần điều tra một incident trước khi chuyển giao.
- Không viết lại toàn bộ alert events cũ thành owner mới.
- Nếu resolver chưa có owner, route tới **fallback triage** với trạng thái `OWNER_UNRESOLVED` và tạo finding quản trị; không âm thầm bỏ cảnh báo.

## 4. Kiến trúc từ telemetry đến runbook theo ngữ cảnh

~~~mermaid
flowchart TD
    A["Application / edge / worker / database / collector"] --> B["Metrics + logs + traces backends"]
    B --> C["Alert evaluator: rules / SLO / synthetic"]
    C --> D["Alert normalizer + dedup"]
    E["Catalog: service ID, environment, owner"] --> F["Context resolver"]
    G["IAM + runbook registry + on-call schedule"] --> F
    D --> F
    F --> H["Routing / escalation / notification"]
    H --> I["Portal / CLI / on-call tool"]
    I --> J["Runbook view + scoped dashboard/log/trace links"]
    J --> K["Optional self-service remediation API"]
    K --> L["Authorization + policy + approval + audit"]
    L --> M["Worker executes safe action"]
    M --> N["Verify SLI + incident state"]
    N --> O["Post-incident feedback to catalog/runbooks"]
~~~

Sơ đồ phân biệt ba lớp:

- **Data plane:** nơi sinh và lưu telemetry.
- **Control plane:** catalog, IAM, on-call schedule, runbook registry và policy.
- **Operation plane:** alert evaluation, grouping, notification, triage, remediation và incident lifecycle.

Không nên gọi service catalog trong **đường xử lý nóng của mọi HTTP request** để lấy owner. Context resolver có thể dùng cache/read model với version và TTL rõ, kết hợp kiểm tra lại trước hành động nhạy cảm.

### 4.1. Các điểm mất thông tin cần phòng tránh

| Ranh giới | Lỗi thường gặp | Biện pháp |
|---|---|---|
| Instrumentation → backend | Thiếu service/env, label sai | Telemetry contract và post-deploy validation |
| Backend → alert evaluator | Query sai metric name, No Data | Contract test và missing-data semantics |
| Evaluator → normalizer | Trùng/replay/out-of-order | Fingerprint, event ID, version/sequence |
| Normalizer → catalog resolver | Rename service, owner cũ | Catalog ID bền vững, owner history |
| Resolver → notification | Link lộ secret, sai người nhận | Scoped link và RBAC, hạn chế payload |
| Notification → runbook | Runbook không khớp lỗi/phiên bản | Runbook registry theo alert type/profile |
| Runbook → remediation | Lệnh nguy hiểm được chạy không kiểm tra | Self-service API với IAM, guardrail, audit |
| Remediation → incident close | Alert ngừng nhưng người dùng vẫn lỗi | Xác minh SLI/synthetic/business outcome |

## 5. Lựa chọn cảnh báo: ưu tiên tác động và sự cần thiết phải phản ứng

Không phải metric nào cũng nên tạo paging alert. Nên phân loại tín hiệu dựa trên **mức ảnh hưởng, độ cấp thiết và hành động thực tế**.

| Nhóm | Tình huống | Hướng xử lý |
|---|---|---|
| **User-facing SLO** | Error budget burn, latency/freshness vượt mục tiêu | Page khi thực sự cần ứng phó nhanh |
| **Business critical** | Giao dịch không hoàn thành, dữ liệu sai hoặc trễ deadline | Page/ticket theo tác động nghiệp vụ |
| **Dependency** | Database pool cạn, queue age tăng | Điều tra hoặc cảnh báo sớm; severity theo ảnh hưởng |
| **Resource capacity** | Disk gần đầy, CPU throttling kéo dài | Capacity action theo thời gian còn lại, không máy móc page |
| **Platform infrastructure** | Telemetry gateway hoặc control plane mất khả dụng | Route tới đội vận hành nền tảng |
| **Security/guardrail** | IAM/admission policy bất thường, workload vượt scope | Tới quy trình bảo mật hoặc platform phù hợp |
| **Telemetry missing** | Metric/trace/log pipeline bị lỗi | Tuyên bố mất quan sát, không tự kết luận service khỏe |
| **Development/staging** | Synthetic test hoặc deployment regression | Notification tới chủ thay đổi, không page production mặc định |

### 5.1. Tách “page”, “ticket”, “informational”

- **Page:** cần người có thẩm quyền phản ứng ngay nhằm giảm tác động đáng kể hoặc tránh rủi ro cấp bách.
- **Ticket:** cần xử lý có kế hoạch, không nhất thiết làm gián đoạn giờ nghỉ.
- **Informational:** dùng cho bối cảnh, triển khai, owner change, recovered event; có thể không gửi notification riêng.

Một alert page phải trả lời được: **Nếu người nhận tỉnh dậy ngay, họ có hành động hợp lệ và hữu ích nào?** Nếu câu trả lời là không, nên xem lại rule, severity hoặc runbook.

### 5.2. Severity cần có nghĩa chung

Một hệ thống có thể dùng `SEV-1` đến `SEV-4` hoặc nhãn khác. Ví dụ mô hình khái niệm:

| Mức | Đặc trưng | Hành động |
|---|---|---|
| **SEV-1** | Ảnh hưởng diện rộng hoặc rủi ro nghiêm trọng với chức năng cốt lõi | Incident khẩn cấp, phối hợp nhiều nhóm |
| **SEV-2** | Suy giảm đáng kể ở production/luồng quan trọng | Page on-call, triage có mục tiêu |
| **SEV-3** | Ảnh hưởng giới hạn hoặc nguy cơ cần xử lý sớm | Ticket/on-call theo chính sách |
| **SEV-4** | Bất thường thông tin, chưa có hành động ngay | Dashboard/backlog, không page |

Đây không phải chuẩn chung bắt buộc; **ngưỡng phải được tổ chức định nghĩa bằng tác động và urgency**, không suy duy nhất từ `environment=production` hay một chỉ số CPU.

## 6. SLO và error budget: từ “đường đỏ” đến tín hiệu đáng đánh thức

Một rule “HTTP 5xx > 1% trong 1 phút” có thể báo liên tục khi traffic rất thấp, trong khi bỏ sót các luồng quan trọng bị ảnh hưởng ở phân nhóm nhỏ. Khi có **Service Level Indicator (SLI)** và **Service Level Objective (SLO)**, có thể thiết kế cảnh báo theo mức tiêu thụ **error budget**.

### 6.1. Định nghĩa SLI trước

Ví dụ với `billing-api` production:

~~~text
Eligible request:
  HTTP request thuộc các route phục vụ người dùng,
  loại traffic kiểm thử/health-check theo policy được công bố.

Good request:
  Eligible request hoàn thành đúng contract,
  không thất bại do hệ thống và đáp ứng ngưỡng khi đo latency SLI.

Availability SLI:
  good eligible requests / all eligible requests

SLO:
  99.9% availability trong một cửa sổ 28 ngày (giả định).
Error budget:
  0.1% eligible requests có thể không đạt trong cửa sổ.
~~~

Nếu tỷ lệ lỗi là 1%, với SLO giả định 99,9%, mức tiêu thụ budget nhanh gấp **10 lần** tốc độ được phân bổ đều theo cùng population. Đây là cách hiểu cơ bản của **burn rate**. Không phải mọi 4xx đều là lỗi, và `202 Accepted` chưa chắc tương đương kết quả nghiệp vụ thành công của một workflow bất đồng bộ.

### 6.2. Nhiều cửa sổ tránh nhiễu

| Quan sát | Quyết định có thể hợp lý |
|---|---|
| Spike lỗi rất ngắn với ít request | Theo dõi/thông báo, chưa chắc cần page |
| Lỗi cao liên tục trên cả cửa sổ ngắn và dài | Có thể page theo SLO burn |
| Latency tăng nhưng request volume thấp | Kiểm tra mẫu và synthetic probes |
| CPU cao nhưng SLI đạt | Capacity warning hơn là page |
| Không có traffic nhưng black-box probe lỗi | Điều tra edge, DNS, gateway |
| Metrics biến mất sau deploy | Telemetry outage, không biến thành “0 lỗi” |

**Multi-window burn-rate alert** kết hợp thời gian ngắn và dài để giảm nhiễu, nhưng ngưỡng phải theo SLO, traffic và mục tiêu phản ứng. Không chép một con số burn rate cho mọi dịch vụ mà không kiểm chứng số request và tác động.

## 7. Ví dụ rule và PromQL: giữ schema có kiểm soát

Giả sử IDP xuất một counter minh họa:

~~~text
idp_http_requests_total{
  catalog_entity_id,
  environment,
  eligible,
  outcome
}
~~~

`eligible` có giá trị `true/false` và `outcome` có giá trị `good/bad` theo SLI đã định nghĩa. Đây là **hợp đồng metrics nội bộ giả định**, không phải tên cố định của OpenTelemetry/Prometheus. Backend thật cần thống nhất instrumentation, exporter mapping, retention và quyền truy vấn.

### 7.1. Error ratio trong 5 phút

~~~promql
sum(
  rate(idp_http_requests_total{
    catalog_entity_id="svc_billing_01",
    environment="production",
    eligible="true",
    outcome="bad"
  }[5m])
)
/
sum(
  rate(idp_http_requests_total{
    catalog_entity_id="svc_billing_01",
    environment="production",
    eligible="true"
  }[5m])
)
~~~

Điều kiện cần lưu ý:

- `outcome=bad` thuộc một **tập con** của eligible requests đã định nghĩa, không phải mọi HTTP 4xx.
- Denominator bằng 0 hoặc không có dữ liệu làm phép chia **không xác định**; không tự đổi thành 0% lỗi.
- Cần xét **sample volume**, nhãn theo tenant/scope và loại service thực sự có traffic.
- Service ít traffic có thể cần cửa sổ lớn hơn hoặc synthetic/business SLI bổ sung.
- Alert rule phải test đúng hành vi khi metric series biến mất, exporter đổi tên hoặc sampling/aggregation thay đổi.

### 7.2. Phác thảo multi-window burn alert

Với error budget fraction `0.001` của SLO 99,9%, một mẫu rule khái niệm có thể yêu cầu **cả** burn rate trong 5 phút và 1 giờ cùng vượt ngưỡng đã chọn:

~~~text
burn_5m = error_ratio_5m / 0.001
burn_1h = error_ratio_1h / 0.001

IF burn_5m > selected_fast_burn_threshold
AND burn_1h > selected_fast_burn_threshold
AND eligible_request_volume_is_meaningful
THEN enter PENDING, evaluate for configured hold time
ELSE remain healthy or show INSUFFICIENT_DATA
~~~

Một hệ thống triển khai thật phải định nghĩa chính xác `hold time`, recording rules, evaluation interval, missing-data state, alert grouping và loại SLI, thay vì chỉ chuyển pseudocode sang production.

### 7.3. Alert rule theo loại workload

| Profile | Alert chính | Runbook phù hợp |
|---|---|---|
| `http-service` | Availability/latency burn, synthetic fail | `http-errors`, `http-latency`, `edge-outage` |
| `background-worker` | Terminal job failure, queue age quá deadline | `job-failures`, `queue-backlog` |
| `scheduled-job` | Missed schedule, dữ liệu quá hạn | `batch-freshness` |
| `provisioning-workflow` | Yêu cầu cấp tài nguyên lỗi hoặc kẹt quá SLA | `provisioning-failure`, `stuck-request` |
| `telemetry-pipeline` | Collector drop/export failure/no data | `otel-pipeline-degraded` |
| `database-dependency` | Pool wait, query errors, storage saturation | `db-connection-saturation` |

Không dùng cùng một alert “HTTP requests bằng 0” cho service batch chỉ chạy ban đêm. **Workload profile quyết định điều kiện bình thường**, bao gồm cách diễn giải sự vắng mặt dữ liệu.

## 8. Hợp đồng metadata cho một alert có thể hành động

Một alert cần giữ thông tin đủ để xác định **đối tượng, triệu chứng, tác động, thời điểm, bằng chứng và hướng xử lý**.

| Nhóm | Trường minh họa | Vai trò |
|---|---|---|
| **Identity** | `alertRuleId`, `alertInstanceId`, `fingerprint` | Nhận diện rule và dedup instance |
| **Scope** | `tenantId`, `catalogEntityId`, `environment`, `component` | Phân loại đúng service/workload |
| **Time** | `startsAt`, `observedAt`, `lastEvaluatedAt`, `endsAt` | Khoảng sự cố và độ mới |
| **Severity/impact** | `severity`, `symptom`, `sloRef`, `burnRate` | Tại sao cần phản ứng |
| **Metric context** | `window`, `threshold`, `observedValue`, `sampleCount` | Có đủ bằng chứng để đánh giá không |
| **Ownership** | `ownerResolutionRef`, `onCallPolicyRef` | Đúng người nhận hiện tại |
| **Evidence** | `dashboardRef`, `logsRef`, `traceSearchRef`, `deployRef` | Đi từ alert tới chẩn đoán |
| **Guidance** | `runbookRef`, `runbookVersion`, `firstSafeStep` | Đúng hướng xử lý |
| **History** | `incidentId`, `relatedAlertRefs`, `correlationId` | Gom sự cố và phối hợp |

### 8.1. JSON envelope minh họa

~~~json
{
  "alertRuleId": "http.high-error-budget-burn.v2",
  "alertInstanceId": "alrt_2042_1",
  "fingerprint": "fp_billing_prod_highburn",
  "state": "FIRING",
  "severity": "SEV-2",
  "scope": {
    "tenantId": "org-retail-01",
    "catalogEntityId": "svc_billing_01",
    "serviceName": "billing-api",
    "environment": "production",
    "component": "http-api"
  },
  "condition": {
    "reasonCode": "AVAILABILITY_BURN_RATE",
    "sloRef": "slo://svc_billing_01/prod/availability",
    "evaluationWindow": "1h",
    "observedValue": 13.4,
    "unit": "burn_rate_multiplier",
    "threshold": 10,
    "sampleCount": 34000
  },
  "times": {
    "startsAt": "2026-12-01T09:00:00Z",
    "lastEvaluatedAt": "2026-12-01T09:06:00Z"
  },
  "guidance": {
    "runbookRef": "runbook://http/high-error-budget-burn/v2",
    "firstSafeStep": "Kiểm tra route/region và deployment mới nhất."
  },
  "links": {
    "dashboardRef": "dashboard://svc_billing_01/prod",
    "logsRef": "logs://svc_billing_01/prod",
    "tracesRef": "traces://svc_billing_01/prod"
  },
  "ownerResolutionRef": "oncall://service/svc_billing_01/prod"
}
~~~

Đây là **schema khái niệm**. `observedValue` và `threshold` trong ví dụ thể hiện một mức burn rate minh họa, không mô tả phép tính thống kê cụ thể của backend. Các giá trị như incident priority có thể được xác nhận sau triage chứ không phải chỉ do alert tự quyết định.

### 8.2. Labels khác annotations

Trong hệ sinh thái Prometheus-compatible, nhiều cấu hình phân biệt **labels** dùng định danh/group/routing với **annotations** chứa mô tả/link. Nguyên tắc thực tế:

- Labels có số lượng giá trị hữu hạn, ổn định, có ý nghĩa như `service_id`, `environment`, `severity`, `rule_id`.
- Không dùng `trace_id`, `request_id`, raw error text, timestamp động hay URL có query động làm labels.
- Link dashboard, runbook, tóm tắt triệu chứng, mô tả và mã lý do có thể nằm trong annotations/notification payload được lọc.
- **Đừng đưa secret hoặc nội dung raw logs vào annotation**; các hệ thống downstream có thể ghi và phát tán.

`fingerprint` được tính theo tập nhãn ổn định cần được định nghĩa rõ: thay đổi dynamic label liên tục sẽ biến cùng sự cố thành nhiều alert instance.

## 9. Routing và escalation: đúng người, đúng thời điểm

Routing nên dựa trên **catalog service ID, environment, alert category, severity và owner/on-call hiện hành**. Người phát telemetry không được tự khai `sendTo=team-admin` để chuyển alert sang tenant khác.

### 9.1. Ma trận routing minh họa

| Alert | Môi trường | Nhóm chịu trách nhiệm | Kênh |
|---|---|---|---|
| HTTP SLO burn ở `billing-api` | Production | Service on-call của `billing-api` | Page khi đạt điều kiện |
| HTTP regression | Staging | Owner/nhóm vừa deploy | Chat/ticket |
| Provisioning worker stuck | Platform control plane | Platform provisioning on-call | Page/ticket theo tác động |
| Collector export errors | Shared observability | Platform observability on-call | Page nếu mất diện rộng |
| DB managed service storage pressure | Production | DB operations/service owner theo RACI | Cảnh báo sớm và escalation |
| Preview TTL sắp hết | Preview | Người yêu cầu/owner theo policy | Informational, không page |
| Owner chưa xác định | Bất kỳ | Triage fallback có trách nhiệm | Ticket/alert metadata governance |

### 9.2. Fallback và chuyển giao

- Không tìm thấy on-call → route tới **fallback triage được công bố**, ghi finding `ONCALL_RESOLUTION_FAILED`.
- On-call không phản hồi trong SLA → escalate theo lịch/phạm vi, không broadcast vô hạn.
- Alert cần nhiều nhóm → một **incident coordinator** có thể phối hợp thay vì hai đội độc lập cùng chạy mitigation.
- Service đổi owner → alert mới route theo current ownership; incident đang mở có quy trình handover minh bạch.
- Hệ thống on-call tạm lỗi → notification retry có giới hạn, kênh fallback và dấu vết delivery.

Không phụ thuộc vào việc actor có biết URL bí mật hoặc email cá nhân để đọc alert. Quyền vào dashboard/log/trace vẫn được kiểm tra khi mở.

## 10. Grouping, deduplication và chống alert storm

Một sự cố ở database có thể khiến 40 pod của 12 service cùng báo timeout. Gửi 480 tin nhắn riêng không giúp tìm nguyên nhân.

### 10.1. Chọn khóa nhóm theo ngữ nghĩa

| Khóa nhóm | Phù hợp | Rủi ro |
|---|---|---|
| `serviceId + environment + ruleId` | Triage một triệu chứng của một service | Có thể nhiều service cùng ảnh hưởng do dependency |
| `sharedDependencyId + region + incidentCategory` | Incident liên quan hạ tầng chung | Cần bằng chứng phụ thuộc đáng tin |
| `deploymentId + anomalyType` | Regression khi rollout | Deploy ID thay nhanh, dễ tách nhóm |
| `tenant + environment + severity` | Tổng hợp điều phối | Có thể gom quá rộng, mất thông tin cần hành động |

Nên lưu **alert instances** và **nhóm notification** tách biệt. Một incident có thể chứa nhiều alert groups, nhưng việc gom chỉ dựa vào thời gian gần nhau là chưa đủ để khẳng định cùng nguyên nhân gốc.

### 10.2. Dedup và trạng thái

- **Fingerprint ổn định:** cùng rule, service, environment và tập nhãn cố định thì cùng instance theo hợp đồng.
- **Event ID:** chống xử lý lặp khi queue/webhook retry.
- **Trạng thái:** phân biệt `PENDING`, `FIRING`, `ACKNOWLEDGED`, `RESOLVED` theo mô hình của từng hệ thống; `ACKNOWLEDGED` thường thuộc incident/on-call workflow, không nhất thiết là Prometheus alert state.
- **Notification grouping:** gộp/silence phù hợp trong thời gian điều tra, nhưng không xóa bằng chứng alert mới.
- **Repeat interval:** chỉ nhắc lại có mục đích khi chưa được xử lý hoặc tác động tăng, không spam.
- **Auto-resolution:** phải xét mất dữ liệu, kiểm tra SLI hoặc synthetic; metric biến mất không mặc nhiên là recovered.

### 10.3. Correlation không được làm mờ trách nhiệm

Nếu 10 service có lỗi khi database chung ngừng đáp ứng, root cause có thể thuộc Database Platform. Nhưng mỗi service vẫn có **trách nhiệm xác nhận tác động người dùng và an toàn workaround**. Incident correlation nên hiển thị dịch vụ bị ảnh hưởng, dependency chung và owner tương ứng, tránh đẩy tất cả sang một nhóm chỉ dựa trên giả thuyết chưa chứng minh.

## 11. Runbook phải trả lời một tình huống cụ thể

Runbook không nên chỉ là trang wiki ghi “Kiểm tra log rồi restart nếu cần”. Một **hướng dẫn xử lý theo ngữ cảnh** nên có:

1. **Điều kiện kích hoạt:** alert/rule/profiles nào áp dụng, môi trường nào.
2. **Tác động:** người dùng/luồng nghiệp vụ nào có thể bị ảnh hưởng.
3. **Quyền và trách nhiệm:** ai được xem bằng chứng, ai được thực hiện mitigation.
4. **Kiểm tra an toàn ban đầu:** xác minh service, environment, time window và freshness.
5. **Cây quyết định:** nếu triệu chứng A thì kiểm tra B, nếu C thì chuyển nhánh D.
6. **Hành động khắc phục:** bước hợp lệ với precondition, ảnh hưởng, rollback hoặc compensation.
7. **Xác minh hậu điều kiện:** SLI, synthetic transaction, job terminal status và resource health.
8. **Escalation:** liên hệ ai nếu không có quyền, dữ liệu thiếu hoặc tình trạng quá deadline.
9. **Bằng chứng lưu lại:** correlation/incident ID, thay đổi đã thử, kết quả và timeline.
10. **Owner và review date:** tài liệu có phiên bản, được kiểm thử và rà soát sau thay đổi.

### 11.1. Cấu trúc runbook khuyến nghị

| Phần | Nội dung cần viết |
|---|---|
| **Summary** | Vì sao alert được phát, tác động và điều kiện trigger |
| **Applicability** | Service profile, environment, rule ID, phiên bản |
| **Access requirements** | Role và đường cấp quyền an toàn |
| **Fast triage** | Kiểm tra 3–5 phút đầu |
| **Decision tree** | Nhánh giả thuyết theo bằng chứng |
| **Mitigation options** | Hành động được phép, rủi ro, giới hạn |
| **Verification** | SLI/người dùng và resource postconditions |
| **Escalation** | Owner, shared dependency team, incident commander |
| **Recovery/cleanup** | Xác minh trạng thái và tác động còn lại |
| **Post-incident** | Cập nhật alert/runbook và vấn đề cần sửa lâu dài |

### 11.2. Một runbook có nhánh quyết định

~~~mermaid
flowchart TD
    A["Alert: HTTP availability burn ở production"] --> B{"Có đủ telemetry mới + eligible traffic?"}
    B -->|Không| C["Kiểm tra ingest / synthetic / gateway"]
    B -->|Có| D["Lọc route, region, version và time"]
    D --> E{"Lỗi xuất hiện ngay sau deploy?"}
    E -->|Có| F["Đối chiếu release; đánh giá rollback có kiểm soát"]
    E -->|Không hoặc chưa rõ| G["Mở traces/logs, kiểm tra dependency"]
    G --> H{"Pool/DB/queue saturation?"}
    H -->|Có| I["Phối hợp owner dependency; giảm tác động an toàn"]
    H -->|Không| J["Điều tra logic, DNS/edge, auth và dữ liệu"]
    F --> K["Xác minh SLI/synthetic phục hồi"]
    I --> K
    J --> K
    C --> L["Tách telemetry outage khỏi service outage"]
    L --> K
    K --> M{"Tác động người dùng đã hết?"}
    M -->|Có| N["Resolve + ghi evidence"]
    M -->|Không| O["Escalate / incident coordination"]
~~~

Cây quyết định giúp người trực **đặt giả thuyết và thu thập bằng chứng**, không phải máy tự khẳng định root cause. Nếu dữ liệu không chắc chắn, runbook phải nói rõ *chưa biết*, không ép chọn nhánh nguy hiểm.

## 12. Runbook metadata có phiên bản

Để portal/CLI có thể chọn đúng hướng dẫn, runbook nên có metadata máy đọc được, bên cạnh nội dung Markdown thân thiện.

~~~yaml
# Front matter khái niệm, không phải chuẩn của mọi runbook registry.
runbook:
  id: http-high-error-budget-burn
  version: 2
  title: "Xử lý tỷ lệ lỗi HTTP làm tiêu thụ error budget"
  ownerTeamId: team-platform-observability
  appliesTo:
    alertRuleIds:
      - http.high-error-budget-burn.v2
    workloadProfiles:
      - http-service
    environments:
      - staging
      - production
  parameters:
    - catalogEntityId
    - environment
    - startsAt
    - dashboardRef
    - logsRef
    - traceSearchRef
  access:
    readPolicy: service-observability-reader
    executeRemediationSeparately: true
  guidance:
    firstSafeStep: "Xác minh tác động người dùng và mẫu đo."
    onMissingData: "Mở telemetry pipeline health."
    onUnknownOwner: "Escalate platform triage."
  review:
    reviewedAt: "2026-11-15"
    owner: platform-observability
    changePolicy: reviewed-pull-request
~~~

Runbook nên gắn **rule ID, workload profile và loại sự cố**, không chỉ tên service. Một service HTTP có thể dùng runbook chung cho lỗi 5xx, còn chi tiết đặc thù như payment correctness nằm ở extension do service team sở hữu.

### 12.1. Tránh hard-code người trực vào runbook

Tài liệu không nên viết “Gọi anh A ở số điện thoại B” như nguồn duy nhất. On-call lịch trực đổi liên tục; runbook dùng **on-call policy ref** được resolve hiện tại, kèm escalation fallback. Giữ tên owner tài liệu riêng với người đang trực.

### 12.2. Tài liệu phải được kiểm thử

- Link dashboard/log/trace mở đúng scope và không lộ thông tin không có quyền.
- Command mẫu nếu có phải phù hợp phiên bản runtime/tool.
- Các bước có tác động cần đánh dấu rõ rủi ro/quyền, dry-run khi hỗ trợ.
- Runbook có liên kết tới incident/alert samples và owner.
- Khi release/template/metric name đổi, có contract test phát hiện link/query bị hỏng.
- Sau incident, cập nhật lý do thất bại và kiểm tra runbook còn hữu ích.

## 13. Deep links an toàn: giữ đúng ngữ cảnh mà không cấp quyền ngầm

Một notification hữu ích thường có **ba liên kết**: service dashboard, log search và trace search. Chúng cần cùng phạm vi và thời gian xảy ra alert.

### 13.1. Tham số có thể truyền

| Tham số | Nguồn | Lưu ý |
|---|---|---|
| `catalogEntityId` | Catalog mapping đáng tin | Không dùng làm access token |
| `environment` | Deployment/alert scope đã xác minh | Chặn việc lẫn staging và production |
| `startsAt`, `endsAt` | Alert evaluation/time window | Có buffer trước/sau sự kiện để triage |
| `routeTemplate` | Contract label hữu hạn | Không truyền raw URL có user ID |
| `errorCode` | Mã được chuẩn hóa | Không truyền exception payload |
| `traceId` | Trace ID từ telemetry đáng tin về mặt định dạng | Vẫn phải kiểm tra quyền xem |
| `deploymentId` | Deployment record đã xác thực | Mở release diff khi phù hợp |

### 13.2. Link có scope, không nhúng credential

Ví dụ liên kết nội bộ:

~~~text
https://idp.example.internal/services/svc_billing_01/observability
  ?environment=production
  &from=2026-12-01T08%3A55%3A00Z
  &to=2026-12-01T09%3A15%3A00Z
  &view=errors
~~~

Đây là URL minh họa; hệ thống thật cần encoding đúng, domain được kiểm soát và parameter validation.

**Không đặt access token, API key, cookie hoặc secret trong URL.** Người mở link phải đăng nhập; backend kiểm tra quyền đối với service/tenant/environment/log/trace. Dù người dùng có quyền xem metrics tổng hợp, logs hoặc traces chứa dữ liệu nhạy cảm có thể cần role riêng.

### 13.3. Chống lộ qua notification/chat

- Notification gửi **summary, severity, service/environment, owner, thời gian, links**, không gửi raw request body hoặc stack trace có secret.
- Nếu chat/email có người ngoài scope, chỉ gửi metadata ở mức cho phép; chi tiết mở qua IDP auth.
- Không để hệ thống chat quyết định quyền duyệt hoặc chạy remediation chỉ vì một nút được nhấn.
- Đảm bảo URL không bị open redirect đến domain do attacker chọn.
- Alert payload phải có schema validation và chống injection khi nội dung annotation được render.

### 13.4. Khi người trực không có quyền

Thông báo phải hướng dẫn **yêu cầu quyền theo chính sách hoặc escalate tới người có quyền**, không gợi ý dùng tài khoản admin dùng chung. Có thể cung cấp quyền tạm có thời hạn nếu tổ chức hỗ trợ và có audit, nhưng cần quy trình phê duyệt phù hợp.

## 14. Runbook tương tác với self-service API: hành động an toàn theo guardrail

Một runbook có thể đề xuất **restart workload**, **rollback release**, **giảm concurrency**, **chuyển traffic**, **tăng quota** hoặc **thu hồi tài nguyên tạo dở**. Đây không chỉ là hướng dẫn đọc mà có thể là hành động có tác động, nên cần chính sách riêng.

### 14.1. Đừng biến link “Remediate” thành quyền thực thi

| Bước | Điều phải có |
|---|---|
| **Chọn hành động** | Runbook chỉ liệt kê các action đã được catalog/Platform phê duyệt |
| **Nhận dạng target** | Service/resource ID từ nguồn đáng tin; environment chính xác |
| **Xác thực actor** | Human/workload identity và session hợp lệ |
| **Authorization** | Quyền theo action, service, môi trường và thời điểm |
| **Policy/admission** | Guardrail, quota, approval nếu cần, blast radius |
| **Preview/dry-run** | Tác động dự kiến và điều kiện an toàn khi công cụ hỗ trợ |
| **Execution** | Job ID, idempotency, timeout, safe cancellation/compensation |
| **Verification** | Hậu điều kiện kỹ thuật và user-facing SLI |
| **Audit** | Actor, lý do, incident ID, approval, executor và resource |

Một người có quyền **đọc runbook** không đương nhiên được phép **rollback production**. Cũng không nên cho alert processor sở hữu credential admin đủ để chạy mọi remedial script.

### 14.2. Ví dụ API hành động có kiểm soát

~~~http
POST /v1/actions/deployment.rollback/requests
Authorization: Bearer <operator-access-token>
Idempotency-Key: d7c1c84e-cb91-47c8-90f5-9b3e84b29937
Content-Type: application/json

{
  "serviceId": "svc_billing_01",
  "environment": "production",
  "deploymentId": "deploy_2042",
  "targetVersion": "2.4.0",
  "incidentId": "inc_1042",
  "reasonCode": "MITIGATE_HTTP_ERROR_BURN"
}
~~~

Server phải **xác minh** target version có thể rollback an toàn, actor có quyền, blast radius và policy production. Nếu cần phê duyệt, response có thể là `PENDING_APPROVAL`; không coi việc nhận HTTP `202 Accepted` là đã rollback.

~~~json
{
  "requestId": "req_remediate_2042",
  "status": "PENDING_APPROVAL",
  "incidentId": "inc_1042",
  "actionId": "deployment.rollback",
  "statusUrl": "/v1/requests/req_remediate_2042"
}
~~~

Không cần triển khai auto-remediation cho mọi rule. Với một số lỗi, **bước đúng nhất là thu thập bằng chứng và chuyển người có thẩm quyền**, nhất là khi có nguy cơ mất dữ liệu hoặc ảnh hưởng phụ thuộc chung.

### 14.3. Tự động hóa có điều kiện

Một action **đã được chứng minh an toàn, có phạm vi nhỏ và có thể khôi phục** có thể được tự động hóa, nhưng vẫn cần:

- Preconditions từ trạng thái và policy hiện hành.
- Rate limit, concurrency guard và giới hạn số lần áp dụng.
- Idempotency và khả năng xác minh postconditions.
- Circuit breaker để tránh vòng lặp “alert → auto-fix → alert”.
- Tự dừng/escalate khi điều kiện không chắc chắn.
- Actor/executor và automation policy được audit.

**Không tự động chạy lệnh xóa, rollback dữ liệu hay revoke quyền trên phạm vi rộng** chỉ vì một alert ở trạng thái `FIRING`.

## 15. Vòng đời incident: từ nhận cảnh báo đến xác minh phục hồi

Alert và incident là hai đối tượng liên quan nhưng khác nhau. Một incident có thể nhận nhiều alert, và một alert có thể kết thúc trước khi root cause được giải quyết xong.

~~~mermaid
stateDiagram-v2
    [*] --> DETECTED
    DETECTED --> ACKNOWLEDGED: On-call accepts
    DETECTED --> ESCALATED: Ack timeout / no owner
    ACKNOWLEDGED --> TRIAGING: Evidence reviewed
    ESCALATED --> TRIAGING: Incident coordinator assigned
    TRIAGING --> MITIGATING: Safe plan selected
    TRIAGING --> ESCALATED: Scope/authority insufficient
    MITIGATING --> VERIFYING: Action finished or effect stabilized
    VERIFYING --> MITIGATING: SLI not recovered
    VERIFYING --> RESOLVED: User-facing recovery verified
    RESOLVED --> REVIEWING: Post-incident work
    REVIEWING --> CLOSED: Findings and follow-up recorded
    CLOSED --> [*]
~~~

**State machine minh họa**; hệ thống thật có thể có trạng thái khác, bao gồm `MONITORING`, `REOPENED` và nhiều nhánh incident severity.

### 15.1. Ai là actor ở từng bước?

| Sự kiện | Actor hoặc nguồn | Bằng chứng |
|---|---|---|
| Alert fired | Alert evaluator | Rule/version, dữ liệu đo, time window |
| Notification sent | Routing service | Recipient policy, delivery result |
| Alert acknowledged | On-call user đã xác thực | Actor, thời gian, nhóm trực |
| Incident assigned/escalated | Incident manager/role có thẩm quyền | Owner, mức độ, lý do |
| Remediation requested | Operator hoặc automation identity | Request ID, actor, target, policy |
| Remediation executed | Worker/cloud principal | Job/step, provider operation ID |
| User impact recovered | SLI/synthetic/business checks | Cửa sổ xác minh, trạng thái telemetry |
| Incident resolved | Người có quyền quản lý incident | Quyết định, kết quả và việc còn lại |

Không sửa lịch sử alert để thay “đã nhận” thành “đã xử lý” hoặc ghi rằng requester trực tiếp gọi cloud khi thực tế worker thực thi. Audit cần nối requester, approver (nếu có) và executor.

### 15.2. Tránh đóng incident vì metrics biến mất

Nếu exporter lỗi, error ratio có thể biến thành `No Data`; hệ thống có thể gỡ alert vì không đánh giá được, nhưng **không có bằng chứng dịch vụ đã phục hồi**. Runbook cần kiểm tra:

1. Telemetry có mới và đáng tin không?
2. Eligible traffic/probe còn hoạt động không?
3. User-facing SLI trở lại mục tiêu trong cửa sổ quan sát phù hợp không?
4. Business outcome và tác động người dùng đã trở lại bình thường chưa?
5. Có resource/cleanup còn tồn đọng và owner chịu trách nhiệm không?

## 16. Ví dụ xuyên suốt: HTTP latency tăng nhưng CPU vẫn xanh

Giả sử lúc **09:00 UTC** người dùng production bắt đầu bị chậm trên `billing-api`. Pod vẫn `4/4 Ready`, CPU khoảng 24%, nhưng p95 latency tăng lên 1,8 giây và tỷ lệ lỗi tăng. Một số traces cho thấy thời gian chờ pool kết nối PostgreSQL lớn.

### 16.1. Notification có ngữ cảnh

~~~text
SEV-2 | HTTP availability/latency impact
Service: billing-api (svc_billing_01)
Environment: production
Owner: Payments on-call (resolved from catalog)
Started: 2026-12-01 09:00 UTC
Symptom: SLO burn elevated; POST /invoices/{invoiceId}/pay is affected
Evidence: elevated DB connection-pool wait; app CPU not saturated
Change context: deployment deploy_2042 at 08:55 UTC
Runbook: http-high-error-budget-burn/v2
Links: service dashboard | filtered logs | trace search | recent deployments
First safe step: verify eligible traffic and route/region breakdown
Incident: inc_1042
~~~

Dữ liệu là giả định để minh họa cấu trúc; bằng chứng `DB connection-pool wait` nên được gắn nhãn **giả thuyết điều tra**, không biến thành root cause đã được xác nhận.

### 16.2. Các bước xử lý hợp lý

| Mốc | Hành động | Bằng chứng/ra quyết định |
|---|---|---|
| 09:01 | On-call nhận alert và mở dashboard | Đúng service/env, time range, rule, SLO |
| 09:02 | Xem request volume/route/version | Lỗi chủ yếu ở route thanh toán và release mới |
| 09:03 | Mở traces/logs có correlation | Pool acquisition wait tăng, không có secret trong log |
| 09:04 | Đối chiếu DB connections và deploy diff | Xác định khả năng đổi pool configuration |
| 09:05 | Cùng service owner đánh giá rollback hoặc giảm concurrency | Quyền, blast radius, dữ liệu và preconditions |
| 09:06 | Gửi remediation request qua API có guardrail | Có request/job ID, theo dõi tiến độ |
| 09:08 | Xác minh SLI/synthetic/queue age | Tác động giảm và không còn regression mới |
| 09:12 | Chuyển incident sang review | Ghi evidence, hành động, việc cần sửa |
| Sau sự cố | Cải tiến config test và runbook | Phòng lỗi lặp và giảm thời gian chẩn đoán |

### 16.3. Trường hợp ngược: CPU cao nhưng SLI tốt

Nếu CPU 90% do batch traffic, error ratio và latency vẫn đạt SLO, runbook theo hướng **capacity assessment** thay vì page payment outage. Bước đầu là kiểm tra throttling, headroom, queue backlog, thời gian còn tới deadline, kế hoạch scale và ảnh hưởng tới tenant khác. Một trạng thái tài nguyên xấu là **bằng chứng rủi ro**, không phải tự động là sự cố khách hàng.

## 17. Alert và runbook cho IDP self-service workflow

IDP không chỉ vận hành ứng dụng của developer; bản thân nền tảng còn có **request workflows** như tạo namespace, cấp database, tạo repository hoặc triển khai.

Một request `POST /v1/actions/database.provision/requests` có thể trả HTTP `202 Accepted`, nhưng job chạy sau phê duyệt và có thể thất bại. Do đó cần cảnh báo khác với SLO của HTTP API nhận request.

| Triệu chứng | SLI/metric | Runbook/owner |
|---|---|---|
| Request chờ duyệt quá thời hạn | `approvalDueAt`, pending age | Approval workflow/team chịu trách nhiệm |
| Queue quá lâu không có worker claim | Oldest queue age, executor capacity | Platform workflow on-call |
| Provider trả quota/rate limit | Provider error code/attempts | Platform capacity/provider triage |
| Resource tạo xong nhưng catalog chưa cập nhật | Reconciliation mismatch | Catalog provisioning runbook |
| Compensation thất bại, còn resource | `cleanupStatus=NEEDS_ATTENTION` | Platform cleanup operator |
| Approval thiếu bằng chứng/đổi policy | Admission revalidation denied | IAM/policy owner |
| Người dùng không thể tự xem tiến độ | Status API/portal outage | IDP API on-call |

### 17.1. Runbook nên nối tới request ID và trạng thái thật

Một alert `provisioning-job-stuck` cần có `requestId` và `jobId` trong **audit/logs/traces hoặc metadata điều tra có quyền**, nhưng **không nên đưa request ID vào metric label có cardinality cao**. Notification nhóm có thể chỉ hiển thị số request bị ảnh hưởng và link tới dashboard/query đã lọc, không phát toàn bộ resource IDs cho chat rộng.

Không đổi `FAILED` thành `CANCELLED` hoặc tuyên bố cleanup xong khi provider vẫn còn tài nguyên; runbook phải phân biệt **dừng job, thao tác bù và deprovision** theo hợp đồng request workflow.

## 18. Tích hợp portal, CLI, API và notification nhất quán

Một developer có thể nhận alert qua chat nhưng mở portal; on-call có thể dùng CLI; incident manager dùng API. Tất cả cần **cùng một sự thật nghiệp vụ và chính sách quyền**, dù biểu diễn khác nhau.

### 18.1. API truy vấn alert theo role

~~~http
GET /v1/alerts/alrt_2042_1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~json
{
  "alertId": "alrt_2042_1",
  "state": "FIRING",
  "severity": "SEV-2",
  "catalogEntityId": "svc_billing_01",
  "environment": "production",
  "symptom": "AVAILABILITY_BURN_RATE",
  "startsAt": "2026-12-01T09:00:00Z",
  "runbookRef": "runbook://http/high-error-budget-burn/v2",
  "links": {
    "dashboard": "/services/svc_billing_01/observability?environment=production",
    "history": "/v1/alerts/alrt_2042_1/events"
  }
}
~~~

API minh họa trả **projection theo actor**. Quyền xem alert summary khác quyền xem raw logs/traces, incident notes và remediation history. Client không được dùng `role=platform-admin` trong query để nâng quyền.

### 18.2. CLI hoặc portal hỗ trợ triage

~~~text
$ idp alert get alrt_2042_1
Status: FIRING
Service: billing-api / production
Severity: SEV-2
Owner: Payments on-call
Runbook: http-high-error-budget-burn/v2
Evidence: https://idp.example.internal/services/svc_billing_01/observability

$ idp incident get inc_1042
Status: TRIAGING
Related alerts: alrt_2042_1
Next safe step: inspect route and dependency latency
~~~

Các lệnh chỉ để hình dung trải nghiệm, **không khẳng định một CLI đã được triển khai**. Portal và CLI phải nhận dữ liệu từ API có phân quyền; cả hai không được tự ra quyết định về owner hoặc quyền remediation bằng cache local.

### 18.3. Acknowledge là lệnh có side effect

~~~http
POST /v1/incidents/inc_1042/acknowledge
Authorization: Bearer <oncall-access-token>
Idempotency-Key: 4b6341da-54ea-442c-8c5c-4f0348072547
Content-Type: application/json

{
  "expectedVersion": 5,
  "note": "Đã tiếp nhận, đang kiểm tra database dependency."
}
~~~

Backend xác thực actor/on-call, kiểm tra status/version và ghi audit. Nếu hai người acknowledge đồng thời, dùng compare-and-swap hoặc điều kiện tương đương để phân xử. Retry cùng idempotency key không nên sinh hai notification không cần thiết.

## 19. Bảo vệ thông tin nhạy cảm và ranh giới tin cậy

Alerts thường được gửi qua nhiều hệ thống: metrics backend, alert manager, chat/email, incident tool, portal và mobile notifications. Đây là một **chuỗi truyền dữ liệu có nguy cơ rò rỉ**.

### 19.1. Những gì được phép có trong notification

**Thường hữu ích:** service/tenant scope đã lọc, environment, severity, rule ID, thời gian, symptom, mức tác động tổng hợp, owner và link được phân quyền.

**Không nên gửi trực tiếp:** token, secret, raw log body, stack trace chứa dữ liệu, tên người dùng/khách hàng không cần thiết, query string có PII, connection string hoặc payload nghiệp vụ nhạy cảm.

Ngay cả **resource ID hoặc đường dẫn nội bộ** có thể nhạy cảm trong tổ chức đa tenant; nên có projection theo kênh và nhóm người nhận.

### 19.2. Độ tin cậy của dữ liệu label

- Tenant/service identity dùng để route phải đến từ admission/deployment mapping đáng tin, không chỉ là OTel resource attribute tự khai.
- Alert từ workload chưa đăng ký nên đi vào **quarantine/triage**, không được tự chọn on-call của service khác.
- Header `traceparent` hoặc correlation ID không phải bằng chứng người gọi có quyền.
- Webhook phải xác minh nguồn, chữ ký/credential phù hợp, chống replay và giới hạn rate.
- Event từ queue có thể trùng/đến muộn; trạng thái incident phải có version/guard.
- Annotation do user nhập cần escape/sanitize khi render để tránh injection.

### 19.3. Links không phải quyền

Biết `alertId`, `incidentId` hoặc `runbookRef` không có nghĩa được đọc logs hay chạy action. Mọi truy vấn kiểm tra object/tenant/role và môi trường; việc chia sẻ link trong chat chỉ giúp **định vị thông tin**, không cấp đặc quyền.

## 20. Vòng đời runbook-as-code và alert-as-code

Nếu một template tạo 100 service nhưng phải lập từng alert và runbook bằng tay, IDP chưa cung cấp năng lực self-service bền vững.

### 20.1. Telemetry profile gắn rule/runbook mặc định

~~~yaml
# Pseudoconfiguration của platform registry.
observabilityProfile:
  id: http-service-v2
  version: 2
  identity:
    source: verified-service-catalog
    required: [catalogEntityId, environment, workload]
  slo:
    owner: service-team
    objective: service-owned
    denominator: explicitly-defined-eligible-requests
  alerts:
    - ruleId: http.high-error-budget-burn.v2
      classification: user-impact
      runbookRef: runbook://http/high-error-budget-burn/v2
      routeBy: [catalogEntityId, environment, currentOnCall]
    - ruleId: http.telemetry-missing.v1
      classification: observability-quality
      runbookRef: runbook://otel/missing-telemetry/v1
      routeBy: [catalogEntityId, environment, platformTriage]
  links:
    dashboard: generated
    logs: generated
    traces: generated
  validation:
    - alertRuleQueriesExist
    - severityPolicyKnown
    - runbookLinkAccessible
    - onCallResolvable
    - noSecretInNotification
    - syntheticAlertAndDeliveryTest
~~~

YAML này là **khung hợp đồng**, không phải cấu hình Grafana, Alertmanager hoặc Prometheus được xác nhận hợp lệ. Công cụ hiện thực phải định nghĩa schema, controller/generator, quyền ghi, thông báo lỗi và migration.

### 20.2. Pipeline phát hành rule/runbook

1. **Code review:** mục đích alert, SLI, risk, runbook, owner, severity và nhãn.
2. **Static validation:** schema, rule syntax, metric names, label budgets, links, policy.
3. **Synthetic alert evaluation:** dùng fixture có traffic/error đã biết để kiểm chứng firing/resolution.
4. **Routing preview:** cho biết alert sẽ tới ai theo catalog/on-call hiện hành, không gửi thực ngoài ý muốn.
5. **Staging test:** xác minh notification và runbook với workload thử nghiệm.
6. **Progressive rollout:** enable theo service profile/cluster, giám sát alert noise và delivery.
7. **Feedback:** đo false positives, missed incidents, runbook failures và user effort.
8. **Versioning/rollback:** giữ khả năng quay về rule/runbook cũ khi metric mapping đổi.

### 20.3. Tránh quản lý thủ công không kiểm soát

Một đội có thể thêm alert nghiệp vụ riêng, nhưng cần cơ chế extension có review và budget. Không để “mỗi service có 300 cảnh báo” vì copy template hoặc tạo query mới mà không nêu hành động. Quy tắc hữu ích: **mỗi page alert cần một owner và runbook có tác dụng**.

## 21. Thực hiện drill và kiểm thử khả năng hành động

Một runbook được viết kỹ vẫn có thể sai vì lệnh hết hiệu lực, link 403, owner không đúng hoặc metric đã đổi tên. Kiểm thử phải **đi qua toàn bộ hành trình alert → người nhận → hướng dẫn → bằng chứng → quyết định**.

### 21.1. Ma trận kiểm thử liên kết alert và runbook

| Tình huống | Kết quả mong đợi | Cần xác minh |
|---|---|---|
| Error budget burn thực sự vượt ngưỡng | Rule firing theo cửa sổ đã định nghĩa | SLI numerator/denominator đúng |
| CPU cao nhưng user-facing SLI ổn | Không page user-impact thiếu căn cứ | Capacity policy riêng |
| Job bất đồng bộ `FAILED` sau HTTP `202` | Provisioning alert theo terminal outcome | Không suy API 202 là đã xong |
| Synthetic check thất bại trước ingress | Route tới edge/service đúng | App 5xx metric có thể không tăng |
| Collector mất dữ liệu | Alert telemetry degraded, không auto resolve incident | No Data semantics |
| App đổi metric name | Contract test phát hiện | Rule không im lặng |
| Service production và staging trùng tên | Alert tách đúng environment | Routing và query scope |
| Hai tenant cùng service.name | Không trộn alert hoặc dữ liệu | Verified catalog ID/tenant |
| Service đổi owner | Alert mới tới on-call hiện hành | Owner resolution/history |
| Không có owner/on-call | Fallback triage nhận và có finding | Không drop alert |
| Nhiều pod của một service lỗi | Alert được group hợp lý | Không spam từng pod |
| DB chung lỗi gây nhiều services ảnh hưởng | Có correlation và coordinator nhưng vẫn giữ impacts | Không khẳng định root cause sai |
| Alert webhook gửi trùng | Một incident update/notification theo dedup policy | Fingerprint/eventId |
| Notification đến sau khi incident resolved | Không khôi phục sai trạng thái | Version/guard, event timestamp |
| Runbook URL đổi | Link test thất bại và có redirect/migration | Không gửi link chết |
| Người được page thiếu quyền logs/traces | Có đường xin quyền/escalate an toàn | Không lộ dữ liệu qua notification |
| Người khác biết alert ID | Backend từ chối truy vấn ngoài scope | Object-level authorization |
| Runbook đề nghị rollback prod | API kiểm tra quyền/policy và target | Link không bypass guardrail |
| Remediation request retry | Một workflow, cùng request ID | Idempotency |
| SLI phục hồi nhưng telemetry mất dữ liệu | Không đóng incident chỉ vì No Data | Independent checks |
| Incident được acknowledge cùng lúc | Một transition có hiệu lực | CAS/version và audit |
| Runbook dựa vào một trace bị sampling bỏ | Hướng dẫn phương án dùng logs/metrics | Không coi thiếu trace là không lỗi |
| Alert liên quan request ID nhạy cảm | Notification chỉ gửi metadata đã lọc | Không PII/secret leakage |
| Preview hết TTL | Không page production, runbook theo lifecycle | Phân loại workload và env |

### 21.2. Diễn tập task-based với developer

Một bài drill hữu ích:

~~~text
Tình huống: deploy mới khiến p95 latency tăng,
request-error budget burn vượt ngưỡng, CPU vẫn bình thường.

Người tham gia được cung cấp đúng notification thường gặp.
Họ không được nói trước nguyên nhân gốc.

Cần quan sát:
  - Có tìm đúng service/environment không?
  - Có biết vì sao chính mình nhận alert không?
  - Có mở được dashboard/log/trace/runbook không?
  - Có phân biệt SLO impact với CPU capacity không?
  - Có đưa ra giả thuyết có bằng chứng không?
  - Có biết hành động nào cần approval hoặc escalation không?
  - Có xác minh SLI sau remediation không?
~~~

Đội nền tảng cần ghi **thời gian tìm được bằng chứng đầu tiên, số bước điều hướng, thao tác bị 403, câu hỏi phải nhờ hỗ trợ và quyết định sai**. Đây là đầu vào để sửa alert/runbook, không dùng bài drill làm thước đo cá nhân thiếu bối cảnh.

## 22. Chỉ số chất lượng: giảm thời gian để hành động, không chỉ giảm số alert

Một mục tiêu “càng ít alert càng tốt” có thể khiến đội nền tảng tắt cả cảnh báo quan trọng. Cần đo **khả năng phát hiện, định tuyến và xử lý đúng**.

| Chỉ số | Câu hỏi |
|---|---|
| % paging alerts có service ID, env, owner và runbook hợp lệ | Thông báo có đủ context không? |
| % runbook links mở thành công theo quyền người nhận | Người trực có dùng được hướng dẫn không? |
| % alerts được route đúng on-call ở thời điểm phát | Catalog resolution có đúng không? |
| Time-to-acknowledge p50/p95 | Người nhận có được thông báo kịp không? |
| Time-to-first-useful-diagnosis | Mất bao lâu để có giả thuyết và bằng chứng? |
| Time-to-mitigation / user-impact recovery | Người dùng phục hồi khi nào? |
| Tỷ lệ alerts phải escalated vì thiếu quyền/owner | Ranh giới truy cập có gây bế tắc? |
| Số duplicate notifications trên một incident | Grouping/dedup có hiệu quả? |
| Tỷ lệ alert no-data hoặc false positives | Threshold/data quality có ổn? |
| Tỷ lệ incident quan trọng không có alert trước khi người dùng báo | Có lỗ hổng phát hiện nào? |
| % remediation actions có audit, kết quả và verification | Hành động có an toàn, truy vết được? |
| Số runbooks không được review hoặc link chết | Hướng dẫn có đang hỏng dần? |
| Sự hài lòng của developer/on-call với notification | Giảm cognitive load thực sự không? |
| Alert volume per service/profile và chi phí query | Cấu hình mặc định có bền vững? |

Cần đánh giá các chỉ số theo mức rủi ro/service profile; một đội ít page vì service ổn không nên bị so sánh đơn giản với đội phụ trách hệ thống nhiều traffic. Không biến dữ liệu on-call thành giám sát hiệu suất cá nhân ngoài mục đích cải tiến vận hành.

## 23. Những sai lầm thiết kế thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Alert ghi “critical” mà không có service/env | Không biết điều tra ở đâu | Contract metadata bắt buộc |
| Gửi mọi cảnh báo vào một kênh chung | Alert fatigue và không ai sở hữu | Catalog owner/on-call routing |
| Dùng nhãn owner do app tự gửi để quyết định quyền | Spoofing/cross-tenant leakage | Trusted identity mapping |
| Một rule CPU threshold page mọi service | Nhiều page không có tác động người dùng | SLO/impact-based rules |
| Không định nghĩa SLI denominator | Burn rate sai | Tài liệu hóa eligible requests |
| 0 traffic được báo là 0% lỗi | Che outage trước app | No Data và synthetic checks |
| Gom toàn bộ service vào một incident do cùng thời điểm | Che blast radius và root cause thật | Evidence-based correlation |
| Thêm trace ID vào alert labels | Alert fingerprint thay liên tục | Stable labels và trace link ở annotations |
| Runbook ghi “restart ngay” | Có thể làm sự cố nặng hơn | Triage, precondition, guardrail và verification |
| Link runbook mở 403 cho người trực | Chậm xử lý | E2E role-based link test |
| Chat notification chứa raw logs/credentials | Rò rỉ secrets | Summary tối thiểu, link có auth |
| Acknowledge được coi là khắc phục | Incident vẫn ảnh hưởng | Tách ack, mitigation và recovery |
| Alert tự resolved khi metric mất | Che telemetry outage | Data-quality alert và validation |
| Auto rollback chỉ vì rule firing | Tác động production không kiểm soát | IAM/approval/target guards |
| Owner đổi nhưng route tới team cũ | Không phản ứng đúng người | Current owner resolver |
| Runbook không có version/review | Lệnh cũ, query sai | Runbook-as-code và contract tests |
| Provisioning API 202 được coi request hoàn tất | Che job lỗi/kẹt | Terminal outcome/time-to-ready |
| Không lưu incident/remediation context | Không truy vết và cải thiện được | Event IDs, audit, job/request refs |
| Dashboard và alert dùng môi trường khác nhau | Triage sai | Một service/environment contract |
| Chỉ đếm alert volume để đánh giá | Khuyến khích tắt cảnh báo cần thiết | Đo detection, diagnosis, recovery, UX |

## 24. Checklist trước khi phát hành alert và runbook mới

Với một action/golden path mới của IDP, hãy kiểm tra:

1. **Mục tiêu:** alert có phục vụ một hành động hoặc quyết định cụ thể không?
2. **SLI/condition:** nguồn dữ liệu, unit, denominator, time window và No Data semantics đã được định nghĩa chưa?
3. **Mức độ:** page, ticket hay informational có phù hợp tác động và urgency không?
4. **Định danh:** catalog entity, tenant, environment, component có lấy từ nguồn đáng tin không?
5. **Owner:** ai nhận, lịch trực nào, fallback khi resolver lỗi, escalation khi không ack?
6. **Metadata:** alert có symptom, startsAt, observed value, threshold, severity và links tối thiểu không?
7. **Grouping:** fingerprint/labels ổn định, event retry và alert storm được xử lý không?
8. **Runbook:** có fast triage, decision tree, an toàn, hậu điều kiện, escalation và review date không?
9. **Links:** dashboard/log/trace/deploy có cùng time range, đúng scope và kiểm tra quyền không?
10. **Bảo mật:** payload/chat/webhook có loại secret, PII và dữ liệu nội bộ không cần thiết không?
11. **Remediation:** action nào có thể gọi qua self-service API; IAM/policy/approval/compensation có đủ không?
12. **Incident lifecycle:** ack khác resolved, có user-facing recovery verification và audit không?
13. **Vận hành:** alert engine/on-call/chat outage, notification trùng và owner change đã có test chưa?
14. **Tính bền vững:** rule/runbook version, metric mapping, ownership và migration có được quản lý như code không?
15. **Developer experience:** người mới tham gia team có thể tự hiểu alert và đến bước xử lý hợp lý mà không phải hỏi Platform Team không?

### Bài tập thực hành: từ cảnh báo tới hành động trong preview và production

IDP cung cấp golden paths **“Tạo HTTP service”**, **“Tạo background worker”** và **“Tạo preview environment”**. Một logical service `billing-api` có API production, worker sản xuất hóa đơn và hai preview cho pull request. Các thành phần cùng dùng OpenTelemetry nhưng có SLO và owner khác nhau.

Giải quyết năm tình huống:

**A — Lỗi thanh toán production:** Error budget burn tăng trên route `/invoices/{invoiceId}/pay`. Thiết kế alert theo SLI, scope service/env/route, severity, owner on-call, deep links logs/traces và runbook có bước kiểm tra an toàn đầu tiên.

**B — Queue worker tăng:** Queue depth tăng nhưng age còn dưới deadline và tỷ lệ job hoàn thành vẫn đạt. Phân biệt capacity warning với paging alert; đề xuất điều kiện chuyển mức khi end-to-end completion SLI giảm.

**C — Preview hết TTL:** Preview đã được cleanup đúng policy nhưng alert “pod disappeared” vẫn firing. Đề xuất workload-aware condition và route informational, không page production.

**D — Owner đổi khi alert đang firing:** Từ `team-payments` sang `team-revenue`. Thiết kế owner resolution, handover incident đang mở và lưu audit lịch sử mà không viết lại events cũ.

**E — Một người nhận notification nhưng không có quyền logs:** Giữ thông tin nhạy cảm khỏi chat; cung cấp link yêu cầu xác thực/ủy quyền hoặc escalation, không đề nghị dùng admin token chung.

Đầu ra cần có: một **alert contract** gồm identity, scope, symptom, severity, owner, time, evidence và runbook; một **decision tree** cho HTTP error; một **routing matrix** cho production/staging/preview; một API remediation có guardrail; và ít nhất mười kiểm thử bao gồm retry, stale owner, No Data, label spoofing, trace sampling và truy cập trái quyền.

**Liên kết cảnh báo với hướng dẫn xử lý theo ngữ cảnh là bước chuyển từ “biết có vấn đề” sang “biết ai được làm gì, dựa trên bằng chứng nào”.** Khi IDP kết hợp alert rules, service catalog, on-call resolver, runbook-as-code, deep links được phân quyền và self-service remediation có kiểm soát, đội phát triển nhận được thông tin vừa đủ để phản ứng nhanh, còn Platform Team giảm alert noise mà không đánh đổi an toàn và khả năng kiểm toán.
