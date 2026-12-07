# Quan hệ với lập trình hàm, actor và truyền thông điệp

## 1. Bốn khái niệm nằm ở những lớp khác nhau

Dataflow Programming, Functional Programming, Actor Model và Message Passing thường xuất hiện cùng nhau trong hệ thống xử lý bất đồng bộ. Chúng có thể bổ trợ cho nhau, nhưng mô tả những khía cạnh khác nhau của chương trình.

- **Dataflow Programming** mô tả dữ liệu và quan hệ phụ thuộc giữa các bước xử lý. Một bước có thể chạy khi các input cần thiết đã sẵn sàng.
- **Functional Programming** mô tả cách xây dựng phép tính bằng hàm, ưu tiên hàm thuần, dữ liệu bất biến và composition.
- **Actor Model** mô tả cách tổ chức thành phần đồng thời: mỗi actor sở hữu state riêng, nhận message và xử lý tuần tự trong phạm vi actor đó.
- **Message Passing** mô tả cách các thành phần trao đổi dữ liệu hoặc tín hiệu qua message. Đây là cơ chế giao tiếp có thể được dùng trong actor, service phân tán hoặc pipeline.

Vì chúng nằm ở các lớp khác nhau, một hệ thống có thể dùng hàm thuần bên trong operator Dataflow, triển khai operator có state bằng actor, và truyền record giữa các worker bằng message passing.

```mermaid
flowchart TB
    F["Functional style<br/>How transformations are written"]
    D["Dataflow model<br/>How dependencies are represented"]
    A["Actor model<br/>How concurrent state is owned"]
    M["Message passing<br/>How components communicate"]
    F --> D
    M --> A
    M --> D
    A --> D
```

Không nên xem bốn khái niệm là bốn framework cạnh tranh trực tiếp. Khi chọn kiến trúc, hãy xác định vấn đề cần giải quyết trước: composition của phép tính, dependency graph, quản lý state đồng thời hay giao tiếp giữa các thành phần.

## 2. Dataflow Programming là mô hình phụ thuộc dữ liệu

Trong Dataflow, chương trình được biểu diễn bằng các node xử lý và edge mang dữ liệu hoặc dependency. Node có thể được kích hoạt khi các input theo firing rule đã sẵn sàng.

Ví dụ pipeline:

```mermaid
flowchart LR
    S["Sensor source"] --> N["Normalize"]
    N --> V["Validate"]
    V --> K["Group by device"]
    K --> A["Aggregate"]
    A --> O["Store / alert"]
```

Đặc điểm:

- Edge thể hiện dữ liệu hoặc quan hệ phụ thuộc.
- Nhiều node độc lập có thể chạy song song.
- Thứ tự thực thi được ràng buộc bởi dependency, không nhất thiết bởi thứ tự dòng code.
- Graph có thể có node stateless hoặc stateful.
- Runtime có thể lập lịch, phân vùng, truyền dữ liệu và khôi phục công việc.

Dataflow tập trung vào câu hỏi: *Bước nào cần kết quả nào, và khi nào bước đó có thể chạy?*

### 2.1. Partial order

Nếu A và B không phụ thuộc nhau, runtime có thể thực hiện A và B theo bất kỳ thứ tự nào hoặc đồng thời. Nếu C cần kết quả của cả A và B, C chỉ chạy khi cả hai dependency sẵn sàng.

Vì vậy, Dataflow thường xác định một partial order. Nó không tự áp đặt một global order cho mọi record.

### 2.2. Node có thể dùng nhiều phong cách lập trình

Một node có thể gọi hàm thuần, cập nhật state, gửi message hoặc gọi dịch vụ từ xa. Dataflow mô tả vị trí node và dependency của nó; phần code bên trong node có thể theo Functional, Actor hoặc imperative style.

## 3. Functional Programming tập trung vào phép biến đổi

Functional Programming xây dựng chương trình bằng cách kết hợp các hàm. Phong cách này ưu tiên:

- Hàm thuần (pure function): cùng input cho cùng output và không tạo side effect quan sát được.
- Dữ liệu bất biến (immutable data).
- Composition: kết hợp các hàm nhỏ thành phép tính lớn.
- Referential transparency: có thể thay lời gọi hàm bằng kết quả của nó mà không đổi semantics.
- Side effect được giới hạn tại boundary.

Ví dụ:

```java
record Reading(String deviceId, double celsius, long eventTime) {}
record NormalizedReading(
        String deviceId,
        double fahrenheit,
        long eventTime) {}

static NormalizedReading toFahrenheit(Reading reading) {
    double value = reading.celsius() * 9.0 / 5.0 + 32.0;
    return new NormalizedReading(
            reading.deviceId(), value, reading.eventTime());
}

static boolean isValid(NormalizedReading reading) {
    return Double.isFinite(reading.fahrenheit())
            && reading.fahrenheit() >= -100.0
            && reading.fahrenheit() <= 300.0;
}
```

Hai hàm trên không đọc database, không sửa object đầu vào và không gửi message. Chúng dễ kiểm thử độc lập.

### 3.1. Functional composition

Có thể ghép các hàm:

```java
Function<Reading, NormalizedReading> normalize =
        reading -> toFahrenheit(reading);

Predicate<NormalizedReading> valid =
        reading -> isValid(reading);

List<NormalizedReading> output = readings.stream()
        .map(normalize)
        .filter(valid)
        .toList();
```

Stream ở ví dụ này xử lý một collection hữu hạn. Nó không đồng nghĩa với distributed Dataflow runtime. Tuy nhiên, cách tách phép biến đổi thành các hàm nhỏ có thể được tái sử dụng trong operator của một pipeline lớn.

### 3.2. Referential transparency và kiểm thử

Với hàm thuần, có thể kiểm tra output bằng input cụ thể mà không cần dựng broker, database hoặc scheduler. Điều này làm giảm chi phí debug logic biến đổi.

### 3.3. Khi nào hàm không còn thuần?

Một hàm đọc clock hệ thống, random generator, mutable global state hoặc gọi API từ xa có kết quả phụ thuộc môi trường. Hãy đưa dependency đó thành input rõ ràng hoặc đặt side effect ở boundary để phần lõi vẫn dễ kiểm thử.

## 4. Functional Programming kết hợp tự nhiên với Dataflow

Dataflow graph là cách biểu diễn dependency; functional operators là cách viết logic bên trong node. Các phép map, filter, flatMap, fold và reduce thường phù hợp với pipeline.

| Dataflow operation | Functional idea | Ví dụ |
| --- | --- | --- |
| Map | Function application | Chuyển Celsius sang Fahrenheit. |
| Filter | Predicate | Loại reading ngoài miền hợp lệ. |
| FlatMap | Function trả về nhiều giá trị | Tách batch thành record. |
| Reduce/fold | Kết hợp giá trị | Tính tổng theo key. |
| Join | Kết hợp nhiều input | Ghép đơn hàng với hồ sơ khách. |
| Branch | Một giá trị đi vào nhiều phép tính | Tính cảnh báo và lưu trữ. |

### 4.1. Lợi ích của pure operator

- Dễ unit test.
- Có thể retry với cùng input mà không lặp side effect.
- Có thể tái sử dụng logic.
- Dễ so sánh output giữa phiên bản operator.
- Có cơ hội tối ưu hóa hoặc chạy song song khi semantics cho phép.

### 4.2. Không phải mọi operator đều thuần

Operator cập nhật state, gửi email hoặc ghi database có side effect. Những thao tác này cần idempotency, transaction hoặc cơ chế commit phù hợp. Không nên giả định runtime có thể chạy lại một hàm bất kỳ mà không ảnh hưởng hệ thống ngoài.

### 4.3. Immutability và chi phí

Dữ liệu bất biến giúp tránh race do nhiều node sửa cùng object. Nhưng copy object lớn có chi phí. Có thể dùng immutable record, persistent data structure hoặc ownership rõ ràng; đo hiệu năng thay vì mặc định copy sâu mọi payload.

## 5. Actor Model tập trung vào state và concurrency

Actor là một thực thể đồng thời có:

- State riêng do actor sở hữu.
- Mailbox nhận message.
- Quy tắc xử lý message.
- Khả năng gửi message tới actor khác.
- Có thể tạo actor con hoặc thay đổi hành vi theo mô hình runtime.

Một actor thường xử lý từng message một theo thứ tự mailbox của nó. Vì state chỉ được actor đó cập nhật, không cần nhiều thread cùng sửa trực tiếp state nội bộ.

```mermaid
flowchart LR
    P1["Producer A"] --> M["Mailbox"]
    P2["Producer B"] --> M
    M --> A["Actor"]
    A --> S["Private state"]
    A --> O["Output message"]
```

Actor trả lời câu hỏi: *Ai sở hữu state này, và các thao tác đồng thời được tuần tự hóa như thế nào?*

### 5.1. Encapsulation of state

Thay vì cho nhiều thread cùng sửa một HashMap, một actor sở hữu map đó và nhận command như AddReading, Reset hoặc GetSummary. Các command được xử lý trong actor loop.

