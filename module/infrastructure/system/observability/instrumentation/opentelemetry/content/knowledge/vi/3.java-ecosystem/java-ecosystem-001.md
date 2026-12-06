# OpenTelemetry Java và dự án Java instrumentation

## Mục tiêu học tập

Sau bài này, người học có thể:

- Mô tả các lớp API, SDK, exporter và instrumentation trong hệ sinh thái OpenTelemetry Java.
- Phân biệt vai trò của dự án `opentelemetry-java` và `opentelemetry-java-instrumentation`.
- Chọn giữa Java agent, starter của Spring Boot, instrumentation thủ công và thư viện instrumentation có sẵn.
- Thiết kế instrumentation cho traces, metrics và logs; duy trì context khi xử lý bất đồng bộ.
- Quản lý dependency, cấu hình, vòng đời SDK, kiểm thử và vận hành telemetry trong ứng dụng Java.

## Bối cảnh

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`. Module hướng dẫn tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot để thu thập traces, metrics và logs có ngữ cảnh thống nhất. Các nội dung về spans, context propagation, sampling, semantic conventions và Collector được áp dụng trực tiếp trong hệ sinh thái Java.

Java có nhiều framework và thư viện cùng tham gia xử lý một request: Spring MVC hoặc WebFlux tiếp nhận HTTP, client gọi dịch vụ khác, JDBC truy cập cơ sở dữ liệu, messaging chuyển công việc sang worker và logging framework ghi lại sự kiện. Nếu mỗi nhóm tự tạo telemetry theo cách riêng, dữ liệu sẽ khó liên kết và khó duy trì. Hệ sinh thái OpenTelemetry Java cung cấp API chung, SDK, instrumentation có thể tái sử dụng và Java agent để thu thập dữ liệu từ nhiều thư viện phổ biến.

## 1. Bản đồ hệ sinh thái OpenTelemetry Java

OpenTelemetry là một dự án đa ngôn ngữ. Trong Java, cần phân biệt hai nhóm mã nguồn và trách nhiệm chính:

| Dự án | Trọng tâm | Thành phần thường gặp |
|---|---|---|
| `opentelemetry-java` | API và SDK cốt lõi cho ứng dụng Java. | API cho traces, metrics, context và propagation; SDK; exporters; công cụ kiểm thử SDK. |
| `opentelemetry-java-instrumentation` | Instrumentation cho framework và thư viện Java, cùng cơ chế tự động hóa. | Java agent, instrumentation modules, starter/tích hợp framework, instrumentation annotations và extension API. |

Hai dự án phối hợp với nhau. API xác định cách mã Java tạo telemetry; SDK thực thi việc thu thập và xử lý; instrumentation kết nối các API đó với framework/thư viện; exporter chuyển dữ liệu ra ngoài. Java agent có thể gắn instrumentation vào ứng dụng lúc khởi chạy.

Một cách nhìn tổng thể:

```mermaid
flowchart LR
    APP[Ứng dụng Java / Spring Boot]
    AGENT[Java agent và instrumentation modules]
    API[OpenTelemetry API]
    SDK[OpenTelemetry SDK]
    EXPORTER[OTLP exporter]
    COLLECTOR[OpenTelemetry Collector]
    BACKEND[Telemetry backend]
    APP --> AGENT
    APP --> API
    AGENT --> API
    API --> SDK
    SDK --> EXPORTER
    EXPORTER --> COLLECTOR
    COLLECTOR --> BACKEND
