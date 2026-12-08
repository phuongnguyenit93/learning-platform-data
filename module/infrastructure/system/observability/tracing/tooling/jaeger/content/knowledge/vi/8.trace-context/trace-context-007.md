# Tác vụ nền, tác vụ tách rời và lựa chọn bắt đầu trace mới

Trong hệ thống Java, một request HTTP có thể khởi chạy công việc chạy sau khi response đã trả về: gửi email, xử lý ảnh, đồng bộ dữ liệu, phát sự kiện hoặc chạy một job trong hàng đợi. Khi đó, nhóm phát triển cần quyết định trace của tác vụ nền tiếp tục trace của request ban đầu, hay bắt đầu một trace mới có liên kết đến request đó.

Với Jaeger v2 và OpenTelemetry, quyết định này được thể hiện qua trace context, quan hệ parent-child và span link. Chọn đúng quan hệ giúp timeline phản ánh đúng luồng xử lý, tránh giữ một trace mở quá lâu, đồng thời vẫn bảo toàn khả năng lần từ công việc nền về request đã tạo ra nó.

## 1. Phân biệt tác vụ bất đồng bộ và tác vụ tách rời

Hai khái niệm thường bị dùng thay thế nhau nhưng không hoàn toàn giống nhau:

- **Tác vụ bất đồng bộ (asynchronous task):** công việc được thực hiện trên thread, executor, callback hoặc worker khác với nơi khởi tạo. Nó có thể vẫn là một phần logic của request ban đầu.
- **Tác vụ tách rời (detached/background task):** công việc có vòng đời và khả năng hoàn tất độc lập với request khởi tạo. Request có thể trả response trước khi công việc bắt đầu hoặc hoàn tất; công việc có thể retry, chạy lại hoặc tồn tại lâu hơn request.

Ví dụ, một request gọi `CompletableFuture` rồi chờ kết quả trước khi trả response là bất đồng bộ về cách thực thi, nhưng vẫn có thể là một phần trực tiếp của trace request. Ngược lại, request ghi một message vào queue rồi trả `202 Accepted`; worker xử lý message vài phút sau là tác vụ nền có vòng đời riêng.

Không nên quyết định tạo trace mới chỉ dựa trên việc code có chạy trên thread khác. Câu hỏi quan trọng là quan hệ nghiệp vụ và thời gian: tác vụ có phải một phần của thao tác đang được request chờ kết quả không, hay là công việc độc lập được khởi động bởi request?

## 2. Trace context cần được truyền qua ranh giới bất đồng bộ

OpenTelemetry lưu span hiện hành trong `Context`. Khi một span được activate, `Span.current()` đọc span từ context của thread hiện tại. Nếu công việc được chuyển sang executor hoặc message broker, context cần được truyền cùng công việc nếu muốn tiếp tục quan hệ truy vết.

Trong HTTP, propagator thường inject và extract W3C Trace Context qua header `traceparent` và có thể cả `tracestate`. Với message broker, ứng dụng cần ghi trace context vào message headers hoặc metadata và consumer extract lại khi xử lý.

Trace context không phải payload nghiệp vụ. Nó mang thông tin liên kết quan sát như trace ID, span ID, flags và có thể cả baggage. Baggage có thể đi qua nhiều dịch vụ, vì vậy chỉ truyền các giá trị cần thiết và không đưa token, dữ liệu cá nhân hoặc bí mật vào đó.

### Truyền context qua Executor trong Java

Khi tạo task trong lúc một span đang active, capture context hiện tại và bọc Runnable/Callable bằng `Context.wrap`:

```java
Context taskContext = Context.current();

executor.execute(taskContext.wrap(() -> {
    log.info("Bắt đầu xử lý tác vụ nền");
    processOrder();
}));
```

`Context.wrap` activate context đã capture trong thời gian task chạy và khôi phục context trước đó khi task kết thúc. Span được tạo bên trong task có thể trở thành span con của span đang active trong context đã capture.

OpenTelemetry Java agent instrument một số thư viện executor và framework để truyền context tự động. Nếu dùng thư viện được hỗ trợ, không cần bọc thêm một lần nếu việc đó gây lặp hoặc thay đổi context. Với executor tự tạo hoặc callback không được instrument, hãy kiểm tra tài liệu của agent/SDK và dùng wrapper rõ ràng.

### Truyền context qua message broker

