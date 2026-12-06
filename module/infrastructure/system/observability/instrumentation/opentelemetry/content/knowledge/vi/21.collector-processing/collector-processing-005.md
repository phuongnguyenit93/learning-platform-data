# filter processor và quy tắc loại dữ liệu

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích cách filter processor đánh giá điều kiện OTTL trong OpenTelemetry Collector.
- Phân biệt loại span, span event, metric, metric datapoint và log record.
- Viết điều kiện lọc theo tên, attributes, trạng thái và mức độ log.
- Hiểu cách kết hợp nhiều điều kiện bằng OR và AND.
- Chọn error_mode phù hợp khi biểu thức lọc gặp lỗi.
- Đặt filter đúng vị trí trong pipeline traces, metrics và logs.
- Phân biệt filter với attributes processor, transform processor và tail sampling.
- Đánh giá nguy cơ mất dữ liệu, cardinality, trace không đầy đủ và sai lệch metric.
- Kiểm thử điều kiện lọc bằng telemetry đại diện trước khi triển khai.

## 1. filter processor dùng để làm gì?

OpenTelemetry Collector nhận telemetry từ ứng dụng Java/Spring Boot rồi chuyển qua các processor trước khi export. Trong số đó, filter processor dùng điều kiện để loại bỏ telemetry không cần gửi tiếp đến các processor phía sau hoặc backend.

Một số tình huống thường gặp:

- Loại span của health check thành công có tần suất rất cao.
- Loại metric không cần lưu ở backend.
- Loại datapoint thuộc môi trường thử nghiệm.
- Loại log có mức độ thấp khi hệ thống chỉ cần giữ cảnh báo và lỗi.
- Loại span event hoặc log record theo quy tắc vận hành.

Filter là quyết định loại dữ liệu. Khi điều kiện khớp, đối tượng telemetry tương ứng bị loại khỏi pipeline. Processor không sửa đối tượng đó thành một phiên bản rút gọn và cũng không chuyển nó sang một nhánh khác.

~~~text
OTLP receiver
     |
     v
memory_limiter
     |
     v
resource / transform
     |
     v
filter processor
     |
     +---- điều kiện khớp ----> loại telemetry
     |
     +---- không khớp --------> processor tiếp theo
                                      |
                                      v
                                    batch
                                      |
                                      v
                                   exporter
~~~

Filter giúp giảm lượng dữ liệu, chi phí lưu trữ và tải xử lý. Tuy nhiên, điều kiện quá rộng có thể loại mất bằng chứng cần cho điều tra sự cố. Vì vậy, cần xác định chính xác đối tượng bị loại và kiểm tra tác động trước khi áp dụng.

## 2. Filter dùng OpenTelemetry Transformation Language

Filter processor sử dụng OpenTelemetry Transformation Language (OTTL) để biểu diễn điều kiện. OTTL cho phép truy cập các trường của telemetry theo context tương ứng và đánh giá biểu thức logic.

Ví dụ loại span có route /health:

~~~yaml
processors:
  filter/drop_health:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health"'
~~~

Trong cấu hình:

- filter/drop_health là component ID của processor.
- error_mode xác định cách xử lý lỗi khi đánh giá biểu thức.
- traces.span áp dụng điều kiện cho từng span.
- Biểu thức OTTL truy cập span attribute http.route.
- Khi điều kiện đúng, span đó bị loại khỏi pipeline.

Tên component và các context OTTL cần được hỗ trợ bởi distribution Collector đang chạy. Filter processor thường đến từ Collector Contrib; một bản Collector tối giản có thể không chứa component này. Hãy kiểm tra thành phần được đóng gói và phiên bản trước khi triển khai cấu hình.

## 3. Các context lọc theo tín hiệu

Filter có context khác nhau cho traces, metrics và logs. Chọn đúng context để điều kiện áp dụng ở đúng cấp dữ liệu.

