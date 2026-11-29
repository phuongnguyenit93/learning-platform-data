# traceparent và truyền ngữ cảnh quan sát qua các dịch vụ

Một request của người dùng có thể đi qua trình duyệt, CDN, API gateway, dịch vụ Java và database trước khi nhận HTTP response. Với hệ thống có nhiều dịch vụ, một dòng log `GET /v1/orders/42 500 2300ms` không cho biết **2,3 giây đã trôi qua ở đâu** hay lỗi phát sinh từ gateway, order service hay một HTTP call khác. Distributed tracing liên kết những hoạt động này bằng một **trace context** được truyền dọc các chặng.

W3C Trace Context định nghĩa HTTP fields `traceparent` và `tracestate`, giúp một thành phần **inject** ngữ cảnh khi gửi request và thành phần tiếp theo **extract** ngữ cảnh khi nhận. Quan trọng: **truyền cùng trace ID không có nghĩa copy cùng span ID**, không có nghĩa mọi span đã được thu thập, và càng không chứng minh request đã được xác thực.

Bài thuộc chương **Quan sát và chẩn đoán**, module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Module giúp hiểu hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; thực hành đọc thông điệp, phân tích cache, redirect, content negotiation và lỗi truyền tải để giao tiếp client–server đúng ngữ nghĩa. Bài này đi sâu vào **`traceparent`, việc truyền ngữ cảnh quan sát qua các dịch vụ, ranh giới tin cậy và cách kiểm thử quan hệ giữa các spans**, chứ không chỉ tạo một chuỗi ID rồi in nó vào log.

Sau bài học, bạn có thể:

- Giải thích trace ID, span ID, parent span ID, trace flags và khác biệt với request ID/correlation ID.
- Đọc đúng cú pháp `traceparent` phiên bản `00`, nhận diện giá trị hợp lệ và không hợp lệ.
- Mô tả quy trình **extract → tạo server span → tạo client span → inject** qua HTTP.
- Phân biệt `tracestate` với W3C Baggage, tránh truyền bí mật và thông tin phân quyền trong telemetry headers.
- Truyền context qua Java `HttpClient`, Spring MVC và các boundaries async bằng OpenTelemetry API/instrumentation.
- Hiểu tác động của HTTP/1.1, HTTP/2, HTTP/3, redirect, retry, caching, timeout và lỗi truyền tải đến khả năng quan sát.
- Dùng span parent–child hoặc span links đúng khi chuyển qua queue, fan-out/fan-in và delayed workers.
- Kiểm thử propagation end-to-end, điều tra trace bị chia, sampling/drop spans, và giữ giới hạn quyền riêng tư/cardinality.

## 1. Ngữ cảnh quan sát giải quyết vấn đề gì?

Giả sử hệ thống xử lý:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant O as Order Service
    participant P as Payment Service
    participant D as Database
    C->>G: POST /v1/orders
    G->>O: POST /internal/orders
    O->>P: POST /authorize
    P->>D: Query payment record
    D-->>P: Result
    P-->>O: 200 OK
    O-->>G: 201 Created
    G-->>C: 201 Created
```

Từng chặng có thể ghi log độc lập. Cùng một request logic tạo **nhiều HTTP messages**, thậm chí gateway còn retry upstream. Nếu chỉ grep `201` hoặc timestamp, rất khó xác định dòng nào thuộc một hành trình cụ thể khi hàng nghìn request đồng thời.

Trace context giúp biểu diễn:

1. **Trace ID:** định danh một tập các spans có quan hệ.
2. **Span ID:** định danh một operation cụ thể.
3. **Parent context:** mô tả quan hệ nhân quả và nơi một span mới bắt nguồn.
4. **Trace flags:** truyền tín hiệu như sampled bit giữa các thành phần.
5. **`tracestate`:** thông tin tracing riêng của vendor theo chuẩn W3C.

### 1.1. Một trace không phải một HTTP request

Ví dụ:

```text
Trace: checkout HTTP interaction
  gateway HTTP SERVER span
    order HTTP CLIENT span
      order HTTP SERVER span
        payment HTTP CLIENT span
          payment HTTP SERVER span
            database CLIENT span
```

Một **logical trace** có thể chứa nhiều HTTP requests và nhiều operations phi HTTP. Một HTTP request đơn cũng có thể được xử lý không có trace đầy đủ nếu instrumentation hoặc sampling không hoạt động.

### 1.2. Cùng trace ID nhưng spans khác nhau

Giả sử `trace_id=T`; gateway span và payment span đều thuộc trace T nhưng **không được có cùng span ID**. Hai operations khác nhau cần hai span IDs khác nhau. Trace tree còn cần thông tin parent và links; chỉ gom theo trace ID không đủ để biết service nào gọi service nào.

### 1.3. Logs, metrics và traces bổ sung cho nhau

| Dữ liệu | Trả lời tốt nhất | Không tự chứng minh |
|---|---|---|
| **Access logs** | Request nào, method/route, status, bytes, duration tại một observer? | Quan hệ parent–child chính xác giữa các services nếu không có IDs. |
| **Metrics** | Request rate, error rate, latency percentiles, byte throughput? | Diễn biến đầy đủ của một request cá biệt. |
| **Traces** | Operations nào liên quan, đi qua hops nào, spans nào chậm/lỗi? | Toàn bộ requests đều được ghi nếu có sampling/drop. |
| **Business events** | Order/file/payment đã được tạo, xác minh hoặc commit chưa? | HTTP response đã truyền đủ body tới client. |

Không đưa raw request/response body vào trace chỉ vì muốn “ghi nhận đầy đủ”. Route template, status, thời gian, error code và các IDs đã kiểm soát thường hữu ích hơn, ít rủi ro hơn.

## 2. Phân biệt trace ID, span ID, request ID và correlation ID

Những tên này có thể cùng xuất hiện trong một structured log nhưng không đồng nghĩa.

| Định danh | Cấp độ | Ai quyết định? | Mục đích |
|---|---|---|---|
| **Trace ID** | Distributed trace | Tracing system/SDK hoặc context hợp lệ từ caller theo policy. | Nhóm spans của cùng trace. |
| **Span ID** | Một operation | Tracing SDK. | Định danh span riêng. |
| **Parent span ID** | Quan hệ span | Caller context hoặc span parent. | Nối quan hệ parent–child. |
| **Request ID** | Một HTTP request hoặc gateway interaction | Gateway/server theo contract. | Tra cứu access logs, support ticket. |
| **Correlation ID** | Workflow hay logical operation | Ứng dụng theo business contract. | Nối nhiều requests, retries, messages/jobs. |
| **Idempotency key** | Operation side-effect cần deduplicate | Client/server theo API contract. | Ngăn xử lý trùng theo chính sách. |
| **Business ID** | Order/file/payment/resource | Domain/database. | Định danh resource nghiệp vụ. |

### 2.1. Ví dụ ba IDs cùng trong một request

```json
{
  "request_id": "gw-2026-91",
  "correlation_id": "checkout-472",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "method": "POST",
  "route": "/v1/orders",
  "status": 201
}
```

Đây là **schema log ứng dụng minh họa**. Request ID và correlation ID không bắt buộc có format W3C, còn trace ID/span ID phải tuân định dạng khi được mang trong `traceparent` version `00`.

### 2.2. Vì sao không dùng request ID làm trace ID?

`X-Request-ID` là **convention**, không phải một HTTP standard chung. Request ID do gateway tạo có thể là UUID có dấu gạch, chuỗi ký tự bất kỳ hoặc định dạng riêng. `trace-id` của W3C yêu cầu **32 ký tự hex** trong version `00`. Gán một request ID vào trace ID mà không kiểm tra format/entropy/collision sẽ tạo context không hợp lệ hoặc làm trộn các traces.

Một gateway cũng có thể có **một request ID** cho inbound client request nhưng **hai HTTP client spans** khi retry tới hai upstreams. Vì vậy request ID không thể thay thế span ID.

### 2.3. Correlation ID tồn tại lâu hơn trace ID khi cần

Một workflow `checkout-472` có thể bắt đầu bằng HTTP `POST`, rồi xử lý email trong queue sau mười phút. Có thể giữ correlation ID qua cả hai giai đoạn, trong khi tạo trace mới cho job bất đồng bộ và link về producer context. Không kéo dài một HTTP server span suốt nhiều phút chỉ để “giữ nguyên trace”.

### 2.4. Trace context không liên quan đến authorization

Một attacker biết trace ID hoặc gửi request ID giống support ticket vẫn **không có quyền** xem order/file. Trace IDs là identifiers của telemetry, không phải session tokens, signatures hoặc bằng chứng authenticated tenant. Việc quyết định quyền phải dựa vào authentication, object-level authorization và business policy độc lập.

## 3. Đọc cú pháp `traceparent` phiên bản `00`

Theo W3C Trace Context, giá trị header `traceparent` version `00` có dạng:

```text
traceparent: 00-<trace-id>-<parent-id>-<trace-flags>
```

Ví dụ:

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

```

| Thành phần | Dài bao nhiêu? | Ví dụ | Quy tắc chính ở version `00` |
|---|---:|---|---|
| `version` | 2 hex | `00` | Version `00`; giá trị `ff` được dành riêng là không hợp lệ. |
| `trace-id` | 32 hex = 16 byte | `4bf92f3577b34da6a3ce929d0e0e4736` | Hex lowercase, **không được all-zero**. |
| `parent-id` | 16 hex = 8 byte | `00f067aa0ba902b7` | Hex lowercase, **không được all-zero**. |
| `trace-flags` | 2 hex = 1 byte | `01` | Tập bit flags, sampled bit là bit thấp nhất. |

Tổng độ dài giá trị version `00` chuẩn là:

\[
2 + 1 + 32 + 1 + 16 + 1 + 2 = 55\ \text{ký tự}.
\]

Con số 55 không tính tên field `traceparent:` hay CRLF của HTTP/1.1.

### 3.1. Vì sao field mang tên `parent-id`?

Đây là **span ID của context bên phía caller** mà caller muốn remote side lấy làm parent. Khi receiver mở **server span mới**, server span phải có **span ID mới** và parent trỏ về context từ header, chứ không copy incoming parent ID thành ID của nó.

### 3.2. Hex lowercase trong header, không phải mọi cách hiển thị đều dùng header

`traceparent` version `00` quy định định dạng hex lowercase ở phần tương ứng. SDK hoặc log UI có thể biểu diễn IDs ở dạng khác cho tìm kiếm; khi truyền **trên HTTP field**, dùng propagator đúng chuẩn, không tự tạo header từ một chuỗi UUID có dấu gạch.

### 3.3. Dấu gạch nối là một phần cú pháp

Giá trị:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

chứa đúng ba dấu `-` ngăn cách bốn thành phần. Ví dụ `00:trace:parent:01` hoặc thiếu trường parent không đúng cú pháp version `00`.

### 3.4. Trace ID không được all-zero

```text
00-00000000000000000000000000000000-00f067aa0ba902b7-01
```

không hợp lệ vì trace ID toàn 0. Cũng không hợp lệ nếu parent ID là `0000000000000000`. Các SDK thường dùng invalid SpanContext chứa IDs all-zero như một **sentinel nội bộ**; nó không trở thành context hợp lệ để inject ra HTTP.

### 3.5. `trace-flags=01` nghĩa là gì?

Trong version `00`, sampled flag được biểu diễn bằng **bit thấp nhất**:

```text
trace-flags: 00 → sampled bit không được bật
trace-flags: 01 → sampled bit được bật
trace-flags: 03 → sampled bit vẫn được bật (các bit khác cần xử lý theo spec)
```

Phải **kiểm tra bit**, không diễn giải “chỉ `01` là sampled” rồi coi mọi giá trị khác là false. Nên dùng SDK để đọc flags và không tự gán ý nghĩa cho bit chưa được định nghĩa.

**Sampled không đồng nghĩa HTTP thành công.** Một trace sampled có thể chứa `500`, và một trace unsampled vẫn có thể thuộc HTTP `200` hoàn chỉnh. Sampled bit cũng **không bảo đảm** telemetry collector/backend đã lưu đầy đủ spans.

