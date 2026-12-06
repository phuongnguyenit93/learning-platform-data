# Nhiều nhánh song song, hợp nhất kết quả và quan hệ liên kết

## Mục tiêu học tập

Sau bài học, người học có thể:

- Thiết kế trace cho một thao tác chia thành nhiều nhánh chạy song song trên JVM.
- Giữ Context của thao tác điều phối khi gửi công việc đến executor hoặc CompletableFuture.
- Tổ chức span cha, span nhánh và span hợp nhất để phản ánh đúng quan hệ thực thi.
- Phân biệt quan hệ cha-con với span link khi công việc có nhiều nguồn hoặc chạy bất đồng bộ tách rời.
- Dùng SpanBuilder.addLink để liên kết các trace context liên quan.
- Xử lý timeout, retry, hủy tác vụ và lỗi một phần mà không làm sai kết quả của trace.
- Kiểm tra trace khi nhiều nhánh hoàn thành theo thứ tự khác nhau trong ứng dụng Java/Spring Boot.

## 1. Bài toán fan-out và fan-in

Một yêu cầu nghiệp vụ thường cần dữ liệu từ nhiều nguồn. Ví dụ, khi hiển thị trang chi tiết đơn hàng, order-service có thể đồng thời lấy thông tin tồn kho, giá, khuyến mãi và lịch sử giao hàng. Mỗi lời gọi có thể chạy trên một thread riêng, sau đó ứng dụng hợp nhất kết quả để tạo response.

Hai giai đoạn thường gặp:

- **Fan-out:** một thao tác điều phối tạo nhiều nhánh công việc độc lập và gửi chúng chạy song song.
- **Fan-in:** thao tác điều phối chờ các nhánh hoàn tất, thu thập kết quả và hợp nhất thành kết quả chung.

~~~text
                         order.request
                               |
                       order.enrich
                               |
              +----------------+----------------+
              |                |                |
              v                v                v
        inventory.fetch   pricing.quote   delivery.lookup
              |                |                |
              +----------------+----------------+
                               |
                         order.merge
                               |
                         HTTP response
~~~

Đồ thị này biểu diễn ba nhánh độc lập cùng phục vụ một yêu cầu. Thời gian hoàn thành của thao tác tổng thể thường phụ thuộc vào nhánh chậm nhất nếu ứng dụng cần tất cả kết quả. Nếu chỉ cần một phần dữ liệu, chính sách hợp nhất có thể cho phép hoàn thành khi đủ một số nhánh.

Trong tracing, mục tiêu là thể hiện được:

- Nhánh nào được tạo bởi thao tác điều phối nào.
- Mỗi nhánh mất bao lâu và kết thúc ra sao.
- Nhánh nào thất bại, timeout hoặc bị hủy.
- Thời điểm bắt đầu hợp nhất và kết quả cuối cùng.
- Quan hệ với các trace khác nếu một nhánh được kích hoạt từ nhiều nguồn độc lập.

## 2. Chọn mô hình span cho các nhánh song song

Nếu các nhánh được tạo trực tiếp để phục vụ một thao tác điều phối đang hoạt động, mô hình thường phù hợp là một span cha và nhiều span con. Mỗi span con mô tả một nhánh. Chúng có thể chạy đồng thời trên nhiều thread nhưng vẫn thuộc cùng trace.

Ví dụ:

~~~text
Trace T
  |
  +-- order.enrich                 (span điều phối)
        |
        +-- inventory.fetch        (nhánh A)
        |
        +-- pricing.quote          (nhánh B)
        |
        +-- delivery.lookup        (nhánh C)
        |
        +-- order.merge            (hợp nhất)
~~~

Span cha cần sống đủ lâu để bao phủ vòng đời các nhánh mà nó điều phối. Nếu span cha kết thúc trước khi các nhánh hoàn tất, trace có thể thể hiện sai thời gian tổng thể và các nhánh có thể tiếp tục chạy sau khi ngữ cảnh nghiệp vụ ban đầu đã kết thúc.

