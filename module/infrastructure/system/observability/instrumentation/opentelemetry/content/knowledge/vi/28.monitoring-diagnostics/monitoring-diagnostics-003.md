# Log nội bộ và tùy chọn chẩn đoán của Java agent

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt log nội bộ của OpenTelemetry Java Agent, log ứng dụng, telemetry Logs và log của Collector.
- Chọn chế độ log nội bộ simple, application hoặc none phù hợp với môi trường.
- Bật otel.javaagent.debug có thời hạn để điều tra quá trình khởi tạo và instrumentation.
- Hiểu thứ tự ưu tiên cấu hình giữa JVM system properties, environment variables và configuration file.
- Dùng các tùy chọn otel.instrumentation.* để khoanh vùng lỗi do một instrumentation cụ thể.
- Chẩn đoán lỗi agent không được nạp, không tạo span, không export telemetry hoặc làm tăng overhead.
- Kiểm tra OTLP protocol, endpoint, port, Collector và backend theo từng chặng.
- Thu thập log chẩn đoán có kiểm soát, bảo vệ secrets và khôi phục cấu hình production sau điều tra.

## Bối cảnh

Bài thuộc chương **Giám sát và chẩn đoán** trong module **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**. Module hướng dẫn tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot để thu thập traces, metrics và logs có ngữ cảnh thống nhất, thiết kế spans, propagation, sampling, semantic conventions và xuất telemetry qua Collector để chẩn đoán luồng yêu cầu xuyên dịch vụ.

OpenTelemetry Java Agent can thiệp vào JVM lúc khởi động để instrument các thư viện và framework được hỗ trợ. Khi agent gặp lỗi cấu hình, không nhận diện được thư viện, không khởi tạo được exporter hoặc không thể gửi dữ liệu, log nội bộ là một trong những nguồn đầu tiên giúp xác định vấn đề.

Một ứng dụng có thể có nhiều loại log cùng lúc. Log nội bộ của agent mô tả hoạt động của chính agent; log ứng dụng mô tả nghiệp vụ; OpenTelemetry Logs là signal được export; Collector logs mô tả receiver, processor và exporter ở tầng Collector. Các nguồn này có thể cùng ghi ra console nhưng không có cùng mục đích hoặc cùng pipeline.

## 1. Phân biệt các loại log khi chẩn đoán

| Nguồn | Nội dung thường gặp | Nơi quan sát | Dùng để trả lời |
|---|---|---|---|
| Java Agent internal logs | Agent startup, cấu hình, instrumentation được nạp, cảnh báo và lỗi khởi tạo | JVM stderr hoặc logger của ứng dụng tùy logging mode | Agent có được nạp và hoạt động không? |
| Application logs | Request, business event, exception và trạng thái nghiệp vụ | Console, file, log backend | Ứng dụng đang gặp lỗi nghiệp vụ nào? |
| OpenTelemetry Logs signal | LogRecord có Resource, Severity, Body, Attributes và có thể có TraceId/SpanId | OTLP Logs exporter và log backend | Log đã được export như telemetry chưa? |
| Collector logs | Receiver bind, processor, exporter, retry, TLS và pipeline errors | Collector stdout/stderr hoặc log backend | Collector có nhận và chuyển tiếp telemetry không? |
| Backend/platform logs | Ingestion, authorization, quota, retention và storage errors | Backend control plane hoặc audit logs | Hệ thống đích có nhận và lưu dữ liệu không? |

**Không đồng nhất Java Agent internal logs với OpenTelemetry Logs signal.** Agent có thể ghi thông báo ra stderr hoặc chuyển thông báo nội bộ qua SLF4J, nhưng điều đó không tự có nghĩa những thông báo này được export thành LogRecord qua OTLP. Tương tự, ứng dụng có thể ghi log ra console mà không cấu hình Logs SDK/appender.

### 1.1. Sơ đồ đường đi khi điều tra

