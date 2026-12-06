# Span nghiệp vụ với Tracer được ứng dụng cung cấp

OpenTelemetry Java Agent hoặc Spring Boot integration có thể tự động tạo span cho HTTP server, HTTP client, JDBC và messaging. Những span đó cho biết request đi qua thành phần kỹ thuật nào. Tuy nhiên, chúng chưa luôn thể hiện các bước nghiệp vụ mà đội phát triển cần quan sát, chẳng hạn xác thực đơn hàng, áp dụng khuyến mãi, giữ tồn kho hoặc phê duyệt thanh toán.

Ứng dụng có thể tạo **business span** bằng OpenTelemetry `Tracer` được cung cấp qua dependency injection. Tracer là API dùng để tạo span; ứng dụng đăng ký một bean Tracer từ đối tượng OpenTelemetry đã được cấu hình, sau đó inject bean này vào service cần instrument. Cách làm đó giữ phần nghiệp vụ độc lập với chi tiết exporter và Collector, đồng thời tạo các span có tên, attributes và ranh giới phản ánh đúng hoạt động của domain.

Bài học này tập trung vào việc cung cấp Tracer cho Spring Boot, sử dụng Tracer trong service, tạo quan hệ cha-con, ghi attributes/events/status, quản lý Scope và Context, cũng như kiểm thử span nghiệp vụ.

## 1. Khi nào cần business span?

Instrumentation tự động thường quan sát ranh giới thư viện hoặc framework. Ví dụ:

~~~text
HTTP server span
   |
   +-- Spring MVC / controller
          |
          +-- JDBC client span
          |
          +-- HTTP client span
~~~

Các span kỹ thuật này hữu ích để tìm request chậm ở database hoặc dependency bên ngoài. Nhưng một quy trình nghiệp vụ có thể gồm nhiều bước nằm bên trong cùng một service:

~~~text
HTTP server span
   |
   +-- checkout.place-order
          |
          +-- checkout.validate
          |
          +-- inventory.reserve
          |
          +-- payment.authorize
          |
          +-- checkout.persist
~~~

Business span bổ sung ngữ cảnh cho những bước có ý nghĩa với domain. Khi xem trace, người vận hành có thể biết bước nào thất bại hoặc tiêu tốn thời gian, thay vì chỉ thấy một span lớn bao quanh controller.

### 1.1. Chọn ranh giới span theo công việc

Một span nghiệp vụ nên đại diện cho một thao tác có:

- Tên ổn định, diễn tả hành động.
- Thời điểm bắt đầu và hoàn tất xác định được.
- Một tập attributes có ích để chẩn đoán.
- Kết quả có thể thành công, thất bại hoặc kết thúc theo trạng thái nghiệp vụ.
- Một phạm vi thời gian đủ ngắn để trace dễ đọc.

Ví dụ tên phù hợp: `checkout.validate`, `inventory.reserve`, `payment.authorize`.

Không đặt tên span bằng giá trị động như `checkout.order.839201` hoặc URL có ID. Tên span có cardinality cao làm truy vấn và tổng hợp khó hơn. ID của đơn hàng, nếu thực sự cần để điều tra, phải được cân nhắc như attribute có chính sách dữ liệu riêng; không đưa thông tin cá nhân hoặc bí mật vào span.

### 1.2. Không thay thế instrumentation tự động

Nếu Java Agent đã tạo span cho lời gọi JDBC, không cần tạo thêm business span có tên `jdbc.query` chỉ để lặp lại cùng thao tác. Thay vào đó, tạo span bao quanh một hành động domain như `checkout.calculate-total` hoặc `inventory.reserve`.

Một trace tốt kết hợp hai góc nhìn:

- Business span cho biết ứng dụng đang thực hiện bước nghiệp vụ nào.
- Span tự động cho biết thư viện hoặc dependency nào đang được gọi bên trong bước đó.

Span cha-con bổ sung thông tin cho nhau khi mỗi span có ranh giới và ý nghĩa riêng.

## 2. Tracer được cung cấp qua Spring dependency injection

