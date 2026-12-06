# Kết thúc span trong nhánh thành công hoặc thất bại

Trong OpenTelemetry, một span mô tả một thao tác có thời điểm bắt đầu và kết thúc. Sau khi gọi startSpan(), ứng dụng phải kết thúc span khi thao tác được xem là hoàn tất, bất kể thao tác trả về kết quả thành công, ném exception hay bị hủy. Nếu quên gọi end(), dữ liệu span có thể không được xuất, thời lượng không chính xác hoặc trace xuất hiện như thể một thao tác vẫn đang chạy.

Trong ứng dụng Java/Spring Boot, cách an toàn và dễ kiểm tra nhất là đặt span.end() trong khối finally. Nếu span được kích hoạt làm Context hiện tại, hãy để Scope đóng trước khi kết thúc span. Khi thao tác thất bại, cần ghi nhận exception và đặt trạng thái lỗi phù hợp trước khi end(). Bài này trình bày vòng đời span ở các nhánh thành công, thất bại, retry và bất đồng bộ, đồng thời phân biệt rõ recordException(), setStatus() và end().

## Vòng đời cơ bản của một span

Một span thủ công thường đi qua các bước:

1. Tạo SpanBuilder từ Tracer.
2. Gọi startSpan() để bắt đầu đo thời gian thao tác.
3. Nếu các lời gọi bên trong cần kế thừa Context, gọi makeCurrent() và giữ Scope trong đúng phạm vi.
4. Ghi attributes, events hoặc exception khi có thông tin cần thiết.
5. Gọi end() khi thao tác thực sự hoàn tất.

~~~mermaid
flowchart TD
    A["Tạo SpanBuilder"] --> B["startSpan()"]
    B --> C["makeCurrent() nếu cần"]
    C --> D["Thực hiện thao tác"]
    D --> E{"Kết quả"}
    E -->|"Thành công"| F["Đóng Scope"]
    E -->|"Thất bại"| G["recordException() và setStatus(ERROR)"]
    G --> F
    F --> H["span.end() trong finally"]
    H --> I["Span hoàn tất"]
~~~

startSpan() và makeCurrent() có nhiệm vụ khác nhau. startSpan() tạo span và bắt đầu thời gian đo; nó không tự động đặt span vào Context hiện tại. makeCurrent() kích hoạt span trong Context và trả về Scope để khôi phục Context trước đó khi Scope đóng. end() đánh dấu span đã hoàn tất và chốt thời điểm kết thúc.

Không phải mọi span đều cần makeCurrent(). Nếu chỉ ghi một sự kiện độc lập và không cần các lời gọi con kế thừa Context, có thể tạo span, thực hiện thao tác rồi kết thúc span. Nhưng với xử lý nghiệp vụ thường gọi database, HTTP client hoặc tạo span con, kích hoạt span trong Scope giúp instrumentation bên dưới nối đúng trace.

## Kết thúc span bằng finally

Ví dụ cơ bản dưới đây bảo đảm span được kết thúc dù phương thức trả về bình thường hay ném exception:

~~~java
public OrderResult processOrder(Order order) throws Exception {
    Span span = tracer.spanBuilder("process-order").startSpan();

    try (Scope scope = span.makeCurrent()) {
        return orderService.process(order);
    } catch (Exception error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR, "Order processing failed");
        throw error;
    } finally {
        span.end();
    }
}
~~~

Java đóng tài nguyên trong try-with-resources trước khi đi vào catch hoặc finally. Vì vậy, Scope được đóng và Context trước đó được khôi phục trước khi span.end() chạy. Nếu có exception, catch ghi nhận lỗi rồi ném lại exception để tầng gọi xử lý; finally vẫn được thực hiện.

Đặt end() trong finally giúp tránh phải gọi nó ở từng nhánh return, catch hoặc if. Nếu gọi end() riêng trong nhánh thành công và nhánh lỗi, một nhánh mới được thêm vào sau này rất dễ quên kết thúc span hoặc vô tình gọi kết thúc nhiều lần.

