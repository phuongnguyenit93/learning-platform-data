# recordException và thiết lập StatusCode

Khi một hoạt động được instrument bằng OpenTelemetry, span cần cho biết điều gì đã xảy ra nếu công việc thất bại. `recordException()` ghi exception thành một event trên span; `setStatus()` đặt trạng thái tổng thể của span, thường là `ERROR` khi operation không hoàn thành như dự kiến. Hai thao tác bổ sung cho nhau nhưng có ý nghĩa khác nhau: exception event cung cấp chi tiết về lỗi, còn status giúp backend lọc và nhận diện span có lỗi.

Trong ứng dụng Java/Spring Boot thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, việc ghi nhận lỗi đúng giúp nối log, exception và trace xuyên dịch vụ. Bài này trình bày vòng đời ghi exception, ba giá trị `StatusCode`, cách xử lý exception được ném lại hoặc phục hồi, lỗi không có exception, và những lưu ý về semantic conventions cùng dữ liệu nhạy cảm.

## 1. Exception event và span status trả lời hai câu hỏi khác nhau

Một span mô tả một operation trong hệ thống. Khi operation gặp lỗi, người vận hành thường cần biết:

- **Lỗi cụ thể là gì?** Exception event có thể chứa loại exception, thông điệp và stack trace.
- **Operation kết thúc với kết quả nào?** Span status biểu thị trạng thái tổng thể của operation.

`recordException()` ghi một event có tên `exception` vào span, kèm các thuộc tính exception theo Semantic Conventions. Lời gọi này không tự kết thúc span và cũng không tự đặt status thành `ERROR`.

`setStatus(StatusCode.ERROR, description)` đánh dấu span là lỗi. Status không chứa toàn bộ stack trace hay nguyên nhân; nó là tín hiệu tổng quát để truy vấn và hiển thị spans có lỗi.

```mermaid
flowchart TD
    A[Operation starts] --> B[Span is recording]
    B --> C{Operation throws exception?}
    C -->|Yes| D[recordException throwable]
    D --> E[setStatus ERROR]
    C -->|No| F{Operation failed without exception?}
    F -->|Yes| E
    F -->|No| G[Keep status UNSET or set OK when needed]
    E --> H[End span]
    G --> H
    H --> I[SpanProcessor and exporter]
```

Nếu chỉ gọi `recordException()`, backend có thể thấy exception event nhưng span status vẫn là `UNSET`. Nếu operation thất bại mà không ném exception, có thể cần đặt status `ERROR` và thêm event/attribute mô tả nguyên nhân. Với lỗi có exception, thường nên ghi cả event và status.

## 2. Ba giá trị StatusCode

OpenTelemetry định nghĩa ba giá trị cho status của span:

| StatusCode | Ý nghĩa | Cách dùng |
|---|---|---|
| `UNSET` | Chưa đưa ra kết luận rõ ràng về trạng thái | Giá trị mặc định; phù hợp khi không có lỗi cần ghi nhận |
| `OK` | Operation được xác định là thành công | Chỉ đặt khi cần khẳng định tường minh trạng thái thành công |
| `ERROR` | Operation thất bại | Đặt khi operation không hoàn thành theo ngữ nghĩa mong đợi |

Span mới thường bắt đầu ở trạng thái `UNSET`. Không cần đặt `OK` cho mọi span thành công. Nếu span đã được đặt `ERROR`, lời gọi `setStatus(OK)` sau đó không được dùng để xóa trạng thái lỗi; status `ERROR` có mức ưu tiên cao hơn. Mô tả status chỉ có ý nghĩa khi status là `ERROR`.

Không đồng nhất mọi exception với lỗi nghiệp vụ. Một exception có thể được bắt và xử lý thành công ở trong operation. Ngược lại, một operation có thể thất bại do kết quả trả về, timeout hoặc từ chối nghiệp vụ mà không ném exception. Hãy đặt status theo kết quả cuối cùng của operation được span đại diện.

## 3. Dùng recordException trong Java

`Span.recordException(Throwable)` ghi thông tin exception vào span hiện tại. SDK Java tạo exception event theo quy ước OpenTelemetry, thường gồm:

- `exception.type`: tên lớp của exception.
- `exception.message`: thông điệp exception nếu có.
- `exception.stacktrace`: stack trace nếu được ghi nhận.

Ví dụ ghi exception và đặt trạng thái lỗi:

```java
Span span = tracer.spanBuilder("payment.authorize").startSpan();
try (Scope scope = span.makeCurrent()) {
    paymentGateway.authorize(command);
} catch (PaymentGatewayException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR, "Payment authorization failed");
    throw error;
} finally {
    span.end();
}
```

Trong ví dụ, span được kết thúc trong `finally`, do đó vẫn hoàn tất khi gateway ném exception. `Scope` được đóng khi rời khối try-with-resources, giúp khôi phục context trước đó. Exception được ném lại để tầng gọi xử lý theo luồng lỗi của ứng dụng.

`recordException()` chỉ có ích khi span được ghi nhận và còn mở. Nếu sampler tạo non-recording span, event có thể không được lưu. Dù span không recording, vẫn phải thực hiện operation nghiệp vụ và kết thúc span đúng vòng đời.

### 3.1. Ghi nhận lỗi ở đúng ranh giới

Một exception có thể đi qua nhiều tầng: repository, service, controller và filter. Nếu mọi tầng đều gọi `recordException()` cho cùng một throwable, trace sẽ có nhiều exception event mô tả cùng một lỗi. Nên chọn span đại diện cho operation thực sự thất bại và ghi lỗi tại ranh giới có trách nhiệm xử lý hoặc báo cáo lỗi đó.

Instrumentation tự động cho HTTP, database hoặc messaging có thể đã ghi exception. Trước khi bổ sung ghi nhận thủ công, kiểm tra span nào đã chứa exception event và status. Với lỗi đã được instrumentation ghi đúng, không cần ghi lại một bản sao trên cùng span.

## 4. Ghi exception nhưng xử lý thành công

Không phải exception nào cũng làm operation cuối cùng thất bại. Ví dụ, ứng dụng gọi cache nhưng cache lỗi; service bắt exception, đọc dữ liệu từ database dự phòng và trả kết quả thành công. Có thể ghi lại sự kiện fallback để điều tra, nhưng status của span tổng thể không nhất thiết là `ERROR`.

```java
Span span = tracer.spanBuilder("catalog.load-product").startSpan();
try (Scope scope = span.makeCurrent()) {
    try {
        return cache.get(productId);
    } catch (CacheUnavailableException error) {
        span.recordException(error);
        span.addEvent("catalog.cache.fallback");
        return productRepository.findById(productId);
    }
} finally {
    span.end();
}
```

Trong trường hợp này, exception là tín hiệu về vấn đề của cache, nhưng operation `catalog.load-product` vẫn có thể thành công nhờ fallback. Nếu cần phân biệt chất lượng của từng bước, hãy tạo span con riêng cho thao tác cache và database. Khi span cha đại diện cho toàn bộ operation đã thành công, tránh đặt `ERROR` chỉ vì một bước phụ đã được phục hồi.

Nếu exception được bắt để chuyển thành kết quả nghiệp vụ bình thường, hãy cân nhắc ghi event hoặc attribute có ý nghĩa thay vì luôn ghi exception stack trace. Ghi exception chỉ khi thông tin đó hữu ích cho chẩn đoán và được phép lưu trữ.

## 5. Operation thất bại mà không có exception

Một số API trả về kết quả thất bại thay vì ném exception. Ví dụ, một hệ thống bên ngoài trả về kết quả từ chối, hoặc một thao tác hết thời gian chờ được biểu diễn bằng trạng thái trong response. Nếu kết quả đó có nghĩa operation của span thất bại, đặt status `ERROR` dù không có throwable:

```java
Span span = tracer.spanBuilder("payment.authorize").startSpan();
try (Scope scope = span.makeCurrent()) {
    PaymentResult result = paymentGateway.authorize(command);

    if (!result.approved()) {
        span.setStatus(StatusCode.ERROR, "Payment authorization was declined");
        span.addEvent("payment.authorization.declined");
        return result;
    }

    return result;
} finally {
    span.end();
}
```

