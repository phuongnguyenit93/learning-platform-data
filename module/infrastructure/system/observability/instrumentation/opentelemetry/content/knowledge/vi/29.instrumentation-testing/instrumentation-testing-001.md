# Tiêu chí chấp nhận cho cấu trúc và ý nghĩa telemetry

Một pipeline OpenTelemetry chỉ có ích khi dữ liệu thu được đúng cấu trúc và diễn tả đúng điều đã xảy ra trong ứng dụng. Một trace có thể được export thành công nhưng vẫn sai nếu span thiếu parent, đặt sai Span Kind hoặc kết thúc quá sớm. Một metric có thể xuất hiện trong backend nhưng vẫn không dùng được nếu đơn vị, aggregation hoặc attributes không nhất quán. Một log có thể chứa thông báo lỗi nhưng không giúp điều tra nếu thiếu Resource identity và trace context.

Với ứng dụng Java/Spring Boot, cần kiểm thử instrumentation như một phần của hợp đồng quan sát được của service. Hợp đồng này xác định những spans, metrics, logs và Resource attributes nào phải xuất hiện; giá trị nào phải đúng; quan hệ giữa các tín hiệu ra sao; và dữ liệu nào tuyệt đối không được phát ra.

Bài này xây dựng tiêu chí chấp nhận cho cấu trúc và ý nghĩa telemetry, cách viết kiểm thử tự động bằng OpenTelemetry SDK testing utilities, cách kiểm thử propagation và Collector pipeline, cùng checklist để tránh các test chỉ xác nhận rằng “có dữ liệu” mà không xác nhận dữ liệu đó có đúng hay không.

## 1. Kiểm thử telemetry xác nhận điều gì?

Một kiểm thử instrumentation tốt phải trả lời bốn nhóm câu hỏi:

1. **Cấu trúc:** Có đúng loại record, đúng Resource, đúng Scope, đúng span hierarchy và đúng metric/log fields không?
2. **Ý nghĩa:** Tên operation, Span Kind, status, attributes, units và aggregation có mô tả đúng nghiệp vụ/kỹ thuật không?
3. **Liên kết:** Context có đi xuyên service và async boundary không? Logs có liên kết đúng trace/span không? Metrics có giữ exemplars nếu yêu cầu?
4. **An toàn và vận hành:** Không có secret hoặc payload nhạy cảm; cardinality được kiểm soát; export và shutdown có hành vi phù hợp?

Chỉ kiểm tra exporter trả về success là chưa đủ. Export success chứng minh một chặng truyền dữ liệu đã hoàn tất theo hợp đồng của exporter, không chứng minh nội dung telemetry chính xác.

### 1.1. Các lớp kiểm thử

| Lớp | Phạm vi | Mục tiêu |
|---|---|---|
| Unit test instrumentation | Một method hoặc operation | Kiểm tra span, attributes, events và status |
| Component test | Một Spring bean hoặc adapter | Kiểm tra instrumentation cùng logic component |
| Integration test | HTTP, JDBC, messaging, executor | Kiểm tra auto instrumentation và context propagation |
| Collector pipeline test | OTLP receiver, processors, exporters | Kiểm tra dữ liệu được giữ, biến đổi hoặc lọc đúng |
| End-to-end test | App đến Collector và backend test | Kiểm tra đường đi và khả năng truy vấn |
| Regression/contract test | Nhiều phiên bản ứng dụng | Phát hiện thay đổi schema và semantics ngoài ý muốn |

Không cần dùng một end-to-end test cho mọi assertion. Unit test nhanh hơn và dễ khoanh vùng; integration test xác nhận framework wiring; end-to-end test xác nhận các thành phần phối hợp trong topology gần production.

## 2. Xây dựng telemetry contract trước khi viết test

Telemetry contract là tập tiêu chí mà instrumentation phải tuân theo. Contract cần mô tả operation quan trọng, signal mong đợi, fields bắt buộc và quy tắc dữ liệu.

Ví dụ cho một request tạo đơn hàng:

~~~text
HTTP POST /orders
  |
  +-- Server span: POST /orders
        |
        +-- Business span: checkout.create-order
              |
              +-- Client span: inventory.reserve
              |
              +-- Client span: payment.authorize
              |
              +-- DB span: INSERT orders
~~~

Một contract có thể yêu cầu:

