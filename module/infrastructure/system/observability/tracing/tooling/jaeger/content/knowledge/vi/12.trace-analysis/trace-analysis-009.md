# Theo dõi span link và quan hệ ngoài cây cha con

## Mục tiêu

Trong truy vết phân tán, quan hệ parent-child mô tả một operation được thực hiện trong phạm vi operation khác. Tuy nhiên, không phải mọi quan hệ nhân quả đều phù hợp với một cây cha con duy nhất. Một message consumer có thể xử lý nhiều message do nhiều producer tạo ra; một workflow có thể tổng hợp kết quả từ nhiều request độc lập; một tác vụ nền có thể bắt đầu sau khi request gốc đã kết thúc. Trong những tình huống này, **span link** giúp biểu diễn mối liên hệ giữa các span mà không ép chúng vào cùng một cây.

OpenTelemetry cho phép một span chứa nhiều links tới các `SpanContext` khác. Link có thể trỏ tới span trong cùng trace hoặc một trace khác. Nó thể hiện mối liên hệ hoặc quan hệ nhân quả mà ứng dụng muốn giữ lại, nhưng không thay đổi Trace ID, Span ID hay Parent Span ID của span hiện tại. Jaeger v2 nhận span qua OTLP, lưu và truy vấn chúng; việc phân tích link giúp người vận hành lần theo các workflow bất đồng bộ, fan-in, batch processing và các luồng công việc có nhiều nguồn đầu vào.

Sau bài học, bạn có thể:

- Phân biệt parent-child relationship với span link.
- Nhận diện khi nào nên dùng parent context và khi nào nên tạo link.
- Mô hình hóa batch consumer, fan-in và tác vụ bất đồng bộ bằng links.
- Truyền SpanContext qua message headers và tạo link trong OpenTelemetry SDK.
- Hiểu ảnh hưởng của link tới sampling và cách thêm link trước khi span bắt đầu.
- Theo dõi Trace ID được liên kết và phân tích dữ liệu trong Jaeger.
- Tránh giả định Jaeger tự động gộp các trace có link thành một trace duy nhất.

## Parent-child và span link khác nhau thế nào?

Parent-child là quan hệ phân cấp của span. Một span con có cùng Trace ID với span cha và mang Parent Span ID trỏ tới Span ID của cha. Khi hiển thị, các span này tạo thành cây trong một trace.

Span link là một tham chiếu từ span hiện tại tới một `SpanContext` khác. Link không đặt span được tham chiếu làm parent. Span hiện tại vẫn giữ parent context riêng hoặc có thể là root span nếu được tạo không có parent. Vì vậy, link phù hợp khi cần thể hiện quan hệ giữa nhiều hoạt động độc lập mà không làm sai cấu trúc thời gian hoặc quyền sở hữu của trace.

| Đặc điểm | Parent-child | Span link |
|---|---|---|
| Mục đích | Biểu diễn quan hệ phân cấp và phạm vi thực thi | Biểu diễn mối liên hệ hoặc nhân quả giữa các span |
| Trace ID | Span con kế thừa Trace ID của parent | Span được link có thể thuộc cùng hoặc khác Trace ID |
| Parent Span ID | Trỏ tới Span ID của parent | Không thay đổi Parent Span ID của span hiện tại |
| Số quan hệ | Một span có tối đa một parent trực tiếp | Một span có thể có nhiều links |
| Cấu trúc | Tạo cây span | Tạo quan hệ tham chiếu ngoài cây |
| Tình huống điển hình | HTTP server gọi HTTP client đồng bộ | Batch consumer nhận nhiều message từ nhiều producer |

Ví dụ, `checkout-service` nhận một HTTP request rồi gọi `inventory-service` đồng bộ. Span client gọi inventory thường là child của span server checkout. Đây là quan hệ parent-child vì operation downstream nằm trong phạm vi xử lý request.

Ngược lại, một worker nhận 100 message từ 100 request khác nhau rồi xử lý chúng trong một batch. Tạo một span consumer duy nhất làm child của một producer bất kỳ sẽ gây hiểu nhầm rằng 99 message còn lại thuộc cùng một parent. Một root span mới có nhiều links tới context của các message producer phản ánh đúng hơn quan hệ fan-in.

## Khi nào nên dùng span link?

### Batch consumer và fan-in

