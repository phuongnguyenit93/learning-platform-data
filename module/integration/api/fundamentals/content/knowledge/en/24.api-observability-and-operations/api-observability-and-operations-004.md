# Correlation ID và trace context qua nhiều hệ thống

## 1. Một request đi qua năm dịch vụ: làm sao biết lỗi phát sinh ở đâu?

Trong mô-đun **INTEGRATION_API_FUNDAMENTALS**, API là một **hợp đồng giao tiếp giữa các hệ thống**. Hợp đồng không chỉ nói request phải gửi gì và response trả về gì: khi một request đi qua gateway, dịch vụ nghiệp vụ, database, hàng đợi và worker, nhóm vận hành còn phải biết **chuỗi xử lý nào đã xảy ra, ở đâu và trong khoảng thời gian nào**.

Giả sử người dùng gửi:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted>
Idempotency-Key: create-order-intent-81
Content-Type: application/json

{"customerId":"CUS-81","items":[{"sku":"BOOK-42","quantity":2}]}
~~~

Đường xử lý có thể là:

~~~mermaid
flowchart LR
    C["Client"] --> G["API Gateway"]
    G --> O["Order Service"]
    O --> I["Inventory Service"]
    O --> P["Payment Service"]
    O --> Q["Event Broker"]
    Q --> W["Notification Worker"]
    W --> E["Email Provider"]
~~~

Khi response `504 Gateway Timeout` xuất hiện, log của từng thành phần thường được ghi ở **những máy khác nhau**, thậm chí ở các cloud accounts khác nhau. Câu hỏi của on-call engineer là:

- Gateway đã nhận request nào?
- Order Service có thực sự tạo operation không?
- Inventory hoặc Payment chậm ở chặng nào?
- Có retry gây **hai attempts** không?
- Worker có nhận event sau khi response HTTP timeout không?
- Chúng ta đang nhìn các log của **cùng một yêu cầu người dùng**, hay vô tình ghép hai request khác nhau?

**Correlation ID** giúp liên hệ những bản ghi cùng ngữ cảnh. **Distributed trace context** giúp tạo và nối các **span**, cho phép quan sát quan hệ gọi, độ trễ và phân nhánh giữa các hệ thống. Hai cơ chế bổ trợ nhưng **không đồng nghĩa**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **correlation ID, request ID, trace ID, span ID, operation ID và idempotency key**.
2. Hiểu cấu trúc **W3C Trace Context** gồm `traceparent` và `tracestate`, cùng vai trò của `baggage`.
3. Truyền trace context giữa **client, gateway, HTTP/gRPC services, message broker và worker**.
4. Xây dựng **span tree**, xử lý fan-out, retries, async boundaries và span links.
5. Gắn trace ID/correlation ID vào **structured logs** và dùng traces kết hợp metrics để điều tra sự cố.
6. Thiết kế quy tắc **trust boundary, input validation, PII/secret protection, log redaction**.
7. Kiểm thử propagation, sampling, error paths và bảo đảm rằng observability **không thay authorization, idempotency hoặc business status**.

## 2. Bản đồ khái niệm: sáu loại ID dễ bị nhầm

| Loại | Xác định cái gì? | Phạm vi thông thường | Có dùng để cấp quyền hay chống lặp? |
| --- | --- | --- | --- |
| **Correlation ID** | Nhóm các log/events thuộc một ngữ cảnh điều tra | Do tổ chức định nghĩa: request, workflow hoặc chuỗi tác vụ | **Không** |
| **Request ID** | Một request/attempt tại một ranh giới nhận HTTP | Một ingress hop hoặc toàn tuyến nếu chủ động propagate | **Không** |
| **Trace ID** | Một distributed trace | Nhiều spans liên quan trong một trace | **Không** |
| **Span ID** | Một đơn vị công việc trong trace | Một span tại một thời điểm | **Không** |
| **Operation/job ID** | Bản ghi nghiệp vụ hoặc tác vụ có trạng thái | Tồn tại qua retries và sau khi HTTP request kết thúc | Có thể dùng để **tra cứu trạng thái**, nhưng vẫn phải AuthZ |
| **Idempotency key** | Nhận diện **ý định ghi cần tránh thực hiện trùng** theo policy | Một logical operation trong scope/retention định nghĩa | Dùng để xử lý lũy đẳng, **không phải** tracing ID |

### 2.1. Correlation ID không có format chuẩn bắt buộc chung

Một hệ thống có thể sử dụng header tự định nghĩa:

~~~http
X-Correlation-ID: corr-7dd2a8e3d5
~~~

hoặc:

~~~http
X-Request-ID: req-8a84b10e
~~~

`X-Correlation-ID` và `X-Request-ID` là **tên header theo convention**, không phải một protocol standard quy định đồng nhất ý nghĩa, TTL hay format cho mọi API. Vì vậy phải **công bố**:

- ID được tạo ở đâu?
- Caller có được truyền ID vào không?
- ID được giữ nguyên qua các hop nào?
- Một logical workflow có thể chứa bao nhiêu request IDs?
- Header response có echo ID không?
- ID có phải opaque và có format/length limit không?

### 2.2. Request ID của gateway khác operation ID

Ví dụ:

~~~text
req-81: POST /orders lần đầu    -> 504, phía client không rõ kết quả
req-82: POST /orders retry      -> 200, operation đã tồn tại
op-91:  Order creation operation được tạo một lần
~~~

Hai HTTP requests có thể có **hai request IDs**, nhưng được nối đến **một operation ID** qua idempotency policy. Nếu gộp request ID với operation ID, client khó hiểu retry và server khó chứng minh chỉ tạo một business effect.

### 2.3. Trace ID không phải operation ID

Một trace có thể kết thúc khi HTTP response được gửi, trong khi một payment operation còn chạy hàng phút. Ngược lại, một operation có thể xuất hiện qua **nhiều traces** khi:

- Client polling.
- Worker retry event vào thời điểm sau.
- System chạy reconciliation định kỳ.
- User gửi request tra cứu status.

Muốn nối chúng, dùng **operation ID** trong log/span attributes hoặc **span links** khi thích hợp, không buộc tất cả các request chạy trong một trace vô hạn.

### 2.4. Không đưa các ID này vào nhóm “credential”

Ngay cả nếu correlation ID là UUID khó đoán, nó **không xác nhận quyền sở hữu resource**. Với:

~~~http
GET /v1/order-operations/OP-91 HTTP/1.1
X-Correlation-ID: corr-7dd2a8e3d5
~~~

server vẫn phải kiểm tra authentication, tenant và authorization. Biết request ID hoặc trace ID **không cho phép** caller truy cập order, logs hoặc operation.

## 3. Trace, span và quan hệ cha–con

### 3.1. Distributed trace là gì?

Một **distributed trace** là tập các spans có quan hệ ngữ cảnh, biểu diễn một luồng công việc phân tán. Mỗi **span** ghi một hoạt động có điểm bắt đầu/kết thúc, tên, span context và có thể có attributes, events, status.

Ví dụ:

~~~text
Trace T (trace_id = 4bf92f...)
|
+-- gateway SERVER span
    |
    +-- order-service SERVER span
        |
        +-- inventory HTTP CLIENT span
        |   +-- inventory SERVER span
        |
        +-- payment HTTP CLIENT span
        |   +-- payment SERVER span
        |
        +-- message PRODUCER span
            +-- notification CONSUMER/PROCESS span (có thể theo policy khác)
~~~

Sơ đồ là **mẫu**, không phải sự bắt buộc tất cả hệ thống tạo số lượng spans giống nhau. Thực tế, một trace có thể thiếu spans do instrumentation, sampling, timeout, export lỗi hoặc async boundary.

### 3.2. Mỗi span có ID riêng

Một span context thường gồm:

- **Trace ID**: định danh trace.
- **Span ID**: định danh span hiện tại.
- **Trace flags**: ít nhất có thông tin sampling theo chuẩn.
- **Trace state**: metadata phục vụ distributed tracing vendors/systems.

Span có thể có **parent span** nếu context được truyền và quan hệ cha–con được lựa chọn.

### 3.3. Tại sao cần span ID khi đã có trace ID?

Nếu Order Service gọi Inventory và Payment song song, cả hai nhánh cùng trace ID. Nhưng để tính **nhánh nào tạo độ trễ**, cần span IDs/parent relationships:

~~~mermaid
flowchart TD
    A["Trace T: Order request"] --> B["Gateway span"]
    B --> C["Order Service span"]
    C --> D["Inventory client/server spans"]
    C --> E["Payment client/server spans"]
    C --> F["Publish event span"]
~~~

Trace ID cho biết các spans thuộc cùng một trace; span ID và parent relationship giúp dựng **cấu trúc quan hệ**.

### 3.4. Span duration không tự cộng bằng tổng thời gian request

Nếu Inventory mất 80 ms và Payment mất 120 ms **song song**, hai spans có duration cộng là 200 ms, nhưng critical path của hai công việc này có thể chỉ khoảng 120 ms, chưa kể overhead.

Không cộng bừa duration của mọi spans để kết luận end-to-end latency. Hãy xem **timeline, concurrency và critical path**.

### 3.5. Một span có thể ghi event và status

Ví dụ một client span:

~~~text
Span name: POST /v1/payments
Kind: CLIENT
Attributes:
  http.request.method = POST
  server.address = payment.internal
  http.response.status_code = 504
Event:
  timeout waiting for downstream
Status:
  ERROR (theo quy tắc instrumentation)
~~~

Tên và attribute conventions phụ thuộc phiên bản semantic conventions của công cụ (ví dụ OpenTelemetry). **Không hardcode tất cả label keys** mà không kiểm tra thư viện/SDK đang dùng.

## 4. Correlation ID: thiết kế một ID tra cứu được trong log

### 4.1. Tạo một correlation ID khi ingress chưa có

Tại cổng API, middleware có thể:

1. Đọc header `X-Correlation-ID` nếu API hỗ trợ.
2. Kiểm tra format, length và ký tự cho phép.
3. Áp policy tin cậy: nhận một ID hợp lệ hoặc tạo ID mới.
4. Đặt giá trị chuẩn vào **request context**.
5. Ghi nó vào structured logs.
6. Truyền tiếp theo convention mà các downstream đã thống nhất.
7. Nếu contract cho phép, echo ID trong response.

Ví dụ:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
X-Correlation-ID: corr-7dd2a8e3d5
Location: /v1/order-operations/OP-91

{"operationId":"OP-91","state":"queued"}
~~~

Điều này giúp caller báo **correlation ID** với support team, nhưng **không tự bảo đảm** mọi log đã được thu thập hoặc mọi spans tồn tại.

### 4.2. Header naming phải nhất quán

Một hệ thống có:

~~~text
Gateway:      X-Request-ID
Orders:       X-Correlation-ID
Payments:     X-Trace-ID
Notifications: requestId (trong body)
~~~

có thể khiến một chuỗi xử lý bị chia thành bốn tên gọi. Nên định nghĩa **mapping document**:

| Boundary | Inbound field | Internal context key | Outbound field |
| --- | --- | --- | --- |
| Public HTTP | `X-Correlation-ID` (tùy chọn) | `correlation_id` | `X-Correlation-ID` |
| Internal HTTP | `X-Correlation-ID` | `correlation_id` | `X-Correlation-ID` |
| Queue message | `correlation_id` metadata | `correlation_id` | Metadata |
| Worker logs | Metadata | `correlation_id` | Logs/events khi cần |

Tên header/custom metadata ở đây chỉ là **ví dụ convention**. Nếu toàn tổ chức dùng tên khác, ưu tiên **có hợp đồng thống nhất hơn là đổi tên bừa bãi**.

### 4.3. Một request ID per hop hay end-to-end?

Hai lựa chọn đều có thể hợp lý:

**Chiến lược A — một ID xuyên nhiều hop:**

~~~text
API Gateway -> Orders -> Inventory -> Payment
correlation_id: corr-81
~~~

**Chiến lược B — request IDs per hop + parent correlation:**

~~~text
Gateway request_id=req-gw-81
Order request_id=req-ord-82, correlation_id=corr-81
Payment request_id=req-pay-83, correlation_id=corr-81
~~~

Chiến lược B giúp phân biệt từng hop/attempt, nhưng đòi logs ghi đủ **correlation ID chung và request ID local**. Chiến lược A đơn giản hơn cho điều tra tuyến tính, nhưng không thể thay span IDs để phân biệt **fan-out song song**.

### 4.4. Không lấy user ID làm correlation ID

Sai:

~~~text
X-Correlation-ID: email-user@example.com
~~~

Correlation ID nên là **opaque, không chứa PII**, tránh đưa vào logs, dashboards, tickets và HTTP responses những thông tin không cần thiết.

### 4.5. Giới hạn kích thước và ký tự

Một client không được gửi ID tùy ý dài hàng megabyte rồi buộc mọi service log nguyên chuỗi. Phải:

- Giới hạn độ dài.
- Chỉ nhận ký tự/format an toàn.
- Chặn control characters, carriage-return/line-feed và header injection.
- Có phương án tạo ID mới cho inbound ID không hợp lệ.
- Không dùng ID như raw log field name, SQL clause hoặc metric label.

Một giới hạn cụ thể như **64 hoặc 128 ký tự** là quyết định triển khai, **không phải chuẩn chung cho mọi correlation ID**.