### 5.2. Mailbox và tuần tự hóa

Mailbox lưu message chờ xử lý. Actor nhận từng message và cập nhật state tuần tự. Điều này giảm nhu cầu dùng lock cho state riêng của actor.

Không có nghĩa toàn hệ thống chỉ chạy một thread. Nhiều actor độc lập có thể xử lý đồng thời.

### 5.3. Actor không tự động đảm bảo global order

Thứ tự giữa message từ nhiều producer có thể không xác định nếu chúng gửi đồng thời. Một số runtime bảo đảm thứ tự theo sender tới recipient trong các điều kiện cụ thể, nhưng không nên suy ra global order từ mailbox.

### 5.4. Actor không tự động đảm bảo exactly-once

Message có thể được gửi lại, mất hoặc xử lý lặp tùy transport và runtime. Nếu command có side effect, cần idempotency key, deduplication hoặc transaction phù hợp.

## 6. Message Passing là cơ chế giao tiếp

Message Passing cho phép thành phần trao đổi thông tin mà không cần chia sẻ trực tiếp bộ nhớ. Message có thể là:

- Command yêu cầu thực hiện hành động.
- Event thông báo điều đã xảy ra.
- Query yêu cầu thông tin.
- Data record trong stream.
- Control signal như stop, cancel hoặc barrier.

Message Passing có thể được dùng trong:

- Actor-to-actor communication.
- Service-to-service RPC hoặc asynchronous messaging.
- Producer/consumer pipeline.
- Broker-based event streaming.
- Control plane của một dataflow engine.

Message Passing trả lời câu hỏi: *Các thành phần trao đổi thông tin qua boundary bằng cách nào?*

### 6.1. Command và event

Command diễn đạt ý định, ví dụ ReserveInventory. Event diễn đạt sự kiện đã xảy ra, ví dụ InventoryReserved. Phân biệt hai loại giúp tránh coi một yêu cầu chưa được xác nhận như kết quả đã hoàn thành.

### 6.2. Point-to-point và publish/subscribe

- Point-to-point: một message được giao cho một consumer trong một queue/group theo semantics của hệ thống.
- Publish/subscribe: một event có thể được phân phối tới nhiều subscriber.
- Request/reply: một message yêu cầu và một response tương ứng.

### 6.3. Message contract

Message cần schema/version, identity, correlation ID, timestamp và quy tắc compatibility. Không nên để producer và consumer phụ thuộc vào thứ tự field hoặc class nội bộ không được version hóa.

## 7. Phân biệt bốn mô hình

| Khía cạnh | Dataflow | Functional | Actor | Message Passing |
| --- | --- | --- | --- | --- |
| Trọng tâm | Dependency graph và data availability. | Hàm và phép biến đổi. | State ownership và concurrency. | Giao tiếp qua message. |
| Đơn vị chính | Node/operator và edge. | Function/value. | Actor/mailbox/message handler. | Message và endpoint. |
| State | Có thể stateless hoặc stateful. | Ưu tiên immutable, explicit state. | Actor sở hữu state riêng. | Không quy định cách sở hữu state. |
| Thực thi | Theo dependency/firing rule. | Theo composition và evaluation. | Khi actor nhận message. | Theo delivery/consumer semantics. |
| Song song | Node/partition độc lập. | Hàm thuần có thể chạy song song. | Nhiều actor chạy đồng thời. | Nhiều message có thể được xử lý đồng thời. |
| Ordering | Thường là partial order theo dependency. | Không tự định nghĩa global order. | Tuần tự trong một actor theo mailbox semantics. | Phụ thuộc transport và contract. |
| Failure | Retry, checkpoint, operator recovery. | Exception và error value. | Supervision/restart tùy runtime. | Redelivery, DLQ, timeout tùy transport. |
| Backpressure | Edge/buffer/demand tùy runtime. | Không tự cung cấp. | Mailbox có thể bounded hoặc unbounded. | Queue, credit, flow control tùy transport. |

## 8. Ví dụ một hệ thống kết hợp cả bốn

Xét hệ thống telemetry nhận dữ liệu từ hàng nghìn thiết bị.

1. Message Passing đưa sensor event từ gateway vào broker.
2. Dataflow runtime đọc stream, phân vùng theo device ID và xây graph xử lý.
3. Functional operators chuẩn hóa đơn vị, kiểm tra miền giá trị và trích xuất feature.
4. Actor hoặc keyed state processor sở hữu trạng thái rolling average của từng thiết bị.
5. Dataflow graph kết hợp kết quả với ngưỡng cảnh báo rồi ghi database hoặc phát alert event.

