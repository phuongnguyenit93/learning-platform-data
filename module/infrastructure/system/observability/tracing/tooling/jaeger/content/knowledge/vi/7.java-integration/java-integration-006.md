# Micrometer Tracing bridge OpenTelemetry và vai trò của OTLP exporter

## Mục tiêu

Trong ứng dụng Java, Micrometer Observation cung cấp API chung để ghi nhận operation của ứng dụng và Micrometer Tracing cung cấp facade truy vết. Khi dùng OpenTelemetry làm tracer implementation, bridge `micrometer-tracing-bridge-otel` chuyển các thao tác Micrometer sang OpenTelemetry. OTLP exporter sau đó đóng gói span và gửi chúng qua mạng tới Jaeger v2 hoặc một OpenTelemetry Collector có thể tiếp nhận OTLP.

Ba thành phần này có trách nhiệm khác nhau:

- **Micrometer Observation/Tracing:** nơi ứng dụng tạo observation và span, quản lý context, quan hệ cha con và metadata.
- **OpenTelemetry bridge:** triển khai facade Micrometer bằng OpenTelemetry API/SDK để ứng dụng vẫn dùng API Micrometer.
- **OTLP exporter:** vận chuyển span đã được SDK xử lý tới receiver bằng OTLP/HTTP hoặc OTLP/gRPC.

Bridge không gửi dữ liệu qua mạng. Exporter không tự tạo observation cho nghiệp vụ. Jaeger v2 không thay thế instrumentation trong ứng dụng; nó nhận, xử lý, lưu và phục vụ truy vấn trace đã được ứng dụng gửi.

Sau bài học, bạn có thể:

- Giải thích đường đi từ Micrometer Observation tới OpenTelemetry SDK và OTLP exporter.
- Chọn dependency phù hợp cho Spring Boot 3.5 hoặc Spring Boot 4.x.
- Cấu hình OTLP/HTTP hoặc OTLP/gRPC endpoint để gửi trace tới Jaeger v2.
- Tạo custom observation và truyền context qua lời gọi service.
- Hiểu sampling, batch queue, resource attributes và log correlation.
- Xác minh trace trong Jaeger UI và chẩn đoán lỗi khi ứng dụng không export span.

## Kiến trúc tích hợp

```mermaid
flowchart LR
    A[HTTP request / nghiệp vụ Java] --> B[Micrometer ObservationRegistry]
    B --> C[TracingAwareMeterObservationHandler]
    C --> D[Micrometer Tracing API]
    D --> E[micrometer-tracing-bridge-otel]
    E --> F[OpenTelemetry SDK]
    F --> G[Sampler và BatchSpanProcessor]
    G --> H[OTLP HTTP hoặc gRPC exporter]
    H -->|OTLP| I[Jaeger v2 receiver]
    I --> J[Collector traces pipeline]
    J --> K[(Trace storage)]
    K --> L[Jaeger Query và UI]
```

Spring Boot tự động cấu hình `ObservationRegistry`, handler kết nối Observation với Tracing và OpenTelemetry SDK khi dependency phù hợp có trên classpath. Một observation được tạo từ request HTTP hoặc code nghiệp vụ có thể trở thành span. SDK áp dụng sampling, đưa span vào queue và gom batch. Exporter gửi batch tới OTLP receiver của Jaeger v2. Jaeger tiếp tục xử lý span qua traces pipeline rồi ghi vào storage để Query API và UI có thể tìm kiếm.

Điều quan trọng là phân biệt hai đường:

1. **Đường tạo telemetry:** Observation/Tracing API, bridge và SDK tạo span cùng context.
2. **Đường truyền telemetry:** Span processor và OTLP exporter gửi dữ liệu tới Jaeger.

Nếu ứng dụng tạo span nhưng exporter không hoạt động, trace không tới Jaeger. Nếu exporter gửi thành công nhưng sampler loại trace, không có span được chọn để export. Nếu Jaeger nhận span nhưng pipeline hoặc storage gặp lỗi, dữ liệu vẫn có thể không xuất hiện trong UI.

