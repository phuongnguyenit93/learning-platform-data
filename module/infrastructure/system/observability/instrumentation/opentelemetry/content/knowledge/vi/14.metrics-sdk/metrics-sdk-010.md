# Xuất theo mô hình đẩy và thu thập theo mô hình kéo

OpenTelemetry Metrics SDK hỗ trợ nhiều cách đưa số đo ra khỏi tiến trình ứng dụng. Với **push**, SDK chủ động export dữ liệu theo chu kỳ đến Collector hoặc backend. Với **pull**, ứng dụng hoặc Collector mở endpoint metrics để Prometheus hay hệ thống thu thập gọi đến và đọc dữ liệu theo lịch scrape. Hai mô hình khác nhau ở bên khởi tạo việc thu thập, cách phát hiện instance và cách xử lý khi đích tạm thời không sẵn sàng.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, ứng dụng Java/Spring Boot có thể dùng `PeriodicMetricReader` cùng OTLP exporter để push metrics, hoặc dùng Prometheus exporter để expose endpoint cho scrape. OpenTelemetry Collector có thể nhận OTLP push, tự scrape endpoint Prometheus, hoặc expose metrics endpoint cho Prometheus scrape tiếp. Bài này trình bày các luồng đó, cách cấu hình, cách chọn kiến trúc và những điểm cần kiểm tra khi vận hành.

## 1. Metric pipeline và vai trò của MetricReader

Ứng dụng ghi measurements vào instruments như Counter, Histogram, UpDownCounter hoặc observable instruments. SDK áp dụng Views và aggregation để tạo metric data. `MetricReader` điều khiển thời điểm dữ liệu được thu thập và cách dữ liệu được đưa ra khỏi SDK.

Một pipeline metrics thường có các thành phần:

1. **Instrument:** nhận measurements từ mã ứng dụng hoặc callback observable.
2. **View và aggregation:** chọn attributes, aggregation và cách tổng hợp dữ liệu.
3. **MetricReader:** xác định thời điểm collect và giao dữ liệu cho exporter hoặc endpoint.
4. **Exporter/endpoint:** chuyển dữ liệu sang định dạng và giao thức mà hệ thống nhận hỗ trợ.
5. **Collector/backend:** tiếp nhận, xử lý, lưu trữ và hiển thị metrics.

```mermaid
flowchart TD
    A[Application instruments] --> B[OpenTelemetry Metrics SDK]
    B --> C[Views and aggregation]
    C --> D[MetricReader]
    D --> E[Push: PeriodicMetricReader]
    D --> F[Pull: PrometheusHttpServer]
    E --> G[OTLP MetricExporter]
    G --> H[OpenTelemetry Collector]
    F --> I[Prometheus scraper]
```

`MetricReader` là ranh giới quan trọng giữa việc ghi measurement và việc thu thập dữ liệu. `PeriodicMetricReader` thu thập theo lịch rồi gọi exporter. `PrometheusHttpServer` cung cấp endpoint scrape và hoạt động như reader cho SDK; khi scraper gửi request, endpoint thu thập dữ liệu và trả về exposition format mà Prometheus hiểu.

## 2. Push: ứng dụng chủ động export metrics

Trong mô hình push, ứng dụng hoặc SDK chủ động gửi metrics đến một đích đã cấu hình. Với OpenTelemetry Java, cách phổ biến là kết hợp `PeriodicMetricReader` với một `MetricExporter`, ví dụ OTLP/gRPC hoặc OTLP/HTTP.

```mermaid
sequenceDiagram
    participant App as Java/Spring Boot
    participant Reader as PeriodicMetricReader
    participant Exporter as OTLP MetricExporter
    participant Collector as OpenTelemetry Collector
    participant Backend as Metrics backend
    App->>Reader: Ghi measurements
    Note over Reader: Đến chu kỳ collect
    Reader->>Exporter: Export MetricData
    Exporter->>Collector: OTLP request
    Collector->>Backend: Process and export
```

Ứng dụng quyết định endpoint, protocol và chu kỳ export. Collector thường là đích nhận gần ứng dụng; Collector sau đó xử lý batch, resource attributes, filtering hoặc routing trước khi gửi đến backend.

