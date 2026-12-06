# Chọn ranh giới span theo thao tác có ý nghĩa

Khi instrument một ứng dụng Java/Spring Boot, không phải mọi hàm được gọi đều cần một span. Nếu tạo span cho từng getter, setter hoặc lời gọi hàm nhỏ, trace sẽ có quá nhiều nút và khó cho biết điều gì thực sự làm request chậm. Ngược lại, nếu chỉ tạo một span cho toàn bộ request, người vận hành có thể biết request kéo dài bao lâu nhưng không xác định được bước nghiệp vụ hoặc lời gọi phụ thuộc nào gây ra độ trễ.

Thiết kế span là chọn những ranh giới công việc giúp giải thích hành vi của ứng dụng. Một span nên đại diện cho một thao tác có tên, có thời lượng và có ích khi chẩn đoán: nhận request, tạo đơn hàng, gọi dịch vụ kho, truy vấn cơ sở dữ liệu hoặc xử lý một message. Các span có quan hệ cha-con tạo thành cây diễn tả luồng thực thi. Thiết kế tốt cân bằng giữa độ chi tiết, khả năng đọc trace và chi phí thu thập telemetry.

## Span trả lời câu hỏi nào?

Một span biểu diễn một đơn vị công việc trong một khoảng thời gian. Nó có thời điểm bắt đầu, thời điểm kết thúc, tên, loại, context, thuộc tính, event và trạng thái. Khi nhiều span liên kết với nhau, trace giúp trả lời:

- Request hoặc tác vụ đã đi qua những thành phần nào?
- Bước nào chiếm nhiều thời gian nhất?
- Thao tác nào gọi ra dịch vụ hoặc hệ thống phụ thuộc?
- Lỗi xuất hiện ở ranh giới nào?
- Các bước xử lý có chạy tuần tự hay chồng lấn?

Một span có ích khi thời lượng và kết quả của nó giúp phân tích một đơn vị công việc. Ví dụ `order.create` mô tả thao tác tạo đơn hàng; `inventory.reserve` mô tả lời gọi giữ hàng; `postgresql.query` hoặc span DB do instrumentation thư viện tạo mô tả truy vấn cơ sở dữ liệu. Các tên này nói rõ công việc hơn một span chung chung tên `process` hoặc `execute`.

## Chọn ranh giới theo đơn vị công việc

Hãy bắt đầu từ luồng nghiệp vụ và xác định các bước có thể được giải thích độc lập. Một ranh giới thường đáng instrument khi có ít nhất một trong các đặc điểm sau:

- Có thời lượng đủ quan trọng để ảnh hưởng độ trễ tổng thể.
- Gọi một thành phần bên ngoài như HTTP service, database, message broker hoặc cache.
- Có thể thất bại độc lập và cần xác định nguyên nhân.
- Đại diện cho một bước nghiệp vụ mà nhóm vận hành cần hiểu.
- Là điểm chuyển giao công việc giữa các thread, tiến trình hoặc dịch vụ.

Ví dụ luồng tạo đơn hàng:

```mermaid
flowchart TD
    A[POST /orders] --> B[order.create]
    B --> C[order.validate]
    B --> D[inventory.reserve]
    D --> E[HTTP call inventory-service]
    B --> F[order.persist]
    F --> G[Database call]
```

Sơ đồ thể hiện các đơn vị công việc có thể xuất hiện trong trace. `POST /orders` thường là server span do instrumentation HTTP tạo; `inventory.reserve` có thể là span nghiệp vụ thủ công; lời gọi HTTP và database có thể đã được agent instrument tự động. Trước khi thêm span, hãy kiểm tra span hiện có để tránh instrument trùng một thao tác.

## Cây span cha-con phản ánh cấu trúc xử lý

Một span con nên nằm dưới span cha thể hiện đơn vị công việc đã khởi phát nó. Ví dụ, `order.create` là span con của request HTTP server; `inventory.reserve` là span con của `order.create`; span HTTP client do thư viện tạo có thể là span con của `inventory.reserve`.

```text
Trace: POST /orders
└── SERVER: POST /orders
    └── INTERNAL: order.create
        ├── INTERNAL: order.validate
        ├── INTERNAL: inventory.reserve
        │   └── CLIENT: HTTP GET /inventory/{sku}
        └── INTERNAL: order.persist
            └── CLIENT: database INSERT order
```

