# Reactor Context và khác biệt với ngữ cảnh gắn ThreadLocal

Reactor có thể chuyển một luồng xử lý qua nhiều thread khi dùng `publishOn`, `subscribeOn` hoặc scheduler khác. Vì vậy, ngữ cảnh gắn với thread hiện tại bằng `ThreadLocal` không tự đi theo toàn bộ reactive chain. Reactor giải quyết nhu cầu này bằng **Reactor Context**: một vùng dữ liệu gắn với subscription, có thể được đọc ở các operator upstream ngay cả khi luồng xử lý đổi thread.

OpenTelemetry Java có **OpenTelemetry Context** để mang span hiện hành, baggage và dữ liệu ngữ cảnh khác. Mặc định, việc kích hoạt OpenTelemetry Context thường dựa trên ContextStorage gắn với thread. Khi dùng Reactor, cần có instrumentation hoặc bridge để liên kết OpenTelemetry Context với Reactor Context.

Ba khái niệm này có phạm vi khác nhau:

- Reactor Context gắn với subscriber/subscription, không gắn với một thread cố định.
- ThreadLocal gắn với thread hiện tại.
- OpenTelemetry Context mang ngữ cảnh tracing và propagation; cách lưu Context hiện hành phụ thuộc ContextStorage và integration đang dùng.

## 1. Vì sao ThreadLocal không đủ cho reactive pipeline?

Trong mô hình imperative, một request thường chạy trên cùng thread trong phần lớn call stack. Dữ liệu đặt vào ThreadLocal có thể được đọc bởi các hàm được gọi đồng bộ trên thread đó.

Reactive pipeline có thể chuyển thread:

```mermaid
flowchart LR
    A[HTTP request thread] --> B[subscribeOn scheduler]
    B --> C[worker thread]
    C --> D[publishOn scheduler]
    D --> E[another worker thread]
```

Nếu một giá trị chỉ được lưu trong ThreadLocal trên thread A, operator chạy ở thread C hoặc E có thể không nhìn thấy giá trị đó. Thread pool còn tái sử dụng thread cho nhiều subscription, vì vậy ThreadLocal không được dọn đúng cách có thể làm lộ ngữ cảnh của request trước sang request sau.

ThreadLocal vẫn hữu ích cho thư viện imperative và các API cần đọc dữ liệu từ thread hiện tại. Nhưng trong reactive code, không nên coi nó là cơ chế truyền ngữ cảnh mặc định xuyên suốt pipeline.

## 2. Reactor Context gắn với subscription

Reactor Context là một cấu trúc key-value bất biến gắn với subscriber. Nó được truyền theo quá trình subscribe và có thể được đọc từ operator thông qua `deferContextual`.

Ví dụ:

```java
Mono<String> result = Mono.deferContextual(contextView -> {
    String requestClass =
        contextView.getOrDefault("request.class", "standard");

    return Mono.just("processing " + requestClass);
}).contextWrite(context -> context.put("request.class", "priority"));
```

`contextWrite` tạo một Context mới cho phần upstream của chain. `deferContextual` đọc Context tại thời điểm subscription, không phải tại thời điểm xây dựng publisher.

Điểm này quan trọng: Reactor Context không phải biến toàn cục. Mỗi subscription có thể mang một Context khác nhau, ngay cả khi nhiều subscription dùng chung cùng một publisher.

### 2.1 Vị trí của contextWrite ảnh hưởng đến operator nào nhìn thấy giá trị

Reactor Context lan truyền từ downstream về upstream trong quá trình subscribe. Vì vậy, `contextWrite` đặt ở cuối một đoạn chain có thể cung cấp giá trị cho `deferContextual` nằm phía trước nó.

```java
Mono<String> flow =
    Mono.deferContextual(ctx ->
        Mono.just(ctx.getOrDefault("tenant.tier", "standard"))
    )
    .map(tier -> "tier=" + tier)
    .contextWrite(ctx -> ctx.put("tenant.tier", "gold"));
```

Nếu đặt `contextWrite` ở một nhánh không nằm trong đường subscription của operator cần đọc, operator đó sẽ không thấy giá trị. Khi debug, hãy kiểm tra vị trí `contextWrite` trong chain thay vì giả định nó hoạt động giống một phép gán biến toàn cục.

### 2.2 Context bất biến

Các thao tác như `put` trả về Context mới. Chúng không sửa Context cũ.

```java
reactor.util.context.Context original =
    reactor.util.context.Context.empty();

reactor.util.context.Context withRequest =
    original.put("request.class", "priority");
```

Cách thiết kế bất biến giúp các subscription giữ được dữ liệu riêng và tránh một request ghi đè Context của request khác.

## 3. ThreadLocal và Reactor Context khác nhau thế nào?

