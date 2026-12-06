# Khởi chạy ứng dụng với tham số -javaagent

OpenTelemetry Java Agent cho phép bổ sung instrumentation vào ứng dụng Java ngay khi JVM khởi động. Với Spring Boot, có thể chạy executable JAR hiện có bằng cách thêm tham số `-javaagent` vào lệnh `java`; agent được nạp trước khi phương thức `main()` của ứng dụng chạy và có thể instrument các thư viện được hỗ trợ mà không cần sửa từng lời gọi trong mã nghiệp vụ.

Đối với dịch vụ Java/Spring Boot, cách triển khai thường gồm ba việc: đặt file agent JAR ở vị trí ổn định, truyền `-javaagent:/đường/dẫn/opentelemetry-javaagent.jar` vào JVM, rồi cấu hình Resource và OTLP exporter để gửi telemetry tới OpenTelemetry Collector. Agent có thể tự tạo span và một số metrics/log correlation cho framework được hỗ trợ; phạm vi thực tế phụ thuộc phiên bản agent, thư viện và cấu hình đang chạy.

## 1. `-javaagent` hoạt động ở giai đoạn khởi động JVM

Java hỗ trợ Java Agent qua tùy chọn dòng lệnh `-javaagent:<jarpath>[=<options>]`. JVM đọc manifest của JAR để tìm entry point `Premain-Class`, sau đó gọi `premain()` của agent trước khi gọi `main()` của ứng dụng. OpenTelemetry Java Agent dùng cơ chế này để đăng ký instrumentation và theo dõi các thư viện trong tiến trình.

```mermaid
flowchart TD
    A[Khởi chạy lệnh java] --> B[JVM đọc -javaagent]
    B --> C[Nạp opentelemetry-javaagent.jar]
    C --> D[Gọi premain của agent]
    D --> E[Khởi tạo cấu hình và instrumentation]
    E --> F[Chạy main của Spring Boot]
    F --> G[Ứng dụng xử lý request]
    G --> H[Agent tạo telemetry cho thư viện được hỗ trợ]
    H --> I[OpenTelemetry SDK và OTLP exporter]
    I --> J[OpenTelemetry Collector]
```

Vì agent cần được nạp trước khi ứng dụng và các thư viện mục tiêu khởi tạo, phải đặt `-javaagent` trong lệnh khởi chạy JVM. Thêm tham số này vào `application.properties`, `SpringApplication.run()` hoặc đối số truyền cho ứng dụng sau `-jar` sẽ không có tác dụng nạp agent.

Agent JAR là thành phần triển khai của JVM, không phải file Spring Boot JAR và cũng không phải dependency mà Spring tự tìm thấy. Ứng dụng có thể giữ nguyên executable JAR; tiến trình được instrument khi khởi chạy bằng JVM có tham số agent.

## 2. Chuẩn bị file OpenTelemetry Java Agent

Tải bản phát hành OpenTelemetry Java Agent phù hợp từ nguồn phân phối chính thức của dự án. Artifact thường có tên `opentelemetry-javaagent.jar`. Trong môi trường production:

- Chọn và pin một phiên bản cụ thể thay vì tải `latest` mỗi lần deploy.
- Lưu agent JAR trong artifact repository hoặc quy trình build image có kiểm soát.
- Xác minh checksum hoặc chữ ký theo quy trình supply-chain của tổ chức.
- Bảo đảm JVM user có quyền đọc file agent.
- Ghi nhận phiên bản agent cùng phiên bản JDK, Spring Boot và các thư viện quan trọng.
- Cập nhật agent như một thành phần triển khai riêng có kiểm thử tương thích.

Ví dụ bố trí file trên máy Linux:

```text
/opt/otel/
  opentelemetry-javaagent.jar
/srv/order-service/
  order-service.jar
```

Không đặt agent JAR vào thư mục tạm có thể bị dọn giữa các lần khởi động. Với container, nên copy agent vào image tại một đường dẫn cố định để lệnh `-javaagent` luôn trỏ tới cùng vị trí.

## 3. Khởi chạy Spring Boot executable JAR

