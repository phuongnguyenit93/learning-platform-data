# Kiểm tra tên span, parent, loại, thuộc tính và trạng thái

Kiểm thử instrumentation cần xác nhận dữ liệu trace mô tả đúng thao tác đang chạy. Một span có thể được tạo và export thành công nhưng vẫn sai về mặt ngữ nghĩa: tên chứa ID của từng request, span client lại mang kind SERVER, parent bị mất khi chạy bất đồng bộ, attributes dùng key không nhất quán hoặc lỗi nghiệp vụ không được phản ánh trong status.

Với ứng dụng Java/Spring Boot, kiểm thử nên bao phủ cả span do code tự tạo và span do Java Agent hoặc framework instrumentation tự động tạo. Các kiểm tra quan trọng gồm tên span, quan hệ parent-child, span kind, Resource và instrumentation scope, attributes, events, status, exception recording và propagation qua HTTP hoặc executor. Dữ liệu kiểm thử cần ổn định theo semantic conventions và tránh phụ thuộc vào chi tiết triển khai không phải hợp đồng của ứng dụng.

Bài này hướng dẫn dùng OpenTelemetry Java SDK và InMemorySpanExporter để kiểm tra SpanData bằng JUnit, kiểm tra root/local/remote parent, phân biệt span kind, xác minh attributes và status, kiểm tra context propagation trong luồng đồng bộ/bất đồng bộ, rồi mở rộng sang kiểm thử Java Agent và HTTP instrumentation qua OTLP test receiver.

## Một span đúng cần được kiểm tra những gì?

Span là một đơn vị công việc có thời điểm bắt đầu/kết thúc, định danh, quan hệ với trace và các thông tin mô tả. Khi kiểm thử, đừng chỉ xác nhận có một span. Hãy kiểm tra những phần tạo nên ý nghĩa của span:

| Thành phần | Câu hỏi kiểm thử |
|---|---|
| Name | Tên có mô tả thao tác ổn định và không chứa ID động không? |
| Trace ID / Span ID | Span có định danh hợp lệ và nằm trong trace mong đợi không? |
| Parent | Span là root hay có parent đúng với luồng gọi? |
| Span kind | SERVER, CLIENT, INTERNAL, PRODUCER hay CONSUMER có đúng vai trò không? |
| Resource | Span có thuộc đúng service, instance và environment không? |
| Instrumentation scope | Span được tạo bởi instrumentation/library mong đợi không? |
| Attributes | Có semantic attributes cần thiết, đúng kiểu và đúng giá trị không? |
| Events / links | Exception, event hoặc quan hệ liên kết có được ghi đúng không? |
| Status | UNSET, OK hoặc ERROR có phản ánh kết quả thao tác không? |
| Timing | Span có kết thúc và thời lượng hợp lệ không? |

~~~mermaid
flowchart TD
    A["Thực hiện request hoặc operation"] --> B["Instrumentation tạo span"]
    B --> C["Span được kết thúc"]
    C --> D["Exporter test thu SpanData"]
    D --> E["Assert name và kind"]
    D --> F["Assert trace và parent"]
    D --> G["Assert Resource và attributes"]
    D --> H["Assert events và status"]
    E --> I["Test pass/fail"]
    F --> I
    G --> I
    H --> I
~~~

Kiểm thử cần phân biệt ba kết quả:

- Không có span: instrumentation không chạy, sampler loại span, hoặc code không đi qua instrumented path.
- Có span nhưng nội dung sai: tên, parent, kind, attributes hoặc status chưa đúng.
- Span đúng trong SDK nhưng không xuất hiện ở backend: lỗi export, Collector, sampling ở downstream hoặc truy vấn backend; đây là bài toán tích hợp khác với assertion trực tiếp trên SDK.

## Quy ước tên span

Tên span cần ngắn, ổn định và mô tả operation. Tên không nên chứa dữ liệu thay đổi theo từng request vì nó làm khó truy vấn và tạo nhiều giá trị khác nhau.