## Vai trò của từng thành phần

### Micrometer Observation và Micrometer Tracing

Micrometer Observation là API ở mức operation. Một observation có thể cung cấp cả metric và trace tùy handler đã đăng ký. Trong Spring Boot, HTTP server request thường được instrument tự động; các operation nghiệp vụ có thể được instrument bằng `Observation` để thêm span có ý nghĩa.

Micrometer Tracing là facade cho các tracer implementation. Nó cung cấp các khái niệm như `Tracer`, `Span`, `SpanInScope`, baggage và context propagation. Ứng dụng có thể sử dụng API này mà không phải gắn chặt vào một thư viện tracer cụ thể.

### `micrometer-tracing-bridge-otel`

Bridge ánh xạ các API Micrometer sang OpenTelemetry. Khi Spring Boot dùng bridge này, Observation handler tạo span thông qua Micrometer Tracing, còn implementation thực tế là OpenTelemetry. Nhờ đó, các instrumentation tích hợp với Micrometer có thể tạo span theo mô hình OpenTelemetry và dùng các khả năng tương ứng như sampler, context propagator và SDK span processor.

Bridge không phải OTLP exporter và không quyết định endpoint mạng. Nếu chỉ thêm bridge mà thiếu exporter hoặc cấu hình export, ứng dụng có thể tạo span trong process nhưng không gửi chúng tới Jaeger.

### OpenTelemetry SDK và OTLP exporter

OpenTelemetry SDK quản lý vòng đời span, sampler, resource, context propagator và span processor. OTLP exporter nhận batch span đã được processor chuyển tới, tuần tự hóa theo OpenTelemetry Protocol và gửi tới receiver.

Với OTLP/HTTP, exporter gửi trace tới HTTP endpoint của receiver, thông thường là `http://jaeger:4318/v1/traces`. Với OTLP/gRPC, exporter kết nối tới gRPC receiver, thông thường là `jaeger:4317`; không thêm HTTP path vào địa chỉ gRPC.

Exporter có thể dùng HTTP hoặc gRPC, có timeout, compression, headers và TLS. Nó chịu trách nhiệm vận chuyển dữ liệu, không chịu trách nhiệm lưu trữ hoặc hiển thị trace. Khi receiver trả lỗi, exporter/SDK có thể retry theo chính sách được cấu hình; nếu queue đầy hoặc hết deadline, span có thể bị loại bỏ.

## Chọn dependency theo phiên bản Spring Boot

Không trộn dependency và property namespace của các major version. Spring Boot 3.5 và Spring Boot 4.x có cách đóng gói OpenTelemetry khác nhau.

### Spring Boot 3.5

Với Spring Boot 3.5, cấu hình Micrometer Tracing dùng OpenTelemetry và OTLP cần các dependency sau:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>

    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
    </dependency>
</dependencies>
```

Để Maven hoặc Gradle dùng Spring Boot dependency management/BOM tương ứng, không tự chọn các phiên bản Micrometer và OpenTelemetry rời rạc nếu chưa kiểm tra compatibility matrix. Bridge và exporter phải tương thích với Spring Boot, Micrometer Tracing và OpenTelemetry SDK có trên classpath.

### Spring Boot 4.x

Spring Boot 4.x cung cấp starter `org.springframework.boot:spring-boot-starter-opentelemetry` để tích hợp OpenTelemetry và OTLP. Starter quản lý phần lớn dependency và auto-configuration cần thiết. Hãy dùng dependency management của đúng phiên bản Boot 4.x và tránh thêm một bộ bridge/exporter độc lập trùng lặp nếu starter đã cung cấp chúng.

Ví dụ dependency:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-opentelemetry</artifactId>
</dependency>
```

