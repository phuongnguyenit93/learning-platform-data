# transform processor và OpenTelemetry Transformation Language (OTTL)

OpenTelemetry Collector không chỉ nhận rồi chuyển tiếp telemetry. Collector còn có thể chuẩn hóa tên và thuộc tính, loại bỏ dữ liệu nhạy cảm, bổ sung metadata, đổi nội dung log, lọc record và biến đổi dữ liệu trước khi export. Với các nhu cầu này, transform processor sử dụng OpenTelemetry Transformation Language (OTTL) để viết các câu lệnh biến đổi theo từng signal.

OTTL là ngôn ngữ biểu thức dành cho dữ liệu telemetry của OpenTelemetry. Nó cung cấp đường dẫn đến Resource, instrumentation scope, span, metric, datapoint và log record; các hàm như `set`, `delete_key`, `keep_keys` và `replace_pattern`; cùng điều kiện `where` để chỉ áp dụng câu lệnh khi dữ liệu thỏa yêu cầu.

Trong module OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY, transform processor là công cụ xử lý tập trung cho traces, metrics và logs sau khi ứng dụng Java/Spring Boot gửi OTLP đến Collector. Cần viết câu lệnh theo đúng context, hiểu thứ tự processor và kiểm thử tác động lên dữ liệu trước khi triển khai.

## 1. transform processor nằm ở đâu trong pipeline?

Một pipeline Collector gồm receiver, processor và exporter. Transform processor nằm trong chuỗi processor, sau khi receiver tiếp nhận dữ liệu và trước khi exporter gửi dữ liệu đi.

~~~mermaid
flowchart LR
    A["Java / Spring Boot"] --> B["OTLP receiver"]
    B --> C["memory_limiter"]
    C --> D["transform processor"]
    D --> E["batch processor"]
    E --> F["OTLP exporter"]
    F --> G["Backend"]
~~~

Các trường hợp thường dùng transform:

- Chuẩn hóa tên hoặc giá trị attributes.
- Bổ sung thuộc tính từ Resource vào span, metric datapoint hoặc log.
- Loại bỏ key không cần thiết.
- Giữ allowlist attributes.
- Chuẩn hóa severity text.
- Thay thế chuỗi có dữ liệu nhạy cảm trong log body.
- Chuyển đổi cấu trúc telemetry để backend truy vấn thống nhất.

Transform processor không phải receiver hoặc exporter. Nó không tự mở endpoint, không tự gửi OTLP và không thay thế pipeline. Component phải được khai báo trong section `processors` và tham chiếu trong `service.pipelines`.

## 2. OTTL là gì?

OTTL là ngôn ngữ biểu thức dùng để đọc và thay đổi các trường trong telemetry. Một câu lệnh thường có dạng:

~~~text
<function hoặc phép gán> where <điều kiện>
~~~

Ví dụ:

~~~text
set(attributes["deployment.environment"], "production")
  where attributes["deployment.environment"] == nil
~~~

Câu lệnh trên đặt attribute `deployment.environment` thành `production` nếu key chưa có giá trị. Phần `where` là tùy chọn; nếu bỏ điều kiện, câu lệnh áp dụng cho mọi đối tượng thuộc context đang chọn.

OTTL có thể đọc field, so sánh giá trị, gọi function và thay đổi dữ liệu theo kiểu được context hỗ trợ. Cú pháp và tập function có thể mở rộng theo phiên bản Collector. Khi dùng function mới, hãy kiểm tra tài liệu của distribution/version đang triển khai và chạy validate trên chính binary đó.

## 3. Component ID và cấu hình cơ bản

Transform processor có thể được khai báo bằng component ID `transform` hoặc tên riêng như `transform/normalize`.

~~~yaml
processors:
  transform/normalize:
    error_mode: ignore
    trace_statements:
      - context: span
        statements:
          - set(attributes["deployment.environment"], "production")
            where attributes["deployment.environment"] == nil

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, transform/normalize, batch]
      exporters: [otlp]
~~~

Trong ví dụ:

- `transform/normalize` là component ID.
- `trace_statements` chứa các câu lệnh áp dụng cho traces.
- `context: span` chọn từng span làm ngữ cảnh thực thi.
- `statements` là danh sách OTTL statements chạy theo thứ tự.
- Pipeline tham chiếu transform sau memory limiter và trước batch.

