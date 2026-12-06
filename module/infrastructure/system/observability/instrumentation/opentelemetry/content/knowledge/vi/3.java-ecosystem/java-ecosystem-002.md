# Gắn đo lường tự động bằng Java agent

OpenTelemetry Java agent giúp ứng dụng Java phát traces, metrics và logs mà không cần sửa mã nguồn ở từng điểm gọi. Agent được nạp vào JVM khi khởi động, tự động instrument các framework và thư viện được hỗ trợ, tạo telemetry theo các quy ước chung rồi chuyển dữ liệu qua OpenTelemetry SDK và exporter. Với ứng dụng Java/Spring Boot, cách này tạo nhanh bức tranh về request HTTP, truy vấn cơ sở dữ liệu, lời gọi HTTP ra ngoài và các thao tác messaging.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, Java agent là lớp thu thập tự động cho các ranh giới kỹ thuật. Nhóm phát triển vẫn cần bổ sung instrumentation thủ công cho những bước nghiệp vụ mà agent không thể hiểu, đồng thời cấu hình Resource, propagation, sampling và Collector để telemetry có thể được phân tích xuyên dịch vụ.

## 1. Java agent giải quyết vấn đề gì?

Một ứng dụng Spring Boot thường đi qua nhiều thư viện trước khi hoàn thành một request: web server, framework MVC, HTTP client, JDBC driver, message broker client và các thư viện nội bộ. Nếu tự thêm mã đo lường vào từng nơi, nhóm phát triển phải duy trì nhiều thay đổi, dễ bỏ sót khi nâng cấp thư viện và có nguy cơ dùng tên thuộc tính không thống nhất.

Java agent tự động hóa phần lớn instrumentation ở các ranh giới phổ biến. Khi được nạp vào JVM, agent quan sát quá trình nạp lớp và áp dụng các phép biến đổi bytecode để gắn hành vi quan sát vào những thư viện đã được hỗ trợ. Ứng dụng tiếp tục chạy logic nghiệp vụ hiện có; instrumentation tạo span, ghi thuộc tính, đo thời gian và truyền context theo cấu hình.

Các lợi ích chính:

- Có trace cho request đến và các thao tác phụ thuộc mà không phải sửa từng controller hoặc repository.
- Tạo span client/server với quan hệ cha-con khi context được truyền đúng.
- Thu thập một số metrics runtime hoặc metrics từ instrumentation được hỗ trợ.
- Kết nối log với trace context khi agent và logging framework có integration tương ứng.
- Chuẩn hóa dữ liệu theo OpenTelemetry API, SDK và semantic conventions.
- Giảm công sức triển khai ban đầu và tạo cơ sở để bổ sung custom instrumentation sau đó.

Java agent không tự động hiểu ý nghĩa mọi hàm nghiệp vụ. Nó có thể biết một request đã gọi JDBC, nhưng không thể tự suy luận truy vấn đó thuộc bước “tính phí giao hàng” hay “xác nhận đơn hàng”. Những ranh giới nghiệp vụ quan trọng vẫn cần được nhóm phát triển đặt tên và đo lường.

## 2. Agent hoạt động trong JVM như thế nào?

Java agent sử dụng cơ chế instrumentation của JVM, thường được nạp bằng tùy chọn `-javaagent`. Agent khởi tạo trước khi phương thức `main` của ứng dụng chạy, cài đặt các transformer và chuẩn bị runtime OpenTelemetry. Khi JVM nạp những lớp thuộc thư viện được hỗ trợ, transformer có thể sửa bytecode để thêm lời gọi instrumentation.

Luồng khái quát:

```mermaid
flowchart TD
    A[JVM khởi động] --> B[Nạp OpenTelemetry Java agent]
    B --> C[Khởi tạo agent và SDK]
    C --> D[Đăng ký bytecode transformer]
    D --> E[Spring Boot nạp framework và thư viện]
    E --> F[Instrument các lớp được hỗ trợ]
    F --> G[Ứng dụng xử lý request]
    G --> H[Tạo spans, metrics và log context]
    H --> I[SDK processors và readers]
    I --> J[OTLP exporter]
    J --> K[OpenTelemetry Collector]
```

