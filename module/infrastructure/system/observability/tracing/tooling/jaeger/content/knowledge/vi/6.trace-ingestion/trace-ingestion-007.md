# Giới hạn tín hiệu: gửi trace vào Jaeger và định tuyến log, metric đến kho phù hợp

OpenTelemetry có thể thu thập ba loại telemetry phổ biến: **traces**, **metrics** và **logs**. Cả ba có thể được truyền qua OTLP, nhưng việc dùng chung giao thức không có nghĩa mọi backend đều lưu và truy vấn được cả ba loại dữ liệu. Jaeger v2 là backend tập trung vào distributed tracing: nó tiếp nhận span, lưu trace và cung cấp API/UI để tìm kiếm, phân tích đường đi của request. Log và metric cần được chuyển đến hệ thống lưu trữ, truy vấn và cảnh báo được thiết kế cho từng loại dữ liệu.

Trong một kiến trúc quan sát tốt, ứng dụng có thể instrument bằng OpenTelemetry SDK và gửi telemetry đến OpenTelemetry Collector. Collector phân loại theo signal rồi định tuyến từng loại đến backend phù hợp:

- **Traces** đi đến Jaeger để xem trace, span, quan hệ cha-con và thời gian xử lý.
- **Logs** đi đến hệ thống log như Loki, Elasticsearch hoặc OpenSearch để tìm kiếm sự kiện và nội dung log.
- **Metrics** đi đến Prometheus, Mimir hoặc một metrics backend tương thích để lưu chuỗi thời gian, truy vấn và cảnh báo.

Điểm cần giữ rõ là Jaeger không phải kho log hoặc kho metrics tổng quát. Không nên gửi log và metric vào Jaeger rồi kỳ vọng chúng xuất hiện như dữ liệu trace trong Jaeger UI. Hãy dùng Collector để tiếp nhận telemetry và tách thành các pipeline độc lập theo signal.

## Ba loại signal trả lời ba câu hỏi khác nhau

| Signal | Dữ liệu chính | Câu hỏi vận hành | Backend phù hợp |
| --- | --- | --- | --- |
| **Trace** | Trace ID, span, thời lượng, parent, attributes, events và links | Một request đã đi qua dịch vụ nào? Chặng nào chậm hoặc lỗi? | Jaeger |
| **Log** | Timestamp, severity, body, attributes và resource | Sự kiện nào đã xảy ra? Thông báo lỗi hoặc chi tiết tại thời điểm đó là gì? | Loki, Elasticsearch, OpenSearch hoặc dịch vụ log |
| **Metric** | Giá trị đo theo thời gian, dimensions/labels và temporality | Lưu lượng, lỗi, độ trễ hoặc mức sử dụng tài nguyên đang thay đổi ra sao? | Prometheus, Mimir, Thanos hoặc metrics backend tương thích |

### Traces

Trace mô tả đường đi của một request hoặc một công việc qua nhiều thành phần. Mỗi span biểu diễn một thao tác với thời gian bắt đầu, thời lượng, trạng thái, attributes và quan hệ với span khác. Jaeger dùng trace ID để nhóm các span và giúp người vận hành xem timeline, tìm span lỗi, xác định dependency hoặc phân tích critical path.

Trace phù hợp cho điều tra một request cụ thể. Khi metric cho thấy P95 tăng, người vận hành có thể mở trace để tìm service hoặc thao tác gây ra độ trễ. Khi log có lỗi, trace ID giúp tìm các span liên quan đến request đó.

### Logs

Log ghi lại sự kiện và nội dung mô tả. Một bản ghi có thể chứa timestamp, severity, body, resource attributes và các thuộc tính như mã HTTP, tên component hoặc mã lỗi. Log hữu ích khi cần biết thông báo cụ thể, stack trace, kết quả kiểm tra hoặc một sự kiện nghiệp vụ.

Log có thể được liên kết với trace bằng cách ghi **trace_id** và **span_id** vào log record. Khi người vận hành mở một span, họ có thể dùng hai giá trị này để tìm log tương ứng trong log backend. Đây là liên kết giữa hai hệ thống; Jaeger không trở thành nơi lưu log chỉ vì log có trace ID.