| Tín hiệu | Context thường dùng | Đối tượng có thể bị loại |
|---|---|---|
| Traces | traces.span | Một span |
| Traces | traces.spanevent | Một span event |
| Metrics | metrics.metric | Một metric cùng các datapoint của nó |
| Metrics | metrics.datapoint | Một datapoint |
| Logs | logs.log_record | Một log record |

Một số phiên bản processor hỗ trợ thêm context ở cấp resource hoặc instrumentation scope. Cú pháp và phạm vi chính xác phụ thuộc phiên bản. Bài học này tập trung vào các context phổ biến ở cấp span, event, metric, datapoint và log record.

Không nhầm metric với datapoint: loại metric có thể loại toàn bộ metric, còn điều kiện datapoint chỉ loại các datapoint khớp. Tương tự, loại một span event không đồng nghĩa loại span chứa event đó.

## 4. Loại span theo thuộc tính

Span có thể chứa tên thao tác, kind, status, attributes và thông tin thời gian. Filter có thể dựa vào các trường đó để loại span không cần thiết.

Ví dụ loại span health check:

~~~yaml
processors:
  filter/drop_health:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health"'
~~~

Ví dụ chỉ loại health check thành công:

~~~yaml
processors:
  filter/drop_successful_health:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health" and attributes["http.response.status_code"] != nil and attributes["http.response.status_code"] < 400'
~~~

Điều kiện thứ hai chỉ khớp khi cả route là /health và status code nhỏ hơn 400. Health check thất bại vẫn được giữ lại để hỗ trợ điều tra.

Tên thuộc tính HTTP phụ thuộc semantic conventions và phiên bản instrumentation. Nếu ứng dụng dùng route attribute khác hoặc chưa ghi status code, điều kiện có thể không khớp. Hãy xem span thực tế trong môi trường kiểm thử trước khi viết rule.

### 4.1. Dùng tên span và span kind

Có thể lọc theo tên span hoặc kind khi ngữ nghĩa của tên và kind đã ổn định:

~~~yaml
processors:
  filter/drop_internal_poll:
    error_mode: ignore
    traces:
      span:
        - 'name == "internal.scheduler.poll"'
        - 'kind == SPAN_KIND_INTERNAL and name == "cache.refresh"'
~~~

Trong ví dụ, điều kiện đầu tiên loại span có tên chính xác internal.scheduler.poll. Điều kiện thứ hai loại span có kind INTERNAL và tên cache.refresh.

Tên span nên ổn định, không chứa ID động. Nếu tên được tạo theo từng request, rule chính xác sẽ khó duy trì và có thể bỏ sót dữ liệu.

### 4.2. Loại span theo trạng thái

Có thể dùng trạng thái span để giữ lại lỗi và loại một nhóm thao tác không cần thiết. Tuy nhiên, không nên loại mọi span thành công chỉ vì muốn giảm lượng dữ liệu: trace có thể cần các span thành công để giải thích dependency, latency và thứ tự thực thi.

Nếu mục tiêu là giữ trace có lỗi, hãy cân nhắc tail sampling ở cấp trace thay vì filter từng span. Tail sampling có thể quyết định giữ hoặc loại toàn bộ trace dựa trên trạng thái của các span đã nhận. Filter theo span có thể làm trace còn lại thiếu một phần quan hệ.

## 5. Loại span event

Span event là sự kiện gắn với vòng đời của một span, ví dụ một exception event hoặc sự kiện cache miss. Filter context traces.spanevent có thể loại event mà vẫn giữ span chứa event.

Ví dụ loại event chẩn đoán quá chi tiết:

~~~yaml
processors:
  filter/drop_verbose_event:
    error_mode: ignore
    traces:
      spanevent:
        - 'name == "cache.lookup.detail"'
~~~

Điều kiện này loại event có tên cache.lookup.detail, không loại span. Nếu event là bằng chứng quan trọng như exception hoặc retry, không nên xóa chỉ vì nó làm tăng kích thước trace.

Trước khi loại event, cần xem:

