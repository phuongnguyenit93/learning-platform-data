# Số span trên yêu cầu và độ chi tiết phù hợp

Một request trong ứng dụng Java/Spring Boot có thể đi qua controller, service, database, HTTP client, message broker và nhiều dịch vụ khác. Nếu mỗi lời gọi hàm đều tạo một span, trace sẽ rất lớn, tốn CPU, memory, network và chi phí lưu trữ nhưng không giúp điều tra nhanh hơn. Nếu chỉ tạo một span bao quanh toàn bộ request, nhóm vận hành lại thiếu dữ liệu để xác định tầng nào chậm hoặc lỗi.

Thiết kế tốt cần chọn số span đủ để thể hiện các thao tác có ý nghĩa vận hành. Mỗi span nên trả lời được một câu hỏi cụ thể: request được xử lý ở service nào, dependency nào được gọi, thao tác dữ liệu nào chậm, hoặc bước nghiệp vụ nào thất bại. Những chi tiết nhỏ không cần một vòng đời riêng có thể được ghi thành span attributes hoặc span events.

Trong module **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, traces, metrics và logs được thu thập từ ứng dụng Java/Spring Boot và chuyển qua Collector. Số span trên mỗi request ảnh hưởng trực tiếp đến volume telemetry và khả năng điều tra. Bài này trình bày cách xác định span boundary, ước lượng volume, kiểm soát độ chi tiết và đo trade-off giữa observability với hiệu năng.

## 1. Span biểu diễn một thao tác có vòng đời

Span biểu diễn một operation có thời điểm bắt đầu, thời điểm kết thúc và ngữ cảnh thực thi. Nó có thể chứa:

- Tên thao tác và SpanKind.
- Start time và end time.
- Parent span hoặc span links.
- Attributes mô tả operation.
- Events xảy ra trong operation.
- Status và exception information.

Một trace là tập hợp các spans liên quan qua quan hệ parent-child hoặc links. Span không nên được dùng như một dòng log có timestamp. Nếu chỉ muốn ghi một mốc sự kiện bên trong một operation, event thường phù hợp hơn.

Một span tốt có boundary rõ ràng. Ví dụ, span server cho HTTP request có thể bao phủ thời gian xử lý request ở service; span client cho lời gọi sang inventory service bao phủ thời gian chờ dependency; span database client bao phủ thao tác truy vấn. Những boundary đó giúp so sánh latency giữa các tầng.

## 2. Chọn span boundary theo câu hỏi vận hành

Trước khi tạo span, hãy xác định thao tác đó có cần được truy vấn, đo thời gian hoặc phân loại lỗi độc lập hay không.

| Thao tác | Có nên tạo span riêng? | Lý do |
|---|---|---|
| HTTP server request | Có | Ranh giới request và latency chính |
| HTTP/gRPC client call | Có | Đo dependency latency và lỗi từ xa |
| Database query hoặc operation | Thường có | Tách thời gian truy cập dữ liệu |
| Message publish/consume | Có | Theo dõi luồng xử lý bất đồng bộ |
| Giao dịch nghiệp vụ nhiều bước | Có thể | Hữu ích nếu bước có ý nghĩa và thời gian riêng |
| Gọi một hàm helper rất nhỏ | Thường không | Thêm overhead mà ít giá trị điều tra |
| Getter/setter hoặc mapping đơn giản | Không | Không phải boundary vận hành |
| Một vòng lặp xử lý từng phần tử | Thường không | Có thể tạo hàng nghìn spans cho một request |
| Một mốc như cache hit hoặc retry bắt đầu | Thường là event/attribute | Là chi tiết trong vòng đời span hiện có |

Hãy tạo span khi thao tác có một hoặc nhiều đặc điểm:

1. Có thể chậm độc lập và cần đo riêng.
2. Có thể thất bại độc lập và cần phân loại lỗi.
3. Là một lời gọi qua ranh giới process, service, database hoặc broker.
4. Là bước nghiệp vụ quan trọng mà nhóm vận hành cần truy vấn.
5. Cần một parent-child hoặc link để giải thích quan hệ trong trace.

Không cần tạo span chỉ vì một đoạn code có tên hàm riêng. Độ sâu call stack không phải độ sâu trace cần thiết.

## 3. Span tự động và span thủ công trong Spring Boot

OpenTelemetry Java Agent và các thư viện instrumentation có thể tự tạo spans cho HTTP server, HTTP client, JDBC, messaging và một số framework. Trước khi thêm span thủ công, kiểm tra những boundary đã được instrument.