## 5. W3C Trace Context: `traceparent` và `tracestate`

Không giống correlation ID custom, **W3C Trace Context** đưa ra cách truyền ngữ cảnh trace qua HTTP ở mức tương thích liên hệ giữa các hệ thống tracing khác nhau.

Hai HTTP headers trọng tâm:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor1=opaque-value,vendor2=other-value
~~~

Header `traceparent` chứa ID và cờ chuẩn cần để kết nối trace; `tracestate` có thể chứa thông tin mở rộng cho các hệ thống tracing theo quy tắc riêng. Không phải request nào cũng cần `tracestate`.

### 5.1. Cấu trúc `traceparent` (version 00)

~~~text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
             ^^ ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^ ^^^^^^^^^^^^^^^^ ^^
             |  |                                |                |
          version    trace-id                    parent-id       trace-flags
~~~

Đối với version `00`:

| Thành phần | Độ dài | Ý nghĩa |
| --- | --- | --- |
| `version` | 2 ký tự hex | Phiên bản format; `00` là phiên bản được định nghĩa trong ví dụ |
| `trace-id` | 32 ký tự hex (16 bytes) | Định danh toàn trace; không được toàn số 0 |
| `parent-id` | 16 ký tự hex (8 bytes) | ID của span/context gửi đi; không được toàn số 0 |
| `trace-flags` | 2 ký tự hex (1 byte) | Các bit cờ; bit thấp nhất được dùng cho **sampled** |

Ví dụ:

~~~text
trace-id  = 4bf92f3577b34da6a3ce929d0e0e4736
parent-id = 00f067aa0ba902b7
flags     = 01
~~~

`trace-id` và `parent-id` ở đây là **giá trị minh họa**, không nên tái sử dụng cố định trong production hoặc test data phát ra bên ngoài như thể là ID ngẫu nhiên thật.

### 5.2. Đừng nhầm `parent-id` với trace ID

Ở outbound request, `parent-id` là **span ID của ngữ cảnh mà caller truyền đi**. Receiver tạo span riêng và gắn nó vào ngữ cảnh parent ấy, theo instrumentation policy.

Ví dụ:

~~~text
Orders CLIENT span:
  trace_id = T
  span_id  = A

Outgoing HTTP header:
  traceparent: 00-T-A-01

Payments SERVER span:
  trace_id  = T
  span_id   = B
  parent_id = A
~~~

Khi Payments gọi tiếp một service khác, outbound `parent-id` sẽ tương ứng span context hiện hành tại lời gọi mới, **không cố giữ giá trị A** cho toàn bộ chuỗi.

### 5.3. Sampled flag

Ví dụ:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Bit `0x01` của `trace-flags` thường thể hiện **sampled**. Giá trị `00` minh họa cờ sampled không được bật. Nhưng:

- Đây là **tín hiệu sampling**, không phải bằng chứng trace sẽ được lưu.
- SDK/sampler và collector có thể đưa ra quyết định khác theo policy.
- Có thể mất spans do export timeout/drop/buffer, không chỉ sampling.
- Tracing flags không cấp quyền hay thay đổi behavior nghiệp vụ.

Không kết luận “không có trace nghĩa là request không xảy ra”.

### 5.4. `tracestate` có vai trò gì?

~~~http
tracestate: vendor1=opaque-value,vendor2=other-value
~~~

`tracestate` mang **metadata liên quan tracing** do nhiều tracing systems cùng sử dụng trong giới hạn chuẩn, chẳng hạn thông tin sampling/parent context của vendor. Hợp đồng ứng dụng **không nên dùng `tracestate` làm nơi cất tenant identity, access token, PII hoặc business commands**.

Không tự coi mọi chuỗi trong `tracestate` là đáng tin; đây vẫn là header có thể đến từ một caller không tin cậy.

### 5.5. Nhận header không hợp lệ

Một traceparent không hợp lệ:

~~~http
traceparent: 00-00000000000000000000000000000000-0000000000000000-01
~~~

vì trace ID và parent ID toàn số 0. Cách xử lý propagation layer thường là **không dùng context không hợp lệ để làm parent**, và khởi tạo trace mới theo policy.

Việc nhận trace header lỗi **không nhất thiết phải từ chối toàn bộ business request**; đây là quyết định HTTP boundary/security policy. Tuy nhiên không được dùng raw input không hợp lệ rồi chép thẳng vào internal trace IDs, logs hoặc storage.

### 5.6. Trace header còn là untrusted input

Ngay cả traceparent **đúng format** cũng có thể được client cố tình lựa chọn. Vì vậy:

- Không coi trace ID là mã bí mật.
- Không dùng tracing context để quyết định authorization.
- Có thể **restart trace** hoặc normalize context ở boundary không tin cậy theo chính sách.
- Giới hạn trust/metadata và tránh sampling abuse theo chính sách.

## 6. `baggage`: truyền ngữ cảnh ứng dụng khác với trace identity

**W3C Baggage** là một cơ chế truyền các cặp key–value qua nhiều hop, thường dùng với distributed tracing/telemetry. Ví dụ:

~~~http
baggage: deployment.environment=staging,feature.variant=blue
~~~

Không nên nhầm:

| Header/context | Nội dung nên có | Điều không nên làm |
| --- | --- | --- |
| `traceparent` | W3C trace/span identity và flags | Chèn user ID/email/token |
| `tracestate` | Metadata tracing vendor theo chuẩn | Dùng làm business data hoặc quyền |
| `baggage` | Context keys có chủ đích, không nhạy cảm | Truyền secrets/PII/identity đáng tin |
| Custom correlation header | Opaque ID cho tra cứu log | Dùng làm access token hay idempotency key |

### 6.1. Baggage được propagate có thể vượt nhiều ranh giới

Khi Orders gọi Payment rồi gọi một third-party API, baggage có thể bị truyền tiếp nếu instrumentation tự động inject toàn bộ baggage. Do đó:

- Không đặt access token, session cookie, email, số điện thoại, địa chỉ vào baggage.
- Chỉ allowlist các keys thật sự cần.
- Có thể strip baggage khi ra khỏi trust domain.
- Giới hạn kích thước và cardinality.
- Không dùng baggage do caller gửi để **override tenant scope đã xác thực**.

### 6.2. Baggage không phải nơi lưu authorization

Sai:

~~~http
baggage: tenant=ACME,role=admin,permission=all
~~~

nếu service tin các giá trị này để bỏ qua kiểm tra quyền.

Đúng hơn:

~~~text
Trusted authentication context:
  principal = verified identity
  tenant = verified membership/context

Tracing baggage:
  feature.variant = blue (đã kiểm soát, không nhạy cảm)
~~~

### 6.3. Không dùng baggage làm metric labels bừa bãi

Gắn mọi baggage key lên mỗi metric có thể gây **high cardinality** và làm tăng chi phí/giảm chất lượng quan sát. Phải chọn những thuộc tính bounded-cardinality (ví dụ environment, route template, outcome), không dùng raw trace ID hay user ID làm label time-series.

## 7. Vòng đời trace context khi một HTTP request đi qua gateway

### 7.1. Luồng cơ bản

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Order Service
    participant I as Inventory Service
    C->>G: POST /orders + traceparent(optional)
    G->>G: Extract/validate trace context
    G->>O: HTTP + propagated traceparent
    O->>O: Create SERVER span
    O->>I: HTTP + child CLIENT span context
    I->>I: Create SERVER span
    I-->>O: Inventory result
    O-->>G: 201/202/error
    G-->>C: HTTP response + optional correlation ID
~~~

Nếu client không gửi context, gateway hoặc service ingress có thể **tạo root trace context mới**. Nếu có context hợp lệ, layer có thể tiếp tục nó theo trust policy.

### 7.2. Extract, start span, inject, end span

Một middleware/instrumentation thông thường:

~~~text
On incoming HTTP request:
  inboundContext = propagator.extract(request.headers)
  activeContext = applyTrustPolicy(inboundContext)
  serverSpan = tracer.startSpan("HTTP SERVER", parent=activeContext)

  in scope(serverSpan):
      call handler
      for each outbound HTTP request:
          clientSpan = tracer.startSpan("HTTP CLIENT")
          propagator.inject(outbound.headers, clientSpan.context)
          perform request
          close clientSpan

  record response status/exception as appropriate
  close serverSpan
~~~

Đây là **pseudocode**, không phải API chính xác của một ngôn ngữ hay SDK. Các thư viện OpenTelemetry thường cung cấp auto-instrumentation cho HTTP server/client; tránh **tạo span kép** khi vừa dùng auto-instrumentation vừa tự wrap cùng request.

### 7.3. Không coi response là nơi chuẩn để truyền `traceparent` tiếp

Mô hình W3C Trace Context phổ biến là **propagate header trên outbound requests**. Việc trả trace ID/correlation ID cho caller là lựa chọn **response header tùy chỉnh** có kiểm soát, ví dụ:

~~~http
HTTP/1.1 201 Created
X-Correlation-ID: corr-7dd2a8e3d5
~~~

Không giả định mọi service tự gửi `traceparent` ngược trong response hoặc mọi client đều có quyền tra cứu trace dựa trên header đó.

### 7.4. Propagation phải đi cùng context hiện hành

Nếu application gọi downstream bằng thread pool/task pool nhưng mất active context, request có thể không mang traceparent hoặc mang sai parent. Đây là lỗi instrumentation khá phổ biến: request vẫn thành công, nhưng trace bị **đứt nhánh**.

## 8. Quan hệ giữa HTTP correlation ID và W3C trace ID

Một request có thể có cả:

~~~http
X-Correlation-ID: corr-7dd2a8e3d5
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

### 8.1. Tại sao giữ cả hai?

- **Correlation ID** hữu ích khi support, audit, logs hoặc các hệ thống legacy chưa có tracing.
- **Trace ID** tiêu chuẩn, thuận tiện cho hệ thống distributed tracing có spans.
- **Request ID** tại gateway có thể giúp phân biệt retries và các attempts.
- **Operation ID** vẫn cần cho workflow async và side effect bền vững.

### 8.2. Có thể dùng trace ID làm correlation ID không?

Có thể chọn **dùng trace ID làm khóa tra cứu chính** trong một hệ thống đã chuẩn hóa tracing. Nhưng cần hiểu:

- Trace ID thường gắn với **một trace**, không nhất thiết một workflow dài.
- Sampling có thể khiến **không có trace đầy đủ**.
- Correlation ID custom có thể liên kết **nhiều traces** của một business operation.
- Traces có retention khác logs và operation records.

Không bắt buộc mọi kiến trúc phải giữ hai ID độc lập. Quan trọng là công bố **quan hệ một–nhiều** giữa các loại ID và biết hệ thống có thể tra cứu từ ID nào.

### 8.3. Ví dụ log có cả hai ID

~~~json
{
  "timestamp":"2026-11-27T09:30:00Z",
  "level":"ERROR",
  "service":"payment-service",
  "message":"Downstream timeout",
  "correlation_id":"corr-7dd2a8e3d5",
  "request_id":"req-pay-82",
  "trace_id":"4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id":"00f067aa0ba902b7",
  "operation_id":"OP-91",
  "http_route":"POST /v1/payments",
  "error_type":"upstream_timeout"
}
~~~

Không cần mọi log line chứa **tất cả** IDs nếu không liên quan; tuy nhiên các bản ghi chẩn đoán quan trọng phải có đủ ngữ cảnh để nối log với trace và operation. Tránh log full body chứa PII.

## 9. Không dùng cùng một ID để giải quyết mọi bài toán

### 9.1. Thử đánh đồng correlation ID và idempotency key

Client gửi:

~~~http
X-Correlation-ID: corr-81
Idempotency-Key: op-create-order-81
~~~

Khi retry, policy có thể giữ **cùng idempotency key** nhưng tạo **request ID mới**:

~~~text
Attempt 1:
  request_id=req-81, correlation_id=corr-81, idempotency_key=op-create-order-81

Attempt 2:
  request_id=req-82, correlation_id=corr-81, idempotency_key=op-create-order-81
~~~

Không được bảo đảm lũy đẳng bằng cách “nếu thấy correlation ID cũ thì bỏ request”. Correlation ID có thể trùng, bị client giả mạo, được reuse theo workflow hoặc không được truyền.

### 9.2. Operation ID bền vững hơn trace

Một operation ghi vào database:

~~~json
{
  "operationId":"OP-91",
  "state":"running",
  "orderId":null
}
~~~

Khách hàng có thể tra cứu operation nhiều phút sau, khi trace gốc đã hết, bị sampling hoặc chưa export. **Operation record** mới là nguồn xác định business status theo hợp đồng, không phải span status.

### 9.3. Correlation ID không phải security audit ID duy nhất

Với thao tác nhạy cảm, audit log có thể có audit event ID riêng, actor, action, resource, policy decision, timestamp. Correlation ID giúp nối audit event với request, nhưng **không chứng minh hành động được phép** và không thay audit record bất biến.

### 9.4. Trace span ERROR không chắc business operation FAILED

Nếu Payment Service trả timeout sau khi provider đã commit, client span có thể được gắn status ERROR do không nhận response. Nhưng **business operation** có thể đã thành công. Không dùng trace/span status để quyết định **retry như giao dịch mới**; phải tra cứu operation/transaction state và dùng idempotency.

