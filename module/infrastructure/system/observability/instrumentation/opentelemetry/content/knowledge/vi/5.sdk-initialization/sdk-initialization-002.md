# Chọn phụ thuộc API, SDK, exporter và autoconfigure

Để ứng dụng Java/Spring Boot phát telemetry bằng OpenTelemetry, cần chọn đúng các thư viện theo vai trò. **API** cung cấp các interface mà mã ứng dụng hoặc thư viện instrumentation gọi. **SDK** thực thi API, quản lý Resource, sampling, processor và reader. **Exporter** chuyển traces, metrics hoặc logs ra khỏi tiến trình. **Autoconfigure** khởi tạo và cấu hình SDK từ biến môi trường, system properties và các exporter có trên classpath.

Việc chọn dependency phụ thuộc vào cách ứng dụng tích hợp OpenTelemetry: dùng Java agent, dùng Spring Boot starter, tự cấu hình SDK hay chỉ phát triển một thư viện có instrumentation. Chọn đúng mô hình giúp tránh thiếu exporter, xung đột phiên bản và nhiều SDK cùng hoạt động trong một tiến trình.

## 1. Bốn nhóm thành phần và trách nhiệm

| Thành phần | Vai trò | Khi nào cần |
| --- | --- | --- |
| OpenTelemetry API | Cung cấp Trace, Metrics, Logs và Context API | Mã ứng dụng hoặc thư viện cần tạo telemetry |
| OpenTelemetry SDK | Thực thi API, quản lý Resource, sampling, processors, readers và lifecycle | Ứng dụng cần phát telemetry thực tế |
| Exporter | Gửi dữ liệu đến Collector hoặc backend | Khi cần xuất telemetry ra khỏi JVM |
| SDK autoconfigure | Tạo SDK từ cấu hình và tự tìm các thành phần tích hợp trên classpath | Khi muốn cấu hình qua environment/system properties và giảm mã khởi tạo |

Các thành phần này có quan hệ phụ thuộc nhưng không phải lúc nào cũng phải được khai báo trực tiếp trong cùng một module. Ví dụ, một thư viện Java dùng API để tạo span có thể chỉ cần dependency API. Ứng dụng chạy thư viện đó sẽ quyết định SDK và exporter nào được sử dụng.

### 1.1 API: hợp đồng cho instrumentation

API cung cấp các kiểu như `Tracer`, `Span`, `Meter`, `Counter`, `Histogram`, `Context` và các kiểu log tương ứng. Mã ứng dụng gọi API để tạo span hoặc ghi phép đo mà không cần biết dữ liệu sẽ đi đến backend nào.

API không tự gửi dữ liệu. Nếu ứng dụng chỉ có API mà không có SDK hoạt động, lời gọi có thể đi qua implementation no-op và không tạo telemetry có thể xuất đi.

Đối với thư viện dùng chung, phụ thuộc API thường là lựa chọn phù hợp. Thư viện không nên tự tạo SDK, chọn endpoint hoặc tự gửi dữ liệu vì những quyết định đó thuộc ứng dụng chủ quản.

### 1.2 SDK: xử lý dữ liệu trong tiến trình

SDK nhận dữ liệu từ API và quản lý pipeline theo từng tín hiệu:

- Trace: sampler, span processor và span exporter.
- Metrics: instrument, view, aggregation, metric reader và metric exporter.
- Logs: log record processor và log record exporter khi SDK logs được sử dụng.

SDK cũng gắn Resource vào dữ liệu và quản lý việc flush/shutdown. SDK là thành phần làm cho instrumentation có hiệu lực trong ứng dụng.

### 1.3 Exporter: đưa telemetry ra ngoài

Exporter chuyển dữ liệu từ SDK sang một đích nhận. Với kiến trúc OpenTelemetry hiện đại, OTLP là lựa chọn phổ biến để gửi traces, metrics và logs đến OpenTelemetry Collector.

Các lựa chọn thường gặp:

| Exporter | Giao thức hoặc đích | Khi phù hợp |
| --- | --- | --- |
| OTLP gRPC | OTLP qua gRPC | Gửi đến Collector có receiver gRPC |
| OTLP HTTP | OTLP qua HTTP với Protobuf | Môi trường ưu tiên HTTP hoặc network proxy |
| Prometheus exporter/reader | Endpoint scrape Prometheus | Hệ thống metrics dùng cơ chế scrape |
| Logging exporter | Xuất phục vụ debug cục bộ | Thử nghiệm hoặc chẩn đoán, không phải pipeline production mặc định |

