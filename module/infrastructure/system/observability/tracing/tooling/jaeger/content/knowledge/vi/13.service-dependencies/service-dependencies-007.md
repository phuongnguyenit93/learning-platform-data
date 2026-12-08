# Vai trò của các công cụ tổng hợp phụ thuộc và kiểm tra tương thích phiên bản

Jaeger hiển thị trace của từng request, còn bản đồ phụ thuộc dịch vụ giúp nhìn quan hệ giao tiếp giữa nhiều service trong một khoảng thời gian. Để tạo được góc nhìn tổng thể đó, hệ thống cần tổng hợp dữ liệu span thành các cạnh dịch vụ, đo lưu lượng và lỗi giữa các cạnh, đồng thời bảo đảm các thành phần phát telemetry, Collector, Jaeger, storage và công cụ hiển thị tương thích với nhau.

Không có một công cụ duy nhất giải quyết tất cả các việc này. Jaeger tập trung lưu trữ và truy vấn trace; OpenTelemetry Collector có thể tổng hợp service graph và span metrics; Prometheus lưu metrics tổng hợp; Grafana trực quan hóa quan hệ và chỉ số; Kiali cung cấp góc nhìn topology từ service mesh như Istio. Mỗi công cụ dùng một nguồn dữ liệu và có giới hạn riêng. Cần hiểu rõ nguồn tạo dependency graph để tránh coi một bản đồ thiếu cạnh là bằng chứng service không giao tiếp.

Bài học thuộc module **OBSERVABILITY_TRACING_TOOLING_JAEGER**. Nội dung trình bày vai trò của công cụ tổng hợp phụ thuộc, cách kết hợp Jaeger với OpenTelemetry Collector và nền tảng metrics, cách kiểm tra phiên bản tương thích, cũng như quy trình chẩn đoán khi service graph thiếu hoặc sai quan hệ.

## 1. Trace, dependency graph và service graph trả lời các câu hỏi khác nhau

Một trace mô tả một lần xử lý cụ thể. Nó có TraceId, các span, quan hệ cha-con, thời lượng và dữ liệu lỗi. Dependency graph tổng hợp nhiều lần giao tiếp để biểu diễn service nào gọi service nào trong một khoảng thời gian.

Ví dụ, một luồng checkout có thể tạo ra nhiều trace khác nhau:

~~~text
checkout-api
  -> inventory-service
  -> pricing-service
  -> payment-service
  -> order-db
~~~

Từ nhiều trace, công cụ tổng hợp có thể tạo các cạnh:

- checkout-api → inventory-service
- checkout-api → pricing-service
- checkout-api → payment-service
- checkout-api → order-db

Trên mỗi cạnh có thể tổng hợp số request, số lỗi và phân bố latency. Bản đồ này cho biết cấu trúc giao tiếp quan sát được trong khoảng thời gian đã chọn; nó không mô tả đầy đủ mọi quan hệ có thể tồn tại trong mã nguồn hoặc cấu hình mạng.

| Góc nhìn | Dữ liệu chính | Câu hỏi |
|---|---|---|
| Trace | Span của một request hoặc operation | Vì sao request cụ thể chậm hoặc lỗi? |
| Service dependency graph | Các cạnh giữa service được suy ra từ telemetry | Service nào đang gọi service nào? |
| Service graph metrics | Request count, error count, latency theo cặp service | Lưu lượng và chất lượng giao tiếp giữa hai service ra sao? |
| Service mesh topology | Proxy, workload, route và policy trong mesh | Traffic đang được định tuyến qua đâu và theo policy nào? |
| Source/config dependency | Khai báo trong code, deployment hoặc service catalog | Hệ thống dự kiến có những phụ thuộc nào? |

Không nhầm dependency graph quan sát được với dependency graph khai báo. Một service có thể tồn tại trong kiến trúc nhưng không có traffic trong time range đang xem. Một cạnh có thể biến mất do sampling, thiếu instrumentation hoặc span không được ghép cặp, dù kết nối mạng vẫn hoạt động.

## 2. Vai trò của từng công cụ

### 2.1. Jaeger v2: điều tra trace và truy vấn span

Jaeger v2 tiếp nhận trace qua OTLP, chạy pipeline xử lý, lưu dữ liệu và cung cấp truy vấn qua Jaeger UI. Người vận hành dùng Jaeger để:

- Tìm trace theo service, operation và thời gian.
- Mở span để xem attributes, events, status và Resource.
- Đọc quan hệ parent-child giữa các operation.
- Định vị dependency gây lỗi hoặc latency cao trong một request.
- Đối chiếu service name, version, instance và môi trường.

Jaeger là nơi điều tra chi tiết từng trace. Một service graph có thể cho biết payment-service đang có tỷ lệ lỗi tăng, nhưng trace mới cho thấy request cụ thể lỗi ở span gọi payment gateway hoặc truy vấn database.

Cần phân biệt chức năng truy vấn trace của Jaeger với việc tạo metrics service graph. Jaeger UI hoặc dependency storage chỉ hiển thị dependency data khi phiên bản và cấu hình triển khai cung cấp nguồn dữ liệu phù hợp. Không mặc định rằng mọi span được gửi vào Jaeger sẽ tự động tạo ra một service graph đầy đủ.

### 2.2. OpenTelemetry Collector servicegraph connector

Servicegraph connector trong OpenTelemetry Collector Contrib tổng hợp span để tạo metrics về quan hệ giữa các service. Connector ghép các span phù hợp, thường dựa trên cặp client/server thuộc cùng một trace, rồi xuất metrics biểu diễn cạnh giữa các service.

Các nhóm thông tin có thể tổng hợp gồm:

- Số request giữa service nguồn và service đích.
- Số request thất bại.
- Histogram latency của giao tiếp.
- Các dimension bổ sung được cấu hình và hỗ trợ bởi phiên bản connector.

Servicegraph connector là công cụ tạo metrics service graph. Nó không thay thế trace backend và không tự cung cấp toàn bộ chi tiết span để điều tra. Các metrics được export tới hệ thống metrics như Prometheus, sau đó có thể được hiển thị bằng Grafana.

Connector thường nằm trong distribution Collector Contrib. Không giả định Jaeger v2 image có sẵn mọi connector của Contrib. Nếu binary Jaeger không đóng gói servicegraph, chạy một Collector Contrib riêng trước Jaeger.

### 2.3. Span metrics connector

Span metrics connector tổng hợp metrics từ span, thường theo các chiều như service, operation, span kind và status. Nó hữu ích để tạo chỉ số RED (Rate, Errors, Duration) cho operation.

Điểm khác biệt:

- **Servicegraph connector** tạo quan hệ giữa các service từ các span giao tiếp.
- **Spanmetrics connector** tổng hợp số liệu theo span/operation.
- Cả hai đều có thể tạo metrics từ trace pipeline, nhưng không có cùng mục đích và schema.

Nếu chỉ cần biết checkout-api có bao nhiêu request và latency của operation nào tăng, span metrics có thể đủ. Nếu cần thấy checkout-api gọi payment-service hoặc inventory-service, cần service graph hoặc một nguồn dependency khác.

### 2.4. Prometheus và Grafana

Prometheus scrape và lưu metrics được Collector export. Grafana truy vấn metrics để dựng dashboard, biểu đồ, bảng hoặc Node Graph.

Một service graph dashboard có thể thể hiện:

- Node là service.
- Edge là quan hệ gọi giữa hai service.
- Độ dày hoặc nhãn cạnh biểu diễn request rate.
- Màu hoặc nhãn biểu diễn error rate hoặc latency.
- Bộ lọc theo namespace, cluster, environment hoặc khoảng thời gian.

Grafana không tự suy ra quan hệ service chỉ từ việc có một Jaeger datasource. Cần một nguồn metrics/service graph và query tương ứng. Việc hiển thị Node Graph phụ thuộc schema của query và cấu hình panel.

### 2.5. Kiali và service mesh

Kiali cung cấp góc nhìn topology cho service mesh như Istio, bao gồm workload, service, traffic, health và policy. Nó hữu ích để xem traffic đi qua proxy, mTLS, route hoặc workload trong mesh.

Kiali và Jaeger bổ sung cho nhau:

- Kiali trả lời câu hỏi về topology và traffic ở lớp mesh.
- Jaeger trả lời câu hỏi về thời gian và quan hệ span trong từng request.
- Collector servicegraph tạo metrics phụ thuộc từ trace, có thể dùng để dựng graph độc lập với service mesh.

Kiali không phải trace storage backend và service graph từ mesh không nhất thiết giống dependency graph suy ra từ span. Một request có thể bị proxy định tuyến hoặc retry theo cách khác với mô hình gọi hàm mà trace thể hiện.

