# Công cụ sdk-testing và exporter trong bộ nhớ

Kiểm thử instrumentation OpenTelemetry cần xác nhận dữ liệu được tạo đúng trước khi gửi tới backend. Unit test kiểm tra span name, parent-child relationship, attributes, events và status; component test kiểm tra metrics hoặc log records do ứng dụng phát ra.

Thư viện **opentelemetry-sdk-testing** cung cấp công cụ kiểm thử SDK Java, trong đó có exporter và reader lưu dữ liệu trong bộ nhớ. Test có thể đọc lại telemetry đã export và assert trực tiếp trên data model OpenTelemetry mà không cần network hoặc backend thật.

Trong module **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, ứng dụng Java/Spring Boot phát traces, metrics và logs bằng Java Agent hoặc SDK instrumentation. Bài này tập trung vào SDK testing tools và in-memory exporters, đồng thời xác định phần nào cần integration test với OTLP và Collector.

## 1. Chọn đúng loại test cho từng câu hỏi

| Loại test | Câu hỏi cần trả lời | Công cụ phù hợp |
|---|---|---|
| Unit test | Code thủ công có tạo đúng span, event, attribute không? | SDK fixture và InMemorySpanExporter |
| Component test | Service có phát metrics/logs đúng không? | InMemoryMetricReader, log exporter hoặc test appender |
| Spring integration test | Bean, filter, interceptor và context có wiring đúng không? | Spring Boot Test + test OpenTelemetry SDK |
| Propagation test | Trace context có qua HTTP, executor hoặc messaging không? | Test server/client, propagator và in-memory SDK |
| OTLP exporter test | Dữ liệu có được encode và gửi qua OTLP đúng không? | Test receiver hoặc mock server |
| Collector integration test | Collector có nhận, process và route telemetry đúng không? | Collector test deployment/container |
| End-to-end test | Backend có lưu và truy vấn được telemetry không? | Môi trường observability test đầy đủ |

Không dùng unit test với in-memory exporter để kết luận Java Agent, OTLP exporter, TLS, authentication hoặc Collector pipeline đã hoạt động. Những thành phần đó nằm ngoài ranh giới của exporter trong bộ nhớ.

## 2. Thêm dependency kiểm thử

Với Gradle, thêm SDK testing vào test configuration và dùng cùng version family với OpenTelemetry SDK:

~~~kotlin
dependencies {
    testImplementation(platform("io.opentelemetry:opentelemetry-bom:VERSION"))
    testImplementation("io.opentelemetry:opentelemetry-sdk")
    testImplementation("io.opentelemetry:opentelemetry-sdk-testing")
}
~~~

Thay VERSION bằng version OpenTelemetry BOM mà dự án đang chuẩn hóa. Không trộn phiên bản API, SDK và SDK testing. API dành cho logs có thể phụ thuộc phiên bản SDK; kiểm tra dependency thực tế trước khi dùng.

## 3. InMemorySpanExporter là gì?

**InMemorySpanExporter** là SpanExporter dành cho test. Khi span kết thúc và được processor export, exporter giữ SpanData trong memory để test có thể đọc lại.

Các thao tác thường dùng:

- Tạo exporter mới cho test.
- Gắn exporter vào SimpleSpanProcessor hoặc processor phù hợp.
- Tạo span qua Tracer.
- Kết thúc span để exporter nhận SpanData.
- Đọc danh sách spans đã hoàn tất và assert.
- Reset exporter giữa các lần kiểm tra nếu fixture được tái sử dụng.

SimpleSpanProcessor thường phù hợp với unit test vì export xảy ra ngay khi span kết thúc, giúp kết quả dễ xác định. Production thường dùng BatchSpanProcessor để giảm overhead. Test với SimpleSpanProcessor không chứng minh cấu hình batch production đã đúng.

## 4. Tạo test fixture tối thiểu cho spans

