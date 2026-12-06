# Ghi mốc diễn tiến bằng addEvent

Một span trong OpenTelemetry mô tả một thao tác có thời điểm bắt đầu và kết thúc. Trong thời gian thao tác đó diễn ra, ứng dụng có thể trải qua nhiều mốc đáng chú ý: bắt đầu kiểm tra dữ liệu, nhận phản hồi từ dịch vụ kho, thử lại một lời gọi hoặc chuyển sang bước xác nhận thanh toán. Nếu chỉ xem thời lượng tổng thể của span, người vận hành có thể biết thao tác kéo dài bao lâu nhưng chưa biết các sự kiện quan trọng xảy ra ở thời điểm nào.

`Span.addEvent` cho phép ghi một **sự kiện có thời điểm xảy ra bên trong vòng đời span**. Event gắn với span hiện tại, có tên, timestamp và các thuộc tính tùy chọn. Khi xem trace, người vận hành có thể đặt các mốc đó lên dòng thời gian của span để hiểu tiến trình xử lý mà không cần tạo một span con cho mọi thay đổi trạng thái nhỏ.

## Event nằm ở đâu trong mô hình trace?

Một trace gồm các span có quan hệ cha-con. Mỗi span đại diện cho một đơn vị công việc có thời lượng; event đánh dấu một thời điểm có ý nghĩa trong đơn vị công việc đó.

```text
Trace: POST /orders
└── Span: order.create ------------------------------
    | start                                          | end
    |                                                |
    |-- Event: order.validation.started              |
    |-- Event: order.validation.completed            |
    |-- Event: inventory.reservation.requested       |
    |-- Event: inventory.reservation.completed      |
    |-- Event: order.persisted                       |
```

Event không có duration riêng và không phải span con. Nó không mở một đơn vị công việc mới; nó ghi lại điều đã xảy ra trong span đang tồn tại. Nếu một thao tác con có thời lượng đáng kể hoặc cần theo dõi độc lập, hãy tạo span con. Nếu chỉ cần đánh dấu một chuyển trạng thái hoặc một mốc trong quy trình, event thường phù hợp hơn.

## Cấu trúc của một span event

Một event thường có ba phần:

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Name | Mô tả loại sự kiện, nên ổn định giữa các lần chạy. | `inventory.reservation.completed` |
| Timestamp | Thời điểm sự kiện xảy ra. | `2026-12-05T08:30:00Z` |
| Attributes | Thông tin bổ sung cho sự kiện tại thời điểm đó. | `inventory.result=reserved` |

Tên event mô tả điều gì đã xảy ra; attributes cung cấp chi tiết cần thiết để hiểu mốc đó. Tránh đưa giá trị động như mã đơn hàng hoặc user ID vào tên event. Nếu cần dữ liệu định danh cho chẩn đoán và chính sách bảo mật cho phép, hãy dùng thuộc tính phù hợp thay vì tạo vô số tên event khác nhau.

## Dùng Span.addEvent trong Java

OpenTelemetry Java API cung cấp các overload thường dùng:

```java
span.addEvent("order.validation.completed");

span.addEvent(
        "inventory.reservation.completed",
        Attributes.of(
                AttributeKey.stringKey("inventory.result"), "reserved"));

span.addEvent(
        "payment.authorization.requested",
        Attributes.of(AttributeKey.stringKey("payment.provider"), "gateway-a"),
        Instant.now());
```

Lệnh đầu chỉ ghi tên event; SDK gán timestamp tại thời điểm gọi. Lệnh thứ hai bổ sung attributes. Lệnh thứ ba truyền timestamp tường minh bằng `Instant`, hữu ích khi ứng dụng đã có thời điểm sự kiện từ một nguồn khác hoặc cần ghi mốc theo đồng hồ đã được xác định. Chỉ dùng timestamp tường minh khi ý nghĩa thời gian rõ ràng; tránh tự tạo timestamp từ dữ liệu không đáng tin cậy.

