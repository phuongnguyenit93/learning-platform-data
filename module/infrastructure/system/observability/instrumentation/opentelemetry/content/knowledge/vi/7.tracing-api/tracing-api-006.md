# Đặt tên span, SpanKind và thông tin bắt đầu

Trong OpenTelemetry, span biểu diễn một thao tác có thời điểm bắt đầu, thời điểm kết thúc và ngữ cảnh liên quan. Một trace thường gồm nhiều span, chẳng hạn request HTTP đi vào Spring Boot, thao tác kiểm tra đơn hàng, truy vấn cơ sở dữ liệu và lời gọi sang Payment Service. Cách đặt tên span, chọn `SpanKind` và khai báo thông tin ngay lúc tạo span quyết định trace có dễ đọc, dễ truy vấn và phản ánh đúng quan hệ giữa các thành phần hay không.

Với ứng dụng Java/Spring Boot, instrumentation tự động thường đã tạo span cho HTTP server, HTTP client, JDBC và một số framework. Span thủ công nên bổ sung những thao tác nghiệp vụ hoặc thư viện chưa được instrument. Khi tạo span, cần chọn tên ổn định, loại span đúng vai trò, parent context phù hợp và các thuộc tính ban đầu có ích cho việc phân tích.

## 1. Span mô tả một thao tác trong trace

Một span có các thành phần chính:

- Tên thao tác, ví dụ `order.validate` hoặc `payment.authorize`.
- `SpanContext` gồm trace ID, span ID, trace flags và trace state.
- Quan hệ parent-child hoặc links tới các span khác.
- `SpanKind` mô tả vai trò của thao tác.
- Thời điểm bắt đầu và kết thúc.
- Attributes, events và status mô tả kết quả, dữ liệu liên quan.

Trace ID liên kết các span thuộc cùng một trace; span ID phân biệt từng thao tác. Parent-child thể hiện quan hệ lồng nhau trong luồng xử lý. Một span có thể có nhiều links để tham chiếu các span khác mà không tạo quan hệ cha-con trực tiếp.

Ví dụ, một request tạo đơn hàng có thể được biểu diễn như sau:

```mermaid
flowchart TD
    A[HTTP SERVER<br/>POST /orders] --> B[INTERNAL<br/>order.validate]
    B --> C[CLIENT<br/>inventory.reserve]
    B --> D[CLIENT<br/>payment.authorize]
    D --> E[SERVER<br/>Payment Service]
```

Sơ đồ chỉ minh họa cấu trúc có thể có. Span HTTP server và các span client có thể do instrumentation tự động tạo; span `order.validate` có thể do mã nghiệp vụ tạo thủ công. Không cần tạo thêm span thủ công nếu instrumentation hiện có đã biểu diễn đúng thao tác.

## 2. Đặt tên span ổn định và có ý nghĩa

Tên span nên mô tả loại thao tác mà span đại diện. Người đọc trace cần nhận ra span đang thực hiện công việc gì mà không phải mở từng attribute.

Tên phù hợp thường ngắn, có tính ổn định và phản ánh thao tác:

| Ngữ cảnh | Tên span gợi ý | Lý do |
|---|---|---|
| Kiểm tra đơn hàng | `order.validate` | Mô tả bước nghiệp vụ |
| Tính tổng đơn hàng | `order.calculate_total` | Phân biệt thao tác tính toán |
| Gọi cổng thanh toán | `payment.authorize` | Mô tả lời gọi nghiệp vụ |
| Lưu đơn hàng | `order.persist` | Nêu rõ thao tác lưu trữ |
| Xử lý message | `order.process_message` | Cho biết công việc của consumer |

Tên span không nên chứa giá trị thay đổi theo từng request, chẳng hạn:

```text
order.validate.ORD-2026-000123
GET /customers/938271
payment.authorize.user-74291
```

