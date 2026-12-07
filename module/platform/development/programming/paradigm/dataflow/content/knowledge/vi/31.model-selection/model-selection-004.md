# Quan hệ với hướng sự kiện, xử lý phản ứng và truy vấn khai báo

Dataflow, event-driven, reactive và declarative query thường xuất hiện cùng nhau trong một hệ thống, nhưng chúng trả lời những câu hỏi khác nhau. Dataflow mô tả cách dữ liệu và quan hệ phụ thuộc điều khiển việc thực thi. Event-driven mô tả cách một sự kiện kích hoạt hành động hoặc thông báo cho thành phần quan tâm. Reactive mô tả cách hệ thống phản ứng với dữ liệu hoặc thay đổi theo thời gian, thường kết hợp xử lý bất đồng bộ và backpressure. Declarative query mô tả kết quả cần lấy; engine quyết định kế hoạch thực thi để tạo kết quả đó.

Nếu xem chúng như bốn lựa chọn loại trừ nhau, thiết kế dễ bỏ qua điểm giao nhau. Một hệ thống có thể nhận event từ broker, xử lý bằng Reactive Streams, biểu diễn các bước phụ thuộc thành dataflow graph và chạy một truy vấn khai báo ở một stage. Điều quan trọng là chọn mô hình theo vấn đề cần giải quyết, rồi xác định rõ ranh giới giữa các mô hình.

Bài thuộc chương **Lựa chọn mô hình** của module DATAFLOW_PROGRAMMING. Nội dung giải thích khác biệt, quan hệ, điểm mạnh và giới hạn của bốn cách tiếp cận; đưa ra tiêu chí lựa chọn và ví dụ kết hợp bằng Java, Reactive Streams và SQL.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích dataflow qua graph, node, edge và dependency.
2. Phân biệt event-driven architecture với dataflow execution model.
3. Phân biệt reactive programming với Reactive Streams và backpressure.
4. Giải thích declarative query và vai trò của query optimizer.
5. Nhận diện điểm giao nhau giữa bốn mô hình.
6. Chọn mô hình theo trigger, dependency, latency, throughput, state và consistency.
7. Dùng CompletableFuture để biểu diễn các dependency bất đồng bộ.
8. Dùng Flow/SubmissionPublisher để minh họa demand và backpressure.
9. Đọc SQL query như một đặc tả khai báo và liên hệ với physical execution plan.
10. Thiết kế kiến trúc kết hợp event-driven, reactive, dataflow và query processing.
11. Tránh nhầm lẫn rằng event-driven luôn reactive hoặc declarative query luôn chạy phân tán.
12. Đánh giá trade-off về vận hành, kiểm thử, lỗi và khả năng mở rộng.

## 2. Bốn câu hỏi thiết kế khác nhau

| Cách tiếp cận | Câu hỏi chính | Trọng tâm |
| --- | --- | --- |
| Dataflow | Công việc nào phụ thuộc dữ liệu/kết quả nào? | Dependency graph và luồng dữ liệu |
| Event-driven | Điều gì đã xảy ra và thành phần nào cần phản ứng? | Event, producer, consumer, handler |
| Reactive | Làm sao phản ứng liên tục mà vẫn kiểm soát luồng và tài nguyên? | Async propagation, stream, demand, backpressure |
| Declarative query | Cần kết quả nào từ dữ liệu? | Logic truy vấn và tối ưu kế hoạch thực thi |

Đây là các trục thiết kế có thể phối hợp. Dataflow thường nói về cấu trúc thực thi; event-driven nói về nguyên nhân kích hoạt; reactive nói về cách truyền và điều tiết tín hiệu/dữ liệu; declarative query nói về cách người dùng đặc tả phép tính.

~~~mermaid
flowchart TD
    E["Event occurs"] --> R["Reactive ingestion"]
    R --> D["Dataflow graph"]
    D --> Q["Declarative query / operator"]
    Q --> O["Result or side effect"]
    O --> N["Publish next event"]
~~~

Sơ đồ là một ví dụ kiến trúc kết hợp. Không phải pipeline nào cũng cần cả bốn lớp; chọn các lớp theo yêu cầu thực tế.

## 3. Dataflow: thực thi theo quan hệ phụ thuộc

Dataflow biểu diễn phép tính bằng các node và cạnh dữ liệu:
- Node thực hiện transform, aggregate, join hoặc side effect.
- Edge mang dữ liệu hoặc kết quả từ node này sang node khác.
- Dependency xác định node nào cần input từ node nào.
- Scheduler chọn task có đủ input hoặc đủ điều kiện để chạy.
- Runtime quản lý parallelism, buffering, state, failure và recovery theo mô hình của engine.

