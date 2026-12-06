# Chuẩn hóa tên, thuộc tính và mức độ theo chính sách

Một hệ thống Java/Spring Boot có thể gồm nhiều dịch vụ, nhiều nhóm phát triển và nhiều phiên bản thư viện instrumentation. Cùng một ý nghĩa có thể được ghi bằng các tên khác nhau: một dịch vụ phát HTTP method thành http.method, dịch vụ khác dùng http.request.method; một ứng dụng ghi level ERR, ứng dụng khác ghi ERROR; một số nguồn đính kèm deployment.environment, nguồn khác dùng deployment.environment.name. Khi dữ liệu đến backend, dashboard và alert phải hiểu tất cả biến thể này, khiến truy vấn phức tạp và dễ bỏ sót.

OpenTelemetry Collector có thể chuẩn hóa telemetry trước khi export. Resource processor cập nhật thuộc tính mô tả nguồn phát; attributes processor thêm, sửa, xóa hoặc hash thuộc tính trên telemetry; transform processor dùng OTTL để thay đổi cấu trúc và giá trị; filter processor loại dữ liệu không cần thiết. Các processor này giúp áp dụng chính sách tập trung cho traces, metrics và logs mà không phải sửa ngay tất cả ứng dụng.

Trong module **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, chuẩn hóa ở Collector giúp các dịch vụ Java/Spring Boot dùng chung semantic conventions, thống nhất mức độ log và giảm rủi ro dữ liệu nhạy cảm. Chính sách cần có phiên bản, được kiểm thử và áp dụng theo đúng ranh giới dữ liệu để tránh làm mất thông tin cần cho điều tra.

## 1. Chuẩn hóa nhằm giải quyết vấn đề gì?

Chuẩn hóa làm cho cùng một ý nghĩa được biểu diễn nhất quán trên nhiều nguồn telemetry. Các mục tiêu thường gặp:

- Thống nhất tên attributes theo semantic conventions.
- Thống nhất tên Resource attributes như service, namespace, version và environment.
- Chuẩn hóa giá trị enum như HTTP method, outcome, region hoặc log severity.
- Giữ kiểu dữ liệu nhất quán để backend truy vấn và tổng hợp đúng.
- Loại bỏ dữ liệu nhạy cảm hoặc thuộc tính không được phép xuất.
- Giảm cardinality bằng cách loại các định danh duy nhất khỏi metric dimensions.
- Đảm bảo dashboard và alert dùng cùng một hợp đồng dữ liệu.

Chuẩn hóa không có nghĩa là đổi mọi tên thành một quy tắc tự nghĩ. Với thuộc tính HTTP, RPC, database và log, ưu tiên semantic conventions của OpenTelemetry. Với thuộc tính riêng của ứng dụng, dùng namespace rõ ràng như app.*, payment.* hoặc business.*.

## 2. Xác định đúng lớp dữ liệu cần chuẩn hóa

OpenTelemetry phân biệt Resource, instrumentation scope, signal record và attributes của từng record. Đặt thuộc tính vào đúng lớp giúp dữ liệu không bị hiểu sai.

| Lớp | Mô tả | Ví dụ |
|---|---|---|
| Resource | Tiến trình hoặc thực thể phát telemetry | service.name, service.version, deployment.environment.name |
| Instrumentation scope | Thư viện hoặc instrumentation tạo dữ liệu | scope name và version |
| Span attributes | Thuộc tính của một thao tác trong trace | http.request.method, http.route, error.type |
| Metric attributes | Chiều phân tích của data point | http.request.method, http.response.status_code |
| Log attributes | Trường có cấu trúc của một log record | payment.provider, exception.type |
| Log severity | Mức độ chuẩn hóa của log record | severity_text, severity_number |

Ví dụ, service.name=orders-api là Resource attribute vì nó mô tả nguồn phát của nhiều spans, metrics và logs. http.route=/orders/{orderId} là thuộc tính của request/span hoặc metric data point. Không đặt route vào Resource vì mỗi request có thể có route khác nhau.

