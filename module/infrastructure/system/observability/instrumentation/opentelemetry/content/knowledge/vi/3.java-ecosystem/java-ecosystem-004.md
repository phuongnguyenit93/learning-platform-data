# Gắn đo lường thủ công bằng API

Trong ứng dụng Java/Spring Boot, automatic instrumentation có thể tự tạo span cho HTTP server, HTTP client, JDBC và một số thư viện phổ biến. Tuy nhiên, nó thường chỉ mô tả ranh giới kỹ thuật. Khi cần biết bước nghiệp vụ nào đang chậm, kết quả của một quy trình là gì hoặc một thao tác nội bộ đã được thực hiện ra sao, nhóm phát triển cần bổ sung telemetry tại mã nguồn bằng OpenTelemetry API.

Đo lường thủ công (manual instrumentation) là việc chủ động gọi API để tạo span, ghi metric hoặc phát log record tại những điểm có ý nghĩa. Cách làm này giúp nối ngữ cảnh kỹ thuật với ngữ cảnh nghiệp vụ, nhưng cần có ranh giới rõ ràng: tạo span cho một đơn vị công việc có ý nghĩa, ghi các thuộc tính ổn định, truyền context qua luồng bất đồng bộ và để SDK quản lý việc lấy mẫu, xử lý, xuất dữ liệu.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, manual instrumentation bổ sung cho việc tích hợp traces, metrics và logs vào ứng dụng Java/Spring Boot. Bài học tập trung vào cách sử dụng OpenTelemetry API, vai trò của SDK, cách đưa API vào cấu trúc Spring, và cách xác minh dữ liệu được tạo đúng để Collector có thể tiếp nhận.

## 1. Manual instrumentation nằm ở đâu trong kiến trúc OpenTelemetry?

OpenTelemetry tách API và SDK thành hai lớp có trách nhiệm khác nhau:

- **OpenTelemetry API** cung cấp các interface mà mã ứng dụng gọi để tạo span, metric instrument và log record. API cho phép mã nguồn phát telemetry mà không phải biết backend cụ thể.
- **OpenTelemetry SDK** triển khai các interface đó, quản lý sampler, span processor, metric reader, log record processor, resource và exporter.
- **Exporter** chuyển telemetry từ SDK đến đích, thường là OpenTelemetry Collector qua OTLP.
- **Collector** nhận, xử lý và chuyển tiếp dữ liệu đến backend.

```mermaid
flowchart LR
    A["Mã nghiệp vụ Java"] --> B["OpenTelemetry API"]
    B --> C["OpenTelemetry SDK"]
    C --> D["Sampler / Processor / Reader"]
    D --> E["OTLP Exporter"]
    E --> F["OpenTelemetry Collector"]
    F --> G["Backend"]
    G --> H["Truy vấn và giao diện"]
```

Mã nghiệp vụ chỉ cần biết API. SDK được khởi tạo ở lớp cấu hình hoặc được cung cấp bởi Java agent. Nếu SDK chưa được cài đặt hoặc chưa được cấu hình exporter, lời gọi API vẫn có thể tồn tại nhưng dữ liệu sẽ không được xuất đến nơi lưu trữ.

### 1.1 Khi nào nên đo lường thủ công?

Manual instrumentation hữu ích khi cần quan sát một phần công việc mà thư viện tự động không hiểu được, ví dụ:

- Một bước nghiệp vụ như tính giá, kiểm tra hạn mức, xác nhận thanh toán hoặc áp dụng chính sách.
- Một thao tác nội bộ không đi qua HTTP, JDBC hay thư viện đã được instrument.
- Một phép đo nghiệp vụ như số đơn hàng hoàn tất, số lần từ chối hoặc thời gian xử lý một bước.
- Một sự kiện cần gắn với trace hiện tại để người vận hành tìm được nguyên nhân.
- Một luồng bất đồng bộ cần truyền trace context qua executor, callback hoặc hàng đợi.

Không nên tạo span cho mọi phương thức hoặc mọi dòng lệnh. Nếu span quá nhỏ, trace trở nên dài và khó đọc, chi phí telemetry tăng nhưng thông tin chẩn đoán không tăng tương ứng. Hãy chọn ranh giới biểu diễn một đơn vị công việc có tên gọi và thời lượng có ý nghĩa.