Các event được thêm vào span đang ghi nhận. Vì vậy, cần gọi `addEvent` trước khi kết thúc span và trong đúng ngữ cảnh của thao tác. Nếu span không được recording hoặc bị loại bởi sampling, event có thể không xuất hiện trong dữ liệu được gửi tới backend.

## Ví dụ trong một quy trình Spring Boot

Giả sử `order-service` xử lý yêu cầu tạo đơn hàng. Span `order.create` mô tả toàn bộ thao tác; các event đánh dấu bước xác thực và giữ hàng. Ví dụ dưới đây giả định `Tracer` đã được cấu hình và inject vào Spring bean thông qua OTel SDK hoặc Java agent.

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import org.springframework.stereotype.Service;

@Service
public class OrderWorkflow {
    private final Tracer tracer;
    private final InventoryClient inventoryClient;

    public OrderWorkflow(Tracer tracer, InventoryClient inventoryClient) {
        this.tracer = tracer;
        this.inventoryClient = inventoryClient;
    }

    public void createOrder(int itemCount) {
        Span span = tracer.spanBuilder("order.create")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.addEvent("order.validation.started");
            validateOrder(itemCount);
            span.addEvent("order.validation.completed");

            span.addEvent("inventory.reservation.requested",
                    Attributes.of(AttributeKey.longKey("order.item_count"),
                            (long) itemCount));
            inventoryClient.reserve(itemCount);
            span.addEvent("inventory.reservation.completed",
                    Attributes.of(AttributeKey.stringKey("inventory.result"),
                            "reserved"));
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }

    private void validateOrder(int itemCount) {
        if (itemCount <= 0) {
            throw new IllegalArgumentException("itemCount must be positive");
        }
    }
}
```

Trong ví dụ:

- `order.create` là span có thời lượng, biểu diễn toàn bộ bước tạo đơn hàng.
- `order.validation.started` và `order.validation.completed` ghi hai mốc của bước kiểm tra.
- `inventory.reservation.requested` và `inventory.reservation.completed` ghi lại tiến trình giữ hàng.
- `order.item_count` và `inventory.result` là event attributes, mô tả ngữ cảnh của từng mốc.
- `makeCurrent()` đặt span vào context để các instrumentation được gọi bên trong có thể tạo span con đúng quan hệ.
- `recordException` ghi nhận ngoại lệ và `setStatus(ERROR)` đánh dấu span thất bại; `finally` bảo đảm span được kết thúc.

Nếu `InventoryClient` đã được Java agent instrument, lời gọi HTTP có thể tạo một span `CLIENT` con. Event `inventory.reservation.requested` và `inventory.reservation.completed` vẫn hữu ích vì chúng diễn tả ý nghĩa nghiệp vụ bao quanh lời gọi kỹ thuật đó. Tránh tạo thêm một span thủ công chỉ để lặp lại chính xác span HTTP mà agent đã tạo.

## Chọn event hay span con?

Chọn theo câu hỏi mà người vận hành cần trả lời:

| Tình huống | Nên dùng | Lý do |
| --- | --- | --- |
| Đánh dấu bắt đầu hoặc hoàn tất kiểm tra đầu vào | Event | Đây là mốc tức thời trong thao tác cha. |
| Ghi nhận cache hit hoặc cache miss | Event | Thường là kết quả tức thời cần giải thích hành vi của span. |
| Một lời gọi HTTP tới dịch vụ khác | Span con (thường do instrumentation client tạo) | Có thời lượng, endpoint, kết quả và quan hệ phụ thuộc riêng. |
| Truy vấn cơ sở dữ liệu có thời lượng | Span con | Cần đo riêng thời gian và kết quả của lời gọi DB. |
| Một bước nghiệp vụ kéo dài và cần phân tích độc lập | Span con | Có ranh giới bắt đầu/kết thúc riêng. |
| Một lần retry được thực hiện | Event hoặc span con tùy mục tiêu | Event ghi mốc retry; span con phù hợp nếu cần đo thời gian lần thử. |

Event giúp thêm chi tiết mà không làm cây span quá sâu. Tuy nhiên, nếu ghi mọi vòng lặp hoặc mọi phần tử xử lý thành event, span có thể chứa quá nhiều event và khó đọc. Với thao tác lặp số lượng lớn, nên dùng metric để tổng hợp số lượng hoặc tạo span con có chọn lọc cho những lần gọi cần điều tra.

## Event attributes và span attributes

Span attributes mô tả toàn bộ thao tác hoặc ngữ cảnh chung của span. Event attributes mô tả riêng mốc sự kiện. Ví dụ, `service.name` thuộc Resource; `http.request.method` có thể mô tả request span; còn `inventory.result` có thể mô tả kết quả tại event `inventory.reservation.completed`.

Hãy đặt thuộc tính ở phạm vi nhỏ nhất vẫn đáp ứng nhu cầu truy vấn:

- Thuộc tính ổn định cho cả thao tác đặt trên span.
- Chi tiết chỉ đúng tại một mốc đặt trên event.
- Số liệu cần tổng hợp theo thời gian ghi bằng metrics.
- Thông tin sự kiện cần tìm kiếm độc lập hoặc có nội dung dài có thể phù hợp với logs, gắn trace context khi cần.

Ưu tiên Semantic Conventions khi có thuộc tính chuẩn. Với thuộc tính nghiệp vụ riêng, chọn tên rõ ràng, kiểu dữ liệu ổn định và thống nhất giữa các dịch vụ. Không ghi token, mật khẩu, dữ liệu thanh toán hoặc thông tin cá nhân vào event attributes. Không đưa mã duy nhất vào tên event; dữ liệu có cardinality cao có thể làm trace khó tìm kiếm và tăng chi phí lưu trữ.

## Timestamp và thứ tự sự kiện

Nếu không truyền timestamp, API ghi nhận thời điểm khi `addEvent` được gọi. Nếu ứng dụng truyền `Instant`, event dùng thời điểm được chỉ định. Điều này hữu ích khi ứng dụng nhận một callback hoặc thông điệp có timestamp đáng tin cậy và muốn biểu diễn thời điểm sự kiện thực tế xảy ra thay vì thời điểm xử lý callback.

Khi dùng timestamp từ hệ thống khác, cần hiểu nguồn đồng hồ, múi giờ và độ chính xác. Đồng hồ giữa các máy có thể lệch nhau; event timestamp không tự sửa sai lệch đồng hồ. Khi so sánh sự kiện xuyên dịch vụ, kết hợp trace context, timestamp và thông tin hệ thống để diễn giải đúng.

Không nên dùng event để thay thế thời lượng. Nếu cần biết bước giữ hàng mất bao lâu, hãy tạo span cho thao tác giữ hàng hoặc dùng span client do instrumentation tạo. Hai event đánh dấu `requested` và `completed` chỉ cho thấy hai mốc; backend không nhất thiết tính duration của chúng như duration của một span.

## Ghi nhận exception

Khi thao tác phát sinh ngoại lệ, OTel Java API cung cấp `span.recordException(exception)` để ghi nhận exception dưới dạng event theo quy ước exception. Thông thường nên dùng API này thay vì tự tạo event tên `exception` với các thuộc tính tự đặt, vì API giúp chuẩn hóa cách biểu diễn.

```java
try {
    paymentClient.authorize();
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
}
```

`recordException` không tự quyết định mọi ngoại lệ đều phải làm span thành ERROR; mã ứng dụng cần đặt status theo ngữ nghĩa thao tác. Ví dụ, một kết quả từ chối hợp lệ theo quy tắc nghiệp vụ có thể không phải lỗi kỹ thuật. Tránh gọi `recordException` rồi lại tạo một event exception trùng lặp với cùng stack trace.

## Sampling và giới hạn số event

Event được lưu cùng span. Nếu span bị loại bởi sampling hoặc không được recording, event không thể được xuất độc lập như một trace riêng. Do đó, khi thiết kế sampling, cần cân nhắc khả năng giữ lại trace có những sự kiện quan trọng như retry, lỗi hoặc chuyển trạng thái.

SDK có thể áp dụng giới hạn số event trên mỗi span và giới hạn kích thước thuộc tính để kiểm soát bộ nhớ và dung lượng telemetry. Nếu ứng dụng thêm quá nhiều event, một số event có thể bị loại theo giới hạn đã cấu hình. Tên và giới hạn cụ thể phụ thuộc phiên bản SDK; hãy kiểm tra cấu hình SpanLimits của phiên bản đang dùng và theo dõi các chỉ báo về dữ liệu bị loại nếu có.

Không dùng event để ghi mọi thao tác tần suất cao. Một trace với hàng nghìn event có thể tốn bộ nhớ, băng thông và làm giao diện trace khó sử dụng. Dùng metrics cho thống kê tổng hợp; dùng logs cho sự kiện cần nội dung chi tiết; dùng event cho một số mốc có ý nghĩa trong vòng đời span.

## Kiểm chứng event tại Collector

Khi ứng dụng xuất OTLP tới OpenTelemetry Collector với debug exporter, event sẽ xuất hiện bên trong phần span được in ra. Có thể kiểm tra theo các bước:

1. Tạo một request đi qua thao tác có gọi `addEvent`.
2. Theo dõi log Collector và tìm span `order.create`.
3. Kiểm tra danh sách `Events` trong span có tên `order.validation.started`, `inventory.reservation.requested` và các mốc tương ứng.
4. Xác nhận timestamp của event nằm trong khoảng thời gian bắt đầu/kết thúc span.
5. Kiểm tra event attributes có giá trị và kiểu dữ liệu mong đợi.
6. Khi có exception thử nghiệm, xác minh event exception và trạng thái span phản ánh đúng kết quả.

Ví dụ cấu trúc output có thể tương tự:

```text
Span: order.create
  TraceID: ...
  SpanID: ...
  Events:
    - Name: order.validation.started
      Time: ...
    - Name: inventory.reservation.requested
      Attributes:
        order.item_count: 2
      Time: ...
    - Name: inventory.reservation.completed
      Attributes:
        inventory.result: reserved
      Time: ...
