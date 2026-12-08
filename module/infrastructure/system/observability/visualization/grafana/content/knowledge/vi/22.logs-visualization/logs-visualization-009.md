# Liên kết trace ID hoặc mã yêu cầu trong log

Một người dùng báo checkout trả lỗi ở request `req-8f31`. Trong Loki, người trực tìm thấy log:

```json
{
  "timestamp": "2026-12-08T06:25:31.482Z",
  "level": "ERROR",
  "service_name": "checkout",
  "environment": "prod",
  "message": "inventory lookup timed out",
  "request_id": "req-8f31",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7"
}
```

Ba định danh ở cuối log không có cùng ý nghĩa:

- `request_id` là mã yêu cầu do ứng dụng hoặc gateway cấp để tìm một request theo hợp đồng của hệ thống.
- `trace_id` định danh **toàn bộ distributed trace** của một thao tác xuyên qua nhiều dịch vụ.
- `span_id` định danh **một span cụ thể** bên trong trace, chẳng hạn lời gọi inventory từ checkout.

Nếu Grafana tạo được liên kết từ `trace_id` tới Tempo, người trực có thể mở trace và xem request đã đi qua những service nào, span nào chậm và lỗi xuất hiện ở đâu. Nếu chỉ có `request_id`, họ vẫn có thể tìm các log liên quan bằng LogQL hoặc mở hệ thống tra cứu request tương ứng. **Không lấy request ID thay cho trace ID chỉ vì cả hai đều là chuỗi định danh.**

Bài học thuộc chương **Hiển thị log** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Module hướng dẫn thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Nội dung này tập trung vào **chuẩn hóa, trích xuất và liên kết trace ID hoặc mã yêu cầu trong log**, giúp điều tra xuyên tín hiệu mà vẫn giữ đúng ngữ nghĩa định danh.

Sau bài học, bạn có thể:

- Phân biệt `trace_id`, `span_id`, `request_id`, `correlation_id` và các ID nghiệp vụ.
- Hiểu cách W3C Trace Context và OpenTelemetry truyền trace context qua các service, đồng thời biết vì sao log cần ghi ID tương ứng.
- Phân biệt Loki **stream labels**, **structured metadata** và **parsed fields**; tránh đưa trace/request IDs có cardinality cao thành indexed labels.
- Dùng LogQL `json`, `logfmt`, `pattern` hoặc `regexp` để tìm ID trong log line.
- Cấu hình **Loki derived fields** để trích `trace_id` và tạo internal link tới Tempo hoặc external link tới hệ thống tra cứu request.
- Cấu hình **Tempo trace-to-logs** để từ span mở logs tương ứng, hiểu vai trò của tag mapping, time shifts và custom LogQL query.
- Chẩn đoán link không xuất hiện, regex bắt sai, mở trace không có dữ liệu, sai tenant/UID hoặc dữ liệu bị sampling/retention.
- Thiết kế lab có dữ liệu đối chứng để kiểm tra liên kết hai chiều giữa Loki và Tempo.

## 1. Định danh trong log: cùng là ID nhưng không cùng nghĩa

### 1.1. Trace ID

**Trace ID** định danh một distributed trace — tập hợp các spans liên quan đến cùng một thao tác logic. Một trace có thể đi qua API gateway, checkout, inventory, payment và database client. Các spans trong trace chia sẻ cùng Trace ID.

Ví dụ:

```text
trace_id = 4bf92f3577b34da6a3ce929d0e0e4736
```

Trace ID hữu ích khi cần:

- Mở toàn bộ trace trong Tempo.
- Tìm logs thuộc cùng trace ở nhiều services.
- Nhóm các spans và logs của một request xuyên service.
- Điều tra một request lỗi/slow đã được tracing ghi nhận.

### 1.2. Span ID

**Span ID** định danh một operation/span cụ thể trong trace. Ví dụ một trace checkout có:

| Service | Span | Trace ID | Span ID |
| --- | --- | --- | --- |
| gateway | HTTP server request | T1 | S1 |
| checkout | HTTP server request | T1 | S2 |
| inventory | HTTP client call | T1 | S3 |
| inventory | Database query | T1 | S4 |

Tất cả cùng Trace ID `T1`, nhưng mỗi span có Span ID riêng. Nếu log chỉ ghi Span ID mà không ghi Trace ID, việc mở **toàn bộ trace** sẽ khó hoặc không đủ định danh; theo mô hình OpenTelemetry, khi Span ID hiện diện thì Trace ID cũng nên hiện diện.

Một trace có thể có nhiều spans, một span có thể sinh nhiều log lines. Vì thế liên kết theo Trace ID thường đưa người dùng tới **toàn bộ trace**, còn lọc theo Span ID hẹp hơn vào một span cụ thể nếu log thực sự ghi Span ID.

### 1.3. Request ID

**Request ID** là mã được ứng dụng, gateway, load balancer hoặc middleware cấp để nhận diện một request theo phạm vi do hệ thống định nghĩa.

Ví dụ:

```text
request_id = req-8f31
```

Request ID có thể:

- Chỉ tồn tại trong một service.
- Được gateway tạo rồi truyền qua một số downstream services.
- Được tạo lại khi proxy retry.
- Chỉ duy nhất trong một ngày, tenant hoặc hệ thống.
- Đại diện một HTTP attempt, một operation nghiệp vụ hoặc một transaction — tùy hợp đồng ứng dụng.

Do đó, **request ID không tự tương đương Trace ID**. Một request ID có thể ánh xạ tới một trace, nhiều traces do retries, hoặc không có trace nếu instrumentation/sampling không ghi nhận.

### 1.4. Correlation ID và mã nghiệp vụ

`correlation_id`, `transaction_id`, `order_id`, `payment_id` và `customer_id` thường phục vụ nhóm log hoặc giao dịch nghiệp vụ. Chúng không tự là trace ID:

| Định danh | Phạm vi thường gặp | Dùng để |
| --- | --- | --- |
| `trace_id` | Một distributed trace | Mở Tempo, liên kết spans/logs |
| `span_id` | Một span trong trace | Khoanh vùng một operation |
| `request_id` | Một request/attempt theo ứng dụng | Tìm logs và kết quả request |
| `correlation_id` | Một chuỗi hoạt động liên quan | Nhóm nhiều requests/events |
| `transaction_id` | Một giao dịch nghiệp vụ | Tìm các bước xử lý giao dịch |
| `order_id` | Một đơn hàng | Điều tra vòng đời đơn hàng |
| `user_id` | Một người dùng | Điều tra theo người dùng theo quyền được phép |

Một order có thể sinh nhiều requests và nhiều traces. Nếu đưa `order_id` vào field tên `trace_id`, Grafana có thể tạo link Tempo không hợp lệ hoặc mở sai đối tượng. **Tên field và hợp đồng ID phải phản ánh đúng ý nghĩa.**

### 1.5. Bảng quyết định: dùng ID nào?

| Mục tiêu | Định danh nên ưu tiên | Đích phù hợp |
| --- | --- | --- |
| Mở toàn bộ distributed request | Trace ID | Tempo |
| Xem một span cụ thể | Trace ID + Span ID | Tempo span detail/filter |
| Tìm mọi log của một HTTP request | Request ID nếu được truyền xuyên suốt | Loki / hệ thống log |
| Tìm các bước của một nghiệp vụ | Correlation/transaction ID | Loki hoặc hệ thống nghiệp vụ |
| Mở đơn hàng/phiếu thanh toán | Order/payment ID | Trang nghiệp vụ có kiểm soát quyền |

## 2. Trace context được truyền qua các service như thế nào?

### 2.1. W3C Trace Context và `traceparent`

Một chuẩn phổ biến để truyền context qua HTTP là **W3C Trace Context**. Header `traceparent` version `00` có cấu trúc:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
│  │                                │                │
│  │                                │                └─ trace-flags
│  │                                └────────────────── parent-id
│  └─────────────────────────────────────────────────── trace-id
└────────────────────────────────────────────────────── version
```

Với định dạng version `00`:

- `trace-id`: 32 ký tự hex thường, tương ứng 16 bytes, không được toàn số 0.
- `parent-id`: 16 ký tự hex thường, tương ứng 8 bytes, không được toàn số 0.
- `trace-flags`: 2 ký tự hex; bit sampled là một thông tin trong flags.
- Header còn có version ở đầu.

`parent-id` tương ứng định danh span phía caller trong context được truyền. Nó không phải request ID nghiệp vụ.

### 2.2. Luồng qua gateway và downstream

```mermaid
flowchart LR
    U["Client"] --> G["API Gateway"]
    G --> C["checkout"]
    C --> I["inventory"]
    C --> P["payment"]
    G -. "traceparent" .-> C
    C -. "traceparent" .-> I
    C -. "traceparent" .-> P
    G --> LG["Loki logs"]
    C --> LC["Loki logs"]
    I --> LI["Loki logs"]
    P --> LP["Loki logs"]
    G --> T["Tempo trace"]
    C --> T
    I --> T
    P --> T