Các thành phần có vai trò khác nhau:

| Thành phần | Trách nhiệm |
| --- | --- |
| Java agent bootstrap | Được JVM nạp sớm, khởi tạo môi trường instrumentation |
| Instrumentation modules | Nhận diện thư viện/framework và gắn logic tạo telemetry |
| OpenTelemetry API | Cung cấp hợp đồng tạo span, metric và context |
| OpenTelemetry SDK | Quản lý Resource, sampling, processor, reader và exporter |
| Exporter | Chuyển dữ liệu ra khỏi tiến trình, thường bằng OTLP |
| Collector | Tiếp nhận, xử lý và định tuyến telemetry đến backend |

Agent thường đóng gói sẵn SDK và nhiều instrumentation module để ứng dụng không phải tự lắp từng thành phần. Các module chỉ hoạt động khi phiên bản thư viện trong ứng dụng nằm trong phạm vi tương thích. Một dependency không được hỗ trợ hoặc có cách triển khai khác biệt có thể không tạo telemetry dù agent đã nạp thành công.

Cần phân biệt **agent đã khởi động** với **instrumentation đã tạo dữ liệu**. JVM có thể nạp agent thành công nhưng không có span mong đợi nếu thư viện chưa được hỗ trợ, instrumentation bị tắt, request chưa đi qua thành phần được instrument hoặc exporter không gửi được dữ liệu.

## 3. Nạp Java agent vào ứng dụng

### 3.1 Chuẩn bị file agent

Tải bản phát hành OpenTelemetry Java agent từ nguồn phát hành chính thức của dự án, kiểm tra tính toàn vẹn của artifact theo quy trình quản lý phần mềm của tổ chức và ghim phiên bản cụ thể. Không nên tải một bản mới nhất không cố định trong mỗi lần khởi động production vì cùng một image có thể chạy với instrumentation khác nhau giữa các lần triển khai.

Ví dụ, đặt file agent tại:

```text
/opt/otel/opentelemetry-javaagent.jar
```

Agent cần tương thích với phiên bản Java runtime của ứng dụng. Trước khi nâng cấp, kiểm tra yêu cầu Java, thay đổi instrumentation, cấu hình đã loại bỏ và các thư viện được hỗ trợ trong release notes của phiên bản mục tiêu.

### 3.2 Thêm tùy chọn -javaagent

Với ứng dụng đóng gói thành executable JAR:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar /app/order-service.jar
```

Tùy chọn `-javaagent` là tham số của JVM, vì vậy phải đặt trước `-jar` và tên file JAR ứng dụng. Nếu đặt sau tên JAR, chuỗi đó có thể bị truyền cho ứng dụng như đối số chương trình thay vì được JVM xử lý.

Có thể đặt cấu hình JVM bằng system property:

```bash
java \
  -Dotel.service.name=order-service \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4318 \
  -Dotel.exporter.otlp.protocol=http/protobuf \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar /app/order-service.jar
