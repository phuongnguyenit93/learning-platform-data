# Micrometer, OpenTelemetry bridge và quyền sở hữu phép đo

Ứng dụng Spring Boot thường dùng Micrometer để ghi metrics và tạo Observation cho các thao tác nghiệp vụ hoặc hạ tầng. Khi tích hợp OpenTelemetry, nhóm có thể thêm Micrometer Tracing bridge, OTLP registry, OpenTelemetry SDK hoặc Java Agent. Các thành phần này giải quyết những vai trò khác nhau. Nếu không xác định rõ thành phần nào sở hữu từng phép đo, cùng một request có thể tạo hai span tương đương hoặc một sự kiện nghiệp vụ bị đếm hai lần trong metrics.

Micrometer cung cấp API quan sát ở mức ứng dụng; OpenTelemetry cung cấp API/SDK và data model để chuẩn hóa telemetry xuyên ngôn ngữ. Bridge nối một số abstraction của Micrometer với OpenTelemetry, nhưng tên “OpenTelemetry bridge” không có nghĩa mọi signal tự động đi qua cùng một exporter. Đặc biệt, Micrometer Tracing bridge tích hợp tracing; metrics cần registry/export path riêng. Cần thiết kế riêng traces, metrics và logs, sau đó xác định một nguồn tạo dữ liệu có thẩm quyền cho từng operation.

Bài này giải thích Micrometer MeterRegistry và Observation API, Micrometer Tracing bridge với OpenTelemetry, OTLP metrics registry, OpenTelemetry SDK và Java Agent; cách chọn một chủ sở hữu cho từng phép đo; cách tránh duplicate spans/metrics; cấu hình Spring Boot; kiểm soát cardinality; kiểm thử và chuyển đổi dần giữa các mô hình.

## Các abstraction và vai trò

Micrometer và OpenTelemetry có điểm giao nhau nhưng không phải hai tên gọi của cùng một thư viện:

| Thành phần | Vai trò | Dữ liệu chính |
|---|---|---|
| Micrometer Core | API meter, registry, filter và meter binding | Counters, timers, gauges, distribution summaries |
| Micrometer Observation | Mô hình hóa một operation có thể tạo nhiều loại signal qua handlers | Observation context, low/high cardinality key-values |
| Micrometer Tracing | API tracing độc lập với implementation | Tracer, Span, Baggage, current trace context |
| Micrometer Tracing bridge OTel | Nối Micrometer Tracing API với OpenTelemetry tracing implementation | Spans và trace context |
| Micrometer OTLP MeterRegistry | Export Micrometer meters qua OTLP | Metrics |
| OpenTelemetry API/SDK | API và runtime chuẩn hóa traces, metrics, logs | Traces, metrics, logs |
| OpenTelemetry Java Agent | Tự động instrument framework và thư viện trong JVM | Chủ yếu spans, context propagation và một số metrics tùy instrumentation |
| Spring Boot Actuator | Tích hợp health, metrics và management endpoints | Application health và Micrometer meters |

Micrometer Observation là một abstraction hữu ích trong Spring. Một Observation có thể được xử lý bởi nhiều ObservationHandler: handler tạo timer/counter, handler tạo span qua Micrometer Tracing, hoặc handler tùy chỉnh. Cách kết hợp handlers quyết định một operation tạo ra signal nào.

~~~mermaid
flowchart TD
    A["Spring Boot application"] --> B["Micrometer Observation API"]
    B --> C["Observation handlers"]
    C --> D["MeterObservationHandler"]
    C --> E["Tracing handler"]
    D --> F["Micrometer MeterRegistry"]
    F --> G["OTLP MeterRegistry / Prometheus registry"]
    E --> H["Micrometer Tracing API"]
    H --> I["OpenTelemetry tracing bridge"]
    I --> J["OpenTelemetry SDK"]
    J --> K["OTLP trace exporter"]
    G --> L["OpenTelemetry Collector"]
    K --> L
    M["Java Agent instrumentation"] --> J
    L --> N["Telemetry backend"]
~~~

