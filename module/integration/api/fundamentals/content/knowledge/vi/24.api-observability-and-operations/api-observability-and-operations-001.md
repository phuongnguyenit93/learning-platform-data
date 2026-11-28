# Phân biệt log, metric, trace và dữ liệu kiểm toán

Một đối tác gọi `POST /v1/orders` để tạo đơn hàng. Sau đó họ báo: “Tôi gửi request lúc 10:15, nhận lỗi timeout và không biết đơn đã được tạo chưa”. Đội vận hành phải trả lời nhiều câu hỏi khác nhau:

- **Tại sao** request chậm, bị timeout hoặc nhận `503`?
- **Có bao nhiêu** request bị lỗi trong 5 phút gần đây, latency p95 đang tăng tới đâu?
- Request này đã đi qua **API gateway, Orders service, database và Payment service** theo đường nào?
- **Ai** đã yêu cầu tạo đơn, hệ thống đã chấp nhận và thực hiện hành động nghiệp vụ gì, có tạo đơn trùng hoặc đổi trạng thái ngoài quyền không?

Không có một loại dữ liệu duy nhất trả lời tốt tất cả. **Log**, **metric**, **trace** và **dữ liệu kiểm toán (audit data/audit trail)** đều ghi nhận một phần sự thật, nhưng khác nhau về **mục tiêu, hình thức, chi phí thu thập, độ tin cậy, thời gian lưu, quyền truy cập và mức bảo đảm**.

Bài học thuộc chương **Khả năng quan sát và vận hành API**, nằm trong module `INTEGRATION_API_FUNDAMENTALS`. Module hướng tới thiết kế API như hợp đồng giữa các hệ thống từ HTTP request-response, dữ liệu, lỗi và phiên bản đến bảo mật, độ tin cậy, hiệu năng. Trong bối cảnh đó, observability không chỉ phục vụ debug: nó giúp **kiểm tra API có thực hiện đúng hợp đồng và bảo vệ quyền của phía gọi hay không**.

> Quy ước: Các tên endpoint, bản ghi, chính sách retention, ngưỡng SLO và số liệu đều là **ví dụ học tập**. Chúng không phải yêu cầu áp dụng chung cho mọi API hoặc thay thế chính sách bảo mật, kiểm toán và pháp lý của tổ chức.

## 1. Kết quả cần đạt

Sau bài, bạn có thể:

1. Phân biệt **log – metric – distributed trace – audit record** theo câu hỏi mà từng loại giải quyết.
2. Thiết kế **correlation** giữa HTTP request, trace, span, operation nghiệp vụ và audit event mà không trộn lẫn định danh.
3. Quyết định trường dữ liệu nào nên xuất hiện ở log/traces/metrics và trường nào **không được** ghi.
4. Diễn giải **rate, latency percentile, error rate, saturation** và những hạn chế của metric tổng hợp.
5. Hiểu trace propagation, sampling, span boundaries và bẫy **HTTP timeout không bằng business failure**.
6. Thiết kế dữ liệu kiểm toán có **actor, action, resource, tenant, outcome, timestamp, integrity** và phân quyền truy cập phù hợp.
7. Đo đúng một tác vụ gồm **retry, idempotency, queue, job bất đồng bộ và webhook**.
8. Tổ chức tra cứu sự cố, kiểm thử instrumentation, retention và checklist triển khai.

## 2. Bốn loại dữ liệu: bảng đối chiếu nhanh

| Loại | Câu hỏi điển hình | Đơn vị | Điểm mạnh | Giới hạn |
|---|---|---|---|---|
| **Log** | “Tại thời điểm này service đã ghi nhận lỗi gì?” | Một bản ghi sự kiện kỹ thuật hoặc nghiệp vụ | Chi tiết có ngữ cảnh, hỗ trợ debug | Khối lượng lớn, thiếu toàn cảnh nếu log rời rạc |
| **Metric** | “Tỷ lệ 5xx và p95 latency tăng thế nào?” | Giá trị đo/tổng hợp theo thời gian | Dashboard, alert, xu hướng, SLO | Mất chi tiết từng request; cardinality cần kiểm soát |
| **Trace** | “Request này mất thời gian ở các bước nào?” | Một trace gồm nhiều spans | Liên kết luồng qua dịch vụ, thấy critical path | Sampling và propagation có thể làm trace thiếu |
| **Audit data** | “Ai/đối tượng nào đã làm gì, với quyền nào, kết quả nào?” | Bản ghi hành động có ý nghĩa truy cứu | Trách nhiệm, điều tra, đối soát, kiểm soát truy cập | Đòi độ đầy đủ/toàn vẹn/quản trị chặt, khác debug logs |

**Tất cả có thể có timestamp, ID và field trùng nhau**, nhưng không vì thế chúng là cùng một lớp dữ liệu. Một dòng “order created” trong log **chưa chắc** đáp ứng tiêu chí của audit trail. Một trace có 200 spans **không tự chứng minh** đã có một thanh toán duy nhất.

### Ví dụ một hiện tượng, bốn góc nhìn

- Log: `payment provider returned timeout after 800ms`.
- Metric: `payment_dependency_timeout_total` tăng 120 trong 10 phút.
- Trace: span `POST /provider/capture` kéo dài 800 ms, chiếm phần lớn request.
- Audit: `actor=service-order, action=PAYMENT_CAPTURE_REQUESTED, operation=cap_81, outcome=PENDING_RECONCILIATION`.

**Log cho chi tiết, metric cho xu hướng, trace cho quan hệ nhân quả kỹ thuật, audit cho trách nhiệm hành động nghiệp vụ.**

## 3. Một request có thể tạo dữ liệu ở nhiều tầng

```mermaid
flowchart TD
    C["Partner client"] --> G["API gateway"]
    G --> O["Orders API"]
    O --> DB[("Orders database")]
    O --> P["Payment provider"]
    O --> Q["Outbox / event broker"]
    Q --> W["Webhook worker"]

    G -.-> L["Structured logs"]
    O -.-> L
    P -.-> L
    W -.-> L
    G -.-> M["Metrics / SLI"]
    O -.-> M
    P -.-> M
    G -.-> T["Distributed traces"]
    O -.-> T
    Q -.-> T
    O -.-> A["Durable audit records"]
    DB -.-> A
```

Sơ đồ mang tính khái niệm. Trong triển khai thực tế, việc ghi audit có thể nằm **trong cùng transaction với thay đổi nghiệp vụ**, hoặc đi qua outbox/event ledger phù hợp; không nên xem mũi tên tới audit store như một network call không đáng tin rồi tuyên bố đã bảo đảm toàn vẹn.

### Sự khác nhau giữa request và operation

Một **HTTP attempt** có thể bị retry, nhưng cùng một **business operation** chỉ được phép tạo một hiệu ứng theo hợp đồng idempotency. Vì vậy:

- Một operation có thể xuất hiện ở **nhiều request logs**.
- Một operation có thể gắn với **nhiều trace IDs** vì retry/queue.
- Metric đếm **attempts** có thể lớn hơn metric đếm **successful business effects**.
- Audit phải phản ánh **đúng số hành động nghiệp vụ**, không cộng thêm một lần chỉ vì HTTP retry.

## 4. Log là gì?

**Log** là bản ghi một sự kiện hoặc trạng thái quan sát được trong quá trình phần mềm chạy. Log phù hợp để trả lời câu hỏi cụ thể: *service nào nhận yêu cầu, xử lý qua nhánh nào, trả lỗi gì và có điều gì bất thường?*

Một log có thể là text tự do:

```text
2026-11-27T10:15:03Z ERROR order creation failed
```

Nhưng trong hệ thống API nhiều dịch vụ, **structured logging** hữu ích hơn:

```json
{
  "timestamp":"2026-11-27T10:15:03.321Z",
  "severity":"ERROR",
  "service":"orders-api",
  "environment":"production",
  "event":"payment_dependency_timeout",
  "http":{"method":"POST","route":"/v1/orders","status_code":504},
  "trace_id":"4f3c10ea27b14288bba9610fea0930df",
  "span_id":"2cf6a5d3a947b812",
  "request_id":"req_7e82",
  "operation_id":"create_order_op_81",
  "error":{"code":"PAYMENT_UPSTREAM_TIMEOUT","retryable":false},
  "duration_ms":842
}
```

Bản ghi minh họa. `retryable:false` ở đây không có nghĩa operation chắc chắn thất bại; nó có thể nói **không được tự động retry như lệnh mới khi trạng thái thanh toán chưa rõ**.

### Ưu điểm của structured log

- Máy có thể lọc theo `service`, `event`, `trace_id`, `error.code`.
- Tránh phải parse thông báo tiếng Việt/tiếng Anh để điều khiển alert.
- Dễ liên kết log với trace và request.
- Có thể đặt schema, validate và redaction theo field.
- Phân biệt HTTP route pattern với URI cụ thể.

**Không nên để mọi ngữ cảnh trong một chuỗi `message` tự do**, đặc biệt khi cần phân tích lỗi theo code.

## 5. Những trường log API nên công bố nội bộ