| Tên không nên dùng | Tên phù hợp hơn | Lý do |
|---|---|---|
| GET /orders/ORD-91823 | GET /orders/{orderId} | Dùng route template thay ID cụ thể |
| load-user-8721 | user.load | Tên thao tác ổn định |
| SELECT * FROM orders WHERE id=91823 | SELECT orders | Không nhúng SQL parameter vào tên |
| payment-5500-2026-12-05 | payment.authorize | Không đưa transaction ID hoặc timestamp vào name |
| POST /checkout?session=abc | POST /checkout | Loại query string và session data |

Với HTTP server spans, tên thường kết hợp method và route template theo semantic conventions, ví dụ GET /orders/{orderId}. Khi framework không cung cấp route template, tránh tự thay bằng raw URL có path parameter hoặc query string. Với client spans, tên cần phản ánh operation/target phù hợp theo convention của instrumentation đang dùng.

Với database spans, dùng operation/table hoặc tên thao tác ổn định theo semantic conventions của database instrumentation. Không đặt raw SQL chứa literal, giá trị người dùng hoặc thông tin bí mật vào span name. Với span nội bộ, chọn tên động từ + đối tượng nghiệp vụ như inventory.reserve hoặc invoice.calculate.

### Kiểm tra tên ổn định

Test nên kiểm tra chính xác tên theo hợp đồng instrumentation của ứng dụng:

~~~java
assertEquals("GET /orders/{orderId}", spanData.getName());
~~~

Nếu đang kiểm thử Java Agent hoặc instrumentation thư viện bên thứ ba, tên có thể thay đổi theo phiên bản instrumentation và semantic conventions migration. Khi đó, cố định phiên bản trong test fixture hoặc kiểm tra các thuộc tính ổn định hơn; không viết assertion quá rộng khiến mọi tên đều pass.

Ngoài việc so khớp tên, có thể kiểm tra tên không chứa identifier động:

~~~java
assertFalse(spanData.getName().contains("ORD-91823"));
assertFalse(spanData.getName().contains("?session="));
~~~

Không dùng regex quá lỏng như “tên có chứa GET” làm bằng chứng span đúng. Một span có tên gần đúng vẫn có thể là span sai operation hoặc sai route.

## Phân biệt SpanKind

SpanKind mô tả vai trò của span trong giao tiếp và xử lý:

| Kind | Vai trò | Ví dụ |
|---|---|---|
| INTERNAL | Công việc nội bộ trong một service | Tính giá, kiểm tra tồn kho |
| SERVER | Nhận một request đồng bộ từ component khác | Spring MVC controller xử lý HTTP request |
| CLIENT | Gửi request đến một service hoặc dependency khác | HTTP client gọi inventory service, JDBC client |
| PRODUCER | Phát message hoặc gửi công việc bất đồng bộ | Publish event vào Kafka |
| CONSUMER | Nhận/xử lý message hoặc công việc bất đồng bộ | Consumer xử lý event từ Kafka |

Không suy ra kind chỉ từ tên span. Một span có tên GET /orders/{orderId} thường là SERVER nếu đại diện request inbound, nhưng có thể là CLIENT nếu nó mô tả lời gọi HTTP outbound. Test phải xác minh cả name và kind.

Ví dụ tạo span nội bộ:

~~~java
Span span = tracer.spanBuilder("inventory.reserve")
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();
try (Scope scope = span.makeCurrent()) {
    reserveStock();
} finally {
    span.end();
}
~~~

Ví dụ một HTTP server span do framework instrumentation tạo thường có kind SERVER. Không tạo span thủ công cùng chức năng nếu Java Agent đã tạo server span; thay vào đó kiểm thử span tự động được tạo có đúng kind và attributes.

## Kiểm thử bằng InMemorySpanExporter

Với manual instrumentation dùng OpenTelemetry SDK, InMemorySpanExporter cho phép thu SpanData đã kết thúc mà không cần Collector hoặc backend. Thêm dependency test cùng version với các artifact OpenTelemetry SDK của ứng dụng:

~~~xml
<dependency>
  <groupId>io.opentelemetry</groupId>
  <artifactId>opentelemetry-sdk-testing</artifactId>
  <scope>test</scope>
</dependency>
~~~

Quản lý version đồng nhất bằng OpenTelemetry BOM hoặc dependency management của dự án. Không trộn các version API, SDK và SDK testing khác nhau.

Thiết lập exporter và tracer provider cho test:

~~~java
class SpanInstrumentationTest {
    private InMemorySpanExporter exporter;
    private SdkTracerProvider tracerProvider;
    private Tracer tracer;

    @BeforeEach
    void setUp() {
        exporter = InMemorySpanExporter.create();
        tracerProvider = SdkTracerProvider.builder()
            .addSpanProcessor(SimpleSpanProcessor.create(exporter))
            .build();

        OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
            .setTracerProvider(tracerProvider)
            .build();

        tracer = openTelemetry.getTracer("com.example.orders", "1.0.0");
    }

    @AfterEach
    void tearDown() {
        tracerProvider.close();
        exporter.close();
    }
}
~~~

SimpleSpanProcessor export ngay khi span kết thúc nên thuận tiện cho unit test nhỏ. Trong production, thường dùng BatchSpanProcessor để gom batch và giảm overhead. Không dùng SimpleSpanProcessor trong production chỉ để làm test dễ hơn.

Sau khi gọi code được instrument, lấy các span đã hoàn tất:

~~~java
List<SpanData> spans = exporter.getFinishedSpanItems();
assertEquals(1, spans.size());
SpanData spanData = spans.get(0);
~~~

InMemorySpanExporter chỉ nhìn thấy span được export đến exporter này. Nó không tự kiểm tra Java Agent đang chạy trong JVM khác, Collector config hoặc backend ingest. Với manual SDK, đây là cách kiểm tra trực tiếp SpanData; với auto-instrumentation cần một test receiver phù hợp.

## Kiểm tra name, kind, attributes và status

Một test cho operation HTTP được instrument thủ công:

~~~java
@Test
void recordsExpectedServerSpan() {
    Span span = tracer.spanBuilder("GET /orders/{orderId}")
        .setSpanKind(SpanKind.SERVER)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("http.request.method", "GET");
        span.setAttribute("http.route", "/orders/{orderId}");
        span.setAttribute("http.response.status_code", 200L);
    } finally {
        span.end();
    }

    SpanData data = exporter.getFinishedSpanItems().get(0);
    assertEquals("GET /orders/{orderId}", data.getName());
    assertEquals(SpanKind.SERVER, data.getKind());
    assertEquals("GET", data.getAttributes()
        .get(AttributeKey.stringKey("http.request.method")));
    assertEquals("/orders/{orderId}", data.getAttributes()
        .get(AttributeKey.stringKey("http.route")));
    assertEquals(200L, data.getAttributes()
        .get(AttributeKey.longKey("http.response.status_code")));
    // Successful HTTP server spans normally keep status UNSET.
    assertEquals(StatusCode.UNSET, data.getStatus().getStatusCode());
}
~~~

Ví dụ dùng các HTTP semantic attributes hiện hành. Tên key và kiểu dữ liệu phải khớp semantic conventions và instrumentation version của ứng dụng; không thay thế bằng key cũ chỉ để test pass. Nếu code sử dụng instrumentation tự động, kiểm tra output thực tế của phiên bản đã khóa trong dependency/agent.

### Kiểm tra Resource và instrumentation scope

SpanData còn chứa Resource và instrumentation scope. Có thể xác minh service identity:

~~~java
assertEquals(
    "orders",
    data.getResource().getAttribute(AttributeKey.stringKey("service.name"))
);
~~~

Kiểm tra scope giúp biết span được tạo bởi thư viện hoặc module instrumentation nào. Với manual tracer đã đăng ký tên/version rõ ràng, assertion có thể xác minh scope name/version theo SDK API đang dùng. Với Java Agent, scope thường do instrumentation module quyết định; dùng nó để chẩn đoán nguồn span, nhưng không nên khóa toàn bộ test vào tên nội bộ dễ thay đổi nếu đó không phải hợp đồng của ứng dụng.

Resource là thông tin về service/process phát telemetry, còn attributes là thông tin operation. Không gắn order ID hoặc user ID vào Resource chỉ để assertion dễ tìm span; những giá trị theo request phải nằm ở phạm vi phù hợp và theo chính sách dữ liệu.

## Kiểm tra quan hệ parent-child

Span con cần giữ Trace ID của parent và ghi đúng Parent Span ID. Kiểm thử quan hệ bằng ID thay vì chỉ dựa vào thứ tự export.

