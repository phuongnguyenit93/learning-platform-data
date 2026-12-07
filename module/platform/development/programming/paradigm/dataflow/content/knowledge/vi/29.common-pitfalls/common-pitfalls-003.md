# Đồng nhất dataflow với reactive, hướng sự kiện hoặc hướng dữ liệu

> **Ý chính:** Dataflow, reactive programming, event-driven architecture và data-oriented design có thể xuất hiện cùng nhau, nhưng chúng mô tả những khía cạnh khác nhau. Dataflow tập trung vào quan hệ phụ thuộc giữa các phép tính qua dữ liệu; reactive tập trung vào phản ứng với thay đổi và lan truyền tín hiệu; event-driven tập trung vào event kích hoạt handler; data-oriented tập trung vào cách biểu diễn, bố trí và biến đổi dữ liệu. Reactive Streams còn là một đặc tả giao tiếp có demand và backpressure, không phải tên khác của toàn bộ mô hình dataflow. Hiểu nhầm các khái niệm này dễ dẫn đến thiết kế graph không rõ dependency, dùng queue thay cho backpressure, hoặc chọn sai abstraction cho bài toán.

Bài học thuộc chương **Lỗi thường gặp** của module **DATAFLOW_PROGRAMMING**. Module nghiên cứu mô hình lập trình dataflow, nơi tác vụ thực thi theo luồng dữ liệu và quan hệ phụ thuộc được biểu diễn bằng đồ thị; đồng thời học pipeline, ghép luồng, lập lịch, backpressure, xử lý phân tán và cách hiện thực bằng CompletableFuture hoặc Reactive Streams. Bài này làm rõ ranh giới khái niệm để lựa chọn đúng mô hình, sau đó chỉ ra cách phối hợp chúng trong một hệ thống.

## 1. Ngộ nhận: cứ xử lý dữ liệu bất đồng bộ là dataflow

Một chương trình có thể bất đồng bộ mà không biểu diễn dependency graph. Một hệ thống có thể nhận event và gọi handler mà không có dataflow scheduler. Một pipeline có thể xử lý theo luồng nhưng không dùng Reactive Streams.

Điểm nhận diện dataflow là quan hệ phụ thuộc được biểu diễn qua dữ liệu: một phép tính chỉ có thể tạo kết quả khi những đầu vào cần thiết đã sẵn sàng. Runtime hoặc scheduler có thể dùng graph đó để xác định công việc nào đủ điều kiện chạy.

~~~mermaid
flowchart LR
    A["Load customer"] --> C["Build invoice"]
    B["Load orders"] --> C
    C --> D["Persist invoice"]
    C --> E["Send notification"]
~~~

Trong graph trên, Build invoice phụ thuộc cả Load customer và Load orders. Persist invoice và Send notification cùng phụ thuộc kết quả Build invoice, nhưng có thể chạy độc lập sau khi kết quả đó sẵn sàng.

Một chương trình dùng callback hoặc thread pool chưa chắc có graph dependency rõ ràng. Ngược lại, dataflow có thể được thực thi đồng bộ, theo batch, theo stream, push hoặc pull. Tính bất đồng bộ là một lựa chọn thực thi, không phải định nghĩa của dataflow.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích dataflow bằng dependency graph và dữ liệu giữa các node.
2. Phân biệt dataflow với reactive programming và Reactive Streams.
3. Phân biệt dataflow với event-driven architecture.
4. Phân biệt dataflow với data-oriented design và data-driven behavior.
5. Nhận diện phần giao nhau giữa các mô hình.
6. Chọn abstraction phù hợp cho dependency, event, stream và layout dữ liệu.
7. Tránh dùng queue, callback hoặc message broker như bằng chứng duy nhất rằng hệ thống là dataflow.
8. Kết hợp các mô hình mà vẫn giữ rõ semantics và ownership.

## 2. Bốn khái niệm trả lời bốn câu hỏi khác nhau

| Khái niệm | Câu hỏi chính | Abstraction trung tâm |
| --- | --- | --- |
| **Dataflow programming** | Công việc phụ thuộc dữ liệu nào và khi nào đủ đầu vào để chạy? | Graph gồm node tính toán và edge dữ liệu |
| **Reactive programming** | Hệ thống phản ứng và lan truyền thay đổi như thế nào? | Signal, observable, stream và operator |
| **Event-driven architecture** | Event nào kích hoạt thành phần nào? | Event, producer, broker và handler |
| **Data-oriented design** | Dữ liệu nên được biểu diễn và bố trí thế nào để xử lý hiệu quả? | Schema, layout, batch và transformation |

