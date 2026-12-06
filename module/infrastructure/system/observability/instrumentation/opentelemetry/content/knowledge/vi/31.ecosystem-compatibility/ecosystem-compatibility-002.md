# Tích hợp hệ truy vết như Jaeger hoặc Tempo qua đường xuất phù hợp

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vai trò của OpenTelemetry SDK, OTLP exporter, Collector và trace backend trong đường đi của traces.
- Chọn Jaeger hoặc Grafana Tempo làm hệ lưu trữ và truy vấn traces cho ứng dụng Java/Spring Boot.
- Cấu hình Java Agent hoặc SDK gửi OTLP/gRPC và OTLP/HTTP đến backend trực tiếp hoặc qua Collector.
- Cấu hình Jaeger OTLP receiver và Tempo distributor receiver đúng protocol, endpoint và địa chỉ bind.
- Thiết kế Collector pipeline nhận traces một lần và định tuyến đến một hoặc nhiều backend.
- Phân biệt cổng ingest với cổng query/UI và kiểm tra trace đã được lưu.
- Thiết kế TLS, authentication, multi-tenancy, sampling và retention phù hợp với môi trường triển khai.
- Di chuyển khỏi Jaeger client/exporter cũ sang OpenTelemetry API/SDK và OTLP.
- Chẩn đoán lỗi protocol, endpoint, network, sampling, storage và truy vấn.

## Bối cảnh

Bài thuộc chương **Tương thích hệ sinh thái** trong module **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**. Module hướng dẫn tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot để thu thập traces, metrics và logs có ngữ cảnh thống nhất; thiết kế spans, propagation, sampling, semantic conventions và xuất telemetry qua Collector để chẩn đoán luồng yêu cầu xuyên dịch vụ.

OpenTelemetry chuẩn hóa cách ứng dụng tạo và truyền telemetry. Jaeger và Grafana Tempo là các hệ thống nhận, lưu trữ và truy vấn distributed traces. Chúng không yêu cầu ứng dụng phải dùng SDK riêng của từng backend: ứng dụng có thể instrument bằng OpenTelemetry Java Agent hoặc OpenTelemetry SDK, sau đó gửi traces qua OpenTelemetry Protocol (OTLP).

Trong kiến trúc này, cần phân biệt ba vai trò:

- **Instrumentation và SDK:** tạo spans, gắn Resource/attributes, áp dụng sampler và quản lý export.
- **Collector hoặc OTLP receiver:** nhận telemetry, xử lý/batch/filter/routing và chuyển tiếp.
- **Trace backend:** lưu traces, cung cấp API/UI để tìm kiếm và phân tích.

Jaeger và Tempo tập trung vào traces. Jaeger không lưu metrics và logs như các signal độc lập của OpenTelemetry. Tempo cũng là trace backend; metrics generator của Tempo có thể tạo một số metrics dẫn xuất từ spans, nhưng không thay thế metrics backend hoặc log backend. Vì vậy, một hệ observability đầy đủ thường định tuyến traces đến Jaeger/Tempo, metrics đến Prometheus hoặc hệ tương thích, và logs đến hệ lưu trữ log.

## 1. Đường đi chuẩn từ Java/Spring Boot đến trace backend

Một ứng dụng đã được instrument có thể gửi traces trực tiếp đến Jaeger/Tempo qua OTLP, hoặc gửi đến OpenTelemetry Collector trước:

```mermaid
flowchart LR
    A[Java / Spring Boot] --> B[OpenTelemetry Java Agent or SDK]
    B --> C[OTLP exporter]
    C --> D[OpenTelemetry Collector]
    D --> E[Jaeger]
    D --> F[Grafana Tempo]
    D --> G[Metrics backend]
    D --> H[Logs backend]
    E --> I[Jaeger UI / Query API]
    F --> J[Grafana Explore / TraceQL]
```

Collector không phải điều kiện bắt buộc để dùng Jaeger hoặc Tempo. Với môi trường local, ứng dụng có thể gửi trực tiếp đến OTLP receiver của backend. Trong production, Collector thường hữu ích để tập trung TLS/authentication, batching, retry, filtering, tail sampling, tenant routing và fan-out đến nhiều backend.

### 1.1. OTLP là giao thức kết nối, Jaeger/Tempo là backend

OTLP định nghĩa cách gửi trace data bằng Protobuf qua gRPC hoặc HTTP. Backend quyết định cách lưu trữ, truy vấn và hiển thị dữ liệu. Không cần chuyển spans sang một định dạng Jaeger riêng khi Jaeger đã nhận OTLP.