Khi phương thức có nhiều điểm thoát, nguyên tắc vẫn giữ nguyên:

~~~java
Span span = tracer.spanBuilder("validate-payment").startSpan();
try (Scope scope = span.makeCurrent()) {
    if (payment == null) {
        return ValidationResult.invalid("missing payment");
    }
    if (!payment.isSupported()) {
        return ValidationResult.invalid("unsupported payment");
    }
    return ValidationResult.valid();
} finally {
    span.end();
}
~~~

Trong ví dụ này, cả hai nhánh return đều đi qua finally. Nếu kết quả invalid là một kết quả nghiệp vụ dự kiến, không nhất thiết phải đặt span status thành ERROR; cần phân biệt kết quả nghiệp vụ hợp lệ với lỗi kỹ thuật khiến thao tác không hoàn thành.

## Phân biệt recordException(), setStatus() và end()

Ba thao tác này bổ sung cho nhau, không thay thế lẫn nhau:

| API | Tác dụng | Điều không tự thực hiện |
|---|---|---|
| recordException(error) | Ghi một exception event lên span, thường gồm loại exception, thông điệp và stack trace theo quy ước | Không tự động đặt span status thành ERROR; không kết thúc span |
| setStatus(StatusCode.ERROR, description) | Đánh dấu thao tác được biểu diễn bởi span đã thất bại | Không tự ghi exception event; không kết thúc span |
| end() | Đánh dấu span đã hoàn tất và chốt thời điểm kết thúc | Không tự suy ra nguyên nhân thất bại; không tự ghi exception |

Vì vậy, khi exception thể hiện một lỗi thực sự của thao tác, thường cần cả recordException() và setStatus(ERROR), rồi kết thúc span trong finally.

~~~java
try {
    chargeCard();
} catch (PaymentGatewayException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR, "Payment gateway call failed");
    throw error;
} finally {
    span.end();
}
~~~

Không cần gọi setStatus(StatusCode.OK) cho mọi nhánh thành công. Trạng thái mặc định UNSET thường phù hợp khi không có lỗi cần đánh dấu. Chỉ đặt OK khi ứng dụng có lý do rõ ràng để khẳng định kết quả thành công theo hợp đồng của span. Khi span đã mang status ERROR, không nên ghi đè thành OK ở một tầng ngoài chỉ vì exception đã được bắt.

recordException() thường ghi dữ liệu chi tiết vào event có tên exception. Cần lưu ý exception message và stack trace có thể chứa thông tin nhạy cảm, đường dẫn nội bộ hoặc dữ liệu request. Hãy áp dụng chính sách lọc và bảo vệ dữ liệu phù hợp trước khi xuất telemetry.

## Phân biệt lỗi kỹ thuật và kết quả nghiệp vụ

Không phải mọi nhánh không thành công theo góc nhìn người dùng đều là lỗi của span:

- Một yêu cầu bị từ chối do dữ liệu đầu vào không hợp lệ có thể là kết quả nghiệp vụ dự kiến.
- Một giao dịch bị từ chối do quy tắc hạn mức có thể được biểu diễn bằng attribute hoặc event nghiệp vụ, tùy semantic convention của hệ thống.
- Timeout khi gọi payment gateway, lỗi kết nối database hoặc exception ngoài dự kiến thường là lỗi kỹ thuật của thao tác và có thể cần status ERROR.
- Một lần thử thất bại nhưng retry sau đó thành công có thể khiến span của lần thử mang ERROR, trong khi span tổng thể của nghiệp vụ vẫn hoàn tất thành công.

Việc đánh dấu status cần dựa trên ý nghĩa của thao tác được span mô tả và Semantic Conventions áp dụng cho loại span đó. Đừng đặt ERROR chỉ vì một giá trị HTTP nằm ngoài 2xx nếu instrumentation hoặc quy ước của giao thức định nghĩa rõ cách đánh giá khác; cũng đừng bỏ qua lỗi kỹ thuật chỉ vì ứng dụng đã chuyển nó thành một response có thể xử lý.

