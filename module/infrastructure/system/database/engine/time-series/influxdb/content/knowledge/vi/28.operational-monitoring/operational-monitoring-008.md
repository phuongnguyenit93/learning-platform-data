# Thu thập log có cấu trúc và liên kết với yêu cầu ứng dụng

> **Chương:** Giám sát vận hành. **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài học hướng dẫn thiết kế log JSON có thể truy vấn, thu thập log từ file bằng Telegraf, ánh xạ record thành line protocol và liên kết log với request/trace của ứng dụng. Trọng tâm là giữ timestamp và ngữ cảnh nhất quán, chọn tag/field theo workload, kiểm soát cardinality và nhận biết giới hạn của InfluxDB khi dùng làm kho log.

## 1. Mục tiêu và phạm vi

Log ứng dụng chỉ thực sự hữu ích khi mỗi record có cấu trúc ổn định. Một dòng log cần trả lời được: sự kiện xảy ra lúc nào, dịch vụ nào phát ra, request nào đang xử lý, mức độ nghiêm trọng ra sao và có thể lần theo trace nào để tìm nguyên nhân.

Sau bài này, người học có thể:

1. Thiết kế log JSON theo các thuộc tính phổ biến của OpenTelemetry.
2. Phân biệt timestamp sự kiện với thời điểm collector quan sát được log.
3. Liên kết log với request, span và distributed trace bằng trace_id, span_id và request_id.
4. Chọn thuộc tính nào nên trở thành tag, field hoặc cột trong InfluxDB.
5. Dùng Telegraf inputs.tail và parser xpath_json để đọc JSON Lines.
6. Cấu hình Telegraf ghi log vào InfluxDB 1.x, 2.x hoặc 3.x.
7. Truy vấn log theo service, severity, time range và trace context.
8. Kiểm soát log volume, cardinality, timestamp collision, retention và dữ liệu nhạy cảm.
9. Chẩn đoán lỗi parse, file rotation, write backlog và sai lệch thời gian.

**Phạm vi phiên bản:** ví dụ Telegraf dùng nhánh 1.x hiện hành; inputs.tail có từ Telegraf 1.1.2, xpath_json là parser được tài liệu hiện hành khuyến nghị cho JSON lồng nhau và mảng, còn output plugin native influxdb_v3 yêu cầu Telegraf 1.38+. InfluxDB 1.x dùng database/retention policy và InfluxQL; InfluxDB 2.x dùng organization/bucket và thường truy vấn bằng Flux; InfluxDB 3.x dùng database/table và hỗ trợ SQL/InfluxQL.

## 2. Log có cấu trúc là gì?

Log có cấu trúc là record gồm các trường có tên và kiểu dữ liệu rõ ràng, thay vì một chuỗi văn bản tự do phải phân tích lại sau này.

Log không cấu trúc:

~~~text
2026-12-07 09:12:33 ERROR checkout request failed for order 91; gateway timeout; trace=4bf92f...
~~~

Log JSON có cấu trúc:

~~~json
{
  "timestamp": "2026-12-07T09:12:33.123456789Z",
  "observed_timestamp": "2026-12-07T09:12:33.125000000Z",
  "severity_text": "ERROR",
  "severity_number": 17,
  "service_name": "checkout",
  "environment": "prod",
  "host_name": "checkout-02",
  "route_template": "/orders/{orderId}",
  "status_class": "5xx",
  "event_name": "payment.gateway.timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "request_id": "req-01JEV8F6N2",
  "http_status_code": 502,
  "duration_ms": 124.7,
  "body": "Payment gateway timeout"
}
~~~

Mỗi dòng JSON Lines nên chứa đúng một record hoàn chỉnh. Không pretty-print nhiều dòng cho file mà Telegraf tail đang đọc, trừ khi đã cấu hình multiline parser cho định dạng đó. Với JSON Lines, stack trace nên nằm trong một string field và các newline bên trong được escape theo JSON.

### 2.1. Những trường nên có

OpenTelemetry Logs Data Model mô tả các trường phổ biến như Timestamp, ObservedTimestamp, TraceId, SpanId, TraceFlags, SeverityText, SeverityNumber, Body, Resource và Attributes. Ứng dụng không bắt buộc phải phát tất cả trường, nhưng nên thống nhất tên và ý nghĩa giữa các service.

| Thuộc tính log | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| timestamp | Thời điểm sự kiện xảy ra tại nguồn | 2026-12-07T09:12:33.123456789Z |
| observed_timestamp | Thời điểm collector nhận/quan sát log | 2026-12-07T09:12:33.125000000Z |
| severity_text | Mức log gốc | INFO, WARN, ERROR |
| severity_number | Mức severity chuẩn hóa dạng số | 17 cho ERROR |
| service_name | Tên service phát log | checkout |
| environment | Môi trường triển khai | prod, staging |
| host_name | Instance hoặc host phát log | checkout-02 |
| event_name | Loại sự kiện ổn định | payment.gateway.timeout |
| body | Nội dung mô tả sự kiện | Payment gateway timeout |
| trace_id | ID của distributed trace | 32 ký tự hex viết thường |
| span_id | ID của span phát sinh log | 16 ký tự hex viết thường |
| trace_flags | Cờ trace theo W3C Trace Context | 01 |
| request_id | ID request ở tầng ứng dụng/API gateway | req-01JEV8F6N2 |
| http_status_code | Mã HTTP | 502 |
| duration_ms | Thời gian xử lý request hoặc operation | 124.7 |

OpenTelemetry khuyến nghị trace_id và span_id ở dạng hex viết thường trong các log format không phải OTLP. Nếu có span_id, record nên có cả trace_id. request_id là định danh nghiệp vụ hoặc ứng dụng; nó không thay thế trace ID và có thể không được truyền xuyên suốt qua mọi service.

### 2.2. Event time và observed time

Hai mốc thời gian trả lời hai câu hỏi khác nhau:

- **Event timestamp:** ứng dụng ghi nhận sự kiện xảy ra lúc nào.
- **Observed timestamp:** Telegraf/collector nhìn thấy record lúc nào.

InfluxDB time-series point có một timestamp chính. Khi ghi log, thường dùng event timestamp làm timestamp của point để truy vấn theo thời điểm nghiệp vụ; lưu observed timestamp thành field nếu cần đo ingest delay hoặc điều tra log đến muộn.

