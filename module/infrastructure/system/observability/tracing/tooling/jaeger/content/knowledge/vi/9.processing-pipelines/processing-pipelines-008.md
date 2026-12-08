# Loại bỏ thông tin nhạy cảm trước khi xuất đến kho lưu trữ

Trace có thể chứa nhiều dữ liệu hơn nhóm vận hành cần để phân tích độ trễ và lỗi: access token, cookie, email, số điện thoại, thông tin thanh toán, câu lệnh SQL kèm giá trị, URL có query string hoặc nội dung exception. Khi collector ghi nguyên vẹn các span này vào Jaeger storage, dữ liệu nhạy cảm có thể xuất hiện trong UI, API, bản sao lưu và các hệ thống được cấp quyền đọc trace.

Jaeger v2 xử lý trace qua pipeline dựa trên OpenTelemetry Collector. Đây là vị trí phù hợp để chuẩn hóa hoặc loại bỏ một số thuộc tính trước khi exporter ghi dữ liệu vào storage. Tuy nhiên, kiểm soát tốt nhất vẫn bắt đầu từ instrumentation: không thu thập dữ liệu không cần cho observability. Processor ở collector là lớp bảo vệ bổ sung cho dữ liệu đã được tạo và gửi đến collector.

Bài học này tập trung vào việc nhận diện các vị trí có thể chứa dữ liệu nhạy cảm, dùng Attributes Processor của Jaeger v2 để xóa hoặc biến đổi span attributes, phân biệt Filter Processor với redaction, và triển khai Redaction/Transform Processor từ OpenTelemetry Collector Contrib khi cần chính sách nâng cao. Bạn cũng sẽ học cách kiểm tra dữ liệu sau xử lý, tổ chức pipeline fail-closed và tránh để dữ liệu nhạy cảm lọt qua một exporter hoặc pipeline phụ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận diện dữ liệu nhạy cảm trong span, resource, event, link, span name và status.
- Áp dụng data minimization ở instrumentation trước khi dữ liệu được gửi đi.
- Dùng Attributes Processor để xóa, thay thế hoặc hash các span attributes cụ thể.
- Dùng pattern để xử lý nhóm thuộc tính có tên biến đổi.
- Phân biệt redaction thuộc tính với việc drop toàn bộ span bằng Filter Processor.
- Hiểu allowlist, blocked key/value và giới hạn của Redaction Processor.
- Xác định component có trong Jaeger binary và khi nào cần OTel Collector Contrib hoặc custom distribution.
- Đặt processor đúng thứ tự trước mọi exporter.
- Kiểm thử bằng dữ liệu giả, kiểm tra log/metric và chứng minh dữ liệu nhạy cảm không đến storage.
- Xây dựng quy trình thay đổi, review và rollback chính sách làm sạch dữ liệu.

## 1. Vì sao phải làm sạch trace trước khi lưu?

Trace được tạo để giải thích request đã đi qua những dịch vụ nào, thời gian xử lý ở đâu và lỗi xảy ra tại bước nào. Phần lớn trường hợp, người điều tra chỉ cần service, operation, thời lượng, trạng thái, mã lỗi, loại truy vấn hoặc route chuẩn hóa. Họ thường không cần token, mật khẩu, email đầy đủ, nội dung request hay giá trị tham số SQL.

Một span có thể chứa nhiều loại thông tin:

| Vị trí trong telemetry | Ví dụ | Rủi ro |
|---|---|---|
| Span attributes | `user.email`, `http.request.header.authorization` | Lộ danh tính, credential hoặc session |
| Resource attributes | hostname, command line, cloud account ID | Lộ chi tiết hạ tầng hoặc môi trường |
| Span name | `GET /users/alice@example.com` | Dữ liệu nhạy cảm nằm ngay tên thao tác |
| Span events | exception message, stack trace, event payload | Lộ dữ liệu đầu vào hoặc nội dung lỗi |
| Span links | attributes gắn với link | Lộ metadata của tác vụ liên quan |
| Status description | thông báo lỗi có chứa email hoặc query | Lộ nội dung nhạy cảm trong phần mô tả lỗi |
| URL | query string chứa token hoặc thông tin người dùng | Lộ dữ liệu trong URL đầy đủ |
| Database statement | SQL có literal email, số thẻ hoặc mã định danh | Lộ dữ liệu nghiệp vụ và thông tin thanh toán |

Ví dụ, một trace của endpoint thanh toán có thể chứa:

```text
service.name = payment
http.request.method = POST
http.route = /payments
http.request.header.authorization = Bearer eyJ...
user.email = customer@example.test
db.statement = SELECT * FROM customers WHERE email='customer@example.test'
```

Để điều tra lỗi, nhóm vận hành có thể chỉ cần `service.name`, `http.request.method`, `http.route`, status code và duration. Token, email và literal trong SQL không cần xuất hiện trong trace.

Nếu dữ liệu nhạy cảm đã được ghi vào storage, xóa thuộc tính trong cấu hình mới không làm thay đổi những trace cũ. Dữ liệu đã tồn tại phải được xử lý theo chính sách retention, purge, backup và quyền truy cập của backend.

### Data minimization ở nguồn

Ưu tiên ngăn dữ liệu được tạo ra:

- Không instrument request/response body nếu không có mục đích observability rõ ràng.
- Không capture header xác thực, cookie, API key hoặc header tùy chỉnh chứa thông tin cá nhân.
- Dùng route template như `/users/{userId}` thay vì URL chứa giá trị thực.
- Ghi database operation hoặc query template thay cho câu lệnh đã bind literal.
- Dùng mã lỗi hoặc loại exception thay cho thông báo có chứa dữ liệu người dùng.
- Chỉ giữ resource attributes thực sự cần để xác định service và môi trường.
- Rà soát auto-instrumentation vì thư viện có thể tự thêm attributes ngoài mã nguồn ứng dụng.

Collector processor là lớp bảo vệ bổ sung cho dữ liệu đã đến collector. Nếu dữ liệu phải được loại bỏ trước khi rời một vùng mạng tin cậy, hãy đặt collector làm sạch ở trong vùng đó, trước điểm chuyển tiếp sang Jaeger hoặc backend bên ngoài.

## 2. Vị trí làm sạch trong pipeline Jaeger v2

Jaeger v2 sử dụng pipeline OpenTelemetry Collector. Một pipeline trace điển hình:

```mermaid
flowchart LR
    A["Ứng dụng / SDK"] -->|OTLP| B["OTLP receiver"]
    B --> C["Processor làm sạch"]
    C --> D["Batch processor"]
    D --> E["Jaeger storage exporter"]
    E --> F["Trace storage"]
    F --> G["Jaeger Query / UI"]
```

Processor được đặt sau receiver và trước exporter. Khi span đến, processor kiểm tra và chỉnh sửa dữ liệu trong bộ nhớ của collector. Exporter chỉ nhận phiên bản span sau khi các processor trước nó đã chạy.

Trong cấu hình Jaeger v2, phần `service.pipelines.traces.processors` quyết định processor nào được chạy và thứ tự của chúng. Chỉ khai báo processor ở phần `processors` không tự kích hoạt nó.

Ví dụ thứ tự:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [attributes/sanitize, batch]
      exporters: [jaeger_storage_exporter]
```

Ở đây `attributes/sanitize` chạy trước `batch`. Batch gom các span đã được làm sạch rồi chuyển đến storage exporter.

Nếu pipeline có nhiều exporter, nhiều nhánh hoặc nhiều pipeline riêng, cần bảo đảm mọi đường đi đến nơi lưu trữ đều đi qua chính sách làm sạch. Một pipeline an toàn không bảo vệ được nhánh phụ nếu nhánh đó gửi dữ liệu thô đến exporter khác.

### Phân biệt collector và Jaeger storage

Jaeger nhận và lưu trace; processor hoạt động trong collector pipeline trước khi ghi. Jaeger UI không phải nơi thực hiện redaction. Ẩn một thuộc tính khỏi giao diện không đồng nghĩa thuộc tính đã bị xóa khỏi storage hoặc API.

Hãy kiểm tra dữ liệu ở ranh giới exporter hoặc backend trong môi trường thử nghiệm. Không chỉ kiểm tra màn hình UI vì trường có thể vẫn tồn tại trong dữ liệu được lưu hoặc được truy vấn qua API.

## 3. Attributes Processor: cách làm sạch có sẵn trong Jaeger v2

Tài liệu kiến trúc Jaeger v2.23 liệt kê Attributes Processor trong các component OpenTelemetry đi kèm. Processor này có thể lọc, viết lại hoặc bổ sung span attributes. Các action thường dùng gồm:

| Action | Tác dụng | Ví dụ |
|---|---|---|
| `delete` | Xóa thuộc tính | Xóa `user.email` |
| `update` | Thay giá trị khi key đã tồn tại | Đổi `url.full` thành `[REDACTED]` |
| `upsert` | Thêm mới hoặc cập nhật | Đặt cờ `data.redacted=true` |
| `hash` | Hash giá trị hiện có | Hash `user.email` khi cần đối chiếu |
| `extract` | Trích giá trị theo biểu thức regex sang key khác | Lấy route chuẩn hóa từ URL |
| `convert` | Chuyển kiểu dữ liệu | Chuyển status code thành số nguyên |

Action được thực hiện theo thứ tự khai báo. Với dữ liệu nhạy cảm, ưu tiên xóa hoặc thay thế. Hash chỉ nên dùng khi có nhu cầu phân tích cụ thể và đã hiểu rủi ro của dữ liệu đầu vào.

### Ví dụ xóa và thay thế thuộc tính

Thêm processor vào cấu hình Jaeger v2:

```yaml
processors:
  attributes/sanitize:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: http.request.header.set-cookie
        action: delete
      - key: user.email
        action: delete
      - key: user.full_name
        action: delete
      - key: db.statement
        action: delete
      - key: url.full
        value: "[REDACTED]"
        action: update
      - key: data.redacted
        value: true
        action: upsert

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [attributes/sanitize, batch]
      exporters: [jaeger_storage_exporter]
```

Trong ví dụ:

- Header authorization, cookie và set-cookie bị xóa.
- Email, họ tên và SQL statement bị xóa.
- URL đầy đủ được thay bằng một giá trị cố định.
- Cờ `data.redacted=true` giúp nhận biết span đã qua processor.

Cấu hình trên chỉ xử lý các key được liệt kê. Nếu instrumentation dùng key khác, chẳng hạn `http.request.header.x-api-key` hoặc `payment.card.number`, các key đó vẫn có thể tồn tại. Cần kiểm tra danh sách attributes thực tế và cập nhật chính sách.

### Xóa theo pattern

Attributes Processor hỗ trợ pattern cho action delete hoặc hash. Điều này hữu ích khi tên thuộc tính có biến thể:

```yaml
processors:
  attributes/sanitize:
    actions:
      - pattern: "(?i).*(password|passwd|secret|token|api[_-]?key|authorization).*"
        action: delete
      - key: user.email
        action: delete
