# Số thuộc tính, độ dài giá trị, sự kiện và liên kết

Một span OpenTelemetry không chỉ chứa tên và thời gian bắt đầu/kết thúc. Nó còn có Resource, instrumentation scope, attributes, events, links, status và quan hệ với span khác. Mỗi thuộc tính, chuỗi dài, event hoặc link đều làm tăng công việc ghi nhận, giữ dữ liệu trong bộ nhớ, serialize, truyền qua OTLP, xử lý ở Collector và lưu trữ/index ở backend. Khi số request lớn, một vài trường dư thừa trên mỗi span có thể trở thành lượng dữ liệu rất lớn mỗi giây.

Tối ưu telemetry không có nghĩa là xóa mọi metadata. Attributes giúp phân tích theo route, status và dependency; events ghi lại mốc quan trọng bên trong operation; links thể hiện quan hệ nhân quả giữa các trace hoặc batch. Mục tiêu là chọn đúng thông tin, giới hạn số lượng và độ dài hợp lý, rồi đo tác động trên ứng dụng thực tế.

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, chương Hiệu năng và chi phí. Nội dung tập trung vào chi phí của số attributes, độ dài giá trị, span events và links; cách chọn dữ liệu cần giữ; cấu hình giới hạn trong OpenTelemetry Java SDK/agent; và đo tác động lên CPU, heap, network, Collector và backend.

## 1. Những thành phần làm tăng kích thước span

Một span thường chứa:
- Trace ID, Span ID, Parent Span ID và trace flags.
- Tên span, span kind, thời điểm bắt đầu/kết thúc và status.
- Resource attributes nhận diện service/process/deployment.
- Instrumentation scope name/version.
- Span attributes mô tả operation.
- Events, mỗi event có timestamp, name và attributes.
- Links, mỗi link tham chiếu một SpanContext và có thể có attributes.

~~~mermaid
flowchart TD
    A["Span"] --> B["Identity / timing / status"]
    A --> C["Attributes"]
    A --> D["Events"]
    A --> E["Links"]
    C --> F["Serialization / payload"]
    D --> F
    E --> F
    B --> F
    F --> G["OTLP / Collector / Backend"]
~~~

Không phải mọi trường đều có cùng chi phí. Một attribute string ngắn có chi phí nhỏ hơn một JSON string dài; một event có thể chứa nhiều attributes; một link chứa trace/span identity và metadata. Số lượng record và độ dài từng giá trị cùng quyết định payload.

### 1.1 Attributes

Attribute là cặp key/value có kiểu, gắn vào span, event, link, Resource hoặc metric data point. Ví dụ:

~~~java
span.setAttribute("http.request.method", "POST");
span.setAttribute("http.route", "/orders/{orderId}");
span.setAttribute("http.response.status_code", 201);
span.setAttribute("order.result", "accepted");
~~~

Attributes hữu ích khi giá trị có thể được lọc, nhóm hoặc so sánh trong truy vấn. Tuy nhiên, thêm nhiều key có thể:
- Tăng bộ nhớ cần để lưu span đang hoạt động hoặc đã kết thúc.
- Tăng thời gian tạo và serialize span.
- Tăng kích thước OTLP payload.
- Tăng số trường backend cần index.
- Tăng cardinality nếu giá trị thay đổi liên tục.

Không thêm attribute chỉ vì ứng dụng đang có sẵn biến đó. Hãy xác định câu hỏi điều tra mà trường đó giúp trả lời.

### 1.2 Độ dài giá trị

Một key có giá trị ngắn như `http.route=/orders/{id}` thường rẻ hơn một giá trị chứa request body, SQL statement hoặc stack trace dài. Giá trị lớn làm tăng:
- Allocation và copy trong ứng dụng.
- Heap retained trong queue/batch.
- CPU cho serialization và compression.
- Network bytes và thời gian truyền.
- Memory/CPU khi Collector decode và transform.
- Storage, indexing và query cost ở backend.

Độ dài key cũng có chi phí. Không tạo key động như `customer_12345_field`; dùng key ổn định và value phù hợp.

