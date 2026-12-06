# OpenTelemetry (OTel) là gì và giải quyết vấn đề gắn đo lường nào

Khi một ứng dụng Java/Spring Boot chỉ chạy trong một tiến trình, việc tìm nguyên nhân một yêu cầu chậm có thể bắt đầu bằng cách đọc log và xem vài chỉ số của máy chủ. Khi ứng dụng được tách thành nhiều dịch vụ, một yêu cầu có thể đi qua API Gateway, dịch vụ đơn hàng, dịch vụ kho và cơ sở dữ liệu. Mỗi thành phần có thể ghi log theo định dạng khác nhau, đặt tên chỉ số khác nhau và dùng cách theo dõi riêng. Người vận hành phải ghép các mảnh dữ liệu bằng tay, trong khi dấu vết của yêu cầu thường bị đứt khi đi qua ranh giới dịch vụ.

**OpenTelemetry (OTel)** giải quyết phần nền tảng của vấn đề đó: cung cấp cách thức trung lập với nhà cung cấp để ứng dụng tạo, xử lý và xuất dữ liệu đo lường (telemetry) theo mô hình thống nhất. Nhờ vậy, traces, metrics và logs có thể được thu thập với ngữ cảnh tương thích, liên kết với nhau và chuyển tới hệ thống quan sát phù hợp.

## Vấn đề của việc gắn đo lường thiếu thống nhất

Gắn đo lường (instrumentation) là việc bổ sung khả năng ghi nhận những gì đang xảy ra bên trong ứng dụng và trong quá trình ứng dụng xử lý công việc. Nếu mỗi nhóm tự chọn thư viện, định dạng và cách đặt tên, hệ thống thường gặp các vấn đề sau:

- **Dữ liệu rời rạc:** log của dịch vụ A không có định danh tương ứng với trace ở dịch vụ B; chỉ số thời gian phản hồi lại được tính theo những cách khác nhau.
- **Mất ngữ cảnh xuyên dịch vụ:** một yêu cầu HTTP gọi tiếp sang dịch vụ khác nhưng thông tin nhận diện yêu cầu không được truyền theo, khiến các span không thể ghép thành một trace.
- **Khó so sánh và tự động hóa:** các nhóm đặt tên thuộc tính khác nhau cho cùng một khái niệm, chẳng hạn phương thức HTTP hoặc tên dịch vụ, nên dashboard và cảnh báo khó dùng chung.
- **Phụ thuộc nhà cung cấp:** mã ứng dụng gọi trực tiếp API riêng của một nền tảng giám sát. Khi đổi backend, nhóm phát triển phải sửa hoặc thay thế nhiều đoạn instrumentation.
- **Chi phí vận hành tăng:** mỗi dịch vụ phải tự cấu hình kết nối, xác thực, retry và xuất dữ liệu; thay đổi chính sách thu thập trở nên khó kiểm soát.

Trong hệ thống phân tán, không một loại dữ liệu đơn lẻ nào trả lời được mọi câu hỏi. Metrics cho biết một vấn đề đang xảy ra thường xuyên đến đâu; traces cho biết một yêu cầu cụ thể đã đi qua đâu và mất thời gian ở bước nào; logs ghi lại sự kiện và chi tiết tại thời điểm xử lý. Cần có cách tạo và liên kết cả ba loại dữ liệu này.

## OpenTelemetry là gì?

OpenTelemetry là một dự án mã nguồn mở thuộc Cloud Native Computing Foundation (CNCF), định nghĩa các API, SDK, quy ước ngữ nghĩa và công cụ để tạo, thu thập, xử lý và xuất telemetry. OTel được thiết kế độc lập với backend lưu trữ hoặc hiển thị dữ liệu. Ứng dụng có thể giữ nguyên cách instrument trong khi thay đổi hệ thống nhận telemetry, miễn là hệ thống đó hỗ trợ định dạng hoặc giao thức xuất tương ứng.

OTel thường được sử dụng qua các thành phần sau:

| Thành phần | Vai trò |
| --- | --- |
| **API** | Cung cấp giao diện để mã ứng dụng hoặc thư viện tạo span, ghi metric và phát log. API mô tả cách sử dụng, không tự quyết định cách gửi dữ liệu. |
| **SDK** | Hiện thực API và quản lý việc tạo, xử lý, lấy mẫu, cấu hình tài nguyên, cùng việc xuất telemetry. |
| **Instrumentation** | Tạo telemetry từ thư viện/framework hoặc từ mã nghiệp vụ. Có thể là tự động (automatic) hoặc thủ công (manual). |
| **Semantic Conventions** | Chuẩn hóa tên thuộc tính và ý nghĩa của chúng, ví dụ thuộc tính mô tả dịch vụ, yêu cầu HTTP hoặc truy vấn cơ sở dữ liệu. |
| **OpenTelemetry Collector** | Nhận telemetry, xử lý theo pipeline rồi chuyển tiếp tới một hoặc nhiều đích. Collector có thể chạy độc lập với ứng dụng. |
| **Backend quan sát** | Lưu trữ, truy vấn, hiển thị và cảnh báo trên dữ liệu đã nhận. Đây có thể là một hoặc nhiều hệ thống chuyên biệt. |

OTel không phải là một sản phẩm dashboard hay một cơ sở dữ liệu telemetry. Nó chuẩn hóa cách tạo và vận chuyển dữ liệu để các hệ thống phía sau có thể tiếp nhận. Collector là thành phần tùy chọn về mặt kiến trúc, nhưng thường hữu ích khi cần quản lý tập trung việc nhận, lọc, lấy mẫu và xuất dữ liệu.

## Ba tín hiệu telemetry chính

### Traces: theo dõi đường đi của một yêu cầu

Trace mô tả hành trình của một yêu cầu hoặc một đơn vị công việc xuyên qua một hay nhiều thành phần. Trace gồm các **span** có quan hệ cha-con. Mỗi span biểu diễn một thao tác có thời điểm bắt đầu, thời lượng, tên, thuộc tính và trạng thái.

Ví dụ, một yêu cầu tạo đơn hàng có thể tạo ra trace như sau:

```text
Trace: POST /orders
|
|-- Span: api-gateway.handle-request
    |
    |-- Span: order-service.create-order
        |
        |-- Span: inventory-service.reserve-items
        |
        |-- Span: postgres.insert-order
```

Các span trong cùng trace dùng chung `trace_id`; mỗi span có `span_id` riêng và span con lưu quan hệ với span cha. Khi xem trace, người vận hành có thể xác định dịch vụ nào xử lý chậm, lời gọi nào thất bại hoặc khoảng thời gian nào bị tiêu tốn khi chờ một hệ thống phụ thuộc.

### Metrics: đo xu hướng và trạng thái tổng thể

Metric là dữ liệu đo lường được tổng hợp theo thời gian. Nó phù hợp để trả lời các câu hỏi như: số yêu cầu mỗi giây là bao nhiêu, tỷ lệ lỗi tăng từ lúc nào, độ trễ p95 thay đổi ra sao, hoặc bộ nhớ đang được sử dụng ở mức nào.

Các loại instrument thường gặp trong OTel Metrics API gồm:

- **Counter:** ghi nhận một giá trị chỉ tăng, chẳng hạn tổng số yêu cầu đã xử lý.
- **UpDownCounter:** ghi nhận giá trị có thể tăng hoặc giảm, chẳng hạn số tác vụ đang hoạt động.
- **Histogram:** ghi nhận phân bố của các phép đo, chẳng hạn thời gian xử lý yêu cầu; từ đó backend có thể tính các phân vị phù hợp.
- **Observable instruments:** thu thập giá trị khi SDK quan sát callback, thường dùng cho các đại lượng như mức sử dụng bộ nhớ hoặc số luồng hiện có.

Metric thường được gắn với các thuộc tính có số lượng giá trị hữu hạn. Không nên đưa `user_id`, mã đơn hàng ngẫu nhiên hoặc URL chứa định danh duy nhất vào nhãn metric vì số chuỗi thời gian có thể tăng rất lớn.

### Logs: ghi lại sự kiện và chi tiết

Log ghi nhận sự kiện xảy ra trong ứng dụng, thường gồm thời điểm, mức độ nghiêm trọng, nội dung và các thuộc tính có cấu trúc. Ví dụ: một giao dịch bị từ chối, một lần thử gọi dịch vụ phụ thuộc thất bại hoặc một thay đổi trạng thái đơn hàng.