### Metrics

Metric là số đo được tổng hợp theo thời gian, ví dụ số request mỗi giây, tỷ lệ lỗi, histogram độ trễ, CPU, bộ nhớ hoặc số message trong queue. Metrics backend lưu các chuỗi thời gian và cho phép truy vấn theo label, tạo dashboard và đặt alert.

Metrics thích hợp để phát hiện xu hướng và cảnh báo liên tục. Một metric như request rate có thể cho thấy vấn đề đang lan rộng; trace sau đó giúp tìm nguyên nhân trong một request cụ thể. Metric không giữ đầy đủ nội dung của từng request như trace hoặc log.

## Vì sao không định tuyến mọi signal vào Jaeger

Jaeger v2 được xây dựng trên OpenTelemetry Collector và có thể dùng các thành phần Collector trong pipeline. Tuy nhiên, chức năng sản phẩm của Jaeger vẫn tập trung vào trace: Jaeger Storage Extension lưu trace và Jaeger Query Extension truy vấn trace. Giao diện Jaeger UI cũng được thiết kế để tìm kiếm và phân tích trace.

OTLP là giao thức truyền tải hỗ trợ traces, metrics và logs. Một OTLP receiver trong một bản phân phối OpenTelemetry Collector có thể tiếp nhận nhiều signal, nhưng khả năng tiếp nhận ở receiver không chứng minh backend phía sau có thể lưu và truy vấn tất cả các signal đó. Cần xem các receiver, processor, exporter và extension thực sự có trong bản phân phối đang chạy.

Đối với Jaeger:

- Cấu hình pipeline **traces** để nhận span qua OTLP và ghi bằng Jaeger storage exporter hoặc chuyển tiếp đến backend trace.
- Không cấu hình log hoặc metric như thể chúng là span; không đổi tên log record hay metric point thành span để đưa vào Jaeger.
- Định tuyến logs và metrics qua một OpenTelemetry Collector phù hợp đến log/metrics backend.
- Nếu cần metrics từ trace, dùng Span Metrics Connector hoặc một thành phần tạo metric tương ứng trong Collector, rồi gửi metric được tạo ra đến metrics backend.

Việc tách signal giúp tránh nhầm lẫn giữa telemetry được nhận và telemetry được lưu. Nó cũng cho phép mỗi backend áp dụng retention, indexing, quyền truy cập và chính sách dung lượng phù hợp.

## Kiến trúc định tuyến signal

Một mô hình thường dùng là ứng dụng gửi OTLP đến Collector gateway. Collector có ba pipeline độc lập:

~~~mermaid
flowchart TD
    A["Ứng dụng và OpenTelemetry SDK"] -->|"OTLP"| B["OpenTelemetry Collector gateway"]
    B --> T["Pipeline traces"]
    B --> L["Pipeline logs"]
    B --> M["Pipeline metrics"]
    T -->|"OTLP traces"| J["Jaeger v2"]
    J --> JS[("Jaeger trace storage")]
    J --> UI["Jaeger UI / Query API"]
    L -->|"OTLP logs"| LB["Log backend"]
    LB --> LQ["Log search / dashboard"]
    M -->|"Prometheus scrape hoặc OTLP"| MB["Metrics backend"]
    MB --> MD["Metrics dashboard / alerts"]
~~~

Collector gateway có thể xử lý nhiều signal từ cùng một receiver, nhưng mỗi pipeline chỉ khai báo signal tương ứng. Pipeline traces có exporter gửi đến Jaeger; pipeline logs có exporter gửi đến log backend; pipeline metrics có exporter hoặc Prometheus exporter phục vụ metrics backend.

Có hai cách bố trí thường gặp:

1. **Ứng dụng gửi thẳng trace đến Jaeger, log/metric gửi đến Collector hoặc backend riêng.** Cách này đơn giản khi chỉ cần trace backend và ứng dụng đã có cấu hình exporter riêng cho từng signal.
2. **Ứng dụng gửi cả ba signal đến Collector gateway.** Collector áp dụng chính sách tập trung, xử lý metadata và định tuyến signal đến nhiều backend. Cách này hữu ích khi muốn quản lý endpoint, retry, batching và bảo mật tại một lớp chung.

