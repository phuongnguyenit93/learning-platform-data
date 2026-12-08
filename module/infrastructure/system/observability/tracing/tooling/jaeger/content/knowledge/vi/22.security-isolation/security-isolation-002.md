# Giảm dữ liệu thu thập và che thông tin nhạy cảm trước khi lưu

Trace giúp tái dựng đường đi của request qua nhiều service, nhưng span attributes, events và resource attributes có thể chứa thông tin nhạy cảm. Ví dụ thường gặp là access token trong HTTP header, cookie phiên đăng nhập, email người dùng, query string có dữ liệu cá nhân, câu SQL chứa giá trị đầu vào hoặc exception message có thông tin nội bộ.

Jaeger lưu trace để phục vụ tìm kiếm và điều tra sự cố. Vì vậy, dữ liệu không cần thiết nên được loại bỏ ngay từ instrumentation hoặc trước khi đi vào storage. Với Jaeger v2, pipeline dựa trên OpenTelemetry Collector cho phép dùng processor để xóa, biến đổi hoặc loại span trước exporter. Nếu có Kafka ở giữa, cần làm sạch trước khi ghi vào topic vì Kafka cũng là một nơi lưu dữ liệu bền vững.

## 1. Nguyên tắc giảm dữ liệu ngay từ nguồn

Biện pháp an toàn nhất là không thu thập dữ liệu nhạy cảm nếu không có nhu cầu quan sát rõ ràng. Processor có thể xóa một attribute trước khi lưu, nhưng dữ liệu đã được tạo ra vẫn có thể xuất hiện tạm thời trong bộ nhớ, queue, log debug hoặc một pipeline khác.

Áp dụng theo thứ tự:

1. **Chỉ tạo span attributes cần thiết:** giữ thông tin giúp phân loại service, operation, trạng thái và dependency.
2. **Không ghi payload:** tránh request/response body, cookie, authorization header, mật khẩu và nội dung message.
3. **Chuẩn hóa giá trị:** dùng route template thay URL đầy đủ; dùng tên operation thay câu truy vấn chứa tham số.
4. **Làm sạch tại ingress:** áp dụng processor trước Kafka exporter hoặc storage exporter.
5. **Kiểm tra mọi đường đi:** bảo đảm không có receiver/pipeline khác đưa dữ liệu thô tới storage.
6. **Giới hạn truy cập và retention:** giảm số người có thể xem trace và thời gian dữ liệu được giữ.

Một trace hữu ích thường chỉ cần `service.name`, `deployment.environment.name`, span name, span kind, trạng thái, thời lượng và một số attributes có cardinality được kiểm soát. Không cần lưu toàn bộ request để biết service nào chậm hoặc dependency nào trả lỗi.

## 2. Nhận diện dữ liệu nhạy cảm trong telemetry

Các trường sau cần được xem xét trước khi bật instrumentation hoặc gửi trace tới Jaeger:

| Vị trí | Ví dụ | Cách xử lý thường phù hợp |
| --- | --- | --- |
| HTTP request headers | `authorization`, `cookie`, `proxy-authorization`, `x-api-key` | Không capture; nếu đã capture thì xóa trước khi export |
| HTTP response headers | `set-cookie`, token hoặc header nội bộ | Không capture hoặc xóa |
| URL | Query string có email, token, số tài khoản | Chỉ giữ scheme/host/route cần thiết; xóa query |
| Request/response body | Nội dung biểu mẫu, hồ sơ, payload giao dịch | Không đưa vào span attributes hoặc events |
| Database | SQL statement có literal hoặc bind values | Giữ `db.system.name`, operation và tên collection/table khi phù hợp; tránh câu lệnh thô |
| User identity | Email, số điện thoại, username, customer ID | Bỏ nếu không cần; dùng ID giả danh có kiểm soát nếu cần tương quan |
| Exception | Message, stack trace có đường dẫn hoặc dữ liệu đầu vào | Chỉ giữ exception type và trạng thái; làm sạch message/stacktrace |
| Messaging | Message body, header chứa credential, tenant/customer data | Giữ destination và operation cần thiết; bỏ payload |
| Resource attributes | Hostname, IP, cloud instance ID, tenant | Chỉ giữ trường cần cho vận hành và phân quyền |