Quan hệ cha-con giúp người xem phân biệt thời gian của toàn bộ thao tác với thời gian của từng bước bên trong. Thời lượng span cha thường bao trùm các span con; không cộng thời lượng cha với thời lượng con như những khoảng thời gian độc lập vì sẽ đếm trùng.

Không nên tạo cây span theo cấu trúc class hoặc call stack một cách máy móc. Mục tiêu là mô tả công việc và các dependency có ý nghĩa. Một lớp Java có thể chứa nhiều thao tác nghiệp vụ, và một thao tác nghiệp vụ có thể đi qua nhiều lớp.

## Khi nào dùng span, event, metric hoặc log?

Các loại telemetry bổ sung cho nhau, nhưng phục vụ những câu hỏi khác nhau:

| Cần ghi nhận | Cách phù hợp | Ví dụ |
| --- | --- | --- |
| Một thao tác có thời lượng và kết quả riêng | Span | `inventory.reserve` |
| Một mốc tức thời trong span đang chạy | Span event | `inventory.reservation.completed` |
| Tổng số lần thao tác hoặc phân bố thời gian qua nhiều request | Metric | `orders.created`, `order.processing.duration` |
| Chi tiết sự kiện cần nội dung và ngữ cảnh phong phú | Log | `inventory reservation rejected` |

Không tạo span cho mỗi thay đổi trạng thái nhỏ nếu chúng chỉ cần đánh dấu thời điểm; dùng event. Không tạo span cho mỗi lần tăng bộ đếm; dùng metric. Nếu cần ghi thông tin chi tiết để tìm kiếm độc lập, dùng log có trace context. Chọn đúng loại dữ liệu giúp trace không bị phình to và backend có thể tổng hợp hiệu quả.

Logs bổ sung nội dung sự kiện và ngữ cảnh chi tiết; khi log mang `trace_id` hoặc `span_id`, người vận hành có thể chuyển từ span sang những bản ghi liên quan. Vì vậy, span nên tập trung vào thời lượng và cấu trúc công việc, còn logs lưu các chi tiết sự kiện cần tìm kiếm riêng.

## Đặt tên span ổn định và có ý nghĩa

Tên span nên mô tả thao tác, không mô tả từng đối tượng cụ thể. Một số ví dụ:

| Nên dùng | Tránh dùng | Lý do |
| --- | --- | --- |
| `order.create` | `order.create.123456` | Mã đơn hàng là dữ liệu động, không nên nằm trong tên. |
| `inventory.reserve` | `reserve-SKU-ABC` | SKU thay đổi theo request. |
| `payment.authorize` | `authorize-user-42` | User ID làm tên span không ổn định. |
| `cache.lookup` | `cache.lookup.key-xyz` | Cache key thường có cardinality cao. |

Tên ổn định giúp nhóm gom các span cùng loại, so sánh độ trễ giữa các lần chạy và viết truy vấn/dashboards. Dùng thuộc tính để mô tả các giá trị biến đổi nếu chúng cần thiết và được phép thu thập. Với span do instrumentation HTTP/DB tạo, ưu tiên Semantic Conventions và quy tắc đặt tên của thư viện thay vì đổi tên tùy tiện.

## Chọn SpanKind theo vai trò của thao tác

OpenTelemetry định nghĩa năm loại span thường gặp:

| SpanKind | Dùng cho | Ví dụ |
| --- | --- | --- |
| `SERVER` | Nhận và xử lý request từ bên ngoài | Spring MVC endpoint nhận `POST /orders` |
| `CLIENT` | Gọi một hệ thống hoặc dịch vụ bên ngoài | HTTP client gọi `inventory-service` |
| `INTERNAL` | Công việc nội bộ trong một tiến trình | Kiểm tra đơn hàng, tính tổng tiền |
| `PRODUCER` | Gửi message hoặc tạo công việc bất đồng bộ | Publish `OrderCreated` lên broker |
| `CONSUMER` | Nhận và xử lý message/công việc | Consumer xử lý `OrderCreated` |

SpanKind mô tả vai trò của span trong giao tiếp, không chỉ mô tả tên hàm. Các thư viện instrumentation thường tự chọn kind cho HTTP server, HTTP client hoặc messaging. Khi tạo span thủ công, hãy chọn kind phản ánh đúng thao tác. Không đặt tất cả span thành `INTERNAL` nếu span thực sự là một lần gọi client hoặc xử lý request server.

## Attributes: ghi thông tin cần thiết để chẩn đoán

