# Lọc hoặc che dữ liệu tại nguồn và tại Collector

Telemetry có thể chứa dữ liệu nhạy cảm trong span attributes, log body, exception messages, HTTP headers, URL, baggage hoặc metric dimensions. Khi những dữ liệu này được gửi đến Collector và backend, chúng có thể xuất hiện trong queue, file, index tìm kiếm, dashboard và bản sao lưu. Cách bảo vệ hiệu quả là chỉ thu thập dữ liệu cần thiết ngay từ ứng dụng, sau đó dùng Collector làm lớp kiểm soát bổ sung trước khi export.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, ứng dụng Java/Spring Boot tạo traces, metrics và logs có ngữ cảnh thống nhất rồi gửi qua OTLP. Bài này hướng dẫn phân loại dữ liệu, giảm thiểu dữ liệu tại nguồn, lọc/che header, URL, exception, logs và metric attributes; sử dụng `attributes`, `transform` và `filter` processors trong Collector; đồng thời kiểm thử để bảo đảm dữ liệu nhạy cảm không lọt qua pipeline.

## 1. Vì sao cần bảo vệ dữ liệu telemetry?

Telemetry phục vụ điều tra và vận hành, nhưng không phải mọi dữ liệu hữu ích cho ứng dụng đều phù hợp để lưu trong hệ thống observability. Ví dụ:

- HTTP request có thể chứa `Authorization`, cookie, session ID hoặc query token.
- URL có thể chứa email, số điện thoại, mã đơn hàng hoặc thông tin tìm kiếm của người dùng.
- Exception message có thể chứa SQL, connection string, payload hoặc dữ liệu từ hệ thống bên ngoài.
- Log body có thể chứa toàn bộ request/response JSON.
- Baggage có thể truyền thông tin người dùng hoặc tenant qua nhiều dịch vụ.
- Metric attributes có thể vô tình chứa user ID, email hoặc ID giao dịch duy nhất.

Khi dữ liệu đã đến backend, nó có thể được sao chép sang nhiều nơi và tồn tại theo retention policy. Xóa một attribute ở dashboard không đồng nghĩa dữ liệu đã biến mất khỏi queue, raw storage, index hoặc backup.

## 2. Phân loại trước khi thu thập

Hãy xác định dữ liệu nào được phép ghi vào telemetry trước khi chọn processor. Một cách phân loại thực dụng:

| Nhóm | Ví dụ | Cách xử lý đề xuất |
|---|---|---|
| Vận hành công khai/nội bộ | service name, version, environment, route template | Có thể thu thập theo chính sách |
| Định danh kỹ thuật | host, pod, deployment, region | Thu thập khi cần cho truy vấn vận hành |
| Dữ liệu cá nhân | email, phone, IP gắn với người dùng, user ID | Tránh thu thập; nếu có nhu cầu hợp lệ, dùng giá trị giảm định danh theo chính sách |
| Bí mật xác thực | access token, password, cookie, API key, private key | Không ghi vào telemetry; xóa/che ngay tại nguồn |
| Nội dung nghiệp vụ | request body, payment details, order payload | Chỉ ghi các trường đã allowlist và thực sự cần thiết |
| Dữ liệu có cardinality cao | request ID, session ID, order ID, raw URL | Không dùng làm metric dimensions; chỉ giữ ở trace/log nếu có lý do và được phép |

Phân loại cần bao gồm cả attributes tự động sinh bởi Java agent, logging framework, thư viện HTTP/DB và custom instrumentation. Dữ liệu nhạy cảm có thể được thêm bởi instrumentation tự động dù code nghiệp vụ không gọi `setAttribute()`.

## 3. Hai lớp kiểm soát: tại nguồn và tại Collector

<text color="secondary" size="sm">Source-side minimization là lớp bảo vệ chính; Collector là lớp phòng vệ bổ sung cho nhiều nguồn telemetry.</text>

