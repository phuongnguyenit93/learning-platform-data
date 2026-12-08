# Tránh span trùng khi kết hợp agent, thư viện và tích hợp framework

Trong ứng dụng Java, trace có thể được tạo tự động bởi OpenTelemetry Java agent, bởi thư viện tích hợp framework như Spring Boot starter, bởi bridge từ Micrometer Tracing hoặc bởi mã instrumentation viết thủ công. Mỗi cơ chế đều có ích khi được chọn đúng phạm vi. Nếu nhiều cơ chế cùng instrument một điểm vào hoặc một lời gọi, Jaeger có thể hiển thị các span chồng lấn, khiến một request trông như đã được xử lý nhiều lần và làm sai lệch phân tích thời gian.

Jaeger v2 tiếp nhận trace qua OpenTelemetry/OTLP và lưu trữ, truy vấn span. Jaeger không tự tạo ra span trùng; phần lớn trường hợp bắt nguồn từ cách ứng dụng Java khởi tạo SDK, cài instrumentation hoặc cấu hình nhiều đường export. Để có trace rõ ràng, cần xác định một chủ thể chịu trách nhiệm instrument cho từng ranh giới kỹ thuật, phân biệt span tự động với span nghiệp vụ, và kiểm tra dữ liệu ở cả phía ứng dụng lẫn Jaeger.

## 1. Các lớp có thể tạo span trong ứng dụng Java

Một ứng dụng Java thường có nhiều lớp instrumentation:

| Cơ chế | Phạm vi thường được instrument | Ví dụ span |
|---|---|---|
| OpenTelemetry Java agent | Servlet, Spring MVC, HTTP client, JDBC, messaging và nhiều thư viện phổ biến | `GET /orders/{id}`, lời gọi HTTP, truy vấn JDBC |
| OpenTelemetry Spring Boot starter hoặc framework integration | Tích hợp SDK và instrumentation phù hợp với Spring Boot/framework | Server request, client request, các thành phần được starter hỗ trợ |
| Micrometer Tracing hoặc bridge tracing | HTTP server/client, messaging và các điểm tích hợp do Micrometer/framework quản lý | Span cho request hoặc lời gọi downstream |
| OpenTelemetry API trong mã ứng dụng | Quy trình nghiệp vụ hoặc thao tác riêng của domain | `order.validate`, `inventory.reserve` |
| Thư viện tracing cũ hoặc bridge OpenTracing | Những điểm tích hợp còn dùng API cũ | Span từ thư viện hoặc instrumentation cũ |

Các lớp này có thể cùng tồn tại, nhưng không nên cùng chịu trách nhiệm cho một thao tác. Ví dụ, Java agent đã tạo server span cho một request Spring MVC; nếu một framework integration khác cũng tạo server span cho chính request đó, trace có thể có hai span gần như giống nhau. Mã nghiệp vụ vẫn có thể tạo span con để mô tả bước xác thực đơn hàng, vì đó là một đơn vị xử lý khác với span HTTP server.

## 2. Span trùng có thể xuất hiện theo những cách nào?

Có hai tình huống cần phân biệt.

**Instrumentation chồng lấn** xảy ra khi hai cơ chế độc lập cùng tạo span cho một thao tác. Ví dụ, agent tạo span `GET /orders/{id}` và instrumentation của framework cũng tạo một server span cho cùng request. Hai span thường có span ID khác nhau, cùng trace ID và có thể lồng nhau theo quan hệ cha con.

**Export trùng lặp** xảy ra khi cùng một span được gửi đến Jaeger qua nhiều đường export hoặc bị gửi lại trong điều kiện retry/queue. Trường hợp này có thể tạo hai bản ghi mang cùng trace ID và span ID, tùy semantics của exporter và storage. Đây không giống việc hai instrumentation tạo ra hai span độc lập.