```

Trong môi trường container hoặc orchestration, cấu hình qua biến môi trường thường thuận tiện hơn vì cùng một image có thể được triển khai ở nhiều môi trường với endpoint và Resource khác nhau.

### 3.3 Cấu hình qua biến môi trường

Ví dụ gửi telemetry qua OTLP/HTTP đến Collector:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.0,deployment.environment.name=staging
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

Ý nghĩa của các thiết lập:

| Biến | Ý nghĩa |
| --- | --- |
| `OTEL_SERVICE_NAME` | Tên logic của dịch vụ |
| `OTEL_RESOURCE_ATTRIBUTES` | Thuộc tính Resource bổ sung như phiên bản và môi trường |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | Endpoint OTLP đích |
| `OTEL_EXPORTER_OTLP_PROTOCOL` | Giao thức truyền, ví dụ `grpc` hoặc `http/protobuf` |
| `OTEL_TRACES_EXPORTER` | Exporter cho traces |
| `OTEL_METRICS_EXPORTER` | Exporter cho metrics |
| `OTEL_LOGS_EXPORTER` | Exporter cho logs |
| `OTEL_TRACES_SAMPLER` | Chính sách sampling traces |
| `OTEL_TRACES_SAMPLER_ARG` | Tham số cho sampler, ở đây là tỷ lệ 0,10 |

Cần cấu hình endpoint và protocol tương thích với receiver của Collector. Ví dụ trên dùng cổng OTLP/HTTP phổ biến là 4318. Nếu dùng OTLP/gRPC, cấu hình protocol và cổng tương ứng, thường là 4317. Endpoint có thể được ghi đè theo từng tín hiệu bằng các biến cấu hình riêng khi kiến trúc yêu cầu.

Các biến trên là ví dụ cấu hình. Hãy kiểm tra phiên bản agent đang dùng để xác nhận tùy chọn được hỗ trợ và giá trị mặc định. Không nên dựa vào mặc định ngầm khi triển khai qua nhiều môi trường.

## 4. Chọn phạm vi instrumentation

Java agent hỗ trợ nhiều framework và thư viện thông dụng, nhưng phạm vi chính xác phụ thuộc phiên bản agent và phiên bản dependency. Một ứng dụng Spring Boot có thể nhận telemetry tự động từ một số nhóm sau:

| Nhóm thư viện | Dữ liệu có thể thu thập |
| --- | --- |
| Servlet container và Spring Web MVC | Span server cho request HTTP, route, method và trạng thái |
| Spring WebFlux và reactive stack | Context và span cho luồng xử lý reactive được hỗ trợ |
| HTTP client | Span client, đích gọi, thời gian và kết quả request |
| JDBC và thư viện database | Span truy vấn, hệ quản trị và thông tin thao tác được phép |
| Kafka và messaging client | Span producer/consumer, metadata và propagation |
| Executor và các cơ chế bất đồng bộ được hỗ trợ | Truyền context qua một số ranh giới tác vụ |
| JVM runtime | Metrics về bộ nhớ, luồng, garbage collection và runtime tùy integration |
| Logging framework | Liên kết log record với trace context khi integration phù hợp được bật |

Bảng này mô tả nhóm tích hợp thường gặp, không phải cam kết rằng mọi phiên bản của mọi thư viện đều được hỗ trợ. Cần kiểm tra danh sách instrumentation và compatibility của bản agent cụ thể.

### 4.1 Bật hoặc tắt instrumentation

Một số instrumentation có thể được bật hoặc tắt độc lập bằng system property. Ví dụ, để tắt instrumentation JDBC:

```bash
java \
  -Dotel.instrumentation.jdbc.enabled=false \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar /app/order-service.jar