Không cần tạo thêm span cho mọi lời gọi hàm nhỏ. Hãy tạo span cho các đơn vị công việc có ý nghĩa vận hành, chẳng hạn gọi dependency, tính toán đáng kể hoặc một giai đoạn hợp nhất. Đặt tên span theo thao tác ổn định, không đưa order ID hoặc giá trị thay đổi theo từng request vào tên.

### 2.1. Khi nào dùng quan hệ cha-con?

Dùng parent-child khi:

- Các nhánh được khởi chạy như một phần của cùng thao tác điều phối.
- Có một Context cha rõ ràng tại thời điểm tạo nhánh.
- Vòng đời của nhánh nằm trong phạm vi nghiệp vụ của thao tác cha.
- Muốn xem các nhánh trong cùng trace và so sánh thời gian thực thi.

Mỗi span con có một parent duy nhất. Nếu một nhánh có nhiều nguồn kích hoạt độc lập, parent-child đơn thuần không thể diễn đạt đầy đủ mọi quan hệ. Khi đó, hãy cân nhắc span links.

## 3. Giữ Context khi gửi nhánh sang executor

Context hiện hành trong OpenTelemetry Java thường gắn với thread. Khi công việc được đưa vào thread pool, Context không tự động đi theo mọi Executor hoặc callback. Nếu không capture Context ở thread điều phối, span nhánh có thể trở thành root span hoặc gắn nhầm với Context đang có trên worker thread.

Thời điểm capture rất quan trọng:

1. Kích hoạt span điều phối.
2. Lấy Context hiện hành trong phạm vi span điều phối.
3. Truyền Context đó cho từng nhánh khi submit.
4. Trên worker thread, tạo span nhánh với Context cha đã capture.
5. Kích hoạt Context của span nhánh trong lúc chạy công việc.
6. Đóng Scope và kết thúc span nhánh trong mọi trường hợp.

~~~text
Request thread                         Worker pool

order.enrich span
      |
      | capture parent Context
      |
      +---- submit branch A ----------> inventory.fetch span
      |
      +---- submit branch B ----------> pricing.quote span
      |
      +---- submit branch C ----------> delivery.lookup span
      |
      | wait / merge
      v
order.merge span
~~~

Context được capture phải thuộc đúng request hiện tại. Không lưu Context request vào một biến static hoặc dùng chung giữa nhiều request.

## 4. Tạo nhánh song song bằng CompletableFuture

Ví dụ sau minh họa ba nhánh chạy song song. Mỗi nhánh nhận cùng Context cha, tạo span riêng, kích hoạt Context chứa span đó và kết thúc span trong finally.

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Executor;
import java.util.function.Supplier;

public class OrderEnrichment {
    private final Tracer tracer;
    private final Executor executor;
    private final InventoryClient inventoryClient;
    private final PricingClient pricingClient;
    private final DeliveryClient deliveryClient;

    public OrderEnrichment(
            Tracer tracer,
            Executor executor,
            InventoryClient inventoryClient,
            PricingClient pricingClient,
            DeliveryClient deliveryClient) {
        this.tracer = tracer;
        this.executor = executor;
        this.inventoryClient = inventoryClient;
        this.pricingClient = pricingClient;
        this.deliveryClient = deliveryClient;
    }