| Dấu hiệu | Instrumentation chồng lấn | Export trùng lặp |
|---|---|---|
| Span ID | Thường khác nhau | Có thể giống nhau vì cùng một span được gửi hai lần |
| Trace ID | Thường giống nhau | Giống nhau |
| Tên và thời lượng | Thường tương tự hoặc bao phủ nhau | Thường giống hệt vì cùng span |
| Quan hệ cha con | Có thể tạo thêm một tầng span | Không nhất thiết thay đổi cấu trúc span |
| Nơi cần kiểm tra | Java agent, starter, framework, bridge và mã thủ công | SDK provider, span processor, exporter, retry và pipeline |

Không nên kết luận span bị trùng chỉ dựa vào tên. Một request hợp lệ có thể tạo nhiều span cùng tên khi gọi nhiều dependency hoặc khi có nhiều lần thử. Hãy đối chiếu trace ID, span ID, parent span ID, kind, attributes và thời gian.

## 3. Ví dụ về instrumentation chồng lấn

Giả sử một dịch vụ Spring Boot được khởi chạy với OpenTelemetry Java agent. Agent tự động instrument servlet/Spring MVC để tạo server span và JDBC để tạo database client span. Ứng dụng đồng thời thêm một tracing starter khác cũng instrument server request.

Trace có thể xuất hiện như sau:

```text
Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736

orders-api: GET /orders/{id}                 [SERVER, agent]
  orders-api: GET /orders/{id}               [SERVER, framework integration]
    orders-api: order.load                   [INTERNAL, application]
      orders-db: SELECT orders               [CLIENT, JDBC instrumentation]
```

Hai server span đầu có thể đại diện cho cùng một HTTP request. Nếu cả hai được giữ lại, waterfall trong Jaeger có thêm một tầng không phản ánh thêm một lần xử lý độc lập. Trong khi đó, `order.load` là span nghiệp vụ và span JDBC là thao tác downstream; chúng có thể là các span con hợp lệ.

Sơ đồ kỳ vọng khi chỉ có một server instrumentation:

```mermaid
flowchart TD
    A[HTTP request] --> B[Server span: GET /orders/{id}]
    B --> C[Business span: order.load]
    C --> D[JDBC client span]
```

Mục tiêu là giữ một span đại diện cho mỗi ranh giới kỹ thuật, đồng thời bổ sung span nghiệp vụ khi cần biết ứng dụng đang làm gì bên trong request.

## 4. Chọn một chủ thể cho mỗi lớp instrumentation

Trước khi cấu hình, hãy lập bản đồ instrumentation của ứng dụng:

| Lớp | Câu hỏi cần trả lời | Quyết định thường dùng |
|---|---|---|
| SDK/provider | Thành phần nào khởi tạo OpenTelemetry SDK và đăng ký global instance? | Chỉ có một chủ thể sở hữu SDK/global provider |
| HTTP server/framework | Thành phần nào tạo server span? | Chọn agent hoặc framework integration cho mỗi stack |
| HTTP client | Thành phần nào tạo client span? | Chọn một instrumentation cho từng client library |
| JDBC/database | Agent, datasource instrumentation hay mã thủ công đang tạo span? | Tránh instrument cùng một JDBC call hai lần |
| Messaging | Agent, framework hoặc listener wrapper nào tạo producer/consumer span? | Giữ một cơ chế cho mỗi ranh giới publish/consume |
| Nghiệp vụ | Các bước domain nào cần quan sát? | Tạo span thủ công có tên và attributes riêng |
| Export | Có bao nhiêu span processor/exporter gửi cùng trace đến Jaeger? | Một đường export mặc định, hoặc nhiều đường có chủ đích và được kiểm soát |