- HTTP server span xuất hiện cho request được chọn ghi trace.
- Business span là child của server span.
- Các client spans có parent đúng trong business operation.
- Resource xác định service checkout và môi trường triển khai.
- Lỗi thanh toán được ghi nhận với status/error attributes phù hợp.
- Log lỗi có Trace ID và Span ID của span đang active.
- Metric request duration có đơn vị giây và dimensions có cardinality giới hạn.
- Không có token, request body hoặc dữ liệu thanh toán nhạy cảm trong telemetry.

### 2.1. Viết acceptance criteria có thể kiểm chứng

Tiêu chí cần mô tả điều quan sát được, không chỉ mô tả ý định chung.

| Thành phần | Tiêu chí chấp nhận | Cách kiểm chứng |
|---|---|---|
| Server span | Có một span cho operation HTTP được chọn; có Span Kind phù hợp | In-memory span exporter |
| Parent-child | Business span là child của server span | So sánh Trace ID và parent Span ID |
| Client span | Ghi nhận dependency call với peer/service phù hợp | Integration test HTTP client |
| Resource | Có service name và environment identity ổn định | Kiểm tra Resource trên SpanData/MetricData/LogRecord |
| Status | Lỗi kỹ thuật được biểu diễn nhất quán với chính sách service | Test success và failure paths |
| Metrics | Instrument, unit, type và attributes đúng contract | In-memory metric reader |
| Logs | Severity, body và correlation fields đúng | In-memory log exporter hoặc log appender test |
| Propagation | Trace context đi qua HTTP/async boundary | Hai service hoặc test server/client |
| Privacy | Không xuất secret và payload bị cấm | Assertion trên toàn bộ attributes/body |
| Cardinality | Không có identifier duy nhất trong metric dimensions | Kiểm tra tập attribute keys/values |

### 2.2. Phân biệt bắt buộc và tùy chọn

Không phải mọi span đều cần cùng một bộ attributes. Hãy phân loại:

- **Required:** thiếu là test thất bại.
- **Conditional:** bắt buộc khi điều kiện nghiệp vụ hoặc kỹ thuật xảy ra.
- **Optional:** hữu ích nhưng không ảnh hưởng contract cốt lõi.
- **Forbidden:** tuyệt đối không được xuất.

Ví dụ:

| Field | Phân loại | Quy tắc |
|---|---|---|
| service.name | Required | Ổn định theo service logic |
| http.request.method | Required cho HTTP span | Giá trị chuẩn hóa |
| http.route | Required khi framework xác định route | Route template, không phải URL chứa ID |
| error.type | Conditional | Có lỗi được phân loại |
| exception.message | Conditional/Restricted | Chỉ ghi khi policy cho phép |
| authorization header | Forbidden | Không xuất dưới bất kỳ signal nào |
| user email | Forbidden hoặc Restricted | Theo chính sách dữ liệu của hệ thống |

Contract phải nói rõ trường nào được phép có mặt. Nếu chỉ kiểm tra field bắt buộc mà bỏ qua field bị cấm, test có thể vẫn pass dù telemetry làm lộ dữ liệu nhạy cảm.

## 3. Tiêu chí chấp nhận cho Resource và Instrumentation Scope

Resource mô tả thực thể tạo telemetry. Instrumentation Scope mô tả thư viện hoặc instrumentation component phát dữ liệu. Hai khái niệm này cần được kiểm tra riêng.

### 3.1. Resource identity

Các Resource attributes thường cần thống nhất:

- service.name
- service.namespace
- service.version
- deployment.environment.name
- cloud.region hoặc k8s.cluster.name khi phù hợp

Tiêu chí chấp nhận:

1. service.name có giá trị và ổn định giữa các replica của cùng service.
2. service.version phản ánh bản build/release đang chạy.
3. Environment được đặt theo quy ước chung giữa các môi trường.
4. Instance identity được đặt ở field riêng, không thay thế service.name.
5. Cùng Resource identity xuất hiện nhất quán ở traces, metrics và logs.

Không dùng hostname, Pod UID hoặc request ID làm service.name. Nếu các instance của một service tự đặt service.name khác nhau, dashboard và truy vấn sẽ phân mảnh.

### 3.2. Instrumentation Scope

Scope thường chứa tên instrumentation library và version. Ví dụ một thư viện nghiệp vụ tự tạo spans có thể dùng scope name riêng để phân biệt với spans do Java Agent tạo.

Tiêu chí chấp nhận:

