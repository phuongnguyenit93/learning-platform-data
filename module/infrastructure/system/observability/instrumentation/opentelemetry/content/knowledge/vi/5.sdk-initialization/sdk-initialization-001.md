# Chuẩn bị ứng dụng Java và điểm nhận dữ liệu thử nghiệm

Trước khi instrument một ứng dụng Java/Spring Boot, cần chuẩn bị hai đầu của luồng telemetry: ứng dụng tạo và gửi dữ liệu, còn một điểm nhận thử nghiệm tiếp nhận để xác minh dữ liệu đã rời khỏi tiến trình. Với OpenTelemetry (OTel), ứng dụng có thể dùng Java agent để tự động instrument các thư viện được hỗ trợ hoặc khởi tạo OTel SDK trong ứng dụng để kiểm soát cách tạo telemetry. Cả hai cách đều có thể gửi dữ liệu qua OTLP tới OpenTelemetry Collector.

Bài này chuẩn bị một môi trường thử nghiệm tối thiểu cho dịch vụ Java: xác định yêu cầu runtime, chọn cách tích hợp, cấu hình Collector nhận OTLP, kết nối ứng dụng và kiểm tra span xuất hiện ở đầu nhận. Mục tiêu là xác minh đường đi của telemetry trước khi mở rộng sang metrics, logs, sampling và cấu hình production.

## Mô hình thử nghiệm

Luồng thử nghiệm gồm ba phần:

1. **Ứng dụng Java/Spring Boot:** tạo telemetry thông qua Java agent hoặc OTel SDK.
2. **OpenTelemetry Collector:** nhận dữ liệu OTLP qua gRPC hoặc HTTP, sau đó chuyển tiếp tới exporter dùng để kiểm tra.
3. **Đầu ra debug:** in telemetry Collector nhận được ra log để có thể xác minh Resource, trace ID, span ID và tên span.

```mermaid
flowchart LR
    A[Java / Spring Boot] -->|OTLP gRPC :4317| B[OpenTelemetry Collector]
    A -->|OTLP HTTP :4318| B
    B --> C[Batch Processor]
    C --> D[Debug Exporter]
    D --> E[Collector logs]
```

Trong bài thử nghiệm, Collector là điểm nhận dữ liệu và debug exporter là nơi quan sát kết quả. Khi triển khai thật, có thể thay hoặc bổ sung exporter để gửi telemetry tới backend lưu trữ. Không nên dùng debug exporter để xử lý dữ liệu production vì nó ghi chi tiết telemetry ra log và có thể làm lộ thông tin trong attributes hoặc events.

## Chuẩn bị môi trường Java

Trước khi thêm OTel, hãy kiểm tra các thành phần sau:

| Thành phần | Cần chuẩn bị |
| --- | --- |
| Java runtime | Chọn phiên bản JDK phù hợp với phiên bản Spring Boot và các thư viện của ứng dụng; dùng cùng phiên bản khi build và chạy thử. |
| Build tool | Maven hoặc Gradle có wrapper trong repository để mọi thành viên dùng cùng cách build. |
| Ứng dụng mẫu | Một endpoint hoặc tác vụ có thể gọi lặp lại để tạo telemetry, ví dụ `GET /test/otel`. |
| OpenTelemetry | Chọn Java agent hoặc OTel SDK; nếu dùng API thủ công, thêm dependency API và SDK tương thích. |
| Collector | Có Docker/Podman hoặc một Collector có thể truy cập qua mạng thử nghiệm. |
| Cổng kết nối | Cho phép ứng dụng truy cập cổng OTLP gRPC `4317` hoặc OTLP HTTP `4318` của Collector. |

Với dự án Spring Boot hiện có, không cần tạo ứng dụng mới chỉ để thử OTel. Chọn một endpoint không làm thay đổi dữ liệu nghiệp vụ, chạy nó trong môi trường local hoặc test, rồi quan sát span được tạo. Nếu ứng dụng chạy trong container cùng Collector, địa chỉ đích thường là tên service trong mạng container, chẳng hạn `otel-collector:4317`; `localhost` bên trong container ứng dụng trỏ về chính container đó.

## Chọn cách tích hợp cho lần thử đầu tiên

### Dùng Java agent khi muốn kiểm tra nhanh instrumentation tự động