Tham số `-javaagent` phải đứng trong nhóm tùy chọn JVM, trước `-jar` và tên file ứng dụng. Ví dụ:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=order-service \
  -Dotel.exporter.otlp.protocol=http/protobuf \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4318 \
  -jar /srv/order-service/order-service.jar
```

Thứ tự cần phân biệt:

| Phần lệnh | Ý nghĩa |
|---|---|
| `java` | Khởi chạy JVM |
| `-javaagent:...jar` | Nạp agent trước khi chạy ứng dụng |
| `-Dotel...` | System properties dùng để cấu hình OpenTelemetry |
| `-jar order-service.jar` | Chạy Spring Boot executable JAR |

Nếu đặt `-Dotel.service.name` sau tên JAR, giá trị đó có thể bị Spring Boot coi là đối số ứng dụng thay vì system property của JVM. Hãy đặt mọi tùy chọn JVM trước `-jar`.

### Dùng biến môi trường

Có thể cấu hình bằng biến môi trường thay cho system properties:

```bash
export OTEL_SERVICE_NAME=order-service
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318

java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar /srv/order-service/order-service.jar
```

Biến môi trường giúp tách cấu hình khỏi command line và phù hợp với container/orchestrator. Với OpenTelemetry Java Agent 2.x, protocol mặc định thường là `http/protobuf`; tuy nhiên nên khai báo tường minh protocol và endpoint trong cấu hình triển khai để không phụ thuộc vào mặc định của phiên bản.

System properties và environment variables đều có thể cấu hình agent. Nếu cùng một thuộc tính được khai báo ở nhiều nơi, cần hiểu thứ tự ưu tiên của cấu hình trong phiên bản đang dùng; tránh đặt các giá trị mâu thuẫn ở command line, environment và file cấu hình.

## 4. Chọn OTLP endpoint đúng với protocol

Java Agent xuất telemetry bằng exporter được cấu hình. Hai transport OTLP thường gặp là gRPC và HTTP Protobuf. Endpoint và cách đặt path khác nhau:

| Protocol | Cổng Collector thường dùng | Endpoint chung |
|---|---:|---|
| `grpc` | `4317` | `http://otel-collector:4317` |
| `http/protobuf` | `4318` | `http://otel-collector:4318` |

Với HTTP Protobuf, endpoint chung là base URL; exporter tự thêm path theo tín hiệu, như `/v1/traces`, `/v1/metrics` hoặc `/v1/logs`. Không thêm `/v1/traces` vào endpoint chung nếu exporter sẽ tự nối path cho từng tín hiệu.

Nếu cần endpoint riêng theo tín hiệu, mỗi endpoint phải là URL đầy đủ phù hợp với tín hiệu đó:

```bash
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://trace-gateway:4318/v1/traces
OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://metrics-gateway:4318/v1/metrics
OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=http://logs-gateway:4318/v1/logs
```

Với gRPC, dùng endpoint receiver gRPC, thông thường là cổng `4317`; không nối các HTTP path `/v1/...` vào endpoint gRPC. Collector phải bật đúng receiver và pipeline tương ứng. Nếu ứng dụng chạy trong container hoặc Kubernetes, `localhost` thường trỏ về chính container/pod, vì vậy endpoint cần dùng DNS/service name có thể truy cập từ ứng dụng.

## 5. Cấu hình Resource cho dịch vụ

Resource attributes mô tả dịch vụ và instance phát telemetry. Tối thiểu nên xác định tên dịch vụ ổn định:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=production,service.version=1.4.2
```

Các thuộc tính thường dùng:

| Thuộc tính | Ví dụ | Ý nghĩa |
|---|---|---|
| `service.name` | `order-service` | Tên logic của dịch vụ |
| `service.namespace` | `commerce` | Nhóm hoặc namespace dịch vụ |
| `service.version` | `1.4.2` | Phiên bản ứng dụng |
| `deployment.environment.name` | `production` | Môi trường triển khai |
| `service.instance.id` | ID pod/instance | Phân biệt từng instance nếu được cấu hình hoặc detector cung cấp |

`OTEL_SERVICE_NAME` đặt `service.name`; không cần lặp lại key đó trong `OTEL_RESOURCE_ATTRIBUTES`. Giá trị Resource phải ổn định và có cùng quy ước giữa các dịch vụ để backend có thể nhóm telemetry chính xác. Không dùng tên pod thay cho `service.name`; pod identity phù hợp hơn với `service.instance.id` hoặc thuộc tính hạ tầng.

## 6. Cấu hình bằng system properties

Nếu cần đặt cấu hình trực tiếp trong lệnh JVM, có thể dùng các system properties tương ứng:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=order-service \
  -Dotel.resource.attributes=service.namespace=commerce,deployment.environment.name=production,service.version=1.4.2 \
  -Dotel.exporter.otlp.protocol=http/protobuf \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4318 \
  -jar order-service.jar
```