### 2.1. Cấu hình OTLP push trong Java

Ví dụ dùng OTLP/gRPC và `PeriodicMetricReader`:

```java
OtlpGrpcMetricExporter metricExporter = OtlpGrpcMetricExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .build();

PeriodicMetricReader metricReader = PeriodicMetricReader.builder(metricExporter)
    .setInterval(Duration.ofSeconds(30))
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setResource(resource)
    .registerMetricReader(metricReader)
    .build();
```

Đây là ví dụ cấu hình provider khi ứng dụng tự quản lý SDK. `resource` nên chứa các thuộc tính như `service.name`, `service.version`, `deployment.environment.name` và `service.instance.id` phù hợp với deployment. Chu kỳ 30 giây chỉ là giá trị minh họa; chọn interval theo độ trễ cập nhật mong muốn, lưu lượng và chi phí export.

Nếu ứng dụng dùng Spring Boot starter hoặc Java agent đã quản lý `SdkMeterProvider`, không tạo thêm provider cạnh tranh. Cấu hình exporter và interval bằng các thuộc tính mà starter/agent phiên bản đang dùng hỗ trợ, hoặc dùng API mở rộng tương ứng.

### 2.2. Cấu hình qua biến môi trường

Với SDK autoconfigure hoặc distribution hỗ trợ các thuộc tính chuẩn, có thể cấu hình OTLP như sau:

```bash
OTEL_METRICS_EXPORTER=otlp
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
```

Một số distribution cho phép cấu hình riêng endpoint của metrics bằng thuộc tính signal-specific. Hãy kiểm tra đúng phiên bản và cơ chế khởi tạo. OTLP/gRPC thường dùng cổng `4317`; OTLP/HTTP protobuf thường dùng cổng `4318` với protocol `http/protobuf`. Endpoint và protocol phải khớp receiver được bật trên Collector.

### 2.3. Ưu điểm và giới hạn của push

**Ưu điểm:**

- Ứng dụng chỉ cần kết nối outbound đến Collector; không cần mở endpoint scrape inbound.
- Phù hợp với môi trường khó discovery instance, NAT, container ngắn hạn hoặc workload serverless.
- Có thể tập trung nhận dữ liệu tại Collector gần ứng dụng rồi định tuyến về backend.
- Chu kỳ export do ứng dụng kiểm soát và không phụ thuộc lịch scrape của Prometheus.

**Giới hạn:**

- Ứng dụng cần biết endpoint và xử lý lỗi kết nối/export.
- Nhiều instance cùng push có thể tạo tải lớn lên Collector nếu interval và lưu lượng không được tính toán.
- Khi Collector hoặc mạng gián đoạn, lần export có thể timeout hoặc thất bại; SDK reader không phải một hàng đợi lưu trữ bền vững vô hạn.
- Dữ liệu chỉ được gửi ở các lần collect/export; interval dài làm dữ liệu đến backend chậm hơn.

## 3. Pull: hệ thống thu thập chủ động scrape endpoint

Trong mô hình pull, ứng dụng expose endpoint metrics. Prometheus hoặc Collector gửi request đến endpoint theo lịch scrape, nhận dữ liệu rồi lưu hoặc chuyển tiếp. Ứng dụng không chủ động gửi từng đợt metrics đến backend.

```mermaid
sequenceDiagram
    participant App as Java/Spring Boot metrics endpoint
    participant Scraper as Prometheus / Collector
    participant Store as Metrics backend
    Note over App: Instruments record measurements
    Scraper->>App: GET /metrics
    App-->>Scraper: Prometheus exposition data
    Scraper->>Store: Store or forward samples
```

Với OpenTelemetry Java, `PrometheusHttpServer` có thể cung cấp endpoint để Prometheus scrape trực tiếp. Trong mô hình Collector pull, Collector dùng Prometheus receiver để scrape endpoint của ứng dụng rồi có thể export dữ liệu tiếp qua OTLP.

### 3.1. Expose Prometheus endpoint từ Java SDK

Ví dụ đăng ký `PrometheusHttpServer` làm MetricReader:

```java
PrometheusHttpServer prometheusReader = PrometheusHttpServer.builder()
    .setHost("0.0.0.0")
    .setPort(9464)
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setResource(resource)
    .registerMetricReader(prometheusReader)
    .build();
```

