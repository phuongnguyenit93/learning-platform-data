# Ma trận tương thích giữa JDK, SDK, agent, starter và Collector

Một ứng dụng Java có thể biên dịch và khởi động thành công nhưng telemetry vẫn lỗi khi các thành phần observability không tương thích với nhau. Ví dụ: Java agent không hỗ trợ runtime JDK đang chạy; Spring Boot starter kéo một bộ SDK khác với dependency do ứng dụng khai báo; instrumentation tự động và instrumentation thủ công tạo spans trùng; hoặc Collector binary không chứa exporter/processor được khai báo trong YAML. Vì vậy, cần quản lý tương thích như một ma trận có phiên bản, phạm vi hỗ trợ và bằng chứng kiểm thử rõ ràng.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, ứng dụng Java/Spring Boot kết hợp JDK, OpenTelemetry API/SDK, Java agent hoặc starter, thư viện instrumentation, OTLP exporter và Collector để thu thập traces, metrics và logs. Bài này trình bày cách xây dựng ma trận tương thích, chọn và ghim phiên bản, kiểm tra dependency graph, xác minh component Collector, kiểm thử protocol/schema và nâng cấp theo từng lớp có thể rollback.

## 1. Tương thích là quan hệ giữa nhiều thành phần

Không có một con số phiên bản duy nhất quyết định toàn bộ hệ thống có tương thích hay không. Cần kiểm tra ít nhất các lớp sau:

| Lớp | Thành phần cần ghi nhận | Câu hỏi tương thích |
|---|---|---|
| Runtime | JDK vendor, major/minor, JVM flags, container base image | Runtime có nằm trong baseline hỗ trợ của agent, SDK và framework không? |
| Framework | Spring Boot, Spring Framework, servlet container, HTTP/RPC libraries | Instrumentation có nhận diện đúng framework/API đang dùng không? |
| API/SDK | OpenTelemetry API, SDK, autoconfigure, exporters | Các artifacts có cùng release line và tương thích binary/API không? |
| Instrumentation | Java agent, instrumentation libraries, manual instrumentation | Instrumentation có hỗ trợ JDK/framework/library versions không? Có tạo duplicate spans không? |
| Starter/bridge | Spring Boot starter, Micrometer bridge, logging appender | Auto-configuration có phù hợp Boot line và không tạo provider trùng không? |
| Transport | OTLP/gRPC, OTLP/HTTP, TLS, auth, proxy | Client và receiver có cùng protocol, endpoint và security settings không? |
| Collector | Core/Contrib/custom distribution, component versions | Binary có chứa đúng receivers/processors/exporters/extensions và schema config không? |
| Backend | Trace/metrics/logs ingest, OTLP support, semantic conventions | Backend có nhận signal, attributes, temporality và exemplar theo cách ứng dụng gửi không? |

Tương thích phải được kiểm chứng trên cả đường đi: ứng dụng tạo telemetry, exporter gửi, Collector nhận và xử lý, backend lưu, dashboard truy vấn. Việc hai dependency cùng biên dịch không chứng minh toàn bộ đường telemetry hoạt động.

## 2. Xây dựng ma trận tương thích của một service

Ma trận nên là tài liệu vận hành có thể cập nhật theo mỗi lần nâng cấp. Ghi rõ version chính xác, không chỉ ghi “Java 17”, “OpenTelemetry mới nhất” hoặc “Collector stable”.

Ví dụ mẫu:

| Thành phần | Phiên bản được kiểm thử | Vai trò | Bằng chứng cần lưu |
|---|---|---|---|
| JDK vendor/distribution | `17.x`, vendor và build cụ thể | Runtime ứng dụng | `java -version`, image digest |
| Spring Boot | `3.x.y` | Application framework | Build file và startup log |
| Spring Framework | Version được Boot quản lý | Web/context lifecycle | Resolved dependency tree |
| OpenTelemetry Java agent | `2.x.y` | Auto-instrumentation | JAR checksum, startup args, agent logs |
| OpenTelemetry API/SDK | `1.x.y` hoặc version được BOM quản lý | Manual instrumentation và SDK | Dependency lock/tree |
| OTLP exporter | Version cùng release line SDK | Export metrics/traces/logs | Runtime dependency tree và test export |
| Spring Boot starter/bridge | Artifact/version cụ thể | Auto-configuration | Dependency graph và condition report |
| OpenTelemetry Collector | Distribution, version, image digest | Receive/process/export | Image digest, `components`/startup logs, config validation |
| Backend | Product/version/tenant | Ingest và query | Ingest test, trace/metric/log query |