- Event có chứa thông tin lỗi hoặc nguyên nhân retry không?
- Backend có dùng event đó cho điều tra hay cảnh báo không?
- Event có bị ghi trùng ở log hoặc span khác không?
- Có thể giảm dữ liệu ngay tại instrumentation thay vì xóa ở Collector không?

## 6. Loại metric hoặc metric datapoint

Filter hỗ trợ lọc ở hai cấp:

- metrics.metric: loại toàn bộ metric có tên hoặc thuộc tính metric khớp điều kiện.
- metrics.datapoint: loại datapoint khớp điều kiện trong metric.

Ví dụ loại metric không cần export:

~~~yaml
processors:
  filter/drop_unused_metric:
    error_mode: ignore
    metrics:
      metric:
        - 'name == "app.debug.internal.counter"'
~~~

Ví dụ loại datapoint thuộc một region thử nghiệm:

~~~yaml
processors:
  filter/drop_test_region:
    error_mode: ignore
    metrics:
      datapoint:
        - 'attributes["region"] == "test-lab"'
~~~

Điều kiện metric được đánh giá ở cấp metric; điều kiện datapoint được đánh giá ở cấp từng datapoint. Hãy chọn cấp phù hợp để tránh loại dữ liệu rộng hơn mong muốn.

### 6.1. Tác động đến aggregation

Loại datapoint có thể làm thay đổi kết quả quan sát. Ví dụ, nếu Histogram có datapoint cho một số route và filter loại một route, count, sum hoặc bucket counts còn lại không còn đại diện cho toàn bộ request ban đầu.

Không coi filter datapoint là cách ẩn một dimension khỏi dashboard. Nếu muốn bỏ một attribute nhưng giữ measurement, dùng processor sửa attributes phù hợp. Nếu muốn loại riêng một metric series, xác định chính xác điều kiện và đánh giá ảnh hưởng đến aggregation.

### 6.2. Metric name và attribute cần ổn định

Metric name và attributes có thể thay đổi theo phiên bản instrumentation hoặc semantic conventions. Không nên xây rule dựa trên một tên metric nội bộ chưa được cam kết ổn định nếu có lựa chọn dựa trên convention chuẩn.

Trước khi lọc, kiểm tra:

- Metric type và unit.
- Resource attributes và datapoint attributes.
- Temporality và aggregation.
- Số lượng series bị ảnh hưởng.
- Dashboard, alert hoặc SLO nào đang dùng metric đó.

## 7. Loại log record theo mức độ

Filter context logs.log_record có thể loại log record theo severity, body hoặc attributes.

Ví dụ chỉ giữ log từ WARN trở lên bằng cách loại mức thấp hơn WARN:

~~~yaml
processors:
  filter/drop_below_warn:
    error_mode: ignore
    logs:
      log_record:
        - 'severity_number < SEVERITY_NUMBER_WARN'
~~~

OpenTelemetry severity number là thang số có nhóm mức độ. WARN bắt đầu ở dải 13–16, ERROR ở dải 17–20 và FATAL ở dải 21–24. Điều kiện trên loại các mức thấp hơn WARN và giữ WARN, ERROR, FATAL.

Không phải mọi log record đều có severity_number. Khi field thiếu hoặc không được ánh xạ đúng từ logging framework, điều kiện có thể không cho kết quả mong muốn. Hãy kiểm tra log record thực tế và cách bridge logging chuyển severity.

Ví dụ lọc log theo logger attribute:

~~~yaml
processors:
  filter/drop_noisy_logger:
    error_mode: ignore
    logs:
      log_record:
        - 'attributes["logger.name"] == "com.example.health.Poller"'
~~~

Chỉ dùng logger name hoặc body làm điều kiện khi giá trị ổn định và được kiểm soát. Không viết điều kiện dựa trên chuỗi message động nếu có thể dùng severity, logger hoặc thuộc tính có cấu trúc.

## 8. Kết hợp điều kiện OR và AND

