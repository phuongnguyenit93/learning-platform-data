# Kiểm chứng biến đổi bằng đầu vào và đầu ra có thể đối chiếu

Processor trong OpenTelemetry Collector có thể thêm, sửa, che hoặc loại attributes, biến đổi log body, lọc span và thay đổi cách telemetry được định tuyến. Một cấu hình hợp lệ về cú pháp chưa chứng minh rằng phép biến đổi tạo ra kết quả đúng. Muốn tin cậy pipeline, cần chuẩn bị đầu vào có thể tái tạo, xác định đầu ra mong đợi, chạy qua đúng phiên bản Collector và đối chiếu từng trường quan trọng.

Kiểm chứng cần trả lời hai câu hỏi: dữ liệu nhạy cảm đã được xử lý đúng chưa, và những dữ liệu cần giữ để chẩn đoán có còn nguyên vẹn không? Một bài test chỉ xác nhận chuỗi email đã biến mất có thể bỏ sót trường hợp token nằm trong URL, log body, span event hoặc Resource attributes. Ngược lại, một phép xóa quá rộng có thể làm mất Trace ID, route, status hoặc dimensions cần cho vận hành.

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, chương Xử lý tại Collector. Nội dung hướng dẫn xây dựng fixture đầu vào và đầu ra, kiểm tra OTTL/attributes/redaction/filter processors, so sánh traces, metrics và logs theo các bất biến, kiểm thử lỗi và xác minh kết quả end-to-end trước khi phát hành cấu hình.

## 1. Vì sao cần đối chiếu đầu vào và đầu ra?

Processor thay đổi telemetry trước khi dữ liệu được export. Cấu hình có thể parse thành công nhưng vẫn có lỗi về logic:

- Xóa nhầm attribute hợp lệ.
- Regex chỉ che được một dạng token nhưng bỏ sót dạng viết hoa hoặc URL-encoded.
- Chỉ xử lý span attributes nhưng quên span events hoặc log body.
- Xử lý log record nhưng bỏ sót Resource attributes.
- Filter loại nhầm span hoặc cả trace cần điều tra.
- Xóa metric dimension làm nhiều series trở nên trùng nhau.
- Khi biểu thức OTTL lỗi, pipeline tiếp tục chuyển dữ liệu chưa được che theo error mode đã chọn.

Vì vậy, cần kiểm thử theo cặp: cùng một input fixture phải tạo ra output đúng như expected fixture. Không nên đánh giá processor chỉ bằng việc Collector khởi động thành công.

~~~mermaid
flowchart LR
    A["Input fixture"] --> B["Collector receiver"]
    B --> C["Processors"]
    C --> D["Output fixture / debug exporter"]
    D --> E["Compare với expected"]
    E --> F{"Tất cả assertion đạt?"}
    F -->|Có| G["Chấp nhận cấu hình"]
    F -->|Không| H["Sửa rule và chạy lại"]
    H --> C
~~~

### 1.1 Kiểm chứng khác với validate cấu hình

| Hoạt động | Điều được xác nhận | Điều chưa được xác nhận |
|---|---|---|
| YAML parse | Cú pháp YAML hợp lệ | Component và logic đúng |
| Collector validate | Component/schema và cấu hình được chấp nhận | Dữ liệu đầu vào thực tế biến đổi đúng |
| Startup test | Receiver, processor, exporter khởi tạo được | Mọi nhánh dữ liệu đều được xử lý |
| Input/output test | Kết quả với fixture cụ thể đúng expected | Tất cả dữ liệu production đều đã được bao phủ |
| End-to-end test | Luồng qua Collector đến backend hoạt động | Không có trường hợp hiếm nào bị bỏ sót nếu fixture chưa bao phủ |

Các bước bổ sung cho nhau. Validate là cổng đầu tiên; input/output comparison là cách xác nhận hành vi; end-to-end test xác nhận tích hợp với ứng dụng và backend.

## 2. Xác định hợp đồng biến đổi trước khi viết test

