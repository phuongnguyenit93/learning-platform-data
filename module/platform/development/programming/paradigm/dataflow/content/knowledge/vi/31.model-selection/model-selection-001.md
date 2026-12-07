# Xác định bài toán nằm ở phụ thuộc dữ liệu hay điều phối nghiệp vụ

Khi thiết kế một hệ thống xử lý, câu hỏi đầu tiên không nên là “dùng thread, future hay framework nào?”. Cần xác định **điều gì quyết định bước tiếp theo được phép chạy**. Nếu một phép tính chỉ có thể chạy khi dữ liệu đầu vào của nó đã sẵn sàng, quan hệ phụ thuộc dữ liệu thường là trung tâm của bài toán. Nếu bước tiếp theo phụ thuộc vào trạng thái nghiệp vụ, quyết định, phê duyệt hoặc side effect đã được xác nhận, điều phối nghiệp vụ thường là trung tâm.

Hai loại phụ thuộc có thể cùng tồn tại. Một quy trình xử lý đơn hàng có thể cần điều phối nghiệp vụ để kiểm tra thanh toán, giữ hàng và chờ phê duyệt; bên trong mỗi bước, việc tính giá, tổng hợp tồn kho hoặc xây báo cáo lại có thể được mô hình hóa thành dataflow graph. Chọn đúng ranh giới giúp hệ thống dễ song song hóa, phục hồi và kiểm soát nghiệp vụ.

Bài này thuộc chương **Lựa chọn mô hình** của module `DATAFLOW_PROGRAMMING`. Nội dung giúp nhận diện phụ thuộc dữ liệu so với điều phối nghiệp vụ, chọn batch/stream và mô hình thực thi phù hợp, đồng thời kết hợp dataflow với workflow/state machine khi bài toán cần cả hai.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt data dependency với business control dependency.
2. Nhận diện graph có thể chạy song song và quy trình phải chờ quyết định nghiệp vụ.
3. Chọn giữa dataflow, imperative orchestration, workflow/state machine và mô hình kết hợp.
4. Phân biệt batch/stream, synchronous/asynchronous và reactive/actor theo đặc tính tải.
5. Xác định nơi dùng `CompletableFuture` hoặc Reactive Streams và giới hạn của chúng.
6. Thiết kế ranh giới giữa tính toán thuần, side effect và bước điều phối.
7. Đánh giá ordering, state, retry, idempotency, compensation và observability.
8. Áp dụng quy trình lựa chọn mô hình dựa trên yêu cầu và bằng chứng.

## 1. Hai câu hỏi khác nhau quyết định luồng chạy

### Phụ thuộc dữ liệu

Một task cần kết quả từ task khác trước khi có thể tính toán. Ví dụ `total = subtotal + tax`: phép tính total chỉ chạy khi cả subtotal và tax đã có. Nếu hai nhánh độc lập, chúng có thể chạy song song rồi hội tụ tại node tổng hợp.

```mermaid
flowchart LR
    A["Read order lines"] --> B["Calculate subtotal"]
    A --> C["Calculate tax"]
    B --> D["Calculate total"]
    C --> D
    D --> E["Build invoice"]
```

Trong graph này, edge biểu diễn dữ liệu hoặc điều kiện sẵn sàng của kết quả. Scheduler có thể chạy B và C cùng lúc; D chỉ chạy khi cả hai đầu vào đã hoàn tất.

### Điều phối nghiệp vụ

Một bước cần đợi quyết định hoặc trạng thái nghiệp vụ, kể cả khi dữ liệu kỹ thuật đã sẵn sàng. Ví dụ chỉ capture thanh toán sau khi reservation được xác nhận; nếu reservation thất bại thì phải hủy authorization hoặc giải phóng tồn kho.

```mermaid
flowchart TD
    A["Receive order"] --> B["Authorize payment"]
    B --> C{"Payment approved?"}
    C -->|"No"| X["Reject order"]
    C -->|"Yes"| D["Reserve inventory"]
    D --> E{"Reservation confirmed?"}
    E -->|"No"| F["Void authorization"]
    E -->|"Yes"| G["Capture payment"]
    G --> H["Confirm order"]
```

Các bước ở đây được chi phối bởi trạng thái và quy tắc nghiệp vụ. Chúng có side effect bên ngoài, có nhánh thất bại và có hành động bù trừ. Việc “payment data đã có” không tự động cho phép chạy mọi bước tiếp theo.

### Câu hỏi chẩn đoán

Hãy hỏi: **Nếu dữ liệu đầu vào đã đầy đủ ngay lúc này, bước tiếp theo có được chạy không?**

- Nếu có, và chỉ còn phụ thuộc kết quả tính toán/biến đổi trước đó, đó thường là data dependency.
- Nếu không, vì cần approval, trạng thái domain, policy, deadline hoặc xác nhận side effect, đó là business control dependency.
- Nếu còn tùy thuộc cả hai, mô hình phù hợp thường là hybrid: workflow quyết định khi nào một phép tính được phép bắt đầu; dataflow quyết định các phép tính bên trong chạy theo phụ thuộc dữ liệu nào.

## 2. Dấu hiệu bài toán thiên về dataflow

Dataflow thường phù hợp khi phần cốt lõi của bài toán có các đặc điểm:

- Đầu vào và đầu ra của từng bước có thể mô tả rõ bằng schema/type.
- Quan hệ phụ thuộc chủ yếu là “cần kết quả A/B trước khi tính C”.
- Nhiều nhánh độc lập có thể chạy song song.
- Các bước biến đổi tương đối thuần, deterministic hoặc có thể làm idempotent.
- Có thể biểu diễn pipeline thành DAG hoặc graph có state/feedback được định nghĩa rõ.
- Throughput, latency, buffering, backpressure và partitioning là vấn đề quan trọng.
- Dữ liệu mới có thể kích hoạt incremental recomputation hoặc continuous processing.
- Cần trace record qua các stage để biết nó đã được đọc, biến đổi, lọc hoặc ghi ở đâu.

Ví dụ: đọc các file bán hàng, chuẩn hóa schema, loại record không hợp lệ, tính tổng theo cửa hàng/ngày, ghép với bảng tỷ giá và ghi kết quả. Nếu mỗi bước được xác định bởi dữ liệu sẵn có, graph mô tả dependency tự nhiên.

### Dataflow không đồng nghĩa mọi node đều thuần

Một graph thực tế có thể có source/sink I/O, nhưng nên giữ các side effect ở boundary rõ ràng. Phần transform ở giữa nên càng ít phụ thuộc trạng thái ngoài càng tốt để dễ retry, parallelize và test. Khi node có side effect, cần xác định idempotency, commit và failure semantics.

## 3. Dấu hiệu bài toán thiên về điều phối nghiệp vụ

Workflow hoặc state-machine orchestration thường phù hợp khi:

- Các bước biểu diễn trạng thái nghiệp vụ có tên và chuyển trạng thái được kiểm soát.
- Một bước chỉ được phép chạy sau approval, policy decision hoặc xác nhận từ hệ thống ngoài.
- Quy trình có human-in-the-loop, SLA, deadline, escalation hoặc lịch hẹn.
- Cần compensation khi một side effect trước đó không thể rollback bằng transaction thông thường.
- Quy trình kéo dài qua nhiều phút/giờ/ngày hoặc qua lần restart/deploy.
- Cần pause/resume, cancel, manual retry hoặc xử lý ngoại lệ theo từng case.
- Audit cần trả lời ai đã phê duyệt, bước nào đã hoàn tất và lý do chuyển trạng thái.

Ví dụ: mở tài khoản cần xác minh danh tính, kiểm tra rủi ro, phê duyệt, tạo tài khoản và gửi thông báo. Dù các bước có thể nhận đủ dữ liệu, thứ tự và quyền thực hiện vẫn bị giới hạn bởi business state và quyết định của con người/hệ thống.

### Điều phối không nhất thiết tuần tự hoàn toàn

Workflow có thể khởi chạy nhiều nhánh song song, chờ tất cả hoặc một nhánh thành công, đặt timeout và chọn compensation. Điểm khác biệt là workflow giữ ý nghĩa nghiệp vụ của các bước và quyết định chuyển trạng thái; nó không chỉ là scheduler tính toán trên DAG.

## 4. Ma trận so sánh

| Tiêu chí | Dataflow thiên về dữ liệu | Orchestration thiên về nghiệp vụ |
| --- | --- | --- |
| Điều kiện chạy bước | Input/dependency đã sẵn sàng | Business state, policy, approval hoặc event đã xảy ra |
| Đơn vị mô hình | Record, batch, partition, window, operator | Process, case, order, task, state transition |
| Quan hệ chính | DAG, stream edge, join, feedback | Transition, branch, wait, timeout, compensation |
| Song song | Tự nhiên giữa node/partition độc lập | Có thể song song nhưng do workflow quyết định |
| State | Operator/window/key state | Business process state và lịch sử chuyển trạng thái |
| Side effect | Thường tập trung ở source/sink boundary | Thường là một phần trực tiếp của mỗi business step |
| Failure | Retry/replay/checkpoint, xử lý record lỗi | Retry theo bước, compensation, escalation, manual recovery |
| Time | Throughput, event time, watermark, processing latency | Deadline, SLA, timer, business calendar |
| Quan sát | Record lineage, stage metrics, queue/lag | Process history, actor, decision, state transition |
| Phù hợp | ETL, stream analytics, graph computation, incremental update | Order lifecycle, approval, onboarding, fulfillment, case management |

Không có cột nào tốt hơn trong mọi tình huống. Hãy chọn theo loại dependency chi phối correctness và tiến trình của hệ thống.

## 5. Cây quyết định chọn mô hình

Dùng cây quyết định dưới đây như bộ lọc ban đầu:

```mermaid
flowchart TD
    A["Mô tả trigger và điều kiện chạy bước tiếp theo"] --> B{"Chủ yếu chờ dữ liệu đầu vào?"}
    B -->|"Có"| C{"Nhiều phép tính độc lập / luồng liên tục?"}
    C -->|"Có"| D["Dataflow graph"]
    C -->|"Không"| E["Imperative function / pipeline đơn giản"]
    B -->|"Không"| F{"Chủ yếu chờ trạng thái, quyết định hoặc approval?"}
    F -->|"Có"| G["Workflow / state machine"]
    F -->|"Không rõ / cả hai"| H["Tách boundary và thiết kế hybrid"]
    D --> I{"Dữ liệu hữu hạn hay liên tục?"}
    I -->|"Hữu hạn"| J["Batch DAG"]
    I -->|"Liên tục"| K["Streaming / reactive dataflow"]
    E --> L["Đo độ phức tạp; nâng cấp khi dependency tăng"]
    G --> L
    H --> L
```