Trong cùng một danh sách context, mỗi biểu thức là một điều kiện độc lập. Filter loại telemetry nếu một trong các điều kiện đó khớp. Nói cách khác, nhiều biểu thức trong danh sách được kết hợp theo OR.

Ví dụ:

~~~yaml
processors:
  filter/drop_noise:
    error_mode: ignore
    traces:
      span:
        - 'name == "internal.scheduler.poll"'
        - 'attributes["http.route"] == "/health"'
~~~

Span bị loại nếu tên là internal.scheduler.poll hoặc route là /health.

Nếu cần nhiều điều kiện cùng đúng, đặt chúng trong một biểu thức với toán tử and:

~~~yaml
processors:
  filter/drop_only_success_health:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health" and attributes["http.response.status_code"] != nil and attributes["http.response.status_code"] < 400'
~~~

Ở đây, cả hai vế phải đúng thì span mới bị loại.

Có thể dùng or, and và dấu ngoặc để biểu diễn logic rõ ràng:

~~~yaml
processors:
  filter/drop_low_value:
    error_mode: ignore
    traces:
      span:
        - '(attributes["http.route"] == "/health" or attributes["http.route"] == "/ready") and attributes["http.response.status_code"] != nil and attributes["http.response.status_code"] < 400'
~~~

Đọc điều kiện như một quy tắc nghiệp vụ trước khi đưa vào YAML. Khi biểu thức dài, tách thành các điều kiện nhỏ hoặc thêm chú thích trong cấu hình để người vận hành dễ kiểm tra.

## 9. Xử lý thuộc tính không tồn tại và dữ liệu không đồng nhất

Không phải mọi span, datapoint hoặc log record đều có cùng attributes. Một route có thể không có trên span nội bộ; status code có thể không tồn tại nếu request chưa nhận response; logger name có thể vắng mặt ở log được tạo từ một nguồn khác.

Điều kiện lọc cần tính đến field có thể thiếu. Có thể kiểm tra sự tồn tại trước khi so sánh:

~~~yaml
processors:
  filter/drop_health_success:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] != nil and attributes["http.route"] == "/health" and attributes["http.response.status_code"] != nil and attributes["http.response.status_code"] < 400'
~~~

Kiểu dữ liệu cũng quan trọng. Nếu status code được ghi thành chuỗi thay vì số nguyên, phép so sánh số có thể lỗi hoặc không khớp. Hãy xác nhận kiểu dữ liệu theo instrumentation và semantic conventions.

Không dùng giá trị mặc định tùy tiện để biến field thiếu thành giá trị có thể bị loại. Ví dụ, coi status code thiếu là 200 có thể vô tình loại span của request chưa hoàn tất hoặc lỗi trước khi có response.

## 10. error_mode khi biểu thức lọc gặp lỗi

Filter dùng OTTL để đánh giá điều kiện. Một biểu thức có thể lỗi vì sai cú pháp, kiểu dữ liệu không phù hợp hoặc field/context không được hỗ trợ. error_mode quyết định cách processor xử lý lỗi đánh giá.

Các chế độ thường gặp:

| Chế độ | Hành vi tổng quát |
|---|---|
| ignore | Bỏ qua lỗi đánh giá và tiếp tục xử lý theo quy tắc của processor |
| silent | Bỏ qua lỗi mà không ghi log lỗi đánh giá |
| propagate | Trả lỗi về thành phần gọi; dữ liệu của lần xử lý có thể bị loại theo semantics của pipeline |

Hành vi chi tiết và giá trị mặc định cần được kiểm tra theo phiên bản filter processor. Hãy khai báo error_mode tường minh để người đọc không phải suy luận từ mặc định.

### 10.1. Chọn error_mode có chủ đích

ignore có thể phù hợp khi một field tùy chọn không tồn tại và ưu tiên giữ telemetry nếu không đánh giá được điều kiện. Tuy nhiên, nếu điều kiện được dùng để loại dữ liệu nhạy cảm, bỏ qua lỗi có thể khiến dữ liệu tiếp tục đi đến exporter.