Không phải mọi attribute đều nhạy cảm trong mọi hệ thống. Hãy phân loại theo chính sách dữ liệu của tổ chức, mục đích sử dụng trace và khả năng nhận diện cá nhân. Các giá trị như `service.name` hoặc `http.request.method` thường hữu ích và ít rủi ro hơn request body hoặc access token.

## 3. Chuẩn hóa instrumentation trước khi export

Instrumentation quyết định dữ liệu nào được đưa vào span. Hãy cấu hình SDK hoặc auto-instrumentation để chỉ capture những header và attribute nằm trong allowlist. Không bật thu thập tất cả HTTP headers rồi trông chờ một processor xóa đúng mọi trường nhạy cảm.

Đối với HTTP server span:

- Giữ route template như `GET /orders/{orderId}` thay vì URL thực tế `/orders/839271?email=...`.
- Giữ method, status code và protocol khi cần phân tích.
- Không capture authorization, cookie, set-cookie hoặc API key.
- Không lưu request body, response body hoặc query string thô.

Đối với database span:

- Giữ loại hệ quản trị, operation và tên database/schema nếu chính sách cho phép.
- Tránh ghi SQL statement chứa literal, bind parameter hoặc dữ liệu khách hàng.
- Nếu cần biết loại truy vấn, ghi operation đã chuẩn hóa như `SELECT orders` thay câu SQL nguyên văn.

Đối với exception:

- Giữ exception type và trạng thái lỗi.
- Kiểm tra `exception.message` và `exception.stacktrace` trước khi export.
- Không đưa nội dung token, dữ liệu form hoặc thông tin xác thực vào error message.

Việc đổi tên route và giảm attributes ở nguồn còn giúp kiểm soát cardinality. Mỗi URL có ID động hoặc query parameter riêng có thể tạo ra nhiều operation/attribute values, làm tăng chi phí storage và khiến kết quả tìm kiếm khó nhóm.

## 4. Dùng attributes processor để xóa span attributes

Jaeger v2 có thể sử dụng OpenTelemetry Collector `attributes` processor trong traces pipeline. Processor này thực hiện các hành động trên span attributes trước khi exporter gửi dữ liệu đi.

Ví dụ xóa các header và trường không nên lưu:

~~~yaml
processors:
  attributes/sanitize:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: http.response.header.set_cookie
        action: delete
      - key: http.request.header.proxy-authorization
        action: delete
      - key: http.request.header.x-api-key
        action: delete
      - key: url.query
        action: delete
      - key: db.statement
        action: delete
      - key: user.email
        action: delete
      - key: enduser.id
        action: delete
~~~

Tên attribute phải khớp chính xác với dữ liệu thực tế do SDK hoặc instrumentation phát ra. Với HTTP header được capture theo OpenTelemetry semantic conventions, tên có thể có dạng `http.request.header.<header-name>` và giá trị có thể là mảng chuỗi. Hãy xem span mẫu trong môi trường thử nghiệm để xác định đúng key trước khi áp dụng.

`action: delete` loại attribute khỏi span trước khi chuyển tiếp. Nếu muốn giữ một trường nhưng thay bằng giá trị cố định, có thể dùng action cập nhật phù hợp của processor; không ghi đè bằng chuỗi rỗng nếu việc đó khiến người đọc hiểu nhầm là dữ liệu gốc vốn rỗng.

## 5. Làm sạch Resource attributes

Thông tin định danh không chỉ nằm trên span. Resource attributes mô tả tiến trình hoặc workload tạo telemetry; chúng thường được gắn vào mọi span của service.

Dùng `resource` processor để xóa các trường không cần thiết:

~~~yaml
processors:
  resource/sanitize:
    attributes:
      - key: user.email
        action: delete
      - key: host.id
        action: delete
      - key: cloud.instance.id
        action: delete
      - key: process.command_line
        action: delete
~~~

Giữ các trường nhận diện service cần thiết cho việc truy vấn, ví dụ:

- `service.name`
- `service.namespace`
- `deployment.environment.name`

Nếu tổ chức dùng tenant hoặc cluster để phân tách dữ liệu, chỉ giữ identifier đã được phê duyệt và không chứa thông tin cá nhân. Không xóa `service.name` một cách tùy tiện vì Jaeger dùng nó để nhóm service và tìm trace.

## 6. Xử lý span events và exception attributes

Một span có thể chứa events, links và attributes ngoài phần attributes cấp span. Ví dụ exception event thường mang `exception.type`, `exception.message` và `exception.stacktrace`. Xóa `exception.message` khỏi span attributes không nhất thiết xóa cùng key trong event.

Khi instrumentation phát exception event, cần kiểm tra cả:

- Span attributes.
- Attributes của từng span event.
- Resource attributes.
- Span links và attributes gắn với link nếu ứng dụng đưa dữ liệu vào đó.

OpenTelemetry Collector Contrib có `transform` processor với OTTL để biến đổi các ngữ cảnh telemetry. Ví dụ xóa message và stacktrace khỏi exception events:

~~~yaml
processors:
  transform/sanitize-events:
    error_mode: ignore
    trace_statements:
      - context: spanevent
        statements:
          - 'delete_key(attributes, "exception.message")'
          - 'delete_key(attributes, "exception.stacktrace")'
~~~

Chỉ thêm processor này nếu bản Jaeger/Collector đang triển khai có component `transform` và hỗ trợ OTTL context tương ứng. Khi cần bảo vệ dữ liệu nghiêm ngặt, không để `error_mode: ignore` khiến lỗi biến đổi bị bỏ qua mà không có giám sát: kiểm tra log/metric của processor và cân nhắc fail pipeline hoặc chặn dữ liệu không đạt chính sách.

Một cách khác là ngăn instrumentation tạo message/stacktrace có dữ liệu nhạy cảm ngay từ đầu. Điều này tránh dữ liệu xuất hiện ở bất kỳ queue hoặc exporter trung gian nào.

## 7. Ví dụ pipeline OTLP đã làm sạch trước khi ghi storage

Ví dụ sau minh họa một đường ingest trực tiếp. Processor được khai báo trong `service.pipelines.traces` theo đúng thứ tự cần thực thi:

~~~yaml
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
      - key: http.response.header.set_cookie
        action: delete
      - key: url.query
        action: delete
      - key: db.statement
        action: delete

  resource/sanitize:
    attributes:
      - key: user.email
        action: delete
      - key: process.command_line
        action: delete

  filter/health:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health"'
        - 'attributes["http.route"] == "/ready"'

  batch: {}

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors:
        - attributes/sanitize
        - resource/sanitize
        - filter/health
        - batch
      exporters: [jaeger_storage_exporter]
~~~

Đây là phần pipeline minh họa; cần ghép với khai báo exporter và storage backend của triển khai. Thứ tự có ý nghĩa: xóa các trường nhạy cảm, loại span không cần thiết, sau đó gom batch và gửi tới storage. `filter/health` loại span có route health check khỏi pipeline; chỉ dùng nếu tổ chức không cần trace health check để chẩn đoán.

Trong môi trường thực tế, xác nhận các processor có mặt trong bản phân phối Jaeger v2 đang dùng. Jaeger v2 dựa trên OpenTelemetry Collector nhưng danh sách component phụ thuộc bản build. Nếu component không được đăng ký, tiến trình sẽ báo lỗi khi nạp cấu hình.

## 8. Loại span không cần thiết bằng filter processor

Không phải mọi span đều cần được lưu. Health checks, readiness probes, polling nền hoặc một số operation có lưu lượng lớn nhưng ít giá trị điều tra có thể được loại trước exporter.