### Kiểm tra bằng phản thực

Hãy thử bỏ một yếu tố và quan sát tính đúng đắn:

- Nếu đổi thứ tự chạy hai phép tính độc lập mà kết quả không đổi, chúng có thể là nhánh dataflow song song.
- Nếu chạy bước capture trước khi reservation được xác nhận làm sai nghiệp vụ, đó là control dependency.
- Nếu bỏ event đến muộn làm aggregate sai, graph cần semantics event-time/window rõ ràng.
- Nếu restart giữa hai bước làm quy trình quên trạng thái đã phê duyệt, cần durable workflow state.

### Chọn mô hình nhỏ nhất đáp ứng yêu cầu

Không nên dựng distributed workflow engine cho một phép tính gồm ba hàm thuần chạy tuần tự. Cũng không nên nhồi một quy trình nhiều ngày, có approval và compensation vào một chuỗi future trong memory. Bắt đầu bằng mô hình đơn giản nhất đáp ứng durability, correctness, scale và recovery; chỉ thêm cơ chế khi có yêu cầu cụ thể.

## 6. Ví dụ: pipeline phân tích dữ liệu

Một pipeline tạo báo cáo doanh thu có thể được mô hình hóa tự nhiên bằng dataflow:

```mermaid
flowchart LR
    S["Sales events"] --> V["Validate / normalize"]
    V --> J["Enrich"]
    P["Product catalog"] --> J
    J --> G["Group by store/day"]
    X["Exchange rates"] --> R["Convert currency"]
    G --> R
    R --> A["Aggregate report"]
    A --> K["Publish report"]
```

Các dependency chính là dữ liệu: aggregate cần event đã normalize và group; enrich cần catalog; convert cần exchange rate. Nếu catalog/rate snapshot có version rõ ràng, graph có thể chạy các nhánh độc lập song song rồi join.

### Batch hay stream?

- Nếu báo cáo chạy mỗi đêm trên một tập dữ liệu đóng, batch DAG thường dễ replay và kiểm soát kết quả.
- Nếu dashboard cần cập nhật liên tục, streaming dataflow phù hợp hơn; phải xác định event time, watermark, late event và state retention.
- Nếu dữ liệu đến theo micro-batch mỗi vài phút, micro-batch có thể cân bằng độ trễ với chi phí vận hành.

### Khi nào thêm orchestration?

Nếu báo cáo chỉ được publish sau khi người quản lý duyệt, approval là một business step. Workflow giữ trạng thái `PENDING_APPROVAL`, deadline và actor; dataflow tính report và trả artifact/reference cho workflow. Sau khi duyệt, workflow gọi publish sink.

## 7. Ví dụ: vòng đời đơn hàng

Đơn hàng gồm kiểm tra tồn kho, thanh toán, chống gian lận, vận chuyển và thông báo. Một số việc có thể chạy song song, nhưng quyết định capture/confirm phụ thuộc vào policy và trạng thái.

### Phân rã thành hai lớp

**Dataflow layer:**

- Tính tổng tiền và thuế từ các dòng hàng.
- Tính phí vận chuyển từ địa chỉ/kích thước.
- Đánh giá tín hiệu rủi ro từ các feature độc lập.
- Tổng hợp availability theo SKU/warehouse.
- Tạo order summary từ kết quả các nhánh.

**Business orchestration layer:**

- Kiểm tra order có hợp lệ để submit không.
- Chờ fraud decision và payment authorization.
- Quyết định reserve inventory, capture payment và confirm order theo policy.
- Nếu một bước thất bại, chạy compensation tương ứng.
- Gửi thông báo sau khi trạng thái cuối đã được commit.

### Sơ đồ hybrid

```mermaid
flowchart TD
    A["Order submitted"] --> W["Workflow: validate transition"]
    W --> D["Dataflow: price, tax, shipping, risk features"]
    D --> R["Workflow: evaluate policy"]
    R --> P{"Allowed to proceed?"}
    P -->|"No"| X["Reject / manual review"]
    P -->|"Yes"| A1["Authorize payment"]
    A1 --> I["Reserve inventory"]
    I --> C{"Reservation confirmed?"}
    C -->|"No"| U["Void authorization / release holds"]
    C -->|"Yes"| F["Capture payment"]
    F --> Z["Confirm order"]
```

Điểm ranh giới quan trọng: dataflow trả về kết quả tính toán có version/correlation ID; workflow ra quyết định và lưu trạng thái chuyển tiếp. Không để dataflow tự capture payment chỉ vì một node tính toán hoàn tất.

## 8. Batch, stream và event-triggered processing

Sau khi xác định data dependency, chọn cách dữ liệu đi vào graph:

| Kiểu xử lý | Đặc điểm | Khi phù hợp | Cần quản lý |
| --- | --- | --- | --- |
| Batch | Tập dữ liệu hữu hạn, có điểm bắt đầu/kết thúc | ETL, báo cáo định kỳ, backfill | Partition, retry, checkpoint, output commit. |
| Micro-batch | Gom dữ liệu theo lô nhỏ theo lịch/trigger | Near-real-time analytics, bulk API | Batch interval, flush, duplicate giữa batch. |
| Stream | Event liên tục, không có kết thúc tự nhiên | Telemetry, clickstream, fraud signal | Backpressure, watermark, state TTL, late event. |
| Event-triggered workflow | Event kích hoạt process/state transition | Order lifecycle, approval, incident response | Durable state, deduplication, timer, retry, compensation. |

