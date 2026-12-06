# Quan hệ với Spring Observation và Micrometer Tracing

Trong ứng dụng Spring Boot, **Spring Observation** là lớp trừu tượng để mô tả một hoạt động cần quan sát, còn **Micrometer Tracing** cung cấp mô hình trace/span cho hoạt động đó. Khi dùng cầu nối OpenTelemetry, các span do Micrometer Tracing tạo ra được chuyển đến OpenTelemetry SDK và có thể xuất qua OTLP đến Collector. Cùng một Observation cũng có thể tạo metric thông qua MeterRegistry, nhờ vậy ứng dụng dùng một mô hình instrument chung cho metrics và traces.

Sự phân chia trách nhiệm này giúp mã nghiệp vụ ít phụ thuộc vào một backend telemetry cụ thể. Ứng dụng tạo Observation để mô tả thao tác; các ObservationHandler quyết định cách chuyển thao tác thành metric hoặc span; Micrometer Tracing bridge kết nối tracing API với OpenTelemetry. Spring Boot tự cấu hình nhiều thành phần khi có dependency phù hợp, nhưng nhóm phát triển vẫn cần hiểu thành phần nào sở hữu SDK, nơi đặt attributes, cách truyền Context qua thread và cách tránh tạo hai span cho cùng một ranh giới.

Bài này giải thích quan hệ giữa ObservationRegistry, Observation, ObservationHandler, MeterRegistry và Micrometer Tracing; cách tích hợp OpenTelemetry bridge trong Spring Boot; cách tạo Observation tùy chỉnh; khác biệt giữa low/high cardinality; context propagation; kiểm tra dữ liệu và xử lý instrumentation trùng lặp.

## Bức tranh tổng thể

Spring Observation là điểm chung mà các thành phần Spring và thư viện tích hợp dùng để mô tả hoạt động. Khi Observation bắt đầu, ObservationRegistry điều phối các handler đã đăng ký. Handler có thể ghi metric, tạo span, thêm thông tin vào logging context hoặc thực hiện hành động quan sát khác.

~~~mermaid
flowchart TD
    A["Spring MVC / WebFlux / HTTP client / mã nghiệp vụ"] --> B["Observation"]
    B --> C["ObservationRegistry"]
    C --> D["ObservationHandler cho metrics"]
    C --> E["ObservationHandler cho tracing"]
    D --> F["MeterRegistry"]
    F --> G["Metrics exporter / backend"]
    E --> H["Micrometer Tracing"]
    H --> I["OpenTelemetry bridge"]
    I --> J["OpenTelemetry SDK / SpanProcessor"]
    J --> K["OTLP exporter"]
    K --> L["OpenTelemetry Collector"]
    L --> M["Trace backend"]
~~~

Các thành phần có vai trò khác nhau:

| Thành phần | Vai trò |
|---|---|
| Observation | Mô tả một hoạt động cần quan sát, có tên, context và key-values |
| ObservationRegistry | Điều phối vòng đời Observation và các handler |
| ObservationHandler | Nhận sự kiện bắt đầu, kết thúc, lỗi và scope của Observation |
| MeterRegistry | Lưu và tổng hợp metrics do handler hoặc mã ứng dụng ghi |
| Micrometer Tracing | Cung cấp API Tracer, Span, Baggage và propagation độc lập với backend |
| OpenTelemetry bridge | Ánh xạ Micrometer Tracing sang OpenTelemetry |
| OpenTelemetry SDK | Quản lý span processor, sampler, resource và exporter |

Observation không tự động đồng nghĩa với một span. Nếu registry chỉ có handler cho metrics, Observation có thể tạo metric mà không tạo span. Khi tracing handler được cấu hình, cùng Observation có thể tạo span. Đây là điểm quan trọng khi điều tra vì một metric xuất hiện không chứng minh tracing đã được bật.

## Spring Observation là gì?

Observation mô tả một hoạt động ở cấp ứng dụng hoặc framework, ví dụ:

- Một HTTP server request được xử lý.
- Một HTTP client call đến dịch vụ khác.
- Một thao tác đọc hoặc ghi dữ liệu.
- Một lần thực hiện nghiệp vụ như tạo đơn hàng hoặc giữ chỗ.
- Một công việc nền hoặc một bước trong workflow.

Observation thường có tên, contextual name, context chứa dữ liệu của thao tác và các key-values. ObservationRegistry quản lý handler và scope hiện tại. Trong phạm vi scope, các tầng bên dưới có thể truy cập ngữ cảnh hiện hành theo cơ chế propagation của Micrometer/Spring.

