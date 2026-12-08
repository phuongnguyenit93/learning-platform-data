# Kiểm tra trace HTTP, truy cập cơ sở dữ liệu và lời gọi dịch vụ từ ứng dụng Java

Để quan sát một ứng dụng Java bằng Jaeger v2, cần tạo span cho các thao tác quan trọng, gửi span qua OpenTelemetry Protocol (OTLP) và bảo đảm trace context được truyền qua các lời gọi HTTP. Với ứng dụng dùng Spring Boot, Jakarta Servlet, HTTP client hoặc JDBC, cách nhanh nhất thường là gắn OpenTelemetry Java agent để tự động instrument các thư viện được hỗ trợ. Khi cần mô tả bước nghiệp vụ riêng, có thể bổ sung span thủ công bằng OpenTelemetry API.

Sau khi dữ liệu đến Jaeger, trace view cho biết request HTTP đã đi qua những service nào, truy vấn cơ sở dữ liệu chiếm bao lâu và lời gọi dịch vụ phụ thuộc có lỗi hoặc chậm hay không. Việc kiểm tra cần đi theo toàn bộ luồng: ứng dụng tạo span, exporter gửi OTLP, Jaeger v2 tiếp nhận và lưu span, rồi Jaeger Query tìm được trace.

## 1. Kiến trúc tích hợp Java với Jaeger v2

Jaeger v2 tiếp nhận trace thông qua pipeline OpenTelemetry Collector. Ứng dụng Java có thể dùng Java agent hoặc SDK để tạo span, sau đó gửi OTLP/gRPC hoặc OTLP/HTTP đến receiver của Jaeger.

```text
HTTP client / trình duyệt
        |
        v
Java application (Spring Boot / Servlet)
  OpenTelemetry Java agent hoặc SDK
        |
        +-- HTTP server span
        +-- JDBC client span
        +-- HTTP client span
        +-- custom business span
        |
        | OTLP/gRPC :4317 hoặc OTLP/HTTP :4318
        v
Jaeger v2 - OTLP receiver
        |
  traces pipeline: processors -> storage exporter
        |
        v
Trace storage -> Jaeger Query -> Jaeger UI
```

Các cổng `4317` và `4318` là cổng mặc định phổ biến cho OTLP/gRPC và OTLP/HTTP. Cổng thực tế phụ thuộc cấu hình Jaeger và cách expose trong Docker/Kubernetes. Ứng dụng chạy trong cùng mạng container hoặc cluster thường phải dùng DNS service nội bộ, không dùng `localhost` của máy host.

Trong một request điển hình, HTTP server instrumentation tạo span cho request đến. Khi mã ứng dụng gọi repository qua JDBC hoặc gọi service khác qua HTTP client, instrumentation có thể tạo span con. Nếu trace context được truyền đúng, các span này có cùng trace ID và quan hệ cha–con rõ ràng. Jaeger hiển thị chúng trong một trace để nhóm vận hành lần theo thời gian xử lý.

## 2. Chọn Java agent hay OpenTelemetry SDK

Hai cách tích hợp có mục đích khác nhau:

| Cách tích hợp | Phù hợp khi | Đặc điểm |
|---|---|---|
| OpenTelemetry Java agent | Muốn instrument HTTP framework, JDBC và thư viện phổ biến với ít thay đổi mã nguồn | Agent gắn vào JVM khi khởi động và tự động tạo span cho thư viện được hỗ trợ |
| OpenTelemetry SDK/API | Cần kiểm soát chi tiết cách tạo span, cấu hình exporter hoặc instrument thành phần riêng | Ứng dụng khởi tạo SDK và có thể thêm span trong mã nghiệp vụ |
| Agent kết hợp API | Cần tự động instrument thư viện cùng với span cho các bước nghiệp vụ | Agent cung cấp OpenTelemetry runtime; mã ứng dụng bổ sung span tùy chỉnh |

Với một ứng dụng Java hiện có, nên bắt đầu bằng agent để kiểm tra đường HTTP, JDBC và HTTP client. Sau đó thêm span thủ công cho các bước nghiệp vụ không được thư viện tự động mô tả, chẳng hạn xác thực đơn hàng, tính giá hoặc quyết định hạn mức.