| Thành phần | Trách nhiệm |
|---|---|
| OpenTelemetry Java Agent | Instrument thư viện/framework và khởi tạo SDK |
| OpenTelemetry SDK | Quản lý TracerProvider, sampler, span processors và exporters |
| OTLP exporter | Gửi spans qua gRPC hoặc HTTP |
| OpenTelemetry Collector | Nhận, xử lý và định tuyến telemetry |
| Jaeger | Nhận và lưu traces, cung cấp query API và UI |
| Grafana Tempo | Nhận và lưu traces, phục vụ truy vấn qua Grafana/API |
| Grafana | Hiển thị traces từ Tempo và liên kết với metrics/logs |

### 1.2. Cổng ingest và cổng query khác nhau

Các cổng thường gặp trong triển khai mặc định:

| Hệ thống | Cổng | Chức năng |
|---|---:|---|
| Jaeger OTLP/gRPC | 4317 | Nhận traces qua OTLP gRPC |
| Jaeger OTLP/HTTP | 4318 | Nhận traces qua OTLP HTTP, endpoint trace là /v1/traces |
| Jaeger UI/query HTTP | 16686 | Giao diện và query API |
| Tempo OTLP/gRPC | 4317 | Distributor nhận traces qua OTLP gRPC |
| Tempo OTLP/HTTP | 4318 | Distributor nhận traces qua OTLP HTTP |
| Tempo HTTP API | 3200 | API truy vấn và endpoint vận hành |
| Grafana UI | 3000 | Explore traces khi dùng Tempo datasource |

Cổng mặc định có thể được thay đổi theo cấu hình, Helm chart, reverse proxy hoặc deployment topology. Không gửi OTLP vào cổng UI/query và không dùng cổng ingest làm URL datasource của Grafana.

## 2. Chọn Jaeger hay Grafana Tempo

Cả hai đều có thể nhận OTLP traces. Lựa chọn phụ thuộc vào kiến trúc lưu trữ, cách truy vấn, quy mô, khả năng vận hành và hệ sinh thái hiện có.

| Tiêu chí | Jaeger | Grafana Tempo |
|---|---|---|
| Mục tiêu | Distributed tracing backend có query API và UI riêng | Distributed tracing backend tích hợp sâu với Grafana |
| Ingest | OTLP, Jaeger và Zipkin receiver tùy phiên bản/cấu hình | OTLP là định dạng khuyến nghị; hỗ trợ thêm Jaeger/Zipkin/Kafka |
| Giao diện | Jaeger UI tích hợp | Grafana Explore và Tempo datasource |
| Truy vấn | Tìm service, operation, tags và trace qua Jaeger query APIs | TraceQL và trace search qua Grafana/Tempo API |
| Lưu trữ | Tùy storage backend và deployment mode | Object storage là mô hình phổ biến cho triển khai mở rộng |
| Metrics từ traces | Có thể bật Service Performance Monitoring và các thành phần liên quan | Metrics generator có thể tạo span metrics/service graphs |
| Logs/metrics gốc | Cần backend khác | Cần backend khác |
| Triển khai | All-in-one cho local; collector/query/ingester cho triển khai tách vai trò | Monolithic cho đơn giản; microservices mode cho triển khai phân tán |

### 2.1. Khi nào chọn Jaeger?

Jaeger phù hợp khi:

- Nhóm vận hành muốn giao diện truy vấn traces riêng và quen với mô hình Jaeger.
- Cần tiếp tục hỗ trợ các producer cũ đang gửi Jaeger hoặc Zipkin format trong giai đoạn migration.
- Muốn triển khai các vai trò collector, query và ingester riêng khi quy mô tăng.
- Muốn dùng Jaeger query API và hệ sinh thái công cụ đã tích hợp với Jaeger.

Jaeger v2 được xây dựng trên OpenTelemetry Collector framework và cấu hình bằng YAML pipeline tương tự Collector. Jaeger all-in-one thuận tiện cho thử nghiệm nhưng cấu hình in-memory mặc định không phù hợp để giữ dữ liệu lâu dài qua restart.

### 2.2. Khi nào chọn Tempo?

Tempo phù hợp khi:

- Tổ chức đã dùng Grafana cho dashboards, alerts và Explore.
- Muốn lưu trữ traces trên object storage trong kiến trúc mở rộng.
- Muốn điều tra trace bằng TraceQL và liên kết với metrics/logs qua Grafana.
- Muốn ingest OTLP trực tiếp hoặc qua Collector/Alloy.

Tempo tách việc ingest và query. Distributor nhận traces; các thành phần xử lý và lưu trữ ghi trace blocks vào backend được cấu hình; querier/query frontend phục vụ truy vấn. Trong deployment đơn giản, các thành phần có thể chạy trong một process; microservices mode cần kiến trúc lưu trữ và queue phù hợp.

### 2.3. Không cần đổi instrumentation khi đổi backend

Nếu ứng dụng đã gửi OTLP và semantic conventions ổn định, có thể đổi destination từ Jaeger sang Tempo bằng cách đổi endpoint hoặc Collector exporter. Không nên đổi span names, Resource attributes hay business instrumentation chỉ để phù hợp một giao diện UI, trừ khi có lý do rõ ràng.

## 3. Jaeger nhận OTLP traces

Jaeger backend hỗ trợ nhận traces trực tiếp bằng OTLP từ Jaeger v1.35 trở lên. Các Jaeger client/SDK riêng đã được retire; ứng dụng mới nên dùng OpenTelemetry API, SDK và instrumentation rồi gửi OTLP đến Jaeger.

### 3.1. Chạy Jaeger all-in-one để thử nghiệm

Jaeger 2.x có thể chạy all-in-one trong container:

```bash
docker run --rm --name jaeger \
  -p 16686:16686 \
  -p 4317:4317 \
  -p 4318:4318 \
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
```

Mở http://localhost:16686 để dùng Jaeger UI. All-in-one mặc định dùng in-memory storage trong ví dụ khởi động nhanh; traces có thể mất khi container restart. Chỉ dùng cách này cho local development, demo và integration tests.

Với Jaeger v1 all-in-one, OTLP receiver có thể cần bật bằng biến COLLECTOR_OTLP_ENABLED=true tùy phiên bản và cách đóng gói. Không áp dụng biến cấu hình v1 cho Jaeger v2 mà chưa kiểm tra tài liệu version tương ứng.

### 3.2. Cấu hình Jaeger v2

Jaeger v2 nhận cấu hình qua YAML file với cấu trúc receivers/processors/exporters/extensions tương tự OpenTelemetry Collector. Ví dụ một đoạn receiver OTLP:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318
```

Đoạn trên chỉ mô tả phần nhận OTLP; file Jaeger v2 hoàn chỉnh còn phải khai báo pipeline, storage extension và query extension phù hợp với role triển khai. Dùng ví dụ cấu hình chính thức của đúng phiên bản Jaeger và backend storage đang chọn.

Jaeger v2 có thể đọc environment variables trong YAML thông qua cú pháp cấu hình của chính Jaeger, nhưng không hoạt động giống hoàn toàn cơ chế environment configuration của Jaeger v1. Ưu tiên config file versioned và kiểm tra schema của release đang chạy.

### 3.3. Gửi trực tiếp từ Java Agent đến Jaeger

Với Java Agent, cấu hình OTLP exporter trỏ đến Jaeger:

```bash
OTEL_SERVICE_NAME=orders-api \
OTEL_TRACES_EXPORTER=otlp \
OTEL_EXPORTER_OTLP_PROTOCOL=grpc \
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger:4317 \
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

Nếu dùng OTLP/HTTP:

```bash
OTEL_SERVICE_NAME=orders-api \
OTEL_TRACES_EXPORTER=otlp \
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf \
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger:4318 \
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

Với OTLP/HTTP, endpoint tổng quát thường được exporter bổ sung path /v1/traces. Nếu đặt endpoint riêng cho traces, URL phải theo quy tắc endpoint riêng của exporter; không nối path hai lần. Với Java Agent 2.x, hãy khai báo rõ protocol để tránh phụ thuộc mặc định khác nhau giữa các phiên bản.

Jaeger chỉ nhận trace signal trong pipeline OTLP này. Nếu cùng ứng dụng gửi metrics và logs, hãy cấu hình exporter/pipeline khác cho backend tương ứng.

## 4. Tempo nhận OTLP traces

Tempo nhận OTLP ở distributor. OTLP/gRPC thường dùng cổng 4317 và OTLP/HTTP dùng cổng 4318. Grafana Tempo khuyến nghị OTLP làm giao thức ingest cho các ứng dụng OpenTelemetry và Collector.

### 4.1. Cấu hình receiver OTLP của Tempo

Đoạn cấu hình receiver:

```yaml
server:
  http_listen_port: 3200