~~~mermaid
flowchart LR
    A["Read customer"] --> C["Build quote"]
    B["Read cart"] --> C
    C --> D["Calculate price"]
    E["Read promotion"] --> D
    D --> F["Persist quote"]
~~~

Read customer, read cart và read promotion có thể chạy độc lập. Build quote cần customer và cart. Calculate price cần quote và promotion. Persist quote chỉ chạy khi giá đã được tính.

### 3.1. Dependency quyết định khả năng song song

Các node không phụ thuộc nhau có thể chạy đồng thời nếu runtime và tài nguyên cho phép. Khi một node cần kết quả từ nhiều upstream node, nó phải đợi đủ input theo semantics của phép kết hợp.

Dataflow giúp nhìn rõ:
- Phần nào có thể chạy song song.
- Phần nào là fan-out hoặc fan-in.
- Điểm nào có thể trở thành bottleneck.
- Dữ liệu nào phải được buffer hoặc shuffle.
- Failure ở node nào ảnh hưởng downstream.

### 3.2. Dataflow không tự định nghĩa trigger nghiệp vụ

Một graph có thể chạy theo batch, theo micro-batch, theo stream liên tục hoặc theo request. Graph chỉ mô tả dependency và xử lý dữ liệu; trigger khởi động graph hoặc đưa input mới vào có thể đến từ scheduler, event broker, API hoặc timer.

## 4. Event-driven: sự kiện kích hoạt hành động

Event-driven architecture tổ chức hệ thống quanh sự kiện biểu thị điều đã xảy ra, chẳng hạn:
- OrderCreated.
- PaymentAuthorized.
- DeviceTemperatureChanged.
- CustomerRegistered.
- InventoryReserved.

Producer phát event; broker hoặc event bus chuyển event; consumer đăng ký hoặc định tuyến tới handler phù hợp.

~~~mermaid
flowchart LR
    P["Order service"] --> B["Event broker"]
    B --> I["Inventory handler"]
    B --> M["Email handler"]
    B --> A["Analytics handler"]
    I --> E["Inventory service"]
    M --> S["Notification service"]
    A --> D["Analytics pipeline"]
~~~

### 4.1. Event và command

Event mô tả điều đã xảy ra, thường ở dạng quá khứ: OrderCreated. Command yêu cầu một hành động: ReserveInventory. Phân biệt hai loại giúp tránh việc consumer hiểu một thông báo sự kiện như mệnh lệnh bắt buộc phải thực hiện.

Event thường bất biến sau khi công bố; schema cần có versioning và compatibility policy.

### 4.2. Event-driven không tự bảo đảm bất đồng bộ hoặc song song

Một handler có thể xử lý event tuần tự trong một thread. Một event bus có thể gọi handler đồng bộ. Một consumer có thể xử lý nhiều event song song. Những lựa chọn đó là chi tiết triển khai.

Event-driven cũng không tự cung cấp backpressure. Nếu producer phát nhanh hơn consumer, broker backlog có thể tăng. Cần giới hạn admission, flow control, consumer concurrency hoặc cơ chế broker tương ứng.

### 4.3. Khi event-driven phù hợp

- Nhiều bounded context cần phản ứng với cùng một sự kiện.
- Thành phần cần tách rời về thời gian triển khai và vận hành.
- Tác vụ bắt đầu khi có thay đổi nghiệp vụ.
- Cần fan-out event tới nhiều consumer độc lập.
- Muốn lưu event để replay hoặc audit theo contract.

## 5. Reactive: phản ứng với thay đổi và điều tiết luồng

Reactive programming là cách tổ chức logic phản ứng khi dữ liệu, sự kiện hoặc trạng thái thay đổi. Reactive Streams là một chuẩn giao tiếp bất đồng bộ giữa publisher và subscriber, có cơ chế demand để subscriber điều tiết số phần tử muốn nhận.

Các khái niệm cần phân biệt:
- Publisher phát dữ liệu.
- Subscriber nhận và xử lý dữ liệu.
- Subscription quản lý request/cancel.
- Demand cho biết subscriber yêu cầu bao nhiêu phần tử.
- Backpressure ngăn upstream áp đảo downstream theo protocol được hỗ trợ.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    S->>P: request(2)
    P-->>S: onNext(item 1)
    P-->>S: onNext(item 2)
    Note over P: Demand reaches zero
    S->>P: request(1)
    P-->>S: onNext(item 3)
    S->>P: cancel()
~~~

### 5.1. Backpressure khác với bounded queue blocking

