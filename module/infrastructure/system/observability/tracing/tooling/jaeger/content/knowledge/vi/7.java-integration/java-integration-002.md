# Gắn Java agent và cấu hình xuất trace qua OTLP

OpenTelemetry Java Agent cho phép đưa tracing vào nhiều ứng dụng Java mà không phải sửa từng lời gọi HTTP, JDBC hay framework trong mã nguồn. Agent được nạp vào JVM bằng tùy chọn `-javaagent`, tự động instrument các thư viện được hỗ trợ, tạo span và gửi trace theo OpenTelemetry Protocol (OTLP). Jaeger v2 tiếp nhận dữ liệu OTLP qua receiver dựa trên OpenTelemetry Collector, sau đó xử lý và lưu trace theo pipeline đã cấu hình.

Để tích hợp ổn định, cần chọn phiên bản Java Agent phù hợp với JVM và framework, khai báo danh tính dịch vụ bằng Resource attributes, cấu hình đúng endpoint và giao thức OTLP, rồi kiểm tra toàn bộ đường đi từ ứng dụng đến Jaeger UI. Bài viết tập trung vào cấu hình Java Agent và xuất trace qua OTLP trong môi trường máy chủ, container và Kubernetes.

## 1. Java Agent hoạt động như thế nào?

OpenTelemetry Java Agent là một Java agent được nạp lúc JVM khởi động. Nó sử dụng cơ chế instrumentation của Java để tích hợp với các thư viện và framework phổ biến, ví dụ HTTP server/client, JDBC, messaging và một số framework ứng dụng. Khi ứng dụng gọi các API được hỗ trợ, agent tạo span, truyền trace context giữa các thành phần và export telemetry mà không yêu cầu thay đổi mã nghiệp vụ.

Luồng dữ liệu cơ bản:

```mermaid
flowchart LR
    A["Ứng dụng Java"] --> B["OpenTelemetry Java Agent"]
    B --> C["Instrumentation<br/>HTTP, JDBC, framework"]
    C --> D["OpenTelemetry SDK<br/>Span và Resource"]
    D --> E["OTLP exporter"]
    E -->|"gRPC hoặc HTTP"| F["Jaeger v2 OTLP receiver"]
    F --> G["Collector pipeline"]
    G --> H["Storage"]
    H --> I["Jaeger Query / UI"]
```

Java Agent bao gồm SDK và các instrumentation tích hợp. Mặc định, agent có thể tạo span cho request vào ứng dụng, lời gọi HTTP ra ngoài, truy vấn JDBC và các thao tác được thư viện hỗ trợ. Trace context thường được truyền qua các header theo W3C Trace Context để các dịch vụ khác nhau có thể nối span thành cùng một trace.

Agent không cần một Jaeger exporter riêng để gửi trace. Nó dùng OTLP exporter; Jaeger v2 nhận OTLP ở đầu vào. Cách tích hợp này giữ ứng dụng độc lập với backend: nếu sau này đổi Collector hoặc backend, có thể điều chỉnh endpoint và pipeline mà không phải thay instrumentation trong mã nguồn.

Tự động instrument có giới hạn. Thư viện không được hỗ trợ, phiên bản framework không tương thích hoặc thao tác nội bộ của ứng dụng có thể không tạo span như mong muốn. Khi cần quan sát logic nghiệp vụ cụ thể, có thể bổ sung instrumentation thủ công bằng OpenTelemetry API.

## 2. Chuẩn bị Java Agent và kiểm tra tương thích

Tải artifact Java Agent từ bản phát hành OpenTelemetry Java Instrumentation chính thức và đưa file JAR vào vị trí mà tiến trình JVM có quyền đọc. Trong triển khai production, nên pin phiên bản cụ thể và kiểm tra checksum hoặc nguồn artifact theo quy trình quản lý phần mềm của tổ chức. Tránh tự động tải bản mới nhất trong mỗi lần khởi động vì hành vi instrumentation có thể thay đổi giữa các phiên bản.

