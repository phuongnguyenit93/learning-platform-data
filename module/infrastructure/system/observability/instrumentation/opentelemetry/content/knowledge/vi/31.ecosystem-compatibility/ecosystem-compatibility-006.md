# Shim OpenTracing/OpenCensus đã deprecated: nhận diện và chuyển đổi hệ thống cũ

OpenTracing và OpenCensus là hai nền tảng instrumentation tiền nhiệm của OpenTelemetry. Trong các ứng dụng Java/Spring Boot lâu năm, thư viện HTTP client, gRPC, database hoặc mã nghiệp vụ có thể vẫn dùng API của hai nền tảng này. OpenTelemetry Java cung cấp các shim để những thành phần cũ tiếp tục phát telemetry qua OpenTelemetry SDK trong giai đoạn chuyển đổi.

Các shim hiện đã được đánh dấu deprecated. Điều đó có nghĩa hệ sinh thái khuyến nghị chuyển sang API và instrumentation OpenTelemetry gốc; nó không có nghĩa mọi artifact shim đã bị xóa ngay hoặc ứng dụng đang dùng shim phải dừng hoạt động lập tức. Cần nhận diện đúng API cũ, kiểm tra artifact và phiên bản, giữ một đường export thống nhất, rồi thay thế instrumentation từng phần có kiểm thử.

## 1. Phân biệt OpenTracing, OpenCensus và OpenTelemetry

Hai dự án tiền nhiệm có phạm vi khác nhau:

- **OpenTracing** tập trung vào API tracing trung lập cho tracer, span, scope và propagation.
- **OpenCensus** cung cấp cả tracing lẫn stats/metrics, cùng các thành phần agent và protocol.
- **OpenTelemetry** hợp nhất hướng phát triển của hai dự án, cung cấp API, SDK, instrumentation, semantic conventions và OTLP cho traces, metrics, logs.