distributor:
  receivers:
    otlp:
      protocols:
        grpc:
          endpoint: 0.0.0.0:4317
        http:
          endpoint: 0.0.0.0:4318
```

Đây là phần receiver/query server, cần ghép với cấu hình storage, WAL, compaction và deployment mode của Tempo. Không dùng đoạn này như một cấu hình production hoàn chỉnh nếu chưa cấu hình nơi lưu trace blocks và các thành phần cần thiết.

Từ Tempo 2.7, receiver OTLP mặc định bind vào localhost thay vì mọi network interface. Khi chạy trong Docker/Kubernetes và nhận dữ liệu từ Collector hoặc ứng dụng ở container khác, cần cấu hình endpoint bind có thể truy cập như ví dụ 0.0.0.0. Chỉ mở receiver trong network tin cậy hoặc bảo vệ bằng TLS, authentication và network policy.

### 4.2. Gửi trực tiếp từ Java Agent đến Tempo

OTLP/gRPC:

```bash
OTEL_SERVICE_NAME=orders-api \
OTEL_TRACES_EXPORTER=otlp \
OTEL_EXPORTER_OTLP_PROTOCOL=grpc \
OTEL_EXPORTER_OTLP_ENDPOINT=http://tempo:4317 \
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

OTLP/HTTP:

```bash
OTEL_SERVICE_NAME=orders-api \
OTEL_TRACES_EXPORTER=otlp \
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf \
OTEL_EXPORTER_OTLP_ENDPOINT=http://tempo:4318 \
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

Trong Grafana, thêm Tempo datasource trỏ đến HTTP query endpoint của Tempo, thường là http://tempo:3200 trong cùng network. Sau đó mở Explore, chọn Tempo datasource và tìm traces theo service name, Trace ID hoặc TraceQL.

### 4.3. Multi-tenancy trong Tempo

Khi bật multi-tenancy, Tempo dùng header X-Scope-OrgID để xác định tenant. Collector exporter cần gửi header đúng với tenant đích:

```yaml
exporters:
  otlp/tempo:
    endpoint: tempo:4317
    headers:
      X-Scope-OrgID: team-orders
    tls:
      insecure: true
```

Ví dụ trên chỉ dùng insecure: true trong môi trường thử nghiệm không có TLS. Trong production, cấu hình TLS và xác thực phù hợp; không cho phép client tùy ý tự chọn tenant nếu chưa có cơ chế kiểm soát danh tính và routing.

## 5. Dùng OpenTelemetry Collector làm điểm xuất trung tâm

Collector cho phép ứng dụng chỉ cần biết một OTLP endpoint. Platform có thể thay backend, thêm sampling/filtering, thêm tenant routing hoặc gửi traces đến nhiều nơi mà không sửa ứng dụng.

### 5.1. Collector nhận OTLP và gửi traces đến Jaeger

Ví dụ pipeline dùng OTLP/gRPC:

```yaml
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
    limit_mib: 400
  batch:

exporters:
  otlp/jaeger:
    endpoint: jaeger:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/jaeger]
```

Exporter otlp dùng gRPC. tls.insecure: true chỉ phù hợp với local development hoặc network thử nghiệm không có TLS. Production cần cấu hình CA và TLS phù hợp với receiver Jaeger.

### 5.2. Collector gửi traces đến Tempo qua gRPC

Thay exporter đích:

```yaml
exporters:
  otlp/tempo:
    endpoint: tempo:4317
    tls:
      insecure: true
```

Trong pipeline:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/tempo]
```

Nếu Tempo bật TLS, Collector phải trust CA của Tempo và dùng client certificate/key khi yêu cầu mTLS. Nếu Tempo bật multi-tenancy, thêm header tenant theo policy đã được xác thực.

### 5.3. Collector gửi traces đến Tempo qua HTTP

Dùng otlphttp exporter:

```yaml
exporters:
  otlphttp/tempo:
    endpoint: http://tempo:4318
```

Với endpoint gốc, exporter sẽ tạo đường dẫn signal theo OTLP/HTTP, ví dụ /v1/traces. Nếu dùng signal-specific endpoint, cung cấp URL hoàn chỉnh đúng theo exporter config. Khi có reverse proxy, kiểm tra proxy không loại bỏ path hoặc thay đổi method/body.

### 5.4. Fan-out traces đến cả Jaeger và Tempo

