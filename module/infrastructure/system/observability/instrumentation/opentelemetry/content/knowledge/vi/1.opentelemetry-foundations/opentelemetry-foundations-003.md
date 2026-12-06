# Dấu vết (traces), số đo (metrics) và nhật ký (logs)

Một ứng dụng Java/Spring Boot có thể tiếp nhận hàng nghìn yêu cầu mỗi phút, gọi nhiều dịch vụ khác, truy vấn cơ sở dữ liệu và chạy tác vụ nền. Khi hệ thống chậm hoặc phát sinh lỗi, một dòng log riêng lẻ thường không cho biết toàn bộ yêu cầu đã đi qua những thành phần nào; một biểu đồ tổng hợp cũng không chỉ ra yêu cầu cụ thể gây ra vấn đề. OpenTelemetry chuẩn hóa cách ứng dụng tạo, liên kết và xuất ba loại dữ liệu quan sát: traces, metrics và logs.

Ba tín hiệu trả lời ba câu hỏi khác nhau:

- **Traces (dấu vết):** Một yêu cầu đã đi qua những bước nào? Bước nào chậm hoặc thất bại?
- **Metrics (số đo):** Hệ thống hoạt động ở mức nào theo thời gian? Tỷ lệ lỗi, lưu lượng và độ trễ có thay đổi không?
- **Logs (nhật ký):** Tại một thời điểm cụ thể, ứng dụng đã ghi nhận sự kiện hoặc thông tin gì?

Khi cả ba tín hiệu dùng chung ngữ cảnh tài nguyên và ngữ cảnh trace, người vận hành có thể đi từ cảnh báo tổng quan đến một yêu cầu cụ thể, rồi đọc các sự kiện liên quan để tìm nguyên nhân.

## 1. Ba tín hiệu quan sát của OpenTelemetry

OpenTelemetry (OTel) định nghĩa API, SDK và giao thức để ứng dụng tạo và chuyển dữ liệu telemetry. OTel không phải là cơ sở dữ liệu hay giao diện dashboard. Dữ liệu thường được xuất qua OTLP đến OpenTelemetry Collector, sau đó được chuyển tiếp đến một hoặc nhiều hệ thống lưu trữ và phân tích.

### 1.1. Traces: theo dõi đường đi của một yêu cầu

Một **trace** biểu diễn hành trình của một thao tác xuyên qua một hoặc nhiều thành phần. Trace được tạo thành từ các **span**. Mỗi span mô tả một đơn vị công việc có thời điểm bắt đầu, thời điểm kết thúc và ngữ cảnh riêng.

Ví dụ, yêu cầu tạo đơn hàng có thể tạo ra cây span như sau:

~~~text
Trace: POST /orders
|
+-- Span: api POST /orders
    |
    +-- Span: validate order
    |
    +-- Span: inventory GET /stock
    |
    +-- Span: payment POST /charge
    |
    +-- Span: database INSERT orders
~~~

Mỗi span thường có các trường quan trọng:

| Trường | Ý nghĩa |
|---|---|
| Trace ID | Mã định danh trace, dùng để nhóm các span thuộc cùng một hành trình |
| Span ID | Mã định danh duy nhất của span |
| Parent Span ID | Span cha trực tiếp; xác định quan hệ cha-con trong trace |
| Name | Tên thao tác, ví dụ POST /orders hoặc payment.authorize |
| Start time, end time | Thời điểm bắt đầu và kết thúc, từ đó tính thời lượng |
| Kind | Vai trò của span, chẳng hạn server, client, producer, consumer hoặc internal |
| Attributes | Các thuộc tính mô tả thao tác, như HTTP method, route hoặc loại nghiệp vụ |
| Events | Sự kiện xảy ra trong khoảng thời gian của span |
| Status | Kết quả của span, thường là unset, ok hoặc error |
| Links | Liên kết đến span khác khi quan hệ công việc không phù hợp với cây cha-con |

Trace ID giúp tìm toàn bộ hành trình; Span ID giúp xác định đúng một thao tác. Nếu dịch vụ A gọi dịch vụ B qua HTTP, instrumentation ở A có thể tạo client span, còn instrumentation ở B tạo server span. Khi ngữ cảnh được truyền đúng, hai span nằm trong cùng trace và quan hệ cha-con thể hiện lời gọi giữa hai dịch vụ.