### 1.3 Events

Event là một mốc xảy ra trong vòng đời span, ví dụ retry, cache miss hoặc exception. Một event có timestamp, name và attributes.

~~~java
span.addEvent(
    "payment.retry",
    Attributes.of(
        AttributeKey.longKey("retry.count"), 2L,
        AttributeKey.stringKey("retry.reason"), "temporary_unavailable"
    )
);
~~~

Event phù hợp cho một số mốc rời rạc cần hiểu trong operation. Nếu ghi một event cho từng vòng lặp, từng record hoặc từng lần poll tần suất cao, số event trên span có thể tăng rất nhanh.

### 1.4 Links

Link liên kết span hiện tại với một SpanContext khác. Nó hữu ích khi quan hệ không phù hợp với parent-child thông thường, chẳng hạn xử lý batch nhận nhiều message hoặc một operation được kích hoạt bởi nhiều trace nguồn.

~~~java
Span span = tracer.spanBuilder("batch.process")
    .addLink(
        messageSpanContext,
        Attributes.of(
            AttributeKey.stringKey("messaging.operation.type"), "process"
        )
    )
    .startSpan();
~~~

Link chứa Trace ID/Span ID của context được tham chiếu và có thể có attributes. Nhiều link trên mỗi span làm tăng payload và có thể làm trace graph phức tạp hơn. Chỉ thêm link khi quan hệ nhân quả đó hữu ích cho việc điều tra.

## 2. Chi phí tích lũy theo lưu lượng

Một trường dư thừa có vẻ nhỏ ở một span có thể trở nên đáng kể khi nhân với số span mỗi giây.

Ví dụ minh họa:
- 2.000 spans/giây.
- Mỗi span có thêm 12 attributes.
- Mỗi attribute chiếm trung bình 80 bytes sau khi serialize (ước lượng đơn giản).

Phần payload tăng thêm xấp xỉ:

[
2{,}000 	imes 12 	imes 80 = 1{,}920{,}000 	ext{ bytes/giây}
]

Tức khoảng 1,92 MB/s trước khi xét compression và overhead khác. Con số thực tế phụ thuộc Protobuf encoding, key/value types, Resource grouping, batching và compression; phép tính chỉ cho thấy hiệu ứng nhân theo throughput.

### 2.1 Mô hình ước lượng

Có thể dùng mô hình khái niệm:

[
B_{span} approx B_{base}
+ A cdot B_{attr}
+ E cdot (B_{event} + A_e cdot B_{attr})
+ L cdot (B_{link} + A_l cdot B_{attr})
]

Trong đó:
- (A): số attributes trên span.
- (E): số events trên span.
- (L): số links trên span.
- (A_e): số attributes trung bình trên mỗi event.
- (A_l): số attributes trung bình trên mỗi link.
- Các (B): kích thước serialize trung bình của từng thành phần.

Tổng payload theo giây có thể ước lượng bằng:

[
B_{rate} approx spans_per_second 	imes B_{span}
]

Đây không phải công thức dự đoán chính xác wire size. Hãy dùng nó để xác định yếu tố nào cần đo: span rate, attribute count, string length, event count hay link count.

### 2.2 Chi phí không dừng ở network

Một attribute string dài không chỉ tốn bytes truyền. Nó còn được tạo, giữ trong SDK queue, serialize, giải nén/parse ở Collector, có thể được transform và index ở backend. Vì vậy, giảm dữ liệu ngay tại ứng dụng thường có lợi hơn chỉ bật gzip hoặc xóa field ở Collector.

## 3. Chọn attributes có giá trị chẩn đoán

Attributes nên trả lời câu hỏi cụ thể về operation. Các nhóm thường hữu ích:
- HTTP method, route template và status code.
- RPC system/service/method theo semantic conventions.
- Database system và operation name.
- Messaging system, destination và operation type.
- Error type hoặc outcome đã chuẩn hóa.
- Dependency/peer service ở dạng ổn định.
- Một số feature flags hoặc operation category có tập giá trị giới hạn.