Observation giúp instrumentation không phải tự quyết định backend. Cùng một Observation có thể được dùng để tạo metric, span hoặc cả hai tùy các handler đã đăng ký. Vì vậy, mã nghiệp vụ có thể diễn tả thao tác một lần, còn cấu hình ứng dụng quyết định nơi và cách xuất telemetry.

## ObservationRegistry và ObservationHandler

ObservationRegistry là điểm tập trung cho các Observation trong ứng dụng. Spring Boot thường tự cấu hình registry cùng các handler khi có Actuator và các dependency tương ứng. Mã nghiệp vụ nên inject registry do Spring quản lý thay vì tạo một registry riêng cho mỗi service.

ObservationHandler nhận các sự kiện vòng đời của Observation, thường bao gồm:

- Bắt đầu Observation.
- Mở hoặc đóng scope hiện tại.
- Ghi nhận event hoặc lỗi.
- Dừng Observation.

Một registry có thể có nhiều handler. Ví dụ, handler cho metrics ghi timer/counter vào MeterRegistry, còn handler cho tracing tạo span qua Micrometer Tracing. Khi Observation kết thúc, các handler hoàn tất phần việc tương ứng.

Không nên tự tạo handler chỉ để thay đổi một tag đơn giản nếu có thể dùng ObservationConvention hoặc thêm key-value ngay tại nơi tạo Observation. Handler phù hợp khi cần tích hợp một hệ thống quan sát hoặc áp dụng hành vi chung cho nhiều Observation.

## Micrometer Tracing và cầu nối OpenTelemetry

Micrometer Tracing cung cấp API tracing thống nhất cho ứng dụng Spring. Nó có thể dùng các bridge khác nhau, trong đó có:

- micrometer-tracing-bridge-otel: kết nối Micrometer Tracing với OpenTelemetry.
- micrometer-tracing-bridge-brave: kết nối Micrometer Tracing với Brave.

Trong phạm vi module OpenTelemetry, chọn bridge OTel để span được tạo thông qua Micrometer Tracing sử dụng OpenTelemetry SDK và exporter tương ứng. Bridge giúp mã ứng dụng dùng API Micrometer Tracing trong khi dữ liệu được xử lý theo mô hình OpenTelemetry.

Khi bridge OTel được cấu hình, các API Tracer/Span của Micrometer có thể liên kết với OpenTelemetry context. Các thành phần Spring phát Observation có tracing handler sẽ tạo span theo pipeline này. Trace context có thể được inject/extract qua HTTP hoặc messaging bằng propagator đã cấu hình.

Không cài đồng thời bridge Brave và bridge OTel cho cùng một tracing setup nếu không có kiến trúc chủ đích. Chọn một implementation làm nguồn quản lý trace để tránh nhiều Tracer, nhiều exporter hoặc context không đồng nhất.

## Dependency cho Spring Boot

Với Spring Boot 3.x, một cấu hình phổ biến sử dụng Actuator, Micrometer Tracing bridge OTel và OTLP exporter. Để Spring Boot quản lý phiên bản, dùng dependency management/BOM của đúng Spring Boot release:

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

Actuator cung cấp các tích hợp observation và metrics cho Spring Boot. Bridge kết nối Micrometer Tracing với OTel; exporter gửi span ra OTLP. Các dependency trên không có nghĩa mọi logging event đã tự động trở thành OpenTelemetry LogRecord. Logs cần pipeline và appender/bridge phù hợp nếu muốn gửi log theo OpenTelemetry Logs.

Không tự thêm version độc lập cho từng dependency nếu Spring Boot BOM đã quản lý chúng. Micrometer, OpenTelemetry API/SDK và instrumentation cần tương thích theo version line. Khi nâng Spring Boot, kiểm tra dependency tree để tránh trộn các phiên bản Micrometer hoặc OpenTelemetry không tương thích.

## Cấu hình exporter và sampling

Ví dụ cấu hình trong application.yml cho tracing qua OTLP/HTTP:

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.10
  otlp:
    tracing:
      endpoint: http://otel-collector:4318/v1/traces
~~~

Trong ví dụ, sampling probability 0.10 là tỷ lệ mục tiêu cho trace mới khi không có parent quyết định khác. Các span con thường kế thừa sampled decision của parent. Endpoint phải khớp protocol và receiver của Collector. OTLP/HTTP thường dùng cổng 4318 và đường dẫn /v1/traces; OTLP/gRPC thường dùng cổng 4317 và cấu hình exporter tương ứng.

