# Gắn Java agent và kiểm chứng dữ liệu qua Collector

Bài thực hành này đưa OpenTelemetry vào một ứng dụng Java/Spring Boot bằng Java Agent, gửi telemetry qua OTLP đến OpenTelemetry Collector và kiểm tra dữ liệu ngay tại Collector. Lab tạo một HTTP server span tự động, một span nghiệp vụ tùy chỉnh, một metric counter và một log record qua OpenTelemetry Logs API. Nhờ đó có thể xác minh cả ba signal traces, metrics và logs trong cùng một request.

Mục tiêu là hoàn thành một đường đi có thể quan sát được:

~~~mermaid
flowchart LR
    U["curl / client"] --> A["Spring Boot"]
    A --> J["Java Agent + OTel API"]
    J -->|"OTLP gRPC :4317"| C["OpenTelemetry Collector"]
    C --> D["debug exporter"]
    D --> O["Collector container logs"]
~~~

Trong môi trường lab, debug exporter in dữ liệu nhận được ra log của Collector. Cách này giúp kiểm tra nhanh cấu trúc và Resource mà không cần cài thêm trace, metrics hoặc logs backend. Debug exporter chỉ phù hợp cho thử nghiệm và troubleshooting; production nên export đến backend phù hợp và bảo vệ log đầu ra.

## 1. Kết quả cần đạt

Sau khi hoàn thành, bạn có thể:

- Nạp OpenTelemetry Java Agent vào JVM của ứng dụng Spring Boot.
- Đặt service identity và OTLP endpoint bằng environment variables.
- Khởi chạy Collector với OTLP receiver cho gRPC và HTTP.
- Xác nhận request HTTP tạo SERVER span tự động.
- Tạo INTERNAL span cho logic nghiệp vụ và kiểm tra parent-child relationship.
- Export metric counter và tìm metric point tại Collector.
- Gửi log record qua OpenTelemetry Logs API và kiểm tra trace context.
- Phân biệt application console logs, Java Agent internal logs và OpenTelemetry logs signal.
- Khoanh vùng lỗi ở ứng dụng, exporter, network hoặc Collector.

## 2. Chuẩn bị môi trường

Cần có:

- JDK tương thích với Spring Boot và OpenTelemetry Java Agent được chọn.
- Một ứng dụng Spring Boot có web starter.
- Docker Engine và Docker Compose plugin.
- OpenTelemetry Java Agent JAR.
- OpenTelemetry Collector Contrib image.
- curl hoặc HTTP client tương đương.

Chọn và pin phiên bản Java Agent, OpenTelemetry API và Collector trước khi chạy lab. Không dùng tag latest cho bài thử có thể tái lập. API dependency trong ứng dụng nên được quản lý bằng OpenTelemetry BOM hoặc một version thống nhất tương thích với agent.

Ví dụ biến phiên bản trong file .env:

~~~dotenv
OTEL_JAVA_AGENT_VERSION=<pinned-agent-version>
OTEL_COLLECTOR_VERSION=<pinned-collector-version>
~~~

Tải Java Agent JAR đúng phiên bản từ trang phát hành chính thức của OpenTelemetry Java Instrumentation. Đặt file tại đường dẫn mà Docker Compose sẽ mount, ví dụ:

~~~bash
curl -fL "https://github.com/open-telemetry/opentelemetry-java-instrumentation/releases/download/v${OTEL_JAVA_AGENT_VERSION}/opentelemetry-javaagent.jar" -o opentelemetry-javaagent.jar
~~~

Chạy lệnh trong thư mục lab sau khi đã khai báo OTEL_JAVA_AGENT_VERSION trong file .env. Xác nhận file tải về có kích thước hợp lý và đúng artifact trước khi mount vào container.

~~~text
lab/
  .env
  docker-compose.yml
  otel-collector.yaml
  opentelemetry-javaagent.jar
  app/
    Dockerfile
    pom.xml
    src/
~~~

Không commit file JAR nếu repository có chính sách lưu artifact riêng; có thể tải trong bước build hoặc mount từ thư mục lab.

## 3. Tạo cấu hình OpenTelemetry Collector