Ví dụ đường dẫn trong máy chủ:

```text
/opt/otel/opentelemetry-javaagent.jar
```

Trước khi triển khai, kiểm tra:

- Phiên bản Java/JVM được agent hỗ trợ.
- Framework, server và thư viện quan trọng có instrumentation tương ứng.
- Phiên bản agent được kiểm thử với phiên bản ứng dụng và các dependency đang dùng.
- Cấu hình exporter và giao thức OTLP được hỗ trợ bởi SDK đi kèm agent.
- Quy định bảo mật và chính sách cập nhật artifact trong môi trường production.

Agent được nạp vào JVM khi khởi động. Không thể thêm `-javaagent` vào một JVM đã chạy rồi kỳ vọng instrumentation tự động xuất hiện. Muốn bật hoặc thay đổi agent, cần khởi động lại tiến trình Java với tham số phù hợp. Khi chạy nhiều ứng dụng trên cùng máy, mỗi tiến trình có thể dùng cấu hình agent riêng.

Không nên gắn nhiều agent instrumentation cùng thực hiện một chức năng mà chưa kiểm tra khả năng tương thích. Một agent khác cũng có thể sửa bytecode hoặc can thiệp class loading; thứ tự và tương tác giữa các agent có thể gây xung đột. Hãy thử nghiệm trên môi trường staging, theo dõi log khởi tạo và xác nhận span được tạo đúng trước khi triển khai diện rộng.

## 3. Cấu hình cơ bản bằng biến môi trường

Java Agent đọc cấu hình từ system properties hoặc biến môi trường theo quy ước OpenTelemetry. Những biến quan trọng để gửi trace tới Jaeger v2 gồm:

| Biến | Mục đích | Ví dụ |
|---|---|---|
| `OTEL_SERVICE_NAME` | Tên logic của dịch vụ | `checkout` |
| `OTEL_RESOURCE_ATTRIBUTES` | Thuộc tính Resource bổ sung | `service.namespace=commerce,service.version=2.4.0,deployment.environment.name=production` |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | Endpoint OTLP gốc dùng chung | `http://jaeger-v2.observability.svc:4317` |
| `OTEL_EXPORTER_OTLP_PROTOCOL` | Giao thức exporter | `grpc` |
| `OTEL_TRACES_EXPORTER` | Exporter trace được bật | `otlp` |
| `OTEL_TRACES_SAMPLER` | Chính sách sampling | `parentbased_traceidratio` |
| `OTEL_TRACES_SAMPLER_ARG` | Tham số sampler, ví dụ tỷ lệ | `0.10` |

Ví dụ cấu hình môi trường cho ứng dụng Java:

```bash
export OTEL_SERVICE_NAME=checkout
export OTEL_RESOURCE_ATTRIBUTES="service.namespace=commerce,service.version=2.4.0,deployment.environment.name=production"
export OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-v2.observability.svc.cluster.local:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
export OTEL_TRACES_EXPORTER=otlp
```

Trong ví dụ này, endpoint dùng cổng 4317 cho OTLP gRPC. Jaeger v2 phải bật receiver gRPC trên cổng tương ứng và Service Kubernetes phải chuyển tiếp đúng port. Nếu dùng OTLP HTTP, chọn endpoint và protocol tương ứng như trình bày ở phần sau.

`OTEL_SERVICE_NAME` đặt tên dịch vụ trong Resource. Các trường như `service.version` và `deployment.environment.name` giúp phân biệt phiên bản và môi trường khi điều tra trace. Nên dùng giá trị ổn định, nhất quán giữa các replica; không gắn pod name hoặc số release vào `service.name`.

Không đặt thông tin bí mật vào `OTEL_RESOURCE_ATTRIBUTES`. Resource được gửi cùng telemetry và có thể hiển thị trong Jaeger UI hoặc các hệ thống quan sát khác. Tránh ghi token, mật khẩu, cookie, email, ID người dùng hoặc dữ liệu nghiệp vụ nhạy cảm vào thuộc tính.

