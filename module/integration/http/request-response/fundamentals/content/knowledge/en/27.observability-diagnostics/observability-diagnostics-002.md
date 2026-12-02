# Mã yêu cầu (request ID), mã liên kết và truy vết phân tán

Một người dùng bấm **Thanh toán** trên website. Trình duyệt gửi một HTTP `POST` tới API gateway. Gateway chuyển request tới `order-service`; dịch vụ này gọi `payment-service`, truy vấn database, rồi phát sự kiện `OrderCreated` để `notification-service` gửi email. Hai phút sau, khách báo “đơn đã tạo nhưng không nhận được email”. Nếu các bản ghi chỉ có thời gian, đường dẫn và status, làm thế nào biết **những dòng log ở bốn hệ thống khác nhau thuộc cùng một hành trình**?

Đó là mục đích của **request ID**, **correlation ID** và **distributed tracing**. Request ID giúp tra cứu một request cụ thể; correlation ID giúp nhóm các hoạt động thuộc một quy trình; còn một **distributed trace** biểu diễn các bước và quan hệ nhân quả bằng **trace ID** và **span ID**. Tuy nhiên, ba nhóm ID này **không tự động cùng một giá trị**, cũng không phải token xác thực, và không bảo đảm có đủ logs/traces khi hệ thống áp sampling hoặc xảy ra lỗi trước khi nhận request.

Bài thuộc chương **Quan sát và chẩn đoán**, module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Module giúp hiểu hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; đồng thời thực hành phân tích cache, redirect, content negotiation và lỗi truyền tải. Trong phạm vi đó, bài này tập trung vào **định danh, truyền ngữ cảnh và dựng lại hành trình client–server** qua HTTP, proxy, dịch vụ và công việc bất đồng bộ, sử dụng logs, metrics và traces một cách đáng tin cậy.

Sau bài học, bạn có thể:

- Phân biệt request ID, correlation ID, trace ID, span ID, parent span ID và business ID.
- Đọc cấu trúc và kiểm tra hợp lệ một `traceparent` của W3C Trace Context.
- Giải thích `tracestate`, `baggage`, sampled flag và giới hạn tin cậy của context từ Internet.
- Thiết kế quy tắc tạo/tiếp nhận/truyền request ID tại gateway, giữa microservices và khi retry hoặc redirect.
- Vẽ trace tree, dùng parent–child và **span links** đúng với HTTP, hàng đợi, fan-out/fan-in và tác vụ nền.
- Gắn trace context vào HTTP request, logs và Spring/Java instrumentation mà không nhầm MDC với context propagation.
- Xử lý sampling, high cardinality, PII, log injection, header spoofing, timeouts, client disconnect và không có final HTTP status.
- Chẩn đoán các trường hợp gateway `504` nhưng origin `200`, nhiều retries, cache hit, lỗi sau khi response đã commit và mất dấu vết trong hàng đợi.

## 1. Bài toán quan sát một hành trình qua nhiều dịch vụ

Giả sử một lượt đặt hàng được thực hiện qua bốn thành phần:

```mermaid
sequenceDiagram
    participant B as Browser
    participant G as API Gateway
    participant O as Order Service
    participant P as Payment Service
    participant Q as Message Broker
    participant N as Notification Worker
    B->>G: POST /v1/orders
    G->>O: POST /internal/orders
    O->>P: POST /payments/authorize
    P-->>O: 200 authorization result
    O->>Q: Publish OrderCreated
    O-->>G: 201 Created
    G-->>B: 201 Created
    Q-->>N: Deliver OrderCreated
    N->>N: Send email / record outcome
```

Một người dùng thấy `201 Created`, nhưng email không đến. Những điểm cần tìm hiểu gồm:

1. Browser nhận response nào từ gateway và vào lúc nào?
2. Gateway có chuyển request tới đúng instance `order-service` không?
3. `order-service` có gọi `payment-service` bao nhiêu lần do retry?
4. Database transaction có thành công, event có được publish không?
5. Broker có nhận và chuyển message đến consumer không?
6. Worker có gửi email thành công hay bị retry, dead-letter hoặc timeout?

**Không có một HTTP request duy nhất đi xuyên suốt toàn bộ hành trình.** Có nhiều HTTP requests và cả message không phải HTTP. Request ID riêng của request từ browser tới gateway không nhất thiết xuất hiện trong giao dịch broker. Một correlation mechanism phải giúp liên kết **những công việc có quan hệ với nhau** mà không giả định tất cả luôn dùng cùng một loại ID.

### 1.1. Ví dụ log không có liên kết

```text
10:00:00.020 gateway  POST /v1/orders       201  143ms
10:00:00.071 order    POST /internal/orders  201  95ms
10:00:00.090 payment  POST /authorize        200  54ms
10:00:02.350 notify   email-send-failed     retryable
```

Những dòng này **chỉ cùng khoảng thời gian**, chưa chứng minh chúng thuộc một đơn hàng. Khi có 10.000 requests/s, việc ghép bằng timestamp, user ID và phỏng đoán rất dễ sai.

### 1.2. Ví dụ có mã liên kết và trace context

```text
gateway  request_id=gw-91 trace_id=4bf92f3577b34da6a3ce929d0e0e4736 span_id=00f067aa0ba902b7
order    request_id=ord-18 trace_id=4bf92f3577b34da6a3ce929d0e0e4736 span_id=b7ad6b7169203331
payment  request_id=pay-07 trace_id=4bf92f3577b34da6a3ce929d0e0e4736 span_id=6d3b8f9a22335f91
notify   event_id=evt-55 correlation_id=checkout-472 trace_id=4bf92f3577b34da6a3ce929d0e0e4736
```

Đây là **dữ liệu minh họa**. Các `span_id` đã chọn có cú pháp 16 chữ số hex, nhưng bảng không khẳng định quan hệ parent–child; muốn xem quan hệ phải có **parent context/links** được ghi đúng. Một số thiết kế bất đồng bộ có thể tạo **trace mới kèm span link** thay vì dùng lại một trace ID xuyên suốt.

### 1.3. Quy tắc đầu tiên: luôn ghi rõ ý nghĩa trường ID

Không đặt một field chung `id` rồi lần thì ghi request ID, lần thì order ID, lần khác thì trace ID. Nên dùng những tên rõ nghĩa, ví dụ `request_id`, `correlation_id`, `trace_id`, `span_id`, `order_id`. Việc cùng tồn tại không phải dư thừa khi chúng đại diện cho **những phạm vi khác nhau**.

## 2. Sáu loại định danh thường gặp

| Tên | Phạm vi sử dụng | Ai tạo/quản lý? | Có thể tồn tại qua nhiều requests? |
|---|---|---|---|
| **Request ID** | Một HTTP request hoặc một bước xử lý request theo policy. | Edge, proxy hoặc HTTP server. | Có thể được truyền tiếp cho cùng logical request; nhưng không mặc nhiên là global trace ID. |
| **Correlation ID** | Một workflow, giao dịch, interaction hoặc nhóm công việc theo contract. | Ứng dụng hoặc ingress được tin cậy. | Có, kể cả qua HTTP và message queue. |
| **Trace ID** | Một distributed trace gồm nhiều spans. | Tracing SDK/instrumentation theo quy tắc W3C. | Có qua nhiều hops; đôi khi trace mới dùng links. |
| **Span ID** | Một công việc/span riêng lẻ trong trace. | Tracing SDK. | Không nên dùng làm ID của toàn workflow. |
| **Parent span ID** | Quan hệ cha của một span trong một trace. | Lấy từ propagated context khi span được tạo. | Phản ánh quan hệ của từng span, không là request ID. |
| **Business/resource ID** | Đơn hàng, file, thanh toán, event hoặc user. | Domain/database. | Có vòng đời nghiệp vụ riêng; có thể nhạy cảm. |

### 2.1. Request ID: tìm đúng một lượt HTTP

Ví dụ:

```text
request_id=gw-20261129-9d8a
method=POST
route=/v1/orders
status=201
duration_ms=143
```

Một gateway có thể sinh request ID khi nhận request và thêm ID vào response để đội hỗ trợ tìm log tương ứng. Nhưng **tên header và format ID không được HTTP chuẩn hóa chung**: `X-Request-ID` phổ biến nhưng là convention, không phải quy tắc bắt buộc của RFC 9110.

Request ID có thể được **copy** tới upstream để tra cứu xuyên các tầng, hoặc từng service tạo **local request ID** và ghi thêm inbound/cross-service ID. Không được tự khẳng định hai local request IDs có cùng giá trị nếu các service không có contract truyền chung.

### 2.2. Correlation ID: nối một workflow

Ví dụ một checkout có các bước API, retry và email:

```text
correlation_id=checkout-472
request_id=gw-91
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
```

Sau khi trả `201`, hệ thống vẫn có thể xử lý notification vài phút. `correlation_id` giúp nhóm các bước thuộc cùng checkout. Phạm vi của correlation ID phải được ứng dụng **định nghĩa rõ**: một click, một order attempt, một order bất biến hay một batch. Hai đơn hàng khác nhau không nên vô tình được coi là một đơn chỉ vì chúng thuộc cùng user.

### 2.3. Trace ID: định danh một distributed trace

Theo W3C Trace Context, `trace-id` dạng version `00` có **16 byte**, biểu diễn bằng **32 ký tự hex lowercase** trong header `traceparent`; toàn giá trị **0** không hợp lệ.

`trace_id` giúp tìm những spans cùng trace, nhưng **không bảo đảm mọi hop đều có span**: một service có thể chưa instrumentation, context có thể mất ở async boundary, trace có thể bị sampling hoặc một hệ thống ngoài không hỗ trợ protocol.

### 2.4. Span ID: công việc riêng và quan hệ nhân quả

`span-id` trong `traceparent` version `00` dài **8 byte**, biểu diễn **16 hex lowercase**, không được toàn số 0. Mỗi span biểu diễn một công việc như:

- HTTP server xử lý `POST /v1/orders`.
- HTTP client gọi `payment-service`.
- Database query.
- Broker publish message.
- Worker process message.

Một trace có nhiều span IDs. **Không dùng span ID như tên của toàn request chain**, vì mỗi hop/span có ID khác nhau.

### 2.5. Business ID không đồng nghĩa correlation ID

`order_id=ord-12345` có thể được chia sẻ giữa nhiều interactions: tạo đơn, hủy đơn, hoàn tiền, tra cứu trạng thái. Nó giúp tìm bản ghi nghiệp vụ, nhưng có thể nhạy cảm và không phải khóa tự nhiên cho từng trace.

Không dùng user ID, email hoặc order ID làm `trace_id`; ngoài vấn đề format, nó gây **theo dõi dài hạn ngoài mục đích** và rò rỉ PII qua telemetry.

### 2.6. Có thể dùng một ID cho nhiều vai trò không?

Ứng dụng nhỏ có thể dùng một mã được tạo tại ingress như `correlation_id` để tìm logs của một HTTP request. Nhưng khi mở rộng thành nhiều retries, async jobs và traces, nên **tách ngữ nghĩa**. Dùng cùng chuỗi không khiến request ID tự trở thành W3C trace ID hợp lệ; W3C yêu cầu format, uniqueness và context processing cụ thể.

## 3. Bản ghi HTTP có ID như thế nào?

Ví dụ JSON log của một HTTP request đã hoàn tất tại gateway:

```json
{
  "timestamp": "2026-11-29T10:10:00.143Z",
  "observer": "api-gateway",
  "event": "http.request.completed",
  "request_id": "gw-91",
  "correlation_id": "checkout-472",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "method": "POST",
  "route": "/v1/orders",
  "status": 201,
  "duration_ms": 143.1,
  "request_body_bytes_received": 512,
  "response_body_bytes_sent": 180,
  "outcome": "complete"
}
```

Đây là **schema do ứng dụng định nghĩa**, không phải JSON chuẩn của HTTP hay format bắt buộc của OpenTelemetry. Những byte counts trong ví dụ giả định đã được đo **thực sự** tại chặng quan sát; `Content-Length` không được dùng làm tên thay thế cho byte thực gửi/nhận. Status phải là final status **được chặng đó quan sát**, không chỉ giá trị controller định trả.

### 3.1. Vì sao cần cả `observer` và `request_id`?

Một request đi qua gateway và origin có thể được ghi thành hai sự kiện:

```text
gateway request_id=gw-91 status=504 duration_ms=2000
origin  request_id=api-56 status=200 duration_ms=3200
```

Nếu gateway timeout sau 2 giây nhưng origin vẫn xử lý tới 3,2 giây, hai dòng có thể cùng đúng. Nếu có propagated trace context hoặc correlation ID phù hợp, bạn có thể nhận ra chúng thuộc cùng một luồng xử lý thay vì khẳng định “status ghi sai”.

### 3.2. Không nhất thiết có trace ID trong mọi log

Một health check, request bị WAF chặn trước tracing middleware hoặc ứng dụng chưa cấu hình instrumentation có thể **không có trace context hợp lệ**. Khi đó:

```json
{
  "request_id": "gw-92",
  "trace_id": null,
  "span_id": null,
  "outcome": "blocked_before_origin"
}
```

`null` là **chưa có giá trị hữu dụng**, không phải chuỗi toàn số 0 (trace ID toàn 0 là không hợp lệ). Không tự chế trace ID từ một request ID không đúng format chỉ để “điền đủ cột”.

### 3.3. Không cần log body để liên kết request

Để truy vết, thường chỉ cần ID, method, route template, status, duration, byte count có điểm đo, outcome và error type đã chuẩn hóa. Không cần dump `Authorization`, `Cookie`, raw query, payment data hoặc file bytes vào log. Việc gắn ID nhất quán **giảm nhu cầu tìm kiếm theo PII**.