| Trường | Mục đích | Lưu ý |
|---|---|---|
| `timestamp` | Thời điểm sự kiện quan sát được | RFC 3339 + timezone; clock synchronization |
| `severity` | DEBUG/INFO/WARN/ERROR… | Định nghĩa nhất quán |
| `service.name` | Nguồn phát | Không phụ thuộc tên instance tạm |
| `deployment.environment` | Production/staging | Phân biệt lỗi môi trường |
| `event.name` | Loại sự kiện ổn định | Tốt hơn parse message |
| `http.request.method` | Method | Tránh ghi request body |
| `http.route` | Route template như `/orders/{id}` | Không dùng path chứa PII làm metric label |
| `http.response.status_code` | HTTP outcome | Không tự đồng nghĩa business outcome |
| `duration_ms` | Thời gian xử lý | Ghi rõ measured boundary |
| `trace_id` / `span_id` | Liên kết phân tán | Không phải dữ liệu xác thực |
| `request_id` | Theo dõi một HTTP attempt | Header client cấp có thể không đáng tin |
| `operation_id` | Theo dõi ý định nghiệp vụ | Không dùng làm public auth token |
| `error.code` | Nhóm lỗi ổn định | Không ghi stack trace lộ secrets |
| `tenant_scope` | Tách vùng vận hành | Hash/alias/pseudonymization tùy chính sách |

Có thể dùng quy ước tên field của OpenTelemetry hoặc quy ước nội bộ; điều quan trọng là **thống nhất ý nghĩa và có schema version**. Tên chính xác không tự biến log thành một nguồn dữ liệu kiểm toán đáng tin.

## 6. Mức độ log và cách tránh “log mọi thứ”

Các mức thường gặp:

- **DEBUG:** chi tiết nhánh xử lý, chỉ bật có giới hạn và kiểm soát dữ liệu.
- **INFO:** sự kiện vận hành dự kiến như service startup, request summary.
- **WARN:** retry, degraded dependency, input bất thường đã xử lý.
- **ERROR:** thao tác không hoàn thành theo đường kỹ thuật đã công bố.
- **FATAL/CRITICAL:** sự cố không thể tiếp tục phục vụ, tùy convention.

Không nên tạo một ERROR log cho mỗi lần client gửi `404` bình thường; điều này có thể tạo noise và chi phí. Ngược lại, một `200` chứa **per-item business errors** trong batch có thể cần cảnh báo nghiệp vụ dù không có 5xx.

### Khối lượng và độ chi tiết

Nếu hệ thống xử lý 50.000 requests/phút, ghi toàn bộ headers/body cho mỗi request vừa tốn tiền vừa nguy hiểm. Các chiến lược:

- Summary log cho request với **route, status, duration, trace ID**.
- Log chi tiết cho lỗi có ngữ cảnh nhưng **redact secrets/PII**.
- Sampling hoặc giảm mức log cho đường high-volume.
- Dynamic log level có TTL, audit ai đã thay cấu hình.
- Giới hạn dung lượng/truncate có kiểm soát, không làm hỏng JSON.
- Tách các luồng log nhạy cảm và quyền đọc.

**Debug logs có thể được sampling hoặc xóa theo retention. Vì vậy không dùng debug log làm bằng chứng kiểm toán bắt buộc.**

## 7. Event logs và audit logs không đồng nghĩa

Một dòng log:

```json
{"event":"order_cancelled","orderId":"ord_2048"}
```

có thể phù hợp để debug, nhưng **không đủ** trả lời ai đã hủy đơn, vì sao được phép, trạng thái trước/sau, transaction đã commit chưa, sự kiện có bị ghi trùng/thiếu hay không.

Audit record cần tối thiểu:

- **Actor:** user/service đã xác thực, acting-on-behalf-of nếu có.
- **Action:** hành động nghiệp vụ hoặc thay đổi quyền rõ tên.
- **Target:** loại tài nguyên và ID.
- **Scope:** tenant/organization, phạm vi quản lý.
- **Outcome:** attempted/denied/committed/failed/unknown theo policy.
- **Time:** thời điểm có nghĩa nghiệp vụ và thời điểm ghi nhận.
- **Correlation:** request/operation/trace ID.
- **Integrity and governance:** cách lưu, chống sửa, retention, truy cập và đối soát.

**Audit trail cần thiết kế riêng như một capability đáng tin**, không chỉ bật log level INFO cho các method POST.

## 8. Metric là gì?

**Metric** là phép đo số học được tổng hợp để theo dõi **tốc độ, độ trễ, lỗi, tải và mức độ bão hòa theo thời gian**.

Ví dụ các dòng đo lường được minh họa dưới dạng Prometheus exposition:

```text
# HELP api_http_requests_total Number of HTTP requests observed.
# TYPE api_http_requests_total counter
api_http_requests_total{service="orders-api",route="/v1/orders",method="POST",status_class="2xx"} 213457
api_http_requests_total{service="orders-api",route="/v1/orders",method="POST",status_class="5xx"} 287

# HELP api_inflight_requests Current in-flight requests.
# TYPE api_inflight_requests gauge
api_inflight_requests{service="orders-api"} 18
```

Đây là ví dụ biểu diễn các chuỗi metric, không phải lời khuyên dùng nguyên tên/label; hệ thống đo có thể dùng format khác.

### Những kiểu metric thường dùng

| Kiểu | Ý nghĩa | Ví dụ |
|---|---|---|
| **Counter** | Tổng số tăng dần (có thể reset khi process restart) | Requests, retries, errors |
| **Gauge** | Giá trị tại một thời điểm, có thể tăng/giảm | Queue depth, in-flight operations |
| **Histogram** | Phân phối phép đo theo buckets | Latency, response bytes, DB query time |
| **Summary/quantile aggregate** | Thống kê trên một tập mẫu theo cách exporter định nghĩa | Latency quantiles, tùy hệ thống |

**Không cộng thẳng giá trị raw counter qua reset** để tính request rate. Nên dùng hàm tính rate/increase của hệ thống quan sát với khoảng thời gian đủ phù hợp.

## 9. Metric labels: ít và ổn định

Các chiều an toàn tương đối để tổng hợp:

```text
service=orders-api
environment=production
http.route=/v1/orders/{orderId}
http.method=GET
http.status_class=5xx
api.version=v1
client.tier=standard
```

Các chiều nguy hiểm nếu dùng làm metric labels:

```text
order_id=ord_2048
request_id=req_7e82
trace_id=4f3c...
idempotency_key=...
user_email=...
raw_url=/orders/ord_2048?token=...
```

Lý do: mỗi giá trị mới tạo thêm **time series**; cardinality cao làm tốn bộ nhớ, lưu trữ và tài nguyên query. Bên cạnh đó còn có nguy cơ lộ dữ liệu khách hàng.

### Cardinality là phép nhân

Nếu một metric dùng 10 routes, 5 HTTP methods, 6 status groups và 3 environments, số tổ hợp lý thuyết tới:

```text
10 × 5 × 6 × 3 = 900 series
```

Thêm `request_id` duy nhất cho mỗi request có thể đẩy số series lên hàng triệu. **Không nên hy sinh an toàn và độ ổn định của metric store chỉ để truy từng request bằng label**. Dùng logs/traces với correlation IDs cho mục tiêu đó.

## 10. Từ metric đến SLI, SLO và alert

**SLI** là một chỉ số cho biết mức dịch vụ được quan sát, **SLO** là mục tiêu cho SLI trong một khoảng thời gian và điều kiện cụ thể. Ví dụ:

- Availability SLI: tỷ lệ yêu cầu hợp lệ được phục vụ thành công theo định nghĩa.
- Latency SLI: tỷ lệ yêu cầu hoàn tất dưới 300 ms, hoặc p95 theo workload.
- Correctness SLI: tỷ lệ operations không tạo double effect/không sai trạng thái.
- Freshness SLI: độ trễ đồng bộ read model/queue.
- Saturation: số công việc đang xử lý, queue lag, DB pool utilization.

### Ví dụ định nghĩa

```text
Service: Orders API
Workload: GET /v1/orders/{id}, authenticated clients
Good event: valid request được trả kết quả đúng theo contract
             trong <= 300ms
Window: rolling 28 days
Objective (ví dụ): >= 99.5% good events
```

Mục tiêu chỉ minh họa. Nếu tính tất cả `4xx` do input client sai vào server downtime, availability SLI có thể gây hiểu lầm. Nhưng **không thể bỏ qua mọi 4xx**: `429` khi API tự đặt quota quá thấp hoặc auth failures do server bug có thể ảnh hưởng trải nghiệm và cần SLI riêng.

**Metric cho biết mức độ và xu hướng**, nhưng metric 5xx giảm không chứng minh mọi operation được thực hiện đúng: business effect sai có thể xảy ra sau HTTP 200.

## 11. Histogram và percentile: đừng chỉ đo trung bình

Hai hệ thống cùng latency trung bình 100 ms có thể trải nghiệm khác nhau:

- A: gần như mọi request 100 ms.
- B: phần lớn 20 ms, một số ít timeout 2 giây.

Người dùng B thấy ứng dụng thỉnh thoảng treo; trung bình che khuất. Do đó nên đo **p50, p95, p99**, histogram và error rate.

### Lưu ý toán học quan trọng

- Percentile từ histogram phụ thuộc bucket/resolution.
- **Không lấy trung bình cộng p95 của các instance để có p95 toàn hệ thống**. Muốn tổng hợp cần phân phối/histogram tương thích.
- p99 với rất ít samples dễ nhiễu, cần số lượng mẫu đủ và khoảng thời gian hợp lý.
- Endpoint có workload khác nhau không nên gộp hết thành một p95 rồi mất tín hiệu.
- `client-observed latency` có thể gồm network/gateway/SDK retries, còn `server duration` đo ranh giới khác.

Ví dụ **latency API server 80 ms** nhưng client phải retry hai lần và tổng thời gian 2 giây. Cả hai phép đo đều có ích nhưng trả lời câu hỏi khác nhau.

## 12. Trace là gì?