- Scope name ổn định và có ý nghĩa.
- Scope version phản ánh phiên bản instrumentation library khi có.
- Không gộp các instrumentation khác nhau vào một scope không rõ nguồn.
- Không dùng Scope thay cho Resource để biểu diễn service identity.

Khi test, kiểm tra Scope trên SpanData hoặc metric/log data nếu API và exporter test utility cung cấp. Tránh hard-code version không liên quan đến behavior của test.

## 4. Tiêu chí chấp nhận cho traces

Trace contract cần kiểm tra span identity, hierarchy, timing, kind, status và attributes.

### 4.1. Span name và Span Kind

Span name nên mô tả operation ổn định. Với HTTP, ưu tiên method và route template; tránh đặt span name bằng URL chứa ID hoặc query string.

Span Kind phải phản ánh vai trò của operation:

| Operation | Span Kind thường dùng |
|---|---|
| Nhận HTTP request | SERVER |
| Gửi HTTP request | CLIENT |
| Nhận message | CONSUMER |
| Gửi message | PRODUCER |
| Công việc nội bộ trong service | INTERNAL |

Tiêu chí chấp nhận:

- Span name ổn định, không chứa request ID hoặc user ID.
- Span Kind đúng vai trò.
- Server/client spans không bị đảo vai trò.
- Business span có tên mô tả operation nghiệp vụ.
- Không có spans trùng lặp mô tả cùng một operation chỉ vì vừa auto vừa manual instrumentation.

### 4.2. Trace và parent relationship

Các assertion quan trọng:

- Span có Trace ID hợp lệ.
- Span ID hợp lệ và không trùng trong cùng trace.
- Child span có cùng Trace ID với parent.
- Parent Span ID của child trỏ đúng span cha.
- Root span không có parent span nội bộ.
- Remote parent context được đánh dấu và xử lý đúng khi span bắt đầu từ request bên ngoài.

Đừng chỉ đếm tổng spans. Hai spans có cùng tên nhưng khác parent có thể là hai operation hợp lệ; hai spans cùng mô tả một call có thể là instrumentation trùng. Test nên kiểm tra graph thay vì chỉ so số lượng.

### 4.3. Timing và lifecycle

Tiêu chí:

- End time không sớm hơn start time.
- Span kết thúc khi operation thực sự hoàn tất.
- Span được kết thúc cả khi có exception.
- Async span không kết thúc ngay sau khi submit task nếu task còn đang chạy.
- Không để span mở vô hạn do thiếu cleanup.
- Duration phản ánh đúng ranh giới operation đã chọn.

Test không nên khẳng định một duration cố định nếu scheduler hoặc hệ thống có độ trễ biến động. Kiểm tra điều kiện quan hệ, ví dụ duration không âm và span tồn tại sau khi task hoàn tất.

### 4.4. Status và exception semantics

Status cần thể hiện kết quả operation theo chính sách đã định nghĩa. Không đánh dấu mọi response 4xx là lỗi hệ thống nếu nghiệp vụ xem đó là kết quả từ chối hợp lệ; cũng không bỏ qua exception kỹ thuật chỉ vì HTTP response cuối cùng được map thành một status khác.

Một contract tốt định nghĩa rõ:

- Lỗi nào làm span status thành ERROR.
- Lỗi nghiệp vụ nào chỉ cần business result attribute.
- Exception có được record hay không.
- error.type dùng loại lỗi ổn định nào.
- Stack trace/message nào được phép xuất.

Ví dụ:

~~~java
Span span = tracer.spanBuilder("checkout.create-order").startSpan();

