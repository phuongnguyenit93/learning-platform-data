# So sánh dataflow với điều khiển mệnh lệnh và chia sẻ bộ nhớ

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt mô hình điều khiển mệnh lệnh, mô hình chia sẻ bộ nhớ và mô hình dataflow.
- Giải thích vì sao ba mô hình này nằm trên các trục thiết kế khác nhau và có thể kết hợp.
- So sánh cách biểu diễn dependency, state, communication, ordering và concurrency.
- Nhận diện giới hạn của code tuần tự khi có các phép tính độc lập.
- Hiểu vai trò của lock, atomic operation, visibility và happens-before trong shared-memory concurrency.
- Mô tả cách scheduler kích hoạt node khi input của node đã sẵn sàng.
- Dùng cùng một bài toán để triển khai tuần tự, chia sẻ trạng thái giữa worker và ghép dependency bằng CompletableFuture.
- Chọn mô hình dựa trên workload, yêu cầu latency, state, scale và khả năng vận hành.

Trong **Dataflow Programming**, chương trình được mô tả qua các phép tính và quan hệ dữ liệu giữa chúng. Mỗi node nhận input, tạo output và chuyển output đến node cần nó. Khi một node có đủ input và tài nguyên, runtime có thể lập lịch thực thi node đó.

Để hiểu vị trí của dataflow, cần phân biệt ba khái niệm thường bị xem như những lựa chọn thay thế nhau:

- **Điều khiển mệnh lệnh (imperative control flow)** mô tả chương trình thực hiện lệnh nào tiếp theo: gọi hàm, rẽ nhánh, lặp, xử lý lỗi.
- **Chia sẻ bộ nhớ (shared-memory concurrency)** mô tả nhiều thread trao đổi dữ liệu qua cùng vùng nhớ và cách đồng bộ truy cập vùng nhớ đó.
- **Dataflow** mô tả phép tính nào cần output nào từ phép tính khác; scheduler dùng dependency để xác định node nào đã sẵn sàng.

Ba khái niệm không loại trừ nhau. Code mệnh lệnh có thể tạo ra một dataflow graph. Một dataflow graph có thể được thực thi bằng nhiều thread chia sẻ heap trong cùng process. Ngược lại, shared-memory program có thể dùng cách điều khiển tuần tự và không hề có dataflow scheduler.

## 1. Ba mô hình trả lời ba câu hỏi khác nhau

| Mô hình | Câu hỏi chính | Đơn vị tổ chức | Cơ chế phối hợp thường gặp |
| --- | --- | --- | --- |
| Điều khiển mệnh lệnh | Lệnh hoặc block nào chạy tiếp theo? | Statement, function, loop, branch | Call stack, condition, loop, exception |
| Chia sẻ bộ nhớ | Thread nào đọc/ghi state chung và khi nào? | Thread, shared object, critical section | Lock, monitor, volatile, atomic, concurrent collection |
| Dataflow | Operation cần giá trị nào và giá trị đó đến từ đâu? | Node/operator và dependency edge | Value passing, future, queue, stream, scheduler |

### 1.1. Điều khiển mệnh lệnh

Trong phong cách mệnh lệnh, lập trình viên mô tả chuỗi hành động. Trạng thái thường được cập nhật qua biến và lời gọi hàm. Thứ tự thực thi hiện rõ trong code.

Mô hình này dễ đọc, dễ debug cho logic tuần tự và phù hợp khi các bước phụ thuộc chặt vào kết quả trước đó. Khi có nhiều thao tác độc lập, code tuần tự có thể không khai thác được concurrency nếu không được tổ chức lại.

### 1.2. Chia sẻ bộ nhớ

Trong mô hình shared-memory, nhiều thread có thể truy cập cùng object hoặc vùng nhớ. Thread giao tiếp bằng cách đọc và ghi state chung.

Mô hình này tránh phải serialize dữ liệu chỉ để chuyển giữa thread trong cùng process, nhưng lập trình viên phải quản lý:

- Atomicity: thao tác có được thực hiện như một đơn vị không?
- Visibility: thread khác có nhìn thấy thay đổi đã ghi không?
- Ordering: compiler/CPU/runtime có được phép sắp xếp lại thao tác không?
- Mutual exclusion: có cần ngăn hai thread sửa state cùng lúc không?
- Lifetime: object/buffer có còn hợp lệ khi thread khác đang dùng không?

### 1.3. Dataflow

Trong dataflow, dependency được biểu diễn bằng cạnh. Node không cần chạy theo thứ tự xuất hiện trong source code; node có thể chạy khi các input cần thiết đã sẵn sàng.

Dataflow giúp nhìn rõ phần việc độc lập, fan-out/fan-in, pipeline và backpressure. Tuy nhiên, graph không tự giải quyết mọi vấn đề state, resource, ordering hoặc failure. Các semantics đó vẫn cần được định nghĩa.

## 2. Cùng một bài toán để so sánh

Giả sử cần tạo báo giá bằng cách:

1. Đọc thông tin khách hàng từ customerId.
2. Đọc tồn kho từ sku.
3. Ghép hai kết quả để tạo Quote.

Hai thao tác đọc không dùng output của nhau. calculateQuote cần cả hai kết quả.

```mermaid
flowchart TD
    CID["customerId"] --> LC["loadCustomer"]
    SKU["sku"] --> LI["loadInventory"]
    LC --> C["Customer"]
    LI --> I["Inventory"]
    C --> Q["calculateQuote"]
    I --> Q
    Q --> OUT["Quote"]
```

Graph cho thấy loadCustomer và loadInventory độc lập về dữ liệu; chúng có thể được khởi chạy đồng thời nếu service, connection, rate limit và tài nguyên cho phép. calculateQuote phải đợi cả hai.

## 3. Triển khai theo điều khiển mệnh lệnh

Code tuần tự:

```java
Customer customer = customerService.load(customerId);
Inventory inventory = inventoryService.load(sku);
Quote quote = calculateQuote(customer, inventory);
return quote;
```

Đặc điểm:

- Thứ tự gọi hàm hiển thị trực tiếp.
- Giá trị được truyền qua biến cục bộ.
- Không cần lock nếu chỉ một thread thực thi đoạn code này.
- Lỗi thường lan truyền theo call stack và exception handling thông thường.
- Hai thao tác load chạy lần lượt dù không có dependency dữ liệu giữa chúng.

### 3.1. Khi nào cách này phù hợp?

- Workload nhỏ hoặc thời gian xử lý không đáng kể.
- Các bước thật sự phụ thuộc tuần tự.
- Đơn giản và khả năng debug quan trọng hơn concurrency.
- Downstream không cho phép nhiều request đồng thời.
- Chưa có bằng chứng hiệu năng cho thấy tuần tự là bottleneck.

### 3.2. Giới hạn

Nếu hai thao tác load mất nhiều thời gian I/O và có thể chạy đồng thời, thời gian thực thi gần bằng tổng thời gian hai thao tác. Mô hình mệnh lệnh vẫn có thể được tổ chức bất đồng bộ, nhưng code tuần tự ở trên chưa thể hiện điều đó.

## 4. Triển khai bằng chia sẻ bộ nhớ

Một cách song song hóa là tạo worker để tải customer và inventory. Hai worker ghi kết quả vào một object chung; thread điều phối đợi cả hai hoàn tất rồi đọc state để tính báo giá.

```mermaid
flowchart TD
    MAIN["Coordinator thread"] --> SUBMIT["Submit two workers"]
    SUBMIT --> W1["Worker 1: load customer"]
    SUBMIT --> W2["Worker 2: load inventory"]
    W1 --> S1["Shared customer slot"]
    W2 --> S2["Shared inventory slot"]
    S1 --> WAIT["CountDownLatch / wait"]
    S2 --> WAIT
    WAIT --> CALC["Calculate quote"]
```

Ví dụ Java 17:

```java
import java.util.concurrent.CompletionException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executor;
import java.util.concurrent.atomic.AtomicReference;

public final class SharedMemoryQuote {
    public record Customer(String id, String tier) {}
    public record Inventory(String sku, int available) {}
    public record Quote(String customerId, String sku, int available) {}

    public interface CustomerService {
        Customer load(String customerId);
    }

    public interface InventoryService {
        Inventory load(String sku);
    }

    private static final class SharedSlots {
        Customer customer;
        Inventory inventory;
    }

    private static Quote calculateQuote(Customer customer, Inventory inventory) {
        return new Quote(customer.id(), inventory.sku(), inventory.available());
    }

    private static void submit(
        Executor executor,
        Runnable action,
        CountDownLatch ready,
        AtomicReference<RuntimeException> failure
    ) {
        try {
            executor.execute(() -> {
                try {
                    action.run();
                } catch (RuntimeException error) {
                    failure.compareAndSet(null, error);
                } finally {
                    ready.countDown();
                }
            });
        } catch (RuntimeException rejected) {
            failure.compareAndSet(null, rejected);
            ready.countDown();
        }
    }

    public static Quote load(
        String customerId,
        String sku,
        CustomerService customers,
        InventoryService inventory,
        Executor executor
    ) throws InterruptedException {
        SharedSlots slots = new SharedSlots();
        CountDownLatch ready = new CountDownLatch(2);
        AtomicReference<RuntimeException> failure = new AtomicReference<>();

        submit(
            executor,
            () -> slots.customer = customers.load(customerId),
            ready,
            failure
        );
        submit(
            executor,
            () -> slots.inventory = inventory.load(sku),
            ready,
            failure
        );

        ready.await();

        if (failure.get() != null) {
            throw new CompletionException(failure.get());
        }

        return calculateQuote(slots.customer, slots.inventory);
    }
}
```

### 4.1. Điều gì làm ví dụ an toàn về visibility?

Hai worker ghi vào hai field riêng của SharedSlots. Mỗi worker gọi countDown() trong finally. Theo memory consistency guarantee của CountDownLatch, các thao tác trước countDown() xảy ra trước những thao tác tiếp theo sau khi thread điều phối await() thành công. Vì vậy thread điều phối nhìn thấy các giá trị đã ghi.

Ví dụ dùng AtomicReference để giữ lỗi đầu tiên và không đọc kết quả trước khi hai worker kết thúc. Đây vẫn là shared mutable state; nếu bỏ latch hoặc cơ chế đồng bộ, thread điều phối có thể đọc state quá sớm.

### 4.2. Chi phí và rủi ro

- Phải thiết kế shared holder và quy tắc ai được ghi/đọc từng field.
- Cần đồng bộ để bảo đảm visibility và ordering.
- Failure, timeout, cancellation và executor rejection cần được xử lý.
- Nếu nhiều thread ghi cùng một field, cần atomic operation hoặc lock phù hợp.
- Shared object lớn có thể tạo contention hoặc giữ memory lâu.
- Một latch chỉ phù hợp với số lượng worker đã biết; graph động cần cơ chế phối hợp khác.

### 4.3. Shared memory không tự biểu diễn dependency

Object SharedSlots chỉ lưu dữ liệu. Thread điều phối phải tự biết đợi hai worker, biết field nào cần có trước khi tính và biết xử lý trường hợp một worker lỗi. Dependency đang nằm trong logic điều phối và giao thức đồng bộ.

## 5. Triển khai theo dataflow với CompletableFuture

Với dataflow, hai thao tác load được biểu diễn thành hai future độc lập. Bước tính báo giá được nối vào cả hai future:

```mermaid
flowchart TD
    CID["customerId"] --> CF["Customer future"]
    SKU["sku"] --> IF["Inventory future"]
    CF --> JOIN["thenCombineAsync"]
    IF --> JOIN
    JOIN --> Q["Quote"]
```