OTel định nghĩa mô hình dữ liệu cho logs và cách liên kết log với ngữ cảnh trace. Khi log mang `trace_id` và `span_id` phù hợp, người vận hành có thể chuyển từ một span sang các log phát sinh trong đúng quá trình xử lý đó. Khả năng thu thập log tự động phụ thuộc vào thư viện logging, instrumentation và phiên bản SDK/agent đang dùng; không nên giả định mọi log hiện có đều tự động được chuyển thành OTel logs.

### Vì sao cần cả ba tín hiệu?

Giả sử metric cho thấy độ trễ p95 của `order-service` tăng. Trace giúp tìm những yêu cầu bị chậm và xác định span gây tắc nghẽn, còn log liên quan cung cấp chi tiết về lỗi hoặc trạng thái nghiệp vụ trong lần xử lý đó. Ba tín hiệu bổ sung cho nhau:

| Tín hiệu | Câu hỏi phù hợp |
| --- | --- |
| Metrics | Vấn đề xảy ra bao nhiêu lần, bắt đầu khi nào và ảnh hưởng rộng đến mức nào? |
| Traces | Một yêu cầu cụ thể đi qua những thành phần nào và chậm ở đâu? |
| Logs | Sự kiện hoặc thông tin chi tiết nào xuất hiện trong quá trình xử lý? |

## Cách OTel giữ ngữ cảnh xuyên dịch vụ

Để ghép các span được tạo ở nhiều tiến trình, ứng dụng phải truyền ngữ cảnh trace qua các ranh giới giao tiếp. Cơ chế này gọi là **context propagation**.

Với HTTP, W3C Trace Context là định dạng phổ biến. Header `traceparent` mang thông tin nhận diện trace và span hiện tại; `tracestate` có thể mang thông tin bổ sung dành cho các hệ thống tham gia. OTel instrumentation thường tự động trích xuất ngữ cảnh từ request đến và chèn ngữ cảnh vào request đi, nếu thư viện và cấu hình tương ứng được hỗ trợ.

```text
Client
  |  HTTP request + traceparent
  v
Order Service
  |  HTTP request + cùng trace context
  v
Inventory Service
```

Nếu dịch vụ nhận không trích xuất context, hoặc dịch vụ gọi tiếp không chèn context, trace có thể bị chia thành nhiều phần độc lập. Vì vậy, khi kiểm tra trace phân tán, cần xác minh instrumentation của cả phía gửi lẫn phía nhận và giao thức truyền context được cấu hình nhất quán. Baggage có thể truyền thêm các cặp key-value xuyên dịch vụ, nhưng chỉ nên dùng cho thông tin cần thiết và tránh đưa dữ liệu nhạy cảm vào đó.

## Instrumentation trong ứng dụng Java/Spring Boot

Với Java/Spring Boot, có hai cách tiếp cận thường dùng và có thể kết hợp:

- **Automatic instrumentation:** gắn OpenTelemetry Java agent khi khởi chạy JVM. Agent có thể instrument nhiều thư viện và framework được hỗ trợ mà không cần sửa từng điểm gọi trong mã nghiệp vụ. Phạm vi tự động phụ thuộc phiên bản agent và thư viện đang sử dụng.
- **Manual instrumentation:** dùng OTel API trong mã ứng dụng để tạo span hoặc metric cho các thao tác nghiệp vụ mà instrumentation tự động không hiểu, chẳng hạn tính giá đơn hàng hoặc áp dụng quy tắc giảm giá.

Ví dụ khởi chạy một ứng dụng Spring Boot với Java agent và xuất OTLP tới Collector qua gRPC:

```bash
java \
  -javaagent:/opt/opentelemetry-javaagent.jar \
  -Dotel.service.name=order-service \
  -Dotel.resource.attributes=service.namespace=commerce,deployment.environment.name=production \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -Dotel.exporter.otlp.protocol=grpc \
  -Dotel.traces.exporter=otlp \
  -Dotel.metrics.exporter=otlp \
  -Dotel.logs.exporter=otlp \
  -jar app.jar
```