Batch và stream là cách xử lý dữ liệu; workflow là cách quản lý tiến trình nghiệp vụ. Một workflow có thể khởi chạy batch job hoặc stream query, và một stream có thể phát event để workflow chuyển trạng thái.

### Các câu hỏi khi chọn batch/stream

- Input có hữu hạn và có thể xác định snapshot không?
- Cần kết quả cuối cùng hay cập nhật liên tục?
- Event đến muộn hoặc sai thứ tự có ý nghĩa không?
- Có thể replay từ offset/checkpoint không?
- State cần giữ bao lâu và cleanup theo clock nào?
- Latency budget có thấp hơn chu kỳ batch hợp lý không?
- Có yêu cầu backpressure tới producer không?

## 9. Đồng bộ hay bất đồng bộ?

Data dependency không bắt buộc phải thực thi bất đồng bộ. Nếu graph nhỏ, input có sẵn và không cần concurrency, gọi hàm tuần tự thường dễ hiểu và đủ nhanh. Async hữu ích khi các nhánh độc lập có thể overlap hoặc I/O có latency; nó thêm complexity về lifecycle, cancellation và error propagation.

| Cách thực thi | Phù hợp | Đánh đổi |
| --- | --- | --- |
| Synchronous call | Pipeline nhỏ, in-process, chi phí thấp | Đơn giản; caller giữ stack trong lúc chạy. |
| Async future | Một request có vài nhánh độc lập/fan-out | Composition/error/cancellation phải rõ. |
| Reactive Streams | Luồng liên tục, demand/backpressure quan trọng | Learning curve, operator semantics và debugging phức tạp hơn. |
| Distributed graph | Node chạy trên nhiều process/machine hoặc cần scale/fault isolation | Serialization, network failure, consistency và operational cost. |

Đừng chọn async chỉ để “nhanh hơn”. Nếu công việc CPU-bound nhỏ, scheduling overhead có thể lớn hơn lợi ích song song. Nếu I/O-bound, giới hạn concurrency theo capacity downstream.

## 10. Chọn mô hình lập trình cụ thể

“Dataflow” mô tả cách biểu diễn dependency; bên dưới có thể dùng nhiều execution model khác nhau. Chọn theo đặc tính của graph, không chỉ theo cú pháp API.

| Mô hình | Trọng tâm | Dùng khi | Cẩn trọng với |
| --- | --- | --- | --- |
| Imperative pipeline | Code gọi từng bước theo thứ tự | Chuỗi ngắn, ít nhánh, dễ đọc hơn graph tổng quát | Dependency tăng sẽ làm nested condition và blocking khó quản lý. |
| DAG / task graph | Node và edge dependency tường minh | Nhiều nhánh độc lập, join/fan-in, scheduling | Cycle, node failure, graph version và side effect. |
| `CompletableFuture` | Completion dependency trong một process | Fan-out/fan-in vừa phải, async I/O và composition Java | Không phải durable workflow; future trong memory mất khi process chết. |
| Reactive Streams / `Flow` | Publisher-subscriber với demand | Stream liên tục, cần backpressure | Buffer, request protocol, cancellation và operator semantics. |
| Actor model | Actor sở hữu state, trao đổi message | Nhiều entity stateful độc lập, message-driven concurrency | Message ordering, mailbox growth, supervision và delivery semantics. |
| Workflow / state machine | Business state và transition | Approval, timer, compensation, process dài hạn | Không nên dùng để thay thế mọi phép tính thuần trong graph. |
| Distributed dataflow | Graph phân tán theo partition/node | Dữ liệu lớn, continuous processing, scale-out | Network, serialization, checkpoint consistency, partition skew. |

### Actor không đồng nghĩa dataflow

Actor thường nhận message và cập nhật state riêng; message có thể mang dữ liệu nhưng actor mailbox không tự tạo ra DAG dependency đầy đủ. Actor phù hợp khi ownership/state isolation là trung tâm. Dataflow phù hợp khi quan hệ dữ liệu giữa phép tính là trung tâm. Có thể dùng actor để quản lý partition/worker và dataflow bên trong actor.

### Workflow không đồng nghĩa DAG scheduler

DAG scheduler thường quan tâm node nào đủ input để chạy. Workflow/state machine quan tâm trạng thái nghiệp vụ, transition hợp lệ, timer, actor và compensation. Workflow có thể có graph dependency, nhưng semantics nghiệp vụ phải được lưu và kiểm tra riêng.

## 11. Ví dụ Java: biểu diễn data dependency bằng CompletableFuture

Giả sử báo cáo cần lấy sales và exchange rate độc lập, sau đó kết hợp để tính doanh thu theo currency. Mô hình future thể hiện rõ hai nhánh và điểm hội tụ:

```java
import java.math.BigDecimal;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public final class RevenueDataflow {
    record Sales(BigDecimal amount, String currency) {}
    record Rate(BigDecimal value, String targetCurrency) {}
    record Report(BigDecimal convertedAmount, String currency) {}

    static CompletableFuture<Report> buildReport(
            Executor ioExecutor,
            Executor cpuExecutor) {
        CompletableFuture<Sales> sales = CompletableFuture.supplyAsync(
                RevenueDataflow::loadSales, ioExecutor);
        CompletableFuture<Rate> rate = CompletableFuture.supplyAsync(
                RevenueDataflow::loadRate, ioExecutor);

        return sales.thenCombineAsync(rate, (s, r) -> {
            BigDecimal converted = s.amount().multiply(r.value());
            return new Report(converted, r.targetCurrency());
        }, cpuExecutor);
    }

    static Sales loadSales() {
        return new Sales(new BigDecimal("1250.00"), "USD");
    }

    static Rate loadRate() {
        return new Rate(new BigDecimal("25.4"), "VND");
    }
}
```

