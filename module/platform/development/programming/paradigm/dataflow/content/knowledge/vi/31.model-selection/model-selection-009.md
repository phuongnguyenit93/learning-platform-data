# Bắt đầu từ thiết kế nhỏ có thể kiểm chứng

Chọn mô hình thực thi cho một hệ thống dataflow không nên bắt đầu bằng câu hỏi “dùng framework nào?”. Câu hỏi đầu tiên là **dữ liệu đi qua graph như thế nào, tải có đặc điểm gì và hệ thống phải bảo đảm điều gì khi chậm, lỗi hoặc khởi động lại?** Một pipeline xử lý batch hữu hạn, một chuỗi tác vụ bất đồng bộ và một stream liên tục có backpressure có những yêu cầu khác nhau. Chọn mô hình quá đơn giản có thể không đáp ứng tải; chọn mô hình quá phức tạp làm tăng chi phí vận hành trước khi có bằng chứng rằng hệ thống cần nó.

Cách làm an toàn là bắt đầu bằng graph nhỏ nhất có thể mô tả đúng nghiệp vụ, định nghĩa contract của từng node và edge, rồi kiểm chứng bằng dữ liệu và phép đo. Khi một giới hạn cụ thể xuất hiện — chẳng hạn I/O độc lập cần chạy đồng thời, source liên tục cần backpressure, hoặc state cần phục hồi trên nhiều worker — ta mới thêm cơ chế tương ứng.

Bài thuộc chương **Lựa chọn mô hình** của module **DATAFLOW_PROGRAMMING**. Nội dung đưa ra quy trình chọn giữa xử lý tuần tự, CompletableFuture, Flow/Reactive Streams và runtime phân tán; cách xác định workload, latency, ordering, state, delivery guarantee và resource budget; cách xây graph nhỏ, viết contract, đặt acceptance criteria và mở rộng theo bằng chứng. Ví dụ Java 17 dùng pipeline xử lý order để so sánh ba cách thực thi và chỉ ra khi nào mỗi cách phù hợp.

## 1. Bắt đầu từ yêu cầu dữ liệu và nghiệp vụ

Một graph dataflow biểu diễn các node xử lý và quan hệ phụ thuộc giữa chúng. Node nhận input, thực hiện một phép biến đổi hoặc side effect, rồi phát output. Edge xác định dữ liệu được chuyển tới đâu và cơ chế truyền dữ liệu giữa hai node.

Trước khi chọn execution model, hãy mô tả workload bằng các câu hỏi có thể trả lời:

| Thuộc tính | Câu hỏi cần xác định | Ảnh hưởng tới lựa chọn |
| --- | --- | --- |
| Vòng đời source | Source hữu hạn hay liên tục? Có end-of-source rõ ràng không? | Batch loop, async task hay stream subscription |
| Arrival rate | Bao nhiêu item/giây? Có burst không? | Capacity, concurrency và backpressure |
| Payload | Kích thước trung bình, P95/P99 và có biến động lớn không? | Memory budget và queue theo bytes |
| Processing | CPU-bound, I/O-bound hay hỗn hợp? | Threading và executor |
| Latency | P50/P95/P99 mục tiêu là bao nhiêu? | Queueing và mức concurrency |
| Ordering | Có cần giữ thứ tự toàn graph, theo key hay không cần? | Tuần tự, partition hoặc parallel workers |
| State | Node có giữ state theo key/window không? | State store, TTL, checkpoint |
| Fan-out/fan-in | Một input tạo bao nhiêu output? Có phải chờ nhiều nhánh? | Buffer, join semantics và critical path |
| Failure | Có retry, replay, DLQ hoặc idempotency không? | Delivery guarantee và recovery |
| Deployment | Một process đủ không? Có yêu cầu scale ngang hoặc multi-region? | In-process hay distributed runtime |

Đừng thay các dữ kiện này bằng một mô tả chung như “cần hiệu năng cao”. Hãy ghi con số hoặc khoảng ước lượng ban đầu, sau đó xác minh bằng benchmark đại diện.

### 1.1. Phân biệt ba kiểu workload

**Tác vụ hữu hạn (finite computation)**

Ví dụ: đọc một danh sách file, validate một batch, tính báo cáo rồi kết thúc. Số input có giới hạn và có điểm hoàn tất rõ. Một vòng lặp tuần tự thường là baseline tốt; CompletableFuture có thể hữu ích nếu nhiều lời gọi I/O độc lập.

**Luồng liên tục (continuous stream)**