Một cách triển khai đơn giản là dùng Java agent cho phần lớn thư viện phổ biến và dùng OpenTelemetry API trong ứng dụng cho span nghiệp vụ. Nếu framework starter hoặc Micrometer Tracing đã chịu trách nhiệm instrument một lớp, hãy tắt instrumentation tương ứng ở agent. Với ứng dụng cần kiểm soát chi tiết, có thể dùng SDK/starter và chỉ bật những instrumentation được chọn; không cần cài thêm agent nếu nó tạo ra cùng các span.

Không nhất thiết chỉ được dùng một thư viện trong toàn ứng dụng. Điều cần tránh là hai thư viện cùng instrument một điểm xử lý hoặc cùng cài một global SDK/export path mà không có chủ đích. Mỗi lớp phải có ranh giới sở hữu rõ ràng.

## 5. Cấu hình Java agent để tránh instrument trùng

OpenTelemetry Java agent cho phép bật/tắt instrumentation theo tên. Tên instrumentation phụ thuộc thư viện và phiên bản agent; cần tra đúng tên trong danh sách cấu hình của bản agent đang dùng.

Ví dụ, nếu một framework integration khác đã tạo server span cho Spring MVC, có thể tắt instrumentation Spring MVC của agent:

```bash
java \
  -javaagent:/opt/opentelemetry-javaagent.jar \
  -Dotel.service.name=orders-api \
  -Dotel.exporter.otlp.endpoint=http://jaeger:4317 \
  -Dotel.exporter.otlp.protocol=grpc \
  -Dotel.instrumentation.spring-webmvc.enabled=false \
  -jar orders-api.jar
```

Ví dụ này chỉ tắt instrumentation có tên `spring-webmvc`. Nếu agent còn tạo server span ở một lớp khác như servlet hoặc embedded server, cần kiểm tra trace thực tế và danh sách instrumentation để xác định có chồng lấn hay không. Không nên tắt một instrumentation rộng hơn nếu nó đang cung cấp span cần thiết cho các route khác.

Có thể tắt mặc định rồi bật lại có chọn lọc:

```bash
java \
  -javaagent:/opt/opentelemetry-javaagent.jar \
  -Dotel.instrumentation.common.default-enabled=false \
  -Dotel.instrumentation.jdbc.enabled=true \
  -Dotel.instrumentation.apache-httpclient.enabled=true \
  -Dotel.service.name=orders-api \
  -Dotel.exporter.otlp.endpoint=http://jaeger:4317 \
  -Dotel.exporter.otlp.protocol=grpc \
  -jar orders-api.jar
```

Đây là cách tiếp cận opt-in: chỉ bật những instrumentation cần thiết và đã xác định không bị một lớp khác thay thế. Hãy kiểm tra tên instrumentation chính xác và khả năng cấu hình của phiên bản agent. Tắt instrumentation không xóa span đã được tạo bởi starter hoặc mã thủ công.

## 6. Khi dùng Spring Boot starter hoặc Micrometer Tracing

Spring Boot có thể tích hợp tracing qua Micrometer Tracing và bridge tương ứng; OpenTelemetry cũng cung cấp Spring Boot starter để cấu hình SDK và các tích hợp phù hợp. Khi kết hợp những thành phần này với Java agent, hãy kiểm tra rõ:

- Thành phần nào tạo OpenTelemetry SDK và global tracer provider.
- Thành phần nào instrument inbound HTTP request.
- Thành phần nào instrument RestClient, WebClient, Apache HttpClient hoặc các HTTP client khác.
- Thành phần nào instrument JDBC, messaging và các listener.
- Thành phần nào export span đến OTLP endpoint.

Không nên chỉ dựa vào việc ứng dụng khởi động thành công. Hai hệ thống tracing có thể cùng tạo span nhưng export từ hai provider khác nhau; context propagation giữa chúng có thể không liền mạch hoặc tạo hai trace cho một request.

