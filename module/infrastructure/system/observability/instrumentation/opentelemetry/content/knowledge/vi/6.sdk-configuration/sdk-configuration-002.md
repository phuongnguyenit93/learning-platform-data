# Biến môi trường OTEL_* và thuộc tính hệ thống otel.*

Một ứng dụng Java/Spring Boot có thể được instrument bằng OpenTelemetry Java Agent hoặc tự khởi tạo OpenTelemetry SDK. Trong cả hai cách, ứng dụng cần nhận biết dịch vụ nào đang chạy, gửi telemetry tới đâu, dùng sampling nào và truyền trace context theo định dạng nào. Nếu mỗi môi trường phải sửa mã nguồn để thay đổi các giá trị đó, việc triển khai và vận hành sẽ khó kiểm soát.

OpenTelemetry Java hỗ trợ cấu hình qua biến môi trường có tiền tố `OTEL_` và thuộc tính hệ thống JVM có tiền tố `otel.`. Hai dạng này cho phép giữ mã ứng dụng ổn định trong khi thay đổi endpoint, service identity, exporter hoặc sampling giữa local, staging và production. Các cấu hình được đọc khi Agent hoặc SDK autoconfigure khởi tạo; vì vậy, cần đặt chúng trước khi ứng dụng bắt đầu phát telemetry.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, các biến `OTEL_*` và thuộc tính `otel.*` là một phần của cấu hình triển khai để traces, metrics và logs có ngữ cảnh nhất quán trong ứng dụng Java/Spring Boot.

## 1. Hai cách truyền cấu hình

**Biến môi trường** thường phù hợp với container, Kubernetes, hệ thống CI/CD và nền tảng triển khai. Chúng được khai báo ở môi trường chạy và không cần thay đổi lệnh khởi chạy JVM.

**Thuộc tính hệ thống Java** được truyền vào JVM bằng tùy chọn `-D`. Cách này hữu ích khi chạy ứng dụng trực tiếp, khi cấu hình qua script khởi chạy hoặc khi cần đặt giá trị ở cấp tiến trình Java.

Một số cặp cấu hình tương ứng:

| Biến môi trường | Thuộc tính hệ thống JVM | Mục đích |
|---|---|---|
| `OTEL_SERVICE_NAME` | `otel.service.name` | Tên dịch vụ trong Resource |
| `OTEL_RESOURCE_ATTRIBUTES` | `otel.resource.attributes` | Resource attributes bổ sung |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | `otel.exporter.otlp.endpoint` | Endpoint OTLP mặc định cho các tín hiệu |
| `OTEL_EXPORTER_OTLP_PROTOCOL` | `otel.exporter.otlp.protocol` | Giao thức OTLP |
| `OTEL_TRACES_EXPORTER` | `otel.traces.exporter` | Exporter cho traces |
| `OTEL_METRICS_EXPORTER` | `otel.metrics.exporter` | Exporter cho metrics |
| `OTEL_LOGS_EXPORTER` | `otel.logs.exporter` | Exporter cho logs |
| `OTEL_TRACES_SAMPLER` | `otel.traces.sampler` | Chính sách sampling traces |
| `OTEL_TRACES_SAMPLER_ARG` | `otel.traces.sampler.arg` | Tham số cho sampler đã chọn |
| `OTEL_PROPAGATORS` | `otel.propagators` | Danh sách propagator |
| `OTEL_METRIC_EXPORT_INTERVAL` | `otel.metric.export.interval` | Chu kỳ xuất metric, tính bằng mili giây |
| `OTEL_BSP_MAX_QUEUE_SIZE` | `otel.bsp.max.queue.size` | Kích thước hàng đợi của BatchSpanProcessor |

Quy tắc thường gặp là chuyển tên thuộc tính dạng chữ thường, phân tách bằng dấu chấm thành biến môi trường chữ hoa, dùng dấu gạch dưới thay cho dấu chấm. Ví dụ `otel.exporter.otlp.endpoint` trở thành `OTEL_EXPORTER_OTLP_ENDPOINT`. Một số thuộc tính có tên biến môi trường được quy định riêng, như `otel.service.name` tương ứng `OTEL_SERVICE_NAME`.