try (Scope scope = span.makeCurrent()) {
    orderService.createOrder(command);
    span.setAttribute("checkout.result", "created");
} catch (PaymentTimeoutException error) {
    span.recordException(error);
    span.setAttribute("error.type", "payment_timeout");
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
~~~

Đây là ví dụ minh họa. Quy tắc status cụ thể phải khớp semantics của operation và chính sách service.

### 4.5. Attributes và events

Kiểm tra:

- Key tuân theo semantic conventions khi có thuộc tính chuẩn.
- Value đúng kiểu và đúng ý nghĩa.
- Route dùng template.
- Status code dùng kiểu số theo convention.
- Không có secret, token, payload hoặc identifier bị cấm.
- Attributes không chứa giá trị biến động vô hạn trong span name.
- Events chỉ được thêm tại thời điểm có ý nghĩa.
- Exception event không bị ghi lặp không chủ đích.

Không nên snapshot toàn bộ SpanData rồi so sánh byte-for-byte. Một số trường như timestamps và IDs thay đổi giữa các lần chạy. Hãy assert những thuộc tính thuộc contract.

## 5. Tiêu chí chấp nhận cho metrics

Metric contract phải mô tả tên, instrument type, unit, aggregation, temporality và dimensions.

### 5.1. Instrument type phù hợp với câu hỏi

| Câu hỏi | Instrument thường phù hợp | Ví dụ |
|---|---|---|
| Tổng số request đã xử lý | Counter | checkout.request.count (ví dụ custom) |
| Thời gian xử lý request | Histogram | checkout.request.duration (ví dụ custom) |
| Số tác vụ đang chạy | UpDownCounter hoặc Observable Gauge tùy lifecycle | worker.active |
| Giá trị hiện tại được quan sát | Observable Gauge | jvm.memory.used |
| Tổng số byte tích lũy | Counter | checkout.db.bytes.read (ví dụ custom) |

Counter phù hợp cho giá trị tích lũy tăng đơn điệu. UpDownCounter phù hợp cho giá trị có thể tăng và giảm. Gauge phản ánh giá trị được quan sát tại một thời điểm. Histogram mô tả phân bố.

Không dùng Gauge thay Counter chỉ vì muốn nhìn thấy một con số. Lựa chọn instrument ảnh hưởng cách SDK aggregate và backend diễn giải dữ liệu.

### 5.2. Tên và unit

Tiêu chí:

- Tên metric mô tả đại lượng đo.
- Unit khai báo đúng, ví dụ s, By hoặc {request}.
- Không mã hóa unit vào tên nếu convention yêu cầu unit riêng.
- Giá trị đo dùng đúng đơn vị; không trộn milliseconds và seconds.
- Metric có mô tả giúp người vận hành hiểu cách đọc.

Ví dụ, request duration được ghi bằng giây. Nếu code ghi milliseconds nhưng metric khai báo seconds, dashboard sẽ sai ba bậc độ lớn.

### 5.3. Attributes và cardinality

Metric attributes phải là dimensions có tập giá trị được kiểm soát. Contract cần cấm request ID, Trace ID, Span ID, user ID, order ID và URL path có ID thực.

Ví dụ dimensions hợp lý:

~~~text
service.name = checkout
http.request.method = POST
http.route = /orders
http.response.status_code = 201
deployment.environment.name = production
~~~

Tiêu chí chấp nhận:

- Không có identifier duy nhất trong metric attributes.
- Route là template.
- Error category dùng tập giá trị hữu hạn.
- Không dùng exception message làm dimension.
- Số attribute combinations nằm trong budget đã định.

### 5.4. Aggregation và temporality

Với Counter/Sum, xác định metric là monotonic hay non-monotonic và backend nhận cumulative hay delta temporality. Với Histogram, xác định aggregation và bucket boundaries có phù hợp SLO hay không.

Test nên kiểm tra metric type và dữ liệu sau collection. Không chỉ kiểm tra tên metric có xuất hiện trong registry.

## 6. Tiêu chí chấp nhận cho logs

Logs cần có cấu trúc ổn định, severity đúng và context đủ để liên kết với traces.

### 6.1. Log record structure

Các trường thường cần kiểm tra:

- Timestamp hoặc event time.
- Observed time nếu pipeline dùng.
- Severity number/text.
- Body.
- Resource attributes.
- Instrumentation Scope.
- Log attributes.
- Trace ID và Span ID khi log được phát trong span context.

Không phải mọi log đều cần Trace ID. Startup, scheduler hoặc system log ngoài request context có thể không thuộc trace. Test cần phân biệt trường hợp có context và không có context.

### 6.2. Severity và nội dung

Severity phải phản ánh mức độ sự kiện theo quy ước của ứng dụng. Không ghi mọi lỗi nghiệp vụ ở ERROR nếu hệ thống coi đó là kết quả hợp lệ; cũng không hạ severity của lỗi làm request thất bại.

Body nên có ý nghĩa và tránh chứa dữ liệu nhạy cảm. Attributes nên có field ổn định như error.type, logger name hoặc business outcome được kiểm soát.

### 6.3. Trace correlation

Khi log được phát trong active span:

- Trace ID của log bằng Trace ID của current span.
- Span ID của log bằng Span ID của current span.
- Log không mang context của request trước đó trên thread được tái sử dụng.
- Async logging không làm mất hoặc gán nhầm context nếu integration cam kết hỗ trợ.

Khi không có active span, không tự gán ID giả. Test negative case này để tránh context leakage.

## 7. Tiêu chí chấp nhận cho context propagation

Propagation đảm bảo các service thuộc cùng một request có thể được nối thành trace.

### 7.1. HTTP propagation

Với W3C Trace Context, kiểm tra:

- Client inject traceparent vào outbound request.
- Server extract traceparent từ inbound request.
- Server span dùng cùng Trace ID với client context.
- Server span có parent tương ứng remote Span ID.
- Trace flags được xử lý theo sampler/propagator.
- tracestate được giữ theo quy tắc propagator khi có sử dụng.

Không chỉ kiểm tra header có tồn tại. Kiểm tra Trace ID và parent relationship sau khi extract.

### 7.2. Async propagation

Các ranh giới cần kiểm tra:

- ExecutorService và thread pool.
- CompletableFuture.
- Scheduler và background task.
- Message producer/consumer.
- Callback hoặc reactive pipeline.

Test cần xác nhận context được capture khi submit và restore khi task chạy; context được đóng/khôi phục sau task để không rò sang công việc kế tiếp trên cùng thread.

### 7.3. Baggage và dữ liệu nhạy cảm

Nếu dùng baggage, xác định key nào được propagate và qua dịch vụ nào. Không đưa credential, thông tin cá nhân hoặc payload nghiệp vụ vào baggage nếu chưa có chính sách rõ ràng.

Acceptance test cần kiểm tra allowlist baggage, giới hạn kích thước và hành vi khi nhận key không được phép.

## 8. Kiểm thử bằng OpenTelemetry SDK testing utilities

Trong unit test, dùng in-memory exporters/readers để lấy dữ liệu ngay trong process thay vì gửi đến backend thật. Các utility nằm trong artifact testing tương ứng của OpenTelemetry Java SDK; tên package và API cần khớp version dependency của dự án.

### 8.1. Kiểm tra span bằng InMemorySpanExporter

Ví dụ minh họa:

~~~java
InMemorySpanExporter exporter = InMemorySpanExporter.create();

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .addSpanProcessor(SimpleSpanProcessor.create(exporter))
    .build();

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .build();

Tracer tracer = openTelemetry.getTracer("checkout-instrumentation");

Span span = tracer.spanBuilder("checkout.create-order")
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    orderService.createOrder(command);
} finally {
    span.end();
}