Bounded BlockingQueue có thể chặn producer thread tại thao tác put. Reactive Streams truyền demand qua Subscription để publisher biết subscriber sẵn sàng nhận bao nhiêu item.

Cả hai đều giúp điều tiết luồng, nhưng cơ chế và hệ quả khác nhau:
- Blocking có thể chiếm thread trong lúc chờ.
- Reactive demand thường cho phép xử lý bất đồng bộ mà không cần block producer thread.
- Queue capacity giới hạn số item đang buffer tại một boundary.
- Demand giới hạn số item publisher được phép phát theo subscription.

Một hệ thống reactive vẫn có thể cần bounded buffer nội bộ. Backpressure không tự giới hạn mọi queue trong toàn bộ ứng dụng nếu operator hoặc adapter có buffer riêng.

### 5.2. Reactive không đồng nghĩa event-driven

Một UI có thể reactive với state thay đổi mà không dùng message broker. Một stream dữ liệu từ file có thể được xử lý reactive mà không có event nghiệp vụ. Ngược lại, event-driven consumer có thể xử lý từng event bằng code đồng bộ.

### 5.3. Reactive không tự quyết định phép tính

Reactive Streams quy định cách trao đổi item và demand. Nó không tự nói rằng cần join customer với order theo business rule nào. Phép tính nằm trong operator hoặc business logic của ứng dụng.

## 6. Declarative query: mô tả kết quả cần có

Trong mô hình khai báo, người viết nêu điều kiện và kết quả mong muốn, còn query engine quyết định cách thực thi.

Ví dụ:

~~~sql
SELECT
    customer_id,
    COUNT(*) AS order_count,
    SUM(amount) AS total_amount
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

Truy vấn mô tả:
- Chọn các order đã thanh toán.
- Gom theo customer_id.
- Tính số lượng và tổng amount.

Người viết không chỉ định cụ thể phải scan file nào trước, dùng hash aggregation hay sort aggregation, chạy bao nhiêu task hoặc shuffle ra sao. Optimizer dùng schema, statistics, partition metadata và cost model để chọn physical plan.

### 6.1. Logical plan và physical plan

Logical plan mô tả phép tính ở mức quan hệ:
1. Scan orders.
2. Filter status = PAID.
3. Group by customer_id.
4. Aggregate count và sum.

Physical plan mô tả cách engine thực hiện:
- Đọc partition/file.
- Đẩy filter xuống source nếu có thể.
- Partial aggregate ở worker.
- Exchange/shuffle theo customer_id.
- Final aggregate.
- Trả kết quả.

~~~mermaid
flowchart TD
    S["Scan orders"] --> F["Filter: status = PAID"]
    F --> P["Partial aggregate by customer"]
    P --> X["Exchange / shuffle by customer_id"]
    X --> A["Final aggregate"]
    A --> R["Result"]
~~~

Đây là một physical plan điển hình, không phải kế hoạch bắt buộc cho mọi SQL engine.

### 6.2. Declarative không có nghĩa runtime tự tối ưu hoàn hảo

Optimizer phụ thuộc statistics, cost model, connector pushdown và cấu hình. Statistics sai hoặc dữ liệu skew có thể khiến kế hoạch kém hiệu quả. Người vận hành vẫn cần đọc EXPLAIN, theo dõi shuffle, scan bytes, spill và task duration.

### 6.3. Declarative query không chỉ là SQL

Một số API DataFrame, relational DSL, rule engine hoặc workflow specification cũng có tính khai báo. Mức độ khai báo tùy API: nếu người dùng kiểm soát thứ tự thực thi chi tiết, API có thể mang tính imperative nhiều hơn.

## 7. So sánh bốn mô hình

| Tiêu chí | Dataflow | Event-driven | Reactive | Declarative query |
| --- | --- | --- | --- | --- |
| Đơn vị tổ chức | Node và dependency | Event và handler | Publisher/subscriber, signal | Relation, expression, query |
| Cách kích hoạt | Input/dependency sẵn sàng hoặc scheduler | Event xuất hiện | Item/change/demand | Query được submit hoặc evaluate |
| Trọng tâm | Thứ tự phụ thuộc và graph execution | Tách rời producer/consumer | Async propagation và flow control | Đặc tả kết quả |
| Parallelism | Theo dependency và partition | Theo consumer/handler | Theo scheduler/operator | Do optimizer/runtime chọn |
| Backpressure | Theo runtime, buffer hoặc edge | Cần broker/admission policy | Là phần quan trọng của Reactive Streams | Không phải thuộc tính của ngôn ngữ query |
| State | Operator/task state | Event store/consumer state | Stream/operator state | Table/materialized view/query state |
| Ví dụ | DAG xử lý dữ liệu | OrderCreated handler | Flow Publisher/Subscriber | SQL GROUP BY |
| Rủi ro chính | Dependency bottleneck, shuffle, skew | Event ordering, duplicate, coupling qua schema | Buffering, demand, cancellation | Plan kém, scan/shuffle lớn |