### 3.6. Xử lý version không hỗ trợ

Không được suy rằng mọi version trong tương lai sẽ có chính xác cùng cú pháp và ý nghĩa như `00`. W3C có quy tắc tương thích và xử lý version; đặc biệt `ff` không hợp lệ. **Dùng propagator có bảo trì**, đừng hard-code parser `split("-")` rồi đọc bốn trường cho mọi giá trị bất kỳ.

## 4. Kiểm tra `traceparent` hợp lệ và xử lý giá trị sai

Một HTTP client có thể tự gửi `traceparent`. Tracing middleware cần **phân tích dữ liệu không đáng tin**: header có thể thiếu, sai độ dài, có ký tự ngoài hex, all-zero hoặc bị proxy thay đổi.

### 4.1. Ma trận định dạng version `00`

| Giá trị minh họa | Hợp lệ? | Lý do |
|---|---|---|
| `00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01` | Có | Đúng phiên bản, độ dài, hex và IDs khác 0. |
| `00-00000000000000000000000000000000-00f067aa0ba902b7-01` | Không | Trace ID all-zero. |
| `00-4bf92f3577b34da6a3ce929d0e0e4736-0000000000000000-01` | Không | Parent ID all-zero. |
| `00-not-a-trace-id-00f067aa0ba902b7-01` | Không | Trace ID sai định dạng/độ dài. |
| `ff-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01` | Không | Version `ff` được dành riêng. |
| `00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7` | Không | Thiếu trace flags. |
| `00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-zz` | Không | Trace flags không phải hex. |

Các ví dụ trên minh họa **quy tắc phiên bản 00**. Bên cạnh parser trace context, HTTP server còn có các quy tắc riêng về **cú pháp headers**, request-line và max header size. Trường HTTP malformed có thể bị server từ chối trước khi tracing middleware chạy.

### 4.2. Invalid tracing header không nhất thiết là request nghiệp vụ sai

Một request `GET /v1/orders/42` vẫn có thể hoàn toàn hợp lệ về method, URL và quyền truy cập dù caller gửi `traceparent` invalid. Thông thường tracing instrumentation có thể **bỏ remote context lỗi** và tạo root trace mới khi cần; không có quy tắc HTTP nói phải trả `400 Bad Request` chỉ vì một telemetry header không parse được.

Tuy nhiên, request có framing/header syntax nguy hiểm hoặc vượt giới hạn có thể bị HTTP parser/gateway từ chối theo policy chung. **Phân biệt lỗi giao thức HTTP với lỗi dữ liệu telemetry.**

### 4.3. Nhiều giá trị trùng và ranh giới parser

Proxy có thể nhận nhiều field lines cùng tên hoặc một giá trị chứa dấu phẩy bất thường. Không tự “chọn cái đầu tiên” hay nối values rồi hy vọng parser nhận. Quyết định cách xử lý duplicate fields phải theo HTTP field parsing rules, W3C spec và policy của SDK/ingress. Khi ngữ cảnh không xác thực được, **không dùng nó cho phân quyền hoặc audit identity**.

### 4.4. Không copy raw header vào logs không kiểm soát

Chuỗi `traceparent` trong request có thể bị client điều khiển. Nếu log full raw header, cần giới hạn độ dài và escaping; với truy vết thông thường, tốt hơn log **validated trace_id/span_id** từ SDK. Không cần ghi cả `tracestate` hoặc `baggage` vào access log để đối chiếu một request.

### 4.5. Không tự coi một trace ID hợp lệ là đáng tin

Format đúng chỉ có nghĩa **chuỗi phù hợp syntax**. Nó không chứng minh người gửi đã tạo context trung thực, không chứng minh caller thuộc đúng tenant và không đảm bảo uniqueness tuyệt đối. Một người có thể **cố ý tái sử dụng trace ID hợp lệ** trong nhiều requests; backend observability vẫn cần tenant isolation và quyền truy cập độc lập.

## 5. `traceparent`, `tracestate` và `baggage` khác nhau thế nào?

Ba HTTP fields thường xuất hiện cùng nhau, nhưng thuộc hai đặc tả liên quan và phục vụ mục đích khác nhau:

| Field | Đặc tả | Chức năng chính | Có được dùng làm credentials không? |
|---|---|---|---|
| `traceparent` | W3C Trace Context | Truyền version, trace ID, parent ID, flags. | **Không**. |
| `tracestate` | W3C Trace Context | Truyền tracing vendor-specific state với giới hạn/syntax chuẩn. | **Không**. |
| `baggage` | W3C Baggage | Truyền key/value context giữa các service. | **Không**. |

### 5.1. Ví dụ HTTP request với cả ba fields

```http
GET /v1/orders/42 HTTP/1.1
Host: api.example.test
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=opaque-context
baggage: deployment.region=ap-southeast-1,experiment.group=control

```

Đây là ví dụ về **cấu trúc**; `vendor` và các baggage keys chỉ minh họa, không phải conventions bắt buộc. Một request chỉ có `traceparent` vẫn có thể tạo và truyền remote parent context; hai fields còn lại không tự nhiên phải luôn có.

### 5.2. `tracestate` không phải nơi gửi dữ liệu nghiệp vụ

`tracestate` có thể chứa entries phục vụ tracing providers, chẳng hạn thông tin để đồng bộ sampling hoặc trạng thái hệ thống trace. Spec đặt **quy tắc cú pháp, giới hạn members/độ dài, thứ tự cập nhật/eviction**. Dùng SDK/propagator đã kiểm chứng thay vì tự tạo các entries không giới hạn.

Không đặt email, order payload, bearer token hoặc mật khẩu vào `tracestate`. Việc nó đi kèm trace không khiến nó trở thành kênh dữ liệu bảo mật.

### 5.3. Baggage có thể hữu ích, nhưng dễ gây rò rỉ

Ví dụ `baggage: experiment.group=control` có thể giúp dịch vụ khác biết nhánh thí nghiệm nếu contract cho phép. Nhưng baggage được lan truyền qua nhiều hops, nên một giá trị tưởng như nội bộ có thể tới third-party endpoint khi HTTP client inject toàn bộ current propagators.

Chỉ truyền các **keys được allowlist**, có giới hạn kích thước, không chứa PII hoặc secrets. Ở ranh giới public internet hoặc cross-tenant, cần chính sách **strip/recreate** baggage phù hợp.

### 5.4. Không dùng baggage thay cho authenticated identity

Sai:

```http
baggage: tenant.id=admin,plan=premium
```

Client có thể tự gửi header này. Server không được quyết định quyền xem tài liệu, hạn ngạch trả phí hoặc route đặc quyền từ các giá trị như thế. Auth context phải xuất phát từ việc xác minh credentials và server-side policy, không phải telemetry context.

### 5.5. Khác biệt giữa propagation và log enrichment

Một `baggage` key không tự động được export thành span attribute hoặc log field; điều đó phụ thuộc instrumentation và cấu hình. Tương tự, `traceparent` được propagate đúng không bảo đảm ứng dụng tự động ghi trace ID vào log. Cần **log correlation integration** riêng (ví dụ MDC bridge), và vẫn phải áp redaction.

### 5.6. Header size là một giới hạn thực tế

HTTP ingress có thể áp giới hạn tổng header fields hoặc từng field; request có tracing context/baggage quá lớn có thể bị `431 Request Header Fields Too Large` hoặc bị chặn bởi proxy. Vì vậy một thiết kế tốt **không nhồi cả object hay debug dump vào baggage**. Khi headers quá dài, cần giảm nội dung truyền và đánh giá lỗi tại chặng từ chối, không chỉ tăng limit vô hạn.

## 6. Quy trình chuẩn: extract → server span → client span → inject

Tracing qua HTTP không đơn giản là “copy chuỗi `traceparent` từ inbound sang outbound”. Nếu muốn quan hệ spans đúng, mỗi thành phần cần biết **span hiện hành** khi gọi sang bước tiếp theo.

### 6.1. Sơ đồ tổng quát

```mermaid
sequenceDiagram
    participant C as HTTP Caller
    participant A as Service A
    participant B as Service B
    C->>A: traceparent (caller span X)
    Note over A: Extract remote context X
    Note over A: Start SERVER span Y, parent X
    Note over A: Start CLIENT span Z, child Y
    A->>B: traceparent (client span Z)
    Note over B: Extract remote context Z
    Note over B: Start SERVER span W, parent Z
    B-->>A: HTTP response
    A-->>C: HTTP response
```

Tất cả các spans X/Y/Z/W **có thể chia cùng trace ID** khi context tiếp tục hợp lệ, nhưng **mỗi span có span ID riêng**. Header request tới A có parent-id của X; header request tới B có parent-id của Z.

### 6.2. Bước 1 — Caller inject current context

Khi service A gọi B, HTTP client instrumentation nên:

1. Tạo `CLIENT` span cho outbound operation, khi phù hợp.
2. Làm span đó trở thành **current context** trong scope gửi.
3. Dùng W3C propagator inject trace context vào HTTP headers.
4. Gửi request.
5. Ghi response status/exception vào client span rồi kết thúc span đúng lúc.

Nếu service A chỉ lấy **trace ID** rồi đặt header thủ công, nó có thể làm mất parent relationship hoặc flags/tracestate. Thư viện propagator nên chịu trách nhiệm việc encoding.

### 6.3. Bước 2 — Callee extract remote context

Service B nhận request và instrumentation:

1. Lấy `traceparent` và `tracestate` qua carrier getter.
2. Validate theo spec.
3. Tạo remote parent context hợp lệ nếu được chấp nhận theo trust policy.
4. Tạo `SERVER` span mới với parent remote context.
5. Làm server span thành current context khi handler/downstream operations chạy.
6. Kết thúc server span ở **đúng lifecycle** của request, bao gồm async/stream khi framework hỗ trợ.

Một context malformed có thể bị bỏ và thay bằng root span mới theo policy. **Không thay parent-id từ inbound thành span ID của B.**

### 6.4. Bước 3 — Logger dùng active context, không làm propagation

Structured logs có thể ghi validated `trace_id`, `span_id` từ current span, và request ID riêng từ gateway. Nhưng chính logger **không tự inject headers** cho outbound calls. MDC là công cụ làm giàu log, không thay W3C propagator.

### 6.5. Bước 4 — Khi không có current context

Một scheduled task không thuộc request nào có thể bắt đầu **root span mới**. Nếu code gọi `GlobalOpenTelemetry` mà chưa cấu hình SDK/propagators, instrumentation có thể no-op hoặc current context invalid. Khi đó việc gắn `traceparent` trống hoặc all-zero không phải giải pháp; cần cấu hình SDK/agent và tests.

### 6.6. Tại sao phải test end-to-end?

Một hệ thống có thể có trace ID trong logs **nhưng span tree vẫn sai** nếu:

- Gateway chỉ forward raw header mà không có client span.
- Service tạo new root span dù remote context hợp lệ.
- Outbound client auto-instrumentation đã hoạt động nhưng code tự tạo thêm span trùng.
- Async thread mất current context.
- Proxy lọc header `traceparent`.
- Producer gửi message mà không inject context, consumer tạo trace khác.

Test phải kiểm tra **parent-child IDs, span kinds và trace ID propagation** chứ không chỉ grep một chuỗi ID xuất hiện ở nhiều dòng log.

## 7. Java OpenTelemetry: truyền `traceparent` với HTTP client

Trong Java, `io.opentelemetry.api` và `io.opentelemetry.context` giúp thao tác spans/context. Các HTTP clients phổ biến có thể được tự động instrument qua Java agent hoặc framework integration. **Chỉ viết mã inject/extract thủ công khi transport chưa được instrument hoặc cần một integration tùy chỉnh có kiểm soát**.

### 7.1. Đọc trace ID/span ID hiện hành

Ví dụ Java 17+ với dependency OpenTelemetry API:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;