Ứng dụng web thường vẫn cần Spring Boot web starter và Actuator theo nhu cầu endpoint vận hành. Hãy kiểm tra dependency tree nếu xuất hiện nhiều phiên bản `opentelemetry-api`, `opentelemetry-sdk`, `opentelemetry-exporter-otlp` hoặc nhiều tracer implementation cùng lúc.

## Cấu hình OTLP với Spring Boot 3.5

Spring Boot 3.5 sử dụng namespace `management.otlp.tracing.*` cho OTLP tracing exporter. Ví dụ sau gửi trace qua OTLP/HTTP tới Jaeger chạy trên cùng máy:

```yaml
spring:
  application:
    name: order-service

management:
  tracing:
    sampling:
      probability: 1.0
    propagation:
      type: w3c
  otlp:
    tracing:
      export:
        enabled: true
      endpoint: http://localhost:4318/v1/traces
      transport: http
      compression: gzip
      connect-timeout: 2s
      timeout: 10s
```

Trong cấu hình này:

- `management.tracing.sampling.probability` đặt tỷ lệ sampling. `1.0` phù hợp để học và xác minh vì giữ mọi trace trong môi trường thử nghiệm.
- `management.tracing.propagation.type` chọn W3C Trace Context để truyền trace context qua HTTP.
- `management.otlp.tracing.export.enabled` bật OTLP tracing export.
- `endpoint` là URL HTTP API nhận trace; với Jaeger OTLP/HTTP cần đường dẫn `/v1/traces`.
- `transport` chọn HTTP transport.
- `compression` bật gzip để giảm byte truyền qua mạng.
- `connect-timeout` giới hạn thời gian thiết lập kết nối; `timeout` giới hạn thời gian gọi export.

Khi ứng dụng chạy trong Docker Compose cùng network với Jaeger, thay `localhost` bằng DNS service name, ví dụ `http://jaeger:4318/v1/traces`. Khi ứng dụng chạy trong Kubernetes, dùng DNS của Service OTLP receiver trong cluster.

Nếu muốn dùng OTLP/gRPC, chọn `transport: grpc` và endpoint gRPC tương ứng, ví dụ `http://localhost:4317`. Không giữ HTTP path `/v1/traces` trong endpoint gRPC.

## Cấu hình OTLP với Spring Boot 4.x

Spring Boot 4.x dùng namespace `management.opentelemetry.tracing.export.otlp.*`. Ví dụ cấu hình HTTP:

```yaml
spring:
  application:
    name: order-service

management:
  tracing:
    sampling:
      probability: 1.0
    propagation:
      type: w3c
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: http://localhost:4318/v1/traces
          transport: http
          compression: gzip
          connect-timeout: 2s
          timeout: 10s
          headers:
            X-Environment: local
```

Spring Boot 4.x cũng hỗ trợ cấu hình chung cho các signal qua `management.opentelemetry.otlp.*`. Thuộc tính dành riêng cho traces có độ ưu tiên cao hơn khi được đặt. Với HTTP, endpoint chung có thể được nối thêm path signal `/v1/traces`; endpoint riêng cho traces được dùng theo giá trị đã cấu hình. Hãy xác minh endpoint cuối cùng khi chuyển từ biến môi trường sang property hoặc ngược lại để tránh lặp path.

Các biến môi trường OpenTelemetry được Spring Boot hỗ trợ có thể ánh xạ sang property. Ví dụ `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` được ưu tiên hơn `OTEL_EXPORTER_OTLP_ENDPOINT`. Endpoint riêng cho traces được dùng nguyên trạng; endpoint chung có thể được nối thêm `/v1/traces` khi dùng HTTP.

**Lưu ý phiên bản:** `management.otlp.tracing.*` là namespace của Spring Boot 3.5. `management.opentelemetry.tracing.export.otlp.*` là namespace của Spring Boot 4.x. Không copy nguyên file YAML giữa hai major version mà không đổi property theo tài liệu tương ứng.

## Tạo observation trong code Java

Spring Boot tự động instrument nhiều điểm vào như HTTP server request. Để quan sát operation nghiệp vụ, dùng `ObservationRegistry` thay vì tự khởi tạo OpenTelemetry SDK trong từng class.