Không có mô hình nào thắng trên mọi tiêu chí. Lựa chọn phụ thuộc vào câu hỏi chính của hệ thống.

## 8. Các mô hình có thể kết hợp

Một pipeline thực tế có thể kết hợp các mô hình theo từng boundary:

1. Event-driven nhận OrderCreated từ broker.
2. Reactive adapter điều tiết tốc độ đọc và xử lý.
3. Dataflow graph parse, validate, enrich và aggregate.
4. Declarative query tính doanh thu theo cửa hàng.
5. Sink ghi kết quả hoặc phát event tiếp theo.

~~~mermaid
flowchart LR
    E["OrderCreated event"] --> B["Broker"]
    B --> R["Reactive consumer"]
    R --> D["Dataflow transforms"]
    D --> Q["Declarative aggregate"]
    Q --> S["Database / warehouse"]
    S --> N["Publish result event"]
~~~

Trong thiết kế này:
- Event-driven quyết định khi nào công việc bắt đầu và ai nhận event.
- Reactive quyết định cách luồng dữ liệu được cấp phát và điều tiết.
- Dataflow quyết định các transform phụ thuộc nhau ra sao.
- Declarative query mô tả phép tổng hợp cần thực hiện.

Cần tránh chồng lấn trách nhiệm. Ví dụ không nên có hai tầng retry độc lập cùng retry một side effect mà không có idempotency contract.

## 9. Một bài toán, bốn cách nhìn

Xét yêu cầu: khi có OrderCreated, tính tổng doanh thu theo cửa hàng trong mỗi phút và phát cảnh báo nếu vượt ngưỡng.

### 9.1. Góc nhìn event-driven

- Order service phát OrderCreated.
- Analytics consumer nhận event.
- Alert service nhận RevenueThresholdExceeded.
- Các service giao tiếp qua event schema.

Câu hỏi chính: ai cần biết sự kiện nào đã xảy ra?

### 9.2. Góc nhìn reactive

- Consumer yêu cầu broker cấp một lượng event phù hợp.
- Operator xử lý stream liên tục.
- Sink hoặc alert stage chậm có thể giảm demand.
- Cancellation dừng subscription và giải phóng resource.

Câu hỏi chính: luồng dữ liệu được truyền và điều tiết thế nào?

### 9.3. Góc nhìn dataflow

- Parse và validate event.
- Extract storeId, eventTime và amount.
- Assign event-time window.
- Aggregate theo storeId/window.
- Compare threshold.
- Emit alert.

Câu hỏi chính: transform nào phụ thuộc kết quả nào và phần nào chạy song song?

### 9.4. Góc nhìn declarative query

Có thể mô tả aggregate theo window bằng SQL nếu engine hỗ trợ event-time window syntax:

~~~sql
SELECT
    store_id,
    TUMBLE_START(event_time, INTERVAL '1' MINUTE) AS window_start,
    SUM(amount) AS revenue
FROM orders
GROUP BY
    store_id,
    TUMBLE(event_time, INTERVAL '1' MINUTE);
~~~

Cú pháp window function khác nhau giữa các engine; đây là ví dụ kiểu SQL streaming, cần điều chỉnh theo dialect.

Câu hỏi chính: kết quả aggregate cần có là gì?

## 10. Khi nào ưu tiên event-driven?

Chọn event-driven khi hệ thống cần phản ứng với thay đổi nghiệp vụ và nhiều thành phần cần được tách rời.

Phù hợp:
- Order lifecycle.
- Notification.
- Audit event.
- Domain integration.
- Workflow giữa nhiều service.
- Fan-out tới nhiều consumer.

Cần thiết kế thêm:
- Event schema/versioning.
- Ordering scope.
- Delivery guarantee.
- Duplicate handling.
- Retry và DLQ.
- Event retention/replay.
- Consumer idempotency.

Không chọn event-driven chỉ vì muốn dùng broker. Nếu một request cần kết quả đồng bộ ngay, gọi service trực tiếp có thể đơn giản hơn; event có thể dùng cho side effect hoặc thông báo sau đó.

## 11. Khi nào ưu tiên reactive?

Chọn reactive khi dữ liệu đến liên tục hoặc downstream có tốc độ thay đổi, và cần điều tiết luồng mà không block nhiều thread.