Trước khi cấu hình processor, mô tả rõ input có thể chứa gì và output phải còn gì. Hợp đồng nên chỉ ra từng trường, hành động và lý do.

Ví dụ với một span HTTP:

| Trường đầu vào | Hành động | Kết quả mong đợi |
|---|---|---|
| `user.email` | Delete | Không còn trong output |
| `http.request.header.authorization` | Delete | Không còn token |
| `url.full` có query token | Mask phần token | Giữ scheme/host/path và query không nhạy cảm |
| `http.route` | Keep | Giữ route template |
| `http.response.status_code` | Keep | Giữ status để điều tra |
| `trace_id`, `span_id` | Preserve | Không thay đổi |
| Timestamp và parent relationship | Preserve | Không thay đổi |

Hợp đồng cũng cần nêu phạm vi: chỉ span attributes, hay cả span events, Resource, metric data points và log records. Nếu chỉ xử lý một context, phải ghi rõ các context còn lại được xử lý ở processor khác hoặc đã được loại bỏ tại nguồn.

### 2.1 Phân loại hành động

- **Delete:** loại bỏ trường hoàn toàn.
- **Mask:** thay phần nhạy cảm bằng placeholder, giữ cấu trúc còn hữu ích.
- **Hash/tokenize:** thay giá trị bằng đại diện ổn định theo mục đích phân tích; không mặc nhiên là ẩn danh.
- **Filter/drop:** loại record hoặc span theo điều kiện.
- **Keep/allowlist:** chỉ giữ các key được cho phép.
- **Preserve:** giữ nguyên trường để bảo toàn khả năng chẩn đoán.

Không dùng một hành động cho mọi dữ liệu. Ví dụ, route template thường cần giữ để phân tích latency; URL query có token cần che; email có thể cần xóa hoàn toàn.

## 3. Tạo fixture đầu vào an toàn và có thể tái tạo

Fixture nên dùng dữ liệu tổng hợp, có thể nhận diện rõ trong output và không phải dữ liệu khách hàng thật. Dùng canary string duy nhất giúp tìm trường hợp rò rỉ dễ dàng.

Ví dụ input span rút gọn:

~~~yaml
resource:
  service.name: orders-api
  deployment.environment.name: test
scope:
  name: com.example.orders
  version: 1.2.0
span:
  trace_id: 4bf92f3577b34da6a3ce929d0e0e4736
  span_id: 00f067aa0ba902b7
  name: POST /orders
  attributes:
    user.email: canary-user-731@example.invalid
    http.request.header.authorization: Bearer CANARY_TOKEN_731
    url.full: https://orders.test/orders?token=CANARY_TOKEN_731&source=web
    http.route: /orders
    http.response.status_code: 201
~~~

Đây là fixture minh họa theo cấu trúc logic, không phải file OTLP JSON hoàn chỉnh. Khi test integration, dùng OTLP payload đúng schema hoặc một ứng dụng test phát telemetry tương ứng.

### 3.1 Canary cho nhiều vị trí dữ liệu

Một giá trị nhạy cảm có thể xuất hiện ở nhiều nơi. Hãy tạo các canary khác nhau cho từng context:

| Context | Fixture canary |
|---|---|
| Span attribute | `CANARY_SPAN_SECRET_731` |
| Span event attribute | `CANARY_EVENT_SECRET_731` |
| Resource attribute | `CANARY_RESOURCE_SECRET_731` |
| Log attribute | `CANARY_LOG_SECRET_731` |
| Log body | `password=CANARY_BODY_SECRET_731` |
| Metric attribute | `CANARY_METRIC_ID_731` |
| URL query | `token=CANARY_QUERY_SECRET_731` |

Không dùng một canary giống nhau cho mọi vị trí nếu cần xác định chính xác nhánh nào bị bỏ sót. Tên miền `.invalid` và chuỗi giả không thể dùng để đăng nhập giúp fixture tránh nhầm với dữ liệu thật.