Tạo file otel-collector.yaml:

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
    timeout: 5s
    send_batch_size: 512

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
~~~

Giải thích:

- OTLP receiver mở gRPC ở cổng 4317 và HTTP ở cổng 4318.
- Batch processor gom telemetry trước khi export.
- Debug exporter in Resource và nội dung signal để kiểm tra.
- Mỗi signal có pipeline riêng; receiver, processor và exporter phải được khai báo trong pipeline tương ứng.

Cấu hình này cố ý không thêm authentication hoặc TLS vì các container giao tiếp trong mạng lab cục bộ. Không mở receiver không xác thực ra mạng production. Khi triển khai thật, cấu hình TLS/mTLS, authentication, network policy và exporter đến backend theo trust boundary.

## 4. Tạo Docker Compose cho ứng dụng và Collector

Tạo docker-compose.yml ở thư mục lab:

~~~yaml
services:
  otel-collector:
    image: otel/opentelemetry-collector-contrib:${OTEL_COLLECTOR_VERSION}
    command: ["--config=/etc/otelcol-contrib/config.yaml"]
    volumes:
      - ./otel-collector.yaml:/etc/otelcol-contrib/config.yaml:ro
    ports:
      - "4317:4317"
      - "4318:4318"

  orders-api:
    build:
      context: ./app
    depends_on:
      - otel-collector
    environment:
      JAVA_TOOL_OPTIONS: "-javaagent:/otel/opentelemetry-javaagent.jar"
      OTEL_SERVICE_NAME: "orders-api"
      OTEL_RESOURCE_ATTRIBUTES: "service.version=1.0.0,deployment.environment.name=local"
      OTEL_EXPORTER_OTLP_ENDPOINT: "http://otel-collector:4317"
      OTEL_EXPORTER_OTLP_PROTOCOL: "grpc"
      OTEL_TRACES_EXPORTER: "otlp"
      OTEL_METRICS_EXPORTER: "otlp"
      OTEL_LOGS_EXPORTER: "otlp"
      OTEL_METRIC_EXPORT_INTERVAL: "10000"
    volumes:
      - ./opentelemetry-javaagent.jar:/otel/opentelemetry-javaagent.jar:ro
    ports:
      - "8080:8080"
~~~

Compose thay biến phiên bản trong image tag từ file .env. Bảo đảm giá trị OTEL_COLLECTOR_VERSION tồn tại và khớp với image đã chọn.

Ứng dụng kết nối đến hostname otel-collector trong Docker network; không dùng localhost:4317 bên trong application container vì localhost khi đó trỏ về chính container ứng dụng.

OTEL_EXPORTER_OTLP_ENDPOINT dùng HTTP scheme để chỉ kết nối gRPC không TLS trong lab. Với production, dùng endpoint TLS phù hợp và xác minh certificate. OTEL_METRIC_EXPORT_INTERVAL đặt chu kỳ export metrics thành 10 giây để lab dễ quan sát; giá trị này không phải khuyến nghị chung cho production.

## 5. Cấu hình ứng dụng Spring Boot

Ứng dụng cần Spring Web và OpenTelemetry API. Ví dụ Maven dependency cho API:

~~~xml
<dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-api</artifactId>
</dependency>
~~~

Quản lý version bằng OpenTelemetry BOM hoặc dependency management hiện có. Không thêm một version API lệch với các thành phần OpenTelemetry khác trong ứng dụng.

Java Agent tự động instrument HTTP server của Spring Boot khi framework/library version được hỗ trợ. Agent cũng cấu hình OpenTelemetry SDK và exporter theo các biến môi trường ở Compose.

Tạo REST controller để kiểm tra span, metric và log record:

~~~java
package com.example.orders;

import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.logs.Severity;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.Context;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.trace.Tracer;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.web.bind.annotation.*;

import java.util.Map;

@RestController
@RequestMapping("/orders")
public class OrderController {
    private static final Logger APP_LOG =
        LoggerFactory.getLogger(OrderController.class);

    private static final Tracer TRACER =
        GlobalOpenTelemetry.getTracer("orders-api");