Đây là cấu hình minh họa: cần kiểm tra phiên bản Java agent, các instrumentation được hỗ trợ và cấu hình Collector thực tế của môi trường. `service.name` giúp nhận diện dịch vụ trong backend; `service.namespace` nhóm các dịch vụ liên quan; `deployment.environment.name` mô tả môi trường triển khai. Không nên đặt tên dịch vụ chung chung như `java-app` cho mọi ứng dụng vì sẽ làm mất khả năng phân biệt chúng.

Khi cần mô tả một thao tác nghiệp vụ cụ thể, có thể tạo span thủ công bằng API. Ví dụ dưới đây giả định ứng dụng đã có một đối tượng `OpenTelemetry` được cấu hình:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public long calculateOrderTotal(int itemCount) {
    Tracer tracer = GlobalOpenTelemetry.getTracer("com.example.orders");
    Span span = tracer.spanBuilder("order.calculate-total")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("cart.item_count", (long) itemCount);
        return calculateTotal(itemCount);
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
}
```

Span được kết thúc trong `finally` để không bị bỏ quên khi có lỗi. `makeCurrent()` đặt span hiện tại vào context trong phạm vi xử lý, nhờ đó các thao tác được instrument tiếp theo có thể tạo span con đúng quan hệ. Chỉ thêm thuộc tính có ích cho chẩn đoán; không ghi token, mật khẩu, thông tin thanh toán hoặc dữ liệu cá nhân vào span.

## Semantic Conventions: thống nhất ý nghĩa của dữ liệu

Semantic Conventions là tập quy ước đặt tên và mô tả thuộc tính cho những khái niệm phổ biến. Chúng giúp backend và công cụ phân tích hiểu cùng một ý nghĩa dù telemetry đến từ nhiều dịch vụ hoặc thư viện khác nhau.

Ví dụ về một số thuộc tính thường gặp:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `service.name` | Tên dịch vụ tạo telemetry; thường được đặt ở Resource. |
| `service.version` | Phiên bản dịch vụ. |
| `deployment.environment.name` | Môi trường triển khai, chẳng hạn `staging` hoặc `production`. |
| `http.request.method` | Phương thức HTTP của request. |
| `http.response.status_code` | Mã trạng thái HTTP của response. |
| `db.system.name` | Hệ quản trị cơ sở dữ liệu được sử dụng. |

**Resource** mô tả thực thể tạo telemetry, chẳng hạn dịch vụ, phiên bản và môi trường. Thuộc tính của span mô tả thao tác cụ thể, chẳng hạn phương thức HTTP hoặc tên thao tác truy vấn. Phân biệt hai nhóm này giúp tránh lặp thông tin nhận diện dịch vụ trên mọi span và giúp truy vấn dữ liệu nhất quán.

Khi chọn thuộc tính, hãy ưu tiên Semantic Conventions phù hợp với phiên bản thư viện đang dùng. Không tự tạo tên thay thế nếu đã có quy ước chuẩn. Một số tên thuộc tính có thể thay đổi giữa các phiên bản của Semantic Conventions; cần thống nhất phiên bản và cách chuyển đổi dữ liệu trong hệ thống.

## OpenTelemetry Collector và đường đi của telemetry

Collector là tiến trình độc lập nhận telemetry từ ứng dụng hoặc agent, xử lý dữ liệu rồi xuất tới backend. Một pipeline của Collector thường có ba nhóm thành phần:

1. **Receiver:** nhận dữ liệu qua giao thức hoặc định dạng được cấu hình, ví dụ OTLP qua gRPC hoặc HTTP.
2. **Processor:** xử lý dữ liệu trước khi xuất, ví dụ gom lô (batch), lọc thuộc tính hoặc lấy mẫu trace.
3. **Exporter:** gửi dữ liệu tới backend hoặc một hệ thống tiếp nhận khác.

Luồng tổng quát:

```mermaid
flowchart LR
    A[Java / Spring Boot] -->|OTLP| B[OpenTelemetry Collector]
    B --> C[Receiver]
    C --> D[Processor]
    D --> E[Exporter]
    E --> F[Trace Backend]
    E --> G[Metrics Backend]
    E --> H[Logs Backend]
```

Ví dụ cấu hình tối giản minh họa Collector nhận OTLP trên hai giao thức và xuất cả ba tín hiệu tới một endpoint OTLP:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  otlp:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp]
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp]
```