public final class TraceContextInfo {
    private TraceContextInfo() {}

    public static void printCurrentIds() {
        SpanContext spanContext =
                Span.current().getSpanContext();

        if (spanContext.isValid()) {
            System.out.println("trace_id="
                    + spanContext.getTraceId());
            System.out.println("span_id="
                    + spanContext.getSpanId());
            System.out.println("sampled="
                    + spanContext.isSampled());
        } else {
            System.out.println("trace_context=absent");
        }
    }
}
```

`Span.current()` lấy current span **trong context scope đang chạy**, không có nghĩa process đã có một trace duy nhất dùng chung. Nếu không có SDK hoặc instrumentation phù hợp, span context có thể invalid/no-op. Không tự điền trace ID all-zero vào log để “đủ fields”.

### 7.2. Tạo span nghiệp vụ đúng scope

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class PaymentValidation {
    private static final Tracer TRACER =
            GlobalOpenTelemetry.getTracer("example.payment");

    public static void validate() {
        Span span = TRACER.spanBuilder("payment.validate")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();
        try (Scope scope = span.makeCurrent()) {
            checkBusinessRules();
        } catch (RuntimeException ex) {
            span.recordException(ex);
            span.setStatus(StatusCode.ERROR);
            throw ex;
        } finally {
            span.end();
        }
    }

    private static void checkBusinessRules() {
        // Minh họa: gọi service domain validation thật ở đây.
    }
}
```

Điểm cần nhớ:

- `spanBuilder` tạo operation với tên bounded, không đặt raw URL/PII vào tên.
- `makeCurrent()` đặt span vào current context để các công việc con tìm đúng parent.
- `Scope.close()` phải được gọi ngay cả khi có lỗi, tránh rò context sang task khác.
- `span.end()` là ranh giới kết thúc operation, không phải thao tác trả HTTP status.
- Đừng tự tạo một HTTP `SERVER` span thứ hai nếu Java agent đã instrument inbound HTTP request.

### 7.3. Inject `traceparent` vào Java `HttpClient`

Đoạn sau giả định **OpenTelemetry SDK và W3C propagator đã được cấu hình**, còn `HttpClient` không có auto-instrumentation:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapSetter;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public final class InventoryHttpClient {
    private static final Tracer TRACER =
            GlobalOpenTelemetry.getTracer("example.order-service");

    private static final TextMapSetter<HttpRequest.Builder> SETTER =
            (builder, key, value) -> builder.header(key, value);

    public static int checkInventory() throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        Span span = TRACER.spanBuilder("GET inventory")
                .setSpanKind(SpanKind.CLIENT)
                .startSpan();

        try (Scope scope = span.makeCurrent()) {
            HttpRequest.Builder builder = HttpRequest.newBuilder(
                    URI.create("https://inventory.example.test/v1/stock"))
                    .GET();

            GlobalOpenTelemetry.getPropagators()
                    .getTextMapPropagator()
                    .inject(Context.current(), builder, SETTER);

            HttpResponse<Void> response = client.send(
                    builder.build(),
                    HttpResponse.BodyHandlers.discarding());

            span.setAttribute(
                    "http.response.status_code", response.statusCode());
            return response.statusCode();
        } catch (Exception ex) {
            span.recordException(ex);
            span.setStatus(StatusCode.ERROR);
            throw ex;
        } finally {
            span.end();
        }
    }
}
```

**Những giả định và giới hạn của ví dụ:** Endpoint `inventory.example.test` là địa chỉ minh họa, không phải một dịch vụ hiện hữu. Ví dụ chưa cấu hình credentials, timeout, retry, TLS trust/redirect policy hoặc HTTP semantic error mapping. Nếu chỉ import API mà không cấu hình SDK/propagators, `inject` có thể **không chèn `traceparent`**; điều đó không chứng minh code đã propagate.

`TextMapSetter` có thể thêm các fields do propagators hiện hành quyết định, ví dụ `traceparent`/`tracestate` và `baggage` nếu được cấu hình. **Không tự cho phép baggage chứa secrets đi tới third-party host.**

### 7.4. Vì sao phải inject trong scope của client span?

Trong đoạn code, `span.makeCurrent()` diễn ra **trước khi gọi `inject`**, nên current context thường mang **client span**. Nếu inject trước rồi mới tạo span, outbound `parent-id` có thể là span ID của operation cũ; trace tree không biểu diễn chính xác client span đang gửi HTTP request.

Đừng tự thay `parent-id` trong chuỗi header bằng random text sau khi propagator đã tạo. Để SDK quản lý span context.

### 7.5. Không dùng manual inject cùng lúc với HTTP auto-instrumentation

Nếu OpenTelemetry Java agent hoặc Spring client instrumentation đã tạo client span và inject headers, việc tự thêm đoạn code trên có thể:

- Tạo client spans trùng cho cùng một outbound request.
- Thêm hai `traceparent` headers hoặc ghi đè context không đúng.
- Làm parent relationships sai hoặc khó đọc.
- Nhân đôi metric/span events.

Chọn **một đường instrumented** phù hợp, sau đó kiểm thử request thực và trace tree ở backend. Manual spans cho **công việc nghiệp vụ** vẫn có thể có ích ngay khi HTTP đã auto-instrument.

## 8. Java Servlet và Spring MVC: extract context ở phía server

Phía server cần đọc trace headers trước khi tạo server span. Khi dùng Spring Boot/Micrometer/OTel Java agent, HTTP server instrumentation thường đảm trách việc đó. Ví dụ dưới đây chỉ dùng khi **tự xây middleware trong môi trường chưa có instrumentation**.

### 8.1. TextMapGetter để extract từ `HttpServletRequest`

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapGetter;
import jakarta.servlet.http.HttpServletRequest;
import java.util.Collections;

public final class ServletTraceExample {
    private static final Tracer TRACER =
            GlobalOpenTelemetry.getTracer("example.http-server");

    private static final TextMapGetter<HttpServletRequest> GETTER =
            new TextMapGetter<>() {
                @Override
                public Iterable<String> keys(HttpServletRequest request) {
                    return Collections.list(request.getHeaderNames());
                }

                @Override
                public String get(
                        HttpServletRequest request, String key) {
                    return request.getHeader(key);
                }
            };

    public static void handle(
            HttpServletRequest request, Runnable operation) {
        Context parent = GlobalOpenTelemetry.getPropagators()
                .getTextMapPropagator()
                .extract(Context.current(), request, GETTER);

        Span serverSpan = TRACER.spanBuilder("HTTP request")
                .setParent(parent)
                .setSpanKind(SpanKind.SERVER)
                .startSpan();

        try (Scope scope = serverSpan.makeCurrent()) {
            operation.run();
        } finally {
            serverSpan.end();
        }
    }
}
```

Ví dụ minh họa **cơ chế extract và tạo server span**, không phải Servlet Filter hoàn chỉnh: nó chưa đo HTTP status, exception, route template, async completion hay response streaming. `TextMapGetter` lấy một giá trị khi có nhiều field lines; ứng dụng thực nên theo API/SDK và HTTP header parsing đúng, không tự xử lý duplicates mơ hồ.

Đặc biệt, **đừng dùng đoạn code này song song với Java agent đang tạo server spans tự động**. Nên để HTTP instrumentation của framework quản lý lifecycle request và exception/error dispatch.

### 8.2. Khi incoming context không hợp lệ

Propagator có thể bỏ invalid remote parent context. Khi server tạo span mới, nó thường trở thành root span trong context hiện hành tùy policy, thay vì tạo child từ `trace-id=0`. Việc request được xử lý hay trả `400`, `401`, `403` phải theo HTTP/auth/business logic, không theo cách attacker đặt trace ID.

### 8.3. Spring Boot Micrometer/OTel integration

Một cấu hình **minh họa** cho một số phiên bản Spring Boot có Micrometer Tracing:

```yaml
management:
  tracing:
    sampling:
      probability: 0.10
```

Con số `0.10` là chính sách **head sampling tham khảo**, không phải mặc định hoặc cấu hình bắt buộc. Để tạo/export spans còn cần dependencies, tracing bridge/exporter, resource/service naming và endpoint phù hợp với **phiên bản Spring Boot thực tế**. Cấu hình này **không tự cấu hình endpoint collector, proxy hoặc W3C propagation**.

Kiểm tra:

1. HTTP server instrumentation có hoạt động không?
2. HTTP client framework (RestClient, WebClient, `HttpClient`...) có được instrument đúng không?
3. Remote `traceparent` có được extract và outbound context có được inject không?
4. Tracing bridge có đưa trace/span IDs vào logs không?
5. Sampling, collector và exporters có nhận spans không?
6. Async/streaming endpoints có kết thúc span đúng lifecycle không?

### 8.4. OpenTelemetry Java agent là lựa chọn giảm manual code

Một môi trường Java phù hợp có thể chạy với:

```text
-javaagent:/path/to/opentelemetry-javaagent.jar
OTEL_SERVICE_NAME=order-service
OTEL_PROPAGATORS=tracecontext,baggage
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-collector.example.test
```

Đây là **mẫu cấu hình minh họa**, không phải một lệnh shell có thể chạy nguyên khối; môi trường thực có cách đặt JVM argument và environment variables riêng. Cần cài agent tương thích, bảo vệ endpoint collector bằng transport/auth thích hợp, xem hướng dẫn phiên bản đang dùng và tránh chạy nhiều instrumentation pipelines chồng lấp.

### 8.5. HTTP `SERVER` span có thể không kết thúc khi controller return

Controller:

```java
@GetMapping("/v1/files/{id}/download")
ResponseEntity<StreamingResponseBody> download(@PathVariable String id) {
    StreamingResponseBody body = output -> {
        // Stream file bytes ra output theo từng buffer...
    };
    return ResponseEntity.ok().body(body);
}
```

Đây là **đoạn minh họa rút gọn**, giả định imports và logic storage/authorization nằm ở nơi khác. Với asynchronous streaming, method return trước khi byte cuối được gửi; tracing framework phải xử lý **async lifecycle** theo implementation. Không tự kết thúc mọi server span ở thời điểm Java handler return rồi coi đó là end-to-end download time.

### 8.6. MDC và log correlation khác propagation

Trong Java, logging MDC thường lưu key/value theo thread. Một log pattern có thể chèn `traceId`/`spanId` nếu instrumentation bridge đã cấu hình. Nhưng:

- `MDC.put("traceId", ...)` **không tự chèn `traceparent`** vào outbound HTTP request.
- `MDC` có thể mất khi xử lý chuyển sang executor/Reactor scheduler khác.
- Quên clear MDC có thể làm log của request B mang trace ID của request A.
- Có valid trace ID trong MDC không đảm bảo backend đã lưu span do sampling.

Ví dụ scope tối thiểu cho request ID:

```java
import org.slf4j.MDC;

String requestId = trustedRequestId;
MDC.put("request_id", requestId);
try {
    handleBusinessRequest();
} finally {
    MDC.remove("request_id");
}
```

Hai biến `trustedRequestId` và phương thức `handleBusinessRequest()` là placeholders thể hiện logic ứng dụng, không phải mã chương trình độc lập có thể biên dịch. Dùng framework-managed context hoặc structured logging integration trong production.

### 8.7. Chọn logging field có phạm vi rõ

Ví dụ:

```json
{
  "observer": "order-service",
  "event": "http.request.completed",
  "request_id": "ord-71",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "b7ad6b7169203331",
  "method": "POST",
  "route": "/internal/orders",
  "status": 201,
  "duration_ms": 72.4
}
```

Structured log có thể chứa thêm response outcome, byte counts **khi đo thực sự**, error type đã chuẩn hóa. Không đưa `traceparent` raw, full request body hoặc token để “đảm bảo liên kết”, vì validated IDs đã đủ cho mục tiêu tra cứu thường gặp.

## 9. Thread pool, CompletableFuture, Reactor và async boundaries

