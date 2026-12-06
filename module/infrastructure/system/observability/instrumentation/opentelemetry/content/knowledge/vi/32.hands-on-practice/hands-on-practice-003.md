# Thêm span nghiệp vụ trong ứng dụng đã có đo lường tự động

## Mục tiêu thực hành

Sau bài học, người học có thể:

- Đọc trace hiện có để xác định một bước nghiệp vụ chưa được đo lường.
- Phân biệt span do Java agent tạo tự động với span nghiệp vụ do ứng dụng bổ sung.
- Lấy Tracer từ OpenTelemetry SDK hoặc Java agent mà không tạo thêm một SDK độc lập.
- Tạo span INTERNAL có parent context đúng và quản lý vòng đời span an toàn.
- Thêm attributes, events và status có ý nghĩa mà không đưa dữ liệu nhạy cảm vào telemetry.
- Giữ trace context khi lời gọi downstream hoặc tác vụ chạy bất đồng bộ.
- Tránh tạo span trùng với HTTP, database hoặc messaging instrumentation đã có.
- Viết unit test và integration test để xác minh trace ID, parent-child relationship và nội dung span.
- Triển khai thay đổi theo từng bước và xác nhận tác động sau khi phát hành.

## 1. Bối cảnh: tự động đo lường chưa mô tả đủ nghiệp vụ

Java agent của OpenTelemetry có thể tự động instrument nhiều thư viện thường dùng trong ứng dụng Java/Spring Boot, chẳng hạn HTTP server/client, JDBC, một số messaging clients và framework phổ biến. Nhờ đó, một request có thể đã có server span, client span và database span mà không cần sửa code ở từng nơi.

Tuy nhiên, instrumentation tự động thường mô tả ranh giới kỹ thuật. Nó không nhất thiết biết một bước nghiệp vụ có ý nghĩa gì với sản phẩm.

Giả sử API tạo đơn hàng có trace như sau:

~~~text
HTTP POST /orders                 [server span - auto]
  |
  +-- SELECT inventory            [database span - auto]
  |
  +-- POST /payment/authorize     [HTTP client span - auto]
  |
  +-- INSERT orders               [database span - auto]
~~~

Trace cho thấy request đã truy cập database và gọi payment service. Nhưng người vận hành vẫn khó trả lời:

- Bước giữ chỗ tồn kho bắt đầu và kết thúc lúc nào?
- Kết quả giữ chỗ là reserved hay rejected?
- Thời gian xử lý nghiệp vụ tồn kho chiếm bao nhiêu trong tổng request?
- Lỗi xảy ra trong bước giữ chỗ hay trong lời gọi HTTP downstream?
- Một nhánh fallback có được thực hiện hay không?

Ta có thể thêm một span nghiệp vụ bao quanh thao tác giữ chỗ:

~~~text
HTTP POST /orders                 [server span - auto]
  |
  +-- checkout.reserve_inventory [business span - manual]
  |     |
  |     +-- SELECT inventory      [database span - auto]
  |
  +-- POST /payment/authorize     [HTTP client span - auto]
  |
  +-- INSERT orders               [database span - auto]
~~~

Span mới bổ sung ngữ nghĩa nghiệp vụ và thời lượng của bước đó. Database span vẫn do agent tạo; không cần tạo một span thủ công khác chỉ để bao quanh câu SQL đã được instrument.

## 2. Chọn đúng khoảng trống trước khi viết code

Trước khi thêm span, xem một số trace đại diện của luồng cần điều tra. Xác định:

1. Span gốc nào đã được tạo tự động?
2. Những dependency spans nào đã xuất hiện?
3. Bước nghiệp vụ nào chưa có ranh giới riêng?
4. Người vận hành cần biết duration, outcome hay event nào?
5. Bước này có thể chạy đồng bộ, bất đồng bộ hoặc qua message boundary không?

Một span nghiệp vụ phù hợp khi nó đại diện cho một thao tác có tên, thời gian và kết quả có ý nghĩa. Ví dụ:

- checkout.reserve_inventory
- checkout.calculate_discount
- checkout.validate_order
- payment.evaluate_risk
- fulfillment.allocate_shipment

Không tạo span cho từng dòng code, getter, setter hoặc thao tác nhỏ không giúp giải thích trace. Quá nhiều span làm trace dài, tăng ingest volume và khiến người xem khó nhận ra các bước quan trọng.

### 2.1. Khi nào chỉ cần thêm attribute hoặc event?

Không phải khoảng trống nào cũng cần một span mới.