`Tracer` thuộc OpenTelemetry API. Nó không tự gửi telemetry và không trực tiếp quản lý exporter. Tracer được lấy từ đối tượng `OpenTelemetry` đã được cấu hình bởi SDK hoặc integration của ứng dụng.

Trong Spring Boot, có thể đăng ký một bean Tracer từ bean OpenTelemetry hiện có:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Tracer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TelemetryConfiguration {

    @Bean
    public Tracer checkoutTracer(OpenTelemetry openTelemetry) {
        return openTelemetry.getTracer(
            "com.example.checkout",
            "1.0.0"
        );
    }
}
~~~

Tên `com.example.checkout` là instrumentation scope của module checkout; `1.0.0` là phiên bản instrumentation. Hãy chọn tên scope ổn định, không tạo scope mới cho từng request hoặc từng đơn hàng.

Bean `OpenTelemetry` phải được cung cấp bởi cấu hình SDK hoặc Spring integration đang dùng. Một số starter tự cấu hình và expose bean này; trong cấu hình khác, ứng dụng cần đăng ký bean từ SDK đã được cấu hình. Cách cung cấp bean phụ thuộc phiên bản và integration cụ thể.

### 2.1. Chỉ có một pipeline SDK do ứng dụng sở hữu

Nếu ứng dụng đã dùng Spring Boot starter hoặc Java Agent để quản lý OpenTelemetry SDK, hãy lấy Tracer từ instance OpenTelemetry tương ứng. Không tạo thêm `SdkTracerProvider` hoặc `OpenTelemetrySdk` riêng chỉ để inject vào một service.

Hai provider độc lập có thể tạo hai pipeline telemetry, hai Resource hoặc hai exporter. Kết quả là span nghiệp vụ có thể đi đến backend khác với span HTTP tự động, hoặc không xuất hiện trong cùng trace như mong đợi.

Nếu ứng dụng tự quản lý SDK, hãy cấu hình provider, Resource và exporter ở một nơi trung tâm, tạo một `OpenTelemetry` bean từ provider đó, rồi expose Tracer bean cho các module cần dùng.

### 2.2. Inject Tracer qua constructor

Service nhận Tracer qua constructor:

~~~java
import io.opentelemetry.api.trace.Tracer;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {
    private final Tracer tracer;

    public CheckoutService(Tracer checkoutTracer) {
        this.tracer = checkoutTracer;
    }
}
~~~

Constructor injection giúp dependency rõ ràng và dễ thay thế trong kiểm thử. Service không cần biết Tracer đến từ Java Agent, Spring Boot starter hay SDK do ứng dụng cấu hình.

Không gọi `GlobalOpenTelemetry.getTracer()` rải rác trong các service nếu ứng dụng đã có cơ chế dependency injection. Dùng một bean Tracer giúp quản lý instrumentation scope nhất quán và làm rõ dependency của component.

## 3. Tạo business span trong service

Một business span bắt đầu bằng `tracer.spanBuilder(...)`, sau đó gọi `startSpan()`. Để các span con và log trong phần xử lý nhận đúng parent, đặt span làm current bằng `makeCurrent()` trong một Scope.

Ví dụ:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

import org.springframework.stereotype.Service;

@Service
public class CheckoutService {
    private final Tracer tracer;
    private final OrderRepository orderRepository;

    public CheckoutService(
        Tracer checkoutTracer,
        OrderRepository orderRepository
    ) {
        this.tracer = checkoutTracer;
        this.orderRepository = orderRepository;
    }

    public Order placeOrder(String channel, int itemCount) {
        Span span = tracer.spanBuilder("checkout.place-order")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("checkout.channel", channel);
            span.setAttribute("checkout.item_count", itemCount);

            validateOrder();
            Order order = orderRepository.save(createOrder());

            span.setAttribute("checkout.result", "success");
            return order;
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(
                StatusCode.ERROR,
                "Order placement failed"
            );
            throw error;
        } finally {
            span.end();
        }
    }
}
~~~

Đây là ví dụ cấu trúc; các lớp `Order`, `OrderRepository`, `validateOrder()` và `createOrder()` đại diện cho code domain của ứng dụng.

Các bước quan trọng:

1. Tạo span với tên nghiệp vụ ổn định.
2. Chọn `SpanKind.INTERNAL` cho thao tác nội bộ trong service.
3. Đặt span làm current trong Scope.
4. Ghi attributes và events cần thiết.
5. Ghi nhận exception và status khi có lỗi.
6. Kết thúc span trong `finally` để mọi đường thực thi đều đóng span.

### 3.1. SpanKind cho business operation

`SpanKind.INTERNAL` thường phù hợp với công việc nội bộ của service như kiểm tra dữ liệu, tính giá hoặc áp dụng chính sách. `SpanKind.SERVER` dành cho thao tác nhận request từ bên ngoài; `CLIENT` dành cho lời gọi ra dependency; `PRODUCER` và `CONSUMER` dành cho luồng messaging theo ngữ nghĩa tương ứng.

Không gán `SERVER` cho mọi business span. Nếu HTTP instrumentation đã tạo server span, business operation bên trong thường là span INTERNAL con của server span đó.

### 3.2. Vì sao phải gọi makeCurrent()?

`startSpan()` tạo span nhưng không tự đặt span đó thành current. `makeCurrent()` mở một Scope để gắn span vào Context hiện tại trên thread đang thực thi.

Trong thời gian Scope còn mở:

- `Span.current()` trả về span nghiệp vụ vừa tạo.
- Span mới được tạo mặc định có thể lấy span hiện tại làm parent.
- Logging integration có thể đọc Context để gắn trace ID và span ID vào log.
- Các API cần Context hiện tại có thể dùng đúng trace context.

Khi Scope đóng, Context trước đó được khôi phục. Scope phải được đóng trong cùng đoạn thực thi và thread đã mở nó. Dùng try-with-resources để tránh quên đóng Scope.

### 3.3. Luôn kết thúc span

Mỗi span do ứng dụng tạo phải được kết thúc đúng một lần. Nếu bỏ quên `span.end()`, span có thể không được hoàn tất và không xuất hiện như mong muốn trong pipeline.

Đặt `span.end()` trong `finally` để xử lý cả thành công lẫn exception. Không kết thúc span ngay sau khi đăng ký callback bất đồng bộ nếu công việc vẫn còn chạy; trong trường hợp đó, quyền sở hữu span phải được giữ đến callback hoặc stage terminal.

## 4. Tạo span con cho từng bước nghiệp vụ

Khi business span cha đang là current, một service con có thể tạo span riêng bằng cùng Tracer hoặc Tracer thuộc instrumentation scope khác. Span mới mặc định kế thừa Context hiện tại làm parent.

Ví dụ service giữ tồn kho:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import org.springframework.stereotype.Service;

@Service
public class InventoryService {
    private final Tracer tracer;
    private final InventoryRepository inventoryRepository;

    public InventoryService(
        Tracer checkoutTracer,
        InventoryRepository inventoryRepository
    ) {
        this.tracer = checkoutTracer;
        this.inventoryRepository = inventoryRepository;
    }

    public Reservation reserve(String sku, int quantity) {
        Span span = tracer.spanBuilder("inventory.reserve")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("inventory.quantity", quantity);

            Reservation reservation =
                inventoryRepository.reserve(sku, quantity);

            span.setAttribute("inventory.result", "reserved");
            return reservation;
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR, "Inventory reservation failed");
            throw error;
        } finally {
            span.end();
        }
    }
}
~~~

Khi `CheckoutService` gọi `InventoryService.reserve()` trong Scope của `checkout.place-order`, trace có quan hệ:

~~~text
checkout.place-order
   |
   +-- inventory.reserve
~~~

Nếu `inventory.reserve` gọi JDBC, JDBC instrumentation có thể tạo thêm client span bên dưới. Như vậy, trace thể hiện cả bước nghiệp vụ và dependency kỹ thuật.

### 4.1. Không cần truyền Tracer qua từng phương thức

Tracer là dependency của component tạo span, không phải dữ liệu của request. Hãy inject Tracer vào service hoặc component cần tạo span. Không thêm tham số `Tracer` vào mọi phương thức nghiệp vụ và không truyền Tracer qua các tầng chỉ để chuyển tiếp.