Các khái niệm không loại trừ nhau. Một hệ thống event-driven có thể xử lý event bằng reactive stream; các operator trong stream có thể được lập lịch như dataflow graph; từng operator có thể dùng data-oriented layout để cải thiện cache locality.

Sai lầm nằm ở việc coi một đặc điểm chung như bất đồng bộ, message, stream hoặc xử lý dữ liệu là đủ để đồng nhất toàn bộ mô hình.

## 3. Dataflow: dependency giữa phép tính được biểu diễn qua dữ liệu

Trong dataflow programming, node biểu diễn phép tính hoặc tác vụ, còn edge biểu diễn dữ liệu đầu ra được dùng làm đầu vào của tác vụ khác.

Một node có thể chạy khi:
- Tất cả input bắt buộc đã sẵn sàng.
- Điều kiện thực thi của node được đáp ứng.
- Tài nguyên và giới hạn concurrency cho phép.
- Runtime xác định node đủ điều kiện theo semantics của graph.

Dataflow graph thường có các đặc điểm:
- Dependency rõ ràng giữa producer và consumer.
- Một kết quả có thể cấp dữ liệu cho nhiều node downstream.
- Các nhánh độc lập có thể chạy song song.
- Runtime có thể lập lịch dựa trên readiness và capacity.
- Graph có thể tĩnh hoặc được mở rộng động tùy hệ thống.

~~~mermaid
flowchart TD
    S["Source"] --> P["Parse"]
    P --> V["Validate"]
    V --> N["Normalize"]
    N --> A["Aggregate"]
    N --> E["Enrich"]
    A --> J["Join results"]
    E --> J
    J --> K["Sink"]
~~~

Graph cho biết Join results cần cả Aggregate và Enrich. Đây là dependency về dữ liệu, không chỉ là việc hai handler tình cờ gọi nhau.

### 3.1. Dataflow không bắt buộc là streaming

Một graph có thể xử lý:
- Một batch hữu hạn.
- Một request gồm nhiều tác vụ bất đồng bộ.
- Một stream liên tục.
- Một graph tính toán khoa học.
- Một pipeline phân tán.

Batch hay streaming mô tả hình thức và vòng đời dữ liệu. Dataflow mô tả dependency giữa phép tính qua dữ liệu.

### 3.2. Dataflow không bắt buộc là push

Trong push model, producer đẩy dữ liệu khi có kết quả. Trong pull model, consumer yêu cầu dữ liệu khi sẵn sàng. Một runtime có thể kết hợp cả hai.

Backpressure thường quan trọng trong pipeline streaming hoặc bất đồng bộ, nhưng dependency graph và backpressure là hai khái niệm riêng: graph mô tả quan hệ tính toán; backpressure kiểm soát tốc độ hoặc lượng công việc được truyền tới downstream.

## 4. Reactive programming: phản ứng với thay đổi

Reactive programming là cách tổ chức chương trình quanh sự thay đổi của giá trị hoặc chuỗi tín hiệu. Khi một nguồn phát giá trị mới, các operator downstream có thể map, filter, combine hoặc react.

Ví dụ:
- UI cập nhật khi state thay đổi.
- Giá cổ phiếu phát giá mới.
- Kết quả tìm kiếm thay đổi khi người dùng nhập.
- Một stream event được transform và combine.
- Một service phản ứng với kết quả bất đồng bộ.

Reactive programming thường dùng abstraction như Observable, Publisher, Flux, Mono hoặc Signal. Tên API cụ thể phụ thuộc thư viện.

Một reactive pipeline có thể được biểu diễn như graph operator, nên có phần giao với dataflow. Tuy vậy, trọng tâm reactive là propagation của thay đổi và cách subscriber quan sát chuỗi giá trị; dataflow nhấn mạnh dependency của các phép tính và điều kiện dữ liệu sẵn sàng.

### 4.1. Reactive không đồng nghĩa với asynchronous

Một API reactive có thể thực thi đồng bộ hoặc bất đồng bộ tùy implementation và scheduler. Việc dùng callback không tự động biến chương trình thành reactive; việc dùng reactive API cũng không đảm bảo mọi operation đều chạy trên thread khác.

Cần phân biệt:
- **Reactive:** cách biểu diễn và lan truyền thay đổi.
- **Asynchronous:** caller không phải chờ operation hoàn tất ngay trên call stack hiện tại.
- **Concurrent:** nhiều operation có khoảng thời gian thực thi chồng lấp.
- **Parallel:** nhiều operation thực sự chạy đồng thời trên nhiều execution resource.