```

Pattern ở ví dụ trên tìm các key có tên chứa password, secret, token, api key hoặc authorization mà không phân biệt chữ hoa/chữ thường. Hãy thử pattern với danh sách key thực tế; regex quá rộng có thể xóa cả thuộc tính hợp lệ, còn regex quá hẹp có thể bỏ sót cách đặt tên khác.

Đối với dữ liệu nhạy cảm, một allowlist key rõ ràng thường dễ review hơn một blacklist pattern phức tạp. Nếu chỉ dùng blacklist, cần kiểm thử nhiều biến thể tên trường và định kỳ rà soát instrumentation mới.

### Hash thay cho xóa

Nếu cần phân tích tương quan theo một định danh nhưng không cần biết giá trị gốc, có thể hash:

```yaml
processors:
  attributes/pseudonymize:
    actions:
      - key: user.email
        action: hash
      - key: user.id
        action: hash
```

Attributes Processor dùng SHA-2-256 cho action hash. Hash không tự động đồng nghĩa với ẩn danh an toàn. Email, số điện thoại hoặc ID có không gian giá trị nhỏ có thể bị dò ngược bằng từ điển hoặc brute force. Nếu không cần liên kết định danh, xóa hẳn thường an toàn hơn.

Nếu cần pseudonymization có khóa, hãy đánh giá HMAC bằng secret được quản lý an toàn trong processor hỗ trợ, chẳng hạn Redaction Processor của Collector Contrib. Không dùng hash để xử lý password, token hoặc credential mà hệ thống không có lý do hợp lệ để giữ một dấu vết ổn định.

## 4. Resource attributes và các phần khác của span

Attributes Processor tập trung vào attributes của span. Dữ liệu nhạy cảm có thể nằm ngoài map này.

| Vị trí | Ví dụ | Cách xử lý |
|---|---|---|
| Span attributes | `user.email`, `db.statement` | Attributes Processor |
| Resource attributes | `host.name`, `process.command_line`, cloud account | Tránh thu thập tại nguồn; dùng resource processor hoặc transform nếu distribution hỗ trợ |
| Span name | URL động, email hoặc ID người dùng | Chuẩn hóa tên span trong instrumentation hoặc dùng transform |
| Span event attributes | `exception.message`, `exception.stacktrace` | Làm sạch event ở nguồn hoặc dùng transform processor có hỗ trợ span-event context |
| Span links | Attributes trên link | Kiểm tra instrumentation; dùng processor có hỗ trợ link context nếu cần |
| Status description | Exception message có dữ liệu người dùng | Chuẩn hóa message tại nguồn hoặc dùng transform khi component hỗ trợ |
| Baggage | Tenant ID, email, session metadata | Không đưa dữ liệu nhạy cảm vào baggage; kiểm soát propagator và chuyển đổi sang span attributes |

Ví dụ, xóa `user.email` khỏi span attributes không tự động xóa cùng giá trị nếu nó còn nằm trong span name hoặc exception event. Vì vậy, phải xác định phạm vi làm sạch theo mô hình dữ liệu, không chỉ theo một danh sách key.

### Resource processor

Nếu Jaeger binary hoặc Collector distribution có Resource Processor, có thể dùng nó để xử lý resource attributes:

```yaml
processors:
  resource/sanitize:
    attributes:
      - key: process.command_line
        action: delete
      - key: host.name
        action: delete
      - key: cloud.account.id
        action: delete