## Xử lý exception mà không làm mất lỗi gốc

Nếu tầng hiện tại chỉ bổ sung telemetry rồi ném lại exception, hãy dùng throw error để giữ nguyên lỗi gốc:

~~~java
Span span = tracer.spanBuilder("load-customer").startSpan();
try (Scope scope = span.makeCurrent()) {
    return customerRepository.load(customerId);
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR, "Customer lookup failed");
    throw error;
} finally {
    span.end();
}
~~~

Tránh bắt exception rồi chỉ ghi log mà không truyền kết quả lỗi đến tầng gọi nếu hợp đồng phương thức yêu cầu exception được lan truyền. Nếu ứng dụng có thể phục hồi, hãy thể hiện rõ kết quả phục hồi. Có thể ghi event cho lần thử lỗi, nhưng span bao quanh toàn bộ thao tác chỉ nên mang ERROR nếu thao tác tổng thể thực sự thất bại.

Với checked exception, khai báo throws phù hợp hoặc chuyển đổi sang exception miền nghiệp vụ theo quy tắc của ứng dụng. Với Error của JVM, finally vẫn chạy trong luồng xử lý Java thông thường, nên span được kết thúc; không nên bắt mọi Throwable chỉ để ghi telemetry nếu việc bắt đó làm thay đổi chính sách xử lý lỗi nghiêm trọng của ứng dụng.

## Retry: span của lần thử và span tổng thể

Khi một thao tác có retry, nên phân biệt span bao quanh toàn bộ nghiệp vụ với span của từng lần gọi bên ngoài. Ví dụ, thanh toán có thể thử lại khi gateway tạm thời không phản hồi:

~~~java
Span operation = tracer.spanBuilder("authorize-payment").startSpan();
try (Scope operationScope = operation.makeCurrent()) {
    for (int attempt = 1; attempt <= 3; attempt++) {
        Span attemptSpan = tracer.spanBuilder("payment-attempt").startSpan();
        try (Scope attemptScope = attemptSpan.makeCurrent()) {
            return paymentGateway.authorize();
        } catch (TransientGatewayException error) {
            attemptSpan.recordException(error);
            attemptSpan.setStatus(StatusCode.ERROR, "Payment attempt failed");
            if (attempt == 3) {
                operation.recordException(error);
                operation.setStatus(StatusCode.ERROR, "All payment attempts failed");
                throw error;
            }
        } catch (RuntimeException error) {
            operation.recordException(error);
            operation.setStatus(StatusCode.ERROR, "Payment operation failed");
            throw error;
        } finally {
            attemptSpan.end();
        }
    }
    throw new IllegalStateException("Unreachable retry state");
} finally {
    operation.end();
}
~~~

Mỗi attempt span kết thúc trong finally, kể cả khi lần thử thất bại. Span operation chỉ mang ERROR khi hết số lần thử và nghiệp vụ thanh toán thực sự thất bại. Nếu một lần thử sau thành công, operation span kết thúc bình thường trong khi các attempt trước vẫn cho thấy lỗi đã được phục hồi.

Trong ứng dụng thực tế, cần bổ sung backoff, phân loại lỗi có thể retry, giới hạn thời gian và chính sách idempotency. Không retry mọi exception vì có thể tạo giao dịch trùng hoặc làm tăng tải hệ thống.

## Kết thúc span trong xử lý bất đồng bộ

Với CompletionStage hoặc CompletableFuture, phương thức khởi tạo tác vụ có thể trả về trước khi công việc hoàn tất. Nếu gọi end() ngay sau khi nhận được future, span sẽ kết thúc quá sớm và không bao phủ thời gian thực thi thực tế.

Hãy giữ span mở cho đến khi callback hoàn tất, đồng thời khôi phục Context trong callback:

~~~java
public CompletionStage<PaymentResult> authorizeAsync() {
    Span span = tracer.spanBuilder("authorize-payment").startSpan();
    Context parentContext = Context.current();
    Context spanContext = span.storeInContext(parentContext);

    CompletionStage<PaymentResult> stage;
    try (Scope scope = span.makeCurrent()) {
        stage = paymentClient.authorizeAsync();
    } catch (RuntimeException | Error error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR, "Could not start payment request");
        span.end();
        throw error;
    }

    return stage.whenComplete((result, failure) -> {
        try (Scope scope = spanContext.makeCurrent()) {
            if (failure != null) {
                Throwable cause = failure instanceof CompletionException
                    && failure.getCause() != null
                    ? failure.getCause()
                    : failure;
                span.recordException(cause);
                span.setStatus(StatusCode.ERROR, "Payment request failed");
            }
        } finally {
            span.end();
        }
    });
}
~~~

Đoạn mã minh họa một tác vụ trả về CompletionStage; các import và kiểu PaymentResult phụ thuộc ứng dụng. Scope đầu tiên kích hoạt span trong lúc khởi tạo lời gọi async để instrumentation của client có thể capture Context. spanContext được giữ lại để callback kích hoạt lại đúng Context khi callback chạy trên thread khác. finally trong callback bảo đảm span kết thúc khi stage hoàn tất, dù callback nhận kết quả hay exception.

Nếu lời gọi authorizeAsync() ném exception đồng bộ trước khi trả về stage, nhánh catch ghi lỗi và kết thúc span ngay. Với stage bị hủy, callback có thể nhận CancellationException; hãy quyết định status theo ý nghĩa của việc hủy trong nghiệp vụ. Hủy do người gọi chủ động có thể là kết quả điều khiển dự kiến, trong khi hủy do timeout hoặc lỗi hệ thống có thể là thất bại cần đánh dấu ERROR.

Không giữ Scope mở xuyên suốt thời gian chờ future hoàn tất. Scope là phạm vi kích hoạt Context trên luồng hiện tại; đóng nó ngay sau khi đăng ký callback, rồi kích hoạt lại Context bên trong callback. Điều này tránh rò Context sang công việc khác trong thread pool.

## Kết thúc span lồng nhau đúng thứ tự

Trong cây spans, span con thường kết thúc trước span cha vì thao tác con nằm trong thời gian thực hiện thao tác cha. Dùng try-with-resources cho Scope và finally riêng cho từng span:

~~~java
Span parent = tracer.spanBuilder("create-order").startSpan();
try (Scope parentScope = parent.makeCurrent()) {
    Span child = tracer.spanBuilder("reserve-stock").startSpan();
    try (Scope childScope = child.makeCurrent()) {
        inventoryService.reserve();
    } catch (RuntimeException error) {
        child.recordException(error);
        child.setStatus(StatusCode.ERROR, "Stock reservation failed");
        throw error;
    } finally {
        child.end();
    }
} catch (RuntimeException error) {
    parent.recordException(error);
    parent.setStatus(StatusCode.ERROR, "Order creation failed");
    throw error;
} finally {
    parent.end();
}
~~~

Nếu span con thất bại và exception được ném lên, cả child và parent đều kết thúc. Child ghi nhận lỗi ở thao tác reserve; parent ghi nhận lỗi ở toàn bộ thao tác tạo đơn. Nếu parent bắt lỗi và phục hồi thành công, parent có thể không cần status ERROR, nhưng child vẫn giữ dấu vết thất bại của lần thao tác con.

## Không kết thúc span quá sớm hoặc quá muộn

Một số lỗi vòng đời thường gặp:

- Gọi end() ngay sau startSpan() trước khi thao tác nghiệp vụ chạy xong.
- Chỉ gọi end() ở nhánh thành công, quên nhánh exception hoặc return sớm.
- Gọi end() trong cả catch và finally, làm mã khó kiểm soát vòng đời.
- Đóng Scope nhưng quên end(), khiến Context được khôi phục nhưng span vẫn chưa hoàn tất.
- Gọi end() trước khi callback bất đồng bộ hoàn tất.
- Giữ Scope mở qua thời gian chờ hoặc chuyển sang thread khác.
- Ghi exception sau khi span đã kết thúc.