~~~java
@Test
void childSpanHasExpectedParent() {
    Span parent = tracer.spanBuilder("orders.handle")
        .setSpanKind(SpanKind.SERVER)
        .startSpan();

    try (Scope scope = parent.makeCurrent()) {
        Span child = tracer.spanBuilder("inventory.reserve")
            .setSpanKind(SpanKind.CLIENT)
            .startSpan();
        child.end();
    } finally {
        parent.end();
    }

    List<SpanData> spans = exporter.getFinishedSpanItems();
    SpanData parentData = spans.stream()
        .filter(s -> s.getName().equals("orders.handle"))
        .findFirst().orElseThrow();
    SpanData childData = spans.stream()
        .filter(s -> s.getName().equals("inventory.reserve"))
        .findFirst().orElseThrow();

    assertEquals(
        parentData.getSpanContext().getTraceId(),
        childData.getSpanContext().getTraceId()
    );
    assertEquals(
        parentData.getSpanContext().getSpanId(),
        childData.getParentSpanContext().getSpanId()
    );
}
~~~

Test cũng nên xác minh root span không có parent hợp lệ:

~~~java
assertFalse(rootData.getParentSpanContext().isValid());
~~~

Nếu child span có Trace ID khác parent, context không được truyền đúng hoặc code đã tạo root span mới. Nếu Parent Span ID không khớp, kiểm tra scope hiện hành, thứ tự start/end và việc tạo span trong callback/executor.

### Remote parent từ traceparent

Khi service nhận HTTP request từ một upstream, parent có thể là remote SpanContext được extract từ W3C Trace Context. Test cần xác minh:

- Trace ID của server span bằng Trace ID upstream.
- Parent Span ID bằng Span ID trong traceparent inbound.
- Remote sampled flag được giữ hoặc xử lý theo sampler policy đã cấu hình.
- Header không hợp lệ không tạo parent giả.

Không chỉ assert trace ID giống nhau. Parent ID mới xác nhận span nối đúng vào span upstream mong muốn.

Ví dụ tạo remote parent trong unit test mà không cần HTTP server:

~~~java
String upstreamTraceId = "4bf92f3577b34da6a3ce929d0e0e4736";
String upstreamSpanId = "00f067aa0ba902b7";
SpanContext remoteParent = SpanContext.createFromRemoteParent(
    upstreamTraceId,
    upstreamSpanId,
    TraceFlags.getSampled(),
    TraceState.getDefault()
);
Context remoteContext = Context.root().with(Span.wrap(remoteParent));

Span server = tracer.spanBuilder("GET /orders/{orderId}")
    .setSpanKind(SpanKind.SERVER)
    .setParent(remoteContext)
    .startSpan();
server.end();

SpanData data = exporter.getFinishedSpanItems().get(0);
assertEquals(upstreamTraceId, data.getSpanContext().getTraceId());
assertEquals(upstreamSpanId, data.getParentSpanContext().getSpanId());
assertTrue(data.getParentSpanContext().getTraceFlags().isSampled());
~~~

Test này kiểm tra parent remote đã được chọn trực tiếp. Integration test với W3C propagator vẫn cần kiểm tra parse header hợp lệ và hành vi khi header sai định dạng.

## Kiểm tra span status và exception

Status của span có ba trạng thái chính:

| Status | Ý nghĩa | Điều cần kiểm tra |
|---|---|---|
| UNSET | Instrumentation chưa đặt status tường minh | Không tự hiểu là lỗi hoặc thành công |
| OK | Operation được xác nhận thành công | Chỉ đặt khi semantics của operation yêu cầu |
| ERROR | Operation thất bại theo semantics của nó | Kiểm tra lỗi, exception event và mô tả không lộ dữ liệu nhạy cảm |

Khi có exception, instrumentation có thể ghi exception event và đặt status ERROR:

~~~java
Span span = tracer.spanBuilder("payment.authorize").startSpan();
try (Scope scope = span.makeCurrent()) {
    authorizePayment();
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR, "payment authorization failed");
    throw error;
} finally {
    span.end();
}
~~~

Test có thể xác minh status và event:

~~~java
SpanData data = exporter.getFinishedSpanItems().get(0);
assertEquals(StatusCode.ERROR, data.getStatus().getStatusCode());
assertTrue(data.getEvents().stream()
    .anyMatch(event -> event.getName().equals("exception")));
~~~

Không assert nguyên exception message nếu message có thể chứa token, SQL parameter, email hoặc dữ liệu người dùng. Hãy kiểm tra exception type và các thuộc tính cần thiết đã được redacted. Đừng đặt ERROR cho mọi HTTP 4xx một cách máy móc; áp dụng quy tắc status theo HTTP/RPC/database semantic conventions và vai trò client/server.

Status UNSET không có nghĩa span bị thiếu. Nhiều span hợp lệ giữ UNSET khi không cần đặt status rõ ràng. Test nên xác minh hành vi theo operation contract, không ép tất cả span phải là OK.

## Kiểm tra events và links

Attributes mô tả span; events đánh dấu sự kiện tại một thời điểm trong span; links biểu diễn quan hệ với span khác mà không tạo quan hệ parent-child.

Các trường hợp nên kiểm tra:

- Exception event được ghi một lần khi lỗi thực sự xảy ra.
- Event name ổn định, timestamp nằm trong khoảng thời gian span.
- Event attributes không chứa secrets hoặc payload nhạy cảm.
- Link trỏ đến SpanContext hợp lệ và đúng trace khi xử lý message/batch từ nhiều nguồn.
- Không tạo event cho mọi log line nếu điều đó làm tăng dữ liệu không cần thiết.

Với messaging, một consumer xử lý batch có thể liên quan đến nhiều producer spans. Tùy semantics, links có thể phù hợp hơn việc ép mọi message thành một parent duy nhất. Test nên xác nhận quan hệ đã chọn và số links mong đợi.

## Kiểm tra attributes theo semantic conventions

Attributes cần có key chuẩn, kiểu dữ liệu đúng và giá trị đã chuẩn hóa. Ví dụ:

| Nhóm | Attribute ví dụ | Kiểu/giá trị cần kiểm tra |
|---|---|---|
| HTTP | http.request.method | String như GET, POST |
| HTTP | http.route | Route template, không phải raw path có ID |
| HTTP | http.response.status_code | Integer status code |
| Network/server | server.address | Hostname hoặc địa chỉ đã chuẩn hóa theo convention |
| Database | db.system.name | Tên hệ quản trị theo convention |
| Database | db.operation.name | Operation name ổn định |
| Error | error.type | Loại lỗi có miền giá trị kiểm soát |

Semantic conventions có thể thay đổi giữa phiên bản và có giai đoạn migration. Khi nâng cấp Java Agent hoặc instrumentation library, kiểm tra schema URL, tên attribute cũ/mới và cấu hình compatibility. Test cần khóa phiên bản dependency để thay đổi convention được review có chủ đích.

### Kiểm tra dữ liệu không nên xuất hiện

Một test instrumentation tốt cũng kiểm tra absence của dữ liệu không được phép:

~~~java
assertNull(data.getAttributes()
    .get(AttributeKey.stringKey("authorization")));
assertNull(data.getAttributes()
    .get(AttributeKey.stringKey("user.email")));
assertFalse(data.getName().contains("session="));
~~~

Tên key ở đây là ví dụ theo chính sách ứng dụng. Kiểm tra cả span attributes, event attributes và exception message; dữ liệu nhạy cảm có thể xuất hiện ở nhiều nơi.

Tránh đưa request ID, user ID hoặc URL thô vào metric labels. Với spans, những thuộc tính có cardinality cao vẫn có thể làm tăng dung lượng index và chi phí backend, nên chỉ ghi khi có mục đích điều tra rõ ràng và access control phù hợp.

## Kiểm tra context propagation qua HTTP

Kiểm thử HTTP propagation nên xác nhận cả chiều inject và extract:

1. Một span hiện hành được inject vào outbound request.
2. Request chứa traceparent đúng format W3C.
3. Service nhận extract được remote context.
4. Server span mới có cùng Trace ID và Parent Span ID tương ứng.
5. Outbound request không vô tình chuyển tiếp baggage hoặc headers nhạy cảm ngoài allowlist.

Ví dụ kiểm tra W3C propagator với carrier dạng Map:

~~~java
Map<String, String> headers = new HashMap<>();
TextMapSetter<Map<String, String>> setter = Map::put;
TextMapGetter<Map<String, String>> getter = new TextMapGetter<>() {
    @Override
    public Iterable<String> keys(Map<String, String> carrier) {
        return carrier.keySet();
    }

    @Override
    public String get(Map<String, String> carrier, String key) {
        return carrier.get(key);
    }
};

TextMapPropagator propagator = W3CTraceContextPropagator.getInstance();
propagator.inject(contextWithCurrentSpan, headers, setter);
Context extracted = propagator.extract(Context.root(), headers, getter);
SpanContext extractedSpan = Span.fromContext(extracted).getSpanContext();

assertTrue(headers.containsKey("traceparent"));
assertEquals(expectedTraceId, extractedSpan.getTraceId());
assertEquals(expectedSpanId, extractedSpan.getSpanId());
~~~

Đây là test propagator độc lập với HTTP server/client. Integration test cần thêm request thật qua client/server instrumentation để xác nhận framework đã gọi propagator đúng lúc. Không chỉ kiểm tra header có tồn tại; xác minh parent trong SpanData của service nhận.

## Kiểm tra context trong tác vụ bất đồng bộ

Một lỗi phổ biến là span cha kết thúc trước khi tác vụ async chạy, hoặc executor không mang Context từ thread request sang thread worker. Test nên tạo parent span, capture context, thực thi callback trên executor khác và xác minh child span vẫn thuộc cùng trace.

~~~java
ExecutorService pool = Executors.newSingleThreadExecutor();
try {
    Span parent = tracer.spanBuilder("orders.handle").startSpan();
    try (Scope scope = parent.makeCurrent()) {
        Runnable task = Context.current().wrap(() -> {
            Span child = tracer.spanBuilder("inventory.lookup").startSpan();
            child.end();
        });
        pool.submit(task).get();
    } finally {
        parent.end();
    }
} finally {
    pool.shutdown();
}
~~~

Trong thực tế, bảo đảm parent không kết thúc trước khi child hoàn tất nếu operation contract yêu cầu parent bao trùm công việc async. Với callback lâu dài, message queue hoặc detached task, có thể cần link thay parent-child. Kiểm tra cả lifecycle và quan hệ trace; một Trace ID giống nhau không tự chứng minh thời gian và quan hệ operation là đúng.

## Kiểm thử Java Agent và auto-instrumentation

InMemorySpanExporter phù hợp khi test sở hữu SDK và exporter. Java Agent tự quản lý provider/exporter trong JVM được instrument, vì vậy test code không thể đơn giản lấy exporter trong bộ nhớ của agent bằng cách tạo một SDK riêng.

Để kiểm thử Java Agent:

1. Chạy ứng dụng test trong JVM riêng với đúng Java Agent JAR.
2. Cấu hình agent gửi OTLP đến một test receiver hoặc Collector cô lập.
3. Gửi request HTTP hoặc thực hiện database operation thật trong test.
4. Thu spans ở receiver và kiểm tra name, kind, parent, attributes, status.
5. Giữ cố định agent version, framework version và cấu hình semantic conventions.
6. Dừng ứng dụng có graceful shutdown để flush dữ liệu trước khi kết thúc test.

Test receiver có thể là Collector test instance, mock OTLP receiver hoặc backend test được cô lập. Không gửi test telemetry vào backend production. Với Collector test instance, giữ cấu hình tối thiểu: OTLP receiver và exporter/debug sink phù hợp để test harness lấy records.

### Test HTTP server/client spans

Một integration test có thể gửi request qua Spring Boot embedded server đến endpoint, endpoint gọi downstream mock server:

| Span mong đợi | Kind | Parent mong đợi | Kiểm tra chính |
|---|---|---|---|
| GET /orders/{orderId} | SERVER | Remote parent hoặc root theo test | Route template, method, status |
| HTTP client call | CLIENT | Server span | Destination và client operation |
| inventory.lookup | INTERNAL | Server/client operation theo code | Tên và attributes nghiệp vụ |