```

Sau đó thêm `resource/sanitize` vào traces pipeline trước exporter. Component này có thể không có trong mọi distribution hoặc phiên bản. Kiểm tra bằng `jaeger components` và chạy `jaeger validate` trước khi triển khai. Nếu không có, đặt một OpenTelemetry Collector có component phù hợp trước Jaeger hoặc loại dữ liệu tại nguồn.

### Span name và exception

Tên span nên mô tả loại operation, không chứa dữ liệu riêng của một request. Ví dụ:

| Không nên | Nên dùng |
|---|---|
| `GET /users/alice@example.com` | `GET /users/{userId}` |
| `SELECT * FROM users WHERE email='...'` | `SELECT users by email` |
| `payment failed for card 4111...` | `Authorize payment` |

Exception message và stack trace có thể chứa URL, query, tên file, giá trị đầu vào hoặc dữ liệu người dùng. Nếu không cần nội dung đầy đủ, hãy ghi exception type, error code và một message đã chuẩn hóa. Đây là cách giảm dữ liệu nhạy cảm trước khi processor phải xử lý.

## 5. Redaction Processor: allowlist và che giá trị

Redaction Processor trong OpenTelemetry Collector Contrib hỗ trợ một chính sách tổng quát hơn Attributes Processor:

- Giữ các key nằm trong allowlist và xóa các key không được cho phép.
- Che giá trị của key khớp blocked key pattern.
- Che các đoạn giá trị khớp blocked value pattern.
- Cho phép ngoại lệ qua allowed values.
- Tùy chọn hash bằng hàm hash hoặc HMAC.
- Có thể đặt summary ở chế độ silent để tránh ghi tên thuộc tính bị che vào span.

Redaction Processor hiện có trạng thái Beta cho traces, trong khi hỗ trợ logs và metrics ở mức Alpha theo tài liệu component. Tài liệu distribution liệt kê nó trong Collector Contrib và Kubernetes distributions. Danh sách component Jaeger v2.23 nêu Attributes Processor và Filter Processor nhưng không liệt kê Redaction Processor. Vì vậy, không được giả định image Jaeger tiêu chuẩn có sẵn component `redaction`.

Nếu cần Redaction Processor, hãy đặt OpenTelemetry Collector Contrib ở phía trước Jaeger hoặc build custom Jaeger/Collector distribution có component này. Kiểm tra component thực tế trước khi áp dụng cấu hình.

### Ví dụ allowlist

Cấu hình sau giữ lại một số span attributes đã biết là cần thiết:

```yaml
processors:
  redaction/sanitize:
    allowed_keys:
      - http.request.method
      - http.route
      - http.response.status_code
      - db.system.name
      - db.operation.name
      - error.type
    redact_all_types: true
    blocked_key_patterns:
      - "(?i).*(authorization|cookie|password|passwd|secret|token|api[_-]?key).*"
    blocked_values:
      - "(?i)Bearer\s+[A-Za-z0-9._~+/-]+=*"
    masking_string: "[REDACTED]"
    summary: silent
```

Với cấu hình allowlist, các span attributes không nằm trong `allowed_keys` bị xóa. Đây là cách tiếp cận fail-closed: key mới do instrumentation thêm vào không tự động được gửi đến backend cho đến khi được review và đưa vào allowlist.

`redact_all_types: true` yêu cầu processor kiểm tra cả giá trị không phải chuỗi bằng biểu diễn chuỗi của chúng. Điều này hữu ích khi header hoặc thuộc tính có kiểu mảng/số; hãy kiểm tra kiểu dữ liệu thực tế và tác động hiệu năng trước khi bật.

Cần đánh giá tác động trước khi bật allowlist rộng trong production. Một key hợp lệ nhưng chưa được liệt kê có thể bị xóa và làm giảm khả năng điều tra. Hãy bắt đầu bằng dữ liệu thử nghiệm, rà soát những key thực sự cần, rồi triển khai theo từng môi trường.

### Cho phép mọi key nhưng che trường nhạy cảm

Nếu cần giữ phần lớn attributes và chỉ che key/value nhạy cảm:

```yaml
processors:
  redaction/sanitize:
    allow_all_keys: true
    redact_all_types: true
    blocked_key_patterns:
      - "(?i).*(authorization|cookie|password|passwd|secret|token|api[_-]?key).*"
    blocked_values:
      - "(?i)Bearer\s+[A-Za-z0-9._~+/-]+=*"
      - "[0-9]{13,19}"
    masking_string: "[REDACTED]"
    summary: silent
```

Khi `allow_all_keys: true`, danh sách `allowed_keys` không còn được áp dụng; các blocked value vẫn được xử lý. Pattern số dài trong ví dụ chỉ minh họa cách tìm giá trị có hình dạng giống số thẻ. Regex này có thể khớp nhầm ID hoặc số nghiệp vụ hợp lệ, nên phải thử với dữ liệu đại diện và tinh chỉnh theo schema thực tế.

### Allowed values có thể ghi đè blocked values

Nếu cấu hình đồng thời `allowed_values` và `blocked_values`, giá trị khớp allowlist có thể được giữ lại ngay cả khi cũng khớp pattern bị chặn. Điều này có thể tạo ngoại lệ ngoài dự kiến.

Ví dụ, một pattern cho phép email nội bộ có thể khiến email vẫn đi qua dù một pattern rộng đang chặn địa chỉ email. Hãy review kỹ thứ tự và mức ưu tiên của allow/deny rule. Không dùng allowed value rộng để tiện thử nghiệm trong production.

### HMAC cho pseudonymization

Với dữ liệu có entropy thấp như địa chỉ IP hoặc mã người dùng tuần tự, hash không khóa dễ bị dò ngược. Redaction Processor hỗ trợ HMAC SHA-256 hoặc HMAC SHA-512; khóa phải được lấy từ nguồn bí mật và đủ độ dài theo yêu cầu của processor.

Ví dụ:

```yaml
processors:
  redaction/pseudonymize:
    allow_all_keys: true
    blocked_values:
      - "(?:[0-9]{1,3}\.){3}[0-9]{1,3}"
    hash_function: hmac-sha256
    hmac_key: "${env:REDACTION_SECRET_KEY}"
    summary: silent
```

Biến `REDACTION_SECRET_KEY` phải được cung cấp an toàn cho tiến trình collector. Không ghi khóa vào YAML được commit, container image, command line hoặc log. Các collector cần cùng kết quả pseudonymization phải dùng khóa được quản lý thống nhất; thay khóa sẽ làm thay đổi hash và phá vỡ khả năng đối chiếu lịch sử.

## 6. Redaction Processor trong Collector đứng trước Jaeger

Vì Redaction Processor không được liệt kê trong danh sách component Jaeger v2.23, ví dụ sau dành cho một OpenTelemetry Collector Contrib đặt trước Jaeger. Collector này nhận OTLP từ ứng dụng, làm sạch rồi xuất OTLP đến Jaeger.

```mermaid
flowchart LR
    A["Ứng dụng"] -->|OTLP| B["OTel Collector Contrib"]
    B --> C["Redaction Processor"]
    C --> D["Batch"]
    D -->|OTLP| E["Jaeger v2 Collector"]
    E --> F["Jaeger storage"]
    F --> G["Jaeger Query / UI"]