Ví dụ: nhận message từ broker hoặc event từ thiết bị. Source có thể im lặng rồi tiếp tục phát dữ liệu. Cần phân biệt no-data với completion, quản lý demand, buffer và shutdown. Flow/Reactive Streams phù hợp khi contract cần truyền backpressure qua các stage.

**Xử lý phân tán có state (distributed stateful processing)**

Ví dụ: aggregate theo key trên nhiều partition, xử lý event-time window, phục hồi state sau worker failure hoặc scale ngang. Một process đơn lẻ có thể không đáp ứng yêu cầu; runtime phân tán có checkpoint, partitioning, state management và recovery trở nên có giá trị.

### 1.2. Một yêu cầu nhỏ nhưng đủ rõ

Ví dụ pipeline xử lý order:
- Nhận OrderEvent.
- Kiểm tra orderId, customerId và số tiền.
- Chuẩn hóa dữ liệu.
- Tra cứu thông tin customer.
- Tạo EnrichedOrder.
- Ghi kết quả vào sink.

Ban đầu, chưa có yêu cầu về window, join theo event-time, replay xuyên cluster hoặc hàng triệu event mỗi giây. Vì vậy, graph đầu tiên chỉ cần một đường xử lý để xác minh đúng nghiệp vụ và chi phí từng bước.

~~~mermaid
flowchart LR
    S["Order source"] --> V["Validate"]
    V --> N["Normalize"]
    N --> E["Enrich customer"]
    E --> K["Order sink"]
~~~

Không cần thêm broker, distributed scheduler, state store hoặc nhiều worker trước khi có yêu cầu cụ thể đòi hỏi chúng.

## 2. Chọn execution model theo bản chất công việc

Các mô hình dưới đây không loại trừ nhau. Một graph có thể dùng xử lý tuần tự cho validation, CompletableFuture cho I/O hữu hạn và Flow ở boundary nhận stream liên tục.

| Mô hình | Phù hợp khi | Ưu điểm | Chi phí/cạm bẫy |
| --- | --- | --- | --- |
| Tuần tự / synchronous | Batch nhỏ, logic đơn giản, throughput vừa đủ | Dễ đọc, debug và test; ordering rõ | Một thao tác chậm chặn các thao tác sau |
| CompletableFuture | Tác vụ hữu hạn có dependency bất đồng bộ hoặc I/O độc lập | Ghép dependency, chạy song song có kiểm soát | Cần quản lý executor, concurrency, exception và cancellation |
| Flow / Reactive Streams | Stream liên tục cần demand và backpressure | Có subscription contract và flow control | Cần hiểu demand, terminal signal, operator và scheduler |
| Distributed stream runtime | Cần partition, state, checkpoint, replay và scale ngang | Quản lý execution trên nhiều worker | Vận hành, schema evolution, state migration và debugging phức tạp hơn |

### 2.1. Khi xử lý tuần tự là lựa chọn tốt

Bắt đầu tuần tự nếu:
- Input hữu hạn và kích thước có giới hạn.
- Một request phải xử lý theo thứ tự.
- Dependency không yêu cầu concurrency.
- Đo baseline cho thấy latency/throughput đáp ứng mục tiêu.
- Team cần xác minh business logic trước.

Tuần tự không đồng nghĩa với thiết kế kém. Nó là baseline giúp biết chi phí thực của từng phép biến đổi mà không bị nhiễu bởi scheduling và race condition.

### 2.2. Khi CompletableFuture phù hợp

Dùng CompletableFuture khi một computation có kết quả hữu hạn nhưng các bước có thể chờ I/O hoặc phụ thuộc lẫn nhau:
- Gọi nhiều service độc lập rồi kết hợp kết quả.
- Đọc metadata và pricing song song.
- Gọi database/HTTP mà không giữ thread chờ blocking.
- Ghép chuỗi bước có dependency rõ ràng.

thenApply biến đổi kết quả đồng bộ khi stage trước hoàn tất; thenCompose nối một future được tạo từ kết quả trước để tránh future lồng nhau; allOf chờ nhiều future hoàn tất. Chúng không tự tạo giới hạn concurrency hoặc backpressure cho một stream vô hạn.

### 2.3. Khi Flow hoặc Reactive Streams phù hợp

Dùng Flow khi source phát liên tục và consumer cần báo lượng dữ liệu có thể nhận:
- request(n) biểu diễn demand.
- onNext phát item.
- onError kết thúc bằng lỗi.
- onComplete kết thúc bình thường.
- cancel dừng subscription.