Context trace được quản lý riêng bằng OpenTelemetry Context. Span hiện tại được kế thừa qua Scope khi các phương thức chạy đồng bộ trong cùng execution context.

### 4.2. Parent mặc định và setParent()

Mặc định, SpanBuilder dùng Context hiện tại để xác định parent. Vì vậy, nếu business span cha đã được đặt current, span con được tạo trong phạm vi đó sẽ tự nối vào trace.

Chỉ dùng `setParent(...)` khi cần chỉ định một Context khác với Context hiện tại theo chủ đích, ví dụ tạo span từ một context đã extract hoặc một context được giữ lại cho callback. Không đặt parent tùy tiện vì có thể tạo trace rời rạc hoặc sai quan hệ cha-con.

## 5. Ghi attributes có ích cho nghiệp vụ

Attributes bổ sung dữ liệu để lọc và phân tích span. Chọn các thuộc tính giúp trả lời câu hỏi vận hành:

- Thao tác thuộc kênh nào?
- Loại kết quả nào xảy ra?
- Có bao nhiêu item được xử lý?
- Quy trình đi theo nhánh nghiệp vụ nào?
- Phiên bản chính sách hoặc phương thức xử lý nào được áp dụng?

Ví dụ:

~~~java
span.setAttribute("checkout.channel", "mobile");
span.setAttribute("checkout.item_count", 3);
span.setAttribute("checkout.result", "accepted");
~~~

### 5.1. Dùng tên attribute có namespace

Đặt tên attribute theo domain để tránh trùng với semantic conventions hoặc thuộc tính của instrumentation khác. Nếu OpenTelemetry đã định nghĩa semantic convention phù hợp, ưu tiên dùng tên chuẩn đó.

Ví dụ `http.request.method`, `http.route` và `server.address` là các thuộc tính thuộc ngữ cảnh HTTP; các thuộc tính như `checkout.channel` hoặc `inventory.quantity` có thể là thuộc tính nghiệp vụ riêng.

### 5.2. Kiểm soát cardinality và dữ liệu nhạy cảm

Không đưa mọi dữ liệu domain vào span. Tránh ghi:

- Access token, mật khẩu, cookie hoặc authorization header.
- Email, số điện thoại, địa chỉ hoặc dữ liệu cá nhân không cần thiết.
- Nội dung request/response có thể chứa bí mật.
- ID động nếu không có nhu cầu điều tra được phê duyệt.
- Giá trị không giới hạn làm khó truy vấn hoặc tăng chi phí lưu trữ.

Attributes có cardinality cao không giống metric labels, nhưng chúng vẫn làm tăng dung lượng trace và có thể ảnh hưởng hiệu năng truy vấn. Nếu cần tham chiếu một entity, cân nhắc dùng ID nội bộ đã được chính sách dữ liệu cho phép và giới hạn quyền truy cập trace.

### 5.3. Đặt attributes trước startSpan khi sampler cần dùng

Sampler ra quyết định lúc span bắt đầu. Nếu một attribute cần tham gia head sampling, phải đặt nó trên SpanBuilder trước `startSpan()`:

~~~java
Span span = tracer.spanBuilder("checkout.place-order")
    .setAttribute("checkout.channel", channel)
    .startSpan();
~~~

Attributes được thêm sau khi span bắt đầu hữu ích cho truy vấn và chẩn đoán, nhưng không thể thay đổi sampling decision đã được đưa ra.

## 6. Ghi events, status và exception

Attributes mô tả đặc điểm của span; events đánh dấu một sự kiện xảy ra tại một thời điểm trong vòng đời span.

Ví dụ:

~~~java
span.addEvent("checkout.validation.started");
span.addEvent("checkout.discount.applied");
span.addEvent("checkout.payment.confirmed");
~~~

Không tạo event cho mọi bước lặp hoặc mọi item nếu số lượng quá lớn. Hãy chọn các mốc quan trọng giúp giải thích trạng thái của quy trình.

### 6.1. Đặt status khi thao tác thất bại