```

Ví dụ cấu hình minh họa:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  redaction/sanitize:
    allowed_keys:
      - http.request.method
      - http.route
      - http.response.status_code
      - db.system.name
      - error.type
    redact_all_types: true
    blocked_key_patterns:
      - "(?i).*(authorization|cookie|password|secret|token|api[_-]?key).*"
    blocked_values:
      - "(?i)Bearer\s+[A-Za-z0-9._~+/-]+=*"
    masking_string: "[REDACTED]"
    summary: silent

  batch:
    timeout: 1s
    send_batch_size: 512

exporters:
  otlp/jaeger:
    endpoint: jaeger-collector:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [redaction/sanitize, batch]
      exporters: [otlp/jaeger]
```

Trong ví dụ, `jaeger-collector:4317` là DNS của Jaeger Service có receiver OTLP/gRPC. `tls.insecure: true` chỉ phù hợp cho thử nghiệm trong mạng tin cậy không dùng TLS; production cần cấu hình TLS và xác minh chứng thư phù hợp.

Cấu hình trên chỉ làm sạch span attributes theo chính sách Redaction Processor. Nếu dữ liệu nhạy cảm nằm trong span name, resource, event hoặc status description, cần thêm bước làm sạch tương ứng hoặc ngăn tạo dữ liệu đó ở ứng dụng.

Nếu dùng custom Jaeger distribution, có thể đưa Redaction Processor vào chính Jaeger pipeline sau khi build và xác nhận component. Không sao chép cấu hình `redaction` vào Jaeger binary tiêu chuẩn rồi mặc định rằng nó sẽ hoạt động.

## 7. Transform Processor và OTTL cho trường hợp phức tạp

Transform Processor dùng OpenTelemetry Transformation Language (OTTL) để xử lý điều kiện và biến đổi dữ liệu linh hoạt hơn. Ví dụ, cần tạo pseudonymous key từ một thuộc tính, rồi xóa giá trị gốc; hoặc xóa trường nằm trong span event.

Component `transform` thường đến từ OpenTelemetry Collector Contrib. Hãy xác nhận nó có trong distribution đang chạy trước khi dùng. Không giả định mọi Jaeger v2 image đều chứa cùng một tập processor.

Ví dụ minh họa trong Collector distribution có Transform Processor:

```yaml
processors:
  transform/sanitize:
    error_mode: propagate
    trace_statements:
      - context: span
        statements:
          - set(attributes["user.id.pseudonymous"], SHA256(attributes["user.id"])) where attributes["user.id"] != nil
          - delete_key(attributes, "user.id")
          - delete_key(attributes, "user.email")
          - delete_key(attributes, "http.request.header.authorization")
      - context: spanevent
        statements:
          - delete_key(attributes, "exception.message")
          - delete_key(attributes, "exception.stacktrace")
```

Ở đây, statement đầu tạo giá trị hash trước khi xóa ID gốc. Với dữ liệu có không gian giá trị nhỏ, SHA-256 không khóa vẫn có thể bị dò ngược; nếu cần pseudonymization có khóa, dùng cơ chế HMAC được quản lý an toàn.

`error_mode: propagate` giúp lỗi thực thi được truyền lên pipeline thay vì âm thầm bỏ qua. Với chính sách bảo vệ dữ liệu bắt buộc, không nên chọn chế độ có thể bỏ qua lỗi biến đổi rồi tiếp tục export span thô. Hãy xác nhận hành vi lỗi của processor và kiểm thử để bảo đảm batch không được gửi khi bước làm sạch quan trọng thất bại.

### Thay thế một phần URL

Nếu chỉ cần giữ đường dẫn mà bỏ query string, tốt nhất tạo route template tại nguồn. Khi cần xử lý ở collector, Transform Processor có thể thay đổi giá trị theo regex:

```yaml
processors:
  transform/url:
    error_mode: propagate
    trace_statements:
      - context: span
        statements:
          - replace_pattern(attributes["url.full"], "\\?.*$", "?[REDACTED]") where attributes["url.full"] != nil
```

Regex trên giữ phần trước dấu hỏi và thay query string. Cần kiểm thử với URL có encoding, nhiều dấu hỏi, fragment và các dạng URL khác nhau. Không dựa vào regex này như biện pháp duy nhất nếu URL có thể chứa credential ở user-info hoặc dữ liệu nhạy cảm trong path.

## 8. Filter Processor: khi cần bỏ cả span

Filter Processor loại bỏ toàn bộ span hoặc span event thỏa điều kiện. Nó hữu ích khi một loại span không được phép lưu, nhưng không phải công cụ thay thế giá trị thuộc tính.

Ví dụ loại bỏ span có phân loại dữ liệu bị cấm:

```yaml
processors:
  filter/restricted:
    error_mode: propagate
    traces:
      span:
        - 'attributes["data.classification"] == "restricted"'
```