Nếu nguồn không cung cấp event timestamp đáng tin cậy, dùng observed timestamp làm thời gian point và ghi rõ ý nghĩa đó. Không trộn timestamp local không có timezone với UTC. Đồng bộ đồng hồ ứng dụng và collector bằng NTP.

## 3. Liên kết log với request và distributed trace

### 3.1. Phân biệt request_id, trace_id và span_id

| ID | Phạm vi | Dùng để trả lời |
| --- | --- | --- |
| request_id | Một request theo quy ước ứng dụng hoặc gateway | Đây là request nào trong hệ thống của tôi? |
| trace_id | Toàn bộ distributed trace đi qua nhiều service | Các thao tác nào thuộc cùng một hành trình xử lý? |
| span_id | Một operation/span bên trong trace | Service hoặc operation cụ thể nào phát log? |

Một request có thể tạo nhiều span: API gateway, checkout service, payment service, database call. Các log phát ra trong từng span cần mang cùng trace ID và span ID tương ứng. request_id có thể được truyền thêm để liên kết với hệ thống nghiệp vụ cũ.

### 3.2. Truyền trace context

W3C Trace Context định nghĩa header traceparent để truyền trace context qua ranh giới process/service. Ứng dụng dùng OpenTelemetry SDK và propagator để trích xuất context từ request đến, tạo span con và ghi context hiện tại vào log.

Luồng điển hình:

~~~mermaid
flowchart LR
    A[Client request] -->|traceparent| B[API gateway]
    B -->|same trace_id, child span| C[Checkout service]
    C -->|same trace_id, child span| D[Payment service]
    C --> E[Structured JSON log]
    D --> F[Structured JSON log]
    E --> G[Telegraf tail]
    F --> G
    G --> H[(InfluxDB)]
    H --> I[Query by trace_id]
    I --> J[Trace backend / trace viewer]
~~~

Không tự tạo một trace ID ngẫu nhiên cho từng dòng log. Lấy trace context từ span hiện hành để log của cùng request dùng cùng trace ID. Nếu request chưa có trace, instrumentation có thể bắt đầu trace mới theo sampling policy của hệ thống.

### 3.3. Liên kết log với metrics và trace backend

Để chuyển từ dashboard sang log:

- Dùng chung service, environment, host và route template giữa log và metrics.
- Dùng timestamp để chọn cùng cửa sổ điều tra, ví dụ 5 phút trước và sau khi latency tăng.
- Dùng trace_id để mở trace tương ứng trong trace backend.
- Dùng span_id để xác định operation cụ thể trong trace.
- Dùng request_id khi cần tìm trong API gateway hoặc hệ thống nghiệp vụ.

InfluxDB chỉ lưu những trường log mà pipeline ghi vào đó; việc ghi trace_id không tự tạo trace span. Hãy lưu trace ở trace backend tương thích OpenTelemetry và dùng trace ID làm liên kết. Không kỳ vọng InfluxDB thay thế trace viewer hoặc hệ thống tìm kiếm log toàn văn.

## 4. Chọn InfluxDB làm nơi lưu log khi nào?

InfluxDB phù hợp với log sự kiện có cấu trúc, số lượng được kiểm soát, có timestamp rõ ràng và thường được truy vấn theo thời gian, service, environment, host, severity hoặc một số thuộc tính nghiệp vụ.

Ví dụ phù hợp:

- Log lỗi request có service, route, severity, trace_id, duration_ms.
- Sự kiện thiết bị hoặc cảm biến có trạng thái và timestamp.
- Audit event có schema cố định và retention rõ ràng.
- Log vận hành được dùng cùng metrics để phân tích một khoảng thời gian.

InfluxDB không phải lúc nào cũng là lựa chọn tốt nhất cho toàn bộ raw logs:

- Tìm kiếm toàn văn trên hàng tỷ message tùy ý.
- Log chứa payload JSON lồng nhau rất lớn hoặc schema thay đổi liên tục.
- Truy vấn regex/toàn văn trên mọi message trong thời gian dài.
- Lưu từng request log ở throughput rất cao trong khi cần tra cứu theo ID tùy ý.

Trong các trường hợp đó, cân nhắc log backend có inverted index và khả năng tìm kiếm toàn văn. Có thể chỉ đưa log quan trọng, event đã chuẩn hóa hoặc aggregate vào InfluxDB, còn raw log giữ ở hệ thống log chuyên dụng.

## 5. Thiết kế schema log trong InfluxDB

### 5.1. Measurement/table và các thuộc tính

Với InfluxDB 1.x/2.x, dùng measurement ổn định, ví dụ app_log. Trong InfluxDB 3, measurement tương ứng với table. Không tạo measurement mới theo từng service, request hoặc event ID; hãy dùng tag/field để mô tả nguồn và nội dung.

| Nhóm | Thuộc tính | Cách lưu mặc định cho InfluxDB 1.x/2.x | Lý do |
| --- | --- | --- | --- |
| Nguồn | service | Tag | Số giá trị thường nhỏ, hay filter |
| Nguồn | environment | Tag | Miền giá trị hữu hạn |
| Nguồn | host | Tag | Dùng để nhóm và khoanh vùng instance |
| Mức độ | severity | Tag | DEBUG đến FATAL, miền nhỏ |
| HTTP | route | Tag | Dùng route template, không dùng URL thô |
| HTTP | status_class | Tag | 2xx, 4xx, 5xx |
| HTTP | http_status_code | Field integer | Giá trị phân tích/đếm |
| Request | request_id | Field string | Thường duy nhất mỗi request |
| Trace | trace_id | Field string | Cardinality rất cao trong TSM 1.x/2.x |
| Trace | span_id | Field string | Cardinality rất cao |
| Nội dung | message | Field string | Nội dung log, không cần index |
| Sự kiện | event_name | Field string hoặc tag nếu tập tên nhỏ, ổn định | Chọn theo cách truy vấn |
| Hiệu năng | duration_ms | Field float | Giá trị số để tính toán |

Tag values được index trong InfluxDB 1.x/2.x; field values không được index. Vì vậy, tag nên dành cho dimension thường lọc hoặc GROUP BY và có miền giá trị được kiểm soát. trace_id, span_id, request_id, email, session ID, raw URL và message tự do thường không nên là tag trong TSM 1.x/2.x vì có thể tạo series cardinality rất lớn.