## 10. Truyền trace context qua HTTP: gateway, reverse proxy và nhiều SDK

### 10.1. Inbound tại API Gateway

Ví dụ request từ client:

~~~http
GET /v1/orders/ORD-81 HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted>
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
X-Correlation-ID: corr-7dd2a8e3d5
~~~

Gateway:

1. Kiểm tra authentication và áp authorization policy theo chức năng của gateway.
2. Đọc trace context và **validate theo W3C Trace Context**.
3. Đọc/normalize correlation ID theo policy.
4. Tạo server span cho request.
5. Chuyển trace context hiện hành vào outbound call tới Order Service.
6. Tạo logs/status/metrics cho hop Gateway.

**Thứ tự chính xác tùy implementation**, nhưng trace headers không được thay việc xác thực. Correlation ID và traceparent là **untrusted metadata** ở public ingress.

### 10.2. Reverse proxy không đồng nghĩa propagation được bật

Một proxy có thể:

- Giữ nguyên `traceparent` khi forward.
- Loại header tracing do policy.
- Tạo span riêng và inject context mới.
- Chỉ chuyển một số headers.

Không mặc định “đã có ingress tracing nên spans phía sau tự được nối”. Cần xác minh cấu hình proxy, SDK và sampling ở từng hop.

### 10.3. HTTP client auto-instrumentation

Với thư viện HTTP được instrumentation hỗ trợ, propagator thường tự inject:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-8b9871c4dc91e280-01
~~~

`parent-id` ở đây thuộc **outbound client span** đang truyền. Nếu dùng auto-instrumentation, không nên:

- Tạo thêm một CLIENT span bao quanh cùng network call nếu sẽ làm trace có span trùng.
- Đặt lại `traceparent` bằng một ID cố định từ config.
- Dùng mutable global context chung cho các requests đồng thời.
- Ghi nguyên header Authorization/baggage nhạy cảm vào span attributes.

### 10.4. Nếu inbound traceparent bị thiếu

Ví dụ:

~~~text
Client không gửi traceparent
Gateway khởi tạo trace T1
Order Service nhận traceparent của T1
Inventory Service tiếp tục trace T1
~~~

Hệ thống có thể vẫn dựng trace đầy đủ từ điểm bắt đầu quan sát được. **Không có incoming context không phải lỗi request**.

### 10.5. Nếu inbound traceparent bị giả mạo hoặc quá dài

Với các public endpoints, cần:

- Parse theo format và giới hạn chuẩn của propagation.
- Không chép unvalidated tracing header vào logs.
- Không phản chiếu nguyên giá trị vào lỗi.
- Strip/replace fields không được tin.
- Có thể start một **new trusted root trace** và ghi liên hệ tối thiểu nếu policy cho phép.

Trong kiến trúc multi-tenant, không nên gắn **baggage do client gửi** vào resource/authorization context.

## 11. gRPC: truyền ngữ cảnh qua metadata, không cần đổi message schema

### 11.1. gRPC metadata là kênh tương ứng

Một gRPC call có metadata:

~~~text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-8b9871c4dc91e280-01
tracestate: vendor1=opaque-value
x-correlation-id: corr-7dd2a8e3d5
authorization: Bearer <redacted>
~~~

gRPC metadata mang thông tin bổ sung ngoài protobuf request/response messages. Các header names được sử dụng trong gRPC metadata thường ở dạng **lowercase**, và các quy tắc hợp lệ/giới hạn metadata phụ thuộc HTTP/2 và framework.

Nếu gRPC server chưa có instrumentation, traceparent trong metadata **không tự tạo spans**. Cần propagator/interceptor lấy context, tạo SERVER span và inject lại cho outbound calls.

### 11.2. Interceptor xử lý context xuyên middleware

~~~text
grpcServerInterceptor(call, metadata):
    extracted = propagator.extract(metadata)
    context = applyTraceTrustPolicy(extracted)
    span = tracer.startSpan("grpc.server", context)

    try:
        with context.withSpan(span):
            return next(call)
    finally:
        span.end()
~~~

Đây là pseudocode. Tên SDK APIs khác nhau theo ngôn ngữ/phiên bản. Trong môi trường async, context phải được gắn đúng lifetime của RPC/stream, không kết thúc span sớm khi coroutine còn chạy.

### 11.3. Một gRPC RPC có thể tạo nhiều spans?

Có thể có:

- CLIENT span ở caller.
- SERVER span ở callee.
- Database spans và downstream spans bên trong callee.

Với streaming RPC, việc xác định **duration và events** phải thống nhất: span có thể kéo dài theo stream lifetime hoặc operation semantics của instrumentation; không so latency trực tiếp với unary RPC nếu nghĩa phép đo khác.

### 11.4. Deadline không phải trace context

gRPC hỗ trợ deadline/timeout ở cấp RPC. Deadline có thể được propagate theo cơ chế gRPC riêng, trong khi trace context mang identity/relationships.

Đừng đặt thời hạn xử lý vào `tracestate` hoặc `baggage` rồi coi đó là deadline được server thực thi. **Observability metadata không thay execution control**.

## 12. Async message: ngữ cảnh đi từ HTTP đến broker và consumer

### 12.1. Vì sao async dễ đứt trace?

Một request HTTP có thể kết thúc ở 202 ngay sau khi enqueue:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Order API
    participant B as Broker
    participant W as Worker
    C->>O: POST /v1/orders
    O->>B: Publish OrderRequested + trace metadata
    O-->>C: 202 + operationId
    Note over O,W: HTTP request đã xong
    B->>W: Deliver event sau 30 giây
    W->>W: Process and update operation
~~~

Nếu producer không đưa **trace context vào message metadata**, worker có thể mở một trace mới mà không có liên hệ với HTTP request gốc.

### 12.2. Message metadata và business payload phải phân biệt

Payload nghiệp vụ:

~~~json
{
  "eventId":"EVT-81",
  "eventType":"OrderRequested",
  "operationId":"OP-91",
  "tenantId":"ACME",
  "orderId":"ORD-81"
}
~~~

Message metadata:

~~~text
traceparent = 00-4bf92f3577b34da6a3ce929d0e0e4736-8b9871c4dc91e280-01
tracestate = vendor1=opaque-value
correlation_id = corr-7dd2a8e3d5
~~~

Các tên metadata này **phụ thuộc broker/instrumentation**, không phải tất cả message brokers tự hiểu `traceparent`. Một số transports có header map, số khác dùng attributes/properties và cần adapter. Không nhúng trace context vào body nghiệp vụ nếu metadata channel có sẵn và dễ giữ ổn định; nếu buộc phải đưa vào envelope, phải ghi rõ contract/version.

### 12.3. Producer span và consumer span

Trong message tracing, có thể tạo:

- **PRODUCER span** cho publish.
- **CONSUMER/RECEIVE/PROCESS spans** tùy instrumentation/messaging semantic conventions.
- Parent-child relationship hoặc **span link** để nối producer với consumer.

Không mặc định **mọi consumer đều là child trực tiếp của HTTP SERVER span**. Khi enqueue, retry, batch, fan-in và delayed delivery xuất hiện, mô hình quan hệ có thể cần span links để biểu diễn đúng.

### 12.4. Độ trễ broker và xử lý khác nhau

Nếu enqueue xong trong 20 ms nhưng worker chạy sau 45 giây:

~~~text
Producer publish latency: 20 ms
Queue dwell time:         ~45 seconds
Worker processing:        120 ms
~~~

Một trace có thể giúp điều tra, nhưng chỉ khi có instrumentation/message timestamps hoặc metrics cho **queue age/lag**. Không suy queue dwell chỉ bằng duration của worker span.

### 12.5. Đừng dùng trace IDs làm event deduplication keys

Một event business có `eventId` và `operationId`. Trace ID có thể khác khi event được replay hoặc reprocessed. Deduplication/idempotency của consumer cần event/operation identity và business policy, không dựa vào trace ID.

## 13. Parent–child hay span links trong xử lý bất đồng bộ?

### 13.1. Parent–child phù hợp khi có một nguyên nhân rõ ràng

Nếu một HTTP client span gửi request trực tiếp đến server nhận, quan hệ parent–child thể hiện **đường gọi trực tiếp** khá tự nhiên.

~~~text
Orders CLIENT span -> Payments SERVER span
~~~

### 13.2. Span link phù hợp khi có nhiều ngữ cảnh

Một worker có thể:

- Xử lý batch gồm 100 events từ nhiều producers.
- Hợp nhất kết quả từ nhiều queues.
- Replay một event cũ.
- Retry cùng job sau vài phút.

Một span chỉ có thể có một parent trực tiếp theo mô hình cây, nhưng nó có thể có **nhiều span links** tới các span contexts liên quan.

~~~mermaid
flowchart TD
    A["Trace A<br/>OrderRequested"] --> PA["Producer span A"]
    B["Trace B<br/>PaymentConfirmed"] --> PB["Producer span B"]
    PA -. "link" .-> C["Batch consumer PROCESS span"]
    PB -. "link" .-> C
~~~

Ví dụ này biểu diễn **liên hệ**, không nhất thiết nối hai traces thành một trace ID duy nhất. Tùy SDK, collector và UI, span links có thể được hiển thị khác parent-child edges.

### 13.3. Khi không nên tạo một trace kéo dài vô hạn

Giả sử một order được tạo hôm nay, email gửi ngày mai, reconciliation chạy tuần sau. Nếu cố gắn tất cả dưới một trace parent liên tục, trace có thể:

- Quá lớn.
- Khó áp retention/sampling.
- Gây timeline khó phân tích.
- Bị phân mảnh vì telemetry backend có giới hạn.

Có thể tạo các **traces độc lập cho từng giai đoạn** và dùng operation ID/log fields/span links để nối chúng.

### 13.4. Chọn chiến lược và document nó

| Workload | Quan hệ thường cân nhắc | Lưu ý |
| --- | --- | --- |
| HTTP synchronous RPC | Parent–child | Truyền context đúng current span |
| Một message xử lý gần ngay sau publish | Parent–child hoặc link tùy conventions | Kiểm tra vendor/instrumentation |
| Batch nhiều messages | Links tới từng producer context | Giới hạn số links |
| Replay/retry sau thời gian dài | New root + link/reference | Operation ID vẫn cần |
| Fan-in từ nhiều HTTP requests | Links hoặc trace mới | Không giả vờ có một parent duy nhất |

Điểm quan trọng là **phản ánh quan hệ thực**, không gắn mọi thứ vào một trace chỉ để UI trông liên tục.

## 14. Fan-out song song: cùng trace ID nhưng nhiều nhánh

### 14.1. Một Order Service gọi hai dependencies

~~~mermaid
sequenceDiagram
    participant O as Order Service
    participant I as Inventory Service
    participant P as Payment Service
    par Inventory
        O->>I: Reserve stock + child span
        I-->>O: Reserved
    and Payment
        O->>P: Authorize payment + child span
        P-->>O: Authorized
    end
    Note over O: Chờ cả hai kết quả theo business policy
~~~

Nếu cả hai outbound calls mang **cùng trace ID** nhưng **khác parent/span ID**, tracing UI có thể biểu diễn chính xác hai nhánh.

### 14.2. Không dùng chung mutable span context giữa threads một cách sai

Trong ngôn ngữ có thread-local context hoặc async-local storage, hãy bảo đảm:

- Mỗi task giữ context của request đang xử lý.
- Client span được tạo đúng parent.
- Không chèn traceparent của request trước vào request hiện tại.
- Cancellation/exception không để context “rò” sang task tiếp theo.

Nếu gateway đang xử lý 10.000 requests đồng thời, một biến toàn cục như:

~~~text
currentTraceId = incomingRequest.traceId
~~~

không được dùng làm nguồn duy nhất cho mọi request. **Context phải có scope theo execution**, không phải biến global mutable.

### 14.3. Context không tự chuyển qua mọi async boundary

Auto instrumentation có thể hỗ trợ common frameworks, nhưng một số chỗ như:

- Scheduled executor.
- Custom coroutine dispatcher.
- Background thread tự tạo.
- Callback không qua context-aware wrapper.
- Message handler do thư viện riêng điều phối.

có thể mất context. Test phải chạy thật qua boundary đó, không chỉ unit test một synchronous function.

### 14.4. Trace giúp nhận diện critical path

Nếu Inventory ~60 ms, Payment ~350 ms và cả hai chạy song song, Payment nằm trên critical path của giai đoạn fan-out. Nhưng nếu tracing thiếu CLIENT span của Payment do context bị mất, người vận hành có thể kết luận sai “Order Service chậm 350 ms”.

**Tính đủ của spans và semantic conventions** quan trọng không kém việc truyền đúng trace ID.

## 15. Retries: một logical call có thể có nhiều attempts

### 15.1. Retry cùng dependency

~~~text
Order Service -> Payment attempt #1 -> timeout
              -> backoff
              -> Payment attempt #2 -> HTTP 200
~~~

Có thể biểu diễn:

~~~text
Logical payment operation
  +-- HTTP CLIENT attempt #1 (timeout)
  +-- HTTP CLIENT attempt #2 (200)
~~~

