# Thiết kế cảnh báo và thông tin hỗ trợ xử lý sự cố tích hợp

Lúc 10:15, hệ thống ERP của một đối tác gọi `POST /v1/orders`. Sau 8 giây, client báo timeout; phía đối tác không biết đơn hàng đã được tạo hay chưa. Hai phút sau, một số khách hàng khác bắt đầu gặp `503` và `429`. Đội vận hành nhận nhiều cảnh báo CPU, hàng đợi, lỗi gateway và latency nhưng không biết cảnh báo nào quan trọng nhất, ai chịu trách nhiệm xử lý, hoặc phải yêu cầu đối tác cung cấp thông tin gì mà **không làm lộ access token hay dữ liệu người dùng**.

Vấn đề này cho thấy **khả năng quan sát không tự biến thành năng lực ứng phó sự cố**. Logs, metrics, traces và audit giúp nhìn thấy hệ thống; để xử lý được sự cố tích hợp, cần có **quy tắc phát cảnh báo đủ ý nghĩa, phân công trách nhiệm, ngữ cảnh chẩn đoán, runbook, kênh liên hệ và thông điệp hỗ trợ phía gọi**.

Bài thuộc chương **Khả năng quan sát và vận hành API** của module `INTEGRATION_API_FUNDAMENTALS`. Phạm vi module là xây nền tảng thiết kế API như hợp đồng giao tiếp giữa các hệ thống: request-response, dữ liệu, HTTP, lỗi, phiên bản, khả năng tương thích, cùng các cân nhắc bảo mật, độ tin cậy và hiệu năng. Do đó, cảnh báo và hỗ trợ sự cố phải gắn trực tiếp với **hợp đồng mà consumer quan sát**, không chỉ trạng thái của một máy chủ.

> Các endpoint, ngưỡng, ngày giờ, tên đội, số phút, nhãn cảnh báo và mức độ nghiêm trọng trong bài là **ví dụ học tập**. SLO, SLA, thời gian phản hồi và quyền sử dụng dữ liệu cần được tổ chức phê duyệt theo dịch vụ và hợp đồng thực tế.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt **tín hiệu giám sát**, **cảnh báo cần hành động**, **sự cố**, **ticket hỗ trợ** và **bản ghi kiểm toán**.
2. Thiết kế cảnh báo API dựa trên **tác động tới người dùng, SLI/SLO, tỷ lệ lỗi, độ trễ, saturation và kết quả nghiệp vụ** thay vì chỉ đo CPU.
3. Đánh giá đúng các tình huống `4xx`, `429`, `5xx`, timeout, retry, idempotency, tác vụ bất đồng bộ, queue và webhook.
4. Xác định severity, ownership, on-call, escalation, deduplication và chính sách chống alert fatigue.
5. Chuẩn hóa **alert payload** và **support bundle** vừa đủ để điều tra, không chứa secrets, PII hoặc dữ liệu tenant khác.
6. Viết runbook cho lỗi tích hợp có **kết quả nghiệp vụ chưa chắc chắn**, tránh retry tạo thêm side effects.
7. Phối hợp incident response, trao đổi với đối tác, status updates, hậu kiểm và contract changes.
8. Kiểm thử cảnh báo bằng fault injection và theo dõi hiệu quả vận hành sau sự cố.

## 2. Năm khái niệm cần phân biệt

| Khái niệm | Bản chất | Ví dụ |
|---|---|---|
| **Tín hiệu (signal)** | Phép đo/sự kiện cho biết trạng thái | `api_http_requests_total`, request log, trace |
| **Cảnh báo (alert)** | Điều kiện được phát hiện và yêu cầu một mức hành động rõ | Tỷ lệ lỗi server kéo dài làm cạn nhanh error budget |
| **Sự cố (incident)** | Một tình trạng ảnh hưởng dịch vụ cần phối hợp xử lý | POST tạo đơn thất bại diện rộng |
| **Ticket hỗ trợ (support case)** | Yêu cầu điều tra hoặc hướng dẫn cho một caller cụ thể | Đối tác hỏi vì sao `req_71` timeout |
| **Audit record** | Dấu vết có ý nghĩa truy cứu và mức toàn vẹn theo chính sách | Ai đổi quota, thu hồi token hoặc hoàn tiền |

**Không phải mỗi alert đều là một incident**, và không phải mọi ticket đều cần phát cảnh báo toàn hệ thống. Một caller gửi sai request nhận `422` có thể cần hướng dẫn tích hợp; nếu cùng lúc nhiều client hợp lệ đột ngột nhận `422` sau deployment, đây có thể là regression nghiêm trọng.

### Cảnh báo không thay bằng chứng nghiệp vụ

Cảnh báo “payment timeout” không có nghĩa “payment failed”. Timeout chỉ cho biết **không nhận được kết quả đúng hạn**; PSP có thể đã ghi nhận giao dịch. Trước khi retry một thao tác có side effect, phải kiểm tra **Idempotency-Key, operation status, business identity và đường đối soát** theo contract.

## 3. Từ tín hiệu tới hành động: luồng vận hành

```mermaid
flowchart TD
    A["API gateway / service / DB / queue"] --> B["Logs, metrics, traces, audit"]
    B --> C["SLI / alerting rules"]
    C --> D{"Có tác động cần hành động?"}
    D -->|Không| E["Dashboard, trend, ticket hoặc review định kỳ"]
    D -->|Có| F["Group / dedupe / severity / routing"]
    F --> G["On-call + runbook + dashboard"]
    G --> H["Triage, giảm tác động, điều tra"]
    H --> I["Cập nhật đối tác/status"]
    I --> J["Xác minh phục hồi và đối soát"]
    J --> K["Post-incident review + cải tiến"]
```

Điểm quan trọng:

- **Thu telemetry ≠ phát cảnh báo**: không phải mọi log ERROR đều phải đánh thức on-call.
- **Phát cảnh báo ≠ xử lý sự cố**: alert phải có owner, evidence, playbook và hành động.
- **HTTP hồi phục ≠ nghiệp vụ đã đúng**: sau khi 5xx hết vẫn có thể còn thanh toán UNKNOWN hoặc webhook chưa được giao.
- **Incident kết thúc ≠ không cần công bố**: tùy mức ảnh hưởng, vẫn cần thông báo kết quả và hậu kiểm.

## 4. Tiêu chí của một cảnh báo hữu ích

Một cảnh báo nên thỏa nhiều nhất có thể các điều kiện:

1. **Người nhận có thể hành động**: xác định owner hoặc đội điều phối.
2. **Thể hiện tác động khách hàng**: ví dụ lỗi tạo đơn hợp lệ, không chỉ CPU tăng.
3. **Có ngữ cảnh chẩn đoán**: service, môi trường, route, version, thời gian, ngưỡng, dashboard, runbook.
4. **Ít nhiễu**: đủ window và lọc, không tạo hàng nghìn pages cho một nguyên nhân.
5. **Phù hợp mức khẩn cấp**: page ngay cho outage, ticket cho vấn đề có thể giải quyết giờ làm việc.
6. **Có điều kiện phục hồi**: khi nào cảnh báo được đánh dấu resolved.
7. **Có kiểm soát quyền**: không đưa PII, token hoặc raw request body vào kênh paging.
8. **Được kiểm thử**: kiểm tra rule thực sự phát hiện sự cố giả lập.
9. **Có người sở hữu**: owner duy trì threshold, runbook và escalation.
10. **Có vòng phản hồi**: đo false positives, missed incidents và time-to-action.

Một cảnh báo chỉ nói “ERROR count > 100” không xác định service, traffic base, tác động hay hành động, thường là **một tín hiệu thô**, chưa phải thiết kế cảnh báo tốt.

## 5. Bốn lớp tín hiệu API nên kết hợp

| Lớp | Câu hỏi | Tín hiệu ví dụ |
|---|---|---|
| **Request experience** | Caller có nhận kết quả hợp lệ, đúng hạn? | Success/error rate, p95/p99 latency, `429`, `503` |
| **Dependency/health** | Thành phần nào đang nghẽn/lỗi? | DB pool, queue lag, PSP timeout, DNS/TLS failures |
| **Business correctness** | Hiệu ứng nghiệp vụ có đúng và duy nhất? | Captures committed, duplicate prevention, reconcile backlog |
| **Security and policy** | Có truy cập trái phép hoặc thay đổi bất thường? | Authz denied spikes, scope errors, access policy changes |

**Page thường nên gắn tác động trực tiếp tới khách hàng hoặc rủi ro sắp xảy ra**; các metrics tài nguyên như CPU, heap hay thread count giúp xác định nguyên nhân và có thể tạo cảnh báo dự báo khi đạt ngưỡng nguy hiểm.

### “Golden signals” áp dụng có điều kiện

Một khung phổ biến là **latency, traffic, errors, saturation**. Nhưng riêng API có side effects cần bổ sung **business correctness, freshness, recovery backlog và security incidents**. Ví dụ: hệ thống trả `200` nhưng tạo hai refunds cho một intent là lỗi nghiêm trọng dù error rate bằng 0.

## 6. Phân loại kết quả HTTP trước khi cảnh báo

Không thể coi mọi `4xx` là lỗi provider:

| Phản hồi | Giải thích thường gặp | Cách vận hành |
|---|---|---|
| `400/422` input không hợp lệ | Caller sai schema/validation | Docs, SDK tests, ticket nếu một client |
| `401` | Token thiếu/hết hạn/sai audience | Phân biệt client config với auth outage |
| `403` | Caller không có quyền | Theo dõi chính sách và security, không tự retry |
| `404` | Resource không thấy hoặc bị che | Không lộ existence; xem tăng bất thường sau rollout |
| `409` | Business conflict hoặc idempotency in-progress | Phân loại bằng machine code |
| `412` | `If-Match`/revision stale | Client cần reload/resolve concurrency |
| `429` | Caller quota hoặc capacity/load shedding | Scope, Retry-After, fairness, backpressure |
| `500` | Lỗi server, có thể bug hoặc unknown outcome | Alert theo impact và mã lỗi |
| `502/503/504` | Dependency/gateway/availability issues | Theo dõi, retry policy và blast radius |

Một `404` đơn lẻ có thể bình thường; **`404` tăng đột biến trên mọi client sau một deploy router** là tín hiệu regression. `401` tăng vì token hết hạn theo chu kỳ có thể không đáng page; `401` tăng trên mọi OAuth clients sau rotate signing key có thể là outage.

### `429` không phải lúc nào là “server lỗi”

- Một khách hàng vượt quota hợp lệ → support/quota dashboard.
- Tất cả khách hàng nhỏ đồng loạt `429` do lỗi limiter → incident.
- Global load shedding nhiều `429`/`503` → capacity incident.
- SDK retry không tôn trọng `Retry-After` → hướng dẫn client, ngăn retry storm.

**Alerts cần phân biệt policy denial bình thường và suy giảm năng lực phục vụ hợp lệ.**

## 7. Alert trên symptoms trước khi alert trên root-cause hypothesis

Một ví dụ:

```text
Triệu chứng:
  valid POST /v1/orders 5xx và timeout tăng,
  nhiều tenants bị ảnh hưởng.

Nguyên nhân có thể:
  DB connection pool exhausted
  PSP latency increased
  Recent deployment regression
  Retry amplification
  API gateway routing failure
```

Nên có **symptom-based alert** kích hoạt ứng phó, kèm các **dependency alerts** bổ sung ngữ cảnh. Nếu chỉ page khi CPU >90%, sự cố DNS, corrupted config, deadlock hoặc bad API contract có thể làm khách hàng thất bại trong khi CPU thấp.

Ngược lại, nếu một DB CPU spike không gây ảnh hưởng và tự phục hồi trong 10 giây, có thể ghi nhận dưới dạng trend thay vì page nhiều người.

## 8. Xác định SLI cho API theo hợp đồng

SLI là phép đo chất lượng dịch vụ; để tạo cảnh báo đúng cần nêu:

- **Population**: requests nào được tính?
- **Good event**: điều kiện nào là tốt?
- **Bad event**: điều kiện nào là lỗi provider hoặc trải nghiệm không đạt?
- **Time window**: đo trong khoảng nào?
- **Boundary**: gateway, server, client hay job completion?
- **Scope**: route, API version, tier, tenant group hoặc region nào?
- **Exclusions**: health checks, malformed test requests, internal synthetic traffic, nếu có.

Ví dụ SLI cho đọc đơn:

```text
Operation: GET /v1/orders/{id}
Population: authenticated, syntactically valid requests
Good: response đúng quyền và contract, hoàn tất <= 300ms
Window: rolling 28 days
Target (ví dụ): 99.5% good
```

Đây là mục tiêu **minh họa**, không phải SLA chung. Một request `403` vì caller không có quyền **có thể là phản hồi đúng** cho hợp đồng, không phải lỗi service; nhưng một bug khiến caller có quyền bị trả `403` vẫn là trải nghiệm xấu. Metric status code đơn thuần không đo hoàn toàn sự đúng/sai nghiệp vụ.

### Các SLI tách biệt

- **HTTP availability**: valid request nhận phản hồi phù hợp.
- **Latency**: hoàn thành trong budget theo workload.
- **Business correctness**: outcome đúng, không double charge, không sai tenant.
- **Async completion**: jobs/webhooks hoàn thành trong kỳ vọng.
- **Freshness/lag**: queue, read model và reconciliation.
- **Security**: unauthorized access prevention, policy violation signals.

## 9. Error budget và burn rate: tránh page vì một mẫu lỗi ngẫu nhiên

Giả sử SLO thành công là **99.9% trong 30 ngày** cho một tập request xác định. Error budget fraction là:

\[
1-0.999=0.001
\]

Nếu trong một cửa sổ ngắn, bad-event fraction là `0.005` (0.5%), burn rate xấp xỉ:

\[
\text{burn rate}=\frac{0.005}{0.001}=5
\]

Nghĩa là hệ thống **tiêu hao budget nhanh khoảng 5 lần tốc độ cân bằng được phân bổ theo cửa sổ đó**, không phải “5% requests thất bại” hay “đã tiêu hết ngân sách”.

### Khi thiết kế alert

- **Fast burn**: lỗi cao trong thời gian ngắn → thường cần page.
- **Slow burn**: lỗi thấp nhưng kéo dài → ticket/điều tra sớm.
- Có thể dùng **nhiều cửa sổ dài-ngắn** để giảm nhiễu do một spike và phát hiện sự cố kéo dài.
- Cần **traffic tối thiểu** hoặc confidence gating để một lỗi trên vài requests không bị hiểu như outage hàng loạt.
- Không chọn một ngưỡng `5xx/min` độc lập traffic cho mọi endpoint.
- Cần xét **high-value operations** ít traffic nhưng rủi ro lớn: một duplicate refund có thể đủ điều kiện page, dù SLO rate window chưa xấu.

**Công thức là ví dụ tính burn rate**, không phải công thức duy nhất cho mọi mục tiêu; có SLO dựa trên latency, availability, tasks và data correctness khác nhau.

## 10. Ví dụ thiết kế nhiều mức cảnh báo

| Alert | Điều kiện minh họa | Mức xử lý | Hành động |
|---|---|---|---|
| Public Orders API error-budget fast burn | Bad requests trên SLI vượt ngưỡng fast-burn, cả cửa sổ ngắn và dài | Page on-call | Xem impact, rollback/mitigate |
| API latency slow burn | p95 hoặc good-event latency SLI suy giảm kéo dài | Ticket hoặc page tùy impact | Kiểm tra traces, capacity |
| Payment duplicate committed effect | Có bằng chứng cùng capture operation bị commit hai lần | Page bảo mật/nghiệp vụ ngay | Ngăn xử lý mới, reconcile |
| Global 429 anomaly | Nhiều tenants hợp lệ bị quota reject bất thường | Page nếu ảnh hưởng diện rộng | Kiểm tra quota service/limiter |
| One client exceeds quota | Một client thường xuyên nhận 429 | Support ticket / self-service | Hướng dẫn backoff hoặc quota |
| Webhook DLQ age exceeded | Event delivery tồn đọng ngoài cam kết | Page hoặc ticket theo SLA | Điều tra endpoint/subscriber |
| Async jobs stuck | Job không tiến triển quá deadline công bố | Page nếu rộng; ticket nếu một job | Worker/queue/runbook |
| Audit pipeline backlog critical | Outbox quá ngưỡng bền vững hoặc dữ liệu mất nguy cơ | Page security/ops | Giữ integrity, containment |
| Docs/schema drift | Sandbox/contract test không khớp production | Release blocker/ticket | Sửa docs/implementation |

**Một alert dùng để page phải chỉ rõ người có thể thực sự giảm tác động**. Ví dụ lỗi một webhook subscriber duy nhất có thể do endpoint đối tác ngừng phục vụ; đội API có thể giám sát/retry, nhưng không thể tự sửa hệ thống đối tác.

## 11. Ví dụ PromQL cho quan sát lỗi HTTP

Giả sử hệ thống có counter `api_http_requests_total` với labels low-cardinality `service`, `route`, `status_class`. Tỷ lệ `5xx` trong 5 phút:

```promql
sum(rate(api_http_requests_total{
  service="orders-api",
  route="/v1/orders",
  status_class="5xx"
}[5m]))
/
clamp_min(
  sum(rate(api_http_requests_total{
    service="orders-api",
    route="/v1/orders"
  }[5m])),
  1e-9
)
```

Đây là **ví dụ minh họa**. Thực tế phải thống nhất event population, tránh đếm health/synthetic traffic nếu không thuộc SLI, áp traffic gating và đánh giá cả `429`, correctness, latency, status của batch. `clamp_min` chỉ chống phép chia cho 0; **không biến một mẫu traffic rất nhỏ thành tín hiệu đáng page**.

### Ví dụ bảo vệ ngưỡng lưu lượng

```promql
(
  sum(rate(api_http_requests_total{
    service="orders-api",route="/v1/orders",status_class="5xx"
  }[10m]))
  /
  clamp_min(
    sum(rate(api_http_requests_total{
      service="orders-api",route="/v1/orders"
    }[10m])),1e-9)
) > 0.05
and
sum(increase(api_http_requests_total{
  service="orders-api",route="/v1/orders"
}[10m])) > 500
```

Điều kiện >5% trên >500 attempts/10 phút chỉ dùng cho **minh họa**, không phải cấu hình production áp dụng mọi endpoint. Một luồng thanh toán ít traffic nhưng sai tiền đòi rule riêng.

## 12. Histogram và percentile để phát hiện latency