Các property có thể thay đổi theo Spring Boot version. Hãy xác minh metadata cấu hình của đúng release đang chạy, nhất là khi ứng dụng nâng từ Boot 2.x lên 3.x hoặc từ một minor release sang release khác. Không trộn endpoint OTLP/HTTP với cấu hình client gRPC.

Resource như service.name, service.version và môi trường triển khai cần được cấu hình nhất quán. Có thể dùng cấu hình OpenTelemetry hoặc Resource attributes do Spring Boot hỗ trợ trong version đang dùng. Không dùng service.name làm attribute thay đổi theo từng request.

## Quan hệ giữa Observation và metrics

Observation có thể tạo metrics thông qua handler tích hợp với MeterRegistry. Ví dụ, HTTP server observation của Spring có thể tạo metric request count và duration; các dimension thường gồm method, route, status hoặc outcome theo convention của framework.

Metrics phản ánh tổng hợp nhiều lần thực hiện. Chúng phù hợp để trả lời:

- Có bao nhiêu request trong một khoảng thời gian?
- Tỷ lệ lỗi thay đổi ra sao?
- Latency p95/p99 có vượt mục tiêu không?
- Số lượng thao tác đang chạy có tăng bất thường không?

Observation không yêu cầu metrics phải được export bằng OpenTelemetry Metrics SDK. Trong Spring Boot, metrics thường được quản lý qua Micrometer MeterRegistry; exporter phụ thuộc registry được cấu hình, ví dụ Prometheus hoặc OTLP. Tracing bridge OTel là một cấu hình riêng. Cần phân biệt hai pipeline để không nhầm rằng cài bridge tracing sẽ tự động cấu hình OTLP metrics exporter.

Ví dụ kiểm tra metric qua Actuator khi endpoint được expose:

~~~text
GET /actuator/metrics/http.server.requests
~~~

Tên metric cụ thể phụ thuộc instrumentation và version. Endpoint metrics phục vụ kiểm tra trong ứng dụng; backend production có thể nhận metrics qua Prometheus scrape hoặc exporter tương ứng.

## Quan hệ giữa Observation và traces

Khi tracing handler được đăng ký, Observation có thể tạo span. Span ghi nhận một lần thực thi với thời điểm bắt đầu/kết thúc, parent relationship, status, events và attributes.

Trace phù hợp để trả lời:

- Một request cụ thể đi qua những service nào?
- Thời gian bị tiêu tốn ở tầng nào?
- Lời gọi database hoặc HTTP downstream nào chậm?
- Lỗi xuất hiện ở span nào và có exception gì?

Một Observation có thể tạo span và đồng thời tạo timer. Metric cho biết xu hướng tổng thể; trace cho phép đi sâu vào một lần thực thi. Không cần tạo một Observation mới chỉ để đếm metric nếu một observation hiện có đã mô tả đúng ranh giới thao tác.

## Tạo Observation tùy chỉnh trong mã nghiệp vụ

Ví dụ một service tạo Observation cho thao tác giữ hàng:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class InventoryService {

    private final ObservationRegistry observationRegistry;
    private final InventoryRepository repository;

    public InventoryService(
            ObservationRegistry observationRegistry,
            InventoryRepository repository) {
        this.observationRegistry = observationRegistry;
        this.repository = repository;
    }

    public void reserve(String sku) {
        Observation.createNotStarted(
                "inventory.reserve",
                observationRegistry)
            .lowCardinalityKeyValue("inventory.operation", "reserve")
            .highCardinalityKeyValue("inventory.sku", sku)
            .observe(() -> repository.reserve(sku));
    }
}
~~~

Tên inventory.reserve mô tả thao tác nghiệp vụ. inventory.operation có miền giá trị nhỏ, phù hợp làm low-cardinality key. SKU có thể có nhiều giá trị, vì vậy ví dụ đặt nó ở high-cardinality key để chỉ dùng cho tracing context khi handler hỗ trợ, không tạo hàng loạt metric time series.

observe() quản lý vòng đời start/scope/stop cho đoạn xử lý. Nếu thao tác ném exception, Observation có thể nhận lỗi và dừng theo cơ chế API. Khi cần quản lý nhiều bước hoặc ghi event thủ công, có thể dùng start(), openScope() và stop() với try/finally, bảo đảm scope và observation được đóng đúng cách.