### 2.6. Công cụ legacy và dependency aggregation

Một số triển khai Jaeger thế hệ trước dùng job bên ngoài, ví dụ Spark dependency job, để tổng hợp trace thành dependency records cho UI. Đây là một cách tiếp cận gắn với hệ sinh thái Jaeger legacy. Khi vận hành Jaeger v2, cần xác minh tài liệu đúng phiên bản, storage interface và dependency pipeline đang hỗ trợ trước khi tái sử dụng job hoặc schema cũ.

Không lấy một cấu hình dependency job của Jaeger v1 rồi áp dụng trực tiếp cho Jaeger v2. Tên component, storage API, cấu hình và cách triển khai có thể khác.

## 3. Dữ liệu nào cần có để tổng hợp quan hệ dịch vụ?

Service graph chỉ chính xác khi telemetry đủ thông tin để nhận diện service nguồn, service đích và quan hệ giao tiếp.

### 3.1. SpanKind và quan hệ client/server

Với một lời gọi HTTP từ checkout-api tới payment-service, instrumentation thường tạo:

- CLIENT span trong checkout-api.
- SERVER span trong payment-service.

Hai span cần được liên kết bằng TraceId và context propagation. Client span mô tả lời gọi ra ngoài; server span mô tả request nhận vào. Connector có thể ghép cặp để tạo cạnh checkout-api → payment-service.

Nếu thiếu server span, client span vẫn có thể thể hiện lời gọi ra ngoài nhưng connector có thể không có đủ thông tin để ghép một cặp hoàn chỉnh. Nếu thiếu client span, server span có thể xuất hiện mà không xác định được caller.

### 3.2. service.name phải ổn định

Resource attribute **service.name** là định danh quan trọng để phân nhóm span theo service. Cùng một service chạy nhiều replica nên dùng cùng service.name; instance được phân biệt bằng **service.instance.id**, pod name hoặc metadata tương ứng.

Ví dụ:

~~~text
Resource của pod A:
  service.name = checkout-api
  service.instance.id = checkout-api-7f8d9c-a

Resource của pod B:
  service.name = checkout-api
  service.instance.id = checkout-api-7f8d9c-b
~~~

Nếu service.name lấy từ pod name, graph có thể tạo node riêng cho từng replica. Khi đó topology bị phân mảnh và khó đọc.

### 3.3. Thuộc tính nhận diện peer

Client span cần có thông tin để xác định đích, chẳng hạn **server.address**, **server.port** hoặc thuộc tính peer theo Semantic Conventions và phiên bản instrumentation. Server span cần Resource nhận diện service đang xử lý request.

Không dựa vào một attribute tự đặt duy nhất nếu các service dùng tên key khác nhau. Chuẩn hóa semantic conventions và kiểm tra danh sách peer attributes mà servicegraph connector phiên bản đang dùng hỗ trợ.

### 3.4. Context propagation

Trace context cần được truyền qua HTTP, gRPC hoặc message broker. Nếu service đích tạo trace mới vì không extract được context, connector có thể không ghép cặp client/server theo cách mong đợi.

Kiểm tra **traceparent**, W3C Trace Context hoặc propagator tương ứng ở các ranh giới. Đừng tự nối TraceId bằng code nghiệp vụ.

### 3.5. Sampling và trace không đầy đủ

Nếu SDK head sampling loại trace, connector không nhận được span đó. Nếu chỉ một phía của lời gọi được export, service graph có thể thiếu cạnh hoặc thiếu một phần metrics. Tail sampling cũng có thể loại trace sau khi connector đã hoặc chưa nhận được span, tùy thứ tự pipeline.

Nếu mục tiêu là service graph metrics phản ánh traffic gần với toàn bộ lưu lượng, hãy cân nhắc đưa servicegraph connector vào nhánh xử lý trước tail-sampling decision hoặc dùng một pipeline telemetry riêng. Việc này làm tăng lượng span Collector phải xử lý. Không thể suy ra số request thực từ metrics của trace sample mà không biết sampling probability và chính sách lấy mẫu.

## 4. Kiến trúc tham khảo: Jaeger, Collector, Prometheus và Grafana

Một kiến trúc có thể gửi cùng dữ liệu trace tới Jaeger để điều tra và servicegraph connector để tổng hợp metrics:

~~~mermaid
flowchart LR
    A["Application SDKs"] -->|"OTLP"| C["OpenTelemetry Collector Contrib"]
    subgraph C["Collector pipeline"]
        R["OTLP receiver"]
        B["Batch / enrichment"]
        SG["Servicegraph connector"]
        EX["OTLP exporter"]
        PM["Prometheus exporter"]
        R --> B
        B --> SG
        B --> EX
        SG --> PM
    end
    EX -->|"OTLP"| J["Jaeger v2"]
    PM -->|"Scrape"| P["Prometheus"]
    P --> G["Grafana service graph"]
    J --> Q["Jaeger UI / trace analysis"]
~~~

Trong triển khai thực tế, connector là một thành phần của pipeline và cấu hình connector có thể được khai báo làm exporter của traces pipeline và receiver của metrics pipeline. Cần kiểm tra đúng schema của Collector Contrib version đang chạy.

### 4.1. Cấu hình minh họa Collector

Ví dụ dưới đây thể hiện cấu trúc pipeline. Hãy kiểm tra component, tên exporter và các tùy chọn servicegraph theo đúng phiên bản Collector Contrib trước khi áp dụng:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:

connectors:
  servicegraph:
    metrics_flush_interval: 15s
    store:
      ttl: 2s
      max_items: 1000

exporters:
  otlp/jaeger:
    endpoint: jaeger.observability.svc.cluster.local:4317
    tls:
      insecure: true

  prometheus:
    endpoint: 0.0.0.0:8889

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/jaeger, servicegraph]

    metrics:
      receivers: [servicegraph]
      exporters: [prometheus]
~~~

Giải thích:

- OTLP receiver nhận span từ ứng dụng.
- Batch processor gom span trước khi chuyển tiếp.
- Jaeger exporter gửi trace tới Jaeger v2.
- Servicegraph connector phân tích các span giao tiếp và phát metrics.
- Prometheus exporter mở endpoint để Prometheus scrape metrics.

**store.ttl** và **store.max_items** điều khiển thời gian giữ và giới hạn cặp span chờ ghép. Giá trị quá thấp có thể khiến span đến muộn không ghép được; giá trị quá cao hoặc quá lớn có thể làm tăng bộ nhớ. Chọn theo độ trễ giữa client/server span, tốc độ trace và tài nguyên Collector.

Cấu hình này là ví dụ khởi đầu, không phải cấu hình production hoàn chỉnh. Nó chưa bao gồm TLS/mTLS, xác thực, memory limiter, retry, persistent queue, Kubernetes metadata enrichment hoặc tail sampling. Trong production cần thêm các thành phần đó theo yêu cầu và năng lực vận hành. Không dùng **insecure: true** cho kết nối qua mạng không tin cậy.

### 4.2. Cấu hình Prometheus scrape

Prometheus cần scrape endpoint metrics do Collector mở. Ví dụ cấu hình scrape:

~~~yaml
scrape_configs:
  - job_name: otel-servicegraph
    static_configs:
      - targets:
          - otel-collector.observability.svc.cluster.local:8889
~~~

Trong Kubernetes, có thể dùng ServiceMonitor hoặc PodMonitor nếu Prometheus Operator được triển khai. Khi dùng ServiceMonitor, đảm bảo Service selector, port name, namespace selector và RBAC khớp với cấu hình Prometheus Operator.

### 4.3. Dùng Grafana để dựng graph

Sau khi Prometheus scrape thành công:

1. Thêm Prometheus datasource trong Grafana.
2. Kiểm tra metrics do servicegraph connector phát ra.
3. Xác định labels biểu diễn client service và server service.
4. Chọn metric request count, error count hoặc latency histogram.
5. Dùng Node Graph panel hoặc dashboard tương ứng để biểu diễn node và edge.
6. Thêm bộ lọc cluster, namespace, environment và time range.
7. Đối chiếu cạnh đáng ngờ với trace trong Jaeger.

Tên metric và label có thể thay đổi theo phiên bản connector hoặc cấu hình. Không sao chép query dashboard từ phiên bản khác mà chưa kiểm tra metrics thực tế tại endpoint Prometheus.

## 5. Khi nào dùng servicegraph, spanmetrics, Jaeger UI hay Kiali?