| Tiêu chí | ThreadLocal | Reactor Context |
| --- | --- | --- |
| Gắn với | Thread | Subscriber/subscription |
| Phạm vi | Thread hiện tại | Reactive chain của subscription |
| Khi đổi thread | Không tự truyền | Tiếp tục truy cập được qua Reactor operators |
| Cách đọc | `ThreadLocal.get()` | `deferContextual` / `ContextView` |
| Cách ghi | `ThreadLocal.set()` | `contextWrite` |
| Rủi ro chính | Rò rỉ giữa tác vụ dùng chung thread | Đặt sai vị trí hoặc không truyền Context vào nhánh cần dùng |

Một ứng dụng có thể dùng cả hai cơ chế. Ví dụ, Reactor Context giữ request metadata trong reactive chain; một integration có thể tạm khôi phục giá trị tương ứng vào ThreadLocal khi gọi một thư viện imperative.

Việc khôi phục ThreadLocal phải có phạm vi rõ ràng và được dọn sau callback. Không tự đặt ThreadLocal trên thread worker rồi hy vọng Reactor tự xóa nó.

## 4. OpenTelemetry Context không phải Reactor Context

OpenTelemetry Context và Reactor Context đều là cấu trúc bất biến mang dữ liệu key-value, nhưng chúng là hai API khác nhau và phục vụ các mục đích khác nhau.

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| OpenTelemetry Context | Mang span hiện hành, baggage và context propagation | `io.opentelemetry.context.Context` |
| Reactor Context | Mang dữ liệu theo subscription qua các operator | `reactor.util.context.Context` |
| ThreadLocal | Lưu giá trị gắn với thread hiện tại | `ThreadLocal<T>` |

Không nên nhầm hai lớp cùng tên `Context`. Khi viết Java có cả hai API, nên dùng tên đầy đủ hoặc import có chọn lọc để tránh nhầm lẫn.

OpenTelemetry Context thường được kích hoạt trên thread bằng `makeCurrent()`. Trong reactive pipeline, một operator có thể chạy trên nhiều thread khác nhau. Nếu không có integration, gọi `Span.current()` ở operator sau khi đổi scheduler có thể trả về span không hợp lệ hoặc không phải span mong đợi.

## 5. Tích hợp OpenTelemetry với Reactor

Khi dùng Java agent hoặc instrumentation tương thích, OpenTelemetry có thể instrument các operator Reactor và truyền OpenTelemetry Context qua reactive chain. Cơ chế cụ thể phụ thuộc phiên bản agent, Reactor và instrumentation đang dùng.

Nếu integration đã hỗ trợ propagation, nên ưu tiên nó thay vì tự bọc từng operator. Điều này giảm nguy cơ tạo Scope lồng nhau sai, truyền Context trùng hoặc quên khôi phục Context.

Khi dùng SDK tự quản lý hoặc một pipeline không có Reactor instrumentation, ứng dụng có thể cần bridge tường minh giữa OpenTelemetry Context và Reactor Context. Bridge phải capture Context ở ranh giới đúng, lưu nó vào Reactor Context và kích hoạt lại trong callback cần gọi mã imperative hoặc OpenTelemetry API.

### 5.1 Ví dụ mang OpenTelemetry Context trong Reactor Context

Ví dụ sau minh họa một bridge thủ công cho một đoạn xử lý đồng bộ bên trong reactive pipeline:

```java
import io.opentelemetry.context.Scope;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

private static final Object OTEL_CONTEXT_KEY = "otel.context";

public Mono<Inventory> loadInventory(String sku) {
    io.opentelemetry.context.Context captured =
        io.opentelemetry.context.Context.current();

    return Mono.deferContextual(view -> {
        io.opentelemetry.context.Context otelContext =
            view.getOrDefault(OTEL_CONTEXT_KEY, captured);

        return Mono.fromCallable(() -> {
            try (Scope scope = otelContext.makeCurrent()) {
                return inventoryRepository.load(sku);
            }
        }).subscribeOn(Schedulers.boundedElastic());
    }).contextWrite(context ->
        context.put(OTEL_CONTEXT_KEY, captured)
    );
}
```

Trong ví dụ này:

- OpenTelemetry Context được capture khi phương thức được gọi, trong lúc request context mong muốn đang current.
- Context snapshot được lưu vào Reactor Context.
- `deferContextual` đọc snapshot tại thời điểm subscription.
- Callable có thể chạy trên bounded elastic worker.
- `makeCurrent()` kích hoạt OpenTelemetry Context trên worker trong lúc gọi repository.
- try-with-resources đóng Scope trên chính worker đó.