```mermaid
flowchart LR
    G["Gateway"] -->|"message"| B["Broker"]
    B --> D["Dataflow source"]
    D --> N["Pure normalize"]
    N --> V["Pure validate"]
    V --> K["Key by device"]
    K --> A["Device actor / keyed state"]
    A --> J["Join with alert policy"]
    J --> S["Storage"]
    J --> E["Alert event"]
```

Các lớp có trách nhiệm riêng:

- Broker/message protocol quản lý giao tiếp và delivery.
- Dataflow quản lý graph, partitioning và dependency.
- Functional code xử lý phép biến đổi có thể kiểm thử độc lập.
- Actor/keyed state quản lý state theo thiết bị và tuần tự hóa cập nhật theo key.

Trong một engine cụ thể, keyed state có thể được triển khai bằng operator runtime thay vì actor framework. Điều quan trọng là semantics sở hữu state và xử lý đồng thời được xác định rõ.

## 9. Ví dụ Java: functional transformations

Đầu tiên, viết logic chuẩn hóa và kiểm tra như các hàm thuần:

```java
import java.util.List;
import java.util.function.Function;
import java.util.function.Predicate;

record SensorReading(String deviceId, double celsius, long eventTime) {}
record NormalizedReading(
        String deviceId, double fahrenheit, long eventTime) {}

final class ReadingFunctions {
    static NormalizedReading normalize(SensorReading input) {
        return new NormalizedReading(
                input.deviceId(),
                input.celsius() * 9.0 / 5.0 + 32.0,
                input.eventTime());
    }

    static boolean valid(NormalizedReading reading) {
        return Double.isFinite(reading.fahrenheit())
                && reading.fahrenheit() >= -100
                && reading.fahrenheit() <= 300;
    }

    static List<NormalizedReading> process(
            List<SensorReading> input) {
        Function<SensorReading, NormalizedReading> normalize =
                ReadingFunctions::normalize;
        Predicate<NormalizedReading> valid =
                ReadingFunctions::valid;

        return input.stream()
                .map(normalize)
                .filter(valid)
                .toList();
    }
}
```

Đoạn code xử lý collection trong một process. Nếu chuyển sang Dataflow runtime, cùng logic normalize và valid có thể đặt trong map/filter operator mà không thay đổi ý nghĩa của phép biến đổi.

## 10. Ví dụ Java: Dataflow dependency bằng CompletableFuture

CompletableFuture thể hiện dependency giữa các kết quả bất đồng bộ. Ví dụ, hai dịch vụ độc lập được gọi song song; bước tổng hợp chỉ chạy khi cả hai đã hoàn tất.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

record Customer(String id, int discountPercent) {}
record Quote(String sku, long unitPrice) {}
record CheckoutInput(Customer customer, Quote quote) {}

static CompletableFuture<CheckoutInput> loadCheckout(
        String customerId,
        String sku,
        Executor ioExecutor) {
    CompletableFuture<Customer> customerFuture =
            CompletableFuture.supplyAsync(
                    () -> loadCustomer(customerId), ioExecutor);

    CompletableFuture<Quote> quoteFuture =
            CompletableFuture.supplyAsync(
                    () -> loadQuote(sku), ioExecutor);

    return customerFuture.thenCombine(
            quoteFuture, CheckoutInput::new);
}
```

Ở đây:

- Hai future là hai nhánh độc lập.
- thenCombine mô tả dependency của bước fan-in.
- Không cần actor để thể hiện graph dependency đơn giản.
- Hàm loadCustomer và loadQuote có side effect I/O, nên chúng không phải pure function.

CompletableFuture là abstraction cho completion/dependency bất đồng bộ trong Java. Nó không tự cung cấp broker, durable mailbox hoặc distributed checkpoint.

## 11. Ví dụ Java: Actor với mailbox và state riêng

Một actor đơn giản có thể được minh họa bằng một mailbox hữu hạn và một thread xử lý message tuần tự. Ví dụ dưới đây không phải actor framework hoàn chỉnh, nhưng cho thấy nguyên tắc state ownership.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

record DeviceReading(String deviceId, double value) {}

sealed interface DeviceMessage permits ReadingMessage, StopMessage {}
record ReadingMessage(DeviceReading reading) implements DeviceMessage {}
record StopMessage() implements DeviceMessage {}

final class DeviceActor implements AutoCloseable {
    private final BlockingQueue<DeviceMessage> mailbox =
            new ArrayBlockingQueue<>(100);
    private final Thread worker;

    // Only the actor thread reads or updates these fields.
    private long count;
    private double sum;

    DeviceActor(String deviceId) {
        worker = new Thread(
                () -> runLoop(deviceId),
                "device-actor-" + deviceId);
        worker.start();
    }

    void tell(DeviceMessage message) throws InterruptedException {
        // Bounded mailbox: producer waits when capacity is exhausted.
        mailbox.put(message);
    }

    private void runLoop(String deviceId) {
        try {
            while (true) {
                DeviceMessage message = mailbox.take();
                if (message instanceof StopMessage) {
                    return;
                }
                if (message instanceof ReadingMessage readingMessage) {
                    DeviceReading reading = readingMessage.reading();
                    if (!deviceId.equals(reading.deviceId())) {
                        continue;
                    }
                    count++;
                    sum += reading.value();
                }
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        }
    }

    @Override
    public void close() throws InterruptedException {
        mailbox.put(new StopMessage());
        worker.join();
    }
}
```