## 3. Xây dựng chính sách chuẩn hóa trước khi cấu hình

Trước khi viết processor, hãy lập bảng mapping gồm tên cũ, tên chuẩn, kiểu dữ liệu, signal áp dụng và cách xử lý khi hai tên cùng tồn tại.

| Nguồn cũ | Tên chuẩn đề xuất | Kiểu | Phạm vi |
|---|---|---|---|
| http.method | http.request.method | string | Span/metric/log nếu có |
| http.status_code | http.response.status_code | integer | Span/metric/log nếu có |
| deployment.environment | deployment.environment.name | string | Resource |
| error.kind | error.type | string | Span/log |
| app.outcome | app.operation.outcome | string enum | Span/metric/log |
| level=ERR | severity_text=ERROR và severity number tương ứng | severity | Log |

Không thực hiện mapping chỉ dựa trên tên gần giống. Xác nhận semantics, kiểu dữ liệu và đơn vị có tương đương hay không. Ví dụ một thuộc tính duration có thể đang là milliseconds, trong khi metric chuẩn cần seconds; đổi tên mà không đổi giá trị sẽ làm dashboard sai.

Chính sách cũng cần định nghĩa:

1. Nguồn nào là authoritative khi cả tên cũ và tên mới đều tồn tại.
2. Có giữ tên cũ trong giai đoạn migration hay xóa ngay.
3. Xử lý giá trị không hợp lệ hoặc không nhận diện được.
4. Thuộc tính nào được phép xuất ra ngoài.
5. Tín hiệu nào được áp dụng: traces, metrics, logs hay tất cả.
6. Cách kiểm thử và thời điểm gỡ mapping tương thích ngược.

## 4. Processor nào dùng cho từng loại chuẩn hóa?

| Processor | Công việc chính | Ví dụ sử dụng |
|---|---|---|
| resource | Thêm, sửa hoặc xóa Resource attributes | Chuẩn hóa environment và namespace |
| attributes | Thao tác trên attributes của span, log hoặc metric data point theo cấu hình | Xóa token, hash định danh được phép, thêm nhãn cố định |
| transform | Biến đổi telemetry bằng OTTL | Đổi tên key, đổi giá trị, đổi metric name, ánh xạ severity |
| filter | Loại span, metric hoặc log record theo điều kiện | Bỏ debug logs hoặc metric không được phép |
| redaction nếu có trong distribution | Che hoặc loại dữ liệu nhạy cảm theo rule | Ẩn chuỗi định danh trong body/attributes |

Không phải Collector distribution nào cũng chứa cùng tập processor. Tên component, OTTL functions và schema cấu hình có thể thay đổi theo phiên bản. Kiểm tra component có trong binary triển khai và xác thực cấu hình bằng đúng phiên bản đó.

## 5. Chuẩn hóa Resource attributes

Resource processor phù hợp khi muốn thêm hoặc chuẩn hóa thuộc tính mô tả dịch vụ và môi trường. Ví dụ đặt environment mặc định cho pipeline staging:

~~~yaml
processors:
  resource/environment:
    attributes:
      - key: deployment.environment.name
        value: staging
        action: upsert
      - key: service.namespace
        value: commerce
        action: insert
~~~

Các action thường gặp:

| Action | Ý nghĩa |
|---|---|
| insert | Chỉ thêm nếu key chưa tồn tại |
| update | Chỉ cập nhật nếu key đã tồn tại |
| upsert | Thêm mới hoặc cập nhật |
| delete | Xóa key |
| hash | Hash giá trị theo hỗ trợ của processor |
| convert | Chuyển kiểu dữ liệu theo cấu hình |

Trong ví dụ, environment được upsert thành staging; namespace chỉ được thêm nếu nguồn chưa có giá trị. Nếu mỗi workload chạy ở môi trường khác nhau, không hard-code một giá trị chung trong file Collector dùng cho mọi môi trường. Hãy đưa giá trị từ cấu hình triển khai hoặc tách pipeline theo môi trường.