## 4. W3C `traceparent`: cấu trúc và kiểm tra hợp lệ

`traceparent` là HTTP field thuộc **W3C Trace Context**, được dùng rộng rãi để truyền trace context giữa các dịch vụ/HTTP clients. Cú pháp cho version `00` có dạng:

```text
traceparent: 00-<trace-id>-<parent-id>-<trace-flags>
```

Trong đó:

| Thành phần | Độ dài | Ví dụ | Ý nghĩa |
|---|---:|---|---|
| `version` | 2 hex | `00` | Phiên bản cú pháp Trace Context. |
| `trace-id` | 32 hex | `4bf92f3577b34da6a3ce929d0e0e4736` | Trace ID 16 byte, không all-zero. |
| `parent-id` | 16 hex | `00f067aa0ba902b7` | Span ID của caller đã inject context, không all-zero. |
| `trace-flags` | 2 hex | `01` | Bit flags, trong đó sampled flag thường dùng bit thấp nhất. |

### 4.1. Ví dụ header hợp lệ

```http
GET /v1/orders/123 HTTP/1.1
Host: api.example.test
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

```

Đối với version `00`, `traceparent` gồm **55 ký tự** giá trị tính cả dấu gạch nối:

```text
2 (version) + 1 + 32 (trace-id) + 1 + 16 (parent-id) + 1 + 2 (flags) = 55
```

Khi nhận header, server cần dùng **parser của thư viện tracing**: kiểm tra version, độ dài, hex, trace ID/parent ID khác 0 và xử lý forward compatibility. Đừng tự dùng `split("-")` rồi nhận mọi chuỗi không hợp lệ là context đáng tin.

### 4.2. `parent-id` không có nghĩa receiver giữ nguyên span ID

Request trên mang `parent-id` của span phía caller. Khi service nhận request và tạo **server span mới**, span mới thường có:

- **Cùng trace ID** nếu context được tiếp tục.
- **Span ID mới** do SDK sinh.
- **Parent span ID** chỉ tới span context nhận được.

Vì vậy một span `order-service` không nên có cùng span ID với client span `gateway`. **Giữ trace ID qua propagation; tạo span ID cho từng span.**

### 4.3. `trace-flags` và sampled bit

Ví dụ:

```text
trace-flags=01  -> bit sampled được bật
trace-flags=00  -> bit sampled không được bật
```

Bit sampled **không bảo đảm** hệ thống đã lưu một trace hoàn chỉnh hay mọi log tương ứng. Các sampler/collector có thể quyết định khác nhau theo policy; một số pipeline còn drop spans khi quá tải. Đây cũng không phải field biểu thị success/failure của HTTP status.

Các bits không nhận diện trong flags không nên bị ứng dụng gán nghĩa tùy ý; dùng propagator/SDK đúng version để xử lý.

### 4.4. Ví dụ không hợp lệ thường gặp

```text
traceparent: 00-00000000000000000000000000000000-00f067aa0ba902b7-01
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-0000000000000000-01
traceparent: 00-not-a-trace-id-00f067aa0ba902b7-01
```

- Dòng 1: trace ID all-zero.
- Dòng 2: parent ID all-zero.
- Dòng 3: trace ID sai độ dài/sai hex.

Chúng là các ví dụ để **từ chối hoặc bỏ qua context không hợp lệ**, không phải lý do tự động từ chối toàn HTTP request với `400`. Policy xử lý trace headers malformed nên tách khỏi validation nghiệp vụ để tránh biến telemetry thành điểm gây gián đoạn dịch vụ.

### 4.5. `traceparent` không phải bí mật xác thực

`traceparent` giúp liên kết spans, **không là bearer token, signature hay authorization proof**. Người gửi trên Internet có thể chọn trace ID bất kỳ, kể cả cố ý trùng một trace đã biết; vì vậy dữ liệu đầu vào phải bị coi **không đáng tin** cho đến khi qua policy trust/validation.

Một trace ID đoán được **không cấp quyền đọc logs**. Hệ thống log/tracing phải thực thi RBAC, tenant isolation và retention riêng.

## 5. `tracestate` và `baggage`: hai trường khác mục đích

W3C Trace Context định nghĩa `traceparent` và `tracestate`. W3C Baggage là một specification liên quan nhưng **khác**, dùng `baggage` để lan truyền key/value context. Không gộp chúng thành “một header trace” rồi copy tùy ý.

### 5.1. `tracestate` phục vụ nhà cung cấp tracing

Ví dụ mang tính minh họa về cú pháp:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor1=opaque-value,vendor2=other-value
```

`tracestate` cho phép các tracing systems/nhà cung cấp trao đổi context riêng trong giới hạn của chuẩn. Nó **không dùng để gửi dữ liệu nghiệp vụ tùy ý**, không là kênh secrets và không cấp quyền. Thứ tự, cú pháp keys/values, giới hạn số entries/bytes và cập nhật qua hops phải tuân W3C Trace Context, tốt nhất được SDK xử lý.

Một hệ thống chỉ có `traceparent` vẫn có thể truyền trace context; không phải mọi request đều bắt buộc có `tracestate`.

### 5.2. `baggage` dùng context lan truyền liên dịch vụ

Ví dụ:

```http
baggage: deployment.region=ap-southeast-1,feature.variant=beta
```

Đây là **dữ liệu minh họa không nhạy cảm**. Baggage có thể hữu ích nếu nhiều service cần một context field có phạm vi quy trình, nhưng nó không tự động trở thành span attribute hoặc log field; instrumentation cần cấu hình đọc và dùng giá trị phù hợp.

**Không đưa** bearer tokens, mật khẩu, thông tin thẻ, địa chỉ cá nhân, email hoặc file content vào `baggage`. Vì baggage được lan truyền qua hops, một field nhạy cảm có thể theo request tới hệ thống/nhà cung cấp bên ngoài.

### 5.3. Baggage có thể bị giả mạo

Client public có thể gửi:

```http
baggage: tenant.id=admin,plan=enterprise
```

Server **không được sử dụng** những giá trị này để quyết định authorization, billing tier hoặc tenant identity. Nếu cần business context tin cậy, hãy xác minh từ authentication/database rồi tạo internal context, không nâng quyền dựa trên baggage của caller.

### 5.4. Giới hạn byte/header và chi phí truyền

Headers dài thêm chi phí network, logging và parser. `tracestate` và `baggage` có giới hạn theo specification/SDK; proxy cũng có **header limits** có thể chặn request với `431 Request Header Fields Too Large` hoặc lỗi khác.

Nên dùng allowlist key, giới hạn kích thước, loại bỏ dữ liệu nhạy cảm và đo telemetry propagation failures. **Không dùng baggage để chuyển object lớn hay debug payload**.

### 5.5. Không phải mọi header “trace” đều có cùng chuẩn

Trong hệ thống cũ có thể gặp B3, Jaeger hoặc vendor-specific headers. Nếu một upstream dùng B3 còn downstream chỉ hiểu W3C Trace Context, trace có thể bị chia. Chọn propagator tương thích ở các thành phần theo **kế hoạch migration**, không phát nhiều format mâu thuẫn rồi hy vọng SDK tự biết giá trị nào đúng. Nếu hỗ trợ nhiều propagators, cần policy **thứ tự/trust, chuẩn truyền ra ngoài và xử lý duplicate** nhất quán.

## 6. Tạo và quản lý request ID ở ingress

Một `X-Request-ID` là convention phổ biến nhưng **không có luật HTTP chung bắt buộc mọi server hoặc proxy phải sử dụng**. Vì vậy hệ thống cần quyết định rõ **điểm tạo ID, format, độ dài, nguồn tin cậy, cách lan truyền và cách trả lại cho client**.

### 6.1. Chính sách ingress thường hữu ích

Một chính sách triển khai có thể là:

1. Gateway nhận HTTP request từ Internet.
2. Kiểm tra `X-Request-ID` bên ngoài nếu được phép sử dụng; giới hạn độ dài, ký tự và cú pháp.
3. Tạo **request ID nội bộ mới** đủ khó trùng, ví dụ UUID random, hoặc dùng ID đã được xác thực qua upstream đáng tin.
4. Ghi external ID trong field riêng **chỉ sau validation**, nếu cần đối chiếu với client.
5. Truyền **trusted internal request ID** tới các service dưới một header nội bộ theo contract.
6. Trả **public support ID** thích hợp trong response để người dùng cung cấp khi liên hệ hỗ trợ.
7. Không dùng bất kỳ ID nào làm credential hay khóa phân quyền.

Không nhất thiết phải tạo **một ID mới ở mọi hop**: đôi khi nên giữ propagated request ID để tra cứu; đôi khi cần thêm `local_request_id` để phân biệt retries/attempts. Phải đặt tên và định nghĩa rõ thay vì ghi đè cùng một field.

### 6.2. Ví dụ request/response theo convention

Request từ client:

```http
GET /v1/files/f-42/metadata HTTP/1.1
Host: api.example.test
X-Request-ID: client-generated-a17

```

Gateway tạo ID nội bộ và phản hồi:

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Request-ID: 8c1539d9-4819-423d-a7f4-f9d61f5b8a10

{"size":1000}
```

Đây là **contract giả định** do gateway cung cấp. Không có quy tắc RFC bắt buộc response phải có `X-Request-ID`, hoặc buộc nó giống giá trị client ban đầu. Nếu muốn trả một public ID, cần bảo đảm nó không tiết lộ tenant hoặc ID database nhạy cảm.

### 6.3. Chọn format có tính ngẫu nhiên và bounded

Một UUID phiên bản 4 được sinh bằng bộ tạo ngẫu nhiên phù hợp thường là lựa chọn đơn giản cho internal request ID:

```java
import java.util.UUID;

String requestId = UUID.randomUUID().toString();
```

Nó không làm request ID thành *bí mật*. Cần tránh giá trị dễ trùng như **thời gian epoch giây cộng số đếm local** khi có nhiều instances, hoặc lấy `userId`/`orderId` làm request ID. Nếu chọn ULID/UUIDv7 phục vụ tính thứ tự, cần xem chính sách entropy, timestamp leakage, clock skew và khả năng collision của thư viện.

### 6.4. Tránh header injection và ID quá dài

Một attacker có thể gửi `X-Request-ID` chứa chuỗi rất dài, newline, Unicode lạ hoặc giá trị có chủ ý để phá parser/log. Gateway nên:

- Giới hạn số byte và tập ký tự được chấp nhận;
- Xử lý duplicate/empty headers theo policy;
- Không đưa raw input chưa escaped vào log text;
- Không dùng header đó làm file path hoặc database key;
- Không gắn request ID làm metric label;
- Tạo trusted ID nội bộ thay vì tin header công khai một cách mù quáng.

### 6.5. Request ID không phải idempotency key

Giả sử client gửi `POST /v1/payments` rồi mất response. Một `X-Request-ID` chỉ giúp tra cứu request; **không tự bảo đảm retry sẽ không tạo hai payment**. Cơ chế idempotency thường dùng **idempotency key** có contract và lưu trạng thái riêng, scope theo principal/operation/payload theo thiết kế.

| ID | Mục tiêu | Có tự ngăn xử lý trùng? |
|---|---|---|
| Request ID | Tra cứu HTTP request. | Không. |
| Trace ID | Liên kết spans. | Không. |
| Correlation ID | Nhóm workflow. | Không. |
| Idempotency key | Dedupe/replay an toàn theo API contract. | Có thể, **nếu server thực thi contract đúng**. |

Đừng dùng một giá trị ID cho mọi mục đích chỉ vì tất cả trông giống UUID.

## 7. Truyền ngữ cảnh qua HTTP: caller và callee thực sự làm gì?

Trace propagation có hai thao tác:

- **Inject**: phía caller lấy context hiện hành và mã hóa vào outbound carrier, thường là HTTP headers.
- **Extract**: phía callee đọc headers đúng chuẩn, tạo remote parent context để instrumentation có thể mở server span mới.

Truyền context **không đồng nghĩa** copy nguyên mọi header bên ngoài; trace propagation cần tuân standard, trust policy và cách công cụ tạo span IDs.

### 7.1. Nhìn vào một HTTP request

```http
POST /internal/orders HTTP/1.1
Host: order.internal.example.test
Content-Type: application/json
X-Request-ID: 8c1539d9-4819-423d-a7f4-f9d61f5b8a10
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

{"sku":"A-10","quantity":1}
```

Trong ví dụ:

1. `X-Request-ID` được truyền theo **policy của ứng dụng**.
2. `traceparent` dùng W3C chuẩn để nối trace.
3. Request body JSON là dữ liệu nghiệp vụ, không phải nơi bắt buộc truyền trace context.
4. Service vẫn phải **xác thực và phân quyền** caller, dù trace context trông hợp lệ.

### 7.2. Caller span và callee span không cùng ID

Ví dụ trace tree:

```text
trace_id = 4bf92f3577b34da6a3ce929d0e0e4736

gateway SERVER span           id=0101010101010101
└── order HTTP CLIENT span     id=00f067aa0ba902b7
    └── order SERVER span      id=b7ad6b7169203331
        └── application span   id=5a8132ba9087f623
            └── payment CLIENT span id=6d3b8f9a22335f91
                └── payment SERVER span id=ad18bf2290ac7371
```

ID ở đây là các giá trị minh họa không all-zero. `traceparent` của outbound order request có thể chứa `parent-id=00f067aa0ba902b7`, là ID của **client span caller**, sau đó server span ở order-service là **child** với span ID mới. Cần hiểu trace tree này **không phải cây call stack chính xác theo thời gian**; spans có thể overlap, và các quan hệ khác có thể dùng links.