Không hardcode Span ID vì mỗi lần chạy sẽ tạo ID mới. Lưu SpanData theo tên/operation và so sánh quan hệ parent bằng ID lấy từ chính lần chạy đó. Nếu có nhiều span cùng tên, dùng kind, instrumentation scope, Resource và parent để phân biệt.

### Test database instrumentation

Với JDBC/R2DBC instrumentation, kiểm tra:

- Có client span cho thao tác database được instrument.
- Kind là CLIENT theo instrumentation.
- Span thuộc trace của request gọi database.
- Database system/operation/namespace attributes có giá trị phù hợp.
- Raw SQL, bind parameters hoặc credential không bị xuất nếu policy cấm.
- Span status/error phản ánh lỗi database theo semantic conventions.

Không kiểm tra chính xác SQL text nếu driver/instrumentation có thể chuẩn hóa hoặc thay đổi format giữa version. Ưu tiên semantic attributes và hành vi an toàn dữ liệu.

## Kiểm thử parent, kind và status với test matrix

Một bộ test tối thiểu nên bao gồm:

| Kịch bản | Parent | Kind | Status / assertion |
|---|---|---|---|
| Root operation | Không có parent hợp lệ | INTERNAL hoặc SERVER theo vai trò | Span kết thúc |
| HTTP inbound | Remote parent hoặc root | SERVER | Method, route, response status |
| HTTP outbound | Server/internal span hiện hành | CLIENT | Parent đúng, destination đúng |
| Database call | Operation gọi DB | CLIENT | DB semantic attributes |
| Message publish | Producer context | PRODUCER | Message destination và correlation |
| Message consume | Remote context hoặc links | CONSUMER | Parent/link theo messaging model |
| Operation thành công | Parent của operation | INTERNAL | Status theo convention |
| Operation thất bại | Parent của operation | INTERNAL/CLIENT/SERVER | ERROR và exception event nếu phù hợp |
| Async callback | Captured context hoặc link | Kind theo operation | Parent/trace relation không bị mất |

Với mỗi test, thêm assertion về Resource và scope khi đó là một phần của hợp đồng. Không ép mọi instrumentation có cùng tên span hoặc cùng attribute set nếu semantic conventions cho phép các khác biệt theo framework/protocol.

## Tránh test không ổn định

Các assertion sau thường làm test dễ hỏng mà không tăng độ tin cậy:

- So sánh Span ID hoặc Trace ID với một chuỗi cố định.
- Dựa vào thứ tự spans trong exporter thay vì quan hệ ID.
- Assert duration bằng một con số chính xác.
- Assert mọi span đều có status OK.
- Assert mọi HTTP 4xx đều là ERROR mà không xét convention.
- Khóa test vào stack trace hoặc exception message đầy đủ.
- Assert attribute nội bộ của agent không thuộc semantic conventions hoặc hợp đồng ứng dụng.
- Chạy test với sampler random rồi mong số span luôn giống nhau.

Thay vào đó:

- Lấy ID của parent trong cùng lần test rồi so sánh.
- Kiểm tra start/end timestamps hợp lệ và duration dương.
- Dùng sampler deterministic trong unit test.
- Tìm span theo tên/kind/scope và xác minh số lượng theo operation.
- Khóa dependency/agent version trong integration tests.
- Chờ receiver nhận đủ batch bằng điều kiện timeout có giới hạn, không dùng sleep cố định quá dài.
- Dùng fixture request và dữ liệu không nhạy cảm.

## Phân biệt sampler với instrumentation bị thiếu

Nếu không thấy span, hãy kiểm tra sampler trước khi kết luận instrumentation không hoạt động. Một sampler AlwaysOff có thể loại root span; ParentBased sampler có thể đưa ra quyết định dựa trên remote parent. Trong unit test assertion cụ thể, dùng sampler deterministic như AlwaysOn hoặc một sampler test tùy chỉnh.

Đối với Java Agent integration tests, xác định rõ sampler qua cấu hình agent và gửi remote sampled flag có chủ đích. Test cả trường hợp sampled và not sampled nếu ứng dụng dựa vào remote parent. Không dùng số lượng spans đơn lẻ làm bằng chứng instrumentation đầy đủ khi sampling đang bật.

## Đọc lỗi khi assertion thất bại