```mermaid
flowchart TD
    A[HTTP request / business data] --> B[Spring Boot application]
    B --> C[Source-side allowlist and sanitization]
    C --> D[OTel SDK / Java agent / logging appender]
    D --> E[OTLP receiver]
    E --> F[Collector attributes / transform / filter]
    F --> G[Exporter queue]
    G --> H[Telemetry backend]
    B -. raw logs .-> I[Log file]
    I --> J[filelog receiver]
    J --> F
```

**Tại nguồn:** ngăn dữ liệu nhạy cảm được tạo thành span/log/metric ngay từ đầu. Điều này giảm nguy cơ dữ liệu đi qua mạng, nằm trong SDK queue, file log hoặc Collector queue.

**Tại Collector:** kiểm tra và xử lý lại telemetry từ nhiều ứng dụng, agent hoặc nguồn pull. Lớp này hữu ích khi một ứng dụng cấu hình sai hoặc có nguồn chưa thể chỉnh sửa ngay.

Collector không thể bảo vệ dữ liệu đã được ghi vào file log trước khi `filelog` đọc file. Nếu file nguồn chứa password, token hoặc dữ liệu cá nhân, cần xử lý ở logging layer và kiểm soát quyền/retention của file đó.

## 4. Giảm thiểu dữ liệu ngay trong Java/Spring Boot

Nguyên tắc đầu tiên là chỉ ghi những thuộc tính phục vụ một câu hỏi vận hành cụ thể. Dùng route template, status class và operation name thay cho giá trị định danh theo từng request.

Ví dụ instrumentation có kiểm soát:

```java
Span span = tracer.spanBuilder("POST /orders/{orderId}").startSpan();
try (Scope scope = span.makeCurrent()) {
    span.setAttribute("http.request.method", "POST");
    span.setAttribute("http.route", "/orders/{orderId}");
    span.setAttribute("checkout.channel", "web");
    span.setAttribute("checkout.result", "accepted");

    // Không ghi raw request body, Authorization header,
    // cookie, email hoặc order ID vào span attributes.
    processOrder(request);
} finally {
    span.end();
}
```

Các thuộc tính trong ví dụ mô tả loại operation và route ổn định. Không dùng `request.toString()` hoặc serialize toàn bộ request để đưa vào span.

### 4.1. Dùng allowlist thay vì thu thập mọi thứ rồi mới xóa

Với custom instrumentation, tạo một danh sách trường được phép:

- `http.request.method`
- `http.route`
- `http.response.status_code`
- `server.address` hoặc service identity phù hợp
- operation type, result class hoặc error category không chứa nội dung bí mật

Tránh tự động sao chép toàn bộ request headers, query parameters, request body hoặc object nghiệp vụ vào span. Khi cần header capture từ Java agent, chỉ bật allowlist header cần thiết và kiểm tra property đúng với phiên bản instrumentation đang chạy. Không capture mặc định `Authorization`, `Cookie`, `Set-Cookie`, API key hoặc header chứa credential.

### 4.2. Bảo vệ exception và stack trace

Exception hữu ích cho điều tra nhưng message có thể chứa dữ liệu nhạy cảm. Ví dụ lỗi kết nối có thể in connection string; lỗi validation có thể in giá trị input; lỗi thanh toán có thể chứa token từ upstream.

Chỉ ghi exception đã được kiểm tra hoặc chuyển thành thông tin an toàn:

```java
try {
    paymentClient.authorize(command);
} catch (PaymentException error) {
    span.setAttribute("error.type", "payment_authorization_failed");
    span.setStatus(StatusCode.ERROR, "Payment authorization failed");

    // Chỉ ghi message đã được chuẩn hóa, không đưa raw payload/token vào trace.
    span.addEvent("payment.authorization.failed");
    throw error;
}
```

Nếu dùng `span.recordException(error)`, hãy xác nhận exception message và stack trace không chứa secrets hoặc PII. Không phải exception nào cũng an toàn để ghi nguyên văn. Có thể ghi `error.type`, error category và mã lỗi nội bộ đã được kiểm soát thay cho raw message.