### 5.2. InfluxDB 3 có khác biệt

Không áp dụng máy móc quy tắc cardinality của TSM 1.x/2.x sang InfluxDB 3:

- InfluxDB 3 Core hỗ trợ tag value và series cardinality rất lớn; tài liệu nêu tag cardinality không tác động hiệu năng theo cách của các thế hệ trước.
- Trong InfluxDB 3, primary key của row là timestamp kết hợp tag set.
- Tag set quá phức tạp vẫn làm primary key/sort phức tạp hơn. Schema rộng, nhiều cột hoặc sparse vẫn có thể giảm hiệu năng.
- Thứ tự cột vật lý được quyết định bởi lần ghi đầu tiên; tag được truy vấn thường xuyên nên được đưa lên trước trong thứ tự line protocol ban đầu.

Do đó, trong InfluxDB 3, có thể cân nhắc trace_id là tag nếu việc filter trực tiếp theo trace ID là workload quan trọng. Tuy nhiên, hãy benchmark cùng số tag, số cột và query thực tế. Đừng biến mọi thuộc tính log thành tag chỉ vì engine hỗ trợ cardinality cao.

### 5.3. Tránh schema không ổn định

Không nên:

- Tạo field key động từ từng tên exception hoặc tên người dùng.
- Đưa URL đầy đủ chứa query string và path ID vào tag.
- Đưa message hoặc stack trace vào tag.
- Dùng cùng tên cho tag và field trong một measurement/table.
- Ghi kiểu số lúc là string, lúc là integer cho cùng field.
- Tạo measurement/table riêng cho từng request hoặc trace.

Hãy chuẩn hóa route thành route template như /orders/{orderId}; lưu URL cụ thể nếu cần điều tra ở field hoặc log backend chuyên dụng. Giữ schema đồng nhất giữa các service để query và dashboard dùng lại được.

### 5.4. Bảo vệ dữ liệu nhạy cảm

Trước khi ghi log, loại bỏ hoặc che:

- Authorization header, cookie, access token, API key, mật khẩu.
- Số thẻ thanh toán, thông tin định danh cá nhân hoặc dữ liệu sức khỏe không cần thiết.
- Request/response body chứa bí mật hoặc payload người dùng.
- Query string có token hoặc dữ liệu nhạy cảm.

Log có cấu trúc giúp lọc và che theo field dễ hơn, nhưng không tự làm dữ liệu an toàn. Hãy redaction ngay tại ứng dụng hoặc collector trước khi gửi vào database.

## 6. Định dạng JSON Lines cho ứng dụng

### 6.1. Một record mẫu

Mỗi dòng trong file app.jsonl chứa một JSON object:

~~~json
{"timestamp":"2026-12-07T09:12:33.123456789Z","observed_timestamp":"2026-12-07T09:12:33.125000000Z","severity_text":"ERROR","severity_number":17,"service_name":"checkout","environment":"prod","host_name":"checkout-02","route_template":"/orders/{orderId}","status_class":"5xx","trace_id":"4bf92f3577b34da6a3ce929d0e0e4736","span_id":"00f067aa0ba902b7","request_id":"req-01JEV8F6N2","http_status_code":502,"duration_ms":124.7,"event_name":"payment.gateway.timeout","body":"Payment gateway timeout"}
~~~

Các nguyên tắc:

1. timestamp dùng UTC và nên có độ chính xác cao nhất mà nguồn thực sự cung cấp.
2. observed_timestamp ghi lúc collector nhận log, hữu ích để đo ingest delay.
3. severity_text dùng một bộ giá trị chuẩn, không dùng câu mô tả tự do.
4. route_template là đường dẫn đã chuẩn hóa, không chứa ID cụ thể.
5. trace_id và span_id lấy từ OpenTelemetry context.
6. body ngắn gọn; stack trace hoặc exception detail chỉ ghi khi cần và phải redaction.

### 6.2. Timestamp và độ chính xác

InfluxDB line protocol hỗ trợ timestamp Unix và API cho phép chỉ rõ precision. InfluxDB 1.x/2.x mặc định giả định nanosecond nếu không truyền precision. InfluxDB 3 native API có thể tự nhận diện precision nếu dùng auto; vẫn nên chọn precision đúng theo timestamp thực tế.

Đừng giả vờ có nanosecond nếu ứng dụng chỉ ghi timestamp millisecond. Đồng hồ lệch giữa các host sẽ làm log và trace không khớp. Đồng bộ NTP và giữ UTC xuyên suốt pipeline.

### 6.3. Timestamp collision

Một điểm InfluxDB được định danh bởi measurement/table, tag set và timestamp. Field set không phải thành phần phân biệt point. Vì vậy, nếu hai log record có cùng measurement, tag set và timestamp, chúng có thể được hợp nhất vào cùng point; các field trùng tên có thể bị ghi đè.

Đây là tình huống dễ gặp khi:

- Ứng dụng chỉ ghi timestamp đến millisecond.
- Nhiều request cùng service/host/route/severity phát sinh trong cùng millisecond.
- trace_id và request_id được lưu thành field nên không làm thay đổi point identity.

Giải pháp:

- Dùng event timestamp có độ chính xác đủ cao nếu nguồn hỗ trợ.
- Nếu nguồn chỉ có millisecond, đánh giá collision rate theo throughput và tag set.
- Chỉ thêm một tag phân biệt có kiểm soát khi chấp nhận được chi phí cardinality (đặc biệt với InfluxDB 1.x/2.x).
- Nếu cần lưu từng log event duy nhất với ID tùy ý và không thể tạo timestamp/series key phù hợp, dùng log store chuyên dụng cho raw events.

Không nghĩ rằng chuyển request_id từ tag sang field sẽ làm point duy nhất; field không tham gia point identity.

## 7. Thu thập log file bằng Telegraf inputs.tail

### 7.1. Vì sao dùng tail?

inputs.tail là service input plugin của Telegraf, liên tục đọc các dòng mới được append vào file tương tự lệnh tail -f. Plugin đọc theo file pattern, dùng parser được chọn qua data_format và hỗ trợ tracking metrics để nhận biết metric đã được chuyển tới output.