Giả sử exporter có histogram `api_http_request_duration_seconds_bucket`. p95 trong 10 phút:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(api_http_request_duration_seconds_bucket{
      service="orders-api",
      route="/v1/orders"
    }[10m])
  )
)
```

Lưu ý:

- Bucket boundaries phải phù hợp latency objectives.
- Tổng hợp histogram tương thích; **không lấy trung bình p95 từng instance**.
- Không chỉ xem p95 khi một nhóm nhỏ bị p99 rất xấu.
- Phân biệt latency server, gateway, client-observed và end-to-end job completion.
- Histograms cần kiểm tra nhãn route/version để không trộn workloads khác.
- Một API trả `202` trong 10 ms nhưng job thất bại sau 20 phút không được coi là job success.

### Cảnh báo về saturation

Ví dụ DB connection wait hoặc queue lag tăng có thể báo trước latency failure. Nhưng **saturation alone không luôn tương đương impact**; dùng nó như tín hiệu dự báo/triage và kết hợp SLI.

## 13. Định nghĩa alert severity theo tác động

Một ma trận tham khảo:

| Mức | Tác động minh họa | Phản ứng |
|---|---|---|
| **SEV1** | Mất khả năng tạo/thu tiền diện rộng, nguy cơ duplicate charges hoặc rò dữ liệu nghiêm trọng | Điều phối tức thời, bảo mật/nghiệp vụ tham gia, thông báo theo chính sách |
| **SEV2** | API trọng yếu suy giảm kéo dài ở nhiều tenants, job backlog đe dọa cam kết | Page owner, incident commander khi cần |
| **SEV3** | Một nhóm khách hàng/đối tác bị ảnh hưởng, còn workaround an toàn | Ưu tiên hỗ trợ, escalation có kiểm soát |
| **SEV4** | Cảnh báo sớm, trải nghiệm suy giảm nhẹ, không vượt cam kết | Ticket/review giờ làm việc |

Mức này **chỉ là ví dụ**. Tổ chức có thể dùng P0–P4 hoặc các tên khác; cần định nghĩa thống nhất theo **blast radius, mức hỏng nghiệp vụ, mất dữ liệu, rủi ro bảo mật, thời gian kéo dài và khả năng phục hồi**.

### Không đánh severity chỉ từ HTTP status

- Một `500` ở endpoint thử nghiệm ít dùng có thể không bằng một `200` tạo double refund.
- Một `401` hàng loạt sau signing-key rotation có thể là outage, dù đều thuộc nhóm 4xx.
- Một `429` hợp lệ cho caller vượt quota không nhất thiết là incident.
- Webhook không đến trong SLA có thể nghiêm trọng dù API POST vẫn 2xx.

## 14. Điều kiện phát cảnh báo, phục hồi và chống rung

Một rule có thể cần:

- **Evaluation interval**: chu kỳ tính.
- **Lookback window**: thời gian lấy mẫu.
- **For/persistence**: duy trì vi phạm bao lâu mới firing.
- **Severity và route**: người chịu trách nhiệm.
- **Recovery threshold**: khi nào resolved, có hysteresis không.
- **Grouping labels**: gộp các instance cùng nguyên nhân.
- **Inhibition/dependency**: chặn alert phụ khi upstream outage đã được xác nhận.
- **Silence/maintenance**: phạm vi, owner, TTL và lý do.

Ví dụ quy tắc khái niệm:

```yaml
alert: OrdersHighErrorRate
scope: production/orders-api
query: valid_request_bad_fraction_over_10m
fire_when:
  fraction_gt: 0.05
  requests_in_window_gt: 500
  persists_for: 5m
resolve_when:
  fraction_lt: 0.02
  persists_for: 10m
routing:
  owner: api-oncall
  severity: SEV2
  runbook: https://runbooks.example.test/orders-errors
```

**YAML trên là policy pseudocode**, không phải cấu hình chạy trực tiếp của Prometheus/Alertmanager. Hysteresis làm ngưỡng resolve khác ngưỡng fire để tránh **flapping**, nhưng không được dùng để che một sự cố thật kéo dài.

## 15. Alert fatigue: nhiều cảnh báo không làm tăng khả năng ứng cứu

Một DB outage có thể gây:

```text
DB connection pool saturation
  -> Orders API 503
  -> Payment orchestration retrying
  -> Gateway timeout
  -> Webhook queue lag
  -> Multiple partner support tickets
```

Nếu gửi từng cảnh báo tới nhiều đội không có correlation, họ có thể mất thời gian điều tra độc lập, thậm chí **đều retry/test tạo tác dụng phụ mới**.

Các kỹ thuật giảm nhiễu:

1. **Group** alerts theo service, environment, symptom/root cause có liên hệ.
2. **Deduplicate** nhiều instances của cùng rule.
3. **Inhibit** alert downstream khi upstream cause đã được xác nhận, nhưng không che tín hiệu business correctness/bảo mật trọng yếu.
4. Đặt **for windows** tránh transient spikes không gây tác động.
5. Có **maintenance window** có người phê duyệt và tự hết hạn.
6. Chuyển điều kiện non-urgent sang **ticket**.
7. Dùng **runbook links** và bằng chứng trực tiếp trong alert.
8. Sau incident, đánh giá **pages không hành động, missed detection, false positive**.
9. Tránh alert theo **mỗi tenant ID/request ID** gây cardinality và noise.
10. Không làm mất bằng chứng gốc chỉ vì alert đã được group.

**Không nên silence mọi alert của một service trong lúc incident**: có thể bỏ lỡ rủi ro double charge hoặc data leak khác với nguyên nhân latency.

## 16. Routing, ownership và escalation

Một cảnh báo có thể phát hiện đúng mà vẫn vô dụng nếu không ai nhận trách nhiệm.

Một mô hình tối thiểu:

```text
API external availability -> API on-call (primary)
DB saturation            -> Database platform (secondary)
Auth/token incident       -> Identity + API on-call
Cross-tenant data leak    -> Security incident response
Payment outcome UNKNOWN   -> Payments operations + reconciliation
Partner-specific webhook  -> Integration support + partner owner
Audit pipeline critical   -> Audit/security operations
```

### Mỗi rule cần metadata

| Thuộc tính | Vai trò |
|---|---|
| Owner team | Duy trì rule/SLI |
| Primary on-call | Nhận alert đầu tiên |
| Secondary escalation | Nhận khi primary không phản hồi |
| Runbook | Các bước an toàn và kiểm tra |
| Dashboard | Triệu chứng và blast radius |
| Dependency map | Đội cần phối hợp |
| Severity policy | Quyết định page/ticket |
| Maintenance policy | Silence được phép trong điều kiện nào |
| Contact channel | Incident channel, ticket queue, pager |
| Last test/review date | Biết rule có còn hoạt động |

**Escalation không phải chỉ “ping thêm người”**. Cần định nghĩa hành động khi chưa được acknowledge, incident commander khi nhiều đội tham gia, cách ra quyết định và đường xử lý khi primary không sẵn sàng.

## 17. Alert payload mẫu: đủ chẩn đoán, không rò dữ liệu

```json
{
  "alertId":"alert_orders_api_errors_20261127",
  "name":"OrdersApiFastErrorBudgetBurn",
  "status":"firing",
  "severity":"SEV2",
  "service":"orders-api",
  "environment":"production",
  "apiVersion":"v1",
  "route":"/v1/orders",
  "window":"10m",
  "observedBadFraction":0.087,
  "thresholdBadFraction":0.05,
  "requestCount":18420,
  "firstObservedAt":"2026-11-27T10:10:00Z",
  "owner":"api-oncall",
  "runbookUrl":"https://runbooks.example.test/orders-errors",
  "dashboardUrl":"https://observability.example.test/d/orders-api",
  "incidentKey":"orders-api:production:availability"
}
```

Số liệu và URLs đều giả định. Payload **không chứa**:

- Bearer token, API key, cookie, webhook signing secret.
- Email/số điện thoại/địa chỉ người dùng.
- Raw request body hoặc thẻ thanh toán.
- `Idempotency-Key`/cursor đầy đủ.
- Toàn bộ URL chứa query nhạy cảm.
- Tên tenant hoặc danh sách IDs ngoài phạm vi người nhận được phép xem.

Cần giữ **đường tới dashboard với quyền kiểm tra** thay vì nhúng dữ liệu bí mật vào SMS/pager/email.

## 18. Correlation IDs cần cho xử lý hỗ trợ

Một cuộc trao đổi hiệu quả thường dùng các ID:

| Định danh | Ý nghĩa | Có thể cung cấp cho ai? |
|---|---|---|
| `request_id` | Một HTTP attempt | Thường có thể trả caller, theo policy |
| `trace_id` | Luồng tracing qua services | Có thể cung cấp làm reference, **không phải credential** |
| `operation_id` | Một logical business operation | Chỉ cho actor có quyền trên operation |
| `order_id` | Resource nghiệp vụ | Phải kiểm tra quyền trước khi tiết lộ |
| `idempotency_key` | Key do caller tạo cho retry | Không đưa vào log/ticket công khai |
| `event_id` | Một business event occurrence | Theo subscription/tenant |
| `delivery_id` | Một webhook delivery attempt | Cho đúng subscriber khi được phép |
| `audit_event_id` | Một record kiểm toán | Thường chỉ dùng nội bộ có phân quyền |

**Không dùng `request_id` làm bằng chứng rằng caller sở hữu order.** Khi tiếp nhận ticket, xác thực client identity/tenant qua kênh hỗ trợ hợp lệ rồi mới dùng ID để tìm dữ liệu liên quan.

## 19. Request ID và trace context nên có từ đầu request

Một request minh họa:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: <stable-client-key>
traceparent: 00-4f3c10ea27b14288bba9610fea0930df-2cf6a5d3a947b812-01

{"cartId":"cart_71"}
```

Response lỗi minh họa:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 15
X-Request-Id: req_7e82
Cache-Control: no-store

