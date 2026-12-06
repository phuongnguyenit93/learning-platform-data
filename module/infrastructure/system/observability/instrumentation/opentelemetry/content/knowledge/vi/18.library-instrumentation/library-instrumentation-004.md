# Tên và phiên bản instrumentation scope cho thư viện

Khi một thư viện Java tạo span, metric hoặc log bằng OpenTelemetry API, dữ liệu được gắn với một **instrumentation scope**. Scope cho biết thành phần instrumentation nào đã phát ra telemetry. Hai thông tin nhận diện quan trọng nhất là tên (name) và phiên bản (version). Chúng giúp người vận hành phân biệt telemetry do thư viện nào tạo ra, theo dõi thay đổi giữa các phiên bản instrumentation và tìm nguồn gốc khi nhiều thư viện cùng chạy trong một ứng dụng.

Instrumentation scope không phải danh tính của service và cũng không phải tên của từng span. Một ứng dụng Spring Boot có thể phát telemetry từ HTTP client instrumentation, database instrumentation, thư viện nghiệp vụ và mã ứng dụng tự instrument. Mỗi thành phần nên dùng scope name ổn định, còn scope version nên phản ánh phiên bản của chính thư viện instrumentation đó.

Trong module OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY, bài học tập trung vào cách đặt tên và phiên bản scope cho thư viện Java. Nội dung làm rõ ranh giới giữa Resource, instrumentation scope và span attributes; cách tạo Tracer, Meter và Logger bằng OpenTelemetry API; quy tắc đặt tên/version; và cách kiểm tra scope khi traces, metrics, logs được xuất qua Collector.

## 1. Instrumentation scope mô tả thành phần tạo telemetry

Instrumentation scope là metadata gắn với telemetry để xác định thư viện hoặc thành phần đã tạo ra nó. Khi một thư viện lấy Tracer từ OpenTelemetry API, Tracer được tạo trong một scope có tên và có thể có phiên bản. Span được tạo từ Tracer đó mang thông tin scope tương ứng.

Mô hình khái quát:

~~~mermaid
flowchart TD
    A["OpenTelemetry API"] --> B["Instrumentation scope"]
    B --> C["Name"]
    B --> D["Version"]
    B --> E["Tracer / Meter / Logger"]
    E --> F["Spans"]
    E --> G["Metric data"]
    E --> H["Log records"]
    F --> I["OTLP"]
    G --> I
    H --> I
    I --> J["Collector / Backend"]
~~~

Scope trả lời câu hỏi: “Thành phần instrumentation nào tạo ra telemetry này?”. Nó không trả lời “Service nào đang chạy?” hay “Request nào đang được xử lý?”.

Ví dụ, một service tên `orders-api` có thể sử dụng:

- `com.example.orders.client-instrumentation` để instrument HTTP client nội bộ.
- `com.example.orders.persistence-instrumentation` để instrument thao tác lưu trữ.
- `com.example.orders` cho instrumentation do mã ứng dụng tự tạo.

Các scope khác nhau giúp backend phân loại telemetry theo nguồn phát. Không cần tạo một scope mới cho mỗi request hoặc mỗi span.

## 2. Ba lớp metadata cần phân biệt

Resource, instrumentation scope và span attributes thường xuất hiện cùng nhau trong một trace nhưng có ý nghĩa khác nhau.

| Thành phần | Mô tả | Ví dụ |
|---|---|---|
| Resource | Service/process hoặc entity đang phát telemetry | `service.name=orders-api`, `service.version=5.2.0` |
| Instrumentation scope | Thư viện hoặc component tạo telemetry | `name=com.example.orders.client`, `version=2.1.0` |
| Span attributes | Chi tiết của thao tác cụ thể | `http.request.method=POST`, `server.address=inventory` |

Một service có thể chạy nhiều instrumentation library cùng lúc. Resource của các telemetry đó có thể giống nhau vì chúng cùng được phát từ một service, trong khi instrumentation scope khác nhau vì nguồn tạo telemetry khác nhau.

Ví dụ:

~~~text
Resource:
  service.name = orders-api
  service.version = 5.2.0
  deployment.environment.name = production

Instrumentation scope:
  name = com.example.orders.inventory-client
  version = 2.1.0

Span:
  name = inventory.reserve
  attributes:
    http.request.method = POST
    server.address = inventory.internal
~~~

Không đưa phiên bản của thư viện vào `service.version` nếu đó không phải phiên bản ứng dụng/service. Cũng không đưa service identity vào scope name chỉ để thay thế Resource. Giữ đúng ranh giới giúp backend nhóm dữ liệu nhất quán.

## 3. Quy tắc đặt scope name

Scope name nên nhận diện một instrumentation library hoặc một component có trách nhiệm phát telemetry. Tên cần ổn định giữa các lần chạy, có ý nghĩa với người vận hành và đủ khác biệt để tránh đụng tên với thư viện khác.

### 3.1 Dùng tên có namespace rõ ràng

Trong Java, có thể dùng package-style name hoặc reverse-DNS-style name thuộc quyền kiểm soát của tổ chức:

~~~text
com.example.orders.instrumentation
com.example.orders.http-client
io.acme.inventory.jdbc
com.example.platform.messaging
~~~

Tên có namespace giúp tránh xung đột với thư viện bên thứ ba. Nếu thư viện được phát hành như artifact độc lập, scope name nên gắn với danh tính của artifact hoặc package instrumentation chính.

Một tên phù hợp thường có các đặc điểm:

- Ổn định qua các bản phát hành.
- Không chứa dữ liệu runtime như request ID, tenant ID hoặc hostname.
- Không thay đổi theo môi trường dev/staging/production.
- Không dùng tên class hoặc method riêng lẻ làm scope cho từng thao tác.
- Không trùng với scope của một instrumentation library khác trong cùng hệ thống.

### 3.2 Scope name không phải span name

Scope name nhận diện nguồn tạo telemetry; span name mô tả operation đang thực hiện.

| Scope name | Span name |
|---|---|
| `com.example.orders.instrumentation` | `orders.validate` |
| `com.example.orders.http-client` | `HTTP POST` hoặc operation theo semantic conventions |
| `io.acme.inventory.jdbc` | `SELECT inventory` |

Một Tracer có thể tạo nhiều span với các span name khác nhau. Không tạo Tracer mới cho từng span chỉ để đổi tên operation.

### 3.3 Không đặt tên scope theo deployment instance

Các tên sau không phù hợp làm scope name:

~~~text
orders-api-pod-7f9c8d
orders-api-prod
orders-api-request-8c2a
com.example.orders.instrumentation.user-123
~~~

Pod, environment và request là thông tin runtime. Chúng thuộc Resource hoặc attributes nếu có ý nghĩa và cardinality phù hợp. Nếu đưa chúng vào scope name, backend sẽ xuất hiện rất nhiều scope gần giống nhau và khó tổng hợp dữ liệu.

## 4. Quy tắc đặt scope version

Scope version mô tả phiên bản của instrumentation library phát ra telemetry. Nó giúp xác định telemetry được tạo bởi bản instrumentation nào, đặc biệt khi một ứng dụng có nhiều thư viện hoặc nhiều phiên bản cùng tồn tại.

Ví dụ:

~~~text
Scope:
  name = com.example.orders.http-client
  version = 2.4.1
~~~

Nếu thư viện được quản lý theo semantic versioning, có thể dùng phiên bản phát hành của artifact như `2.4.1`. Quan trọng là version phải phản ánh đúng thành phần tạo telemetry, không phải phiên bản service đang triển khai.

### 4.1 Scope version khác service.version

Giả sử service `orders-api` phiên bản `5.2.0` sử dụng instrumentation library phiên bản `2.4.1`:

~~~text
Resource:
  service.name = orders-api
  service.version = 5.2.0

Instrumentation scope:
  name = com.example.orders.http-client
  version = 2.4.1
~~~

Nếu service được nâng lên `5.3.0` nhưng instrumentation library không thay đổi, Resource version thay đổi còn scope version giữ nguyên. Nếu instrumentation library được nâng lên `2.5.0`, scope version thay đổi ngay cả khi service version không đổi.