**Distributed trace** mô tả một chuỗi xử lý liên quan qua nhiều service và process. Nó thường gồm các **spans**, mỗi span mô tả một hoạt động có:

- `trace_id`: định danh của trace.
- `span_id`: định danh một span.
- Parent/links để diễn đạt quan hệ.
- Start/end timestamps, duration, status, attributes.
- Events gắn với span (khi phù hợp).

Ví dụ một request:

```text
Trace 4f3c10ea27b14288bba9610fea0930df
  Gateway SERVER span                      1,050 ms
    Orders API SERVER span                    970 ms
      Validate & authorize                     12 ms
      DB query                                 28 ms
      Payment provider CLIENT span            820 ms
      DB transaction                           45 ms
      Outbox publish                           10 ms
```

Các span có thể overlap nên **không cộng duration của tất cả spans để suy tổng latency**. Dùng critical path và parent-child relationships.

### Trace trả lời điều gì tốt?

- Service nào là điểm nghẽn?
- Chậm ở DB, network, payment provider hay queue?
- Một request tạo bao nhiêu downstream calls?
- Retry ở gateway/SDK có tạo nhiều attempts không?
- Những nhánh xử lý nào xảy ra khi `503` tăng?
- Sự khác nhau giữa một request thường và một request chậm?

**Trace không thay audit**: sampling có thể bỏ trace, attributes bị redaction và thời gian lưu có thể ngắn.

## 13. Trace context: nhận diện và truyền qua HTTP

Một cơ chế phổ biến là W3C Trace Context với `traceparent`:

```http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
traceparent: 00-4f3c10ea27b14288bba9610fea0930df-2cf6a5d3a947b812-01

{"cartId":"cart_71"}
```

Trong `traceparent`, các thành phần minh họa chứa version, trace ID, parent span ID và flags. **Không được coi traceparent là credential hay bằng chứng caller có quyền**.

Khi Orders API gọi Payments service, nó có thể tạo child span và truyền context tiếp. Mỗi hop cần propagation/instrumentation đúng, nếu không trace chỉ dừng ở gateway.

### Trust boundary

Header trace do client không tin cậy gửi có thể gây:

- Trace ID collision hoặc poisoning nếu không validate.
- Abuse qua trace baggage/attributes lớn.
- Lộ metadata nếu nhận nguyên baggage do bên ngoài gửi.
- Sampling có thể bị thao túng nếu tin cờ client tùy tiện.

Ở ingress cần **validate, limit và sanitise trace context**, đặt sampling policy phía server và không dựa vào trace ID để authorize hoặc quyết định ownership.

## 14. Request ID, trace ID, operation ID, event ID khác nhau

| ID | Phạm vi | Tình huống |
|---|---|---|
| `request_id` | Một HTTP request/attempt | Retry tạo request ID mới |
| `trace_id` | Một luồng xử lý được instrument | Có thể nối spans trong một trace; retry có thể trace khác |
| `span_id` | Một đoạn công việc | HTTP server span, DB query span |
| `operation_id` | Một logical business operation | Retry cùng intent giữ operation identity |
| `idempotency_key` | Khóa chống xử lý lại cùng request semantics | Không tự là operation ID toàn hệ thống |
| `event_id` | Một business event occurrence | Webhook retries giữ cùng event ID |
| `delivery_id` | Một delivery/attempt | Mỗi lần gửi webhook có thể khác |
| `audit_event_id` | Một audit record duy nhất | Phục vụ truy xuất/đối soát theo policy |

**Không dùng một ID cho tất cả** chỉ để correlation đơn giản. Mỗi ID có lifecycle và mức tin cậy riêng. Có thể lưu liên kết giữa IDs như thuộc tính để điều tra nhiều bước.

### Ví dụ ba lần thử một operation

```text
logical create-order operation: op_81
  attempt 1: req_A, trace_X -> timeout
  attempt 2: req_B, trace_Y -> replay in-progress
  attempt 3: req_C, trace_Z -> replay committed order

Business order created: 1
HTTP attempts: 3
Audit record for committed creation: 1 (theo policy)
```

Thực tế có thể có audit records cho **các hành động từ chối/nhận yêu cầu** ngoài một record commit, nhưng **không được đếm mỗi retry như một lần tạo đơn thành công**.

## 15. Trace sampling và giới hạn quan sát

Lấy trace ở mọi request rất tốn chi phí. Các cách:

- **Head sampling:** quyết định sớm khi request bắt đầu.
- **Tail sampling:** giữ trace dựa trên thông tin thu được cuối luồng (cần buffer/điều phối).
- **Rule-based sampling:** giữ tỉ lệ cao hơn cho lỗi hoặc operations quan trọng.
- **Adaptive sampling:** điều chỉnh dựa trên traffic/resource budgets.

Điểm cốt lõi: **trace bị sample out không có nghĩa request không xảy ra**.

### Một bẫy khi điều tra

Nếu 1% traces được lưu và bạn tìm trace cho request của khách hàng mà không thấy, không thể kết luận client không gọi API. Cần xem request log/metric/audit theo scope và retention phù hợp.

Tail sampling cũng có thể thiếu dữ liệu nếu collector crash hoặc buffer đầy. Vì vậy **không dùng trace sampling làm cơ chế lưu trữ bằng chứng kiểm toán bắt buộc**.

## 16. Audit data khác biệt ở mục đích và mức cam kết

**Audit trail** phục vụ khả năng giải trình: **actor nào, trong vai trò/quyền nào, đã tác động tới tài nguyên nào, hành động gì, lúc nào, kết quả gì, và bản ghi có đáng tin khi điều tra hay không**.

Nó có thể dùng cho:

- Điều tra thay đổi quyền, cấu hình hoặc dữ liệu nhạy cảm.
- Truy vết ai duyệt đơn, hoàn tiền hoặc hủy giao dịch.
- Đối soát sự kiện nghiệp vụ với ledger/outbox.
- Phát hiện thao tác trái phép.
- Cung cấp bằng chứng nội bộ/đối tác theo thỏa thuận và pháp luật áp dụng.
- Xác minh thao tác khẩn cấp/break-glass.

**Audit có yêu cầu khác nhau theo ngành và quy định cụ thể**. Không thể suy “mọi API phải giữ audit 7 năm”; retention, quyền xem, bất biến và yêu cầu bằng chứng phải theo luật/chính sách hiện hành của tổ chức.

## 17. Một audit record tốt trông như thế nào?

Ví dụ hủy đơn:

```json
{
  "auditEventId":"aud_5901",
  "eventType":"ORDER_STATUS_CHANGED",
  "recordedAt":"2026-11-27T10:15:04.115Z",
  "occurredAt":"2026-11-27T10:15:04.082Z",
  "actor":{
    "type":"USER",
    "subjectRef":"user-pseudonym-82",
    "actingOnBehalfOf":null
  },
  "action":"orders.cancel",
  "target":{
    "type":"order",
    "resourceRef":"ord_2048",
    "tenantRef":"tenant-alias-A"
  },
  "authorization":{
    "decision":"ALLOW",
    "policyVersion":"policy-17"
  },
  "outcome":"COMMITTED",
  "change":{
    "before":{"status":"confirmed","revision":18},
    "after":{"status":"cancelled","revision":19}
  },
  "correlation":{
    "operationId":"cancel-op-29",
    "requestId":"req_7e82",
    "traceId":"4f3c10ea27b14288bba9610fea0930df"
  }
}
```

Chỉ là **schema minh họa**. Tổ chức phải cân nhắc **không lưu toàn bộ before/after** nếu chứa PII, mật khẩu, token hoặc dữ liệu được hạn chế. Có thể lưu **field names, redacted diffs, hashes, references, actor pseudonyms** theo mục đích kiểm toán.

### Thời điểm trong audit

- `occurredAt`: thời điểm hành động có nghĩa nghiệp vụ/commit (theo contract).
- `recordedAt`: thời điểm hệ thống ghi nhận record vào audit store.
- `receivedAt`: nếu cần, thời điểm request/event tới.
- `publishedAt`: nếu audit được phát qua một kênh sau commit.

Các thời điểm này không phải một và có thể lệch khi queue/backfill. Nếu điều tra yêu cầu thứ tự chắc chắn, timestamp một mình có thể không đủ: cần **sequence/version/transaction ID** phù hợp.

## 18. Audit: “đã thử” khác “đã commit”

Một request có thể qua các trạng thái:

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> DENIED: authorization failed
    RECEIVED --> ACCEPTED: allowed
    ACCEPTED --> COMMITTED: business transaction commit
    ACCEPTED --> FAILED: known failure
    ACCEPTED --> UNKNOWN: external outcome uncertain
    UNKNOWN --> RECONCILED_SUCCESS
    UNKNOWN --> RECONCILED_FAILURE
```

**Không ghi audit event “ORDER_CANCELLED” chỉ vì server bắt đầu xử lý** nếu transaction sau đó rollback. Có thể ghi **ORDER_CANCEL_REQUESTED**, rồi ghi **ORDER_CANCEL_COMMITTED** sau commit, hoặc thiết kế các outcome records tường minh.

Tương tự, khi payment provider timeout sau khi nhận yêu cầu, audit nên phản ánh `UNKNOWN`/`PENDING_RECONCILIATION` chứ không tự tuyên bố “failed” hay “paid” khi chưa có bằng chứng.

### Cần kiểm toán các yêu cầu bị từ chối?

Tùy policy. Những hành động nhạy cảm như thay quyền, đọc dữ liệu hạn chế, đăng nhập quản trị, break-glass có thể cần lưu **DENIED** events, nhưng cần tránh lưu raw payload/PII. Audit denied attempts và audit committed changes **có mục tiêu và độ bền khác nhau**; định nghĩa riêng.

## 19. Vì sao audit thường cần gắn với transaction?

Giả sử code:

```typescript
await database.updateOrderStatus(orderId, "cancelled");
await auditService.write("ORDER_CANCELLED");
```

Nếu ứng dụng crash sau lệnh đầu, **đơn đã hủy nhưng không có audit record**. Nếu đảo thứ tự, có thể ghi “đã hủy” rồi transaction thất bại.

Với thay đổi cần audit đầy đủ, có thể ghi **business state + audit/outbox record trong cùng database transaction**:

```sql
BEGIN;

