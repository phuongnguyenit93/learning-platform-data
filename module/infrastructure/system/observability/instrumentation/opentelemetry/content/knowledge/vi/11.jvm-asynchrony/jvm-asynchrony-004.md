# Callback và quyền kết thúc span khi công việc hoàn tất

Trong Java, một thao tác bất đồng bộ thường trả quyền điều khiển về cho luồng gọi trước khi công việc thực sự hoàn tất. Ví dụ, controller gửi yêu cầu đến dịch vụ thanh toán, đăng ký callback rồi tiếp tục xử lý request khác. Nếu span được kết thúc ngay khi phương thức đăng ký callback trả về, trace sẽ ghi nhận thao tác đã xong dù kết quả thanh toán vẫn chưa có.

Với OpenTelemetry, span phải bao phủ đúng khoảng thời gian của công việc mà nó đại diện. Khi công việc hoàn tất bằng callback, chính nhánh callback báo kết quả cuối cùng thường là nơi có đủ thông tin để kết thúc span. Điều này đòi hỏi ứng dụng quản lý rõ **ai sở hữu span**, **ngữ cảnh nào phải được khôi phục trong callback**, và **những nhánh thành công, lỗi, timeout hoặc hủy nào có trách nhiệm kết thúc span**.

Bài học này tập trung vào vòng đời span trong callback và các API bất đồng bộ trên JVM, đặc biệt là Java callback, CompletableFuture và các tác vụ chạy trên executor trong ứng dụng Spring Boot.

## 1. Vì sao thời điểm kết thúc span quan trọng?

Span có thời điểm bắt đầu và thời điểm kết thúc. Thời lượng được tính từ hai mốc này. Nếu kết thúc span quá sớm, trace thể hiện thời gian xử lý ngắn hơn thực tế và các thao tác con có thể xuất hiện ngoài khoảng thời gian của span cha. Nếu kết thúc quá muộn, trace giữ span mở lâu hơn công việc thực tế, làm sai lệch phân tích latency và tiêu tốn tài nguyên.

Xét một thao tác gọi dịch vụ vận chuyển:

~~~text
Controller
   |
   v
Tạo span: shipment.request
   |
   v
Gửi yêu cầu bất đồng bộ
   |
   +---- Phương thức gửi trả về ngay
   |
   v
Controller tiếp tục xử lý
   |
   |             ... chờ mạng ...
   |
   v
Callback nhận kết quả
   |
   +---- Thành công: xử lý kết quả
   |
   +---- Thất bại: ghi nhận lỗi
   |
   v
Kết thúc span shipment.request
~~~

Span shipment.request đại diện cho toàn bộ thao tác gửi yêu cầu và nhận kết quả. Vì vậy, nó phải còn mở trong thời gian chờ callback và chỉ kết thúc khi đã có kết quả cuối cùng hoặc một điều kiện kết thúc thay thế như timeout hay cancellation.

### 1.1. Đăng ký callback không có nghĩa là công việc đã hoàn tất

Một API bất đồng bộ có thể trả về ngay sau khi đã xếp công việc vào hàng đợi hoặc gửi request ra mạng. Thời điểm phương thức trả về chỉ cho biết việc đăng ký đã hoàn tất, không cho biết thao tác nghiệp vụ đã kết thúc.

Mẫu sai thường gặp:

~~~java
Span span = tracer.spanBuilder("shipment.request").startSpan();

try {
    shipmentClient.sendAsync(request, callback);
} finally {
    span.end();
}
~~~

Trong ví dụ này, span kết thúc ngay sau khi sendAsync trả về. Callback có thể được gọi sau đó nhiều mili giây hoặc nhiều giây. Trace vì thế không bao phủ thời gian chờ và xử lý kết quả.

Mẫu đúng là giữ quyền sở hữu span cho đến khi có nhánh kết thúc rõ ràng:

~~~java
Span span = tracer.spanBuilder("shipment.request").startSpan();

try {
    shipmentClient.sendAsync(request, result -> {
        try {
            processResult(result);
        } finally {
            span.end();
        }
    });
} catch (RuntimeException registrationError) {
    span.recordException(registrationError);
    span.setStatus(StatusCode.ERROR, "Could not schedule shipment request");
    span.end();
    throw registrationError;
}
~~~