Nhờ đó traces phân biệt **một thao tác logic** với **hai lần gọi network**.

### 15.2. Mỗi attempt có thể có span riêng

Một instrumentation có thể tạo một CLIENT span cho mỗi HTTP attempt. Một thư viện retry cũng có thể tạo span cấp cao cho logical call, các attempt là children hoặc events. Cần document instrumentation để không **đếm duration trùng**.

### 15.3. Retry giữ hay thay correlation ID?

Không có một quy tắc duy nhất:

- Nếu correlation ID đại diện **workflow**, retries có thể giữ ID chung.
- Nếu request ID đại diện **mỗi attempt**, tạo ID mới.
- Trace ID có thể tiếp tục trong một request còn sống hoặc tạo trace mới khi retry do client sau vài phút.

Điều cần có là **khả năng nối về operation ID** và phân biệt attempts.

### 15.4. Trace không thực thi idempotency

Không dùng cùng traceparent để thay `Idempotency-Key`. Nếu server timeout sau commit, **trace ERROR** không chứng minh rollback. Phải dùng operation record, idempotency store và trạng thái giao dịch.

### 15.5. Retry amplification

Nếu gateway retry 3 lần, Order Service retry Payment 3 lần, SDK Payment cũng retry 3 lần, số attempts có thể tăng theo tích các tầng. Tracing giúp thấy amplification, nhưng **không tự ngăn nó**.

Vận hành cần retry budget, backoff, jitter, deadline, circuit breaker và phân định **tầng nào được quyền retry**.

## 16. Deadlines, timeouts và cancellation trong trace

### 16.1. Timeout là một quan sát, không luôn là trạng thái nghiệp vụ

Ví dụ:

~~~http
HTTP/1.1 504 Gateway Timeout
X-Correlation-ID: corr-7dd2a8e3d5
~~~

Gateway chỉ có thể xác nhận **không nhận được response upstream đúng thời hạn**. Order có thể đã được lưu và event đã publish. Vì vậy điều tra cần:

- Correlation ID/trace ID để tìm đường đi.
- Operation ID để tra cứu trạng thái bền vững.
- Idempotency key để retry cùng ý định.

### 16.2. Spans có thể kết thúc ở nhiều thời điểm

~~~text
Client gives up at T+1000ms
Gateway stops waiting at T+1100ms
Order Service continues until T+1300ms
Payment Provider commits at T+1250ms
~~~

Một trace có thể cho thấy các spans kết thúc khác nhau. **Client cancellation không đồng nghĩa downstream transaction rollback**.

### 16.3. Deadline context khác trace context

Một timeout/deadline có thể được truyền qua HTTP/gRPC theo **application protocol** riêng. Traceparent giúp **quan sát**, không mang deadline của request. Có thể ghi deadline/remaining budget dưới dạng span attributes có kiểm soát để điều tra, nhưng đừng dùng trace flags làm công cụ điều khiển thời gian.

### 16.4. Quan sát cancellation

Với thư viện hỗ trợ, ghi:

- Request canceled/timeout outcome.
- Latency spent before cancellation.
- Downstream work continued or canceled theo thiết kế.
- Result reconciliation later.

Đừng ghi status code giả cho mọi cancellation nếu server không có HTTP response thực tế; một số proxy dùng mã nội bộ/vận hành riêng (ví dụ 499), không phải tất cả đều theo cùng semantics.

## 17. Structured logging với correlation ID và trace ID

### 17.1. Vì sao logs cần cấu trúc?

Log tự do:

~~~text
Something went wrong!
~~~

khó tra cứu. Structured log:

~~~json
{
  "timestamp":"2026-11-27T09:30:00Z",
  "level":"ERROR",
  "service.name":"orders-service",
  "environment":"production",
  "message":"Payment dependency timed out",
  "correlation_id":"corr-7dd2a8e3d5",
  "request_id":"req-ord-81",
  "trace_id":"4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id":"8b9871c4dc91e280",
  "operation_id":"OP-91",
  "http.route":"POST /v1/orders",
  "http.response.status_code":504,
  "dependency":"payment",
  "error.code":"DOWNSTREAM_TIMEOUT"
}
~~~

Giá trị ở đây là ví dụ về schema logs, **không phải mọi keys đều là tên bắt buộc theo chuẩn**. Nên chọn một naming convention thống nhất và cấu hình collector/indexer để tra cứu hiệu quả.

### 17.2. Dùng route template, không đưa raw URLs chứa PII vào metric labels

Nên:

~~~text
http.route = POST /v1/orders/{orderId}
~~~

thay vì:

~~~text
http.target = /v1/orders/ORD-ACME-A-81?email=alice@example.invalid
~~~

vì raw URL có thể chứa ID/PII và tạo cardinality cao. Raw URL trong debug logs nếu thật sự cần phải có policy redaction, retention và access control.

### 17.3. Logs, spans và metrics có chức năng khác nhau

| Tín hiệu | Dùng để trả lời | Ví dụ |
| --- | --- | --- |
| **Logs** | Chuyện gì đã được ghi tại một điểm? | Error code, operation ID, exception loại nào |
| **Traces** | Các bước nào liên hệ, chậm ở đâu? | Gateway → Orders → Payment |
| **Metrics** | Tình trạng tổng thể theo thời gian? | RPS, error rate, p95 latency, queue lag |

Không thay metrics bằng việc đếm một số logs được sampling, không thay business audit bằng trace sampling.

### 17.4. Correlation trên log index

Một quy trình điều tra:

~~~text
Support receives corr-7dd2a8e3d5
    |
    +--> Search logs by correlation_id
    +--> Identify trace_id + operation_id
    +--> Open trace waterfall to find slow hop
    +--> Query operation store for authoritative business state
    +--> Confirm incident, response and recovery
~~~

Trace ID có thể không tồn tại trong backend (sampling/export drop), nhưng **structured logs và operation state** vẫn có thể cung cấp bằng chứng.

## 18. Metrics, SLIs và exemplar links đến traces

### 18.1. Metrics có thể có trace exemplars

Một latency histogram đo:

~~~text
http_server_request_duration_seconds
  labels:
    service=orders-service
    route=POST /v1/orders
    status_class=5xx
~~~

Một số telemetry backends hỗ trợ **exemplars**: điểm mẫu của metric có liên kết đến trace/span ID liên quan. Nhờ đó on-call có thể chọn một điểm p99 bất thường và mở trace đại diện.

### 18.2. Đừng dùng trace ID làm metric label bình thường

Sai:

~~~text
http_requests_total{
  trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
} 1
~~~

Mỗi request có trace ID gần như duy nhất, làm **time-series cardinality** bùng nổ. Trace ID nên nằm trong span/log context, hoặc exemplar link của metrics có hỗ trợ, không làm một chiều phân nhóm cho mọi metric.

### 18.3. Metrics nên trả lời câu hỏi khác traces

| Metric | Điều tra sự cố |
| --- | --- |
| Error rate theo route/status | API có tăng lỗi không? |
| Latency histogram p50/p95/p99 | Độ trễ phân phối thay đổi ra sao? |
| Dependency timeout rate | Chặng downstream nào có vấn đề? |
| Retry attempts per logical call | Có retry amplification không? |
| Queue lag/age | Worker có nhận quá muộn không? |
| Dropped spans/logs | Observability có bị mất dữ liệu không? |
| Sampling/export success rate | Có đủ traces để điều tra không? |

### 18.4. Dùng exemplars và IDs có kiểm soát truy cập

Một link tới trace trên dashboard có thể chứa trace ID. Dashboard vẫn phải có **authentication, authorization và retention policy** của nó. Biết trace ID không có nghĩa người xem được quyền đọc mọi attributes hoặc logs của trace.

## 19. OpenTelemetry ở mức khái niệm: API, SDK, propagator và collector

Một kiến trúc observability có thể dùng OpenTelemetry:

~~~mermaid
flowchart LR
    A["App instrumentation"] --> B["OpenTelemetry API / SDK"]
    B --> C["Exporter"]
    C --> D["Collector"]
    D --> E["Tracing backend"]
    B --> F["Logs / metrics pipeline"]
~~~

### 19.1. Vai trò của các thành phần

| Thành phần | Vai trò |
| --- | --- |
| **Instrumentation** | Ghi nhận HTTP/database/message activity dưới dạng spans/metrics/logs |
| **Context propagation** | Extract/inject W3C trace context và baggage qua boundaries |
| **Tracer/SDK** | Tạo spans, sampling, processors, export |
| **Collector** | Nhận, xử lý, lọc, batch, định tuyến/export telemetry |
| **Backend** | Lưu/index/hiển thị traces, logs, metrics theo khả năng |

Một ứng dụng có thể triển khai chỉ một phần: ví dụ instrument HTTP nhưng chưa instrument broker. Khi ấy trace **đứt ở async boundary** dù service đã dùng OpenTelemetry SDK.

### 19.2. Tên semantic conventions có thể đổi theo phiên bản

Các attribute names và instrumentation defaults có thể thay đổi giữa OpenTelemetry releases. Khi triển khai thật, phải dùng **tài liệu đúng phiên bản SDK/instrumentation đang chạy** để chọn:

- HTTP server route naming.
- Messaging consumer/producer attributes.
- Database spans.
- Error status và exception recording.
- Sampling/propagator configuration.

Bài này mô tả **nguyên lý hợp đồng**, không ràng buộc vào API function/SDK version cụ thể.

### 19.3. Không coi OTel Collector là nguồn business truth

Collector/trace backend có thể:

- Buffer và xuất chậm.
- Drop telemetry do tài nguyên.
- Sampling.
- Retention ngắn.
- Không nhận trace của một lỗi rất sớm.

Vì vậy hãy dùng trace để **quan sát/điều tra**, còn operation record, event store, database và audit log phù hợp để xác minh kết quả nghiệp vụ.

## 20. Sampling: vì sao một request có ID nhưng trace có thể không xuất hiện?

### 20.1. Trace context tồn tại khác với span đã được lưu

Một ứng dụng có thể tạo/propagate trace context cho mọi request, nhưng chỉ ghi và export một phần traces. Do đó:

~~~text
Request received    -> yes
Trace ID assigned    -> yes
traceparent outgoing -> yes
Trace visible in UI  -> maybe
~~~

Không nên nói “thấy trace ID nghĩa là mọi spans đã được lưu”.

### 20.2. Head-based sampling

Một số sampler quyết định ghi span/trace **sớm** khi trace bắt đầu, dựa trên xác suất, parent decision hoặc rules.

Ví dụ:

~~~text
Head sampling:
  10% request traces recorded
  90% are not fully recorded
~~~

Con số 10% chỉ là ví dụ, không phải mức khuyến nghị phổ quát. Nếu sampling ở ingress không xét loại lỗi, một request hiếm nhưng rất quan trọng vẫn có thể không có trace đầy đủ.

### 20.3. Parent-based sampling và remote sampled flag

Khi một service nhận traceparent, SDK có thể dùng **parent-based sampler** để tuân theo hoặc tham khảo sampled flag từ upstream. Nhưng chính sách tracing có thể khác theo môi trường và trust boundary.

Không biến bit sampled thành **lệnh của client** buộc backend phải thu thập mọi span. Với client public, việc luôn gửi `trace-flags:01` có thể làm tăng tải observability nếu hệ thống tin mọi quyết định sampling từ bên ngoài.

### 20.4. Tail-based sampling

Một backend/collector có thể giữ thông tin spans trong một khoảng xử lý rồi quyết định có lưu trace theo kết quả:

- HTTP 5xx.
- Latency cao.
- Error span.
- Endpoint quan trọng.
- Một tỷ lệ traces bình thường để làm baseline.

Ưu điểm: dễ giữ lại những traces hữu ích. Đổi lại, tail sampling có:

- Chi phí memory/buffer.
- Yêu cầu route spans cùng trace tới thành phần ra quyết định.
- Độ trễ xuất trace.
- Nguy cơ không đủ spans khi một số dịch vụ không gửi hoặc trace đến muộn.

Không hứa tail sampling lưu **100% các lỗi** nếu infrastructure còn giới hạn hoặc trace đã bị drop trước khi sampler thấy.

### 20.5. Sampling và metrics độc lập tương đối

Một metrics counter/histogram nên đo theo luồng telemetry phù hợp, không suy tổng số requests chỉ từ số traces sampled. Khi thay sampling policy, điều tra viên cần biết vì sao:

~~~text
Metric: 10.000 requests
Trace UI: 500 traces
~~~

không phải hệ thống “mất 9.500 requests”. Số liệu thực tế còn phụ thuộc instrumentation/export và sampling.

### 20.6. Những điều cần document

- Sampling decision được đưa ở tầng nào?
- Có áp parent-based sampling không?
- Có tail sampling hay not?
- Có rule ưu tiên traces lỗi/high latency không?
- Rate/limits cho public traffic?
- Telemetry bị drop khi collector overload được giám sát thế nào?
- Hệ thống có cần forensic/audit records **không sampling** riêng?

**Audit trail và tính đúng của giao dịch không được phụ thuộc vào một trace sampled.**

## 21. Bảo mật trust boundaries: context không phải dữ liệu đáng tin

### 21.1. Tracing headers có thể do caller tạo

Một client có thể tự đặt:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
X-Correlation-ID: corr-same-as-another-client
baggage: tenant=BETA,role=admin
~~~

