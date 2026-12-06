# Đóng Scope trên đúng luồng và theo đúng thứ tự

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vai trò của `Context`, current context và `Scope` trong OpenTelemetry Java.
- Phân biệt việc kích hoạt một span với việc kết thúc span.
- Đóng `Scope` trên đúng thread và theo thứ tự lồng nhau ngược với thứ tự mở.
- Dùng try-with-resources để khôi phục context an toàn khi có exception hoặc return sớm.
- Truyền context qua executor và callback bất đồng bộ mà không chuyển `Scope` giữa các thread.
- Phát hiện context leakage trong thread pool và kiểm thử việc khôi phục context.

## Bối cảnh

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`. Module hướng dẫn tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot để thu thập traces, metrics và logs có ngữ cảnh thống nhất. Trong cùng một request, nhiều span có thể lần lượt trở thành current span. Việc kích hoạt và khôi phục current context đúng cách giúp các span con có đúng parent, đồng thời ngăn context của request này rò sang request khác.

Trong Java, OpenTelemetry thường lưu current context gắn với luồng thực thi hiện tại. Khi gọi `makeCurrent()`, một `Scope` được trả về để đánh dấu phạm vi mà context mới đang hoạt động. Khi đóng Scope, context trước đó được khôi phục. Nếu Scope bị quên đóng, đóng sai thread hoặc đóng sai thứ tự, các lời gọi tiếp theo có thể nhìn thấy span không đúng, đặc biệt trong ứng dụng server dùng thread pool.

## 1. Context, current context và Scope

### 1.1. Context lưu ngữ cảnh thực thi

`Context` là một đối tượng bất biến dùng để truyền dữ liệu ngữ cảnh qua các lời gọi trong cùng một luồng xử lý. OpenTelemetry dùng Context để mang thông tin như current span và các giá trị context khác.

`Context.current()` trả về context hiện hành tại điểm gọi. Nếu đang xử lý bên trong một span đã được kích hoạt, current context thường chứa span đó. Khi tạo span mới bằng `tracer.spanBuilder(...).startSpan()`, OpenTelemetry mặc định lấy current context làm parent nếu không chỉ định parent khác.

Context là bất biến: thêm hoặc thay một giá trị sẽ tạo Context mới. Việc tạo Context mới chưa làm nó trở thành current context. Muốn kích hoạt Context đó trong phạm vi thực thi hiện tại, gọi `makeCurrent()`.

### 1.2. Scope kích hoạt và khôi phục Context

`Context.makeCurrent()` kích hoạt context trên luồng thực thi hiện tại và trả về một `Scope`. Khi gọi `Scope.close()`, OpenTelemetry khôi phục context đã active trước khi Scope được mở.

Có thể hình dung:

1. Context A đang current.
2. Kích hoạt Context B; B trở thành current.
3. Đóng Scope của B; A được khôi phục.

Scope quản lý phạm vi kích hoạt context. Nó không phải span và không tự kết thúc span. `Span.end()` kết thúc vòng đời span; `Scope.close()` khôi phục context trước đó. Hai thao tác có mục đích riêng và thường đều cần được thực hiện.

### 1.3. Current context thường gắn với thread

Trong cấu hình Java thông thường, current context được lưu theo thread thông qua cơ chế Context Storage. Vì vậy, khi một thread kích hoạt context, thread khác không tự động nhìn thấy context đó.

Điều này quan trọng trong ứng dụng Spring Boot vì request có thể đi qua servlet thread, executor, scheduler hoặc callback. Khi công việc chuyển thread, cần propagation để context được capture ở nơi gửi và kích hoạt trong nơi thực thi. Không chuyển đối tượng Scope sang thread khác để đóng ở đó.

## 2. Quy tắc đóng Scope

Có ba quy tắc thực hành cần giữ:

1. **Đóng trên đúng thread đã mở Scope.** Scope đại diện cho việc kích hoạt context trên thread hiện tại; không mở ở thread A rồi đóng ở thread B.
2. **Đóng theo thứ tự LIFO.** Nếu mở Scope ngoài rồi mở Scope trong, phải đóng Scope trong trước, sau đó mới đóng Scope ngoài.
3. **Đóng ở mọi đường thoát.** Thành công, exception, `return` sớm hoặc nhánh điều kiện đều phải đi qua cơ chế đóng Scope.

Try-with-resources là cách dễ kiểm soát nhất vì Java tự gọi `close()` khi rời khỏi khối, kể cả khi có exception hoặc return.

## 3. Dùng try-with-resources cho một span

Ví dụ tạo và kích hoạt span:

```java
Span span = tracer.spanBuilder("order.validate").startSpan();
try {
    try (Scope scope = span.makeCurrent()) {
        validateOrder(order);
    }
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
```

Trình tự diễn ra như sau:

- `startSpan()` tạo span nhưng chưa tự kích hoạt nó làm current.
- `span.makeCurrent()` kích hoạt span và trả về Scope.
- Khi khối try kết thúc, Scope tự đóng và context trước đó được khôi phục.
- Nếu có exception, khối catch xử lý lỗi; khối finally vẫn chạy.
- `span.end()` kết thúc span dù thao tác thành công hay thất bại.

Trong ví dụ, Scope được đóng trước khi khối `finally` kết thúc span. Đây là thứ tự rõ ràng: kết thúc phạm vi current context, sau đó hoàn tất vòng đời span. `span.end()` không thay thế `Scope.close()`.

### 3.1. Return sớm vẫn đóng Scope

Try-with-resources xử lý cả return:

```java
Span span = tracer.spanBuilder("order.check").startSpan();
try {
    try (Scope scope = span.makeCurrent()) {
        if (order == null) {
            return CheckResult.invalid();
        }
        return performCheck(order);
    }
} finally {
    span.end();
}
```

Khi Java thực hiện `return`, tài nguyên trong try-with-resources được đóng trước khi phương thức trả về. Khối `finally` cũng được thực thi, do đó cả Scope và span đều được dọn dẹp.

### 3.2. Không chỉ dựa vào finally để đóng thủ công

Có thể dùng `finally` để gọi `scope.close()`, nhưng phải bảo đảm Scope đã được tạo thành công và biến có thể truy cập trong finally. Cách này dễ phát sinh nhánh null hoặc quên đóng khi cấu trúc code thay đổi. Try-with-resources thể hiện rõ quyền sở hữu tài nguyên và giảm lỗi.

## 4. Đóng Scope theo thứ tự lồng nhau

Một request có thể có server span, business span và các span con. Mỗi lần kích hoạt span hoặc Context mới, hãy coi Scope như một stack frame.

Ví dụ hai Scope lồng nhau:

```java
try (Scope requestScope = requestContext.makeCurrent()) {
    handleRequest();

    try (Scope businessScope = businessContext.makeCurrent()) {
        executeBusinessStep();
    }

    continueRequestWork();
}
```

Thứ tự:

1. `requestScope` mở; request context trở thành current.
2. `businessScope` mở; business context trở thành current.
3. `businessScope` đóng; request context được khôi phục.
4. `requestScope` đóng; context có trước request được khôi phục.

Đây là thứ tự LIFO (last in, first out). Scope mở sau phải đóng trước. Nếu đóng Scope ngoài khi Scope trong vẫn còn active, stack context có thể bị khôi phục sai và các thao tác sau không còn thấy current context như mong đợi.

### 4.1. Span cha và span con

Ví dụ thực tế hơn với hai span:

```java
Span parent = tracer.spanBuilder("order.submit").startSpan();
try {
    try (Scope parentScope = parent.makeCurrent()) {
        Span child = tracer.spanBuilder("order.reserve").startSpan();
        try {
            try (Scope childScope = child.makeCurrent()) {
                inventoryService.reserve(order);
            }
        } catch (RuntimeException error) {
            child.recordException(error);
            child.setStatus(StatusCode.ERROR);
            throw error;
        } finally {
            child.end();
        }
    }
} finally {
    parent.end();
}
```

Khi `child` được tạo trong lúc `parentScope` đang active, child mặc định kế thừa parent context. `childScope` đóng trước, khôi phục parent context; sau đó `parentScope` đóng, khôi phục context trước request. Mỗi span được end riêng.

Trong code production, có thể đóng gói mẫu này vào helper hoặc dùng instrumentation abstraction để tránh lặp. Dù dùng cách nào, nguyên tắc đóng Scope theo thứ tự mở vẫn giữ nguyên.

## 5. Vì sao phải đóng trên đúng thread?

Scope thay đổi current context của thread đã gọi `makeCurrent()`. Nếu tạo Scope ở thread A nhưng đóng trên thread B, thao tác close không thể khôi phục đúng trạng thái của thread A. Hành vi cụ thể phụ thuộc Context Storage, nhưng việc đóng sai thread vi phạm contract của Scope và có thể để lại context không đúng.

Ví dụ không nên làm:

```java
Scope scope = span.makeCurrent();
executor.execute(() -> scope.close()); // Sai: close ở thread khác
```

Không truyền Scope vào callback, queue hoặc task để đóng sau. Thay vào đó, truyền Context đã capture và tạo Scope mới bên trong callback khi callback chạy.

## 6. Truyền Context qua executor

Khi submit một tác vụ bất đồng bộ, capture Context hiện tại tại nơi submit. Dùng `Context.wrap(...)` để kích hoạt context đó trong lúc callback chạy và khôi phục context của worker sau khi callback kết thúc.

```java
Context parentContext = Context.current();

executor.execute(parentContext.wrap(() -> {
    Span span = tracer.spanBuilder("order.recalculate").startSpan();
    try {
        try (Scope scope = span.makeCurrent()) {
            recalculationService.recalculate(orderId);
        }
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
        throw error;
    } finally {
        span.end();
    }
}));
```

`parentContext.wrap(...)` bao quanh callback, không chuyển Scope đang mở từ thread gửi sang worker. Khi callback bắt đầu, Context đã capture được kích hoạt trên worker; khi callback kết thúc, wrapper khôi phục context trước đó của worker. Scope của span `order.recalculate` lại được mở và đóng ngay bên trong callback trên cùng worker thread.

### 6.1. Thread pool và context leakage

Thread pool tái sử dụng worker thread cho nhiều task. Nếu task trước quên đóng Scope, task tiếp theo có thể nhìn thấy span hoặc context của task trước. Hậu quả có thể gồm:

- Span mới bị gắn nhầm parent.
- Trace ID của request trước xuất hiện trong log của request sau.
- Các metric hoặc log được ghi với context sai.
- Lỗi khó tái hiện vì phụ thuộc worker thread nào được tái sử dụng.

Try-with-resources trong từng callback và Context wrapper ở ranh giới executor giúp ngăn vấn đề này. Không lưu `Context.current()` vào biến static rồi dùng làm context mặc định cho mọi task.

### 6.2. CompletableFuture và callback

Với `CompletableFuture`, callback có thể chạy trên thread khác tùy executor và thời điểm hoàn tất future. Capture context trước khi đăng ký callback và wrap callback bằng Context tương ứng.

```java
Context parentContext = Context.current();

return CompletableFuture.supplyAsync(
    parentContext.wrapSupplier(() -> loadOrder(orderId)),
    executor);
```

`wrapSupplier` kích hoạt context đã capture trong lúc supplier chạy rồi khôi phục context của thread thực thi. Với các callback `thenApply`, `thenAccept` hoặc `whenComplete`, áp dụng wrapper tương ứng cho functional interface và kiểm tra executor thực tế mà callback sử dụng.

Nếu Java agent hoặc framework đã instrument CompletableFuture/executor đang dùng, hãy kiểm tra trace thực tế trước khi thêm wrapper thủ công. Tránh propagation hai lần hoặc tự tạo parent context khác với context mà framework đã quản lý.

### 6.3. Context propagation không kéo dài vòng đời span cha

Capture Context chỉ giữ tham chiếu đến ngữ cảnh và span context; nó không làm span cha tiếp tục mở lâu hơn. Nếu request kết thúc trước khi background task hoàn thành, span cha có thể đã end khi span công việc bắt đầu hoặc kết thúc.

Với công việc thực sự là phần tiếp nối đồng bộ của request, hãy thiết kế lifecycle để parent tồn tại trong khoảng cần thiết nếu kiến trúc cho phép. Với job độc lập hoặc được xử lý lâu sau request, cân nhắc tạo trace/job span riêng và dùng span link để biểu diễn quan hệ với request đã khởi tạo công việc. Không giữ Scope của request mở qua một khoảng thời gian dài chỉ để duy trì quan hệ parent.

## 7. Context trong Spring và reactive code

### 7.1. Spring MVC và servlet thread

Trong Spring MVC đồng bộ, request thường được xử lý trên một thread trong suốt lời gọi controller/service. Java agent hoặc Spring Observation có thể tự quản lý span và propagation cho các framework được hỗ trợ. Khi thêm instrumentation thủ công, dùng Scope cục bộ và đóng trong cùng phương thức hoặc callback.

### 7.2. `@Async`, scheduler và executor

Các phương thức `@Async`, scheduled task hoặc executor có thể chạy trên thread khác. Kiểm tra tích hợp propagation của phiên bản Spring Boot/agent đang dùng. Nếu cần propagation thủ công, capture Context trước khi submit và wrap tác vụ. Không chuyển Scope từ thread gọi sang thread worker.

### 7.3. Spring WebFlux và Reactor

Reactive pipeline có thể đổi thread trong quá trình subscribe, publishOn hoặc subscribeOn. Context của Reactor và OpenTelemetry Context là hai cơ chế khác nhau; không giả định ThreadLocal context tự đi theo signal khi pipeline đổi scheduler.

Ưu tiên tích hợp Reactor/OpenTelemetry được hỗ trợ bởi phiên bản agent hoặc framework. Nếu phải bridge thủ công, hãy dùng cơ chế propagation tương thích với Reactor Context và bảo đảm Scope chỉ active trong callback đồng bộ trên thread đang thực thi callback. Không giữ Scope mở từ lúc khai báo pipeline đến khi pipeline hoàn tất trên một thread khác.

## 8. Phân biệt Scope với Span lifecycle

Scope và Span có vòng đời liên quan nhưng độc lập:

| Thao tác | Tác dụng | Có thay thế thao tác kia không? |
|---|---|---|
| `span.startSpan()` | Tạo span mới | Không tự kích hoạt span làm current. |
| `span.makeCurrent()` | Kích hoạt span qua Context và trả Scope | Không kết thúc span. |
| `scope.close()` | Khôi phục context trước đó | Không gọi `span.end()`. |
| `span.end()` | Đánh dấu span hoàn tất | Không tự đóng Scope đang mở. |

Một span có thể được tạo nhưng không bao giờ được kích hoạt làm current; trường hợp đó vẫn cần `end()`. Ngược lại, một Context có thể được kích hoạt bằng Scope mà không tạo span mới. Khi dùng span thủ công, thường cần cả hai thao tác: đóng Scope và kết thúc span.

## 9. Những lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Span con có parent không đúng | Context trước đó chưa được khôi phục hoặc Scope bị đóng sai thứ tự. | Dùng try-with-resources; kiểm tra các Scope lồng nhau. |
| Request sau có trace ID của request trước | Scope bị quên đóng trong thread pool. | Bảo đảm mọi đường thoát đóng Scope; thêm test tái sử dụng worker. |
| Context mất sau khi submit executor | Chưa capture/wrap Context. | Capture Context tại nơi submit và wrap callback. |
| Đóng Scope gây trạng thái không nhất quán | Close trên thread khác hoặc close ngoài thứ tự. | Scope phải được đóng trên thread mở và theo LIFO. |
| Current context vẫn giữ span sau khi thao tác hoàn tất | Scope chưa đóng. | Dùng try-with-resources cho mọi lần `makeCurrent()`. |
| Span không xuất hiện dù Scope đã đóng | Span chưa được `end()` hoặc SDK/sampler không ghi span. | Kiểm tra lifecycle span, sampler và exporter riêng biệt. |
| Reactive trace bị đứt khi đổi scheduler | Thread-local context không theo Reactor signal. | Dùng integration propagation tương thích Reactor. |

Khi chẩn đoán, phân biệt lỗi context propagation với lỗi export. Scope đóng sai có thể làm parent/context sai ngay trong ứng dụng; exporter lỗi thường khiến span không đến backend dù instrumentation đã tạo span.

## 10. Kiểm thử Scope và Context

Kiểm thử cần xác minh context được khôi phục, không chỉ xác minh span đã được tạo.

### 10.1. Kiểm thử khôi phục context

Quy trình test:

1. Ghi lại `Context.current()` trước khi mở Scope.
2. Kích hoạt một Context khác.
3. Xác nhận current context là context mới trong phạm vi Scope.
4. Đóng Scope.
5. Xác nhận context ban đầu được khôi phục.

Có thể dùng `ContextKey<String>` trong test để phân biệt các context mà không cần phụ thuộc backend telemetry.

### 10.2. Kiểm thử Scope lồng nhau

Mở Scope A, sau đó Scope B. Xác nhận B current; đóng B và xác nhận A current; đóng A và xác nhận context ban đầu current. Thử cả nhánh thành công, exception và return sớm để xác minh try-with-resources luôn đóng đúng thứ tự.

### 10.3. Kiểm thử thread pool

Dùng executor một worker để hai task lần lượt chạy trên cùng thread. Task thứ nhất kích hoạt context A và kết thúc; task thứ hai phải thấy context nền của worker, không thấy A. Lặp lại với task ném exception để xác nhận wrapper và Scope đều khôi phục context.

### 10.4. Kiểm thử parent propagation

Tạo parent span, capture Context, submit callback đã wrap và tạo child span trong callback. Xác nhận child có trace ID của parent và parent span ID đúng. Nếu công việc outlive request, kiểm tra lại quyết định lifecycle hoặc link theo thiết kế.

## 11. Quy trình áp dụng trong ứng dụng Java/Spring Boot

1. **Xác định nơi tạo span.** Ghi rõ Java agent, Spring Observation hay mã OpenTelemetry API sở hữu từng span.
2. **Mở Scope ngay trước công việc cần current context.** Không mở sớm hơn mức cần thiết.
3. **Dùng try-with-resources.** Bảo đảm Scope đóng khi return hoặc exception.
4. **Giữ cấu trúc lồng nhau.** Scope trong đóng trước Scope ngoài.
5. **Kết thúc span riêng.** Gọi `span.end()` trong `finally` hoặc lifecycle tương đương.
6. **Tại ranh giới thread, capture Context.** Wrap callback hoặc dùng integration propagation được hỗ trợ.
7. **Không chuyển Scope giữa thread.** Mỗi callback mở và đóng Scope của chính nó.
8. **Kiểm thử thread reuse.** Bảo đảm context của request trước không rò sang task sau.
9. **Đánh giá async lifecycle.** Nếu task outlive request, xem xét span link hoặc trace/job riêng.

## 12. Những nhầm lẫn thường gặp

- **Đóng Scope cũng kết thúc span.** Scope chỉ khôi phục Context; span cần `end()` riêng.
- **Kết thúc span tự khôi phục Context.** `span.end()` không thay thế `Scope.close()`.
- **Có thể đóng Scope ở bất kỳ thread nào.** Scope phải được đóng trên thread đã kích hoạt nó.
- **Các Scope lồng nhau có thể đóng theo bất kỳ thứ tự nào.** Phải đóng theo LIFO.
- **Context tự truyền qua mọi executor.** Cần agent/framework instrumentation hoặc capture và wrap callback.
- **Có thể giữ Scope mở cho đến khi future hoàn tất.** Scope gắn với thread hiện tại; hãy kích hoạt context trong callback thực thi.
- **Thread pool tự xóa context sau mỗi task.** Nếu Scope không được đóng, context có thể rò sang task sau.
- **Capture Context làm span cha tiếp tục sống.** Capture chỉ truyền ngữ cảnh; nó không kéo dài lifecycle span.

## 13. Checklist tự đánh giá

- [ ] Tôi giải thích được Context, current context và Scope.
- [ ] Tôi biết `makeCurrent()` kích hoạt Context và `close()` khôi phục context trước đó.
- [ ] Mỗi Scope được đóng trên đúng thread đã mở.
- [ ] Các Scope lồng nhau được đóng theo thứ tự LIFO.
- [ ] Tôi dùng try-with-resources để xử lý exception và return sớm.
- [ ] Tôi gọi `span.end()` riêng với việc đóng Scope.
- [ ] Tôi capture/wrap Context khi chuyển sang executor hoặc callback.
- [ ] Tôi không chuyển Scope đang mở sang thread khác.
- [ ] Tôi kiểm tra context leakage khi thread pool tái sử dụng worker.
- [ ] Tôi hiểu Context propagation không kéo dài vòng đời span cha.

## Kết luận

`Context` mang ngữ cảnh của quá trình xử lý; `makeCurrent()` kích hoạt Context trên thread hiện tại và trả về `Scope`; `Scope.close()` khôi phục context trước đó. Để trace có quan hệ parent-child chính xác và không rò context giữa request, mỗi Scope phải được đóng trên đúng thread, theo thứ tự LIFO và trên mọi đường thoát. Try-with-resources là cách rõ ràng để bảo đảm điều đó. Khi công việc chuyển sang executor hoặc callback, hãy capture và propagate Context rồi mở Scope mới ngay trong callback; không chuyển Scope đang mở giữa các thread. Cuối cùng, luôn quản lý `span.end()` riêng vì đóng Scope và kết thúc span là hai trách nhiệm khác nhau.
