# Phân biệt ngữ cảnh truy cập span, datapoint và log record trong OTTL

OpenTelemetry Collector có thể biến đổi telemetry trước khi gửi đến backend. Với Transform Processor, các câu lệnh được viết bằng **OpenTelemetry Transformation Language (OTTL)**. OTTL cho phép đọc và cập nhật thuộc tính, đổi tên, lọc hoặc chuẩn hóa dữ liệu theo ngữ cảnh đang xử lý.

Điểm quan trọng là một câu lệnh OTTL luôn thao tác trên một loại đối tượng cụ thể. Trong trace, đối tượng có thể là span hoặc span event; trong metrics, có thể là metric hoặc datapoint; trong logs, là log record. Các đối tượng này có thể cùng có trường tên attributes, nhưng mỗi trường thuộc về một cấp dữ liệu khác nhau.

Bài này giải thích cách chọn context trong OTTL, phân biệt span, datapoint và log record, hiểu mối quan hệ với Resource và Instrumentation Scope, rồi áp dụng vào các pipeline traces, metrics và logs của ứng dụng Java/Spring Boot.

## 1. OTTL context là phạm vi của câu lệnh

OTTL là ngôn ngữ biểu thức dùng trong các Collector components như Transform Processor. Một statement đọc hoặc cập nhật các path của đối tượng mà context hiện tại đại diện.

Context xác định:

- Statement đang chạy trên loại đối tượng nào.
- Một lần thực thi tương ứng với một span, một datapoint hay một log record.
- attributes, name, body hoặc value đang nói đến trường nào.
- Các đối tượng cha như Resource hoặc Instrumentation Scope có thể được truy cập ra sao.

Ví dụ, câu lệnh sau cập nhật attributes của span khi context là span:

~~~yaml
trace_statements:
  - context: span
    statements:
      - set(attributes["app.component"], "checkout")
~~~

Nếu cùng câu lệnh set(attributes["app.component"], "checkout") được đặt trong context datapoint, nó sẽ cập nhật attributes của từng metric datapoint. Câu lệnh có cùng hình thức, nhưng đối tượng được sửa khác nhau.

### 1.1. Context là cấp thực thi, không phải tên signal

Signal cho biết loại telemetry: traces, metrics hoặc logs. Context xác định cấp dữ liệu bên trong signal đó.

| Signal | Context thường dùng | Đối tượng được xử lý |
|---|---|---|
| Traces | span | Một span |
| Traces | spanevent | Một event nằm trong span |
| Metrics | metric | Định nghĩa của một metric |
| Metrics | datapoint | Một điểm dữ liệu của metric |
| Logs | log | Một log record |
| Nhiều signal | resource, scope | Metadata của Resource hoặc Instrumentation Scope |

Một trace chứa nhiều span; một span có thể chứa nhiều events. Một metric có thể chứa nhiều datapoints. Một Resource có thể gắn với nhiều telemetry records được tạo từ cùng một process hoặc service.

Vì vậy, chọn context đúng sẽ quyết định câu lệnh tác động đến một đối tượng hay nhiều đối tượng.

### 1.2. Context trong OTTL khác OpenTelemetry Context của Java

Trong Java API, io.opentelemetry.context.Context giữ execution context như span hiện tại và baggage. Nó giúp truyền trace context qua các lời gọi đồng bộ hoặc bất đồng bộ.

OTTL context là khái niệm của ngôn ngữ biến đổi tại Collector. Nó xác định đối tượng telemetry mà statement đang đọc hoặc cập nhật.

Hai khái niệm cùng dùng từ Context nhưng nằm ở hai giai đoạn khác nhau:

- Java Context giúp nối span và truyền trace context trong lúc ứng dụng chạy.
- OTTL context giúp Collector chọn đúng trường dữ liệu khi xử lý telemetry đã nhận.

Không dùng Context.current() của Java để hiểu cách viết context: span trong Collector YAML.

## 2. Các cấp dữ liệu trong một telemetry record

Trước khi viết OTTL, cần hình dung cấu trúc dữ liệu mà Collector nhận được.

~~~text
Resource
  └── Instrumentation Scope
        ├── Trace
        │    └── Span
        │         └── Span Event
        ├── Metric
        │    └── Data Point
        └── Log Record
~~~