Sơ đồ thể hiện một mô hình có thể triển khai. Cấu hình thực tế có thể dùng Prometheus scrape, OTLP registry, OTel SDK exporter hoặc Java Agent exporter riêng. Không phải mọi ứng dụng đều cần tất cả các đường.

## Phân biệt bridge cho tracing và registry cho metrics

Thành phần micrometer-tracing-bridge-otel triển khai Micrometer Tracing API bằng OpenTelemetry. Nó cho phép code hoặc Observation handler dùng abstraction Micrometer nhưng span được tạo qua OpenTelemetry tracing implementation. Bridge này không tự biến mọi MeterRegistry thành OpenTelemetry MeterProvider và không thay thế metrics exporter.

Đối với metrics, Micrometer có thể export qua registry tương ứng, chẳng hạn Prometheus registry hoặc OTLP registry khi phiên bản Micrometer đang dùng hỗ trợ. Một ứng dụng cũng có thể tạo metrics trực tiếp bằng OpenTelemetry Metrics API và cấu hình OTel MeterProvider/exporter riêng.

| Nhu cầu | Thành phần thường dùng | Lưu ý |
|---|---|---|
| Micrometer Tracing API phát spans qua OTel | micrometer-tracing-bridge-otel | Cần tracing SDK/exporter được cấu hình đúng |
| Micrometer meters gửi OTLP | Micrometer OTLP registry | Registry có exporter và chu kỳ export riêng |
| Instrument metrics trực tiếp bằng OTel API | OTel Metrics API/SDK và metric exporter | Không tự động nhận toàn bộ Micrometer meters |
| Tự động tạo spans cho HTTP/JDBC/Kafka | Java Agent hoặc framework instrumentation | Kiểm tra có trùng với Observation/manual spans không |
| Health và management | Spring Boot Actuator | Endpoint metrics có thể khác đường export OTLP |

Một lỗi thiết kế thường gặp là thêm tracing bridge rồi kỳ vọng Micrometer counters xuất hiện trong OTLP. Bridge tracing chỉ xử lý tracing abstraction; metrics vẫn cần registry hoặc OTel MeterProvider được nối riêng.

## Quyền sở hữu phép đo

Quyền sở hữu nghĩa là xác định thành phần chịu trách nhiệm tạo ra một phép đo cụ thể và duy trì semantics của nó. Ví dụ, request count cho HTTP server có thể do Spring Boot/Micrometer tạo, do OTel Java Agent instrumentation tạo hoặc do code tự ghi. Nếu cả ba cùng tạo metric cho cùng một request mà không phân biệt mục đích, dashboard có thể đếm trùng.

Xác định owner theo từng operation và signal:

| Operation | Traces | Metrics | Logs |
|---|---|---|---|
| HTTP server request | Chọn Java Agent/framework instrumentation hoặc Micrometer Observation tracing handler làm span server chính | Chọn một nguồn request timer/count có thẩm quyền | Application logging theo correlation policy |
| HTTP client call | Chọn Agent hoặc client instrumentation tạo client span | Chọn meter client request nếu cần | Log lỗi ở application boundary |
| Database call | Chọn JDBC/R2DBC instrumentation hoặc span thủ công cho thao tác chưa được instrument | Chọn pool/operation metrics từ Micrometer hoặc driver | Log lỗi đã redacted |
| Business operation | Span thủ công hoặc Observation tracing handler | Observation meter handler hoặc Micrometer meter | Structured business log khi cần |
| Message publish/consume | Chọn messaging instrumentation hoặc Observation/manual tracing | Chọn meter throughput/lag/error | Log retry/dead-letter theo policy |

Không nhất thiết toàn ứng dụng chỉ dùng một thư viện. Một ứng dụng có thể dùng Java Agent cho HTTP/JDBC spans, Micrometer cho application metrics và Micrometer Observation cho business operations. Điều cần tránh là hai instrumentation cùng sở hữu cùng một operation mà không có chủ đích.

### Lập inventory trước khi bật thêm instrumentation

Với mỗi operation, ghi:

- Tên operation và ranh giới bắt đầu/kết thúc.
- Thành phần hiện đang tạo span hoặc meter.
- Export path và backend nhận dữ liệu.
- Attributes/tags được phát và quy tắc chuẩn hóa.
- Có Java Agent, Spring Boot auto-configuration, Micrometer Observation hay code thủ công không.
- Dữ liệu có bị duplicate trong backend hoặc dashboard không.

Kiểm tra một trace mẫu và một metric mẫu trước khi bật thêm bridge/agent. Số lượng span hoặc counter tăng gấp đôi sau rollout là tín hiệu cần điều tra, nhưng cũng có thể là hai phép đo khác nhau hợp lệ; cần so sánh tên, kind, parent, attributes và semantics.

## Dùng Micrometer Observation để thống nhất operation

Observation mô tả một operation và cho phép các handler tạo signal phù hợp. Trong Spring Boot, ObservationRegistry thường được auto-configure khi có Actuator và các thành phần Micrometer cần thiết.

Ví dụ tạo Observation cho nghiệp vụ giữ hàng:

~~~java
Observation.createNotStarted("inventory.reserve", observationRegistry)
    .lowCardinalityKeyValue("operation", "reserve")
    .highCardinalityKeyValue("order.id", orderId)
    .observe(() -> inventoryService.reserve(orderId));
~~~

Trong ví dụ, low-cardinality key-values có thể được đưa vào cả metrics và traces bởi các handler tương ứng. High-cardinality key-values dành cho tracing context, không nên biến thành metric tags. Kiểu dữ liệu và cách dùng key phải theo policy của ứng dụng; chỉ thêm order ID vào span khi thực sự cần và được phép theo chính sách dữ liệu.

Không gắn result=success trước khi operation chạy nếu có thể thất bại. Nếu cần dimension outcome, hãy ghi nhận kết quả sau khi biết operation thành công hay thất bại bằng context/convention/handler phù hợp; không phát giá trị thành công giả khi exception xảy ra. Observation cần bao trùm đúng thời gian operation và kết thúc cả khi có exception.

### Convention cho Observation

Để tên và tags nhất quán, có thể định nghĩa convention dùng lại thay vì mỗi call site tự đặt key:

~~~java
class InventoryReserveObservationConvention
        implements ObservationConvention<Observation.Context> {

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof InventoryReserveContext;
    }

    @Override
    public String getName() {
        return "inventory.reserve";
    }

    @Override
    public KeyValues getLowCardinalityKeyValues(
            Observation.Context context) {
        InventoryReserveContext reserve =
            (InventoryReserveContext) context;
        return KeyValues.of(
            KeyValue.of("operation", "reserve"),
            KeyValue.of("result", reserve.getResult())
        );
    }
}
~~~

Đây là mẫu minh họa; context tùy chỉnh và convention cần được đăng ký với ObservationRegistry theo API Micrometer version của dự án. Một convention ổn định giúp metrics và traces dùng cùng tên operation và cùng các dimensions có giới hạn.

## Đường traces qua Micrometer Tracing bridge

Khi dùng bridge OTel, luồng tracing thường là:

1. Spring/Micrometer Observation tạo operation.
2. Tracing ObservationHandler gọi Micrometer Tracer.
3. Micrometer Tracer được triển khai bởi OTel bridge.
4. OpenTelemetry SDK tạo Span và quản lý context.
5. SpanProcessor và OTLP exporter gửi span đến Collector/backend.

Một bộ dependency Maven minh họa:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
  </dependency>
  <dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-tracing-bridge-otel</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp</artifactId>
  </dependency>
</dependencies>
~~~

Đây là ví dụ dependency cho mô hình Spring Boot/Micrometer Tracing dùng OTel bridge. Hãy để Spring Boot dependency management hoặc BOM tương thích quản lý version; không tự chọn ba version độc lập. Cách auto-configure exporter và các property endpoint thay đổi theo Spring Boot/Micrometer release, nên kiểm tra tài liệu của phiên bản dự án đang dùng.