Backpressure giúp downstream điều tiết upstream theo demand, nhưng chỉ hiệu quả nếu mọi adapter và queue trong đường đi đều có giới hạn. Nếu một connector gom vô hạn item trước khi phát vào Flow, graph vẫn có thể cạn memory.

### 2.4. Khi cần runtime phân tán

Cân nhắc distributed runtime khi có bằng chứng về một hoặc nhiều yêu cầu:
- Throughput vượt khả năng một process/host sau khi đã tối ưu hợp lý.
- Cần partition theo key và xử lý state trên nhiều worker.
- Cần checkpoint/recovery có semantics được runtime hỗ trợ.
- Cần event-time windows, watermark và late-event policy.
- Cần replay, state restoration hoặc fault tolerance xuyên worker.
- Cần scale ngang theo partition hoặc tenant.

Distributed runtime không tự làm logic đúng hơn. Contract về schema, ordering, idempotency, event-time và failure vẫn phải do ứng dụng xác định.

## 3. Quy trình lựa chọn: từ graph nhỏ tới mô hình phù hợp

Dùng quy trình theo thứ tự sau.

### Bước 1 — Viết một đường dữ liệu đầu cuối

Mô tả source, các transformation và sink bằng một graph đơn giản. Mỗi node nên làm một việc có thể kiểm chứng. Chưa thêm fan-out hoặc state nếu nghiệp vụ chưa yêu cầu.

### Bước 2 — Viết contract cho từng node và edge

Với mỗi node, xác định:
- Input schema và output schema.
- Điều kiện hợp lệ và lỗi có thể xảy ra.
- Có side effect hay không.
- Có giữ state hay không.
- Có thể chạy song song không.
- Có cần giữ ordering không.
- Timeout và resource budget.

Với mỗi edge, xác định:
- Truyền object hay serialized bytes.
- Queue có capacity bao nhiêu item/byte.
- Khi đầy thì block, suspend, reject hay spill.
- Có đảm bảo ordering không.
- Có retry/replay không.
- Ai sở hữu packet sau khi handoff.

### Bước 3 — Chọn mô hình đơn giản nhất đáp ứng contract

- Nếu xử lý tuần tự đáp ứng latency và throughput, giữ baseline tuần tự.
- Nếu I/O độc lập là bottleneck, thử CompletableFuture với executor và concurrency limit.
- Nếu source liên tục và cần demand-based flow control, thử Flow/Reactive Streams.
- Nếu cần stateful partitioning, checkpoint và recovery phân tán, đánh giá distributed runtime.

Chọn theo yêu cầu đo được, không chọn theo số lượng tính năng framework có sẵn.

### Bước 4 — Đặt acceptance criteria trước khi tối ưu

Ví dụ:
- 10.000 input hợp lệ tạo đúng 10.000 output.
- Input không hợp lệ được reject hoặc chuyển DLQ theo policy.
- Không có output trùng trong phạm vi idempotency key.
- Ordering được giữ theo orderId hoặc partition key đã chọn.
- P95 end-to-end latency dưới ngưỡng mục tiêu ở arrival rate đã định.
- Queue không vượt capacity và heap không tăng không giới hạn.
- Khi sink chậm, producer bị điều tiết hoặc nhận overload result theo policy.
- Khi source lỗi, graph báo failure và phục hồi từ checkpoint/offset đúng contract.

Acceptance criteria cần ghi rõ tải, thời gian chạy, payload distribution và môi trường.

### Bước 5 — Thêm một độ phức tạp mỗi lần

Ví dụ lộ trình:
1. Một source, một transform, một sink.
2. Thêm validation và error path.
3. Đo stage latency và throughput.
4. Thêm một lời gọi I/O.
5. Chạy I/O song song có giới hạn nếu baseline cho thấy lợi ích.
6. Thêm bounded queue/backpressure nếu source liên tục.
7. Thêm state/window khi nghiệp vụ cần.
8. Chuyển sang distributed execution khi yêu cầu partition/recovery/scale chứng minh cần thiết.

Sau mỗi bước, chạy lại cùng acceptance criteria để biết thay đổi nào tạo lợi ích và chi phí nào tăng lên.

## 4. Worked example: pipeline xử lý order

Giả sử yêu cầu ban đầu:
- Đầu vào là batch hữu hạn gồm order event.
- Mỗi order cần validate và normalize.
- Customer lookup là HTTP/database I/O.
- Kết quả cần giữ thứ tự như input trong báo cáo.
- Sink ghi vào một danh sách kết quả trong ví dụ.
- Nếu lookup lỗi, batch phải báo lỗi; retry chưa nằm trong phiên bản đầu.