Đây là phác thảo để làm rõ thời điểm kết thúc. Trong ứng dụng thực tế, callback còn cần khôi phục Context, xử lý cả kết quả lỗi và bảo đảm span chỉ kết thúc một lần nếu API có thể phát nhiều tín hiệu.

### 1.2. Xác định ranh giới công việc mà span đại diện

Trước khi viết callback, hãy xác định span cần bao phủ phần việc nào:

- Chỉ bao phủ thời gian gửi request: kết thúc khi API gửi hoàn tất.
- Bao phủ toàn bộ thao tác bất đồng bộ: kết thúc khi callback báo kết quả cuối cùng.
- Bao phủ một chuỗi xử lý gồm nhiều callback: kết thúc sau callback cuối của chuỗi.
- Bao phủ một luồng dữ liệu kéo dài: kết thúc khi stream hoàn tất, bị lỗi hoặc bị hủy theo hợp đồng của API.

Không có một vị trí kết thúc span áp dụng cho mọi callback. Quy tắc là chọn đúng ranh giới nghiệp vụ, rồi bảo đảm mọi đường đi đến ranh giới đó đều xử lý vòng đời span.

## 2. Ai sở hữu span bất đồng bộ?

Span nên có một chủ thể chịu trách nhiệm tạo, ghi nhận kết quả và kết thúc. Chủ thể này thường là thành phần khởi tạo thao tác bất đồng bộ, vì nó biết thao tác bắt đầu ở đâu và callback nào báo hoàn tất.

Một quy tắc sở hữu rõ ràng giúp tránh hai lỗi đối nghịch:

- **Kết thúc quá sớm:** luồng gọi kết thúc span sau khi đăng ký callback.
- **Không kết thúc:** callback xử lý kết quả nhưng không ai gọi span.end().

Cũng cần tránh nhiều nhánh cùng kết thúc span mà không có cơ chế điều phối. Một thao tác có thể đồng thời nhận tín hiệu timeout, cancellation và callback lỗi; chỉ một nhánh nên thắng quyền kết thúc.

### 2.1. Phân chia trách nhiệm

| Thành phần | Trách nhiệm |
|---|---|
| Phương thức khởi tạo | Tạo span, xác định parent và chụp Context |
| API bất đồng bộ | Thực hiện công việc và báo kết quả theo hợp đồng callback |
| Callback | Khôi phục Context, xử lý kết quả và ghi nhận lỗi |
| Nhánh terminal | Đánh dấu trạng thái cuối cùng và gọi span.end() |
| Bộ điều phối timeout/cancel | Đảm bảo thao tác có đường kết thúc nếu callback không đến |

Nếu thư viện client đã tự tạo span cho lời gọi mạng, ứng dụng không nên tạo một span thủ công trùng chính xác cùng thao tác. Có thể tạo span nghiệp vụ bao quanh toàn bộ quy trình, còn instrumentation client tạo span con cho request mạng.

### 2.2. Span cha phải sống đủ lâu cho các span con

Giả sử một thao tác nghiệp vụ tạo span cha và khởi chạy hai lời gọi bất đồng bộ:

~~~text
order.submit
   |
   +-- inventory.reserve
   |
   +-- payment.authorize
~~~

Span order.submit cần bao phủ thời gian của cả hai nhánh nếu nó đại diện cho toàn bộ quy trình gửi đơn. Nếu span cha kết thúc khi mới khởi chạy các nhánh con, trace có thể cho thấy span con bắt đầu hoặc kết thúc ngoài khoảng thời gian span cha.

Khi có nhiều nhánh song song, chỉ kết thúc span cha sau khi tất cả nhánh thuộc phạm vi công việc đã đạt trạng thái cuối cùng, hoặc sau khi chính sách hủy đã hoàn tất việc dừng và thu hồi các nhánh còn lại.

## 3. Giữ Context khi đăng ký và chạy callback

Callback thường được gọi trên thread do thư viện quản lý, chẳng hạn event loop, I/O thread hoặc executor. Thread đó có thể khác thread đã khởi tạo thao tác. Context gắn trên thread ban đầu không tự động chuyển sang thread callback trong mọi trường hợp.

Để callback tạo span con, liên kết log hoặc gọi Span.current() đúng cách, cần chụp Context khi khởi tạo thao tác và khôi phục Context trong callback.

### 3.1. Chụp Context khi span đang là current

Sau khi tạo span, gọi makeCurrent() để đặt nó vào Context hiện tại. Lấy Context trong scope đó rồi đóng Scope trước khi phương thức trả về:

~~~java
Span span = tracer.spanBuilder("shipment.request").startSpan();

Context callbackContext;
try (Scope scope = span.makeCurrent()) {
    callbackContext = Context.current();
}

// Context đã được chụp; Scope trên thread gọi đã đóng.
// Có thể truyền callbackContext vào callback.
~~~

Context là bất biến nên có thể giữ tham chiếu và dùng ở thread khác. Scope thì gắn Context vào execution hiện tại; không giữ Scope mở trong lúc chờ callback và không chuyển Scope sang thread khác.

### 3.2. Khôi phục Context bên trong callback

Khi callback được gọi, mở một Scope mới từ Context đã chụp:

~~~java
shipmentClient.sendAsync(request, result -> {
    try (Scope scope = callbackContext.makeCurrent()) {
        Span current = Span.current();
        processResult(result);
    } finally {
        span.end();
    }
});
~~~

Trong callback, Span.current() sẽ trả về span được lưu trong callbackContext. Khi Scope đóng, Context trước đó của callback thread được khôi phục. Điều này ngăn Context của request bị rò rỉ sang công việc tiếp theo trên thread dùng chung.

Đoạn code trên minh họa callback thành công. Một callback thực tế cần kiểm tra cả lỗi, timeout và cancellation trước khi kết thúc span.

### 3.3. Không giữ Scope mở trong thời gian chờ

Không nên viết:

~~~java
try (Scope scope = span.makeCurrent()) {
    shipmentClient.sendAsync(request, callback);
    waitForResult();
}
~~~

Cách làm này giữ Context trên thread gọi trong khi chờ. Nếu thread được dùng để xử lý công việc khác hoặc thao tác chờ không đúng mô hình, Context có thể tồn tại quá lâu và gây lỗi tương quan.

Với callback bất đồng bộ, mở Scope ngắn quanh thao tác đăng ký nếu lời gọi đăng ký cần span hiện tại; sau đó đóng Scope. Callback mở Scope riêng khi thực thi. Context được truyền giữa hai thời điểm, còn Scope luôn thuộc về đoạn thực thi cụ thể.

## 4. Mẫu callback có thành công và thất bại

Một callback thường có hai kết quả: trả về dữ liệu hoặc trả về lỗi. Cả hai đều là đường kết thúc hợp lệ của thao tác.

Ví dụ dưới đây giả định API client gọi callback đúng một lần cho mỗi request đã được chấp nhận:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

public void requestShipment(ShipmentRequest request) {
    Span span = tracer.spanBuilder("shipment.request").startSpan();

    Context callbackContext;
    try (Scope scope = span.makeCurrent()) {
        callbackContext = Context.current();
    }

    try {
        shipmentClient.sendAsync(request, (response, error) -> {
            try (Scope scope = callbackContext.makeCurrent()) {
                if (error != null) {
                    span.recordException(error);
                    span.setStatus(
                        StatusCode.ERROR,
                        "Shipment request failed"
                    );
                    handleFailure(error);
                    return;
                }

                span.setAttribute("shipment.status", response.status());
                handleResponse(response);
            } catch (RuntimeException callbackError) {
                span.recordException(callbackError);
                span.setStatus(
                    StatusCode.ERROR,
                    "Shipment callback processing failed"
                );
                throw callbackError;
            } finally {
                span.end();
            }
        });
    } catch (RuntimeException registrationError) {
        span.recordException(registrationError);
        span.setStatus(
            StatusCode.ERROR,
            "Could not register shipment callback"
        );
        span.end();
        throw registrationError;
    }
}
~~~

Mẫu trên thể hiện các điểm quan trọng:

1. Span được tạo trước khi đăng ký công việc.
2. Context chứa span được chụp để callback có thể khôi phục.
3. Callback xử lý cả kết quả thành công lẫn lỗi.
4. Exception phát sinh trong phần xử lý callback được ghi nhận.
5. Span được kết thúc trong finally của callback.
6. Nếu đăng ký công việc thất bại đồng bộ, nhánh catch kết thúc span.

Ví dụ giả định API chỉ gọi callback một lần khi đã nhận request. Nếu thư viện có thể gọi callback nhiều lần, hoặc có callback riêng cho progress và completion, cần phân biệt callback thông báo tiến độ với callback kết thúc. Chỉ callback terminal mới được quyền kết thúc span.

