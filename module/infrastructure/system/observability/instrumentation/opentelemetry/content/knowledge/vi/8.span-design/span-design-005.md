# Quan hệ cha–con và trường hợp cần span links

Một trace thường được hình dung như cây các span: request đi vào Order Service, gọi các bước nghiệp vụ, truy vấn database rồi gọi Payment Service. Quan hệ **parent–child** cho biết một thao tác được thực hiện trong ngữ cảnh của thao tác nào. Tuy nhiên, không phải mọi quan hệ nhân quả đều là quan hệ lồng nhau. Một tác vụ nền có thể được khởi tạo bởi request nhưng chạy sau khi request đã kết thúc; một consumer có thể xử lý một batch message đến từ nhiều trace khác nhau. Trong các tình huống đó, ép tất cả quan hệ vào một cây cha–con sẽ làm sai lệch cấu trúc trace.

OpenTelemetry cung cấp **span links** để một span tham chiếu tới một hoặc nhiều span khác mà không biến chúng thành parent của nó. Parent–child mô tả quan hệ phân cấp của luồng xử lý; links biểu diễn mối liên hệ hoặc nguồn gốc giữa các hoạt động độc lập hơn. Thiết kế đúng hai loại quan hệ giúp trace phản ánh cả luồng đồng bộ, bất đồng bộ và xử lý theo lô trong ứng dụng Java/Spring Boot.

## 1. Parent–child biểu diễn luồng xử lý phân cấp

Mỗi span có tối đa một parent. Span không có parent là root span của trace. Khi một span được tạo trong context hiện tại có chứa span hợp lệ, span mới thường kế thừa `SpanContext` của span hiện tại làm parent.

Ví dụ một request tạo đơn hàng:

```mermaid
flowchart TD
    A[SERVER: POST /orders] --> B[INTERNAL: order.validate]
    B --> C[INTERNAL: order.calculate_total]
    B --> D[CLIENT: payment.authorize]
    D --> E[SERVER: Payment Service]
    B --> F[CLIENT: inventory.reserve]
    F --> G[SERVER: Inventory Service]
```

Trong ví dụ này, request HTTP là span gốc ở phía Order Service. Các bước nghiệp vụ là span con. Khi Order Service gọi Payment Service, span `CLIENT` ở phía gọi được truyền context qua HTTP; span `SERVER` của Payment Service dùng context được extract làm parent từ xa. Các span có cùng trace ID nhưng span ID riêng.

Parent–child phù hợp khi thao tác con là một phần của hoạt động cha và việc nhóm chúng trong cùng một trace thể hiện đúng ý nghĩa nghiệp vụ. Các ví dụ thường gặp:

- Một span HTTP server chứa các bước xử lý controller và service.
- Một span nghiệp vụ tạo các span con cho những thao tác quan trọng.
- Một span client đại diện cho lời gọi HTTP hoặc RPC; span server ở phía nhận tiếp nối context được truyền.
- Một span consumer xử lý một message và tiếp tục ngữ cảnh của message đó khi mô hình xử lý phù hợp.

Quan hệ cha–con không yêu cầu các thành phần phải nằm trong cùng một class hoặc cùng một tiến trình. Context có thể được truyền qua mạng và được extract ở dịch vụ khác. Điều quan trọng là parent context phải đại diện cho hoạt động thực sự khởi tạo hoặc bao bọc thao tác mới.

## 2. Context quyết định parent của span mới

Trong OpenTelemetry Java, `Context.current()` trả về context hiện tại của luồng thực thi. `Span.makeCurrent()` đặt span vào context hiện tại trong một phạm vi; khi `Scope` đóng, context trước đó được khôi phục. Nếu gọi `startSpan()` mà không chỉ định parent, SDK sử dụng context hiện tại làm parent context.

```java
Span parent = tracer.spanBuilder("order.process")
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();

try (Scope parentScope = parent.makeCurrent()) {
    Span child = tracer.spanBuilder("order.validate")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope childScope = child.makeCurrent()) {
        validateOrder(order);
    } finally {
        child.end();
    }
} finally {
    parent.end();
}
```