Resource mô tả thực thể tạo telemetry, chẳng hạn service, process, host hoặc container. Instrumentation Scope mô tả thư viện hoặc thành phần instrumentation tạo dữ liệu. Các signal records nằm dưới hai lớp metadata này.

Mỗi context có những path riêng, nhưng một số path có thể truy cập thông tin của đối tượng cha. Ví dụ, trong context span, statement có thể đọc resource.attributes để lấy metadata của service gắn với span đó.

### 2.1. Resource

Resource mô tả nơi telemetry được tạo ra. Những thuộc tính thường gặp:

- service.name
- service.namespace
- service.version
- deployment.environment.name
- host.name
- cloud.region
- k8s.namespace.name

Resource attributes thường được chia sẻ bởi nhiều span, metric datapoints và log records thuộc cùng Resource. Nếu sửa Resource, thay đổi có thể ảnh hưởng đến cách nhận diện cả nhóm telemetry đó.

Không đặt request ID, user ID hoặc message ID làm Resource attribute. Những giá trị thay đổi theo từng request thuộc về span, datapoint hoặc log record tương ứng, nếu thực sự cần ghi nhận.

### 2.2. Instrumentation Scope

Instrumentation Scope nhận diện thư viện hoặc component tạo telemetry, thường có tên và phiên bản. Ví dụ, một thư viện có thể phát metric với scope com.example.checkout.metrics, version 2.1.0.

Scope giúp phân biệt dữ liệu được tạo bởi các instrumentation libraries khác nhau trong cùng một process. Nó không đồng nghĩa với Resource: Resource trả lời “telemetry đến từ service/host nào?”, còn Scope trả lời “thư viện instrumentation nào tạo ra telemetry?”.

### 2.3. Signal record

Sau Resource và Scope, từng signal có đối tượng riêng:

- Span mô tả một thao tác có thời gian bắt đầu và kết thúc.
- Datapoint chứa giá trị metric tại một thời điểm hoặc trong một khoảng thời gian.
- Log record chứa một sự kiện log, gồm body, severity, timestamp, attributes và có thể có trace correlation.

Các đối tượng này có schema riêng. Không thể giả định mọi field của span cũng tồn tại trong datapoint hoặc log record.

## 3. Span context: xử lý một span

Context span dùng trong trace_statements. Một statement ở context này được thực thi cho từng span trong trace data.

Một span thường có các trường:

| Path trong context span | Ý nghĩa |
|---|---|
| name | Tên thao tác |
| kind | SpanKind như INTERNAL, SERVER, CLIENT |
| trace_id | Trace ID |
| span_id | Span ID |
| parent_span_id | Span ID của parent |
| status.code | Mã trạng thái span |
| status.message | Mô tả trạng thái span |
| attributes | Attributes riêng của span |
| start_time | Thời điểm bắt đầu |
| end_time | Thời điểm kết thúc |
| events | Các span events |
| links | Các liên kết đến span context khác |

Ví dụ thêm nhãn cho span thuộc checkout:

~~~yaml
processors:
  transform/trace:
    error_mode: ignore
    trace_statements:
      - context: span
        statements:
          - set(attributes["app.component"], "checkout") where name == "checkout.place-order"
          - set(attributes["app.telemetry.source"], "collector")
~~~

Ở đây:

- name là tên span hiện tại.
- attributes là map attributes của span hiện tại.
- where giới hạn statement đầu tiên cho span có tên phù hợp.
- Statement thứ hai chạy trên mọi span đi qua context này.

Nếu mục tiêu chỉ là đánh dấu một loại span, hãy dùng điều kiện where. Không thêm cùng một nhãn vào mọi span nếu backend không cần nó.

### 3.1. Không nhầm span attributes với Resource attributes

Trong context span, hai path dưới đây có phạm vi khác nhau:

~~~text
attributes["app.operation"]         -> span attributes
resource.attributes["service.name"] -> Resource attributes
~~~

Ví dụ, thêm một attribute vào span:

~~~yaml
trace_statements:
  - context: span
    statements:
      - set(attributes["app.layer"], "business")
~~~

Còn khi cần chuẩn hóa metadata của service, phải xác định rõ đang sửa Resource. Việc sửa Resource có phạm vi rộng hơn và ảnh hưởng đến các records cùng Resource; không dùng nó thay cho attribute riêng của span.

### 3.2. Truy cập span event

Span event là một sự kiện xảy ra bên trong span, ví dụ exception hoặc một mốc nghiệp vụ. Context spanevent chạy trên từng event, thay vì chạy trên span cha.