| Nhu cầu | Cách thực hiện |
|---|---|
| Bổ sung kết quả cho span hiện tại | Thêm attribute vào Span.current() |
| Ghi nhận một mốc xảy ra trong span | Thêm event vào span hiện tại |
| Đo một thao tác nghiệp vụ có duration riêng | Tạo child span |
| Theo dõi một công việc độc lập không có parent | Tạo span với parent phù hợp hoặc root span có chủ đích |
| Đo số lần thao tác và tổng thời gian dài hạn | Dùng metrics; không thay bằng hàng triệu spans |

Nếu span hiện tại đã đại diện đúng cho thao tác, thêm thuộc tính hoặc event sẽ tránh tạo thêm một tầng span không cần thiết.

## 3. Nguyên tắc thiết kế span nghiệp vụ

Một span tốt cần có:

- **Tên ổn định:** mô tả thao tác, không chứa ID hoặc giá trị động.
- **Ranh giới rõ:** bắt đầu ngay trước thao tác và kết thúc sau khi có kết quả.
- **Parent đúng:** thường là span hiện tại của request hoặc công việc đang thực thi.
- **Kind phù hợp:** thao tác bên trong ứng dụng thường dùng INTERNAL.
- **Attributes hữu ích:** cung cấp outcome, loại thao tác hoặc đặc điểm có cardinality thấp.
- **Events có mục đích:** ghi mốc quan trọng bên trong thao tác.
- **Status chính xác:** đánh dấu ERROR khi thao tác thật sự thất bại theo semantics của hệ thống.
- **Privacy:** không ghi token, request body, dữ liệu cá nhân hoặc bí mật.

Ví dụ tên span:

~~~text
checkout.reserve_inventory
checkout.calculate_discount
payment.evaluate_risk
~~~

Không đặt tên như:

~~~text
reserve_inventory_order_847291
checkout.user_alice@example.com
POST /orders/847291
~~~

Tên động làm tăng cardinality, khó tổng hợp và có thể để lộ thông tin định danh. HTTP server span đã mô tả route; span nghiệp vụ nên mô tả thao tác bên trong.

## 4. Phân biệt instrumentation tự động và thủ công

Java agent có thể tạo span cho HTTP server request, HTTP client, JDBC, messaging hoặc framework. Span thủ công nên bổ sung ngữ nghĩa mà instrumentation tự động chưa cung cấp.

| Loại span | Nguồn thường gặp | Ví dụ |
|---|---|---|
| HTTP server | Java agent/framework instrumentation | POST /orders |
| HTTP client | Java agent/client instrumentation | POST payment service |
| Database client | Java agent/JDBC instrumentation | SELECT inventory |
| Business operation | Code ứng dụng | checkout.reserve_inventory |
| Scheduled job | Agent nếu framework được hỗ trợ, hoặc code ứng dụng | reconciliation.run |
| Custom async operation | Code ứng dụng khi thiếu instrumentation phù hợp | checkout.load_pricing |

Trước khi viết span thủ công, kiểm tra xem agent hoặc thư viện hiện tại đã instrument đúng thao tác chưa. Nếu vừa có span tự động vừa có span thủ công cho cùng một HTTP request hoặc SQL call, trace có thể chứa các tầng lặp và duration bị hiểu sai.

Không tạo thêm HTTP SERVER span cho controller đã được agent instrument. Không tạo thêm CLIENT span nếu HTTP client instrumentation đã ghi nhận đúng lời gọi. Hãy thêm span cho bước nghiệp vụ bao quanh các thao tác đó.

## 5. Lấy Tracer từ OpenTelemetry hiện có

Ứng dụng cần dùng cùng OpenTelemetry instance mà Java agent hoặc SDK đang vận hành. Không tự tạo một SDK thứ hai chỉ để ghi span thủ công; một provider riêng có thể khiến span đi đến exporter khác hoặc không liên kết với trace hiện tại.

### 5.1. Khi ứng dụng dùng Spring Boot integration cung cấp OpenTelemetry bean

Nếu integration đang dùng cung cấp bean OpenTelemetry, có thể tạo Tracer bằng dependency injection:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Tracer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CheckoutTelemetryConfiguration {

    @Bean
    Tracer checkoutTracer(OpenTelemetry openTelemetry) {
        return openTelemetry.getTracer(
            "com.example.checkout",
            "1.0.0"
        );
    }
}
~~~

Tên instrumentation scope nên ổn định và thường gắn với package hoặc component sở hữu instrumentation. Version giúp người phân tích biết phiên bản code tạo telemetry.

Bean OpenTelemetry phải đến từ SDK/autoconfiguration hiện tại của ứng dụng. Cách đăng ký bean cụ thể phụ thuộc Spring Boot starter hoặc thư viện cấu hình mà dự án đang sử dụng.

### 5.2. Khi ứng dụng được cấu hình bằng OpenTelemetry Java agent