```java
package com.example.orders;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ObservationRegistry observationRegistry;

    public OrderService(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    public OrderResult placeOrder(String channel) {
        return Observation.createNotStarted(
                        "orders.place",
                        observationRegistry)
                .lowCardinalityKeyValue("order.channel", channel)
                .observe(() -> performOrder());
    }

    private OrderResult performOrder() {
        // Validate order, reserve inventory and request payment.
        return new OrderResult("accepted");
    }
}
```

Khi observation được mở và đóng, handler tracing tạo span tương ứng. Span thường là child của context đang hoạt động, vì vậy request HTTP tới `placeOrder` có thể trở thành parent của span `orders.place`.

Chỉ đưa các giá trị có số lượng hữu hạn vào low-cardinality key-values, ví dụ `order.channel=web` hoặc `payment.method=card`. Không dùng order ID, customer ID, email hoặc URL có query string làm low-cardinality tag vì chúng có thể tạo lượng series/metadata rất lớn. Dữ liệu định danh cần thiết cho điều tra nên được cân nhắc riêng, giới hạn và xử lý theo chính sách bảo mật.

Nếu cần tạo span trực tiếp mà không cần metric observation, Micrometer Tracing cung cấp API `Tracer`. Tuy nhiên, ưu tiên Observation khi operation có thể hữu ích cho cả metrics và tracing; chỉ dùng API span cấp thấp khi cần điều khiển span cụ thể.

## Truyền context qua HTTP và service khác

Một trace chỉ liên kết được các service nếu trace context được truyền qua ranh giới mạng. W3C Trace Context dùng header `traceparent` và có thể dùng `tracestate`. Micrometer/OpenTelemetry trích xuất context ở request đến và inject context vào request đi.

Với Spring Boot, hãy dùng các builder đã auto-configure như `RestClient.Builder`, `WebClient.Builder` hoặc `RestTemplateBuilder` để tạo HTTP client. Những builder này được tích hợp với Observation và tracing instrumentation.

Ví dụ `RestClient`:

```java
@Service
public class InventoryClient {

    private final RestClient restClient;

    public InventoryClient(RestClient.Builder builder) {
        this.restClient = builder
                .baseUrl("http://inventory-service")
                .build();
    }

    public InventoryItem findItem(String sku) {
        return restClient.get()
                .uri("/items/{sku}", sku)
                .retrieve()
                .body(InventoryItem.class);
    }
}
```

Builder được Spring Boot cấu hình có thể thêm observation và inject trace context vào outbound request. Nếu tự tạo HTTP client bằng constructor hoặc builder không được auto-configure, việc truyền trace context có thể không hoạt động. Khi đó, hãy bổ sung instrumentation tương ứng hoặc dùng builder được quản lý.

Trong một hệ thống nhiều service, xác minh cả hai đầu: service gọi tạo client span và gửi `traceparent`; service nhận extract context rồi tạo server span trong cùng Trace ID. Nếu mỗi service tạo một root trace độc lập, kiểm tra propagation header, client instrumentation và server instrumentation.

## Sampling và queue export

Spring Boot mặc định chỉ sample một phần request để tránh làm backend quá tải; tài liệu hiện hành mô tả mặc định 10%. Trong môi trường local, có thể đặt xác suất `1.0` để nhìn thấy mọi trace. Trong production, chọn tỷ lệ dựa trên throughput, chi phí lưu trữ, yêu cầu SLO và khả năng điều tra.

Với OpenTelemetry, sampler có thể là always-on, always-off, trace-id-ratio hoặc parent-based. Parent-based sampler giữ quyết định nhất quán giữa các service khi nhận được parent context đã sampled. Nếu parent context bị thiếu, mỗi service có thể tự quyết định theo sampler root.

