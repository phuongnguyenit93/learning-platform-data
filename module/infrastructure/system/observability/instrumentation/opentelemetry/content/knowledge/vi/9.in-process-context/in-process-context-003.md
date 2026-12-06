# ContextKey và dữ liệu ngữ cảnh tùy chỉnh

Trong ứng dụng Java/Spring Boot, một request đi qua controller, service, repository và các thư viện hỗ trợ. Nhiều tầng có thể cần dùng chung một ít metadata của lần xử lý hiện tại, chẳng hạn phân loại request hoặc nhóm luồng xử lý. Truyền các giá trị này qua hàng loạt tham số có thể làm chữ ký method phình to, trong khi dùng `ThreadLocal` riêng dễ gây lỗi khi request chuyển qua executor hoặc callback.

OpenTelemetry cung cấp `Context` để mang dữ liệu đi cùng luồng thực thi và `ContextKey` để định danh từng giá trị tùy chỉnh. Context là cấu trúc bất biến: thêm một giá trị tạo ra Context mới, không sửa Context cũ. `makeCurrent()` đặt Context đó thành context hiện hành trong một phạm vi được quản lý bằng `Scope`. Cơ chế này phù hợp với metadata nhỏ, cần truy cập ở nhiều tầng trong cùng tiến trình.

## 1. Context là gì?

`io.opentelemetry.context.Context` là một vùng chứa các giá trị gắn với luồng thực thi hiện tại. Trong OpenTelemetry, Context thường mang span hiện hành và có thể mang thêm dữ liệu do ứng dụng hoặc instrumentation định nghĩa.

Có hai cách lấy Context phổ biến:

- `Context.current()` trả về Context đang có hiệu lực trong luồng thực thi hiện tại.
- `Context.root()` trả về Context gốc, không kế thừa giá trị từ context hiện hành.

Context không phải một map có thể thay đổi tại chỗ. Khi gọi `context.with(key, value)`, API trả về một Context mới chứa giá trị mới. Biến Context ban đầu không bị thay đổi. Cách thiết kế bất biến này giúp các phạm vi lồng nhau có thể khôi phục đúng context trước đó.

```java
import io.opentelemetry.context.Context;

Context original = Context.current();
Context derived = original.with(RequestContextKeys.REQUEST_CLASS, "interactive");

// original vẫn giữ nguyên; derived chứa REQUEST_CLASS.
```

Đoạn mã chỉ tạo Context mới; nó chưa làm Context đó trở thành current. Muốn các tầng bên dưới đọc được nó qua `Context.current()`, cần gọi `makeCurrent()` và quản lý Scope.

## 2. ContextKey định danh dữ liệu tùy chỉnh

`ContextKey<T>` là khóa có kiểu dùng để đọc và ghi một giá trị trong Context. Tham số kiểu `T` giúp mã Java biết kiểu giá trị dự kiến, ví dụ `String`, `Boolean` hoặc một lớp metadata bất biến.

Khai báo khóa một lần và dùng lại cùng khóa ở nơi ghi lẫn nơi đọc:

```java
import io.opentelemetry.context.ContextKey;

public final class RequestContextKeys {
    public static final ContextKey<String> REQUEST_CLASS =
            ContextKey.named("request-class");

    private RequestContextKeys() {}
}
```

`ContextKey.named(...)` tạo một khóa. Tên giúp nhận diện khóa khi đọc mã và gỡ lỗi; nó không phải cơ chế tự động chia sẻ giá trị giữa các tiến trình. Không tạo khóa mới mỗi lần cần đọc hoặc ghi cùng một dữ liệu. Hãy giữ khóa ở một hằng số dùng chung để mọi thành phần cùng truy cập đúng vị trí trong Context.

Đặt và đọc giá trị:

```java
import io.opentelemetry.context.Context;

Context enriched = Context.current()
        .with(RequestContextKeys.REQUEST_CLASS, "interactive");

String requestClass = enriched.get(RequestContextKeys.REQUEST_CLASS);
```

Nếu khóa chưa có trong Context, `get(key)` trả về `null`. Mã đọc cần xử lý trường hợp thiếu giá trị, chẳng hạn dùng giá trị mặc định hoặc bỏ qua logic tùy chọn. Tránh ghi `null`; nếu dữ liệu không có, thường nên để khóa vắng mặt thay vì dùng null như một trạng thái riêng.

## 3. Đặt Context thành current bằng Scope

Context chỉ trở thành context hiện hành sau khi gọi `makeCurrent()`. Phương thức này trả về `Scope`; khi Scope được đóng, Context trước đó được khôi phục.

