# Tích hợp hệ số đo Prometheus và khác biệt mô hình dữ liệu

Prometheus và OpenTelemetry đều hỗ trợ thu thập metrics, nhưng chúng mô hình hóa và vận chuyển dữ liệu theo những cách khác nhau. Prometheus thường scrape một endpoint theo chu kỳ và lưu các time series được xác định bởi metric name cùng label set. OpenTelemetry mô hình hóa measurement thông qua instrument, metric data point, Resource, instrumentation scope, attributes, aggregation và temporality; dữ liệu thường được export qua OTLP.

Khi tích hợp Prometheus với ứng dụng Java/Spring Boot, cần quyết định nơi metrics được tạo, nơi scrape hoặc nhận OTLP, và cách chuyển đổi dữ liệu giữa hai mô hình. Nếu chỉ nhìn thấy cùng một con số trên dashboard, chưa thể kết luận metric có cùng semantics. Counter, histogram, labels, Resource attributes, temporality và exemplars có thể thay đổi ý nghĩa khi đi qua bridge hoặc exporter.

Trong module **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, traces, metrics và logs được thu thập từ Java/Spring Boot và chuyển qua Collector. Bài này tập trung vào Prometheus metrics integration, khác biệt data model và các lựa chọn kiến trúc để duy trì metric identity, cardinality và khả năng liên kết metrics với traces.

## 1. Hai mô hình metrics ở góc nhìn tổng quan

Prometheus thường xem metric là một tập time series. Mỗi series được xác định bởi metric name và tập labels; mỗi sample có timestamp và value. Prometheus server chủ động scrape endpoint của target theo chu kỳ.

OpenTelemetry xem metric là dữ liệu được tạo bởi instrument trong một instrumentation scope và Resource. Data point có attributes, timestamp, value và các trường aggregation-specific. SDK thường tổng hợp measurements trong một khoảng thời gian rồi export qua OTLP.

| Khía cạnh | Prometheus | OpenTelemetry Metrics |
|---|---|---|
| Định danh dữ liệu | Metric name + label set | Metric name + Resource + attributes + scope |
| Thu thập phổ biến | Pull/scrape | Push/export theo reader hoặc collector pipeline |
| Đơn vị | Thường thể hiện trong tên và metadata | Unit là metadata riêng của metric |
| Counter | Sample tăng đơn điệu, thường có hậu tố _total | Counter instrument với aggregation và temporality |
| Histogram | Bucket series, sum và count; có native histogram tùy cấu hình | Histogram data point với explicit hoặc exponential buckets |
| Nguồn identity | Target labels và metric labels | Resource attributes và data point attributes |
| Liên kết trace | Exemplars nếu được hỗ trợ | Exemplar mang trace context khi có |

Hai mô hình có thể biểu diễn nhiều loại measurement tương tự, nhưng mapping không phải lúc nào cũng một-một. Cần xác định semantics trước khi chọn exporter hoặc receiver.

## 2. Prometheus scrape model

Trong mô hình pull, Prometheus server định kỳ gọi HTTP endpoint của target, thường là đường dẫn metrics. Target trả về các metric families theo exposition format được hỗ trợ.

~~~mermaid
flowchart LR
    APP[Spring Boot app] --> ENDPOINT[/actuator/prometheus]
    PROM[Prometheus server] -->|HTTP scrape| ENDPOINT
    PROM --> TSDB[Prometheus TSDB]
    GRAF[Dashboard and alert rules] --> TSDB
~~~

Ưu điểm của scrape model:

- Prometheus kiểm soát chu kỳ thu thập.
- Target không cần biết địa chỉ của Prometheus server.
- Prometheus có thể phát hiện target down qua trạng thái scrape.
- Service discovery và scrape labels hỗ trợ quản lý nhiều target.

Giới hạn:

- Target phải expose endpoint có thể truy cập từ Prometheus.
- Firewall, service discovery, authentication và TLS phải được cấu hình đúng.
- Nếu scrape interval dài, dữ liệu không phản ánh thay đổi tức thời.
- Target cần xử lý request scrape; scrape quá dày hoặc endpoint quá nặng có thể tạo overhead.

Scrape status của target và metric nghiệp vụ là hai dữ liệu khác nhau. Một target có thể scrape thành công nhưng metric application bị thiếu; ngược lại target có thể down nên không có sample mới.

## 3. OpenTelemetry OTLP push model

Với OTLP, ứng dụng hoặc Collector export metrics tới endpoint nhận telemetry. SDK có thể dùng PeriodicExportingMetricReader để thu thập và gửi metric data theo chu kỳ. Collector cũng có thể nhận OTLP metrics rồi xử lý và export tới backend.