Phù hợp:
- Streaming API.
- Gateway nhiều request đồng thời.
- UI hoặc state stream.
- Pipeline có stage async I/O.
- Nhiều producer/consumer với demand thay đổi.
- Kết hợp network stream và processing operator.

Cần thiết kế thêm:
- Buffer policy.
- Demand propagation.
- Cancellation.
- Error signal và retry.
- Scheduler/executor.
- Context propagation.
- Resource lifecycle.

Không chọn reactive chỉ vì muốn nhanh hơn. Reactive không làm một thuật toán CPU-bound tự nhiên nhanh hơn; parallelism, allocation, scheduler overhead và blocking call vẫn cần đo.

## 12. Khi nào ưu tiên dataflow?

Chọn dataflow khi bài toán có nhiều transform phụ thuộc nhau, có thể chạy song song hoặc cần quan sát execution graph.

Phù hợp:
- ETL/ELT.
- Stream processing.
- DAG tính toán.
- Fan-out/fan-in bất đồng bộ.
- Graph xử lý ảnh, telemetry hoặc feature pipeline.
- Job có nhiều stage, partition và aggregation.

Cần thiết kế thêm:
- Dependency graph.
- Partitioning và shuffle.
- Scheduling.
- Buffer/backpressure.
- State/checkpoint.
- Failure/recovery.
- Observability theo stage.

Nếu workflow chỉ có vài bước tuần tự và ít dữ liệu, một hàm imperative có thể dễ hiểu và ít overhead hơn graph engine.

## 13. Khi nào ưu tiên declarative query?

Chọn declarative query khi yêu cầu chủ yếu là lọc, join, aggregate, sort hoặc phân tích dữ liệu quan hệ.

Phù hợp:
- Analytics và reporting.
- Data warehouse.
- Batch transformation.
- Materialized view.
- Ad-hoc query.
- Relational processing có optimizer.

Cần thiết kế thêm:
- Schema và type.
- Statistics.
- Partitioning.
- Indexing hoặc clustering.
- Query plan.
- Transaction/isolation.
- Data freshness và update semantics.

Nếu logic có side effect phức tạp, gọi API theo từng record hoặc điều khiển thiết bị, SQL query thuần không phải abstraction phù hợp cho toàn bộ workflow. Có thể dùng query cho phần tính toán quan hệ rồi chuyển kết quả sang handler.

## 14. Bảng lựa chọn theo yêu cầu

| Yêu cầu nổi bật | Mô hình nên cân nhắc đầu tiên | Lý do |
| --- | --- | --- |
| Một thay đổi nghiệp vụ kích hoạt nhiều service | Event-driven | Event fan-out và loose coupling |
| Stream liên tục, tốc độ consumer thay đổi | Reactive | Demand và backpressure |
| Nhiều phép tính có dependency rõ | Dataflow | Graph và scheduling |
| Lọc/join/group/aggregate dữ liệu quan hệ | Declarative query | Optimizer chọn physical plan |
| ETL nhận event từ broker | Event-driven + dataflow | Event trigger và graph processing |
| API streaming với downstream chậm | Reactive + dataflow | Flow control và transform graph |
| Analytics trên dữ liệu sự kiện | Declarative query + dataflow | Query semantics và distributed execution |
| Microservice phát event rồi cập nhật warehouse | Event-driven + reactive/dataflow/query | Tách domain integration khỏi analytics |

Bảng chỉ là điểm khởi đầu. Một workload có thể cần nhiều mô hình ở các boundary khác nhau.

## 15. Java: biểu diễn dependency bằng CompletableFuture

CompletableFuture giúp biểu diễn một graph bất đồng bộ trong một process. Hai tác vụ độc lập có thể chạy đồng thời; tác vụ tổng hợp đợi kết quả của cả hai.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

record Customer(String id) {}
record Cart(int itemCount) {}
record Quote(String customerId, int itemCount, long amount) {}

final class QuoteService {
    private final Executor ioExecutor;

    QuoteService(Executor ioExecutor) {
        this.ioExecutor = ioExecutor;
    }

    CompletableFuture<Customer> loadCustomer(String customerId) {
        return CompletableFuture.supplyAsync(
            () -> new Customer(customerId),
            ioExecutor
        );
    }

    CompletableFuture<Cart> loadCart(String customerId) {
        return CompletableFuture.supplyAsync(
            () -> new Cart(3),
            ioExecutor
        );
    }

    CompletableFuture<Quote> createQuote(String customerId) {
        CompletableFuture<Customer> customer =
            loadCustomer(customerId);

        CompletableFuture<Cart> cart =
            loadCart(customerId);

        return customer.thenCombine(
            cart,
            (c, cartData) -> new Quote(
                c.id(),
                cartData.itemCount(),
                cartData.itemCount() * 100L
            )
        );
    }
}
~~~