Một request Spring Boot đi qua controller và gọi một service nội bộ thường đã nằm trong server span. Tạo thêm span cho mọi method controller/service có thể làm trace trùng lặp và khó đọc. Span thủ công nên bổ sung một operation nghiệp vụ có ý nghĩa mà instrumentation tự động chưa biểu diễn.

Ví dụ, nếu HTTP client instrumentation đã tạo span cho lời gọi inventory, không tạo thêm một span thủ công có tên gần giống bao quanh đúng lời gọi đó. Nếu cần đo một bước nghiệp vụ gồm kiểm tra tồn kho, áp dụng reservation rule và ghi reservation, có thể tạo một span cho operation tổng hợp; các client/database spans vẫn là child spans của nó nếu context được truyền đúng.

## 4. Ước lượng số span trên một request

Có thể ước lượng số spans trung bình bằng cách liệt kê các boundary có thể quan sát trong một luồng request:

| Thành phần của request | Số span minh họa |
|---|---:|
| HTTP server request | 1 |
| Hai HTTP client calls | 2 |
| Ba database operations | 3 |
| Một business operation quan trọng | 1 |
| Một message publish | 1 |
| **Tổng** | **8** |

Con số thực tế phụ thuộc framework, instrumentation, retry, batching và cách định nghĩa operation. Ví dụ trên chỉ là mô hình để tính capacity.

Với request rate ổn định, số spans phát sinh mỗi giây có thể ước lượng:

\[
\text{spans/s} \approx \text{requests/s} \times \text{average spans/request}
\]

Nếu ứng dụng nhận 500 requests/s và trung bình tạo 8 spans/request:

\[
500 \times 8 = 4{,}000 \text{ spans/s}
\]

Nếu giữ lại 10% traces bằng head sampling theo trace, số spans được export kỳ vọng xấp xỉ 400 spans/s, với giả định mỗi trace có cấu trúc span tương tự và sampler giữ toàn bộ trace được chọn. Sampling không làm giảm chi phí của mọi bước tạo context/span ở ứng dụng theo cùng tỷ lệ; nó chủ yếu giảm số spans được ghi/export và lưu trữ.

## 5. Tính volume theo ngày và chi phí dữ liệu

Từ số spans mỗi giây, có thể ước lượng số spans mỗi ngày:

\[
\text{spans/day} = \text{spans/s} \times 86{,}400
\]

Với 4.000 spans/s:

\[
4{,}000 \times 86{,}400 = 345{,}600{,}000
\]

Tức khoảng 345,6 triệu spans/ngày trước sampling. Nếu giữ 10% traces, lượng spans được export kỳ vọng khoảng 34,56 triệu/ngày trong mô hình đơn giản trên.

Ước lượng dung lượng thô:

\[
\text{ingest bytes/day} \approx \text{exported spans/day} \times \text{average encoded bytes/span}
\]

Đây chỉ là ước lượng đầu vào. Dung lượng lưu thực tế còn phụ thuộc compression, index, replication, metadata, retention, backend format và overhead của storage engine. Một span có nhiều attributes, events, links hoặc stack trace có thể lớn hơn đáng kể so với span chỉ có vài fields.

Không dùng một con số byte/span cố định cho mọi hệ thống. Hãy đo kích thước OTLP payload thực tế trên dữ liệu đại diện, sau đó so sánh ingest và storage của backend.

## 6. Fan-out và retry làm số span tăng như thế nào?

Một request có thể gọi nhiều dependency song song. Nếu mỗi dependency call có client span, fan-out làm số spans tăng theo số nhánh.

~~~mermaid
flowchart TD
    A[HTTP server span] --> B[Order operation span]
    B --> C[Inventory client span]
    B --> D[Pricing client span]
    B --> E[Payment client span]
    B --> F[Order database span]
~~~

Nếu một request gọi 3 dependency và mỗi dependency được retry 2 lần, có thể xuất hiện tối đa 9 client attempts nếu mỗi lần thử được instrument riêng. Tổng spans không chỉ phản ánh số dependency logic mà còn phản ánh số lần thực thi thực tế.

Retry span có giá trị khi cần biết attempt nào chậm hoặc thất bại. Tuy nhiên, không tạo thêm span thủ công cho cùng một attempt nếu HTTP client instrumentation đã tạo nó. Dùng attributes hoặc events trên operation span để ghi retry count tổng hợp; giữ từng client span khi việc phân tích từng attempt có giá trị vận hành.