List<SpanData> spans = exporter.getFinishedSpanItems();

assertThat(spans).hasSize(1);
assertThat(spans.get(0).getName()).isEqualTo("checkout.create-order");
assertThat(spans.get(0).getKind()).isEqualTo(SpanKind.INTERNAL);

tracerProvider.close();
~~~

Đây là skeleton kiểm thử; cần tạo command và service fixture phù hợp. Khi dùng Spring context, bảo đảm SDK test provider được inject vào bean cần kiểm tra và được shutdown sau test.

### 8.2. Kiểm tra parent-child relationship

Tạo parent span, đặt current, sau đó gọi operation tạo child span. Kiểm tra:

~~~java
assertThat(child.getTraceId()).isEqualTo(parent.getTraceId());
assertThat(child.getParentSpanId()).isEqualTo(parent.getSpanId());
~~~

Tên accessor tùy kiểu data object và version. Ý nghĩa cần assert là child cùng Trace ID và parent Span ID trỏ đúng parent.

### 8.3. Kiểm tra metrics bằng InMemoryMetricReader

Metric SDK cung cấp in-memory reader trong testing utilities để thu thập MetricData mà không cần backend. Một test nên:

1. Tạo MeterProvider với reader test.
2. Tạo instrument giống production.
3. Ghi các giá trị đầu vào.
4. Collect MetricData.
5. Assert metric name, description, unit, type, attributes và aggregation.

Ví dụ logic:

~~~java
LongCounter requests = meter.counterBuilder("checkout.request.count")
    .setDescription("Number of checkout requests")
    .setUnit("{request}")
    .build();

requests.add(1, Attributes.of(
    AttributeKey.stringKey("http.request.method"), "POST"
));

MetricData data = metricReader.collectAllMetrics().stream()
    .filter(metric -> metric.getName().equals("checkout.request.count"))
    .findFirst()
    .orElseThrow();