    public OrderView enrich(String orderId) {
        Span parent = tracer.spanBuilder("order.enrich").startSpan();

        try (Scope parentScope = parent.makeCurrent()) {
            Context parentContext = Context.current();

            CompletableFuture<Inventory> inventory =
                branch(parentContext, "inventory.fetch",
                    () -> inventoryClient.fetch(orderId));

            CompletableFuture<Price> price =
                branch(parentContext, "pricing.quote",
                    () -> pricingClient.quote(orderId));

            CompletableFuture<Delivery> delivery =
                branch(parentContext, "delivery.lookup",
                    () -> deliveryClient.lookup(orderId));

            try {
                CompletableFuture.allOf(inventory, price, delivery).join();

                Span merge = tracer.spanBuilder("order.merge").startSpan();
                try (Scope mergeScope = merge.makeCurrent()) {
                    return combine(
                        inventory.join(),
                        price.join(),
                        delivery.join()
                    );
                } catch (RuntimeException exception) {
                    merge.recordException(exception);
                    merge.setAttribute("error.type", exception.getClass().getName());
                    merge.setStatus(StatusCode.ERROR);
                    throw exception;
                } finally {
                    merge.end();
                }
            } catch (RuntimeException exception) {
                Throwable cause = exception instanceof CompletionException
                    && exception.getCause() != null
                    ? exception.getCause()
                    : exception;
                parent.recordException(cause);
                parent.setAttribute("error.type", cause.getClass().getName());
                parent.setStatus(StatusCode.ERROR);
                throw exception;
            }
        } finally {
            parent.end();
        }
    }

    private <T> CompletableFuture<T> branch(
            Context parentContext,
            String spanName,
            Supplier<T> operation) {
        return CompletableFuture.supplyAsync(() -> {
            Span span = tracer.spanBuilder(spanName)
                .setParent(parentContext)
                .startSpan();
            Context branchContext = parentContext.with(span);

            try (Scope scope = branchContext.makeCurrent()) {
                return operation.get();
            } catch (RuntimeException exception) {
                span.recordException(exception);
                span.setAttribute("error.type", exception.getClass().getName());
                span.setStatus(StatusCode.ERROR);
                throw exception;
            } finally {
                span.end();
            }
        }, executor);
    }

    private OrderView combine(
            Inventory inventory,
            Price price,
            Delivery delivery) {
        return new OrderView(inventory, price, delivery);
    }
}
~~~

InventoryClient, PricingClient, DeliveryClient, Inventory, Price, Delivery và OrderView là các kiểu minh họa của ứng dụng. Đoạn mã tập trung vào cách giữ quan hệ trace và không phải một lớp có thể biên dịch độc lập nếu chưa bổ sung các kiểu đó.

Trong ví dụ:

- Span order.enrich được kích hoạt trước khi submit các nhánh.
- parentContext được capture một lần và truyền tường minh cho từng nhánh.
- Mỗi span nhánh dùng setParent(parentContext) để chỉ rõ quan hệ cha.
- branchContext = parentContext.with(span) giữ cả ngữ cảnh cha và span nhánh trong lúc xử lý.
- allOf(...).join() chờ tất cả nhánh hoàn tất trước khi span cha kết thúc.
- order.merge được tạo trong Context của span điều phối để phản ánh giai đoạn hợp nhất.
- Lỗi của nhánh được ghi trên span nhánh; lỗi làm toàn bộ thao tác thất bại cũng được ghi trên span cha.

Trong ứng dụng thực tế, cần cấu hình executor có giới hạn thread và queue phù hợp. Không dùng một executor không giới hạn cho các nhánh có thể tăng đột biến, vì lượng công việc và bộ nhớ chờ có thể tăng ngoài kiểm soát.

## 5. Vì sao mỗi nhánh cần Context riêng?

Các nhánh cùng chia sẻ Context cha nhưng không chia sẻ một Context con mutable. OpenTelemetry Context là bất biến: gọi with(span) tạo một Context mới. Mỗi nhánh tạo Context riêng chứa span của nhánh đó.

~~~text
parentContext
   |
   +-- parentContext.with(spanA) --> branch A
   |
   +-- parentContext.with(spanB) --> branch B
   |
   +-- parentContext.with(spanC) --> branch C
~~~

Nếu dùng chung một Context đã chứa span của nhánh A cho nhánh B hoặc C, quan hệ trace có thể sai. Hãy luôn bắt đầu mỗi nhánh từ Context cha đã capture và thêm span tương ứng của chính nhánh đó.