### 7.3. Server tạo span trước hay sau authentication?

Instrumentation HTTP server thường có thể tạo server span rất sớm, rồi authentication/filter/handler mới chạy. Điều này cho phép quan sát cả `401`/`403`/`404`, nhưng:

- Inbound trace context vẫn là untrusted input.
- Không gắn token/body/PII làm span attributes.
- Span không tự cấp quyền.
- Gateway có thể chặn request trước khi nó đến service, nên origin không có span.

Nếu WAF/nginx từ chối request ngay tại ingress, chỉ edge log/trace mới quan sát được hành vi đó.

### 7.4. Truyền qua HTTPS, HTTP/1.1, HTTP/2 và HTTP/3

Semantics của `traceparent`/`tracestate` là **HTTP fields** và áp dụng qua các phiên bản HTTP. Sự khác nhau:

| Lớp | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Header encoding trên wire | Text header fields. | Header blocks/HPACK. | Header blocks/QPACK. |
| `traceparent` | HTTP field bình thường. | HTTP field, thường lowercase trên wire. | HTTP field, lowercase theo quy tắc. |
| Phạm vi span | Logical request/client/server operation. | Tương tự. | Tương tự. |
| Transport errors | TCP/TLS hoặc framing lỗi. | Stream/connection reset. | QUIC stream/connection errors. |

**Một HTTP/2 DATA frame hoặc QUIC packet không tạo một trace ID mới.** Tracing quan sát hoạt động ở lớp HTTP/application, không đồng nhất trace spans với từng packet.

### 7.5. Khi upstream có deadline/timeouts

Nếu gateway timeout sau 2 giây nhưng origin còn đang xử lý request, trace có thể ghi các spans có durations khác nhau:

```text
gateway server span: ~2 s, final response 504
origin server span:  ~3 s, response intended/observed 200
```

Không coi gateway và origin mâu thuẫn chỉ vì chúng chia trace ID. Chúng đo các **hops/operations** có deadlines khác nhau. Ngoài correlation, cần log `observer`, `method`, `route`, `status` và duration scope ở mỗi chặng.

### 7.6. Truyền từ public internet tới private services

Một cách tổ chức có thể:

- **Tin request ID nội bộ** do trusted ingress tạo;
- Chấp nhận hoặc **khởi tạo trace mới** tại ranh giới public theo policy quan sát, chống tracing spam và tenant mixing;
- Chặn/allowlist baggage không đáng tin;
- Gắn authenticated tenant context **chỉ sau auth**, không tin key `tenant.id` từ baggage;
- Inject trace context của spans thực hiện internal calls;
- Không bao giờ propagate credentials sang host ngoài nếu không có chính sách explicit.

**Chấp nhận incoming `traceparent` không có nghĩa tin mọi thông tin trong nó.** Dù tiếp tục trace context bên ngoài, caller vẫn có thể chọn các IDs và flags; cần giới hạn sampling/telemetry cost ở phía server.

## 8. Retry, redirect, cache và kết nối: khi nào tạo ID mới?

Các cơ chế HTTP khiến một thao tác người dùng phát sinh **nhiều HTTP messages**. Thiết kế ID cần phù hợp với cả **logical operation** và **mỗi attempt**.

### 8.1. Retry do client

Ví dụ:

```text
User action: checkout-472
Attempt 1: POST /v1/orders -> connection reset, request_id=req-1
Attempt 2: POST /v1/orders -> 201 Created, request_id=req-2
```

Hai attempts nên **phân biệt request IDs** để biết request nào đã đến server; một `correlation_id=checkout-472` có thể giúp nhóm chúng. Tùy tracing policy, mỗi attempt có thể là span con dưới một logical operation span, hoặc có trace riêng liên kết qua correlation ID.

**Không đồng nhất retry với idempotency**: POST có thể đã commit trước khi response bị mất, nên cần idempotency contract riêng để tránh tạo hai đơn.

### 8.2. Retry bên trong gateway

```text
Browser -> gateway 1 request
Gateway -> origin A  attempt=1 timeout
Gateway -> origin B  attempt=2 success
Gateway -> browser   final 200
```

Gateway có thể giữ cùng inbound request ID cho cả interaction nhưng cần `attempt_number`/`upstream_attempt_id` riêng trong logs/traces. Một tracing implementation có thể tạo **mỗi HTTP client attempt một span**; không đặt cả hai attempts vào cùng span ID và ghi đè duration/status.

Retry trên những phương thức có side effects phải tuân HTTP semantics và API contract. Không tự động retry mọi POST chỉ vì có trace ID.

### 8.3. Redirect tạo HTTP request mới

```text
GET /downloads/latest  -> 302 Location: /downloads/v8
GET /downloads/v8      -> 200
```

Đây là hai requests theo ngữ nghĩa HTTP. Client hoặc proxy có thể tạo request ID mới cho lượt redirect; logical correlation ID có thể duy trì. W3C trace có thể mô hình hóa nhiều client spans hoặc trace mới tùy instrumentation và policy, không thể lấy một `302` làm chứng cứ client đã nhận file cuối.

Nếu redirect **sang origin ngoài**, không chuyển `Authorization` hoặc baggage chứa secrets theo mặc định. Trace context cũng cần outbound propagation policy phù hợp để tránh lộ nội bộ hoặc nối trace ngoài ý muốn.

### 8.4. Cache hit có thể không tạo origin span

```text
client -> CDN -> 200 cache HIT
origin-service: không nhận request
```

Gateway/CDN vẫn có thể tạo request ID/log, nhưng origin không thể có HTTP server span cho request **không hề tới**. Đừng gọi trace “bị mất” chỉ vì không thấy span origin trong cache hit hợp lệ. Ghi `cache_outcome=hit` ở edge nếu có và xác minh nguồn response.

### 8.5. Keep-alive connection không đồng nhất với request ID

HTTP/1.1 keep-alive hoặc HTTP/2 multiplexing cho phép nhiều requests dùng chung một TCP/QUIC connection. **Không dùng connection ID làm request ID.** Một HTTP/2 connection có thể có nhiều streams đồng thời và nhiều traces độc lập; một request ID nên gắn với **request**, không gắn với socket.

### 8.6. Status `100 Continue` không kết thúc request

Một upload có thể nhận informational `100 Continue` rồi final `201 Created` hoặc `413 Content Too Large`. Đối với request summary, status chính cần là **final response**, không ghi `100` như kết quả cuối. Một span có thể chứa event cho `100` nếu có nhu cầu, nhưng hãy giữ mô hình status của HTTP chính xác.

## 9. Bất đồng bộ, message broker, fan-out và span links

Khi `order-service` phát một sự kiện, nó có thể trả HTTP `201` **trước khi** notification worker xử lý. Request từ browser đã hoàn tất nhưng workflow chưa hoàn tất. Nếu bỏ correlation context ở điểm publish/consume, các logs của worker rất khó liên kết với request ban đầu.

### 9.1. HTTP request và message không cùng semantics

Ví dụ:

```mermaid
sequenceDiagram
    participant U as User
    participant A as Order API
    participant Q as Broker
    participant N as Notification Worker
    U->>A: POST /v1/orders
    A->>Q: Publish OrderCreated + context
    A-->>U: 201 Created
    Note over A,U: HTTP request đã kết thúc
    Q-->>N: Deliver event sau 2 phút
    N->>N: Xử lý email, có thể retry
```

Không có HTTP response thứ hai quay lại browser sau hai phút, trừ khi ứng dụng cung cấp polling/WebSocket/notification mechanism riêng. Vì vậy:

- `request_id` của HTTP POST gắn với lượt POST.
- `event_id` gắn với bản ghi message cụ thể.
- `correlation_id` có thể gắn với checkout/order workflow.
- Trace context có thể được propagate từ producer sang consumer hoặc liên kết bằng **span link**.
- `delivery_attempt` cần phân biệt các lần broker redeliver cùng message.

### 9.2. Truyền context qua message headers/properties

Một producer có thể inject:

```text
message topic: orders.created
message id: evt-55
properties:
  correlation_id: checkout-472
  traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-cd11a142c4b38152-01
payload: {...business event...}
```

Đây là **contract minh họa**, không phải một định dạng Kafka/RabbitMQ chuẩn duy nhất. Hệ thống nhắn tin khác nhau có cấu trúc headers/properties khác nhau; thư viện tracing cần sử dụng propagator đúng với message carrier. Không đặt token, PII hoặc payload bí mật vào trace headers.

### 9.3. Consumer dùng parent hay link?

Hai mô hình đều có thể phù hợp tùy tính nhân quả và conventions:

**Parent–child:** một consumer processing span có remote parent trỏ về propagated producer context. Dùng khi một message processing được xem là bước tiếp theo của cùng một công việc phân tán và context được truyền đầy đủ.

**Span link:** consumer tạo span/trace riêng, rồi thêm link tới span context của event(s) đã khởi phát. Cách này hữu ích khi **batch**, xử lý delayed/asynchronous hoặc có nhiều nguồn nhân quả không thể biểu diễn bằng một parent duy nhất.

Không nên gắn một consumer span có **nhiều parents trực tiếp**. Mô hình span thông thường có tối đa một parent; nhiều quan hệ khác được biểu diễn qua **links**.

### 9.4. Fan-out: một event tạo nhiều consumer operations

```text
OrderCreated(evt-55)
├── inventory worker
├── notification worker
└── analytics worker
```

Mỗi consumer operation có span riêng và có thể dùng cùng correlation ID. Không chia sẻ **một span ID cho ba workers** chỉ vì chúng nhận cùng event. Nếu ba consumers được xử lý trên các traces khác nhau vì sampling/deadline/ownership, span links và business correlation vẫn giúp nối bối cảnh.

### 9.5. Fan-in: một job phụ thuộc nhiều messages

Một aggregation job có thể đợi ba partition results từ ba traces:

```text
source message A: trace_id=A
source message B: trace_id=B
source message C: trace_id=C
aggregation operation: trace_id=D
links: A, B, C
```

Các chuỗi A/B/C/D là **nhãn mô hình**, không phải trace IDs W3C hợp lệ. Việc dùng links cho phép diễn đạt **nhiều nguồn** mà không chọn một parent tùy ý rồi làm mất quan hệ còn lại.

### 9.6. Queue delay là một phép đo riêng

Một event publish lúc 10:00:00, consumer bắt đầu xử lý lúc 10:02:00. Nếu consumer span chỉ đo **50 ms xử lý**, người dùng vẫn có thể đợi hơn hai phút. Nên có timestamps/metrics cho:

- Publish/produce time;
- Broker enqueue/receive time;
- Queue latency/delay;
- Consumer processing duration;
- Delivery attempts, ack/retry/dead-letter outcomes.

Không cộng duration của mọi spans trực tiếp để ra workflow elapsed time: spans có thể overlap và nhiều consumers chạy song song.

### 9.7. Retry và dead-letter queues

Nếu worker fail và message được redeliver:

```text
event_id=evt-55
delivery_attempt=1 outcome=timeout
delivery_attempt=2 outcome=timeout
delivery_attempt=3 outcome=dead_lettered
correlation_id=checkout-472
```

Mỗi processing attempt là công việc khác, cần ID/span riêng để biết retry nào đã xảy ra. `event_id` vẫn có thể không đổi giữa các lần delivery. **Trace context không thay idempotency của consumer**: cùng message có thể được xử lý nhiều lần, phải thiết kế deduplication/transaction semantics theo broker và nghiệp vụ.

### 9.8. Không kéo dài trace vô hạn cho tác vụ nhiều ngày

Một workflow có thể tồn tại nhiều giờ hoặc nhiều ngày. Giữ **một trace khổng lồ** cho mọi hoạt động, retries và manual intervention có thể làm tăng chi phí, giới hạn retention và khó đọc timeline. Một lựa chọn thực tế là nhiều traces theo từng giai đoạn, liên kết bằng `correlation_id`/business metadata đã bảo vệ và span links khi phù hợp.

Việc chọn boundary nên dựa vào **mục tiêu chẩn đoán và lifecycle**, không phải quy tắc “mọi event cùng order bắt buộc cùng trace ID”.

## 10. Logs, spans, events, attributes và status không thay thế nhau

Một distributed trace có thể gồm nhiều spans; mỗi span có:

- Tên hoạt động, loại/kind, start/end timestamps, span context;
- Span attributes có kiểm soát;
- Span events (ví dụ exception);
- Span status theo tracing API;
- Parent hoặc links;
- Resource attributes (service name, version, environment...).

Logs bổ sung chi tiết của một thời điểm; metrics tóm tắt số lượng/phân phối trên nhiều requests. Dùng cả ba đúng vai trò.

### 10.1. Span kind trong HTTP

| Span kind | Thường dùng cho | Ví dụ |
|---|---|---|
| `SERVER` | Service nhận và xử lý request. | Order API xử lý `POST /v1/orders`. |
| `CLIENT` | Service gọi remote dependency. | Order gọi payment HTTP API. |
| `INTERNAL` | Công việc bên trong process. | Validate request, calculate totals. |
| `PRODUCER` | Publish/send message. | Gửi `OrderCreated` vào broker. |
| `CONSUMER` | Nhận/xử lý message. | Worker nhận `OrderCreated`. |

Một số instrumentation tạo spans khác nhau cho HTTP client/server và framework internals; không nên tự tạo một bản sao span server giống hệt nếu agent đã auto-instrument HTTP route.

