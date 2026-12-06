# Cấu hình bằng mã và bằng cơ chế autoconfigure

OpenTelemetry Java có hai cách chính để cấu hình SDK. Ứng dụng có thể tự tạo provider, processor, reader và exporter bằng mã Java; hoặc dùng cơ chế **autoconfigure** để SDK đọc cấu hình từ biến môi trường, system properties và các nguồn cấu hình được tích hợp. Cả hai cách đều tạo ra `OpenTelemetry` instance để instrumentation và mã nghiệp vụ sử dụng.

Với ứng dụng Java/Spring Boot, lựa chọn này quyết định nơi quản lý SDK, cách thay đổi cấu hình theo môi trường và cách kết nối vòng đời với ứng dụng. Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, tập trung vào việc chọn cách cấu hình phù hợp, phối hợp Resource và ba tín hiệu traces/metrics/logs, quản lý precedence và kiểm tra cấu hình thực tế trước khi phát hành.

## 1. Hai cách cấu hình SDK

**Cấu hình bằng mã (programmatic configuration)** nghĩa là ứng dụng trực tiếp tạo `Resource`, exporter, processor hoặc reader, rồi gắn chúng vào các provider. Cách này cho phép kiểm soát chi tiết cấu trúc pipeline và các giá trị được tạo từ logic của ứng dụng.

**Autoconfigure** nghĩa là một thành phần khởi tạo SDK đọc các thuộc tính cấu hình, chọn exporter, sampler, propagator và Resource phù hợp, sau đó tạo các provider. Ứng dụng chủ yếu cung cấp giá trị theo môi trường triển khai thay vì tự dựng từng thành phần.

| Tiêu chí | Cấu hình bằng mã | Autoconfigure |
|---|---|---|
| Cách khai báo | Tạo provider và pipeline trong Java | Properties, biến môi trường, system properties hoặc property supplier |
| Kiểm soát | Chi tiết đến từng processor, reader, exporter | Dựa trên các tùy chọn được SDK/distribution hỗ trợ |
| Thay đổi theo môi trường | Cần inject cấu hình vào code hoặc factory | Dễ thay đổi qua deployment configuration |
| Tích hợp Spring Boot | Đăng ký bean và quản lý lifecycle | Starter có thể tự cấu hình SDK theo Spring lifecycle |
| Phù hợp khi | Cần pipeline đặc thù hoặc cấu hình động có kiểm soát | Cần cấu hình nhất quán và vận hành nhiều môi trường |

Hai cách không nên cùng tạo hai bộ SDK độc lập trong một tiến trình. Hãy chọn một cơ chế làm chủ việc khởi tạo provider. Nếu cần bổ sung một vài giá trị riêng, ưu tiên cơ chế mở rộng hoặc property supplier của autoconfigure thay vì dựng một SDK song song.

## 2. Chuẩn bị dependency và quản lý phiên bản

Với cấu hình thủ công, ứng dụng thường cần OpenTelemetry API, SDK và exporter tương ứng. Với autoconfigure, cần thêm module autoconfigure cùng exporter mà cấu hình sẽ sử dụng. Dùng BOM để giữ các artifact OpenTelemetry ở những phiên bản tương thích.

Ví dụ Maven dependency management:

```xml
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
        <artifactId>opentelemetry-sdk</artifactId>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-sdk-extension-autoconfigure</artifactId>
    </dependency>
</dependencies>
```

Đây là bộ dependency minh họa cho ứng dụng tự dùng SDK và autoconfigure. Nếu dùng Spring Boot starter hoặc Java agent, phần lớn dependency và việc khởi tạo SDK đã do integration đó quản lý; tránh thêm các module trùng lặp chỉ để tạo một SDK thứ hai. Chọn phiên bản BOM phù hợp với Java, Spring Boot, agent/starter và các instrumentation đang dùng.

## 3. Cấu hình trực tiếp bằng Java

Khi cấu hình bằng mã, ứng dụng tự quyết định Resource, sampler, processors, readers và exporters. Cách này hữu ích khi cần một pipeline riêng, chẳng hạn dùng View cụ thể cho metrics hoặc thêm processor tùy chỉnh cho spans.

### 3.1. Tạo Resource

Resource mô tả service và instance phát ra telemetry. Nên tạo Resource một lần rồi dùng chung cho các provider:

```java
Resource resource = Resource.getDefault().merge(
    Resource.create(Attributes.of(
        AttributeKey.stringKey("service.name"), "checkout-api",
        AttributeKey.stringKey("service.namespace"), "commerce",
        AttributeKey.stringKey("service.version"), "2.8.0",
        AttributeKey.stringKey("deployment.environment.name"), environment
    ))
);
```

`environment` nên lấy từ cấu hình triển khai như `staging` hoặc `production`. Không gắn request ID, user ID hoặc order ID vào Resource vì chúng thay đổi theo từng request.

### 3.2. Tạo exporter và provider

Ví dụ sau minh họa một cấu hình Java dùng OTLP/gRPC cho cả ba tín hiệu:

```java
OtlpGrpcSpanExporter spanExporter = OtlpGrpcSpanExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .build();

OtlpGrpcMetricExporter metricExporter = OtlpGrpcMetricExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .build();

OtlpGrpcLogRecordExporter logExporter = OtlpGrpcLogRecordExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .build();

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setResource(resource)
    .setSampler(Sampler.parentBased(Sampler.traceIdRatioBased(0.10)))
    .addSpanProcessor(BatchSpanProcessor.builder(spanExporter).build())
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setResource(resource)
    .registerMetricReader(
        PeriodicMetricReader.builder(metricExporter)
            .setInterval(Duration.ofSeconds(30))
            .build()
    )
    .build();

SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
    .setResource(resource)
    .addLogRecordProcessor(BatchLogRecordProcessor.builder(logExporter).build())
    .build();
```

Tỉ lệ `0.10` và chu kỳ 30 giây chỉ là giá trị minh họa. Cần chọn sampling theo lưu lượng và mục tiêu điều tra; chọn metric interval theo độ trễ cập nhật và chi phí export. Các queue, batch size và timeout cũng cần được điều chỉnh theo tải thực tế.

### 3.3. Kết hợp thành OpenTelemetrySdk

Sau khi tạo provider, gắn chúng vào một facade dùng chung:

```java
OpenTelemetrySdk openTelemetrySdk = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .setMeterProvider(meterProvider)
    .setLoggerProvider(loggerProvider)
    .setPropagators(ContextPropagators.create(
        TextMapPropagator.composite(
            W3CTraceContextPropagator.getInstance(),
            W3CBaggagePropagator.getInstance()
        )
    ))
    .build();
```

Mã ứng dụng và instrumentation dùng cùng instance này để lấy `Tracer`, `Meter` hoặc logger. Trong Spring Boot, đăng ký SDK thành một bean singleton và inject vào các thành phần cần dùng. Không tạo provider mới bên trong mỗi service bean hoặc mỗi request.

Khi tự quản lý provider, ứng dụng cũng phải quản lý việc flush và shutdown. Khi Spring context đóng, gọi `forceFlush()` nếu cần rồi `shutdown()` trên các provider trong khoảng thời gian hữu hạn. Nếu phiên bản SDK có API đóng facade tổng hợp, vẫn cần hiểu provider nào được facade sở hữu để tránh shutdown lặp.

## 4. Cấu hình bằng autoconfigure

Autoconfigure tạo SDK từ các thuộc tính chuẩn. Ứng dụng cung cấp các giá trị như service name, endpoint, protocol, exporter, propagator và sampler; cơ chế khởi tạo sẽ dựng các provider và thành phần tương ứng.

### 4.1. Cấu hình qua biến môi trường

Ví dụ cấu hình trong môi trường triển khai:

```bash
OTEL_SERVICE_NAME=checkout-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.8.0,deployment.environment.name=production

OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc

OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
OTEL_PROPAGATORS=tracecontext,baggage

OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

Biến môi trường tách cấu hình khỏi artifact. Cùng một image có thể chạy ở nhiều môi trường với `OTEL_SERVICE_NAME`, version, environment và endpoint phù hợp. Với OTLP/gRPC, cổng mặc định thường là `4317`; với OTLP/HTTP protobuf, thường là `4318` và protocol là `http/protobuf`. Endpoint và protocol phải khớp receiver đang bật trên Collector.

### 4.2. Cấu hình qua system properties

Nếu khởi chạy JVM trực tiếp, có thể truyền các thuộc tính bằng tùy chọn `-D`:

```bash
java \
  -Dotel.service.name=checkout-api \
  -Dotel.resource.attributes=service.namespace=commerce,service.version=2.8.0,deployment.environment.name=production \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -Dotel.exporter.otlp.protocol=grpc \
  -Dotel.traces.exporter=otlp \
  -Dotel.metrics.exporter=otlp \
  -Dotel.logs.exporter=otlp \
  -jar checkout-api.jar