Không nên tạo một span cho mọi dòng lệnh. Span nên đại diện cho một thao tác có ý nghĩa để chẩn đoán, ví dụ gọi dịch vụ thanh toán, kiểm tra tồn kho hoặc xử lý một thông điệp. Các bước quá nhỏ làm trace khó đọc và tăng chi phí; một span quá lớn lại che khuất vị trí xảy ra chậm trễ.

### 1.2. Metrics: đo hành vi tổng thể theo thời gian

**Metric** là phép đo được tổng hợp theo thời gian. Metric phù hợp để quan sát xu hướng, phát hiện bất thường, đặt ngưỡng cảnh báo và so sánh các khoảng thời gian.

Một metric data point thường gắn với tên metric, đơn vị đo, giá trị, các thuộc tính phân loại (attributes) và thời gian đo. Tùy loại dữ liệu, điểm đo còn có thời gian bắt đầu của chuỗi đo.

Các instrument phổ biến trong OTel Metrics API gồm:

| Instrument | Dùng khi | Ví dụ |
|---|---|---|
| Counter | Giá trị chỉ tăng, dùng để đếm số lần xảy ra | Số đơn hàng được tạo |
| UpDownCounter | Giá trị có thể tăng hoặc giảm | Số tác vụ đang chờ |
| Histogram | Cần phân bố của một đại lượng | Thời lượng xử lý yêu cầu |
| Gauge | Cần ghi nhận giá trị hiện tại | Mức sử dụng bộ nhớ được quan sát tại thời điểm đo |

Với histogram thời lượng yêu cầu, hệ thống có thể tính các phân vị như p50, p95 và p99. Trung bình thấp không có nghĩa mọi yêu cầu đều nhanh: một nhóm nhỏ yêu cầu có độ trễ rất cao vẫn có thể làm trải nghiệm người dùng xấu đi. Vì vậy, khi theo dõi latency, nên quan sát phân bố và các phân vị cùng với lưu lượng.

Metric thường có ít chiều dữ liệu hơn trace. Ví dụ, số yêu cầu có thể được phân nhóm theo HTTP method, route đã chuẩn hóa và mã trạng thái. Không nên thêm trace ID, user ID hoặc order ID làm thuộc tính metric: mỗi giá trị riêng biệt có thể tạo thêm một time series, khiến cardinality và chi phí lưu trữ tăng nhanh.

### 1.3. Logs: ghi lại sự kiện và thông tin chi tiết

**Log record** là một bản ghi mô tả sự kiện hoặc thông tin mà ứng dụng muốn lưu lại. Một log record có thể chứa:

- Timestamp: thời điểm sự kiện xảy ra.
- Observed timestamp: thời điểm hệ thống thu thập quan sát ghi nhận bản ghi.
- Severity: mức độ như debug, info, warn hoặc error.
- Body: nội dung chính của log.
- Attributes: các trường có cấu trúc như tên thao tác, trạng thái hoặc mã nghiệp vụ đã được kiểm soát.
- Resource và instrumentation scope: thông tin về dịch vụ và thư viện tạo log.
- Trace ID và Span ID: liên kết log với trace/span đang hoạt động, nếu có.

Ví dụ log dạng cấu trúc:

~~~json
{
  "timestamp": "2026-12-05T07:15:30Z",
  "severity_text": "ERROR",
  "body": "Payment authorization failed",
  "attributes": {
    "payment.provider": "provider-a",
    "error.type": "TimeoutException"
  },
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7"
}
~~~

Đây là ví dụ minh họa cấu trúc, không phải dữ liệu của một lần chạy thực tế. Trong môi trường production, cần cân nhắc dữ liệu nhạy cảm trước khi ghi log. Không ghi access token, mật khẩu, thông tin thẻ thanh toán, payload riêng tư hoặc dữ liệu cá nhân không cần thiết.

Log và span event có liên quan nhưng không thay thế nhau. Span event là một mốc sự kiện bên trong vòng đời của span, hữu ích khi cần ghi lại một bước quan trọng trong thao tác. Log record là bản ghi độc lập, có thể xuất hiện ngoài một trace hoặc được liên kết với trace qua Trace ID và Span ID.

## 2. Kết nối ba tín hiệu bằng ngữ cảnh chung