Khi bridge hoạt động, kiểm tra một request có server span và downstream client span mong đợi. Nếu Java Agent cũng instrument HTTP server/client, xác minh không có hai server spans đại diện cùng một request. Có thể giữ Agent cho những thư viện khác và tắt/điều chỉnh instrumentation trùng theo cấu hình agent/version thực tế.

### Context propagation

Micrometer Tracing bridge dùng OpenTelemetry context để liên kết span. Khi request đi qua HTTP client, executor hoặc messaging, propagation phải giữ đúng parent hoặc link theo operation. Nếu code tự tạo span nhưng không đưa nó thành current context, downstream span có thể trở thành root hoặc gắn sai parent.

Kiểm thử trace ID và parent span ID qua một request xuyên service. Không chỉ nhìn thấy hai spans trong backend; cần xác minh quan hệ parent-child và trace context được inject/extract đúng.

## Đường metrics qua Micrometer registry

Micrometer metrics được đăng ký trong MeterRegistry. Ví dụ:

~~~java
Counter counter = Counter.builder("orders.created")
    .description("Number of created orders")
    .tag("channel", channel)
    .register(meterRegistry);

counter.increment();

Timer timer = Timer.builder("inventory.reserve")
    .description("Time spent reserving inventory")
    .tag("result", result)
    .register(meterRegistry);

timer.record(() -> inventoryService.reserve(orderId));
~~~

Nếu dùng OTLP registry, Micrometer sẽ export các meters theo cơ chế và interval của registry đó. Ví dụ dependency:

~~~xml
<dependency>
  <groupId>io.micrometer</groupId>
  <artifactId>micrometer-registry-otlp</artifactId>
</dependency>
~~~

Chỉ thêm dependency khi Micrometer release train của dự án cung cấp registry này và cấu hình được hỗ trợ. Registry có endpoint, step/interval, resource attributes và exporter behavior riêng. Cần xác minh URL/path OTLP metrics, transport và authentication với Collector receiver. Không giả định cấu hình OTLP traces của OTel SDK tự động điều khiển OTLP registry của Micrometer.

### Micrometer metrics và OTel Metrics API là hai nguồn instrument khác nhau

Micrometer OTLP registry export các meters thuộc Micrometer. OpenTelemetry Metrics API tạo instruments thuộc OTel MeterProvider. Nếu cùng một sự kiện được ghi qua cả hai API và cả hai export đến backend, backend có thể nhận hai metric names hoặc hai series mô tả cùng một điều.

Chọn một trong các cách:

- Dùng Micrometer làm API metrics chính và export qua registry phù hợp.
- Dùng OpenTelemetry Metrics API làm API metrics chính cho code cần OTel trực tiếp.
- Dùng cả hai trong cùng ứng dụng khi có ranh giới rõ, quy ước tên riêng và không ghi cùng phép đo hai lần.

Không có một bridge metrics mặc định chỉ vì ứng dụng đã thêm micrometer-tracing-bridge-otel. Hãy kiểm tra rõ meter nào được export bởi registry nào và endpoint nào nhận nó.

## Java Agent trong mô hình Micrometer

Java Agent có thể tự động tạo spans cho servlet, HTTP client, JDBC, messaging và các thư viện được hỗ trợ. Micrometer Observation cũng có thể tạo spans cho một số operation thông qua tracing handler. Hai đường này có thể bổ sung cho nhau hoặc chồng lấn.

Một mô hình phân công thường gặp:

| Phạm vi | Owner gợi ý | Kiểm tra |
|---|---|---|
| HTTP server span | Java Agent hoặc Spring/Micrometer tracing handler | Chỉ có một server span chính cho mỗi inbound request |
| HTTP client span | Agent hoặc client instrumentation được chọn | Parent đúng với operation gọi |
| JDBC span | Agent JDBC instrumentation | Không có span thủ công trùng SQL operation |
| Business span | Micrometer Observation hoặc OTel manual span | Có tên operation ổn định và parent đúng |
| Application metrics | Micrometer MeterRegistry | Một timer/counter cho mỗi semantics |
| JVM metrics | Một runtime instrumentation/binder được chọn | Không có hai bộ JVM meters trùng tên/ý nghĩa |