Các khái niệm này có liên quan nhưng không đồng nghĩa.

## 5. Reactive Streams là giao thức, không phải toàn bộ reactive programming

Reactive Streams định nghĩa một hợp đồng truyền phần tử bất đồng bộ có kiểm soát demand. Trong Java, các interface tương ứng có trong java.util.concurrent.Flow từ JDK 9.

Bốn interface chính:
- Publisher phát phần tử.
- Subscriber nhận phần tử.
- Subscription cho phép request(n) và cancel().
- Processor vừa là Subscriber vừa là Publisher.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    P->>S: onSubscribe(subscription)
    S->>P: request(8)
    P-->>S: onNext(item 1)
    P-->>S: onNext(item 2)
    P-->>S: ... up to demand
    S->>P: request(8)
~~~

Demand cho biết Subscriber sẵn sàng nhận bao nhiêu phần tử. Publisher phải tôn trọng demand theo protocol. Đây là cơ chế backpressure ở ranh giới truyền dữ liệu.

Reactive Streams không tự định nghĩa toàn bộ kiến trúc reactive, state management, persistence, business event semantics hoặc graph scheduler. Nó là một protocol có thể được thư viện reactive và pipeline dataflow sử dụng.

### 5.1. Flow API và SubmissionPublisher

Flow là API interface trong JDK. SubmissionPublisher là một implementation publisher bất đồng bộ có buffer riêng cho subscriber. Reactor và RxJava cung cấp các abstraction và operator phong phú hơn, với semantics riêng theo API và version.

Không nên nói rằng mọi reactive library đều chỉ là wrapper của SubmissionPublisher hoặc mọi stream đều có cùng semantics về error, scheduler, fusion và backpressure.

## 6. Event-driven architecture: event kích hoạt handler

Trong event-driven architecture, producer phát event để thông báo một điều đã xảy ra. Consumer đăng ký nhận event và chạy handler tương ứng.

Ví dụ:
- OrderPlaced kích hoạt reserve inventory.
- PaymentCaptured kích hoạt phát hành receipt.
- ShipmentDispatched kích hoạt gửi thông báo.
- CustomerUpdated kích hoạt cập nhật search index.

~~~mermaid
flowchart LR
    O["Order service"] --> B["Event broker"]
    B --> I["Inventory handler"]
    B --> N["Notification handler"]
    B --> A["Analytics handler"]
~~~

Event broker phân phối event cho consumer. Mỗi consumer có thể xử lý độc lập, theo subscription hoặc consumer group của nền tảng.

### 6.1. Event-driven không tự mô tả toàn bộ dependency graph

Event OrderPlaced có thể kích hoạt nhiều handler, nhưng graph phụ thuộc phía sau mỗi handler có thể chưa được biểu diễn rõ. Một handler có thể gọi tuần tự ba service, hoặc tự xây dựng một dataflow graph bên trong.

Event-driven trả lời câu hỏi “điều gì đã xảy ra và ai phản ứng?”. Dataflow trả lời “tác vụ nào cần kết quả của tác vụ nào?”.

### 6.2. Event không nhất thiết là command

- **Event:** thông báo một sự kiện đã xảy ra, thường được diễn đạt ở thì quá khứ như OrderPlaced.
- **Command:** yêu cầu một hành động như ReserveInventory.
- **Message:** thuật ngữ bao quát cho dữ liệu được gửi giữa các thành phần.

Nhầm event với command có thể làm mờ ownership và dẫn tới consumer xử lý một thông điệp như lệnh bắt buộc dù semantics thực tế chỉ là thông báo.

### 6.3. Event-driven không đảm bảo thứ tự hoặc exactly-once

Ordering, delivery guarantee, replay và dedup phụ thuộc broker, partition key, consumer và sink. Không suy ra exactly-once chỉ từ việc sử dụng event broker.

Consumer cần idempotency, retry policy và xử lý duplicate theo contract của hệ thống.

## 7. Data-oriented design: ưu tiên cách dữ liệu được tổ chức

Data-oriented design tập trung vào cấu trúc và cách truy cập dữ liệu để phù hợp với workload và phần cứng. Mục tiêu thường là cải thiện locality, giảm allocation, tăng cache efficiency và xử lý theo batch.

Ví dụ, thay vì tạo một object graph lớn với nhiều pointer và gọi method trên từng object, workload có thể dùng cấu trúc dữ liệu gọn, mảng primitive hoặc columnar layout để xử lý một trường trên nhiều record.