```

Tên property phải khớp với instrumentation được agent hỗ trợ. Quy tắc ánh xạ biến môi trường thường chuyển tên property sang dạng chữ hoa, phân tách bằng dấu gạch dưới; hãy kiểm tra tài liệu cấu hình của phiên bản đang chạy trước khi áp dụng trong manifest.

Tắt instrumentation có thể hữu ích khi:

- Một thư viện tạo span trùng với instrumentation tùy chỉnh.
- Một integration gây overhead không cần thiết.
- Dữ liệu do instrumentation tạo ra không phù hợp chính sách bảo mật.
- Nhóm cần khoanh vùng nguyên nhân khi một thư viện xung đột với agent.

Không nên tắt hàng loạt instrumentation chỉ để giảm số span mà chưa xác định dữ liệu nào thực sự có ích. Trước tiên hãy kiểm tra sampling, attributes, cardinality và pipeline xử lý.

### 4.2 Kiểm soát span và thuộc tính

Instrumentation tự động có thể tạo nhiều span cho một request. Cần xem xét:

- Span nào đại diện cho ranh giới dịch vụ và span nào chỉ mô tả chi tiết nội bộ.
- Các thuộc tính có tuân thủ semantic conventions hay không.
- URL, câu lệnh truy vấn và thông tin lỗi có thể chứa dữ liệu nhạy cảm hay không.
- Các thuộc tính có giá trị thay đổi liên tục có làm tăng cardinality của metrics hay không.
- Các span có tên ổn định, dễ nhóm và dễ so sánh qua các phiên bản hay không.

Không đưa ID người dùng, ID request hoặc ID đơn hàng vào nhãn metric nếu chúng tạo ra số lượng giá trị không giới hạn. Những định danh này có thể phù hợp trong span hoặc log đã được kiểm soát, tùy chính sách dữ liệu.

## 5. Context propagation trong ứng dụng Java

Một lợi ích lớn của Java agent là tự động truyền trace context qua nhiều framework và thư viện được hỗ trợ. Khi request đến Spring Boot, instrumentation có thể trích xuất context từ header, tạo span server và đặt span vào context hiện hành. Khi ứng dụng gọi HTTP client hoặc gửi message, instrumentation tương ứng có thể inject context vào request hoặc metadata.

Luồng ví dụ:

```mermaid
sequenceDiagram
    participant Client
    participant Gateway
    participant Order as Order Service
    participant DB as Database
    participant Payment as Payment Service
    Client->>Gateway: HTTP request + traceparent
    Gateway->>Order: Forward trace context
    Order->>DB: JDBC operation
    DB-->>Order: Result
    Order->>Payment: HTTP request + trace context
    Payment-->>Order: Payment result
    Order-->>Client: HTTP response
```

Các span được tạo ở nhiều dịch vụ có thể cùng thuộc một trace khi propagation hoạt động đúng. W3C Trace Context thường dùng header `traceparent`; W3C Baggage có thể mang thêm các cặp key-value xuyên dịch vụ.

Tuy nhiên, không phải mọi ranh giới bất đồng bộ đều tự động giữ context. Khi ứng dụng sử dụng executor tùy chỉnh, callback, scheduler hoặc message framework chưa được hỗ trợ, cần kiểm tra context có được capture và restore đúng hay không. Nếu span con trở thành root span ngoài ý muốn, hãy kiểm tra ranh giới thread và propagation trước khi thay đổi sampler.

Baggage cần được giới hạn và làm sạch. Vì dữ liệu có thể được chuyển qua nhiều dịch vụ, không đưa token, dữ liệu cá nhân hoặc thông tin bí mật vào baggage. Không sử dụng trace context như một cơ chế xác thực hay phân quyền.

## 6. Kết hợp Java agent với instrumentation thủ công

Agent cung cấp góc nhìn kỹ thuật. Mã ứng dụng bổ sung ngữ nghĩa nghiệp vụ mà agent không thể suy ra. Hai cách này có thể kết hợp nếu dùng cùng OpenTelemetry context và tránh tạo span trùng lặp.

Ví dụ, agent đã tạo span cho HTTP server và JDBC. Ứng dụng có thể tạo một span cho bước nghiệp vụ giữ hàng:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class ReservationService {
    private final Tracer tracer;

    public ReservationService(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer(
            "com.example.inventory",
            "1.0.0"
        );
    }

    public void reserve(String sku) {
        Span span = tracer.spanBuilder("inventory.reserve")
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("inventory.sku", sku);
            // Gọi logic giữ hàng tại đây.
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR);
            throw error;
        } finally {
            span.end();
        }
    }
}
```

Ví dụ giả định ứng dụng có một đối tượng `OpenTelemetry` đã được cấu hình bởi runtime agent hoặc cơ chế khởi tạo SDK tương thích. Trong Spring Boot, nên inject đối tượng này qua cấu hình dependency thay vì tự tạo SDK mới trong từng service.