### 3.2 Bao phủ nhiều dạng biểu diễn

Test không nên chỉ có một giá trị đơn giản. Cần thêm các biến thể có thể xuất hiện trong hệ thống:

- Key viết hoa/thường khác nhau nếu nguồn có thể tạo ra.
- Giá trị rỗng, null hoặc key không tồn tại.
- Chuỗi có Unicode.
- URL có nhiều query parameters.
- Token có ký tự percent-encoded.
- Log body dạng text, JSON string hoặc structured map.
- Attribute là string, number, boolean hoặc array.
- Exception message nhiều dòng và stack trace.
- Span event có key nhạy cảm.
- Resource attributes do detector hoặc deployment thêm vào.

Nếu processor chỉ xử lý string, không giả định nó tự hiểu JSON lồng trong string hoặc cấu trúc map. Hãy viết rule riêng cho từng kiểu dữ liệu và kiểm tra bằng fixture đúng kiểu.

## 4. Xác định expected output

Expected output là hợp đồng để so sánh, không phải bản chụp tùy ý từ lần chạy đầu tiên. Viết expected trước khi chạy test để tránh vô tình chấp nhận kết quả sai.

Ví dụ output mong đợi cho span ở trên:

~~~yaml
resource:
  service.name: orders-api
  deployment.environment.name: test
scope:
  name: com.example.orders
  version: 1.2.0
span:
  trace_id: 4bf92f3577b34da6a3ce929d0e0e4736
  span_id: 00f067aa0ba902b7
  name: POST /orders
  attributes:
    url.full: https://orders.test/orders?token=[REDACTED]&source=web
    http.route: /orders
    http.response.status_code: 201
~~~

Output giữ các trường phục vụ điều tra, loại email và authorization, che token trong URL. Trace ID, Span ID, tên span và service Resource không đổi.

### 4.1 Assertion nên kiểm tra cả điều phải mất và điều phải còn

Một bộ assertion tốt có hai nhóm:

**Negative assertions — dữ liệu phải biến mất**

- Không còn canary email.
- Không còn authorization token.
- Không còn password/secret trong log body.
- Không còn key bị cấm ở Resource, span, event, metric hoặc log context đã khai báo.

**Positive assertions — dữ liệu phải được giữ**

- Trace ID, Span ID và parent relationship không đổi.
- Span name, status, timestamp và route cần thiết còn nguyên.
- Log severity, timestamp và trace correlation còn nguyên.
- Metric name, unit, value và histogram count/sum/buckets không đổi nếu mục tiêu chỉ là che attributes.
- Resource và instrumentation scope không bị sửa ngoài hợp đồng.

Chỉ kiểm tra rằng chuỗi nhạy cảm không còn là chưa đủ. Một processor có thể xóa toàn bộ record và làm test âm tính đạt trong khi telemetry không còn hữu ích.

## 5. Dùng Collector debug exporter để quan sát output

Trong môi trường test, debug exporter giúp xem dữ liệu sau processor. Ví dụ pipeline traces:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317

processors:
  attributes/sanitize:
    actions:
      - key: user.email
        action: delete
      - key: http.request.header.authorization
        action: delete

  transform/sanitize:
    error_mode: propagate
    trace_statements:
      - context: span
        statements:
          - replace_pattern(attributes["url.full"], "([?&]token=)[^&]+", "$1[REDACTED]")

  batch:

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [attributes/sanitize, transform/sanitize, batch]
      exporters: [debug]
~~~

Ví dụ này minh họa một pipeline test: attributes processor xóa key nhạy cảm, transform processor che token trong URL, sau đó debug exporter hiển thị output. Component và OTTL syntax cần được kiểm tra với đúng Collector distribution/version đang chạy.

### 5.1 Không bật debug exporter cho dữ liệu production chưa được che

Debug exporter có thể in nội dung telemetry vào log Collector. Nếu gắn debug exporter trước bước sanitize hoặc tạo một pipeline song song nhận dữ liệu gốc, dữ liệu nhạy cảm có thể bị ghi vào log vận hành.

