# Định danh dịch vụ và xuất dữ liệu từ agent

OpenTelemetry Java Agent có thể tự động instrument nhiều thư viện phổ biến trong ứng dụng Java: HTTP server/client, JDBC, messaging và các framework được hỗ trợ. Khi agent được nạp vào JVM, ứng dụng có thể phát traces và metrics mà không cần sửa từng lời gọi thư viện. Để dữ liệu hữu ích khi vận hành, agent cần biết chính xác dịch vụ nào đang phát telemetry và phải gửi dữ liệu tới đúng Collector hoặc backend.

Hai việc cần cấu hình rõ ràng là **service identity** và **export pipeline**. Service identity cho biết telemetry thuộc dịch vụ, phiên bản, môi trường và instance nào. Export configuration xác định tín hiệu nào được xuất, dùng OTLP protocol nào, endpoint nào, header xác thực nào và kết nối có được bảo vệ bằng TLS hay không.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, Java Agent là lớp tự động thu thập telemetry cho ứng dụng Java/Spring Boot. Cấu hình đúng giúp traces, metrics và logs có thể được nhóm theo cùng Resource và định tuyến qua OpenTelemetry Collector để chẩn đoán luồng yêu cầu xuyên dịch vụ.

## 1. Java Agent nằm ở đâu trong luồng telemetry?

Java Agent được nạp vào JVM bằng tùy chọn `-javaagent`. Agent khởi tạo OpenTelemetry SDK và cài instrumentation cho các thư viện được hỗ trợ. Instrumentation tạo spans, metrics hoặc log records tùy integration; SDK gắn Resource và gửi dữ liệu qua exporter.

```mermaid
flowchart LR
    A[Spring Boot application] --> B[OpenTelemetry Java Agent]
    B --> C[Instrumentation + SDK]
    C --> D[Resource / service identity]
    C --> E[OTLP exporters]
    E --> F[OpenTelemetry Collector]
    F --> G[Trace backend]
    F --> H[Metrics backend]
    F --> I[Logs backend]
```

Agent không phải backend lưu trữ telemetry. Nó thu thập và xuất dữ liệu tới Collector hoặc một đích OTLP tương thích. Collector tiếp nhận, xử lý, định tuyến và export từng tín hiệu tới hệ thống lưu trữ phù hợp.

## 2. Service identity và Resource attributes

OpenTelemetry dùng Resource để mô tả thực thể phát telemetry. Các Resource attributes quan trọng của dịch vụ thường gồm:

| Attribute | Ý nghĩa | Ví dụ |
|---|---|---|
| `service.name` | Tên ổn định của dịch vụ logic | `checkout-api` |
| `service.namespace` | Nhóm hoặc miền sở hữu dịch vụ | `commerce` |
| `service.version` | Phiên bản ứng dụng đang chạy | `2.4.1` |
| `service.instance.id` | Định danh một instance cụ thể | Pod UID hoặc instance UUID |
| `deployment.environment.name` | Môi trường triển khai | `production` |

`service.name` nên ổn định giữa các replica của cùng một dịch vụ. Không gắn pod name hoặc hostname vào `service.name`, vì mỗi replica khi đó sẽ bị xem như một service khác nhau. Dùng `service.instance.id` để phân biệt từng instance.

`service.version` giúp so sánh telemetry giữa các bản phát hành. `service.namespace` giúp nhóm các dịch vụ cùng miền. `deployment.environment.name` phân biệt development, staging và production. Các giá trị này nên được quản lý từ pipeline triển khai để tránh mỗi pod tự đặt một tên khác nhau.

## 3. Đặt tên dịch vụ bằng `OTEL_SERVICE_NAME`

Cách đơn giản nhất là đặt biến môi trường `OTEL_SERVICE_NAME`:

```bash
OTEL_SERVICE_NAME=checkout-api
```

Có thể khai báo các Resource attributes bổ sung bằng `OTEL_RESOURCE_ATTRIBUTES`:

```bash
OTEL_SERVICE_NAME=checkout-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.4.1,deployment.environment.name=production
```

`OTEL_SERVICE_NAME` là cấu hình chuyên biệt cho `service.name` và có ưu tiên hơn giá trị `service.name` khai báo trong `OTEL_RESOURCE_ATTRIBUTES`. Nên chỉ định danh dịch vụ ở một nơi để tránh cấu hình mâu thuẫn.