Trong Java Agent và SDK Autoconfigure, system properties thường có độ ưu tiên cao hơn environment variables khi cùng cấu hình một khóa. Vì vậy, nếu `OTEL_SERVICE_NAME=orders-api` nhưng JVM đồng thời có `-Dotel.service.name=orders-worker`, giá trị system property sẽ được dùng. Tránh đặt hai giá trị khác nhau cho cùng một khóa vì sẽ khó biết cấu hình hiệu lực. Thứ tự và nguồn cấu hình bổ sung có thể phụ thuộc integration hoặc wrapper; hãy xác nhận với đúng phiên bản đang triển khai.

## 2. Điều kiện để cấu hình được áp dụng

Các biến `OTEL_*` và thuộc tính `otel.*` không tự động tác động lên mọi ứng dụng Java. Chúng được đọc bởi thành phần có hỗ trợ cơ chế cấu hình OpenTelemetry, chẳng hạn:

- OpenTelemetry Java Agent, khi được nạp vào JVM bằng `-javaagent`.
- SDK Autoconfigure, khi ứng dụng dùng module autoconfigure để tạo SDK từ các nguồn cấu hình chuẩn.
- Một integration/framework có chủ động đọc và chuyển tiếp các thuộc tính OpenTelemetry.

Nếu ứng dụng tự tạo `SdkTracerProvider`, `SdkMeterProvider` và exporter bằng builder thủ công, các biến môi trường không tự động ghi đè mọi giá trị đã hard-code trong mã. Khi đó, ứng dụng phải đọc cấu hình theo cơ chế phù hợp hoặc chuyển sang SDK Autoconfigure. Đây là điểm cần phân biệt khi debug: biến đã được đặt trong container không có nghĩa custom SDK builder sẽ tự dùng nó.

Với Java Agent, tham số `-javaagent` phải xuất hiện trong lệnh khởi chạy JVM trước `-jar`. Thuộc tính `-D` cũng cần được đặt trước `-jar` để JVM nhận chúng là system properties:

```bash
java \
  -Dotel.service.name=orders-api \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar application.jar
```

Ví dụ trên minh họa vị trí của các tham số. Trong một số môi trường, agent được đặt trước hoặc sau các tùy chọn JVM khác, nhưng tất cả tùy chọn JVM phải đứng trước `-jar` và tên file ứng dụng.

## 3. Cấu hình Resource và định danh dịch vụ

Resource cho biết thực thể phát ra telemetry. Với dịch vụ Spring Boot, tối thiểu nên xác định tên dịch vụ và cân nhắc phiên bản, môi trường triển khai:

```bash
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.0,deployment.environment.name=staging,service.namespace=commerce
```

Tương đương qua JVM:

```bash
java \
  -Dotel.service.name=orders-api \
  -Dotel.resource.attributes=service.version=1.4.0,deployment.environment.name=staging,service.namespace=commerce \
  -jar application.jar
```

`OTEL_SERVICE_NAME` là cách cấu hình trực tiếp cho `service.name`. `OTEL_RESOURCE_ATTRIBUTES` nhận danh sách các cặp `key=value`, phân tách bằng dấu phẩy. Không đặt cùng một thuộc tính với giá trị xung đột ở nhiều nguồn cấu hình. Cũng không đưa mã đơn hàng, email, user ID hoặc dữ liệu thay đổi theo request vào Resource vì Resource được gắn rộng cho telemetry của tiến trình.

Resource identity nên ổn định trong cùng một deployment. Nếu cần phân biệt nhiều instance của cùng dịch vụ, dùng thuộc tính instance phù hợp do nền tảng hoặc cấu hình cấp phát. Tránh đặt một `service.name` khác nhau cho mỗi pod nếu các pod cùng chạy một dịch vụ logic; điều đó sẽ làm phân mảnh dashboard và truy vấn.

## 4. Cấu hình exporter và endpoint OTLP

Exporter xác định tín hiệu nào được gửi và đích nhận dữ liệu. Cấu hình phổ biến cho ứng dụng Java gửi traces và metrics tới Collector bằng OTLP/gRPC:

```bash
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=none
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
```

Tương đương bằng system properties:

```bash
-Dotel.traces.exporter=otlp
-Dotel.metrics.exporter=otlp
-Dotel.logs.exporter=none
-Dotel.exporter.otlp.protocol=grpc
-Dotel.exporter.otlp.endpoint=http://otel-collector:4317
```

Trong ví dụ, logs được tắt vì chưa giả định ứng dụng đã cấu hình logging bridge hoặc OpenTelemetry Logs API. Bật `OTEL_LOGS_EXPORTER=otlp` không tự biến mọi lời gọi SLF4J thành log record OpenTelemetry.