```

Khi instrumentation truyền context đúng:

1. Gateway nhận request và tạo/tiếp nhận trace context.
2. Gateway tạo server span và truyền context sang checkout.
3. Checkout tạo span con hoặc span liên kết phù hợp, rồi truyền context sang inventory/payment.
4. Mỗi service ghi logs có `trace_id` và `span_id` của context hiện tại.
5. Tracing pipeline gửi spans tới Tempo; log pipeline gửi logs tới Loki.
6. Grafana dùng ID chung để điều hướng giữa log line và trace.

Nếu một service không truyền context, trace có thể bị tách thành các traces mới; logs của downstream không cùng Trace ID với upstream. **Không thể sửa propagation bị đứt chỉ bằng regex ở Grafana** — cần sửa instrumentation/middleware hoặc cấu hình propagator.

### 2.3. Sampling và trace không tìm thấy

Ứng dụng có thể ghi `trace_id` vào logs nhưng trace tương ứng không tồn tại trong Tempo vì:

- Head/tail sampling quyết định không lưu trace.
- Exporter hoặc Collector không gửi trace thành công.
- Tempo retention đã xóa trace.
- Trace được gửi sang tenant/data source khác.
- ID trong log bị cắt, viết hoa/thường không đúng hoặc regex bắt sai.
- Trace đã được tạo lại ở service downstream do propagation lỗi.

Một derived field **chỉ tạo liên kết tới giá trị được trích xuất**; nó không tạo trace trong Tempo. Link xuất hiện nhưng đích không có trace vẫn là tình huống có thể xảy ra.

## 3. Chuẩn hóa log để ID có thể được tìm và liên kết

Grafana không thể tự biết chuỗi nào là Trace ID, request ID hay order ID nếu nguồn log không cung cấp cấu trúc đủ rõ. Trước khi cấu hình liên kết, cần thống nhất **tên field, kiểu dữ liệu, format, nơi lưu và cách truyền**.

### 3.1. Mẫu log JSON khuyến nghị

```json
{
  "timestamp": "2026-12-08T06:25:31.482Z",
  "severity": "ERROR",
  "service_name": "checkout",
  "environment": "prod",
  "message": "inventory lookup timed out",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "request_id": "req-8f31",
  "correlation_id": "order-flow-73c2",
  "http_method": "GET",
  "http_route": "/api/orders/{id}",
  "http_status_code": 504
}
```

Các nguyên tắc:

- Dùng tên thống nhất như `trace_id` và `span_id`; không luân phiên `traceID`, `TraceId`, `tid` nếu không có lý do tương thích.
- Đưa trace/span IDs ở dạng **hex string** phù hợp với hệ tracing; không cắt ngắn chỉ để log gọn.
- Ghi request ID theo đúng phạm vi và nguồn tạo; nếu có retry, ghi rõ request/attempt semantics.
- Ghi `service_name`, `environment`, `namespace` hoặc `cluster` để lọc nguồn logs.
- Giữ timestamp sự kiện và định dạng có timezone rõ, tốt nhất theo UTC.
- Không ghi access token, session cookie, mật khẩu hoặc payload nhạy cảm chỉ để tiện correlation.

### 3.2. Logfmt cũng có thể chứa ID

Ví dụ:

```text
ts=2026-12-08T06:25:31.482Z level=error service_name=checkout
environment=prod message="inventory lookup timed out"
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
span_id=00f067aa0ba902b7 request_id=req-8f31
```

Với logfmt, parser có thể trích các key/value thành parsed fields trong query. Cần giữ đúng escaping cho message có khoảng trắng hoặc ký tự đặc biệt.

### 3.3. Text log có thể được trích bằng regex

Ví dụ:

```text
2026-12-08T06:25:31.482Z ERROR checkout
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
request_id=req-8f31 inventory lookup timed out
```

Định dạng text tự do có thể khó parse khi thứ tự field thay đổi hoặc nội dung message chứa chuỗi giống key. Nếu được quyền thay đổi instrumentation, ưu tiên **structured logs** với schema ổn định. Regex là giải pháp tương thích khi không thể sửa format ngay.

### 3.4. OpenTelemetry log fields

Trong mô hình log của OpenTelemetry, TraceId và SpanId là những trường context riêng của log record; log có thể chứa timestamp, observed timestamp, severity, body, resource và attributes. Khi chuyển sang định dạng log không phải OTLP, tên `trace_id`, `span_id`, `trace_flags` ở dạng hex thường được khuyến nghị.

Một log record có thể mang:

| Field | Ý nghĩa |
| --- | --- |
| `Timestamp` | Thời điểm sự kiện xảy ra ở nguồn |
| `ObservedTimestamp` | Thời điểm hệ thống thu thập quan sát sự kiện |
| `TraceId` | Trace liên quan |
| `SpanId` | Span liên quan |
| `TraceFlags` | Flags của trace context |
| `Body` | Nội dung log |
| `Resource` | Service/host/container tạo log |
| `Attributes` | Thuộc tính bổ sung như request ID hoặc route |

`request_id` thường là attribute do ứng dụng đặt; nó không được tự suy ra từ `TraceId`. Khi dùng collector hoặc Alloy chuyển OTLP logs sang Loki, xác minh tên và vị trí các trường sau pipeline thực tế.

## 4. Loki: labels, structured metadata và parsed fields

Một trong những quyết định quan trọng nhất khi lưu ID là **không đưa giá trị có cardinality cao thành Loki stream labels**.

### 4.1. Stream labels

Loki tổ chức logs thành streams theo tổ hợp label key/value. Những labels có số lượng giá trị hữu hạn, ổn định và thường dùng để lọc là lựa chọn tốt:

```text
{service_name="checkout", environment="prod", cluster="ap-southeast-1", namespace="orders"}
```

Các giá trị này mô tả nguồn/ngữ cảnh của log và có cardinality tương đối thấp so với từng request.

### 4.2. Vì sao không đặt trace ID hoặc request ID thành indexed labels?

Nếu mỗi request có Trace ID riêng và được dùng làm label, mỗi ID có thể tạo một stream khác nhau. Hệ quả:

- Số lượng streams tăng mạnh.
- Index và ingestion tốn tài nguyên.
- Truy vấn có thể chậm, tốn bộ nhớ hoặc vượt giới hạn.
- Các nhãn thay đổi theo từng event làm mất lợi thế thiết kế stream dài hạn của Loki.

**Không dùng các trường sau làm stream labels theo mặc định:**

- `trace_id`, `span_id`.
- `request_id`, `correlation_id`.
- `order_id`, `customer_id`, `session_id`.
- Timestamp, IP hoặc các giá trị gần như duy nhất mỗi event.

Nếu hệ thống có một use case đặc biệt cần label, phải đánh giá cardinality và giới hạn Loki dựa trên số lượng thực tế; không coi đây là mặc định an toàn.

### 4.3. Structured metadata

**Structured metadata** cho phép gắn key/value vào log entry mà không tạo stream mới và không cần nhúng giá trị đó vào text line. Đây là nơi phù hợp cho metadata có cardinality cao nhưng vẫn cần lọc/tìm thường xuyên, chẳng hạn `trace_id`, `span_id`, `pod`, `process_id` hoặc `request_id`.

Ví dụ một log stream có labels:

```text
{service_name="checkout", environment="prod"}
```

và structured metadata:

```text
trace_id = 4bf92f3577b34da6a3ce929d0e0e4736
span_id  = 00f067aa0ba902b7
request_id = req-8f31
pod = checkout-7d9f8
```

Trong LogQL, structured metadata có thể được dùng trong pipeline filter sau stream selector:

```logql
{service_name="checkout", environment="prod"}
  | trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
