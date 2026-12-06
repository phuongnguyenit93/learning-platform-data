# Cấu hình agent bằng biến môi trường hoặc thuộc tính hệ thống

## Mục tiêu học tập

Sau bài học, người học có thể:

- Gắn OpenTelemetry Java agent vào tiến trình Java/Spring Boot khi JVM khởi động.
- Phân biệt biến môi trường, thuộc tính hệ thống Java và file cấu hình của agent.
- Áp dụng đúng thứ tự ưu tiên khi nhiều nguồn cùng khai báo một thuộc tính.
- Chuyển đổi tên thuộc tính dạng otel.* sang biến môi trường OTEL_*.
- Cấu hình service resource, OTLP exporter, sampler và propagator.
- Bật hoặc tắt instrumentation theo thư viện khi cần.
- Đưa cấu hình vào lệnh khởi chạy, container và môi trường triển khai.
- Chẩn đoán lỗi cấu hình mà không làm lộ thông tin xác thực hoặc dữ liệu nhạy cảm.

## 1. Vai trò của OpenTelemetry Java agent

OpenTelemetry Java agent cung cấp automatic instrumentation cho ứng dụng JVM. Agent được nạp khi JVM khởi động, quan sát các thư viện và framework được hỗ trợ, sau đó tạo telemetry như spans, metrics hoặc log records theo khả năng của từng instrumentation.

Với ứng dụng Java/Spring Boot, agent có thể tự instrument các thành phần như HTTP server/client, JDBC, messaging client và nhiều thư viện phổ biến. Nhờ đó, nhóm phát triển có thể bắt đầu thu thập telemetry mà không cần sửa từng lời gọi nghiệp vụ.

Agent cần được nạp bằng tùy chọn JVM -javaagent. Các thuộc tính cấu hình có thể được cung cấp bằng:

- **System properties:** thuộc tính JVM truyền qua tùy chọn -D.
- **Environment variables:** biến môi trường của tiến trình.
- **Configuration file:** file Java properties được agent đọc khi khởi động.

Các nguồn này cấu hình cùng một agent và SDK autoconfigure. Chúng không phải ba SDK riêng biệt. Việc chọn một nguồn làm cấu hình chính giúp tránh xung đột và giúp vận hành biết chính xác giá trị nào đang có hiệu lực.

## 2. Gắn agent vào ứng dụng Spring Boot

Tải bản OpenTelemetry Java agent phù hợp với phiên bản Java và môi trường triển khai, lưu JAR ở một vị trí ổn định, sau đó thêm -javaagent vào lệnh khởi động.

Ví dụ:

~~~bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=order-service \
  -jar application.jar
~~~

Các tùy chọn -javaagent và -D phải nằm trong phần đối số của JVM, trước -jar và tên file ứng dụng. Nếu đặt chúng sau -jar, JVM có thể coi chúng là đối số truyền cho chương trình thay vì cấu hình JVM.

Có thể dùng biến JAVA_TOOL_OPTIONS để bổ sung tùy chọn JVM mà không phải sửa trực tiếp lệnh chạy:

~~~bash
export JAVA_TOOL_OPTIONS="-javaagent:/opt/otel/opentelemetry-javaagent.jar"
export OTEL_SERVICE_NAME="order-service"
java -jar application.jar
~~~

JAVA_TOOL_OPTIONS được JVM đọc tự động. Cách này thuận tiện cho container hoặc nền tảng quản lý tiến trình, nhưng cần nhớ rằng biến có thể được kế thừa bởi các JVM con được khởi chạy từ tiến trình hoặc môi trường đó. Hãy kiểm tra phạm vi áp dụng để tránh instrument ngoài ý muốn.

Nếu agent không được nạp, các biến OTEL_* vẫn có thể tồn tại trong môi trường nhưng không có Java agent nào đọc chúng. Trước tiên hãy xác nhận JAR tồn tại, đường dẫn đúng và tùy chọn -javaagent thực sự có mặt trong lệnh khởi chạy.