Với queue hoặc broker, thread context không tự đi theo message. Producer cần inject context vào metadata; consumer extract context trước khi tạo span xử lý.

Ví dụ khái quát với OpenTelemetry Java API:

```java
TextMapPropagator propagator =
    openTelemetry.getPropagators().getTextMapPropagator();

// Producer: inject context vào message headers.
propagator.inject(Context.current(), message.headers(),
    (carrier, key, value) -> carrier.put(key, value));

// Consumer: extract context từ message headers.
Context parentContext = propagator.extract(Context.root(), message.headers(),
    (carrier, key) -> carrier.get(key));

Span span = tracer.spanBuilder("process order message")
    .setParent(parentContext)
    .startSpan();
try (Scope scope = span.makeCurrent()) {
    processOrder(message);
} catch (RuntimeException e) {
    span.recordException(e);
    span.setStatus(StatusCode.ERROR);
    throw e;
} finally {
    span.end();
}
```

Đoạn code minh họa carrier có API `headers()`, `put` và `get`; thay bằng adapter phù hợp với Kafka, RabbitMQ, JMS hoặc broker thực tế. Nếu dùng OpenTelemetry instrumentation có sẵn cho client/consumer, ưu tiên cơ chế chuẩn của instrumentation để tránh inject/extract trùng lặp.

## 3. Khi nào nên giữ quan hệ parent-child?

Dùng parent-child khi span mới mô tả một phần trực tiếp của thao tác cha và cần được xem như một nhánh trong cùng trace.

Các tình huống thường phù hợp:

- Request gọi một tác vụ trên executor rồi chờ kết quả trước khi trả response.
- Một request gọi nhiều service song song và tổng hợp kết quả trước khi hoàn tất.
- Một callback hoặc future tiếp tục công việc của request, và trace context được truyền đúng.
- Consumer xử lý message trong một luồng mà quan hệ nhân quả với thao tác gửi message cần được thể hiện trực tiếp, thời gian chờ không làm trace trở nên quá dài hoặc khó vận hành.

Trong mô hình này, span con giữ cùng trace ID và có parent span ID trỏ đến span cha. Jaeger hiển thị chúng trong cùng trace, giúp đọc một luồng request từ đầu đến cuối.

Ví dụ dùng context capture với executor:

```java
Context parent = Context.current();

CompletableFuture<Result> future = CompletableFuture.supplyAsync(
    parent.wrap(() -> {
        Span span = tracer.spanBuilder("calculate price").startSpan();
        try (Scope scope = span.makeCurrent()) {
            return calculatePrice();
        } finally {
            span.end();
        }
    }),
    executor
);

Result result = future.join();
```

`Context.wrap(Supplier)` trả về một `Supplier` được chạy trong context đã capture; cần dùng phiên bản OpenTelemetry Context API tương thích. Trong ứng dụng thực tế, nếu Java agent đã instrument `CompletableFuture` và executor đang dùng, kiểm tra context propagation trước khi thêm wrapper thủ công.

### Hệ quả của trace dài

Nếu request enqueue một message rồi trả response, nhưng worker xử lý message nhiều giờ sau và vẫn dùng parent-child, trace có thể kéo dài từ lúc request ban đầu đến khi worker kết thúc. Điều này có thể gây khó khăn cho việc tìm kiếm, sampling, retention và diễn giải duration. Một trace dài không mặc nhiên sai, nhưng cần cân nhắc liệu nó có phản ánh đúng một đơn vị công việc mà người vận hành muốn quan sát hay không.

Với queue có độ trễ lớn, retry nhiều lần hoặc công việc kéo dài qua nhiều giai đoạn, span link và trace mới thường giúp biểu diễn vòng đời rõ hơn.

## 4. Span link là gì và khác parent-child ra sao?

Span link biểu diễn quan hệ giữa các span mà không làm span được liên kết trở thành parent của span hiện tại. Span link có thể trỏ đến `SpanContext` của một span trong cùng trace hoặc trace khác.

| Đặc điểm | Parent-child | Span link |
|---|---|---|
| Trace ID | Span con dùng cùng trace ID với parent | Span được link có thể thuộc trace ID khác |
| Quan hệ | Cây cha-con | Quan hệ tham chiếu, không tạo parent |
| Parent span ID | Trỏ đến span cha | Không đổi parent; link lưu context được tham chiếu |
| Phù hợp | Một phần trực tiếp của cùng thao tác | Công việc liên quan nhưng có vòng đời độc lập, nhiều nguồn hoặc xử lý trễ |
| Hiển thị | Thường nằm trong cùng trace tree | Cách hiển thị/điều hướng phụ thuộc Jaeger UI và khả năng của backend |