Nếu không cấu hình tên dịch vụ, SDK có thể dùng tên mặc định như `unknown_service` kèm thông tin runtime. Dữ liệu vẫn có thể được xuất, nhưng việc lọc theo dịch vụ và xây dashboard sẽ khó hơn. Hãy coi service name là cấu hình bắt buộc của mỗi workload.

## 4. Nạp Java Agent khi khởi động JVM

Tải Java Agent JAR từ bản phát hành OpenTelemetry Java Instrumentation phù hợp với ứng dụng, pin phiên bản trong quy trình build/deploy và đặt JAR ở vị trí JVM có thể đọc. Khởi động ứng dụng bằng `-javaagent`:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar application.jar
```

Agent phải được nạp trong lệnh khởi động JVM. Không thể bật agent bằng cách thêm một biến môi trường sau khi JVM đã chạy. Với container, JAR thường được đưa vào image hoặc mount từ một volume được quản lý.

Có thể truyền cấu hình bằng environment variables:

```bash
OTEL_SERVICE_NAME=checkout-api \
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.4.1,deployment.environment.name=production \
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317 \
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar application.jar
```

Trên Windows PowerShell, khai báo environment variables bằng cú pháp `$env:OTEL_SERVICE_NAME = "checkout-api"` trước khi chạy JVM. Trong Docker hoặc Kubernetes, đặt chúng trong phần cấu hình môi trường của container.

## 5. Cấu hình bằng JVM system properties

Các cấu hình environment variables thường có dạng JVM system property tương ứng. Ví dụ:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=checkout-api \
  -Dotel.resource.attributes=service.namespace=commerce,service.version=2.4.1,deployment.environment.name=production \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -jar application.jar
```

System properties được truyền trực tiếp cho JVM và có thể ghi đè giá trị environment tương ứng. Environment variables thuận tiện cho container và nền tảng triển khai; system properties hữu ích khi cần đặt cấu hình trong startup command. Tránh khai báo cùng một khóa với hai giá trị khác nhau ở nhiều nơi vì sẽ gây khó khăn khi điều tra cấu hình thực tế.

Không truyền token hoặc mật khẩu trong command line nếu hệ điều hành cho phép tiến trình khác đọc command arguments. Dùng secret injection hoặc cơ chế credential được nền tảng hỗ trợ.

## 6. Cấu hình OTLP protocol và endpoint

OTLP là giao thức chuẩn để gửi telemetry từ SDK/Agent tới Collector hoặc backend hỗ trợ OTLP. Hai giao thức truyền tải thường dùng:

| Protocol | Cổng mặc định thường gặp | Đặc điểm |
|---|---:|---|
| `grpc` | `4317` | Dùng gRPC; endpoint thường là host và port của receiver |
| `http/protobuf` | `4318` | Dùng HTTP với Protobuf; endpoint có đường dẫn theo tín hiệu |

Chọn protocol bằng:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
```

Hoặc:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
```

Protocol phía Agent phải khớp với receiver đang bật ở Collector. Nếu Collector chỉ bật OTLP gRPC mà Agent gửi HTTP/protobuf, export sẽ thất bại dù hostname và port có thể phân giải được.

## 7. Endpoint chung và endpoint theo tín hiệu

Có thể dùng một endpoint chung cho traces, metrics và logs:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
```

Với OTLP/HTTP, exporter dùng endpoint chung làm base URL và tự thêm đường dẫn theo tín hiệu, ví dụ `/v1/traces`, `/v1/metrics` và `/v1/logs`.

Nếu từng tín hiệu cần endpoint riêng, dùng biến theo tín hiệu:

```bash
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://trace-gateway:4318/v1/traces
OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://metrics-gateway:4318/v1/metrics
OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=http://logs-gateway:4318/v1/logs
```

Endpoint riêng theo tín hiệu được dùng đúng như đã cấu hình; với HTTP/protobuf, hãy cung cấp đầy đủ path tương ứng. Không thêm path hai lần. Với gRPC, cấu hình endpoint theo địa chỉ receiver gRPC và kiểm tra cách exporter xử lý endpoint theo phiên bản đang dùng.

Ví dụ cấu hình một endpoint OTLP gRPC chung:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
```

Đây là cấu hình thường dùng khi Collector nhận cả ba tín hiệu trên cùng OTLP receiver. Nếu dùng gateway hoặc backend riêng cho từng tín hiệu, cấu hình endpoint theo tín hiệu để định tuyến rõ ràng.

## 8. Bật hoặc tắt exporter theo tín hiệu

Java Agent có thể cấu hình exporter riêng cho traces, metrics và logs:

```bash
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
```

Không nên giả định rằng bật một exporter sẽ tự động bật tất cả tín hiệu. Cần xác nhận phiên bản agent và integration hỗ trợ tín hiệu nào. Đặc biệt, việc cấu hình logs exporter không đồng nghĩa mọi log statement từ SLF4J/Logback đã được nối vào OpenTelemetry Logs SDK; cần logging bridge/appender hoặc integration tương ứng.

Nếu môi trường chỉ cần traces, có thể tắt exporter metrics/logs theo cấu hình được phiên bản agent hỗ trợ. Việc tắt exporter giúp tránh gửi dữ liệu không cần thiết, nhưng không thay thế việc tắt instrumentation không cần thiết nếu nó vẫn tạo overhead trong ứng dụng.

## 9. Cấu hình headers, xác thực và TLS

Khi Collector yêu cầu token hoặc header định tuyến, có thể cấu hình OTLP headers:

```bash
OTEL_EXPORTER_OTLP_HEADERS=Authorization=Bearer%20${OTEL_TOKEN}
```

Một số môi trường dùng secret injection để tạo giá trị header hoàn chỉnh thay vì nội suy trực tiếp như ví dụ. Cú pháp encode và cách parse header phụ thuộc exporter; kiểm tra đúng định dạng của Java Agent version đang dùng.

Với endpoint HTTPS, dùng TLS và chứng chỉ tin cậy phù hợp. Không dùng cấu hình bỏ xác minh chứng chỉ trong production. Nếu dùng private CA, cung cấp trust store hoặc cấu hình TLS theo cách được hỗ trợ bởi Java runtime/exporter.

Không ghi token vào log startup, manifest public, Docker image layer hoặc repository. Hãy dùng Kubernetes Secret, secret manager hoặc cơ chế credential của nền tảng. Cần có quy trình xoay vòng token và thu hồi credential.

## 10. Ví dụ Collector nhận OTLP và chuyển tới backend

Collector có thể nhận ba tín hiệu qua cùng OTLP receiver rồi định tuyến tới backend tương ứng:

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
    limit_mib: 1024
  batch:
    timeout: 5s

exporters:
  otlp/traces:
    endpoint: traces-backend:4317
    tls:
      insecure: true
  otlp/metrics:
    endpoint: metrics-backend:4317
    tls:
      insecure: true
  otlp/logs:
    endpoint: logs-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/metrics]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/logs]
```

Ví dụ minh họa một Collector có cả OTLP gRPC và HTTP receiver. `insecure: true` chỉ phù hợp cho môi trường thử nghiệm trong mạng được bảo vệ; production cần TLS và xác thực. Các backend phải hỗ trợ giao thức mà exporter sử dụng. Tên exporter và cấu hình TLS cần được kiểm tra với đúng Collector distribution.

Agent gửi dữ liệu tới Collector; Collector chịu trách nhiệm định tuyến tới trace, metrics và logs backend. Cách tổ chức này giúp ứng dụng chỉ cần biết địa chỉ Collector, trong khi topology backend có thể thay đổi độc lập.

## 11. Triển khai trong Docker

Một Docker image có thể chứa ứng dụng và Java Agent JAR. Cấu hình môi trường được truyền khi chạy container:

```dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app
COPY application.jar /app/application.jar
COPY opentelemetry-javaagent.jar /opt/otel/opentelemetry-javaagent.jar

ENTRYPOINT ["java", "-javaagent:/opt/otel/opentelemetry-javaagent.jar", "-jar", "/app/application.jar"]
```

Ví dụ chạy container:

```bash
docker run --rm \
  -e OTEL_SERVICE_NAME=checkout-api \
  -e OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.4.1,deployment.environment.name=staging \
  -e OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317 \
  -e OTEL_EXPORTER_OTLP_PROTOCOL=grpc \
  checkout-api:2.4.1
```

Trong Docker Compose, hostname `otel-collector` phải là tên service có thể phân giải trên cùng network. Không dùng `localhost` từ container ứng dụng nếu Collector chạy trong một container khác; `localhost` trỏ về chính container ứng dụng.

## 12. Triển khai trong Kubernetes

Trong Kubernetes, `service.name` nên giữ ổn định theo workload, còn `service.instance.id` nên phân biệt pod hoặc process. Có thể đưa Pod UID vào environment bằng Downward API:

```yaml
env:
  - name: POD_UID
    valueFrom:
      fieldRef:
        fieldPath: metadata.uid
  - name: OTEL_SERVICE_NAME
    value: checkout-api
  - name: OTEL_RESOURCE_ATTRIBUTES
    value: service.namespace=commerce,service.version=2.4.1,deployment.environment.name=production,service.instance.id=$(POD_UID)
  - name: OTEL_EXPORTER_OTLP_ENDPOINT
    value: http://otel-collector.observability.svc:4317
  - name: OTEL_EXPORTER_OTLP_PROTOCOL
    value: grpc