### 10.2. Tên span và HTTP route template

Tốt:

```text
POST /v1/orders
GET /v1/files/{id}/download
```

Nguy hiểm:

```text
GET /v1/files/user-573/private-report.pdf?token=SECRET
```

Tên span dùng raw URL gây **high cardinality, PII và secrets trong telemetry**. Nên dùng route template/normalized operation name và đặt thông tin có kiểm soát vào attributes. `http.route` có thể vắng mặt nếu request bị chặn trước router hoặc không match; đừng thay bằng raw path vô hạn cho metrics.

### 10.3. Span status khác HTTP response status

HTTP status `404`, `429`, `503` là status code của response. OpenTelemetry span status có các trạng thái như **UNSET/OK/ERROR** theo API và semantic conventions, không phải các số HTTP. Việc mapping một `4xx` hay `5xx` thành span error có quy tắc theo instrumentation/version và ý nghĩa của client/server span.

**Không tự gắn ERROR cho mọi `4xx`** mà không xét context. Ví dụ API phục vụ 404 đúng vì object không tồn tại không nhất thiết là lỗi hạ tầng cần alert với cùng severity như một `503`.

### 10.4. Exception event không phải body log

Khi một operation lỗi:

```text
span.name=payment.authorize
span.status=ERROR
exception.type=TimeoutException
error.code=PAYMENT_UPSTREAM_TIMEOUT
```

Không đính toàn bộ request body, thẻ thanh toán, Authorization header hay raw SQL chứa PII để làm exception event. Lưu exception type/error code, retry attempt và metadata đã qua allowlist. Exception message đôi khi có URL/token; cần redaction trước khi export.

### 10.5. Đo duration với scope đúng

Span duration là khoảng start/end của **span đó**. Một HTTP server span ở origin có thể kết thúc trước hoặc sau một số hoạt động streaming tùy instrumentation. Một gateway span có thể bao gồm thời gian gửi body cho client, trong khi method handler chỉ chạy 30 ms. Đừng coi một trace waterfall luôn chính là timing browser nhìn thấy.

Để biết **client nhận đủ response**, cần điểm đo có thông tin transfer completion. `Content-Length` và HTTP status `200` chỉ là metadata/status; một client disconnect sau headers vẫn có thể làm download thất bại.

### 10.6. Service/resource attributes

Resource attributes như `service.name` và environment/deployment version giúp phân biệt spans của các service. Cần đặt tên service ổn định, không dùng pod UUID làm tên service; pod/instance identity có thể là một attribute được quản lý riêng.

Nếu cùng một HTTP path được xử lý bởi hai releases khác nhau, có thể phân tích traces theo deployment version, nhưng phải giới hạn attributes giá trị nhạy cảm và chi phí lưu trữ.

### 10.7. Correlation logs với trace IDs

Khi log trong scope của một active span, nên thêm `trace_id`, `span_id` vào structured log bằng instrumentation/MDC bridge thích hợp. Nhưng chỉ ghi `trace_id` nếu **span context hợp lệ**; `000...` cho mọi log khi chưa có tracer chỉ gây noise.

Một log không có trace ID **không nhất thiết bị lỗi nghiệp vụ**. Nó có thể đến từ background thread chưa có context, một request được chặn trước instrumentation hoặc hệ thống chưa cấu hình tracing. Hãy theo dõi tỷ lệ logs có trace context và điểm thiếu thay vì ép gắn ID giả.

## 11. Java + OpenTelemetry: lấy context, tạo span và truyền ra HTTP

OpenTelemetry Java cung cấp API để quản lý span context và propagators. Trong thực tế, **ưu tiên auto-instrumentation/agent hoặc framework integration phù hợp** cho HTTP server/client khi được hỗ trợ; manual tracing chỉ thêm ở những bước nghiệp vụ hoặc transport chưa có instrumentation.

### 11.1. Đọc trace ID/span ID hiện hành

Ví dụ Java 17+ với dependency OpenTelemetry API:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class TraceAwareLogger {
    private static final Logger LOG =
            LoggerFactory.getLogger(TraceAwareLogger.class);

    public static void logOperation(String operation) {
        SpanContext sc = Span.current().getSpanContext();

        if (sc.isValid()) {
            LOG.info("operation={} trace_id={} span_id={}",
                    operation, sc.getTraceId(), sc.getSpanId());
        } else {
            LOG.info("operation={} trace_context=absent", operation);
        }
    }
}
```

Ví dụ chỉ lấy **active SpanContext ở thread/scope đang chạy**. Nếu không có SDK/agent được cấu hình, OpenTelemetry API có thể hoạt động như no-op và `Span.current()` không có valid context. Đừng tự biến all-zero IDs thành trace hợp lệ. Code cũng không tự tạo HTTP server span; muốn active context phải có instrumentation hoặc một span được tạo/makeCurrent.

### 11.2. Tạo manual span cho thao tác nghiệp vụ

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class OrderTracing {
    private static final Tracer TRACER =
            GlobalOpenTelemetry.getTracer("example.order-service");

    public static void validateOrder() {
        Span span = TRACER.spanBuilder("order.validate")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();
        try (Scope scope = span.makeCurrent()) {
            // Giả định đây là logic validate thật.
            validateBusinessRules();
        } catch (RuntimeException ex) {
            span.recordException(ex);
            span.setStatus(StatusCode.ERROR);
            throw ex;
        } finally {
            span.end();
        }
    }

    private static void validateBusinessRules() {
        // Gọi domain validation service; không log PII vào span.
    }
}
```

Giải thích:

- `spanBuilder("order.validate")` tạo operation span với tên bounded.
- `setSpanKind(INTERNAL)` mô tả công việc nội bộ, **không** thay cho HTTP `SERVER` span mà agent/framework thường đã tạo.
- `makeCurrent()` kích hoạt context trong scope, giúp child operations thuộc parent phù hợp.
- `try (Scope scope...)` bảo đảm scope được đóng kể cả khi lỗi.
- `recordException` và `setStatus(ERROR)` mô tả lỗi của span.
- `span.end()` kết thúc span; nếu quên, timeline có thể thiếu/mở kéo dài.

Không chèn raw user ID, tên file private hoặc nội dung payment vào span name. Nếu operation lặp hàng triệu lần, nhiều manual spans cũng có chi phí; chỉ tạo spans cho các ranh giới hữu ích.

### 11.3. Inject context vào HTTP request thủ công

Khi HTTP client **chưa được auto-instrument**, một ví dụ dùng `HttpClient` (Java 11+) và OpenTelemetry API:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public final class ManualHttpPropagation {
    public static void callInventory() throws Exception {
        Tracer tracer = GlobalOpenTelemetry
                .getTracer("example.order-service");
        HttpClient client = HttpClient.newHttpClient();

        Span clientSpan = tracer.spanBuilder("GET inventory")
                .setSpanKind(SpanKind.CLIENT)
                .startSpan();
        try (Scope scope = clientSpan.makeCurrent()) {
            HttpRequest.Builder builder = HttpRequest.newBuilder(
                    URI.create("https://inventory.example.test/health"));

            GlobalOpenTelemetry.getPropagators()
                    .getTextMapPropagator()
                    .inject(Context.current(), builder,
                            (carrier, key, value) ->
                                    carrier.header(key, value));

            HttpRequest request = builder.GET().build();
            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());

            clientSpan.setAttribute(
                    "http.response.status_code", response.statusCode());
        } finally {
            clientSpan.end();
        }
    }
}
```

Đây là **ví dụ về cách inject từ current context**. Nó giả định `GlobalOpenTelemetry` đã được cấu hình với **SDK và W3C propagator**; nếu chỉ có no-op API/propagator, sẽ không tự phát `traceparent`. Nó cũng chưa bổ sung timeout, authentication, network retries, exception recording và status mapping.

**Không tự inject thêm nếu Java agent/framework đã auto-instrument HTTP client**: trộn manual và automatic instrumentation có thể tạo spans trùng hoặc headers propagation chồng chéo. Tốt nhất chọn một phương án có kiểm soát, rồi kiểm thử outbound `traceparent` trên traffic thật.

### 11.4. Extract ở phía server

Khi HTTP server được instrumentation đúng, SDK/agent thường:

1. Đọc `traceparent`/`tracestate` qua W3C propagator.
2. Validate context.
3. Tạo HTTP `SERVER` span mới với parent remote khi thích hợp.
4. Đưa span vào current context trong scope xử lý.
5. Ghi status/duration/attributes theo semantic conventions, kết thúc span đúng lifecycle.

Nếu tự viết middleware, phải dùng chính propagator đã cấu hình, quản lý scope và error/async boundaries. **Không** tạo server span bằng cách copy inbound span ID; đó sẽ làm mất cấu trúc parent–child.

### 11.5. Thread pool làm mất ThreadLocal context nếu không propagate

Ví dụ nguy hiểm:

```java
// Executor thread có thể không mang current trace context của caller.
executor.submit(() -> {
    TraceAwareLogger.logOperation("async-task");
});
```

Nếu runtime không có context-aware executor hoặc instrumentation tự động, trace ID trong async task có thể vắng mặt. Một cách thủ công:

```java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