Các protocol thường dùng:

| Giá trị | Cách truyền | Cổng thường gặp |
|---|---|---|
| `grpc` | OTLP qua gRPC | `4317` |
| `http/protobuf` | OTLP qua HTTP với protobuf | `4318` |

Các cổng là quy ước triển khai phổ biến; endpoint thực tế phải khớp receiver của Collector hoặc backend. Khi dùng OTLP/HTTP, endpoint chung thường là URL gốc và exporter tự thêm đường dẫn tín hiệu. Nếu cấu hình endpoint riêng cho từng tín hiệu, cần cung cấp đúng URL đầy đủ theo yêu cầu exporter, ví dụ `/v1/traces`, `/v1/metrics` hoặc `/v1/logs`.

### Endpoint và cấu hình riêng từng tín hiệu

Có thể dùng endpoint chung cho cả ba tín hiệu hoặc đặt endpoint riêng:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-gateway:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf

OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://trace-gateway:4318/v1/traces
OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://metrics-gateway:4318/v1/metrics
OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=http://logs-gateway:4318/v1/logs
```

Endpoint riêng cho một tín hiệu có thể ghi đè endpoint chung của tín hiệu đó. Với OTLP/HTTP, endpoint riêng thường phải chứa cả đường dẫn của tín hiệu; không chỉ đặt host và cổng rồi kỳ vọng exporter tự nối thêm path trong mọi trường hợp. Hãy kiểm tra cách diễn giải endpoint của đúng exporter và phiên bản SDK/Agent.

Một số tùy chọn truyền dữ liệu khác:

| Biến | Thuộc tính | Ý nghĩa |
|---|---|---|
| `OTEL_EXPORTER_OTLP_TIMEOUT` | `otel.exporter.otlp.timeout` | Thời gian chờ xuất dữ liệu, mili giây |
| `OTEL_EXPORTER_OTLP_COMPRESSION` | `otel.exporter.otlp.compression` | Nén payload, ví dụ `gzip` |
| `OTEL_EXPORTER_OTLP_HEADERS` | `otel.exporter.otlp.headers` | Header gửi kèm request, thường dùng cho xác thực |

Các biến có hậu tố theo tín hiệu như `OTEL_EXPORTER_OTLP_TRACES_TIMEOUT` hoặc `OTEL_EXPORTER_OTLP_TRACES_HEADERS` có thể dùng để đặt cấu hình riêng khi exporter hỗ trợ. Không giả định mọi tùy chọn đều có mặt ở mọi bản agent hoặc exporter.

## 5. Cấu hình sampling cho traces

Sampling quyết định trace nào được ghi nhận và xuất. Với ứng dụng có lưu lượng cao, head sampling giúp kiểm soát chi phí ngay tại nguồn. Một cấu hình phổ biến là parent-based kết hợp tỷ lệ cho trace root:

```bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

Giá trị `0.10` minh họa tỷ lệ 10% cho các trace root được sampler này quyết định. Quyết định sampling của parent được tôn trọng theo chính sách parent-based, giúp các dịch vụ downstream tiếp tục cùng quyết định trace. Tham số tỷ lệ chỉ có ý nghĩa với sampler cần tỷ lệ; không phải sampler nào cũng dùng `OTEL_TRACES_SAMPLER_ARG`.

Một số sampler thường gặp:

| Giá trị | Ý nghĩa |
|---|---|
| `always_on` | Ghi nhận mọi trace mà sampler quyết định |
| `always_off` | Không ghi nhận trace |
| `traceidratio` | Chọn trace theo tỷ lệ dựa trên trace ID |
| `parentbased_always_on` | Tôn trọng quyết định parent; trace root được ghi nhận |
| `parentbased_always_off` | Tôn trọng quyết định parent; trace root bị loại |
| `parentbased_traceidratio` | Tôn trọng quyết định parent; trace root được chọn theo tỷ lệ |

Nếu dùng Java Agent, cấu hình sampler qua thuộc tính tương ứng hoặc biến môi trường. Nếu tự khởi tạo SDK bằng builder thủ công, cần cấu hình sampler trong `SdkTracerProvider` bằng mã hoặc dùng SDK Autoconfigure; đặt biến môi trường mà không có thành phần đọc cấu hình sẽ không thay đổi sampler đã tạo.