```

Điều kiện tương thích quan trọng: structured metadata phụ thuộc cấu hình/schema Loki. Tài liệu Loki nêu hỗ trợ với chunk format V4, schema version từ 13 và TSDB index; backend cũ dùng BoltDB Shipper không hỗ trợ tính năng này. **Kiểm tra phiên bản/schema và `allow_structured_metadata` của cluster trước khi thiết kế pipeline.**

### 4.4. Parsed fields

**Parsed fields** được trích ở thời điểm query từ nội dung log bằng parser như `json`, `logfmt`, `pattern` hoặc `regexp`. Chúng không cần thêm indexed labels và thích hợp cho ad hoc filtering hoặc dữ liệu chưa được đưa thành structured metadata.

Ví dụ JSON:

```logql
{service_name="checkout", environment="prod"}
  | json
  | trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
```

Ví dụ logfmt:

```logql
{service_name="checkout", environment="prod"}
  | logfmt
  | request_id="req-8f31"
```

Ví dụ text với regex parser:

```logql
{service_name="checkout", environment="prod"}
  | regexp "trace_id=(?P<trace_id>[0-9a-fA-F]{32})"
  | trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
```

Ưu tiên parser `json` hoặc `logfmt` cho định dạng tương ứng; `pattern` thường dễ viết và nhanh hơn regex cho text có cấu trúc phù hợp. Regex phức tạp trên nhiều log lines có thể ảnh hưởng hiệu năng.

### 4.5. So sánh ba nơi lưu ID

| Nơi lưu | Có tạo stream label? | Dùng khi | Hạn chế |
| --- | --- | --- | --- |
| Indexed label | Có | Giá trị ít biến động, cardinality thấp như service/environment | Không phù hợp Trace ID/Request ID duy nhất |
| Structured metadata | Không tạo stream mới | ID/metadata cardinality cao cần lọc thường xuyên | Phụ thuộc Loki schema/config và pipeline ingest |
| Parsed field | Không; trích tại query time | Ad hoc query, log JSON/logfmt/text hiện có | Parser tốn CPU/query; phải có field trong log line |

Một trường có thể xuất hiện ở nhiều dạng tùy pipeline. **Không giả định `trace_id` là indexed label chỉ vì nó xuất hiện như field trong Log details**; cần biết field đó là label, structured metadata hay parsed field.

## 5. Tìm Trace ID và Request ID bằng LogQL

### 5.1. Tìm theo Trace ID trong JSON log

```logql
{service_name="checkout", environment="prod"}
  | json
  | trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
```

### 5.2. Tìm theo Request ID trong JSON log

```logql
{service_name="checkout", environment="prod"}
  | json
  | request_id="req-8f31"
```

### 5.3. Tìm theo Trace ID trong logfmt

```logql
{service_name="checkout", environment="prod"}
  | logfmt
  | trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
```

### 5.4. Tìm theo request ID trong text log

```logql
{service_name="checkout", environment="prod"}
  |= "req-8f31"
```

Đây là tìm chuỗi trong log line; nó có thể bắt cả phần message không phải field `request_id`. Khi format ổn định, parser rồi filter theo field sẽ chính xác hơn.

### 5.5. Giới hạn kết quả theo thời gian

Luôn đặt time range đủ hẹp để điều tra và tránh quét dữ liệu không cần thiết. Một request có timestamp 06:25:31 UTC có thể dùng khoảng:

```text
From: 2026-12-08T06:20:00Z
To:   2026-12-08T06:30:00Z
Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736
Request ID: req-8f31
```

Đây là khoảng ví dụ. Nếu log đến trễ, hãy kiểm tra event timestamp so với observed/ingest timestamp và mở rộng range có chủ đích. Không tăng time range lên nhiều ngày trước khi thử service/environment selector và ID filter.

## 6. Grafana Loki Derived fields: tạo link từ log tới Tempo

**Derived fields** trong Loki data source cho phép trích một giá trị từ log line hoặc match một label key, rồi tạo liên kết từ giá trị đó tới nguồn dữ liệu khác. Trường hợp phổ biến là **trích Trace ID và mở trace tương ứng trong Tempo**.

### 6.1. Cấu hình một derived field cho Trace ID

Trong Grafana instance có quyền chỉnh sửa data source:

1. Mở **Connections → Data sources** và chọn Loki data source đúng môi trường.
2. Mở **Additional settings → Derived fields**.
3. Chọn **Add** để thêm derived field.
4. Đặt **Name** là `TraceID` hoặc tên nhất quán theo convention của nhóm.
5. Chọn **Type = Regex in log line** nếu Trace ID nằm trong nội dung log.
6. Nhập regex có **một capture group** chứa đúng Trace ID.
7. Bật **Internal link**.
8. Chọn Tempo data source làm đích.
9. Ở trường **Query**, nhập chính xác `${__value.raw}` để truyền giá trị đã trích sang datasource đích.
10. Lưu và dùng **Show example log message** để thử regex với một log line thật đã được làm sạch.
11. Chọn **Save & test** nếu UI có nút này; sau đó mở Explore Loki và kiểm tra link trong log details.

Mẫu cấu hình:

```text
Name: TraceID
Type: Regex in log line
Regex: trace_id=([0-9a-fA-F]{32})
Internal link: On
Data source: Tempo - production
Query: ${__value.raw}
```

`${__value.raw}` phải được nhập như **giá trị cấu hình thực tế**, không chỉ để làm placeholder trong tài liệu. Nó chuyển giá trị derived field sang truy vấn trace của data source đích. Trace phải được ingest vào Tempo và ID phải đúng; derived field không tạo trace mới.

### 6.2. Regex phải có capture group chính xác

Grafana sử dụng **capture group đầu tiên** làm giá trị của derived field khi Type là Regex in log line. Những mẫu sau minh họa cho các format khác nhau:

| Format log | Regex minh họa |
| --- | --- |
| trace_id=4bf92f... | `trace_id=([0-9a-fA-F]{32})` |
| traceID=4bf92f... | `traceID=([0-9a-fA-F]{32})` |
| JSON "trace_id":"4bf92f..." | `"trace_id":"([0-9a-fA-F]{32})"` |
| JSON "traceId":"4bf92f..." | `"traceId":"([0-9a-fA-F]{32})"` |
| request_id=req-8f31 | `request_id=([A-Za-z0-9._-]+)` |

Các regex trong bảng là mẫu cho **log line đúng format**. Nếu JSON có khoảng trắng giữa key, dấu hai chấm và value, hãy dùng regex phù hợp với format thực tế hoặc parser JSON/structured metadata. Không tạo một regex rộng như `(\w+)` rồi hy vọng nó luôn bắt đúng ID; nó có thể bắt `ERROR`, tên service hoặc một từ trong message.

Ví dụ một log:

```text
level=error trace_id=4bf92f3577b34da6a3ce929d0e0e4736
request_id=req-8f31 message="inventory lookup timed out"
```

Regex `trace_id=([0-9a-fA-F]{32})` sẽ lấy **32 ký tự hex** sau `trace_id=`. Nếu hệ thống sử dụng một trace ID format khác, cần dùng pattern tương ứng và xác minh với backend tracing.

### 6.3. Mỗi format có thể cần một derived field riêng

Nếu một số service ghi `trace_id`, một số ghi `traceID`, và service cũ ghi `traceId`, một regex đơn không nhất thiết xử lý hết mọi định dạng an toàn. Tài liệu Grafana khuyến nghị tạo **một derived field entry riêng cho mỗi field name/format** khi ứng dụng dùng nhiều cách đặt tên.

Ví dụ:

| Derived field name | Regex |
| --- | --- |
| TraceID_snake | `trace_id=([0-9a-fA-F]{32})` |
| TraceID_camel | `traceId=([0-9a-fA-F]{32})` |
| TraceID_caps | `traceID=([0-9a-fA-F]{32})` |

Tốt hơn nữa, chuẩn hóa instrumentation để tất cả logs sử dụng cùng schema, thay vì duy trì nhiều regex dài hạn. Không tạo derived field trùng tên một cách tùy tiện nếu người dùng không phân biệt được nguồn.

### 6.4. Dùng Type = Label khi ID nằm ở label/metadata

Nếu Trace ID đã là một label key, structured metadata hoặc parsed field được trả về trong log details, có thể chọn **Type = Label**. Ở chế độ này, trường **Label** là regex khớp với **tên label key**, không phải giá trị trace ID.

Ví dụ:

```text
Name: TraceID
Type: Label
Label: trace[_]?id
Internal link: On
Data source: Tempo
Query: ${__value.raw}
```

Pattern `trace[_]?id` có thể match các key `trace_id` hoặc `traceid` theo quy tắc regex. Cần xác minh chính xác tên field/label trong Log details. Derived field Type = Label có thể match label được index, parsed hoặc structured metadata trả về; nó không làm cho một giá trị high-cardinality trở thành stream label.

**Đừng nhầm:**

- Type = Regex in log line: regex chạy trên **nội dung log line** và lấy capture group.
- Type = Label: regex khớp **tên key** trong các labels/fields có sẵn.

### 6.5. Derived field chỉ tạo một giá trị cho mỗi log line

Một derived field tạo **một giá trị cho mỗi log line**. Không dùng một derived field để kết hợp nhiều capture groups hoặc nhiều labels thành một ID ghép duy nhất. Nếu cần `trace_id` và `span_id`, tạo fields riêng hoặc dùng một cấu trúc query/data link phù hợp.

Ví dụ log:

```text
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
span_id=00f067aa0ba902b7
```

Tạo một derived field `TraceID` cho trace ID và, nếu cần, một field `SpanID` riêng. **Internal link tới Tempo** thường dùng Trace ID để mở trace; Span ID đơn lẻ không đủ để định danh toàn trace.

### 6.6. Debug regex bằng example log

Trong phần Derived fields, dùng **Show example log message** (nếu UI/version hỗ trợ):

1. Dán một log line mẫu đã loại bỏ secrets và dữ liệu cá nhân.
2. Xem field nào được trích xuất.
3. Kiểm tra giá trị có đủ 32 hex chars (đối với W3C trace ID version 00) không.
4. Thử một log line không có Trace ID; không được tạo ra link với một từ bất kỳ.
5. Thử một log line có request ID nhưng không có trace ID; field TraceID phải trống.
6. Lưu cấu hình và kiểm tra link từ một log line có trace thực trong Tempo.

Regex phức tạp trên khối lượng logs lớn có thể ảnh hưởng hiệu năng khi Grafana xử lý kết quả. Ưu tiên pattern ngắn, rõ; dùng parser/structured metadata phù hợp khi có thể.

## 7. Request ID: liên kết tới đâu nếu không có Trace ID?

Một request ID có thể rất hữu ích ngay cả khi không có tracing. Nhưng **đích liên kết phải hiểu request ID**.

### 7.1. Tìm request ID trong Loki

Nếu request ID nằm trong JSON log:

```logql
{service_name="checkout", environment="prod"}
  | json
  | request_id="req-8f31"