silent giảm log lặp khi lỗi đã được kiểm soát, nhưng có thể làm khó phát hiện biểu thức sai. Chỉ dùng khi có cách giám sát khác.

propagate có thể khiến batch hoặc request bị lỗi khi điều kiện không đánh giá được. Nó hữu ích khi lỗi biểu thức phải được phát hiện sớm, nhưng cần hiểu tác động đến receiver, retry và mất dữ liệu.

Filter không nên là lớp bảo vệ duy nhất cho dữ liệu bí mật. Nếu yêu cầu là xóa trường nhạy cảm, hãy dùng redaction/attributes processor hoặc transform với chính sách fail-safe, rồi kiểm tra payload trước export.

## 11. Thứ tự filter trong pipeline

Filter thường được đặt sau các processor tạo hoặc chuẩn hóa attributes mà điều kiện lọc cần đọc, và trước batch/exporter.

Ví dụ:

~~~yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
    spike_limit_mib: 256

  resource/environment:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert

  filter/drop_health:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health"'

  batch:
    timeout: 5s
    send_batch_size: 1024

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, resource/environment, filter/drop_health, batch]
      exporters: [otlp/backend]
~~~

Trong ví dụ, filter chỉ chạy sau khi memory limiter kiểm soát áp lực bộ nhớ và resource processor bổ sung environment. Nếu điều kiện lọc dùng resource attribute vừa thêm, thứ tự này là cần thiết.

Không có một thứ tự cố định cho mọi pipeline. Hãy đặt filter theo dependency dữ liệu:

- Trước filter: các bước tạo field mà điều kiện cần.
- Sau filter: các bước chỉ cần chạy với dữ liệu còn lại.
- Trước exporter: mọi bước loại bỏ dữ liệu không được gửi.
- Trước batch thường là lựa chọn dễ hiểu để lọc trước khi gom.

## 12. Filter và tail sampling giải quyết hai bài toán khác nhau

Filter đánh giá từng đối tượng trong context được chọn, ví dụ từng span hoặc log record. Tail sampling đánh giá trace sau khi Collector đã gom các span theo trace ID trong khoảng chờ.

| Tiêu chí | Filter processor | Tail sampling processor |
|---|---|---|
| Đơn vị quyết định | Span, event, metric, datapoint hoặc log record | Toàn bộ trace |
| Cơ sở quyết định | Điều kiện OTTL | Policy trên trace đã nhận |
| Ví dụ | Loại span health check | Giữ trace có lỗi hoặc latency cao |
| Tác động | Có thể làm trace còn thiếu span | Giữ hoặc loại trace theo policy |
| Bộ nhớ | Phụ thuộc batch và dữ liệu xử lý | Cần giữ trace trong thời gian quyết định |

Nếu muốn loại các span health check đã biết, filter có thể phù hợp. Nếu muốn giữ toàn bộ trace khi có một span lỗi và loại trace không có lỗi, tail sampling thường đúng mục tiêu hơn.

### 12.1. Không loại span cần cho quyết định tail sampling

Nếu filter loại span chứa status ERROR trước khi tail sampler đánh giá, policy giữ trace lỗi có thể không còn nhìn thấy lỗi. Tương tự, nếu filter loại span gốc hoặc span client quan trọng, trace được giữ vẫn có thể thiếu thông tin.

Hãy đặt filter trước tail sampling chỉ khi chắc chắn dữ liệu bị loại không cần cho policy và không cần cho việc đọc trace. Nếu policy cần đánh giá thuộc tính từ span, phải bảo đảm thuộc tính đó còn tồn tại tại thời điểm sampler ra quyết định.

Trong Collector phân tán, tất cả span của cùng trace phải được định tuyến đến cùng tail-sampling instance. Filter không thể khắc phục việc span của một trace bị chia sang nhiều Collector.

## 13. Filter không thay thế redaction

Filter loại cả đối tượng telemetry khi điều kiện khớp. Nó không xóa riêng một attribute khỏi đối tượng còn lại.