Trace context thường có **khái niệm current context**. Với Java, phần lớn API dựa vào scope gắn với thread đang chạy, trong khi công việc bất đồng bộ có thể chuyển sang thread khác. Vì vậy HTTP propagation thành công ở synchronous call **chưa đủ** để bảo đảm trace liền mạch khi gặp `@Async`, `CompletableFuture`, Reactor hoặc callback.

### 9.1. Ví dụ dễ làm mất context

```java
executor.submit(() -> {
    // Có thể chạy trên worker thread khác.
    TraceContextInfo.printCurrentIds();
});
```

Nếu không có context-aware executor/instrumentation, lambda có thể thấy invalid SpanContext dù HTTP handler caller đang có active span. Việc logger vẫn ghi request ID cũ từ một biến khác **không chứng minh** distributed trace context đã được propagate.

### 9.2. Capture và restore context đúng scope

```java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

Context captured = Context.current();
executor.submit(() -> {
    try (Scope scope = captured.makeCurrent()) {
        TraceContextInfo.printCurrentIds();
        // Thực hiện công việc liên quan.
    }
});
```

Trong ví dụ này, `executor` là executor do ứng dụng đã tạo, còn `TraceContextInfo` là class của ví dụ trước. Nguyên tắc:

- Capture đúng context **tại thời điểm submit**.
- Make it current trong callback/worker.
- Đóng `Scope` trong `finally` hoặc `try-with-resources`.
- Không để context của task A rò sang task B cùng thread pool.

Nếu SDK/instrumentation đã tự động propagate context, tránh thêm một cơ chế thủ công tạo rối loạn scope. Cần integration test trên runtime thật.

### 9.3. Khi task tồn tại lâu hơn HTTP request

Một job chạy sau khi HTTP request kết thúc có thể cần:

- Correlation ID cho workflow.
- Một span mới cho job.
- Parent hoặc span link về initiating context khi phù hợp.
- Queue delay và job outcome metrics riêng.

Đừng giữ HTTP `SERVER` span mở nhiều giờ chỉ để task background có cùng trace ID. Span lifecycle nên đại diện đúng công việc HTTP, còn workflow lifecycle là mô hình khác.

### 9.4. Reactor/WebFlux có context mechanism riêng

Project Reactor có **Reactor Context**, khác ThreadLocal theo cách tổ chức. Một `Flux` có thể chuyển scheduler liên tục, làm MDC/ThreadLocal context mất nếu không có bridge tương ứng. Trong Spring WebFlux:

- Dùng Micrometer Context Propagation/OpenTelemetry integration tương thích phiên bản.
- Không giả định mọi operator tự copy MDC.
- Tránh dùng static global `currentTraceId`.
- Đánh giá cancellation/error handlers và thời điểm end spans.
- Với streaming `Flux<DataBuffer>`, đừng buffer toàn response chỉ để ghi trace ID.

### 9.5. Virtual threads không xóa nhu cầu context propagation

Virtual threads có thể giúp server xử lý blocking I/O với mô hình concurrency khác, nhưng việc chuyển công việc sang một task/thread khác vẫn cần propagation đúng. Không dùng ThreadLocal/MDC như một biến toàn hệ thống. Test với cùng framework/JDK version đang dùng.

## 10. Truyền context qua message broker và dùng span links

Một HTTP request có thể phát message sau khi order commit. Message tồn tại trên broker trong vài phút trước khi worker xử lý. W3C `traceparent` là HTTP field theo gốc chuẩn, nhưng cùng **trace context semantics** có thể được mã hóa vào message headers/properties thông qua instrumentation phù hợp. Điều đó phải được thiết kế riêng theo carrier của Kafka, RabbitMQ, SQS hoặc hệ thống khác.

### 10.1. Một message có trace context

```text
topic: orders.created
message_id: evt-55
properties:
  correlation_id: checkout-472
  traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-cd11a142c4b38152-01
payload: { "orderReference": "redacted" }
```

Đây là **schema minh họa**, không phải format chung bắt buộc cho mọi broker. Không copy raw HTTP Authorization header hoặc bearer token vào message metadata để “giữ thông tin đầy đủ”.

### 10.2. Producer inject vào message carrier

Khi tạo `PRODUCER` span, ứng dụng có thể inject current context vào **message properties** trước khi publish. Consumer extract context từ properties rồi tạo `CONSUMER` span tương ứng, hoặc tạo trace/span mới với link tùy causal model.

Một ví dụ Java dùng carrier là `Map<String, String>`:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapSetter;
import java.util.HashMap;
import java.util.Map;

Map<String, String> properties = new HashMap<>();
TextMapSetter<Map<String, String>> setter =
        (carrier, key, value) -> carrier.put(key, value);

GlobalOpenTelemetry.getPropagators()
        .getTextMapPropagator()
        .inject(Context.current(), properties, setter);

// Ánh xạ properties vào headers/properties thực tế của broker.
```

Đoạn này giả định current context có span hợp lệ và propagator được cấu hình. Nó **chưa tạo producer span**, chưa publish message, và chưa quyết định baggage allowlist; đó là trách nhiệm của integration đầy đủ.

### 10.3. Consumer extract từ message properties

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapGetter;
import java.util.Map;

TextMapGetter<Map<String, String>> getter =
        new TextMapGetter<>() {
            @Override
            public Iterable<String> keys(Map<String, String> carrier) {
                return carrier.keySet();
            }

            @Override
            public String get(
                    Map<String, String> carrier, String key) {
                return carrier.get(key);
            }
        };

Context parent = GlobalOpenTelemetry.getPropagators()
        .getTextMapPropagator()
        .extract(Context.root(), properties, getter);

Tracer tracer =
        GlobalOpenTelemetry.getTracer("example.notification");
Span consumer = tracer.spanBuilder("orders.created process")
        .setSpanKind(SpanKind.CONSUMER)
        .setParent(parent)
        .startSpan();
try (Scope scope = consumer.makeCurrent()) {
    // Thực hiện xử lý idempotent, log event ID và attempt.
} finally {
    consumer.end();
}
```

Đây là **đoạn code ghép vào một method**, dùng biến `properties` đã được khởi tạo từ message headers theo ví dụ trước; không phải một file Java độc lập đầy đủ. Messaging semantic conventions có thể khuyến nghị **span links** thay vì parent theo mô hình xử lý. Chọn parent/link theo quan hệ nhân quả, đừng xem một đoạn minh họa này là quy tắc cho mọi broker/batch.

### 10.4. Parent–child hay span link?

**Parent–child** phù hợp khi một operation rõ ràng có một parent trực tiếp; ví dụ một HTTP client span gọi HTTP server span, hoặc xử lý một message với remote parent theo contract.

**Span link** phù hợp khi operation có nhiều nguồn/không có một parent đơn nhất, ví dụ một batch consumer xử lý message từ nhiều traces, hoặc muốn tách trace cho công việc delayed. Một span thông thường có **tối đa một parent**, nhưng có thể có nhiều links tới các span contexts.

```mermaid
flowchart LR
    A["Producer span A"] --> C["Consumer A"]
    B["Producer span B"] --> D["Consumer B"]
    C -. "span link" .-> E["Batch processing span"]
    D -. "span link" .-> E
```

Không gộp 100 messages từ nhiều người dùng vào một trace duy nhất chỉ để thuận tiện điều tra; có thể gây **cross-tenant correlation** và trace quá lớn.

### 10.5. Fan-out và retries cần span IDs riêng

Một `OrderCreated` event có thể đến notification, analytics và inventory workers. Mỗi consumer execution nên có span riêng; event ID và correlation ID có thể chung. Nếu message được redeliver ba lần, cần `delivery_attempt` hoặc attempt ID để biết lần nào lỗi, chứ không tái sử dụng một span ID cho cả ba lần.

Trace context cũng **không thay** idempotency của consumer. Một message có thể được xử lý lặp; nghiệp vụ phải kiểm soát giao dịch/deduplication độc lập.

### 10.6. Queue delay khác HTTP latency

Giả sử HTTP POST trả `202 Accepted` sau 80 ms, broker giữ event trong queue 90 giây, worker xử lý 40 ms. Chỉ thấy HTTP server span 80 ms và worker span 40 ms **không phản ánh 90 giây chờ**. Cần enqueue timestamp, queue latency metric, retry/dead-letter events và correlation ID để giải thích toàn workflow.

### 10.7. Context propagation không phải bảo chứng message integrity

Nếu event bị sửa, thiếu body, duplicate hoặc xử lý sai thứ tự, `traceparent` không phát hiện/khắc phục điều đó. Dùng message checksum/signature, broker guarantees, sequence/idempotency policy nếu nghiệp vụ yêu cầu. Trace context phục vụ **quan sát**, không phải xác nhận authenticity, integrity hoặc exactly-once processing.

## 11. Trace context đi cùng HTTP/1.1, HTTP/2, HTTP/3 như thế nào?

`traceparent` là **HTTP field**, có ý nghĩa theo ngữ cảnh một request chứ không phụ thuộc việc byte được đóng khung thành HTTP/1.1 message body, HTTP/2 DATA frames hay HTTP/3 QUIC streams.

| Khía cạnh | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Request metadata | Request line, headers. | Pseudo-headers, HPACK. | Pseudo-headers, QPACK. |
| `traceparent` | Header field bình thường. | HTTP field, tên lowercase trên wire. | HTTP field, tên lowercase trên wire. |
| Response body | Message body với framing phù hợp, có thể chunked. | DATA frames trên stream. | DATA frames trên QUIC stream. |
| Trace span | Theo HTTP operation/instrumentation. | Tương tự. | Tương tự. |
| Lỗi | Connection reset/TLS/framing. | Stream reset/connection error. | QUIC stream/connection error. |

Một HTTP/2 connection có thể phục vụ nhiều requests song song; **mỗi request có trace context riêng**. Không lấy TCP connection ID/HTTP/2 stream ID làm trace ID. Tương tự, số DATA frames/chunk sizes không quyết định số spans.

### 11.1. Request method, route và HTTP status vẫn cần quan sát

Hai requests có thể dùng cùng parent trace context nhưng xử lý khác nhau:

```text
POST /v1/orders    → 201 Created
GET  /v1/orders/42 → 200 OK
```

Trace context giúp nối chúng theo causal relationship nếu thực sự có. Nhưng để điều tra API, còn cần `http.request.method`, route template, final status, duration, observer và error/transfer outcome. **Không dùng raw URL chứa query token** làm span name hay metric label; dùng route template như `/v1/orders/{id}` khi router biết.

### 11.2. `100 Continue` là informational response

Một upload có thể gửi:

```http
POST /v1/uploads HTTP/1.1
Host: api.example.test
Expect: 100-continue
Content-Type: application/octet-stream
Content-Length: 1048576
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

```

Server có thể trả `100 Continue` rồi final `201 Created` hoặc từ chối sớm với final status. Trong trace/access summary, HTTP result cần phản ánh **final response status**, không coi `100` là success của upload. Traceparent không làm thay đổi ngữ nghĩa Expect/response body.

### 11.3. Redirect tạo request mới và ranh giới host

```text
GET /downloads/latest         → 302 Location: /downloads/v8
GET /downloads/v8             → 200 application/octet-stream
```

Đây là **hai HTTP requests**, dù người dùng chỉ nhấp một lần. Client instrumentation có thể tạo span cho từng request; logical correlation ID có thể chung tùy contract. Khi redirect **tới origin ngoài**, HTTP client cần chính sách chuyển headers rõ: không gửi bearer token/cookie/baggage có secrets sang host lạ, và không vô tình nối trace qua trust boundary ngoài ý muốn.

### 11.4. Retry tạo attempts khác nhau

Gateway có thể thử origin A, timeout rồi thử origin B. Một client request có thể sinh **nhiều HTTP client spans**, từng span có status/duration/error riêng; inbound request ID ở gateway vẫn có thể không đổi.

```mermaid
flowchart TD
    G["Gateway SERVER span"] --> A["HTTP CLIENT attempt 1"]
    G --> B["HTTP CLIENT attempt 2"]
    A --> C["Origin A timeout"]
    B --> D["Origin B 200 OK"]
```