```

Kubernetes mở rộng `$(POD_UID)` trong giá trị của biến được khai báo sau `POD_UID`, vì vậy Pod UID trở thành `service.instance.id`. Không dùng Pod name làm `service.name`; Pod UID chỉ phân biệt instance.

Nếu dùng Kubernetes resource detection, kiểm tra Collector hoặc agent có nhận diện namespace, pod, node và container đúng hay không. Tránh thêm cùng một Resource attribute bằng nhiều detector với giá trị khác nhau. Service name vẫn nên được đặt rõ ràng thay vì suy ra từ pod name.

## 13. Dùng Resource detection mà không làm sai service identity

Resource detector có thể bổ sung thông tin từ process, host, container, Kubernetes hoặc cloud platform. Các thuộc tính này giúp phân tích vị trí chạy của instance. Tuy nhiên, chúng không thay thế `service.name`.

Ví dụ một Resource có thể chứa:

```text
service.name = checkout-api
service.namespace = commerce
service.version = 2.4.1
deployment.environment.name = production
service.instance.id = 7b3a...pod-uid
k8s.namespace.name = commerce-prod
k8s.pod.name = checkout-api-6d9f7c8d7b-abcde
```

Hai pod của cùng `checkout-api` có cùng `service.name` nhưng khác `service.instance.id` và `k8s.pod.name`. Backend có thể tổng hợp ở cấp service hoặc drill down tới từng instance.

Nếu nhiều detector ghi cùng key, cần hiểu thứ tự và cơ chế merge Resource của SDK/Agent. Không dựa vào thứ tự ngẫu nhiên để chọn giá trị đúng; cấu hình nguồn authoritative cho các key quan trọng.

## 14. Thêm custom spans và metrics cùng Resource của Agent

Khi Java Agent đã khởi tạo OpenTelemetry SDK, mã ứng dụng có thể dùng OpenTelemetry API để tạo spans hoặc metrics bổ sung. Hãy lấy global instance do agent cung cấp thay vì tự tạo một SDK độc lập:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class CheckoutService {
    private final Tracer tracer = GlobalOpenTelemetry.getTracer(
            "com.example.checkout", "2.4.1");

    public void submit(CheckoutCommand command) {
        Span span = tracer.spanBuilder("checkout.submit").startSpan();
        try (Scope scope = span.makeCurrent()) {
            validate(command);
            reserveInventory(command);
        } finally {
            span.end();
        }
    }
}
```

Custom span được tạo qua API toàn cục có thể dùng cùng SDK, Resource và exporter mà agent đã cấu hình. Tên scope mô tả thư viện hoặc component tạo instrumentation; `service.name` vẫn đến từ Resource của tiến trình.

Không tạo `OpenTelemetrySdk` thứ hai rồi đăng ký global nếu agent đã sở hữu global instance. Hai SDK độc lập có thể tạo Resource, sampler, exporter và pipeline khác nhau, làm telemetry bị chia nguồn hoặc gửi trùng.

## 15. Tránh cấu hình trùng và export trùng

Một tiến trình có thể vô tình chạy nhiều agent hoặc nhiều SDK/exporter. Các trường hợp cần kiểm tra:

- Java Agent được thêm cả trong image entrypoint và `JAVA_TOOL_OPTIONS`.
- Một agent được nạp hai lần qua hai startup script.
- Ứng dụng tự khởi tạo SDK riêng trong khi agent đã khởi tạo SDK toàn cục.
- Agent export OTLP tới Collector, trong khi một SDK khác cũng export cùng spans/metrics tới cùng backend.
- Micrometer/Actuator và OpenTelemetry cùng ghi một metric có cùng ý nghĩa.
- Logging appender và Logs API cùng export một log event.

Chọn một cơ chế sở hữu SDK/export pipeline cho mỗi tiến trình. Nếu dùng Java Agent, để agent quản lý SDK và dùng OpenTelemetry API cho custom instrumentation. Chỉ thêm SDK độc lập khi kiến trúc có lý do rõ ràng, đã xác định Resource, scope, sampling và export path riêng.