Collector có thể export cùng trace pipeline đến nhiều backend:

```yaml
exporters:
  otlp/jaeger:
    endpoint: jaeger:4317
    tls:
      insecure: true
  otlp/tempo:
    endpoint: tempo:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/jaeger, otlp/tempo]
```

Fan-out hữu ích trong giai đoạn migration hoặc so sánh backend. Nó cũng làm tăng network traffic, storage, ingestion và chi phí index. Nếu một exporter lỗi, theo dõi queue/retry của exporter đó; không mặc định hai backend luôn có cùng dữ liệu chỉ vì cùng nằm trong một pipeline.

### 5.5. Định tuyến metrics và logs sang backend riêng

Jaeger và Tempo là trace backends. Một Collector có thể khai báo nhiều pipeline:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/tempo]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [prometheusremotewrite/metrics]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlphttp/logs]
```

Tên exporter trong ví dụ metrics/logs là placeholder cho backend tương ứng; cần khai báo exporter instance hợp lệ trong phần exporters. Không khai báo một exporter Jaeger hoặc Tempo như thể nó lưu được metrics/logs.

## 6. Cấu hình Spring Boot và Java Agent

### 6.1. Dùng Java Agent

Java Agent là cách nhanh để instrument framework và thư viện được hỗ trợ. Ví dụ ứng dụng gửi traces đến Collector:

```bash
OTEL_SERVICE_NAME=orders-api \
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=staging \
OTEL_TRACES_EXPORTER=otlp \
OTEL_EXPORTER_OTLP_PROTOCOL=grpc \
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317 \
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

Khi Collector chuyển tiếp đến Jaeger hoặc Tempo, ứng dụng không cần biết backend cụ thể. Thay đổi backend chỉ cần cập nhật Collector exporter.

### 6.2. Dùng Spring Boot OpenTelemetry SDK integration

Nếu ứng dụng tự quản lý OpenTelemetry SDK, cấu hình OtlpGrpcSpanExporter hoặc OtlpHttpSpanExporter và BatchSpanProcessor. Với Java SDK, dependency exporter phải tương thích version với API/SDK đang dùng.

Ví dụ khởi tạo exporter gRPC ở mức minh họa:

```java
OtlpGrpcSpanExporter spanExporter =
    OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .addSpanProcessor(
            BatchSpanProcessor.builder(spanExporter).build())
        .setResource(
            Resource.getDefault().merge(
                Resource.create(
                    Attributes.of(
                        AttributeKey.stringKey("service.name"),
                        "orders-api"))))
        .build();
```

Đây là phần cấu hình TracerProvider cốt lõi; ứng dụng production còn cần đăng ký OpenTelemetrySdk, cấu hình propagators, shutdown hook và quản lý lifecycle. Không khởi tạo SDK thứ hai nếu Spring Boot starter hoặc Java Agent đã quản lý SDK cho process.

### 6.3. Không trộn hai chủ sở hữu SDK

Một lỗi thường gặp là vừa nạp Java Agent, vừa tự tạo một global SDK khác trong Spring configuration. Điều này có thể gây duplicate spans, context không thống nhất hoặc exporter gửi dữ liệu hai lần.

Chọn một mô hình rõ:

- Java Agent sở hữu auto-instrumentation và SDK; ứng dụng dùng OpenTelemetry API để tạo span thủ công nếu cần.
- Spring Boot starter/SDK configuration sở hữu provider và exporter; không nạp Java Agent cùng lúc trừ khi đã thiết kế rõ cách tích hợp.

Khi dùng Java Agent, có thể lấy OpenTelemetry API được agent cung cấp qua global API để tạo custom spans thay vì tạo SDK độc lập.

## 7. Chuẩn hóa Resource và trace data

Để truy vấn nhất quán trong Jaeger hoặc Tempo, các service nên chia sẻ conventions:

- service.name: tên service ổn định, không chứa pod ID hoặc instance ID.
- service.namespace: nhóm sản phẩm/domain nếu có.
- service.version: version ứng dụng.
- deployment.environment.name: môi trường triển khai.
- cloud.region, k8s.cluster.name, k8s.namespace.name: metadata hạ tầng phù hợp.

Tránh dùng các giá trị thay đổi theo request như user ID, order ID hoặc request ID làm Resource attributes. Những giá trị đó thuộc span attributes hoặc log fields theo mục đích và chính sách dữ liệu.

### 7.1. Span names và semantic conventions