assertThat(data.getName()).isEqualTo("checkout.request.count");
assertThat(data.getUnit()).isEqualTo("{request}");
~~~

Đoạn mã minh họa API; xác nhận đúng package và method của InMemoryMetricReader theo phiên bản SDK đang dùng. Nên kiểm tra cả datapoint value và attributes, không chỉ metadata của metric.

### 8.4. Kiểm tra logs

Nếu dùng OpenTelemetry Logs SDK, có thể gắn in-memory log exporter trong test. Nếu ứng dụng dùng Logback/Log4j2 bridge hoặc Java Agent log instrumentation, test appender/MDC ở đúng integration đang chạy.

Assertions nên kiểm tra:

- Body và severity.
- Resource và Scope.
- Trace ID/Span ID trong active span.
- Không có correlation fields giả khi ngoài span.
- Không có secret trong body hoặc attributes.

Không giả định logback appender test và OTLP log exporter test xác nhận cùng một tầng. Hãy xác định test đang kiểm tra logging framework, bridge, SDK hay export.

## 9. Kiểm thử Spring Boot integration

Instrumentation có thể hoạt động trong unit test nhưng không được khởi tạo đúng trong Spring Boot do auto-configuration, bean lifecycle hoặc Java Agent settings.

### 9.1. Test HTTP server span

Dùng Spring Boot test và HTTP client để gọi endpoint. Sau khi request hoàn tất, lấy SpanData từ in-memory exporter và xác nhận:

- Có server span cho request.
- Span name dùng route template.
- Span Kind là SERVER.
- HTTP method và status attributes phù hợp.
- Resource service identity đúng.
- Business span nằm dưới server span nếu contract yêu cầu.

### 9.2. Test HTTP client span

Mock hoặc dựng test downstream server. Gọi client từ service đang kiểm thử và xác nhận:

- Có client span.
- Span Kind là CLIENT.
- Context được inject vào outbound headers.
- Downstream nhận cùng Trace ID.
- Lỗi timeout được biểu diễn đúng contract.
- Không có span trùng do vừa auto instrumentation vừa manual instrumentation.

### 9.3. Test database instrumentation

Dùng database test instance hoặc mock layer phù hợp. Kiểm tra JDBC span có peer/database attributes đúng theo instrumentation hỗ trợ. Không assert SQL literal chứa dữ liệu đầu vào; ưu tiên kiểm tra operation, database system và policy sanitize.

### 9.4. Test async context

Submit một task qua executor được instrument, ghi một span hoặc log trong task, rồi xác nhận Trace ID vẫn cùng trace gốc và parent relationship đúng theo thiết kế. Sau khi task kết thúc, submit task độc lập khác trên cùng pool và xác nhận context cũ không bị rò sang task mới.

## 10. Kiểm thử Collector pipeline và OTLP contract

Unit test ứng dụng không xác nhận Collector có giữ dữ liệu. Cần có integration test riêng cho cấu hình Collector được deploy.

### 10.1. Kiểm tra receiver và export

Gửi một tập telemetry có giá trị xác định đến OTLP receiver trong môi trường test. Xác nhận Collector nhận đủ signal và exporter test hoặc backend test nhận được record mong đợi.

### 10.2. Kiểm tra processor behavior

Với từng processor, định nghĩa input và expected output:

| Processor behavior | Input | Expected output |
|---|---|---|
| Resource normalization | Resource thiếu environment | Resource có environment theo policy |
| Attribute redaction | Attribute chứa secret giả lập | Secret bị xóa hoặc thay bằng giá trị an toàn |
| Filter | Span thuộc operation bị loại | Span không xuất hiện ở output |
| Transform | Attribute cũ cần đổi tên | Output có key/value mới theo rule |
| Batch | Nhiều record nhỏ | Exporter nhận batch theo cấu hình |
| Tail sampling | Trace lỗi và trace bình thường | Giữ/loại theo policy đã định nghĩa |

Test không chỉ xác nhận số record sau processor. Cần kiểm tra giá trị đã biến đổi và bảo đảm processor không xóa nhầm Resource, trace context hoặc exemplars cần giữ.

### 10.3. Kiểm tra signal độc lập

Traces, metrics và logs có pipeline riêng. Một cấu hình traces pass không chứng minh metrics/logs cũng pass. Tạo test data riêng cho mỗi signal và kiểm tra receiver, processor, exporter tương ứng.