Ví dụ, nếu span chứa user.email và cần giữ span nhưng bỏ email, filter không phải công cụ phù hợp. Dùng attributes processor:

~~~yaml
processors:
  attributes/redact:
    actions:
      - key: user.email
        action: delete
      - key: http.request.header.authorization
        action: delete
~~~

Pipeline:

~~~yaml
processors: [memory_limiter, attributes/redact, batch]
~~~

Với dữ liệu nhạy cảm nằm trong body hoặc cấu trúc lồng nhau, cần dùng transform hoặc chính sách lọc ở nguồn theo đúng cấu trúc dữ liệu. Không giả định attributes processor xóa được mọi trường trong body.

Hãy xác định mục tiêu trước khi chọn processor:

- Không muốn gửi cả record: dùng filter.
- Muốn giữ record nhưng xóa một attribute: dùng attributes hoặc transform.
- Muốn đổi tên hoặc chuẩn hóa giá trị: dùng attributes hoặc transform.
- Muốn quyết định giữ cả trace dựa trên trạng thái của nhiều span: dùng tail sampling.

## 14. Filter và sampling ở SDK

SDK head sampling quyết định trace ngay khi span được tạo. Collector filter hoạt động sau khi telemetry đã được gửi đến Collector. Hai bước này ở hai vị trí khác nhau và có thể ảnh hưởng lẫn nhau.

Ví dụ, SDK head sampler loại trace trước khi export thì Collector không nhận được span để filter. Ngược lại, nếu SDK gửi trace nhưng filter loại một span, trace backend sẽ nhận trace thiếu span đó.

Không dùng filter như cách thay thế sampling khi mục tiêu là giảm tỷ lệ trace trên toàn hệ thống. Filter theo span có thể tạo trace không đầy đủ và không giữ được quan hệ cần thiết. Hãy chọn:

- Head sampling khi muốn quyết định sớm tại SDK.
- Tail sampling khi cần quyết định dựa trên toàn trace ở Collector.
- Filter khi cần loại một loại span/event/record cụ thể theo điều kiện.

## 15. Các quy tắc loại dữ liệu cần thận trọng

Một rule có vẻ đơn giản vẫn có thể gây tác động rộng:

| Rule | Rủi ro | Cách giảm rủi ro |
|---|---|---|
| Loại mọi span có status không phải ERROR | Trace chỉ còn span lỗi và mất ngữ cảnh gọi | Giữ toàn trace bằng tail sampling nếu cần |
| Loại mọi request 2xx | Mất baseline latency và dependency thành công | Chỉ loại endpoint nhiễu cụ thể nếu có lý do |
| Loại metric theo tên gần giống | Có thể loại metric mới hoặc metric có semantics khác | Dùng tên chính xác và kiểm tra metric inventory |
| Loại datapoint theo region | Làm sai tổng số liệu hoặc SLO | Đánh giá aggregation và dashboard phụ thuộc |
| Loại log dưới WARN | Mất thông tin điều tra ở mức INFO | Giữ log thấp hơn ở nguồn hoặc backend khác nếu cần |
| Loại mọi span thiếu route | Có thể xóa span nội bộ không có route | Kết hợp kind hoặc instrumentation scope |
| Dùng điều kiện body chứa chuỗi | Message thay đổi theo ngôn ngữ hoặc phiên bản | Ưu tiên attributes có cấu trúc |

Không loại telemetry chỉ để dashboard trông gọn. Cần có lý do rõ về chi phí, nhiễu hoặc chính sách dữ liệu, đồng thời biết dữ liệu nào sẽ không còn để điều tra.

## 16. Ví dụ pipeline cho traces, metrics và logs