```

System properties hữu ích khi cấu hình được truyền qua script khởi chạy hoặc JVM options của container. Tránh đưa secret trực tiếp vào command line vì command line có thể được người dùng hoặc tiến trình có quyền phù hợp quan sát. Dùng secret store và cơ chế xác thực mà exporter hỗ trợ.

### 4.3. Dùng AutoConfiguredOpenTelemetrySdk trong Java

Ứng dụng có thể gọi SDK autoconfigure trực tiếp thay vì tự tạo từng provider. Ví dụ dùng property supplier để bổ sung các giá trị từ cấu hình của ứng dụng:

```java
Map<String, String> properties = Map.of(
    "otel.service.name", "checkout-api",
    "otel.resource.attributes", "service.namespace=commerce,service.version=2.8.0",
    "otel.exporter.otlp.endpoint", "http://otel-collector:4317",
    "otel.exporter.otlp.protocol", "grpc",
    "otel.traces.exporter", "otlp",
    "otel.metrics.exporter", "otlp",
    "otel.logs.exporter", "otlp",
    "otel.propagators", "tracecontext,baggage"
);

AutoConfiguredOpenTelemetrySdk configuredSdk =
    AutoConfiguredOpenTelemetrySdk.builder()
        .addPropertiesSupplier(() -> properties)
        .build();

