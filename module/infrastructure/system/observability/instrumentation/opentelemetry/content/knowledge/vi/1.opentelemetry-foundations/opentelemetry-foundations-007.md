# OpenTelemetry không tự thay thế hệ lưu trữ hoặc giao diện phân tích

OpenTelemetry giúp ứng dụng tạo, chuẩn hóa và chuyển dữ liệu quan sát (telemetry) đến nơi xử lý tiếp theo. Nó không phải là một cơ sở dữ liệu telemetry hoàn chỉnh, cũng không phải giao diện để người vận hành truy vấn trace, xem dashboard hay thiết lập cảnh báo. Khi tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot, cần thiết kế cả đường đi của dữ liệu: ứng dụng phát telemetry, OpenTelemetry Collector tiếp nhận và xử lý, backend lưu trữ và truy vấn dữ liệu, còn giao diện phân tích trình bày kết quả cho người vận hành.

Phân biệt rõ các vai trò này giúp tránh kỳ vọng sai khi triển khai. Cài OpenTelemetry Agent hoặc SDK và thấy ứng dụng gửi dữ liệu thành công mới chỉ xác nhận đoạn đầu của pipeline hoạt động; để chẩn đoán sự cố lâu dài, hệ thống vẫn cần backend, chính sách lưu giữ dữ liệu và công cụ phân tích phù hợp.

## OpenTelemetry chịu trách nhiệm ở đâu?

OpenTelemetry là bộ tiêu chuẩn và công cụ mã nguồn mở, độc lập nhà cung cấp, dành cho việc tạo và vận chuyển telemetry. Phạm vi chính gồm:

- **API và SDK:** cung cấp cách tạo spans, metrics và logs; quản lý context; cấu hình sampler, resource và exporter.
- **Instrumentation:** thư viện hoặc agent tự động ghi nhận hoạt động của framework, máy chủ HTTP, cơ sở dữ liệu và thư viện được hỗ trợ. Với nghiệp vụ riêng, lập trình viên có thể bổ sung instrumentation thủ công.
- **Semantic conventions:** quy ước tên và ý nghĩa thuộc tính để dữ liệu từ các ứng dụng khác nhau có thể được hiểu thống nhất, chẳng hạn tên dịch vụ, HTTP method, route và thông tin database.
- **OTLP (OpenTelemetry Protocol):** giao thức chuẩn để truyền telemetry giữa ứng dụng, Collector và các hệ thống hỗ trợ OTLP.
- **OpenTelemetry Collector:** thành phần độc lập có thể nhận, xử lý và chuyển tiếp telemetry đến một hoặc nhiều đích.

Các thành phần này giúp ứng dụng phát dữ liệu theo cách nhất quán và giảm phụ thuộc vào một nhà cung cấp quan sát cụ thể. Chúng không tự cung cấp toàn bộ chức năng lưu trữ lâu dài, truy vấn, dashboard, cảnh báo hay quản trị dữ liệu.

## Phân biệt ba lớp trong hệ thống quan sát

| Lớp | Trách nhiệm | Ví dụ công việc |
|---|---|---|
| Instrumentation và OpenTelemetry SDK/Agent | Tạo telemetry, gắn context và resource, lấy mẫu, mã hóa và gửi dữ liệu | Tạo span cho HTTP request; ghi nhận thời gian xử lý; đưa trace ID vào log |
| Collector và lớp vận chuyển | Nhận, kiểm soát, biến đổi, lọc, lấy mẫu và định tuyến telemetry | Nhận OTLP; batch dữ liệu; giới hạn bộ nhớ; gửi traces đến trace backend |
| Backend lưu trữ và giao diện phân tích | Lưu giữ, lập chỉ mục, truy vấn, trực quan hóa và cảnh báo | Tìm trace chậm; xem biểu đồ độ trễ; lọc log; tạo cảnh báo tỷ lệ lỗi |

Một backend có thể tích hợp cả lưu trữ lẫn giao diện, hoặc hệ thống có thể ghép nhiều sản phẩm chuyên biệt. Ví dụ, traces có thể được lưu trong Jaeger hoặc Tempo, metrics trong Prometheus hoặc Mimir, logs trong Loki hoặc Elasticsearch; Grafana có thể cung cấp dashboard và liên kết giữa các nguồn dữ liệu. Đây là các lựa chọn triển khai, không phải thành phần bắt buộc của OpenTelemetry.