~~~java
record OrderLine(
    int productCode,
    int quantity,
    long unitPriceCents
) {}

long totalCents(List<OrderLine> lines) {
    long total = 0L;

    for (OrderLine line : lines) {
        total += (long) line.quantity() * line.unitPriceCents();
    }

    return total;
}
~~~

Ví dụ này vẫn có thể nằm trong dataflow node, reactive operator hoặc event handler. Cách tổ chức dữ liệu không tự quyết định graph dependency hay cách event kích hoạt chương trình.

### 7.1. Data-oriented không có nghĩa là dataflow

Data-oriented design trả lời:
- Dữ liệu được lưu ở cấu trúc nào?
- Truy cập có locality tốt không?
- Có thể batch hoặc vectorize không?
- Allocation và object indirection có quá nhiều không?
- Schema có phù hợp với phép tính không?

Dataflow trả lời:
- Phép tính nào phụ thuộc vào output nào?
- Node nào có thể chạy song song?
- Kết quả nào cần được truyền tới node nào?
- Khi nào một node đủ điều kiện thực thi?

Hai cách tiếp cận bổ trợ nhau ở hai tầng khác nhau.

## 8. Data-driven behavior cũng không đồng nghĩa dataflow

Thuật ngữ data-driven thường được dùng cho thiết kế mà hành vi được quyết định bởi dữ liệu, cấu hình hoặc rule thay vì hardcode.

Ví dụ:
- Bảng cấu hình quyết định ngưỡng fraud.
- Rule engine chọn bước xử lý theo loại đơn hàng.
- Feature flag bật/tắt một nhánh.
- Workflow engine đọc định nghĩa workflow từ database.

Một hệ thống data-driven có thể thay đổi hành vi theo config nhưng không có dependency graph dataflow. Ngược lại, một dataflow graph có thể được định nghĩa tĩnh trong code nhưng không data-driven.

Nếu config sinh graph động, hệ thống có cả hai đặc điểm. Hãy gọi đúng từng phần thay vì dùng “data-driven” làm tên khác cho dataflow.

## 9. So sánh trực tiếp qua cùng một bài toán

Giả sử hệ thống xử lý đơn hàng cần:
1. Kiểm tra thông tin khách hàng.
2. Kiểm tra tồn kho.
3. Tính tổng tiền.
4. Ghi đơn.
5. Gửi thông báo.

| Góc nhìn | Thiết kế tập trung |
| --- | --- |
| Dataflow | Ghi rõ tính tổng cần customer và inventory; ghi đơn cần kết quả hợp lệ; notification phụ thuộc kết quả ghi |
| Reactive | Phản ứng khi các kết quả async hoặc stream thay đổi; combine các kết quả để tạo summary |
| Event-driven | OrderPlaced hoặc OrderConfirmed kích hoạt inventory, billing, notification handlers |
| Data-oriented | Chọn schema, layout và batch để tính tổng, kiểm tra tồn kho hiệu quả |
| Data-driven | Rule/config quyết định bước kiểm tra, ngưỡng và nhánh workflow |

Cùng một hệ thống có thể dùng cả năm góc nhìn. Nhưng khi mô tả kiến trúc, hãy nói rõ đang nói về dependency, propagation, event trigger, data layout hay rule-driven behavior.

## 10. Ví dụ dataflow bằng CompletableFuture

CompletableFuture phù hợp biểu diễn dependency giữa các kết quả bất đồng bộ đơn lẻ. Ví dụ hai tác vụ đọc customer và orders có thể chạy độc lập; bước tạo invoice chờ cả hai hoàn tất.

~~~java
Executor executor = Executors.newFixedThreadPool(8);

CompletableFuture<Customer> customerFuture =
    CompletableFuture.supplyAsync(
        () -> loadCustomer(customerId),
        executor
    );

CompletableFuture<List<Order>> ordersFuture =
    CompletableFuture.supplyAsync(
        () -> loadOrders(customerId),
        executor
    );

CompletableFuture<Invoice> invoiceFuture =
    customerFuture.thenCombine(
        ordersFuture,
        this::buildInvoice
    );

CompletableFuture<Receipt> receiptFuture =
    invoiceFuture.thenCompose(this::persistInvoiceAsync);

CompletableFuture<Void> notificationFuture =
    invoiceFuture.thenCompose(this::sendNotificationAsync);
~~~

Dependency graph:

~~~mermaid
flowchart LR
    C["loadCustomer"] --> I["buildInvoice"]
    O["loadOrders"] --> I
    I --> P["persistInvoice"]
    I --> N["sendNotification"]
~~~

Đây là dataflow theo dependency của các completion result. CompletableFuture là abstraction cho một kết quả hoàn tất trong tương lai, không phải một stream liên tục và cũng không phải Reactive Streams Publisher.

### 10.1. Một số lưu ý

- thenCombine chờ cả hai future đầu vào hoàn tất bình thường trước khi áp dụng hàm kết hợp.
- thenCompose nối một future được tạo từ kết quả trước, tránh tạo nested future.
- thenAccept tạo stage phụ thuộc vào kết quả nhưng không tạo giá trị output hữu ích.
- Async method không chỉ định executor có thể dùng default executor, thường là common pool trong các trường hợp phổ biến.
- Nếu method persist hoặc notify thực hiện I/O blocking, cần chọn executor phù hợp và giới hạn concurrency.
- Future completion không tự bảo đảm side effect chỉ chạy một lần.

Ví dụ trên minh họa dependency. Trong code thực tế, cần xử lý exception, timeout, cancellation và đảm bảo notification có đúng semantics nếu persist thất bại.

## 11. Ví dụ reactive stream bằng Flow

Flow phù hợp khi cần truyền nhiều phần tử theo demand. Ví dụ subscriber yêu cầu một batch, xử lý từng phần tử rồi yêu cầu thêm.

~~~java
final class BatchSubscriber
        implements Flow.Subscriber<OrderEvent> {

    private static final int BATCH_SIZE = 32;

    private Flow.Subscription subscription;
    private int remaining = BATCH_SIZE;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(BATCH_SIZE);
    }

    @Override
    public void onNext(OrderEvent event) {
        process(event);

        remaining--;
        if (remaining == 0) {
            remaining = BATCH_SIZE;
            subscription.request(BATCH_SIZE);
        }
    }

    @Override
    public void onError(Throwable error) {
        report(error);
    }

    @Override
    public void onComplete() {
        finish();
    }
}
~~~

Ví dụ giả định process xử lý đồng bộ và không ném exception ra ngoài. Nếu process chỉ enqueue task bất đồng bộ rồi trả về, demand có thể được tăng trước khi công việc thật sự hoàn tất. Khi đó cần quản lý in-flight capacity.

Flow mô tả stream protocol. Các operator của thư viện reactive có thể tạo graph xử lý stream, nhưng không nên đồng nhất một Subscriber với một dataflow runtime hoàn chỉnh.

## 12. Ví dụ event-driven

Một event handler có thể được đăng ký theo event type:

~~~java
eventBus.subscribe(OrderPlaced.class, event -> {
    reserveInventory(event);
});

eventBus.subscribe(PaymentCaptured.class, event -> {
    issueReceipt(event);
});

eventBus.subscribe(ShipmentDispatched.class, event -> {
    notifyCustomer(event);
});
~~~

Đây là ví dụ khái niệm; API event bus phụ thuộc thư viện hoặc broker được sử dụng.

Event handler được gọi khi event tương ứng đến. Quan hệ nhân quả giữa OrderPlaced và PaymentCaptured có thể được bảo đảm bởi workflow hoặc service khác, nhưng không tự hiện diện trong đoạn đăng ký handler.

Nếu cần phối hợp nhiều bước có dependency phức tạp, có thể mô hình hóa workflow hoặc dataflow graph phía sau event handler.

## 13. Một kiến trúc có thể kết hợp cả ba

Ví dụ hệ thống telemetry:
1. Broker phát MeasurementReceived event.
2. Event-driven consumer nhận event.
3. Reactive stream lọc, map và window dữ liệu.
4. Dataflow graph kết hợp calibration result và measurement để tính metric.
5. Data-oriented layout gom dữ liệu theo batch để giảm allocation.
6. Sink ghi aggregate và cảnh báo.

~~~mermaid
flowchart LR
    B["Event broker"] --> H["Event handler"]
    H --> R["Reactive stream"]
    R --> G["Dataflow graph"]
    G --> D["Data-oriented batch transform"]
    D --> S["Storage / alert sink"]
~~~

Không cần ép mọi tầng vào một nhãn duy nhất. Hãy chọn abstraction theo vấn đề mà tầng đó giải quyết.

## 14. Dataflow graph và event graph không giống nhau

Event graph thường mô tả quan hệ phát/nhận event hoặc topology của broker. Dataflow graph mô tả quan hệ dữ liệu giữa các phép tính.