Không nên chọn exporter chỉ dựa trên tên backend. Nên ưu tiên chuẩn truyền chung và để Collector định tuyến đến các backend cần thiết. Điều này giúp thay đổi nơi lưu trữ mà ít phải sửa cấu hình trong từng ứng dụng.

### 1.4 Autoconfigure: khởi tạo SDK theo cấu hình

SDK autoconfigure đọc cấu hình từ environment variables, system properties và các thành phần tự đăng ký trên classpath. Khi có exporter phù hợp, cơ chế này có thể tạo exporter và nối nó vào pipeline tương ứng mà không cần tự viết builder cho từng tín hiệu.

Autoconfigure hữu ích khi cùng một ứng dụng chạy ở nhiều môi trường. Ví dụ, staging và production có thể dùng chung artifact nhưng khác `OTEL_SERVICE_NAME`, endpoint, sampling và Resource attributes.

Autoconfigure không thay thế SDK hoặc exporter. Nó là lớp khởi tạo và cấu hình các thành phần đó.

## 2. Chọn dependency theo kiểu tích hợp

Trước khi thêm dependency, hãy xác định ai chịu trách nhiệm tạo SDK và cấu hình exporter.

| Mô hình | API | SDK | Exporter | Autoconfigure |
| --- | --- | --- | --- | --- |
| Thư viện Java dùng instrumentation | Có | Không tự mang SDK | Không tự mang exporter | Không |
| Ứng dụng tự cấu hình SDK | Có | Có | Có | Tùy chọn |
| Ứng dụng dùng SDK autoconfigure | Có | Có | Có exporter phù hợp trên classpath | Có |
| Ứng dụng dùng Java agent | API nếu mã nguồn gọi trực tiếp API | Agent cung cấp runtime SDK | Agent cung cấp exporter được hỗ trợ | Agent quản lý cấu hình |
| Ứng dụng dùng Spring Boot starter | Theo dependency starter | Starter quản lý hoặc cấu hình theo phiên bản | Theo tính năng và cấu hình starter | Starter cung cấp auto-configuration |

Điểm cần tránh là cùng một ứng dụng vừa để agent quản lý SDK, vừa tự tạo SDK độc lập, vừa bật một starter khác cũng tạo SDK. Điều này có thể dẫn đến telemetry bị gửi trùng, cấu hình Resource không đồng nhất hoặc một số instrumentation dùng global instance khác với instrumentation còn lại.

## 3. Quản lý phiên bản bằng OpenTelemetry BOM

OpenTelemetry gồm nhiều artifact có chu kỳ phát hành liên quan nhau. Nếu tự chỉ định version riêng cho API, SDK và exporter, dependency tree có thể chứa các phiên bản không tương thích.

BOM (Bill of Materials) cho phép quản lý một bộ version thống nhất. Ứng dụng đặt một thuộc tính phiên bản OpenTelemetry và import BOM; các dependency OpenTelemetry cùng nhóm sẽ kế thừa version đã quản lý.

Ví dụ Maven:

```xml
<properties>
    <otel.version>1.x.y</otel.version>
</properties>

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
```

Chuỗi `1.x.y` là chỗ giữ phiên bản đã được tổ chức lựa chọn, không phải version phát hành để copy nguyên văn. Khi chọn version thực tế, kiểm tra release notes và compatibility của Java runtime cùng các integration đang sử dụng.

Với Gradle Kotlin DSL:

```kotlin
val otelVersion = providers.gradleProperty("otelVersion").get()

dependencies {
    implementation(platform("io.opentelemetry:opentelemetry-bom:$otelVersion"))
}
```

Khai báo BOM một lần ở cấu hình dependency phù hợp để các module trong ứng dụng sử dụng cùng version. Nếu dự án dùng nhiều BOM, cần kiểm tra quy tắc ưu tiên version và dependency constraints để tránh một module ghi đè version ngoài dự kiến.

## 4. Dependency cho thư viện instrumentation

Một thư viện Java dùng OpenTelemetry API để tạo span hoặc metric nên khai báo API như dependency chính. Thư viện không nên ép ứng dụng chủ quản phải dùng một SDK hoặc exporter cụ thể.

Maven:

```xml
<dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-api</artifactId>
</dependency>
```

Gradle:

```kotlin
dependencies {
    implementation("io.opentelemetry:opentelemetry-api")
}
```

Nếu thư viện chỉ cần các kiểu API ở chữ ký công khai, cần cân nhắc scope phù hợp với cách phát hành thư viện và quy tắc dependency của dự án. Trong thư viện được tái sử dụng bởi ứng dụng khác, không đóng gói hoặc khởi tạo SDK riêng.

Một thư viện instrumentation có thể cần API instrumentation bổ sung, nhưng việc tạo SDK, chọn exporter, endpoint và sampling nên được giao cho ứng dụng. Điều này cho phép cùng thư viện hoạt động trong một ứng dụng dùng Java agent, một ứng dụng dùng Spring Boot starter hoặc một ứng dụng tự cấu hình SDK.

## 5. Dependency cho ứng dụng tự quản lý SDK

Khi ứng dụng tự cấu hình SDK, thường cần:

- `opentelemetry-api` để mã ứng dụng gọi API.
- `opentelemetry-sdk` để tạo provider và pipeline.
- Exporter tương ứng với giao thức cần dùng.
- `opentelemetry-sdk-extension-autoconfigure` nếu muốn khởi tạo SDK bằng autoconfigure.

Ví dụ Maven cho OTLP gRPC:

```xml
<dependencies>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-api</artifactId>
    </dependency>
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

Ví dụ Gradle:

```kotlin
dependencies {
    implementation(platform("io.opentelemetry:opentelemetry-bom:$otelVersion"))

    implementation("io.opentelemetry:opentelemetry-api")
    implementation("io.opentelemetry:opentelemetry-sdk")
    implementation("io.opentelemetry:opentelemetry-sdk-extension-autoconfigure")

    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")
}
```

Nếu chọn OTLP/HTTP, dùng artifact exporter HTTP tương ứng thay cho exporter gRPC:

```xml
<dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp-http</artifactId>
</dependency>
```

Không cần đưa cả hai exporter vào classpath nếu ứng dụng chỉ dùng một giao thức. Nếu có nhiều exporter trên classpath, hãy cấu hình rõ exporter cần dùng để autoconfigure không chọn một thành phần ngoài ý muốn.

Với logs, kiểm tra hỗ trợ của version SDK và exporter đã chọn. Tùy phiên bản, phần SDK logs hoặc bridge tích hợp logging framework có thể là dependency riêng. Đừng suy ra rằng thêm trace SDK là tự động thu thập mọi log của Logback hoặc Log4j.

## 6. Phân biệt OTLP gRPC và OTLP HTTP

Cả hai giao thức đều truyền dữ liệu theo OTLP nhưng khác transport, endpoint và cách cấu hình.

| Tiêu chí | OTLP gRPC | OTLP HTTP |
| --- | --- | --- |
| Transport | gRPC | HTTP |
| Cổng Collector thường dùng | 4317 | 4318 |
| Protocol config | `grpc` | `http/protobuf` |
| Phù hợp | Môi trường hỗ trợ gRPC ổn định | Môi trường proxy hoặc network ưu tiên HTTP |
| Exporter Java | `opentelemetry-exporter-otlp` | `opentelemetry-exporter-otlp-http` |

Ví dụ endpoint gRPC:

```text
http://otel-collector:4317
```

Ví dụ endpoint HTTP:

```text
http://otel-collector:4318
```

Với OTLP/HTTP, receiver thường cung cấp các đường dẫn riêng theo tín hiệu như `/v1/traces`, `/v1/metrics` và `/v1/logs`. Exporter thường tự xử lý đường dẫn khi được cấu hình endpoint gốc. Cần đọc mô tả endpoint của SDK và Collector để tránh ghép đường dẫn hai lần.

Đường truyền production cần TLS và xác thực phù hợp. Các ví dụ dùng HTTP không mã hóa chỉ phù hợp trong môi trường thử nghiệm hoặc network đã được kiểm soát.

## 7. Dùng SDK autoconfigure

Khi đã có SDK, autoconfigure và exporter trên classpath, ứng dụng có thể khởi tạo SDK từ cấu hình thay vì tự nối từng provider và exporter.

Ví dụ:

```java
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.autoconfigure.AutoConfiguredOpenTelemetrySdk;

public final class TelemetryRuntime {
    private final OpenTelemetrySdk sdk;

    public TelemetryRuntime() {
        this.sdk = AutoConfiguredOpenTelemetrySdk.builder()
            .build()
            .getOpenTelemetrySdk();
    }