    private static final LongCounter LOOKUPS =
        GlobalOpenTelemetry.getMeter("orders-api")
            .counterBuilder("orders.lookup")
            .setDescription("Number of order lookup operations")
            .setUnit("{operation}")
            .build();

    private static final io.opentelemetry.api.logs.Logger OTEL_LOG =
        GlobalOpenTelemetry.get().getLogsBridge().get("orders-api");

    private static final AttributeKey<String> RESULT =
        AttributeKey.stringKey("result");

    @GetMapping("/{id}")
    public Map<String, String> getOrder(@PathVariable String id) {
        Span span = TRACER.spanBuilder("order.lookup")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("order.id", id);

            LOOKUPS.add(1, Attributes.of(RESULT, "success"));

            APP_LOG.info("Order lookup completed");

            OTEL_LOG.logRecordBuilder()
                .setSeverity(Severity.INFO)
                .setSeverityText("INFO")
                .setBody("order lookup completed")
                .setAttribute("order.id", id)
                .setContext(Context.current())
                .emit();

            return Map.of("id", id, "status", "found");
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            LOOKUPS.add(1, Attributes.of(RESULT, "error"));
            throw exception;
        } finally {
            span.end();
        }
    }

    @GetMapping("/{id}/fail")
    public Map<String, String> fail(@PathVariable String id) {
        throw new IllegalStateException("Simulated order failure: " + id);
    }
}
~~~

Đoạn code minh họa API. Bảo đảm OpenTelemetry API version trong dependency có Logs API (getLogsBridge, Severity và LogRecordBuilder) và tương thích với Java Agent được chọn. Nếu phiên bản agent hoặc API chưa hỗ trợ logs bridge, bỏ phần OTEL_LOG khỏi lượt đầu, xác minh traces/metrics trước rồi nâng đồng bộ phiên bản hoặc dùng logging bridge được hỗ trợ.

Span HTTP SERVER được Java Agent tạo tự động. Span order.lookup là INTERNAL span con vì được tạo khi server span đang active. Trace ID của hai span giống nhau; Parent Span ID của order.lookup trỏ đến span HTTP server.

Metric orders.lookup dùng attribute result chỉ có hai giá trị success/error. Không đưa order ID hoặc trace ID vào metric labels vì chúng có cardinality cao.

APP_LOG ghi application log qua SLF4J. OTEL_LOG phát một LogRecord qua OpenTelemetry Logs API. Hai dòng log này có thể đi theo hai đường thu thập khác nhau; APP_LOG không tự động trở thành OTLP logs signal nếu chưa cấu hình logging bridge/appender phù hợp.

## 6. Tạo Dockerfile cho Spring Boot

Ví dụ Dockerfile đơn giản:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY target/orders-api.jar /app/orders-api.jar
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/orders-api.jar"]
~~~

JVM nhận JAVA_TOOL_OPTIONS từ Compose và tự thêm tham số -javaagent trước khi chạy ứng dụng. Nếu image hoặc entrypoint đã có JAVA_TOOL_OPTIONS riêng, hợp nhất cấu hình để không vô tình ghi đè tham số hiện tại.

Build file JAR bằng quy trình build của dự án trước khi chạy Compose, ví dụ ./mvnw -DskipTests package nếu dự án có Maven Wrapper. Đảm bảo artifact nằm tại app/target/orders-api.jar như Dockerfile đang tham chiếu. Bài thực hành không yêu cầu commit artifact build.

## 7. Kiểm tra cấu hình trước khi khởi động

Từ thư mục lab, xác minh các file tồn tại:

- .env có phiên bản Collector được pin.
- opentelemetry-javaagent.jar tồn tại.
- otel-collector.yaml có đủ ba pipelines.
- Dockerfile trỏ đúng tên JAR.
- docker-compose.yml mount đúng config và agent JAR.

Kiểm tra cấu hình Compose:

~~~bash
docker compose config
~~~

Lệnh này hiển thị cấu hình sau khi nội suy biến. Không lưu output vào nơi công khai nếu cấu hình có credential. Lab hiện không dùng token, nhưng khi bổ sung authentication cần che giá trị nhạy cảm.