## 16. Debug cấu hình agent và export

Khi telemetry không xuất hiện, kiểm tra theo thứ tự:

1. JVM có thực sự nạp JAR qua `-javaagent` không?
2. Agent version có tương thích với Java runtime và framework không?
3. `OTEL_SERVICE_NAME` có được nhận không; Resource có `service.name` đúng không?
4. Exporter của tín hiệu cần kiểm tra có được bật không?
5. Protocol có khớp receiver của Collector không?
6. Hostname, port, DNS, network policy và firewall có cho phép kết nối không?
7. Với HTTP/protobuf, endpoint chung hay endpoint theo tín hiệu có path đúng không?
8. TLS certificate, trust store và authorization headers có hợp lệ không?
9. Collector có nhận được dữ liệu và pipeline tín hiệu đó có exporter hoạt động không?
10. Backend có lọc theo service name, environment hoặc Resource attributes khác không?

Có thể bật debug log của Java Agent trong môi trường thử nghiệm để quan sát agent startup và cấu hình đã nạp. Ví dụ:

```bash
OTEL_JAVAAGENT_DEBUG=true
```

Hoặc dùng system property tương ứng nếu phiên bản agent hỗ trợ. Debug output có thể chứa thông tin cấu hình nội bộ; không bật lâu dài trong production và không chia sẻ log có token hoặc secret.

## 17. Các lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Backend hiện `unknown_service` | Thiếu `OTEL_SERVICE_NAME` hoặc Resource service name | Đặt service name ổn định |
| Mỗi pod xuất hiện như một service khác | Dùng pod name làm `service.name` | Giữ service name logic, chuyển pod identity sang `service.instance.id` |
| Agent không hoạt động | Thiếu `-javaagent`, sai path hoặc agent không tương thích | Kiểm tra startup command và JAR |
| Không kết nối Collector | Sai DNS/port hoặc protocol | Đối chiếu endpoint và receiver gRPC/HTTP |
| HTTP exporter trả 404 | Sai path hoặc dùng endpoint chung/per-signal không đúng semantics | Kiểm tra `/v1/traces`, `/v1/metrics`, `/v1/logs` |
| Chỉ traces xuất hiện | Metrics/logs exporter hoặc integration chưa bật | Kiểm tra từng tín hiệu và logging bridge |
| Dữ liệu bị nhân đôi | Hai agent, SDK hoặc export path cùng hoạt động | Chọn một pipeline sở hữu và loại cấu hình dư |
| TLS handshake thất bại | CA không tin cậy hoặc hostname certificate không khớp | Cấu hình trust chain và endpoint đúng |
| Collector nhận nhưng backend không có dữ liệu | Pipeline thiếu exporter, exporter lỗi hoặc query lọc sai | Kiểm tra Collector telemetry và backend labels |

## 18. Checklist trước khi đưa Java Agent vào production

- Pin phiên bản Java Agent và quản lý JAR trong quy trình build/deploy.
- JVM nạp đúng một agent qua `-javaagent`.
- `service.name` ổn định theo dịch vụ logic.
- `service.namespace`, `service.version`, `deployment.environment.name` được quản lý thống nhất.
- `service.instance.id` phân biệt từng instance, không thay thế `service.name`.
- OTLP protocol khớp receiver của Collector.
- Endpoint chung và endpoint theo tín hiệu được cấu hình đúng semantics.
- Exporter traces, metrics và logs được bật theo nhu cầu thực tế.
- Headers, TLS và credential được quản lý bằng secret mechanism.
- Resource detection không ghi đè các identity attributes quan trọng.
- Custom instrumentation dùng global OpenTelemetry do agent cung cấp.
- Không có SDK, agent hoặc exporter thứ hai gửi trùng dữ liệu.
- Collector có pipeline cho từng tín hiệu và backend đích phù hợp.
- Debug mode chỉ bật có kiểm soát trong môi trường cần chẩn đoán.
- Kiểm tra Resource và service identity tại backend sau triển khai.

Với `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, Java Agent cung cấp instrumentation tự động và một SDK được cấu hình ở cấp tiến trình. `service.name` cùng Resource attributes xác định telemetry thuộc dịch vụ nào; OTLP protocol, endpoint, exporter và Collector pipeline quyết định dữ liệu đi đâu. Khi identity ổn định và mỗi tín hiệu có một export path rõ ràng, traces, metrics và logs có thể được liên kết, phân nhóm và điều tra nhất quán giữa các dịch vụ Java/Spring Boot.
