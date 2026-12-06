# Resource và instrumentation scope của bản ghi

Trong OpenTelemetry Logs, mỗi log record được gắn với hai lớp metadata giúp xác định nguồn phát: **Resource** mô tả thực thể tạo telemetry, còn **instrumentation scope** mô tả thư viện hoặc module instrumentation tạo bản ghi. Một service có thể phát logs từ nhiều scope khác nhau nhưng cùng thuộc một Resource. Phân biệt đúng hai lớp này giúp backend nhóm logs theo service/instance và xác định thành phần tạo ra từng bản ghi.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, ứng dụng Java/Spring Boot cần thu thập logs có cùng danh tính service với traces và metrics. Bài này trình bày cấu trúc ResourceLogs/ScopeLogs/LogRecord, cách cấu hình Resource trong `SdkLoggerProvider`, cách tạo Logger theo instrumentation scope, phân biệt scope với logger name của SLF4J/Logback, và cách kiểm tra metadata cùng trace correlation khi export qua Collector.

## 1. Cấu trúc dữ liệu Logs trong OpenTelemetry

OpenTelemetry tổ chức dữ liệu logs theo ba lớp chính:

1. **ResourceLogs:** nhóm log records theo Resource, tức thực thể phát telemetry.
2. **ScopeLogs:** trong một Resource, nhóm các records theo instrumentation scope.
3. **LogRecord:** một bản ghi riêng lẻ gồm thời gian, severity, body, attributes và có thể có trace/span context.

```mermaid
flowchart TD
    A[ResourceLogs] --> B[Resource attributes]
    A --> C[ScopeLogs: instrumentation scope A]
    A --> D[ScopeLogs: instrumentation scope B]
    C --> E[LogRecord 1]
    C --> F[LogRecord 2]
    D --> G[LogRecord 3]
    E --> H[Timestamp, severity, body, attributes, trace context]
    F --> I[Timestamp, severity, body, attributes, trace context]
    G --> J[Timestamp, severity, body, attributes, trace context]
```

Một Resource có thể chứa nhiều ScopeLogs. Một ScopeLogs có thể chứa nhiều LogRecords. Nhờ nhóm theo lớp, metadata dùng chung không cần được xem như dữ liệu riêng của từng event.

Ví dụ một tiến trình `checkout-api` có thể phát log từ scope `com.example.checkout`, scope của thư viện database instrumentation và scope của HTTP instrumentation. Các log records vẫn có cùng Resource nếu chúng được phát qua cùng `SdkLoggerProvider`.

## 2. Resource mô tả thực thể phát telemetry

`Resource` là tập thuộc tính mô tả nguồn tạo ra telemetry. Với logs, Resource thường đại diện cho service instance hoặc process đang chạy ứng dụng. Những thuộc tính quan trọng có thể gồm:

| Thuộc tính | Ý nghĩa | Ví dụ |
|---|---|---|
| `service.name` | Tên logic của service | `checkout-api` |
| `service.namespace` | Namespace hoặc miền nhóm service | `commerce` |
| `service.version` | Phiên bản ứng dụng/service | `2.8.0` |
| `service.instance.id` | Định danh một instance cụ thể | UUID hoặc ID do nền tảng cấp |
| `deployment.environment.name` | Môi trường triển khai | `production`, `staging` |
| `host.name` | Tên host nếu có ý nghĩa trong môi trường | `node-17` |
| `cloud.region` | Region cloud | `ap-southeast-1` |
| `k8s.namespace.name` | Kubernetes namespace | `commerce-prod` |
| `k8s.pod.name` | Pod phát telemetry | `checkout-api-7c9f...` |

Resource trả lời câu hỏi: “Log này được phát ra từ service hoặc instance nào?” Nó không mô tả request cụ thể, người dùng cụ thể hay kết quả của một operation.

### 2.1. Tạo Resource cho Java SDK

