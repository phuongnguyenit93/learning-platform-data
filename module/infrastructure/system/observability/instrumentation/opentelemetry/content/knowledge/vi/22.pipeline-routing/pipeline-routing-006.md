# Tạo số đo quan hệ dịch vụ bằng service_graph connector khi được hỗ trợ

OpenTelemetry Collector có thể tạo metrics mô tả quan hệ gọi giữa các dịch vụ từ trace data. **Service Graph Connector** ghép các span đại diện cho hai phía của một request, sau đó phát metrics về số request, lỗi và latency giữa client với server. Các metrics này có thể được đưa đến Prometheus hoặc backend metrics khác để dựng service map và theo dõi sức khỏe của các kết nối liên dịch vụ.

Connector phù hợp khi ứng dụng Java/Spring Boot đã có instrumentation cho cả phía gọi và phía nhận, trace context được truyền xuyên dịch vụ, và Collector nhận đủ các span cần ghép. Connector không tự quan sát mã Java và cũng không tự vẽ giao diện service map; nó tạo metrics để hệ thống quan sát phía sau truy vấn và hiển thị.

Trong Collector Contrib hiện hành, component ID mới là `service_graph`. Tên `servicegraph` cũ vẫn được một số phiên bản chấp nhận nhưng đã deprecated. Component hiện được tài liệu Collector đánh dấu alpha cho luồng traces-to-metrics; cần kiểm tra distribution và phiên bản đang triển khai trước khi dùng trong production.

## 1. Service graph metrics biểu diễn điều gì?

Một service graph biểu diễn các node là service hoặc dependency và các edge là quan hệ gọi giữa chúng. Ví dụ:

- `order-service` gọi `inventory-service`.
- `order-service` gọi `payment-service`.
- `payment-service` gọi một database.

Service Graph Connector phân tích traces để nhận diện request giữa hai phía. Từ các span được ghép, connector tạo metrics mô tả từng edge. Backend có thể dùng các metrics đó để hiển thị topology, request volume, error rate và latency.

~~~mermaid
flowchart LR
    O[order-service] -->|HTTP / RPC| I[inventory-service]
    O -->|HTTP / RPC| P[payment-service]
    P -->|Database| D[(payment-db)]
~~~

Mỗi edge thường được nhận diện bằng nhãn client, server và connection type. Với một request trực tiếp giữa hai service, client là service phát request và server là service nhận request.

Service graph bổ sung góc nhìn quan hệ giữa các service. Nó không thay thế trace chi tiết: khi thấy edge có latency hoặc error rate bất thường, trace vẫn là nơi để điều tra từng request.

## 2. Connector hoạt động như một cầu nối giữa hai pipeline

Collector connector có hai vai trò:

- Là **exporter** của pipeline traces: nhận trace data sau các processor.
- Là **receiver** của pipeline metrics: phát metrics được tạo ra từ trace data.

Do đó, Service Graph Connector nối một traces pipeline với một metrics pipeline. Cấu hình component ở phần `connectors`, rồi tham chiếu cùng một tên component trong cả hai pipeline.

~~~mermaid
flowchart LR
    A[OTLP receiver] --> B[Traces pipeline]
    B --> C[Processors]
    C --> D[service_graph connector]
    D --> E[Metrics pipeline]
    E --> F[Batch]
    F --> G[Prometheus / metrics backend]
~~~

Connector không phải processor. Chỉ khai báo nó trong `connectors` chưa kích hoạt luồng; cần đặt connector ở exporter list của traces pipeline và receiver list của metrics pipeline.

## 3. Cách connector ghép các span

Đối với request trực tiếp giữa hai service, connector tìm một cặp span:

- Span phía gọi có `SpanKind.CLIENT`.
- Span phía nhận có `SpanKind.SERVER`.
- Hai span thuộc cùng trace.
- Server span có parent span ID trỏ đến client span ID.

Ví dụ một request từ `order-service` sang `inventory-service`:

~~~mermaid
sequenceDiagram
    participant O as order-service
    participant C as Collector service_graph
    participant I as inventory-service
    O->>O: CLIENT span starts
    O->>I: HTTP request + trace context
    I->>I: SERVER span starts as child
    I-->>O: HTTP response
    I->>C: SERVER span exported
    O->>C: CLIENT span exported
    C->>C: Pair spans by trace relationship
    C->>C: Emit service graph metrics
~~~

Thứ tự span đến Collector có thể khác thứ tự request diễn ra. Vì vậy connector giữ span có thể ghép trong một in-memory store, chờ span đối ứng đến hoặc hết thời gian chờ. Khi ghép được cặp, connector ghi nhận edge và phát các metric tương ứng.

Không thể ghép chỉ bằng cách so sánh tên service hoặc URL. Quan hệ trace parent-child và span kind là dữ liệu quan trọng để xác định hai phía của cùng request.

## 4. Những loại quan hệ được hỗ trợ

Tài liệu Service Graph Connector hiện hành mô tả các kiểu request chính:

| Quan hệ | Span phía phát | Span phía nhận | Kết quả |
| --- | --- | --- | --- |
| Gọi service trực tiếp | CLIENT | SERVER | Edge giữa hai service |
| Messaging | PRODUCER | CONSUMER | Edge qua hệ thống message |
| Database | CLIENT có thuộc tính database phù hợp | Virtual database node | Edge từ service đến database node |

Với HTTP/RPC, auto-instrumentation thường tạo CLIENT và SERVER spans. Với messaging, producer và consumer spans cần được nối bằng trace context phù hợp. Với database, connector có thể tạo virtual node dựa trên thuộc tính peer/database được hỗ trợ, chẳng hạn `db.name` hoặc `db.namespace`.

Hành vi cụ thể phụ thuộc semantic conventions, cấu hình và phiên bản connector. Nếu một thư viện không phát đúng SpanKind hoặc thiếu trace context, connector có thể không nhận diện được request.

## 5. Resource service.name là nền tảng để nhận diện node

Các span cần có Resource mô tả service phát ra chúng. Thuộc tính quan trọng nhất là `service.name`.

Ví dụ:

| Span | Resource |
| --- | --- |
| HTTP client span từ order | `service.name=order-service` |
| HTTP server span ở inventory | `service.name=inventory-service` |
| Database client span từ payment | `service.name=payment-service` |

Nếu tất cả ứng dụng đều gửi `service.name=unknown_service`, service graph không thể phân biệt node chính xác. Nếu một service đổi tên không nhất quán giữa các deployment, graph có thể xuất hiện nhiều node cho cùng một workload.

Trong Java/Spring Boot, cấu hình service identity ở Java Agent hoặc SDK:

~~~bash
OTEL_SERVICE_NAME=order-service
OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.0,deployment.environment.name=production
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_TRACES_EXPORTER=otlp
~~~

Mỗi ứng dụng phải đặt `OTEL_SERVICE_NAME` đúng với service của nó. Không cấu hình cùng một service name cố định cho tất cả ứng dụng nếu muốn graph phân biệt các service.

## 6. Propagation phải nối được client và server span

Để ghép cặp span xuyên dịch vụ, trace context phải được inject vào outbound request và extract ở phía nhận. Với HTTP, W3C Trace Context thường được truyền qua header `traceparent`.

Luồng cơ bản:

1. Java Agent hoặc instrumentation tạo CLIENT span trong service gọi.
2. HTTP instrumentation inject Trace ID và Span ID vào header.
3. Service nhận extract context từ header.
4. SERVER span được tạo làm con của CLIENT span.
5. Cả hai span được export đến cùng một service graph connector instance.

Nếu propagation bị mất, server có thể tạo một trace mới. Khi đó connector không thấy quan hệ parent-child cần thiết và không ghép được edge như mong đợi.

Trong Java Agent, cần xác nhận instrumentation HTTP client/server tương ứng được bật và propagator được cấu hình nhất quán. Với transport tự xây dựng, dùng OpenTelemetry propagator để inject/extract thay vì tự tạo header theo định dạng riêng.

## 7. Cấu hình service_graph connector

Ví dụ cấu hình dùng component ID hiện hành:

~~~yaml
connectors:
  service_graph:
    latency_histogram_buckets:
      [2ms, 4ms, 8ms, 10ms, 50ms, 100ms, 250ms, 500ms, 1s, 2s, 5s]
    dimensions:
      - http.request.method
      - http.route
    store:
      ttl: 2s
      max_items: 10000
    metrics_flush_interval: 60s
~~~

Các trường quan trọng:

| Tùy chọn | Ý nghĩa |
| --- | --- |
| `latency_histogram_buckets` | Các bucket cho latency histogram |
| `dimensions` | Attributes bổ sung được giữ làm dimension của metrics |
| `store.ttl` | Thời gian giữ span đang chờ ghép |
| `store.max_items` | Số item tối đa trong in-memory store |
| `metrics_flush_interval` | Chu kỳ flush metrics ra metrics pipeline |
| `virtual_node_peer_attributes` | Thứ tự thuộc tính peer dùng để tạo virtual node |
| `database_name_attributes` | Các thuộc tính được thử để xác định tên database |

Giá trị trong ví dụ là điểm khởi đầu minh họa, không phải cấu hình tối ưu cho mọi tải. Defaults và các tùy chọn được hỗ trợ có thể thay đổi theo phiên bản. Kiểm tra schema của component trong đúng Collector distribution trước khi triển khai.

## 8. Ví dụ pipeline traces → service_graph → metrics

Ví dụ hoàn chỉnh tối giản dùng OTLP receiver, connector và Prometheus exporter:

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
    limit_mib: 1024
  batch:

connectors:
  service_graph:
    latency_histogram_buckets:
      [2ms, 4ms, 8ms, 10ms, 50ms, 100ms, 250ms, 500ms, 1s, 2s, 5s]
    dimensions:
      - http.request.method
      - http.route
    store:
      ttl: 2s
      max_items: 10000
    metrics_flush_interval: 60s

exporters:
  otlp/traces_backend:
    endpoint: tempo:4317
    tls:
      insecure: true
  prometheus/service_graph:
    endpoint: 0.0.0.0:9464

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces_backend, service_graph]
    metrics/service_graph:
      receivers: [service_graph]
      processors: [batch]
      exporters: [prometheus/service_graph]
~~~

Ở ví dụ này:

- Traces pipeline vẫn gửi spans đến trace backend.
- Cùng các spans đó được chuyển đến `service_graph` connector.
- Connector ghép spans và phát metrics vào pipeline `metrics/service_graph`.
- Prometheus exporter mở endpoint để Prometheus scrape.

`insecure: true` chỉ phù hợp với môi trường thử nghiệm được kiểm soát. Production cần TLS và cấu hình xác thực phù hợp với backend. Nếu Collector distribution không có component `service_graph`, cấu hình sẽ không khởi động được; dùng distribution có connector hoặc build custom Collector chứa component đó.

## 9. Metrics được tạo ra

Service Graph Connector phát một nhóm metrics mô tả edge giữa client và server. Các metric thường gặp:

| Metric | Kiểu | Ý nghĩa |
| --- | --- | --- |
| `traces_service_graph_request_total` | Counter | Tổng số request giữa hai node |
| `traces_service_graph_request_failed_total` | Counter | Số request thất bại |
| `traces_service_graph_request_client` | Histogram | Thời lượng request theo góc nhìn client |
| `traces_service_graph_request_server` | Histogram | Thời lượng request theo góc nhìn server |
| `traces_service_graph_unpaired_spans_total` | Counter | Số span không ghép được với span đối ứng |
| `traces_service_graph_dropped_spans_total` | Counter | Số span bị loại khỏi quá trình ghép |

Các metric edge có các nhãn mặc định như:

- `client`: service phát request.
- `server`: service nhận request hoặc virtual node.
- `connection_type`: loại quan hệ, ví dụ messaging system hoặc database.

Các dimension cấu hình thêm được gắn tiền tố để phân biệt nguồn span, chẳng hạn `client_http_request_method` và `server_http_route`. Tên metric và labels cần được xác nhận theo phiên bản connector và exporter vì backend có thể áp dụng quy tắc đổi tên khi expose.