```java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

Context requestContext = Context.current()
        .with(RequestContextKeys.REQUEST_CLASS, "interactive");

try (Scope scope = requestContext.makeCurrent()) {
    String requestClass = Context.current()
            .get(RequestContextKeys.REQUEST_CLASS);
    handleRequest(requestClass);
}

// Khi rời khối, Scope.close() khôi phục Context trước đó.
```

Try-with-resources bảo đảm Scope được đóng cả khi `handleRequest` ném exception. Không giữ Scope trong field hoặc biến dùng chung; Scope thuộc về phạm vi thực thi đã mở nó và phải được đóng đúng phạm vi đó.

### Context lồng nhau

Mỗi Context mới có thể được tạo từ Context hiện hành. Khi mở Scope lồng nhau, đóng Scope trong khôi phục Context của Scope ngoài; đóng Scope ngoài khôi phục Context ban đầu.

```java
Context outer = Context.current()
        .with(RequestContextKeys.REQUEST_CLASS, "interactive");

try (Scope outerScope = outer.makeCurrent()) {
    Context inner = Context.current()
            .with(RequestContextKeys.REQUEST_CLASS, "background");

    try (Scope innerScope = inner.makeCurrent()) {
        // Context.current() có request-class = background.
        runBackgroundStep();
    }

    // Context.current() lại có request-class = interactive.
    continueInteractiveFlow();
}
```

Giá trị trong Context ngoài không bị ghi đè. Context trong chỉ tạo một biến thể mới cho phạm vi con. Đây là lý do không nên dùng một mutable map dùng chung để thay đổi metadata theo từng tầng.

## 4. Truy cập Context từ các tầng ứng dụng

Một tầng có thể đọc metadata mà không cần thêm tham số vào mọi method. Ví dụ, controller hoặc filter đặt phân loại request, còn service sâu hơn đọc giá trị khi cần:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

public final class RequestClassifier {
    public void runAsInteractive(Runnable action) {
        Context context = Context.current()
                .with(RequestContextKeys.REQUEST_CLASS, "interactive");

        try (Scope scope = context.makeCurrent()) {
            action.run();
        }
    }
}

public final class PricingService {
    public void annotateCurrentSpan() {
        String requestClass = Context.current()
                .get(RequestContextKeys.REQUEST_CLASS);

        if (requestClass != null && Span.current().isRecording()) {
            Span.current().setAttribute("app.request.class", requestClass);
        }
    }
}
```

Ví dụ minh họa việc truyền metadata qua phạm vi gọi đồng bộ để bổ sung ngữ cảnh cho telemetry. Trong thiết kế thực tế, không nên đưa quyết định nghiệp vụ quan trọng như giá bán, quyền truy cập hoặc trạng thái giao dịch vào Context chỉ để tránh truyền tham số. Context phù hợp hơn với metadata phụ trợ cho logging, tracing, phân loại vận hành hoặc tùy chọn xử lý không mang tính nguồn sự thật nghiệp vụ.

Nếu giá trị ảnh hưởng trực tiếp đến tính đúng đắn nghiệp vụ, hãy ưu tiên truyền tường minh qua tham số hoặc một đối tượng request có kiểu. Cách đó làm phụ thuộc dễ nhìn thấy, dễ kiểm thử và không bị mất khi mã được gọi ngoài phạm vi Context.

## 5. ContextKey chỉ dùng trong tiến trình

`ContextKey` lưu dữ liệu trong Context của tiến trình hiện tại. Giá trị tùy chỉnh không tự được mã hóa thành HTTP header, gRPC metadata hoặc message header. Khi request đi từ service A sang service B, ContextKey tùy chỉnh ở A không tự xuất hiện trong Context của B.

Để truyền metadata qua ranh giới dịch vụ, chọn cơ chế propagation có định dạng và chính sách rõ ràng:

| Nhu cầu | Cơ chế phù hợp | Phạm vi |
|---|---|---|
| Mang span hiện hành và trace ID qua HTTP | W3C Trace Context propagator | Xuyên tiến trình |
| Mang metadata key-value được phép qua nhiều dịch vụ | W3C Baggage propagator | Xuyên tiến trình, cần kiểm soát dữ liệu |
| Mang metadata tùy chỉnh chỉ dùng giữa các tầng trong một tiến trình | `ContextKey<T>` | Trong tiến trình |
| Mô tả một thao tác trong trace | Span attributes | Được ghi vào telemetry khi span recording |

Nếu cần truyền `request-class` sang dịch vụ khác, có thể dùng Baggage với khóa được cho phép, cấu hình baggage propagator và giới hạn giá trị. Ở dịch vụ nhận, ứng dụng có thể đọc baggage rồi đưa một giá trị đã kiểm tra vào ContextKey nội bộ. Không tự serialize toàn bộ Context vào header.

## 6. ContextKey không tự trở thành span attribute hoặc log field

Context là vùng chứa metadata; nó không tự động ghi các giá trị tùy chỉnh vào span, metric hay log. Nếu cần hiển thị một giá trị trong trace, mã instrument phải đọc giá trị và đặt thành span attribute một cách có chủ đích:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.context.Context;

String requestClass = Context.current()
        .get(RequestContextKeys.REQUEST_CLASS);

if (requestClass != null && Span.current().isRecording()) {
    Span.current().setAttribute("app.request.class", requestClass);
}
```

