# Phân biệt thuộc tính, sự kiện và span con

Khi thiết kế trace cho ứng dụng Java/Spring Boot, một span có thể mô tả thao tác xử lý đơn hàng, trong khi nhiều chi tiết xảy ra bên trong thao tác đó. OpenTelemetry cung cấp ba cách thể hiện các chi tiết này: **attributes** mô tả đặc điểm của span, **events** ghi lại sự kiện xảy ra tại một thời điểm trong span, còn **child spans** biểu diễn các thao tác con có thời lượng và vòng đời riêng.

Chọn đúng loại giúp trace dễ đọc và trả lời được câu hỏi chẩn đoán. Nếu mỗi mốc nhỏ đều thành span, trace sẽ quá nhiều tầng. Nếu dùng một attribute để ghi đè trạng thái qua thời gian, ta mất lịch sử sự kiện. Nếu một lời gọi database hoặc HTTP quan trọng chỉ được ghi thành event, ta không có thời lượng riêng để biết nó chậm ở đâu.

## 1. Ba cách biểu diễn, ba mục đích

| Thành phần | Mô tả | Có thời điểm riêng? | Có thời lượng riêng? | Dùng để trả lời |
|---|---|---:|---:|---|
| Span attributes | Các cặp key-value mô tả span hoặc thao tác | Không; giá trị gắn với span | Không | Thao tác này có đặc điểm gì? |
| Span events | Mốc sự kiện xảy ra trong vòng đời span, có timestamp và attributes riêng | Có | Không; event là một điểm thời gian | Điều gì đã xảy ra trong lúc thao tác chạy? |
| Child spans | Các thao tác con có span và vòng đời độc lập, liên kết parent-child | Có | Có | Bước con nào mất thời gian hoặc thất bại? |

```mermaid
flowchart TD
    P[Span: orders.process] --> A[Attributes: order.channel, order.priority]
    P --> E1[Event: validation.started]
    P --> C[Child span: inventory.reserve]
    C --> C1[Attributes: inventory.warehouse]
    C --> E2[Event: reservation.confirmed]
    P --> E3[Event: order.persisted]
```

Một span có thể chứa đồng thời cả ba. Chúng không loại trừ nhau: attributes mô tả ngữ cảnh, events ghi các mốc trong thao tác, child spans tách các công việc con cần đo thời gian hoặc chẩn đoán độc lập.

## 2. Attributes: mô tả đặc điểm của thao tác

Attribute là cặp khóa-giá trị có kiểu, được gắn vào span để mô tả ngữ cảnh hoặc kết quả của thao tác. Ví dụ với span `orders.process`, attributes có thể là:

- `order.channel = "web"`: kênh nhận đơn.
- `order.priority = "express"`: mức ưu tiên.
- `customer.type = "business"`: nhóm khách hàng nếu được phép ghi nhận.
- `payment.method = "card"`: phương thức thanh toán.

Các giá trị này trả lời câu hỏi “span này liên quan đến loại yêu cầu nào?” hoặc “thao tác được thực hiện trong điều kiện nào?”. Chúng không nhằm mô tả một chuỗi thay đổi theo thời gian.

Trong OpenTelemetry Java, có thể đặt attributes khi tạo span bằng `SpanBuilder` hoặc cập nhật sau khi span bắt đầu bằng `span.setAttribute(...)`:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.Tracer;

Span span = tracer.spanBuilder("orders.process")
        .setAttribute("order.channel", "web")
        .setAttribute("order.priority", "express")
        .startSpan();