## 5. Làm sạch logs trước khi ghi file hoặc export

Logs thường là nơi rò rỉ dữ liệu nhiều nhất vì message có thể chứa object, request body hoặc exception. Ưu tiên structured logging với trường đã allowlist:

```java
log.info(
    "Order processed: channel={}, result={}, status={}",
    channel,
    result,
    status
);
```

Tránh:

```java
log.info("Incoming request: {}", request);
log.debug("Authorization header: {}", authorizationHeader);
log.error("Payment failed for payload {}", paymentRequest, exception);
```

Không log toàn bộ request/response object chỉ để tiện debug. Nếu cần điều tra, ghi các trường đã chọn như operation, route, status, error category và correlation ID nội bộ được phép sử dụng.

### 5.1. Che dữ liệu trong logging framework

Có thể triển khai masking bằng logging filter, encoder hoặc wrapper trước khi event được ghi ra file/appender. Quy tắc nên nhận diện các key nhạy cảm như:

- `password`, `passwd`, `secret`
- `access_token`, `refresh_token`, `api_key`
- `authorization`, `cookie`, `set-cookie`
- `card_number`, `cvv`, `bank_account`
- `email`, `phone`, `national_id` nếu chính sách yêu cầu loại bỏ

Masking cần hiểu cấu trúc log. Regex tổng quát có thể bỏ sót JSON escape, nested objects hoặc định dạng không đồng nhất. Test với các biến thể payload thật đã được giả lập; không dùng dữ liệu người dùng thật làm fixture kiểm thử.

Nếu Collector đọc file bằng `filelog`, việc che ở logging framework giúp dữ liệu thô không bao giờ được ghi vào source log file. Đây là lớp quan trọng vì Collector không thể xóa nội dung đã tồn tại trong file nguồn hoặc backup của file.

## 6. HTTP headers, URL và query parameters

HTTP headers có thể chứa thông tin xác thực hoặc định danh. Chỉ capture header thực sự cần cho chẩn đoán, ví dụ một request class header đã được chuẩn hóa hoặc một header version không nhạy cảm.

Không capture:

- `Authorization`, `Proxy-Authorization`
- `Cookie`, `Set-Cookie`
- API key hoặc custom authentication headers
- Header chứa email, phone, user token hoặc session ID

URL nên được chuẩn hóa thành route template. Ví dụ:

| Giá trị nguồn | Giá trị telemetry phù hợp |
|---|---|
| `/orders/928374?access_token=abc` | `/orders/{orderId}` |
| `/users/linh@example.com/profile` | `/users/{userId}/profile` |
| `/search?q=private+medical+term` | `/search` |

Các semantic attributes như `url.full`, `url.query`, `url.path` và `http.route` có thể cùng xuất hiện tùy instrumentation. Kiểm tra những key được Java agent/library phát ra và xóa hoặc chuẩn hóa trường chứa raw query/path nếu không cần.

## 7. Baggage và context propagation

Baggage có thể được truyền qua nhiều dịch vụ bằng request headers. Điều đó làm baggage hữu ích cho context propagation nhưng cũng khiến dữ liệu nhạy cảm lan rộng qua nhiều trust boundaries.

Không đưa password, access token, email, số điện thoại hoặc payload nghiệp vụ vào baggage. Chỉ truyền các giá trị phân loại có phạm vi nhỏ và được phép, ví dụ tenant tier hoặc rollout cohort nếu chính sách cho phép.

Trước khi propagate baggage:

1. Xác định dịch vụ nào được phép nhận từng key.
2. Chỉ allowlist các key cần thiết.
3. Giới hạn kích thước và số lượng entries.
4. Không tin baggage từ client bên ngoài nếu chưa xác thực/chuẩn hóa.
5. Tránh export baggage nguyên vẹn thành span attributes nếu chứa dữ liệu không phù hợp.

Việc xóa baggage ở Collector không ngăn header đó đã đi qua các dịch vụ trước Collector. Bảo vệ phải được áp dụng tại ingress và nơi tạo baggage.