~~~yaml
trace_statements:
  - context: spanevent
    statements:
      - set(attributes["event.pipeline"], "collector")
~~~

Trong context này, name, time và attributes thuộc về event hiện tại. Nếu dùng context span, attributes lại là attributes của span. Hãy chọn spanevent khi muốn biến đổi event cụ thể.

### 3.3. Khi nào nên dùng span context?

Dùng context span khi cần:

- Chuẩn hóa span name hoặc span attributes.
- Bổ sung metadata để tìm kiếm trace.
- Xóa thuộc tính nhạy cảm khỏi span.
- Điều chỉnh status hoặc các trường span được OTTL hỗ trợ.
- Lọc hoặc điều kiện hóa thao tác theo span name, kind hoặc attributes.

Không dùng span context để thay đổi metric value hoặc log body. Những trường đó thuộc context khác.

## 4. Metric context: metadata của metric

Metric context đại diện cho đối tượng metric, không phải từng datapoint. Nó thích hợp khi cần thay đổi metadata chung của metric như tên, mô tả hoặc đơn vị.

Các path thường gặp trong metric context:

| Path | Ý nghĩa |
|---|---|
| name | Tên metric |
| description | Mô tả metric |
| unit | Đơn vị |
| type | Loại metric như Gauge, Sum, Histogram |
| aggregation_temporality | Temporality đối với loại metric có hỗ trợ |
| is_monotonic | Metric Sum có đơn điệu hay không |

Ví dụ cập nhật mô tả metric:

~~~yaml
metric_statements:
  - context: metric
    statements:
      - set(description, "HTTP request duration measured by the service") where name == "http.server.request.duration"
~~~

Statement này chạy một lần cho mỗi metric được duyệt trong context, và thay đổi metadata của metric có tên phù hợp.

### 4.1. Metric context không phải datapoint context

Một metric có thể chứa nhiều datapoints. Metric context xử lý metadata của metric; datapoint context xử lý giá trị và attributes của từng điểm dữ liệu.

~~~text
Metric: http.server.request.duration
  Unit: s
  Type: Histogram
  ├── Datapoint A: route=/orders, value/count/buckets...
  ├── Datapoint B: route=/payments, value/count/buckets...
  └── Datapoint C: route=/inventory, value/count/buckets...
~~~

Nếu đổi description hoặc unit, thay đổi đó áp dụng cho metric. Nếu thêm attribute route cho datapoint, chỉ datapoint tương ứng được cập nhật.

Không dùng metric context để đặt nhãn cho từng route hoặc từng instance nếu mục tiêu là phân loại từng datapoint.

## 5. Datapoint context: xử lý từng điểm dữ liệu

Context datapoint chạy trên từng metric datapoint. Đây là nơi phù hợp để đọc hoặc cập nhật attributes gắn với một điểm dữ liệu, hoặc truy cập giá trị đo.

Các path phổ biến gồm:

| Path trong context datapoint | Ý nghĩa |
|---|---|
| attributes | Attributes của datapoint |
| start_time | Thời điểm bắt đầu của điểm dữ liệu dạng cumulative hoặc delta |
| time | Thời điểm của datapoint |
| value | Giá trị số của datapoint với loại metric tương ứng |
| flags | Flags của datapoint |
| exemplars | Exemplars nếu datapoint hỗ trợ |

Các trường giá trị cụ thể phụ thuộc loại metric. Histogram datapoint có cấu trúc count, sum, bounds và bucket counts; exponential histogram có cấu trúc bucket riêng. Không giả định mọi datapoint đều có một scalar value.

Ví dụ thêm thuộc tính cho datapoint của metric HTTP:

~~~yaml
metric_statements:
  - context: datapoint
    statements:
      - set(attributes["telemetry.pipeline"], "collector") where metric.name == "http.server.request.duration"
~~~

Trong ví dụ:

- Context là datapoint, nên attributes là attributes của datapoint.
- metric.name truy cập tên metric chứa datapoint hiện tại.
- Điều kiện where chỉ áp dụng thay đổi cho datapoints thuộc metric được chọn.

### 5.1. Một metric có thể có nhiều datapoints

Giả sử metric http.server.request.duration có một datapoint cho mỗi route hoặc nhóm thuộc tính. Khi context là datapoint, statement được đánh giá cho từng điểm dữ liệu. Nếu metric có 100 datapoints, cùng một statement có thể được thực hiện 100 lần.