{
  "type":"https://api.example.test/problems/service-unavailable",
  "title":"Service temporarily unavailable",
  "status":503,
  "code":"SERVICE_UNAVAILABLE",
  "requestId":"req_7e82"
}
```

`X-Request-Id` là **header quy ước minh họa**, không phải header bắt buộc của HTTP. Server nên cấp hoặc chuẩn hóa request ID tại trust boundary, tránh tin vô điều kiện ID do caller cung cấp. `traceparent` cũng **không phải bằng chứng xác thực** và cần validation, giới hạn baggage và chính sách sampling phù hợp.

### Hướng dẫn caller khi mở support case

“Cung cấp **thời gian có timezone, endpoint/method, HTTP status, machine error code, request ID và mức ảnh hưởng**; không gửi token, thông tin thẻ, mật khẩu hoặc payload chứa dữ liệu cá nhân.”

Khi cần xem domain details, support agent phải **xác thực tenant/actor** trước khi dùng operation/resource identifiers.

## 20. “Support bundle” tối thiểu cho sự cố API

Thay vì yêu cầu khách hàng gửi ảnh chụp màn hình hoặc toàn bộ HTTP payload, nên công bố **một mẫu thông tin hỗ trợ ngắn, an toàn và có thể kiểm chứng**.

| Trường | Ví dụ | Vì sao cần |
|---|---|---|
| Môi trường | `production` / `sandbox` | Tránh tra sai cluster |
| Khoảng thời gian | `2026-11-27 10:15–10:25 UTC` | Đối chiếu telemetry, clock skew |
| API version | `v1` | Liên quan routing/contract |
| Route + method | `POST /v1/orders` | Tìm SLI và runbook |
| HTTP status / error code | `503 SERVICE_UNAVAILABLE` | Phân loại recovery |
| Request ID | `req_7e82` | Lần theo một HTTP attempt |
| Trace ID (nếu có) | `4f3c...` | Điều tra phân tán, nếu còn trace |
| Operation ID (nếu có) | `op_81` | Đối soát logical operation |
| Mức ảnh hưởng | 32/100 calls bị lỗi | Ước lượng blast radius |
| Bắt đầu từ lúc nào? | Sau release/không rõ | Tìm thay đổi tương ứng |
| Retry/SDK behavior | 3 attempts, backoff và key giữ nguyên | Tránh double effects |
| Expected/observed | Mong 201, nhận timeout | Xác định chênh contract |
| Client identity | Đã xác thực qua kênh hỗ trợ | Scope tra cứu an toàn |

**Không đưa** Bearer tokens, cookies, raw idempotency keys, client secrets, số thẻ, request body chứa PII hoặc danh sách dữ liệu ngoài quyền vào ticket.

### Một mẫu gửi hỗ trợ cho đối tác

```text
Environment: production
API version: v1
Method/route: POST /v1/orders
Time window: 2026-11-27 10:15:00–10:17:00 UTC
Request ID(s): req_7e82, req_7e83
Error: 503 SERVICE_UNAVAILABLE; một attempt timeout phía client
Retry behavior: hai lần thử, cùng logical operation và stable key
Observed impact: khoảng 12% create-order attempts thất bại
Expected behavior: đơn được tạo một lần, phản hồi 201
Outcome currently known: UNKNOWN; chưa tạo intent mới
Support account: identified through authenticated support portal
Sensitive content: omitted
```

Tài liệu hỗ trợ cần nói **có thể cung cấp thông tin qua kênh bảo mật nào**, thời hạn giữ log/trace, và cách phục hồi khi caller không có request ID. Khi phản hồi, đội hỗ trợ phải kiểm tra quyền trước khi cung cấp order/operation status.

## 21. Tự động tạo support reference từ response, không trích secrets

Một response có thể trả request ID và mã lỗi ổn định:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 30
X-Request-Id: req_8d12

{
  "type":"https://api.example.test/problems/rate-limit",
  "title":"Rate limit exceeded",
  "status":429,
  "code":"REQUEST_RATE_LIMITED",
  "requestId":"req_8d12"
}
```

Client SDK có thể thu thập dữ liệu phi nhạy cảm để người dùng copy vào support case:

```typescript
type SupportReference = {
  route: string;
  method: string;
  apiVersion: string;
  occurredAt: string;
  requestId: string | null;
  statusCode: number;
  errorCode: string | null;
};

function buildSupportReference(args: {
  routeTemplate: string;
  method: string;
  apiVersion: string;
  response: Response;
  parsedProblem?: { code?: string };
}): SupportReference {
  return {
    route: args.routeTemplate, // Không dùng raw URL/query chứa PII.
    method: args.method,
    apiVersion: args.apiVersion,
    occurredAt: new Date().toISOString(),
    requestId: args.response.headers.get("X-Request-Id"),
    statusCode: args.response.status,
    errorCode: args.parsedProblem?.code ?? null
  };
}
```

Mã minh họa chỉ trích **route template**, không gửi request body hoặc secret. Trong sản phẩm thực, cần validate đầu vào, giới hạn/chuẩn hóa field và **không tự động upload support bundle ra bên ngoài** nếu chưa có quyền/consent phù hợp.

## 22. Request log, trace, audit: khi nào tra cái nào?

Đội on-call có thể nhận một ticket chỉ có `request_id`. Quy trình tra cứu:

1. **Request summary log**: service, API version, status, duration, error code, tenant scope đã được xác thực.
2. **Trace ID** từ request log: nếu trace còn và được sampling, xem gateway→service→dependencies.
3. **Metric** trong khoảng thời gian đó: đây là lỗi đơn lẻ hay sự cố diện rộng?
4. **Business operation state**: request đã được commit chưa, có idempotency replay không?
5. **Audit/outbox**: với hành động nhạy cảm, xác minh actor/action/outcome và completeness.
6. **External system**: với payment/webhook, tra trạng thái ở provider/consumer theo quyền đã cấp.

**Vắng trace không chứng minh request không xảy ra.** Trace có thể bị sampling, collector outage, retention hoặc propagation lỗi. **Vắng log cũng không đủ khẳng định business effect chưa xảy ra.** Nếu cần đối soát chính xác, dùng domain ledger/status và audit phù hợp.

### Các ID không thay thế nhau

- `request_id` theo một HTTP attempt.
- `trace_id` theo trace/spans, có thể khác qua retries/queue.
- `operation_id` theo ý định nghiệp vụ.
- `idempotency_key` ràng một lần retry có semantics tương đương, không phải access token.
- `event_id` theo sự kiện nghiệp vụ.
- `delivery_id` theo mỗi webhook attempt.
- `audit_event_id` theo bản ghi kiểm toán.

Một client retry 3 lần có thể có **3 request IDs**, nhưng chỉ **1 business operation** được commit.

## 23. Runbook: đối tác báo “POST timeout, không biết đã tạo chưa”

**Mục tiêu:** xác định outcome mà không tạo thêm business effect.

```mermaid
flowchart TD
    A["Client POST timeout"] --> B["Xác thực caller + time + request/operation IDs"]
    B --> C["Tra logs/traces và request outcome"]
    C --> D{"Domain operation status"}
    D -->|COMMITTED| E["Trả resource/status đã có"]
    D -->|IN_PROGRESS| F["Poll/chờ theo contract"]
    D -->|KNOWN_FAILED| G["Trả mã lỗi và hướng sửa"]
    D -->|UNKNOWN| H["Đối soát PSP/DB/outbox"]
    H --> I{"External outcome confirmed?"}
    I -->|Có effect| E
    I -->|Không có effect, có bằng chứng| G
    I -->|Chưa rõ| J["Giữ UNKNOWN; không gửi intent mới"]
```

### Các bước an toàn

1. **Xác thực** đối tác và tenant, lấy khoảng thời gian có timezone.
2. Tìm `request_id` trong logs; tra `trace_id` nếu có.
3. Kiểm tra idempotency store theo **đúng scope** (tenant + client + operation + key), không in key ra ticket.
4. Kiểm tra canonical order/payment status và ledger.
5. Nếu PSP timeout, dùng **provider reference và đối soát**, không khẳng định lỗi là failed.
6. Nếu operation committed, trả resource/operation status **cho caller có quyền**.
7. Nếu đang xử lý, hướng dẫn poll hoặc retry **cùng key/request semantics** theo policy.
8. Nếu key đã hết retention, xác định business uniqueness và kiểm tra ledger trước khi submit mới.
9. Ghi lại outcome cuối, những attempts, tác động và bằng chứng phục hồi.

**Không** khuyên caller “gửi lại với Idempotency-Key mới” chỉ vì timeout. Có thể gây double capture hoặc tạo hai đơn.

## 24. Runbook: nhiều khách hàng nhận 503, 504 hoặc latency tăng

Triage theo thứ tự:

1. Xác định **tác động**: route, API version, tỷ lệ request hợp lệ thất bại, tenants/tier/region, thời điểm bắt đầu.
2. So SLI/error-budget burn và error count; kiểm tra có traffic đủ không.
3. So deployment/config/feature flags/quota changes trong khoảng sự cố.
4. Xem gateway errors, upstream resets, DNS/TLS, connection pool, DB saturation, PSP latency.
5. Tìm representative traces: success vs slow/failure, các downstream spans.
6. Kiểm tra **retry amplification** từ SDK/gateway/services và circuit breaker.
7. Áp mitigation có thể đảo ngược: giảm heavy query/batch, rollback deployment **nếu dữ liệu tương thích**, scale/bulkhead theo năng lực.
8. Theo dõi sau mitigation: 5xx, p95/p99, queue backlog, job completion, business correctness.
9. Công bố status theo phạm vi ảnh hưởng và hướng dẫn retry phù hợp.
10. Đối soát operations UNKNOWN đã phát sinh trong sự cố.

### Tránh một bước khôi phục sai

Nếu tăng retry attempts lên 10 để “giải quyết 503”, downstream đang quá tải có thể chịu **một cơn bão lớn hơn**. Mitigation thường cần **giảm tải, backoff, jitter, retry budget và admission control**, không chỉ tăng số lần gọi.