Một consumer có thể lấy nhiều message từ queue rồi xử lý chung. Mỗi message có thể được tạo trong một trace riêng. Consumer span đại diện cho một batch có thể liên kết tới context của tất cả message đầu vào.

```mermaid
flowchart TD
    P1[Producer A<br/>Trace A] -->|message A| Q[Message queue]
    P2[Producer B<br/>Trace B] -->|message B| Q
    P3[Producer C<br/>Trace C] -->|message C| Q
    Q --> W[Batch consumer span]
    W -. link .-> P1
    W -. link .-> P2
    W -. link .-> P3
    W --> R[Persist batch result]
```

Span consumer có thể là root của trace xử lý batch và chứa links tới nhiều producer contexts. Mỗi link giữ lại quan hệ với một message nguồn mà không chọn một producer duy nhất làm parent.

### Workflow bất đồng bộ

Một request có thể ghi nhận công việc vào hàng đợi rồi trả response ngay. Worker xử lý message sau đó, có thể cách thời điểm request ban đầu nhiều phút hoặc lâu hơn. Tạo worker span là child trực tiếp của request span có thể khiến trace thể hiện một quan hệ thời gian kéo dài qua nhiều tiến trình hoặc làm phức tạp vòng đời trace. Tùy semantics và thời gian xử lý, có thể dùng parent propagation nếu worker thực sự tiếp tục operation đó; dùng link nếu worker bắt đầu một operation độc lập nhưng cần tham chiếu tới request đã tạo công việc.

### Fan-in từ nhiều nguồn

Một workflow tổng hợp kết quả từ nhiều service hoặc nhiều event. Span tổng hợp có thể liên kết tới các span nguồn. Links thể hiện quan hệ tham chiếu nhiều-nhiều mà cây parent-child không biểu diễn được một cách trung thực.

### Tác vụ định kỳ hoặc xử lý lại

Một scheduled job hoặc replay job có thể liên hệ với một hoặc nhiều trace đã tạo ra dữ liệu đầu vào. Tạo root span cho lần chạy mới và link tới các context nguồn giúp giữ mối liên hệ điều tra mà không giả định tác vụ mới là phần tiếp tục đồng bộ của một request cũ.

### Khi không cần link

Không dùng link chỉ vì một request đi qua nhiều service. Với HTTP/RPC đồng bộ, hãy truyền context và tạo parent-child như thông thường. Link nên thể hiện quan hệ ngoài cây cha con, chẳng hạn nhiều nguồn đầu vào, quan hệ bất đồng bộ hoặc một mối liên hệ cần giữ nhưng không muốn kế thừa parent.

## Span link chứa thông tin gì?

Một link tham chiếu tới SpanContext, bao gồm Trace ID, Span ID, trace flags và tracestate nếu có. Link cũng có thể mang attributes riêng để mô tả loại quan hệ hoặc metadata cần cho điều tra.

Ví dụ về link attributes:

| Attribute minh họa | Ý nghĩa |
|---|---|
| `messaging.operation.type=process` | Consumer đang xử lý message |
| `messaging.destination.name=orders` | Message đến từ destination orders |
| `app.link.role=primary-input` | Context được xem là nguồn đầu vào chính theo logic ứng dụng |
| `app.batch.position=3` | Vị trí message trong batch, nếu có giá trị hữu ích và được kiểm soát |

Các tên attribute trên chỉ minh họa. Khi instrument messaging, ưu tiên semantic conventions OpenTelemetry tương ứng với thư viện và phiên bản. Tránh đưa message payload, token, dữ liệu cá nhân hoặc ID có cardinality cao vào link attributes nếu không thực sự cần thiết.

Một span có thể có nhiều links. Số lượng links cần được cân nhắc vì batch rất lớn có thể làm span metadata nặng và tăng chi phí lưu trữ. Nếu một batch chứa hàng chục nghìn message, cân nhắc giới hạn kích thước batch, chia batch thành nhiều operation hoặc lưu mối liên hệ chi tiết ở một hệ thống phù hợp hơn.

## Tạo link bằng OpenTelemetry Java API

Trong OpenTelemetry Java, thêm link vào `SpanBuilder` trước khi gọi `startSpan()`. Việc này quan trọng vì sampler có thể xem links khi đưa ra quyết định sampling.

Ví dụ khái niệm: worker trích xuất context từ headers của một message, rồi tạo một root span mới có link tới producer span:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapPropagator;
import io.opentelemetry.context.propagation.TextMapGetter;
import io.opentelemetry.context.Scope;