Tên component phải khớp chính xác giữa phần khai báo và pipeline. Nếu dùng nhiều transform processor với mục đích khác nhau, đặt tên như `transform/traces`, `transform/log-redaction` hoặc `transform/metrics` để cấu hình dễ đọc.

## 4. Context xác định đối tượng mà câu lệnh thao tác

OTTL sử dụng context để xác định kiểu đối tượng và phạm vi dữ liệu có thể truy cập. Transform processor có các context tương ứng với signal.

| Signal | Context thường dùng | Đối tượng |
|---|---|---|
| Traces | `resource` | Resource của nhóm span |
| Traces | `scope` | Instrumentation scope |
| Traces | `span` | Một span |
| Traces | `spanevent` | Một span event |
| Metrics | `resource` | Resource của nhóm metric |
| Metrics | `scope` | Instrumentation scope |
| Metrics | `metric` | Một metric stream |
| Metrics | `datapoint` | Một metric datapoint |
| Logs | `resource` | Resource của nhóm log |
| Logs | `scope` | Instrumentation scope |
| Logs | `log` | Một log record |

Context không chỉ là nhãn. Nó quyết định đường dẫn nào hợp lệ và một statement được thực thi bao nhiêu lần. Ví dụ, `context: span` chạy trên từng span; `context: datapoint` chạy trên từng datapoint của metric.

Chọn context càng gần đối tượng cần sửa càng tốt. Nếu muốn đổi tên metric stream, dùng metric context; nếu muốn lọc dimensions của từng series, dùng datapoint context. Không dùng span context để sửa log record hoặc datapoint.

## 5. Đường dẫn OTTL và các vùng dữ liệu

Đường dẫn OTTL truy cập các field của đối tượng hiện tại. Với span context, ví dụ:

- `name`: tên span.
- `kind`: loại span.
- `attributes`: map attributes của span.
- `status`: trạng thái span.
- `resource.attributes`: attributes của Resource chứa span.
- `instrumentation_scope.name`: tên scope nếu được context hỗ trợ.

Với metric datapoint, có thể truy cập:

- `attributes`: dimensions của datapoint.
- `value`: giá trị datapoint theo loại metric.
- `resource.attributes`: Resource gắn với metric.
- Các trường thời gian và exemplar mà context hỗ trợ.

Với log context, các đường dẫn thường dùng gồm:

- `body`: nội dung log.
- `severity_text` và `severity_number`: mức độ log.
- `attributes`: thuộc tính của log record.
- `trace_id` và `span_id`: trace context được gắn vào log.
- `resource.attributes`: metadata service/process.

Đường dẫn phải khớp schema và context của OTTL. Một field không tồn tại hoặc sai kiểu có thể gây statement error. Dùng điều kiện kiểm tra nil hoặc kiểu dữ liệu trước khi biến đổi khi dữ liệu đầu vào không đồng nhất.

## 6. Dùng set để thêm hoặc cập nhật giá trị

Hàm `set(target, value)` gán giá trị cho đường dẫn đích. Có thể dùng nó để thêm metadata, chuẩn hóa field hoặc đặt giá trị mặc định.

Ví dụ thêm môi trường cho span nếu chưa có:

~~~yaml
processors:
  transform/environment:
    error_mode: ignore
    trace_statements:
      - context: span
        statements:
          - set(attributes["deployment.environment"],
                resource.attributes["deployment.environment.name"])
            where attributes["deployment.environment"] == nil
              and resource.attributes["deployment.environment.name"] != nil
~~~

Ví dụ thêm service name vào datapoint:

~~~yaml
processors:
  transform/metrics:
    error_mode: ignore
    metric_statements:
      - context: datapoint
        statements:
          - set(attributes["service.name"], resource.attributes["service.name"])
            where attributes["service.name"] == nil
              and resource.attributes["service.name"] != nil
~~~

Việc sao chép Resource attribute vào span hoặc datapoint có thể giúp backend truy vấn thuận tiện, nhưng cũng có thể làm lặp metadata và tăng kích thước payload. Chỉ làm khi backend hoặc quy ước dữ liệu thực sự cần dimension đó.

## 7. Dùng delete_key để loại bỏ attribute

Hàm `delete_key(map, key)` loại bỏ một key khỏi map. Đây là cách trực tiếp để xóa attribute không cần thiết hoặc dữ liệu không được phép export.