Đây là khác biệt quan trọng khi:

- Bổ sung attribute cho từng datapoint.
- Lọc datapoints dựa trên attribute.
- Chuẩn hóa giá trị theo từng điểm.
- Xóa dimension không cần thiết khỏi datapoint.

Nếu mục tiêu chỉ là đổi tên hoặc mô tả metric, dùng context metric thay vì lặp thao tác trên từng datapoint.

### 5.2. Không đưa định danh duy nhất vào datapoint attributes

Datapoint attributes thường trở thành metric dimensions ở backend. Mỗi tổ hợp attribute có thể tạo một time series riêng. Nếu thêm trace_id, span_id, request_id, user.id hoặc message ID, số lượng time series có thể tăng nhanh.

Dùng dimensions có tập giá trị giới hạn như deployment.environment.name, http.request.method hoặc loại kết quả đã chuẩn hóa. Dùng trace và log để điều tra từng request cụ thể.

## 6. Log context: xử lý một log record

Context log đại diện cho một log record. Một log record thường có:

| Path trong context log | Ý nghĩa |
|---|---|
| body | Nội dung chính của log |
| severity_text | Severity dạng text |
| severity_number | Severity dạng số |
| time | Thời điểm sự kiện xảy ra |
| observed_time | Thời điểm Collector hoặc hệ thống quan sát nhận thấy record |
| attributes | Attributes của log record |
| trace_id | Trace ID liên kết nếu có |
| span_id | Span ID liên kết nếu có |
| event_name | Tên sự kiện nếu có |
| flags | Flags của log record |

Ví dụ chuẩn hóa một attribute cho logs:

~~~yaml
log_statements:
  - context: log
    statements:
      - set(attributes["log.pipeline"], "application")
      - set(attributes["log.severity"], severity_text)
~~~

Trong context này, severity_text và body thuộc log record hiện tại. attributes là map attributes của log, không phải attributes của span có liên quan đến log đó.

### 6.1. Body và attributes là hai phần khác nhau

Body thường chứa message hoặc payload log. Attributes chứa metadata dạng key-value để phân loại và truy vấn.

Ví dụ:

~~~json
{
  "severity_text": "ERROR",
  "body": "Payment authorization failed",
  "attributes": {
    "logger.name": "com.example.PaymentService",
    "payment.provider": "acquirer-a"
  },
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7"
}
~~~

Nếu cần xóa một field như user.email, đó là thao tác trên attributes. Nếu email nằm trong body, xóa attribute không xử lý được nội dung body. Cần xác định định dạng body và dùng phép biến đổi phù hợp, hoặc tránh ghi dữ liệu nhạy cảm ngay từ ứng dụng.

### 6.2. Trace ID trong log không biến log thành span

Log record có thể mang trace_id và span_id để backend liên kết log với trace. Các trường này là correlation metadata của log record.

Chúng không có nghĩa OTTL đang chạy trong span context. Khi context là log, các trường trace_id và span_id thuộc log record hiện tại. Khi context là span, chúng thuộc span hiện tại.

## 7. Bảng so sánh span, datapoint và log record

Ba context thường được dùng nhất trong bài học có các điểm khác nhau:

| Đặc điểm | span | datapoint | log |
|---|---|---|---|
| Signal | Traces | Metrics | Logs |
| Một lần xử lý | Một span | Một điểm dữ liệu | Một log record |
| Trường nhận diện chính | name, trace_id, span_id | metric.name, time, value hoặc cấu trúc histogram | body, severity_text, time |
| Map attributes | Span attributes | Datapoint attributes | Log record attributes |
| Dữ liệu thời gian | Start/end time | Datapoint time và start time | time và observed_time |
| Quan hệ trace | Chính là một phần của trace | Có thể liên quan đến exemplar, không phải span | Có thể liên kết qua trace_id/span_id |
| Mục đích biến đổi | Chuẩn hóa và lọc span | Chuẩn hóa dimensions và datapoint | Chuẩn hóa body, severity và log attributes |

Ví dụ cùng một key attributes["environment"]:

- Trong span, nó là span attribute.
- Trong datapoint, nó là metric dimension của datapoint.
- Trong log, nó là log attribute.