Không điền một version vào ma trận chỉ vì nó đang có trên Maven Central hoặc container registry. Trạng thái “được hỗ trợ” cần có căn cứ từ release notes/support matrix của nhà cung cấp và kết quả test trên đúng workload.

### 2.1. Trạng thái tương thích nên được chuẩn hóa

| Trạng thái | Ý nghĩa | Quyết định vận hành |
|---|---|---|
| Supported | Nằm trong support range và đã có test cần thiết | Có thể dùng theo chính sách phát hành |
| Tested | Đã chạy test nội bộ nhưng chưa xác nhận support chính thức | Dùng có điều kiện, ghi rõ giới hạn |
| Compatible by protocol | Giao tiếp được qua protocol nhưng chưa test đầy đủ component behavior | Chỉ chấp nhận cho boundary đã kiểm chứng |
| Deprecated | Vẫn hoạt động nhưng upstream khuyến nghị chuyển khỏi | Lập kế hoạch nâng cấp |
| Unsupported | Ngoài support range hoặc không có component/API cần thiết | Không chọn cho production mới |
| Unknown | Chưa có bằng chứng | Không tự suy luận thành supported |

Tách “đã chạy được” khỏi “được upstream hỗ trợ”. Một tổ hợp có thể hoạt động trong smoke test nhưng vẫn nằm ngoài support policy và có rủi ro khi nâng cấp tiếp.

## 3. JDK và Java runtime baseline

JDK là nền tảng thực thi cho Spring Boot, Java agent, SDK và instrumentation libraries. Mỗi release của các thành phần có thể đặt baseline Java khác nhau; baseline có thể thay đổi theo major release.

Khi đánh giá JDK, ghi nhận:

- JDK vendor và distribution, ví dụ Eclipse Temurin, Amazon Corretto hoặc Oracle JDK.
- Major version và build cụ thể.
- JVM implementation và flags.
- Runtime image/digest trong container.
- Classloader/module settings, security manager nếu còn dùng và native library dependencies.
- Architecture/OS nếu agent hoặc exporter có thành phần phụ thuộc nền tảng.

### 3.1. Phân biệt compile JDK và runtime JDK

Ứng dụng có thể được compile bằng JDK mới nhưng chạy trong container với JRE/JDK cũ hơn. Cần kiểm tra runtime thực tế trong process, không chỉ toolchain của build.

Ví dụ:

```bash
java -version
javac -version
```

`javac -version` phản ánh compiler được gọi trong môi trường kiểm tra; `java -version` trong container đang chạy mới cho biết runtime process sử dụng. Với container, chạy lệnh trong đúng image/pod hoặc ghi lại build metadata và image digest.

### 3.2. Kiểm tra class file và bytecode baseline

Thư viện instrumentation có thể được build với bytecode level cao hơn JDK runtime của ứng dụng. Khi đó có thể gặp `UnsupportedClassVersionError` trước khi instrumentation hoạt động.

Kiểm tra:

- Bytecode target của ứng dụng.
- Bytecode baseline của agent extension hoặc instrumentation library bổ sung.
- Java runtime tối thiểu được ghi trong release notes.
- Dependencies bắc cầu có nâng baseline Java không.

Không suy ra runtime support chỉ từ việc ứng dụng compile thành công. Agent có thể được nạp trước khi Spring Boot khởi động và gây lỗi ở giai đoạn JVM startup.

### 3.3. JDK vendor và JVM differences

Các JDK phân phối tương thích ở mức Java specification nhưng có thể khác build, flags, container awareness, TLS providers hoặc native runtime behavior. Khi thay vendor hoặc base image, chạy lại smoke tests cho:

- JVM startup với `-javaagent`.
- HTTP/gRPC instrumentation.
- TLS handshake đến Collector.
- JVM/runtime metrics.
- Shutdown và flush exporter.
- Memory/CPU overhead trong container.

## 4. Spring Boot và Spring Framework compatibility