Java agent được nạp vào JVM bằng tùy chọn `-javaagent`. Agent tự cấu hình SDK và instrument nhiều framework, HTTP client, JDBC driver và thư viện được hỗ trợ. Cách này thích hợp để xác minh request và lời gọi phụ thuộc có tạo span mà không cần sửa mã nguồn nghiệp vụ.

Ví dụ chạy ứng dụng Spring Boot từ terminal:

```bash
export OTEL_SERVICE_NAME=order-service
export OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=development
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
export OTEL_TRACES_EXPORTER=otlp
export OTEL_METRICS_EXPORTER=otlp

java \
  -javaagent:/opt/opentelemetry-javaagent.jar \
  -jar target/order-service.jar
```

Đường dẫn agent và JAR phải khớp với vị trí file thực tế. Cần chọn bản Java agent tương thích với JDK và thư viện của ứng dụng. Ví dụ này gửi traces và metrics qua OTLP/gRPC; logs cần được cấu hình theo logging framework và khả năng tích hợp của agent đang dùng. Có thể thêm `OTEL_LOGS_EXPORTER=otlp` khi đã thiết lập đường thu thập logs tương ứng.

### Khởi tạo OTel SDK khi cần instrumentation trong mã ứng dụng

Nếu nhóm muốn tự tạo span hoặc metric cho nghiệp vụ, ứng dụng cần có OTel API và một SDK hoạt động. SDK quản lý Resource, xử lý span, sampling và exporter. Mã nghiệp vụ gọi API để tạo telemetry; exporter gửi dữ liệu tới Collector.

Hai cách tích hợp này có thể bổ sung cho nhau, nhưng cần xác định rõ thành phần nào sở hữu SDK. Khi dùng Java agent, agent đã cấu hình SDK cho tiến trình. Không nên đồng thời tạo một SDK độc lập trong Spring context nếu chưa có thiết kế rõ ràng, vì có thể dẫn tới nhiều provider, nhiều exporter hoặc telemetry bị gửi trùng. Ví dụ SDK thủ công bên dưới giả định ứng dụng tự quản lý SDK và không gắn Java agent.

## Thêm dependency cho ứng dụng Maven

Với ứng dụng tự quản lý SDK, dùng OpenTelemetry BOM để các artifact OTel có cùng phiên bản. Ví dụ phần liên quan trong `pom.xml`:

```xml
<properties>
    <otel.version>REPLACE_WITH_COMPATIBLE_VERSION</otel.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>io.opentelemetry</groupId>
            <artifactId>opentelemetry-bom</artifactId>
            <version>${otel.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-api</artifactId>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-sdk</artifactId>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
    </dependency>
</dependencies>
```

Thay `REPLACE_WITH_COMPATIBLE_VERSION` bằng một phiên bản phát hành đã được kiểm tra tương thích với JDK và hệ sinh thái ứng dụng. Giữ các artifact OTel cùng một BOM để tránh lệch phiên bản giữa API, SDK và exporter. Nếu dùng Gradle, khai báo cùng các artifact và phiên bản thông qua platform BOM tương ứng.

Nếu chỉ dùng Java agent cho instrumentation tự động, thường không cần thêm SDK và exporter vào ứng dụng chỉ để agent xuất telemetry. Nếu ứng dụng cần gọi OTel API thủ công cùng agent, thêm API dependency tương thích, nhưng để agent quản lý SDK trừ khi có lý do kiến trúc khác.

## Chuẩn bị OpenTelemetry Collector làm điểm nhận thử nghiệm

Có thể chạy Collector cục bộ bằng Docker Compose. Tạo file `compose.yaml` trong thư mục thử nghiệm:

```yaml
services:
  otel-collector:
    image: otel/opentelemetry-collector-contrib:${OTEL_COLLECTOR_VERSION:?set OTEL_COLLECTOR_VERSION}
    command: ["--config=/etc/otelcol-contrib/config.yaml"]
    volumes:
      - ./otel-collector-config.yaml:/etc/otelcol-contrib/config.yaml:ro
    ports:
      - "127.0.0.1:4317:4317"
      - "127.0.0.1:4318:4318"
```

Đặt `OTEL_COLLECTOR_VERSION` trong file `.env` cùng thư mục bằng một tag Collector đã chọn và pin rõ ràng. Dùng bản phân phối `contrib` trong ví dụ vì nó có các thành phần receiver/exporter minh họa. Khi nâng phiên bản Collector, kiểm tra lại cấu hình và các component có trong bản phân phối.