Những tên này làm số lượng tên span tăng theo số đơn hàng, người dùng hoặc URL thực tế. Khi tìm kiếm và tổng hợp, các thao tác giống nhau bị chia thành nhiều nhóm nhỏ. Hãy giữ tên ở mức loại thao tác, rồi đưa dữ liệu biến đổi vào attributes nếu cần và nếu chính sách dữ liệu cho phép.

Ví dụ:

```java
Span span = tracer.spanBuilder("order.validate")
    .setAttribute("order.type", orderType)
    .setAttribute("order.channel", channel)
    .startSpan();
```

Tên span vẫn là `order.validate` cho mọi đơn hàng; `order.type` và `order.channel` cung cấp các chiều phân tích. Không đưa ID đơn hàng, email, token hoặc dữ liệu cá nhân vào tên span. Nếu cần liên kết tới một thực thể cụ thể, cân nhắc log có kiểm soát hoặc attribute có cardinality phù hợp theo chính sách bảo mật và lưu trữ.

### Tên span cho HTTP và RPC

Với HTTP server, tên span nên dùng method và route đã chuẩn hóa, ví dụ `GET /orders/{orderId}` hoặc dạng tên theo semantic conventions đang áp dụng. Không dùng URL đầy đủ có query string hoặc path parameter thực tế làm tên span. Route template giúp mọi request cùng endpoint được nhóm chung.

Với HTTP client, tên span nên phản ánh method và đích ở mức ổn định theo quy ước instrumentation. Với RPC, tên có thể dựa trên service và method RPC. Hãy để instrumentation chuẩn tạo tên span HTTP/RPC khi đã có; nếu tự instrument, dùng semantic conventions đúng phiên bản và tránh tạo một span server thứ hai cho cùng request.

Với database, tên span nên phản ánh loại thao tác hoặc operation, không chứa toàn bộ câu SQL có literal dữ liệu. Các thông tin hệ quản trị, operation và thuộc tính truy vấn nên được ghi theo semantic conventions và chính sách che dữ liệu của hệ thống.

## 3. SpanKind mô tả vai trò của span

`SpanKind` cho biết span đóng vai trò gì trong giao tiếp hoặc xử lý. OpenTelemetry Java định nghĩa năm loại:

| SpanKind | Vai trò | Ví dụ |
|---|---|---|
| `INTERNAL` | Thao tác nội bộ trong tiến trình | Validate đơn hàng, tính phí, xử lý nghiệp vụ |
| `SERVER` | Nhận và xử lý một request từ bên ngoài | HTTP server nhận `POST /orders` |
| `CLIENT` | Gửi request tới một dịch vụ hoặc hệ thống khác | HTTP client gọi Payment Service, truy vấn database qua client được instrument |
| `PRODUCER` | Tạo hoặc gửi message tới messaging system | Publish event `OrderCreated` lên Kafka |
| `CONSUMER` | Nhận hoặc xử lý message từ messaging system | Consumer xử lý `OrderCreated` |

`SpanKind` được chọn khi tạo span và giúp backend diễn giải chiều giao tiếp. Nó không phải mức độ nghiêm trọng, trạng thái thành công hay loại dữ liệu. Kết quả thành công/lỗi được mô tả bằng status, events và attributes phù hợp.

### INTERNAL

`INTERNAL` là loại mặc định khi không chỉ định `SpanKind` trên `SpanBuilder`. Dùng loại này cho thao tác nội bộ trong một tiến trình, không đại diện cho ranh giới nhận/gửi request hoặc message.

```java
Span span = tracer.spanBuilder("order.validate")
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();
```

Các bước nghiệp vụ như kiểm tra dữ liệu, tính toán giá hoặc áp dụng quy tắc có thể dùng `INTERNAL`. Không cần tạo span cho mọi method nhỏ; chỉ tạo span khi thao tác đủ quan trọng để giúp hiểu thời gian, lỗi hoặc cấu trúc xử lý.

### SERVER và CLIENT