try {
    span.setAttribute("payment.method", "card");
    processOrder();
} finally {
    span.end();
}
```

Khi cùng một khóa được đặt nhiều lần, giá trị attribute hiện tại được cập nhật; span không lưu lịch sử mọi giá trị trước đó. Nếu cần ghi lại nhiều lần chuyển trạng thái hoặc các mốc xảy ra, dùng events. Nếu mỗi giai đoạn là một thao tác độc lập cần đo thời gian, dùng child spans.

### Đặt attributes lúc tạo span hay sau khi bắt đầu?

Đặt thuộc tính đã biết trước vào `SpanBuilder` giúp dữ liệu có sẵn ngay khi span được tạo. Điều này đặc biệt quan trọng nếu sampler tùy chỉnh cần xem các attributes ban đầu để quyết định head sampling. Thuộc tính chỉ biết sau khi thao tác bắt đầu có thể được đặt bằng `setAttribute` khi có giá trị.

Attributes không thay thế Resource. `service.name` và `service.version` thường mô tả nguồn phát telemetry nên thuộc Resource; `order.channel` mô tả thao tác cụ thể nên thuộc span. Dùng đúng phạm vi giúp các span được gộp từ nhiều dịch vụ vẫn nhận diện được dịch vụ phát sinh.

### Quy tắc chọn attribute

- Dùng tên rõ nghĩa, ổn định và theo Semantic Conventions khi có thuộc tính chuẩn phù hợp.
- Giữ kiểu dữ liệu của cùng một khóa nhất quán giữa các lần phát telemetry.
- Chỉ ghi giá trị cần cho truy vấn hoặc chẩn đoán; tránh nhúng object lớn thành JSON string.
- Không ghi token, mật khẩu, dữ liệu thanh toán hoặc thông tin cá nhân nhạy cảm.
- Giới hạn kích thước và số lượng attributes để tránh làm trace quá lớn.

Span attributes có thể chứa giá trị có độ đa dạng cao hơn metric attributes, nhưng mỗi giá trị vẫn làm tăng kích thước telemetry và có thể làm lộ dữ liệu. Không dùng `order.id`, email hay URL đầy đủ một cách mặc định; chỉ ghi định danh khi có nhu cầu chẩn đoán rõ ràng, chính sách dữ liệu cho phép và có biện pháp kiểm soát phù hợp.

## 3. Events: ghi mốc xảy ra trong một span

Event là một bản ghi có tên và timestamp nằm trong vòng đời span. Event có thể có attributes riêng để mô tả chi tiết sự kiện. Nó phù hợp cho những mốc quan trọng xảy ra trong cùng một thao tác, nhưng bản thân event không có duration và không tạo thêm span.

Ví dụ trong quá trình xử lý đơn hàng:

- `validation.started`: bắt đầu kiểm tra dữ liệu.
- `coupon.applied`: áp dụng mã giảm giá.
- `inventory.reservation.confirmed`: xác nhận giữ hàng.
- `order.persisted`: đơn hàng đã được lưu.

Trong Java, dùng `span.addEvent(...)`:

```java
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.trace.Span;

Span span = Span.current();

span.addEvent("coupon.applied", Attributes.of(
        AttributeKey.stringKey("coupon.type"), "seasonal",
        AttributeKey.booleanKey("coupon.stackable"), false));