OpenTelemetry span status có các trạng thái chính:

- `UNSET`: trạng thái mặc định, chưa đưa ra kết luận rõ ràng.
- `OK`: thao tác được xác nhận thành công.
- `ERROR`: thao tác gặp lỗi.

Thông thường, không cần đặt `OK` cho mọi span thành công; để `UNSET` nếu không có lý do nghiệp vụ cần đánh dấu rõ. Khi có lỗi thực sự, đặt `ERROR` cùng mô tả ngắn, không chứa dữ liệu nhạy cảm.

~~~java
try {
    performPayment();
} catch (PaymentException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR, "Payment authorization failed");
    throw error;
}
~~~

`recordException()` ghi exception dưới dạng event có các thuộc tính liên quan. `setStatus(ERROR, ...)` biểu thị kết quả của span. Hai thao tác phục vụ hai mục đích khác nhau và thường được dùng cùng nhau khi exception làm thao tác thất bại.

### 6.2. Phân biệt lỗi kỹ thuật và kết quả nghiệp vụ dự kiến

Không phải mọi kết quả không thành công đều là lỗi hệ thống. Ví dụ, một đơn hàng bị từ chối vì không đủ điều kiện có thể là kết quả nghiệp vụ hợp lệ. Tùy semantics của thao tác, có thể ghi `checkout.result=rejected` và event mô tả quyết định mà không đặt span status ERROR.

Ngược lại, timeout database hoặc lỗi kết nối payment service thường là lỗi kỹ thuật cần ghi exception và status ERROR. Hãy chọn status theo ý nghĩa của span, không chỉ dựa vào việc response có phải 2xx hay không.

## 7. Kết hợp business span với log correlation

Khi business span được đặt current, logging integration có thể gắn Trace ID và Span ID hiện tại vào log. Nhờ vậy, log trong bước `inventory.reserve` có thể được tìm trực tiếp từ span tương ứng.

~~~java
try (Scope scope = span.makeCurrent()) {
    logger.info("Reserving inventory for checkout");
    inventoryService.reserve(sku, quantity);
}
~~~

Nếu logging integration hỗ trợ MDC hoặc OpenTelemetry Logs, log có thể mang các trường trace context. Không cần tự thêm Trace ID vào từng message nếu hệ thống đã có cơ chế correlation tự động.

Log được ghi ngoài Scope có thể không có Span ID của business operation. Vì vậy, hãy giữ Scope mở đúng trong thời gian xử lý đồng bộ mà span đại diện.

## 8. Context propagation khi công việc bất đồng bộ

Trong luồng đồng bộ, Scope giữ span current trong suốt đoạn xử lý. Với executor hoặc callback chạy trên thread khác, Context của thread gọi không tự động xuất hiện ở thread worker trong mọi trường hợp.

Nếu Spring/Java Agent integration đã hỗ trợ Context propagation cho executor hoặc framework đang dùng, hãy ưu tiên cơ chế đó. Nếu không, chụp Context khi khởi chạy tác vụ và bọc Runnable:

~~~java
import io.opentelemetry.context.Context;

public void scheduleInventoryCheck(Executor executor) {
    Context capturedContext = Context.current();

    executor.execute(capturedContext.wrap(() -> {
        Span span = tracer.spanBuilder("inventory.async-check")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            inventoryService.checkAvailability();
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR, "Async inventory check failed");
            throw error;
        } finally {
            span.end();
        }
    }));
}
~~~

Context đã chụp mang parent span hiện tại sang worker. Khi worker tạo span mới, span đó có thể trở thành con của business span ban đầu. `Context.wrap()` khôi phục Context trước đó sau khi Runnable kết thúc.

Không giữ Scope của thread gọi mở trong lúc chờ tác vụ. Scope chỉ bao phủ đoạn thực thi trên thread đã mở nó; callback hoặc worker mở Scope riêng từ Context được truyền sang.

### 8.1. Span bất đồng bộ phải kết thúc ở terminal callback