Việc đặt status phải phản ánh ngữ nghĩa của span. Một giao dịch bị từ chối có thể là thất bại của operation `payment.authorize`, nhưng vẫn là kết quả nghiệp vụ hợp lệ của một request API. Không tự động biến mọi kết quả từ chối hoặc mọi mã HTTP 4xx thành lỗi cho tất cả các span. Với HTTP, hãy tuân theo quy tắc mapping trong Semantic Conventions cho loại span client/server và ý nghĩa response cụ thể.

## 6. Xử lý lỗi trong Spring Boot service

Trong Spring Boot, có thể inject `OpenTelemetry` hoặc `Tracer` dùng chung vào service. Span nghiệp vụ nên bao quanh operation cần theo dõi và ghi exception ở nơi service có đủ ngữ cảnh để xác định operation thất bại.

```java
@Service
class OrderService {
    private final Tracer tracer;
    private final PaymentGateway paymentGateway;

    OrderService(OpenTelemetry openTelemetry, PaymentGateway paymentGateway) {
        this.tracer = openTelemetry.getTracer("com.example.orders");
        this.paymentGateway = paymentGateway;
    }

    OrderResult submit(OrderCommand command) {
        Span span = tracer.spanBuilder("order.submit").startSpan();
        try (Scope scope = span.makeCurrent()) {
            OrderResult result = paymentGateway.submit(command);
            span.setAttribute("order.payment.outcome", result.outcome());
            return result;
        } catch (PaymentGatewayException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR, "Order submission failed at payment gateway");
            throw error;
        } finally {
            span.end();
        }
    }
}
```

Constructor nhận SDK facade do Spring starter hoặc cấu hình ứng dụng cung cấp. Không tạo `SdkTracerProvider` mới trong service. Nếu HTTP client instrumentation đã tạo client span và tự ghi lỗi, span `order.submit` ở đây thể hiện ranh giới nghiệp vụ cấp cao; cần kiểm tra để tránh ghi cùng exception hai lần trên cùng span.

### 6.1. Exception handler ở tầng web

`@ControllerAdvice` hoặc exception handler có thể chuyển exception thành HTTP response. Cần phân biệt span server với span nghiệp vụ:

- Span nghiệp vụ có thể đã được đặt `ERROR` tại nơi operation thất bại.
- Span server phản ánh kết quả xử lý HTTP theo HTTP semantic conventions.
- Việc chuyển exception thành response không tự động làm mọi span liên quan có cùng status.

Không ghi exception lần nữa ở handler nếu exception đã được ghi trên cùng span. Nếu handler tạo một span khác có ý nghĩa riêng, chỉ ghi lỗi trên span đó khi operation do span đại diện thực sự thất bại.

## 7. Exception event và dữ liệu nhạy cảm

Exception message và stack trace có thể chứa đường dẫn nội bộ, SQL, tên tài nguyên, giá trị đầu vào hoặc thông tin xác thực bị đưa nhầm vào message. Vì exception event được export cùng telemetry, hãy xem nó như dữ liệu có thể được lưu trữ và truy vấn ở backend.

Các nguyên tắc an toàn:

1. Không đưa token, mật khẩu, private key, dữ liệu thanh toán hoặc thông tin cá nhân vào exception message.
2. Không tự thêm request body, response body hoặc toàn bộ command vào exception attributes.
3. Dùng mô tả status ngắn, ổn định và không chứa dữ liệu do người dùng cung cấp.
4. Kiểm soát quyền truy cập và thời hạn lưu telemetry có exception stack trace.
5. Nếu cần che dữ liệu, xử lý ở nguồn hoặc qua chính sách xử lý telemetry đã được kiểm soát trước khi export.

Không nên thay thế mọi exception message bằng một chuỗi chung nếu điều đó làm mất khả năng chẩn đoán. Hãy cân bằng giữa thông tin hữu ích và dữ liệu được phép lưu trữ; có thể giữ loại exception và mã lỗi nội bộ an toàn trong khi loại bỏ payload nhạy cảm.

## 8. Quan hệ giữa exception, status và logs