### 1.2 Phân biệt API thủ công và automatic instrumentation

| Tiêu chí | Automatic instrumentation | Manual instrumentation |
|---|---|---|
| Cách tạo dữ liệu | Agent hoặc thư viện quan sát framework | Mã ứng dụng gọi OpenTelemetry API |
| Phạm vi mạnh | HTTP, database, messaging và thư viện được hỗ trợ | Quy trình và thao tác nghiệp vụ |
| Công sức ban đầu | Thường thấp sau khi cấu hình agent | Cần thiết kế và viết mã |
| Ngữ cảnh nghiệp vụ | Có giới hạn theo thông tin thư viện biết | Có thể bổ sung thuộc tính nghiệp vụ |
| Rủi ro | Có thể tạo span trùng hoặc không phù hợp với phiên bản thư viện | Có thể tạo quá nhiều span hoặc thuộc tính cardinality cao |

Hai cách nên bổ sung cho nhau. Ví dụ, Java agent tạo span cho request `POST /orders` và truy vấn JDBC; mã ứng dụng tạo thêm span `checkout.calculate-total` và `checkout.authorize-payment`. Người vận hành nhìn được cả đường đi kỹ thuật lẫn các bước nghiệp vụ.

## 2. Chuẩn bị OpenTelemetry API trong ứng dụng Java

Mã ví dụ trong bài sử dụng OpenTelemetry Java API. Cần chọn phiên bản API, SDK và instrumentation tương thích với nhau; không trộn các phiên bản thư viện tùy ý.

### 2.1 Hai cách cung cấp SDK

Trong ứng dụng Java/Spring Boot, thường có hai cách triển khai:

1. **Dùng OpenTelemetry Java agent.** Agent khởi tạo SDK và exporter theo cấu hình môi trường. Mã ứng dụng lấy API toàn cục hoặc được inject từ một lớp tích hợp. Đây là lựa chọn thuận tiện khi đã dùng agent cho automatic instrumentation.
2. **Tự khởi tạo SDK trong ứng dụng.** Ứng dụng tạo SDK provider, processor/reader và exporter trong một cấu hình tập trung, sau đó cung cấp một instance `OpenTelemetry` cho các thành phần cần dùng. Cách này phù hợp khi muốn quản lý cấu hình trong ứng dụng.

Chọn một nơi làm chủ vòng đời SDK. Nếu Java agent đã khởi tạo SDK, không tạo thêm một SDK độc lập trong mỗi bean hoặc mỗi request. Hai SDK có thể tạo hai đường xuất khác nhau, khiến telemetry bị phân tán và khó quản lý. Nếu tự quản lý SDK, khởi tạo một lần khi ứng dụng bắt đầu và đóng các provider khi ứng dụng dừng.

### 2.2 Lấy Tracer và Meter

Một instrumentation scope đại diện cho thư viện hoặc thành phần tạo telemetry. Tên scope nên ổn định, thường là tên package hoặc tên thành phần; có thể cung cấp thêm phiên bản để phân biệt các bản instrumentation.

Ví dụ lấy API từ instance OpenTelemetry đã được cung cấp:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.api.metrics.Meter;

public final class CheckoutTelemetry {
    private final Tracer tracer;
    private final Meter meter;

    public CheckoutTelemetry(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer(
            "com.example.checkout",
            "1.0.0"
        );
        this.meter = openTelemetry.getMeter(
            "com.example.checkout",
            "1.0.0"
        );
    }
}
```

Nếu ứng dụng sử dụng Java agent và cấu hình global API, có thể lấy instance bằng `GlobalOpenTelemetry.get()`. Hãy lấy `Tracer` và `Meter` một lần ở thời điểm khởi tạo thành phần rồi tái sử dụng. Không cần tạo lại chúng cho mỗi request.

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.OpenTelemetry;

OpenTelemetry openTelemetry = GlobalOpenTelemetry.get();
```

Trong môi trường tự cấu hình SDK, nên truyền `OpenTelemetry` qua constructor injection. Cách này giúp thành phần nghiệp vụ dễ kiểm thử bằng SDK giả lập hoặc SDK in-memory và không phụ thuộc vào trạng thái global trong test.

## 3. Tạo span thủ công cho một thao tác nghiệp vụ