Không nhất thiết phải tắt toàn bộ Java Agent khi dùng Micrometer. Hãy tắt hoặc điều chỉnh đúng instrumentation bị trùng, dựa trên trace thực tế và cấu hình agent của version đang chạy. Nếu có hai span cùng tên, kiểm tra kind, scope, parent và attributes trước khi quyết định span nào thừa.

## Quy tắc cardinality và low/high cardinality

Observation phân biệt low-cardinality và high-cardinality key-values để handlers có thể áp dụng chính sách khác nhau:

- Low-cardinality values phù hợp cho metrics vì miền giá trị có giới hạn, ví dụ operation, method, outcome, route template.
- High-cardinality values phù hợp hơn cho traces khi cần điều tra request cụ thể, ví dụ order ID hoặc request ID, nhưng vẫn cần cân nhắc quyền riêng tư và chi phí index.

| Attribute | Metrics | Traces | Ghi chú |
|---|---|---|---|
| operation=reserve | Giữ | Giữ | Miền giá trị nhỏ |
| result=success/error | Giữ | Giữ | Chuẩn hóa outcome |
| http.route=/orders/{id} | Giữ nếu route set có giới hạn | Giữ | Dùng route template |
| order.id | Không dùng làm tag | Có thể dùng nếu cần và được phép | High cardinality |
| request.id / trace.id | Không dùng làm tag | Span context đã có định danh | Không nhân cardinality metrics |
| user.email | Không dùng | Tránh hoặc pseudonymize theo policy | Dữ liệu cá nhân |

Không dùng high-cardinality Observation key-values làm tags cho mọi registry. Kiểm tra custom ObservationHandler và convention để chắc chắn key được phân loại đúng.

## Resource và service identity

Micrometer registry và OpenTelemetry SDK có thể có cách cấu hình Resource/labels riêng. Dùng cùng một định danh service logic cho các signal:

- service.name: tên ổn định của service.
- service.instance.id: định danh instance khi cần phân biệt replica.
- deployment.environment.name: môi trường triển khai.
- service.version: phiên bản ứng dụng nếu được quản lý nhất quán.

Không đặt request-specific data như order ID hoặc user ID vào Resource của một JVM phục vụ nhiều request. Resource mô tả nguồn phát telemetry, còn operation attributes mô tả từng request/operation.

Khi dùng nhiều exporter, xác minh Resource attributes được chuyển đổi nhất quán. Nếu Micrometer OTLP registry gửi service labels khác OTel SDK Resource, dashboard có thể tách cùng một service thành hai nhóm.

## Logs và correlation

Micrometer Observation/Tracing không tự động đồng nghĩa với một pipeline log OTLP. Logging framework như Logback hoặc Log4j có đường appender/bridge riêng. Micrometer Tracing có thể tích hợp trace/span IDs vào MDC để log có correlation, còn export logs qua OpenTelemetry cần cấu hình logging pipeline tương ứng.

Kiểm tra:

- Trace ID và Span ID trong MDC khớp span hiện hành.
- MDC được dọn sau request để không rò context giữa các thread/request.
- Async logging và executor propagation không dùng context cũ.
- Log appender chỉ export một lần; không vừa forward stdout qua agent/collector vừa export trực tiếp cùng record mà không chủ đích.
- Không log token, cookie, payload hoặc dữ liệu nhạy cảm để tạo correlation.

## Cấu hình và kiểm tra endpoint

Một ứng dụng có thể có hai exporter độc lập:

| Đường | Dữ liệu | Endpoint/config cần kiểm tra |
|---|---|---|
| OTel SDK qua Micrometer Tracing bridge | Traces | OTLP trace endpoint, protocol, TLS, auth, timeout |
| Micrometer OTLP MeterRegistry | Metrics | OTLP metrics URL/path, step, resource attributes |
| OTel SDK Metrics API (nếu dùng) | Metrics | OTel MeterProvider và metric exporter riêng |
| Logging appender/bridge | Logs | Log exporter endpoint và batching riêng |