Tương tự, logging framework có thể được tích hợp để tự đưa trace ID và span ID vào log context, nhưng không tự động biết mọi ContextKey của ứng dụng. Nếu muốn đưa một giá trị tùy chỉnh vào MDC hoặc log record, cần tích hợp rõ ràng và dọn giá trị sau khi xử lý để tránh rò giữa các request.

Không sao chép mọi giá trị Context vào span hoặc log một cách máy móc. Chỉ xuất các trường có mục đích truy vấn rõ ràng, có kiểu và tên ổn định, đồng thời được phép theo chính sách dữ liệu.

## 7. Truyền Context qua tác vụ bất đồng bộ

Context hiện hành thường được lưu theo cơ chế ContextStorage của OpenTelemetry; trong cấu hình Java phổ biến, nó gắn với thread hiện tại. Khi tác vụ chuyển sang thread khác qua executor, không nên giả định thread mới tự có Context của thread gửi.

Có thể chụp Context rồi bọc Runnable bằng `Context.wrap(...)`:

```java
import io.opentelemetry.context.Context;

Context taskContext = Context.current()
        .with(RequestContextKeys.REQUEST_CLASS, "background");

executor.execute(taskContext.wrap(() -> {
    String requestClass = Context.current()
            .get(RequestContextKeys.REQUEST_CLASS);
    processInBackground(requestClass);
}));
```

`Context.wrap(Runnable)` kích hoạt Context đã chụp trong thời gian Runnable chạy và khôi phục Context vốn có của thread executor khi tác vụ kết thúc. Không chuyển một Scope đang mở từ thread gửi sang thread nhận. Nếu tạo span cho tác vụ bất đồng bộ, hãy kết thúc span khi công việc hoàn tất và xử lý cả trường hợp submit thất bại, task bị hủy hoặc ném exception.

Với `CompletableFuture`, Spring `@Async`, Reactor hoặc framework reactive, dùng integration context propagation tương thích với phiên bản đang triển khai. Các callback chạy ở thread khác cần được bọc hoặc được framework instrumentation truyền context. Không tự lưu Context vào biến static dùng chung giữa các request.

## 8. Chọn dữ liệu nào nên đặt trong Context?

Context thích hợp cho dữ liệu nhỏ, bất biến hoặc an toàn khi chia sẻ, cần truy cập ở nhiều tầng nhưng không muốn thêm vào mọi chữ ký method. Ví dụ:

- Phân loại request như `interactive`, `batch` hoặc `scheduled`.
- Mã nhóm xử lý hoặc cohort không nhạy cảm phục vụ quan sát.
- Metadata kỹ thuật dùng để chọn nhánh instrumentation hoặc gắn log context.
- Một correlation label nội bộ đã được kiểm soát về định dạng và quyền truy cập.

Không nên đặt vào Context:

- Object request/response lớn, entity ORM hoặc graph đối tượng có thể thay đổi.
- Dữ liệu mutable được nhiều thread sửa đồng thời.
- Password, access token, session secret hoặc dữ liệu thanh toán.
- Toàn bộ principal hoặc thông tin phân quyền rồi dùng Context thay cho kiểm tra authorization.
- Dữ liệu nghiệp vụ cốt lõi mà người đọc code cần thấy rõ qua tham số.

Context bất biến không làm cho object bên trong tự bất biến. Nếu lưu một object mutable rồi sửa object đó sau khi chia sẻ Context, các nơi giữ cùng tham chiếu vẫn có thể nhìn thấy thay đổi. Ưu tiên kiểu đơn giản, immutable và nhỏ; nếu cần object tùy chỉnh, dùng lớp bất biến với các trường được kiểm soát.

## 9. ContextKey và ThreadLocal thông thường

`ThreadLocal` tự quản lý giá trị gắn với thread, nhưng ứng dụng phải tự xử lý việc truyền giá trị khi đổi thread và dọn dữ liệu khi thread được tái sử dụng. Nếu quên `remove()` hoặc khôi phục trạng thái, dữ liệu của request trước có thể còn lại trong thread pool.

OpenTelemetry Context cung cấp mô hình thống nhất để đặt và khôi phục context, đồng thời có các API wrap tác vụ nhằm truyền context qua ranh giới bất đồng bộ. Các instrumentation library cũng có thể tích hợp với Context này. Vì vậy, khi dữ liệu cần đi cùng trace hoặc được các thư viện quan sát sử dụng, nên dùng OpenTelemetry Context thay vì tự tạo một ThreadLocal riêng.