Trong hệ thống nhiều node, Collector có thể chạy dạng agent gần ứng dụng và gateway tập trung. Agent thu nhận telemetry tại node/Pod rồi chuyển đến gateway; gateway thực hiện định tuyến đến Jaeger, log backend và metrics backend. Cần tránh tạo nhiều lớp queue không cần thiết vì mỗi lớp đều làm tăng độ trễ và điểm cần giám sát.

## Cấu hình Jaeger v2 chỉ nhận và lưu trace

Ví dụ sau minh họa Jaeger v2 all-in-one với OTLP receiver, memory storage và Jaeger query extension. Đây là cấu hình local để thử nghiệm đường đi của trace:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      traces_local:
        memory:
          max_traces: 100000
  jaeger_query:
    storage:
      traces: traces_local
    grpc:
      endpoint: 0.0.0.0:16685
    http:
      endpoint: 0.0.0.0:16686

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: traces_local

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
~~~

Pipeline trên chỉ khai báo **traces**. Ứng dụng gửi trace qua OTLP gRPC ở cổng 4317 hoặc OTLP HTTP ở cổng 4318. Jaeger ghi span vào backend traces_local; query extension phục vụ UI ở cổng 16686 và gRPC query ở cổng 16685.

Memory storage chỉ giữ dữ liệu trong bộ nhớ của tiến trình và mất khi Jaeger dừng. Khi triển khai thật, thay bằng backend trace bền vững được hỗ trợ và cấu hình phù hợp với yêu cầu dung lượng, retention và khả năng truy vấn.

Nếu muốn nhận cả logs và metrics trong cùng một gateway, hãy dùng một bản phân phối OpenTelemetry Collector có các component phù hợp cho cả ba signal. Đừng giả định mọi component có trong Collector Contrib đều được đóng gói trong binary Jaeger.

## Cấu hình Collector gateway để tách traces, logs và metrics

Ví dụ dưới đây dùng một bản phân phối **OpenTelemetry Collector Contrib**. Collector nhận OTLP gRPC/HTTP từ ứng dụng, chuyển traces đến Jaeger, logs đến Loki qua OTLP HTTP và xuất metrics thành endpoint Prometheus để Prometheus scrape.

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
    limit_percentage: 75
    spike_limit_percentage: 15
  batch:
    timeout: 1s
    send_batch_size: 1024

exporters:
  otlp/jaeger:
    endpoint: jaeger:4317
    tls:
      insecure: true

  otlphttp/loki:
    endpoint: http://loki:3100/otlp

  prometheus:
    endpoint: 0.0.0.0:8889

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/jaeger]

    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlphttp/loki]

    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [prometheus]
~~~

Đây là cấu hình minh họa cho một gateway trong mạng thử nghiệm. Các tên host **jaeger** và **loki** phải phân giải được từ Collector. Tùy phiên bản Collector và backend, cần kiểm tra component exporter có được đóng gói trong distribution hay không và endpoint OTLP mà backend yêu cầu.

### Đọc cấu hình theo từng signal

| Phần cấu hình | Vai trò |
| --- | --- |
| **receivers.otlp** | Tiếp nhận OTLP gRPC và HTTP từ SDK hoặc agent. |
| **processors.memory_limiter** | Bảo vệ Collector khi bộ nhớ tăng cao; dữ liệu bị từ chối cần được theo dõi qua log và telemetry của Collector. |
| **processors.batch** | Gom telemetry để giảm số lần gửi và tăng hiệu quả truyền tải. |
| **pipelines.traces** | Chỉ chứa trace và gửi đến Jaeger qua OTLP gRPC. |
| **pipelines.logs** | Chỉ chứa log và gửi đến Loki qua OTLP HTTP. |
| **pipelines.metrics** | Chỉ chứa metric và expose endpoint Prometheus để Prometheus scrape. |