Hai lệnh load không phụ thuộc nhau nên có thể chạy song song. `thenCombineAsync` chỉ chạy khi cả hai kết quả sẵn sàng và thực hiện phép tính trên `cpuExecutor`. Trong ví dụ thực tế, cần kiểm tra currency pair, rate timestamp/version, rounding rule và failure policy trước khi publish report.

### Khi nào future chưa đủ?

Nếu process restart, future trong memory không tự phục hồi trạng thái. Nếu yêu cầu resume sau nhiều giờ/ngày, cần durable workflow/process state hoặc job metadata bền vững. Nếu stream chạy liên tục với demand/backpressure, Reactive Streams/stream processor phù hợp hơn một danh sách future.

## 12. Ví dụ Java: điều phối nghiệp vụ bằng state transition

Với đơn hàng, điều kiện capture payment là trạng thái reservation đã xác nhận. Có thể biểu diễn transition rõ ràng:

```java
enum OrderState {
    SUBMITTED, PAYMENT_AUTHORIZED, INVENTORY_RESERVED,
    PAYMENT_CAPTURED, CONFIRMED, REJECTED, COMPENSATING
}

record OrderProcess(String orderId, OrderState state) {}

final class OrderTransitions {
    static OrderProcess reservationSucceeded(OrderProcess order) {
        if (order.state() != OrderState.PAYMENT_AUTHORIZED) {
            throw new IllegalStateException("Reservation is not expected now");
        }
        return new OrderProcess(order.orderId(), OrderState.INVENTORY_RESERVED);
    }

    static OrderProcess paymentCaptured(OrderProcess order) {
        if (order.state() != OrderState.INVENTORY_RESERVED) {
            throw new IllegalStateException("Inventory must be reserved first");
        }
        return new OrderProcess(order.orderId(), OrderState.PAYMENT_CAPTURED);
    }

    static OrderProcess confirmed(OrderProcess order) {
        if (order.state() != OrderState.PAYMENT_CAPTURED) {
            throw new IllegalStateException("Payment must be captured first");
        }
        return new OrderProcess(order.orderId(), OrderState.CONFIRMED);
    }
}
```

Đây là phần lõi domain minh họa, chưa phải durable workflow engine. Production cần persist transition và version, xử lý duplicate event, timeout, retry, concurrent update và side effect. State machine ngăn transition sai; orchestrator chịu trách nhiệm gọi reservation/capture và ghi kết quả.

## 13. Thiết kế ranh giới giữa dataflow và workflow

Khi kết hợp hai mô hình, cần xác định hợp đồng giữa chúng.

### Workflow gọi dataflow

Workflow gửi input snapshot hoặc reference có version cho graph. Dataflow trả về result, status, correlation ID và lineage reference. Workflow quyết định bước nghiệp vụ kế tiếp dựa trên kết quả đã xác minh.

### Dataflow phát business event

Graph có thể phát `RiskScoreCalculated` hoặc `InventoryProjectionUpdated`; workflow nhận event và chuyển trạng thái nếu version/correlation khớp process đang chờ. Không nên để event tính toán tự động thực hiện side effect nghiệp vụ nhạy cảm mà không qua policy boundary.

### Boundary contract nên có

| Field/contract | Vai trò |
| --- | --- |
| `processId` / `correlationId` | Liên kết graph execution với business process. |
| `inputVersion` / `snapshotId` | Cho biết graph đã tính trên dữ liệu nào. |
| `schemaVersion` | Quản lý thay đổi contract giữa workflow và graph. |
| `resultStatus` | SUCCESS, PARTIAL, REJECTED hoặc FAILED theo semantics rõ ràng. |
| `idempotencyKey` | Ngăn lặp side effect khi workflow retry. |
| `completedAt` / deadline | Đánh giá freshness và SLA. |
| `lineageRef` | Truy vết source/stage mà không nhúng payload nhạy cảm. |

Workflow phải biết kết quả nào stale hoặc partial; dataflow phải biết input snapshot/version nào được yêu cầu. Nếu không, workflow có thể ra quyết định trên kết quả cũ hoặc graph có thể ghi đè kết quả của process mới.

## 14. Side effect, transaction và compensation

Đây là tiêu chí quan trọng khi chọn mô hình. Dataflow có thể tính toán lại một node; business workflow có thể đã gửi tiền, đặt hàng hoặc gửi thông báo. Không phải mọi hành động đều có thể chạy lại an toàn.

### Phân loại bước

- **Pure computation:** cùng input/version cho cùng output; có thể retry/recompute tương đối an toàn.
- **Read-only I/O:** đọc catalog/rate/service; cần xác định snapshot consistency, timeout và cache freshness.
- **Idempotent write:** ghi theo key/version/upsert; retry không tạo thêm side effect logic.
- **Non-idempotent side effect:** charge payment, gửi email/SMS, tạo shipment; cần idempotency key hoặc deduplication tại receiver.
- **Compensatable action:** có hành động nghiệp vụ bù như void authorization hoặc release reservation.
- **Irreversible action:** không thể rollback hoàn toàn; cần policy, approval và audit rõ ràng.