Link hữu ích khi một span mới cần ghi nhận “công việc này được khởi tạo bởi span kia” nhưng không nên kéo dài trace cũ hoặc không có một parent duy nhất. Ví dụ worker xử lý một message sau thời gian chờ dài có thể tạo trace riêng và link đến producer span.

Một span có thể có nhiều link. Điều này hữu ích khi một tác vụ tổng hợp dữ liệu từ nhiều message hoặc nhiều sự kiện nguồn. Trong trường hợp đó, chọn một message làm parent có thể làm sai lệch quan hệ vì các message còn lại cũng là nguồn đầu vào thực sự.

Link nên được thêm khi tạo span, vì sampler có thể cần biết các link tại thời điểm quyết định sampling. Không nên giả định rằng thêm link sau khi span đã bắt đầu sẽ có tác dụng như mong muốn; API span thường nhận links qua `SpanBuilder` trước `startSpan()`.

## 5. Tạo trace mới cho tác vụ detached và link về request gốc

Khi worker có vòng đời độc lập, có thể bắt đầu một trace mới để mỗi lần xử lý job có timeline riêng. Nếu cần giữ liên kết về request đã tạo job, thêm link đến span context của request vào root span mới.

Ví dụ Java:

```java
SpanContext origin = Span.current().getSpanContext();

SpanBuilder builder = tracer.spanBuilder("process detached order job")
    .setNoParent();

if (origin.isValid()) {
    builder.addLink(origin);
}

Span jobSpan = builder.startSpan();
try (Scope scope = jobSpan.makeCurrent()) {
    processDetachedOrder();
} catch (RuntimeException e) {
    jobSpan.recordException(e);
    jobSpan.setStatus(StatusCode.ERROR);
    throw e;
} finally {
    jobSpan.end();
}
```

`setNoParent()` yêu cầu span mới không kế thừa parent hiện hành. `addLink(origin)` giữ mối liên hệ đến span đã khởi tạo công việc. Sau khi span mới được tạo, các span con trong job sẽ tiếp tục trace mới này.

Trong xử lý queue, producer context cần được inject vào message. Consumer extract context rồi lấy span context nguồn để tạo link:

```java
Context extracted = propagator.extract(Context.root(), headers, getter);
SpanContext producer = Span.fromContext(extracted).getSpanContext();

SpanBuilder builder = tracer.spanBuilder("consume order")
    .setNoParent();
if (producer.isValid()) {
    builder.addLink(producer);
}

Span consumerSpan = builder.startSpan();
try (Scope scope = consumerSpan.makeCurrent()) {
    processMessage();
} finally {
    consumerSpan.end();
}
```

Đây là mô hình minh họa cho worker tạo trace mới. Nếu muốn consumer span là span con trong trace producer, dùng `.setParent(extracted)` thay cho `.setNoParent().addLink(producer)`. Không dùng đồng thời cả hai cách nếu mục tiêu là tách trace; lựa chọn phải phản ánh quan hệ quan sát mong muốn.

### Khi nào tạo trace mới mà không cần link?

Nếu job chạy theo lịch định kỳ hoặc được khởi tạo độc lập, không có request/span nguồn cần truy ngược, tạo root span mới mà không thêm link. Có thể gắn job ID, loại job, lần chạy hoặc partition dưới dạng span attributes có kiểm soát. Không dùng trace ID làm business job ID hoặc idempotency key.

## 6. Chọn parent-child, link hay trace độc lập

| Tình huống | Mô hình khuyến nghị | Lý do |
|---|---|---|
| Request gọi executor và chờ kết quả | Parent-child | Công việc là một phần trực tiếp của request |
| Request fan-out nhiều lời gọi song song rồi chờ tất cả | Parent-child cho từng nhánh | Các nhánh là thành phần của cùng một thao tác tổng thể |
| Request enqueue job rồi trả response; worker chạy lâu sau đó | Trace mới + link về producer | Tách vòng đời job khỏi request, vẫn giữ quan hệ nguồn |
| Consumer xử lý message sau thời gian chờ dài | Trace mới + link hoặc parent-child tùy mục tiêu | Link tránh kéo trace qua thời gian chờ dài |
| Batch gom nhiều message để xử lý chung | Trace mới + nhiều links | Không có một parent duy nhất đại diện cho mọi nguồn |
| Cron job độc lập | Trace mới, không link | Không có request nguồn cần liên kết |
| Job retry nhiều lần | Trace riêng cho mỗi attempt, link đến nguồn/job trước nếu cần | Dễ phân tích từng lần chạy và lỗi retry |
| Công việc được tách có chủ đích khỏi request và không cần truy ngược | Trace mới độc lập | Giảm coupling giữa hai vòng đời |