Chỉ thu thập đủ ba loại tín hiệu vẫn chưa đảm bảo có thể điều tra hiệu quả. Dữ liệu cần có thông tin nhận diện dịch vụ thống nhất và được liên kết bằng ngữ cảnh phù hợp.

### 2.1. Resource: xác định dịch vụ tạo telemetry

**Resource** mô tả thực thể tạo telemetry, thường là một service hoặc một instance của service. Các thuộc tính thường gặp:

| Thuộc tính | Ví dụ | Mục đích |
|---|---|---|
| service.name | checkout-service | Tên logic của dịch vụ |
| service.version | 1.8.0 | Phiên bản ứng dụng |
| service.instance.id | checkout-7f8c9d | Phân biệt một instance cụ thể |
| deployment.environment.name | production | Môi trường triển khai |

Resource được gắn vào telemetry để backend có thể nhóm dữ liệu theo dịch vụ, phiên bản, môi trường hoặc instance. service.name cần nhất quán giữa traces, metrics và logs. Nếu mỗi tín hiệu dùng một tên dịch vụ khác nhau, việc đối chiếu dữ liệu sẽ khó khăn.

Resource khác với attributes của span hoặc metric. Resource mô tả nơi telemetry được tạo; span attributes mô tả một thao tác cụ thể; metric attributes phân loại các phép đo. Không đưa dữ liệu thay đổi theo từng yêu cầu vào Resource.

### 2.2. Context propagation: giữ liên kết khi qua nhiều dịch vụ

Khi một yêu cầu đi từ service A sang service B, ứng dụng cần truyền trace context qua ranh giới mạng. Nếu không truyền ngữ cảnh, backend có thể nhìn thấy hai trace rời rạc dù chúng thuộc cùng một yêu cầu.

W3C Trace Context là định dạng truyền ngữ cảnh phổ biến. Header traceparent mang phiên bản, Trace ID, Parent ID và trace flags. Header tracestate có thể mang thông tin bổ sung theo quy ước của các nhà cung cấp. OTel instrumentation thường tự đọc và ghi các header này cho những thư viện được hỗ trợ.

Ví dụ minh họa một header:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Các giá trị trong header lần lượt thể hiện version, Trace ID, Parent ID và flags. Trace ID được giữ xuyên suốt hành trình; Parent ID thay đổi theo span đang thực hiện lời gọi tiếp theo.

**Baggage** là cơ chế truyền các cặp key-value theo context qua nhiều dịch vụ. Baggage có thể hữu ích cho một số thông tin phân loại cần truyền xuyên suốt, nhưng phải giới hạn kích thước và kiểm soát nội dung. Không đưa token, dữ liệu cá nhân hoặc bí mật vào baggage vì giá trị này có thể đi qua nhiều dịch vụ và được xuất cùng telemetry.

### 2.3. Liên kết logs với traces và metrics

Khi log được tạo trong lúc một span đang hoạt động, hệ thống logging có thể bổ sung Trace ID và Span ID. Người vận hành có thể tìm trace từ một log lỗi, hoặc mở log liên quan từ một span đang được kiểm tra.

Metrics có thể liên kết đến traces thông qua **exemplars**. Exemplar là mẫu tham chiếu từ một phép đo metric đến một trace/span cụ thể. Chẳng hạn, khi histogram độ trễ có một mẫu chậm, exemplar có thể cung cấp Trace ID để mở trace tương ứng. Khả năng hiển thị exemplar phụ thuộc SDK, cấu hình export và backend.

Có thể hình dung luồng điều tra như sau:

~~~text
Metric cảnh báo p95 tăng
          |
          v
Chọn exemplar hoặc khoảng thời gian bất thường
          |
          v
Mở trace có độ trễ cao
          |
          v
Xác định span chậm hoặc span lỗi
          |
          v
Tìm logs theo Trace ID / Span ID
          |
          v
Đối chiếu thông điệp lỗi và trạng thái nghiệp vụ
~~~

Nếu trace bị sampling loại bỏ, log vẫn có thể tồn tại nhưng không nhất thiết có trace tương ứng trong backend. Tương tự, việc một metric tăng không tự động chứng minh một log hay span cụ thể là nguyên nhân.

## 3. Thu thập traces, metrics và logs trong Java/Spring Boot