### 4.1. Bảo vệ khi có nhiều tín hiệu kết thúc

Một số API cho phép timeout, cancellation và callback kết quả xảy ra gần như đồng thời. Dùng AtomicBoolean để chỉ cho một nhánh thực hiện xử lý kết thúc:

~~~java
AtomicBoolean finished = new AtomicBoolean(false);

Runnable endOnce = () -> {
    if (finished.compareAndSet(false, true)) {
        span.end();
    }
};
~~~

Trong triển khai thật, việc ghi trạng thái cuối và gọi endOnce cần nằm trong cùng quy trình terminal. Không để một nhánh ghi status sau khi nhánh khác đã kết thúc span.

Có thể đóng gói thao tác terminal thành một phương thức để mọi nhánh dùng chung. Phương thức đó cần nhận loại kết quả, ghi attributes hoặc exception phù hợp, rồi gọi end một lần. Nếu callback có thể chạy đồng thời với timeout, hãy bảo đảm thao tác ghi trạng thái và chọn nhánh thắng được đồng bộ nhất quán.

### 4.2. Callback tiến độ không kết thúc span

Một API tải tệp có thể phát nhiều callback tiến độ rồi mới phát callback hoàn tất. Các callback tiến độ có thể cập nhật attributes hoặc events:

~~~java
span.addEvent("upload.progress");
span.setAttribute("upload.bytes_sent", bytesSent);
~~~

Span vẫn mở trong suốt quá trình upload. Chỉ callback báo hoàn tất, lỗi hoặc hủy mới đi vào nhánh terminal. Nếu kết thúc span ở callback tiến độ đầu tiên, các phần còn lại của thao tác sẽ không được đo.

## 5. Dùng CompletableFuture và CompletionStage

CompletableFuture biểu diễn một kết quả có thể hoàn thành trong tương lai. Các phương thức thenApply, thenCompose, handle và whenComplete đăng ký callback cho các giai đoạn khác nhau.

Với OpenTelemetry, cần giữ Context cho các callback và kết thúc span ở giai đoạn cuối cùng của chuỗi công việc mà span đại diện.

### 5.1. thenApply và thenApplyAsync

thenApply có thể chạy callback trên thread hoàn thành stage trước đó hoặc ngay trên thread đăng ký callback nếu stage đã hoàn tất. thenApplyAsync yêu cầu callback chạy qua executor được chỉ định hoặc executor mặc định.

Không nên dựa vào thread nào thực thi callback để suy ra Context. Hãy khôi phục Context rõ ràng trong callback:

~~~java
CompletableFuture<Reservation> reservationFuture =
    CompletableFuture.supplyAsync(
        () -> runWithContext(callbackContext, inventoryClient::reserve),
        executor
    );

CompletableFuture<Order> orderFuture =
    reservationFuture.thenApplyAsync(
        reservation -> runWithContext(
            callbackContext,
            () -> orderRepository.create(reservation)
        ),
        executor
    );
~~~

Hàm runWithContext có thể viết như sau:

~~~java
private <T> T runWithContext(Context context, Supplier<T> action) {
    try (Scope scope = context.makeCurrent()) {
        return action.get();
    }
}
~~~

Mỗi callback mở Scope trong đúng đoạn thực thi của nó. Scope được đóng sau khi callback trả kết quả hoặc ném exception.

### 5.2. Kết thúc span tại stage cuối

Ví dụ một phương thức tạo đơn hàng bất đồng bộ:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.function.Supplier;

public CompletableFuture<Order> submitOrder() {
    Span span = tracer.spanBuilder("order.submit").startSpan();

    Context callbackContext;
    try (Scope scope = span.makeCurrent()) {
        callbackContext = Context.current();
    }

    try {
        CompletableFuture<Reservation> reservationFuture =
            CompletableFuture.supplyAsync(
                () -> runWithContext(
                    callbackContext,
                    inventoryClient::reserve
                ),
                executor
            );

        CompletableFuture<Order> orderFuture =
            reservationFuture.thenApplyAsync(
                reservation -> runWithContext(
                    callbackContext,
                    () -> orderRepository.create(reservation)
                ),
                executor
            );

        return orderFuture.whenComplete((order, error) -> {
            try (Scope scope = callbackContext.makeCurrent()) {
                if (error != null) {
                    Throwable cause = unwrapCompletionError(error);
                    span.recordException(cause);
                    span.setStatus(
                        StatusCode.ERROR,
                        "Order processing failed"
                    );
                }
            } finally {
                span.end();
            }
        });
    } catch (RuntimeException schedulingError) {
        span.recordException(schedulingError);
        span.setStatus(
            StatusCode.ERROR,
            "Could not schedule order processing"
        );
        span.end();
        throw schedulingError;
    }
}