Ví dụ JUnit 5 tạo một SDK riêng và gắn InMemorySpanExporter:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.SimpleSpanProcessor;
import io.opentelemetry.sdk.testing.exporter.InMemorySpanExporter;
import io.opentelemetry.sdk.trace.data.SpanData;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class ReservationInstrumentationTest {

    @Test
    void exportsBusinessSpanWithExpectedAttributes() {
        InMemorySpanExporter exporter = InMemorySpanExporter.create();
        SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
                .addSpanProcessor(SimpleSpanProcessor.create(exporter))
                .build();

        OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
                .setTracerProvider(tracerProvider)
                .build();
        Tracer tracer = openTelemetry.getTracer("reservation-test");

        Span span = tracer.spanBuilder("inventory.reserve").startSpan();
        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("inventory.outcome", "reserved");
        } finally {
            span.end();
        }

        List<SpanData> spans = exporter.getFinishedSpanItems();
        assertEquals(1, spans.size());
        assertEquals("inventory.reserve", spans.get(0).getName());
        assertEquals(
                "reserved",
                spans.get(0).getAttributes().get(
                        io.opentelemetry.api.common.AttributeKey.stringKey(
                                "inventory.outcome"))
        );

        tracerProvider.close();
        exporter.close();
    }
}
~~~

Test tạo provider riêng, không thay đổi GlobalOpenTelemetry dùng chung của JVM. Việc cô lập này giúp test không phụ thuộc thứ tự chạy hoặc một test khác đã khởi tạo SDK.

Trong code production, Tracer thường được inject qua constructor hoặc lấy từ OpenTelemetry provider được cấu hình ở application boundary. Test có thể inject Tracer từ SDK fixture để kiểm tra business instrumentation.

## 5. Kiểm tra parent-child relationship

Trace cần giữ đúng quan hệ giữa request span và các thao tác con. InMemorySpanExporter cho phép kiểm tra parent span ID trong SpanData.

~~~java
Span parent = tracer.spanBuilder("http.server").startSpan();
try (Scope parentScope = parent.makeCurrent()) {
    Span child = tracer.spanBuilder("db.query").startSpan();
    child.end();
} finally {
    parent.end();
}

List<SpanData> spans = exporter.getFinishedSpanItems();
assertEquals(2, spans.size());

SpanData parentData = spans.stream()
        .filter(item -> item.getName().equals("http.server"))
        .findFirst()
        .orElseThrow();
SpanData childData = spans.stream()
        .filter(item -> item.getName().equals("db.query"))
        .findFirst()
        .orElseThrow();

assertEquals(parentData.getSpanId(), childData.getParentSpanId());
assertEquals(parentData.getTraceId(), childData.getTraceId());
~~~

Span ID của parent phải bằng parentSpanId của child; cả hai phải có cùng Trace ID. Không assert thứ tự spans trong list nếu thứ tự export không phải một phần contract của ứng dụng. Span kết thúc trước có thể được export trước.

Nếu child không có parent như mong đợi, kiểm tra span cha đã được makeCurrent trong Scope chưa và Scope có bị đóng trước khi child được tạo không.

## 6. Kiểm tra attributes, events và status

Test nên assert những dữ liệu có ý nghĩa vận hành:

- Tên span ổn định.
- SpanKind phù hợp với operation.
- Parent và Trace ID đúng.
- Attributes theo semantic convention hoặc business contract.
- Event xuất hiện tại thời điểm mong đợi.
- Status là ERROR khi operation thất bại.
- Exception event có exception type phù hợp.

Ví dụ kiểm tra status:

~~~java
Span span = tracer.spanBuilder("payment.authorize").startSpan();
try {
    throw new IllegalStateException("provider unavailable");
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(io.opentelemetry.api.trace.StatusCode.ERROR);
} finally {
    span.end();
}

SpanData data = exporter.getFinishedSpanItems().get(0);
assertEquals(
        io.opentelemetry.api.trace.StatusCode.ERROR,
        data.getStatus().getStatusCode());
assertFalse(data.getEvents().isEmpty());
~~~

Không assert toàn bộ nội dung exception message nếu message có dữ liệu động hoặc nhạy cảm. Kiểm tra exception type, status và các thuộc tính cần thiết sẽ ổn định hơn.

## 7. Test không được phụ thuộc vào GlobalOpenTelemetry

GlobalOpenTelemetry là singleton ở cấp JVM. Nếu một test gọi setGlobal rồi test khác cũng làm tương tự, thứ tự thực thi có thể làm test thất bại hoặc khiến một test vô tình dùng exporter của test khác.

Ưu tiên:

1. Tạo OpenTelemetrySdk riêng trong fixture.
2. Inject Tracer, Meter hoặc Logger vào lớp đang kiểm thử.
3. Giữ exporter và provider ở phạm vi từng test hoặc từng test class có lifecycle rõ ràng.
4. Đóng provider/exporter sau test.
5. Chỉ dùng GlobalOpenTelemetry khi kiểm thử chính hành vi khởi tạo global SDK; reset theo API được hỗ trợ và không chạy song song với test cùng thay đổi global state.

Không khởi tạo SDK mới cho mỗi request trong code production. Fixture riêng là lựa chọn của test để cô lập state.

## 8. InMemoryMetricReader để kiểm tra metrics

Metrics không được export theo cùng cơ chế với spans. **InMemoryMetricReader** là reader dành cho test, cho phép thu thập MetricsData từ SdkMeterProvider mà không gửi dữ liệu qua network.

Ví dụ tạo counter:

~~~java
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.testing.exporter.InMemoryMetricReader;
import io.opentelemetry.sdk.metrics.data.MetricsData;

InMemoryMetricReader reader = InMemoryMetricReader.create();
SdkMeterProvider meterProvider = SdkMeterProvider.builder()
        .registerMetricReader(reader)
        .build();

OpenTelemetrySdk sdk = OpenTelemetrySdk.builder()
        .setMeterProvider(meterProvider)
        .build();

Meter meter = sdk.getMeter("checkout-test");
LongCounter counter = meter.counterBuilder("orders.created").build();
counter.add(1, Attributes.of(
        AttributeKey.stringKey("outcome"), "success"));
counter.add(1, Attributes.of(
        AttributeKey.stringKey("outcome"), "success"));

MetricsData metricsData = reader.collectAllMetrics();
assertFalse(metricsData.getResourceMetrics().isEmpty());
~~~

Test có thể duyệt ResourceMetrics, ScopeMetrics và Metric để xác nhận tên metric, loại dữ liệu, Resource và dimensions. Với Sum metric, kiểm tra LongSumData hoặc DoubleSumData tương ứng; với histogram, kiểm tra HistogramData và các points.

Không chỉ assert metric tồn tại. Hãy kiểm tra:

- Tên metric và unit.
- Loại instrument và aggregation.
- Attribute keys/values có tập giá trị hữu hạn.
- Count hoặc sum thay đổi đúng sau operation.
- Resource attributes đúng service/environment.
- Không xuất hiện user ID, order ID hoặc giá trị cardinality cao ngoài ý muốn.

## 9. Đọc metric points và kiểm tra cardinality

Ví dụ sau minh họa cách kiểm tra metric name và dimensions sau khi thu thập. Cách lấy data point cụ thể phụ thuộc loại aggregation:

~~~java
MetricsData data = reader.collectAllMetrics();

boolean found = data.getResourceMetrics().stream()
        .flatMap(resource -> resource.getScopeMetrics().stream())
        .flatMap(scope -> scope.getMetrics().stream())
        .anyMatch(metric -> metric.getName().equals("orders.created"));

assertTrue(found, "orders.created metric should be exported");
~~~

Đối với counter, dùng data type tương ứng để kiểm tra tổng count; với histogram, kiểm tra số observations và bucket counts. Không ép tất cả metric data sang một kiểu vì gauge, sum và histogram có data model khác nhau.

Để kiểm tra cardinality, tạo nhiều operation với các giá trị đầu vào khác nhau nhưng cùng nhóm dimension. Assert số attribute sets vẫn nằm trong tập hữu hạn dự kiến. Nếu user ID được thêm vào dimension, mỗi user có thể tạo một time series mới và test sẽ phát hiện sự tăng trưởng không mong muốn.

## 10. In-memory log exporter

Ở những phiên bản OpenTelemetry Java SDK có hỗ trợ Logs API và testing exporter tương ứng, có thể dùng **InMemoryLogRecordExporter** cùng **SimpleLogRecordProcessor** để giữ LogRecordData trong memory.

Mẫu wiring:

~~~java
import io.opentelemetry.sdk.testing.exporter.InMemoryLogRecordExporter;
import io.opentelemetry.sdk.logs.SdkLoggerProvider;
import io.opentelemetry.sdk.logs.export.SimpleLogRecordProcessor;

InMemoryLogRecordExporter logExporter =
        InMemoryLogRecordExporter.create();

SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
        .addLogRecordProcessor(
                SimpleLogRecordProcessor.create(logExporter))
        .build();

OpenTelemetrySdk sdk = OpenTelemetrySdk.builder()
        .setLoggerProvider(loggerProvider)
        .build();