Khả năng tự động instrument phụ thuộc phiên bản Java agent, phiên bản thư viện và cấu hình instrumentation. Hãy đối chiếu danh sách thư viện được hỗ trợ của đúng phiên bản agent; không giả định mọi JDBC driver, HTTP client hoặc framework đều tự động tạo span.

## 3. Cấu hình Jaeger v2 để nhận trace từ Java

Trước khi chạy ứng dụng, xác nhận Jaeger v2 có OTLP receiver và pipeline traces. Ví dụ phần receiver:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:
    send_batch_size: 1024

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
```

Đây là phần pipeline minh họa; cấu hình đầy đủ cần khai báo Jaeger storage exporter, backend và Query cùng trỏ đến đúng storage. Component phải có trong binary Jaeger v2 đang chạy. Nếu Jaeger không mở cổng hoặc báo lỗi component, kiểm tra cấu hình thực tế và log khởi động trước khi điều tra ứng dụng Java.

Khi Jaeger chạy trên máy host và Java chạy trực tiếp trên host, endpoint local thường là `localhost:4318` cho OTLP/HTTP. Nếu Java chạy trong container cùng network với Jaeger, endpoint nên dùng tên service/container, ví dụ `jaeger:4318`. Trong Kubernetes, ứng dụng thường gửi đến ClusterIP Service của Jaeger receiver, ví dụ `jaeger-collector.observability.svc.cluster.local:4318` nếu tên Service và namespace được đặt như vậy.

## 4. Gắn OpenTelemetry Java agent vào ứng dụng

Tải OpenTelemetry Java agent từ trang phát hành chính thức và cố định phiên bản đã kiểm thử. Đặt file agent tại một đường dẫn mà tiến trình Java có quyền đọc. Không nên tải `latest` trong mỗi lần khởi động production vì phiên bản agent có thể thay đổi độc lập với ứng dụng.

Chạy ứng dụng JAR với `-javaagent` và cấu hình resource cùng OTLP exporter:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=orders-api \
  -Dotel.exporter.otlp.endpoint=http://localhost:4318 \
  -Dotel.exporter.otlp.protocol=http/protobuf \
  -jar orders-api.jar
```

Các thuộc tính `otel.*` là system properties được Java agent hỗ trợ. Có thể dùng biến môi trường tương ứng để cấu hình trong container hoặc hệ thống triển khai:

```bash
export OTEL_SERVICE_NAME=orders-api
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar orders-api.jar
```

Với OTLP/HTTP, endpoint gốc `http://localhost:4318` thường được SDK/agent dùng để tạo endpoint theo từng tín hiệu, bao gồm `/v1/traces`. Có thể cấu hình endpoint riêng cho traces nếu cần, nhưng phải tuân theo cách ghép đường dẫn của phiên bản agent. Với OTLP/gRPC, dùng endpoint gRPC tại cổng `4317` và protocol phù hợp; không đặt URL HTTP cho client gRPC.

Đặt `OTEL_SERVICE_NAME` thành tên ổn định, ví dụ `orders-api`, `inventory-api` hoặc `payment-api`. Có thể bổ sung resource attributes:

```bash
export OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name=dev,service.version=1.4.0
```

Không đưa pod UID, request ID hoặc dữ liệu cá nhân vào `service.name`. Resource attributes mô tả service và môi trường phát sinh telemetry; chúng giúp lọc trace theo service, phiên bản và môi trường.

### Xác nhận agent đã được nạp

Khi JVM khởi động, kiểm tra log của Java agent. Tùy cấu hình log, agent thường ghi thông tin phiên bản, các instrumentation được bật và lỗi cấu hình/exporter. Nếu không thấy log agent, xác nhận đường dẫn `-javaagent` đúng, file JAR tồn tại và JVM có thể đọc file. Nếu agent khởi động nhưng không có span, kiểm tra thư viện có nằm trong danh sách instrumentation được hỗ trợ và có bị tắt bởi cấu hình hay không.

## 5. Theo dõi request HTTP đến ứng dụng Java

HTTP server instrumentation thường tạo server span khi request đi vào framework được hỗ trợ, chẳng hạn Spring MVC, Spring WebFlux hoặc Jakarta Servlet tùy phiên bản agent. Span có thể chứa method, route, status code và thời lượng request.

Ví dụ một request đến API:

```text
Trace: GET /orders/42
|
+-- orders-api : GET /orders/{orderId}     [SERVER]
    |
    +-- orders-api : SELECT orders         [CLIENT / JDBC]
    |
    +-- inventory-api : GET /stock/{sku}   [CLIENT]
```

Tên operation thực tế phụ thuộc framework và instrumentation. Khi route template có sẵn, nên dùng route ổn định như `/orders/{orderId}` thay vì URL có ID cụ thể. Tên route ổn định giúp giảm cardinality và giúp nhóm vận hành tìm kiếm theo operation dễ hơn.

Để xác minh HTTP server span:

1. Khởi động ứng dụng với agent và `service.name` đã cấu hình.
2. Gửi một request đến endpoint của ứng dụng, ví dụ `GET /orders/42`.
3. Mở Jaeger UI, chọn service `orders-api` và khoảng thời gian bao phủ request.
4. Mở trace và tìm server span tương ứng với route.
5. Kiểm tra method, route, status code, thời lượng và span status.

Nếu request có lỗi, kiểm tra status của span và exception event nếu instrumentation có ghi nhận. Không phải mọi lỗi nghiệp vụ đều là HTTP 5xx; ứng dụng có thể trả HTTP 200 với kết quả nghiệp vụ thất bại. Trong trường hợp đó, cần thêm thuộc tính hoặc span nghiệp vụ có kiểm soát để mô tả trạng thái phù hợp.

## 6. Theo dõi truy cập cơ sở dữ liệu qua JDBC

OpenTelemetry Java agent có thể instrument JDBC để tạo client span cho các thao tác SQL thông qua driver được hỗ trợ. Span database giúp xác định thời gian ứng dụng chờ cơ sở dữ liệu, loại thao tác và một số thông tin về hệ quản trị hoặc câu lệnh, tùy phiên bản instrumentation.

Ví dụ một trace khi tải đơn hàng:

```text
orders-api : GET /orders/{orderId}      [SERVER]
  |
  +-- orders-api : SELECT orders        [CLIENT / JDBC]
  |
  +-- orders-api : SELECT order_items  [CLIENT / JDBC]
```

Trong Jaeger, chọn server span của request rồi kiểm tra các span con có database operation. So sánh duration của từng span với tổng thời lượng request để xác định database có chiếm phần lớn thời gian hay không. Nếu có nhiều truy vấn tuần tự, tổng thời gian có thể tăng đáng kể; nếu các thao tác chạy song song, không nên cộng duration một cách máy móc.

Các bước kiểm tra JDBC:

1. Xác nhận ứng dụng dùng JDBC driver và connection pool tương thích với instrumentation.
2. Gửi request thực hiện thao tác đọc hoặc ghi dữ liệu.
3. Tìm trace của request trong Jaeger.
4. Mở span con database và kiểm tra operation, duration, status cùng attributes có sẵn.
5. Đối chiếu thời gian span với log truy vấn hoặc metric database nếu cần tìm nguyên nhân sâu hơn.

Không phải mọi thao tác database đều xuất hiện dưới dạng JDBC span. Nếu ứng dụng dùng driver không được hỗ trợ, truy cập qua giao thức riêng hoặc thực hiện truy vấn trong thư viện chưa được instrument, có thể cần instrumentation phù hợp hoặc tạo span thủ công quanh thao tác.

### Bảo vệ dữ liệu SQL

SQL statement và database attributes có thể chứa tên bảng, tên cột hoặc giá trị nhạy cảm nếu instrumentation được cấu hình thu thập quá chi tiết. Không bật thu thập bind parameter hoặc câu lệnh đầy đủ trong production nếu chưa đánh giá nguy cơ lộ dữ liệu. Dùng cấu hình sanitization/redaction mà phiên bản instrumentation hỗ trợ, giới hạn quyền truy cập trace và không đưa password, token hay dữ liệu cá nhân vào span attributes.

## 7. Theo dõi lời gọi HTTP đến service khác

HTTP client instrumentation có thể tạo client span khi ứng dụng gọi một service khác qua thư viện được hỗ trợ, ví dụ một số phiên bản của Java HTTP Client, Apache HttpClient hoặc OkHttp. Span client thường ghi nhận method, server/peer, route hoặc URL đã được chuẩn hóa và thời lượng lời gọi.

Ví dụ luồng gọi giữa hai dịch vụ:

```text
Trace: GET /orders/42
|
+-- orders-api : GET /orders/{orderId}          [SERVER]
    |
    +-- orders-api : GET /stock/{sku}           [CLIENT]
        |
        +-- inventory-api : GET /stock/{sku}    [SERVER]
```

Khi cả hai dịch vụ đều instrumented và propagation hoạt động, server span của `inventory-api` sẽ nằm trong cùng trace với client span của `orders-api`. Nếu `inventory-api` chưa instrumented, trace vẫn có thể chứa client span ở `orders-api`, nhưng không có server span tương ứng từ dịch vụ đích.

Để xác minh lời gọi service:

1. Bật agent cho cả service gọi và service nhận.
2. Đặt `OTEL_SERVICE_NAME` khác nhau và ổn định cho từng service.
3. Gửi request vào service đầu tiên để kích hoạt lời gọi HTTP downstream.
4. Tìm trace theo service đầu tiên và mở waterfall.
5. Xác nhận client span và server span của service đích có cùng trace ID.
6. So sánh duration client và server để phân biệt thời gian xử lý tại service đích với thời gian mạng hoặc chờ phía client.

Không gắn token xác thực, query string nhạy cảm hoặc dữ liệu cá nhân vào URL/attributes nếu không cần thiết. Cần kiểm tra cơ chế URL sanitization và header capture của instrumentation trước khi bật thu thập header tùy chỉnh.

## 8. Trace context propagation giữa các service Java

OpenTelemetry sử dụng context propagation để truyền trace ID và span ID qua ranh giới tiến trình. Với W3C Trace Context, header phổ biến là `traceparent` và tùy chọn `tracestate`. Java agent thường tự instrument các HTTP framework/client được hỗ trợ để inject context vào request gửi đi và extract context ở request nhận.

Một header `traceparent` minh họa:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Trong đó có version, trace ID, parent span ID và trace flags. Ứng dụng không cần tự tạo header này nếu agent hoặc SDK đã quản lý propagation. Việc tự ghi đè header có thể làm trace bị tách hoặc tạo quan hệ sai.

Nếu hệ thống cũ dùng B3, cần cấu hình propagator tương thích ở các điểm giao tiếp. Tất cả service trong một đường đi phải hiểu định dạng header mà service trước gửi. Nếu một gateway chỉ truyền B3 nhưng service Java chỉ đọc W3C Trace Context, trace ID có thể thay đổi ở ranh giới đó. Khi điều tra, kiểm tra header thực tế và cấu hình propagator của từng service.

Các nguyên nhân thường làm đứt trace context:

- HTTP client hoặc server không được agent instrument.
- Một service tự tạo request mới nhưng không truyền context.
- Middleware xóa hoặc ghi đè header `traceparent`/B3.
- Các service dùng propagator khác nhau.
- Async executor hoặc message consumer không truyền context qua ranh giới thread/message.
- Sampling hoặc processor loại span ở một nhánh của trace.

Với tác vụ bất đồng bộ, cần instrumentation hoặc API context propagation phù hợp cho executor, messaging client và consumer. Việc tạo span mới trong một thread không tự động bảo đảm nó là con của span HTTP trước đó nếu context không được chuyển tiếp.

## 9. Thêm span nghiệp vụ thủ công

Auto instrumentation mô tả hoạt động của thư viện, nhưng không biết đầy đủ ý nghĩa nghiệp vụ. Có thể dùng OpenTelemetry API để tạo span cho một bước quan trọng như `orders.validate` hoặc `payment.authorize`.

Ứng dụng cần có dependency `opentelemetry-api`. Có thể quản lý phiên bản bằng OpenTelemetry BOM để giữ các artifact cùng phiên bản:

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

`${otel.version}` là placeholder cần được đặt thành phiên bản OpenTelemetry Java đã chọn và kiểm thử. Khi dùng Java agent, agent cung cấp runtime OpenTelemetry cho ứng dụng; dependency API giúp mã nguồn biên dịch với các lớp tracing.