### Rollback không chỉ là đổi route

Nếu release mới đã ghi enum/data schema mà bản cũ không đọc được, **traffic rollback** chưa chắc an toàn với trạng thái đã ghi. Runbook phải chỉ rõ rủi ro dữ liệu, migration và owner quyết định.

## 25. Runbook: API 429 tăng — caller sai hay limiter hỏng?

Các bước:

1. Phân loại `429` theo `error.code`: quota caller, per-request work cap, job concurrency hay global shedding.
2. Xem scope limiter: client, tenant, version, region, resource cost.
3. Kiểm tra lượng traffic **trước và sau retries**, SDK versions và request bursts.
4. Xác minh server phát `Retry-After` đúng với policy, client có tôn trọng không.
5. Kiểm tra một khách hàng vượt quota hay nhiều khách hàng hợp lệ cùng bị chặn.
6. Xem config deploy vừa đổi window/token bucket hay cache/routing khiến quota đếm nhầm.
7. Nếu do client, hướng dẫn backoff/queue/batch chia nhỏ và tăng quota qua kênh phê duyệt nếu hợp lệ.
8. Nếu do provider, sửa limiter/config, đánh giá blast radius và tránh “tắt toàn bộ protection” làm quá tải hệ thống.
9. Ghi nhận cần cập nhật docs/SDK/tests nếu behavior thay đổi.

**Hard limit khác rate quota:** nếu `limit=500` khi max=100, client phải giảm page size; chờ `Retry-After` không làm request đó hợp lệ.

## 26. Runbook: authorization errors tăng bất thường

Một spike `401/403` có thể bắt nguồn từ:

- Token hết hạn/hệ thống refresh token lỗi.
- Signing key/JWKS rotation chưa đồng bộ.
- Gateway thay audience/issuer validation.
- Scope mapping/policy version mới siết quyền trái dự kiến.
- Client config gửi nhầm credential.
- Hành vi tấn công: thử token, resource enumeration, BOLA attempts.

Triage:

1. Xác định mức ảnh hưởng: một client hay mọi clients, endpoint hoặc tenant group nào.
2. Kiểm tra authentication service health, signing keys, clock skew, issuer/audience.
3. Xem policy deployment và những thay đổi scope/role gần đây.
4. Xem security metrics/denied audit theo quyền hạn, **không tiết lộ resource existence**.
5. Nếu là bug, rollback policy an toàn sau khi đánh giá bảo mật; nếu là denial hợp lệ, hướng dẫn cấp đúng quyền.
6. Nếu có nguy cơ compromise, chuyển security incident, rotate/revoke credentials theo quy trình.

**Không bật “allow all” để khôi phục 2xx**. Sửa lỗi authorization là ưu tiên an toàn, dù có thể ảnh hưởng một consumer từng dựa vào behavior sai.

## 27. Runbook: webhook bị trễ, giao trùng hoặc DLQ tăng

Webhook có thể được giao **at least once**, và consumer cần dedupe.

Các nguồn quan sát:

| Nguồn | Tín hiệu |
|---|---|
| Queue metrics | Oldest pending age, backlog size |
| Delivery metrics | Attempts, success/failure, retry delay, DLQ |
| Delivery logs | Event ID, delivery ID, target subscription alias, HTTP status |
| Trace | Relay→subscriber, timeout/TLS/DNS |
| Business/audit | Logical event và effect đã commit |
| Subscription config | URL, signing key version, event schema version |

### Điều tra

1. Xác định **subscriber/tenant có quyền** và event types chịu tác động.
2. Phân loại lỗi: endpoint 5xx, TLS, DNS, 429, 4xx do signature/schema, timeout.
3. Kiểm tra retry schedule, `Retry-After` nếu được contract áp dụng, retention và DLQ policy.
4. Không nhân đôi logical event chỉ vì retry delivery; giữ `event_id` ổn định theo contract.
5. Re-drive DLQ khi consumer đã sửa lỗi và **idempotent processing** được xác nhận.
6. Không phát lại toàn bộ events hàng loạt ngoài giới hạn tải; ưu tiên backlog lâu nhất trong SLA phù hợp.
7. Cung cấp cho subscriber event/delivery references đã kiểm tra quyền, không gửi toàn bộ payload nhạy cảm.
8. Xác nhận **business effect cuối cùng**, không chỉ HTTP ACK.

**ACK của webhook** không tự chứng minh subscriber đã commit đúng business effect nếu consumer ACK trước khi lưu durable inbox. Cần đúng hợp đồng của subscriber và khả năng đối soát.

## 28. Runbook: tác vụ bất đồng bộ chậm hoặc “mất kết quả”

Một `POST /v1/export-jobs` trả `202` nhanh không nói job đã hoàn tất. Alert nên xét:

- Job admission rate (`202`).
- Số job `queued`, `running` và backlog age.
- Job execution duration và completion SLI.
- `failed`, `cancelled`, `unknown` hoặc stuck state.
- Artifact ready/expiry và quyền download.
- Worker restarts, queue visibility timeout, outbox lag.
- Webhook completion delivery nếu có.

### Chuỗi xử lý

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant Q as Queue
    participant W as Worker
    participant S as Storage
    C->>A: POST export-job
    A->>S: Commit job + outbox
    A-->>C: 202 + jobId + Location
    A->>Q: Publish work
    Q->>W: Deliver job
    W->>S: Update status and artifact
    C->>A: GET job status
    A-->>C: completed / failed / running
```

Nếu job chạy 40 phút trong khi contract hứa 5 phút, cần alert theo **job completion SLI**, không chỉ HTTP latency. Khi phục hồi, xác minh jobs cũ có còn status/result URI và artifact retention như đã hứa hay không.

## 29. Runbook: nghi có double business effect

Sự cố này thường nghiêm trọng hơn nhiều `5xx` thông thường.

Ví dụ payment capture:

```text
Logical payment intent: pi_2048
Capture operation: cap_2048_1
Request attempts: req_A, req_B, req_C
Idempotency-Key: giữ bí mật trong store, không in trên pager
Observed PSP charges: cần đối soát
Business ledger: source of truth theo policy
```

Quy trình:

1. Kích hoạt đội payments/security/finance theo severity.
2. **Containment:** tạm dừng workflow gây double effect có kiểm soát, không xóa ledger.
3. Xác thực identity/scope rồi tra operation, audit và PSP references.
4. Phân biệt **nhiều HTTP responses/retries** với **nhiều committed captures**.
5. Nếu có duplicate effect, khôi phục theo **quy trình nghiệp vụ/PSP**, không “rollback” bằng việc đổi route.
6. Ghi chính xác những điều đã xác nhận và chưa xác nhận.
7. Đối soát toàn bộ operations trong khoảng ảnh hưởng.
8. Cập nhật idempotency/unique constraints, fault-injection tests và runbook.

**Không dựa vào metric `http_201_total` để kết luận số lần thu tiền.** Trong hợp đồng idempotency, replay có thể trả lại `201` mà không tạo effect mới.

## 30. Runbook: phát hiện rò rỉ dữ liệu hoặc audit gap

Những dấu hiệu cần escalations đặc biệt:

- Cross-tenant resource exposure.
- Shared cache/CDN trả representation sai quyền.
- API log chứa token/card/PII.
- Authz policy bypass.
- Audit outbox mất records hoặc không đối soát được với business ledger.
- Admin thay retention hoặc xóa bằng chứng trái chính sách.

Các nguyên tắc:

1. **Ưu tiên containment và bảo toàn bằng chứng**; không xóa telemetry trước khi có quyết định phù hợp.
2. Không gửi nội dung dữ liệu bị rò vào channels rộng.
3. Giới hạn quyền xem logs/audit và áp chính sách bảo mật/tuân thủ.
4. Reconcile business records với audit, xử lý delivery lag và dedupe.
5. Phân biệt “không thấy trace” (sampling) với “thiếu audit bắt buộc” (có thể nghiêm trọng).
6. Thực hiện nghĩa vụ thông báo theo chính sách và quy định áp dụng, tránh đoán thời hạn pháp lý.
7. Có kiểm soát người ra quyết định và thời điểm actions.

**Đừng dùng lý do tương thích API để trì hoãn vá lỗi phân quyền nghiêm trọng.** Hành vi không an toàn không phải cam kết nên giữ.

## 31. Chọn kênh liên lạc phù hợp sự cố

| Kênh | Dùng khi nào | Nội dung nên có |
|---|---|---|
| Pager/on-call | Cần hành động tức thời | Severity, symptom, owner, runbook, dashboard |
| Incident channel nội bộ | Phối hợp nhiều đội | Timeline, giả thuyết, hành động, owner |
| Support ticket | Một đối tác hoặc vấn đề không khẩn | Request refs, scope, troubleshooting |
| Status page | Tác động rộng tới dịch vụ công khai | Dịch vụ/khả năng ảnh hưởng, trạng thái cập nhật |
| Email/webhook đối tác | Cam kết thông báo hoặc ảnh hưởng trực tiếp | Phạm vi, workaround an toàn, hướng dẫn |
| Security/compliance channel | Sự cố dữ liệu và quyền | Bảo vệ bằng chứng, kiểm soát phân phối |
| Post-incident review | Học và phòng ngừa | Timeline, causes, tác động, actions |

Đừng tự động đưa **tenant ID, email, order ID, raw URL, payload** ra status page. Thông tin công khai phải được kiểm tra và nêu **những gì đã xác nhận**, không suy diễn root cause.

## 32. Vai trò khi có sự cố lớn

Một incident đa đội nên có các vai trò rõ:

- **Incident commander:** điều phối ưu tiên, đánh giá mức nghiêm trọng, phân công và quyết định nhịp trao đổi.
- **Technical lead / subject-matter owner:** triage kỹ thuật, mitigation và kiểm thử kết quả.
- **Communications lead:** cập nhật status/đối tác theo thông tin đã xác nhận.
- **Scribe/timeline owner:** ghi quyết định, thay đổi, thời gian và người thực hiện.
- **Security/compliance owner:** khi có dữ liệu nhạy cảm hoặc chính sách đặc biệt.
- **Partner support lead:** hướng dẫn client/đối tác, xác minh quyền và thu thông tin.

Trong sự cố nhỏ, một người có thể đảm nhiệm nhiều vai trò, nhưng **việc ai được quyền ra quyết định** vẫn phải rõ. Không nên để support agent tự thao tác hoàn tiền hoặc cấp scope chỉ để giải quyết ticket nếu chưa được ủy quyền.

## 33. Nhịp cập nhật và điều gì được phép công bố

Trong một sự cố kéo dài, cập nhật theo **cadence do severity/policy quy định** thay vì để đối tác hỏi nhiều lần.

Một cập nhật tốt phân biệt:

- **Đã xác nhận:** dịch vụ/operation nào bị ảnh hưởng, từ khi nào (theo dữ liệu hiện có).
- **Đang điều tra:** nguyên nhân hoặc phạm vi chưa đủ bằng chứng.
- **Đã thực hiện:** mitigation an toàn và kết quả quan sát.
- **Khuyến nghị hiện tại:** retry chờ theo `Retry-After`, poll job, **không tạo payment intent mới** nếu outcome unknown.
- **Lần cập nhật tiếp theo:** theo lịch thông báo được quy định.
- **Kênh hỗ trợ:** nơi gửi request ID/operation ID đã che thông tin nhạy cảm.

**Đừng hứa ETA khôi phục nếu chưa có cơ sở.** Có thể công bố thời điểm cập nhật trạng thái tiếp theo, không đồng nghĩa hứa hệ thống sẽ phục hồi lúc ấy.

### Ví dụ thông báo tình trạng

```text
Tình trạng: Đang điều tra
Dịch vụ ảnh hưởng: Orders API - tạo đơn và tra trạng thái
Bắt đầu quan sát: 2026-11-27 10:10 UTC
Tác động đã xác nhận: Tỷ lệ 503/timeout tăng trên một phần yêu cầu hợp lệ
Nguyên nhân: Chưa được xác nhận
Hướng dẫn phía gọi:
  - Tôn trọng Retry-After và retry budget
  - Với request tạo đơn đã timeout, giữ nguyên Idempotency-Key
  - Tra operation status; không tự tạo intent mới khi kết quả chưa rõ