```

Nếu nằm trong structured metadata:

```logql
{service_name="checkout", environment="prod"}
  | request_id="req-8f31"
```

Nếu nằm trong logfmt:

```logql
{service_name="checkout", environment="prod"}
  | logfmt
  | request_id="req-8f31"
```

### 7.2. Tạo external link cho request ID

Nếu hệ thống quản lý request có trang tra cứu riêng, derived field có thể tạo **external link** tới URL đó khi người dùng mở log details. Ví dụ URL minh họa:

```text
https://request-console.example.test/requests/${__value.raw}
```

Đây là **địa chỉ mẫu**, không phải endpoint thật. Chỉ dùng khi nhóm sở hữu request console xác nhận URL, quyền và cách encode ID. Không gắn `request_id` vào internal Tempo link nếu Tempo chỉ tra cứu bằng Trace ID.

### 7.3. Request ID có thể ánh xạ tới nhiều trace

Trong hệ thống retry:

```text
request_id = req-8f31
  ├─ attempt 1 → trace_id = T1 (timeout)
  ├─ attempt 2 → trace_id = T2 (retry)
  └─ attempt 3 → trace_id = T3 (success)
```

Nếu một request ID bao trùm nhiều attempts, link một request ID tới **một Trace ID duy nhất** có thể làm mất lịch sử. Lúc đó:

- Tìm tất cả logs theo request ID trong Loki.
- Xem các Trace IDs xuất hiện trong các log lines.
- Mở từng trace hoặc một trang tổng hợp request/attempt có quyền truy cập.
- Ghi rõ request ID là operation-level hay attempt-level.

Nếu backend có một correlation service ánh xạ request ID sang traces, dùng link tới dịch vụ đó thay vì giả định Tempo hỗ trợ tìm trực tiếp theo request ID.

### 7.4. Tránh đưa ID nhạy cảm vào URL

Request ID/trace ID thường không phải credential, nhưng có thể là dữ liệu liên quan hoạt động khách hàng. URL có thể xuất hiện trong browser history, reverse-proxy logs, screenshots hoặc ticket. Nếu ID có thể tiết lộ thông tin:

- Chỉ chia sẻ link trong phạm vi quyền phù hợp.
- Không đưa access token, session ID hoặc customer secrets vào URL.
- Hạn chế ID/metadata nhạy cảm trong dashboard descriptions và annotations.
- Dùng authentication/authorization ở hệ thống đích; link không phải quyền truy cập.
- Cân nhắc link nội bộ hoặc trang tra cứu đã có cơ chế kiểm soát quyền.

## 8. Tempo trace-to-logs: từ span mở log liên quan

Derived field trên Loki tạo chiều **log → trace**. Muốn từ một span trong Tempo mở logs tương ứng, cấu hình thêm **Trace to logs** ở Tempo data source. Đây là hai nửa của một liên kết hai chiều.

### 8.1. Hai datasource có vai trò khác nhau

| Nơi cấu hình | Vai trò |
| --- | --- |
| **Tempo data source → Trace to logs** | Xác định Loki nào được truy vấn khi người dùng chọn span, time shifts, tag mapping, filter theo Trace ID/Span ID hoặc custom query |
| **Loki data source → Derived fields** | Trích Trace ID từ log line/field và tạo link tới Tempo |

Chỉ cấu hình Tempo mà không cấu hình Loki derived field thì link **log → trace** có thể không xuất hiện. Chỉ cấu hình Loki mà không cấu hình Tempo trace-to-logs thì chiều **span → logs** không hoạt động như mong muốn. Muốn correlation hai chiều, **cả hai phía phải được cấu hình và trỏ đúng datasource**.

### 8.2. Cấu hình Trace to logs trên Tempo data source

Trong Grafana có quyền chỉnh sửa data source:

1. Mở **Connections → Data sources** và chọn Tempo datasource.
2. Tìm phần **Trace to logs**.
3. Chọn Loki datasource làm đích.
4. Đặt **Span start time shift** và **Span end time shift** để mở rộng khoảng truy vấn logs quanh span.
5. Thêm **Tags** ánh xạ span attributes sang tên Loki labels tương ứng.
6. Chọn **Filter by trace ID** nếu muốn lọc logs của toàn trace.
7. Chỉ bật **Filter by span ID** nếu logs có ghi Span ID và muốn lọc ở cấp span.
8. Nếu cần, bật **Use custom query** và viết LogQL phù hợp với schema thật.
9. Dùng **Save & test** nếu phiên bản hiển thị nút này, sau đó mở một trace có logs đã biết để kiểm chứng.

### 8.3. Time shifts: log có thể nằm ngoài ranh giới span

Span timestamps chính xác tới milliseconds, nhưng ứng dụng có thể ghi log hơi trước hoặc sau thời điểm span bắt đầu/kết thúc. Nếu start/end shifts đều bằng 0, truy vấn logs có thể không tìm thấy dòng gần ranh giới.

Một điểm bắt đầu thường dùng trong tài liệu Grafana:

```text
Span start time shift: -2s
Span end time shift:    2s
```

Với batch/slow operations, có thể thử cửa sổ rộng hơn như 5s tùy semantics và lượng logs. Không đặt shift quá rộng mà không cân nhắc hiệu năng và kết quả không liên quan. **Time shift chỉ mở rộng time range**, không thay thế việc lọc service, environment và trace ID.

### 8.4. Tags phải ánh xạ đúng tên Loki label

Ví dụ span có attributes:

```text
service.name = checkout
deployment.environment.name = prod
k8s.namespace.name = orders
```

Loki streams có labels:

```text
service_name="checkout"
environment="prod"
namespace="orders"
```

Mapping có thể là:

| Span attribute | Loki label name |
| --- | --- |
| `service.name` | `service_name` |
| `deployment.environment.name` | `environment` |
| `k8s.namespace.name` | `namespace` |

**Tên Loki label phải khớp chính xác** với label thực tế. Nếu span attribute tồn tại nhưng key mapping gõ sai, link “Logs for this span” có thể không xuất hiện hoặc truy vấn không có kết quả mà không có lỗi rõ ràng.

Nên dùng các tags có **cardinality thấp** như service name, namespace, cluster để chọn stream. Không map Trace ID thành một stream label chỉ để filter theo trace; Trace ID nên được xử lý ở pipeline filter/structured metadata theo cấu hình Loki.

### 8.5. Filter by trace ID và Filter by span ID

| Tùy chọn | Ý nghĩa | Điều kiện |
| --- | --- | --- |
| **Filter by trace ID** | Lấy logs có cùng Trace ID, thường bao phủ toàn bộ trace | Ứng dụng phải ghi Trace ID trong logs/metadata và Loki query có thể lọc field đó |
| **Filter by span ID** | Thu hẹp logs về một span cụ thể | Log records phải ghi Span ID và query phải lọc đúng field |

Một điểm quan trọng: liên kết **Logs for this span** khi dùng Filter by trace ID thường trả về **mọi logs thuộc toàn trace**, không chỉ logs trong span đang chọn. Đây là hành vi có chủ đích để xem toàn bộ request. Nếu muốn logs riêng span, cần bật Filter by span ID khi schema hỗ trợ hoặc viết custom query lọc `span_id`.

Nếu ứng dụng không inject Trace ID vào logs, correlation có thể chỉ còn **time-range filter**. Khi đó kết quả có thể chứa logs của nhiều requests cùng service; đừng coi đó là log của đúng trace chỉ vì nó nằm gần timestamp.

### 8.6. Custom query với Loki

Khi query tự động không khớp schema, bật **Use custom query**. Một mẫu LogQL dùng các tag filters tự sinh và trace ID:

```logql
{${__tags}} | logfmt | trace_id="${__trace.traceId}"
```

Ở đây:

- `${__tags}` chèn các tag filters đã map từ span.
- `${__trace.traceId}` cung cấp Trace ID của trace đang xem.
- `logfmt` parse log lines theo format key/value.
- `trace_id` được lọc sau pipeline parser, không cần trở thành stream label.

Nếu Trace ID nằm trong JSON, dùng parser JSON:

```logql
{${__tags}} | json | trace_id="${__trace.traceId}"
```

Nếu `trace_id` là structured metadata, filter pipeline có thể dùng field đó sau selector:

```logql
{${__tags}} | trace_id="${__trace.traceId}"
```

Những biến trên thuộc **custom query context của Trace to logs**, không phải cú pháp chung có thể dán nguyên xi vào mọi Explore query. Kiểm tra biến được hỗ trợ trong editor của phiên bản đang dùng. Khi bật Use custom query, các toggles Filter by trace ID/Span ID có thể bị vô hiệu hóa vì chính custom query chịu trách nhiệm lọc.

### 8.7. Chọn filter theo trace hay span

**Dùng Filter by trace ID** khi:

- Muốn xem log từ gateway, checkout, inventory và payment của cùng request.
- Log lines có `trace_id` được truyền xuyên suốt.
- Người điều tra cần ngữ cảnh rộng của toàn request.

**Dùng Filter by span ID/custom query** khi:

- Cần cô lập log của một operation cụ thể.
- Instrumentation ghi `span_id` đúng context.
- Log volume của một trace quá lớn và người trực muốn thu hẹp.

Nếu nhiều logs không có Trace ID hoặc Span ID, mở time range rộng hơn chỉ giúp tìm thêm candidates; nó không tạo được correlation chính xác. Hãy cải thiện instrumentation khi cần độ chính xác.


## 9. Đọc và dùng liên kết trong Grafana Explore

### 9.1. Kiểm tra log details

Sau khi chạy LogQL trong Explore:

1. Chọn đúng Loki datasource và time range.
2. Chạy selector theo service/environment để giảm phạm vi.
3. Mở một log line có Trace ID thật.
4. Xem **log details** và các nhóm fields mà datasource trả về: indexed labels, structured metadata, parsed fields.
5. Xác nhận field `trace_id` hoặc derived field `TraceID` có đúng value.
6. Bấm link nội bộ tới Tempo nếu link xuất hiện.
7. Xác minh trace detail hiển thị đúng Trace ID, tenant và thời điểm.

Derived field link thường xuất hiện **trong log details**. Không giả định mọi visualization hoặc mọi kiểu log row sẽ hiển thị nó ở cùng vị trí. Tùy giao diện/version, có thể có phần preview trace khi log line có trace link.

### 9.2. Mở trace đúng datasource

Một link có thể mở Tempo nhưng vẫn không ra trace vì:

- Target datasource UID trỏ tới Tempo lab trong khi log thuộc production.
- Trace thuộc tenant khác.
- Trace đã hết retention hoặc chưa được ingest.
- Regex trích ra request ID/span ID thay vì Trace ID.
- Trace ID bị cắt, thêm prefix/suffix hoặc đổi format.

Kiểm tra UID của Tempo datasource, tenant/auth và Trace ID đã trích. **Tên datasource có thể giống nhau ở các môi trường; UID mới là tham chiếu liên kết cần ổn định.**

### 9.3. Link nội bộ và external link

| Kiểu link | Đích | Cách dùng |
| --- | --- | --- |
| **Internal link** | Datasource khác trong Grafana, ví dụ Tempo | Chọn datasource đích và truyền giá trị bằng `${__value.raw}` |
| **External link** | Trang request console, ticket hoặc hệ thống nghiệp vụ | URL được nhóm sở hữu xác nhận, chèn giá trị ID an toàn |

Internal link không cần tự ghép URL Tempo nếu datasource có query link được hỗ trợ. External link cần URL đúng schema, encoding và quyền. Không dùng external URL không được kiểm soát để đưa log values tới hostname tùy ý.

### 9.4. Trace ID trong metrics exemplars

Một số hệ thống còn gắn Trace ID vào **Prometheus exemplars**. Khi cấu hình exemplar support và liên kết đúng datasource, người dùng có thể đi từ một điểm metric tới trace. Đây là một đường liên kết khác với Loki derived fields:

- Logs → traces: Loki derived fields.
- Traces → logs: Tempo Trace to logs.
- Metrics → traces: exemplars/correlation của metrics datasource.

Không cần đưa Trace ID thành Prometheus label cho mỗi sample; cách đó có thể tạo cardinality rất cao. Dùng cơ chế exemplar/correlation phù hợp thay vì biến ID duy nhất thành label.

## 10. Đảm bảo correlation không làm lộ dữ liệu hoặc vượt quyền

### 10.1. Trace ID không phải credential, nhưng log vẫn có thể nhạy cảm

Trace ID theo chuẩn thường là định danh ngẫu nhiên, không phải token xác thực. Tuy vậy, một link có thể đưa người xem tới log chứa thông tin khách hàng, URL nội bộ, lỗi ứng dụng hoặc payload nhạy cảm.

- Quyền đọc Loki và Tempo phải được kiểm soát ở datasource/backend.
- Link không tự cấp quyền; người dùng vẫn phải được xác thực và ủy quyền ở đích.
- Không ghi access token, session cookie, API key hoặc mật khẩu vào logs để tiện tìm.
- Không đưa dữ liệu cá nhân hoặc customer IDs vào URL nếu chính sách không cho phép.
- Không chia sẻ trace links ra ngoài nhóm được phép chỉ vì URL mở được trong browser.

### 10.2. Tenant và môi trường phải khớp

Với Loki/Tempo multi-tenant, cần giữ context tenant tương ứng. Một trace ID có thể không duy nhất toàn bộ tổ chức hoặc có thể không được tìm thấy ở tenant hiện tại. Không bỏ tenant filter để “thử xem ở nơi khác” nếu không có quyền.

Nên phân biệt rõ:

```text
Loki source: loki-prod / tenant=orders-prod
Tempo target: tempo-prod / tenant=orders-prod
service_name: checkout
environment: prod
trace_id: [ID đã trích từ log]
```

Đây là mẫu ghi chú, không phải cấu hình auth. Không nhúng tenant secrets hoặc auth headers vào derived field URL.

### 10.3. Request ID có thể là dữ liệu nhạy cảm

Request ID thường không phải bí mật, nhưng đôi khi chứa mã đơn hàng, account identifier hoặc token không an toàn do thiết kế ứng dụng. Hãy dùng ID opaque, khó đoán và không nhúng PII. Nếu request ID có thể suy ra người dùng/giao dịch, external link cần quyền kiểm soát và audit phù hợp.

### 10.4. Regex và URL không được biến thành lệnh

Log content là dữ liệu đầu vào, có thể chứa ký tự do client kiểm soát. Không dùng derived field để:

- Ghép hostname hoặc path tùy ý từ log line.
- Đưa raw log content vào query URL mà không encode/validate.
- Chèn một field không tin cậy vào SQL/LogQL/API body như một đoạn query.
- Bỏ qua tenant/environment restrictions vì field có value hợp lệ về cú pháp.

Chỉ trích **định danh có schema**, validate format, và trỏ tới datasource/hostname được cấu hình sẵn.

### 10.5. Provisioned datasource và UID ổn định

Nếu Loki/Tempo datasource được tạo bằng provisioning, UI có thể không cho sửa Derived fields hoặc Trace to logs settings. Khi đó cập nhật **provisioning source of truth** theo quy trình của nhóm, không tìm cách ghi đè bằng UI.

Nên đặt **UID tường minh và ổn định** cho Loki và Tempo datasource. Nếu datasource không khai báo UID rõ, Grafana có thể suy UID từ tên; đổi tên datasource có thể đổi UID và làm derived fields/correlations trỏ tới UID cũ.

Sau khi provision:

1. Kiểm tra Loki derived field còn trỏ tới đúng Tempo UID.
2. Kiểm tra Tempo Trace to logs còn trỏ tới đúng Loki UID.
3. Reload dashboard và thử log line có trace thật.
4. Thử trace span có logs thật.
5. Xác minh quyền và tenant ở cả hai phía.

## 11. Chẩn đoán liên kết Trace ID/Request ID

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| Không thấy field TraceID trong log details | Regex không match, sai field name hoặc ID không nằm trong log line | Dùng Show example log message và xem field thực |
| Derived field không hiện link | Capture group rỗng, Type sai hoặc chưa bật Internal link | Kiểm tra Type, regex, target datasource và Query |
| Regex bắt chữ ERROR thay vì ID | Pattern quá rộng, capture group không đúng | Dùng pattern giới hạn 32 hex chars cho W3C Trace ID |
| Chỉ một số service có link | Các service dùng field names/format khác nhau | Chuẩn hóa schema hoặc thêm derived field riêng |
| Link mở Tempo nhưng không có trace | Trace không được ingest/sampled/retention, sai tenant hoặc ID sai | Tìm ID trực tiếp trong Tempo và kiểm tra datasource UID |
| Link mở sai trace | Regex bắt nhầm request ID hoặc một chuỗi hex khác | So giá trị extracted với Trace ID trong log và trace |
| Link từ request ID không tìm thấy trace | Request ID không phải Trace ID | Tìm request ID trong Loki/request console; tìm Trace ID tương ứng |
| Link mở trace nhưng span không được chọn | Chỉ truyền Trace ID, chưa có span ID context | Dùng trace detail hoặc link/correlation hỗ trợ span |
| Tempo không hiện Logs for this span | Chưa cấu hình Loki, tag mapping sai hoặc span thiếu tag | Kiểm tra Tempo Trace to logs và span attributes |
| Logs for this span trả quá nhiều dòng | Filter by trace ID lấy toàn trace | Bật span ID filter nếu logs có span ID hoặc dùng custom query |
| Logs for this span chỉ lọc theo thời gian | Log không chứa trace ID hoặc filter không bật | Xác minh instrumentation và trace ID field |
| Link không tìm được logs sát ranh giới span | Start/end time shifts = 0 hoặc quá hẹp | Thử shift như -2s/+2s và kiểm tra time range |
| Tag mapping không có lỗi nhưng query rỗng | Loki label key khác tên span mapping | So chính xác labels trong stream selector |
| Query custom báo lỗi | Dùng biến sai context, parser sai format hoặc syntax LogQL sai | Kiểm tra query preview/editor và chạy LogQL tương đương trong Explore |
| Dùng structured metadata nhưng selector không match | Metadata không phải indexed stream label | Đặt filter sau `|` trong pipeline, không đặt trong `{}` |
| Query chậm sau khi thêm Trace ID labels | Cardinality tăng do ID duy nhất thành stream label | Kiểm tra label design; chuyển ID sang structured metadata/parsed field |
| Derived field không sửa được | Loki datasource được provisioned | Sửa file/config provisioning theo source of truth |
| Link hỏng sau khi rename datasource | UID target đổi hoặc cấu hình vẫn tham chiếu UID cũ | Kiểm tra UID thực trong URL/settings/provisioning |
| Trace ID đúng nhưng logs ở service khác | Tag mapping/service scope hoặc propagation sai | Kiểm tra resource attributes, labels và trace spans |
| Request ID trả nhiều trace | Retry/multi-attempt hoặc ID có scope rộng | Xem attempt ID, mapping và contract của ứng dụng |
| Link không hoạt động cho log sampled | Trace không được lưu hoặc log/trace sampling khác nhau | Xác minh sampling policy và export pipeline |

### 11.1. Trình tự debug ngắn

1. **Nguồn log:** log line có thật `trace_id`/`request_id` không?
2. **Field location:** indexed label, structured metadata hay parsed field?
3. **Extraction:** regex/parser trả chính xác ID nào?
4. **Link config:** internal/external, target UID và query macro đã đúng chưa?
5. **Trace existence:** Tempo có trace ID trong tenant và retention không?
6. **Reverse link:** Tempo Trace to logs có Loki datasource, tags và time shifts đúng không?
7. **Scope:** service, namespace, environment, cluster có khớp không?
8. **Authorization:** người dùng có quyền đọc hai datasource không?
9. **Propagation:** downstream có cùng trace context hay đã tạo trace mới?
10. **Performance:** query time range, label cardinality, regex complexity có hợp lý không?

Đổi **một yếu tố mỗi lần** và lưu một log line mẫu đã làm sạch để tái hiện lỗi.

## 12. Tình huống điều tra: từ request ID tới trace bị lỗi

**Kịch bản giả định:** khách hàng báo request `req-8f31` bị timeout. Dashboard metrics cho thấy checkout có p95 latency tăng, nhưng người trực chưa biết dependency nào chậm.

### 12.1. Bắt đầu từ request ID

Người trực mở Explore Loki và tìm:

```logql
{service_name="checkout", environment="prod"}
  | json
  | request_id="req-8f31"