Không giữ Scope mở trên thread điều phối rồi kỳ vọng worker thread tự nhận Context. Scope chỉ kích hoạt Context trong phạm vi thread thực thi nơi nó được mở. Việc truyền Context sang worker cần được thực hiện tường minh hoặc qua cơ chế wrap/instrumentation phù hợp.

## 6. Hợp nhất kết quả và tạo span merge

Fan-in có thể có nhiều chính sách:

- Chờ tất cả nhánh hoàn thành rồi hợp nhất.
- Chờ một số nhánh bắt buộc, còn nhánh khác là tùy chọn.
- Hoàn thành khi có đủ số lượng phản hồi.
- Dùng kết quả đầu tiên hợp lệ.
- Trả kết quả một phần khi một hoặc nhiều dependency không sẵn sàng.

Span merge giúp phân biệt thời gian chờ nhánh với thời gian xử lý kết quả. Nó có thể chứa attributes tổng quát như số nhánh thành công, số nhánh lỗi hoặc chiến lược hợp nhất. Không đưa ID riêng lẻ của mọi request hoặc message vào tên span.

Ví dụ:

~~~text
order.enrich
  |
  +-- inventory.fetch      45 ms
  +-- pricing.quote        80 ms
  +-- delivery.lookup     120 ms
  |
  +-- order.merge          8 ms
~~~

Nếu ứng dụng chờ tất cả nhánh, thời gian span cha xấp xỉ thời gian nhánh chậm nhất cộng thời gian điều phối và hợp nhất. Các span con chạy song song nên tổng duration của chúng có thể lớn hơn duration của span cha; đây là điều bình thường.

### 6.1. Kết quả một phần

Nếu một nhánh tùy chọn thất bại nhưng response vẫn hợp lệ, span cha không nhất thiết phải là ERROR. Hãy xác định hợp đồng nghiệp vụ:

- Nếu nhánh thất bại làm yêu cầu không thể hoàn thành, span cha nên phản ánh ERROR.
- Nếu nhánh là tùy chọn và ứng dụng trả kết quả một phần đúng hợp đồng, span cha có thể giữ UNSET; span nhánh thất bại vẫn mang ERROR.
- Nếu hệ thống xác nhận kết quả thành công tường minh, có thể cân nhắc OK sau khi mọi điều kiện hoàn tất đã được kiểm tra.

Có thể ghi một attribute có tập giá trị giới hạn, chẳng hạn order.enrichment.result = partial, để phân biệt kết quả nghiệp vụ một phần. Không dùng status description để ghi toàn bộ danh sách nhánh thất bại.

## 7. Parent-child và span links

Span link thể hiện mối liên hệ giữa span hiện tại và một SpanContext khác. Link không biến span được liên kết thành parent, không thay đổi trace ID của span hiện tại và không tạo thêm cạnh cha-con trong cây span.

| Quan hệ | Parent-child | Span link |
|---|---|---|
| Số nguồn cha | Một parent | Có thể liên kết nhiều SpanContext |
| Cấu trúc trace | Thuộc cùng cây trace | Có thể liên kết các trace độc lập |
| Ngữ nghĩa | Thao tác con nằm trong phạm vi thao tác cha | Có quan hệ nhân quả hoặc liên quan nhưng không nhất thiết là con trực tiếp |
| Phù hợp với | Các nhánh được điều phối trực tiếp bởi một thao tác | Batch, fan-in, công việc tách rời hoặc nhiều nguồn kích hoạt |
| Tác động đến trace ID | Span con dùng trace ID của parent | Link không làm thay đổi trace ID của span hiện tại |

Với ba nhánh được khởi chạy trực tiếp bởi order.enrich, parent-child thường là mô hình dễ hiểu. Span links hữu ích khi một thao tác mới liên quan đến nhiều trace khác nhau hoặc khi công việc được xử lý độc lập sau một khoảng thời gian.