`order.validate` trở thành span con vì được tạo khi `parent` là span hiện tại. Scope giúp instrumentation được gọi bên trong `validateOrder()` nhìn thấy đúng context. Cả hai span được kết thúc trong `finally` để tránh giữ span mở khi có exception.

### Chỉ định parent tường minh

`SpanBuilder.setParent(Context)` cho phép chọn parent context cụ thể. Cách này hữu ích khi context được lưu lại và truyền tới một callback hoặc tác vụ bất đồng bộ:

```java
Context requestContext = Context.current();

executor.execute(requestContext.wrap(() -> {
    Span taskSpan = tracer.spanBuilder("order.generate_invoice")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope scope = taskSpan.makeCurrent()) {
        generateInvoice(orderId);
    } finally {
        taskSpan.end();
    }
}));
```

`Context.wrap()` bọc task để context đã chụp được khôi phục khi task chạy. Vì vậy, span được tạo bên trong task có thể tiếp tục trace của request. Nếu executor, framework hoặc instrumentation đã có cơ chế truyền context, hãy dùng cơ chế đó thay vì bọc nhiều lần.

### Bắt đầu một trace độc lập

Nếu thao tác thực sự không thuộc trace hiện tại, có thể tạo span không có parent bằng `setNoParent()`:

```java
Span scheduledSpan = tracer.spanBuilder("inventory.reconcile")
    .setNoParent()
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();
```

Đây là lựa chọn phù hợp cho công việc định kỳ độc lập. Không dùng `setNoParent()` để xử lý triệu chứng context bị mất trong request thông thường; làm vậy sẽ tạo trace mới và che giấu lỗi propagation.

## 3. Parent từ xa trong giao tiếp giữa dịch vụ

Khi Order Service gọi Payment Service, parent của span server phía Payment Service nằm ở tiến trình khác. Nó được truyền dưới dạng `SpanContext` qua metadata của giao thức, thường là W3C Trace Context trong header `traceparent` và có thể kèm `tracestate`.

Luồng xử lý phía nhận gồm:

1. Đọc metadata trace từ request hoặc message.
2. Dùng propagator để extract metadata thành một `Context`.
3. Tạo span xử lý mới với context đã extract làm parent.
4. Đặt span mới thành current trong phạm vi xử lý nếu các thao tác con cần kế thừa nó.

Với Spring MVC, HTTP server instrumentation thường tự thực hiện việc extract context và tạo server span. Với HTTP client, instrumentation tương ứng tự inject context vào request đi. Không nên tự viết lại thao tác này nếu agent hoặc framework đã instrument đúng thư viện.

Khi phải tích hợp transport riêng, có thể extract context thủ công:

```java
Context extracted = openTelemetry.getPropagators()
    .getTextMapPropagator()
    .extract(Context.root(), headers, headerGetter);

Span serverSpan = tracer.spanBuilder("message.handle")
    .setParent(extracted)
    .setSpanKind(SpanKind.CONSUMER)
    .startSpan();

try (Scope scope = serverSpan.makeCurrent()) {
    handleMessage(message);
} finally {
    serverSpan.end();
}
```

`headers` và `headerGetter` phụ thuộc transport thực tế; đoạn mã là khung minh họa API. Trong hệ thống messaging, cần xác định rõ message có một context nguồn hay nhiều context nguồn để chọn parent hoặc links. Nếu context được extract không hợp lệ, cần có chính sách xử lý như tạo root span mới và ghi nhận thông tin chẩn đoán phù hợp.

## 4. Span links là gì?

Một **span link** tham chiếu tới `SpanContext` của một span khác. Link chứa thông tin nhận dạng trace/span và có thể có attributes mô tả quan hệ. Nó không đặt span được tham chiếu làm parent, không thay đổi trace ID của span hiện tại và không làm hai span trở thành cùng một cây cha–con.

Một span có thể có nhiều links. Điều này quan trọng khi một thao tác được tạo ra từ nhiều nguồn, ví dụ consumer xử lý batch gồm nhiều message hoặc một tác vụ tổng hợp dữ liệu từ nhiều request.