Ví dụ loại bỏ email và token khỏi span attributes:

~~~yaml
processors:
  transform/redact-traces:
    error_mode: ignore
    trace_statements:
      - context: span
        statements:
          - delete_key(attributes, "user.email")
          - delete_key(attributes, "access.token")
~~~

Ví dụ loại bỏ dữ liệu nhạy cảm khỏi log attributes:

~~~yaml
processors:
  transform/redact-logs:
    error_mode: ignore
    log_statements:
      - context: log
        statements:
          - delete_key(attributes, "user.email")
          - delete_key(attributes, "http.request.header.authorization")
~~~

Redaction cần được áp dụng trước mọi exporter có thể nhận dữ liệu nhạy cảm. Nếu một receiver fan-out vào nhiều pipeline, mỗi nhánh có thể có processor chain riêng; cần bảo đảm không có nhánh nào gửi bản chưa redaction đến backend không được phép.

Xóa attribute không bảo đảm dữ liệu tương tự không còn trong body, event, resource hoặc một key khác. Hãy rà soát toàn bộ nơi dữ liệu có thể xuất hiện.

## 8. Dùng keep_keys để áp dụng allowlist

Nếu chỉ muốn giữ một số attribute keys, `keep_keys(map, [keys])` giúp loại mọi key ngoài danh sách.

~~~yaml
processors:
  transform/allowlist:
    error_mode: ignore
    trace_statements:
      - context: span
        statements:
          - keep_keys(attributes, [
              "http.request.method",
              "http.route",
              "http.response.status_code",
              "deployment.environment"
            ])
~~~

Allowlist có thể giảm payload và hạn chế attributes có cardinality cao. Tuy nhiên, cần bảo đảm các key phục vụ điều tra lỗi, phân loại operation và truy vấn SLO vẫn còn.

Không dùng allowlist trên span attributes nếu cùng span còn cần các semantic convention khác cho backend. Hãy kiểm thử query và dashboard trước khi áp dụng rộng. Có thể tạo một pipeline riêng cho backend cần tập attributes tối giản.

## 9. Dùng where để biến đổi có điều kiện

Mệnh đề `where` cho phép chỉ chạy statement khi điều kiện đúng. Điều này hữu ích khi dữ liệu đến từ nhiều service hoặc nhiều phiên bản instrumentation.

Ví dụ chỉ đặt route khi key đang thiếu:

~~~yaml
trace_statements:
  - context: span
    statements:
      - set(attributes["http.route"], attributes["url.path"])
        where attributes["http.route"] == nil
          and attributes["url.path"] != nil
~~~

Ví dụ chuẩn hóa severity text:

~~~yaml
log_statements:
  - context: log
    statements:
      - set(severity_text, "WARN")
        where severity_text == "WARNING"
~~~

Điều kiện nên cụ thể và an toàn với nil. Nếu một field có thể thiếu, so sánh hoặc chuyển đổi trực tiếp mà không kiểm tra có thể tạo statement error. Không giả định mọi service đều phát cùng một bộ attributes.

## 10. Thay thế chuỗi và chuẩn hóa dữ liệu

OTTL có các function xử lý chuỗi để chuẩn hóa giá trị. Ví dụ `replace_pattern` có thể thay phần khớp biểu thức chính quy trong một trường string.

Ví dụ che giá trị password trong log body dạng chuỗi:

~~~yaml
processors:
  transform/redact-body:
    error_mode: ignore
    log_statements:
      - context: log
        statements:
          - replace_pattern(body, "password=[^ ]+", "password=[REDACTED]")
~~~

Ví dụ này chỉ phù hợp khi body thực sự là string và định dạng message đã được xác định. Nếu body là map hoặc cấu trúc phức hợp, cần xử lý đúng field con thay vì áp dụng regex lên toàn bộ body.

Các function chuỗi khác có thể hỗ trợ kiểm tra pattern, nối chuỗi, chuyển kiểu chữ hoặc parse nội dung. Tên function, chữ ký và kiểu đầu vào cần được xác minh theo OTTL version đi kèm Collector. Tránh dùng regex quá rộng có thể xóa nhầm dữ liệu cần chẩn đoán.

## 11. Áp dụng transform cho traces

Trace statements thường được dùng để chuẩn hóa span name, attributes, status hoặc span events.

Ví dụ đặt một attribute cho span thuộc service orders:

~~~yaml
processors:
  transform/traces:
    error_mode: ignore
    trace_statements:
      - context: span
        statements:
          - set(attributes["app.component"], "order-service")
            where resource.attributes["service.name"] == "orders-service"
~~~

Có thể xử lý span event bằng context riêng nếu cần chuẩn hóa event name hoặc attributes của event:

~~~yaml
trace_statements:
  - context: spanevent
    statements:
      - delete_key(attributes, "debug.payload")
~~~

Không xóa các thuộc tính cần cho semantic conventions hoặc điều tra lỗi. Đổi span name cũng ảnh hưởng group-by và truy vấn backend; nên dùng tên ổn định, không đưa order ID hoặc request ID vào tên span.

## 12. Áp dụng transform cho metrics

Metric statements có thể thay đổi metadata metric hoặc attributes của datapoint. Cần phân biệt:

- Metric context thay đổi tên, mô tả, đơn vị hoặc metadata của metric stream.
- Datapoint context thay đổi attributes và giá trị của từng điểm dữ liệu theo kiểu được hỗ trợ.

Ví dụ đổi tên một metric stream:

~~~yaml
processors:
  transform/metric-name:
    error_mode: ignore
    metric_statements:
      - context: metric
        statements:
          - set(name, "app.orders.duration")
            where name == "orders.processing.duration"
~~~

Ví dụ loại dimension có cardinality cao khỏi datapoint:

~~~yaml
metric_statements:
  - context: datapoint
    statements:
      - delete_key(attributes, "request.id")
      - delete_key(attributes, "user.id")
~~~

Đổi tên metric cần cập nhật dashboard, alert và recording rule. Xóa dimension làm giảm cardinality nhưng cũng làm mất khả năng phân tích theo dimension đó. Kiểm thử số series và query backend sau khi thay đổi.

Không đổi unit nếu giá trị measurement không được chuyển đổi tương ứng. Đổi metadata unit mà không đổi giá trị sẽ làm sai ý nghĩa số liệu.

## 13. Áp dụng transform cho logs

Log statements có thể chuẩn hóa severity, body và attributes.

Ví dụ:

~~~yaml
processors:
  transform/logs:
    error_mode: ignore
    log_statements:
      - context: log
        statements:
          - set(severity_text, "WARN")
            where severity_text == "WARNING"
          - delete_key(attributes, "session.token")
          - delete_key(attributes, "user.email")
~~~

Nếu log body là string, có thể áp dụng function thay thế pattern để che một phần message. Nếu body là map, nên truy cập đúng key con theo schema thay vì chuyển cả body thành chuỗi.

Trace correlation fields như trace ID và span ID cần được giữ nếu backend dùng chúng để mở trace từ log. Trước khi xóa hoặc đổi tên attributes, xác nhận cách log bridge và Collector gắn correlation vào record.

## 14. error_mode quyết định cách xử lý statement lỗi

Một OTTL statement có thể lỗi do field thiếu, sai kiểu, function không nhận giá trị đầu vào hoặc đường dẫn không hợp lệ. Transform processor có `error_mode` để quyết định hành vi khi gặp lỗi.

Các mode thường gặp:

| Mode | Hành vi khái quát | Khi cân nhắc |
|---|---|---|
| `ignore` | Ghi nhận lỗi theo diagnostic log và tiếp tục xử lý statement tiếp theo | Khi muốn một record không hợp lệ không làm dừng cả pipeline |
| `silent` | Bỏ qua lỗi và tiếp tục mà không ghi log lỗi từng statement | Khi đã có giám sát riêng và tránh log noise |
| `propagate` | Truyền lỗi ra ngoài processor; record/batch có thể bị loại theo đường xử lý lỗi | Khi lỗi biến đổi phải được xem là nghiêm trọng |

Cần kiểm tra hành vi chính xác của mode trong phiên bản Collector đang dùng. `ignore` không có nghĩa statement đã thành công; nó chỉ cho phép pipeline tiếp tục sau lỗi. `propagate` có thể khiến telemetry bị drop, vì vậy phải kiểm thử và có cảnh báo.

Không chọn `silent` chỉ để che lỗi cấu hình. Trong giai đoạn phát triển, log diagnostic hữu ích để phát hiện sai path hoặc sai kiểu dữ liệu.

## 15. Thứ tự transform processor trong pipeline

Thứ tự processor quyết định dữ liệu nào được quan sát và biến đổi ở từng bước.