Khi ứng dụng tự cấu hình SDK, có thể tạo Resource một lần và dùng cùng các thuộc tính cho traces, metrics và logs:

```java
Resource resource = Resource.getDefault().merge(
    Resource.create(Attributes.of(
        AttributeKey.stringKey("service.name"), "checkout-api",
        AttributeKey.stringKey("service.namespace"), "commerce",
        AttributeKey.stringKey("service.version"), "2.8.0",
        AttributeKey.stringKey("deployment.environment.name"), "production"
    ))
);
```

`Resource.getDefault()` có thể chứa thuộc tính do SDK hoặc detector môi trường phát hiện, chẳng hạn process, host, OS hoặc container. `merge()` kết hợp Resource mặc định với các thuộc tính service do ứng dụng cung cấp. Nếu cùng một key xuất hiện ở cả hai Resource, kết quả phụ thuộc quy tắc merge; cần chọn nguồn có thẩm quyền cho từng thuộc tính.

Trong production, `service.name` nên ổn định giữa các replica của cùng service. `service.instance.id` phân biệt từng instance và thường lấy từ nền tảng triển khai. Không dùng request ID, trace ID hoặc user ID làm Resource attribute vì chúng thay đổi theo từng event.

### 2.2. Resource nên được tạo ở đâu?

Resource thường được xác định khi khởi tạo SDK, trước khi ứng dụng phát telemetry. Các nguồn cấu hình có thể gồm:

- Giá trị service name và version do release/deployment cung cấp.
- Environment variables như `OTEL_SERVICE_NAME` và `OTEL_RESOURCE_ATTRIBUTES` khi dùng autoconfigure hoặc agent hỗ trợ.
- Resource detectors của SDK/agent để phát hiện process, host, container hoặc Kubernetes metadata.
- Cấu hình thủ công trong factory khi ứng dụng tự quản lý SDK.

Không nên tạo Resource mới cho từng request hoặc từng log record. Nếu mỗi request tạo Resource khác nhau, dữ liệu sẽ bị phân mảnh thành nhiều nhóm Resource và khó tổng hợp theo service.

## 3. Instrumentation scope mô tả thành phần tạo log

Instrumentation scope xác định thư viện hoặc module instrumentation phát ra telemetry. Scope thường gồm:

- **Name:** tên ổn định của thư viện hoặc module instrumentation.
- **Version:** phiên bản của thành phần instrumentation nếu có.
- **Schema URL:** URL của semantic convention schema mà scope tuân theo nếu được khai báo.
- **Attributes:** metadata mô tả scope trong các phiên bản/data model hỗ trợ scope attributes.

Scope trả lời câu hỏi: “Thành phần instrumentation nào tạo ra log record này?” Ví dụ, cùng một service `checkout-api` có thể có logs từ `com.example.checkout`, `io.opentelemetry.instrumentation.jdbc` hoặc một thư viện messaging.

Tên scope không phải `service.name`. Một service có một Resource nhưng có thể có nhiều instrumentation scopes. Nếu đặt scope theo từng request hoặc mỗi ID, số nhóm scope sẽ tăng vô ích và làm metadata khó quản lý.

### 3.1. Tạo Logger theo scope trong OpenTelemetry Java

Ứng dụng lấy `Logger` từ Logs API bridge của `OpenTelemetry` instance đang được cấu hình:

```java
Logger logger = openTelemetry.getLogsBridge()
    .get("com.example.checkout", "2.8.0");
```

Tên `com.example.checkout` là instrumentation scope name; `2.8.0` là phiên bản của instrumentation module trong ví dụ. Đây không nhất thiết là phiên bản service được khai báo ở Resource. Hai giá trị có thể trùng nhau nếu module instrumentation được phát hành cùng service, nhưng chúng mô tả hai khái niệm khác nhau.

Nên tạo Logger một lần trong bean hoặc thành phần instrumentation rồi tái sử dụng. Không gọi `get()` với scope name chứa request ID hoặc tên người dùng.