Không nên dùng link thay cho parent chỉ vì tác vụ chạy trên thread khác. Thread khác không tự tạo ra một trace mới; Context có thể được truyền và span nhánh vẫn là con của span điều phối.

## 8. Tạo span mới và liên kết nhiều nguồn bằng SpanBuilder

Khi một tác vụ tổng hợp dữ liệu từ nhiều trace, có thể tạo span độc lập và thêm link đến các SpanContext nguồn. Các link phải được thêm trước khi gọi startSpan().

Ví dụ:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanBuilder;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

import java.util.List;

public class BatchAggregator {
    private final Tracer tracer;

    public void aggregate(List<Context> sourceContexts) {
        SpanBuilder builder = tracer.spanBuilder("orders.aggregate")
            .setSpanKind(SpanKind.INTERNAL)
            .setNoParent();

        for (Context sourceContext : sourceContexts) {
            SpanContext source = Span.fromContext(sourceContext)
                .getSpanContext();

            if (source.isValid()) {
                builder.addLink(source);
            }
        }

        Span aggregateSpan = builder.startSpan();
        try (Scope scope = aggregateSpan.makeCurrent()) {
            performAggregation();
        } finally {
            aggregateSpan.end();
        }
    }

    private void performAggregation() {
        // Tổng hợp dữ liệu từ nhiều nguồn.
    }
}
~~~

Ví dụ tạo một span độc lập, không có parent, rồi thêm link đến các context nguồn. Trong thực tế, sourceContexts thường được tạo bằng cách extract context từ headers của từng message. Chỉ thêm link cho SpanContext hợp lệ.

### 8.1. Vì sao thêm link trước startSpan()?

SpanBuilder nhận links trước khi span được tạo. Sampler có thể sử dụng thông tin link để quyết định có ghi nhận span hay không. Nếu thêm link sau khi span đã bắt đầu thì quyết định sampling ban đầu không thể dựa trên link đó.

Vì vậy, hãy thu thập và xác thực các SpanContext nguồn trước, sau đó thêm links vào builder rồi mới gọi startSpan().

### 8.2. Giới hạn và chất lượng links

Không nên thêm hàng nghìn links vào một span chỉ vì batch có hàng nghìn phần tử. Số lượng link có thể làm tăng kích thước trace và chi phí backend. Hãy chọn giới hạn có chủ đích, áp dụng giới hạn link của SDK nếu có và ghi nhận số lượng nguồn liên quan bằng metric hoặc attribute tổng hợp khi cần.

Link cần giữ đúng nguồn và ngữ nghĩa. Không tạo link giả bằng cách tự sinh trace ID hoặc span ID. Dùng SpanContext được extract từ propagation hoặc lấy từ span thật trong cùng tiến trình.

## 9. Message batch và công việc bất đồng bộ kéo dài

Một consumer có thể nhận nhiều message đến từ các producer khác nhau rồi xử lý chung trong một batch. Nếu tạo một span consumer cho batch, không nên chọn một message bất kỳ làm parent cho cả batch. Cách đó làm các message còn lại mất quan hệ.

Một mô hình thường dùng:

~~~text
Trace A: producer A ----+
                       |
Trace B: producer B ----+---- links ----> batch.process
                       |
Trace C: producer C ----+
~~~

Span batch có thể là span gốc mới với links đến các producer context. Mỗi message vẫn giữ trace context riêng trong headers. Nếu xử lý từng message thành các span độc lập, có thể dùng Context của từng message làm parent hoặc link theo semantic conventions của messaging instrumentation.

Với tác vụ bất đồng bộ chạy lâu sau khi request ban đầu đã kết thúc, cần quyết định rõ liệu nó còn là phần con của request hay là công việc độc lập được kích hoạt bởi request. Nếu nghiệp vụ là một workflow tách rời, có thể tạo trace mới và liên kết với Context ban đầu bằng span link. Điều này giúp trace mới có vòng đời riêng mà vẫn truy nguyên được nguyên nhân khởi chạy.