    public OpenTelemetrySdk getSdk() {
        return sdk;
    }

    public void shutdown() {
        sdk.close();
    }
}
```

Đoạn mã minh họa cách khởi tạo SDK từ autoconfigure. Trong ứng dụng Spring Boot, nên tạo và quản lý đối tượng này ở một cấu hình trung tâm theo vòng đời ứng dụng, sau đó inject OpenTelemetry API vào các thành phần cần instrumentation. Không tạo SDK trong mỗi controller hoặc service.

Autoconfigure có thể lấy cấu hình từ biến môi trường hoặc system properties. Ví dụ:

```bash
OTEL_SERVICE_NAME=checkout-service
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.3.0,deployment.environment.name=staging
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

Cấu hình này giả định OTLP gRPC exporter có trên classpath và Collector nhận gRPC tại endpoint đã khai báo. Nếu dùng HTTP, thay exporter dependency, protocol và endpoint tương ứng. Cần xác nhận các tín hiệu được bật có implementation tương ứng trong phiên bản SDK.

### 7.1 Autoconfigure khám phá exporter như thế nào?

Các exporter và extension thường đăng ký integration qua cơ chế Service Provider Interface (SPI) của Java. Autoconfigure tìm các thành phần được đóng gói trên classpath, đọc cấu hình và tạo pipeline tương ứng.

Điều này có nghĩa là:

- Có SDK nhưng thiếu exporter: SDK vẫn có thể khởi tạo, nhưng không có exporter OTLP mong muốn.
- Có exporter nhưng không bật autoconfigure hoặc không cấu hình pipeline: exporter có thể không được sử dụng.
- Chọn exporter bằng cấu hình nhưng dependency không có trên classpath: quá trình khởi tạo có thể báo lỗi hoặc không tạo được exporter.
- Có nhiều extension: cần kiểm tra thứ tự, khả năng tương thích và cấu hình của chúng.

Autoconfigure giảm mã khởi tạo nhưng không loại bỏ yêu cầu kiểm soát dependency. Dependency tree vẫn cần được rà soát và version phải đồng bộ.

## 8. Tích hợp trong ứng dụng Spring Boot

Có một số hướng tích hợp phổ biến. Việc lựa chọn phụ thuộc vào việc nhóm muốn quản lý SDK trực tiếp hay để starter/agent đảm nhiệm.

### 8.1 Tự cấu hình SDK trong Spring

Nếu ứng dụng tự quản lý SDK, có thể khai báo một bean hoặc thành phần cấu hình tạo OpenTelemetry SDK một lần trong vòng đời ứng dụng. Các service nhận Tracer hoặc OpenTelemetry qua dependency injection.

Nguyên tắc:

- Tạo SDK ở một vị trí cấu hình trung tâm.
- Dùng chung Resource và cấu hình propagation cho các tín hiệu.
- Chỉ có một chủ thể quản lý SDK trong tiến trình.
- Đảm bảo SDK được shutdown khi ứng dụng dừng.
- Không khởi tạo exporter hoặc provider riêng trong từng bean nghiệp vụ.

Khi dùng Spring lifecycle, có thể dùng callback shutdown hoặc bean destruction để đóng SDK. Việc shutdown cần cho processor và exporter thời gian flush dữ liệu trong hàng đợi.

### 8.2 Dùng Spring Boot starter

OpenTelemetry Java instrumentation cung cấp starter dành cho Spring Boot ở các phiên bản tương ứng. Starter có thể tích hợp cấu hình và instrumentation theo cơ chế Spring. Khi chọn starter:

- Dùng đúng artifact và version tương thích với Spring Boot, Java và OpenTelemetry.
- Đọc tài liệu của đúng major version vì cấu hình và phạm vi instrumentation có thể thay đổi.
- Xác định starter đã cung cấp SDK và exporter nào.
- Tránh khai báo thêm một SDK tự quản lý nếu starter đã sở hữu SDK.
- Kiểm tra các auto-configuration khác của ứng dụng có tạo exporter hoặc provider trùng hay không.

Không nên trộn các hướng dẫn cấu hình của starter, Java agent và SDK tự quản lý mà không xác định thành phần nào sở hữu SDK. Nếu chỉ cần instrumentation tự động ở JVM, Java agent có thể là lựa chọn đơn giản hơn. Nếu cần cấu hình gắn chặt với Spring lifecycle, starter có thể phù hợp.