`SERVER` đại diện cho phía nhận request. Ví dụ, request HTTP đi vào Spring MVC controller có server span. `CLIENT` đại diện cho phía gửi request, chẳng hạn Order Service gọi Payment Service.

Trong một lời gọi giữa hai dịch vụ, thường có một client span ở phía gọi và một server span ở phía nhận. Context được inject vào request đi; server span ở phía nhận dùng context đó làm parent từ xa. Khi instrumentation HTTP đã tạo hai span này, không tạo thêm cặp span thủ công cho cùng một request vì trace sẽ có các span trùng lặp.

### PRODUCER và CONSUMER

`PRODUCER` mô tả thao tác gửi message, còn `CONSUMER` mô tả thao tác nhận hoặc xử lý message. Với hệ thống bất đồng bộ, producer và consumer có thể hoạt động ở hai thời điểm khác nhau, trên hai tiến trình khác nhau.

Khi một message được publish, producer span có thể mang context được inject vào message headers. Consumer extract context khi nhận message để tạo quan hệ trace phù hợp. Nếu một consumer xử lý một message đơn, quan hệ parent có thể thể hiện luồng tiếp nối. Nếu một batch consumer xử lý nhiều message từ nhiều trace, links thường phù hợp hơn việc chọn tùy tiện một message làm parent duy nhất.

## 4. Tạo span bằng Tracer và SpanBuilder

Trong Java, lấy `Tracer` từ `OpenTelemetry` theo instrumentation scope rồi tạo span qua `spanBuilder()`:

```java
Tracer tracer = openTelemetry.getTracer(
    "com.example.orders", "1.0.0");

Span span = tracer.spanBuilder("order.validate")
    .setSpanKind(SpanKind.INTERNAL)
    .setAttribute("order.channel", channel)
    .startSpan();
```

`com.example.orders` là tên instrumentation scope, thường là tên package hoặc module tạo telemetry. Phiên bản scope là metadata của instrumentation và khác với `service.version` của Resource. Tên span là `order.validate`, mô tả thao tác cụ thể.

`startSpan()` tạo span nhưng không tự động đặt span đó thành current span trong context. Nếu các thao tác bên trong cần tạo span con hoặc log correlation dựa trên span hiện tại, hãy mở scope bằng `makeCurrent()` và đóng scope sau khi xử lý.

```java
Span span = tracer.spanBuilder("order.validate")
    .setSpanKind(SpanKind.INTERNAL)
    .setAttribute("order.channel", channel)
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    validateOrder(order);
    calculateTotal(order);
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
```

Scope khôi phục context trước đó khi đóng. `span.end()` kết thúc span; nên gọi trong `finally` để span được kết thúc cả khi thao tác ném exception. Đừng giữ scope qua ranh giới thread hoặc bất đồng bộ nếu không có cơ chế truyền context phù hợp.

## 5. Chọn parent context khi bắt đầu span

Span mới thường là con của span hiện tại trong `Context.current()`. Đây là hành vi mặc định khi không chỉ định parent khác. Vì vậy, nếu một span cha đã được đặt current bằng `makeCurrent()`, span mới tạo trong phạm vi đó sẽ tiếp nối trace hiện tại.

Có thể chỉ định parent tường minh bằng `setParent()`:

```java
Context parentContext = Context.current();

Span child = tracer.spanBuilder("order.persist")
    .setParent(parentContext)
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();
```

Nếu muốn tạo trace mới không có parent, dùng `setNoParent()`:

```java
Span root = tracer.spanBuilder("scheduled.reconcile")
    .setNoParent()
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();
```

Chỉ dùng `setNoParent()` khi thao tác thực sự độc lập với context hiện tại, ví dụ một công việc định kỳ không thuộc request đang xử lý. Nếu dùng nó trong luồng request bình thường, trace sẽ bị tách và mất quan hệ với request ban đầu.