Backend có thể hiển thị mọi span, nhưng chất lượng tìm kiếm phụ thuộc cách đặt tên và attributes:

- HTTP spans tuân theo HTTP semantic conventions.
- Database spans dùng database semantic conventions và tránh ghi raw query chứa dữ liệu nhạy cảm.
- Messaging spans phản ánh operation và destination phù hợp.
- Custom spans dùng tên operation có ý nghĩa, không đưa ID động vào span name.

Ví dụ tên span tốt:

```text
POST /api/orders
orders.validate
payment.authorize
SELECT orders
```

Tránh tên span như POST /api/orders/12345 hoặc payment.authorize.customer-987, vì giá trị động làm tăng cardinality và gây khó tìm kiếm.

## 8. Propagation và liên kết giữa service

Jaeger/Tempo lưu trace data sau khi export; chúng không tự nối hai request thành một trace nếu context propagation đã bị mất trước đó.

Với HTTP, OpenTelemetry thường dùng W3C Trace Context:

```text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Kiểm tra:

1. Server instrumentation extract incoming context.
2. Server span trở thành active span.
3. Client instrumentation inject context vào outbound request.
4. Downstream server tạo child span từ parent context.
5. Tất cả spans giữ cùng Trace ID và có Span ID riêng.

Nếu mỗi service tạo một Trace ID độc lập, backend vẫn hiển thị các trace riêng lẻ nhưng không có một distributed trace xuyên dịch vụ. Hãy kiểm tra propagators, proxy/header allowlist, async context và message headers.

## 9. Sampling và tính đầy đủ của traces

Sampling thường xảy ra trước khi backend lưu dữ liệu:

- Head sampling trong SDK quyết định từ đầu trace có được ghi/export hay không.
- Parent-based sampling giúp các service downstream tôn trọng sampled flag từ parent context.
- Tail sampling trong Collector có thể quyết định dựa trên toàn bộ trace, nhưng cần routing để các spans của cùng Trace ID đến đúng sampler instance.

Jaeger và Tempo chỉ có thể truy vấn những spans đã được gửi và lưu. Nếu trace không xuất hiện, kiểm tra sampler trước khi kết luận backend hỏng.

Trong giai đoạn kiểm thử integration, có thể dùng sampling phù hợp để giữ các request test. Không nên bật 100% sampling trong production chỉ để xử lý một lỗi tìm kiếm. Khi thay sampling ratio giữa hai backend trong fan-out, hai backend có thể lưu dữ liệu khác nhau nếu việc sampling diễn ra ở pipeline riêng.

## 10. TLS, authentication và network boundaries

### 10.1. OTLP/gRPC

Collector và backend cần thống nhất:

- Hostname và port.
- gRPC transport.
- TLS CA trust.
- Server certificate name.
- Client certificate/key nếu dùng mTLS.
- Authentication metadata nếu backend yêu cầu.

tls.insecure: true trong Collector exporter chỉ nên dùng local development. Production nên bật TLS và không bỏ xác minh certificate.

### 10.2. OTLP/HTTP

Với HTTP, kiểm tra:

- Scheme http hoặc https.
- Port và base path.
- /v1/traces path.
- Content type và Protobuf payload.
- HTTP headers/authentication.
- Reverse proxy timeout, body size và request routing.

Nếu nhận HTTP 404, có thể exporter gửi sai path hoặc proxy strip prefix. Nếu 401/403, kiểm tra token, tenant và quyền ghi traces.

### 10.3. Bảo vệ query/UI

Ingest endpoint và query/UI endpoint có thể có quyền truy cập khác nhau. Không công khai Jaeger UI hoặc Tempo query API trực tiếp ra Internet nếu chưa có authentication, TLS, authorization và network controls.

Đặc biệt, traces có thể chứa URL, database attributes, exception messages, tenant identifiers và business metadata. Hãy kiểm tra data minimization và access policy trước khi mở quyền truy vấn rộng.

## 11. Tìm trace trong Jaeger và Tempo

### 11.1. Jaeger UI

Mở Jaeger UI, chọn service name, operation và time range. Có thể tìm theo:

- Service.
- Operation.
- Duration.
- Tags/attributes.
- Trace ID.

Nếu trace ID đã biết, tìm trực tiếp trace để kiểm tra spans, parent-child structure, timestamps, events và errors. Với Jaeger v2, query UI được cung cấp qua jaeger_query extension; cổng HTTP mặc định thường là 16686.

### 11.2. Grafana Explore với Tempo

Trong Grafana:

1. Thêm Tempo datasource trỏ đến query endpoint, thường là http://tempo:3200.
2. Mở Explore và chọn Tempo datasource.
3. Tìm theo service/resource attributes hoặc TraceQL.
4. Mở trace và kiểm tra span timeline, attributes, status và service graph nếu metrics generator được bật.

Tempo không cung cấp một Jaeger UI riêng; Grafana là giao diện truy vấn phổ biến. Có thể dùng Tempo HTTP API để truy vấn từ automation hoặc kiểm thử.

### 11.3. Phân biệt trace không được ingest và trace không tìm thấy

Khi UI không trả kết quả, kiểm tra theo thứ tự:

1. Ứng dụng có tạo span và sampler có giữ trace không?
2. Exporter có gửi OTLP thành công không?
3. Collector có nhận và chuyển tiếp không?
4. Backend có chấp nhận request không?
5. Storage có ghi trace và query path hoạt động không?
6. Query có đúng service name, tenant và time range không?

Một trace có thể được ingest nhưng không xuất hiện trong kết quả tìm kiếm vì time range sai, tenant header sai, Resource attribute khác dự kiến hoặc index/search lag.

## 12. Kiểm thử end-to-end bằng telemetrygen

Trước khi điều tra Java application, có thể kiểm tra receiver/backend độc lập bằng telemetrygen.

Ví dụ gửi traces qua OTLP/gRPC đến Jaeger hoặc Tempo:

```bash
telemetrygen traces \
  --otlp-endpoint localhost:4317 \
  --otlp-insecure \
  --rate 5 \
  --duration 10s