Các quyết định:
1. Viết baseline tuần tự để xác minh business rule.
2. Đo thời gian customer lookup và tổng latency.
3. Nếu lookup chiếm phần lớn thời gian và các order độc lập, chuyển lookup sang CompletableFuture có concurrency limit.
4. Nếu sau này source đổi thành event stream liên tục, đặt Flow ở source boundary và giữ demand tới khi processing hoàn tất.
5. Chỉ đưa graph sang distributed runtime khi có yêu cầu partition/checkpoint/scale ngang.

### 4.1. Baseline tuần tự bằng Java 17

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record OrderEvent(
    String orderId,
    String customerId,
    long amountCents
) {}

record Customer(String customerId, String tier) {}

record EnrichedOrder(
    String orderId,
    String customerId,
    String customerTier,
    long amountCents
) {}

final class SequentialOrderPipeline {
    static List<EnrichedOrder> run(
            List<OrderEvent> events,
            java.util.function.Function<String, Customer> customerLookup) {
        List<EnrichedOrder> output = new ArrayList<>();

        for (OrderEvent event : events) {
            validate(event);

            String orderId = event.orderId().trim();
            String customerId = event.customerId().trim();

            Customer customer = Objects.requireNonNull(
                customerLookup.apply(customerId),
                "customer not found: " + customerId
            );

            output.add(new EnrichedOrder(
                orderId,
                customerId,
                customer.tier(),
                event.amountCents()
            ));
        }

        return List.copyOf(output);
    }

    private static void validate(OrderEvent event) {
        Objects.requireNonNull(event, "event");

        if (event.orderId() == null || event.orderId().isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }
        if (event.customerId() == null || event.customerId().isBlank()) {
            throw new IllegalArgumentException("customerId is required");
        }
        if (event.amountCents() < 0) {
            throw new IllegalArgumentException("amount must not be negative");
        }
    }
}
~~~

Đây là baseline dễ kiểm tra:
- Mỗi input đi qua validate trước lookup.
- Output được thêm theo đúng thứ tự input.
- Lỗi lookup dừng batch theo policy hiện tại.
- Không có concurrency hoặc queue ẩn trong pipeline.

Để test, truyền một lookup giả trả customer xác định cho mỗi ID. Sau đó kiểm tra số lượng output, nội dung từng record và thứ tự. Đo baseline trước khi thay đổi execution model.

## 5. Chuyển sang CompletableFuture khi I/O độc lập

Nếu customer lookup chậm và các order không phụ thuộc nhau, có thể overlap I/O. Cần dùng executor phù hợp và giới hạn số tác vụ đồng thời. Không tạo hàng triệu future cùng lúc cho một batch rất lớn.

Ví dụ dưới đây giả định:
- validateAndNormalize là CPU work ngắn.
- customerClient.findByIdAsync trả về future và không block thread gọi.
- Client triển khai giới hạn số request in-flight và connection pool.
- Batch có kích thước đã giới hạn; với batch lớn, dùng window/batch nhỏ để giới hạn số future in-flight.

~~~java
import java.util.List;
import java.util.concurrent.CompletableFuture;

record NormalizedOrder(
    String orderId,
    String customerId,
    long amountCents
) {}

interface AsyncCustomerClient {
    CompletableFuture<Customer> findByIdAsync(String customerId);
}

final class AsyncOrderPipeline {
    static CompletableFuture<EnrichedOrder> enrich(
            OrderEvent event,
            AsyncCustomerClient customerClient) {
        NormalizedOrder normalized = validateAndNormalize(event);

        return customerClient.findByIdAsync(normalized.customerId())
            .thenApply(customer -> new EnrichedOrder(
                normalized.orderId(),
                normalized.customerId(),
                customer.tier(),
                normalized.amountCents()
            ));
    }

    static CompletableFuture<List<EnrichedOrder>> enrichBatch(
            List<OrderEvent> events,
            AsyncCustomerClient customerClient) {
        List<CompletableFuture<EnrichedOrder>> futures = events.stream()
            .map(event -> enrich(event, customerClient))
            .toList();

        CompletableFuture<Void> all = CompletableFuture.allOf(
            futures.toArray(CompletableFuture[]::new)
        );

        return all.thenApply(ignored ->
            futures.stream()
                .map(CompletableFuture::join)
                .toList()
        );
    }

    private static NormalizedOrder validateAndNormalize(OrderEvent event) {
        if (event == null
                || event.orderId() == null
                || event.orderId().isBlank()
                || event.customerId() == null
                || event.customerId().isBlank()
                || event.amountCents() < 0) {
            throw new IllegalArgumentException("invalid order event");
        }

        return new NormalizedOrder(
            event.orderId().trim(),
            event.customerId().trim(),
            event.amountCents()
        );
    }
}
~~~