Span nên được kết thúc ở ranh giới của thao tác mà nó mô tả. Nếu span đại diện cho toàn bộ request, kết thúc khi xử lý request hoàn tất. Nếu span đại diện cho một lần gọi database, kết thúc ngay khi lời gọi database hoàn tất, không kéo dài đến hết request.

## Kiểm thử các nhánh thành công và thất bại

Một bài kiểm thử vòng đời span nên xác minh ít nhất:

| Tình huống | Kỳ vọng |
|---|---|
| Thao tác thành công | Span có thời điểm bắt đầu/kết thúc hợp lệ; không có exception event do lỗi |
| Thao tác ném exception | Span vẫn được end; exception event được ghi; status là ERROR nếu lỗi làm thao tác thất bại |
| Nhiều nhánh return | Tất cả nhánh đều đi qua finally và span kết thúc |
| Lỗi được phục hồi | Span attempt ghi nhận lỗi; span tổng thể phản ánh kết quả cuối |
| Future hoàn tất thành công | Span chỉ kết thúc sau khi callback hoàn tất |
| Future hoàn tất thất bại | Span ghi nhận nguyên nhân và kết thúc trong callback |
| Future bị hủy | Span kết thúc và status phản ánh chính sách cancellation của ứng dụng |
| Span lồng nhau | Span con kết thúc trước span cha; Context được khôi phục đúng thứ tự |

Có thể dùng InMemorySpanExporter cùng SDK test để lấy SpanData và kiểm tra tên span, thời điểm bắt đầu/kết thúc, status, events và parent span ID. Với kiểm thử exception, không chỉ xác nhận exception được ném ra; hãy kiểm tra span vẫn xuất hiện trong exporter sau khi end() và chứa event/status mong đợi. Với kiểm thử async, hoàn tất future bằng cả kết quả và exception để xác nhận callback luôn kết thúc span.

## Checklist triển khai trong Java/Spring Boot

- Mỗi span thủ công đã gọi startSpan() đều có một vị trí kết thúc rõ ràng.
- span.end() nằm trong finally hoặc callback hoàn tất tương ứng.
- Scope được đóng bằng try-with-resources và đóng trước khi span kết thúc.
- Khi lỗi kỹ thuật làm thao tác thất bại, ghi recordException() và đặt status ERROR phù hợp.
- Không đánh dấu ERROR cho mọi kết quả nghiệp vụ dự kiến.
- Không đặt OK một cách máy móc sau khi tầng trong đã ghi ERROR.
- Span attempt và span tổng thể phản ánh đúng kết quả retry.
- Span bất đồng bộ chỉ kết thúc khi tác vụ thật sự hoàn tất hoặc bị hủy.
- Callback async kích hoạt lại Context phù hợp và không giữ Scope qua thread.
- Exception event không làm lộ thông tin nhạy cảm trong message hoặc stack trace.
- Kiểm thử cả nhánh success, exception, cancellation, retry và early return.
- Không tạo span thủ công trùng với span đã được Java Agent hoặc Spring Boot instrumentation tự động tạo.

finally là điểm kết thúc đáng tin cậy cho span đồng bộ vì nó chạy sau cả nhánh trả về và nhánh exception. Với tác vụ bất đồng bộ, điểm kết thúc phải nằm trong callback báo hiệu công việc hoàn tất. Hãy dùng recordException() để ghi nguyên nhân, setStatus(ERROR) để biểu diễn thất bại của thao tác và end() để chốt vòng đời span. Khi ba trách nhiệm này được đặt đúng chỗ, traces phản ánh thời lượng và kết quả xử lý chính xác hơn, kể cả khi ứng dụng có nhiều nhánh lỗi, retry hoặc callback.