Ví dụ nguyên tắc cấu hình: nếu chọn Java agent làm chủ thể instrumentation HTTP và JDBC, không bật thêm một framework tracing integration tạo lại cùng span. Nếu chọn Spring Boot/Micrometer làm chủ thể HTTP, hãy tắt instrumentation HTTP tương ứng của agent và xác nhận context được chia sẻ qua OpenTelemetry API/bridge. Tên property cụ thể của starter, Micrometer và agent có thể khác nhau; tra tài liệu đúng phiên bản thay vì dùng một thuộc tính chung cho mọi thành phần.

## 7. Tạo span thủ công mà không lặp span tự động

Span thủ công có giá trị khi mô tả một bước nghiệp vụ mà instrumentation tự động không biết, chẳng hạn kiểm tra tồn kho, tính giá hoặc quyết định áp dụng chính sách. Trước khi tạo span, hãy hỏi liệu thao tác đó đã được instrument tự động chưa. Nếu có, chỉ tạo span mới khi cần biểu diễn một đơn vị công việc con có ý nghĩa riêng.

Ví dụ Java với OpenTelemetry API:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public class OrderService {
    private final Tracer tracer;

    public OrderService() {
        this.tracer = GlobalOpenTelemetry.getTracer("com.example.orders");
    }

    public Order validate(Order order) {
        Span span = tracer.spanBuilder("order.validate")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("order.type", order.type());
            return validateRules(order);
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR);
            throw error;
        } finally {
            span.end();
        }
    }
}
```

Đây là ví dụ minh họa; tracer được lấy một lần khi khởi tạo service, không tạo lại theo từng request. Trong ứng dụng dùng dependency injection, có thể inject `Tracer` từ OpenTelemetry instance đã được cấu hình. `GlobalOpenTelemetry.getTracer` lấy tracer từ global instance do agent hoặc SDK thiết lập; không tự tạo một SDK độc lập trong từng service class.

`makeCurrent()` đặt span hiện tại vào context trong phạm vi `Scope`; các span con được tạo trong phạm vi đó có thể kế thừa parent context. `span.end()` phải được gọi đúng một lần kể cả khi có exception. Tránh tạo thủ công một `SERVER` span khác quanh controller nếu server instrumentation đã có; span nghiệp vụ thường nên là `INTERNAL` và có tên khác với operation HTTP.

## 8. Không tạo hai SDK/global provider hoặc hai đường export ngoài ý muốn

OpenTelemetry API cung cấp một điểm truy cập chung đến tracer. Java agent thường cài đặt SDK và cấu hình exporter trong tiến trình. Nếu ứng dụng đồng thời tự khởi tạo một SDK khác hoặc framework starter cố đăng ký một global provider thứ hai, có thể xảy ra xung đột, cảnh báo global registration, context không thống nhất hoặc dữ liệu đi theo hai pipeline.

Hãy kiểm tra:

- Có bao nhiêu nơi gọi `OpenTelemetrySdk.builder().build()` hoặc đăng ký global instance?
- Có bao nhiêu SpanProcessor được đăng ký và mỗi processor gửi đến exporter nào?
- Có đồng thời cấu hình OTLP exporter và Jaeger exporter cũ gửi đến cùng backend không?
- Có Collector sidecar/gateway và ứng dụng cùng export trực tiếp đến Jaeger khiến dữ liệu bị gửi hai đường không?
- Có bridge OpenTracing/Micrometer được khởi tạo hơn một lần không?

Một SDK có thể có nhiều exporter một cách có chủ đích, ví dụ gửi đến hai backend phục vụ hai mục tiêu khác nhau. Tuy nhiên, nếu hai exporter cùng ghi cùng span vào cùng Jaeger storage, người vận hành có thể thấy dữ liệu lặp. Hãy xác định rõ mục đích fan-out và kiểm tra tác động đến chi phí, bảo mật và query.

Với Jaeger v2, đường tích hợp thông dụng là export OTLP từ Java agent hoặc SDK đến Jaeger/Collector. Tránh duy trì song song Jaeger exporter cũ và OTLP exporter cùng trỏ đến một backend chỉ vì cả hai đều hoạt động. Chọn một đường gửi chính và xác nhận số lượng span ở receiver/storage.

## 9. Nhận biết span trùng trong Jaeger UI

Khi trace có vẻ dài bất thường hoặc cùng một operation xuất hiện nhiều lần, hãy mở trace và kiểm tra từng span:

1. **Trace ID:** các span có thuộc cùng một request hay đang là hai trace độc lập?
2. **Span ID:** hai bản ghi có cùng span ID hay là hai span riêng được tạo bởi hai instrumentation?
3. **Parent span ID:** có một span server lồng trong một server span khác cho cùng endpoint không?
4. **Span kind:** hai span đều là `SERVER` cho cùng request, hay một span là `INTERNAL` biểu diễn công việc nghiệp vụ?
5. **Operation name và attributes:** tên, HTTP method, route, status code và service identity có gần như giống nhau không?
6. **Timestamp và duration:** thời gian có trùng khít hoặc một span bao phủ gần như toàn bộ span còn lại không?
7. **Resource attributes:** có hai `service.name` hoặc `service.version` khác nhau do hai SDK/provider không?

Một cấu trúc như `SERVER → INTERNAL → CLIENT` thường hợp lý: request vào service, chạy bước nghiệp vụ, rồi gọi downstream. Một cấu trúc `SERVER → SERVER` với hai span cùng route, cùng HTTP method và thời lượng gần như giống nhau cần được kiểm tra xem có hai instrumentation cùng tạo server span không.

Nếu hai bản ghi có cùng span ID, hãy điều tra đường export và retry. Nếu span ID khác nhau nhưng nội dung và thời gian trùng, điều tra instrumentation. Đừng xóa span trong Jaeger UI để xử lý triệu chứng; hãy sửa nguồn tạo hoặc gửi span.

## 10. Cấu hình kiểm chứng tối thiểu

Để kiểm tra instrumentation, tạo một endpoint thử nghiệm đơn giản và gửi một request duy nhất. Ví dụ, khi dùng Java agent làm chủ thể cho HTTP server và JDBC:

```bash
java \
  -javaagent:/opt/opentelemetry-javaagent.jar \
  -Dotel.service.name=orders-api \
  -Dotel.exporter.otlp.endpoint=http://jaeger:4317 \
  -Dotel.exporter.otlp.protocol=grpc \
  -Dotel.instrumentation.spring-webmvc.enabled=true \
  -Dotel.instrumentation.jdbc.enabled=true \
  -jar orders-api.jar