```

Định dạng hiển thị cụ thể tùy Collector và backend. Điều cần xác nhận là event được gắn trong đúng span, có thứ tự/thời gian hợp lý và mang attributes đúng. Nếu không thấy event, kiểm tra span có được recording, đoạn mã `addEvent` có chạy trước `span.end()`, exporter có gửi trace và Collector có nhận trace đó hay không.

## Những lỗi thiết kế thường gặp

- **Tạo span cho mọi mốc nhỏ:** làm cây trace sâu và nhiều span không cần thiết. Dùng event cho mốc tức thời trong span cha.
- **Ghi mọi thứ thành event:** tạo span quá nhiều event, khó đọc và tăng chi phí. Chọn mốc phục vụ chẩn đoán.
- **Đưa giá trị động vào tên event:** làm tên không ổn định và khó tổng hợp. Dùng tên cố định, chuyển chi tiết phù hợp sang attributes.
- **Dùng event thay cho metric:** event không phù hợp để tổng hợp số lượng lớn theo thời gian. Dùng counter hoặc histogram cho số liệu tổng hợp.
- **Gọi addEvent sau khi span kết thúc:** event không còn thuộc vòng đời ghi nhận hợp lệ của span. Thêm event trước `end()`.
- **Tự ghi exception trùng lặp:** dùng `recordException` và đặt status theo ngữ nghĩa, tránh phát thêm event giống hệt.
- **Bỏ qua sampling và limits:** event có thể không được giữ hoặc bị giới hạn theo cấu hình SDK. Kiểm tra sampling và SpanLimits khi thiết kế.

`Span.addEvent` phù hợp để ghi lại các mốc quan trọng trong một thao tác đang diễn ra. Khi dùng đúng, event giúp trace thể hiện không chỉ thao tác kéo dài bao lâu mà còn cho biết những bước đáng chú ý xảy ra vào lúc nào. Với ứng dụng Java/Spring Boot, hãy đặt event ở các chuyển trạng thái nghiệp vụ cần chẩn đoán, giữ tên ổn định, thêm attributes có chọn lọc và kiểm tra event xuất hiện trong đúng span tại Collector hoặc backend.