Ví dụ dưới đây dùng các filter riêng theo từng tín hiệu:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
    spike_limit_mib: 256

  filter/drop_health:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health"'

  filter/drop_debug_metrics:
    error_mode: ignore
    metrics:
      metric:
        - 'name == "app.debug.internal.counter"'

  filter/drop_below_warn:
    error_mode: ignore
    logs:
      log_record:
        - 'severity_number < SEVERITY_NUMBER_WARN'

  batch:
    timeout: 5s
    send_batch_size: 1024

exporters:
  otlp/backend:
    endpoint: backend.example:4317
    tls:
      insecure: false

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, filter/drop_health, batch]
      exporters: [otlp/backend]

    metrics:
      receivers: [otlp]
      processors: [memory_limiter, filter/drop_debug_metrics, batch]
      exporters: [otlp/backend]

    logs:
      receivers: [otlp]
      processors: [memory_limiter, filter/drop_below_warn, batch]
      exporters: [otlp/backend]
~~~

Đây là cấu hình minh họa. Cần xác nhận filter processor và các context OTTL có trong bản Collector đang dùng, đồng thời cấu hình TLS thật cho backend. Trước khi áp dụng rule log severity, xác minh logs từ Java/Spring Boot có severity_number đúng như mong đợi.

Không dùng cùng một filter instance trong nhiều pipeline nếu cấu hình context hoặc hành vi không phù hợp với tín hiệu. Tạo processor instance riêng giúp thể hiện rõ rule và phạm vi áp dụng.

## 17. Kiểm thử rule trước khi triển khai

Một rule lọc nên được kiểm tra trên tập telemetry đại diện, bao gồm cả trường hợp khớp và không khớp.

Checklist kiểm thử:

1. Xác định chính xác loại đối tượng: span, event, metric, datapoint hay log record.
2. Thu thập mẫu có đủ attributes, status, severity và resource.
3. Kiểm tra kiểu dữ liệu của từng field được dùng trong biểu thức.
4. Kiểm tra field thiếu, field null và giá trị bất thường.
5. Kiểm tra OR/AND bằng các trường hợp chỉ khớp một vế và khớp nhiều vế.
6. Kiểm tra error_mode khi biểu thức gặp lỗi.
7. So sánh số lượng telemetry trước và sau filter.
8. Xem trace sau lọc có còn đầy đủ span cần thiết không.
9. Xác minh metric aggregation và dashboard không bị sai lệch ngoài dự kiến.
10. Kiểm tra log lỗi vẫn còn đủ cho điều tra.
11. Chạy Collector validate/config check bằng binary đúng phiên bản.
12. Rollout giới hạn trước, theo dõi dropped telemetry và rollback nếu rule khớp quá rộng.

Một test tốt cần kiểm tra cả dữ liệu bị loại lẫn dữ liệu được giữ. Chỉ xác nhận một span health check đã biến mất là chưa đủ; cần chắc chắn span lỗi, span nghiệp vụ và trace liên quan vẫn còn.

## 18. Theo dõi tác động của filter

Sau khi triển khai, theo dõi:

- Số lượng telemetry nhận vào Collector.
- Số lượng spans, datapoints và log records bị loại.
- Số lượng telemetry được export.
- Lỗi đánh giá OTTL.
- Tỷ lệ trace còn thiếu span hoặc không thể nối.
- Thay đổi trong metric count, sum, bucket và time series.
- Thay đổi log volume theo severity.
- Tác động đến CPU, memory và exporter throughput.

Tên metric nội bộ của Collector có thể thay đổi theo phiên bản và distribution. Hãy bật telemetry nội bộ, kiểm tra tên thực tế và xây dashboard theo bản triển khai. Không hard-code một tên metric processor từ phiên bản khác mà chưa xác minh.

Nếu filter dùng để giảm chi phí, so sánh chi phí trước và sau cùng với khả năng điều tra còn lại. Giảm telemetry nhưng làm mất trace của lỗi quan trọng có thể khiến tổng chi phí vận hành tăng lên.

## 19. Chẩn đoán lỗi filter