TextMapGetter<MessageHeaders> getter = new TextMapGetter<>() {
    @Override
    public Iterable<String> keys(MessageHeaders carrier) {
        return carrier.keys();
    }

    @Override
    public String get(MessageHeaders carrier, String key) {
        return carrier.get(key);
    }
};

Context producerContext = propagator.extract(
        Context.root(), message.headers(), getter);
SpanContext producerSpanContext = Span.fromContext(producerContext)
        .getSpanContext();

var builder = tracer.spanBuilder("orders.process-batch")
        .setNoParent();

if (producerSpanContext.isValid()) {
    builder.addLink(producerSpanContext);
}

var consumerSpan = builder.startSpan();
try (Scope scope = consumerSpan.makeCurrent()) {
    process(message);
} catch (RuntimeException error) {
    consumerSpan.recordException(error);
    consumerSpan.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    consumerSpan.end();
}
```

Đây là ví dụ minh họa API; `MessageHeaders`, `message`, `propagator`, `tracer` và phần import `StatusCode` cần được cung cấp theo ứng dụng. Trong worker batch, lặp qua từng message, extract từng context và gọi `builder.addLink(...)` cho mỗi SpanContext hợp lệ trước `startSpan()`.

Nếu nghiệp vụ chỉ xử lý một message và semantics yêu cầu consumer tiếp tục trace của producer, có thể dùng extracted context làm parent thay vì `setNoParent()` và `addLink()`. Quyết định phải phản ánh quan hệ thực tế, không chọn link chỉ vì API hỗ trợ nhiều context.

### Tạo nhiều links cho batch

```java
var builder = tracer.spanBuilder("orders.process-batch")
        .setNoParent();

for (Message message : batch) {
    Context messageContext = propagator.extract(
            Context.root(), message.headers(), getter);
    SpanContext context = Span.fromContext(messageContext)
            .getSpanContext();

    if (context.isValid()) {
        builder.addLink(context);
    }
}