```mermaid
flowchart LR
    A[JVM startup] --> B[Java Agent internal logs]
    B --> C[Application logging backend]
    A --> D[Auto instrumentation]
    D --> E[OpenTelemetry SDK]
    E --> F[OTLP exporter]
    F --> G[Collector]
    G --> H[Telemetry backend]
    I[Application business logs] --> C
    I -. optional log bridge .-> E
```

Nhánh từ application logs sang OpenTelemetry SDK chỉ tồn tại khi có logging bridge/appender được cấu hình. Đường agent internal logs sang application logger cũng phụ thuộc otel.javaagent.logging=application; mặc định agent dùng chế độ simple.

## 2. Chọn chế độ log nội bộ của Java Agent

Thuộc tính otel.javaagent.logging điều khiển cách agent ghi **log của chính nó**. Có thể đặt bằng JVM system property hoặc environment variable:

| System property | Environment variable | Ý nghĩa |
|---|---|---|
| otel.javaagent.logging=simple | OTEL_JAVAAGENT_LOGGING=simple | Ghi log agent ra standard error (stderr). Đây là chế độ mặc định; chỉ log mức INFO trở lên được in trong chế độ này. |
| otel.javaagent.logging=application | OTEL_JAVAAGENT_LOGGING=application | Thử chuyển log nội bộ của agent qua SLF4J logger của ứng dụng. Logging configuration của ứng dụng có thể điều khiển mức log/đích ghi. |
| otel.javaagent.logging=none | OTEL_JAVAAGENT_LOGGING=none | Tắt toàn bộ log nội bộ của agent, kể cả thông báo phiên bản. |

### 2.1. Khi nào dùng simple?

Simple là điểm bắt đầu tốt khi kiểm tra agent startup. Log đi ra stderr, do đó thường quan sát được qua:

- Terminal khi chạy ứng dụng trực tiếp.
- docker logs khi chạy container.
- kubectl logs khi ứng dụng chạy trong Kubernetes.
- Journal hoặc log collector của service manager khi stderr được redirect.

Chế độ này ít phụ thuộc vào logging framework, classloader và cấu hình Logback/Log4j của ứng dụng.

### 2.2. Khi nào dùng application?

Application yêu cầu agent chuyển log nội bộ qua SLF4J của ứng dụng. Cách này có thể hữu ích nếu tổ chức muốn gom startup diagnostics vào cùng nơi lưu application logs và dùng một logging configuration chung.

Tuy nhiên, việc chuyển log phụ thuộc cách ứng dụng đóng gói logger, classloader và thời điểm khởi tạo logging framework. Tài liệu Java Agent khuyến nghị kiểm thử mode này trước khi đưa vào production; nó phù hợp nhất với ứng dụng một JAR đơn giản và hỗ trợ cả Spring Boot, nhưng môi trường nhiều classloader có thể phức tạp hơn.

Nếu log agent biến mất sau khi chuyển sang application, hãy quay lại simple để kiểm tra. Không kết luận agent không chạy chỉ vì appender/filter của ứng dụng không hiển thị log nội bộ.

### 2.3. Vì sao tránh none khi đang điều tra?

None làm agent im lặng hoàn toàn, kể cả thông báo phiên bản. Điều này có thể che mất dấu hiệu agent không khởi tạo được hoặc cấu hình sai. Chỉ dùng khi đã có cơ chế quan sát khác và có chủ đích giảm log; không dùng để xử lý một lỗi startup chưa rõ nguyên nhân.

## 3. Bật debug logging có kiểm soát

Thuộc tính chẩn đoán chính:

| System property | Environment variable | Giá trị bật |
|---|---|---|
| otel.javaagent.debug | OTEL_JAVAAGENT_DEBUG | true |

Ví dụ khởi chạy:

```bash
java \
  -Dotel.javaagent.logging=simple \
  -Dotel.javaagent.debug=true \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=orders-api \
  -Dotel.traces.exporter=otlp \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4318 \
  -Dotel.exporter.otlp.protocol=http/protobuf \
  -jar app.jar
```