Không sao chép service.version vào mọi instrumentation scope. Làm vậy sẽ khiến backend hiểu nhầm phiên bản ứng dụng là phiên bản thư viện tạo telemetry.

### 4.2 Khi không biết phiên bản

Nếu thư viện không có version đáng tin cậy, có thể dùng API overload chỉ truyền scope name để SDK ghi nhận version không xác định theo quy ước của nó. Không tự gán `latest`, `unknown-build` hoặc một giá trị ngẫu nhiên chỉ để trường version không rỗng.

Nếu có build metadata như commit SHA, chỉ dùng nó làm version khi tổ chức đã xác định rõ quy ước và có thể giải thích giá trị đó. Không dùng version thay cho trace ID, build ID hay deployment ID.

### 4.3 Version phải ổn định trong một bản phát hành

Không lấy version từ timestamp khởi động hoặc thời điểm request. Scope version nên ổn định cho tất cả telemetry do cùng bản instrumentation phát ra. Nếu version thay đổi liên tục theo request, dữ liệu bị chia thành nhiều scope và rất khó so sánh.

## 5. Tạo Tracer với scope name và version

OpenTelemetry API cho phép lấy Tracer bằng tên và phiên bản instrumentation scope:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Tracer;

public final class OrdersInstrumentation {
    private static final String SCOPE_NAME =
        "com.example.orders.instrumentation";

    private static final String SCOPE_VERSION = "2.4.1";

    private final Tracer tracer;

    public OrdersInstrumentation(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer(
            SCOPE_NAME,
            SCOPE_VERSION
        );
    }
}
~~~

Tên và version được khai báo ổn định ở cấp thư viện. Tracer được tái sử dụng cho các operation mà thư viện instrument.

Ví dụ tạo span:

~~~java
Span span = tracer.spanBuilder("orders.validate")
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    validationService.validate(order);
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
~~~

Span được tạo từ Tracer trên sẽ mang instrumentation scope đã khai báo. Scope metadata được SDK gắn vào telemetry; không cần thêm `instrumentation.scope.name` hoặc `instrumentation.scope.version` thành span attributes thủ công.

### 5.1 Một Tracer cho nhiều operation

Một instrumentation library có thể tạo nhiều span name dưới cùng một Tracer:

~~~java
public void loadOrder(String orderId) {
    Span span = tracer.spanBuilder("orders.load").startSpan();
    // Xử lý span lifecycle.
}

public void validateOrder(Order order) {
    Span span = tracer.spanBuilder("orders.validate").startSpan();
    // Xử lý span lifecycle.
}

public void persistOrder(Order order) {
    Span span = tracer.spanBuilder("orders.persist").startSpan();
    // Xử lý span lifecycle.
}
~~~

Cùng scope cho biết ba operation được phát bởi cùng instrumentation component. Span name vẫn phân biệt chức năng. Trong code thật, nên dùng helper chung để bảo đảm exception, Scope và span.end() được quản lý đúng vòng đời.

## 6. Dùng cùng scope identity cho Meter và Logger

Instrumentation scope không chỉ áp dụng cho traces. OpenTelemetry Metrics và Logs cũng có thông tin scope để nhận diện component phát telemetry.

Ví dụ:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.api.logs.Logger;
import io.opentelemetry.api.trace.Tracer;

public final class OrdersTelemetry {
    private static final String SCOPE_NAME =
        "com.example.orders.instrumentation";
    private static final String SCOPE_VERSION = "2.4.1";

    private final Tracer tracer;
    private final Meter meter;
    private final Logger logger;

    public OrdersTelemetry(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer(
            SCOPE_NAME, SCOPE_VERSION
        );
        this.meter = openTelemetry.getMeter(
            SCOPE_NAME, SCOPE_VERSION
        );
        this.logger = openTelemetry.getLogsBridge().get(
            SCOPE_NAME, SCOPE_VERSION
        );
    }
}
~~~