Context captured = Context.current();
executor.submit(() -> {
    try (Scope scope = captured.makeCurrent()) {
        TraceAwareLogger.logOperation("async-task");
    }
});
```

`captured` là context đúng **tại thời điểm submit**. Scope phải đóng để không rò context sang công việc tiếp theo của thread pool. Nếu task đã bắt đầu **sau khi request kết thúc** nhưng cần biểu diễn một workflow mới, cân nhắc span mới hoặc span link theo causal model; không mặc định giữ server span của request sống vô hạn.

### 11.6. Reactor, CompletableFuture, virtual threads và context

Các mô hình bất đồng bộ có những cách truyền context khác nhau:

- `CompletableFuture` hoặc custom executors cần context propagation phù hợp.
- Reactor dùng **Reactor Context**; tracing integration có thể bridge với ThreadLocal/MDC, nhưng không được giả định mọi operator tự chuyển context.
- Java virtual threads không thay thế việc quản lý scope của trace/baggage qua task boundaries.
- Callback chạy sau khi HTTP response kết thúc có thể không còn active span context của request.

Chọn integration cho **đúng phiên bản Spring/Reactor/OTel/Micrometer** và test bằng một request gọi downstream trong async pipeline. Không sửa lỗi mất trace context bằng cách đặt một biến static global `currentTraceId` cho toàn service: điều đó sẽ trộn IDs giữa các requests đồng thời.

### 11.7. Trace ID trong exception log

Khi một exception xảy ra, có thể log:

```text
level=ERROR service=order-service
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
span_id=b7ad6b7169203331
error_type=PaymentTimeout
route=/v1/orders
status=503
```

Đừng ghi bearer token hoặc toàn payment request để “dễ debug”. Khi cần liên kết trace và log, giữ **chính xác trace ID/span ID đang active** ở thời điểm lỗi, không sinh một ID mới trong catch block.

## 12. Spring Boot, MDC và request ID trong logs

Trong Java ecosystem, **SLF4J MDC** lưu key/value context cho logging trong phạm vi thread (thực tế tùy logger implementation). Nó rất tiện để gắn `request_id` hoặc trace IDs vào log format, nhưng **MDC không tự truyền W3C trace context giữa HTTP services**.

### 12.1. Filter minh họa tạo request ID tại HTTP ingress

Ví dụ Spring Boot 3/Jakarta Servlet:

```java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.UUID;
import org.slf4j.MDC;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public final class RequestIdFilter extends OncePerRequestFilter {
    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        // Ví dụ cho ingress trực tiếp: không tin raw X-Request-ID bên ngoài.
        String requestId = UUID.randomUUID().toString();
        response.setHeader("X-Request-ID", requestId);

        MDC.put("request_id", requestId);
        try {
            chain.doFilter(request, response);
        } finally {
            MDC.remove("request_id");
        }
    }
}
```

Đây là **ví dụ minimal cho một synchronous servlet dispatch**, chưa phải giải pháp gateway đầy đủ:

- Nếu một **trusted gateway** đã cấp request ID, ứng dụng nên có contract để nhận/validate ID tin cậy thay vì tự tạo ID khác không liên kết.
- `OncePerRequestFilter` và dispatch loại `ASYNC`/`ERROR` cần cấu hình/kiểm thử để ID không thay bất ngờ giữa các lần dispatch.
- `MDC` trong thread hiện tại không mặc nhiên đi theo `@Async`, `CompletableFuture`, Reactor hoặc thread pool.
- `response.setHeader` có thể không còn tác dụng nếu response đã commit; đặt ID sớm giúp tăng khả năng header được gửi.
- Header `X-Request-ID` là convention, không phải một chức năng của tracing SDK.

### 12.2. Dùng MDC ở mức ngắn nhất có thể

`MDC.put` không có `finally remove` có thể làm **rò request_id** sang request kế tiếp khi thread pool tái sử dụng thread. Tạo MDC scope bằng `try/finally` hoặc cơ chế framework được hỗ trợ.

Không tự copy toàn MDC (có thể chứa secrets) vào job queue hoặc outbound HTTP header. Tracing context propagation và MDC logging enrichment là **hai bước khác nhau**, dù instrumentation có thể kết hợp.

### 12.3. Log pattern và structured logging

Một logging pattern minh họa:

```text
timestamp level service request_id trace_id span_id message
```

Trong Logback/SLF4J, MDC keys có thể được đưa vào pattern hoặc JSON encoder **nếu đã cấu hình**. Với OpenTelemetry/Micrometer tracing bridge, `traceId`/`spanId` có thể được log-enrich tự động; tên key thực tế có thể khác `trace_id`/`span_id` theo integration.

**Không giả định** cứ thêm `%X{traceId}` vào pattern là có giá trị: phải có tracing instrumentation, active context và bridge/encoder đúng. Và nếu một request không sampled, log có thể vẫn có valid trace ID nhưng backend tracing không lưu spans tương ứng.

### 12.4. Tracing tự động trong Spring Boot

Spring Boot/Micrometer Observation/Tracing và OpenTelemetry Java agent là các phương án phổ biến. Một số có thể tạo HTTP server/client spans, ghi response status, inject/extract context, đưa trace/span IDs vào MDC. Nhưng:

- Dependency và config không tự bật đầy đủ trong mọi ứng dụng.
- Tên metric/semantic conventions có thể đổi theo phiên bản.
- Không được chạy hai hệ instrumentation chồng lấp rồi mặc định kết quả đúng.
- Cần kiểm tra async/reactive context propagation.
- Cần bảo vệ Actuator/traces exporters và cấu hình sampling/privacy.

Với Spring MVC, phản hồi `StreamingResponseBody` hoặc `ResponseEntity<Resource>` có thể tiếp tục gửi body sau khi handler method return; **mốc kết thúc span HTTP** và log request completion cần được kiểm tra theo instrumentation cụ thể. Không dùng controller method duration làm bằng chứng client đã nhận đủ file.

### 12.5. Đặt `correlation_id` từ authenticated workflow

Một API có thể tạo correlation ID khi bắt đầu checkout và lưu trong bản ghi workflow/message metadata:

```json
{
  "workflowId": "checkout-472",
  "sourceRequestId": "gw-91",
  "sourceTraceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "eventType": "OrderCreated"
}
```

Đây là **schema nghiệp vụ minh họa**, không phải yêu cầu mọi event phải lưu raw trace ID mãi mãi. Retention, quyền truy cập, mức độ nhạy cảm và khối lượng lưu trữ cần được quyết định theo policy. Một correlation ID không nên được dùng làm session token hoặc khóa truy cập đơn hàng.

## 13. Nginx/gateway: request ID và trace propagation không tự giống nhau

Một reverse proxy có thể biết **ID của request tại proxy** nhưng không nhất thiết được cấu hình để tạo distributed tracing spans. Đừng coi có `$request_id` trong Nginx là đã có W3C `traceparent` xuyên toàn hệ thống.

### 13.1. Ví dụ Nginx tự tạo request ID

Đoạn cấu hình minh họa, đặt các directives đúng ngữ cảnh `http`, `server` và `location` của Nginx đang chạy:

```nginx
http {
    log_format http_access escape=json
      '{"time":"$time_iso8601",'
      '"request_id":"$request_id",'
      '"method":"$request_method",'
      '"path":"$uri",'
      '"status":$status,'
      '"request_time_s":$request_time,'
      '"upstream_time_raw":"$upstream_response_time"}';

    server {
        listen 8080;

        access_log /var/log/nginx/access.json http_access;

        location / {
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://application_upstream;
            add_header X-Request-ID $request_id always;
        }
    }
}
```

**Đây là mẫu, không phải config chạy nguyên xi**: `application_upstream` cần được định nghĩa phù hợp, proxy trust/TLS, timeouts, cache, redaction và health checks phải theo môi trường thật. Nếu config đã có `http` block, không lồng thêm một block mới. `$request_id` là biến của Nginx trong những phiên bản/build hỗ trợ; cần kiểm tra môi trường.

Trong ví dụ, Nginx:

- Ghi request ID vào access log.
- Gắn header `X-Request-ID` vào request gửi origin.
- Gắn ID vào response để client hỗ trợ tìm log, kể cả với response code lỗi khi directive `always` áp dụng.
- **Chưa hề tạo hoặc truyền W3C tracing spans chỉ bằng ba việc trên**.

### 13.2. Proxy có nên forward raw `traceparent` không?

Một proxy có thể chuyển headers HTTP theo cấu hình, nhưng giá trị `traceparent` đến từ caller public **không trở thành trusted** chỉ vì nó đi qua proxy. Nếu muốn gateway tạo span và lan truyền đúng parent context, nên sử dụng **OpenTelemetry integration/module hoặc service instrumentation có propagator rõ ràng**, kiểm tra:

1. Header có được parse/validate hay không?
2. Inbound context từ Internet được tiếp tục hay tạo trace mới?
3. Gateway có tạo span/child client span riêng không?
4. Outbound `traceparent` chứa span ID thực của caller span nào?
5. `tracestate`/`baggage` có được lọc theo policy không?
6. Proxy đã gửi logs/metrics/traces với resource identity đúng chưa?

**Không nên** tự sao chép header unvalidated bằng một directive rồi xem như đã hoàn tất phân tán tracing. Forwarding header có thể là một phần của setup, nhưng không thay instrumentation và trust policy.

### 13.3. Nginx `$request_id` không phải trace ID chuẩn

Ngay cả khi `$request_id` là chuỗi hex, không được tự lấy nó làm `trace-id` nếu không đáp ứng format/quality/policy của W3C và không có parent/span context. Một request ID có thể tồn tại cho mọi request ở gateway trong khi trace chỉ được sampled một phần hoặc chưa được instrumented.

### 13.4. Nginx `$uri` không phải Spring route template

`$uri=/v1/users/573/orders` là normalized URI path ở proxy, không tự biến thành `/v1/users/{userId}/orders`. Với metrics, ưu tiên template route từ Spring router hoặc mapping bounded được quản lý. Một `request_id` gắn vào metrics labels sẽ tạo cardinality cực lớn; nó phù hợp hơn với logs/traces.

### 13.5. Gateway status và origin status khác nhau

Ví dụ:

```text
nginx status=504 request_id=gw-91
spring status=200 request_id=gw-91
```

Nếu có cùng ID mà timings khác, hãy xem `$upstream_response_time`, `$request_time`, proxy timeout/retry và HTTP server spans. **Cùng ID không buộc cùng status**, vì mỗi chặng quan sát response khác nhau.

### 13.6. Edge có thể trả từ cache hoặc chặn trước Java

Trong cache hit, Spring không có request ID/span vì request không đến Java. Khi WAF chặn `403`/`413` trước origin, chỉ edge quan sát trực tiếp. Đừng bắt origin tạo log cho một request nó chưa từng nhận; dùng edge access logs/traces để lấp chỗ thiếu.

## 14. Sampling, cardinality, giới hạn tài nguyên của telemetry

Distributed tracing mang nhiều thông tin, nhưng lưu spans từ **100% requests ở mọi service** có thể quá đắt ở hệ thống lớn. Sampling quyết định những traces/spans nào được ghi nhận/xuất hoặc giữ lại.

### 14.1. Head sampling và tail sampling

| Chiến lược | Khi quyết định | Lợi ích | Hạn chế |
|---|---|---|---|
| **Head sampling** | Sớm, khi nhận/khởi tạo trace. | Giảm chi phí ngay ở SDK/producer; tương đối đơn giản. | Có thể bỏ lỡ lỗi xuất hiện sau đó, do chưa biết outcome. |
| **Parent-based sampling** | Theo sampled decision của parent kết hợp quy tắc root. | Hữu ích giữ sự nhất quán trong trace chain. | Không bảo đảm mọi service cùng cấu hình hoặc data được backend giữ. |
| **Tail sampling** | Sau khi collector/processor đã thấy một phần hoặc nhiều spans. | Có thể ưu tiên traces lỗi/chậm/hiếm. | Cần buffer dữ liệu và tính toán ở collector, có nguy cơ không có đủ spans khi traffic/failure cao. |

Không có chiến lược nào bảo đảm **mọi trace hoàn chỉnh**. Khi collector overload, process crash, network partition hoặc service không có instrumentation, trace có thể thiếu spans dù sampled flag được bật.

### 14.2. `trace-flags=01` không phải bảo đảm lưu trace

Header:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

cho biết sampled flag được bật theo context. Nó **không chứng minh** collector đã nhận đủ spans hay backend không drop trace. Khi user cung cấp trace ID nhưng UI không thấy trace, cần xem sampler, exporter queue, collector health và retention, không chỉ kết luận ID giả.

### 14.3. Trace sampling và log sampling khác nhau

Một request có thể:

- Có request ID trong access log;
- Có valid trace ID ở log;
- Nhưng trace **không được lưu** vì sampling;
- Vẫn được tính vào HTTP metrics count/duration nếu metric pipeline không bị sampling.

Do đó **không dùng số traces đã lưu để tính chính xác request rate hoặc 5xx rate** khi có sampling. Dùng metric counters/histograms phù hợp, và đánh dấu sample rate của logs nếu muốn ước lượng.

### 14.4. Metric labels phải bounded

Ví dụ đúng hướng:

```text
service.name="order-service"
http.request.method="POST"
http.route="/v1/orders"
http.response.status_code="201"
```

Ví dụ không nên dùng làm metric labels:

```text
request_id="gw-20261129-9d8a"
trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
user_id="573"
raw_url="/v1/orders/123?token=SECRET"
```

Vì gần như mỗi request có ID mới, gắn request/trace ID làm Prometheus label tạo gần như **một time series mới cho mỗi request**. Logs/traces mới là nơi tra cứu ID cá biệt, với giới hạn retention và quyền truy cập.

### 14.5. Span attributes cũng cần giới hạn

Tracer backend có thể index attributes; nếu thêm raw URL, filename, user email, SQL parameters hoặc event payload vào mọi span, sẽ tăng chi phí và rủi ro rò rỉ. Ưu tiên:

- `http.route` template;
- HTTP method/status đã được chuẩn hóa;
- `error.type`/error code danh sách bounded;
- Service/component/region được kiểm soát;
- Các tags nghiệp vụ tổng quát không chứa PII;
- Truncate/denylist các field có nguy cơ.

Đừng xem “vì traces không phải Prometheus” là lý do tự do gắn dữ liệu nhạy cảm.

### 14.6. Sampling phải phù hợp mục tiêu chẩn đoán

Nếu muốn điều tra `5xx` hiếm, có thể cân nhắc tail sampling ưu tiên errors hoặc head sampling theo policy đủ để lấy mẫu. Nhưng nếu trace context mất tại một broker, tail sampling **không thể tự dựng lại** span relationship chưa từng được propagate; cần sửa propagation trước.

Một tập traces bị sampling không thể dùng một mình để chứng minh toàn bộ error rate của service, dù các lỗi được giữ ưu tiên.

### 14.7. Telemetry pipeline cũng có lỗi

Theo dõi:

- Spans/logs dropped vì exporter queue đầy.
- Collector CPU/RAM/queue latency.
- Export failures/timeouts.
- Tỉ lệ request logs có valid trace ID.
- Tỉ lệ spans thiếu parent, orphan spans.
- Traces sampled nhưng không thấy downstream spans.
- Cardinality/ingestion cost và retention.

**Không tạo vòng lặp vô hạn** khi exporter lỗi: telemetry pipeline bị hỏng không nên làm HTTP request processing bị khóa hoặc OOM.

## 15. Bảo mật và quyền riêng tư khi truyền identifiers

ID dùng để liên kết log có thể trở thành một loại **metadata cho phép theo dõi hành vi**. Một chuỗi ID dù không chứa tên người vẫn có thể giúp liên kết các sự kiện của một khách hàng hoặc lộ hệ thống nội bộ khi xuất ra ngoài không kiểm soát.

### 15.1. Không sử dụng ID quan sát để cấp quyền

Ví dụ người gọi:

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
X-Request-ID: admin-case-01
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

```

Server phải xác thực principal và kiểm tra quyền xem file. **Biết request ID/trace ID không làm caller trở thành admin**, không cho phép bypass ACL, quota, rate limiting hoặc đọc file private.

Không dùng `baggage: tenant.id=admin` làm tenant identity. Tenant phải đến từ thông tin xác thực/authorization đã được xác minh, sau đó mới được gắn vào internal context một cách hạn chế.

### 15.2. Ranh giới trust: public client → gateway → internal services

| Ranh giới | Rủi ro | Chính sách hữu ích |
|---|---|---|
| Browser/public API | Client tự chọn trace/request IDs, sampled flag, baggage. | Validate format, giới hạn kích thước và sampling cost, quyết định chấp nhận/khởi tạo trace mới. |
| Gateway → internal API | ID bị thay/thiếu hoặc header conflict. | Trusted header contract, log observer/hop, inject context bằng SDK. |
| Internal API → third party | Leak trace metadata/baggage/credentials. | Cross-origin propagation policy, allowlist headers, loại bỏ secrets. |
| API → broker | Context/baggage bị bỏ hoặc chứa data nhạy cảm lâu dài. | Explicit message propagation, TTL/retention, chống giả context từ untrusted event. |
| Collector → observability backend | Logs/traces chứa PII hoặc quá nhiều dữ liệu. | Redaction trước export, TLS/RBAC/tenant separation/retention. |

Một trace đi qua nhiều tenants/khách hàng không nên vô tình được kết hợp vào cùng một UI scope chỉ vì caller có thể đặt lại trace ID. Dùng tenant isolation của backend, attributes nội bộ đã xác thực và access controls; đừng coi trace ID là bảo vệ phân vùng.

### 15.3. Không log raw secrets

Các trường cần tránh ở access logs/spans/baggage theo mặc định:

- `Authorization` và bearer/access tokens.
- `Cookie`/`Set-Cookie` hoặc session IDs.
- Query parameters chứa signed URLs/OAuth code.
- File names, paths hoặc object IDs private không được redacted.
- Passwords, payment card details, email, số điện thoại.
- Full request/response body, kể cả JSON chứa nội dung cá nhân.
- Exception messages hoặc SQL statements chứa raw input.