Không đặt dữ liệu nhạy cảm như access token, email hoặc thông tin thanh toán vào key-values. High-cardinality không có nghĩa là không giới hạn hoặc không cần bảo vệ dữ liệu.

## Low cardinality và high cardinality

Micrometer Observation phân biệt hai nhóm key-values:

| Nhóm | Dùng cho | Ví dụ | Tác động |
|---|---|---|---|
| Low cardinality | Metrics và tracing | operation=reserve, result=success | Tạo dimensions ổn định để nhóm và so sánh |
| High cardinality | Tracing | sku=SKU-83921, order.id=... | Có thể xuất hiện trên span, không nên trở thành metric dimension |

Low-cardinality values cần có miền giá trị hữu hạn, ổn định. Ví dụ result chỉ gồm success, rejected, error; channel chỉ gồm web, mobile, partner. Không đặt request ID, user ID hoặc URL đầy đủ vào low-cardinality key.

High-cardinality values có thể hữu ích khi điều tra một trace cụ thể, nhưng vẫn cần cân nhắc chi phí và quyền riêng tư. Dùng các giá trị này khi có nhu cầu rõ ràng, giới hạn dữ liệu và tránh bí mật. Nếu không cần giá trị chi tiết trong span, đừng ghi chỉ vì API cho phép.

## ObservationConvention và chuẩn hóa tên/tag

Khi nhiều nơi tạo cùng loại Observation, ObservationConvention giúp chuẩn hóa tên, contextual name và key-values. Convention tách quy tắc đặt tên/attributes khỏi logic nghiệp vụ, giúp các call site không tự chọn tag tùy ý.

Ví dụ một nhóm có thể thống nhất:

| Thuộc tính | Quy ước |
|---|---|
| Observation name | inventory.reserve |
| Low cardinality | inventory.operation, result, warehouse.region |
| High cardinality | inventory.sku, reservation.id nếu được phép |
| Contextual name | reserve inventory |

Convention phù hợp khi instrumentation được dùng ở nhiều module hoặc cần bảo đảm tên metric/span đồng nhất. Với thao tác đơn giản chỉ xuất hiện một nơi, thêm key-values trực tiếp vào Observation có thể dễ đọc hơn.

Không tạo nhiều tên Observation khác nhau chỉ vì mỗi controller có tên riêng nếu chúng mô tả cùng một operation. Tên ổn định giúp dashboard và truy vấn không bị phân mảnh.

## Spring Boot tự tạo Observation cho HTTP

Khi Actuator và các tích hợp tương ứng được bật, Spring Boot có thể tạo Observation cho HTTP server request và một số HTTP client. Các Observation này cung cấp metrics; khi Micrometer Tracing được cấu hình, chúng cũng có thể tạo span.

Với Spring MVC, request đi vào servlet stack có thể được đo và trace bởi instrumentation của Spring. Với WebFlux, framework tạo observation trong reactive pipeline. HTTP client như RestClient, RestTemplate hoặc WebClient có thể có observation tương ứng khi dùng builder/auto-configuration mà Spring Boot quản lý.

Để tận dụng auto-configuration:

- Dùng các client builder do Spring Boot cung cấp hoặc được customize theo cơ chế Boot.
- Không tự tạo một client độc lập rồi giả định nó tự nhận mọi customizer.
- Kiểm tra Observation và span được tạo ở server/client boundary.
- Bảo đảm propagation inject/extract hoạt động khi gọi service khác.
- Kiểm tra metric route dùng route template, không phải URL path chứa ID động.

Nếu ứng dụng tự khởi tạo HTTP client hoặc thay thế bean mặc định, có thể cần gắn ObservationRegistry hoặc customizer tương ứng. Cần kiểm tra client thực tế có nhận instrumentation hay không.

## Micrometer Tracing và Tracer/Span API

Micrometer Tracing cũng cung cấp API cấp thấp để tạo span thủ công. Cách này hữu ích khi cần một span không phù hợp với Observation hoặc cần điều khiển span cụ thể:

~~~java
Span span = tracer.nextSpan().name("inventory.reconcile").start();
try (Tracer.SpanInScope scope = tracer.withSpan(span)) {
    reconciliationService.run();
} catch (RuntimeException error) {
    span.error(error);
    throw error;
} finally {
    span.end();
}
~~~

Ví dụ dùng API Micrometer Tracing. Khi bridge OTel được cấu hình, span được ánh xạ sang OpenTelemetry. Với thao tác nghiệp vụ thông thường, ưu tiên Observation nếu cần cả metrics và tracing từ cùng một hoạt động. Dùng Tracer/Span API khi cần kiểm soát tracing cụ thể hoặc tương tác với API tracing cấp thấp.