## 8. Khởi chạy Collector và Spring Boot

Khởi động Collector trước để xác nhận receiver đã sẵn sàng:

~~~bash
docker compose up -d otel-collector
~~~

Xem trạng thái và log Collector:

~~~bash
docker compose ps
docker compose logs --tail=100 otel-collector
~~~

Khi Collector đã khởi động với cấu hình hợp lệ, build và khởi động ứng dụng:

~~~bash
docker compose up --build -d orders-api
~~~

Đọc log startup của ứng dụng:

~~~bash
docker compose logs --tail=100 orders-api
~~~

Tìm thông tin Java Agent đã được nạp và ứng dụng Spring Boot đã sẵn sàng. Nếu JVM dừng trước khi Spring Boot khởi động, kiểm tra đường dẫn agent JAR, quyền đọc file, tham số JAVA_TOOL_OPTIONS và tính tương thích JDK.

Đọc log Collector:

~~~bash
docker compose logs --tail=100 otel-collector
~~~

Collector cần khởi động thành công với cấu hình receiver và pipeline. depends_on trong Compose chỉ điều phối thứ tự khởi động mặc định, không tự bảo đảm receiver đã sẵn sàng nhận OTLP; vì vậy lab khởi động và kiểm tra Collector trước khi chạy ứng dụng. Nếu config không hợp lệ, sửa cấu hình trước khi gửi request thử nghiệm.

## 9. Gửi request tạo trace

Gửi request thành công:

~~~bash
curl -i http://localhost:8080/orders/42
~~~

Kết quả HTTP dự kiến là 200 và response chứa order id cùng trạng thái found.

Xem log Collector:

~~~bash
docker compose logs --since=2m otel-collector
~~~

Trong output của debug exporter, tìm resource có service.name là orders-api và spans:

- Span SERVER do HTTP instrumentation tạo.
- Span INTERNAL tên order.lookup do controller tạo.
- Cùng một Trace ID.
- order.lookup có Parent Span ID là Span ID của SERVER span.
- Attribute order.id có giá trị của request thử nghiệm.

Tên span HTTP và các attribute tự động có thể khác nhau theo version instrumentation và framework. Kiểm tra semantics và quan hệ span thay vì phụ thuộc chính xác một tên auto-generated.

## 10. Xác minh metric

Đợi ít nhất một chu kỳ export metrics, ở lab là khoảng 10 giây, rồi đọc log Collector.

Tìm metric:

~~~text
orders.lookup
~~~

Kiểm tra:

- Resource có service.name=orders-api.
- Metric là Sum/monotonic counter theo SDK aggregation.
- Attribute result có giá trị success cho request thành công.
- Giá trị tăng khi gửi thêm request.
- Metric được export qua pipeline metrics, không chỉ xuất hiện trong log ứng dụng.

Nếu không thấy metric ngay lập tức, kiểm tra chu kỳ export, OTEL_METRICS_EXPORTER, endpoint OTLP và pipeline metrics của Collector. Không nhầm metric counter với span attribute; chúng là hai loại dữ liệu khác nhau.

## 11. Xác minh OpenTelemetry logs signal

Controller phát một LogRecord qua OpenTelemetry Logs API trong khi order.lookup span đang active. Trong debug exporter, tìm pipeline logs và body:

~~~text
order lookup completed
~~~

Kiểm tra log record có Resource service.name=orders-api, attribute order.id và trace context tương ứng với trace đang xử lý nếu SDK/agent version hỗ trợ correlation.

Phân biệt ba output:

| Output | Nơi kiểm tra | Có phải OTLP logs signal? |
|---|---|---|
| APP_LOG qua SLF4J | docker compose logs orders-api | Không tự động |
| Java Agent internal logs | stderr hoặc application logging theo agent mode | Không |
| OTEL_LOG qua Logs API | debug exporter của Collector, pipeline logs | Có |

Nếu APP_LOG cần được export qua OTLP, cấu hình OpenTelemetry logging appender/bridge tương thích với logging framework và version đang dùng, hoặc thu thập stdout/file logs bằng log collector. Kiểm tra bridge để tránh gửi trùng cùng một log record qua nhiều pipeline.