Một số tùy chọn quan trọng:

| Tùy chọn | Ý nghĩa |
| --- | --- |
| files | File hoặc glob pattern cần theo dõi |
| initial_read_offset | Vị trí bắt đầu: beginning, end, saved-or-beginning, saved-or-end |
| watch_method | inotify hoặc poll; Windows cần poll |
| path_tag | Tag lưu đường dẫn file; đặt rỗng nếu không muốn thêm tag này |
| max_undelivered_lines | Giới hạn số dòng đang chờ output xác nhận |
| data_format | Parser cho từng dòng, ví dụ xpath_json |

inputs.tail là service input, nên interval thông thường không điều khiển nhịp đọc như input định kỳ. Tài liệu plugin cũng lưu ý --test, --test-wait và --once có thể không tạo output cho service input; hãy kiểm tra bằng cách chạy Telegraf và append record thử vào file.

### 7.2. Chọn initial_read_offset

- saved-or-end: tiếp tục offset đã lưu; nếu chưa có offset thì bắt đầu từ cuối file, phù hợp khi chỉ muốn thu thập log mới.
- saved-or-beginning: tiếp tục offset đã lưu; nếu chưa có offset thì đọc từ đầu, phù hợp cho lần backfill đầu tiên.
- beginning: luôn đọc từ đầu và bỏ qua offset đã lưu.
- end: luôn bỏ qua nội dung hiện có và chỉ đọc phần append sau đó.

Chọn chế độ theo mục tiêu triển khai. Không đổi từ saved-or-end sang beginning một cách vô ý trên file log lớn vì có thể nạp lại toàn bộ lịch sử.

### 7.3. Cấu hình Telegraf dùng xpath_json

Tài liệu Telegraf hiện khuyến nghị xpath_json cho cấu hình JSON mới, đặc biệt với nested object và array. Ví dụ dưới đây giả định mỗi dòng là một JSON object như mục 6:

~~~toml
[[inputs.tail]]
  files = ["/var/log/myapp/*.jsonl"]
  initial_read_offset = "saved-or-end"
  watch_method = "inotify"
  path_tag = ""
  max_undelivered_lines = 1000
  data_format = "xpath_json"

  [[inputs.tail.xpath]]
    metric_name = "string('app_log')"
    timestamp = "/timestamp"
    timestamp_format = "2006-01-02T15:04:05.999999999Z07:00"
    timezone = "UTC"

    [inputs.tail.xpath.tags]
      service = "/service_name"
      environment = "/environment"
      host = "/host_name"
      severity = "/severity_text"
      route = "/route_template"
      status_class = "/status_class"

    [inputs.tail.xpath.fields]
      message = "string(/body)"
      event_name = "string(/event_name)"
      trace_id = "string(/trace_id)"
      span_id = "string(/span_id)"
      request_id = "string(/request_id)"
      observed_timestamp = "string(/observed_timestamp)"
      duration_ms = "number(/duration_ms)"

    [inputs.tail.xpath.fields_int]
      severity_number = "/severity_number"
      http_status_code = "/http_status_code"
~~~

Với Windows, đặt watch_method = poll thay cho inotify. Nếu file log có cấu trúc khác, thay XPath theo JSON thực tế. Không dùng field_selection = * cho mọi key nếu payload có nhiều trường không cần thiết; liệt kê trường tường minh giúp schema ổn định và giảm nguy cơ đưa dữ liệu nhạy cảm vào database.

Nếu đang duy trì cấu hình cũ dùng json_v2, Telegraf vẫn hỗ trợ parser này. Tuy nhiên, tài liệu hiện hành khuyến nghị xpath_json cho cấu hình mới. json_v2 dùng GJSON path và có timestamp_path, timestamp_format, các bảng tag, field, object; đừng nhầm cú pháp GJSON với XPath.

### 7.4. Multiline log

Với JSON Lines, mỗi record nên là một dòng. Stack trace có thể được serialize thành một string JSON với newline escape. Nếu nguồn ghi plain text multiline, Telegraf tail có multiline parser để gom các dòng thuộc cùng một event; cần xác định pattern bắt đầu event mới và timeout. Không gom multiline theo một regex quá rộng vì có thể nối hai event độc lập.

## 8. Ghi log vào các thế hệ InfluxDB

Telegraf chuyển log đã parse thành metric, rồi output plugin ghi line protocol. Chọn output tương ứng với server:

### 8.1. InfluxDB 1.x

InfluxDB 1.x dùng database và retention policy. Tạo database/RP trước, sau đó cấu hình writer:

~~~toml
[[outputs.influxdb]]
  urls = ["http://influxdb:8086"]
  database = "observability"
  retention_policy = "logs_14d"
  skip_database_creation = true
  username = "telegraf_writer"
  password = "${INFLUX_PASSWORD}"
~~~

skip_database_creation = true phù hợp khi database/RP đã được quản trị viên tạo sẵn và tài khoản Telegraf chỉ có quyền ghi. Dùng user có quyền tối thiểu; nếu authentication bật, không dùng admin user cho collector.

### 8.2. InfluxDB 2.x

InfluxDB 2.x dùng organization và bucket. Telegraf dùng outputs.influxdb_v2:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://influxdb:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "platform"
  bucket = "application-logs"
~~~

Token chỉ cần quyền ghi vào bucket đích. Tách bucket log khỏi bucket metrics giúp quản lý retention, quota và quyền truy cập riêng.

### 8.3. InfluxDB 3.x

Với InfluxDB 3 Core, Telegraf 1.38+ có output plugin native outputs.influxdb_v3:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://influxdb3:8181"]
  token = "${INFLUX_TOKEN}"
  database = "observability"
~~~

Plugin native dùng HTTP API /api/v3/write_lp. Nếu Telegraf cũ hơn 1.38 hoặc cần giữ cấu hình cũ, có thể dùng outputs.influxdb_v2 qua v2 compatibility API; khi ghi vào InfluxDB 3 Core, đặt organization = "" và bucket bằng tên database. Cũng có thể dùng output v1 compatibility khi phù hợp.

### 8.4. Không bật nhiều output cùng lúc nếu không có mục đích