## 4. Khởi chạy ứng dụng với -javaagent

Có thể truyền agent và cấu hình qua biến môi trường rồi khởi chạy ứng dụng bằng lệnh Java:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar checkout-service.jar
```

Nếu muốn truyền cấu hình trực tiếp bằng system properties, có thể dùng tiền tố `-D`:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=checkout \
  -Dotel.exporter.otlp.endpoint=http://localhost:4317 \
  -Dotel.exporter.otlp.protocol=grpc \
  -jar checkout-service.jar
```

System property và biến môi trường dùng cách viết khác nhau: biến môi trường thường dùng chữ hoa và dấu gạch dưới, còn system property dùng tiền tố `otel.` và dấu chấm. Tránh khai báo cùng một thuộc tính ở nhiều nơi với giá trị khác nhau; hãy thống nhất một nguồn cấu hình để dễ kiểm soát.

Có thể bật log debug của agent trong lúc kiểm tra bằng:

```bash
OTEL_JAVAAGENT_DEBUG=true
```

Debug giúp xem agent khởi tạo, instrumentation và exporter. Log debug có thể rất nhiều, vì vậy chỉ bật có thời hạn trong môi trường kiểm thử hoặc khi cần chẩn đoán có kiểm soát. Không nên giữ debug lâu dài ở production nếu chưa đánh giá ảnh hưởng tới hiệu năng và log volume.

## 5. Chọn OTLP gRPC hay OTLP HTTP

Java Agent có thể export trace qua OTLP gRPC hoặc OTLP HTTP tùy cấu hình và khả năng của receiver.

| Đặc điểm | OTLP gRPC | OTLP HTTP |
|---|---|---|
| Protocol exporter | `grpc` | `http/protobuf` |
| Cổng mặc định thường dùng | `4317` | `4318` |
| Endpoint trace | Endpoint gốc, SDK dùng service RPC OTLP | Endpoint gốc được nối path `/v1/traces`; endpoint riêng có thể chứa path đầy đủ |
| Nội dung truyền tải | Protobuf qua gRPC | Protobuf qua HTTP |
| Phù hợp | Giao tiếp Collector nội bộ, hỗ trợ gRPC | Môi trường ưu tiên HTTP, proxy hoặc hạ tầng HTTP |

Cấu hình gRPC:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-v2.observability.svc.cluster.local:4317
```

Cấu hình HTTP với Protobuf:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-v2.observability.svc.cluster.local:4318
```

Khi dùng endpoint chung `OTEL_EXPORTER_OTLP_ENDPOINT`, SDK sẽ tạo endpoint theo tín hiệu; với OTLP HTTP, path trace `/v1/traces` được thêm theo quy ước exporter. Nếu dùng biến riêng `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`, hãy cung cấp URL trace đầy đủ, gồm path `/v1/traces` khi dùng HTTP. Đọc tài liệu của phiên bản Java Agent đang triển khai để xác nhận chi tiết endpoint và giá trị mặc định.

Không cấu hình exporter gRPC trỏ tới cổng HTTP hoặc exporter HTTP trỏ tới cổng gRPC. Nếu receiver bật cả hai protocol, mỗi protocol vẫn cần đúng endpoint. Với HTTPS hoặc TLS/mTLS, cấu hình chứng chỉ và trust store phù hợp; không tắt xác minh TLS chỉ để vượt qua lỗi chứng chỉ.

## 6. Triển khai trong Docker

Trong container, JAR agent cần có mặt ở image hoặc được mount vào container. Một cách làm là đóng gói agent cùng image ứng dụng:

```dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app
COPY opentelemetry-javaagent.jar /otel/opentelemetry-javaagent.jar
COPY checkout-service.jar /app/checkout-service.jar

ENV OTEL_SERVICE_NAME=checkout
ENV OTEL_EXPORTER_OTLP_PROTOCOL=grpc
ENV OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-v2:4317

ENTRYPOINT ["java", "-javaagent:/otel/opentelemetry-javaagent.jar", "-jar", "/app/checkout-service.jar"]
```

Ví dụ giả định Service `jaeger-v2` phân giải được trong cùng network và receiver gRPC lắng nghe cổng 4317. Trong hệ thống thực tế, endpoint thường được truyền qua cấu hình triển khai để cùng một image có thể chạy ở nhiều môi trường.

Không nên đưa credential hoặc certificate riêng của từng môi trường vào image. Mount secret hoặc inject qua cơ chế quản lý secret của nền tảng. Pin phiên bản agent trong quá trình build để bảo đảm các lần triển khai có thể tái tạo và rollback được.

Nếu agent được mount từ volume, kiểm tra quyền đọc file và đường dẫn tuyệt đối. JVM sẽ không khởi động nếu JAR không tồn tại hoặc không thể đọc; lỗi này khác với lỗi exporter khi ứng dụng đã khởi chạy nhưng không gửi được trace.

## 7. Triển khai trên Kubernetes

Trong Kubernetes, Java Agent có thể được đưa vào container bằng cách đóng gói trong image hoặc mount từ volume. Biến môi trường cấu hình service name và OTLP endpoint có thể lấy từ Deployment, ConfigMap hoặc Secret tùy loại dữ liệu.

Ví dụ Deployment rút gọn:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: commerce
spec:
  replicas: 2
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:2.4.0
          env:
            - name: OTEL_SERVICE_NAME
              value: checkout
            - name: OTEL_RESOURCE_ATTRIBUTES
              value: service.namespace=commerce,service.version=2.4.0,deployment.environment.name=production
            - name: OTEL_EXPORTER_OTLP_PROTOCOL
              value: grpc
            - name: OTEL_EXPORTER_OTLP_ENDPOINT
              value: http://jaeger-v2.observability.svc.cluster.local:4317
          command: ["java"]
          args:
            - "-javaagent:/otel/opentelemetry-javaagent.jar"
            - "-jar"
            - "/app/checkout-service.jar"
```

Đây là ví dụ minh họa; image phải thực sự chứa JAR ở `/otel/opentelemetry-javaagent.jar` và ứng dụng tại `/app/checkout-service.jar`. Service `jaeger-v2` phải expose cổng OTLP gRPC 4317 và receiver phải bind trên interface cho phép pod ứng dụng kết nối.

Nếu dùng OTLP HTTP, đổi protocol thành `http/protobuf` và endpoint thành địa chỉ cổng HTTP, thường là 4318. Kiểm tra Service port, targetPort và NetworkPolicy cho đúng giao thức. Không dùng `localhost` để trỏ tới Jaeger trong pod ứng dụng trừ khi Jaeger hoặc Collector thực sự chạy cùng network namespace.

Với nhiều dịch vụ Java, hãy dùng cùng quy ước `service.namespace` và `deployment.environment.name`, nhưng mỗi ứng dụng có `service.name` riêng. Phiên bản nên phản ánh image hoặc artifact thực tế đang chạy. Có thể dùng Downward API hoặc Resource detector để bổ sung pod metadata khi cần, nhưng hãy đánh giá cardinality và chính sách dữ liệu trước khi gửi.

## 8. Sampling, propagation và bổ sung instrumentation

Java Agent có thể lấy mẫu trace ngay tại ứng dụng. Ví dụ, sampler `parentbased_traceidratio` giữ quyết định sampling của span cha nếu có, còn trace mới áp dụng tỷ lệ được cấu hình:

```bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