## 10. Đọc latency ở cả hai phía

Connector có thể ghi nhận latency từ góc nhìn client và server:

- Client duration bao gồm thời gian client quan sát cho thao tác gọi, có thể bao gồm network và thời gian chờ.
- Server duration phản ánh thời gian xử lý được đo ở phía server span.

Chênh lệch giữa hai giá trị có thể gợi ý thời gian mạng, queue hoặc các overhead ngoài server handler. Tuy nhiên, không nên lấy hiệu hai histogram percentile để suy ra chính xác network latency; cần phân tích trace và các khoảng thời gian tương ứng.

Chọn bucket theo SLO và phân phối latency thực tế. Nếu phần lớn request dưới 100 ms nhưng bucket chỉ có 1s và 5s, histogram sẽ không đủ độ phân giải cho cảnh báo latency thấp.

## 11. Virtual node cho database hoặc dependency chưa instrument

Một số dependency không phát server span OpenTelemetry. Ví dụ, ứng dụng phát database CLIENT span nhưng database không gửi telemetry vào cùng Collector. Connector có thể tạo virtual node từ peer/database attributes của client span.

Có thể cấu hình thứ tự thuộc tính để xác định virtual node:

~~~yaml
connectors:
  service_graph:
    virtual_node_peer_attributes:
      - peer.service.name
      - peer.service
      - db.name
      - db.namespace
      - db.system
    database_name_attributes:
      - db.namespace
      - db.name
    virtual_node_extra_label: true
~~~

Các thuộc tính được thử theo thứ tự ưu tiên. Chỉ bật các key phù hợp với instrumentation và semantic conventions thực tế. Nếu thiếu peer/database attributes, connector có thể không xác định được tên node hoặc tạo node chung.

Virtual node là cách biểu diễn dependency chưa có instrumentation ở phía server. Nó không có nghĩa connector đã nhận telemetry trực tiếp từ database.

## 12. Messaging và quan hệ producer/consumer

Đối với messaging, service graph có thể ghép producer và consumer spans để tạo edge qua hệ thống message. Context propagation qua message headers là điều kiện quan trọng để giữ trace relationship.

Ví dụ luồng:

~~~mermaid
sequenceDiagram
    participant O as order-service
    participant K as Message broker
    participant I as inventory-worker
    O->>O: PRODUCER span
    O->>K: Publish message with trace context
    K->>I: Deliver message
    I->>I: CONSUMER span
    Note over O,I: Connector pairs producer/consumer relationship
~~~

Nếu broker hoặc consumer không giữ trace context, producer và consumer có thể không ghép được. Với batch consumer hoặc fan-out, semantics của span links có thể khác quan hệ parent-child đơn giản; cần kiểm tra khả năng hỗ trợ của connector và instrumentation cụ thể.

## 13. Tất cả span của một request phải đến cùng connector instance

Service graph connector giữ span đang chờ ghép trong in-memory store cục bộ. Nếu CLIENT span đến Collector A còn SERVER span đến Collector B, hai instance không chia sẻ state và có thể không ghép được request.

Đây là yêu cầu kiến trúc quan trọng khi chạy nhiều Collector replicas:

- Một Collector instance duy nhất có thể xử lý cả hai phía trong môi trường nhỏ.
- Với pool nhiều instance, cần routing theo Trace ID để các span thuộc cùng trace đến cùng instance.
- Có thể đặt một tầng load-balancing exporter trước các Collector chạy service graph connector.
- Không dùng round-robin thuần túy nếu nó có thể chia span của cùng trace sang nhiều instance.

~~~mermaid
flowchart LR
    A[OTLP ingress] --> B[Trace-aware routing by Trace ID]
    B --> C[Collector graph-1]
    B --> D[Collector graph-2]
    C --> E[Metrics backend]
    D --> E
~~~

Nếu không bảo đảm routing, service graph metrics có thể thiếu edge hoặc tăng số unpaired spans. Scale-out phải giữ affinity theo trace trong tầng nhận và xử lý.