| Nền tảng | Signal/API chính | Thành phần thường gặp trong Java |
| --- | --- | --- |
| OpenTracing | Traces | \`io.opentracing.Tracer\`, \`Span\`, \`Scope\`, \`GlobalTracer\` |
| OpenCensus | Traces và metrics/stats | \`io.opencensus.trace\`, \`io.opencensus.stats\`, \`StatsRecorder\` |
| OpenTelemetry | Traces, metrics, logs | \`io.opentelemetry.api\`, SDK và OTLP exporters |

OpenTelemetry không chỉ đổi package name. Data model, Context, metric instruments, semantic conventions và cách export có thể khác. Một shim giúp nối API cũ với SDK mới; nó không tự động biến mọi instrumentation cũ thành instrumentation OpenTelemetry gốc.

## 2. Deprecated có nghĩa gì ở thời điểm hiện tại?

Cần phân biệt ba mức:

1. **Dự án/API tiền nhiệm đã ngừng phát triển:** OpenTracing và OpenCensus đã được archive.
2. **Yêu cầu tương thích trong OpenTelemetry Specification đã deprecated:** dự án không còn yêu cầu triển khai tương thích mới cho mọi SDK.
3. **Artifact shim cụ thể đã deprecated:** API của shim được đánh dấu không nên dùng cho phát triển mới, nhưng có thể vẫn tồn tại để hỗ trợ hệ thống cũ.

Các mốc hiện hành:

| Hạng mục | Mốc deprecated | Mốc loại bỏ sớm nhất được nêu trong specification |
| --- | --- | --- |
| OpenTracing compatibility requirements | Tháng 3/2026 | Không sớm hơn tháng 3/2027 |
| OpenCensus compatibility requirements | Tháng 6/2026 | Không sớm hơn tháng 6/2027 |

OpenCensus đã được archive từ năm 2023. Tài liệu OpenTelemetry cũng nói rõ việc deprecated yêu cầu tương thích không đồng nghĩa xóa shim ngay; shim hiện có có thể tiếp tục được hỗ trợ trong giai đoạn chuyển tiếp.

Trong OpenTelemetry Java, README của cả OpenTracing shim và OpenCensus shim đều cảnh báo trạng thái deprecated và khuyến nghị chuyển sang OpenTelemetry API. Vì artifact và mức hỗ trợ có thể thay đổi theo release, kiểm tra README, Javadoc và release notes của đúng phiên bản trước khi nâng cấp.

## 3. Nhận diện shim trong codebase Java

Tìm các import và dependency cũ trước khi thay đổi cấu hình.

| Dấu hiệu | Có thể đang dùng |
| --- | --- |
| \`io.opentracing.Tracer\` | OpenTracing API |
| \`io.opentracing.util.GlobalTracer\` | OpenTracing global tracer |
| \`io.opentracing.Span\` và \`io.opentracing.Scope\` | OpenTracing manual instrumentation |
| \`io.opencensus.trace.Tracing\` | OpenCensus tracing |
| \`io.opencensus.stats.Stats\` | OpenCensus metrics/stats |
| \`io.opencensus.exporter.*\` | OpenCensus exporter |
| \`opentelemetry-opentracing-shim\` | Bridge OpenTracing API sang OpenTelemetry SDK |
| \`opentelemetry-opencensus-shim\` | Bridge OpenCensus traces/metrics sang OpenTelemetry |

Ngoài source code, kiểm tra dependency tree vì một thư viện bên thứ ba có thể kéo OpenTracing hoặc OpenCensus API theo dạng transitive dependency. Không xóa một artifact chỉ vì thấy nó trong dependency tree; xác định thư viện nào thực sự gọi API và liệu shim có đang cung cấp compatibility cho nó hay không.

## 4. Hai shim có hướng adapter khác nhau

Tên shim có thể gây nhầm lẫn. Cả hai đều giúp telemetry cũ đi vào pipeline OpenTelemetry, nhưng cơ chế API không giống hệt nhau.

- **OpenTracing shim:** nhận OpenTelemetry instance và tạo một implementation của OpenTracing \`Tracer\`. Thư viện cũ gọi OpenTracing API; span được ghi qua OpenTelemetry Tracer/SDK.
- **OpenCensus shim:** làm cho OpenCensus instrumentation có thể gửi trace spans vào OpenTelemetry trace pipeline; với metrics, shim cung cấp MetricProducer để SDK thu thập OpenCensus metrics.

~~~mermaid
flowchart TD
    A[Legacy OpenTracing instrumentation] --> B[OpenTracing Tracer shim]
    C[Legacy OpenCensus instrumentation] --> D[OpenCensus trace bridge]
    C2[OpenCensus stats] --> E[OpenCensus MetricProducer]
    B --> F[OpenTelemetry SDK]
    D --> F
    E --> F
    F --> G[OTLP exporter]
    G --> H[OpenTelemetry Collector]
    H --> I[Telemetry backend]
~~~

Shim là adapter chạy trong tiến trình ứng dụng. Nó không phải Collector processor hoặc receiver và không thay thế việc cấu hình SDK, Resource, sampling, exporter hay Collector.

## 5. OpenTracing shim trong Java

OpenTracing shim cho phép một ứng dụng dùng OpenTelemetry SDK làm nền export, trong khi các thư viện chưa chuyển đổi vẫn gọi OpenTracing API.

Artifact Maven:

~~~xml
<dependency>
  <groupId>io.opentelemetry</groupId>
  <artifactId>opentelemetry-opentracing-shim</artifactId>
</dependency>
~~~

Quản lý version đồng bộ với OpenTelemetry Java BOM hoặc dependency management của nền tảng. Không ghim một version shim khác với API/SDK nếu chưa xác minh compatibility matrix.

Ví dụ tạo OpenTracing Tracer từ OpenTelemetry instance:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.opentracingshim.OpenTracingShim;
import io.opentracing.Tracer;
import io.opentracing.util.GlobalTracer;

OpenTelemetry openTelemetry = obtainConfiguredOpenTelemetry();

Tracer legacyTracer =
    OpenTracingShim.createTracerShim(openTelemetry);

GlobalTracer.registerIfAbsent(legacyTracer);
~~~

Sau khi đăng ký, thư viện cũ lấy tracer từ OpenTracing \`GlobalTracer\` và ghi span thông qua shim. \`obtainConfiguredOpenTelemetry()\` đại diện cho instance đã được ứng dụng, framework hoặc Java Agent cấu hình; đây không phải API OpenTelemetry có sẵn.

Nếu Java Agent hoặc Spring Boot integration đã sở hữu SDK toàn cục, hãy lấy đúng OpenTelemetry instance mà runtime quản lý. Không tạo thêm một SDK độc lập chỉ để khởi tạo shim, vì điều đó có thể tạo hai pipeline, hai Resource identity hoặc hai exporter khác nhau.

## 6. Kiểm tra GlobalTracer registration

\`GlobalTracer.registerIfAbsent()\` không thay thế tracer đã đăng ký trước đó. Nếu một framework hoặc agent đã đăng ký implementation khác, shim mới có thể không được sử dụng.

Trước khi rollout:

- Xác định ai khởi tạo OpenTelemetry SDK.
- Xác định ai đăng ký OpenTracing GlobalTracer.
- Kiểm tra thứ tự bootstrap trong Spring context hoặc application server.
- Xác nhận thư viện cũ thực sự gọi GlobalTracer mà ứng dụng đã cấu hình.
- Kiểm tra không có hai tracer implementation cạnh tranh.
- Tạo một trace thử và xác nhận span cũ xuất hiện trong cùng backend với span OpenTelemetry mới.

Không khởi tạo một OpenTelemetry SDK trong mỗi Spring bean hoặc mỗi request. Provider và exporter thường có lifecycle cấp ứng dụng.

## 7. OpenTracing instrumentation tiếp tục hoạt động trong giai đoạn chuyển tiếp

Ví dụ code cũ:

~~~java
Tracer tracer = GlobalTracer.get();

Span span = tracer.buildSpan("inventory.reserve").start();
try (io.opentracing.Scope scope = tracer.scopeManager().activate(span)) {
    inventoryService.reserve(sku);
} catch (RuntimeException error) {
    span.setTag("error", true);
    throw error;
} finally {
    span.finish();
}
~~~

Khi OpenTracing shim được đăng ký đúng, span từ đoạn code này có thể đi qua OpenTelemetry SDK và OTLP exporter. Sau đó có thể chuyển từng operation sang OpenTelemetry API:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

Tracer tracer = openTelemetry.getTracer("com.example.inventory");

Span span = tracer.spanBuilder("inventory.reserve").startSpan();
try (Scope scope = span.makeCurrent()) {
    inventoryService.reserve(sku);
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(io.opentelemetry.api.trace.StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
~~~

Không giữ cả hai đoạn instrumentation cho cùng một thao tác sau migration. Nếu auto-instrumentation đã tạo span cho HTTP hoặc database call, custom span cần đại diện một operation nghiệp vụ khác; nếu không, trace có thể bị nhân đôi.

## 8. Giới hạn quan trọng của OpenTracing shim: Baggage

OpenTracing và OpenTelemetry quản lý Context/Baggage khác nhau. OpenTracing Baggage gắn với SpanContext; OpenTelemetry Baggage được giữ trong OpenTelemetry Context.

Khi Baggage được đặt qua OpenTracing API, nó không tự động xuất hiện trong OpenTelemetry API và không được OpenTelemetry propagator inject như Baggage native. Vì vậy, một codebase dùng đồng thời hai API có thể vẫn tạo span đúng nhưng mất metadata Baggage ở ranh giới service.

Nếu ứng dụng dùng Baggage:

1. Inventory tất cả nơi đọc/ghi Baggage qua OpenTracing API.
2. Chuyển các thao tác Baggage sang OpenTelemetry API như một nhóm thay đổi.
3. Kiểm tra W3C Baggage propagator.
4. Xác nhận downstream service nhận đúng key-value.
5. Không đưa secret hoặc PII vào Baggage.

Không coi việc Trace ID nối đúng là bằng chứng Baggage cũng được truyền đúng.

## 9. Semantic conventions có thể làm dashboard thay đổi

OpenTracing instrumentation thường phát tags theo quy ước của thư viện hoặc vendor. OpenTelemetry instrumentation dùng attributes và semantic conventions chuẩn hóa hơn. Khi thay thư viện instrumentation, dữ liệu có thể đổi:

- Span name.
- Tag/attribute keys.
- HTTP route và status attributes.
- Error representation.
- Database operation và query attributes.
- Resource service identity.
- Span kind hoặc quan hệ parent-child.

Một dashboard tìm tag cũ có thể không còn dữ liệu sau khi thay instrumentation, dù trace vẫn được export bình thường.

Trước khi đổi thư viện, lưu lại một số trace đại diện, so sánh schema cũ/mới và chuẩn bị dashboard/alert mới. Có thể dùng Collector transform để hỗ trợ một khoảng tương thích, nhưng transform không thay thế việc cập nhật consumer về lâu dài.

## 10. OpenCensus shim trong Java

OpenCensus shim hỗ trợ ứng dụng có instrumentation OpenTelemetry nhưng vẫn phụ thuộc thư viện cũ dùng OpenCensus. Nó cho phép spans từ hai API được export qua cùng OpenTelemetry pipeline và giữ quan hệ parent-child khi bridge hoạt động đúng.

Artifact Maven:

~~~xml
<dependency>
  <groupId>io.opentelemetry</groupId>
  <artifactId>opentelemetry-opencensus-shim</artifactId>
</dependency>
~~~

Artifact Java này có thể mang trạng thái alpha theo release. Kiểm tra version, stability và dependency compatibility trước khi đưa vào production. Không nhầm việc shim có mặt trong repository với cam kết API ổn định vô thời hạn.

Với traces, tài liệu shim Java mô tả việc thêm dependency để OpenCensus spans có thể đi qua OpenTelemetry tracer. Ứng dụng cấu hình OpenTelemetry exporters; không cần khởi tạo một OpenCensus exporter song song chỉ để gửi cùng spans.

## 11. OpenCensus metrics cần đăng ký MetricProducer

Đối với metrics, chỉ thêm dependency chưa đủ. Ứng dụng cần đăng ký OpenCensus MetricProducer với MeterProvider để OpenTelemetry MetricReader thu thập metrics từ OpenCensus global state.

Ví dụ:

~~~java
import io.opentelemetry.opencensusshim.OpenCensusMetricProducer;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;

PeriodicMetricReader reader =
    PeriodicMetricReader.builder(otlpMetricExporter).build();

SdkMeterProvider meterProvider =
    SdkMeterProvider.builder()
        .registerMetricReader(reader)
        .registerMetricProducer(OpenCensusMetricProducer.create())
        .build();
~~~

\`otlpMetricExporter\` là MetricExporter đã được cấu hình trước. API có thể thay đổi theo release; kiểm tra Javadoc của artifact đang dùng. Không đăng ký nhiều MetricProducer trùng lặp nếu application framework đã thực hiện việc này.

OpenCensus metrics được thu thập từ global state theo cơ chế producer. Đây không phải thao tác đổi mọi OpenCensus instrument thành OpenTelemetry instrument trong source code; code cũ vẫn dùng API cũ cho tới khi được chuyển đổi.

## 12. Phạm vi metrics được bridge và giới hạn data model

Bridge có thể chuyển một số loại metrics/stats của OpenCensus sang OpenTelemetry metrics. Tuy nhiên, hai data model không hoàn toàn tương đương.

Các điểm cần kiểm tra:

- Gauge, Counter, cumulative Histogram và Summary có mapping tương ứng theo shim/version.
- Gauge Histogram không nhất thiết được yêu cầu hỗ trợ.
- OpenCensus có thể có aggregation statistic không biểu diễn trực tiếp trong OTLP.
- Attribute/context semantics có thể khác.
- Prometheus exporter có thể thêm suffix type/unit theo quy ước khác với exporter OpenCensus cũ.
- Histogram bucket và temporality có thể cần điều chỉnh.
- Metric names/attributes có thể thay đổi sau migration.

Ví dụ, OpenCensus có Sum of Squared Deviations trong một số aggregation; OTLP metric data model không có trường tương ứng để bảo toàn nguyên vẹn statistic này. Nếu dashboard hoặc phân tích phụ thuộc vào statistic đó, phải xác định phép thay thế trước khi bỏ hệ thống cũ.

## 13. Context propagation khi chuyển từ OpenCensus

OpenCensus có các cơ chế propagation riêng, gồm TextFormat và BinaryPropagation trong một số tích hợp. OpenTelemetry khuyến nghị W3C Trace Context cho propagation chuẩn giữa các service.

Khi chuyển:

- Xác định định dạng propagation hiện tại của HTTP/gRPC/messaging.
- Cấu hình W3C TraceContext propagator ở OpenTelemetry.
- Nếu gRPC hoặc thư viện cũ cần OpenCensus BinaryPropagation, xác minh bridge/instrumentation hỗ trợ và cấu hình rõ ràng.
- Không đổi propagation format đồng thời với nhiều thay đổi instrumentation nếu chưa có test end-to-end.
- Kiểm tra Trace ID, parent Span ID và sampling flags qua từng service.

Một service nhận được header không có nghĩa đã nối trace đúng. Cần xác nhận span con thực sự có cùng Trace ID và parent tương ứng.

## 14. Các giới hạn tương thích của OpenCensus Trace Bridge

Một số hành vi OpenCensus không có mapping hoàn toàn tương đương trong OpenTelemetry:

| Hành vi cũ | Khác biệt cần kiểm tra |
| --- | --- |
| Chỉ định parent sau khi span đã được tạo | OpenTelemetry xác định parent tại thời điểm tạo span |
| Thêm links sau khi span được tạo | OpenTelemetry không hỗ trợ thêm link sau creation |
| Custom sampler riêng cho từng span | OpenTelemetry gắn sampler với TracerProvider |
| Debug/defer trace flags | Có thể cần mapping gần nhất sang TraceFlags được hỗ trợ |
| Binary propagation riêng | Cần adapter/propagator phù hợp với thư viện và transport |

Nếu code cũ dựa vào các hành vi này, shim có thể không bảo toàn hoàn toàn semantics. Tạo test cho trường hợp cụ thể thay vì giả định mọi API method có mapping một-một.

## 15. Nhận diện OpenCensus Agent và protocol cũ

Một số hệ thống không chỉ dùng OpenCensus Java API mà còn có OpenCensus Agent hoặc gửi OpenCensus protocol đến collector cũ.

Đây là một phần migration khác với shim trong tiến trình:

1. Triển khai OpenTelemetry Collector với OpenCensus receiver và OTLP receiver nếu distribution đang dùng hỗ trợ.
2. Cấu hình processors/exporters tương đương và kiểm tra dữ liệu đến backend.
3. Chuyển từng workload gửi OpenCensus protocol sang endpoint OpenCensus receiver của Collector mới.
4. Xác nhận dữ liệu và propagation.
5. Gỡ OpenCensus Agent cũ.
6. Chuyển ứng dụng sang OpenTelemetry SDK/API và OTLP exporter.
7. Khi không còn workload dùng OpenCensus protocol, đánh giá loại bỏ receiver cũ.

Không phải mọi Collector distribution đều có cùng component. Kiểm tra receiver có trong binary và được hỗ trợ ở version đã pin trước khi thiết kế rollout.

## 16. Migration OpenTracing theo từng giai đoạn

Một lộ trình thực tế:

1. **Inventory:** tìm OpenTracing API, tracer implementation, instrumentation libraries và global registration.
2. **Chuẩn bị OpenTelemetry:** cấu hình SDK hoặc xác định Java Agent/framework sở hữu SDK.
3. **Thêm shim:** expose OpenTracing Tracer từ OpenTelemetry instance.
4. **Giữ export path:** dùng exporter/Collector để tiếp tục gửi telemetry đến backend hiện tại.
5. **Kiểm tra tương đương:** so sánh trace, parent-child, sampling và dashboard.
6. **Chuyển instrumentation:** thay từng thư viện hoặc từng operation sang OpenTelemetry API/instrumentation.
7. **Cập nhật consumer:** sửa dashboard, alert, SLO và runbook theo semantic conventions mới.
8. **Gỡ shim:** chỉ sau khi không còn dependency nào gọi OpenTracing API.

Có thể chuyển theo module hoặc service. Không cần viết lại toàn bộ ứng dụng trong một release nếu shim vẫn đáp ứng use case hiện tại và đã được kiểm thử.

## 17. Migration OpenCensus theo từng giai đoạn

Với ứng dụng dùng cả traces và metrics:

1. Inventory OpenCensus Tracing, Stats, exporters, propagation và agent/protocol.
2. Cấu hình OpenTelemetry SDK, Resource và OTLP exporters.
3. Thêm OpenCensus shim để giữ spans từ thư viện cũ.
4. Đăng ký OpenCensusMetricProducer nếu cần bridge metrics.
5. Xác nhận parent-child trace và metric points đến backend.
6. Chuyển một instrumentation library sang OpenTelemetry tương đương.
7. So sánh metric names, units, attributes, histograms và temporality.
8. Cập nhật dashboard/alert.
9. Lặp lại cho các thư viện còn lại.
10. Gỡ shim và OpenCensus dependencies khi không còn code hoặc library nào sử dụng.

Nếu chỉ dùng OpenCensus traces mà không dùng stats, không cần thêm MetricProducer. Nếu chỉ dùng metrics, xác định rõ cách thu thập và exporter; không giả định trace bridge tự bật metrics bridge.

## 18. Chuyển đổi thư viện bên thứ ba

Nhiều ứng dụng không gọi OpenTracing/OpenCensus trực tiếp; dependency bên thứ ba mới là nguồn telemetry cũ.

Tạo inventory theo nhóm:

| Nhóm | Cần kiểm tra |
| --- | --- |
| Spring MVC/WebFlux | Auto instrumentation cũ hay mới, span duplication |
| HTTP clients | Client span, route, status và propagation |
| gRPC | Client/server spans và BinaryPropagation |
| Database/JDBC | DB spans, query attributes và error semantics |
| Messaging | Producer/consumer spans, message headers và links |
| Framework annotations | Annotation cũ như \`@Traced\` và cách thay thế |
| Logging | Trace context/MDC correlation nếu có |

Ưu tiên thư viện OpenTelemetry tương đương đang được duy trì. Khi thay một instrumentation library, quan sát dữ liệu mới và cập nhật consumer trước khi triển khai rộng. Không chỉ nâng version dependency rồi giả định telemetry schema không thay đổi.

## 19. Tránh duplicate instrumentation khi dùng Java Agent

Java Agent có thể tự động instrument Spring, HTTP clients, database và nhiều thư viện. Nếu đồng thời giữ agent cũ, OpenTracing plugin, OpenCensus instrumentation và OTel Agent instrumentation, cùng một thao tác có thể tạo nhiều span.

Kiểm tra:

- Có hai agent cùng instrument một framework không?
- Có cả auto span và custom span trùng operation không?
- Có hai SDK/provider hoặc exporter độc lập không?
- Có nhiều GlobalTracer registration không?
- Một request có hai server spans hoặc hai client spans giống nhau không?

Tắt từng instrumentation cũ theo khả năng cấu hình, sau đó xác nhận trace vẫn đủ. Giữ một đường export và một chủ sở hữu SDK rõ ràng cho mỗi tiến trình.

## 20. Bảo toàn dashboard và alert trong migration

Shim giữ API compatibility nhưng không đảm bảo mọi dữ liệu giống hệt trước migration. Khi thay instrumentation hoặc exporter, schema có thể thay đổi.

So sánh trước/sau:

- Span name và span kind.
- Tags cũ với attributes mới.
- Resource service.name/version/environment.
- Error status và exception events.
- Metric name, unit và data type.
- Histogram boundaries, count, sum và temporality.
- Baggage và propagation.
- Sampling và trace completeness.

Có thể duy trì dashboard cũ trong thời gian ngắn bằng Collector transform hoặc dual pipeline, nhưng tránh cộng dữ liệu cũ/mới hai lần. Đặt ngày kết thúc compatibility dashboard và chỉ retire sau khi owner xác nhận query mới đúng.

## 21. Kiểm thử end-to-end trước khi gỡ shim

Một bộ test nên xác nhận:

1. Request vào Spring Boot tạo server span.
2. Span OpenTracing cũ được ghi qua OpenTelemetry SDK.
3. Span OpenTelemetry mới có thể làm child của span cũ hoặc ngược lại theo Context.
4. HTTP call sang service khác giữ Trace ID và parent relationship.
5. OpenCensus spans được export qua cùng trace pipeline.
6. OpenCensus metrics xuất hiện sau collection khi MetricProducer được đăng ký.
7. Resource service.name/version/environment không bị thay đổi ngoài dự kiến.
8. Baggage và W3C propagation được kiểm tra riêng.
9. Histogram, metric unit và attributes khớp contract.
10. Không có duplicate spans hoặc duplicate metric series.
11. Exporter/Collector không có send failure hoặc refused data bất thường.
12. Dashboard và alert mới phản ánh dữ liệu migration.

Test ít nhất một đường request đồng bộ, một đường bất đồng bộ và một đường qua service boundary. Với metrics, so sánh giá trị đã biết trước/sau bridge để phát hiện sai scale hoặc aggregation.

## 22. Rollback và điều kiện gỡ shim

Trong giai đoạn chuyển đổi, giữ khả năng quay lại có kiểm soát:

- Pin version của SDK, shim, agent và instrumentation libraries.
- Lưu cấu hình exporter/Collector trước thay đổi.
- Canary một service hoặc một phần traffic.
- Theo dõi missing spans, duplicate spans và metric drift.
- Giữ dashboard cũ trong cửa sổ đối chiếu.
- Chuẩn bị rollback dependency/config nếu propagation hoặc export bị lỗi.

Chỉ gỡ shim khi:

- Không còn code trực tiếp gọi API cũ.
- Không còn thư viện runtime cần API cũ.
- Không còn instrumentation plugin cũ được kích hoạt.
- Metrics/traces đã được xác nhận qua OpenTelemetry API.
- Dashboard/alert/consumer đã chuyển.
- Dependency tree không còn shim hoặc API cũ ngoài mục đích được phê duyệt.

Không gỡ shim chỉ vì đã đổi một vài class trong ứng dụng; thư viện transitive vẫn có thể phụ thuộc API cũ.

## 23. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| OpenTracing spans không xuất hiện | Shim không được đăng ký hoặc SDK không phải instance đang export | Kiểm tra GlobalTracer và OpenTelemetry ownership |
| OpenTracing và OTel tạo hai trace riêng | Context/propagator không được nối đúng | Kiểm tra parent context và propagation |
| Baggage biến mất | OpenTracing Baggage không được OTel propagator đọc | Chuyển baggage API sang OpenTelemetry |
| OpenCensus spans không đến backend | Thiếu shim hoặc exporter SDK chưa cấu hình | Kiểm tra dependency và OTel exporter |
| OpenCensus metrics không xuất hiện | Chưa đăng ký OpenCensusMetricProducer | Đăng ký producer với MeterProvider |
| Metric value sai | Data model/unit/temporality mapping khác | So sánh MetricData và contract |
| Dashboard trống sau migration | Semantic convention hoặc metric name thay đổi | Cập nhật query và dashboard |
| Trace có duplicate spans | Agent và legacy instrumentation cùng hoạt động | Chỉ giữ một instrumentation cho operation |
| gRPC trace bị tách | BinaryPropagation hoặc context adapter thiếu | Kiểm tra gRPC propagation |
| Build lỗi sau nâng SDK | Shim/API version không tương thích | Đồng bộ BOM, JDK và artifact versions |
| Shim không còn được khuyến nghị | Specification và Java API đã deprecated | Lập kế hoạch chuyển sang native OTel API |

## 24. Checklist migration

- [ ] Inventory OpenTracing/OpenCensus APIs và dependency transitive.
- [ ] Phân biệt shim runtime với Collector receiver/processor.
- [ ] Kiểm tra deprecation status và release notes của đúng Java artifact.
- [ ] Xác định Java Agent, Spring starter hay ứng dụng sở hữu SDK.
- [ ] Dùng OpenTelemetry SDK và OTLP exporter làm đường export thống nhất.
- [ ] Với OpenTracing, tạo shim tracer và xác nhận GlobalTracer registration.
- [ ] Với OpenCensus traces, thêm bridge và xác nhận parent-child relationship.
- [ ] Với OpenCensus metrics, đăng ký OpenCensusMetricProducer.
- [ ] Kiểm tra Baggage và W3C Trace Context riêng.
- [ ] Kiểm tra gRPC BinaryPropagation nếu workload còn cần.
- [ ] Đánh giá semantic conventions, metric units và data model changes.
- [ ] Kiểm tra không có duplicate instrumentation.
- [ ] Cập nhật dashboard, alert, SLO và runbook.
- [ ] Canary, so sánh dữ liệu và chuẩn bị rollback.
- [ ] Chuyển instrumentation từng phần sang OpenTelemetry API.
- [ ] Gỡ shim khi không còn dependency sử dụng API cũ.

Shim OpenTracing/OpenCensus là cầu nối để hệ thống cũ tiếp tục phát telemetry qua OpenTelemetry trong khi ứng dụng chuyển đổi dần. Deprecated là tín hiệu cần lập kế hoạch rời API cũ, không phải lệnh xóa ngay artifact đang chạy. Với Java/Spring Boot, cần hiểu đúng hướng bridge, cấu hình một SDK/export pipeline thống nhất, kiểm tra các giới hạn về Baggage, propagation, metric data model và semantic conventions, rồi chuyển instrumentation và consumer theo từng giai đoạn. Khi không còn thư viện nào phụ thuộc API cũ và dữ liệu mới đã được xác nhận, có thể gỡ shim để giảm dependency và đơn giản hóa hệ thống.

## Tài liệu tham khảo

- [OpenTelemetry — Migrating from OpenTracing](https://opentelemetry.io/docs/compatibility/migration/opentracing/)
- [OpenTelemetry — OpenTracing Compatibility status](https://opentelemetry.io/docs/specs/otel/compatibility/opentracing/)
- [OpenTelemetry — OpenCensus Compatibility and migration path](https://opentelemetry.io/docs/specs/otel/compatibility/opencensus/)
- [Deprecating OpenTracing compatibility requirements](https://opentelemetry.io/blog/2026/deprecating-opentracing-compatibility/)
- [Deprecating OpenCensus compatibility requirements](https://opentelemetry.io/blog/2026/deprecating-opencensus-compatibility/)
- [OpenTelemetry Java instrumentation ecosystem](https://opentelemetry.io/docs/languages/java/instrumentation/)
- [OpenTelemetry Java OpenTracing shim README](https://github.com/open-telemetry/opentelemetry-java/tree/main/opentracing-shim)
- [OpenTelemetry Java OpenCensus shim README](https://github.com/open-telemetry/opentelemetry-java/tree/main/opencensus-shim)