## 3. Thứ tự ưu tiên giữa các nguồn cấu hình

OpenTelemetry Java agent đọc cấu hình từ nhiều nguồn theo thứ tự ưu tiên từ cao xuống thấp:

1. System properties của JVM.
2. Environment variables.
3. File cấu hình Java properties.
4. Các giá trị được bổ sung qua cơ chế AutoConfigurationCustomizerProvider.

Nếu cùng một thuộc tính được khai báo ở nhiều nguồn, giá trị từ nguồn có ưu tiên cao hơn sẽ được sử dụng. Ví dụ, nếu file properties đặt service name là order-service nhưng JVM có -Dotel.service.name=order-api, system property sẽ thắng.

| Nguồn | Ví dụ | Khi nào phù hợp |
|---|---|---|
| System property | -Dotel.service.name=order-service | Cần override tại lệnh khởi chạy JVM |
| Environment variable | OTEL_SERVICE_NAME=order-service | Docker, Kubernetes, CI/CD và nền tảng vận hành |
| Agent properties file | otel.service.name=order-service | Muốn quản lý một tập cấu hình trong file |
| Autoconfiguration SPI | AutoConfigurationCustomizerProvider | Tích hợp tùy chỉnh ở cấp thư viện hoặc nền tảng |

Không nên khai báo cùng một thuộc tính ở nhiều nơi nếu không có lý do rõ ràng. Khi sự cố xảy ra, cấu hình bị ghi đè có thể khiến người vận hành đọc file và tưởng giá trị trong file đang được sử dụng trong khi JVM hoặc môi trường đã đặt giá trị khác.

## 4. Quy tắc đổi tên system property thành environment variable

Phần lớn thuộc tính có dạng otel.* có thể chuyển thành biến môi trường bằng quy tắc:

1. Chuyển toàn bộ tên thành chữ hoa.
2. Thay dấu chấm và dấu gạch ngang bằng dấu gạch dưới.

Ví dụ:

| System property | Environment variable |
|---|---|
| otel.service.name | OTEL_SERVICE_NAME |
| otel.resource.attributes | OTEL_RESOURCE_ATTRIBUTES |
| otel.exporter.otlp.endpoint | OTEL_EXPORTER_OTLP_ENDPOINT |
| otel.traces.sampler | OTEL_TRACES_SAMPLER |
| otel.traces.sampler.arg | OTEL_TRACES_SAMPLER_ARG |
| otel.instrumentation.common.default-enabled | OTEL_INSTRUMENTATION_COMMON_DEFAULT_ENABLED |
| otel.instrumentation.jdbc.enabled | OTEL_INSTRUMENTATION_JDBC_ENABLED |

Quy tắc này áp dụng cho tên thuộc tính cấu hình tương ứng. Không phải mọi biến môi trường bắt đầu bằng OTEL đều là cấu hình SDK; một số biến như JAVA_TOOL_OPTIONS thuộc JVM và được dùng để nạp agent.

Với thuộc tính instrumentation có tên thư viện chứa dấu gạch ngang, hãy chuyển dấu gạch ngang thành dấu gạch dưới trong tên biến môi trường. Luôn đối chiếu tên instrumentation với danh sách được agent hỗ trợ và phiên bản đang dùng.

## 5. Cấu hình Resource và service name

Resource mô tả nguồn tạo telemetry. Với Java agent, service name là một trong những thuộc tính quan trọng nhất vì backend dùng nó để nhóm dữ liệu theo dịch vụ.

Các thuộc tính thường dùng:

| Environment variable | System property | Ý nghĩa |
|---|---|---|
| OTEL_SERVICE_NAME | otel.service.name | Tên logic của dịch vụ |
| OTEL_RESOURCE_ATTRIBUTES | otel.resource.attributes | Các resource attributes bổ sung |

Ví dụ:

~~~bash
OTEL_SERVICE_NAME=order-service
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=production,service.version=1.4.2
~~~

Hoặc:

~~~bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=order-service \
  -Dotel.resource.attributes=service.namespace=commerce,deployment.environment.name=production,service.version=1.4.2 \
  -jar application.jar
~~~

otel.service.name có ưu tiên cao hơn thuộc tính service.name được khai báo bên trong otel.resource.attributes. Vì vậy, hãy đặt tên dịch vụ chính ở một nơi rõ ràng và tránh khai báo hai giá trị khác nhau.

Resource attributes cần ổn định theo dịch vụ hoặc instance. Không đưa request ID, user ID, order ID hay dữ liệu thay đổi theo từng request vào resource vì chúng không mô tả nguồn telemetry ở cấp dịch vụ và có thể làm tăng cardinality.

## 6. Cấu hình OTLP exporter

Java agent có thể xuất traces, metrics và logs bằng OTLP đến OpenTelemetry Collector hoặc một endpoint tương thích. Các thuộc tính chính:

| Environment variable | System property | Ý nghĩa |
|---|---|---|
| OTEL_TRACES_EXPORTER | otel.traces.exporter | Exporter cho traces |
| OTEL_METRICS_EXPORTER | otel.metrics.exporter | Exporter cho metrics |
| OTEL_LOGS_EXPORTER | otel.logs.exporter | Exporter cho logs |
| OTEL_EXPORTER_OTLP_PROTOCOL | otel.exporter.otlp.protocol | Giao thức OTLP |
| OTEL_EXPORTER_OTLP_ENDPOINT | otel.exporter.otlp.endpoint | Endpoint chung cho các tín hiệu |
| OTEL_EXPORTER_OTLP_TRACES_ENDPOINT | otel.exporter.otlp.traces.endpoint | Endpoint riêng cho traces |
| OTEL_EXPORTER_OTLP_METRICS_ENDPOINT | otel.exporter.otlp.metrics.endpoint | Endpoint riêng cho metrics |
| OTEL_EXPORTER_OTLP_LOGS_ENDPOINT | otel.exporter.otlp.logs.endpoint | Endpoint riêng cho logs |

Các exporter thường gặp gồm otlp, console và none; traces có thể hỗ trợ exporter khác như zipkin, metrics có thể hỗ trợ prometheus. Giá trị được hỗ trợ tùy tín hiệu và phiên bản. Dùng none để tắt export của một tín hiệu khi cần.

### 6.1. Chọn giao thức

OTLP phổ biến có hai lựa chọn:

- grpc: truyền qua gRPC, thường dùng cổng 4317 của Collector.
- http/protobuf: truyền OTLP bằng HTTP với protobuf, thường dùng cổng 4318.

OpenTelemetry Java agent phiên bản 2.x dùng http/protobuf làm giao thức mặc định. Cấu hình SDK autoconfigure độc lập có thể có mặc định khác. Để tránh phụ thuộc vào mặc định theo phiên bản hoặc loại phân phối, hãy đặt rõ protocol trong cấu hình triển khai.

Ví dụ dùng HTTP/protobuf:

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
~~~

Với endpoint chung ở dạng base URL, HTTP exporter thêm đường dẫn theo tín hiệu, ví dụ /v1/traces, /v1/metrics và /v1/logs.

Nếu cấu hình endpoint riêng cho từng tín hiệu bằng HTTP/protobuf, hãy cung cấp đường dẫn đầy đủ:

~~~bash
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://otel-collector:4318/v1/traces
OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://otel-collector:4318/v1/metrics
OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=http://otel-collector:4318/v1/logs
~~~

Endpoint riêng theo tín hiệu có ưu tiên cao hơn endpoint chung. Với gRPC, thường dùng địa chỉ gốc của Collector và không thêm đường dẫn HTTP theo tín hiệu.

### 6.2. Cấu hình headers, timeout và compression

Một số thuộc tính exporter bổ sung:

| Environment variable | System property | Mục đích |
|---|---|---|
| OTEL_EXPORTER_OTLP_HEADERS | otel.exporter.otlp.headers | Headers dùng chung cho các tín hiệu |
| OTEL_EXPORTER_OTLP_TRACES_HEADERS | otel.exporter.otlp.traces.headers | Headers riêng cho traces |
| OTEL_EXPORTER_OTLP_TIMEOUT | otel.exporter.otlp.timeout | Thời gian chờ export, tính bằng mili giây |
| OTEL_EXPORTER_OTLP_COMPRESSION | otel.exporter.otlp.compression | Nén payload, ví dụ gzip |

Headers thường được khai báo dưới dạng các cặp key=value phân tách bằng dấu phẩy. Endpoint có xác thực có thể cần token hoặc API key, nhưng không ghi secret trực tiếp vào file cấu hình được commit, Docker image hay log. Hãy lấy giá trị từ secret manager hoặc cơ chế secret của nền tảng triển khai.

Nếu dùng HTTPS hoặc mTLS, cấu hình chứng chỉ và khóa theo thuộc tính exporter tương ứng. Đảm bảo trust chain, hostname và quyền đọc file chứng chỉ đúng với tiến trình Java.

## 7. Cấu hình sampling

Sampling quyết định trace nào được ghi nhận. Java agent hỗ trợ cấu hình sampler bằng các thuộc tính:

| Environment variable | System property | Ý nghĩa |
|---|---|---|
| OTEL_TRACES_SAMPLER | otel.traces.sampler | Loại sampler |
| OTEL_TRACES_SAMPLER_ARG | otel.traces.sampler.arg | Tham số của sampler nếu có |

Một số giá trị thường dùng:

| Sampler | Ý nghĩa |
|---|---|
| always_on | Ghi nhận mọi trace mới |
| always_off | Không ghi nhận trace mới |
| traceidratio | Chọn theo tỷ lệ trace ID |
| parentbased_always_on | Giữ quyết định theo parent, root dùng always_on |
| parentbased_always_off | Giữ quyết định theo parent, root dùng always_off |
| parentbased_traceidratio | Giữ quyết định theo parent, root dùng tỷ lệ trace ID |

Ví dụ chọn khoảng 10% trace gốc:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

Tỷ lệ nằm trong khoảng từ 0 đến 1. Với parent-based sampler, các span con tiếp tục theo quyết định của parent theo nhánh tương ứng. Cấu hình này giúp giữ tính nhất quán của trace xuyên dịch vụ khi context được propagation đúng.

Không chọn tỷ lệ chỉ dựa trên mong muốn giảm chi phí. Hãy cân nhắc lưu lượng, chi phí lưu trữ, nhu cầu điều tra lỗi hiếm, chính sách sampling tại Collector và việc trace có thể bị loại ở head sampler trước khi Collector nhận dữ liệu.

## 8. Cấu hình propagator

Propagator xác định định dạng context được inject vào HTTP headers, gRPC metadata hoặc message headers và được extract ở phía nhận.

Biến thường dùng:

~~~bash
OTEL_PROPAGATORS=tracecontext,baggage
~~~

Giá trị tracecontext bật W3C Trace Context; baggage bật W3C Baggage. Các lựa chọn khác như b3, b3multi, jaeger hoặc xray có thể được hỗ trợ tùy phiên bản và thư viện.

Khi các dịch vụ dùng chung chuẩn W3C, tracecontext,baggage thường là lựa chọn phù hợp. Không bật thêm định dạng chỉ vì có thể; nhiều propagator có thể làm tăng độ phức tạp khi hệ thống nhận header từ nhiều nguồn.

Baggage có thể được truyền qua nhiều dịch vụ. Không đưa token, mật khẩu, session cookie hoặc dữ liệu cá nhân nhạy cảm vào baggage. Hãy kiểm soát trường được phép truyền và giới hạn kích thước.

## 9. Bật và tắt instrumentation

Java agent thường bật các instrumentation được hỗ trợ theo mặc định. Nếu cần giới hạn phạm vi, có thể tắt instrumentation cụ thể hoặc chuyển sang mô hình bật có chọn lọc.