## 8. Metrics: tránh dữ liệu nhạy cảm và cardinality cao

Metric attributes trở thành dimensions của datapoints/time series. Không sử dụng dữ liệu định danh cá nhân hoặc giá trị thay đổi theo từng request làm metric attributes.

Không nên dùng:

- `user.id`, `user.email`, `session.id`
- `order.id`, `request.id`, `trace.id`
- Raw URL/query string
- IP người dùng nếu không có nhu cầu và chính sách rõ ràng
- Error message tự do hoặc SQL statement

Ưu tiên dimensions ổn định:

- HTTP method
- Route template
- Status code class
- Operation type
- Service name/version/environment
- Error category có tập giá trị giới hạn

Nếu cần liên kết metric với trace, dùng exemplar được hỗ trợ bởi SDK/backend thay vì đưa trace ID thành metric label. Exemplar vẫn cần được kiểm soát quyền truy cập vì trace ID có thể dẫn đến trace chứa dữ liệu nhạy cảm.

## 9. Lọc và che tại Collector

Collector cung cấp các processor để xử lý dữ liệu trước khi export. Lựa chọn phụ thuộc dữ liệu nằm trong span attributes, Resource, log attributes/body hay metric datapoint attributes.

| Processor | Mục đích | Khi dùng |
|---|---|---|
| `attributes` | Insert, update, delete, hash hoặc đổi giá trị attribute theo key | Xóa header hoặc attribute đã biết |
| `resource` | Xử lý Resource attributes | Xóa hoặc chuẩn hóa metadata nguồn |
| `transform` | Biến đổi dữ liệu bằng OTTL | Mask chuỗi, xóa key trong map, chuẩn hóa URL/body |
| `filter` | Loại toàn bộ span, log record hoặc datapoint theo điều kiện | Drop record khi không thể giữ an toàn hoặc theo policy |
| `redaction` | Áp dụng chính sách allowlist/blocked values nếu distribution có component này | Lọc/che nhiều trường theo policy tập trung |

Tên component, schema và chức năng cụ thể phụ thuộc Collector distribution/version. Đặc biệt `redaction` có thể chỉ có trong một số bản Contrib/custom; xác nhận component availability trước khi triển khai.

### 9.1. Xóa attributes đã biết bằng attributes processor

Ví dụ xóa một số keys thường chứa dữ liệu nhạy cảm:

```yaml
processors:
  attributes/sanitize:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: user.email
        action: delete
      - key: user.phone
        action: delete
      - key: db.statement
        action: delete
```

Processor này chỉ xóa đúng keys đã khai báo ở phạm vi attributes mà processor áp dụng. Nó không tự tìm mọi biến thể tên key, không tự làm sạch nested JSON body và không xóa dữ liệu đã được ghi ở source file hoặc một hệ thống khác.

Nếu cùng một trường có thể xuất hiện dưới nhiều tên như `authorization`, `http.request.header.authorization`, `http.request.headers.authorization` hoặc custom key, cần kiểm tra payload thực tế và thêm rule tương ứng. Không giả định một key semantic convention bao phủ mọi instrumentation.

### 9.2. Che giá trị bằng transform processor

`transform` processor dùng OTTL để sửa giá trị trong từng signal. Ví dụ minh họa:

```yaml
processors:
  transform/sanitize:
    error_mode: propagate
    trace_statements:
      - context: span
        statements:
          - replace_pattern(attributes["url.full"], "([?&](token|api_key)=)[^&]+", "$1[REDACTED]")
          - delete_key(attributes, "http.request.header.authorization")
          - delete_key(attributes, "http.request.header.cookie")
    log_statements:
      - context: log
        statements:
          - replace_pattern(body, "(?i)(password|token)=([^&\\s]+)", "$1=[REDACTED]")
          - delete_key(attributes, "authorization")
          - delete_key(attributes, "cookie")
    metric_statements:
      - context: datapoint
        statements:
          - delete_key(attributes, "user.id")
          - delete_key(attributes, "user.email")
```