Exporter này mở endpoint metrics, thường tại `/metrics`, để scraper đọc dữ liệu theo giao thức Prometheus. Ứng dụng cần khai báo dependency Prometheus exporter tương thích với phiên bản OpenTelemetry SDK đang dùng. Trong production, chỉ expose endpoint trên interface/network cần thiết và áp dụng network policy, firewall hoặc lớp bảo vệ phù hợp.

Prometheus scrape config ví dụ:

```yaml
scrape_configs:
  - job_name: checkout-api
    scrape_interval: 15s
    metrics_path: /metrics
    static_configs:
      - targets:
          - checkout-api:9464
```

`static_configs` phù hợp cho ví dụ đơn giản. Trong Kubernetes hoặc môi trường autoscaling, dùng service discovery hoặc cơ chế discovery phù hợp để Prometheus tìm đúng các instance đang hoạt động.

### 3.2. Ưu điểm và giới hạn của pull

**Ưu điểm:**

- Hệ thống thu thập kiểm soát lịch scrape và có thể đánh giá target nào đang reachable.
- Dễ phát hiện instance không scrape được thông qua trạng thái scrape/target health.
- Không cần từng ứng dụng biết địa chỉ backend cuối cùng.
- Phù hợp với service tồn tại đủ lâu, có endpoint ổn định và có thể được discovery.

**Giới hạn:**

- Scraper cần truy cập được endpoint; NAT, firewall, service discovery và network policy có thể gây khó khăn.
- Instance tồn tại ngắn hơn scrape interval có thể kết thúc trước khi được scrape.
- Mỗi lần scrape tạo request đến ứng dụng; scrape quá thường xuyên hoặc đồng thời quá nhiều có thể tạo tải.
- Endpoint metrics cần được bảo vệ vì có thể tiết lộ topology, tên operation và thông tin vận hành.

## 4. Phân biệt PrometheusHttpServer, Prometheus receiver và Prometheus exporter

Tên các thành phần Prometheus trong hệ sinh thái OpenTelemetry dễ gây nhầm lẫn. Chúng nằm ở các vị trí khác nhau trong pipeline:

| Thành phần | Vị trí | Vai trò | Hướng thu thập |
|---|---|---|---|
| `PrometheusHttpServer` trong Java SDK | Ứng dụng | Expose metrics từ SDK qua HTTP endpoint | Prometheus scrape ứng dụng |
| `prometheus` receiver của Collector | Collector | Scrape endpoint Prometheus của ứng dụng hoặc hệ thống khác | Collector pull từ target |
| `prometheus` exporter của Collector | Collector | Expose metrics pipeline của Collector dưới dạng endpoint Prometheus | Prometheus scrape Collector |
| `otlp` receiver của Collector | Collector | Nhận metrics được ứng dụng push bằng OTLP | Ứng dụng push đến Collector |
| `otlp` exporter của Collector | Collector | Gửi metrics từ pipeline đến backend OTLP | Collector push đến backend |

Prometheus receiver và exporter là hai component khác nhau. Receiver scrape các target rồi đưa metrics vào pipeline Collector. Exporter expose metrics đã qua pipeline để một Prometheus server khác scrape. Cần kiểm tra distribution Collector đang dùng có chứa component tương ứng hay không; một số component có thể chỉ có trong bản contrib hoặc distribution tùy chỉnh.

## 5. Dùng Collector làm trung gian

Collector giúp tách cách ứng dụng phát metrics khỏi backend lưu trữ. Có thể triển khai theo hai hướng chính.

### 5.1. Ứng dụng push OTLP đến Collector

Ứng dụng export OTLP đến Collector. Collector nhận qua OTLP receiver, xử lý và export đến backend:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:

exporters:
  otlp/backend:
    endpoint: metrics-backend:4317
    tls:
      insecure: false

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

Đây là cấu hình khung để minh họa luồng; TLS certificate, authentication, retry và endpoint cần được cấu hình theo backend thực tế. Không bật receiver trên mọi interface nếu không cần thiết. Bảo vệ cổng nhận OTLP bằng network policy và xác thực phù hợp.

### 5.2. Collector scrape endpoint của ứng dụng