Tắt một instrumentation:

~~~bash
OTEL_INSTRUMENTATION_JDBC_ENABLED=false
~~~

Tương đương system property:

~~~bash
-Dotel.instrumentation.jdbc.enabled=false
~~~

Có thể tắt instrumentation mặc định rồi bật một số loại cần thiết:

~~~bash
OTEL_INSTRUMENTATION_COMMON_DEFAULT_ENABLED=false
OTEL_INSTRUMENTATION_SPRING_WEBMVC_ENABLED=true
OTEL_INSTRUMENTATION_JDBC_ENABLED=true
~~~

Tên spring-webmvc trong system property được đổi thành SPRING_WEBMVC trong environment variable. Hãy tra đúng tên instrumentation trong danh sách hỗ trợ của bản agent.

Chế độ bật có chọn lọc là cấu hình nâng cao. Một instrumentation có thể phụ thuộc instrumentation khác để hoạt động đúng. Nếu tắt mặc định, cần kiểm tra các phụ thuộc chuyển tiếp và kiểm thử toàn bộ luồng request. Với đa số ứng dụng, chỉ tắt instrumentation gây trùng lặp hoặc không cần thiết sẽ ít rủi ro hơn việc tắt tất cả rồi bật lại từng phần.

## 10. Thuộc tính riêng của Java agent

Ngoài các thuộc tính SDK, Java agent có một số cấu hình riêng:

| Environment variable | System property | Ý nghĩa |
|---|---|---|
| OTEL_JAVAAGENT_CONFIGURATION_FILE | otel.javaagent.configuration-file | Đường dẫn file Java properties |
| OTEL_JAVAAGENT_DEBUG | otel.javaagent.debug | Bật log debug của agent |
| OTEL_JAVAAGENT_EXTENSIONS | otel.javaagent.extensions | Nạp extension JAR hoặc thư mục chứa JAR |
| OTEL_JAVAAGENT_LOGGING | otel.javaagent.logging | Cách xuất log nội bộ của agent |
| OTEL_JAVAAGENT_ENABLED | otel.javaagent.enabled | Bật hoặc tắt agent |

Có thể bật debug khi điều tra lỗi khởi tạo:

~~~bash
OTEL_JAVAAGENT_DEBUG=true
~~~

Log debug có thể rất chi tiết và tạo nhiều đầu ra. Chỉ bật trong thời gian chẩn đoán có kiểm soát, tránh để chế độ này kéo dài trong production.

Java agent hỗ trợ các chế độ log như simple, none và application tùy phiên bản. Chế độ application có thể chuyển log nội bộ của agent sang logging framework của ứng dụng; cần kiểm thử classloader và cấu hình logging của ứng dụng trước khi dùng ở production.

Extension cho phép bổ sung instrumentation hoặc thành phần tùy chỉnh. Chỉ nạp extension đã được kiểm tra nguồn gốc, phiên bản và tính tương thích với agent. Extension chạy trong cùng tiến trình ứng dụng nên có thể ảnh hưởng hiệu năng, classloading và bảo mật.

## 11. Sử dụng file Java properties

Khi có nhiều thuộc tính, có thể gom chúng vào một file .properties:

~~~properties
otel.service.name=order-service
otel.resource.attributes=service.namespace=commerce,deployment.environment.name=production,service.version=1.4.2

otel.traces.exporter=otlp
otel.metrics.exporter=otlp
otel.logs.exporter=otlp

otel.exporter.otlp.protocol=http/protobuf
otel.exporter.otlp.endpoint=http://otel-collector:4318

otel.traces.sampler=parentbased_traceidratio
otel.traces.sampler.arg=0.10
otel.propagators=tracecontext,baggage
~~~

Giả sử file được lưu ở /etc/otel/agent.properties, có thể nạp bằng system property:

~~~bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.javaagent.configuration-file=/etc/otel/agent.properties \
  -jar application.jar
~~~

Hoặc dùng environment variable:

~~~bash
OTEL_JAVAAGENT_CONFIGURATION_FILE=/etc/otel/agent.properties
~~~

File cấu hình cần được đóng gói hoặc mount vào container với quyền đọc phù hợp. Không đặt secret trực tiếp trong file nếu file có thể được lưu trong source control hoặc phân phối rộng.

## 12. Ví dụ triển khai bằng environment variables

Ví dụ một ứng dụng Spring Boot chạy trong container và xuất cả ba tín hiệu đến Collector bằng HTTP/protobuf:

~~~yaml
services:
  order-service:
    image: example/order-service:1.4.2
    environment:
      JAVA_TOOL_OPTIONS: "-javaagent:/opt/otel/opentelemetry-javaagent.jar"
      OTEL_SERVICE_NAME: "order-service"
      OTEL_RESOURCE_ATTRIBUTES: "service.namespace=commerce,deployment.environment.name=production,service.version=1.4.2"
      OTEL_TRACES_EXPORTER: "otlp"
      OTEL_METRICS_EXPORTER: "otlp"
      OTEL_LOGS_EXPORTER: "otlp"
      OTEL_EXPORTER_OTLP_PROTOCOL: "http/protobuf"
      OTEL_EXPORTER_OTLP_ENDPOINT: "http://otel-collector:4318"
      OTEL_TRACES_SAMPLER: "parentbased_traceidratio"
      OTEL_TRACES_SAMPLER_ARG: "0.10"
      OTEL_PROPAGATORS: "tracecontext,baggage"
~~~

Đây là đoạn cấu hình minh họa phần environment của container. Image cần có agent JAR tại đúng đường dẫn và Collector cần có receiver OTLP HTTP đang lắng nghe ở địa chỉ được cấu hình. Tên service trong network container phải phân giải được từ order-service.

Nếu triển khai bằng Kubernetes, các biến môi trường có thể được khai báo trong Deployment, ConfigMap hoặc Secret. Dùng ConfigMap cho cấu hình không nhạy cảm và Secret cho thông tin xác thực. Không lưu token exporter trong manifest công khai.

## 13. Tối ưu batch và chu kỳ export

Khi lưu lượng tăng, có thể cần điều chỉnh batch processor và metric reader. Một số thuộc tính thường dùng:

| Environment variable | System property | Tác động |
|---|---|---|
| OTEL_BSP_SCHEDULE_DELAY | otel.bsp.schedule.delay | Khoảng thời gian giữa các lần export batch span, mili giây |
| OTEL_BSP_MAX_QUEUE_SIZE | otel.bsp.max.queue.size | Số span tối đa chờ trong queue |
| OTEL_BSP_MAX_EXPORT_BATCH_SIZE | otel.bsp.max.export.batch.size | Số span tối đa trong một batch |
| OTEL_BSP_EXPORT_TIMEOUT | otel.bsp.export.timeout | Thời gian tối đa cho một lần export |
| OTEL_METRIC_EXPORT_INTERVAL | otel.metric.export.interval | Khoảng thời gian giữa các lần export metric, mili giây |

Không tăng queue vô hạn để che lỗi exporter hoặc Collector. Nếu backend không nhận kịp, queue lớn có thể làm tăng bộ nhớ và chỉ trì hoãn việc mất dữ liệu. Hãy xem xét throughput, thời gian export, timeout, retry, dung lượng heap và khả năng xử lý của Collector.

Các thuộc tính này thường được đọc lúc khởi tạo SDK. Thay đổi biến môi trường sau khi JVM đã chạy không đồng nghĩa SDK sẽ tự động nạp lại cấu hình; thông thường cần khởi động lại tiến trình để áp dụng.

## 14. Java agent và Spring Boot starter

Java agent và OpenTelemetry Spring Boot starter đều có thể tự động cấu hình SDK và instrument ứng dụng theo cách riêng. Khi chọn giải pháp, hãy xác định rõ thành phần nào chịu trách nhiệm tạo SDK, cấu hình exporter và cài instrumentation.