~~~

Lấy Logger từ Logs Bridge, phát một log record rồi đọc các LogRecordData mà exporter đã nhận. API đọc danh sách record và cách khởi tạo logger có thể thay đổi theo version; hãy dùng signature từ đúng artifact SDK testing của dự án.

Trong các version Logs API có hỗ trợ, Logger được lấy từ SDK Logs Bridge, sau đó tạo LogRecordBuilder để đặt body, severity và attributes trước khi emit. Kiểm tra record bằng API in-memory exporter tương ứng của đúng version thay vì giả định tên getter giống nhau giữa các bản.

Khi kiểm thử logs, xác nhận body, severity, timestamp, Resource, instrumentation scope và trace context khi có active span. Log được phát ngoài span context có thể không có Trace ID/Span ID; test không nên yêu cầu ID cho mọi log.

Nếu ứng dụng dùng SLF4J/Logback, cần kiểm thử cả đường đi từ logging facade qua appender/bridge đến OpenTelemetry Logs SDK. Một in-memory log exporter chỉ xác nhận phần SDK nhận được record; nó không tự chứng minh Logback encoder hoặc appender đã gắn đúng context.

## 11. Kiểm tra log-trace correlation trong cùng test

Một test có thể tạo span, phát log trong span context và xác nhận log record mang Trace ID/Span ID tương ứng. Cách cụ thể phụ thuộc logging bridge hoặc Logs API version.

Quy trình:

1. Tạo span và gọi makeCurrent.
2. Phát log khi span còn active.
3. Kết thúc span và scope.
4. Đọc SpanData từ InMemorySpanExporter.
5. Đọc LogRecordData từ in-memory log exporter.
6. So sánh Trace ID và Span ID của log với SpanContext của span.

Nếu log được phát từ một thread khác, test cần xác minh context propagation sang executor hoặc reactive pipeline. Không dùng ThreadLocal thủ công để ép Trace ID vào log; điều đó có thể che giấu lỗi context propagation thật.

## 12. Test fixture dùng chung và lifecycle

Một fixture tốt tạo exporter/provider mới cho mỗi test, hoặc reset state theo cách rõ ràng:

~~~java
class TelemetryTestFixture implements AutoCloseable {
    final InMemorySpanExporter spanExporter =
            InMemorySpanExporter.create();
    final SdkTracerProvider tracerProvider =
            SdkTracerProvider.builder()
                    .addSpanProcessor(
                            SimpleSpanProcessor.create(spanExporter))
                    .build();
    final OpenTelemetrySdk openTelemetry =
            OpenTelemetrySdk.builder()
                    .setTracerProvider(tracerProvider)
                    .build();

    Tracer tracer(String scopeName) {
        return openTelemetry.getTracer(scopeName);
    }

    @Override
    public void close() {
        tracerProvider.close();
        spanExporter.close();
    }
}
~~~

JUnit test có thể tạo fixture trong BeforeEach và đóng trong AfterEach, hoặc dùng try-with-resources nếu fixture implement AutoCloseable. Không chia sẻ cùng một exporter mutable giữa nhiều test chạy song song nếu không có cơ chế isolation.

Nếu dùng BatchSpanProcessor thay cho SimpleSpanProcessor, cần flush trước khi assert vì export chạy bất đồng bộ. Có thể gọi forceFlush trên provider và chờ kết quả hoàn tất trong giới hạn thời gian. Tránh sleep cố định vì làm test chậm và vẫn không bảo đảm exporter đã flush.

## 13. Spring Boot integration test với test SDK

Trong Spring Boot, có thể cung cấp một OpenTelemetry test bean để service nhận Tracer từ dependency injection. Cấu hình test nên tách biệt với cấu hình production và chỉ được nạp trong test profile hoặc TestConfiguration.

Ví dụ ý tưởng:

~~~java
@TestConfiguration
class TelemetryTestConfiguration {

    @Bean
    InMemorySpanExporter spanExporter() {
        return InMemorySpanExporter.create();
    }

    @Bean(destroyMethod = "close")
    SdkTracerProvider tracerProvider(InMemorySpanExporter exporter) {
        return SdkTracerProvider.builder()
                .addSpanProcessor(SimpleSpanProcessor.create(exporter))
                .build();
    }