## 11. Kiểm thử sampling và export behavior

Sampling làm thay đổi tập spans được ghi. Test cần xác định rõ sampler đang được kiểm tra.

### 11.1. Head sampling

Dùng sampler deterministic trong unit test, ví dụ AlwaysOnSampler hoặc AlwaysOffSampler, để xác nhận recording behavior. Với ratio sampler, tránh test bằng một mẫu nhỏ rồi kỳ vọng đúng một tỷ lệ chính xác; kết quả thống kê cần sample size đủ lớn.

Kiểm tra parent-based behavior để child spans tuân theo parent sampling decision theo contract.

### 11.2. Tail sampling

Tail sampling phải được kiểm thử ở Collector integration layer vì quyết định xảy ra sau khi spans được nhận. Tạo trace mẫu có status ERROR, trace chậm và trace bình thường; xác nhận policy giữ hoặc loại đúng.

Cần test trace hoàn chỉnh qua nhiều spans và nhiều service, bao gồm trường hợp spans đến trễ hoặc thiếu. Kiểm tra routing để spans của cùng trace đến cùng decision point khi kiến trúc yêu cầu.

### 11.3. Batch, retry và shutdown

Kiểm tra:

- Batch processor export khi đủ batch hoặc hết schedule delay.
- Queue overflow có metric/log cảnh báo hoặc dropped data theo thiết kế.
- Retry chỉ áp dụng với lỗi có thể phục hồi theo policy.
- Permanent error không tạo vòng retry vô hạn.
- Force flush/shutdown trong test hoàn tất trong timeout.
- Không mất spans đã kết thúc trong test shutdown bình thường.

Không dùng sleep cố định dài để chờ batch nếu SDK cung cấp forceFlush hoặc test synchronization. Test nên deterministic và tránh phụ thuộc timing không cần thiết.

## 12. Kiểm thử privacy, cardinality và dữ liệu không hợp lệ

Telemetry có thể chứa thông tin nhạy cảm hoặc tạo chi phí lớn nếu attributes không được kiểm soát. Đây là tiêu chí chấp nhận, không phải việc rà soát tùy chọn.

### 12.1. Forbidden data assertions

Tạo test request với secret marker giả lập trong authorization header, query string hoặc payload. Sau khi thu telemetry, duyệt toàn bộ:

- Span attributes và events.
- Metric attributes.
- Log body và attributes.
- Baggage.
- Resource attributes.

Xác nhận marker không xuất hiện ở bất kỳ vị trí nào bị cấm. Dùng dữ liệu giả lập, không đưa secret thật vào test fixture.

### 12.2. Cardinality guard

Tạo nhiều request với ID khác nhau nhưng cùng route template. Kiểm tra metric series/dimensions không tăng theo request ID hoặc entity ID.

Ví dụ: 1.000 order IDs trên cùng route /orders/{orderId} vẫn phải tạo cùng nhóm route dimension, không phải 1.000 route values.

### 12.3. Attribute type và size

Kiểm tra attribute dùng đúng kiểu, không vượt giới hạn kích thước nội bộ và không chứa object serialization ngoài ý muốn. Nếu có policy truncate hoặc drop, test boundary values để xác nhận behavior nhất quán.

## 13. Bộ tiêu chí chấp nhận tổng hợp

Bảng dưới đây có thể dùng làm checklist review trước khi release instrumentation:

| Nhóm | Tiêu chí bắt buộc | Điều kiện PASS |
|---|---|---|
| Resource | service.name và environment identity | Đúng và nhất quán trên signal |
| Scope | Instrumentation library identity | Có ý nghĩa, không thay Resource |
| Trace | Span name, kind, IDs và hierarchy | Đúng operation và parent-child |
| Trace | Timing và lifecycle | Span kết thúc đúng thời điểm, không leak |
| Trace | Status/exception | Phản ánh kết quả theo policy |
| Trace | Attributes/events | Đúng semantic, không chứa forbidden data |
| Metrics | Name, type, unit, description | Khớp contract |
| Metrics | Aggregation/temporality | Đúng câu hỏi và backend mapping |
| Metrics | Dimensions/cardinality | Không có identifier duy nhất |
| Logs | Timestamp, severity, body, Resource | Đúng cấu trúc và nội dung |
| Logs | Trace correlation | Trace ID/Span ID đúng khi có active context |
| Propagation | HTTP và async context | Trace ID/parent relationship liên tục |
| Collector | Processor và pipeline | Giữ/biến đổi/lọc đúng policy |
| Export | Retry, batch, flush | Không vi phạm reliability contract |
| Privacy | Secret và payload nhạy cảm | Không xuất trường bị cấm |
| Operations | Queue, drop, error visibility | Có tín hiệu để phát hiện telemetry loss |

