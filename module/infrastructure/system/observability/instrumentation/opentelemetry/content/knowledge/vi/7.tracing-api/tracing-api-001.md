# TracerProvider, Tracer và SpanBuilder

OpenTelemetry Tracing API cung cấp các đối tượng để ứng dụng mô tả một hoạt động đang diễn ra. `TracerProvider` quản lý việc tạo tracer; `Tracer` là điểm vào để tạo span trong một instrumentation scope; `SpanBuilder` cấu hình quan hệ và metadata ban đầu trước khi tạo span. Sau khi span được kết thúc, SDK xử lý nó qua sampler và span processors để có thể xuất đến Collector.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, API truy vết giúp ứng dụng Java/Spring Boot bổ sung ngữ cảnh nghiệp vụ vào traces được tạo bởi instrumentation thư viện. Bài này tập trung vào trách nhiệm của ba thành phần, cách tạo span đúng quan hệ cha-con, lựa chọn span kind, thêm attributes/events/links và quản lý vòng đời span.

## 1. Từ TracerProvider đến Span

Luồng tạo span có thể hình dung theo các bước:

1. Ứng dụng nhận một đối tượng `OpenTelemetry` đã được cấu hình.
2. `TracerProvider` cung cấp `Tracer` gắn với một instrumentation scope.
3. `Tracer` tạo `SpanBuilder` cho một hoạt động cụ thể.
4. `SpanBuilder` nhận cấu hình như parent, span kind, attributes và links.
5. `startSpan()` tạo span; mã ứng dụng có thể đặt span vào context bằng `makeCurrent()`.
6. Khi hoạt động hoàn tất, gọi `end()` để span được chuyển đến pipeline xử lý của SDK.

```mermaid
flowchart TD
    A[OpenTelemetry] --> B[TracerProvider]
    B --> C[Tracer: instrumentation scope]
    C --> D[SpanBuilder]
    D --> E[Parent / kind / attributes / links]
    E --> F[startSpan]
    F --> G[Span]
    G --> H[makeCurrent and execute operation]
    H --> I[end]
    I --> J[SpanProcessor]
    J --> K[Exporter]
    K --> L[OpenTelemetry Collector]
```

`TracerProvider`, `Tracer` và `SpanBuilder` thuộc API tạo telemetry. Chúng không tự quyết định địa chỉ Collector hoặc cách gửi mạng. Việc ghi nhận và export phụ thuộc SDK provider, sampler, span processor và exporter được cấu hình trong tiến trình.

## 2. TracerProvider: điểm quản lý tracer

`TracerProvider` cung cấp tracer cho các thư viện hoặc phần mã muốn instrument. Trong SDK Java, `SdkTracerProvider` là phần triển khai của API provider; nó quản lý Resource, sampler, span processors, span limits và pipeline xử lý span.

Thông thường, ứng dụng không cần tạo một provider cho mỗi lớp. Một SDK instance dùng chung cho tiến trình có thể cung cấp tracer cho nhiều instrumentation scope. Nếu dùng Spring Boot starter hoặc Java agent, cơ chế đó thường đã tạo provider. Mã ứng dụng nên lấy tracer từ `OpenTelemetry` đang được quản lý, tránh tự tạo provider thứ hai.

### 2.1. Instrumentation scope

Mỗi tracer gắn với một instrumentation scope, thường đại diện cho thư viện hoặc module tạo telemetry. Scope giúp backend biết span được tạo từ thành phần nào. Khi lấy tracer, nên dùng tên ổn định và có thể kèm phiên bản instrumentation:

```java
Tracer tracer = openTelemetry.getTracer(
    "com.example.checkout",
    "2.8.0"
);
```

Tên scope không phải `service.name`. `service.name` thuộc Resource và định danh dịch vụ phát ra telemetry; instrumentation scope định danh thư viện hoặc module tạo span. Nếu nhiều module trong cùng một service cùng instrument, chúng có thể dùng các scope name riêng nhưng vẫn dùng chung Resource.

### 2.2. Lấy tracer từ TracerProvider

Có thể lấy tracer qua facade `OpenTelemetry` hoặc trực tiếp từ `TracerProvider`:

```java
TracerProvider tracerProvider = openTelemetry.getTracerProvider();
Tracer tracer = tracerProvider.get("com.example.checkout", "2.8.0");
```

Trong ứng dụng thông thường, `openTelemetry.getTracer(...)` là cách ngắn gọn và dễ đọc. Cách truy cập provider trực tiếp hữu ích khi cần làm rõ ranh giới giữa API tổng thể và tracing API. Cả hai cách cần dùng cùng SDK instance đã được cấu hình.

## 3. Tracer: tạo SpanBuilder

`Tracer` là factory cho spans thuộc cùng instrumentation scope. Phương thức thường dùng là `spanBuilder(String spanName)`. Tên span nên mô tả hoạt động, ổn định và dễ nhóm trong backend.

Ví dụ tên span tốt:

- `checkout.validate`
- `inventory.reserve`
- `payment.authorize`
- `cache.lookup`

Tránh đưa giá trị thay đổi theo từng request vào tên span như `payment.authorize.order-93842`. Dùng attributes để lưu metadata cần điều tra, đồng thời tuân theo chính sách bảo vệ dữ liệu và giới hạn cardinality.

Một tracer có thể tạo nhiều span trong suốt vòng đời ứng dụng. Không tạo tracer mới cho mỗi request; hãy lấy tracer một lần trong constructor hoặc bean và tái sử dụng.

## 4. SpanBuilder: cấu hình span trước khi tạo

`SpanBuilder` cho phép mô tả quan hệ và thông tin ban đầu của span. Những cấu hình thường dùng gồm:

| Cấu hình | Ý nghĩa | Khi dùng |
|---|---|---|
| `setParent(Context)` | Chỉ định context cha | Khi context cần được truyền rõ ràng |
| `setNoParent()` | Tạo span gốc, không kế thừa parent hiện hành | Bắt đầu một trace độc lập có chủ đích |
| `setSpanKind(...)` | Phân loại vai trò span | Server, client, producer, consumer hoặc internal |
| `setAttribute(...)` | Gắn thuộc tính ban đầu | Metadata ổn định, có ý nghĩa với hoạt động |
| `addLink(...)` | Liên kết span với một span context khác | Fan-in, batch hoặc quan hệ không phải parent-child |
| `setStartTimestamp(...)` | Đặt thời điểm bắt đầu đã biết | Khi instrumentation tạo span sau khi hoạt động thực tế đã bắt đầu |
| `startSpan()` | Tạo span theo cấu hình | Khi đã hoàn tất cấu hình ban đầu |

SpanBuilder chỉ cấu hình và tạo span. Nó không tự chạy công việc nghiệp vụ và cũng không tự làm span trở thành current span.

### 4.1. Parent và context

Mặc định, SpanBuilder sử dụng context hiện hành làm parent. Vì vậy, nếu một span đang được đặt vào context bằng `makeCurrent()`, span mới được tạo trong phạm vi đó thường trở thành span con.

```java
Span parent = tracer.spanBuilder("checkout.process").startSpan();
try (Scope parentScope = parent.makeCurrent()) {
    Span child = tracer.spanBuilder("checkout.validate").startSpan();
    try (Scope childScope = child.makeCurrent()) {
        validateOrder(order);
    } finally {
        child.end();
    }
} finally {
    parent.end();
}
```

Nếu cần chỉ định parent rõ ràng, có thể truyền context:

```java
Context parentContext = Context.current();
Span child = tracer.spanBuilder("inventory.reserve")
    .setParent(parentContext)
    .startSpan();
```

`setNoParent()` dùng khi thực sự muốn tạo root span độc lập, ví dụ một tác vụ nền không có quan hệ với context hiện hành. Không dùng `setNoParent()` chỉ để sửa trace bị đứt; trước tiên cần kiểm tra context propagation qua HTTP, executor, Reactor hoặc message headers.

### 4.2. Span kind

Span kind mô tả vai trò của hoạt động trong giao tiếp:

| Span kind | Vai trò | Ví dụ |
|---|---|---|
| `INTERNAL` | Hoạt động nội bộ | Xác thực đơn hàng hoặc tính phí |
| `SERVER` | Nhận request từ bên ngoài | HTTP server xử lý `POST /orders` |
| `CLIENT` | Gọi dịch vụ hoặc tài nguyên bên ngoài | HTTP client gọi `inventory-api` |
| `PRODUCER` | Gửi message | Kafka producer publish event |
| `CONSUMER` | Nhận và xử lý message | Consumer xử lý event từ broker |

Span kind mặc định là `INTERNAL`. Với instrumentation HTTP, database hoặc messaging, nên dùng kind phù hợp với semantic conventions và loại operation. Không đặt mọi span là `INTERNAL` nếu span thực sự đại diện cho ranh giới client/server hoặc producer/consumer.

```java
Span clientSpan = tracer.spanBuilder("inventory.reserve")
    .setSpanKind(SpanKind.CLIENT)
    .startSpan();
```

Nếu thư viện đã tự tạo client span cho lời gọi HTTP, không tạo thêm một span client trùng quanh cùng operation. Mã thủ công nên bổ sung span nghiệp vụ ở lớp cao hơn khi cần.

### 4.3. Attributes

Attributes là các cặp key-value mô tả span. Nên ưu tiên semantic conventions cho thuộc tính chuẩn, ví dụ HTTP method, database system hoặc messaging destination. Thuộc tính riêng cần có namespace rõ ràng và kiểu dữ liệu phù hợp.

```java
Span span = tracer.spanBuilder("payment.authorize")
    .setAttribute("payment.method", "card")
    .setAttribute("payment.provider", "gateway-a")
    .startSpan();
```

Không đưa token, mật khẩu, dữ liệu thẻ thanh toán hoặc payload nhạy cảm vào span. Không gắn những giá trị có số lượng gần như không giới hạn vào mọi span nếu chúng không cần thiết cho điều tra. Những ID cần truy vấn nên được đánh giá theo chính sách riêng của hệ thống.

### 4.4. Links

Parent-child thể hiện quan hệ cây giữa các spans. Trong một số tình huống, hoạt động có liên quan đến nhiều span khác nhau nhưng không có một parent duy nhất phù hợp. Khi đó có thể dùng span links.

Ví dụ, một consumer gom nhiều message từ các trace khác nhau thành một batch. Consumer span có thể là một span mới và liên kết với context của từng message:

```java
SpanContext messageContext = extractedContext.getSpanContext();

Span batchSpan = tracer.spanBuilder("orders.process-batch")
    .setSpanKind(SpanKind.CONSUMER)
    .addLink(messageContext)
    .startSpan();
```

Link thể hiện mối liên hệ nhưng không biến span được liên kết thành parent. Dùng links khi mô hình công việc là fan-in/fan-out hoặc batch và parent-child không mô tả chính xác quan hệ.

### 4.5. Start timestamp

Thông thường, `startSpan()` lấy thời điểm bắt đầu tại lúc span được tạo. Nếu instrumentation chỉ có thể tạo span sau khi operation đã bắt đầu và có timestamp chính xác, `setStartTimestamp(...)` có thể dùng để phản ánh thời điểm thực tế. Chỉ sử dụng timestamp có nguồn đáng tin cậy và cùng đơn vị thời gian được API yêu cầu.

Không tự đặt timestamp để điều chỉnh thứ tự trace theo cảm tính. Sai lệch đồng hồ giữa các tiến trình có thể khiến spans hiển thị không theo thứ tự mong đợi; cần xử lý đồng bộ thời gian ở hạ tầng.

## 5. Tạo và quản lý vòng đời Span

`startSpan()` tạo span nhưng không tự động đặt nó thành current span. Muốn các instrumentation bên trong nhìn thấy span hiện tại, gọi `makeCurrent()` và đóng `Scope` khi hoàn tất.

Một ví dụ thực tế:

```java
@Service
class InventoryService {
    private final Tracer tracer;

    InventoryService(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer("com.example.inventory", "1.0.0");
    }

    Reservation reserve(String sku, int quantity) {
        Span span = tracer.spanBuilder("inventory.reserve")
            .setSpanKind(SpanKind.INTERNAL)
            .setAttribute("inventory.quantity", quantity)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            Reservation reservation = doReserve(sku, quantity);
            span.setAttribute("inventory.result", "reserved");
            span.addEvent("inventory.reservation.completed");
            return reservation;
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR, "Inventory reservation failed");
            throw error;
        } finally {
            span.end();
        }
    }

    private Reservation doReserve(String sku, int quantity) {
        // Thực hiện kiểm tra tồn kho và ghi nhận reservation.
        return new Reservation(sku, quantity);
    }
}
```

Ví dụ giả định các kiểu `Reservation`, `OpenTelemetry`, `Tracer`, `Span`, `SpanKind`, `Scope` và `StatusCode` đã được import từ các package OpenTelemetry/Spring tương ứng. Constructor nhận OpenTelemetry instance dùng chung do starter hoặc Spring configuration cung cấp.

Các quy tắc vòng đời cần nhớ:

- Gọi `end()` đúng một lần cho span đã tạo, kể cả khi operation phát sinh exception.
- Đóng `Scope` trước khi rời khỏi phạm vi công việc để khôi phục context trước đó.
- Không giữ current context qua một thời gian chờ hoặc thread khác nếu không có cơ chế propagation.
- Không tạo span chỉ để bọc một đoạn mã không có giá trị chẩn đoán.
- Span đã kết thúc không nên tiếp tục được cập nhật attributes hoặc events.

### 5.1. Events và trạng thái

Event ghi lại một mốc xảy ra trong vòng đời span, ví dụ retry, cache miss hoặc một bước xác nhận. Event có timestamp và có thể kèm attributes.

```java
span.addEvent("payment.retry", Attributes.of(
    AttributeKey.longKey("retry.count"), 1L
));
```

Span có status `UNSET`, `OK` hoặc `ERROR`. Nếu operation thất bại, ghi exception và đặt `ERROR` với mô tả ngắn. Không cần đặt `OK` cho mọi span thành công nếu không có yêu cầu cụ thể; `UNSET` thường đủ cho trường hợp không có lỗi được ghi nhận.

## 6. Sampling và recording

Sampler được cấu hình ở `SdkTracerProvider`, không phải quyết định riêng của từng Tracer. Khi SpanBuilder gọi `startSpan()`, SDK áp dụng sampler dựa trên parent context, trace ID, span kind hoặc các thông tin sampler được phép xem.

Kết quả sampling ảnh hưởng đến việc span có được ghi nhận và gửi đi. Vì vậy, mã ứng dụng không nên giả định mọi span được tạo đều sẽ xuất hiện ở backend. Có thể kiểm tra `span.isRecording()` trước khi tính toán một attribute tốn kém, nhưng không được bỏ qua operation nghiệp vụ chỉ vì span không recording.

```java
Span span = tracer.spanBuilder("report.generate").startSpan();
try (Scope scope = span.makeCurrent()) {
    if (span.isRecording()) {
        span.setAttribute("report.format", determineFormat(report));
    }
    generateReport(report);
} finally {
    span.end();
}
```

Parent-based sampling giúp các service con tuân theo quyết định được truyền trong trace context. Nếu dùng tail sampling tại Collector để giữ trace có lỗi hoặc độ trễ cao, SDK phải gửi đủ spans cần đánh giá; các spans đã bị head sampler loại bỏ sẽ không thể được Collector khôi phục.

## 7. Context propagation và quan hệ giữa các spans

Context hiện hành cho phép instrumentation tạo span con mà không phải truyền parent thủ công qua mọi hàm. Khi request đi qua HTTP, propagator thường inject context vào header W3C `traceparent`; service nhận extract context rồi tạo server span liên kết với trace hiện tại.

Với `@Async`, executor, `CompletableFuture`, Reactor hoặc messaging, cần bảo đảm context được truyền qua ranh giới thực thi. Thread-local context không tự động đi theo mọi thread pool hoặc message. Với consumer batch, dùng span links nếu có nhiều context nguồn.