Span là đơn vị công việc trong trace. Khi tạo span thủ công, cần đặt tên mô tả thao tác, chọn loại span phù hợp, ghi thuộc tính có ích, xử lý lỗi và luôn kết thúc span.

### 3.1 Tạo span và kết thúc đúng vòng đời

Ví dụ một dịch vụ checkout có bước xác nhận thanh toán. Tracer được giữ trong field và dùng lại:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Scope;

public void authorizePayment(String provider) {
    Span span = tracer.spanBuilder("checkout.authorize-payment")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("payment.provider", provider);
        paymentGateway.authorize();
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(
            StatusCode.ERROR,
            "payment authorization failed"
        );
        throw error;
    } finally {
        span.end();
    }
}
```

Các bước quan trọng trong ví dụ:

1. `spanBuilder(...)` tạo builder với tên span ổn định.
2. `setSpanKind(SpanKind.INTERNAL)` mô tả công việc nội bộ của ứng dụng.
3. `startSpan()` bắt đầu span.
4. `makeCurrent()` đặt span làm ngữ cảnh hiện tại trong phạm vi `Scope`.
5. `setAttribute(...)` thêm thông tin phục vụ lọc và chẩn đoán.
6. Khi có lỗi, `recordException(...)` ghi exception và `setStatus(ERROR, ...)` đánh dấu span lỗi.
7. `end()` kết thúc span trong khối `finally`, kể cả khi thao tác ném exception.

`Scope` phải được đóng để khôi phục context trước đó. Cú pháp try-with-resources giúp tránh quên đóng scope khi có nhánh return hoặc exception. Việc kết thúc span cũng phải được bảo đảm; nếu bỏ qua `end()`, span có thể không được chuyển cho processor để xuất.

### 3.2 Parent-child và context hiện tại

Khi một span được bắt đầu trong lúc đã có context hiện tại, span mới mặc định kế thừa context đó làm parent, trừ khi builder được cấu hình khác. Vì vậy, nếu span HTTP do Java agent tạo đang active, span nghiệp vụ tạo trong quá trình xử lý request sẽ trở thành span con.

```java
Span child = tracer.spanBuilder("checkout.validate-inventory")
    .startSpan();

try (Scope scope = child.makeCurrent()) {
    inventoryService.validate();
} finally {
    child.end();
}
```

Không cần tự sao chép Trace ID hoặc Span ID vào attributes để tạo quan hệ cha-con. Quan hệ này được lưu trong trace context. Chỉ ghi các ID thành thuộc tính riêng khi có mục đích truy vấn cụ thể và đã đánh giá tác động về dữ liệu.

### 3.3 Chọn SpanKind phù hợp

OpenTelemetry định nghĩa các loại span thường dùng:

| SpanKind | Ý nghĩa | Ví dụ |
|---|---|---|
| `INTERNAL` | Công việc nội bộ trong tiến trình | Tính tổng đơn hàng |
| `SERVER` | Tiếp nhận và xử lý request từ bên ngoài | HTTP server nhận request |
| `CLIENT` | Gọi một hệ thống hoặc dịch vụ khác | HTTP client gọi inventory API |
| `PRODUCER` | Tạo và gửi message | Gửi sự kiện OrderCreated |
| `CONSUMER` | Nhận và xử lý message | Consumer xử lý OrderCreated |

Nếu HTTP server/client hoặc messaging instrumentation đã tạo span ở ranh giới giao tiếp, không tạo một span thủ công khác có cùng vai trò chỉ để lặp lại thông tin. Hãy tạo span INTERNAL cho bước nghiệp vụ bên trong, hoặc chỉ tự tạo SERVER/CLIENT/PRODUCER/CONSUMER khi thư viện chưa được instrument và nhóm thực sự cần tự quản lý ranh giới đó.

### 3.4 Attributes, events, status và links

Attributes mô tả span bằng các cặp khóa-giá trị có kiểu. Nên dùng tên rõ ràng, ổn định và nhất quán. Có thể dùng semantic conventions khi thuộc tính mô tả một loại thao tác đã có quy ước; thuộc tính nghiệp vụ riêng nên có namespace riêng, ví dụ `checkout.*` hoặc `payment.*`.

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;

span.setAttribute("checkout.currency", "VND");
span.setAttribute("checkout.item_count", 3L);
span.setAttribute("checkout.expedited", false);
```