Trong ứng dụng Java/Spring Boot, có hai cách bổ trợ nhau để tạo telemetry:

1. **Automatic instrumentation:** dùng OpenTelemetry Java agent để tự động instrument các framework và thư viện được hỗ trợ, chẳng hạn một số thành phần HTTP server/client, JDBC và executor.
2. **Manual instrumentation:** dùng OTel API trong mã nghiệp vụ để tạo span, metric hoặc log có ý nghĩa mà automatic instrumentation không thể suy ra.

Nên bắt đầu với automatic instrumentation để có góc nhìn về luồng request và dependency, sau đó thêm manual instrumentation ở những bước nghiệp vụ cần giải thích. Phạm vi hỗ trợ phụ thuộc phiên bản Java agent, framework và thư viện đang dùng.

### 3.1. Cấu hình Java agent và Resource

Ví dụ khởi chạy ứng dụng bằng Java agent:

~~~bash
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -Dotel.service.name=checkout-service -Dotel.resource.attributes=service.version=1.8.0,deployment.environment.name=production -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 -Dotel.exporter.otlp.protocol=grpc -jar app.jar
~~~

Các thuộc tính quan trọng:

- **otel.service.name** đặt tên logic cho service.
- **otel.resource.attributes** bổ sung phiên bản và môi trường triển khai.
- **otel.exporter.otlp.endpoint** chỉ định Collector nhận dữ liệu.
- **otel.exporter.otlp.protocol** chọn giao thức OTLP, ở đây là gRPC.

Có thể cấu hình tương ứng bằng các biến môi trường chuẩn OTEL_SERVICE_NAME, OTEL_RESOURCE_ATTRIBUTES, OTEL_EXPORTER_OTLP_ENDPOINT và OTEL_EXPORTER_OTLP_PROTOCOL. Nên quản lý cấu hình theo môi trường triển khai và tránh ghi endpoint, credential hoặc thuộc tính nhạy cảm trực tiếp vào mã nguồn.

Với agent, các API OTel mà ứng dụng gọi có thể dùng cùng cấu hình telemetry do agent khởi tạo. Nếu chọn cách tự cấu hình SDK hoặc dùng Spring Boot starter, cần xác định rõ thành phần nào sở hữu SDK, exporter và lifecycle. Tránh vô tình tạo nhiều provider hoặc exporter cho cùng một tín hiệu vì có thể làm dữ liệu bị nhân đôi hoặc shutdown không đúng.

### 3.2. Thêm span cho nghiệp vụ

Automatic instrumentation có thể tạo span cho request HTTP và các lời gọi thư viện được hỗ trợ. Tuy nhiên, nó không hiểu đầy đủ ý nghĩa nghiệp vụ như “kiểm tra hạn mức”, “tính phí” hoặc “xác nhận đơn hàng”. Có thể bổ sung span cho các bước này bằng OTel API.

Ví dụ sau minh họa một span trong service Java. Giả sử ứng dụng đã có OpenTelemetry provider được cấu hình, chẳng hạn thông qua Java agent:

~~~java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public class OrderValidator {
    private final Tracer tracer =
        GlobalOpenTelemetry.getTracer("com.example.orders");

    public void validate(String channel) {
        Span span = tracer.spanBuilder("order.validate")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("order.channel", channel);
            validateBusinessRules();
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR, "Order validation failed");
            throw error;
        } finally {
            span.end();
        }
    }

    private void validateBusinessRules() {
        // Logic nghiệp vụ của ứng dụng.
    }
}
~~~

Một số nguyên tắc khi thiết kế span:

- Đặt tên ngắn, ổn định và mô tả thao tác, chẳng hạn order.validate; không đặt tên chứa ID riêng của từng request.
- Dùng attributes để bổ sung thông tin có ích cho truy vấn, ví dụ loại kênh hoặc phương thức xử lý.
- Đặt span vào current context bằng makeCurrent() khi cần các lời gọi con kế thừa context.
- Ghi nhận exception và đặt status error khi thao tác thất bại.
- Luôn kết thúc span, kể cả khi có exception, để thời lượng được ghi nhận chính xác.
- Không ghi dữ liệu bí mật hoặc thuộc tính có cardinality cao vào span nếu không có nhu cầu chẩn đoán rõ ràng.