Customer và cart được tải độc lập. thenCombine thể hiện fan-in: bước tạo Quote phụ thuộc vào cả hai kết quả.

Đây là dataflow graph ở phạm vi ứng dụng. Nó chưa phải một distributed dataflow engine: không tự cung cấp partitioning, durable checkpoint, replay, backpressure toàn pipeline hoặc quản lý state phân tán.

### 15.1. Khi dùng CompletableFuture

Phù hợp với:
- Một request cần gọi nhiều service độc lập.
- Fan-out/fan-in có số nhánh hữu hạn.
- Async I/O trong một JVM.
- Composition của các bước có kết quả rõ ràng.

Cần chú ý:
- Dùng executor phù hợp; tránh blocking trên common pool.
- Xử lý exception và timeout.
- Cancellation không nhất thiết hủy được I/O đã gửi.
- Không tạo quá nhiều future cho nguồn dữ liệu không giới hạn.
- Quản lý executor lifecycle.

## 16. Java Flow: demand và backpressure

Java Flow API cung cấp các interface tương ứng Reactive Streams: Publisher, Subscriber, Subscription và Processor. SubmissionPublisher là một implementation tiện dụng trong JDK.

Ví dụ subscriber yêu cầu một item mỗi lần:

~~~java
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

final class FlowExample {
    public static void main(String[] args) throws InterruptedException {
        CountDownLatch completed = new CountDownLatch(1);

        try (SubmissionPublisher<String> publisher =
                 new SubmissionPublisher<>()) {

            publisher.subscribe(new Flow.Subscriber<>() {
                private Flow.Subscription subscription;

                @Override
                public void onSubscribe(Flow.Subscription value) {
                    subscription = value;
                    subscription.request(1);
                }

                @Override
                public void onNext(String item) {
                    try {
                        System.out.println("received: " + item);
                    } finally {
                        subscription.request(1);
                    }
                }

                @Override
                public void onError(Throwable error) {
                    error.printStackTrace();
                    completed.countDown();
                }

                @Override
                public void onComplete() {
                    completed.countDown();
                }
            });

            publisher.submit("event-1");
            publisher.submit("event-2");
            publisher.submit("event-3");
            publisher.close();

            if (!completed.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Subscriber did not complete in time"
                );
            }
        }
    }
}
~~~

Subscriber ban đầu yêu cầu một item. Sau khi xử lý mỗi item, nó request thêm một item. Đây là cách thể hiện demand theo từng bước.

SubmissionPublisher có buffer nội bộ và hành vi submit phụ thuộc buffer/demand. Nó không đồng nghĩa mọi publisher trong mọi thư viện có cùng chính sách. Trong production cần cấu hình executor, capacity, drop/offer policy và xử lý cancellation/error phù hợp.

## 17. SQL: declarative query và physical execution

SQL cho phép đặc tả kết quả mà không buộc người viết điều khiển từng task. Ví dụ:

~~~sql
SELECT
    store_id,
    COUNT(*) AS order_count,
    SUM(amount) AS revenue
FROM orders
WHERE order_status = 'PAID'
GROUP BY store_id;
~~~

Để hiểu cách engine thực thi, dùng EXPLAIN hoặc công cụ tương đương của hệ quản trị. Kế hoạch có thể gồm scan, filter pushdown, partial aggregate, exchange/shuffle và final aggregate.

Không giả định optimizer luôn chọn kế hoạch tốt nhất. Hãy kiểm tra:
- Scan bytes và số partition.
- Filter pushdown.
- Join strategy.
- Shuffle read/write.
- Spill.
- Cardinality estimate.
- Skew và task duration.

Declarative query tập trung vào semantics kết quả; execution plan cho biết engine biến semantics thành các bước vật lý nào.

## 18. Kết hợp các mô hình trong một hệ thống

Ví dụ nền tảng phân tích clickstream:

1. Web service phát ClickEvent.
2. Broker lưu và phân phối event.
3. Reactive consumer lấy event theo demand.
4. Dataflow graph parse, validate, enrich và window.
5. Declarative query hoặc relational operator tổng hợp theo campaign.
6. Sink lưu aggregate.
7. Khi phát hiện campaign vượt ngưỡng, hệ thống phát AlertTriggered.

Mỗi lớp có contract riêng:
- Event schema và delivery guarantee.
- Reactive demand và cancellation.
- Dataflow dependency, state và recovery.
- Query semantics, watermark/window và update.
- Sink idempotency và transaction.