OpenTelemetrySdk openTelemetrySdk = configuredSdk.getOpenTelemetrySdk();
```

Property supplier hữu ích khi muốn lấy một phần giá trị từ cấu hình nội bộ mà vẫn để autoconfigure dựng provider và pipeline. Những API mở rộng như customizer hoặc supplier có thể thay đổi theo phiên bản; hãy dùng đúng API của artifact autoconfigure đã được quản lý trong BOM. Nếu cần đăng ký SDK vào global slot, thực hiện có chủ đích và chỉ một lần trong JVM; nếu ứng dụng dùng Spring dependency injection, thường có thể inject instance thay vì đăng ký global.

### 4.4. Cấu hình bằng file properties

Một số distribution có cơ chế nạp file cấu hình riêng. Ví dụ Java agent hỗ trợ thuộc tính `otel.javaagent.configuration-file` để chỉ định file properties của agent. Đây là cơ chế của Java agent, không nên nhầm với việc SDK autoconfigure thuần tự động đọc mọi file `application.properties` của Spring Boot.

Khi dùng Spring Boot starter, khả năng bind các thuộc tính `otel.*` từ Spring Environment phụ thuộc starter và phiên bản. Hãy kiểm tra tài liệu đúng phiên bản. Với SDK autoconfigure độc lập, các nguồn phổ biến là system properties, environment variables và property suppliers được đăng ký trong code. `application.properties` của Spring không tự động trở thành nguồn cấu hình của mọi distribution.

## 5. Những nhóm thuộc tính cấu hình quan trọng

| Nhóm | Một số khóa | Mục đích |
|---|---|---|
| Service/Resource | `otel.service.name`, `otel.resource.attributes` | Định danh service và môi trường |
| Exporter | `otel.traces.exporter`, `otel.metrics.exporter`, `otel.logs.exporter` | Bật/tắt exporter theo tín hiệu |
| OTLP | `otel.exporter.otlp.endpoint`, `otel.exporter.otlp.protocol` | Chọn Collector endpoint và protocol |
| Sampling | `otel.traces.sampler`, `otel.traces.sampler.arg` | Quyết định tỷ lệ trace được giữ |
| Propagation | `otel.propagators` | Chọn định dạng truyền context |
| Instrumentation | `otel.instrumentation.*` | Điều khiển một số integration được hỗ trợ |

Không phải mọi khóa đều được hỗ trợ bởi mọi phiên bản hoặc distribution. Một số tùy chọn chỉ áp dụng cho Java agent, một số thuộc SDK autoconfigure, còn starter có thể bổ sung thuộc tính riêng. Khi cấu hình không có hiệu lực, kiểm tra đúng reference của phiên bản đang dùng và log khởi tạo SDK.

## 6. Nguồn cấu hình và thứ tự ưu tiên

Một ứng dụng có thể nhận cấu hình từ nhiều nơi: giá trị mặc định, properties trong ứng dụng, system properties, environment variables, property suppliers hoặc Spring Environment. Nếu cùng một key được đặt ở nhiều nguồn, giá trị cuối cùng phụ thuộc thứ tự xử lý của cơ chế autoconfigure và distribution.

Trong cấu hình chuẩn của Java SDK, system properties và environment variables là các nguồn phổ biến; system properties thường có thể ưu tiên hơn biến môi trường khi cùng key được khai báo. Property suppliers và tích hợp Spring có thể bổ sung quy tắc riêng. Không nên dựa vào thứ tự ngầm định nếu ứng dụng cần cấu hình có thể dự đoán.

Một quy ước dễ vận hành:

1. Đặt giá trị mặc định không nhạy cảm trong cấu hình triển khai hoặc property supplier.
2. Đặt service name, version, environment và endpoint tại nơi quản lý release/deployment.
3. Đặt credentials trong secret store hoặc cơ chế xác thực bảo mật.
4. Tránh khai báo cùng key ở cả code, system properties và environment nếu không có lý do rõ ràng.
5. Kiểm tra Resource, exporter và sampler thực tế sau khi SDK khởi tạo.

Đối với Resource được hợp nhất từ nhiều nguồn, quy tắc merge của Resource cũng có thứ tự riêng: thuộc tính của Resource được merge sau có thể thay thế key trùng của Resource trước. Vì vậy, hãy phân biệt precedence giữa **nguồn cấu hình** với precedence khi **merge các Resource**; hai bước này không nhất thiết là một.

## 7. Tích hợp với Spring Boot

Với ứng dụng Spring Boot, nên chọn một cơ chế quản lý SDK:

- **OpenTelemetry Spring Boot starter:** tự tích hợp SDK và instrumentation theo cơ chế Spring. Cấu hình các thuộc tính được starter hỗ trợ và để starter quản lý provider lifecycle.
- **Java agent:** cấu hình qua JVM options hoặc environment; agent khởi tạo SDK và instrument thư viện lúc JVM bắt đầu.
- **SDK/autoconfigure thủ công:** ứng dụng tự đăng ký bean chứa `OpenTelemetry`/`OpenTelemetrySdk` và quản lý lifecycle.

Không kết hợp starter và Java agent để cùng instrument một thư viện nếu chưa cấu hình loại trừ rõ ràng. Cũng không tự tạo `SdkTracerProvider` song song với provider do starter hoặc agent sở hữu. Những tình huống đó có thể tạo spans trùng, metrics khác Resource hoặc nhiều đường export logs.

Nếu cần dùng `application.properties`, hãy xác nhận starter cụ thể có bind các khóa `otel.*` từ Spring Environment. Với cấu hình thủ công, có thể đọc `Environment` của Spring rồi đưa các giá trị cần thiết vào factory hoặc property supplier. Không chuyển toàn bộ Spring Environment sang telemetry; chỉ lấy các key được phép.

## 8. Chọn cách cấu hình theo tình huống

| Tình huống | Cách tiếp cận phù hợp | Lý do |
|---|---|---|
| Dịch vụ Spring Boot tiêu chuẩn, nhiều môi trường | Starter/autoconfigure | Dùng chung cấu hình triển khai và giảm mã khởi tạo |
| Dùng Java agent để instrument ứng dụng legacy | Agent configuration | Không cần sửa mã nguồn để tạo instrumentation phổ biến |
| Cần View/processor tùy chỉnh hoặc pipeline đặc thù | Programmatic SDK | Kiểm soát trực tiếp các thành phần SDK |
| Chỉ cần thay endpoint, service version, sampler theo môi trường | Autoconfigure | Có thể thay đổi qua deployment variables |
| Cần property lấy từ hệ thống cấu hình nội bộ | Property supplier hoặc Spring factory | Kết nối cấu hình ứng dụng với autoconfigure có kiểm soát |

Có thể kết hợp cấu hình khai báo với một số tùy biến bằng code, nhưng vẫn nên có một SDK instance và một điểm chịu trách nhiệm vòng đời. Chẳng hạn, property supplier có thể cung cấp endpoint và service metadata, còn autoconfigure vẫn tạo provider và exporter.

## 9. Kiểm tra cấu hình có hiệu lực

Việc ứng dụng khởi động thành công chưa chứng minh SDK đã gửi telemetry đúng. Sau khi cấu hình, gửi một request thử nghiệm và kiểm tra:

1. Resource có `service.name`, `service.version` và `deployment.environment.name` đúng không.
2. Traces có xuất hiện ở Collector; sampler có giữ trace như mong đợi không.
3. Metrics có được đọc theo chu kỳ và xuất qua đúng reader/exporter không.
4. Logs có được chuyển qua bridge/appender đã chọn và có trace correlation khi phù hợp không.
5. `traceparent` được inject/extract khi request đi qua service khác không.
6. Endpoint và protocol có khớp receiver của Collector không.
7. Shutdown có flush dữ liệu còn trong batch trong thời gian chờ giới hạn không.

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Không thấy telemetry | Chỉ có API, SDK chưa được khởi tạo hoặc exporter bị tắt | Kiểm tra dependency, provider và exporter config |
| Giá trị cấu hình không có hiệu lực | Đặt key ở nguồn không được distribution đọc | Kiểm tra source được hỗ trợ và giá trị cuối cùng |
| Chỉ traces được gửi | Chỉ bật trace exporter hoặc thiếu reader/processor cho tín hiệu khác | Kiểm tra từng tín hiệu riêng biệt |
| Collector từ chối kết nối | Sai endpoint, protocol, TLS hoặc cổng | Đối chiếu exporter với receiver OTLP |
| Spans bị trùng | Agent, starter và custom instrumentation cùng tạo span | Chọn một chủ sở hữu cho mỗi integration |
| Telemetry mất khi dừng | Chưa flush/shutdown hoặc timeout quá ngắn | Kiểm tra lifecycle và kết quả shutdown |

## 10. Bảo mật và độ tin cậy của cấu hình

Endpoint, protocol, sampler và Resource thường không phải secret, nhưng credentials, certificate và header xác thực cần được quản lý riêng. Không ghi token vào source code, command line hoặc Resource attributes. Khi gửi qua mạng không tin cậy, cấu hình TLS và xác thực phù hợp cho exporter/Collector.

Không đưa toàn bộ environment variables vào Resource hoặc logs. Chỉ chọn các thuộc tính có ích cho chẩn đoán; loại bỏ secret, thông tin cá nhân và dữ liệu nghiệp vụ không cần thiết. Hạn chế cardinality của metric attributes để tránh tăng bộ nhớ và chi phí backend.

Autoconfigure không thay thế việc theo dõi pipeline. Batch queue có thể đầy, Collector có thể mất kết nối và exporter có thể timeout. Hãy đặt giới hạn queue, batch, timeout và shutdown phù hợp; bảo đảm sự cố telemetry không làm hỏng luồng nghiệp vụ chính.

## 11. Quy trình triển khai

Khi cấu hình OpenTelemetry cho ứng dụng Java/Spring Boot:

1. Chọn một cơ chế sở hữu SDK: programmatic, autoconfigure, Spring Boot starter hoặc Java agent.
2. Quản lý phiên bản API, SDK, autoconfigure, exporter và instrumentation bằng BOM tương thích.
3. Xác định Resource và nguồn chuẩn cho service name, version, environment, instance.
4. Nếu cấu hình bằng code, tạo Resource, exporter, processor/reader và ba provider rồi gắn vào một `OpenTelemetrySdk`.
5. Nếu dùng autoconfigure, khai báo các khóa `otel.*` từ nguồn mà distribution hỗ trợ; dùng property supplier khi cần lấy cấu hình từ ứng dụng.
6. Kiểm tra thứ tự ưu tiên giữa system properties, environment variables, Spring Environment và supplier.
7. Kiểm tra từng pipeline traces, metrics, logs và propagation qua Collector.
8. Quản lý flush/shutdown, credentials, TLS, cardinality và dữ liệu nhạy cảm.

## 12. Những điểm cần ghi nhớ

- Programmatic configuration tạo trực tiếp các provider và pipeline bằng Java.
- Autoconfigure đọc thuộc tính cấu hình rồi tạo SDK; nguồn cấu hình phụ thuộc SDK, agent hoặc starter đang dùng.
- Chọn một cơ chế sở hữu SDK cho mỗi tiến trình để tránh provider và instrumentation trùng lặp.
- Ba tín hiệu cần cấu hình exporter và pipeline riêng; bật traces không tự động bật metrics hoặc logs.
- Resource, endpoint, protocol, sampler và propagators nên được quản lý theo môi trường triển khai.
- `application.properties` không mặc nhiên được mọi distribution autoconfigure đọc; kiểm tra hỗ trợ của starter/phiên bản cụ thể.
- Xác minh giá trị cấu hình có hiệu lực bằng telemetry thực tế tại Collector/backend.
- Quản lý credentials, TLS, queue, timeout và shutdown như một phần của cấu hình production.