Đây là ví dụ cho môi trường thử nghiệm có endpoint nội bộ; cấu hình `insecure: true` không mã hóa kết nối và không phù hợp để sao chép nguyên trạng vào môi trường production. Khi triển khai thực tế, cần dùng TLS và cơ chế xác thực phù hợp, giới hạn quyền truy cập cổng nhận dữ liệu, đồng thời kiểm tra exporter và pipeline có trong bản phân phối Collector đang chạy. Không phải mọi bản phân phối Collector đều đóng gói mọi receiver, processor hoặc exporter.

Collector có thể chạy cạnh ứng dụng (agent/sidecar) hoặc tập trung như gateway. Mô hình cạnh ứng dụng giúp telemetry rời khỏi tiến trình ứng dụng qua một đích gần; mô hình gateway giúp quản lý tập trung việc lọc, lấy mẫu và định tuyến. Hệ thống lớn có thể kết hợp cả hai tầng.

## Sampling và chi phí thu thập

Một ứng dụng có lưu lượng cao có thể tạo lượng span rất lớn. Gửi toàn bộ telemetry có thể làm tăng chi phí lưu trữ, băng thông và xử lý. **Sampling** chọn một phần trace để giữ lại theo chính sách.

- **Head sampling** quyết định sớm khi trace bắt đầu, thường dựa trên tỷ lệ hoặc thuộc tính đã biết. Cách này giảm lượng dữ liệu ngay tại SDK, nhưng không thể dựa vào lỗi xuất hiện ở cuối trace để quyết định giữ toàn bộ trace.
- **Tail sampling** quyết định sau khi Collector đã nhận đủ dữ liệu cần thiết của trace, nhờ đó có thể ưu tiên trace lỗi hoặc trace chậm. Cách này cần giữ dữ liệu tạm thời, đủ tài nguyên và định tuyến các span của cùng trace tới đúng nơi xử lý.

Chính sách lấy mẫu phải được cân nhắc cùng mục tiêu chẩn đoán. Nếu chỉ lấy một tỷ lệ nhỏ ngẫu nhiên, một số lỗi hiếm có thể không được giữ lại. Nếu cần ưu tiên lỗi, có thể xem xét tail sampling hoặc chính sách riêng cho các luồng quan trọng. Cần theo dõi cả tỷ lệ dữ liệu bị loại và tình trạng quá tải của Collector.

Ngoài sampling, hãy kiểm soát số lượng thuộc tính, tránh dữ liệu nhạy cảm, đặt giới hạn phù hợp cho hàng đợi và batch, đồng thời theo dõi tài nguyên của agent/SDK và Collector. Instrumentation tạo thêm công việc cho ứng dụng; cấu hình phải cân bằng giữa độ chi tiết và chi phí vận hành.

## Những điều OpenTelemetry giải quyết và những điều vẫn cần hệ thống khác

OTel giúp chuẩn hóa việc tạo và vận chuyển telemetry, liên kết ngữ cảnh xuyên dịch vụ, áp dụng quy ước thuộc tính chung và giảm phụ thuộc vào API riêng của backend. Nó tạo nền tảng để nhóm phát triển điều tra sự cố từ metrics sang traces rồi tới logs.

Để có khả năng quan sát hoàn chỉnh, hệ thống vẫn cần backend lưu trữ và truy vấn, dashboard, cảnh báo, quy trình vận hành và quy tắc bảo vệ dữ liệu. OTel cũng không tự bảo đảm rằng mọi luồng nghiệp vụ đều đã được instrument hoặc mọi lỗi đều có đủ telemetry. Chất lượng quan sát phụ thuộc vào cách chọn điểm đo, cách truyền context, chính sách sampling và việc duy trì các quy ước nhất quán.

Khi bắt đầu tích hợp OTel vào một ứng dụng Java/Spring Boot, hãy xác định dịch vụ và môi trường cần nhận diện, chọn instrumentation tự động cho framework được hỗ trợ, bổ sung span thủ công cho thao tác nghiệp vụ quan trọng, xác minh context được truyền qua các lời gọi liên dịch vụ, rồi cấu hình OTLP và Collector để đưa dữ liệu tới backend. Sau đó kiểm tra một yêu cầu thực tế: trace có đủ span, metric có ý nghĩa và log có thể liên kết với trace hay chưa.
