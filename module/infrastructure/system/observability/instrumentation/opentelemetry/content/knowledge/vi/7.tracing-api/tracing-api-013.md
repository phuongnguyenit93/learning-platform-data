# Quyền sở hữu span khi làm việc cùng đo lường tự động

Khi bật OpenTelemetry Java agent hoặc instrumentation của framework, nhiều span đã được tạo tự động tại các ranh giới kỹ thuật như HTTP server, HTTP client, JDBC và messaging. Mã ứng dụng vẫn có thể bổ sung span cho nghiệp vụ, nhưng cần xác định rõ thành phần nào **tạo span, bổ sung ngữ cảnh và kết thúc span**.

Quyền sở hữu span là quy ước thiết kế trong ứng dụng: thành phần đã tạo span chịu trách nhiệm quản lý vòng đời của span đó. Agent hoặc thư viện instrumentation quản lý span do chúng tạo; mã nghiệp vụ quản lý span do mã nghiệp vụ tự tạo. Mã ứng dụng có thể làm giàu span hiện hành bằng attributes hoặc events, nhưng không được tự kết thúc span do agent đang quản lý.

Phân chia trách nhiệm rõ ràng giúp tránh span trùng lặp, tránh kết thúc span quá sớm và giữ trace phản ánh đúng luồng request xuyên dịch vụ.

## 1. Quyền sở hữu span nghĩa là gì?

OpenTelemetry không có một trường dữ liệu tên là “span owner” trong Span model. Đây là quy ước kỹ thuật để xác định thành phần chịu trách nhiệm với vòng đời của một span.

Một span có các giai đoạn chính:

1. Được tạo bằng `startSpan()`.
2. Có thể được kích hoạt trong Context hiện hành bằng `makeCurrent()`.
3. Được bổ sung attributes, events hoặc status khi thao tác diễn ra.
4. Được kết thúc bằng `end()`.

Thành phần tạo span thường là thành phần phải gọi `end()`. Nếu một instrumentation module tạo span HTTP server, module đó quản lý việc kết thúc span khi request hoàn tất. Controller hoặc service được gọi bên trong request không nên gọi `end()` trên span HTTP server đó.

Bảng trách nhiệm:

| Thành phần | Trách nhiệm thường gặp |
| --- | --- |
| Java agent hoặc framework instrumentation | Tạo và kết thúc span ở ranh giới kỹ thuật mà nó instrument |
| Thư viện instrumentation | Tạo và kết thúc span cho thao tác của thư viện |
| Mã nghiệp vụ | Tạo và kết thúc span mô tả một thao tác nghiệp vụ riêng |
| Mã nghiệp vụ làm giàu span hiện hành | Bổ sung attributes/events phù hợp, không sở hữu vòng đời span hiện hành |
| OpenTelemetry SDK | Nhận span đã kết thúc qua processor và chuyển tiếp đến exporter |

Quy ước này không ngăn mã ứng dụng bổ sung ngữ nghĩa. Nó xác định ai chịu trách nhiệm với lifecycle để nhiều lớp không cùng điều khiển một span.

## 2. Agent thường sở hữu span ở ranh giới kỹ thuật

Với ứng dụng Spring Boot, Java agent có thể tự động instrument các thành phần được hỗ trợ:

| Ranh giới | Span thường do ai tạo? | Ví dụ |
| --- | --- | --- |
| HTTP request đến ứng dụng | Servlet/Spring server instrumentation | `POST /orders` |
| HTTP client gọi dịch vụ khác | HTTP client instrumentation | `POST payment-service` |
| Truy vấn JDBC | JDBC instrumentation | `SELECT inventory` |
| Messaging producer/consumer | Messaging instrumentation | Gửi hoặc nhận message |
| Tác vụ nghiệp vụ | Mã ứng dụng nếu cần | `order.reserve-inventory` |

Agent thường tạo span trước khi gọi vào controller hoặc service và đặt span đó làm Context hiện hành. Khi xử lý request kết thúc, instrumentation đóng Scope và kết thúc span theo lifecycle của nó.

Do đó, nếu agent đã tạo span server cho `POST /orders`, không nên tạo thêm một span thủ công cũng đại diện cho chính HTTP request đó chỉ để đo thời gian controller. Nếu cần mô tả bước nghiệp vụ trong request, hãy tạo span có ý nghĩa riêng như `order.validate` hoặc `order.submit`.

## 3. Phân biệt span hiện hành với span do ứng dụng sở hữu