Ví dụ:

~~~yaml
processors:
  filter/noisy:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health"'
        - 'attributes["http.route"] == "/ready"'
        - 'attributes["http.route"] == "/metrics"'
~~~

Filter processor dùng OpenTelemetry Transformation Language (OTTL). Điều kiện trong `traces.span` được đánh giá trên từng span; span khớp điều kiện sẽ bị loại khỏi pipeline.

Không loại span chỉ dựa trên tên service nếu service đó cũng xử lý request nghiệp vụ. Cũng không loại toàn bộ span lỗi hoặc span có duration cao để giảm chi phí: đó thường là dữ liệu quan trọng nhất khi điều tra sự cố.

Khi loại một span giữa trace, cây trace có thể mất một mắt xích. Nếu chỉ muốn bỏ một số attributes, dùng attributes/transform processor thay filter. Nếu cần giảm toàn bộ trace theo xác suất, dùng sampling policy có chủ đích và hiểu ảnh hưởng tới tính đầy đủ của trace.

## 9. Phân biệt filtering, sampling và redaction

Ba cơ chế giải quyết ba vấn đề khác nhau:

| Cơ chế | Tác động | Dùng khi |
| --- | --- | --- |
| Redaction/xóa attribute | Giữ span nhưng loại giá trị nhạy cảm | Span có giá trị điều tra nhưng chứa trường cần che |
| Filtering | Bỏ span hoặc telemetry khớp điều kiện | Dữ liệu không có giá trị quan sát hoặc bị cấm thu thập |
| Sampling | Chỉ giữ một phần trace theo chính sách | Cần kiểm soát lượng trace và chi phí |

Sampling không phải biện pháp bảo vệ dữ liệu nhạy cảm. Trace được chọn để giữ vẫn có thể chứa token, email hoặc request payload. Hãy làm sạch dữ liệu trước sampling và trước mọi nơi lưu trung gian.

Tail sampling có thể cần giữ span trong bộ nhớ để quyết định theo trạng thái lỗi hoặc latency; do đó dữ liệu nhạy cảm đã vào collector trước khi sampling quyết định. Đừng dùng sampling như một lớp che thông tin.

## 10. Có nên hash hoặc thay thế identifier?

Attributes processor hỗ trợ hành động `hash` cho một số nhu cầu biến đổi giá trị. Hash có thể giữ khả năng so sánh cùng một giá trị qua nhiều trace, nhưng không tự động biến dữ liệu thành vô danh.

Ví dụ, email hoặc số điện thoại có không gian giá trị nhỏ có thể bị dò bằng cách hash từ danh sách ứng viên. Nếu cần liên kết các sự kiện mà không lưu định danh gốc, ưu tiên tokenization hoặc HMAC có khóa do ứng dụng/dịch vụ kiểm soát, có quy trình quản lý và xoay khóa.

Không hash:

- Password, access token, refresh token hoặc API key với mục đích “lưu an toàn”.
- Dữ liệu bí mật mà trace không cần sử dụng.
- Identifier có thể suy ra lại bằng từ điển nhỏ mà không có biện pháp bảo vệ phù hợp.

Nếu không cần tương quan, xóa trường là lựa chọn đơn giản và ít rủi ro hơn. Nếu cần tương quan, dùng một định danh giả danh được thiết kế rõ ràng và đánh giá khả năng tái nhận diện.

## 11. Làm sạch trước Kafka và các queue trung gian

Trong kiến trúc Collector → Kafka → Jaeger Ingester, Kafka lưu record trong log theo retention. Nếu chỉ làm sạch ở ingester, dữ liệu thô vẫn đã được lưu trong Kafka topic.

~~~text
Ứng dụng
   |
   | OTLP
   v
OpenTelemetry Collector
   |
   +--> attributes/resource/transform sanitize
   |
   +--> filter hoặc sampling theo policy
   |
   v