Collector nằm ở lớp tiếp nhận và vận chuyển. Nó có thể batch, lọc, biến đổi, lấy mẫu hoặc tạm xếp hàng dữ liệu theo cấu hình, nhưng bản thân Collector không thay thế kho dữ liệu có khả năng lưu giữ dài hạn và phục vụ truy vấn. Một hàng đợi bền vững được cấu hình cho exporter chỉ hỗ trợ khả năng giao nhận khi có sự cố; nó không tương đương một backend telemetry có chỉ mục, truy vấn và chính sách retention.

## Đường đi của telemetry

Một pipeline điển hình có dạng:

~~~mermaid
flowchart LR
    A["Ứng dụng Java / Spring Boot"] --> B["OpenTelemetry Agent hoặc SDK"]
    B -->|"OTLP: traces, metrics, logs"| C["OpenTelemetry Collector"]
    C --> D["Trace backend"]
    C --> E["Metrics backend"]
    C --> F["Logs backend"]
    D --> G["Giao diện truy vấn / dashboard"]
    E --> G
    F --> G
~~~

**Tại ứng dụng**, Agent hoặc SDK thu thập hoạt động và tạo telemetry. Resource mô tả nguồn phát dữ liệu, ví dụ service.name, service.version, service.namespace và môi trường triển khai. Context propagation giúp các spans ở nhiều dịch vụ cùng thuộc về một trace.

**Tại Collector**, receiver tiếp nhận dữ liệu từ một hoặc nhiều giao thức; processor xử lý dữ liệu; exporter chuyển dữ liệu đến đích. Collector có thể nhận OTLP qua gRPC hoặc HTTP. Một pipeline được cấu hình riêng cho từng tín hiệu, vì vậy traces, metrics và logs có thể đi đến những backend khác nhau.

**Tại backend**, dữ liệu được lưu, lập chỉ mục hoặc tổng hợp theo khả năng của sản phẩm. Người vận hành dùng giao diện tương ứng để tìm kiếm và phân tích. Chẳng hạn, trace backend có thể hiển thị cây spans; metrics backend cho phép truy vấn chuỗi thời gian; logs backend hỗ trợ lọc và tìm kiếm log.

Collector là một chặng hữu ích để quản lý tập trung việc vận chuyển, nhưng không phải lúc nào cũng bắt buộc. Ứng dụng có thể xuất telemetry trực tiếp đến backend hỗ trợ OTLP. Trong môi trường nhiều dịch vụ, Collector thường giúp giảm cấu hình lặp lại trong ứng dụng và tạo điểm kiểm soát chung cho bảo mật, định tuyến, sampling hoặc xử lý dữ liệu.

## Ví dụ cấu hình ứng dụng Java/Spring Boot

Với Java Agent, có thể tự động instrument nhiều thư viện và framework được hỗ trợ mà không cần sửa mã nguồn cho từng lời gọi. Ví dụ lệnh khởi chạy:

~~~bash
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
~~~

Các biến môi trường sau minh họa cấu hình service identity và gửi telemetry đến Collector bằng OTLP/gRPC:

~~~bash
OTEL_SERVICE_NAME=order-service
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=1.4.0,deployment.environment.name=production
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
~~~

Nếu cấu hình SDK và logging bridge có hỗ trợ xuất logs qua OTLP, có thể bật thêm:

~~~bash
OTEL_LOGS_EXPORTER=otlp
~~~

Chỉ đặt biến xuất logs không có nghĩa mọi dòng log của ứng dụng đã tự động được thu thập. Cần tích hợp logging appender hoặc bridge phù hợp, đồng thời kiểm tra log có được gắn trace_id và span_id khi có context hay không. Việc tự động instrument cũng phụ thuộc phiên bản thư viện và cấu hình Agent; những thao tác nghiệp vụ đặc thù thường cần tạo span thủ công để có đủ ngữ nghĩa.

Khi dùng SDK trực tiếp hoặc Spring Boot starter, nguyên tắc vẫn giống nhau: xác định resource, cấu hình exporter, thiết lập context propagation và chọn điểm instrumentation. Không nên đặt thông tin định danh có độ biến thiên cao như user ID hoặc order ID vào resource dùng chung của service; các giá trị đó thuộc context hoặc thuộc tính của span/log phù hợp hơn.

## Ví dụ cấu hình Collector