Không để một guarantee của lớp này bị suy rộng sang lớp khác. Ví dụ backpressure trong subscriber không bảo đảm broker không tích lũy backlog; exactly-once state trong dataflow không bảo đảm API alert chỉ nhận một request.

## 19. Những điểm giao nhau và ranh giới

| Cặp mô hình | Điểm giao nhau | Ranh giới cần nhớ |
| --- | --- | --- |
| Dataflow + event-driven | Event có thể tạo input cho graph | Event là trigger/message; graph là dependency |
| Dataflow + reactive | Stream edge có thể mang dataflow | Reactive protocol điều tiết item; graph xác định transform |
| Dataflow + declarative | Query optimizer tạo physical DAG | Query là đặc tả; DAG là kế hoạch thực thi |
| Event-driven + reactive | Consumer xử lý event bằng stream operator | Event không tự có demand/backpressure |
| Event-driven + declarative | Event kích hoạt query hoặc cập nhật view | Event không thay thế query semantics |
| Reactive + declarative | Query result có thể phát thành stream | Query mô tả kết quả; reactive protocol truyền kết quả |

### 19.1. Dataflow graph có thể được sinh từ query

Một optimizer có thể biến logical query thành physical operator graph. Khi đó declarative query và dataflow không cạnh tranh: query là đầu vào cấp cao, graph là cách thực thi.

### 19.2. Event có thể đi qua reactive stream

Một broker consumer có thể chuyển event thành Publisher để operator xử lý. Event-driven mô tả nguồn kích hoạt và ranh giới dịch vụ; reactive mô tả flow control bên trong consumer.

### 19.3. Reactive operator có thể chạy trên dataflow runtime

Một engine streaming có thể biểu diễn source, map, keyBy, window và sink thành graph. Reactive Streams có thể là API boundary hoặc protocol giữa các operator, nhưng không phải mọi dataflow engine đều tuân theo Flow API.

## 20. Các lỗi lựa chọn mô hình thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Gọi mọi hệ thống có broker là reactive | Bỏ qua demand và backpressure | Kiểm tra flow control thực tế |
| Cho rằng event-driven luôn bất đồng bộ | Có thể vẫn block trong handler | Đo execution và thiết kế executor |
| Dùng reactive cho CPU-bound mà không đo | Scheduler overhead tăng nhưng throughput không cải thiện | Profile và chọn parallelism phù hợp |
| Dùng CompletableFuture cho stream vô hạn | Tạo quá nhiều future và backlog | Dùng stream protocol có demand |
| Dùng SQL cho side effect tùy ý | Khó quản lý retry và transaction | Tách query khỏi command/handler |
| Viết imperative toàn bộ analytics | Bỏ lỡ optimizer và relational plan | Dùng query/DataFrame khi phù hợp |
| Coi dataflow graph là guarantee exactly-once | External side effect vẫn có thể lặp | Xác định transaction/idempotency boundary |
| Cho rằng backpressure chặn mọi buffer | Adapter hoặc broker vẫn có thể tích lũy | Đo từng buffer boundary |
| Dùng một mô hình cho mọi lớp | Contract bị trộn lẫn | Chọn abstraction theo từng boundary |
| Tối ưu graph trước khi xác định semantics | Có thể thay đổi ordering hoặc kết quả | Chốt correctness trước rồi benchmark |

## 21. Quy trình chọn mô hình

Khi bắt đầu thiết kế, hãy đi theo các bước:

1. Xác định trigger: request, event, timer, query hay stream liên tục.
2. Xác định output: response đồng bộ, event, stream, bảng hay side effect.
3. Liệt kê dependency giữa các phép tính.
4. Xác định dữ liệu có cần xử lý theo key, partition, window hoặc thứ tự không.
5. Đánh giá tốc độ producer và consumer; cần demand/backpressure ở đâu?
6. Xác định query có tính quan hệ và có thể giao cho optimizer không.
7. Xác định state, checkpoint, retry và external effect.
8. Chọn abstraction cho từng boundary, không nhất thiết chỉ chọn một mô hình.
9. Viết contract về ordering, delivery, cancellation, error và consistency.
10. Đo latency, throughput, memory, shuffle, queue và vận hành sau khi triển khai.

~~~mermaid
flowchart TD
    A["Define workload and output"] --> B{"Triggered by business event?"}
    B -->|Yes| C["Consider event-driven boundary"]
    B -->|No| D["Choose request, schedule or stream trigger"]
    C --> E{"Continuous flow with variable demand?"}
    D --> E
    E -->|Yes| F["Consider reactive flow control"]
    E -->|No| G["Use suitable synchronous or batch flow"]
    F --> H{"Many data dependencies / stages?"}
    G --> H
    H -->|Yes| I["Model as dataflow graph"]
    H -->|No| J["Keep simpler orchestration"]
    I --> K{"Relational filter/join/aggregate?"}
    J --> K
    K -->|Yes| L["Use declarative query for that part"]
    K -->|No| M["Use explicit operator logic"]