### Transaction boundary

Một transaction database có thể bảo vệ nhiều update trong cùng một resource, nhưng không tự bao phủ database, broker, payment gateway và email provider. Nếu graph commit sink rồi crash trước khi ack source, event có thể được replay. Cần idempotent sink, transactional outbox/inbox hoặc connector guarantee phù hợp.

### Saga và compensation

Quy trình nhiều service thường dùng saga: mỗi bước commit side effect riêng; nếu bước sau thất bại, workflow chạy compensation theo policy. Compensation là hành động nghiệp vụ mới, không phải rollback thời gian. Ví dụ hoàn tiền không xóa được việc khách hàng đã thấy giao dịch ban đầu.

Dataflow nên trả kết quả computation và side effect status rõ ràng; workflow sở hữu quyết định compensation, timeout và tiến trình tổng thể.

## 15. Ordering, state và consistency

Một graph có thể xử lý song song nếu semantics cho phép. Nếu business invariant yêu cầu thứ tự, cần biểu diễn thứ tự đó rõ ràng.

### Khi cần ordering

- Thứ tự theo key: giữ sequence cho cùng account/order/device nhưng cho phép key khác chạy song song.
- Global ordering: chỉ dùng khi business invariant thực sự yêu cầu; nó thường giới hạn throughput.
- Event-time ordering: dùng watermark/allowed lateness để xác định khi nào kết quả có thể được xem là hoàn chỉnh.
- Command ordering: workflow kiểm tra state version trước khi chấp nhận command mới.

### State ownership

Keyed state thường được partition theo key; cùng key cần được xử lý nhất quán hoặc có version/lock/serialization phù hợp. Workflow state thường gắn với process ID và cần durable persistence, optimistic concurrency hoặc single-writer ownership.

### Snapshot consistency

Một dataflow join nhiều source cần biết dữ liệu được đọc từ snapshot/version nào. Nếu source A lấy lúc 10:00 và source B lấy lúc 10:05, kết quả có thể trộn hai trạng thái nghiệp vụ. Khi điều đó ảnh hưởng correctness, dùng snapshot barrier, versioned input hoặc watermark/consistency protocol phù hợp.

## 16. Failure và recovery theo mô hình

| Tình huống | Dataflow concern | Workflow concern |
| --- | --- | --- |
| Node lỗi tạm thời | Retry node/partition, replay input, checkpoint | Retry step theo deadline và attempt budget. |
| Record lỗi vĩnh viễn | Reject/side output/DLQ | Chuyển process sang rejected/manual review. |
| Process restart | Restore graph/operator state, replay offset | Restore durable process state và timer. |
| Duplicate event | Deduplicate theo event ID/sequence | Idempotent transition theo process/version. |
| Partial completion | Xác định node/sink nào đã commit | Theo dõi step nào đã thành công và compensation nào cần chạy. |
| Downstream outage | Backpressure, bounded queue, circuit breaker | Pause/escalate, deadline policy và resume. |
| Schema change | Version schema/operator state và migration | Version process contract và xử lý case đang chạy. |

### Retry không đồng nghĩa lặp toàn graph

Nếu một node pure computation thất bại, có thể retry node từ input đã lưu. Nếu sink đã commit nhưng acknowledgement bị mất, replay có thể tạo duplicate; cần idempotency. Nếu một business step đã charge tiền, retry không được charge lần nữa chỉ vì workflow chưa ghi nhận kết quả.

### Durable execution

`CompletableFuture` lưu completion state trong memory của JVM. Nó không tự phục hồi sau process crash. Với process dài hạn, lưu state transition, command/result, timer và idempotency key bền vững; với stream graph, lưu checkpoint/source offset/operator state theo consistency guarantee của runtime.

## 17. Scale và vận hành

Chọn mô hình theo hình dạng tải và yêu cầu vận hành:

| Nhu cầu | Hướng mô hình | Chỉ số cần theo dõi |
| --- | --- | --- |
| Nhiều record độc lập, dữ liệu hữu hạn | Batch DAG/parallel dataflow | Throughput, stage duration, skew, commit. |
| Event liên tục, latency thấp | Streaming/reactive dataflow | Lag, watermark, backpressure, state size, p99. |
| Nhiều process nghiệp vụ dài hạn | Durable workflow/state machine | Active process, step age, timer lag, retry/compensation. |
| Nhiều entity stateful độc lập | Actor/partitioned state | Mailbox depth, hot key, message lag, restart count. |
| Một request với vài dependency async | CompletableFuture composition | In-flight, executor queue, dependency latency, timeout. |

### Operational complexity là một tiêu chí

Distributed graph đem lại scale-out nhưng thêm network partition, serialization, checkpoint coordination, schema rollout và partition rebalancing. Workflow engine đem lại durable state/timer nhưng thêm persistence, versioning và operational ownership. Chỉ chọn khi yêu cầu reliability/scale/durability bù được chi phí đó.

### Observability theo mô hình

- Dataflow: graph/stage ID, partition, event ID reference, queue age, throughput, watermark, retry và sink commit.
- Workflow: process ID, current state, transition history, actor/decision, timer, deadline, compensation và manual intervention.
- Hybrid: correlation ID nối workflow history với graph execution; không copy raw payload vào trace/log.