Thay bằng **route template, status, bounded error code, bytes, timing, request ID đã kiểm soát**. Redaction phải áp tại nguồn hoặc pipeline được tin cậy, không chỉ trông chờ dashboard che sau khi đã lưu thô.

### 15.4. Log injection và header value sanitation

`X-Request-ID` là dữ liệu client có thể kiểm soát. Nếu logger làm:

```text
request_id=<raw header value> status=200
```

thì giá trị chứa newline/control chars có thể làm giả dòng log. Hãy tạo ID nội bộ, validate/truncate external header, dùng structured JSON escaping và không tự nội suy dữ liệu chưa kiểm tra vào log pattern.

W3C propagator giúp parse trace headers theo format, nhưng **không xóa hết dữ liệu nhạy cảm khỏi baggage**. Phải review explicit baggage keys.

### 15.5. Theo dõi một người qua nhiều session là rủi ro quyền riêng tư

Một correlation ID quá lâu sống (ví dụ một ID cố định theo user suốt nhiều năm) có thể tạo khả năng theo dõi mọi thao tác của người đó. Nên định nghĩa **scope và TTL** theo interaction/workflow thực sự cần quan sát, không dùng business ID sống lâu làm correlation ID cho mọi hệ thống.

### 15.6. Trace IDs không phải khóa database duy nhất

Trace ID được tạo để quan sát, có thể đến từ caller hoặc nguồn độc lập. Không dùng trace ID như **primary key của nghiệp vụ**, **idempotency key** hoặc một khóa chống trùng mà không có contract xác minh riêng. Đối với dữ liệu thanh toán, cần transaction IDs và idempotency mechanism theo nghiệp vụ.

### 15.7. Quyền truy cập hệ thống observability

Một người có trace ID không nên truy cập được mọi log liên quan nếu họ không có quyền. Trace/log backends cần:

- Authentication, RBAC và multi-tenant isolation.
- Retention/erasure policy.
- Encryption in transit/at rest khi phù hợp.
- Audit việc truy cập logs/traces nhạy cảm.
- Giới hạn export sang vendors/regions theo chính sách.
- Cơ chế lọc field và bảo vệ khỏi log/data exfiltration.

Nếu response trả `X-Request-ID` cho khách hàng, ID đó nên được thiết kế **chỉ để hỗ trợ tra cứu có kiểm soát**, không như một bearer token mở trang nội bộ chứa PII.

## 16. Chẩn đoán khi trace bị đứt hoặc logs không khớp

### 16.1. Ma trận triệu chứng và nguyên nhân

| Hiện tượng | Nguyên nhân khả dĩ | Hướng kiểm tra |
|---|---|---|
| Gateway có request ID, origin không | CDN cache hit, WAF chặn, proxy không forward, route khác. | Edge access logs, cache status, proxy config. |
| Origin có trace ID khác gateway | Tracing ở một hop tạo trace mới, header bị mất hoặc không hợp lệ. | So outbound/inbound `traceparent`, propagator và trust policy. |
| Trace ID giống nhau nhưng spans không nối | Parent span ID sai, tự copy span ID, context chưa makeCurrent. | Kiểm tra parent context, SDK span tree và inject timing. |
| Span xuất hiện nhưng không có logs cùng trace ID | Logger không enrich context, MDC bridge chưa cấu hình hoặc logs không sample. | Kiểm tra active SpanContext, logging encoder, sampling. |
| Logs có trace ID nhưng UI không tìm thấy trace | Trace không sampled, collector/exporter drop, retention, tenant scope khác. | Sampler decision, collector health và search scope. |
| Async task mất trace ID | Thread pool/CompletableFuture/Reactor không propagate context. | Capture/restore context hoặc integration phù hợp. |
| Worker có event ID nhưng không có parent trace | Message headers không inject/extract hoặc policy tạo trace mới. | Producer/consumer instrumentation và span links. |
| Một event tạo nhiều processing spans | Broker redelivery hoặc fan-out. | Event ID, delivery attempt, consumer group. |
| Hai unrelated requests cùng correlation ID | Client tự chọn không validate hoặc scope ID quá rộng. | Chính sách ingress và lifecycle correlation ID. |
| Nhiều origin spans cho một client request | Gateway retry/upstream attempts. | Attempt IDs, client-span tree, retry logs. |
| Gateway `504` còn origin `200` | Deadline/buffering khác nhau. | Cùng trace/correlation, timestamps, durations, proxy status. |
| Client thấy `200` nhưng tải file bị ngắt | Headers đã commit trước stream reset. | Transfer outcome, bytes thực, client completeness/integrity. |
| `499` xuất hiện ở Nginx | Client đóng kết nối theo Nginx. | Client cancel, upstream duration, proxy error log. |
| Origin không có span cho request `403` | WAF chặn trước khi forward. | Edge/ingress telemetry; không phải origin bug mặc định. |
| Request ID trong response khác log | Gateway ghi đè header, nhiều proxy hops hoặc error response path. | Header injection/overwrite policy, observer. |
| Correlation ID bị copy sang tenant khác | Untrusted baggage/header hoặc scope quá rộng. | Auth context, tenant isolation và propagation policy. |
| Metric labels bùng nổ | Gắn trace/request ID hoặc raw path. | Label cardinality, route templates, denylist. |
| Collector overload | Sampling/queue/cost quá lớn. | Exporter dropped spans, CPU/RAM/backpressure. |
| Context xuyên redirect mất | Client đổi origin, chặn forward custom headers. | Redirect policy, final URL và instrumentation. |
| Chỉ nhìn thấy `trace-flags=01` nhưng không có trace | Flags không chứng minh backend đã lưu. | SDK/collector/exporter/retention. |

### 16.2. Quy trình debug trace thiếu qua HTTP

1. **Chọn một request cụ thể** bằng public request ID hoặc thời gian/route đã redacted.
2. Xác định chặng **client, CDN/WAF, gateway, origin, downstream** có nhận request không.
3. Đối chiếu `method`, `route`, `status`, `duration`, `observer`; không đòi mọi hop phải có status giống nhau.
4. Kiểm tra inbound `traceparent` có **đúng format và không all-zero** ở hop đầu được kiểm soát.
5. Kiểm tra outbound context injection của caller và inbound extraction của callee.
6. Xác nhận callee tạo **span ID mới**, parent trỏ về đúng caller context.
7. Nếu async, kiểm tra capture/restore Context và MDC, queue message metadata, producer/consumer spans hoặc links.
8. Xem sampled flag, sampler, exporter queue/drop counters, collector health, backend retention.
9. Kiểm tra request có bị retry, redirect hoặc được phục vụ từ cache không.
10. Kết luận dựa trên **điểm quan sát thật**, không điền giả IDs hoặc final status không hề tồn tại.

### 16.3. Tình huống A — `504` ở gateway, `200` ở order-service

```text
gateway: correlation_id=checkout-472 request_id=gw-91
         status=504 duration_ms=2000
origin:  correlation_id=checkout-472 request_id=ord-18
         status=200 duration_ms=3100
```

Đây là hai phép đo khác nhau. Gateway có thể timeout trước khi origin xong; origin vẫn xử lý và trả `200` tới kết nối upstream vốn đã hết hạn. Trace cho thấy thời gian từng hop; log giúp biết final status **mỗi hop quan sát**. Việc một backend log `200` không bảo đảm browser đã nhận một response `200`.

### 16.4. Tình huống B — tạo đơn thành công, email thất bại sau 10 phút

Trace của HTTP POST đã hoàn tất. Worker không có trace ID vì message queue không propagate context, nhưng event có:

```text
event_id=evt-55
correlation_id=checkout-472
business_outcome=email_retry_exhausted
```

Có thể tìm workflow qua correlation ID, sau đó bổ sung instrumentation producer/consumer và span links để lần sau có trace tốt hơn. Không cố tạo một HTTP server span giả cho hành động email vì email không phải một HTTP request từ user.

### 16.5. Tình huống C — trace ID hợp lệ nhưng SDK không xuất spans

Request có:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-00
```

Sampled bit không bật. Nếu hệ thống dùng parent-based sampling và không ghi trace cho context này, backend có thể không có spans. Logs vẫn có thể ghi request ID/correlation ID theo policy. Không ép sampled flag thành `01` tùy tiện trong business code để “buộc tìm thấy trace”; cần điều chỉnh sampling policy hợp lệ.

### 16.6. Tình huống D — gateway request ID xuất hiện nhưng trace bị chia

```text
gateway trace_id=A request_id=gw-91
origin  trace_id=B request_id=gw-91
```

Những nhãn A/B ở đây **không phải W3C IDs hợp lệ**, chỉ minh họa hai traces khác nhau. Nguyên nhân có thể:

- Gateway chưa inject `traceparent`.
- Origin chỉ đọc B3 còn gateway chỉ phát W3C.
- Header bị proxy lọc hoặc overwrite.
- Inbound context malformed hoặc bị reset theo trust policy.
- Request qua một asynchronous boundary không có propagation.

Không đổi `trace_id` của origin bằng tay để “khớp log”: sửa propagator/context lifecycle.

### 16.7. Tình huống E — HTTP `206` có request ID nhưng download chưa xong

Client muốn tải byte còn thiếu:

```http
GET /files/object HTTP/1.1
Host: api.example.test
Range: bytes=400-
If-Range: "file-v7"

```

Server phát `206 Partial Content`, nhưng client reset giữa body. Trace ID giúp liên kết request với proxy/storage spans; **nó không tự xác nhận 600 byte đã được nhận đầy đủ**. Cần `Content-Range`, actual bytes, transfer outcome, checksum/resume metadata để chẩn đoán integrity. Đây là điểm giao giữa tracing và HTTP file-range semantics.

### 16.8. Tình huống F — `POST` bị retry và thanh toán hai lần

Trace cho thấy hai payment attempts; có thể một HTTP response bị mất sau khi backend đã commit. Trace giúp xác định thời điểm và quan hệ requests, nhưng **không sửa side effect trùng**. Cần idempotency key/transactional business logic. Đừng dùng trace ID làm bằng chứng “đã xử lý duy nhất một lần”.

### 16.9. Tình huống G — trace quá ít để tính tỉ lệ lỗi

Một service có 1.000.000 requests, chỉ lưu 1% traces. Tìm được 5 traces `500` không có nghĩa chỉ có 5 errors. Dùng HTTP metrics counters/5xx rate được thu thập đúng; traces sampled hỗ trợ **điều tra nguyên nhân**. Log sampling cũng cần công bố tỷ lệ nếu dùng để ước lượng số lượng.

## 17. Kiểm thử request ID, propagation và truy vết end-to-end

Để bảo đảm “đã bật tracing” thực sự có ích, cần kiểm thử **đường đi HTTP thật qua proxy** và **các boundary bất đồng bộ**, không chỉ unit test một hàm sinh UUID.

### 17.1. Ma trận kiểm thử

| Test | Đầu vào/tình huống | Kỳ vọng cần kiểm chứng |
|---|---|---|
| GET bình thường không có inbound ID | Client không gửi `X-Request-ID`. | Ingress tạo public/internal request ID theo policy, log đúng. |
| Client gửi request ID hợp lệ | `X-Request-ID: user-generated`. | Gateway validate, quyết định giữ external ID riêng hoặc tạo ID nội bộ; không nhầm nguồn. |
| Client gửi newline/ID quá dài | Malicious header. | Parser/sanitizer chặn hoặc thay; không log injection. |
| Client gửi duplicate request ID headers | Hai giá trị khác nhau. | Chính sách canonicalization rõ, không chọn ngẫu nhiên. |
| Valid W3C `traceparent` | Trace ID/span ID khác 0. | Server tạo child span với **span ID mới**; trace ID theo propagation policy. |
| Trace ID toàn 0 | Malformed context. | Không chấp nhận làm valid remote context. |
| Parent ID toàn 0 | Malformed context. | Không dùng làm parent; xử lý an toàn. |
| Traceparent sai độ dài/hex | Malformed context. | Không crash hoặc biến thành bypass auth. |
| `traceparent` có sampled=00 | Parent-based sampling. | Quyết định lưu trace phù hợp policy; request vẫn được xử lý bình thường. |
| `tracestate` từ vendor | Vendor entries. | Parser/propagator xử lý đúng, không leak secrets. |
| `baggage` có token/PII | Untrusted input. | Bị lọc/không forward sang third party; không dùng để cấp quyền. |
| Gateway → Spring server | Một HTTP request qua proxy. | Same trace context nếu được tiếp tục; server span ID mới. |
| Spring → downstream HttpClient | Outbound HTTP call. | Client span/inject đúng, remote server span nối parent đúng. |
| Auto + manual instrumentation | Bật cả hai ngoài ý muốn. | Không duplicate spans/traces hoặc headers. |
| Thread pool không propagation | `CompletableFuture`/executor. | Test phát hiện context thiếu; sửa bằng context-aware mechanism. |
| Thread pool có propagation | Capture/restore Context. | Child task thấy đúng trace; scope cleanup tránh rò sang task kế. |
| Reactor pipeline async | Nhiều operators/schedulers. | Context không mất ở boundary, MDC logs đúng khi bridge. |
| Broker publish/consume | Event có trace context trong properties. | Producer/consumer parent hoặc span links đúng mô hình. |
| Fan-out 3 consumers | Một event tới ba workers. | Ba processing spans riêng, correlation ID nhất quán. |
| Batch nhiều messages | Consumer xử lý nhóm events. | Span links tới nhiều nguồn khi phù hợp, không giả nhiều parents. |
| Broker retry/DLQ | Một event nhiều delivery attempts. | Event ID ổn định, attempt IDs/spans khác, outcome rõ. |
| Gateway retry upstream | Một client request → hai attempts. | Phân biệt upstream attempts, không đếm nhầm users. |
| HTTP redirect | `302` rồi `200`. | Nhận diện hai HTTP requests, outbound credential/tracing policy. |
| CDN hit | Origin không nhận request. | Edge log/trace có ID; origin không cần span cho request cache-hit. |
| WAF `403` | Chặn trước application. | Edge status/request ID, không kỳ vọng origin log. |
| Gateway `504` / origin `200` | Deadline chặng khác nhau. | Cùng correlation nhưng status/latency khác được diễn giải. |
| Client disconnect giữa download | Headers `200`/`206` đã commit. | Tracing phân biệt transfer incomplete khi đo được. |
| Exporter down | Collector không nhận data. | HTTP request vẫn xử lý; dropped data metrics/telemetry health báo lỗi. |
| Head sampling 10% | Nhiều requests. | Không dùng số sampled traces làm exact request count. |
| Route raw ID tăng liên tục | `/users/1`, `/users/2`, ... | Metric labels dùng route template, không tăng series theo user IDs. |
| Logs có trace context nhưng backend không có spans | Sampling/exporter. | Không kết luận log giả chỉ từ việc UI không tìm thấy trace. |
| Response chứa public request ID | `X-Request-ID`. | ID không tiết lộ bí mật/tenant data và support lookup có RBAC. |

### 17.2. Dùng `curl` kiểm tra header và status

Endpoint sau là **ví dụ dành cho môi trường thử nghiệm do bạn quản lý**:

```bash
curl --http1.1 --silent --show-error \
  --dump-header - \
  --output ./probe-response.json \
  -H 'X-Request-ID: client-probe-001' \
  -H 'traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01' \
  'https://api.example.test/v1/orders/123'