### 3.1 Dùng route template thay URL/path thực

Không ghi path có định danh động:

~~~text
/orders/ORD-000012345678
/users/person@example.invalid
~~~

Ưu tiên route template:

~~~text
/orders/{orderId}
/users/{userId}
~~~

Route template giữ khả năng nhóm latency theo endpoint mà không tạo một giá trị mới cho mỗi request. Tránh ghi query string nếu có thể chứa token, email, search term hoặc dữ liệu nghiệp vụ.

### 3.2 Dùng enum/category thay chuỗi tự do

Thay vì ghi một error message đầy đủ, có thể ghi:
- `error.type=TimeoutException`
- `error.category=dependency_unavailable`
- `payment.result=declined`

Giữ message chi tiết trong hệ thống log đã có policy bảo vệ, nếu thật sự cần. Không copy toàn bộ exception message vào mọi span.

### 3.3 Tránh lặp lại thông tin đã có ở Resource

Nếu `service.name`, `service.version` và environment đã được gắn vào Resource, không cần sao chép chúng thành span attributes trên mọi span. Resource giúp nhóm telemetry theo entity; span attributes nên mô tả operation cụ thể.

## 4. Kiểm soát số lượng attributes

Mỗi span nên có một ngân sách attribute. Đặt giới hạn giúp ngăn instrumentation bất thường tạo span quá lớn, nhưng giới hạn quá thấp có thể loại bỏ trường cần thiết.

OpenTelemetry SDK có các span limits cho:
- Số attributes tối đa trên span.
- Độ dài tối đa của attribute value.
- Số events tối đa trên span.
- Số attributes tối đa trên mỗi event.
- Số links tối đa trên span.
- Số attributes tối đa trên mỗi link.

Các giới hạn này bảo vệ tài nguyên và kích thước telemetry. Khi đạt limit, dữ liệu vượt giới hạn có thể không được lưu hoặc giá trị chuỗi có thể bị cắt theo chính sách SDK. Hành vi chi tiết cần kiểm tra với SDK/version cụ thể.

### 4.1 Cấu hình giới hạn trong Java SDK

Ví dụ cấu hình SpanLimits:

~~~java
import io.opentelemetry.sdk.trace.SpanLimits;
import io.opentelemetry.sdk.trace.SdkTracerProvider;

SpanLimits spanLimits = SpanLimits.builder()
    .setMaxNumberOfAttributes(64)
    .setMaxAttributeValueLength(256)
    .setMaxNumberOfEvents(16)
    .setMaxNumberOfAttributesPerEvent(8)
    .setMaxNumberOfLinks(16)
    .setMaxNumberOfAttributesPerLink(8)
    .build();

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .setSpanLimits(spanLimits)
        .addSpanProcessor(spanProcessor)
        .build();
~~~

Các giá trị trong ví dụ là điểm bắt đầu để thử nghiệm, không phải mặc định hoặc khuyến nghị chung. Cần đối chiếu method và giới hạn được hỗ trợ với phiên bản OpenTelemetry Java SDK đang dùng.

### 4.2 Cấu hình qua environment variables

Khi dùng Java agent hoặc SDK autoconfiguration, có thể đặt giới hạn qua các thuộc tính cấu hình tương ứng. Các biến phổ biến gồm:

~~~bash
OTEL_SPAN_ATTRIBUTE_COUNT_LIMIT=64
OTEL_ATTRIBUTE_VALUE_LENGTH_LIMIT=256
OTEL_SPAN_EVENT_COUNT_LIMIT=16
OTEL_EVENT_ATTRIBUTE_COUNT_LIMIT=8
OTEL_SPAN_LINK_COUNT_LIMIT=16
OTEL_LINK_ATTRIBUTE_COUNT_LIMIT=8
~~~

Xác minh tên biến, precedence và hỗ trợ trong phiên bản agent/SDK đang triển khai. Cấu hình giới hạn không thay thế việc chọn attributes đúng; nó chỉ là hàng rào cuối khi instrumentation tạo quá nhiều dữ liệu.