Events ghi lại điểm đáng chú ý trong vòng đời span mà không nhất thiết cần một span con riêng:

```java
span.addEvent(
    "checkout.discount-applied",
    Attributes.of(
        AttributeKey.stringKey("discount.type"), "campaign"
    )
);
```

Status thể hiện kết quả tổng quát của span. Span mặc định không cần được đánh dấu ERROR khi một kết quả nghiệp vụ bình thường xảy ra, ví dụ khách hàng không đủ điều kiện khuyến mãi. Hãy phân biệt lỗi kỹ thuật với kết quả hợp lệ theo quy tắc nghiệp vụ. Nếu thao tác thất bại do exception hoặc lỗi hệ thống, ghi exception và đặt status phù hợp.

Links liên kết span với một hoặc nhiều span khác khi quan hệ không phù hợp với mô hình parent-child, chẳng hạn một tác vụ batch gom nhiều message từ các trace khác nhau. Không ép mọi luồng xử lý vào một cây cha-con nếu mô hình thực tế có nhiều nguồn độc lập.

### 3.5 Sampling ảnh hưởng đến span thủ công như thế nào?

Sampler thường quyết định tại thời điểm span gốc bắt đầu liệu trace có được ghi nhận hay không. Span thủ công tạo bên trong trace sẽ tuân theo quyết định sampling của context đó. Nếu trace bị sampler loại bỏ, span có thể không được ghi và không được xuất dù mã vẫn gọi API.

Có thể kiểm tra `span.isRecording()` trước khi thực hiện một thao tác tính toán thuộc tính tốn kém, nhưng không nên dùng điều kiện này để thay đổi kết quả nghiệp vụ. Sampling là chính sách quan sát, không được ảnh hưởng đến logic xử lý đơn hàng hoặc thanh toán.

## 4. Đo lường bằng Metrics API

Metrics bổ sung cho traces bằng các phép đo tổng hợp. Trace giúp hiểu một request cụ thể; metric cho thấy hành vi của nhiều request theo thời gian.

### 4.1 Counter, UpDownCounter và Histogram

| Instrument | Cách hoạt động | Trường hợp dùng |
|---|---|---|
| Counter | Chỉ tăng | Số checkout thành công, số lỗi |
| UpDownCounter | Có thể tăng hoặc giảm | Số tác vụ đang chờ, số kết nối đang hoạt động |
| Histogram | Ghi nhận phân bố giá trị | Thời gian xử lý, kích thước payload |
| Observable Gauge | Thu thập giá trị quan sát tại thời điểm đọc | Dung lượng hoặc số lượng hiện thời từ nguồn bên ngoài |

Ví dụ tạo metric đếm số checkout hoàn tất và đo thời gian xác nhận:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;

public final class CheckoutMetrics {
    private final LongCounter checkoutCompleted;
    private final DoubleHistogram authorizationDuration;

    public CheckoutMetrics(OpenTelemetry openTelemetry) {
        Meter meter = openTelemetry.getMeter(
            "com.example.checkout",
            "1.0.0"
        );

        checkoutCompleted = meter.counterBuilder("checkout.completed")
            .setDescription("Number of completed checkouts")
            .setUnit("{checkout}")
            .build();

        authorizationDuration = meter.histogramBuilder(
            "checkout.authorization.duration"
        )
            .setDescription("Time spent authorizing a checkout")
            .setUnit("s")
            .build();
    }