    @Bean
    OpenTelemetry openTelemetry(SdkTracerProvider tracerProvider) {
        return OpenTelemetrySdk.builder()
                .setTracerProvider(tracerProvider)
                .build();
    }
}
~~~

Đây là mẫu wiring minh họa. Điều chỉnh bean names, conditional configuration và lifecycle theo cách ứng dụng đang cấu hình OpenTelemetry. Nếu application auto-configuration cũng tạo SDK provider, cần loại trừ hoặc override đúng bean để tránh hai provider cùng instrument một operation.

Trong test Spring, gọi endpoint/service qua application context rồi assert spans từ exporter. Cách này có thể kiểm tra filter, interceptor, service bean và custom instrumentation nếu các thành phần đó dùng cùng OpenTelemetry test bean.

## 14. Kiểm thử HTTP instrumentation và context propagation

InMemorySpanExporter chỉ nhận spans được SDK test provider export. Nó không tự instrument HTTP server/client. Để kiểm thử HTTP boundary:

- Dùng test server/client và instrumentation tương ứng.
- Gửi request có traceparent hợp lệ để kiểm tra extraction.
- Xác nhận server span có parent context từ traceparent.
- Kiểm tra client span và propagation header tới downstream.
- Kiểm tra response/error status và route template.

Nếu dùng Java Agent, agent có thể khởi tạo global SDK và exporter riêng. Test SDK bean trong Spring không tự thay thế provider do agent quản lý. Có thể chạy agent trong integration test với một OTLP test receiver hoặc Collector test instance để kiểm tra đúng pipeline agent.

## 15. Kiểm thử async context

Context propagation cần được kiểm tra ở boundary thực tế, không chỉ trong một thread:

| Boundary | Test cần xác nhận |
|---|---|
| Executor/ThreadPool | Span con có Trace ID đúng và parent span hợp lệ |
| CompletableFuture | Callback nhận đúng context sau khi đổi thread |
| Reactor | Context giữ đúng qua operator và scheduler boundary |
| Message producer | Trace context được inject vào message metadata |
| Message consumer | Context được extract và span consumer liên kết đúng |
| Scheduled job | Job tạo trace mới hoặc link tới nguồn theo thiết kế |

Một test đơn giản dùng Scope trong cùng thread chỉ kiểm tra API scope. Nó không chứng minh instrumentation đã truyền context qua thread pool hoặc message broker.

## 16. Kiểm thử error path và exception

Instrumentation cần được kiểm tra ở cả đường thành công và lỗi:

- Span có status ERROR khi operation thất bại theo policy.
- Exception event có exception type và stack trace khi được phép.
- Error attribute không chứa secret hoặc dữ liệu cá nhân.
- Span kết thúc ngay cả khi exception được ném ra.
- Scope được đóng và context được restore.
- Retry/fallback có span hoặc event theo thiết kế.

Test lỗi thường phát hiện những vấn đề mà happy-path test bỏ sót, ví dụ span không được end trong finally hoặc Scope bị giữ lại khi exception xảy ra.

## 17. Reset exporter và tránh test phụ thuộc lẫn nhau

Nếu exporter được tái sử dụng trong cùng test class, reset dữ liệu trước mỗi test bằng API reset mà exporter cung cấp. Tuy nhiên, tạo exporter mới mỗi test thường dễ hiểu và an toàn hơn.

Không:

- Dùng exporter static mutable cho toàn bộ suite.
- Assert số spans tổng cộng nếu test chạy song song.
- Phụ thuộc thứ tự test.
- Đọc exporter trước khi batch processor flush.
- Để provider chạy tiếp sau khi test hoàn tất.
- Để global SDK tồn tại giữa các test mà không có lifecycle rõ ràng.

Nếu test suite chạy song song, mỗi test nên có provider và exporter riêng. Nếu cần kiểm tra concurrency trong cùng component, test đó phải chủ động xác định cách gom spans và cách phân biệt Trace ID của từng request.

## 18. In-memory exporter không kiểm tra điều gì?

In-memory tools rất hữu ích nhưng có giới hạn rõ ràng:

| Không kiểm tra được chỉ bằng in-memory exporter | Cách kiểm tra bổ sung |
|---|---|
| OTLP protobuf/JSON encoding qua network | OTLP test receiver hoặc mock server |
| TLS, mTLS và certificate rotation | Integration test với endpoint TLS |
| Authentication và authorization | Test backend/receiver có auth |
| DNS, load balancer và network timeout | Test môi trường có network tương đương |
| Collector receiver/processors/exporters | Collector integration test |
| Backend indexing, retention và query | Backend test environment |
| Java Agent instrumentation | Chạy JVM với agent và test receiver |
| Batch queue behavior production | Test với BatchSpanProcessor và forceFlush |
| Resource detection trên host/container | Integration test trong môi trường target |

In-memory exporter kiểm tra dữ liệu đã đến exporter trong process. Nó không chứng minh dữ liệu đã rời JVM, qua Collector hoặc được lưu ở backend.

## 19. Các lỗi thường gặp khi dùng SDK testing

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Exporter không có span | Span chưa end hoặc sampler drop span | Kiểm tra lifecycle và sampler |
| Exporter có span nhưng thiếu attribute | Attribute được set sau span end hoặc sai key | Đặt attribute trước end và dùng key chuẩn |
| Parent span ID sai | Parent Scope không active khi tạo child | Kiểm tra makeCurrent và Scope lifecycle |
| Test lúc pass lúc fail | Dùng BatchSpanProcessor nhưng assert trước flush | Gọi forceFlush và chờ kết quả |
| Test bị ảnh hưởng bởi test khác | Dùng global SDK/exporter chung | Dùng provider/exporter riêng |
| Metric không xuất hiện | Chưa collect hoặc reader/provider chưa gắn đúng | Kiểm tra registerMetricReader và collectAllMetrics |
| Log thiếu trace context | Log phát ngoài active span hoặc bridge chưa nối | Kiểm tra context và logging bridge |
| Hai spans trùng nhau | Agent và custom instrumentation cùng tạo span | Kiểm tra nguồn instrumentation |
| Test pass nhưng production mất telemetry | Chưa test OTLP/Collector/backend | Bổ sung integration và end-to-end test |

## 20. Chiến lược kiểm thử trong CI

Một pipeline CI có thể chia kiểm thử thành các tầng:

1. **Unit tests:** kiểm tra custom spans, attributes, events, status và metric instruments bằng in-memory tools.
2. **Component tests:** chạy service bean hoặc Spring context với test SDK để kiểm tra wiring.
3. **Propagation tests:** kiểm tra HTTP, executor, Reactor và messaging context.
4. **Exporter tests:** gửi telemetry tới OTLP test receiver để xác nhận protocol và payload.
5. **Collector tests:** chạy Collector test config để kiểm tra processor và routing.
6. **End-to-end tests:** gửi request marker và query traces/logs/metrics trong backend test environment.

Giữ unit tests nhanh và không phụ thuộc hạ tầng. Các tầng cần network hoặc container có thể chạy trong job integration riêng. Nếu integration environment không sẵn sàng, báo rõ test nào chưa chạy thay vì đánh dấu toàn bộ telemetry test là pass.

## 21. Checklist viết test instrumentation

1. Dùng cùng OpenTelemetry BOM/version family cho SDK và SDK testing.
2. Tạo SDK và in-memory exporter riêng cho mỗi test hoặc fixture có lifecycle rõ ràng.
3. Kiểm tra span name, SpanKind, Trace ID, Span ID và parent relationship.
4. Kiểm tra attributes, events, status và exception.
5. Dùng InMemoryMetricReader để kiểm tra metric name, type, points và dimensions.
6. Dùng in-memory log exporter khi Logs SDK version hỗ trợ; nếu dùng SLF4J/Logback, test cả appender/bridge.
7. Test cả happy path, error path, retry và async context.
8. Flush batch processor trước khi assert; không dùng sleep cố định.
9. Đóng provider/exporter và tránh global mutable state.
10. Bổ sung OTLP receiver, Collector và backend tests cho các lớp in-memory không bao phủ.

Với **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, SDK testing tools và in-memory exporters giúp kiểm tra chính xác telemetry mà code Java/Spring Boot tạo ra mà không cần backend thật. InMemorySpanExporter phù hợp với spans, InMemoryMetricReader phù hợp với metrics và in-memory log exporter có thể kiểm tra Logs SDK khi version hỗ trợ. Dùng chúng cho unit/component tests, sau đó kiểm tra riêng HTTP propagation, OTLP export, Collector và backend bằng integration tests để chứng minh toàn bộ đường đi của telemetry.