Otel.javaagent.debug=true tạo log rất chi tiết. Nó hữu ích để xem agent khởi tạo, nạp cấu hình và các vấn đề instrumentation, nhưng có thể làm tăng CPU, I/O, dung lượng log và ảnh hưởng hiệu năng. Bật trong một cửa sổ điều tra ngắn, thu thập đủ bằng chứng, sau đó tắt và khởi động lại ứng dụng theo quy trình triển khai.

### 3.1. Bật qua environment variables

```bash
OTEL_JAVAAGENT_LOGGING=simple \
OTEL_JAVAAGENT_DEBUG=true \
OTEL_SERVICE_NAME=orders-api \
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

Trong Kubernetes, có thể đặt tạm thời:

```yaml
env:
  - name: OTEL_JAVAAGENT_LOGGING
    value: simple
  - name: OTEL_JAVAAGENT_DEBUG
    value: "true"
```

Java Agent đọc các tùy chọn này lúc JVM khởi động. Thay đổi environment variable của Deployment không làm process JVM đang chạy tự nạp lại; cần rollout/restart Pod để áp dụng.

### 3.2. Chỉ thu thập những gì cần

Trước khi bật debug, xác định câu hỏi cần trả lời:

- Agent có được nạp không?
- Instrumentation của Spring MVC, JDBC hoặc HTTP client có được kích hoạt không?
- SDK có khởi tạo exporter không?
- Exporter có kết nối đến Collector không?
- Có lỗi classloader, bytecode transformation hoặc dependency conflict không?

Không cần giữ debug logs liên tục sau khi đã xác định được nguyên nhân. Khi gửi log cho người khác hỗ trợ, rà soát token, endpoint nội bộ, đường dẫn file, class names và thông tin request có thể nhạy cảm.

## 4. Thứ tự ưu tiên cấu hình

Java Agent có thể nhận cấu hình từ nhiều nguồn. Thứ tự ưu tiên từ cao xuống thấp:

1. JVM system properties (-D...).
2. Environment variables.
3. Java properties configuration file.
4. Properties được cung cấp qua AutoConfigurationCustomizer.addPropertiesSupplier() SPI.

Nếu cùng một key có nhiều giá trị, system property có độ ưu tiên cao hơn. Đây là nguyên nhân phổ biến khiến thay environment variable nhưng kết quả không đổi: một -D cũ trong startup script vẫn đang ghi đè.

### 4.1. Kiểm tra config file

Có thể chỉ định Java properties file bằng:

```bash
java \
  -Dotel.javaagent.configuration-file=/etc/orders/otel.properties \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar app.jar
```

Hoặc dùng environment variable OTEL_JAVAAGENT_CONFIGURATION_FILE. Ví dụ nội dung file:

```properties
otel.service.name=orders-api
otel.traces.exporter=otlp
otel.exporter.otlp.endpoint=http://otel-collector:4318
otel.exporter.otlp.protocol=http/protobuf
otel.instrumentation.jdbc.enabled=true
```

Đường dẫn phải đọc được bởi user chạy JVM. Tránh commit credentials hoặc secret vào file cấu hình. Nếu có nhiều nguồn cấu hình, ghi nhận nguồn cuối cùng của từng key để tránh điều tra nhầm.

### 4.2. Quy đổi system property sang environment variable

Với các tùy chọn có hỗ trợ cả hai cách, quy tắc thông thường:

- Chuyển tên system property thành chữ hoa.
- Thay dấu chấm và dấu gạch nối bằng dấu gạch dưới.

Ví dụ:

| System property | Environment variable |
|---|---|
| otel.service.name | OTEL_SERVICE_NAME |
| otel.javaagent.debug | OTEL_JAVAAGENT_DEBUG |
| otel.instrumentation.common.default-enabled | OTEL_INSTRUMENTATION_COMMON_DEFAULT_ENABLED |
| otel.instrumentation.jdbc.enabled | OTEL_INSTRUMENTATION_JDBC_ENABLED |

Không tự suy ra tên cho một property tùy biến nếu tài liệu của property không xác nhận nó hỗ trợ environment variable. Đặc biệt, các tùy chọn riêng của agent và các tùy chọn SDK có thể có phạm vi cấu hình khác nhau.

### 4.3. Tùy chọn agent cần đặt ở startup

Các thuộc tính như otel.javaagent.debug và otel.javaagent.logging là tùy chọn riêng của agent. Với declarative configuration của các phiên bản agent hỗ trợ, chúng vẫn cần được đặt qua system property hoặc environment variable vì được xử lý trước khi file declarative được đọc. Không đưa chúng vào YAML declarative rồi kỳ vọng agent sẽ tự áp dụng.

## 5. Khoanh vùng instrumentation

Java Agent instrument nhiều thư viện để tạo span tự động. Khi một thư viện gây lỗi, tạo quá nhiều span hoặc làm tăng overhead, có thể tắt instrumentation tương ứng để kiểm tra giả thuyết.

### 5.1. Tắt một instrumentation cụ thể

Ví dụ tắt JDBC instrumentation:

```bash
java \
  -Dotel.instrumentation.jdbc.enabled=false \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar app.jar