    public void recordCheckoutCompleted(double durationSeconds) {
        Attributes success = Attributes.of(
            AttributeKey.stringKey("checkout.result"), "success"
        );
        checkoutCompleted.add(1, success);
        authorizationDuration.record(durationSeconds, success);
    }
}
```

Khi thao tác hoàn tất, service gọi phương thức đã đóng gói:

```java
checkoutMetrics.recordCheckoutCompleted(durationSeconds);
```

Đơn vị của histogram là giây vì ví dụ đặt unit là `s`. Nếu đo bằng mili giây, hãy chuyển đổi hoặc khai báo đơn vị tương ứng một cách nhất quán. Tên metric nên mô tả đại lượng được đo; đơn vị nên thể hiện rõ trong metadata.

### 4.2 Chọn thuộc tính metric có cardinality thấp

Attributes của metric trở thành chiều phân nhóm chuỗi thời gian. Nếu một thuộc tính có hàng triệu giá trị khác nhau, backend có thể phải tạo rất nhiều chuỗi thời gian, làm tăng bộ nhớ và chi phí truy vấn.

Các thuộc tính thường có cardinality kiểm soát được:

- Kết quả theo một tập hữu hạn: `success`, `rejected`, `error`.
- Phương thức hoặc loại thao tác có tập giá trị giới hạn.
- Tên dịch vụ, môi trường hoặc phiên bản triển khai.
- Nhóm nghiệp vụ được định nghĩa trước, ví dụ `standard`, `express`.

Tránh dùng user ID, order ID, session ID, request ID hoặc giá trị tùy ý từ đầu vào làm thuộc tính metric. Các giá trị này có thể phù hợp trong span hoặc log đã kiểm soát quyền truy cập và retention, nhưng thường không phù hợp làm nhãn metric đại trà.

### 4.3 Đo thời lượng đúng cách

Đo thời lượng bằng đồng hồ đơn điệu để tránh sai lệch khi đồng hồ hệ thống được điều chỉnh. Trong Java, `System.nanoTime()` phù hợp để tính khoảng thời gian:

```java
long startedAt = System.nanoTime();

try {
    paymentGateway.authorize();
} finally {
    double elapsedSeconds =
        (System.nanoTime() - startedAt) / 1_000_000_000.0;

    authorizationDuration.record(elapsedSeconds);
}
```

Nếu đã có span cho thao tác, timestamp và duration của span cung cấp thời gian thực hiện để truy vết một lần gọi. Histogram vẫn cần thiết để quan sát phân bố thời gian của toàn bộ lưu lượng, tính percentile và phát hiện xu hướng.

## 5. Gắn đo lường thủ công vào Spring Boot

Trong ứng dụng Spring Boot, nên tập trung mã instrumentation trong một thành phần có trách nhiệm rõ ràng. Bean này giữ Tracer và Meter, còn service nghiệp vụ gọi các phương thức có tên thể hiện mục đích đo lường.

### 5.1 Tạo thành phần telemetry có thể inject

Ví dụ sau giả định ứng dụng đã có bean `OpenTelemetry` trong Spring context. Nếu dùng Java agent, có thể đăng ký một bean wrapper trỏ đến instance global mà agent đã khởi tạo:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.OpenTelemetry;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OpenTelemetryConfiguration {
    @Bean
    OpenTelemetry openTelemetry() {
        return GlobalOpenTelemetry.get();
    }
}
```

Nếu ứng dụng tự cấu hình SDK, bean này cần trả về instance SDK đã được khởi tạo ở cấu hình tập trung. Không tạo SDK mới mỗi lần Spring yêu cầu bean.

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.api.metrics.Meter;
import org.springframework.stereotype.Component;

@Component
public class CheckoutTelemetry {
    private final Tracer tracer;
    private final Meter meter;

    public CheckoutTelemetry(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer(
            "com.example.checkout",
            "1.0.0"
        );
        this.meter = openTelemetry.getMeter(
            "com.example.checkout",
            "1.0.0"
        );
    }

    public Tracer tracer() {
        return tracer;
    }

    public Meter meter() {
        return meter;
    }
}
```

Trong ứng dụng thực tế, có thể đóng gói các phương thức nghiệp vụ như `recordCheckoutCompleted(...)` hoặc `startAuthorizationSpan(...)` thay vì công khai Meter/Tracer cho mọi lớp. API hẹp giúp nhóm kiểm soát tên span, thuộc tính và cardinality nhất quán.

Một service sử dụng thành phần telemetry:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Scope;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {
    private final CheckoutTelemetry telemetry;
    private final PaymentGateway paymentGateway;

    public CheckoutService(
        CheckoutTelemetry telemetry,
        PaymentGateway paymentGateway
    ) {
        this.telemetry = telemetry;
        this.paymentGateway = paymentGateway;
    }

    public void authorize(String provider) {
        Span span = telemetry.tracer()
            .spanBuilder("checkout.authorize")
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("payment.provider", provider);
            paymentGateway.authorize(provider);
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

Các import của `Span`, `Scope` và `StatusCode` cần được khai báo trong lớp service. Ví dụ tập trung vào cấu trúc sử dụng; trong mã production nên tránh để service tự định nghĩa lại tên thuộc tính và quy tắc xử lý lỗi ở nhiều nơi.

### 5.2 Tránh span trùng với instrumentation tự động

Nếu Java agent đã tạo span server cho controller và span client cho lời gọi HTTP, mã thủ công nên tạo span cho bước nghiệp vụ bên trong. Ví dụ:

```text
HTTP POST /orders                 (SERVER - agent)
  checkout.validate-customer      (INTERNAL - manual)
  checkout.calculate-total        (INTERNAL - manual)
  HTTP POST /inventory/reserve    (CLIENT - agent)
  checkout.persist-order          (INTERNAL - manual)