Không tùy tiện ghi đè service.name hoặc service.instance.id do ứng dụng/resource detector cung cấp. Nếu Collector cần áp đặt identity, phải xác định nguồn tin cậy và quy tắc precedence rõ ràng.

## 6. Chuẩn hóa attributes của span, log và metric

Attributes processor thao tác trên thuộc tính của telemetry record. Ví dụ loại bỏ các trường không được phép xuất:

~~~yaml
processors:
  attributes/remove_sensitive:
    actions:
      - key: user.email
        action: delete
      - key: http.request.header.authorization
        action: delete
      - key: session.token
        action: delete
~~~

Processor cần được gắn vào pipeline có dữ liệu chứa những key đó. Nếu key nằm trong Resource, dùng Resource processor hoặc transform context phù hợp; attributes processor không tự thay thế mọi loại xử lý Resource.

Đối với dữ liệu nhạy cảm, xóa tại Collector là lớp bảo vệ bổ sung. Ưu tiên không thu thập secret ngay từ ứng dụng. Nếu dữ liệu đã đi từ ứng dụng tới Collector qua mạng, nó vẫn đã tồn tại trong tiến trình và trên hop đó trước khi bị xóa.

## 7. Đổi tên thuộc tính bằng Transform Processor và OTTL

Transform processor dùng OpenTelemetry Transformation Language (OTTL) để thao tác theo ngữ cảnh như span, log record, metric hoặc Resource. Ví dụ chuyển thuộc tính HTTP cũ sang tên chuẩn trong span:

~~~yaml
processors:
  transform/normalize_http:
    error_mode: ignore
    trace_statements:
      - context: span
        statements:
          - set(attributes["http.request.method"], attributes["http.method"]) where attributes["http.request.method"] == nil and attributes["http.method"] != nil
          - set(attributes["http.response.status_code"], Int(attributes["http.status_code"])) where attributes["http.response.status_code"] == nil and attributes["http.status_code"] != nil
          - delete_key(attributes, "http.method")
          - delete_key(attributes, "http.status_code")
~~~

Ở đây, tên chuẩn chỉ được điền nếu chưa có giá trị. Sau đó key cũ bị xóa để backend không phải xử lý hai biến thể. Phép chuyển kiểu status code sang integer chỉ phù hợp nếu nguồn cũ thực sự chứa số dưới dạng chuỗi; nếu kiểu nguồn đã là integer, không cần chuyển đổi.

Trong migration, có thể giữ key cũ tạm thời để so sánh. Khi dashboard, alert và các consumer đã chuyển sang tên chuẩn, thêm bước xóa key cũ. Không giữ cả hai vĩnh viễn vì điều đó làm tăng độ phức tạp và có thể khiến query cộng hoặc đếm hai lần.

OTTL có thể báo lỗi khi kiểu dữ liệu hoặc ngữ cảnh không đúng. Dùng error_mode phù hợp với chính sách: ignore giúp tiếp tục xử lý khi một statement lỗi nhưng có thể che giấu mapping không thành công; propagate làm lỗi được đẩy lên để pipeline không âm thầm xuất dữ liệu sai. Trong giai đoạn triển khai, cần theo dõi lỗi transform và test với dữ liệu thực tế.

## 8. Chuẩn hóa metric name và metric attributes

Metric name, unit, type và aggregation cùng mô tả ý nghĩa phép đo. Đổi tên metric chỉ khi semantics tương đương. Ví dụ chuyển tên cũ sang tên semantic convention mới:

~~~yaml
processors:
  transform/normalize_metric_names:
    error_mode: ignore
    metric_statements:
      - context: metric
        statements:
          - set(name, "http.server.request.duration") where name == "http.server.duration"
~~~

Nếu metric cũ và metric mới có unit hoặc aggregation khác nhau, không chỉ đổi tên. Cần chuyển đổi giá trị hoặc giữ hai metric riêng cho tới khi semantics được xác minh.