```

Lệnh gửi một luồng trace test đến OTLP/gRPC receiver. Với Tempo, có thể kiểm tra query API theo service name mặc định telemetrygen:

```bash
curl -G -s http://localhost:3200/api/search \
  --data-urlencode 'q={ resource.service.name = "telemetrygen" }'
```

Với Jaeger, mở UI tại http://localhost:16686, chọn service telemetrygen và time range vừa gửi. Nếu telemetrygen thành công nhưng Java application không xuất hiện, tập trung kiểm tra Java Agent/SDK config, sampler, Resource và exporter endpoint.

## 13. Migration khỏi Jaeger client/exporter cũ

Jaeger client libraries đã được retire và cộng đồng Jaeger khuyến nghị dùng OpenTelemetry APIs, SDKs và instrumentation. Jaeger backend nhận OTLP từ v1.35 trở lên.

Quy trình migration:

1. Kiểm kê Jaeger client/SDK và legacy exporter đang dùng.
2. Thay instrumentation mới bằng OpenTelemetry Java Agent hoặc OpenTelemetry SDK.
3. Chuẩn hóa service Resource attributes và span names.
4. Cấu hình OTLP exporter thay cho Jaeger-specific exporter/client.
5. Gửi đến Jaeger OTLP receiver trước để xác nhận trace parity.
6. Kiểm tra Trace ID, parentage, status, events và attributes.
7. Nếu đổi backend, route thêm sang Tempo qua Collector trong giai đoạn đối chiếu.
8. So sánh dữ liệu, sampling, query behavior và retention.
9. Chuyển dashboard/alert/integration sang backend mới khi đã xác nhận.
10. Gỡ client/exporter cũ sau khi không còn producer phụ thuộc.

Không đổi đồng thời instrumentation, semantic conventions, sampling và backend nếu chưa có test parity; nếu trace khác nhau sẽ khó xác định nguyên nhân.

## 14. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Connection refused trên 4317 | Receiver gRPC chưa bật, sai host/port hoặc bind localhost | Kiểm tra receiver config và network path |
| Connection refused trên 4318 | OTLP/HTTP receiver chưa bật hoặc sai endpoint | Kiểm tra receiver HTTP và port |
| gRPC UNAVAILABLE | TLS/protocol mismatch, DNS hoặc backend chưa sẵn sàng | Kiểm tra TLS, DNS và gRPC listener |
| HTTP 404 | Sai path /v1/traces, proxy rewrite hoặc dùng nhầm query port | Kiểm tra endpoint gốc và signal-specific endpoint |
| HTTP 401/403 | Token, tenant header hoặc quyền ghi không đúng | Kiểm tra authentication và tenant policy |
| Tempo nhận từ localhost nhưng không nhận từ container khác | Receiver chỉ bind localhost | Cấu hình endpoint bind phù hợp và giới hạn network |
| Jaeger có trace nhưng không có metrics/logs | Jaeger pipeline chỉ nhận traces | Định tuyến metrics/logs đến backend riêng |
| UI không tìm thấy trace | Sai time range, service name, tenant hoặc sampler loại trace | Kiểm tra Resource, sampled flag và query |
| Collector nhận nhưng backend không có trace | Processor drop/filter, exporter fail hoặc backend reject | Xem Collector logs, queue và exporter metrics |
| Chỉ một số service nằm trong trace | Context propagation bị mất hoặc headers bị strip | Kiểm tra W3C headers và async/message propagation |
| Trace bị duplicate | Agent và SDK cùng instrument, hoặc fan-out được hiểu nhầm là một backend | Kiểm tra SDK ownership và số backend nhận |
| Tempo query chậm | Storage, query limits, block availability hoặc topology | Kiểm tra Tempo storage/query metrics |
| Jaeger all-in-one mất trace sau restart | Dùng in-memory storage | Chuyển sang storage bền vững cho môi trường cần giữ dữ liệu |
| Hai backend có số trace khác nhau | Sampling, routing, exporter failure hoặc retention khác nhau | Đối chiếu cùng Trace IDs và Collector exporter status |

## 15. Checklist triển khai

- [ ] Chọn Jaeger hoặc Tempo dựa trên query, storage và năng lực vận hành.
- [ ] Dùng OpenTelemetry Java Agent hoặc SDK để tạo traces.
- [ ] Dùng OTLP thay cho Jaeger client/exporter cũ.
- [ ] Chọn OTLP/gRPC hoặc OTLP/HTTP và cấu hình đúng port.
- [ ] Xác minh receiver đang bind vào địa chỉ mà ứng dụng/Collector truy cập được.
- [ ] Dùng Collector nếu cần batching, routing, sampling, security hoặc fan-out.
- [ ] Định tuyến traces đến Jaeger/Tempo và metrics/logs đến backend tương ứng.
- [ ] Chuẩn hóa service.name, service.version và environment attributes.
- [ ] Kiểm tra W3C context propagation xuyên dịch vụ.
- [ ] Cấu hình TLS, authentication, tenant isolation và network policy.
- [ ] Kiểm tra trace bằng Jaeger UI hoặc Grafana Explore/TraceQL.
- [ ] Kiểm thử queue, retry, exporter failures và backend ingestion.
- [ ] Định nghĩa sampling, retention và access control.
- [ ] Ghi lại version của Java Agent, Collector, Jaeger/Tempo và config đang chạy.

## Kết luận

Jaeger và Grafana Tempo có thể nhận traces trực tiếp từ OpenTelemetry Java Agent/SDK qua OTLP hoặc thông qua OpenTelemetry Collector. OTLP/gRPC thường dùng cổng 4317 và OTLP/HTTP dùng 4318; Jaeger UI/query thường ở 16686, còn Tempo query API thường ở 3200 và được khám phá qua Grafana. Collector giúp tập trung batching, security, sampling, routing và fan-out; Jaeger/Tempo chỉ đảm nhận trace storage/query nên metrics và logs cần backend riêng. Khi triển khai, hãy chuẩn hóa Resource và propagation, cấu hình receiver đúng địa chỉ bind, bảo vệ TLS/tenant boundaries, kiểm tra ingest và query theo từng chặng, đồng thời chuyển các ứng dụng cũ từ Jaeger clients sang OpenTelemetry APIs/SDKs và OTLP.

## Tài liệu tham khảo

- [OpenTelemetry — Migration from Jaeger clients](https://opentelemetry.io/docs/compatibility/migration/)
- [Jaeger — Migration to OpenTelemetry SDK](https://www.jaegertracing.io/sdk-migration/)
- [Jaeger 2.23 — APIs and OTLP receivers](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
- [Jaeger 2.23 — Getting started](https://www.jaegertracing.io/docs/2.23/getting-started/)
- [Jaeger 2.23 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Grafana Tempo — Distributor and receivers](https://grafana.com/docs/tempo/latest/reference-tempo-architecture/components/distributor/)
- [Grafana Tempo — OpenTelemetry Collector integration](https://grafana.com/docs/tempo/latest/set-up-for-tracing/instrument-send/set-up-collector/otel-collector/)
- [Grafana Tempo — Configuration](https://grafana.com/docs/tempo/latest/configuration/)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)