Đoạn cấu hình rút gọn sau minh họa một receiver OTLP và ba pipeline. Tên host ở phần exporter là địa chỉ ví dụ của các backend có hỗ trợ OTLP; cần thay bằng endpoint thực tế trong môi trường triển khai.

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:

exporters:
  otlp/traces:
    endpoint: trace-backend:4317
    tls:
      insecure: true
  otlp/metrics:
    endpoint: metrics-backend:4317
    tls:
      insecure: true
  otlp/logs:
    endpoint: logs-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/metrics]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/logs]
~~~

Trong cấu hình này:

- Receiver OTLP mở cổng gRPC 4317 và HTTP 4318 để nhận dữ liệu.
- Processor memory_limiter giúp hạn chế rủi ro Collector tiêu thụ quá nhiều bộ nhớ; batch gom dữ liệu trước khi gửi để giảm chi phí truyền.
- Mỗi pipeline khai báo rõ tín hiệu đầu vào, các processor và exporter tương ứng.
- Exporter chuyển dữ liệu đến backend. Nếu backend không nhận OTLP, cần chọn exporter hoặc thành phần chuyển đổi phù hợp với giao thức mà backend hỗ trợ.

Giá trị insecure: true chỉ phù hợp với ví dụ mạng thử nghiệm được kiểm soát. Khi triển khai thực tế, cần cấu hình TLS, xác thực và phân quyền theo hạ tầng. Cũng cần cấu hình retry, sending queue, giới hạn kích thước, giám sát chính Collector và cơ chế lưu hàng đợi bền vững nếu yêu cầu vận hành đòi hỏi. Các tùy chọn này cải thiện khả năng giao nhận, nhưng không thay thế backend lưu telemetry.

## Kết nối traces, metrics và logs để điều tra sự cố

Ba tín hiệu bổ sung cho nhau:

- **Traces** mô tả đường đi của một yêu cầu qua các thành phần. Trace gồm nhiều spans; mỗi span biểu diễn một thao tác có thời gian bắt đầu, kết thúc, thuộc tính và quan hệ cha-con.
- **Metrics** biểu diễn số liệu được tổng hợp theo thời gian, chẳng hạn số request, tỷ lệ lỗi, độ trễ hoặc mức sử dụng tài nguyên.
- **Logs** ghi lại sự kiện và thông tin chi tiết tại thời điểm xảy ra. Log có thể chứa trace_id và span_id để liên kết với trace tương ứng.

Context propagation thường dùng W3C Trace Context, trong đó traceparent truyền định danh trace, span hiện tại và cờ liên quan qua ranh giới dịch vụ. Khi một dịch vụ nhận request, instrumentation tiếp tục trace hiện có thay vì tạo một trace rời rạc. Baggage có thể truyền một số thuộc tính xuyên dịch vụ, nhưng chỉ nên đưa dữ liệu cần thiết và không nhạy cảm vào đó.

Semantic conventions giúp các backend và dashboard hiểu thuộc tính theo cách nhất quán. Resource attributes mô tả service hoặc môi trường phát dữ liệu; span attributes mô tả thao tác cụ thể. Tránh đưa dữ liệu cá nhân, token, nội dung request nhạy cảm hoặc định danh có cardinality cao vào telemetry nếu không có nhu cầu và biện pháp kiểm soát rõ ràng.

Sampling cũng ảnh hưởng đến dữ liệu mà backend nhận được. Head sampling quyết định sớm tại SDK và tiết kiệm tài nguyên truyền; tail sampling có thể quyết định sau khi Collector quan sát các spans của trace, chẳng hạn giữ lại trace có lỗi hoặc độ trễ cao. Tail sampling cần thiết kế định tuyến để các spans của cùng trace đến đúng bộ xử lý và cần đủ tài nguyên bộ nhớ. Dù chọn cách nào, sampling phải phù hợp với mục tiêu chẩn đoán và không nên được xem là chức năng lưu trữ.

## Chọn backend và giao diện theo nhu cầu

Không nhất thiết phải dùng một sản phẩm cho cả ba tín hiệu. Hãy bắt đầu từ câu hỏi vận hành cần trả lời:

| Nhu cầu | Năng lực backend cần có | Cách sử dụng giao diện |
|---|---|---|
| Tìm request chậm hoặc lỗi xuyên dịch vụ | Lưu spans, quan hệ cha-con, thuộc tính và khả năng tìm trace | Mở trace, xem timeline, xác định span gây chậm |
| Theo dõi xu hướng tải và độ trễ | Lưu chuỗi thời gian, hỗ trợ truy vấn và tổng hợp metrics | Xem dashboard, so sánh theo service/route, thiết lập alert |
| Điều tra sự kiện chi tiết | Lưu logs, lập chỉ mục hoặc hỗ trợ lọc theo nhãn và thời gian | Tìm log theo service, mức độ, trace ID hoặc span ID |
| Đối chiếu nhiều tín hiệu | Có khả năng liên kết dữ liệu qua thời gian, resource và trace context | Từ metric hoặc log mở sang trace liên quan |

Khi chọn hệ thống, cần đánh giá định dạng ingest, ngôn ngữ truy vấn, khả năng liên kết tín hiệu, retention, hiệu năng tìm kiếm, chi phí lưu trữ, quyền truy cập và khả năng sao lưu. Giao diện dashboard cũng cần được cấu hình riêng: OpenTelemetry không tự tạo dashboard nghiệp vụ hoặc cảnh báo chỉ vì ứng dụng đã xuất metrics.

## Ví dụ điều tra một request trong hệ thống đơn hàng

Giả sử request tạo đơn đi qua order-service, inventory-service và payment-service. Instrumentation tạo spans cho request HTTP đầu vào, truy vấn cơ sở dữ liệu và các lời gọi HTTP liên dịch vụ. Các dịch vụ truyền tiếp trace context để các spans được nối thành một trace. Metrics ghi nhận tổng số request, độ trễ và tỷ lệ lỗi; logs ghi lại thông tin sự kiện kèm trace ID khi có context.

Collector nhận cả ba tín hiệu, áp dụng processor rồi định tuyến chúng đến trace, metrics và logs backend. Khi dashboard cho thấy độ trễ của order-service tăng, người vận hành lọc metrics theo service và route, mở một trace đại diện để xem span nào chiếm nhiều thời gian, rồi tra logs theo trace ID để đọc thông tin lỗi liên quan. Mỗi công cụ thực hiện một phần việc: OpenTelemetry tạo và chuyển dữ liệu, Collector vận chuyển và xử lý, backend lưu và truy vấn, giao diện giúp con người phân tích.

Nếu trace đã đến Collector nhưng không xuất hiện trên giao diện, cần kiểm tra lần lượt endpoint exporter, trạng thái pipeline, lỗi gửi dữ liệu, backend ingest, khoảng thời gian truy vấn và bộ lọc của giao diện. Không nên kết luận instrumentation bị lỗi chỉ từ việc dashboard chưa hiển thị dữ liệu.

## Những điểm cần kiểm tra khi triển khai

- Xác nhận mỗi ứng dụng có service.name ổn định và resource attributes phản ánh đúng phiên bản, namespace, môi trường.
- Kiểm tra spans được nối qua các dịch vụ và log có trace_id/span_id khi context tồn tại.
- Xác minh Collector nhận được từng tín hiệu và exporter gửi thành công đến đúng backend.
- Kiểm tra backend đã lưu dữ liệu, truy vấn được và giao diện đang dùng đúng datasource, khoảng thời gian, bộ lọc.
- Đặt sampling, retention và giới hạn cardinality theo nhu cầu chẩn đoán, ngân sách và tải thực tế.
- Bảo vệ endpoint OTLP bằng mạng phù hợp, TLS và xác thực; lọc hoặc che dữ liệu nhạy cảm trước khi lưu.
- Theo dõi chính Collector và backend để phát hiện hàng đợi tăng, lỗi export, thiếu dung lượng hoặc độ trễ ingest.

Một triển khai OpenTelemetry hoàn chỉnh vì thế cần được đánh giá xuyên suốt từ instrumentation đến giao diện phân tích. OpenTelemetry chuẩn hóa cách tạo và vận chuyển telemetry; Collector quản lý luồng tiếp nhận và chuyển tiếp; backend đảm nhiệm lưu trữ, truy vấn; giao diện phân tích hỗ trợ chẩn đoán và vận hành. Hiểu đúng ranh giới này giúp thiết kế hệ thống quan sát có thể thay đổi backend mà ít phải sửa ứng dụng, đồng thời bảo đảm dữ liệu thực sự hữu ích khi cần điều tra sự cố.