| Assertion thất bại | Nguyên nhân thường gặp | Điều tra |
|---|---|---|
| Không có span | Agent/SDK không khởi tạo, sampler drop hoặc export chưa flush | Kiểm tra startup logs, sampler và exporter |
| Name khác mong đợi | Route raw path, framework convention khác hoặc version migration | Kiểm tra semantic conventions và instrumentation version |
| Kind sai | Đang assert nhầm span hoặc custom span đặt kind không đúng | Phân biệt inbound/outbound và tìm theo scope/parent |
| Parent không hợp lệ | Context chưa được makeCurrent hoặc không truyền qua executor | Kiểm tra Scope, Context.wrap và propagation |
| Trace ID đúng nhưng Parent ID sai | Span gắn nhầm parent hoặc tạo span mới trong context khác | So sánh Span ID và Parent Span ID của từng span |
| Attribute thiếu | Instrumentation không hỗ trợ, filter/view xóa hoặc framework thiếu route | Kiểm tra instrumentation module và pipeline |
| Attribute type sai | Convention/version hoặc code dùng kiểu không phù hợp | Kiểm tra AttributeKey và semantic convention |
| Status vẫn UNSET | Instrumentation không đặt status hoặc test kỳ vọng quá mức | Xác định status contract của operation |
| Exception event thiếu | Exception bị bắt và không record, hoặc lỗi không được rethrow | Kiểm tra exception handling và event policy |
| Span trùng | Java Agent và manual instrumentation cùng tạo span cho một operation | Chọn một lớp sở hữu instrumentation |
| Chỉ lỗi khi async | Context không được capture hoặc parent kết thúc quá sớm | Kiểm tra executor wrapping và lifecycle |

Khi test chỉ fail trong CI, so sánh JVM version, agent JAR, framework dependency, environment variables, test parallelism và thời gian shutdown. Không giải quyết bằng cách tăng timeout vô hạn hoặc bỏ assertion parent/status quan trọng.

## Checklist nghiệm thu instrumentation

- Xác nhận span name mô tả operation ổn định, không chứa ID hoặc query động.
- Xác nhận SpanKind đúng vai trò SERVER, CLIENT, INTERNAL, PRODUCER hoặc CONSUMER.
- Kiểm tra Trace ID và Parent Span ID cho root, local parent và remote parent.
- Kiểm tra Resource service identity và instrumentation scope khi cần.
- Kiểm tra semantic attributes đúng key, kiểu và route template.
- Kiểm tra event, link và exception recording theo operation.
- Xác minh status UNSET/OK/ERROR theo semantics, không áp đặt máy móc.
- Kiểm tra không xuất token, cookie, PII hoặc payload nhạy cảm.
- Kiểm thử W3C tracecontext inject/extract và context propagation qua executor.
- Dùng InMemorySpanExporter cho manual SDK unit tests.
- Dùng OTLP test receiver cho Java Agent/auto-instrumentation integration tests.
- Dùng sampler deterministic và ID động trong assertions.
- Khóa version SDK/agent/framework để kiểm soát convention migration.
- Kiểm tra shutdown/flush để không đọc kết quả test trước khi span kết thúc.
- Giữ test telemetry trong môi trường cô lập, không gửi vào production.

Kiểm thử span có giá trị khi xác minh được ý nghĩa của dữ liệu: tên ổn định, kind đúng vai trò, parent đúng luồng, attributes theo semantic conventions và status phản ánh kết quả operation. InMemorySpanExporter giúp kiểm tra trực tiếp manual SDK; test receiver giúp kiểm tra Java Agent và pipeline OTLP thực tế. Kết hợp hai lớp kiểm thử, assertion dựa trên SpanContext thay vì ID cố định và test riêng context bất đồng bộ sẽ phát hiện sớm lỗi instrumentation trước khi chúng làm sai trace trong production.

## Tài liệu tham khảo

- OpenTelemetry Java, Instrumentation API: https://opentelemetry.io/docs/languages/java/instrumentation/
- OpenTelemetry Java, SDK configuration: https://opentelemetry.io/docs/languages/java/configuration/
- OpenTelemetry specification, Traces API: https://opentelemetry.io/docs/specs/otel/trace/api/
- OpenTelemetry semantic conventions: https://opentelemetry.io/docs/specs/semconv/