Trong xử lý bất đồng bộ, context cần được truyền sang callback hoặc task trước khi tạo span con. Chỉ inject cùng một `Tracer` không đảm bảo parent context được truyền qua thread pool. Có thể chụp `Context.current()` tại nơi gửi task và bọc task bằng context đó, hoặc dùng instrumentation tương thích với framework bất đồng bộ đang chạy.

## 6. Khai báo SpanKind, attributes và links trước khi start

`SpanBuilder` cho phép khai báo thông tin ban đầu trước khi gọi `startSpan()`:

- `setSpanKind()` chọn vai trò span.
- `setAttribute()` hoặc `setAllAttributes()` thêm các thuộc tính ban đầu.
- `setParent()` hoặc `setNoParent()` chọn quan hệ parent.
- `addLink()` thêm tham chiếu tới span khác.
- `setStartTimestamp()` chỉ định thời điểm bắt đầu tường minh khi cần.

Ví dụ một span consumer liên kết với context của message producer:

```java
Span consumerSpan = tracer.spanBuilder("order.process_message")
    .setSpanKind(SpanKind.CONSUMER)
    .addLink(producerSpanContext)
    .setAttribute("messaging.system", "kafka")
    .setAttribute("messaging.operation.type", "process")
    .startSpan();
```

`producerSpanContext` là `SpanContext` đã được extract từ message metadata. Ví dụ này minh họa link; trong ứng dụng thực tế, tên và thuộc tính messaging nên theo phiên bản semantic conventions đang áp dụng. Nếu message có một context cha duy nhất và xử lý nối tiếp, có thể dùng parent phù hợp. Nếu một batch chứa nhiều message từ nhiều trace, thêm links tới các producer context giúp giữ quan hệ với tất cả message nguồn.

### Vì sao thuộc tính ban đầu quan trọng với sampling?

Sampler quyết định việc ghi nhận span tại thời điểm span được tạo. Khi dùng head sampler, quyết định này diễn ra trong quá trình `startSpan()`. Những thông tin được cung cấp qua `SpanBuilder` trước khi start, như tên, kind, parent, links và initial attributes, có thể được sampler sử dụng.

Thuộc tính thêm sau khi span đã bắt đầu không thể thay đổi quyết định sampling đã đưa ra. Nếu sampler cần biết loại thao tác hoặc một thuộc tính nghiệp vụ để chọn trace, hãy cung cấp thuộc tính đó trên builder trước `startSpan()`. Chỉ đưa các giá trị an toàn và có cardinality phù hợp vào quyết định sampling; không dùng dữ liệu bí mật.

## 7. Thời điểm bắt đầu span

Thông thường, SDK tự ghi nhận thời điểm bắt đầu khi gọi `startSpan()`. Đây là lựa chọn phù hợp với phần lớn thao tác đồng bộ trong ứng dụng. Có thể chỉ định thời điểm bắt đầu tường minh bằng `setStartTimestamp(long, TimeUnit)` nếu ứng dụng đang tạo span muộn hơn thời điểm thao tác thực sự bắt đầu.

Ví dụ:

```java
long operationStartedAt = event.getOccurredAtEpochMillis();

Span span = tracer.spanBuilder("payment.settle")
    .setSpanKind(SpanKind.INTERNAL)
    .setStartTimestamp(operationStartedAt, TimeUnit.MILLISECONDS)
    .startSpan();
```

Thời điểm truyền vào phải biểu diễn thời gian tuyệt đối theo epoch với đơn vị đã chỉ định. Không dùng `System.nanoTime()` làm timestamp tuyệt đối: đồng hồ này phục vụ đo khoảng thời gian và không có mốc epoch. Nếu cần đo duration trong code ứng dụng, `System.nanoTime()` phù hợp cho phép đo elapsed time; còn timestamp của span cần theo quy ước thời gian của OpenTelemetry.