Kafka topic (đã làm sạch)
   |
   v
Jaeger Ingester
   |
   +--> kiểm tra/sanitize bổ sung
   |
   v
Jaeger storage
~~~

Đặt sanitizer trước Kafka exporter để topic không nhận dữ liệu nhạy cảm. Có thể áp dụng một lớp kiểm tra bổ sung ở ingester như defense in depth, đặc biệt khi topic có nhiều producer hoặc có thể nhận record từ một pipeline khác.

Nếu Collector và Jaeger chạy cùng một tiến trình, hãy xác định chính xác pipeline nào export sang Kafka và pipeline nào ghi storage trực tiếp. Mỗi đường ra cần được kiểm tra; một pipeline sạch không bảo vệ pipeline khác.

## 12. Kiểm tra dữ liệu sau khi làm sạch

Không nên chỉ xác nhận cấu hình được nạp thành công. Hãy tạo trace thử nghiệm có giá trị nhạy cảm giả lập và kiểm tra ở từng điểm:

1. Tạo span có header authorization, cookie, URL query, database statement và exception message giả.
2. Gửi trace qua OTLP.
3. Kiểm tra output sau sanitizer bằng exporter/debug phù hợp trong môi trường lab.
4. Nếu có Kafka, đọc một record trong topic thử nghiệm để xác nhận dữ liệu đã được làm sạch trước khi ghi.
5. Ghi span vào storage và lấy trace qua Jaeger Query.
6. Kiểm tra span attributes, resource attributes, events và links.
7. Xác nhận các trường được giữ vẫn đủ để tìm theo service, operation, status và route.
8. Gửi thêm một span hợp lệ để xác nhận processor không xóa nhầm dữ liệu vận hành cần thiết.

Chỉ dùng dữ liệu giả lập trong bài test. Không tạo trace chứa token hoặc thông tin cá nhân thật để thử khả năng redaction.

## 13. Xử lý dữ liệu đã lưu trước khi có chính sách mới

Thêm processor chỉ ảnh hưởng telemetry đi qua pipeline sau khi cấu hình được áp dụng. Trace đã được lưu trong Elasticsearch/OpenSearch, Kafka, archive hoặc backup không tự được làm sạch.

Nếu phát hiện dữ liệu nhạy cảm đã tồn tại:

- Xác định backend, index, topic, archive và backup có chứa dữ liệu.
- Đánh giá phạm vi và thời gian lưu giữ.
- Hạn chế quyền truy cập ngay trong lúc lập kế hoạch xử lý.
- Áp dụng quy trình xóa, reindex hoặc purge theo khả năng backend và yêu cầu retention.
- Kiểm tra snapshot/backup và bản sao dữ liệu theo chính sách của tổ chức.
- Ghi nhận kết quả xử lý và xác minh bằng truy vấn mẫu.

Không xóa toàn bộ index hoặc Kafka topic chỉ để loại một attribute nếu chưa đánh giá tác động tới trace hợp lệ. Reindex cũng cần chú ý rằng dữ liệu nguồn cũ có thể vẫn còn trong snapshot hoặc topic retention.

## 14. Giới hạn quyền truy cập và log vận hành

Redaction trước storage là một lớp bảo vệ; không thay thế kiểm soát truy cập. Query API và Jaeger UI có thể hiển thị toàn bộ attributes được lưu, vì vậy:

- Giới hạn ai có thể truy cập Query service.
- Dùng TLS và xác thực ở ingress/gateway phù hợp.
- Tách quyền vận hành storage khỏi quyền xem trace.
- Hạn chế log debug chứa payload OTLP hoặc bulk request.
- Không ghi credential trong YAML, ConfigMap hoặc command line.
- Bảo vệ Kafka topic, dead-letter topic, archive và backup tương tự trace storage.

Đặc biệt, processor có thể log lỗi biến đổi hoặc giá trị attribute tùy cấu hình. Kiểm tra log level và exporter debug trước khi bật ở production để tránh dữ liệu nhạy cảm bị sao chép sang log hệ thống.