### 3.2. Scope của thư viện và scope của mã ứng dụng

Một thư viện có thể dùng scope name riêng để đánh dấu telemetry do chính thư viện tạo. Mã ứng dụng cũng có thể chọn scope riêng cho instrumentation nghiệp vụ của mình. Khi xem logs, người vận hành có thể phân biệt log từ code ứng dụng với log từ instrumentation của thư viện mà không cần tạo một Resource mới cho mỗi thành phần.

Nếu nhiều lớp trong cùng một module cùng phát log qua một Logger, chúng có thể chia sẻ scope. Không cần tạo scope riêng cho từng class trừ khi có yêu cầu quản lý instrumentation cụ thể.

## 4. Phân biệt Resource attributes, scope metadata và log record attributes

Ba nhóm metadata này có phạm vi và vòng đời khác nhau:

| Nhóm | Phạm vi | Ví dụ | Có nên thay đổi theo request? |
|---|---|---|---|
| Resource attributes | Service/process/instance phát telemetry | `service.name`, `service.version`, `k8s.pod.name` | Không |
| Instrumentation scope | Thư viện/module tạo telemetry | scope name, version, schema URL | Thường không |
| Log record attributes | Một event cụ thể | `order.status`, `http.route`, `error.type` | Có thể, nếu được kiểm soát |

Ví dụ log “Đơn hàng được chấp nhận” có thể được biểu diễn như sau:

- Resource: `service.name=checkout-api`, `deployment.environment.name=production`.
- Scope: `com.example.checkout`, version `2.8.0`.
- Record body: `Order accepted`.
- Record attributes: `order.channel=web`, `order.status=accepted`.
- Trace context: trace ID và span ID của request hiện hành nếu có.

Không đưa `order.id` hoặc `request.id` vào Resource hay scope vì chúng không định danh service hoặc instrumentation. Nếu ID cần cho điều tra, cân nhắc record attribute theo chính sách bảo mật và retention; không tự động đưa mọi ID vào mọi log.

## 5. Cấu hình Resource trong SdkLoggerProvider

`SdkLoggerProvider` quản lý Logger và pipeline xử lý log records. Resource được gắn ở cấp provider, vì vậy các records phát qua Logger thuộc provider đó chia sẻ Resource.

Ví dụ cấu hình OTLP/gRPC exporter:

```java
OtlpGrpcLogRecordExporter logExporter = OtlpGrpcLogRecordExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .build();

BatchLogRecordProcessor logProcessor = BatchLogRecordProcessor.builder(logExporter)
    .build();

SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
    .setResource(resource)
    .addLogRecordProcessor(logProcessor)
    .build();
```

Sau đó gắn provider vào `OpenTelemetrySdk`:

```java
OpenTelemetrySdk openTelemetrySdk = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .setMeterProvider(meterProvider)
    .setLoggerProvider(loggerProvider)
    .setPropagators(propagators)
    .build();
```

`resource` trong ví dụ là Resource đã tạo trước đó. Để logs, metrics và traces nhận diện cùng service, cấu hình cùng Resource hoặc cùng nguồn Resource detection cho các provider. Nếu ba provider được khởi tạo độc lập với Resource khác nhau, backend có thể nhóm ba tín hiệu thành các thực thể khác nhau.

Khi dùng Spring Boot starter hoặc Java agent, cơ chế đó có thể đã sở hữu SDK và Resource. Hãy lấy Logger từ `OpenTelemetry` instance do integration cung cấp và cấu hình Resource qua cơ chế của integration; tránh dựng `SdkLoggerProvider` thứ hai chỉ để thay metadata.

## 6. Phát log record với Logger

Logger đại diện cho instrumentation scope. Mỗi lần phát log, ứng dụng tạo một `LogRecordBuilder`, điền thông tin của event rồi gọi `emit()`:

```java
Logger logger = openTelemetry.getLogsBridge()
    .get("com.example.checkout", "2.8.0");

logger.logRecordBuilder()
    .setSeverity(Severity.INFO)
    .setBody("Order accepted")
    .setAttribute(AttributeKey.stringKey("order.channel"), "web")
    .setAttribute(AttributeKey.stringKey("order.status"), "accepted")
    .emit();
```

Record attributes mô tả event cụ thể. Chúng không thay thế Resource hoặc instrumentation scope. `Severity` thể hiện mức độ log; body là nội dung chính để người đọc hiểu event. Trong ứng dụng production, tên event và attributes nên nhất quán, có kiểu dữ liệu ổn định và tuân theo semantic conventions khi có quy ước phù hợp.

### 6.1. Thời gian và severity

Log record có thể chứa timestamp của event và observed timestamp khi hệ thống telemetry quan sát được bản ghi. Hai thời điểm có thể khác nhau nếu log được buffer hoặc chuyển qua pipeline trước khi Collector nhận.

Severity có thể được biểu diễn bằng severity number và severity text. Khi chuyển từ SLF4J/Logback, integration thường ánh xạ level như TRACE, DEBUG, INFO, WARN và ERROR sang severity tương ứng. Cần kiểm tra mapping của bridge/appender đang dùng để dashboard lọc đúng.

### 6.2. Scope không phải log level hay logger name

Instrumentation scope xác định thành phần tạo telemetry. Severity xác định mức độ của record. Logger name trong SLF4J/Logback thường là tên category, package hoặc class của ứng dụng. Các trường này có thể được integration ánh xạ hoặc lưu riêng, nhưng không đồng nghĩa.

Ví dụ:

- Resource `service.name=checkout-api`.
- Scope `com.example.checkout`.
- SLF4J logger name `com.example.checkout.OrderService`.
- Severity `WARN`.
- Body `Payment retry scheduled`.

Mỗi trường trả lời một câu hỏi khác nhau. Không đưa severity hoặc class name thay đổi vào Resource.

## 7. Liên kết log record với trace hiện hành

Log record có thể mang trace ID, span ID và trace flags để liên hệ log với span đang xử lý operation. Khi log được phát trong Context có span hiện hành và logging integration truyền context đúng cách, backend có thể cho phép chuyển từ log sang trace liên quan.

Ví dụ, service ghi log trong span `order.submit`. Log body và record attributes mô tả kết quả; Resource xác định service; scope xác định module tạo log; trace context nối record với request đang chạy.

Khi dùng Logs API trực tiếp, có thể gắn Context theo API của phiên bản đang dùng nếu cần chỉ định tường minh. Với logging framework bridge/appender, kiểm tra integration có lấy OpenTelemetry Context hiện hành hay không. Nếu log được phát từ thread khác mà context chưa được truyền, trace/span ID có thể bị thiếu hoặc không đúng.

Không đưa trace ID và span ID thành Resource hoặc instrumentation scope attributes. Chúng thuộc ngữ cảnh của từng record và được biểu diễn ở trường trace context của LogRecord. Cũng không dùng trace ID làm metric attribute.

## 8. Tích hợp SLF4J/Logback và OpenTelemetry Logs

Phần lớn ứng dụng Spring Boot ghi log qua SLF4J với Logback hoặc Log4j2. Việc thêm OpenTelemetry Logs SDK không tự động khiến mọi lời gọi `logger.info(...)` được gửi qua OTLP. Cần một bridge, appender hoặc integration tương thích để chuyển log event của framework sang OpenTelemetry Logs pipeline.

Các cách phổ biến:

- Dùng OpenTelemetry appender cho Logback/Log4j2 để chuyển event sang Logs SDK.
- Dùng Java agent instrumentation hoặc logging integration tương thích để bổ sung trace context và export logs theo cấu hình.
- Dùng collector/agent thu stdout/stderr nếu ứng dụng xuất logs dạng structured text hoặc JSON.
- Dùng OpenTelemetry Logs API trực tiếp cho các log record được tạo từ instrumentation riêng.