```mermaid
flowchart TD
    A[Producer span - Trace A] -. link .-> C[Batch consumer span - Trace C]
    B[Producer span - Trace B] -. link .-> C
    D[Producer span - Trace D] -. link .-> C
```

Trong hình, consumer span liên kết tới ba producer span. Nó có trace riêng hoặc parent khác theo thiết kế, trong khi các links giữ mối liên hệ với tất cả nguồn đầu vào. Nếu chọn một message bất kỳ làm parent, hai nguồn còn lại sẽ không được thể hiện tương đương trong quan hệ phân cấp.

### Khác nhau giữa parent và link

| Khía cạnh | Parent–child | Span link |
|---|---|---|
| Số lượng | Một parent tối đa | Không hoặc nhiều links |
| Ý nghĩa | Quan hệ phân cấp/tiếp nối trong trace | Quan hệ tham chiếu hoặc nguồn gốc giữa các hoạt động |
| Trace ID | Span con thường dùng trace ID của parent | Span được link có thể thuộc trace khác |
| Ảnh hưởng tới cây trace | Tạo quan hệ cha–con | Không tạo nhánh cha–con |
| Tình huống điển hình | Request gọi service, bước nghiệp vụ gọi bước con | Batch từ nhiều message, tác vụ độc lập được khởi tạo từ nhiều nguồn |

Link không phải một span con rút gọn. Nó cũng không phải event. Event ghi lại một sự kiện xảy ra trong vòng đời của chính span hiện tại; link tham chiếu tới context của một span khác.

## 5. Tạo span có links bằng SpanBuilder

Trong OpenTelemetry Java, links được khai báo trên `SpanBuilder` trước khi gọi `startSpan()`. Có thể thêm một link chỉ với `SpanContext`, hoặc kèm attributes mô tả quan hệ:

```java
Span span = tracer.spanBuilder("report.aggregate")
    .setNoParent()
    .setSpanKind(SpanKind.INTERNAL)
    .addLink(sourceSpanContext)
    .startSpan();
```

Với nhiều nguồn:

```java
SpanBuilder builder = tracer.spanBuilder("report.aggregate")
    .setNoParent()
    .setSpanKind(SpanKind.INTERNAL);

for (SpanContext source : sourceContexts) {
    if (source.isValid()) {
        builder.addLink(source);
    }
}

Span aggregateSpan = builder.startSpan();
try (Scope scope = aggregateSpan.makeCurrent()) {
    aggregateReports();
} finally {
    aggregateSpan.end();
}
```

`sourceContexts` là các `SpanContext` đã được lấy từ message metadata hoặc lưu lại từ các hoạt động nguồn. Cần kiểm tra tính hợp lệ trước khi thêm link và giới hạn số links theo yêu cầu vận hành, khả năng backend và giới hạn dữ liệu của hệ thống.

Có thể thêm attributes cho link để mô tả quan hệ, chẳng hạn loại nguồn hoặc vị trí message trong batch:

```java
Attributes linkAttributes = Attributes.of(
    AttributeKey.stringKey("batch.source"), "kafka",
    AttributeKey.longKey("batch.position"), 12L);

Span aggregateSpan = tracer.spanBuilder("orders.batch_process")
    .setNoParent()
    .setSpanKind(SpanKind.CONSUMER)
    .addLink(sourceSpanContext, linkAttributes)
    .startSpan();
```

Các thuộc tính trên link cần ngắn gọn và có ý nghĩa. Không đưa payload message, token, dữ liệu cá nhân hoặc một tập ID lớn vào link attributes. Hãy dùng semantic conventions của messaging khi phù hợp và namespace nghiệp vụ có quy ước rõ ràng khi cần thuộc tính riêng.

## 6. Links trong xử lý batch và fan-in

Một trường hợp điển hình là consumer nhận nhiều message cùng lúc. Mỗi message có thể được publish bởi một request khác nhau và mang một `SpanContext` riêng. Consumer chỉ tạo một span cho batch nên không thể có nhiều parent. Dùng link tới context của từng message giúp giữ quan hệ với tất cả producer.