Tạo file `otel-collector-config.yaml`:

```yaml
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
  debug:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

Receiver `otlp` mở cả gRPC và HTTP trong mạng container. Các cổng host được bind vào `127.0.0.1` để chỉ cho phép máy local truy cập trong bài thử nghiệm. `batch` gom dữ liệu trước khi chuyển tiếp; `debug` in chi tiết dữ liệu nhận được. Ba pipeline được khai báo để Collector sẵn sàng nhận traces, metrics và logs, dù ví dụ SDK tiếp theo chỉ tạo traces.

Khởi động Collector và theo dõi log:

```bash
docker compose up -d
docker compose logs -f otel-collector
```

Nếu ứng dụng chạy trực tiếp trên máy host, endpoint gRPC là `http://localhost:4317`. Nếu ứng dụng chạy trong cùng Docker Compose network, dùng `http://otel-collector:4317` và không cần publish cổng ra host trừ khi có nhu cầu kiểm thử từ bên ngoài mạng đó.

## Khởi tạo SDK trong Spring Boot

Ví dụ sau tạo một SDK chỉ cấu hình Traces để giữ phần thử nghiệm nhỏ và dễ quan sát. Resource nhận diện dịch vụ; OTLP gRPC exporter gửi span tới Collector; `BatchSpanProcessor` gom span trước khi xuất.

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OpenTelemetryConfiguration {

    @Bean(destroyMethod = "close")
    OpenTelemetrySdk openTelemetrySdk() {
        Resource resource = Resource.getDefault().merge(
                Resource.create(Attributes.of(
                        AttributeKey.stringKey("service.name"), "order-service",
                        AttributeKey.stringKey("service.namespace"), "commerce")));

        OtlpGrpcSpanExporter exporter = OtlpGrpcSpanExporter.builder()
                .setEndpoint("http://localhost:4317")
                .build();

        SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
                .setResource(resource)
                .addSpanProcessor(BatchSpanProcessor.builder(exporter).build())
                .build();

        return OpenTelemetrySdk.builder()
                .setTracerProvider(tracerProvider)
                .build();
    }

    @Bean
    Tracer orderTracer(OpenTelemetrySdk openTelemetrySdk) {
        return openTelemetrySdk.getTracer("com.example.orders", "1.0.0");
    }
}
```

Bean `OpenTelemetrySdk` được Spring quản lý vòng đời và gọi `close()` khi context đóng, giúp flush và giải phóng tài nguyên. `Tracer` được tạo một lần và inject vào lớp nghiệp vụ; không tạo SDK hoặc tracer mới trong mỗi request. `service.name` và `service.namespace` mô tả dịch vụ phát telemetry, còn tên/version truyền cho `getTracer` nhận diện instrumentation scope.

Một service có thể dùng tracer này để tạo span thử nghiệm:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import org.springframework.stereotype.Service;

@Service
public class TelemetryProbeService {
    private final Tracer tracer;

    public TelemetryProbeService(Tracer tracer) {
        this.tracer = tracer;
    }

    public void runProbe() {
        Span span = tracer.spanBuilder("telemetry.probe")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();
        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("probe.kind", "startup-check");
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }
}
```

Gọi `runProbe()` từ một endpoint hoặc bài kiểm thử tích hợp để tạo span. Trong ứng dụng thực tế, thay `telemetry.probe` bằng tên thao tác có ý nghĩa và chỉ ghi các thuộc tính cần cho chẩn đoán. Ví dụ trên tạo một span nội bộ; nó không tự instrument HTTP server hoặc HTTP client. Muốn có các span kỹ thuật đó, cần bổ sung instrumentation tương ứng hoặc dùng Java agent.

Khi ứng dụng cần metrics và logs, cấu hình thêm `SdkMeterProvider` cùng metric exporter/reader và `SdkLoggerProvider` cùng log exporter/processor theo phiên bản SDK đang dùng. Cả ba provider cần dùng cùng Resource và có vòng đời đóng phù hợp. Không bật pipeline ở Collector rồi mặc định cho rằng ứng dụng đã tạo ra tín hiệu đó.

## Kiểm tra dữ liệu đã tới Collector