### 11.1. Điều gì làm ví dụ này giống Actor?

- DeviceActor sở hữu count và sum.
- Producer gửi DeviceMessage qua mailbox.
- Chỉ worker thread cập nhật state.
- Mailbox có capacity 100, tạo backpressure bằng cách chặn producer khi đầy.
- StopMessage là control message kết thúc actor loop.

Trong production, actor không nên expose state qua getter được gọi trực tiếp từ thread khác. Actor thường nhận query message và gửi summary/reply, để việc đọc state cũng diễn ra trong actor thread. Ví dụ cũng giả định router chỉ gửi reading đúng device vào mailbox của actor tương ứng.

### 11.2. Giới hạn của mailbox mẫu

Ví dụ dùng một thread và một mailbox cho một actor. Hệ thống có nhiều device cần quản lý actor lifecycle, routing, supervision, bounded capacity, shutdown và fairness. Nhiều producer gửi đồng thời cũng không tạo ra một global order nghiệp vụ ổn định nếu không có sequence/partition key.

## 12. Message Passing và delivery semantics

Message Passing chỉ mô tả cách giao tiếp. Độ tin cậy phụ thuộc transport, persistence, acknowledgment và retry policy.

| Delivery semantics | Ý nghĩa | Rủi ro/điều cần làm |
| --- | --- | --- |
| At-most-once | Message không được giao lại; có thể mất. | Phù hợp khi mất một event có thể chấp nhận. |
| At-least-once | Message được giao lại đến khi được xác nhận theo policy. | Consumer cần idempotency/deduplication. |
| Exactly-once processing/effect | Hệ thống bảo đảm kết quả không bị áp dụng trùng trong phạm vi xác định. | Cần transaction, checkpoint, sink semantics và phạm vi rõ. |

Không nên quảng cáo exactly-once chỉ vì transport có acknowledgment. Cần nêu rõ guarantee áp dụng cho source, processing state, broker transaction và sink nào.

### 12.1. Idempotency

Một handler idempotent có thể nhận cùng command/event nhiều lần mà kết quả nghiệp vụ vẫn tương đương một lần xử lý. Dùng event ID hoặc idempotency key để deduplicate.

### 12.2. Correlation và causation

Correlation ID liên kết các message thuộc một business flow. Causation ID chỉ event trực tiếp tạo ra message hiện tại. Chúng hỗ trợ tracing nhưng không tự cung cấp delivery guarantee.

### 12.3. Dead-letter queue

Message không thể xử lý sau retry policy có thể được chuyển sang DLQ. DLQ cần giữ reason, attempt, source position và metadata để điều tra/replay.

## 13. Ordering và consistency

Mỗi mô hình có cách diễn đạt thứ tự khác nhau:

- Dataflow: dependency tạo partial order; các nhánh độc lập có thể hoàn tất theo thứ tự khác nhau.
- Functional: hàm thuần cho kết quả ổn định theo input, nhưng không tự định nghĩa thứ tự scheduling.
- Actor: state của một actor được xử lý tuần tự theo mailbox semantics; giữa các actor không có global order mặc định.
- Message Passing: thứ tự phụ thuộc transport, partition, sender, routing và consumer concurrency.

### 13.1. Per-key ordering

Nếu cần thứ tự theo customer/device/order, partition hoặc route message theo key để các event của cùng key đi qua một state owner. Vẫn cần sequence/version nếu nhiều producer có thể gửi đồng thời.

### 13.2. Global ordering có chi phí

Global order thường yêu cầu coordinator, sequencing hoặc single partition. Điều này có thể giới hạn parallelism và throughput. Chỉ yêu cầu global order khi nghiệp vụ thực sự cần.