```

Hoặc dùng OTEL_INSTRUMENTATION_JDBC_ENABLED=false.

Chỉ tắt đúng instrumentation đang nghi ngờ, sau đó so sánh:

- Thời gian startup.
- CPU và memory.
- Số lượng spans.
- Application behavior và lỗi runtime.
- Trace completeness ở các service liên quan.

Nếu lỗi biến mất sau khi tắt một instrumentation, đó là bằng chứng khoanh vùng chứ chưa phải kết luận cuối cùng. Có thể có xung đột với framework version, agent version hoặc một instrumentation phụ thuộc.

### 5.2. Tắt toàn bộ auto-instrumentation mặc định

Thuộc tính:

```text
otel.instrumentation.common.default-enabled=false
```

Cho phép tắt các instrumentation mặc định và bật lại từng cái bằng:

```text
otel.instrumentation.[name].enabled=true
```

Ví dụ minh họa:

```bash
java \
  -Dotel.instrumentation.common.default-enabled=false \
  -Dotel.instrumentation.opentelemetry-api.enabled=true \
  -Dotel.instrumentation.opentelemetry-instrumentation-annotations.enabled=true \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar app.jar
```

Đây là cách cấu hình nâng cao, không phải lựa chọn mặc định cho mọi ứng dụng. Một số instrumentation dựa vào instrumentation khác; khi bật chọn lọc, phải bật cả các dependency liên quan. Nếu chỉ muốn tắt một thư viện, dùng otel.instrumentation.[name].enabled=false thường dễ kiểm soát hơn.

### 5.3. Tắt agent hoàn toàn khác với tắt auto-instrumentation

| Thuộc tính | Phạm vi |
|---|---|
| otel.javaagent.enabled=false | Tắt Java Agent |
| otel.instrumentation.common.default-enabled=false | Tắt auto-instrumentation mặc định; vẫn có thể giữ hỗ trợ API/manual instrumentation nếu cấu hình đúng |
| otel.instrumentation.jdbc.enabled=false | Tắt riêng JDBC instrumentation |

Không dùng otel.javaagent.enabled=false nếu mục tiêu chỉ là kiểm tra một instrumentation. Khi agent bị tắt, các tính năng do agent khởi tạo cũng không còn hoạt động như trước.

## 6. Chẩn đoán theo từng giai đoạn

### 6.1. Giai đoạn 1: JVM có nạp agent không?

Kiểm tra:

- JAR tồn tại, đọc được và đúng version.
- Tham số -javaagent:/path/opentelemetry-javaagent.jar nằm trong lệnh khởi chạy JVM.
- Tham số được truyền vào đúng JVM của ứng dụng, không phải một process sidecar hoặc script wrapper khác.
- Java runtime tương thích với phiên bản agent.
- Không có hai agent version hoặc nhiều cấu hình injection cùng được thêm vào startup.

Ví dụ startup tối thiểu:

```bash
java \
  -Dotel.javaagent.logging=simple \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar app.jar