## 7. Khi nào dùng span event thay cho span mới?

Span event là một mốc xảy ra trong vòng đời span hiện có. Event phù hợp khi cần giữ thời điểm và một số attributes nhưng không cần operation riêng với duration, parent-child và status độc lập.

Ví dụ một span xử lý thanh toán có thể ghi event cho các mốc:

- payment validation completed.
- retry scheduled.
- fallback provider selected.
- response received.

Nếu mỗi mốc không cần đo duration độc lập, event giữ trace gọn hơn. Nếu một bước có thể kéo dài, gọi dependency hoặc cần được tổng hợp latency riêng, tạo span con sẽ có ích hơn.

Một event có thể mang attributes và timestamp, nhưng không thay thế một span con khi cần biết operation bắt đầu/kết thúc lúc nào.

## 8. Khi nào dùng span links thay cho parent-child?

Parent-child biểu diễn một span được thực thi trong context của span cha. Span links biểu diễn quan hệ giữa spans mà không ép chúng vào một cây cha-con duy nhất.

Links phù hợp trong một số trường hợp:

- Một consumer xử lý batch gồm nhiều messages, mỗi message có trace context riêng.
- Một operation tổng hợp kết quả từ nhiều request hoặc workflow.
- Một công việc bất đồng bộ bắt đầu từ nhiều nguồn context.
- Một trace mới được bắt đầu nhưng cần tham chiếu trace trước đó.

Nếu một consumer batch có 100 messages và mỗi message mang một trace context, tạo một child span cho từng message có thể làm số spans tăng mạnh. Một processing span có thể dùng links tới các message contexts nếu semantics của operation phù hợp. Lựa chọn này phải giữ được khả năng điều tra từng message theo yêu cầu nghiệp vụ.

Không dùng links chỉ để giảm số span nếu điều đó làm mất boundary cần thiết. Chọn parent-child hoặc links theo quan hệ thực tế của công việc.

## 9. Đặt tên span ổn định và có ý nghĩa

Span name là dimension quan trọng trong trace search và span-derived metrics. Tên nên mô tả operation, không chứa giá trị động.

| Tên không nên dùng | Tên phù hợp hơn |
|---|---|
| GET /orders/981273 | GET /orders/{orderId} |
| select-order-981273 | SELECT orders |
| reserve-stock-user-abc | inventory.reserve |
| process-message-4f92... | message.process |
| call-payment-10.2.4.18 | payment.authorize |

Tên chứa ID, URL đầy đủ hoặc địa chỉ động tạo ra nhiều nhóm khác nhau, làm khó tìm kiếm và tăng cardinality khi chuyển span data thành metrics. Dùng route template, operation name hoặc tên method ổn định.

Span name nên ngắn và có thể đọc được trên trace waterfall. Đặt chi tiết biến thiên vào attributes có kiểm soát, không nối mọi giá trị vào tên span.

## 10. Chọn attributes có ích, giới hạn cardinality

Attributes bổ sung ngữ cảnh cho span. Chỉ giữ fields giúp truy vấn, phân nhóm hoặc giải thích lỗi:

- HTTP method, route template và response status.
- Database system, operation và collection/table nếu phù hợp policy.
- RPC service/method.
- Dependency name hoặc messaging destination có tập giá trị hữu hạn.
- Error type và outcome.
- Business operation type nếu không chứa định danh duy nhất.

Tránh đưa các giá trị sau vào span attributes nếu không có nhu cầu đã được đánh giá:

- Raw request/response body.
- Authorization header, cookie, token hoặc secret.
- Email, số điện thoại và dữ liệu cá nhân.
- User ID, order ID hoặc session ID không cần cho điều tra.
- URL đầy đủ chứa query parameters động.
- Stack trace lặp lại trên nhiều spans nếu chỉ cần ở span lỗi.

Attributes không nhất thiết làm tăng số spans, nhưng làm tăng kích thước mỗi span, index size và chi phí truy vấn. Attributes có cardinality cao cũng có thể làm spanmetrics hoặc backend index phình lớn nếu được dùng làm dimensions.

## 11. Tránh duplicate spans và double instrumentation

Một Java application có thể nhận instrumentation từ Java Agent, Spring starter, SDK instrumentation và thư viện tự tạo spans. Nếu cùng một boundary được instrument hai lần, trace có thể chứa hai spans gần giống nhau với thời gian lồng nhau.

Kiểm tra:

1. Agent có tự instrument HTTP server/client, JDBC hoặc messaging không?
2. Spring instrumentation library có đang bật cùng boundary không?
3. Có custom interceptor/aspect tạo span cho cùng operation không?
4. Có exporter/bridge nào tạo lại span thay vì giữ context hiện tại không?

Không tắt instrumentation tự động chỉ vì trace có nhiều spans. Trước hết xác định span nào mô tả boundary khác nhau và span nào thực sự trùng lặp. Giữ một nguồn instrumentation authoritative cho mỗi boundary; bổ sung span thủ công ở operation nghiệp vụ chưa được thể hiện.

## 12. Ví dụ tạo một business span trong Java

Ví dụ dưới đây tạo một span cho operation nghiệp vụ có ý nghĩa, ghi exception và status khi operation thất bại:

Đoạn phương thức giả định service class đã inject một ReservationService có tên reservationService.

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public Reservation reserve(
        Tracer tracer,
        String warehouse,
        String sku) {
    Span span = tracer.spanBuilder("inventory.reserve")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("inventory.warehouse", warehouse);
        Reservation result = reservationService.reserve(sku);
        span.setAttribute("inventory.outcome", "reserved");
        return result;
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
        throw error;
    } finally {
        span.end();
    }
}
~~~

Ví dụ minh họa một operation span. Trước khi dùng trong production, bảo đảm tracer được lấy từ OpenTelemetry SDK/Agent đã cấu hình và không tạo tracer provider mới cho từng request. Nếu warehouse hoặc SKU là dữ liệu nhạy cảm hay có cardinality lớn, không ghi trực tiếp các giá trị đó; thay bằng loại warehouse hoặc outcome có tập giá trị giới hạn.

Span con được tạo khi span cha đang current sẽ kế thừa parent context. Scope phải được đóng đúng cách để context được restore, đặc biệt trong thread pool. Không giữ Scope qua thời gian sống của thread hoặc task không đồng bộ.

## 13. Dùng event cho chi tiết nội bộ

Ví dụ ghi một mốc retry trong span hiện tại:

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;

Span.current().addEvent(
        "inventory.retry_scheduled",
        Attributes.of(
                AttributeKey.longKey("retry.attempt"), attempt,
                AttributeKey.stringKey("retry.reason"), "temporarily_unavailable"
        )
);
~~~

Event không có duration riêng. Nếu cần đo thời gian chờ retry hoặc từng attempt dependency, hãy tạo span cho operation đó hoặc dựa vào client spans được instrumentation tự động tạo.

Không ghi mỗi vòng lặp thành một event nếu số phần tử rất lớn. Một event cũng có payload và chi phí export; có thể ghi retry count tổng hợp hoặc event ở những mốc quan trọng.

## 14. Giới hạn span attributes, events và links

Span có thể mang nhiều attributes, events và links. SDK thường hỗ trợ giới hạn số lượng hoặc độ dài giá trị để kiểm soát memory và payload. Các giới hạn cần được xác định rõ thay vì để dữ liệu đầu vào không giới hạn.

Khi chọn limits:

- Giữ attributes phục vụ search, semantic conventions và phân loại lỗi.
- Giới hạn số events nếu operation có thể phát rất nhiều event.
- Giới hạn links khi xử lý batch hoặc fan-in lớn.
- Giới hạn độ dài attribute value để tránh payload khổng lồ.
- Không phụ thuộc vào thứ tự giữ lại attributes nếu SDK/backend có thể loại phần vượt giới hạn.

Giới hạn trong SDK không thay thế thiết kế tốt. Nếu một span thường xuyên chạm limit, hãy xem lại việc ghi lặp hoặc đưa dữ liệu lớn vào attributes/events.

## 15. Sampling thay đổi số spans được export như thế nào?

Sampling quyết định trace nào được ghi và gửi tiếp. Với head sampling, quyết định thường được đưa ra khi trace bắt đầu; các spans thuộc trace được chọn hoặc loại theo cùng quyết định. Vì vậy, giảm sampling ratio có thể giảm mạnh volume export nhưng không nhất thiết giảm tương ứng CPU cho toàn bộ instrumentation.

Với tail sampling ở Collector, Collector cần nhận spans trước khi quyết định giữ trace. Ứng dụng và network vẫn phải gửi spans tới Collector; tail sampling chủ yếu giảm lượng trace được export tiếp tới trace backend.