Các đoạn cấu hình trên là lựa chọn thay thế nhau theo server đích. Chỉ cấu hình nhiều output khi có nhu cầu dual-write được thiết kế rõ ràng. Dual-write làm tăng network, dung lượng và số điểm cần kiểm tra khi một backend lỗi.

## 9. Line protocol sau khi parse

Với log mẫu ở mục 6, Telegraf có thể tạo point tương đương:

~~~text
app_log,service=checkout,environment=prod,host=checkout-02,severity=ERROR,route=/orders/{orderId},status_class=5xx severity_number=17i,http_status_code=502i,duration_ms=124.7,event_name="payment.gateway.timeout",message="Payment gateway timeout",trace_id="4bf92f3577b34da6a3ce929d0e0e4736",span_id="00f067aa0ba902b7",request_id="req-01JEV8F6N2",observed_timestamp="2026-12-07T09:12:33.125000000Z" 1796634753123456789
~~~

Điểm này gồm:

- Measurement/table: app_log.
- Tags: service, environment, host, severity, route, status_class.
- Fields: severity_number, http_status_code, duration_ms, event_name, message, trace_id, span_id, request_id, observed_timestamp.
- Timestamp: event time ở cuối line protocol.

Line protocol yêu cầu ít nhất một field; field string phải được quote và escape đúng. Không đưa newline thật vào tag/field value. Sắp xếp tag key ổn định trước khi ghi giúp kết quả line protocol nhất quán và có lợi cho write/compression ở các thế hệ TSM.

## 10. Truy vấn log trong InfluxDB 1.x bằng InfluxQL

Ví dụ lấy log ERROR của service checkout trong 15 phút gần nhất:

~~~sql
SELECT
  "message",
  "event_name",
  "trace_id",
  "span_id",
  "request_id",
  "http_status_code",
  "duration_ms"
FROM "observability"."logs_14d"."app_log"
WHERE time >= now() - 15m
  AND "service" = 'checkout'
  AND "environment" = 'prod'
  AND "severity" = 'ERROR'
ORDER BY time DESC
LIMIT 500;
~~~

Để tìm log của một trace:

~~~sql
SELECT
  "message",
  "event_name",
  "trace_id",
  "span_id",
  "request_id",
  "http_status_code",
  "duration_ms"
FROM "observability"."logs_14d"."app_log"
WHERE time >= now() - 30m
  AND "service" = 'checkout'
  AND "trace_id" = '4bf92f3577b34da6a3ce929d0e0e4736'
ORDER BY time ASC;
~~~

Trong InfluxQL, trace_id ở ví dụ này là field string. Field values không được index như tags; query field phải scan các point nằm trong time range đã chọn. Vì vậy, luôn thu hẹp time range và thêm tag filter như service, environment, host hoặc severity trước khi lọc trace ID.

InfluxQL hỗ trợ so sánh field string trong WHERE; string value dùng dấu nháy đơn. Regex cũng có thể dùng cho string field nhưng tốn tài nguyên hơn exact match. Không dùng regex trên message để thay cho full-text search.

## 11. Truy vấn log trong InfluxDB 2.x bằng Flux

Flux trả dữ liệu theo dạng mỗi field nằm ở một dòng với cột _field và _value. Để dựng lại một log record thành một row, dùng pivot() sau khi đã giới hạn time range, measurement, tags và tập field cần thiết.

~~~flux
from(bucket: "application-logs")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "app_log" and
        r.service == "checkout" and
        r.environment == "prod" and
        r.severity == "ERROR"
    )
    |> filter(fn: (r) =>
        r._field == "trace_id" or
        r._field == "span_id" or
        r._field == "request_id" or
        r._field == "message" or
        r._field == "event_name" or
        r._field == "http_status_code" or
        r._field == "duration_ms"
    )
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
    |> filter(fn: (r) =>
        r.trace_id == "4bf92f3577b34da6a3ce929d0e0e4736"
    )
    |> sort(columns: ["_time"], desc: false)
~~~

Các tag nằm trong group key của Flux table và được giữ lại sau pivot. Giới hạn _field trước khi pivot giúp giảm số cột phải dựng. Pivot trên một time range quá rộng hoặc trên mọi field sẽ tốn RAM và CPU; với truy vấn điều tra, hãy thu hẹp thời gian và dimension trước.

Nếu chỉ muốn thống kê lỗi theo service và severity, không cần pivot log record. Có thể lọc field thích hợp và dùng aggregate theo time window; pivot dành cho tình huống cần ghép nhiều field của cùng log point.

## 12. Truy vấn log trong InfluxDB 3 bằng SQL

InfluxDB 3 dùng database/table và SQL. Ví dụ:

~~~sql
SELECT
  time,
  service,
  environment,
  host,
  severity,
  route,
  event_name,
  trace_id,
  span_id,
  request_id,
  http_status_code,
  duration_ms,
  message
FROM app_log
WHERE time >= now() - INTERVAL '15 minutes'
  AND service = 'checkout'
  AND environment = 'prod'
  AND severity = 'ERROR'
  AND trace_id = '4bf92f3577b34da6a3ce929d0e0e4736'
ORDER BY time ASC
LIMIT 500;
~~~

Trong InfluxDB 3, SQL WHERE có thể lọc cả tag lẫn field. Nếu trace ID là field, query vẫn phải đọc dữ liệu theo time/table phù hợp; nếu workload yêu cầu filter trace ID rất thường xuyên, cân nhắc đưa nó thành tag theo đặc tính schema của v3 và benchmark trước khi quyết định. Tag set là một phần primary key và quá nhiều tag vẫn làm khóa phức tạp.

## 13. Chiến lược liên kết trace ID theo phiên bản

| Phiên bản | Cách lưu mặc định khuyến nghị | Cách truy vấn | Đánh đổi |
| --- | --- | --- | --- |
| InfluxDB 1.x | trace_id, span_id, request_id là fields | InfluxQL lọc theo time + tag trước, sau đó field ID | Không làm tăng series cardinality, nhưng field filter không được index |
| InfluxDB 2.x | Giống 1.x với TSM bucket | Flux filter theo time/tag, pivot rồi lọc field ID | Pivot có thể tốn tài nguyên nếu time range rộng |
| InfluxDB 3.x | Có thể dùng field hoặc tag tùy workload | SQL filter theo time, service và trace ID | Cardinality tag không còn cùng chi phí như TSM, nhưng tag set/column layout vẫn cần thiết |