Metric attributes có thể tạo time series mới. Ví dụ, http.route với route template có cardinality giới hạn; user.id hoặc order.id có thể có hàng triệu giá trị. Có thể xóa thuộc tính định danh ở datapoint context:

~~~yaml
processors:
  transform/limit_metric_dimensions:
    error_mode: ignore
    metric_statements:
      - context: datapoint
        statements:
          - delete_key(attributes, "user.id")
          - delete_key(attributes, "order.id")
          - delete_key(attributes, "session.id")
~~~

Chỉ xóa dimensions sau khi xác nhận dashboard/alert không phụ thuộc chúng. Với metric, ưu tiên dimension có tập giá trị nhỏ như method, route template, status class, outcome hoặc dependency name.

## 9. Chuẩn hóa mức độ log

Log record của OpenTelemetry có cả severity_text và severity_number. Severity text giữ nhãn mức độ từ logging framework; severity number cho phép so sánh nhất quán giữa nhiều framework và ngôn ngữ.

Các dải severity:

| Level | Severity number |
|---|---:|
| TRACE | 1–4 |
| DEBUG | 5–8 |
| INFO | 9–12 |
| WARN | 13–16 |
| ERROR | 17–20 |
| FATAL | 21–24 |

Nếu một thư viện phát ERR trong khi hệ thống chuẩn dùng ERROR, cần đổi cả text và number để hai trường không mâu thuẫn. Ví dụ OTTL:

~~~yaml
processors:
  transform/normalize_log_severity:
    error_mode: ignore
    log_statements:
      - context: log
        statements:
          - set(attributes["log.level.original"], severity_text) where severity_text == "ERR"
          - set(severity_text, "ERROR") where severity_text == "ERR"
          - set(severity_number, SEVERITY_NUMBER_ERROR) where severity_text == "ERROR" and severity_number < SEVERITY_NUMBER_ERROR
          - set(severity_text, "WARN") where severity_text == "WARNING"
          - set(severity_number, SEVERITY_NUMBER_WARN) where severity_text == "WARN" and severity_number < SEVERITY_NUMBER_WARN
~~~

Ví dụ giữ lại nhãn cũ trong log.level.original để hỗ trợ migration. Mapping cụ thể phải phù hợp với cách framework gốc sử dụng level; không tự chuyển mọi WARNING thành ERROR, hoặc mọi exception thành FATAL. Nếu severity number đã cao hơn mức dự kiến, không hạ nó chỉ vì text có giá trị thấp hơn; điều tra nguồn dữ liệu trước khi quyết định.

Nếu bridge/appender đã ánh xạ severity đúng theo OpenTelemetry, không cần lặp lại mapping ở Collector. Processor chỉ nên sửa các biến thể đã biết và có test chứng minh.

## 10. Chuẩn hóa enum và giá trị thuộc tính

Ngoài tên key, giá trị của attribute cũng cần thống nhất. Ví dụ một nhóm ghi success, nhóm khác ghi ok, nhóm khác ghi SUCCESS. Có thể dùng OTTL để chuyển về một tập enum:

~~~yaml
processors:
  transform/normalize_outcome:
    error_mode: ignore
    trace_statements:
      - context: span
        statements:
          - set(attributes["app.operation.outcome"], "success") where attributes["app.operation.outcome"] == "ok" or attributes["app.operation.outcome"] == "SUCCESS"
          - set(attributes["app.operation.outcome"], "failure") where attributes["app.operation.outcome"] == "failed" or attributes["app.operation.outcome"] == "ERROR"
~~~

Mapping cần có thứ tự và điều kiện rõ ràng. Nếu ERROR là severity chứ không phải outcome, không đưa nó vào cùng enum. Không chuyển giá trị không nhận diện thành success; dùng unknown hoặc giữ nguyên để tránh biến dữ liệu lỗi thành thành công giả.

## 11. Lọc telemetry sau khi chuẩn hóa

Filter processor loại bỏ dữ liệu theo điều kiện OTTL. Thứ tự rất quan trọng: nếu filter dựa vào severity hoặc attribute đã chuẩn hóa, phải chạy transform trước filter.