Sử dụng cùng name/version cho các signal do cùng instrumentation library tạo giúp backend nhận diện nguồn nhất quán. Tuy nhiên, scope identity phải phản ánh đúng thư viện phát record. Nếu một component riêng biệt có vòng đời phát hành độc lập, nó có thể cần scope name/version riêng.

### 6.1 Tránh nhầm Logger scope với logging framework

Scope của OpenTelemetry Logger nhận diện instrumentation library phát LogRecord qua Logs API. Nó không nhất thiết giống logger name của SLF4J, Logback hoặc Log4j. Logging framework có thể có logger name theo class, package hoặc category; OpenTelemetry scope là metadata riêng.

Nếu dùng appender/bridge chuyển log framework sang OpenTelemetry, hãy kiểm tra integration đang gán scope nào. Không giả định logger name của framework tự động trở thành instrumentation scope name.

## 7. Thư viện nên nhận OpenTelemetry API, không sở hữu SDK

Một instrumentation library có trách nhiệm tạo telemetry cho hoạt động mà nó hiểu. Nó thường nên phụ thuộc vào OpenTelemetry API và nhận một `OpenTelemetry` instance từ ứng dụng hoặc framework.

Không nên tự tạo `SdkTracerProvider`, `SdkMeterProvider`, `SdkLoggerProvider`, exporter hoặc global SDK bên trong thư viện dùng chung. Những thành phần này thuộc quyền cấu hình của ứng dụng chủ, nơi quyết định Resource, sampling, exporter, endpoint và lifecycle.

Ví dụ constructor injection:

~~~java
public final class InventoryClientInstrumentation {
    private final Tracer tracer;

    public InventoryClientInstrumentation(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer(
            "com.example.inventory.client",
            "1.8.0"
        );
    }
}
~~~

Cách này giúp ứng dụng kiểm soát SDK và có thể dùng cùng provider cho nhiều thư viện. Nếu thư viện tự tạo SDK riêng, telemetry có thể đi đến exporter khác, dùng Resource khác hoặc không chia sẻ Context với trace hiện tại.

### 7.1 Không tự đăng ký GlobalOpenTelemetry

Một thư viện không nên gọi `GlobalOpenTelemetry.set(...)` để thay SDK toàn cục của ứng dụng. Việc đăng ký global thuộc trách nhiệm bootstrap của application hoặc agent. Thay đổi global instance có thể xung đột với Java agent, Spring Boot starter hoặc một integration khác.

Nếu API của thư viện cần một instance, hãy nhận qua constructor/factory. Nếu thư viện được thiết kế cho môi trường có global accessor, hãy dùng theo hợp đồng rõ ràng và không tự thay đổi global state.

## 8. Một scope hay nhiều scope?

Chọn scope theo ranh giới thành phần tạo telemetry và vòng đời phát hành.

| Tình huống | Cách chọn |
|---|---|
| Một thư viện phát cả spans, metrics và logs | Dùng cùng scope name/version cho các signal do thư viện đó phát |
| Một thư viện có nhiều class cùng instrumentation | Dùng chung scope; phân biệt operation bằng span name và attributes |
| Hai thư viện độc lập trong cùng service | Mỗi thư viện có scope riêng |
| Một thư viện có module instrumentation phát hành độc lập | Có thể dùng scope riêng cho từng module |
| Nhiều bản instrumentation cùng tồn tại | Giữ version tương ứng với từng bản thực sự phát telemetry |
| Chỉ khác service environment | Giữ scope name/version; mô tả environment trong Resource |

Không tạo scope theo từng class nếu các class chỉ là phần triển khai nội bộ của cùng một instrumentation library. Cũng không gộp nhiều thư viện độc lập vào một scope chỉ vì chúng cùng thuộc một service.

### 8.1 Scope name không phải hierarchy bắt buộc

Tên scope có thể dùng package-style prefix để dễ nhận biết, nhưng backend không nhất thiết diễn giải dấu chấm thành cấu trúc cha-con. Không dựa vào việc đặt tên như `com.example.orders.http` và `com.example.orders.db` để kỳ vọng backend tự tổng hợp chúng thành scope cha `com.example.orders`.