```mermaid
sequenceDiagram
    participant P1 as Order Service A
    participant P2 as Order Service B
    participant P3 as Order Service C
    participant Q as Message Broker
    participant W as Batch Worker
    P1->>Q: Publish message A + context A
    P2->>Q: Publish message B + context B
    P3->>Q: Publish message C + context C
    Q->>W: Deliver batch A, B, C
    Note over W: One CONSUMER span with links to A, B and C
```

Ví dụ code rút gọn:

```java
SpanBuilder builder = tracer.spanBuilder("orders.consume_batch")
    .setNoParent()
    .setSpanKind(SpanKind.CONSUMER)
    .setAttribute("messaging.system", "kafka")
    .setAttribute("messaging.operation.type", "process");

for (Message message : batch) {
    Context messageContext = propagator.extract(
        Context.root(), message.headers(), messageHeaderGetter);
    SpanContext source = Span.fromContext(messageContext).getSpanContext();
    if (source.isValid()) {
        builder.addLink(source);
    }
}

Span batchSpan = builder.startSpan();
try (Scope scope = batchSpan.makeCurrent()) {
    processBatch(batch);
} finally {
    batchSpan.end();
}
```

Đây là minh họa cách thu thập context từ từng message; kiểu `Message`, `headers()` và `messageHeaderGetter` cần thay bằng API của broker/client đang sử dụng. Nếu instrumentation messaging đã tạo span và xử lý propagation, hãy dùng dữ liệu context mà instrumentation cung cấp thay vì extract lặp lại.

Không phải mọi batch đều cần một span duy nhất. Nếu mỗi message được xử lý độc lập và cần quan sát riêng lỗi/thời gian, có thể tạo span cho từng message. Nếu worker thực hiện một thao tác tổng hợp chung trên toàn batch, một span consumer cho batch với links tới các message nguồn thường diễn đạt đúng hơn.

## 7. Tác vụ bất đồng bộ và công việc chạy nền

Không phải mọi tác vụ được khởi chạy bởi request đều cần là span con. Hãy xem xét quan hệ thực tế:

- **Tiếp nối trực tiếp:** request tạo task và task là một phần của kết quả request; truyền context để task span là con có thể phù hợp.
- **Tách vòng đời:** request chỉ yêu cầu lập lịch, còn task chạy sau đó với vòng đời độc lập; một root span mới có link tới span khởi tạo có thể giúp giữ quan hệ nguồn mà không làm trace request kéo dài theo công việc nền.
- **Nhiều nguồn:** một tác vụ tổng hợp được kích hoạt bởi nhiều request hoặc event; dùng nhiều links.

Ví dụ request lên lịch một tác vụ xử lý nền. Tại thời điểm nhận yêu cầu, lưu `SpanContext` của span khởi tạo cùng metadata công việc. Khi worker thực thi, tạo root span riêng và thêm link tới context đã lưu:

```java
SpanContext schedulingContext = Span.current().getSpanContext();
jobStore.save(jobId, schedulingContext);

// Ở worker khi job bắt đầu:
Span jobSpan = tracer.spanBuilder("invoice.generate")
    .setNoParent()
    .setSpanKind(SpanKind.INTERNAL)
    .addLink(schedulingContext)
    .startSpan();

try (Scope scope = jobSpan.makeCurrent()) {
    generateInvoice(jobId);
} finally {
    jobSpan.end();
}
```

Trong triển khai thực tế, `SpanContext` phải được serialize thành dữ liệu tương thích để lưu qua hàng đợi hoặc database; không lưu đối tượng Java trong bộ nhớ nếu worker chạy ở tiến trình khác. Chỉ lưu trace ID, span ID, trace flags và trace state cần thiết theo định dạng propagation đã chọn. Bảo vệ metadata này như dữ liệu telemetry và áp dụng thời hạn lưu trữ phù hợp.