Nếu span bị drop, trace có thể mất một mắt xích và timeline không còn đầy đủ. Jaeger architecture cũng cảnh báo Filter Processor có thể làm trace bị broken. Chỉ dùng khi chính sách yêu cầu bỏ toàn bộ span và nhóm vận hành chấp nhận ảnh hưởng đến khả năng phân tích.

Nếu chỉ cần xóa `user.email` hoặc che token, hãy dùng processor làm sạch thuộc tính. Không drop cả trace khi một thuộc tính có thể được loại bỏ an toàn.

## 9. Chọn processor theo tình huống

| Nhu cầu | Processor phù hợp | Lưu ý |
|---|---|---|
| Xóa key cố định như email hoặc cookie | Attributes Processor | Có trong danh sách component Jaeger v2.23 |
| Thay một giá trị bằng chuỗi cố định | Attributes Processor | Dùng update cho key đã tồn tại |
| Hash một thuộc tính để đối chiếu | Attributes Processor | SHA-2-256 không có khóa; không phải ẩn danh tuyệt đối |
| Xóa key theo pattern | Attributes Processor | Test regex để tránh bỏ sót hoặc xóa nhầm |
| Allowlist key và mask giá trị theo regex | Redaction Processor | Collector Contrib/K8s; xác minh distribution và stability |
| Xử lý trường trong event hoặc biểu thức phức tạp | Transform Processor | Cần distribution có transform và OTTL |
| Xóa resource attributes | Resource Processor hoặc Transform | Xác minh component có sẵn; ưu tiên không thu thập từ nguồn |
| Drop span hoàn toàn | Filter Processor | Có thể làm trace không đầy đủ |
| Không thu thập dữ liệu ngay từ đầu | Instrumentation/SDK | Lớp kiểm soát ưu tiên nhất |

Không cần bật mọi processor cho mọi pipeline. Chọn cách đơn giản nhất đáp ứng chính sách, sau đó kiểm tra dữ liệu sau xử lý và hiệu năng collector.

## 10. Thứ tự processor và các đường export

Thứ tự processor ảnh hưởng đến dữ liệu mà downstream nhận được. Processor làm sạch cần chạy trước exporter và trước mọi nhánh có thể ghi dữ liệu.

Một thứ tự thông dụng:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors:
        - memory_limiter
        - attributes/sanitize
        - batch
      exporters: [jaeger_storage_exporter]
```

Memory limiter có thể được đặt sớm để kiểm soát áp lực bộ nhớ. Processor làm sạch chạy trước batch và exporter. Nếu dùng nhiều processor biến đổi, đặt theo thứ tự phụ thuộc dữ liệu: ví dụ tạo giá trị pseudonymous trước khi xóa key gốc.

### Pipeline có nhiều exporter

Giả sử cùng một trace được gửi đến Jaeger và một exporter phụ để lưu archive. Cả hai đích phải nhận dữ liệu đã làm sạch. Nếu tạo hai pipeline riêng từ receiver, cần đưa processor bảo vệ vào từng pipeline.

```mermaid
flowchart TB
    A["OTLP receiver"] --> B["Sanitize"]
    B --> C["Batch"]
    C --> D["Jaeger exporter"]
    C --> E["Archive exporter"]
    D --> F["Jaeger storage"]
    E --> G["Archive storage"]
```

Nếu nhánh phụ được nối trước processor làm sạch hoặc có receiver riêng không qua chính sách, dữ liệu thô vẫn có thể bị lưu. Hãy lập sơ đồ mọi đường đi từ receiver đến exporter, kể cả Kafka, debug exporter, file exporter và pipeline phụ.

### Debug exporter và log

Debug exporter có thể in span ra log collector để hỗ trợ kiểm thử. Nếu bật trước khi làm sạch, log có thể trở thành nơi rò rỉ dữ liệu nhạy cảm. Chỉ dùng dữ liệu giả trong môi trường thử nghiệm và không bật verbosity chứa toàn bộ attributes trong production.

Log lỗi của processor cũng cần được xem xét. Tránh cấu hình summary hoặc diagnostic metadata liệt kê tên thuộc tính nhạy cảm nếu chính tên key có thể tiết lộ thông tin. Với Redaction Processor, `summary: silent` tắt các thuộc tính summary do processor tạo ra.

## 11. Kiểm thử chính sách làm sạch

Không triển khai chính sách bảo vệ dữ liệu chỉ dựa trên việc YAML hợp lệ. Cần gửi span chứa dữ liệu giả đã biết, rồi kiểm tra dữ liệu sau processor và tại storage.

### Dữ liệu thử nghiệm

Tạo span mẫu có các giá trị giả:

| Key | Giá trị đầu vào giả | Kết quả mong đợi |
|---|---|---|
| `http.request.header.authorization` | `Bearer TEST_TOKEN_123` | Bị xóa hoặc che |
| `http.request.header.cookie` | `session=TEST_SESSION` | Bị xóa |
| `user.email` | `demo@example.test` | Bị xóa hoặc pseudonymize |
| `db.statement` | `SELECT ... 'demo@example.test'` | Bị xóa hoặc chuẩn hóa |
| `url.full` | `https://example.test/pay?token=TEST_TOKEN_123` | Bị xóa query hoặc thay toàn bộ URL |
| `http.route` | `/payments/{paymentId}` | Được giữ nếu chính sách cho phép |