```

Nếu tạo thêm một span SERVER thủ công quanh controller trong khi agent đã tạo span SERVER, trace có thể chứa hai span mô tả cùng một request. Trước khi bổ sung instrumentation, kiểm tra agent đang instrument thư viện nào và xác định khoảng trống thực sự cần lấp.

### 5.3 Resource và service identity

Manual instrumentation không nên tự gắn `service.name` vào mọi span. Resource mô tả thực thể phát ra telemetry và thường được thiết lập khi SDK khởi tạo hoặc qua cấu hình Java agent. Các giá trị thường dùng gồm:

- `service.name`: tên ổn định của dịch vụ, ví dụ `orders-api`.
- `service.namespace`: nhóm hoặc miền dịch vụ, ví dụ `commerce`.
- `service.version`: phiên bản đang triển khai.
- `deployment.environment.name`: môi trường như `staging` hoặc `production`.

Đặt resource một lần ở cấp SDK để traces, metrics và logs cùng nhận diện một dịch vụ nhất quán. Instrumentation scope như `com.example.checkout` cho biết thành phần nào phát ra telemetry; nó không thay thế service resource.

## 6. Truyền context qua luồng bất đồng bộ và ranh giới dịch vụ

Context propagation bảo đảm span được tạo ở các thành phần khác nhau vẫn liên kết với cùng trace. Trên luồng đồng bộ, OpenTelemetry Java dùng context hiện tại gắn với thread trong scope. Khi chuyển sang executor hoặc callback, context không tự động được truyền qua mọi API bất đồng bộ.

### 6.1 Truyền context qua Executor

Có thể chụp context hiện tại và bọc Runnable trước khi gửi vào executor:

```java
Context parentContext = Context.current();

executor.execute(parentContext.wrap(() -> {
    Span span = tracer.spanBuilder("checkout.async-risk-check")
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        riskService.check();
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
        throw error;
    } finally {
        span.end();
    }
}));
```

Context được chụp tại thời điểm tạo tác vụ, sau đó được kích hoạt trong lúc Runnable chạy. Nếu bỏ qua bước này, span mới có thể không có parent mong muốn và trace bị tách. Một số framework hoặc instrumentation đã tự truyền context; không bọc lặp lại nếu framework đã đảm nhiệm.

### 6.2 Truyền context qua HTTP hoặc messaging

Với HTTP, W3C Trace Context thường dùng header `traceparent` để mang Trace ID, Span ID và cờ trace. HTTP instrumentation tự động thường trích xuất context ở request vào và chèn context vào request ra. Nếu tự xây dựng client hoặc messaging adapter chưa được instrument, cần dùng TextMapPropagator để inject và extract context vào carrier.

Ví dụ khái niệm với carrier là map header:

```java
Map<String, String> headers = new HashMap<>();

TextMapPropagator propagator =
    openTelemetry.getPropagators().getTextMapPropagator();

TextMapSetter<Map<String, String>> setter =
    (carrier, key, value) -> carrier.put(key, value);

propagator.inject(Context.current(), headers, setter);
```

Ở phía nhận, dùng getter để đọc header và extract context trước khi tạo span:

```java
TextMapGetter<Map<String, String>> getter =
    new TextMapGetter<>() {
        @Override
        public Iterable<String> keys(Map<String, String> carrier) {
            return carrier.keySet();
        }

        @Override
        public String get(Map<String, String> carrier, String key) {
            return carrier.get(key);
        }
    };

Context extracted = propagator.extract(
    Context.root(),
    incomingHeaders,
    getter
);