## 18. Các sai lầm khi lựa chọn mô hình

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Dùng dataflow cho toàn bộ vòng đời đơn hàng | Business state, approval và compensation bị ẩn trong node/callback | Để workflow sở hữu process state; dataflow xử lý phép tính. |
| Dùng workflow cho mọi phép biến đổi record | Nhiều process/task nhỏ, persistence và orchestration overhead | Dùng batch/stream graph cho transform và aggregate. |
| Xem mọi dependency là thứ tự tuần tự | Bỏ lỡ parallelism giữa nhánh độc lập | Vẽ DAG và tìm fan-out/fan-in. |
| Xem mọi bước có dữ liệu là được phép chạy | Vi phạm policy hoặc business transition | Kiểm tra control dependency và state invariant. |
| Dùng `CompletableFuture` như durable workflow | Process restart làm mất trạng thái in-memory | Persist process state hoặc dùng durable job/workflow mechanism. |
| Dùng async chỉ vì muốn nhanh | Scheduling overhead, complexity và debugging tăng | Đo bottleneck; sync có thể đủ cho graph nhỏ. |
| Đưa side effect vào node thuần mà không có idempotency | Replay/retry có thể charge/gửi/ghi lặp | Tách sink boundary và dùng idempotency/outbox. |
| Bỏ qua ordering/state ownership | Race, stale result và sai invariant | Partition theo key, version và serialize nơi cần. |
| Dùng stream khi input thực tế hữu hạn và chạy định kỳ | State/monitoring phức tạp không cần thiết | Batch DAG nếu latency budget cho phép. |
| Dùng batch cho event cần phản hồi liên tục | Latency chờ batch quá cao | Streaming hoặc micro-batch. |
| Chia graph thành distributed services quá sớm | Network/serialization/ops cost vượt lợi ích | Bắt đầu in-process, scale-out theo bottleneck đo được. |
| Không version contract giữa workflow và graph | Workflow ra quyết định từ kết quả stale/schema cũ | Version input snapshot, schema và result. |

## 19. Quy trình lựa chọn mô hình

Áp dụng theo thứ tự để tránh bắt đầu từ framework:

1. **Mô tả mục tiêu:** hệ thống tạo kết quả dữ liệu hay đưa một business process tới trạng thái cuối?
2. **Liệt kê trigger:** record đến, batch bắt đầu, timer, command, approval hay external event?
3. **Vẽ dependency:** edge nào là “cần output”, edge nào là “được phép chuyển trạng thái”?
4. **Tách pure computation và side effect:** xác định node nào có thể recompute và hành động nào cần idempotency/compensation.
5. **Đánh giá thời gian sống:** request milliseconds/seconds, stream liên tục hay process nhiều giờ/ngày?
6. **Chọn data movement:** batch, micro-batch, stream hoặc event-triggered workflow.
7. **Chọn execution model:** synchronous function, DAG/future, Reactive Streams, actor hoặc durable workflow.
8. **Xác định correctness:** ordering, snapshot consistency, state ownership, duplicate và delivery guarantee.
9. **Xác định failure:** retry scope, timeout, cancellation, DLQ, compensation và recovery sau restart.
10. **Đặt operational budget:** throughput, p95/p99 latency, memory, queue, concurrency, persistence và team ownership.
11. **Thiết kế hybrid boundary:** workflow gửi input versioned; graph trả result/version/lineage; workflow quyết định transition.
12. **Thử nghiệm representative workload:** đo latency, throughput, failure recovery và độ phức tạp vận hành trước khi mở rộng.

### Artifact cần có trước khi triển khai

- Dependency graph hoặc state-transition diagram.
- Bảng ownership: dataflow operator nào sở hữu state nào; workflow nào sở hữu business state nào.
- Input/output schema và versioning policy.
- Side-effect inventory với idempotency/compensation.
- Failure/recovery matrix.
- SLO và metrics cho graph/process.
- Contract giữa workflow và dataflow nếu dùng hybrid.

## 20. Checklist quyết định

**Phân loại dependency**

- [ ] Xác định điều kiện chạy bước tiếp theo là data readiness hay business decision.
- [ ] Phân biệt data edge, control transition và side-effect dependency.
- [ ] Tìm nhánh độc lập có thể chạy song song.
- [ ] Xác định bước cần approval, timer, human action hoặc compensation.

**Chọn cách xử lý**

- [ ] Input hữu hạn/continuous đã được phân loại để chọn batch, micro-batch hay stream.
- [ ] Chọn sync/async theo latency và concurrency thực tế.
- [ ] Chọn DAG, Reactive Streams, actor hoặc workflow theo state/durability cần thiết.
- [ ] Không dùng future in-memory cho process cần sống qua restart.

**Bảo đảm correctness**

- [ ] Ordering, key partition và snapshot/version semantics rõ ràng.
- [ ] Pure computation được tách khỏi side effect khi hợp lý.
- [ ] Sink/write có idempotency hoặc transaction guarantee.
- [ ] Retry/cancel/timeout không lặp side effect ngoài ý muốn.
- [ ] Compensation và manual recovery được định nghĩa cho business process.

**Vận hành**

- [ ] Có queue/backpressure/concurrency limit phù hợp.
- [ ] Có checkpoint/replay hoặc durable process state theo yêu cầu.
- [ ] Có metrics, trace/correlation ID và process history phù hợp.
- [ ] Team có thể vận hành persistence, scheduler, broker và failure modes đã chọn.

## 21. Tình huống chọn mô hình