## 10. Timeout, cancellation và retry

Nhiều nhánh song song cần chính sách rõ khi một nhánh quá chậm hoặc thất bại.

### 10.1. Timeout

Timeout có thể áp dụng cho từng dependency hoặc cho toàn bộ thao tác điều phối. Khi timeout:

- Ghi nhận lỗi trên span nhánh nếu thao tác gọi dependency thực sự kết thúc do timeout.
- Dừng hoặc hủy công việc còn lại nếu chính sách cho phép.
- Chỉ kết thúc span cha sau khi đã xử lý trạng thái các nhánh theo chính sách.
- Phân biệt timeout của toàn bộ request với timeout của một nhánh tùy chọn.

Không để span cha kết thúc trong khi các nhánh vẫn tiếp tục chạy ngoài vòng đời request nếu kiến trúc không chủ ý hỗ trợ công việc tách rời. Nếu nhánh được phép tiếp tục, hãy thiết kế nó thành workflow riêng và dùng link khi cần liên kết với request đã khởi chạy.

### 10.2. Cancellation

Hủy tác vụ có thể là hành động điều phối bình thường khi một nhánh khác đã cung cấp đủ kết quả hoặc request client đã bị hủy. Không phải mọi cancellation đều là lỗi kỹ thuật.

Hãy ghi nhận lý do hủy theo ngữ cảnh. Nếu cancellation là kết quả bình thường của chính sách fan-in, không nhất thiết đánh dấu ERROR. Nếu thao tác bị hủy do một lỗi khiến yêu cầu không thể hoàn thành, status có thể phản ánh lỗi đó.

### 10.3. Retry

Retry có thể được biểu diễn bằng span riêng cho từng lần thử hoặc attributes/event trên span của thao tác tổng thể. Khi cần phân tích thời gian và lỗi từng attempt, span con riêng cho mỗi attempt giúp quan sát rõ:

~~~text
inventory.fetch
  |
  +-- inventory.attempt 1   ERROR
  |
  +-- inventory.attempt 2   UNSET
~~~

Span tổng thể có thể giữ UNSET nếu retry thành công và thao tác cuối cùng hoàn thành. Nếu mọi attempt thất bại và thao tác không thể hoàn tất, span tổng thể nên phản ánh ERROR.

Không tạo tên span có chứa số lần thử hoặc ID request. Có thể dùng attribute có giá trị giới hạn như retry.attempt hoặc retry.reason nếu semantic conventions và chính sách cardinality của hệ thống cho phép.

## 11. Xử lý lỗi khi hợp nhất

Lỗi có thể xuất hiện ở nhánh, ở bước hợp nhất hoặc ở cả hai.

| Tình huống | Span nhánh | Span merge | Span điều phối |
|---|---|---|---|
| Tất cả nhánh thành công | UNSET | UNSET | UNSET |
| Một nhánh bắt buộc thất bại | ERROR ở nhánh đó | Có thể không được tạo | ERROR nếu toàn bộ thao tác thất bại |
| Nhánh tùy chọn thất bại, response một phần hợp lệ | ERROR ở nhánh đó | UNSET nếu merge thành công | UNSET nếu yêu cầu hoàn thành theo hợp đồng |
| Các nhánh thành công nhưng logic merge thất bại | UNSET | ERROR | ERROR nếu response không thể hoàn thành |
| Một attempt thất bại, retry thành công | ERROR ở attempt lỗi | Theo kết quả cuối cùng | UNSET nếu thao tác thành công |
| Client hủy request và ứng dụng dừng có kiểm soát | Theo semantics của nhánh | Có thể không tạo | Không tự động coi là lỗi |

Không tự động lan truyền status ERROR từ mọi span con lên tất cả span cha. Mỗi span phản ánh kết quả của thao tác mà nó mô tả. Span điều phối chỉ nên ERROR khi kết quả tổng thể của chính nó là thất bại.