Spring Boot quản lý nhiều dependency thông qua dependency management. Starter hoặc bridge observability cần tương thích với Boot line, Spring Framework, servlet stack, Micrometer và logging implementation.

Các điểm cần kiểm tra:

- Spring Boot version và Spring Framework version được resolve.
- Spring MVC hay WebFlux; servlet container hay reactive runtime.
- Micrometer Observation/Metrics versions do Boot quản lý.
- Logging backend là Logback, Log4j2 hay JUL bridge.
- HTTP client/server libraries và phiên bản tương ứng.
- Auto-configuration conditions và bean lifecycle.

### 4.1. Spring Boot starter không phải Java agent

Starter thường tích hợp với Spring application context và auto-configuration. Java agent được nạp ở cấp JVM và instrument các thư viện được hỗ trợ mà không cần thay đổi nhiều code ứng dụng.

| Cách tích hợp | Điểm mạnh | Rủi ro cần kiểm soát |
|---|---|---|
| Java agent | Instrumentation rộng cho framework/client libraries được hỗ trợ; triển khai qua JVM args | Có thể instrument cùng boundary với starter/manual code; cần kiểm tra compatibility của agent và library |
| Spring Boot starter | Cấu hình qua Spring context, thuận tiện inject SDK và quản lý bean | Phụ thuộc Boot line, autoconfiguration và dependency management |
| SDK/API thủ công | Kiểm soát instrumentation và semantics | Phải tự quản lý provider, reader, exporter, lifecycle và propagation |
| Kết hợp agent + manual API | Dùng agent cho auto-instrumentation, API cho domain spans/metrics | Phải chia rõ ownership; tránh tự tạo provider/exporter hoặc spans trùng |

Không mặc định cài đồng thời agent và starter sẽ tốt hơn. Nếu dùng cả hai, xác định thành phần nào chịu trách nhiệm tạo server/client spans, logging correlation, metrics reader và exporter. Chạy integration test để phát hiện duplicate spans hoặc hai đường export cùng một signal.

### 4.2. Spring Boot major upgrade

Major upgrade của Spring Boot có thể thay Java baseline, Spring Framework, servlet APIs, Micrometer, logging và auto-configuration behavior. Khi nâng Boot, cần nâng/test starter tương ứng và xác minh instrumentation của agent với framework version mới.

Đặc biệt kiểm tra:

- `javax.*` và `jakarta.*` namespace transitions ở các stack có liên quan.
- Servlet container và web framework instrumentation.
- WebFlux/Reactor Context propagation.
- Micrometer bridge và Observation conventions.
- Logging appender/bridge, đặc biệt khi thay logging backend.
- Auto-configuration ordering và conditional beans.

Không chỉ đổi Boot version rồi giữ nguyên mọi starter/bridge mà không xem dependency tree và startup condition report.

## 5. OpenTelemetry Java API và SDK version alignment

OpenTelemetry Java API là contract mà code instrumentation gọi. SDK cung cấp implementation như tracer/meter providers, samplers, processors, readers và exporters. Các artifacts liên quan nên được quản lý theo một release line tương thích.

Các artifacts thường gặp:

- `opentelemetry-api`
- `opentelemetry-context`
- `opentelemetry-sdk`
- `opentelemetry-sdk-trace`
- `opentelemetry-sdk-metrics`
- `opentelemetry-sdk-logs` nếu dùng logs SDK tương ứng
- `opentelemetry-exporter-otlp`
- Instrumentation libraries và semantic conventions artifacts

Không khai báo từng artifact với version tùy ý. Dùng OpenTelemetry BOM hoặc dependency management được dự án phê duyệt để giữ các artifacts trong cùng release family.

### 5.1. Maven BOM

Ví dụ minh họa dependency management:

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

<dependencies>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-api</artifactId>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-sdk</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

`1.x.y` là placeholder, không phải version có thể copy nguyên vào production. Chọn một BOM release đã được kiểm thử; thêm exporter và instrumentation artifacts theo nhu cầu. Kiểm tra starter có BOM riêng hoặc dependency constraints riêng để tránh hai BOM ghi đè lẫn nhau.

### 5.2. Gradle platform

Ví dụ:

```kotlin
dependencies {
    implementation(platform("io.opentelemetry:opentelemetry-bom:1.x.y"))
    implementation("io.opentelemetry:opentelemetry-api")
    runtimeOnly("io.opentelemetry:opentelemetry-sdk")
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")
}
```