Khi đang chạy trong request đã được instrument, `Span.current()` thường trả về span hiện hành do agent hoặc framework tạo.

Ứng dụng có thể bổ sung thuộc tính cho span này:

```java
import io.opentelemetry.api.trace.Span;

Span currentSpan = Span.current();

if (currentSpan.getSpanContext().isValid()) {
    currentSpan.setAttribute("order.channel", "mobile");
    currentSpan.addEvent("order.validation.started");
}
```

Trong ví dụ này, mã ứng dụng chỉ làm giàu span hiện hành. Nó không tạo span mới và không kết thúc span. Agent tiếp tục sở hữu vòng đời của span server.

Không làm như sau với span hiện hành do agent quản lý:

```java
Span currentSpan = Span.current();
currentSpan.end(); // Không kết thúc span do instrumentation bên ngoài sở hữu.
```

Gọi `end()` quá sớm có thể làm span server kết thúc trước khi controller hoàn tất. Các instrumentation chạy sau đó có thể không ghi được dữ liệu như mong muốn hoặc trace có thời lượng sai.

Cũng không cần gọi `makeCurrent()` lại cho span đã là current chỉ để thêm attributes. Context đã được thiết lập bởi instrumentation ở ranh giới request.

## 4. Khi nào ứng dụng nên tạo span riêng?

Ứng dụng nên tạo span khi có một thao tác có ý nghĩa quan sát riêng, có ranh giới bắt đầu/kết thúc rõ ràng và cung cấp thông tin mà span kỹ thuật tự động không thể hiện.

Ví dụ trong luồng tạo đơn hàng:

- Kiểm tra quy tắc đặt hàng.
- Giữ hàng trong kho.
- Tính phí vận chuyển.
- Xác nhận thanh toán.
- Ghi nhận đơn hàng.

Agent có thể tạo span cho HTTP, JDBC và lời gọi HTTP ra ngoài. Mã nghiệp vụ có thể tạo span cho `order.reserve-inventory` bao quanh các thao tác kỹ thuật liên quan.

```mermaid
flowchart TD
    A[HTTP server span - agent] --> B[order.submit - application]
    B --> C[order.reserve-inventory - application]
    C --> D[JDBC query span - agent]
    B --> E[payment.authorize - application]
    E --> F[HTTP client span - agent]
```

Span nghiệp vụ giúp trả lời câu hỏi “bước nào trong quy trình đơn hàng chậm hoặc thất bại?”. Span kỹ thuật giúp trả lời câu hỏi “thao tác database hoặc HTTP cụ thể nào gây ra vấn đề?”.

Hai lớp bổ sung cho nhau nếu mỗi span đại diện cho một thao tác khác nhau.

## 5. Ví dụ: làm giàu span HTTP do agent tạo

Giả sử Java agent đã tạo span server cho request đến `OrderController`. Ứng dụng muốn thêm thuộc tính thể hiện loại đơn hàng và kênh bán hàng.

```java
import io.opentelemetry.api.trace.Span;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    public OrderResult submit(CreateOrderCommand command) {
        Span serverSpan = Span.current();

        if (serverSpan.getSpanContext().isValid()) {
            serverSpan.setAttribute("order.type", command.type());
            serverSpan.setAttribute("order.channel", command.channel());
        }

        return process(command);
    }

    private OrderResult process(CreateOrderCommand command) {
        // Xử lý nghiệp vụ.
        return OrderResult.accepted();
    }
}
```

Ở đây, `OrderService` không tạo hoặc kết thúc span server. Nó chỉ bổ sung thuộc tính vào span hiện hành khi span hợp lệ. Khi request hoàn tất, server instrumentation tự đóng span theo lifecycle của request.

Chỉ gắn những thuộc tính thực sự cần thiết. Không đưa payload đầy đủ, access token, email hoặc thông tin thanh toán nhạy cảm vào span. Với thuộc tính có cardinality cao như order ID, cần cân nhắc mục đích điều tra, chính sách dữ liệu và chi phí backend.

## 6. Ví dụ: ứng dụng sở hữu span nghiệp vụ

Nếu cần một span riêng cho thao tác giữ hàng, ứng dụng tạo span, kích hoạt nó và tự kết thúc.

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import org.springframework.stereotype.Service;

@Service
public class InventoryService {
    private final Tracer tracer;
    private final InventoryRepository repository;

    public InventoryService(
            OpenTelemetry openTelemetry,
            InventoryRepository repository) {
        this.tracer = openTelemetry.getTracer(
            "com.example.inventory",
            "1.0.0"
        );
        this.repository = repository;
    }