~~~mermaid
flowchart LR
    APP[Spring Boot + OTel SDK] -->|OTLP metrics| COL[OpenTelemetry Collector]
    COL --> PROC[Processors and routing]
    PROC --> PROM[Prometheus-compatible backend]
    PROC --> OTHER[Other metrics backend]
~~~

Ưu điểm:

- Ứng dụng không cần expose một endpoint scrape riêng cho mỗi backend.
- Collector có thể tập trung authentication, batching, routing và transformation.
- Một nguồn OTLP có thể được chuyển tới nhiều backend theo policy.
- Resource attributes được truyền cùng telemetry theo data model OpenTelemetry.

Đánh đổi:

- Sender phải biết endpoint và credential của receiver.
- Retry, queue, timeout và network outage cần được quản lý.
- Reader/export interval ảnh hưởng độ trễ và lượng export.
- Nếu backend chỉ hỗ trợ Prometheus scrape, cần thêm một endpoint exporter hoặc bridge tương thích.

Prometheus scrape và OTLP push không phải hai giao thức có thể hoán đổi chỉ bằng cách thay URL. Chúng có lifecycle, failure handling và data model khác nhau.

## 4. Metrics của Spring Boot qua Micrometer

Spring Boot Actuator thường tích hợp Micrometer để thu thập metrics cho HTTP server, JVM, process, datasource và application code. Khi có Prometheus registry, ứng dụng có thể expose endpoint như /actuator/prometheus.

Ví dụ cấu hình endpoint:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    prometheus:
      access: read-only
~~~

Ví dụ chỉ minh họa cách expose endpoint. Quyền truy cập, authentication, network policy và cú pháp access control phụ thuộc Spring Boot/Actuator version. Không expose endpoint metrics công khai nếu endpoint có thể tiết lộ thông tin nội bộ.

Thêm Prometheus registry phù hợp với version Micrometer/Spring Boot đang dùng. Không tự chọn một version registry độc lập mà chưa kiểm tra BOM của Spring Boot và dependency graph.

Với Gradle, dependency thường dùng là:

~~~kotlin
runtimeOnly("io.micrometer:micrometer-registry-prometheus")
~~~

Spring Boot dependency management thường quản lý version của Micrometer registry. Nếu dự án không dùng Spring Boot BOM, hãy pin version registry tương thích với Micrometer core. Endpoint chỉ xuất hiện khi registry được đưa vào runtime classpath và Actuator endpoint được expose.

Nếu ứng dụng đã dùng Micrometer, cần quyết định Micrometer là nguồn tạo metrics chính, OpenTelemetry SDK là nguồn chính, hay hai hệ thống được bridge có chủ đích. Không bật hai instrumentation cùng đo một request và export cùng metric family mà không có kế hoạch chống trùng.

## 5. Tích hợp Micrometer và OpenTelemetry

Micrometer và OpenTelemetry đều cung cấp API metrics nhưng có abstraction và lifecycle riêng. Có thể kết hợp theo một số cách:

1. Micrometer tạo metrics và Prometheus registry expose scrape endpoint.
2. Micrometer metrics được export bằng OTLP registry của Micrometer nếu phiên bản và kiến trúc dự án hỗ trợ.
3. OpenTelemetry API/SDK tạo metrics trực tiếp, còn Micrometer tiếp tục phục vụ các thư viện hoặc module chưa chuyển đổi.
4. Collector scrape endpoint Prometheus và nhận OTLP từ các ứng dụng khác trong cùng hệ thống.

Micrometer OTLP registry là một đường export của Micrometer; không mặc định hiểu rằng meter đã được đăng ký vào OpenTelemetry SDK MeterProvider trong cùng JVM. Nếu dùng một bridge hoặc integration khác để nối hai API, xác minh đúng component và version đang triển khai. Kiểm tra loại instrument, aggregation, naming, unit và Resource mapping sau chuyển đổi.

Nếu dùng hai API song song trong giai đoạn migration, đặt quy tắc ownership theo metric family hoặc subsystem. Ví dụ HTTP server metrics chỉ do một instrumentation tạo; business metric do một API owner tạo; không để cả Agent và Micrometer tạo hai bộ HTTP duration metrics tương đương.

## 6. Prometheus receiver trong OpenTelemetry Collector

Collector có thể scrape Prometheus targets thông qua Prometheus receiver. Receiver dùng cấu hình scrape tương tự Prometheus để lấy metrics từ endpoint, sau đó đưa dữ liệu vào Collector pipeline.

Ví dụ cấu hình minh họa:

~~~yaml
receivers:
  prometheus:
    config:
      scrape_configs:
        - job_name: spring-boot
          scrape_interval: 15s
          metrics_path: /actuator/prometheus
          static_configs:
            - targets: ["checkout-api:8080"]

processors:
  batch:

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    metrics:
      receivers: [prometheus]
      processors: [batch]
      exporters: [debug]
~~~

Đây là ví dụ cấu hình Collector Contrib hoặc distribution có Prometheus receiver. Kiểm tra component có trong binary đang triển khai và validate bằng đúng phiên bản. Endpoint target phải phân giải được từ network namespace của Collector; tên service trong ví dụ chỉ là địa chỉ minh họa.

Prometheus receiver giúp gom scrape configuration về Collector. Khi Collector scrape target, Collector là bên thực hiện pull. Điều này khác với ứng dụng chủ động gửi OTLP tới Collector.

## 7. Expose OpenTelemetry metrics cho Prometheus scrape

Một lựa chọn khác là ứng dụng dùng OpenTelemetry SDK để tạo metrics, sau đó expose chúng qua Prometheus exporter endpoint. Prometheus scrape endpoint này như một target thông thường.

~~~mermaid
flowchart LR
    APP[Spring Boot + OTel SDK] --> EXP[Prometheus metrics exporter]
    PROM[Prometheus server] -->|scrape| EXP
    PROM --> DB[Prometheus TSDB]
~~~

Exporter chuyển OpenTelemetry metric data sang Prometheus exposition format. Việc chuyển đổi có thể thay đổi metric name, unit suffix, temporality, histogram representation và Resource attributes theo mapping của exporter.

Chọn một exporter version tương thích với OpenTelemetry SDK và kiểm tra trạng thái hỗ trợ của component trong Java ecosystem. Không giả định exporter có cùng feature set với OTLP exporter hoặc hỗ trợ tất cả data types của Prometheus.

Nếu đã có Collector ở giữa, cân nhắc để ứng dụng export OTLP tới Collector thay vì mở thêm endpoint scrape trực tiếp; quyết định phụ thuộc topology, quyền truy cập và cách tổ chức vận hành.

## 8. Prometheus nhận OTLP trực tiếp

Một số phiên bản Prometheus hỗ trợ nhận OTLP metrics qua OTLP receiver khi tính năng tương ứng được bật. Cách này cho phép ứng dụng hoặc Collector gửi OTLP trực tiếp tới Prometheus mà không cần expose endpoint scrape ở target. Ở các phiên bản yêu cầu feature flag, cần bật receiver theo tài liệu server, ví dụ tùy chọn web.enable-otlp-receiver.

~~~mermaid
flowchart LR
    APP[Spring Boot + OTel SDK] -->|OTLP HTTP| PROM[Prometheus OTLP receiver]
    PROM --> TSDB[Prometheus TSDB]
~~~

Khả năng này phụ thuộc Prometheus version, cấu hình server và feature maturity của bản đang triển khai. Kiểm tra tài liệu của đúng phiên bản, endpoint OTLP và protocol được hỗ trợ; không giả định OTLP/gRPC được nhận nếu server chỉ cung cấp OTLP/HTTP. Kiểm tra thêm cách Resource attributes được chuyển thành labels.

Không giả định OTLP receiver tự bật trong mọi bản Prometheus. Trong môi trường production, xác nhận feature flag, authentication/TLS, ingest limits và behavior khi server restart trước khi chọn đường này.

## 9. Export OTLP metrics từ Collector sang Prometheus-compatible backend

Nếu ứng dụng gửi OTLP tới Collector, Collector có thể chuyển metrics tới backend Prometheus-compatible bằng exporter được distribution hỗ trợ. Tùy kiến trúc, exporter có thể expose Prometheus scrape endpoint hoặc gửi theo Prometheus Remote Write.

| Đường đi | Bên chủ động gửi | Backend nhận |
|---|---|---|
| Collector Prometheus exporter | Prometheus scrape Collector | Exposition endpoint |
| Collector Prometheus Remote Write exporter | Collector gửi HTTP write request | Remote Write receiver |
| Collector OTLP exporter | Collector gửi OTLP | OTLP receiver |

Tên component và trạng thái hỗ trợ thay đổi theo Collector distribution/version. Kiểm tra exporter có trong binary, cấu hình endpoint/authentication và các giới hạn data model trước khi triển khai. Không lấy cấu hình của Prometheus exporter làm cấu hình cho Remote Write exporter; đây là hai luồng vận chuyển khác nhau.

## 10. Chọn kiến trúc tích hợp