Nếu business operation trả về Future hoặc đăng ký callback, không kết thúc span ngay sau khi gọi API bất đồng bộ. Span phải bao phủ đúng công việc mà nó đại diện và kết thúc khi stage/callback terminal hoàn tất, thất bại, timeout hoặc bị hủy theo hợp đồng của tác vụ.

Mọi đường terminal cần ghi trạng thái phù hợp và chỉ gọi `span.end()` một lần. Nếu timeout và callback có thể xảy ra đồng thời, cần bộ điều phối để tránh hai nhánh cùng kết thúc hoặc ghi trạng thái sau khi span đã đóng.

## 9. Tạo span trong Spring MVC, WebFlux và message consumer

### 9.1. Spring MVC

Với Spring MVC, server instrumentation thường tạo server span khi request đến. Controller hoặc service có thể inject Tracer và tạo business span INTERNAL bên trong server span.

Không tạo một server span thủ công cho cùng HTTP request nếu instrumentation đã làm việc đó. Hãy dùng business span cho bước domain có ý nghĩa riêng.

### 9.2. Spring WebFlux

WebFlux chạy trên Reactor và có thể chuyển qua nhiều scheduler. Context propagation cần tương thích với Reactor instrumentation và phiên bản integration đang dùng. Không giả định ThreadLocal/MDC luôn được giữ khi pipeline chuyển thread.

Khi tạo business span trong reactive flow, hãy dùng cơ chế Context propagation được hỗ trợ và kiểm thử span parent, log correlation ở các operator chạy trên scheduler khác.

### 9.3. Message consumer

Với message consumer, instrumentation có thể extract trace context từ message headers và tạo consumer span. Business span xử lý message nên là span con của consumer span nếu Context đã được đặt current.

Nếu message không có trace context hợp lệ, consumer instrumentation có thể tạo trace mới theo cấu hình. Không tự tạo Trace ID riêng cho business span nếu đã có Context từ message.

## 10. Kiểm thử business span

Nên kiểm thử cả cấu trúc trace và dữ liệu được ghi, không chỉ xác nhận phương thức nghiệp vụ trả kết quả.

Trong môi trường test, có thể cấu hình `SdkTracerProvider` cùng `InMemorySpanExporter` từ artifact kiểm thử của OpenTelemetry SDK. Gọi service, flush hoặc shutdown provider theo cách test setup hỗ trợ, rồi kiểm tra các span đã được export.

Các điểm cần xác minh:

- Span có tên nghiệp vụ ổn định.
- SpanKind là INTERNAL cho business operation.
- Parent Span ID đúng khi gọi trong server span hoặc business span cha.
- Attributes và events có giá trị mong đợi.
- Exception làm span có status ERROR và event exception.
- Span luôn kết thúc ở cả đường thành công và thất bại.
- Context được khôi phục sau khi Scope đóng.
- Callback async giữ đúng Trace ID và quan hệ cha-con.

### 10.1. Kiểm tra quan hệ cha-con

Một test tích hợp có thể tạo parent span, đặt nó current, gọi service có business span rồi kiểm tra:

~~~text
parent span
   |
   +-- checkout.place-order
          |
          +-- inventory.reserve
~~~

Nếu các span có cùng Trace ID nhưng parent Span ID không đúng, hãy kiểm tra thời điểm gọi `makeCurrent()`, Scope và Context propagation. Nếu span nghiệp vụ xuất hiện ở trace khác, kiểm tra service có dùng cùng OpenTelemetry instance với instrumentation HTTP hay không.

### 10.2. Kiểm tra exception và cleanup

Tạo test cho cả trường hợp repository ném exception. Xác nhận:

- Exception được truyền theo hợp đồng của service.
- Span được kết thúc.
- Status là ERROR khi đây là lỗi kỹ thuật.
- Scope được đóng và Context trước đó được khôi phục.
- Log sau khi service trả về không vô tình mang Span ID của span đã kết thúc.