private <T> T runWithContext(Context context, Supplier<T> action) {
    try (Scope scope = context.makeCurrent()) {
        return action.get();
    }
}

private Throwable unwrapCompletionError(Throwable error) {
    Throwable current = error;
    while (current instanceof CompletionException && current.getCause() != null) {
        current = current.getCause();
    }
    return current;
}
~~~

Trong ví dụ, span order.submit được giữ mở đến khi orderFuture hoàn tất. whenComplete là callback terminal của chuỗi do phương thức này tạo. Nó ghi nhận lỗi nếu có và luôn kết thúc span trong finally.

Nếu phương thức trả về một stage khác cho caller, cần xác định span bao phủ đến đâu. Trong ví dụ, span kết thúc sau chuỗi inventory và persistence do submitOrder sở hữu. Các callback mà caller gắn thêm sau khi nhận CompletableFuture nằm ngoài phạm vi span này, trừ khi hợp đồng nghiệp vụ xác định chúng cũng thuộc thao tác order.submit.

### 5.3. Phân biệt thenApply, thenCompose và whenComplete

| Phương thức | Vai trò | Ảnh hưởng đến span |
|---|---|---|
| thenApply | Biến đổi kết quả đồng bộ thành giá trị mới | Callback vẫn thuộc chuỗi nếu được gắn trước terminal stage |
| thenCompose | Nối một stage bất đồng bộ khác vào chuỗi | Span cha cần chờ stage được nối hoàn tất |
| handle | Xử lý cả kết quả và lỗi, có thể chuyển thành kết quả mới | Phù hợp khi cần phục hồi hoặc ánh xạ lỗi |
| whenComplete | Quan sát kết quả và lỗi mà không chủ ý thay đổi kết quả | Thường dùng để ghi trạng thái cuối và kết thúc span |

Không kết thúc span ở thenApply giữa chuỗi nếu công việc còn tiếp tục qua thenCompose hoặc callback khác. Chọn terminal stage cuối cùng của phần việc mà span đại diện.

### 5.4. Không kết thúc span khi chỉ tạo Future

Một lỗi thường gặp là:

~~~java
Span span = tracer.spanBuilder("customer.load").startSpan();

CompletableFuture<Customer> future =
    CompletableFuture.supplyAsync(customerRepository::load, executor);

span.end();
return future;
~~~

Future mới được tạo và trả về; công việc có thể chưa bắt đầu hoặc chưa hoàn tất. Span vì vậy không đo thời gian thực thi thực tế.

Hãy kết thúc trong callback terminal của Future, đồng thời khôi phục Context cho callback đó.

## 6. Fan-out: nhiều callback song song

Một thao tác nghiệp vụ có thể khởi chạy nhiều tác vụ song song, ví dụ kiểm tra tồn kho và xác thực thanh toán. Span cha đại diện cho toàn bộ thao tác cần sống đến khi các nhánh thuộc phạm vi đã kết thúc.

Ví dụ với CompletableFuture.allOf:

~~~java
CompletableFuture<Inventory> inventoryFuture =
    CompletableFuture.supplyAsync(
        () -> runWithContext(context, inventoryClient::check),
        executor
    );

CompletableFuture<Payment> paymentFuture =
    CompletableFuture.supplyAsync(
        () -> runWithContext(context, paymentClient::authorize),
        executor
    );

CompletableFuture<Order> orderFuture =
    CompletableFuture.allOf(inventoryFuture, paymentFuture)
        .thenApplyAsync(
            ignored -> runWithContext(
                context,
                () -> createOrder(
                    inventoryFuture.join(),
                    paymentFuture.join()
                )
            ),
            executor
        );
~~~

Span cha được kết thúc trong whenComplete của orderFuture, sau khi cả hai nhánh đã hoàn tất và bước kết hợp kết quả đã chạy. allOf hoàn tất khi tất cả Future đầu vào hoàn tất; nếu có lỗi, stage kết hợp sẽ hoàn tất bất thường.