| Bài toán | Mô hình khởi đầu | Lý do |
| --- | --- | --- |
| Tính tổng hóa đơn từ dòng hàng, thuế và phí | In-process DAG/CompletableFuture nếu nhánh I/O độc lập | Dependency là kết quả tính toán; không cần durable process. |
| ETL file lớn mỗi đêm | Batch dataflow | Input hữu hạn, cần partition/retry/checkpoint và commit output. |
| Phát hiện gian lận từ giao dịch liên tục | Streaming dataflow | Cần event-time, state/window, low latency và backpressure. |
| Duyệt khoản vay nhiều cấp | Workflow/state machine | Approval, actor, deadline, audit và manual escalation chi phối. |
| Fulfillment đơn hàng nhiều service | Hybrid workflow + dataflow | Workflow giữ lifecycle; graph tính giá/risk/availability. |
| Quản lý hàng triệu session độc lập | Actor hoặc partitioned state + stream | State ownership theo key và message/event processing. |

## 22. Bài tập tự kiểm tra

**Câu 1.** Hai phép tính lấy dữ liệu từ hai nguồn độc lập rồi ghép kết quả để tính tổng. Loại dependency chính là gì?

**Đáp án:** Data dependency. Hai nhánh có thể chạy song song; node tổng hợp chờ cả hai kết quả.

**Câu 2.** Hệ thống chỉ được capture payment sau khi inventory reservation được xác nhận. Đây là loại dependency nào?

**Đáp án:** Business control dependency. Quyết định capture phụ thuộc trạng thái nghiệp vụ reservation, không chỉ việc dữ liệu đã sẵn sàng.

**Câu 3.** Một pipeline xử lý file hữu hạn mỗi đêm, có thể replay từ partition. Mô hình nào thường phù hợp?

**Đáp án:** Batch dataflow/DAG vì input hữu hạn và dependency chủ yếu là transform/join/aggregate.

**Câu 4.** Một dashboard cần cập nhật liên tục và có thể chịu event đến muộn. Cần cân nhắc mô hình nào?

**Đáp án:** Streaming dataflow; cần event time, watermark, allowed lateness, state TTL và backpressure.

**Câu 5.** Vì sao `CompletableFuture` không đủ cho quy trình duyệt hồ sơ kéo dài nhiều ngày?

**Đáp án:** Completion state nằm trong memory của process và không tự phục hồi sau restart; quy trình cần durable business state, timer và audit.

**Câu 6.** Actor model khác dataflow graph ở trọng tâm nào?

**Đáp án:** Actor tập trung vào state ownership và message passing; dataflow tập trung vào dependency giữa dữ liệu/kết quả của các phép tính.

**Câu 7.** Khi nào nên kết hợp workflow với dataflow?

**Đáp án:** Khi business process có approval/state transition/compensation nhưng một số bước bên trong là phép tính độc lập có thể chạy theo graph.

**Câu 8.** Nếu sink đã ghi thành công nhưng source acknowledgement bị mất, điều gì có thể xảy ra?

**Đáp án:** Record có thể replay và ghi lặp; cần idempotent sink, transaction/outbox hoặc delivery guarantee phù hợp.

**Câu 9.** Có nên dùng distributed graph ngay khi có hai node chạy song song?

**Đáp án:** Không. In-process DAG/future có thể đủ; chỉ phân tán khi cần scale, fault isolation hoặc resource boundary đo được.

**Câu 10.** Câu hỏi ngắn nhất để phân biệt data dependency và business control dependency là gì?

**Đáp án:** Nếu dữ liệu đã đầy đủ, bước tiếp theo có được phép chạy ngay không? Nếu còn phải chờ approval/state/policy thì đó là control dependency.

## Ghi nhớ

- Data dependency trả lời “cần kết quả dữ liệu nào để tính bước tiếp theo?”. Business control dependency trả lời “trạng thái/quyết định nào cho phép bước tiếp theo xảy ra?”.
- Dataflow phù hợp với transform, join, aggregate, graph computation, batch và stream có dependency dữ liệu rõ.
- Workflow/state machine phù hợp với process dài hạn, approval, timer, audit, side effect và compensation.
- Batch/stream là cách xử lý dữ liệu; workflow là cách quản lý tiến trình nghiệp vụ. Chúng có thể kết hợp.
- `CompletableFuture` biểu diễn completion dependency trong process; nó không tự cung cấp durable workflow state.
- Reactive Streams hữu ích khi continuous demand/backpressure quan trọng; actor hữu ích khi state ownership/message passing là trung tâm.
- Tách pure computation khỏi side effect; dùng idempotency, outbox/inbox hoặc compensation theo semantics.
- Version hóa input/output, giữ ordering và snapshot consistency nơi business invariant yêu cầu.
- Chọn mô hình đơn giản nhất đáp ứng correctness, scale, durability và khả năng vận hành.
- Với hybrid, workflow sở hữu business state; dataflow sở hữu graph computation và state xử lý dữ liệu; contract cần correlation, version và lineage.

Hãy bắt đầu bằng việc vẽ hai thứ riêng: **graph dữ liệu** và **state transition nghiệp vụ**. Nếu một cạnh chỉ nói “cần kết quả này”, đưa nó vào dataflow. Nếu một cạnh nói “chỉ được làm sau khi trạng thái/decision này được xác nhận”, đưa nó vào workflow. Ranh giới rõ ràng giúp tận dụng song song hóa mà vẫn giữ đúng quy tắc nghiệp vụ.