Một event có thể kích hoạt node trong dataflow graph, nhưng event graph không nhất thiết chứa toàn bộ dependency của các phép tính bên trong consumer.

Ví dụ:
- Event OrderPlaced phát tới hai consumer.
- Consumer inventory thực hiện load policy, check stock và reserve.
- Consumer analytics parse event, enrich và aggregate theo window.

Broker topology cho biết ai nhận event. Graph bên trong từng consumer cho biết phép tính nào phụ thuộc vào kết quả nào.

## 15. Dataflow graph và call graph cũng khác nhau

Call graph biểu diễn hàm nào gọi hàm nào trong chương trình. Dataflow graph biểu diễn dữ liệu nào đi từ phép tính này tới phép tính khác.

Một hàm có thể gọi một hàm khác tuần tự mà không tạo dependency graph tường minh. Một node dataflow có thể được runtime lập lịch độc lập khỏi call stack ban đầu.

Trong pipeline phân tán, graph logic có thể được tối ưu thành physical execution plan với fusion, shuffle và partition. Nó không nhất thiết giống call graph của code.

## 16. Những ngộ nhận thường gặp

### 16.1. “Có callback là reactive”

Callback chỉ là cơ chế gọi lại khi một điều kiện xảy ra. Reactive còn có abstraction và semantics về thay đổi, composition, lifecycle và error propagation.

### 16.2. “Có message broker là dataflow”

Broker truyền message/event. Nếu không mô tả dependency giữa các phép tính, đó chưa phải bằng chứng về dataflow programming.

### 16.3. “Dùng CompletableFuture là Reactive Streams”

CompletableFuture biểu diễn một completion result; Reactive Streams biểu diễn truyền chuỗi phần tử theo demand. Hai loại abstraction giải quyết các bài toán khác nhau.

### 16.4. “Có stream là chắc chắn có backpressure”

Một stream API có thể buffer hoặc enqueue không giới hạn. Chỉ khi contract và implementation truyền demand/giới hạn capacity đúng cách thì backpressure mới thực sự bảo vệ downstream.

### 16.5. “Reactive luôn nhanh hơn synchronous”

Reactive có thể giảm thread blocking và hỗ trợ concurrency, nhưng vẫn có overhead scheduler, queue, context propagation và allocation. Workload nhỏ hoặc CPU-bound có thể không nhanh hơn.

### 16.6. “Data-oriented nghĩa là mọi thứ phải dùng array”

Data-oriented design chọn layout theo access pattern. Array, columnar layout, struct-of-arrays hay object đều có trade-off. Không có cấu trúc dữ liệu tối ưu cho mọi workload.

### 16.7. “Event-driven tự bảo đảm loose coupling”

Broker giảm coupling trực tiếp, nhưng schema, event ownership, ordering, retry và consumer dependency vẫn có thể tạo coupling mạnh.

### 16.8. “Dataflow luôn chạy song song”

Graph biểu diễn cơ hội song song. Runtime còn bị giới hạn bởi dependency, resource, scheduler, backpressure, hot key và capacity downstream.

## 17. Cách chọn abstraction

| Nhu cầu | Abstraction nên xem xét |
| --- | --- |
| Một tác vụ phụ thuộc nhiều kết quả bất đồng bộ | CompletableFuture hoặc task graph |
| Chuỗi event liên tục, transform và combine | Reactive stream |
| Producer và consumer giao tiếp qua event/message | Event-driven architecture và broker |
| Tối ưu layout, locality và batch | Data-oriented design |
| Tính toán phân tán theo dependency graph | Dataflow engine/framework |
| Workflow có bước, retry, compensation và approval | Workflow engine hoặc orchestration |
| Cấu hình/rule quyết định hành vi | Data-driven design/rule engine |

Đây là điểm bắt đầu, không phải quy tắc tuyệt đối. Một hệ thống có thể cần nhiều abstraction cùng lúc.

## 18. Câu hỏi thiết kế trước khi chọn mô hình

Trước khi chọn framework, hãy trả lời:

1. Dữ liệu là một kết quả đơn lẻ hay chuỗi event liên tục?
2. Công việc phụ thuộc vào kết quả của những bước nào?
3. Có cần chờ nhiều đầu vào rồi mới tính không?
4. Event có phải sự thật đã xảy ra hay là command yêu cầu hành động?
5. Downstream có thể xử lý bao nhiêu phần tử cùng lúc?
6. Cần backpressure, bounded queue hay durable backlog?
7. Có cần replay, ordering, deduplication hoặc event-time window không?
8. Dữ liệu có cần layout tối ưu cho batch/cache/vectorization không?
9. Ai sở hữu retry, timeout, cancellation và side effect?
10. Cần quan sát dependency graph, event flow hay resource layout ở tầng nào?