| Kiến trúc | Phù hợp khi | Điểm cần chú ý |
|---|---|---|
| Prometheus scrape Spring Actuator | Ứng dụng đã dùng Micrometer và Prometheus | Quản lý scrape config, endpoint security và label mapping |
| Collector Prometheus receiver | Muốn tập trung scrape và routing qua Collector | Collector phải truy cập được target và có receiver component |
| OTel SDK → Collector OTLP | Muốn chuẩn hóa telemetry theo OpenTelemetry | Quản lý OTLP endpoint, queue, retry và Resource |
| OTel Prometheus exporter → Prometheus scrape | Cần expose OTel metrics theo pull model | Kiểm tra exporter mapping và endpoint lifecycle |
| Collector → Remote Write | Muốn Collector chuyển OTLP metrics tới Prometheus-compatible storage | Kiểm tra Remote Write support, mapping và backend limits |
| OTLP receiver trong Prometheus | Prometheus version hỗ trợ và policy cho phép | Kiểm tra feature availability, protocol và Resource mapping |

Chọn một đường chính cho mỗi metric family. Có thể giữ nhiều đường trong giai đoạn chuyển đổi, nhưng phải có lý do rõ ràng, tên metric khác biệt hoặc cơ chế deduplication để tránh ingest hai lần.

## 11. So sánh metric types và instruments

Prometheus exposition format định nghĩa các metric types như counter, gauge, histogram và summary. OpenTelemetry API định nghĩa instruments như Counter, UpDownCounter, Histogram, Gauge và các asynchronous instruments. Những khái niệm gần nhau nhưng không phải lúc nào cũng có ánh xạ một-một.

| OpenTelemetry instrument | Ý nghĩa | Mapping Prometheus thường gặp |
|---|---|---|
| Counter | Giá trị tăng đơn điệu | Counter time series |
| UpDownCounter | Giá trị có thể tăng và giảm | Gauge hoặc cách biểu diễn tổng hợp tùy exporter |
| Histogram | Phân bố measurements | Histogram |
| Gauge | Giá trị hiện tại được ghi nhận | Gauge |
| ObservableCounter | Đọc tổng đơn điệu theo callback | Counter |
| ObservableUpDownCounter | Đọc giá trị có thể tăng/giảm | Gauge hoặc mapping tương ứng |
| ObservableGauge | Đọc giá trị tại thời điểm collect | Gauge |

Mapping cụ thể phụ thuộc exporter/bridge. Không chuyển UpDownCounter thành Prometheus counter vì điều đó vi phạm semantics tăng đơn điệu. Nếu exporter biểu diễn nó dưới dạng gauge, dashboard và alert phải hiểu đây là giá trị có thể tăng hoặc giảm.

Prometheus Summary không có instrument tương đương trực tiếp trong OpenTelemetry Metrics API. Nếu cần percentile có thể tổng hợp giữa instances, histogram thường phù hợp hơn summary quantiles; quantile đã tính sẵn từ summary không thể cộng gộp chính xác như histogram buckets.

## 12. Counter và temporality

Prometheus counter thường biểu diễn tổng tích lũy tăng đơn điệu kể từ lần khởi tạo process. Khi process restart, counter có thể reset; Prometheus query functions như rate và increase được thiết kế để xử lý counter reset theo quy tắc của Prometheus.

OpenTelemetry Counter có thể được export với cumulative hoặc delta temporality tùy SDK reader, exporter và backend. Cumulative data point chứa tổng tích lũy từ một start time; delta data point chứa phần tăng trong một khoảng thời gian.

| Temporality | Nội dung | Điều cần kiểm tra khi chuyển sang Prometheus |
|---|---|---|
| Cumulative | Tổng từ start time tới thời điểm hiện tại | Reset/start time và cách backend nhận counter |
| Delta | Phần tăng trong khoảng vừa qua | Có thành phần chuyển delta thành cumulative hay backend hỗ trợ delta không |

Prometheus counter time series kỳ vọng hành vi cumulative. Nếu delta points được ghi như các sample counter độc lập mà không có tích lũy đúng, rate/increase có thể sai hoặc nhìn thấy counter giảm bất thường.

Khi cấu hình OpenTelemetry SDK/Collector exporter, xác nhận temporality selector và backend expectations. Không chỉ so sánh tên metric; kiểm tra chuỗi giá trị qua nhiều chu kỳ collect, qua restart và khi exporter retry.

## 13. Histogram: buckets, sum và count

Prometheus classic histogram thường được biểu diễn thành các series:

- metric bucket với label le cho từng bucket boundary.
- metric sum cho tổng các observations.
- metric count cho số observations.