Khi span nghiệp vụ được tạo trong context của request hiện hành, nó thường trở thành span con của span hiện hành. Scope bảo đảm context được đặt trong thời gian xử lý và khôi phục sau đó. Với tác vụ bất đồng bộ, cần truyền context qua executor hoặc callback theo cách phù hợp.

Nếu agent đã tự động instrument một phương thức hoặc thư viện, không tạo thêm span thủ công bao quanh cùng thao tác chỉ để lặp lại thời gian. Span thủ công nên bổ sung tên nghiệp vụ, trạng thái và thuộc tính có giá trị chẩn đoán.

## 7. Logs và metrics khi dùng Java agent

Java agent có thể cung cấp integration cho một số logging framework và metrics runtime. Khả năng cụ thể phụ thuộc phiên bản agent, cấu hình và framework trong ứng dụng.

### 7.1 Logs có trace context

Khi logging integration hoạt động, log record có thể được gắn trace ID và span ID của context hiện hành. Nhờ đó, người vận hành có thể đi từ log lỗi đến trace liên quan. Việc này phụ thuộc logger và bridge được hỗ trợ; không nên giả định mọi log từ mọi thư viện đều được chuyển vào OpenTelemetry Logs pipeline.

Khi tích hợp log, cần kiểm tra:

- Log record có timestamp, severity và body phù hợp.
- Trace ID và span ID khớp với trace của request.
- Không có hai pipeline cùng thu thập một log gây trùng dữ liệu.
- Nội dung log không chứa credential hoặc dữ liệu nhạy cảm.
- Cấu hình exporter logs thực sự được bật nếu muốn gửi logs bằng OTLP.

### 7.2 Metrics runtime và metrics nghiệp vụ

Agent có thể thu thập một số metrics runtime của JVM hoặc metrics được tạo từ instrumentation. Metrics nghiệp vụ như số đơn hàng được xử lý, tỷ lệ thanh toán thành công hoặc số lần từ chối tồn kho thường cần được tạo bằng API hoặc được tính từ dữ liệu phù hợp.

Dùng Histogram cho phân phối thời gian xử lý, Counter cho số sự kiện tích lũy và UpDownCounter cho số lượng có thể tăng giảm. Chọn thuộc tính có cardinality giới hạn, ví dụ kênh bán hàng hoặc loại thao tác.

Không nên coi Java agent là nguồn thay thế mọi metrics nghiệp vụ. Agent quan sát các ranh giới kỹ thuật; nhóm phát triển quyết định chỉ số nào phản ánh mục tiêu và trạng thái của sản phẩm.

## 8. Gửi telemetry qua OpenTelemetry Collector

Trong môi trường thực tế, agent thường xuất telemetry đến Collector gần ứng dụng hoặc gateway tập trung. Collector có thể giới hạn bộ nhớ, gom lô, lọc dữ liệu, xử lý sampling phù hợp và định tuyến đến các backend.

Một cấu hình Collector minh họa cho OTLP/HTTP:

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

Đây là ví dụ cấu trúc rút gọn. Backend phải hỗ trợ OTLP/HTTP trên endpoint đã cấu hình. `insecure: true` chỉ phù hợp với môi trường thử nghiệm được kiểm soát; production cần TLS và xác thực phù hợp. Component và cấu hình phải tồn tại trong distribution Collector đang sử dụng.

Cần phân biệt endpoint của agent với endpoint của exporter trong Collector. Agent gửi đến receiver của Collector; Collector sau đó gửi đến backend bằng exporter riêng. Hai đường truyền có thể dùng protocol, cổng và cơ chế bảo mật khác nhau.

## 9. Triển khai trong Docker và Kubernetes

### 9.1 Docker image

Có thể đóng gói agent cùng ứng dụng trong image:

```dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app
COPY app.jar /app/app.jar
COPY opentelemetry-javaagent.jar /opt/otel/opentelemetry-javaagent.jar

ENTRYPOINT ["java", "-javaagent:/opt/otel/opentelemetry-javaagent.jar", "-jar", "/app/app.jar"]
```