```

Sơ đồ thể hiện một luồng điển hình. Khi dùng Java agent, agent cấu hình SDK và instrumentation cho các thư viện được hỗ trợ. Khi ứng dụng tự cấu hình SDK, ứng dụng chịu trách nhiệm khởi tạo và quản lý vòng đời SDK. Cả hai cách đều có thể xuất OTLP đến Collector.

### 1.1. API: hợp đồng mà mã Java sử dụng

OpenTelemetry API cung cấp các điểm truy cập ổn định để mã ứng dụng hoặc thư viện tạo telemetry. Các API chính gồm:

- **Trace API:** tạo tracer, span, event, attribute, status và liên kết giữa các span.
- **Metrics API:** tạo meter, counter, histogram, observable instrument và ghi nhận phép đo.
- **Context API:** lưu và truy xuất context hiện hành, giúp truyền ngữ cảnh qua lời gọi hàm và tác vụ bất đồng bộ.
- **Propagation API:** inject và extract context qua biên giao tiếp như HTTP hoặc messaging.
- **Logs API:** mô hình hóa log record và kết nối log với trace context khi tích hợp logging phù hợp.

API được thiết kế để mã ứng dụng và thư viện không phải phụ thuộc vào một backend cụ thể. Một thư viện Java nên ưu tiên phụ thuộc API khi cần tạo telemetry; thư viện đó không nên tự ý khởi tạo SDK, chọn endpoint hoặc áp đặt exporter cho ứng dụng chủ.

### 1.2. SDK: triển khai việc thu thập và xử lý

SDK cung cấp phần thực thi cho API. Với traces, SDK quản lý tracer provider, span processor, sampler và exporter. Với metrics, SDK quản lý meter provider, metric reader, aggregation và exporter. Với logs, SDK và các tích hợp liên quan quản lý việc xử lý và xuất log record.

SDK cũng quản lý resource, tức thông tin mô tả thực thể phát ra telemetry. Ví dụ, `service.name`, `service.namespace`, `service.version`, `deployment.environment.name` và thông tin runtime giúp phân biệt dữ liệu từ các dịch vụ, phiên bản và môi trường khác nhau.

Khi API không được gắn với một SDK thực thi, ứng dụng có thể nhận implementation no-op. Điều này giúp thư viện instrument sẵn mà không buộc mọi ứng dụng phải bật telemetry. Khi ứng dụng cần xuất dữ liệu, nó phải có SDK hoặc cơ chế tích hợp chịu trách nhiệm cấu hình SDK.

### 1.3. Exporter và Collector

Exporter chuyển dữ liệu từ SDK sang giao thức hoặc đích nhận cụ thể. OTLP là lựa chọn phổ biến để gửi traces, metrics và logs đến OpenTelemetry Collector. Collector tiếp nhận dữ liệu qua receiver, xử lý bằng processor và chuyển tiếp qua exporter đến backend.

Nên giữ cấu hình backend ở tầng triển khai. Nhờ đó, cùng một ứng dụng có thể gửi telemetry đến Collector ở môi trường phát triển, staging hoặc production mà không phải sửa logic nghiệp vụ. Exporter không thay thế Collector; ứng dụng cũng có thể xuất thẳng đến backend nếu kiến trúc cho phép, nhưng Collector thường giúp tập trung chính sách và quản lý luồng dữ liệu.

## 2. Dự án `opentelemetry-java`

### 2.1. Các artifact cốt lõi

Trong ứng dụng Java, các artifact thường được dùng theo vai trò:

| Artifact hoặc nhóm artifact | Vai trò |
|---|---|
| `opentelemetry-api` | API để ứng dụng và thư viện tạo, truy xuất telemetry. |
| `opentelemetry-context` | Context và các cơ chế truyền context ở cấp Java. |
| `opentelemetry-sdk` | Implementation SDK cốt lõi cho traces, metrics và logs. |
| `opentelemetry-exporter-otlp` | Xuất telemetry bằng OTLP; có thể cấu hình transport phù hợp phiên bản. |
| `opentelemetry-sdk-testing` | Công cụ hỗ trợ kiểm thử SDK và thu thập dữ liệu trong test. |
| `opentelemetry-bom` | Quản lý phiên bản đồng bộ cho các artifact OpenTelemetry Java thuộc cùng bộ phát hành. |

Tên artifact cụ thể và các lựa chọn exporter có thể thay đổi theo phiên bản. Hãy dùng BOM cùng một phiên bản tương thích khi dự án sử dụng nhiều artifact, đồng thời kiểm tra hướng dẫn phát hành cho các module ngoài BOM.

### 2.2. Quy tắc phụ thuộc cho ứng dụng và thư viện

Ứng dụng cuối thường có quyền quyết định SDK, exporter, sampler và resource. Thư viện dùng trong ứng dụng nên chỉ yêu cầu API ở mức cần thiết. Cách phân chia này tránh tình trạng một thư viện tự kéo theo SDK hoặc exporter rồi cạnh tranh với cấu hình telemetry do ứng dụng quản lý.

Ví dụ khai báo API trong Maven:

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
    <artifactId>opentelemetry-api</artifactId>
  </dependency>
</dependencies>
```