OpenTelemetry explicit histogram data point giữ count, sum và bucket counts cùng boundaries trong một data point. Exporter có thể chuyển chúng thành Prometheus bucket series, sum và count.

Ví dụ Prometheus exposition:

~~~text
http_server_request_duration_seconds_bucket{le="0.1"} 42
http_server_request_duration_seconds_bucket{le="0.5"} 91
http_server_request_duration_seconds_bucket{le="+Inf"} 100
http_server_request_duration_seconds_sum 18.4
http_server_request_duration_seconds_count 100
~~~

Các bucket trong classic histogram là cumulative: bucket ở boundary lớn hơn bao gồm observations của các bucket nhỏ hơn. Khi kiểm tra mapping, xác nhận bucket counts không bị hiểu nhầm thành số observations chỉ nằm trong khoảng riêng lẻ.

OpenTelemetry còn hỗ trợ exponential histogram data points. Không phải Prometheus exporter hoặc backend nào cũng giữ nguyên cấu trúc exponential histogram; có thể cần chuyển đổi, giảm độ chính xác hoặc chọn classic histogram representation. Kiểm tra backend và exporter có hỗ trợ native histogram hay không trước khi dựa vào tính năng đó.

## 14. Summary và percentile

Prometheus Summary có thể xuất quantile đã tính ở client, ví dụ p50 hoặc p99, cùng sum/count. Các quantiles này không thể được gộp chính xác giữa nhiều replicas vì mỗi target tính percentile trên tập quan sát riêng.

OpenTelemetry Histogram giữ phân bố qua buckets và cho phép backend tính percentile gần đúng theo aggregation. Nếu mục tiêu là tổng hợp latency trên nhiều instances, histogram thường là lựa chọn phù hợp hơn summary quantile.

Khi chuyển từ Summary sang Histogram:

1. Xác định bucket boundaries phù hợp với SLO và latency distribution.
2. Kiểm tra dashboard/alert query đang dùng quantile hay bucket data.
3. Cập nhật metric name hoặc schema mapping nếu semantics thay đổi.
4. Chạy song song có kiểm soát để so sánh trong giai đoạn migration.
5. Xác nhận storage/cardinality impact trước khi mở rộng.

Không coi p99 từ summary và p99 từ histogram là cùng một phép tính nếu aggregation scope và method khác nhau.

## 15. Metric naming và unit conventions

Prometheus thường dùng tên metric có suffix biểu thị unit hoặc type, ví dụ _seconds, _bytes và _total. OpenTelemetry lưu unit như metadata riêng, thường theo UCUM-style unit string, và exporter có thể chuẩn hóa tên khi chuyển sang Prometheus naming conventions.

Ví dụ:

| Ý nghĩa | OpenTelemetry name/unit | Prometheus-style name có thể gặp |
|---|---|---|
| Request duration | http.server.request.duration, s | http_server_request_duration_seconds |
| Process memory | process.memory.usage, By | process_memory_usage_bytes |
| Application request count | app.requests, {request} | app_requests_total |

Tên thực tế phụ thuộc instrumentation semantic conventions và exporter mapping. Các ví dụ trong bảng mô tả kiểu chuyển đổi, không phải cam kết tên do mọi exporter tạo ra.

Không thêm suffix hai lần. Nếu metric đã được exporter chuẩn hóa thành _seconds, không tự đổi tên thêm thành _seconds_seconds. Kiểm tra cả metric metadata, unit và query trước/sau mapping.

Giữ tên ổn định qua các phiên bản. Đổi metric name có thể làm dashboard, alert, recording rules và SLO queries ngừng hoạt động dù dữ liệu mới vẫn được ingest.

## 16. Resource attributes và Prometheus labels

OpenTelemetry Resource mô tả nguồn phát telemetry, ví dụ service.name, service.version, deployment.environment.name và service.instance.id. Data point attributes mô tả measurement cụ thể, ví dụ method, route template, status class hoặc operation.

Prometheus gắn labels vào mỗi time series. Khi chuyển từ OpenTelemetry, exporter/receiver phải quyết định Resource attributes nào trở thành labels, attributes nào được giữ làm metadata và attributes nào bị loại.

| OpenTelemetry | Vai trò | Prometheus mapping thường gặp |
|---|---|---|
| service.name | Identity của service | service_name label |
| service.instance.id | Instance identity | instance label hoặc target metadata |
| deployment.environment.name | Môi trường | environment label |
| http.request.method | Dimension của request | method label |
| http.route | Route template | route label |
| http.response.status_code | Status code | status_code label |