Khi chạy container, truyền Resource và endpoint qua môi trường:

```bash
docker run --rm \
  -e OTEL_SERVICE_NAME=order-service \
  -e OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.0,deployment.environment.name=staging \
  -e OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318 \
  -e OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf \
  order-service:1.4.0
```

Container phải truy cập được hostname và port của Collector qua network. Không dùng `localhost` để trỏ đến Collector ở container khác, trừ khi hai tiến trình thực sự chia sẻ network namespace phù hợp.

### 9.2 Kubernetes

Trong Kubernetes, agent có thể được đưa vào image ứng dụng hoặc được mount vào container qua một cơ chế triển khai đã được kiểm soát. Pod cần có cấu hình JVM để nạp agent và biến môi trường để định danh service, môi trường, endpoint và sampling.

Các nguyên tắc triển khai:

- Dùng image hoặc artifact agent đã ghim phiên bản.
- Đặt `service.name` ổn định theo tên dịch vụ, không dùng pod name làm tên service.
- Dùng `service.instance.id` hoặc thuộc tính runtime phù hợp để phân biệt instance.
- Cấp phát CPU và bộ nhớ có tính đến overhead instrumentation.
- Bảo đảm DNS, network policy và TLS cho đường truyền đến Collector.
- Theo dõi log khởi động, exporter queue và lỗi gửi dữ liệu.
- Kiểm tra rollout sau khi nâng agent vì thay đổi instrumentation có thể ảnh hưởng span và thuộc tính.

Nếu dùng OpenTelemetry Operator hoặc cơ chế auto-instrumentation của nền tảng, cần xác định rõ ai chịu trách nhiệm mount agent và ai quản lý cấu hình. Không để cùng một pod bị gắn agent nhiều lần qua nhiều cơ chế triển khai.

## 10. Sampling, hiệu năng và tài nguyên

Instrumentation tạo thêm công việc trong JVM: transformer khi nạp lớp, tạo span, ghi attributes, xử lý context, gom lô và xuất dữ liệu. Chi phí thực tế phụ thuộc tải, số lượng instrumentation hoạt động, kích thước telemetry, sampling và khả năng của Collector.

### 10.1 Sampling

Head sampling quyết định sớm khi span được tạo. Cấu hình parent-based giúp span con tuân theo quyết định của span cha. Ví dụ:

```bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

Tỷ lệ 10% chỉ là ví dụ. Dịch vụ có tải cao có thể cần sampling thấp hơn để kiểm soát chi phí; hệ thống cần điều tra lỗi hiếm có thể cần chính sách giữ lại trace lỗi. Nếu dùng tail sampling tại Collector, cần đảm bảo các span cùng trace được định tuyến đến cùng nơi xử lý để quyết định có đủ dữ liệu.

Sampling không đồng nghĩa với lọc dữ liệu nhạy cảm. Những thuộc tính không được phép thu thập phải được loại bỏ hoặc che trước khi rời khỏi tiến trình hay tại một ranh giới kiểm soát đáng tin cậy.

### 10.2 Quản lý overhead

Các biện pháp giảm overhead:

- Chỉ bật instrumentation cần thiết và được hỗ trợ.
- Chọn sampling phù hợp với lưu lượng và mục tiêu điều tra.
- Giảm attributes dư thừa và payload lớn.
- Dùng batch exporter và Collector để giảm số lần gửi.
- Theo dõi queue, memory limiter, retry và lỗi exporter.
- Benchmark với tải gần production trước khi triển khai rộng.
- Đo CPU, heap, latency và throughput trước/sau khi bật agent.

Không nên tối ưu bằng cách tắt instrumentation một cách mù quáng. Hãy xác định span hoặc attribute nào tạo chi phí, sau đó điều chỉnh ở đúng lớp.

## 11. Bảo mật và quyền riêng tư

Agent chạy trong tiến trình ứng dụng và có thể quan sát dữ liệu tại các điểm gọi thư viện. Vì vậy, việc bật instrumentation cần được xem là một phần của thiết kế bảo mật.

- Không ghi access token, mật khẩu, cookie, session secret hoặc khóa bí mật vào attributes, baggage hay logs.
- Xem xét khả năng URL, câu lệnh SQL hoặc exception message chứa dữ liệu cá nhân.
- Giới hạn quyền đọc cấu hình và file agent.
- Lưu credential của exporter trong secret manager hoặc cơ chế secret của nền tảng, không hardcode trong image.
- Dùng TLS và xác thực cho đường truyền telemetry qua mạng không tin cậy.
- Áp dụng lọc hoặc che dữ liệu tại nguồn hoặc Collector theo chính sách tổ chức.
- Kiểm soát quyền truy cập backend và thời gian lưu trữ telemetry.

Không nên giả định rằng dữ liệu được tạo bởi instrumentation tự động luôn an toàn để lưu. Trước khi bật một integration, hãy xác định thuộc tính nào được phát ra và ai có quyền truy cập dữ liệu đó.

## 12. Xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| JVM không khởi động sau khi thêm agent | Sai đường dẫn JAR, agent không tương thích Java hoặc lỗi khởi tạo | Kiểm tra file, phiên bản Java, log khởi động và compatibility |
| Agent được nạp nhưng không có span | Chưa có request, framework không được hỗ trợ hoặc instrumentation bị tắt | Tạo request thử, kiểm tra instrumentation tương ứng và cấu hình enable |
| Có span server nhưng thiếu span database | JDBC driver hoặc thư viện truy cập dữ liệu chưa được hỗ trợ, hoặc thao tác không đi qua integration | Kiểm tra dependency và phạm vi instrumentation |
| Trace bị chia thành nhiều trace | Context propagation mất ở HTTP, messaging hoặc tác vụ bất đồng bộ | Kiểm tra header, metadata và executor/context bridge |
| Span trùng lặp | Agent và starter hoặc instrumentation thủ công cùng đo một thao tác | Xác định SDK owner và tắt đúng instrumentation bị chồng lặp |
| Không thấy dữ liệu ở backend | Sai endpoint, protocol, port, TLS hoặc Collector pipeline | Kiểm tra log exporter, receiver và kết nối mạng |
| Metric tăng cardinality | Attribute có quá nhiều giá trị khác nhau | Loại ID động khỏi metric dimensions, dùng span/log cho điều tra chi tiết |
| Log không có trace ID | Logging integration chưa bật hoặc log chạy ngoài context hiện hành | Kiểm tra framework, bridge và context propagation |
| Mất telemetry lúc shutdown | Hàng đợi chưa flush hoặc tiến trình bị dừng quá nhanh | Cho phép shutdown grace period và kiểm tra flush timeout |

Khi cần chẩn đoán agent, có thể bật chế độ debug tạm thời bằng property tương ứng của agent, ví dụ `-Dotel.javaagent.debug=true`, rồi đọc log khởi động để biết instrumentation nào được nạp hoặc bị bỏ qua. Debug có thể tạo nhiều log và để lộ chi tiết môi trường; chỉ bật trong thời gian điều tra có kiểm soát và tắt sau khi hoàn tất.

Thứ tự kiểm tra nên đi từ JVM đến backend:

1. Xác nhận JVM nhận đúng tham số `-javaagent`.
2. Kiểm tra log agent khởi động và phiên bản runtime.
3. Tạo một request đi qua framework được hỗ trợ.
4. Kiểm tra span và Resource trong dữ liệu nhận được.
5. Kiểm tra exporter của agent và kết nối đến Collector.
6. Kiểm tra receiver, processor, exporter và backend.
7. Kiểm tra propagation nếu trace bị đứt giữa các dịch vụ.

## 13. Nâng cấp và quản lý vòng đời agent

Java agent là thành phần chạy trong cùng tiến trình với ứng dụng. Nâng phiên bản có thể thay đổi bytecode instrumentation, thuộc tính, tên span, cách truyền context hoặc mức độ hỗ trợ của framework. Vì vậy, quản lý agent cần đi cùng quy trình nâng cấp dependency của ứng dụng.

Quy trình đề xuất:

- Ghim phiên bản agent trong build hoặc image.
- Đọc release notes và compatibility matrix trước khi nâng cấp.
- Chạy kiểm thử tích hợp với các luồng HTTP, database, messaging và async quan trọng.
- So sánh số lượng span, tên span, Resource và attributes trước/sau nâng cấp.
- Benchmark overhead với tải đại diện.
- Triển khai theo từng môi trường hoặc từng nhóm instance.
- Theo dõi lỗi exporter, queue, latency và thay đổi cardinality sau rollout.
- Có khả năng rollback về agent version đã biết ổn định.

Không nên cập nhật agent âm thầm bằng cách tải phiên bản mới mỗi khi container khởi động. Việc ghim phiên bản giúp kết quả telemetry có thể tái lập và hỗ trợ điều tra khi có thay đổi bất thường.

## 14. Khi nào nên dùng Java agent, starter hoặc API thủ công?

| Phương án | Phù hợp khi | Cần lưu ý |
| --- | --- | --- |
| Java agent | Muốn instrument tự động nhiều thư viện mà ít thay đổi mã nguồn | Phải quản lý tương thích, cấu hình JVM và overhead |
| Spring Boot starter | Muốn tích hợp OpenTelemetry theo cơ chế cấu hình và vòng đời Spring | Cần quản lý dependency, cấu hình SDK và phạm vi auto-configuration |
| API thủ công | Cần biểu diễn nghiệp vụ riêng hoặc thư viện chưa có instrumentation | Cần quản lý span lifecycle, context và attributes |

Chọn một cách nhất quán để quản lý SDK và cấu hình exporter. Có thể kết hợp agent với API thủ công để bổ sung span nghiệp vụ, nhưng cần tránh khởi tạo nhiều SDK độc lập hoặc tạo instrumentation trùng. Nếu dùng starter cùng agent, hãy kiểm tra rõ cách chúng phối hợp ở đúng phiên bản và xác định thành phần nào sở hữu cấu hình SDK.

## 15. Checklist trước khi đưa Java agent vào production

- [ ] Chọn phiên bản agent tương thích với Java runtime và framework.
- [ ] Ghim artifact agent và xác minh tính toàn vẹn của file.
- [ ] Nạp agent bằng `-javaagent` trước `-jar`.
- [ ] Đặt `service.name`, `service.version`, instance và môi trường nhất quán.
- [ ] Cấu hình OTLP endpoint, protocol, TLS và xác thực.
- [ ] Kiểm tra instrumentation cho HTTP server, HTTP client, JDBC và messaging thực tế của ứng dụng.
- [ ] Xác nhận trace context đi qua các dịch vụ và tác vụ bất đồng bộ.
- [ ] Bổ sung span nghiệp vụ ở những bước agent không thể nhận diện.
- [ ] Kiểm soát attributes, baggage, log body và dữ liệu nhạy cảm.
- [ ] Chọn sampler và giới hạn cardinality phù hợp.
- [ ] Đo CPU, memory, latency và throughput trước/sau khi bật agent.
- [ ] Kiểm tra shutdown flush, Collector queue và khả năng phục hồi khi backend gián đoạn.
- [ ] Có kế hoạch nâng cấp và rollback agent.

Java agent là cách nhanh để đưa khả năng quan sát vào ứng dụng Java/Spring Boot vì nó instrument các ranh giới kỹ thuật ngay trong JVM. Khi được ghép với Resource nhất quán, propagation đúng, sampling có chủ đích, custom spans cho nghiệp vụ và Collector được vận hành tốt, agent tạo nền tảng để theo dõi một request xuyên nhiều dịch vụ và chẩn đoán vấn đề từ dữ liệu traces, metrics và logs.