~~~yaml
service:
  pipelines:
    logs:
      receivers: [otlp]
      processors: [memory_limiter, transform/redact, filter/noise, batch]
      exporters: [otlp]
~~~

Một thứ tự thường dùng:

1. Memory limiter đặt sớm để điều tiết khi Collector chịu áp lực bộ nhớ.
2. Transform redaction loại dữ liệu nhạy cảm trước khi dữ liệu đi đến exporter.
3. Filter loại record không cần thiết theo policy.
4. Batch gom record trước khi export.

Thứ tự thực tế phụ thuộc mục tiêu. Nếu filter dùng một attribute mà transform sẽ xóa, filter phải chạy trước bước xóa đó. Nếu transform bổ sung thuộc tính dùng cho routing, routing phải chạy sau khi thuộc tính đã được tạo.

Không dùng một processor chain chung nếu mỗi destination có yêu cầu redaction khác nhau. Tách pipeline để mọi nhánh export đều nhận đúng chính sách.

## 16. Kết hợp transform với filter và routing

Transform thay đổi nội dung telemetry; filter quyết định record nào được giữ hoặc loại; routing quyết định record đi đến pipeline/đích nào. Ba chức năng có thể phối hợp nhưng không thay thế nhau.

| Nhu cầu | Cơ chế phù hợp |
|---|---|
| Đổi giá trị attribute | Transform |
| Xóa key nhạy cảm | Transform hoặc processor chuyên dụng |
| Loại record theo điều kiện | Filter |
| Gửi record đến nhánh khác nhau | Routing processor/connector phù hợp |
| Gom record thành batch | Batch |
| Giới hạn bộ nhớ | Memory limiter |

Ví dụ, có thể dùng transform để chuẩn hóa `deployment.environment`, sau đó routing theo giá trị đã chuẩn hóa. Nếu routing chạy trước transform, điều kiện có thể không khớp với các service dùng tên attribute khác nhau.

Cần thiết kế rõ hành vi khi record không khớp route, khớp nhiều route hoặc thiếu attribute định tuyến. Đừng giả định đổi tên pipeline sẽ tự phân loại dữ liệu.

## 17. Bảo vệ dữ liệu nhạy cảm

Transform processor có thể hỗ trợ redaction ở tầng Collector, nhưng redaction phải được thiết kế theo toàn bộ đường đi dữ liệu.

Các điểm cần kiểm tra:

- Dữ liệu nhạy cảm có nằm trong span attributes, span events, log body, log attributes hoặc Resource không?
- Mọi pipeline có exporter đều chạy redaction trước khi export không?
- Có đường export trực tiếp từ SDK bỏ qua Collector không?
- Có receiver khác đọc stdout/file chứa bản chưa redaction không?
- Có backend nào nhận bản sao trước khi transform không?
- Có debug exporter hoặc diagnostic log vô tình ghi payload nhạy cảm không?

Xóa một key ở span context không xóa cùng giá trị trong log body hoặc Resource. Với fan-out nhiều pipeline, redaction trong một nhánh không bảo vệ nhánh còn lại. Khi dữ liệu không được phép rời ứng dụng, nên ngăn tạo dữ liệu nhạy cảm ngay tại nguồn và dùng Collector như lớp kiểm soát bổ sung.

## 18. Hiệu năng và kích thước payload

Mỗi statement thêm công việc xử lý cho Collector. Regex phức tạp, parse body lớn, nhiều phép chuyển đổi hoặc nhiều pipeline có thể tăng CPU và memory.

Nên:

- Chỉ biến đổi field cần thiết.
- Tránh regex có thể backtracking quá lớn.
- Không parse JSON body nếu backend không cần các field đó.
- Dùng allowlist để giới hạn attributes khi phù hợp.
- Đặt memory limiter sớm trong pipeline.
- Theo dõi processor error, queue, export latency, CPU và memory.
- Kiểm thử với kích thước payload và throughput gần production.

Batch processor thường đặt sau transform để gom dữ liệu đã xử lý. Nếu transform làm tăng payload đáng kể, cần xem lại batch size và memory budget.

## 19. Kiểm thử OTTL trước production

Một cấu hình transform nên được kiểm tra bằng đúng Collector binary và dữ liệu đại diện.

Quy trình gợi ý:

1. Xác định signal và context mà statement cần xử lý.
2. Tạo dữ liệu mẫu có key tồn tại, key nil, sai kiểu và giá trị biên.
3. Viết statement với điều kiện where phù hợp.
4. Chạy lệnh validate của Collector distribution/version mục tiêu.
5. Dùng debug exporter hoặc môi trường test để xem dữ liệu trước/sau transform.
6. Xác nhận chỉ field dự kiến thay đổi.
7. Xác nhận trace ID, span ID, Resource và semantic attributes cần thiết vẫn còn.
8. Mô phỏng statement error và xác nhận error_mode đúng.
9. Đo CPU/memory với payload thực tế.
10. Kiểm tra từng pipeline và từng destination để bảo đảm không có nhánh bỏ qua redaction.

Ví dụ lệnh validate:

~~~bash
otelcol validate --config=/etc/otelcol/config.yaml
~~~

Tên executable và subcommand có thể khác ở distribution khác; dùng đúng binary trong image triển khai. Validate cấu hình không thay thế kiểm thử logic OTTL trên dữ liệu thực.

## 20. Lỗi thường gặp khi viết OTTL

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Collector không khởi động | Sai cấu trúc YAML hoặc component không có trong binary | Kiểm tra distribution và validate |
| OTTL báo unknown function | Function không có trong phiên bản đang chạy | Kiểm tra OTTL version và tên function |
| Statement lỗi do nil | Không kiểm tra field trước khi dùng | Thêm điều kiện where |
| Attribute không thay đổi | Chọn sai context hoặc sai path | Xác nhận signal/context và field path |
| Chỉ một số service được chuẩn hóa | Instrumentation phát attributes không đồng nhất | Kiểm tra dữ liệu đầu vào và điều kiện |
| Log body không được redaction | Body không phải string hoặc dữ liệu nằm ở key khác | Kiểm tra kiểu body và cấu trúc record |
| Backend thiếu dimensions | keep_keys/delete_key loại key đang được query | So sánh query/dashboard và allowlist |
| Telemetry bị mất | error_mode propagate hoặc filter điều kiện quá rộng | Kiểm tra diagnostic log và policy |
| Dữ liệu nhạy cảm vẫn xuất hiện | Một nhánh pipeline chưa redaction hoặc giá trị nằm ở body/resource | Rà soát mọi signal, context và exporter |
| CPU tăng sau transform | Regex, parsing hoặc số statement quá lớn | Đơn giản hóa và benchmark |

## 21. Checklist thiết kế transform processor

- [ ] Chọn đúng component ID và tham chiếu trong pipeline.
- [ ] Chọn context đúng với signal và đối tượng cần biến đổi.
- [ ] Kiểm tra field path và kiểu dữ liệu trước khi dùng.
- [ ] Dùng where để xử lý trường hợp nil hoặc dữ liệu không đồng nhất.
- [ ] Dùng set/delete_key/keep_keys có chủ đích.
- [ ] Không xóa Resource, scope hoặc semantic attributes cần thiết.
- [ ] Redaction được áp dụng trên mọi đường export.
- [ ] Chọn error_mode phù hợp và giám sát statement errors.
- [ ] Đặt transform đúng vị trí so với filter, routing và batch.
- [ ] Đánh giá CPU, memory và payload size.
- [ ] Validate bằng đúng Collector distribution/version.
- [ ] Kiểm thử dữ liệu trước/sau transform và mọi nhánh pipeline.

## 22. Kết luận

Transform processor kết hợp OTTL cho phép biến đổi traces, metrics và logs tại Collector bằng các câu lệnh có context, đường dẫn, function và điều kiện. Context xác định đối tượng được thao tác; statement mô tả thay đổi; where giới hạn phạm vi áp dụng; error_mode quyết định cách pipeline phản ứng khi câu lệnh lỗi.

Hãy bắt đầu từ mục tiêu dữ liệu rõ ràng, chọn context đúng, kiểm tra nil và kiểu dữ liệu, rồi đặt transform đúng vị trí trong processor chain. Redaction phải bao phủ mọi nhánh export; các thay đổi metric name hoặc attributes cần được kiểm tra với dashboard và alert. Validate bằng đúng Collector version và kiểm thử trên dữ liệu đại diện sẽ giúp OTTL chuẩn hóa telemetry mà không vô tình làm mất thông tin quan trọng hoặc làm hỏng pipeline.