Tên key giống nhau không làm ba trường này trở thành một dữ liệu dùng chung. Chúng thuộc các record và pipeline khác nhau.

## 8. Dùng context tường minh trong Transform Processor

Transform Processor cho phép chia statement theo signal và chỉ định context cho từng nhóm. Ví dụ sau minh họa một processor xử lý cả traces, metrics và logs:

~~~yaml
processors:
  transform/normalize:
    error_mode: ignore

    trace_statements:
      - context: span
        statements:
          - set(attributes["app.component"], "checkout") where name == "checkout.place-order"
          - delete_key(attributes, "user.email")

    metric_statements:
      - context: metric
        statements:
          - set(description, "HTTP request duration in seconds") where name == "http.server.request.duration"

      - context: datapoint
        statements:
          - set(attributes["telemetry.pipeline"], "collector") where metric.name == "http.server.request.duration"

    log_statements:
      - context: log
        statements:
          - set(attributes["log.pipeline"], "application")
          - delete_key(attributes, "user.email")
~~~

Đây là ví dụ minh họa cấu trúc OTTL. Các path và function phải được hỗ trợ bởi phiên bản Collector và context tương ứng đang triển khai.

### 8.1. Nối processor vào đúng pipeline

Khai báo processor chưa đủ. Phải thêm nó vào service.pipelines của signal cần biến đổi:

~~~yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, transform/normalize, batch]
      exporters: [otlp/traces]

    metrics:
      receivers: [otlp]
      processors: [memory_limiter, transform/normalize, batch]
      exporters: [otlphttp/metrics]

    logs:
      receivers: [otlp]
      processors: [memory_limiter, transform/normalize, batch]
      exporters: [otlphttp/logs]
~~~

Processor được gọi theo thứ tự khai báo trong pipeline. Trong ví dụ, memory limiter chạy trước, transform xử lý dữ liệu, batch gom dữ liệu rồi exporter gửi đến backend.

Nếu transform/normalize không được tham chiếu trong pipeline, các statement của nó không chạy trên signal đó.

### 8.2. Chỉ đưa processor vào signal cần xử lý

Một transform processor có thể khai báo statement cho nhiều signal. Tuy vậy, không bắt buộc phải gắn cùng processor vào cả ba pipeline. Nếu chỉ cần redaction logs, có thể tạo một processor riêng cho logs và chỉ tham chiếu ở pipeline logs.

Tách processor theo mục tiêu giúp cấu hình dễ đọc, giảm nguy cơ thay đổi ngoài ý muốn và thuận tiện khi kiểm thử.

## 9. Context inference và lý do nên khai báo rõ context

OTTL có thể suy luận context từ cấu trúc path trong những trường hợp đủ rõ. Tuy nhiên, nhiều signal cùng có các tên field như attributes, name hoặc timestamp. Khi biểu thức không chỉ rõ cấp dữ liệu, người đọc khó biết statement đang tác động lên đối tượng nào; khả năng suy luận cũng phụ thuộc context block và phiên bản component.

Ví dụ, attributes["team"] có thể xuất hiện trong span, datapoint và log record. Chỉ nhìn path này sẽ không thể xác định mục tiêu nếu context chưa được xác định.

Cách viết rõ ràng:

~~~yaml
trace_statements:
  - context: span
    statements:
      - set(attributes["team"], "checkout")

metric_statements:
  - context: datapoint
    statements:
      - set(attributes["team"], "checkout")

log_statements:
  - context: log
    statements:
      - set(attributes["team"], "checkout")
~~~

Ba statement trên có cùng nội dung gán nhưng tác động lên ba loại record khác nhau.

### 9.1. Khi nào context inference hữu ích?

Context inference có thể làm cấu hình ngắn hơn khi path chỉ ra duy nhất một loại đối tượng trong block hiện tại. Nhưng khi viết cấu hình dùng chung hoặc có nhiều field tên giống nhau, explicit context làm ý định dễ review hơn.

Không dựa vào inference để giải quyết một biểu thức có nhiều cách diễn giải. Hãy chỉ định context và kiểm tra cấu hình bằng đúng phiên bản Collector.

### 9.2. Đọc statement như một câu hoàn chỉnh

Khi review OTTL, hãy xác định theo thứ tự:

1. Signal block là trace_statements, metric_statements hay log_statements?
2. Context là span, datapoint, metric, log hay một context khác?
3. Path không có prefix đang thuộc đối tượng hiện tại nào?
4. Path có prefix như resource hoặc metric đang truy cập đối tượng cha nào?
5. Điều kiện where giới hạn những record nào?
6. Statement thay đổi trường nào và ảnh hưởng đến bao nhiêu record?

Cách đọc này giúp phát hiện việc sửa nhầm cấp attributes hoặc dùng nhầm context.

## 10. Tránh nhầm Resource, Scope và record attributes

Một trong các lỗi thường gặp là đưa mọi metadata vào attributes của record hiện tại. Trên thực tế, Resource, Scope và record attributes phục vụ những mục đích khác nhau.

| Cấp dữ liệu | Ví dụ | Phạm vi |
|---|---|---|
| Resource attributes | service.name, host.name | Nhóm telemetry được tạo bởi một Resource |
| Scope attributes | Tên/version instrumentation library | Nhóm telemetry được tạo bởi một Scope |
| Span attributes | checkout.channel, payment.method | Một span |
| Datapoint attributes | http.route, region | Một datapoint |
| Log attributes | logger.name, error.code | Một log record |

Nếu service.name đã có ở Resource, không cần sao chép nó vào mọi span hoặc datapoint trừ khi có lý do tương thích rõ ràng. Sao chép metadata chung vào từng datapoint có thể tăng kích thước và làm tăng số chiều của metrics.

Ngược lại, không đặt http.route ở Resource vì route thay đổi theo request. Chọn đúng cấp dữ liệu giúp backend lọc theo service, thao tác, metric dimension hoặc log event một cách nhất quán.

## 11. Redaction và lọc theo đúng context

Khi loại bỏ dữ liệu nhạy cảm, phải xác định field đang nằm ở đâu.

Ví dụ xóa một span attribute:

~~~yaml
trace_statements:
  - context: span
    statements:
      - delete_key(attributes, "user.email")
~~~

Xóa một datapoint attribute:

~~~yaml
metric_statements:
  - context: datapoint
    statements:
      - delete_key(attributes, "customer.id")
~~~

Xóa một log attribute:

~~~yaml
log_statements:
  - context: log
    statements:
      - delete_key(attributes, "user.email")
~~~

Các câu lệnh trên chỉ xóa key khỏi map attributes của context tương ứng. Nếu dữ liệu nhạy cảm nằm trong Resource, Scope, span event hoặc log body, cần xử lý đúng cấp đó. Redaction một field không tự động quét toàn bộ telemetry record.

### 11.1. Redaction phải diễn ra trước exporter

Đặt transform processor trước exporter để dữ liệu đã được làm sạch trước khi rời Collector. Nếu một pipeline fan-out đến nhiều backend, redaction nên diễn ra trước các exporter chung để không có nhánh nào nhận dữ liệu thô.

Không coi Collector là lớp bảo vệ duy nhất. Ứng dụng nên tránh phát secret hoặc dữ liệu cá nhân ngay từ đầu; Collector xử lý thêm theo chính sách dữ liệu của hệ thống.

### 11.2. Cẩn trọng với log body

Log body có thể là string, map hoặc kiểu AnyValue khác. Không áp dụng một phép thay thế chuỗi cho mọi body mà chưa kiểm tra kiểu dữ liệu. Nếu body chứa JSON, cần parse và xử lý đúng cấu trúc, hoặc dùng chính sách lọc phù hợp. Khi không thể xác định an toàn field nhạy cảm, nên ngăn log đó được xuất theo chính sách đã định.

## 12. Lỗi thường gặp khi chọn OTTL context

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Span không có attribute mới | Statement chạy trong context khác hoặc processor không nằm trong trace pipeline | Kiểm tra trace_statements, context và pipeline |
| Metric có attribute ở sai cấp | Dùng context metric thay vì datapoint | Dùng datapoint context cho từng điểm dữ liệu |
| Tất cả datapoints bị đổi metadata metric | Dùng sai context khi sửa name, description hoặc unit | Dùng metric context |
| Log body không đổi sau khi xóa attribute | Dữ liệu nằm trong body, không phải attributes | Xử lý body theo kiểu dữ liệu thực tế |
| Resource bị thay đổi ngoài dự kiến | Sửa resource.attributes thay vì record attributes | Kiểm tra path và phạm vi Resource |
| OTTL báo path không hợp lệ | Field không tồn tại trong context hoặc phiên bản đang dùng | Kiểm tra OTTL context/path reference của phiên bản |
| Statement không chạy | Processor chưa được nối vào pipeline | Kiểm tra service.pipelines |
| Cấu hình khó review | Dựa vào context inference với path chung như attributes | Khai báo context tường minh |
| Metric cardinality tăng nhanh | Thêm ID duy nhất vào datapoint attributes | Loại bỏ ID và dùng trace/log để điều tra |
| Dữ liệu nhạy cảm vẫn xuất hiện | Redaction chỉ xử lý một loại context hoặc một vị trí | Kiểm tra span, datapoint, log, event, Resource và body |