Không dùng token thật, thông tin cá nhân thật hoặc số thẻ thật làm fixture kiểm thử.

### Các bước kiểm thử

1. **Xác nhận cấu hình component.** Chạy `jaeger components` để kiểm tra processor có trong binary. Với component Contrib, kiểm tra distribution riêng.
2. **Validate cấu hình.** Chạy `jaeger validate --config config.yaml` nếu đang dùng cấu hình Jaeger; với Collector Contrib, dùng lệnh validate tương ứng của distribution.
3. **Gửi span giả.** Dùng ứng dụng kiểm thử hoặc OTLP generator với các key/value đã biết.
4. **Quan sát sau processor.** Trong môi trường cô lập, dùng debug exporter sau bước làm sạch để kiểm tra kết quả.
5. **Kiểm tra Jaeger UI và API.** Tìm trace và mở span details; xác nhận giá trị nhạy cảm không còn.
6. **Kiểm tra backend nếu có thể.** Truy vấn record đã ghi để bảo đảm dữ liệu không bị ẩn chỉ ở UI.
7. **Kiểm tra lỗi xử lý.** Gửi trường có kiểu dữ liệu hoặc giá trị không mong đợi; xác nhận pipeline không âm thầm export dữ liệu thô khi bước bảo vệ thất bại.
8. **Kiểm tra mọi exporter.** Xác nhận archive, Kafka, debug và pipeline phụ cũng chỉ nhận dữ liệu đã làm sạch.

### Tiêu chí pass/fail

Một chính sách làm sạch chỉ đạt khi:

- Tất cả fixture nhạy cảm bị xóa hoặc che đúng cách.
- Các thuộc tính quan sát cần thiết vẫn còn.
- Không có dữ liệu nhạy cảm trong span name, resource, event, link hoặc status mà processor chưa xử lý.
- Không có nhánh export nào bỏ qua processor.
- Lỗi của bước làm sạch không dẫn đến gửi span thô.
- Log và diagnostic summary không tái lộ dữ liệu hoặc tên trường nhạy cảm.
- Hiệu năng và tỷ lệ lỗi export vẫn nằm trong giới hạn vận hành.

## 12. Theo dõi hoạt động làm sạch

Processor có thể tạo metric hoặc diagnostic attributes để thống kê số trường đã xóa hoặc che. Những số liệu này giúp phát hiện instrumentation mới bắt đầu gửi thêm key nhạy cảm.

Nên theo dõi:

- Số span nhận và xuất trước/sau khi bật chính sách.
- Số thuộc tính bị xóa hoặc che nếu processor cung cấp thống kê.
- Số lỗi xử lý và batch bị từ chối.
- Tỷ lệ export failure và queue utilization.
- Thay đổi cardinality của attributes sau khi làm sạch.
- Các service/operation có trường bị xử lý thường xuyên.

Nếu dùng Redaction Processor, lựa chọn summary ảnh hưởng đến thông tin chẩn đoán được thêm vào span. `debug` có thể cung cấp tên key đã bị xử lý để tích hợp và kiểm thử; `info` chỉ ghi số lượng; `silent` không thêm summary. Trong môi trường có yêu cầu bảo mật nghiêm ngặt, tránh để summary chứa tên key nhạy cảm.

Không gửi log hoặc metric chẩn đoán có chứa giá trị gốc. Thống kê nên dùng số lượng, processor ID hoặc nhóm chính sách thay cho nội dung thuộc tính.

## 13. Triển khai trên Kubernetes

Khi Jaeger chạy trên Kubernetes, cấu hình pipeline thường được mount từ ConfigMap. Secret hoặc secret provider cung cấp khóa HMAC, certificate và thông tin xác thực. Cần bảo đảm tất cả replica collector chạy cùng chính sách làm sạch.

Các điểm cần kiểm tra:

- ConfigMap được cập nhật đồng bộ với rollout của collector.
- Mọi replica dùng cùng phiên bản config và image.
- Secret HMAC được mount hoặc inject an toàn, không ghi vào manifest công khai.
- NetworkPolicy định tuyến ứng dụng qua collector làm sạch trước khi đến Jaeger nếu đây là ranh giới bảo vệ bắt buộc.
- Không có Service OTLP trực tiếp khác cho phép ứng dụng bỏ qua collector làm sạch.
- Các exporter phụ, Kafka hoặc archive không nhận dữ liệu thô.
- Readiness chỉ báo sẵn sàng sau khi config và processor đã nạp thành công.
- Rollout có thể rollback nhưng không khôi phục dữ liệu nhạy cảm đã được lưu trước đó.

Nếu dùng OTel Collector Contrib làm lớp làm sạch phía trước Jaeger, ứng dụng phải gửi OTLP đến Service của collector đó. Jaeger chỉ nhận dữ liệu từ collector trung gian. Kiểm soát NetworkPolicy và DNS Service để không có đường gửi trực tiếp đến Jaeger ngoài dự kiến.

## 14. Quản lý chính sách và thay đổi an toàn

Chính sách làm sạch cần được quản lý như một phần của cấu hình bảo mật:

1. Lập danh mục dữ liệu cần cấm và dữ liệu observability được phép giữ.
2. Xác định key chuẩn theo semantic conventions và key tùy chỉnh của ứng dụng.
3. Gán người sở hữu cho từng nhóm dữ liệu và processor rule.
4. Review thay đổi regex, allowlist, blocked values và exception.
5. Dùng fixture giả trong CI để kiểm tra dữ liệu trước/sau processor.
6. Ghim phiên bản Jaeger/Collector và component; component có thể thay đổi schema hoặc stability.
7. Rollout theo môi trường và theo dõi số span bị xử lý.
8. Có rollback cấu hình, nhưng không coi rollback là cách phục hồi dữ liệu đã xóa.
9. Đặt retention và purge cho trace cũ nếu phát hiện dữ liệu nhạy cảm từng được lưu.
10. Rà soát lại khi thêm instrumentation, framework hoặc service mới.

Không thêm ngoại lệ allowlist chỉ để sửa lỗi truy vấn mà chưa xác định dữ liệu đó có thực sự cần thiết. Nếu một trường nhạy cảm cần phục vụ điều tra, hãy xem xét giá trị thay thế đã chuẩn hóa hoặc pseudonymous thay vì giữ nguyên bản gốc.

## 15. Ví dụ phân tích một lỗi rò rỉ dữ liệu

Một nhóm phát hiện trace của dịch vụ thanh toán chứa header authorization và câu lệnh SQL có email. Quy trình xử lý:

1. Xác định hai key đang chứa dữ liệu: `http.request.header.authorization` và `db.statement`.
2. Kiểm tra instrumentation để ngăn capture header xác thực và thay SQL literal bằng operation template.
3. Thêm action delete vào Attributes Processor của Jaeger collector.
4. Kiểm tra có service nào gửi cùng dữ liệu bằng key khác hoặc đặt trong span event hay không.
5. Gửi fixture giả với token và email giả.
6. Xác minh giá trị đã bị loại trước exporter và không có trong Jaeger UI/API.
7. Kiểm tra debug exporter, log, Kafka và archive để bảo đảm không còn nhánh thô.
8. Xác định trace cũ có cần purge theo chính sách lưu trữ hay không.
9. Thêm fixture vào kiểm thử cấu hình để ngăn lỗi tái diễn.

Kết quả mong muốn: trace vẫn giữ service, operation, HTTP status, duration và thông tin lỗi cần thiết, trong khi credential và dữ liệu cá nhân không được lưu.

## 16. Checklist trước khi đưa vào production

- [ ] Instrumentation không thu thập body, credential hoặc PII không cần thiết.
- [ ] Đã rà soát span attributes, resource, span name, event, link và status.
- [ ] Attributes Processor xóa hoặc thay các key nhạy cảm đã biết.
- [ ] Pattern được kiểm thử với nhiều biến thể key.
- [ ] Hash chỉ dùng khi có nhu cầu hợp lệ; đã đánh giá khả năng dò ngược.
- [ ] Redaction Processor chỉ dùng khi distribution có component và đã xác minh version.
- [ ] Allowlist được review; không có allowed value ngoại lệ quá rộng.
- [ ] Transform/Resource Processor được kiểm tra tính sẵn có trước khi cấu hình.
- [ ] Filter chỉ dùng khi cần drop span; đã đánh giá nguy cơ trace bị đứt.
- [ ] Processor làm sạch chạy trước mọi exporter và nhánh ghi dữ liệu.
- [ ] Lỗi làm sạch không dẫn đến export span thô.
- [ ] Debug exporter chỉ dùng với dữ liệu giả trong môi trường cô lập.
- [ ] Diagnostic summary không làm lộ key hoặc giá trị nhạy cảm.
- [ ] Mọi replica collector và đường ingest đều áp dụng cùng chính sách.
- [ ] Có kiểm thử fixture và xác minh ở storage/API.
- [ ] Có quy trình xử lý trace cũ nếu phát hiện dữ liệu nhạy cảm đã lưu.
- [ ] Config, image tag, secret và rollback được quản lý an toàn.

## Kết luận

Loại bỏ dữ liệu nhạy cảm trước khi xuất là một phần của thiết kế pipeline, không phải thao tác ẩn trường trong Jaeger UI. Ưu tiên ngăn instrumentation tạo dữ liệu không cần thiết, sau đó dùng Attributes Processor có sẵn trong Jaeger v2 để xóa hoặc biến đổi các span attributes đã biết. Khi cần allowlist và che giá trị theo regex, có thể đặt Redaction Processor của OpenTelemetry Collector Contrib trước Jaeger hoặc build distribution tùy chỉnh sau khi xác minh component. Cuối cùng, kiểm thử ở ranh giới exporter và storage để chứng minh mọi đường dữ liệu đều đã được làm sạch.

## Tài liệu tham khảo

- [Jaeger v2.23 — Architecture and Components](https://www.jaegertracing.io/docs/2.23/architecture/)
- [OpenTelemetry — Handling Sensitive Data](https://opentelemetry.io/docs/security/handling-sensitive-data/)
- [OpenTelemetry Collector — Transforming Telemetry](https://opentelemetry.io/docs/collector/transforming-telemetry/)
- [OpenTelemetry Collector Contrib — Attributes Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/attributesprocessor)
- [OpenTelemetry Collector Contrib — Redaction Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/redactionprocessor)
- [OpenTelemetry Collector Contrib — Transform Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/transformprocessor)
- [OpenTelemetry — Trace Data Model](https://opentelemetry.io/docs/specs/otel/trace/data-model/)