### 8.3 Dùng Java agent

Java agent thường đóng gói SDK và nhiều instrumentation module. Nếu dùng agent để quản lý telemetry, thông thường không cần thêm một SDK độc lập chỉ để bật exporter hoặc cấu hình pipeline. Mã nghiệp vụ có thể tham chiếu OpenTelemetry API để bổ sung custom spans, nhưng cần giữ version API tương thích với runtime agent.

Cấu hình agent thường được truyền qua biến môi trường hoặc system properties. Agent khởi tạo trước ứng dụng và tự instrument thư viện được hỗ trợ. Hãy kiểm tra log khởi động để xác nhận agent và instrumentation thực sự được nạp.

## 9. Chọn SDK tự cấu hình hay autoconfigure?

| Tiêu chí | SDK cấu hình thủ công | SDK autoconfigure |
| --- | --- | --- |
| Cách khởi tạo | Tạo provider, processor, reader và exporter bằng builder | Đọc cấu hình và khám phá exporter/extension |
| Kiểm soát | Rất rõ từng thành phần và thứ tự | Phụ thuộc cấu hình và thành phần trên classpath |
| Phù hợp | Ứng dụng có pipeline đặc thù hoặc cần cấu hình bằng code | Ứng dụng cần cấu hình theo môi trường |
| Thay đổi endpoint | Có thể phải thay cấu hình code | Thường đổi environment/system properties |
| Rủi ro | Nhiều mã khởi tạo và dễ bỏ sót lifecycle | Thiếu dependency hoặc cấu hình không khớp classpath |

SDK thủ công hữu ích khi cần tùy biến pipeline phức tạp. Autoconfigure phù hợp khi cùng một ứng dụng triển khai ở nhiều môi trường và phần lớn khác biệt nằm ở endpoint, Resource, sampling hoặc exporter.

Không có lựa chọn nào thay thế việc kiểm tra dữ liệu thực tế. Sau khi khởi tạo, hãy xác nhận span, metric và log được tạo đúng, Resource chính xác và exporter gửi dữ liệu thành công.

## 10. Quản lý dependency và tránh xung đột

OpenTelemetry thường xuất hiện cùng Java agent, Spring Boot starter, logging bridge và instrumentation libraries. Nếu mỗi thành phần mang một version API hoặc SDK khác nhau, có thể xảy ra lỗi class loading, NoSuchMethodError hoặc hành vi không nhất quán.

Các nguyên tắc quản lý:

1. Dùng OpenTelemetry BOM để đồng bộ các artifact thuộc cùng bộ phát hành.
2. Kiểm tra dependency tree sau khi thêm starter hoặc instrumentation.
3. Tránh đóng gói SDK vào thư viện dùng chung nếu ứng dụng chủ quản đã quản lý SDK.
4. Không khởi tạo global OpenTelemetry nhiều lần.
5. Tránh đưa cả exporter gRPC và HTTP vào runtime nếu không có nhu cầu.
6. Xác định rõ agent, starter hay code ứng dụng là chủ thể cấu hình SDK.
7. Ghim phiên bản agent và starter theo release đã kiểm thử.
8. Kiểm tra compatibility với phiên bản Java và Spring Boot.

Có thể kiểm tra dependency tree bằng Maven:

```bash
mvn dependency:tree
```

Với Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Nếu phát hiện nhiều version OpenTelemetry, hãy tìm dependency nào kéo version đó vào và xử lý bằng BOM, constraints hoặc exclusion có chủ đích. Không nên thêm exclusion hàng loạt vì có thể loại bỏ module mà starter cần để hoạt động.

## 11. Lựa chọn dependency cho traces, metrics và logs

Không phải mọi ứng dụng đều cần cả ba tín hiệu ngay từ đầu. Hãy xác định mục tiêu quan sát và các dependency tương ứng.

| Nhu cầu | Thành phần cần có | Điểm cần xác minh |
| --- | --- | --- |
| Tạo span thủ công | API Trace | Có SDK hoạt động để thu thập |
| Xuất traces qua OTLP | SDK Trace + OTLP exporter | Protocol, endpoint, sampling |
| Tạo metric thủ công | API Metrics | SDK MeterProvider và reader |
| Xuất metrics qua OTLP | Metric SDK + OTLP exporter | Temporality, aggregation, reader interval |
| Tạo log record qua OTel API | Logs API | SDK Logs và exporter tương thích |
| Gửi log framework có trace context | Logging bridge/appender hoặc instrumentation phù hợp | Không gửi trùng với pipeline logging hiện có |
| Tự khởi tạo pipeline từ config | SDK autoconfigure | Exporter và extension có trên classpath |