Span span = tracer.spanBuilder("message.process")
    .setParent(extracted)
    .setSpanKind(SpanKind.CONSUMER)
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    messageHandler.handle(message);
} finally {
    span.end();
}
```

Các ví dụ này minh họa API propagation; adapter thực tế phải dùng đúng carrier và header của giao thức đang chạy. Không tự tạo `traceparent` bằng cách nối chuỗi hoặc tự phân tích Trace ID. Hãy để propagator thực hiện theo chuẩn W3C đã cấu hình.

Baggage có thể truyền metadata bổ sung, nhưng dữ liệu sẽ đi qua nhiều dịch vụ và có thể bị xuất vào telemetry. Không đưa token, thông tin xác thực, dữ liệu cá nhân hoặc dữ liệu nhạy cảm vào baggage.

## 7. Logs và liên kết với trace

Logs ghi sự kiện chi tiết, còn span cung cấp cấu trúc thời gian và quan hệ trong request. Khi log được phát ra trong lúc span đang active, logging integration có thể bổ sung Trace ID và Span ID để liên kết log với trace.

Trong Spring Boot, ứng dụng thường tiếp tục dùng SLF4J với Logback hoặc logging framework hiện có. OpenTelemetry Java agent hoặc bridge phù hợp có thể tích hợp log record và trace context, tùy cấu hình và phiên bản. Cần xác nhận đường đi logs riêng: việc một dòng log xuất hiện trong console không chứng minh nó đã được xuất qua OpenTelemetry.

Ví dụ log trong phạm vi span:

```java
try (Scope scope = span.makeCurrent()) {
    logger.info("Starting payment authorization");
    paymentGateway.authorize();
    logger.info("Payment authorization completed");
}
```

Khi cấu hình logging correlation hoạt động, log có thể mang Trace ID và Span ID của span hiện tại. Không cần tự ghi các ID vào message bằng cách nối chuỗi. Ưu tiên trường có cấu trúc hoặc MDC do integration quản lý, đồng thời kiểm tra định dạng và exporter thực tế.

Nếu cần phát log record trực tiếp bằng OpenTelemetry Logs API, hãy kiểm tra mức hỗ trợ của phiên bản OpenTelemetry Java API/SDK và logging integration đang sử dụng. Tránh tạo song song log qua nhiều đường xuất mà không có chính sách chống trùng, vì cùng một sự kiện có thể xuất hiện nhiều lần trong backend.

## 8. Kiểm thử manual instrumentation

Instrumentation là một phần của hành vi quan sát và nên được kiểm tra bằng các test xác nhận tên span, quan hệ parent-child, thuộc tính và metric được ghi nhận. Không cần kết nối backend thật cho mọi unit test.

### 8.1 Dùng InMemorySpanExporter

Thư viện kiểm thử OpenTelemetry cung cấp exporter in-memory để thu các span đã hoàn tất. Ví dụ khởi tạo một tracer provider dùng trong test:

Các lớp in-memory nằm trong artifact kiểm thử `opentelemetry-sdk-testing`; các import được lược bớt trong ví dụ để tập trung vào cách cấu hình.

```java
InMemorySpanExporter exporter = InMemorySpanExporter.create();

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .addSpanProcessor(SimpleSpanProcessor.create(exporter))
    .build();

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .build();
```

Sau khi gọi phương thức nghiệp vụ, kiểm tra span đã hoàn tất:

```java
List<SpanData> spans = exporter.getFinishedSpanItems();

assertThat(spans)
    .anySatisfy(span -> {
        assertThat(span.getName())
            .isEqualTo("checkout.authorize-payment");
        assertThat(span.getStatus().getStatusCode())
            .isEqualTo(StatusCode.ERROR);
    });