Không biến mọi Resource attribute thành label một cách mặc định. Label tạo ra time series identity; một label có nhiều giá trị có thể làm cardinality tăng nhanh. Một số backend có cơ chế Resource metadata riêng, nên mapping sang label không phải lúc nào cũng cần thiết.

## 17. Target labels và metric labels có thể bị trùng

Trong Prometheus scrape model, Prometheus có thể thêm target labels như job và instance. Metric exposition cũng có thể chứa labels cùng tên. Nếu label collision xảy ra, hành vi xử lý phụ thuộc scrape configuration và honor_labels policy.

Khi Collector scrape Spring Boot endpoint, phân biệt:

- Target identity do scrape configuration/service discovery gắn.
- Resource identity được chuyển thành metric labels.
- Labels vốn có trong metric exposition.

Chọn một nguồn authoritative cho service, instance và environment. Ví dụ target labels có thể là nguồn đáng tin cậy cho instance scrape; Resource attributes có thể là nguồn service identity; không để hai nguồn ghi hai giá trị khác nhau vào cùng một label key.

Nếu phải giữ cả hai giá trị, đặt tên rõ ràng như discovered_instance và service_instance_id theo schema được thống nhất, đồng thời giới hạn label count.

## 18. Cardinality và chi phí labels

Mỗi tổ hợp metric name và label set tạo một time series. Nếu thêm label có hàng triệu giá trị như user_id, order_id, session_id hoặc request_id, số time series có thể tăng theo tích của các chiều.

Ví dụ một metric có:

- 5 service instances.
- 4 HTTP methods.
- 20 route templates.
- 5 status classes.

Số series tối đa theo các dimension này là 5 × 4 × 20 × 5 = 2.000 series cho một metric family. Nếu thêm 100.000 user IDs, cardinality có thể tăng lên tới 200 triệu tổ hợp lý thuyết trước khi xét các ràng buộc thực tế.

Không dùng identifiers duy nhất làm Prometheus labels hoặc OTel metric attributes. Những giá trị cần tìm theo request nên nằm trong traces/logs có kiểm soát, không phải metric dimensions.

Đặt cardinality budget cho từng metric family. Theo dõi active series, churn, label count và ingestion rate sau khi thay đổi mapping hoặc instrumentation.

## 19. Exemplars nối metrics với traces

Exemplar là measurement mẫu được gắn trace context, thường gồm Trace ID và Span ID. Prometheus exposition/OpenMetrics và một số backend có thể giữ exemplars để người vận hành đi từ một điểm dữ liệu metric tới trace đại diện.

Ví dụ exposition có exemplar:

~~~text
http_server_request_duration_seconds_bucket{le="0.5"} 91 # {trace_id="4bf92f3577b34da6a3ce929d0e0e4736"} 0.42
~~~

Đây là ví dụ minh họa; cú pháp và khả năng lưu exemplar phụ thuộc exposition format, scrape configuration và backend. Khi chuyển OTLP histogram sang Prometheus, exporter có thể giữ, chuyển đổi hoặc loại exemplar tùy khả năng hỗ trợ.

Kiểm tra:

1. SDK tạo exemplar có trace context khi measurement xảy ra trong active span.
2. Exporter/bridge giữ exemplar qua bước chuyển đổi.
3. Prometheus scrape hoặc OTLP ingest lưu exemplar.
4. Backend có thể truy vấn exemplar và mở trace bằng Trace ID.
5. Trace backend còn giữ trace và người dùng có quyền truy cập.

Không kết luận exemplar bị lỗi chỉ vì dashboard không hiển thị link. Trước hết truy vấn raw metric/exemplar và kiểm tra backend capability.

## 20. Timestamp, scrape interval và export interval

Prometheus scrape model thường gắn timestamp cho sample tại thời điểm scrape, trừ khi target cung cấp timestamp và cấu hình cho phép sử dụng. OpenTelemetry data point có start timestamp và time timestamp theo data model; periodic reader thu thập theo export interval.

Khác biệt này có thể làm hai hệ thống hiển thị thời điểm hơi khác nhau:

- Prometheus scrape interval là chu kỳ server lấy sample từ target.
- OTel metric export interval là chu kỳ SDK thu thập/export data points.
- Collector batch timeout là thời gian gom dữ liệu trước khi gửi tiếp, không phải metric collection interval.
- Network delay và backend ingest delay làm tăng thời gian dữ liệu xuất hiện trên dashboard.

Không đặt scrape interval và export interval quá ngắn mà không đo chi phí. Với Prometheus scrape, endpoint bị gọi thường xuyên hơn; với OTLP push, số lần export và payload frequency tăng. Chọn chu kỳ phù hợp với SLO, alert response time và khả năng backend.