| Nhu cầu | Công cụ phù hợp | Vì sao |
|---|---|---|
| Xem một request cụ thể qua nhiều service | Jaeger UI | Có TraceId, span tree, events, attributes và status |
| Tạo cạnh service-to-service từ trace | Servicegraph connector | Ghép span giao tiếp và tổng hợp quan hệ |
| Đếm request, lỗi và latency theo operation | Spanmetrics connector | Tổng hợp metrics từ span theo dimension |
| Dashboard và cảnh báo metrics | Prometheus + Grafana | Lưu chuỗi thời gian, query và trực quan hóa |
| Xem traffic, route và policy trong Istio | Kiali | Dùng telemetry và topology của service mesh |
| Kiểm tra dependency khai báo | Service catalog, manifest, code hoặc sơ đồ kiến trúc | Cho biết quan hệ dự kiến, kể cả khi không có traffic |
| Đọc dependency workflow cũ của Jaeger | Tài liệu legacy đúng phiên bản | Chỉ dùng khi triển khai còn phụ thuộc cơ chế cũ |

Một quy trình điều tra hiệu quả thường kết hợp graph và trace:

1. Dùng graph tìm cạnh có error rate hoặc latency tăng.
2. Chọn cặp service nguồn/đích và khoảng thời gian.
3. Mở Jaeger, tìm trace liên quan trong cùng khoảng thời gian.
4. Xác định span client/server và operation gây lỗi.
5. So sánh Resource để biết phiên bản hoặc replica nào bị ảnh hưởng.
6. Đối chiếu metrics và log để xác định mức độ phổ biến.

Graph giúp thu hẹp phạm vi; trace giải thích từng request. Không dùng graph metrics thay cho dữ liệu span chi tiết.

## 6. Kiểm tra tương thích phiên bản theo từng lớp

Một hệ thống observability thường gồm nhiều thành phần có chu kỳ phát hành riêng. Việc Jaeger v2 nhận OTLP không có nghĩa mọi phiên bản Collector, connector, SDK, storage và dashboard đều tương thích tự động.

### 6.1. Jaeger v2 và cấu hình

Kiểm tra:

- Đang chạy Jaeger v2 hay một Jaeger v1 deployment cũ.
- Phiên bản image và binary thực tế.
- Cấu trúc configuration file của đúng release.
- Các receiver, processor, exporter và extension có trong Jaeger distribution.
- Storage backend được release đó hỗ trợ.
- Query/UI và dependency capabilities được bật hay không.

Không sao chép flags, YAML hoặc component names của Jaeger v1 vào Jaeger v2 mà không đối chiếu migration guide. Jaeger v2 dựa trên OpenTelemetry Collector nhưng không đồng nghĩa với một bản Collector Contrib đầy đủ.

### 6.2. OpenTelemetry Collector và connector

Kiểm tra:

- Dùng Collector core, contrib hay custom distribution.
- Servicegraph và spanmetrics connector có được đóng gói trong binary không.
- Tên component và schema cấu hình có đúng release không.
- Các receiver/exporter đang sử dụng có được hỗ trợ không.
- Metrics exporter và Prometheus scrape endpoint có hoạt động không.
- Thứ tự pipeline có phù hợp với sampling và enrichment không.

Một cấu hình hợp lệ về cú pháp vẫn có thể không chạy nếu binary thiếu component. Hãy xác minh danh sách component của distribution hoặc log khởi động, rồi kiểm tra cấu hình bằng công cụ validate do đúng bản Collector cung cấp nếu có.

### 6.3. OpenTelemetry SDK, agent và semantic conventions

Các ứng dụng có thể dùng Java agent, Spring Boot starter hoặc SDK trực tiếp. Kiểm tra:

- Phiên bản SDK/agent/starter.
- OTLP exporter và protocol.
- W3C Trace Context hoặc propagator đang bật.
- Semantic Conventions mà instrumentation phát ra.
- Tên Resource attribute như service.name và service.version.
- Client/server instrumentation có tạo span kind và peer attributes cần thiết không.

Một SDK cũ có thể phát attribute theo convention cũ; connector mới có thể mong đợi key hoặc cách nhận diện peer khác. Khi nâng cấp, đọc migration notes và kiểm tra trace thực tế trước khi thay đổi dashboard query.

### 6.4. Storage backend và query

Jaeger storage có thể dùng backend khác nhau tùy triển khai và release. Cần kiểm tra ma trận tương thích của đúng Jaeger version với Elasticsearch, OpenSearch, Cassandra hoặc backend được chọn.

Các điểm cần xác nhận:

- Backend version được Jaeger release hỗ trợ.
- Index/template hoặc schema migration đã được áp dụng.
- Authentication và TLS tương thích.
- Retention/TTL không xóa dữ liệu trước thời gian cần phân tích.
- Query extension có thể đọc đúng dữ liệu đã ghi.
- Dependency data nếu có được ghi vào storage và query path mà UI đang dùng.

Không nâng cấp storage backend độc lập mà bỏ qua yêu cầu tương thích của Jaeger. Backup trước migration và thử restore trong môi trường staging.

### 6.5. Kubernetes, Helm chart và Operator

Kiểm tra độc lập:

- Kubernetes cluster version.
- Helm chart version.
- Jaeger image version.
- Operator version nếu có.
- CRD schema và API version.
- ConfigMap/Secret structure.
- Service port, ingress, NetworkPolicy và security context.

Helm chart version và application image version là hai thông tin khác nhau. Chart mới có thể thay đổi default values hoặc resource names; image mới có thể yêu cầu config schema mới. Không chỉ xem tag image để kết luận deployment tương thích.

### 6.6. Grafana, Prometheus và dashboard

Kiểm tra:

- Prometheus version và scrape configuration.
- Grafana version và Node Graph panel capabilities.
- Metric names và labels do connector phát ra.
- Dashboard query có khớp schema metrics đang chạy không.
- Recording rules và alert rules có dùng label đã bị đổi tên không.

Một dashboard không hiển thị cạnh có thể do query sai label hoặc metrics chưa được scrape, không nhất thiết do trace ingestion thất bại.

## 7. Quy trình kiểm tra phiên bản trước khi nâng cấp

Tạo một bảng phiên bản triển khai và cập nhật trong mỗi lần phát hành:

| Thành phần | Thông tin cần ghi | Cách xác minh |
|---|---|---|
| Jaeger | Image tag/digest, binary version | Deployment manifest, container image metadata, startup logs |
| Collector | Distribution, version, component list | Image tag, startup logs, CLI component listing |
| SDK/agent | Version và ngôn ngữ | Dependency tree, agent startup logs |
| Storage | Engine và version | Deployment/database metadata |
| Kubernetes | Cluster version | kubectl version |
| Helm | Chart version và app version | helm list, helm show chart |
| Prometheus | Version, scrape jobs | Runtime info và targets page |
| Grafana | Version, datasource và dashboard | UI/About hoặc deployment metadata |

Các bước thực hiện:

1. Ghi lại phiên bản hiện tại và image digest của từng thành phần.
2. Đọc release notes và compatibility notes của phiên bản mục tiêu.
3. Kiểm tra breaking changes của config, storage schema, semantic conventions và connector.
4. Cập nhật môi trường staging với cùng cấu hình và dữ liệu đại diện.
5. Gửi workload thử có ít nhất hai service và nhiều request.
6. Xác nhận Jaeger tìm được trace, servicegraph connector tạo metrics và Prometheus scrape thành công.
7. Kiểm tra dashboard, labels, error rate và latency.
8. Thử rollout, restart và khôi phục cấu hình cũ.
9. Chỉ đưa vào production sau khi có kế hoạch rollback và xác nhận dữ liệu không bị mất ngoài dự kiến.

### 7.1. Các lệnh kiểm tra thường dùng

Trong môi trường container:

~~~bash
docker image inspect cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
docker image inspect otel/opentelemetry-collector-contrib:0.120.0
~~~

Trong Kubernetes:

~~~bash
kubectl version
kubectl get deployments -n observability -o wide
kubectl get pods -n observability -o wide
kubectl describe deployment jaeger -n observability
kubectl describe deployment otel-collector -n observability
~~~

Với Helm:

~~~bash
helm list -n observability
helm get values otel-collector -n observability
helm show chart open-telemetry/opentelemetry-collector
~~~

Với ứng dụng Java, kiểm tra dependency tree bằng Maven hoặc Gradle để xác định phiên bản OpenTelemetry SDK và instrumentation thực tế được resolve. Không chỉ nhìn version khai báo trong file build; dependency management có thể override phiên bản cuối cùng.

Các lệnh trên chỉ giúp thu thập thông tin triển khai. Kết luận tương thích phải dựa trên release notes, tài liệu versioned và thử nghiệm tích hợp; không thể xác định chỉ từ việc mọi pod đều Running.