| Chiến lược | Giảm chi phí ở đâu | Giới hạn |
|---|---|---|
| Head sampling tại SDK/Agent | Giảm spans được ghi/export và gửi ra khỏi ứng dụng | Có thể loại trace lỗi nếu quyết định không giữ từ đầu |
| Tail sampling tại Collector | Giảm lượng trace lưu ở backend sau khi Collector nhận spans | Không giảm toàn bộ ingest/network/Collector cost trước sampler |
| Không sampling | Giữ đầy đủ trace theo cấu hình | Chi phí ingest, storage và query cao hơn |

Không chọn sampling ratio chỉ để đạt một con số ingest. Kiểm tra trace completeness, lỗi hiếm, latency tail và nhu cầu điều tra trước khi giảm sampling.

## 16. Span count và trace completeness

Một trace chỉ có giá trị khi các spans quan trọng được giữ cùng nhau. Head sampling theo trace context thường đưa ra quyết định nhất quán cho trace, còn tail sampling cần nhận đủ các spans liên quan trước khi ra quyết định.

Nếu load balancer phân tán spans của cùng trace tới nhiều Collector instances không có cơ chế gom nhóm phù hợp, tail sampler có thể nhìn thấy trace không đầy đủ. Khi đó, trace có thể thiếu client/server spans hoặc bị quyết định sai.

Khi đo số spans/request, phân biệt:

- Spans được tạo trong ứng dụng.
- Spans được SDK sampler ghi nhận.
- Spans được export tới Collector.
- Spans được Collector giữ sau processors/sampling.
- Spans được backend lưu thành công.

Các con số này không nhất thiết bằng nhau. Chênh lệch giữa các chặng là tín hiệu cần theo dõi.

## 17. Tối ưu Collector và exporter khi volume tăng

Khi số spans tăng, Collector cần CPU và memory để nhận, giải mã, xử lý, batch, queue và export. Các processor như transform, attributes, tail sampling và spanmetrics có chi phí khác nhau.

Các điểm cần kiểm soát:

- Dùng memory limiter để bảo vệ Collector.
- Dùng batch processor với kích thước/timeout phù hợp.
- Cấu hình sending queue và retry theo khả năng backend.
- Theo dõi queue occupancy, exporter failures và refused telemetry.
- Giới hạn cardinality khi spanmetrics tạo metrics từ spans.
- Đo CPU, memory, GC và network trên tải đại diện.
- Tránh tăng replica mà không kiểm tra routing/stateful processing.

Batch lớn có thể giảm số lần export nhưng tăng memory và độ trễ flush. Batch nhỏ giảm thời gian chờ nhưng có thể làm tăng request count tới backend. Cần đo trên workload thực tế.

Nếu dùng tail sampling, spanmetrics hoặc stateful processor, đánh giá affinity/routing và memory theo số traces đồng thời. Không giả định Collector gateway stateless chỉ vì nó chạy nhiều replicas.

## 18. Đo overhead instrumentation một cách có kiểm soát

Để đánh giá số spans có phù hợp, so sánh các lần chạy với cùng workload và cùng điều kiện hạ tầng:

1. Baseline: instrumentation tắt hoặc mức tối thiểu phù hợp để làm mốc.
2. Auto instrumentation: bật Java Agent với các instrumentation cần thiết.
3. Auto + business spans: thêm custom spans ở các boundary đã chọn.
4. Auto + business spans + sampling: thử các sampling policy.
5. Collector/backend: đo thêm khi export tới pipeline thực tế thay vì chỉ chạy in-memory.

Thu thập ít nhất:

- Throughput (requests/s).
- Latency p50, p95 và p99.
- CPU utilization và CPU time.
- Heap usage, allocation rate và GC pause.
- Số spans tạo/export mỗi request.
- Kích thước OTLP payload và network throughput.
- Collector queue size, refused spans và exporter errors.
- Backend ingest volume, storage growth và query latency.

Chạy warm-up trước khi lấy số liệu, dùng cùng request mix, concurrency và thời gian đo. Lặp lại đủ lần để phân biệt thay đổi thực với nhiễu. Không chỉ đo một request đơn lẻ vì overhead có thể khác khi tải cao và GC xảy ra.

So sánh thay đổi tương đối:

\[
\text{overhead latency} =
\frac{\text{latency}_{instrumented}-\text{latency}_{baseline}}
{\text{latency}_{baseline}} \times 100\%
\]

Ví dụ, nếu p95 baseline là 100 ms và p95 sau instrumentation là 104 ms, mức tăng tương đối là 4%. Đây là phép so sánh trong cùng benchmark, không phải cam kết overhead chung cho mọi ứng dụng.