~~~

## 22. Bài tập thực hành

Một nền tảng bán lẻ cần xử lý OrderCreated, cập nhật inventory, tính doanh thu theo cửa hàng và gửi cảnh báo khi doanh thu một phút vượt ngưỡng.

Hệ thống có:
- Broker phát OrderCreated.
- Inventory service xử lý reserve/release.
- Analytics xử lý hàng triệu event mỗi giờ.
- Dashboard truy vấn aggregate theo store và window.
- Alert service gửi notification.
- Downstream có tốc độ xử lý thay đổi.

Yêu cầu:

1. Chọn mô hình cho boundary giữa Order service và Inventory service.
2. Giải thích vì sao event-driven phù hợp hoặc không phù hợp cho inventory command.
3. Chọn cách điều tiết event từ broker vào analytics consumer.
4. Vẽ dataflow graph cho parse, validate, enrich, window và aggregate.
5. Xác định phép tính nào có thể chạy song song.
6. Viết SQL hoặc relational query cho doanh thu theo store/window.
7. Giải thích query optimizer có thể tạo physical plan như thế nào.
8. Xác định nơi cần backpressure và nơi cần bounded queue.
9. Định nghĩa delivery, processing và external effect guarantee.
10. Thiết kế idempotency cho inventory update và alert request.
11. Xác định semantics cho late event và update window result.
12. Đề xuất metric để quan sát broker lag, demand, queue, stage latency và query shuffle.
13. Giải thích khi nào CompletableFuture phù hợp hơn stream engine.
14. Vẽ kiến trúc kết hợp các mô hình và ghi rõ contract của từng boundary.

### Gợi ý đối chiếu

- OrderCreated là event; ReserveInventory là command nếu yêu cầu consumer thực hiện hành động.
- Inventory update thường cần idempotency key hoặc transaction theo order/line identity.
- Reactive consumer có thể điều tiết số event đang nhận; broker lag vẫn cần được quan sát riêng.
- Dataflow graph mô tả các bước xử lý analytics và dependency giữa chúng.
- SQL/DataFrame phù hợp với aggregate quan hệ theo store và window nếu engine hỗ trợ event-time semantics.
- Late event có thể tạo pane/update mới; sink phải hỗ trợ upsert hoặc revision.
- Alert API cần idempotency vì retry có thể gửi notification lặp.
- CompletableFuture phù hợp với fan-out/fan-in hữu hạn trong một request; stream engine phù hợp với luồng liên tục lớn và state/window.
- Kiến trúc lai phải chỉ rõ nơi event được phát, nơi demand được kiểm soát, graph được thực thi và query được tối ưu.

## 23. Ghi nhớ

- Dataflow mô tả graph và quan hệ phụ thuộc giữa các phép tính.
- Event-driven mô tả sự kiện kích hoạt hành động và giao tiếp giữa các thành phần.
- Reactive mô tả cách phản ứng với thay đổi và điều tiết luồng; Reactive Streams có demand/backpressure.
- Declarative query mô tả kết quả cần có; optimizer chọn physical plan.
- Event-driven không tự bảo đảm async, parallelism hoặc backpressure.
- Reactive không tự xác định business computation và không làm CPU-bound algorithm nhanh hơn.
- Dataflow graph có thể được sinh từ query plan hoặc nhận event làm input.
- SQL/query có thể là một operator trong dataflow pipeline.
- Một hệ thống có thể kết hợp cả bốn mô hình ở những boundary khác nhau.
- Chọn theo trigger, dependency, data shape, latency, throughput, state, consistency và khả năng vận hành.
- Viết rõ contract về ordering, retry, cancellation, backpressure và external effect trước khi tối ưu.
- Dùng mô hình đơn giản nhất đáp ứng yêu cầu; chỉ thêm abstraction khi nó giải quyết một vấn đề cụ thể.

Dataflow, event-driven, reactive và declarative query bổ sung cho nhau khi được đặt đúng ranh giới. Hãy bắt đầu từ trigger và kết quả cần đạt, xác định dependency và luồng dữ liệu, rồi chọn cơ chế truyền, điều tiết và đặc tả phép tính cho từng phần. Cách này giúp hệ thống giữ được semantics rõ ràng mà vẫn tận dụng được khả năng song song, streaming và tối ưu truy vấn.