```

Quan sát:

1. Final HTTP status (`200`/`401`/`404` tùy endpoint và auth).
2. Response `X-Request-ID` có xuất hiện theo contract không.
3. Gateway access log ghi ID nào và external/internal policy.
4. Origin logs có trace ID, span ID và route template không.
5. Downstream spans có **parent relationship** đúng không.

Ví dụ `traceparent` đã được cố ý giữ cố định cho bài thử cú pháp; **không dùng một trace ID cố định cho mọi request production**, vì nó sẽ khiến nhiều hoạt động không liên quan bị gộp.

### 17.3. Test một inbound traceparent malformed

```bash
curl --http1.1 \
  -H 'traceparent: 00-00000000000000000000000000000000-00f067aa0ba902b7-01' \
  -D - \
  'https://api.example.test/health'
```

Theo quy tắc W3C, trace ID toàn 0 là invalid. Hệ thống nên bỏ qua/khởi tạo context mới theo policy, **không tự cấp quyền**, không crash, không bị log injection. Response HTTP của `/health` là vấn đề riêng của endpoint, không nên khẳng định nó phải trả `400` chỉ vì trace header malformed.

### 17.4. Test không truyền MDC sang request kế tiếp

Trong môi trường test với thread pool có thể tái sử dụng:

1. Gửi request A và log `request_id=A`.
2. Kết thúc A.
3. Gửi request B và log `request_id=B` trên cùng worker thread nếu có thể.
4. Kiểm tra không xuất hiện dòng log request B mang `request_id=A`.

Với Spring `@Async`/Reactor, thêm test context propagation riêng; ThreadLocal/MDC scope phải đóng hoặc được bridge theo integration đúng.

### 17.5. Test chuỗi HTTP → broker → worker

Một integration test phù hợp:

1. POST tạo order với một correlation ID được server quản lý.
2. Capture trace context ở producer span.
3. Publish event với context headers/properties theo contract.
4. Consumer extract parent/link context.
5. Consumer tạo span mới khi xử lý và log event ID, correlation ID, outcome.
6. Cố ý retry message; xác nhận attempt spans khác nhau.
7. Kiểm tra không lộ token/PII trong baggage, spans hoặc logs.
8. Kiểm tra workflow vẫn hoạt động khi tracing exporter tạm thời không sẵn sàng.

**Không kiểm tra chỉ bằng việc grep cùng một chuỗi trace ID**; cần kiểm tra span relationship, điểm tạo context và các trạng thái async/retry.

### 17.6. Kiểm thử trace completeness và sampling

Với service được auto-instrument, có thể giả lập:

- Request thành công qua 3 services.
- Request lỗi ở downstream thứ ba.
- Request bị client cancel.
- Một service không propagate context.
- Collector bị drop spans.

Quan sát **traces có spans nào, thiếu từ hop nào và vì sao**, đồng thời kiểm tra HTTP metrics count/error rate vẫn hợp lý. Việc sampled trace UI có dữ liệu ít hơn tổng số requests không mặc nhiên là bug.

### 17.7. Test privacy và metric cost

Gửi nhiều raw URLs chứa ID khác nhau và query values giả định nhạy cảm:

```text
/v1/files/1/download?sig=secret-a
/v1/files/2/download?sig=secret-b
/v1/files/3/download?sig=secret-c
```

Xác minh:

- Metric labels **không** chứa `sig`/file ID.
- Span name sử dụng route template hoặc operation name bounded.
- Logs đã redacted raw query.
- `baggage` không truyền secrets xuống service ngoài.
- Telemetry cardinality/ingestion cost không tăng vô hạn theo số ID.

### 17.8. Test xử lý status ở proxy và origin

Tạo một origin handler chạy 3 giây, gateway timeout 2 giây trong môi trường thử nghiệm. Có thể thấy gateway `504` trong khi origin sau đó ghi `200` hoặc connection error tùy triển khai. Mục tiêu là **nối được request/trace và hiểu từng observer**, không ép hai status phải giống nhau.

## 18. Bài tập tình huống có đáp án

### Bài 1 — Request ID trả lời câu hỏi nào?

Một khách cung cấp `X-Request-ID: gw-91` sau khi gặp `503`. ID này hữu ích nhất để tìm điều gì?

**Đáp án:** Các log/sự kiện của request mà gateway đã gắn ID theo contract. ID không tự chứng minh lỗi do service nào, không là token xác thực và không bắt buộc là trace ID.

### Bài 2 — Correlation ID khác request ID

Một checkout có POST HTTP, publish event và gửi email sau 5 phút. Nên dùng một request ID duy nhất thay cho mọi định danh không?

**Đáp án:** Không. Có thể giữ một **correlation ID có scope checkout** để nối workflow, request IDs cho các HTTP attempts và event/delivery IDs cho các message.

### Bài 3 — Trace ID dài bao nhiêu?

Ở W3C `traceparent` version `00`, trace ID có bao nhiêu byte và ký tự hex?

**Đáp án:** **16 byte = 128 bit = 32 ký tự hex lowercase**. All-zero là không hợp lệ.

### Bài 4 — Span ID dài bao nhiêu?

Ở cùng version, parent/span ID có bao nhiêu byte và ký tự hex?

**Đáp án:** **8 byte = 64 bit = 16 ký tự hex lowercase**. All-zero là không hợp lệ.

### Bài 5 — Cấu trúc `traceparent`

Phân tích:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

**Đáp án:** `00` là version, phần 32 hex là trace ID, phần 16 hex là parent span ID, `01` là flags có sampled bit bật. Đây không phải credential hoặc business ID.

### Bài 6 — Độ dài traceparent version 00

Giá trị `traceparent` version `00` trong ví dụ chuẩn có bao nhiêu ký tự?

**Đáp án:** **55 ký tự**: `2+1+32+1+16+1+2 = 55`, chưa tính tên header hoặc dấu hai chấm.

### Bài 7 — Trace ID toàn 0

Request có:

```http
traceparent: 00-00000000000000000000000000000000-00f067aa0ba902b7-01
```

Context có hợp lệ không?

**Đáp án:** **Không**, vì trace ID all-zero. Tracing middleware phải xử lý context không hợp lệ theo chuẩn/policy, không coi đây là một trace hợp lệ.

### Bài 8 — Parent ID toàn 0

Trace ID hợp lệ nhưng parent-id gồm 16 số `0`. Có được dùng làm remote parent span ID không?

**Đáp án:** **Không** theo version 00; parent-id all-zero không hợp lệ. SDK/propagator nên bỏ context invalid hoặc áp fallback phù hợp.

### Bài 9 — Caller và callee có cùng span ID?

Gateway gửi `traceparent` với parent-id `00f067aa0ba902b7`, order-service tạo server span. Server span nên có ID nào?

**Đáp án:** **Một span ID mới**; parent liên kết tới `00f067aa0ba902b7`. Nếu tiếp tục trace, trace ID giữ nguyên theo propagation policy.

### Bài 10 — `sampled=01` có bảo đảm trace được lưu?

Header có trace-flags `01`. UI tracing không tìm được trace. Có thể chắc chắn server đã không xử lý request không?

**Đáp án:** Không. Sampling flags không bảo đảm collector/exporter/backend đã lưu dữ liệu; request vẫn có thể được xử lý. Cần kiểm tra telemetry pipeline, retention và search scope.

### Bài 11 — `sampled=00` có nghĩa request thất bại?

Một GET với trace-flags `00` trả `200`. Có mâu thuẫn không?

**Đáp án:** Không. `00` không bật sampled bit; nó **không mang HTTP success/failure semantics**.

### Bài 12 — `tracestate` là gì?

Có nên đặt bearer token vào `tracestate` để downstream dễ dùng không?

**Đáp án:** Không. `tracestate` dành cho tracing vendor/context theo spec, không phải kênh bí mật hoặc auth.

### Bài 13 — `baggage` có cấp quyền không?

Client gửi `baggage: tenant.id=admin`. Có thể cho phép tải file của tenant admin không?

**Đáp án:** Không. Baggage là context không đáng tin; tenant phải đến từ authenticated/authorized identity.

### Bài 14 — Request ID vs idempotency key

Client retry POST payment với cùng `X-Request-ID`. Có đủ bảo đảm chỉ tạo một payment không?

**Đáp án:** Không. Request ID chỉ giúp tra cứu; cần **idempotency contract** và server deduplication/transaction logic.

### Bài 15 — Một HTTP request, hai upstream attempts

Gateway retry tới hai origin instances. Nên tạo hai client spans hay dùng cùng một span ID rồi ghi đè status?

**Đáp án:** Nên biểu diễn **mỗi upstream attempt là operation/span riêng** với attempt metadata thích hợp. Không dùng chung một span ID cho hai attempts độc lập.

### Bài 16 — Gateway `504`, origin `200`

Gateway hết hạn 2 giây, origin chạy 3 giây rồi trả `200`. Hai access logs khác status có phải lỗi telemetry?

**Đáp án:** Chưa chắc. Mỗi hop đo response/timeout riêng; trace/correlation giúp liên kết và giải thích.

### Bài 17 — Nginx `$request_id` có phải W3C trace ID?

Nginx tạo một `$request_id` và forward `X-Request-ID`. Hệ thống đã tự có distributed tracing chưa?

**Đáp án:** Chưa. Cần W3C propagator/instrumentation tạo spans, parent relationships và exporter; request ID một mình không đủ.

### Bài 18 — Cache hit không có origin span

CDN phục vụ `GET /assets/logo.png` từ cache. Origin không có trace/span. Có chắc trace bị mất không?

**Đáp án:** Không. Origin chưa nhận request; edge log/trace mới là điểm quan sát có ý nghĩa.

### Bài 19 — Redirect tạo mấy request?

Client GET `/latest` nhận `302`, rồi GET `/v8` nhận `200`. Có bao nhiêu HTTP requests?

**Đáp án:** **Hai requests**. Có thể có hai request IDs; correlation/tracing nối chúng theo policy. Response `302` không phải body file cuối.

### Bài 20 — Keep-alive và ID

Mười HTTP/2 requests cùng dùng một connection. Có nên dùng connection ID làm request ID cho cả mười?

**Đáp án:** Không. Connection có thể multiplex nhiều streams/requests; request ID cần định danh request hoặc attempt, không phải socket.

### Bài 21 — Fan-out ba workers

Một event kích hoạt email, analytics và inventory consumers. Có nên cho cả ba dùng chung span ID?

**Đáp án:** Không. Mỗi processing operation có span riêng; có thể dùng chung correlation ID/event ID và parent/link phù hợp.

### Bài 22 — Fan-in nhiều nguồn

Một worker tổng hợp kết quả từ ba messages có parent contexts khác nhau. Có nên khai báo ba parent span IDs cho một span?

**Đáp án:** Không. Một span thông thường có tối đa một parent; dùng **span links** để biểu diễn nhiều nguồn quan hệ, theo messaging conventions phù hợp.

### Bài 23 — Message retry

Broker redeliver một message ba lần. Event ID có cần đổi cho từng lần retry để truy tìm không?

**Đáp án:** Event/message identity có thể giữ nguyên; cần **delivery attempt ID/counter** và processing spans riêng để phân biệt mỗi lần xử lý. Không nhầm event ID với attempt ID.

### Bài 24 — Worker chạy sau mười phút

Notification job bắt đầu mười phút sau HTTP `201`. Có nên giữ server span của POST mở mười phút chỉ để ghi email outcome không?

**Đáp án:** Không mặc định. HTTP request đã kết thúc; có thể dùng trace/span liên kết hoặc workflow correlation ID cho giai đoạn async. Tránh trace kéo dài vô hạn vì chi phí/lifecycle.

### Bài 25 — MDC và `CompletableFuture`

MDC có `request_id=gw-91` trong servlet thread; task `CompletableFuture` chạy trên worker thread khác không thấy ID. Vì sao?

**Đáp án:** MDC thường gắn với thread; nó không tự propagate. Cần context-aware executor/logging integration và quản lý scope đúng.

### Bài 26 — Quên `MDC.remove`

Servlet filter đặt request ID A vào MDC, không xóa sau khi request xong. Sau đó thread xử lý request B. Rủi ro?

**Đáp án:** **Context leakage**: log của B có thể mang ID A. Dùng `try/finally` hoặc cơ chế quản lý scope đúng.

### Bài 27 — Global static trace ID

Để “không mất trace”, developer tạo `static String currentTraceId`. Có phù hợp với service xử lý request đồng thời không?

**Đáp án:** Không. Static shared variable có thể bị requests ghi đè, gây trộn trace giữa người dùng/tenants. Sử dụng Context propagation qua scopes/threads.

### Bài 28 — Manual tracing với auto-instrumentation

Java agent đã instrument `HttpClient`, nhưng developer cũng tự tạo manual HTTP client span và inject headers. Vấn đề có thể xảy ra?

**Đáp án:** Duplicate spans hoặc context injection chồng chéo. Chọn chiến lược instrumentation nhất quán và kiểm thử parent relationships.

### Bài 29 — Hợp lệ nhưng không có SDK

Ứng dụng import OpenTelemetry API, không cấu hình SDK/agent. `Span.current().getSpanContext()` không hợp lệ. Vì sao?

**Đáp án:** API có thể hoạt động no-op khi không có configured tracing provider. Chỉ import thư viện không tự tạo/export traces.

### Bài 30 — Span status và HTTP status

HTTP trả `404`. Có cần lưu span status numeric `404` không?

**Đáp án:** Không. OpenTelemetry span status là các trạng thái như UNSET/OK/ERROR theo API; HTTP status nằm ở attribute phù hợp. Việc coi `404` là error phụ thuộc semantic conventions và ngữ cảnh.

### Bài 31 — Log có trace ID nhưng trace UI rỗng

Một log chứa valid trace ID, nhưng UI không có trace. Có thể tự xóa log vì “không hợp lệ” không?

**Đáp án:** Không. Span có thể không sampled, exporter bị lỗi/drop, retention hết hạn hoặc scope tìm kiếm sai. Cần kiểm tra pipeline.

### Bài 32 — Tỉ lệ lỗi từ sampled traces

Một service lưu 1% traces và có 5 traces lỗi. Có thể suy chính xác tổng số lỗi `5xx` là 500 không?

**Đáp án:** Không. Sampling không nhất thiết ngẫu nhiên đồng đều hoặc giữ đúng từng loại lỗi, và 5 traces không đủ để suy exact total. Dùng HTTP request metrics counters đáng tin.

### Bài 33 — Trace ID làm Prometheus label

Hệ thống có một triệu requests, mỗi request một trace ID mới. Có nên dùng `trace_id` làm label của latency histogram?

**Đáp án:** Không. Nó tạo cardinality gần theo số requests nhân histogram buckets. Dùng route template/method/status bounded; tra ID qua logs/traces.

### Bài 34 — Raw path làm span name

Một span tên `GET /v1/users/alice@example.test/orders?token=SECRET`. Có vấn đề gì?

**Đáp án:** High cardinality và lộ PII/token. Nên dùng `GET /v1/users/{userId}/orders` hoặc route template tương ứng, không raw query.

### Bài 35 — Traceparent malformed có buộc trả HTTP 400?

Client gửi `traceparent` sai độ dài nhưng request GET vẫn hợp lệ về nghiệp vụ. Có bắt buộc trả `400 Bad Request` chỉ vì trace context invalid không?

**Đáp án:** Không. Tracing middleware có thể bỏ context không hợp lệ/khởi tạo trace mới theo policy; không đồng nhất lỗi telemetry với lỗi HTTP request payload.

### Bài 36 — X-Request-ID có xuống dòng

Client gửi ID chứa ký tự newline và logger nội suy nguyên văn vào log. Rủi ro gì?

**Đáp án:** Log injection/giả dòng, thậm chí làm hỏng parser. Generate/validate bounded IDs, structured JSON escaping và redaction.

### Bài 37 — Browser nhận `206` rồi ngắt tải

Trace cho thấy server span `206`, nhưng file client thiếu 20 MiB. Trace ID có tự bảo đảm integrity của file không?

**Đáp án:** Không. Cần `Content-Range`, actual bytes, stream outcome, strong validator và checksum theo contract; tracing chỉ giúp nối các hoạt động.

### Bài 38 — Client gửi tenant bằng baggage

Caller chưa đăng nhập gửi `baggage: tenant.id=t-1`, sau đó request tới `/v1/tenants/t-1/files`. Có thể sử dụng baggage để bỏ qua object-level authorization?

**Đáp án:** Không. Tenant identity và quyền phải được xác minh bằng authentication/authorization; baggage là untrusted context.

### Bài 39 — Thời gian của các span có cộng lại được không?

Trace gồm hai worker spans chạy song song 2 giây mỗi worker. Có thể kết luận user đợi 4 giây chỉ bằng cách cộng 2+2 không?

**Đáp án:** Không. Spans có thể **overlap**. Workflow elapsed time cần điểm đầu/cuối rõ, queue delay và trạng thái completion.

### Bài 40 — Thiết kế log của một yêu cầu có trace

Một GET `/v1/files/f-42` tại origin trả `206` sau 150 ms; request ID nội bộ `req-42`, cùng trace ID ví dụ chuẩn. Hãy nêu cấu trúc log phù hợp.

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
  "duration_ms": 150.0,
  "duration_scope": "origin_request_completion",
  "response_body_bytes_sent": null,
  "outcome": "complete"
}
```