Một số nguyên tắc:

- Dùng Java agent nếu muốn gắn instrumentation từ ngoài ứng dụng bằng -javaagent.
- Dùng Spring Boot starter nếu muốn tích hợp theo cơ chế dependency và cấu hình của Spring.
- Tránh vô tình nạp hai bộ tự động cấu hình SDK hoặc instrumentation cùng lúc.
- Nếu cần instrumentation thủ công, có thể dùng OpenTelemetry API phù hợp với mô hình agent đã chọn.
- Kiểm tra trace thực tế để phát hiện span trùng hoặc hai pipeline exporter cùng gửi dữ liệu.

Nếu ứng dụng đã tự khởi tạo SDK trong code, cần hiểu cách global OpenTelemetry instance được chọn và cách agent tương tác với SDK đó. Không tạo thêm SDK chỉ để thử một cấu hình exporter khác mà không kiểm tra lifecycle và provider.

## 15. Cấu hình khai báo bằng YAML và khác biệt phiên bản

Các phiên bản Java agent mới cũng có hướng cấu hình khai báo bằng YAML qua thuộc tính otel.config.file. Tài liệu hiện hành ghi nhận hỗ trợ trong Java agent từ phiên bản 2.26.0 và tính năng này vẫn ở trạng thái experimental. Đây là một cơ chế khác với file Java properties được nạp bằng otel.javaagent.configuration-file.

Khi dùng cấu hình khai báo, cần kiểm tra schema và danh sách tính năng hỗ trợ đúng với phiên bản agent. Không giả định mọi biến môi trường hoặc thuộc tính hệ thống cũ đều tự động được ánh xạ vào YAML. Nếu triển khai đang dùng environment variables và system properties, tiếp tục dùng các tên OTEL_* tương ứng cho đến khi có kế hoạch chuyển đổi và kiểm thử riêng.

Luôn pin phiên bản agent và đọc release notes khi nâng cấp. Cấu hình mặc định, instrumentation được hỗ trợ, tên thuộc tính và cách tích hợp có thể thay đổi theo phiên bản.

## 16. Chẩn đoán lỗi cấu hình

| Biểu hiện | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Không có telemetry | Agent JAR không được nạp hoặc sai đường dẫn | Kiểm tra -javaagent, JAVA_TOOL_OPTIONS và log khởi động |
| Service name là unknown_service | Chưa đặt service name hoặc cấu hình bị ghi đè | Kiểm tra OTEL_SERVICE_NAME và -Dotel.service.name |
| Collector không nhận dữ liệu | Sai endpoint, protocol, port hoặc receiver | Đối chiếu cổng 4317/4318 và cấu hình receiver |
| HTTP exporter báo lỗi đường dẫn | Endpoint riêng thiếu /v1/traces, /v1/metrics hoặc /v1/logs | Kiểm tra endpoint theo từng tín hiệu |
| Gửi được traces nhưng thiếu metrics | Exporter metrics bị tắt hoặc reader không được cấu hình | Kiểm tra OTEL_METRICS_EXPORTER và metric pipeline |
| Không thấy logs | Chưa có log bridge/instrumentation phù hợp hoặc logs exporter bị tắt | Kiểm tra hỗ trợ logging và OTEL_LOGS_EXPORTER |
| Không thấy span của một thư viện | Instrumentation bị disable hoặc thư viện không được hỗ trợ | Kiểm tra tên instrumentation và phiên bản |
| Có span trùng | Agent và starter/manual instrumentation cùng tạo span | Kiểm tra các cơ chế instrumentation đang nạp |
| Một số service không nối cùng trace | Propagator hoặc header bị mất ở proxy/gateway | Kiểm tra OTEL_PROPAGATORS và header traceparent |
| Thay đổi biến môi trường nhưng không có hiệu lực | SDK đã khởi tạo trước khi thay đổi | Khởi động lại JVM và kiểm tra nguồn ưu tiên |
| Giá trị file properties không được dùng | System property hoặc environment variable ghi đè | Kiểm tra thứ tự ưu tiên |