Không tạo một span thủ công quanh cùng ranh giới mà Spring đã tự tạo server/client span. Nếu cần bổ sung chi tiết, tạo span con cho bước riêng biệt như inventory.reconcile bên trong request span.

## Context propagation và ranh giới bất đồng bộ

Observation scope và tracing context thường dựa trên context hiện hành của luồng thực thi. Trong xử lý đồng bộ, context được mở khi request chạy và các tầng bên dưới có thể tiếp tục cùng trace. Khi chuyển sang executor, CompletableFuture hoặc scheduler, context không nhất thiết tự đi theo thread mới.

Với tác vụ bất đồng bộ:

- Capture context tại thời điểm submit khi request/observation còn active.
- Dùng cơ chế context propagation của Spring/Micrometer phù hợp với executor.
- Với TaskExecutor tùy chỉnh, cân nhắc ContextPropagatingTaskDecorator nếu stack version hỗ trợ.
- Với Reactor/WebFlux, sử dụng tích hợp Reactor Context propagation phù hợp; không giữ ThreadLocal scope mở qua toàn bộ reactive pipeline.
- Kiểm tra trace parent và log correlation ở callback chạy trên thread khác.

Không chuyển Scope từ thread gửi sang thread nhận để đóng ở đó. Truyền context snapshot để thread nhận tự kích hoạt và khôi phục context trong phạm vi task. Nếu dùng Java Agent cùng Spring context propagation, kiểm tra các wrapper không bị lồng chồng không cần thiết.

## Propagation qua HTTP và messaging

Micrometer Tracing phối hợp với propagator để truyền trace context qua ranh giới tiến trình. Với W3C Trace Context, thông tin trace được truyền trong các header như traceparent và có thể kèm tracestate.

Ở phía client, instrumentation inject trace context vào request. Ở phía server, instrumentation extract context trước khi tạo server span. Nhờ vậy, span ở service nhận có thể nối vào trace của service gọi.

Với messaging, cần xác định rõ producer/consumer propagation và quan hệ parent/link phù hợp với mô hình xử lý. Một message có thể được xử lý sau một khoảng thời gian dài hoặc bởi nhiều consumer; không phải mọi tình huống đều nên tạo span con kéo dài từ request gửi message.

Observation và Micrometer Tracing không tự truyền toàn bộ object Java qua mạng. Chỉ các trường được propagator hỗ trợ mới được inject/extract. Không dùng baggage hoặc trace headers để truyền secret hay dữ liệu nghiệp vụ tùy ý.

## Tránh tạo span hoặc metric trùng lặp

Spring Boot Observation, Micrometer Tracing và OpenTelemetry Java Agent có thể cùng hiện diện. Mỗi thành phần có thể instrument một số ranh giới giống nhau:

- Spring MVC/WebFlux server request.
- HTTP client request.
- JDBC hoặc messaging.
- Các thao tác được tạo Observation thủ công.

Nếu Java Agent và Micrometer Tracing cùng tạo span cho cùng HTTP server request, trace có thể có hai span biên mô tả một lần nhận request. Tuy nhiên, một server span kèm service span hoặc database span là cấu trúc hợp lệ. Cần so sánh Span ID, Parent Span ID, Span Kind, instrumentation scope và tên operation trước khi kết luận duplicate.

Các nguyên tắc:

1. Chọn một cơ chế làm chủ auto-instrumentation cho từng framework boundary.
2. Để Observation tùy chỉnh bổ sung span cho thao tác nghiệp vụ riêng.
3. Nếu dùng Java Agent, kiểm tra các instrumentation trùng với Spring Observation và tắt riêng instrumentation không cần thiết theo cấu hình đúng version agent.
4. Dùng một tracing bridge/SDK thống nhất cho Micrometer Tracing nếu muốn cùng pipeline OpenTelemetry.
5. Không tạo MeterRegistry hoặc exporter trùng cho cùng metric stream.
6. Kiểm tra Resource và instrumentation scope để phân biệt các nguồn phát hợp lệ.

Micrometer Observation có thể tạo cả metric và span. Không xem metric timer và span là duplicate chỉ vì chúng có cùng tên thao tác; chúng là hai loại dữ liệu khác nhau phục vụ câu hỏi khác nhau.

## Kiểm thử Observation và Tracing