Trong ví dụ:

- Trace statements xóa header attributes và che token/API key trong `url.full`.
- Log statements che một số pattern trong body và xóa các log attributes nhạy cảm.
- Metric statements xóa user identifiers khỏi datapoint attributes.
- `error_mode: propagate` yêu cầu lỗi thực thi transform được truyền ra pipeline theo semantics của processor/version, thay vì âm thầm tiếp tục với dữ liệu chưa được xử lý.

Đây là ví dụ cần validate với OTTL schema và Collector version cụ thể. `replace_pattern` chỉ xử lý chuỗi theo pattern đã nêu; nó không phải bộ nhận diện mọi secrets. Nếu body là structured map thay vì string, dùng statement/context phù hợp để xóa key bên trong map thay vì áp dụng regex chuỗi.

### 9.3. Chọn fail-closed hay fail-open

Với redaction bảo mật, `error_mode: ignore` có thể khiến pipeline tiếp tục khi statement che dữ liệu gặp lỗi. Nếu dữ liệu gốc còn nguyên, nó có thể được export. Vì vậy:

- Dùng fail-closed/propagate hoặc drop có kiểm soát khi không thể bảo đảm trường nhạy cảm đã được làm sạch.
- Chỉ dùng fail-open khi dữ liệu đầu vào đã được bảo vệ ở nguồn và Collector transform là lớp bổ sung, đồng thời có alert cho lỗi transform.
- Kiểm thử trường hợp thiếu key, sai kiểu dữ liệu, chuỗi null và payload malformed.
- Theo dõi transform errors/refused records để biết khi policy không thực thi.

Fail-closed có thể làm mất telemetry trong một số trường hợp vì record/request bị từ chối. Đây là trade-off cần được quyết định rõ: bảo vệ dữ liệu nhạy cảm hay tiếp tục gửi telemetry chưa được làm sạch. Với credentials/secrets, không nên export giá trị gốc chỉ để giữ đầy đủ telemetry.

## 10. Filter dùng để drop record, không phải để mask field

`filter` processor loại toàn bộ span, log record hoặc metric datapoint khi điều kiện khớp. Nó không thay một phần chuỗi bằng `[REDACTED]`.

Ví dụ khung filter loại log records từ một nguồn đã xác định là chứa payload không được phép:

```yaml
processors:
  filter/drop-sensitive-source:
    error_mode: propagate
    logs:
      log_record:
        - 'attributes["log.source"] == "untrusted-payload-dump"'
```

Điều kiện OTTL và context cần được xác nhận theo filter processor version. Dùng filter khi policy yêu cầu bỏ toàn bộ record. Nếu chỉ cần che một field, dùng source sanitization hoặc transform/redaction processor.

Không drop mọi log ERROR hoặc span lỗi chỉ để loại một trường nhạy cảm. Hãy xóa/che đúng trường và giữ lại phần thông tin vận hành an toàn nếu có thể.

## 11. Kết hợp processor trong pipeline traces, metrics và logs