Kể cả khi `traceparent` **đúng format**, caller vẫn có thể giả mạo ID hoặc lặp lại ID đã thấy. Server không được:

- Dùng trace ID để mở dữ liệu tenant BETA.
- Ghi role trong baggage thành authenticated principal.
- Trả logs của người khác chỉ vì biết correlation ID.
- Tin rằng sampled flag từ client phải được thực hiện vô điều kiện.

### 21.2. Bốn ranh giới cần kiểm tra

| Boundary | Rủi ro | Biện pháp |
| --- | --- | --- |
| Internet → Gateway | Spoof headers, oversized baggage, sampling abuse | Validate, limits, regenerate/strip khi cần |
| Gateway → Internal Service | Client-supplied identity headers được chuyển như trusted | Strip trước khi inject context đáng tin |
| Service → Third Party | Baggage/attributes lộ PII/tenant metadata | Allowlist/strip outbound metadata |
| Internal logs/traces → Support UI | Người xem trace có thể đọc dữ liệu nhạy cảm | AuthZ, redaction, retention, audit truy cập |

### 21.3. Restart trace ở boundary không làm mất nhu cầu điều tra

Một gateway có thể chọn:

~~~text
Untrusted incoming trace T_client
             |
             v
Trusted internal trace T_internal
~~~

Nếu policy cho phép, có thể ghi **sanitized linkage** hoặc span link để giữ khả năng điều tra. Nhưng không đưa raw untrusted context lên mọi downstream services như credential hay tenant binding.

### 21.4. Cross-tenant trace collision/poisoning

Giả sử hai tenant public cùng gửi một trace ID có chủ đích. Tracing backend có thể nhóm spans theo ID ấy, tạo một trace chứa spans của **nhiều tenant**.

Không nên chỉ dựa vào trace ID để thực thi **tenant isolation** trong hệ thống observability. Biện pháp có thể gồm:

- Trust policy tạo trace root mới tại ingress public.
- Tenant-aware access control với metadata do hệ thống tin cậy cung cấp.
- Không dùng tenant ID do baggage client gửi làm phân quyền.
- Ràng buộc access đến logs/traces theo policy của tổ chức.

### 21.5. Correlation ID có thể là nguồn log injection

Nếu server log:

~~~text
INFO request=<raw-client-x-correlation-id>
~~~

và client đưa ký tự xuống dòng/control, log text-based có thể bị chèn dòng giả. Cần parse/validate/escape, giới hạn độ dài và dùng structured logging thay vì nối chuỗi thô.

### 21.6. Không dùng trace ID làm secret hay mã xác minh

Trace ID và correlation ID là **diagnostic identifiers**. Chúng có thể xuất hiện trong response headers, support tickets hoặc URLs tới dashboard. Không dùng chúng như:

- Mật khẩu.
- Bearer token.
- Session ID.
- HMAC signature.
- Mã phê duyệt payment.
- Thay thế idempotency/operation ownership.

## 22. Quyền riêng tư: span attributes và baggage có thể rò dữ liệu

### 22.1. Những trường không nên xuất hiện trong telemetry thông thường

- Authorization bearer token.
- API key, secret, session cookie.
- Password hoặc mã OTP.
- Số thẻ thanh toán, thông tin định danh nhạy cảm.
- Full request/response body chứa PII.
- Raw URL có query chứa email, phone hoặc token.
- Baggage chứa tên người dùng, tenant bí mật hoặc dữ liệu khách hàng.

Một span:

~~~json
{
  "http.request.header.authorization":"Bearer eyJ...",
  "http.request.body":"{\"creditCard\":\"...\"}"
}
~~~

là **anti-pattern minh họa**, không được copy dữ liệu thật vào traces.

### 22.2. Dùng route template và mã kết quả có giới hạn

Tốt hơn:

~~~json
{
  "http.request.method":"POST",
  "http.route":"/v1/orders",
  "http.response.status_code":422,
  "error.code":"INVALID_ORDER",
  "service.name":"orders-service"
}
~~~

Đối với endpoint có dynamic ID, dùng template:

~~~text
http.route: /v1/orders/{orderId}
~~~

thay vì raw path mang ID người dùng. Nếu việc điều tra cần resource/operation ID, phải có retention và quyền xem phù hợp; không đưa raw identifier vào **metric labels**.

### 22.3. Cardinality và chi phí

| Attribute | Metric label mặc định? | Vì sao? |
| --- | --- | --- |
| `http.route` template | Thường phù hợp | Số route hữu hạn |
| `http.response.status_code` | Thường phù hợp | Tập giá trị giới hạn |
| `service.name` | Thường phù hợp | Danh sách services có quản lý |
| `trace_id` | Không | Gần như duy nhất mỗi trace |
| `span_id` | Không | Gần như duy nhất mỗi span |
| `correlation_id` | Không | Có thể duy nhất mỗi request |
| `user.email` | Không, và thường không nên thu thập | PII, cardinality cao |
| `order_id` | Không làm label tổng quát | Cardinality cao và nhạy cảm theo ngữ cảnh |

### 22.4. Sampling không phải biện pháp bảo mật

Không thể nói “chỉ lưu 1% traces nên có thể log PII”. Một trace sampled vẫn chứa thông tin nhạy cảm; người có quyền xem hoặc hệ thống bị xâm nhập có thể thấy. Bảo vệ phải bắt đầu từ **data minimization/redaction**.

### 22.5. Retention và quyền xem

Nên phân biệt:

- Metrics có retention theo SLO/operations.
- Traces có retention theo chi phí và rủi ro.
- Logs có retention theo điều tra và chính sách tổ chức.
- Audit records có yêu cầu tính đầy đủ, bảo vệ và retention riêng.

Không mặc định mọi trace/log thuộc cùng bộ quyền như business API. Tracing platform phải có **access controls, tenant boundaries, audit và deletion policy** phù hợp.

## 23. Observability đa tenant: không trộn trace của khách hàng

### 23.1. Tenant ID có thể cần cho phân loại sự cố

On-call có thể cần biết một lỗi chỉ ảnh hưởng tenant ACME. Nhưng đặt raw `tenantId` vào mọi metric label có thể:

- Gây cardinality cao nếu có hàng trăm nghìn tenants.
- Lộ thông tin khách hàng.
- Tạo chi phí lưu trữ khó kiểm soát.

Có thể dùng:

- Bounded tags như `tenant_tier=premium`, `region=apac`.
- Trace/log metadata tenant chỉ khi đã **xác minh từ trusted context**.
- Cơ chế tra cứu tenant trong hệ thống điều tra có phân quyền.

### 23.2. Không lấy tenant từ baggage người gọi để phân quyền trace UI

Sai:

~~~text
incoming baggage: tenant=ACME
tracing backend stores tenant=ACME
support authorization uses that as tenant ownership
~~~

Nếu caller BETA tự gắn `tenant=ACME`, trace có thể bị phân vùng sai. **Telemetry tenant metadata phải đến từ nguồn tin cậy**, không từ baggage untrusted.

### 23.3. Redact và filter ở nhiều lớp

Có thể có:

1. Instrumentation chọn attributes an toàn trước khi export.
2. SDK processors lọc key nhạy cảm.
3. Collector lọc/thay giá trị theo policy.
4. Backend index/search giới hạn quyền.
5. Dashboard che fields trong UI.

**Lọc ở UI sau khi dữ liệu đã lưu không đủ** nếu mục tiêu là không lưu secrets. Ưu tiên giảm dữ liệu từ nguồn.

### 23.4. Trace context không phá tenant boundary trong API

Một request cùng trace ID với request của tenant khác vẫn phải trải qua:

~~~text
authenticate principal
authorize operation
authorize resource & tenant
execute business logic
~~~

Không có ngoại lệ cho “span là child của service đã được tin”. Actor/service identity và user delegation phải được kiểm tra ở mỗi security boundary.

## 24. Đồng bộ thời gian và span timestamps: cẩn trọng với clock skew

### 24.1. Thời gian trên nhiều máy không tuyệt đối khớp

Gateway, Orders và Payment có thể dùng những đồng hồ hệ thống khác nhau. Nếu một host nhanh 30 ms và host khác chậm 20 ms, trace UI có thể hiển thị child span “bắt đầu trước parent” dù thứ tự gửi–nhận đúng.

Không kết luận ngay đây là request gửi ngược thời gian. Cần xem:

- NTP/clock synchronization.
- Timestamps và span relationships.
- Monotonic duration đo trong cùng process.
- Network latency và exporter delays.

### 24.2. Duration và timestamp tuyệt đối khác nhau

| Dữ liệu | Ý nghĩa | Hạn chế |
| --- | --- | --- |
| Span start/end timestamp | Vị trí trên timeline đa hệ thống | Có thể lệch clock |
| Span duration | Thời gian hoạt động của span | Có thể chịu cách SDK đo/end span |
| HTTP client latency | Thời gian caller đợi RPC | Bao gồm network/queue tùy đo |
| Queue age | Message chờ từ publish đến process | Cần timestamps đáng tin |

### 24.3. Đừng dùng trace clock để quyết định transaction order

Nếu hệ thống cần bảo đảm thứ tự thanh toán/ghi dữ liệu, phải dùng transaction versions, sequence numbers hoặc business event ordering. Trace timestamps là **bằng chứng quan sát**, không thay source-of-truth ordering.

### 24.4. Spans bị export trễ không có nghĩa execution trễ

Một span kết thúc lúc 09:00:00 nhưng được collector nhận lúc 09:00:15 vì batch export. **Ingestion timestamp** không đồng nghĩa span execution time. Khi phân tích incident, cần phân biệt hai thời điểm.

## 25. Kiểm thử propagation: assert quan hệ, không chỉ header có mặt

### 25.1. Test cơ bản

~~~text
Given a valid traceparent and correlation ID at ingress
When Gateway calls Orders and Orders calls Inventory
Then:
  all relevant spans share the expected trace_id if continuing trace
  each new span has a fresh valid span_id
  child spans link to the correct immediate parent context
  HTTP logs include the configured correlation ID
~~~

Test không chỉ kiểm tra:

~~~text
header traceparent exists
~~~

vì một header **sai format hoặc stale span ID** vẫn có thể tồn tại.

### 25.2. Test format W3C

Các trường hợp:

| Inbound `traceparent` | Kiểm tra |
| --- | --- |
| Không có | Start new trace theo policy |
| Valid version `00` | Parse và tiếp tục/new theo trust policy |
| Trace ID toàn 0 | Không dùng làm valid parent |
| Parent ID toàn 0 | Không dùng làm valid parent |
| Trace ID ngắn/dài sai | Không parse như valid v00 |
| Flags có giá trị hợp lệ | Sampled bit được hiểu đúng |
| Version không hỗ trợ | Xử lý theo W3C version parsing rules/policy, không crash |
| Control chars trong header | Reject/sanitize |
| Header quá dài | Giới hạn resource và safe failure |
| Tracestate/baggage không hợp lệ | Không để phá business request hoặc log injection |

Không viết parser thủ công không đầy đủ nếu SDK/propagator tiêu chuẩn đã có; các test vẫn cần kiểm tra **cấu hình thực tế**.

### 25.3. Test per-hop span IDs

~~~text
Gateway SERVER span_id           = G
Gateway CLIENT (Orders) span_id  = C
Orders SERVER span_id            = S
Orders CLIENT (Inventory) span_id= I
Inventory SERVER span_id         = V
~~~

Trong một mô hình auto-instrumentation thông thường:

~~~text
Orders SERVER span parent = Gateway CLIENT (Orders) context C
Inventory SERVER span parent = Orders CLIENT (Inventory) context I
~~~

Không bắt buộc tên spans/position y hệt nếu instrumentation có mô hình khác, nhưng phải **có quan hệ hợp lý** và không xuất hiện span ID trùng do dùng ID cố định.

### 25.4. Test khi request đi qua async boundary

~~~text
Given Order API publishes OrderRequested
When worker consumes event later
Then:
  worker can correlate to originating operation/event
  trace relation follows selected parent/link policy
  message metadata carries valid propagation context if promised
  eventId/operationId still used for dedup/status, not trace_id
~~~

### 25.5. Test fan-out cùng trace ID

Gọi Inventory và Payment **song song**:

- Hai client spans có span IDs khác.
- Không dùng parent ID của task A cho task B vì mutable global context bị ghi đè.
- Nếu cùng logical trace, cả hai nằm cùng trace ID.
- Response/error paths đều end spans đúng.

### 25.6. Test retry attempts

Với hai HTTP attempts:

- Có đủ thông tin để biết **attempt #1 timeout, attempt #2 succeed**.
- Không nhân đôi logical operation trong business record.
- Correlation ID chung hoặc mapping theo policy.
- Trace sampling không làm test flake khi kiểm tra span count; trong môi trường test có thể dùng **deterministic sampling** và in-memory exporter.

## 26. Kiểm thử observability khi xử lý lỗi và yêu cầu bị từ chối

### 26.1. Khi authentication thất bại

Một request không token có thể bị chặn trước handler. Vẫn nên có đủ telemetry tối thiểu:

~~~json
{
  "service":"api-gateway",
  "outcome":"authentication_failed",
  "http_status":401,
  "correlation_id":"corr-new-81",
  "route":"/v1/orders"
}
~~~