Đây là hướng dẫn thiết kế, không phải quy tắc bắt buộc cho mọi hệ thống. Với công việc ngắn và có quan hệ nhân quả trực tiếp, parent-child dễ đọc. Với job dài, retry hoặc nhiều nguồn, trace mới cùng link thường thể hiện mô hình rõ ràng hơn.

## 7. Sampling khi bắt đầu trace mới

Parent-based sampler thường kế thừa quyết định sampling từ parent context. Khi tiếp tục parent-child, quyết định của trace gốc có thể ảnh hưởng đến span con qua sampled flag và sampler policy.

Khi gọi `setNoParent()` để tạo trace mới, span mới không còn kế thừa quyết định parent theo cách parent-based sampler thông thường. Sampler xử lý nó như root span mới, theo cấu hình của SDK. Việc thêm link không tự động có nghĩa trace mới sẽ kế thừa sampled decision của trace nguồn.

Điều này cần được tính đến khi thiết kế:

- Nếu trace gốc không được sample nhưng job mới có sampler độc lập, trace job vẫn có thể được giữ.
- Nếu trace gốc được sample, trace job mới không mặc nhiên được sample chỉ vì có link đến nó.
- Head sampler quyết định khi span bắt đầu; các thuộc tính hoặc kết quả chỉ có sau khi job chạy xong không thể được dùng để quyết định ở thời điểm đầu nếu chưa có cơ chế tương ứng.
- Tail sampling ở collector có thể chọn trace job theo lỗi, duration hoặc attributes đã nhận, nhưng policy cần xem xét từng trace riêng và không nên giả định link tự nối hai trace thành một đơn vị sampling.

Với tác vụ quan trọng, có thể dùng sampler root riêng cho worker hoặc tail sampling policy để tăng khả năng giữ trace lỗi. Hãy đánh giá lượng trace tăng thêm, tài nguyên collector và storage. Không đặt sampling 100% cho toàn bộ worker production nếu lưu lượng lớn mà chưa đánh giá chi phí.

## 8. Context propagation và vòng đời của message

Đối với queue, context cần được lưu trong metadata cùng message để tồn tại qua thời gian message nằm trong broker. Một số nguyên tắc:

1. Producer inject W3C Trace Context bằng propagator chuẩn vào headers/metadata.
2. Broker lưu và chuyển tiếp metadata cùng message.
3. Consumer extract context trước khi tạo span xử lý.
4. Chọn parent-child hay link dựa trên vòng đời và quan hệ nhân quả.
5. Ghi message ID, destination/topic, consumer group và attempt number dưới dạng attributes phù hợp, tránh dữ liệu nhạy cảm.
6. Xử lý trường hợp message không có context hoặc context không hợp lệ bằng root span mới.

Nếu broker hoặc framework đã có OpenTelemetry instrumentation, kiểm tra xem nó tự inject/extract và tạo producer/consumer span như thế nào. Thêm instrumentation thủ công trùng lặp có thể tạo hai span cho cùng một thao tác hoặc hai lần inject context.

### Message được xử lý nhiều lần

Khi retry, mỗi lần xử lý là một lần thực thi có thể cần span riêng. Có thể dùng một trace mới cho mỗi attempt và link về context của message gốc hoặc attempt trước. Nếu hệ thống giữ cùng trace xuyên suốt mọi lần retry, trace có thể rất dài và khó phân tích. Cần xác định rõ ID nào đại diện cho message, job và attempt; chúng là metadata nghiệp vụ, không thay thế trace/span ID.

### Batch nhận nhiều message

Khi một worker gom nhiều message rồi xử lý chung, span xử lý batch có thể link đến nhiều producer span context. Không nên chọn tùy tiện message đầu tiên làm parent cho toàn batch nếu các message độc lập. Giới hạn số link và kích thước metadata để tránh tạo span quá lớn; nếu batch rất lớn, có thể dùng một tập link đại diện hoặc ghi các quan hệ nghiệp vụ trong hệ thống message/job chuyên biệt.