## 8. Chẩn đoán service graph thiếu hoặc sai

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không có node service | Thiếu span, sai service.name hoặc metrics chưa được scrape | Kiểm tra Resource, Collector receiver và Prometheus targets |
| Có node nhưng thiếu edge | Thiếu client/server span hoặc không ghép được cặp | Kiểm tra SpanKind, TraceId và peer attributes |
| Edge có tên service lạ | service.name không nhất quán hoặc peer metadata sai | So sánh Resource và client destination attributes |
| Request count thấp hơn thực tế | Head sampling, missing spans hoặc connector drop | Kiểm tra sampling rate, accepted/refused spans và connector metrics |
| Latency edge bất thường | Span đến trễ, clock skew hoặc cặp client/server không đúng | Kiểm tra timestamp, context và clock synchronization |
| Edge xuất hiện rồi biến mất | Time range, flush interval hoặc store TTL không phù hợp | Kiểm tra dashboard time range và connector configuration |
| Metrics có nhưng Grafana không vẽ graph | Query hoặc labels không khớp panel schema | Kiểm tra Prometheus query và Node Graph fields |
| Jaeger có trace nhưng graph không có cạnh | Servicegraph connector chưa nhận span hoặc metrics pipeline lỗi | Kiểm tra connector và metrics exporter |
| Kiali có cạnh nhưng trace không có | Mesh telemetry tồn tại nhưng tracing chưa được bật hoặc sampling loại trace | Kiểm tra Istio tracing, propagation và SDK/exporter |
| Sau nâng cấp graph trống | Component bị bỏ khỏi distribution hoặc config schema thay đổi | Kiểm tra startup logs, component list và release notes |

### 8.1. Kiểm tra từng chặng dữ liệu

Khi một cạnh checkout-api → payment-service biến mất, đi theo chuỗi:

1. Ứng dụng checkout-api có tạo CLIENT span không?
2. CLIENT span có service.name và peer/destination attribute đúng không?
3. payment-service có tạo SERVER span không?
4. Trace context có được truyền và extract đúng không?
5. Sampling có giữ span ở cả hai phía không?
6. Collector có nhận được cả hai span không?
7. Servicegraph connector có ghép cặp và phát metrics không?
8. Prometheus có scrape metrics không?
9. Grafana query có đọc đúng labels không?

Nếu Jaeger vẫn có trace đầy đủ nhưng graph thiếu cạnh, tập trung kiểm tra connector, metrics pipeline và dashboard. Nếu Jaeger cũng thiếu span, quay lại SDK instrumentation, context propagation, sampling và OTLP export.

### 8.2. Kiểm tra thời gian và ghép cặp span

Service graph connector thường cần ghép client/server span theo trace context. Clock skew giữa host hoặc pod có thể làm timeline khó hiểu; span đến muộn hoặc thiếu một phía cũng ảnh hưởng kết quả ghép.

Đồng bộ thời gian node bằng cơ chế thời gian của nền tảng, theo dõi timestamp và xem xét **store.ttl** theo phân bố độ trễ thực tế. TTL quá ngắn làm mất cơ hội ghép cặp; TTL quá dài làm tăng số phần tử chờ trong bộ nhớ.

### 8.3. Kiểm tra sampling và số liệu

Nếu head sampling giữ 10% trace, service graph metrics được tạo từ trace đó không tự nhiên đại diện cho 100% traffic. Nếu chính sách sampling khác nhau theo service hoặc route, cạnh giữa các service có thể bị giảm không đồng đều.

Tail sampling ưu tiên trace lỗi hoặc chậm cũng tạo ra metrics thiên lệch nếu connector chỉ nhìn thấy tập trace đã được chọn theo outcome. Đối với request rate và error rate toàn hệ thống, ưu tiên metrics được instrument trực tiếp hoặc service graph được tạo từ dữ liệu có sampling policy đã biết. Không nhân một hệ số sampling duy nhất cho dữ liệu có policy giữ trace khác nhau theo điều kiện.

## 9. Thực hành xây dựng và xác minh service dependency graph

### Bước 1: Chuẩn hóa service identity

Cấu hình service.name ổn định cho ít nhất hai service, ví dụ checkout-api và payment-service. Đặt service.version và deployment.environment.name để có thể phân biệt phiên bản và môi trường.

### Bước 2: Bật instrumentation ở cả hai phía

Đảm bảo checkout-api tạo CLIENT span khi gọi payment-service và payment-service tạo SERVER span khi nhận request. Kiểm tra W3C Trace Context được inject/extract.