Không log raw credential. Không đưa claims chưa verify vào log như thể đã xác thực.

### 26.2. Khi authorization thất bại

Ví dụ BETA caller yêu cầu order ACME:

~~~text
AuthN: valid
AuthZ: deny cross-tenant
HTTP: 403 or 404 per contract
Telemetry:
  policy_decision = deny
  reason_category = cross_tenant
  trace_id = T
  operation = order.read
~~~

Nếu logging tenant/entity identifiers, cần chính sách phân quyền/retention phù hợp. Không trả lý do chi tiết “Order ACME thuộc Alice” cho caller không được phép xem.

### 26.3. Khi service timeout

Test:

- Client span ghi timeout đúng.
- Parent span có outcome/latency đúng.
- Correlation ID vẫn có trong logs.
- Response có request ID theo contract.
- Operation status không bị suy đoán “failed” chỉ vì trace có ERROR.

### 26.4. Khi process crash trước khi end span

Một span có thể không được export nếu process chết. Không vì thế bắt instrumentation **đồng bộ ghi telemetry trên critical path của mọi nghiệp vụ** đến mức làm giảm reliability. Cần chọn buffering/export policy phù hợp và có **business audit/operation state** đáng tin riêng.

### 26.5. Khi queue bị xử lý lại

Test duplicate delivery:

~~~text
eventId EVT-81 delivered twice
worker attempt #1 trace W1
worker attempt #2 trace W2
business email should be sent once or per declared idempotency semantics
logs link attempts to EVT-81 and OP-91
~~~

Traces cho thấy số attempts; **idempotent consumer** quyết định business effect. Đừng dùng trace IDs làm dedup keys.

### 26.6. Khi tracing backend không sẵn sàng

Kỳ vọng:

- Business request không phụ thuộc đồng bộ vào backend tracing nếu không có yêu cầu đặc biệt.
- SDK/exporter có giới hạn memory/buffer/backpressure.
- Dropped spans được đo.
- Không xảy ra crash/vòng retry không giới hạn vì exporter outage.

Đây là một yêu cầu vận hành **quan trọng nhưng tách biệt** với khả năng parse traceparent.

## 27. Test matrix: đầu vào, expected propagation và security

| Case | Input/đường đi | Expected |
| --- | --- | --- |
| 1 | Request không `traceparent` | New root context, business request vẫn chạy |
| 2 | Valid v00 traceparent | Extract/propagate theo trust policy |
| 3 | Invalid trace ID toàn 0 | Không tiếp nhận làm valid parent |
| 4 | Invalid parent ID toàn 0 | Không tiếp nhận làm valid parent |
| 5 | Correlation ID thiếu | Tạo ID mới nếu contract yêu cầu |
| 6 | Correlation ID quá dài/ký tự điều khiển | Regenerate/reject theo policy, không log injection |
| 7 | Client gửi cùng trace ID cho hai tenants | Không ghép quyền/truy cập dữ liệu giữa tenants |
| 8 | Baggage có `role=admin` | Không tăng quyền |
| 9 | Baggage chứa secret giả | Không export/log secret ngoài policy |
| 10 | Gateway → Order HTTP | Span parent-child đúng |
| 11 | Order → Inventory HTTP | Current context được inject đúng |
| 12 | Order → Payment gRPC | Metadata mang trace context, server span liên kết |
| 13 | Fan-out song song | Không trộn span contexts giữa requests |
| 14 | Thread pool/coroutine boundary | Không mất active context |
| 15 | Broker publish/consume | Metadata/links tương ứng event và operation |
| 16 | Worker xử lý batch nhiều messages | Span links hoặc mô hình quan hệ được công bố |
| 17 | Retry cùng HTTP request | Attempts được phân biệt |
| 18 | Retry từ client sau response timeout | OperationId/idempotency vẫn nhất quán |
| 19 | 504 sau downstream commit | Trace error không làm business operation thành failed |
| 20 | AuthN 401 | Có telemetry tối thiểu, không lộ credential |
| 21 | AuthZ 403/404 | Không lộ resource/tenant trái quyền |
| 22 | Response 202 | Có operationId và correlation metadata khi contract yêu cầu |
| 23 | Polling operation | Trace riêng vẫn nối được qua operationId |
| 24 | Correlation ID trong response | Header được echo/normalize theo policy |
| 25 | Shared cache và trace IDs | Không dùng cached response cá nhân sai scope |
| 26 | Head sampling disabled | Không giả định trace backend có spans |
| 27 | Tail sampling của lỗi | Lưu traces theo rule trong điều kiện backend hoạt động |
| 28 | Collector export failure | Business xử lý độc lập; đo dropped spans |
| 29 | Clock skew giữa hosts | Không suy timing sai từ timestamp tuyệt đối |
| 30 | High-cardinality attributes | Không tạo metric label theo raw trace/user ID |
| 31 | Third-party HTTP call | Strip baggage/headers theo trust policy |
| 32 | End span exception path | Span kết thúc, error attributes được ghi an toàn |
| 33 | Background job sau 24 giờ | Không buộc một trace dài vô hạn; link qua operation ID |
| 34 | 304 conditional response | Validator không thay authorization, trace được liên kết hợp lý |
| 35 | Many concurrent requests | Không dùng global mutable correlation context |

### 27.1. Oracle kiểm thử phải độc lập với production parser

Nếu test chỉ gọi cùng function parse `traceparent` trong production code rồi so output với chính nó, một bug có thể nằm cả trong implementation và test.

Có thể dùng:

- Các **vector W3C Trace Context** đã biết.
- Trường hợp hợp lệ/không hợp lệ tự xác định theo đặc tả.
- In-memory span exporter để kiểm tra parent IDs.
- Một HTTP stub server ghi lại headers thực sự.
- Broker test consumer ghi lại message metadata.

### 27.2. Deterministic sampling trong integration test

Nếu production chỉ sample 1%, test đòi luôn có span sẽ flake. Trong môi trường test, có thể cấu hình:

~~~text
sampler = always-on
in-memory exporter
trace IDs generated per test
~~~

Điều này dành cho **test**; production sampling phải theo chi phí, privacy và operational needs.

### 27.3. Kiểm thử end-to-end không nên yêu cầu truy cập dữ liệu thật

Dùng tenants, orders, payment tokens và emails **giả**. Nếu cần test SaaS observability backend thật, phải có môi trường test, role phù hợp và dữ liệu đã sanitize.

## 28. Case study: checkout timeout nhưng order được tạo thành công

### 28.1. Bối cảnh

Giả sử hệ thống hỗ trợ tạo đơn với idempotency key:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted>
Idempotency-Key: create-order-CUS-81-2026-11-27
X-Correlation-ID: corr-checkout-81
Content-Type: application/json

{
  "customerId":"CUS-81",
  "items":[{"sku":"BOOK-42","quantity":2}]
}
~~~

Gateway khởi tạo/tiếp tục W3C trace:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Workflow:

1. Gateway nhận request.
2. Order Service kiểm tra authentication/authorization.
3. Order Service gọi Inventory và Payment.
4. Payment Provider có thể đã nhận/commit authorization nhưng response trễ.
5. Gateway hết timeout và trả 504.
6. Order Service tiếp tục ghi operation state, hoặc downstream đã commit trước khi cancellation đến.

### 28.2. Dòng thời gian giả định

~~~text
09:30:00.000  Gateway nhận POST /v1/orders
09:30:00.015  Order Service nhận request
09:30:00.040  Inventory reservation started
09:30:00.090  Inventory reservation completed
09:30:00.110  Payment authorization started
09:30:00.950  Payment Provider commits authorization
09:30:01.000  Gateway timeout -> HTTP 504
09:30:01.080  Payment Service receives delayed provider response
09:30:01.100  Order Service marks operation succeeded
09:30:01.130  Publish OrderCreated event
09:30:01.140  Notification worker may run later
~~~

Đây là **timeline giả định**, không phải log từ hệ thống thật. Đồng hồ trên các hosts có thể lệch; cần kiểm tra trace relationships, service clocks và operation records trước khi quyết định thứ tự tuyệt đối.

### 28.3. Các IDs trong sự cố

| Định danh | Ví dụ | Vai trò |
| --- | --- | --- |
| Correlation ID | `corr-checkout-81` | Tìm logs liên quan workflow |
| First request ID | `req-gw-81` | Request/attempt trả 504 |
| Trace ID | `4bf92f3577b34da6a3ce929d0e0e4736` | Dựng đường đi request và spans |
| Payment span ID | `8b9871c4dc91e280` | Xác định chặng gọi Payment |
| Operation ID | `OP-91` | Tra cứu trạng thái ghi bền vững |
| Idempotency key | `create-order-CUS-81-2026-11-27` | Nhận diện một ý định tạo đơn theo policy |
| Order ID | `ORD-81` | Resource được tạo nếu thành công |
| Event ID | `EVT-81` | Theo dõi/dedup event khi publish/consume |

Một support engineer có thể nhận **correlation ID** từ response. Một on-call engineer có thể dùng trace ID để mở timeline. Nhưng chỉ operation/resource store cho biết order cuối cùng có tồn tại hay không.

### 28.4. Structured log từ Gateway

~~~json
{
  "timestamp":"2026-11-27T09:30:01Z",
  "level":"ERROR",
  "service":"api-gateway",
  "correlation_id":"corr-checkout-81",
  "request_id":"req-gw-81",
  "trace_id":"4bf92f3577b34da6a3ce929d0e0e4736",
  "route":"POST /v1/orders",
  "http_status":504,
  "duration_ms":1000,
  "error.code":"UPSTREAM_TIMEOUT"
}
~~~

Log Gateway này chỉ khẳng định **upstream không đáp ứng trong timeout của Gateway**. Nó không nói transaction rollback.

### 28.5. Structured log từ Order Service

~~~json
{
  "timestamp":"2026-11-27T09:30:01.100Z",
  "level":"INFO",
  "service":"orders-service",
  "correlation_id":"corr-checkout-81",
  "trace_id":"4bf92f3577b34da6a3ce929d0e0e4736",
  "operation_id":"OP-91",
  "order_id":"ORD-81",
  "event":"operation_succeeded",
  "business_state":"succeeded"
}
~~~

Nếu log này đáng tin nhưng trace đã bị sampling, điều tra viên vẫn có thể tìm operation ID từ correlation ID. Tuy vậy, log **không nên là nguồn duy nhất** cho financial commit; hãy kiểm tra operation store/authoritative data.

### 28.6. Tra cứu operation status

Client/Support có thể dùng API có AuthZ:

~~~http
GET /v1/order-operations/OP-91 HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted>

HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId":"OP-91",
  "state":"succeeded",
  "orderId":"ORD-81"
}
~~~

`OP-91` không tự là credential. Server vẫn kiểm tra caller/tenant có quyền đọc operation.

### 28.7. Khi client retry

~~~http
POST /v1/orders HTTP/1.1
Idempotency-Key: create-order-CUS-81-2026-11-27
X-Correlation-ID: corr-checkout-81
Authorization: Bearer <redacted>
Content-Type: application/json

{"customerId":"CUS-81","items":[{"sku":"BOOK-42","quantity":2}]}
~~~

Client có thể dùng **cùng idempotency key** trong scope/retention của contract. Request retry có:

~~~text
request_id = req-gw-82
trace_id   = T2 (có thể khác T1)
operation_id = OP-91 (không được tạo business effect thứ hai)
~~~

Nếu policy giữ correlation ID chung để điều tra workflow, cần cho phép liên hệ T1/T2 với OP-91. **Không bắt trace ID mới T2 phải giống T1** nếu client khởi tạo request retry sau khi trace gốc kết thúc.

### 28.8. Phần Notification Worker

Khi Order Service publish:

~~~text
Event:
  eventId = EVT-81
  operationId = OP-91
  orderId = ORD-81

Metadata:
  correlation_id = corr-checkout-81
  traceparent = context theo producer span
~~~

Worker:

- Nhận event, tạo consumer span hoặc liên kết span link theo instrumentation policy.
- Ghi logs với event ID, operation ID, correlation ID.
- Dùng event ID/business key để chống xử lý trùng.
- Không dùng trace ID để quyết định có gửi email lần hai hay không.

### 28.9. Điều kết luận được và không được từ trace

| Tín hiệu | Kết luận được | Không tự kết luận được |
| --- | --- | --- |
| Gateway span ERROR/504 | Gateway timeout | Order chưa tạo |
| Payment CLIENT span timeout | Caller không nhận response kịp | Provider chưa commit |
| Order Service span success | Service ghi nhận xử lý thành công theo instrumentation | Database luôn đúng nếu log sai |
| Trace absent | Không có trace được lưu/hiển thị | Không có request |
| Operation store `succeeded` | Business operation hoàn tất theo source-of-truth đã định | Mọi webhook/email đã hoàn tất |
| Event `EVT-81` | Event được phát theo cơ chế ghi nhận | Consumer đã xử lý đúng hoặc chỉ một lần |

### 28.10. Bài học vận hành

Một incident tốt cần **đường nối giữa signals và authoritative state**:

~~~text
Reported correlation ID
        |
        v
Gateway request ID + trace ID
        |
        v
Trace spans / service logs
        |
        v