## 21. Staleness, reset và restart

Prometheus đánh dấu series stale khi target hoặc series không còn được scrape theo cách dự kiến. Khi ứng dụng restart, process counters có thể reset; Prometheus query functions cần nhận biết reset để tính rate đúng.

OpenTelemetry cumulative data points có start time và temporality. Backend có thể nhận diện reset dựa trên start timestamp hoặc metadata của data point. Khi bridge chuyển sang Prometheus, cách xử lý reset phụ thuộc exporter/receiver và cách tạo series.

Kiểm tra các tình huống:

- Restart Spring Boot instance.
- Scale deployment từ một replica lên nhiều replica.
- Pod được thay thế nhưng service identity giữ nguyên.
- Collector restart khi có queue/batch đang chờ.
- SDK process restart và tạo cumulative stream mới.

Không cộng dồn counter giữa nhiều instances nếu không giữ instance identity phù hợp. Nếu label instance bị bỏ, các counter từ replicas có thể bị gộp thành một series không đúng semantics.

## 22. Resource identity và service discovery

Prometheus service discovery xác định target và có thể thêm labels như job, instance, namespace hoặc cluster. OpenTelemetry Resource detection có thể cung cấp service.name, service.instance.id, deployment.environment.name và Kubernetes attributes.

Hai nguồn identity nên được đối chiếu:

| Identity | Nguồn có thể dùng | Kiểm chứng |
|---|---|---|
| Service | service.name hoặc job mapping | Các replicas của cùng service có cùng service identity |
| Instance | service.instance.id hoặc discovered instance | Mỗi replica có định danh ổn định trong vòng đời instance |
| Environment | deployment.environment.name hoặc target label | Không trộn dev/staging/production |
| Cluster/namespace | Kubernetes Resource hoặc discovery labels | Giá trị khớp workload thực tế |

Không để client tự khai báo environment hoặc tenant label trở thành nguồn identity tin cậy. Với dữ liệu đa tenant, gắn tenant từ workload identity hoặc gateway policy được xác thực.

## 23. Query và dashboard khi chuyển đổi

PromQL thường dựa vào metric name và labels. Khi metrics đi qua OTel exporter/receiver, tên và label keys có thể đổi do normalization hoặc Resource mapping.

Ví dụ query PromQL cho request rate:

~~~promql
sum by (service_name, route) (
  rate(http_server_requests_total[5m])
)
~~~

Ví dụ query histogram latency:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service_name, route) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
~~~

Các query chỉ hoạt động nếu exporter/backend đang dùng tạo đúng metric name và label keys như ví dụ. Kiểm tra exposition hoặc API metadata trước khi cập nhật dashboard. Đừng giả định route, service_name hoặc _total luôn được sinh theo cùng cách giữa Micrometer, OpenTelemetry exporter và Collector.

Khi đổi metric schema, cập nhật:

- Dashboard panels.
- Alert rules và recording rules.
- SLO calculations.
- Runbooks và query templates.
- Cardinality/retention budget.

## 24. Tránh duplicate metric families trong giai đoạn migration

Khi bật Micrometer Prometheus registry và OpenTelemetry metrics exporter cùng lúc, cùng một measurement có thể xuất hiện hai lần với tên khác nhau hoặc cùng tên nhưng semantics khác nhau.

Ví dụ:

- Micrometer tạo HTTP request counter và Agent cũng tạo HTTP server request counter.
- Một JDBC call được instrument bởi cả Micrometer binder và OTel instrumentation.
- Cùng một JVM metric được scrape trực tiếp và đồng thời export qua OTLP bridge.

Để tránh duplicate:

1. Lập inventory metric families hiện tại và owner của từng family.
2. Đánh dấu metric nào đến từ Micrometer, OTel SDK, Java Agent hoặc Collector receiver.
3. Chọn một nguồn chính cho mỗi metric semantics.
4. Nếu cần chạy song song, dùng namespace/name khác nhau và dashboard so sánh tạm thời.
5. Kiểm tra scrape targets và OTLP pipelines để không ingest cùng endpoint hai lần.
6. Sau khi migration hoàn tất, loại bỏ đường cũ theo rollout plan.

Không deduplicate chỉ dựa trên metric name. Hai series cùng tên nhưng khác label set có thể là hai instances hợp lệ; hai series khác tên có thể vẫn đại diện cho cùng một measurement bị thu thập hai lần.

## 25. Bảo mật endpoint và dữ liệu metrics