Đặt endpoint theo môi trường bằng config/secret management, không hardcode credential trong source. Với Collector, bật receiver cho đúng protocol và signal. Nếu traces đến nhưng metrics không đến, kiểm tra registry metrics độc lập thay vì chỉ kiểm tra tracing bridge.

Actuator có thể expose /actuator/metrics hoặc /actuator/prometheus để truy vấn/scrape Micrometer meters. Endpoint này không chứng minh OTLP registry đang export thành công. Ngược lại, OTLP registry export thành công không đảm bảo endpoint Prometheus đã được expose.

## Kiểm thử quyền sở hữu và duplicate

Kiểm thử nên xác nhận số lượng và semantics, không chỉ kiểm tra có dữ liệu:

1. Chạy một request canary qua HTTP server, gọi một downstream service và thực hiện một business operation.
2. Thu trace và nhóm spans theo name, kind, instrumentation scope và parent.
3. Xác nhận có đúng một server span chính cho inbound request.
4. Xác nhận client span và business span thuộc trace mong đợi.
5. Đọc meter registry để xác nhận counter/timer tăng đúng một lần cho một operation.
6. Kiểm tra OTLP backend không nhận cùng phép đo từ hai exporter.
7. Kiểm tra Resource/service identity nhất quán giữa traces và metrics.
8. Thử exception và xác nhận status/error metric không bị đếm hai lần.
9. Gửi nhiều request với ID khác nhau và xác nhận metric series count không tăng theo ID.
10. Kiểm tra async request không giữ MDC hoặc span context sang request kế tiếp.

### Unit test cho Micrometer metrics

SimpleMeterRegistry phù hợp để kiểm tra meter được đăng ký và cập nhật:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();
Counter counter = Counter.builder("orders.created")
    .tag("channel", "web")
    .register(registry);

counter.increment();

assertEquals(1.0, registry.get("orders.created")
    .tag("channel", "web")
    .counter()
    .count());
~~~

Unit test này không kiểm tra OTLP export. Để kiểm tra export, dùng registry/exporter test phù hợp hoặc Collector test receiver và xác nhận payload thực tế.

### Integration test cho tracing bridge

Với Micrometer Tracing bridge OTel, cấu hình test OTel SDK và exporter trong bộ test context nếu ứng dụng cho phép inject provider. Dùng in-memory span exporter để xác minh span được tạo từ Observation handler. Với Java Agent tự quản lý provider, chạy JVM test riêng và thu spans qua OTLP receiver; không tạo SDK thứ hai trong test rồi kết luận agent đã export.

Kiểm tra name, kind, parent, tags và status. Một Observation có thể tạo timer và span thông qua handlers; test cần xác nhận handler nào được đăng ký và không có hai tracing handlers cùng xử lý một observation.

## Chuyển đổi giữa Micrometer và OpenTelemetry

Không cần chuyển tất cả instrumentation trong một lần. Một lộ trình ít rủi ro:

1. Inventory meters, observations, tracers, Java Agent modules và exporters hiện tại.
2. Chọn một operation mẫu và xác định owner cho traces/metrics/logs.
3. Chuẩn hóa service identity, names, low-cardinality tags và semantic conventions.
4. Thêm tracing bridge hoặc OTLP metrics registry riêng theo signal cần chuyển.
5. Kiểm tra không duplicate trước khi bật rộng.
6. Chạy song song có giới hạn nếu cần so sánh, nhưng phân biệt metric names/tenants để tránh cộng hai lần.
7. So sánh volume, cardinality, latency, parent topology và backend ingest.
8. Chuyển dashboard/alerts sang schema mới sau khi dữ liệu mới ổn định.
9. Tắt exporter hoặc instrumentation cũ sau migration window.

Không để hai pipeline ghi cùng metric name và cùng labels trong thời gian dual-write nếu backend sẽ cộng hoặc ghi đè mà không có phân biệt. Nếu cần đối chiếu, dùng namespace tạm hoặc Resource attribute riêng cho canary và bỏ sau migration.

## Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Có spans nhưng không có Micrometer metrics trong OTLP | Chỉ cài tracing bridge, chưa có OTLP MeterRegistry | Kiểm tra dependency registry, endpoint và export step |
| Có metrics nhưng không có spans | Tracing bridge/provider/exporter chưa cấu hình hoặc sampler loại spans | Kiểm tra tracing dependencies, sampler và exporter logs |
| Hai server spans cho một request | Agent và Micrometer/framework handler cùng instrument HTTP | So sánh kind, scope, parent; chọn một owner |
| Request counter tăng gấp đôi | Hai meter handlers hoặc manual counter cùng ghi một event | Kiểm tra ObservationRegistry handlers và meter registrations |
| Metrics chia thành hai service groups | Resource/service labels khác giữa registry và OTel SDK | Chuẩn hóa service.name, environment và instance identity |
| Series tăng theo order ID | High-cardinality key-value được đưa vào meter tags | Chuyển ID sang span attribute hoặc bỏ |
| Timer không có duration | Observation không bao trùm operation hoặc handler không đăng ký | Kiểm tra lifecycle và MeterObservationHandler |
| Span không có parent trong async code | Context không được capture/propagate | Kiểm tra executor/task decorator và tracing context |
| Actuator có metric nhưng backend không thấy | Actuator endpoint chỉ đọc registry; OTLP exporter chưa gửi | Kiểm tra exporter path độc lập |
| Logs không có trace ID | MDC correlation chưa được bật hoặc context không truyền | Kiểm tra tracing integration và async MDC cleanup |

## Checklist quyền sở hữu và tương thích

- Phân biệt Micrometer Core, Observation, Tracing bridge, OTLP MeterRegistry và OTel SDK.
- Nhớ rằng micrometer-tracing-bridge-otel là bridge cho tracing, không tự export Micrometer metrics.
- Chọn một owner cho mỗi server/client/database/business operation và signal.
- Tránh duplicate instrumentation giữa Java Agent, framework auto-configuration và manual code.
- Dùng Observation conventions để thống nhất operation name và tags.
- Chỉ đưa low-cardinality key-values vào metrics.
- Giữ high-cardinality values khỏi metric tags; cân nhắc privacy ngay cả với span attributes.
- Dùng một registry/export path có chủ đích cho từng meter.
- Chuẩn hóa Resource/service identity giữa Micrometer và OTel exporters.
- Tách cấu hình traces, metrics và logs; xác minh endpoint/transport riêng.
- Kiểm tra Actuator endpoints độc lập với OTLP delivery.
- Unit test meters bằng test registry và spans bằng in-memory exporter.
- Integration test với OTLP receiver để phát hiện duplicate và sai Resource.
- Migration có canary, dashboard update, rollback và thời gian loại bỏ pipeline cũ.

Micrometer và OpenTelemetry có thể cùng tồn tại trong Spring Boot nếu ranh giới được xác định rõ. Micrometer Observation giúp mô tả operation và phân phối context đến handlers; Micrometer Tracing bridge nối tracing API với OTel; Micrometer OTLP registry xuất meters; OTel SDK/Java Agent cung cấp các đường instrumentation và export khác. Chỉ khi biết thành phần nào tạo span, thành phần nào ghi meter và exporter nào gửi từng signal, nhóm phát triển mới tránh được duplicate, giữ cardinality trong giới hạn và chuyển đổi hệ sinh thái mà không làm sai số liệu vận hành.

## Tài liệu tham khảo

- Micrometer Observation: https://docs.micrometer.io/micrometer/reference/observation.html
- Micrometer Tracing: https://docs.micrometer.io/tracing/reference/
- Micrometer registries: https://docs.micrometer.io/micrometer/reference/implementations.html
- Spring Boot Actuator metrics: https://docs.spring.io/spring-boot/reference/actuator/metrics.html
- OpenTelemetry Java: https://opentelemetry.io/docs/languages/java/