allOf chờ tất cả future hoàn tất. Sau khi tất cả hoàn tất bình thường, join lấy kết quả theo thứ tự danh sách future ban đầu, vì vậy thứ tự output của batch được giữ dù lookup hoàn tất theo thứ tự khác.

Ví dụ trên tạo một future cho mỗi phần tử, nên chỉ phù hợp khi batch đã có giới hạn kích thước. Với batch lớn hoặc source liên tục, cần giới hạn số future in-flight bằng semaphore, bounded executor, batch window hoặc stream model có backpressure. Không dùng parallelStream hoặc common pool như một concurrency policy thay thế.

### 5.1. Quyết định executor

Nếu client thực sự asynchronous, không cần bọc lời gọi đó trong supplyAsync chỉ để “làm nó async” thêm lần nữa. Nếu client là blocking:
- Dùng executor riêng cho blocking I/O.
- Đặt thread count và queue capacity rõ.
- Đặt timeout và giới hạn connection pool.
- Xử lý rejection khi executor quá tải.
- Không block event-loop hoặc callback thread.

CPU-bound transform nên dùng executor phù hợp với CPU work. Không dùng chung một pool không giới hạn cho CPU, blocking I/O và callback tùy ý.

### 5.2. Cancellation và failure

CompletableFuture có thể hoàn tất bình thường, exceptional hoặc bị cancel. Cần xác định:
- Một lookup lỗi có làm fail cả batch không?
- Có cho phép partial result không?
- Retry áp dụng cho lỗi nào?
- Timeout có hủy request HTTP thực tế không?
- Nếu caller cancel batch, các request con có được cancel không?
- Sink đã ghi một phần thì rollback/compensation thế nào?

CompletableFuture.cancel không bảo đảm tự dừng I/O bên dưới. Client adapter cần hỗ trợ cancellation thực tế hoặc ghi rõ giới hạn đó.

## 6. Chọn Flow khi source liên tục và cần backpressure

Nếu order không còn đến theo batch hữu hạn mà đến liên tục từ broker, source và processor cần một contract stream. Ví dụ tối giản dưới đây cho thấy subscriber chỉ yêu cầu một item sau khi xử lý item hiện tại.

~~~java
import java.util.concurrent.Flow;

final class OrderSubscriber implements Flow.Subscriber<OrderEvent> {
    private Flow.Subscription subscription;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(OrderEvent event) {
        try {
            validate(event);
            process(event);
        } catch (RuntimeException error) {
            subscription.cancel();
            onProcessingFailure(error);
            return;
        }

        // Request only after this item has been handled.
        subscription.request(1);
    }

    @Override
    public void onError(Throwable error) {
        onSourceFailure(error);
    }

    @Override
    public void onComplete() {
        flushAndDrain();
    }

    private void validate(OrderEvent event) {
        if (event == null || event.amountCents() < 0) {
            throw new IllegalArgumentException("invalid order");
        }
    }

    private void process(OrderEvent event) {
        // Transform and hand off to the next stage.
    }

    private void onProcessingFailure(Throwable error) {
        // Apply a defined failure policy.
    }

    private void onSourceFailure(Throwable error) {
        // Recover or fail the graph.
    }

    private void flushAndDrain() {
        // Flush accepted work before closing downstream resources.
    }
}
~~~

Subscriber xử lý tuần tự và request item tiếp theo sau khi xử lý xong item hiện tại. Điều này giữ demand thấp và dễ kiểm chứng, nhưng giới hạn concurrency ở một item. Nếu chuyển xử lý sang executor, chỉ request thêm theo số slot in-flight còn trống; nếu request ngay sau khi enqueue vô hạn vào executor, backpressure đã bị phá vỡ tại adapter.

### 6.1. Flow không tự giải quyết mọi vấn đề về stream

Cần vẫn xác định:
- Queue capacity theo item và bytes.
- Chính sách khi buffer đầy.
- Ordering theo key/partition.
- Retry và duplicate handling.
- Source completion khác idle/timeout.
- Sink durability và offset commit.
- Cancellation và graceful shutdown.
- Scheduler cho blocking I/O.

Flow là contract điều khiển dòng dữ liệu trong một process hoặc giữa các thành phần tương thích. Nó không tự cung cấp distributed checkpoint, durable replay hoặc state recovery trên nhiều máy.

## 7. Khi nào chuyển từ in-process sang distributed?