Nếu nhu cầu phổ biến là mở một trace từ log, nên lưu trace_id và span_id trong log backend/trace backend có lookup trực tiếp theo ID. Với InfluxDB 1.x/2.x, không nên đánh đổi RAM/index bằng cách biến mọi trace ID thành tag trên toàn bộ log volume chỉ để tăng tốc một kiểu truy vấn hiếm.

## 14. Liên kết log với metrics và sự kiện

Một quy trình điều tra điển hình:

1. Dashboard cho thấy p95 latency của service checkout tăng trong khoảng 09:10–09:15.
2. Dùng cùng service=checkout, environment=prod, host và route template để lọc log trong cùng time range.
3. Lọc severity ERROR hoặc WARN và tìm các event như payment.gateway.timeout.
4. Lấy trace_id từ log và mở trace tương ứng trong trace backend.
5. Dùng span_id để xác định operation chậm, dependency hoặc database call gây ra lỗi.
6. Dùng request_id để tra cứu thêm ở API gateway hoặc hệ thống nghiệp vụ.

Các dimension cần thống nhất:

| Dimension | Metrics | Logs | Trace |
| --- | --- | --- | --- |
| service | Tag/label | Tag/resource attribute | Resource attribute |
| environment | Tag/label | Tag/resource attribute | Resource attribute |
| host/instance | Tag/label | Tag/resource attribute | Resource attribute |
| route template | Tag/label nếu cardinality ổn định | Tag | Span attribute |
| trace_id | Thường không gắn vào mọi metric do cardinality | Field ở TSM 1.x/2.x; tùy schema ở v3 | Trace ID gốc |
| timestamp | Sample time | Event time | Span start/end time |

Không cần lưu từng request ID vào metric time series để liên kết. Metrics nên tổng hợp theo dimension có cardinality phù hợp; log/trace giữ chi tiết từng request.
## 15. Quản lý log volume, retention và chi phí

### 15.1. Tách dữ liệu log khỏi metrics

Đặt log vào database/bucket riêng để:

- Áp dụng retention ngắn hơn cho log chi tiết.
- Cấp quyền đọc log riêng vì log có thể chứa thông tin nhạy cảm.
- Điều chỉnh write buffer, batch và query budget riêng.
- Tránh log volume làm ảnh hưởng workload metrics quan trọng.

### 15.2. Chọn retention theo mục đích

Ví dụ policy minh họa (không phải giá trị mặc định của InfluxDB):

| Loại dữ liệu | Retention tham khảo | Mục đích |
| --- | --- | --- |
| DEBUG/TRACE | Không ingest ở production hoặc 1–3 ngày | Điều tra ngắn hạn |
| INFO | 3–7 ngày | Vận hành thông thường |
| WARN/ERROR | 14–30 ngày | Phân tích sự cố |
| Audit log bắt buộc | Theo chính sách tuân thủ riêng | Lưu giữ có kiểm soát và quyền truy cập hạn chế |

Không lưu raw logs vô thời hạn trong bucket metrics chỉ vì dung lượng hiện tại còn đủ. Nếu cần lưu lâu, cân nhắc archive/cheap object storage hoặc log backend được thiết kế cho lưu trữ dài hạn.

### 15.3. Giảm log volume tại nguồn

- Không phát DEBUG ở production trừ khi bật tạm theo service/trace.
- Dùng event name ổn định và severity rõ ràng.
- Không ghi lặp cùng một exception ở mọi tầng nếu một record ở boundary đã đủ.
- Lọc health check và access log quá ồn nếu chúng không phục vụ use case.
- Giữ sampling policy nhất quán với trace sampling; nếu trace không được giữ, log không nên giả định luôn có trace viewer tương ứng.

### 15.4. Batch và timestamp precision

Telegraf gom metrics thành batch trước khi ghi. InfluxDB v1 thường khuyến nghị batch khoảng 5.000–10.000 points cho nhiều workload; InfluxDB 3 Core khuyến nghị batch 10.000 line protocol lines hoặc 10 MB, ngưỡng nào đến trước. Đây là điểm bắt đầu để benchmark, không phải con số tối ưu cho mọi log size.

Dùng timestamp precision thô nhất mà nguồn thực sự cung cấp nhưng vẫn phân biệt được event. Với log có nhiều sự kiện trong cùng millisecond, không hạ precision chỉ để giảm payload nếu điều đó làm các point va chạm.

## 16. Độ tin cậy của pipeline và file rotation

### 16.1. Offset và restart

Telegraf tail có thể lưu offset để tiếp tục đọc file sau restart. Chọn saved-or-end hoặc saved-or-beginning theo chính sách ingest. Nếu cần backfill lần đầu, dùng chế độ đọc từ đầu; nếu chỉ thu thập log mới, dùng chế độ bắt đầu ở cuối khi chưa có offset.

Không giả định pipeline file tail là exactly-once. Khi restart, file rotation, output retry hoặc thay đổi offset có thể dẫn tới replay hoặc khoảng trống. Hãy:

- Giữ file log và Telegraf state/offset trên storage ổn định.
- Kiểm tra cơ chế rename/reopen của ứng dụng khi rotate log.
- Đảm bảo user chạy Telegraf có quyền đọc file và thư mục.
- Dùng source timestamp ổn định để replay cùng event không tạo point ở một thời điểm mới.
- Giám sát parser errors, output errors và số dòng chưa được xác nhận.

### 16.2. File rotation

Khi logrotate đổi tên file và tạo file mới, kiểm tra Telegraf tail có theo dõi glob pattern và nhận file mới hay không. Không xóa file cũ trước khi collector đọc xong nếu pipeline không có cơ chế replay khác. Trên Linux, inotify phù hợp; trên Windows, Telegraf tail yêu cầu poll.

### 16.3. Buffer và outage

metric_buffer_limit trong Telegraf giúp hấp thụ gián đoạn output ngắn nhưng là buffer trong bộ nhớ. Nếu InfluxDB ngừng lâu, buffer có thể đầy và metric mới có thể bị drop theo chính sách plugin/agent. Với yêu cầu không mất log, dùng queue hoặc agent/collector có disk-backed buffering, giữ file nguồn đủ lâu để replay và giám sát backlog.