| Biểu hiện | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Collector không khởi động | Filter component không có trong distribution hoặc sai cấu hình | Kiểm tra bản build và schema của component |
| Không có dữ liệu nào bị loại | Sai context, field hoặc kiểu dữ liệu | Xem telemetry mẫu và kiểm tra biểu thức |
| Dữ liệu bị loại quá nhiều | Điều kiện rộng hoặc OR không được hiểu đúng | Tách điều kiện, kiểm tra từng vế |
| Span health check vẫn xuất hiện | Route attribute khác hoặc chưa được ghi | Kiểm tra span thực tế và instrumentation |
| Span lỗi bị mất | Rule lọc theo route/status khớp cả lỗi | Thêm điều kiện status hoặc thu hẹp rule |
| Trace còn span con nhưng thiếu root | Filter loại span gốc | Điều chỉnh rule hoặc dùng tail sampling ở cấp trace |
| Metrics tổng thấp bất thường | Filter loại datapoint hoặc metric quá rộng | Kiểm tra phạm vi metric/datapoint và aggregation |
| Logs chỉ còn rất ít | Severity mapping khác kỳ vọng | Kiểm tra severity_number từ logging bridge |
| Lỗi OTTL xuất hiện liên tục | Kiểu dữ liệu sai hoặc field không tương thích | Sửa biểu thức và kiểm tra error_mode |
| Dữ liệu nhạy cảm vẫn còn | Filter không phải redaction hoặc rule không khớp | Dùng attributes/transform processor và xác minh payload |

Khi điều tra, phân biệt ba trường hợp: filter không được gọi, filter được gọi nhưng điều kiện không khớp, hoặc điều kiện lỗi và được xử lý theo error_mode. Ba tình huống cần cách sửa khác nhau.

## 20. Nguyên tắc áp dụng cho ứng dụng Java/Spring Boot

Filter nên được dùng cho quy tắc loại dữ liệu có chủ đích, có thể kiểm thử và có phạm vi rõ. Với traces, xác định muốn loại span hay event; với metrics, xác định muốn loại toàn metric hay datapoint; với logs, xác định record nào không còn giá trị vận hành. Viết điều kiện OTTL theo đúng context và kiểu dữ liệu.

Đặt filter sau những processor tạo hoặc chuẩn hóa attributes mà điều kiện cần đọc, nhưng trước batch và exporter. Nếu dùng tail sampling, không loại trước các span cần cho policy hoặc cho việc đọc trace. Nếu yêu cầu là xóa một trường nhạy cảm mà vẫn giữ record, dùng attributes hoặc transform processor thay vì filter.

Khai báo error_mode tường minh, kiểm thử field thiếu và kiểu dữ liệu, so sánh số lượng trước/sau lọc và theo dõi tác động sau rollout. Filter là một phần của chính sách dữ liệu: mọi rule cần có lý do, chủ sở hữu và cách kiểm tra để tránh làm mất bằng chứng quan trọng trong quá trình chẩn đoán.

## Tài liệu tham khảo

- [OpenTelemetry Collector — Filter Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/filterprocessor)
- [OpenTelemetry Transformation Language (OTTL)](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/pkg/ottl)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Collector — Architecture](https://opentelemetry.io/docs/collector/architecture/)
- [OpenTelemetry Trace SDK — Sampling](https://opentelemetry.io/docs/specs/otel/trace/sdk/#sampling)

## Kết luận

Filter processor dùng OTTL để loại span, span event, metric, datapoint hoặc log record theo điều kiện. Các điều kiện trong cùng danh sách được kết hợp theo OR; dùng AND trong một biểu thức khi nhiều vế phải cùng đúng. Hãy chọn đúng context, kiểm tra kiểu dữ liệu và field có thể thiếu, khai báo error_mode tường minh và đặt filter theo dependency của pipeline. Filter loại đối tượng telemetry, còn attributes/transform processor sửa nội dung và tail sampling quyết định ở cấp trace. Kiểm thử dữ liệu được giữ lẫn dữ liệu bị loại trước khi rollout để bảo toàn thông tin cần cho quan sát và điều tra.