Ví dụ Java 17:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public final class DataflowQuote {
    public record Customer(String id, String tier) {}
    public record Inventory(String sku, int available) {}
    public record Quote(String customerId, String sku, int available) {}

    public interface CustomerService {
        Customer load(String customerId);
    }

    public interface InventoryService {
        Inventory load(String sku);
    }

    private static Quote calculateQuote(Customer customer, Inventory inventory) {
        return new Quote(customer.id(), inventory.sku(), inventory.available());
    }

    public static CompletableFuture<Quote> load(
        String customerId,
        String sku,
        CustomerService customers,
        InventoryService inventory,
        Executor ioExecutor,
        Executor computeExecutor
    ) {
        CompletableFuture<Customer> customerFuture =
            CompletableFuture.supplyAsync(
                () -> customers.load(customerId),
                ioExecutor
            );

        CompletableFuture<Inventory> inventoryFuture =
            CompletableFuture.supplyAsync(
                () -> inventory.load(sku),
                ioExecutor
            );

        return customerFuture.thenCombineAsync(
            inventoryFuture,
            DataflowQuote::calculateQuote,
            computeExecutor
        );
    }
}
```

### 5.1. Dependency được biểu diễn ở đâu?

customerFuture biểu diễn kết quả của loadCustomer; inventoryFuture biểu diễn kết quả của loadInventory. thenCombineAsync khai báo phép tính cuối cần cả hai kết quả. Không cần một shared holder để chứa hai giá trị rồi tự đợi latch.

### 5.2. Điều gì vẫn do runtime quyết định?

Dataflow graph cho biết hai nhánh độc lập, nhưng không cam kết chúng chạy cùng thời điểm. ioExecutor có thể chỉ có một worker, queue có thể đang đầy hoặc service downstream có thể giới hạn concurrency. Scheduler thực thi graph trong capacity thực tế.

### 5.3. CompletableFuture không phải một dataflow engine hoàn chỉnh

CompletableFuture cung cấp composition dependency cho các tác vụ bất đồng bộ trong một process. Nó không tự cung cấp toàn bộ khả năng của một stream-processing engine như durable checkpoint, distributed state, replay, watermark, backpressure theo Reactive Streams hoặc quản lý topology phân tán.

Với CPU-bound continuation, dùng executor compute riêng như ví dụ để kiểm soát nơi chạy phép tính. Các continuation không có hậu tố Async có thể chạy trên thread hoàn tất future trước đó; không giả định chúng luôn chạy trên một executor cố định.

## 6. So sánh trực tiếp

| Tiêu chí | Điều khiển mệnh lệnh | Chia sẻ bộ nhớ | Dataflow |
| --- | --- | --- | --- |
| Dependency | Thường thể hiện qua thứ tự gọi và biến | Thường nằm trong giao thức phối hợp giữa thread | Thể hiện bằng edge/value dependency |
| State | Biến cục bộ và object được cập nhật | Shared mutable object là trung tâm | Ưu tiên input/output tường minh; stateful operator vẫn có thể tồn tại |
| Communication | Gọi hàm, truyền tham số | Đọc/ghi cùng heap | Future, message, stream, queue hoặc value edge |
| Parallelism | Cần chủ động tổ chức concurrency | Tạo thread/task và đồng bộ state | Scheduler có thể kích hoạt node khi input sẵn sàng |
| Synchronization | Ít nếu chỉ một thread | Rất quan trọng khi state được chia sẻ | Có thể giảm shared-state coordination nhưng vẫn cần xử lý state/resource |
| Ordering | Thường rõ theo trình tự code | Phải định nghĩa bằng lock, latch, atomic hoặc protocol | Chỉ có ordering ở dependency/stream contract được khai báo |
| Failure | Call stack/exception | Worker phải publish lỗi và coordinator phải kiểm tra | Stage/future có thể complete exceptionally và truyền lỗi theo dependency |
| Backpressure | Có thể dùng pull/loop và giới hạn thủ công | Queue, semaphore và bounded buffer | Có thể tích hợp demand, bounded buffer và flow control |
| Determinism | Dễ dự đoán nếu tuần tự và không phụ thuộc external state | Có thể nhạy với race và thứ tự thread | Có thể xác định với pure nodes và deterministic ordering; state/side effect vẫn cần contract |
| Scale | Đơn giản trong một process | Chủ yếu trong một shared address space | Có thể chạy local hoặc phân tán tùy runtime |
| Debugging | Dễ theo dõi call sequence | Khó hơn khi có race/interleaving | Cần quan sát graph, stage, edge, queue và trace |

Không có cột nào luôn tốt nhất. Chọn theo yêu cầu correctness, workload, giới hạn tài nguyên và khả năng vận hành.

## 7. State và consistency

Khác biệt lớn nằm ở cách state được chia sẻ và cập nhật.

### 7.1. Imperative state

Trong code tuần tự, một biến cục bộ có một luồng điều khiển cập nhật nên reasoning tương đối đơn giản. Khi chuyển sang nhiều thread, biến đó trở thành shared state và cần concurrency control.

### 7.2. Shared-memory state

Nhiều thread có thể cùng nhìn thấy một object. Điều này tiện lợi nhưng tạo các câu hỏi:

- Ai có quyền ghi?
- Có thể đọc trong khi ghi không?
- Cập nhật nhiều field có cần atomicity như một transaction không?
- Làm sao bảo đảm visibility?
- Khi nào object được phép tái sử dụng hoặc giải phóng?

volatile bảo đảm visibility và ordering cho một số truy cập biến, nhưng không biến chuỗi thao tác read-modify-write thành atomic. AtomicInteger.incrementAndGet() có atomicity cho phép tăng đơn lẻ, còn invariant nhiều field có thể vẫn cần lock hoặc thiết kế khác.

### 7.3. Dataflow state

Dataflow thường khuyến khích đưa state thành input/output tường minh hoặc đóng gói trong stateful operator. Ví dụ aggregation theo key có state riêng cho từng key. Điều này giúp runtime partition state và checkpoint theo contract.

Tuy nhiên, dataflow không tự loại bỏ state. Deduplication, window aggregation, join và feedback đều cần state. Muốn khôi phục sau failure, state cần được snapshot/restore cùng source position theo semantics của runtime.

### 7.4. Immutability giúp cả ba mô hình

Immutable value có thể được chia sẻ giữa nhiều thread mà không lo một bên sửa dữ liệu của bên kia. Nó cũng giúp dataflow edge có contract rõ và hỗ trợ replay/deterministic testing. Immutability không miễn phí nếu phải deep-copy object graph liên tục; cần chọn boundary phù hợp.

## 8. Scheduling và hiệu năng

### 8.1. Điều khiển mệnh lệnh

Code tuần tự tránh scheduling và coordination overhead. Nếu workload nhỏ hoặc dependency gần như hoàn toàn tuần tự, đây có thể là cách nhanh và đơn giản nhất.

### 8.2. Chia sẻ bộ nhớ

Shared-memory concurrency phù hợp khi có nhiều công việc độc lập trong cùng process và có thể phối hợp bằng thread/lock/atomic. Nhưng lock contention, false sharing, context switching và oversubscription có thể làm hiệu năng giảm.

### 8.3. Dataflow

Dataflow giúp runtime thấy các node sẵn sàng và có thể cân bằng task. Tuy nhiên, task creation, queueing, scheduling, serialization và merge cũng có chi phí. Graph có nhiều node nhỏ có thể chậm hơn một vòng lặp tuần tự hoặc batch.

### 8.4. Critical path vẫn tồn tại

Nếu node B cần output A, B phải chờ A trong cả ba mô hình. Dataflow làm dependency hiển thị hơn nhưng không loại bỏ thời gian của phép tính trên critical path.

### 8.5. Locality và data movement

Shared memory có thể tránh network serialization trong cùng process nhưng vẫn có cache-coherence và memory-bandwidth cost. Dataflow phân tán có thể cần shuffle dữ liệu. Tối ưu cần xem cả computation lẫn nơi dữ liệu nằm.

## 9. Failure, cancellation và retry

| Tình huống | Imperative | Shared memory | Dataflow |
| --- | --- | --- | --- |
| Một bước lỗi | Exception lan theo call stack | Worker phải publish lỗi và coordinator phải kiểm tra | Stage/future có thể complete exceptionally và truyền lỗi theo dependency |
| Hủy công việc | Thường dùng interrupt/flag hoặc API cancel | Phải đánh thức thread đang chờ và phối hợp worker | Có thể cancel stage/subscription; cancellation propagation tùy API/runtime |
| Retry | Code gọi lại bước lỗi | Cần biết worker/state nào đã thay đổi | Có thể retry node/partition nhưng phải xét state và side effect |
| Partial result | Tự định nghĩa | Cần đồng bộ kết quả đã ghi | Có thể biểu diễn nhánh hoàn tất/nhánh lỗi nhưng sink contract vẫn quyết định |
| Exactly-once | Không tự có | Không tự có | Không tự có; cần checkpoint/transaction/idempotency phù hợp |

Không mô hình nào tự làm side effect bên ngoài trở nên exactly-once. Nếu một payment API đã xử lý request nhưng client timeout, retry có thể charge lần nữa trừ khi có idempotency key hoặc reconciliation.

## 10. Backpressure và flow control

### 10.1. Imperative

Một vòng lặp đọc rồi xử lý từng item có thể tạo pull-based flow đơn giản. Nếu xử lý theo batch, code cần giới hạn batch và số operation đang chờ.

### 10.2. Shared memory

Queue hữu hạn, semaphore và worker pool có thể giới hạn số item in-flight. Nếu queue vô hạn, producer nhanh hơn consumer sẽ làm memory tăng liên tục.

### 10.3. Dataflow

Stream runtime có thể truyền demand từ downstream lên upstream, giới hạn buffer và điều tiết tốc độ. Với API chỉ dùng futures, cần tự giới hạn số future đang outstanding; tạo hàng triệu future không tự tạo backpressure.

## 11. Khi nào chọn mô hình nào?

| Bối cảnh | Điểm bắt đầu phù hợp | Lý do |
| --- | --- | --- |
| Script/batch nhỏ, logic tuyến tính | Imperative | Dễ đọc, ít overhead |
| Thuật toán CPU có thể chia partition trong một process | Shared memory hoặc parallel collection | Chia work cho core và dùng state local/merge |
| Nhiều request I/O độc lập rồi ghép kết quả | Async composition/dataflow | Dependency rõ, có thể overlap thời gian chờ |
| Pipeline nhiều stage, fan-out/fan-in và stream liên tục | Dataflow/stream processing | Graph, flow control và operator composition |
| Aggregation theo key, window và recovery sau lỗi | Stateful dataflow engine | Quản lý state, checkpoint và event-time theo runtime |
| Nhiều thread cùng cập nhật state nhỏ, cần latency thấp | Shared memory có synchronization rõ | Tránh serialize qua process boundary |
| Tác vụ tuần tự có side effect phụ thuộc chặt | Imperative orchestration | Thứ tự và failure flow dễ thể hiện |
| Hệ thống phân tán qua network | Dataflow/message-driven hoặc workflow | Dependency và boundary truyền dữ liệu được mô hình hóa rõ |

### 11.1. Chọn imperative khi

- Luồng xử lý chủ yếu tuần tự.
- Có ít nhánh độc lập.
- Tác vụ nhỏ và overhead concurrency không đáng.
- Dễ debug và maintain quan trọng hơn khả năng scheduling linh hoạt.

### 11.2. Chọn shared memory khi

- Các task chạy trong cùng process/address space.
- Cần chia sẻ dữ liệu lớn mà copy/serialize không phù hợp.
- Có thể thiết kế ownership và synchronization rõ.
- Workload phù hợp với thread pool và capacity của máy.

### 11.3. Chọn dataflow khi

- Dependency giữa các phép tính phức tạp hoặc có nhiều fan-out/fan-in.
- Pipeline cần compose, schedule và quan sát theo stage.
- Có stream, backpressure hoặc stateful operator.
- Muốn tách logic tính toán khỏi chi tiết thread orchestration.

### 11.4. Kết hợp khi cần

Một hệ thống thực tế có thể:

- Dùng imperative code bên trong một operator để xử lý một record.
- Dùng dataflow graph để nối các operator.
- Dùng shared-memory worker pool để thực thi operator song song trên một node.
- Dùng message broker/network để nối các graph trên nhiều process.
- Dùng database/transaction cho durable state và sink.

## 12. Lộ trình chuyển từ code mệnh lệnh sang dataflow

Không cần chuyển toàn bộ ứng dụng sang dataflow cùng lúc. Có thể tiến hành từng bước:

1. **Đo baseline:** xác định latency, throughput và bottleneck của code hiện tại.
2. **Liệt kê operation:** tách các bước thành function có input/output rõ.
3. **Vẽ dependency:** nối producer với consumer theo dữ liệu thực sự được dùng.
4. **Tìm nhánh độc lập:** kiểm tra side effect, shared state và resource constraint.
5. **Tách pure transformation:** ưu tiên hàm thuần, không sửa input.
6. **Chọn boundary bất đồng bộ:** chỉ chuyển sang future/stream ở nơi có lợi ích.
7. **Định nghĩa error semantics:** exception, retry, timeout, cancellation và partial result.
8. **Giới hạn concurrency:** bounded executor, demand hoặc in-flight limit.
9. **Kiểm thử tương đương:** so sánh output và invariant với implementation cũ.
10. **Quan sát production:** stage latency, queue depth, error rate và resource saturation.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Thực tế | Cách hiểu đúng |
| --- | --- | --- |
| Dataflow thay thế hoàn toàn imperative | Operator vẫn có thể được viết bằng code mệnh lệnh | Dataflow tổ chức dependency giữa các phép tính |
| Shared memory đồng nghĩa không cần synchronization | Nhiều thread vẫn có race và visibility issue | Dùng happens-before, atomic, lock hoặc ownership |
| Dataflow luôn chạy song song | Scheduler bị giới hạn bởi worker, resource và critical path | Graph chỉ thể hiện cơ hội chạy |
| Dataflow không có state | Stateful operator vẫn cần state và lifecycle | Làm rõ key, owner, checkpoint và restore |
| CompletableFuture là distributed dataflow engine | Nó compose async stage trong process | Không tự có checkpoint, replay hay stream backpressure |
| Future completion bảo đảm side effect chỉ chạy một lần | Retry/timeout vẫn có thể lặp side effect | Dùng idempotency/transaction phù hợp |
| Shared object nhanh hơn mọi message passing | Lock contention và cache coherence có thể đắt | Benchmark theo payload và workload |
| Có graph là không cần nghĩ về ordering | Side effect và stream contract vẫn cần thứ tự | Biểu diễn ordering constraint khi nghiệp vụ yêu cầu |
| Thêm thread luôn tăng throughput | Oversubscription và downstream saturation có thể giảm throughput | Giới hạn concurrency theo capacity |
| Immutable nghĩa là luôn phải copy | Immutable object có thể chia sẻ an toàn | Chọn immutable boundary, tránh copy thừa |

## 14. Bài tập thực hành

### Bài 1: phân loại mô hình

Một chương trình dùng for loop để đọc record, cập nhật một biến tổng rồi ghi kết quả.

1. Mô hình điều khiển nào đang được dùng?
2. Có cần shared-memory synchronization không nếu chỉ một thread?
3. Dependency nào xuất hiện giữa các lần cập nhật tổng?

### Bài 2: shared state

Hai worker cùng tăng một biến int counter thông thường.

1. Vì sao kết quả có thể sai?
2. Có thể dùng cơ chế nào để bảo vệ phép tăng?
3. Khi nào partition-local counter rồi merge tốt hơn một atomic counter chung?

### Bài 3: dataflow dependency

Hai API call A và B độc lập; C cần kết quả của cả A và B.

1. DFG có dạng nào?
2. Dùng thenCombine/thenCombineAsync để biểu diễn điều gì?
3. Điều kiện tài nguyên nào vẫn có thể ngăn A và B chạy đồng thời?

### Bài 4: chọn mô hình

Một pipeline xử lý hàng triệu event theo key, cần window aggregation, backpressure và recovery sau worker failure.

1. Vì sao một vòng lặp imperative đơn lẻ có thể khó đáp ứng yêu cầu?
2. Shared-memory thread pool còn thiếu cơ chế gì nếu chạy phân tán?
3. Dataflow engine cần cung cấp những khả năng nào?

### Bài 5: kết hợp mô hình

Một dataflow graph chạy trong một JVM; mỗi operator dùng nhiều thread để xử lý partition-local data.

1. Graph thể hiện điều gì?
2. Shared-memory model được dùng ở đâu?
3. Vì sao hai khái niệm này không mâu thuẫn?

### Bài 6: failure và retry

Một stage ghi dữ liệu sang external API, nhận timeout và được retry.

1. Vì sao timeout không chứng minh request chưa được xử lý?
2. Cần cơ chế nào để tránh side effect lặp?
3. Dataflow engine có tự bảo đảm exactly-once cho API ngoài không?

### Đáp án tham khảo

- **Bài 1:** Đây là điều khiển mệnh lệnh tuần tự. Nếu chỉ một thread thì không cần synchronization giữa thread. Mỗi lần cập nhật tổng phụ thuộc giá trị tổng từ lần trước; đây là loop-carried dependency.
- **Bài 2:** Phép counter++ là read-modify-write không atomic, nên có thể lost update. Dùng AtomicInteger, lock hoặc LongAdder tùy semantics. Partition-local counter rồi merge phù hợp khi có nhiều update và không cần đọc tổng tức thời sau mỗi update.
- **Bài 3:** A và B cùng nhận input độc lập, cả hai nối vào C. thenCombine biểu diễn C cần cả hai kết quả; thenCombineAsync cho phép chọn executor cho continuation. Worker count, connection pool, rate limit, lock hoặc I/O capacity vẫn giới hạn concurrency.
- **Bài 4:** Cần quản lý key state, event-time/window, demand/backpressure, checkpoint và replay. Thread pool cục bộ không tự cung cấp distributed state/recovery. Dataflow engine cần partitioned state, checkpoint/restore, source offset coordination, flow control và sink semantics.
- **Bài 5:** Graph thể hiện dependency giữa operator. Shared-memory threads thực thi các operator/partition trong cùng JVM và có thể trao đổi qua heap/queue. Một khái niệm nói về dependency, khái niệm kia nói về memory/communication model.
- **Bài 6:** Server có thể đã thực hiện side effect nhưng response bị mất. Dùng idempotency key, transaction/outbox hoặc reconciliation. Dataflow engine chỉ bảo đảm trong phạm vi source/state/sink protocol mà nó hỗ trợ; external API cần contract riêng.

## Tổng kết

Điều khiển mệnh lệnh, chia sẻ bộ nhớ và dataflow giải quyết các vấn đề khác nhau. Imperative code mô tả trình tự lệnh; shared memory mô tả cách thread truy cập state chung; dataflow mô tả quan hệ dữ liệu giữa các phép tính. Một ứng dụng có thể dùng cả ba: code mệnh lệnh bên trong operator, shared-memory executor để chạy operator trên một node và dataflow graph để tổ chức dependency toàn pipeline. Khi chọn mô hình, hãy xét độ phức tạp dependency, loại workload, state, synchronization, backpressure, failure semantics và phạm vi triển khai. Dataflow làm dependency hiển thị và hỗ trợ scheduling linh hoạt, nhưng không tự bảo đảm parallelism, consistency hay exactly-once. Hãy bắt đầu từ graph và contract rõ ràng, sau đó đo hiệu năng và xác minh correctness trước khi mở rộng concurrency.