Đừng chuyển sang distributed chỉ vì graph có nhiều node. Nhiều node trong một process vẫn có thể chạy tốt nếu resource và failure model phù hợp.

Hãy cân nhắc distributed execution khi có yêu cầu rõ:

| Nhu cầu | Cơ chế cần xem xét |
| --- | --- |
| Scale throughput theo partition | Partition key, parallel workers, rebalance |
| State lớn hơn memory một process | State backend, TTL, snapshot/checkpoint |
| Recovery sau worker/host failure | Durable source offset và checkpoint |
| Event-time window trên nhiều partition | Watermark, late-event policy, state cleanup |
| Replay một đoạn lịch sử | Retention, offset reset, deterministic processing |
| Cách ly tenant/resource | Quota, scheduler và deployment boundary |
| Multi-region hoặc disaster recovery | Replication, consistency và recovery objective |

Trước khi chuyển, hãy đo baseline một process và xác định bottleneck là CPU, I/O, memory, queueing hay dependency. Distributed execution có thêm network, serialization, coordination, partial failure và operational overhead. Nó chỉ có lợi khi các yêu cầu phân tán bù được chi phí đó.

### 7.1. Chuyển đổi không làm biến mất contract

Khi một edge trở thành network boundary, cần bổ sung:
- Schema version và compatibility.
- Serialization format và maximum payload size.
- Authentication/authorization.
- Delivery semantics và deduplication.
- Timeout, retry, DLQ.
- Network partition và partial failure behavior.
- Trace context và correlation ID.

Không giả định rằng object handoff trong một JVM và message handoff qua broker có cùng semantics.

## 8. Kiểm chứng thiết kế bằng số đo

Một thiết kế nhỏ chỉ có giá trị khi tiêu chí thành công có thể quan sát được.

### 8.1. Metrics tối thiểu

| Metric | Ý nghĩa |
| --- | --- |
| Offered rate | Source muốn phát bao nhiêu item/giây |
| Accepted rate | Graph chấp nhận bao nhiêu item/giây |
| Completed rate | Sink hoàn tất bao nhiêu item/giây |
| End-to-end latency | Từ source acceptance đến sink completion |
| Stage duration | Thời gian compute hoặc I/O của từng node |
| Queue depth/bytes | Backlog đang giữ trong buffer |
| In-flight | Item đã nhận nhưng chưa hoàn tất |
| Rejection/drop | Item bị từ chối hoặc bỏ theo policy |
| Error/retry | Failure và số lần retry |
| Resource usage | CPU, heap, GC, thread, connection và network |

Dùng histogram để xem P50/P95/P99. Average có thể che giấu tail latency khi downstream thỉnh thoảng chậm.

### 8.2. Đo đúng boundary

- Compute time: bắt đầu khi node thực sự chạy logic, kết thúc khi logic trả kết quả.
- Queue residence: từ lúc enqueue thành công tới lúc dequeue.
- Admission wait: từ lúc producer thử gửi tới lúc buffer chấp nhận.
- I/O duration: theo contract của client, phân biệt local send với remote ACK.
- End-to-end: từ source acceptance tới sink completion/commit theo định nghĩa nghiệp vụ.

Không cộng các span song song như thể chúng chạy nối tiếp. Với fan-out/fan-in, end-to-end latency thường do critical path quyết định.

### 8.3. Kiểm tra tải và slow sink

Chạy ít nhất các kịch bản:
1. Source và sink cùng tốc độ.
2. Source nhanh hơn sink.
3. Sink chậm theo burst.
4. Payload nhỏ và payload lớn.
5. Một partition/key nóng.
6. Dependency timeout hoặc trả lỗi.
7. Source reconnect và replay.
8. Shutdown trong lúc còn in-flight work.

Quan sát queue, memory và latency. Nếu backlog tăng mãi khi completed rate thấp hơn offered rate, tăng buffer chỉ trì hoãn overload.

## 9. Các dấu hiệu cho thấy cần đổi mô hình

| Dấu hiệu quan sát | Điều cần xác minh | Thay đổi có thể phù hợp |
| --- | --- | --- |
| Thread bị block lâu trong HTTP/DB | I/O chiếm phần lớn wall time | Async client hoặc CompletableFuture |
| Nhiều tác vụ độc lập chờ cùng dependency | Có thể overlap mà không vi phạm ordering | Concurrency có giới hạn |
| Queue tăng liên tục | Consumer service rate thấp hơn arrival rate | Backpressure, admission control hoặc tăng sink capacity |
| Source phát liên tục và không có demand contract | Buffer tăng hoặc producer không được điều tiết | Flow/Reactive Streams |
| State cần phục hồi sau process restart | State hiện chỉ nằm trong heap | Checkpoint/state backend |
| Một host không đủ throughput sau profiling | CPU/partition là bottleneck thực sự | Partitioning và distributed workers |
| Ordering chỉ cần theo key | Global serialization đang hạn chế throughput | Per-key partition và ordered lanes |
| Retry gây duplicate side effect | Sink không idempotent | Idempotency key/transactional sink |