### 4.3 Giới hạn là safeguard, không phải data policy

Nếu span có 200 attributes và limit là 64, SDK có thể bỏ một phần attributes theo quy tắc giới hạn. Không nên dựa vào thứ tự insertion để bảo đảm trường quan trọng luôn được giữ. Hãy:
1. Chỉ thêm attributes cần thiết.
2. Thêm trường ưu tiên trước nếu SDK có semantics giữ theo thứ tự.
3. Đặt limits phù hợp.
4. Kiểm tra dropped/truncated behavior.
5. Viết test bảo đảm fields quan trọng còn trong output.

Không dùng limit để thay cho allowlist hoặc redaction.

## 5. Độ dài attribute value và dữ liệu lớn

Attribute value nên đủ để phân loại hoặc điều tra nhưng không mang payload không giới hạn. Ví dụ:

| Giá trị | Đánh giá | Lý do |
|---|---|---|
| `http.route=/orders/{id}` | Tốt | Ngắn, ổn định, hữu ích |
| `error.type=TimeoutException` | Tốt | Giá trị chuẩn hóa |
| `db.operation.name=SELECT` | Tốt | Tập giá trị giới hạn |
| Full SQL kèm literal values | Rủi ro | Dài và có thể chứa dữ liệu nhạy cảm |
| Full request JSON | Không nên | Kích thước lớn và chứa nghiệp vụ/PII |
| Stack trace đầy đủ trên mọi span | Hạn chế | Payload lớn, lặp lại |
| Raw URL query | Rủi ro | Có thể chứa token hoặc định danh |

### 5.1 Cắt chuỗi không đồng nghĩa với sanitize

Giới hạn độ dài có thể cắt một chuỗi dài, nhưng không bảo đảm secret bị xóa. Ví dụ token nằm ở đầu chuỗi vẫn còn nguyên sau khi truncate. Ngược lại, cắt giữa token có thể không làm giảm rủi ro nếu phần còn lại đủ để nhận diện.

Thứ tự ưu tiên:
1. Không tạo giá trị nhạy cảm.
2. Chuẩn hóa hoặc loại bỏ trường không cần.
3. Redact theo policy.
4. Giới hạn độ dài để kiểm soát payload.

### 5.2 Không serialize object tùy ý thành string

Tránh gọi `toString()` trên request, entity, map hoặc exception rồi đưa kết quả vào span. `toString()` có thể chứa toàn bộ field của object, bao gồm credential hoặc dữ liệu cá nhân. Tạo attributes tường minh với key/value đã được review.

## 6. Events: ghi mốc quan trọng, không ghi mọi thao tác

Event hữu ích khi một điều xảy ra bên trong span và cần timestamp riêng:
- Retry bắt đầu.
- Circuit breaker chuyển trạng thái.
- Cache miss.
- Message được nhận hoặc xử lý.
- Exception được ghi nhận theo policy.
- Một bước nghiệp vụ có ý nghĩa.

Ví dụ:

~~~java
span.addEvent(
    "cache.miss",
    Attributes.of(
        AttributeKey.stringKey("cache.name"), "product-cache",
        AttributeKey.stringKey("cache.result"), "miss"
    )
);
~~~

Event không nên được dùng như một log stream không giới hạn. Nếu mỗi vòng lặp thêm một event, span dài có thể chứa hàng nghìn event.

### 6.1 Khi nào nên dùng metric hoặc log thay event?

| Nhu cầu | Cơ chế phù hợp |
|---|---|
| Đếm số lần retry trên toàn service | Counter metric |
| Ghi chi tiết một lỗi cụ thể | Log record |
| Đánh dấu một retry quan trọng trong một request | Span event |
| Theo dõi latency theo operation | Histogram metric |
| Mô tả một thao tác con có duration riêng | Child span |
| Lưu quan hệ nhân quả với trace khác | Span link |

Không tạo event cho mọi lần tăng counter nếu metric đã trả lời câu hỏi. Không tạo child span cho mọi bước rất nhỏ nếu chi phí lớn hơn giá trị chẩn đoán.