Một release có thể chấp nhận một số tiêu chí tùy chọn chưa có, nhưng không nên bỏ qua các tiêu chí bắt buộc về identity, semantics, privacy và context propagation.

## 14. Tổ chức test suite và tránh test mong manh

Nên phân lớp test để có phản hồi nhanh và dễ chẩn đoán:

- Unit test: kiểm tra manual instrumentation, attributes, status và metric semantics.
- Spring component test: kiểm tra dependency injection và lifecycle.
- Integration test: kiểm tra HTTP/JDBC/messaging/async instrumentation.
- Collector test: kiểm tra OTTL, sampling, routing và exporter.
- End-to-end smoke test: xác nhận một request có trace, metric và log liên quan trong backend test.

Tránh:

- So sánh toàn bộ SpanData byte-for-byte.
- Assert timestamp chính xác đến nanosecond.
- Dựa vào thứ tự spans nếu không có quan hệ thứ tự trong contract.
- Dùng sleep dài để đợi exporter.
- Gắn test với tên attribute nội bộ không ổn định của một phiên bản agent.
- Chỉ assert số spans mà không kiểm tra parent, kind và attributes.
- Chạy test bằng backend production hoặc gửi telemetry test vào tenant thật.

Ưu tiên assert các field thuộc semantic contract và dùng helper để tìm span theo tên/attributes ổn định. Khi nâng phiên bản Java Agent hoặc OpenTelemetry SDK, chạy contract suite để phát hiện thay đổi.

## 15. Bài tập thực hành: kiểm thử telemetry của checkout

Một Spring Boot service có endpoint tạo đơn hàng, gọi inventory, payment và database. Hãy xây dựng acceptance test theo các bước:

1. Định nghĩa Resource contract cho checkout và test environment.
2. Gửi HTTP request tạo đơn hàng thành công.
3. Xác nhận server span, business span, HTTP client spans và DB span theo topology instrumentation thực tế.
4. Kiểm tra Trace ID và parent Span ID giữa các spans.
5. Kiểm tra span kind, operation name, status và semantic attributes.
6. Xác nhận metric request count tăng một đơn vị và duration được ghi bằng seconds.
7. Xác nhận metric attributes chỉ dùng service, route, method và status dimensions đã duyệt.
8. Phát log trong business span và kiểm tra Trace ID/Span ID.
9. Gửi request lỗi payment timeout và kiểm tra exception/status theo contract.
10. Gửi request có secret marker giả lập và xác nhận marker không xuất hiện trong telemetry.
11. Chạy test async để xác nhận context được propagate và không leak sang task kế tiếp.
12. Gửi telemetry qua Collector test pipeline và xác nhận Resource/correlation fields còn nguyên.
13. Chạy test sampling và shutdown để kiểm tra behavior khi flush.

Báo cáo test nên ghi:

- Test case và contract được kiểm tra.
- Signal/record được thu.
- Assertions quan trọng.
- Kết quả PASS/FAIL.
- SDK/Agent/Collector version.
- Trường hợp chưa hỗ trợ hoặc chưa được kiểm thử.

Không đánh dấu một contract PASS chỉ vì exporter nhận được record. Cần kiểm tra cả cấu trúc, ý nghĩa, quan hệ và dữ liệu bị cấm.

## Kết luận

Tiêu chí chấp nhận telemetry phải bao phủ cấu trúc, semantics, Resource/Scope, span hierarchy, metric type/unit/aggregation, log structure, context propagation, privacy và behavior của Collector/exporter. Unit test với in-memory exporters giúp kiểm tra nhanh nội dung record; Spring integration test xác nhận framework và async context; Collector/end-to-end test xác nhận dữ liệu còn đúng sau pipeline. Khi contract được viết thành assertions rõ ràng và chạy trong CI, thay đổi instrumentation hoặc nâng cấp SDK/Agent có thể được đánh giá dựa trên chất lượng telemetry thực sự thay vì chỉ dựa vào việc dữ liệu đã được gửi đi.