```

Ví dụ kiểm tra status ERROR cần kích hoạt nhánh lỗi của phương thức. Với nhánh thành công, kiểm tra tên span, attribute và parent span. Test nên đóng provider sau khi hoàn tất để giải phóng tài nguyên.

### 8.2 Kiểm tra metrics trong test

Có thể dùng metric reader in-memory của OpenTelemetry SDK để thu metric point mà không cần backend. Test nên xác nhận:

- Instrument được tạo với tên và unit mong muốn.
- Counter tăng đúng số lần sau khi gọi nghiệp vụ.
- Histogram nhận được các phép đo và có thuộc tính phù hợp.
- Attributes không chứa ID biến thiên cao.
- Metric vẫn được xuất theo cấu hình reader khi flush hoặc collect.

Khi test code dùng global OpenTelemetry, cần dọn trạng thái global giữa các test hoặc ưu tiên inject instance riêng. Nếu nhiều test cùng thay đổi global provider, kết quả có thể phụ thuộc thứ tự chạy và gây lỗi khó tái hiện.

## 9. Các lỗi thường gặp khi đo lường thủ công

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Span không xuất hiện | SDK chưa được cấu hình, sampler loại trace hoặc span chưa end | Kiểm tra SDK, sampler, vòng đời span và exporter |
| Span không có parent | Context không active hoặc mất khi chuyển thread | Dùng Scope và bọc task bằng Context |
| Trace có span trùng | Agent và manual instrumentation cùng tạo một ranh giới | Xác định trách nhiệm từng span, giữ span thủ công cho nghiệp vụ |
| Span không báo lỗi | Exception bị nuốt hoặc không đặt status | Ghi exception, đặt ERROR khi thao tác thực sự thất bại |
| Metrics tăng quá nhiều chuỗi thời gian | Attributes có cardinality cao | Loại bỏ ID tùy biến, dùng tập giá trị hữu hạn |
| Log không liên kết với trace | Logging integration không mang trace context | Kiểm tra agent, bridge, MDC và cấu hình log exporter |
| Collector không nhận telemetry | Exporter, endpoint, protocol hoặc network sai | Kiểm tra cấu hình OTLP và receiver |
| Dữ liệu không có trên dashboard | Backend hoặc truy vấn chưa đúng | Truy vấn backend trực tiếp trước khi kiểm tra dashboard |

Một số nguyên tắc giúp giảm lỗi:

- Tạo và kết thúc span trong cùng một cấu trúc điều khiển có bảo đảm cleanup.
- Đóng Scope ngay sau vùng code cần context.
- Dùng Tracer và Meter dùng chung theo instrumentation scope, không tạo liên tục trong request.
- Đặt tên span và metric ổn định, mô tả thao tác thay vì giá trị động.
- Dùng semantic conventions khi có quy ước phù hợp.
- Không để việc sampling hoặc export ảnh hưởng đến kết quả nghiệp vụ.
- Không ghi dữ liệu nhạy cảm vào span, log hoặc baggage.
- Kiểm thử context propagation ở các ranh giới thread, HTTP và messaging.

## 10. Quy trình triển khai trong một dịch vụ Spring Boot

Khi thêm manual instrumentation vào dịch vụ đang chạy, có thể thực hiện theo trình tự:

1. **Xác định câu hỏi vận hành.** Chọn bước nghiệp vụ cần quan sát và quyết định cần trace, metric hay log.
2. **Kiểm tra instrumentation hiện có.** Xác định Java agent hoặc thư viện đã tạo span ở HTTP, database và messaging chưa.
3. **Thiết kế tên và thuộc tính.** Chọn tên span ổn định, loại span phù hợp, thuộc tính có cardinality thấp và semantic conventions khi có thể.
4. **Tập trung API trong thành phần dùng chung.** Khởi tạo Tracer/Meter một lần và inject vào service cần đo lường.
5. **Bảo đảm context.** Kiểm tra scope đồng bộ và propagation qua executor, HTTP hoặc messaging.
6. **Kiểm thử bằng dữ liệu in-memory.** Xác minh span, status, attributes, parent-child và metric.
7. **Kiểm tra đường xuất.** Xác nhận SDK exporter gửi đúng OTLP đến Collector, rồi kiểm tra backend và giao diện.
8. **Quan sát chi phí và chất lượng.** Theo dõi số lượng span, cardinality metric, kích thước log và dữ liệu nhạy cảm.

Manual instrumentation có giá trị khi dữ liệu được tạo đúng chỗ, có tên và thuộc tính nhất quán, giữ được context, và trả lời một câu hỏi vận hành cụ thể. Trong ứng dụng Java/Spring Boot, hãy để automatic instrumentation mô tả các ranh giới thư viện được hỗ trợ, còn OpenTelemetry API bổ sung các bước nghiệp vụ mà hệ thống cần hiểu rõ. Khi API, SDK và Collector được cấu hình theo cùng một mô hình, traces, metrics và logs có thể hỗ trợ chẩn đoán một request xuyên dịch vụ hiệu quả hơn.