Head sampling không thay thế metric tổng hợp. Khi chỉ giữ một phần trace, số trace còn lại không đại diện cho tổng request. Hãy tiếp tục thu thập metric request count, lỗi và duration để theo dõi toàn hệ thống. Nếu cần giữ trace lỗi dựa trên kết quả cuối cùng, cân nhắc tail sampling ở Collector và thiết kế định tuyến sao cho các span cùng trace đến đúng Collector xử lý.

## 6. Cấu hình propagator

Propagator xác định cách trace context và baggage được inject vào request đi ra và extract từ request đi vào. Cấu hình phổ biến:

```bash
OTEL_PROPAGATORS=tracecontext,baggage
```

Tương đương:

```bash
-Dotel.propagators=tracecontext,baggage
```

`tracecontext` sử dụng W3C Trace Context để truyền trace ID, span ID cha và trace flags. `baggage` truyền metadata ngữ cảnh bổ sung. Chỉ đưa dữ liệu nhỏ, không nhạy cảm vào baggage vì nó có thể đi qua nhiều dịch vụ. Nếu hệ thống phải giao tiếp với nền tảng dùng định dạng khác, chỉ thêm propagator tương ứng khi đã xác định yêu cầu tương thích và rủi ro bảo mật.

Propagator cần được cấu hình nhất quán giữa các dịch vụ. Nếu một gateway xóa header `traceparent` hoặc dịch vụ dùng propagator không tương thích, trace có thể bị tách. Khi kiểm tra, gửi một request qua ít nhất hai dịch vụ và xác nhận trace ID được giữ nguyên ở server span và client span.

## 7. Cấu hình metric reader và batch processor

Metrics và traces có chu kỳ xuất, hàng đợi và giới hạn riêng. Một số thuộc tính phổ biến:

| Biến môi trường | Thuộc tính JVM | Ý nghĩa |
|---|---|---|
| `OTEL_METRIC_EXPORT_INTERVAL` | `otel.metric.export.interval` | Chu kỳ xuất metric, mili giây |
| `OTEL_BSP_SCHEDULE_DELAY` | `otel.bsp.schedule.delay` | Khoảng chờ giữa các lần xuất batch span, mili giây |
| `OTEL_BSP_MAX_QUEUE_SIZE` | `otel.bsp.max.queue.size` | Số span tối đa trong hàng đợi |
| `OTEL_BSP_MAX_EXPORT_BATCH_SIZE` | `otel.bsp.max.export.batch.size` | Số span tối đa trong một batch xuất |
| `OTEL_BSP_EXPORT_TIMEOUT` | `otel.bsp.export.timeout` | Thời gian chờ xuất batch, mili giây |

Ví dụ:

```bash
OTEL_METRIC_EXPORT_INTERVAL=30000
OTEL_BSP_SCHEDULE_DELAY=5000
OTEL_BSP_MAX_QUEUE_SIZE=4096
OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512
OTEL_BSP_EXPORT_TIMEOUT=30000
```

Chu kỳ metric 30 giây và batch span 5 giây chỉ là giá trị minh họa. Giảm chu kỳ có thể làm dữ liệu cập nhật nhanh hơn nhưng tăng số lần gửi và tải lên backend. Tăng queue giúp hấp thụ burst ngắn nhưng làm tăng bộ nhớ; nếu exporter chậm kéo dài, queue vẫn có thể đầy và span bị loại bỏ. Điều chỉnh dựa trên throughput, kích thước span, giới hạn bộ nhớ và khả năng tiếp nhận của Collector.

Không nên thay đổi tất cả tham số cùng lúc. Đo baseline, thay một nhóm tham số, quan sát queue, export errors, memory và độ trễ dữ liệu rồi mới quyết định.

## 8. Ví dụ cấu hình cho Spring Boot

### Cách 1: cấu hình bằng biến môi trường

Đây là cách phù hợp khi đóng gói ứng dụng thành container hoặc triển khai qua Kubernetes:

```bash
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.0,deployment.environment.name=production
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=none
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
OTEL_PROPAGATORS=tracecontext,baggage
OTEL_METRIC_EXPORT_INTERVAL=30000
```

Đặt các giá trị này trong cấu hình môi trường của container hoặc workload. Nếu dùng Kubernetes, cấu hình có thể đến từ `env`, `ConfigMap` hoặc Secret tùy mức độ nhạy cảm. Không lưu token xác thực trong ConfigMap hoặc repository công khai; dùng Secret hoặc secret manager phù hợp.