Với tác vụ bất đồng bộ, message queue hoặc callback, cần kiểm tra context có được truyền qua executor và ranh giới xử lý hay không. Không nên giả định mọi luồng hoặc callback đều tự kế thừa context trong mọi cách triển khai.

### 3.3. Ghi metric cho lưu lượng và thời lượng

Metric giúp theo dõi hoạt động tổng thể của nghiệp vụ. Ví dụ, có thể đếm số đơn hàng được tạo và đo thời gian checkout:

~~~java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.Meter;

public class CheckoutMetrics {
    private final Meter meter =
        GlobalOpenTelemetry.getMeter("com.example.checkout");

    private final LongCounter ordersCreated =
        meter.counterBuilder("orders.created")
            .setDescription("Number of orders created")
            .setUnit("{order}")
            .build();

    private final DoubleHistogram checkoutDuration =
        meter.histogramBuilder("checkout.duration")
            .setDescription("Time spent completing checkout")
            .setUnit("s")
            .build();

    public void recordOrderCreated(String channel) {
        ordersCreated.add(
            1,
            Attributes.of(
                AttributeKey.stringKey("order.channel"),
                channel
            )
        );
    }

    public void recordCheckoutDuration(
        double elapsedSeconds,
        String channel
    ) {
        checkoutDuration.record(
            elapsedSeconds,
            Attributes.of(
                AttributeKey.stringKey("order.channel"),
                channel
            )
        );
    }
}
~~~

Tên metric và đơn vị cần nhất quán. Counter thích hợp để đếm sự kiện; histogram thích hợp để quan sát phân bố thời lượng hoặc kích thước. Với metric do ứng dụng tự định nghĩa, nên ghi rõ ý nghĩa, đơn vị và các thuộc tính được phép.

Không thêm trace_id, span_id, order.id, email hoặc URL chứa ID động vào metric attributes. Nếu cần phân tích một yêu cầu cụ thể, hãy dùng trace và log. Với HTTP server, ưu tiên metric theo semantic conventions như http.server.request.duration khi instrumentation đã cung cấp metric đó; tránh tạo metric tùy chỉnh trùng ý nghĩa nếu không có mục đích rõ ràng.

### 3.4. Ghi logs có khả năng tương quan

Ứng dụng Spring Boot thường ghi log qua SLF4J với Logback hoặc một logging backend khác. Ví dụ:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class PaymentService {
    private static final Logger log =
        LoggerFactory.getLogger(PaymentService.class);

    public void authorize(String provider) {
        log.info("Payment authorization started provider={}", provider);
        // Gọi nhà cung cấp thanh toán.
    }
}
~~~

Để log liên kết được với trace, cấu hình logging hoặc instrumentation phải đưa Trace ID và Span ID của context hiện tại vào bản ghi. Tùy cách triển khai, các giá trị này có thể được thêm vào MDC hoặc trường cấu trúc của log. Khi kiểm tra, hãy xác nhận log thực tế có các trường correlation cần thiết và giá trị thay đổi đúng theo từng trace.

Có thể xuất logs theo OTLP bằng OTel Logs SDK hoặc appender/bridge phù hợp với logging framework; cũng có thể tiếp tục thu thập stdout/file qua một pipeline logging riêng rồi làm giàu ngữ cảnh ở pipeline đó. Cần chọn và kiểm tra một đường xuất rõ ràng để tránh gửi cùng một log hai lần. Việc Java agent tạo trace và metrics không tự động có nghĩa mọi log của ứng dụng đã được xuất bằng OTLP.

## 4. Xuất telemetry qua OpenTelemetry Collector

Collector là thành phần trung gian nhận, xử lý và chuyển tiếp telemetry. Tách Collector khỏi ứng dụng giúp thay đổi backend, chính sách lọc dữ liệu hoặc cách định tuyến mà không phải sửa logic nghiệp vụ.

Luồng dữ liệu phổ biến:

~~~text
Spring Boot application
  |  OTel API / SDK / Java agent
  |  OTLP
  v
OpenTelemetry Collector
  |  Receivers
  |  Processors
  |  Exporters
  v
Telemetry backend
  |-- Trace storage
  |-- Metrics storage
  +-- Log storage
~~~

Một Collector pipeline gồm ba phần:

- **Receiver:** nhận dữ liệu từ ứng dụng hoặc hệ thống khác, ví dụ OTLP qua gRPC hoặc HTTP.
- **Processor:** xử lý dữ liệu trước khi xuất, ví dụ giới hạn bộ nhớ, bổ sung Resource, loại bỏ thuộc tính nhạy cảm, sampling hoặc batch.
- **Exporter:** gửi dữ liệu đến backend hoặc một Collector khác.

Ví dụ cấu hình tối giản cho Collector dùng OTLP receiver và một OTLP exporter:

~~~yaml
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
    limit_percentage: 75
    spike_limit_percentage: 15
  resource:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert
  batch: {}

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      ca_file: /etc/otel/certs/ca.pem

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, resource, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, resource, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, resource, batch]
      exporters: [otlp/backend]
~~~

Đây là cấu hình minh họa; cần thay endpoint, chứng thư và thành phần exporter theo backend thực tế. Bản phân phối Collector phải có các component được khai báo trong cấu hình. Khi triển khai, chỉ mở cổng nhận telemetry cho các nguồn được phép truy cập, dùng TLS hoặc mTLS khi phù hợp và bảo vệ credential. Nếu Collector chạy trong container hoặc Kubernetes, địa chỉ bind và service discovery phải phù hợp với mạng triển khai.

Không phải ứng dụng nào cũng phát đủ cả ba tín hiệu. Nếu pipeline logs chưa có nguồn OTLP hoặc receiver phù hợp, logs sẽ không tự xuất hiện chỉ vì đã khai báo pipeline. Tương tự, exporter và backend phải hỗ trợ loại dữ liệu tương ứng.

### 4.1. Vai trò của các processor

Một số processor thường gặp:

| Processor | Mục đích |
|---|---|
| memory_limiter | Hạn chế nguy cơ Collector dùng quá nhiều bộ nhớ khi tải tăng |
| batch | Gom dữ liệu thành lô để giảm overhead khi xuất |
| resource | Thêm hoặc cập nhật thuộc tính Resource |
| attributes | Thêm, đổi tên, xóa hoặc băm thuộc tính theo chính sách |
| filter | Loại bỏ dữ liệu không cần thiết theo điều kiện |
| tail_sampling | Chọn trace dựa trên thông tin có sau khi các span đến Collector |

Thứ tự processor có ý nghĩa. Thường đặt memory_limiter trước các processor có thể làm tăng bộ nhớ, áp dụng chuẩn hóa hoặc lọc dữ liệu trước khi batch và export. Cần kiểm tra cấu hình theo phiên bản Collector và tải thực tế.

## 5. Thiết kế telemetry có ích và kiểm soát chi phí

Thu thập nhiều dữ liệu không đồng nghĩa với khả năng quan sát tốt. Tên, thuộc tính, đơn vị, sampling và chính sách dữ liệu phải được thiết kế nhất quán.

### 5.1. Dùng semantic conventions

OpenTelemetry Semantic Conventions chuẩn hóa tên thuộc tính và ý nghĩa của chúng để các thư viện, ứng dụng và backend hiểu dữ liệu theo cùng cách. Ví dụ với HTTP, có thể gặp các thuộc tính như:

- http.request.method: phương thức HTTP.
- http.route: route template của endpoint, ví dụ /orders/{orderId}.
- http.response.status_code: mã trạng thái phản hồi.

Nên dùng semantic conventions phù hợp với phiên bản instrumentation đang triển khai. Khi cần thêm thuộc tính nghiệp vụ, chọn tên rõ ràng, có namespace nếu cần và giữ ý nghĩa ổn định giữa các phiên bản ứng dụng.

Đối với HTTP, route template thường an toàn và có cardinality thấp hơn đường dẫn thực tế chứa ID. Ví dụ, dùng /orders/{orderId} thay vì /orders/839201. Quy tắc này giúp metrics có thể tổng hợp được và trace dễ truy vấn hơn.

### 5.2. Quản lý cardinality

Cardinality là số lượng tổ hợp giá trị thuộc tính khác nhau tạo ra các chuỗi dữ liệu riêng. Cardinality cao đặc biệt tốn kém với metrics vì mỗi tổ hợp thuộc tính có thể tạo một time series.

Ví dụ nên và không nên:

| Nhu cầu | Nên dùng | Tránh dùng |
|---|---|---|
| Phân loại HTTP request | Method, route template, status code | URL đầy đủ chứa query hoặc ID |
| Phân loại đơn hàng | Loại đơn, kênh bán có tập giá trị hữu hạn | Order ID riêng của từng đơn |
| Phân loại lỗi | Error type hoặc nhóm lỗi ổn định | Stack trace đầy đủ làm metric attribute |
| Xác định trace | Trace ID trong trace/log correlation | Trace ID làm metric label |

Trace và log cũng có thể tăng chi phí nếu chứa quá nhiều attributes, events hoặc payload. Chỉ thu thập trường dữ liệu có mục đích chẩn đoán rõ ràng.

### 5.3. Sampling traces

Sampling quyết định trace nào được giữ và xuất. Có hai cách tiếp cận thường gặp:

- **Head sampling:** quyết định sớm khi trace bắt đầu, thường dựa trên tỷ lệ hoặc quy tắc đơn giản. Cách này giảm lượng dữ liệu ngay tại ứng dụng nhưng không thể biết trước trace sẽ có lỗi hay độ trễ cao ở cuối hành trình.
- **Tail sampling:** quyết định sau khi Collector đã nhận các span, có thể giữ trace lỗi, trace chậm hoặc trace theo chính sách. Cách này cần bộ nhớ để đệm và xử lý trace; hệ thống Collector phân tán phải định tuyến các span cùng Trace ID về đúng nơi xử lý tail sampling.

Với các dịch vụ nối tiếp nhau, cần chính sách propagation và sampling tương thích để các dịch vụ con không tự tạo quyết định làm đứt trace. Khi dùng parent-based sampler, quyết định từ context cha được tôn trọng theo cấu hình sampler.

Sampling traces không đồng nghĩa tự động sampling metrics hoặc logs. Metric vẫn có thể cho thấy tỷ lệ lỗi tăng ngay cả khi trace tương ứng không được giữ. Log cũng có thể tồn tại mà không có trace đầy đủ. Hãy xác định mục tiêu quan sát và ngân sách lưu trữ trước khi chọn tỷ lệ sampling.

### 5.4. Bảo vệ dữ liệu và quyền truy cập

Telemetry có thể chứa thông tin nhạy cảm nếu instrumentation ghi toàn bộ request, response, SQL, header hoặc exception message. Cần:

- Không thu thập credential, token, mật khẩu, dữ liệu thanh toán hoặc dữ liệu cá nhân không cần thiết.
- Lọc hoặc che dữ liệu nhạy cảm ở ứng dụng hoặc Collector trước khi xuất đến backend.
- Giới hạn quyền đọc telemetry theo vai trò và môi trường.
- Thiết lập thời hạn lưu trữ phù hợp với mục đích vận hành.
- Kiểm tra dữ liệu mẫu thực tế sau mỗi lần thay đổi instrumentation hoặc processor.

Không nên dựa hoàn toàn vào việc dashboard không hiển thị một trường để kết luận dữ liệu đó chưa được thu thập hoặc lưu trữ.

## 6. Ví dụ điều tra một yêu cầu chậm

Giả sử dashboard cho thấy p95 của http.server.request.duration ở checkout-service tăng cao sau một lần triển khai.

Quy trình điều tra có thể diễn ra như sau:

1. **Bắt đầu từ metrics.** Kiểm tra thời điểm độ trễ tăng, lưu lượng request, tỷ lệ phản hồi lỗi và phân nhóm theo route template hoặc status code. Điều này giúp xác định phạm vi ảnh hưởng.
2. **Chọn trace đại diện.** Nếu backend hỗ trợ exemplar, mở trace từ một mẫu độ trễ cao. Nếu không, truy vấn trace theo service, route và khoảng thời gian bất thường.
3. **Tìm span chiếm nhiều thời gian.** Xem thời lượng từng span và quan hệ cha-con. Nếu span gọi dịch vụ thanh toán chiếm phần lớn thời gian, tập trung kiểm tra dependency đó; nếu span database chậm, kiểm tra truy vấn và connection pool.
4. **Đối chiếu logs.** Dùng Trace ID hoặc Span ID để tìm log trong cùng hành trình. Log có thể cho biết timeout, lỗi kết nối hoặc trạng thái nghiệp vụ mà span chưa thể hiện.
5. **So sánh trước và sau thay đổi.** Đối chiếu phiên bản service, môi trường, route và dependency để xác định vấn đề bắt đầu từ đâu.