Tiếp theo: Cập nhật qua trang trạng thái/kênh hỗ trợ theo lịch công bố
```

Đây là **mẫu nội dung**, không phải bản ghi sự cố có thật.

## 34. Khi báo đã phục hồi, cần xác minh điều gì?

Một incident không nên đóng ngay khi counter 5xx vừa giảm về 0.

Checklist phục hồi:

- SLI availability/latency ổn trong cửa sổ quan sát phù hợp.
- Quota/429 và retries trở lại bình thường, không còn amplification.
- DB/queue/worker saturation giảm về vùng an toàn.
- Job backlog/oldest age đang giảm và hoàn tất trong giới hạn hợp đồng.
- Webhook DLQ được xử lý theo plan, không phát trùng business effects.
- Payment/order outcomes UNKNOWN đã được đối soát hoặc có owner/plan theo dõi.
- Không còn error spike ở SDK/client-observed latency.
- Các tenants/regions bị ảnh hưởng đã xác nhận theo mức cần thiết.
- Telemetry/audit pipeline không còn mất dữ liệu bắt buộc.
- Mitigation tạm có owner và kế hoạch bỏ, không gây regression mới.
- Status/support channels đã cập nhật trạng thái đúng.

**HTTP phục hồi không có nghĩa tất cả tác vụ lâu dài đã phục hồi.** Có thể công bố “dịch vụ nhận request đã ổn; backlog reconciliation vẫn đang được xử lý” thay vì tuyên bố mọi việc kết thúc.

## 35. Post-incident review cần gắn với hợp đồng API

Một báo cáo sau sự cố tốt gồm:

1. **Tác động người dùng/đối tác:** route/operation, % requests, số operations, thời gian và region.
2. **Timeline:** detection, acknowledgement, mitigation, recovery, reconciliation, communications.
3. **Detection gaps:** cảnh báo phát quá muộn/sai owner/noise.
4. **Technical and organizational factors:** timeout, retries, quota, deploy, dependency, ownership.
5. **Business correctness:** có double effects, missed events, audit gaps hay không.
6. **What worked/failed:** runbooks, client docs, trace/log correlations.
7. **Action items:** owner, deadline, verification tests, alert changes.
8. **Communication improvements:** status updates, partner coordination.
9. **Policy/contract changes:** nếu cần sửa timeout/retry/scope/version docs.
10. **Follow-up validation:** fault injection và kiểm tra alert mới.

Đừng chỉ ghi “root cause là thiếu retry”; có thể retry mới là nguyên nhân khuếch đại. Cần mô tả **chuỗi nhân quả**, bằng chứng và thay đổi sẽ giảm xác suất/tác động sự cố tái diễn.

## 36. Tránh thông tin hỗ trợ trở thành kênh rò dữ liệu

Support bundle, incident channels và dashboard cần tuân thủ:

- **Least privilege**: người hỗ trợ chỉ xem dữ liệu của tenant/case được phân quyền.
- **Data minimization**: chỉ thu trường cần chẩn đoán.
- **Redaction**: bỏ token, cookie, body, signing secrets, card/PII.
- **Retention**: ticket attachments/log exports có thời hạn phù hợp.
- **Audit access**: theo dõi ai xem/export dữ liệu nhạy cảm.
- **Separate scopes**: log kỹ thuật không tự cho quyền truy cập audit/ledger.
- **Correlate safely**: mã tham chiếu có thể dùng làm lookup sau xác thực, không phải bearer credential.
- **External reporting**: chỉ chia sẻ phạm vi tác động đã được phép, tránh thông tin khách hàng khác.

Nếu support portal cho phép tra `operation_id`, **nó phải xác thực actor/tenant** trước khi trả trạng thái. Không được xây endpoint hỗ trợ kiểu “ai biết ID thì xem được mọi operation”.

## 37. Đo hiệu quả cảnh báo và hỗ trợ

Bên cạnh metrics API, nên đo quy trình vận hành:

| Chỉ số | Ý nghĩa | Cần thận trọng |
|---|---|---|
| **Time to detect** | Từ lúc tác động bắt đầu đến lúc phát hiện | Start time có thể ước lượng |
| **Time to acknowledge** | Từ alert đến on-call nhận | Không đồng nghĩa bắt đầu giảm tác động |
| **Time to mitigate** | Đến lúc tác động giảm đáng kể | Tách khỏi full recovery |
| **Time to restore** | Đến khi dịch vụ đạt tiêu chí phục hồi | Định nghĩa ranh giới rõ |
| **Time to reconcile** | Đến khi xử lý các outcomes UNKNOWN | Có thể lâu hơn availability restore |
| **Actionable page rate** | Bao nhiêu pages thật sự cần hành động | Cần tiêu chí review |
| **False-positive/false-negative** | Alert sai hoặc bỏ sót sự cố | Không thể đo chỉ từ hệ thống alert |
| **Alert-to-ticket routing accuracy** | Gửi đúng owner hay không | Owner mapping thay theo tổ chức |
| **Partner support resolution time** | Thời gian giải quyết ticket | Không đánh đồng với outage severity |
| **Runbook success/coverage** | Runbook có dẫn đến chẩn đoán/mitigation | Cần thử định kỳ |
| **Customer-visible impact** | Số operations/tenants thật sự ảnh hưởng | Không lấy raw tenant ID làm metric label |

Không dùng **“ít pages”** làm mục tiêu đơn độc. Có thể giảm pages bằng cách tắt cảnh báo, nhưng nguy cơ **missed incidents** tăng. Cần cân bằng nhiễu và độ nhạy, nhất là với money correctness và security alerts.

## 38. Một bảng tổng hợp: phát hiện đúng, xử lý đúng

| Sự cố | Alert ưu tiên | Thông tin support | Runbook đầu tiên |
|---|---|---|---|
| GET 5xx diện rộng | Error-budget burn/availability | Route, version, request IDs, time | Dependency & deploy triage |
| p99 tăng nhưng 5xx thấp | Latency SLI + saturation | Client vs server observed latency | Slow trace/DB/queue |
| POST timeout outcome UNKNOWN | Unknown-outcome backlog + dependency | Operation ID, stable-key handling | Idempotency/reconciliation |
| Một client 429 liên tục | Non-page support/quota ticket | Rate scope, Retry-After, SDK attempts | Quota & client backoff |
| Global limiter trả 429 sai | Error/429 anomaly đa tenants | Affected routes/versions | Rate limiter incident |
| 401/403 tăng hàng loạt | Auth availability/policy anomaly | Non-sensitive client reference, error code | Identity & policy triage |
| Webhook giao trễ | Oldest pending age/DLQ | Event/delivery IDs sau xác thực | Subscriber/replay runbook |
| Export job không xong | Job completion SLI | Job ID, status, creation time | Worker/queue/storage |
| Hai captures cho một intent | Business uniqueness violation | Operation references giới hạn quyền | Containment/finance reconcile |
| Cross-tenant data visibility | Security incident | Tối thiểu, qua kênh bảo mật | Containment & audit |
| Audit thiếu record | Audit completeness/backlog | Internal audit IDs, timeline | Outbox/ledger reconciliation |

**Kết luận phần thực hành:** alert chỉ hữu ích nếu khi mở nó, người trực biết **mức ảnh hưởng, nơi xem bằng chứng, người phối hợp và hành động nào an toàn**. Thông tin hỗ trợ cần đủ để đối chiếu sự thật nhưng không biến quy trình vận hành thành một đường truy cập dữ liệu trái quyền.

## 39. Quản lý cảnh báo như cấu hình có version

Cảnh báo không nên chỉ tạo thủ công rồi biến mất khi người quản trị đổi nhóm. Mỗi rule cần lưu:

- Tên, mô tả **mục tiêu phát hiện**, SLI hoặc triệu chứng.
- Query, ngưỡng, lookback, persistence, điều kiện firing và resolved.
- Severity, owner, primary/secondary on-call.
- Grouping, deduplication, inhibition và silence policy.
- Runbook, dashboard, escalation, đường liên hệ.
- Phạm vi labels và giới hạn dữ liệu nhạy cảm.
- Change history, người review, lần kiểm thử cuối cùng.

### Mẫu Prometheus-style rule

```yaml
groups:
  - name: example-orders-api
    rules:
      - alert: OrdersHigh5xxFraction
        expr: |
          (
            sum(rate(api_http_requests_total{
              service="orders-api",
              route="/v1/orders",
              status_class="5xx"
            }[10m]))
            /
            clamp_min(
              sum(rate(api_http_requests_total{
                service="orders-api",
                route="/v1/orders"
              }[10m])),
              1e-9
            )
          ) > 0.05
          and
          sum(increase(api_http_requests_total{
            service="orders-api",
            route="/v1/orders"
          }[10m])) > 500
        for: 5m
        labels:
          severity: page
          owner: api-oncall
        annotations:
          summary: Elevated Orders API 5xx fraction
          runbook: https://runbooks.example.test/orders-errors
          dashboard: https://observability.example.test/d/orders-api