Collector có thể dùng Prometheus receiver để scrape endpoint của ứng dụng. Sau đó, pipeline có thể export OTLP đến backend:

```yaml
receivers:
  prometheus:
    config:
      scrape_configs:
        - job_name: checkout-api
          scrape_interval: 15s
          static_configs:
            - targets: ["checkout-api:9464"]

processors:
  batch:

exporters:
  otlp/backend:
    endpoint: metrics-backend:4317
    tls:
      insecure: false

service:
  pipelines:
    metrics:
      receivers: [prometheus]
      processors: [batch]
      exporters: [otlp/backend]
```

Trong môi trường thực tế, cần dùng service discovery phù hợp thay vì danh sách target tĩnh nếu instance thay đổi thường xuyên. Prometheus receiver cần được hỗ trợ bởi bản Collector đang triển khai. Collector phải truy cập được endpoint scrape qua network policy.

### 5.3. Prometheus scrape endpoint của Collector

Một lựa chọn khác là ứng dụng push OTLP đến Collector, sau đó Collector expose metrics endpoint bằng Prometheus exporter để Prometheus scrape:

```yaml
receivers:
  otlp:
    protocols:
      grpc:

processors:
  batch:

exporters:
  prometheus:
    endpoint: "0.0.0.0:9464"

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [prometheus]
```

Trong sơ đồ này, ứng dụng vẫn push OTLP đến Collector; Prometheus pull dữ liệu từ endpoint mà Collector expose. Đây là mô hình kết hợp hai hướng ở hai ranh giới khác nhau. Không nhầm nó với việc Prometheus scrape trực tiếp endpoint của từng ứng dụng.

## 6. Chọn push hay pull?

Không có mô hình nào tốt hơn trong mọi môi trường. Quyết định phụ thuộc vòng đời workload, topology mạng, cơ chế discovery, yêu cầu bảo mật và hệ thống backend.

| Điều kiện | Push phù hợp hơn khi | Pull phù hợp hơn khi |
|---|---|---|
| Network | Ứng dụng chỉ được phép outbound | Scraper có thể truy cập endpoint của ứng dụng |
| Discovery | Instance thay đổi nhanh hoặc khó discovery | Có service discovery ổn định |
| Workload | Job ngắn hạn, batch, serverless | Service chạy lâu dài |
| Kiểm soát lịch | Ứng dụng cần chủ động export theo interval | Nền tảng thu thập cần điều khiển scrape interval |
| Health | Theo dõi lỗi export/receiver | Theo dõi target scrape success/failure |
| Hạ tầng | Có Collector endpoint gần ứng dụng | Có Prometheus hoặc Collector scraper quản lý targets |

Các câu hỏi nên trả lời trước khi chọn:

1. Instance có tồn tại đủ lâu để được scrape không?
2. Hệ thống thu thập có thể discovery và truy cập mọi instance không?
3. Network policy cho phép inbound scrape hay chỉ cho outbound OTLP?
4. Có cần Collector làm gateway tập trung không?
5. Mức độ trễ metrics chấp nhận được là bao lâu?
6. Khi Collector/backend mất kết nối, ứng dụng xử lý export failure thế nào?
7. Endpoint metrics có thể được bảo vệ và giới hạn truy cập ra sao?

## 7. Temporality và ý nghĩa dữ liệu khi export

OpenTelemetry Metrics SDK có thể export metric data với aggregation temporality như cumulative hoặc delta tùy instrument, reader và exporter hỗ trợ. Đây là thuộc tính của dữ liệu metrics, không đồng nghĩa với push hoặc pull:

- **Cumulative:** datapoint biểu diễn tổng tích lũy từ điểm bắt đầu của chuỗi dữ liệu.
- **Delta:** datapoint biểu diễn phần thay đổi trong một khoảng thời gian.

Push không mặc nhiên có nghĩa delta và pull không mặc nhiên có nghĩa cumulative. Exporter/reader và backend cần thống nhất semantics. Prometheus exposition thường biểu diễn counter theo dạng cumulative; khi chuyển dữ liệu giữa OTLP và Prometheus, cần kiểm tra cách exporter chuyển temporality, reset và histogram aggregation.