Các câu trả lời giúp tránh chọn công nghệ chỉ vì tên gọi có chữ reactive, stream hoặc data.

## 19. Kiểm thử các mô hình khác nhau

Mỗi abstraction có contract cần kiểm tra riêng.

| Mô hình | Kiểm thử quan trọng |
| --- | --- |
| Dataflow | Dependency readiness, parallel branch, failure propagation và graph output |
| Reactive | Operator composition, demand, cancellation, error và backpressure |
| Event-driven | Delivery, duplicate, ordering, replay, idempotency và consumer failure |
| Data-oriented | Correctness, allocation, locality, batch size và benchmark |
| Data-driven | Rule/config validation, versioning và behavior theo input config |

Không dùng một test throughput để chứng minh mọi thuộc tính. Ví dụ test Reactive Streams phải kiểm tra demand; test event-driven phải kiểm tra duplicate/replay; test dataflow phải kiểm tra dependency và failure của node.

## 20. Hướng dẫn chẩn đoán khi các khái niệm bị trộn lẫn

Khi review thiết kế, hãy hỏi:

- Nếu bỏ message broker, dependency graph của phép tính có còn rõ không?
- Nếu thay stream library, semantics event-time hoặc demand có thay đổi không?
- Nếu thay data layout, graph dependency có đổi không?
- Nếu producer phát event nhanh hơn consumer, hệ thống giới hạn tải ở đâu?
- Nếu một input thất bại, node downstream nào bị ảnh hưởng?
- Nếu event bị gửi trùng, ai chịu trách nhiệm dedup?
- Nếu một node có hai input, điều kiện nào làm node đủ dữ liệu để chạy?

Nếu câu trả lời không rõ, kiến trúc đang trộn nhiều trách nhiệm vào một abstraction và cần tách lại contract.

## 21. Quy trình chuyển từ khái niệm sang thiết kế

1. **Xác định đơn vị dữ liệu:** record, event, batch hay result.
2. **Vẽ dependency graph:** node nào cần output của node nào.
3. **Xác định event boundary:** event nào kích hoạt workflow hoặc consumer.
4. **Chọn propagation model:** synchronous, future, stream hay message.
5. **Đặt capacity:** demand, queue, concurrency và in-flight limit.
6. **Xác định lifecycle:** completion, cancellation, retry và cleanup.
7. **Chọn data layout:** schema, immutable record, batch hoặc columnar.
8. **Định nghĩa delivery semantics:** ordering, replay, duplicate và durability.
9. **Viết test contract:** dependency, demand, event delivery và data correctness.
10. **Đo workload:** latency, throughput, memory và queue growth.
11. **Ghi ranh giới abstraction:** phần nào là dataflow, reactive, event-driven hoặc data-oriented.

## 22. Bài thực hành: phân loại một hệ thống xử lý đơn hàng

Một hệ thống có các thành phần:
- API nhận OrderPlaced.
- Broker phát event tới inventory và analytics.
- Inventory đọc policy và stock song song rồi quyết định reserve.
- Analytics xử lý stream event theo window 5 phút.
- Một nhánh reactive gửi notification khi trạng thái order thay đổi.
- Các phép tính tổng tiền chạy trên batch OrderLine.
- Một rule table quyết định ngưỡng kiểm tra fraud.

Hãy trả lời:

1. Thành phần nào là event-driven?
2. Phần nào thể hiện dataflow dependency?
3. Analytics windowed stream có thể dùng reactive abstraction nào?
4. Reactive Streams demand bảo vệ boundary nào?
5. Tại sao CompletableFuture phù hợp với hai tác vụ đọc policy và stock?
6. Batch OrderLine và cách bố trí dữ liệu liên quan data-oriented design ra sao?
7. Rule table làm hệ thống data-driven ở điểm nào?
8. Broker có tự mô tả dependency bên trong inventory handler không?
9. Nếu notification consumer chậm, cần giới hạn queue hoặc demand ở đâu?
10. Khi OrderPlaced bị phát lại, thành phần nào cần idempotency?
11. Những test nào chứng minh từng contract?
12. Làm sao vẽ sơ đồ kiến trúc mà không gộp mọi thứ thành một nhãn “reactive dataflow”?

<details>
<summary>Gợi ý lời giải</summary>