Operation ID + idempotency key
        |
        v
Authoritative business state
        |
        v
Safe retry / reconciliation / customer response
~~~

Đừng biến tracing thành cơ chế thanh toán hoặc hệ thống quyết định state; dùng nó để **hiểu vì sao kết quả xuất hiện** và xác định nguồn xác minh tiếp theo.

## 29. Playbook điều tra khi trace bị đứt hoặc thiếu spans

### 29.1. Một trace bị đứt có nhiều nguyên nhân

~~~text
Gateway SERVER span
  -> Orders SERVER span
      -> [missing Payment span]
          -> response timeout
~~~

Không mặc định Payment không được gọi. Các khả năng:

- HTTP client chưa được instrument.
- Active context mất qua thread/coroutine.
- Proxy bỏ `traceparent`.
- Payment Service không extract header.
- Sampling hoặc export drop.
- SDK bị lỗi/crash trước khi end/export span.
- Một trace mới được cố tình tạo ở trust boundary.
- Span xuất trễ/tail sampling chưa ra quyết định.

### 29.2. Thứ tự điều tra

1. Lấy `correlation_id`, `request_id`, `operation_id` từ log/response nếu có.
2. Kiểm tra request thực có tới hop tiếp theo không qua logs/network metrics.
3. Kiểm tra outbound `traceparent` có được inject vào request/metadata không.
4. Kiểm tra receiver có extract và tạo SERVER span đúng parent không.
5. Kiểm tra sampling policy của caller/receiver.
6. Kiểm tra collector/exporter errors, drops, queue và buffer.
7. Kiểm tra trace ID có bị reset ở gateway/proxy theo trust policy.
8. Kiểm tra thời gian ingestion và retention.
9. Kiểm tra business operation state tách biệt.
10. Tạo regression test đúng boundary bị mất.

### 29.3. Nếu có span nhưng không thấy parent

Có thể:

- Parent span bị sampling/drop.
- Receiver dùng context khác.
- Mô hình dùng span **link** thay parent-child.
- Parent span thuộc trace khác theo policy.
- Backend chưa hiển thị relation đầy đủ.

Đừng sửa bằng cách ép mọi span có parent ID giống nhau; đó sẽ phá cây trace.

### 29.4. Nếu correlation ID thay đổi giữa hops

Kiểm tra:

- Gateway normalize hoặc regenerate ID khi header không hợp lệ.
- Proxy overwrite `X-Request-ID` để tạo per-hop ID.
- Service tự tạo ID mới vì không có middleware propagation.
- Queue producer không copy metadata.
- Worker đọc từ body nhưng producer để trong header.

Nếu tổ chức dùng **per-hop request ID**, việc thay đổi là chủ đích; cần có một **correlation key chung** hoặc mapping giữa IDs.

### 29.5. Nếu tất cả spans cùng một parent ID

Khả năng instrumentation gửi **header gốc** cho mọi downstream thay vì context của client span hiện tại. Điều này làm trace giống hình sao sai thực tế.

Test cần xác nhận mỗi hop inject đúng current client span context, nhất là khi caller sử dụng custom HTTP wrapper.

### 29.6. Nếu trace kéo dài bất thường

Kiểm tra:

- Span chưa end khi promise/callback lỗi.
- Span end khi stream đã kết thúc chưa?
- Background job được gắn parent quá lâu.
- Collector nhận late spans.
- Infinite retry loop.

**Span duration cao** có thể do instrument sai lifetime, không nhất thiết service thực sự xử lý chậm.

## 30. Mô tả correlation/tracing trong hợp đồng API và tài liệu tích hợp

### 30.1. Nên công bố điều gì?

Trong tài liệu API dành cho consumer:

| Chủ đề | Cần ghi rõ |
| --- | --- |
| Correlation header | `X-Correlation-ID` có hỗ trợ không? |
| Caller-supplied ID | Có được gửi vào không, sẽ validate/regenerate thế nào? |
| Response echo | Có trả correlation ID trong header không? |
| Format/length | ID opaque, giới hạn ký tự/độ dài |
| Trace Context | Có tiếp nhận `traceparent` theo W3C không? |
| Trust policy | Có reset context khi qua public boundary không? |
| Sampling | Có phải mọi request đều có trace? (thường không) |
| Support workflow | Caller nên cung cấp ID nào khi báo lỗi? |
| Sensitive data | Không được đưa token/PII vào correlation/tracing headers |
| Retention | Support có thể tra cứu trong phạm vi bao lâu? (nếu công bố) |

### 30.2. OpenAPI header parameter cho custom correlation ID

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      operationId: createOrder
      parameters:
        - $ref: '#/components/parameters/CorrelationId'
      responses:
        '202':
          description: Operation accepted
          headers:
            X-Correlation-ID:
              description: >
                Opaque correlation identifier accepted or generated
                by the gateway under its validation policy.
              schema:
                type: string
            Location:
              description: URI of the durable operation status resource
              schema:
                type: string
components:
  parameters:
    CorrelationId:
      name: X-Correlation-ID
      in: header
      required: false
      description: >
        Optional diagnostic ID for support. It is not a credential
        and does not define idempotency or authorization.
      schema:
        type: string
        minLength: 1
        maxLength: 64
~~~

Đây là **OpenAPI snippet minh họa**. Giới hạn 64 là ví dụ do API tự quyết định; việc client gửi correlation ID không bắt server echo nguyên ID nếu không hợp policy.

### 30.3. W3C headers có thể được mô tả trong prose

OpenAPI có thể mô tả header theo nhu cầu tài liệu, nhưng cần tránh:

- Cố biến traceparent thành một property nghiệp vụ trong JSON body.
- Xem `traceparent` là security scheme.
- Đưa một trace ID cố định vào examples và tạo ấn tượng phải copy ID đó.
- Ràng buộc consumer vào một vendor-specific `tracestate`.

Có thể ghi rõ: “API hỗ trợ chuẩn W3C Trace Context cho propagation; các public tracing headers không được dùng làm authentication hoặc authorization. Hệ thống có thể reset context theo trust policy.”

### 30.4. HTTP status và response headers vẫn là contract riêng

Ví dụ:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
X-Correlation-ID: corr-7dd2a8e3d5
Content-Type: application/problem+json

{"type":"https://api.example.com/problems/rate-limited","status":429}
~~~

`Retry-After` là tín hiệu cho retry theo HTTP; correlation ID chỉ giúp tìm log. Không được lấy correlation ID để tính thời gian retry.

### 30.5. Trace ID trong response là optional

Nếu API muốn hỗ trợ support/debug, có thể cân nhắc trả trace ID trong header riêng do hệ thống quản lý. Tuy nhiên cần:

- Xác định ai có thể nhìn/tra cứu ID.
- Không tiết lộ tracing backend endpoints.
- Không xem trace ID là proof of ownership.
- Không hứa mỗi ID luôn tra được trace khi sampling/retention.

Nếu chỉ trả correlation ID và có mapping nội bộ tới trace, cũng là thiết kế hợp lý.

## 31. Triển khai instrumentation theo lộ trình có thể vận hành

### 31.1. Pha 1 — Chuẩn hóa IDs và logs

- Chọn correlation ID convention và validation policy.
- Middleware tạo ID nếu thiếu.
- Structured logging có ID theo request context.
- Response echo khi hợp đồng công bố.
- Tra cứu request ID/correlation ID trong log index.
- Không log body/Authorization secrets.

Đây là bước tạo khả năng điều tra **ngay cả khi chưa có distributed tracing đầy đủ**.

### 31.2. Pha 2 — Instrument HTTP/gRPC

- Auto-instrumentation ở gateway, Orders, Payment/Inventory.
- W3C Trace Context propagator.
- Kiểm tra incoming/outgoing `traceparent`.
- Kiểm tra trace tree và span durations.
- Tránh duplicate spans.
- Tạo regression test fan-out/concurrency.

### 31.3. Pha 3 — Async broker và operation links

- Propagate context qua broker metadata.
- Worker instrument consumer/processing spans.
- Dùng span links hoặc parent-child theo workload.
- Ghi event ID/operation ID vào logs.
- Không dùng trace IDs làm event deduplication.
- Test delayed processing và replay.

### 31.4. Pha 4 — Sampling, Collector và privacy

- Chọn head/tail sampling theo rủi ro/chi phí.
- Kiểm soát baggage và vendor tracestate.
- Đo exporter/collector drops.
- Thiết kế retention/quyền xem telemetry.
- Redact sensitive attributes từ nguồn.
- Có incident playbook cho traces bị thiếu.

### 31.5. Pha 5 — Kết nối điều tra với SLO

- Metrics cho RPS/error/latency p95–p99.
- Exemplars nếu backend hỗ trợ.
- Alert nhận diện vùng/service bị ảnh hưởng.
- Drill-down từ metric đến trace, log, operation state.
- Đánh giá rằng tracing **không tăng tail latency đáng kể** hoặc làm backend quá tải.

### 31.6. Canaries và rollout

Khi bật instrumentation mới:

- Quan sát CPU/memory của app và collector.
- Theo dõi outbound headers và tránh làm tăng metadata quá mức.
- Kiểm tra logs không chứa secrets/PII.
- Kiểm tra sampling ổn định và backend cost.
- Đảm bảo request không thất bại nếu telemetry pipeline mất.

Một thay đổi instrumentation cũng có thể ảnh hưởng hiệu năng/độ tin cậy; phải rollout có kiểm soát, không chỉ xem dashboard đã có màu.

## 32. Sai lầm phổ biến khi dùng correlation và trace context

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng correlation ID như access token | Vượt quyền khi biết ID | AuthN/AuthZ độc lập |
| Gộp correlation ID với Idempotency-Key | Retry/idempotency bị sai | Tách IDs theo semantics |
| Dùng trace ID thay operation ID | Không xác minh được business state sau async | Durable operation record |
| Mọi hop dùng cùng span ID | Cây trace không thể phân biệt spans | Tạo span ID mới mỗi span |
| Sao chép traceparent gốc đến mọi downstream | Parent relationships sai | Inject current client span context |
| Tin traceparent từ Internet tuyệt đối | Spoofing/cross-tenant trace poisoning | Trust boundary policy |
| Đưa user email vào correlation ID | Rò PII qua logs/tickets | Opaque generated ID |
| Ghi bearer token vào baggage | Rò secret qua downstream/telemetry | Strip/allowlist |
| Dùng baggage role/tenant để cấp quyền | Authorization bypass | Trusted principal context |
| Đưa trace_id làm metric label | High-cardinality metrics | Traces/logs/exemplars |
| Coi `trace-flags=01` là bảo đảm trace lưu | Mất trace gây kết luận sai | Hiểu sampling/export drops |
| Coi thiếu trace = request không xảy ra | Điều tra sai | Logs/metrics/operation state |
| Coi 504 trace ERROR = chưa commit | Retry double charge | Tra operation và idempotency |
| Chỉ instrument HTTP server | Missing spans cho outbound calls | Instrument client/dependencies |
| Quên context trong thread pool | Trace đứt ở async boundary | Context-aware wrappers/tests |
| Gắn batch consumer là child của một message duy nhất | Sai quan hệ nhiều producers | Span links khi phù hợp |
| Kéo một trace qua job nhiều ngày | Trace quá lớn/retention khó | Tách traces, link qua operation ID |
| Quên queue dwell/lag | Không thấy latency bất đồng bộ | Messaging metrics/timestamps |
| Tin proxy luôn forward traceparent | Trace đứt qua gateway/CDN | Test ingress/egress propagation |
| Auto-instrumentation + custom spans trùng | Sai duration, tăng volume | Tránh double instrumentation |
| Không chặn log injection ID dài | Log giả/telemetry overload | Validate/escape/size limit |
| Gắn raw URL query lên spans/metrics | PII leakage, cardinality | Route template/redaction |
| Tin tracestate chứa dữ liệu đáng tin | Bị giả metadata/vendor abuse | Treat as untrusted propagation |
| Ép mọi trace cùng sampling policy mặc định | Thiếu rare errors hoặc quá tải collector | Thiết kế sampling phù hợp |
| Xem trace as audit trail duy nhất | Sampling/drop mất bằng chứng | Audit storage riêng |
| Dùng span timestamps làm business order | Clock skew và ingestion delay | Transaction/event versioning |
| In response trace ID mà không kiểm soát quyền xem UI | Lộ telemetry đa tenant | AuthZ/retention policy |
| Chỉ kiểm tra có header traceparent | Header có thể sai/stale | Validate IDs và relations |
| Test không bật deterministic sampler | Tests flake theo sampling | In-memory exporter/always-on trong test |
| Collector lỗi làm business request fail | Giảm reliability vì telemetry | Async bounded export/fail-safe |

## 33. Bài tập thực hành và gợi ý trả lời

### Bài 1 — Correlation ID khác trace ID thế nào?

Một support ticket chỉ có `X-Correlation-ID: corr-81`, còn tracing backend dùng trace IDs. Có thể tra cứu từ correlation ID không?

**Gợi ý:** Có nếu middleware/logs ghi mapping correlation ID ↔ trace ID. Chúng không mặc định là cùng một ID và tracing backend không bắt buộc hiểu custom correlation ID.

### Bài 2 — Request ID và operation ID sau retry