Nếu nghiệp vụ yêu cầu fail-fast, có thể hủy nhánh còn lại khi một nhánh thất bại. Tuy nhiên, cần xác nhận việc hủy đã được xử lý và các tác vụ còn lại đã đi đến trạng thái cuối trước khi kết thúc span cha. Gọi cancel không đảm bảo mọi tác vụ nền lập tức dừng; hành vi phụ thuộc API và executor.

### 6.1. Mỗi nhánh có thể có span con riêng

Khi các nhánh là thao tác độc lập có ý nghĩa chẩn đoán, tạo span con cho từng nhánh:

~~~text
order.submit
   |
   +-- inventory.check
   |
   +-- payment.authorize
   |
   +-- order.persist
~~~

Mỗi span con kết thúc khi nhánh tương ứng hoàn tất. Span cha kết thúc sau khi toàn bộ quy trình kết thúc. Nếu client instrumentation đã tạo span cho lời gọi inventory hoặc payment, không tạo span thủ công trùng với span client đó; chỉ tạo span nghiệp vụ bổ sung khi cần.

## 7. Timeout, cancellation và lỗi bất đồng bộ

Không phải thao tác bất đồng bộ nào cũng kết thúc bằng callback thành công. Span cần có đường kết thúc cho các trường hợp timeout, cancellation, lỗi đồng bộ khi đăng ký và lỗi phát sinh trong callback.

### 7.1. Timeout

Nếu API hỗ trợ timeout, timeout phải tạo ra kết quả terminal rõ ràng. Với CompletableFuture, có thể dùng orTimeout để hoàn tất Future bằng TimeoutException nếu deadline bị vượt:

`CompletableFuture.orTimeout()` có từ Java 9. Với ứng dụng còn chạy Java 8, cần dùng timeout của HTTP client hoặc một ScheduledExecutorService để hoàn tất/hủy tác vụ theo deadline.

~~~java
CompletableFuture<Response> responseFuture =
    client.callAsync(request, executor)
        .orTimeout(3, TimeUnit.SECONDS);

return responseFuture.whenComplete((response, error) -> {
    try (Scope scope = context.makeCurrent()) {
        if (error != null) {
            Throwable cause = unwrapCompletionError(error);
            span.recordException(cause);
            span.setStatus(StatusCode.ERROR, "Remote call did not complete");
        }
    } finally {
        span.end();
    }
});
~~~

Timeout trong ví dụ làm Future hoàn tất bất thường và kích hoạt whenComplete. Tuy nhiên, timeout của Future không nhất thiết dừng hoạt động mạng hoặc tác vụ nền bên dưới. Nếu cần dừng tài nguyên thực sự, phải gọi API cancel/abort của client và xử lý callback kết thúc tương ứng.

Chọn timeout theo SLA, thời gian xử lý dự kiến và chính sách retry. Không để span mở vô thời hạn chỉ vì một thư viện có thể không bao giờ gọi callback.

### 7.2. Cancellation

Cancellation có thể do người gọi, server shutdown hoặc chính sách fail-fast. Cần phân biệt cancellation dự kiến với lỗi không mong muốn.

- Nếu người dùng hủy thao tác hợp lệ, có thể ghi attribute như async.cancelled và giữ status theo quy ước nghiệp vụ.
- Nếu cancellation xảy ra vì timeout hoặc lỗi hệ thống, có thể ghi nhận lý do và đánh dấu span error.
- Nếu cancellation chỉ yêu cầu dừng Future nhưng công việc nền vẫn chạy, span chỉ nên kết thúc theo ranh giới mà ứng dụng định nghĩa và sau khi đã xử lý trạng thái của công việc còn lại.

Không tự động coi mọi CancellationException là lỗi hệ thống. Cần dựa vào ý nghĩa của thao tác và chính sách quan sát của dịch vụ.

### 7.3. Exception trong callback

Exception có thể xảy ra khi xử lý kết quả, chuyển đổi dữ liệu hoặc gọi một dependency tiếp theo. Ghi nhận exception trên span và đặt status phù hợp trước khi kết thúc.

Nếu callback chạy trong thư viện không cho phép exception thoát ra ngoài, hãy bắt exception, ghi nhận lỗi và chuyển lỗi đến cơ chế xử lý của ứng dụng. Không nuốt exception mà không ghi trạng thái; trace khi đó có thể thể hiện thao tác thành công dù callback đã thất bại.