Ví dụ tạo span tùy chỉnh:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public class OrderValidator {
    private static final Tracer TRACER =
        GlobalOpenTelemetry.getTracer("com.example.orders");

    public void validate(Order order) {
        Span span = TRACER.spanBuilder("orders.validate")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("order.type", order.type());
            // Thực hiện kiểm tra nghiệp vụ tại đây.
            validateRules(order);
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }

    private void validateRules(Order order) {
        // Logic kiểm tra đơn hàng.
    }
}
```

Ví dụ giả định lớp `Order` có phương thức `type()` và ứng dụng đã khởi tạo OpenTelemetry runtime, chẳng hạn qua Java agent. `makeCurrent()` đặt span hiện tại trong context để các span con được tạo trong phạm vi đó có thể liên kết đúng. `finally` bảo đảm span được kết thúc kể cả khi logic ném exception.

Chỉ thêm attributes có giá trị cho điều tra. Không ghi toàn bộ object, email, số thẻ, token hoặc dữ liệu nhạy cảm. Tên span nên ổn định và mô tả hành động, không chứa ID đơn hàng hoặc giá trị động.

## 10. Cách đọc trace Java trong Jaeger

Sau khi gửi request, mở Jaeger UI và chọn service của ứng dụng. Khi mở trace, dùng waterfall để đọc từ server span của request đến các span con:

| Span | Câu hỏi cần trả lời |
|---|---|
| HTTP server span | Request nào được xử lý, route/status ra sao và tổng thời gian là bao lâu? |
| JDBC client span | Truy vấn nào mất nhiều thời gian hoặc báo lỗi? |
| HTTP client span | Ứng dụng gọi service nào, lời gọi kéo dài bao lâu và có lỗi không? |
| HTTP server span ở service đích | Service nhận có xử lý request trong cùng trace không? |
| Custom business span | Bước nghiệp vụ nào chiếm thời gian hoặc phát sinh exception? |

Ví dụ, nếu server span của `orders-api` kéo dài 900 ms, JDBC span mất 80 ms và HTTP client span đến `inventory-api` mất 700 ms, phần lớn thời gian nằm ở lời gọi downstream hoặc thời gian chờ quanh lời gọi đó. Mở trace của service đích để xem server span và các span con của nó. Nếu service đích chỉ mất 100 ms, phần chênh lệch có thể nằm ở mạng, hàng đợi, retry hoặc thời gian phía client; cần đối chiếu metric và log trước khi kết luận.

Khi xem trace, xác nhận:

- Tất cả span thuộc request có cùng trace ID.
- Quan hệ cha–con phù hợp với luồng gọi.
- Service name phân biệt được từng ứng dụng.
- Operation/route không bị phân mảnh bởi ID động.
- Status và exception event phản ánh lỗi thực tế.
- Duration của span phù hợp với timestamp và thời điểm tái hiện request.

## 11. Sampling, flush và vòng đời ứng dụng

Nếu Jaeger không thấy trace, sampling có thể là nguyên nhân. Head sampling ở SDK/agent quyết định sớm có ghi trace hay không. Nếu trace bị loại trước khi export, Jaeger không thể truy vấn nó. Hãy kiểm tra cấu hình sampler, tỷ lệ sampling và cờ sampling trong trace context.

Trong ứng dụng dùng SDK thủ công, cần bảo đảm span được kết thúc và SDK được shutdown đúng cách khi ứng dụng dừng để flush dữ liệu còn trong batch processor. Với Java agent, agent quản lý vòng đời exporter; ứng dụng nên shutdown JVM theo cách bình thường để hook đóng có cơ hội flush. Việc kill -9 hoặc container bị dừng đột ngột có thể làm mất dữ liệu đang nằm trong buffer.

Đối với ứng dụng có lưu lượng cao, batch processor giúp giảm overhead export nhưng có thể tạo độ trễ nhỏ trước khi trace xuất hiện. Khi kiểm thử, đợi một khoảng ngắn sau request rồi tìm lại. Nếu exporter gặp lỗi mạng hoặc Jaeger quá tải, xem log agent và metric receiver/exporter ở Collector.

## 12. Chẩn đoán khi thiếu HTTP, JDBC hoặc downstream span

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không thấy service Java trong Jaeger | Agent chưa nạp, endpoint OTLP sai, receiver chưa hoạt động hoặc sampling loại trace | Kiểm tra log agent, `OTEL_SERVICE_NAME`, endpoint/protocol, receiver và sampling |
| Có service nhưng không có HTTP server span | Framework hoặc phiên bản không được instrument, instrumentation bị tắt | Xác nhận framework nằm trong danh sách hỗ trợ và cấu hình instrumentation |
| Có server span nhưng không có JDBC span | Driver/connection path không được hỗ trợ, JDBC instrumentation bị tắt hoặc thao tác không dùng JDBC | Kiểm tra driver, thư viện và log agent; thử truy vấn JDBC đơn giản |
| Có JDBC span nhưng không có SQL attributes dự kiến | Sanitization, cấu hình capture hoặc semantic convention khác | Mở chi tiết span và kiểm tra attributes thực tế; không giả định khóa theo phiên bản cũ |
| Có HTTP client span nhưng thiếu server span downstream | Service đích chưa instrument hoặc không nhận được trace context | Kiểm tra agent ở service đích và header `traceparent`/B3 |
| Mỗi service tạo một trace riêng | Propagation bị mất hoặc propagator không tương thích | So sánh trace ID, middleware và cấu hình propagator |
| Trace xuất hiện không đầy đủ | Sampling, async context propagation hoặc processor filter | Kiểm tra sampler, executor/message instrumentation và pipeline Collector |
| Trace xuất hiện trễ hoặc không ổn định | Batch/exporter buffer, lỗi mạng, Collector quá tải hoặc storage chậm | Kiểm tra log agent, accepted/refused/sent/failed spans và sức khỏe backend |
| Search có trace nhưng không có operation mong đợi | Tên span thực tế khác route dự kiến hoặc instrumentation không cung cấp route template | Mở span, xem tên và thuộc tính thực tế; chuẩn hóa operation nếu cần |

Quy trình kiểm tra theo thứ tự:

1. Xác nhận Java agent hoặc SDK khởi động đúng và tạo được span.
2. Kiểm tra `service.name`, endpoint OTLP và protocol.
3. Kiểm tra Jaeger receiver có nhận span và pipeline có exporter ghi thành công.
4. Tìm trace với khoảng thời gian đủ rộng và bỏ bớt filter.
5. Nếu thiếu loại span cụ thể, kiểm tra instrumentation của framework, JDBC driver hoặc HTTP client tương ứng.
6. Nếu thiếu service downstream, kiểm tra trace context propagation và sampling.
7. Đối chiếu span với log/metric của ứng dụng và dependency để xác định nguyên nhân.

## 13. Bài thực hành end-to-end

Thực hiện trong môi trường local có Jaeger v2 đang nhận OTLP:

1. Khởi động Jaeger v2 và xác nhận OTLP/HTTP receiver có thể truy cập tại `localhost:4318`.
2. Gắn OpenTelemetry Java agent vào ứng dụng Spring Boot hoặc Jakarta Servlet đã có endpoint HTTP.
3. Đặt `OTEL_SERVICE_NAME=orders-api`, OTLP endpoint và protocol `http/protobuf`.
4. Gửi request đến endpoint đọc đơn hàng để kích hoạt HTTP server span và thao tác JDBC.
5. Nếu ứng dụng gọi `inventory-api`, bật agent cho service đó và gửi request xuyên dịch vụ.
6. Tìm service `orders-api` trong Jaeger UI, mở trace và xác nhận HTTP server span, JDBC span và HTTP client span.
7. Kiểm tra server span của `inventory-api` có cùng trace ID hay không.
8. Thêm custom span `orders.validate`, gửi lại request và xác nhận span xuất hiện đúng vị trí trong waterfall.
9. Tạo một request gây lỗi có kiểm soát, xác minh span status/exception event và đối chiếu log ứng dụng.

Kết quả đạt yêu cầu khi Jaeger hiển thị trace HTTP từ Java, span database cho thao tác JDBC được instrument, client/server span liên kết qua lời gọi service và custom span xuất hiện trong đúng trace. Nếu một loại span chưa xuất hiện, ghi lại framework, driver, HTTP client và phiên bản agent để xác định khả năng hỗ trợ trước khi thay đổi pipeline Jaeger.

## Tài liệu tham khảo

- [OpenTelemetry Java - Getting Started](https://opentelemetry.io/docs/languages/java/getting-started/)
- [OpenTelemetry Java Agent](https://opentelemetry.io/docs/zero-code/java/agent/)
- [OpenTelemetry Java - Instrumentation](https://opentelemetry.io/docs/languages/java/instrumentation/)
- [OpenTelemetry - Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [Jaeger - Getting Started](https://www.jaegertracing.io/docs/latest/getting-started/)