Đây là ví dụ cho một module cần API. Ứng dụng tự cấu hình SDK sẽ khai báo thêm SDK và exporter phù hợp. Một thư viện dùng API không nên thêm `opentelemetry-sdk` chỉ để có thể tạo span.

Khi nâng cấp, cần kiểm tra dependency tree để phát hiện nhiều phiên bản API/context/SDK cùng tồn tại. Không nên nâng riêng một artifact lên phiên bản khác một cách tùy tiện; các thành phần có thể có yêu cầu tương thích và thay đổi API theo bộ phát hành.

## 3. Dự án `opentelemetry-java-instrumentation`

Dự án Java instrumentation bổ sung cách tích hợp OpenTelemetry vào các thư viện và framework mà ứng dụng Java thường sử dụng. Mục tiêu là giảm mã instrumentation lặp lại và giúp telemetry phản ánh đúng ranh giới kỹ thuật của framework.

Các phần chính gồm:

- **Java agent:** gắn vào JVM khi khởi chạy và tự động instrument các thư viện được hỗ trợ.
- **Instrumentation modules:** từng module tích hợp với một framework hoặc thư viện cụ thể, chẳng hạn HTTP server/client, JDBC hoặc messaging.
- **Spring Boot starter và tích hợp framework:** hỗ trợ cấu hình và tích hợp theo cách phù hợp với hệ sinh thái framework; phạm vi phụ thuộc phiên bản và module.
- **Instrumentation annotations:** annotation như `@WithSpan` và `@SpanAttribute` để đánh dấu một số phương thức hoặc tham số cần instrumentation khi runtime hỗ trợ.
- **Java agent extension API:** cho phép bổ sung hoặc tùy chỉnh một số hành vi của agent theo cơ chế mở rộng được hỗ trợ.

Không phải tất cả instrumentation modules đều có cùng trạng thái ổn định, phạm vi thư viện hoặc cách cấu hình. Trước khi dùng, cần tra cứu danh sách instrumentation và tài liệu của đúng phiên bản Java agent hoặc starter đang triển khai.

### 3.1. Java agent và tự động instrumentation

Java agent được nạp vào JVM thông qua tùy chọn `-javaagent`. Agent có thể can thiệp bytecode tại thời điểm nạp lớp để tạo span hoặc metric quanh các thao tác của thư viện được hỗ trợ. Nhờ vậy, đội ngũ có thể thu thập telemetry cho HTTP server/client, database, messaging và các framework phổ biến mà không phải sửa từng lời gọi trong mã ứng dụng.

Ví dụ khởi chạy ứng dụng Spring Boot:

```bash
export OTEL_SERVICE_NAME=orders-api
export OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=staging
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
export OTEL_TRACES_EXPORTER=otlp
export OTEL_METRICS_EXPORTER=otlp

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

Các biến trên minh họa cách cấu hình tên dịch vụ, resource attributes, endpoint và exporter. Hãy kiểm tra biến môi trường, protocol và giá trị mặc định theo phiên bản agent. Endpoint HTTP nội bộ không mã hóa trong ví dụ chỉ phù hợp cho môi trường thử nghiệm được kiểm soát; production cần TLS, xác thực, quản lý secret và giới hạn mạng phù hợp.

Agent phù hợp khi muốn có độ bao phủ kỹ thuật nhanh và đồng nhất giữa nhiều dịch vụ. Tuy vậy, agent chỉ instrument được các thư viện và phiên bản nằm trong phạm vi hỗ trợ. Nó không tự hiểu toàn bộ nghiệp vụ như “phê duyệt khoản vay” hoặc “xác nhận đơn hàng”. Những ranh giới nghiệp vụ này cần span thủ công hoặc cơ chế instrumentation bổ sung.

### 3.2. Instrumentation modules

Một instrumentation module tích hợp với thư viện cụ thể. Module thường xác định điểm cần quan sát, lấy thông tin từ lời gọi thư viện và chuyển thông tin đó thành span hoặc metric theo quy ước OpenTelemetry.

Ví dụ, instrumentation cho HTTP server có thể tạo server span khi request đến và kết thúc span khi response hoàn tất. Instrumentation cho HTTP client tạo client span quanh lời gọi ra ngoài. Instrumentation cho JDBC có thể tạo span cho thao tác database và bổ sung thuộc tính mô tả hệ quản trị hoặc thao tác truy vấn trong giới hạn phù hợp.

Các module được phát triển để tránh buộc mỗi ứng dụng phải tự viết cùng một đoạn instrumentation. Tuy nhiên, nhóm vận hành vẫn phải kiểm tra phiên bản thư viện, cấu hình bật/tắt, cách đặt tên span, semantic conventions và khả năng tương thích với framework thực tế.

### 3.3. Annotation và instrumentation ở cấp phương thức

Instrumentation annotations giúp đánh dấu phương thức cần tạo span mà không phải viết toàn bộ vòng đời span bằng tay. Ví dụ minh họa:

```java
import io.opentelemetry.instrumentation.annotations.SpanAttribute;
import io.opentelemetry.instrumentation.annotations.WithSpan;