Tỷ lệ `0.10` tương ứng khoảng 10% trace mới được chọn theo chính sách này; kết quả thực tế phụ thuộc lưu lượng và trace ID. Sampling tại SDK giúp giảm lượng dữ liệu gửi đi, nhưng trace đã bị loại tại nguồn sẽ không thể được Jaeger v2 khôi phục. Nếu muốn quyết định dựa trên trạng thái lỗi hoặc độ trễ cuối cùng, cần thiết kế tail sampling ở Collector với định tuyến toàn bộ span của cùng trace tới cùng sampler.

Java Agent hỗ trợ propagation theo W3C Trace Context và baggage theo cấu hình mặc định phổ biến. Điều này giúp trace nối qua HTTP giữa các dịch vụ có instrumentation tương thích. Nếu một hệ thống dùng propagation format khác, cần cấu hình propagator thống nhất ở các dịch vụ liên quan. Không trộn định dạng header tùy tiện vì trace có thể bị tách thành các trace độc lập.

Khi cần mô tả logic nghiệp vụ mà auto-instrumentation không biết, có thể bổ sung span thủ công bằng OpenTelemetry API. Ví dụ Java rút gọn:

```java
Tracer tracer = GlobalOpenTelemetry.getTracer("checkout-business");

Span span = tracer.spanBuilder("validate-order").startSpan();
try (Scope scope = span.makeCurrent()) {
    span.setAttribute("app.order.item_count", 3);
    validateOrder();
} catch (RuntimeException e) {
    span.recordException(e);
    span.setStatus(StatusCode.ERROR);
    throw e;
} finally {
    span.end();
}
```

Ví dụ giả định ứng dụng có dependency OpenTelemetry API phù hợp và các import cần thiết. Khi dùng Java Agent, API có thể truy cập thông qua OpenTelemetry API mà agent cung cấp, nhưng cần tuân thủ cách tích hợp và phiên bản dependency được tài liệu agent khuyến nghị. Không tự tạo một SDK provider khác nếu agent đã quản lý provider toàn cục, trừ khi có thiết kế rõ ràng cho nhiều telemetry pipeline.

## 9. Xác minh trace trên Jaeger v2

Sau khi ứng dụng khởi động, cần xác minh lần lượt:

1. **JVM nạp agent:** kiểm tra log khởi động để xác nhận tham số `-javaagent` trỏ tới JAR hợp lệ và agent khởi tạo thành công.
2. **Instrumentation tạo span:** tạo request HTTP hoặc thao tác JDBC có instrumentation hỗ trợ; xác nhận agent không tắt instrumentation tương ứng.
3. **Resource đúng:** kiểm tra `service.name`, `service.version`, namespace và environment.
4. **Exporter kết nối:** kiểm tra endpoint, port, protocol, TLS và log lỗi export.
5. **Jaeger nhận dữ liệu:** kiểm tra metric/log receiver OTLP và Collector pipeline.
6. **Storage ghi dữ liệu:** xác minh exporter storage hoạt động và không có lỗi backend.
7. **UI truy vấn được:** chọn đúng service và khoảng thời gian, sau đó mở trace để kiểm tra span và quan hệ cha-con.

Một kiểm tra thực tế là tạo request có thể nhận diện được, sau đó tìm service tương ứng trong Jaeger UI. Nếu không thấy service, kiểm tra exporter và receiver trước. Nếu thấy service nhưng không có trace trong khoảng thời gian mong muốn, kiểm tra sampling, filter và khoảng thời gian tìm kiếm. Nếu trace có span server nhưng thiếu span HTTP client hoặc JDBC, kiểm tra instrumentation tương ứng, phiên bản thư viện và các thuộc tính disable instrumentation.

Jaeger v2 có thể nhận trace qua receiver OTLP nhưng trace vẫn phải đi qua processor và exporter tới storage. Vì vậy, log báo agent export thành công chỉ chứng minh request đã được gửi tới endpoint; cần kiểm tra pipeline phía Jaeger để xác nhận dữ liệu được lưu và truy vấn.