var batchSpan = builder.startSpan();
```

Mỗi message tạo một link tới producer context tương ứng. Cần xác nhận context thực sự được inject vào message headers ở phía producer và được extract bằng cùng propagation format ở consumer. Nếu headers bị mất hoặc middleware không giữ trace context, link không thể được tạo.

## Sampling và thời điểm tạo link

OpenTelemetry sampler có thể sử dụng links để quyết định sampling. Vì vậy, SDK yêu cầu links được cung cấp khi tạo span, trước khi `startSpan()` hoàn tất quyết định. Nếu tạo span trước rồi mới bổ sung quan hệ bằng cách sửa attributes thông thường, sampler ở thời điểm bắt đầu đã không nhìn thấy links.

ParentBased sampler dựa trên parent context. Một root span không có parent sẽ dùng root sampler; links không tự động biến một trong các linked spans thành parent. Nếu cần sampler xem link context hoặc attributes của link, cần chọn sampler hỗ trợ logic đó và kiểm tra hành vi của SDK đang dùng.

Với batch consumer, một số linked producer contexts có thể sampled và một số khác không sampled. Không nên tự đặt parent là một message bất kỳ chỉ để kế thừa sampled flag. Hãy xác định chính sách sampling cho batch span: root sampling, sampler có xét links hoặc tail sampling ở Collector có thể phù hợp hơn tùy yêu cầu.

Head sampling diễn ra tại SDK trước khi Jaeger nhận span. Nếu batch consumer span bị loại ở nguồn, links cũng không được gửi tới Jaeger. Tail sampling có thể quyết định sau khi nhận span, nhưng chỉ dựa trên những dữ liệu thực sự tới Collector. Nếu muốn giữ trace liên quan tới một số producer, phải thiết kế sampling và retention cho cả các trace nguồn lẫn trace xử lý batch.

## Quan sát links trong Jaeger

Jaeger v2 nhận OTLP spans có link và lưu các quan hệ này theo khả năng biểu diễn của data model và phiên bản backend/UI. Khi mở trace detail, chọn span có vai trò consumer hoặc workflow tổng hợp và kiểm tra khu vực References/Links hoặc thông tin liên kết trong span details nếu phiên bản Jaeger UI đang dùng hiển thị.

Khi thấy link, ghi lại:

- Trace ID và Span ID của span hiện tại.
- Parent Span ID của span hiện tại, nếu có.
- Trace ID và Span ID của context được link.
- Link attributes mô tả quan hệ.
- Trạng thái và thời điểm của cả span hiện tại lẫn span được tham chiếu.

Nếu UI không hiển thị link rõ ràng, kiểm tra dữ liệu span qua Query API hoặc payload OTLP ở một môi trường thử nghiệm để xác nhận link có được gửi và lưu. Khả năng hiển thị cụ thể phụ thuộc phiên bản Jaeger và UI; không suy luận rằng link đã mất chỉ vì cây span không vẽ một cạnh parent-child.

### Một link không tự động gộp hai trace

Nếu span A ở Trace ID `T1` link tới span B ở Trace ID `T2`, Jaeger vẫn có thể lưu hai trace riêng biệt. Link là tham chiếu giữa chúng, không phải lệnh hợp nhất hai Trace ID thành một trace. Tìm trace của consumer rồi dùng Trace ID trong link để tìm trace producer tương ứng. Có thể cần mở hai trace riêng và đối chiếu thời gian, service, operation cùng link attributes.

Nếu link trỏ tới span trong cùng Trace ID, trace vẫn có một cây parent-child riêng và link bổ sung quan hệ tham chiếu. Không cộng link vào parent-child tree khi phân tích critical path; link không chứng minh span được link là phần thực thi lồng bên trong span hiện tại.

## Quy trình điều tra workflow bất đồng bộ

Giả sử `order-api` ghi order event vào Kafka. Một worker gom nhiều event và xử lý batch. Khi một batch lỗi, người vận hành cần biết những request nào đã tạo ra các message trong batch.

1. Tìm trace của worker theo service và thời gian xử lý batch.
2. Mở span `orders.process-batch`.
3. Kiểm tra Links/References trong span detail.
4. Ghi lại các Trace ID và Span ID được tham chiếu.
5. Tìm từng trace producer theo Trace ID.
6. Kiểm tra operation tạo message, attributes và event tương ứng.
7. Đối chiếu thời điểm message được tạo, thời điểm worker nhận và xử lý batch.
8. Xác định message nguồn nào liên quan tới lỗi hoặc latency.

Nếu batch có nhiều links, có thể cần script hoặc công cụ truy vấn để lập danh sách Trace ID liên quan. Không giả định Jaeger UI tự động mở tất cả linked traces hoặc hiển thị chúng như một cây duy nhất.

## Chẩn đoán khi link không xuất hiện

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Consumer span không có links | Producer không inject context hoặc consumer không extract | Kiểm tra message headers và propagator hai phía |
| Chỉ có một link dù batch có nhiều message | Code chỉ extract message đầu tiên hoặc giới hạn links | Kiểm tra vòng lặp batch và builder.addLink |
| Link có Trace ID sai | Message headers bị ghi đè, tái sử dụng hoặc lấy nhầm context | Đối chiếu headers với producer span context |
| Consumer span trở thành child của producer không phù hợp | Một message được chọn làm parent cho cả batch | Dùng root span với nhiều links nếu batch có nhiều nguồn độc lập |
| Links không thấy trong Jaeger UI | UI/version không render hoặc exporter/storage mapping không giữ dữ liệu | Kiểm tra span detail, Query API và payload OTLP |
| Linked trace không tìm thấy | Trace nguồn chưa được sampled/export hoặc đã hết retention | Kiểm tra SDK sampling, export logs và retention |
| Sampler không xét link | Links được thêm sau startSpan hoặc sampler không hỗ trợ link logic | Thêm link trước startSpan và kiểm tra sampler implementation |
| Trace có links nhưng không có parent | Span được tạo bằng setNoParent có chủ đích | Kiểm tra thiết kế batch/fan-in; đây có thể là cấu trúc đúng |

Quy trình khoanh vùng:

1. Kiểm tra producer có inject Trace Context vào message headers không.
2. Kiểm tra consumer extract đúng propagation format và tạo SpanContext hợp lệ.
3. Xác nhận tất cả links được thêm trước `startSpan()`.
4. Kiểm tra span processor/exporter gửi span tới OTLP receiver.
5. Kiểm tra Jaeger pipeline và storage exporter.
6. Xác nhận UI hoặc Query API có thể đọc links theo phiên bản đang dùng.
7. Tìm riêng linked Trace ID để xác định trace nguồn có được lưu không.

## Thực hành có hướng dẫn

### Bài 1: so sánh parent với link

1. Tạo một producer span và inject context vào message header.
2. Ở consumer, thử tạo span dùng extracted context làm parent.
3. Gửi một message và tìm trace trong Jaeger.
4. Lặp lại với consumer root span và `addLink(producerSpanContext)`.
5. So sánh Trace ID, Parent Span ID và link reference.
6. Giải thích cách hai mô hình biểu diễn hai semantics khác nhau.

### Bài 2: batch consumer với nhiều links

1. Tạo ba message từ ba request độc lập, mỗi message mang W3C context riêng.
2. Consumer nhận cả ba message trong một batch.
3. Extract từng context và thêm ba links vào `process-batch` span trước `startSpan()`.
4. Export span qua OTLP tới Jaeger v2.
5. Kiểm tra link contexts trong span detail hoặc dữ liệu Query API.
6. Tìm ba trace producer bằng các Trace ID được tham chiếu.

### Bài 3: thử sampling và mất context

1. Chạy root sampler với tỷ lệ sampling thấp trong môi trường local.
2. Gửi batch có producer contexts với sampled flags khác nhau.
3. Quan sát batch span được sampler quyết định như thế nào.
4. Bỏ header propagation ở một message và xác nhận message đó không tạo link hợp lệ.
5. Khôi phục header và so sánh.
6. Ghi rõ khác biệt giữa link không được tạo, link được tạo nhưng trace nguồn không được lưu và link không hiển thị trong UI.

**Kết quả mong đợi:** hiểu được link giữ quan hệ tham chiếu, không thay parent-child, và có thể giúp truy ngược nhiều nguồn tạo ra một workflow bất đồng bộ.

## Checklist review

- [ ] Đã xác định quan hệ thực tế là parent-child hay link.
- [ ] Dùng parent context cho operation thực sự tiếp tục trong cùng trace.
- [ ] Dùng links cho fan-in, batch hoặc quan hệ độc lập cần tham chiếu nhiều nguồn.
- [ ] Producer inject context vào message headers.
- [ ] Consumer extract context bằng propagator tương thích.
- [ ] Links được thêm vào SpanBuilder trước `startSpan()`.
- [ ] Span hiện tại không kế thừa nhầm một parent từ nhiều message độc lập.
- [ ] Link attributes có ý nghĩa và không chứa dữ liệu nhạy cảm.
- [ ] Đã đánh giá số lượng links và kích thước span metadata.
- [ ] Sampling policy phù hợp với root span và linked contexts.
- [ ] Đã kiểm tra link trong Jaeger UI hoặc dữ liệu Query API.
- [ ] Đã tìm riêng các Trace ID được tham chiếu và xác nhận retention.
- [ ] Không giả định Jaeger tự động hợp nhất các trace có link.

## Nguyên tắc ghi nhớ

Parent-child tạo cấu trúc cây và xác định phạm vi thực thi; span link tạo quan hệ tham chiếu mà không đổi parent hoặc Trace ID của span hiện tại. Links hữu ích cho batch consumer, fan-in và workflow bất đồng bộ có nhiều nguồn. Hãy inject/extract context đúng cách, thêm link trước khi bắt đầu span để sampler có thể xem xét, rồi kiểm tra các Trace ID được tham chiếu trong Jaeger. Một link không tự động hợp nhất hai trace và không bảo đảm trace nguồn đã được lưu.

## Tài liệu tham khảo

- [OpenTelemetry Trace API — Span Links](https://opentelemetry.io/docs/specs/otel/trace/api/#link) — định nghĩa link và cách thêm link khi tạo span.
- [OpenTelemetry Trace SDK — Sampling](https://opentelemetry.io/docs/specs/otel/trace/sdk/#sampling) — sampler, parent context và ảnh hưởng của links tới sampling.
- [OpenTelemetry Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/) — inject/extract context qua service và message boundary.
- [OpenTelemetry Messaging Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/messaging/messaging-spans/) — mô hình span và links cho messaging producer/consumer.
- [OpenTelemetry Java API](https://opentelemetry.io/docs/languages/java/api/) — tạo span, context và sử dụng SDK trong Java.
- [Jaeger v2 Documentation](https://www.jaegertracing.io/docs/2.23/) — tiếp nhận OTLP, lưu trace và phân tích trong Query/UI.