Quy tắc an toàn:

- Chỉ dùng fixture tổng hợp trong test.
- Đặt debug exporter sau processor cần kiểm chứng.
- Không tạo raw-output pipeline trong production chỉ để so sánh.
- Không lưu log debug có dữ liệu nhạy cảm vào artifact hoặc CI output.
- Xóa fixture/output test khỏi nơi lưu trữ không cần thiết sau khi kiểm chứng.

Nếu cần so sánh trước/sau, dùng fixture giả và expected output trong môi trường cô lập. Không cần sao chép dữ liệu khách hàng thật vào debug log.

## 6. Kiểm tra từng processor theo trách nhiệm

### 6.1 Attributes processor

Attributes processor thực hiện các action như insert, update, upsert, delete hoặc hash trên attributes theo cấu hình component và phiên bản.

Ví dụ xóa các key cụ thể:

~~~yaml
processors:
  attributes/privacy:
    actions:
      - key: user.email
        action: delete
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
~~~

Test cần xác nhận key bị xóa ở đúng context mà processor xử lý. Nếu cùng tên key xuất hiện trong span event, Resource hoặc log body, không mặc định rằng một action đã bao phủ mọi nơi. Xác minh phạm vi áp dụng của processor/version và bổ sung rule cho context còn thiếu.

Nếu dùng action hash, hãy kiểm tra kết quả thực tế và mục đích sử dụng. Hash không tự động biến dữ liệu thành anonymous: giá trị có miền nhỏ có thể bị dò ngược bằng thử giá trị; hash ổn định còn cho phép liên kết cùng một chủ thể giữa nhiều record.

### 6.2 Redaction processor

Redaction processor có thể dùng allowlist và pattern để loại bỏ key nhạy cảm. Ví dụ minh họa:

~~~yaml
processors:
  redaction/privacy:
    allow_all_keys: false
    allowed_keys:
      - http.route
      - http.request.method
      - http.response.status_code
      - service.name
    blocked_key_patterns:
      - ".*authorization.*"
      - ".*cookie.*"
      - ".*password.*"
      - ".*token.*"
~~~

Với allowlist, key không được liệt kê có thể bị loại bỏ. Đây là lựa chọn chặt chẽ nhưng dễ làm mất trường chẩn đoán nếu allowlist chưa đầy đủ. Hãy kiểm tra output đầy đủ, đặc biệt Resource attributes, scope metadata và các trường cần cho correlation.

Schema và khả năng của redaction processor phụ thuộc distribution/version. Validate bằng binary thật trước khi dùng cấu hình này.

### 6.3 Transform processor và OTTL

Transform processor dùng OTTL để thay đổi telemetry theo context. Ví dụ che query token:

~~~yaml
processors:
  transform/privacy:
    error_mode: propagate
    trace_statements:
      - context: span
        statements:
          - replace_pattern(attributes["url.full"], "([?&]token=)[^&]+", "$1[REDACTED]") where attributes["url.full"] != nil
    log_statements:
      - context: log
        statements:
          - replace_pattern(body, "(?i)(password[=: ]+)[^ ]+", "$1[REDACTED]") where IsString(body)
~~~

Rule cho log body ở ví dụ chỉ áp dụng khi body là string và mẫu text khớp biểu thức. Nếu body là structured map, JSON được encode theo cách khác hoặc secret nằm ở field lồng nhau, cần xử lý đúng cấu trúc đó. Không coi regex trên một chuỗi là giải pháp tổng quát cho mọi định dạng.

### 6.4 Filter processor

Filter processor loại telemetry theo điều kiện. Ví dụ bỏ health-check spans trong môi trường mà chính sách không cần lưu các span này:

~~~yaml
processors:
  filter/drop-health:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/actuator/health"'
~~~

Test phải xác nhận chỉ span khớp điều kiện bị drop. Nếu filter được áp dụng cho nhiều loại dữ liệu hoặc điều kiện quá rộng, có thể mất cả trace cần điều tra. Không dùng filter thay cho redaction khi mục tiêu là giữ record nhưng xóa một trường nhạy cảm.