Chọn một luồng thu thập có chủ đích. Nếu cùng một log event vừa được gửi qua OTLP appender vừa được Collector thu từ stdout, backend có thể nhận bản ghi trùng. Cần xác định pipeline chính thức và cách loại trùng nếu hai đường cùng tồn tại.

### 8.1. Scope khi chuyển từ logging framework

Khi appender chuyển log event từ SLF4J/Logback, tên category của logging framework có thể được giữ như attribute hoặc metadata riêng tùy integration. Instrumentation scope có thể đại diện cho appender hoặc module instrumentation. Không giả định logger name của SLF4J tự động trở thành scope name theo cùng một quy tắc ở mọi appender.

Hãy kiểm tra dữ liệu thực tế tại Collector/backend:

- Resource có service name/version đúng không.
- Scope name/version có ổn định và có ý nghĩa không.
- Logger category có được giữ ở trường phù hợp nếu cần không.
- Severity và body có được ánh xạ chính xác không.
- Trace ID/span ID có mặt khi log phát trong span hiện hành không.

## 9. Giữ Resource nhất quán giữa traces, metrics và logs

Một mục tiêu của OpenTelemetry là giúp liên kết ba tín hiệu. Nếu traces dùng `service.name=checkout-api` nhưng logs dùng `service.name=checkout` hoặc thiếu service name, truy vấn và liên kết dữ liệu sẽ khó hơn.

Nên thống nhất các thuộc tính Resource chính:

| Thuộc tính | Traces | Metrics | Logs |
|---|---|---|---|
| `service.name` | Cùng giá trị | Cùng giá trị | Cùng giá trị |
| `service.version` | Cùng release | Cùng release | Cùng release |
| `deployment.environment.name` | Cùng môi trường | Cùng môi trường | Cùng môi trường |
| `service.instance.id` | Cùng instance | Cùng instance | Cùng instance |

Không phải mọi backend đều lưu hoặc hiển thị Resource giống nhau, nhưng dữ liệu đầu vào cần có cùng ý nghĩa và giá trị. Nếu dùng SDK tự cấu hình, tạo một Resource rồi truyền cho cả ba provider. Nếu dùng agent/starter, quản lý các thuộc tính qua cùng cấu hình Resource detection.

## 10. Schema URL và thay đổi semantic conventions

Resource và instrumentation scope có thể mang schema URL để chỉ ra phiên bản schema dùng cho metadata tương ứng. Schema URL giúp hệ thống downstream biết cách diễn giải thuộc tính khi semantic conventions thay đổi.

Khi cập nhật OpenTelemetry instrumentation hoặc semantic conventions:

- Kiểm tra tên và kiểu attributes có thay đổi không.
- Kiểm tra scope schema URL nếu thư viện cung cấp.
- Tránh tự gắn schema URL không khớp với convention thực tế.
- Đảm bảo Collector và backend không diễn giải dữ liệu theo schema khác.
- Giữ Resource attributes ổn định qua các phiên bản trừ khi ý nghĩa thực sự thay đổi.

Scope version thường mô tả phiên bản instrumentation library, còn `service.version` mô tả phiên bản service. Hai giá trị có thể khác nhau và không nên dùng thay thế cho nhau.

## 11. Bảo mật và chất lượng metadata

Resource và scope metadata thường được lặp lại hoặc dùng để nhóm nhiều log records, vì vậy không đưa dữ liệu nhạy cảm vào hai lớp này. Log record attributes cũng cần được kiểm soát vì có thể chứa dữ liệu từ request hoặc exception.

Nguyên tắc thực hành:

1. Chỉ đưa service identity, deployment metadata và runtime metadata cần thiết vào Resource.
2. Giữ instrumentation scope name/version ổn định; không chứa ID người dùng hoặc request.
3. Dùng record attributes cho event-specific values có mục đích rõ ràng.
4. Không ghi password, token, cookie, private key hoặc dữ liệu cá nhân nhạy cảm.
5. Kiểm soát cardinality và kích thước attributes.
6. Không ghi toàn bộ request/response payload vào body hoặc attributes.
7. Hạn chế quyền truy cập logs và đặt retention theo chính sách dữ liệu.

Resource có thể tiết lộ topology như host, pod, namespace hoặc cloud region. Chỉ bật detector metadata phù hợp với yêu cầu vận hành và quyền chia sẻ trong môi trường.

## 12. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Logs không nhóm được theo service | Thiếu hoặc không thống nhất `service.name` | Kiểm tra Resource của LoggerProvider và detector |
| Logs có service name khác traces | Ba provider được cấu hình Resource riêng không đồng nhất | Dùng cùng Resource hoặc cùng nguồn autoconfigure |
| Scope name thay đổi liên tục | Scope được tạo theo class/request/ID | Dùng tên module instrumentation ổn định |
| Scope version bị nhầm với service version | Dùng `service.version` làm scope version hoặc ngược lại | Xác định đúng thành phần mà mỗi version mô tả |
| Không thấy log từ SLF4J trong OTLP | Chưa có bridge/appender hoặc agent integration | Kiểm tra logging integration và SDK pipeline |
| Log bị trùng | Cùng event được gửi qua appender và stdout collection | Xác định một pipeline chính hoặc loại trùng |
| Log không có trace ID | Context không hiện hành hoặc không được truyền qua async | Kiểm tra Scope, executor và logging bridge |
| Metadata bị lộ | Resource/scope/record attributes chứa secret hoặc PII | Rà soát nguồn dữ liệu và bộ lọc trước export |

## 13. Quy trình triển khai trong Java/Spring Boot

1. Chọn cơ chế sở hữu SDK: Spring Boot starter, Java agent hoặc cấu hình thủ công.
2. Xác định Resource dùng chung với traces và metrics: service name, version, environment và instance.
3. Cấu hình `SdkLoggerProvider` với Resource, log processor và exporter nếu tự quản lý SDK.
4. Tạo Logger theo instrumentation scope name/version ổn định.
5. Phân biệt scope metadata với SLF4J logger category và log record attributes.
6. Chọn Logs API trực tiếp hoặc bridge/appender cho logging framework; tránh ingest trùng.
7. Kiểm tra trace context được gắn vào log records khi log phát trong operation có span.
8. Xác nhận ResourceLogs/ScopeLogs được nhóm đúng tại Collector/backend.
9. Rà soát schema URL, severity, body, attributes và dữ liệu nhạy cảm.
10. Thử logs từ nhiều module trong cùng service và xác nhận chúng chia sẻ Resource nhưng có scope phù hợp.

## 14. Những điểm cần ghi nhớ

- Resource mô tả service/process/instance phát telemetry; instrumentation scope mô tả thư viện hoặc module tạo log.
- Một Resource có thể chứa nhiều ScopeLogs; mỗi ScopeLogs có nhiều LogRecords.
- Resource attributes như `service.name` và `service.version` nên nhất quán với traces và metrics.
- Scope name/version mô tả instrumentation library/module, không phải service identity.
- Log record attributes mô tả event riêng lẻ; không dùng chúng thay cho Resource hoặc scope metadata.
- Logger được tạo từ Logs API theo scope ổn định và nên được tái sử dụng.
- SLF4J/Logback logs cần bridge/appender/integration để đi vào OpenTelemetry Logs pipeline.
- Trace/span context thuộc từng log record và phụ thuộc Context propagation.
- Schema URL và scope version cần phản ánh đúng schema/instrumentation thực tế.
- Bảo vệ Resource, scope và record attributes khỏi secret, PII và cardinality không cần thiết.