### 6.2 Giới hạn event và event attributes

Một span có thể giới hạn tổng số events và số attributes trên mỗi event. Cần cân nhắc:
- Event name ngắn và ổn định.
- Chỉ giữ timestamp, category và metadata cần thiết.
- Không copy toàn bộ span attributes vào từng event.
- Không gắn request body hoặc exception payload lớn.
- Kiểm tra event count trên operation dài hoặc batch lớn.

Nếu cần lưu nhiều sự kiện chi tiết, logs có cấu trúc có thể phù hợp hơn, với policy sampling/retention riêng.

## 7. Links: giữ quan hệ nhân quả có chọn lọc

Span links hữu ích khi một span liên quan đến nhiều span khác nhưng không thể biểu diễn bằng một parent duy nhất. Một số trường hợp:
- Batch consumer xử lý messages từ nhiều producer traces.
- Một job tổng hợp kết quả từ nhiều request.
- Fan-in/fan-out trong hệ thống messaging.
- Một operation được kích hoạt từ trace khác nhưng không nằm trong cùng parent-child tree.

### 7.1 Parent-child và link khác nhau

- Parent-child thể hiện quan hệ lồng nhau trong một trace.
- Link thể hiện quan hệ giữa span contexts mà không nhất thiết tạo parent-child relationship.

Không thêm link chỉ để copy Trace ID vào attributes. Link giữ cấu trúc context chuẩn và có thể mang attributes mô tả quan hệ.

### 7.2 Ví dụ batch processing

~~~java
SpanBuilder builder = tracer.spanBuilder("messages.batch.process");

for (SpanContext producerContext : producerContexts) {
    if (producerContext.isValid()) {
        builder.addLink(
            producerContext,
            Attributes.of(
                AttributeKey.stringKey("messaging.link.type"), "batch_input"
            )
        );
    }
}

Span batchSpan = builder.startSpan();
~~~

Ví dụ minh họa một span batch có link đến các producer context. Với batch rất lớn, không nên tạo link đến mọi message nếu số lượng có thể lên hàng nghìn. Chọn tập link đại diện hoặc thiết kế trace topology khác phù hợp hơn.

### 7.3 Giới hạn link

Số links và số attributes trên mỗi link đều có thể được giới hạn. Nếu một span có hàng nghìn parent contexts, payload sẽ tăng theo số link. Cần:
- Đánh giá số context thực tế trên mỗi batch.
- Đặt link limit phù hợp.
- Tránh copy attributes của producer span vào link.
- Dùng message count/aggregate metric để mô tả kích thước batch.
- Kiểm tra link bị loại khi vượt limit và tác động đến điều tra.

Link limit không nên làm mất mọi quan hệ cần thiết. Test với batch nhỏ, trung bình và cực đại.

## 8. Attributes, events và links ảnh hưởng đến sampling ra sao?

Head sampler thường quyết định khi span bắt đầu. Vì vậy, không phải mọi attributes/events được thêm sau đó đều có thể tham gia quyết định sampling. Các thuộc tính cần thiết cho sampler phải có sẵn ở thời điểm quyết định và được hỗ trợ bởi sampler implementation.

Tail sampling ở Collector có thể dùng attributes, status hoặc latency sau khi nhận span, nhưng dữ liệu đã phải được ghi và gửi đến Collector trước khi quyết định giữ/drop. Do đó, tail sampling không tiết kiệm toàn bộ chi phí tạo, serialize và truyền các span sẽ bị loại sau đó.

Không thêm hàng loạt attributes chỉ để hỗ trợ tail sampling nếu các giá trị không thực sự cần cho policy. Chọn một tập điều kiện nhỏ, ổn định và không nhạy cảm.

## 9. Tác động lên CPU, heap và garbage collection

Mỗi attribute/event/link có thể tạo object hoặc cấu trúc dữ liệu, giữ reference và tham gia serialization. Khi số lượng tăng:
- Allocation rate tăng.
- Object graph của span lớn hơn.
- Batch queue giữ nhiều bytes hơn.
- GC có thể chạy thường xuyên hơn.
- Serialization và compression dùng thêm CPU.
- Export latency tăng nếu payload lớn.