UPDATE orders
SET status = 'cancelled',
    revision = revision + 1
WHERE id = :order_id
  AND tenant_id = :verified_tenant_id
  AND status = 'confirmed'
  AND revision = :expected_revision;

-- Kiểm tra affected rows và quyền trước khi commit.
INSERT INTO audit_outbox (
  event_id, tenant_id, operation_id, event_type, payload
) VALUES (
  :audit_event_id,
  :verified_tenant_id,
  :operation_id,
  'ORDER_STATUS_CHANGED',
  :redacted_audit_payload
);

COMMIT;
```

Đây là **SQL phác thảo**, chưa có constraints, affected-row checks, schema, transaction isolation hay quy trình outbox relay. Nguyên tắc quan trọng: **nếu operation commit, bản ghi cần thiết để tái tạo audit cũng phải commit theo**, trong cùng ranh giới consistency khả thi.

Sau đó relay có thể gửi audit outbox tới audit store với **at-least-once delivery + dedupe by auditEventId**. Nếu relay retry, không được biến một business change thành hai audit events có nghĩa “hai lần hủy”.

## 20. Tính toàn vẹn của audit không chỉ là “không cho sửa UI”

Để audit có giá trị, cần xét:

- **Append-oriented/immutable storage policy**: hạn chế update/delete trực tiếp.
- **Least privilege**: API runtime chỉ được ghi, không có quyền xóa/sửa lịch sử.
- **Independent administration**: phân tách người vận hành ứng dụng và người duyệt audit khi cần.
- **Integrity controls**: checksum/chữ ký/hash chain/WORM theo rủi ro.
- **Durability and backups**: chống mất dữ liệu khi storage lỗi.
- **Completeness and reconciliation**: phát hiện thiếu bản ghi so với business transaction/ledger.
- **Retention/disposal**: lưu và xóa theo chính sách; không coi immutable là giữ vô hạn.
- **Access audit**: người đọc/xuất audit data cũng có thể cần được kiểm toán.

### Hash chain: có ích nhưng không phải phép màu

Một thiết kế:

```text
recordHash_i = SHA-256(
  canonicalRecord_i || recordHash_(i-1)
)
```

Chữ ký/hash chain giúp **phát hiện việc sửa chuỗi** nếu có **anchor/chứng cứ tin cậy lưu ngoài phạm vi người tấn công**. Nếu kẻ tấn công có quyền viết lại toàn bộ record và tái tính mọi hash, không có anchor, chain đơn thuần **không bảo đảm chống gian lận**.

Cần key management, trusted timestamp hoặc external attestation khi rủi ro yêu cầu; chỉ claim mức toàn vẹn đã được thiết kế và kiểm thử thực sự.

## 21. Audit trail, event sourcing và CDC không phải một thứ

| Khái niệm | Mục tiêu chính | Lưu ý |
|---|---|---|
| **Audit trail** | Giải trình ai làm gì và kết quả | Actor/context/quyền/outcome có thể là bắt buộc |
| **Domain events** | Truyền thông sự kiện nghiệp vụ cho consumers | Có thể thiếu actor/auth context |
| **Event sourcing** | Lưu diễn biến trạng thái như nguồn sự thật | Không tự đáp ứng mọi yêu cầu audit |
| **CDC** | Ghi nhận thay đổi data store | Có thể không biết ai/ý định nghiệp vụ |
| **Access logs** | Lưu requests truy cập | Không chứng minh state đã commit |
| **Security logs** | Tìm dấu hiệu tấn công/quyền bất thường | Có thể riêng với audit pháp lý |

Có thể tái sử dụng hạ tầng, nhưng **đừng đồng nhất semantics**. Một CDC row cho `orders.status` không nói ai phê duyệt hủy đơn. Một domain event `order.cancelled` cũng có thể không đủ bằng chứng về actor, authorization policy và idempotency outcome.

**Tốt hơn: xác định nghĩa vụ audit trước, rồi chọn nguồn dữ liệu đáp ứng chúng**.

## 22. Ghép bốn loại dữ liệu vào một transaction nghiệp vụ

Giả sử client gửi:

```http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: create-order-81
traceparent: 00-4f3c10ea27b14288bba9610fea0930df-2cf6a5d3a947b812-01

{"cartId":"cart_71"}
```

Một request thành công có thể tạo dữ liệu:

| Nguồn | Ví dụ bản ghi | Ý nghĩa |
|---|---|---|
| Log | `order_create_started`, `order_create_finished` với `request_id` | Handler chạy qua các nhánh nào |
| Metric | `api_http_requests_total{route="/v1/orders",status_class="2xx"} += 1` | Một HTTP attempt kết thúc 2xx |
| Trace | Spans gateway, authorization, DB transaction, outbox | Latency đến từ đâu |
| Audit | `ORDER_CREATED` cho `op_81`, outcome `COMMITTED` | Một hành động tạo đơn thực sự |
| Business metric | `orders_created_total += 1` | Một business effect được ghi nhận |

Nếu response 201 mất và client retry:

- **Request metric** có thể đếm thêm lần thử.
- **Log/trace** có thể có thêm request ID, trace ID mới.
- **Audit ORDER_CREATED** không nên xuất hiện hai lần như thể tạo hai đơn.
- **Business metric** không nên tăng lần thứ hai nếu request được replay.
- Cần biết response sau retry có replay bản ghi cũ hay chỉ trả status theo contract.

### Bài học về cách đếm

“HTTP 201 count” là số response trả 201, **không nhất thiết** là số đơn mới. Khi replay idempotency trả lại 201, cùng đơn có thể góp vào nhiều HTTP responses. Muốn đo số đơn thực sự đã tạo, cần **event/ledger/domain state** làm nguồn xác nhận và dedupe đúng.

## 23. Một bài toán, câu hỏi nào dùng nguồn nào?

| Câu hỏi điều tra | Nguồn ưu tiên | Nguồn bổ sung |
|---|---|---|
| “p99 latency tăng từ khi nào?” | Metric histogram | Trace samples, deploy logs |
| “Request `req_7e82` qua services nào?” | Trace theo trace ID | Logs theo request/correlation |
| “Tại sao payment provider trả timeout?” | Span latency + structured logs | Dependency metrics |
| “Đã xảy ra bao nhiêu retries?” | Attempt/retry metrics | Logs/trace |
| “Một đơn được hủy lúc nào và bởi ai?” | Durable audit | Domain DB, request logs |
| “Có ai thử sửa tài nguyên ngoài tenant không?” | Security/audit denied records theo policy | Authorization logs/metrics |
| “Đơn đã thật sự bị hủy chưa?” | Canonical domain state + audit committed | Outbox events |
| “Một webhook có giao lại nhiều lần không?” | Delivery logs/metrics | Event ID + audit of effects |
| “Tại sao client nhận 429?” | Quota metrics + response log | Gateway trace, tenant budget |
| “Có bằng chứng rằng 100% các thanh toán được audit?” | Reconciliation giữa ledger và audit | Audit delivery metrics |
| “Một actor có xem dữ liệu riêng tư không?” | Access audit theo policy | API access logs, authorization decisions |
| “Một lỗi ảnh hưởng bao nhiêu khách hàng?” | Aggregated metrics + scope-safe metadata | Authorized incident reports |

**Đừng dùng chỉ số sai cho câu hỏi đúng**: một biểu đồ 2xx không chứng minh 100% money captures đúng, và một audit record không cho thấy p99 của service đang tăng.

## 24. An toàn dữ liệu: loại gì không nên ghi vào telemetry?

Observability có thể trở thành một kênh rò rỉ nếu đội phát triển ghi raw request/response.

Những thứ thường cần tránh ghi nguyên dạng:

- `Authorization` bearer token, API key, cookie, session ID, CSRF token.
- Mật khẩu, OTP, reset token, private key, webhook signing secret.
- Full payment card/bank details và dữ liệu định danh không cần thiết.
- Địa chỉ, email, điện thoại, hồ sơ sức khỏe và dữ liệu riêng tư khi không cần cho mục tiêu vận hành.
- `Idempotency-Key` nếu chứa business identifiers hoặc dữ liệu caller tạo nhạy cảm.
- Raw request/response bodies trong lỗi validation của tài nguyên riêng tư.
- Full URI chứa query parameter nhạy cảm như `?access_token=...`.
- Raw stack traces lộ internal paths, SQL parameters hoặc secrets.

**Không thể định nghĩa một danh sách cố định hợp lệ cho mọi hệ thống**. Dữ liệu có thể ghi hay không phụ thuộc phân loại dữ liệu, mục đích, consent và luật/chính sách áp dụng.

### Thực hành giảm dữ liệu

1. Dùng **allowlist fields** được ghi thay vì chỉ blacklist một số từ khóa.
2. Thay resource ID nhạy cảm bằng **pseudonym/opaque reference** nếu đủ dùng.
3. Giới hạn độ dài nội dung và áp redact trước khi xuất khỏi service.
4. Tách log nhạy cảm khỏi log dùng cho dashboard rộng.
5. Cấu hình sampling/retention theo nhu cầu và mức độ nhạy cảm.
6. Kiểm thử lỗi parser/exception middleware vì chúng thường ghi raw body.
7. Không cấp quyền truy cập log/traces/audit cho mọi developer theo mặc định.
8. Có cơ chế phát hiện secrets trong telemetry pipeline.

**Hash không tự biến PII thành vô hại**: email/phone có không gian giá trị nhỏ có thể bị đoán bằng dictionary attack. Cần đánh giá pseudonymization, salt/HMAC và quyền truy cập đúng.

## 25. Quyền truy cập và retention khác nhau theo từng nguồn

Một chính sách minh họa:

| Nguồn | Retention ví dụ | Người được xem | Mục tiêu |
|---|---|---|---|
| High-volume DEBUG logs | Vài giờ tới vài ngày | SRE/dev on-call được phân quyền | Debug tạm thời |
| Structured application logs | 14–30 ngày | SRE/security theo phạm vi | Điều tra vận hành |
| Aggregated metrics | 30–90 ngày chi tiết; dài hơn sau tổng hợp | Ops, dashboard đã giới hạn | Trend/SLO |
| Sampled traces | 3–14 ngày | On-call/troubleshooting | Root cause, latency |
| Audit records nhạy cảm | Theo pháp lý/chính sách từng loại | Compliance/security, reviewer được chỉ định | Truy cứu, đối soát |
| Audit access logs | Theo policy riêng | Security/compliance | Ai đã xem/xuất audit records |

**Thời hạn chỉ là ví dụ**, không phải khuyến nghị phổ quát. Audit có thể yêu cầu retention lâu hơn hoặc xóa sớm hơn tùy mục đích/quy định. Ngược lại, logs chứa PII không nên được giữ vô thời hạn chỉ vì tiện debug.

### Vòng đời dữ liệu

Dữ liệu cần được quản lý khi:

- Ghi nhận.
- Chuẩn hóa/sanitization.
- Truyền giữa agents/collectors.
- Lưu trữ, indexing và truy vấn.
- Export cho đối tác, công cụ hỗ trợ, incident report.
- Sao lưu, archival và xóa theo retention.
- Thực thi quyền truy cập/correction/erasure theo quy định hiện hành.

**Observability và audit không được tạo ra một bản sao dữ liệu nhạy cảm nằm ngoài hệ thống quản trị quyền riêng tư.**

## 26. OpenTelemetry giúp chuẩn hóa đường quan sát nhưng không định nghĩa nghiệp vụ

OpenTelemetry là một hệ sinh thái API/SDK/instrumentation/collector và quy ước để thu **traces, metrics, logs**. Một kiến trúc khái niệm:

```mermaid
flowchart LR
  A["Gateway/Orders/Payments<br/>instrumented services"] --> B["OTel SDK/exporters"]
  B --> C["Collector<br/>batch/redact/filter/route"]
  C --> D["Trace backend"]
  C --> E["Metric backend"]
  C --> F["Log backend"]
  G["Domain transaction"] --> H["Durable audit outbox/store"]
  H --> I["Audit query/control plane"]