Nếu task thực sự cần tiếp tục cùng trace và parent còn ý nghĩa, có thể truyền context rồi tạo span con. Nếu task là một công việc độc lập về thời gian hoặc cần giới hạn trace request, link thường rõ nghĩa hơn. Không chọn links chỉ vì việc truyền context bất đồng bộ khó cấu hình; hãy sửa propagation nếu nghiệp vụ yêu cầu quan hệ parent.

## 8. Fan-out, fan-in và workflow phân tán

Trong fan-out, một thao tác cha tạo nhiều tác vụ con. Nếu các tác vụ là phần thực thi trực tiếp của thao tác cha, chúng có thể là span con trong cùng trace. Nếu mỗi tác vụ được tách thành workflow độc lập hoặc được xử lý ở thời điểm khác, có thể tạo trace riêng và link về span khởi tạo.

Trong fan-in, một thao tác tổng hợp nhận kết quả từ nhiều nhánh. Một span chỉ có thể có một parent nên không thể biểu diễn tất cả nhánh bằng cây cha–con. Links cho phép span tổng hợp tham chiếu tới các span hoàn tất ở những nhánh khác nhau.

```mermaid
flowchart TD
    A[Request: build dashboard] --> B[Fetch sales]
    A --> C[Fetch inventory]
    A --> D[Fetch payments]
    B -. link .-> E[Aggregate dashboard]
    C -. link .-> E
    D -. link .-> E
```

Nếu ba nhánh vẫn là tác vụ con đồng bộ của request, có thể giữ parent–child. Nếu dashboard được tổng hợp sau khi các workflow riêng hoàn tất, span tổng hợp có thể là root span mới và links tới ba kết quả nguồn. Mô hình cần phản ánh vòng đời và ranh giới nghiệp vụ, không chỉ cấu trúc code.

## 9. Sampling khi sử dụng links

Sampler được gọi khi span bắt đầu. Với head sampling, thông tin có sẵn trên `SpanBuilder` trước `startSpan()` có thể được sampler xem xét, gồm parent context, span kind, attributes ban đầu và links. Vì vậy, hãy thêm links trước khi start nếu chính sách sampling cần dùng chúng.

Một điểm cần phân biệt: link không biến context được tham chiếu thành parent. Với `ParentBased` sampler, quyết định cho span mới được xác định theo parent context của nó; links không tự động khiến span kế thừa sampled flag từ mọi span được link. Nếu span được tạo với `setNoParent()`, sampler root được áp dụng. Muốn sampling dựa trên thông tin links, cần sampler tùy chỉnh có xét các links được truyền vào và kiểm thử hành vi đó.

Tail sampling ở Collector có thể đánh giá trace sau khi nhận nhiều span, nhưng span được link có thể thuộc trace khác. Việc có link không bảo đảm Collector tự động giữ cả trace nguồn và trace đích. Nếu cần giữ các trace liên quan, phải thiết kế chính sách sampling và khả năng truy xuất ở backend tương ứng; không giả định link tạo ra một đơn vị sampling chung.

## 10. Links không thay thế context propagation

Propagation truyền context qua ranh giới tiến trình để dịch vụ nhận biết hoạt động trước đó. Parent–child là kết quả thường gặp khi dịch vụ nhận extract context và tạo span mới với context đó. Links là quan hệ tham chiếu được ghi trong span mới.

Hai cơ chế giải quyết hai nhu cầu khác nhau:

| Nhu cầu | Cơ chế phù hợp |
|---|---|
| Dịch vụ downstream tiếp tục cùng request | Inject/extract context và tạo span với parent đã extract |
| Consumer xử lý một message đơn theo luồng tiếp nối | Propagate context của message; chọn parent theo mô hình xử lý |
| Consumer xử lý batch từ nhiều trace | Extract từng message context và thêm links tới các nguồn |
| Task nền chạy độc lập nhưng cần truy về request đã lập lịch | Lưu SpanContext nguồn và thêm link vào root span của task |
| Nhiều workflow đóng góp vào một thao tác tổng hợp | Links tới các span nguồn |

Không thể sửa lỗi mất trace qua HTTP bằng cách thêm link thủ công nếu quan hệ thực tế là lời gọi đồng bộ cần parent. Hãy kiểm tra `traceparent`, propagator, instrumentation HTTP và context hiện tại. Ngược lại, không nên ép một batch nhiều nguồn thành một trace cha–con duy nhất chỉ để tránh cấu hình links.