API và broker tạo event-driven boundary. Trong inventory handler, load policy và stock có thể là hai node dataflow độc lập; quyết định reserve phụ thuộc cả hai kết quả. Analytics là stream processing theo window và có thể dùng reactive operators; demand của Reactive Streams kiểm soát lượng event được phát tới subscriber. CompletableFuture phù hợp với hai kết quả đơn lẻ cần combine. Batch OrderLine và lựa chọn layout để tính tổng hiệu quả thuộc data-oriented design. Rule table khiến quyết định fraud data-driven. Broker chỉ mô tả việc phát/nhận event, không tự biểu diễn dependency bên trong handler.

Notification cần bounded queue hoặc demand/in-flight limit. Inventory reserve và các side effect cần idempotency theo order ID/event ID. Test dataflow readiness/failure, stream demand/window, event duplicate/replay, data layout performance và rule versioning riêng. Sơ đồ nên có boundary event, graph dependency, stream operator và data representation tách biệt nhưng nối với nhau qua contract rõ.

</details>

### Câu hỏi tự kiểm tra

1. **Dataflow tập trung vào điều gì?** Dependency giữa các phép tính qua dữ liệu.
2. **Reactive programming tập trung vào điều gì?** Phản ứng và lan truyền thay đổi/tín hiệu.
3. **Reactive Streams định nghĩa điều gì?** Protocol Publisher/Subscriber/Subscription với demand và backpressure.
4. **Event-driven architecture tập trung vào điều gì?** Event kích hoạt consumer/handler.
5. **Data-oriented design tập trung vào điều gì?** Cấu trúc, layout và cách truy cập dữ liệu.
6. **Data-driven behavior là gì?** Hành vi được quyết định bởi data/config/rule.
7. **CompletableFuture có phải stream không?** Không; nó biểu diễn một completion result.
8. **Có broker có nghĩa là có dataflow graph không?** Không; broker không tự mô tả dependency của phép tính.
9. **Có stream có nghĩa backpressure được bảo đảm không?** Không; phải kiểm tra demand và buffer thực tế.
10. **Một hệ thống có thể kết hợp các mô hình không?** Có, miễn là ranh giới và contract của từng tầng rõ ràng.

## 23. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Dataflow programming** | Lập trình theo dependency graph giữa các phép tính |
| **Dependency graph** | Đồ thị biểu diễn quan hệ phụ thuộc |
| **Reactive programming** | Lập trình phản ứng với thay đổi và lan truyền tín hiệu |
| **Reactive Streams** | Protocol truyền phần tử bất đồng bộ có demand |
| **Publisher** | Thành phần phát phần tử |
| **Subscriber** | Thành phần nhận phần tử |
| **Subscription** | Hợp đồng request và cancel |
| **Backpressure** | Điều tiết upstream theo khả năng downstream |
| **Event-driven architecture** | Kiến trúc trong đó event kích hoạt handler |
| **Event** | Thông báo một điều đã xảy ra |
| **Command** | Yêu cầu một hành động |
| **Data-oriented design** | Thiết kế tập trung vào biểu diễn và truy cập dữ liệu |
| **Data-driven design** | Hành vi được điều khiển bởi dữ liệu hoặc cấu hình |
| **CompletableFuture** | Abstraction cho một kết quả hoàn tất trong tương lai |
| **Stream operator** | Phép biến đổi trên chuỗi phần tử |
| **Data locality** | Mức độ dữ liệu liên quan nằm gần nhau trong bộ nhớ |
| **Idempotency** | Xử lý lặp mà không tạo side effect sai |

## 24. Kết luận

Dataflow, reactive, event-driven, data-oriented và data-driven có thể kết hợp trong một kiến trúc, nhưng mỗi khái niệm giải quyết một câu hỏi khác nhau. Dataflow biểu diễn dependency của phép tính; reactive biểu diễn propagation của thay đổi; Reactive Streams quy định demand khi truyền phần tử; event-driven tổ chức producer và handler quanh event; data-oriented tối ưu cách biểu diễn và truy cập dữ liệu; data-driven quyết định hành vi theo dữ liệu hoặc rule.

Khi thiết kế, hãy vẽ dependency graph riêng, xác định event boundary, chọn stream protocol khi cần demand/backpressure và tối ưu data layout theo workload. Đừng suy ra semantics từ tên framework hoặc việc có callback, broker hay stream. Gọi đúng abstraction giúp xác định nơi chịu trách nhiệm về dependency, ordering, retry, cancellation, capacity và correctness của pipeline.