### 7.4. Lỗi khi đăng ký callback

Một số API bất đồng bộ có thể ném exception đồng bộ ngay khi gọi sendAsync, chẳng hạn executor từ chối tác vụ hoặc tham số không hợp lệ. Khi lỗi xảy ra trước khi callback được đăng ký, callback sẽ không có cơ hội kết thúc span.

Vì vậy, cần một nhánh catch quanh thao tác đăng ký. Nhánh này ghi nhận lỗi và kết thúc span. Nếu API có thể vừa ném exception vừa gọi callback trong một race condition, dùng cơ chế kết thúc một lần để tránh hai nhánh cùng xử lý terminal.

## 8. Streaming và callback nhiều lần

Một số API trả nhiều sự kiện: dữ liệu từng phần, progress, heartbeat hoặc item trong stream. Không phải mọi callback đều đánh dấu thao tác hoàn tất.

Ví dụ tải tệp:

~~~text
download.start
   |
   +-- chunk 1 callback
   |
   +-- chunk 2 callback
   |
   +-- progress callback
   |
   +-- chunk N callback
   |
   +-- completion callback
          |
          v
       span.end()
~~~

Có thể ghi nhận event hoặc cập nhật attribute cho các mốc quan trọng, nhưng không nên tạo một event cho mỗi byte hoặc mỗi item nếu làm trace quá lớn. Span của stream thường kết thúc khi stream complete, error hoặc cancel.

Với stream kéo dài nhiều phút hoặc nhiều giờ, cân nhắc tách span theo từng giai đoạn có ý nghĩa, đồng thời dùng metric để đo lưu lượng và số item. Một span quá dài có thể khó truy vấn và tốn tài nguyên, nhưng kết thúc span trước khi stream thực sự xong lại làm sai thời lượng.

## 9. Callback trong Spring Boot

### 9.1. Spring MVC với async request

Spring MVC có thể xử lý request bất đồng bộ bằng Callable, DeferredResult hoặc CompletionStage tùy cấu hình. Server instrumentation có thể quản lý span HTTP theo vòng đời request async được hỗ trợ. Cần kiểm tra phiên bản instrumentation và container để biết chính xác khi nào server span kết thúc.

Nếu ứng dụng tự tạo span nghiệp vụ, span đó phải được kết thúc theo callback hoặc stage terminal của công việc nghiệp vụ. Không suy luận rằng span HTTP đã kết thúc chỉ vì controller trả về một DeferredResult hoặc Future.

### 9.2. @Async và executor

Phương thức @Async chạy trên executor khác. Context cần được truyền qua executor theo cách được integration hỗ trợ, chẳng hạn agent instrumentation, Context.taskWrapping hoặc TaskDecorator.

Span nghiệp vụ nên được kết thúc trong nhánh terminal của Future hoặc callback do phương thức trả về. Không kết thúc span ngay sau khi gọi một phương thức @Async nếu công việc của phương thức đó vẫn đang chạy.

### 9.3. WebClient và WebFlux

WebClient thường trả về reactive type như Mono hoặc Flux. Trong reactive pipeline, callback có thể chạy trên scheduler khác. Dùng instrumentation hỗ trợ Reactor và kiểm tra Context propagation theo phiên bản. Không giữ Scope mở xuyên suốt thời gian chờ subscription hoặc qua nhiều callback.

Với Mono, span bao phủ thao tác thường kết thúc khi publisher complete, error hoặc cancel theo chính sách của instrumentation. Với Flux, cần xác định span đại diện cho toàn bộ stream hay từng phần công việc. Tránh tự tạo span trùng với span do instrumentation WebClient hoặc server đã cung cấp.

## 10. Kiểm thử vòng đời span bất đồng bộ

Kiểm thử nên xác nhận span không kết thúc trước callback terminal và luôn kết thúc trong các nhánh cuối.

Một kịch bản kiểm thử cơ bản:

1. Khởi tạo tracer provider với InMemorySpanExporter hoặc exporter kiểm thử tương đương.
2. Tạo span và đăng ký callback nhưng giữ callback chưa hoàn tất.
3. Xác nhận exporter chưa nhận span đã kết thúc.
4. Kích hoạt callback thành công.
5. Xác nhận span xuất hiện và có thời lượng bao phủ khoảng chờ.
6. Lặp lại với callback lỗi, timeout và cancellation.
7. Xác nhận mỗi thao tác chỉ tạo một span terminal và status phản ánh kết quả.