```

Kết quả giả định có ba log lines:

| Time UTC | Service | Request ID | Trace ID | Message |
| --- | --- | --- | --- | --- |
| 06:25:31.400 | gateway | req-8f31 | T1 | request accepted |
| 06:25:31.482 | checkout | req-8f31 | T1 | inventory lookup timed out |
| 06:25:31.490 | checkout | req-8f31 | T1 | response 504 |

Ở đây ba log lines dùng cùng Trace ID T1. Nếu hệ thống retry và có T2/T3, phải giữ cả mapping attempts; không chọn một ID duy nhất nếu chưa hiểu request contract.

### 12.2. Mở Tempo bằng derived field

Người trực mở log details của dòng checkout, kiểm tra derived field `TraceID` trích đúng T1, sau đó bấm internal link tới Tempo. Trong trace:

- Xác nhận service/resource checkout và thời gian.
- Xem span inventory client call có status/error và duration bất thường.
- Xem span server checkout và parent/child relationship.
- Đối chiếu Span ID trong log nếu cần thu hẹp.

Nếu link mở Tempo nhưng không có trace T1, kiểm tra tenant, sampling và ingestion trước khi kết luận regex sai.

### 12.3. Từ span quay lại logs

Trong Tempo, người trực chọn span inventory và bấm **Logs for this span**. Trace to logs đã map:

```text
service.name → service_name
deployment.environment.name → environment
k8s.namespace.name → namespace
```

với start shift -2s, end shift +2s. Query Loki tìm logs theo tag filters và Trace ID T1. Nếu bật Filter by trace ID, kết quả có thể chứa logs của cả gateway, checkout và inventory; điều đó là bình thường.

### 12.4. Đối chiếu mã yêu cầu và Trace ID

Trong ví dụ này:

- Request ID `req-8f31` giúp tìm các log lines thuộc request theo ứng dụng.
- Trace ID T1 giúp mở toàn distributed trace.
- Span ID của inventory giúp định vị operation gây chậm.

Nếu request ID đại diện một logical operation có nhiều attempts, cần xem tất cả trace IDs tương ứng để xác định retry nào thất bại/thành công. Không giả định một request ID luôn có một trace.

### 12.5. Kết luận có căn cứ

Nhận định hợp lệ: “Log của request req-8f31 chứa Trace ID T1. Tempo trace T1 cho thấy span inventory client call trả lỗi/timeout trong khoảng tương ứng. Cần kiểm tra thêm logs/metrics của inventory để xác định nguyên nhân phía dependency.”

Nhận định chưa chứng minh: “Inventory chắc chắn bị outage toàn hệ thống vì một trace có span timeout.” Một trace là bằng chứng của một request; cần metrics và nhiều bằng chứng độc lập để đánh giá phạm vi ảnh hưởng.

## 13. Bài thực hành: tạo liên kết hai chiều giữa Loki và Tempo

### Mục tiêu và điều kiện lab

Trong một Grafana lab được phép, tạo luồng:

**Log line có Trace ID → Loki derived field → Tempo trace**, và chiều ngược lại **Tempo span → Trace to logs → Loki logs**.

Đồng thời tạo một liên kết riêng cho `request_id` tới nơi tra cứu request nếu có mock console. Nếu không có mock console, chỉ kiểm tra tìm request ID trong Loki; không tự gọi một API ngoài hệ thống.

Điều kiện:

- Có Loki và Tempo datasource lab hoạt động, người học có quyền cấu hình.
- Có một trace lab đã ingest vào Tempo.
- Có logs cùng Trace ID gửi vào Loki.
- Cả hai nguồn dùng một tenant/environment nhất quán.
- Nếu chỉ có dữ liệu mẫu mà chưa ingest thật, đánh dấu **SIMULATED/NOT_VERIFIED**; không tuyên bố link đã hoạt động với backend thật.

### Bộ dữ liệu mẫu

Trace ID mẫu theo W3C Trace Context version 00:

```text
trace_id = 4bf92f3577b34da6a3ce929d0e0e4736
span_id  = 00f067aa0ba902b7
request_id = req-8f31
```

Một log line JSON:

```json
{
  "timestamp": "2026-12-08T06:25:31.482Z",
  "level": "ERROR",
  "service_name": "checkout",
  "environment": "lab",
  "message": "inventory lookup timed out",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "request_id": "req-8f31"
}
```

Đây là **dữ liệu giả lập để kiểm tra**, không phải log production. Trace ID mẫu chỉ hợp lệ nếu trace cùng ID thực sự được ingest vào Tempo lab.

### Phần A — Xác minh instrumentation và log schema

1. Ghi Grafana version, Loki datasource UID, Tempo datasource UID và tenant lab.
2. Xác nhận Loki và Tempo đều kết nối được; ghi lại kết quả Save & test.
3. Xác nhận trace lab có tồn tại trong Tempo bằng Trace ID đã chọn.
4. Mở trace và ghi Trace ID, một Span ID, service name và thời gian bắt đầu/kết thúc.
5. Xác nhận log line có cùng Trace ID và Span ID; không chỉ có request ID.
6. Xác nhận request ID có hợp đồng rõ: request-level, attempt-level hay operation-level.
7. Kiểm tra log fields là JSON, logfmt hay text; ghi tên field đúng hoa/thường.
8. Kiểm tra Loki stream labels chỉ dùng các chiều ít cardinality như service, environment, namespace, cluster.
9. Kiểm tra Trace ID/Span ID/Request ID nằm trong log body, parsed fields hoặc structured metadata, không tạo stream label duy nhất cho mỗi request.
10. Nếu dùng structured metadata, xác nhận Loki schema/version/config hỗ trợ và metadata thực sự xuất hiện trong query results.

### Phần B — Tạo link từ Loki sang Tempo

11. Mở Loki datasource → Additional settings → Derived fields.
12. Thêm field `TraceID` với Type **Regex in log line** nếu ID nằm trong log text.
13. Dùng regex `trace_id=([0-9a-fA-F]{32})` cho logfmt/text có format tương ứng.
14. Nếu log là JSON một dòng, thử regex phù hợp như `"trace_id":"([0-9a-fA-F]{32})"` hoặc dùng Type Label nếu field đã được parse/đưa vào metadata.
15. Bật **Internal link**, chọn Tempo lab datasource và nhập `${__value.raw}` vào Query.
16. Dùng **Show example log message** để thử một log có Trace ID và một log không có Trace ID.
17. Kiểm tra capture group lấy đúng 32 ký tự hex, không lấy `request_id`, `span_id` hay từ trong message.
18. Lưu datasource; mở Explore Loki trong đúng time range.
19. Mở log details và xác nhận derived field/trace link xuất hiện.
20. Click link và xác minh Tempo mở đúng Trace ID trong đúng tenant.
21. Nếu nhiều service dùng các tên `trace_id`, `traceID`, `traceId` khác nhau, thêm derived field riêng hoặc chuẩn hóa schema; ghi lại cách xử lý.

### Phần C — Tìm Request ID độc lập

22. Chạy LogQL JSON query theo `request_id` và service/environment.
23. Xác minh các logs cùng request ID có thể thuộc một hoặc nhiều trace nếu có retries.
24. Nếu có mock request console, cấu hình external link dùng request ID theo URL contract đã xác nhận.
25. Kiểm tra URL không chứa secrets/PII và người dùng phải có quyền tại trang đích.
26. Nếu không có request console, đánh dấu external link là **NOT_VERIFIED**; vẫn hoàn thành kiểm tra Loki query.

### Phần D — Từ Tempo span quay lại Loki

27. Mở Tempo datasource → Trace to logs và chọn Loki lab datasource.
28. Đặt Span start time shift = `-2s`, Span end time shift = `2s` làm giá trị thử ban đầu.
29. Map span attribute `service.name` tới Loki label `service_name`.
30. Nếu có, map environment/namespace/cluster tới đúng tên labels thực tế; xác minh chính tả và case.
31. Bật **Filter by trace ID** và kiểm tra link **Logs for this span** trả các logs thuộc trace.
32. So sánh kết quả với kỳ vọng: filter by trace ID có thể trả logs từ nhiều spans/services trong cùng trace.
33. Chỉ thử **Filter by span ID** nếu logs thật có field `span_id`.
34. Nếu trace ID là structured metadata, thử custom query filter sau selector thay vì đặt ID vào stream selector.
35. Nếu bật custom query, kiểm tra cú pháp và biến context trong editor; nhớ rằng custom query có thể thay thế toggles filter tự động.

### Phần E — Thử lỗi và xác minh giới hạn

36. Thử một log có request ID nhưng không có Trace ID; link Tempo không được tạo từ request ID.
37. Thử một log có Trace ID không tồn tại trong Tempo; link có thể mở Tempo nhưng không có trace.
38. Thử sai field name/capture group; xác nhận derived field không xuất hiện hoặc trích rỗng.
39. Thử trace thuộc tenant khác bằng dữ liệu lab được phép; xác minh link không vượt tenant boundary.
40. Nếu datasource được provisioned, thử đọc cấu hình/UID và xác nhận UI có thể chỉ đọc; không sửa ngoài source of truth.
41. Xác nhận UID Loki/Tempo ổn định sau provisioning; không chỉ dựa vào tên datasource.
42. Ghi thời gian query, số log lines và ảnh hưởng time shift; không mở range rộng hơn cần thiết.
43. Xác nhận log/trace sampling và retention; phân biệt không có trace với link cấu hình sai.
44. Hoàn thành phiếu kết quả bên dưới với PASS, FAIL hoặc NOT_VERIFIED.

### Phiếu kết quả

| Hạng mục | Ghi nhận |
| --- | --- |
| Grafana version | … |
| Loki datasource UID / tenant | … |
| Tempo datasource UID / tenant | … |
| Trace ID và Span ID mẫu | … |
| Request ID và phạm vi semantics | … |
| Log format và field names | … |
| ID nằm ở body/parsed field/structured metadata? | … |
| Indexed labels có cardinality thấp? | PASS / FAIL |
| Loki derived field regex/type | … |
| Giá trị capture group có đúng? | PASS / FAIL |
| Internal link target và Query | … |
| Log → Tempo mở đúng trace? | PASS / FAIL / NOT_VERIFIED |
| Tempo tags mapping → Loki labels | … |
| Start/end time shifts | … |
| Filter by trace ID / span ID | … |
| Span → logs mở đúng phạm vi? | PASS / FAIL / NOT_VERIFIED |
| Request ID query / external link | … |
| Tenant/auth/permissions | PASS / FAIL |
| Sampling/retention/data freshness | … |
| Sau provisioning/UID check | PASS / FAIL / NOT_VERIFIED |
| Kết quả cuối | PASS / FAIL / NOT_VERIFIED |

**Tiêu chí đạt:** người học phân biệt đúng request ID, trace ID và span ID; chứng minh một log line có Trace ID hợp lệ mở được trace tương ứng; chứng minh một span mở được logs đúng service/time window; không đưa ID cardinality cao thành Loki stream labels; và ghi rõ trường hợp không có trace do sampling/retention thay vì đổ lỗi cho regex.

## 14. Câu hỏi tự kiểm tra

**1. Trace ID và Span ID khác nhau thế nào?**  
Trace ID định danh toàn distributed trace; Span ID định danh một span trong trace. Một trace có nhiều spans.

**2. Request ID có luôn bằng Trace ID không?**  
Không. Request ID theo hợp đồng ứng dụng; một request ID có thể gắn với một trace, nhiều traces do retries hoặc không có trace.

**3. Trong W3C Trace Context version 00, Trace ID có bao nhiêu ký tự hex?**  
32 ký tự hex thường, tương ứng 16 bytes và không được toàn số 0.

**4. `traceparent` có phải một request ID không?**  
Không. Đây là header truyền trace context, gồm version, trace-id, parent-id và trace-flags.

**5. Vì sao không nên dùng Trace ID làm Loki stream label?**  
Trace ID có cardinality rất cao; mỗi giá trị có thể tạo stream riêng, gây tăng index/stream count và giảm hiệu năng.

**6. Nếu cần lọc Trace ID thường xuyên trong Loki, nên lưu ở đâu?**  
Structured metadata hoặc trong log line để parse tại query time, tùy schema/config và workload; không mặc định dùng indexed labels.

**7. Derived field Type = Regex in log line lấy giá trị nào?**  
Grafana dùng **capture group đầu tiên** trong regex làm derived field value.

**8. Derived field Type = Label khớp điều gì?**  
Regex khớp tên label key/field key, không khớp giá trị trace ID.

**9. Query của Loki derived field internal link thường dùng giá trị nào để truyền sang Tempo?**  
`${__value.raw}` để truyền giá trị vừa trích xuất.

**10. Nếu request ID không phải Trace ID, có nên dùng nó làm internal Tempo query không?**  
Không, trừ khi tracing backend có hợp đồng hỗ trợ chính request ID đó. Mặc định hãy tìm request ID trong Loki hoặc mở hệ thống tra cứu request.

**11. Vì sao phải cấu hình cả Loki derived fields và Tempo Trace to logs?**  
Loki derived fields tạo chiều log → trace; Tempo Trace to logs tạo chiều span → logs. Muốn correlation hai chiều cần cả hai phía.

**12. Filter by trace ID trong Tempo Trace to logs trả về logs của span đang chọn hay cả trace?**  
Thông thường là **mọi logs thuộc toàn trace** có cùng Trace ID. Muốn thu hẹp theo span cần Span ID field và filter/custom query phù hợp.

**13. Vì sao Trace to logs có thể không hiện link dù span có service name?**  
Ít nhất một tag được cấu hình phải tồn tại trên span và mapping tới đúng Loki label key; nếu không, link có thể không xuất hiện.

**14. Tại sao cần start time shift -2s và end time shift +2s?**  
Log timestamps có thể lệch nhẹ so với span boundaries; mở rộng khoảng giúp tìm log trước/sau ranh giới. Cần chỉnh theo workload và lượng logs.

**15. Một link mở Tempo nhưng không có trace chứng minh regex sai không?**  
Không. Trace có thể chưa ingest, bị sampling, hết retention, sai tenant/datasource UID hoặc ID trích xuất không đúng.

**16. Một trace ID có thể xuất hiện ở nhiều service logs không?**  
Có. Trace ID được dùng chung trong các spans của distributed trace; các service có thể ghi log cùng Trace ID nếu context được truyền đúng.

**17. Một request ID có thể có nhiều trace ID không?**  
Có, chẳng hạn mỗi retry tạo một trace riêng trong khi request ID đại diện operation lớn hơn.

**18. Nếu logs có Trace ID nhưng downstream spans có Trace ID khác, nên sửa regex nào?**  
Kiểm tra context propagation/instrumentation trước. Regex chỉ trích ID đang có trong log; nó không nối các traces bị tách.

**19. Vì sao nên giữ datasource UID ổn định khi provisioning?**  
Derived fields và correlations tham chiếu target datasource bằng UID; đổi tên datasource có thể làm UID suy ra thay đổi và link hỏng.

**20. Có thể coi log không có Trace ID là log không thuộc request không?**  
Không. Instrumentation có thể chưa inject context, log có thể đến từ background job, hoặc pipeline/parser đã làm mất field. Cần kiểm tra nguồn.

## 15. Tài liệu tham khảo và giới hạn phiên bản

Các tài liệu chính thức để đối chiếu cấu hình trên Grafana instance thực tế:

1. [Grafana — Configure trace to logs correlation](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/configure-trace-to-logs/): cấu hình hai chiều, time shifts, tag mapping, Filter by trace ID/Span ID, custom query và Loki derived fields.
2. [Grafana — Configure the Loki data source: Derived fields](https://grafana.com/docs/grafana/latest/datasources/loki/configure/): Regex/Label types, capture group, internal/external links, `${__value.raw}` và giới hạn một giá trị mỗi log line.
3. [Grafana — Troubleshoot Tempo data source issues](https://grafana.com/docs/grafana/latest/datasources/tempo/troubleshooting/): kiểm tra derived fields, trace links, tag mapping và UID sau rename.
4. [Grafana Loki — Structured metadata](https://grafana.com/docs/loki/latest/get-started/labels/structured-metadata/): nơi lưu metadata cardinality cao và điều kiện schema/index.
5. [Grafana Loki — Cardinality](https://grafana.com/docs/loki/latest/get-started/labels/cardinality/): vì sao Trace ID, Request ID không phù hợp làm indexed labels.
6. [OpenTelemetry — Trace Context in non-OTLP Log Formats](https://opentelemetry.io/docs/specs/otel/compatibility/logging_trace_context/): quy ước field `trace_id`, `span_id`, `trace_flags`.
7. [W3C — Trace Context](https://www.w3.org/TR/trace-context/): định dạng `traceparent`, Trace ID và parent ID.
8. [OpenTelemetry — Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/): Timestamp, ObservedTimestamp, TraceId, SpanId, Body, Resource và Attributes.

Đường dẫn `/latest/` có thể đổi khi Grafana phát hành phiên bản mới. UI, API, datasource provisioning và các loại link được hỗ trợ có thể khác giữa phiên bản/plugin. Trước khi triển khai, kiểm tra **Grafana version, Loki schema/config, Tempo UID, tenant và quyền truy cập** của chính môi trường đang dùng.

## Ghi nhớ

**Trace ID mở toàn bộ distributed trace; Span ID chỉ một operation; Request ID theo hợp đồng của ứng dụng.** Hãy ghi những định danh này trong logs bằng schema ổn định, truyền trace context xuyên service, và lưu ID cardinality cao trong structured metadata hoặc parsed fields thay vì biến chúng thành Loki stream labels. Dùng **Loki derived fields** để trích Trace ID và mở Tempo; cấu hình **Tempo Trace to logs** để từ span truy vấn Loki bằng service labels, time shifts và Trace/Span ID. Request ID chỉ nên mở đúng hệ thống hiểu request ID đó. Khi link không có kết quả, kiểm tra extraction, datasource UID, tenant, propagation, sampling và retention trước khi kết luận. **Một liên kết chỉ có giá trị khi ID được trích đúng, backend đích chứa đúng đối tượng và người dùng có quyền xem dữ liệu đó.**