## 9. Context, cancellation và deadline không phải một thứ

OpenTelemetry `Context` truyền span và các giá trị context liên quan đến telemetry. Nó không thay thế cơ chế timeout, cancellation hoặc lifecycle của framework xử lý request.

Khi request HTTP kết thúc, framework có thể hủy tác vụ gắn với request hoặc đóng tài nguyên liên quan. Một job được thiết kế để tiếp tục sau response cần có lifecycle độc lập: queue bền vững, worker, retry policy, deadline riêng và xử lý shutdown. Không nên giữ một object request hoặc transaction đã hết hiệu lực chỉ vì đã capture OpenTelemetry Context.

Tương tự, không dùng context của request làm nơi lưu mọi dữ liệu cần cho job. Hãy serialize dữ liệu nghiệp vụ cần thiết vào message/job record. Chỉ truyền trace context và baggage tối thiểu cho mục đích quan sát.

Nếu công việc thực sự phải dừng khi request bị hủy, hãy truyền cancellation/deadline bằng cơ chế của framework hoặc API tác vụ. Nếu công việc phải tiếp tục độc lập, không để cancellation của request vô tình dừng worker. Quyết định này thuộc thiết kế nghiệp vụ và runtime, không do parent-child hay span link tự quyết định.

## 10. Cách tìm các trace liên quan trong Jaeger

Khi dùng parent-child, các span nằm trong cùng trace ID. Tìm trace ID của request gốc sẽ hiển thị các span con nếu chúng đã được export, giữ lại và lưu thành công.

Khi dùng trace mới + link, có ít nhất hai trace ID:

- Trace của request tạo công việc.
- Trace của worker thực thi công việc.

Lưu trace ID nguồn và trace ID job trong log hoặc hệ thống điều phối nếu cần điều hướng hai chiều. Link được lưu trong dữ liệu span theo khả năng hỗ trợ của SDK và backend; cách Jaeger UI hiển thị hoặc điều hướng đến span được link phụ thuộc phiên bản và giao diện đang dùng. Nếu UI không cung cấp điều hướng trực tiếp, đọc span response qua Query API hoặc tìm trace nguồn/job bằng ID đã ghi.

Để điều tra một job:

1. Tìm log của request enqueue theo `trace_id`.
2. Lấy job/message ID từ log nghiệp vụ.
3. Tìm log của consumer theo job/message ID và lấy trace ID của lần xử lý.
4. Mở trace worker trong Jaeger, kiểm tra span link về producer context nếu có.
5. Mở trace request nguồn bằng trace ID gốc để xem vì sao job được tạo.
6. So sánh timestamp enqueue, thời điểm worker bắt đầu, các lần retry và thời điểm hoàn tất.

Không giả định hai trace có link sẽ luôn được gộp thành một trace tree trong UI. Link là quan hệ tham chiếu, không thay đổi trace ID.

## 11. Ví dụ hoàn chỉnh: request enqueue job và worker xử lý độc lập

Giả sử `order-service` nhận request tạo hóa đơn. Dịch vụ ghi job vào queue và trả response ngay. `invoice-worker` xử lý job sau đó; công việc có retry và có thể mất vài phút.

Luồng mong muốn:

```text
Trace A: HTTP request
  API server span
    └── enqueue invoice job span
             |
             | inject trace context vào message
             v
          Message broker
             |
             | worker extract context
             v
Trace B: background job
  process invoice span (root)
    ├── read order span
    ├── render invoice span
    └── upload document span

Trace B root span --link--> producer/enqueue span trong Trace A
```

Trong producer, lấy context hiện hành và inject vào message headers trước khi publish. Trong consumer, extract context, lấy `SpanContext` nguồn, tạo root span mới bằng `setNoParent()` và thêm link. Các span con bên trong worker tiếp tục Trace B.

Gắn các thuộc tính có ích như `messaging.destination.name`, `messaging.message.id`, `job.type` và `job.attempt` theo semantic conventions và quy ước của hệ thống. Kiểm tra phiên bản OpenTelemetry semantic conventions để dùng tên attribute tương thích. Không ghi nội dung message nhạy cảm vào span.