Các tình huống cần kiểm thử:

| Tình huống | Kết quả cần xác nhận |
|---|---|
| Callback thành công | Span kết thúc sau khi xử lý kết quả |
| Callback báo lỗi | Exception được ghi nhận và span có status phù hợp |
| Đăng ký callback ném exception | Span vẫn được kết thúc |
| Timeout trước callback | Nhánh timeout kết thúc span và ghi lý do |
| Cancellation | Span kết thúc theo chính sách hủy |
| Callback đến sau timeout | Không kết thúc hoặc ghi trạng thái lần thứ hai |
| Callback tiến độ nhiều lần | Span vẫn mở đến callback terminal |
| Nhiều nhánh song song | Span cha chỉ kết thúc khi các nhánh thuộc phạm vi đã hoàn tất |
| Callback chạy trên thread khác | Span.current() và log correlation dùng đúng Context |

Dùng một latch hoặc test-controlled future để điều khiển thời điểm callback trong kiểm thử. Không dựa vào sleep cố định vì kết quả có thể không ổn định theo tải máy và scheduler.

## 11. Những lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Span ngắn hơn thời gian request thực tế | Span kết thúc ngay sau khi đăng ký callback | Kết thúc ở callback terminal |
| Span không bao giờ kết thúc | Thiếu nhánh lỗi, timeout hoặc cancellation | Bổ sung mọi đường terminal và deadline |
| Callback không thấy span hiện tại | Context không được truyền sang callback thread | Chụp Context và mở Scope trong callback |
| Log trong callback thiếu Trace ID | Logging bridge không nhận Context hoặc callback chạy ngoài scope | Khôi phục Context trước khi ghi log |
| Span bị kết thúc hai lần | Callback và timeout cùng xử lý terminal | Dùng một bộ điều phối kết thúc một lần |
| Span cha kết thúc trước span con | Kết thúc cha khi các nhánh async chưa hoàn tất | Chờ tất cả nhánh thuộc phạm vi công việc |
| Callback tiến độ kết thúc span sớm | Nhầm progress event với completion | Chỉ kết thúc ở terminal callback |
| Lỗi callback không xuất hiện trong trace | Exception bị nuốt hoặc không được ghi nhận | recordException và đặt status trước end |
| Timeout nhưng tác vụ vẫn chạy | Timeout Future không dừng công việc nền | Gọi API cancel/abort và xử lý trạng thái còn lại |

## 12. Checklist trước khi đưa callback vào production

- [ ] Xác định chính xác công việc mà span đại diện và thời điểm terminal.
- [ ] Tạo span trước khi khởi chạy công việc bất đồng bộ.
- [ ] Chụp Context khi span được đặt current.
- [ ] Khôi phục Context trong từng callback cần tạo span con hoặc liên kết log.
- [ ] Đóng Scope ngay trong callback, không giữ Scope qua thời gian chờ.
- [ ] Không kết thúc span ngay sau khi đăng ký callback hoặc tạo Future.
- [ ] Có nhánh kết thúc cho thành công, lỗi, timeout, cancellation và lỗi đăng ký.
- [ ] Bảo đảm chỉ một nhánh xử lý terminal và gọi span.end().
- [ ] Với nhiều nhánh song song, chờ các nhánh thuộc phạm vi hoàn tất trước khi kết thúc span cha.
- [ ] Phân biệt callback tiến độ với callback hoàn tất.
- [ ] Không tạo span thủ công trùng với span đã được instrumentation tự động tạo.
- [ ] Kiểm thử callback chạy trên thread khác, callback lỗi và callback đến muộn sau timeout.

## Kết luận

Với công việc bất đồng bộ, thời điểm đăng ký callback không phải thời điểm công việc hoàn tất. Span cần được giữ mở đến khi callback terminal, Future cuối cùng hoặc tín hiệu complete/error/cancel xác nhận thao tác đã kết thúc. Context phải được chụp khi khởi tạo và khôi phục trong callback để span con cùng log correlation giữ đúng quan hệ. Khi mọi nhánh thành công, lỗi, timeout và cancellation đều có một đường terminal rõ ràng, trace mới phản ánh đúng thời lượng và kết quả của thao tác trên JVM.