### 13.3. Determinism

Hàm thuần giúp phép biến đổi deterministic. Nhưng pipeline tổng thể vẫn có thể nondeterministic nếu phụ thuộc thời gian, race, external service hoặc completion order. Đưa clock, random seed và external response thành dependency tường minh khi cần replay.

## 14. State management: Functional, Actor và Dataflow

State có thể được quản lý theo nhiều cách:

| Cách quản lý | Mô tả | Điểm cần cân nhắc |
| --- | --- | --- |
| Immutable state | Mỗi bước tạo state mới. | Dễ reason nhưng có thể copy nhiều. |
| Explicit state transition | Hàm nhận state cũ và event, trả state mới. | Dễ test và replay. |
| Actor-owned state | Một actor sở hữu và tuần tự hóa cập nhật state. | Cần quản lý mailbox, lifecycle và recovery. |
| Keyed state trong Dataflow | Runtime quản lý state theo key/partition. | Cần hiểu checkpoint, redistribution và state backend. |
| Shared mutable state | Nhiều thread cùng truy cập state. | Cần lock/atomic và dễ contention. |

### 14.1. Pure state transition

Một cách kết hợp Functional với stateful Dataflow là biểu diễn transition như hàm:

```java
record CounterState(long count, double sum) {}
record CounterEvent(double value) {}

static CounterState apply(
        CounterState current,
        CounterEvent event) {
    return new CounterState(
            current.count() + 1,
            current.sum() + event.value());
}
```

Runtime chịu trách nhiệm lưu state mới; hàm transition vẫn thuần và có thể kiểm thử bằng input/state cụ thể.

### 14.2. Actor state và Dataflow keyed state

Actor per-device và keyed operator per-device có thể phục vụ mục tiêu tương tự: giữ state riêng theo device. Khác biệt nằm ở runtime contract, scheduling, persistence, partition movement, checkpoint và supervision.

Không nên chuyển từ keyed state sang actor chỉ vì tên gọi. So sánh semantics và khả năng vận hành thực tế.

## 15. Scheduling và parallelism

Functional, Dataflow và Actor có thể đều chạy song song nhưng cách phân chia công việc khác nhau.

- Dataflow runtime lập lịch node, task, partition hoặc operator dựa trên graph và tài nguyên.
- Functional code cung cấp các phép tính độc lập có thể được chạy song song nếu không có side effect/race.
- Actor runtime lập lịch actor/message handler trên dispatcher hoặc executor.
- Message transport có thể buffer, batch hoặc phân phối message tới consumer.

### 15.1. Không phải cứ có nhiều actor là throughput tăng

Mailbox, scheduler, network và downstream có thể trở thành bottleneck. Một actor xử lý quá chậm sẽ tích lũy backlog; một actor cho mỗi record có thể tạo overhead lớn.

### 15.2. Không phải mọi functional operation đều an toàn khi parallel

Nếu hàm sửa shared mutable state hoặc thực hiện side effect không idempotent, chạy song song có thể làm kết quả sai. Tính thuần và ownership cần được xác minh.

### 15.3. Dataflow parallelism cần dependency độc lập

Nếu node B phụ thuộc A, tăng số worker không làm B chạy trước khi A tạo input. Parallelism chỉ có ích ở nhánh hoặc partition độc lập.

## 16. Backpressure và mailbox capacity

Dataflow runtime có thể áp dụng bounded buffer, demand propagation hoặc flow control giữa operator. Actor có mailbox bounded/unbounded tùy framework. Message broker có queue/retention và consumer lag. Functional Programming tự nó không định nghĩa backpressure.

| Cơ chế | Backpressure được thể hiện qua |
| --- | --- |
| Reactive Streams | Subscription.request(n) và cancel. |
| Dataflow edge | Buffer capacity, credit hoặc blocking/async exchange. |
| Actor mailbox | Mailbox capacity, sender throttling hoặc rejection. |
| Message broker | Consumer lag, quota, pause/resume và flow control. |
| Batch functional code | Thường cần giới hạn batch hoặc iterator demand từ runtime bên ngoài. |

### 16.1. Unbounded mailbox

Unbounded mailbox dễ triển khai nhưng có thể làm memory tăng vô hạn nếu producer nhanh hơn actor. Bounded mailbox buộc hệ thống chọn hành vi khi đầy: block, reject, drop theo policy hoặc trả lỗi.

### 16.2. Không nhầm backpressure với termination

Backpressure làm chậm producer hoặc giới hạn lượng dữ liệu đang chờ. Nó không phải điều kiện dừng của thuật toán và không chứng minh pipeline đã hoàn tất.