```

Trong lần thử đầu, không thêm framework tracing starter hoặc mã thủ công để instrument cùng HTTP request và JDBC call. Xác nhận trace có một server span, các client span tương ứng và service name đúng. Sau đó thêm một span nghiệp vụ `INTERNAL` để kiểm tra khả năng tạo span con.

Nếu cần framework integration làm chủ thể server instrumentation, bật nó và tắt instrumentation tương ứng ở agent. Gửi lại đúng một request và so sánh số span, span kind, parent-child và duration. Kiểm tra Jaeger receiver nhận đúng một đường export; nếu có sidecar Collector, xác nhận ứng dụng chỉ gửi đến endpoint dự kiến.

Một kiểm thử có thể dùng tiêu chí sau:

| Tiêu chí | Kết quả mong đợi |
|---|---|
| Một HTTP request vào ứng dụng | Một server span đại diện cho request |
| Một bước nghiệp vụ có instrument thủ công | Một internal span con có tên domain rõ ràng |
| Một JDBC query | Một client/database span nếu JDBC instrumentation được bật |
| Trace context | Các span thuộc cùng trace và có parent phù hợp |
| Export | Span xuất hiện một lần trong backend Jaeger theo đường gửi đã chọn |
| Resource | `service.name` và `service.version` nhất quán |

## 11. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Hai server span cho một request | Java agent và framework starter cùng instrument HTTP server | Chọn một chủ thể; tắt instrumentation chồng lấn ở agent hoặc starter |
| Hai client span cho một HTTP call | Agent và HTTP client interceptor cùng tạo span | Chỉ giữ một instrumentation cho client library đó |
| Hai span JDBC lồng nhau cho một query | Agent JDBC và datasource instrumentation cùng hoạt động | Kiểm tra agent JDBC, datasource proxy và bridge tracing |
| Cùng span ID xuất hiện lặp | Hai exporter hoặc retry gửi cùng span đến storage | Kiểm tra SpanProcessor, exporter, retry và pipeline Collector |
| Hai trace ID cho cùng request | Hai SDK/provider hoặc context propagation bị đứt | Dùng một global context, kiểm tra bridge và inject/extract headers |
| Span thủ công trở thành root span | Không có active context hoặc không make current parent span | Dùng `Scope`, xác nhận context trước khi tạo span con |
| Span nghiệp vụ bị lặp khi retry | Mỗi lần thử được instrument như cùng một thao tác mà không thể hiện attempt | Đặt tên/attribute cho attempt hoặc mô hình hóa mỗi lần thử thành span con riêng |
| Service xuất hiện thành hai service trong Jaeger | Hai provider đặt `service.name` khác nhau hoặc resource bị cấu hình lệch | Chuẩn hóa resource attributes và nguồn cấu hình |

## 12. Thực hành tốt

- Lập danh sách instrumentation theo từng lớp trước khi bật Java agent, starter hoặc bridge.
- Chọn một chủ thể tạo server/client span cho mỗi framework hoặc thư viện.
- Dùng Java agent cho instrumentation phổ biến và OpenTelemetry API cho bước nghiệp vụ nếu mô hình đó phù hợp.
- Không tạo span thủ công bao quanh một thao tác đã được auto-instrument trừ khi span thủ công biểu diễn một đơn vị công việc khác.
- Chỉ khởi tạo một SDK/global provider; để các module dùng chung OpenTelemetry API và context.
- Chọn một đường export OTLP mặc định đến Jaeger v2; chỉ cấu hình nhiều exporter khi có mục tiêu fan-out rõ ràng.
- Dùng `SpanKind` phù hợp: `SERVER` cho request nhận vào, `CLIENT` cho lời gọi ra và `INTERNAL` cho xử lý nội bộ.
- Đặt `service.name`, `service.version` và environment nhất quán giữa agent, starter và SDK.
- Khi tắt instrumentation, dùng đúng tên và property của phiên bản agent; kiểm thử lại tất cả route và dependency bị ảnh hưởng.
- So sánh trace ID, span ID, parent span ID, kind và thời lượng trước khi kết luận có span trùng.
- Theo dõi số span được tạo, export failures, retries và dropped spans ở SDK/Collector để phát hiện vấn đề trước khi dữ liệu đến Jaeger.

## 13. Tóm tắt

Span trùng trong ứng dụng Java thường xuất phát từ instrumentation chồng lấn hoặc cùng một span được export qua nhiều đường. Java agent, Spring Boot/framework starter, Micrometer Tracing, bridge và mã OpenTelemetry thủ công có thể cùng tham gia, nhưng cần phân công rõ lớp nào tạo server span, client span, database span và span nghiệp vụ.

Hãy chọn một chủ thể cho từng điểm instrument, tắt instrumentation trùng theo đúng tên cấu hình của agent/starter, dùng một SDK/global context nhất quán và kiểm soát exporter. Trong Jaeger, phân biệt hai span có span ID khác nhau với cùng một span bị gửi lặp bằng cách kiểm tra trace ID, span ID, parent, kind, attributes và thời gian. Một trace tốt có một span cho mỗi ranh giới kỹ thuật và các span nghiệp vụ bổ sung đúng chỗ, giúp phân tích request rõ ràng mà không tạo thêm nhiễu.