Ví dụ bỏ log dưới mức WARN sau khi mapping:

~~~yaml
processors:
  filter/drop_low_severity:
    error_mode: ignore
    logs:
      log_record:
        - 'severity_number < SEVERITY_NUMBER_WARN'
~~~

Chính sách lọc logs cần cân nhắc môi trường và điều tra. Loại DEBUG/INFO có thể giảm chi phí nhưng cũng loại mất bối cảnh cần để hiểu sự cố. Có thể dùng pipeline riêng cho môi trường development và production, hoặc chỉ lọc những logger/category đã xác định.

Không dùng filter để che lỗi transform. Nếu mapping thất bại và severity number vẫn sai, filter có thể loại nhầm log quan trọng. Hãy kiểm tra số record trước/sau từng processor và theo dõi error metrics.

## 12. Redaction và bảo vệ dữ liệu nhạy cảm

Các trường thường cần loại bỏ hoặc che gồm:

- Authorization header, bearer token, API key, cookie và session secret.
- Email, số điện thoại, địa chỉ và dữ liệu định danh cá nhân không cần thiết.
- Request/response body có thông tin thanh toán hoặc dữ liệu người dùng.
- Query parameter chứa token hoặc thông tin xác thực.
- User ID/order ID/session ID khỏi metric dimensions nếu không có lý do vận hành được phê duyệt.

Ưu tiên chặn tại nguồn: instrumentation không nên thu thập secret. Tại Collector, dùng attributes/transform/redaction processor phù hợp để xóa hoặc che các trường còn sót. Với body log là chuỗi tự do, xóa một attribute riêng lẻ không thể bảo đảm secret trong nội dung đã bị loại; cần xử lý body bằng cơ chế redaction phù hợp và kiểm thử nhiều dạng payload.

Không hash dữ liệu nhạy cảm rồi mặc định xem là an toàn. Giá trị có không gian nhỏ như email hoặc số điện thoại có thể bị dò ngược bằng từ điển. Chỉ hash khi có mục đích rõ, thuật toán phù hợp và chính sách quản lý salt/key tương ứng.

## 13. Thứ tự processor trong pipeline

Processor chạy theo thứ tự được liệt kê trong pipeline. Một thứ tự thực hành có thể là:

1. memory_limiter để bảo vệ Collector khi tải tăng.
2. Resource normalization để bổ sung hoặc chuẩn hóa service/environment identity.
3. Transform/attributes để chuẩn hóa tên, kiểu và giá trị.
4. Redaction/filter để loại dữ liệu không được phép hoặc không cần thiết.
5. Tail sampling cho traces nếu pipeline sử dụng chính sách sampling tại Collector.
6. batch để gom dữ liệu trước khi export.

Thứ tự thực tế phụ thuộc mục tiêu. Nếu filter cần dùng thuộc tính đã đổi tên, transform phải chạy trước filter. Nếu tail sampling dựa vào status/error attributes, phải chuẩn hóa chúng trước sampling. Nếu batch đặt trước processor cần quan sát từng record, cần xem xét lại vì batch có thể thay đổi cách dữ liệu được nhóm nhưng không thay thế ý nghĩa từng record.

Ví dụ pipeline traces:

~~~yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  resource/environment:
    attributes:
      - key: deployment.environment.name
        value: production
        action: insert
  transform/normalize_http:
    error_mode: ignore
    trace_statements:
      - context: span
        statements:
          - set(attributes["http.request.method"], attributes["http.method"]) where attributes["http.request.method"] == nil and attributes["http.method"] != nil
          - delete_key(attributes, "http.method")
  batch:
    timeout: 5s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, resource/environment, transform/normalize_http, batch]
      exporters: [otlp]
~~~

Ví dụ chỉ minh họa traces. Nếu cần chuẩn hóa metrics và logs, cấu hình processor có statement/context tương ứng và gắn vào pipelines metrics hoặc logs. Không giả định một processor được khai báo là tự động chạy trên mọi signal; pipeline phải tham chiếu component đó.