## 15. Checklist triển khai

- [ ] Đã xác định loại dữ liệu nhạy cảm có thể xuất hiện trong span, event, link và resource.
- [ ] SDK/auto-instrumentation chỉ capture headers/attributes cần thiết.
- [ ] Không thu thập request/response body, credential hoặc payload không cần thiết.
- [ ] `attributes` processor xóa các span attributes nhạy cảm.
- [ ] `resource` processor xử lý các Resource attributes không cần lưu.
- [ ] Exception event attributes đã được kiểm tra và làm sạch.
- [ ] Filter chỉ loại span có chính sách rõ ràng; không loại span lỗi quan trọng.
- [ ] Sanitizer chạy trước Kafka exporter và storage exporter.
- [ ] Tất cả traces pipelines và ingress paths đều áp dụng chính sách.
- [ ] Test trace xác nhận dữ liệu nhạy cảm không xuất hiện trong Kafka/storage.
- [ ] Query UI/API, logs, archives và backups có quyền truy cập/retention phù hợp.
- [ ] Có kế hoạch xử lý dữ liệu nhạy cảm đã lưu từ trước.

## 16. Bài thực hành

Triển khai Jaeger v2 với OTLP receiver và một storage backend thử nghiệm. Tạo ứng dụng demo gửi span có các attributes giả lập:

- `http.request.header.authorization`
- `http.request.header.cookie`
- `url.query`
- `db.statement`
- `user.email`
- `http.route`
- `http.response.status_code`

Thực hiện:

1. Ghi một trace chưa có sanitizer và quan sát các attributes trong môi trường lab.
2. Thêm `attributes/sanitize` để xóa authorization, cookie, URL query, SQL statement và email.
3. Thêm `resource/sanitize` để xóa Resource attributes không cần thiết.
4. Nếu instrumentation tạo exception events, dùng transform processor hoặc thay đổi nguồn để loại message/stacktrace nhạy cảm.
5. Thêm filter cho `/health` và xác nhận chỉ span thuộc route đó bị loại.
6. Gửi một request nghiệp vụ có lỗi để xác nhận span lỗi vẫn được giữ.
7. Nếu có Kafka, đọc record trong topic để xác nhận dữ liệu đã sạch trước khi được lưu vào log.
8. Truy vấn trace qua Jaeger UI/API và xác nhận các attributes hữu ích còn lại.
9. Thử gửi một key mới chứa giá trị giả lập nhạy cảm để kiểm tra chính sách allowlist/denylist có bao phủ hay không.
10. Ghi lại các backend, queue và backup cần xử lý nếu phát hiện dữ liệu cũ đã được lưu.

Người học hoàn thành khi giải thích được vì sao phải giảm dữ liệu từ nguồn, cấu hình được processor cho span và resource attributes, phân biệt filtering với sampling, làm sạch trước Kafka, và xác minh được dữ liệu nhạy cảm không đi tới storage.

## 17. Tài liệu tham khảo

- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): cấu hình pipeline OpenTelemetry Collector trong Jaeger v2.
- [OpenTelemetry Collector – Attributes Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/attributesprocessor): xóa, cập nhật, hash và quản lý span attributes.
- [OpenTelemetry Collector – Resource Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/resourceprocessor): biến đổi Resource attributes.
- [OpenTelemetry Collector – Filter Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/filterprocessor): loại telemetry theo điều kiện OTTL.
- [OpenTelemetry Collector – Transform Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/transformprocessor): OTTL cho span, event và resource context.
- [OpenTelemetry – HTTP Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/): tên attributes HTTP và quy ước instrumentation.
- [OpenTelemetry – Database Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/db/): attributes cho database spans và dữ liệu cần cân nhắc khi thu thập.
- [OpenTelemetry – Sensitive Data](https://opentelemetry.io/docs/security/handling-sensitive-data/): hướng dẫn xử lý dữ liệu nhạy cảm trong telemetry.