## 12. Kiểm tra trace context và span relationship

Gửi nhiều request khác nhau:

~~~bash
curl http://localhost:8080/orders/42
curl http://localhost:8080/orders/43
~~~

Mỗi request bình thường tạo một trace riêng. Với từng trace:

- SERVER span là điểm vào HTTP.
- order.lookup là child span.
- Trace ID không đổi giữa hai span trong cùng request.
- Trace ID khác nhau giữa hai request độc lập.
- order.id khác nhau theo request.

Nếu hai span có Trace ID khác nhau, kiểm tra span được tạo trước khi server Scope được activate hoặc có code tạo một root span ngoài request context hay không.

## 13. Kiểm thử đường lỗi

Gửi request tạo lỗi:

~~~bash
curl -i http://localhost:8080/orders/42/fail
~~~

Spring Boot trả lỗi HTTP 500 theo cấu hình mặc định nếu không có exception handler riêng. Java Agent sẽ instrument HTTP server request; span server cần phản ánh kết quả lỗi theo instrumentation và framework semantics.

Trong ví dụ, endpoint fail ném exception trước khi chạy logic span tùy chỉnh. Nếu muốn kiểm tra span nghiệp vụ ghi exception, thêm một nhánh lỗi bên trong try của order.lookup, gọi recordException và setStatus(ERROR), rồi xác nhận span kết thúc trong finally.

Không ghi toàn bộ request payload hoặc dữ liệu nhạy cảm vào span event chỉ để làm test dễ đọc.

## 14. Kiểm tra OTLP/HTTP nếu không dùng gRPC

Collector đã mở cả gRPC 4317 và HTTP 4318. Có thể chuyển ứng dụng sang OTLP/HTTP bằng cấu hình:

~~~yaml
OTEL_EXPORTER_OTLP_ENDPOINT: "http://otel-collector:4318"
OTEL_EXPORTER_OTLP_PROTOCOL: "http/protobuf"
~~~

Dùng đúng protocol string được exporter version hỗ trợ. Với OTLP/HTTP, exporter tạo request theo signal endpoint/path chuẩn. Không đặt endpoint HTTP vào cổng gRPC hoặc ngược lại.

Chỉ đổi protocol trong một lượt thử nghiệm để dễ xác định lỗi. Khi thay đổi, xác minh receiver tương ứng đang hoạt động và đọc log Collector để biết request đã đến chưa.

## 15. Dùng curl kiểm tra Collector endpoint

Kiểm tra port có được publish:

~~~bash
docker compose port otel-collector 4317
docker compose port otel-collector 4318
~~~

Việc port được publish chỉ xác nhận Docker mapping, không chứng minh OTLP request hợp lệ hoặc pipeline đang export.

Không dùng curl GET thông thường đến cổng gRPC để kết luận receiver hỏng. gRPC cần client/protocol phù hợp. Với OTLP/HTTP, request phải đúng protobuf payload và content type; dùng SDK exporter hoặc công cụ OTLP phù hợp để kiểm tra.

## 16. Kiểm tra các lỗi phổ biến

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| JVM không khởi động | Agent JAR sai path hoặc không tương thích JDK | Kiểm tra mount, quyền đọc và version |
| Spring Boot chạy nhưng không có span | Agent không nạp hoặc instrumentation bị disable | Kiểm tra JAVA_TOOL_OPTIONS và agent startup logs |
| Exporter connection refused | Endpoint dùng localhost hoặc Collector chưa listen | Dùng hostname otel-collector trong Compose network |
| Collector báo unsupported protocol | Client và receiver dùng protocol khác nhau | Đồng bộ grpc/4317 hoặc http/protobuf/4318 |
| Có trace nhưng không có metric | Metrics exporter bị tắt hoặc chưa đến chu kỳ export | Kiểm tra OTEL_METRICS_EXPORTER và interval |
| Có application log nhưng không có logs signal | SLF4J chưa được bridge sang OTel Logs API | Dùng Logs API hoặc logging bridge phù hợp |
| Không thấy log record từ Logs API | Logs exporter không hỗ trợ hoặc không bật | Kiểm tra OTEL_LOGS_EXPORTER và API/agent compatibility |
| Span con thành root span | Context không active khi tạo span | Tạo child trong Scope của parent |
| Không thấy dữ liệu trong Collector | Sampling, exporter queue hoặc network lỗi | Kiểm tra agent diagnostics và Collector logs |
| Collector nhận nhưng không export | Pipeline thiếu signal hoặc exporter lỗi | Kiểm tra service.pipelines và exporter diagnostics |