    public Reservation reserve(String sku, int quantity) {
        Span span = tracer.spanBuilder("inventory.reserve")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("inventory.sku", sku);
            span.setAttribute("inventory.quantity", quantity);

            Reservation reservation = repository.reserve(sku, quantity);
            span.setAttribute("inventory.result", "success");
            return reservation;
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

Trong ví dụ này:

- Ứng dụng tạo span `inventory.reserve`, vì đây là span nghiệp vụ do ứng dụng định nghĩa.
- `makeCurrent()` kích hoạt span để các thao tác bên trong có thể kế thừa Context.
- JDBC instrumentation có thể tạo span con khi `repository.reserve(...)` thực hiện truy vấn.
- Scope được đóng tự động khi khối try kết thúc.
- Ứng dụng gọi `span.end()` trong `finally` vì ứng dụng sở hữu span này.

Ví dụ giả định `OpenTelemetry` được inject từ runtime đã cấu hình. Nếu agent hoặc starter đang quản lý SDK, hãy dùng instance tương ứng thay vì tự tạo một SDK độc lập.

## 7. Tránh tạo span trùng với instrumentation tự động

Span trùng xuất hiện khi nhiều lớp cùng instrument một thao tác với cùng ý nghĩa. Ví dụ, Java agent đã tạo span cho HTTP client nhưng mã ứng dụng lại tạo thêm một span có tên và phạm vi gần như giống hệt quanh đúng lời gọi đó.

Một số trường hợp:

| Span do agent tạo | Span thủ công dễ bị trùng | Cách thiết kế tốt hơn |
| --- | --- | --- |
| HTTP server span | Span `controller.handle-request` chỉ đo cùng request | Làm giàu server span hoặc tạo span nghiệp vụ riêng |
| HTTP client span | Span `http.call-payment` chỉ lặp lại thời gian client call | Dùng span client tự động; tạo span nghiệp vụ bao quanh quy trình thanh toán nếu cần |
| JDBC span | Span `database.query` lặp lại đúng một câu SQL | Dùng span JDBC; tạo span nghiệp vụ cho bước đọc/ghi dữ liệu có ý nghĩa |
| Kafka producer span | Span thủ công chỉ bao quanh lệnh gửi message | Dùng span producer tự động; tạo span cho nghiệp vụ phát sự kiện nếu khác phạm vi |

Không phải cứ có hai span lồng nhau là trùng. Span cha có thể đại diện cho một thao tác nghiệp vụ rộng, còn span con đại diện cho thao tác kỹ thuật. Trùng xảy ra khi chúng mô tả cùng một đơn vị công việc và không bổ sung thông tin phân tích.

Nếu cần thay đổi cách instrument một thư viện, có thể cấu hình tắt đúng instrumentation module trong Java agent. Hãy làm điều đó sau khi xác nhận span nào đang trùng và kiểm tra tên property theo phiên bản agent. Không tắt toàn bộ agent chỉ để loại bỏ một integration.

## 8. Quyền sở hữu và SpanKind

SpanKind mô tả vai trò của thao tác trong giao tiếp, không phải ai sở hữu span.

| SpanKind | Ý nghĩa thường gặp | Ví dụ |
| --- | --- | --- |
| `INTERNAL` | Thao tác nội bộ trong tiến trình | `order.validate` |
| `SERVER` | Nhận một request từ bên ngoài | HTTP server |
| `CLIENT` | Gọi một hệ thống bên ngoài | HTTP client, database client |
| `PRODUCER` | Phát message | Gửi message vào broker |
| `CONSUMER` | Nhận hoặc xử lý message | Message listener |

Một span do ứng dụng tạo vẫn có thể có SpanKind phù hợp với vai trò của nó. Tuy nhiên, nếu agent đã instrument HTTP client hoặc producer, mã ứng dụng không nên tạo một span cùng vai trò chỉ để lặp lại thao tác. Hãy để instrumentation chuyên biệt quản lý span kỹ thuật và dùng span nghiệp vụ cho quy trình rộng hơn.

## 9. Exception và trạng thái span theo đúng owner

Thành phần sở hữu span chịu trách nhiệm phản ánh kết quả của thao tác mà span đại diện. Nếu ứng dụng sở hữu span nghiệp vụ và thao tác thất bại, ứng dụng có thể ghi exception và đặt status lỗi trước khi kết thúc span.

```java
Span span = tracer.spanBuilder("payment.authorize").startSpan();

try (Scope scope = span.makeCurrent()) {
    paymentGateway.authorize(payment);
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
```

Nếu span do agent tạo, agent thường chịu trách nhiệm ghi nhận lỗi ở ranh giới mà nó instrument. Mã nghiệp vụ có thể bổ sung thông tin nghiệp vụ cần thiết vào span hiện hành, nhưng tránh ghi cùng exception nhiều lần nếu instrumentation đã ghi nó.

Không đặt status `OK` chỉ vì một đoạn mã con hoàn tất. Status của span cần phản ánh kết quả của toàn thao tác mà span đại diện. Theo mô hình OpenTelemetry, trạng thái mặc định `UNSET` thường đủ khi không có lỗi cần biểu thị.

## 10. Scope và span owner

`Scope` quản lý Context hiện hành; nó không chuyển quyền sở hữu span. Mở Scope cho một span không có nghĩa là thành phần đang mở Scope được quyền kết thúc span đó.

Ví dụ, mã ứng dụng có thể lấy span hiện hành do agent tạo và dùng nó làm parent context. Nếu cần tạo span nghiệp vụ con, ứng dụng chỉ sở hữu span con:

```java
Span requestSpan = Span.current(); // Span server do agent quản lý.

Span businessSpan = tracer.spanBuilder("order.validate").startSpan();

try (Scope scope = businessSpan.makeCurrent()) {
    validateOrder();
} finally {
    businessSpan.end();
}

// Không gọi requestSpan.end(); agent quản lý lifecycle của nó.
```

Khi Scope của span con đóng, Context của span cha được khôi phục. Agent tiếp tục xử lý request và kết thúc span server khi request hoàn tất.

## 11. Quyền sở hữu trong tác vụ bất đồng bộ

Khi chuyển công việc sang executor hoặc callback, cần tách hai vấn đề:

- Context nào được truyền sang tác vụ?
- Thành phần nào tạo và kết thúc span đại diện cho tác vụ?

Nếu ứng dụng tạo span cho tác vụ bất đồng bộ, ứng dụng chịu trách nhiệm với lifecycle của span đó. Context cần được capture tại thời điểm phù hợp và truyền sang thread worker.

```java
Span taskSpan = tracer.spanBuilder("inventory.async-check").startSpan();
Context taskContext = Context.current().with(taskSpan);

executor.execute(() -> {
    try (Scope scope = taskContext.makeCurrent()) {
        inventoryRepository.checkAvailability();
    } catch (RuntimeException error) {
        taskSpan.recordException(error);
        taskSpan.setStatus(StatusCode.ERROR);
        throw error;
    } finally {
        taskSpan.end();
    }
});
```

Trong ví dụ này, ứng dụng tạo `taskSpan` và Runnable chịu trách nhiệm kết thúc nó sau khi công việc hoàn tất. `taskContext.makeCurrent()` kích hoạt Context đã capture trên worker; Scope được đóng trước khi `taskSpan.end()` chạy. Trong mã production, cần xử lý cả trường hợp executor từ chối tác vụ để span đã tạo không bị bỏ quên. Với framework đã có instrumentation hoặc context propagation integration, nên dùng cơ chế được hỗ trợ để tránh truyền Context lặp.

Không kết thúc span cha do agent sở hữu khi tác vụ con vẫn còn chạy nếu span cha được kỳ vọng bao trùm công việc đó. Nếu tác vụ độc lập hoặc có vòng đời dài hơn request, hãy cân nhắc tạo trace riêng hoặc dùng Span Link để biểu diễn quan hệ thay vì kéo dài request span không hợp lý.

## 12. Ai sở hữu span khi dùng Spring Boot?

Trong Spring Boot, cần xác định rõ ranh giới:

| Vị trí | Quyền sở hữu thường gặp | Hành động của mã ứng dụng |
| --- | --- | --- |
| Servlet/WebFlux server request | Agent/starter instrumentation | Có thể làm giàu span hiện hành |
| Controller | Thường nằm bên trong server span | Không tạo span trùng cho cùng HTTP request |
| Service nghiệp vụ | Mã ứng dụng nếu cần span nghiệp vụ | Tạo, kích hoạt và kết thúc span riêng |
| Repository/JDBC | JDBC instrumentation | Không lặp span cho cùng truy vấn |
| HTTP client | Client instrumentation | Không lặp span kỹ thuật |
| Message listener | Messaging instrumentation hoặc framework integration | Bổ sung nghiệp vụ hoặc tạo span riêng nếu ranh giới chưa được instrument |

Nếu dùng starter hoặc SDK tự quản lý thay cho Java agent, hãy xác minh instrumentation nào thực sự được bật. Không giả định mọi request đều có span server hiện hành. Có thể kiểm tra `Span.current().getSpanContext().isValid()` trước khi bổ sung thuộc tính.

## 13. Những dấu hiệu ownership bị sai

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| HTTP span kết thúc trước khi response hoàn tất | Mã ứng dụng gọi `end()` trên span do agent tạo | Chỉ kết thúc span do mã ứng dụng tạo |
| Có hai span cùng đo một lời gọi HTTP | Agent và mã thủ công cùng instrument client call | Giữ span client tự động, dùng span nghiệp vụ có phạm vi khác |
| Span nghiệp vụ không có parent | Tạo span ngoài Context của request hoặc Context bị mất | Tạo span trong đúng Context, kiểm tra propagation |
| Span con bị thiếu attributes | Gắn thuộc tính vào span cha hoặc span đã kết thúc | Xác định span cần mô tả và bổ sung trong lifecycle phù hợp |
| Trace có nhiều span rất nhỏ nhưng ít ý nghĩa | Tạo span cho từng hàm hoặc thao tác quá vụn | Chỉ instrument ranh giới có giá trị chẩn đoán |
| Span lỗi bị ghi exception nhiều lần | Nhiều lớp cùng record một exception | Xác định một owner ghi nhận lỗi cho từng span |
| Span async kết thúc trước khi task xong | Lifecycle không gắn với thời gian thực thi task | Kết thúc span trong worker sau khi task hoàn tất |

Khi điều tra, hãy xem tên span, SpanKind, parent-child, instrumentation scope và attributes để xác định span được tạo bởi agent, thư viện hay mã ứng dụng. Không nên chỉ dựa vào tên span vì tên có thể được tùy chỉnh.

## 14. Quy trình thiết kế ownership trước khi instrument

Trước khi thêm custom span vào một luồng đã bật Java agent:

1. Gửi một request mẫu và xem trace hiện tại.
2. Liệt kê các span tự động được tạo ở HTTP, database, messaging và client call.
3. Xác định bước nghiệp vụ nào chưa được biểu diễn.
4. Chọn ranh giới span nghiệp vụ có ý nghĩa và tên ổn định.
5. Ghi rõ thành phần tạo và kết thúc span đó.
6. Chỉ bổ sung attributes vào span hiện hành khi dữ liệu thuộc đúng thao tác.
7. Kiểm tra span cha-con và Scope khi có exception hoặc tác vụ bất đồng bộ.
8. So sánh trace trước/sau để xác nhận không có span trùng.

Quy trình này giúp quyết định dựa trên trace thực tế của ứng dụng và phạm vi instrumentation đang bật.

## 15. Checklist quyền sở hữu span

- [ ] Mỗi span có một thành phần chịu trách nhiệm tạo và kết thúc.
- [ ] Không gọi `end()` trên span hiện hành do agent hoặc framework sở hữu.
- [ ] Có thể làm giàu span hiện hành bằng attributes/events mà không thay đổi lifecycle.
- [ ] Span nghiệp vụ đại diện cho thao tác khác với span kỹ thuật tự động.
- [ ] Span được kích hoạt bằng `makeCurrent()` trong đúng vùng xử lý.
- [ ] Scope luôn đóng bằng try-with-resources.
- [ ] Span do ứng dụng tạo được kết thúc trong `finally`.
- [ ] Exception được ghi nhận ở đúng span owner, tránh duplicate.
- [ ] Context được truyền đúng qua executor và callback.
- [ ] Parent span có vòng đời phù hợp với công việc con.
- [ ] SpanKind phản ánh vai trò của thao tác, không dùng để suy ra owner.
- [ ] Trace sau thay đổi không có span trùng hoặc span kết thúc quá sớm.

Trong ứng dụng Java/Spring Boot, Java agent và instrumentation của framework nên quản lý các span ở ranh giới kỹ thuật mà chúng hỗ trợ. Mã ứng dụng tập trung bổ sung ngữ nghĩa nghiệp vụ và sở hữu vòng đời của các span nghiệp vụ do mình tạo. Khi mỗi span có một owner rõ ràng, trace vừa giữ được chi tiết kỹ thuật tự động vừa thể hiện được quy trình nghiệp vụ mà không bị trùng lặp hoặc sai thời lượng.