Java agent khởi tạo OpenTelemetry global instance và cấu hình exporter, sampler, resource. Trong trường hợp này, code có thể lấy Tracer từ global instance:

~~~java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Tracer;

Tracer tracer = GlobalOpenTelemetry.getTracer(
    "com.example.checkout",
    "1.0.0"
);
~~~

Hãy lấy Tracer sau khi agent đã được nạp. Không tự gọi SDK builder và đăng ký global provider thứ hai trong ứng dụng đang dùng agent.

### 5.3. Chọn một cách cấp Tracer nhất quán

Trong code production, ưu tiên inject Tracer qua constructor để service dễ kiểm thử. Với Java agent, có thể cung cấp Tracer bean từ global OpenTelemetry instance. Với Spring Boot SDK integration, inject OpenTelemetry bean do integration quản lý.

Không trộn một Tracer từ agent với một SDK provider độc lập chỉ dành cho một service. Điều đó có thể tạo hai đường export, hai sampler và trace context không thống nhất.

## 6. Ví dụ thực hành: thêm span giữ chỗ tồn kho

Giả sử CheckoutService đã được gọi bên trong HTTP server span do agent tạo. InventoryClient dùng HTTP client đã tự động instrument.

Mục tiêu là thêm span INTERNAL có tên ổn định, làm con của span hiện tại và bao quanh thao tác giữ chỗ.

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
    private final InventoryClient inventoryClient;

    public CheckoutService(
        Tracer tracer,
        InventoryClient inventoryClient
    ) {
        this.tracer = tracer;
        this.inventoryClient = inventoryClient;
    }

    public ReservationResult reserveInventory(
        String sku,
        int quantity,
        String channel
    ) {
        Span span = tracer.spanBuilder("checkout.reserve_inventory")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("app.checkout.channel", channel);
            span.setAttribute("app.checkout.items.count", (long) quantity);
            span.addEvent("inventory.reservation.started");

            ReservationResult result =
                inventoryClient.reserve(sku, quantity);

            String outcome = result.isReserved()
                ? "reserved"
                : "rejected";

            span.setAttribute("app.checkout.inventory.outcome", outcome);
            span.addEvent("inventory.reservation.completed");

            return result;
        } catch (InventoryUnavailableException exception) {
            span.recordException(exception);
            span.setAttribute(
                "app.checkout.inventory.outcome",
                "unavailable"
            );
            span.setStatus(
                StatusCode.ERROR,
                "inventory_service_unavailable"
            );
            throw exception;
        } finally {
            span.end();
        }
    }
}
~~~

Các điểm quan trọng:

1. Span được tạo trước thao tác nghiệp vụ.
2. SpanBuilder mặc định lấy current context làm parent nếu không chỉ định parent khác. Vì vậy, khi method chạy trong request đã được instrument, span mới trở thành child của HTTP server span.
3. makeCurrent() đặt span mới làm current trong phạm vi Scope.
4. HTTP client instrumentation chạy bên trong Scope sẽ nhìn thấy span nghiệp vụ là parent.
5. Scope được đóng tự động khi thoát try block.
6. span.end() chạy trong finally nên span được kết thúc cả khi method trả kết quả hoặc ném exception.

Ví dụ giả định InventoryUnavailableException là lỗi runtime được định nghĩa trong ứng dụng. Nếu API dùng checked exception, hãy khai báo và xử lý theo đúng hợp đồng của method.

## 7. Parent context được kế thừa như thế nào?

Khi SpanBuilder không được cấu hình parent khác, OpenTelemetry sử dụng context hiện tại. Nếu HTTP server instrumentation đã đặt server span làm current trước khi gọi controller/service, span nghiệp vụ mới sẽ là child của server span.

~~~text
Context hiện tại
  trace_id = T
  span_id  = SERVER
       |
       v
checkout.reserve_inventory
  trace_id = T
  span_id  = BUSINESS
  parent   = SERVER
       |
       v
HTTP client span
  trace_id = T
  span_id  = CLIENT
  parent   = BUSINESS
~~~

Đây là cách giữ quan hệ cha-con khi một thao tác nghiệp vụ gọi dependency đã được instrument. Không dùng setNoParent() trong luồng request bình thường, vì nó tách span khỏi trace đang có.

Chỉ chỉ định parent thủ công khi có lý do rõ ràng, chẳng hạn tiếp tục context đã được trích xuất từ message hoặc tạo một root span cho công việc độc lập. Với request đồng bộ, current context thường đã là lựa chọn đúng.

## 8. Khi chỉ muốn bổ sung thông tin vào span hiện tại

Nếu span hiện tại đã đại diện đúng cho thao tác, không cần tạo child span. Có thể thêm attribute hoặc event:

~~~java
import io.opentelemetry.api.trace.Span;