## 11. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Tạo root span bằng `setNoParent()` trong request đang có context | Trace bị tách khỏi request gốc | Dùng current context hoặc parent đã extract |
| Chọn một message bất kỳ làm parent của batch | Các message nguồn khác không được thể hiện tương đương | Tạo span batch và thêm links tới các producer context |
| Dùng links thay cho propagation trong HTTP đồng bộ | Trace không có quan hệ parent–child cần thiết | Sửa inject/extract và instrumentation client/server |
| Tạo span con cho tác vụ chạy nhiều giờ chỉ để giữ liên kết | Trace request bị kéo dài hoặc khó đọc | Cân nhắc root span riêng với link về span lập lịch |
| Thêm links sau khi span đã start | Không thể cung cấp links ban đầu cho sampler qua builder | Thu thập context và thêm links trước `startSpan()` |
| Thêm quá nhiều links hoặc attributes lớn | Tăng kích thước span và chi phí lưu trữ | Giới hạn nguồn, chọn metadata tối thiểu và theo dõi kích thước |
| Dùng link như event | Mất ý nghĩa giữa sự kiện nội bộ và quan hệ với span khác | Dùng span event cho sự kiện xảy ra trong span; link cho SpanContext khác |
| Giả định link tự động truyền sampled flag | Sampling và khả năng truy xuất không như mong đợi | Hiểu parent-based sampling và kiểm thử chính sách riêng |

Một vấn đề khác là giữ `SpanContext` quá lâu hoặc lưu nó mà không có định dạng rõ ràng. Khi cần liên kết qua thời gian hoặc tiến trình, serialize context theo chuẩn propagation và bảo vệ dữ liệu đã lưu. Không tạo trace ID giả để thay thế context không hợp lệ.

## 12. Quy trình thiết kế quan hệ span

Khi thiết kế trace cho một workflow, hãy trả lời lần lượt:

1. Thao tác mới có thực sự là một phần của hoạt động cha không?
2. Có một parent duy nhất đại diện đúng cho thao tác mới không?
3. Context hiện tại hoặc context từ xa đã được truyền và extract đúng chưa?
4. Thao tác chạy đồng bộ, bất đồng bộ, độc lập hay tổng hợp từ nhiều nguồn?
5. Nếu có nhiều nguồn, cần thêm links tới những SpanContext nào?
6. Những links và attributes nào cần có ngay trước `startSpan()` để sampler đánh giá?
7. Backend và chính sách sampling có giữ được các trace liên quan theo yêu cầu điều tra không?

Sau khi triển khai, kiểm tra trace ở backend bằng một request đại diện. Xác nhận trace ID và parent span ID của các span đồng bộ; xác nhận links trỏ tới đúng trace/span nguồn trong workflow bất đồng bộ hoặc batch; kiểm tra các span không bị nhân đôi bởi Java Agent và instrumentation thủ công. Với job nền, xác nhận trace riêng có thể truy ngược tới request khởi tạo qua link.

## 13. Nguyên tắc thiết kế

Dùng parent–child khi một thao tác thực sự tiếp nối hoặc nằm trong phạm vi của một thao tác cha và có một parent phù hợp. Dùng links khi cần giữ mối liên hệ tới một hoặc nhiều hoạt động khác mà không tạo quan hệ phân cấp, đặc biệt với batch, fan-in và tác vụ nền có vòng đời độc lập. Truyền context đúng qua HTTP, messaging và thread boundary; thêm links trước khi bắt đầu span; và chọn sampling policy hiểu đúng sự khác biệt giữa parent và links.

Với các nguyên tắc đó, trace trong ứng dụng Java/Spring Boot có thể thể hiện rõ luồng request đồng bộ, các công việc bất đồng bộ và những quy trình tổng hợp nhiều nguồn. Người vận hành vừa đọc được cây xử lý chính, vừa lần theo các quan hệ liên quan mà không làm sai cấu trúc của trace.