## 7. So sánh output bằng khóa ổn định

Output telemetry có thể được sắp xếp khác thứ tự, có timestamp quan sát hoặc metadata runtime thay đổi. So sánh toàn bộ payload byte-for-byte thường tạo false failure.

Chọn khóa ổn định theo signal:

| Signal | Khóa đối chiếu gợi ý | Trường cần so sánh |
|---|---|---|
| Traces | Trace ID + Span ID | Name, parent, status, timestamps, attributes, events, scope |
| Logs | Trace ID/Span ID nếu có + timestamp + scope + body | Severity, body, attributes, Resource |
| Metrics | Resource + scope + metric name + data point attributes + time window | Type, unit, value, count, sum, buckets, temporality |

Không bỏ qua timestamp hoặc Resource nếu chúng là một phần của hợp đồng. Thay vào đó, phân loại trường nào phải giữ chính xác và trường nào biến thiên hợp lệ giữa các lần chạy.

### 7.1 Canonicalize trước khi diff

Một bộ so sánh có thể chuẩn hóa thứ tự attributes và map keys, rồi so sánh các trường đã định nghĩa. Không loại bỏ tất cả metadata để làm diff dễ đạt; chỉ bỏ trường biến thiên mà test không cần kiểm tra.

Ví dụ quy tắc:

1. Sắp xếp attributes theo key.
2. Chuẩn hóa cách biểu diễn timestamp.
3. Giữ nguyên Trace ID, Span ID, Resource và scope.
4. So sánh body và values sau transform.
5. So sánh số lượng spans/log records/data points.
6. Báo riêng trường bị thiếu, trường ngoài dự kiến và giá trị sai.

## 8. Kiểm chứng riêng cho traces

Trace là tập spans liên kết bằng Trace ID, parent Span ID và quan hệ thời gian. Khi che dữ liệu, cần bảo đảm cấu trúc trace vẫn có thể đọc được.

Kiểm tra:

- Số span trước/sau không đổi nếu chỉ redaction.
- Trace ID và Span ID giữ nguyên.
- Parent Span ID và span links giữ nguyên.
- Span name, kind, status và timestamps giữ nguyên.
- Key nhạy cảm trong span attributes bị xóa/che.
- Span event attributes được xử lý đúng.
- Exception message và stack trace không còn canary nếu chính sách yêu cầu.
- Resource và instrumentation scope vẫn đúng.

Nếu filter chủ đích drop span, expected output phải ghi rõ span nào bị loại và lý do. Không áp dụng assertion “số span luôn bằng nhau” cho test filter; thay vào đó kiểm tra chính xác số lượng và danh sách span còn lại.

### 8.1 Một trace có nhiều span

Một request có thể tạo server span, client span, database span và business span. Test chỉ có một span sẽ không phát hiện lỗi processor chỉ áp dụng cho một loại span hoặc một context.

Tạo fixture có ít nhất:

- Server span có URL và HTTP headers.
- Client span có destination và query.
- Database span có statement.
- Span event chứa metadata.
- Span có exception event.

Sau biến đổi, đối chiếu từng span bằng Trace ID/Span ID để xác định rule áp dụng đồng nhất.

## 9. Kiểm chứng riêng cho logs

Logs có thể chứa dữ liệu nhạy cảm trong body, attributes, Resource hoặc exception message. Log body có thể là string, map hoặc kiểu dữ liệu khác; cần test đúng kiểu.

Kiểm tra:

- Body có được mask hoặc thay thế đúng không.
- Severity và severity text còn nguyên.
- Timestamp và observed timestamp không bị thay đổi ngoài dự kiến.
- Trace ID/Span ID correlation còn nguyên.
- Attributes nhạy cảm bị loại bỏ.
- Resource attributes đã được kiểm tra.
- Multiline stack trace không làm regex bỏ sót dòng.
- Log record không bị drop khi transform gặp kiểu dữ liệu không mong đợi.