Nếu worker xử lý thất bại và retry, mỗi attempt có thể tạo span mới hoặc trace mới theo chính sách quan sát. Giữ cùng job ID để nhóm các lần thử trong log và hệ thống job; dùng link để liên hệ trace attempt với producer hoặc attempt trước khi cần.

## 12. Các lỗi thiết kế thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Span worker xuất hiện thành trace mới ngoài ý muốn | Context không được inject/extract hoặc mất khi chuyển thread | Kiểm tra propagator, message headers và executor instrumentation |
| Trace request kéo dài hàng giờ | Worker dùng parent-child dù job có vòng đời độc lập | Cân nhắc trace mới và link về producer |
| Trace job không liên hệ được request nguồn | Không lưu context hoặc không thêm span link | Inject context vào message và tạo link ở root span job |
| Log trong worker không có trace ID | Context không được activate trong thread xử lý | Dùng instrumentation hoặc wrap/extract context đúng cách |
| Worker trace bị sampling khác request | Trace mới dùng root sampler riêng | Thiết kế policy cho worker và kiểm tra head/tail sampling |
| Batch span chỉ có một parent không đúng nghĩa | Chọn một message làm parent cho nhiều nguồn | Tạo root span và link đến các producer span phù hợp |
| Job bị hủy khi request trả response | Tác vụ còn phụ thuộc lifecycle/cancellation của request | Dùng queue/worker lifecycle độc lập và deadline riêng |
| Jaeger UI không điều hướng đến span link | UI/version không hiển thị link theo cách mong đợi | Kiểm tra span data/Query API và lưu trace ID nguồn trong log |

## 13. Checklist lựa chọn mô hình trace

Trước khi triển khai một tác vụ nền, trả lời các câu hỏi sau:

- Request có chờ kết quả tác vụ trước khi hoàn tất không?
- Tác vụ có thể bắt đầu sau một khoảng chờ dài hoặc chạy lâu hơn retention mong muốn của trace request không?
- Có một parent duy nhất hay nhiều message/event cùng tạo nên công việc?
- Retry có cần được phân tích riêng theo từng attempt không?
- Cần truy ngược từ job về request nguồn, hay job hoàn toàn độc lập?
- Sampling của trace mới có cần chính sách riêng không?
- Context và baggage nào được phép truyền qua broker?
- Worker có lifecycle, timeout, cancellation và shutdown độc lập không?

Chọn parent-child khi tác vụ là phần trực tiếp của request và cần nằm trong cùng trace. Chọn trace mới + span link khi tác vụ có vòng đời riêng nhưng vẫn cần giữ quan hệ nguồn. Chọn trace mới độc lập khi không có nguồn cần liên kết. Với batch nhiều nguồn, dùng nhiều links thay vì ép các message thành một cây parent-child không đúng bản chất.

## 14. Nguyên tắc cần nhớ

- Bất đồng bộ không đồng nghĩa phải tạo trace mới; hãy dựa vào quan hệ nghiệp vụ và vòng đời.
- Dùng OpenTelemetry Context để truyền span context qua executor và callback; dùng propagator để truyền qua HTTP hoặc message metadata.
- Parent-child giữ các span trong cùng trace; span link tạo quan hệ tham chiếu mà không thay đổi parent.
- Với job dài, retry hoặc batch nhiều nguồn, trace mới cùng link thường giúp quan sát rõ hơn.
- Dùng `setNoParent()` khi thực sự muốn root span độc lập; thêm link trước `startSpan()`.
- Trace mới có quyết định sampling riêng; link không tự kế thừa sampled decision của trace nguồn.
- Không nhầm OpenTelemetry Context với cancellation/deadline hoặc dữ liệu nghiệp vụ của job.
- Lưu job/message ID như metadata nghiệp vụ; không dùng trace ID làm idempotency key.
- Jaeger có thể lưu quan hệ link theo dữ liệu span, nhưng cách UI điều hướng phụ thuộc phiên bản; giữ trace ID nguồn trong log để luôn truy ngược được.

Thiết kế trace cho tác vụ nền cần phản ánh đúng vòng đời và quan hệ nhân quả. Hãy truyền context khi công việc tiếp tục cùng request, dùng span link khi job cần một trace riêng nhưng vẫn liên quan đến request nguồn, và tạo trace độc lập cho công việc không có nguồn cần nối. Cách chọn này giúp Jaeger v2 trình bày trace dễ hiểu, hỗ trợ retry và xử lý dài hạn, đồng thời giữ được khả năng điều tra xuyên suốt hệ thống.