OpenTelemetry SDK dùng BatchSpanProcessor để gom span trước khi gọi exporter. Queue và batch có giới hạn; nếu exporter chậm hơn tốc độ tạo span, queue có thể đầy và span mới có thể bị loại bỏ. Spring Boot 4.x cho phép cấu hình các thuộc tính như `management.opentelemetry.tracing.export.max-queue-size`, `max-batch-size`, `schedule-delay` và `timeout`. Batch size phải nhỏ hơn hoặc bằng queue size.

Các tham số cần quan sát:

| Tham số | Tác dụng | Khi điều chỉnh |
|---|---|---|
| Sampling probability | Tỷ lệ trace được giữ từ đầu | Cân bằng khả năng điều tra với lưu lượng và chi phí |
| Export timeout | Thời gian tối đa cho một lần export | Khi network hoặc receiver có độ trễ cao |
| Connect timeout | Thời gian thiết lập kết nối | Khi DNS/TLS/network handshake có thể chậm |
| Max queue size | Số span tối đa chờ export | Khi có burst ngắn và queue thường xuyên đầy |
| Max batch size | Số span tối đa trong một export batch | Khi cần cân bằng overhead request và payload |
| Schedule delay | Khoảng thời gian giữa các lần export batch | Khi cần cân bằng độ trễ telemetry và overhead |

Tăng queue chỉ hấp thụ được burst tạm thời. Nếu exporter hoặc Jaeger không theo kịp trong thời gian dài, queue vẫn đầy. Hãy đo dropped spans, export latency, receiver errors và storage write latency trước khi tăng giới hạn.

## Vai trò OTLP exporter trong kiến trúc Jaeger v2

Jaeger v2 tiếp nhận dữ liệu OpenTelemetry qua OTLP receiver. Ứng dụng Java không cần một exporter đặc thù của Jaeger; nó chỉ cần gửi OTLP hợp lệ. Điều này giúp đổi backend hoặc chèn Collector gateway mà không cần thay API instrumentation trong ứng dụng.

Một đường đi có thể là:

```text
Java application
  Micrometer Observation
    -> Micrometer Tracing
      -> OpenTelemetry bridge và SDK
        -> OTLP exporter
          -> Jaeger v2 OTLP receiver
            -> processors
              -> storage exporter
                -> trace storage
                  -> Jaeger Query/UI
```

OTLP exporter của ứng dụng và `jaeger_storage_exporter` của Jaeger là hai exporter khác nhau ở hai tiến trình khác nhau:

| Exporter | Chạy ở đâu | Dữ liệu nhận | Đích |
|---|---|---|---|
| OpenTelemetry OTLP exporter | Trong ứng dụng Java | Span từ SDK span processor | OTLP receiver của Jaeger hoặc Collector |
| `jaeger_storage_exporter` | Trong Jaeger v2 pipeline | Span đã nhận và xử lý trong Collector | Jaeger storage backend |

Đừng cấu hình ứng dụng Java gửi thẳng tới storage backend. Ứng dụng gửi OTLP tới receiver; pipeline Jaeger mới chịu trách nhiệm ghi storage. Cũng không dùng `jaeger_storage_exporter` như dependency trong ứng dụng Java.

Jaeger lưu trace, không tự động lưu mọi loại telemetry. Việc có Micrometer metrics trong ứng dụng không có nghĩa metrics sẽ xuất hiện trong Jaeger. Hãy cấu hình metrics registry và backend metrics riêng nếu cần quan sát metric.

## Xác minh trace trong Jaeger

Sau khi Jaeger v2 chạy với OTLP receiver và ứng dụng Java khởi động:

1. Xác nhận ứng dụng có `service.name` rõ ràng, ví dụ `order-service`.
2. Gửi một request HTTP tạo observation tự động.
3. Gọi một operation nghiệp vụ có custom observation.
4. Nếu có service downstream, xác nhận HTTP client được tạo từ builder auto-configure.
5. Mở Jaeger UI và chọn service `order-service`.
6. Tìm trace trong khoảng thời gian vừa gửi request.
7. Mở trace, kiểm tra Trace ID, span cha con, operation name và attributes.
8. Đối chiếu Trace ID/Span ID trong log correlation nếu logging pattern đã bật.