### Bước 3: Gửi trace qua Collector

Cấu hình OTLP receiver và traces pipeline. Nếu dùng servicegraph connector, xác nhận Collector Contrib image có connector và pipeline traces export tới connector.

### Bước 4: Xuất trace tới Jaeger

Thêm OTLP exporter tới Jaeger v2. Mở Jaeger UI và xác nhận trace có cả span client và server. Nếu trace thiếu một phía, chưa nên đánh giá graph.

### Bước 5: Xuất service graph metrics

Kết nối servicegraph connector với metrics pipeline và Prometheus exporter. Xác nhận endpoint metrics trả dữ liệu; sau đó kiểm tra Prometheus targets ở trạng thái UP.

### Bước 6: Dựng graph trong Grafana

Tạo Node Graph panel từ metrics servicegraph. Kiểm tra node, source/destination labels, request rate và error/latency metrics. Chỉ dùng query phù hợp với schema thực tế của connector.

### Bước 7: Đối chiếu graph với trace

Chọn một cạnh trên graph, lấy service nguồn/đích và time range, sau đó mở trace trong Jaeger. Xác nhận client/server spans tương ứng và xem span nào đóng góp latency hoặc lỗi.

### Bước 8: Kiểm thử nâng cấp

Trong staging, nâng từng thành phần theo compatibility notes. Sau mỗi lần nâng, kiểm tra startup logs, component availability, trace ingestion, metrics và dashboard. Giữ image digest và cấu hình cũ để rollback.

## 10. Nguyên tắc vận hành và quản trị thay đổi

- Ghi phiên bản Jaeger, Collector distribution, connector, SDK, storage, Prometheus, Grafana và Helm chart.
- Ghim image tag và digest trong production; tránh dùng **latest**.
- Kiểm tra component list của Collector trước khi triển khai config có connector mới.
- Quản lý config theo phiên bản và review thay đổi schema trước rollout.
- Chuẩn hóa service.name, service.version và Resource attributes.
- Đảm bảo client/server instrumentation và context propagation nhất quán.
- Theo dõi sampling policy để diễn giải đúng service graph metrics.
- Không dùng graph để thay thế điều tra trace chi tiết.
- Không coi Kiali graph, servicegraph metrics và Jaeger dependency data là cùng một nguồn.
- Kiểm thử compatibility trong staging và chuẩn bị rollback trước khi nâng cấp.
- Kiểm tra storage retention và backup khi thay đổi Jaeger hoặc backend.
- Theo dõi connector buffer, dropped spans, Prometheus scrape errors và query/dashboard failures.

## 11. Checklist hoàn thành

- [ ] Đã phân biệt trace, dependency graph và service graph metrics.
- [ ] Hiểu vai trò của Jaeger v2, servicegraph connector và spanmetrics connector.
- [ ] Hiểu vai trò của Prometheus/Grafana và Kiali.
- [ ] Không nhầm service graph từ trace với topology của service mesh.
- [ ] service.name ổn định giữa các replica.
- [ ] Client/server spans có SpanKind và context propagation đúng.
- [ ] Peer attributes phù hợp với servicegraph connector version.
- [ ] Đã xác nhận connector có trong Collector distribution.
- [ ] Trace pipeline gửi dữ liệu tới Jaeger và servicegraph connector.
- [ ] Metrics pipeline export được metrics tới Prometheus.
- [ ] Grafana query đúng labels và schema Node Graph.
- [ ] Đã đánh giá ảnh hưởng của head/tail sampling lên graph metrics.
- [ ] Đã kiểm tra TTL, buffer và span đến muộn.
- [ ] Đã ghi nhận phiên bản Jaeger, Collector, SDK, storage và dashboard.
- [ ] Đã đối chiếu release notes và compatibility notes trước nâng cấp.
- [ ] Đã kiểm thử end-to-end trong staging và chuẩn bị rollback.
- [ ] Đã đối chiếu cạnh đáng ngờ trên graph với trace chi tiết trong Jaeger.

## Tài liệu tham khảo

- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [OpenTelemetry Collector Contrib — Service Graph Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/servicegraphconnector)
- [OpenTelemetry Collector Contrib — Span Metrics Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/spanmetricsconnector)
- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/concepts/semantic-conventions/)
- [OpenTelemetry — Trace Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Grafana — Node Graph visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/node-graph/)
- [Kiali — Documentation](https://kiali.io/docs/)