Tracking metrics của tail cho phép plugin biết metric đã được chuyển tới output; điều đó hỗ trợ acknowledgment/offset handling nhưng không biến toàn pipeline thành giao dịch exactly-once. Thiết kế idempotency và replay phải được kiểm tra trong lab.

## 17. Bảo mật và quyền truy cập

- Chạy Telegraf bằng user chỉ có quyền đọc log cần thu thập.
- Không cho Telegraf đọc toàn bộ /var/log nếu chỉ cần một vài file.
- Dùng TLS khi ghi qua network không tin cậy.
- Lưu token/password bằng environment variable hoặc secret store.
- Dùng token/user chỉ có quyền ghi đúng database/bucket.
- Cấp quyền đọc log theo role; log có thể chứa dữ liệu nhạy cảm hơn metrics.
- Redact secret trước khi parse hoặc write; không trông chờ dashboard che nội dung sau khi lưu.
- Giới hạn quyền sửa Telegraf config vì thay đổi parser/tag có thể làm schema thay đổi hàng loạt.

## 18. Troubleshooting

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Không có log mới | Sai file glob, Telegraf không có quyền đọc, service input chưa chạy | Kiểm tra files, permission và Telegraf debug log |
| Telegraf không tạo metric | XPath/GJSON path không khớp JSON thực tế | Kiểm tra một dòng mẫu, path, type conversion và parser error |
| Timestamp lệch nhiều giờ | Timestamp không có timezone hoặc parser dùng timezone sai | Chuẩn hóa UTC, đặt timezone, kiểm tra Go time layout |
| Log xuất hiện trễ | File buffer, output retry, collector lag hoặc clock skew | So sánh event timestamp với observed timestamp |
| Mất log sau restart | Offset/state không bền vững hoặc file đã rotate/xóa | Kiểm tra saved offset, state directory và vòng đời file |
| Log bị lặp | File được đọc lại, retry/replay hoặc ingest lại từ đầu | Kiểm tra offset, source timestamp và chính sách idempotency |
| Nhiều log bị gộp/ghi đè | Cùng measurement, tag set và timestamp | Kiểm tra timestamp precision và point identity |
| Cardinality tăng nhanh ở v1/v2 | trace_id, request_id, raw URL hoặc message bị dùng làm tag | Kiểm tra tag schema; chuyển ID tự do về field |
| Query trace ID chậm ở v1/v2 | Trace ID là field và time range quá rộng | Giới hạn thời gian/service/severity hoặc dùng trace/log backend |
| Flux query nặng | Pivot quá nhiều field hoặc time range quá lớn | Lọc tag/time/field trước pivot, chỉ chọn cột cần |
| InfluxDB từ chối write | Field type conflict, line protocol invalid hoặc auth sai | Kiểm tra Telegraf output error và schema field type |
| Disk log tăng nhanh | Retention dài, INFO/DEBUG volume lớn, message/stacktrace dài | Giảm ingest, đặt retention và archive |
| Log path xuất hiện thành tag | path_tag mặc định được giữ lại | Đặt path_tag = "" hoặc chuẩn hóa path tag có cardinality thấp |

## 19. Lab: thu thập log JSON và mở trace từ log

### Bước 1. Tạo JSON Lines

Tạo file /var/log/myapp/app.jsonl, mỗi dòng là một JSON object theo mẫu ở mục 6. Dùng trace_id và span_id hợp lệ, route template cố định và không ghi token/password.

### Bước 2. Cấu hình Telegraf tail

Thêm inputs.tail và parser xpath_json theo mục 7.3. Chọn saved-or-beginning cho lần thử backfill file mẫu; sau đó đổi về saved-or-end nếu bài lab chỉ muốn nhận log mới.

### Bước 3. Cấu hình output

Chọn đúng một output cho InfluxDB đích:

- InfluxDB 1.x: outputs.influxdb, database và retention policy.
- InfluxDB 2.x: outputs.influxdb_v2, organization và bucket.
- InfluxDB 3.x: Telegraf 1.38+ dùng outputs.influxdb_v3, database.

### Bước 4. Chạy Telegraf và append log

Khởi động Telegraf với config lab và debug log. Append một JSON line mới vào file; xác minh parser không báo lỗi và output nhận được metric. Vì inputs.tail là service input, đừng chỉ dựa vào --test để xác nhận plugin.

### Bước 5. Kiểm tra schema

Xác minh measurement/table app_log có:

- Tags: service, environment, host, severity, route, status_class.
- Fields: message, event_name, trace_id, span_id, request_id, duration_ms, http_status_code và observed timestamp.
- Timestamp: event time UTC.

### Bước 6. Truy vấn log

Chạy query tương ứng với InfluxDB version ở mục 10, 11 hoặc 12. Lọc service, severity và time range trước; sau đó lọc trace ID.

### Bước 7. Liên kết với trace

Copy trace_id từ kết quả log và tìm trong trace viewer. Xác định span tương ứng bằng span_id, sau đó so sánh span duration với duration_ms của log.

### Bước 8. Thử restart và replay

Khởi động lại Telegraf, append thêm một dòng log và xác minh offset tiếp tục đúng. Thử một file rotation trong môi trường lab; quan sát duplicate, missing lines và output retry. Không xóa file nguồn trước khi xác minh collector đã đọc xong.

### Tiêu chí hoàn thành

- Log JSON được parse thành một record có schema ổn định.
- Timestamp event và observed timestamp được phân biệt.
- Telegraf tail đọc được log append mới và tiếp tục sau restart.
- Log có service/environment/host/severity và trace context.
- Truy vấn có thể lọc log theo service và trace ID trong một time range.
- Người học giải thích được point collision và cardinality trade-off.
- Output dùng token/user tối thiểu và retention riêng cho log.

## 20. Checklist trước khi đưa vào production