public void markCheckoutOutcome(String outcome) {
    Span current = Span.current();
    current.setAttribute("app.checkout.outcome", outcome);
    current.addEvent("checkout.outcome.recorded");
}
~~~

Ví dụ này chỉ phù hợp khi method chạy trong context có span hiện tại. Nếu được gọi từ tác vụ không có context, Span.current() có thể là invalid span và thao tác sẽ không tạo telemetry hữu ích.

Có thể kiểm tra:

~~~java
if (Span.current().getSpanContext().isValid()) {
    Span.current().setAttribute(
        "app.checkout.outcome",
        "completed"
    );
}
~~~

Không dùng kiểm tra này để che giấu lỗi propagation. Nếu một luồng bắt buộc phải có context nhưng span không hợp lệ, cần ghi nhận gap và kiểm tra ranh giới async/message.

## 9. Chọn attributes có giá trị chẩn đoán

Attributes mô tả đặc điểm của span. Hãy ưu tiên trường giúp phân loại kết quả và giải thích hành vi:

| Attribute ví dụ | Kiểu | Giá trị ví dụ | Mục đích |
|---|---|---|---|
| app.checkout.channel | string | web, mobile, partner | Phân loại kênh |
| app.checkout.items.count | integer | 2 | Số lượng mặt hàng |
| app.checkout.inventory.outcome | string | reserved, rejected, unavailable | Kết quả giữ chỗ |
| app.checkout.retry.count | integer | 1 | Số lần thử lại |
| app.checkout.fallback.used | boolean | true | Có dùng fallback không |

Chỉ dùng tên custom có namespace riêng và thống nhất trong tổ chức. Khi trường đã có semantic convention tương ứng, ưu tiên tên chuẩn thay vì tạo alias riêng.

Không thêm mọi biến trong method thành attributes. Hãy hỏi mỗi trường có giúp trả lời câu hỏi vận hành nào không.

## 10. Tránh PII và cardinality không cần thiết

Không đưa các giá trị sau vào span name hoặc attributes nếu chưa có chính sách và lý do rõ ràng:

- Access token, API key, cookie, password hoặc session secret.
- Email, số điện thoại, địa chỉ hoặc thông tin cá nhân.
- Request/response body hoặc dữ liệu thanh toán.
- Order ID, user ID, session ID hoặc SKU có tập giá trị rất lớn.
- SQL bind parameters hoặc exception message chưa được làm sạch.

Trong ví dụ giữ chỗ, không ghi sku hoặc orderId. Nếu cần liên kết điều tra theo một đối tượng, hãy đánh giá chính sách privacy, retention và quyền truy cập trước; cân nhắc dùng mã giả danh có kiểm soát.

Attributes trên span không giống metric dimensions, nhưng chúng vẫn làm tăng kích thước telemetry, chi phí lưu trữ và khả năng tiết lộ dữ liệu. Nếu attributes được chuyển thành metric labels qua connector hoặc backend, cardinality có thể tăng rất nhanh.

Giữ giá trị attribute ở tập hữu hạn khi có thể. Ví dụ dùng outcome reserved/rejected/unavailable thay vì ghi message động từ exception.

## 11. Events dùng cho mốc quan trọng

Event là một sự kiện xảy ra tại một thời điểm bên trong span. Dùng event khi người xem cần biết một mốc đã xảy ra, không cần tạo thêm span chỉ để đo duration.

Ví dụ:

~~~java
span.addEvent("inventory.reservation.started");
span.addEvent("inventory.reservation.completed");
~~~

Có thể thêm event attributes:

~~~java
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.common.AttributeKey;

span.addEvent(
    "inventory.reservation.retried",
    Attributes.of(
        AttributeKey.longKey("app.checkout.retry.count"),
        1L
    )
);
~~~

Không thêm event cho mọi vòng lặp hoặc mọi item trong một batch lớn. Nhiều event có thể làm span phình to và tăng chi phí lưu trữ.

## 12. Xử lý status và exception đúng semantics

Span status thường có các trạng thái UNSET, OK và ERROR. Trong nhiều trường hợp, UNSET là đủ cho thao tác thành công; không cần set OK một cách máy móc cho mọi span.

Khi thao tác thật sự thất bại do lỗi kỹ thuật hoặc lỗi thực thi:

- Ghi exception nếu nội dung exception an toàn.
- Đặt status ERROR với mô tả ổn định.
- Gắn outcome đã chuẩn hóa.
- Ném lại exception nếu caller cần xử lý lỗi.