## 12. Instrumentation trong Spring Boot

Trong Spring Boot, fan-out/fan-in thường được triển khai bằng CompletableFuture, Executor, @Async, Reactor hoặc các thư viện concurrency khác.

### 12.1. CompletableFuture

Với CompletableFuture, hãy capture Context trước khi gọi supplyAsync. Có thể kích hoạt Context trong callback bằng Scope hoặc dùng một helper tạo span nhánh như ví dụ trước.

Các callback như thenApplyAsync, thenCombineAsync hoặc handleAsync có thể chạy trên executor khác. Nếu callback tạo span hoặc gọi dependency được instrument, cần đảm bảo Context đúng được kích hoạt tại callback đó. Không giả định Context tự truyền qua mọi stage.

### 12.2. @Async và executor Spring

Với @Async, cấu hình một executor dùng chung có giới hạn thread và queue. Có thể dùng TaskDecorator hoặc cơ chế context propagation tương thích để capture Context lúc submit và kích hoạt nó khi task chạy.

Trước khi tự thêm wrapper, kiểm tra Java agent hoặc Spring integration đã instrument executor chưa. Bọc propagation nhiều lần có thể làm khó hiểu thứ tự Context và tăng nguy cơ kích hoạt sai.

### 12.3. Reactor

Reactor có Context riêng gắn với subscription. Pipeline có thể đổi scheduler, nên không thể mặc định ThreadLocal Context của OpenTelemetry luôn hiện diện ở mọi operator. Dùng instrumentation và context propagation bridge tương thích với phiên bản Reactor/Spring Boot đang triển khai.

Khi fan-out bằng các operator như zip hoặc merge, hãy xác định Context cần giữ cho từng nhánh và vị trí tạo span. Khi fan-in, tạo span tổng hợp trong Context điều phối hoặc dùng links nếu các nhánh đến từ nhiều trace độc lập.

## 13. Cardinality và chi phí telemetry

Fan-out có thể tạo nhiều span cho mỗi request. Nếu một request tạo hàng trăm hoặc hàng nghìn nhánh, số span và chi phí export có thể tăng nhanh.

Hãy cân nhắc:

- Chỉ tạo span cho nhánh có giá trị chẩn đoán.
- Dùng tên span ổn định theo thao tác, không theo ID động.
- Không đưa danh sách ID của mọi nhánh vào attributes.
- Giới hạn số link trong span batch.
- Theo dõi số nhánh, số nhánh lỗi và thời gian tổng hợp bằng metric có cardinality được kiểm soát.
- Đánh giá sampling để giữ trace hữu ích trong khi quản lý chi phí.
- Tránh tạo span cho từng phần tử nhỏ nếu một span batch hoặc metric tổng hợp đã đủ.

Không dùng metric label chứa trace ID, order ID hoặc message ID. Các định danh này có cardinality rất cao và phù hợp hơn với trace hoặc log nếu có nhu cầu điều tra.

## 14. Kiểm tra trace của nhiều nhánh song song

Một bài kiểm tra cần xác nhận cả quan hệ và thời gian:

1. Tạo một thao tác điều phối và kích hoạt span cha.
2. Submit ít nhất hai nhánh vào executor khác nhau.
3. Xác nhận mỗi nhánh có span riêng và cùng trace ID với span cha khi dùng parent-child.
4. Xác nhận parent span ID của từng nhánh là span điều phối.
5. Cho các nhánh hoàn tất theo thứ tự khác nhau và xác nhận thời gian span phản ánh đúng.
6. Làm một nhánh thất bại, kiểm tra span nhánh ERROR và chính sách status của span cha.
7. Kiểm tra span merge chỉ bắt đầu sau điều kiện fan-in cần thiết.
8. Thử kết quả một phần và xác nhận status không bị đánh dấu lỗi quá rộng.
9. Tạo batch từ nhiều trace và xác nhận span độc lập có links đến các SpanContext nguồn.
10. Kiểm tra Context trên worker thread được khôi phục sau Scope, tránh rò rỉ sang tác vụ tiếp theo.