Không chỉ tìm canary trong body. Cùng một secret có thể được copy vào cả body và attribute như `error.message`, `exception.message` hoặc custom field.

## 10. Kiểm chứng riêng cho metrics

Metrics cần được kiểm tra cẩn thận vì attributes là dimensions của data point. Xóa một dimension có thể làm nhiều data point có cùng bộ attributes sau biến đổi.

Ví dụ hai series đầu vào:

| Metric | Attributes | Value |
|---|---|---:|
| `orders.processed` | `tenant.id=A`, `region=apac` | 12 |
| `orders.processed` | `tenant.id=B`, `region=apac` | 18 |

Nếu xóa `tenant.id`, hai data point có thể trở thành cùng một bộ attributes. Không mặc định Collector tự cộng chúng thành một điểm tổng hợp hợp lệ. Hãy quyết định rõ cần giữ dimension, tổng hợp lại bằng processor phù hợp hay chấp nhận dữ liệu series có thể trùng theo cách backend xử lý.

Kiểm tra:

- Metric name, description và unit.
- Data point attributes sau sanitize.
- Gauge value hoặc Sum value.
- Histogram count, sum và bucket counts.
- Temporality và start time.
- Số lượng series trước/sau.
- Không để lộ ID nhạy cảm trong labels.
- Không tạo duplicate/conflicting data points khi loại dimension.

Đôi khi cách tốt hơn là không đưa ID cá nhân vào metric ngay từ ứng dụng, thay vì chờ Collector xóa sau đó.

## 11. Kiểm tra thứ tự processor và phạm vi pipeline

Processor chạy theo thứ tự khai báo trong pipeline. Thứ tự có thể ảnh hưởng đến kết quả:

- Xóa key trước khi transform có thể làm expression sau không còn dữ liệu để xử lý.
- Mask trước filter có thể làm điều kiện filter không còn khớp.
- Batch trước transform làm processor xử lý dữ liệu đã được gom, tùy component và signal.
- Tail sampling cần nhận các span cần thiết trước khi đưa ra quyết định.

Ví dụ thứ tự cho pipeline traces:

~~~yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, attributes/privacy, transform/privacy, batch]
      exporters: [otlp/backend]
~~~

Trong ví dụ, memory limiter bảo vệ tài nguyên, attributes processor xóa key rõ ràng, transform processor che giá trị còn lại và batch gom dữ liệu trước khi export. Hãy xác nhận processor ID đều được khai báo và thứ tự phù hợp với mục tiêu thực tế.

### 11.1 Kiểm tra tất cả đường export

Một Collector có thể có nhiều pipeline hoặc exporter. Nếu dữ liệu gốc đi qua một pipeline khác mà không có processor sanitize, nó vẫn có thể đến backend khác.

Vẽ tất cả đường đi từ receiver đến exporter, connector và pipeline tiếp theo. Xác minh mỗi đường có bước bảo vệ tương ứng. Không chỉ kiểm tra pipeline traces nếu logs và metrics cũng mang dữ liệu nhạy cảm.

## 12. Test fail-closed và error mode

Transform processor có thể gặp lỗi khi expression không khớp kiểu dữ liệu hoặc dữ liệu thiếu. Error mode quyết định cách xử lý lỗi OTTL.

Các lựa chọn thường gặp gồm:

- `propagate`: truyền lỗi ra khỏi processor/pipeline; dữ liệu có thể không được chuyển tiếp.
- `ignore`: bỏ qua lỗi xử lý và tiếp tục; cần cẩn thận vì record có thể chưa được sanitize đầy đủ.
- `silent`: bỏ qua lỗi mà không phát log cho từng lỗi; khó quan sát hơn.

Với dữ liệu nhạy cảm, `ignore` có thể tạo rủi ro nếu rule sanitize thất bại nhưng record vẫn được export. `propagate` nghiêng về fail-closed nhưng có thể làm mất telemetry khi expression lỗi. Cần quyết định theo chính sách dữ liệu và mức độ ưu tiên của telemetry.