Kết quả mong đợi là một trace có span HTTP server ở điểm vào, span nghiệp vụ `orders.place` và các span client/server của dependency nếu được instrument. Các span cùng một request phải có chung Trace ID và quan hệ parent phù hợp.

Nếu không thấy trace, thử kiểm tra `service.name`, sampling probability, endpoint OTLP, protocol, Jaeger receiver logs và thời gian truy vấn trong UI. Trong lúc học, có thể bật sampling 100% để loại trừ khả năng request bị sampler bỏ qua.

## Chẩn đoán lỗi tích hợp Java

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Ứng dụng chạy nhưng Jaeger không có service | Thiếu bridge/exporter hoặc OTLP export chưa bật | Kiểm tra dependency tree, auto-configuration và exporter logs |
| Có log nhưng không có span | Code chưa tạo Observation hoặc instrumentation chưa hoạt động | Kiểm tra `ObservationRegistry`, handler và dependency Actuator |
| Chỉ thấy một phần request | Sampling thấp hoặc một số operation chưa được instrument | Kiểm tra sampling probability và span được tạo ở đâu |
| Mỗi service có Trace ID khác nhau | Context propagation không hoạt động | Kiểm tra `traceparent`, HTTP client builder và server instrumentation |
| Export connection refused | Sai endpoint, port hoặc Jaeger receiver chưa lắng nghe | Kiểm tra OTLP HTTP 4318/gRPC 4317 và bind address |
| HTTP 404 từ receiver | Sai endpoint path | Với OTLP/HTTP traces, xác nhận `/v1/traces` |
| gRPC protocol error | SDK chọn HTTP nhưng gửi tới cổng gRPC hoặc ngược lại | Đồng bộ transport và port |
| Export timeout hoặc queue đầy | Jaeger/network/storage chậm hơn tốc độ tạo span | Kiểm tra exporter timeout, queue usage, receiver errors và storage latency |
| Span không xuất hiện trong test | Reporting component không được auto-configure trong `@SpringBootTest` | Dùng test configuration phù hợp hoặc kiểm thử qua ứng dụng đang chạy |
| Trace có nhưng thiếu attributes | Attribute limits, filter hoặc code không gắn tag | Kiểm tra span limits và Observation key-values |

### Quy trình khoanh vùng

1. Kiểm tra dependency tree để chắc chắn chỉ có một tracer implementation phù hợp và OTLP exporter tương thích.
2. Xem log khởi động để xác nhận auto-configuration đã tạo OpenTelemetry SDK và exporter.
3. Kiểm tra sampler có chọn request hay không.
4. Kiểm tra SDK exporter endpoint, transport, timeout và TLS.
5. Xác nhận Jaeger receiver nhận request OTLP.
6. Kiểm tra Jaeger pipeline processors và storage exporter.
7. Tìm trace theo đúng service và time range trong Query UI.
8. Nếu trace không liên tục giữa service, kiểm tra propagation header và HTTP client builder.

Không thêm Java agent, OpenTelemetry SDK thủ công và Micrometer bridge cùng lúc mà chưa thiết kế rõ quyền sở hữu instrumentation. Hai cơ chế tự động instrument có thể tạo span trùng hoặc nhiều tracer provider. Chọn một đường instrumentation chính, rồi bổ sung instrumentation thủ công cho những operation chưa được bao phủ.

## Bài thực hành

### Bài 1: tích hợp Spring Boot với Jaeger v2

1. Tạo ứng dụng Spring Boot 3.5 hoặc 4.x có endpoint HTTP đơn giản.
2. Thêm dependency Micrometer/OpenTelemetry tương ứng với major version.
3. Cấu hình Jaeger v2 nhận OTLP/HTTP trên `4318`.
4. Cấu hình sampling 100% trong local và endpoint `/v1/traces`.
5. Khởi động ứng dụng, gửi một request và tìm service trong Jaeger UI.
6. Ghi Trace ID và kiểm tra span server được tạo tự động.