Nếu cần nhóm telemetry theo service, dùng Resource. Nếu cần nhóm theo operation, dùng span name hoặc attributes. Scope name chỉ nhận diện nguồn instrumentation.

## 9. Semantic conventions và schema URL

Scope name/version cho biết thư viện nào tạo telemetry. Semantic conventions xác định tên và ý nghĩa của attributes, span names và metric names để các hệ thống khác nhau có thể hiểu dữ liệu nhất quán.

Ví dụ, thư viện HTTP client nên tuân theo HTTP semantic conventions thay vì tự đặt các key tùy ý cho method, status code hoặc server address. Scope identity không thay thế semantic conventions.

Một instrumentation scope có thể gắn schema URL khi telemetry sử dụng một schema đã được xác định. Schema URL giúp backend hoặc thành phần chuyển đổi biết quy ước schema nào được áp dụng. Không dùng scope version thay cho schema URL: version của thư viện và version của semantic schema là hai khái niệm khác nhau.

~~~text
Instrumentation scope:
  name = com.example.orders.http-client
  version = 2.4.1
  schema_url = https://opentelemetry.io/schemas/...
~~~

Chỉ khai báo schema URL khi instrumentation thực sự tuân theo schema tương ứng và API/SDK đang dùng hỗ trợ khai báo trường đó. Không tự dựng URL hoặc dùng schema URL làm version của artifact.

## 10. Kiểm tra scope trong telemetry đã xuất

Sau khi ứng dụng phát telemetry, có thể kiểm tra instrumentation scope trong backend hoặc dữ liệu OTLP đã nhận.

Một trace span thường có metadata scope tương tự:

~~~text
Resource:
  service.name = orders-api
  service.version = 5.2.0

Scope:
  name = com.example.orders.http-client
  version = 2.4.1

Span:
  name = HTTP POST
  trace_id = ...
  span_id = ...
~~~

Khi scope name/version không như mong đợi, kiểm tra nơi tạo Tracer/Meter/Logger. Nếu thư viện tạo Tracer bằng overload chỉ có name, SDK có thể ghi version rỗng. Nếu mỗi module tạo Tracer bằng tên khác nhau, backend sẽ hiển thị nhiều scope.

### 10.1 Kiểm thử bằng SDK in-memory

Có thể dùng SDK testing artifact và InMemorySpanExporter để xác minh span được tạo đúng. Với SDK version có API InstrumentationScopeInfo, kiểm tra scope trên SpanData:

~~~java
import io.opentelemetry.sdk.common.InstrumentationScopeInfo;

SpanData spanData = inMemoryExporter.getFinishedSpanItems().get(0);

InstrumentationScopeInfo scopeInfo =
    spanData.getInstrumentationScopeInfo();

assertThat(scopeInfo.getName())
    .isEqualTo("com.example.orders.instrumentation");

assertThat(scopeInfo.getVersion())
    .isEqualTo("2.4.1");
~~~

Ví dụ minh họa phần assertion; test cần cấu hình SdkTracerProvider với SimpleSpanProcessor và InMemorySpanExporter, tạo span qua Tracer có scope đã khai báo, rồi kết thúc span trước khi đọc exporter. API test artifact cần đồng bộ phiên bản với OpenTelemetry SDK đang dùng.

### 10.2 Kiểm tra đồng nhất giữa các signal

Nếu cùng một thư viện phát traces, metrics và logs, hãy kiểm tra cả ba signal có scope identity phù hợp. Không chỉ xác minh span vì metric stream và log record có scope metadata riêng.

Có thể kiểm tra tại Collector debug exporter trong môi trường phát triển hoặc truy vấn metadata ở backend. Trong production, tránh bật debug export toàn bộ payload ở mức gây lộ dữ liệu hoặc tạo tải lớn.

## 11. Tương tác với Java agent và instrumentation khác