Attributes là các cặp key-value mô tả span. Có thể ghi thông tin về loại nghiệp vụ, số lượng đối tượng, kết quả hoặc chế độ xử lý. Ưu tiên Semantic Conventions cho các thuộc tính chuẩn như HTTP, database và messaging; với thuộc tính nghiệp vụ riêng, dùng namespace nhất quán.

Ví dụ thuộc tính có ích:

- `order.item_count`: số mặt hàng trong đơn.
- `order.channel`: kênh tạo đơn với tập giá trị hữu hạn.
- `inventory.result`: kết quả giữ hàng.
- `retry.attempt`: số lần thử lại nếu thông tin này thực sự cần cho điều tra.

Tránh ghi token, mật khẩu, thông tin thẻ, nội dung request nhạy cảm hoặc dữ liệu cá nhân không cần thiết. Không đưa mã định danh có giá trị khác nhau liên tục vào metric labels; với span attributes, cũng cần cân nhắc dung lượng, khả năng truy vấn và chính sách dữ liệu.

Resource mô tả dịch vụ tạo telemetry, ví dụ `service.name=order-service`; span attributes mô tả thao tác cụ thể, ví dụ `order.channel=web`. Không lặp lại Resource attributes trên mọi span nếu không có lý do rõ ràng.

## Ví dụ thiết kế span trong Java/Spring Boot

Giả sử agent đã instrument request HTTP vào Spring MVC và lời gọi HTTP client. Ứng dụng chỉ cần bổ sung span cho bước nghiệp vụ `order.create` và `inventory.reserve` nếu những bước này mang ý nghĩa chẩn đoán riêng.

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
public class OrderService {
    private final Tracer tracer;
    private final InventoryClient inventoryClient;

    public OrderService(Tracer tracer, InventoryClient inventoryClient) {
        this.tracer = tracer;
        this.inventoryClient = inventoryClient;
    }

    public void createOrder(int itemCount, String channel) {
        Span span = tracer.spanBuilder("order.create")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("order.item_count", (long) itemCount);
            span.setAttribute("order.channel", channel);

            validate(itemCount);

            Span reserveSpan = tracer.spanBuilder("inventory.reserve")
                    .setSpanKind(SpanKind.INTERNAL)
                    .startSpan();
            try (Scope reserveScope = reserveSpan.makeCurrent()) {
                inventoryClient.reserve(itemCount);
            } catch (RuntimeException exception) {
                reserveSpan.recordException(exception);
                reserveSpan.setStatus(StatusCode.ERROR);
                throw exception;
            } finally {
                reserveSpan.end();
            }
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }

    private void validate(int itemCount) {
        if (itemCount <= 0) {
            throw new IllegalArgumentException("itemCount must be positive");
        }
    }
}
```

Trong ví dụ, span `order.create` đại diện cho bước nghiệp vụ tổng thể; `inventory.reserve` là một đơn vị công việc con có thể thất bại độc lập. Vì `reserveSpan.makeCurrent()` được gọi khi `order.create` đang current, span giữ hàng trở thành span con. Nếu `InventoryClient` được agent instrument, lời gọi HTTP bên trong có thể tạo thêm span `CLIENT` dưới `inventory.reserve`.

Ví dụ minh họa cách thiết kế ranh giới; trong ứng dụng thực tế cần bảo đảm việc inject `Tracer` dùng chung SDK đã cấu hình và không khởi tạo SDK mới trong service. Nếu agent đã tạo span cho lời gọi HTTP, không thêm span thủ công thứ hai quanh cùng lời gọi chỉ để lặp thông tin kỹ thuật.

## Xử lý lỗi và trạng thái span

Span nên kết thúc ở mọi đường đi, kể cả khi thao tác phát sinh exception. Dùng `try/finally` hoặc `try-with-resources` cho scope và gọi `span.end()` trong `finally`. Khi có lỗi kỹ thuật làm thao tác thất bại, có thể ghi exception bằng `recordException` và đặt status `ERROR`.

Không phải mọi kết quả nghiệp vụ không thành công đều là lỗi kỹ thuật. Ví dụ, yêu cầu bị từ chối vì hết hàng có thể là một kết quả hợp lệ của nghiệp vụ; nhóm cần quyết định status theo ngữ nghĩa thao tác và quy ước của hệ thống. Tránh đánh dấu ERROR cho mọi response không phải 2xx nếu đó là một trạng thái nghiệp vụ dự kiến.

Nếu span cha thất bại vì một thao tác con, ghi nhận lỗi ở span phản ánh đúng ranh giới thất bại. Có thể ghi lỗi ở cả span con và span cha nếu cả hai đơn vị công việc đều thực sự thất bại; tránh ghi trùng exception một cách máy móc ở mọi lớp.

## Thiết kế span cho xử lý bất đồng bộ

Trong Spring Boot, một request có thể khởi tạo tác vụ chạy trên executor, `CompletableFuture`, scheduler hoặc message broker. Ranh giới span cần phản ánh công việc bất đồng bộ và context phải được truyền đúng.

Với tác vụ được khởi tạo từ request, có thể tạo span con bao quanh tác vụ khi context hiện tại được truyền sang executor. Khi task chạy, khôi phục context để span con giữ quan hệ với span cha. Nếu tác vụ được xử lý qua message broker, producer và consumer thường có span riêng; trace context được inject vào message header và extract khi consumer nhận message.

Không giữ một span mở lâu hơn vòng đời công việc chỉ vì muốn gắn mọi callback vào một request. Nếu tác vụ tiếp tục sau khi HTTP response đã trả về, hãy quyết định rõ span biểu diễn phần khởi tạo hay toàn bộ công việc nền. Có thể dùng span liên kết (links) khi quan hệ giữa các công việc không phù hợp với cây parent-child đơn giản, chẳng hạn một batch xử lý nhiều message độc lập.

## Tránh instrument quá mức

Tạo nhiều span không đồng nghĩa với quan sát tốt hơn. Quá nhiều span có thể làm tăng CPU, bộ nhớ, băng thông và chi phí lưu trữ; trace trở nên khó đọc vì các thao tác nhỏ che khuất bước quan trọng.

Một số nguyên tắc giúp giữ trace dễ đọc:

1. Bắt đầu từ request hoặc message entry point, sau đó thêm các dependency và bước nghiệp vụ có ý nghĩa.
2. Tạo span cho thao tác có thời lượng, ranh giới hoặc kết quả cần phân tích riêng.
3. Dùng event cho mốc tức thời thay vì tạo span cho từng thay đổi trạng thái nhỏ.
4. Dùng metrics cho số lượng và phân bố đo lường trên nhiều request.
5. Tận dụng instrumentation thư viện trước khi viết instrumentation thủ công.
6. Dùng tên ổn định, attributes có chọn lọc và sampling phù hợp.
7. Kiểm tra trace với request thực tế để loại bỏ span trùng hoặc span không cung cấp thêm thông tin.

## Kiểm tra thiết kế span bằng một trace thực tế

Sau khi instrument một luồng tạo đơn hàng, hãy kiểm tra trace ở backend hoặc Collector:

- Span gốc có đại diện đúng request HTTP hoặc message đầu vào không?
- Các span con có thể hiện những bước nghiệp vụ và dependency cần phân tích không?
- Tên span có ổn định, không chứa ID động không?
- SpanKind có đúng vai trò server, client, internal, producer hoặc consumer không?
- Quan hệ parent-child có phản ánh luồng thực thi và context propagation không?
- Thời lượng span cha và con có hợp lý, có bị hiểu nhầm thành các khoảng thời gian cộng dồn không?
- Attributes có giúp lọc và chẩn đoán mà không chứa dữ liệu nhạy cảm hoặc cardinality quá cao không?
- Exception và status có phản ánh đúng ranh giới thất bại không?
- Có span nào bị tạo trùng bởi agent và mã thủ công không?

Nếu trace quá lớn, hãy xác định các span không trả lời câu hỏi vận hành nào và loại bỏ hoặc chuyển chúng thành event/metric. Nếu trace quá ít chi tiết, bổ sung span ở bước nghiệp vụ hoặc dependency đang thiếu. Đánh giá bằng khả năng giải thích một request thực tế, không chỉ bằng số lượng span được tạo.

Thiết kế span tốt giúp traces kể lại luồng xử lý theo những đơn vị công việc có ý nghĩa. Với Java/Spring Boot, hãy giữ span ở ranh giới request, dependency và bước nghiệp vụ cần chẩn đoán; để agent instrument các thư viện được hỗ trợ, bổ sung OTel API ở nơi cần ngữ nghĩa riêng và kiểm tra cây span trên request đầu cuối. Kết hợp traces với metrics và logs có trace context giúp người vận hành chuyển từ xu hướng tổng thể tới một lần xử lý cụ thể và các chi tiết liên quan. Cách làm này giữ trace đủ chi tiết để tìm nguyên nhân chậm/lỗi mà vẫn dễ đọc và có chi phí hợp lý.