Mỗi signal có pipeline riêng. Cần áp dụng policy vào tất cả pipelines nhận dữ liệu có thể chứa trường nhạy cảm.

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  attributes/sanitize:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: user.email
        action: delete

  transform/sanitize:
    error_mode: propagate
    trace_statements:
      - context: span
        statements:
          - replace_pattern(attributes["url.full"], "([?&](token|api_key)=)[^&]+", "$1[REDACTED]")
    log_statements:
      - context: log
        statements:
          - replace_pattern(body, "(?i)(password|token)=([^&\\s]+)", "$1=[REDACTED]")
    metric_statements:
      - context: datapoint
        statements:
          - delete_key(attributes, "user.id")

  batch:
    timeout: 5s

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [attributes/sanitize, transform/sanitize, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [attributes/sanitize, transform/sanitize, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [attributes/sanitize, transform/sanitize, batch]
      exporters: [otlp/backend]
```

Đây là cấu hình minh họa cho ba signal. Trong production, xác nhận processor type có hỗ trợ signal tương ứng; một số processor/action có thể không áp dụng cho mọi signal. Cần validate cấu hình bằng đúng Collector distribution/version và kiểm tra payload sau từng bước. Không thêm `debug` exporter với dữ liệu có thể nhạy cảm trong production.

## 12. Thứ tự xử lý và vùng dữ liệu còn tồn tại

Redaction nên xảy ra trước exporter queue và trước khi dữ liệu đi vào backend. Tuy nhiên, nếu dữ liệu đã tồn tại ở nguồn khác, Collector không xóa được bản sao đó.

Ví dụ với logs:

1. Ứng dụng tạo log event.
2. Logging framework ghi file.
3. `filelog` receiver đọc file.
4. Collector transform che token.
5. Exporter gửi log đã che.

Trong luồng này, backend nhận log đã che nhưng file nguồn vẫn có token thô. Cần che tại logging framework hoặc kiểm soát source file permissions, retention và deletion.

Với OTLP push, source-side minimization giúp dữ liệu nhạy cảm không đi qua mạng đến Collector. Collector redaction vẫn là lớp kiểm tra bổ sung cho dữ liệu do nhiều ứng dụng gửi đến.

## 13. Hashing và pseudonymization

Attributes processor có thể hỗ trợ `hash` cho một số kiểu attribute. Hashing có thể giúp giữ khả năng nhóm theo giá trị mà không lưu nguyên văn, nhưng không tự động biến dữ liệu thành vô danh.

Rủi ro:

- Giá trị có entropy thấp như email, số điện thoại hoặc mã ngắn có thể bị dò bằng dictionary.
- Hash ổn định cho phép liên kết cùng một người/giá trị qua nhiều sự kiện.
- Hash không có salt/secret phù hợp có thể bị so khớp với nguồn bên ngoài.
- Một số chính sách pháp lý vẫn xem dữ liệu pseudonymized là dữ liệu cá nhân.

Nếu cần pseudonymization, dùng thiết kế được phê duyệt như HMAC với key được quản lý an toàn tại nguồn hoặc một dịch vụ tokenization. Không dùng plain hash như biện pháp bảo vệ credentials. Password/token/secret nên bị loại bỏ, không nên hash rồi giữ lại trong telemetry.

## 14. Bảo vệ Resource attributes và baggage

Không chỉ span/log attributes mới nhạy cảm. Resource attributes có thể chứa `service.instance.id`, host labels, Kubernetes annotations hoặc metadata do ứng dụng tự gắn. Baggage có thể lan truyền qua các service và được instrumentation chuyển thành attributes tùy cấu hình.

Kiểm tra riêng:

- Resource attributes: chỉ giữ service/host/deployment metadata cần thiết.
- Span attributes: xóa request headers, raw URL và dữ liệu nghiệp vụ.
- Log attributes/body: che fields trong structured payload và exception.
- Metric datapoint attributes: loại identifiers và dimensions không được phép.
- Baggage: allowlist key được propagate; không truyền secret hoặc PII.
- Span events: kiểm tra event attributes và exception events vì chúng cũng có thể chứa payload.

Collector `resource` processor có thể xử lý Resource attributes; `transform` có thể thao tác theo context Resource, span, log hoặc datapoint nếu OTTL/component version hỗ trợ. Cần kiểm tra đúng context và không chỉ rà soát span attributes.

## 15. Bảo vệ dữ liệu từ Java agent và auto-instrumentation

Java agent có thể tự tạo spans và attributes cho HTTP, database, messaging và framework. Vì vậy, review cần bao gồm:

1. Instrumentation nào được bật.
2. Header capture settings có đang bật không.
3. URL/query capture có đưa dữ liệu định danh vào span không.
4. Database statement có chứa literal values không.
5. Exception recording có lưu raw message/stack trace không.
6. Baggage propagation có mang dữ liệu từ client không.
7. Log correlation có thêm context an toàn hay copy cả request metadata.

Ưu tiên tắt capture không cần thiết ở agent và bật allowlist. Tên property thay đổi theo instrumentation/version; không copy property từ phiên bản khác mà chưa kiểm tra. Collector redaction nên là lớp thứ hai, không phải lý do để bật thu thập mọi headers hoặc SQL statement.

## 16. Kiểm soát dữ liệu tại Collector cho nhiều nguồn

Collector gateway có thể nhận telemetry từ nhiều service. Một policy chung cần tránh xóa nhầm metadata hữu ích hoặc gắn cùng một giá trị vào mọi nguồn.

Thực hành tốt:

- Tạo processor riêng theo loại dữ liệu hoặc trust boundary.
- Dùng component IDs rõ ràng như `attributes/remove-secrets` và `transform/mask-url`.
- Áp dụng cùng policy cho traces, metrics và logs nếu các signals có cùng nguy cơ.
- Dùng pipeline riêng cho nguồn có schema khác nhau.
- Không giả định mọi service dùng cùng key naming.
- Theo dõi processor errors và dropped/refused telemetry.
- Version hóa config và test trước khi rollout.

Nếu một nguồn có schema không ổn định, hãy ưu tiên sửa tại nguồn hoặc tách pipeline thay vì một regex chung dễ che sai dữ liệu của các service khác.

## 17. Kiểm thử policy redaction

Kiểm thử cần chứng minh dữ liệu nhạy cảm không còn trong payload sau khi đi qua pipeline, không chỉ chứng minh processor đã khởi động.

Tạo dữ liệu synthetic có marker dễ tìm, ví dụ:

```json
{
  "message": "login attempt",
  "email": "redaction-test@example.invalid",
  "password": "SYNTHETIC_SECRET_7f31",
  "authorization": "Bearer SYNTHETIC_TOKEN_9a22",
  "route": "/users/{userId}"
}
```

Sau khi gửi qua ứng dụng và Collector, kiểm tra:

1. Span attributes không chứa authorization, cookie hoặc raw URL token.
2. Log body/attributes không chứa marker `SYNTHETIC_SECRET_7f31` hoặc `SYNTHETIC_TOKEN_9a22`.
3. Metric datapoints không có email/user ID/request ID làm dimensions.
4. Resource attributes không chứa annotations/labels nhạy cảm.
5. Baggage không mang các giá trị đã cấm sang service kế tiếp.
6. Collector logs không in nguyên payload nhạy cảm khi transform lỗi.
7. Backend, exporter debug output và queue inspection không còn marker.
8. File nguồn đã được che trước khi ghi nếu dùng filelog; nếu chưa, kiểm tra quyền và retention.

Chỉ dùng dữ liệu synthetic trong test. Không paste token hoặc PII thật vào test fixtures, logs hoặc issue reports.

## 18. Kiểm thử lỗi và fail-closed behavior

Ngoài trường hợp bình thường, cần kiểm thử:

- Field không tồn tại.
- Field có kiểu dữ liệu khác dự kiến.
- URL thiếu query hoặc chứa nhiều encoding.
- JSON malformed hoặc body là text thường.
- Nested JSON chứa `password` ở nhiều cấp.
- Header xuất hiện dưới nhiều cách viết hoa/thường hoặc key mapping khác nhau.
- Transform statement sai cú pháp hoặc lỗi runtime.
- Collector restart trong khi exporter queue có backlog.
- Nguồn gửi một signal nhưng pipeline redaction của signal đó bị thiếu.

Nếu policy bảo mật yêu cầu không bao giờ export dữ liệu chưa được che, hãy xác nhận khi transform lỗi thì record bị từ chối/drop và có cảnh báo. Không dùng `error_mode: ignore` mà không hiểu rõ khả năng fail-open.

## 19. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Token vẫn xuất hiện trong trace | Header/URL capture ở Java agent hoặc key chưa được redaction | Kiểm tra source instrumentation và payload thực tế |
| Secret vẫn xuất hiện trong log backend | File đã chứa raw secret trước khi Collector đọc hoặc body parser không đúng | Che tại logging framework và kiểm tra log operator/context |
| Email bị xóa ở traces nhưng còn trong logs | Policy chỉ được gắn vào traces pipeline | Áp dụng policy cho logs pipeline |
| Transform không che URL | Regex không khớp encoding/key thực tế hoặc sai attribute key | Kiểm tra raw attribute trong môi trường test và mở rộng rule |
| Collector tiếp tục export khi transform lỗi | Error mode fail-open hoặc statement không xử lý trường hợp đó | Chọn fail-closed/drop policy và alert transform errors |
| Metric cardinality vẫn cao | User/request IDs còn trong datapoint attributes | Kiểm tra metric pipeline và loại dimensions không ổn định |
| Hash vẫn có thể nhận diện | Dùng plain hash với giá trị dễ đoán | Dùng pseudonymization được phê duyệt hoặc loại bỏ dữ liệu |
| Baggage lộ qua service khác | Propagation allowlist chưa được cấu hình | Giảm key được propagate tại ingress/source |
| Processor không hoạt động | Chưa được tham chiếu hoặc component không có trong distribution | Kiểm tra `service.pipelines` và Collector version |
| Dữ liệu nhạy cảm còn trong queue/file | Redaction diễn ra sau khi dữ liệu đã được lưu ở lớp trước | Che tại nguồn và quản lý queue/source retention |

## 20. Quy trình triển khai

1. Lập danh sách dữ liệu nhạy cảm và nơi chúng có thể xuất hiện.
2. Phân loại dữ liệu được phép thu thập, cần giảm định danh và bị cấm.
3. Tắt capture không cần thiết trong Java agent/instrumentation.
4. Dùng allowlist cho span attributes, HTTP headers, baggage và metric dimensions.
5. Che structured logs và exception trước khi ghi file/appender.
6. Cấu hình Collector `attributes`, `resource`, `transform` hoặc `redaction` processor phù hợp.
7. Chọn fail-closed cho trường bắt buộc phải bảo vệ; alert khi redaction lỗi.
8. Gắn processor vào mọi signal pipeline có thể chứa dữ liệu đó.
9. Kiểm tra filelog source, persistent queue, debug exporter và backend copies.
10. Validate cấu hình với đúng Collector distribution/version.
11. Chạy synthetic redaction tests và inspect payload sau từng ranh giới.
12. Theo dõi processor errors, refused/dropped data và cập nhật policy khi schema thay đổi.

## 21. Những điểm cần ghi nhớ

- Chỉ thu thập dữ liệu cần cho vận hành; allowlist tại nguồn là lớp bảo vệ quan trọng nhất.
- Không ghi credentials, tokens, cookies, password hoặc raw request/response payload vào telemetry.
- URL nên dùng route template; headers và baggage cần allowlist rõ ràng.
- Exception messages và stack traces có thể chứa dữ liệu nhạy cảm; chuẩn hóa trước khi ghi.
- Metric attributes không nên chứa PII hoặc identifiers có cardinality cao.
- Collector `attributes` xóa/chỉnh key đã biết; `transform` che/biến đổi; `filter` drop cả record.
- Redaction phải được áp dụng cho traces, metrics và logs theo từng pipeline cần bảo vệ.
- `error_mode: ignore` có thể tạo fail-open; chọn fail-closed/drop có kiểm soát cho dữ liệu bắt buộc phải che.
- Hashing không tự động ẩn danh; plain hash của email hoặc ID dễ đoán vẫn có thể bị dò.
- Collector không xóa dữ liệu đã tồn tại trong source log files, SDK queues hoặc hệ thống upstream.
- Kiểm thử bằng synthetic secrets và kiểm tra payload cuối cùng, không chỉ trạng thái component.
- Theo dõi redaction errors và dropped/refused telemetry để biết policy có đang thực thi đúng hay không.