Một ứng dụng có thể đồng thời dùng Java agent và instrumentation thủ công. Agent có thể tạo span cho HTTP client, database hoặc framework; thư viện nội bộ có thể tạo span nghiệp vụ riêng. Mỗi nguồn có thể có instrumentation scope khác nhau.

Scope giúp xác định nguồn phát nhưng không tự loại bỏ duplicate instrumentation. Nếu Java agent và thư viện cùng instrument một lời gọi HTTP, có thể xuất hiện hai span bao phủ cùng thao tác. Cần kiểm tra span name, parent-child, scope name và đường instrumentation đang hoạt động.

Ví dụ phân biệt:

~~~text
Scope: io.opentelemetry.javaagent.http
Span: HTTP POST

Scope: com.example.orders.business
Span: orders.submit
~~~

Hai span có thể hợp lệ nếu một span mô tả HTTP client call và span kia mô tả nghiệp vụ submit order. Nhưng nếu cả hai cùng đại diện chính xác một HTTP client operation, cần xem lại instrumentation để tránh trùng lặp.

Không dùng scope name để che giấu hoặc đổi tên nguồn telemetry nhằm làm duplicate biến mất. Hãy xử lý tại cấu hình agent hoặc instrumentation code.

## 12. Những lỗi đặt tên/version thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Backend hiển thị quá nhiều scope | Scope name chứa request, tenant hoặc instance ID | Dùng tên ổn định ở cấp thư viện |
| Scope version luôn rỗng | Lấy Tracer bằng overload chỉ có name hoặc không truyền version | Truyền version artifact nếu biết |
| Scope version bằng service.version | Dùng nhầm phiên bản ứng dụng | Dùng version của instrumentation library |
| Cùng một thư viện xuất nhiều scope gần giống | Mỗi class tự đặt tên scope khác nhau | Thống nhất scope identity ở cấp thư viện |
| Không phân biệt được hai instrumentation library | Dùng chung scope name | Dùng namespace riêng cho mỗi library |
| Scope name thay đổi giữa môi trường | Ghép environment hoặc hostname vào tên | Chuyển environment/instance vào Resource |
| Logs có scope khác traces | Logger được tạo từ provider hoặc integration khác | Kiểm tra OpenTelemetry instance và bridge/appender |
| Thay version không thấy trong backend | Backend chưa nhận telemetry mới hoặc query không hiển thị scope metadata | Kiểm tra payload OTLP và thời điểm rollout |
| Duplicate spans vẫn tồn tại | Nhầm scope metadata với cơ chế chống trùng | Kiểm tra agent, starter và manual instrumentation |

## 13. Quy trình đặt scope cho một thư viện Java

Khi phát triển instrumentation library:

1. Xác định thành phần nào chịu trách nhiệm tạo telemetry.
2. Chọn scope name ổn định, có namespace thuộc quyền kiểm soát của thư viện.
3. Chọn scope version theo phiên bản phát hành của instrumentation artifact.
4. Không dùng service.version, environment hoặc request ID làm scope version/name.
5. Tạo Tracer, Meter và Logger từ cùng OpenTelemetry instance nếu chúng thuộc cùng library.
6. Nhận OpenTelemetry API từ ứng dụng; không tự tạo SDK/exporter/global provider.
7. Dùng span name và semantic attributes để mô tả operation.
8. Nếu schema URL được hỗ trợ và thực sự áp dụng, khai báo đúng schema URL.
9. Kiểm thử scope metadata trên traces, metrics và logs.
10. Kiểm tra coexistence với Java agent hoặc starter để phát hiện instrumentation trùng.
11. Duy trì scope identity ổn định giữa các bản phát hành và cập nhật version khi instrumentation library được nâng cấp.

Instrumentation scope name và version là metadata nhỏ nhưng quan trọng để truy vết nguồn tạo telemetry. Name nhận diện thư viện hoặc component instrumentation; version nhận diện phiên bản của chính component đó. Khi tách chúng khỏi Resource và span attributes, dùng cùng identity cho các signal thuộc cùng thư viện và tránh giá trị động, backend có thể phân loại traces, metrics và logs rõ ràng hơn trong hệ thống Java/Spring Boot.