Tác động phụ thuộc SDK, JVM, số span và payload. Không thể suy ra chính xác CPU overhead chỉ từ số attributes; cần benchmark với traffic và data shape tương tự production.

### 9.1 Span active và span ended

Trong lúc span active, ứng dụng có thể tiếp tục thêm attributes/events. Khi span kết thúc, processor/exporter có thể giữ snapshot để export. Span lớn có thể tồn tại trong memory lâu hơn nếu operation dài hoặc queue bị nghẽn.

Đặc biệt chú ý:
- Span có thời gian sống dài.
- Batch consumer tạo nhiều links.
- Exception event chứa stack trace lớn.
- Async span giữ Context lâu.
- Exporter queue tăng trong lúc Collector/backend chậm.

### 9.2 Giảm allocation bằng dữ liệu ổn định

- Dùng key ổn định, tránh tạo key động.
- Không tạo JSON/string lớn chỉ để gắn vào span.
- Dùng enum/category thay message tự do.
- Không tính hoặc copy cùng một metadata nhiều lần.
- Tránh tạo event trong vòng lặp nóng.
- Dùng metric aggregation cho thống kê tổng hợp.
- Giới hạn string length và số event/link.

Không tối ưu bằng cách bỏ các semantic attributes quan trọng mà không đo tác động đến khả năng chẩn đoán.

## 10. Tác động lên network và Collector

Payload lớn làm tăng:
- Bytes gửi từ ứng dụng đến Collector.
- Thời gian truyền và xác suất timeout.
- Kích thước batch OTLP.
- CPU giải mã và memory ở Collector.
- Queue occupancy và disk use nếu dùng persistent queue.
- Bytes gửi tiếp đến backend.

Collector redaction sau khi nhận dữ liệu có thể giảm payload downstream, nhưng dữ liệu đã đi qua network từ ứng dụng đến Collector và đã được decode/giữ trong memory trước khi redaction. Nếu mục tiêu là giảm network và bảo vệ dữ liệu, hãy giảm ở SDK/source trước.

### 10.1 Batch size và message limit

Batch size thường được cấu hình theo số span hoặc record, còn receiver message limit được đo theo bytes. 200 span với ít attributes có thể nhỏ hơn 50 span chứa nhiều events và links. Hãy đo payload thực tế, không suy ra kích thước chỉ từ số spans.

Nếu receiver từ chối message vì quá lớn:
- Giảm attributes/value length/events/links.
- Giảm export batch size.
- Kiểm tra message limit ở Collector/proxy.
- Chỉ tăng receiver limit nếu có memory headroom và lý do phù hợp.

## 11. Tác động lên storage, indexing và query

Backend có thể tính chi phí theo ingest bytes, số spans, storage retention, indexing và query. Attributes có cardinality cao hoặc values dài có thể làm:
- Index lớn hơn.
- Query chậm hơn.
- Filter/selectivity kém.
- Storage tăng.
- Giới hạn attribute count hoặc field size bị chạm.
- Chi phí ingest/retention tăng.

Một trường có thể rất hữu ích trong một trace cụ thể nhưng không cần index toàn bộ thời gian. Kiểm tra khả năng backend phân biệt searchable/indexed attributes với metadata chỉ lưu trữ.

### 11.1 Cardinality khác với attribute count

- Attribute count là số key/value trên một record.
- Cardinality là số giá trị khác nhau của một field/dimension trong tập dữ liệu.

Một span có 10 attributes vẫn có thể chứa field `user.id` với hàng triệu giá trị duy nhất. Ngược lại, một field `http.request.method` có cardinality thấp dù xuất hiện trên mọi span.

Với metrics, cardinality đặc biệt quan trọng vì mỗi tổ hợp dimensions có thể tạo series riêng. Không dùng Trace ID, Span ID, request ID hoặc user ID làm metric labels.

## 12. Thiết kế ngân sách telemetry

Có thể đặt ngân sách theo operation type:

| Operation | Span attributes | Events | Links | Quy tắc giá trị |
|---|---:|---:|---:|---|
| HTTP server request | Tập vừa phải | Chỉ lỗi/mốc quan trọng | Thường không cần | Route template, status, method |
| HTTP client call | Tập vừa phải | Retry nếu cần | Theo quan hệ async | Peer/service, method, status |
| Database operation | Tập nhỏ | Error event khi cần | Hiếm | System, operation, query summary |
| Message consumer | Tập vừa phải | Processing outcome | Link đến producer context | Destination, operation, message type |
| Batch job | Tập nhỏ/vừa | Giai đoạn quan trọng | Có giới hạn | Batch size, result category |
| Long-running workflow | Chọn lọc | Các mốc có ý nghĩa | Chỉ quan hệ nhân quả | State/category, không payload |

Đây là ngân sách thiết kế ban đầu, không phải giới hạn bắt buộc. Dùng profiling và query patterns để điều chỉnh.

### 12.1 Một policy cụ thể

Ví dụ policy cho HTTP server span:
- Giữ method, route template, status code, server address đã được duyệt.
- Không ghi URL query, request body, cookie hoặc authorization.
- Giới hạn string values ở mức phù hợp với backend.
- Events chỉ gồm exception category hoặc retry quan trọng.
- Links thường bằng 0.
- Trace ID/Span ID giữ trong trace context, không sao chép thành metric dimensions.

Policy cần được review cùng semantic conventions và data security.

## 13. Đo chi phí trước và sau thay đổi

Thiết kế benchmark với hai cấu hình:
- Baseline: instrumentation hiện tại.
- Candidate: giảm attributes/value length/events/links theo policy.

Giữ nguyên:
- Traffic rate và request mix.
- Java version/JVM flags.
- SDK/agent version.
- Sampling rate.
- Export protocol, batch và Collector config.
- Backend test và retention.

Đo:
- CPU usage và CPU time.
- Heap used, allocation rate và GC pause.
- Bytes allocated per operation nếu profiler hỗ trợ.
- Span export duration/failure.
- Payload bytes per batch.
- Network throughput.
- Collector memory/CPU/queue.
- Backend ingest bytes, spans count và indexing latency.
- Query usefulness và khả năng điều tra.

### 13.1 Ma trận benchmark

| Kịch bản | Attributes | Value length | Events | Links | Mục tiêu |
|---|---:|---:|---:|---:|---|
| Baseline | Hiện tại | Hiện tại | Hiện tại | Hiện tại | Đo mốc |
| Reduced attributes | Ít hơn | Giữ nguyên | Giữ nguyên | Giữ nguyên | Tách tác động count |
| Shorter values | Giữ nguyên | Ngắn hơn | Giữ nguyên | Giữ nguyên | Tách tác động length |
| Reduced events | Giữ nguyên | Giữ nguyên | Ít hơn | Giữ nguyên | Tách event cost |
| Reduced links | Giữ nguyên | Giữ nguyên | Giữ nguyên | Ít hơn | Tách link cost |
| Combined | Theo policy | Theo policy | Theo policy | Theo policy | Đo hiệu quả tổng thể |

Thay đổi từng yếu tố riêng giúp biết phần nào tạo khác biệt. Sau đó mới chạy combined để đánh giá cấu hình dự kiến production.

### 13.2 Đánh giá chất lượng chẩn đoán

Không chỉ đo CPU và bytes. Hãy thử các câu hỏi vận hành:
- Có xác định được service/route gây lỗi không?
- Có tìm được dependency chậm không?
- Có biết exception category không?
- Có theo dõi được retry và cache miss không?
- Có liên kết được batch với trace nguồn không?
- Có phân tích được latency theo route/status không?

Nếu benchmark giảm 20% payload nhưng làm mất trường cần điều tra incident, đó không phải trade-off phù hợp.

## 14. Kiểm thử giới hạn SDK

Viết test tạo span với số attributes/events/links vượt giới hạn đã cấu hình và kiểm tra kết quả export. Dùng in-memory exporter để kiểm tra span data sau khi SDK kết thúc span.