public class OrderService {
    @WithSpan("order.create")
    public Order create(
            @SpanAttribute("app.order.channel") String channel,
            OrderRequest request) {
        return repository.save(map(request, channel));
    }
}
```

Annotation chỉ phát huy tác dụng khi runtime có instrumentation hỗ trợ chúng, ví dụ agent hoặc cơ chế tích hợp tương ứng. Chỉ thêm annotation dependency vào classpath không đồng nghĩa span sẽ tự động được tạo. Cần xác minh phiên bản annotation artifact và cách kích hoạt annotation instrumentation.

Chọn phương thức có ý nghĩa để instrument. Tránh đánh dấu mọi getter, helper hoặc phương thức quá nhỏ vì trace sẽ nhiều span nhưng ít thông tin. Không đưa object request hoặc dữ liệu nhạy cảm vào attributes theo cách tự động; chỉ ghi các trường có giá trị chẩn đoán và được phép thu thập.

### 3.4. Extension cho Java agent

Khi instrumentation mặc định chưa đáp ứng nhu cầu, có thể cân nhắc extension theo API mà Java agent cung cấp. Extension có thể bổ sung instrumentation hoặc tùy chỉnh một số cấu hình tự động, chẳng hạn resource, sampler, propagator hay exporter trong phạm vi extension API hỗ trợ.

Extension cần được đóng gói và nạp theo cơ chế của agent, đồng thời phải tương thích với phiên bản agent mà nó mở rộng. Không nên dùng extension để tạo một SDK thứ hai hoặc khởi tạo exporter song song với cấu hình chính. Hãy kiểm tra tài liệu extension API, ví dụ chính thức và quy trình nâng phiên bản trước khi đưa extension vào production.

## 4. Chọn cách instrument ứng dụng Java/Spring Boot

Không có một phương thức duy nhất phù hợp cho mọi ứng dụng. Các phương thức thường được kết hợp theo trách nhiệm:

| Phương thức | Khi phù hợp | Điểm cần quản lý |
|---|---|---|
| Java agent | Cần tự động instrument nhiều thư viện/framework với ít thay đổi mã nguồn. | Phiên bản agent, phạm vi hỗ trợ, cấu hình runtime, instrumentation trùng lặp và overhead. |
| Spring Boot starter hoặc autoconfiguration | Muốn cấu hình SDK và tích hợp theo quy ước Spring Boot. | Tương thích Spring Boot, dependency, lifecycle và xung đột với agent hoặc Micrometer. |
| OpenTelemetry API thủ công | Cần mô tả nghiệp vụ, metric riêng hoặc kiểm soát chính xác ranh giới span. | Quy ước attributes, context, kết thúc span và bảo trì mã instrumentation. |
| Instrumentation library có sẵn | Ứng dụng dùng thư viện đã được hỗ trợ và muốn dùng cách tích hợp chuẩn hóa. | Phiên bản thư viện, trạng thái module và semantic conventions. |
| Java agent extension | Cần bổ sung hoặc điều chỉnh hành vi agent theo nhu cầu nền tảng. | Tương thích extension API, kiểm thử nâng cấp và quyền sở hữu mã extension. |

Một ứng dụng Spring Boot có thể dùng agent để instrument HTTP, JDBC và messaging; dùng API thủ công cho thao tác nghiệp vụ; dùng Collector để nhận OTLP. Nếu ứng dụng đã dùng Micrometer/Actuator, cần xác định rõ đường xuất metrics và tránh tạo hai bản đo giống nhau qua nhiều bridge.

### 4.1. API thủ công cho traces

Ví dụ tạo span cho một thao tác nghiệp vụ:

```java
Span span = tracer.spanBuilder("order.create").startSpan();
try (Scope scope = span.makeCurrent()) {
    span.setAttribute("app.order.channel", channel);
    Order saved = repository.save(order);
    span.addEvent("order.persisted");
    return saved;
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
```

Ví dụ giả định `tracer` đã được cung cấp từ OpenTelemetry API và các kiểu `Span`, `Scope`, `StatusCode` đã được import. `Scope` được đóng khi thoát khối `try`; span được kết thúc trong `finally`, kể cả khi thao tác phát sinh lỗi.

Tên span nên mô tả thao tác ổn định như `order.create`. Không nối order ID hoặc user ID vào tên span. Dùng attributes có ý nghĩa và cardinality hợp lý; tránh ghi token, nội dung request hoặc dữ liệu cá nhân nếu chưa có chính sách cho phép.

### 4.2. API thủ công cho metrics

Metrics bổ sung phép đo tổng hợp mà traces không thay thế được. Ví dụ một counter đếm số đơn hàng tạo thành công theo kênh:

```java
LongCounter ordersCreated = meter.counterBuilder("app.orders.created")
    .setDescription("Number of successfully created orders")
    .setUnit("{order}")
    .build();

ordersCreated.add(1, Attributes.of(
    AttributeKey.stringKey("app.order.channel"), channel));
```

Đây là ví dụ API; `meter` được lấy từ OpenTelemetry Meter API. Attribute `channel` chỉ phù hợp nếu có tập giá trị hữu hạn, được kiểm soát. Không dùng order ID làm dimension vì mỗi giá trị có thể tạo một chuỗi thời gian riêng.

Với latency, histogram phù hợp để ghi phân bố thời gian thay vì chỉ ghi một giá trị trung bình. Đơn vị, tên metric, ranh giới bucket và dimensions cần thống nhất với semantic conventions và nhu cầu truy vấn của backend.

### 4.3. Logs và tương quan với traces

Ứng dụng Java thường dùng SLF4J với Logback hoặc Log4j. OpenTelemetry có Logs API và các cơ chế tích hợp để chuyển log record vào pipeline telemetry. Trong nhiều hệ thống, log vẫn được ghi ra stdout hoặc tệp rồi được nền tảng/Collector thu gom. Cả hai hướng đều có thể dùng được nếu có schema, resource identity và chính sách xử lý rõ ràng.

Khi log được phát trong một span đang hoạt động, trace ID và span ID giúp người vận hành chuyển từ trace sang log liên quan. Cơ chế gắn context vào MDC hoặc appender phụ thuộc logging framework, agent và phiên bản tích hợp. Cần kiểm tra dữ liệu thực tế ở backend; không giả định rằng bật agent tự động biến mọi dòng log thành OTel Log Record.

Nếu cùng một log được gửi qua OTel appender và đồng thời thu gom stdout, có thể xuất hiện bản ghi trùng. Hãy chọn một đường chính hoặc cấu hình lọc có chủ đích. Luôn áp dụng redaction, phân quyền truy cập và retention phù hợp.

## 5. Context propagation trong môi trường Java

Một trace chỉ liên kết được các dịch vụ khi context được truyền qua những ranh giới giao tiếp. Trong Java, context thường được gắn với luồng thực thi hiện hành. Khi chuyển sang executor, callback hoặc tác vụ bất đồng bộ, context có thể bị mất nếu không được truyền theo.

### 5.1. Context trong lời gọi đồng bộ

Khi một span được đặt làm current span bằng `makeCurrent()`, các lời gọi instrumented bên trong có thể lấy context hiện hành để tạo span con. Khi scope kết thúc, context trước đó được khôi phục. Luôn đóng scope bằng try-with-resources để tránh rò rỉ context giữa các request hoặc thread.

### 5.2. Context qua executor và tác vụ bất đồng bộ

Khi submit tác vụ, cần capture context tại thời điểm submit và khôi phục nó khi tác vụ chạy. API Context hỗ trợ bọc Runnable hoặc Callable; một số instrumentation cũng tự động xử lý các executor và framework bất đồng bộ phổ biến.

Ví dụ minh họa:

```java
Context parentContext = Context.current();
executor.execute(parentContext.wrap(() -> {
    Span span = tracer.spanBuilder("order.calculate").startSpan();
    try (Scope scope = span.makeCurrent()) {
        calculateOrder();
    } finally {
        span.end();
    }
}));
```

Ví dụ thể hiện việc capture context trước khi submit. Với framework có instrumentation tự động, cần kiểm tra xem agent đã propagation cho executor đó chưa để tránh bọc lặp hoặc tạo quan hệ span sai.

### 5.3. Propagation qua HTTP và messaging

Khi gửi HTTP hoặc message, propagator inject trace context vào carrier; phía nhận extract context để tạo span tiếp nối. W3C Trace Context thường được dùng để truyền trace ID, parent span ID và trace flags. Baggage có thể truyền một số thuộc tính ngữ cảnh giữa dịch vụ, nhưng cần giới hạn kích thước, dữ liệu nhạy cảm và quyền tin cậy.

Với messaging, cần xác định mô hình quan hệ span phù hợp. Một message được xử lý sau thời gian chờ có thể tạo span consumer liên kết với context đã inject. Với batch gồm nhiều message, links đôi khi phù hợp hơn một quan hệ cha-con đơn giản. Instrumentation của messaging framework có thể cung cấp cách xử lý mặc định; hãy kiểm tra semantics trước khi bổ sung custom span.

## 6. Semantic conventions và resource trong Java

Semantic conventions cung cấp tên và ý nghĩa thống nhất cho attributes, span, metric và resource. Dùng quy ước giúp truy vấn và dashboard hoạt động nhất quán giữa các dịch vụ. Với HTTP, database, messaging và runtime, nên ưu tiên semantic conventions tương ứng thay vì tự đặt tên tùy ý.

Resource mô tả thực thể phát telemetry; ví dụ:

| Attribute | Ví dụ | Ý nghĩa |
|---|---|---|
| `service.name` | `orders-api` | Tên dịch vụ ổn định. |
| `service.namespace` | `commerce` | Nhóm hoặc miền chứa dịch vụ. |
| `service.version` | `2.4.1` | Phiên bản ứng dụng đang chạy. |
| `deployment.environment.name` | `production` | Môi trường triển khai. |
| `service.instance.id` | ID instance do nền tảng quản lý | Phân biệt instance khi cần điều tra. |

Các giá trị resource nên được cấu hình tập trung qua agent, starter hoặc SDK. Không đưa dữ liệu thay đổi theo từng request vào resource vì resource được dùng chung cho dữ liệu phát ra từ một thực thể trong phạm vi SDK/resource đó.

Semantic conventions có thể thay đổi theo phiên bản và trạng thái ổn định của từng nhóm quy ước. Khi nâng phiên bản instrumentation, cần xem thay đổi tên attribute, metric hoặc span và điều chỉnh dashboard, cảnh báo, truy vấn tương ứng.

## 7. Cấu hình SDK và vòng đời trong ứng dụng

Khi tự quản lý SDK, ứng dụng chịu trách nhiệm khởi tạo provider, sampler, processor, reader và exporter. Một cấu hình trace thường gồm:

1. Resource mô tả service và môi trường.
2. Sampler quyết định trace nào được ghi nhận.
3. Span processor nhận span đã kết thúc và chuyển đến exporter.
4. Exporter gửi dữ liệu, thường qua OTLP đến Collector.
5. Shutdown/flush khi ứng dụng dừng để giảm nguy cơ mất telemetry còn trong batch.

Không nên khởi tạo một SDK mới ở mỗi request. SDK thường được cấu hình một lần trong lifecycle của ứng dụng và được chia sẻ thông qua dependency injection hoặc cơ chế quản lý phù hợp. Nếu dùng GlobalOpenTelemetry, cần thống nhất một nơi sở hữu việc cấu hình và tránh nhiều thành phần cùng gọi setGlobal.

Khi ứng dụng dừng, cần flush dữ liệu đang chờ và shutdown provider/exporter theo đúng lifecycle. Trong Spring Boot, có thể dùng lifecycle bean hoặc hook dừng ứng dụng để thực hiện việc này. Tránh đóng provider quá sớm khi các request hoặc background task vẫn còn hoạt động.

Nếu dùng Java agent, agent thường đảm nhiệm cấu hình SDK và lifecycle tự động. Không tạo một SDK riêng trong ứng dụng chỉ để có exporter khác nếu chưa có thiết kế rõ ràng; việc có hai SDK có thể tạo trace tách rời, metric trùng hoặc hai luồng cấu hình khó vận hành.

## 8. Kiểm thử instrumentation Java

Instrumentation là một phần của hành vi ứng dụng, vì vậy cần kiểm tra cả việc tạo dữ liệu lẫn nội dung dữ liệu.

### 8.1. Unit test cho instrumentation thủ công

Có thể dùng công cụ trong `opentelemetry-sdk-testing`, chẳng hạn in-memory exporter, để thu span trong test và xác minh:

- Span được tạo với tên và kind đúng.
- Attribute, event và status phản ánh kết quả thao tác.
- Span kết thúc khi thành công và khi có exception.
- Quan hệ parent/child và context được duy trì đúng.
- Dữ liệu nhạy cảm hoặc trường cardinality cao không bị xuất ngoài ý muốn.

### 8.2. Integration test cho agent và framework

Với Java agent, cần kiểm thử ứng dụng thật trong JVM có gắn agent. Xác minh instrumentation của HTTP server/client, database hoặc messaging mà ứng dụng đang dùng tạo span phù hợp. Kiểm tra phiên bản thư viện trong test phải tương ứng với phiên bản chạy production.

Không chỉ kiểm tra rằng backend nhận được một span. Hãy xác minh span có đúng service/resource, parent, status, attributes và thời gian; trace có nối qua biên dịch vụ; metric không bị nhân đôi; log có trace context khi thiết kế yêu cầu.

### 8.3. Kiểm thử nâng cấp

Khi nâng Java agent, SDK hoặc instrumentation library, nên chạy lại integration test và so sánh dữ liệu telemetry. Thay đổi có thể ảnh hưởng tên span, semantic conventions, thuộc tính, sampling hoặc tương thích thư viện. Dependency tree và ma trận phiên bản giúp phát hiện xung đột trước khi triển khai rộng.

## 9. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không có span từ Java agent | Agent không được nạp, instrumentation bị tắt hoặc thư viện chưa được hỗ trợ. | Kiểm tra tham số `-javaagent`, log khởi động agent, phiên bản framework và cấu hình instrumentation. |
| Có span nhưng trace bị chia đoạn | Context không được propagation qua HTTP, messaging hoặc executor. | Kiểm tra header W3C, extract/inject, context ở callback và quan hệ parent. |
| Span trùng lặp | Agent và instrumentation thủ công/starter cùng instrument một thao tác. | Xem tên, kind và parent của span; tắt một instrumentation có chủ đích. |
| Metric xuất hai lần | Micrometer bridge, agent và SDK cùng tạo hoặc export phép đo tương tự. | Kiểm tra đường thu thập, tên metric, resource và cấu hình exporter. |
| Log không liên kết trace | Logging integration chưa gắn trace context hoặc log được phát ngoài context. | Kiểm tra MDC/appender, thời điểm log và trace ID/span ID ở backend. |
| Mất dữ liệu khi shutdown | Batch chưa flush hoặc provider bị đóng không đúng lifecycle. | Kiểm tra shutdown hook, force flush, timeout và log lỗi exporter. |
| Tải hoặc chi phí tăng | Sampling, cardinality hoặc volume log quá cao. | Kiểm tra span rate, metric dimensions, log volume, queue và chính sách retention. |

## 10. Quy trình đưa OpenTelemetry vào một dịch vụ Spring Boot

Một lộ trình thực hành có thể triển khai theo các bước:

1. **Khảo sát ứng dụng.** Liệt kê phiên bản Java, Spring Boot, web stack, database driver, HTTP client, messaging và logging framework.
2. **Chọn cách instrument.** Xác định phần nào dùng Java agent, phần nào dùng starter/SDK và nghiệp vụ nào cần API thủ công.
3. **Chuẩn hóa dependency.** Dùng BOM phù hợp, kiểm tra dependency tree và tránh kéo nhiều phiên bản API/SDK.
4. **Cấu hình resource và exporter.** Đặt `service.name`, version, environment; gửi OTLP đến Collector qua kết nối bảo mật.
5. **Kiểm tra ba signal.** Xác minh traces, metrics và logs có resource/context phù hợp; quyết định đường logs và metrics rõ ràng.
6. **Kiểm tra propagation.** Thử request đi qua HTTP, executor và messaging; xác nhận trace không bị đứt đoạn.
7. **Đặt giới hạn vận hành.** Cấu hình sampling, cardinality, batch, timeout, retry, redaction và retention.
8. **Kiểm thử và triển khai có kiểm soát.** Chạy integration test, quan sát overhead, lỗi export và dữ liệu thực tế trước khi mở rộng sang các dịch vụ khác.

Ví dụ kiến trúc cho một dịch vụ:

```mermaid
flowchart TD
    CLIENT[HTTP client]
    APP[Spring Boot service]
    DB[(Database)]
    MQ[(Message broker)]
    AGENT[OpenTelemetry Java agent]
    MANUAL[Business spans and metrics]
    COLLECTOR[OTel Collector]
    STORE[Traces / Metrics / Logs backend]
    CLIENT --> APP
    APP --> DB
    APP --> MQ
    AGENT -. instruments .-> APP
    MANUAL -. adds context .-> APP
    APP --> COLLECTOR
    COLLECTOR --> STORE
```

Agent quan sát các thư viện được hỗ trợ; instrumentation thủ công bổ sung ngữ nghĩa nghiệp vụ. Ứng dụng xuất telemetry đến Collector, nơi áp dụng chính sách và chuyển tiếp đến backend.

## 11. Những nhầm lẫn cần tránh

- **API và SDK là một.** API là hợp đồng để tạo telemetry; SDK là implementation chịu trách nhiệm xử lý và xuất dữ liệu.
- **Chỉ cần Java agent là đã quan sát được mọi nghiệp vụ.** Agent hỗ trợ các thư viện đã instrument; nghiệp vụ riêng vẫn cần instrumentation bổ sung.
- **Thư viện Java nên tự tạo SDK và exporter.** Thư viện nên dùng API; ứng dụng chủ quản lý SDK và cấu hình export.
- **Thêm `@WithSpan` là chắc chắn có span.** Annotation cần runtime instrumentation tương ứng.
- **Mọi tác vụ bất đồng bộ tự giữ context.** Context có thể mất khi chuyển thread hoặc executor nếu không có instrumentation hoặc propagation phù hợp.
- **Spring Boot Actuator và OpenTelemetry metrics luôn có thể bật song song mà không ảnh hưởng.** Cần xác định bridge và nguồn export để tránh số liệu trùng hoặc khác semantics.
- **Collector sửa được instrumentation thiếu.** Collector xử lý dữ liệu đã nhận; nó không tự suy ra span nghiệp vụ hoặc context chưa được tạo.

## 12. Checklist tự đánh giá

- [ ] Tôi phân biệt được API, SDK, exporter, instrumentation library và Collector.
- [ ] Tôi biết vai trò của `opentelemetry-java` và `opentelemetry-java-instrumentation`.
- [ ] Tôi chọn được Java agent, starter hoặc API thủ công theo yêu cầu của dịch vụ.
- [ ] Dependency OpenTelemetry được quản lý phiên bản nhất quán; thư viện chỉ phụ thuộc API khi phù hợp.
- [ ] Resource và semantic conventions được cấu hình nhất quán.
- [ ] Span thủ công có tên, attributes, status và lifecycle đúng.
- [ ] Context được truyền qua HTTP, executor và messaging quan trọng.
- [ ] Metrics có dimensions giới hạn; logs có trace context khi phù hợp.
- [ ] SDK/provider được flush và shutdown đúng lifecycle.
- [ ] Integration test xác minh dữ liệu thực tế và kiểm soát instrumentation trùng lặp.

## Kết luận

Hệ sinh thái OpenTelemetry Java kết hợp API/SDK cốt lõi với dự án Java instrumentation để hỗ trợ nhiều cách thu thập telemetry. Java agent đem lại instrumentation tự động cho thư viện được hỗ trợ; starter và autoconfiguration tích hợp theo framework; API thủ công bổ sung ngữ nghĩa nghiệp vụ; Collector xử lý và định tuyến dữ liệu. Chất lượng triển khai phụ thuộc vào việc chọn đúng thành phần, quản lý phiên bản và lifecycle, truyền context qua các ranh giới thực thi, áp dụng semantic conventions và kiểm thử dữ liệu thực tế. Khi các trách nhiệm này được xác định rõ, ứng dụng Java/Spring Boot có thể cung cấp traces, metrics và logs nhất quán để chẩn đoán luồng yêu cầu xuyên dịch vụ.