Nếu ứng dụng hiện đã dùng hệ thống thu thập logs riêng, không nhất thiết chuyển toàn bộ logs sang OpenTelemetry ngay lập tức. Có thể giữ pipeline logging hiện tại nhưng bổ sung trace ID/span ID vào log pattern nếu integration hỗ trợ. Điều quan trọng là dữ liệu phải có ngữ cảnh liên kết và không bị gửi trùng.

## 12. Kiểm tra cấu hình sau khi khởi tạo

Sau khi thêm dependency và cấu hình, thực hiện một luồng kiểm tra nhỏ:

1. Xác nhận ứng dụng khởi động mà không có lỗi class loading hoặc autoconfigure.
2. Kiểm tra log khởi động cho biết exporter và instrumentation đã được cấu hình.
3. Gửi request thử qua endpoint Spring Boot.
4. Xác nhận span server xuất hiện với Resource có `service.name` đúng.
5. Gọi một dependency như JDBC hoặc HTTP client và xác nhận span con.
6. Ghi một metric thử nghiệm và xác nhận metric reader/exporter hoạt động.
7. Nếu dùng logs pipeline, kiểm tra log record có trace context và không bị gửi trùng.
8. Kiểm tra Collector nhận đúng protocol và chuyển tiếp thành công.
9. Dừng ứng dụng có kiểm soát và xác nhận dữ liệu cuối cùng được flush.

Các lỗi thường gặp:

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Không có telemetry dù mã gọi API | Chỉ có API, chưa có SDK hoặc SDK chưa được đăng ký | Thêm SDK hoặc dùng agent/starter quản lý SDK |
| Autoconfigure không tìm thấy exporter | Thiếu exporter dependency hoặc chọn sai artifact | Thêm đúng exporter cho protocol |
| Không kết nối Collector | Sai endpoint, port, protocol, TLS hoặc DNS | Kiểm tra receiver và cấu hình exporter |
| Lỗi class loading | Dependency version xung đột | Dùng BOM, xem dependency tree |
| Span trùng lặp | Agent, starter và custom instrumentation chồng nhau | Xác định SDK owner và phạm vi instrumentation |
| Metrics không xuất hiện | Thiếu reader hoặc exporter metrics chưa bật | Kiểm tra MeterProvider, reader và pipeline |
| Logs không có trace ID | Logging bridge không giữ context hoặc log ngoài span | Kiểm tra logging integration và context |
| Mất dữ liệu khi shutdown | SDK chưa flush hoặc đóng quá sớm | Đóng SDK theo lifecycle và cấu hình timeout |

## 13. Checklist chọn dependency

- [ ] Xác định ứng dụng dùng Java agent, Spring Boot starter hay SDK tự quản lý.
- [ ] Chỉ thêm API vào thư viện cần instrument; để ứng dụng chủ quản chọn SDK.
- [ ] Thêm SDK khi ứng dụng tự quản lý pipeline.
- [ ] Chọn exporter phù hợp: OTLP gRPC hoặc OTLP HTTP.
- [ ] Thêm SDK autoconfigure nếu cần khởi tạo từ environment/system properties.
- [ ] Dùng OpenTelemetry BOM để đồng bộ version.
- [ ] Kiểm tra module logs riêng hoặc logging bridge nếu muốn xuất logs.
- [ ] Tránh nhiều SDK hoặc nhiều global instance trong cùng tiến trình.
- [ ] Kiểm tra dependency tree và compatibility.
- [ ] Xác nhận traces, metrics, logs, Resource và shutdown flush trong môi trường chạy.

Chọn đúng API, SDK, exporter và autoconfigure giúp ứng dụng Java/Spring Boot có một pipeline telemetry nhất quán. API giữ mã instrumentation độc lập với backend; SDK quản lý dữ liệu trong tiến trình; exporter chuyển dữ liệu qua OTLP; autoconfigure giúp thay đổi cấu hình theo môi trường. Khi xác định rõ một thành phần chịu trách nhiệm khởi tạo SDK và quản lý dependency bằng BOM, ứng dụng có thể mở rộng instrumentation mà vẫn kiểm soát được version, hiệu năng và vòng đời telemetry.