Khi cần chẩn đoán sâu, có thể bật OTEL_JAVAAGENT_DEBUG trong thời gian ngắn. Sau khi xác định lỗi, tắt debug và giữ log ở mức phù hợp.

## 17. Bảo mật và vận hành cấu hình

Các thuộc tính cấu hình có thể chứa endpoint, headers xác thực, đường dẫn chứng chỉ và resource metadata. Hãy quản lý chúng như một phần của cấu hình runtime:

- Không commit token hoặc API key vào source control.
- Không ghi headers xác thực vào log khởi động.
- Dùng Secret hoặc secret manager để cấp thông tin xác thực.
- Hạn chế quyền đọc file cấu hình và chứng chỉ.
- Dùng TLS khi telemetry đi qua mạng không tin cậy.
- Không đưa dữ liệu cá nhân hoặc định danh động vào resource attributes.
- Giới hạn quyền truy cập Collector và backend theo môi trường.
- Theo dõi lỗi export và dung lượng queue để phát hiện mất telemetry.

Không coi trace ID, baggage hoặc metadata do client gửi là dữ liệu xác thực. Các trường propagation phục vụ quan sát và cần được lọc theo trust boundary.

## 18. Quy trình áp dụng cho ứng dụng Java/Spring Boot

Một quy trình triển khai có thể thực hiện theo thứ tự:

1. Chọn phiên bản Java agent và cố định JAR trong image hoặc thư mục triển khai.
2. Gắn agent bằng -javaagent hoặc JAVA_TOOL_OPTIONS.
3. Đặt service name và resource attributes theo môi trường.
4. Chọn exporter và protocol tương thích với receiver của Collector.
5. Cấu hình endpoint chung hoặc endpoint riêng cho từng tín hiệu.
6. Chọn sampler phù hợp với lưu lượng và chiến lược lưu trace.
7. Cấu hình propagator thống nhất giữa các dịch vụ.
8. Chỉ tắt instrumentation khi có lý do rõ ràng và đã kiểm tra phụ thuộc.
9. Kiểm tra startup logs, resource, traces, metrics và logs tại backend.
10. Kiểm tra một request xuyên dịch vụ để xác nhận trace context được truyền đúng.
11. Kiểm tra lỗi exporter, timeout, TLS và quyền truy cập secret.
12. Ghi lại nguồn cấu hình có thẩm quyền để tránh override ngoài dự kiến.

## Tài liệu tham khảo

- [OpenTelemetry Java agent — Getting started](https://opentelemetry.io/docs/zero-code/java/agent/getting-started/)
- [OpenTelemetry Java agent — Configuration](https://opentelemetry.io/docs/zero-code/java/agent/configuration/)
- [OpenTelemetry Java agent — Suppressing specific instrumentation](https://opentelemetry.io/docs/zero-code/java/agent/disable/)
- [OpenTelemetry Java SDK — Configure the SDK](https://opentelemetry.io/docs/languages/java/configuration/)
- [OpenTelemetry Java agent — Declarative configuration](https://opentelemetry.io/docs/zero-code/java/agent/declarative-configuration/)

## Kết luận

OpenTelemetry Java agent được nạp bằng -javaagent và nhận cấu hình từ system properties, environment variables hoặc file Java properties. System properties có ưu tiên cao nhất, tiếp theo là environment variables rồi đến file cấu hình. Các biến OTEL_* thường được tạo bằng cách viết hoa tên system property và thay dấu chấm, dấu gạch ngang bằng dấu gạch dưới. Khi triển khai Spring Boot, hãy cấu hình rõ service resource, OTLP protocol/endpoint, exporter, sampler và propagator; kiểm tra instrumentation theo thư viện và tránh nạp hai cơ chế tự động cấu hình cùng lúc. Pin phiên bản agent, bảo vệ secret và xác minh toàn bộ đường đi đến Collector để cấu hình có thể vận hành ổn định.