## 17. Failure handling và recovery

Các mô hình xử lý lỗi khác nhau:

| Mô hình | Lỗi thường gặp | Cơ chế xử lý |
| --- | --- | --- |
| Functional | Exception trong phép tính. | Trả error value, Either/Result hoặc propagate exception. |
| Dataflow | Operator/task failure, worker mất kết nối. | Retry, checkpoint, replay, restart. |
| Actor | Actor crash hoặc message handler fail. | Supervision/restart/resume/stop tùy policy. |
| Message Passing | Message mất, duplicate, poison message. | Acknowledgment, redelivery, idempotency, DLQ. |

### 17.1. Pure function dễ retry hơn

Nếu hàm thuần nhận cùng input, retry không gây thêm side effect. Nhưng nếu function gửi email hoặc ghi database, retry có thể tạo tác động lặp.

### 17.2. Actor supervision không thay transaction

Restart actor có thể khôi phục actor process nhưng không tự rollback side effect đã ghi ra database. Cần transaction hoặc idempotency boundary.

### 17.3. Checkpoint không thay message contract

Checkpoint có thể lưu state và offset theo runtime semantics. Nó không tự giải quyết duplicate ở external sink hoặc message được gửi ngoài transaction.

## 18. Chọn mô hình theo bài toán

| Nhu cầu chính | Mô hình phù hợp để bắt đầu | Lý do |
| --- | --- | --- |
| Biến đổi record, validation, mapping | Functional style | Logic nhỏ, pure, dễ test. |
| Kết hợp nhiều nguồn và dependency async | Dataflow | Graph làm rõ fan-out/fan-in và dependency. |
| State độc lập theo entity, command/event | Actor | State owner và message handler rõ ràng. |
| Giao tiếp giữa service hoặc process | Message Passing | Tách producer/consumer và boundary. |
| Stream phân tán, window, checkpoint | Dataflow runtime | Có scheduling, state, recovery và event-time semantics. |
| Tính toán lặp có state transition thuần | Functional + Dataflow | Logic deterministic, graph điều phối iteration. |
| Nhiều entity có state và giao tiếp bất đồng bộ | Actor + Message Passing | Encapsulation và decoupled communication. |

### 18.1. Khi nên dùng Functional làm lõi

Khi phần lớn logic là biến đổi dữ liệu, validation, scoring hoặc tính toán có thể mô tả bằng input/output rõ ràng. Đặt I/O ở boundary và giữ transformation pure.

### 18.2. Khi nên dùng Actor

Khi có nhiều entity độc lập, mỗi entity sở hữu state riêng và nhận command/event liên tục. Ví dụ session, device, game room hoặc workflow instance.

### 18.3. Khi nên dùng Dataflow

Khi pipeline có nhiều bước, nhiều nguồn, fan-out/fan-in, partition, window, backpressure và recovery. Graph giúp thể hiện dependency và vận hành.

### 18.4. Khi Message Passing là đủ

Một hệ thống producer-consumer đơn giản có thể chỉ cần queue và message contract. Không cần đưa actor framework hoặc dataflow engine nếu không có yêu cầu về state, scheduling hoặc distributed processing tương ứng.

## 19. Anti-pattern khi trộn các mô hình

| Anti-pattern | Vấn đề | Cách cải thiện |
| --- | --- | --- |
| Dùng actor cho mọi phép map/filter nhỏ | Quá nhiều mailbox và message overhead. | Dùng pure function trong operator. |
| Dùng shared mutable state trong functional pipeline | Race và kết quả phụ thuộc scheduling. | Dùng immutable state hoặc keyed/actor ownership. |
| Dùng message passing nhưng không có schema | Producer/consumer coupling và lỗi tương thích. | Version hóa message contract. |
| Coi mailbox là durable queue | Mất message khi process chết nếu mailbox không persistent. | Dùng broker hoặc persistence phù hợp. |
| Coi actor mailbox bảo đảm global order | Sai giả định khi có nhiều sender/actor. | Định nghĩa ordering scope và sequence. |
| Dùng CompletableFuture thay distributed workflow engine | Dependency chỉ tồn tại trong process. | Chọn runtime có persistence/recovery khi cần. |
| Đặt side effect trong pure transformation | Retry có thể lặp tác động. | Tách effect boundary và idempotency. |
| Dùng unbounded mailbox/buffer | Memory tăng không giới hạn. | Bounded capacity và backpressure policy. |
| Dùng actor state thay keyed state mà không xét checkpoint | Recovery/partition migration phức tạp. | So sánh state lifecycle và runtime guarantees. |
| Dùng global order cho mọi event | Giảm parallelism và tăng coordination. | Chỉ yêu cầu order theo key khi đủ. |