Không nên tự đặt timestamp nếu không có dữ liệu thời điểm đáng tin cậy. Clock giữa các máy có thể lệch nhau; với trace xuyên dịch vụ, đồng bộ thời gian hệ thống giúp backend sắp xếp span dễ hiểu hơn. Việc dùng timestamp cũ cũng có thể làm span xuất hiện ngoài khoảng thời gian người vận hành đang truy vấn.

## 8. Thông tin ban đầu cần ghi nhận

Attributes nên trả lời câu hỏi vận hành cụ thể mà không lặp lại dữ liệu đã có ở Resource hoặc tên span. Ví dụ với `order.validate`, các thuộc tính có thể gồm loại đơn hàng, kênh bán hoặc chế độ kiểm tra.

| Nhóm | Ví dụ | Lưu ý |
|---|---|---|
| Loại thao tác | `order.type`, `payment.method` | Chọn tập giá trị có ý nghĩa và ổn định |
| Giao tiếp | `http.request.method`, `http.route`, `rpc.method` | Ưu tiên semantic conventions |
| Thành phần đích | `server.address`, `db.system.name`, `messaging.system` | Mô tả hệ thống được gọi hoặc sử dụng |
| Kết quả | `error.type`, status hoặc thuộc tính kết quả theo convention | Không thay thế Span status khi cần biểu diễn lỗi |

Không cần thêm `service.name` vào mọi span nếu Resource đã cung cấp. Không thêm trace ID hoặc span ID thành attributes thủ công vì chúng đã có trong SpanContext và backend có thể truy vấn trực tiếp. Không ghi payload HTTP, câu SQL chứa dữ liệu thật, token hoặc thông tin cá nhân nếu chưa có chính sách lọc và bảo vệ phù hợp.

Attributes nên được đặt theo semantic conventions khi có quy ước tương ứng. Nếu dùng thuộc tính riêng cho nghiệp vụ, hãy chọn namespace nhất quán và mô tả rõ ý nghĩa để dashboard, truy vấn và các dịch vụ khác có thể dùng chung.

## 9. Chọn SpanKind theo ví dụ thực tế

### HTTP request đi vào Spring Boot

Một request `POST /orders` được HTTP server instrumentation ghi nhận bằng span `SERVER`. Controller gọi service nghiệp vụ, service có thể tạo span `INTERNAL` như `order.validate`. Khi service gọi Payment Service bằng HTTP client, instrumentation client tạo span `CLIENT`.

```mermaid
sequenceDiagram
    participant User as Client
    participant API as Order API
    participant Service as Order Service
    participant Pay as Payment Service
    User->>API: POST /orders
    Note over API: SERVER span
    API->>Service: validate order
    Note over Service: INTERNAL span
    Service->>Pay: authorize payment
    Note over Service: CLIENT span
    Note over Pay: SERVER span
    Pay-->>Service: authorization result
    Service-->>API: order result
    API-->>User: response
```

Nếu dùng Java Agent hoặc Spring instrumentation đã tạo span HTTP server và client, chỉ bổ sung span nghiệp vụ còn thiếu. Không tạo span `SERVER` thủ công trong controller chỉ để đánh dấu request nếu instrumentation đã làm việc đó.

### Publish và consume message

Khi Order Service publish `OrderCreated`, thao tác gửi message có thể được mô tả bằng `PRODUCER`. Một consumer ở dịch vụ khác nhận message và tạo `CONSUMER` span cho quá trình xử lý. Producer context được truyền trong message headers để consumer có thể tiếp tục trace hoặc tạo link.

Với batch consumer xử lý nhiều message cùng lúc, mỗi message có thể thuộc một trace khác nhau. Một span consumer duy nhất không thể có nhiều parent; dùng links để thể hiện các quan hệ nguồn. Đây là lý do `SpanBuilder.addLink()` có ích trong các mô hình fan-in hoặc xử lý theo lô.

### Công việc định kỳ