Với Counter, cumulative reset khi process khởi động lại có thể được nhận diện qua Resource/instance và timestamp. Với Histogram, bucket boundaries và aggregation cần tương thích với backend. Với UpDownCounter, dữ liệu là Sum không đơn điệu; không được xử lý như Counter chỉ tăng.

## 8. Chu kỳ export và scrape interval

Push interval và pull scrape interval là hai lịch độc lập:

- `PeriodicMetricReader` xác định chu kỳ SDK collect/export.
- Prometheus scrape config xác định tần suất scraper gọi endpoint.

Nếu ứng dụng push mỗi 60 giây nhưng dashboard kỳ vọng cập nhật mỗi 10 giây, dữ liệu mới vẫn chỉ đến theo chu kỳ push. Nếu Prometheus scrape mỗi 5 giây trong khi metric chỉ thay đổi mỗi phút, nhiều lần scrape có thể đọc cùng một giá trị cumulative.

Khi chọn interval, cân nhắc:

- Độ trễ từ lúc measurement được ghi đến lúc backend nhận.
- Số lượng service và instance.
- Số lượng instruments và cardinality.
- Kích thước payload mỗi lần export/scrape.
- Tải tạo ra bởi request scrape và xử lý export.
- Khả năng xử lý của Collector/backend.

Không đặt interval quá thấp chỉ để dashboard trông cập nhật nhanh. Cần đo tải thực tế và chọn khoảng thời gian phù hợp với mục đích quan sát.

## 9. Nhiều MetricReader trong một SDK

Một `SdkMeterProvider` có thể đăng ký nhiều `MetricReader` nếu cần xuất metrics qua nhiều pipeline, ví dụ một reader push OTLP và một reader expose Prometheus endpoint. Cách này có thể hỗ trợ chuyển đổi backend hoặc tích hợp đồng thời, nhưng cũng làm tăng công việc collection, bộ nhớ và tài nguyên.

Trước khi đăng ký nhiều reader:

- Xác định mỗi reader phục vụ backend hoặc use case nào.
- Kiểm tra Views, aggregation và temporality mà từng reader yêu cầu.
- Đánh giá tác động của collection/export bổ sung.
- Tránh để cùng một backend nhận hai bản sao metric không chủ ý.
- Quản lý shutdown cho tất cả reader/exporter.

Ví dụ cấu trúc:

```java
SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setResource(resource)
    .registerMetricReader(otlpPeriodicReader)
    .registerMetricReader(prometheusReader)
    .build();
```

Chỉ dùng cấu hình này khi thật sự cần hai đường xuất. Nếu starter hoặc agent đã sở hữu MeterProvider, việc tự tạo provider thứ hai để expose endpoint có thể làm dữ liệu tách Resource hoặc tạo duplicate series.

## 10. Bảo mật endpoint và kênh export

Metrics có thể tiết lộ tên operation, route, phiên bản service, topology, tải hệ thống và một số dimension nội bộ. Vì vậy:

- Với push, dùng TLS và authentication khi gửi OTLP qua mạng không tin cậy.
- Với pull, chỉ expose endpoint trên mạng scraper được phép truy cập.
- Không expose endpoint metrics trực tiếp ra Internet nếu không có lớp bảo vệ phù hợp.
- Giới hạn quyền truy cập vào endpoint và Collector receiver.
- Không đưa secret hoặc PII vào metric attributes.
- Kiểm soát cardinality để tránh cả rủi ro vận hành và chi phí lưu trữ.
- Không coi việc endpoint chỉ dùng cổng nội bộ là thay thế cho network policy.

## 11. Spring Boot Actuator và OpenTelemetry Prometheus endpoint

Spring Boot Actuator có thể expose metrics qua Micrometer registry, ví dụ endpoint `/actuator/prometheus` khi có Prometheus registry phù hợp. Đây là pipeline của Micrometer. `PrometheusHttpServer` là exporter/reader cho OpenTelemetry Metrics SDK. Hai endpoint có thể cùng tồn tại nhưng không tự động là cùng một nguồn dữ liệu.

Trước khi bật cả hai, xác định:

- Metric nào được ghi bởi Micrometer và metric nào được ghi bởi OpenTelemetry API.
- Có bridge hoặc registry nào đang chuyển metrics giữa hai hệ thống không.
- Có nguy cơ export trùng metric name hoặc cùng phép đo qua hai endpoint không.
- Prometheus scrape target nào là nguồn chính thức cho từng metric.

Không giả định `/actuator/prometheus` sẽ tự động scrape toàn bộ metrics của OpenTelemetry SDK nếu chưa cấu hình bridge/registry. Tương tự, `PrometheusHttpServer` không mặc nhiên expose mọi metric do Micrometer tạo ra.

## 12. Lỗi thường gặp và cách điều tra

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Push không đến Collector | Sai endpoint, protocol, TLS hoặc network route | Kiểm tra exporter, receiver và kết nối OTLP |
| Pull scrape thất bại | Endpoint không reachable, port/path sai hoặc target chưa discovery | Kiểm tra `/metrics`, scrape config và network policy |
| Metrics đến backend chậm | Push interval hoặc scrape interval quá dài | Điều chỉnh interval theo yêu cầu và tải |
| Instance ngắn hạn mất metrics | Job kết thúc trước lần scrape kế tiếp | Dùng push đến Collector phù hợp với vòng đời workload |
| Metric xuất hiện hai lần | Nhiều reader/registry/endpoint cùng gửi một phép đo | Xác định pipeline sở hữu metric và bỏ đường trùng |
| Cardinality tăng bất thường | Attributes có ID hoặc giá trị tự do | Dùng Views/attribute filtering và dimension hữu hạn |
| Dữ liệu reset sau restart | Process/instance mới hoặc temporality bị hiểu sai | Kiểm tra Resource instance và reset semantics |
| Collector hết bộ nhớ hoặc quá tải | Nhiều instance push đồng thời hoặc scrape quá dày | Điều chỉnh interval, batch, capacity và scale Collector |

## 13. Quy trình triển khai trong Java/Spring Boot

1. Xác định workload là service dài hạn, job ngắn hạn hay serverless.
2. Kiểm tra topology mạng và khả năng discovery để chọn push hoặc pull.
3. Nếu push, cấu hình `PeriodicMetricReader`, OTLP exporter, endpoint, protocol và interval.
4. Nếu pull, expose `PrometheusHttpServer` hoặc endpoint Prometheus tương thích và cấu hình scraper.
5. Nếu dùng Collector, chọn OTLP receiver cho push hoặc Prometheus receiver cho scrape; chọn exporter theo backend đích.
6. Kiểm tra Resource, metric names, attributes, cardinality và temporality.
7. Chọn interval để cân bằng độ trễ cập nhật với tải.
8. Bảo vệ endpoint và kênh export bằng network policy, TLS và authentication phù hợp.
9. Nếu có nhiều reader hoặc Micrometer endpoint, kiểm tra duplicate series và quyền sở hữu từng metric.
10. Kiểm thử khi Collector/scraper tạm thời không sẵn sàng và xác nhận hành vi phục hồi.

## 14. Những điểm cần ghi nhớ

- Push nghĩa là SDK/ứng dụng chủ động export; pull nghĩa là scraper gọi endpoint để thu thập.
- `PeriodicMetricReader` kết hợp MetricExporter là mô hình push phổ biến của OpenTelemetry Java.
- `PrometheusHttpServer` expose endpoint để Prometheus scrape và được đăng ký như MetricReader.
- Collector có OTLP receiver để nhận push, Prometheus receiver để scrape và Prometheus exporter để expose endpoint cho scraper.
- Prometheus receiver và Prometheus exporter của Collector có vai trò ngược nhau.
- Push phù hợp với outbound-only, workload ngắn hạn hoặc môi trường khó discovery; pull phù hợp với target ổn định và scraper truy cập được.
- Push/pull độc lập với cumulative/delta temporality; cần kiểm tra semantics của reader, exporter và backend.
- Nhiều MetricReader có thể dùng chung provider nhưng làm tăng chi phí và cần tránh duplicate metrics.
- Bảo vệ endpoint scrape và kênh OTLP; không để metric attributes chứa dữ liệu nhạy cảm.
- Phân biệt Prometheus endpoint của Micrometer Actuator với Prometheus exporter của OpenTelemetry SDK.