Ví dụ trace cho thấy request HTTP mất 2,4 giây, trong đó span payment.authorize mất 2,1 giây. Log cùng Trace ID ghi nhận timeout khi gọi nhà cung cấp thanh toán. Khi đó, metrics cho biết phạm vi và thời điểm ảnh hưởng; trace xác định dependency chiếm thời gian; log cung cấp chi tiết lỗi. Ba tín hiệu bổ sung cho nhau để hình thành giả thuyết nguyên nhân.

Cần tiếp tục xác minh giả thuyết bằng dữ liệu phía dependency, cấu hình timeout, retry và tình trạng mạng. Một trace đơn lẻ là bằng chứng của một lần thực thi, không tự chứng minh nguyên nhân của mọi yêu cầu chậm.

## 7. Những lỗi triển khai thường gặp

| Biểu hiện | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Mỗi service xuất hiện thành trace riêng | Trace context không được truyền qua HTTP hoặc message boundary | Kiểm tra traceparent, instrumentation client/server và context propagation |
| Có traces nhưng không có metrics | Metrics SDK/exporter hoặc pipeline metrics chưa được cấu hình | Kiểm tra meter provider, OTLP export và Collector pipeline metrics |
| Log không có Trace ID | Logging framework chưa được làm giàu context hoặc log được ghi ngoài span | Kiểm tra MDC/structured logging và context hiện tại |
| Một log xuất hiện hai lần | Cùng log được gửi qua nhiều appender hoặc pipeline | Kiểm tra các đường thu thập và export |
| Metrics tăng mạnh số time series | Attributes chứa ID hoặc giá trị động | Kiểm tra cardinality và loại bỏ thuộc tính không cần thiết |
| Trace thiếu span ở dịch vụ con | Sampling không đồng bộ, propagation lỗi hoặc exporter bị mất dữ liệu | Kiểm tra sampler, context và lỗi export |
| Collector tăng bộ nhớ hoặc mất dữ liệu | Lưu lượng vượt năng lực, batch hoặc queue không phù hợp | Kiểm tra receiver/exporter errors, memory limiter và năng lực backend |

Khi kiểm tra dữ liệu không xuất hiện, nên đi lần lượt từ ứng dụng đến Collector rồi backend: ứng dụng có tạo tín hiệu không, exporter có gửi được không, receiver có nhận được không, processor có loại bỏ dữ liệu không và exporter cuối có ghi nhận lỗi không.

## 8. Checklist khi đưa ba tín hiệu vào production

- [ ] Mỗi service có service.name ổn định; phiên bản và môi trường được khai báo nhất quán.
- [ ] HTTP server/client và các dependency quan trọng được automatic instrumentation.
- [ ] Các bước nghiệp vụ quan trọng có span với tên và attributes ổn định.
- [ ] Metrics theo dõi lưu lượng, lỗi, thời lượng và tài nguyên với đơn vị rõ ràng.
- [ ] Logs có cấu trúc, mức độ phù hợp và Trace ID/Span ID khi có context.
- [ ] W3C Trace Context được truyền qua các ranh giới dịch vụ cần thiết.
- [ ] Collector có receiver, processor và exporter cho từng tín hiệu thực sự được sử dụng.
- [ ] Sampling đáp ứng yêu cầu chẩn đoán và ngân sách lưu trữ.
- [ ] Cardinality, dữ liệu nhạy cảm, quyền truy cập và thời hạn lưu trữ đã được kiểm soát.
- [ ] Đã thử điều tra một yêu cầu thành công, một yêu cầu chậm và một yêu cầu lỗi từ metrics đến traces và logs.

## Kết luận

Traces cho biết một yêu cầu đi qua đâu và thời gian được tiêu tốn ở bước nào; metrics cho thấy xu hướng và sức khỏe của hệ thống; logs cung cấp chi tiết sự kiện tại thời điểm xử lý. Khi cả ba dùng Resource nhất quán, truyền trace context đúng cách và được xuất qua Collector với chính sách rõ ràng, đội vận hành có thể chuyển từ dấu hiệu bất thường sang hành trình cụ thể và thông tin cần thiết để chẩn đoán.