```

Các collector có thể nhận, biến đổi, lọc và gửi dữ liệu. Chúng **không tự giải quyết**:

- Định nghĩa `ORDER_CREATED`/`PAYMENT_CAPTURED`.
- Phân quyền tenant cho audit events.
- Tính đầy đủ của audit khi service crash.
- Idempotency của business effect.
- Retention theo nghĩa vụ pháp lý.
- Quyết định SLI “good event” của sản phẩm.
- Kiểm tra PII trong mọi attribute.

**Instrument SDK không phải thiết kế audit schema.** Có thể tái sử dụng context/format, nhưng mức bền và quyền truy cập cần được xác định độc lập.

## 27. Các bước đo latency: chọn ranh giới đo đúng

Một HTTP request có thể có:

```text
Client sends request
  -> network + TLS
  -> gateway queue
  -> gateway auth/routing
  -> service handler
  -> DB/PSP dependencies
  -> serialization
  -> gateway response
  -> network to client
Client receives response
```

Nếu metric `http_server_duration` chỉ đo từ vào handler đến response, nó có thể không bao gồm gateway queue/network. Khi client nói “mất 5 giây”, server metric có thể nói “50 ms”.

Để giải thích cần:

- **Client-observed latency** (gồm mạng, retries, parsing nếu đo).
- **Gateway end-to-end** latency theo boundary cụ thể.
- **Service server span**.
- **Dependency spans**/metrics.
- **Queue wait time** và time in worker.
- **Async job completion time** độc lập với thời gian nhận 202.

**Không cộng các duration chồng nhau** và không đánh đồng time-to-first-byte với thời gian hoàn tất job.

## 28. Span attributes, events và lỗi

Một span ví dụ:

```json
{
  "trace_id":"4f3c10ea27b14288bba9610fea0930df",
  "span_id":"2cf6a5d3a947b812",
  "name":"POST /v1/orders",
  "kind":"SERVER",
  "start_time":"2026-11-27T10:15:03.000Z",
  "end_time":"2026-11-27T10:15:03.940Z",
  "attributes":{
    "http.request.method":"POST",
    "http.route":"/v1/orders",
    "http.response.status_code":202,
    "service.name":"orders-api",
    "api.version":"v1"
  },
  "events":[
    {"name":"idempotency_claim_acquired"},
    {"name":"payment_dependency_timeout"}
  ]
}
```

Đây là **hình minh họa ý niệm**, không phải OTLP wire format chuẩn. Một span có thể chứa events, status và links theo tracing system; bảo vệ attributes khỏi dữ liệu nhạy cảm và high-cardinality.

### Lỗi nên thể hiện thế nào?

- HTTP server span có thể được đánh dấu error khi request thất bại theo semantic convention đang dùng.
- Một client `4xx` không tự là lỗi server; instrumentation cần quy tắc.
- Một dependency span timeout có thể lỗi trong khi root HTTP response vẫn `202 Accepted`.
- Một batch trả `200` có thể chứa per-item errors cần metric/business outcome riêng.
- Khi trace bị sampling, **metrics/logs quan trọng vẫn phải hỗ trợ vận hành**.

**Không suy “span status OK = nghiệp vụ đã commit”** khi API nhận job bất đồng bộ hoặc mới chấp nhận một lệnh.

## 29. Async jobs: một HTTP trace không bao trùm toàn bộ vòng đời

`POST /v1/export-jobs` có thể trả `202` trong 20 ms, còn job chạy nhiều phút.

```mermaid
sequenceDiagram
  participant C as Client
  participant A as API
  participant Q as Queue
  participant W as Worker
  participant S as Storage
  C->>A: POST export job
  A->>S: Commit job + outbox
  A-->>C: 202 + jobId
  A->>Q: Publish job event
  Q->>W: Deliver work
  W->>S: Update job progress/result
  C->>A: GET job status
  A-->>C: completed / result link
```

Những quan sát cần tách:

| Nguồn | Cần đo |
|---|---|
| HTTP metric | Request nhận job, status 202, thời gian admission |
| Queue metric | Backlog, oldest message age, retries/DLQ |
| Worker metric | Jobs running, completed, failed, processing duration |
| Trace | Admission trace, worker trace liên kết bằng context/links |
| Log | Job started, step failed, artifact upload errors |
| Audit | Ai tạo/hủy/download job, ai thực hiện tác vụ nhạy cảm |
| Domain status | `jobId`, progress, final outcome, retention |

**Không giữ một trace mở nhiều giờ chỉ để diễn tả job đã kéo dài**; có thể dùng separate traces/spans và span links/correlation ID. Trace structure cụ thể phụ thuộc sampling và instrumentation.

## 30. Queue, outbox và correlation qua ranh giới bất đồng bộ

Một queue message nên mang **business identifiers** và, khi an toàn, propagation context:

```json
{
  "messageId":"msg_71",
  "eventId":"evt_71",
  "operationId":"create-order-op-81",
  "resourceId":"ord_2048",
  "eventType":"order.created",
  "occurredAt":"2026-11-27T10:15:03.920Z",
  "traceContext":{
    "traceparent":"00-4f3c10ea27b14288bba9610fea0930df-2cf6a5d3a947b812-01"
  }
}
```

Bản ghi chỉ minh họa; không nên đưa sensitive tokens/PII vào queue chỉ vì trace.

### Một event, nhiều deliveries

```text
Logical event: evt_71
  delivery attempt 1: del_A, trace_T1 -> timeout
  delivery attempt 2: del_B, trace_T2 -> 200 ACK
  delivery attempt 3: (không cần nếu đã ACK)