## 14. Store TTL, capacity và span đến muộn

Connector giữ span chờ ghép trong memory store. Hai tùy chọn quan trọng là:

- `ttl`: thời gian một span có thể chờ span đối ứng.
- `max_items`: giới hạn số item được giữ trong store.

TTL quá ngắn có thể làm span đến muộn bị xem là unpaired. TTL quá dài tăng số item lưu trong bộ nhớ và thời gian metrics phản ánh request. Max items quá thấp có thể khiến store không giữ được tất cả spans khi traffic tăng đột biến.

Để sizing:

1. Đo độ trễ giữa lúc CLIENT và SERVER spans đến Collector.
2. Xem phân phối arrival delay, đặc biệt P95/P99.
3. Ước lượng số request đồng thời chờ ghép.
4. Chọn TTL và max_items có headroom.
5. Theo dõi unpaired/dropped spans và bộ nhớ Collector sau rollout.

Các giá trị mặc định trong tài liệu có thể thay đổi theo phiên bản. Đừng tăng TTL tùy tiện nếu nguyên nhân thật sự là trace routing sai hoặc propagation bị mất.

## 15. Sampling ảnh hưởng đến service graph

Connector chỉ có thể tạo metrics từ spans mà nó nhận được. Nếu head sampler ở Java SDK/Agent DROP trace trước khi export, connector không có dữ liệu để dựng edge từ trace đó.

Nếu một phía của request bị thiếu do sampling hoặc exporter failure, connector có thể chỉ nhận một span và không ghép được cặp. Tail sampling đặt trước hoặc sau connector cũng cần được cân nhắc theo pipeline: connector cần thấy đủ các span liên quan để tính edge.

Khi dùng sampling:

- Chọn tỷ lệ đủ để service graph phản ánh lưu lượng đại diện.
- Tránh policy làm rơi một phía của cặp span.
- Kiểm tra unpaired spans sau khi thay đổi sampler.
- So sánh request count service graph với metrics ở ứng dụng hoặc gateway.
- Không xem service graph count là tổng request tuyệt đối nếu trace sampling đang bật.

## 16. Dimensions và cardinality

Cấu hình `dimensions` bổ sung attributes vào metrics được tạo. Điều này hữu ích để phân tích edge theo HTTP method hoặc route, nhưng mỗi dimension có thể làm tăng số chuỗi thời gian.

Nên ưu tiên các giá trị có tập hữu hạn:

- HTTP method: GET, POST, PUT, DELETE.
- Route template: /orders/{id}, /payments/{id}.
- Messaging system: kafka, rabbitmq.

Tránh các giá trị duy nhất theo request:

- Full URL chứa ID động.
- User ID, order ID, request ID.
- Query string không được chuẩn hóa.
- Database statement có tham số động.

Dùng route template thay URL đầy đủ để tránh tạo hàng nghìn series cho từng resource ID. Kiểm tra số series sau khi thêm dimensions và chỉ giữ những trường phục vụ truy vấn thực tế.

## 17. Service graph metrics không phải giao diện service map

Connector chỉ tạo metrics. Để nhìn service map, cần backend và visualization hỗ trợ các metric đó. Ví dụ Grafana có thể hiển thị Service Graph khi cấu hình Tempo datasource và liên kết Prometheus datasource chứa service graph metrics.

Luồng tham khảo:

1. Collector nhận traces.
2. Service Graph Connector phát metrics.
3. Prometheus hoặc metrics backend scrape/lưu metrics.
4. Tempo lưu traces.
5. Grafana liên kết Tempo datasource với Prometheus datasource để dựng Service Graph.

Nếu chỉ cấu hình connector mà chưa export metrics đến backend, giao diện graph sẽ không có dữ liệu. Nếu backend có metrics nhưng datasource chưa liên kết đúng, graph cũng có thể không hiển thị.

## 18. Theo dõi chính connector

Ngoài metrics service graph, cần quan sát Collector và connector để phát hiện dữ liệu không ghép được hoặc bị loại:

- Số spans chưa ghép được.
- Số spans bị drop.
- Số edge được tạo.
- Kích thước store và memory của Collector.
- Throughput traces.
- Export failures của metrics pipeline.
- Khoảng thời gian flush metrics.
- Queue của metrics exporter.

Các internal metric names và mức ổn định có thể thay đổi theo Collector version. Dùng telemetry nội bộ của binary đang chạy để tạo dashboard và cảnh báo; không giả định mọi metric development sẽ có stability guarantee.

## 19. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không có service graph metrics | Connector chưa được nối vào cả traces exporter và metrics receiver pipeline | Kiểm tra hai pipeline và component ID |
| Chỉ có một service node hoặc edge thiếu | Thiếu CLIENT/SERVER span hoặc thiếu service.name | Kiểm tra instrumentation hai phía và Resource |
| Unpaired spans tăng | Trace context mất, span đến quá muộn hoặc bị chia Collector | Kiểm tra propagation, TTL và trace-aware routing |
| Edge database không xuất hiện | Client span thiếu database/peer attributes | Kiểm tra db.name, db.namespace, peer attributes |
| Messaging edge bị thiếu | Producer/consumer instrumentation không propagate context | Kiểm tra message headers và SpanKind |
| Metrics đến chậm | metrics_flush_interval dài hoặc connector đang chờ span pair | Điều chỉnh flush/TTL dựa trên số đo |
| Mất edge khi scale Collector | Các span cùng trace đến instance khác nhau | Route theo Trace ID |
| Service name không đúng | Resource identity thiếu hoặc bị ghi đè | Sửa service.name ở SDK/Agent hoặc Resource pipeline |
| Cardinality tăng mạnh | Dimensions chứa giá trị động | Dùng route template và dimension hữu hạn |
| Metrics có nhưng Grafana không vẽ graph | Datasource hoặc service graph view chưa liên kết | Kiểm tra Prometheus metrics và Tempo datasource mapping |

## 20. Checklist triển khai

- [ ] Xác nhận Collector distribution có Service Graph Connector.
- [ ] Dùng component ID `service_graph` theo tài liệu hiện hành; kiểm tra alias cũ theo version.
- [ ] Đặt connector trong phần `connectors`.
- [ ] Tham chiếu connector ở exporter của traces pipeline.
- [ ] Tham chiếu connector ở receiver của metrics pipeline.
- [ ] Giữ trace export đến backend nếu cần điều tra chi tiết.
- [ ] Bảo đảm mỗi ứng dụng có `service.name` ổn định.
- [ ] Xác nhận CLIENT/SERVER hoặc PRODUCER/CONSUMER spans được tạo.
- [ ] Xác nhận W3C trace context được propagate.
- [ ] Định tuyến span của cùng trace đến cùng connector instance.
- [ ] Chọn latency buckets theo SLO.
- [ ] Sizing TTL và max_items theo arrival delay và throughput.
- [ ] Giới hạn dimensions để kiểm soát cardinality.
- [ ] Theo dõi unpaired/dropped spans và Collector memory.
- [ ] Export metrics đến backend và cấu hình visualization.
- [ ] Kiểm thử request success, failure, latency cao và dependency chưa instrument.

Service Graph Connector biến quan hệ parent-child giữa các span thành metrics mô tả edge giữa các service. Để kết quả đáng tin cậy, ứng dụng Java/Spring Boot cần phát đúng CLIENT/SERVER hoặc PRODUCER/CONSUMER spans, truyền trace context, đặt Resource `service.name` ổn định và gửi các span của cùng trace đến cùng connector instance. Khi cấu hình đúng hai pipeline, store, dimensions và metrics backend, service graph trở thành góc nhìn tổng quan hữu ích để phát hiện service dependency có lỗi hoặc latency tăng.

## Tài liệu tham khảo

- [Service Graph Connector — OpenTelemetry Collector Contrib](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/servicegraphconnector)
- [Collector Connectors — OpenTelemetry](https://opentelemetry.io/docs/collector/components/connector/)
- [Collector Configuration — OpenTelemetry](https://opentelemetry.io/docs/collector/configuration/)