### 14.1. Dấu hiệu và nguyên nhân thường gặp

| Biểu hiện | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Các nhánh trở thành root span | Không capture hoặc truyền Context cha | Kiểm tra Context tại thời điểm submit |
| Các nhánh nối vào request khác | Dùng Context hiện hành của worker thread | Truyền Context cha tường minh |
| Span cha kết thúc trước nhánh | Không chờ hoặc không quản lý vòng đời task | Kiểm tra allOf, cancellation và timeout |
| Duration span cha nhỏ hơn nhánh | Có thể nhánh chạy sau khi cha đã kết thúc | Kiểm tra lifecycle và công việc tách rời |
| Một nhánh lỗi làm mọi span thành ERROR | Status được lan truyền không đúng phạm vi | Đánh giá kết quả từng thao tác |
| Batch chỉ liên kết một nguồn | Chọn một parent duy nhất cho nhiều message | Thêm links cho các SpanContext hợp lệ |
| Không thấy link trong trace | Link được thêm sau startSpan hoặc Context nguồn không hợp lệ | Thêm link vào SpanBuilder trước khi start |
| Trace quá lớn | Fan-out quá rộng hoặc quá nhiều links | Giới hạn instrumentation và batch |

## 15. Nguyên tắc thiết kế

Với các nhánh được tạo trực tiếp bởi một yêu cầu, hãy dùng một span điều phối và nhiều span con. Capture Context khi span điều phối đang hiện hành, truyền Context đó đến từng nhánh và tạo Context con riêng cho mỗi span. Chờ các nhánh theo chính sách fan-in trước khi kết thúc span cha.

Tạo span merge khi bước hợp nhất có ý nghĩa vận hành riêng. Ghi nhận lỗi ở đúng span đại diện cho thao tác thất bại; không lan truyền ERROR máy móc. Nếu kết quả một phần vẫn hợp lệ theo hợp đồng nghiệp vụ, hãy thể hiện điều đó bằng attributes phù hợp và giữ status theo semantics.

Dùng span links khi công việc liên quan đến nhiều nguồn context, được xử lý độc lập hoặc không phù hợp với quan hệ cha-con trực tiếp. Thêm link vào SpanBuilder trước khi startSpan, kiểm tra SpanContext hợp lệ và giới hạn số link để kiểm soát chi phí.

Trong Java/Spring Boot, kiểm tra propagation qua CompletableFuture, executor, @Async và Reactor theo đúng integration đang sử dụng. Context phải được capture và kích hoạt tại từng ranh giới thực thi; không để thread pool trộn context giữa các request.

## Tài liệu tham khảo

- [OpenTelemetry Java API — SpanBuilder](https://javadoc.io/doc/io.opentelemetry/opentelemetry-api/latest/io/opentelemetry/api/trace/SpanBuilder.html)
- [OpenTelemetry Java API — Context](https://javadoc.io/doc/io.opentelemetry/opentelemetry-context/latest/io/opentelemetry/context/Context.html)
- [OpenTelemetry Tracing API — Links](https://opentelemetry.io/docs/specs/otel/trace/api/#link)
- [OpenTelemetry Java instrumentation](https://opentelemetry.io/docs/zero-code/java/agent/)

## Kết luận

Fan-out/fan-in cần một mô hình trace thể hiện đúng thao tác điều phối, các nhánh song song và giai đoạn hợp nhất. Khi nhánh thuộc cùng một thao tác, dùng span con và truyền Context cha tường minh sang executor. Khi công việc có nhiều nguồn hoặc vòng đời độc lập, dùng span links để giữ quan hệ mà không ép chúng vào một cây cha-con. Quản lý đúng timeout, retry, cancellation, lỗi một phần và vòng đời span cha giúp trace phản ánh chính xác hành vi bất đồng bộ trong Java/Spring Boot.