Context không thay thế mọi loại storage. Nó không phải cache, session store, transaction manager hay kho dữ liệu dùng chung giữa tiến trình. Chỉ dùng cho metadata theo phạm vi thực thi.

## 10. Kiểm thử ContextKey và phạm vi Scope

Có thể kiểm tra hành vi Context mà không cần Collector hoặc backend:

1. Tạo một Context mới với ContextKey và xác nhận `get(key)` trả về đúng giá trị.
2. Xác nhận Context ban đầu không bị thay đổi sau lời gọi `with`.
3. Mở Scope và xác nhận `Context.current()` đọc được giá trị mới.
4. Đóng Scope rồi xác nhận Context trước đó được khôi phục.
5. Kiểm tra Scope lồng nhau để xác nhận giá trị trong được khôi phục về giá trị ngoài.
6. Bọc một Runnable bằng `Context.wrap` và xác nhận task nhìn thấy Context đã chụp, còn thread executor trở lại Context cũ sau khi task hoàn tất.
7. Kiểm tra trường hợp khóa không tồn tại và xử lý giá trị `null` trả về một cách an toàn.

Trong test song song, tránh thay đổi một ContextKey dùng chung hoặc dùng một mutable value được chia sẻ giữa test. Khóa có thể là hằng số toàn cục, còn Context và Scope nên được tạo riêng cho từng lần thực thi.

## 11. Các lỗi thường gặp

- **Gọi `with` nhưng không `makeCurrent()`**: Context mới chỉ được tạo ra; `Context.current()` trong mã bên dưới vẫn trả về context cũ.
- **Tạo ContextKey ở mỗi lần đọc/ghi**: nơi ghi và nơi đọc có thể dùng các khóa khác nhau. Khai báo một khóa dùng chung và tái sử dụng.
- **Không đóng Scope**: context có thể rò sang request khác trên thread được tái sử dụng. Dùng try-with-resources.
- **Giả định ContextKey được gửi qua HTTP**: dữ liệu tùy chỉnh chỉ ở trong tiến trình; dùng Baggage hoặc giao thức ứng dụng có kiểm soát khi cần truyền qua dịch vụ.
- **Giả định ContextKey tự xuất hiện trong span/log**: phải chủ động chuyển giá trị sang attribute hoặc log field nếu cần.
- **Đặt object mutable hoặc quá lớn**: tăng rủi ro chia sẻ dữ liệu ngoài ý muốn và khó dự đoán thay đổi.
- **Dùng Context làm nguồn quyết định bảo mật/nghiệp vụ**: Context là metadata theo luồng thực thi, không phải ranh giới tin cậy hay kho dữ liệu chính thức.
- **Quên truyền context qua executor**: task trên thread khác có thể mất metadata hoặc span hiện hành. Dùng `Context.wrap` hoặc integration phù hợp.

## Checklist triển khai

- [ ] Mỗi giá trị tùy chỉnh có `ContextKey<T>` dùng chung và kiểu dữ liệu rõ ràng.
- [ ] Dùng `Context.with(key, value)` để tạo Context mới, không kỳ vọng nó sửa Context cũ.
- [ ] Dùng `makeCurrent()` khi các tầng bên dưới cần đọc qua `Context.current()`.
- [ ] Đóng Scope bằng try-with-resources để khôi phục Context trước đó.
- [ ] Chỉ lưu metadata nhỏ, bất biến hoặc an toàn khi chia sẻ.
- [ ] Không đưa secret, dữ liệu cá nhân hoặc trạng thái nghiệp vụ cốt lõi vào Context.
- [ ] Dùng Baggage hoặc cơ chế propagation riêng khi cần truyền dữ liệu qua tiến trình.
- [ ] Chuyển giá trị sang span attribute hoặc log field một cách có chủ đích.
- [ ] Bọc tác vụ bất đồng bộ để Context được kích hoạt và khôi phục đúng thread.
- [ ] Kiểm thử cả Context lồng nhau, khóa thiếu và executor reuse.

`ContextKey` giúp các thành phần trong cùng tiến trình chia sẻ metadata theo một hợp đồng có kiểu. `Context.with` tạo bản Context mới, còn `makeCurrent` và `Scope.close` quản lý phạm vi mà bản Context đó có hiệu lực. Khi cần truyền dữ liệu ra dịch vụ khác, ghi nó vào trace hoặc đưa vào log, ứng dụng phải chọn cơ chế tương ứng một cách tường minh. Giữ Context nhỏ, bất biến và đúng phạm vi giúp instrumentation Java/Spring Boot duy trì ngữ cảnh mà không làm rối logic nghiệp vụ.