Các assertion gợi ý:
- Số attributes không vượt limit.
- Giá trị chuỗi bị giới hạn theo cấu hình.
- Số events không vượt limit.
- Attributes mỗi event không vượt limit.
- Số links không vượt limit.
- Attributes mỗi link không vượt limit.
- Các trường ưu tiên đã được giữ theo policy thực tế.
- Không có dữ liệu nhạy cảm trong output.
- Exporter/processor không báo lỗi ngoài dự kiến.

Không dựa vào thứ tự map để khẳng định key nào bị giữ khi vượt limit nếu SDK không cam kết semantics đó. Test cần chạy với phiên bản SDK đang deploy.

## 15. Những lỗi thiết kế thường gặp

| Cách làm | Tác động | Cách thay thế |
|---|---|---|
| Ghi toàn bộ request body vào span | Payload lớn, có thể lộ PII/secret | Ghi content type, size và outcome |
| Ghi URL đầy đủ | Query/path có ID hoặc token | Dùng route template |
| Ghi mọi loop iteration thành event | Event count và CPU tăng | Dùng counter/histogram hoặc event tổng hợp |
| Link đến mọi message trong batch rất lớn | Span chứa quá nhiều links | Giới hạn link đại diện, ghi batch size metric |
| Copy Resource attributes vào mọi span | Lặp metadata | Đặt identity ở Resource |
| Ghi Trace ID làm metric label | Cardinality tăng theo request | Dùng exemplar |
| Dùng exception message tự do | Chuỗi dài, khó index và có thể nhạy cảm | Error type/category đã chuẩn hóa |
| Chỉ tăng SpanLimits | Có thể chuyển vấn đề sang network/backend | Giảm dữ liệu không cần và đo lại |
| Chỉ redaction ở Collector | SDK/network vẫn trả chi phí cho dữ liệu gốc | Data minimization ở source |

## 16. Checklist review attributes, events và links

### Attributes
- [ ] Mỗi attribute trả lời một câu hỏi vận hành cụ thể.
- [ ] Key ổn định, không tạo key động.
- [ ] Value ngắn và có kiểu phù hợp.
- [ ] Không ghi request/response body hoặc secret.
- [ ] Không lặp Resource metadata không cần thiết.
- [ ] Không dùng định danh có cardinality cao làm metric dimensions.

### Events
- [ ] Event biểu diễn mốc có ý nghĩa.
- [ ] Không ghi event trong vòng lặp nóng nếu metric/log phù hợp hơn.
- [ ] Event attributes có giới hạn và không lặp toàn bộ span metadata.
- [ ] Exception data được chuẩn hóa và làm sạch.

### Links
- [ ] Link thể hiện quan hệ nhân quả cần thiết.
- [ ] Parent-child được dùng khi phù hợp.
- [ ] Batch links có giới hạn rõ.
- [ ] Link attributes nhỏ và ổn định.
- [ ] Link limit được kiểm tra bằng test.

### Limits và performance
- [ ] SpanLimits phù hợp với SDK version.
- [ ] Attribute value length được giới hạn.
- [ ] Event/link count và attributes per event/link được giới hạn.
- [ ] Payload bytes và export duration được đo.
- [ ] Heap, allocation, GC, Collector queue và backend ingest được theo dõi.
- [ ] Chất lượng điều tra được kiểm tra sau khi giảm dữ liệu.

Số lượng attributes, độ dài value, events và links quyết định một phần đáng kể kích thước span và chi phí xử lý telemetry. Hãy chọn attributes có giá trị chẩn đoán, dùng event cho mốc quan trọng, dùng link cho quan hệ nhân quả thực sự cần thiết, đặt limits phù hợp trong SDK và đo cả CPU, heap, network, Collector lẫn backend. Giảm dữ liệu ngay tại Java/Spring Boot thường tiết kiệm chi phí xuyên suốt đường xuất; giới hạn SDK là hàng rào bảo vệ, không thay thế thiết kế instrumentation có chủ đích.