### Cách 2: cấu hình bằng JVM system properties

Khi chạy trực tiếp:

```bash
java \
  -Dotel.service.name=orders-api \
  -Dotel.resource.attributes=service.version=1.4.0,deployment.environment.name=production \
  -Dotel.traces.exporter=otlp \
  -Dotel.metrics.exporter=otlp \
  -Dotel.logs.exporter=none \
  -Dotel.exporter.otlp.protocol=grpc \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -Dotel.traces.sampler=parentbased_traceidratio \
  -Dotel.traces.sampler.arg=0.10 \
  -Dotel.propagators=tracecontext,baggage \
  -Dotel.metric.export.interval=30000 \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar application.jar
```

Các system properties phải được truyền trước `-jar`. Nếu dùng `JAVA_TOOL_OPTIONS` để cung cấp `-D` trong container, cần nhớ biến này ảnh hưởng tới JVM được khởi chạy trong môi trường đó; chỉ đặt các tùy chọn phù hợp với mọi tiến trình chịu ảnh hưởng.

### Chọn một nguồn cấu hình có chủ đích

Trong một triển khai, nên quyết định giá trị nào được quản lý ở manifest/container environment và giá trị nào được quản lý trong JVM options. Ví dụ, image dùng chung có thể giữ cấu hình mặc định; môi trường staging và production đặt endpoint, service version và sampling qua biến môi trường. Nếu có system property cùng tên, kiểm tra nó có ghi đè biến môi trường hay không.

Không đưa cấu hình theo môi trường vào file JAR nếu có thể quản lý ở runtime. Điều này giúp cùng một artifact được triển khai qua nhiều môi trường mà không cần build lại.

## 9. Cấu hình logs và các giới hạn cần nhớ

`OTEL_LOGS_EXPORTER=otlp` yêu cầu SDK/Agent có đường xuất OpenTelemetry Logs và ứng dụng thực sự phát log record qua API hoặc logging bridge tương ứng. Việc ứng dụng dùng SLF4J, Logback hoặc Log4j 2 không tự động bảo đảm log được xuất qua OTLP chỉ nhờ biến này.

Trước khi bật logs exporter, xác định logging integration đang dùng, cách chuyển log record, cách thêm trace context và backend nhận logs. Nếu agent tự instrument logging framework để thêm trace ID vào MDC, điều đó chưa chắc đồng nghĩa log record đã được chuyển sang OpenTelemetry Logs SDK. Kiểm tra dữ liệu tại Collector để xác nhận.

Log có thể chứa thông tin nhạy cảm. Cấu hình exporter không thay thế việc lọc dữ liệu ở nguồn và Collector. Tránh đưa token, mật khẩu, session cookie, thông tin thanh toán hoặc dữ liệu cá nhân vào log body, attributes hay baggage.

## 10. Cấu hình nào thuộc Java Agent và cấu hình nào thuộc SDK?

Nhiều khóa `otel.*` được dùng chung bởi Java Agent và SDK Autoconfigure, nhưng không phải mọi tùy chọn đều được mọi integration hỗ trợ. Một số tùy chọn riêng cho agent có tiền tố hoặc phạm vi riêng; một số cấu hình SDK yêu cầu module autoconfigure. Khi triển khai:

1. Xác định ứng dụng dùng Java Agent, SDK Autoconfigure hay SDK builder thủ công.
2. Kiểm tra tài liệu cấu hình của đúng phiên bản agent hoặc SDK.
3. Xác nhận tên khóa, kiểu giá trị, đơn vị đo và giá trị mặc định.
4. Đặt cấu hình trước thời điểm khởi tạo SDK.
5. Xác nhận cấu hình có hiệu lực qua startup diagnostics và dữ liệu telemetry thực tế.

Không sao chép một danh sách biến từ phiên bản agent mới vào một ứng dụng dùng SDK cũ mà không kiểm tra hỗ trợ. Tên biến có thể giống nhau nhưng một exporter, sampler hoặc integration chưa chắc có mặt trong phiên bản đó.

## 11. Bảo mật cấu hình

Endpoint và header có thể chứa thông tin nhạy cảm hoặc dẫn tới hệ thống nội bộ. Hãy áp dụng các nguyên tắc sau:

- Không ghi token hoặc mật khẩu trực tiếp trong Dockerfile, image, mã nguồn hay log khởi động.
- Dùng Secret, secret manager hoặc cơ chế inject an toàn để cung cấp header xác thực.
- Dùng TLS hoặc mTLS khi telemetry đi qua mạng không tin cậy.
- Hạn chế quyền truy cập Collector receiver và backend exporter.
- Không in toàn bộ environment hoặc JVM system properties ra log vì có thể làm lộ secret.
- Xóa hoặc thay credential khi rotate; tránh giữ nhiều bản sao trong cấu hình.

Ví dụ header xác thực có thể được cấu hình qua `OTEL_EXPORTER_OTLP_HEADERS` hoặc `otel.exporter.otlp.headers`, nhưng giá trị thực tế nên được inject từ secret store. Cần kiểm tra cách parser xử lý dấu phẩy, dấu bằng và ký tự đặc biệt trước khi dùng credential có ký tự đặc biệt.

## 12. Chẩn đoán khi cấu hình không có hiệu lực

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Không thấy telemetry | Exporter bị tắt hoặc SDK không đọc env | Kiểm tra Agent/Autoconfigure, exporter và cấu hình hiệu lực |
| Dữ liệu gửi sai Collector | System property ghi đè endpoint env | Kiểm tra JVM args và biến môi trường của tiến trình |
| Trace bị chia ở dịch vụ tiếp theo | Propagator không đồng nhất hoặc header bị xóa | Kiểm tra `OTEL_PROPAGATORS`, `traceparent` và middleware |
| Không có log trong backend | Chưa cấu hình log bridge hoặc Logs API | Kiểm tra logging integration và pipeline logs của Collector |
| Quá ít hoặc quá nhiều trace | Sampler hoặc sampler arg không như dự kiến | Kiểm tra `OTEL_TRACES_SAMPLER` và `OTEL_TRACES_SAMPLER_ARG` |
| Metric cập nhật chậm | Metric export interval quá dài hoặc exporter chậm | Kiểm tra chu kỳ reader, exporter và Collector |
| Span bị loại bỏ khi tải cao | Batch queue đầy hoặc exporter timeout | Quan sát queue, timeout, memory và lỗi export |
| Thay đổi env không có tác dụng | SDK đã khởi tạo trước khi env được đặt hoặc builder cấu hình thủ công | Đặt cấu hình trước startup và kiểm tra cơ chế autoconfigure |

Một quy trình kiểm tra hiệu quả là xem lệnh khởi chạy JVM, xác nhận biến môi trường của đúng process, kiểm tra system properties có ưu tiên cao hơn, rồi gửi một request thử qua dịch vụ. Trace phải có đúng service resource, exporter phải gửi tới Collector dự kiến và propagator phải giữ trace ID qua downstream. Với metrics và logs, kiểm tra từng pipeline riêng vì mỗi tín hiệu có exporter và đường tích hợp riêng.

## 13. Checklist cấu hình trước khi triển khai

- Xác định rõ dùng Java Agent, SDK Autoconfigure hay SDK builder thủ công.
- Đặt `OTEL_SERVICE_NAME` hoặc `otel.service.name` nhất quán cho dịch vụ.
- Đặt Resource attributes cho phiên bản và môi trường; không chứa dữ liệu theo request.
- Chọn exporter cho từng tín hiệu và cấu hình OTLP protocol/endpoint đúng receiver.
- Kiểm tra endpoint riêng theo tín hiệu nếu dùng OTLP/HTTP.
- Chọn sampler và sampler argument theo lưu lượng và mục tiêu quan sát.
- Cấu hình propagator nhất quán giữa các dịch vụ.
- Điều chỉnh metric interval và BatchSpanProcessor sau khi đo tải thực tế.
- Bật logs exporter chỉ khi logging integration phát log records phù hợp.
- Kiểm tra system properties có ghi đè environment variables ngoài dự kiến không.
- Quản lý endpoint, header, token và certificate bằng cơ chế secret an toàn.
- Kiểm tra telemetry thực tế sau khi đi qua Collector và tới backend.

Khi cấu hình được quản lý ở runtime, cùng một ứng dụng Spring Boot có thể chạy ở nhiều môi trường với service identity, endpoint, sampling và propagator phù hợp. Điều quan trọng là biết thành phần nào đọc cấu hình, nguồn nào có độ ưu tiên cao hơn và từng tín hiệu có thực sự được xuất qua pipeline đã chọn hay không.