## 14. Một chính sách có thể dùng chung nhưng không áp dụng mù quáng

Resource normalization có thể dùng cùng logic cho traces, metrics và logs nếu cùng một workload phát cả ba tín hiệu. Tuy nhiên, record attributes và severity chỉ tồn tại ở những signal tương ứng. Ví dụ:

| Chính sách | Traces | Metrics | Logs |
|---|---|---|---|
| Chuẩn hóa service Resource | Có | Có | Có |
| Chuẩn hóa HTTP method | Span attributes | Data point attributes | Log attributes nếu được ghi |
| Xóa user ID | Span attributes | Data point attributes | Log attributes/body |
| Chuẩn hóa severity | Không áp dụng | Không áp dụng | Có |
| Đổi metric name | Không áp dụng | Có | Không áp dụng |
| Chuẩn hóa error type | Span attributes/events | Dimension nếu được thiết kế | Log attributes |

Một Collector processor có thể hỗ trợ nhiều signal, nhưng cần khai báo đúng context. Đừng copy một statement của span sang log hoặc metric mà không kiểm tra schema và kiểu dữ liệu.

## 15. Versioning và migration semantic conventions

Semantic conventions thay đổi theo thời gian. Một instrumentation version mới có thể đổi tên attribute, metric hoặc span; backend có thể nhận dữ liệu từ agent cũ và mới cùng lúc trong giai đoạn rollout.

Quy trình migration nên có:

1. Xác định convention version đang dùng và version mục tiêu.
2. Lập mapping từ key/metric cũ sang key/metric mới.
3. Kiểm tra type, unit, cardinality và semantics trước khi rename.
4. Chạy processor tương thích trong giai đoạn chuyển đổi.
5. Cập nhật dashboard, alert, recording rules và downstream consumers.
6. Đo tỷ lệ dữ liệu còn dùng key cũ.
7. Xóa mapping tương thích khi nguồn cũ đã được loại bỏ.

Không đổi metric name nhưng giữ unit hoặc aggregation không tương thích. Không xóa key cũ trước khi consumer đã chuyển. Ghi version hoặc thời điểm policy được áp dụng trong cấu hình triển khai để có thể truy nguyên thay đổi.

## 16. Tránh chuẩn hóa làm mất ngữ nghĩa

Một số lỗi thường gặp:

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Đổi tên chỉ vì hai key giống nhau | Hai semantics khác nhau bị nhập làm một | Xác nhận ý nghĩa và đơn vị |
| Ghi đè Resource identity bằng giá trị mặc định | Nhiều service bị gán cùng tên | Dùng insert hoặc nguồn identity authoritative |
| Chỉ đổi severity text | Severity text và number không khớp | Mapping đồng bộ cả hai trường |
| Xóa key cũ trước khi dashboard migration | Query hiện tại mất dữ liệu | Chạy giai đoạn tương thích |
| Đưa ID động thành metric attribute | Cardinality và chi phí tăng | Dùng route template/enum hoặc xóa dimension |
| Dùng error_mode ignore mà không theo dõi lỗi | Mapping hỏng nhưng pipeline vẫn xuất | Kiểm tra transform errors và test dữ liệu |
| Filter trước khi chuẩn hóa | Record quan trọng bị loại nhầm | Đặt transform trước filter |
| Xóa attribute nhưng bỏ quên body log | Secret vẫn còn trong nội dung log | Redact body tại nguồn hoặc processor phù hợp |
| Áp dụng statement sai signal context | Processor lỗi hoặc không thay đổi dữ liệu | Viết test riêng cho traces/metrics/logs |

## 17. Kiểm thử chính sách chuẩn hóa

Trước khi triển khai, tạo bộ dữ liệu đại diện cho cả tên cũ, tên mới, giá trị không hợp lệ và trường hợp thiếu thuộc tính:

1. Span có http.method nhưng chưa có http.request.method.
2. Span đã có tên chuẩn và đồng thời có tên cũ với giá trị khác.
3. Resource có environment cũ, environment chuẩn hoặc không có cả hai.
4. Metric có tên cũ, unit và aggregation đã biết.
5. Metric data point chứa user/order/session ID.
6. Log có severity ERR, ERROR, WARNING, WARN và severity number không đồng nhất.
7. Log body chứa token giả lập để kiểm tra redaction.
8. Record thiếu key hoặc có kiểu dữ liệu sai.

Xác nhận:

- Tên chuẩn được tạo đúng và không ghi đè giá trị authoritative.
- Severity text và number nhất quán.
- Metric name, unit và aggregation vẫn đúng semantics.
- Resource identity không bị gán nhầm.
- Secret không còn trong output.
- Cardinality không tăng vì dimension động.
- Filter chỉ loại record theo đúng chính sách.
- Các lỗi transform được phát hiện và có thể truy nguyên.

Có thể dùng Collector debug exporter trong môi trường test để xem dữ liệu sau processor. Không bật debug exporter lâu dài với telemetry nhạy cảm vì nó có thể ghi toàn bộ nội dung ra log Collector.

## 18. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Backend vẫn thấy key cũ | Processor chưa được gắn vào pipeline hoặc OTTL condition không match | Kiểm tra pipeline và transform diagnostics |
| Key chuẩn có nhưng giá trị sai | Kiểu dữ liệu hoặc mapping không đúng | Kiểm tra nguồn, type conversion và precedence |
| Severity text là ERROR nhưng number là INFO | Chỉ đổi một trường severity | Đồng bộ severity number theo policy |
| Logs quan trọng biến mất | Filter chạy trước normalization hoặc điều kiện quá rộng | Đổi thứ tự và kiểm tra sample records |
| Metric time series tăng mạnh | ID động còn trong attributes hoặc mapping tạo dimension mới | Kiểm tra cardinality và loại dimension |
| Service name bị thay đổi | Resource processor dùng upsert sai chỗ | Chọn nguồn identity chuẩn và action phù hợp |
| Transform processor báo lỗi | OTTL syntax/context không hợp lệ hoặc component version khác | Validate bằng đúng Collector binary |
| Secret vẫn xuất hiện | Secret nằm trong body hoặc key khác tên dự kiến | Redact ở nguồn và mở rộng kiểm thử |
| Dữ liệu cũ và mới cùng tồn tại | Migration đang chạy hoặc key cũ chưa được xóa | Theo dõi thời gian migration và consumer readiness |

## 19. Quy trình triển khai chính sách chuẩn hóa

1. Kiểm kê Resource attributes, span attributes, metric dimensions và log fields đang phát.
2. Chọn semantic conventions và quy ước riêng cho module.
3. Lập mapping tên cũ/tên mới, type, unit, precedence và signal áp dụng.
4. Chọn Resource, attributes, transform, filter hoặc redaction processor phù hợp.
5. Đặt thứ tự processor để normalize trước filter/sampling phụ thuộc vào thuộc tính đó.
6. Chạy test với dữ liệu thành công, lỗi, thiếu key, kiểu sai và dữ liệu nhạy cảm.
7. Triển khai theo giai đoạn, theo dõi transform errors và output ở Collector.
8. Cập nhật dashboard/alert/downstream consumers sang tên chuẩn.
9. Loại key cũ sau khi migration hoàn tất.
10. Version hóa policy và rà soát khi nâng cấp Java Agent, SDK hoặc Collector.

Với **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, chuẩn hóa ở Collector tạo ra một hợp đồng dữ liệu chung giữa các ứng dụng Java/Spring Boot. Resource processor giữ identity nhất quán; attributes và transform processor chuẩn hóa tên, kiểu và giá trị; severity mapping giúp logs có mức độ thống nhất; filter/redaction loại dữ liệu không được phép. Khi policy được version hóa, kiểm thử theo từng signal và đặt đúng thứ tự pipeline, traces, metrics và logs trở nên dễ truy vấn mà vẫn giữ nguyên ngữ nghĩa cần cho vận hành.