## 19. Thiết kế benchmark để tìm độ chi tiết phù hợp

Thử thay đổi từng yếu tố một:

| Thử nghiệm | Câu hỏi |
|---|---|
| Chỉ auto instrumentation | Chi phí nền của các thư viện instrumented là bao nhiêu? |
| Thêm một business span/request | Span nghiệp vụ có giúp điều tra đủ để xứng đáng với overhead? |
| Thêm span cho từng internal method | Số spans và latency tăng bao nhiêu, giá trị điều tra có tăng không? |
| Chuyển internal spans thành events | Payload/trace readability có cải thiện không? |
| Giảm attribute set | Payload và index cost thay đổi thế nào? |
| Giảm sampling ratio | Backend ingest giảm bao nhiêu và trace completeness ảnh hưởng ra sao? |
| Tăng batch size | Throughput, memory và export latency thay đổi thế nào? |

Benchmark cần có các luồng thành công, lỗi, retry, fan-out, async và tải đột biến. Một luồng chỉ có request thành công tuần tự thường không đại diện cho workload production.

## 20. Đọc trace để nhận biết span quá chi tiết

Một trace có thể đang quá chi tiết nếu:

- Waterfall bị lấp đầy bởi spans rất ngắn của helper methods.
- Tên spans lặp lại nhưng không biểu diễn boundary mới.
- Có nhiều spans cho cùng một HTTP/JDBC operation do double instrumentation.
- Một request tạo hàng trăm hoặc hàng nghìn spans mà không có batch/async requirement tương ứng.
- Người vận hành khó nhận ra server span, dependency span và business operation.
- Span attributes/events lặp lại dữ liệu có thể suy ra từ parent hoặc Resource.

Một trace có thể quá thô nếu:

- Chỉ có server span dù request gọi nhiều dependency.
- Không thể tách thời gian chờ database khỏi thời gian xử lý nội bộ.
- Không biết operation nghiệp vụ nào thất bại.
- Retry/fallback quan trọng không có dấu vết.

Mục tiêu là trace thể hiện được cấu trúc công việc, không phải số lượng spans thấp nhất.

## 21. Metrics bổ sung khi không cần span cho mọi operation

Một số câu hỏi cần thống kê ở quy mô lớn, không cần trace từng lần thực thi. Dùng metrics cho:

- Số lần gọi operation.
- Tỷ lệ thành công/thất bại.
- Thời lượng phân bố.
- Queue depth hoặc số message đang chờ.
- Cache hit/miss.
- Retry count.
- Số item được xử lý trong batch.

Metrics giúp quan sát xu hướng với chi phí thường thấp hơn việc lưu một span cho mọi operation nhỏ. Nếu cần tìm một request đại diện, exemplar có thể nối metric measurement với trace khi SDK/exporter/backend hỗ trợ.

Không đưa ID động vào metric dimensions. Một metric counter có dimension operation và outcome thường hữu ích hơn hàng triệu spans hoặc time series được phân biệt theo user/order ID.

## 22. Quy tắc thực hành để chọn span granularity

1. Giữ spans tự động ở ranh giới HTTP, RPC, database và messaging cần thiết.
2. Thêm business spans cho operation có ý nghĩa vận hành hoặc nghiệp vụ.
3. Không tạo span cho mọi method, getter/setter hoặc vòng lặp nhỏ.
4. Dùng event cho mốc trong vòng đời span, không cần duration riêng.
5. Dùng span links khi quan hệ công việc là fan-in/batch hoặc không phù hợp parent-child.
6. Đặt span name ổn định, không chứa ID hay URL động.
7. Giới hạn attributes, events, links và kích thước giá trị.
8. Kiểm tra double instrumentation trước khi thêm spans thủ công.
9. Ước lượng spans/s, spans/day và payload trước khi rollout rộng.
10. Đo p95/p99, CPU, allocation, GC, network, Collector và backend cost.
11. Chọn sampling theo yêu cầu điều tra và trace completeness.
12. Dùng metrics cho thống kê số lượng lớn; giữ traces cho luồng cần chẩn đoán chi tiết.

Với **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, số span phù hợp là số span đủ mô tả các boundary có thể chậm hoặc lỗi độc lập. Giữ HTTP/RPC/database spans cần thiết, thêm business spans ở operation quan trọng, và dùng events hoặc metrics cho những chi tiết nhỏ lặp lại. Kết hợp ước lượng volume với benchmark trên tải thực tế giúp cân bằng khả năng điều tra với overhead của Java/Spring Boot, Collector và backend.