Endpoint /actuator/prometheus có thể tiết lộ:

- Tên service, dependency và endpoint nội bộ.
- JVM memory, thread count và runtime details.
- Database pool usage và trạng thái thành phần.
- Tên queue, topic hoặc route nghiệp vụ.
- Labels vô tình chứa định danh hoặc thông tin nhạy cảm.

Giới hạn endpoint bằng network policy, authentication hoặc chỉ expose trên management interface phù hợp. Với Collector scrape, cấp quyền đọc tối thiểu và xác thực TLS khi traffic đi qua network không tin cậy.

Không đưa token, email, user ID, request body hoặc secret vào labels/attributes. Labels có cardinality cao vừa tăng chi phí vừa làm tăng rủi ro lộ dữ liệu.

## 26. Kiểm thử tương thích end-to-end

Trước khi đưa mapping vào production, dùng một workload staging có metric values đã biết:

1. Tạo counter tăng một số lần xác định.
2. Ghi histogram với các observations nằm ở nhiều bucket boundaries.
3. Tạo gauge thay đổi tăng và giảm.
4. Gửi request có active span để kiểm tra exemplar nếu được hỗ trợ.
5. Thu thập qua đường Prometheus scrape hoặc OTLP đã chọn.
6. Đọc raw metric names, labels, units, sample values và timestamps.
7. Restart một application instance để kiểm tra counter reset và instance identity.
8. So sánh số liệu ở source và backend sau conversion.
9. Kiểm tra PromQL dashboards, alerts và cardinality.
10. Lặp lại khi Collector hoặc exporter version thay đổi.

Kết quả test cần ghi lại source, exporter/receiver version, metric mapping, scrape/export interval, Resource mapping và query. Chỉ so sánh dashboard cuối cùng có thể che mất lỗi chuyển đổi ở giữa pipeline.

## 27. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Không có target trong Prometheus | Service discovery hoặc scrape path sai | Kiểm tra target status, DNS, port và metrics path |
| Target up nhưng thiếu metric | Endpoint không expose metric family hoặc filter loại bỏ | Kiểm tra raw exposition và registry |
| Metric name thay đổi sau migration | Exporter normalization hoặc unit suffix mapping | Kiểm tra mapping và cập nhật query |
| Counter giảm bất thường | Delta/cumulative mismatch hoặc reset không được xử lý | Kiểm tra temporality, start time và instance labels |
| Histogram percentile khác nhau | Bucket boundaries hoặc aggregation scope thay đổi | So sánh bucket counts và query |
| Time series tăng đột biến | Label cardinality hoặc duplicate instrumentation | Kiểm tra label sets và metric ownership |
| Resource labels bị thiếu | Resource-to-label conversion không bật hoặc mapping khác | Kiểm tra exporter/receiver configuration |
| Hai bộ HTTP metrics | Micrometer và Agent/SDK cùng instrument | Chọn một instrumentation owner |
| Exemplar không mở trace | Exporter/backend không giữ exemplar hoặc trace hết retention | Kiểm tra raw exemplar và trace lookup |
| Scrape timeout | Endpoint nặng, scrape quá dày hoặc network chậm | Đo handler latency và điều chỉnh interval |

## 28. Quy trình lựa chọn và vận hành

1. Xác định metrics hiện được tạo bởi Micrometer, OpenTelemetry SDK hay Java Agent.
2. Chọn Prometheus scrape, Collector Prometheus receiver, OTLP push hoặc Prometheus OTLP receiver theo capability thực tế.
3. Xác định metric type/instrument, temporality, unit và histogram representation.
4. Chuẩn hóa Resource identity và mapping sang Prometheus labels.
5. Đặt cardinality budget và loại bỏ identifiers duy nhất.
6. Xác nhận counter reset, histogram buckets, summaries và exemplars.
7. Kiểm thử scrape/export interval, endpoint security và network.
8. Cập nhật PromQL dashboards, alerts và SLO queries theo schema mới.
9. Chạy test end-to-end qua Collector và backend trước rollout.
10. Theo dõi duplicate series, active series, ingest rate và query behavior sau migration.

Với **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, Prometheus integration thành công khi metrics giữ đúng semantics qua toàn bộ đường đi: instrument tạo measurement, Micrometer hoặc OpenTelemetry SDK áp dụng aggregation, scrape/OTLP vận chuyển dữ liệu, Collector chuyển đổi và backend lưu đúng time series. Hiểu rõ khác biệt giữa labels và Resource attributes, cumulative và delta temporality, histogram buckets và exemplars giúp tránh sai lệch query, duplicate metrics và cardinality tăng ngoài dự kiến.