`response_body_bytes_sent=null` nghĩa là **chưa có số đo đáng tin ở ứng dụng**, khác 0 byte. Nếu origin instrumentation thực sự đo byte, có thể thay bằng giá trị đo. Không ghi raw file ID/query/token vào metric labels; `outcome=complete` chỉ hợp lệ nếu điểm đo thật sự biết request/stream đã hoàn thành.

## 19. Checklist triển khai request ID và distributed tracing

| Kiểm tra | Yêu cầu nên đạt |
|---|---|
| Có phân biệt request ID, correlation ID và trace ID? | Mỗi field có scope, lifecycle và owner rõ. |
| Có định nghĩa “một HTTP request” vs “một workflow”? | Retry/redirect/async không bị đếm thành một cách mơ hồ. |
| Có strong ID generation cho request ID nội bộ? | Độ dài/entropy/collision policy phù hợp, không dùng user ID làm ID. |
| `X-Request-ID` có phải chuẩn bắt buộc không? | Biết đây là convention, không mặc định mọi proxy hỗ trợ. |
| Ingress có xử lý untrusted external ID? | Validate/replace, giới hạn byte và ký tự, xử lý duplicate. |
| Có public support ID trong response nếu cần? | Không tiết lộ secrets, tra cứu logs cần RBAC. |
| Có bảo vệ log injection? | Structured escaping, length limit, sanitize raw header values. |
| Trace context dùng chuẩn nào? | W3C `traceparent`/`tracestate` hoặc migration contract rõ. |
| Trace ID version 00 hợp lệ? | 32 hex lowercase, không all-zero. |
| Parent/span ID hợp lệ? | 16 hex lowercase, không all-zero. |
| Sampled flag có được xử lý đúng? | Không coi nó là auth/success hoặc bảo đảm export. |
| Inbound traceparent invalid được xử lý an toàn? | Không crash, không bỏ auth, không chế context giả. |
| Callee tạo span ID mới? | Không copy incoming parent ID thành ID của own server span. |
| Outbound HTTP có context injection? | Dùng SDK/agent/propagator phù hợp, không duplicate headers. |
| Spring MVC/server instrumentation có đúng lifecycle? | HTTP spans không bị duplicate, status/duration đúng scope. |
| Async/WebFlux có propagate context? | Không mất qua executor/scheduler, có cleanup scope. |
| MDC có được clear/restore? | Không rò ID giữa các requests dùng chung thread. |
| Có biết MDC khác W3C propagation? | MDC chỉ phục vụ logging enrichment, không là carrier HTTP chuẩn. |
| Broker có headers/properties propagation? | Producer/consumer theo messaging semantics, không nhét context vào PII payload. |
| Fan-out có spans riêng? | Mỗi consumer operation/attempt có span ID riêng. |
| Fan-in/batch có dùng links khi cần? | Không cố tạo nhiều direct parents cho một span. |
| Event ID và delivery attempts được phân biệt? | Broker retry/DLQ logs rõ ràng và idempotent processing. |
| Workflow nhiều giờ có trace boundaries hợp lý? | Có correlation IDs/span links, không trace vô hạn. |
| Tracing có bị dùng thay idempotency key? | Không; transaction/dedupe contract độc lập. |
| Gateway retry có attempt metadata? | Không đếm nhiều origin attempts thành nhiều user requests. |
| Redirect có outbound context/credential policy? | Không lộ token/baggage khi đổi origin. |
| Cache hit có được quan sát ở edge? | Không đòi origin span khi không có origin request. |
| WAF/ingress rejection được log? | 403/413/431 trước origin có edge IDs/outcome. |
| HTTP status ở từng hop được phân biệt? | Gateway `504` không bị ép giống origin `200`. |
| Transport failure không có final status được ghi riêng? | Không điền HTTP status giả. |
| Stream status `200`/`206` không bị coi là chắc hoàn tất? | Có outcome/bytes/integrity khi cần. |
| Có resource/service identity ổn định? | `service.name`, environment/version theo policy. |
| Span names dùng bounded route? | Không raw URL, user ID, filename, query token. |
| Span status được tách HTTP status code? | Mapping theo instrumentation conventions, không tự gán số. |
| `tracestate` được dùng đúng mục đích? | Không secrets hoặc business payload. |
| `baggage` có allowlist và trust policy? | Không dùng untrusted values cho ACL/tenant. |
| Trace backend có tenant isolation/RBAC? | Trace ID không trao quyền đọc logs. |
| Có chính sách retention và redaction? | Bảo vệ PII/tokens trước export. |
| Có đo sampling/collector dropped spans? | Không tuyên bố trace đầy đủ chỉ vì sampled bit. |
| Metrics có cardinality thấp? | Không gắn request_id/trace_id/raw_path làm labels. |
| HTTP metrics đếm request/errors độc lập sampling? | Không dùng trace count làm chính xác số requests. |
| Có integration test gateway → service → broker? | Parent/links, attempt IDs, logs và errors được kiểm chứng. |
| Có test malformed headers và async leaks? | Không crash, không log injection, không lẫn IDs. |
| Có xử lý telemetry exporter failure? | HTTP service vẫn phục vụ, pipeline có error metrics/alerts. |

## Ghi nhớ

**Request ID tìm một lượt HTTP; correlation ID nối một workflow; trace ID liên kết các spans của một trace; span ID định danh từng operation.** Chúng có thể cùng xuất hiện trong một log nhưng **không tự động thay thế nhau**, và tất cả đều **không phải thông tin xác thực**. Correlation ID có thể tồn tại sau khi HTTP request kết thúc; trace mới kèm span links có thể thích hợp hơn việc kéo dài một trace qua hàng đợi trong nhiều ngày.

**W3C `traceparent` truyền trace context bằng một trace ID, parent ID và flags**, giúp caller/callee dựng parent–child spans. Phía caller inject context hiện hành; phía callee extract và tạo **span ID mới**. `tracestate` hỗ trợ tracing vendor state; `baggage` là dữ liệu lan truyền khác và phải được kiểm soát, không chứa secrets hoặc cấp quyền theo dữ liệu caller gửi.

**Một trace hữu ích còn cần instrument đúng lifecycle HTTP/async:** gateway retries, redirect, cache hit, proxy timeout, thread pool, Reactor, broker fan-out/fan-in và stream bị ngắt đều có thể khiến logs, statuses hoặc span trees khác nhau. Không ép gateway `504` phải giống origin `200` hay cho rằng trace ID hợp lệ bảo đảm file đã tải đủ. Sử dụng **logs để tìm request**, **metrics để thấy rate/latency/error distributions**, **traces để thấy quan hệ giữa các operations**; phân biệt observer và scope của từng phép đo.

**Về an toàn**, hãy tạo/validate IDs ở ranh giới tin cậy, không đặt trace/request ID làm metric label, không log query/tokens/PII, bảo vệ tracing backend bằng RBAC/tenant isolation, giới hạn baggage/header size và kiểm tra sampling/exporter health. Tracing có thể hỗ trợ điều tra sự cố nhưng **không thay idempotency, authorization, checksum hay chính sách lưu trữ**.

**Tài liệu tham khảo:** W3C *Trace Context* (cấu trúc `traceparent`, `tracestate` và propagation); W3C *Baggage*; OpenTelemetry *Context*, *Traces*, *Semantic Conventions*, *Java API/SDK/Instrumentation* và *Collector*; RFC 9110 (*HTTP Semantics*, methods/status/headers); RFC 9111 (*HTTP Caching*); RFC 9112 (*HTTP/1.1*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); tài liệu Spring Boot/Micrometer Tracing, Java `HttpClient`, Servlet async lifecycle và Nginx `$request_id`/access logging. Khi triển khai hãy đối chiếu **đúng phiên bản SDK, framework, gateway, propagator, sampling policy và ranh giới tin cậy thực tế**.