Nên kiểm thử ở cả cấp Observation lẫn cấp export:

- Observation được tạo với tên đúng.
- Low-cardinality key-values có miền giá trị ổn định.
- High-cardinality key-values không xuất hiện thành metric dimensions.
- Handler cho metrics tạo measurement mong đợi.
- Tracing handler tạo span khi bridge OTel được bật.
- Span có parent đúng khi Observation chạy bên trong request.
- Context được khôi phục sau khi Observation kết thúc.
- Callback bất đồng bộ giữ được trace context khi được cấu hình propagation.
- HTTP client/server inject và extract W3C context đúng.
- Không có hai span cùng mô tả một framework boundary ngoài chủ đích.

Có thể dùng TestObservationRegistry từ bộ test của Micrometer để xác minh vòng đời và key-values của Observation. Dùng SimpleMeterRegistry hoặc registry test phù hợp để kiểm tra metrics. Với tracing, dùng test exporter/SpanProcessor hoặc test integration để kiểm tra Trace ID, Span ID, parent và attributes. Phiên bản test artifact cần tương thích với Micrometer/Spring Boot release đang sử dụng.

## Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Có metric nhưng không có trace | Chưa có tracing handler/bridge hoặc tracing exporter chưa cấu hình | Kiểm tra bridge dependency, Tracer và OTLP tracing endpoint |
| Có trace nhưng thiếu metric Observation | MeterRegistry hoặc metrics handler không được cấu hình | Kiểm tra Actuator, registry và metric exporter |
| Observation tùy chỉnh không xuất hiện | Dùng ObservationRegistry khác registry do Boot quản lý | Inject registry từ Spring và kiểm tra handler |
| HTTP request có hai server span | Java Agent và Spring Observation cùng instrument server boundary | So sánh Span ID, parent, kind và instrumentation scope |
| Span con thành root sau async | Context không được truyền qua executor/callback | Kiểm tra TaskDecorator hoặc context propagation |
| Metric có quá nhiều time series | Đưa ID/path động vào low-cardinality values | Chuyển dữ liệu chi tiết sang high-cardinality span attributes hoặc bỏ |
| Trace không nối giữa hai service | Propagator không inject/extract hoặc client không được instrument | Kiểm tra traceparent ở request và server extraction |
| OTLP không nhận span | Endpoint/protocol sai hoặc exporter không được cấu hình | Đối chiếu endpoint HTTP/gRPC và Collector receiver |
| Một thao tác có nhiều metric gần giống nhau | Observation thủ công và auto instrumentation cùng đo một đại lượng | So sánh metric name, scope, tags và nguồn phát |

## Checklist triển khai trong Spring Boot

- Dùng Spring Boot Actuator và dependency versions được BOM quản lý.
- Chọn một Micrometer Tracing bridge; với OpenTelemetry dùng micrometer-tracing-bridge-otel.
- Cấu hình OTLP exporter và endpoint phù hợp protocol của Collector.
- Cấu hình sampling probability theo mục tiêu lưu lượng và chính sách parent-based.
- Dùng ObservationRegistry do Spring Boot quản lý.
- Dùng Observation cho thao tác cần cả metrics và traces.
- Dùng low-cardinality key-values cho metric dimensions.
- Chỉ thêm high-cardinality values vào span khi có lý do và được phép.
- Tạo ObservationConvention khi cần chuẩn hóa nhiều call site.
- Kiểm tra HTTP server/client observations và W3C propagation.
- Cấu hình context propagation cho executor/reactive boundary.
- Kiểm tra Java Agent có instrument trùng Spring Observation hay không.
- Phân biệt Micrometer MeterRegistry export với OpenTelemetry tracing exporter.
- Kiểm thử metrics, spans, parent relationship, attributes và duplicate.
- Không đưa secret hoặc dữ liệu cá nhân vào Observation keys, baggage hay log.

Spring Observation cung cấp mô hình chung để mô tả hoạt động; Micrometer Tracing chuyển hoạt động đó thành span; OpenTelemetry bridge đưa span vào SDK và OTLP pipeline. Cùng Observation có thể tạo metrics qua MeterRegistry, nhưng hai pipeline có cấu hình và mục đích riêng. Khi dùng đúng ObservationRegistry, phân loại low/high cardinality, truyền Context qua ranh giới bất đồng bộ và chọn một cơ chế sở hữu từng framework boundary, ứng dụng Spring Boot có thể kết hợp metrics và traces mà vẫn giữ dữ liệu nhất quán, dễ kiểm tra.