Đổi mô hình khi một dấu hiệu được xác nhận bằng metric hoặc yêu cầu nghiệp vụ. Đừng đổi chỉ vì thấy một queue thỉnh thoảng đầy hoặc một benchmark micro nhanh hơn.

## 10. Những lựa chọn dễ làm thiết kế phức tạp sớm

### 10.1. Chọn framework trước khi định nghĩa contract

Nếu chưa biết source bounded hay unbounded, ordering ra sao và completion nghĩa là gì, rất khó cấu hình đúng framework. Viết contract trước để lựa chọn công nghệ theo yêu cầu.

### 10.2. Dùng async cho mọi node

Một phép biến đổi CPU ngắn không nhất thiết cần CompletableFuture. Tạo future cho từng thao tác nhỏ có thể tăng scheduling và allocation overhead. Giữ node đồng bộ nếu nó nhanh và không block.

### 10.3. Dùng queue vô hạn để “hấp thụ burst”

Queue vô hạn biến overload thành memory growth. Chọn bounded queue và quy định block, reject, spill hoặc drop theo business contract.

### 10.4. Tăng concurrency nhưng bỏ qua ordering

Nhiều worker có thể hoàn thành theo thứ tự khác input. Nếu nghiệp vụ cần thứ tự theo key, partition theo key hoặc dùng ordered merge. Đừng giả định concurrency giữ nguyên thứ tự.

### 10.5. Retry mọi exception

Retry lỗi validation hoặc authorization không giúp phục hồi. Retry lỗi tạm thời có thể gây retry storm. Phân loại lỗi, giới hạn attempt/deadline và dùng idempotency cho side effect.

### 10.6. Đưa distributed runtime vào trước khi đo

Distributed runtime thêm serialization, network, coordination và vận hành. Nếu một process đã đáp ứng SLA, phần phức tạp đó chưa mang lại lợi ích tương xứng.

### 10.7. Benchmark một node rồi kết luận về cả graph

Compute-only benchmark không bao gồm queue, scheduler, serialization, downstream I/O hoặc sink. Đo node để tìm chi phí riêng, rồi chạy integration/end-to-end test để xác nhận tương tác.

## 11. Một lộ trình thiết kế có thể kiểm chứng

| Giai đoạn | Graph/model | Điều cần chứng minh trước khi đi tiếp |
| --- | --- | --- |
| 1. Baseline | Source → validate → transform → sink, tuần tự | Logic đúng, ordering rõ, số đo nền có thể lặp lại |
| 2. Dependency | Thêm một I/O node | Biết I/O duration, timeout và error semantics |
| 3. Concurrency | CompletableFuture hoặc executor bounded | Throughput tăng mà vẫn giữ giới hạn in-flight và ordering yêu cầu |
| 4. Continuous input | Flow/Reactive Streams | Demand, bounded buffer và slow sink hoạt động đúng |
| 5. Stateful processing | State/window theo key | State size, TTL, watermark và recovery có contract |
| 6. Distributed | Partition/checkpoint/worker | Scale hoặc recovery đạt yêu cầu đã đo |

Không phải mọi dự án đều cần đi qua cả sáu giai đoạn. Dừng ở giai đoạn đơn giản nhất đáp ứng yêu cầu.

### 11.1. Lưu lại quyết định kiến trúc

Một decision record ngắn nên ghi:
- Bối cảnh và workload.
- Các lựa chọn đã cân nhắc.
- Contract quan trọng: ordering, completion, delivery, state.
- Mô hình đã chọn và lý do.
- Các phép đo chứng minh lựa chọn.
- Giới hạn đã biết.
- Dấu hiệu sẽ khiến team đánh giá lại.

Decision record giúp team hiểu vì sao graph dùng CompletableFuture ở một boundary nhưng Flow ở boundary khác.

## 12. Bài tập tự luyện

**Bài 1 — Batch nhỏ.**

Một job đọc 200 record từ file, transform CPU nhẹ rồi ghi báo cáo. Chưa có yêu cầu concurrency. Nên bắt đầu bằng mô hình nào?