Test cả hai nhánh:

1. Input hợp lệ phải được che đúng.
2. Input có kiểu dữ liệu bất ngờ phải có kết quả được định nghĩa.
3. Nếu fail-closed, xác nhận dữ liệu không được export khi processor lỗi.
4. Nếu cho phép tiếp tục, xác nhận không có trường nhạy cảm nào lọt qua.
5. Kiểm tra lỗi được quan sát qua Collector logs/metrics.

Fail-closed ở Collector bảo vệ đường export nhưng không tự động làm request nghiệp vụ của ứng dụng rollback. Nó có thể khiến request telemetry bị từ chối, exporter retry hoặc queue đầy; cần theo dõi tác động vận hành.

## 13. Bộ test golden input/output

Golden test lưu fixture input và expected output đã được review. Mỗi lần thay đổi processor config hoặc Collector version, chạy lại fixture và so sánh kết quả.

Một bộ test tối thiểu:

| Test case | Input | Assertion |
|---|---|---|
| Span email | Span có `user.email` canary | Key và canary không còn |
| Authorization | Header chứa token giả | Không còn token |
| URL query | URL có token và query hợp lệ | Token bị mask, query khác còn |
| Log body | String chứa password canary | Password bị mask |
| Structured log | Body là map có key secret | Field lồng nhau được xử lý đúng hoặc record bị chặn theo policy |
| Resource | Resource có key nhạy cảm | Key bị xử lý theo hợp đồng |
| Span event | Event có canary attribute | Event không rò rỉ |
| Metric dimension | Data point có user/tenant identifier | Dimension được xử lý; value/count không đổi ngoài dự kiến |
| Missing key | Input không có key cần xóa | Không lỗi ngoài dự kiến |
| Wrong type | Attribute có kiểu khác string | Error mode hoạt động như thiết kế |
| Duplicate series | Hai series chỉ khác dimension bị xóa | Kết quả aggregation/series được kiểm tra |
| Filter | Span khớp và không khớp điều kiện | Chỉ record dự kiến bị drop |

### 13.1 Mỗi fixture cần có expected output được review

Không tạo expected output tự động từ chính processor đang test rồi dùng nó làm chuẩn. Điều đó chỉ xác nhận output lặp lại được, không xác nhận output đúng.

Expected output nên được viết hoặc review độc lập theo hợp đồng biến đổi. Khi policy thay đổi, cập nhật fixture và ghi rõ lý do thay đổi.

## 14. Quy trình integration test với Collector

Một quy trình thực tế trong CI hoặc staging:

1. Khởi chạy Collector test bằng đúng image/version dự kiến phát hành.
2. Mount file cấu hình đã validate.
3. Dùng OTLP receiver local chỉ trong môi trường test.
4. Đặt processor cần kiểm chứng trong pipeline.
5. Dùng debug exporter sau processor hoặc test exporter phù hợp.
6. Phát fixture synthetic từ ứng dụng test hoặc OTLP payload hợp lệ.
7. Thu output từ test harness.
8. Canonicalize trường biến thiên theo quy tắc đã định.
9. So sánh với expected fixture.
10. Assert cả dữ liệu phải biến mất và dữ liệu phải được giữ.
11. Kiểm tra Collector logs để phát hiện OTTL errors.
12. Kết thúc test và dọn container/fixture.

Lệnh validate cấu hình trước khi chạy:

~~~bash
otelcol-contrib validate --config=./collector-test.yaml
~~~

Tên binary phụ thuộc distribution. Hãy dùng binary chứa đúng processor cần test; cấu hình chạy với contrib không chứng minh core distribution cũng có component đó.

### 14.1 Không dùng dữ liệu production làm fixture

Dữ liệu production có thể chứa thông tin cá nhân, credentials hoặc bí mật nghiệp vụ. Test nên dùng synthetic values. Nếu cần xác minh trên môi trường staging, dùng tài khoản và dữ liệu giả được tạo riêng, không sao chép log/trace khách hàng sang debug exporter.