Client POST lần đầu timeout, lần hai thành công. Hai request IDs khác nhau nhưng cùng operation ID. Có mâu thuẫn không?

**Gợi ý:** Không. Request IDs có thể đại diện attempts; operation ID đại diện kết quả nghiệp vụ bền vững. Idempotency policy giúp cùng intent không tạo hiệu ứng trùng.

### Bài 3 — ID có phải credential?

Một user gửi trace ID của tenant khác để yêu cầu GET operation status. Có được phép không?

**Gợi ý:** Không. Trace/correlation IDs chỉ để điều tra; server vẫn AuthN/AuthZ resource và tenant.

### Bài 4 — Kiểm tra `traceparent`

Xét:

~~~http
traceparent: 00-00000000000000000000000000000000-00f067aa0ba902b7-01
~~~

Traceparent này có hợp lệ theo format v00 không?

**Gợi ý:** Không. Trace ID toàn số 0 bị cấm. Propagator không được coi đó là valid parent.

### Bài 5 — Vai trò `parent-id`

Orders gọi Payment qua HTTP. Trường `parent-id` trong outbound traceparent nên là gì?

**Gợi ý:** Span ID của context/span mà Orders đang propagate cho lời gọi ấy, thường là CLIENT span hiện hành; không phải một span ID cố định chung cho cả trace.

### Bài 6 — Sampled flag

Một request có trace-flags `01`. Có chắc collector đã lưu trace không?

**Gợi ý:** Không. Sampled flag là tín hiệu; backend có thể drop hoặc apply policy khác. Tracing không thay authoritative state.

### Bài 7 — `tracestate` và `baggage`

Hai headers khác gì?

**Gợi ý:** `tracestate` phục vụ trace-system-specific context theo W3C; `baggage` mang key–value context được propagate. Cả hai không phải kênh credential/authorization và có thể đến từ untrusted caller.

### Bài 8 — Tránh lộ dữ liệu

Developer đặt `baggage: email=real-user@company.com` để dễ lọc logs. Có nên không?

**Gợi ý:** Không. Baggage có thể lan sang nhiều downstream/third-party; dùng opaque correlation IDs và logging có kiểm soát, không đặt PII vào baggage.

### Bài 9 — Proxy làm đứt trace

Gateway có trace nhưng Orders Service bắt đầu trace khác, request vẫn 200. Cần kiểm tra gì?

**Gợi ý:** Inbound/outbound traceparent, proxy rules, client instrumentation, extractor/sampler và trust-boundary reset policy.

### Bài 10 — Hai branches song song

Orders gọi Inventory và Payment cùng lúc. Cả hai branches có cùng trace ID nhưng khác span IDs. Điều này đúng không?

**Gợi ý:** Đúng trong mô hình cùng trace; span IDs/parents phân biệt nhánh song song.

### Bài 11 — Cộng duration

Inventory 80 ms, Payment 120 ms chạy song song. Có được kết luận giai đoạn fan-out kéo dài 200 ms không?

**Gợi ý:** Không. Critical path có thể gần 120 ms cộng overhead. Phải xem timeline, không cộng mọi span durations.

### Bài 12 — Async worker sau 30 giây

Order API trả 202, worker nhận message sau 30 giây. Có thể tiếp tục cùng trace không?

**Gợi ý:** Tùy lựa chọn instrumentation và workload. Cần propagate metadata; có thể parent-child hoặc span link/new trace. Operation ID vẫn dùng để nối workflow bền vững.

### Bài 13 — Batch consumer hai producers

Worker xử lý một batch gồm event từ hai traces. Có nên đặt hai parent IDs trong cùng span không?

**Gợi ý:** Một span chỉ có một parent trực tiếp. Dùng span links nếu cần biểu diễn nhiều contexts.

### Bài 14 — Event dedup

Một event `EVT-81` được deliver hai lần với hai trace IDs. Consumer nên dùng ID nào để chống gửi email trùng?

**Gợi ý:** Event/business operation identity cùng idempotency policy, không dùng trace ID.

### Bài 15 — Retry sau timeout

Client thấy trace payment ERROR và POST mới với idempotency key khác. Rủi ro?

**Gợi ý:** Payment có thể đã commit; trace ERROR chỉ phản ánh timeout quan sát. Phải tra operation state, retry cùng logical intent theo hợp đồng.

### Bài 16 — gRPC metadata

Một gRPC request có traceparent trong metadata nhưng không xuất hiện SERVER span. Vì sao?

**Gợi ý:** Metadata không tự instrument; cần interceptor/propagator/SDK và sampling/export hoạt động.

### Bài 17 — Deadline

Một developer đặt deadline timestamp vào baggage rồi cho rằng mọi service sẽ tự hủy khi hết hạn. Đúng không?

**Gợi ý:** Không. Deadline/cancellation là execution-control protocol riêng, không được thực thi chỉ vì baggage có key.

### Bài 18 — Tracing backend không sẵn sàng

Collector bị gián đoạn. API POST thanh toán có nên từ chối tất cả request vì không export được spans?

**Gợi ý:** Thông thường không nên để telemetry pipeline quyết định business availability. Dùng async bounded export/fail-safe và audit/operation storage riêng theo yêu cầu nghiệp vụ.

### Bài 19 — Sampling và metrics

Metrics đo 10.000 requests, trace UI chỉ thấy 400. Có chắc 9.600 requests đã thất bại không?

**Gợi ý:** Không. Có thể do sampling, export drop hoặc retention. Metrics/traces có chức năng khác nhau.

### Bài 20 — High cardinality

Nhóm đưa `trace_id` vào label của `http_requests_total`. Hậu quả?

**Gợi ý:** Tạo time series gần như duy nhất mỗi trace, khiến cardinality và chi phí tăng. Dùng traces/logs/exemplars thay cho metric label.

### Bài 21 — Thời gian trong trace

Một child span có start timestamp trước parent do hai máy lệch clock 30 ms. Có phải thứ tự nghiệp vụ đảo không?

**Gợi ý:** Không thể kết luận. Kiểm tra clock skew, span relationships và monotonic durations; transaction order cần source-of-truth riêng.

### Bài 22 — Log injection

Client gửi correlation ID chứa ký tự xuống dòng, làm log text xuất hiện hai dòng giả. Hướng khắc phục?

**Gợi ý:** Validate/normalize/escape ID, size limit, structured logging và không giữ raw untrusted input.

### Bài 23 — Cross-tenant trace poisoning

Tenant BETA cố gửi cùng trace ID đã thấy của ACME, backend tracing gộp spans. Có được dùng trace ID làm tenant authz không?

**Gợi ý:** Không. Trust boundary có thể restart trace; tenant metadata phải được xác minh và backend có AuthZ riêng.

### Bài 24 — Span không có parent

Trace UI thấy consumer span thiếu parent nhưng có span link đến producer. Đó có tự động là lỗi?

**Gợi ý:** Không. Async/batch processing có thể dùng span links có chủ đích. Kiểm tra semantics instrumentation trước khi sửa.

### Bài 25 — Operation status vs trace status

Span HTTP ghi ERROR do client timeout nhưng `GET /operations/OP-91` trả `succeeded`. Cái nào được dùng xác định kết quả nghiệp vụ?

**Gợi ý:** Operation store/source-of-truth được công bố. Trace giúp giải thích vì sao HTTP request không nhận response kịp.

### Bài 26 — Correlation trong OpenAPI

API trả `X-Correlation-ID` cho support, nhưng không tài liệu hóa header này. Cần ghi ở đâu?

**Gợi ý:** Request header có thể dùng Parameter Object `in:header` (nếu cho caller gửi), response header trong `responses.headers`, cùng description về validation, quyền xem và không dùng làm credential.

### Bài 27 — Test có traceparent nhưng parent sai

Một test chỉ assert HTTP request có `traceparent`, nhưng mọi outgoing call dùng parent ID cũ. Test pass. Cần bổ sung gì?

**Gợi ý:** Assert exact trace ID/span ID/parent relationships bằng in-memory exporter hoặc stub capture, không chỉ kiểm tra header tồn tại.

### Bài 28 — Tại sao không cố giữ một trace qua bảy ngày?

Payment được tạo hôm nay, reconciliation chạy tuần sau. Nên giữ trace gốc liên tục?

**Gợi ý:** Không bắt buộc; traces dài gây khó retention/chi phí. Có thể dùng traces riêng, span links/operation ID và audit records để nối.

## 34. Checklist thiết kế correlation và distributed tracing cho API

- [ ] Định nghĩa rõ **correlation ID, request ID, trace ID, span ID, operation ID, idempotency key** và ranh giới của từng loại.
- [ ] Không sử dụng tracing/correlation IDs như credentials, bằng chứng sở hữu hoặc idempotency keys.
- [ ] Có convention header `X-Correlation-ID`/`X-Request-ID` nếu dùng, với phạm vi và validation policy rõ.
- [ ] Khi client không gửi ID, gateway/service tạo giá trị opaque mới theo policy.
- [ ] Kiểm soát độ dài, ký tự và log injection cho client-supplied IDs.
- [ ] Không đưa email, token, cookies, thẻ thanh toán hoặc PII vào correlation ID.
- [ ] W3C `traceparent` được parse theo format/version; trace ID/span ID không toàn 0.
- [ ] Phân biệt `traceparent` với `tracestate` và `baggage`.
- [ ] Không dùng baggage/tracestate từ client để xác định principal/tenant/permission.
- [ ] Có trust policy cho public ingress và outbound third-party calls.
- [ ] Nếu restart trace ở trust boundary, có chiến lược correlation/liên hệ phù hợp.
- [ ] Tạo spans đúng **current execution context**, không dùng global mutable request/span ID.
- [ ] HTTP gateway/client/server extract/inject context và tránh double instrumentation.
- [ ] gRPC metadata/interceptors propagate trace context khi có yêu cầu.
- [ ] HTTP/gRPC retry attempts có thể phân biệt với logical operation.
- [ ] Fan-out song song có span IDs khác nhau và parent relations đúng.
- [ ] Thread pool/coroutine/callback không làm mất active context hoặc trộn requests.
- [ ] Message broker dùng metadata/envelope đúng contract để truyền context.
- [ ] Async worker/batch/replay dùng parent-child hoặc span links theo semantics đã chọn.
- [ ] Không kéo một trace vô hạn qua nhiều ngày khi operation ID/traces độc lập phù hợp hơn.
- [ ] Operation ID/event ID/idempotency key giữ vai trò riêng cho business status/dedup.
- [ ] 202/504/timeout/cancellation không được hiểu là business success/failure chỉ từ trace.
- [ ] Logs có cấu trúc với correlation_id/trace_id/span_id khi liên quan.
- [ ] Dùng `http.route` template và bounded attributes, không dùng raw URL/PII làm metric labels.
- [ ] Có metrics về RPS, error, latency p95/p99, dependency timeout, retry, queue lag.
- [ ] Không đưa `trace_id`, `correlation_id` hoặc user/email vào time-series labels thông thường.
- [ ] Hiểu head sampling, parent-based, tail sampling và các loại telemetry drops.
- [ ] Không suy thiếu trace nghĩa request chưa xảy ra; không dùng tracing sampled làm audit trail duy nhất.
- [ ] OTel exporter/collector có buffer/limits, monitoring drops và recovery khi backend lỗi.
- [ ] Instrumentation không làm business requests phụ thuộc đồng bộ vào tracing backend.
- [ ] Redaction/data minimization xảy ra trước khi dữ liệu nhạy cảm được lưu.
- [ ] Logs/traces/dashboards có authentication/authorization, retention và tenant isolation.
- [ ] Khả năng tra cứu từ correlation ID tới trace và operation được document/test.
- [ ] Có incident playbook cho missing parent, broken propagation, clock skew và export loss.
- [ ] Tests bao phủ invalid/missing traceparent, malformed baggage, concurrency, retry, fan-out, async, 401/403/504.
- [ ] Test environment dùng deterministic sampling/in-memory exporter khi cần assert spans.
- [ ] Đã thử request xuyên các trust boundaries với headers client giả mạo nhưng không tăng quyền.
- [ ] API docs/OpenAPI nêu correlation header request/response, tracing support và tính không bảo mật của IDs.
- [ ] Chỉ dữ liệu giả, được ủy quyền, được dùng trong các ví dụ và test telemetry.

---

**Ghi nhớ:** **Correlation ID** giúp liên hệ logs theo một ngữ cảnh điều tra; **trace ID** nhóm các spans trong distributed trace; **span ID** cho biết từng bước và quan hệ parent-child; còn **operation ID, event ID và idempotency key** phục vụ vòng đời nghiệp vụ và chống xử lý trùng. **W3C `traceparent`/`tracestate`** chuẩn hóa việc truyền trace context, trong khi **`baggage` là metadata được propagate nhưng không đáng tin để phân quyền**. Một thiết kế đáng tin cần truyền đúng context qua HTTP, gRPC, queue và worker; dùng span links khi có nhiều nguồn; kết hợp logs, metrics, traces và authoritative operation state; kiểm soát sampling, cardinality, PII, secret và tenant boundaries. **Trace giải thích đường đi và độ trễ của việc đã xảy ra — nó không thay authentication, authorization, deadline, idempotency hay bằng chứng transaction đã commit.**