Một receiver có thể được dùng trong nhiều pipeline. Collector phân biệt signal theo kiểu dữ liệu và pipeline; việc cùng dùng receiver không làm logs hoặc metrics biến thành traces.

Trong ví dụ, **tls.insecure: true** chỉ phù hợp với mạng local hoặc môi trường thử nghiệm không dùng TLS. Khi truyền dữ liệu qua mạng không tin cậy, hãy cấu hình TLS với CA/chứng thư thích hợp và không bật chế độ insecure.

### Cấu hình Prometheus scrape

Prometheus cần scrape endpoint mà Collector Prometheus exporter cung cấp. Ví dụ cấu hình rút gọn:

~~~yaml
scrape_configs:
  - job_name: otel-gateway
    static_configs:
      - targets: ["otel-gateway:8889"]
~~~

Prometheus phải truy cập được host và port 8889 của Collector gateway. Trong Kubernetes, expose endpoint này bằng Service nội bộ phù hợp; không công khai endpoint metrics nếu không cần thiết.

Prometheus exporter tạo metrics endpoint từ dữ liệu metric Collector nhận được. Nó không lưu dữ liệu thay cho Prometheus; Prometheus vẫn là thành phần scrape, lưu time series, thực hiện truy vấn và đánh giá alert.

### Định tuyến logs đến Loki

Loki hỗ trợ tiếp nhận log theo OTLP HTTP. Trong ví dụ, endpoint base của exporter là **http://loki:3100/otlp**; exporter OTLP HTTP bổ sung đường dẫn signal tương ứng. Cần đối chiếu endpoint với phiên bản Loki và cấu hình gateway thực tế.

Log record nên giữ resource attributes như **service.name**, namespace, môi trường và workload để có thể tìm theo service hoặc deployment. Có thể giữ trace ID và span ID làm structured metadata để chuyển từ log sang trace. Tránh biến mọi giá trị thay đổi liên tục như user ID, request ID hoặc trace ID thành Loki label có cardinality cao; dùng structured metadata hoặc nội dung log theo khả năng của backend.

Nếu tổ chức dùng Elasticsearch hoặc OpenSearch, thay exporter Loki bằng exporter phù hợp với backend và distribution đang dùng. Giữ nguyên nguyên tắc: pipeline logs chỉ định tuyến log record, không gửi chúng vào Jaeger storage exporter.

## Cấu hình ứng dụng gửi từng signal

Ứng dụng có thể dùng cùng OTLP endpoint của Collector gateway, nhưng mỗi SDK/provider phải được cấu hình đúng signal và protocol. Ví dụ gửi traces bằng OTLP gRPC:

~~~bash
OTEL_SERVICE_NAME=checkout-api
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-gateway:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
~~~

Các biến môi trường trên là ví dụ cho ứng dụng chạy trong cùng mạng với gateway không dùng TLS. Với endpoint OTLP HTTP/protobuf, dùng cổng 4318 và protocol **http/protobuf**. Trong môi trường có TLS, cấu hình chứng thư và endpoint HTTPS theo chính sách triển khai.

OpenTelemetry SDK có thể cấu hình exporter riêng cho traces, metrics và logs nếu cần endpoint hoặc chính sách khác nhau. Các biến chung **OTEL_EXPORTER_OTLP_ENDPOINT** và **OTEL_EXPORTER_OTLP_PROTOCOL** là mặc định chung; biến có hậu tố signal như **OTEL_EXPORTER_OTLP_TRACES_ENDPOINT**, **OTEL_EXPORTER_OTLP_METRICS_ENDPOINT** và **OTEL_EXPORTER_OTLP_LOGS_ENDPOINT** cho phép cấu hình riêng từng signal. Cần kiểm tra hỗ trợ của SDK ngôn ngữ đang dùng.

Không phải ứng dụng nào cũng phát cả ba signal. Một service có thể tạo trace và log nhưng không tạo metric; service khác có thể xuất metric runtime mà không tạo span cho từng thao tác. Collector chỉ định tuyến dữ liệu thực sự được gửi đến receiver.