### Bài 2: tạo observation nghiệp vụ

1. Thêm custom observation `orders.place` vào service.
2. Gắn low-cardinality key-value như `order.channel=web`.
3. Gửi request và xác nhận span nghiệp vụ nằm dưới span HTTP server.
4. So sánh trace trước và sau khi thêm observation.

### Bài 3: truyền trace qua HTTP

1. Tạo một service phụ thuộc như `inventory-service`.
2. Dùng `RestClient.Builder` hoặc `WebClient.Builder` được Spring Boot auto-configure.
3. Gửi request qua service phụ thuộc.
4. Kiểm tra header `traceparent` và các span client/server.
5. Tạo một client không được instrument trong môi trường thử nghiệm để quan sát trace bị đứt, sau đó thay bằng builder được quản lý.

### Bài 4: thử sampling và exporter queue

1. Gửi nhiều request với sampling 100%.
2. Giảm sampling xuống một tỷ lệ nhỏ và so sánh số trace trong Jaeger.
3. Thử tăng batch size và queue trong giới hạn hợp lý.
4. Làm chậm hoặc tạm ngắt receiver trong môi trường local.
5. Quan sát export timeout, queue và log lỗi.
6. Khôi phục receiver, xác nhận các request mới tiếp tục được export.

## Checklist trước khi đưa lên môi trường dùng chung

- [ ] Chọn đúng dependency theo Spring Boot major version.
- [ ] Chỉ có một tracer implementation chính cho ứng dụng.
- [ ] Micrometer Observation/Tracing bridge tạo span như mong đợi.
- [ ] OTLP exporter được cấu hình endpoint, transport, timeout và compression đúng.
- [ ] `service.name` và resource attributes ổn định giữa các replica.
- [ ] Sampling phù hợp với lưu lượng và yêu cầu điều tra.
- [ ] Queue và batch đủ cho burst nhưng nằm trong memory budget.
- [ ] HTTP client dùng builder có context propagation.
- [ ] Jaeger v2 receiver, pipeline và storage backend nhận được trace.
- [ ] Query UI tìm thấy trace và log có thể đối chiếu Trace ID/Span ID.
- [ ] Không đưa token, thông tin cá nhân hoặc payload nhạy cảm vào span attributes/baggage.
- [ ] Đã kiểm thử graceful shutdown để batch đang chờ có cơ hội flush.

## Nguyên tắc ghi nhớ

Micrometer Observation/Tracing là API mà ứng dụng sử dụng; `micrometer-tracing-bridge-otel` chuyển API đó sang OpenTelemetry; OpenTelemetry SDK quản lý sampler, context và batch; OTLP exporter vận chuyển span tới Jaeger v2. Jaeger nhận OTLP rồi dùng pipeline và storage exporter riêng để lưu trace. Khi không thấy dữ liệu, hãy lần theo từng chặng từ Observation, bridge, SDK, exporter, receiver tới storage và Query UI.

## Tài liệu tham khảo

- [Spring Boot 3.5 Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html) — dependency Micrometer bridge, OTLP exporter, sampling và propagation.
- [Spring Boot 3.5 Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/) — cấu hình `management.otlp.tracing.*`.
- [Spring Boot 4.2 Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html) — starter OpenTelemetry và cấu hình export OTLP trong Boot 4.x.
- [Spring Boot 4.2 Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html) — OTLP endpoint, headers, compression và environment variable mapping.
- [Micrometer Tracing Reference](https://docs.micrometer.io/tracing/reference/) — Tracer API, Observation integration và bridge implementation.
- [OpenTelemetry OTLP Exporter Specification](https://opentelemetry.io/docs/specs/otel/protocol/exporter/) — endpoint, protocol, timeout, retry và compression.
- [Jaeger v2 Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/) — cấu hình receiver và gửi trace qua OTLP tới Jaeger.