Đoạn ví dụ chỉ bọc phần gọi imperative đồng bộ. Nếu một operator khác ở phía sau cần `Span.current()`, operator đó cũng cần integration hoặc một vùng kích hoạt Context tương ứng. Không giữ Scope mở xuyên qua toàn bộ reactive chain.

### 5.2 Khi nào không cần bridge thủ công?

Nếu Java agent hoặc framework đã hỗ trợ propagation qua Reactor, không nên thêm bridge thủ công cho cùng chain nếu chưa xác minh hành vi. Bridge trùng có thể tạo các Scope lồng nhau không cần thiết hoặc làm Context bị ghi đè.

Trước khi tự viết bridge, hãy kiểm tra:

- Agent có nạp Reactor instrumentation không.
- Phiên bản Reactor đang dùng có nằm trong phạm vi hỗ trợ không.
- Trace ID có được giữ qua `publishOn` và `subscribeOn` không.
- Span con có đúng parent sau khi đổi scheduler không.
- Log trong các operator có trace ID/span ID đúng không.

## 6. Baggage trong Reactor Context

Baggage là dữ liệu OpenTelemetry có thể được truyền xuyên dịch vụ khi propagator tương ứng được cấu hình. Reactor Context chỉ giúp giữ OpenTelemetry Context trong reactive chain; nó không tự biến dữ liệu tùy ý thành baggage.

Ví dụ, capture OpenTelemetry Context đang chứa baggage rồi đưa Context đó vào Reactor Context. Khi Context được kích hoạt lại trên worker, `Baggage.current()` có thể đọc được baggage tương ứng.

Không đưa toàn bộ Reactor Context vào baggage. Reactor Context có thể chứa đối tượng nội bộ, dữ liệu lớn hoặc thông tin không được phép gửi qua network. Chỉ chọn các key-value nhỏ, đã được kiểm tra và thực sự cần truyền xuyên dịch vụ.

## 7. ThreadLocal accessor và Micrometer Context Propagation

Một số thư viện imperative vẫn cần đọc ThreadLocal, trong khi ứng dụng chạy bằng Reactor. Micrometer Context Propagation cung cấp cơ chế đăng ký accessor để capture giá trị từ ThreadLocal và khôi phục chúng từ Context phù hợp.

Với Reactor, việc tích hợp phụ thuộc phiên bản Reactor và thư viện context propagation. Reactor có các cơ chế hỗ trợ context propagation, bao gồm chế độ automatic propagation khi được bật. Cần kiểm tra version compatibility và cách bật trong tài liệu của phiên bản đang triển khai.

Các khái niệm cần phân biệt:

- **ThreadLocalAccessor:** mô tả cách đọc, ghi và xóa một giá trị ThreadLocal.
- **ContextRegistry:** nơi đăng ký các accessor cần tham gia propagation.
- **Reactor Context:** nơi giữ giá trị theo subscription.
- **Automatic context propagation:** khôi phục các giá trị đã đăng ký vào ThreadLocal quanh các callback được hỗ trợ.

Automatic propagation không có nghĩa mọi ThreadLocal trong JVM đều được sao chép tự động. Chỉ những accessor đã đăng ký và những điểm tích hợp được hỗ trợ mới tham gia cơ chế.

Với OpenTelemetry, hãy ưu tiên Java agent hoặc integration chính thức tương thích. Nếu tự xây dựng bridge bằng Micrometer, cần tránh đăng ký hai cơ chế cùng quản lý OpenTelemetry Context mà không hiểu rõ thứ tự và phạm vi hoạt động.

## 8. contextCapture và contextWrite

Hai cơ chế này có mục đích khác nhau:

| API | Mục đích |
| --- | --- |
| `contextWrite(...)` | Ghi hoặc biến đổi Reactor Context cho phần upstream |
| `deferContextual(...)` | Đọc Reactor Context tại thời điểm subscription |
| `contextCapture()` | Capture các giá trị từ ThreadLocal accessor đã đăng ký vào Reactor Context tại thời điểm subscribe |
| `Context.wrap(...)` của OpenTelemetry | Kích hoạt một OpenTelemetry Context trong callback hoặc tác vụ |

`contextCapture()` không giống `Context.wrap(...)`. Một cái làm việc với cơ chế context propagation của Reactor/Micrometer; cái còn lại của OpenTelemetry bọc callback để kích hoạt OpenTelemetry Context.

Nếu dùng automatic propagation của Reactor, hãy xác định liệu `contextCapture()` còn cần thiết cho trường hợp cụ thể hay không. Không thêm mọi API cùng lúc theo kiểu phòng ngừa vì có thể tạo nhiều lớp capture/restore khó debug.

## 9. Tránh dùng ThreadLocal trực tiếp trong operator

Ví dụ sau không an toàn nếu pipeline có thể đổi thread:

```java
private static final ThreadLocal<String> REQUEST_CLASS =
    new ThreadLocal<>();

Mono<String> flow = Mono.just("start")
    .publishOn(Schedulers.parallel())
    .map(value -> value + ":" + REQUEST_CLASS.get());
```

Thread chạy `map` có thể khác thread đã gọi `REQUEST_CLASS.set(...)`. Kết quả có thể là `null` hoặc một giá trị không thuộc request hiện tại nếu thread pool bị rò rỉ dữ liệu.

Với dữ liệu chỉ cần trong reactive chain, dùng Reactor Context:

```java
Mono<String> flow = Mono.deferContextual(ctx ->
    Mono.just("request=" + ctx.get("request.class"))
)
.publishOn(Schedulers.parallel())
.contextWrite(ctx -> ctx.put("request.class", "priority"));
```

Nếu một thư viện imperative bắt buộc dùng ThreadLocal, tích hợp accessor/context propagation hoặc bọc đúng callback thay vì đọc ThreadLocal trực tiếp trong operator.

## 10. Lỗi thường gặp khi truyền Context qua Reactor

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Trace ID mất sau `publishOn` | OpenTelemetry Context không được bridge qua Reactor | Bật instrumentation phù hợp hoặc dùng bridge đã kiểm chứng |
| ThreadLocal trả về null ở operator | Operator chạy trên thread khác | Dùng Reactor Context hoặc accessor |
| Request sau đọc nhầm giá trị ThreadLocal | Không dọn ThreadLocal trên worker | Dùng cơ chế capture/restore có quản lý |
| `deferContextual` không thấy key | `contextWrite` đặt sai vị trí hoặc nhánh subscription khác | Kiểm tra hướng truyền Context và vị trí operator |
| Span con có parent sai | OpenTelemetry Context bị mất hoặc bị ghi đè | Kiểm tra Context snapshot và integration Reactor |
| Baggage không đến dịch vụ đích | Chỉ lưu trong Reactor Context nhưng không inject qua propagator | Cấu hình baggage propagator và kiểm tra header |
| Span bị tạo nhiều lần | Agent và bridge thủ công cùng instrument | Xác định một cơ chế propagation chính |
| Context tồn tại sau khi task hoàn tất | Scope không được đóng hoặc ThreadLocal accessor không khôi phục | Dùng try-with-resources và kiểm tra cleanup |

## 11. Kiểm tra end-to-end trong Spring WebFlux

Một bài kiểm tra nên đi qua ít nhất một scheduler boundary:

1. Gửi HTTP request đến endpoint WebFlux.
2. Xác nhận server span được tạo.
3. Đọc trace ID trong một operator trước khi đổi scheduler.
4. Dùng `publishOn` hoặc `subscribeOn` để chuyển thread.
5. Kiểm tra OpenTelemetry Context vẫn được kích hoạt trong callback sau khi đổi thread.
6. Gọi một HTTP client hoặc database operation đã instrument.
7. Xác nhận span con có đúng parent.
8. Ghi một log trong callback và kiểm tra trace ID/span ID.
9. Gửi nhiều request đồng thời để phát hiện Context bị lẫn giữa subscription.
10. Kiểm tra sau khi hoàn tất không có ThreadLocal hoặc Scope bị rò rỉ.

Không chỉ kiểm tra một request tuần tự. Lỗi Context thường xuất hiện khi nhiều subscription chạy đồng thời hoặc worker thread được tái sử dụng.

## 12. Nguyên tắc thiết kế

- Dùng Reactor Context cho dữ liệu gắn với reactive subscription.
- Dùng ThreadLocal cho thư viện imperative có phạm vi thread rõ ràng.
- Dùng OpenTelemetry Context để mang span, baggage và tracing metadata.
- Dùng agent/instrumentation tương thích để propagation qua Reactor khi có thể.
- Chỉ xây dựng bridge thủ công khi xác định rõ điểm capture và điểm kích hoạt.
- Không giữ Scope mở xuyên qua reactive chain hoặc qua nhiều thread.
- Không giả định `publishOn` và `subscribeOn` tự truyền ThreadLocal.
- Không sao chép toàn bộ Reactor Context vào baggage.
- Kiểm tra concurrent subscriptions và thread reuse.
- Giữ một cơ chế sở hữu việc khôi phục OpenTelemetry Context để tránh bridge trùng.

Reactor Context giúp dữ liệu ngữ cảnh đi theo subscription thay vì phụ thuộc vào thread cố định. ThreadLocal vẫn cần cho các API imperative, còn OpenTelemetry Context mang thông tin tracing. Khi tích hợp đúng ba cơ chế, ứng dụng Java/Spring Boot có thể đổi scheduler mà vẫn giữ trace parent, baggage và log correlation chính xác, đồng thời tránh Context leakage giữa các request.