## 10. Chẩn đoán lỗi tích hợp Java

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| JVM không khởi động | JAR agent sai đường dẫn, không đọc được hoặc không tương thích JVM | Kiểm tra file, quyền đọc, phiên bản Java và log khởi động |
| Agent chạy nhưng không có span | Framework không được hỗ trợ, instrumentation bị tắt hoặc request không đi qua thư viện được instrument | Kiểm tra phiên bản framework, cấu hình disable instrumentation và log agent |
| Exporter báo connection refused | Sai host/port hoặc receiver chưa lắng nghe | Kiểm tra Service, endpoint, protocol và receiver Jaeger v2 |
| HTTP 404 hoặc lỗi parse | Sai path, Content-Type hoặc dùng sai giao thức | Xác nhận OTLP HTTP dùng path `/v1/traces` và receiver HTTP |
| gRPC unavailable | Trỏ nhầm cổng HTTP, TLS sai hoặc network policy chặn | Kiểm tra port 4317, TLS, DNS và network |
| Trace bị chia thành nhiều phần | Propagation context không được truyền hoặc header bị proxy loại bỏ | Kiểm tra W3C Trace Context và cấu hình proxy |
| Chỉ thấy một tỷ lệ nhỏ trace | Sampler SDK, Collector filter hoặc tail sampling | Kiểm tra sampler và chính sách pipeline |
| Có service nhưng thiếu span con | Instrumentation thư viện downstream không hoạt động hoặc bị tắt | Kiểm tra module instrumentation, class loading và dependency |

Khi cần debug, bật `OTEL_JAVAAGENT_DEBUG=true` trong thời gian ngắn và đọc log khởi tạo agent. Đối chiếu log ứng dụng với metric của Collector như số span nhận, số span export, lỗi export và số span bị drop. Nếu agent báo lỗi gửi, xử lý endpoint và kết nối. Nếu Collector nhận nhưng Jaeger không hiển thị, kiểm tra processor, exporter storage và Query.

Không nên bật log payload hoặc debug toàn bộ telemetry trong production nếu chưa đánh giá dữ liệu nhạy cảm. Trace có thể chứa URL, thuộc tính nghiệp vụ và thông tin lỗi. Khi chia sẻ log để điều tra, hãy loại bỏ token, định danh cá nhân và thông tin xác thực.

## 11. Checklist trước khi triển khai production

- Pin phiên bản Java Agent và xác nhận tương thích với JVM, framework và thư viện chính.
- Nạp agent bằng `-javaagent` trong lệnh khởi động của mọi replica cần tracing.
- Đặt `OTEL_SERVICE_NAME` ổn định và bổ sung `service.version`, `service.namespace`, `deployment.environment.name`.
- Chọn OTLP gRPC hoặc HTTP đúng với receiver Jaeger v2; xác nhận port, endpoint và path.
- Bảo đảm Jaeger v2 bật receiver OTLP, pipeline trace và exporter storage.
- Kiểm tra DNS, Service, NetworkPolicy, TLS và xác thực trong Kubernetes.
- Đánh giá sampling để không loại bỏ trace cần thiết cho điều tra.
- Xác nhận propagation qua HTTP và span từ các dependency quan trọng.
- Kiểm soát cardinality và loại bỏ dữ liệu nhạy cảm khỏi Resource, span và event.
- Theo dõi log agent, metric Collector, lỗi export, queue và khả năng truy vấn Jaeger UI.

Khi Java Agent được nạp đúng, Resource phản ánh chính xác dịch vụ và exporter gửi OTLP tới receiver Jaeger v2, ứng dụng có thể tạo trace mà không cần sửa phần lớn mã nguồn. Kết hợp auto-instrumentation với span thủ công cho logic nghiệp vụ, propagation thống nhất và kiểm tra pipeline đầu cuối giúp trace Java có đủ ngữ cảnh để phân tích độ trễ, lỗi và quan hệ giữa các dịch vụ.