Tên system property dùng tiền tố `otel.`; tên biến môi trường chuẩn dùng tiền tố `OTEL_` và quy tắc chuyển đổi chữ hoa/dấu gạch dưới. Hãy dùng đúng tên thuộc tính được tài liệu của phiên bản agent hỗ trợ. Không truyền token xác thực trực tiếp trong command line vì thông tin tiến trình có thể được người dùng có quyền trên host quan sát.

## 7. Cấu hình qua JAVA_TOOL_OPTIONS

Một số nền tảng không cho phép sửa trực tiếp lệnh `java` do command line được tạo bởi script hoặc runtime wrapper. Có thể dùng `JAVA_TOOL_OPTIONS` để JVM tự nhận các tùy chọn bổ sung:

```bash
export JAVA_TOOL_OPTIONS="-javaagent:/opt/otel/opentelemetry-javaagent.jar -Dotel.service.name=order-service -Dotel.exporter.otlp.endpoint=http://otel-collector:4318 -Dotel.exporter.otlp.protocol=http/protobuf"

java -jar order-service.jar
```

JVM đọc `JAVA_TOOL_OPTIONS` khi khởi tạo. Cách này hữu ích trong một số môi trường application server, PaaS hoặc container có entrypoint cố định. Tuy nhiên, biến này có thể được áp dụng cho mọi JVM con được khởi chạy trong cùng môi trường, bao gồm công cụ phụ trợ hoặc process không cần instrument. Chỉ đặt nó trong phạm vi process/container cần thiết.

`JAVA_OPTS` không phải biến mà lệnh `java` tự động đọc. Nó chỉ có tác dụng khi script khởi chạy của nền tảng chủ động mở rộng biến đó thành đối số JVM. Nếu cấu hình bằng `JAVA_OPTS`, hãy kiểm tra entrypoint thực tế có sử dụng biến này hay không.

## 8. Chạy trong Docker

Với Spring Boot executable JAR, có thể đưa agent JAR vào image và thêm tham số vào `ENTRYPOINT`:

```dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app
COPY order-service.jar /app/order-service.jar
COPY opentelemetry-javaagent.jar /otel/opentelemetry-javaagent.jar

ENTRYPOINT [
  "java",
  "-javaagent:/otel/opentelemetry-javaagent.jar",
  "-jar",
  "/app/order-service.jar"
]
```

Đặt endpoint và Resource qua environment của container hoặc hệ thống điều phối:

```bash
docker run --rm \
  -e OTEL_SERVICE_NAME=order-service \
  -e OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=production \
  -e OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf \
  -e OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318 \
  order-service:1.4.2
```

Container phải tham gia network có thể truy cập Collector. Nếu dùng Docker Compose, service name của Collector có thể được dùng làm hostname trong cùng network. Không cấu hình `localhost:4318` nếu Collector nằm trong container khác, trừ khi có port forwarding hoặc network namespace phù hợp.

## 9. Chạy trong Kubernetes

Với Kubernetes, agent JAR thường được đóng gói trong image của ứng dụng hoặc cung cấp qua một cơ chế volume/init container được quản lý. Ví dụ cấu hình container:

```yaml
containers:
  - name: order-service
    image: registry.example.com/order-service:1.4.2
    command: ["java"]
    args:
      - "-javaagent:/otel/opentelemetry-javaagent.jar"
      - "-jar"
      - "/app/order-service.jar"
    env:
      - name: OTEL_SERVICE_NAME
        value: order-service
      - name: OTEL_RESOURCE_ATTRIBUTES
        value: service.namespace=commerce,deployment.environment.name=production
      - name: OTEL_EXPORTER_OTLP_PROTOCOL
        value: http/protobuf
      - name: OTEL_EXPORTER_OTLP_ENDPOINT
        value: http://otel-collector.observability.svc.cluster.local:4318
```

Đây là fragment minh họa phần container của Pod spec, không phải manifest Deployment hoàn chỉnh. Thay namespace, service DNS và đường dẫn agent theo cluster. Nếu agent được mount vào volume, bảo đảm volume đã sẵn sàng trước khi container Java khởi chạy và user của ứng dụng có quyền đọc file.

Khi triển khai qua nhiều replica, giữ `service.name` giống nhau giữa các pod; dùng Resource detector hoặc cấu hình nền tảng để phân biệt instance. Có thể bổ sung metadata Kubernetes bằng detector/Collector processor phù hợp, nhưng tránh đưa mọi label hoặc annotation vào Resource nếu chúng có cardinality cao hoặc chứa dữ liệu không cần thiết.

## 10. Agent và instrumentation tự động

Sau khi được nạp, Java Agent có thể instrument các thư viện và framework được hỗ trợ, chẳng hạn một số phiên bản Spring MVC/WebFlux, servlet container, HTTP client, JDBC, messaging client và logging framework. Instrumentation có thể tạo span server/client, inject/extract context, thu thập một số metrics hoặc đưa trace context vào MDC.

Phạm vi instrument không đồng nhất cho mọi phiên bản. Hãy kiểm tra danh sách thư viện và phiên bản được hỗ trợ trong tài liệu phát hành của agent đang triển khai. Một thư viện tùy chỉnh hoặc phiên bản framework mới có thể không được instrument tự động.

Java Agent không tự động tạo span có ý nghĩa cho mọi bước nghiệp vụ. Nếu cần thấy các bước như `order.validate`, `pricing.calculate` hoặc `payment.policy_check`, ứng dụng vẫn có thể bổ sung instrumentation thủ công bằng OpenTelemetry API. Hãy tránh tạo span trùng với span HTTP, JDBC hoặc messaging mà agent đã tạo.

## 11. Kết hợp Java Agent với instrumentation thủ công

Ứng dụng có thể khai báo dependency `opentelemetry-api` để tạo span hoặc metric nghiệp vụ trong code. Khi chạy với Java Agent, API thủ công có thể dùng OpenTelemetry instance được agent cung cấp theo cơ chế tích hợp của agent.

Ví dụ một service tạo span cho bước nghiệp vụ:

```java
@Service
public class OrderValidationService {
    private final Tracer tracer;

    public OrderValidationService(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer("com.example.orders");
    }

    public void validate(Order order) {
        Span span = tracer.spanBuilder("order.validate")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            validateBusinessRules(order);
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

Constructor injection yêu cầu ứng dụng có bean `OpenTelemetry` phù hợp. Nếu dùng Java Agent thuần mà không có Spring bean được đăng ký, có thể lấy API toàn cục sau khi agent đã khởi tạo theo cách tích hợp được hỗ trợ. Nếu dùng starter/autoconfiguration, ưu tiên inject bean do starter cung cấp. Không tạo và đăng ký SDK thứ hai chỉ để lấy `Tracer`, vì có thể tạo hai pipeline telemetry hoặc hai nguồn cấu hình cạnh tranh.

## 12. Bật/tắt instrumentation và cấu hình nâng cao

Java Agent có các thuộc tính cấu hình riêng cho instrumentation. Có thể tắt một instrumentation cụ thể khi phát hiện không tương thích hoặc khi ứng dụng đã có một cơ chế instrument khác. Tên thuộc tính và giá trị phụ thuộc module; hãy tra tài liệu cấu hình của đúng phiên bản agent.

Ví dụ minh họa tắt instrumentation JDBC:

```bash
OTEL_INSTRUMENTATION_JDBC_ENABLED=false
```

Không nên tắt instrumentation diện rộng chỉ để xử lý một span trùng mà chưa xác định nguồn tạo span. Hãy kiểm tra trace, xác định module cụ thể rồi thay đổi một thuộc tính tại phạm vi nhỏ nhất.

Agent cũng có thể nạp extension JAR nếu ứng dụng cần mở rộng instrumentation:

```bash
OTEL_JAVAAGENT_EXTENSIONS=/opt/otel/extensions/custom-instrumentation.jar
```

Extension phải tương thích với phiên bản Java Agent và API mà extension sử dụng. Pin phiên bản extension, kiểm thử trên môi trường staging và triển khai cùng quy trình kiểm soát artifact như agent chính.

## 13. Bảo vệ endpoint và thông tin xác thực

Nếu Collector yêu cầu header xác thực, có thể cấu hình OTLP headers qua biến môi trường hoặc system property tương ứng:

```bash
OTEL_EXPORTER_OTLP_HEADERS="Authorization=Bearer ${OTLP_TOKEN}"
```

Ví dụ trên giả định `OTLP_TOKEN` được cấp từ secret store hoặc cơ chế quản lý bí mật của nền tảng. Không ghi token thật vào Dockerfile, source code, manifest công khai hoặc command line có thể bị liệt kê. Cần kiểm soát quyền đọc environment và secret, xoay vòng credential và dùng TLS khi truyền telemetry qua mạng không tin cậy.

Với chứng thư CA riêng hoặc mutual TLS, cấu hình chứng thư theo khả năng của exporter và phiên bản agent. Không tắt xác minh TLS trong production để vượt qua lỗi handshake; hãy sửa CA, hostname, trust chain hoặc client certificate.

## 14. Xác minh agent đã được nạp

Sau khi khởi chạy, xác minh cả JVM startup và dữ liệu telemetry:

1. Kiểm tra file agent tồn tại tại đúng đường dẫn và JVM user có quyền đọc.
2. Kiểm tra command line thực tế có `-javaagent` trước `-jar`.
3. Xem startup logs để xác nhận agent được nạp và không có lỗi premain hoặc instrumentation initialization.
4. Kiểm tra `service.name`, `service.version`, namespace và environment xuất hiện trong Resource.
5. Gửi một HTTP request thử nghiệm tới Spring Boot application.
6. Xác nhận server span xuất hiện với tên route ổn định và đúng service Resource.
7. Nếu request gọi downstream hoặc database, kiểm tra client/JDBC span có được tạo khi thư viện được hỗ trợ.
8. Xác nhận Collector nhận OTLP và backend truy vấn được trace.
9. Kiểm tra metrics hoặc log correlation riêng nếu workload yêu cầu các tín hiệu đó.
10. Khởi động lại ứng dụng và xác nhận agent được nạp nhất quán ở mỗi replica.

Có thể bật debug logging của agent trong thời gian chẩn đoán bằng thuộc tính `otel.javaagent.debug=true`. Chỉ nên bật tạm thời vì log chi tiết có thể tăng mạnh và làm lộ thông tin cấu hình hoặc metadata. Tắt lại sau khi đã xác định lỗi.

Việc agent xuất hiện trong startup log chưa chứng minh mọi instrumentation đều hoạt động. Cần gửi request thật qua các thư viện mục tiêu và xác nhận span/metric tương ứng xuất hiện trong backend.

## 15. Những lỗi khởi chạy thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| JVM báo không tìm thấy agent JAR | Sai đường dẫn hoặc volume chưa mount | Kiểm tra file path trong container/host và quyền đọc |
| Agent không được nạp | `-javaagent` đặt sau `-jar` hoặc truyền như application argument | Đưa tham số vào trước `-jar` |
| Lỗi khi gọi `premain` | Agent không tương thích JDK, agent JAR hỏng hoặc xung đột với agent khác | Xác minh checksum, JDK support và phiên bản agent |
| Ứng dụng chạy nhưng không có trace | Exporter chưa cấu hình, sampler loại bỏ trace hoặc Collector không truy cập được | Kiểm tra startup log, endpoint, protocol, sampler và Collector |
| Collector trả HTTP 404 | HTTP path hoặc endpoint bị cấu hình lặp `/v1/...` | Dùng base endpoint chung hoặc endpoint đầy đủ riêng theo tín hiệu |
| gRPC `UNAVAILABLE` | Sai cổng, receiver chưa bật hoặc proxy không hỗ trợ gRPC | Kiểm tra receiver, cổng 4317 và HTTP/2 routing |
| Service hiện là tên mặc định | Chưa đặt `OTEL_SERVICE_NAME` hoặc system property | Đặt `OTEL_SERVICE_NAME`/`otel.service.name` |
| Một số thư viện không có span | Phiên bản thư viện không được agent hỗ trợ hoặc instrumentation bị tắt | Kiểm tra support matrix và thuộc tính instrumentation |
| Span trùng lặp | Agent và code thủ công cùng instrument một thao tác | Xác định span owner và loại bỏ instrumentation trùng |
| Logs không được xuất dù trace có | Log correlation và log export là hai năng lực khác nhau | Kiểm tra appender/bridge và log pipeline riêng |

## 16. Quy trình rollout và rollback

Không nên bật agent cho toàn bộ production cùng lúc khi chưa xác minh tương thích. Có thể triển khai theo từng bước:

1. Pin phiên bản agent và ghi nhận JDK/Spring Boot/library versions.
2. Chạy local hoặc integration environment với `-javaagent` và Collector thử nghiệm.
3. Đo startup time, CPU, memory và throughput trước/sau khi thêm agent.
4. Kiểm tra trace tree, Resource, propagation, metrics và lỗi exporter.
5. Triển khai canary trên một phần nhỏ instance.
6. Theo dõi startup failures, latency, memory, dropped telemetry và lỗi Collector.
7. Mở rộng rollout khi kết quả ổn định.
8. Nếu phát sinh lỗi nghiêm trọng, rollback bằng cách bỏ `-javaagent` hoặc quay về image/agent version trước đó.

Giữ agent JAR và cấu hình dưới dạng artifact/version có thể tái lập. Rollback cần khôi phục cả phiên bản agent và cấu hình liên quan, không chỉ xóa một biến môi trường nếu command line vẫn còn tham số `-javaagent`.

## 17. Checklist trước khi đưa vào production

- [ ] Agent JAR có phiên bản được pin và checksum đã xác minh.
- [ ] `-javaagent` nằm trong tùy chọn JVM trước `-jar`.
- [ ] JVM user có quyền đọc agent JAR.
- [ ] JDK và các thư viện mục tiêu tương thích với phiên bản agent.
- [ ] `service.name`, version, namespace và environment được đặt nhất quán.
- [ ] Protocol, endpoint, cổng và Collector receiver khớp nhau.
- [ ] Endpoint chung/riêng không bị lặp HTTP signal path.
- [ ] TLS và authentication được cấu hình an toàn.
- [ ] Startup log xác nhận agent được nạp.
- [ ] Request thử nghiệm tạo span và downstream propagation hoạt động.
- [ ] Không có span trùng với instrumentation thủ công hoặc starter.
- [ ] Log correlation được phân biệt với log export.
- [ ] CPU, memory, startup time và dropped telemetry đã được đo.
- [ ] Có canary, theo dõi và phương án rollback.

## 18. Nguyên tắc triển khai

Để chạy OpenTelemetry Java Agent với Spring Boot, đặt file agent JAR ở đường dẫn ổn định và thêm `-javaagent:<path>` vào tùy chọn JVM trước `-jar`. JVM nạp agent qua `premain()` trước khi ứng dụng bắt đầu, cho phép agent instrument các thư viện được hỗ trợ. Sau đó cấu hình `OTEL_SERVICE_NAME`, Resource attributes, protocol và OTLP endpoint để gửi telemetry tới Collector.

Giữ agent và cấu hình có phiên bản, xác minh đúng JDK/framework support, kiểm tra request thật qua các thư viện mục tiêu và triển khai theo canary. Khi cần span nghiệp vụ, kết hợp OpenTelemetry API thủ công nhưng tránh tạo span trùng với agent. Với cách khởi chạy và xác minh có kiểm soát, Java Agent có thể bổ sung tracing và các tín hiệu được hỗ trợ cho ứng dụng Java/Spring Boot mà không yêu cầu sửa toàn bộ mã nguồn.