Không sử dụng **một span ID cho hai attempts** rồi ghi đè status. Retry của `POST`/`PATCH` có side effects cần idempotency/deadline strategy riêng; tracing không tự làm retry an toàn.

### 11.5. Cache hit có thể không có origin span

Một CDN trả `200 OK` từ cache, hoặc trả `304 Not Modified` sau revalidation theo HTTP caching semantics. Nếu response được phục vụ tại edge, origin **không nhất thiết nhận request**, do đó không có origin HTTP span cho request ấy. Quan sát cache outcome và edge request ID; đừng kết luận “mất trace” chỉ vì không thấy span của service đã không được gọi.

Một `304` không mang response content, nên không tính kích thước cached representation như bytes đã gửi lần này.

### 11.6. Gateway `504` nhưng origin `200`

Giả sử:

```text
gateway: trace_id=T, status=504, duration=2.0s
origin:  trace_id=T, status=200, duration=3.2s
```

`T` là **ký hiệu minh họa**, không phải W3C trace ID trên wire. Gateway có deadline 2 giây và bỏ chờ trước khi origin hoàn tất. Hai spans/logs cùng trace vẫn có thể có status khác vì **observer và thời gian khác nhau**. Đối chiếu gateway timeout, origin span, downstream dependencies và timestamps thay vì ép hai status giống nhau.

### 11.7. Response đã commit rồi stream bị ngắt

Server gửi headers `200` hoặc `206 Partial Content` rồi kết nối ngắt sau một phần body. Lúc này không thể đổi final status thành `500` hợp lệ trong cùng response. Trace/log có thể ghi:

```text
http.response.status_code=206
transfer.outcome=client_disconnected
response_body_bytes_sent=partial
```

`transfer.outcome` là **field nội bộ minh họa**, không phải một OpenTelemetry semantic attribute bảo đảm tồn tại. `response_body_bytes_sent=partial` cũng là một ký hiệu minh họa thay vì số byte; trong telemetry thực tế nên ghi **số byte đã đo** hoặc null/absent nếu không đo được. HTTP `Content-Range` và integrity vẫn cần thiết để biết file đã tải đủ.

### 11.8. Không có final HTTP response

DNS failure, TLS handshake failure hoặc reset trước headers có thể khiến client không thấy **bất kỳ final HTTP status nào**. Một client span có thể được đánh dấu lỗi transport trong khi server không có span vì request chưa đến. Đừng tự điền `500` vào log chỉ vì request thất bại; ghi network/transport outcome riêng.

## 12. Ranh giới tin cậy: không để telemetry headers thành đường vượt quyền

W3C `traceparent` được thiết kế để dễ truyền và tương tác giữa các hệ thống, không phải để xác minh người gửi. Public client có thể tự chọn trace ID, parent ID, flags và baggage. Một tracing system chấp nhận remote parent context không nên mặc định coi **mọi metadata đi kèm là tin cậy**.

### 12.1. Những gì có thể bị giả mạo

```http
GET /v1/files/private HTTP/1.1
Host: api.example.test
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=crafted
baggage: tenant.id=admin,plan=enterprise
X-Request-ID: support-admin-case

```

Tất cả những headers này đều có thể do caller tạo. Server **không được** cấp quyền vì `tenant.id=admin`, bỏ quota vì `plan=enterprise`, cho truy cập trace backend vì caller biết trace ID hoặc coi `X-Request-ID` là bằng chứng đã xác thực.

### 12.2. Ingress policy nên quyết định điều gì?

| Quyết định | Ví dụ chính sách | Lý do |
|---|---|---|
| Có chấp nhận remote trace ID không? | Validate, tiếp tục hoặc khởi tạo trace mới ở public boundary. | Chống trace spoofing/trộn tenants. |
| Có forward `tracestate` không? | Theo SDK và vendor trust policy. | Tránh dữ liệu lạ/chi phí lớn. |
| Có forward `baggage` không? | Allowlist keys, strip PII/secrets. | Baggage lan truyền qua nhiều services. |
| Request ID được tạo ở đâu? | Trusted gateway tạo ID nội bộ; external ID nếu cần ghi riêng sau validation. | Tránh log injection và ambiguity. |
| Ai quyết định sampling? | Trusted SDK/collector config. | Ngăn người lạ ép hệ thống lưu quá nhiều spans. |
| Gắn tenant context khi nào? | Sau auth từ nguồn đã xác thực. | Không dùng caller-supplied baggage cho ACL. |

**Không có một chính sách duy nhất phù hợp mọi deployment.** Một internal mesh được kiểm soát có thể chấp nhận remote parent từ upstream đáng tin; một public edge đa tenant có thể chọn khởi tạo trace mới và liên kết với external request qua correlation ID được xử lý cẩn thận.

### 12.3. Tracing header không phải secret, nhưng có thể nhạy cảm

Trace ID có thể giúp suy ra các hoạt động liên quan hoặc tìm log nếu backend tìm kiếm lỏng lẻo. Không đưa trace ID vào một endpoint public kiểu `/admin/traces/{traceId}` mà không kiểm soát quyền. Backend observability cần **RBAC, tenant isolation, retention và audit** độc lập.

### 12.4. Không đưa credentials vào baggage

Tránh:

```http
baggage: authorization=Bearer-secret,session.id=private-session
```

Nếu propagator gửi baggage sang third-party service, secret có thể bị lộ. Chỉ dùng keys đã kiểm tra, giới hạn byte, kiểm soát trust boundary và xem xét security/compliance.

### 12.5. Tránh raw URL, filename và user ID trong span names

Đúng hướng:

```text
GET /v1/files/{id}/download
POST /v1/orders
```

Rủi ro:

```text
GET /v1/files/alice@example.test/private-report.pdf?token=SECRET
```

Raw URLs có thể chứa PII/token và có cardinality lớn. Dùng route template khi router cung cấp; request không match route có thể dùng bounded `unmatched` hoặc absent attribute, không dùng raw path vô hạn làm label.

### 12.6. Log injection và duplicate headers

Nếu client gửi `X-Request-ID` chứa xuống dòng, log text nối chuỗi trực tiếp có thể bị giả mạo. Tạo bounded IDs, validate/escape input, dùng structured logging. HTTP server/proxy cũng cần áp giới hạn headers và xử lý duplicate headers theo standards để tránh parser desync.

### 12.7. Span links không giải quyết cross-tenant authorization

Một link từ trace của tenant A đến span của tenant B **không phải lý do cấp quyền xem dữ liệu của B**. Tracing backend nên phân vùng và che thông tin theo tenant/service/security controls.

### 12.8. Sampling abuse

Caller có thể gửi rất nhiều requests với sampled bit bật. Nếu SDK/collector **tin tuyệt đối** sampled flag đó, chi phí tracing có thể bùng nổ. Chính sách trusted parent sampling, tail/head sampling và quota ở edge cần được thiết kế cân bằng; không mặc định chấp nhận mọi quyết định sampling từ Internet.

## 13. Sampling: có `traceparent` không bảo đảm có trace trong backend

Khi một service xử lý hàng trăm nghìn HTTP requests/s, xuất toàn bộ spans, events và attributes có thể vượt quota, network hoặc storage. Sampling chọn những traces/spans cần thu giữ, nhưng phải **phân biệt sampled flag trên wire với kết quả thực tế của telemetry pipeline**.

### 13.1. Head sampling

Head sampler quyết định sớm khi trace được tạo hoặc nhận:

- Có thể giảm chi phí tại SDK.
- Dễ áp dụng tỷ lệ mẫu cho root traces.
- Có thể **bỏ lỡ một lỗi hiếm xảy ra sau đó**, bởi chưa biết outcome lúc bắt đầu.

Một ví dụ môi trường OpenTelemetry SDK/agent có thể cấu hình:

```text
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.1
```

Đây là **mẫu biến cấu hình theo hệ OpenTelemetry**, không phải lệnh hoàn chỉnh hay khuyến nghị tỷ lệ chung. `parentbased_traceidratio` kết hợp quyết định parent và tỷ lệ cho root theo cách sampler định nghĩa; phiên bản SDK/agent phải được đối chiếu để xác nhận hỗ trợ. Với public callers, policy chấp nhận sampled flag của remote parent phải được cân nhắc riêng.

### 13.2. Tail sampling

Tail sampler thường quyết định sau khi collector đã quan sát các spans/events trong một khoảng thời gian:

- Có thể ưu tiên traces của request lỗi/chậm.
- Cần buffer/aggregation ở collector và tốn RAM/CPU.
- Có thể thiếu spans nếu collector nhận không đủ, quá tải hoặc phải quyết định trước khi một workflow dài kết thúc.

Tail sampling không sửa được trường hợp **Service B chưa bao giờ nhận traceparent** hoặc **worker đã tạo trace khác không có link**. Nó chỉ chọn dữ liệu đã được instrument và export đủ.

### 13.3. Parent-based sampling

Khi trace context được propagate, các child operations có thể tham chiếu quyết định sampled của parent để hạn chế traces bị đứt do sampler khác nhau. Nhưng **không có bảo đảm mọi service lưu đủ** khi exporter drop, network outage, collector restart, backend retention hoặc sampling policy không đồng nhất.

Không bắt người dùng bật `trace-flags=01` để “đảm bảo hỗ trợ”; đó là **đầu vào từ client**, không phải quyền yêu cầu thu trọn telemetry.

### 13.4. Logs có trace ID nhưng tracing UI không có trace

Một log có:

```text
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
span_id=b7ad6b7169203331
sampled=false
```

Đây có thể là context hợp lệ nhưng span không được export vì sampler. Hoặc `sampled=true` nhưng exporter queue bị đầy. Việc UI không tìm thấy trace **không chứng minh log giả**; cần xem service version, sampler config, exporter errors, collector dropped-spans metrics và retention.

### 13.5. Không lấy sampled traces làm số lượng HTTP requests thật

Nếu một ngày có 1.000.000 GETs và sampling 1%, backend có thể chỉ có gần 10.000 traces, còn ít hơn nếu pipeline drop. Không dùng `count(traces)` làm exact RPS/error rate. Dùng **HTTP counters/histograms** với method, route template và status groups đã được thu thập đúng ở điểm quan sát.

### 13.6. Cardinality cost của trace ID

Không dùng `trace_id`, `span_id`, `request_id`, raw URL, user ID làm Prometheus labels. Gần mỗi request sẽ tạo labels mới và histogram buckets nhân số series. Traces/logs phù hợp hơn để tìm ID cá biệt; metrics cần labels bounded như:

```text
service.name=order-service
method=POST
route=/v1/orders
status_class=2xx
```

Các tên ở ví dụ là **schema minh họa**; khi dùng OpenTelemetry semantic conventions, hãy theo đúng tên keys của phiên bản instrumentation thực tế.

### 13.7. Theo dõi chính telemetry pipeline

Những chỉ số vận hành quan trọng:

| Metric/triệu chứng | Câu hỏi cần điều tra |
|---|---|
| Exporter dropped spans | Queue/collector/network có làm mất spans? |
| Collector memory/CPU | Tail sampling hoặc attribute cardinality có quá lớn? |
| Traces không có parent | Context bị mất ở hop nào? |
| Logs có trace ID nhưng không có spans | Sampling, exporter hay retention? |
| Tỷ lệ missing trace context ở HTTP client spans | Outbound instrumentation có hoạt động? |
| Baggage/header size tăng | Có copy metadata không được kiểm soát? |
| Request latency tăng sau khi bật tracing | Instrumentation có synchronous exporter/blocking hoặc quá nhiều spans không? |

Observability nên giúp chẩn đoán chứ không được khiến service mất khả năng xử lý request khi exporter lỗi. Dùng buffering có giới hạn, timeouts và error metrics cho pipeline.

## 14. Chẩn đoán các lỗi propagation thường gặp

### 14.1. Ma trận symptom → nguyên nhân → hướng xử lý