Nếu Spring Boot plugin hoặc starter import dependency platform khác, kiểm tra dependency constraints và resolved versions. Không dùng force resolution để ép một artifact riêng lẻ về version mong muốn nếu chưa biết các artifacts khác có tương thích hay không.

### 5.3. API/SDK version skew

Version skew giữa API và SDK có thể gây lỗi linkage hoặc hành vi không như mong đợi, nhất là khi code dùng API mới nhưng runtime SDK cũ. Các biểu hiện có thể gồm:

- `NoSuchMethodError` hoặc `NoClassDefFoundError`.
- `ClassCastException` do classloader/version conflict.
- Instrument được tạo nhưng provider/reader không hoạt động.
- Exporter không hỗ trợ data model hoặc configuration mà code kỳ vọng.

Kiểm tra resolved dependency tree, tránh duplicate versions và dùng BOM để đồng bộ. Với starter kéo dependency transitively, xác minh version cuối cùng sau khi Maven/Gradle resolution hoàn tất.

## 6. Java agent version độc lập với SDK BOM của ứng dụng

Java agent thường được phân phối như một JAR riêng, được nạp qua `-javaagent`. Agent version không tự động được quản lý bởi Maven BOM của các dependency ứng dụng.

Ghi nhận:

- Agent release/version và checksum.
- Java runtime baseline của agent.
- Instrumentation modules được bật/tắt.
- Compatibility của từng instrumentation với framework/library version.
- OTLP exporter behavior và defaults của agent release.
- Extension JARs bổ sung và compatibility với agent API.