```

- **Delivery metric** có thể đếm 2 attempts.
- **Event business count** đếm một event occurrence.
- **Audit** của consumer nên phản ánh một business effect nếu đã dedupe.
- **Logs/traces** có thể có hai lần gửi với contexts khác.
- Dùng event ID để inbox dedupe; delivery ID để debug từng lần.

Nếu webhook consumer trả ACK trước khi commit inbox rồi crash, có thể mất effect; nếu commit rồi ACK mất, provider retry sẽ giao lại. **At-least-once delivery cần consumer idempotency**.

## 31. Retry, idempotency và metric nào phải đếm?

Giả sử:

```text
Attempt 1: req_A -> timeout, order đã commit
Attempt 2: req_B -> replay stored result 201
Attempt 3: req_C -> không cần
```

Các bộ đếm hữu ích:

| Counter | Giá trị đúng trong ví dụ | Lưu ý |
|---|---:|---|
| HTTP attempts | 2 | Bao gồm retry |
| Client retries | 1 | Cần biết retry owner |
| Idempotency replay | 1 | Server không tạo effect mới |
| Orders created | 1 | Lấy từ commit nghiệp vụ |
| Committed create audit | 1 | Không đếm replay như create mới |
| Timeout responses | Tùy điểm đo | Client timeout không nhất thiết server gửi 504 |
| Distinct traces | Có thể 1 hoặc 2 | Không dùng trace count làm requests metric |

Nếu implementation tăng `orders_created_total` **trong HTTP handler trước commit**, nó có thể đếm operation bị rollback. Với metric nghiệp vụ cần định nghĩa **điểm ghi sau commit** hoặc dùng ledger/outbox để phát counter đã dedupe phù hợp.

### Một cảnh báo với metrics và restart

Counters có thể được phát lại/đọc sai nếu service restart hoặc exporter retry. Muốn **đối soát tài chính chính xác**, không dựa chỉ trên metric counter; dùng domain ledger/audit/transaction records làm nguồn dữ liệu đáng tin.

## 32. HTTP status codes và business outcomes cần hai góc nhìn

Một response có thể có `HTTP 200` nhưng chứa:

```json
{
  "results":[
    {"requestId":"a","outcome":"SUCCEEDED","status":200},
    {"requestId":"b","outcome":"FAILED","status":409},
    {"requestId":"c","outcome":"UNKNOWN","status":202}
  ]
}
```

Đây là **hợp đồng JSON batch minh họa**, không phải HTTP status thực cho từng request con.

Metric `http.server.requests{status=200}` chỉ nói batch envelope xử lý thành công theo HTTP. Để biết chất lượng nghiệp vụ còn cần:

```text
batch_items_succeeded_total
batch_items_failed_total
batch_items_unknown_total
batch_partial_result_total
```

Audit `ORDER_CANCELLED` chỉ nên ghi cho item thật sự commit. Nếu một item `UNKNOWN` là refund gửi tới PSP, audit cần trạng thái đối soát chứ không ghi refund thất bại chắc chắn.

**Ranh giới đo cần được ghi trong metric definition**, để dashboard không đưa ra tỷ lệ thành công 100% khi client nhận nhiều lỗi trong body.

## 33. Rate limiting: 429 là một tín hiệu, không phải toàn bộ sức khỏe hệ thống

Một API nhận `429 Too Many Requests` có thể vì:

- Caller vượt quota công bố.
- Quota work units thay vì request count.
- Hết concurrency slot theo tenant.
- Hệ thống thực hiện load shedding để bảo vệ capacity.

Còn `503 Service Unavailable` có thể do dependency hoặc service quá tải tạm thời.

Quan sát nên có:

| Tín hiệu | Điều đo |
|---|---|
| `api_rate_limit_rejected_total` | Số request bị chặn theo policy |
| `api_work_budget_rejected_total` | Chi phí quá budget |
| `api_inflight_requests` | Concurrency thực |
| `api_queue_wait_seconds` | Độ trễ chờ |
| `dependency_error_total` | Downstream failures |
| `retry_attempts_total` | Tải retry khuếch đại |
| `client_visible_429_total` | Tác động tới caller |
| `client_visible_503_total` | Sự cố capacity |

Log/trace giúp tìm request cụ thể; metric cho biết tỷ lệ 429 theo **route/tier/version**. Audit chỉ cần được dùng nếu quota policy changes hoặc administrative actions có ý nghĩa kiểm toán.

**Không log raw token hay toàn bộ quota state của tenant khác trong lỗi công khai.**

## 34. Security observability và audit là các mục tiêu liên quan nhưng khác nhau

Khi phát hiện một user cố đọc đơn ngoài tenant, cần:

- **Authorization decision event**: hành động, resource scope, actor, DENY, policy/version.
- **Security metric**: tỷ lệ `authorization_denied_total` theo route và lý do low-cardinality.
- **Security log**: ngữ cảnh request, nguồn, anomaly signals sau redaction.
- **Trace**: nếu sampled, xem đường request tới policy engine.
- **Audit**: lưu denied action theo mức cần cho điều tra/chính sách.

Không nên trả về response cho caller chứa thông tin “đơn này thuộc tenant B” nếu policy yêu cầu che sự tồn tại. **Telemetry nội bộ cũng cần tách quyền truy cập**: audit record có thể chứa actor/resource pseudonym nhưng không được trở thành công cụ xem dữ liệu khách hàng ngoài quyền.

### Cẩn trọng với `403` và `404`

Một API có thể cố ý trả `404 RESOURCE_UNAVAILABLE` cho đối tượng tồn tại nhưng caller không có quyền. Security/audit nội bộ vẫn có thể ghi `DENIED` sau khi kiểm tra, nhưng **không phải mọi người đọc log đều được quyền thấy existence của resource ấy**.

## 35. Một runbook thực tế: người dùng báo “POST bị timeout”

Quy trình:

1. **Xác minh phạm vi:** request ID/operation ID, approximate time, API version, tenant scope, không yêu cầu gửi access token.
2. **Metric:** xem rate 5xx/504, p95/p99, upstream timeouts, retry attempts, dependency saturation.
3. **Log:** tìm request summary theo request ID trong khoảng thời gian/retention.
4. **Trace:** tìm trace ID nếu còn, xem gateway, auth, DB commit, downstream calls.
5. **Domain status:** xác minh order/payment operation thật sự có commit không.
6. **Audit:** đối chiếu action đã cam kết, actor, tenant, operation ID và outcome.
7. **Idempotency:** kiểm tra replay/mismatch/in-progress với công cụ được phân quyền.
8. **Đối soát external provider:** nếu payment outcome UNKNOWN, chờ reconciliation thay vì tạo capture mới.
9. **Hỗ trợ client:** hướng dẫn retry cùng key hoặc GET operation status theo API contract.
10. **Hậu kiểm:** sửa lỗi kỹ thuật và bổ sung metric/test/tài liệu ngăn tái diễn.

**Đừng kết luận “chưa tạo đơn” chỉ vì không tìm thấy trace sampled**. Và đừng truy cập audit data rộng hơn mức cần thiết cho incident.

### Luồng quyết định khi không có trace

```mermaid
flowchart TD
  A["Client reports timeout"] --> B["Search request summary logs"]
  B --> C{"Found matching trace ID?"}
  C -->|Có| D["Inspect spans/dependencies"]
  C -->|Không| E["Trace may be sampled/missing"]
  D --> F["Check canonical domain outcome"]
  E --> F
  F --> G{"Operation committed?"}
  G -->|Có| H["Return/replay existing result"]
  G -->|Không| I["Confirm known failure and recovery"]
  G -->|Chưa rõ| J["Reconcile external effect; avoid new intent"]
  H --> K["Compare audit and metrics"]
  I --> K
  J --> K
```

## 36. Một runbook khác: p99 latency tăng nhưng 5xx không tăng

Điều tra:

- Xem latency histogram theo endpoint, version và client tier (low cardinality).
- Kiểm tra DB pool, queue wait, CPU, memory, GC và network.
- Tìm sampled slow traces, so critical path giữa before/after deployment.
- Kiểm tra `GET` chậm do pagination `OFFSET` lớn hay filter/index thay đổi.
- Xem có retry trong SDK làm client-perceived latency tăng mà server latency giữ nguyên không.
- Kiểm tra cache hit rate/freshness và batch fan-out.
- So số HTTP requests với **item work units**.
- Kiểm tra các thay đổi feature flags/deployments tương ứng thời điểm.
- Đánh giá error budget/SLO và cân nhắc rollback khi dữ liệu vẫn tương thích.

Không dùng audit logs để đếm p99; audit phù hợp khi thay đổi cấu hình/query permissions hoặc operation đặc biệt cần truy cứu.

## 37. Định nghĩa sự kiện nhất quán trước khi vẽ dashboard

Nếu đội A dùng `requests_total` đếm mọi HTTP attempt, đội B dùng `operations_total` đếm business commits, dashboard gộp hai số và suy “success rate”, kết luận có thể sai.

Nên có **metric/log/audit dictionary**:

```text
Metric: api_http_requests_total
Unit: request attempts
Count moment: after response classification
Dimensions: service, http.route, method, status_class, api.version
Exclusions: health checks, if explicitly excluded in SLI