| Triệu chứng | Nguyên nhân thường gặp | Hướng xác minh |
|---|---|---|
| Gateway log có trace ID, origin không | Proxy không forward, WAF chặn, cache hit, instrumentation missing. | Xem edge logs, outbound headers, cache outcome, origin access logs. |
| Gateway trace A, origin trace B | Inbound header invalid/bị lọc, khác propagator hoặc trust policy tạo trace mới. | So `traceparent` trước/sau hop và cấu hình W3C/B3. |
| Cùng trace ID nhưng spans tách rời | Client không tạo span, inject sai scope, parent-id không phù hợp. | Kiểm tra parent span ID và active span lúc inject. |
| Span ID ở caller và callee giống nhau | Code copy incoming parent-id làm span ID của receiver. | Để SDK tạo span ID mới; sửa custom middleware. |
| Có trace ID nhưng trace UI trống | Unsampled/drop/retention/tenant search. | Kiểm tra sampled flag, SDK exporter/collector và quyền. |
| Client gửi traceparent invalid, server lỗi 500 | Middleware parser không xử lý malformed input an toàn. | Dùng SDK propagator, thêm negative tests. |
| MDC logs của request B mang ID của A | Quên clear scope trên thread pool. | Kiểm tra `try/finally`, async dispatch và logging bridge. |
| CompletableFuture mất trace context | Không capture/restore context khi submit. | Context-aware executor hoặc integration chính thức. |
| Reactor pipeline có trace ID ở đầu nhưng mất giữa chừng | Scheduler/context bridge thiếu. | Reactor Context/Micrometer/OTel integration. |
| Broker có event ID nhưng không có trace | Producer không inject, consumer không extract hoặc chủ động tạo trace mới. | Message headers/properties, links và correlation ID. |
| Có nhiều consumer spans không cùng parent | Fan-out, batching, links hoặc sampling. | So event IDs, parent/link relationships và batch semantics. |
| Gateway `504` còn origin `200` | Deadline/observer khác nhau. | Trace waterfall, proxy timings, request IDs. |
| Chỉ có edge span cho `403`/`413` | WAF/ingress chặn trước origin. | Không tìm origin span nếu request không tới. |
| Cache hit có edge span, không origin span | CDN phục vụ từ cache. | Kiểm tra cache-status và response source. |
| Response `200` nhưng client tải file thiếu | Stream ngắt sau headers. | Byte counts và transfer outcome, không chỉ trace ID. |
| Header trace quá lớn bị `431` | Baggage/tracestate vượt giới hạn ingress. | Kiểm tra allowed keys/byte size, giảm context. |
| Trace tạo nhiều client spans cho một request | Auto + manual instrumentation chồng nhau. | Kiểm tra agent/framework instrumentation. |
| Request IDs bị trộn giữa tenants | Dùng untrusted external header làm global ID/correlation. | Xác thực ingress, tenant isolation và scope. |
| Tracing backend có dữ liệu PII | Raw URI/headers/body/baggage bị export. | Redaction, allowlist, retention và access control. |
| HTTP p95 tăng khi bật tracing | Too many spans, exporter blocking, telemetry lock/contention. | Sampling, async exporter, overhead profiling. |

### 14.2. Quy trình điều tra từng bước

1. **Chọn một request cụ thể**: public support ID hoặc log record có timestamp/route đã redacted.
2. Xác định chặng nào thật sự nhận request: client, CDN, gateway, origin, downstream.
3. Ghi **observer, method, route, final status, duration** tại từng hop; không giả định trạng thái giống nhau.
4. Xem inbound `traceparent` ở điểm test được kiểm soát: đúng version/độ dài/hex/all-zero?
5. Xem gateway có tiếp tục remote context hay chủ động tạo trace mới do trust policy.
6. Xác minh HTTP client span được tạo và **current** trước khi inject outbound headers.
7. Kiểm tra callee extract và tạo **server span ID mới**, parent trỏ đúng caller context.
8. Nếu gặp async/queue, kiểm tra Context propagation, message properties và span links.
9. Xem sampler, exporter dropped-spans, collector health, retention và tenant search scope.
10. Phân biệt **mất dữ liệu telemetry** với **lỗi HTTP/transport/nghiệp vụ**. Khắc phục ở đúng tầng.

### 14.3. Ví dụ điều tra request bị timeout ở gateway

```text
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
gateway SERVER span: 2.0s, status=504
gateway CLIENT span: 2.0s, timeout calling origin
origin SERVER span: 3.3s, handler completed later
origin database span: 3.0s
```

Traces giúp thấy database span chiếm phần lớn thời gian **trong ví dụ này**, nhưng phải kiểm tra đồng hồ, span overlap và lỗi thật. Nếu origin `200` mà gateway `504`, không sửa trace ID cho khớp status: đó là hai hop có deadlines khác nhau.

### 14.4. Ví dụ tracing qua HTTP redirect

```text
GET /downloads/latest    → 302
GET /downloads/v8        → 200
```

Không nên xem một `302` là một download hoàn tất. Nếu client tự động follow redirect, tracing có thể có hai request operations hoặc span structure khác tùy library. Xem final URL và policy propagation khi đổi origin; tránh gửi credentials/baggage nhạy cảm sang host ngoài.

### 14.5. Ví dụ trace bị chia qua worker

```text
order-api: trace_id=A; event_id=evt-55; correlation_id=checkout-472
worker:    trace_id=B; event_id=evt-55; correlation_id=checkout-472
```

A/B là **ký hiệu**, không phải IDs đưa lên wire. Hãy kiểm tra producer message properties và consumer propagator; nếu chủ đích tạo trace mới, dùng **link** hoặc correlation ID theo workflow. Không ép worker dùng lại trace ID bằng cách chỉnh string log sau khi spans đã tạo.

## 15. Thực hành và ma trận kiểm thử propagation end-to-end

Để kiểm tra đúng `traceparent`, cần quan sát **header truyền qua HTTP thật** và span tree, không chỉ unit test một chuỗi có đủ 55 ký tự.

### 15.1. Gửi `traceparent` bằng `curl`

Giả sử có endpoint thử nghiệm `http://localhost:8080/v1/orders/42`:

```bash
curl --http1.1 --silent --show-error \
  --dump-header - \
  --output ./probe.body \
  -H 'traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01' \
  'http://localhost:8080/v1/orders/42'
```

Đây là **lệnh mẫu**, không khẳng định endpoint đang chạy. Hãy quan sát final HTTP status, server span có được tạo không, trace ID có được giữ theo policy không, server span ID **có khác** inbound parent ID không và downstream client span có inject đúng current context không.

Không dùng trace ID cố định này cho traffic production, vì nhiều requests không liên quan sẽ bị gom theo cùng ID. Trong test, vector cố định giúp kiểm tra parser.

### 15.2. Test header malformed nhưng request nghiệp vụ hợp lệ

```bash
curl --http1.1 -D - -o ./invalid-probe.body \
  -H 'traceparent: 00-00000000000000000000000000000000-00f067aa0ba902b7-01' \
  'http://localhost:8080/health'
```

Với trace ID all-zero, tracing middleware không được dùng nó làm remote parent hợp lệ. Endpoint có thể trả `200` hoặc status khác theo contract/auth; W3C không tự yêu cầu `400` chỉ vì tracing header invalid.

### 15.3. Test sampled flags

Gửi hai requests test với trace IDs khác nhau và `trace-flags=00`/`01`. Kiểm tra parser xác định sampled bit đúng, server sampling policy có thể tiếp tục/override inbound decision, logs vẫn có request ID theo policy và tracing backend có thể thiếu spans do sampling/exporter. **Không dùng việc UI có trace hay không làm tiêu chí duy nhất cho cú pháp header.**

### 15.4. Unit test propagator W3C

Ví dụ JUnit 5 với OpenTelemetry API:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapGetter;
import java.util.Map;
import org.junit.jupiter.api.Test;

class TraceparentParsingTest {
    private static final TextMapGetter<Map<String, String>> GETTER =
            new TextMapGetter<>() {
                @Override
                public Iterable<String> keys(Map<String, String> m) {
                    return m.keySet();
                }

                @Override
                public String get(Map<String, String> m, String key) {
                    return m.get(key);
                }
            };

    @Test
    void extractsValidContext() {
        var headers = Map.of(
            "traceparent",
            "00-4bf92f3577b34da6a3ce929d0e0e4736"
                + "-00f067aa0ba902b7-01");

        Context context = W3CTraceContextPropagator
                .getInstance()
                .extract(Context.root(), headers, GETTER);
        SpanContext sc = Span.fromContext(context).getSpanContext();

        assertTrue(sc.isValid());
        assertEquals(
            "4bf92f3577b34da6a3ce929d0e0e4736",
            sc.getTraceId());
        assertTrue(sc.isSampled());
    }
}
```

Test yêu cầu JUnit và OpenTelemetry API tương thích. Nó chỉ kiểm tra `extract` của một header hợp lệ, **chưa kiểm tra HTTP server/client spans**. Cần thêm test all-zero, wrong length, invalid hex, parent relationships và async propagation. Code chỉ minh họa, không được chạy trong STEP 4 này.

### 15.5. Test caller và callee có span IDs khác nhau

Fixture:

```text
inbound trace-id  = 4bf92f3577b34da6a3ce929d0e0e4736
inbound parent-id = 00f067aa0ba902b7
server span-id    = b7ad6b7169203331
```

Kỳ vọng: server span giữ trace ID nếu context được tiếp tục, có span ID mới và parent trỏ đúng incoming context. Khi server gọi downstream, **outbound parent-id phải tương ứng client span hiện hành**, không dùng một ID tĩnh của toàn service.

### 15.6. Test qua gateway, origin và downstream

```mermaid
flowchart LR
    C["Test HTTP client"] --> G["Gateway"]
    G --> O["Order service"]
    O --> P["Payment test service"]
    G --> T["Test trace collector"]
    O --> T
    P --> T