## 20. Quy trình thiết kế kiến trúc kết hợp

### Bước 1 — Xác định data contract

Định nghĩa schema, event ID, key, timestamp, version và delivery semantics.

### Bước 2 — Xác định graph dependency

Vẽ source, operator, branch, join, state và sink. Đánh dấu node độc lập có thể chạy song song.

### Bước 3 — Tách pure transformation

Viết normalization, validation và calculation thành hàm thuần nếu có thể.

### Bước 4 — Xác định state owner

Quyết định state thuộc keyed operator, actor, database hay component nào. Chỉ một owner có quyền cập nhật state logic tại một thời điểm theo contract.

### Bước 5 — Chọn communication mechanism

Chọn direct call, in-process queue, actor message, broker hoặc Reactive Streams tùy boundary và durability.

### Bước 6 — Định nghĩa ordering và consistency

Nêu rõ ordering per-key, per-partition hay global; xác định duplicate và idempotency policy.

### Bước 7 — Định nghĩa backpressure

Đặt capacity, demand, producer rate, consumer rate và hành vi khi queue đầy.

### Bước 8 — Định nghĩa failure/recovery

Xác định retry, checkpoint, supervision, DLQ và side-effect transaction.

### Bước 9 — Quan sát và kiểm thử

Theo dõi queue depth, actor mailbox, operator lag, processing latency, retry và failure. Test duplicate, out-of-order, actor restart và recovery.

## 21. Bài tập tự đánh giá

**Bài A — Phân biệt khái niệm.** Functional Programming và Dataflow Programming khác nhau ở điểm trọng tâm nào?

**Gợi ý:** Functional tập trung vào hàm/phép biến đổi; Dataflow tập trung vào dependency graph và điều kiện thực thi theo dữ liệu.

**Bài B — Actor.** Vì sao actor có thể cập nhật state riêng mà không cần nhiều thread cùng lock state đó?

**Gợi ý:** Actor sở hữu state và xử lý message tuần tự trong actor loop.

**Bài C — Message Passing.** Message Passing có tự bảo đảm at-least-once hoặc exactly-once không?

**Gợi ý:** Không. Delivery guarantee phụ thuộc transport, acknowledgment, retry, transaction và consumer semantics.

**Bài D — Functional trong Dataflow.** Vì sao pure map/filter operator dễ retry và test hơn operator có side effect?

**Gợi ý:** Cùng input cho cùng output, không lặp tác động ngoài khi chạy lại.

**Bài E — Ordering.** Actor mailbox có tạo global order giữa nhiều actor không?

**Gợi ý:** Không. Thứ tự chỉ có phạm vi theo mailbox/runtime contract; giữa actor cần coordination nếu muốn global order.

**Bài F — Backpressure.** Unbounded actor mailbox có thể gây vấn đề gì?

**Gợi ý:** Producer nhanh hơn consumer làm backlog và memory tăng không giới hạn.

**Bài G — State ownership.** Khi nào keyed state trong Dataflow phù hợp hơn actor framework?

**Gợi ý:** Khi state gắn với key/partition và cần runtime quản lý checkpoint, redistribution, event-time/window.

**Bài H — Kiến trúc kết hợp.** Trong hệ thống telemetry, thành phần nào nên dùng pure function, Dataflow, actor và message broker?

**Gợi ý:** Pure function cho normalize/validate; Dataflow cho graph/partition/window; actor hoặc keyed state cho state theo device; broker/message passing cho gateway và service boundary.

## 22. Ghi nhớ

**Dataflow, Functional, Actor và Message Passing giải quyết những vấn đề khác nhau và có thể kết hợp trong cùng một kiến trúc.** Dataflow làm rõ dependency và scheduling; Functional làm phép biến đổi dễ kiểm thử; Actor đóng gói state và xử lý message đồng thời; Message Passing tách các thành phần qua communication boundary.

Hãy chọn theo yêu cầu về dependency, state ownership, ordering, delivery, backpressure và recovery. Một thiết kế thường hiệu quả khi giữ logic biến đổi thuần ở nơi có thể, dùng Dataflow để điều phối graph, chọn actor/keyed state cho stateful entity và dùng message passing ở các boundary cần tách rời. Định nghĩa rõ schema, delivery guarantee, idempotency và lifecycle để các mô hình phối hợp mà không tạo ra giả định sai về thứ tự hoặc độ tin cậy.