```

Nếu không thấy bất kỳ dấu hiệu startup nào, kiểm tra stderr, đường dẫn JAR và startup script. Không chuyển sang none khi đang điều tra.

### 6.2. Giai đoạn 2: Agent có nhận diện instrumentation?

Gửi một request test qua endpoint đã biết và kiểm tra trace:

- Có server span không?
- Có span của HTTP client/JDBC/message client mong đợi không?
- Tên span và attributes có hợp lý không?
- Framework/library version có nằm trong danh sách hỗ trợ của agent version hiện tại không?

Nếu chỉ thiếu span của một thư viện, kiểm tra instrumentation name và toggle của thư viện đó. Nếu thiếu toàn bộ span, xem lại agent startup, SDK initialization, sampler và exporter.

### 6.3. Giai đoạn 3: SDK có export không?

Kiểm tra cấu hình:

- OTEL_TRACES_EXPORTER, OTEL_METRICS_EXPORTER, OTEL_LOGS_EXPORTER.
- OTEL_EXPORTER_OTLP_ENDPOINT hoặc endpoint riêng từng signal.
- OTEL_EXPORTER_OTLP_PROTOCOL.
- TLS certificates, authentication headers và timeout.
- Sampler có giữ trace hay không.

Để cô lập vấn đề, có thể tạm tắt một signal exporter trong môi trường test bằng giá trị none, nhưng cần ghi lại cấu hình trước đó và phục hồi sau thử nghiệm. Không dùng việc tắt exporter làm cách xử lý lâu dài cho lỗi kết nối.

### 6.4. Giai đoạn 4: Collector có nhận và chuyển tiếp không?

Đối chiếu ba nơi:

1. Java Agent internal logs.
2. Collector logs và internal metrics.
3. Backend ingestion/error logs.

Nếu agent báo export thành công nhưng backend không có dữ liệu, kiểm tra Collector receiver, pipeline signal, processor filter, exporter endpoint và backend rejection. Nếu Collector không nhận request, kiểm tra DNS, network, port, protocol, TLS và endpoint path.

## 7. Lưu ý protocol và endpoint khi điều tra exporter

Java Agent phiên bản 2.0 trở lên dùng http/protobuf làm protocol mặc định cho OTLP; các cấu hình cũ có thể giả định gRPC. Khi cấu hình endpoint cần đảm bảo Collector đang bật đúng receiver:

| Protocol | Cổng mặc định thường gặp | Receiver tương ứng |
|---|---:|---|
| OTLP/gRPC | 4317 | otlp.protocols.grpc |
| OTLP/HTTP | 4318 | otlp.protocols.http |

Ví dụ cấu hình Java Agent v2+ gửi qua OTLP/HTTP:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318 \
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf \
OTEL_SERVICE_NAME=orders-api \
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

Nếu buộc phải dùng gRPC, đặt OTEL_EXPORTER_OTLP_PROTOCOL=grpc và xác minh receiver gRPC đang lắng nghe ở endpoint/port tương ứng. Đừng chỉ đổi port mà không đổi protocol.

Với OTLP/HTTP, endpoint tổng quát và endpoint riêng từng signal có quy tắc path khác nhau. Khi dùng OTEL_EXPORTER_OTLP_ENDPOINT, exporter tự thêm path signal theo chuẩn; nếu dùng endpoint riêng như OTEL_EXPORTER_OTLP_TRACES_ENDPOINT, hãy cung cấp URL đúng cho signal đó. Kiểm tra tài liệu exporter/version và cấu hình reverse proxy nếu có.

## 8. Đọc log chẩn đoán mà không làm lộ thông tin

Debug logs có thể chứa:

- Đường dẫn JAR, classloader và tên lớp.
- Tên package/framework và phiên bản thư viện.
- Endpoint, hostname, port hoặc thông tin TLS.
- Chi tiết lỗi và stack trace.
- Một số giá trị cấu hình hoặc metadata môi trường.

Trước khi chia sẻ log:

- Xóa access token, API key, Authorization header và password.
- Che hostname/IP nội bộ nếu không cần thiết cho người nhận.
- Rà soát URL có query chứa dữ liệu cá nhân.
- Không gửi toàn bộ environment dump của process.
- Chỉ trích đoạn liên quan đến thời điểm lỗi.
- Dùng kênh chia sẻ có quyền truy cập và thời hạn phù hợp.

Không đặt secrets trong command line nếu chúng có thể bị lộ qua process listing hoặc diagnostic bundle. Ưu tiên secret manager hoặc environment injection được bảo vệ.

## 9. Ảnh hưởng hiệu năng và cách kết thúc phiên chẩn đoán

Debug logging làm tăng khối lượng log, I/O và có thể ảnh hưởng latency/CPU. Auto-instrumentation không cần thiết cũng có thể làm tăng startup time, số lượng spans, memory allocation và export volume.

Quy trình kết thúc:

1. Lưu lại phiên bản agent, JVM, framework và cấu hình liên quan.
2. Ghi lại triệu chứng, mốc thời gian và thay đổi đã thử.
3. Tắt otel.javaagent.debug.
4. Đưa otel.javaagent.logging về simple hoặc chế độ vận hành đã được phê duyệt.
5. Khôi phục instrumentation toggles và exporters đã thay đổi.
6. Restart/rollout theo quy trình để cấu hình mới có hiệu lực.
7. Xác minh traces/metrics/logs hoạt động bình thường và debug logs không còn tăng bất thường.

Không để debug mode hoặc selective instrumentation test trở thành cấu hình production ngoài dự kiến.

## 10. Ma trận troubleshooting

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra |
|---|---|---|
| Không có log agent khi JVM start | JAR không được nạp, logging=none, stderr bị redirect hoặc logger mode không hoạt động | Kiểm tra startup command, JAR path, stderr và đặt logging=simple |
| Agent chỉ in version rồi không có span | Không có request test, instrumentation không hỗ trợ, SDK/exporter lỗi hoặc sampler loại trace | Gửi request test, bật debug tạm thời, kiểm tra instrumentation và sampler |
| Debug property không có tác dụng | Sai tên property, đặt sau -jar, biến môi trường sai hoặc cấu hình khác ghi đè | Đặt JVM option trước -jar, kiểm tra OTEL_JAVAAGENT_DEBUG và precedence |
| Đổi env nhưng giá trị không đổi | System property -D có ưu tiên cao hơn | Kiểm tra startup script và JVM args |
| Agent logs biến mất ở application mode | SLF4J binding, Logback/Log4j config hoặc classloader không tương thích | Chuyển về simple, kiểm tra application logging |
| Span thiếu ở JDBC | JDBC instrumentation bị tắt hoặc driver/DataSource không được hỗ trợ | Kiểm tra otel.instrumentation.jdbc.enabled và supported libraries |
| Có spans nhưng backend không thấy | Sampler, exporter, Collector receiver hoặc backend ingestion | Kiểm tra từng hop bằng log và metrics |
| Export lỗi connection refused | Sai DNS/port, Collector chưa bind hoặc sai protocol | Kiểm tra endpoint, OTLP receiver và network |
| HTTP 404 khi export OTLP | Endpoint path/reverse proxy sai | Kiểm tra endpoint tổng quát so với signal-specific endpoint |
| TLS handshake lỗi | CA, certificate, hostname hoặc mTLS credentials sai | Kiểm tra trust chain và certificate rotation |
| Duplicate spans | Agent được nạp hai lần, SDK/manual instrumentation chồng lấn hoặc hai agent | Kiểm tra JVM args và cấu hình tracer ownership |
| Startup chậm hoặc CPU tăng | Quá nhiều instrumentation, debug mode hoặc telemetry volume cao | Tắt debug, khoanh vùng instrumentation và đo lại |
| Log agent không xuất hiện trong OTLP Logs | Agent internal logs không phải Logs signal mặc định | Cấu hình Logs SDK/appender riêng nếu cần export |
| Sau khi tắt một instrumentation trace bị đứt | Instrumentation khác phụ thuộc instrumentation vừa tắt | Khôi phục và kiểm tra dependency trước khi bật chọn lọc |

## 11. Quy trình điều tra mẫu cho Spring Boot

Giả sử ứng dụng orders-api khởi động bình thường nhưng trace không xuất hiện trong backend:

1. Xác nhận JVM chạy đúng opentelemetry-javaagent.jar và không có agent duplicate.
2. Đặt OTEL_JAVAAGENT_LOGGING=simple để quan sát startup output.
3. Bật OTEL_JAVAAGENT_DEBUG=true trong một lần rollout test.
4. Gửi một request HTTP test có thể nhận diện.
5. Kiểm tra agent có tạo server span và các child spans dự kiến không.
6. Nếu không có span, kiểm tra supported instrumentation và các toggle otel.instrumentation.*.
7. Nếu có span nhưng không export, kiểm tra sampler, endpoint/protocol, TLS và exporter logs.
8. Kiểm tra Collector nhận đúng signal, pipeline không filter dữ liệu và exporter đến backend thành công.
9. Lưu bằng chứng đã che secrets, tắt debug và rollout lại cấu hình bình thường.

Điều quan trọng là không thay đổi đồng thời nhiều nhóm cấu hình. Thay một yếu tố mỗi lần giúp kết quả thử nghiệm có thể giải thích và hoàn nguyên.

## 12. Checklist vận hành

- [ ] Pin version Java Agent và xác nhận tương thích JVM/framework.
- [ ] Xác nhận -javaagent chỉ được nạp một lần trong đúng JVM.
- [ ] Biết agent internal logs khác application logs và OTLP Logs.
- [ ] Dùng simple khi cần startup diagnostics độc lập logging framework.
- [ ] Chỉ bật otel.javaagent.debug=true trong thời gian điều tra.
- [ ] Kiểm tra thứ tự ưu tiên system properties, environment và config file.
- [ ] Kiểm tra property được đặt trước -jar và có tên chính xác.
- [ ] Tắt instrumentation có chủ đích, hiểu dependency khi bật chọn lọc.
- [ ] Xác minh OTLP protocol, port, endpoint path và TLS.
- [ ] Đối chiếu agent logs, Collector logs/metrics và backend ingestion.
- [ ] Che secrets và dữ liệu nhạy cảm trước khi chia sẻ diagnostics.
- [ ] Tắt debug và phục hồi cấu hình sau khi kết thúc điều tra.

## Kết luận

Log nội bộ của OpenTelemetry Java Agent là nguồn chẩn đoán cho quá trình nạp agent, cấu hình và instrumentation. Dùng otel.javaagent.logging=simple để quan sát qua stderr, application khi muốn tích hợp với SLF4J của ứng dụng và none chỉ khi chủ động tắt log agent. Khi cần điều tra sâu, bật otel.javaagent.debug=true trong thời gian ngắn, kiểm tra thứ tự ưu tiên cấu hình và khoanh vùng instrumentation theo từng thư viện. Sau đó kiểm tra lần lượt SDK exporter, OTLP protocol/endpoint, Collector và backend. Luôn bảo vệ diagnostic logs, khôi phục cấu hình production và xác minh telemetry sau khi kết thúc điều tra.

## Tài liệu tham khảo

- [OpenTelemetry Java Agent — Configuration](https://opentelemetry.io/docs/zero-code/java/agent/configuration/)
- [OpenTelemetry Java Agent — Getting started and troubleshooting](https://opentelemetry.io/docs/zero-code/java/agent/getting-started/)
- [OpenTelemetry Java Agent — Suppressing specific instrumentation](https://opentelemetry.io/docs/zero-code/java/agent/disable/)
- [OpenTelemetry Java Agent — Performance](https://opentelemetry.io/docs/zero-code/java/agent/performance/)
- [OpenTelemetry Java Agent — Declarative configuration](https://opentelemetry.io/docs/zero-code/java/agent/declarative-configuration/)