Khi một statement không cho kết quả như mong đợi, kiểm tra từ ngoài vào trong: signal pipeline, context, path, điều kiện where, kiểu dữ liệu và cuối cùng là thứ tự processor.

## 13. Kiểm thử OTTL theo từng context

Không nên chỉ xác nhận Collector khởi động thành công. Cấu hình có thể hợp lệ nhưng statement không khớp record nào hoặc sửa nhầm cấp dữ liệu.

Một bộ test nên có dữ liệu đầu vào riêng cho từng signal:

- Trace có nhiều span, trong đó chỉ một span khớp điều kiện.
- Metric có một metric và nhiều datapoints với attributes khác nhau.
- Logs có nhiều severity và body/attributes khác nhau.
- Resource có service.name và Scope có tên instrumentation.
- Log có trace correlation để xác nhận OTTL không nhầm log context với span context.

### 13.1. Kiểm thử span context

Gửi trace có span tên checkout.place-order. Xác nhận span đó có app.component=checkout, span khác không khớp điều kiện không bị thay đổi và user.email bị xóa khỏi đúng span attribute map.

### 13.2. Kiểm thử datapoint context

Gửi một metric có nhiều datapoints. Xác nhận từng datapoint được duyệt độc lập, chỉ datapoints thuộc metric được chọn có attribute mới và giá trị metric không bị thay đổi ngoài chủ đích.

### 13.3. Kiểm thử log context

Gửi log có body, severity và attributes. Xác nhận OTTL thêm metadata vào log attributes, giữ nguyên body nếu không có statement xử lý body và xóa đúng key được yêu cầu.

### 13.4. Kiểm thử Resource và Scope

Xác nhận Resource attributes và Instrumentation Scope không bị thay đổi khi statement chỉ định cập nhật record attributes. Nếu có statement sửa Resource hoặc Scope, kiểm tra phạm vi ảnh hưởng đến các records cùng metadata đó.

## 14. Checklist chọn context trước khi viết OTTL

- [ ] Xác định signal đang xử lý: traces, metrics hay logs.
- [ ] Xác định record cần sửa: span, span event, metric, datapoint hay log record.
- [ ] Dùng span cho thuộc tính của span.
- [ ] Dùng spanevent cho thuộc tính của span event.
- [ ] Dùng metric cho tên, mô tả, đơn vị và metadata metric.
- [ ] Dùng datapoint cho attributes và giá trị của từng điểm dữ liệu.
- [ ] Dùng log cho body, severity, time, observed_time và attributes của log record.
- [ ] Phân biệt Resource attributes với record attributes.
- [ ] Phân biệt Instrumentation Scope với Resource.
- [ ] Dùng explicit context khi path có thể mơ hồ.
- [ ] Xem xét điều kiện where để giới hạn đúng record.
- [ ] Kiểm tra thứ tự processor và vị trí redaction trước exporter.
- [ ] Tránh thêm ID duy nhất vào datapoint attributes.
- [ ] Kiểm thử từng context bằng telemetry đại diện.
- [ ] Xác minh schema và OTTL paths theo phiên bản Collector đang triển khai.

## Kết luận

OTTL context xác định đối tượng mà mỗi statement của Collector đang thao tác. span xử lý từng span, datapoint xử lý từng điểm dữ liệu của metric, còn log xử lý từng log record; metric xử lý metadata chung của metric và spanevent xử lý từng span event. Dù các đối tượng cùng có field attributes, chúng thuộc các cấp dữ liệu khác nhau. Chọn context tường minh, phân biệt Resource và Instrumentation Scope, rồi kiểm thử trên từng signal sẽ giúp cấu hình OTTL biến đổi đúng record, giữ nguyên ý nghĩa telemetry và tránh làm tăng cardinality ngoài dự kiến.