Ví dụ JVM startup:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=orders-api \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -jar app.jar
```

Đường dẫn và thuộc tính là ví dụ. Trong production nên ghim image/JAR digest và quản lý config qua deployment system. Không tải agent “latest” khi process khởi động vì cùng một image có thể chạy behavior khác nhau ở các lần deploy.

### 6.1. Agent classloader và application dependencies

Java agent có cơ chế classloader/instrumentation riêng. Không nên giả định dependency SDK trong application classpath sẽ luôn thay thế SDK được agent sử dụng hoặc ngược lại.

Nếu ứng dụng dùng agent cho auto-instrumentation và OpenTelemetry API cho custom spans:

- Dùng API phù hợp với agent instrumentation contract.
- Lấy global `OpenTelemetry` instance theo cách được agent/autoconfigure hỗ trợ nếu muốn dùng chung provider.
- Không tự tạo SDK provider thứ hai nếu không có mục tiêu tách biệt rõ ràng.
- Không bundle một bản instrumentation runtime khác chỉ để thêm một span thủ công.
- Test classloader boundaries và shutdown behavior.

## 7. Spring Boot starter, Micrometer và logging bridges

Starter có thể cấu hình SDK/provider, exporter, resource attributes và instrumentation bridge thông qua Spring auto-configuration. Phiên bản starter cần tương thích với Boot/Spring line và các OpenTelemetry artifacts mà nó kéo vào.

Khi dùng Micrometer cùng OpenTelemetry, xác định rõ:

- Metrics đang được ghi qua Micrometer registry nào.
- Có OpenTelemetry MeterProvider hoặc bridge/registry export metrics không.
- Observation instrumentation tạo spans hay chỉ tạo metrics.
- Có hai exporter cùng export một metric không.
- Metric names/attributes có thay đổi do conventions hoặc bridge version không.

Với logs, xác định logging appender/bridge nào tạo OTLP logs và cách trace context được gắn vào log records. Không thêm nhiều appender gửi cùng một event đến cùng backend nếu không có deduplication strategy.

### 7.1. Kiểm tra auto-configuration

Khi starter không khởi tạo như mong đợi:

1. Bật condition evaluation report trong môi trường kiểm thử.
2. Xác nhận auto-configuration class được phát hiện.
3. Kiểm tra bean bị back off vì ứng dụng đã khai báo bean cùng loại.
4. Xác nhận exporter/reader được tạo và gắn vào provider.
5. Kiểm tra lifecycle shutdown của beans.
6. Kiểm tra cấu hình environment/property thực tế.

Một ứng dụng có thể khởi động bình thường nhưng starter đã back off vì có bean tùy chỉnh; khi đó không có reader/exporter mà developer nghĩ starter sẽ tạo.

## 8. Collector distribution và component compatibility

OpenTelemetry Collector có thể được đóng gói thành nhiều distributions. Không phải mọi binary đều chứa cùng receivers, processors, exporters hoặc extensions.

| Distribution type | Đặc điểm | Câu hỏi cần xác minh |
|---|---|---|
| Core/minimal | Chỉ chứa tập component cơ bản được build vào distribution | YAML có tham chiếu component không có trong binary không? |
| Contrib | Có thêm nhiều community components | Component có còn được hỗ trợ và config schema có đúng version không? |
| Custom distribution | Được build với manifest/component set riêng | Build manifest có pin đúng module và version không? |
| Vendor distribution | Có component và extension riêng của nhà cung cấp | Có thay đổi behavior, support window hoặc config fields không? |

Một YAML hợp lệ về cú pháp vẫn có thể thất bại vì binary không có component factory tương ứng. Khi chọn image, ghi rõ distribution, version, image digest và component inventory.

### 8.1. Component IDs và pipeline wiring

Ví dụ YAML khai báo exporter:

```yaml
exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]
```

Component ID `otlp/backend` phải khớp chính xác giữa top-level declaration và pipeline. Nếu đổi exporter type hoặc component ID, cần cập nhật mọi pipeline tham chiếu. Receiver/processor/exporter khai báo nhưng không được tham chiếu vào `service.pipelines` sẽ không tự chạy trong pipeline đó.

### 8.2. Validate cấu hình bằng đúng binary

Validate config bằng cùng distribution/version với image sẽ triển khai. Ví dụ lệnh thường dùng:

```bash
otelcol-contrib validate --config=collector.yaml
```

Tên binary có thể là `otelcol`, `otelcol-contrib` hoặc binary custom. Kiểm tra CLI của đúng image. Validation có thể phát hiện component không tồn tại, field sai hoặc config không hợp lệ; nó không chứng minh endpoint backend có thể kết nối hoặc payload thực tế được xử lý đúng.

## 9. OTLP protocol compatibility giữa SDK/agent và Collector

Ứng dụng và Collector cần thống nhất protocol, endpoint, TLS và authentication.

| Protocol | Port convention phổ biến | Endpoint |
|---|---:|---|
| OTLP/gRPC | 4317 | Host/port receiver gRPC |
| OTLP/HTTP protobuf | 4318 | HTTP endpoint với signal paths như `/v1/traces`, `/v1/metrics`, `/v1/logs` |

Port là convention; cấu hình có thể dùng port khác. Không ghép signal path HTTP vào endpoint gRPC. Nếu dùng endpoint chung và endpoint riêng cho từng signal, kiểm tra quy tắc URL của SDK/agent version.

Kiểm tra tương thích transport:

- SDK/agent có hỗ trợ protocol đang chọn không.
- Collector receiver đã bật đúng protocol chưa.
- Load balancer/proxy có hỗ trợ gRPC/HTTP2 nếu cần không.
- TLS CA/SAN/client certificate có khớp không.
- Authentication headers/tenant metadata có được forward không.
- Timeout, retry và compression có được hai phía hỗ trợ không.
- Proxy/ingress có giữ đúng HTTP paths và content type không.

Protocol tương thích ở mức wire format không bảo đảm mọi feature của SDK/Collector đều giống nhau. Ví dụ, exporter có thể gửi được spans nhưng metrics temporality, logs body mapping hoặc exemplar support cần kiểm tra riêng.

## 10. Tương thích theo từng signal

Traces, metrics và logs có lifecycle và maturity khác nhau. Đánh giá từng signal riêng thay vì kết luận “OTLP hoạt động” sau một trace smoke test.

| Signal | Ứng dụng cần có | Collector cần có | Bằng chứng |
|---|---|---|---|
| Traces | TracerProvider, sampler, span processor, exporter | OTLP receiver traces pipeline và trace exporter | Trace có root/child spans, resource và status đúng |
| Metrics | MeterProvider, MetricReader, aggregation, exporter hoặc scrape endpoint | OTLP/prometheus receiver và metrics pipeline | Counter/histogram/gauge có datapoints, temporality đúng |
| Logs | Logging bridge/appender hoặc logs SDK/exporter | OTLP/filelog receiver và logs pipeline | Body, severity, timestamp, Resource và trace context đúng |

Một agent version có thể hỗ trợ traces và metrics theo cách đã ổn định nhưng logs integration có mức hỗ trợ khác. Kiểm tra release notes và feature status của đúng version trước khi bật toàn bộ signals.

## 11. Semantic conventions và schema evolution

Semantic conventions định nghĩa tên attributes và ý nghĩa của chúng, ví dụ HTTP method, route, server address, database operation và messaging attributes. Khi conventions thay đổi, backend query hoặc dashboard có thể không còn khớp dù telemetry vẫn được export.

Quản lý các yếu tố:

- Java agent/instrumentation version có thể thay tên hoặc thêm attributes.
- Manual instrumentation cần thống nhất với conventions đang dùng.
- Spring/Micrometer bridge có thể map tên metrics khác với OTel SDK thuần.
- Collector transform có thể đổi/xóa attributes.
- Backend có thể áp dụng mapping hoặc normalization riêng.
- `schema_url`/schema version có thể biểu thị convention schema gắn với Resource hoặc instrumentation scope.

Trước khi nâng instrumentation version, so sánh payload trước/sau cho một HTTP request, DB call, RPC và message. Kiểm tra service identity, route, status, exception, messaging attributes, metric names và units. Cập nhật dashboard/alerts nếu schema thay đổi có chủ đích.

Không dùng raw URL, user ID hoặc request ID làm semantic attributes chỉ vì chúng dễ truy vấn; conventions không thay thế cardinality và privacy policy.

## 12. Version skew và các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
|---|---|---|
| `UnsupportedClassVersionError` | Agent/library bytecode cần JDK mới hơn runtime | Kiểm tra Java baseline và class file level |
| `NoSuchMethodError` | API/SDK/exporter versions lệch nhau | Kiểm tra resolved dependency tree và BOM |
| `NoClassDefFoundError` | Thiếu artifact hoặc classloader conflict | Kiểm tra runtime classpath/agent logs |
| App khởi động nhưng không có metrics | Reader không được đăng ký hoặc starter auto-config back off | Kiểm tra MeterProvider/reader beans và SDK config |
| Duplicate spans | Agent, starter và manual instrumentation cùng instrument một boundary | So sánh span names/kinds và tắt một owner |
| Collector báo unknown component | Binary không chứa component hoặc ID/type sai | Kiểm tra distribution/component inventory |
| Collector config parse fail sau upgrade | Field đổi/deprecated hoặc schema mới | Validate bằng binary mới và đọc migration notes |
| HTTP hoạt động nhưng gRPC lỗi | Proxy/HTTP2/TLS hoặc protocol mismatch | Test từ đúng network namespace và inspect transport |
| Trace có nhưng metrics/logs mất | Signal reader/exporter/pipeline khác nhau | Kiểm tra riêng từng signal |
| Dashboard trống sau agent upgrade | Semantic convention hoặc Resource attribute đổi | So sánh payload và query filters |
| Tail sampling thiếu trace | Routing hoặc state/policy không tương thích topology | Kiểm tra trace-aware routing và sampling metrics |
| Shutdown mất dữ liệu | SDK/Collector shutdown hoặc queue semantics khác kỳ vọng | Test force flush, retry và persistent queue |

## 13. Ma trận kiểm thử tối thiểu

Không nhất thiết test mọi tổ hợp JDK × Boot × agent × SDK × Collector nếu số lượng quá lớn. Chọn các tổ hợp được hỗ trợ, tổ hợp đang chạy production và tổ hợp có rủi ro cao.

| Test | Mục tiêu | Kết quả cần lưu |
|---|---|---|
| JVM startup | Agent/SDK nạp trên JDK thực tế | Startup logs, `java -version`, process args |
| Framework smoke test | HTTP, DB, RPC và messaging instrumentation | Spans có đúng kind/attributes và không duplicate |
| Manual API test | API/SDK version tương thích | Custom span/counter/histogram được export |
| Spring auto-config test | Starter tạo đúng beans và reader/exporter | Condition report, bean graph, metrics/logs output |
| OTLP gRPC test | App ↔ Collector gRPC | Receiver accepted và exporter/backend có dữ liệu |
| OTLP HTTP test | App ↔ Collector HTTP/protobuf | Signal paths, status codes và payload đúng |
| Signal completeness | Traces, metrics, logs hoạt động độc lập | Smoke marker cho từng signal |
| Collector config validation | Component/schema có trong distribution | Validate output và startup logs |
| Semantic convention diff | Upgrade không đổi schema ngoài dự kiến | Payload snapshots và query checks |
| Load test | Overhead, throughput và queue capacity | CPU/RAM/latency/queue/error metrics |
| Shutdown test | Flush/retry/queue behavior | Dữ liệu cuối, exit logs và queue state |
| Rollback test | Quay về cặp version/config trước | App và Collector khởi động, ingest lại thành công |

## 14. Chọn các tổ hợp test theo rủi ro

Một chiến lược thực tế gồm:

1. **Baseline:** tổ hợp đang chạy production, dùng làm mốc so sánh.
2. **Target:** tổ hợp JDK/framework/agent/SDK/Collector dự định nâng cấp.
3. **Boundary:** JDK thấp nhất và cao nhất nằm trong support range của ứng dụng.
4. **Integration:** Spring Boot major line, HTTP client/server, gRPC và broker versions thực tế.
5. **Distribution:** Collector core/contrib/custom đúng image production.
6. **Failure:** backend unavailable, TLS/auth lỗi, queue đầy và Collector restart.
7. **Rollback:** quay lại version/config trước mà không làm hỏng persistent queue hoặc schema.

Nếu thay đổi nhiều lớp cùng lúc, cần có test riêng cho tổ hợp cuối và giữ artifact/config của baseline để so sánh. Với hệ thống lớn, có thể duy trì một compatibility lane cho phiên bản sắp phát hành và một lane production hiện tại.

## 15. Quy trình nâng cấp theo từng lớp

Nâng cấp tuần tự giúp xác định thay đổi nào gây regression:

### Bước 1: Chốt baseline

- Ghi version JDK, Spring Boot, agent, SDK, starter, Collector và backend.
- Lưu image/JAR digests và resolved dependency tree.
- Ghi cấu hình hiệu lực, pipeline và smoke-test output.
- Xác định SLO về telemetry loss, delay, overhead và cardinality.

### Bước 2: Kiểm tra release notes và support range

- Xem JDK baseline và framework compatibility.
- Kiểm tra API/SDK/exporter release alignment.
- Kiểm tra agent instrumentation support và breaking changes.
- Kiểm tra starter/Boot compatibility.
- Kiểm tra Collector component availability và config migrations.
- Kiểm tra backend OTLP/signal support.

### Bước 3: Nâng một lớp ở staging

Ví dụ, nếu nâng Java agent, giữ JDK, Spring Boot, SDK dependencies và Collector ở baseline hiện tại. Chạy startup, HTTP/RPC/messaging smoke tests, metrics/logs tests, load test và shutdown test.

### Bước 4: Nâng Collector riêng

- Pin image digest.
- Validate config bằng binary đích.
- Kiểm tra component inventory và storage compatibility.
- Canary một instance.
- Kiểm tra cả traces, metrics và logs.

### Bước 5: Nâng SDK/starter hoặc Spring Boot

- Dùng BOM/dependency constraints.
- Xem dependency graph sau resolution.
- Kiểm tra auto-configuration và duplicate instrumentation.
- Chạy lại tests theo framework integration.

### Bước 6: Canary và rollout

- Gửi một phần traffic hoặc một nhóm workload qua version mới.
- So sánh accepted/refused/exported data, span structure, metric names, log fields và resource attributes.
- Theo dõi CPU, memory, GC, queue, latency và backend ingest.
- Chỉ tăng rollout khi tiêu chí đã đạt.

### Bước 7: Rollback nếu cần

- Khôi phục cặp JAR/image và config đã kiểm chứng.
- Kiểm tra compatibility của persistent queue/checkpoint state.
- Khôi phục dashboard/query nếu semantic conventions đã đổi.
- Xác minh không có duplicate ingest hoặc gap kéo dài.

## 16. Quản lý version pinning và supply chain

Không dùng `latest`, version range mở hoặc tải artifact không kiểm chứng trong production. Ghim:

- JDK container image theo tag bất biến hoặc digest.
- Java agent JAR theo release và checksum.
- Maven/Gradle dependency versions qua BOM/lockfile.
- Spring Boot plugin/starter versions.
- Collector image theo distribution, version và digest.
- Custom Collector build manifest và component versions.

Quy trình supply chain nên có checksum/signature verification theo nguồn cung cấp, dependency scanning và kiểm soát thay đổi. Nếu một agent extension hoặc custom Collector component được thêm, ghi rõ nguồn, version, license và support owner.

Không tự động nâng telemetry components cùng lúc với application dependencies nếu không có compatibility tests. Một thay đổi observability có thể tác động đến mọi request dù code nghiệp vụ không đổi.

## 17. Quản trị cấu hình và ownership

Một ma trận chỉ có giá trị nếu biết ai chịu trách nhiệm cập nhật:

| Hạng mục | Owner gợi ý | Việc cần duy trì |
|---|---|---|
| JDK/base image | Runtime/platform team | Support window, security patch và runtime tests |
| Spring Boot/starter | Application platform team | BOM, auto-configuration và framework compatibility |
| OTel API/SDK/agent | Observability platform team | Version policy, instrumentation tests và release notes |
| Collector distribution/config | Observability operations | Component inventory, config validation, rollout/rollback |
| Backend/dashboards | Observability operations | Signal ingest, schema, retention và query compatibility |
| Service instrumentation | Service team | Custom spans/metrics, attributes, privacy và test coverage |

Mỗi thay đổi nên có owner, ngày đánh giá lại, version trước/sau, lý do nâng cấp, test evidence và rollback path. Không để một service tự kéo agent/starter version khác chính sách mà không ghi nhận.

## 18. Ví dụ mẫu ghi nhận compatibility decision

```yaml
runtime:
  jdk_vendor: "Eclipse Temurin"
  jdk_version: "17.x.y"
  image_digest: "sha256:<approved-digest>"