Metric: orders_created_total
Unit: business orders
Count moment: committed creation event (deduplicated)
Scope: tenant class (not raw tenant ID)
Source of truth: canonical domain/outbox
```

Audit dictionary:

```text
Audit event: ORDER_CREATED
Trigger: after successful transaction commit
Actor: authenticated user/service principal
Target: order reference + tenant scope
Outcome: COMMITTED
Correlation: operation ID, request ID, optional trace ID
Dedupe: unique auditEventId / business operation
Retention/access: per approved audit policy
```

**Tên metric không đủ**, phải định nghĩa đơn vị, ranh giới, loại trừ và cách tránh double-counting.

## 38. Log/metric/trace/audit phải cùng xử lý versioning

API v1/v2 có thể trả representation khác nhau nhưng dùng cùng domain operation. Instrumentation cần:

- Tag `api.version` với cardinality thấp.
- Không lưu full route path hay PII trong metric labels.
- Giữ correlation qua API adapters và domain.
- Định nghĩa business effect count **xuyên versions** theo unique operation.
- Audit actor/action/resource theo **ý nghĩa nghiệp vụ**, không phụ thuộc serializer v1/v2.
- Khi audit schema cần đổi, có version và cơ chế đọc lịch sử.
- Thay đổi error code/status phải được phản ánh trong dashboard và alert policy.
- Khi v2 tạo async job, phân biệt HTTP admission metrics với job completion metrics.

### Sự cố versioning ẩn

Nếu controller v2 trả `202 Accepted` cho job và metric chung vẫn gắn `outcome=success` khi chưa hoàn tất, dashboard sẽ báo “100% exports succeeded”. Cần metric riêng cho **jobs completed/failed**, và audit theo hành động tạo/hủy/export.

## 39. Kiểm thử instrumentation: không chỉ test response

Một ma trận:

| Tình huống | Log | Metric | Trace | Audit |
|---|---|---|---|---|
| GET hợp lệ thành công | Summary tối thiểu | Request success + latency | Request/dependency spans nếu sampled | Thường không cần business audit, tùy policy |
| POST tạo đơn commit | Correlation log | HTTP + orders_created | Spans tới DB/outbox | Một committed action |
| POST response mất rồi retry | Hai attempts | Retry/replay counts | Hai traces hoặc linked spans | Không thêm committed create |
| POST validation 422 | Input code không raw body | 4xx class/count | Error context nếu sampled | Thường không cần committed audit |
| Authz DENY tài nguyên nhạy cảm | Security log đã redact | Deny counter | Policy span nếu sampled | Denied action theo policy |
| PSP timeout, outcome unknown | Upstream timeout log | Dependency timeout counter | Slow/failed dependency span | PENDING_RECONCILIATION |
| Batch 200 nhưng 1 item fail | Summary + per-item sanitized error | Outer 200 + item fail count | Fan-out spans | Chỉ item commit có audit |
| Webhook retry 2 lần | 2 delivery logs | 2 attempts + 1 logical event | 2 attempts traces | 1 effect nếu consumer dedupe |
| Job 202 rồi hoàn tất | Admission/worker logs | HTTP 202 + completed job | Admission + worker traces | Tạo job và tác động nghiệp vụ theo policy |
| Collector/tracing backend outage | Instrumentation error counters | Telemetry dropped rate | Có thể thiếu spans | Audit vẫn phải bảo đảm theo chính sách |
| Audit outbox relay retry | Relay attempts logs | Delivery retry count | Relay trace | Không tạo event có nghĩa trùng |
| Audit storage lỗi | Error/alert theo mức nhạy cảm | Audit backlog/failed counters | Ingestion trace nếu có | Policy rõ fail-closed/queue/recovery |

### Test thiếu telemetry

Chủ động làm collector/network mất kết nối để biết:

- Request còn phục vụ được không?
- Logs/traces/metrics bị mất trong phạm vi nào và có metric dropped không?
- Audit bắt buộc vẫn durable không?
- Audit buffer/outbox có tràn không, giới hạn backlog và cách khôi phục?
- Có phản hồi sai “business committed” khi audit required record không được ghi không?

Không được tự suy **“mọi telemetry fail thì fail-closed”**. Với log/tracing có thể degraded để giữ availability; với audit hành động nhạy cảm, mức fail-closed/queue được quyết định theo mục tiêu an toàn và hợp đồng.

## 40. Kiểm soát missing data: không có record không chứng minh không có hành động

Có thể không tìm thấy log/trace vì:

- Sampling hoặc log level.
- Collector mất kết nối, queue quá tải.
- Clock skew làm lọc sai khoảng thời gian.
- Retention đã hết.
- Service crash trước flush.
- Request đi qua instance chưa instrument.
- Correlation ID bị mất khi qua queue/webhook.
- Access permission không cho xem dữ liệu cần thiết.
- Dữ liệu được lưu ở environment hoặc region khác.

Với audit **được thiết kế để đầy đủ**, sự vắng mặt một record phải được điều tra bằng **reconciliation, monitoring của audit pipeline và nguồn sự thật domain**, không tự kết luận hành động không xảy ra.

### Completeness metric

Có thể đối chiếu:

```text
Committed orders in canonical ledger during window: 10,000
Distinct ORDER_CREATED committed audit events:       9,999
Gap: 1 operation needs investigation
```

Phép so sánh phải cùng window/tenant/event semantics, xử lý delivery lag, dedupe và late events trước khi kết luận thiếu. **Metric là tín hiệu cảnh báo; nguồn đối soát chi tiết vẫn là transaction/audit records**.

## 41. Performance và chi phí quan sát

Instrumentation cũng tiêu tốn tài nguyên:

- Log serialization và format.
- Exporter batch buffers/memory/network.
- Trace span allocation/sampling.
- Metric label cardinality và histogram buckets.
- Audit writes và outbox relay.
- Truy vấn tìm kiếm log/trace, retention dài.
- Alert fatigue khi quá nhiều cảnh báo vô nghĩa.

### Nguyên tắc điều tiết

1. Không bật DEBUG full payload ở production vô thời hạn.
2. Ưu tiên structured fields cần thiết và hạn chế high-cardinality.
3. Dùng sampling có mục đích cho trace, **không sampling audit bắt buộc**.
4. Dùng bounded queues, backpressure và dropped telemetry counters.
5. Tách audit durability khỏi trace collector best-effort.
6. Tính chi phí tracing/metrics vào capacity plans và load tests.
7. Đo overhead trước/sau instrumentation, đặc biệt ở hot paths.
8. Tối ưu dashboard query và storage retention.

**Một hệ thống quan sát giúp vận hành nhưng tự gây quá tải hoặc lộ dữ liệu là thiết kế chưa đạt.**

## 42. Privacy by design khi ghi nhật ký truy cập

Ví dụ sai:

```json
{
  "event":"request",
  "authorization":"Bearer eyJ...",
  "body":{"email":"customer@example.test","cardNumber":"..."},
  "fullUrl":"/v1/orders?access_token=secret"
}
```

Ví dụ tốt hơn:

```json
{
  "event":"request_completed",
  "service":"orders-api",
  "route":"/v1/orders",
  "method":"POST",
  "status_code":201,
  "duration_ms":128,
  "trace_id":"4f3c10ea27b14288bba9610fea0930df",
  "request_id":"req_7e82",
  "client_tier":"partner",
  "error_code":null
}
```

Đừng ghi access token, payment number, shipping address hoặc email chỉ để debug. Nếu điều tra cần định danh một bản ghi, dùng **reference có kiểm soát**, tra cứu trên hệ thống phân quyền phù hợp và audit việc truy cập.

**Không có một quy tắc “log mọi request là hợp pháp” cho mọi môi trường.** Hãy xác định mục đích, data minimization, retention và quyền truy cập.

## 43. Các anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách sửa |
|---|---|---|
| Coi log = audit | Thiếu completeness/integrity/actor | Durable audit trail riêng |
| Dùng metric để điều tra một request ID | Không có chi tiết per-request | Logs/traces theo correlation |
| Dùng trace làm nguồn xác nhận thanh toán | Sampling, mất spans | Domain ledger + audit |
| Đếm HTTP 201 là số đơn mới | Replay idempotency làm đếm trùng | Committed business operation metric |
| Dùng raw URL làm metric label | Cardinality và lộ ID | Route template |
| Đưa Idempotency-Key vào label | Cardinality/PII | Low-cardinality reason/action |
| Ghi toàn bộ body/headers | Secrets, chi phí, vi phạm privacy | Allowlist/redaction |
| Dùng traceparent làm user identity | Spoofing/correlation poisoning | Auth actor độc lập |
| Không truyền context qua queue | Trace đứt | Propagate/link an toàn |
| Root HTTP 202 gắn job completed | Sai SLA tác vụ dài | Job completion metrics riêng |
| Audit “committed” trước DB commit | Ghi sai sự thật | Transactional outbox |
| Ghi audit qua HTTP call sau commit | Crash gây thiếu record | Cùng transaction/outbox |
| Hash chain không có anchor | Có thể viết lại cả chain | Trusted anchor/key governance |
| Sampler bỏ trace rồi kết luận không có request | Kết luận sai | Đối chiếu logs/metrics/domain |
| Chỉ đo avg latency | Che p99 chậm | Histograms và percentiles |
| Trung bình cộng p95 từng instance | Sai phân phối toàn hệ thống | Merge histograms đúng |
| Thay tên error code mà không cập nhật alert | Dashboard mất tín hiệu | Stable code dictionary/versioning |
| Không tách quyền xem audit với logs | Rò sensitive action/history | RBAC/ABAC, access audit |
| Audit không retention policy | Giữ dư hoặc xóa thiếu | Governance theo nghĩa vụ |
| Khi collector down, bỏ luôn audit | Mất bằng chứng | Durable audit pipeline độc lập |
| Mọi `404` ghi ERROR và alert | Noise/alert fatigue | Severity policy + error budgets |

## 44. Bài tập tình huống

Cho tình huống Orders API với `POST /v1/orders`, Orders service, Payment service, DB và webhook worker. Hệ thống có HTTP request logs, metric store, traces được sampling, và audit outbox giao về kho audit.

**Câu 1.** Người vận hành muốn xem p95 latency và tỷ lệ `5xx` tăng từ mấy giờ. Nên bắt đầu bằng nguồn nào?

**Câu 2.** Một đối tác đưa `trace_id` và muốn biết request đi qua những service nào. Nguồn nào trả lời tốt nhất?

**Câu 3.** Đơn `ord_2048` bị hủy trái phép. Để biết ai, lúc nào, dựa trên quyền nào và có commit không, cần gì?

**Câu 4.** Log có dòng `"order cancelled"`, có thể coi là bằng chứng duy nhất rằng transaction commit không?

**Câu 5.** Metrics đếm 10.000 responses 201, trong đó 500 là idempotency replay. Có thể suy 10.000 đơn đã được tạo không?

**Câu 6.** Client timeout một POST; không tìm thấy trace do head sampling chỉ giữ 1%. Có thể nói request chưa tới API không?

**Câu 7.** Một metric gắn label `order_id` cho mỗi HTTP request. Rủi ro gì?

**Câu 8.** Hai instance có p95 là 100 ms và 400 ms. Có được lấy trung bình 250 ms làm p95 của toàn API không?

**Câu 9.** Trace cho thấy Orders API mất 900 ms, Payment span mất 820 ms. Có thể nói payment là điểm nghi ngờ chậm không?

**Câu 10.** Khi POST timeout sau DB commit, client retry cùng key. Metric HTTP attempts và audit ORDER_CREATED nên đếm thế nào?

**Câu 11.** `traceparent` do client gửi có thể được dùng làm bằng chứng caller thuộc tenant A không?

**Câu 12.** Webhook `evt_71` retry hai lần do ACK mất. Nên đếm bao nhiêu business events và bao nhiêu delivery attempts?

**Câu 13.** Service ghi audit event bằng HTTP call **sau** khi commit order. App crash giữa hai lệnh. Rủi ro nào xuất hiện?

**Câu 14.** Một audit store chỉ dùng hash chain nhưng không anchor ngoài và admin có thể sửa mọi record. Đã chống sửa được chưa?

**Câu 15.** Audit ghi `ORDER_CANCELLED` trước khi transaction bắt đầu, nhưng transaction rollback. Lỗi gì?

**Câu 16.** `POST /export-jobs` trả 202 trong 20 ms, job chạy 15 phút. HTTP latency metric có thể đại diện thời gian hoàn tất export không?

**Câu 17.** API trả HTTP 200 cho batch có 2 item lỗi. Metric `http_2xx_total` có đo đầy đủ business success không?

**Câu 18.** Log hệ thống chứa Authorization bearer token để tiện debug. Có nên tiếp tục không?

**Câu 19.** Collector bị mất kết nối; traces không còn. Audit bắt buộc có được bỏ mất theo không?

**Câu 20.** Audit và domain ledger lệch một ORDER_CREATED record. Nên bỏ qua vì metric 2xx vẫn đẹp không?

**Câu 21.** Có thể dùng audit log làm nguồn duy nhất tính p99 latency không?

**Câu 22.** API dùng `/v1` và `/v2`, một logical payment operation được retry qua hai version. Nên chống double business effect ở đâu?

**Câu 23.** `404` vì caller không được biết resource tồn tại. Telemetry có thể ghi `DENIED` không, cần lưu ý gì?

**Câu 24.** Một log message có `status=SUCCESS` vì handler đã gửi request tới PSP, nhưng kết quả PSP còn UNKNOWN. Có phải business success không?

**Câu 25.** Hệ thống không log mỗi GET để giảm chi phí. Nên làm sao vẫn có tín hiệu SLO và điều tra khi cần?

**Câu 26.** Metric requests_total giảm sau khi gộp 40 GET thành 1 batch, DB CPU lại tăng. Có thể kết luận đã cải thiện hiệu năng không?

### Đáp án và giải thích

1. **Metrics**, cụ thể request rate/error rate và histogram latency theo route/version.
2. **Distributed trace** cùng logs có correlation ID; trace có thể bị sampling nên cần phương án dự phòng.
3. **Audit records** có actor/action/target/outcome/auth policy, đối chiếu domain state.
4. **Không.** Log có thể được ghi trước commit, thất lạc, sampling hoặc không có integrity; cần audit/domain commit.
5. **Không.** Có replay cùng result; nên dùng business committed order count/deduped audit.
6. **Không.** Sampled-out trace không chứng minh request không xảy ra; đối chiếu logs, metrics, domain/audit.
7. **High cardinality, tốn tài nguyên và rò ID**; dùng route template và correlation qua logs/traces.
8. **Không.** Percentile không tổng hợp bằng trung bình percentiles; cần merge phân phối/histograms đúng.
9. **Có, là tín hiệu mạnh**, nhưng kiểm tra critical path, overlap, queue và downstream behavior trước khi khẳng định root cause.
10. HTTP attempts tăng theo số lần gửi; **committed audit ORDER_CREATED** chỉ phản ánh một lần tạo đơn.
11. **Không.** Header trace không phải chứng thực danh tính/quyền, cần auth token/policy verified.
12. **Một logical event, hai delivery attempts**; consumer phải dedupe business effect.
13. **Thiếu audit sau commit** khi crash; cần ghi audit/outbox trong transaction hoặc cơ chế bền tương đương.
14. **Chưa.** Admin có thể viết lại chain và tính lại hashes; cần trusted anchor/quản trị khóa/độc lập kiểm chứng.
15. **Audit sai outcome**; phân biệt attempted và committed, tạo event committed sau transaction thành công.
16. **Không.** Admission latency khác job completion latency; cần worker/job metrics riêng.
17. **Không.** Outer HTTP 200 có thể chứa per-item outcomes; cần item success/fail/unknown metrics.
18. **Không.** Gỡ/redact secrets, rotate credential nếu bị lộ và kiểm soát retention/access.
19. **Không nên.** Audit cần durability độc lập theo chính sách; tracing có thể degraded nhưng audit bắt buộc cần bảo vệ.
20. **Không.** Điều tra reconciliation gap, late events/dedupe/retention, sửa pipeline và bảo vệ completeness.
21. **Không phù hợp.** Histogram/trace/log latency có boundary rõ mới phục vụ p99; audit cho trách nhiệm nghiệp vụ.
22. **Domain/business operation identity** và unique effect xuyên version, không chỉ request idempotency từng endpoint.
23. **Có thể theo security/audit policy**, nhưng quyền xem telemetry phải tránh rò sự tồn tại của resource.
24. **Không.** Đã gửi request không bằng PSP commit; outcome có thể UNKNOWN, cần reconciliation.
25. **Metrics luôn được thu theo policy**, sample trace hợp lý, giữ error logs và dynamic logging có kiểm soát.
26. **Không.** HTTP count chỉ là một chiều; phải đo items/s, DB work, p95/p99 và saturation.

## 45. Checklist thiết kế hệ thống observability và audit cho API

- [ ] Phân biệt rõ **logs, metrics, traces và audit records** về mục đích, độ tin cậy và retention.
- [ ] Mỗi loại có schema/field dictionary và người sở hữu.
- [ ] Structured logs có event name, service, route, status, duration, correlation ID và error code.
- [ ] Không ghi secrets/PII/raw bodies ngoài mục đích cho phép; có redaction allowlist.
- [ ] Không dùng raw IDs, token hoặc trace IDs làm metric labels.
- [ ] Counter/gauge/histogram được dùng đúng; không tổng hợp p95 sai cách.
- [ ] SLI/SLO nêu rõ numerator/denominator, boundary, scope và thời gian.
- [ ] Traces propagate an toàn qua gateway, service và ranh giới queue.
- [ ] Sampling policy được công bố nội bộ; không dùng thiếu trace làm chứng minh request không tồn tại.
- [ ] `request_id`, `trace_id`, `span_id`, `operation_id`, `event_id` và `audit_event_id` không bị lẫn nghĩa.
- [ ] HTTP attempt metrics được phân biệt với committed business effect metrics.
- [ ] Batch per-item failures và async job outcomes có metrics riêng.
- [ ] Audit xác định actor/action/target/tenant/outcome/occurredAt/recordedAt và correlation.
- [ ] Audit events đã commit không được ghi trước commit; dùng transactional outbox khi phù hợp.
- [ ] Audit đảm bảo durability/completeness theo chính sách và có reconciliation với nguồn nghiệp vụ.
- [ ] Audit access bị giới hạn, được giám sát; không coi immutable là được giữ vô hạn.
- [ ] Có cơ chế phát hiện chỉnh sửa/thiếu record; hash chain có anchor tin cậy nếu cần.
- [ ] Access denied events/security logs theo chính sách không tiết lộ resource ngoài quyền.
- [ ] Truy vết retry/idempotency/webhook dựa vào logical operation và delivery IDs riêng.
- [ ] Có kiểm thử collector outage, missing telemetry, clock skew, queue lag và audit relay retry.
- [ ] Có dashboards cho latency/error/traffic/saturation cùng workflow đối soát nghiệp vụ.
- [ ] Có incident runbooks cho timeout, p99 tăng, 429/503, double effects và nghi vấn truy cập sai quyền.
- [ ] Retention, data minimization, backup, deletion và access control có tài liệu/kiểm tra thực tế.
- [ ] Kiểm tra overhead và chi phí instrumentation để không gây quá tải hệ thống.

**Kết luận:** **Log, metric, trace và dữ liệu kiểm toán không phải bốn tên gọi của cùng một nhật ký**. Log giúp xem sự kiện kỹ thuật cụ thể; metric giúp thấy xu hướng, SLI/SLO và độ bão hòa; trace liên kết đường xử lý giữa các thành phần; audit cung cấp bản ghi có trách nhiệm về **ai đã làm gì, với quyền nào và kết quả nghiệp vụ nào đã xảy ra**. Trong tích hợp API, phải gắn các nguồn qua **định danh phù hợp**, nhưng không trộn HTTP attempts với business effects, không biến sampled traces thành bằng chứng đầy đủ, và không coi debug logs là audit bất biến. Khi kết hợp instrument đúng, bảo vệ dữ liệu, giới hạn chi phí, audit bền và đối soát, hệ thống vừa có thể được vận hành hiệu quả vừa có cơ sở kiểm tra tính đúng và bảo mật của hợp đồng API.