Không đặt status ERROR cho mọi kết quả nghiệp vụ không như mong đợi. Ví dụ hết hàng có thể là kết quả hợp lệ của nghiệp vụ: outcome là rejected, nhưng không nhất thiết là lỗi hệ thống. Nếu hợp đồng nghiệp vụ định nghĩa đó là lỗi của thao tác, hãy ghi rõ semantics và áp dụng nhất quán.

### 12.1. Cẩn trọng với exception message

Span.recordException(exception) có thể ghi exception type, message và stack trace. Nếu exception message chứa token, URL đầy đủ, payload hoặc dữ liệu người dùng, thông tin đó có thể được export.

Trước khi ghi exception:

- Kiểm tra các exception type thường gặp.
- Không ghép request body hoặc credential vào message.
- Không đưa response body của dịch vụ bên ngoài vào exception message nếu chưa lọc.
- Dùng status description ổn định thay cho exception message động.
- Áp dụng redaction tại nguồn và kiểm thử bằng dữ liệu canary.

Nếu không thể bảo đảm message an toàn, cân nhắc chỉ ghi exception type/code đã được phê duyệt bằng attribute hoặc event riêng.

## 13. Không kết thúc span quá sớm hoặc quá muộn

Span cần bao trùm đúng thời gian của thao tác. Một số lỗi thường gặp:

- Gọi end() trước khi lời gọi downstream hoàn tất.
- Quên end() ở nhánh exception.
- Đóng Scope quá muộn khiến span trở thành current trong đoạn code không liên quan.
- Giữ Scope qua callback chạy trên thread khác.
- Tạo span trước khi xếp tác vụ vào executor nhưng không kết thúc nếu task bị hủy hoặc không được chạy.

Với code đồng bộ, try-with-resources cho Scope và finally cho span.end() là mẫu dễ kiểm tra.

Không giữ Scope qua ranh giới thread. Context phải được capture và propagate sang task; Scope được mở và đóng trên thread đang thực thi task đó.

## 14. Truyền context qua tác vụ bất đồng bộ

Context không tự động xuất hiện trên mọi thread do ứng dụng tạo. Nếu code chuyển công việc sang Executor hoặc CompletableFuture mà không truyền context, span mới có thể trở thành root hoặc gắn sai trace.

Ví dụ capture context tại thời điểm submit task:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public CompletableFuture<PricingResult> loadPricingAsync(
    Tracer tracer,
    Executor executor,
    PricingClient pricingClient,
    String region
) {
    Context parentContext = Context.current();

    return CompletableFuture.supplyAsync(
        parentContext.wrapSupplier(() -> {
            Span span = tracer.spanBuilder("checkout.load_pricing")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();

            try (Scope scope = span.makeCurrent()) {
                span.setAttribute("app.checkout.region", region);
                return pricingClient.load(region);
            } catch (RuntimeException exception) {
                span.recordException(exception);
                span.setStatus(
                    StatusCode.ERROR,
                    "pricing_lookup_failed"
                );
                throw exception;
            } finally {
                span.end();
            }
        }),
        executor
    );
}
~~~

parentContext.wrapSupplier() chạy Supplier trong context đã capture. Khi task bắt đầu, span nghiệp vụ mới được tạo với parent là context của request đã submit công việc.

Ví dụ này giả định client và exception type phù hợp với ứng dụng. Nếu executor hoặc framework đã có context propagation instrumentation, kiểm tra hành vi thực tế để tránh wrap lặp hoặc tạo span trùng.

Với tác vụ có vòng đời phức tạp, hãy xác định rõ thời điểm span bắt đầu, thời điểm task thật sự bắt đầu, cancellation và completion. Không tạo span rồi để nó mở vô hạn khi task bị hủy trước khi chạy.

## 15. Context qua messaging và job độc lập

Với message producer/consumer, trace context thường được inject vào message headers và extract ở consumer. Nếu instrumentation thư viện đã làm việc này, span consumer sẽ có parent hoặc link theo semantics của messaging instrumentation.

Khi thêm span nghiệp vụ trong consumer:

- Tạo span bên trong context consumer hiện tại.
- Không tạo một root trace mới nếu message đã mang context hợp lệ.
- Phân biệt retry/redelivery với lần xử lý đầu tiên.
- Không đưa message payload hoặc customer data vào attributes.
- Nếu xử lý batch nhiều message, cân nhắc links thay vì ép tất cả message thành một quan hệ parent-child không chính xác.

Với scheduled job độc lập không có request parent, có thể tạo root span đại diện cho một lần chạy job. Ghi job name và outcome có cardinality thấp; không ghi ID động vào span name.

## 16. Tránh tạo span trùng

Các nguồn duplicate instrumentation thường gặp:

- Java agent đã tạo span HTTP, nhưng controller lại tạo span SERVER thủ công.
- JDBC instrumentation đã tạo database span, nhưng repository wrapper lại tạo span cho từng query mà không có giá trị bổ sung.
- Vừa dùng annotation như WithSpan vừa tạo manual span quanh cùng một method.
- Hai agent hoặc instrumentation libraries cùng instrument một thư viện.
- Một wrapper được gọi nhiều lần trong cùng một thao tác do retry nhưng không phân biệt attempt.

Trước khi thêm instrumentation:

1. Xem trace hiện tại với request đại diện.
2. Xác định span đã có và component tạo ra nó.
3. Chọn một ranh giới nghiệp vụ chưa được mô tả.
4. Thêm đúng một span thủ công cho ranh giới đó.
5. Kiểm tra trace để xác nhận quan hệ parent-child và không có tầng lặp.

Span cho mỗi retry attempt có thể hữu ích nếu mỗi attempt là một đơn vị điều tra riêng. Khi đó, tên span giữ ổn định và attempt number là attribute số nguyên có giới hạn; không tạo tên span động theo attempt.

## 17. Kiểm thử bằng InMemorySpanExporter

Unit test nên kiểm tra span được tạo mà không cần gửi dữ liệu ra Collector thật. OpenTelemetry SDK Testing cung cấp InMemorySpanExporter để giữ SpanData trong bộ nhớ.

Thêm dependency test cùng version line với OpenTelemetry SDK:

~~~gradle
testImplementation("io.opentelemetry:opentelemetry-sdk-testing")
~~~

Ví dụ kiểm tra tên span, parent-child và attribute:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.testing.exporter.InMemorySpanExporter;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.data.SpanData;
import io.opentelemetry.sdk.trace.export.SimpleSpanProcessor;
import java.util.List;
import org.junit.jupiter.api.Test;

class CheckoutServiceTelemetryTest {

    @Test
    void createsBusinessSpanAsChildOfCurrentSpan() {
        InMemorySpanExporter exporter = InMemorySpanExporter.create();
        SdkTracerProvider provider = SdkTracerProvider.builder()
            .addSpanProcessor(SimpleSpanProcessor.create(exporter))
            .build();

        OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
            .setTracerProvider(provider)
            .build();

        Tracer tracer = openTelemetry.getTracer(
            "com.example.checkout",
            "1.0.0"
        );

        InventoryClient inventoryClient =
            (sku, quantity) -> ReservationResult.reserved();
        CheckoutService service =
            new CheckoutService(tracer, inventoryClient);

        Span parent = tracer.spanBuilder("HTTP POST /orders").startSpan();
        try (Scope scope = parent.makeCurrent()) {
            service.reserveInventory("SKU-TEST", 2, "web");
        } finally {
            parent.end();
        }

        List<SpanData> spans = exporter.getFinishedSpanItems();
        SpanData child = spans.stream()
            .filter(item ->
                item.getName().equals("checkout.reserve_inventory")
            )
            .findFirst()
            .orElse(null);

        assertNotNull(child);
        assertEquals(
            parent.getSpanContext().getTraceId(),
            child.getTraceId()
        );
        assertEquals(
            parent.getSpanContext().getSpanId(),
            child.getParentSpanId()
        );
        assertEquals(
            "reserved",
            child.getAttributes().get(
                AttributeKey.stringKey(
                    "app.checkout.inventory.outcome"
                )
            )
        );

        provider.shutdown().join(10, java.util.concurrent.TimeUnit.SECONDS);
    }
}
~~~

InventoryClient và ReservationResult trong test là test doubles của domain. Điều quan trọng là exporter nhận được span đã kết thúc, span có cùng trace ID với parent và parent span ID trỏ đúng span cha.

Test provider độc lập giúp tránh phụ thuộc GlobalOpenTelemetry hoặc Java agent của môi trường chạy test. Không dùng in-memory exporter trong production.

## 18. Kiểm thử nhánh lỗi

Thêm một test cho trường hợp InventoryClient ném InventoryUnavailableException:

- Method ném lại exception cho caller.
- Span vẫn được kết thúc.
- Span status là ERROR.
- Outcome được ghi là unavailable.
- Exception event xuất hiện nếu exception được ghi.

Không chỉ test trường hợp thành công. Nếu finally bị bỏ sót ở nhánh lỗi, span có thể không được export và làm trace thiếu đúng lúc hệ thống gặp sự cố.

Khi kiểm tra exception event, dùng exception fixture không chứa dữ liệu nhạy cảm. Test có thể xác nhận exception type và status; không cần phụ thuộc stack trace text đầy đủ vì format có thể khác theo runtime.

## 19. Integration test với Java agent và Collector

Unit test xác nhận code tạo span đúng. Integration test xác nhận span được đưa vào trace thực tế cùng instrumentation tự động.

Một kịch bản integration test:

1. Chạy ứng dụng test với đúng Java agent hoặc SDK configuration dự kiến.
2. Khởi động Collector test hoặc mock OTLP receiver.
3. Gửi HTTP request đến endpoint tạo đơn hàng.
4. Chờ trace được export.
5. Truy vấn trace từ test sink/backend.
6. Kiểm tra HTTP server span là parent của checkout.reserve_inventory.
7. Kiểm tra HTTP client/database spans nằm dưới business span nếu chúng chạy trong Scope đó.
8. Xác nhận trace ID không đổi xuyên các spans.
9. Xác nhận attributes không chứa token, PII hoặc ID bị cấm.
10. Kiểm tra không có hai span trùng tên cho cùng một lần thực hiện.

Nếu dùng Java agent, cần xác nhận đúng phiên bản agent và instrumentation modules. Nếu test dùng SDK autoconfiguration, dùng cùng cấu hình exporter và resource semantics với ứng dụng thật.

## 20. Kiểm tra trace sau khi thêm span

Sau khi chạy test hoặc canary, kiểm tra:

| Tiêu chí | Kỳ vọng |
|---|---|
| Span name | Ổn định, mô tả thao tác nghiệp vụ |
| Span kind | INTERNAL cho bước bên trong service |
| Parent | HTTP server span hoặc context phù hợp |
| Trace ID | Giống trace gốc |
| Start/end | Bao trùm đúng thao tác |
| Attributes | Có outcome và đặc điểm hữu ích |
| Events | Chỉ có mốc quan trọng |
| Status | ERROR khi thao tác thất bại theo semantics |
| Child spans | HTTP/JDBC spans tự động có parent đúng |
| Privacy | Không có secret, payload hoặc PII bị cấm |
| Cardinality | Tên và attributes không tạo giá trị động không cần thiết |

So sánh duration business span với tổng request duration. Business span có thể ngắn hơn server span vì request còn validation, serialization hoặc các bước khác. Nếu business span dài hơn parent, hãy kiểm tra timestamp, async boundary và cách scope được quản lý.

## 21. Đánh giá overhead và chi phí

Mỗi span thủ công có chi phí CPU, allocation, export và storage. Trước khi thêm span ở một đoạn code có tần suất cao:

- Ước lượng số lần thao tác mỗi giây.
- Ước lượng số attributes và events trên mỗi span.
- Kiểm tra sampling policy hiện tại.
- Đo request latency và CPU trước/sau.
- Kiểm tra exporter queue và Collector ingest volume.
- Tránh tạo span cho vòng lặp có số lần lặp lớn nếu không cần.

Nếu một thao tác cần thống kê liên tục ở quy mô lớn, metric có thể phù hợp hơn span. Span giúp điều tra một lần thực thi; metrics giúp tổng hợp hành vi theo thời gian.

Không thêm order ID hoặc user ID vào metric dimensions. Nếu cần liên kết một trace cụ thể từ metric, cân nhắc exemplar khi SDK/backend hỗ trợ.

## 22. Rollout theo từng bước

Triển khai thay đổi instrumentation theo quy trình:

1. Ghi lại trace baseline trước thay đổi.
2. Thêm span ở một thao tác nghiệp vụ cụ thể.
3. Chạy unit test với InMemorySpanExporter.
4. Chạy integration test với agent/SDK và test Collector.
5. Kiểm tra parent-child, attributes, status và privacy.
6. Đo overhead trên staging hoặc canary.
7. Triển khai cho phạm vi nhỏ.
8. Theo dõi export errors, queue, ingest volume và request latency.
9. Mở rộng khi dữ liệu đúng và chi phí trong giới hạn.
10. Ghi lại tên span, attributes và owner trong telemetry contract.

Nếu span tạo ra dữ liệu sai hoặc làm tăng volume ngoài dự kiến, có thể tắt instrumentation mới bằng feature flag hoặc rollback release. Giữ tên span và semantics ổn định sau khi dashboard/alert bắt đầu phụ thuộc vào chúng.

## 23. Bài tập thực hành

### Bài tập A — Thêm span đồng bộ

Một API POST /orders đã có server span, HTTP client spans và JDBC spans. Hãy thêm span checkout.reserve_inventory quanh bước gọi InventoryClient.

Yêu cầu:

- Span kind là INTERNAL.
- Span name không chứa order ID hoặc SKU.
- Span là child của server span.
- Ghi channel, item count và inventory outcome.
- Ghi exception/status khi inventory service unavailable.
- Không tạo thêm HTTP client span thủ công.

### Bài tập B — Giữ context qua CompletableFuture

Chuyển bước load pricing sang executor bất đồng bộ.

Yêu cầu:

- Capture Context trước khi submit task.
- Dùng context wrapper để chạy task.
- Span checkout.load_pricing có parent đúng.
- Scope được đóng trong thread thực thi.
- Span kết thúc sau khi tác vụ hoàn tất.
- Có test khi task thành công và khi task ném exception.

### Bài tập C — Kiểm tra privacy và cardinality

Tạo test fixture chứa SKU, order ID, email và token giả lập.

Yêu cầu:

- Không có token hoặc email trong span.
- Không dùng order ID hoặc SKU làm span name.
- Outcome chỉ thuộc tập giá trị đã định nghĩa.
- Kiểm tra attributes sau export.

### Tiêu chí hoàn thành

- Unit test xác nhận business span tồn tại.
- Parent-child relationship đúng.
- Trace ID được giữ nguyên.
- Span status và outcome đúng cho cả success/failure.
- Không có span trùng do auto instrumentation.
- Context được giữ qua async boundary.
- Không có dữ liệu nhạy cảm hoặc cardinality không cần thiết.

## 24. Troubleshooting

| Biểu hiện | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Không thấy span thủ công | Tracer đến từ provider khác hoặc sampling loại trace | Dùng cùng OpenTelemetry instance, kiểm tra sampler và exporter |
| Span thành root riêng | Current context không được đặt hoặc async context bị mất | Kiểm tra Scope và capture/wrap Context |
| HTTP client span không phải child của business span | Scope không còn active khi gọi client | Đặt lời gọi client bên trong Scope |
| Span bị thiếu khi có exception | Không gọi end() trong finally | Dùng try/finally |
| Có hai span cho cùng HTTP call | Auto instrumentation và manual span chồng lặp | Giữ một HTTP instrumentation, thêm span ở ranh giới nghiệp vụ |
| Trace chứa quá nhiều spans | Span được tạo cho thao tác quá nhỏ hoặc vòng lặp | Gộp theo business operation hoặc dùng metrics |
| Backend volume tăng mạnh | Attributes/events lớn hoặc span count tăng | Giảm span/event không cần thiết và đo sampling |
| Span có dữ liệu nhạy cảm | Exception message hoặc object fields bị ghi | Redact tại nguồn, dùng allowlist và test canary |
| Async span không liên kết trace | Context không được truyền sang executor | Capture Context tại thời điểm submit và wrap task |
| Span duration bất thường | Scope/end đặt sai ranh giới hoặc callback kéo dài | Kiểm tra lifecycle và timestamp |
| Unit test không có SpanData | Exporter/provider chưa nối đúng hoặc span chưa end | Kiểm tra processor và vòng đời span |

## 25. Checklist trước khi phát hành

- [ ] Đã xem trace baseline và xác định gap cụ thể.
- [ ] Span mới đại diện một thao tác nghiệp vụ có ý nghĩa.
- [ ] Tracer lấy từ OpenTelemetry instance hiện tại.
- [ ] Span kind và parent context đúng.
- [ ] Scope được đóng và span luôn được end.
- [ ] Attributes có tên, type và tập giá trị rõ.
- [ ] Events chỉ ghi mốc cần thiết.
- [ ] Exception message không chứa dữ liệu nhạy cảm.
- [ ] Async context được propagate.
- [ ] Không tạo duplicate với Java agent.
- [ ] Unit và integration tests đạt.
- [ ] Overhead và export volume nằm trong budget.
- [ ] Telemetry contract và owner đã được cập nhật.

## Tài liệu tham khảo

- [OpenTelemetry Java — Instrumentation API](https://opentelemetry.io/docs/languages/java/api/)
- [OpenTelemetry Java — Agent Configuration](https://opentelemetry.io/docs/zero-code/java/agent/configuration/)
- [OpenTelemetry Java — Annotations](https://opentelemetry.io/docs/zero-code/java/agent/annotations/)
- [OpenTelemetry Context API](https://opentelemetry.io/docs/specs/otel/context/)
- [OpenTelemetry Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/)
- [OpenTelemetry Trace Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/general/trace/)

## Kết luận

Span nghiệp vụ bổ sung ngữ nghĩa mà instrumentation tự động thường không biết, chẳng hạn thời gian giữ chỗ tồn kho hoặc kết quả tính chiết khấu. Hãy bắt đầu từ một khoảng trống quan sát đã xác định, dùng cùng OpenTelemetry instance, tạo span có tên ổn định và parent context đúng, quản lý Scope/end an toàn, ghi attributes/events có ích và xử lý exception có kiểm soát. Kiểm thử parent-child bằng in-memory exporter, sau đó xác nhận cùng trace trong integration test với Java agent và Collector. Tránh span trùng, dữ liệu nhạy cảm và cardinality không cần thiết; đo overhead trước khi mở rộng triển khai.