framework:
  spring_boot: "3.x.y"
opentelemetry:
  java_agent:
    version: "2.x.y"
    checksum: "<verified-checksum>"
  api_sdk_bom: "1.x.y"
  starter: "<artifact-and-version-or-none>"
collector:
  distribution: "contrib"
  version: "0.x.y"
  image_digest: "sha256:<approved-digest>"
  components:
    - otlp
    - batch
    - memory_limiter
    - otlp_exporter
compatibility:
  status: "tested"
  test_run: "<pipeline-run-or-report-id>"
  checked_at: "<YYYY-MM-DD>"
  owner: "observability-platform"
```

Đây là format tham khảo, không phải schema bắt buộc. Placeholder phải được thay bằng giá trị đã xác minh; không lưu credentials hoặc token trong file compatibility.

## 19. Những điểm cần ghi nhớ

- Tương thích là quan hệ giữa JDK, Spring Boot/framework, API/SDK, agent, starter, Collector và backend.
- Ghi version chính xác, vendor, image/JAR digest và dependency tree; không dùng “latest” làm version policy.
- Compile JDK và runtime JDK có thể khác nhau; kiểm tra baseline và bytecode của agent/dependencies.
- Java agent là artifact riêng, không tự động được Maven BOM quản lý.
- Dùng BOM/dependency management để giữ OpenTelemetry API/SDK/exporter artifacts cùng release line.
- Starter cần tương thích với Spring Boot line, auto-configuration, Micrometer và logging stack.
- Kết hợp agent, starter và manual instrumentation cần ownership rõ để tránh duplicate spans/providers/exporters.
- Collector core, contrib, custom và vendor distributions có component sets khác nhau.
- Validate config bằng đúng Collector binary/version; cú pháp hợp lệ không chứng minh backend connectivity.
- Kiểm thử OTLP/gRPC và OTLP/HTTP riêng; port 4317/4318 chỉ là convention phổ biến.
- Đánh giá traces, metrics và logs riêng vì reader/exporter/component support có thể khác nhau.
- Semantic convention changes có thể làm dashboard/query cũ không còn khớp dù telemetry vẫn được export.
- Nâng từng lớp, canary, đo overhead và giữ cặp version/config rollback đã kiểm chứng.
- Ma trận phải có trạng thái supported/tested/unknown và owner chịu trách nhiệm cập nhật.