## 11. Những lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Business span không xuất hiện | Tracer đến từ provider không có exporter/reader phù hợp | Dùng OpenTelemetry instance đang quản lý pipeline của ứng dụng |
| Business span nằm trong trace khác | Tạo provider riêng hoặc mất parent Context | Dùng cùng OpenTelemetry bean và kiểm tra Scope |
| Span con trở thành root | Span cha chưa được đặt current | Gọi `makeCurrent()` quanh phần xử lý |
| Log không có Span ID nghiệp vụ | Log được ghi ngoài Scope hoặc Context không truyền qua async | Kiểm tra Context tại thời điểm ghi log |
| Span bị mở quá lâu | Thiếu `span.end()` hoặc kết thúc sai nhánh async | Dùng `finally` hoặc terminal callback |
| Có span trùng với JDBC/HTTP | Business span mô tả cùng thao tác kỹ thuật | Đặt tên theo domain và giữ ranh giới khác nhau |
| Trace thiếu attributes | Attribute được thêm sai span hoặc tên không nhất quán | Kiểm tra current span và schema attributes |
| Trace volume tăng mạnh | Tạo span cho từng vòng lặp hoặc thao tác quá nhỏ | Chọn ranh giới nghiệp vụ có giá trị chẩn đoán |
| Span thành công bị đánh dấu ERROR | Dùng status theo exception đã được xử lý như kết quả nghiệp vụ | Phân biệt lỗi kỹ thuật và kết quả domain |
| Span async không có parent | Context không được truyền sang worker | Dùng agent/framework propagation hoặc Context.wrap() |

## 12. Nguyên tắc thiết kế Tracer trong Spring Boot

- Expose một bean Tracer từ OpenTelemetry instance mà ứng dụng đang sử dụng.
- Inject Tracer qua constructor vào component cần tạo business span.
- Dùng instrumentation scope ổn định và có phiên bản.
- Chọn tên span theo hành động domain, không chứa ID động.
- Dùng INTERNAL cho business operation chạy bên trong service.
- Mở Scope bằng try-with-resources để đặt span current và tự khôi phục Context.
- Ghi attributes/events có ích, tránh dữ liệu nhạy cảm và cardinality không cần thiết.
- Ghi exception và status ERROR cho lỗi kỹ thuật thực sự.
- Kết thúc span ở mọi đường thực thi, kể cả async terminal path.
- Tận dụng instrumentation tự động cho HTTP, JDBC và messaging; không tạo span trùng.
- Kiểm tra parent-child relationship và log correlation trên trace thực tế.
- Không tạo SDK/provider riêng nếu integration hiện tại đã sở hữu pipeline.

## 13. Checklist triển khai

- [ ] Ứng dụng có một OpenTelemetry instance được cấu hình và expose qua Spring.
- [ ] Bean Tracer được tạo từ `OpenTelemetry.getTracer(scopeName, version)`.
- [ ] Service nhận Tracer bằng constructor injection.
- [ ] Business span có tên ổn định và SpanKind phù hợp.
- [ ] Span được đặt current bằng Scope trong phần xử lý.
- [ ] Span con kế thừa parent Context đúng.
- [ ] Attributes không chứa secret hoặc ID động không cần thiết.
- [ ] Events đánh dấu các mốc nghiệp vụ quan trọng.
- [ ] Exception và status phản ánh đúng kết quả thao tác.
- [ ] `span.end()` được gọi đúng một lần trên mọi đường kết thúc.
- [ ] Context được truyền đúng qua executor, callback và reactive scheduler.
- [ ] Không tạo provider hoặc span trùng với instrumentation tự động.
- [ ] Kiểm thử tên, attributes, status và quan hệ cha-con bằng exporter kiểm thử.
- [ ] Xác nhận business span xuất hiện cùng trace HTTP hoặc message trên backend.

## Kết luận

Trong Spring Boot, ứng dụng có thể cung cấp một bean `Tracer` từ OpenTelemetry instance đã được cấu hình và inject nó vào các service cần tạo business span. Service dùng Tracer để mô tả các bước domain, đặt span làm current bằng Scope, ghi attributes/events và đánh dấu lỗi trước khi kết thúc span. Khi dùng chung OpenTelemetry instance với instrumentation tự động, truyền Context đúng qua async và chọn ranh giới nghiệp vụ rõ ràng, trace sẽ kết hợp được góc nhìn domain với các span kỹ thuật của HTTP, database và messaging.