## 17. Bật Java Agent debug khi cần

Khi chưa rõ agent có được nạp hay không, bật debug tạm thời:

~~~yaml
OTEL_JAVAAGENT_DEBUG: "true"
OTEL_JAVAAGENT_LOGGING: "simple"
~~~

Xem log application container:

~~~bash
docker compose logs --since=5m orders-api
~~~

Debug giúp chẩn đoán agent loading, configuration và instrumentation discovery. Nó không phải logs signal. Tắt debug sau khi điều tra vì log volume có thể lớn và có thể chứa thông tin cấu hình cần bảo vệ.

## 18. Thay debug exporter bằng backend ở môi trường thật

Debug exporter in toàn bộ telemetry vào log Collector. Khi dữ liệu tăng, cách này làm log volume lớn và không phù hợp production.

Trong triển khai thật:

- Dùng OTLP exporter đến trace/metrics/log backend.
- Cấu hình TLS hoặc mTLS và authentication theo từng hop.
- Dùng batch, memory limiter và sending queue phù hợp.
- Đặt retry budget và timeout.
- Giám sát queue, exporter failures và dropped telemetry.
- Áp dụng sampling và cardinality controls.
- Giới hạn quyền truy cập và retention cho dữ liệu quan sát.

Không export đồng thời debug và production exporter vô thời hạn nếu không có mục đích rõ ràng; điều đó có thể nhân đôi network và storage cost.

## 19. Dọn dẹp lab

Dừng và xóa container:

~~~bash
docker compose down
~~~

Lệnh này xóa container và network do Compose tạo, nhưng không xóa file source, cấu hình hoặc agent JAR trong thư mục lab. Nếu đã thêm named volume, kiểm tra trước khi dùng tùy chọn xóa volume vì volume có thể chứa dữ liệu cần giữ.

## 20. Checklist hoàn thành thực hành

- [ ] Java Agent JAR được mount đúng và JVM nạp thành công.
- [ ] service.name và Resource attributes hiển thị đúng.
- [ ] Collector khởi động với OTLP gRPC/HTTP receiver.
- [ ] Traces pipeline có receiver, processor và exporter.
- [ ] Metrics pipeline có receiver, processor và exporter.
- [ ] Logs pipeline có receiver, processor và exporter.
- [ ] Request HTTP tạo SERVER span tự động.
- [ ] order.lookup tạo INTERNAL child span.
- [ ] Trace ID và Parent Span ID đúng.
- [ ] Metric orders.lookup tăng sau request.
- [ ] LogRecord từ OpenTelemetry Logs API đến Collector.
- [ ] Phân biệt được application logs, agent internal logs và OTel logs signal.
- [ ] Đã kiểm tra request lỗi và exporter troubleshooting.
- [ ] Debug logging được tắt sau khi điều tra.
- [ ] Đã hiểu cấu hình lab plaintext/debug chỉ dùng cho local testing.

## 21. Kết luận

Lab đã nối Spring Boot, OpenTelemetry Java Agent và Collector qua OTLP. Java Agent tự động tạo span cho HTTP server; OpenTelemetry API bổ sung span nghiệp vụ, metric counter và log record. Collector nhận ba signal qua các pipeline riêng và debug exporter cho phép kiểm tra Resource, span relationship, metric point và log context.

Khi chuyển sang production, thay debug exporter bằng backend, bật TLS/authentication, quản lý retry/queue, sampling và cardinality. Hãy kiểm tra riêng từng signal và từng hop của đường export. Một request thành công chỉ chứng minh ứng dụng trả response; chỉ khi trace, metric và log record đến đúng pipeline với context chính xác thì bài thực hành mới hoàn tất.