- [ ] Mỗi log event là một JSON Lines record hoàn chỉnh.
- [ ] Timestamp nguồn dùng UTC và có precision phù hợp.
- [ ] Có observed timestamp để đo ingest delay nếu cần.
- [ ] Severity, service, environment, host và route template dùng giá trị chuẩn.
- [ ] trace_id, span_id lấy từ OpenTelemetry context; request_id có ý nghĩa riêng.
- [ ] Không đưa token, password, cookie hoặc PII không cần thiết vào log.
- [ ] Schema tag/field phù hợp với InfluxDB version.
- [ ] InfluxDB 1.x/2.x không dùng ID ngẫu nhiên làm tag trên toàn bộ log volume.
- [ ] InfluxDB 3 schema được thiết kế theo primary key/tag set, thứ tự cột và độ rộng bảng.
- [ ] Đã kiểm tra timestamp collision khi nhiều log có cùng timestamp và tag set.
- [ ] Telegraf tail theo dõi đúng file glob, offset và file rotation.
- [ ] Parser path và field type đã được kiểm tra bằng log mẫu.
- [ ] path_tag được tắt hoặc chuẩn hóa để tránh tag cardinality tăng do filename.
- [ ] Output plugin đúng InfluxDB version và Telegraf version.
- [ ] Token/user chỉ có quyền ghi đúng database/bucket.
- [ ] Log có retention riêng, volume và query budget được theo dõi.
- [ ] Có cảnh báo parser errors, output errors, backlog và disk usage.
- [ ] Có quy trình replay khi collector hoặc InfluxDB gián đoạn.
- [ ] Dashboard metrics và log dùng chung service/environment/host/route dimensions.
- [ ] Trace ID có thể mở trace tương ứng trong trace backend.

## 21. Câu hỏi tự kiểm tra

1. **Log có cấu trúc khác log tự do ở điểm nào?** Có trường được đặt tên, kiểu dữ liệu và ý nghĩa ổn định.
2. **Timestamp và observed timestamp khác nhau thế nào?** Một mốc là lúc sự kiện xảy ra, mốc kia là lúc collector quan sát log.
3. **request_id có thay thế trace_id không?** Không; request ID là quy ước ứng dụng, trace ID liên kết distributed trace.
4. **span_id dùng để làm gì?** Xác định operation/span cụ thể trong trace.
5. **Vì sao route nên là route template?** Tránh mỗi path ID tạo một tag value mới.
6. **Vì sao trace_id không nên là tag mặc định trong InfluxDB 1.x/2.x?** Mỗi trace ID mới có thể tạo series/index mới và làm cardinality tăng mạnh.
7. **InfluxDB 3 có cùng cardinality penalty như TSM không?** Không; v3 hỗ trợ cardinality lớn, nhưng tag set phức tạp và schema rộng vẫn có chi phí.
8. **Telegraf tail làm gì?** Đọc các dòng mới append vào file và parse thành Telegraf metrics.
9. **Vì sao tài liệu Telegraf khuyến nghị xpath_json cho JSON mới?** Nó hỗ trợ nested documents và arrays linh hoạt hơn.
10. **InfluxDB 2.x ghi log vào đâu?** Bucket qua outputs.influxdb_v2.
11. **Telegraf native output cho InfluxDB 3 yêu cầu version nào?** Telegraf 1.38+ với outputs.influxdb_v3.
12. **Vì sao point có thể bị gộp?** Cùng measurement/table, tag set và timestamp tạo cùng point identity.
13. **Field trace_id có được index trong InfluxDB 1.x không?** Không; field filter phải đọc các điểm trong time range.
14. **Vì sao cần retention riêng cho log?** Log thường có volume lớn và yêu cầu lưu giữ khác metrics.
15. **Telegraf buffer trong memory có bảo đảm không mất log khi outage dài không?** Không; cần replay nguồn hoặc disk-backed queue nếu yêu cầu độ bền cao.

## 22. Tài liệu tham khảo chính thức

- [Telegraf — Tail Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/tail/): file glob, offset, watch method, multiline và tracking metrics.
- [Telegraf — Parse incoming data](https://docs.influxdata.com/telegraf/v1/configure_plugins/input_plugins/parse-data/): chọn parser JSON và cách map input thành metric.
- [Telegraf — XPath JSON input format](https://docs.influxdata.com/telegraf/v1/data_formats/input/xpath_json/): parser JSON được khuyến nghị cho nested document/array, timestamp, tag và field mapping.
- [Telegraf — JSON v2 input format](https://docs.influxdata.com/telegraf/v1/data_formats/input/json_v2/): GJSON path và cấu hình tương thích hiện có.
- [Telegraf — InfluxDB v1 output](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb/): database, retention policy và authentication.
- [Telegraf — InfluxDB v2 output](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/): token, organization và bucket.
- [InfluxDB 3 Core — Configure Telegraf](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/): native outputs.influxdb_v3 từ Telegraf 1.38 và compatibility outputs.
- [InfluxDB 1.x — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/): measurement, tag, field, timestamp và precision.
- [InfluxDB 1.x — Schema design and data layout](https://docs.influxdata.com/influxdb/v1/concepts/schema_and_data_layout/): tag/field, index và series cardinality.
- [InfluxDB 1.x — InfluxQL data exploration](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/): WHERE trên field/tag và timestamp.
- [InfluxDB 2.x — Storage engine](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/): line protocol, WAL, cache và TSM.
- [InfluxDB 2.x — Flux filter fields](https://docs.influxdata.com/influxdb/v2/query-data/flux/query-fields/): filter theo measurement, field và tag.
- [InfluxDB 2.x — Flux pivot](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/pivot/): chuyển field dạng dọc thành cột.
- [InfluxDB 3 Core — Schema design](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/): table, tag/field, primary key, cardinality và column ordering.
- [InfluxDB 3 Core — SQL basic queries](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/): truy vấn theo time, tag và field.
- [OpenTelemetry — Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/): timestamp, observed timestamp, severity, body, resource và trace context.
- [OpenTelemetry — Trace context in non-OTLP log formats](https://opentelemetry.io/docs/specs/otel/compatibility/logging_trace_context/): tên trường trace_id, span_id và trace_flags trong JSON/plain text.

**Kết quả cần nhớ:** Log có cấu trúc giúp truy vấn và liên kết sự cố bằng service, severity, timestamp và trace context. Telegraf tail có thể thu thập JSON Lines, parser chuyển record thành measurement/table với tag và field rõ ràng, rồi output ghi vào InfluxDB theo đúng thế hệ. Hãy giữ schema ổn định, kiểm soát cardinality theo phiên bản, bảo đảm timestamp đủ phân biệt event và dùng trace ID để mở trace tương ứng trong trace backend.