Sau khi Collector chạy và ứng dụng khởi động, gọi endpoint hoặc chạy bài kiểm thử có gọi `runProbe()`:

```bash
curl http://localhost:8080/test/otel
```

Đường dẫn này là ví dụ; dùng endpoint thực tế đã nối với `TelemetryProbeService`. Theo dõi terminal đang chạy `docker compose logs -f otel-collector`. Khi cấu hình đúng, debug exporter sẽ hiển thị batch trace nhận được, trong đó cần kiểm tra:

- Resource có `service.name=order-service` và `service.namespace=commerce`.
- Span có tên `telemetry.probe` và kind `Internal`.
- Span có trace ID và span ID hợp lệ.
- Thuộc tính `probe.kind` có giá trị `startup-check`.
- Không xuất hiện lỗi kết nối hoặc lỗi exporter ở phía ứng dụng và Collector.

Nếu dùng Java agent, có thể quan sát thêm span server cho request HTTP và span client/JDBC nếu các thư viện tương ứng được hỗ trợ. Nếu dùng SDK thủ công trong ví dụ, chỉ span được tạo qua `Tracer` xuất hiện; đó là hành vi dự kiến.

## Các lỗi thường gặp khi chuẩn bị môi trường

| Hiện tượng | Nguyên nhân cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| Ứng dụng chạy nhưng Collector không có span | Chưa tạo span, chưa gắn agent, SDK ở chế độ no-op hoặc exporter chưa được cấu hình. | Xác minh cách khởi tạo SDK/agent và gọi thao tác có instrument. |
| Lỗi kết nối tới `localhost:4317` | Collector chưa chạy, cổng chưa publish hoặc ứng dụng chạy trong container khác. | Kiểm tra trạng thái Compose và dùng hostname service trong cùng network. |
| Collector nhận request nhưng báo lỗi decode/protocol | Ứng dụng dùng OTLP/HTTP nhưng endpoint/protocol đang cấu hình cho gRPC hoặc ngược lại. | Ghép đúng protocol với cổng `4317` (gRPC) hoặc `4318` (HTTP). |
| Collector không khởi động | Sai đường dẫn config, YAML không hợp lệ hoặc component không có trong bản phân phối. | Xem log Collector, kiểm tra đường dẫn mount và dùng image có component tương ứng. |
| Span chỉ xuất hiện khi ứng dụng tắt | Batch processor đang giữ dữ liệu hoặc chưa đủ điều kiện flush. | Đóng SDK đúng vòng đời; trong bài test có thể chủ động flush trước khi kết thúc kiểm thử. |
| Có hai bản span tương tự | Agent và SDK/starter cùng instrument một thao tác hoặc cùng xuất dữ liệu. | Xác định một cơ chế SDK chính và loại bỏ instrumentation trùng. |

Batch processor có chủ đích gom span để giảm chi phí xuất dữ liệu, vì vậy không phải lúc nào span cũng xuất hiện ngay lập tức. Trong kiểm thử tự động, nên đóng SDK sau khi kiểm tra hoặc gọi cơ chế flush phù hợp trước khi test kết thúc. Tránh dùng `SimpleSpanProcessor` như cấu hình mặc định production chỉ để thấy dữ liệu nhanh hơn.

## Chuẩn bị trước khi mở rộng sang môi trường thật

Điểm nhận debug chỉ phù hợp để kiểm tra local. Trước khi đưa cấu hình vào môi trường dùng chung, cần thay endpoint thử nghiệm bằng Collector phù hợp, bật TLS và xác thực theo chính sách mạng, giới hạn cổng nhận telemetry, chọn sampling, lọc thuộc tính nhạy cảm và theo dõi queue/retry. Không ghi token, mật khẩu, dữ liệu cá nhân hoặc nội dung request nhạy cảm vào span attributes, logs hay baggage.

Hãy thống nhất `service.name`, `service.namespace`, `service.version` và `deployment.environment.name` giữa các môi trường. Chọn một nơi sở hữu SDK cho mỗi tiến trình, kiểm tra context propagation qua các lời gọi liên dịch vụ và xác minh traces, metrics, logs theo từng pipeline. Khi đã thấy một span thử nghiệm xuất hiện tại Collector với Resource đúng, ứng dụng và điểm nhận đã sẵn sàng cho các bước instrument sâu hơn.