## Liên kết logs, metrics và traces

Ba signal có giá trị cao hơn khi có thể chuyển từ một loại dữ liệu sang loại khác:

1. Metric cảnh báo tỷ lệ lỗi hoặc P95 của một service tăng.
2. Dashboard cho biết service và khoảng thời gian xảy ra bất thường.
3. Người vận hành mở trace trong Jaeger để tìm span có thời lượng cao hoặc trạng thái lỗi.
4. Trace ID và span ID từ span được dùng để tìm log record tương ứng trong Loki hoặc log backend.
5. Log cung cấp thông báo lỗi, stack trace hoặc chi tiết sự kiện giúp xác nhận nguyên nhân.

Để liên kết được:

- Dùng **service.name** nhất quán giữa resource của trace, log và metric.
- Bảo đảm log record có **trace_id** và **span_id** khi log được tạo trong context của span hiện hành.
- Giữ timestamp và resource attributes phù hợp để đối chiếu cùng một request.
- Nếu backend hỗ trợ, tạo liên kết từ dashboard hoặc log viewer sang Jaeger UI theo trace ID.
- Tránh đưa dữ liệu cá nhân, token hoặc payload nhạy cảm vào trace/log chỉ để tiện tương quan.

### Metrics sinh ra từ trace

Một số hệ thống cần RED metrics (request rate, error rate, duration) từ span. Có thể dùng **Span Metrics Connector** trong một OpenTelemetry Collector distribution hỗ trợ connector này. Connector đọc trace và tạo metric tổng hợp; metric sau đó đi vào pipeline metrics và được xuất đến Prometheus hoặc metrics backend.

Mô hình logic:

~~~mermaid
flowchart LR
    A["Trace pipeline"] --> B["Span Metrics Connector"]
    B --> C["Metrics pipeline"]
    C --> D["Prometheus / Mimir"]
    A --> E["Jaeger"]
~~~

Đây là metric được suy ra từ span, không phải một bản sao trace được lưu trong Jaeger. Cần chọn dimensions có giới hạn, ví dụ service, operation, HTTP method và status class. Không dùng trace ID, user ID hoặc request ID làm metric label vì cardinality sẽ tăng rất nhanh và làm metrics backend tốn tài nguyên.

Span Metrics Connector có thể cần được cấu hình histogram buckets, dimensions và aggregation phù hợp với phiên bản Collector. Nếu connector không có trong bản distribution đang chạy, Collector sẽ báo lỗi khi khởi động; hãy chọn distribution có component đó hoặc dùng giải pháp tạo metric khác.

## Giới hạn, batching và back-pressure

Định tuyến signal riêng không loại bỏ các giới hạn tài nguyên. Traces, logs và metrics cùng đi qua một Collector có thể tranh chấp CPU, bộ nhớ, network và queue. Một đợt log tăng đột biến có thể ảnh hưởng đến khả năng tiếp nhận trace nếu không theo dõi và phân bổ tài nguyên.

Một số nguyên tắc:

- Dùng **memory_limiter** và batch processor trong từng pipeline phù hợp; theo dõi số liệu bị từ chối và queue.
- Tách Collector gateway theo signal hoặc theo nhóm workload khi mức tải và chính sách vận hành khác nhau.
- Cấu hình retry, sending queue và persistent queue nếu yêu cầu chịu lỗi restart; kiểm tra thành phần exporter có hỗ trợ và hành vi xác nhận dữ liệu thực tế.
- Không giả định queue trong bộ nhớ là nơi lưu bền vững. Khi tiến trình bị OOM hoặc restart, dữ liệu chưa gửi có thể mất.
- Đặt giới hạn kích thước request, batch, queue và memory dựa trên lưu lượng đo được.
- Theo dõi từng backend độc lập: trace storage latency, log ingestion errors, metrics scrape failures và Collector exporter queue.

Jaeger storage có thể bị nghẽn trong khi Loki và Prometheus vẫn khỏe, hoặc ngược lại. Vì vậy, không nên dùng trạng thái HTTP của một gateway làm bằng chứng rằng cả ba backend đã lưu dữ liệu thành công.