Exception event trên span và log record là hai loại telemetry khác nhau. Log thường ghi lại thông điệp hướng đến vận hành hoặc ứng dụng; exception event bổ sung thông tin exception vào timeline của span. Khi logging integration truyền OpenTelemetry context, log có thể mang `trace_id` và `span_id` để truy ngược trace.

Không cần phát ra nhiều log giống hệt stack trace nếu exception đã được ghi vào span và log ở tầng khác không bổ sung thông tin. Ngược lại, log vẫn hữu ích khi cần thông báo cho người vận hành hoặc ghi lại quyết định xử lý. Chọn một nơi ghi stack trace đầy đủ và dùng correlation để nối các tín hiệu.

| Dữ liệu | Vai trò | Ví dụ |
|---|---|---|
| Exception event | Chi tiết throwable trong span | `exception.type`, `exception.message`, stack trace |
| Span status | Kết quả tổng thể của operation | `ERROR` |
| Log record | Thông điệp/sự kiện cho vận hành | “Payment gateway timeout; retry scheduled” |
| Span event nghiệp vụ | Mốc trong timeline | `payment.retry.scheduled` |

## 9. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Có exception event nhưng span không hiện lỗi | Chỉ gọi `recordException()` mà không đặt status | Gọi thêm `setStatus(StatusCode.ERROR, ...)` khi operation thất bại |
| Span có ERROR nhưng không có exception event | Lỗi được biểu diễn bằng kết quả hoặc timeout, không có throwable | Thêm event/attribute giải thích nguyên nhân nếu cần |
| Exception xuất hiện nhiều lần | Nhiều tầng cùng ghi một throwable hoặc instrumentation đã ghi | Chọn ranh giới chịu trách nhiệm ghi nhận |
| Span thành công nhưng status ERROR | Exception phụ được phục hồi nhưng status vẫn bị đặt lỗi | Đánh giá kết quả cuối của operation; không đặt ERROR cho lỗi đã xử lý thành công |
| Stack trace lộ dữ liệu nhạy cảm | Exception message hoặc payload chứa secret/PII | Lọc dữ liệu ở nguồn và kiểm soát quyền truy cập backend |
| Không thấy exception event | Span không recording, chưa export hoặc span đã kết thúc | Kiểm tra sampler, `isRecording()`, processor và thời điểm ghi exception |

## 10. Quy trình ghi nhận lỗi

Khi instrument một operation có thể thất bại:

1. Xác định span đại diện cho operation và tạo span trước khi chạy công việc.
2. Đặt span thành current trong phạm vi thực thi nếu các instrumentation con cần kế thừa context.
3. Nếu operation ném exception và thất bại, gọi `recordException(error)` và đặt `StatusCode.ERROR` với mô tả ngắn.
4. Nếu exception được phục hồi và operation tổng thể thành công, ghi event phù hợp nếu hữu ích; đánh giá status theo kết quả cuối cùng.
5. Nếu operation thất bại mà không có exception, đặt status `ERROR` và bổ sung event/attribute an toàn để giải thích.
6. Tránh ghi trùng exception đã được instrumentation khác ghi trên cùng span.
7. Đóng `Scope` và gọi `end()` trong mọi nhánh thực thi.
8. Kiểm tra exception event, status và log correlation tại backend bằng request thành công, request thất bại và trường hợp fallback.

## 11. Những điểm cần ghi nhớ

- `recordException()` ghi exception event; nó không tự đặt span status thành `ERROR` và không kết thúc span.
- `setStatus(StatusCode.ERROR, description)` đánh dấu operation thất bại; status không thay thế chi tiết exception.
- `UNSET` là trạng thái mặc định; chỉ đặt `OK` khi cần khẳng định tường minh thành công.
- Đánh giá status theo kết quả cuối của operation, không theo việc có throwable hay không.
- Exception được phục hồi có thể được ghi thành event mà không cần đánh dấu span tổng thể là `ERROR`.
- Lỗi không có exception vẫn có thể cần status `ERROR` và event giải thích.
- Ghi exception ở đúng ranh giới để tránh event trùng lặp với instrumentation và tầng gọi.
- Bảo vệ exception message, stack trace và status description như dữ liệu telemetry có thể lưu trữ lâu dài.