## 15. Kiểm tra không rò rỉ qua các đường phụ

Một rule sanitize có thể đúng trong pipeline chính nhưng dữ liệu vẫn rò rỉ ở nơi khác:

- Debug exporter hoặc logging exporter đặt trước processor.
- Pipeline thứ hai nhận cùng receiver nhưng không sanitize.
- Connector chuyển dữ liệu sang pipeline khác.
- Filelog receiver đọc file chứa raw payload.
- Collector internal logs ghi exception chứa nội dung nhạy cảm.
- Retry queue hoặc persistent storage giữ dữ liệu gốc trước bước sanitize.
- Application logs ghi trực tiếp secret ra stdout trước khi Collector xử lý.

Kiểm tra tất cả đường đi và điểm lưu trữ. Processor chỉ bảo vệ dữ liệu sau khi nó được thực thi; nó không thể xóa dữ liệu đã ghi ở source, network capture, queue trước đó hoặc một hệ thống khác.

Tốt nhất là không tạo telemetry nhạy cảm ngay từ ứng dụng. Collector sanitization là lớp bảo vệ bổ sung trước export, không thay thế source-side data minimization và bảo mật transport.

## 16. Regression test khi nâng Collector hoặc đổi policy

Khi thay Collector version, OTTL statements hoặc processor configuration:

- Chạy lại toàn bộ golden fixtures.
- Xác minh component có trong distribution mới.
- Kiểm tra schema và OTTL function tương thích.
- So sánh số spans/log records/data points trước/sau.
- Xác nhận không có canary nào xuất hiện trong output.
- Xác nhận fields cần chẩn đoán vẫn còn.
- Kiểm tra error mode và log lỗi.
- Đánh giá throughput, memory và queue drops.
- Thử rollback về config/version trước nếu output sai.

Không chỉ so sánh file YAML. Hai file có thể khác nhau nhưng output tương đương; ngược lại, cùng file có thể cho output khác khi version component hoặc default thay đổi.

## 17. Checklist chấp nhận một phép biến đổi

### Bảo vệ dữ liệu
- [ ] Canary nhạy cảm không còn ở mọi context đã cam kết.
- [ ] URL, log body, events và Resource đã được kiểm tra.
- [ ] Không có raw exporter hoặc pipeline bypass.
- [ ] Debug output chỉ dùng fixture synthetic.
- [ ] Hash/masking không bị nhầm với anonymization.

### Tính đúng đắn
- [ ] Expected output được review độc lập.
- [ ] Trường cần giữ vẫn còn nguyên.
- [ ] Trace ID, Span ID và parent links không đổi nếu không có yêu cầu khác.
- [ ] Metric values, histogram counts và temporality đúng.
- [ ] Không phát sinh duplicate/conflicting metric series.
- [ ] Filter chỉ drop record dự kiến.

### Khả năng vận hành
- [ ] OTTL errors được quan sát.
- [ ] Error mode có quyết định rõ ràng.
- [ ] Collector version/distribution đúng.
- [ ] Pipeline và mọi đường export đã được kiểm tra.
- [ ] CI/staging chạy được golden fixtures.
- [ ] Throughput, memory và dropped telemetry vẫn trong giới hạn.

Kiểm chứng biến đổi Collector cần một input có thể tái tạo, expected output được xác định độc lập và assertion cho cả dữ liệu phải bị loại lẫn dữ liệu phải được giữ. Golden fixtures với canary synthetic giúp phát hiện rò rỉ trong spans, events, metrics, logs và Resource; so sánh theo khóa ổn định giúp tránh false failure do thứ tự hoặc timestamp biến thiên. Khi kiểm tra thêm processor order, error mode và mọi đường export, nhóm có thể phát hành rule OTTL/redaction tự tin hơn mà vẫn bảo toàn trace correlation và giá trị chẩn đoán.