## Chẩn đoán khi một signal không xuất hiện

| Triệu chứng | Những điểm cần kiểm tra |
| --- | --- |
| Trace không có trong Jaeger nhưng log vẫn có | Kiểm tra traces pipeline, OTLP endpoint của Jaeger, sampling, Jaeger storage exporter và query storage. |
| Log có trong Collector nhưng không có trong Loki | Kiểm tra logs pipeline, exporter OTLP HTTP, URL /otlp, quyền ghi, TLS và log ingestion của Loki. |
| Metrics không xuất hiện trong Prometheus | Kiểm tra metrics pipeline, Prometheus exporter endpoint, scrape target, network và lỗi scrape. |
| Chỉ một signal bị mất khi gateway quá tải | Kiểm tra queue và exporter của từng pipeline, memory limiter, CPU/memory limit và retry. |
| Trace và log không liên kết được | Kiểm tra propagation, log correlation có trace_id/span_id và service.name nhất quán. |
| Metrics từ trace có cardinality quá cao | Kiểm tra dimensions của Span Metrics Connector và loại bỏ ID duy nhất khỏi label. |
| Collector khởi động lỗi vì component không tồn tại | Xác nhận distribution và phiên bản có chứa receiver, processor, connector hoặc exporter được khai báo. |

Quy trình điều tra nên đi từ nguồn đến đích:

1. Xác nhận ứng dụng thực sự phát signal cần tìm và endpoint/protocol tương ứng đúng.
2. Xác nhận OTLP receiver của Collector nhận signal; đọc log và telemetry nội bộ của Collector.
3. Xác định pipeline nào xử lý signal đó và processor nào có thể lọc hoặc từ chối dữ liệu.
4. Kiểm tra exporter, queue, retry và endpoint của backend đích.
5. Kiểm tra backend trực tiếp: Jaeger query theo trace ID, Loki query theo service/trace ID, hoặc Prometheus query theo metric name và labels.
6. So sánh timestamp sự kiện với thời điểm ingest để phân biệt dữ liệu mất với dữ liệu đến muộn.

Nếu chỉ trace bị thiếu, kiểm tra Jaeger và traces pipeline. Nếu logs và metrics vẫn đến backend của chúng, không cần thay đổi định tuyến hai signal đó. Nếu mọi signal cùng mất, kiểm tra receiver, mạng, xác thực hoặc trạng thái chung của Collector gateway.

## Thực hành tốt khi thiết kế signal routing

- Xác định rõ nơi lưu và truy vấn cho từng signal trước khi cấu hình receiver.
- Dùng Jaeger cho trace và chọn log/metrics backend theo khả năng truy vấn, retention, quy mô và yêu cầu vận hành.
- Dùng OpenTelemetry Collector làm lớp tiếp nhận và định tuyến khi muốn quản lý nhiều signal tập trung.
- Tạo pipeline riêng cho traces, logs và metrics; dùng cùng receiver khi phù hợp nhưng giữ exporter và backend đúng signal.
- Chuẩn hóa resource attributes, nhất là **service.name**, môi trường và workload.
- Liên kết log với trace bằng trace ID/span ID; dùng metric để phát hiện xu hướng và trace để điều tra request cụ thể.
- Theo dõi queue, retry, drop, memory và lỗi exporter theo từng pipeline.
- Bảo vệ từng backend bằng TLS, xác thực và phân quyền phù hợp; trace và log có thể chứa thông tin nhạy cảm.
- Kiểm tra component availability trong bản Collector distribution trước khi đưa cấu hình vào triển khai.

## Tài liệu tham khảo

- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [OpenTelemetry – Signals](https://opentelemetry.io/docs/concepts/signals/)
- [OpenTelemetry Collector – Configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Collector – Exporters](https://opentelemetry.io/docs/collector/components/exporter/)
- [Grafana Loki – OpenTelemetry](https://grafana.com/docs/loki/latest/send-data/otel/)
- [Prometheus – OpenTelemetry](https://prometheus.io/docs/guides/opentelemetry/)