Không dùng `setNoParent()` để che lỗi propagation. Hãy xác định điểm context bị mất, kiểm tra instrumentation của client/server và cách truyền metadata trước khi quyết định tạo một trace độc lập.

## 8. Semantic conventions và chất lượng span

Semantic Conventions chuẩn hóa tên span và attributes cho các hệ thống như HTTP, database, RPC và messaging. Dùng convention phù hợp giúp backend và dashboard hiểu dữ liệu nhất quán giữa nhiều dịch vụ.

Khi tạo span thủ công:

1. Chọn tên mô tả operation và giữ cardinality thấp.
2. Chọn span kind đúng vai trò.
3. Dùng semantic convention cho thuộc tính đã được chuẩn hóa.
4. Thêm thuộc tính riêng có namespace nếu cần thông tin nghiệp vụ.
5. Đặt parent hoặc links đúng mô hình thực thi.
6. Ghi events cho mốc quan trọng, không biến span thành bản sao của log.
7. Ghi exception và status khi operation thất bại.
8. Kết thúc span và khôi phục context đúng vòng đời.

Không gắn cùng một lời gọi HTTP/database vào hai span thủ công nếu instrumentation thư viện đã tạo span tương ứng. Một trace dễ đọc cần các span thể hiện đúng ranh giới hoạt động và không lặp lại cùng một công việc.

## 9. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Span con trở thành root span | Không có current context hoặc context không được truyền | Kiểm tra `makeCurrent()`, Scope và propagation |
| Không thấy span ở backend | Sampler loại span, exporter lỗi hoặc span chưa `end()` | Kiểm tra sampler, processor, exporter và lifecycle |
| Span bị lặp | Agent/starter và code thủ công instrument cùng operation | Xác định integration đã tạo span nào |
| Span kind không đúng | Dùng mặc định `INTERNAL` cho client/server/message boundary | Chọn `SpanKind` theo vai trò operation |
| Trace có quá nhiều spans nhỏ | Tạo span cho mọi hàm hoặc lồng instrumentation trùng nhau | Chỉ giữ ranh giới có giá trị chẩn đoán |
| Span không có error status | Exception bị bắt nhưng không được ghi nhận | Ghi exception và `StatusCode.ERROR` khi phù hợp |
| Context rò sang công việc khác | Không đóng Scope | Dùng try-with-resources để quản lý Scope |
| Metric/log có ngữ cảnh nhưng trace không có | Tracer khác provider hoặc context không đồng bộ | Xác minh cùng SDK instance và propagators |

## 10. Quy trình triển khai trong Spring Boot

Khi bổ sung tracing API cho một service:

1. Xác định SDK do starter, Java agent hay cấu hình thủ công quản lý.
2. Inject `OpenTelemetry` instance dùng chung vào service cần tạo spans.
3. Lấy tracer với instrumentation scope name ổn định và có thể kèm version.
4. Chọn span name, kind và parent/context đúng với operation.
5. Dùng attributes, events và links để mô tả ngữ cảnh cần thiết.
6. Bảo đảm Scope được đóng và span được end trong mọi nhánh thực thi.
7. Kiểm tra sampling, semantic conventions và không tạo span trùng với instrumentation tự động.
8. Gửi request thử nghiệm và xác nhận trace có quan hệ cha-con, status và attributes như mong đợi tại backend.

## 11. Những điểm cần ghi nhớ

- `TracerProvider` cung cấp tracer và trong SDK quản lý pipeline xử lý spans.
- `Tracer` đại diện cho một instrumentation scope; nó không phải tên service.
- `SpanBuilder` cấu hình parent, kind, attributes, links và thời điểm bắt đầu trước `startSpan()`.
- `startSpan()` không tự làm span thành current; dùng `makeCurrent()` và đóng `Scope`.
- Span kind mô tả vai trò internal, server, client, producer hoặc consumer.
- Parent-child biểu diễn quan hệ cây; links biểu diễn quan hệ bổ sung như batch/fan-in.
- Sampler nằm ở provider; span có thể không recording và vẫn cần kết thúc đúng vòng đời.
- Dùng semantic conventions, tên span ổn định và attributes có kiểm soát để trace dễ đọc.