```

Checklist kiểm thử gồm: gateway có phát request ID theo contract, đúng W3C context được extract/inject, không trùng HTTP client/server spans, route names có template, HTTP statuses theo đúng observer và dữ liệu được export/hiển thị khi test sampling cho phép.

### 15.7. Test context leak ở thread pool

Gửi request A có trace ID A và request B có trace ID B, thực hiện asynchronous work trên executor có thể tái sử dụng thread. Task A phải thấy A, task B thấy B; sau khi scope kết thúc một background task độc lập không được thấy trace ID A/B còn sót. Kiểm tra cả **MDC leak**.

### 15.8. Test broker propagation và span links

Producer inject context vào message properties, consumer extract đúng, tạo `CONSUMER` span với parent hoặc link theo model, retry tạo processing spans riêng, batch có nhiều inputs dùng links khi phù hợp. Kiểm tra baggage không chứa token/PII và không làm lộ dữ liệu qua tenant boundaries.

### 15.9. Ma trận kiểm thử tình huống HTTP

| Case | Kết quả cần quan sát |
|---|---|
| CDN cache HIT | Origin không cần span nếu chưa nhận request. |
| Gateway retry hai lần | Hai upstream attempts/spans riêng, không cộng thành hai user requests. |
| `302` tới origin ngoài | Cross-origin headers/credentials đúng policy. |
| Gateway `504`, origin `200` | Observer và deadline khác nhau được lưu đúng. |
| TLS handshake failure | Có thể không có HTTP final status/server span. |
| Stream `206` bị cắt | Status đã commit, transfer incomplete được ghi khi quan sát được. |
| `traceparent` malformed | Không dùng parent invalid, không crash hoặc bypass auth. |
| Exporter/collector overload | HTTP service vẫn phục vụ; telemetry drop metrics được theo dõi. |
| Response 401/403 tại gateway | Có edge span/log, không nhất thiết có origin span. |
| Async streaming từ Spring | Span completion theo lifecycle thật, không giả handler return = last byte. |
| Nhiều `tracestate`/`baggage` values | Propagator chuẩn/ingress limits, không nhận dữ liệu trái policy. |

### 15.10. Các trường đối chiếu qua mỗi chặng

```text
observer / service / environment
http.method / route_template / final_status
request_id / correlation_id
trace_id / span_id / parent_span_id
span_kind / sampled_flag
duration_scope / duration
transport_outcome / error_type
```

Chỉ trong môi trường test được kiểm soát mới nên tạm quan sát raw inbound/outbound tracing headers sau sanitization. Ở production, validated IDs và span relationships thường đủ; tránh export baggage chứa dữ liệu nhạy cảm.

## 16. Bài tập tình huống có đáp án

### Bài 1 — `traceparent` dùng để làm gì?

Một dịch vụ Java gọi dịch vụ Java khác. Vì sao chỉ in timestamp và status ở hai dịch vụ chưa đủ để nối requests?

**Đáp án:** Nhiều requests chạy đồng thời có cùng khoảng thời gian. `traceparent` truyền context gồm trace ID, parent ID và flags để tạo spans liên kết đúng quan hệ nhân quả; cần instrumentation extract/inject phù hợp.

### Bài 2 — Trace ID version 00 dài bao nhiêu?

Phần trace ID ở version `00` chứa bao nhiêu byte và hex characters?

**Đáp án:** **16 byte = 128 bit = 32 ký tự hex lowercase**. Trace ID toàn số 0 không hợp lệ.

### Bài 3 — Parent ID version 00 dài bao nhiêu?

Parent ID có phải 32 ký tự như trace ID?

**Đáp án:** Không. `parent-id` có **8 byte = 64 bit = 16 ký tự hex lowercase** và không được all-zero.

### Bài 4 — Phân tích một header

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

**Đáp án:** `00` là version, phần 32 hex là trace ID, phần 16 hex là parent ID của caller context, `01` là trace flags với sampled bit bật.

### Bài 5 — Tổng độ dài value

Header value `traceparent` version `00` chuẩn dài bao nhiêu ký tự, không tính field name?

**Đáp án:** **55 ký tự** vì `2+1+32+1+16+1+2 = 55`.

### Bài 6 — All-zero trace ID

```text
00-00000000000000000000000000000000-00f067aa0ba902b7-01
```

Có thể dùng làm valid remote parent không?

**Đáp án:** Không. Trace ID all-zero không hợp lệ; propagator phải bỏ context invalid hoặc áp policy fallback thích hợp.

### Bài 7 — All-zero parent ID

Trace ID hợp lệ nhưng `parent-id=0000000000000000`. Có được tiếp tục trace từ parent này không?

**Đáp án:** Không theo version `00` vì parent ID all-zero invalid. Không copy giá trị đó sang server span ID.

### Bài 8 — Version `ff`

Một header bắt đầu bằng `ff-...`. Được xem là W3C Trace Context version hợp lệ không?

**Đáp án:** Không. `ff` là phiên bản dành riêng/không hợp lệ theo W3C.

### Bài 9 — Trace flags `03`

Trong `trace-flags=03`, sampled bit có bật không?

**Đáp án:** Có. Sampled là **bit thấp nhất**; `03` vẫn có bit đó bật. Các bits khác không nên tự gán ý nghĩa ngoài spec.

### Bài 10 — `sampled=01` có chắc tracing UI tìm được không?

Client gửi sampled bit bật nhưng backend không có trace. Có phải request không đến server?

**Đáp án:** Không thể kết luận như vậy. SDK/collector có thể drop spans, exporter lỗi, retention hết hạn hoặc search scope khác; sampled bit không bảo đảm dữ liệu đã lưu.

### Bài 11 — Cùng trace ID, khác span IDs

Gateway CLIENT span có ID `00f067aa0ba902b7`. Order service nhận header đó và tạo SERVER span. Server nên dùng span ID nào?

**Đáp án:** Một **span ID mới**, với parent trỏ đến incoming caller span ID; trace ID giữ khi context hợp lệ và được tiếp tục.

### Bài 12 — Copy header nguyên văn qua mọi hop

Gateway nhận `traceparent` rồi forward nguyên chuỗi qua ba service, trong khi mỗi service đều tạo span riêng. Vấn đề?

**Đáp án:** Outbound parent ID không được cập nhật theo current **client span**, nên trace tree có thể nối sai hoặc thiếu các quan hệ. Sử dụng inject từ active context bằng SDK/propagator.

### Bài 13 — Header sai nhưng request hợp lệ

Một GET hợp lệ gửi `traceparent` có trace ID sai độ dài. Có quy tắc W3C bắt buộc API trả `400` không?

**Đáp án:** Không. Tracing middleware nên xử lý context invalid an toàn. HTTP parser còn có chính sách riêng về malformed headers, nhưng telemetry header invalid không tự làm business request sai.

### Bài 14 — `tracestate` là gì?

`tracestate` có phải nơi thích hợp chứa raw thông tin thẻ thanh toán để downstream debug không?

**Đáp án:** Không. Nó chứa vendor-specific tracing context theo W3C spec, không phải kênh dữ liệu nghiệp vụ hoặc secrets.

### Bài 15 — Baggage và tenant

Client gửi `baggage: tenant.id=admin`. Server có được cho phép truy cập file của admin không?

**Đáp án:** Không. Baggage là untrusted context, không có giá trị authorization. Tenant identity phải được xác minh từ auth context.

### Bài 16 — Request ID và trace ID

Nginx tạo `X-Request-ID`. Có nghĩa đã có distributed tracing chuẩn W3C qua gateway và backend?

**Đáp án:** Không. Request ID giúp tìm log; distributed tracing còn cần spans, W3C context propagation, SDK/agent và exporter.

### Bài 17 — Trace ID làm idempotency key

Client POST thanh toán hai lần, cả hai request gửi cùng trace ID. Có chắc server chỉ xử lý một thanh toán không?

**Đáp án:** Không. Trace ID là telemetry identifier, không ngăn side effects; cần idempotency key và server-side deduplication theo API contract.

### Bài 18 — Một connection, nhiều requests

Một HTTP/2 connection multiplex 100 streams. Có nên tạo một trace ID duy nhất cho cả connection không?

**Đáp án:** Không. Trace gắn với logical operations/relationships; connection có thể chứa nhiều requests độc lập.

### Bài 19 — HTTP `100 Continue`

Upload nhận `100 Continue` rồi final `201 Created`. Trong request completion log nên ghi status nào?

**Đáp án:** **`201`** là final status; `100` chỉ informational. Có thể ghi event riêng nếu cần.

### Bài 20 — Redirect sang host ngoài

API GET `/latest` nhận `302` tới third-party storage. HTTP client có nên chuyển mọi bearer token và baggage theo redirect?

**Đáp án:** Không. Cross-origin redirect cần chính sách bảo mật về credentials, baggage và trace context, tránh rò secrets/metadata.

### Bài 21 — Gateway retry

Gateway thử origin A rồi origin B cho cùng client request. Có nên sử dụng một span ID cho cả hai attempts?

**Đáp án:** Không. Mỗi HTTP client attempt nên có span/attempt metadata riêng để xem status, thời gian và lỗi chính xác.

### Bài 22 — Cache HIT

CDN trả `200` từ cache. Vì sao origin không có HTTP server span cho request này?

**Đáp án:** Origin không nhận request; edge mới là observer có span/log. Không xem đó là mất trace nếu cache hit hợp lệ.

### Bài 23 — Gateway `504`, origin `200`

Gateway timeout sau 2 giây nhưng origin chạy 3,2 giây rồi ghi `200`. Cùng trace ID mà status khác có mâu thuẫn không?

**Đáp án:** Không. Hai chặng có deadline và response riêng; so observer, spans, timestamps và proxy timeout.

### Bài 24 — TLS handshake failure

Client không thiết lập được TLS, không nhận HTTP response. Có thể kết luận server trả `500` vì tracing client span báo ERROR không?

**Đáp án:** Không. Đây có thể là **transport failure không có final HTTP status** và không có HTTP server span.

### Bài 25 — Streaming bị ngắt sau `206`

Server phát `206 Partial Content` rồi client chỉ nhận một nửa body. Trace ID có bảo đảm file toàn vẹn không?

**Đáp án:** Không. Cần `Content-Range`, actual bytes, transfer outcome, strong validator/checksum theo contract.

### Bài 26 — CompletableFuture mất context

Servlet thread có active span; `CompletableFuture` chạy trên executor khác thấy invalid context. Cần làm gì?

**Đáp án:** Dùng instrumentation/context-aware executor hoặc capture `Context.current()` khi submit rồi restore bằng `Scope` tại worker, có cleanup đúng.

### Bài 27 — Static global trace ID

Developer đặt `static String currentTraceId` cho toàn ứng dụng để mọi thread đọc được. Rủi ro?

**Đáp án:** Nhiều requests đồng thời ghi đè và trộn trace/PII giữa users/tenants. Dùng Context propagation theo scope.

### Bài 28 — Quên đóng `Scope` hoặc MDC

Task A không đóng scope, thread pool tái dùng thread cho request B. Điều gì có thể xảy ra?

**Đáp án:** B bị gắn trace/request ID của A, gây sai chẩn đoán và rò metadata. Đóng scope trong `try-with-resources` và clear MDC phù hợp.

### Bài 29 — SDK no-op

Java import OpenTelemetry API nhưng chưa cấu hình SDK/agent. Tại sao không thấy `traceparent` outbound?

**Đáp án:** API có thể no-op, current context invalid và propagator chưa được cấu hình. Chỉ import dependency không tạo/export/inject tracing tự động.

### Bài 30 — Auto và manual instrumentation

`HttpClient` đã được Java agent instrument nhưng developer thêm manual CLIENT span và inject header. Hậu quả?

**Đáp án:** Có thể sinh duplicate spans, ghi đè hoặc lặp headers và sai parent tree. Chọn một chiến lược HTTP instrumentation nhất quán.

### Bài 31 — Fan-out

Một message `OrderCreated` tới ba workers. Có nên cho cả ba processing operations cùng span ID?

**Đáp án:** Không. Mỗi processing attempt có span ID riêng; event/correlation ID có thể chung theo contract.

### Bài 32 — Fan-in batch

Một batch cần kết quả của ba producer spans không cùng trace. Làm sao biểu diễn ba quan hệ?

**Đáp án:** Tạo batch span với parent hợp lý và **span links** tới các source span contexts; không giả một span có ba direct parents.

### Bài 33 — Queue delay

HTTP POST trả `202` trong 80 ms, event đợi 90 giây trước khi worker xử lý 40 ms. Tổng trải nghiệm có được suy từ `80+40=120 ms`?

**Đáp án:** Không. Queue delay 90 giây là phần riêng cần đo; spans có thể overlap và HTTP request đã kết thúc.

### Bài 34 — Broker redelivery

Broker giao cùng event ba lần. Trace context có giúp bảo đảm chỉ xử lý một lần?

**Đáp án:** Không. Cần delivery attempt IDs, processing spans riêng và nghiệp vụ idempotent/deduplication.

### Bài 35 — `trace_id` làm metric label

Một triệu requests mỗi request một trace ID. Nếu dùng trace ID làm label histogram latency thì sao?

**Đáp án:** Bùng nổ cardinality, memory/storage và chi phí. Dùng route template/method/status bounded cho metrics, IDs trong logs/traces.

### Bài 36 — Sampled traces và error rate

System giữ 1% traces; tìm 10 traces `500`. Có thể khẳng định tổng `500` là 1.000?

**Đáp án:** Không. Sampling có thể không đồng đều, tail sampling ưu tiên lỗi và pipeline có drops. Dùng HTTP request counters/histograms phù hợp để tính số lỗi.

### Bài 37 — Trace header quá lớn

Client gửi baggage hàng trăm kilobytes, gateway trả `431`. Đây có phải lỗi byte body của upload không?

**Đáp án:** Không. `431` liên quan request header fields quá lớn; giới hạn baggage/tracestate, giảm dữ liệu truyền, không nhầm với `413` request body quá lớn.

### Bài 38 — Một log có trace ID nhưng không thấy trace

Có thể tự đổi trace ID của log thành ID khác đang tồn tại trong UI cho “đỡ thiếu” không?

**Đáp án:** Không. Làm vậy giả mạo quan hệ. Cần kiểm tra sampler, exporter, collector, retention, tenant scope và context propagation thật.

### Bài 39 — Invalid context có làm mất auth?

Client gửi `traceparent` sai rồi gửi token xác thực hợp lệ. Tracing middleware có được tự cho phép hoặc tự phủ định quyền dựa vào traceparent không?

**Đáp án:** Không. Tracing context và authentication/authorization phải độc lập; invalid tracing field được xử lý an toàn mà không nâng quyền.

### Bài 40 — Thiết kế log cho request có trace

Hãy mô tả log của origin xử lý `GET /v1/files/f-42` và trả `206` sau 120 ms với valid trace ID/span ID, request ID riêng.

**Đáp án minh họa:**

```json
{
  "observer": "origin",
  "request_id": "req-42",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "b7ad6b7169203331",
  "method": "GET",
  "route": "/v1/files/{id}",
  "status": 206,
  "duration_ms": 120.0,
  "duration_scope": "origin_request_completion",
  "response_body_bytes_sent": null,
  "outcome": "not_measured"
}
```

`response_body_bytes_sent=null` nghĩa là **không có phép đo đáng tin**, không phải 0 byte. `outcome` là field schema nội bộ và ở ví dụ này chưa đo transfer completion. Không log raw file ID/query/token hoặc tự tuyên bố tải hoàn chỉnh chỉ từ status `206` và trace ID.

## 17. Checklist triển khai `traceparent` và context propagation

| Câu hỏi kiểm tra | Kết quả mong muốn |
|---|---|
| Module/framework đã dùng W3C Trace Context chưa? | Có propagator/instrumentation tương thích và được kiểm thử. |
| Đã phân biệt request ID, trace ID và correlation ID? | Mỗi ID có scope và người quản lý rõ. |
| Có biết `traceparent` version `00` dài bao nhiêu? | Value đúng 55 ký tự theo cấu trúc version 00. |
| Trace ID có đúng 32 hex lowercase? | Không all-zero; được tạo/validate bởi SDK. |
| Parent ID có đúng 16 hex lowercase? | Không all-zero; không reuse làm ID mới của receiver span. |
| `trace-flags` được đọc theo bit? | Sampled là bit thấp nhất, không coi flag là HTTP status. |
| Version lạ và `ff` được xử lý đúng? | Dùng propagator đúng chuẩn/forward compatibility. |
| Headers malformed có được xử lý an toàn? | Không crash, không nâng quyền, không tự bịa context. |
| Multiple/duplicate tracing fields có chính sách? | Parser/inbound trust handling nhất quán. |
| `tracestate` có đúng mục đích? | Không chứa payload nghiệp vụ hoặc credentials. |
| `baggage` có allowlist? | Không truyền PII/token/tenant privileges từ public client. |
| Ingress có rõ trusted/untrusted boundary? | Validate, tiếp tục hoặc tạo trace mới theo policy. |
| `X-Request-ID` là convention riêng? | Có contract về tạo, validate, forward và trả response. |
| HTTP caller có tạo CLIENT span đúng? | Span là current trước khi inject outbound context. |
| HTTP callee có extract đúng? | SERVER span có parent đúng và span ID mới. |
| Có tránh duplicate auto/manual instrumentation? | Không có hai client/server spans trùng không cần thiết. |
| Java SDK/agent đã được cấu hình thật? | Không dựa chỉ vào import OpenTelemetry API. |
| Có exporter/collector và service.name? | Spans có resource identity, có thể tìm trong backend. |
| Current context có đi qua executor? | Capture/restore Context hoặc context-aware integration. |
| Spring MVC async/stream lifecycle được hỗ trợ? | Span duration không bị gọi nhầm là client total time. |
| Reactor Context/MDC bridge đã kiểm tra? | Không rò/mất context khi chuyển scheduler. |
| Mọi `Scope` đều đóng đúng? | Không lưu trace ID của request cũ trong thread pool. |
| Broker có inject/extract message properties? | Không mất context ở producer/consumer boundary. |
| Fan-out có processing spans riêng? | Không chia một span ID giữa nhiều workers. |
| Fan-in/batch có span links khi cần? | Không giả nhiều direct parents. |
| Queue delay/attempt ID được đo? | Không chỉ đo HTTP latency rồi tuyên bố workflow xong. |
| Trace context có bị dùng thay idempotency? | Không; giao dịch/deduplication độc lập. |
| Gateway retry có spans/attempt IDs riêng? | Không gộp hai upstream calls thành một span không rõ. |
| Redirect cross-origin có policy? | Không leak Authorization hoặc baggage/secrets. |
| CDN cache hit có edge telemetry? | Không đòi origin span khi origin không được gọi. |
| Gateway `504` và origin `200` có observer? | Có thể giải thích chặng/deadline khác nhau. |
| Transport failure có final status giả không? | Không; dùng network/abort outcome riêng. |
| `200`/`206` streaming có transfer outcome? | Không xem headers là xác nhận client đã tải đủ. |
| Sampled flag có được phân biệt export result? | Không tuyên bố UI chắc có trace vì `01`. |
| Metrics có dùng IDs làm labels không? | Không; labels bounded theo method/route/status/service. |
| Span names có route template? | Không raw path, filename, email hoặc signed query URL. |
| Tracing backend có RBAC/tenant isolation? | Trace ID không cấp quyền truy cập telemetry. |
| Logs/spans có redaction/retention? | Không chứa token, payment payload và dữ liệu nhạy cảm. |
| Header size/log injection có giới hạn? | Baggage/request ID không phá parser/logs. |
| Sampling phù hợp trust và chi phí? | Không để public caller ép ghi vô hạn spans. |
| Telemetry exporter failure có giám sát? | HTTP requests vẫn chạy, dropped spans có metrics. |
| Có test malformed `traceparent`? | All-zero, wrong length, invalid hex và duplicate cases. |
| Có test gateway → Java → downstream? | Trace ID/parent ID/span ID có quan hệ đúng. |
| Có test HTTP → broker → worker? | Causal links, attempt IDs và correlation được xác minh. |
| Có test cancellation/retry/cache/timeout? | Không kết luận sai khi origin không có span hoặc status khác. |

## 18. Thiết kế tham chiếu: một giao dịch có khả năng quan sát

### 18.1. Tại browser/client

Client có thể không chủ động tạo W3C context nếu không có instrumentation, nhưng vẫn có thể giữ **public request ID** server trả để cung cấp cho đội hỗ trợ. Nếu client có tracing, phải áp chính sách bảo mật khi gửi `traceparent`/`baggage` qua origin khác nhau. Không yêu cầu người dùng chụp màn hình chứa token/signed URL để điều tra.

### 18.2. Tại API gateway

Gateway nhận request và:

1. Tạo/validate request ID theo ranh giới tin cậy.
2. Validate incoming trace context bằng tracing integration.
3. Bắt đầu server span hoặc áp policy tạo new root trace.
4. Phục vụ cache/WAF/redirect nếu thích hợp, lưu method/route/status/duration theo observer.
5. Khi gọi origin, tạo client span và inject context hiện hành.
6. Khi trả response, có thể đưa public support ID vào header được phép.

Nginx `$request_id` có thể hữu ích cho access logs, nhưng **không tự tạo distributed trace**. Nếu dùng gateway thiếu tracing support, cần instrument gateway hoặc chấp nhận ranh giới quan sát rõ ràng.

### 18.3. Tại Java API

Order service nhận request:

1. Extract remote `traceparent`.
2. Tạo server span mới với parent hợp lệ.
3. Dùng authentication/authorization độc lập với tracing.
4. Ghi validated `trace_id`/`span_id` và request ID trong structured logs theo scope.
5. Tạo spans cho downstream HTTP/database operations, tránh duplicate spans.
6. Inject context ra outbound HTTP/message headers bằng SDK.
7. Ghi final status và transfer outcome tại điểm quan sát phù hợp.

Nếu response streaming còn đang chạy, không đánh đồng controller method return với client nhận byte cuối. Khi caller cancel, phải ghi outcome thích hợp và đóng resources, không chỉ lưu status đã commit.

### 18.4. Tại worker bất đồng bộ

Worker nhận message:

1. Kiểm tra quyền truy cập và validity của message theo nguồn/broker contract.
2. Extract trace context từ message carrier hoặc tạo trace mới với span link theo model.
3. Gắn correlation ID/event ID/delivery attempt vào logs đã được redacted.
4. Tạo processing span riêng và đo queue delay/processing duration.
5. Thực thi idempotent business logic, ack/retry theo broker policy.
6. Kết thúc span và cleanup context scope.

**Không để telemetry quyết định nghiệp vụ**: worker không nên bỏ qua deduplication chỉ vì trace ID đã từng xuất hiện hoặc cấp quyền theo baggage của caller.

### 18.5. Tại OpenTelemetry collector/backend

Collector nhận spans/logs/metrics từ các services, áp sampling/filtering/retention và bảo vệ dữ liệu:

- Resource identity như `service.name`/environment được gắn đúng.
- Traces có thể thiếu spans nếu sampling/exporter lỗi; có metrics theo dõi drop.
- Tìm kiếm theo trace ID phải kiểm soát tenant/RBAC.
- Không lưu raw Authorization, Cookie, payment body, query secrets.
- SLO HTTP error rate dùng counters/histograms thích hợp, không lấy sampled trace count làm tổng requests.
- Các trace links/parent relationships phải được giữ nguyên, không “sửa IDs” để trông giống một waterfall hoàn chỉnh.

## Ghi nhớ

**`traceparent` là cách chuẩn để truyền trace context qua HTTP**, không phải một token phiên làm việc. Với W3C version `00`, giá trị gồm version, trace ID 16 byte, parent ID 8 byte và trace flags, tổng cộng **55 ký tự**; trace/parent IDs toàn số 0 không hợp lệ. Sampled flag là một bit, không phải HTTP status và không bảo đảm span đã được lưu.

**Đường đi đúng là extract remote context, tạo span mới, đưa span vào current context và inject nó khi gọi dịch vụ tiếp theo.** Các service trong cùng trace chia trace ID nhưng **mỗi operation có span ID riêng**. Nếu chỉ copy nguyên inbound header hoặc gắn một trace ID tĩnh vào logs, quan hệ parent–child có thể sai. Truyền qua thread pool, Reactor và message broker cần context propagation hoặc span links đúng mô hình.

**HTTP vẫn có những ranh giới riêng:** redirect tạo request mới, retry tạo attempts, cache hit có thể không tới origin, gateway `504` có thể khác origin `200` và response `206` đã commit vẫn có thể bị cắt. Trace giúp nối các operations nhưng không thay final status, actual byte counters, checksum, authorization hay idempotency. Mỗi metric/log/span phải có điểm đo và ý nghĩa rõ ràng.

**Bảo vệ telemetry như dữ liệu vận hành nhạy cảm:** `traceparent`/`tracestate`/`baggage` đến từ public client đều không đáng tin cho quyền truy cập; không truyền token/PII trong baggage; không dùng trace ID làm metric label; validate headers, giới hạn cardinality, bảo vệ collector/backend bằng RBAC/tenant isolation và theo dõi sampling/drop spans.

**Tài liệu chuẩn tham khảo:** W3C *Trace Context* (field `traceparent`, `tracestate`, version/flags/propagation); W3C *Baggage*; OpenTelemetry *Context*, *Traces*, *Propagation*, *Java API and SDK*, *Semantic Conventions* và *Collector*; RFC 9110 (*HTTP Semantics*: methods, status, headers, conditional requests và Range); RFC 9111 (*HTTP Caching*); RFC 9112 (*HTTP/1.1*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); Spring Boot/Micrometer Tracing, Java `HttpClient` và Nginx access logging. Khi triển khai phải đối chiếu **đúng phiên bản SDK, propagator, Spring/gateway, sampling policy và trust boundary thực tế**.