span.addEvent("order.persisted");
```

SDK gắn timestamp cho event khi `addEvent` được gọi. API cũng có overload cho phép truyền timestamp tường minh; chỉ sử dụng khi timestamp thực sự đại diện cho thời điểm sự kiện và tuân theo quy ước thời gian của API. Không tự tạo timestamp tùy tiện để sắp xếp lại thứ tự sự kiện.

### Khi nào dùng event thay cho attribute?

Giả sử một đơn hàng trải qua ba trạng thái `created`, `validated`, `persisted`. Nếu đặt cùng attribute `order.state` ba lần, dữ liệu span cuối cùng chỉ giữ giá trị cuối cùng. Khi cần thấy các mốc chuyển trạng thái, events phù hợp hơn:

```java
span.addEvent("order.created");
validateOrder();
span.addEvent("order.validated");
persistOrder();
span.addEvent("order.persisted");
```

Event thích hợp cho mốc quan trọng, không phải cho mọi dòng log hoặc mọi bước nhỏ. Một span có quá nhiều events sẽ làm trace lớn và khó đọc. Nếu cần ghi thông tin lặp lại với tần suất cao hoặc cần tìm kiếm theo từng bản ghi, hãy cân nhắc log có cấu trúc hoặc một tín hiệu phù hợp hơn.

## 4. Child spans: tách thao tác con có thời lượng riêng

Child span là span được tạo khi một span khác đang là current hoặc được truyền làm parent một cách tường minh. Child span có SpanContext, tên, attributes, events, status và thời gian bắt đầu/kết thúc riêng. Nó giúp đo thời gian của một phần việc có ý nghĩa trong thao tác lớn hơn.

Ví dụ `orders.process` có thể tạo child spans cho:

- `inventory.reserve`: gọi dịch vụ kho để giữ hàng.
- `payment.authorize`: yêu cầu cổng thanh toán cấp phép.
- `orders.persist`: lưu đơn hàng vào cơ sở dữ liệu.

Mỗi child span cho biết thời gian và kết quả của phần việc đó. Khi trace hiển thị `payment.authorize` kéo dài bất thường, đội vận hành có thể xác định điểm chậm mà không cần suy đoán từ một event.

Ví dụ Java:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class OrderWorkflow {
    private final Tracer tracer;

    public OrderWorkflow(Tracer tracer) {
        this.tracer = tracer;
    }

    public void processOrder(String orderId, String channel) {
        Span parent = tracer.spanBuilder("orders.process")
                .setSpanKind(SpanKind.INTERNAL)
                .setAttribute("order.channel", channel)
                .startSpan();

        try (Scope parentScope = parent.makeCurrent()) {
            parent.addEvent("order.validation.started");
            validateOrder(orderId);
            parent.addEvent("order.validation.completed");

            Span child = tracer.spanBuilder("inventory.reserve")
                    .setSpanKind(SpanKind.CLIENT)
                    .startSpan();
            try (Scope childScope = child.makeCurrent()) {
                child.setAttribute("inventory.operation", "reserve");
                reserveInventory(orderId);
                child.addEvent("inventory.reservation.confirmed");
            } catch (RuntimeException exception) {
                child.recordException(exception);
                child.setStatus(StatusCode.ERROR);
                throw exception;
            } finally {
                child.end();
            }

            persistOrder(orderId);
            parent.addEvent("order.persisted");
        } catch (RuntimeException exception) {
            parent.recordException(exception);
            parent.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            parent.end();
        }
    }

    private void validateOrder(String orderId) { /* ... */ }
    private void reserveInventory(String orderId) { /* ... */ }
    private void persistOrder(String orderId) { /* ... */ }
}
```

Trong ví dụ, `parent.makeCurrent()` giúp span con kế thừa context của `orders.process`. `child.makeCurrent()` đặt span kho làm current trong lúc gọi dịch vụ kho. Khi Scope con đóng, context của span cha được khôi phục; `child.end()` kết thúc riêng span kho. Sau toàn bộ workflow, `parent.end()` kết thúc span cha.

Trong ứng dụng Spring Boot đã dùng Java agent, HTTP client hoặc JDBC instrumentation có thể tự tạo span cho lời gọi tương ứng. Trước khi tạo child span thủ công quanh cùng một thao tác, hãy kiểm tra agent đã tạo span chưa để tránh hai span mô tả cùng một lời gọi. Có thể bổ sung span nghiệp vụ ở tầng cao hơn nếu nó cung cấp ranh giới có ý nghĩa riêng.

## 5. Chọn giữa attribute, event và child span

Hãy bắt đầu từ câu hỏi cần trả lời:

| Câu hỏi chẩn đoán | Cách biểu diễn phù hợp | Ví dụ |
|---|---|---|
| Thao tác này thuộc loại nào? | Attribute | `order.channel=web` |
| Một mốc quan trọng xảy ra lúc nào? | Event | `coupon.applied` |
| Phần việc nào mất bao lâu? | Child span | `payment.authorize` |
| Một giá trị thay đổi nhiều lần trong thao tác? | Event cho từng lần thay đổi; attribute nếu chỉ cần trạng thái cuối | `order.status.changed` với `from`/`to` |
| Nhiều công việc độc lập cùng đóng góp vào một kết quả? | Span mới với links khi quan hệ không phải parent-child | Xử lý batch từ nhiều message |

Một quy tắc thực tế:

- **Attribute** cho “đặc điểm”.
- **Event** cho “mốc”.
- **Child span** cho “công việc có thời lượng”.

Không tạo child span chỉ để ghi một thông điệp như “đã áp dụng coupon”; event phù hợp hơn. Không ghi thời lượng gọi thanh toán vào attribute `payment.duration` nếu cần phân tích latency độc lập; child span phù hợp hơn. Không tạo event `request.started` nếu span đã thể hiện thời điểm bắt đầu của request và event không bổ sung thông tin chẩn đoán.

## 6. Parent-child không phải là quan hệ duy nhất giữa các span

Trong xử lý bất đồng bộ, fan-in hoặc batch, một span có thể liên quan đến nhiều context nguồn nhưng không có một parent duy nhất phản ánh đúng quan hệ nghiệp vụ. OpenTelemetry hỗ trợ **span links** để biểu diễn quan hệ giữa các span mà không ép chúng vào cây parent-child.

Ví dụ một worker tổng hợp một batch từ nhiều message. Mỗi message có trace context riêng. Span xử lý batch có thể là span mới và tạo link đến các context của từng message. Links cũng hữu ích khi một tác vụ được kích hoạt bởi nhiều nguyên nhân hoặc khi quan hệ nhân quả không phù hợp với parent trực tiếp.

Không dùng links thay cho child span thông thường. Nếu một thao tác là phần việc con được thực hiện trong phạm vi request cha, parent-child thường là mô hình dễ hiểu nhất. Dùng links khi quan hệ giữa các công việc có tính liên kết nhưng không phải quan hệ sở hữu hoặc bao hàm thời gian.

## 7. Attributes và events cần theo Semantic Conventions

OpenTelemetry Semantic Conventions định nghĩa tên và ý nghĩa thống nhất cho các thuộc tính trong HTTP, database, RPC, messaging và các lĩnh vực khác. Khi có convention phù hợp, hãy dùng đúng tên, kiểu dữ liệu và ý nghĩa thay vì tạo một khóa gần giống.

Với thuộc tính nghiệp vụ riêng, dùng namespace rõ ràng như `order.channel`, `payment.method` hoặc `inventory.warehouse`. Tên event nên mô tả sự kiện đã xảy ra, thường dùng dạng nhất quán trong hệ thống, ví dụ `order.validation.completed` hoặc `inventory.reservation.confirmed`. Tài liệu hóa ý nghĩa và attributes của event để các dịch vụ dùng cùng một quy ước.

Attributes và event attributes đều cần giữ kiểu dữ liệu ổn định. Không dùng cùng một khóa lúc là số, lúc là chuỗi. Không nhét dữ liệu nhạy cảm vào span hoặc event chỉ vì backend có thể lưu được. Baggage và context được truyền xuyên dịch vụ cần được kiểm soát riêng; một attribute trên span không tự động được propagate sang dịch vụ khác.

## 8. Giữ trace hữu ích và có chi phí hợp lý

Trace có thể trở nên quá lớn nếu mọi hàm nội bộ đều tạo child span hoặc mọi dòng log đều trở thành event. Thiết kế span cần cân bằng độ chi tiết với khả năng đọc và chi phí xử lý:

- Tạo span cho ranh giới có ý nghĩa: request, lời gọi dịch vụ, thao tác database hoặc bước nghiệp vụ độc lập cần đo latency.
- Dùng event cho các mốc quan trọng trong cùng thao tác, không ghi mọi dòng thực thi.
- Dùng attributes cho dữ liệu cần lọc hoặc nhóm trace; ưu tiên các khóa ổn định và có giá trị chẩn đoán.
- Tránh lặp lại cùng một dữ liệu ở parent, child và events nếu không có mục đích truy vấn cụ thể.
- Giới hạn kích thước và số lượng attributes/events; xem xét cấu hình giới hạn của SDK và Collector.
- Không giả định sampling làm giảm chi phí instrument xuống bằng không; mã tạo span và tính toán attributes vẫn có thể chạy trước khi dữ liệu bị loại.

Đặc biệt, metric có cardinality nhạy cảm hơn với các chiều phân nhóm có nhiều giá trị. Tránh đưa định danh giao dịch vào metric attributes; trong trace, chỉ ghi định danh nếu có mục tiêu điều tra rõ ràng và chính sách bảo vệ dữ liệu cho phép.

## 9. Chẩn đoán thiết kế chưa phù hợp

| Dấu hiệu trong trace | Nguyên nhân có thể | Cách cải thiện |
|---|---|---|
| Span cha có quá nhiều child spans rất nhỏ | Instrument mọi method hoặc thao tác vụn vặt | Giữ span cho ranh giới nghiệp vụ/kỹ thuật cần đo |
| Không biết một thao tác đã đi qua trạng thái nào | Chỉ giữ attribute trạng thái cuối | Ghi events cho các mốc chuyển trạng thái cần điều tra |
| Không xác định được phần nào chậm | Chỉ dùng event cho lời gọi dịch vụ/database | Tạo child span cho thao tác có duration độc lập |
| Trace có nhiều event lặp lại, khó đọc | Dùng event thay cho log hoặc ghi mọi lần lặp | Chọn mốc có ý nghĩa, chuyển chi tiết lặp sang log/metric phù hợp |
| Cùng một lời gọi có hai span giống nhau | Auto instrumentation và manual instrumentation chồng lấp | Kiểm tra instrumentation hiện có, giữ một span cho cùng ranh giới |
| Batch span có parent gây hiểu nhầm | Ép nhiều message nguồn thành một parent | Tạo span phù hợp và dùng links tới các context nguồn |

Khi review một trace, hãy đọc từ span gốc xuống các span con và hỏi: mỗi span có đại diện cho một thao tác có thời lượng riêng không; mỗi event có ghi một mốc cần biết không; mỗi attribute có mô tả đặc điểm cần lọc không? Nếu không trả lời được một trong các câu hỏi này, có thể loại bỏ hoặc đổi cách biểu diễn để trace rõ hơn.

## Checklist thiết kế

- [ ] Attributes mô tả đặc điểm của span và giữ kiểu dữ liệu nhất quán.
- [ ] Events ghi các mốc có ý nghĩa, có tên rõ ràng và attributes cần thiết.
- [ ] Child spans đại diện cho công việc con có thời lượng hoặc kết quả cần chẩn đoán độc lập.
- [ ] Parent-child được tạo từ context hiện hành hoặc parent được truyền tường minh.
- [ ] Scope được đóng đúng phạm vi và mọi span được kết thúc đúng thời điểm.
- [ ] Links được dùng khi quan hệ không phải một cây parent-child tự nhiên.
- [ ] Semantic Conventions được áp dụng cho thuộc tính chuẩn; trường riêng có namespace.
- [ ] Không tạo span/event quá chi tiết hoặc lặp với auto instrumentation.
- [ ] Dữ liệu nhạy cảm và kích thước telemetry được kiểm soát.

Attributes cho biết thao tác có đặc điểm gì, events cho biết mốc nào đã xảy ra, còn child spans cho biết phần việc nào được thực hiện và mất bao lâu. Khi chọn đúng cách biểu diễn, trace vừa giữ được ngữ cảnh nghiệp vụ vừa cho phép xác định chính xác bước chậm hoặc thất bại trong luồng xử lý Java/Spring Boot.