Một tác vụ cron nội bộ như `inventory.reconcile` thường là `INTERNAL`. Nếu tác vụ tạo một lần gọi HTTP tới dịch vụ khác, span gọi đi là `CLIENT`. Không dùng `CONSUMER` chỉ vì tác vụ được kích hoạt bởi scheduler; `CONSUMER` dành cho thao tác nhận/xử lý message trong messaging system.

## 10. Thời điểm tạo span và tránh span quá nhỏ

Tạo span quanh một thao tác có thể cần phân tích về thời gian, lỗi hoặc quan hệ phụ thuộc. Các ranh giới thường hữu ích gồm:

- Một bước nghiệp vụ có thể thất bại hoặc có độ trễ đáng kể.
- Một lời gọi tới dịch vụ, database, cache hoặc messaging system.
- Một tác vụ nền có vòng đời độc lập.
- Một đoạn xử lý bất đồng bộ cần liên kết với request khởi tạo.

Không nhất thiết tạo span cho từng getter, setter hoặc method nội bộ rất nhỏ. Quá nhiều span làm tăng chi phí CPU, bộ nhớ, băng thông và dung lượng lưu trữ; trace cũng khó đọc hơn. Hãy chọn ranh giới có ý nghĩa đối với chẩn đoán và dùng attributes/events để ghi chi tiết bổ sung khi phù hợp.

Nếu một thư viện đã được instrument tự động, kiểm tra trace trước khi thêm span thủ công. Span trùng lặp quanh cùng một thao tác có thể làm người đọc hiểu sai thời gian và quan hệ cha-con.

## 11. Kiểm tra span được tạo đúng

Khi thêm instrumentation thủ công, có thể kiểm tra theo các bước:

1. Xác định thao tác cần quan sát và chọn tên span ổn định.
2. Chọn `SpanKind` theo vai trò: nội bộ, nhận request, gửi request, gửi message hoặc xử lý message.
3. Xác định parent context hiện tại; chỉ dùng `setNoParent()` nếu thao tác thực sự độc lập.
4. Thêm các attributes cần cho sampling vào builder trước khi gọi `startSpan()`.
5. Nếu có nhiều quan hệ nguồn hoặc xử lý batch, dùng links thay vì tạo parent giả.
6. Dùng `makeCurrent()` trong phạm vi xử lý nếu các instrumentation con cần kế thừa context.
7. Ghi exception/status phù hợp và luôn kết thúc span trong `finally` hoặc cấu trúc quản lý scope tương đương.
8. Kiểm tra trace trong backend: tên, kind, thời gian, parent, links và attributes có đúng ý nghĩa không.

Một trace tốt cho thấy thao tác nào đang diễn ra, ai gọi ai và thời gian được tiêu thụ ở đâu. Nếu trace bị chia đoạn, kiểm tra propagation và context trước khi thay đổi tên span. Nếu có span trùng, kiểm tra Java Agent, framework instrumentation và code thủ công. Nếu span bị thiếu ở một số request, kiểm tra sampler và điều kiện tạo span.

## 12. Nguyên tắc thiết kế

Tên span nên mô tả loại thao tác và ổn định giữa các lần thực thi. `SpanKind` phải phản ánh đúng vai trò giao tiếp của span. Parent context phải thể hiện quan hệ xử lý thực tế; links dùng để liên kết các hoạt động liên quan mà không ép chúng vào quan hệ cha-con. Những thuộc tính cần cho sampling nên được đặt trước `startSpan()`, còn timestamp tường minh chỉ dùng khi có thời điểm tuyệt đối đáng tin cậy.

Khi kết hợp instrumentation tự động của Java/Spring Boot với span nghiệp vụ được tạo có chủ đích, trace sẽ thể hiện rõ ranh giới HTTP, lời gọi dịch vụ, messaging và các bước xử lý nội bộ. Điều đó giúp đội phát triển đọc được đường đi của request, xác định thao tác gây chậm hoặc lỗi và liên kết kết quả với các tín hiệu OpenTelemetry khác.