*Gợi ý:* Pipeline tuần tự. Đo baseline trước; chỉ thêm concurrency nếu một bottleneck cụ thể được xác nhận.

**Bài 2 — I/O độc lập.**

Một request cần gọi ba service độc lập rồi kết hợp kết quả. Mô hình nào phù hợp?

*Gợi ý:* CompletableFuture có thể overlap ba lời gọi và ghép bằng allOf/thenCombine; đặt timeout và giới hạn concurrency ở cấp hệ thống.

**Bài 3 — Stream liên tục.**

Một source có thể phát event cả ngày, đôi lúc im lặng vài phút. Sink xử lý chậm. Cần những semantics nào?

*Gợi ý:* Flow/Reactive Streams, demand, bounded buffer, idle khác completion, cancellation và terminal signal.

**Bài 4 — Scale ngang.**

Một aggregate theo customer key cần giữ state qua nhiều partition và phục hồi sau worker restart. Vì sao CompletableFuture đơn lẻ chưa đủ?

*Gợi ý:* Cần partitioning, durable state/checkpoint, replay và recovery semantics; đánh giá distributed stream runtime.

**Bài 5 — Ordering.**

Sau khi thêm nhiều worker, output không còn theo thứ tự input. Nghiệp vụ chỉ yêu cầu giữ thứ tự trong cùng account. Có thể thiết kế thế nào?

*Gợi ý:* Partition theo account key và xử lý tuần tự trong từng partition; cho phép các partition chạy song song.

**Bài 6 — Backlog.**

Source phát 5.000 item/giây, sink hoàn tất 3.000 item/giây trong thời gian dài. Tăng queue capacity có giải quyết bền vững không?

*Gợi ý:* Không. Backlog vẫn tăng 2.000 item/giây; cần throttle, tăng service capacity hoặc thay đổi admission policy.

**Bài 7 — Benchmark.**

Một transform microbenchmark nhanh gấp đôi sau khi tối ưu, nhưng end-to-end latency không thay đổi. Cần kiểm tra gì?

*Gợi ý:* Transform có nằm trên critical path không; I/O, queueing, scheduling hoặc sink có thể đang chi phối latency.

**Bài 8 — Quyết định công nghệ.**

Team muốn đưa toàn bộ pipeline sang distributed engine dù workload hiện tại chạy tốt trên một process. Cần bằng chứng nào trước quyết định?

*Gợi ý:* Scale requirement, state/checkpoint/recovery, throughput ceiling, availability và chi phí vận hành; đo baseline và so sánh tổng chi phí.

## 13. Checklist trước khi chốt mô hình

**Workload và contract**
1. Source hữu hạn hay liên tục?
2. Arrival rate, burst và payload size đã được ước lượng?
3. CPU, I/O và state cost đã được phân loại?
4. Ordering cần toàn graph hay chỉ theo key?
5. Completion, failure, retry và cancellation có semantics riêng?
6. Delivery guarantee và idempotency có rõ?

**Execution và tài nguyên**
7. Mô hình tuần tự đã được đo làm baseline?
8. CompletableFuture có giới hạn executor và in-flight?
9. Flow có demand và bounded buffer xuyên suốt?
10. Queue capacity tính cả bytes khi payload biến động?
11. Có timeout, rejection và overload policy?
12. Fan-out/fan-in có ordering và completion semantics?

**Kiểm chứng và vận hành**
13. Acceptance criteria có số đo và tải cụ thể?
14. Có histogram latency, throughput và queue metrics?
15. Có test slow sink, failure, retry, replay và shutdown?
16. Distributed runtime có đáp ứng yêu cầu chưa thể giải quyết trong một process?
17. Chi phí vận hành và năng lực debug có được tính đến?
18. Có decision record và điều kiện đánh giá lại?

## Kết luận

Hãy chọn execution model từ workload, contract và số đo. Một graph nhỏ gồm source, vài transformation và sink đủ để xác minh schema, ordering, lỗi và chi phí ban đầu. Giữ xử lý tuần tự nếu nó đáp ứng mục tiêu; dùng CompletableFuture cho dependency bất đồng bộ hữu hạn; dùng Flow/Reactive Streams khi stream liên tục cần demand và backpressure; đánh giá distributed runtime khi partition, state, checkpoint, recovery hoặc scale ngang thực sự cần thiết.

Mở rộng từng bước và giữ acceptance criteria qua mỗi lần thay đổi. Khi queue, latency, in-flight work, error và resource usage đều được đo tại boundary rõ ràng, quyết định mô hình trở nên có thể giải thích, kiểm tra và điều chỉnh theo bằng chứng.