```

Đây là **ví dụ minh họa**, không phải rule production sẵn sử dụng: phải kiểm tra labels, population SLI, sample traffic, missing-data behavior, quotas, rolling windows và ngưỡng phù hợp dịch vụ. Nếu metrics không tồn tại, một biểu thức không trả dữ liệu có thể **không kích hoạt alert**; phải thiết kế giám sát đường telemetry riêng.

## 40. Kiểm thử cảnh báo bằng sự cố mô phỏng

| Kịch bản | Tín hiệu mong đợi | Điều cần xác minh |
|---|---|---|
| Valid create-order 5xx tăng kéo dài | Availability/error-budget alert | Firing đúng rule, đúng đội |
| 5xx spike ngắn tự phục hồi | Không page sai theo policy | Hạn chế nhiễu mà không che sự cố |
| Latency tăng do DB pool | Latency/saturation | Dashboard/trace tìm được bottleneck |
| Gateway trả 404 sai cho mọi caller | Availability/4xx anomaly | Không bỏ sót do chỉ theo 5xx |
| Global limiter trả 429 nhầm | Quota anomaly | Phân biệt caller vượt quota |
| Một client hợp lệ bị config 401 | Auth anomaly hoặc support ticket | Scope đúng, không tự công bố user data |
| PSP timeout sau commit | Unknown-outcome + dependency | Runbook không tạo key mới |
| Idempotency store race | Duplicate-effect alert | Dựa vào domain ledger, không HTTP count |
| Webhook receiver ngừng ACK | Queue oldest age/DLQ | Không gây double effect khi redrive |
| Worker export crash | Job completion SLI | HTTP 202 không che job failed |
| Audit outbox relay đứt | Audit backlog/integrity | Bảo vệ completeness, escalation |
| Collector mất kết nối | Telemetry health alert | Không coi thiếu dữ liệu là dịch vụ khỏe |
| Alert receiver lỗi | Escalation test | Secondary nhận được |
| Silence hết TTL | Tự rà soát hoặc hết hạn | Không che alert vô thời hạn |

Cần thử ở môi trường an toàn/sandbox. **Không tự tạo double charge trên khách hàng thật** để kiểm tra alert; dùng synthetic PSP, test tenants hoặc fault injection không tạo external effect.

### Một cảnh báo chỉ được coi là sẵn sàng khi

```text
Detection: firing theo điều kiện thử nghiệm
Routing: đúng owner, primary và secondary
Payload: có value, threshold, time, route, runbook, dashboard
Privacy: không token/PII/idempotency key
Response: runbook dẫn tới bước kiểm tra đúng
Recovery: resolved sau ngưỡng đã công bố
Noise: transient không tạo nhiều pages không cần thiết
```

## 41. Hỗ trợ khi caller chỉ báo “lỗi xảy ra hôm qua”

Nếu không có request ID:

1. Xác thực người báo qua support portal và xác định client/tenant.
2. Thu khoảng thời gian có timezone, route, version, SDK version, error/status nếu có.
3. Dùng **metrics** khoanh vùng thời điểm/sự cố diện rộng.
4. Lọc **request logs** trong phạm vi quyền, không tìm rộng toàn hệ thống không kiểm soát.
5. Tìm representative traces nếu còn trong retention và được sampling.
6. Nếu có operation reference, đối chiếu canonical state/audit.
7. Ghi confidence và giới hạn bằng chứng; không tự khẳng định action chưa xảy ra chỉ vì log hết retention.

**Không yêu cầu gửi Bearer token để tái hiện lỗi.** Dùng sandbox credentials thích hợp và tuyệt đối không dùng dữ liệu khách hàng khác làm ví dụ hỗ trợ.

## 42. Sự cố liên quan contract/versioning

Một số lỗi chỉ xảy ra với SDK hoặc app versions cũ:

- Strict decoder lỗi vì enum value mới.
- API v1 nhận nhầm representation v2 do gateway routing.
- Cursor v1 không tương thích khi server đổi sort/default.
- Header `Content-Type` hoặc error body thay mà không thông báo.
- Rate limit, max body, timeout đổi ở gateway.
- Auth scope hoặc token audience đổi khiến client cũ nhận `403/401`.
- API POST chuyển sync `201` sang async `202`, client vẫn tưởng đã hoàn tất.

Support bundle cho trường hợp này nên có:

| Trường | Vì sao cần |
|---|---|
| Requested API version | Client yêu cầu contract nào |
| Resolved API version | Server đã phục vụ contract nào |
| SDK/client version | Strict decoder/retry behavior |
| `Accept` và `Content-Type` | Content negotiation |
| HTTP status + error code | Logic xử lý lỗi |
| Deployment/release window | Tìm điểm thay đổi |
| Client cohort (có quyền) | Canary rollout |
| Request/trace reference | Correlation |

Khi khắc phục, giữ **semantics của v1 đang hỗ trợ**, không dùng việc đã phát hành v2 để giải thích tại sao v1 được phép hỏng. Đồng thời không rollback các bản vá bảo mật chỉ để trả lại behavior không an toàn.

## 43. Retry storm: lỗi tích hợp có thể khuếch đại sự cố

Giả sử client có 3 attempts, gateway 2 attempts và service gọi PSP 3 attempts. Trong mô hình retry lồng nhau, một logical request có thể tới:

```text
3 × 2 × 3 = 18 downstream attempts
```

Các giới hạn và thời gian thực tế phụ thuộc implementation. Alert nên theo:

- Retry attempts và ratio retries/business operation.
- Upstream `429/503/504`, `Retry-After`.
- Queue wait, in-flight operations, saturation.
- PSP timeout và UNKNOWN reconciliation backlog.
- Idempotency replays/mismatches.
- Business effects committed, **không nhầm với HTTP attempts**.

Mitigation thường là **giảm tải, giới hạn concurrency, retry budget và jitter/backoff**, không phải tăng số lần retry vô hạn. Hướng dẫn đối tác rõ khi nào có thể retry cùng key và khi nào phải tra status trước.

## 44. Chống cảnh báo sai trong các luồng đặc biệt

| Luồng | Cạm bẫy | Sửa |
|---|---|---|
| Bulk API trả HTTP 200 nhưng có item fail | 2xx được coi tất cả thành công | Item-level outcome metrics |
| POST tạo async job trả 202 | “Job succeeded” bị đếm sớm | Job completion SLI |
| Payment retry trả lại 201 | Đếm hai lần tạo/capture | Business commit metric |
| Webhook được giao lại | Đếm attempts thành event mới | Logical event vs delivery ID |
| Client bị rate limit hợp lệ | Coi mọi 429 là outage | Quota scope/caller-tier classification |
| 404 bị che vì không có quyền | Coi mọi 404 là resource thật sự không tồn tại | Internal auth decision, scoped |
| Audit relay chậm | Không thấy record = không có action | Ledger/audit reconciliation |
| Traces được sample 1% | Không có trace = request chưa tới | Request logs/metric/domain status |

**Metric dictionary** phải ghi rõ đơn vị “attempt”, “item”, “job”, “event occurrence” hay “committed effect” để on-call không đọc sai dashboard.

## 45. Bài tập tình huống

Giả sử Orders API có `POST /v1/orders`, `GET /v1/orders`, export jobs, webhook và payment provider bên ngoài. Có metrics, logs, sampled traces và durable audit outbox.

**Câu 1.** Alert chỉ nói “CPU >90% trong 15 giây” không kèm customer impact. Có đủ tốt để page ngay không?

**Câu 2.** POST 5xx tăng từ 0.1% lên 8% trong 10 phút trên nhiều tenants. Alert payload nên có gì?

**Câu 3.** Một client có 100 requests và một lỗi 503. Có tự suy SEV1 outage không?

**Câu 4.** Vì sao error-budget burn rate bổ ích hơn chỉ đếm số 5xx?

**Câu 5.** Payment capture bị commit hai lần trong khi HTTP 2xx vẫn bình thường. Có cần alert không?

**Câu 6.** Một đối tác riêng lẻ nhận 429 vì vượt quota hợp lệ. Có nhất thiết page toàn bộ hệ thống không?

**Câu 7.** Router hỏng làm mọi caller nhận 404. Alert chỉ nhìn 5xx sẽ thế nào?

**Câu 8.** Alert gửi raw Authorization và Idempotency-Key vào pager. Có an toàn không?

**Câu 9.** Đối tác báo timeout không có request ID. Support điều tra thế nào?

**Câu 10.** Tại sao request ID không thay thế operation ID?

**Câu 11.** Một create-order operation được retry ba lần, chỉ tạo một đơn. Metric HTTP attempts và business effects nên khác thế nào?

**Câu 12.** PSP timeout sau khi nhận capture. Có thể nói “payment failed, hãy tạo intent mới” ngay không?

**Câu 13.** Không thấy audit ORDER_CREATED sau POST timeout. Có chứng minh đơn chưa được tạo không?

**Câu 14.** Subscriber webhook trả 5xx trong 30 phút, DLQ tăng. Nên giám sát gì?

**Câu 15.** Webhook giao lại hai lần với cùng event ID. Consumer cần làm gì?

**Câu 16.** POST export job trả 202 trong 20 ms; job mất 40 phút thay vì cam kết 5 phút. API đang khỏe không?

**Câu 17.** `403` tăng sau khi sửa lỗi phân quyền xuyên tenant. Có nên bật lại lỗ hổng để dừng alert không?

**Câu 18.** Một DB outage tạo 60 pages ở sáu dịch vụ. Làm gì giảm nhiễu?

**Câu 19.** Người quản trị silence mọi alert trong 30 ngày không có owner. Vấn đề gì?

**Câu 20.** 5xx đã biến mất nhưng còn hàng trăm payment outcomes UNKNOWN. Sự cố đã hoàn tất chưa?

**Câu 21.** Đối tác đính kèm screenshot chứa token. Support nên làm gì?

**Câu 22.** Metric dùng `order_id` làm label. Rủi ro gì?

**Câu 23.** p95 của hai instances là 100 ms và 500 ms. Lấy trung bình 300 ms có phải p95 toàn API không?

**Câu 24.** Primary on-call không acknowledge alert. Cần điều gì?

**Câu 25.** Metric backend mất kết nối, dashboard bỗng không còn lỗi. Có thể kết luận dịch vụ đã khỏe chưa?

**Câu 26.** V2 đổi POST từ 201 sang 202 job, alert hiện tại coi mọi 2xx là order completed. Sai ở đâu?

### Đáp án và giải thích

1. **Chưa đủ.** CPU là tín hiệu tài nguyên; cần customer impact, owner, runbook, SLI và mức khẩn cấp theo policy.
2. **Route/version/env, error fraction và request count, window, threshold, first observed, severity, owner, dashboard, runbook**, không chứa secrets.
3. **Không mặc định.** Cần volume, thời gian, SLO, criticality và phạm vi.
4. **Liên kết với mức tiêu hao budget theo thời gian**, nhưng phải có traffic gating để tránh page do một mẫu ít.
5. **Có; rất nghiêm trọng.** Business correctness alert độc lập HTTP status.
6. **Không nhất thiết.** Thường dùng support/quota guidance; nếu limiter lỗi rộng mới page.
7. **Bỏ sót incident**. Phải có valid-request availability/4xx anomaly theo context.
8. **Không.** Redact secrets, dùng scoped references và dashboard có quyền.
9. Xác thực client qua support portal, thu time/route/status/version rồi tra metrics, logs, domain state theo quyền.
10. Request ID là một HTTP attempt; operation ID là **logical business intent** có thể qua nhiều retries.
11. HTTP attempt count 3, committed order count/audit 1; các replay phải được phân biệt.
12. **Không.** UNKNOWN cần reconciliation, không gửi intent mới mù quáng.
13. **Không.** Có thể audit delay/gap, trace sampling hoặc log retention; cần domain ledger và audit pipeline.
14. Oldest pending age, delivery attempts/errors, retry/DLQ, subscription scope, retention.
15. Durable inbox/dedupe theo logical event ID để chỉ tạo một business effect.
16. **Không.** HTTP admission nhanh nhưng job completion SLI thất bại.
17. **Không.** Giữ bảo mật, phân loại alert và sửa client/quyền hợp lệ.
18. Alert grouping/deduplication/inhibition có kiểm soát, owner routing; không che security/business correctness signals.
19. Silence không có TTL/review có thể che sự cố thật; cần reason, owner, expiry.
20. **Chưa đầy đủ.** Availability phục hồi nhưng reconciliation còn nghĩa vụ và rủi ro.
21. Bảo vệ và xử lý file theo chính sách, cân nhắc revoke/rotate token, yêu cầu bundle đã redacted.
22. High cardinality, chi phí lưu trữ và rò resource IDs.
23. **Không.** Percentile phải tổng hợp từ phân phối/histogram tương thích, không lấy trung bình percentiles.
24. Có secondary escalation, timeout và cơ chế điều phối người trực.
25. **Không.** Thiếu telemetry không đồng nghĩa không có sự cố; theo dõi collector/metrics backend health.
26. `202` chỉ nghĩa là accepted; cần job completion/business effect SLI.

## 46. Checklist trước khi bật cảnh báo API

- [ ] Mỗi alert thể hiện **triệu chứng, tác động, owner và hành động**.
- [ ] SLI/SLO có population, good/bad events, window, boundary và scope.
- [ ] Có alert cho availability, latency, saturation, error-budget burn và correctness.
- [ ] Phân biệt 4xx do caller, 429 quota hợp lệ, limiter bugs và 5xx/timeout.
- [ ] Có alert cho double business effects, UNKNOWN outcomes khi domain cần.
- [ ] Job completion, queue oldest age, webhook DLQ và reconciliation backlog được giám sát.
- [ ] Thresholds có minimum traffic, multi-window/hysteresis hoặc chính sách tương ứng.
- [ ] Payload nêu service, route/version, env, time, observed value, threshold và dashboard.
- [ ] Owner, primary/secondary on-call, severity, runbook và escalation rõ.
- [ ] Có grouping/dedup/inhibition/silence TTL chống alert fatigue.
- [ ] Không có token, PII, raw request body, raw URL hay idempotency key trong pager.
- [ ] Có correlation request/trace/operation/event/delivery/audit IDs đúng nghĩa.
- [ ] Support bundle/portal có xác thực tenant và dữ liệu tối thiểu.
- [ ] Runbook ngăn **retry bằng key mới** khi write outcome UNKNOWN.
- [ ] Có runbook cho 429, 503/504, auth, webhook, jobs, double effects và data leaks.
- [ ] Alert rules/config có version/owner và được test bằng fault injection.
- [ ] Đã thử cảnh báo bị mất, pager không ACK, collector outage và policy silence.
- [ ] Sự cố có kênh cập nhật đã xác nhận, không hứa ETA vô căn cứ.
- [ ] Xác minh hồi phục cả HTTP SLI lẫn jobs, webhook, business reconciliation.
- [ ] Post-incident review có timeline, detection gaps, action owner và tests.
- [ ] Retention, privacy, audit completeness và access control được tuân thủ.

## 47. Checklist khi xử lý một ticket tích hợp

- [ ] Xác thực người liên hệ và client/tenant theo support policy.
- [ ] Thu env, method, route template, API version, time window có timezone.
- [ ] Thu HTTP status, machine code và request/operation references phù hợp.
- [ ] Không thu Bearer token, mật khẩu, secret, raw Idempotency-Key hoặc PII không cần.
- [ ] Tra request log, sampled trace, metric và domain/audit trong phạm vi quyền.
- [ ] Phân biệt một HTTP attempt với business outcome.
- [ ] Nếu POST timeout: tra idempotency/operation status, đối soát PSP trước retry.
- [ ] Nếu 429: phân biệt quota với hard limit, hướng dẫn Retry-After/backoff.
- [ ] Nếu webhook/job: tra queue, status, TTL và replay idempotency.
- [ ] Không tiết lộ tồn tại tài nguyên ngoài quyền.
- [ ] Ghi nhận điều đã xác minh, điều chưa rõ và bước tiếp theo.
- [ ] Escalate đúng severity/security policy; không tự ý cấp quyền hoặc refund.
- [ ] Chuyển bài học thành docs/SDK/alert/runbook improvement khi cần.

**Kết luận:** Một hệ thống có metrics và logs phong phú vẫn có thể xử lý sự cố chậm nếu cảnh báo thiếu tác động, người chịu trách nhiệm hoặc hướng dẫn hành động. Cảnh báo API tốt cần **phản ánh trải nghiệm thực tế của bên gọi và kết quả nghiệp vụ**, phân biệt lỗi HTTP với side effects, đồng thời giảm nhiễu bằng SLI/SLO, grouping và escalation. Thông tin hỗ trợ phải có **thời điểm, route/version, machine code và correlation IDs** nhưng không chứa credentials hay dữ liệu ngoài quyền. Runbook cần kết hợp metrics, logs, traces, audit và canonical operation state — đặc biệt với retry, idempotency, webhook, async jobs và kết quả UNKNOWN. Khi cảnh báo có thể kiểm thử, support có bằng chứng và incident communication minh bạch, API mới có thể được vận hành đúng như **một hợp đồng tích hợp đáng tin cậy**.
